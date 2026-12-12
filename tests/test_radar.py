"""Tests mit nachgebauten Ausschnitten der echten Quellseiten (Aufbau Stand Dezember 2026)."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))

from radar import einordnen, sammeln, seite  # noqa: E402
from radar.modell import Event, event_id, partynacht, slug  # noqa: E402
from radar.quellen import daswerk, ksot, ohschonhell, volume  # noqa: E402

OHS_TAG = """
<osh-main-inner class="fade-in osh-mobile-w-100-p">
  <a href="/date/club-lucia-wien-18-12-2026-vvax-vinyl-only-techno-1-year-anniversary" onclick="showEventDetail('2026-12-18', 21657, this); return false;" class="osh-mobile-d-block">
    <div class="box-wrapper"><article class="p-30">
      <div class="box-header bg-color2 "><h3 class="f-s-18 osh-mobile-f-s-25">Club Lucia</h3></div>
      <div class="box-content p-m-t-10 m-m-b-10 overflow-hidden">VVAX – Vinyl Only Techno - 1 Year Anniversary</div>
    </article></div>
  </a>
  <a href="/date/das-werk-wien-18-12-2026-herzfrequenz-weekender" onclick="showEventDetail('2026-12-18', 21748, this); return false;" class="osh-mobile-d-block">
    <div class="box-wrapper"><article class="p-30">
      <div class="box-header bg-color3 "><h3 class="f-s-18 osh-mobile-f-s-25">DAS WERK</h3></div>
      <div class="box-content small m-b-5 m-m-b-15 p-m-t-10">Herzfrequenz Weekender</div>
      <div class="osh-link-box m-m-b-10">VVK</div>
    </article></div>
  </a>
</osh-main-inner>
"""

OHS_EVENT = """
<script type="application/ld+json">
{"@context":"https://schema.org","@type":"MusicEvent","url":"https://ohschonhell.at/date/x","startDate":"2026-12-18T23:30:00+01:00",
 "name":"VVAX \\u2013 Vinyl Only Techno - 1 Year Anniversary","description":"VVAX | Vinyl Only Techno | 1 Year Anniversary\\r\\n\\r\\nLineup:\\r\\n\\r\\npezel (deep-cut) / AMOVV / CPR0 / Dcascallana\\r\\n\\r\\nOne year of VVAX.",
 "eventStatus":"https://schema.org/EventScheduled","location":{"@type":"Place","name":"Club Lucia","address":{"@type":"PostalAddress","streetAddress":"U-Bahnbogen 24-25","postalCode":"1080","addressLocality":"Wien","addressCountry":"AT"}},
 "endDate":"2026-12-19T05:30:00+01:00","offers":{"@type":"Offer","url":"https://tickets.example/vvax","availability":"https://schema.org/InStock"}}
