"""Template SMS sintetici per scenario e profilo (Ruolo C - Allenamento).

Solo dati sintetici, nessun dato personale reale.
"""
from __future__ import annotations

import random
from typing import Any

# Almeno 20 template SMS per truffe, divisi per scenario.
SCAM_TEMPLATES: dict[str, list[str]] = {
    "pacco": [
        "{marchio}: il tuo pacco {codice_spedizione} è in giacenza. Paga {importo} entro {scadenza} per sbloccarlo su",
        "Avviso consegna {marchio}: indirizzo incompleto per la spedizione {codice_spedizione}. Aggiorna subito i dati su",
        "{marchio} Express: ultimo avviso prima del reso del pacco {codice_spedizione}. Conferma la consegna entro {scadenza} su",
    ],
    "rimborso": [
        "{marchio}: rimborso di {importo} in attesa di accredito. Conferma il tuo IBAN entro {scadenza} su",
        "Comunicazione {marchio}: hai diritto a un rimborso automatico di {importo}. Richiedilo subito su",
        "{marchio}: pratica di rimborso {codice_spedizione} approvata ({importo}). Inserisci i dati per riceverlo su",
    ],
    "multa": [
        "{marchio}: notifica di sanzione amministrativa di {importo}. Paga entro {scadenza} per evitare la mora su",
        "Avviso {marchio}: verbale n. {codice_spedizione} non saldato ({importo}). Regolarizza oggi stesso su",
        "{marchio}: ultima chiamata per il pagamento della multa di {importo}. Consulta l'atto su",
    ],
    "conto_bloccato": [
        "URGENTE {marchio}: accesso anomalo rilevato. Il tuo conto è sospeso, sbloccalo entro {scadenza} su",
        "{marchio} Sicurezza: carta bloccata per verifica obbligatoria. Conferma il codice di accesso su",
        "Avviso {marchio}: il tuo abbonamento è sospeso per pagamento rifiutato ({importo}). Aggiorna la carta su",
    ],
    "finto_familiare": [
        "Ciao mamma, ho rotto il telefono e uso questo numero. Devo pagare {importo} entro {scadenza}, puoi farlo qui:",
        "Ciao papà, sono rimasto senza credito e devo saldare subito {importo} ({marchio}). Apri questo link:",
        "Ehi, ho cambiato numero! Mi aiuti con un bonifico urgente di {importo} entro {scadenza}? Trovi i dati su",
    ],
    "lavoro": [
        "Offerta di lavoro smart working: guadagna {importo} al giorno con {marchio}. Candidati entro {scadenza} su",
        "Selezione aperta {marchio}: cerchiamo collaboratori da casa, nessuna esperienza richiesta. Registrati su",
        "Nuova proposta part-time ({importo}/settimana) tramite {marchio}. Conferma la tua disponibilità su",
    ],
    "investimento": [
        "{marchio} Crypto: il tuo bonus di benvenuto da {importo} scade entro {scadenza}. Attivalo subito su",
        "Opportunità esclusiva {marchio}: trasforma 100€ in {importo} in 7 giorni. Inizia ora su",
        "Avviso {marchio}: accredito profitti di {importo} pronto per il prelievo. Verifica l'identità su",
    ],
    "annuncio": [
        "Ho visto il tuo annuncio e ho già pagato {importo} con {marchio}. Inserisci la carta per ricevere i soldi su",
        "Acquirente verificato {marchio}: pagamento di {importo} bloccato in garanzia. Sbloccalo entro {scadenza} su",
        "{marchio} Mercatino: il corriere passa entro {scadenza} per il ritiro ({importo}). Conferma qui:",
    ],
}

