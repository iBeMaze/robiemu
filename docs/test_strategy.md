# Teststrategie RobiEmu

> **Status:** Entwurf (Prompt 003), wartet auf Review durch den Benutzer.
> Bezug: TST-01…05 in [`requirements.md`](requirements.md), ADR-05/12/13.

## 1. Grundsätze

- **Doctests sind Pflicht** für alle Funktionen und Methoden der
  Business-Logik (Model, `commands`, `tcp.protocol`, `web.messages`,
  `scene_io`, `config`-Parsing). Sie dokumentieren das Verhalten
  gleichzeitig mit Beispielen.
- **Testpyramide:** viele schnelle Doctests und Unit-Tests, einige
  Integrationstests, wenige langsame End-to-End-Tests.
- **Deterministisch:** Model-Tests verwenden feste `dt`, keine Uhr und keinen
  Zufall (ADR-04/05). Gleitkommavergleiche runden (`round(x, 3)`) oder
  verwenden `math.isclose`.
- **Keine erfundenen Ergebnisse:** Im Prompt-Tagebuch stehen nur tatsächlich
  ausgeführte Testläufe mit ihrer echten Ausgabe.
- **Test zuerst bei Blattfunktionen:** Docstring und Doctest werden vor bzw.
  zusammen mit der Implementierung geschrieben (KURS Kap. 5).

## 2. Testebenen

| Ebene | Gegenstand | Werkzeug | Ort | Laufzeit |
|-------|-----------|----------|-----|----------|
| Doctest | **alle** Funktionen, Methoden und Klassen der Business-Logik inkl. privater (`_name`) | `pytest` (Doctests aktiviert) | im Quellcode | < 1 s |
| Unit | Fälle, die als Doctest unübersichtlich wären (z. B. Tabellen von Grenzfällen, Szenarien über mehrere Schritte) | `pytest` | `tests/unit/` | < 5 s |
| Architektur | Abhängigkeitsregeln (Model importiert keine Frameworks oder I/O) | `pytest` + `ast` | `tests/architecture/` | < 1 s |
| Integration TCP | echter asyncio-Server ↔ **Original-`RobiAPI`** | `pytest` | `tests/integration/` | Sekunden |
| Integration Web | HTTP-Auslieferung, WebSocket-Snapshot, Aktionen | FastAPI `TestClient` (httpx2) | `tests/integration/` | Sekunden |
| E2E | Steuerprogramme gegen laufenden Emulator in passender Szene | `pytest -m e2e` | `tests/e2e/` | Sekunden bis Minuten (Echtzeit) |
| Manuell | View: Darstellung, Interaktion, Bedienbarkeit | Checkliste | `docs/test_strategy.md` §5 | Minuten |

Standardlauf: `pytest` (ohne E2E). Vollständig: `pytest -m "e2e or not e2e"`.

**Bekannte Warnung (seit M0, untersucht in Prompt 027):** Jeder Lauf, der
FastAPI importiert (Web-Tests), meldet genau eine `DeprecationWarning`:
„The opentelemetry._logs module is deprecated since version 1.46.0“. Die
Ursache liegt in einer Fremdbibliothek, nicht in RobiEmu: `fastapi 0.165.1`
importiert in `fastapi/telemetry/_api.py` das Modul `opentelemetry._logs`.
`opentelemetry-api` (1.46.1) ist eine Abhängigkeit von FastAPI und hat dieses
Modul ab 1.46.0 als veraltet markiert. RobiEmu verwendet OpenTelemetry nicht.
Model, Befehlsschicht und Protokoll laufen ohne die Warnung. Sie wird bewusst
nicht unterdrückt, damit eine Behebung in FastAPI sichtbar wird.

## 3. Model

