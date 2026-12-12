"""oh schon hell – der elektronische Tanzinformationsdienst für Wien.

Seit dem neuen Design (Dezember 2026) gibt es keinen RSS-Feed mehr. Stattdessen:

* ``/day/JJJJ-MM-TT`` listet alle Events einer Partynacht: Ort und Titel, Link auf
  ``/date/<ort>-<stadt>-TT-MM-JJJJ-<titel>``.
* Jede Eventseite trägt ein JSON-LD ``MusicEvent`` mit Beginn, Ende, Ort samt
  Adresse, Line-up-Text und Ticketlink.

Genres nennt die Seite nicht; die ordnet ``radar.genres`` aus Titel und Line-up-Text zu.
Eventseiten werden zwischengespeichert, damit ein Lauf nur neue und bald stattfindende
Events frisch abruft.
"""

from __future__ import annotations

import html
import re
from datetime import date, timedelta

from .. import abruf
from ..modell import (
    Event,
    adresse_aus_jsonld,
    html_zu_text,
    ist_event_typ,
    jsonld_bloecke,
    lies_zeit,
    partynacht,
    saeubern,
    sichere_url,
    uhrzeit,
)
from . import QuellenErgebnis

NAME = "oh schon hell"
BASIS = "https://ohschonhell.at"

def tagesliste(roh: str) -> list[tuple[str, str, str]]:
    """(Eventadresse, Ort, Titel) aus einer Tagesseite."""
    gefunden: list[tuple[str, str, str]] = []
    gesehen: set[str] = set()
    for treffer in re.finditer(r'<a href="(/date/[^"]+)"', roh):
        pfad = html.unescape(treffer.group(1))
        if pfad in gesehen:
            continue
        ende = roh.find("</a>", treffer.end())
        block = roh[treffer.end() : ende if ende > 0 else treffer.end() + 3000]
        ort = re.search(r"<h3[^>]*>(.*?)</h3>", block, re.S)
        titel = re.search(r'<div class="box-content[^"]*">(.*?)</div>', block, re.S)
        if not titel:
            continue
        gesehen.add(pfad)
        gefunden.append(
            (
                BASIS + pfad,
                saeubern(html.unescape(re.sub(r"<[^>]+>", " ", ort.group(1)))) if ort else "",
                saeubern(html.unescape(re.sub(r"<[^>]+>", " ", titel.group(1)))),
            )
        )
    return gefunden


def eventseite(roh: str) -> dict:
    """Die Felder des JSON-LD-MusicEvent einer Eventseite, leer wenn keins da ist."""
    for eintrag in jsonld_bloecke(roh):
        if not ist_event_typ(eintrag):
            continue
        ort, adresse = adresse_aus_jsonld(eintrag.get("location"))
        angebot = eintrag.get("offers")
        if isinstance(angebot, list):
            angebot = angebot[0] if angebot else {}
        tickets = sichere_url(str((angebot or {}).get("url") or "")) if isinstance(angebot, dict) else ""
        preis = ""
        if isinstance(angebot, dict) and angebot.get("price") not in (None, ""):
            preis = str(angebot.get("price"))
        return {
            "name": saeubern(html.unescape(str(eintrag.get("name") or ""))),
            "start": str(eintrag.get("startDate") or ""),
            "end": str(eintrag.get("endDate") or ""),
            "text": saeubern(html.unescape(str(eintrag.get("description") or "")), zeilen=True),
            "ort": html.unescape(ort),
            "adresse": html.unescape(adresse),
            "tickets": tickets,
            "preis": preis,
            "abgesagt": "Cancelled" in str(eintrag.get("eventStatus") or ""),
        }
    # Ohne JSON-LD wenigstens den Text der Seite behalten.
    inhalt = re.search(r'<div class="content osh-flex-1">(.*?)</div>\s*</div>', roh, re.S)
    return {"text": html_zu_text(inhalt.group(1)) if inhalt else ""}


def _braucht_neu(eintrag: dict | None, tag: date, heute: date) -> bool:
    if not eintrag or not eintrag.get("abgerufen"):
        return True
    try:
        abgerufen = date.fromisoformat(eintrag["abgerufen"])
    except ValueError:
        return True
    # Bald stattfindende Events täglich auffrischen (Zeiten ändern sich kurzfristig),
    # weiter entfernte alle vier Tage.
    if tag <= heute + timedelta(days=2):
        return abgerufen < heute
    return abgerufen <= heute - timedelta(days=4)


