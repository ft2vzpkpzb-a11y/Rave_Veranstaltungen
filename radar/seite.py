"""Die Website bauen: index.html mit eingebetteter Eventliste, events.json und die
Dateien, die aus der Seite eine App auf dem Home-Bildschirm machen.

Manifest und Service Worker sorgen dafür, dass die Seite nach „Zum Home-Bildschirm“
wie eine App ohne Browserleiste startet und offline die zuletzt geladene Liste zeigt.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from functools import lru_cache
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
ASSETS = WURZEL / "assets"
VORLAGE = WURZEL / "vorlage" / "index.html"

TITEL = "Rave-Radar Wien"
KURZNAME = "Rave-Radar"
FARBE_HELL = "#e5e7eb"
FARBE_DUNKEL = "#111318"

# Diese Dateien landen neben index.html. Das Symbol stammt aus der 1024-px-Vorlage
# assets/vorlage-1024.jpg; alle Größen sind daraus verkleinert.
DATEIEN = [
    "icon-192.png",
    "icon-512.png",
    "icon-maskable-512.png",
    "apple-touch-icon.png",
    "favicon-32.png",
    "favicon.ico",
    "kopf-symbol.png",
    "schriften/archivo.woff2",
    "schriften/martian-mono.woff2",
    "schriften/unbounded.woff2",
]


@lru_cache(maxsize=None)
def adresse(name: str) -> str:
    """Dateiname mit Prüfsumme, etwa ``favicon-32.png?v=1a2b3c4d``.

    Safari merkt sich Symbole unter ihrer Adresse; mit der Prüfsumme bekommt jedes
    neue Bild eine neue Adresse und wird frisch geladen.
    """
    datei = ASSETS / name
    if not datei.exists():
        return name
    return f"{name}?v={hashlib.sha256(datei.read_bytes()).hexdigest()[:8]}"


def kopfzeilen() -> str:
    return "\n".join(
        [
            '<link rel="manifest" href="manifest.webmanifest">',
            f'<meta name="theme-color" media="(prefers-color-scheme: light)" content="{FARBE_HELL}">',
            f'<meta name="theme-color" media="(prefers-color-scheme: dark)" content="{FARBE_DUNKEL}">',
            f'<link rel="icon" href="{adresse("favicon-32.png")}" sizes="32x32" type="image/png">',
            f'<link rel="icon" href="{adresse("favicon.ico")}" sizes="any">',
            f'<link rel="apple-touch-icon" href="{adresse("apple-touch-icon.png")}">',
            '<meta name="apple-mobile-web-app-capable" content="yes">',
            '<meta name="mobile-web-app-capable" content="yes">',
            f'<meta name="apple-mobile-web-app-title" content="{KURZNAME}">',
            '<meta name="apple-mobile-web-app-status-bar-style" content="default">',
            '<meta name="format-detection" content="telephone=no">',
        ]
    )


def manifest() -> str:
    return json.dumps(
        {
            "name": TITEL,
            "short_name": KURZNAME,
            "description": "Techno- und Hardtechno-Raves in Wien, nach Nächten sortiert",
            "start_url": "./",
            "scope": "./",
            "display": "standalone",
            "orientation": "portrait-primary",
            "lang": "de",
            "background_color": "#000000",
            "theme_color": FARBE_HELL,
            "icons": [
                {"src": adresse("icon-192.png"), "sizes": "192x192", "type": "image/png"},
                {"src": adresse("icon-512.png"), "sizes": "512x512", "type": "image/png"},
                {"src": adresse("icon-maskable-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
            ],
        },
        ensure_ascii=False,
        indent=2,
    )


# Netz zuerst: online immer die frische Liste, offline die zuletzt geladene.
_SW_VORLAGE = """
const CACHE = 'rave-radar-__VERSION__';
const VORRAT = __VORRAT__;

self.addEventListener('install', (e) => {
  e.waitUntil(
    caches.open(CACHE).then((cache) =>
      Promise.all(VORRAT.map((pfad) => cache.add(pfad).catch(() => {})))
    )
  );
  self.skipWaiting();
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((namen) => Promise.all(namen.filter((n) => n !== CACHE).map((n) => caches.delete(n))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (e) => {
  if (e.request.method !== 'GET' || new URL(e.request.url).origin !== self.location.origin) return;
  e.respondWith(
    fetch(e.request)
      .then((antwort) => {
        if (antwort.ok) {
          const kopie = antwort.clone();
          caches.open(CACHE).then((cache) => cache.put(e.request, kopie));
        }
        return antwort;
      })
      .catch(() =>
        caches.match(e.request, { ignoreSearch: e.request.mode === 'navigate' }).then(
          (treffer) => treffer || (e.request.mode === 'navigate' ? caches.match('./index.html') : undefined)
        )
      )
  );
});
""".strip()


def service_worker() -> str:
    vorrat = ["./", "./index.html", "./events.json", "./manifest.webmanifest"] + [
        f"./{adresse(n)}" for n in DATEIEN if n != "favicon.ico"
    ]
    version = hashlib.sha256(json.dumps(vorrat).encode()).hexdigest()[:8]
    return _SW_VORLAGE.replace("__VORRAT__", json.dumps(vorrat)).replace("__VERSION__", version)


def _json_fuer_skript(daten: dict) -> str:
    """JSON so, dass es in <script> nichts vorzeitig beendet."""
    text = json.dumps(daten, ensure_ascii=False, separators=(",", ":"))
    return text.replace("</", "<\\/").replace("<!--", "<\\!--").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def html(daten: dict) -> str:
    vorlage = VORLAGE.read_text(encoding="utf-8")
    seite = vorlage.replace("{{kopf}}", kopfzeilen())
    seite = re.sub(r"\{\{asset:([^}]+)\}\}", lambda m: adresse(m.group(1)), seite)
    return seite.replace("{{daten}}", _json_fuer_skript(daten))


def bauen(ziel: Path, daten: dict) -> list[str]:
    """Website nach ``ziel`` schreiben; gibt die geschriebenen Dateien zurück."""
    ziel.mkdir(parents=True, exist_ok=True)
    geschrieben = []

    def schreibe(name: str, inhalt: str) -> None:
        pfad = ziel / name
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_text(inhalt, encoding="utf-8")
        geschrieben.append(name)

    schreibe("index.html", html(daten))
    schreibe("events.json", json.dumps(daten, ensure_ascii=False, indent=1) + "\n")
    schreibe("manifest.webmanifest", manifest() + "\n")
    schreibe("sw.js", service_worker() + "\n")
    schreibe(".nojekyll", "")
    for name in DATEIEN:
        quelle = ASSETS / name
        if quelle.exists():
            (ziel / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(quelle, ziel / name)
            geschrieben.append(name)
    return geschrieben