| Teil | Was wird geprüft | Beispiele |
|------|------------------|-----------|
| Geometrie | exakte Ergebnisse an einfachen Fällen und Grenzfällen | Strahl trifft Strecke senkrecht → Distanz; parallel → `None`; Strahl startet im Kreis |
| Umgebung | Bodenfarbe an Punkt (Überlagerung, ausserhalb aller Markierungen), Objekte verschieben/entfernen | Punkt im grünen Polygon → grün |
| Robot | Befehle → Radgeschwindigkeiten, Begrenzung, LED-Indizes | `drive(150)` → begrenzt auf 100 ⚑ OQ-07; `setPatternLED 4 0 …` → Fehler |
| Kinematik | analytisch bekannte Bewegungen | gleiche Räder → Gerade; entgegengesetzt → Drehung an Ort, Position fix; Encoder nach einer Radumdrehung = 528 ⚑ OQ-10 |
| Kollision | Robi vor Wand bleibt stehen, frei → bewegt sich | |
| Sensoren | Werte für bekannte Konstellationen | Wand 300 mm vor Sensor 2 → Wert gemäss Kennlinie; nichts in Reichweite → Max-Wert; Bodensensor über Grün |
| Simulation | Fassade integriert alles korrekt, Mehrschritt-Szenarien | `drive` + 100 × `step(0.01)` → erwartete Strecke; `sensor_values()` hat Profil-Länge |

**Kalibrierungstests** (nach Klärung OQ-06): z. B. `turn(100)` während
1,2 s ≈ 90° ± Toleranz. Damit wird geprüft, dass die Zeitkonstanten der
Programme plausible Bewegungen ergeben (MOT-11).

## 4. Controller

### 4.1 Befehlsschicht und Protokoll (rein, Doctests)

- `split_lines` (ADR-16, explizite Doctests; Referenz in architecture.md §3.2.1):
  1. CR, LF und CRLF als Zeilenende
  2. **CRLF über zwei Pakete** (`"drive 10\r"` + `"\n"`) → genau eine Zeile (F-05)
  3. mehrere Requests in einem Paket
  4. ein Request über mehrere Pakete (Rest bleibt erhalten)
  5. leere Zeilen und Zeilen nur mit Leerraum → keine Zeile
  6. unvollständiger Request im Puffer → `rest`
  7. Grenze `max_line_bytes`: genau an der Grenze OK, darüber `LineTooLongError`
     (für den Rest **und** für vollständige Zeilen)
  8. UTF-8-Mehrbytezeichen über Paketgrenzen; ungültige Bytes → Ersatzzeichen
- **Eigenschaftstest** (Unit, fester Seed): Zufällige Request-Ströme mit
  gemischten Zeilenenden und eingestreuten Leerzeilen ergeben in **jeder**
  Paketaufteilung (ein Paket, zufällige Stücke, Byte für Byte) dieselben Zeilen.
- `parse_request` (Eingabe: nicht-leere Zeile ohne Zeilenende): alle Befehle,
  zusätzliche Leerzeichen, negative Zahlen, `True`/`false`/Ganzzahl bei
  `setPatternLED`, `50.0` ⚑ OQ-12, unbekannte Befehle bzw. falsche Parameter
  → `ProtocolError`.
- `format_response`: `None` → `"\r\n"`, Liste → `"1 2 3\r\n"`.
- `execute`: jeder Command ruft die richtige Simulation-Methode auf (Test mit
  echter `Simulation`).

### 4.2 TCP-Integration (mit Original-Client)

**Umsetzung (M8, Prompt 028):** `tests/integration/test_tcp_server.py` und
`test_headless.py`. Die echte `Runtime` (Sim-Loop 100 Hz + TCP-Server) läuft in
einer eigenen Event-Loop in einem Hilfs-Thread. Die synchronen Clients
(Original-`RobiAPI`, Raw-Sockets) laufen im Test-Thread, also ausserhalb der
Server-Loop. Zustandsabfragen laufen threadsicher über die Server-Loop.
`test_headless.py` startet `python -m robiemu --headless` als eigenen Prozess.
Die `RobiAPI` wird unverändert aus `references/` geladen (SHA-256-Prüfung,
OQ-27 / ADR-13, Prompt 029). Die Dateien liegen nicht im Repository.
- **Fehlend:** Die Kompatibilitätstests werden mit Grund **übersprungen**.
- **Vorhanden, aber verändert:** `test_reference_files.py` **schlägt fehl**
  (Pfad, Ist- und Soll-Hash), die Kompatibilitätstests brechen mit derselben
  Meldung ab.
- **Alle übrigen Tests** laufen ohne die Dateien. Prüfbar mit
  `ROBIEMU_ROBI_DIR=/nicht/vorhanden pytest`, Ergebnis in Prompt 029:
  805 passed, 8 skipped. Hinweis:
`Verbindung.receive()` liefert für die leere Antwort `"\r"` (liest bis LF,
robi_api.md §2.2).

