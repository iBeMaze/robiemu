# CLAUDE.md – Projektanweisungen RobiEmu

RobiEmu ist ein Emulator für den Schulroboter **Robi**, entwickelt im
OST-Modul *AI-Assisted Programming*. Claude unterstützt bei Planung,
Implementierung, Dokumentation und Testing.

## Arbeitsweise

- **Top-down**: Schrittweise entwickeln – vom Gesamtsystem zu den Details.
  Erst Grobstruktur und Schnittstellen, dann Teilkomponenten.
- **Problem Decomposition vor der Implementierung**: Jede Aufgabe zuerst in
  klar abgegrenzte Teilprobleme zerlegen und diese dem Benutzer vorstellen,
  bevor Code geschrieben wird.
- **Keine Annahmen bei offenen Anforderungen**: Ungeklärte Anforderungen
  werden nicht eigenmächtig festgelegt, sondern beim Benutzer nachgefragt.
- **Testen und Überprüfen**: Jede Implementierung wird getestet und das
  Ergebnis überprüft, bevor sie als erledigt gilt.

## Code-Qualität

- Verständlicher, modularer und wartbarer Code.
- **KISS**, **DRY** und **Single Responsibility Principle**.
- Python **Type Hints** für alle Funktionen, Methoden und Attribute.
- Aussagekräftige **Docstrings** (Zweck, Parameter, Rückgabewert, Fehlerfälle).
- **Doctests** für sämtliche Funktionen und Methoden der Business-Logik.

## Architektur (festgelegt in Prompt 003)

Details: `docs/architecture.md`, Begründungen: `docs/architecture_decisions.md`,
Reihenfolge: `docs/implementation_plan.md`.

- **MVC als lokal gehostete Webapp.**
  - **Model** (`src/robiemu/model/`): gesamte Simulationslogik, also
    Roboterzustand, Kinematik, Sensorberechnung, Kollision und Umgebung.
  - **View** (`src/robiemu/view/static/`): HTML, CSS, Vanilla JS und
    SVG/Canvas. Zeigt nur an und erfasst Eingaben, **keine physikalischen
    Berechnungen im Frontend**.
  - **Controller** (`src/robiemu/controller/`): **TCP Controller** für die
    Robi-Steuerprogramme und **Web Controller** (FastAPI + WebSocket) für das
    Web-UI. Beide steuern dasselbe Model über die gemeinsame Befehlsschicht
    `controller/commands.py`.
- **Technologie:** Python für die gesamte Business-Logik, FastAPI als
  Webserver, WebSocket für den Simulationszustand, TCP-Sockets für die
  Steuerprogramme, Doctests für die Business-Logik.
- **Abhängigkeitsregel:** Alle Abhängigkeiten zeigen zum Model. Das Model
  importiert nur die Standardbibliothek. Es importiert kein `fastapi`,
  `asyncio`, `socket` und kein `time` und liest keine Uhr (`dt` wird
  übergeben). Das Model muss ohne UI und ohne Netzwerk entwickelt und
  getestet werden können.
- **Reine Logik getrennt von I/O:** Protokoll-Parsing (`tcp/protocol.py`) und
  WebSocket-Nachrichten (`web/messages.py`) sind reine Funktionen. Server und
  Handler bleiben dünn.
- **Eine asyncio-Event-Loop**, keine Threads. Die Simulation läuft in
  **Echtzeit** mit festem Zeitschritt.
- **Kompatibilität:** Die originalen `RobiAPI.py`/`Verbindung.py` müssen
  unverändert funktionieren. Jeder TCP-Request erhält genau eine Antwortzeile.
- **Werte aus offenen Fragen** (Sensoranzahl, Kennlinien, Port usw.) sind
  Konfiguration bzw. Profil-Daten, keine Konstanten im Code.
- **Vorgehen:** Entwurf top-down, Implementierung bottom-up entlang der
  Meilensteine. Ein Meilenstein ist erst abgeschlossen, wenn seine
  Abnahmekriterien mit echten Testläufen erfüllt sind.

## Tests

```bash
python3 -m doctest <datei>.py                # Doctests einer Datei
python3 -m unittest discover -s tests -v     # bestehende Hook-Tests
# ab Meilenstein M0 (geplant, siehe docs/test_strategy.md):
pytest                                       # Doctests + Unit + Integration
pytest -m e2e                                # End-to-End mit Steuerprogrammen (langsam)
```

Testergebnisse werden **nie erfunden** – nur tatsächlich ausgeführte Tests
mit ihrer echten Ausgabe werden berichtet.

## Prompt-Tagebuch (`docs/prompt_diary.md`)

- Jeder Benutzerprompt wird automatisch durch den `UserPromptSubmit`-Hook
  `.claude/hooks/prompt_diary.py` vollständig, unverändert und fortlaufend
  nummeriert erfasst (Nummerierung sessionübergreifend).
- **Nach jeder Bearbeitung** ergänzt Claude im zugehörigen Eintrag:
  Kurztitel, Ziel des Prompts, Umsetzung durch die KI, Betroffene Dateien,
  Tests und Testergebnisse, Fehler/Halluzinationen/fehlgeschlagene
  Lösungsansätze, Korrekturen und Erkenntnisse.
- Der Abschnitt **«Originalprompt»** und der `prompt-meta`-Kommentar dürfen
  **nie** verändert werden. Prüfung:
  `python3 .claude/hooks/prompt_diary.py --verify`
- Der Abschnitt **«Manuelle Verifikation durch den Benutzer»** wird
  ausschliesslich vom Benutzer ausgefüllt; Claude erfindet keine
  Benutzerbewertungen.
- Falls ein Prompt nicht automatisch erfasst wurde, wird er über das
  Hook-Skript nachgetragen (nicht von Hand), damit Format und Hash stimmen.
