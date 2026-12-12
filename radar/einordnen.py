"""Genres, „hart“, Art des Abends, Preis und Line-up aus den Texten der Quellen ableiten.

oh schon hell nennt keine Genres. Entschieden wird deshalb nach Schlagwörtern in Titel,
Beschreibung und den Genre-Etiketten von volume.at/KSOT:

* Techno-Wörter (Techno, Hardtechno, Schranz, Bounce …) sprechen dafür,
* Wörter anderer Stile (Psytrance, Drum & Bass, House, Hip-Hop …) dagegen.

Ein Treffer im Titel oder in einem Etikett zählt dreimal so viel wie einer im Text.
Aufgenommen wird, was mehr für Techno spricht als dagegen. Ohne jedes Stil-Wort wird
ein Abend nur aufgenommen, wenn er in einem Club stattfindet, der fast nur Techno
spielt – dann mit dem Hinweis „Genre nicht angegeben“.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .modell import Event, saeubern, slug

# Reihenfolge = Reihenfolge der Etiketten auf der Seite.
GENRES = [
    "Techno", "Hardtechno", "Schranz", "Hardgroove", "Hard Bounce", "Bounce", "Hard House",
    "Acid", "Industrial", "Tekno", "Hardtek", "Hardcore", "Trance", "Melodic Techno",
    "Dark Techno", "Hypnotic", "Peak Time", "Oldschool", "Psytech", "Live",
]
HART = {"Hardtechno", "Schranz", "Hardgroove", "Hard Bounce", "Bounce", "Hard House", "Industrial", "Tekno", "Hardtek", "Hardcore"}

# (Genre, Muster, Gewicht). Gewicht 1 = eindeutig Techno-Familie, 0.5 = nur ein Hinweis.
_TECHNO: list[tuple[str, str, float]] = [
    ("Hardtechno", r"hard[\s\-]*techno|hardtechno", 1),
    ("Schranz", r"schranz", 1),
    ("Hardgroove", r"hard[\s\-]*groove", 1),
    ("Hard Bounce", r"hard[\s\-]*bounce", 1),
    ("Bounce", r"(?<!hard )(?<!hard-)(?<!hard)\bbounce\b", 1),
    ("Hard House", r"hard[\s\-]*house", 1),
    ("Acid", r"\bacid\b(?![\s\-]*jazz)", 1),
    ("Industrial", r"industrial[\s\-]*(?:techno|rave|sound|beats)|\bindustrial\b(?=\s*[,/|&·•]|\s*$)", 1),
    ("Tekno", r"\btekno\b|free[\s\-]*tekno", 1),
    ("Hardtek", r"hardtek", 1),
    ("Hardcore", r"\bhardcore\b|gabber|frenchcore|\buptempo\b", 1),
    ("Melodic Techno", r"melodic[\s\-]*techno", 1),
    ("Dark Techno", r"dark[\s\-]*techno", 1),
    ("Peak Time", r"peak[\s\-]*time", 1),
    ("Psytech", r"psytech|psy[\s\-]tech\b", 1),
    ("Techno", r"techno(?![\s\-]*(?:ganoven|parade))", 1),
    ("Trance", r"(?<!psy)(?<!psy-)(?<!psy )\btrance\b", 0.5),
    ("Hypnotic", r"\bhypnotic\b", 0.5),
    ("Oldschool", r"old[\s\-]*school", 0.5),
]
_RAVE = r"\braves?\b"

# Andere Stile. Gewicht wie oben.
_ANDERE: list[tuple[str, str]] = [
    ("Psytrance", r"psy[\s\-]*trance|\bgoa\b|\bpsy\b(?![\s\-]*tech)|full[\s\-]*on\b|forest[\s\-]*psy|progressive[\s\-]*psy"),
    ("Drum & Bass", r"drum\s*(?:&|and|n|'n'|’n’)\s*bass|\bdnb\b|\bd&b\b|d'n'b|\bjungle\b|neurofunk|liquid[\s\-]*funk"
                    r"|critical music|ram records|hospital records|metalheadz|bassdrive|liquicity|drumworks"),
    ("Dubstep/Bass", r"dubstep|\briddim\b|bass[\s\-]*music|uk[\s\-]*garage|\bukg\b|bass[\s\-]*house"),
    ("House", r"(?<!hard )(?<!hard-)(?<!hard)(?<!tech )(?<!tech-)(?<!tech)(?<!bass )(?<!bass-)\bhouse\b|\bhousy\b"),
    ("Tech House", r"tech[\s\-]*house"),
    ("Progressive", r"\bprogressive\b(?![\s\-]*(?:techno|psy))"),
    ("Disco/Funk", r"\bdisco\b|nu[\s\-]*disco|\bboogie\b|\bfunk\b|\bsoul\b"),
    ("Hip-Hop/Afro/Latin", r"hip[\s\-]*hop|\brap\b|r&b|\brnb\b|afrobeats?|amapiano|reggaeton|dancehall|\blatin\b|baile|kizomba|salsa|bachata"),
    ("Pop/Indie/Retro", r"\bpop\b|\bindie\b|\bcharts?\b|schlager|2000er|90er|80er|\b(?:90|80|2000|2010)s\b|ü30|after[\s\-]*work"),
    ("Hardstyle", r"hardstyle|raw[\s\-]*style|\bhardstyle\b"),
    ("Konzert/Sonstiges", r"\bkonzert\b|\bjazz\b|\bswing\b|\btango\b|karaoke|\bmetal\b|\bpunk\b|\brock\b|lesung|\bedm\b|\bambient\b|\bdrone\b|\bgoth|\bebm\b|hyperpop"),
]

# Diese anderen Stile werden bei gemischten Abenden im Hinweis genannt („Auch House.“).
_IM_HINWEIS = {"Psytrance", "Drum & Bass", "Dubstep/Bass", "House", "Tech House", "Progressive", "Disco/Funk", "Hardstyle"}

# Etiketten von volume.at → Genre der Seite (None = anderer Stil, "" = neutral).
_ETIKETTEN = {
    "techno": "Techno", "hard techno": "Hardtechno", "hardtechno": "Hardtechno", "schranz": "Schranz",
    "hardcore": "Hardcore", "hardcore electronic": "Hardcore", "acid": "Acid", "trance": "Trance",
    "melodic techno": "Melodic Techno", "industrial": "Industrial", "minimal": "", "electronic": "",
    "electro": "", "breaks": "", "breakbeat": "",
}

# Clubs, die fast nur Techno spielen: hier zählt ein Abend ohne Stil-Angabe als Techno.
TECHNO_CLUBS = {"das werk", "grelle forelle", "club exil", "exil", "kramladen"}

# Bekannte wöchentliche Reihen.
_WOECHENTLICH = r"rave am mittwoch|recharge wednesdays|jeden (?:montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag)|every (?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)|\bweekly\b|wöchentlich"


@dataclass
class Urteil:
    aufnehmen: bool
    genres: list[str] = field(default_factory=list)
    hart: bool = False
    pro: float = 0
    contra: float = 0
    andere: list[str] = field(default_factory=list)
    unklar: bool = False


def _treffer(muster: str, text: str) -> bool:
    return re.search(muster, text, re.IGNORECASE) is not None


def beurteilen(event: Event) -> Urteil:
    titel = event.title
    text = "\n".join(t for t in (event.text, event.lineup) if t)
    links = " ".join(u.split("?")[0] for u in (event.tickets, event.url) if u)
    gefunden: dict[str, float] = {}
    pro = contra = 0.0
    andere: list[str] = []

    for etikett in event.genres:
        schluessel = etikett.strip().lower()
        if schluessel in _ETIKETTEN:
            genre = _ETIKETTEN[schluessel]
            if genre:
                gewicht = 3 * (0.5 if genre == "Trance" else 1)
                gefunden[genre] = gefunden.get(genre, 0) + gewicht
                pro += gewicht
        else:
            contra += 3
            andere.append(etikett)

    for genre, muster, gewicht in _TECHNO:
        punkte = 0.0
        if _treffer(muster, titel):
            punkte += 3 * gewicht
        if _treffer(muster, text):
            punkte += gewicht
        if punkte:
            gefunden[genre] = gefunden.get(genre, 0) + punkte
            pro += punkte
    # „Techno“ steckt auch in „Hard Techno“, „Melodic Techno“: nicht doppelt zählen.
    if "Techno" in gefunden and not _treffer(r"(?<!hard )(?<!hard-)(?<!hard)(?<!melodic )(?<!dark )techno", f"{titel}\n{text}"):
        if not any(e.strip().lower() == "techno" for e in event.genres):
            pro -= gefunden.pop("Techno")
    # Schwacher Hinweis ohne Genre: „techno“ im Link (z. B. herzfrequenz-techno.com).
    if not gefunden and _treffer(r"techno", links):
        pro += 0.5

    if _treffer(_RAVE, titel):
        pro += 1
    elif _treffer(_RAVE, text):
        pro += 0.5

    for name, muster in _ANDERE:
        punkte = (3 if _treffer(muster, titel) else 0) + (1 if _treffer(muster, text) else 0)
        if punkte:
            contra += punkte
            andere.append(name)

    genres = [g for g in GENRES if g in gefunden]
    hart = bool(HART & set(genres))
    if (pro > contra and pro >= 1) or (pro > 0 and contra == 0):
        return Urteil(True, genres, hart, pro, contra, andere, unklar=not genres)
    if pro == 0 and contra == 0 and _ortsschluessel(event.venue) in TECHNO_CLUBS:
        return Urteil(True, [], False, pro, contra, andere, unklar=True)
    return Urteil(False, genres, hart, pro, contra, andere)


def _ortsschluessel(venue: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-zäöüß ]", " ", (venue or "").lower())).strip()


def art(event: Event) -> str:
    alles = f"{event.title}\n{event.text}"
    if _treffer(r"\bfestival\b", event.title):
        return "Festival"
    if _treffer(r"open[\s\-]*air", alles):
        return "Open Air"
    if _treffer(r"after[\s\-]*hour|morning dance|morgengymnastik", alles):
        return "Afterhour"
    beginn = re.match(r"(\d{2}):", event.start or "")
    if beginn and 6 <= int(beginn.group(1)) < 18:
        return "Tagsüber"
    if _treffer(_WOECHENTLICH, alles) and not _treffer(r"\bspecial\b", event.title):
        return "Wöchentlich"
    if _treffer(r"\bkollektiv\b|\bcollective\b", alles):
        return "Kollektiv"
    return ""


_BETRAG = r"(\d{1,3}(?:[.,]\d{1,2})?)"


def preis(text: str) -> tuple[str, bool]:
    """(„€10–15“ / „Gratis“ / „“, frei?) aus dem Beschreibungstext."""
    if _treffer(r"eintritt\s*(?:frei|gratis)|freier eintritt|free entry|free admission|gratis eintritt|admission free|\bfree\b\s*(?:entry|party)", text):
        return "Gratis", True
    betraege: list[float] = []
    for zeile in text.split("\n"):
        if not _treffer(r"€|eur\b|euro", zeile):
            continue
        for wert in re.findall(_BETRAG + r"\s*(?:€|eur\b|euro)", zeile, re.IGNORECASE) + re.findall(
            r"€\s*" + _BETRAG, zeile
        ):
            try:
                betrag = float(wert.replace(",", "."))
            except ValueError:
                continue
            if 0 < betrag < 300:
                betraege.append(betrag)
    if _treffer(r"spendenbasis|pay what you (?:can|want)|donation", text) and not betraege:
        return "Spende", False
    if not betraege:
        return "", False

    def zahl(b: float) -> str:
        return (f"{b:.2f}".replace(".", ",")).replace(",00", "")

    tief, hoch = min(betraege), max(betraege)
    return (f"€{zahl(tief)}" if tief == hoch else f"€{zahl(tief)}–{zahl(hoch)}"), False


_FLOOR = re.compile(
    r"^(?:main\s*floor|mainfloor|main|kitchen|floor\s*\d+|\d+(?:st|nd|rd|th)\s*floor|second floor|"
    r"area\s*\d+|line[\s\-]*up:?|lineup:?|timetable:?|djs?:?|support:?|residents?:?)$",
    re.IGNORECASE,
)


def lineup_aus_text(text: str, titel: str) -> str:
    """Line-up aus dem Beschreibungstext, wenn er so beginnt oder es „Line-up:“ ankündigt."""
    if not text:
        return ""
    absaetze = [a.strip() for a in re.split(r"\n\s*\n", text) if a.strip()]
    kandidaten: list[str] = []
    for i, absatz in enumerate(absaetze):
        if _treffer(r"^line[\s\-]*up\s*:?\s*$", absatz) and i + 1 < len(absaetze):
            kandidaten.append(absaetze[i + 1])
        else:
            nach = re.match(r"(?is)^line[\s\-]*up\s*:\s*(.+)$", absatz)
            if nach:
                kandidaten.append(nach.group(1))
    if absaetze:
        kandidaten.insert(0, absaetze[0])
    titel_slug = slug(titel, 200)
    for kandidat in kandidaten:
        zeilen = [z.strip(" -–•·|") for z in kandidat.split("\n") if z.strip(" -–•·|")]
        zeilen = [z for z in zeilen if not _FLOOR.match(z)]
        if not zeilen or any(len(z) > 90 or "http" in z.lower() or "www." in z.lower() for z in zeilen):
            continue
        if any(re.search(r"[.!?…](?:\s|$)", z) and not re.search(r"\b(?:feat|ft|pres|vs|b2b|dj)\.", z, re.I) for z in zeilen):
            continue
        namen: list[str] = []
        for zeile in zeilen:
            zeile = re.sub(r"\s*\[@[^\]]*\]", "", zeile)  # „Seba [@handle]“ → „Seba“
            if re.search(r"\s/\S", zeile):
                namen.append(zeile.split(" /")[0])  # „SIMULA /Critical Music /UK“ → „SIMULA“
            elif zeile.count(" / ") >= 1 or zeile.count("//") >= 1:
                namen += re.split(r"\s*//?\s+", zeile)
            else:
                namen.append(zeile)
        verbunden = ", ".join(n.strip() for n in namen if n.strip())
        verbunden = saeubern(re.sub(r"(?:,\s*){2,}", ", ", verbunden)).strip(" ,")
        kandidat_slug = slug(verbunden, 200)
        if not verbunden or kandidat_slug == titel_slug or (len(kandidat_slug) > 8 and kandidat_slug in titel_slug):
            continue
        if len(verbunden) > 260:
            verbunden = verbunden[:257].rsplit(",", 1)[0] + " …"
        return verbunden
    return ""


def ausserhalb_wiens(adresse: str) -> str:
    """Ortsname, wenn die Adresse eine PLZ außerhalb Wiens hat (z. B. Vösendorf)."""
    treffer = re.search(r"\b(\d{4})\s+([A-Za-zÄÖÜäöüß.\- ]+)", adresse or "")
    if not treffer:
        return ""
    plz, ort = treffer.group(1), treffer.group(2).strip()
    if re.fullmatch(r"1(?:0[1-9]|1\d|2[0-3])0", plz):
        return ""
    return ort


def anwenden(event: Event) -> bool:
    """Felder des Events ausfüllen; False, wenn es kein Techno-Abend ist."""
    urteil = beurteilen(event)
    if not urteil.aufnehmen:
        return False
    event.genres = urteil.genres
    event.hard = urteil.hart
    if not event.kind:
        event.kind = art(event)
    if not event.price or not event.free:
        betrag, frei = preis(event.text)
        if frei:
            event.price, event.free = "Gratis", True
        elif betrag and not event.price:
            event.price = betrag
    if event.price.lower() == "gratis":
        event.free = True
    if not event.lineup:
        event.lineup = lineup_aus_text(event.text, event.title)
    hinweise = [h for h in [event.note] if h]
    draussen = ausserhalb_wiens(event.address)
    if draussen:
        hinweise.append(f"Knapp außerhalb Wiens ({draussen}).")
    if urteil.unklar:
        if _ortsschluessel(event.venue) in TECHNO_CLUBS:
            hinweise.append("Genre nicht angegeben – der Club spielt meist Techno.")
        else:
            hinweise.append("Genre nicht eindeutig angegeben.")
    else:
        auch = [a for a in dict.fromkeys(urteil.andere) if a in _IM_HINWEIS]
        if "Tech House" in auch and "House" in auch:
            auch.remove("Tech House")
        if auch:
            hinweise.append("Auch " + ", ".join(auch) + ".")
    event.note = " ".join(hinweise)
    return True