- `RobiAPI.connect()` → Status `in use`. Bei `disconnect()` wechselt der
  Status auf `idle`, und die Motoren stehen (OQ-15 geklärt).
- Jede API-Methode wird einmal aufgerufen und erhält die erwartete Antwort.
  `getDistSensorValues` füllt `sensorwerte` ohne `IndexError` (W-01).
- Unbekannter Befehl über Raw-Socket → leere Antwortzeile, der Client hängt
  nicht (W-04). Prüfung mit Timeout.
- **Fragmentierung (F-05):** Raw-Socket mit `TCP_NODELAY` sendet `"drive 10\r"`
  und `"\n"` als getrennte Pakete, danach `getDistSensorValues` Byte für Byte
  → genau 2 Antwortzeilen. Leere Zeilen → keine Antwort.
- **Regression „Antwortverschiebung“:** Original-`RobiAPI` nach fragmentiertem
  CRLF: `getDistSensorValues` liefert die aktuellen, nicht die vorherigen Werte.
- **Zu lange Zeile (COM-14):** > 1024 Bytes ohne Zeilenende → Verbindung wird
  geschlossen, der Server nimmt danach neue Verbindungen an (OQ-28 geklärt,
  Prompt 025). Gültige Requests davor im selben Datenblock werden noch
  beantwortet, die überlange Zeile nicht; Motoren gestoppt.
- Zweite Verbindung → abgewiesen (OQ-14 geklärt). Die erste funktioniert
  weiter, Status und Motor-Sollwerte bleiben unverändert.
- Abrupter Verbindungsabbruch → der Server bleibt bereit für eine neue
  Verbindung.
- **Last:** 5000 Requests ohne Pause → alle beantwortet. Die mittlere
  Antwortzeit wird gemessen und **berichtet**, nicht geschätzt (NFR-02).
  M8: `benchmarks/tcp_performance.py`, Ergebnisse in `performance.md`.
- Inaktivitäts-Timeout mit kurzem, konfiguriertem Wert (0,5 s). Zusätzlich:
  Requests setzen den Timer zurück, leere Zeilen und Fragmente nicht.
- **Nebenläufigkeit (F-02):** zwei **gleichzeitige** Verbindungsversuche →
  genau einer wird angenommen (R2). Gepipelinte Requests (120'000 `stop` am
  Stück) bei laufender Sim-Loop → Simulationszeit ≥ 80 % der Wanduhrzeit,
  Loop-Abstand < 100 ms (R4).
- **Ergänzt in M8:**
  - Überlange unvollständige Zeile (1024 Bytes Rest noch erlaubt, 1025 schliesst)
  - Abbruch mit unvollständigem Request im Puffer (wird nicht ausgeführt)
  - 50 Verbindungen direkt nacheinander (COM-11)
  - nicht lesender Client (Sende-Timeout, Sim-Loop läuft weiter)
  - kontrolliertes Herunterfahren mit aktiver Sitzung (keine Tasks, keine
    offenen Sockets, Port geschlossen)
  - Schliessen in jeder Phase der Verbindungsannahme (0–15 Loop-Iterationen)
  - asyncio-Grenzfall „Annahme während `close()`“ ohne dauerhaftes Socket-Leck
  - Headless-Prozess mit Szenendatei, SIGINT und SIGTERM (hängt der Prozess,
    wird er getötet; Lehre aus Prompt 029: verwaiste Server verfälschten
    Messungen)
- **Ergänzt in M8.1 (Prompt 029):**
  - Alle Antworten vor einer überlangen Zeile kommen auch bei 20'000
    Requests im Block an (fachliche Anforderung hinter Mutation S9).
  - `tests/unit/test_sensor_cache.py`: Aufrufe von `sense()` werden gezählt.
    Geprüft werden Wiederholung, Abfrage + Snapshot, Bewegung, manuelles
    Verschieben und Drehen, Hindernis entfernen/verschieben/drehen,
    Markierung, Reset, Szenenwechsel, Pause, Blockade, Zeit ohne
    Posenänderung, keine Invalidierung durch Motor/LED/Verbindung, zufällige
    Aktionsfolge mit und ohne Cache gleich, Unveränderlichkeit von Snapshots,
    F-30.
  - `tests/unit/test_sensors.py`: Vorfilter ergeben identische Ergebnisse
    (Zufallspunkte, Ränder, Ecken, Tangenten, Treffer genau bei
    `max_range`, nicht normierte Richtungen).
