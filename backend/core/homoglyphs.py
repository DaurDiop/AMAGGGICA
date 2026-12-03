"""Caratteri che si somigliano: normalizzazione ("skeleton") e rilevamento."""
from __future__ import annotations

import unicodedata

# Tutto ciò che si somiglia viene portato alla stessa lettera latina.
CHAR_MAP = {
    "0": "o", "1": "l", "i": "l", "3": "e", "4": "a", "5": "s", "|": "l", "ı": "l", "ł": "l",
    # cirillico
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "і": "l", "ї": "l",
    "ј": "j", "ѕ": "s", "ԁ": "d", "к": "k", "м": "m", "т": "t", "в": "b", "н": "h", "ӏ": "l",
    "ѵ": "v", "ԛ": "q", "ԝ": "w", "п": "n", "г": "r",
    # greco
    "ο": "o", "α": "a", "ν": "v", "ρ": "p", "ι": "l", "τ": "t", "κ": "k", "υ": "u", "ε": "e",
}
SEQ_MAP = {"rn": "m", "vv": "w"}


def skeleton(text: str) -> str:
    """Forma canonica per il confronto: `arnaz0n` e `amazon` danno lo stesso risultato."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    out = "".join(CHAR_MAP.get(c, c) for c in decomposed if not unicodedata.combining(c))
    for seq, repl in SEQ_MAP.items():
        out = out.replace(seq, repl)
    return out


def is_homoglyph_of(candidate: str, target: str) -> bool:
    """True se le due stringhe sono diverse ma si leggono allo stesso modo."""
    return candidate.lower() != target.lower() and skeleton(candidate) == skeleton(target)


def has_mixed_scripts(label: str) -> bool:
    """True se la parola mescola lettere latine con cirillico o greco."""
    scripts = {unicodedata.name(c, "?").split()[0] for c in label if c.isalpha()}
    return "LATIN" in scripts and bool(scripts & {"CYRILLIC", "GREEK"})
