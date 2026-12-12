"""Beispieldaten für --demo: zeigt das Layout ohne Netz (alle Termine relativ zu heute)."""

from __future__ import annotations

from datetime import date, timedelta


def events(heute: date) -> list[dict]:
    def tag(n: int) -> str:
        return (heute + timedelta(days=n)).isoformat()

    roh = [
        dict(title="Beispiel: Herzfrequenz Weekender", date=tag(0), start="23:00", end="06:00", venue="Das Werk",
             address="Spittelauer Lände 12, 1090 Wien", lineup="KØ:LAB, HNAS, Ben Parker 030, Crave",
             genres=["Hardtechno", "Hard Bounce"], hard=True, price="€12–18", url="https://www.daswerk.org/program",
             tickets="https://example.org/tickets", source="Das Werk"),
        dict(title="Beispiel: Vinyl Only Techno", date=tag(0), start="23:30", end="05:30", venue="Club Lucia",
             address="U-Bahnbogen 24-25, 1080 Wien", lineup="pezel, AMOVV, CPR0", genres=["Techno"],
             url="https://ohschonhell.at/", source="oh schon hell"),
        dict(title="Beispiel: Gratis-Rave im Bogen", date=tag(1), start="23:00", venue="Kramladen",
             address="Lerchenfeldergürtel 39-40, 1080 Wien", genres=["Techno", "Acid"], kind="Kollektiv",
             price="Gratis", free=True, url="https://ohschonhell.at/", source="oh schon hell"),
        dict(title="Beispiel: Schranz bis Sonntag", date=tag(2), start="23:00", end="08:00", venue="Club Exil",
             address="Marktstraße 13, 2331 Vösendorf", genres=["Schranz", "Hardgroove"], hard=True,
             note="Knapp außerhalb Wiens (Vösendorf).", url="https://ohschonhell.at/", source="oh schon hell"),
        dict(title="Beispiel: Sonntagsrave", date=tag(3), start="14:00", end="22:00", venue="Grelle Forelle",
             address="Spittelauer Lände 12, 1090 Wien", genres=[], kind="Tagsüber",
             note="Genre nicht angegeben – der Club spielt meist Techno.", url="https://ohschonhell.at/",
             source="oh schon hell"),
    ]
    for i, e in enumerate(roh):
        e.setdefault("id", f"demo-{i}")
        e.setdefault("first_seen", heute.isoformat() if i % 2 == 0 else (heute - timedelta(days=5)).isoformat())
    return roh