- **Ergänzt bei der Prüfung vor dem Commit (Prompt 030):**
  - Vorfilter auch bei **gedrehten** Polygonen gleich: Sensor auf Kante und
    Ecke, Strahl entlang einer Kante (±EPS/2), schräg auf Ecken, schräge
    Kreistangenten (±EPS/4).
  - Profil im Cache-Schlüssel (simulierter Profilwechsel) und Profil aus
    Listen bleibt unverändert.
  - Prozesse werden in jedem Fehlerfall beendet (`test_headless.py`):
    stumm hängender Start → Wächter-Timer tötet den Prozess, Exception beim
    Auswerten → Prozess getötet, Signal ignoriert → `_stop` tötet. Gleiches
    Muster in `test_startup.py` und `benchmarks/tcp_performance.py`.

### 4.3 Web-Integration

- `GET /` liefert `index.html`, statische Dateien sind erreichbar.
- WebSocket: Nach dem Verbinden kommt ein Snapshot gemäss Vertrag (Pflichtfelder,
  Typen). Ein **Vertragstest** prüft dieselbe Struktur, die die View erwartet.
- Aktionen `move_object`, `remove_object`, `reset`, `command` ändern den
  Zustand. Ungültige JSON-Daten → `error`-Nachricht, die Verbindung bleibt.
- **Langsame Clients (F-03):** Ein künstlich blockierter Client senkt die
  Snapshot-Rate eines zweiten Clients nicht unter NFR-10 (gemessen). Ein
  hängender Client wird nach dem Timeout entfernt.
- **Client-Menge während des Broadcasts ändern (R3):** WebSocket-Verbindungen
  während laufender Broadcasts auf- und abbauen → keine Ausnahme.

**Umsetzung (M9, Prompt 031):** `tests/integration/test_web_app.py`
- HTTP: `/`, alle statischen Dateien und jeder in `index.html` bzw. per
  JS-`import` referenzierte Pfad; 404 für Unbekanntes.
- WebSocket: `hello` → vollständiger Snapshot; `ping`/`pong` unverändert.
- Vertragstest aller Snapshot-Felder und -Typen; Sensorwerte und Trefferpunkte
  exakt wie im Model; Geometrie in Weltkoordinaten (auch gedreht); SEN-11;
  Randwände gemäss `arena.walls`.
- Alle Aktionen über die gemeinsame Befehlsschicht; `load_scene` nur aus dem
  Katalog (Pfade abgelehnt), Startszene aus `--scene`.
- OQ-25: Fahrbefehle und (seit Prompt 037) `setPatternLED` bei verbundenem
  TCP-Client abgelehnt, LED-Zustand des Steuerprogramms unverändert; `stop`
  und übrige Aktionen inkl. Szenenwechsel erlaubt; spätere TCP-Befehle wirken
  weiter; nach dem Trennen sind Fahr- und LED-Befehle wieder erlaubt
  (`test_lock_ends_when_tcp_client_disconnects`). Mutationsprobe W18
  (`SetPatternLED` aus der Sperrliste entfernt): 4 failed.
- Mehrere Browser sehen denselben Zustand; Fehler nur an den Absender;
  Trennen und Neuverbinden.
- 38 ungültige Nachrichten (JSON, Typen, `bool`, Texte, NaN, Infinity, 1e999,
  400-stellige Zahl, LED, IDs, fehlende/zusätzliche Felder) → `error`,
  Verbindung bleibt, Zustand **unverändert** (Snapshot-Vergleich); Binärframe;
  keine Teiländerung bei gültigem x und ungültigem y (F-29).
- Langsamer Browser: echter uvicorn-Server, ein roher Socket, der nach dem
  Handshake nichts liest. Der zweite Browser bleibt unter 0,25 s Latenz, der
  langsame wird nach dem Sende-Timeout entfernt.
- `receive_json` mit Timeout: Fehlende Nachrichten lassen den Test
  fehlschlagen statt ihn hängen zu lassen (Lehre aus Mutationen W3/W9/W11).
  Alle WebSocket-Empfänge der Tests haben einen Timeout (5 s): `receive_json`,
  `recv(timeout=5)` des `websockets`-Clients und seit Prompt 036 auch der rohe
  Socket des Slow-Client-Tests (`settimeout` vor dem Handshake). In Prompt 036
  wurden W3/W9/W11 wiederholt: je 1 failed nach ~5 s, kein Hänger.

