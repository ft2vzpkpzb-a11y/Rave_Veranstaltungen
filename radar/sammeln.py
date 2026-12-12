"""Alle Quellen abfragen, doppelte Events zusammenführen, Techno-Abende auswählen."""

from __future__ import annotations

import re
from datetime import date, timedelta

from . import einordnen
from .modell import Event, event_id, slug
from .quellen import QuellenErgebnis, daswerk, ksot, ohschonhell, volume

# Vorrang je Feld: welche Quelle im Zweifel gewinnt.
_VORRANG_URL = [ohschonhell.NAME, volume.NAME, ksot.NAME, daswerk.NAME]
_VORRANG_ZEIT = [ohschonhell.NAME, daswerk.NAME, ksot.NAME, volume.NAME]
_VORRANG_TITEL = [ohschonhell.NAME, daswerk.NAME, ksot.NAME, volume.NAME]
_VORRANG_ADRESSE = [ohschonhell.NAME, ksot.NAME, volume.NAME, daswerk.NAME]
_VORRANG_TICKETS = [ohschonhell.NAME, daswerk.NAME, ksot.NAME, volume.NAME]
_VORRANG_PREIS = [ksot.NAME, volume.NAME, ohschonhell.NAME, daswerk.NAME]
_VORRANG_LINEUP = [daswerk.NAME, ohschonhell.NAME, volume.NAME, ksot.NAME]

_FUELLWOERTER = {
    "club", "der", "die", "das", "the", "wien", "vienna", "klub", "bar", "w", "with", "pres", "presents",
    "x", "feat", "ft", "und", "and", "im", "in", "at", "live", "special", "dj", "djs", "b2b", "vs", "a",
}


def _woerter(text: str) -> set[str]:
    return {w for w in slug(text, 300).split("-") if w and w not in _FUELLWOERTER and not re.fullmatch(r"\d{1,2}", w)}


def gleicher_ort(a: str, b: str) -> bool:
    wa, wb = _woerter(a), _woerter(b)
    if not wa or not wb:
        return False
    klein, gross = (wa, wb) if len(wa) <= len(wb) else (wb, wa)
    return klein <= gross


def aehnlicher_titel(a: str, b: str) -> bool:
    wa, wb = _woerter(a), _woerter(b)
    if not wa or not wb:
        return False
    schnitt = len(wa & wb)
    if schnitt / len(wa | wb) >= 0.5:
        return True
    klein = min(len(wa), len(wb))
    return klein >= 2 and schnitt == klein


def _erstes(gruppe: list[Event], vorrang: list[str], feld: str):
    for name in vorrang:
        for e in gruppe:
            if e.source == name and getattr(e, feld):
                return getattr(e, feld)
    for e in gruppe:
        if getattr(e, feld):
            return getattr(e, feld)
    return getattr(gruppe[0], feld)


def verschmelzen(gruppe: list[Event]) -> Event:
    """Ein Event aus mehreren Fundstellen desselben Abends."""
    if len(gruppe) == 1:
        return gruppe[0]
    zeit_quelle = next((e for n in _VORRANG_ZEIT for e in gruppe if e.source == n and e.start), gruppe[0])
    etiketten: list[str] = []
    for e in gruppe:
        etiketten += [g for g in e.genres if g not in etiketten]
    texte = []
    for name in _VORRANG_TITEL:
        texte += [e.text for e in gruppe if e.source == name and e.text and e.text not in texte]
    quellen = [n for n in _VORRANG_URL if any(e.source == n for e in gruppe)]
    return Event(
        title=_erstes(gruppe, _VORRANG_TITEL, "title"),
        date=gruppe[0].date,
        venue=_erstes(gruppe, _VORRANG_TITEL, "venue"),
        start=zeit_quelle.start,
        end=zeit_quelle.end,
        address=_erstes(gruppe, _VORRANG_ADRESSE, "address"),
        lineup=_erstes(gruppe, _VORRANG_LINEUP, "lineup"),
        genres=etiketten,
        price=_erstes(gruppe, _VORRANG_PREIS, "price"),
        free=any(e.free for e in gruppe),
        url=_erstes(gruppe, _VORRANG_URL, "url"),
        tickets=_erstes(gruppe, _VORRANG_TICKETS, "tickets"),
        source=", ".join(quellen),
        text="\n\n".join(texte),
    )


