# RobiEmu

Emulator für den Schulroboter **Robi** – Projektarbeit im OST-Modul
*AI-Assisted Programming*.

> **Status:** Meilenstein **M0** abgeschlossen: Projektgerüst und minimaler
> Webserver (Startseite + WebSocket-Verbindungstest). Robotersimulation und
> TCP-Schnittstelle folgen ab M1 (siehe
> [`docs/implementation_plan.md`](docs/implementation_plan.md)).

## Architektur in Kürze

MVC als lokal gehostete Webapp (Details: [`docs/architecture.md`](docs/architecture.md)):

- **Model** (`src/robiemu/model/`): Simulation in reinem Python (ab M1)
- **View** (`src/robiemu/view/static/`): HTML, CSS, Vanilla JavaScript im Browser
- **Controller** (`src/robiemu/controller/`): Web-Controller (FastAPI, WebSocket)
  und TCP-Controller für die Robi-Steuerprogramme (ab M7)

## Projektstruktur

```text
robiemu/
├── pyproject.toml               # Paket, Abhängigkeiten, pytest-Konfiguration
├── CLAUDE.md                    # Persistente Projektanweisungen für Claude Code
├── src/robiemu/
│   ├── __main__.py              # Start: python -m robiemu
│   ├── app.py                   # Composition Root
│   ├── config.py                # Einstellungen, Kommandozeile
│   ├── model/                   # Simulation: Geometrie, Szene, Robot, Kinematik, Kollision, Sensoren, Fassade
│   ├── controller/
│   │   ├── web/                 # FastAPI-App, WebSocket, Nachrichten
│   │   └── tcp/                 # TCP-Schnittstelle (ab M7)
│   └── view/static/             # index.html, css/, js/
├── examples/headless_demo.py   # Simulation ohne Webserver (M6)
├── tests/
│   ├── architecture/            # Abhängigkeitsregeln, Doctest-Pflicht
│   ├── integration/             # Webserver, WebSocket, Programmstart
│   └── test_prompt_diary_hook.py
├── docs/                        # Anforderungen, Architektur, ADRs, Kollisionsmodell, Pläne, Prompt-Tagebuch
└── .claude/                     # Hook für das Prompt-Tagebuch
```

## Installation

Voraussetzung: **Python 3.12 oder neuer**.

```bash
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -e ".[dev]"              # Anwendung + Testwerkzeuge
```

## Starten

```bash
python -m robiemu                    # danach im Browser: http://127.0.0.1:8000/
python -m robiemu --http-port 9000   # anderer Port
python -m robiemu --help             # alle Optionen
```

Beenden mit `Ctrl+C`. Auf der Startseite zeigt das Panel „Verbindung zum
Server“, ob die WebSocket-Verbindung steht („verbunden“), welche
Server-Version läuft und wie lange ein Ping hin und zurück dauert.

## Headless-Demo (ohne Webserver)

Zeigt die Simulation im Terminal: Der Robi fährt auf eine Wand zu, bleibt an
ihr stehen (die Zeit läuft weiter, Position und Encoder bleiben gleich), fährt
zurück, danach wird die Simulation zurückgesetzt.

```bash
python examples/headless_demo.py
```

## Tests ausführen

```bash
pytest                               # Doctests, Unit-, Integrations- und Architekturtests
pytest -m e2e                        # End-to-End-Tests mit Steuerprogrammen (ab M12)
```

`pytest` sammelt die Doctests in `src/` und im Hook unter `.claude/hooks/`
automatisch (Konfiguration in `pyproject.toml`).

## Prompt-Tagebuch

Alle Prompts an Claude Code werden in
[`docs/prompt_diary.md`](docs/prompt_diary.md) vollständig, unverändert und
fortlaufend nummeriert dokumentiert. Die Erfassung erfolgt automatisch über
einen `UserPromptSubmit`-Hook. Die Integrität der Originalprompts lässt sich
jederzeit prüfen:

```bash
python3 .claude/hooks/prompt_diary.py --verify
```

Der Hook läuft unter Linux/macOS (`fcntl`) und Windows (`msvcrt`). Unter
Windows muss in `.claude/settings.json` gegebenenfalls `python3` durch
`python` bzw. `py` ersetzt werden, je nach Python-Installation. Das ist
nicht nativ unter Windows getestet, nur mit simuliertem `msvcrt`.