### 4.4 Gemeinsamer Betrieb (M10, Prompt 040)

Die vollständige App aus der Composition Root läuft in einem echten
uvicorn-Server (Thread, freie Ports). Browser sind `websockets`-Clients
(Kontextmanager, unbegrenzte Empfangswarteschlange, damit „neuester
Snapshot“ nicht durch Gegendruck veraltet); das Steuerprogramm ist die
unveränderte Original-RobiAPI bzw. ein Raw-Socket. Alle Empfänge haben
Timeouts (5 s). Prüfungen auf Bewegung warten auf eine Bedingung der
Simulationszeit (z. B. „+1 s“), nicht auf „die nächste Nachricht“.

`tests/integration/test_combined.py` (15 Tests):
- eine Simulation für Runtime, TCP-Server und Web-Controller;
- TCP-Verbindung ändert den Status (`client_connected`, gebundener Port,
  Peer), Trennen stoppt die Motoren und setzt `idle`; erneutes Verbinden
  ohne Neustart;
- Motorbefehle bewegen den Robi; Simulationszeit, Encoder und Sensorwerte
  ändern sich;
- Snapshots mit 25–35/s; ohne Browser werden keine Snapshots erzeugt;
  mehrere Browser sehen dieselbe Simulation;
- OQ-25: Motor- und LED-Befehle aus dem Browser bei verbundenem TCP-Client
  abgelehnt, `stop` erlaubt, danach wirken TCP-Befehle weiter;
- Pause hält Pose, Encoder und Zeit an, Broadcast und TCP-Sensorabfragen
  laufen weiter; Reset und Szenenwechsel erhalten Pause und Verbindungsstatus;
- `pong`/`error` gehen zwischen periodischen Snapshots nicht verloren;
  langsamer Browser blockiert schnellen nicht; Browser verbinden und trennen
  während des Broadcasts;
- F-36: entfernter Browser kann den Zustand nicht mehr ändern;
- kontrolliertes Herunterfahren mit offenen TCP- und WebSocket-Verbindungen
  (Motorstopp, alle Tasks beendet, Verbindungen geschlossen).

`tests/integration/test_runtime_lifecycle.py` (14 Tests): F-32 (belegter
Port, Abbruch während Start und Stop, Fehler in `tcp.close()`, doppelter
Start, Port freigegeben), Ausfall von Hintergrund-Tasks (Sim-Absturz genau
einmal gemeldet, normales Ende, keine unbeobachtete Task-Exception, headless
Exit-Code 1), Webserver (Exit-Code 1 bei belegtem TCP-Port und bei
Sim-Absturz), F-15 (Konfiguration mit `WEB_CONCURRENCY=4` → 1 Worker; echter
Start mit `WEB_CONCURRENCY=4` → ein Prozess ohne Kindprozesse, Exit-Code 0
nach SIGTERM).

`tests/unit/test_realtime.py` (11 Tests) und Doctests: F-33 (dt = 0,01 s,
max_steps = 5, elapsed = 0,105 s → 5 Schritte, dropped 0,05 s, pending
0,005 s), Zeitbilanz über je 5000 zufällige Aufrufe, Broadcast-Zeitplan ohne
Drift und ohne Nachholserie. F-35: Doctests in `messages` und angepasste
Integrationserwartung.

**Mutationsproben M10 (Prompt 040):** 20 Mutationen der neuen Komponenten
(F-33, Zeitplan, Broadcast ohne Browser bzw. ohne Senden, F-35 ×3, F-36 ×2,
F-32 ×2, Ausfall nicht gemeldet, TCP-Status, Peer setzen/zurücksetzen, F-15,
Runtime nicht gestartet, zweite Simulation, Darstellungszähler, Sim-Absturz
beendet Webserver nicht): **20/20 erkannt**, keine durch Hänger; alle Dateien
per SHA-256 wiederhergestellt, `git status` unverändert, keine Prozesse oder
Browserprofile übrig.

## 5. View

Die View enthält keine Physik (ADR-07). Ihre Korrektheit hängt am
**Snapshot-Vertrag** (serverseitig getestet, §4.3) und an der Darstellung.

