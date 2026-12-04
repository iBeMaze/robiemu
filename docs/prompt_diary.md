# Prompt-Tagebuch RobiEmu

Dieses Tagebuch dokumentiert jeden Prompt des Benutzers **vollstaendig,
unveraendert und fortlaufend nummeriert** – auch ueber mehrere
Claude-Code-Sessions hinweg.

- Neue Eintraege werden automatisch durch den `UserPromptSubmit`-Hook
  `.claude/hooks/prompt_diary.py` angelegt.
- Die Abschnitte ab «Ziel des Prompts» ergaenzt Claude nach der Bearbeitung.
- Der Abschnitt «Manuelle Verifikation durch den Benutzer» wird
  ausschliesslich vom Benutzer ausgefuellt.
- Der Abschnitt «Originalprompt» darf nachtraeglich **nie** veraendert
  werden. Pruefung: `python3 .claude/hooks/prompt_diary.py --verify`
- Der HTML-Kommentar `prompt-meta` jedes Eintrags dient der
  Duplikaterkennung und Integritaetspruefung und darf nicht entfernt werden.

---

## Prompt 001 – Projektsetup, CLAUDE.md und Prompt-Tagebuch

<!-- prompt-meta: {"number": 1, "sha256": "d4542f293e1196d844b4c0f98f930640ed8e6b41399e79b8368cb23fcb8cea1f", "session": "76d48b68-e10e-4f64-afc2-e3a8fe85b2df", "recorded": "2026-12-04T16:19:48+01:00"} -->

**Datum und Uhrzeit:** 2026-12-04 16:19:48 +0100

### Originalprompt

```text
Wir entwickeln im Rahmen des OST-Moduls AI-Assisted Programming einen Emulator für den Schulroboter Robi. Das Projekt trägt den Namen RobiEmu.

Du unterstützt mich bei der Planung, Implementierung, Dokumentation und beim Testing des Projekts.

Erstelle zunächst eine `CLAUDE.md` mit folgenden persistenten Projektanweisungen:

- Schrittweise Entwicklung nach dem Top-down-Prinzip.
- Problem Decomposition vor der Implementierung.
- Verständlicher, modularer und wartbarer Code.
- KISS, DRY und Single Responsibility Principle.
- Python Type Hints und aussagekräftige Docstrings.
- Doctests für sämtliche Funktionen und Methoden der Business-Logik.
- Implementierungen müssen getestet und überprüft werden.
- Ungeklärte Anforderungen dürfen nicht ohne Rücksprache festgelegt werden.

Erstelle zusätzlich ein Prompt-Tagebuch unter `docs/prompt_diary.md`.

Jeder meiner Prompts muss vollständig, unverändert und fortlaufend nummeriert dokumentiert werden. Die Nummerierung muss auch über mehrere Claude-Code-Sessions hinweg bestehen bleiben.

Verwende folgende Struktur pro Eintrag:

- Prompt-Nummer und Kurztitel
- Datum und Uhrzeit
- Originalprompt
- Ziel des Prompts
- Umsetzung durch die KI
- Betroffene Dateien
- Tests und Testergebnisse
- Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze
- Korrekturen und Erkenntnisse
- Manuelle Verifikation durch den Benutzer

Richte einen `UserPromptSubmit`-Hook ein, welcher meine Prompts automatisch erfasst. Verhindere doppelte Einträge und überprüfe die Funktion der automatischen Erfassung. Ergänze nach jeder Bearbeitung die Ergebnisse im Tagebuch.

Erfinde keine Testergebnisse oder Benutzerbewertungen. Bereits dokumentierte Originalprompts dürfen nicht nachträglich verändert werden.

Dokumentiere diesen Prompt als Prompt 001.

Erstelle ausserdem eine initiale `README.md` und eine geeignete `.gitignore`.

Beginne noch nicht mit der Implementierung des Emulators.
```

### Ziel des Prompts

