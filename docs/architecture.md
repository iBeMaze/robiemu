# Architektur RobiEmu

> **Status:** Entwurf (Prompt 003), wartet auf Review durch den Benutzer.
> Begründungen: [`architecture_decisions.md`](architecture_decisions.md) (ADR-xx).
> Zerlegung: [`problem_decomposition.md`](problem_decomposition.md).

## 1. Überblick

RobiEmu ist eine **lokal gehostete Webapp** mit **MVC-Architektur**
(ADR-01). Ein einziger Python-Prozess enthält:

- das **Model** (Simulation, reines Python),
- zwei **Controller**: TCP für Steuerprogramme, Web für das Browser-UI,
- die **Runtime**: Echtzeittakt, Broadcast, Start.

Die **View** läuft im Browser (HTML, CSS, Vanilla JS, SVG). Sie erhält den
Zustand per WebSocket und rechnet selbst **keine** Physik.

```mermaid
flowchart LR
    subgraph Extern
        SP["Robi-Steuerprogramm<br/>(Robi.py / Notebook)<br/>RobiAPI + Verbindung"]
        BR["Browser<br/>View: HTML/CSS/JS + SVG"]
    end

    subgraph RobiEmu["RobiEmu-Prozess (eine asyncio-Event-Loop)"]
        direction LR
        subgraph C["Controller"]
            TCP["TCP Controller<br/>controller.tcp<br/>Parser · Formatter · Session"]
            WEB["Web Controller<br/>controller.web<br/>FastAPI · WebSocket · Messages"]
            CMD["Befehlsschicht<br/>controller.commands<br/>Command + execute()"]
        end
        subgraph M["Model (robiemu.model) – framework-frei"]
            SIM["Simulation (Fassade)"]
            ROB["Robot<br/>Profil · Zustand"]
            KIN["Kinematik"]
            SEN["Sensoren"]
            COL["Kollision"]
            ENV["Umgebung / Szene"]
            GEO["Geometrie"]
        end
        RT["Runtime (app)<br/>Sim-Loop · Broadcast · Config"]
    end

    SP -- "TCP :3000 ⚑OQ-08<br/>Textzeilen" --> TCP
    BR -- "HTTP GET /" --> WEB
    BR <-- "WebSocket /ws<br/>Snapshots ↓ · Aktionen ↑" --> WEB
    TCP --> CMD
    WEB --> CMD
    CMD --> SIM
    WEB -- "snapshot()" --> SIM
    RT -- "step(dt)" --> SIM
    RT -- "broadcast" --> WEB
    SIM --> ROB & KIN & SEN & COL & ENV
    SEN --> GEO
    COL --> GEO
    ENV --> GEO
    KIN --> GEO
```

**Abhängigkeitsregel (ADR-05):** Abhängigkeiten zeigen immer **zum Model**.
Das Model importiert weder `fastapi`, `asyncio`, `socket` noch `json`-I/O der
Controller und kennt keine Uhrzeit. Ein Architekturtest prüft das
automatisch (siehe [Teststrategie](test_strategy.md)).

## 2. Komponenten und Verantwortlichkeiten

### 2.1 Model – `robiemu.model`

| Modul | Verantwortung | Hängt ab von |
|-------|---------------|--------------|
| `geometry` | Vektoren, Pose, Transformationen, Strahl- und Schnitt-Tests | – |
| `environment` | Formen, Hindernisse (lila), Bodenmarkierungen (grün), Spielfeld, Szene; Objekte verschieben, drehen, entfernen | `geometry` |
| `scene_io` | Szene ↔ `dict` (JSON-kompatibel), Validierung | `environment` |
| `robot` | `RobotProfile` (unveränderliche Parameter), `RobotState` (Pose, Radgeschw., Encoder, LEDs), Befehlslogik (drive, turn, …, Begrenzung) | `geometry` |
| `profiles` | Vordefinierte Profile als Daten, z. B. `ROBI_V4_1` (10 Sensoren) ⚑ W-01 | `robot` |
| `kinematics` | Differentialantrieb: Pose nach `dt`, Encoder-Ticks | `geometry` |
| `collision` | Kollisionstest Robi ↔ Hindernisse/Wände, Bewegung blockieren | `geometry`, `environment` |
| `sensors` | Distanz-Raycast, Bodenfarbe, Kennlinien → Ganzzahlwerte | `geometry`, `environment`, `robot` |
| `simulation` | **Fassade**: hält Szene und Roboterzustand, `step(dt)`, Befehle, `sensor_values()`, `snapshot()`, Szenen-Bearbeitung, Status (verbunden, pausiert) | alle obigen |

