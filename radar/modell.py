"""Gemeinsame Bausteine: das Event, Textwerkzeuge und JSON-LD aus Webseiten."""

from __future__ import annotations

import html
import json
import re
import unicodedata
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta

# Ab dieser Stunde gehört ein Beginn zum selben Kalendertag; davor zur Nacht davor
# (Start Do 01:00 → Partynacht Mittwoch).
NACHT_GRENZE = 6


@dataclass
class Event:
    title: str
    date: str  # Datum der Partynacht, JJJJ-MM-TT
    venue: str = ""
    start: str = ""  # "HH:MM" oder ""
    end: str = ""
    address: str = ""
    lineup: str = ""
    genres: list[str] = field(default_factory=list)
    kind: str = ""  # Kollektiv | Tagsüber | Open Air | Festival | Wöchentlich | Afterhour | ""
    price: str = ""
    free: bool = False
    hard: bool = False
    url: str = ""
    tickets: str = ""
    instagram: str = ""
    note: str = ""
    source: str = ""
    first_seen: str = ""
    updated: str = ""
    id: str = ""
    # Nur zum Einordnen, wird nicht ausgeliefert: Beschreibungstext der Quelle.
    text: str = ""

    def fuer_seite(self) -> dict:
        """Felder, die die Seite bekommt (ohne den langen Quelltext)."""
        daten = asdict(self)
        daten.pop("text", None)
        return daten


def slug(text: str, laenge: int = 40) -> str:
    """„Grelle Forelle – Nacht!“ → „grelle-forelle-nacht“ (nur a–z, 0–9, Bindestrich)."""
    text = text.lower()
    for alt, neu in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"), ("ø", "o"), ("&", " und ")):
        text = text.replace(alt, neu)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text[:laenge].strip("-")


def event_id(datum: str, venue: str, titel: str) -> str:
    return f"{datum}-{slug(venue, 30) or 'ort'}-{slug(titel, 50) or 'event'}"[:90].strip("-")


def html_zu_text(roh: str) -> str:
    """HTML grob in Text verwandeln, Zeilenumbrüche bleiben erhalten."""
    roh = re.sub(r"(?is)<(script|style|svg|noscript)\b.*?</\1>", " ", roh)
    roh = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>|</h\d>", "\n", roh)
    roh = re.sub(r"<[^>]+>", " ", roh)
    return saeubern(html.unescape(roh), zeilen=True)


def saeubern(text: str, zeilen: bool = False) -> str:
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n").replace(" ", " ")
    if not zeilen:
        return re.sub(r"\s+", " ", text).strip()
    text = "\n".join(re.sub(r"[ \t]+", " ", z).strip() for z in text.split("\n"))
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def jsonld_bloecke(roh: str) -> list[dict]:
    """Alle JSON-LD-Objekte einer Seite, @graph und Listen aufgefaltet."""
    gefunden: list[dict] = []
    for block in re.findall(r'(?is)<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', roh):
        block = block.strip()
        try:
            daten = json.loads(block)
        except json.JSONDecodeError:
            # Manche Seiten schreiben rohe Zeilenumbrüche in Zeichenketten.
            try:
                daten = json.loads(re.sub(r"[\r\n\t]+", " ", block))
            except json.JSONDecodeError:
                continue
        stapel = daten if isinstance(daten, list) else [daten]
        while stapel:
            eintrag = stapel.pop(0)
            if isinstance(eintrag, list):
                stapel.extend(eintrag)
            elif isinstance(eintrag, dict):
                if isinstance(eintrag.get("@graph"), list):
                    stapel.extend(eintrag["@graph"])
                else:
                    gefunden.append(eintrag)
    return gefunden


def ist_event_typ(eintrag: dict) -> bool:
    typ = eintrag.get("@type")
    typen = typ if isinstance(typ, list) else [typ]
    return any(isinstance(t, str) and t.endswith("Event") for t in typen)


def lies_zeit(wert: str) -> datetime | None:
    """ISO-Zeit aus JSON-LD; mit oder ohne Zeitzone, mit „Z“."""
    wert = (wert or "").strip()
    if not wert:
        return None
    try:
        return datetime.fromisoformat(wert.replace("Z", "+00:00"))
    except ValueError:
        try:
            return datetime.strptime(wert[:10], "%Y-%m-%d")
        except ValueError:
            return None


def partynacht(beginn: datetime) -> date:
    """Kalenderdatum der Partynacht: Beginn vor 06:00 zählt zur Nacht davor."""
    tag = beginn.date()
    return tag - timedelta(days=1) if beginn.hour < NACHT_GRENZE else tag


def uhrzeit(zeitpunkt: datetime | None, nur_wenn_gesetzt: bool = True) -> str:
    """„23:00“; Mitternacht ohne Zeitangabe (00:00:00 aus reinem Datum) bleibt leer."""
    if zeitpunkt is None:
        return ""
    if nur_wenn_gesetzt and zeitpunkt.tzinfo is None and zeitpunkt.hour == 0 and zeitpunkt.minute == 0:
        return ""
    return f"{zeitpunkt.hour:02d}:{zeitpunkt.minute:02d}"


def adresse_aus_jsonld(ort: dict | str | None) -> tuple[str, str]:
    """(Name, „Straße Nr, PLZ Ort“) aus einem schema.org-Place."""
    if isinstance(ort, list):
        ort = ort[0] if ort else None
    if isinstance(ort, str):
        return saeubern(ort), ""
    if not isinstance(ort, dict):
        return "", ""
    name = saeubern(str(ort.get("name") or ""))
    adr = ort.get("address")
    if isinstance(adr, str):
        return name, saeubern(adr)
    if not isinstance(adr, dict):
        return name, ""
    strasse = saeubern(str(adr.get("streetAddress") or ""))
    plz = saeubern(str(adr.get("postalCode") or ""))
    stadt = saeubern(str(adr.get("addressLocality") or ""))
    hinten = " ".join(t for t in (plz, stadt) if t)
    return name, ", ".join(t for t in (strasse, hinten) if t)


def sichere_url(url: str) -> str:
    url = (url or "").strip()
    return url if re.match(r"^https?://[^\s\"'<>]+$", url) else ""
