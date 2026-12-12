"""volume.at – Eventkalender mit Genre-Etiketten der Veranstalter.

Die Eventsuche der Seite fragt ``POST /api/v0/eventseeker/search/`` mit Datum und
Filtern ab und bekommt fertiges HTML zurück (``{"markup": "…"}``): je Event Titel,
Link (endet auf ``-JJJJ-MM-TT/``), Genres und Ort mit Stadt. Gefiltert wird hier auf
das Genre „Techno“; die Antwort reicht jeweils einige Wochen voraus, deshalb wird ab
mehreren Startdaten gefragt.

Für Wiener Events holt der Sammler zusätzlich die Eventseite (JSON-LD mit Adresse,
„Beginn: 23:00 Uhr“ und Eintritt im Kopfbereich).
"""

from __future__ import annotations

import html
import json
import re
import urllib.request
from datetime import date, timedelta

from .. import abruf
from ..modell import Event, adresse_aus_jsonld, ist_event_typ, jsonld_bloecke, saeubern, sichere_url
from . import QuellenErgebnis

NAME = "volume.at"
BASIS = "https://www.volume.at"
SUCHE = BASIS + "/api/v0/eventseeker/search/"
TECHNO = {"id": 34, "term": "Techno", "type": "genre"}

# Orte, die als „Wien“ zählen (Stadt laut volume.at).
WIEN = {"wien", "vienna", "vösendorf", "voesendorf", "schwechat", "klosterneuburg"}


def suche(tag: date) -> str:
    """Markup der Techno-Suche ab ``tag``."""
    abruf._warten(SUCHE)
    koerper = json.dumps(
        {"date": {"year": tag.year, "month": tag.month, "day": tag.day}, "filters": {"genre": [TECHNO]}}
    ).encode("utf-8")
    anfrage = urllib.request.Request(
        SUCHE,
        data=koerper,
        method="POST",
        headers={
            "User-Agent": abruf.BENUTZER_AGENT,
            "Accept": "application/json",
            "Content-Type": "text/plain;charset=UTF-8",
        },
    )
    try:
        with urllib.request.urlopen(anfrage, timeout=abruf.ZEITLIMIT) as antwort:
            daten = json.loads(antwort.read().decode("utf-8", errors="replace"))
    except Exception as fehler:  # Netz, HTTP, kaputtes JSON: die Quelle fällt aus, der Rest läuft
        raise abruf.AbrufFehler(abruf._beschreibe(fehler)) from fehler
    markup = daten.get("markup") if isinstance(daten, dict) else None
    if not isinstance(markup, str):
        raise abruf.AbrufFehler("unerwartete Antwort der Eventsuche")
    return markup


def karten(markup: str) -> list[dict]:
    """Events aus dem Markup der Eventsuche."""
    gefunden = []
    for block in re.findall(r'(?s)<article class="seeker__result--item.*?</article>', markup):
        titel = re.search(r'(?s)<h2 class="(item__title[^"]*)">\s*<a href="([^"]+)"[^>]*>\s*<span>(.*?)</span>', block)
        if not titel:
            continue
        url = html.unescape(titel.group(2)).strip()
        datum = re.search(r"-(\d{4}-\d{2}-\d{2})/?$", url)
        if not datum:
            continue
        ort = re.search(
            r'(?s)class="item__location location__title"[^>]*>\s*(.*?)\s*</a>\s*<span class="location__address">\s*(.*?)\s*</span>',
            block,
        )
        gefunden.append(
            {
                "url": url,
                "datum": datum.group(1),
                "titel": saeubern(html.unescape(re.sub(r"<[^>]+>", " ", titel.group(3)))),
                "genres": [saeubern(html.unescape(g)) for g in re.findall(r'class="genre term[^"]*"[^>]*>\s*(.*?)\s*</a>', block)],
                "ort": saeubern(html.unescape(ort.group(1))) if ort else "",
                "stadt": saeubern(html.unescape(ort.group(2))) if ort else "",
                # Die Klasse „item__title--canceled“ tragen alle Karten; abgesagt ist nur,
                # was es auch in sichtbarem Text sagt.
                "abgesagt": re.search(r">\s*(?:abgesagt|cancell?ed|verschoben)\s*<", block, re.I) is not None,
            }
        )
    return gefunden


