"""Das Werk – Programmseite des Clubs (Next.js).

Die Seite schickt ihre Daten als „Flight“-Nutzlast mit (``self.__next_f.push([1,"…"])``).
Darin steht ein Feld ``"events":[…]`` mit Titel, Beginn (``dateIso`` in UTC),
Line-up (``actsLine``), Beschreibung und Ticketlink – genau das, was die Karten der
Programmseite zeigen. Die Beschreibungen nennen oft das Genre („HARD BOUNCE & HARD
TECHNO“, „100% Psytrance“), das oh schon hell für dieselben Abende nicht hat.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from .. import abruf
from ..modell import Event, partynacht, saeubern, sichere_url
from . import QuellenErgebnis

NAME = "Das Werk"
URL = "https://www.daswerk.org/program"
ADRESSE = "Spittelauer Lände 12, 1090 Wien"
WIEN = ZoneInfo("Europe/Vienna")


def nutzlast(roh: str) -> str:
    """Alle Flight-Stücke der Seite, entschlüsselt und aneinandergehängt."""
    teile = []
    for stueck in re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', roh, re.S):
        try:
            teile.append(json.loads('"' + stueck + '"'))
        except json.JSONDecodeError:
            continue
    return "".join(teile)


def events_aus(roh: str) -> list[dict]:
    daten = nutzlast(roh)
    gefunden: list[dict] = []
    decoder = json.JSONDecoder()
    for treffer in re.finditer(r'"events":\[', daten):
        try:
            liste, _ = decoder.raw_decode(daten, treffer.end() - 1)
        except json.JSONDecodeError:
            continue
        gefunden.extend(e for e in liste if isinstance(e, dict) and e.get("title"))
    return gefunden


def sammeln(heute: date, tage: int) -> QuellenErgebnis:
    ergebnis = QuellenErgebnis(NAME, URL)
    try:
        roh = abruf.hole_text(URL)
        ergebnis.abrufe += 1
    except abruf.AbrufFehler as fehler:
        ergebnis.fehler = str(fehler)
        return ergebnis
    rohe = events_aus(roh)
    if not rohe:
        ergebnis.fehler = "Programm nicht lesbar (Seitenaufbau geändert?)"
        return ergebnis
    bis = heute + timedelta(days=tage)
    gesehen: set[str] = set()
    for e in rohe:
        try:
            beginn = datetime.fromisoformat(str(e.get("dateIso", "")).replace("Z", "+00:00")).astimezone(WIEN)
        except ValueError:
            continue
        nacht = partynacht(beginn)
        if not (heute <= nacht <= bis):
            continue
        schluessel = f"{nacht}-{e.get('id')}"
        if schluessel in gesehen:
            continue
        gesehen.add(schluessel)
        acts = saeubern(str(e.get("actsLine") or ""))
        ergebnis.events.append(
            Event(
                title=saeubern(str(e.get("title"))),
                date=nacht.isoformat(),
                venue=NAME,
                start=f"{beginn.hour:02d}:{beginn.minute:02d}",
                address=ADRESSE,
                lineup=acts.replace(" // ", ", "),
                url=URL,
                tickets=sichere_url(_ohne_tracking(str(e.get("ticketUrl") or ""))),
                source=NAME,
                text=saeubern(str(e.get("description") or ""), zeilen=True),
            )
        )
    return ergebnis


def _ohne_tracking(url: str) -> str:
    """utm_…, fbclid und Co. aus Ticketlinks entfernen."""
    if "?" not in url:
        return url
    basis, _, abfrage = url.partition("?")
    behalten = [t for t in abfrage.split("&") if t and not re.match(r"(utm_[a-z]+|fbclid|gclid|mc_[a-z]+)=", t)]
    return basis + ("?" + "&".join(behalten) if behalten else "")
