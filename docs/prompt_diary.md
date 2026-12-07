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
  Integritaetspruefung und darf nicht entfernt werden. (Die fruehere
  Duplikaterkennung wurde mit Prompt 005 entfernt, siehe F-09.)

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

---

## Prompt 004 – Kritische Prüfung externer Review-Findings

<!-- prompt-meta: {"number": 4, "sha256": "3eec2d616fa19b67bca43792c249f750e73f0433f1d4b43754eacff466f31a88", "session": "76d48b68-e10e-4f64-afc2-e3a8fe85b2df", "recorded": "2026-12-04T18:30:21+01:00"} -->

**Datum und Uhrzeit:** 2026-12-04 18:30:21 +0100

### Originalprompt

```text


<pasted_content id="f97f">
Eine unabhängige KI hat den aktuellen Stand des GitHub-Repositorys überprüft. Dabei wurden folgende Findings identifiziert:

- F-01: Das Model verwendet aktuell mm, Grad und SVG-Koordinaten statt SI-Einheiten und mathematischem Koordinatensystem.
- F-02: Auch bei einer einzelnen asyncio-Event-Loop sind Race Conditions bei await-Unterbrechungen möglich.
- F-03: Langsame WebSocket-Clients dürfen den Broadcast nicht blockieren.
- F-04: Die Abhängigkeit von M9 zu M7 fehlt möglicherweise im Meilensteinplan.
- F-05: Über mehrere TCP-Pakete verteilte CRLF-Zeilenenden müssen explizit getestet werden.
- F-06: Performance-Aussagen bezüglich 1000 Requests/s sind noch nicht durch Messungen belegt.
- F-07: Die Doctest-Pflicht betrifft auch private Funktionen und Methoden der Business-Logik.
- F-08: Der Prompt-Tagebuch-Hook verwendet fcntl und ist deshalb nicht unter nativem Windows lauffähig.
- F-09: Die Duplikaterkennung kann absichtlich wiederholte Benutzerprompts verwerfen.
- F-10: Markdown-Überschriften innerhalb eines Originalprompts können die Nummerierung und Integritätsprüfung des Prompt-Tagebuchs verfälschen.

Überprüfe diese Findings kritisch anhand des bestehenden Codes und der Dokumentation. Übernimm sie nicht ungeprüft.

Dokumentiere pro Finding, ob es zutrifft, welche Auswirkungen es hat und welche Korrektur du vorschlägst.

Erstelle `docs/review_findings.md`, dokumentiere diesen Prompt im Prompt-Tagebuch und warte vor der Umsetzung auf meine Freigabe.
</pasted_content id="f97f">

```

### Ziel des Prompts

Die 10 Findings (F-01…F-10) einer externen KI-Prüfung des Repositorys
kritisch und **nicht ungeprüft** bewerten. Pro Finding: trifft es zu, welche
Auswirkung hat es, welche Korrektur wird vorgeschlagen. Das Ergebnis kommt in
`docs/review_findings.md`. Umsetzung erst nach Freigabe.

### Umsetzung durch die KI

- Stand festgestellt: Remote GitHub, Commit `7e9b9b3`, noch kein Model-Code.
  F-01 bis F-07 betreffen den Entwurf, F-08 bis F-10 den Hook-Code.
- Jedes Finding an den konkreten Textstellen (grep) bzw. am Code geprüft,
  wo möglich experimentell:
  - **F-10:** Tests gegen `record_prompt` und `verify_diary`. Gewöhnliche
    Überschriften sind harmlos (a), `## Prompt <Zahl>` im Prompt verfälscht
    Nummerierung und Prüfung (b). **Neu gefunden (c):** Ein
    `prompt-meta`-Kommentar im Prompt führt bei jedem weiteren Prompt zu
    `KeyError`, Prompts werden dann still nicht mehr erfasst.
  - **F-09:** Prompt „weiter“ nach 30 s → verworfen (`None`).
  - **F-08:** Fehlen von `fcntl` per Platzhaltermodul simuliert → Exit-Code 1,
    kein Eintrag. Zusätzlich gefunden: Das `try/except` in `main()` greift
    bei Importfehlern nicht.
  - **F-06:** Basislinie gemessen (minimaler asyncio-Server ohne Model gegen
    die Original-`RobiAPI`).
  - **F-05:** Folge simuliert: Eine zusätzliche leere Antwort verschiebt alle
    folgenden Antworten.
  - **F-07:** AST-Auswertung des Hook-Skripts.
- Bewertungen:
  - zutreffend: 7 Findings
  - teilweise zutreffend: 2 (F-01: Entwurf statt Code, keine
    Anforderungsverletzung, aber berechtigte Kopplungskritik; F-10: zu breit
    formuliert, aber mit gravierender Zusatzvariante)
  - der bekannte, noch offene Kompromiss F-09 wird als zutreffend gewertet
- Pro Finding ist ein Korrekturvorschlag dokumentiert. Dazu kommen 6
  priorisierte Umsetzungspakete und 5 Entscheidungsfragen an den Benutzer.
- **Keine Korrektur umgesetzt**, wie verlangt. Geändert wurden nur
  `docs/review_findings.md` (neu) und dieses Tagebuch.

### Betroffene Dateien

- `docs/review_findings.md` (neu)
- `docs/prompt_diary.md` (Eintrag 004)

### Tests und Testergebnisse

Alle Experimente liefen mit Hilfsskripten im Scratchpad, ohne Änderung am
Projektcode. Echte Ausgaben:

- F-10a: `Nummern: [1, 2] | verify: OK`
- F-10b: `Nummern: [1, 43]`, `verify` meldet 4 Fehler, darunter
  `Nummerierung nicht fortlaufend: erwartet 002, gefunden 042.`
- F-10c: `KeyError: 'sha256'` in `parse_entry_metas`
- F-09: `weiter@0s -> 1 | weiter@30s -> None | weiter@61s -> 2`
- F-08: `ModuleNotFoundError … F-08 exit code: 1 | Tagebuch angelegt: nein`
- F-06 (Python 3.12.16, x86_64, 16 Kerne, localhost, **ohne Model**):
  - `drive(10)`: 49,277 Req/s, Median 0.020 ms, p99 0.026 ms
  - `getDistSensorValues()`: 25,111 Req/s, Median 0.039 ms, p99 0.069 ms
- F-05: Nach einer zusätzlichen leeren Antwort liefert der
  1. `getDistSensorValues` `[0, …, 0]`, der 2. die Werte des 1.
  (Verschiebung um eine Antwort)
- F-07: ohne Doctest im Hook: `EntryMeta`, `diary_path_from_env`,
  `run_hook`, `main`
- `prompt_diary.py --verify` auf dem echten Tagebuch → `OK` (nicht von F-10
  betroffen).
- **Nicht getestet:** F-08 auf nativem Windows (nicht verfügbar, nur
  simuliert).

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- **Fehler der KI in früheren Prompts, durch das Review aufgedeckt:**
  - Prompt 003: Aussagen „Race Conditions sind ausgeschlossen“ und „1000
    Requests/s problemlos“ waren unbelegt bzw. zu absolut (F-02, F-06).
  - Prompt 002: Die Lastschätzung „hundert bis tausend Requests/s“ war um
    mehr als Faktor 10 zu tief (F-06b).
  - Prompt 001: Der Hook parst nicht fence-bewusst (F-10) und ist nicht
    portabel (F-08). Die Abhängigkeit M9 → M7 fehlte (F-04). Die
    Teststrategie widersprach der Doctest-Anforderung (F-07).
- Das externe Review war in einem Punkt zu breit (F-10: „Markdown-Überschriften“
  allgemein) und in einem Punkt ungenau (F-01: „das Model verwendet“, obwohl
  noch kein Model-Code existiert).

### Korrekturen und Erkenntnisse

- Die Kombination von Review und Experiment war wertvoll. Sie hat zwei
  Probleme sichtbar gemacht, die das Review selbst nicht genannt hatte und
  die schwerer wiegen als das gemeldete Finding (F-10c, F-05-Folge).
- Die eigenen Tests des Hooks (Prompt 001) deckten nur die erwarteten Fälle
  ab. Für Prompts mit dem Tagebuchformat selbst fehlten Negativtests.
- Unbelegte Leistungsaussagen werden künftig nur noch mit Messung oder als
  Hypothese markiert dokumentiert.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 005 – Entscheide zum Review und Umsetzung Paket 1 (Hook)

<!-- prompt-meta: {"number": 5, "sha256": "8539b236eebff9d224f656ad18d6dc858da660f7e6dce35fdf9320361176bc1c", "session": "76d48b68-e10e-4f64-afc2-e3a8fe85b2df", "recorded": "2026-12-04T18:38:02+01:00"} -->

**Datum und Uhrzeit:** 2026-12-04 18:38:02 +0100

### Originalprompt

```text


<pasted_content id="f97f">
Folgende Entscheidungen werden getroffen:

- **F-09:** Option B. Entferne die zeitbasierte Duplikaterkennung. Auch absichtlich wiederholte Prompts müssen vollständig dokumentiert werden.
- **F-05:** Leere Zeilen bleiben unbeantwortet. Präzisiere COM-08 entsprechend: Jeder nicht-leere Request wird beantwortet. Stelle sicher, dass fragmentierte CRLF-Zeilenenden korrekt verarbeitet werden.
- **F-01:** SI-Einheiten werden übernommen (m, s, rad). Verwende ein mathematisches Koordinatensystem mit positiver Y-Achse nach oben und positiven Winkeln gegen den Uhrzeigersinn. Die notwendigen Umrechnungen erfolgen an den Schnittstellen.
- **F-06:** Die vorgeschlagenen Performance-Grenzwerte werden als Abnahmekriterien angenommen:
  - TCP-Antwortzeit: Median unter 1 ms, p99 unter 5 ms.
  - Abweichung von der Echtzeit unter 1 %.
  - Durchschnittlich mindestens 25 Zustands-Updates pro Sekunde an den Browser bei einer Sollfrequenz von 30 Hz.

Dokumentiere bei den Performance-Tests jeweils die Testumgebung, Testdauer und Lastbedingungen. Die Grenzwerte gelten für den lokalen Betrieb und müssen unter gleichzeitig laufender Simulation überprüft werden.

**W-01 / OQ-01:**

Robi V4.1 Python mit zehn Sensoren wird als primäres Robotermodell festgelegt. Als primäre Grundlage für die Kompatibilität dienen meine Steuerprogramme aus RobiV0_Abgabe.ipynb und die originale RobiAPI.py.

Die ältere Version mit 16 Sensoren muss vorerst nicht unterstützt werden. Die endgültige Liste der abzunehmenden Steuerprogramme wird separat festgelegt.

Aktualisiere die betroffenen Requirements, ADRs, offenen Fragen und Architektur-Dokumente.

Die sechs Umsetzungspakete werden einzeln freigegeben.

Beginne jetzt ausschliesslich mit Paket 1:

- F-10: Robuste Erkennung der Tagebucheinträge
- F-09: Entfernung der zeitbasierten Duplikaterkennung
- F-08: Plattformunabhängigkeit des Hooks
- Ergänzung der Hook-Doctests und Regressionstests

Stelle sicher, dass die bestehenden Tagebucheinträge und deren Originalprompts unverändert erhalten bleiben.

Führe sämtliche Hook-Tests und die Integritätsprüfung des Prompt-Tagebuchs aus.

Dokumentiere die Umsetzung und die tatsächlichen Testergebnisse im Prompt-Tagebuch. Beginne noch nicht mit Paket 2 oder M0.
</pasted_content id="f97f">

```

### Ziel des Prompts

1. Entscheide des Benutzers zu F-09, F-05, F-01, F-06 und W-01/OQ-01 in
   Requirements, ADRs, offenen Fragen und Architekturdokumenten festhalten.
2. **Nur Paket 1** umsetzen:
   - robuste Erkennung der Tagebucheinträge (F-10)
   - Entfernung der zeitbasierten Duplikaterkennung (F-09)
   - Plattformunabhängigkeit (F-08)
   - Doctests und Regressionstests
3. Bestehende Einträge und Originalprompts bleiben unverändert. Alle
   Hook-Tests und die Integritätsprüfung werden ausgeführt.
4. Kein Paket 2 und kein M0.

### Umsetzung durch die KI

**Vorher gesichert:** Byte-Kopie des Tagebuchs, alter Hook-Code und alle 5
Originalprompts, extrahiert mit dem alten Code (für den Vergleich danach).

**Hook (`.claude/hooks/prompt_diary.py`):**
- **F-10:** Neuer Zeilenscanner `scan_lines`/`_scan` nach CommonMark-Regeln.
  Er erkennt Codeblöcke mit ``` und ~~~; schliessen kann nur ein Zaun mit
  gleichem Zeichen und mindestens gleicher Länge. Überschriften,
  `prompt-meta` und «Originalprompt» werden nur **ausserhalb** von
  Codeblöcken ausgewertet. Weitere Änderungen:
  - Der `prompt-meta`-Kommentar muss die erste nicht-leere Zeile nach der
    Überschrift sein (`entry_meta`).
  - Defekte Metadaten lösen `ValueError` mit klarer Meldung aus, statt
    abzustürzen (`parse_meta`).
  - Neue Prüfungen in `--verify`: Nummer in `prompt-meta` gleich Überschrift,
    nicht geschlossener Codeblock (ein solcher würde folgende Einträge
    „verschlucken“; dieses Risiko entsteht erst durch das fence-bewusste
    Parsen).
- **F-09:** `is_duplicate` und `DUPLICATE_WINDOW_SECONDS` entfernt.
  `record_prompt` erzeugt bei jedem Aufruf einen Eintrag. Der Kopftext für
  neue Tagebücher wurde angepasst.
- **F-08:** Kontextmanager `exclusive_lock` mit `fcntl.flock` (POSIX) bzw.
  `msvcrt.locking` (Windows). Der Import erfolgt in der Funktion, damit
  Importfehler vom `try/except` in `main()` erfasst werden.
- **F-07 (Hook-Teil):** Doctests für **alle** Funktionen und Klassen,
  inklusive privater. `diary_path_from_env` und `run_hook` sind dafür
  testbar gemacht (Umgebung, Pfad und Zeit als Parameter).
- Das Format neuer Einträge (`render_entry`) ist **unverändert**.

**Regressionstests (`tests/test_prompt_diary_hook.py`):** 16 Tests, davon 10
neu:
- wiederholter Prompt wird zweimal erfasst
- `## Prompt 042` im Prompt
- `prompt-meta` im Prompt, danach weitere Prompts
- gefälschter Originalprompt-Abschnitt mit Zäunen
- Codeblock in einem Ergebnisabschnitt
- nicht geschlossener Codeblock
- defekte Metadaten ohne Traceback
- simuliertes Windows mit Fake-`msvcrt`
- kein Sperrmodul verfügbar
- echtes Tagebuch besteht `--verify`

Der Duplikat-Test ist entfallen.

**Tagebuch:** Im Kopftext ist ein Satz angepasst („dient der
Duplikaterkennung und …“ wäre sonst falsch). **Keine** Änderung an Einträgen
oder Originalprompts.

**Entscheide dokumentiert** (nur normative Stellen; die Überarbeitung des
Entwurfs bleibt bei den Paketen 2–6):
- `requirements.md`:
  - GEN-04 (V4.1), COM-06, COM-07 (fragmentiertes CRLF), COM-08 (nur
    nicht-leere Requests)
  - KOMP-01/02 (NBA und originale RobiAPI)
  - NFR-02/03 mit Grenzwerten, neu NFR-10 (≥ 25 Updates/s bei 30 Hz) und
    NFR-11 (Messbedingungen)
  - ANN-01/02 bestätigt
- `open_questions.md`:
  - W-01, W-04, OQ-02 geklärt; W-07 und OQ-01 teilweise geklärt
  - W-02 und W-03 mit Hinweis auf die NBA-Semantik, weiterhin offen
- `architecture_decisions.md`: ADR-09 Default V4.1, neu ADR-15
  (SI/mathematisches System).
- `architecture.md`: §3.1 auf ADR-15 umgestellt, mit Hinweis auf die
  verbleibenden mm-Beispiele (Paket 4); §6 W-01 festgelegt.
- `problem_decomposition.md`, `implementation_plan.md`: W-01-Bezüge
  aktualisiert.
- `review_findings.md`: Entscheide und Paketstatus.
- `CLAUDE.md`: Robotermodell, SI, Performance-Abnahme, keine
  Duplikaterkennung, Codeblöcke im Tagebuch schliessen.
- `README.md`: Windows-Hinweis zum Hook.

### Betroffene Dateien

- `.claude/hooks/prompt_diary.py` (überarbeitet)
- `tests/test_prompt_diary_hook.py` (überarbeitet)
- `docs/prompt_diary.md` (ein Satz im Kopftext, Eintrag 005)
- `docs/requirements.md`, `docs/open_questions.md`,
  `docs/architecture_decisions.md`, `docs/architecture.md`,
  `docs/problem_decomposition.md`, `docs/implementation_plan.md`,
  `docs/review_findings.md`
- `CLAUDE.md`, `README.md`

### Tests und Testergebnisse

Umgebung: Linux x86_64, System-Python 3.15.2 und `.venv` Python 3.12.16.

- Doctests Hook: `77 passed` (3.15.2) bzw. `77 passed and 0 failed` (3.12.16).
- Unittests: `Ran 16 tests … OK` mit beiden Python-Versionen.
- **Gegenprobe:** Die 16 neuen Tests gegen den **alten** Hook-Code ergeben
  `FAILED (failures=9)`. Die 9 Regressionstests erkennen also die alten
  Fehler (F-08 ×2, F-09, F-10 ×4, Verify-Robustheit ×2). Die 7 Basistests
  bestehen in beiden Versionen.
- **Unverändertheit:** Alle 5 Originalprompts, mit dem neuen Code extrahiert,
  sind identisch mit dem Snapshot aus dem alten Code (`True`). `diff`
  Tagebuch vorher/nachher zeigt nur den einen Kopftext-Satz (Zeile 15).
- `prompt_diary.py --verify` → `OK`.
- AST-Prüfung: keine Funktion oder Klasse im Hook ohne Doctest.
- Querverweis-Prüfung der Dokumente: keine undefinierten W/OQ-, ADR- oder
  Anforderungs-IDs, keine doppelten Anforderungs-IDs.
- **Nicht getestet:** natives Windows (nur Fake-`msvcrt`). Live-Auslösung
  des **neuen** Hook-Codes durch Claude Code: folgt mit dem nächsten Prompt
  (erwartet: Eintrag 006).
- **Nachtrag (Prompt 006):** Live-Auslösung des neuen Hook-Codes
  verifiziert. Beim Absenden von Prompt 006 meldete Claude Code «… als
  Prompt 006 … erfasst», Eintrag 006 wurde angelegt, `--verify` → `OK`.

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- Erster Entwurf von `_heading_number` enthielt eine überflüssige
  Doppelprüfung (`fullmatch(...) or match(...)`). Vor dem ersten Testlauf
  vereinfacht.
- Beim Entwurf zeigte sich ein **neues Risiko**, das durch die Korrektur
  selbst entsteht: Ein nicht geschlossener Codeblock würde alle folgenden
  Einträge unsichtbar machen. Abgefangen durch eine zusätzliche Prüfung in
  `--verify` und eine Regel in `CLAUDE.md`.
- Keine fehlgeschlagenen Testläufe mit dem neuen Code. Weil alle Tests auf
  Anhieb grün waren, wurde mit der Gegenprobe gegen den alten Code geprüft,
  dass die Tests überhaupt etwas prüfen.

### Korrekturen und Erkenntnisse

- „Alle Tests grün“ beweist allein nichts. Erst die Gegenprobe gegen den
  alten Code belegt, dass die Regressionstests die Fehler erkennen.
- Testbarkeit verbessert, indem Umgebung, Pfad und Zeit als Parameter
  übergeben werden. Dasselbe Prinzip wird für das Model gelten (Zeit wird
  übergeben, ADR-05).
- Paketgrenzen eingehalten: Die Entscheide sind an den normativen Stellen
  dokumentiert, die eigentliche Überarbeitung des Entwurfs (SI-Beispiele,
  Splitter-Design, Nebenläufigkeit) bleibt bei den Paketen 2–6.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 006 – Sensorsemantik festgelegt, Paket 2 (Zeilentrenner-Entwurf)

<!-- prompt-meta: {"number": 6, "sha256": "3fc2cd26d812a4c778cd5eee4f8c8beeb5eefdb81dd6645ccbab998a70ee337f", "session": "76d48b68-e10e-4f64-afc2-e3a8fe85b2df", "recorded": "2026-12-04T18:45:47+01:00"} -->

**Datum und Uhrzeit:** 2026-12-04 18:45:47 +0100

### Originalprompt

```text


<pasted_content id="f97f">
Folgende Entscheidungen werden getroffen:

**W-02 – Distanzsensoren:**
- ToF-Semantik gemäss Robi V4.1.
- Kleine Werte entsprechen einer kleinen Distanz zum Hindernis.
- Grosse Werte entsprechen einer grossen Distanz zum Hindernis.
- Messbereich und Maximalwert bleiben vorerst offen und konfigurierbar.

**W-03 – Bodensensoren:**
- Die Semantik richtet sich nach RobiV0_Abgabe.ipynb.
- Werte unter 400 entsprechen einem hellen Untergrund.
- Werte ab 400 entsprechen einem dunklen Untergrund.
- Grüne Bodenmarkierungen werden als dunkel erkannt.
- Die konkreten Sensorwerte und Kennlinien bleiben konfigurierbar.

Unterscheide weiterhin zwischen festgelegten Anforderungen und physikalischen Parametern, die noch am Originalsimulator validiert werden müssen.

Aktualisiere die betroffenen Requirements und offenen Fragen.

**Paket 2 wird freigegeben.**

Berücksichtige beim Entwurf des Protokoll-Zeilentrenners insbesondere folgende Fälle:

- CR, LF und CRLF als Zeilenende.
- CRLF über mehrere TCP-Pakete verteilt.
- Mehrere Requests innerhalb eines TCP-Pakets.
- Einzelne Requests über mehrere TCP-Pakete verteilt.
- Leere Zeilen.
- Unvollständige Requests im Puffer.
- Begrenzung der maximalen Puffergrösse.

Halte die Lösung möglichst einfach und trenne die Protokolllogik vollständig von der Netzwerkkommunikation.

Halte dich an die Vorgaben in CLAUDE.md und dokumentiere den Prompt, die Umsetzung sowie die tatsächlichen Testergebnisse im Prompt-Tagebuch.

Beginne noch nicht mit Paket 3 oder M0.
</pasted_content id="f97f">

```

### Ziel des Prompts

1. Entscheide zu W-02 (ToF: klein = nah, Messbereich konfigurierbar) und
   W-03 (Boden gemäss NBA: < 400 hell, ≥ 400 dunkel, Grün = dunkel)
   in Requirements und offenen Fragen festhalten. Dabei **festgelegte
   Anforderungen** von **physikalischen Parametern** trennen, die noch am
   Originalsimulator validiert werden müssen.
2. **Paket 2:** Entwurf des Protokoll-Zeilentrenners. Fälle: CR/LF/CRLF,
   fragmentiertes CRLF, mehrere Requests pro Paket, Request über mehrere
   Pakete, leere Zeilen, unvollständige Requests, Puffergrenze. Möglichst
   einfach, Logik vollständig getrennt vom Netzwerk.
3. Kein Paket 3, kein M0.

### Umsetzung durch die KI

**Sensorsemantik (W-02/W-03):**
- `requirements.md`:
  - SEN-06, SEN-07, SEN-08 als explizite Anforderungen (Typ E)
  - neuer Abschnitt §7 **„Physikalische Parameter (konfigurierbar, am
    Originalsimulator zu validieren)“** mit PAR-01…PAR-08: festgelegter
    Rahmen und offener Zahlenwert getrennt ausgewiesen
  - neues Präfix `PAR`, ANN-04 teilweise und ANN-05 ganz bestätigt
- `open_questions.md`: W-02 und W-03 geklärt; OQ-04 und OQ-05 teilweise
  geklärt (Verweis auf PAR).
- `robi_api.md` §4.1 und `architecture.md` §6 nachgeführt.

**Paket 2 (Entwurf, kein Produktivcode):**
- **Kernidee:** Weil leere Zeilen keine Requests sind (Entscheid Prompt 005),
  genügt es, an **jedem** CR und **jedem** LF zu trennen und leere Zeilen zu
  verwerfen. CRLF ergibt so genau eine Zeile, auch fragmentiert. Der im
  Review vorgeschlagene Zustand „CR anhängig“ ist **nicht nötig** (KISS).
- Reine Funktion `split_lines(rest, data, max_line_bytes) -> (lines, rest)`
  mit `LineTooLongError`:
  - trennt auf Byte-Ebene, danach UTF-8-Dekodierung mit Ersetzung
  - entfernt umgebenden Leerraum
  - begrenzt Zeile und Rest auf 1024 Bytes
  Die Session hält nur `rest` und schreibt **pro Zeile genau eine Antwort**.
- **Validierung als Wegwerf-Prototyp im Scratchpad** (nicht im Repo):
  - Doctests für alle geforderten Fälle
  - Eigenschaftstest: 2000 zufällige Ströme mit Paketaufteilung (ein Paket,
    zufällige Stücke, Byte für Byte)
  - Ende-zu-Ende-Prüfung mit Wegwerf-asyncio-Server, Raw-Socket und
    Original-`RobiAPI`
- Dokumentiert:
  - `architecture.md` §3.2.1: Aufteilung Logik/Netzwerk, Regeln,
    Referenzcode **wörtlich aus dem validierten Prototyp**, Falltabelle
  - neu ADR-16 (vorgeschlagen)
  - `test_strategy.md` §4.1: 8 explizite Fälle und Eigenschaftstest;
    §4.2: Fragmentierung, Regression „Antwortverschiebung“, zu lange Zeile
  - `problem_decomposition.md` 2.2.1/2.2.2
  - `robi_api.md` §3.1
  - neu COM-14 (Zeilenlänge)
  - neu OQ-28 (Verhalten bei zu langer Zeile: Vorschlag Verbindung schliessen)
  - `review_findings.md`: Paket 2 erledigt
  - `CLAUDE.md`: Regel zu nicht-leeren Requests

### Betroffene Dateien

- `docs/requirements.md`, `docs/open_questions.md`, `docs/robi_api.md`,
  `docs/architecture.md`, `docs/architecture_decisions.md`,
  `docs/problem_decomposition.md`, `docs/test_strategy.md`,
  `docs/review_findings.md`, `CLAUDE.md`
- `docs/prompt_diary.md` (Eintrag 006, Nachtrag in Eintrag 005)
- Kein Code im Repository geändert. Der Prototyp liegt nur im Scratchpad.

### Tests und Testergebnisse

Umgebung: Linux x86_64, Python 3.15.2 (System) und 3.12.16 (`.venv`).

- **Prototyp-Doctests,** erster Lauf: `14 passed and 2 failed` (siehe
  Fehlerabschnitt). Nach der Korrektur: `15 passed` (3.15.2) bzw.
  `15 passed and 0 failed` (3.12.16).
- **Eigenschaftstest:** `Eigenschaftstest OK: 2000 zufaellige Stroeme
  (Seed 42), je 1 Paket, zufaellige Stuecke und Byte fuer Byte`.
- **Ende-zu-Ende (Wegwerf-Server):**
  - Raw-Client mit CRLF auf zwei Paketen und Request Byte für Byte:
    `2 Requests -> 2 Antwortzeilen: b'\r\n11 22 33 44 55 66 77 88 99 10\r\n'`
  - Original-`RobiAPI` nach `drive` + `getDistSensorValues`:
    `[11, 22, 33, 44, 55, 66, 77, 88, 99, 10]`, also keine Verschiebung
- **Dokument = Prototyp:** Der Codeblock aus `architecture.md` §3.2.1,
  extrahiert und verglichen, ergibt `True`. Seine Doctests direkt ausgeführt:
  `15 passed`.
- Querverweise (W/OQ, ADR, Anforderungen inkl. PAR): keine undefinierten
  IDs, keine Duplikate. Kein ungeschlossener Codeblock in den Dokumenten.
- Hook: `Ran 16 tests … OK`, `--verify` → `OK`.

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- **Fehlgeschlagene Doctests im Prototyp:** Die erwartete Ausgabe
  `LineTooLongError: …` passte nicht. Python gibt bei selbst definierten
  Exceptions den Modulpfad aus (`line_splitter_spec.LineTooLongError`). Der
  Pfad hängt vom Modulnamen ab und wäre im späteren Paket
  (`robiemu.controller.tcp.protocol`) wieder anders.
  **Korrektur:** Die Exception im Doctest mit `try/except` abfangen und
  nur die Meldung ausgeben. Das ist modulunabhängig. Im Hook war das kein
  Problem, weil dort die eingebaute `ValueError` verwendet wird.
- Die Logik selbst war beim ersten Lauf korrekt: Der Eigenschaftstest war
  sofort grün.

### Korrekturen und Erkenntnisse

- Eine frühere **Anforderungsentscheidung** (leere Zeilen unbeantwortet)
  vereinfacht den **Entwurf** erheblich: Der Zustandsautomat aus dem eigenen
  Review-Vorschlag entfällt. Erst Anforderungen klären, dann entwerfen,
  zahlt sich aus.
- Ein Eigenschaftstest über viele Paketaufteilungen ist für Stream-Parser
  aussagekräftiger als einzelne Beispiele. Er wird deshalb in die
  Teststrategie übernommen.
- Wird Referenzcode in Dokumente kopiert, braucht es eine Gleichheitsprüfung
  gegen den getesteten Code. Sonst laufen Dokument und Implementierung
  auseinander.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 007 – Review-Pakete 3–6 abgeschlossen, M0 mit minimalem Webserver

<!-- prompt-meta: {"number": 7, "sha256": "ddabfed81847b98bd52ba323e7f59457e4058b8f1562af586bf9c0433b0e2d1b", "session": "76d48b68-e10e-4f64-afc2-e3a8fe85b2df", "recorded": "2026-12-05T13:46:44+01:00"} -->

**Datum und Uhrzeit:** 2026-12-05 13:46:44 +0100

### Originalprompt

```text


<pasted_content id="f97f">
Die Planungsphase ist ausreichend fortgeschritten. Ich möchte nun mit der Implementierung beginnen.

Schliesse die noch offenen Review-Pakete mit den bereits getroffenen Entscheidungen ab. Weitere Detailfragen, welche die Implementierung von M0 nicht beeinflussen, werden erst beim jeweiligen Meilenstein geklärt.

Beginne anschliessend mit M0 und erweitere diesen Meilenstein um einen minimalen, lauffähigen Webserver:

- Python-Projektstruktur gemäss MVC-Architektur erstellen.
- pyproject.toml und Abhängigkeiten konfigurieren.
- FastAPI-Webserver mit uvicorn implementieren.
- Statische HTML-, CSS- und JavaScript-Dateien ausliefern.
- Eine einfache RobiEmu-Startseite erstellen.
- Einen minimalen WebSocket-Endpunkt zur Überprüfung der Kommunikation implementieren.
- Start der Anwendung über `python -m robiemu` ermöglichen.
- pytest, Doctests und Architekturtests konfigurieren.
- Bestehende Prompt-Tagebuch-Tests integrieren.
- README um Installation und Start der Anwendung ergänzen.

Es soll noch keine Roboterphysik, Sensorberechnung oder vollständige Benutzeroberfläche implementiert werden.

Halte dich an die bestehende Architektur und die Vorgaben in CLAUDE.md. Aktualisiere den Implementierungsplan entsprechend der Erweiterung von M0.

Führe die Tests aus und dokumentiere deren tatsächliche Ergebnisse sowie den Prompt im Prompt-Tagebuch.

Nach Abschluss möchte ich die Webapp lokal starten, im Browser öffnen und überprüfen können.

Beginne noch nicht mit M1.
</pasted_content id="f97f">

```

### Ziel des Prompts

1. Offene Review-Pakete (3–6) mit den bereits getroffenen Entscheidungen
   abschliessen. Detailfragen, die M0 nicht beeinflussen, werden beim
   jeweiligen Meilenstein geklärt.
2. **M0 erweitert umsetzen:**
   - MVC-Projektstruktur, `pyproject.toml` mit Abhängigkeiten
   - FastAPI und uvicorn, statische Startseite (HTML/CSS/JS)
   - minimaler WebSocket-Endpunkt
   - Start über `python -m robiemu`
   - pytest mit Doctests und Architekturtests, Hook-Tests integriert
   - README mit Installation und Start
   - Implementierungsplan aktualisieren
3. Keine Physik, keine Sensoren, keine vollständige Oberfläche, kein M1.
   Die Webapp soll lokal startbar und im Browser prüfbar sein.

### Umsetzung durch die KI

**Review-Pakete (nur Dokumente):**
- **Paket 3 (F-02/F-03):** Regeln R1–R4 gegen Race Conditions an
  `await`-Punkten, Zustellung pro Browser mit Warteschlange der Grösse 1
  („latest wins“) und Sende-Timeout. Betrifft architecture.md §4,
  ADR-02/ADR-07, test_strategy §4.2/§4.3 und CLAUDE.md.
- **Paket 4 (F-01):** Signaturen in SI, Umrechnungstabelle an den
  Schnittstellen, Snapshot- und Szenenbeispiele in m/rad (architecture.md
  §3.1/§3.3/§3.4). In problem_decomposition.md heisst die Funktion jetzt
  `speed_to_velocity` statt `speed_to_mm_per_s`.
- **Paket 5 (F-06):** Unbelegte Leistungsaussagen durch Messwerte bzw. als
  Hypothese ersetzt. KOMP-05 und robi_api.md §7 enthalten die gemessene
  Basislinie. Messpflicht für NFR-02/03/10 in M8 und M10.
- **Paket 6 (F-04/F-07):** M7 in M7a (Befehlsschicht) und M7b
  (TCP-Protokoll) geteilt, M9 hängt nur von M7a ab. Die Doctest-Pflicht gilt
  für alle Definitionen inkl. privater; die Ausnahmen sind abschliessend
  aufgezählt.

**M0 (Code):**
- `pyproject.toml`:
  - src-Layout, Python ≥ 3.12
  - Laufzeit: `fastapi`, `uvicorn[standard]`; Dev: `pytest`, `httpx2`
  - pytest: Doctests in `tests`, `src` und `.claude/hooks`; E2E-Marker
    standardmässig ausgeschlossen
- Pakete: `robiemu.model` (leer, mit Regeln im Docstring),
  `controller.tcp` (Platzhalter für M7b/M8), `controller.web`,
  `view/static`.
- `config.py`: `Settings`, `port_number`, `parse_args` (rein, Doctests).
- `controller/web/messages.py`: `hello_message`, `error_message`, `_decode`,
  `handle_client_message` (rein, Doctests; `ping` → `pong` mit
  unveränderter `id`).
- `controller/web/app.py`: FastAPI-App, WebSocket `/ws`, statische View
  unter `/`.
- `app.py` (Composition Root), `__main__.py` (`python -m robiemu`, auch als
  Konsolenbefehl `robiemu`).
- View:
  - `index.html` mit Platzhalter für die Simulation und Panel „Verbindung
    zum Server“
  - `css/style.css` mit Farbvariablen Grün/Lila
  - `js/connection.js` (WebSocket mit automatischem Neuverbinden)
  - `js/main.js` (Status, Version, Ping-Umlaufzeit)
- Tests:
  - `tests/architecture/rules.py` (AST-Regeln mit Doctests) und
    `test_architecture.py`: Model-Importe, Doctest-Pflicht inkl. privater
    Funktionen, je mit eingebauter Gegenprobe, Gültigkeit der Ausnahmeliste
  - `tests/integration/test_web_app.py`: Startseite, CSS/JS, 404, WebSocket
    `hello`/`ping`, ungültige Nachricht ohne Verbindungsabbruch
  - `tests/integration/test_startup.py`: `python -m robiemu` als Prozess,
    Startseite per HTTP
- Installation: `pip install -e ".[dev]"` in `.venv`.
- Dokumentation: README (Architektur, Struktur, Installation, Start, Tests),
  CLAUDE.md (Testbefehle, Regeln), Implementierungsplan (M0 erweitert und
  abgeschlossen), ADR-12/test_strategy (`httpx2`), review_findings
  (alle Pakete abgeschlossen).

### Betroffene Dateien

- Neu: `pyproject.toml`
- Neu, Python: `src/robiemu/__init__.py`, `__main__.py`, `app.py`,
  `config.py`, `model/__init__.py`, `controller/__init__.py`,
  `controller/tcp/__init__.py`, `controller/web/__init__.py`,
  `controller/web/app.py`, `controller/web/messages.py`
- Neu, View: `src/robiemu/view/static/index.html`, `css/style.css`,
  `js/connection.js`, `js/main.js`
- Neu, Tests: `tests/architecture/rules.py`,
  `tests/architecture/test_architecture.py`,
  `tests/integration/test_web_app.py`, `tests/integration/test_startup.py`
- Geändert: `README.md`, `CLAUDE.md`, `docs/architecture.md`,
  `docs/architecture_decisions.md`, `docs/implementation_plan.md`,
  `docs/problem_decomposition.md`, `docs/requirements.md`,
  `docs/robi_api.md`, `docs/test_strategy.md`, `docs/review_findings.md`,
  `docs/prompt_diary.md`

### Tests und Testergebnisse

Umgebung: Linux x86_64, `.venv` Python 3.12.16, pytest 9.2.0, fastapi
0.165.1, starlette 1.10.0, uvicorn 0.55.0, httpx2 2.18.0.

- **Erster pytest-Lauf:** Sammelfehler (`SyntaxError` in
  `tests/architecture/rules.py`, siehe Fehlerabschnitt).
- **Nach Korrektur:** `70 passed, 2 warnings`. Gesammelt wurden:
  - 22 Doctests aus `.claude/hooks/prompt_diary.py`
  - 16 Hook-Tests
  - 12 Architekturtests und 4 Doctests in `rules.py`
  - 7 Web-Integrationstests und 1 Starttest
  - 4 Doctests in `config.py` und 4 in `messages.py`
- **Nach Umstellung auf `httpx2`:** `70 passed, 1 warning`. Die
  verbleibende Warnung kommt aus FastAPIs eigenem Code (`opentelemetry._logs`
  veraltet), nicht aus RobiEmu. Danach wurde `httpx` deinstalliert;
  `pip check` → `No broken requirements found`; erneut `70 passed`.
- **Gegenprobe Architekturtests:** Eine temporäre Datei
  `model/_gegenprobe.py` mit `import fastapi`, `from asyncio import sleep` und
  einer Funktion ohne Doctest ergab `2 failed, 16 passed`:
  - `assert ['fastapi', 'asyncio'] == []`
  - `assert ['_ohne_doctest'] == []`

  Nach dem Entfernen: `16 passed`.
- **JavaScript:** `node --check` für `connection.js` und `main.js` OK.
  `websocketUrl` liefert `ws://127.0.0.1:8000/ws` bzw. `wss://x.ch/ws`.
- **Live-Start** `python -m robiemu --http-port 8765`:
  - HTTP `/` 200 `text/html`, `/css/style.css` 200 `text/css`, beide JS-Dateien
    200 `text/javascript`, `/fehlt` 404
  - Echter WebSocket-Client: `hello` korrekt, 200 Pings mit Median 0.055 ms
    und Maximum 0.291 ms (nur Information, kein Abnahmekriterium), ungültige
    Nachricht → `error`
  - Server-Log sauber gestartet und beendet
- **Browser (headless Chromium):** Der Screenshot der Startseite zeigt
  WebSocket „verbunden“, „RobiEmu 0.1.0“, Ping 1.8 ms und 4 Pongs. Die
  Darstellung entspricht dem Entwurf.
- `prompt_diary.py --verify` → `OK`.
- Querverweise in allen Dokumenten: keine undefinierten IDs, keine offenen
  Codeblöcke.

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- **SyntaxError in eigenem Testcode:** Das Doctest-Beispiel in
  `definitions_without_doctest` enthielt `"""` innerhalb eines
  `"""`-Docstrings. Der Docstring endete dadurch vorzeitig, und pytest
  brach beim Sammeln ab. Korrektur: einfache Anführungszeichen im Beispiel.
- **Veraltete Abhängigkeit:** Die geplante Dev-Abhängigkeit `httpx`
  (ADR-12, Prompt 003) wird von der installierten Starlette-Version für den
  TestClient als veraltet gemeldet. Umgestellt auf `httpx2`, Dokumente
  nachgeführt.
- Keine Halluzinationen festgestellt. Alle Ergebnisse oben stammen aus
  ausgeführten Befehlen.

### Korrekturen und Erkenntnisse

- Die Gegenprobe gehört zu jeder Prüfregel. Deshalb haben die
  Architekturtests eingebaute Negativbeispiele, und die echte Gegenprobe mit
  einer eingeschleusten Datei wurde ausgeführt.
- Die Doctest-Pflicht ist jetzt ein automatischer Test und nicht nur eine
  Regel im Dokument. Neue Module ohne Doctests fallen sofort auf.
- Die Reihenfolge in FastAPI ist relevant: Die statische View unter `/` muss
  nach der WebSocket-Route eingehängt werden. Das ist im Code kommentiert.
- Abhängigkeitsversionen ändern sich. Warnungen beim ersten Lauf ernst
  nehmen statt sie zu unterdrücken.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 008 – M0-Release: Prüfung vor dem Commit, Commit und Push

<!-- prompt-meta: {"number": 8, "sha256": "666e95bcba3c33001012c91a18f6fba6aeb1089c8fb3255b196a1b2c2e2081b2", "session": "76d48b68-e10e-4f64-afc2-e3a8fe85b2df", "recorded": "2026-12-05T14:14:25+01:00"} -->

**Datum und Uhrzeit:** 2026-12-05 14:14:25 +0100

### Originalprompt

```text
M0 release



<pasted_content id="f97f">
Überprüfe vor dem Commit nochmals:

Alle 70 Tests bestehen.

Die Integritätsprüfung des Prompt-Tagebuchs ist erfolgreich.

Keine Referenzunterlagen, virtuellen Umgebungen oder temporären Testdateien sind im Git-Index enthalten.

Die Abhängigkeiten sind in pyproject.toml vollständig dokumentiert.

Die Entscheidung für httpx2 ist nachvollziehbar begründet.

M0 ist im Implementierungsplan als abgeschlossen markiert.
</pasted_content id="f97f">


Erstelle nach der Prüfung den Git-Commit und pushe to main oringin
```

### Ziel des Prompts

M0 freigeben. Vor dem Commit prüfen:
1. Alle 70 Tests bestehen.
2. Die Integritätsprüfung des Prompt-Tagebuchs ist erfolgreich.
3. Keine Referenzunterlagen, virtuellen Umgebungen oder temporären
   Testdateien sind im Git-Index.
4. Die Abhängigkeiten sind in `pyproject.toml` vollständig.
5. Die Entscheidung für `httpx2` ist begründet.
6. M0 ist im Plan als abgeschlossen markiert.

Danach committen und nach `origin/main` pushen.

### Umsetzung durch die KI

- **Punkt 1:** `pytest` in der Projekt-venv: 70 bestanden. Zusätzlich in
  einer frischen venv (siehe Punkt 4) ebenfalls 70 bestanden.
- **Punkt 2:** `prompt_diary.py --verify` → `OK`.
- **Punkt 3:**
  - `references/` hat 0 Dateien im Index und ist über `.gitignore:51:
    /references/` ignoriert. Die Regel hat der Benutzer selbst ergänzt; damit
    ist die offene Frage aus Prompt 001 faktisch beantwortet.
  - `.venv/`, `*.egg-info/`, `.pytest_cache/` und `build/` sind ignoriert.
  - `git add -A --dry-run` ergibt 33 Dateien, nur Quellcode, Tests,
    Dokumentation und Konfiguration. Kein verdächtiger Dateiname (Suche nach
    gegenprobe, scratch, tmp, log, png, pyc, cache, venv, egg, .env,
    settings.local). Die temporäre Gegenprobe-Datei aus Prompt 007 ist nicht
    vorhanden.
- **Punkt 4:** Auf zwei Wegen geprüft:
  - AST-Analyse aller Fremdimporte in `src/`, `tests/` und `.claude/hooks/`:
    nur `fastapi`, `uvicorn` und `pytest`, alle deklariert. `httpx2` wird
    indirekt vom TestClient genutzt.
  - **Frische, leere venv** (Python 3.12.16) mit nicht editierbarer
    Installation `pip install ".[dev]"`: `pip check` → keine Konflikte, alle
    4 statischen Dateien im installierten Paket, `pytest` → 70 bestanden.
- **Punkt 5:** Die Begründung steht in ADR-12 (Konsequenzen: „in M0 statt
  `httpx`, weil Starlette `httpx` für den TestClient als veraltet markiert“),
  im Kommentar in `pyproject.toml` und in Tagebucheintrag 007.
- **Punkt 6:** `implementation_plan.md`: `| **M0** ✅ | **Erweitert
  (Prompt 007):** …`.
- **Commit** mit allen 33 Dateien und **Push** nach `origin main` (Ergebnis
  siehe Nachtrag unten).

### Betroffene Dateien

- `docs/prompt_diary.md` (Eintrag 008)
- Commit: alle 33 Dateien aus `git add -A` (Liste siehe Prüfung Punkt 3)

### Tests und Testergebnisse

Umgebung: Linux x86_64, Python 3.12.16.

- Projekt-venv: `70 passed, 1 warning in 1.75s`
- Frische venv: `70 passed in 1.71s`, `No broken requirements found`
- `--verify`: `OK`
- **Nachtrag nach Commit und Push:** Commit `eb57c0c` („M0: Projektgerüst
  und minimaler Webserver“, 33 Dateien, +3041/−279). Vor dem Push: `git fetch`,
  `origin/main` = `7e9b9b3`, ahead/behind `0 1` (kein Konflikt). Push:
  `7e9b9b3..eb57c0c  main -> main`; danach `origin/main` = `HEAD` =
  `eb57c0c`. Dieser Nachtrag ist erst im nächsten Commit enthalten.
- Die eine Warnung in der Projekt-venv (`opentelemetry._logs` veraltet)
  stammt aus FastAPI. Die Projekt-venv hat fastapi **0.165.1**, die frische
  venv bereits **0.165.2**; dort tritt die Warnung nicht auf. Beide haben
  opentelemetry-api 1.46.1.

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- **Falsche Zwischenaussage der KI:** Nach dem Lauf in der frischen venv
  erklärte die KI die Warnung zunächst mit einem „Zusatzpaket, das nur in der
  alten `.venv` installiert ist“. Die Prüfung ergab das Gegenteil:
  `opentelemetry-api` ist eine Abhängigkeit von FastAPI und in beiden venvs
  gleich installiert. Der Unterschied liegt in der FastAPI-Patch-Version
  (0.165.1 vs. 0.165.2). Die Aussage wurde korrigiert, bevor sie in die
  Dokumentation einging.

### Korrekturen und Erkenntnisse

- Erst eine frische Installation beweist, dass die Abhängigkeiten vollständig
  sind. Die Entwicklungs-venv kann zufällig zusätzliche Pakete enthalten.
- Auch Erklärungen für Nebenbefunde müssen geprüft werden, bevor sie
  festgehalten werden.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 009 – Review-Findings F-11–F-15, M1 Geometrie

<!-- prompt-meta: {"number": 9, "sha256": "afeffdf3e4f050e13aa5474cab1510a50c660873d4d752bd8c76f61a5e6ad065", "session": "76d48b68-e10e-4f64-afc2-e3a8fe85b2df", "recorded": "2026-12-05T14:22:34+01:00"} -->

**Datum und Uhrzeit:** 2026-12-05 14:22:34 +0100

### Originalprompt

```text


<pasted_content id="f97f">
M0 wurde unabhängig überprüft und wird freigegeben.

Dokumentiere folgende zusätzliche Review-Findings in docs/review_findings.md:

- F-11: AST-Doctest-Prüfung berücksichtigt keine Definitionen innerhalb von if- oder try-Blöcken.
- F-12: Die Prüfung auf >>> garantiert keinen gültigen Doctest.
- F-13: pendingPings im JavaScript kann bei ausbleibenden Antworten unbegrenzt wachsen.
- F-14: Keine vollständige Reproduzierbarkeit der installierten Abhängigkeitsversionen.
- F-15: uvicorn-Worker-Anzahl nicht explizit auf 1 gesetzt.

Diese Findings sind nicht blockierend und sollen bei den entsprechenden Meilensteinen bearbeitet werden.

Beginne jetzt mit der Implementierung von M1 gemäss implementation_plan.md und problem_decomposition.md.

Implementiere das Modul model/geometry.py mit den vorgesehenen geometrischen Grundfunktionen:

- Vektorarithmetik
- Koordinatentransformationen
- Strahl-Strecken-Schnitt
- Strahl-Kreis-Schnitt
- Punkt-in-Polygon- und Punkt-in-Kreis-Prüfung
- Kreis-Form-Kollisionsprüfung

Verwende konsequent SI-Einheiten und das mathematische Koordinatensystem gemäss ADR-15.

Stelle vor der Implementierung die Teilprobleme, Funktionssignaturen und vorgesehenen Datenstrukturen kurz vor. Implementiere anschliessend die einzelnen Funktionen bottom-up.

Berücksichtige insbesondere numerische Grenzfälle, parallele Strahlen, Tangenten, Nullvektoren und Punkte auf geometrischen Begrenzungen.

Halte dich an CLAUDE.md:
- Kleine, verständliche Funktionen.
- Type Hints und Docstrings.
- Doctests für sämtliche Funktionen und Methoden der Business-Logik.
- Keine externen Abhängigkeiten im Model.
- Keine Änderungen am Webserver, sofern diese für M1 nicht notwendig sind.

Führe nach der Implementierung alle Tests aus und überprüfe die Abnahmekriterien von M1.

Dokumentiere den Prompt, die Umsetzung, tatsächliche Testergebnisse und allfällige Fehler im Prompt-Tagebuch.

Beginne noch nicht mit M2 und erstelle noch keinen Commit.
</pasted_content id="f97f">

```

### Ziel des Prompts

1. M0 ist freigegeben. Die Findings F-11 bis F-15 (nicht blockierend) in
   `review_findings.md` dokumentieren und Meilensteinen zuordnen.
2. **M1 umsetzen:** `model/geometry.py` mit Vektorarithmetik,
   Koordinatentransformationen, Strahl-Strecken- und Strahl-Kreis-Schnitt,
   Punkt-in-Polygon und Punkt-in-Kreis sowie Kreis-Form-Kollision. SI und
   mathematisches Koordinatensystem (ADR-15). Vorher Teilprobleme, Signaturen
   und Datenstrukturen vorstellen, dann bottom-up implementieren.
   Besonders zu beachten: numerische Grenzfälle, parallele Strahlen,
   Tangenten, Nullvektoren, Punkte auf Begrenzungen.
3. Tests ausführen, Abnahmekriterien von M1 prüfen. Kein M2, kein Commit,
   keine unnötigen Änderungen am Webserver.

### Umsetzung durch die KI

**Findings F-11 bis F-15:** Vor der Dokumentation am Code nachgeprüft (alle
zutreffend):
- **F-11, F-12:** Mit einem AST-Experiment nachgestellt.
- **F-13:** Codestelle in `main.js`.
- **F-14:** Keine Lock-Datei. Beleg aus Prompt 008: fastapi 0.165.1 und 0.165.2
  in verschiedenen venvs.
- **F-15:** Experiment `WEB_CONCURRENCY=2 python -m robiemu`: Der Server
  startet **nicht** (uvicorn-Warnung), obwohl zuvor „RobiEmu läuft auf …“
  ausgegeben wurde.

Zuordnung:
- **F-11, F-12 → M1**, sofort umgesetzt, weil M1 das erste Modul ist, das die
  Doctest-Prüfung absichern muss: Rekursion über alle Anweisungsblöcke,
  `doctest.DocTestParser` verlangt mindestens ein echtes Beispiel, je ein
  Gegenprobe-Test.
- **F-13 → M11, F-14 → M13, F-15 → M10.**

**M1-Entwurf (vor der Implementierung vorgestellt):**
- Datenstrukturen: `Vec2`, `Pose`, `Circle`, `Polygon` (unveränderliche
  Dataclasses mit `slots`), `Shape = Circle | Polygon`, Toleranz
  `EPS = 1e-9`.
- Festgelegte Semantik:
  - Nullvektor als Richtung → `ValueError`
  - Randpunkte gelten als enthalten
  - Strahl liefert den nächsten Randpunkt in Strahlrichtung; Tangente zählt
    als Treffer; aus dem Inneren der Austrittspunkt; auf dem Rand 0
  - paralleler Strahl → `None`, kollinearer Strahl → nächster Punkt der
    Strecke
  - Kollision verlangt echte Überlappung (Berührung ≠ Kollision)

**Implementierung bottom-up** (`src/robiemu/model/geometry.py`):
- `Vec2`-Operationen, `unit_vector`, `normalize_angle`
- `Pose.to_world`/`to_local`
- `Circle`/`Polygon` mit Validierung, `signed_area`, `rectangle`
- `point_segment_distance`
- `ray_segment_distance` (mit `_collinear_ray_distance`),
  `ray_circle_distance`, `ray_shape_distance`
- `point_in_circle`, `point_in_polygon` (Strahlverfahren mit
  Rand-Vorprüfung), `contains`
- `circle_intersects`

Importe nur `math` und `dataclasses`.

**Tests** `tests/unit/test_geometry.py`:
- Grenzfalltabellen: Strecke 11 Fälle, Kreis 9 Fälle, Nullvektor, ungültiger
  Radius, Randpunkte, Diamant mit Strahl durch eine Ecke, Berührung vs.
  Überlappung, Winkelgrenzen
- Eigenschaftstests mit festem Seed gegen unabhängige Kontrollrechnungen
  (je 2000 Fälle): Transformation hin und zurück, Rotation erhält die Länge
  und ist zusammensetzbar, Winkelnormierung, Strahl-Strecke gegen Abtastung,
  Strahl-Kreis-Treffer als erster Randpunkt, konvexes Polygon gegen
  Halbebenen, Austritt aus einem Rechteck, Kreis-Kollision gegen den Abstand

**Dokumentation:** problem_decomposition 1.1 (tatsächliche Signaturen),
implementation_plan (M1 ✅), review_findings (F-11 bis F-15 und Status).

### Betroffene Dateien

- Neu: `src/robiemu/model/geometry.py`, `tests/unit/test_geometry.py`
- Geändert: `tests/architecture/rules.py`,
  `tests/architecture/test_architecture.py`, `docs/review_findings.md`,
  `docs/problem_decomposition.md`, `docs/implementation_plan.md`,
  `docs/prompt_diary.md`
- **Nicht** geändert: Webserver, Controller, View.

### Tests und Testergebnisse

Umgebung: Linux x86_64, `.venv` Python 3.12.16, pytest 9.2.0.

- Architekturtests nach der F-11/F-12-Korrektur: `19 passed`.
- Geometrie-Doctests und Architektur: `54 passed`. Kontrolle mit
  `doctest.testmod`: `attempted 79 failed 0` (79 Beispiele in 33 Docstrings
  ausgeführt).
- Unit- und Eigenschaftstests, **erster Lauf**: `1 failed, 36 passed`
  (siehe Fehlerabschnitt). Nach der Korrektur: `38 passed`.
- **Mutationsprobe** (Fehler einbauen, Tests laufen lassen, Original
  wiederherstellen):

  | Mutation | Ergebnis |
  |----------|----------|
  | M1 Strecken-Parameterbereich | `1 failed` |
  | M2 Kreis-Austritt statt -Eintritt | `3 failed` |
  | M3 Polygon-Kreuzungsrichtung | `38 passed` (äquivalente Mutation, siehe Fehlerabschnitt) |
  | M3a Ecken doppelt gezählt | `1 failed` |
  | M3b Randprüfung entfernt | `1 failed` |
  | M4 Rotationsvorzeichen | `3 failed` |
  | M5 Berührung als Kollision | `1 failed` |

  Nach jeder Probe wurde das Original wiederhergestellt (`cmp` identisch).
- **Gesamtlauf:** `146 passed, 1 warning`:
  - 22 Hook-Doctests, 16 Hook-Tests
  - 33 Geometrie-Doctests, 38 Geometrie-Unit-Tests
  - 16 Architekturtests, 5 Doctests in `rules.py`
  - 8 Integrationstests, 8 Doctests in `config.py` und `messages.py`

  Die Warnung ist die bekannte FastAPI-Warnung aus Prompt 008.
- `prompt_diary.py --verify` → `OK`.
- **Abnahme M1** („Doctests für alle Funktionen grün, inklusive Grenzfällen
  parallel, Strahl im Kreis, Polygon-Rand“): erfüllt. Alle 33 Definitionen
  haben ausführbare Doctests (Architekturtest), die Grenzfälle sind als
  Doctests und Unit-Tests abgedeckt.

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- **Falsche Testerwartung der KI:** Für „Strahl startet auf dem Kreisrand
  und zeigt ins Innere“ erwartete der Unit-Test die Austrittsdistanz 2,0. Die
  Implementierung lieferte 0,0, und das ist korrekt gemäss der im Modul
  dokumentierten Semantik („auf dem Rand → 0“). Polygon und ToF-Logik
  verhalten sich gleich. Korrigiert wurde der **Test**; zusätzlich gibt es
  einen Fall „aus dem Inneren → Austritt“.
- **Äquivalente Mutation:** M3 (Kreuzungen links statt rechts zählen) wurde
  von keinem Test erkannt. Das ist keine Testlücke: Beim Strahlverfahren ist
  die Parität in beiden Richtungen gleich, das Verhalten ändert sich nicht.
  Ersetzt durch die echten Mutationen M3a und M3b, beide erkannt.

### Korrekturen und Erkenntnisse

- Bei einem Testfehlschlag erst prüfen, ob Test oder Code der Spezifikation
  widerspricht. Hier war der Test falsch, die dokumentierte Semantik
  entschied.
- Die Mutationsprobe zeigt, dass Tests Fehler wirklich finden. Nicht jede
  überlebende Mutation ist aber eine Lücke (äquivalente Mutationen).
- Für geometrischen Code sind Eigenschaftstests gegen unabhängige
  Kontrollrechnungen (Abtastung, Halbebenen, Abstände) aussagekräftiger als
  einzelne Beispiele.
- Eine explizit festgelegte Semantik der Grenzfälle (Modul-Docstring) war die
  Grundlage, um Test und Code zu beurteilen.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 010 – M1-Freigabe: Prüfung, Commit und Push

<!-- prompt-meta: {"number": 10, "sha256": "ec152bf018b0314b5b08b63459b54d0fa351cfaa7036aeeac42ede06e55ab76f", "session": "76d48b68-e10e-4f64-afc2-e3a8fe85b2df", "recorded": "2026-12-05T14:31:58+01:00"} -->

**Datum und Uhrzeit:** 2026-12-05 14:31:58 +0100

### Originalprompt

```text


<pasted_content id="f97f">
M1 wird auf Basis der vorliegenden Testergebnisse vorläufig freigegeben.

Die gewählte Semantik der geometrischen Grenzfälle wird akzeptiert.

Überprüfe vor dem Commit nochmals:

- Alle 146 Tests bestehen.
- Die Integritätsprüfung des Prompt-Tagebuchs ist erfolgreich.
- Alle temporären Änderungen aus den Mutationsproben wurden vollständig rückgängig gemacht.
- M1 ist im Implementierungsplan als abgeschlossen markiert.
- F-11 und F-12 sind als behoben dokumentiert.
- Keine Referenzunterlagen oder temporären Dateien werden committet.

Erstelle anschliessend folgenden Git-Commit:

feat: implement M1 geometry model and improve architecture tests

Pushe den Commit auf origin/main.

Beginne noch nicht mit M2. Der Quellcode von M1 wird zuerst unabhängig überprüft.
</pasted_content id="f97f">

```

### Ziel des Prompts

M1 vorläufig freigeben (Semantik der Grenzfälle akzeptiert). Vor dem Commit
prüfen:
1. 146 Tests bestehen.
2. Die Integritätsprüfung des Tagebuchs ist erfolgreich.
3. Die Mutationsproben sind vollständig rückgängig gemacht.
4. M1 ist im Plan abgeschlossen.
5. F-11 und F-12 sind als behoben dokumentiert.
6. Keine Referenzunterlagen oder temporären Dateien werden committet.

Danach Commit „feat: implement M1 geometry model and improve architecture
tests“ und Push auf `origin/main`. Kein M2; der M1-Code wird zuerst
unabhängig geprüft.

### Umsetzung durch die KI

- **Punkt 3, Mutationen:** Der Vergleich mit dem Backup aus der Probe allein
  reicht nicht, weil das Backup vor dem zweiten Durchgang neu aus der Datei
  kopiert wurde. Stattdessen wurde `geometry.py` direkt geprüft:
  - kein einziges der 7 Mutationsmuster (M1, M2, M3, M3a, M3b, M4, M5)
    vorhanden
  - alle 7 zugehörigen Originalzeilen vorhanden
  - keine Rückstände (`*_orig*`, `*.bak`, `_gegenprobe*`, `*.orig`, `*~`) im
    Projekt (ohne `.venv` und `references`)
  - zusätzlich bestehen alle Tests, was mit einer Mutation nicht der Fall wäre
- **Punkt 4:** `| **M1** ✅ | \`model.geometry\` (Prompt 009)` im Plan.
- **Punkt 5:** In `review_findings.md` stand „umgesetzt“. Präzisiert zu
  „**behoben** (umgesetzt und mit Gegenproben getestet, freigegeben in
  Prompt 010)“.
- **Punkt 6:** `git add -A --dry-run` ergibt 8 Dateien, vor dem Commit dazu
  noch dieser Tagebucheintrag:
  - `geometry.py`, `test_geometry.py`, `rules.py`, `test_architecture.py`
  - 4 Dokumente
  - kein verdächtiger Dateiname, `references/` ignoriert

  Enthalten ist auch der noch nicht committete Nachtrag zu Eintrag 008
  (Commit-Hash `eb57c0c`).
- Commit mit der vorgegebenen Nachricht, Push nach `origin/main` (siehe
  Nachtrag).

### Betroffene Dateien

- `docs/review_findings.md` (Status F-11/F-12 präzisiert)
- `docs/prompt_diary.md` (Eintrag 010)
- Commit: `src/robiemu/model/geometry.py`, `tests/unit/test_geometry.py`,
  `tests/architecture/rules.py`, `tests/architecture/test_architecture.py`,
  `docs/implementation_plan.md`, `docs/problem_decomposition.md`,
  `docs/review_findings.md`, `docs/prompt_diary.md`

### Tests und Testergebnisse

Umgebung: Linux x86_64, `.venv` Python 3.12.16, pytest 9.2.0.

- `pytest`: `146 passed, 1 warning` (bekannte FastAPI-Warnung, siehe
  Prompt 008)
- `--verify`: `OK`
- **Nachtrag nach Commit und Push:** Commit `7433baa` („feat: implement M1
  geometry model and improve architecture tests“, 8 Dateien, +1163/−21).
  Vor dem Push: `origin/main` = `eb57c0c`, ahead/behind `0 1`. Push:
  `eb57c0c..7433baa  main -> main`; danach `origin/main` = `HEAD` =
  `7433baa`. Dieser Nachtrag ist erst im nächsten Commit enthalten.
- Mutationsprüfung: `Mutationsmuster gefunden: keine`,
  `Originalzeilen vorhanden: 7/7`, Rückstände: keine

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

Keine aufgetreten.

### Korrekturen und Erkenntnisse

- Ein Backup-Vergleich beweist nur Gleichheit mit dem Backup, nicht mit dem
  Original. Die direkte Suche nach allen Mutationsmustern ist der stärkere
  Nachweis.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 011 – Review-Findings F-16–F-18, M2 Umgebung und Szenen

<!-- prompt-meta: {"number": 11, "sha256": "9e95e17aa700736c6ec31a4ddb8d555f11a10984df89bbc4b3fb9a1a086eef0c", "session": "76d48b68-e10e-4f64-afc2-e3a8fe85b2df", "recorded": "2026-12-05T14:37:12+01:00"} -->

**Datum und Uhrzeit:** 2026-12-05 14:37:12 +0100

### Originalprompt

```text


<pasted_content id="f97f">
M1 wurde unabhängig anhand des GitHub-Commits 7433baa überprüft und wird freigegeben.

Beim Review wurden folgende zusätzliche Findings identifiziert:

- F-16: ray_circle_distance() kann aufgrund der EPS-Toleranz einen geringfügig negativen Wert zurückgeben. Überprüfe die Berechnung und ergänze einen Regressionstest.
- F-17: Ungültige geometrische Daten wie unendliche Radien, NaN-Koordinaten und selbstüberschneidende Polygone werden nicht vollständig abgefangen. Berücksichtige dies bei der Validierung der Szenendaten.
- F-18: Der Eigenschaftstest test_ray_segment_hit_lies_on_segment_and_matches_sampling kann Schnittpunkte zwischen den Abtastpunkten übersehen. Prüfe eine analytische Kontrollrechnung als Alternative.

Überprüfe die Findings kritisch, dokumentiere sie in docs/review_findings.md und behebe sie im Rahmen von M2, sofern sie zutreffen.

Beginne anschliessend mit der Implementierung von M2 gemäss implementation_plan.md und problem_decomposition.md.

Implementiere:

**model/environment.py**
- Arena
- Obstacle
- FloorMarking
- Scene
- Ermittlung der Bodenfarbe an einer Position unter Berücksichtigung überlagerter Markierungen
- Abfrage der Hindernisgeometrien
- Verschieben, Drehen und Entfernen von Objekten anhand eindeutiger IDs

**model/scene_io.py**
- Konvertierung zwischen Scene und JSON-kompatiblen Dictionaries
- Validierung der Szenendaten
- Verlustfreier Roundtrip der Szenendaten

Verwende die bestehenden geometrischen Datenstrukturen aus M1. Vermeide doppelte Implementierungen geometrischer Berechnungen.

Weitere Vorgaben:
- SI-Einheiten und mathematisches Koordinatensystem gemäss ADR-15.
- Grüne Bodenmarkierungen und lilafarbene Hindernisse.
- Eindeutige Objekt-IDs.
- Bodenmarkierungen beeinflussen später die Bodensensoren, stellen aber keine mechanischen Hindernisse dar.
- Bei überlagerten Bodenmarkierungen bestimmt die oberste Markierung die Bodenfarbe.
- Keine Dateisystemzugriffe oder Netzwerkkommunikation im Model.
- Eine einfache Beispielszene für die Tests genügt. Die vollständige Szenenauswahl erfolgt in M12.

Stelle vor der Implementierung die Teilprobleme, Datenstrukturen und Funktionssignaturen kurz vor.

Halte dich an CLAUDE.md und implementiere bottom-up mit Doctests und ergänzenden Unit-Tests.

Führe sämtliche Tests aus, überprüfe die Abnahmekriterien von M2 und dokumentiere die tatsächlichen Ergebnisse im Prompt-Tagebuch.

Beginne noch nicht mit M3. Erstelle noch keinen Commit und verändere den Webserver nicht.
</pasted_content id="f97f">

```

### Ziel des Prompts

1. M1 ist freigegeben (Commit `7433baa`). Die Findings F-16 (negative
   Kreisdistanz), F-17 (ungültige Geometriedaten) und F-18 (lückenhafter
   Eigenschaftstest) kritisch prüfen, dokumentieren und in M2 beheben.
2. **M2 umsetzen:**
   - `model/environment.py`: Arena, Obstacle, FloorMarking, Scene,
     Bodenfarbe mit Überlagerung, Hindernisgeometrien, Objekte per ID
     verschieben, drehen, entfernen
   - `model/scene_io.py`: Dict-Konvertierung, Validierung, verlustfreier
     Roundtrip

   Vorgaben: SI, grün/lila, eindeutige IDs, Markierungen sind keine
   Hindernisse, die oberste Markierung zählt, kein Datei- oder
   Netzwerkzugriff, eine Beispielszene. Entwurf vorher vorstellen, bottom-up
   mit Doctests und Unit-Tests.
3. Kein M3, kein Commit, Webserver unverändert.

### Umsetzung durch die KI

**Findings vor der Übernahme geprüft (alle zutreffend):**
- **F-16:** Ursprung `1 + EPS/2` → Rückgabe `-5.0e-10`.
- **F-17:** Radius `inf`, NaN-Mittelpunkt, NaN- bzw. inf-Ecken, doppelte
  Ecke und Selbstüberschneidung mit Fläche ≠ 0 wurden alle **akzeptiert**.
  Die „Fliege“ wurde nur zufällig über Fläche 0 abgelehnt.
- **F-18:** Mutation „Treffer mit u > 0.5 verwerfen“. Der Test schlug **nur**
  wegen der Abdeckungsbedingung fehl (`assert 174 > 200`), nicht wegen der
  Abtastprüfung.

**Korrekturen in `geometry.py`:**
- F-16: `max(far, 0.0)`.
- F-17: Validierung in den Konstruktoren `Circle` und `Polygon`. Neu sind
  `Vec2.is_finite`, `segments_intersect` und `is_simple_polygon`.
- Neu für M2, damit keine Geometrie doppelt implementiert wird:
  `shape_center`, `translate_shape`, `rotate_shape`.

**F-18:** Die Abtastung ist durch eine analytische Kontrollrechnung ersetzt
(vorzeichenbehaftete Abstände zur Strahlgeraden). Sie prüft Treffer,
Nicht-Treffer und Distanz.

**Entwurf M2** (vor der Implementierung vorgestellt):
- `Arena` mit `walls` (konfigurierbar, weil OQ-09 offen ist).
- `Obstacle` (Standard lila) und `FloorMarking` (Standard grün).
  Listenreihenfolge = Stapel, die letzte Markierung liegt oben.
- `Scene` validiert IDs (eindeutig, `robot` reserviert), Farben `#rrggbb` und
  die Startpose.
- Bearbeitungen liefern eine neue Szene. `rotate_object` dreht relativ um den
  Formmittelpunkt (architecture.md angepasst; vorher stand dort eine absolute
  `heading`).

**Implementierung:**
- `environment.py`: `is_hex_color`, `_require_color`, `Arena.wall_shapes`,
  `floor_color_at`, `obstacle_shapes`, `find_object`, `_updated`,
  `_replace_object`, `move_object`, `rotate_object`, `remove_object`,
  `example_scene`.
- `scene_io.py`:
  - `scene_to_dict` mit `_shape_to_dict` und `_objects_to_list`
  - `scene_from_dict` mit `_fields`, `_number`, `_typed`, `_point`,
    `_shape_from_dict`, `_objects_from_list`
  - `SceneFormatError` mit Pfadangabe
  - strenge Validierung (unbekannte Felder, endliche Zahlen, kein `bool`)
  - `rect` nur als Eingabe, wird zu `polygon` normalisiert
- Handgeschriebenes JSON-Fixture `tests/fixtures/scenes/example.json`, das
  `example_scene()` entsprechen muss.
- Unit-Tests: `test_environment.py` (21), `test_scene_io.py` (21) und
  13 neue Tests in `test_geometry.py` (F-16/F-17, analytische Kontrolle).
- Dokumente:
  - `architecture.md`: Szenenformat und `rotate_object`
  - `problem_decomposition.md` 1.1/1.2
  - `implementation_plan.md`: M2 ✅
  - `open_questions.md`: OQ-09 (Wände konfigurierbar)
  - `review_findings.md`: F-16 bis F-18 behoben

### Betroffene Dateien

- Neu: `src/robiemu/model/environment.py`, `src/robiemu/model/scene_io.py`,
  `tests/unit/test_environment.py`, `tests/unit/test_scene_io.py`,
  `tests/fixtures/scenes/example.json`
- Geändert: `src/robiemu/model/geometry.py`, `tests/unit/test_geometry.py`,
  `docs/architecture.md`, `docs/problem_decomposition.md`,
  `docs/implementation_plan.md`, `docs/open_questions.md`,
  `docs/review_findings.md`, `docs/prompt_diary.md`
- **Nicht** geändert: Webserver, Controller, View, Konfiguration.

### Tests und Testergebnisse

Umgebung: Linux x86_64, `.venv` Python 3.12.16, pytest 9.2.0.

- Geometrie nach F-16/F-17: `98 passed` (Model und Architektur).
- F-18 (neuer Test): `38 passed`. Mutationen `u > 0.8`, `u > 1.2` und
  `t < 0.1` werden jeweils mit `1 failed` erkannt.
- F-16/F-17-Regressionstests gegen den **alten** `geometry.py` aus
  `7433baa`: `11 failed, 2 passed`. Bestanden haben die Gegenprobe mit
  gültigen konkaven Polygonen und der Fliegen-Fall, der schon vorher über
  Fläche 0 abgelehnt wurde. Mit dem neuen Code: grün.
- Architekturtest meldete zweimal fehlende Doctests (siehe Fehlerabschnitt),
  danach grün.
- Doctests direkt mit `python -m doctest` für `geometry`, `environment` und
  `scene_io`: alle OK.
- Unit-Tests erster Lauf: `1 failed, 41 passed` (siehe Fehlerabschnitt).
  Danach `93 passed`.
- **Mutationsprobe M2:**

  | Mutation | Ergebnis |
  |----------|----------|
  | E1 unterste statt oberste Markierung | `2 failed` |
  | E2 Markierungen als Hindernisse | `2 failed` |
  | E3 doppelte IDs erlaubt | `4 failed` |
  | E4 Entfernen löscht falsche Objekte | `4 failed` |
  | S1 unbekannte Felder erlaubt | `2 failed` |
  | S2 `bool` als Zahl akzeptiert | `2 failed` |

  Die Originale sind wiederhergestellt (`cmp` identisch).
- **Gesamtlauf:** `240 passed, 1 warning` (bekannte FastAPI-Warnung).
  Davon Doctests: 39 geometry, 18 environment, 11 scene_io.
- `prompt_diary.py --verify` → `OK`.
- Model importiert nur `math`, `re`, `dataclasses`, `typing` und eigene
  Model-Module. Webserver, Controller und View unverändert.
- **Abnahme M2:**
  - JSON laden und speichern ergibt identische Daten: Fixture, Roundtrip und
    100 zufällige Szenen über `json.dumps`/`loads`
  - `floor_color_at` bei Überlagerung korrekt: Test mit vertauschter
    Reihenfolge
  - Objekte verschieben und entfernen

  Alle **erfüllt**.

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- **Halluzination der KI:** Als Begründung für explizite Streifenkoordinaten
  behauptete die KI, `1.0 + 0.2 * i` ergebe `1.2000000000000002`, und schrieb
  das als Kommentar in den Code. Die Prüfung `[1.0 + 0.2 * i == x …]` ergab
  `[True, True, True]`; die Aussage war falsch (verwechselt mit Fällen wie
  `0.1 + 0.2`). Der Kommentar wurde korrigiert, die expliziten Werte
  bleiben aus Gründen der Lesbarkeit.
- **Verstoss gegen die eigene Regel:** Die Doctests in `scene_io.py`
  verwendeten zunächst Tracebacks mit `robiemu.model.scene_io.SceneFormatError`,
  obwohl `CLAUDE.md` dafür `try/except` vorschreibt. Mit
  `python -m doctest` scheiterten sie tatsächlich (Modulname `scene_io`).
  9 Doctests wurden automatisch umgestellt und stichprobenartig kontrolliert.
- **Architekturtest schlug an (gewollt):** verschachtelte Hilfsfunktionen
  ohne Doctest (`_replace_object.updated`, `scene_to_dict.objects`) und die
  Klasse `SceneFormatError` ohne Doctest. Die Hilfsfunktionen wurden als
  eigenständige Funktionen mit Doctests herausgezogen (`_updated`,
  `_objects_to_list`).
- **Unit-Test mit exakter Gleichheit:** Nach `move_object` lag der Mittelpunkt
  bei `0.19999999999999996` statt `0.2` (Verschiebung um eine Differenz).
  Das ist korrektes Gleitkommaverhalten; der Test vergleicht jetzt mit
  Toleranz.
- **Fehlgeschlagenes Hilfsskript:** Das Python-Skript für die
  Dokumentänderungen brach mit `SyntaxError` ab (String mit `'''` geöffnet,
  mit `"""` geschlossen). Weil Python vor der Ausführung parst, wurde nichts
  geschrieben (per `git diff` bestätigt). Korrigiert erneut ausgeführt.

### Korrekturen und Erkenntnisse

- Validierung gehört in die Konstruktoren der Geometrie. Damit sind alle
  Nutzer geschützt (Szenen, später Simulation), nicht nur `scene_io`.
- Ein Eigenschaftstest muss beide Zweige wirklich prüfen. Die Mutationsprobe
  zeigt, ob er das tut: F-18 wurde damit belegt und die Korrektur
  nachgewiesen.
- Die Doctest-Regel wirkt auch gestalterisch: Verschachtelte Hilfsfunktionen
  sind nicht doctestbar und werden deshalb zu kleinen, eigenständigen
  Funktionen (KISS/SRP).
- Auch scheinbar triviale Behauptungen über Gleitkommazahlen vor dem
  Festhalten nachrechnen.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 012 – Webserver starten

<!-- prompt-meta: {"number": 12, "sha256": "ab0c204abf9dbe7fdb07ea4abc345144774f9d7d705991990858ad4d6c46e9c6", "session": "76d48b68-e10e-4f64-afc2-e3a8fe85b2df", "recorded": "2026-12-05T14:48:23+01:00"} -->

**Datum und Uhrzeit:** 2026-12-05 14:48:23 +0100

### Originalprompt

```text
starte den webserver
```

### Ziel des Prompts

Die Webapp lokal starten, damit der Benutzer sie im Browser prüfen kann.

### Umsetzung durch die KI

- `.venv/bin/python -m robiemu` als Hintergrundprozess gestartet
  (Standardport 8000).
- Bereitschaft per HTTP geprüft, bevor die Rückmeldung an den Benutzer ging.
- Hinweis: Der Stand entspricht M2. Die Weboberfläche ist seit M0
  unverändert (Startseite mit WebSocket-Verbindungstest). Die Simulation ist
  im Browser erst ab M9 sichtbar.

### Betroffene Dateien

- `docs/prompt_diary.md` (Eintrag 012). Kein Code geändert.

### Tests und Testergebnisse

- `GET http://127.0.0.1:8000/` → `200`.
- Server-Log: `RobiEmu läuft auf http://127.0.0.1:8000/`, uvicorn
  `Application startup complete`.

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

Keine aufgetreten.

### Korrekturen und Erkenntnisse

Keine.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 013 – M2-Freigabe, Entscheide für M3/M4, Commit und Push

<!-- prompt-meta: {"number": 13, "sha256": "f19605487ca6b38748aca5386c00ee9d3165ff26ade14d71216c2a70685103ab", "session": "76d48b68-e10e-4f64-afc2-e3a8fe85b2df", "recorded": "2026-12-05T14:50:35+01:00"} -->

**Datum und Uhrzeit:** 2026-12-05 14:50:35 +0100

### Originalprompt

```text


<pasted_content id="f97f">
M2 wird auf Basis der vorliegenden Ergebnisse vorläufig freigegeben.

Überprüfe vor dem Commit:

- Sämtliche Tests bestehen.
- Die Integritätsprüfung des Prompt-Tagebuchs ist erfolgreich.
- Alle Mutationen wurden vollständig rückgängig gemacht.
- M2 ist im Implementierungsplan als abgeschlossen markiert.
- Der Status von F-16, F-17 und F-18 ist dokumentiert.
- Keine Referenzunterlagen oder temporären Dateien werden committet.

Folgende Entscheidungen für M3 werden bereits festgehalten:

**W-06 – Drehrichtung**
- turn(+) dreht den Robi vorläufig im Uhrzeigersinn.
- Die Drehrichtung der RobiAPI ist unabhängig vom mathematischen Koordinatensystem.
- Das Vorzeichen bleibt im RobotProfile konfigurierbar.
- Die tatsächliche Drehrichtung muss noch validiert werden.

**OQ-06 – Physikalische Parameter**
- Sämtliche Roboterabmessungen, Radabstand, Raddurchmesser, maximale Radgeschwindigkeit und Sensorpositionen sind konfigurierbar.
- Vorläufige Parameter müssen als Annahmen gekennzeichnet und begründet werden.
- Verwende die Zeitangaben der bestehenden Steuerprogramme zur vorläufigen Kalibrierung.
- RobiV0_Abgabe.ipynb verwendet beim Einparken turn(50) während 2250 ms. Unter der Annahme einer 90°-Drehung ergibt das bei linearer Skalierung eine maximale Winkelgeschwindigkeit von ungefähr 1.396 rad/s.

**OQ-07 – Bewegungsverhalten**
- Motor-Sollwerte werden unmittelbar übernommen.
- Keine Beschleunigungsrampe und keine elektrische Motorphysik.
- Geschwindigkeitsbefehle werden auf [-100, 100] begrenzt.

**OQ-09 – Kollision**
- Bewegung bei einer Kollision blockieren.
- Motor-Sollwerte beibehalten.
- Rückwärtsfahren und Wegdrehen weiterhin ermöglichen.
- Umsetzung erst in M4.

**OQ-10 – Encoder**
- Encoder simulieren und später in der View anzeigen.
- Auflösung gemäss V4.1-Referenz.
- Vorzeichen entsprechend der tatsächlichen Radbewegung.

Aktualisiere die betroffenen Requirements, ADRs und offenen Fragen. Unterscheide zwischen bestätigten Designentscheidungen und noch zu validierenden physikalischen Annahmen.

Erstelle anschliessend folgenden Git-Commit:

feat: implement M2 environment model and scene serialization

Pushe auf origin/main.

Beginne noch nicht mit M3. Zuerst erfolgt die unabhängige Codeprüfung von M2.
</pasted_content id="f97f">

```

### Ziel des Prompts

1. M2 vorläufig freigeben. Vor dem Commit prüfen: alle Tests,
   Tagebuch-Integrität, Mutationen rückgängig, M2 im Plan, Status von F-16 bis
   F-18 dokumentiert, keine Referenz- oder temporären Dateien.
2. Entscheide für M3 festhalten:
   - W-06: `turn(+)` vorläufig im Uhrzeigersinn, Vorzeichen konfigurierbar,
     Validierung offen
   - OQ-06: alles konfigurierbar, Annahmen kennzeichnen, Kalibrierung aus
     NBA `einparken` (ω_max ≈ 1.396 rad/s)
   - OQ-07: Sollwerte sofort, keine Rampe, Begrenzung
   - OQ-09: blockieren, Sollwerte bleiben, Herausbewegen möglich (M4)
   - OQ-10: Encoder mit 528 Schritten, Vorzeichen = Radbewegung

   Requirements, ADRs und offene Fragen aktualisieren. Bestätigte
   Entscheidungen von zu validierenden Annahmen trennen.
3. Commit „feat: implement M2 environment model and scene serialization“,
   Push auf `origin/main`. Kein M3.

### Umsetzung durch die KI

**Prüfung vor dem Commit:**
- **Mutationen:** direkte Suche nach **allen** Mutationsmustern aus M1, der
  F-18-Gegenprobe und M2:
  - `geometry`: keine Muster, Originalzeilen 7/7
  - `environment`: keine Muster, 4/4
  - `scene_io`: keine Muster, 2/2
  - keine Backup-Rückstände
- **Tests:** 240 bestanden.
- **Integrität:** `--verify` → `OK`.
- **M2 im Plan:** ✅
- **F-16 bis F-18:** 3 Zeilen mit Status **behoben**.
- **Index:** `git add -A --dry-run` ergibt 13 Dateien, keine verdächtigen.

**Kalibrierung nachgerechnet:**
- `turn(50)` 2250 ms ≈ 90° ergibt ω(50) = 0.6981 rad/s, also
  **ω_max = 1.3963 rad/s** (80 °/s). Der Wert aus dem Prompt ist bestätigt.
- Plausibilitätsprüfung mit weiteren Zeitangaben: RP `einparken` (`turn(100)`
  1200 ms) ergibt 1.309 rad/s (−6.2 %). NBA `achtFahren` (L100/R30, 15.1 s je
  Vollkreis) ergibt 1.189 rad/s (−14.9 %).
- Die Lineargeschwindigkeit folgt aus v_max = ω_max·b/2 und ist ohne Radabstand
  b nicht bestimmbar. b bleibt eine Annahme für M3.

**Dokumentiert:**
- `requirements.md`:
  - MOT-06 (Begrenzung), MOT-08 (sofort, keine Rampe), MOT-11
    (Kalibrierung), MOT-12 (alles konfigurierbar)
  - neu MOT-13 (Drehsinn)
  - ENC-01/02 (jetzt explizit)
  - ENV-07 (Kollisionsverhalten)
  - PAR-06/07 als gekennzeichnete Annahmen mit Plausibilitätswerten, PAR-08
    entfällt, neu PAR-09 (tatsächlicher Drehsinn)
  - ANN-06 vorläufig bestätigt
  - neu §7.1: Tabelle „bestätigte Designentscheidung“ vs. „zu validierende
    Annahme“
- `open_questions.md`: W-06, OQ-06 teilweise geklärt; OQ-07, OQ-09, OQ-10
  geklärt.
- `architecture_decisions.md`: ADR-09 (Drehsinn-Vorzeichen und Annahmen im
  Profil), ADR-11 (Verhalten festgelegt, Footprint weiterhin Vorschlag).
- `architecture.md` §6: Konfigurationstabelle nachgeführt.

**Commit und Push:** siehe Nachtrag.

### Betroffene Dateien

- Dieser Prompt: `docs/requirements.md`, `docs/open_questions.md`,
  `docs/architecture_decisions.md`, `docs/architecture.md`,
  `docs/prompt_diary.md`
- Commit zusätzlich der M2-Stand aus Prompt 011/012 (Code, Tests, Fixture,
  Dokumente)

### Tests und Testergebnisse

Umgebung: Linux x86_64, `.venv` Python 3.12.16, pytest 9.2.0.

- `pytest`: `240 passed, 1 warning` (vor und nach den Dokumentänderungen)
- **Nachtrag nach Commit und Push:** Commit `fb384d9` („feat: implement M2
  environment model and scene serialization“, 15 Dateien, +1688/−53). Vor dem
  Push: `origin/main` = `7433baa`, ahead/behind `0 1`. Push:
  `7433baa..fb384d9  main -> main`; danach `origin/main` = `HEAD` =
  `fb384d9`. Dieser Nachtrag ist erst im nächsten Commit enthalten.
- `--verify`: `OK`
- Querverweise nach dem Abschluss: keine undefinierten Anforderungs-,
  PAR-, W- oder OQ-IDs, keine doppelten IDs, keine offenen Codeblöcke;
  MOT-13, PAR-09 und §7.1 je genau einmal vorhanden

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- **Fehlgeschlagenes Hilfsskript mit Teiländerung:** Beim Einfügen von §7.1
  übergab das Skript `edit()` eine Liste statt eines Paars
  (`ValueError: too many values to unpack`). Die Änderungen **davor** waren
  schon geschrieben, `requirements.md` war also teilweise geändert, die
  übrigen Dokumente noch nicht.
- Zusätzlich lief die nachgelagerte Prüfung im **falschen Verzeichnis**
  (`cd docs` wurde wegen `&&` übersprungen) und war damit wertlos (Meldungen
  „No such file“).
- **Vorgehen:** Nicht blind wiederholen, denn das hätte MOT-13 und PAR-09
  doppelt eingefügt. Zuerst den Teilzustand per `git diff` und Zählung
  bestimmt: Kopfzeile und Zeilen ersetzt, MOT-13 und PAR-09 je einmal, §7.1
  fehlte. Danach nur die fehlenden Schritte aus dem Originalskript
  ausgeschnitten, den Fehler korrigiert und ausgeführt. Die Prüfung lief dann
  im richtigen Verzeichnis.

### Korrekturen und Erkenntnisse

- Dokumentänderungen per Skript sind nicht atomar. Nach einem Abbruch muss
  der Teilzustand bestimmt werden, bevor man fortfährt. Besser: Skripte
  idempotent schreiben oder erst alle Ersetzungen im Speicher vorbereiten
  und am Ende schreiben.
- Prüfskripte mit `&&`-Ketten können bei einem frühen Fehler im falschen
  Verzeichnis weiterlaufen. Absolute Pfade verwenden.
- Die Plausibilitätsprüfung der Kalibrierung mit unabhängigen Zeitangaben
  (−6 %, −15 %) zeigt die Unsicherheit und begründet, warum PAR-07 als
  Annahme gekennzeichnet bleibt.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 014 – Review-Findings F-19/F-20, M3 Robot, Profil und Kinematik

<!-- prompt-meta: {"number": 14, "sha256": "a3d217ef678ffe4c8186a6be4db2b0acd5cc1ab0ab1629e079266037099b4f8a", "session": "76d48b68-e10e-4f64-afc2-e3a8fe85b2df", "recorded": "2026-12-05T14:56:39+01:00"} -->

**Datum und Uhrzeit:** 2026-12-05 14:56:39 +0100

### Originalprompt

```text


<pasted_content id="f97f">
M2 wurde unabhängig anhand des GitHub-Commits fb384d9 überprüft und wird freigegeben.

Dokumentiere zwei zusätzliche Review-Findings:

- F-19: Extrem grosse Ganzzahlen können in scene_io.py bei math.isfinite() einen unbehandelten OverflowError verursachen. Behebe dies mit einem Regressionstest.
- F-20: obstacle_shapes() erzeugt bei jedem Aufruf die Randwände erneut. Untersuche dies erst bei den Performance-Messungen in M10. Keine vorzeitige Optimierung.

Beginne jetzt mit M3 gemäss implementation_plan.md und problem_decomposition.md.

Implementiere folgende Module:

**model/robot.py**
- RobotProfile
- RobotState
- Datenstruktur für die Sensor-Montagepunkte
- Geschwindigkeitsbegrenzung
- drive, turn, set_left_speed, set_right_speed und stop
- Pattern-LED-Zustand

**model/profiles.py**
- Standardprofil ROBI_V4_1 mit zehn Sensoren
- Konfigurierbare Abmessungen, Radabstand, Raddurchmesser, maximale Radgeschwindigkeit und Sensorpositionen
- Konfigurierbarer Drehsinn der RobiAPI
- Encoder-Auflösung gemäss Referenz: 528 Schritte pro Umdrehung
- Vorläufige Parameter nachvollziehbar begründen und als noch zu validierende Annahmen dokumentieren

**model/kinematics.py**
- Umrechnung der Motor-Sollwerte in Radgeschwindigkeiten
- Analytische Integration des Differentialantriebs bei konstanten Radgeschwindigkeiten innerhalb eines Simulationsschritts
- Numerisch stabile Behandlung von Geradeausfahrt und sehr kleinen Winkelgeschwindigkeiten
- Positions- und Orientierungsberechnung
- Encoder-Berechnung

Weitere Vorgaben:

- Verwende SI-Einheiten und das mathematische Koordinatensystem gemäss ADR-15.
- Der Ursprung des lokalen Roboterkoordinatensystems liegt in der Mitte der Antriebsachse. Die Roboterkontur und die Sensorpositionen beziehen sich darauf.
- Positive Radgeschwindigkeiten entsprechen der Vorwärtsfahrt.
- turn(+) dreht gemäss vorläufig festgelegtem V4.1-Profil im Uhrzeigersinn.
- Motor-Sollwerte werden unmittelbar übernommen und auf [-100, 100] begrenzt.
- Die maximale Radgeschwindigkeit wird anhand des angenommenen Radabstands und der vorläufig kalibrierten maximalen Winkelgeschwindigkeit von 1.396 rad/s bestimmt.
- Encoder-Nachkommastellen dürfen bei einzelnen Simulationsschritten nicht verloren gehen.
- Unzulässige, nicht endliche Parameter und negative Zeitschritte werden abgefangen.
- Keine Kollisionserkennung in M3. Diese folgt in M4.
- Keine Sensorberechnung in M3. Diese folgt in M5.

Teste insbesondere:

- Stillstand
- Geradeausfahrt vorwärts und rückwärts
- Drehung an Ort in beide Richtungen
- Kurvenfahrt
- Bewegung mit nur einem angetriebenen Rad
- Sehr kleine Winkelgeschwindigkeiten
- Geschwindigkeitsbegrenzung
- Encoder nach einer vollständigen Radumdrehung
- Encoder bei vielen kleinen Simulationsschritten
- Vergleich eines grossen Zeitschritts mit vielen kleinen Zeitschritten bei konstanten Radgeschwindigkeiten

Stelle zuerst die Teilprobleme, Datenstrukturen und Funktionssignaturen kurz vor und implementiere anschliessend bottom-up gemäss CLAUDE.md.

Führe sämtliche Tests aus und dokumentiere die tatsächlichen Ergebnisse, Fehler und Erkenntnisse im Prompt-Tagebuch.

Beginne noch nicht mit M4. Erstelle noch keinen Commit und verändere den Webserver nicht.
</pasted_content id="f97f">

```

### Ziel des Prompts

1. M2 ist freigegeben (Commit `fb384d9`). F-19 (`OverflowError` bei riesigen
   Ganzzahlen) mit Regressionstest beheben. F-20 (Randwände bei jedem Aufruf
   neu erzeugt) erst in M10 untersuchen, keine vorzeitige Optimierung.
2. **M3 umsetzen:**
   - `model/robot.py`: Profil, Zustand, Sensor-Montagepunkte, Begrenzung,
     Befehle, LEDs
   - `model/profiles.py`: `ROBI_V4_1` mit konfigurierbaren und begründeten
     Annahmen
   - `model/kinematics.py`: Sollwert → Radgeschwindigkeit, analytische
     Integration, stabil bei ω → 0, Encoder

   Vorgaben: Ursprung in der Achsmitte, `turn(+)` im Uhrzeigersinn, Sollwerte
   sofort und begrenzt, v_max aus Radabstand und ω_max = 1.396 rad/s, keine
   Encoder-Verluste, ungültige Parameter und negative `dt` abfangen. Keine
   Kollision und keine Sensoren.
3. Die geforderten Testfälle abdecken. Kein M4, kein Commit, Webserver
   unverändert.

### Umsetzung durch die KI

**F-19:** Experiment bestätigt: `arena.width = 10**400` führt zu
`OverflowError: int too large to convert to float`. `_number` wandelt jetzt
zuerst mit `float()` um und meldet einen Überlauf als `SceneFormatError`
(„Zahl ausserhalb des darstellbaren Bereichs“). Dazu ein Doctest und ein
Regressionstest über JSON für 3 Pfade. Bei der Gelegenheit wurde die
doppelte `float()`-Umwandlung am Ende von `_number` entfernt.

**F-20:** dokumentiert und M10 zugeordnet, kein Code geändert.

**M3-Entwurf** (vor der Implementierung vorgestellt):
- `SensorKind`, `SensorMount`, `RobotProfile` (validiert, Eigenschaft
  `max_angular_speed`), `RobotState` (Pose der Achsmitte, Sollwerte,
  **kontinuierliche Radwinkel**, LEDs).
- Reine Befehlsfunktionen.
- Kinematik mit exakter Kreisbogen-Sehne `v·dt·sinc(ω·dt/2)` in Richtung
  `θ + ω·dt/2`. `sinc` nutzt für |x| < 1e-4 eine Reihe, daher gibt es keine
  Fallunterscheidung und keine Division durch ω.
- Encoder werden erst bei der Abfrage in Schritte umgerechnet (zur Null hin
  gerundet, Toleranz 1e-6 Schritte).

**Profil `ROBI_V4_1`:** Herkunftstabelle im Modul-Docstring (Referenz,
vorläufige Festlegung, Annahme, abgeleitet).

| Grösse | Wert | Herkunft |
|--------|------|----------|
| Radabstand | 0.14 m | Annahme PAR-06 |
| Raddurchmesser | 0.065 m | Annahme PAR-06 |
| Gehäuse | 0.16 × 0.12 m, Achse 0.04 m vor dem Heck | Annahme PAR-06 |
| Sensorpositionen | proportional zu DOC4 S. 5 | Annahme PAR-06 |
| ω_max | 1.3963 rad/s | aus NBA `einparken`, Annahme PAR-07 |
| v_max | ω_max·b/2 = 0.0977 m/s | abgeleitet |
| Encoder | 528 Schritte/Umdrehung | Referenz DOC4 |
| `turn(+)` | Uhrzeigersinn | vorläufige Festlegung, MOT-13 |

**Dokumente:** `review_findings.md` (F-19 behoben, F-20 → M10),
`problem_decomposition.md` 1.3/1.4, `implementation_plan.md` (M3 ✅),
`requirements.md` PAR-06/PAR-07 mit den gewählten Werten. Die
Dokumentänderungen wurden diesmal erst im Speicher vorbereitet und am Ende
gemeinsam geschrieben (Lehre aus Prompt 013).

### Betroffene Dateien

- Neu: `src/robiemu/model/robot.py`, `src/robiemu/model/profiles.py`,
  `src/robiemu/model/kinematics.py`, `tests/unit/test_kinematics.py`
- Geändert: `src/robiemu/model/scene_io.py`, `tests/unit/test_scene_io.py`,
  `docs/review_findings.md`, `docs/problem_decomposition.md`,
  `docs/implementation_plan.md`, `docs/requirements.md`,
  `docs/prompt_diary.md`
- **Nicht** geändert: Webserver, Controller, View, Konfiguration.

### Tests und Testergebnisse

Umgebung: Linux x86_64, `.venv` Python 3.12.16, pytest 9.2.0.

- **F-19:** `scene_io` `35 passed`. Gegenprobe gegen `fb384d9`: `3 failed`.
- Robot- und Profil-Doctests mit Architektur: `47 passed`. Abgeleitete Werte:
  ω_max 1.3963 rad/s, v_max 0.09774 m/s, ω_max aus Profil 1.3963.
- Alle Model-Doctests mit Architektur: `126 passed`.
- `tests/unit/test_kinematics.py`, erster Lauf: `1 failed, 60 passed` (siehe
  Fehlerabschnitt). Danach `61 passed`. Abgedeckt sind alle geforderten
  Fälle:
  - Stillstand
  - Gerade vorwärts und rückwärts
  - Drehung an Ort in beide Richtungen; Kalibrierung `turn(50)` 2.25 s =
    −90°
  - Kurven gegen eine **unabhängige** Kreisreferenz (Momentanpol)
  - Ein Rad: der Aufstandspunkt des anderen Rades bleibt fest
  - Sehr kleine ω (1e-15 … 1e-3, auch um die Reihengrenze) gegen eine stabile
    Referenz
  - Begrenzung, auch in der Bewegung
  - Encoder nach einer Umdrehung (528/−528), bei 10 000 kleinen Schritten
    (528) und mit Bruchteilen
  - Ein grosser Schritt gegen 1000 kleine (300 Zufallsfälle),
    Zusammensetzbarkeit
  - Ungültige `dt`, Profile und Befehle
- **Mutationsprobe M3:**

  | Mutation | Ergebnis |
  |----------|----------|
  | K1 Drehsinn | `6 failed` |
  | K2 Sehnenrichtung ohne halben Winkel | `16 failed` |
  | K3 Vorzeichen von ω | `19 failed` |
  | K4 Encoder ohne Toleranz | `1 failed` |
  | K5 Begrenzung nur nach oben | `2 failed` |
  | K6 falsche sinc-Reihe | `5 failed` |
  | K7 Durchmesser statt Radius | `3 failed` |

  Die Originale sind wiederhergestellt (`cmp` identisch).
- **Gesamtlauf** (regulär `pytest`): `337 passed, 1 warning` (bekannte
  FastAPI-Warnung).
- `prompt_diary.py --verify` → `OK`. Webserver, Controller und View
  unverändert. Das Model importiert nur `math`, `re`, `enum`,
  `dataclasses`, `typing` und Model-Module.
- **Abnahme M3** („Gerade, Drehung an Ort und Kurve stimmen analytisch.
  Encoder zählen. Begrenzung ist getestet.“): **erfüllt**.

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- **Zu strenge Testtoleranz:** `test_sinc_is_continuous_at_series_limit`
  verlangte `abs=1e-16`. Die Abweichung betrug genau 1 ulp
  (0.9999999983333333 vs. …334), das ist der Rundungsfehler der Referenz
  `sin(x)/x` selbst. Die Toleranz liegt jetzt bei wenigen ulp (1e-15). Die
  Reihenentwicklung ist korrekt.
- **Falscher pytest-Aufruf der KI:** Für den Gesamtlauf wurde pytest mit dem
  Repo-Pfad als Argument aufgerufen. Das überschreibt `testpaths`, sammelt
  `references/` (`Robi.py`, `RobiAPI.py`) und ergab `2 errors`, ausserdem
  fehlten die Hook-Doctests. Per Vergleich beider Aufrufe bestätigt; der
  reguläre Aufruf ergibt `337 passed`. **Beobachtung, nicht umgesetzt:**
  `norecursedirs` in `pyproject.toml` würde `pytest .` robust machen.

### Korrekturen und Erkenntnisse

- Testerwartungen für Kinematik werden unabhängig hergeleitet (Kreis um den
  Momentanpol, stabile Formeln), nicht mit der Sehnenformel der
  Implementierung. Sonst würde der Test denselben Fehler bestätigen.
- Bei Gleitkommavergleichen gegen eine Referenz muss die Toleranz deren
  eigenen Rundungsfehler berücksichtigen.
- Ein kontinuierlich gespeicherter Radwinkel löst das Problem der
  Encoder-Nachkommastellen ohne zusätzlichen Zustand.
- Ein Testergebnis mit Fehlern zuerst auf den Aufruf prüfen, bevor man Code
  verdächtigt.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 015 – M3-Freigabe, pytest-Ausschluss references/, Entscheide M4, Commit und Push

<!-- prompt-meta: {"number": 15, "sha256": "55cffaeac9fe90243c250ee7b8850a757d353f9375459c3d080c9f2fcb95d0e3", "session": "76d48b68-e10e-4f64-afc2-e3a8fe85b2df", "recorded": "2026-12-05T15:09:08+01:00"} -->

**Datum und Uhrzeit:** 2026-12-05 15:09:08 +0100

### Originalprompt

```text


<pasted_content id="f97f">
M3 wird auf Basis der vorliegenden Ergebnisse vorläufig freigegeben.

Die gewählten Profilparameter werden als vorläufige Annahmen akzeptiert. Die spätere Kalibrierung am Originalsimulator bleibt offen.

Ergänze in pyproject.toml die pytest-Konfiguration so, dass references/ auch bei einem Aufruf von pytest . nicht durchsucht wird.

Für M4 werden folgende Entscheidungen bereits festgehalten:

- ADR-11 wird freigegeben: Der Roboter wird für die Kollisionsberechnung als Kreis approximiert.
- Der Kollisionsradius muss die vollständige Roboterkontur bezüglich des gewählten Koordinatenursprungs umschliessen.
- Die Motor-Sollwerte bleiben bei einer blockierten Bewegung erhalten.
- Rückwärtsfahren und Drehen an Ort bleiben möglich.
- Das Überspringen dünner Hindernisse muss verhindert werden.
- Encoder berücksichtigen die tatsächlich ausgeführte Radbewegung. Bei vollständig blockierter Bewegung werden keine zusätzlichen Encoder-Schritte erzeugt.
- Falls durch manuelle Szenenbearbeitung eine Überlappung entsteht, muss sich der Robi wieder aus der Kollision herausbewegen können.

Aktualisiere die betroffenen Requirements, ADRs und offenen Fragen.

Überprüfe vor dem Commit:

- Sämtliche Tests bestehen.
- pytest und pytest . funktionieren ohne Einbezug der Referenzunterlagen.
- Die Integritätsprüfung des Prompt-Tagebuchs ist erfolgreich.
- Alle Mutationen wurden vollständig rückgängig gemacht.
- M3 ist im Implementierungsplan als abgeschlossen markiert.
- F-19 ist als behoben und F-20 als offen für M10 dokumentiert.
- Keine Referenzunterlagen oder temporären Dateien werden committet.

Erstelle anschliessend folgenden Git-Commit:

feat: implement M3 robot profiles and differential drive kinematics

Pushe auf origin/main.

Beginne noch nicht mit M4. Zuerst erfolgt die unabhängige Codeprüfung von M3.
</pasted_content id="f97f">

```

### Ziel des Prompts

1. M3 vorläufig freigeben; die Profilparameter gelten als vorläufige
   Annahmen.
2. `pyproject.toml` so ergänzen, dass `references/` auch bei `pytest .`
   nicht durchsucht wird.
3. Entscheide für M4 festhalten:
   - ADR-11 freigeben: Kreis-Footprint, Radius umschliesst die Kontur
     bezüglich Ursprung
   - Sollwerte bleiben, Rückwärtsfahren und Drehen möglich
   - kein Überspringen dünner Hindernisse
   - Encoder nur bei ausgeführter Bewegung
   - Herauslösen aus manuell erzeugter Überlappung

   Requirements, ADRs und offene Fragen aktualisieren.
4. Prüfpunkte vor dem Commit, Commit „feat: implement M3 robot profiles and
   differential drive kinematics“, Push. Kein M4.

### Umsetzung durch die KI

- **pytest:** `norecursedirs` mit `references` ergänzt. Weil die Option die
  pytest-Standardliste **ersetzt**, sind deren relevante Einträge (`.git`,
  `.venv`, `venv`, `build`, `dist`, `*.egg-info` …) wiederholt. `.claude`
  wird bewusst nicht ausgeschlossen, damit `pytest .` auch die Hook-Doctests
  enthält (die Standardregel `.*` hätte sie ausgeschlossen). Kommentar in
  `pyproject.toml`.
- **Kollisionsradius nachgerechnet** (V4.1, Kreis um die Achsmitte):
  - r = 0.1342 m
  - Zusatzabstand ab Gehäuserand: vorne 0.014 m, **seitlich 0.074 m,
    hinten 0.094 m**, weil die Achse nahe am Heck liegt
  - alle Sensoren liegen innerhalb des Kreises
- **Dokumentiert** (atomar, erst im Speicher vorbereitet):
  - `requirements.md`: ENV-07 präzisiert (Kreis um Achsmitte, Radius
    umschliesst die Kontur); neu ENV-10 (kein Tunneln), ENV-11 (Herauslösen
    aus Überlappung), ENC-03 (Encoder nur bei ausgeführter Bewegung); §7.1
    nachgeführt
  - ADR-11 **festgelegt**, mit Radiusregel, Ergänzungen und den
    quantifizierten Konsequenzen. Als **Hinweis für das Review** (keine
    Änderung der Entscheidung): Ein Kreis um die Konturmitte hätte r = 0.100 m
    und höchstens 0.040 m Zusatzabstand.
  - `open_questions.md` OQ-09 ergänzt, `architecture.md` §6 nachgeführt
- **Prüfpunkte:**
  - **Mutationen:** direkte Suche nach allen Mustern aus M1, F-18, M2 und M3
    in `geometry` (5/5 Originalzeilen), `environment` (3/3),
    `scene_io` (2/2), `robot` (2/2), `kinematics` (5/5); keine Muster,
    keine Rückstände
  - M3 ✅ im Plan; F-19 „behoben (M3, Prompt 014)“, F-20 „offen → M10“
  - Index: 15 Dateien, keine verdächtigen
- Commit und Push: siehe Nachtrag.

### Betroffene Dateien

- `pyproject.toml`, `docs/requirements.md`, `docs/architecture_decisions.md`,
  `docs/open_questions.md`, `docs/architecture.md`, `docs/prompt_diary.md`
- Commit zusätzlich der M3-Stand aus Prompt 014

### Tests und Testergebnisse

Umgebung: Linux x86_64, `.venv` Python 3.12.16, pytest 9.2.0.

- Vorher: `pytest .` → `1 warning, 2 errors` (Sammelfehler in `references/`).
- Nachher:
  - `pytest` → `337 passed, 1 warning`
  - `pytest .` → `337 passed, 1 warning`
  - die gesammelten Testmengen beider Aufrufe sind **identisch** (`diff`)
  - aus `references/` wird nichts gesammelt; die Hook-Doctests sind bei
    `pytest .` enthalten (22)
  - Aufruf aus `tests/` mit `..`: `337 passed`
- **Nachtrag nach Commit und Push:** Commit `4212eed` („feat: implement M3
  robot profiles and differential drive kinematics“, 15 Dateien, +1302/−26).
  Vor dem Push: `origin/main` = `fb384d9`, ahead/behind `0 1`. Push:
  `fb384d9..4212eed  main -> main`; danach `origin/main` = `HEAD` =
  `4212eed`. Dieser Nachtrag ist erst im nächsten Commit enthalten.
- `--verify` → `OK`.
- Dokumentprüfung: keine undefinierten oder doppelten IDs, keine offenen
  Codeblöcke.

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

Keine aufgetreten.

### Korrekturen und Erkenntnisse

- `norecursedirs` ersetzt die Standardliste. Ohne Wiederholung von `.git`,
  `.venv` usw. würden diese durchsucht. Mit der Standardregel `.*` würden
  die Hook-Doctests verloren gehen. Der Vergleich der gesammelten Mengen
  beider Aufrufe ist der Nachweis.
- Entscheide mit geometrischen Folgen (Kreis um die Achse) quantifizieren,
  bevor sie umgesetzt werden: 9.4 cm Zusatzabstand hinten können sich auf
  das Verhalten der Steuerprogramme auswirken (z. B. Rückwärtsfahren in
  `planlosFahren`).

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 016 – M4 Kollision, ADR-11 (Kreis um Gehäusemitte), Findings F-21–F-23

<!-- prompt-meta: {"number": 16, "sha256": "f0e6b3951e110fb667f807603f290d3226539441ce7501a0bc28a532a2661929", "session": "76d48b68-e10e-4f64-afc2-e3a8fe85b2df", "recorded": "2026-12-05T15:18:13+01:00"} -->

**Datum und Uhrzeit:** 2026-12-05 15:18:13 +0100

### Originalprompt

```text


<pasted_content id="f97f">
M3 wurde unabhängig anhand des Commits 4212eed überprüft und wird freigegeben.

Beginne mit M4 gemäss Implementierungsplan und Problem Decomposition.

**Anpassung ADR-11:**
- Übernimm deinen Vorschlag, den Kollisionskreis um die Gehäusemitte zu legen.
- Der Koordinatenursprung für die Kinematik bleibt in der Mitte der Antriebsachse.
- Kollisionsmittelpunkt und Kollisionsradius werden im RobotProfile definiert.
- Der Radius muss auch die Räder vollständig einschliessen.
- Berücksichtige den versetzten Kollisionsmittelpunkt auch bei Drehungen an Ort.
- Aktualisiere die betroffenen Anforderungen und Architektur-Dokumente.

**Implementierung:**
- Erstelle model/collision.py.
- Verwende die bestehenden Geometrie- und Kinematikfunktionen.
- Verhindere das Überspringen dünner Hindernisse durch Prüfung des Bewegungspfads.
- Berücksichtige Geradeausfahrt, Kurvenfahrt und Drehungen.
- Reine Berührung gilt nicht als Kollision.
- Motor-Sollwerte bleiben bei einer Kollision erhalten.
- Encoder zählen nur tatsächlich ausgeführte Radbewegungen.
- Das Herausfahren aus bestehenden Überlappungen muss möglich sein.
- Bodenmarkierungen verursachen keine Kollision.

**Zusätzliche Review-Findings:**
- F-21: integrate_pose() und wheel_rotation() validieren nicht sämtliche physikalischen Eingabeparameter. In M4 beheben.
- F-22: set_pattern_led() validiert die Datentypen nicht vollständig. Für M7 dokumentieren.
- F-23: Die vollständige Radkontur muss beim Kollisionsradius berücksichtigt werden. In M4 beheben.

Stelle vor der Implementierung die Teilprobleme, Funktionssignaturen und das Verfahren zur Verhinderung von Tunneling vor.

Implementiere bottom-up gemäss CLAUDE.md mit Doctests, Unit-Tests und geeigneten Grenzfalltests.

Führe alle Tests aus und dokumentiere die tatsächlichen Ergebnisse sowie allfällige Fehler im Prompt-Tagebuch.

Beginne noch nicht mit M5, erstelle keinen Commit und verändere den Webserver nicht.
</pasted_content id="f97f">

```

### Ziel des Prompts

1. M3 ist freigegeben (Commit `4212eed`). **ADR-11 anpassen:**
   - Kollisionskreis um die Gehäusemitte (Vorschlag aus Prompt 015)
   - Ursprung der Kinematik bleibt die Achsmitte
   - Mittelpunkt und Radius im Profil; Radius schliesst die Räder ein
   - versetzter Mittelpunkt auch bei Drehung an Ort
2. **M4 umsetzen** (`model/collision.py`):
   - Bahnprüfung gegen Tunneling, Gerade, Kurve, Drehung
   - Berührung ist keine Kollision
   - Sollwerte bleiben, Encoder nur bei ausgeführter Bewegung
   - Herausfahren aus Überlappung möglich
   - Markierungen sind keine Hindernisse
3. Findings: F-21 (Validierung `integrate_pose`/`wheel_rotation`) und F-23
   (Radkontur im Radius) in M4 beheben, F-22 (Typen `set_pattern_led`) für
   M7 dokumentieren.
4. Entwurf und Tunneling-Verfahren vorher vorstellen. Kein M5, kein Commit,
   Webserver unverändert.

### Umsetzung durch die KI

**Findings vorher am Code geprüft (alle zutreffend):**
- **F-21:** NaN geht still durch, `wheel_base = 0` → `ZeroDivisionError`,
  negativer Radabstand führt stillschweigend zu falscher Bewegung,
  `wheel_diameter = 0` → `ZeroDivisionError`.
- **F-22:** `row=True` und `row=1.0` werden akzeptiert, `on='nein'` wird als
  Zeichenkette gespeichert.
- **F-23:** Keine Radgeometrie im Profil; die Räder liegen bei ±0.07 m
  ausserhalb des Gehäuses (±0.06 m).

**Entwurf (vor der Implementierung vorgestellt):**
- Profil-Erweiterung: `wheel_width`, `collision_center`, `collision_radius`,
  `wheel_corners()` mit Umschliessungsprüfung.
- Geometrie: `signed_distance`, `max_distance`.
- `collision.py`: `penetration`, `overlap_limits` (Limit `max(EPS,
  Startüberlappung)` für das Herauslösen), `is_admissible`,
  `center_path_speed`, `sample_count`, `allowed_duration`, `move`,
  `move_in_scene`, `overlaps`.
- **Tunneling-Verfahren:**
  - Prüfung der exakten Bahn des Mittelpunkts (Kreisbogen bzw. Gerade aus
    `integrate_pose`) mit höchstens 2 mm Abstand zwischen den Prüfpunkten
  - Begründung: Ein Durchqueren erfordert, dass der Mittelpunkt das Hindernis
    kreuzt; der Abstand zu einem Prüfpunkt beträgt dann höchstens 1 mm, was
    viel kleiner ist als r
  - unentdeckt bleibt höchstens ein streifender Kontakt mit spacing²/(8r)
    ≈ 4.5 µm
  - Bisektion bis zum Kontaktpunkt

**Implementierung (bottom-up):**
- `geometry.signed_distance` und `max_distance`.
- F-21: `_check_finite`/`_check_positive` in `kinematics.py`.
- Profil-Erweiterung mit F-23-Prüfung.
- `profiles.py`: `outline_center`, `_v41_profile` (Radius aus Kontur und
  Rädern **berechnet**: 0.1102 m; Mittelpunkt 0.04 m vor der Achse). Die
  Radbreite 0.026 m ist eine begründete Annahme.
- `collision.py`.
- Tests: `tests/unit/test_collision.py` (37) und 10 F-21-Tests in
  `test_kinematics.py`.

**Dokumente:**
- ADR-11: Kreis um die Gehäusemitte, Verfahren, neue Konsequenzen inklusive
  Rechenaufwand.
- `requirements.md`: ENV-07, PAR-06, §7.1.
- `open_questions.md`: OQ-09.
- `architecture.md` §6, `problem_decomposition.md` 1.5.
- `implementation_plan.md`: M4 ✅.
- `review_findings.md`: F-21 bis F-23 und eine Messergänzung zu F-20.

### Betroffene Dateien

- Neu: `src/robiemu/model/collision.py`, `tests/unit/test_collision.py`
- Geändert: `src/robiemu/model/geometry.py`, `src/robiemu/model/kinematics.py`,
  `src/robiemu/model/robot.py`, `src/robiemu/model/profiles.py`,
  `tests/unit/test_kinematics.py`
- Dokumente: `docs/architecture_decisions.md`, `docs/requirements.md`,
  `docs/open_questions.md`, `docs/architecture.md`,
  `docs/problem_decomposition.md`, `docs/implementation_plan.md`,
  `docs/review_findings.md`, `docs/prompt_diary.md`
- **Nicht** geändert: Webserver, Controller, View, Konfiguration.

### Tests und Testergebnisse

Umgebung: Linux x86_64, `.venv` Python 3.12.16, pytest 9.2.0.

- **Findings reproduziert:** siehe oben (echte Ausgaben, z. B. `Pose(x=nan,
  y=nan, heading=nan)`, `ZeroDivisionError: float division by zero`,
  `('nein', False, False)`).
- Nach Geometrie und F-21: `1 failed, 286 passed`, danach `287 passed`.
- Nach der Profil-Erweiterung: `2 failed, 288 passed`, danach `290 passed`.
  Werte: Mittelpunkt (0.04, 0), r = 0.1102 m. Zusatzabstand vorne/hinten
  0.0302 m, seitlich 0.0502 m, ab Radaussenkante 0.0272 m.
- `collision.py`: Architekturtest meldete verschachtelte Funktionen, danach
  `1 failed, 305 passed` (Doctest), danach `306 passed`.
- Kollisionstests, erster Lauf: `1 failed, 107 passed in 35.12s`.
- **Laufzeitmessung** pro Schritt (dt = 10 ms, 6 Formen):
  - freie Fahrt: **170 µs**
  - blockiert: **3517 µs**
  - nach der Umstellung der Bisektion auf eine Positionstoleranz:
    **2269 µs**
  - Kollisionstests danach: `52 passed in 6.75s`
- **Mutationsprobe M4** (Lauf mit `-x`, stoppt beim ersten Fehler):

  | Mutation | Ergebnis |
  |----------|----------|
  | C1 kein Herauslösen | `1 failed` |
  | C2 nur Endpunkt prüfen | `1 failed` |
  | C3 Berührung = Kollision | `1 failed` |
  | C4 Kreis an der Achse | `1 failed` |
  | C5 Kollision ignoriert | `1 failed` |
  | C6 Radius ohne Räder (F-23) | `1 failed` |
  | C7 `signed_distance` ohne Vorzeichen | `1 failed` |

  Alle erkannt, die Originale sind wiederhergestellt.
- **Gesamtlauf:** `pytest` und `pytest .` je `408 passed, 1 warning`.
- `--verify` → `OK`. Webserver unverändert. Das Model importiert nur die
  Standardbibliothek (`collections.abc`, `dataclasses`, `enum`, `typing`,
  `math`, `re`) und Model-Module.
- **Abnahme M4** („Robi stoppt an der Wand. Freie Fahrt ist
  unbeeinflusst.“): erfüllt. Zusätzlich abgedeckt:
  - dünne Wände (bis 1 µm) bei dt bis 100 s
  - Pfosten auf einer Kurvenbahn mit einem einzigen Zeitschritt
  - ein grosser Schritt gegen viele kleine am Kontakt
  - Drehung an Ort an Front- und Seitenwand (versetzter Mittelpunkt)
  - Berührung, Markierungen, Herauslösen, Encoder

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- **Unvollständig geschriebene Datei:** Die erste Fassung von `collision.py`
  bestand nur aus Kopf und Imports, darunter ein **erfundener** Import
  `integrate_pose_placeholder` aus `geometry`. Er existiert nicht und wäre
  beim Import gescheitert. Die Datei wurde vor jeder Ausführung vollständig
  neu geschrieben.
- **Regel aus M2 erneut verletzt:** Verschachtelte Hilfsfunktionen
  (`allowed_duration.center_at`, `.ok`) ohne Doctest. Die Architekturprüfung
  hat sie erkannt; sie wurden als `_center_at`/`_admissible_at`
  herausgezogen.
- **Falsches Doctest-Beispiel, das das Tunnel-Problem zeigt:** `_admissible_at`
  nach 10 s erwartete „unzulässig“, lieferte aber „zulässig“, weil der Robi
  rechnerisch schon **hinter** der Wand stand. Das Beispiel wurde auf 4 s
  korrigiert. Der 10-s-Fall ist als dokumentierte Begründung für die
  Bahnprüfung im Docstring geblieben.
- **Testaufbau falsch:** Im Überlappungstest überlappten Robi und Hindernis
  gar nicht (Abstand 0.21 m > 0.11 + 0.05 m). Das Hindernis wurde auf
  0.15 m korrigiert.
- **Gleitkomma** (`(-0.04 + 0.12) / 2 = 0.039999999999999994`, nachgerechnet):
  Die Doctests in `profiles.py` runden jetzt. `signed_distance` auf dem
  Polygonrand lieferte `-0.0`; korrigiert.
- **Willkürlicher Parameter:** 40 feste Bisektionsschritte hatten keine
  Begründung. Ersetzt durch die Positionstoleranz `CONTACT_TOLERANCE`
  = 0.1 nm (≈ 24 Schritte).

### Korrekturen und Erkenntnisse

- Ein Kreis um die Gehäusemitte reduziert den konservativen Zusatzabstand von
  bis zu 9.4 cm auf höchstens 5 cm. Die Räder bestimmen jetzt den Radius;
  ohne F-23 wäre er zu klein gewesen.
- Der versetzte Mittelpunkt macht Drehungen an Ort kollisionsrelevant. Das
  ist physikalisch richtig und getestet (Seitenwand).
- Laufzeit messen statt schätzen: Die Bisektion bei blockiertem Robi dominiert
  (2.3 ms pro Schritt). Für M10 ist eine Broad Phase dokumentiert, ohne
  vorzeitige Optimierung.
- Nur den Endpunkt eines Schritts zu prüfen, führt nachweislich zu Tunneling
  (Doctest-Beispiel, Mutation C2).

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 017 – Webserver starten (läuft bereits)

<!-- prompt-meta: {"number": 17, "sha256": "ab0c204abf9dbe7fdb07ea4abc345144774f9d7d705991990858ad4d6c46e9c6", "session": "76d48b68-e10e-4f64-afc2-e3a8fe85b2df", "recorded": "2026-12-05T15:29:27+01:00"} -->

**Datum und Uhrzeit:** 2026-12-05 15:29:27 +0100

### Originalprompt

```text
starte den webserver
```

### Ziel des Prompts

Die Webapp lokal starten, damit der Benutzer sie im Browser prüfen kann.

### Umsetzung durch die KI

- Vor dem Start geprüft, ob bereits ein Server läuft: Port 8000 antwortet mit
  `200`; Prozess `.venv/bin/python -m robiemu` (PID 333276) läuft seit
  Prompt 012.
- **Kein zweiter Start** (er wäre am belegten Port gescheitert) und kein
  Neustart nötig: Seit dem Start wurde nur Model-Code geändert. Der Web-Code
  (Controller, View, App, Konfiguration) ist laut `git diff` gegenüber dem
  letzten Commit unverändert.
- Die Weboberfläche zeigt weiterhin die M0-Startseite. Die Simulation ist im
  Browser erst ab M9 sichtbar.

### Betroffene Dateien

- `docs/prompt_diary.md` (Eintrag 017). Kein Code geändert.

### Tests und Testergebnisse

- `GET http://127.0.0.1:8000/` → `200`.
- WebSocket: `hello` = `{"type":"hello","app":"RobiEmu","version":"0.1.0"}`,
  `ping` → `pong` mit `id` 1.

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

Keine aufgetreten.

### Korrekturen und Erkenntnisse

- Vor einem Start prüfen, ob der Dienst schon läuft. Das vermeidet
  Portkonflikte und doppelte Prozesse.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 018 – M4-Freigabe: Kollisionsmodell dokumentiert, Commit und Push

<!-- prompt-meta: {"number": 18, "sha256": "212a89331958f87e4842d17f03ab1044c7f07078cea2ce0c4628d8c5ec057d3e", "session": "76d48b68-e10e-4f64-afc2-e3a8fe85b2df", "recorded": "2026-12-05T15:30:07+01:00"} -->

**Datum und Uhrzeit:** 2026-12-05 15:30:07 +0100

### Originalprompt

```text


<pasted_content id="f97f">
M4 wird auf Basis der vorliegenden Ergebnisse vorläufig freigegeben.

Die Anpassung des Kollisionskreises inklusive Radgeometrie wird akzeptiert.

Dokumentiere zusätzlich:
- Die mathematische Herleitung und die Gültigkeitsgrenzen der maximalen Eindringtiefe bei einem Prüfabstand von 2 mm.
- Die numerischen Toleranzen der Kollisionsberechnung.
- Die bisherigen Performance-Messwerte inklusive Testbedingungen.
- Eine mögliche Reduktion der Genauigkeit bei der Kontaktpunktbestimmung als Optimierungskandidat für M10.

Nimm vorerst keine weiteren Performance-Optimierungen vor.

Überprüfe vor dem Commit:

- Sämtliche 408 Tests bestehen mit pytest und pytest .
- Die Integritätsprüfung des Prompt-Tagebuchs ist erfolgreich.
- Alle Mutationen wurden vollständig rückgängig gemacht.
- M4 ist im Implementierungsplan als abgeschlossen markiert.
- F-21 und F-23 sind als behoben dokumentiert.
- F-22 bleibt für M7 und F-20 für M10 offen.
- ADR-11, RobotProfile und die betroffenen Requirements sind konsistent.
- Keine Referenzunterlagen oder temporären Dateien werden committet.

Erstelle anschliessend folgenden Git-Commit:

feat: implement M4 collision detection and motion resolution

Pushe auf origin/main.

Beginne noch nicht mit M5. Zuerst erfolgt die unabhängige Codeprüfung von M4.
</pasted_content id="f97f">

```

### Ziel des Prompts

1. M4 vorläufig freigeben; Kollisionskreis inklusive Radgeometrie
   akzeptiert.
2. Zusätzlich dokumentieren:
   - Herleitung und Gültigkeitsgrenzen der maximalen Eindringtiefe bei 2 mm
     Prüfabstand
   - numerische Toleranzen
   - bisherige Performance-Messwerte mit Testbedingungen
   - reduzierte Kontaktgenauigkeit als Optimierungskandidat für M10

   Keine Performance-Optimierungen.
3. Prüfpunkte:
   - 408 Tests mit `pytest` und `pytest .`
   - `--verify`
   - Mutationen rückgängig
   - M4 ✅
   - F-21/F-23 behoben, F-22 (M7) und F-20 (M10) offen
   - Konsistenz von ADR-11, Profil und Requirements
   - keine Referenz- oder temporären Dateien
4. Commit „feat: implement M4 collision detection and motion resolution“,
   Push. Kein M5.

### Umsetzung durch die KI

**Herleitung nachgerechnet und empirisch geprüft** (Skript, nicht Teil der
Testsuite, damit die Testzahl 408 bleibt):
- **Gerade:** `r − √(r² − δ²/4)` = **4.5371 µm** (Näherung δ²/(8r) =
  4.5370 µm). Ein konstruierter Worst Case (Punkthindernis mittig zwischen
  zwei Prüfpunkten, an beiden genau berührend) wurde **nicht** erkannt, die
  grösste Eindringtiefe entlang der Bahn betrug **4.5371 µm**. Die Schranke
  ist scharf.
- **Bogen:** zusätzlich die Bogenhöhe δ²/(8ρ). Der Bahnradius des
  Mittelpunkts ist mindestens |collision_center.x| = 0.04 m (Momentanpol auf
  der Radachse), daher Sagitta ≤ **12.5 µm** (gemessen 12.4993 µm) und
  Schranke ≤ **17.04 µm**.

**Messwerte wiederholt** (5 × 2000 Schritte, Beispielszene mit 6 Formen,
dt = 10 ms):
- frei `drive(100)`: Median 178.2 µs
- frei `turn(100)`: Median 176.0 µs
- blockiert: Median 2276.8 µs (2215.9–2310.2)

**Neues Dokument `docs/collision_model.md`:**
- §1 Modell
- §2 Herleitung (Gerade, Bogen), Gültigkeitsgrenzen (konstante
  Radgeschwindigkeit, statische Hindernisse, δ ≪ r und δ ≪ ρ_min,
  Grobschranke δ/2, kein Durchqueren, Endposition immer zulässig),
  empirische Prüfung
- §3 Toleranztabelle (EPS, Limit je Form, Prüfabstand, `sample_count`-Slack,
  `CONTACT_TOLERANCE`, sinc-Reihe, Encoder-Toleranz, Gleitkommaauflösung) und
  deren Zusammenspiel
- §4 Optimierungskandidaten K-1 (Kontaktgenauigkeit reduzieren, mit Folgen)
  bis K-4, nur als Schätzung
- §5 alle bisherigen Messwerte mit Testbedingungen (Prompts 004, 007, 016,
  018)

**Verlinkt** aus ADR-11, F-20 (`review_findings.md`), M10
(`implementation_plan.md`) und README.

**Konsistenzprüfung per Skript:** Profil (r = 0.1102, Mittelpunkt x = 0.04,
Radbreite 0.026), ADR-11, ENV-07, PAR-06 und `collision_model.md` stimmen
überein. Der alte Radius 0.134 m steht nur noch in der als historisch
markierten Notiz in ADR-11.

**Prüfpunkte:**
- Mutationsmuster aus M1 bis M4 in 6 Modulen: keine; Originalzeilen
  vollständig; keine Rückstände.
- M4 ✅; F-21/F-23 behoben; F-22 → M7, F-20 → M10.
- Index: 17 Dateien, keine verdächtigen.

**Commit und Push:** siehe Nachtrag.

### Betroffene Dateien

- Neu: `docs/collision_model.md`
- Geändert in diesem Prompt: `src/robiemu/model/collision.py` (nur
  Docstring: korrigierte Schranke), `docs/architecture_decisions.md`,
  `docs/review_findings.md`, `docs/implementation_plan.md`, `README.md`,
  `docs/prompt_diary.md`
- Commit zusätzlich der M4-Stand aus Prompt 016

### Tests und Testergebnisse

Umgebung: Linux x86_64, 16 Kerne, `.venv` Python 3.12.16, pytest 9.2.0.

- `pytest` → `408 passed, 1 warning`; `pytest .` → `408 passed, 1 warning`.
- `--verify` → `OK`.
- **Nachtrag nach Commit und Push:** Commit `07eaaff` („feat: implement M4
  collision detection and motion resolution“, 17 Dateien, +1391/−45). Vor dem
  Push: `origin/main` = `4212eed`, ahead/behind `0 1`. Push:
  `4212eed..07eaaff  main -> main`; danach `origin/main` = `HEAD` = `07eaaff`.
  Dieser Nachtrag ist erst im nächsten Commit enthalten.
- Ergebnisse der Rechnungen und Messungen: siehe oben (echte Ausgaben).

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- **Unvollständige Aussage der KI aus Prompt 016:** Im Modul-Docstring von
  `collision.py` und im Tagebuch 016 stand pauschal „≈ 4.5 µm“ als maximale
  unentdeckte Eindringtiefe. Das gilt nur für **gerade** Bahnen. Die
  Nachrechnung zeigte zusätzlich die Bogenhöhe von bis zu 12.5 µm bei
  Drehung an Ort, also insgesamt ≤ 17.04 µm. Der Docstring ist korrigiert,
  `collision_model.md` enthält eine Korrekturnotiz. Eintrag 016 bleibt als
  historischer Stand unverändert.
- **Falsche Zahl im neuen Dokument:** Zunächst hiess es, die
  Gleitkommaauflösung liege „sieben Grössenordnungen“ unter den Toleranzen.
  Nachgerechnet sind es 5.65 (`CONTACT_TOLERANCE`) bzw. 6.65 (`EPS`).
  Korrigiert vor dem Commit.

### Korrekturen und Erkenntnisse

- Fehlerschranken immer für alle Bahnformen herleiten. Der „einfache“ Fall
  (Gerade) war nicht der schlechteste.
- Eine Schranke ist erst belastbar, wenn ein konstruierter Worst Case sie
  erreicht (scharf) und nicht überschreitet.
- Zahlen in neu geschriebener Dokumentation genauso nachrechnen wie Code.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 019 – Review-Findings F-24–F-26, M5 Sensoren und Kennlinien

<!-- prompt-meta: {"number": 19, "sha256": "8988ea6d07689762739bebcd49a102a820a09f83a9c11cc1cf592b5969570084", "session": "76d48b68-e10e-4f64-afc2-e3a8fe85b2df", "recorded": "2026-12-05T15:39:21+01:00"} -->

**Datum und Uhrzeit:** 2026-12-05 15:39:21 +0100

### Originalprompt

```text


<pasted_content id="f97f">
M4 wurde unabhängig anhand des GitHub-Commits 07eaaff überprüft und wird freigegeben.

Dokumentiere folgende zusätzliche Review-Findings:

- F-24: Der feste Prüfabstand von 2 mm ist für das V4.1-Profil geeignet, verhindert aber nicht zwingend Tunneling bei beliebig kleinen Roboterradien. Begrenze den Prüfabstand zusätzlich abhängig vom Kollisionsradius und ergänze einen Regressionstest.
- F-25: Bei bestehenden Überlappungen gilt die Eindringtiefe am Anfang des Simulationsschritts als Limit. Dokumentiere die daraus resultierenden Einschränkungen. Keine grundlegende Änderung des Kollisionsalgorithmus.
- F-26: Präzisiere die Gültigkeitsgrenzen der maximalen unentdeckten Eindringtiefe in collision_model.md, insbesondere bei bereits bestehenden Überlappungen und unter Berücksichtigung von EPS.

Beginne anschliessend mit M5 gemäss implementation_plan.md und problem_decomposition.md.

**Implementiere model/sensors.py:**

Distanzsensoren:
- Transformation der Sensorposition und Blickrichtung in Weltkoordinaten.
- Ermittlung des nächsten Hindernisses mittels Raycasting.
- Berücksichtigung von Kreisen, Polygonen und aktivierten Randwänden.
- Bodenmarkierungen und der Robi selbst sind keine Hindernisse für die Distanzmessung.
- Befindet sich der Sensorursprung innerhalb eines Hindernisses, wird der minimale Distanzwert geliefert, nicht die Distanz zum Austrittspunkt.
- Begrenzung auf den konfigurierten Messbereich.
- Umrechnung der Distanz in einen ganzzahligen Sensorwert.

Bodensensoren:
- Transformation der Sensorposition in Weltkoordinaten.
- Ermittlung der Bodenfarbe mittels floor_color_at().
- Umrechnung der Bodenfarbe in einen Sensorwert.
- Berücksichtigung überlagerter Bodenmarkierungen.

Sensorprofil:
- Ideales Strahlmodell ohne Rauschen.
- Distanzwerte vorläufig in mm.
- Messbereich vorläufig 0 bis 1000 mm.
- Ohne Hindernis in Reichweite wird 1000 zurückgegeben.
- Bodensensoren verwenden eine Punktmessung.
- Weiss: vorläufig 100.
- Schwarz: vorläufig 900.
- Grün: vorläufig 700.
- Werte unter 400 entsprechen hellem Untergrund, Werte ab 400 dunklem Untergrund.
- Grüne Bodenmarkierungen müssen zuverlässig als dunkel erkannt werden. Eine allgemeine Helligkeitsberechnung allein darf diese Anforderung nicht verletzen.
- Definiere eine einfache, nachvollziehbare Kennlinie für weitere Farben.
- Sensorparameter und Kennlinien bleiben im RobotProfile konfigurierbar.

Alle konkreten Zahlenwerte sind vorläufige Annahmen und müssen entsprechend dokumentiert werden. OQ-16 bleibt für die spätere Kalibrierung offen.

Die Funktion read_all_sensors() liefert genau zehn ganzzahlige Sensorwerte in der Reihenfolge der Sensorindizes 0 bis 9, unabhängig von der Reihenfolge der Montagepunkte im Profil.

**Tests:**
- Kein Hindernis in Reichweite.
- Hindernis in bekannter Distanz.
- Mehrere Hindernisse, das nächste wird erkannt.
- Hindernis hinter dem Sensor.
- Hindernis ausserhalb des Messbereichs.
- Sensor direkt am oder innerhalb eines Hindernisses.
- Gedrehte Roboterpose.
- Unterschiedliche Sensorblickrichtungen.
- Randwände aktiviert und deaktiviert.
- Weisser, schwarzer und grüner Untergrund.
- Überlagerte Bodenmarkierungen.
- Bodenmarkierungen beeinflussen keine Distanzsensoren.
- Korrekte Zuordnung aller zehn Sensorwerte.
- Konfigurierbare Sensorkennlinien.
- Wiederholte Berechnung bei identischem Zustand ergibt identische Ergebnisse.

Verwende die bestehenden Funktionen aus geometry.py und environment.py. Vermeide doppelte Geometrieberechnungen.

Stelle vor der Implementierung die Teilprobleme, Datenstrukturen und Funktionssignaturen kurz vor. Implementiere anschliessend bottom-up gemäss CLAUDE.md.

Führe sämtliche Tests und die Integritätsprüfung des Prompt-Tagebuchs aus. Dokumentiere die tatsächlichen Ergebnisse, Fehler und Erkenntnisse.

Beginne noch nicht mit M6, erstelle keinen Commit und verändere den Webserver nicht.
</pasted_content id="f97f">

```

### Ziel des Prompts

1. M4 ist freigegeben (Commit `07eaaff`). Findings:
   - **F-24:** Prüfabstand abhängig vom Radius begrenzen, mit
     Regressionstest.
   - **F-25:** Einschränkungen der Regel „Startüberlappung als Limit“
     dokumentieren, ohne Algorithmusänderung.
   - **F-26:** Gültigkeitsgrenzen der Eindringtiefe mit Überlappung und EPS
     präzisieren.
2. **M5:** `model/sensors.py` mit Distanzsensoren (Raycasting, Kreise,
   Polygone, Randwände, keine Markierungen und nicht der Robi selbst,
   Ursprung im Hindernis → minimaler Wert, Messbereich, Ganzzahl) und
   Bodensensoren (`floor_color_at`, Kennlinie, Überlagerung).
   - Vorläufiges Profil: mm, 0–1000, ohne Treffer 1000; Punktmessung; weiss
     100, schwarz 900, grün 700, Schwelle 400; Grün zuverlässig dunkel;
     einfache Kennlinie für weitere Farben; konfigurierbar
   - `read_all_sensors()` liefert genau 10 Ganzzahlen nach Index
   - 15 vorgegebene Testfälle
3. Entwurf vorher vorstellen. Kein M6, kein Commit, Webserver unverändert.

### Umsetzung durch die KI

**F-24:**
- Experiment: Ein Mini-Robi (r = 0.283 mm) tunnelte durch eine 1-µm-Wand
  (Endposition 4.000 mm, Wand bei 1.000 mm).
- Korrektur: `sample_spacing(r) = min(2 mm, r/2)`. Damit gilt δ/2 ≤ r/4, die
  Eindringtiefe am Prüfpunkt beträgt mindestens 3r/4. V4.1 ist unverändert.
- Regressionstest `test_small_radius_does_not_tunnel_through_thin_wall`.

**F-25** empirisch belegt (keine Algorithmusänderung):
- Gleiten bei konstanter Tiefe: 0.489 m in 5 s bei 30 mm Tiefe.
- Durchfahren einer Wand, wenn der Mittelpunkt jenseits der Wandmitte liegt
  (Mitte von y = −0.040 nach −0.529 m). Bei Randwänden kann der Robi so das
  Spielfeld verlassen.
- Richtung Wandmitte bleibt er blockiert.
- Dokumentiert in `collision_model.md` §2.6.

**F-26:** Schranken mit Limit L = max(EPS, p₀) neu hergeleitet:
- (a) `L + δ/2` gilt immer (1-Lipschitz)
- (b) Gerade: `L + r_L − √(r_L² − δ²/4)`
- (c) Bogen: zusätzlich + δ²/(8ρ_min)

V4.1-Tabelle von 4.537 µm (p₀ = 0) bis 532 µm (p₀ = 109 mm); ab r − p₀ ≤ 1 mm
gilt nur noch 1 mm. Steht in `collision_model.md` §2.5. Ohne Überlappung
verschiebt EPS die Schranken nur um 1 nm.

**M5-Entwurf** (vor der Implementierung vorgestellt):
- Neues Modul `characteristics.py` mit `DistanceCharacteristic` und
  `FloorCharacteristic` (validiert: weiss < Schwelle ≤ schwarz, grün ≥
  Schwelle).
- Bodenkennlinie in drei Stufen: Tabelle, **Farbtonregel** (G > R und
  G > B → grün), Luma BT.601. Vorher nachgerechnet: Allein über die Luma
  ergäbe `#2ecc71` 441 (knapp dunkel) und `#90ee90` 275 (**hell**). Die
  Farbtonregel ist also nötig, damit Grün zuverlässig dunkel ist.
- `RobotProfile` mit `distance_characteristic` und `floor_characteristic`;
  V4.1-Werte als dokumentierte Annahmen.
- `sensors.py`: `sensor_point`, `sensor_ray`, `nearest_hit` (Ursprung in
  oder auf einer Form → 0.0), `distance_value`, `floor_value`,
  `_sensor_value`, `read_all_sensors` (Formen einmal pro Aufruf, sortiert
  nach Index).

**Plausibilität per Handrechnung:** Beispielszene, Startpose → `[100, 100,
1000, 1000, 983, 983, 690, 690, 260, 260]`. Diagonale (1.5 − 0.805)/sin 45° =
0.983 m, seitlich 0.69 m, hinten 0.26 m, vorne ausser Reichweite.

**Tests:** `tests/unit/test_sensors.py` mit 44 Tests für alle 15 geforderten
Fälle, dazu Validierung der Kennlinien, 500 Grüntöne, Monotonie der Grauwerte,
300 Zufallswände gegen Handrechnung und Referenzwerte der Beispielszene.

**Dokumente:**
- `requirements.md`: SEN-11, SEN-12, PAR-01…05, §7.1
- `open_questions.md`: OQ-04, OQ-05
- `architecture.md`: Modultabelle, §6
- `problem_decomposition.md` 1.6
- `implementation_plan.md`: M5 ✅
- `collision_model.md` und `review_findings.md`: F-24 bis F-26

### Betroffene Dateien

- Neu: `src/robiemu/model/characteristics.py`, `src/robiemu/model/sensors.py`,
  `tests/unit/test_sensors.py`
- Geändert: `src/robiemu/model/collision.py` (F-24),
  `src/robiemu/model/robot.py`, `src/robiemu/model/profiles.py`,
  `tests/unit/test_collision.py`
- Dokumente: `docs/collision_model.md`, `docs/review_findings.md`,
  `docs/requirements.md`, `docs/open_questions.md`, `docs/architecture.md`,
  `docs/problem_decomposition.md`, `docs/implementation_plan.md`,
  `docs/prompt_diary.md`
- **Nicht** geändert: Webserver, Controller, View, Konfiguration.

### Tests und Testergebnisse

Umgebung: Linux x86_64, `.venv` Python 3.12.16, pytest 9.2.0.

- **F-24:** Kollisionstests `54 passed`. Gegenprobe gegen `07eaaff`:
  `1 failed`.
- Kennlinien-Doctests mit Architektur: `47 passed`. Nach der
  Profilerweiterung `370 passed`, mit Sensoren `174 passed` (Model und
  Architektur).
- `test_sensors.py`, erster Lauf: `44 passed`.
- **Mutationsprobe M5:**

  | Mutation | Ergebnis |
  |----------|----------|
  | S1 Austrittspunkt statt 0 | `2 failed` |
  | S2 Messbereich-Filter entfernt | `1 failed` (siehe Fehlerabschnitt) |
  | S3 Profilreihenfolge | `1 failed` |
  | S4 Markierungen ignoriert | `8 failed` |
  | S5 keine Farbtonregel | `7 failed` |
  | **S6 Blickrichtung ohne Robi-Ausrichtung** | **`63 passed`**, **nicht erkannt** |
  | S7 Markierungen als Hindernisse | `2 failed` |
  | S8 Abschneiden statt Runden | `15 failed` |

- Nach der Korrektur der Tests: `44 passed`; **S6 erneut: `12 failed`**.
  Originale wiederhergestellt.
- **Gesamtlauf:** `pytest` und `pytest .` je `477 passed, 1 warning`.
- `--verify` → `OK`. Webserver unverändert. Das Model importiert nur die
  Standardbibliothek und Model-Module.
- **Abnahme M5** („Distanz- und Bodenwerte für Referenzkonstellationen
  (Doctests). Die Anzahl der Werte entspricht dem Profil.“): erfüllt.

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- **Zirkulärer Test (Testlücke):** `test_rotated_robot_pose` und
  `test_each_sensor_looks_in_its_own_direction` platzierten das Hindernis mit
  `sensor_ray()`, also der zu prüfenden Funktion. Die Mutation S6 (Blickrichtung
  ohne Robi-Ausrichtung) blieb deshalb unerkannt. Korrektur: Die Blickrichtung
  wird im Test unabhängig mit `cos`/`sin` hergeleitet (`_expected_ray`), bei
  gedrehter Pose. Danach wird S6 von 12 Tests erkannt. Das Muster war seit M3
  bekannt („Erwartung nie mit der Implementierungsformel herleiten“) und
  wurde hier trotzdem verletzt.
- **Falsche Vorhersage zu S2:** S2 hielt die KI für äquivalent, weil die
  Kennlinie ohnehin auf 1000 begrenzt. Der Vertrag von `nearest_hit` (`None`
  ausserhalb des Messbereichs) wurde aber verletzt, und ein Doctest erkannte
  es. Auf Ebene der Sensorwerte ist die Mutation äquivalent, auf
  Funktionsebene nicht.
- **Falsche Ankerzeile im Dokumentskript:** Die Statuszeile in
  `requirements.md` hatte einen anderen Wortlaut als angenommen. Weil das
  Skript erst alle Ersetzungen prüft und dann schreibt, wurde **nichts**
  geschrieben (per `git diff` bestätigt). Nach der Korrektur des Ankers lief
  es durch.

### Korrekturen und Erkenntnisse

- Die Mutationsprobe hat einen zirkulären Test gefunden, den alle grünen Tests
  verdeckt hatten. Ohne Mutationsprobe wäre ein falscher Blickwinkel
  unbemerkt geblieben.
- Atomare Dokumentänderungen (Lehre aus Prompt 013) haben sich bewährt:
  Ein Ankerfehler führte nicht zu einem Teilzustand.
- Eine reine Helligkeitskennlinie genügt der Anforderung „Grün = dunkel“
  nicht. Eine einfache, nachvollziehbare Farbtonregel löst das, und die
  Validierung der Kennlinie schützt die Semantik auch bei anderer
  Konfiguration.
- F-26: Die Schranke wächst mit der Startüberlappung stark (bis 0.5 mm). Sie
  ist jetzt quantifiziert statt pauschal angegeben.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 020 – M5-Freigabe, ENV-12 aus F-25, Konsistenz Sensorparameter, Commit und Push

<!-- prompt-meta: {"number": 20, "sha256": "57f39322b1a7779c86ceb6a86b76fc6551a25c31101519e5dbf6448d50e6d7d0", "session": "76d48b68-e10e-4f64-afc2-e3a8fe85b2df", "recorded": "2026-12-05T15:49:29+01:00"} -->

**Datum und Uhrzeit:** 2026-12-05 15:49:29 +0100

### Originalprompt

```text


<pasted_content id="f97f">
M5 wird auf Basis der vorliegenden Ergebnisse vorläufig freigegeben.

Die gewählten Sensorkennlinien und Sensorparameter werden als vorläufige Annahmen akzeptiert. Die Validierung am Originalsimulator bleibt offen.

Ergänze F-25 um folgende Anforderung für M11: Bei aktivierten Randwänden darf der Robi nach einer manuell verursachten Überlappung das Spielfeld nicht durch die Randwand verlassen. Vorerst keine weitere Änderung des Kollisionsalgorithmus.

Überprüfe vor dem Commit:

- Alle 477 Tests bestehen mit pytest und pytest .
- Die Integritätsprüfung des Prompt-Tagebuchs ist erfolgreich.
- Alle Mutationen wurden vollständig rückgängig gemacht.
- M5 ist im Implementierungsplan als abgeschlossen markiert.
- F-24 und F-26 sind als bearbeitet dokumentiert.
- F-25 bleibt mit seinen Einschränkungen dokumentiert.
- Die Sensorparameter sind konsistent in Requirements, RobotProfile, ADRs und offenen Fragen dokumentiert.
- Keine Referenzunterlagen oder temporären Dateien werden committet.

Erstelle anschliessend folgenden Git-Commit:

feat: implement M5 distance and floor sensor simulation

Pushe auf origin/main.

Beginne noch nicht mit M6. Zuerst erfolgt die unabhängige Codeprüfung von M5.
</pasted_content id="f97f">

```

### Ziel des Prompts

1. M5 vorläufig freigeben; Sensorkennlinien und -parameter als vorläufige
   Annahmen akzeptiert, Validierung offen.
2. F-25 um eine Anforderung für M11 ergänzen: Bei aktivierten Randwänden darf
   der Robi nach manueller Überlappung das Spielfeld nicht durch die Randwand
   verlassen. Keine Algorithmusänderung.
3. Prüfpunkte:
   - 477 Tests (`pytest` und `pytest .`), `--verify`
   - Mutationen rückgängig
   - M5 ✅; F-24/F-26 bearbeitet; F-25 dokumentiert
   - Sensorparameter konsistent in Requirements, RobotProfile, ADRs und
     offenen Fragen
   - keine Referenz- oder temporären Dateien
4. Commit „feat: implement M5 distance and floor sensor simulation“, Push.
   Kein M6.

### Umsetzung durch die KI

- **F-25 → ENV-12:**
  - neue Anforderung ENV-12 (E, Umsetzung in M11)
  - F-25-Zeile in `review_findings.md` ergänzt
  - `collision_model.md` §2.6 (Abschnitt „Anforderung für M11“ statt der
    vorherigen „nicht geplanten“ Massnahme)
  - M11-Zeile im Plan
- **ADR-09 ergänzt:** Sensorkennlinien als Profilfelder mit den V4.1-Werten
  (Distanz mm, 0–1000, ohne Treffer 1000, idealer Strahl; Boden weiss 100,
  schwarz 900, grün 700, Schwelle 400, Punktmessung, Farbtonregel) und der
  Validierung der Semantik. Vorher stand ADR-09 nur allgemein, die Werte
  fehlten dort.
- **Konsistenzprüfung per Skript** gegen das tatsächliche Profil
  (`ROBI_V4_1`): PAR-01…05, SEN-07/08, ADR-09, OQ-04, OQ-05, `architecture.md`
  §6 und die Erwähnung von OQ-16. Alle OK, nach Korrektur der Prüfung selbst
  (siehe Fehlerabschnitt).
- **Mutationen:** direkte Suche nach allen Mustern aus M1 bis M5 in
  9 Modulen; keine Muster, Originalzeilen vollständig, keine Rückstände.
- **Commit und Push:** siehe Nachtrag.

### Betroffene Dateien

- Dieser Prompt: `docs/requirements.md` (ENV-12), `docs/review_findings.md`,
  `docs/collision_model.md`, `docs/implementation_plan.md`,
  `docs/architecture_decisions.md` (ADR-09), `docs/prompt_diary.md`
- Commit zusätzlich der M5-Stand aus Prompt 019

### Tests und Testergebnisse

Umgebung: Linux x86_64, `.venv` Python 3.12.16, pytest 9.2.0.

- `pytest` → `477 passed, 1 warning`; `pytest .` → `477 passed, 1 warning`.
- **Nachtrag nach Commit und Push:** Commit `4a7b129` („feat: implement M5
  distance and floor sensor simulation“, 16 Dateien, +1138/−30). Vor dem Push:
  `origin/main` = `07eaaff`, ahead/behind `0 1`. Push:
  `07eaaff..4a7b129  main -> main`; danach `origin/main` = `HEAD` = `4a7b129`.
  Dieser Nachtrag ist erst im nächsten Commit enthalten.
- `--verify` → `OK`.
- Konsistenzprüfung: 11 von 11 Punkten OK (nach Korrektur), ENV-12
  vorhanden. Querverweise: keine undefinierten oder doppelten IDs.
- Prüfpunkte: M5 ✅; F-24 und F-26 „behoben“; F-25 „dokumentiert“ mit ENV-12
  und §2.6; Index 16 Dateien, keine verdächtigen.

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- **Falsch-negative Konsistenzprüfung:** Die Prüfung für PAR-03 suchte nach
  „idealer“, im Dokument steht korrekt „ideales Strahlmodell … kein
  Rauschen“. Gefehlt hatte also die Prüfung, nicht das Dokument. Mit dem
  korrekten Suchbegriff: OK.

### Korrekturen und Erkenntnisse

- Auch Prüfskripte können falsch sein. Ein „FEHL“ muss am Dokument
  nachgesehen werden, bevor das Dokument geändert wird.
- Eine Konsistenzprüfung gegen das ausführbare Profil statt gegen
  abgeschriebene Zahlen stellt sicher, dass Dokumente und Code dieselben
  Werte nennen.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 021 – Aufruf /dataviz ohne Auftrag (Rückfrage)

<!-- prompt-meta: {"number": 21, "sha256": "77b515fc3d7860b9c1119b3ac8de7fdf0111e2bcc899200a5e275030e40f15b9", "session": "76d48b68-e10e-4f64-afc2-e3a8fe85b2df", "recorded": "2026-12-05T15:51:44+01:00"} -->

**Datum und Uhrzeit:** 2026-12-05 15:51:44 +0100

### Originalprompt

```text
/dataviz
```

### Ziel des Prompts

Aufruf des Skills `/dataviz` (Anleitung für Datenvisualisierungen). Ein
konkreter Visualisierungsauftrag (Daten, Zweck, Ausgabeform) wurde nicht
genannt. Der erfasste Originalprompt ist der Skill-Text, den der Hook als
Benutzerprompt aufgezeichnet hat.

### Umsetzung durch die KI

- Keine Visualisierung erstellt, weil Ziel und Daten unklar sind. Gemäss
  `CLAUDE.md` werden ungeklärte Anforderungen nicht eigenmächtig festgelegt.
- Rückfrage an den Benutzer mit Vorschlägen aus vorhandenen Projektdaten:
  - Testanzahl pro Meilenstein (70 → 146 → 240 → 337 → 408 → 477)
  - Performance-Messwerte aus `collision_model.md` §5
  - Mutationsproben pro Meilenstein
- **Tatsächlicher Ablauf (nachgetragen in Prompt 024):** Die Rückfrage wurde
  als Auswahldialog (`AskUserQuestion`) mit vier Optionen gestellt
  (Testanzahl je Meilenstein, Performance-Messwerte, Mutationsproben, etwas
  anderes). Der Benutzer hat den Dialog **abgelehnt** („The user doesn't want
  to proceed with this tool use“), die Anfrage wurde unterbrochen. Es wurde
  **keine** Visualisierung erstellt und keine Datei ausser diesem Eintrag
  geändert. Der nächste Prompt (022) bezog sich nicht auf `/dataviz`, sondern
  setzte mit der M5-Freigabe und M6 fort.

### Betroffene Dateien

- `docs/prompt_diary.md` (Eintrag 021). Kein Code geändert.

### Tests und Testergebnisse

Keine (keine Umsetzung).

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

Keine.

### Korrekturen und Erkenntnisse

- Der Hook erfasst bei Skill-Aufrufen den expandierten Skill-Text als
  Originalprompt. Das ist korrekt erfasst (unverändert), aber umfangreich.
- Eine Rückfrage per Auswahldialog kann abgelehnt werden; danach wird nicht
  eigenmächtig weitergearbeitet, sondern auf den nächsten Prompt gewartet.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 022 – Findings F-27/F-28, M6 Simulation-Fassade und Headless-Demo

<!-- prompt-meta: {"number": 22, "sha256": "12b3debb8c595fd193c1bb9d6571f68c87a453ddd84afc9aaafab006c242dd0f", "session": "76d48b68-e10e-4f64-afc2-e3a8fe85b2df", "recorded": "2026-12-05T15:54:35+01:00"} -->

**Datum und Uhrzeit:** 2026-12-05 15:54:35 +0100

### Originalprompt

```text


<pasted_content id="f97f">
M5 wurde unabhängig anhand des GitHub-Commits 4a7b129 überprüft und wird freigegeben.

Dokumentiere folgende zusätzliche Review-Findings und überprüfe sie kritisch:

- F-27: Farb-Overrides in FloorCharacteristic können die Anforderungen SEN-07 und SEN-08 verletzen. Beispielsweise kann für eine grüne Bodenmarkierung ein Wert unter 400 definiert werden. Stelle sicher, dass Overrides die festgelegte Hell-Dunkel-Semantik für Weiss, Schwarz und Grün nicht verletzen. Ergänze Regressionstests.
- F-28: max_range und values_per_meter werden einzeln auf endliche Werte geprüft. Ihr Produkt kann trotzdem unendlich werden und in no_hit_value einen OverflowError verursachen. Ergänze die notwendige Validierung und einen Regressionstest.

Beginne anschliessend mit M6 gemäss implementation_plan.md, problem_decomposition.md und dem Schnittstellenvertrag in architecture.md §3.1.

**Implementiere model/simulation.py als zentrale Fassade des Models.**

Die Simulation verwaltet:
- Aktuelle Szene.
- Ursprüngliche Szene für Reset.
- RobotProfile.
- RobotState.
- Simulationszeit.
- Pause-Status.
- TCP-Verbindungsstatus.

Implementiere die vorgesehenen Funktionen für:
- Simulationsschritte.
- Motorbefehle.
- Sensorabfragen.
- Pattern-LEDs.
- Szenenbearbeitung.
- Laden und Zurücksetzen einer Szene.
- Pause und Fortsetzen.
- Verbindungsstatus.
- Snapshots.

**Verhaltensregeln:**

- Verwende ausschliesslich die bestehenden Model-Funktionen für Kinematik, Kollisionsberechnung, Encoder und Sensoren.
- Vermeide doppelte Business-Logik.
- Die Simulationszeit wird ausschliesslich über dt fortgeschrieben, nicht über eine Systemuhr.
- Bei einer mechanisch blockierten Bewegung läuft die Simulationszeit weiter.
- Während einer Pause bleiben Pose, Encoder und Simulationszeit unverändert.
- Sensorabfragen und Szenenbearbeitungen funktionieren weiterhin während der Pause.
- Motorbefehle können während einer Pause entgegengenommen werden.
- Beim manuellen Verschieben oder Drehen des Robi ändern sich die Encoder nicht.
- Die reservierte ID robot ermöglicht das Verschieben und Drehen des Roboters, aber nicht dessen Entfernen.
- Beim Trennen eines TCP-Clients werden die Motoren gestoppt.
- Ein Reset stellt den ursprünglichen Szenenzustand, die Startpose, Motorbefehle, Encoder, LEDs und die Simulationszeit wieder her.
- Der tatsächliche TCP-Verbindungsstatus bleibt bei Reset und Szenenwechsel erhalten.
- Ungültige Aktionen dürfen keine teilweise veränderten Zustände hinterlassen.

**Snapshots:**

- Definiere unveränderliche Snapshot-Datenstrukturen.
- Orientiere dich am späteren WebSocket-Vertrag in architecture.md §3.3.
- Enthalten sein sollen insbesondere Pose, Motor-Sollwerte, Encoder, LEDs, Sensorwerte, Sensorpositionen, Roboterkontur, Szene, Simulationszeit und Status.
- Bereite die Sensorstrahlen bzw. tatsächlichen geometrischen Trefferpunkte für die spätere Visualisierung vor. Leite Trefferpunkte nicht aus gerundeten Sensorwerten ab.
- Vermeide doppelte Sensorberechnungen innerhalb desselben Snapshots.
- Ein bereits erstellter Snapshot darf sich durch spätere Simulationsschritte nicht verändern.
- JSON-Serialisierung, TCP-Port, Peer-Adresse und Transportlogik gehören nicht ins Model. Diese Informationen ergänzt später der Controller.
- Die Snapshot-Erstellung darf keine Seiteneffekte verursachen.

**Headless Demo:**

Erstelle ein einfaches Demo-Skript, welches ohne Webserver und ohne TCP-Verbindung ausgeführt werden kann.

Das Skript soll:
1. Eine geeignete Szene mit einer Wand laden.
2. Den Robi vorwärtsfahren lassen.
3. Pose, Simulationszeit, Sensorwerte und Encoder regelmässig ausgeben.
4. Den Robi sichtbar anhand der ausgegebenen Werte an der Wand stoppen lassen.
5. Rückwärtsfahren demonstrieren.
6. Die Simulation zurücksetzen.

Dokumentiere den Aufruf im README.

**Tests:**

- Mehrschritt-Simulation mit bekannten Ergebnissen.
- Freie Fahrt und Kollision.
- Sensorwerte vor, während und nach einer Bewegung.
- Hindernis entfernen und weiterfahren.
- Pause und Fortsetzen.
- Motorbefehle während Pause.
- Robi manuell verschieben und drehen.
- Unveränderte Encoder bei manueller Positionierung.
- Reset und Szenenwechsel.
- Verbindungsstatus bei Reset.
- Motorstopp beim Trennen.
- Unveränderlichkeit früherer Snapshots.
- Konsistenz der Snapshot-Daten.
- Ungültige Aktionen ohne teilweise Zustandsänderung.
- Deterministische Ergebnisse bei gleicher Befehlsfolge und gleichen Zeitschritten.

Stelle vor der Implementierung die Teilprobleme, Datenstrukturen und Funktionssignaturen kurz vor.

Implementiere anschliessend bottom-up gemäss CLAUDE.md mit Doctests und ergänzenden Unit-Tests.

Führe sämtliche Tests mit pytest und pytest . aus. Führe auch das Headless-Demo tatsächlich aus und dokumentiere die Ergebnisse im Prompt-Tagebuch.

Keine Performance-Optimierungen ohne nachgewiesenen Bedarf.

Beginne noch nicht mit M7a oder M7b. Erstelle keinen Commit und verändere Webserver, Controller und View nicht.
</pasted_content id="f97f">

```

### Ziel des Prompts

M5 freigegeben (Commit `4a7b129`). F-27 (Overrides verletzen Semantik) und
F-28 (Produkt-Overflow) beheben. M6 umsetzen: `model/simulation.py` als
Fassade mit Snapshots, Headless-Demo, Tests. Kein M7, kein Commit, Webserver
unverändert.

### Umsetzung durch die KI

- **F-27/F-28** am Code bestätigt (`#2ecc71 → 300` akzeptiert;
  `OverflowError` bei `1e200 · 1e200`). Behoben: `_check_override_semantics`
  bzw. Prüfung, dass das Produkt endlich ist. Regressionstests; Gegenprobe
  gegen `4a7b129`: `8 failed, 1 passed`.
- **Vorarbeiten:** `check_time_step` öffentlich, `RobotProfile.wheel_outlines()`,
  `sensors.sense()` mit `SensorReading` als einziger Rechenweg
  (`read_all_sensors` darauf zurückgeführt).
- **`simulation.py`:** `Simulation`, `Snapshot`, `RobotSnapshot`; Verhalten wie
  vorgegeben. Pause bleibt bei Reset erhalten (Festlegung der KI, dokumentiert).
- **Demo** `examples/headless_demo.py`, im README dokumentiert, Integrationstest.
- **Dokumente:** `architecture.md` §3.1/§3.3, `problem_decomposition.md` 1.7,
  `implementation_plan.md` (M6 ✅), README, `review_findings.md` (F-27/F-28).

### Betroffene Dateien

- Neu: `src/robiemu/model/simulation.py`, `examples/headless_demo.py`,
  `tests/unit/test_simulation.py`, `tests/integration/test_headless_demo.py`
- Geändert: `characteristics.py`, `kinematics.py`, `robot.py`, `sensors.py`,
  `tests/unit/test_sensors.py`, Dokumente

### Tests und Testergebnisse

Umgebung: Linux x86_64, `.venv` Python 3.12.16.

- `pytest` und `pytest .`: je `560 passed, 1 warning`. `--verify` → `OK`.
- **Demo tatsächlich ausgeführt:** Start x = 0.3000, vorne 580; Kontakt
  ab t = 6 s bei x = 0.8498 (vorne 30, Encoder 1421, Zeit läuft weiter);
  rückwärts bis x = 0.5566; nach Reset wieder x = 0.3000, Encoder 0.
  „Stopp an der Wand bei x = 0.8498 m (erwartet 0.8498 m)“. Bodensensoren 700
  über dem grünen Streifen (t = 3 s und 11 s).
- **Mutationsprobe M6:** SM1–SM8 alle erkannt (1–4 failed). SM6 musste mit
  eindeutigem Anker wiederholt werden (siehe Fehler).

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- Zwei falsche Doctest-Erwartungen (Kontakt auf 9 Stellen statt ± EPS;
  Snapshot-Beispiel in der Spielfeldecke überlappt die Randwände).
- **Wertlose Zusicherung** `assert … or True` im eigenen Pause-Test; ersetzt.
- SM6-Mutation zunächst nicht eingebaut (Muster doppelt); das „66 passed“
  war deshalb kein Befund. Mit eindeutigem Anker: `3 failed`.

### Korrekturen und Erkenntnisse

- Ein einziger Rechenweg für Sensoren (`sense`) verhindert Abweichungen
  zwischen Werten und Trefferpunkten.
- Mutationsergebnisse nur werten, wenn die Mutation nachweislich eingebaut
  wurde.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 023 – Webserver starten (läuft bereits)

<!-- prompt-meta: {"number": 23, "sha256": "2068c666be9e31864df2f5ddf36cc297ce59abbee8fa76331eac7d985b0f099e", "session": "76d48b68-e10e-4f64-afc2-e3a8fe85b2df", "recorded": "2026-12-05T16:07:59+01:00"} -->

**Datum und Uhrzeit:** 2026-12-05 16:07:59 +0100

### Originalprompt

```text
start webserver
```

### Ziel des Prompts

Die Webapp lokal starten.

### Umsetzung durch die KI

- Port 8000 antwortet mit `200`; der Prozess `.venv/bin/python -m robiemu`
  (PID 333276) läuft seit Prompt 012. Kein zweiter Start (Portkonflikt) und
  kein Neustart nötig: Der Web-Code ist seit M0 unverändert, seither wurde nur
  Model-Code geändert.
- Die Oberfläche zeigt weiterhin die M0-Startseite. Die Simulation ist im
  Browser erst ab M9 sichtbar.
- Dieser Prompt und Prompt 024 wurden zusammen gesendet und gemeinsam
  bearbeitet.

### Betroffene Dateien

- `docs/prompt_diary.md` (Eintrag 023). Kein Code geändert.

### Tests und Testergebnisse

- `GET http://127.0.0.1:8000/` → `200`.

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

Keine.

### Korrekturen und Erkenntnisse

Keine.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 024 – M6-Freigabe: Pause-Semantik, Eintrag 021, Prüfungen, Commit und Push

<!-- prompt-meta: {"number": 24, "sha256": "50f5172c6c75595500903db77c7ed9ca72cde1477c7ba94d6be5089de913746c", "session": "76d48b68-e10e-4f64-afc2-e3a8fe85b2df", "recorded": "2026-12-06T10:13:44+01:00"} -->

**Datum und Uhrzeit:** 2026-12-06 10:13:44 +0100

### Originalprompt

```text


<pasted_content id="f97f">
M6 wird auf Basis der vorliegenden Ergebnisse vorläufig freigegeben.

Deine zusätzliche Designentscheidung, den Pause-Status bei Reset und Szenenwechsel beizubehalten, wird akzeptiert.

Der Pause-Status ist unabhängig vom Simulationszustand und wird ausschliesslich bewusst durch den Benutzer verändert. Reset und Szenenwechsel setzen weiterhin Motoren, Encoder, LEDs, Pose und Simulationszeit zurück. Der Pause-Status und der tatsächliche TCP-Verbindungsstatus bleiben erhalten.

Überprüfe, dass diese Semantik dokumentiert und getestet ist.

Vervollständige den Eintrag 021 im Prompt-Tagebuch bezüglich der abgebrochenen Rückfrage zu /dataviz. Dokumentiere ausschliesslich den tatsächlichen Ablauf.

Überprüfe vor dem Commit:

- Alle 560 Tests bestehen mit pytest und pytest .
- Die Integritätsprüfung des Prompt-Tagebuchs ist erfolgreich.
- Alle Mutationen wurden vollständig rückgängig gemacht.
- M6 ist im Implementierungsplan als abgeschlossen markiert.
- F-27 und F-28 sind als behoben dokumentiert.
- Die Snapshots sind vollständig unveränderlich.
- Die Sensorwerte und geometrischen Trefferpunkte werden konsistent berechnet.
- Das Headless-Demo ist im README dokumentiert und weiterhin ausführbar.
- Keine Referenzunterlagen oder temporären Dateien werden committet.

Erstelle anschliessend folgenden Git-Commit:

feat: implement M6 simulation facade and headless demo

Pushe auf origin/main.

Beginne noch nicht mit M7a oder M7b. Zuerst erfolgt die unabhängige Codeprüfung von M6.
</pasted_content id="f97f">

```

### Ziel des Prompts

1. M6 vorläufig freigeben. Pause-Semantik akzeptiert: Der Pause-Status ist
   unabhängig vom Simulationszustand und wird nur bewusst durch den Benutzer
   geändert. Reset und Szenenwechsel setzen Motoren, Encoder, LEDs, Pose und
   Zeit zurück; Pause- und tatsächlicher Verbindungsstatus bleiben. Prüfen,
   dass das dokumentiert und getestet ist.
2. Eintrag 021 (abgebrochene `/dataviz`-Rückfrage) mit dem tatsächlichen
   Ablauf vervollständigen.
3. Prüfpunkte:
   - 560 Tests, `--verify`
   - Mutationen rückgängig
   - M6 ✅; F-27/F-28 behoben
   - Snapshots unveränderlich; Sensorwerte und Trefferpunkte konsistent
   - Demo im README und lauffähig
   - keine Referenz- oder temporären Dateien
4. Commit „feat: implement M6 simulation facade and headless demo“, Push.
   Kein M7a/M7b.

### Umsetzung durch die KI

- **Pause-Semantik:**
  - Zuweisungen an `_paused` gibt es nur im Konstruktor und in
    `set_paused` (`grep`).
  - Reset war bereits getestet (`test_reset_restores_everything_except_connection_and_pause`).
    Beim **Szenenwechsel** fehlte die Pause-Prüfung. Ergänzt im
    bestehenden `test_load_scene_switches_and_resets`, ohne neuen Test, damit
    die Zahl von 560 Tests stimmt.
  - Gegenprobe: Eine temporäre Mutation („`load_scene` setzt die Pause
    zurück“) ergibt `1 failed`. Das Original ist wiederhergestellt.
  - Dokumentation präzisiert im Modul-Docstring von `simulation.py` und in
    `architecture.md` §3.1, mit Verweis auf beide Tests.
- **Eintrag 021:** tatsächlichen Ablauf nachgetragen (Auswahldialog mit vier
  Optionen vom Benutzer abgelehnt, keine Visualisierung erstellt, Prompt 022
  setzte mit M5/M6 fort).
- **Unveränderlichkeit strukturell geprüft:** rekursiv über alle Felder eines
  Snapshots nach einer Simulation. Jede Dataclass ist `frozen`, es gibt keine
  `list`/`dict`/`set`. Ergebnis: veränderliche Teile = keine.
- **Konsistenz geprüft:** 500 Zufallsposen in der Beispielszene. Die
  Snapshot-Werte stimmen mit `sensor_values()` und `read_all_sensors()`
  überein. Für alle 2873 Treffer gilt: |hit − origin| = distance,
  Wert = round(distance · 1000), Treffer liegt auf einem Hindernisrand.
  Abweichungen = 0.
- **Mutationsrückstände:** direkte Suche in 9 Modulen. Zwei Treffer in
  `simulation.py` waren **falsch positiv** (legitime Initialisierung im
  Konstruktor, Zeilen 142/143). Die spezifischen Mutantenkontexte (im `reset`
  bzw. nach `self.reset()`) sind nicht vorhanden.
- **Commit und Push:** siehe Nachtrag.

### Betroffene Dateien

- Dieser Prompt: `src/robiemu/model/simulation.py` (nur Docstring),
  `tests/unit/test_simulation.py` (erweiterte Zusicherung),
  `docs/architecture.md`, `docs/prompt_diary.md` (Einträge 021, 023, 024)
- Commit zusätzlich der M6-Stand aus Prompt 022

### Tests und Testergebnisse

Umgebung: Linux x86_64, `.venv` Python 3.12.16, pytest 9.2.0.

- Reset- und Szenenwechsel-Tests: `2 passed`. Gegenprobe Pause:
  `1 failed` (erwartet).
- `pytest` → `560 passed, 1 warning`; `pytest .` → `560 passed, 1 warning`.
- **Nachtrag nach Commit und Push:** Commit `90eff89` („feat: implement M6
  simulation facade and headless demo“, 15 Dateien, +1519/−56). Vor dem Push:
  `origin/main` = `4a7b129`, ahead/behind `0 1`. Push:
  `4a7b129..90eff89  main -> main`; danach `origin/main` = `HEAD` = `90eff89`.
  Dieser Nachtrag ist erst im nächsten Commit enthalten.
- `--verify` → `OK`.
- Demo erneut ausgeführt: „Stopp an der Wand bei x = 0.8498 m (erwartet
  0.8498 m)“, nach Reset x = 0.3000, Encoder 0.
- M6 ✅, F-27/F-28 „behoben (M6, Prompt 022)“, Demo im README; Index 15
  Dateien, keine verdächtigen.

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- Die Rückstandsprüfung meldete zwei Muster, die zu allgemein formuliert
  waren und auch legitimen Code treffen. Erst die Kontextprüfung zeigte,
  dass sie falsch positiv waren. Code wurde deswegen nicht geändert.

### Korrekturen und Erkenntnisse

- Suchmuster für Mutationsrückstände müssen den Kontext der Mutation
  enthalten, nicht nur die eingefügte Zeile.
- Eine strukturelle Prüfung (rekursiv über alle Felder) belegt die
  Unveränderlichkeit stärker als ein einzelner Beispieltest.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 025 – Findings F-29–F-31, M7a Befehlsschicht, M7b TCP-Protokoll

<!-- prompt-meta: {"number": 25, "sha256": "da5009acc2a3cdabf087236bd06d7e3af30dce6b1551ce4a4482c33511a23eac", "session": "76d48b68-e10e-4f64-afc2-e3a8fe85b2df", "recorded": "2026-12-06T10:35:01+01:00"} -->

**Datum und Uhrzeit:** 2026-12-06 10:35:01 +0100

### Originalprompt

```text


<pasted_content id="f97f">
M6 wurde unabhängig anhand des GitHub-Commits 90eff89 überprüft und wird freigegeben.

Dokumentiere folgende zusätzliche Review-Findings für M9:

- F-29: move_object() und rotate_object() akzeptieren durch float() auch boolesche Werte und numerische Zeichenketten. Strikte Typvalidierung an der Schnittstelle ergänzen.
- F-30: Die tiefe Unveränderlichkeit von Snapshots setzt unveränderliche Szenendaten voraus. Prüfe insbesondere programmatisch erzeugte Szenen mit Listen statt Tupeln.
- F-31: Befindet sich ein Sensor innerhalb eines Hindernisses, entspricht der geometrische Trefferpunkt dem Sensorursprung und nicht dem Hindernisrand. Diese Ausnahmesemantik für die Visualisierung dokumentieren.

Beginne anschliessend mit M7a und danach M7b gemäss implementation_plan.md, problem_decomposition.md, robi_api.md und test_strategy.md.

Bearbeite beide Teilmeilensteine nacheinander und überprüfe jeweils die Abnahmekriterien.

**M7a – Gemeinsame Befehlsschicht**

Implementiere controller/commands.py.

Definiere unveränderliche Command-Datentypen für:
- Drive
- Turn
- SetLeftDriveSpeed
- SetRightDriveSpeed
- Stop
- GetSensorValues
- SetPatternLED

Implementiere execute(command, simulation).

Vorgaben:
- Jeder Command delegiert an die entsprechende Methode der Simulation-Fassade.
- Keine doppelte Business-Logik.
- Keine Netzwerkkommunikation.
- Keine Abhängigkeit von FastAPI, WebSocket oder asyncio.
- Motor- und LED-Befehle liefern None.
- Sensorabfragen liefern die aktuellen Sensorwerte.
- Ungültige Commands verändern den Simulationszustand nicht.
- Die gemeinsame Befehlsschicht muss später sowohl vom TCP Controller als auch vom Web Controller verwendbar sein.

Behebe F-22:
- LED-Indizes müssen echte Ganzzahlen sein, keine booleschen Werte.
- Zeilenbereich 0–3, Spaltenbereich 0–2.
- Der interne LED-Schaltzustand muss bool sein.
- Die Umwandlung externer LED-Parameter erfolgt im Controller.
- Ergänze Regressionstests.

Teste jeden Command mit einer echten Simulation und überprüfe die Zustandsänderungen und Rückgabewerte.

**M7b – TCP-Protokoll**

Implementiere controller/tcp/protocol.py.

Verwende den bereits dokumentierten und validierten Referenzentwurf in architecture.md §3.2.1 als Grundlage.

Implementiere:
- split_lines()
- parse_request()
- format_response()
- ProtocolError
- LineTooLongError

Folgende Entscheidungen werden festgelegt:

W-04:
Unbekannte und fehlerhafte Requests führen zu ProtocolError. Der spätere TCP-Server beantwortet diese mit genau einer leeren Antwortzeile und protokolliert den Fehler. Keine Zustandsänderung.

W-05 und OQ-11:
setPatternLED akzeptiert True/False unabhängig von der Gross-/Kleinschreibung sowie Ganzzahlen. 0 bedeutet aus, jede andere Ganzzahl bedeutet vorläufig an. Die tatsächliche Farbkodierung bleibt offen.

OQ-12:
- Zusätzliche Leerzeichen werden toleriert.
- Geschwindigkeitswerte wie 50.0 werden akzeptiert.
- Dezimale Geschwindigkeitswerte werden konsistent zur vorhandenen Rundungslogik in model.robot behandelt.
- Keine zweite Geschwindigkeitsbegrenzung oder abweichende Rundungslogik im Parser.
- LED-Indizes müssen ganzzahlig sein.
- Fehlende, zusätzliche oder ungültige Parameter ergeben ProtocolError.
- NaN, Infinity und nicht darstellbare Zahlen werden abgelehnt.

OQ-13:
Befehlsnamen werden case-insensitiv akzeptiert.

OQ-28:
Die maximale Request-Zeilenlänge beträgt 1024 Bytes ohne Zeilenende, gemäss ADR-16. Bei Überschreitung entsteht LineTooLongError. Der spätere TCP-Server schliesst die Verbindung, verwirft den Puffer, protokolliert den Fehler und stoppt die Motoren.

Die Netzwerkreaktionen auf ProtocolError und LineTooLongError werden erst in M8 umgesetzt.

**Zeilentrennung**

Berücksichtige:
- CR, LF und CRLF.
- CRLF über Paketgrenzen verteilt.
- Mehrere Requests in einem Paket.
- Fragmentierte Requests.
- Leere Zeilen und reine Leerraum-Zeilen.
- UTF-8-Mehrbytezeichen über Paketgrenzen.
- Ungültiges UTF-8 mit Ersatzzeichen.
- Maximale Zeilenlänge für vollständige und unvollständige Zeilen.
- Exakte Einhaltung der Antwortreihenfolge bei gültigen Requests.

**Antwortformat**

- None ergibt genau eine leere CRLF-Zeile.
- Sensorwerte ergeben durch Leerzeichen getrennte Ganzzahlen, abgeschlossen mit CRLF.
- Keine Debug-Ausgaben oder Fehlermeldungen innerhalb der regulären Sensorantworten.

**Tests**

- Alle Befehle aus robi_api.md.
- Sämtliche Fälle aus test_strategy.md §4.1.
- Gross-/Kleinschreibung.
- Negative und dezimale Geschwindigkeitswerte.
- Ungültige Zahlen und Datentypen.
- Fehlende und zusätzliche Parameter.
- LED-Grenzfälle.
- Unbekannte Befehle.
- Zeilenlängen von 1023, 1024 und 1025 Bytes.
- Eigenschaftstests mit zufälligen Paketaufteilungen gültiger Request-Ströme.
- Byteweise Fragmentierung.
- Vollständiger logischer Ablauf split_lines → parse_request → execute → format_response mit echter Simulation, aber ohne Netzwerk.

Dokumentiere, wie die Ausnahme bei überlangen Requests gegenüber der Regel „genau eine Antwort pro Request“ behandelt wird. Berücksichtige insbesondere den Fall, dass gültige und überlange Requests im selben Datenblock eintreffen.

Aktualisiere die betroffenen Requirements, ADRs, offenen Fragen und Protokolldokumente. Unterscheide zwischen festgelegtem Emulatorverhalten und noch nicht bestätigtem Verhalten des Original-Robi.

Stelle vor der Implementierung die Teilprobleme, Command-Datentypen und Funktionssignaturen kurz vor.

Implementiere bottom-up gemäss CLAUDE.md mit Doctests und ergänzenden Unit-Tests.

Führe nach M7a und M7b alle Tests aus. Überprüfe ebenfalls die Integrität des Prompt-Tagebuchs und dokumentiere die tatsächlichen Ergebnisse, Fehler und Erkenntnisse.

Beginne noch nicht mit M8. Implementiere keinen TCP-Server, verändere den bestehenden Webserver und die View nicht und erstelle noch keinen Commit.
</pasted_content id="f97f">

```

### Ziel des Prompts

1. M6 ist freigegeben (Commit `90eff89`). Findings F-29 (Typen
   `move_object`/`rotate_object`), F-30 (Szenen mit Listen) und F-31 (Sensor
   im Hindernis) für M9 dokumentieren.
2. **M7a:** `controller/commands.py` mit unveränderlichen Commands und
   `execute`. F-22 beheben (LED-Indizes ohne `bool`, Zustand `bool`).
3. **M7b:** `controller/tcp/protocol.py` (`split_lines`, `parse_request`,
   `format_response`, `ProtocolError`, `LineTooLongError`). Festgelegt:
   W-04, W-05/OQ-11, OQ-12, OQ-13, OQ-28. Dokumentieren, wie überlange
   Requests gegenüber „eine Antwort pro Request“ behandelt werden.
4. Requirements, ADRs, offene Fragen und Protokolldokumente aktualisieren
   (Emulator festgelegt vs. Original-Robi unbestätigt). Kein M8, kein Server,
   Webserver/View unverändert, kein Commit.

### Umsetzung durch die KI

**Findings am Code geprüft:**
- **F-29:** `move_object('robot', True, '0.5')` → Pose (1.0, 0.5).
- **F-30:** ernster als erwartet. Eine mit Liste erzeugte Szene landet als
  Liste im Snapshot; `append` von aussen ändert einen **früheren** Snapshot.
- **F-31:** bestätigt (beabsichtigt).
- F-29 und F-30 → M9. F-31 jetzt dokumentiert (`architecture.md` §3.1,
  Docstring `SensorReading`).

**Entwurf** vor der Implementierung vorgestellt (Command-Tabelle,
Signaturen). **Neu gegenüber dem Referenzentwurf:**
`LineTooLongError.complete_lines`, damit gültige Requests vor einer überlangen
Zeile in Reihenfolge beantwortet werden können.

**M7a:**
- F-22 im Model behoben: neue Funktion `robot.check_led_position` (einzige
  Stelle der Regel), `on` muss `bool` sein.
- `commands.py`: 7 Command-Typen (frozen), `execute` per `match`
  (unbekannter Typ → `TypeError`).
- Tests: `test_commands.py` (27) mit echter Simulation.

**M7b:** `protocol.py` mit:
- strikter Dezimalzahl-Regex (lehnt `nan`, `inf`, `1e400`, `1_0`, `0x10` ab)
- Ganzzahl-Regex für LED-Indizes und Bereichsprüfung über
  `check_led_position`
- LED-Zustand `true`/`false` in beliebiger Schreibweise oder Ganzzahl
  (0 = aus)
- case-insensitiven Befehlsnamen und exakter Parameteranzahl

Tests: `test_protocol.py` (90) mit allen API-Requests, §4.1-Fällen,
Längen 1023/1024/1025 (vollständig und Rest, Bytes statt Zeichen),
Vorgängerzeilen bei Überlänge, 1000 zufälligen Paketaufteilungen,
byteweiser Fragmentierung und vollständigem Ablauf mit echter Simulation.

**Dokumente:**
- `requirements.md`: COM-08, COM-14, neu COM-15/COM-16, LED-02
- `open_questions.md`: W-04, W-05, OQ-11 teilweise, OQ-12, OQ-13, OQ-28
- ADR-16 festgelegt (mit Überlängen-Regel), ADR-06 umgesetzt
- `architecture.md` §3.2.1 (Verweis auf Implementierung statt Codekopie,
  Überlängen-Regel) und §3.1 (F-31)
- `robi_api.md` §3.4: Tabelle Emulator vs. Original-Robi
- `problem_decomposition.md`, `implementation_plan.md` (M7a ✅, M7b ✅)
- `review_findings.md`: F-22 behoben, F-29 bis F-31

### Betroffene Dateien

- Neu: `src/robiemu/controller/commands.py`,
  `src/robiemu/controller/tcp/protocol.py`, `tests/unit/test_commands.py`,
  `tests/unit/test_protocol.py`
- Geändert: `src/robiemu/model/robot.py` (F-22),
  `src/robiemu/model/sensors.py` (nur Docstring F-31),
  `tests/unit/test_kinematics.py` (F-22-Tests)
- Dokumente: `docs/requirements.md`, `docs/open_questions.md`,
  `docs/architecture_decisions.md`, `docs/architecture.md`, `docs/robi_api.md`,
  `docs/problem_decomposition.md`, `docs/implementation_plan.md`,
  `docs/review_findings.md`, `docs/prompt_diary.md`
- **Nicht** geändert: Webserver (`controller/web`), View, App, Konfiguration;
  kein TCP-Server.

### Tests und Testergebnisse

Umgebung: Linux x86_64, `.venv` Python 3.12.16, pytest 9.2.0.

- **F-22:** `98 passed`; Gegenprobe gegen `90eff89`: `6 failed, 2 passed`
  (die zwei Bereichsprüfungen gab es schon).
- **Nach M7a:** Command-Tests `27 passed`. Gesamt: `pytest` und `pytest .`
  je `605 passed, 1 warning`.
- **M7b:** Doctests `65 passed` (Controller und Architektur), Unit-Tests
  `90 passed`.
- **Mutationsprobe M7a/M7b:** Jede Mutation wurde vor dem Lauf nachweislich
  eingebaut.

  | Mutation | Ergebnis |
  |----------|----------|
  | P1 case-sensitiv | 27 failed |
  | P2 Vorgängerzeilen verworfen | 2 failed |
  | P3 zweite Begrenzung im Parser | 1 failed |
  | P4 LED „0“ = an | 2 failed |
  | P5 leere Zeilen nicht verworfen | 13 failed |
  | P6 Restlänge nicht begrenzt | 4 failed |
  | P7 `turn` → `drive` | 3 failed |
  | P8 leere Antwort ohne CRLF | 5 failed |
  | P9 Zahlen nur über `float()` | 8 failed |

  Originale wiederhergestellt.
- **Nach M7b:** `pytest` und `pytest .` je `708 passed, 1 warning`.
  `--verify` → `OK`.
- `commands.py` und `protocol.py` importieren weder `asyncio` noch `socket`
  noch FastAPI.
- **Abnahme M7a** (jeder Command ruft die richtige Simulation-Methode auf) und
  **M7b** (alle Requests aus robi_api.md §3, Fehlerfälle, Fallliste §4.1,
  Eigenschaftstest grün, jeder nicht-leere Request ergibt genau eine Zeile):
  erfüllt. Ausnahme Überlänge: dokumentiert.

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- Keine fehlgeschlagenen Testläufe beim neuen Code.
- Bewusste Abweichung vom validierten Referenzentwurf aus Prompt 006: Er
  verwarf bei Überlänge auch die gültigen Zeilen davor. Das hätte die
  Antwortreihenfolge für gültige Requests im selben Datenblock verletzt.
  Gelöst mit `complete_lines`, getestet und als Mutation P2 abgesichert.

### Korrekturen und Erkenntnisse

- Eine Regel nur an einer Stelle: Die LED-Positionsprüfung liegt im Model,
  und Parser wie Model verwenden sie. Der Parser prüft nur die Syntax.
- Ein Python-`float()` akzeptiert mehr als das Protokoll (`1_0`, `nan`,
  `inf`). Eine explizite Syntaxprüfung per Regex ist nötig.
- Mutationsproben nur mit nachgewiesen eingebauter Mutation werten (Lehre
  aus M6, hier umgesetzt).

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 026 – Statusabfrage: aktueller Stand und letzte Implementierung

<!-- prompt-meta: {"number": 26, "sha256": "6a79101911e9fb324c98739ab883c16e150179cd13457aed1fe85d4d67017802", "session": "06c97029-8283-4a15-96b5-d817e9e7f4ee", "recorded": "2026-12-06T11:52:02+01:00"} -->

**Datum und Uhrzeit:** 2026-12-06 11:52:02 +0100

### Originalprompt

```text
was ist der aktuelle stand und was wurde als letztes implemtiert?
```

### Ziel des Prompts

Überblick über den aktuellen Projektstand und die zuletzt umgesetzte
Arbeit. Keine Implementierung.

### Umsetzung durch die KI

Nur gelesen und geprüft: `git log`, `git status`, `git diff --stat`, die
Meilensteintabelle in `implementation_plan.md` und Tagebucheintrag 025.
Ergebnis: M0 bis M6 sind committet (zuletzt `90eff89`, M6). M7a
(`controller/commands.py`) und M7b (`controller/tcp/protocol.py`) aus
Prompt 025 sind implementiert, aber noch nicht committet. Nächster Schritt
ist M8 (TCP-Server) oder M9.

### Betroffene Dateien

- `docs/prompt_diary.md` (nur dieser Eintrag)

### Tests und Testergebnisse

- `.venv/bin/python -m pytest -q` → `708 passed, 1 warning in 18.31s`
- `python3 .claude/hooks/prompt_diary.py --verify` → `OK`

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

Keine.

### Korrekturen und Erkenntnisse

Der Arbeitsstand von M7a/M7b liegt nur im Arbeitsverzeichnis und ist noch
nicht gesichert (kein Commit, Vorgabe aus Prompt 025).

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 027 – Prüfungen vor Commit M7a/M7b, Warnung untersucht, Commit und Push

<!-- prompt-meta: {"number": 27, "sha256": "169e382b4d4f4ee40cffa282e966850e10df82579d97b13b6cb817ffb2fd1619", "session": "06c97029-8283-4a15-96b5-d817e9e7f4ee", "recorded": "2026-12-06T11:57:35+01:00"} -->

**Datum und Uhrzeit:** 2026-12-06 11:57:35 +0100

### Originalprompt

```text


<pasted_content id="8880">
M7a und M7b werden auf Basis der vorliegenden Ergebnisse vorläufig freigegeben.

Überprüfe vor dem Commit:

- Alle 708 Tests bestehen mit pytest und pytest .
- Untersuche die gemeldete Warnung und dokumentiere deren Ursache.
- Die Integritätsprüfung des Prompt-Tagebuchs ist erfolgreich.
- Alle allfälligen Mutationen wurden vollständig rückgängig gemacht.
- M7a und M7b sind im Implementierungsplan als abgeschlossen markiert.
- F-22 ist als behoben dokumentiert.
- F-29 bis F-31 sind für M9 dokumentiert.
- Die Behandlung von gültigen Requests vor einer überlangen Zeile ist unabhängig von der Paketaufteilung.
- Requirements, ADR-16, robi_api.md und die offenen Fragen sind konsistent.
- Keine Referenzunterlagen oder temporären Dateien werden committet.

Erstelle anschliessend folgenden gemeinsamen Git-Commit für M7a und M7b:

feat: implement M7 shared command layer and TCP protocol

Pushe auf origin/main und teile mir den Commit-Hash mit.

Beginne noch nicht mit M8 oder M9. Zuerst erfolgt die unabhängige Codeprüfung von M7a und M7b.
</pasted_content id="8880">

```

### Ziel des Prompts

M7a/M7b sind vorläufig freigegeben. Vor dem gemeinsamen Commit
`feat: implement M7 shared command layer and TCP protocol` prüfen: Tests
(`pytest`, `pytest .`), Ursache der Warnung, Integrität des Tagebuchs,
rückgängig gemachte Mutationen, Plan- und Finding-Status, Unabhängigkeit der
Überlängen-Behandlung von der Paketaufteilung, Konsistenz der Dokumente und
keine Referenz- oder temporären Dateien. Danach Commit, Push auf
`origin/main`, Hash melden. Kein M8/M9.

### Umsetzung durch die KI

- **Tests:** `pytest` und `pytest .` ausgeführt (Ergebnisse unten).
- **Warnung untersucht:** `DeprecationWarning` aus `fastapi/telemetry/_api.py`
  (fastapi 0.165.1 importiert `opentelemetry._logs`, das in
  opentelemetry-api seit 1.46.0 als veraltet markiert ist; installiert ist
  1.46.1, Abhängigkeit von FastAPI). Sie tritt seit M0 auf (Tagebuch
  Prompt 007 ff.) und nur, wenn FastAPI importiert wird. Die M7-Tests allein
  laufen ohne sie. Ursache neu dauerhaft in `test_strategy.md` §2 dokumentiert;
  die Warnung wird bewusst nicht unterdrückt.
- **Mutationen:** Diff von `robot.py`, `sensors.py` und `test_kinematics.py`
  gegen `90eff89` durchgesehen, er enthält nur F-22 bzw. F-31. Keine Reste
  von Mutationen in `src`/`tests` gefunden.
- **Überlänge und Paketaufteilung:** Der bestehende Test prüfte nur feste
  Datenblöcke. Neuer Eigenschaftstest
  `test_valid_requests_before_overlong_line_independent_of_packet_split`
  (500 Zufallsströme mit überlanger Zeile, mit oder ohne Zeilenende, zufällige
  Schnitte, dazu ein byteweiser Fall). Die gelieferten Zeilen (Rückgaben plus
  `complete_lines`) sind immer genau die gültigen Requests davor.
  Mutationsprobe: `complete_lines` → `[]` (2 Stellen, per `grep` nachgewiesen)
  → `1 failed`. Das Original wurde aus der Sicherung wiederhergestellt,
  `cmp` ist identisch.
- **Konsistenz:** COM-08/14/15/16, LED-02, ADR-16, `robi_api.md` §3.4 und
  W-04/W-05/OQ-11/12/13/28 stimmen überein. Zwei veraltete Stellen korrigiert:
  `architecture.md` §3.2.1 („Vorschlag, OQ-28“ → festgelegt) und
  `test_strategy.md` §4.2 („⚑ OQ-28“ → geklärt, mit Überlängen-Regel). Die
  Unabhängigkeit von der Paketaufteilung ist in `architecture.md` §3.2.1 und
  ADR-16 ergänzt.
- **Status:** `implementation_plan.md` M7a ✅/M7b ✅. `review_findings.md`:
  F-22 behoben, F-29/F-30 → M9, F-31 dokumentiert.
- **Dateien:** Nicht versioniert sind nur die vier neuen Code- und
  Testdateien. `references/`, `build/` und `*.egg-info` sind per
  `.gitignore` ausgeschlossen. Commit mit expliziten Pfaden.

### Betroffene Dateien

- `tests/unit/test_protocol.py` (neuer Eigenschaftstest)
- `docs/architecture.md`, `docs/architecture_decisions.md`,
  `docs/test_strategy.md`, `docs/prompt_diary.md`
- Commit zusätzlich: alle M7a/M7b-Dateien aus Prompt 025

### Tests und Testergebnisse

Umgebung: Linux x86_64, `.venv` Python 3.12.16, pytest 9.2.0.

- Vor den Änderungen: `pytest` → `708 passed, 1 warning in 19.03s`;
  `pytest .` → `708 passed, 1 warning in 19.47s`; `--verify` → `OK`.
- Neuer Test: `2 passed` (`-k overlong`). Mutation: `1 failed`.
- Nach den Änderungen: `pytest` → `709 passed, 1 warning in 18.87s`;
  `pytest .` → `709 passed, 1 warning in 19.18s`; `--verify` → `OK`.
- Ohne FastAPI (M7-Tests und Doctests): `138 passed` ohne Warnung.

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- Der erste Lauf der Mutationsprobe mit `-p no:doctest` lieferte keine
  Ausgabe (fehlgeschlagener Aufruf, kein Testergebnis). Er wurde nicht
  gewertet und ohne diese Option wiederholt.
- Die gewünschte Zahl „708 Tests“ ist durch den neuen Test auf 709 gestiegen.

### Korrekturen und Erkenntnisse

- Eine Aussage wie „unabhängig von der Paketaufteilung“ braucht einen
  Eigenschaftstest. Feste Beispiel-Datenblöcke genügen dafür nicht.
- Bekannte Warnungen gehören in die Projektdokumentation, nicht nur ins
  Tagebuch.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 028 – M8 TCP-Server, headless Runtime, Integrationstests und Performance-Messung

<!-- prompt-meta: {"number": 28, "sha256": "3634477594e34b765beafeefa083cc5aea97b669c5ae6334c6f3bbbfcb7eb7e3", "session": "06c97029-8283-4a15-96b5-d817e9e7f4ee", "recorded": "2026-12-06T12:05:33+01:00"} -->

**Datum und Uhrzeit:** 2026-12-06 12:05:33 +0100

### Originalprompt

```text


<pasted_content id="8880">
M7a und M7b wurden unabhängig anhand des GitHub-Commits dee522a9f8043815e37d04dad00df070e86b35aa überprüft und werden freigegeben.

Es wurden keine neuen blockierenden Findings festgestellt. Die FastAPI-Warnung bleibt dokumentiert und wird nicht unterdrückt.

Beginne mit M8 gemäss implementation_plan.md, problem_decomposition.md, architecture.md und test_strategy.md §4.2.

**Ziel**

Implementiere einen funktionsfähigen TCP-Server, über den die unveränderte Original-RobiAPI mit der Simulation kommunizieren kann.

**Implementierung**

Erstelle controller/tcp/server.py.

Verwende:
- asyncio.start_server
- controller/tcp/protocol.py
- controller/commands.py
- model/simulation.py

Keine doppelte Protokoll-, Befehls- oder Simulationslogik.

Der TCP-Server übernimmt ausschliesslich Netzwerkkommunikation, Sitzungsverwaltung, Request-Verarbeitung und Verbindungsstatus.

**Festlegungen zu den offenen Fragen**

OQ-08:
- Standardadresse 127.0.0.1.
- Standardport 3000.
- TCP-Port konfigurierbar.
- Port 0 für automatische Vergabe unterstützen.
- Der tatsächlich gebundene Port muss abfragbar sein.

OQ-14:
- Maximal ein TCP-Client gleichzeitig.
- Weitere Verbindungen sofort schliessen und protokollieren.
- Eine abgewiesene Verbindung darf weder den Verbindungsstatus noch die Motor-Sollwerte des bestehenden Clients verändern.
- Prüfung und Belegung der Sitzung ohne await dazwischen, gemäss R2.

OQ-15:
- Inaktivitäts-Timeout standardmässig 60 Sekunden, konfigurierbar.
- Definiere und dokumentiere eindeutig, wann der Inaktivitäts-Timer zurückgesetzt wird.
- Regulärer Disconnect, Verbindungsabbruch und Timeout führen zum Motorstopp.
- Der Verbindungsstatus wechselt auf idle.
- Nach dem Trennen muss sofort wieder eine neue Verbindung möglich sein.

**Request-Verarbeitung**

- Requests mit reader.read() entgegennehmen.
- split_lines() für die Fragmentierung verwenden.
- parse_request(), execute() und format_response() verwenden.
- Jeden nicht-leeren Request in der richtigen Reihenfolge beantworten.
- ProtocolError führt zu genau einer leeren Antwortzeile und einem Log-Eintrag.
- Fehlerhafte Requests verändern den Simulationszustand nicht.
- Bei LineTooLongError zuerst alle complete_lines beantworten.
- Die überlange Zeile und alle nachfolgenden Daten verwerfen.
- Anschliessend Motoren stoppen und Verbindung schliessen.
- Verbindungsabbrüche während des Lesens oder Schreibens robust behandeln.
- Keine unvollständigen Requests ausführen.
- Keine Debug-Ausgaben innerhalb der Protokollantworten.

**Nebenläufigkeit und Ressourcenverwaltung**

- Sämtliche Model-Zugriffe erfolgen synchron innerhalb derselben Event-Loop.
- Keine zusätzlichen Threads für die Simulation.
- Keine await-Aufrufe innerhalb zusammengehöriger Model-Zustandsänderungen.
- R2 und R4 aus architecture.md berücksichtigen.
- Nach spätestens 16 verarbeiteten Requests explizit mit asyncio.sleep(0) an andere Tasks abgeben. Der Wert ist vorläufig und anhand der Messungen zu beurteilen.
- Sende-Timeout vorläufig 1 Sekunde, konfigurierbar.
- Auch ein Client, der keine Antworten mehr liest, darf den Server nicht dauerhaft blockieren.
- Server und aktive Verbindungen müssen kontrolliert beendet werden können.
- Cleanup auch bei Cancellation und Exceptions sicherstellen.
- Ein verspäteter Cleanup einer alten Verbindung darf eine neue Verbindung nicht beeinflussen.
- Logging mit der Python-Standardbibliothek.

**Konfiguration**

Erweitere config.py um die notwendigen TCP-Einstellungen.

Die vorhandene HTTP-Konfiguration und der bestehende Webserver müssen weiterhin funktionieren.

Die endgültige Integration des TCP-Servers und der Simulationsschleife in den FastAPI-Lifespan erfolgt erst in M10.

Erstelle für M8 einen separat startbaren TCP-Server bzw. ein einfaches Headless-Startskript, welches eine Simulation mit 100 Hz betreibt. Verwende diese Laufzeitumgebung auch für die Integrationstests und Performance-Messungen.

Vermeide eine zweite dauerhafte Runtime-Architektur, die später mit M10 konkurriert.

**Integrationstests**

Führe die vollständige Fallliste aus test_strategy.md §4.2 aus.

Insbesondere:

- Verbindung mit der unveränderten Original-RobiAPI aus references/.
- Alle unterstützten API-Methoden tatsächlich aufrufen.
- getDistSensorValues liefert genau zehn Ganzzahlen.
- setPatternLED und setPatternLEDColor.
- Fragmentiertes CRLF ohne Antwortverschiebung.
- Byteweise fragmentierte Requests.
- Mehrere Requests in einem Datenblock.
- Leere Zeilen.
- Unbekannte und ungültige Requests.
- Überlange Requests, auch mit vorangehenden gültigen Requests.
- Überlange unvollständige Zeilen.
- Regulärer Disconnect.
- Abrupter Verbindungsabbruch.
- Motorstopp bei Disconnect, Timeout und Protokoll-Längenüberschreitung.
- Zweite Verbindung abweisen.
- Zwei gleichzeitige Verbindungsversuche.
- Erneute Verbindung nach Fehlern.
- Inaktivitäts-Timeout mit verkürztem Testwert.
- Langsamer oder nicht lesender Client.
- Kontrolliertes Herunterfahren ohne verbleibende Tasks oder offene Sockets.

Die synchrone Original-RobiAPI muss in einem separaten Prozess oder ausserhalb der Server-Event-Loop ausgeführt werden.

Verändere keine Original-Referenzdateien.

Falls Referenzen auf einem anderen System fehlen, müssen die entsprechenden Tests ausdrücklich als übersprungen erkennbar sein. Eine vollständige Kompatibilitätsabnahme darf nur nach tatsächlicher Ausführung mit der Original-RobiAPI gemeldet werden.

**Performance-Messungen**

Führe die Messungen gemäss NFR-02 und NFR-11 bei gleichzeitig laufender Simulation aus.

Abnahmekriterien:
- Median der TCP-Antwortzeit < 1 ms.
- p99 < 5 ms.

Miss mindestens:
- 5000 Motorbefehle.
- 5000 Sensorabfragen.
- Gepipelinte Requests.
- Freie und mechanisch blockierte Bewegung.
- Auswirkungen der TCP-Last auf die Simulationszeit.

Dokumentiere:
- Hardware, Betriebssystem und Python-Version.
- Szene und Anzahl Hindernisse.
- Anzahl Clients.
- Request-Anzahl und Request-Art.
- Testdauer.
- Median, p95, p99 und Maximum.
- Requests pro Sekunde.
- Simulationszeit gegenüber tatsächlicher Laufzeit.

Unterscheide klar zwischen der TCP-Performance-Abnahme in M8 und der späteren kombinierten TCP-, WebSocket- und Runtime-Abnahme in M10.

Falls die Anforderungen nicht erfüllt werden, dokumentiere die tatsächlichen Ergebnisse und analysiere die Ursache. Keine erfundenen oder geschätzten Messwerte als Resultate ausgeben.

**Manueller Funktionstest**

Erstelle eine kurze Anleitung im README, wie ich:
1. Den Headless-TCP-Server starte.
2. Die Original-RobiAPI verbinde.
3. Motorbefehle ausführe.
4. Sensorwerte abfrage.
5. Die Verbindung trenne.

**Vorgehen**

Stelle zuerst die Problemzerlegung, Klassen, Funktionssignaturen und den Lebenszyklus einer TCP-Sitzung vor.

Implementiere anschliessend bottom-up gemäss CLAUDE.md.

Ergänze Doctests für reine Business-Logik und Integrationstests für Netzwerkkommunikation und asynchrone Abläufe.

Aktualisiere Requirements, ADRs, offene Fragen und Implementierungsplan entsprechend den tatsächlichen Ergebnissen.

Führe sämtliche Tests mit pytest und pytest . sowie die Integritätsprüfung des Prompt-Tagebuchs aus.

Dokumentiere alle tatsächlichen Ergebnisse, Fehler, Mutationen und Erkenntnisse.

Beginne noch nicht mit M9 oder M10. Verändere die bestehende Weboberfläche nicht. Erstelle noch keinen Commit.
</pasted_content id="8880">

```

### Ziel des Prompts

M7a/M7b sind freigegeben. M8 umsetzen:
- `controller/tcp/server.py` mit `asyncio.start_server`, ohne doppelte
  Protokoll-, Befehls- oder Simulationslogik.
- Festlegungen: OQ-08 (127.0.0.1:3000, Port 0, Port abfragbar), OQ-14 (ein
  Client, weitere sofort schliessen, R2), OQ-15 (Timeout 60 s, Reset-Regel
  definieren, Motorstopp und `idle`, sofort neu verbindbar).
- Request-Verarbeitung inkl. `LineTooLongError`. R2/R4 (Abgabe nach 16
  Requests, vorläufig), Sende-Timeout 1 s, kontrolliertes Herunterfahren.
- Headless-Laufzeit mit 100 Hz, die später nicht mit M10 konkurriert.
- Integrationstests §4.2 mit der unveränderten Original-RobiAPI, Messungen
  nach NFR-02/NFR-11, README-Anleitung.
- Kein M9/M10, Weboberfläche unverändert, kein Commit.

### Umsetzung durch die KI

**Entwurf vorgestellt** (Teilprobleme, Klassen, Signaturen, Lebenszyklus
der Sitzung), danach bottom-up umgesetzt:

1. `config.py`: TCP-Port, Timeouts, Zeilenlänge, `tcp_yield_every`, Physik-Takt,
   `--headless`, `--tcp-port`, `--tcp-timeout`, `--scene`.
2. `controller/tcp/session.py` (rein, Doctests): `SessionSlot` (Prüfen und
   Belegen in einem Aufruf, nur der Besitzer gibt frei) und `answer_line`.
3. `realtime.py` (rein, Doctests): `FixedStepAccumulator` (höchstens 10
   Aufholschritte, Rest als `dropped`).
4. `controller/tcp/server.py`: `TcpServer` (Lebenszyklus siehe
   architecture.md §3.2.2).
5. `runtime.py`: `run_simulation_loop`, `Runtime`, `run_headless` (SIGINT und
   SIGTERM beenden kontrolliert und geben die Zeitstatistik aus). Neu ADR-17:
   M10 startet dieselbe `Runtime` im `lifespan`.
6. `__main__.py`: `--headless`. Ohne die Option startet der Webserver wie
   bisher.

**Definition des Inaktivitäts-Timers (OQ-15):** Er startet beim
Verbindungsaufbau und wird nur bei Datenblöcken mit mindestens einem
vollständigen, nicht-leeren Request zurückgesetzt. Leere Zeilen, Fragmente
und das Senden zählen nicht.

**Tests:**
- `tests/integration/conftest.py`: Runtime in eigenem Loop-Thread, Original-RobiAPI aus
  `references/` mit SHA-256-Prüfung, sonst Skip mit Grund.
- `test_tcp_server.py`: 47 Tests, alle Fälle aus §4.2 und Prompt 028.
- `test_headless.py`: echter Prozess, Szenendatei, SIGINT/SIGTERM.

**Messung:**
- `benchmarks/tcp_performance.py`: Server und Client in getrennten Prozessen,
  8 Szenarien, 2 Durchläufe.
- `docs/performance.md`: Umgebung, Ergebnisse, Ursachenanalyse und ein
  Vergleich N = 16/4/1.

**Dokumente:** requirements (COM-09…13, NFR-02), open_questions (OQ-08/14/15
geklärt), ADR-03/04/13 nachgeführt, ADR-17 neu, architecture (§2.2, §2.4,
§3.2.2 neu, §4 R4, §5, §6), robi_api (Port, Emulator vs. Original-Robi),
test_strategy (§4.2, §7), problem_decomposition, implementation_plan (M8 ⚠️),
README (Status, Anleitung, Messung). `pyproject.toml`: `benchmarks` in
`testpaths`, damit `pytest` und `pytest .` gleich viel sammeln.

### Betroffene Dateien

- Neu: `src/robiemu/controller/tcp/server.py`,
  `src/robiemu/controller/tcp/session.py`, `src/robiemu/runtime.py`,
  `src/robiemu/realtime.py`, `tests/integration/conftest.py`,
  `tests/integration/test_tcp_server.py`, `tests/integration/test_headless.py`,
  `benchmarks/tcp_performance.py`, `benchmarks/scenes/wall_contact.json`,
  `benchmarks/results/m8_run1.json`, `benchmarks/results/m8_run2.json`,
  `docs/performance.md`
- Geändert: `src/robiemu/config.py`, `src/robiemu/__main__.py`,
  `tests/architecture/rules.py` (Doctest-Ausnahmen `controller/tcp/server.py`,
  `runtime.py`), `pyproject.toml`, `README.md`, `docs/requirements.md`,
  `docs/open_questions.md`, `docs/architecture_decisions.md`,
  `docs/architecture.md`, `docs/robi_api.md`, `docs/test_strategy.md`,
  `docs/problem_decomposition.md`, `docs/implementation_plan.md`,
  `docs/prompt_diary.md`
- **Nicht** geändert: Weboberfläche (`view/`, `controller/web/`), `app.py`,
  Model, Referenzdateien (SHA-256 vorher/nachher identisch).

### Tests und Testergebnisse

Umgebung: Linux 7.3.3 (Fedora), i7-1360P, `.venv` Python 3.12.16, pytest 9.2.0.

- **Endstand:** `pytest` → `774 passed, 1 warning in 47.43s` (`-rs`: keine
  Skips); `pytest .` → `774 passed, 1 warning in 46.32s`. Die Warnung ist
  die bekannte FastAPI/OpenTelemetry-Warnung. `--verify` → `OK`.
- TCP-Integrationssuite wiederholt: 5×/3× grün nach den Fixes (siehe unten).
- Rauchtest von Hand und README-Anleitung (Port 3000) mit der
  Original-RobiAPI erfolgreich, Server-Statistik bei Ctrl+C ausgegeben.
- Skip-Verhalten geprüft: fehlende Referenz → „Original-Referenz fehlt …“,
  veränderte Kopie → „Referenz weicht vom Original ab …“.

**Mutationsproben** (jede Mutation per Musterzählung nachgewiesen
eingebaut, danach aus der Sicherung wiederhergestellt, `cmp` identisch):

| Mutation | Ergebnis |
|----------|----------|
| S1 kein `sleep(0)` (R4) | 1 failed (Sim-Zeit 0,21–0,29 s bei 0,61–0,67 s Wanduhr) |
| S2 Timer-Reset bei jedem Datenblock | 1 failed |
| S3 `complete_lines` nicht beantwortet | 1 failed |
| S4 Zweitverbindung nicht abgewiesen | 1 failed |
| S5 kein Motorstopp/`idle` beim Ende | 1 failed |
| S6 kein Sende-Timeout | 1 failed |
| S7 `_closing`-Prüfung entfernt | zuerst **überlebt** (31 passed); nach neuem Test (Kernel-Connect, 0–15 Iterationen) 2 failed |
| S8 alte Endlosschleife in `close()` | 1 failed (`test_headless`, Timeout) |
| S9 Abbruch statt geordnet bei Überlänge | **überlebt** (2 passed), siehe unten |
| S10 `ValueError` nicht abgefangen | zuerst überlebt; nach neuem Doctest 1 failed |

**Performance (NFR-02, 2 Durchläufe, Details `docs/performance.md`):**
- Motorbefehle: Median 0,034–0,089 ms, p99 0,24–0,32 ms → erfüllt.
- `getDistSensorValues`: Median **1,18–1,30 ms** → **nicht erfüllt**, p99
  3,0–3,8 ms → erfüllt.
- Dauerlast gemischt 15 s: Median 1,13 ms, p99 2,3 ms.
- Simulationszeit unter TCP-Last: Abweichung ≤ 0,3 % (Läufe ≥ 3 s), keine
  verworfene Zeit. Loop-Abstand sequenziell 11–14 ms, gepipelint bis 47 ms.
- Model-Mikromessung: `sensor_values()` 857–1111 µs, `step` 341–998 µs.

**Abnahme M8:** Funktion und alle §4.2-Tests mit der Original-RobiAPI sind
erfüllt (tatsächlich ausgeführt). **NFR-02 ist nicht erfüllt.** M8 ist damit
nicht abgeschlossen (implementation_plan: ⚠️).

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- **Falsche Testerwartung:** Ich habe erwartet, dass `receive()` für die
  leere Antwort `""` liefert. Tatsächlich ist es `"\r"`. Das steht bereits in
  robi_api.md §2.2, ich hatte es nicht beachtet.
- **Testfehler:** Zustand nach dem Schliessen des Sockets geprüft (der
  Motorstopp beim Trennen verfälschte das Ergebnis). Fragmente `"st"` +
  `"\n"` ergaben einen vollständigen Request, der den Timer korrekt
  zurücksetzte. RST statt EOF beim abgewiesenen Client nicht erwartet.
- **Nicht lesender Client:** Der erste Testentwurf flutete mit
  Sensorabfragen. Der Server beantwortete nur ~1100/s und füllte die Puffer
  nie. Dabei fiel die langsame Sensorberechnung (NFR-02) auf.
- **Echter Fehler im Server (gefunden durch den Socket-Zähltest):** Eine
  während `close()` angenommene Verbindung bekam noch einen Handler und wurde
  bedient. Ursache ist teils ein asyncio-3.12-Grenzfall (`Server._attach`
  `assert`, Socket erst durch die Garbage Collection geschlossen).
- **Mein erster Fix war selbst fehlerhaft:** `while self._handlers:` drehte
  endlos, weil fertige Handler erst im `done_callback` entfernt werden und
  `gather` über fertige Tasks nicht suspendiert. Der Prozess hing bei
  SIGTERM direkt nach einem Disconnect. Mit `faulthandler`-Dump gefunden,
  korrigiert (nur unfertige Tasks).
- **Ungültige Mutationsläufe:** Ein `sed` ersetzte eine Testzeile durch `X`
  (`.` im Muster passte auf `'`). Alle Mutationen ergaben „1 error“
  (Collection-Fehler). Diese Läufe wurden verworfen, die Zeile repariert und
  alle Proben wiederholt.
- Zwischendurch `pkill -f` mit einem Muster, das auch die eigene Shell traf
  (Exit-Code 1). Kein Schaden.
- Der Flut-Test war wegen `join(5)` hinter einem blockierenden `recv`
  unnötig langsam und erzeugte sporadisch `PytestUnhandledThreadExceptionWarning`
  (EBADF). Behoben mit einem kurzen Socket-Timeout.

### Korrekturen und Erkenntnisse

- **Die Ursache von NFR-02 liegt im Model, nicht im Server.** Netzwerk und
  asyncio kosten ~0,04 ms, die Sensorberechnung 0,86–1,11 ms (~184
  `point_segment_distance`-Aufrufe in `point_in_polygon`, ~32
  Polygon-Validierungen pro Abfrage). Optionen sind in performance.md §1.7
  beschrieben, nicht umgesetzt (Entscheid des Benutzers).
- R4 mit N = 16 hungert die Sim-Loop nicht aus. Unter gepipelinter
  Sensorlast verschiebt sie sich aber bis 47 ms, weil asyncio fällige Timer
  hinter bereite Callbacks einreiht. N = 4 → 18 ms, N = 1 → 12 ms, bei ≤ 5 %
  Durchsatzverlust. Der Wert bleibt 16 (Entscheid des Benutzers).
- `reader.read()` suspendiert nicht, solange Daten gepuffert sind. Ohne
  explizites `sleep(0)` kann ein flutender Client die Loop blockieren
  (Mutation S1 belegt das).
- Bei Überlänge geordnet schliessen statt `abort()`, sonst gehen
  gepufferte Antworten verloren. Die Mutation S9 überlebt, weil kleine
  Antwortmengen schon im Kernel-Puffer liegen. Ein deterministischer Test
  bräuchte > 64 KiB ungelesene Antworten ohne Sende-Timeout und wurde nicht
  gefunden. Abgesichert ist das nur durch Begründung im Code.
- Nebenläufigkeitsfehler zeigen sich erst mit gezielt gesteuerten
  Zeitpunkten (Kernel-Connect plus k Loop-Iterationen). Clients in derselben
  Loop treffen das kritische Fenster nie.
- Offene Punkte für den Benutzer: Optimierung der Sensorberechnung (M8 oder
  M10?), Wert von N (16 oder 4), OQ-27 (Kopie der RobiAPI ins Repository).

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 029 – M8.1 Sensor-Optimierung und -Cache, R4 N=4, OQ-27, Vorher-Nachher-Messung, M8 abgeschlossen

<!-- prompt-meta: {"number": 29, "sha256": "7c3c04792f9c722fbe534262dede866456ca90fd158ae6a37d68d55b83f47fff", "session": "06c97029-8283-4a15-96b5-d817e9e7f4ee", "recorded": "2026-12-06T12:49:25+01:00"} -->

**Datum und Uhrzeit:** 2026-12-06 12:49:25 +0100

### Originalprompt

```text


<pasted_content id="8880">
M8 wird funktional vorläufig akzeptiert, aber noch nicht abgeschlossen. NFR-02 ist für Sensorabfragen nicht erfüllt.

Die folgenden Entscheidungen werden getroffen:

- Die Sensorberechnung wird jetzt als Nachtrag M8.1 optimiert.
- R4: Die maximale Anzahl Requests vor der expliziten Freigabe der Event-Loop wird von 16 auf 4 reduziert.
- OQ-27: Die originalen Referenzdateien RobiAPI.py und Verbindung.py bleiben ausserhalb des Git-Repositories. Keine Veröffentlichung ohne entsprechende Freigabe oder Lizenz.

**1. Analyse der Sensorberechnung**

Untersuche zunächst anhand tatsächlicher Profiling-Messungen, wo die Zeit innerhalb der Sensorberechnung verbraucht wird.

Unterscheide insbesondere:
- Erzeugung der Randwände.
- Point-in-Shape-Prüfungen.
- Raycasting gegen Kreise und Polygone.
- Koordinatentransformationen.
- Erzeugung der SensorReading-Datenstrukturen.
- Umrechnung der Sensorkennlinien.

Stelle die Ergebnisse vor und leite daraus geeignete Optimierungen ab.

**2. Zustandsabhängiger Sensor-Cache**

Prüfe und implementiere einen einfachen zustandsabhängigen Cache innerhalb der Simulation-Fassade.

Ziel ist, dass sensor_values() und snapshot() dieselben bereits berechneten Sensormessungen verwenden können, solange sich die für die Sensorberechnung relevanten Zustände nicht verändert haben.

Vorgaben:
- Keine zeitbasierte Cache-Gültigkeit.
- Keine veralteten Sensorwerte.
- Keine doppelte Sensorberechnung für denselben relevanten Zustand.
- Cache-Invalidierung bei Änderung der Roboterpose, relevanten Szenenänderungen, Reset und Szenenwechsel.
- Änderungen von Motor-Sollwerten, LEDs, Verbindungsstatus, Encoder oder Simulationszeit allein sollen keine unnötige Neuberechnung verursachen.
- Unveränderliche SensorReading-Datenstrukturen weiterhin verwenden.
- Keine Änderung des öffentlich beobachtbaren Verhaltens der Simulation-Fassade.
- Keine Seiteneffekte auf den fachlichen Simulationszustand.
- Keine Transportlogik im Model.
- sensors.sense() bleibt eine reine, unabhängig testbare Funktion.

Dokumentiere das Cache-Konzept, seine Invalidierungsregeln und die Auswirkungen auf die bisherige Architektur.

Falls das Profiling weitere kleine und eindeutig wirksame Optimierungen zeigt, beispielsweise das Zwischenspeichern unveränderlicher Randwände aus F-20, darfst du diese ebenfalls umsetzen. Begründe und vermesse jede Optimierung separat.

Keine Änderung des Kollisionsalgorithmus, keine Reduktion der Sensoranzahl, der Sensorreichweite oder des Physiktakts zur Erfüllung der Performance-Anforderungen.

**3. Nebenläufigkeit R4**

- Reduziere N von 16 auf 4.
- Aktualisiere Konfiguration und Architektur-Dokumentation.
- Wiederhole die Messungen mit gepipelinten Requests.
- Vergleiche Durchsatz, maximale Verzögerung der Simulationsschleife und Echtzeitabweichung.

**4. Referenzdateien OQ-27**

- RobiAPI.py und Verbindung.py bleiben unter references/ und werden nicht committet.
- Fehlende Referenzdateien führen zu einem explizit übersprungenen Kompatibilitätstest.
- Vorhandene Referenzdateien mit abweichendem SHA-256-Hash führen zu einem fehlgeschlagenen Test mit verständlicher Fehlermeldung.
- Alle übrigen Tests müssen ohne Referenzdateien ausführbar bleiben.
- Dokumentiere die Entscheidung.

**5. Tests**

Ergänze insbesondere Regressionstests für:

- Wiederholte Sensorabfragen bei unverändertem Zustand.
- Sensorabfrage und Snapshot bei identischem Zustand.
- Tatsächliche Anzahl der Aufrufe von sensors.sense().
- Cache-Invalidierung bei Roboterbewegung.
- Manuelles Verschieben und Drehen.
- Entfernen, Verschieben und Drehen eines Hindernisses.
- Änderung einer Bodenmarkierung.
- Reset und Szenenwechsel.
- Sensorabfragen während Pause und mechanischer Blockade.
- Unveränderte Pose bei fortschreitender Simulationszeit.
- Keine unnötige Invalidierung durch Motorbefehle, LEDs oder Verbindungsstatus.
- Identische Ergebnisse mit und ohne Cache.
- Unveränderlichkeit bereits erstellter Snapshots.

Erkläre zudem die Ergebnisse sämtlicher zehn Mutationsproben aus M8. Bisher wurden acht erkannte Mutationen und S9 beschrieben. Das Ergebnis der zehnten Mutation fehlt im Bericht.

Für S9 sollst du untersuchen, ob sich die fachlich relevante Anforderung testen lässt, insbesondere die vollständige Zustellung der Antwortzeilen vor einem überlangen Request. Erzwinge keinen plattformabhängigen Test, wenn kein zuverlässig beobachtbarer Unterschied besteht.

**6. Performance-Abnahme**

Wiederhole die vollständigen M8-Performance-Messungen unter denselben Bedingungen wie zuvor, damit ein Vorher-Nachher-Vergleich möglich ist.

Miss zusätzlich separat:
- Sensorberechnung ohne Cache.
- Cache Hit.
- Cache Miss.
- TCP-Sensorabfragen bei kontinuierlicher Roboterbewegung.
- TCP-Sensorabfragen bei blockiertem Robi.
- TCP-Sensorabfragen bei regelmässigen Szenenänderungen.
- Cache-Hit-Rate während der jeweiligen Messungen.

Führe die Messungen bei gleichzeitig laufender Simulation mit 100 Hz durch.

Verbindliche Anforderungen:
- NFR-02: Median < 1 ms.
- NFR-02: p99 < 5 ms.

Die ursprünglichen Abnahmekriterien dürfen nicht durch Cache-freundliche Testbedingungen oder eine geänderte Testmethodik abgeschwächt werden.

Dokumentiere Median, p95, p99, Maximum, Durchsatz, CPU-Auslastung, Echtzeitabweichung und Testbedingungen.

Führe sämtliche Integrationstests mit der unveränderten Original-RobiAPI erneut aus.

Aktualisiere performance.md mit den tatsächlichen Messwerten und dem Vorher-Nachher-Vergleich.

Führe pytest, pytest . und die Integritätsprüfung des Prompt-Tagebuchs aus.

M8 gilt erst als abgeschlossen, wenn die verbindlichen Abnahmekriterien tatsächlich erfüllt sind.

Dokumentiere alle Fehler, Entscheidungen, Mutationen und Erkenntnisse im Prompt-Tagebuch.

Beginne noch nicht mit M9 oder M10. Erstelle noch keinen Commit.
</pasted_content id="8880">

```

### Ziel des Prompts

M8 ist funktional vorläufig akzeptiert, NFR-02 für Sensorabfragen offen.
Entscheide: Sensorberechnung jetzt optimieren (M8.1), R4 N = 16 → 4,
OQ-27 (Referenzdateien bleiben ausserhalb von Git).

Aufgaben:
1. Profiling nach Kategorien.
2. Zustandsabhängigen Sensor-Cache in der Fassade bauen, plus kleine,
   eindeutig wirksame Optimierungen (einzeln vermessen).
3. R4 umsetzen und vergleichen.
4. OQ-27: fehlend → Skip, abweichend → Fail.
5. Regressionstests, alle zehn Mutationsproben aus M8 erklären, S9
   untersuchen.
6. Vollständige Vorher-Nachher-Messung unter gleichen Bedingungen, ohne
   Cache-freundliche Abschwächung.

Kein M9/M10, kein Commit.

### Umsetzung durch die KI

**1. Profiling** (cProfile + timeit je Kategorie; performance.md §2.2):
- „Sensor im Hindernis“ (`contains`, 248 × `point_segment_distance`): ~39 %
- Raycasting: ~28 %
- Randwände: ~18 %
- Boden: ~6 %
- Transformationen, `SensorReading`, Kennlinien, Sortieren: zusammen < 4 %

**2. Optimierungen**, je einzeln gemessen (§2.3). Alle sind exakt, ändern
keine Ergebnisse und wirken nur im Sensorpfad (Kollision unverändert):
- O1: Randwände pro Spielfeldgrösse mit `lru_cache` (F-20).
- O2: Box-Vorfilter „im Hindernis“.
- O3: Sensor-Cache. Schlüssel = Eingaben von `sense()`: Pose (Gleichheit),
  Szene (Identität). `_robot_snapshot` erhält die Messungen,
  `sensor_cache_stats` dient nur der Messung (ADR-18).
- O4: Strahl-Box-Vorfilter (Slab-Test, Rand 10⁻⁶ m).
- O5: Box-Vorfilter in `floor_color_at`.
- Dazu **F-30 vorgezogen** (`Scene`/`Polygon` wandeln Listen in Tupel um),
  weil der Cache sonst bei von aussen veränderten Listen veraltete Werte
  liefern könnte.

**3. R4:** `DEFAULT_TCP_YIELD_EVERY = 4`. Vergleich N = 4/16 im selben Code
(§2.6).

**4. OQ-27:**
- `conftest.reference_problem`: fehlend → `skip`, abweichend → `fail` mit
  Pfad, Ist- und Soll-Hash.
- `test_reference_files.py`: Hash-Prüfung, und Git verfolgt keine
  Referenzdateien.
- `ROBIEMU_ROBI_DIR` überschreibt den Ort.

**5. Tests:**
- `tests/unit/test_sensor_cache.py` (19 Tests, Aufrufe von `sense()`
  gezählt).
- Gleichwertigkeit der Vorfilter in `test_sensors.py` (Zufallspunkte,
  Ränder, Ecken, Tangenten, Treffer bei `max_range`, nicht normierte
  Richtungen).
- S9-Anforderungstest (1/1000/20'000 Requests vor einer überlangen Zeile).

**6. Messung:**
- `benchmarks/model_sensors.py` (Stufen O0–O5, `ROBIEMU_SRC`).
- `benchmarks/headless_server.py` (N und Szenenänderungen nur für
  Messungen).
- `tcp_performance.py`: CPU im Messfenster, Trefferquote, Szenarien für
  1-/10-ms-Takt und Szenenänderungen, N16-Vergleich, `--scenarios m8|paced`.
- Den **Vorher-Stand** habe ich exakt rekonstruiert: Model aus Git-HEAD
  (`dee522a`, in M8 unverändert), N = 16, per `PYTHONPATH`.
- `run_headless` erhielt einen optionalen Zusatz-Task (nur Messungen).
  `Runtime.summary` meldet die Trefferquote.

**Dokumente:**
- performance.md: Korrekturhinweis zu §1, neuer §2.
- architecture.md: §3.1 Cache und Vorfilter, R4, Ablaufdiagramm.
- ADR-13 festgelegt, ADR-18 neu.
- review_findings: F-20 und F-30 behoben.
- requirements (NFR-02 erfüllt), open_questions (OQ-27), implementation_plan
  (M8 ✅), problem_decomposition, test_strategy, README.

### Betroffene Dateien

- Geändert:
  - Code: `src/robiemu/model/simulation.py`, `sensors.py`,
    `environment.py`, `geometry.py`, `src/robiemu/config.py` (N = 4),
    `src/robiemu/runtime.py` (Zusatz-Task, Cache-Statistik)
  - Tests: `tests/integration/conftest.py`, `test_tcp_server.py`,
    `test_headless.py`, `tests/unit/test_sensors.py`
  - Messung: `benchmarks/tcp_performance.py`
  - Dokumente: `README.md`, `docs/performance.md`, `docs/architecture.md`,
    `docs/architecture_decisions.md`, `docs/review_findings.md`,
    `docs/requirements.md`, `docs/open_questions.md`,
    `docs/implementation_plan.md`, `docs/problem_decomposition.md`,
    `docs/test_strategy.md`, `docs/prompt_diary.md`
- Neu:
  - Tests: `tests/unit/test_sensor_cache.py`,
    `tests/integration/test_reference_files.py`
  - Messung: `benchmarks/model_sensors.py`, `benchmarks/headless_server.py`,
    `benchmarks/results/m8_before_clean_run{1,2}.json`,
    `m8_before_clean_paced_run{1,2}.json`, `m8_1_run{1,2}.json`,
    `m8_1_model_stages.jsonl`
- Nicht geändert: Weboberfläche, `controller/web`, `app.py`, TCP-Server-Logik,
  Kollisionsalgorithmus, Sensoranzahl, Reichweite, Physiktakt,
  Referenzdateien (SHA-256 vorher/nachher identisch, 0 Dateien in Git).

### Tests und Testergebnisse

Umgebung: Linux 7.3.3 (Fedora), i7-1360P (4 P- + 8 E-Kerne), Python 3.12.16,
pytest 9.2.0.

**Testläufe:**
- `pytest` → `814 passed, 1 warning in 26.64s`, keine Skips.
- `pytest .` → `814 passed, 1 warning in 26.90s`.
- `--verify` → `OK`.
- Ohne Referenzen (`ROBIEMU_ROBI_DIR=/nonexistent/robi`) → `805 passed, 8
  skipped` (genau die Tests mit der Original-RobiAPI, je mit Grund).
- Mit veränderter Kopie → `1 failed, 55 passed, 7 errors`. Der Fehlschlag
  nennt Pfad, Ist- und Soll-Hash. Die 7 Kompatibilitätstests brechen in der
  Fixture mit derselben Meldung ab.

**Mutationsproben M8.1** (eingebaut nachgewiesen, wiederhergestellt, `cmp`):

| Mutation | Ergebnis |
|----------|----------|
| C1 Cache-Schlüssel ohne Szene | 1 failed |
| C2 ohne Pose | 1 failed |
| C3 Snapshot umgeht Cache | 1 failed |
| C4 Cache speichert nicht | 1 failed |
| C5 Szene per Gleichheit | 1 failed (Designtest Identität) |
| G1 `in_box` ohne EPS | 1 failed |
| G2 Strahl-Box ohne Rand | 1 failed |
| G3 Strahl-Box ohne `max_range` | 1 failed |
| G4 Richtung nicht normiert | zuerst **überlebt** (253 passed); nach Test mit nicht normierten Richtungen 1 failed |
| F1 F-30 entfernt | 1 failed |
| F2 Randwände nicht gecacht | 1 failed |

**Die zehn Mutationsproben aus M8 (Prompt 028), Endstand:**

| Mutation | Ergebnis |
|----------|----------|
| S1 kein `sleep(0)` | erkannt |
| S2 Timer-Reset bei jedem Block | erkannt |
| S3 `complete_lines` nicht beantwortet | erkannt |
| S4 Zweitverbindung nicht abgewiesen | erkannt |
| S5 kein Motorstopp | erkannt |
| S6 kein Sende-Timeout | erkannt |
| S7 `_closing` entfernt | zuerst überlebt, nach neuem Test erkannt |
| S8 alte Endlosschleife | erkannt |
| S9 Abbruch statt geordnet | **überlebt** |
| S10 `ValueError` nicht abgefangen | zuerst überlebt, nach neuem Doctest erkannt |

Endstand: 9 von 10 erkannt. Im Bericht zu Prompt 028 hatte ich fälschlich
„8 von 10“ geschrieben.

**S9 untersucht:** Geordnetes Schliessen und Abbruch bei verschiedenen
Datenmengen und Leseverhalten, über einen Wrapper mit nachweislich aktiver
Mutation:
- 10 bis 100'000 Requests, sofortiges oder um 0,3 s verzögertes Lesen
- kleiner Empfangspuffer (4 KiB) mit 5'000 bis 100'000 Requests
- langsam, aber stetig lesender Client mit 50'000 bis 200'000 Requests

Ergebnis: Immer kamen alle Antworten an, danach EOF. Auf Linux-Loopback gibt
es keinen beobachtbaren Unterschied, weil `transport.write` sofort an die
Kernel-Puffer (bis 4 MB Senden) übergibt. Deshalb kein plattformabhängiger
Test. Die fachliche Anforderung testet jetzt
`test_all_answers_before_overlong_line_are_delivered` (1/1000/20'000).

**Messungen ohne Fremdlast (performance.md §2), je 2 Läufe:**
- Model, Sensorberechnung ohne Cache (frei): 818–843 µs → 128–131 µs.
  Treffer: 0,3 µs. Snapshot nach Abfrage: ~1950 → ~103 µs.
  Physikschritt frei: 344 → 178 µs.
- TCP, Median Sensorabfragen frei: 0,929/0,930 → 0,025/0,025 ms.
- Blockiert: 0,895/0,886 → 0,026/0,025 ms.
- Dauerlast: 0,825/0,828 → 0,028/0,028 ms, Durchsatz 1'933 → 31'682
  Requests/s.
- 10-ms-Takt (Trefferquote 0 %): 1,032/1,025 → 0,327/0,328 ms, p99 0,64–0,66 ms.
- 1-ms-Takt: 0,965/0,952 → 0,102/0,095 ms.
- Szenenänderungen 30/s: 0,027/0,025 ms (Trefferquote 99,5–99,6 %).
- Echtzeitabweichung ≥ 6 s: −0,02 bis −0,16 %. Loop-Abstand ≤ 12,2 ms.
  Keine verworfene Zeit.
- R4 N = 4 gegenüber 16 (gepipelint): 20–40 % weniger Durchsatz, gleicher
  Loop-Abstand (~10,6 ms).

**Abnahme NFR-02:** erfüllt in allen Einzel-Request-Szenarien, auch ohne
Cache-Treffer (höchster Median 0,328 ms, höchstes p99 0,752 ms).
**M8 abgeschlossen.** Alle Integrationstests mit der unveränderten
Original-RobiAPI wurden erneut ausgeführt (enthalten in den 814).

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- **Verwaiste Server-Prozesse verfälschten Messungen (schwerwiegend):**
  - Vier Prozesse aus dem Hänger von Prompt 028 liefen mit je ~99 % CPU
    weiter. Einer stammte aus meiner Reproduktion, drei aus `test_headless`,
    das bei Zeitüberschreitung nicht tötete (bei Mutation S8 und beim ersten
    Auftreten des Fehlers).
  - Zwei liefen schon während der **M8-Messungen von Prompt 028**. Die
    dortigen Werte (Median 1,18–1,30 ms) und der Befund „NFR-02 nicht
    erfüllt“ waren überzeichnet. Ohne Fremdlast lag der Vorher-Stand bei
    0,89–0,93 ms.
  - Alle vier liefen während meiner ersten M8.1-Messungen.
  - Bemerkt habe ich es erst am erhöhten Load average (5,8).
  - Korrektur: Prozesse mit SIGKILL beendet (SIGTERM wirkt in der hängenden
    Loop nicht). `test_headless` tötet jetzt hängende Server. Alle Messungen
    ohne Fremdlast wiederholt. Korrekturhinweis in performance.md §1.
- **Falsche Deutung:** Die unter Fremdlast gemessene Verdopplung von
  `sense()` nach Leerlauf habe ich zuerst als Abkühlen der CPU erklärt. Die
  saubere Wiederholung zeigte: keine Verlangsamung nach Leerlauf, aber
  E-Kerne sind etwa halb so schnell. Korrigiert in performance.md §2.3.
- **Falscher Bericht in Prompt 028:** „8 von 10 Mutationen erkannt“ statt 9
  von 10.
- Die CPU-Messung per `RUSAGE_CHILDREN` war falsch (über 100 %, weil der
  Start des Interpreters mitzählte). Ersetzt durch `/proc/<pid>/stat` im
  Messfenster.
- Mit N = 4 schlug der Test für nicht lesende Clients meist fehl: Eine Flut
  billiger `stop`-Requests füllte die Kernel-Puffer nicht mehr in 10 s.
  Umgestellt auf `getDistSensorValues` (seit dem Cache billig, 20-mal mehr
  Antwortbytes). Danach 5/5 grün in < 1 s.
- Doctest `sensor_cache_stats` zuerst ohne unterdrückte Ausgaben formuliert,
  korrigiert.
- Die cProfile-Kategorie „SensorReading“ war falsch zugeordnet (alle
  `dataclass`-`__init__`). Ersetzt durch eine isolierte timeit-Messung.

### Korrekturen und Erkenntnisse

- **Vor jeder Performance-Messung prüfen, dass keine Fremdprozesse laufen.**
  Tests, die Prozesse starten, müssen sie bei jedem Ausgang sicher beenden.
- Ein Cache-Schlüssel aus genau den Eingaben der reinen Funktion braucht
  keine Invalidierung in jeder Methode und kann nicht veralten. Die
  Voraussetzung (unveränderliche Szenen, F-30) muss dafür erzwungen werden.
- Exakte Vorfilter (Bounding Boxes mit Sicherheitsrand oberhalb der
  Toleranzen) brachten mehr als der Cache für den ungünstigsten Fall. Erst sie
  machen NFR-02 auch bei 0 % Treffern sicher.
- NFR-02 muss auch unter Cache-unfreundlichen Bedingungen geprüft werden
  (10-ms-Takt). Sonst misst man nur den Cache.
- Bei Hybrid-CPUs streuen Messungen je nach Kerntyp um den Faktor 2. Das
  gehört in die Dokumentation der Umgebung.
- Eine Mutation, die auf der Plattform nicht beobachtbar ist (S9), testet man
  nicht erzwungen. Man testet die fachliche Anforderung und dokumentiert die
  Grenze.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 030 – Prüfung vor dem Commit M8/M8.1, Prozess-Aufräumen, Profil im Cache-Schlüssel, Commit und Push

<!-- prompt-meta: {"number": 30, "sha256": "59d358d52724dc819be9459b97e8eed2a98cbeacdf2680a3b3cc6b108613707d", "session": "06c97029-8283-4a15-96b5-d817e9e7f4ee", "recorded": "2026-12-06T17:56:26+01:00"} -->

**Datum und Uhrzeit:** 2026-12-06 17:56:26 +0100

### Originalprompt

```text


<pasted_content id="8880">
M8 inklusive M8.1 wird auf Basis der vorliegenden Funktions- und Performance-Ergebnisse vorläufig freigegeben.

Die folgenden Entscheidungen werden akzeptiert:

- Zustandsabhängiger Sensor-Cache.
- Geometrische Vorfilter für die Sensorberechnung.
- Zwischenspeichern der Randwände (F-20).
- Vorgezogene Bearbeitung von F-30 aufgrund der Anforderungen an die Cache-Konsistenz.
- N = 4 bleibt der Standardwert für R4.
- OQ-27: Original-Referenzdateien bleiben ausserhalb des Repositorys.
- Mutation S9 muss nicht durch einen künstlichen oder plattformabhängigen Test erkannt werden, sofern die fachlich relevante vollständige Antwortzustellung zuverlässig getestet ist.

Nimm keine weiteren Performance-Optimierungen vor.

**Überprüfe vor dem Commit:**

- Alle 814 Tests bestehen mit pytest und pytest .
- Sämtliche Kompatibilitätstests mit der unveränderten Original-RobiAPI werden tatsächlich ausgeführt.
- Die Integritätsprüfung des Prompt-Tagebuchs ist erfolgreich.
- Alle Mutationen wurden vollständig rückgängig gemacht.
- Die Testprozesse werden auch bei Timeouts, Exceptions und fehlgeschlagenen Tests zuverlässig beendet.
- Nach Abschluss der Tests und Benchmarks verbleiben keine verwaisten RobiEmu-Prozesse.
- Die Performance-Abnahme erfüllt NFR-02 und NFR-11 auch ohne Cache-Treffer.
- Die ursprünglichen fehlerhaften Messwerte, deren Ursache und die korrigierten Messwerte bleiben nachvollziehbar dokumentiert.
- Die Benchmarks sind reproduzierbar und ihre Aufrufe dokumentiert.
- Die Bedeutung der gemessenen 10,6 ms bei R4 ist eindeutig beschrieben: Abstand zwischen Simulationsschritten oder tatsächliche zusätzliche Verzögerung.
- Die Cache-Invalidierung berücksichtigt sämtliche relevanten Änderungen von Pose, Szene und Sensorprofil.
- Die geometrischen Vorfilter verändern keine fachlichen Ergebnisse, insbesondere bei tangentialen Strahlen und Sensoren auf Hindernisgrenzen.
- Die Unveränderlichkeit der für den Cache relevanten Daten ist sichergestellt.
- M8 und der Nachtrag M8.1 sind im Implementierungsplan als abgeschlossen markiert.
- F-20 und F-30 sind entsprechend dem tatsächlich umgesetzten Umfang dokumentiert.
- OQ-08, OQ-14, OQ-15 und OQ-27 sind nachgeführt.
- ADR-17 beschreibt die Wiederverwendung der Runtime in M10.
- Keine Referenzunterlagen oder temporären Dateien werden committet.

Dokumentiere die tatsächlichen Prüfergebnisse im Prompt-Tagebuch.

Erstelle anschliessend folgenden Git-Commit:

feat: implement M8 TCP server and optimize sensor performance

Pushe auf origin/main und teile mir den Commit-Hash mit.

Beginne noch nicht mit M9 oder M10. Zuerst erfolgt die unabhängige Codeprüfung von M8 und M8.1.
</pasted_content id="8880">

```

### Ziel des Prompts

M8 inklusive M8.1 ist vorläufig freigegeben. Die Entscheide sind akzeptiert:
Sensor-Cache, Vorfilter, F-20, F-30 vorgezogen, R4 N = 4, OQ-27, S9 ohne
künstlichen Test. Keine weiteren Performance-Optimierungen.

Vor dem Commit eine Prüfliste mit 19 Punkten abarbeiten, unter anderem:
- Tests, Original-RobiAPI, Tagebuch, Mutationen
- Prozessende bei Timeouts und Fehlern, keine verwaisten Prozesse
- NFR-02/11 ohne Cache-Treffer, nachvollziehbare Korrektur der Fehlmessung
- reproduzierbare Benchmarks, Bedeutung der 10,6 ms
- Invalidierung inkl. Sensorprofil, Vorfilter an Tangenten und Rändern,
  Unveränderlichkeit
- Plan, F-20/F-30, OQs, ADR-17, keine Referenz- oder temporären Dateien

Danach Commit „feat: implement M8 TCP server and optimize sensor
performance“, Push auf origin/main, Hash melden. M9/M10 nicht beginnen.

### Umsetzung durch die KI

Prüfliste abgearbeitet. Wo die Prüfung Lücken fand, habe ich sie geschlossen
(keine Performance-Optimierung):

1. **Prozessende in jedem Fehlerfall.**
   - `test_headless.py`: neue Hilfsfunktion `_spawn_until` mit
     Wächter-Timer. Vorher konnte `readline()` bei einem stummen,
     hängenden Prozess ewig blockieren, weil die Deadline erst nach
     `readline` geprüft wurde. Bei jeder Exception wird der Prozess
     getötet und eingesammelt.
   - `test_startup.py`: Hing der Server nach SIGTERM, blieb er bisher
     verwaist. Jetzt wird er getötet.
   - `benchmarks/tcp_performance.py`: Bei einem Startfehler, einer
     Exception im Szenario oder einem hängenden Stopp blieb der Server
     bisher stehen. Jetzt gibt es `Server.kill()`, einen Wächter-Timer
     und `try/except` in `run_scenario`.
2. **Sensorprofil im Cache.** Das Profil ist `frozen` und wird zur Laufzeit
   nie ersetzt. Listen in `RobotProfile` (`outline`, `sensors`) und
   `FloorCharacteristic.overrides` wurden aber nicht in Tupel umgewandelt,
   die gleiche Lücke wie F-30. Behoben, und das Profil steht jetzt
   zusätzlich (Identität) im Cache-Schlüssel.
3. **Vorfilter:** neuer Test mit gedrehten Polygonen. Er deckt Sensoren
   auf Kante und Ecke ab, Strahlen entlang einer Kante (±EPS/2), schräg
   streifende Ecken und schräge Kreistangenten (±EPS/4).
4. **Reproduzierbarkeit:** `benchmarks/before_state.py` erzeugt den
   Vorher-Stand. Er ist per `diff -r` byte-identisch mit der Kopie der
   Messungen. Alle Aufrufe stehen in `performance.md` §2.8.
5. **10,6 ms:** In `performance.md` §2.6 beschrieben. Gemessen wird der
   Abstand zwischen zwei Durchläufen der Sim-Loop, Soll 10 ms. Das ist keine
   zusätzliche Verzögerung von 10,6 ms. Die grösste Verspätung eines
   Schritts liegt bei 0,5–0,8 ms, im Leerlauf bis 2 ms (Weckgenauigkeit).
   Sie summiert sich nicht auf.
6. **Dokumentation:**
   - ADR-18 und architecture.md §3.1: Schlüssel `(pose, scene, profile)`
   - F-30 um den Profil-Umfang ergänzt
   - Plan: „M8 ✅ (inkl. M8.1 ✅)“
   - test_strategy und NFR-11-Absatz ergänzt
7. Commit und Push (Hash siehe unten bzw. Antwort an den Benutzer).

### Betroffene Dateien

- `src/robiemu/model/simulation.py` (Profil im Cache-Schlüssel, Docstring)
- `src/robiemu/model/robot.py`, `src/robiemu/model/characteristics.py` (Tupel-Umwandlung, Doctests)
- `tests/integration/test_headless.py` (`_spawn_until`, 3 Aufräumtests), `tests/integration/test_startup.py`
- `tests/unit/test_sensor_cache.py` (2 Tests), `tests/unit/test_sensors.py` (1 Test)
- `benchmarks/tcp_performance.py` (Aufräumen), `benchmarks/before_state.py` (neu)
- `docs/performance.md`, `docs/architecture.md`, `docs/architecture_decisions.md`,
  `docs/review_findings.md`, `docs/implementation_plan.md`, `docs/test_strategy.md`,
  `docs/prompt_diary.md`
- Commit umfasst zusätzlich alle bisher uncommitteten Dateien aus Prompt 028/029.

### Tests und Testergebnisse

Tatsächliche Prüfergebnisse:

| Prüfpunkt | Ergebnis |
|-----------|----------|
| `pytest` | **821 passed**, 1 warning (bekannte FastAPI/OpenTelemetry-DeprecationWarning), 0 skipped |
| `pytest .` | **821 passed**, 1 warning |
| Testanzahl | 814 (Prompt 029) + 7 neue: 3 Prozess-Aufräumtests, 1 Vorfilter gedreht, 2 Profil-Cache, 1 Doctest `before_state.py` |
| Original-RobiAPI | Mit `ROBIEMU_ROBI_DIR=/nonexistent`: 58 passed, **8 skipped**. Genau diese 8 Tests laufen im normalen Lauf und sind **8 passed** (u. a. `test_all_api_methods_with_original_robiapi`, `test_headless_server_with_original_robiapi`) |
| Referenz-Hashes | `RobiAPI.py` 61e7f45d…, `Verbindung.py` 9e79e1aa…, beide unverändert |
| `--verify` | `OK` (vor und nach diesem Eintrag) |
| Mutationen | Code-Stand von S9 geprüft (geordnetes Schliessen in `_serve`). 2 neue Proben (Profil aus Schlüssel entfernt; `BOX_MARGIN = -1e-3`): je 1 failed, danach wiederhergestellt und mit `cmp` bestätigt. Keine Sicherungs- oder Mutationsdateien im Baum (`find`). |
| Aufräumen | Startfehler und Szenario-Exception im Benchmark manuell ausgelöst: Server getötet (returncode −9). Nach allen Testläufen `pgrep -af robiemu`: **keine** Prozesse. |
| Kontrollmessung | `model_sensors.py` nach Schlüsseländerung: Miss 131/164 µs, Treffer 0,3 µs (wie O5) |
| Vorher-Stand | `before_state.py` → `diff -r` gegen Messkopie: identisch |
| Git | `git ls-files references` → 0; `references/` und `build/` ignoriert; keine temporären Dateien |

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- Mein erster Aufräumtest löste die Exception über ein gepatchtes
  `re.search` aus. Das scheiterte, weil auch `pytest.raises(match=…)`
  `re.search` verwendet. Lösung: ein ungültiges Regex-Muster (`re.error`).
- Die Prüfung deckte drei Lücken aus Prompt 028/029 auf:
  - `readline` ohne Wächter in `test_headless` (Deadline wirkungslos)
  - fehlendes Töten in `test_startup` und im Benchmark
  - Profil-Container nicht in Tupel umgewandelt
- Die Beschreibung des Vorher-Stands in `performance.md` war ungenau. Dort
  stand „ohne Cache-Ausgabe“, tatsächlich meldet die Kopie 0 / 0. Korrigiert.

### Korrekturen und Erkenntnisse

- Eine Deadline, die erst nach einem blockierenden `readline` geprüft
  wird, schützt nicht. Nur ein Wächter, der den Prozess tötet, beendet das
  Lesen sicher.
- „Unveränderlich“ heisst bei `frozen`-Dataclasses nicht automatisch „tief
  unveränderlich“. Jeder Container, der in einen Cache-Schlüssel einfliesst,
  muss beim Erzeugen eingefroren werden.
- Der max. Loop-Abstand ist eine Kennzahl für Verspätungen einzelner
  Schritte, keine Antwortzeit. Der Leerlaufwert (12 ms) zeigt, dass
  Ausreisser vom System kommen.
- Commit: `feat: implement M8 TCP server and optimize sensor performance`
  auf `main`. Den Hash kann der Commit selbst nicht enthalten; er steht in
  der Antwort an den Benutzer und im nächsten Eintrag.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 031 – Review F-32…F-34 geprüft, F-34/F-29 behoben, M9 Web-Controller und SVG-Darstellung

<!-- prompt-meta: {"number": 31, "sha256": "929285b4e85d2c27bb6d2fb0b00d18fec50e66bbe2086b0e123008e5cb15f351", "session": "06c97029-8283-4a15-96b5-d817e9e7f4ee", "recorded": "2026-12-06T20:21:08+01:00"} -->

**Datum und Uhrzeit:** 2026-12-06 20:21:08 +0100

### Originalprompt

```text


<pasted_content id="8880">
M8 und M8.1 wurden unabhängig anhand des GitHub-Commits ee9a484957884132228229f61fa3b6377950bfe1 überprüft und werden freigegeben.

Dokumentiere folgende zusätzliche Review-Findings und überprüfe sie kritisch am Code:

- F-32: Runtime.start() startet die Simulationsschleife vor dem TCP-Server. Schlägt das Binden des TCP-Ports fehl, wird die Simulationsschleife nicht innerhalb der Methode beendet. Auch Fehler beim Herunterfahren können die Ressourcenfreigabe verhindern. Bearbeitung in M10.
- F-33: FixedStepAccumulator.advance() verwirft beim Überschreiten von max_steps auch den verbleibenden Bruchteil eines Zeitschritts, ohne diesen in dropped zu erfassen. Diesen Rest künftig behalten. Bearbeitung in M10.
- F-34: Der feste BOX_MARGIN garantiert bei sehr kleinen Kreisen nicht dieselben Ergebnisse wie das ursprüngliche Raycasting mit Diskriminanten-Toleranz. Gegenbeispiel: Radius 1e-5 m, Kreismittelpunkt (0.5, 0), Strahlursprung (0, 2e-5), Richtung (1, 0), Messbereich 1 m. Prüfe den Fall unabhängig nach und korrigiere die Vorfilter so, dass keine vom bestehenden Raycasting akzeptierten Treffer verloren gehen. Berücksichtige auch die von der Kantenlänge abhängigen Toleranzen bei Polygonen. Ergänze Regressionstests in M9. Keine allgemeine Performance-Optimierung.

F-20 und F-30 werden als behoben akzeptiert.

Beginne anschliessend mit M9 gemäss implementation_plan.md, problem_decomposition.md, architecture.md und test_strategy.md.

**Ziel**

Beim Start von RobiEmu soll im Browser erstmals die grafische Darstellung der Beispielszene mit Roboter, Hindernissen, Bodenmarkierungen und Sensorstrahlen erscheinen.

**1. Architektur**

- FastAPI und WebSocket weiterhin verwenden.
- SVG, Vanilla JavaScript, HTML und CSS.
- Kein zusätzliches Frontend-Framework.
- Die View enthält keine Physik, Kinematik, Kollisionsberechnung oder Sensormodelle.
- Der Server bleibt die einzige Quelle des Simulationszustands.
- Die Simulation-Fassade wird von beiden Controllern verwendet.
- Keine zweite Simulation für einzelne Browser-Clients.
- Keine zweite Runtime.
- Die kontinuierliche Simulationsschleife, TCP-Integration in den Lifespan und der periodische Broadcast folgen in M10.

Erweitere die Composition Root so, dass der Web Controller eine gemeinsame Simulation erhält. Beachte die spätere Wiederverwendung dieser Instanz durch Runtime und TCP-Server in M10.

**2. WebSocket-Vertrag**

Erweitere controller/web/messages.py um reine Funktionen für:

- Snapshot → JSON-kompatibles Dictionary.
- Validierung und Parsing von Client-Nachrichten.
- Umwandlung von Motor- und LED-Befehlen in die bestehenden Command-Datentypen.
- Validierung von Szenen-Aktionen.
- Fehlernachrichten.

Orientiere dich an architecture.md §3.3 und den tatsächlich implementierten Snapshot-Datenstrukturen.

Der vollständige Snapshot enthält mindestens:

- Simulationszeit.
- Roboterpose.
- Motor-Sollwerte.
- Encoder.
- Pattern-LEDs.
- Sensorindizes, Typen und Werte.
- Sensorpositionen, geometrische Trefferpunkte und Strahlendpunkte.
- Roboterkontur und Räder in Weltkoordinaten.
- Kollisionsmittelpunkt, Kollisionsradius und Überlappungsstatus.
- Spielfeldabmessungen, Randwandstatus und Bodenfarbe.
- Hindernisse und Bodenmarkierungen.
- TCP-Verbindungsstatus.
- Pause-Status.

TCP-Port und Peer-Adresse sind Controller-/Runtime-Metadaten, nicht Teil des Models. Zeige in M9 keinen TCP-Server als aktiv an, solange er noch nicht gestartet ist.

Aktualisiere den dokumentierten WebSocket-Vertrag auf das tatsächlich verwendete Format.

**3. Web Controller**

Unterstütze serverseitig die vorgesehenen Aktionen:

- command
- move_object
- rotate_object
- remove_object
- set_paused
- reset
- load_scene

Verwende für die Motor- und LED-Befehle controller.commands.execute().

Für load_scene genügt in M9 eine sichere Auswahl aus bekannten Szenen. Keine frei übergebenen Dateisystempfade aus Client-Nachrichten. Die vollständige Szenenauswahl folgt später.

Erhalte den bestehenden hello-, ping- und pong-Vertrag.

Sende nach dem Verbindungsaufbau einen vollständigen Snapshot und nach zustandsverändernden Aktionen einen aktualisierten Snapshot. Mehrere Browser müssen dieselbe Simulation sehen.

Berücksichtige dabei bereits die Architektur aus ADR-07: Ein langsamer Client darf andere Clients nicht blockieren. Bereite eine wiederverwendbare Zustellung für den späteren periodischen Broadcast in M10 vor, ohne diesen bereits zu starten.

Ungültige Nachrichten führen zu einer verständlichen error-Nachricht. Die WebSocket-Verbindung bleibt bestehen, und der Simulationszustand bleibt unverändert.

**4. F-29 – Eingabevalidierung**

Behebe F-29.

Prüfe insbesondere:

- Numerische Parameter müssen echte, endliche Zahlen sein.
- Keine booleschen Werte als Koordinaten, Winkel oder Geschwindigkeiten.
- Keine numerischen Zeichenketten als Ersatz für JSON-Zahlen.
- NaN und Infinity ablehnen.
- Unbekannte Nachrichtentypen und Befehle ablehnen.
- Fehlende und zusätzliche Parameter entsprechend dem dokumentierten Vertrag behandeln.
- Ungültige Objekt-IDs ablehnen.
- Ungültige LED-Indizes und Schaltzustände ablehnen.

Verwende die vorhandene fachliche Validierung im Model. Keine doppelte Geschwindigkeitsbegrenzung oder LED-Bereichslogik.

**5. OQ-25 – Manuelle Steuerung**

Folgende Entscheidung wird festgelegt:

Solange ein TCP-Client verbunden ist, sind manuelle Fahrbefehle aus dem Web Controller gesperrt.

Das betrifft drive, turn, setLeftDriveSpeed und setRightDriveSpeed.

Stop bleibt jederzeit erlaubt. Szenenbearbeitung, manuelle Roboterpositionierung, Pause und Reset bleiben ebenfalls möglich.

Die Sperre muss serverseitig erfolgen und ohne await zwischen Statusprüfung und Befehlsausführung umgesetzt werden (R1).

Ein Stop setzt die aktuellen Motorbefehle zurück, verhindert aber keine späteren TCP-Befehle. Keine zusätzliche dauerhafte Not-Stopp-Verriegelung implementieren.

Dokumentiere die Entscheidung und ergänze Tests mit einer Simulation, deren TCP-Verbindungsstatus aktiv gesetzt wurde.

**6. SVG-Visualisierung**

Erstelle eine übersichtliche technische Benutzeroberfläche mit:

- Kopfzeile mit Anwendungsname und Verbindungsstatus.
- Zentralem, möglichst grossem SVG-Spielfeld.
- Platz für spätere Steuerungs- und Sensor-Panels.
- Darstellung von Kreisen und Polygonen.
- Grünen Bodenmarkierungen und violetten Hindernissen entsprechend den Szenenfarben.
- Korrekter Stapelreihenfolge der Bodenmarkierungen.
- Darstellung der Randwände entsprechend ihrer Aktivierung.
- Roboterkontur.
- Beiden Rädern.
- Eindeutig erkennbarer Fahrtrichtung.
- Zwei Bodensensoren.
- Acht Distanzsensoren.
- Sensorstrahlen bis zum geometrischen Trefferpunkt oder Ende des Messbereichs.

Verwende die vom Server gelieferten Weltkoordinaten.

SI-Einheiten und mathematisches Koordinatensystem bleiben unverändert. Die Umrechnung von y nach oben zu SVG-y nach unten erfolgt ausschliesslich in der View.

Achte darauf, dass Texte und Beschriftungen nicht gespiegelt werden.

Keine geometrischen Trefferpunkte aus gerundeten Sensorwerten rekonstruieren.

Bei Sensoren innerhalb eines Hindernisses gilt SEN-11: Trefferpunkt gleich Sensorursprung.

Das Layout soll funktional, übersichtlich und responsive sein. Verzichte auf dekorative Animationen und unnötige Abhängigkeiten.

Die vollständigen Sensor-Panels, LED-Panels, Fahrsteuerung, Drag-and-drop-Funktionen und weitere Benutzerinteraktionen folgen in M11.

**7. Tests**

Ergänze Doctests für die reine Nachrichtenlogik und Integrationstests für den Web Controller.

Insbesondere:

- GET / und sämtliche benötigten statischen Dateien.
- WebSocket-Verbindungsaufbau.
- hello-, ping- und pong-Nachrichten.
- Vollständiger initialer Snapshot.
- Vertragstest für sämtliche Snapshot-Felder.
- Korrekte Serialisierung von Sensorwerten und Trefferpunkten.
- SVG-Daten in Weltkoordinaten.
- Sämtliche vorgesehenen Web-Aktionen.
- Korrekte Zustandsänderungen über die gemeinsame Befehlsschicht.
- Manuelle Fahrbefehle bei verbundenem TCP-Client werden abgelehnt.
- Stop bleibt bei verbundenem TCP-Client erlaubt.
- Mehrere Browser sehen denselben Simulationszustand.
- Ein langsamer Browser blockiert andere Clients nicht.
- Fehlerhafte JSON-Nachrichten.
- Ungültige Datentypen und nicht endliche Zahlen.
- Ungültige Objekt-IDs.
- Verbindungsabbruch und erneutes Verbinden.
- Keine teilweise Zustandsänderung bei ungültigen Aktionen.
- Regressionstests für F-29 und F-34.

Prüfe die bestehende M8-Kompatibilität erneut. Alle bisherigen TCP-Tests und Original-RobiAPI-Tests müssen weiterhin bestehen.

**8. Tatsächlicher Browser-Funktionstest**

Starte die neue Webapp und überprüfe die grafische Darstellung in einem echten Browser, sofern dieser verfügbar ist.

Beende einen allfällig noch laufenden alten RobiEmu-Webserver kontrolliert und starte die neue Version. Stelle sicher, dass der Browser tatsächlich den aktuellen Stand zeigt.

Überprüfe und dokumentiere:

- Spielfeld sichtbar.
- Roboter mit Rädern sichtbar.
- Fahrtrichtung erkennbar.
- Grüne Markierungen und violette Hindernisse sichtbar.
- Sensorpositionen und Sensorstrahlen plausibel.
- Keine Fehler in der Browser-Konsole.
- Layout bei unterschiedlichen Fenstergrössen.

Falls ein tatsächlicher Browser-Test nicht möglich ist, dokumentiere dies ausdrücklich. Ein HTTP-200-Test ersetzt keinen grafischen Funktionstest.

**9. Vorgehen und Abschluss**

Stelle zuerst die Problemzerlegung, Datenstrukturen, WebSocket-Nachrichten und Frontend-Modulstruktur vor.

Implementiere bottom-up gemäss CLAUDE.md.

Aktualisiere Requirements, ADRs, offene Fragen, Architektur und Implementierungsplan entsprechend der tatsächlichen Umsetzung.

Führe pytest, pytest . und die Integritätsprüfung des Prompt-Tagebuchs aus.

Dokumentiere sämtliche tatsächlichen Testergebnisse, Fehler, Mutationen und Erkenntnisse.

Beginne noch nicht mit M10 oder M11. Implementiere noch keinen periodischen Broadcast und keine gemeinsame Echtzeit-Runtime im Webserver.

Erstelle noch keinen Commit.

Lasse nach erfolgreicher Implementierung den aktuellen Webserver unter http://127.0.0.1:8000/ laufen, damit ich die neue grafische Darstellung selbst überprüfen kann.
</pasted_content id="8880">

```

### Ziel des Prompts

M8/M8.1 freigegeben (Commit `ee9a484`), F-20 und F-30 als behoben akzeptiert.
1. Neue Review-Findings F-32, F-33, F-34 dokumentieren und am Code kritisch
   prüfen. F-34 jetzt korrigieren (keine verlorenen Treffer, auch Toleranzen
   bei Polygonen) mit Regressionstests; F-32/F-33 in M10.
2. M9 umsetzen: Snapshot im Browser erstmals grafisch (Spielfeld, Robi,
   Hindernisse, Markierungen, Sensorstrahlen). Gemeinsame Simulation aus der
   Composition Root, WebSocket-Vertrag in `messages.py`, alle Aktionen,
   F-29, OQ-25 (Fahrbefehle bei TCP gesperrt), Zustellung nach ADR-07 ohne
   periodischen Broadcast, SVG-View ohne Physik.
3. Tests (Doctests, Integration, F-29/F-34), echter Browsertest,
   Dokumentation, pytest/pytest ./--verify. Kein M10/M11, kein Commit.
   Server auf http://127.0.0.1:8000/ laufen lassen.

### Umsetzung durch die KI

**Review-Prüfung (vor der Dokumentation nachgestellt):**
- F-32: Port belegt → `Runtime.start()` wirft `OSError 98`, die Sim-Loop
  läuft weiter (4 Schritte in 50 ms). Zutreffend, M10.
- F-33: `advance(0.1234)` → 10 Schritte, `dropped 0.02`, Rest 0,0034 s
  ungezählt verloren. Zutreffend, M10.
- F-34: Gegenbeispiel bestätigt (ohne Vorfilter 0.5, mit `None`). Zusätzlich
  reproduziert: Polygon mit 4000 m Kante verliert einen Treffer hinter der
  Ecke. Korrektur: `geometry.hit_tolerance`/`hit_box` pro Form
  (Kreis √(r²+EPS) − r, Polygon EPS · (längste Kante + 2)), `BOX_MARGIN`
  bleibt als Rundungsrand.

**Problemzerlegung** vorgestellt (Model → `messages` → `actions` → `hub` →
`app`/Composition Root → View → Tests), dann bottom-up umgesetzt:
- Model: `geometry.finite_number` (F-29), verwendet in `move_object`,
  `rotate_object` und `robot._require_finite` (dort zusätzlich: 10**400 gab
  vorher `OverflowError` statt `ValueError`).
- `web/messages.py`: Snapshot → JSON (Szene im Szenendateiformat, Wände als
  Polygone, `connection.tcp = null` in M9), `decode` ohne NaN/Infinity,
  typisierte Client-Nachrichten, nur Strukturprüfung (Werte prüft das Model).
- `web/actions.py`: `apply_action`/`handle_client_message` synchron (R1),
  OQ-25-Sperre, Szenenkatalog (`beispiel` + Startszene, keine Pfade).
- `web/hub.py`: Sender-Task pro Browser, Antwort-FIFO (begrenzt),
  Snapshot-Platz „latest wins“, Sende-Timeout, `publish()` ohne `await`.
- `web/app.py`, `app.py`: eine Simulation für alle Browser; `hello` →
  Snapshot; nach Aktionen Snapshot an alle; Binärframes → `error`.
- View: `index.html` (Kopfzeile mit WS-/TCP-Status, SVG, Panels mit
  Platzhaltern für M11), `geometry.js` (rein), `scene_view.js` (SVG, Welt in
  `scale(1,-1)`, Beschriftungen ungespiegelt, radial versetzt), `main.js`,
  `style.css` (responsive).
- Browser-Funktionstest mit echtem Chromium (headless, DevTools-Protokoll),
  als Integrationstest automatisiert. Alter Server: keiner lief auf 8000;
  mein Entwicklungsserver auf 8765 wurde mit SIGINT regulär beendet. Neue
  Version auf Port 8000 gestartet und im Browser ohne Cache geprüft.
- Dokumentation: architecture (§2.2–2.4, §3.1 Vorfilter, §3.3 Vertrag neu,
  §4 Zustellung/R1, §5), ADR-07 ergänzt, ADR-19/ADR-20 neu, requirements
  (UI-01/02/04/09, UI-12 neu), OQ-25, review_findings (F-29 behoben, neuntes
  Review F-32…F-34), implementation_plan (M9 ✅, F-32/F-33 bei M10),
  test_strategy, problem_decomposition, performance (Kontrollmessung),
  README.

### Betroffene Dateien

- Model: `src/robiemu/model/geometry.py`, `robot.py`, `simulation.py`, `sensors.py`
- Controller: `src/robiemu/controller/web/messages.py`, `actions.py` (neu), `hub.py` (neu), `app.py`; `src/robiemu/app.py`
- View: `src/robiemu/view/static/index.html`, `css/style.css`, `js/main.js`, `js/geometry.js` (neu), `js/scene_view.js` (neu)
- Tests: `tests/integration/test_web_app.py` (neu geschrieben), `test_browser_view.py` (neu), `cdp.py` (neu), `conftest.py` (`web_server`), `tests/unit/test_sensors.py` (F-34), `tests/view/` (neu)
- Doku: `README.md`, `docs/architecture.md`, `architecture_decisions.md`, `requirements.md`, `open_questions.md`, `review_findings.md`, `implementation_plan.md`, `test_strategy.md`, `problem_decomposition.md`, `performance.md`, `prompt_diary.md`

### Tests und Testergebnisse

| Lauf | Ergebnis |
|------|----------|
| `pytest` | **946 passed**, 1 warning (bekannte FastAPI/OpenTelemetry), 0 skipped |
| `pytest .` | **946 passed**, 1 warning |
| `--verify` | `OK` |
| Original-RobiAPI / M8-TCP | alle bisherigen TCP- und RobiAPI-Tests im Gesamtlauf grün, keine Skips |
| Node (`node --test`) | 8/8 (über pytest) |
| Browser (Chromium headless, `test_browser_view.py`) | 7 passed, 4 Fenstergrössen, Konsole ohne Fehler/Warnungen |

Zuwachs 821 → 946 (+125): u. a. 73 Web-Integrationstests, 7 Browsertests,
4 F-34-Regressionstests, neue Doctests in `messages`, `actions`, `hub`,
`geometry`, `simulation`.

**Mutationsproben M9** (je angewendet, Wirkung geprüft, Original
wiederhergestellt und mit `filecmp` bestätigt):
- W1 OQ-25-Sperre entfernt, W2 Sperre auch für `stop`, W4 kein Sende-Timeout,
  W5 Snapshots FIFO statt latest wins, W6 NaN akzeptiert, W7 Zusatzfelder
  erlaubt, W8 F-29 rückgängig (`float()`), W10 Fehler an alle, W12 View ohne
  y-Spiegelung, W13 Beschriftung gespiegelt, W14 SEN-11 nicht erkannt,
  W15 Trefferpunkt aus gerundetem Wert, W16 Snapshot ohne Wände, W17
  Szenenkatalog akzeptiert Pfade: **erkannt** (je 1 failed).
- W3 Snapshot nur an Absender, W9 kein Snapshot nach Aktion, W11 kein
  Anfangs-Snapshot: zuerst nur durch **Hänger** (300-s-Timeout des Skripts)
  erkannt. Nach Einbau von `receive_json` mit 5-s-Timeout: je **1 failed**
  in ~5 s.
- F-34: „Toleranz 0“ (3 failed), „nur Kreis-Toleranz entfernt“ (2 failed),
  „Polygon ohne Kantenlänge“ (1 failed). Der Test mit fast parallelen
  Strahlen schlägt dabei nicht fehl; er ist eine Absicherung, die der
  Rundungsrand bereits abdeckt.
Endstand: 20 von 20 erkannt.

**Browser-Funktionstest (tatsächlich, Chromium 158.0.8127.88 Built from source for Fedora release 45 (Forty Five) headless über
DevTools-Protokoll, Screenshots angesehen):**
- Spielfeld mit 4 Randwänden sichtbar; 3 grüne Streifen, schwarzer Fleck
  (Szenenfarbe), 2 lila Hindernisse; Stapelreihenfolge
  `streifen-1…3, fleck`.
- Robi mit Kontur, 2 Rädern, blauem Richtungspfeil (auch gedreht korrekt:
  28,6° → Spitze oben rechts), Kollisionskreis.
- 2 Bodensensoren (Quadrate, gemessene Farbe), 8 Distanzsensoren mit
  Strahlen; 6 Treffer (rote Punkte) exakt aus dem Snapshot, 2 freie Strahlen
  bis 1 m gestrichelt; Sensor in der Mauer rot ohne Strahl (SEN-11),
  Kontur bei Überlappung rot.
- Beschriftungen 0–9 lesbar und nicht gespiegelt (CTM d > 0).
- Konsole: zuerst 1 Fehler (404 `favicon.ico`), behoben mit leerem Icon;
  danach keine Fehler, Warnungen oder Ausnahmen.
- Layout 1920×1080, 1440×900, 1280×800, 900×900, 420×860: Feld vollständig,
  Seitenverhältnis erhalten, kein horizontales Scrollen.
- Live-Server Port 8000: Footer „Meilenstein M9“, alle JS-Module geladen,
  WebSocket verbunden, Ping 0,5 ms, „TCP-Server nicht gestartet“.
Der Browser lief headless; die Prüfung durch den Benutzer im eigenen Browser
steht aus (Server läuft auf http://127.0.0.1:8000/).

**Kontrollmessung F-34** (`model_sensors.py`): Miss frei 131 → 148 µs,
blockiert 164 → 178 µs, Treffer 0,3 µs. TCP-Messungen nicht wiederholt.

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- Testhelfer `open_ws` rief `__enter__` auf und danach `with ws:` noch
  einmal → der erste Web-Testlauf hing (mit `timeout` abgebrochen). Ersetzt
  durch einen echten Context-Manager.
- `pytest --timeout` gibt es nicht (Plugin nicht installiert).
- Test „langsamer Browser“: zuerst mit websockets-Client und `max_queue=1`
  und fester Schleife von 400 Aktionen. Der Client wurde nicht entfernt.
  Untersuchung: Der Server ist so schnell, dass die Schleife in 0,37 s endete,
  bevor der Sende-Timeout (0,5 s) ablief; instrumentiert wurde der Client
  nach 45 Snapshots (1,9 MB) entfernt. Lösung: roher Socket, der nach dem
  Handshake garantiert nicht liest, und zeitbasierte Schleife.
- Erste Schwelle für die Snapshot-Grösse (50 kB) war geraten; gemessen
  41,8 kB → auf 30 kB gesenkt.
- CDP-Helfer: unsinnige Zeile für den Cache (`… if False else None`)
  geschrieben und sofort durch `Network.setCacheDisabled` ersetzt;
  websockets-`connect()` zuerst ohne Context-Manager (DeprecationWarning).
- Doctest-Erwartungen zweimal falsch geschätzt (`hit_tolerance` 2.3e-05 statt
  2.3166e-05; Wandkoordinate 2.05 statt 2.0500000000000003; Meldung
  „unbekanntes Objekt“ statt „unbekannte Objekt-ID“) – korrigiert.
- Ein Doctest-Versuch mit gepatchtem `re.search` ist hier nicht nötig
  gewesen; die Mutationsläufe W3/W9/W11 zeigten aber, dass `TestClient` ohne
  Timeout hängen kann.
- Zuerst wirkte der breite Richtungspfeil bei Drehung mehrdeutig (er war
  korrekt); schlanker gestaltet.
- Layout: Bei 900×900 streckte sich die Spielfeldfläche auf die Höhe der
  Seitenspalte → Höhe folgt jetzt dem Seitenverhältnis.

### Korrekturen und Erkenntnisse

- Ein Vorfilter ist nur exakt, wenn seine Ränder die **tatsächlichen**
  Toleranzen des gefilterten Algorithmus abdecken, und die hängen von der
  Form ab (Kreisradius, Kantenlänge), nicht von einer festen Konstante.
- Gegendruck in WebSocket-Tests braucht einen Client, der garantiert nicht
  liest; Bibliotheksclients lesen im Hintergrund weiter.
- Tests mit blockierendem Empfang brauchen Timeouts, sonst wird ein Fehler
  zum Hänger.
- Werte prüft nur das Model (eine Quelle der Wahrheit); der Controller prüft
  die Struktur (ADR-19).
- Auslegung OQ-25: `setPatternLED` ist kein Fahrbefehl und bleibt erlaubt
  (im Entscheid nicht ausdrücklich genannt, dokumentiert).
- Der Hook erfasst auch automatische Hintergrund-Benachrichtigungen als
  „Prompts“ (Einträge 032 und 033).
- Kein Commit; M10/M11 nicht begonnen. Server läuft auf Port 8000.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 032 – Automatische Hintergrund-Benachrichtigung (Mutationslauf M9), kein Benutzerprompt

<!-- prompt-meta: {"number": 32, "sha256": "ce82d74d3d4c12157ce108b9a558a0b03a5b9b26bad87d3f4014c6d5f5105e5d", "session": "06c97029-8283-4a15-96b5-d817e9e7f4ee", "recorded": "2026-12-06T21:02:45+01:00"} -->

**Datum und Uhrzeit:** 2026-12-06 21:02:45 +0100

### Originalprompt

```text
<task-notification>
<task-id>b4aa8d5fh</task-id>
<tool-use-id>toolu_01485AsMdu2MN2pfKRck3e7z</tool-use-id>
<output-file>/tmp/claude-1000/-home-marcel-git-robiemu/06c97029-8283-4a15-96b5-d817e9e7f4ee/tasks/b4aa8d5fh.output</output-file>
<status>completed</status>
<summary>Background command "Run 17 M9 mutation probes with restore and cmp check" completed (exit code 0)</summary>
</task-notification>
```

### Ziel des Prompts

Kein Benutzerprompt. Der `UserPromptSubmit`-Hook hat eine automatische
Benachrichtigung von Claude Code über das Ende eines Hintergrundbefehls
erfasst (Mutationslauf M9). Sie gehört zur Bearbeitung von Prompt 031.

### Umsetzung durch die KI

Ergebnis gelesen und in Prompt 031 weiterverarbeitet (Details dort).

### Betroffene Dateien

keine eigenen (siehe Prompt 031)

### Tests und Testergebnisse

siehe Prompt 031 (Mutationsproben)

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

keine

### Korrekturen und Erkenntnisse

Der Hook unterscheidet nicht zwischen Benutzerprompts und System-Benachrichtigungen.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 033 – Automatische Hintergrund-Benachrichtigung (Warteschleife auf das Ende des Mutationslaufs), kein Benutzerprompt

<!-- prompt-meta: {"number": 33, "sha256": "a8615aa2e5f049c764446034418df6f61a159403e3a9f53ed8459e56c46d4841", "session": "06c97029-8283-4a15-96b5-d817e9e7f4ee", "recorded": "2026-12-06T21:02:48+01:00"} -->

**Datum und Uhrzeit:** 2026-12-06 21:02:48 +0100

### Originalprompt

```text
<task-notification>
<task-id>bae2c28xj</task-id>
<tool-use-id>toolu_01EemuwatA5Sid1mvVv4WmXG</tool-use-id>
<output-file>/tmp/claude-1000/-home-marcel-git-robiemu/06c97029-8283-4a15-96b5-d817e9e7f4ee/tasks/bae2c28xj.output</output-file>
<status>completed</status>
<summary>Background command "Wait until all 17 mutation results are written" completed (exit code 0)</summary>
</task-notification>
```

### Ziel des Prompts

Kein Benutzerprompt. Der `UserPromptSubmit`-Hook hat eine automatische
Benachrichtigung von Claude Code über das Ende eines Hintergrundbefehls
erfasst (Warteschleife auf das Ende des Mutationslaufs). Sie gehört zur Bearbeitung von Prompt 031.

### Umsetzung durch die KI

Ergebnis gelesen und in Prompt 031 weiterverarbeitet (Details dort).

### Betroffene Dateien

keine eigenen (siehe Prompt 031)

### Tests und Testergebnisse

siehe Prompt 031 (Mutationsproben)

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

keine

### Korrekturen und Erkenntnisse

Der Hook unterscheidet nicht zwischen Benutzerprompts und System-Benachrichtigungen.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 034 – Prüfung, ob der WebSocket des laufenden Servers erreichbar ist

<!-- prompt-meta: {"number": 34, "sha256": "e2fe962f9b031497ba58a15ca24c08b047b2487d1eb4225cd98141ae21280ab0", "session": "06c97029-8283-4a15-96b5-d817e9e7f4ee", "recorded": "2026-12-07T07:58:02+01:00"} -->

**Datum und Uhrzeit:** 2026-12-07 07:58:02 +0100

### Originalprompt

```text
is the websocket on?
```

### Ziel des Prompts

Prüfen, ob der nach Prompt 031 laufende Webserver (http://127.0.0.1:8000/) seinen WebSocket-Endpunkt tatsächlich bedient.

### Umsetzung durch die KI

Keine Codeänderung. Live-Prüfung gegen den laufenden Prozess: Port-Abfrage mit `ss`, HTTP-Abruf der Startseite mit `curl`, WebSocket-Verbindung auf `ws://127.0.0.1:8000/ws` mit dem Python-Paket `websockets` (hello, Anfangs-Snapshot, ping/pong).

### Betroffene Dateien

- `docs/prompt_diary.md` (nur dieser Eintrag)

### Tests und Testergebnisse

Tatsächliche Ausgabe:

```text
LISTEN 0      2048   127.0.0.1:8000   0.0.0.0:*    users:(("python",pid=754016,fd=12))
HTTP 200
hello {} None
snapshot {'paused': False, 'time': 0.0} {'client_connected': False, 'tcp': None}
pong
```

Der WebSocket ist aktiv: `hello` und der Anfangs-Snapshot kommen sofort nach dem Verbinden, `ping` wird mit `pong` beantwortet. `time` bleibt 0.0, da die Echtzeit-Simulation erst in M10 läuft; `tcp` ist in M9 erwartungsgemäss `null`.

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

Keine.

### Korrekturen und Erkenntnisse

Keine Korrekturen nötig. Der Server läuft weiterhin (PID 754016) für die manuelle Prüfung.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 035 – Prüfung, ob der TCP-Server läuft (Web-UI zeigt «nicht gestartet»)

<!-- prompt-meta: {"number": 35, "sha256": "a2b0d883f3641f3aaf3aaffdbacbd573ba12ebb396a24da55dfa1d63ed5ae2e4", "session": "06c97029-8283-4a15-96b5-d817e9e7f4ee", "recorded": "2026-12-07T07:59:10+01:00"} -->

**Datum und Uhrzeit:** 2026-12-07 07:59:10 +0100

### Originalprompt

```text
ist der tcp server gestartet? Dieser wird noch immer als ncoht gestartet in der web ui angezeigt
```

### Ziel des Prompts

Klären, ob der TCP-Server läuft, da die Web-UI weiterhin «TCP-Server nicht gestartet» anzeigt.

### Umsetzung durch die KI

Keine Codeänderung. Lauschende Ports mit `ss` geprüft, Standard-TCP-Port in `config.py` (3000, OQ-08) und die Composition Root `app.py` nachgelesen. Ergebnis: Die Anzeige ist korrekt und entspricht dem M9-Auftrag («keine gemeinsame Echtzeit-Runtime im Webserver»). Der Webserver (`python -m robiemu`) startet in M9 keinen TCP-Server; das kommt erst in M10. Ein TCP-Server ist heute nur über den separaten Headless-Modus (`python -m robiemu --headless`, M8) verfügbar, dieser teilt aber keine Simulation mit der Web-UI.

### Betroffene Dateien

- `docs/prompt_diary.md` (nur dieser Eintrag)

### Tests und Testergebnisse

Tatsächliche Beobachtung: Auf Port 3000 lauscht kein Prozess. Python-Prozesse mit lauschendem Port: 754016 (`.venv/bin/python -m robiemu`, Port 8000) und 75729 (`python app.py robot_1.local`, Port 8080, nicht Teil von RobiEmu, nicht angefasst).

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

Keine.

### Korrekturen und Erkenntnisse

Die Schlussmeldung zu Prompt 031 hat «TCP-Server nicht gestartet» zwar erwähnt, aber nicht deutlich genug gesagt, dass der Webserver in M9 bewusst keinen TCP-Server startet. Erkenntnis: Erwartbare Einschränkungen der manuellen Prüfung ausdrücklich nennen.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 036 – Manuelle Abnahme M9 durch den Benutzer, Abschluss der Prüfungen und Abschlussbericht M9

<!-- prompt-meta: {"number": 36, "sha256": "0a27d5dadd19161350d3129613ef5c701ed39cdc7b640a9521811d628c17ebed", "session": "06c97029-8283-4a15-96b5-d817e9e7f4ee", "recorded": "2026-12-07T08:00:29+01:00"} -->

**Datum und Uhrzeit:** 2026-12-07 08:00:29 +0100

### Originalprompt

```text


<pasted_content id="8880">
Ich habe die manuelle visuelle Abnahme von M9 am 07.12.2026 persönlich im Browser durchgeführt.

Alle folgenden Prüfpunkte sind erfüllt:

- [x] Spielfeld vollständig und unverzerrt dargestellt
- [x] Roboterkontur und Räder korrekt dargestellt
- [x] Fahrtrichtung eindeutig erkennbar
- [x] Grüne Bodenmarkierungen sichtbar
- [x] Violette Hindernisse sichtbar
- [x] Alle zehn Sensorpositionen korrekt dargestellt
- [x] Sensorstrahlen enden plausibel
- [x] Layout bei unterschiedlichen Fenstergrössen verwendbar
- [x] Keine Fehler in der Browser-Konsole
- [x] WebSocket-Verbindungsstatus korrekt

Dokumentiere diese Ergebnisse im Prompt-Tagebuch und in der Testdokumentation ausdrücklich als manuelle Abnahme durch den Benutzer, nicht als KI-generiertes Testergebnis.

Schliesse die noch laufenden Arbeiten aus Prompt 031 ab.

Überprüfe insbesondere:
- WebSocket-Empfang in den Tests mit zuverlässigem Timeout.
- Wiederholung der Mutationsproben, die bisher nur durch Hänger erkannt wurden.
- Vollständige Wiederherstellung aller mutierten Dateien.
- Keine verbleibenden Testprozesse.
- Sämtliche Tests mit pytest und pytest .
- Integritätsprüfung des Prompt-Tagebuchs.

Erstelle anschliessend den vollständigen Abschlussbericht für M9.

Beginne noch nicht mit M10 oder M11 und erstelle noch keinen Commit.
</pasted_content id="8880">

```

### Ziel des Prompts

- Die vom Benutzer gemeldete manuelle visuelle Abnahme von M9 im
  Prompt-Tagebuch und in der Testdokumentation ausdrücklich als
  **Benutzerabnahme** dokumentieren, nicht als KI-Testergebnis.
- Offene Prüfungen aus Prompt 031 abschliessen: Timeouts beim
  WebSocket-Empfang, Wiederholung der Hänger-Mutationen, Wiederherstellung
  aller mutierten Dateien, keine verbleibenden Testprozesse, `pytest` und
  `pytest .`, `--verify`.
- Vollständigen Abschlussbericht M9 erstellen. Kein Commit, kein M10/M11.

### Umsetzung durch die KI

**Manuelle Abnahme durch den Benutzer (07.12.2026).** Das ist kein
KI-generiertes Ergebnis. Der Benutzer meldet alle zehn Prüfpunkte als erfüllt;
der Wortlaut steht unverändert im Originalprompt oben. Übernommen nach
`test_strategy.md` §5.1 (als Zitat und ausdrücklich als Benutzerabnahme
gekennzeichnet) und als Verweis in `implementation_plan.md` (Zeile M9).
Den Abschnitt «Manuelle Verifikation durch den Benutzer» von Eintrag 031 hat
die KI gemäss CLAUDE.md **nicht** ausgefüllt.

**Timeouts beim WebSocket-Empfang.** Alle Empfangsstellen in den Tests
durchgesehen. `receive_json` (5 s über `anyio.fail_after`) und
`recv(timeout=5)` waren vorhanden. Lücke gefunden: Der rohe Socket im
Slow-Client-Test wartete ohne Timeout auf die Handshake-Antwort. Behoben mit
`raw.settimeout(RECEIVE_TIMEOUT_S)`.

**Mutationen W3/W9/W11 wiederholt.** Skript im Scratchpad: Sicherung,
Mutation, Testlauf mit äusserem 120-s-Timeout, Wiederherstellung, Prüfung mit
`filecmp`.

**Wiederherstellung.** Alle Sicherungskopien der M9-Mutationen (`actions`,
`app`, `hub`, `messages`, `simulation`, `geometry.py`, `geometry.js`,
`scene_view.js`) und von M8 (`session`, `server`) sind byte-genau gleich wie
die aktuellen Quellen. `sim.bak` weicht ab, ist aber die Sicherung von vor
dem F-29-Umbau. Der Diff zeigt nur die gewollte F-29-Änderung.

**Verbleibende Prozesse und Dateien.** Keine Test-, uvicorn- oder
Chromium-Prozesse. Gefunden wurden aber 85 Restverzeichnisse
`/tmp/org.chromium.Chromium.*` aus früheren Browsertestläufen
(Singleton-Socket bzw. leer). Ursache: Chromium räumt sie nach SIGTERM nicht
auf. Behoben in `tests/integration/cdp.py`: Chromium erhält `TMPDIR` im
temporären Profil, das `close()` löscht. Die Reste wurden nach
Inhaltsprüfung entfernt (75 Singleton-Verzeichnisse, 10 leere
Fetcher-Verzeichnisse vom 06.12., alle dem Benutzer gehörend).

Danach `test_strategy.md` §4.3 und §5 nachgeführt, alle Tests zweimal
vollständig ausgeführt und `--verify` geprüft. Der Webserver auf Port 8000
(PID 754016) läuft weiter.

### Betroffene Dateien

- `tests/integration/test_web_app.py` (Timeout am rohen Socket)
- `tests/integration/cdp.py` (`TMPDIR` für Chromium im Profil)
- `docs/test_strategy.md` (§4.3 Timeouts/Mutationen, §5 Aufräumen, §5.1 manuelle Abnahme durch den Benutzer)
- `docs/implementation_plan.md` (Verweis auf die Benutzerabnahme bei M9)
- `docs/prompt_diary.md` (dieser Eintrag)

### Tests und Testergebnisse

**A. Manuelle Abnahme durch den Benutzer, 07.12.2026** (keine KI-Prüfung;
Wortlaut im Originalprompt): alle zehn Prüfpunkte erfüllt.

**B. Von der KI ausgeführte Prüfungen** (tatsächliche Ausgabe):

```text
W3 Snapshot nur an Absender: rc=1 5.6s | 1 failed, 30 passed, 1 warning in 5.37s | FAILED tests/integration/test_web_app.py::test_multiple_browsers_see_same_simulation
  wiederhergestellt: True
W9 kein Snapshot nach Aktion: rc=1 5.5s | 1 failed, 15 passed, 1 warning in 5.26s | FAILED tests/integration/test_web_app.py::test_motor_commands_via_shared_command_layer[drive-args0-expected0]
  wiederhergestellt: True
W11 kein Anfangs-Snapshot: rc=1 5.4s | 1 failed, 8 passed, 1 warning in 5.23s | FAILED tests/integration/test_web_app.py::test_websocket_hello_then_full_snapshot
  wiederhergestellt: True
Endzustand identisch: True
```

Gleicher SHA-256 von `app.py` vor und nach dem Lauf (`a1b5c80e…46fd2`).

| Prüfung | Ergebnis |
|---|---|
| Browsertests nach `TMPDIR`-Fix | 7 passed; Chromium-Reste in `/tmp` vorher 85, nachher 85 (kein neuer) |
| `pytest` (Endstand) | **946 passed**, 1 warning (bekannte FastAPI/OpenTelemetry), 0 skipped, 34,21 s |
| `pytest .` (Endstand) | **946 passed**, 1 warning, 0 skipped, 34,14 s |
| `--verify` | `OK` |
| Prozesse nach den Läufen | keine pytest-, uvicorn- oder Chromium-Prozesse; `/tmp/org.chromium.Chromium.*` und `/tmp/robiemu-cdp-*`: 0 |
| Server Port 8000 | läuft (PID 754016), HTTP 200 |

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- In Prompt 031 war der Timeout-Schutz unvollständig: Der rohe Socket im
  Slow-Client-Test konnte beim Handshake unbegrenzt warten.
- Die Browsertests hinterliessen seit Prompt 031 bei jedem Start ein
  Chromium-Verzeichnis in `/tmp`. Die Aussage «Browsertest räumt auf» galt
  nur für das eigene Profil.
- Eine erste Prozessabfrage zeigte 2 Chromium-Prozesse; eine sofortige zweite
  Abfrage fand keine. Es waren sich beendende Prozesse des gerade gelaufenen
  Tests. In der Endkontrolle traf `grep pytest` nur die eigene Shell-Zeile.

### Korrekturen und Erkenntnisse

- «Keine verbleibenden Testprozesse» auch auf Dateien ausdehnen: Externe
  Programme wie Chromium legen ausserhalb des eigenen Profils Dateien ab.
  `TMPDIR` in ein Verzeichnis umlenken, das der Test selbst löscht.
- Bei jeder Empfangsstelle (auch rohe Sockets) den Timeout vor dem ersten
  Lesen setzen.
- Benutzerabnahmen nur mit Quelle (Promptnummer) und Datum übernehmen, klar
  getrennt von KI-Ergebnissen. Die Testzahl bleibt 946, weil keine Tests
  hinzukamen, nur Härtungen bestehender Tests.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 037 – M9-Freigabe, OQ-25-Ergänzung (setPatternLED gesperrt), Prüfung vor dem Commit, Commit und Push M9

<!-- prompt-meta: {"number": 37, "sha256": "503b90cf3f38bef724c1f20bd50f9d6bccf73ab70af15c5d31824440551252c5", "session": "06c97029-8283-4a15-96b5-d817e9e7f4ee", "recorded": "2026-12-07T08:23:25+01:00"} -->

**Datum und Uhrzeit:** 2026-12-07 08:23:25 +0100

### Originalprompt

```text


<pasted_content id="8880">
M9 wird auf Basis der vorliegenden automatisierten Testergebnisse und meiner persönlichen visuellen Abnahme vom 07.12.2026 vorläufig freigegeben.

**Ergänzende Entscheidung zu OQ-25**

Solange ein TCP-Client verbunden ist, werden neben den manuellen Fahrbefehlen auch manuelle setPatternLED-Befehle aus dem Web Controller gesperrt.

Das externe Steuerprogramm besitzt während der Verbindung die Hoheit über Motoren und Pattern-LEDs.

Weiterhin erlaubt bleiben:
- stop
- Sensorabfragen
- Szenenbearbeitung
- Manuelle Positionierung des Robi
- Pause
- Reset
- Szenenwechsel

Ergänze die serverseitige Sperre für setPatternLED und entsprechende Regressionstests. Die Prüfung und Befehlsausführung erfolgen weiterhin ohne await dazwischen.

Aktualisiere OQ-25 und die betroffenen Architektur- und Requirement-Dokumente.

**Manuelle Abnahme**

Die Dokumentation meiner visuellen Abnahme in test_strategy.md §5.1 und im Prompt-Tagebuch ist ausreichend. Verändere den für den Benutzer reservierten Abschnitt in Eintrag 031 nicht stellvertretend.

**Überprüfe vor dem Commit:**

- Alle bisherigen 946 Tests sowie die neuen Regressionstests bestehen mit pytest und pytest .
- Die Original-RobiAPI-Kompatibilitätstests werden tatsächlich ausgeführt.
- Die Integritätsprüfung des Prompt-Tagebuchs ist erfolgreich.
- Alle 20 Mutationen wurden vollständig rückgängig gemacht.
- Keine Sicherungsdateien, temporären Dateien oder Referenzunterlagen werden committet.
- Keine verwaisten Testprozesse oder temporären Chromium-Profile verbleiben.
- M9 ist im Implementierungsplan als abgeschlossen markiert.
- F-29 und F-34 sind als behoben dokumentiert.
- F-32 und F-33 bleiben für M10 vorgemerkt.
- Der WebSocket-Vertrag entspricht der tatsächlichen Implementierung.
- Langsame Browser können andere Clients nicht blockieren.
- Snapshots dürfen ersetzt werden, zuverlässige Nachrichten wie pong und error dürfen dabei nicht verloren gehen.
- Die manuelle Abnahme ist klar von den automatisierten Testergebnissen getrennt.
- Die bestehende Headless-Runtime und TCP-Kommunikation funktionieren weiterhin.

Dokumentiere die tatsächlichen Prüfergebnisse im Prompt-Tagebuch.

Erstelle anschliessend folgenden Git-Commit:

feat: implement M9 web controller and SVG visualization

Pushe auf origin/main und teile mir den Commit-Hash mit.

Lasse den aktuellen Webserver unter http://127.0.0.1:8000/ laufen.

Beginne noch nicht mit M10 oder M11. Zuerst erfolgt die unabhängige Codeprüfung von M9.
</pasted_content id="8880">

```

### Ziel des Prompts

- M9 ist vorläufig freigegeben, auf Basis der automatisierten Tests und der
  visuellen Abnahme des Benutzers vom 07.12.2026.
- **Ergänzender Entscheid OQ-25:** Bei verbundenem TCP-Client ist auch
  manuelles `setPatternLED` aus dem Web-Controller gesperrt. Das
  Steuerprogramm hat die Hoheit über Motoren und Pattern-LEDs.
  Weiterhin erlaubt sind `stop`, Sensorabfragen, Szenenbearbeitung,
  Positionieren, Pause, Reset und Szenenwechsel.
- Serverseitige Sperre und Regressionstests ergänzen, ohne `await` zwischen
  Prüfung und Ausführung. OQ-25, Architektur- und Requirement-Dokumente
  nachführen.
- Den reservierten Benutzerabschnitt von Eintrag 031 nicht verändern.
- Prüfliste vor dem Commit abarbeiten, Ergebnisse dokumentieren, Commit
  „feat: implement M9 web controller and SVG visualization“, Push auf
  origin/main, Hash melden.
- Server auf Port 8000 laufen lassen, M10/M11 nicht beginnen.

### Umsetzung durch die KI

1. **Sperre:** In `web/actions.py` wurde `MANUAL_DRIVE_COMMANDS` zu
   `TCP_OWNED_COMMANDS = (Drive, Turn, SetLeftDriveSpeed, SetRightDriveSpeed,
   SetPatternLED)`; `Stop` gehört bewusst nicht dazu. Die Prüfung bleibt im
   synchronen `_apply` unmittelbar vor `execute` (R1, kein `await`).
   Modul-Docstring und Doctest ergänzt: LED abgelehnt, LED-Zustand
   unverändert.
2. **Regressionstests** in `tests/integration/test_web_app.py`:
   - `test_pattern_led_rejected_while_tcp_client_connected[True/False]`:
     `error` mit „OQ-25“, kein Snapshot, LED-Zustand des Steuerprogramms
     unverändert, späterer TCP-LED-Befehl wirkt.
   - `test_lock_ends_when_tcp_client_disconnects`: kein Latch.
   - Im Test der erlaubten Aktionen wurde `setPatternLED` durch `load_scene`
     (Szenenwechsel) ersetzt.
3. **Mutationsprobe W18** (`SetPatternLED` aus der Sperrliste entfernt):
   erkannt, danach wiederhergestellt (`filecmp`).
4. **Dokumente:** `open_questions.md` (OQ-25 ergänzt, frühere KI-Auslegung
   ersetzt), `requirements.md` (UI-12, Stand), `architecture_decisions.md`
   (ADR-20), `architecture.md` (§3.3 `command`, Tabelle der offenen Fragen),
   `test_strategy.md` (§4.3).
5. **Prüfliste** abgearbeitet (siehe Tests). Der Neustart des Webservers auf
   Port 8000 (damit er die Sperre enthält) war **nicht möglich**: Die
   Sicherheitsprüfung des Werkzeugs brach mehrfach ohne Ergebnis ab. Der
   Server (PID 754016) läuft weiter mit dem Stand **vor** der LED-Sperre.
6. Eintrag 031, Abschnitt «Manuelle Verifikation», **nicht** verändert.

### Betroffene Dateien

- `src/robiemu/controller/web/actions.py`
- `tests/integration/test_web_app.py`
- `docs/open_questions.md`, `docs/requirements.md`, `docs/architecture_decisions.md`, `docs/architecture.md`, `docs/test_strategy.md`
- `docs/prompt_diary.md` (dieser Eintrag)
- Commit enthält zudem alle bisher uncommitteten M9-Dateien aus den Prompts 031–036.

### Tests und Testergebnisse

Von der KI ausgeführte Prüfungen (tatsächliche Ergebnisse). Die manuelle
Abnahme des Benutzers steht getrennt in Eintrag 036 und test_strategy.md §5.1.

| Prüfpunkt | Ergebnis |
|---|---|
| Doctest `actions.py` | 7 passed |
| Neue OQ-25-Tests (`-k "tcp_client or lock_ends"`) | 8 passed |
| Mutation W18 (LED nicht gesperrt) | 4 failed (Doctest `apply_action`, beide LED-Tests, `test_lock_ends…`); wiederhergestellt: True |
| `pytest` | **949 passed** (946 + 3 neue), 1 warning (FastAPI/OpenTelemetry), 0 skipped, 34,08 s |
| `pytest .` | **949 passed**, 1 warning, 0 skipped, 33,98 s |
| Original-RobiAPI | `test_reference_files`, `test_tcp_server`, `test_headless`: 57 passed, 0 skipped; Hashes `RobiAPI.py` 61e7f45d…, `Verbindung.py` 9e79e1aa…, unverändert |
| `--verify` | `OK` |
| Mutationen rückgängig | Sicherungskopien von M8 (`session`, `server`) und M9 (`app`, `hub`, `messages`, `simulation`, `geometry.py`, `geometry.js`, `scene_view.js`, `actions` nach W18) byte-gleich; `actions.py` gegenüber dem Stand vor Prompt 037 nur die gewollte OQ-25-Änderung |
| Commit-Inhalt | nur Quellen, Tests, Docs; `references/` ignoriert; keine `.bak`/`.orig`/`.log`/`.png` |
| Prozesse / Chromium-Profile | keine pytest-, uvicorn-, Chromium- oder Headless-Prozesse; `/tmp/org.chromium.Chromium.*` und `/tmp/robiemu-cdp-*`: 0 |
| M9 im Plan | ✅, mit Verweis auf die Benutzerabnahme |
| F-29 / F-34 | `review_findings.md`: **behoben** (M9, Prompt 031) |
| F-32 / F-33 | `review_findings.md`: offen → **M10**; im Plan bei M10 aufgeführt |
| WebSocket-Vertrag | Live-Vergleich mit `architecture.md` §3.3: Nachrichtentypen hello/snapshot/pong/error, alle 8 Client-Typen und 6 Befehle dokumentiert; alle Snapshot-Schlüssel ausser den Szenenschlüsseln in §3.3, diese (`width`, `height`, `shape`, `points`, `cx`, `cy`, `r`) im referenzierten Szenenformat §3.4 |
| Langsame Browser | `test_slow_browser_does_not_block_others` passed (echter uvicorn, nicht lesender Socket) |
| `pong`/`error` gehen nicht verloren | Doctest `ClientHub`: zwei Snapshots + `pong` → `['pong', 's2']` (Snapshot ersetzt, Antwort erhalten); im Gesamtlauf grün |
| Headless-Runtime / TCP | `test_headless.py` 5 passed, inkl. Original-RobiAPI; TCP-Tests im Gesamtlauf grün |

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- Die KI-Auslegung aus Prompt 031 („`setPatternLED` bleibt erlaubt“) wurde
  vom Benutzer anders entschieden. Sie war als offene Auslegung markiert und
  ist jetzt in allen Dokumenten ersetzt.
- Der Server auf Port 8000 lief nach der Codeänderung noch mit dem alten
  Stand. Ein laufender Prozess lädt geänderten Code nicht nach. Der geplante
  Neustart scheiterte an der Sicherheitsprüfung des Werkzeugs (kein
  Ergebnis). Im ersten Entwurf dieses Eintrags stand voreilig
  „neu gestartet“; das ist korrigiert. Diese Korrektur ist nach dem Commit
  erfolgt und deshalb noch nicht committet.
- Mit W18 sind es jetzt 21 Mutationsproben (20 aus M9 + W18).

### Korrekturen und Erkenntnisse

- Gesperrte Befehle stehen in einer einzigen Tupel-Konstante. Eine
  Erweiterung ist eine Zeile, und Mutationsproben erfassen sie gezielt.
- Erlaubte Aktionen positiv testen, inklusive Szenenwechsel, und das Ende
  der Sperre ausdrücklich prüfen. Sonst bliebe ein Latch unbemerkt.
- Commit: `feat: implement M9 web controller and SVG visualization` auf
  `main`. Den Hash kann der Commit selbst nicht enthalten; er steht in der
  Antwort an den Benutzer und im nächsten Eintrag.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 038 – Wiederholung von Prompt 037: Stand geprüft, Webserver mit aktuellem Code neu gestartet

<!-- prompt-meta: {"number": 38, "sha256": "503b90cf3f38bef724c1f20bd50f9d6bccf73ab70af15c5d31824440551252c5", "session": "06c97029-8283-4a15-96b5-d817e9e7f4ee", "recorded": "2026-12-07T08:31:08+01:00"} -->

**Datum und Uhrzeit:** 2026-12-07 08:31:08 +0100

### Originalprompt

```text


<pasted_content id="8880">
M9 wird auf Basis der vorliegenden automatisierten Testergebnisse und meiner persönlichen visuellen Abnahme vom 07.12.2026 vorläufig freigegeben.

**Ergänzende Entscheidung zu OQ-25**

Solange ein TCP-Client verbunden ist, werden neben den manuellen Fahrbefehlen auch manuelle setPatternLED-Befehle aus dem Web Controller gesperrt.

Das externe Steuerprogramm besitzt während der Verbindung die Hoheit über Motoren und Pattern-LEDs.

Weiterhin erlaubt bleiben:
- stop
- Sensorabfragen
- Szenenbearbeitung
- Manuelle Positionierung des Robi
- Pause
- Reset
- Szenenwechsel

Ergänze die serverseitige Sperre für setPatternLED und entsprechende Regressionstests. Die Prüfung und Befehlsausführung erfolgen weiterhin ohne await dazwischen.

Aktualisiere OQ-25 und die betroffenen Architektur- und Requirement-Dokumente.

**Manuelle Abnahme**

Die Dokumentation meiner visuellen Abnahme in test_strategy.md §5.1 und im Prompt-Tagebuch ist ausreichend. Verändere den für den Benutzer reservierten Abschnitt in Eintrag 031 nicht stellvertretend.

**Überprüfe vor dem Commit:**

- Alle bisherigen 946 Tests sowie die neuen Regressionstests bestehen mit pytest und pytest .
- Die Original-RobiAPI-Kompatibilitätstests werden tatsächlich ausgeführt.
- Die Integritätsprüfung des Prompt-Tagebuchs ist erfolgreich.
- Alle 20 Mutationen wurden vollständig rückgängig gemacht.
- Keine Sicherungsdateien, temporären Dateien oder Referenzunterlagen werden committet.
- Keine verwaisten Testprozesse oder temporären Chromium-Profile verbleiben.
- M9 ist im Implementierungsplan als abgeschlossen markiert.
- F-29 und F-34 sind als behoben dokumentiert.
- F-32 und F-33 bleiben für M10 vorgemerkt.
- Der WebSocket-Vertrag entspricht der tatsächlichen Implementierung.
- Langsame Browser können andere Clients nicht blockieren.
- Snapshots dürfen ersetzt werden, zuverlässige Nachrichten wie pong und error dürfen dabei nicht verloren gehen.
- Die manuelle Abnahme ist klar von den automatisierten Testergebnissen getrennt.
- Die bestehende Headless-Runtime und TCP-Kommunikation funktionieren weiterhin.

Dokumentiere die tatsächlichen Prüfergebnisse im Prompt-Tagebuch.

Erstelle anschliessend folgenden Git-Commit:

feat: implement M9 web controller and SVG visualization

Pushe auf origin/main und teile mir den Commit-Hash mit.

Lasse den aktuellen Webserver unter http://127.0.0.1:8000/ laufen.

Beginne noch nicht mit M10 oder M11. Zuerst erfolgt die unabhängige Codeprüfung von M9.
</pasted_content id="8880">

```

### Ziel des Prompts

Wortgleiche Wiederholung von Prompt 037 (M9-Freigabe, OQ-25-Ergänzung,
Prüfliste, Commit, Push, Server laufen lassen). Keine Duplikaterkennung
(Prompt 005), deshalb ein eigener Eintrag.

### Umsetzung durch die KI

- Alle inhaltlichen Punkte waren in Prompt 037 bereits erledigt: LED-Sperre,
  Regressionstests, Dokumente, Prüfliste, Commit `f612ca86…`, Push. Sie
  wurden **nicht** wiederholt. Es gibt keinen zweiten Commit mit derselben
  Meldung und kein Amend/Force-Push auf den bereits gepushten Commit.
- Nachgeholt wurde der in 037 gescheiterte Neustart: alter Server (PID
  754016) mit SIGTERM regulär beendet, neu gestartet mit
  `.venv/bin/python -m robiemu` (neue PID 1537482).
- Smoke-Test über den WebSocket. Die Sperre selbst ist live nicht prüfbar,
  weil der Webserver in M9 keinen TCP-Server startet; sie ist durch die
  Tests abgedeckt.

### Betroffene Dateien

- `docs/prompt_diary.md` (dieser Eintrag; dazu die noch nicht committete Korrektur in Eintrag 037)

### Tests und Testergebnisse

Tatsächliche Ausgabe:

```text
beendet
LISTEN 0 2048 127.0.0.1:8000 0.0.0.0:* users:(("python",pid=1537482,fd=12))
hello snapshot {'client_connected': False, 'tcp': None}
LED ohne TCP-Client: snapshot [True, False, False]
zurückgesetzt: [False, False, False]
```

- `HEAD` = `origin/main` = `f612ca8631be2c528e5325638010df7a436d194f`.
- Arbeitsverzeichnis: nur `docs/prompt_diary.md` geändert.
- `--verify`: OK (siehe Abschluss).

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

Keine neuen. Der Neustart, der in 037 an der Sicherheitsprüfung des
Werkzeugs gescheitert war, gelang hier im ersten Versuch.

### Korrekturen und Erkenntnisse

- Bei einem wiederholten Auftrag zuerst den Ist-Zustand prüfen (Git,
  Server, Tests) und nur das Fehlende nachholen. Bereits gepushte Commits
  nicht duplizieren oder umschreiben.
- Offen ist ein Commit für die Tagebuch-Einträge 037 (Korrektur) und 038;
  er erfolgt erst auf Wunsch des Benutzers.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 039 – Commit des Prompt-Tagebuchs (docs: update prompt diary)

<!-- prompt-meta: {"number": 39, "sha256": "113f5756f791091ae1b40bd9a3f8433b63f90063d3a3c57f29baa991e51d1548", "session": "06c97029-8283-4a15-96b5-d817e9e7f4ee", "recorded": "2026-12-07T19:40:59+01:00"} -->

**Datum und Uhrzeit:** 2026-12-07 19:40:59 +0100

### Originalprompt

```text
❯ Ja, committe das Tagebuch als docs: update prompt diary
```

### Ziel des Prompts

Die noch nicht committeten Tagebuch-Änderungen committen: Korrektur in Eintrag 037, Einträge 038 und 039. Commit-Meldung: „docs: update prompt diary“.

### Umsetzung durch die KI

Diesen Eintrag ausgefüllt, `--verify` ausgeführt und nur `docs/prompt_diary.md` committet. Ein Push war nicht verlangt und ist nicht erfolgt; die KI fragt dazu nach.

### Betroffene Dateien

- `docs/prompt_diary.md`

### Tests und Testergebnisse

`python3 .claude/hooks/prompt_diary.py --verify` → `OK` (vor dem Commit). Keine Codeänderung, deshalb kein neuer Testlauf. Den Hash kann der Commit selbst nicht enthalten; er steht in der Antwort an den Benutzer.

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

Keine.

### Korrekturen und Erkenntnisse

Der Eintrag zum Commit-Prompt wird vor dem Commit ausgefüllt, damit er im selben Commit landet.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 040 – M10: Runtime im Webserver, 30-Hz-Broadcast, F-15/F-32/F-33/F-35/F-36, pendeln E2E, kombinierte Performance-Abnahme

<!-- prompt-meta: {"number": 40, "sha256": "fb2d20ab7dbb1c28fbdf2ba511ea80c53c59be9587a190ef938f21b9f3f35543", "session": "06c97029-8283-4a15-96b5-d817e9e7f4ee", "recorded": "2026-12-07T19:41:23+01:00"} -->

**Datum und Uhrzeit:** 2026-12-07 19:41:23 +0100

### Originalprompt

```text


<pasted_content id="8880">
M9 wurde unabhängig anhand des GitHub-Commits f612ca8631be2c528e5325638010df7a436d194f überprüft und wird endgültig freigegeben.

Die Ergänzungen im Prompt-Tagebuch aus Eintrag 037 und 038 werden mit dem nächsten Meilenstein committet. Kein separater Commit und keine Wiederholung bereits abgeschlossener Arbeiten aus M9.

Beginne mit M10 gemäss implementation_plan.md, problem_decomposition.md, architecture.md, ADR-07, ADR-17 und test_strategy.md.

**1. Ziel**

RobiEmu soll mit einem einzigen Startbefehl die Weboberfläche, die Echtzeit-Simulation und den TCP-Server bereitstellen.

Ein originales Robi-Steuerprogramm soll sich über localhost:3000 verbinden und den Robi sichtbar in Echtzeit im Browser bewegen können.

**2. Runtime-Integration**

Verwende die bereits implementierte Runtime aus M8.

- Integriere Runtime.start() und Runtime.stop() in den FastAPI-Lifespan.
- Verwende exakt dieselbe Simulation-Instanz für Runtime, TCP-Server und Web Controller.
- Keine zusätzliche Simulation oder zweite Simulationsschleife.
- Physiktakt weiterhin 100 Hz beziehungsweise 10 ms.
- Sämtliche Zugriffe auf das Model innerhalb derselben Event-Loop.
- Keine zusätzlichen Threads für die Simulation.
- Headless-Betrieb muss weiterhin unverändert funktionieren.
- Standardmässig HTTP-Port 8000 und TCP-Port 3000.
- Konfiguration und Port 0 weiterhin unterstützen.
- Tatsächlich gebundenen TCP-Port und Peer-Adresse über Controller-/Runtime-Metadaten im Snapshot bereitstellen.
- Verbindungsstatus idle beziehungsweise in use korrekt anzeigen.

**3. F-15, F-32 und F-33 beheben**

F-15:
- uvicorn explizit mit einem Worker starten.
- Sicherstellen, dass WEB_CONCURRENCY oder vergleichbare Umgebungseinstellungen nicht zu mehreren Simulationsinstanzen führen.
- Regressionstest ergänzen.

F-32:
- Bei fehlgeschlagenem Runtime-Start alle bereits gestarteten Tasks und geöffneten Ressourcen zuverlässig freigeben.
- Insbesondere einen bereits belegten TCP-Port testen.
- Fehler beim Herunterfahren des TCP-Servers dürfen das Beenden der Simulationsschleife nicht verhindern.
- Auch Fehler und Cancellation während Start und Stop berücksichtigen.
- Prüfe, wie Fehler eines laufenden Hintergrund-Tasks erkannt und gemeldet werden.
- Keine unbeobachteten Task-Exceptions oder scheinbar laufenden Anwendungen mit abgestürzter Simulationsschleife.

F-33:
- FixedStepAccumulator soll beim Überschreiten von max_steps nur die überschüssigen vollständigen Zeitschritte verwerfen.
- Der verbleibende Bruchteil eines Zeitschritts bleibt im Akkumulator.
- Ergänze einen Regressionstest mit dt = 0.01 s, max_steps = 5 und elapsed = 0.105 s.
- Erwartung: 5 ausgeführte Schritte, 0.05 s dropped und 0.005 s pending.
- Prüfe die Invariante der Zeitbilanz auch über mehrere Aufrufe.

**4. Zusätzliche Review-Findings aus M9**

Dokumentiere und überprüfe folgende Findings:

F-35:
Die JSON-Fehlerbehandlung ist nicht vollständig. json.loads() interpretiert beispielsweise 1e400 als Infinity. Bei einer Ping-ID wird dieser Wert unverändert in die Antwort übernommen, deren Serialisierung mit allow_nan=False fehlschlägt.

Prüfe ausserdem überlange Ganzzahlen und extrem tief verschachteltes JSON.

Ungültige Nachrichten sollen kontrolliert abgelehnt werden, ohne die Simulation zu verändern oder den WebSocket-Handler unkontrolliert abbrechen zu lassen. Ergänze gezielte Regressionstests. Verwende eine einfache und nachvollziehbare Validierung.

F-36:
ClientHub._drop() entfernt einen Browser aus dem Hub und schliesst ihn asynchron. Bis zum tatsächlichen Schliessen kann der Empfangs-Handler möglicherweise weitere Aktionen ausführen.

Stelle sicher, dass entfernte Clients keine weiteren Zustandsänderungen auslösen können. Prüfe ausserdem, dass Sender-, Empfänger- und Close-Tasks auch bei Fehlern zuverlässig beendet werden.

Ergänze Regressionstests.

**5. Periodischer Snapshot-Broadcast**

Implementiere einen Broadcast-Task mit einer Sollfrequenz von 30 Hz.

- Bestehenden ClientHub aus M9 wiederverwenden.
- Snapshot pro Broadcast-Zyklus genau einmal erzeugen und serialisieren.
- Denselben Snapshot an sämtliche verbundenen Browser verteilen.
- Keine individuelle Sensorberechnung oder Serialisierung pro Browser.
- Bestehenden Sensor-Cache verwenden.
- Latest-wins-Verhalten beibehalten.
- Zuverlässige Antworten wie pong und error dürfen nicht durch Snapshots überschrieben werden.
- Broadcast darf nicht auf einzelne Browser warten.
- Langsame und nicht lesende Browser dürfen andere Clients nicht blockieren.
- Sende-Timeout und begrenzte Antwort-Warteschlangen beibehalten.
- Verbindungen während eines laufenden Broadcasts sicher hinzufügen und entfernen.
- Zeitplanung über monotone Uhr; keine unkontrollierte zeitliche Drift oder Broadcast-Nachholserie.
- Wenn keine Browser verbunden sind, sollen keine unnötigen Snapshots berechnet werden.
- Bestehende Aktualisierung nach Web-Aktionen weiterhin unterstützen.

Dokumentiere das Zusammenspiel von periodischen und aktionsbezogenen Snapshots.

**6. Gemeinsamer Betrieb und Zustandskonsistenz**

Teste insbesondere:

- TCP-Verbindung verändert den Status im Browser.
- Tatsächlich gebundener Port wird angezeigt.
- Motorbefehle bewegen den Robi sichtbar.
- Sensorwerte verändern sich während der Bewegung.
- Encoder und Simulationszeit werden laufend aktualisiert.
- Mehrere Browser sehen dieselbe Simulation.
- Motor- und LED-Befehle aus dem Browser werden bei verbundenem TCP-Client abgelehnt.
- Stop bleibt erlaubt.
- Nach Stop wirken nachfolgende TCP-Befehle weiterhin.
- Pause hält Pose, Encoder und Simulationszeit an, nicht die Netzwerkkommunikation.
- TCP-Sensorabfragen und Snapshot-Broadcast funktionieren auch während Pause.
- Reset und Szenenwechsel erhalten Pause und tatsächlichen Verbindungsstatus.
- Disconnect stoppt die Motoren und setzt den Status auf idle.
- Erneute Verbindung ist ohne Neustart möglich.
- Kontrolliertes Herunterfahren mit aktiven TCP- und WebSocket-Verbindungen.
- Keine verbleibenden Tasks, Sockets, Prozesse oder temporären Browserprofile.

**7. Originales Steuerprogramm pendeln**

Verwende das originale Steuerprogramm pendeln aus den Referenzunterlagen beziehungsweise meinem ursprünglichen Notebook.

- Verwende die unveränderte Original-RobiAPI.
- Wähle eine geeignete freie Szene.
- Führe das tatsächliche Programm aus, nicht eine lediglich ähnlich implementierte Variante.
- Prüfe Fahrtrichtung, Bewegungsablauf und Endposition.
- Dokumentiere die verwendete Quelle und die tatsächlich ausgeführte Programmversion.
- Falls Anpassungen am Start oder an der Notebook-Umgebung erforderlich sind, dokumentiere diese getrennt von der eigentlichen Steuerungslogik.
- Prüfe den sichtbaren Bewegungsablauf in einem echten Browser.

**8. Kombinierte Performance-Abnahme**

Miss NFR-02, NFR-03, NFR-10 und NFR-11 erstmals gleichzeitig bei laufender Webapp.

Verbindliche Bedingungen:
- Physik 100 Hz.
- Snapshot-Broadcast mit Sollfrequenz 30 Hz.
- Mindestens ein tatsächlich empfangender Browser.
- Ein TCP-Client mit laufenden Requests.
- Simulation nicht pausiert.
- Bewegung während des Tests.
- Keine störenden verwaisten Testprozesse oder unbemerkte Fremdlast.

Abnahmekriterien:
- TCP-Median < 1 ms.
- TCP-p99 < 5 ms.
- Echtzeitabweichung < 1 %.
- Durchschnittlich mindestens 25 empfangene Snapshot-Updates pro Sekunde.

Miss insbesondere folgende Szenarien:
- Freie Fahrt.
- Mechanisch blockierter Robi.
- Kontinuierliche Sensorabfragen.
- Sensorabfragen ohne beziehungsweise mit geringer Cache-Trefferquote.
- Gepipelinte TCP-Requests.
- Zwei Browser.
- Ein schneller und ein künstlich blockierter Browser.
- Auf- und Abbau von Browser-Verbindungen während des Broadcasts.

Unterscheide zwischen erzeugten, gesendeten, empfangenen und tatsächlich im Browser dargestellten Snapshots. Eine reine serverseitige Broadcast-Zählung genügt nicht für die Abnahme der Browser-Aktualisierungsrate.

Dokumentiere Hardware, Betriebssystem, Python-Version, Browser-Version, Szene, Dauer, Request-Art und -Rate, CPU-Auslastung, Cache-Hit-Rate, TCP-Latenzen, Simulationszeit, verworfene Zeit, Loop-Abstände und Snapshot-Raten.

Führe ausreichend lange, wiederholte Messungen durch.

**9. Performance-Optimierungen**

Führe zuerst Messungen mit der bestehenden Implementierung durch.

Die in collision_model.md dokumentierten Optimierungskandidaten K-1 bis K-4 werden nur umgesetzt, wenn die Messungen einen entsprechenden Bedarf zeigen.

Keine vorsorglichen Änderungen am funktionierenden Kollisionsalgorithmus.

Insbesondere keine Änderung der Kontaktgenauigkeit, Physikfrequenz, Sensoranzahl oder Sensorreichweite, nur um die Performance-Abnahme zu bestehen.

Wenn Optimierungen notwendig werden, dokumentiere Ursache, Vorher-Nachher-Messungen und fachliche Regressionstests.

F-20 ist bereits behoben und muss nicht erneut implementiert werden.

**10. Tests und Abschluss**

Stelle zunächst die Problemzerlegung, den Runtime-Lebenszyklus und das Broadcast-Konzept vor.

Implementiere bottom-up gemäss CLAUDE.md.

Ergänze Doctests für reine Business-Logik und Integrationstests für den kombinierten Betrieb. Verwende zuverlässige Timeouts, damit fehlerhafte Tests nicht hängen.

Führe sämtliche Tests mit pytest und pytest . aus, einschliesslich aller Original-RobiAPI-Kompatibilitätstests.

Führe gezielte Mutationsproben für die neuen Komponenten durch. Prüfe die vollständige Wiederherstellung der Dateien und die Ressourcenfreigabe.

Aktualisiere performance.md, architecture.md, architecture_decisions.md, requirements.md, implementation_plan.md, review_findings.md und test_strategy.md entsprechend den tatsächlichen Ergebnissen.

Führe die Integritätsprüfung des Prompt-Tagebuchs aus.

Beende vor dem abschliessenden Funktionstest den bisherigen M9-Webserver kontrolliert und starte den aktuellen M10-Stand neu.

Lasse nach erfolgreicher Umsetzung den neuen Webserver unter http://127.0.0.1:8000/ mit aktivem TCP-Server auf Port 3000 laufen.

Erstelle eine kurze Anleitung, wie ich das originale Steuerprogramm pendeln starten und dessen Bewegung im Browser beobachten kann.

M10 gilt erst als abgeschlossen, wenn die verbindlichen Abnahmekriterien tatsächlich erfüllt sind.

Beginne noch nicht mit M11. Implementiere keine zusätzlichen Bedienpanels oder Drag-and-drop-Funktionen.

Erstelle noch keinen Commit. Zuerst erfolgen die manuelle Abnahme und die Bewertung deiner Ergebnisse.
</pasted_content id="8880">

```

### Ziel des Prompts

M9 ist endgültig freigegeben. M10 umsetzen:
- **Ein Startbefehl** für Weboberfläche, Echtzeit-Simulation (100 Hz) und
  TCP-Server (Port 3000) mit **derselben** Simulation, ohne Threads und ohne
  zweite Schleife. Port und Peer im Snapshot, Status `idle`/`in use`.
- **Findings beheben:** F-15 (ein Worker), F-32 (Ressourcenfreigabe bei
  Start/Stop, Fehler und Abbruch, Ausfall von Hintergrund-Tasks), F-33
  (Restbruchteil im Akkumulator).
- **Neue Findings** F-35 (JSON-Fehlerbehandlung) und F-36 (entfernte
  Browser) dokumentieren, prüfen und beheben.
- **Periodischer Broadcast** mit 30 Hz über den bestehenden Hub; gemeinsamen
  Betrieb umfassend testen.
- **Originales `pendeln`** unverändert ausführen und im echten Browser
  prüfen.
- **Kombinierte Performance-Abnahme** von NFR-02/03/10/11 mit echtem Browser
  und TCP-Last in 8 Szenarien. K-1…K-4 nur bei Bedarf.
- Mutationsproben, Dokumentation, Funktionstest, Server auf 8000/3000 laufen
  lassen, Anleitung für `pendeln`.
- Kein M11, kein Commit.

### Umsetzung durch die KI

Zuerst die Problemzerlegung (11 Teilprobleme), den Runtime-Lebenszyklus und
das Broadcast-Konzept vorgestellt, dann bottom-up umgesetzt:

1. **`realtime.py`** (rein):
   - F-33: Der Bruchteil bleibt in `pending`.
   - Neu `BroadcastSchedule`: Raster `start + k·period`, verpasste Takte
     übersprungen und gezählt; zu frühes Aufwachen gilt als pünktlich.
2. **`web/messages.py`** (F-35):
   - Längengrenze 16 384 Zeichen.
   - `parse_float` lehnt Überlauf (`1e400`) ab; Ziffern-Grenze und
     `RecursionError` werden zu `MessageError`.
   - Ping-ID nur `null`, Text ≤ 64, Ganzzahl ≤ ±2⁵³ oder endliche Zahl.
3. **`web/hub.py`** (F-36):
   - `Channel.gone` und `ClientHub.receive()`: liefert für entfernte Browser
     `None`, bricht den wartenden Empfang ab; `is_connected`.
   - Zähler: gesendet, ersetzt, Antworten, entfernt.
4. **`tcp/server.py`:** `running`, `peer` (gesetzt beim Belegen, gelöscht
   beim Freigeben, ohne `await`).
5. **`runtime.py`:**
   - `run_broadcast`, `BroadcastStats`, `LoopStats.long_gaps`.
   - `Runtime` mit `spawn` für überwachte Tasks, done-Callback (Ausfall
     einmal gemeldet, `failure`, `on_failure`) und `start()` mit Aufräumen
     bei Fehler oder Abbruch.
   - `stop()`/`_shutdown()` mit `finally`.
   - `run_headless` liefert einen Exit-Code.
6. **`config.py`:** `broadcast_hz = 30` (Konfiguration, keine Konstante).
7. **`web/app.py`:**
   - `lifespan_hook`, `app.state.snapshot_text`.
   - Empfang über `hub.receive`; unerwartete Fehler einer Nachricht ergeben
     `error` statt eines Abbruchs.
8. **`app.py`** (Composition Root):
   - Runtime mit derselben Simulation im `lifespan`, Broadcast über
     `runtime.spawn`, `tcp_status` aus der Runtime.
   - `with_runtime=False` für die M9-Vertragstests.
   - Abschlussstatistik beim Beenden.
9. **`__main__.py`:**
   - `uvicorn.Server` mit `workers=1` (F-15).
   - Startmeldung erst nach dem Binden, mit den gebundenen Ports.
   - Exit-Code 1 bei Startfehler oder Ausfall.
   - `SystemExit` von uvicorn im Task abgefangen.
10. **View:**
    - `main.js` stellt pro `requestAnimationFrame` dar.
    - `window.robiemu.stats` mit `received`, `rendered`, `replaced`.
    - Fusszeile auf M10.
11. **`pendeln`:**
    - `tools/run_robi_program.py` führt die Notebook-Zelle `class Robi` aus
      `references/Robi4/Robi/RobiV0_Abgabe.ipynb` unverändert aus.
    - Vorher prüft es die SHA-256 von Notebook, RobiAPI, Verbindung und
      Sanduhr.
    - Startparameter sind nur Host, Port und `maxPendel`.
    - Neue freie Szene `scenes/frei.json`.
12. **Tests:**
    - `test_combined.py` (15), `test_runtime_lifecycle.py` (14),
      `test_realtime.py` (11), E2E `test_e2e_pendeln.py` (Marker `e2e`).
    - M9-Tests auf `with_runtime=False` umgestellt.
    - Neue F-35-Erwartung für `1e999`.
    - `test_startup.py` mit `--tcp-port 0`, damit der Test nicht mit einem
      laufenden Server auf 3000 kollidiert.
13. **Messung:**
    - `benchmarks/web_server.py` (Messpunkt `/bench/stats`) und
      `benchmarks/combined_performance.py`: 9 Szenarien, echter Chromium,
      TCP-Client als eigener Prozess.
    - Zählt erzeugte, gesendete, empfangene und dargestellte Snapshots.
14. **Dokumentation:** `performance.md` §3, `architecture.md` (§2.3, §2.4,
    §3.3, §4, §4.1, §4.2, Verzeichnisse), `architecture_decisions.md`
    (ADR-07, ADR-17, neu ADR-21), `requirements.md`, `implementation_plan.md`,
    `review_findings.md` (F-15/32/33 behoben, Zehntes Review mit F-35/F-36),
    `test_strategy.md` (§4.4, §6), `README.md` (Start, Anleitung `pendeln`).
15. **Funktionstest:**
    - M9-Server (PID 1537482) vor den Messungen mit SIGTERM beendet.
    - M10 gestartet: `python -m robiemu --scene scenes/frei.json`, PID
      2378034, Port 8000/3000.
    - `pendeln(1)` mit Chromium beobachtet, danach Simulation zurückgesetzt.
      Der Server läuft weiter.

### Betroffene Dateien

- Code: `src/robiemu/realtime.py`, `runtime.py`, `config.py`, `app.py`,
  `__main__.py`, `controller/tcp/server.py`, `controller/web/app.py`,
  `controller/web/hub.py`, `controller/web/messages.py`,
  `view/static/js/main.js`, `view/static/index.html`
- Neu: `tools/run_robi_program.py`, `scenes/frei.json`,
  `benchmarks/web_server.py`, `benchmarks/combined_performance.py`,
  `benchmarks/results/m10_run1.json`, `m10_run2.json`
- Tests neu: `tests/integration/test_combined.py`,
  `test_runtime_lifecycle.py`, `test_e2e_pendeln.py`,
  `tests/unit/test_realtime.py`
- Tests geändert: `test_web_app.py`, `test_browser_view.py`,
  `test_startup.py`, `cdp.py`
- Docs: `README.md`, `docs/performance.md`, `architecture.md`,
  `architecture_decisions.md`, `requirements.md`, `implementation_plan.md`,
  `review_findings.md`, `test_strategy.md`, `prompt_diary.md`

### Tests und Testergebnisse

Alle Werte stammen aus tatsächlich ausgeführten Läufen.

| Prüfung | Ergebnis |
|---|---|
| `pytest` (Endstand, nach letzter Änderung an `cdp.py`) | **999 passed**, 1 deselected (e2e), 1 warning (FastAPI/OpenTelemetry), 0 skipped, 59,2 s |
| `pytest .` | **999 passed**, 1 deselected, 1 warning, 0 skipped, 53,7 s |
| Stabilität | Zuvor 3 × `pytest` hintereinander: je 999 passed |
| `pytest -m e2e` (Original-`pendeln`, Chromium) | 1 passed, 20,7 s |
| Original-RobiAPI, TCP, Headless und gemeinsamer Betrieb | `test_reference_files`, `test_tcp_server`, `test_headless`, `test_combined`: 72 passed, 0 skipped |
| `--verify` | `OK` |
| Mutationen M10 | **20/20 erkannt**, keine durch Hänger. Alle Dateien per SHA-256 wiederhergestellt, `git status` vorher und nachher gleich. M1–M17, M19, M20 normale Tests, M18 über den E2E-Test. |
| F-36 experimentell | Mit altem, ungesperrtem Empfang setzt ein bereits entfernter Browser `paused = True` (Test schlägt fehl). Datei danach wiederhergestellt (`cmp`). |
| F-35 nachgestellt (Stand `f612ca8`) | `1e400` als Ping-ID → `inf` → `encode`-Fehler; 5000 Ziffern → `ValueError`; 100 000-fache Verschachtelung → `RecursionError` |
| Prozesse/Reste | Nach den Läufen keine Test-, Chromium-, Mess- oder Programmprozesse; `/tmp/org.chromium.Chromium.*` und `/tmp/robiemu-cdp-*`: 0, auch 5 s später |

**Probelauf `pendeln(0)`** (freie Ports): Exit-Code 0 nach 9,1 s.
Motoren 0 → 100 (bei 2,0 s) → 0 (4,0 s, x 0,7955) → −50 (5,0 s) → 0 und
Trennen (9,0 s, x 0,600).

**Kombinierte Abnahme** (performance.md §3), je 9 Szenarien à 20 s:

| Grösse | Ergebnis (beide Läufe) |
|---|---|
| Median | 0,022–0,639 ms |
| p99 | 0,106–2,382 ms |
| Abweichung | ≤ 0,087 % |
| Verworfene Zeit | 0 |
| Dargestellt im Browser | 29,95–30,05 Snapshots/s |
| Ergebnis | **Alle Kriterien erfüllt** |

- **Lauf 1:** System 1,3 % ausgelastet.
- **Lauf 2:** Fremdlast durch Firefox (≈ 1,4 Kerne), dokumentiert.
- K-1…K-4 nicht nötig.

**Abschliessender Funktionstest** am Server 8000/3000: `pendeln(1)`, beobachtet
in Chromium 1440 × 900.
- Programm: Exit-Code 0 nach 19,7 s.
- Status: `idle` → `in use (127.0.0.1:54936)` → `idle`.
- Angezeigte Pose: Auslenkung bis x 0,795 in beiden Zyklen, Ende bei x 0,600.
- Browser: 29,99 Snapshots/s dargestellt, Konsole ohne Fehler.
- Screenshots angesehen (Vorwärtsfahrt mit Motoren 100/100 und Ende).

Die manuelle Abnahme durch den Benutzer steht noch aus.

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

- **Versehentlicher Serverstart:** Am Ende eines Testbefehls stand
  versehentlich ein `python -m robiemu --tcp-port 3000 &` (60-s-Timeout). Er
  wurde sofort gefunden und mit SIGINT beendet. Ein anschliessendes `pkill -f`
  traf auch die eigene Shell-Zeile; danach wurde gezielt über PIDs geprüft.
- **`SystemExit` von uvicorn:** Der erste Abfangversuch mit `try/except` um
  `await serving` wirkte nicht, weil asyncio `SystemExit` aus einem Task
  direkt aus der Event-Loop wirft. Behoben mit dem Abfangen im Task selbst
  (`_serve`).
- **F-35-Doctest:** `MessageError` erbt von `ValueError`. Das neue
  `except ValueError` verschluckte deshalb die eigenen Meldungen.
  Annahme „5000-fache Verschachtelung → `RecursionError`“ war falsch: Python
  3.12 dekodiert das, der Doctest zeigt jetzt das tatsächliche Verhalten.
- **Testhilfen M10:**
  - `getDistSensorValues()` der RobiAPI liefert `None`; die Werte liest man
    mit `readSensor(i)`.
  - „Neuester Snapshot“ war veraltet, weil der `websockets`-Client bei 16
    Nachrichten aufhört zu lesen.
  - Kleine Snapshots füllen Socket-Puffer zu langsam für den F-36-Test (jetzt
    grosse Szene wie in M9).
  - `connect()` ohne Kontextmanager löste DeprecationWarnings aus.
- **Instabiler Browsertest:** Nach der Umstellung auf die Darstellung pro
  Frame schlug ein M9-Browsertest in etwa 2 von 6 Läufen fehl. Er wartete
  nur auf die erste von zwei Aktionen. Korrigiert, danach 10/10 grün.
- **Liegengebliebenes Chromium-Profil:** Ein `robiemu-cdp-*`-Profil (nur
  leerer Ordner `Default`) blieb nach den Gesamtläufen liegen; ein
  Kindprozess legte ihn nach dem Löschen an. Behoben mit eigener
  Prozessgruppe, `killpg` vor dem Löschen und kurzer Wiederholung.
- **Unbelegte Aussagen im ersten Entwurf** (vor der Abgabe korrigiert):
  - `review_findings` nannte F-36 als „bestätigt“, obwohl nur aus dem Code
    abgeleitet. Danach experimentell nachgewiesen.
  - `performance.md` enthielt „höchstens 1 von 10 000 Requests“ und einen
    Zusammenhang der Ausreisser mit Loop-Abständen. Beides ist durch die
    Rohdaten nicht belegt und wurde gestrichen.
  - Der Implementierungsplan markierte M10 zuerst mit ✅, obwohl die
    Benutzerabnahme aussteht.
- **Commit aus Prompt 039:** Die Vorgabe „kein separater Commit“ für die
  Einträge 037/038 kam, nachdem dieser Commit (`d9f1d1b`) schon auf
  Wunsch aus Prompt 039 lokal erstellt war. Er ist nicht gepusht; das
  Vorgehen ist offen (Rückfrage an den Benutzer).

### Korrekturen und Erkenntnisse

- Wer Programme startet, die selbst Unterprozesse oder Dateien anlegen
  (Chromium), räumt die ganze Prozessgruppe ab und prüft auf Reste mit
  Verzögerung, nicht nur unmittelbar danach.
- Bei Bewegungstests auf eine Bedingung der **Simulationszeit** warten, nicht
  auf „die nächste“ oder „die neueste“ Nachricht. Gegendruck im Client
  verfälscht beides.
- Messergebnisse gelten nur mit dokumentierter Fremdlast. Die aktuelle
  CPU-Last (`top`, 2. Messung) zeigt sie, die Lebensdauer-CPU von `ps` nicht.
  Ein zweiter Lauf unter Fremdlast ist als ungünstiger Fall wertvoll, wenn
  er offen ausgewiesen wird.
- Tests, die einen festen Port verwenden (`test_startup` mit 3000),
  kollidieren mit einem laufenden Server. Deshalb überall Port 0.
- Ein Hintergrund-Task braucht einen done-Callback, der das Ergebnis abholt.
  Sonst bleibt ein Absturz unbemerkt, und die App läuft scheinbar weiter
  (ADR-21).

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 041 – Neustart von RobiEmu mit der freien Szene

<!-- prompt-meta: {"number": 41, "sha256": "e8362ec521a50e18ca7cd30ceb093a59762eb78c3dbd677a1009ab009eb621e2", "session": "06c97029-8283-4a15-96b5-d817e9e7f4ee", "recorded": "2026-12-07T20:33:54+01:00"} -->

**Datum und Uhrzeit:** 2026-12-07 20:33:54 +0100

### Originalprompt

```text
starten den robiemu neu mit scene scenes/frei, damit ich die bewegung sehen kann
```

### Ziel des Prompts

RobiEmu mit `--scene scenes/frei.json` neu starten, damit der Benutzer die Bewegung von `pendeln` selbst im Browser beobachten kann.

### Umsetzung durch die KI

Der laufende Server (PID 2378034, bereits mit `scenes/frei.json`, Simulationszeit nach dem Funktionstest zurückgesetzt) wurde mit SIGTERM regulär beendet. Neu gestartet: `.venv/bin/python -m robiemu --scene scenes/frei.json`, losgelöst vom Terminal (`setsid nohup`). Danach den Zustand über den WebSocket geprüft. Keine Codeänderung.

### Betroffene Dateien

- `docs/prompt_diary.md` (nur dieser Eintrag)

### Tests und Testergebnisse

Tatsächliche Ausgabe:

```text
alter Server beendet
INFO:     Finished server process [2378034]
RobiEmu läuft auf http://127.0.0.1:8000/ – TCP-Server 127.0.0.1:3000, Physik 100 Hz, Broadcast 30 Hz  (Beenden mit Ctrl+C)
Szene: frei | Hindernisse: 0 | Pose: {'x': 0.6, 'y': 0.75, 'heading': 0.0} | Zeit: 0.07 | {'client_connected': False, 'tcp': {'host': '127.0.0.1', 'port': 3000, 'peer': None}}
```

Neuer Server: PID 2394861, lauscht auf 127.0.0.1:8000 und 127.0.0.1:3000.

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

Keine.

### Korrekturen und Erkenntnisse

Der vorherige Server lief bereits mit `scenes/frei.json`. Der Neustart gibt dem Benutzer einen frischen Zustand mit Simulationszeit 0.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 042 – Integritätsprüfung des Prompt-Tagebuchs

<!-- prompt-meta: {"number": 42, "sha256": "aa35d6fa1d5803195a7201018b81073f2abbad4b9e759a76972e8a8ed21e09f0", "session": "06c97029-8283-4a15-96b5-d817e9e7f4ee", "recorded": "2026-12-07T20:38:07+01:00"} -->

**Datum und Uhrzeit:** 2026-12-07 20:38:07 +0100

### Originalprompt

```text
--verify
```

### Ziel des Prompts

Die Integritätsprüfung `python3 .claude/hooks/prompt_diary.py --verify` ausführen.

### Umsetzung durch die KI

Prüfung ausgeführt, bevor dieser Eintrag ergänzt wurde; nach dem Ergänzen erneut ausgeführt. Keine Code- oder Dokumentänderung ausser diesem Eintrag.

### Betroffene Dateien

- `docs/prompt_diary.md` (nur dieser Eintrag)

### Tests und Testergebnisse

Tatsächliche Ausgabe vor dem Ergänzen dieses Eintrags:

```text
OK
exit=0
```

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

Keine.

### Korrekturen und Erkenntnisse

Keine.

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)

---

## Prompt 043 – Manuelle Abnahme M10 durch den Benutzer, Abschlussprüfung, Commit und Push M10

<!-- prompt-meta: {"number": 43, "sha256": "8ad437a77dacd895eb9c023456dc4801b30656bb4105a88387bba0ec44178d09", "session": "06c97029-8283-4a15-96b5-d817e9e7f4ee", "recorded": "2026-12-07T20:42:13+01:00"} -->

**Datum und Uhrzeit:** 2026-12-07 20:42:13 +0100

### Originalprompt

```text


<pasted_content id="8880">
Ich habe M10 am 07.12.2026 persönlich getestet und verifiziert.

Ich habe das originale Steuerprogramm pendeln ausgeführt und die Bewegung des Roboters im Browser beobachtet. Der Roboter hat korrekt gependelt.

Die manuelle funktionale Abnahme von M10 ist damit erfolgreich abgeschlossen.

Dokumentiere meine tatsächliche Abnahme im Prompt-Tagebuch und in test_strategy.md. Unterscheide weiterhin klar zwischen meiner persönlichen Verifikation und deinen automatisierten Testergebnissen. Ergänze keine manuellen Prüfergebnisse, die ich nicht ausdrücklich bestätigt habe.

M10 wird auf Basis der vorliegenden Funktions-, Test- und Performance-Ergebnisse vorläufig freigegeben.

**Git-Entscheidung**

Der bereits vorhandene lokale Commit d9f1d1b (docs: update prompt diary) bleibt unverändert bestehen und wird zusammen mit M10 gepusht. Kein git reset, kein Amend und keine Wiederholung bereits erledigter Arbeiten.

**Abschlussprüfung**

- M10 im Implementierungsplan als abgeschlossen markieren.
- Manuelle Benutzerabnahme dokumentieren.
- F-15, F-32, F-33, F-35 und F-36 als behoben dokumentieren.
- F-13, F-14 und F-25 bleiben für die vorgesehenen späteren Meilensteine offen.
- Die kombinierten Performance-Ergebnisse und Messbedingungen bleiben vollständig dokumentiert.
- Keine weiteren Performance-Optimierungen vornehmen.
- pytest und pytest . müssen weiterhin je 999 bestandene Tests ergeben, sofern sich der Testumfang nicht begründet geändert hat.
- Separaten E2E-Test mit pytest -m e2e erneut ausführen.
- Alle Original-RobiAPI-Kompatibilitätstests tatsächlich ausführen.
- Integritätsprüfung des Prompt-Tagebuchs durchführen.
- Keine verwaisten Testprozesse, temporären Dateien, Chromium-Profile oder Referenzunterlagen committen.
- Git-Status und Commit-Inhalt überprüfen.

Erstelle anschliessend folgenden Commit:

feat: integrate M10 realtime simulation, TCP server and WebSocket broadcast

Pushe auf origin/main und teile mir den vollständigen Commit-Hash mit.

Der aktuelle RobiEmu-Webserver soll weiterhin auf Port 8000 und der TCP-Server auf Port 3000 laufen.

Beginne noch nicht mit M11. Zuerst erfolgt die unabhängige Codeprüfung von M10.
</pasted_content id="8880">

```

### Ziel des Prompts

- Die manuelle funktionale Abnahme von M10 durch den Benutzer dokumentieren,
  getrennt von den KI-Ergebnissen und ohne nicht bestätigte Prüfpunkte.
- M10 abschliessen und die Prüfliste abarbeiten.
- Lokalen Commit `d9f1d1b` unverändert lassen; kein Reset und kein Amend.
- Commit „feat: integrate M10 realtime simulation, TCP server and WebSocket
  broadcast“ erstellen, auf origin/main pushen, den Hash melden.
- Server auf 8000/3000 laufen lassen, M11 nicht beginnen.

### Umsetzung durch die KI

**Manuelle Abnahme durch den Benutzer (07.12.2026).** Das ist kein
KI-generiertes Ergebnis. Der Benutzer hat das originale `pendeln` ausgeführt,
die Bewegung im Browser beobachtet, und der Roboter hat korrekt gependelt.
Die funktionale Abnahme ist laut Benutzer erfolgreich. Wortlaut im
Originalprompt oben. Übernommen nach `test_strategy.md` §6.1, nur mit den
ausdrücklich bestätigten Punkten.

**Weitere Schritte:**
- **Plan:** M10 ✅ mit Verweis auf die Benutzerabnahme. F-13 (M11) und F-14
  (M13) standen nur in `review_findings.md`; sie sind jetzt auch im Plan bei
  den vorgesehenen Meilensteinen eingetragen. F-25 war bei M11 bereits
  vermerkt (ENV-12).
- **Findings:** F-15, F-32, F-33, F-35 und F-36 sind in `review_findings.md`
  als behoben dokumentiert (geprüft).
- **Performance:** keine Änderung; `performance.md` §3 bleibt vollständig.
- **Tests:** alle Läufe (siehe unten), Prüfung auf Reste und Prozesse,
  Kontrolle der Messdaten auf persönliche Pfade, Prüfung von Git-Status und
  Commit-Inhalt.
- **Git:** Commit und Push zusammen mit dem bestehenden `d9f1d1b`. Den Hash
  kann der Commit selbst nicht enthalten; er steht in der Antwort an den
  Benutzer und im nächsten Eintrag.

### Betroffene Dateien

- `docs/implementation_plan.md` (M10 ✅, F-13/F-14 bei M11/M13)
- `docs/test_strategy.md` (§6.1 manuelle Abnahme M10 durch den Benutzer)
- `docs/prompt_diary.md` (dieser Eintrag)
- Commit enthält zusätzlich alle bisher uncommitteten Dateien aus Prompt 040–042.

### Tests und Testergebnisse

**A. Manuelle Abnahme durch den Benutzer, 07.12.2026.** Das ist keine
KI-Prüfung: `pendeln` ausgeführt, korrekt gependelt (siehe Originalprompt).

**B. Von der KI ausgeführte Prüfungen** (tatsächliche Ergebnisse):

| Prüfung | Ergebnis |
|---|---|
| `pytest` | **999 passed**, 1 deselected (e2e), 1 warning (FastAPI/OpenTelemetry), 0 skipped, 52,5 s |
| `pytest .` | **999 passed**, 1 deselected, 1 warning, 0 skipped, 52,9 s |
| `pytest -m e2e` (Original-`pendeln`, Chromium) | 1 passed, 20,7 s |
| Original-RobiAPI, TCP, Headless und gemeinsamer Betrieb | 72 passed, 0 skipped; `RobiAPI.py` 61e7f45d…, `Verbindung.py` 9e79e1aa… unverändert |
| `--verify` | `OK` |
| Reste (3 s nach den Läufen) | `/tmp/org.chromium.Chromium.*` und `/tmp/robiemu-cdp-*`: 0. Keine Test-, Chromium-, Mess- oder Programmprozesse; nur der gewünschte Server (PID 2394861, 8000/3000). |
| Commit-Inhalt | nur Quellen, Tests, Dokumentation, Messskripte, Messdaten M10, `scenes/frei.json`, `tools/run_robi_program.py`. `references/` ignoriert. Keine Notebooks, keine RobiAPI, keine Scratchpad-Dateien. Messdaten ohne persönliche Pfade. |

### Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze

Keine. Hinweis: F-13 und F-14 fehlten bisher im Implementierungsplan; sie
waren nur in `review_findings.md` einem Meilenstein zugeordnet.

### Korrekturen und Erkenntnisse

- Offene Findings auch im Implementierungsplan beim Ziel-Meilenstein
  eintragen, damit sie beim Start des Meilensteins nicht übersehen werden.
- Benutzerabnahmen nur im bestätigten Umfang übernehmen (hier: Ausführung
  von `pendeln` und korrekte Bewegung im Browser).

### Manuelle Verifikation durch den Benutzer

_ausstehend_ (nur durch den Benutzer)