### 2.2 Controller – `robiemu.controller`

| Modul | Verantwortung |
|-------|---------------|
| `commands` | Gemeinsame Befehlsdatentypen (`Drive`, `Turn`, `SetLeftSpeed`, `SetRightSpeed`, `Stop`, `GetSensorValues`, `SetPatternLed`) und `execute(cmd, sim)`. Beide Controller verwenden diese eine Schicht (ADR-06). |
| `tcp.protocol` | **Rein:** Zeilen aus Bytestrom lösen, Request → `Command` parsen (tolerant), Ergebnis → Antwortzeile formatieren. Unbekanntes → `ProtocolError` → leere Zeile (COM-08). |
| `tcp.server` | asyncio-TCP-Server: Verbindungsannahme, Ein-Verbindungs-Regel, Inaktivitäts-Timeout, `stop` beim Trennen, Status an Simulation melden. Enthält keine Protokolllogik. |
| `web.messages` | **Rein:** WebSocket-JSON ↔ `Command` bzw. UI-Aktion. Snapshot → JSON. |
| `web.app` | FastAPI-App-Factory: statische Dateien, `/ws`-Endpunkt, Client-Verwaltung für Broadcast. |

### 2.3 View – `robiemu/view/static`

| Datei | Verantwortung |
|-------|---------------|
| `index.html` | Layout: Spielfeld (SVG) + Seitenpanels |
| `css/style.css` | Gestaltung |
| `js/main.js` | Einstieg, verbindet die Module |
| `js/connection.js` | WebSocket: verbinden, Snapshots empfangen, Aktionen senden, Reconnect |
| `js/scene_view.js` | SVG-Darstellung von Spielfeld, Markierungen, Hindernissen, Robi, Sensorstrahlen, Spur |
| `js/panels.js` | Sensorwert-Tabelle, LEDs, Verbindung/Port, Motoren/Encoder |
| `js/interaction.js` | Maus/Tastatur → Aktionen (ziehen, drehen, entfernen, manuell fahren, Reset) |

Die View **speichert keinen eigenen Simulationszustand**. Sie zeigt immer den
letzten Snapshot an (Server ist die Autorität, ADR-07). Beim Ziehen sendet sie
nur die Zielposition. Ob die Position zulässig ist, entscheidet das Model.

### 2.4 Runtime – `robiemu.app`, `robiemu.config`, `robiemu.__main__`

- `config`: Einstellungen (TCP-Port, HTTP-Port, Physik-Takt, Broadcast-Takt,
  Profil, Startszene, Timeout) mit Defaults, überschreibbar per CLI.
- `app`: **Composition Root**. Erstellt Simulation, Web-App und TCP-Server
  und startet im FastAPI-`lifespan` die Simulationsschleife, den TCP-Server
  und den Broadcast als asyncio-Tasks.
- `__main__`: `python -m robiemu [--tcp-port 3000] [--http-port 8000] [--scene …]`.

## 3. Schnittstellen

### 3.1 Model-Fassade `Simulation` (Vertrag für beide Controller)

```python
class Simulation:
    def __init__(self, scene: Scene, profile: RobotProfile) -> None: ...

    # Zeit
    def step(self, dt: float) -> None: ...                 # dt in Sekunden

    # Robi-Befehle (aus TCP oder Web)
    def drive(self, speed: int) -> None: ...
    def turn(self, speed: int) -> None: ...
    def set_left_speed(self, speed: int) -> None: ...
    def set_right_speed(self, speed: int) -> None: ...
    def stop(self) -> None: ...
    def set_pattern_led(self, row: int, col: int, value: int) -> None: ...
    def sensor_values(self) -> list[int]: ...              # Länge = Anzahl Sensoren im Profil

    # Szene (nur Web)
    def move_object(self, object_id: str, x: float, y: float) -> None: ...
    def rotate_object(self, object_id: str, angle_deg: float) -> None: ...
    def remove_object(self, object_id: str) -> None: ...
    def load_scene(self, scene: Scene) -> None: ...
    def reset(self) -> None: ...
    def set_paused(self, paused: bool) -> None: ...        # z. B. während Robi gezogen wird

    # Status
    def set_client_connected(self, connected: bool) -> None: ...
    def snapshot(self) -> Snapshot: ...                     # unveränderliche Momentaufnahme
```

Einheiten im Model: **mm, Sekunden, Grad** an der Schnittstelle, intern Radiant.
Koordinatensystem: x nach rechts, y nach unten (wie SVG), Winkel 0° = Blick
nach +x, positiv im Uhrzeigersinn.

