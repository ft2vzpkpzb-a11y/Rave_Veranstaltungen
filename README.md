# Rave-Radar Wien

Alle Techno- und Hardtechno-Raves in Wien an einem Ort, nach Partynächten sortiert:
Uhrzeit, Club, Line-up, Genres, Preis, Links zu Infos, Tickets und Karte. Filter für
Heute, Wochenende, 7 Tage, „Hard“ und „Gratis“, dazu eine Suche nach Club, DJ oder Genre.

Die Seite ist eine eigenständige Web-App wie die Nachrichtenzusammenfassung: GitHub
sammelt die Events mehrmals täglich selbst ein, GitHub Pages liefert die Seite aus, am
Handy liegt sie mit dem Planeten-Symbol auf dem Home-Bildschirm. Kein Claude-Fenster,
keine Anmeldung, kein Server, keine laufenden Kosten.

```bash
python3 rave_radar.py              # Quellen abfragen, Website nach docs/ bauen
python3 rave_radar.py --demo       # Layout mit Beispieldaten, ohne Netz
python3 rave_radar.py --nur-bauen  # Seite aus docs/events.json neu bauen, ohne Abruf
python3 -m unittest discover -s tests
```

Nur Python-Standardbibliothek (ab 3.11), nichts zu installieren.

## Einrichten (einmalig)

1. **Repository öffentlich machen** – *Settings* → *General* → ganz unten *Danger Zone* →
   *Change visibility* → *Public*. Im kostenlosen GitHub-Plan gibt es Pages nur für
   öffentliche Repositories (mit GitHub Pro darf es privat bleiben). Sichtbar werden
   dann Code und Eventliste – beides ist ohnehin öffentlich zugänglich; Geheimnisse
   enthält das Repository keine.
2. **Pages auf „GitHub Actions“ stellen** – *Settings* → *Pages* → unter *Build and
   deployment* bei *Source* „GitHub Actions“ wählen. Die Vorlagen, die GitHub danach
   anbietet, nicht übernehmen: der Workflow veröffentlicht selbst.
3. **Auf `main` bringen** – geplante Workflows startet GitHub nur vom Standard-Branch.
   Liegt der Stand auf `main`, löst das sofort einen ersten Lauf aus; danach läuft
   alles von selbst.

Danach liegt die Seite hier:

```
https://ft2vzpkpzb-a11y.github.io/Rave_Veranstaltungen/
```

**Auf den Home-Bildschirm legen:** die Adresse am Handy öffnen –
iPhone (Safari): *Teilen* → *Zum Home-Bildschirm*;
Android (Chrome): *⋮* → *Zum Startbildschirm hinzufügen*.
Danach startet das Radar wie eine App ohne Browserleiste, mit dem Planeten-Symbol.

Was die App sonst noch kann:

- **Offline lesbar** – ein Service Worker legt die zuletzt geladene Liste ab, in der
  U-Bahn erscheint also der letzte Stand statt einer Fehlerseite.
- **Frisch beim Zurückkommen** – holt man die App vom Home-Bildschirm wieder hervor,
  lädt sie im Hintergrund die neueste Liste nach.
- **„NEU“** markiert Abende, die seit gestern dazugekommen sind.
- Filter und Stil bleiben gespeichert, die Suche nicht.

**Neues Symbol übernehmen:** Neue Bilder bekommen eine neue Adresse (`favicon-32.png?v=…`),
Safari holt sie beim Neuladen. Ein schon abgelegtes Home-Bildschirm-Symbol tauscht iOS
nicht aus: entfernen und neu hinzufügen.

## Wann aktualisiert wird

Der Workflow *Rave-Radar aktualisieren* (`.github/workflows/radar.yml`) läuft dreimal
täglich, im Winter gegen 05:17, 12:17 und 18:17 Wiener Zeit, im Sommer eine Stunde
später. GitHub startet geplante Läufe oft verspätet; über *Actions* → *Rave-Radar
aktualisieren* → *Run workflow* lässt sich jederzeit von Hand nachladen.

Jeder Lauf:

1. fragt die Quellen für heute bis in 35 Tagen ab,
2. führt doppelte Einträge zusammen (derselbe Abend steht oft in mehreren Quellen),
3. behält nur Techno-Abende (siehe unten),
4. schreibt `docs/` – Seite und `events.json` – ins Repository und veröffentlicht sie.

