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
    M6 --> M7[M7 Befehle + Protokoll]
    M7 --> M8[M8 TCP-Server]
    M6 --> M9[M9 Web-App + Basis-View]
    M8 & M9 --> M10[M10 Runtime: Echtzeit + Broadcast]
    M10 --> M11[M11 View: Panels + Interaktion]
    M11 --> M12[M12 Szenen + E2E-Abnahme]
    M12 --> M13[M13 Feinschliff + Doku]
```

M2/M3 und M4/M5 sowie M8/M9 sind voneinander unabhängig und können in
beliebiger Reihenfolge umgesetzt werden.

## Meilensteine

| # | Inhalt | Ergebnis / Abnahmekriterium (überprüfbar) | Abhängig von offenen Fragen |
|---|--------|-------------------------------------------|-----------------------------|
| **M0** | Projektgerüst: `pyproject.toml`, `src/robiemu/`-Paketstruktur, pytest-Konfiguration (inkl. Doctests), Architekturtest, Abhängigkeiten installieren | `pytest` läuft grün (inkl. bestehender Hook-Tests). Der Architekturtest schlägt fehl, wenn ein Test-Import `fastapi` ins Model einschleust (Gegenprobe). | – |
| **M1** | `model.geometry` | Doctests für alle Funktionen grün, inklusive Grenzfällen (parallel, Strahl im Kreis, Polygon-Rand) | – |
| **M2** | `model.environment`, `model.scene_io` | Szene aus JSON laden und wieder speichern ergibt identische Daten. `floor_color_at` ist korrekt bei Überlagerung. Objekte lassen sich verschieben und entfernen. | OQ-19 (nur Inhalt der Szenen) |
| **M3** | `model.robot`, `model.profiles`, `model.kinematics` | Gerade, Drehung an Ort und Kurve stimmen analytisch. Encoder zählen. Begrenzung ist getestet. | W-01, W-06, OQ-06, OQ-07, OQ-10 → Profil-Defaults |
| **M4** | `model.collision` | Robi stoppt an der Wand. Freie Fahrt ist unbeeinflusst. | OQ-09 |
| **M5** | `model.sensors` | Distanz- und Bodenwerte für Referenzkonstellationen (Doctests). Die Anzahl der Werte entspricht dem Profil. | W-02, W-03, OQ-04, OQ-05 |
| **M6** | `model.simulation` (Fassade) + Demo-Skript headless | Mehrschritt-Szenarien grün. Ein Demo-Skript fährt den Robi in einer Szene gegen eine Wand und gibt Pose und Sensorwerte aus (sichtbares Ergebnis ohne UI). | – |
| **M7** | `controller.commands`, `controller.tcp.protocol` | Doctests für alle Requests aus robi_api.md §3 inkl. Fehlerfällen. Jeder Request ergibt genau eine Antwortzeile. | OQ-12, OQ-13, W-04, W-05 |
| **M8** | `controller.tcp.server` | **Erstes Ende-zu-Ende-Ergebnis:** Die Original-`RobiAPI` verbindet sich, alle Methoden funktionieren. Last- und Fehlertests aus test_strategy §4.2 sind grün. Die gemessene Antwortzeit wird berichtet. | OQ-08, OQ-14, OQ-15 |
| **M9** | `controller.web` (App, WS-Nachrichten) + minimale View (SVG: Szene + Robi) | Browser zeigt die Startszene. Der WebSocket-Vertragstest ist grün. | – |
| **M10** | `app.py` Runtime: Sim-Loop (Echtzeit), Broadcast, `lifespan`, `__main__`, `config` | `python -m robiemu` startet. Ein Steuerprogramm (`pendeln`) bewegt den Robi sichtbar im Browser. Echtzeit wird geprüft: 10 s Programmzeit ≈ 10 s Simulationszeit (Messwert berichten). | – |
| **M11** | View: Sensor-Panel, LEDs, Verbindungsstatus, Encoder, Interaktion (ziehen, drehen, entfernen, Reset, manuelle Steuerung) | Die manuelle Checkliste (test_strategy §5) wird vom **Benutzer** abgehakt. Web-Aktionstests sind grün. | OQ-11, OQ-20, OQ-21, OQ-25, OQ-26 |
| **M12** | Szenen für alle massgebenden Programme + E2E-Tests | Jedes Programm aus OQ-01 erfüllt seine Erwartung (test_strategy §6). Die Ergebnisse stehen im Tagebuch. | **OQ-01**, OQ-16 (Kalibrierung) |
| **M13** | Feinschliff: README (Installation, Start, Bedienung), Problemzerlegung aktualisieren, Vorführskript | Eine frische Installation nach README funktioniert auf der Zielplattform. | OQ-22, OQ-23, OQ-24 |

## Risiken und Gegenmassnahmen

| Risiko | Gegenmassnahme |
|--------|----------------|
| Offene Fragen zu Sensorwerten bleiben ungeklärt | Profil und Kennlinien sind Daten (ADR-09). Mit Defaults weiterarbeiten, später nur Daten anpassen. Optional mit RobiSim3D messen (OQ-16). |
| Programme verhalten sich trotz korrekter API anders als auf dem realen Robi (Kalibrierung) | Kalibrierungstests (MOT-11) und E2E-Szenen mit Toleranzen |
| Event-Loop blockiert bei hoher Last | Lasttest in M8, Laufzeitmessung in M10. Model-Funktionen kurz halten. |
| Frontend wächst unkontrolliert | Strikte Trennung in kleine JS-Module, keine Physik, nur Vertrag aus §3.3 |
| KI-generierter Code wird nicht verstanden | Kleine Meilensteine, Review durch den Benutzer, Tagebuch dokumentiert Fehler und Korrekturen |