### 3.2 TCP-Protokoll (Controller ↔ Steuerprogramm)

Siehe [`robi_api.md`](robi_api.md) §3. Ablauf eines Requests:

```mermaid
sequenceDiagram
    participant P as Steuerprogramm (RobiAPI)
    participant S as tcp.server (Session)
    participant PR as tcp.protocol
    participant X as commands.execute
    participant M as Simulation
    P->>S: "getDistSensorValues\r\n"
    S->>PR: split_lines(buffer) → parse_request(line)
    PR-->>S: GetSensorValues()
    S->>X: execute(cmd, sim)
    X->>M: sensor_values()
    M-->>X: [120, 130, 2000, …]
    X-->>S: Ergebnis
    S->>PR: format_response(result)
    PR-->>S: "120 130 2000 …\r\n"
    S-->>P: Antwortzeile
    Note over S,M: Alles in derselben Event-Loop → keine Locks,<br/>Antwort ohne Wartezeit auf den nächsten Sim-Schritt
```

### 3.3 WebSocket-Vertrag (Controller ↔ View)

**Server → Browser** (`type: "snapshot"`, ca. 30 Hz, vollständiger Zustand, ADR-07):

```json
{
  "type": "snapshot",
  "time": 12.34,
  "robot": {
    "x": 500.0, "y": 400.0, "heading": 90.0,
    "left_speed": 10, "right_speed": 10,
    "encoders": [1234, 1230],
    "pattern_leds": [[0,1,0],[0,0,0],[1,1,1],[0,0,0]],
    "sensors": [
      {"index": 0, "kind": "floor",    "value": 120, "x": 520.0, "y": 380.0},
      {"index": 2, "kind": "distance", "value": 350, "x": 510.0, "y": 370.0,
       "hit": {"x": 510.0, "y": 20.0}}
    ],
    "outline": [[...], [...]]
  },
  "scene": {
    "arena": {"width": 2000, "height": 1500},
    "obstacles": [{"id": "o1", "shape": {"type": "circle", "cx": 300, "cy": 300, "r": 80}, "color": "#9b59b6"}],
    "markings":  [{"id": "m1", "shape": {"type": "polygon", "points": [[...]]}, "color": "#2ecc71"}]
  },
  "connection": {"state": "idle", "tcp_port": 3000, "peer": null},
  "paused": false
}
```

**Browser → Server** (Aktionen):

| `type` | Felder | Wirkung |
|--------|--------|---------|
| `command` | `name` (`drive`/`turn`/`setLeftDriveSpeed`/`setRightDriveSpeed`/`stop`/`setPatternLED`), `args` | gleiche Befehlsschicht wie TCP ⚑ OQ-25 |
| `move_object` | `id`, `x`, `y` | Objekt oder Robi (`id: "robot"`) verschieben |
| `rotate_object` | `id`, `angle` | drehen |
| `remove_object` | `id` | Hindernis bzw. Markierung entfernen |
| `set_paused` | `paused` | Simulation anhalten/fortsetzen (z. B. beim Ziehen des Robi) |
| `reset` | – | Startzustand der Szene |
| `load_scene` | `name` | vordefinierte Szene laden |

Ungültige Nachrichten werden verworfen und mit `{"type": "error", "message": …}`
beantwortet. Die Verbindung bleibt bestehen.

### 3.4 Szenen-Format (Datei, `scenes/*.json`)

```json
{
  "name": "kante_folgen",
  "arena": {"width": 2000, "height": 1500},
  "robot_start": {"x": 300, "y": 750, "heading": 0},
  "markings":  [{"id": "dunkel", "shape": {"type": "rect", "x": 1000, "y": 0, "w": 1000, "h": 1500}, "color": "#2ecc71"}],
  "obstacles": [{"id": "wand", "shape": {"type": "rect", "x": 0, "y": 0, "w": 2000, "h": 20}, "color": "#9b59b6"}]
}
```

## 4. Nebenläufigkeit und Zeit

```mermaid
flowchart TB
    subgraph Loop["asyncio-Event-Loop (uvicorn)"]
        T1["Task: Sim-Loop<br/>fester Schritt dt = 10 ms<br/>Akkumulator gegen Wanduhr"]
        T2["Task: Broadcast<br/>alle ~33 ms snapshot() → alle WS"]
        T3["TCP-Server<br/>pro Verbindung ein Handler-Task"]
        T4["FastAPI<br/>HTTP + WS-Handler"]
    end
    T1 & T2 & T3 & T4 --> SIM[(Simulation)]
```

