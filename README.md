# RobiEmu

Emulator für den Schulroboter **Robi** – Projektarbeit im OST-Modul
*AI-Assisted Programming*.

> **Status:** M0–M10 umgesetzt (Gerüst, Simulation, Befehlsschicht,
> TCP-Protokoll, TCP-Server inkl. Optimierung M8.1, Web-Controller mit
> SVG-Darstellung, gemeinsamer Betrieb mit Echtzeit-Simulation und
> 30-Hz-Broadcast). NFR-02, NFR-03 und NFR-10 sind gleichzeitig erfüllt (siehe
> [`docs/performance.md`](docs/performance.md) §3). Bedienelemente folgen in
> M11 (siehe [`docs/implementation_plan.md`](docs/implementation_plan.md)).

## Architektur in Kürze

MVC als lokal gehostete Webapp (Details: [`docs/architecture.md`](docs/architecture.md)):

- **Model** (`src/robiemu/model/`): Simulation in reinem Python (ab M1)
- **View** (`src/robiemu/view/static/`): HTML, CSS, Vanilla JavaScript im Browser
- **Controller** (`src/robiemu/controller/`): Web-Controller (FastAPI, WebSocket)
  und TCP-Controller für die Robi-Steuerprogramme (M7/M8)

## Projektstruktur

```text
robiemu/
├── pyproject.toml               # Paket, Abhängigkeiten, pytest-Konfiguration
├── CLAUDE.md                    # Persistente Projektanweisungen für Claude Code
├── src/robiemu/
│   ├── __main__.py              # Start: python -m robiemu
│   ├── app.py                   # Composition Root
│   ├── config.py                # Einstellungen, Kommandozeile
│   ├── runtime.py               # Simulation in Echtzeit + TCP-Server (headless, M8)
│   ├── realtime.py              # fester Zeitschritt gegen die Wanduhr
│   ├── model/                   # Simulation: Geometrie, Szene, Robot, Kinematik, Kollision, Sensoren, Fassade
│   ├── controller/
│   │   ├── web/                 # FastAPI-App, WebSocket-Vertrag, Aktionen, Zustellung an Browser (M9)
│   │   └── tcp/                 # Protokoll, Sitzung, asyncio-TCP-Server (M7/M8)
│   └── view/static/             # index.html, css/, js/ (SVG-Spielfeld, M9)
├── examples/headless_demo.py   # Simulation ohne Webserver (M6)
├── benchmarks/                  # TCP-Performance-Messung (M8), Messszenen, Rohdaten
├── tests/
│   ├── architecture/            # Abhängigkeitsregeln, Doctest-Pflicht
│   ├── integration/             # Webserver, WebSocket, echter Browser (Chromium), TCP-Server mit Original-RobiAPI
│   ├── view/                    # JS-Unit-Tests der View (node --test, optional)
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
python -m robiemu                    # Browser: http://127.0.0.1:8000/, Steuerprogramme: localhost:3000
python -m robiemu --scene scenes/frei.json   # freie Szene ohne Hindernisse
python -m robiemu --http-port 9000 --tcp-port 0   # andere Ports (0 = frei wählen, wird ausgegeben)
python -m robiemu --help             # alle Optionen
```

Ein Befehl startet Weboberfläche, Echtzeit-Simulation (100 Hz) und
TCP-Server in einem Prozess. Die Startmeldung erscheint erst, wenn beide
Ports gebunden sind, z. B.
`RobiEmu läuft auf http://127.0.0.1:8000/ – TCP-Server 127.0.0.1:3000, Physik 100 Hz, Broadcast 30 Hz`.
Ist ein Port belegt, endet der Start mit einer Fehlermeldung (Exit-Code 1).
Beenden mit `Ctrl+C`: Laufzeit, Abweichung der Simulationszeit und
Broadcast-Statistik werden ausgegeben. Die Startseite zeigt:

- das **Spielfeld** als SVG: Randwände, grüne Bodenmarkierungen, lila
  Hindernisse, den Robi mit Rädern, Fahrtrichtungspfeil, Kollisionskreis,
  den 2 Bodensensoren (Quadrate in der gemessenen Bodenfarbe) und den 8
  Distanzsensoren mit Strahlen bis zum Trefferpunkt (roter Punkt) bzw.
  gestrichelt bis zum Ende des Messbereichs. Ein Distanzsensor in einem
  Hindernis wird rot markiert und hat keinen Strahl (SEN-11).
- in der Kopfzeile den Status der **WebSocket**-Verbindung und des
  **TCP-Servers** („TCP 127.0.0.1:3000 · idle“ bzw. „· in use (Peer)“).
  Der Zustand wird 30-mal pro Sekunde aktualisiert.
- rechts Szene, Simulationszeit, Pose, Motoren und Kollisionsstatus sowie
  Server-Version, Ping und den letzten Fehler. Sensor-Tabelle, LEDs und
  Bedienelemente folgen in M11.

Mit `--scene datei.json` startet eine eigene Szene. Ohne Bedienelemente
(M11) lassen sich Aktionen in der Browserkonsole testen, z. B.
`robiemu.send({type: "move_object", id: "robot", x: 1.0, y: 0.4})` oder
`robiemu.send({type: "reset"})` (Vertrag: `docs/architecture.md` §3.3).

## Originales Steuerprogramm `pendeln` im Browser beobachten (M10)

Voraussetzung: Die Referenzunterlagen (`RobiV0_Abgabe.ipynb`, `RobiAPI.py`,
`Verbindung.py`, `Sanduhr.py`) liegen unverändert in `references/Robi4/Robi/`.

