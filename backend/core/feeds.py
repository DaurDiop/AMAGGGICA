"""Liste pubbliche (URLhaus, OpenPhish) con cache in data/feeds_cache.json.

Si scaricano SOLO le liste, mai gli URL analizzati. Senza rete si usa la cache; senza cache
nessuna corrispondenza. Nessuna funzione solleva errori verso il chiamante.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time

import httpx

from .brands import DATA_DIR, official_brand, parse_url

log = logging.getLogger(__name__)

CACHE_FILE = DATA_DIR / "feeds_cache.json"
FEEDS = {
    "urlhaus": "https://urlhaus.abuse.ch/downloads/text_online/",
    "openphish": "https://raw.githubusercontent.com/openphish/public_feed/refs/heads/main/feed.txt",
}
TIMEOUT = 3.0
MAX_AGE = 6 * 3600
MAX_URLS = 50_000

# Siti condivisi: un singolo file malevolo non rende sospetto l'intero sito.
SHARED_HOSTS = frozenset(
    """github.com raw.githubusercontent.com gitlab.com bitbucket.org dropbox.com mediafire.com
    discord.com cdn.discordapp.com archive.org pastebin.com telegra.ph sharepoint.com bit.ly
    tinyurl.com cutt.ly t.co ow.ly rb.gy is.gd shorturl.at""".split()
)

_lock = threading.Lock()
_memory = {"key": None, "urls": frozenset(), "hosts": frozenset()}


def _url_key(p) -> str:
    return p.host + p.rest.rstrip("/")


def _read_cache() -> dict:
    try:
        data = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _index():
    try:
        stat = CACHE_FILE.stat()
        key = (str(CACHE_FILE), stat.st_mtime_ns, stat.st_size)
    except OSError:
        return frozenset(), frozenset()
    with _lock:
        if _memory["key"] != key:
            urls, hosts = set(), set()
            feeds = _read_cache().get("feeds")
            for items in feeds.values() if isinstance(feeds, dict) else ():
                for item in items if isinstance(items, list) else ():
                    if not isinstance(item, str):
                        continue
                    p = parse_url(item)
                    urls.add(_url_key(p))
                    shared = p.host in SHARED_HOSTS or p.registered_domain in SHARED_HOSTS
                    if p.host and not shared and not official_brand(p.registered_domain):
                        hosts.add(p.host)
            _memory.update(key=key, urls=frozenset(urls), hosts=frozenset(hosts))
        return _memory["urls"], _memory["hosts"]


def is_listed(p) -> bool:
    """True se l'indirizzo (o il suo sito) è nella cache locale."""
    try:
        urls, hosts = _index()
        return _url_key(p) in urls or p.host in hosts
    except Exception:
        log.warning("Cache dei feed illeggibile", exc_info=True)
        return False


def _download(url: str) -> list:
    out = []
    deadline = time.monotonic() + 20
    with httpx.stream("GET", url, timeout=TIMEOUT, headers={"User-Agent": "feed-client"}) as r:
        r.raise_for_status()
        for line in r.iter_lines():
            line = line.strip()
            if line.startswith(("http://", "https://")):
                out.append(line)
            if len(out) >= MAX_URLS or time.monotonic() > deadline:
                break
    return out


def refresh(force: bool = False) -> bool:
    """Aggiorna la cache se è vecchia. False se nulla è stato aggiornato."""
    try:
        cache = _read_cache()
        updated_at = cache.get("updated_at")
        fresh = isinstance(updated_at, (int, float)) and time.time() - updated_at < MAX_AGE
        if fresh and not force:
            return False
        old = cache.get("feeds")
        feeds = dict(old) if isinstance(old, dict) else {}
        changed = False
        for name, url in FEEDS.items():
            try:
                items = _download(url)
            except Exception as exc:
                log.info("Feed %s non disponibile: %s", name, exc)
                continue
            if items:
                feeds[name] = items
                changed = True
        if changed:
            tmp = CACHE_FILE.with_suffix(".tmp")
            tmp.write_text(
                json.dumps({"updated_at": time.time(), "feeds": feeds}), encoding="utf-8"
            )
            os.replace(tmp, CACHE_FILE)
        return changed
    except Exception:
        log.warning("Aggiornamento dei feed non riuscito", exc_info=True)
        return False


def refresh_in_background() -> None:
    threading.Thread(target=refresh, name="feeds", daemon=True).start()