Projektsetup für RobiEmu ohne Emulator-Implementierung: persistente
Projektanweisungen (`CLAUDE.md`), Prompt-Tagebuch mit automatischer,
sessionübergreifend nummerierter Erfassung per `UserPromptSubmit`-Hook inkl.
Duplikatschutz, sowie initiale `README.md` und `.gitignore`.

### Umsetzung durch die KI

- `CLAUDE.md` mit den geforderten Arbeits- und Qualitätsregeln sowie den
  Regeln für das Prompt-Tagebuch erstellt.
- Hook-Skript `.claude/hooks/prompt_diary.py` (nur Standardbibliothek):
  - Nummer = höchste Nummer im Tagebuch + 1 → keine separate Zustandsdatei,
    sessionübergreifend konsistent.
  - Prompt wird unverändert in einen Codeblock geschrieben, dessen
    Backtick-Zaun länger ist als jede Backtick-Folge im Prompt.
  - Pro Eintrag ein `prompt-meta`-Kommentar (Nummer, SHA-256, Session,
    Zeitstempel).
  - Duplikat = gleiche Session + gleicher Text + < 60 s seit dem letzten
    Eintrag (z. B. doppelt ausgelöster Hook).
  - `--verify` prüft fortlaufende Nummerierung und Unverändertheit aller
    Originalprompts über den Hash.
  - Dateisperre (`fcntl.flock`) gegen gleichzeitige Schreibzugriffe; der Hook
    blockiert nie einen Prompt (Exit-Code immer 0).
- Hook in `.claude/settings.json` registriert.
- Prompt 001 wurde (da der Hook zum Zeitpunkt des Prompts noch nicht
  existierte) über genau den konfigurierten Hook-Befehl nachgetragen, nicht
  von Hand.
- `README.md` (ersetzt die GitLab-Vorlage) und `.gitignore` (bestehende Datei
  um Test-, Tool-, Claude-lokale und OS-Einträge ergänzt) erstellt.

### Betroffene Dateien

- `CLAUDE.md` (neu)
- `README.md` (neu, ersetzt GitLab-Vorlage)
- `.gitignore` (ergänzt)
- `.claude/settings.json` (neu)
- `.claude/hooks/prompt_diary.py` (neu)
- `tests/test_prompt_diary_hook.py` (neu)
- `docs/prompt_diary.md` (neu)

### Tests und Testergebnisse

- `python3 -m doctest -v .claude/hooks/prompt_diary.py` →
  `41 tests in 21 items. 41 passed.` (Python 3.15.2; zusätzlich mit
  `.venv` Python 3.12.16 ohne Fehler)
- `python3 -m unittest discover -s tests -v` → `Ran 6 tests ... OK`
  (sequenzielle Nummerierung, Nummerierung über mehrere Sessions,
  Duplikatschutz, wortgetreue Speicherung inkl. Backticks/Umlauten,
  Erkennung veränderter Prompts, ungültige Eingabe blockiert nicht).
- Manueller Hook-Aufruf mit dem Befehl aus `settings.json` (zweimal mit
  identischem Ereignis): 1. Aufruf → «Prompt 001 erfasst», 2. Aufruf →
  «Duplikat erkannt»; `--verify` → `OK`.
- **Noch nicht verifiziert:** Auslösung durch Claude Code selbst bei einem
  echten Prompt. Hooks werden beim Sessionstart geladen; die Prüfung erfolgt
  mit dem nächsten Prompt (erwartet: Eintrag 002).
- **Nachtrag (Prompt 002):** Live-Auslösung verifiziert. Beim Absenden von
  Prompt 002 meldete Claude Code «UserPromptSubmit hook success: …
  Prompt 002 … erfasst», und Eintrag 002 wurde automatisch angelegt
  (ohne Neustart der Session).

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

Keine aufgetreten.

### Korrekturen und Erkenntnisse

- Der Prompt wurde als eingefügter Text übermittelt; im Tagebuch steht der
  Prompttext ohne die technische Einfügemarkierung der Oberfläche.
- Duplikatfenster (60 s, gleiche Session) ist eine Annahme und mit dem
  Benutzer abzustimmen.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 002 – Anforderungsanalyse der Referenzen

