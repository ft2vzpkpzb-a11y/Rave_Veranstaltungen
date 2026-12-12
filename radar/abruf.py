"""Webseiten höflich abrufen: eigener Benutzer-Agent, Pause zwischen Anfragen, ein zweiter Versuch.

Nur Standardbibliothek, damit der GitHub-Workflow nichts installieren muss.
"""

from __future__ import annotations

import gzip
import time
import urllib.error
import urllib.request
import zlib

BENUTZER_AGENT = "Mozilla/5.0 (compatible; RaveRadarWien/1.0)"
ZEITLIMIT = 25  # Sekunden je Anfrage
PAUSE = 0.4  # Sekunden zwischen zwei Anfragen an denselben Server

_letzter_abruf: dict[str, float] = {}


class AbrufFehler(Exception):
    """Eine Seite ließ sich nicht laden (Netz, HTTP-Fehler, Zeitüberschreitung)."""


def _server(url: str) -> str:
    return url.split("/")[2] if "://" in url else url


def _warten(url: str) -> None:
    server = _server(url)
    vorher = _letzter_abruf.get(server)
    if vorher is not None:
        rest = PAUSE - (time.monotonic() - vorher)
        if rest > 0:
            time.sleep(rest)
    _letzter_abruf[server] = time.monotonic()


def _entpacken(daten: bytes, kodierung: str) -> bytes:
    kodierung = (kodierung or "").lower()
    if "gzip" in kodierung:
        return gzip.decompress(daten)
    if "deflate" in kodierung:
        try:
            return zlib.decompress(daten)
        except zlib.error:
            return zlib.decompress(daten, -zlib.MAX_WBITS)
    return daten


def hole_text(url: str, versuche: int = 2) -> str:
    """Seite als Text. Wirft AbrufFehler, wenn auch der letzte Versuch scheitert."""
    letzter: Exception | None = None
    for versuch in range(versuche):
        _warten(url)
        anfrage = urllib.request.Request(
            url,
            headers={
                "User-Agent": BENUTZER_AGENT,
                "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
                "Accept-Language": "de-AT,de;q=0.9,en;q=0.7",
                "Accept-Encoding": "gzip, deflate",
            },
        )
        try:
            with urllib.request.urlopen(anfrage, timeout=ZEITLIMIT) as antwort:
                roh = _entpacken(antwort.read(), antwort.headers.get("Content-Encoding", ""))
                zeichensatz = antwort.headers.get_content_charset() or "utf-8"
                return roh.decode(zeichensatz, errors="replace")
        except urllib.error.HTTPError as fehler:
            letzter = fehler
            # 4xx außer 429 wird beim zweiten Versuch nicht besser.
            if 400 <= fehler.code < 500 and fehler.code != 429:
                break
        except (urllib.error.URLError, TimeoutError, OSError) as fehler:
            letzter = fehler
        if versuch + 1 < versuche:
            time.sleep(2 + 3 * versuch)
    raise AbrufFehler(_beschreibe(letzter))


def _beschreibe(fehler: Exception | None) -> str:
    if isinstance(fehler, urllib.error.HTTPError):
        return f"HTTP {fehler.code}"
    if isinstance(fehler, urllib.error.URLError):
        return f"nicht erreichbar ({fehler.reason})"
    if isinstance(fehler, TimeoutError):
        return "Zeitüberschreitung"
    return str(fehler) if fehler else "unbekannter Fehler"
