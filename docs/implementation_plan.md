# Implementierungsplan RobiEmu

> **Status:** Entwurf (Prompt 003), wartet auf Review durch den Benutzer.
> Vorgehen: Implementierung **bottom-up** entlang des Top-down-Entwurfs
> (ADR-14). Jeder Meilenstein ist **einzeln überprüfbar** und wird erst
> abgeschlossen, wenn seine Abnahmekriterien mit echten Testläufen erfüllt
> sind. Danach folgt ein Eintrag im Prompt-Tagebuch.

## Regeln pro Meilenstein

1. Vor dem Code: Teilprobleme und Funktionssignaturen kurz vorstellen
   (Problem Decomposition) und offene Fragen klären.
2. Jede Blattfunktion bekommt Type Hints, einen Docstring und Doctests.
3. Abschluss: `pytest` grün, Architekturtest grün, Ergebnis im Tagebuch.
4. Ein Commit pro Meilenstein (nur auf Wunsch des Benutzers).

## Übersicht

```mermaid
flowchart LR
    M0[M0 Gerüst] --> M1[M1 Geometrie]
    M1 --> M2[M2 Umgebung + Szenen]
    M1 --> M3[M3 Robot + Kinematik]
    M2 & M3 --> M4[M4 Kollision]
    M2 & M3 --> M5[M5 Sensoren]
    M4 & M5 --> M6[M6 Simulation-Fassade]
    M6 --> M7a[M7a Befehlsschicht]
    M7a --> M7b[M7b TCP-Protokoll]
    M7b --> M8[M8 TCP-Server]
    M7a --> M9[M9 Web-Controller + Basis-View]
    M8 & M9 --> M10[M10 Runtime: Echtzeit + Broadcast]
    M10 --> M11[M11 View: Panels + Interaktion]
    M11 --> M12[M12 Szenen + E2E-Abnahme]
    M12 --> M13[M13 Feinschliff + Doku]
```

M2/M3 und M4/M5 sowie M8/M9 sind voneinander unabhängig und können in
beliebiger Reihenfolge umgesetzt werden. M9 braucht nur die Befehlsschicht
(M7a), nicht das TCP-Protokoll (Review F-04).

## Meilensteine