<!-- prompt-meta: {"number": 2, "sha256": "7408a00cdecf7f0882458da91d3226a050ac89c66561f04cc0562805d249d56f", "session": "76d48b68-e10e-4f64-afc2-e3a8fe85b2df", "recorded": "2026-12-04T16:23:27+01:00"} -->

**Datum und Uhrzeit:** 2026-12-04 16:23:27 +0100

### Originalprompt

```text


<pasted_content id="f97f">
Analysiere die Aufgabenstellung, die Roboter-Dokumentation und die bestehenden Robi-Steuerprogramme im Verzeichnis `references/`.

Ziel ist es, die Anforderungen an RobiEmu vollständig zu verstehen, bevor mit dem Software Design begonnen wird.

Untersuche insbesondere:

- Funktionale und nichtfunktionale Anforderungen
- Aufbau und Eigenschaften des realen Roboters
- Motoren und Bewegungsverhalten
- Sensoren und Sensorwerte
- LEDs und Encoder
- Verfügbare Robi-API-Befehle
- TCP-Kommunikationsprotokoll
- Kompatibilität mit bestehenden Steuerprogrammen
- Anforderungen an die Simulationsumgebung
- Anforderungen an die Benutzeroberfläche
- Bewertungskriterien und Testing-Anforderungen

Unterscheide zwischen expliziten Anforderungen, abgeleiteten Anforderungen, Annahmen und offenen Fragen.

Vergib eindeutige Requirement-IDs und dokumentiere jeweils die Quelle der Anforderung.

Erstelle folgende Dokumente:

- `docs/requirements.md`
- `docs/open_questions.md`
- `docs/robi_api.md`

Identifiziere fehlende Informationen und Widersprüche. Präsentiere mir anschliessend die offenen Fragen, damit wir diese gemeinsam klären können.

Beginne noch nicht mit der Implementierung oder dem detaillierten Software Design.

Dokumentiere diesen Prompt und dessen Ergebnisse gemäss den Vorgaben in der CLAUDE.md.
</pasted_content id="f97f">

```

### Ziel des Prompts

Vollständiges Verständnis der Anforderungen an RobiEmu vor dem Software
Design. Dazu werden Aufgabenstellung, Robi-Dokumentation und bestehende
Steuerprogramme analysiert. Ergebnis: Anforderungen mit IDs und Quellen,
getrennt nach explizit, abgeleitet, Annahme und offener Frage. Dazu kommen
eine API- und Protokollbeschreibung sowie eine Liste offener Fragen und
Widersprüche. Keine Implementierung, kein Detaildesign.

### Umsetzung durch die KI

- Analysierte Quellen:
  - Aufgabenstellung (2 S.), inklusive eingebettetem Emulator-Screenshot
    (extrahiert und vergrössert)
  - Selbststudienkurs V4.1 (32 S.) und ältere Version 1.7 (19 S.), inklusive
    gerenderter Abbildungen für Sensorlayout, LEDs und alten RobiSim
  - `RobiAPI.py`, `Verbindung.py`, `Sanduhr.py`, `Robi.py`
  - beide Notebooks (Code und gespeicherte Ausgaben)
  - Kursfolien, gezielt nach projektrelevanten Inhalten durchsucht
  - RobiSim3D: nur Zeichenketten der `RobiSimulator.dll`, nicht ausgeführt
    (Windows-Binary). Ergebnis: unterstützte Befehle `drive`, `turn`, `stop`,
    `setLeft/RightDriveSpeed`, `getDistSensorValues`, kein `setPatternLED`.
- Erstellt:
  - `docs/requirements.md`: 96 Anforderungen in 12 Bereichen mit Typ
    (E/A/O), Quelle und Bezug zu offenen Fragen, 7 Annahmen.
  - `docs/open_questions.md`: 8 Widersprüche (W-01…W-08) und 24 offene
    Fragen (OQ-01…OQ-24), jeweils mit Vorschlag.
  - `docs/robi_api.md`: Client-Klassen, Protokoll, Befehlstabelle,
    Sensorlayout V4.1, Schwellwerte aller Programme, Nutzungsmatrix und
    Lastprofil.