def eventseite(roh: str) -> dict:
    """Adresse, Beginn, Eintritt und Text einer volume-Eventseite."""
    details: dict = {}
    for eintrag in jsonld_bloecke(roh):
        if ist_event_typ(eintrag):
            details["ort"], details["adresse"] = adresse_aus_jsonld(eintrag.get("location"))
            if eintrag.get("isAccessibleForFree") is True:
                details["gratis"] = True
            details["text"] = saeubern(html.unescape(str(eintrag.get("description") or "")), zeilen=True)
            break
    kopf = re.search(r'(?s)<div class="hed__meta">(.*?)<figure', roh)
    kopf_text = saeubern(html.unescape(re.sub(r"<[^>]+>", " ", kopf.group(1)))) if kopf else ""
    beginn = re.search(r"Beginn:\s*(\d{1,2})[:.](\d{2})", kopf_text)
    if beginn:
        details["start"] = f"{int(beginn.group(1)):02d}:{beginn.group(2)}"
    if "Gratis Eintritt" in kopf_text:
        details["gratis"] = True
    preis = re.search(r"(?:Eintritt|VVK|AK)[:\s]*(?:ab\s*)?€?\s*(\d+(?:[.,]\d+)?)\s*(?:€|EUR|Euro)?", kopf_text)
    if preis and not details.get("gratis"):
        details["preis"] = f"€{preis.group(1)}"
    tickets = re.search(r'<a[^>]+href="(https?://[^"]+)"[^>]*>\s*(?:Tickets?|Karten)\b', roh)
    if tickets:
        details["tickets"] = sichere_url(html.unescape(tickets.group(1)))
    return details


def sammeln(heute: date, tage: int, zwischenspeicher: dict) -> QuellenErgebnis:
    ergebnis = QuellenErgebnis(NAME, BASIS + "/events/?genre=techno")
    alle: dict[str, dict] = {}
    fehler: list[str] = []
    for versatz in range(0, tage, 7):
        try:
            markup = suche(heute + timedelta(days=versatz))
            ergebnis.abrufe += 1
        except abruf.AbrufFehler as f:
            fehler.append(str(f))
            if versatz == 0:
                break
            continue
        for karte in karten(markup):
            alle.setdefault(karte["url"], karte)
    if not alle and fehler:
        ergebnis.fehler = fehler[0]
        return ergebnis

    bis = (heute + timedelta(days=tage)).isoformat()
    for url, karte in alle.items():
        if karte["abgesagt"] or not (heute.isoformat() <= karte["datum"] <= bis):
            continue
        if karte["stadt"].lower() not in WIEN:
            continue
        details = zwischenspeicher.get(url)
        if not details or details.get("abgerufen", "") < (heute - timedelta(days=3)).isoformat() or (
            karte["datum"] <= (heute + timedelta(days=2)).isoformat() and details.get("abgerufen", "") < heute.isoformat()
        ):
            try:
                details = eventseite(abruf.hole_text(url))
                ergebnis.abrufe += 1
                details["abgerufen"] = heute.isoformat()
                zwischenspeicher[url] = details
            except abruf.AbrufFehler:
                details = details or {}
        ergebnis.events.append(
            Event(
                title=karte["titel"],
                date=karte["datum"],
                venue=details.get("ort") or karte["ort"],
                start=details.get("start", ""),
                address=details.get("adresse", ""),
                price="Gratis" if details.get("gratis") else details.get("preis", ""),
                free=bool(details.get("gratis")),
                url=url,
                tickets=details.get("tickets", ""),
                source=NAME,
                genres=list(karte["genres"]),
                text=details.get("text", ""),
            )
        )
    if fehler:
        ergebnis.hinweis = f"{len(fehler)} Abfragen gescheitert"
    return ergebnis
