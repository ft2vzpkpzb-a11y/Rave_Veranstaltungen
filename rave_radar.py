#!/usr/bin/env python3
"""Rave-Radar Wien: Events sammeln und die Website bauen.

    python3 rave_radar.py                # Quellen abfragen, Website nach docs/ bauen
    python3 rave_radar.py --nur-bauen    # nur die Seite aus docs/events.json neu bauen
    python3 rave_radar.py --demo         # Layout mit Beispieldaten, ohne Netz
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from radar import sammeln, seite
from radar.modell import Event

WIEN = ZoneInfo("Europe/Vienna")


def lies_json(pfad: Path, standard):
    try:
        return json.loads(pfad.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return standard


def quellen_status(ergebnisse, gezaehlt: dict[str, int]) -> list[dict]:
    liste = []
    for r in ergebnisse:
        if r.ok:
            n = gezaehlt.get(r.name, 0)
            notiz = f"{n} {'Abend' if n == 1 else 'Abende'}"
            if r.hinweis:
                notiz += f" · {r.hinweis}"
        else:
            notiz = f"nicht erreichbar ({r.fehler})"
        liste.append({"name": r.name, "url": r.url, "note": notiz, "ok": r.ok})
    return liste


def sammeln_und_bauen(site: Path, tage: int, cache_datei: Path) -> int:
    jetzt = datetime.now(WIEN).replace(microsecond=0)
    heute = jetzt.date()
    vorher_daten = lies_json(site / "events.json", {})
    vorher = vorher_daten.get("events", []) if isinstance(vorher_daten, dict) else []
    vorher_meta = vorher_daten.get("meta", {}) if isinstance(vorher_daten, dict) else {}
    zwischenspeicher = lies_json(cache_datei, {})

    ergebnisse = sammeln.alle_quellen(heute, tage, zwischenspeicher)
    for r in ergebnisse:
        zustand = "ok" if r.ok else f"FEHLER: {r.fehler}"
        print(f"  {r.name:26} {len(r.events):3} Events, {r.abrufe:3} Abrufe – {zustand}{' – ' + r.hinweis if r.hinweis else ''}")
    if not any(r.ok for r in ergebnisse):
        print("Keine einzige Quelle erreichbar – die Seite bleibt, wie sie ist.", file=sys.stderr)
        return 1

    events = sammeln.auswaehlen(ergebnisse, heute, vorher)
    von, bis = sammeln.zeitraum(heute, tage)
    events = [e for e in events if von <= e.date <= bis]

    # Fällt eine Quelle aus, bleiben ihre Abende vom letzten Lauf stehen.
    ausgefallen = {r.name for r in ergebnisse if not r.ok}
    if ausgefallen:
        neue_ids = {e.id for e in events}
        for alt in vorher:
            quellen = {q.strip() for q in str(alt.get("source", "")).split(",")}
            if quellen & ausgefallen and alt.get("id") not in neue_ids and alt.get("date", "") >= von:
                felder = {k: v for k, v in alt.items() if k in Event.__dataclass_fields__}
                events.append(Event(**felder))
        events.sort(key=lambda e: (e.date, sammeln._startschluessel(e.start), e.title.lower()))

    gezaehlt: dict[str, int] = {}
    for e in events:
        for q in e.source.split(","):
            gezaehlt[q.strip()] = gezaehlt.get(q.strip(), 0) + 1
    kommend = [e for e in events if e.date >= heute.isoformat()]
    neu = [e for e in kommend if e.first_seen == heute.isoformat()]
    meta = {
        "updated_at": jetzt.isoformat(),
        "count": len(kommend),
        "new_count": len(neu),
        "seeded": vorher_meta.get("seeded") or (heute.isoformat() if not vorher else ""),
        "sources": quellen_status(ergebnisse, gezaehlt),
        "note": f"{len(kommend)} kommende Abende, davon {len(neu)} heute neu.",
    }
    if not meta["seeded"]:
        meta.pop("seeded")
    seite.bauen(site, {"meta": meta, "events": [e.fuer_seite() for e in events]})
    (site / "stand.txt").write_text(jetzt.isoformat() + "\n", encoding="utf-8")

    _aufraeumen(zwischenspeicher, heute)
    cache_datei.parent.mkdir(parents=True, exist_ok=True)
    cache_datei.write_text(json.dumps(zwischenspeicher, ensure_ascii=False), encoding="utf-8")
    print(f"Fertig: {len(kommend)} kommende Abende ({len(neu)} neu) → {site}/index.html")
    return 0


def _aufraeumen(zwischenspeicher: dict, heute: date) -> None:
    """Zwischengespeicherte Eventseiten nach 45 Tagen vergessen."""
    grenze = (heute - timedelta(days=45)).isoformat()
    for quelle in zwischenspeicher.values():
        if isinstance(quelle, dict):
            for url in [u for u, d in quelle.items() if not isinstance(d, dict) or d.get("abgerufen", "") < grenze]:
                del quelle[url]


def nur_bauen(site: Path) -> int:
    daten = lies_json(site / "events.json", None)
    if not isinstance(daten, dict):
        print(f"{site}/events.json fehlt – erst sammeln oder --demo verwenden.", file=sys.stderr)
        return 1
    seite.bauen(site, daten)
    print(f"Neu gebaut: {site}/index.html")
    return 0


def demo(site: Path) -> int:
    from radar import demo as beispiel

    jetzt = datetime.now(WIEN).replace(microsecond=0)
    events = beispiel.events(jetzt.date())
    meta = {
        "updated_at": jetzt.isoformat(),
        "count": len(events),
        "new_count": 2,
        "seeded": (jetzt.date() - timedelta(days=30)).isoformat(),
        "sources": [
            {"name": "Beispieldaten", "url": "", "note": "ohne Netz erzeugt", "ok": True},
            {"name": "Resident Advisor", "url": "https://ra.co/events/at/vienna", "note": "nicht erreichbar (HTTP 403)", "ok": False},
        ],
        "note": "Demo",
    }
    seite.bauen(site, {"meta": meta, "events": events})
    print(f"Demo gebaut: {site}/index.html")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--site", default="docs", help="Zielordner der Website (Standard: docs)")
    parser.add_argument("--tage", type=int, default=35, help="wie viele Tage voraus gesucht wird (Standard: 35)")
    parser.add_argument("--cache", default="cache/zwischenspeicher.json", help="Zwischenspeicher für Eventseiten")
    gruppe = parser.add_mutually_exclusive_group()
    gruppe.add_argument("--nur-bauen", action="store_true", help="ohne Abruf aus SITE/events.json bauen")
    gruppe.add_argument("--demo", action="store_true", help="mit Beispieldaten bauen, ohne Netz")
    args = parser.parse_args()
    site = Path(args.site)
    if args.demo:
        return demo(site)
    if args.nur_bauen:
        return nur_bauen(site)
    return sammeln_und_bauen(site, args.tage, Path(args.cache))


if __name__ == "__main__":
    sys.exit(main())