# Template SMS per messaggi legittimi (~40% del quiz).
LEGIT_TEMPLATES: list[str] = [
    "{marchio}: il documento richiesto (pratica {codice_spedizione}) è disponibile nella tua area riservata su",
    "{marchio}: promemoria appuntamento confermato. Per orari e informazioni ufficiali visita",
    "{marchio}: la spedizione {codice_spedizione} è in consegna oggi. Puoi seguire lo stato sul sito ufficiale",
    "{marchio}: estratto conto mensile disponibile. Accedi in sicurezza dalla tua area clienti su",
    "{marchio}: grazie per averci contattato. Trovi il riepilogo della richiesta {codice_spedizione} su",
    "{marchio}: avviso di servizio, nessuna azione urgente richiesta. Maggiori dettagli nella sezione news su",
]

# Scenari preferiti per ciascun profilo (sezione 8 di SPEC.md).
PROFILE_SCENARIOS: dict[str, list[str]] = {
    "senior": [
        "pacco",
        "pacco",
        "conto_bloccato",
        "conto_bloccato",
        "rimborso",
        "finto_familiare",
        "finto_familiare",
        "multa",
    ],
    "giovane": [
        "lavoro",
        "lavoro",
        "annuncio",
        "annuncio",
        "investimento",
        "investimento",
        "conto_bloccato",
        "pacco",
    ],
    "esperto": list(SCAM_TEMPLATES.keys()),
}

_IMPORTI: tuple[str, ...] = ("2,90€", "19,99€", "49€", "120€", "230€", "380€", "540€")
_SCADENZE: tuple[str, ...] = ("24 ore", "stasera", "oggi alle 18:00", "48 ore", "domani")


def _fake_code(rng: random.Random) -> str:
    letters = "".join(rng.choices("ABCDEFGHJKLMNPQRSTUVWXYZ", k=2))
    digits = "".join(rng.choices("0123456789", k=5))
    return f"{letters}{digits}"


# Marchi credibili per ogni scenario (nomi come in data/brands.json). Lista vuota = qualsiasi marchio.
SCENARIO_BRANDS: dict[str, list[str]] = {
    "pacco": ["Poste Italiane", "BRT", "DHL", "GLS", "Amazon", "SDA", "UPS"],
    "rimborso": ["INPS", "Agenzia delle Entrate", "Enel", "TIM"],
    "multa": ["Agenzia delle Entrate", "PagoPA", "Autostrade per l'Italia"],
    "conto_bloccato": ["Poste Italiane", "Intesa Sanpaolo", "UniCredit", "Banca Esempio", "PayPal", "Netflix"],
    "finto_familiare": ["PayPal", "Poste Italiane"],
    "lavoro": ["Amazon"],
    "investimento": ["PayPal", "Amazon"],
    "annuncio": ["PayPal", "Subito", "Poste Italiane"],
}


def choose_scenario(profile: str, rng: random.Random) -> str:
    return rng.choice(PROFILE_SCENARIOS.get(profile, PROFILE_SCENARIOS["esperto"]))


def brand_for_scenario(scenario: str, brands: list[dict[str, Any]], rng: random.Random) -> dict[str, Any]:
    """Sceglie un marchio coerente con la storia del messaggio (niente 'Ciao mamma' firmato Enel)."""
    names = {n.lower() for n in SCENARIO_BRANDS.get(scenario, [])}
    pool = [b for b in brands if b["name"].lower() in names]
    return rng.choice(pool or brands)


def render_sms(
    brand: dict[str, Any],
    is_scam: bool,
    profile: str = "senior",
    rng: random.Random | None = None,
    scenario: str | None = None,
) -> tuple[str, str]:
    """Genera un testo SMS sintetico e restituisce (testo, scenario)."""
    r = rng or random.Random()
    values = {
        "marchio": brand["name"],
        "importo": r.choice(_IMPORTI),
        "codice_spedizione": _fake_code(r),
        "scadenza": r.choice(_SCADENZE),
    }

    if not is_scam:
        template = r.choice(LEGIT_TEMPLATES)
        return template.format(**values), "legittimo"

    scenario = scenario if scenario in SCAM_TEMPLATES else choose_scenario(profile, r)
    template = r.choice(SCAM_TEMPLATES[scenario])
    return template.format(**values), scenario