1. RobiEmu starten (Terminal 1): `python -m robiemu --scene scenes/frei.json`
2. Im Browser http://127.0.0.1:8000/ öffnen. Kopfzeile: „TCP 127.0.0.1:3000 · idle“.
3. Programm starten (Terminal 2): `python tools/run_robi_program.py pendeln 5`

Das Skript führt die Notebook-Zelle mit `class Robi` unverändert aus und ruft
`Robi("localhost", 3000).pendeln(5)` auf. Im Browser wechselt der Status auf
„in use“. Der Robi wartet 2 s, fährt 2 s vorwärts (nach rechts, ≈ 20 cm),
steht 1 s, fährt 4 s mit halber Geschwindigkeit zurück und steht 3 s. Das
wiederholt er sechsmal (`maxPendel = 5`, Schleife bis `anzahlPendel <= 5`),
insgesamt rund 1 Minute. Danach endet er an der Startposition (x 0.600), der
Status wechselt auf „idle“.

## TCP-Server headless starten (M8) und mit der RobiAPI testen

Ohne Weboberfläche laufen Simulation (100 Hz) und TCP-Server mit
`--headless`. Die Schritte 2–5 gelten genauso für `python -m robiemu` mit
Weboberfläche.

**1. Server starten** (Terminal 1, im Projektverzeichnis, venv aktiv):

```bash
python -m robiemu --headless                       # 127.0.0.1:3000, Beispielszene
python -m robiemu --headless --tcp-port 0          # freien Port wählen lassen (wird ausgegeben)
python -m robiemu --headless --scene benchmarks/scenes/wall_contact.json --tcp-timeout 120
```

Die Ausgabe zeigt Adresse und Port, z. B.
`RobiEmu (headless) TCP-Server läuft auf 127.0.0.1:3000, Physik 100 Hz`.
Verbindungen, Abweisungen und Fehler erscheinen als Log-Zeilen.

**2. Original-RobiAPI verbinden** (Terminal 2, im Ordner mit `RobiAPI.py`
und `Verbindung.py`, z. B. `references/Robi4/Robi/`):

```python
from RobiAPI import RobiAPI

robi = RobiAPI("localhost", 3000, protokollierung=True)   # Port angeben: Default der RobiAPI ist 2000
robi.connect()                                             # Server-Log: "Steuerprogramm verbunden"
```

**3. Motorbefehle ausführen:**

```python
robi.drive(50)              # beide Motoren 50 %
robi.turn(30)               # an Ort drehen
robi.setLeftDriveSpeed(40)
robi.setRightDriveSpeed(20)
robi.stop()
robi.setPatternLED(0, 0, True)
```

**4. Sensorwerte abfragen:**

```python
robi.getDistSensorValues()
print(robi.sensorwerte)     # 10 Ganzzahlen: Boden 0/1, Distanz 2–9
print(robi.readSensor(2))   # einzelner Wert
```

**5. Verbindung trennen:**

```python
robi.drive(50)
robi.disconnect()           # Server stoppt die Motoren, Status wieder "idle"
```

Danach ist sofort eine neue Verbindung möglich. Eine zweite *gleichzeitige*
Verbindung wird abgewiesen. Nach 60 s ohne Request trennt der Server die
Verbindung. Den Server mit `Ctrl+C` beenden: Er gibt dann Laufzeit,
Physikschritte und die Abweichung der Simulationszeit aus.

## Performance messen

```bash
python benchmarks/combined_performance.py --out benchmarks/results/messung.json   # M10: Webapp + Browser + TCP
python benchmarks/tcp_performance.py --out benchmarks/results/messung.json        # M8: TCP headless
```

Die kombinierte Messung startet je Szenario einen Server, einen echten
Chromium (headless) und einen TCP-Client in eigenen Prozessen und misst
TCP-Antwortzeiten, Echtzeitabweichung sowie erzeugte, gesendete, empfangene
und im Browser dargestellte Snapshots.

Startet pro Szenario einen eigenen Server-Prozess und misst die Antwortzeiten
(Median, p95, p99, Maximum, Requests/s), die CPU-Auslastung, die Trefferquote
des Sensor-Caches und die Simulationszeit gegenüber der Laufzeit. Die
Rechenzeit im Model allein misst `python benchmarks/model_sensors.py
[--stage O0…O5]`. Vor dem Messen prüfen, dass keine anderen RobiEmu-Prozesse
laufen (`ps -ef | grep robiemu`). Ergebnisse und Auswertung:
[`docs/performance.md`](docs/performance.md).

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
pytest -m e2e                        # End-to-End mit dem originalen Steuerprogramm pendeln (≈ 20 s, braucht Chromium)
```

`pytest` sammelt die Doctests in `src/`, `benchmarks/` und im Hook unter
`.claude/hooks/` automatisch (Konfiguration in `pyproject.toml`).

Die TCP-Kompatibilitätstests verwenden die unveränderte Original-`RobiAPI`
(`RobiAPI.py`, `Verbindung.py`) aus `references/Robi4/Robi/`. Diese Dateien
gehören dem Dozenten und sind **nicht** Teil des Repositories, sie müssen
selbst dort abgelegt werden.
- Fehlen sie, werden diese Tests als übersprungen gemeldet (`pytest -rs`
  zeigt den Grund), alle anderen Tests laufen normal.
- Sind sie verändert, schlägt ein Test mit dem abweichenden SHA-256 fehl.
- Ein anderer Ablageort lässt sich mit `ROBIEMU_ROBI_DIR=/pfad pytest`
  angeben.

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