- **Manuelle Checkliste** (vor jedem Meilenstein mit View-Anteil, Ergebnis im
  Prompt-Tagebuch durch den Benutzer):
  1. Spielfeld, grüne Markierungen und lila Hindernisse sind sichtbar.
  2. Robi mit Fahrtrichtung, Rädern und Sensoren; Sensorwerte stimmen mit der Tabelle überein.
  3. Verbindungsstatus und Port: `idle` → `in use`, sobald ein Programm verbindet.
  4. Pattern-LEDs reagieren auf `setPatternLED`.
  5. Robi und Hindernisse lassen sich ziehen, drehen und entfernen.
  6. Reset stellt den Startzustand wieder her.
  7. Nach einem Neuladen der Seite bzw. Server-Neustart verbindet sich die View neu.
  8. Die GUI bleibt flüssig, während ein Programm mit Polling ohne Pause läuft (KOMP-05).
- **Optional:** kleine JS-Unit-Tests reiner Hilfsfunktionen (z. B. Formatierung)
  mit `node --test`, falls Node verfügbar ist. Kein npm-Build.
  **Umgesetzt in M9:** `tests/view/geometry.test.mjs` (8 Tests), über pytest
  (`tests/view/test_view_js.py`, Skip ohne Node).
- **Echter Browsertest (M9):** `tests/integration/test_browser_view.py` startet
  Chromium headless (DevTools-Protokoll, `tests/integration/cdp.py`) gegen
  einen echten uvicorn-Server. Geprüft: Anzahl und Farben der SVG-Elemente,
  Stapelreihenfolge, Strahlen und Treffer exakt aus dem Snapshot, Geometrie
  gespiegelt und Beschriftungen nicht gespiegelt (CTM), Reaktion auf Aktionen
  inkl. SEN-11 und Fehleranzeige, keine Konsolenfehler und Ausnahmen, Layout
  bei 1920×1080, 1280×800, 900×900, 420×860 (kein horizontales Scrollen,
  Seitenverhältnis des Felds). Ohne Chromium übersprungen. Screenshots mit
  `ROBIEMU_SCREENSHOT_DIR=…`. Ersetzt **nicht** die manuelle Checkliste
  durch den Benutzer.
  Chromium erhält `TMPDIR` im temporären Profil, damit sein
  Singleton-Verzeichnis nach dem Beenden nicht in `/tmp` liegen bleibt
  (Prompt 036); der Test hinterlässt weder Prozesse noch Dateien.

### 5.1 Manuelle Abnahme M9 durch den Benutzer