def sammeln(heute: date, tage: int, zwischenspeicher: dict) -> QuellenErgebnis:
    ergebnis = QuellenErgebnis(NAME, BASIS + "/")
    gelesene_tage = 0
    fehler_tage: list[str] = []
    for versatz in range(tage):
        tag = heute + timedelta(days=versatz)
        try:
            roh = abruf.hole_text(f"{BASIS}/day/{tag.isoformat()}")
            ergebnis.abrufe += 1
        except abruf.AbrufFehler as fehler:
            fehler_tage.append(f"{tag:%d.%m.}: {fehler}")
            if len(fehler_tage) >= 3 and gelesene_tage == 0:
                break  # Seite offenbar ganz weg – nicht 35-mal anklopfen.
            continue
        gelesene_tage += 1
        for url, ort, titel in tagesliste(roh):
            eintrag = zwischenspeicher.get(url)
            if _braucht_neu(eintrag, tag, heute):
                try:
                    details = eventseite(abruf.hole_text(url))
                    ergebnis.abrufe += 1
                    details["abgerufen"] = heute.isoformat()
                    zwischenspeicher[url] = eintrag = details
                except abruf.AbrufFehler:
                    eintrag = eintrag or {}
            event = _baue_event(url, tag, ort, titel, eintrag or {})
            if event:
                ergebnis.events.append(event)
    if gelesene_tage == 0:
        ergebnis.fehler = fehler_tage[0] if fehler_tage else "keine Tagesseite lesbar"
    elif fehler_tage:
        ergebnis.hinweis = f"{len(fehler_tage)} Tagesseiten nicht erreichbar"
    return ergebnis


def _baue_event(url: str, tag: date, ort: str, titel: str, d: dict) -> Event | None:
    if d.get("abgesagt"):
        return None
    beginn = lies_zeit(d.get("start", ""))
    ende = lies_zeit(d.get("end", ""))
    datum = tag
    if beginn is not None:
        # Mehrtägige Events stehen auf jeder Tagesseite; maßgeblich ist der Tag der Liste.
        nacht = partynacht(beginn)
        if nacht == tag or abs((nacht - tag).days) > 1:
            datum = tag
        else:
            datum = nacht
    start = uhrzeit(beginn) if beginn is not None and partynacht(beginn) == datum else ""
    if beginn is not None and beginn.date() < datum:
        start = ""  # mehrtägig: Beginn liegt an einem früheren Tag
    return Event(
        title=d.get("name") or titel,
        date=datum.isoformat(),
        venue=_ortsname(d.get("ort") or ort),
        start=start,
        end=uhrzeit(ende) if ende is not None and start else "",
        address=d.get("adresse", ""),
        tickets=d.get("tickets", ""),
        price=_preis(d.get("preis", "")),
        url=url,
        source=NAME,
        text=d.get("text", ""),
    )


def _preis(roh: str) -> str:
    roh = (roh or "").strip()
    if not roh:
        return ""
    if roh in {"0", "0.0", "0,00"}:
        return "Gratis"
    return f"€{roh}" if re.fullmatch(r"\d+(?:[.,]\d+)?", roh) else roh


# Orte stehen auf oh schon hell oft in Großbuchstaben („GRELLE FORELLE“).
_ORTE = {
    "DAS WERK": "Das Werk",
    "GRELLE FORELLE": "Grelle Forelle",
    "FLUCC": "FLUCC",
    "PRATERSAUNA": "Pratersauna",
    "O - DER KLUB": "O – der Klub",
    "O – DER KLUB": "O – der Klub",
    "KRAMLADEN": "Kramladen",
    "TAGADA CLUB": "Tagada Club",
    "EXIL": "Club Exil",
    "CLUB EXIL": "Club Exil",
    "RHIZ": "rhiz",
    "FLEX": "Flex",
    "PRATERSTRASSE / PRST": "Praterstrasse / PRST",
    "CELESTE": "Celeste",
    "SASS": "SASS",
    "THE LOFT": "The Loft",
    "KASINO AM SCHWARZENBERGPLATZ": "Kasino am Schwarzenbergplatz",
}


def _ortsname(ort: str) -> str:
    ort = saeubern(ort)
    if ort.upper() in _ORTE:
        return _ORTE[ort.upper()]
    if ort.isupper() and len(ort) > 4:
        return " ".join(w.capitalize() if len(w) > 2 else w for w in ort.split())
    return ort