- Wichtigste Befunde:
  - `Robi.py` (Musterlösung 2023) nutzt das alte 16-Sensor-Modell und ist mit
    der mitgelieferten `RobiAPI` (10 Werte) nicht lauffähig (W-01).
  - Die Polarität der Sensorwerte ist zwischen den Quellen widersprüchlich
    (W-02, W-03).
  - Der Client blockiert für immer, wenn der Server nicht antwortet (W-04).
  - `setPatternLEDColor` sendet `setPatternLED` (W-05).

### Betroffene Dateien

- `docs/requirements.md` (neu)
- `docs/open_questions.md` (neu)
- `docs/robi_api.md` (neu)
- `docs/prompt_diary.md` (Eintrag 002, Nachtrag in Eintrag 001)

### Tests und Testergebnisse

- Querverweis-Prüfung per Skript: Alle in den drei Dokumenten referenzierten
  `W-xx` und `OQ-xx` sind in `open_questions.md` definiert. Es gibt keine
  doppelten Anforderungs-IDs (96 Tabellenzeilen).
- W-01 experimentell bestätigt: Mit der originalen `RobiAPI.py` gegen einen
  Test-Socket-Server (`.venv`, Python 3.12.16):
  - 10 Werte → `getDistSensorValues` OK, `readSensor(10)` →
    `IndexError: list index out of range`
  - 16 Werte → `IndexError: list assignment index out of range` bereits in
    `getDistSensorValues`
- W-04 experimentell bestätigt: Wenn der Server nicht antwortet, war
  `drive(10)` nach 3 s noch blockiert (`True`), trotz Client-Timeout von 1 s.
- `prompt_diary.py --verify` → `OK`.
- Inhaltliche Richtigkeit der Anforderungen: **noch nicht** durch den
  Benutzer geprüft.

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- Zwei Hilfsskripte zum Auslesen der Notebooks schlugen mit `SyntaxError`
  fehl (verschachtelte Anführungszeichen in `python3 -c '…'`). Gelöst durch
  separate Skriptdateien im Scratchpad.
- Ein `sed`-Aufruf auf eine bereits gekürzte Ausgabe lieferte nichts (falsche
  Datei). Mit der Originaltextdatei erneut ausgeführt.
- Keine inhaltlichen Halluzinationen festgestellt. Das Risiko liegt bei den
  abgeleiteten Aussagen, z. B. zur Drehrichtung (W-06) und Sensorpolarität.
  Diese sind deshalb als Widerspruch bzw. Annahme markiert und nicht
  festgelegt.

### Korrekturen und Erkenntnisse

- Die Referenzen beschreiben zwei Robi-Generationen: rund mit 16 Sensoren
  (DOC1, Screenshot der Aufgabenstellung, `Robi.py`) und V4.1 mit 10 Sensoren
  (DOC4, `RobiAPI.py`, Notebooks). Diese Entscheidung ist die wichtigste
  offene Frage für das Design.
- Weil die Steuerprogramme mit Wanduhrzeit arbeiten, muss die Simulation in
  Echtzeit laufen (ENV-08). Wegen des Pollings ohne Pause braucht es einen
  leistungsfähigen, nicht blockierenden Server (KOMP-05).
- Der Kurs verlangt Top-down-Entwurf und Bottom-up-Implementierung
  (EVAL-05). Das bestätigt die Vorgaben in `CLAUDE.md`.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 003 – Software Design (MVC-Webapp)

<!-- prompt-meta: {"number": 3, "sha256": "91cab3ce1dfe825bb0867aa02e0aa45e28cc4c7b225eace81c2cb2b92ceff02a", "session": "76d48b68-e10e-4f64-afc2-e3a8fe85b2df", "recorded": "2026-12-04T16:38:50+01:00"} -->

**Datum und Uhrzeit:** 2026-12-04 16:38:50 +0100

### Originalprompt

