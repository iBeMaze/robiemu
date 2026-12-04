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
| Doctest | jede Blattfunktion in Model und Controller-Logik | `pytest --doctest-modules` | im Quellcode | < 1 s |
| Unit | Fälle, die als Doctest unübersichtlich wären (z. B. Tabellen von Grenzfällen, Szenarien über mehrere Schritte) | `pytest` | `tests/unit/` | < 5 s |
| Architektur | Abhängigkeitsregeln (Model importiert keine Frameworks oder I/O) | `pytest` + `ast` | `tests/architecture/` | < 1 s |
| Integration TCP | echter asyncio-Server ↔ **Original-`RobiAPI`** | `pytest` | `tests/integration/` | Sekunden |
| Integration Web | HTTP-Auslieferung, WebSocket-Snapshot, Aktionen | FastAPI `TestClient` (httpx) | `tests/integration/` | Sekunden |
| E2E | Steuerprogramme gegen laufenden Emulator in passender Szene | `pytest -m e2e` | `tests/e2e/` | Sekunden bis Minuten (Echtzeit) |
| Manuell | View: Darstellung, Interaktion, Bedienbarkeit | Checkliste | `docs/test_strategy.md` §5 | Minuten |

Standardlauf: `pytest` (ohne E2E). Vollständig: `pytest -m "e2e or not e2e"`.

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

- `parse_request`: alle Befehle, `\r\n`, `\n`, `\r`, zusätzliche Leerzeichen,
  negative Zahlen, `True`/`false`/Ganzzahl bei `setPatternLED`, `50.0` ⚑ OQ-12,
  unbekannte bzw. leere Zeilen → `ProtocolError`.
- `split_lines`: mehrere Requests in einem Paket, ein Request über mehrere
  Pakete, gemischte Zeilenenden.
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
- Zweite Verbindung → abgewiesen ⚑ OQ-14. Die erste funktioniert weiter.
- Abrupter Verbindungsabbruch → der Server bleibt bereit für eine neue
  Verbindung.
- **Last:** 5000 Requests ohne Pause → alle beantwortet. Die mittlere
  Antwortzeit wird gemessen und **berichtet**, nicht geschätzt (NFR-02).
- Inaktivitäts-Timeout mit kurzem, konfiguriertem Wert (z. B. 0,5 s).

### 4.3 Web-Integration

- `GET /` liefert `index.html`, statische Dateien sind erreichbar.
- WebSocket: Nach dem Verbinden kommt ein Snapshot gemäss Vertrag (Pflichtfelder,
  Typen). Ein **Vertragstest** prüft dieselbe Struktur, die die View erwartet.
- Aktionen `move_object`, `remove_object`, `reset`, `command` ändern den
  Zustand. Ungültige JSON-Daten → `error`-Nachricht, die Verbindung bleibt.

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
- Jede öffentliche Funktion in `model`, `controller` hat Docstring + Doctest
  (Prüfung per Test: Funktionen ohne `>>>` im Docstring werden gemeldet).
- Testabdeckung wird gemessen (`pytest --cov`, falls `pytest-cov` gewünscht),
  aber nicht als Selbstzweck optimiert.
