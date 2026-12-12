"""Kein Sonntag ohne Techno (KSOT) – Ticketshop bei ticket.io.

Die Shopseite trägt je Veranstaltung ein JSON-LD ``MusicEvent`` mit Ort, Zeiten und
Preis. KSOT veranstaltet in ganz Österreich; übernommen werden nur Wiener Termine.
Alles von KSOT ist Techno – das sagt schon der Name.
"""

from __future__ import annotations

import html
from datetime import date, timedelta

from .. import abruf
from ..modell import (
    Event,
    adresse_aus_jsonld,
    ist_event_typ,
    jsonld_bloecke,
    lies_zeit,
    partynacht,
    saeubern,
    sichere_url,
    uhrzeit,
)
from . import QuellenErgebnis

NAME = "Kein Sonntag ohne Techno"
URL = "https://ksot.ticket.io/?lang=de"
WIEN = {"wien", "vienna", "vösendorf", "schwechat"}


def events_aus(roh: str, heute: date, tage: int) -> list[Event]:
    gefunden: list[Event] = []
    bis = heute + timedelta(days=tage)
    for eintrag in jsonld_bloecke(roh):
        if not ist_event_typ(eintrag):
            continue
        ort = eintrag.get("location") if isinstance(eintrag.get("location"), dict) else {}
        stadt = str(((ort or {}).get("address") or {}).get("addressLocality") or "").strip().lower()
        if stadt not in WIEN:
            continue
        beginn = lies_zeit(str(eintrag.get("startDate") or ""))
        if beginn is None:
            continue
        nacht = partynacht(beginn)
        if not (heute <= nacht <= bis) or "Cancelled" in str(eintrag.get("eventStatus") or ""):
            continue
        ende = lies_zeit(str(eintrag.get("endDate") or ""))
        name, adresse = adresse_aus_jsonld(ort)
        angebot = eintrag.get("offers") if isinstance(eintrag.get("offers"), dict) else {}
        preis = angebot.get("price")
        titel = saeubern(html.unescape(str(eintrag.get("name") or "")))
        gefunden.append(
            Event(
                title=titel,
                date=nacht.isoformat(),
                venue=name or titel.split("|")[-1].strip().title(),
                start=uhrzeit(beginn),
                end=uhrzeit(ende),
                address=adresse,
                price=_preis(preis),
                url=sichere_url(str(eintrag.get("url") or "")) or URL,
                tickets=sichere_url(str(angebot.get("url") or "")),
                source=NAME,
                genres=["Techno"],
                text=saeubern(html.unescape(str(eintrag.get("description") or "")), zeilen=True),
            )
        )
    return gefunden


def _preis(wert) -> str:
    try:
        betrag = float(wert)
    except (TypeError, ValueError):
        return ""
    if betrag <= 0:
        return "Gratis"
    text = f"{betrag:.2f}".replace(".", ",").replace(",00", "")
    return f"ab €{text}"


def sammeln(heute: date, tage: int) -> QuellenErgebnis:
    ergebnis = QuellenErgebnis(NAME, "https://ksot.ticket.io/")
    try:
        roh = abruf.hole_text(URL)
        ergebnis.abrufe += 1
    except abruf.AbrufFehler as fehler:
        ergebnis.fehler = str(fehler)
        return ergebnis
    ergebnis.events = events_aus(roh, heute, tage)
    return ergebnis