> **Manuelle Abnahme durch den Benutzer, kein KI-generiertes Testergebnis.**
> Der Benutzer hat die visuelle Abnahme von M9 am **07.12.2026** persönlich
> im Browser (http://127.0.0.1:8000/) durchgeführt und gemeldet, dass alle
> Prüfpunkte erfüllt sind (Quelle: Prompt 036 im Prompt-Tagebuch):
>
> - [x] Spielfeld vollständig und unverzerrt dargestellt
> - [x] Roboterkontur und Räder korrekt dargestellt
> - [x] Fahrtrichtung eindeutig erkennbar
> - [x] Grüne Bodenmarkierungen sichtbar
> - [x] Violette Hindernisse sichtbar
> - [x] Alle zehn Sensorpositionen korrekt dargestellt
> - [x] Sensorstrahlen enden plausibel
> - [x] Layout bei unterschiedlichen Fenstergrössen verwendbar
> - [x] Keine Fehler in der Browser-Konsole
> - [x] WebSocket-Verbindungsstatus korrekt

Nicht Teil dieser Abnahme (noch nicht implementiert): Punkte 3–8 der
allgemeinen Checkliste oben (TCP-Status `in use`, LEDs, Ziehen/Drehen per
Maus, Reset-Knopf, flüssige GUI unter Polling). Sie folgen mit M10/M11.

## 6. End-to-End (Abnahme, TST-04)

Die Steuerprogramme aus OQ-01 werden als `.py` in `tests/fixtures/programs/`
abgelegt und unverändert ausgeführt. Einzige Ausnahme ist die Host/Port-Zeile.
Grundlage ist die Original-Clientbibliothek (ADR-13). Jedes Programm läuft
gegen einen Emulator mit passender Szene. Geprüft wird ein beobachtbares
Ergebnis:

| Programm | Szene | Erwartung (Beispiel) |
|----------|-------|----------------------|
| `pendeln` | leer | Programm endet; Robi nahe Startposition (Toleranz) |
| `fahrenUndVorHindernisWarten` | Hindernis vorne | Robi hält vor dem Hindernis; Test entfernt Hindernis → Robi fährt weiter |
| `kanteFolgen*` | Hell/Dunkel-Kante | Robi bleibt über die Laufzeit in einem Korridor um die Kante |
| `fahrenUeberStreifen` | Zebrastreifen | Robi stoppt nach dem 3. Streifen |
| `einparken` | Wand mit Lücke (Garage) | Robi endet in der Garage |
| `achtFahren` | leer | Programm endet ohne Fehler; Spur kreuzt sich |

E2E-Tests laufen in Echtzeit. Sie sind deshalb als `e2e` markiert und laufen
nicht bei jedem Testlauf ⚑ OQ-01 (Programmliste).

**Umgesetzt in M10 (Prompt 040): `pendeln`.** Abweichend vom ursprünglichen
Plan wird das Programm **nicht** nach `tests/fixtures/programs/` kopiert,
weil die Notebooks (wie RobiAPI) ohne Freigabe nicht ins Repository gehören.
`tools/run_robi_program.py` prüft die SHA-256 von `RobiV0_Abgabe.ipynb`,
`RobiAPI.py`, `Verbindung.py` und `Sanduhr.py` in `references/` und führt
die Notebook-Zelle mit `class Robi` **unverändert** aus (wie Jupyter, mit
`__name__ == "__main__"`). Startparameter sind nur Host, Port und das
Argument von `pendeln`. Ohne Referenzunterlagen oder Chromium wird der Test
übersprungen.

`tests/integration/test_e2e_pendeln.py` (`pytest -m e2e`): Server per
`python -m robiemu` mit `scenes/frei.json`, `pendeln(1)` als eigener
Prozess, Beobachtung im echten Chromium und über den WebSocket. Geprüft:
Programm endet mit Exit-Code 0 nach 17–25 s; Motorfolge
`0, 100, 0, −50, 0, 100, 0, −50, 0`; Verbindung `idle → in use → idle`;
Vorwärts = +x; grösste Auslenkung = 2 s · v_max (±5 mm); Endposition =
Start (±5 mm), Richtung unverändert; im Browser angezeigte Pose folgt der
Bewegung und endet bei x 0.600; ≥ 25 dargestellte Snapshots/s; Konsole
ohne Fehler.

### 6.1 Manuelle Abnahme M10 durch den Benutzer

> **Manuelle Abnahme durch den Benutzer, kein KI-generiertes Testergebnis.**
> Der Benutzer hat M10 am **07.12.2026** persönlich getestet und verifiziert
> (Quelle: Prompt 043 im Prompt-Tagebuch):
>
> - Das originale Steuerprogramm `pendeln` ausgeführt.
> - Die Bewegung des Roboters im Browser beobachtet; der Roboter hat korrekt
>   gependelt.
> - Die manuelle funktionale Abnahme von M10 ist damit erfolgreich
>   abgeschlossen.

Weitere manuelle Prüfpunkte wurden vom Benutzer nicht gemeldet und sind hier
deshalb nicht aufgeführt. Die automatisierten Ergebnisse (E2E mit Chromium,
gemeinsamer Betrieb, Performance) stehen getrennt in §4.4, §6 und
performance.md §3.

## 7. Qualitätsmetriken

- Alle Tests grün vor jedem Meilenstein-Abschluss.
- **Alle** Funktionen, Methoden und Klassen in `model` und `controller`,
  inklusive privater (`_name`), haben Docstring **und** Doctest (F-07).
  Automatische Prüfung: `tests/architecture/test_doctest_coverage.py` meldet
  jede Definition ohne `>>>` im Docstring.
- **Abschliessende Ausnahmen:**
  - von `dataclass` generierte Methoden (nicht im Quelltext)
  - reine I/O-Einstiegspunkte ohne Business-Logik, als Module in der
    Ausnahmeliste des Tests mit Begründung: `controller/web/app.py`
    (FastAPI-Routen), `app.py`, `__main__.py`, `controller/tcp/server.py`
    (M8, Logik in `tcp/session.py`), `runtime.py` (M8, Logik in `realtime.py`)
  Diese werden durch Integrationstests abgedeckt.
- Testabdeckung wird gemessen (`pytest --cov`, falls `pytest-cov` gewünscht),
  aber nicht als Selbstzweck optimiert.