</script>
<script type="application/ld+json">{"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[]}</script>
"""

WERK_EVENTS = [
    {"id": "a1", "title": "Psytrance Universe", "dateIso": "2026-12-12T22:00:00.000Z", "dateLabel": "SA. 12.12. // 23:00",
     "actsLine": "MAWO // SURINA", "description": "Diesmal mit 100% Psytrance auf beiden Floors!", "ticketUrl": ""},
    {"id": "a2", "title": "Herzfrequenz Weekender", "dateIso": "2026-12-18T22:00:00.000Z", "dateLabel": "FR. 18.12. // 23:00",
     "actsLine": "KØ:LAB // HNAS", "description": "HARD BOUNCE & HARD TECHNO combined with the ART OF DRAG!",
     "ticketUrl": "https://www.herzfrequenz-techno.com/?utm_source=ig&fbclid=abc"},
]


def werk_seite(events: list[dict]) -> str:
    nutzlast = '5:["$","div",null,{"children":["$","$L19",null,{"events":' + json.dumps(events) + "}]}]\n"
    return "<html><body><script>self.__next_f.push([1," + json.dumps(nutzlast) + "])</script></body></html>"


VOLUME_MARKUP = """
<div class="seeker__results">
<article class="seeker__result--item item item--event" data-content-id="1">
  <div class="format__body"><div class="body__title">
    <h2 class="item__title item__title--canceled"> <a href="https://www.volume.at/events/vvax-vinyl-only-techno-1-year-anniversary-2026-12-18/" > <span> VVAX – Vinyl Only Techno - 1 Year Anniversary </span> </a> </h2>
    <a class="genre term " href="https://www.volume.at/events/?genre=techno" title="Techno"> Techno </a>
  </div>
  <div class="body__meta1"> <span> <a class="item__location location__title" href="https://www.volume.at/venues/lucia/"> Lucia </a> <span class="location__address"> Wien </span> </span> </div></div>
</article>
<article class="seeker__result--item item item--event" data-content-id="2">
  <div class="format__body"><div class="body__title">
    <h2 class="item__title item__title--canceled"> <a href="https://www.volume.at/events/christmas-weekend-im-city-beats-2026-12-18/" > <span> Christmas Weekend im City Beats </span> </a> </h2>
    <a class="genre term " href="#"> Techno </a> <a class="genre term " href="#"> Hip-Hop </a>
  </div>
  <div class="body__meta1"> <span> <a class="item__location location__title" href="#"> City Beats </a> <span class="location__address"> Salzburg </span> </span> </div></div>
</article>
</div>
"""

KSOT_SEITE = """
<script type="application/ld+json">{"@context":"https://schema.org","@type":"MusicEvent","name":"THE GRAND NYE | SCHLOSS COBENZL","startDate":"2026-12-31T20:00:00+01:00","endDate":"2027-01-01T05:00:00+01:00","eventStatus":"https://schema.org/EventScheduled","location":{"@type":"Place","name":"Schloss Cobenzl","address":{"@type":"PostalAddress","streetAddress":"Am Cobenzl 94","addressLocality":"Wien","postalCode":"1190","addressCountry":"AT"}},"offers":{"@type":"Offer","price":23.5,"priceCurrency":"EUR","url":"https://ksot.ticket.io/Lr8xCx17/"},"description":"Our annual New Year's Eve tradition returns.","url":"https://ksot.ticket.io/Lr8xCx17/"}</script>
<script type="application/ld+json">{"@context":"https://schema.org","@type":"MusicEvent","name":"KSOT | TABAKFABRIK LINZ","startDate":"2026-12-19T21:00:00+01:00","location":{"@type":"Place","name":"Tabakfabrik Linz","address":{"@type":"PostalAddress","addressLocality":"Linz"}}}</script>
"""


def ev(**felder) -> Event:
    basis = dict(title="Abend", date="2026-12-18", venue="FLUCC", source="oh schon hell")
    basis.update(felder)
    return Event(**basis)


class Grundlagen(unittest.TestCase):
    def test_slug_und_id(self):
        self.assertEqual(slug("Grelle Forelle – Nacht!"), "grelle-forelle-nacht")
        self.assertEqual(slug("Kø:lab Übermaß"), "ko-lab-uebermass")
        self.assertEqual(event_id("2026-12-18", "Das Werk", "Herzfrequenz Weekender"), "2026-12-18-das-werk-herzfrequenz-weekender")

    def test_partynacht(self):
        from datetime import datetime
        self.assertEqual(partynacht(datetime(2026, 12, 19, 1, 0)), date(2026, 12, 18))
        self.assertEqual(partynacht(datetime(2026, 12, 19, 23, 0)), date(2026, 12, 19))
        self.assertEqual(partynacht(datetime(2026, 12, 19, 6, 30)), date(2026, 12, 19))


class Quellen(unittest.TestCase):
    def test_ohschonhell_tagesliste(self):
        liste = ohschonhell.tagesliste(OHS_TAG)
        self.assertEqual(len(liste), 2)
        url, ort, titel = liste[1]
        self.assertTrue(url.startswith("https://ohschonhell.at/date/das-werk"))
        self.assertEqual((ort, titel), ("DAS WERK", "Herzfrequenz Weekender"))

    def test_ohschonhell_eventseite(self):
        d = ohschonhell.eventseite(OHS_EVENT)
        self.assertEqual(d["ort"], "Club Lucia")
        self.assertEqual(d["adresse"], "U-Bahnbogen 24-25, 1080 Wien")
        self.assertEqual(d["tickets"], "https://tickets.example/vvax")
        e = ohschonhell._baue_event("https://ohschonhell.at/date/x", date(2026, 12, 18), "Club Lucia", "VVAX", d)
        self.assertEqual((e.date, e.start, e.end), ("2026-12-18", "23:30", "05:30"))
        self.assertEqual(ohschonhell._ortsname("GRELLE FORELLE"), "Grelle Forelle")

    def test_daswerk(self):
        rohe = daswerk.events_aus(werk_seite(WERK_EVENTS))
        self.assertEqual([e["title"] for e in rohe], ["Psytrance Universe", "Herzfrequenz Weekender"])
        self.assertEqual(daswerk._ohne_tracking("https://x.at/?utm_source=ig&fbclid=abc&id=3"), "https://x.at/?id=3")

    def test_volume_karten(self):
        karten = volume.karten(VOLUME_MARKUP)
        self.assertEqual(len(karten), 2)
        self.assertEqual(karten[0]["datum"], "2026-12-18")
        self.assertEqual(karten[0]["stadt"], "Wien")
        self.assertEqual(karten[1]["genres"], ["Techno", "Hip-Hop"])
        # „item__title--canceled“ steht an jeder Karte und heißt nichts.
        self.assertFalse(karten[0]["abgesagt"])

    def test_ksot_nur_wien(self):
        events = ksot.events_aus(KSOT_SEITE, date(2026, 12, 12), 35)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].venue, "Schloss Cobenzl")
        self.assertEqual(events[0].price, "ab €23,50")
        self.assertEqual(events[0].genres, ["Techno"])


class Einordnen(unittest.TestCase):
    def test_psytrance_raus(self):
        self.assertFalse(einordnen.beurteilen(ev(title="Psytrance Universe", venue="Das Werk", text="100% Psytrance")).aufnehmen)

    def test_hardtechno_rein_und_hart(self):
        u = einordnen.beurteilen(ev(title="Herzfrequenz Weekender", venue="Das Werk", text="HARD BOUNCE & HARD TECHNO"))
        self.assertTrue(u.aufnehmen)
        self.assertEqual(u.genres, ["Hardtechno", "Hard Bounce"])
        self.assertTrue(u.hart)

    def test_house_raus(self):
        self.assertFalse(einordnen.beurteilen(ev(title="Christmas Homecoming", text="RED GROOVE SYSTEM, Techno Ganoven\n\nproper House Music & Groove")).aufnehmen)
        self.assertFalse(einordnen.beurteilen(ev(title="BASS&BUNT", text="Bass House, groovy Tech House, Minimal & Indie")).aufnehmen)

    def test_drum_and_bass_raus(self):
        self.assertFalse(einordnen.beurteilen(ev(title="Drumworks presents Geostatic", venue="Club Lucia", text="Blofeld (Bassdrive)")).aufnehmen)

    def test_ohne_genre_nur_im_techno_club(self):
        self.assertTrue(einordnen.beurteilen(ev(title="15YRS Grelle Forelle", venue="Grelle Forelle", text="Malugi")).unklar)
        self.assertFalse(einordnen.beurteilen(ev(title="Samso Night", venue="SASS", text="Seba / Alice")).aufnehmen)

    def test_volume_etiketten(self):
        self.assertTrue(einordnen.beurteilen(ev(title="NYE 2027", venue="Grelle Forelle", genres=["Techno"], source="volume.at")).aufnehmen)
        self.assertFalse(einordnen.beurteilen(ev(title="Jugo Ürdens", venue="WUK", genres=["Indie Pop", "Techno", "Rap"], source="volume.at")).aufnehmen)

    def test_kein_industrial_aus_architektur(self):
        u = einordnen.beurteilen(ev(title="KSOT Warehouse", genres=["Techno"], text="Industrial architecture, towering ceilings"))
        self.assertNotIn("Industrial", u.genres)
        self.assertFalse(u.hart)

    def test_preis(self):
        self.assertEqual(einordnen.preis("Eintritt: 10,00 EUR <1.00> 15,00 EUR"), ("€10–15", False))
        self.assertEqual(einordnen.preis("Abendkassa: 15€ <00:00> 18€"), ("€15–18", False))
        self.assertEqual(einordnen.preis("Eintritt frei!"), ("Gratis", True))
        self.assertEqual(einordnen.preis("Kommt alle"), ("", False))

    def test_lineup(self):
        self.assertEqual(einordnen.lineup_aus_text("softi, Schlongi2000, DJ SCHELLE\n\nWir gehen in die nächste Runde.", "4girls1deck"),
                         "softi, Schlongi2000, DJ SCHELLE")
        self.assertEqual(einordnen.lineup_aus_text("MAINFLOOR\nSIMULA /Critical Music /UK\nENEI /Critical Music /RU", "Contrast"), "SIMULA, ENEI")
        self.assertEqual(einordnen.lineup_aus_text("Seba [@bastritzberger] / Alice [@v___alice]", "Samso"), "Seba, Alice")
        self.assertEqual(einordnen.lineup_aus_text("Ein langer Satz über Schneeflocken. Und noch einer.", "Freudentaumel"), "")
        self.assertEqual(
            einordnen.lineup_aus_text("VVAX | Vinyl Only Techno | 1 Year Anniversary\n\nLineup:\n\npezel / AMOVV / CPR0", "VVAX – Vinyl Only Techno - 1 Year Anniversary"),
            "pezel, AMOVV, CPR0",
        )

    def test_ausserhalb_wiens(self):
        self.assertEqual(einordnen.ausserhalb_wiens("Marktstraße 13, 2331 Vösendorf"), "Vösendorf")
        self.assertEqual(einordnen.ausserhalb_wiens("Praterstern 5, 1020 Wien"), "")


class Zusammenfuehren(unittest.TestCase):
    def test_gleicher_abend_aus_zwei_quellen(self):
        a = ev(title="VVAX – Vinyl Only Techno - 1 Year Anniversary", venue="Club Lucia", start="23:30", url="https://ohschonhell.at/date/vvax")
        b = ev(title="VVAX – Vinyl Only Techno - 1 Year Anniversary", venue="Lucia", source="volume.at", genres=["Techno"], url="https://www.volume.at/events/vvax/")
        c = ev(title="Anderer Abend", venue="FLUCC")
        ergebnis = sammeln.zusammenfuehren([a, b, c])
        self.assertEqual(len(ergebnis), 2)
        self.assertEqual(ergebnis[0].source, "oh schon hell, volume.at")
        self.assertEqual(ergebnis[0].url, "https://ohschonhell.at/date/vvax")
        self.assertEqual(ergebnis[0].genres, ["Techno"])

    def test_einziger_abend_im_werk(self):
        a = ev(title="Silvester", venue="DAS WERK")
        b = ev(title="Silvester im Werk – New Year Rave", venue="Das Werk", source="Das Werk", text="HARD TECHNO")
        self.assertEqual(len(sammeln.zusammenfuehren([a, b])), 1)

    def test_zuerst_gesehen_bleibt(self):
        r = type("R", (), {})()
        r.events = [ev(title="Synergy", venue="Das Werk", text="TRANCE x HARD TECHNO", date="2026-12-26")]
        vorher = [{"id": "2026-12-26-das-werk-synergy", "first_seen": "2026-12-01"}]
        events = sammeln.auswaehlen([r], date(2026, 12, 12), vorher)
        self.assertEqual(events[0].first_seen, "2026-12-01")
        self.assertEqual(events[0].genres, ["Hardtechno", "Trance"])


class Website(unittest.TestCase):
    def test_bauen(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp)
            daten = {"meta": {"updated_at": "2026-12-12T06:17:00+01:00", "sources": []},
                     "events": [ev(title="</script><b>x</b>", genres=["Techno"]).fuer_seite()]}
            seite.bauen(ziel, daten)
            html = (ziel / "index.html").read_text(encoding="utf-8")
            self.assertNotIn("{{", html)
            self.assertNotIn("</script><b>", html)  # eingebettete Daten können das Skript nicht beenden
            eingebettet = re.search(r'<script type="application/json" id="daten">(.*?)</script>', html, re.S).group(1)
            self.assertEqual(json.loads(eingebettet)["events"][0]["title"], "</script><b>x</b>")
            self.assertNotIn('"text"', eingebettet)
            manifest = json.loads((ziel / "manifest.webmanifest").read_text(encoding="utf-8"))
            self.assertEqual(manifest["display"], "standalone")
            for symbol in manifest["icons"]:
                self.assertTrue((ziel / symbol["src"].split("?")[0]).exists())
            self.assertIn("apple-touch-icon.png?v=", html)
            self.assertIn("schriften/archivo.woff2?v=", (ziel / "sw.js").read_text(encoding="utf-8"))
            self.assertNotIn("fonts.googleapis.com", html)

    def test_demo_kommando(self):
        with tempfile.TemporaryDirectory() as tmp:
            lauf = subprocess.run([sys.executable, str(WURZEL / "rave_radar.py"), "--demo", "--site", tmp],
                                  capture_output=True, text=True, cwd=WURZEL)
            self.assertEqual(lauf.returncode, 0, lauf.stderr)
            self.assertTrue((Path(tmp) / "index.html").exists())


if __name__ == "__main__":
    unittest.main()