```text


<pasted_content id="f97f">
Erstelle auf Basis der bisher erarbeiteten Anforderungen und geklärten Fragen das Software Design für RobiEmu.

Für das Projekt wurde eine MVC-Architektur mit einer lokal gehosteten Webapp gewählt.

Der vorgesehene Technology Stack ist:

- Python für die gesamte Business-Logik
- FastAPI als Webserver
- HTML, CSS und Vanilla JavaScript als Frontend
- HTML5 Canvas oder SVG zur Visualisierung
- WebSocket zur Übertragung des Simulationszustands
- TCP-Sockets für bestehende Robi-Steuerprogramme
- Python Doctests für die Business-Logik

Die MVC-Architektur soll folgendermassen aufgebaut sein:

**Model:**
Enthält die gesamte Simulationslogik, den Roboterzustand, die Kinematik, Sensorberechnungen, Kollisionserkennung und das Umgebungsmodell.

**View:**
Browserbasierte Visualisierung des Roboters, seiner Umgebung, Sensorwerte und Zustände. Keine physikalischen Berechnungen im Frontend.

**Controller:**
Zwei unterschiedliche Schnittstellen zur Steuerung desselben Models:

- TCP Controller für externe Robi-Steuerprogramme
- Web Controller für die manuelle Steuerung über das Web UI

Das Model muss unabhängig vom UI und den Kommunikationsschnittstellen entwickelt und getestet werden können.

Erarbeite folgende Punkte:

1. Hierarchische Problem Decomposition nach dem Top-down-Prinzip als Baumstruktur.
2. MVC-Architektur inklusive Mermaid-Diagramm.
3. Verantwortlichkeiten der einzelnen Komponenten.
4. Schnittstellen und Abhängigkeiten zwischen den Komponenten.
5. Vorgeschlagene Projekt- und Verzeichnisstruktur.
6. Teststrategie für Model, View und Controller.
7. Schrittweiser Implementierungsplan mit überprüfbaren Meilensteinen.
8. Dokumentation und Begründung der Architekturentscheidungen.

Erstelle folgende Dokumente:

- `docs/problem_decomposition.md`
- `docs/architecture.md`
- `docs/architecture_decisions.md`
- `docs/test_strategy.md`
- `docs/implementation_plan.md`

Ergänze die CLAUDE.md um die festgelegten Architekturvorgaben.

Achte darauf, dass die Teilprobleme möglichst unabhängig voneinander implementiert und getestet werden können.

Präsentiere mir den Architekturvorschlag zur Überprüfung, bevor du mit der Implementierung beginnst.

Dokumentiere diesen Prompt und dessen Ergebnisse gemäss den Vorgaben in der CLAUDE.md.
</pasted_content id="f97f">

```

### Ziel des Prompts

Software Design für RobiEmu auf Basis der Anforderungen erstellen. Vorgaben:
MVC als lokal gehostete Webapp (FastAPI, Vanilla JS, Canvas/SVG,
WebSocket, TCP), Model unabhängig von UI und Schnittstellen testbar.

Lieferumfang:
- Problemzerlegung als Baum
- Architektur mit Mermaid
- Verantwortlichkeiten und Schnittstellen der Komponenten
- Verzeichnisstruktur
- Teststrategie
- Meilensteinplan
- ADRs
- Ergänzung der `CLAUDE.md`

Vor der Implementierung soll der Benutzer den Entwurf prüfen.

### Umsetzung durch die KI

- Festgestellt: Die offenen Fragen aus Prompt 002 wurden noch **nicht**
  beantwortet. Geklärt sind nur OQ-17 und OQ-18 (durch die Vorgaben dieses
  Prompts). Gemäss `CLAUDE.md` wurden die übrigen Fragen nicht festgelegt.
  Stattdessen ist das Design so aufgebaut, dass alle betroffenen Werte
  Konfiguration bzw. Profil-Daten sind (ADR-09, architecture.md §6).
- `docs/problem_decomposition.md`:
  - Baum über 4 Ebenen (Model, Controller, View, Runtime) bis zu
    Blattfunktionen mit Doctest-Pflicht
  - Abhängigkeitstabelle zur unabhängigen Testbarkeit
  - Rückverfolgbarkeit zu den Anforderungen