- **Eine Event-Loop, keine Threads (ADR-02, ADR-03):** Alle Zugriffe auf die
  Simulation erfolgen sequenziell. Es braucht keine Locks, und Race Conditions
  sind ausgeschlossen.
- **Echtzeit (ENV-08, ADR-04):** Die Sim-Loop misst mit `time.monotonic()`
  die vergangene Zeit und führt so viele Schritte mit festem `dt` aus, wie
  aufgelaufen sind (Akkumulator). Das Model selbst kennt keine Uhr, `dt` wird
  übergeben.
- **Sofortige Antworten:** Befehle wirken sofort auf den Zustand. Sensorwerte
  werden bei der Abfrage aus der aktuellen Pose berechnet. Ein TCP-Request
  wartet nie auf den nächsten Sim-Schritt (NFR-02).
- **Last:** 1000 Requests/s sind für asyncio problemlos. Model-Berechnungen pro
  Request sind kurz (10 Raycasts gegen wenige Objekte).

## 5. Projekt- und Verzeichnisstruktur

```text
robiemu/
├── pyproject.toml              # Metadaten, Abhängigkeiten, pytest-Konfiguration
├── README.md
├── CLAUDE.md
├── src/robiemu/
│   ├── __init__.py
│   ├── __main__.py             # python -m robiemu
│   ├── config.py               # Einstellungen + CLI
│   ├── app.py                  # Composition Root, lifespan, Sim-Loop, Broadcast
│   ├── model/
│   │   ├── __init__.py
│   │   ├── geometry.py
│   │   ├── environment.py
│   │   ├── scene_io.py
│   │   ├── robot.py
│   │   ├── profiles.py
│   │   ├── kinematics.py
│   │   ├── collision.py
│   │   ├── sensors.py
│   │   └── simulation.py
│   ├── controller/
│   │   ├── __init__.py
│   │   ├── commands.py
│   │   ├── tcp/
│   │   │   ├── __init__.py
│   │   │   ├── protocol.py
│   │   │   └── server.py
│   │   └── web/
│   │       ├── __init__.py
│   │       ├── messages.py
│   │       └── app.py
│   └── view/static/
│       ├── index.html
│       ├── css/style.css
│       └── js/{main,connection,scene_view,panels,interaction}.js
├── scenes/                     # vordefinierte Szenen (JSON) ⚑ OQ-19
├── tests/
│   ├── unit/                   # ergänzende Unit-Tests (Doctests liegen im Code)
│   ├── integration/            # TCP mit Original-RobiAPI, WebSocket mit TestClient
│   ├── e2e/                    # Steuerprogramme gegen laufenden Emulator (langsam)
│   ├── architecture/           # Abhängigkeitsregeln (Model importiert keine Frameworks)
│   ├── fixtures/robi_client/   # unveränderte Kopie RobiAPI.py, Verbindung.py, Sanduhr.py ⚑ OQ-27
│   ├── fixtures/programs/      # Steuerprogramme aus den Notebooks (als .py) ⚑ OQ-01
│   └── test_prompt_diary_hook.py
├── docs/
└── .claude/                    # Hook für Prompt-Tagebuch
```

## 6. Konfigurierbare Punkte wegen offener Fragen

| Offene Frage | Ort im Design | Vorläufiger Default (Vorschlag, nicht festgelegt) |
|--------------|---------------|---------------------------------------------------|
| W-01, W-07, OQ-06 Robotermodell | `model/profiles.py` (`RobotProfile`) | Robi V4.1, 10 Sensoren |
| W-02, OQ-04 Distanzkennlinie | `RobotProfile.distance_characteristic` | Distanz in mm, Max-Wert konfigurierbar |
| W-03, OQ-05 Bodenkennlinie | `RobotProfile.floor_characteristic` | hell → klein, dunkel → gross |
| W-06 Drehrichtung | `RobotProfile.turn_positive_clockwise` | `True` |
| OQ-07 Begrenzung | `robot.clamp_speed` | auf [-100, 100] begrenzen |
| OQ-08 Port | `config.tcp_port` | 3000 |
| OQ-09 Kollision | `collision.resolve_motion` | blockieren |
| OQ-14/15 Sitzung | `config` + `tcp.server` | zweite Verbindung abweisen, Timeout 60 s, stop beim Trennen |
| OQ-25 manuell vs. TCP | `web.app` | manuelle Fahrbefehle gesperrt, solange TCP verbunden |
