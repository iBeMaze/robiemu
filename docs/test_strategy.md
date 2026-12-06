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

- `RobiAPI.connect()` → Status `in use`. Bei `disconnect()` wechselt der
  Status auf `idle`, und die Motoren stehen ⚑ OQ-15.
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
- Zweite Verbindung → abgewiesen ⚑ OQ-14. Die erste funktioniert weiter.
- Abrupter Verbindungsabbruch → der Server bleibt bereit für eine neue
  Verbindung.
- **Last:** 5000 Requests ohne Pause → alle beantwortet. Die mittlere
  Antwortzeit wird gemessen und **berichtet**, nicht geschätzt (NFR-02).
- Inaktivitäts-Timeout mit kurzem, konfiguriertem Wert (z. B. 0,5 s).
- **Nebenläufigkeit (F-02):** zwei **gleichzeitige** Verbindungsversuche →
  genau einer wird angenommen (R2). Gepipelinte Requests (5000 in einem Paket)
  bei laufender Sim-Loop → die Echtzeitabweichung bleibt im Rahmen von NFR-03 (R4).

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
    (FastAPI-Routen), `app.py`, `__main__.py`, später `controller/tcp/server.py`
  Diese werden durch Integrationstests abgedeckt.
- Testabdeckung wird gemessen (`pytest --cov`, falls `pytest-cov` gewünscht),
  aber nicht als Selbstzweck optimiert.