- `docs/architecture.md`:
  - 3 Mermaid-Diagramme (Komponenten, TCP-Sequenz, Event-Loop)
  - Verantwortlichkeiten je Modul
  - Schnittstelle der `Simulation`-Fassade
  - WebSocket-Vertrag und Szenenformat
  - Nebenläufigkeits- und Zeitmodell
  - Verzeichnisstruktur
  - Tabelle der Konfigurationspunkte aus offenen Fragen
- `docs/architecture_decisions.md`: 14 ADRs, getrennt nach „festgelegt“
  und „vorgeschlagen“. Kernpunkte:
  - eine asyncio-Loop ohne Threads
  - fester Zeitschritt in Echtzeit
  - Model ohne Frameworks, per Architekturtest erzwungen
  - gemeinsame Befehlsschicht
  - SVG statt Canvas
  - Profil als Daten
- `docs/test_strategy.md`:
  - Testpyramide mit Doctests, Unit-, Architektur-, Integrations- (TCP mit
    Original-RobiAPI, WebSocket) und E2E-Tests
  - manuelle View-Checkliste
- `docs/implementation_plan.md`: Meilensteine M0–M13 (bottom-up), jeweils
  mit überprüfbarem Abnahmekriterium und den betroffenen offenen Fragen.
- `docs/open_questions.md`:
  - OQ-17 und OQ-18 als geklärt markiert
  - neue Fragen OQ-25 (manuell vs. TCP), OQ-26 (Robi ziehen) und OQ-27
    (Clientbibliothek im Repo)
- `CLAUDE.md`: Abschnitt „Architektur (festgelegt in Prompt 003)“ ergänzt,
  Testbefehle um die geplanten pytest-Aufrufe erweitert.

### Betroffene Dateien

- `docs/problem_decomposition.md` (neu)
- `docs/architecture.md` (neu)
- `docs/architecture_decisions.md` (neu)
- `docs/test_strategy.md` (neu)
- `docs/implementation_plan.md` (neu)
- `docs/open_questions.md` (geändert)
- `CLAUDE.md` (geändert)
- `docs/prompt_diary.md` (Eintrag 003)

### Tests und Testergebnisse

- Es wurde kein Code erstellt, daher gibt es keine Code-Tests.
- Querverweis-Prüfung per Skript über alle Dokumente: Alle referenzierten
  `W-xx`/`OQ-xx`, `ADR-xx` und Anforderungs-IDs sind definiert. Ausgabe:
  keine undefinierten Referenzen.
- **Nicht geprüft:** Die Syntax der 4 Mermaid-Diagramme wurde nicht mit
  einem Renderer validiert (`mermaid-cli` hätte einen Chromium-Download
  erfordert). Die Prüfung erfolgt beim Anzeigen, z. B. in GitLab.
- `prompt_diary.py --verify` → `OK`.

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- Der Prompt spricht von „geklärten Fragen“. Tatsächlich war bis dahin keine
  der Fragen aus Prompt 002 beantwortet. Die KI hat das offengelegt, statt
  die eigenen Vorschläge stillschweigend als geklärt zu behandeln.
- Beim Einfügen der neuen offenen Fragen landete der Abschnitt zunächst vor
  OQ-24 (falsche Reihenfolge). Er wurde per Skript ans Dateiende verschoben.
- In ADR-04 war ein unvollständiger Satz („10 mm/s… bis …“). Korrigiert.

### Korrekturen und Erkenntnisse

- Konflikt zwischen „Top-down“ (`CLAUDE.md`) und dem Kurs („design top-down,
  implement bottom-up“): aufgelöst in ADR-14 und in `CLAUDE.md` ergänzt.
- Mit zwei Controllern auf ein Model braucht es eine Vorrangregel
  (OQ-25), die in den Vorgaben nicht vorkam.
- Wenn alle Komponenten in einer asyncio-Loop laufen, entfallen Locks. Das
  ist für die Robustheit wichtiger als die rohe Performance.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)