| # | Inhalt | Ergebnis / Abnahmekriterium (überprüfbar) | Abhängig von offenen Fragen |
|---|--------|-------------------------------------------|-----------------------------|
| **M0** ✅ | **Erweitert (Prompt 007):** Projektgerüst nach MVC (`src/robiemu/` mit `model`, `controller/{web,tcp}`, `view/static`), `pyproject.toml` mit Abhängigkeiten, pytest-Konfiguration (Doctests in `src` und Hook), Architekturtests (Model-Importe, Doctest-Pflicht inkl. privater Funktionen) **plus minimaler Webserver:** FastAPI/uvicorn, statische Startseite (HTML/CSS/JS), WebSocket `/ws` mit `hello` und `ping`/`pong`, Start über `python -m robiemu` (`config`, `app`, `__main__`), README mit Installation und Start | `pytest` läuft grün (inkl. Hook-Tests). Gegenprobe: Ein eingeschleuster `fastapi`-Import bzw. eine Funktion ohne Doctest im Model lässt die Architekturtests fehlschlagen. `python -m robiemu` startet, die Startseite ist im Browser erreichbar und meldet „verbunden“. | – |
| **M1** ✅ | `model.geometry` (Prompt 009); dazu F-11/F-12 in den Architekturtests | Doctests für alle Funktionen grün, inklusive Grenzfällen (parallel, Strahl im Kreis, Polygon-Rand). Zusätzlich Unit-/Eigenschaftstests (`tests/unit/test_geometry.py`) mit Mutationsprobe. | – |
| **M2** ✅ | `model.environment`, `model.scene_io` (Prompt 011); dazu F-16/F-17/F-18 | Szene aus JSON laden und wieder speichern ergibt identische Daten. `floor_color_at` ist korrekt bei Überlagerung. Objekte lassen sich verschieben und entfernen. | OQ-19 (nur Inhalt der Szenen) |
| **M3** ✅ | `model.robot`, `model.profiles`, `model.kinematics` (Prompt 014); dazu F-19 | Gerade, Drehung an Ort und Kurve stimmen analytisch. Encoder zählen. Begrenzung ist getestet. | W-06, OQ-06, OQ-07, OQ-10 → Profil-Defaults (W-01 geklärt: V4.1) |
| **M4** ✅ | `model.collision` (Prompt 016); dazu ADR-11-Anpassung, F-21, F-23 | Robi stoppt an der Wand. Freie Fahrt ist unbeeinflusst. | OQ-09 |
| **M5** ✅ | `model.sensors`, `model.characteristics` (Prompt 019); dazu F-24 | Distanz- und Bodenwerte für Referenzkonstellationen (Doctests). Die Anzahl der Werte entspricht dem Profil. | W-02, W-03, OQ-04, OQ-05 |
| **M6** ✅ | `model.simulation` (Fassade) + Demo-Skript headless (`examples/headless_demo.py`, Prompt 022); dazu F-27, F-28 | Mehrschritt-Szenarien grün. Ein Demo-Skript fährt den Robi in einer Szene gegen eine Wand und gibt Pose und Sensorwerte aus (sichtbares Ergebnis ohne UI). | – |
| **M7a** ✅ | `controller.commands` (Befehlsdatentypen, `execute`; Prompt 025, dazu F-22) | Doctests: Jeder Command ruft die richtige Simulation-Methode auf. | – |
| **M7b** ✅ | `controller.tcp.protocol` (`split_lines` gemäss ADR-16, `parse_request`, `format_response`; Prompt 025) | Doctests für alle Requests aus robi_api.md §3 inkl. Fehlerfällen und der Fallliste aus test_strategy §4.1. Eigenschaftstest grün. Jeder nicht-leere Request ergibt genau eine Antwortzeile. | OQ-12, OQ-13, W-05, OQ-28 |
| **M8** ✅ (inkl. **M8.1** ✅) | `controller.tcp.server`, `tcp.session`, `runtime`/`realtime` (headless, ADR-17; Prompt 028), **Nachtrag M8.1** ✅ (Prompt 029, Prüfung Prompt 030): Sensor-Cache (ADR-18), exakte Vorfilter, F-20, F-30, R4 N = 4, OQ-27. Alle Integrationstests §4.2 mit der unveränderten Original-RobiAPI grün. **NFR-02 erfüllt** (ohne Fremdlast, 2 Läufe: Median ≤ 0,33 ms, p99 ≤ 0,76 ms, auch bei 0 % Cache-Treffern; `performance.md` §2). | **Erstes Ende-zu-Ende-Ergebnis:** Die Original-`RobiAPI` verbindet sich, alle Methoden funktionieren. Last-, Fehler- und Nebenläufigkeitstests aus test_strategy §4.2 sind grün. **NFR-02** (Median < 1 ms, p99 < 5 ms) ist gemessen und erfüllt, mit Umgebung, Dauer und Last gemäss NFR-11. | OQ-08, OQ-14, OQ-15 |
| **M9** ✅ | `controller.web` ausbauen: Snapshot-Nachrichten, Befehls- und Szenen-Aktionen (über M7a) + View: SVG-Darstellung von Szene und Robi. Umgesetzt in Prompt 031: `web.messages` (Vertrag, Struktur-Validierung), `web.actions` (Aktionen, OQ-25-Sperre, Szenenkatalog), `web.hub` (Zustellung pro Browser, ADR-07), eine gemeinsame Simulation aus der Composition Root; View `scene_view.js`/`geometry.js`; F-29 und F-34 behoben. | Browser zeigt die Startszene (geprüft im echten Chromium, auch automatisiert). Der WebSocket-Vertragstest ist grün. Manuelle visuelle Abnahme durch den Benutzer am 07.12.2026 (Prompt 036, test_strategy.md §5.1). | OQ-25 (entschieden, UI-12) |
| **M10** ✅ | `app.py` Runtime: Sim-Loop (Echtzeit), Broadcast mit Zustellung pro Client (ADR-07), TCP-Server im `lifespan`. **Umgesetzt in Prompt 040:** ein Startbefehl (`python -m robiemu`) für Weboberfläche, Echtzeit-Simulation und TCP-Server mit **derselben** Simulation; Broadcast 30 Hz als überwachter Task (`runtime.run_broadcast`, `realtime.BroadcastSchedule`); TCP-Port/Peer im Snapshot; Darstellung pro Frame im Browser; F-15, F-32, F-33, F-35, F-36 behoben; ADR-21 (Ausfall eines Hintergrund-Tasks beendet die App). K-1 bis K-4 **nicht** nötig (performance.md §3.4). | Ein Steuerprogramm (`pendeln`, unverändert aus `RobiV0_Abgabe.ipynb`) bewegt den Robi sichtbar im Browser: **E2E-Test grün** (Chromium, Ablauf und Endposition geprüft). **NFR-02, NFR-03 und NFR-10 gleichzeitig erfüllt** (9 Szenarien, 2 Durchläufe, NFR-11 dokumentiert, performance.md §3). **Manuelle funktionale Abnahme durch den Benutzer am 07.12.2026** (Prompt 043, test_strategy.md §6.1): `pendeln` ausgeführt, Bewegung im Browser beobachtet, korrekt gependelt. | – |
| **M11** | View: Sensor-Panel, LEDs, Verbindungsstatus, Encoder, Interaktion (ziehen, drehen, entfernen, Reset, manuelle Steuerung) | Die manuelle Checkliste (test_strategy §5) wird vom **Benutzer** abgehakt. Web-Aktionstests sind grün. | OQ-11, OQ-20, OQ-21, OQ-25, OQ-26; **ENV-12** (F-25): Robi darf nach manueller Überlappung das Spielfeld nicht durch eine aktive Randwand verlassen; **F-13** (`pendingPings` in `main.js` begrenzen) |
| **M12** | Szenen für alle massgebenden Programme + E2E-Tests | Jedes Programm aus OQ-01 erfüllt seine Erwartung (test_strategy §6). Die Ergebnisse stehen im Tagebuch. | **OQ-01** (primär NBA; Abnahmeliste separat), OQ-16 (Kalibrierung) |
| **M13** | Feinschliff: README (Installation, Start, Bedienung), Problemzerlegung aktualisieren, Vorführskript | Eine frische Installation nach README funktioniert auf der Zielplattform. | OQ-22, OQ-23, OQ-24; **F-14** (reproduzierbare Abhängigkeitsversionen) |

## Risiken und Gegenmassnahmen

| Risiko | Gegenmassnahme |
|--------|----------------|
| Offene Fragen zu Sensorwerten bleiben ungeklärt | Profil und Kennlinien sind Daten (ADR-09). Mit Defaults weiterarbeiten, später nur Daten anpassen. Optional mit RobiSim3D messen (OQ-16). |
| Programme verhalten sich trotz korrekter API anders als auf dem realen Robi (Kalibrierung) | Kalibrierungstests (MOT-11) und E2E-Szenen mit Toleranzen |
| Event-Loop blockiert bei hoher Last | Lasttest in M8, Laufzeitmessung in M10. Model-Funktionen kurz halten. |
| Frontend wächst unkontrolliert | Strikte Trennung in kleine JS-Module, keine Physik, nur Vertrag aus §3.3 |
| KI-generierter Code wird nicht verstanden | Kleine Meilensteine, Review durch den Benutzer, Tagebuch dokumentiert Fehler und Korrekturen |