Fällt eine Quelle aus, bleiben ihre Abende vom letzten Lauf stehen, und die Seite zeigt
bei „Durchsuchte Quellen“, welche Quelle nicht erreichbar war. Scheitern alle Quellen,
bricht der Lauf ab und die Seite bleibt unverändert.

> Ruht ein öffentliches Repository 60 Tage ganz, schaltet GitHub geplante Workflows ab.
> Dann im Actions-Tab den Workflow wieder aktivieren.

## Quellen

| Quelle | Was sie liefert |
|---|---|
| [oh schon hell](https://ohschonhell.at/) | Rückgrat: der Wiener Elektronik-Kalender, auch kleine Kollektive. Tagesseiten `/day/JJJJ-MM-TT`, je Event Zeiten, Ort, Adresse, Line-up und Ticketlink (JSON-LD). Keine Genres. |
| [Das Werk](https://www.daswerk.org/program) | Programm des Clubs mit Beschreibungen, die oft das Genre nennen („HARD BOUNCE & HARD TECHNO“). |
| [volume.at](https://www.volume.at/events/?genre=techno) | Events mit Genre-Etikett „Techno“ der Veranstalter, nur Wien und Umgebung. |
| [Kein Sonntag ohne Techno](https://ksot.ticket.io/) | Ticketshop von KSOT, nur Wiener Termine. |

Eventseiten, die schon gelesen wurden, merkt sich der Workflow (Zwischenspeicher über
`actions/cache`): bald stattfindende Abende werden täglich neu gelesen, spätere alle vier
Tage. Ein Lauf braucht so meist unter einer Minute.

Nicht dabei: **Resident Advisor** sperrt automatische Abrufe (HTTP 403), und was nur in
Instagram-Stories, per Telegram oder in geschlossenen Gruppen angekündigt wird, ist für
das Radar unsichtbar.

## Woran das Radar Techno erkennt

oh schon hell nennt keine Genres. `radar/einordnen.py` liest deshalb Titel,
Beschreibung, Ticketlink und die Etiketten von volume.at/KSOT:

- **Dafür** sprechen Techno, Hardtechno, Schranz, Hardgroove, (Hard) Bounce, Hard House,
  Acid, Industrial, Tekno, Hardtek, Hardcore, Melodic/Dark Techno, Peak Time – schwächer
  auch Trance, Hypnotic, Oldschool und das Wort „Rave“.
- **Dagegen** sprechen Psytrance, Drum & Bass, Dubstep, House und Tech House, Disco,
  Hip-Hop/Afro/Latin, Pop/Indie/Retro, Hardstyle, Konzerte.
- Treffer im Titel oder in einem Etikett zählen dreimal so viel wie im Text. Aufgenommen
  wird, was mehr für Techno spricht als dagegen.
- **Ohne jedes Stil-Wort** kommt ein Abend nur aus Clubs, die fast nur Techno spielen
  (Das Werk, Grelle Forelle, Club Exil, Kramladen) – mit dem Hinweis „Genre nicht
  angegeben“. Die Liste steht in `TECHNO_CLUBS`.
- **„HARD“** (gelber Warnstreifen) bekommen Hardtechno, Schranz, Hardgroove, Bounce,
  Hard House, Industrial, Tekno, Hardtek und Hardcore.

Die Regeln sind bewusst eher streng: lieber ein unklarer Abend zu wenig als lauter
House-Nächte in der Liste. Gemischte Abende bekommen einen Hinweis („Auch Drum & Bass.“).

## Dateien

```
rave_radar.py            Aufruf: sammeln und bauen
radar/quellen/           je Quelle ein Modul (oh schon hell, Das Werk, volume.at, KSOT)
radar/einordnen.py       Genres, „hart“, Art des Abends, Preis, Line-up
radar/sammeln.py         Quellen abfragen, Doppelte zusammenführen, „zuerst gesehen“
radar/seite.py           Website bauen: index.html, events.json, Manifest, Service Worker
vorlage/index.html       Gestaltung und Bedienung der Seite (aus dem früheren Claude-Artefakt)
assets/                  App-Symbole aus assets/vorlage-1024.jpg, Schriften (SIL OFL)
werkzeug/symbole.py      Symbole aus einer neuen Vorlage erzeugen (braucht Pillow)
docs/                    die veröffentlichte Website (schreibt der Workflow)
tests/                   Tests mit nachgebauten Ausschnitten der Quellseiten
```