def zusammenfuehren(events: list[Event]) -> list[Event]:
    """Gruppen gleicher Abende bilden: gleiches Datum, gleicher Ort, ähnlicher Titel –
    oder der einzige Abend dieses Orts an diesem Datum in beiden Quellen."""
    gruppen: list[list[Event]] = []
    for e in events:
        ziel = None
        for gruppe in gruppen:
            kopf = gruppe[0]
            if kopf.date != e.date or not gleicher_ort(kopf.venue, e.venue):
                continue
            if any(aehnlicher_titel(x.title, e.title) for x in gruppe):
                ziel = gruppe
                break
        if ziel is None:
            # Je ein einziger Abend am selben Ort und Tag aus zwei verschiedenen Quellen?
            kandidaten = [
                g for g in gruppen
                if g[0].date == e.date and gleicher_ort(g[0].venue, e.venue) and all(x.source != e.source for x in g)
            ]
            gleiche_quelle = [x for x in events if x.source == e.source and x.date == e.date and gleicher_ort(x.venue, e.venue)]
            if len(kandidaten) == 1 and len(gleiche_quelle) == 1:
                andere_quelle = kandidaten[0][0].source
                von_dort = [
                    x for x in events if x.source == andere_quelle and x.date == e.date and gleicher_ort(x.venue, e.venue)
                ]
                if len(von_dort) == 1:
                    ziel = kandidaten[0]
        if ziel is None:
            gruppen.append([e])
        else:
            ziel.append(e)
    return [verschmelzen(g) for g in gruppen]


def alle_quellen(heute: date, tage: int, zwischenspeicher: dict) -> list[QuellenErgebnis]:
    return [
        ohschonhell.sammeln(heute, tage, zwischenspeicher.setdefault("ohschonhell", {})),
        daswerk.sammeln(heute, tage),
        volume.sammeln(heute, tage, zwischenspeicher.setdefault("volume", {})),
        ksot.sammeln(heute, tage),
    ]


def auswaehlen(ergebnisse: list[QuellenErgebnis], heute: date, vorher: list[dict]) -> list[Event]:
    """Zusammenführen, einordnen, IDs und „zuerst gesehen“ vergeben."""
    alle = [e for r in ergebnisse for e in r.events]
    behalten: list[Event] = []
    for e in zusammenfuehren(alle):
        if einordnen.anwenden(e):
            behalten.append(e)

    alt_nach_id = {v.get("id"): v for v in vorher if isinstance(v, dict) and v.get("id")}
    alt_nach_url = {v.get("url"): v for v in vorher if isinstance(v, dict) and v.get("url")}
    vergeben: set[str] = set()
    for e in behalten:
        basis = event_id(e.date, e.venue, e.title)
        kennung, n = basis, 2
        while kennung in vergeben:
            kennung, n = f"{basis}-{n}", n + 1
        vergeben.add(kennung)
        e.id = kennung
        frueher = alt_nach_id.get(kennung) or (alt_nach_url.get(e.url) if e.url and "/program" not in e.url else None)
        e.first_seen = (frueher or {}).get("first_seen") or heute.isoformat()
        e.updated = heute.isoformat()
    behalten.sort(key=lambda e: (e.date, _startschluessel(e.start), e.title.lower()))
    return behalten


def _startschluessel(start: str) -> str:
    """Sortierung innerhalb einer Nacht: 22:00 vor 23:30 vor 00:30 (nach Mitternacht)."""
    if not re.fullmatch(r"\d{2}:\d{2}", start or ""):
        return "99:99"
    stunde = int(start[:2])
    return f"{stunde + 24 if stunde < 6 else stunde:02d}{start[2:]}"


def zeitraum(heute: date, tage: int) -> tuple[str, str]:
    return (heute - timedelta(days=1)).isoformat(), (heute + timedelta(days=tage)).isoformat()
