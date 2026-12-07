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

    SP -- "TCP :3000 (OQ-08)<br/>Textzeilen" --> TCP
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
| `characteristics` | Sensorkennlinien als Daten mit reinen Abbildungen: `DistanceCharacteristic` (Distanz → Ganzzahl), `FloorCharacteristic` (Farbe → Ganzzahl, Farbtonregel für Grün, Luma) | `environment` (Farbformat) |
| `sensors` | Distanz-Raycast (`nearest_hit`), Bodenfarbe (`floor_value`), `read_all_sensors` (sortiert nach Index) | `geometry`, `environment`, `robot`, `characteristics` |
| `simulation` | **Fassade**: hält Szene und Roboterzustand, `step(dt)`, Befehle, `sensor_values()`, `snapshot()`, Szenen-Bearbeitung, Status (verbunden, pausiert) | alle obigen |

### 2.2 Controller – `robiemu.controller`

| Modul | Verantwortung |
|-------|---------------|
| `commands` | Gemeinsame Befehlsdatentypen (`Drive`, `Turn`, `SetLeftSpeed`, `SetRightSpeed`, `Stop`, `GetSensorValues`, `SetPatternLed`) und `execute(cmd, sim)`. Beide Controller verwenden diese eine Schicht (ADR-06). |
| `tcp.protocol` | **Rein:** Zeilen aus dem Bytestrom lösen (`split_lines`, §3.2.1), Request → `Command` parsen (tolerant), Ergebnis → Antwortzeile formatieren. Unbekanntes → `ProtocolError` → leere Zeile (COM-08). Kein Socket, kein `asyncio`. |
| `tcp.session` | **Rein (M8):** `SessionSlot` (Ein-Verbindungs-Regel, Prüfen + Belegen in einem Aufruf, R2; nur der Besitzer gibt frei) und `answer_line` (eine Zeile → genau eine Antwortzeile, Fehler → leere Zeile + Log). |
| `tcp.server` | asyncio-TCP-Server (M8): Verbindungsannahme, Sitzung, Inaktivitäts- und Sende-Timeout, Abgabe nach N Requests (R4), Motorstopp und `idle` beim Trennen, kontrolliertes Herunterfahren. Enthält keine Protokoll-, Befehls- oder Simulationslogik (§3.2.2). |
| `web.messages` | **Rein (M9):** WebSocket-Vertrag (§3.3). Snapshot → JSON, Client-Text → typisierte Nachricht (Struktur-Validierung), `encode`/`decode` (kein NaN/Infinity). |
| `web.actions` | **Rein (M9):** Aktion synchron auf der Simulation ausführen (R1), Motor/LED über `commands.execute`, OQ-25-Sperre (UI-12), Szenenkatalog für `load_scene`. |
| `web.hub` | Zustellung an die Browser (ADR-07, M9): pro Browser Sender-Task, Antwort-FIFO, Snapshot-Platz „latest wins“, Sende-Timeout. `publish()` ohne `await`; in M10 auch vom Broadcast benutzt. |
| `web.app` | FastAPI-App-Factory (I/O): statische Dateien, `/ws`-Endpunkt, Hub im `lifespan`. |

### 2.3 View – `robiemu/view/static`

| Datei | Verantwortung |
|-------|---------------|
| `index.html` | Layout: Spielfeld (SVG) + Seitenpanels |
| `css/style.css` | Gestaltung |
| `js/main.js` | Einstieg, verbindet die Module, Statusanzeigen (M9). Ab M10 Darstellung pro Bildschirm-Frame (`requestAnimationFrame`, latest wins) und Messzähler `window.robiemu.stats` (`received`, `rendered`, `replaced`) |
| `js/connection.js` | WebSocket: verbinden, Snapshots empfangen, Aktionen senden, Reconnect |
| `js/geometry.js` | Reine Darstellungshilfen (M9): y-Spiegelung, `viewBox`, Richtungspfeil, Lage der Beschriftungen, Sensor-Darstellungsart; getestet mit `node --test` |
| `js/scene_view.js` | SVG-Darstellung von Spielfeld, Wänden, Markierungen, Hindernissen, Robi und Sensorstrahlen (M9; Spur ab M11) |
| `js/panels.js` | Sensorwert-Tabelle, LEDs, Verbindung/Port, Motoren/Encoder |
| `js/interaction.js` | Maus/Tastatur → Aktionen (ziehen, drehen, entfernen, manuell fahren, Reset) |

Die View **speichert keinen eigenen Simulationszustand**. Sie zeigt immer den
letzten Snapshot an (Server ist die Autorität, ADR-07). Beim Ziehen sendet sie
nur die Zielposition. Ob die Position zulässig ist, entscheidet das Model.

### 2.4 Runtime – `robiemu.app`, `robiemu.config`, `robiemu.__main__`

- `config`: Einstellungen (TCP-Port, HTTP-Port, Physik-Takt, Broadcast-Takt,
  Profil, Startszene, Timeout) mit Defaults, überschreibbar per CLI.
- `realtime` (rein): `FixedStepAccumulator` (M8), also die fälligen Schritte
  mit festem `dt` aus der vergangenen Wanduhrzeit. Bei Rückstau werden
  höchstens 10 Schritte nachgeholt; nur die überzähligen **vollständigen**
  Schritte zählen als `dropped`, der Bruchteil bleibt in `pending` (F-33,
  M10). `BroadcastSchedule` (M10): feste Sendezeitpunkte `start + k · period`
  nach monotoner Uhr, verpasste Takte werden übersprungen (keine Nachholserie,
  keine Drift).
- `runtime`: `run_simulation_loop` (Sim-Loop gegen `time.monotonic`),
  `run_broadcast` (M10, periodischer Snapshot) und `Runtime` (Simulation +
  Sim-Loop + TCP-Server + überwachte Hintergrund-Tasks, `start`/`spawn`/`stop`).
  Headless läuft sie über `python -m robiemu --headless`, in der Webapp im
  `lifespan` (ADR-17). Eine zweite Runtime-Architektur gibt es nicht.
  Lebenszyklus siehe §4.1.
- `app`: **Composition Root**. Erstellt **eine** Simulation (Startszene aus
  `--scene` oder Beispielszene). Web-Controller, Runtime (Sim-Loop) und
  TCP-Server verwenden **dieselbe** Instanz. Der `lifespan` startet die
  Runtime und den Broadcast als überwachten Task der Runtime; `tcp_status`
  liefert tatsächlich gebundenen Port und Peer für den Snapshot.
  `with_runtime=False` liefert nur den Web-Controller (Vertragstests).
- `__main__`: `python -m robiemu [--tcp-port 3000] [--http-port 8000] [--scene …]`
  startet Weboberfläche, Echtzeit-Simulation und TCP-Server in **einem**
  Prozess (`uvicorn.Server` mit genau einem Worker, F-15). Die Startmeldung
  erscheint erst nach dem Binden beider Ports und nennt die gebundenen Ports
  (auch bei Port 0). Exit-Code 1 bei gescheitertem Start oder Ausfall eines
  Hintergrund-Tasks. Mit `--headless` nur Simulation und TCP-Server (M8).

## 3. Schnittstellen

### 3.1 Model-Fassade `Simulation` (Vertrag für beide Controller)

Umgesetzt in M6 (`model/simulation.py`):

```python
class Simulation:
    def __init__(self, scene: Scene, profile: RobotProfile = ROBI_V4_1) -> None: ...

    # Lesezugriff (Eigenschaften): scene, initial_scene, profile, state, time, paused, client_connected

    # Zeit
    def step(self, dt: float) -> None: ...                 # dt in s, immer geprüft; Pause: keine Wirkung

    # Robi-Befehle (aus TCP oder Web); auch während der Pause
    def drive(self, speed: float) -> None: ...             # Begrenzung auf [-100, 100] im Model
    def turn(self, speed: float) -> None: ...
    def set_left_speed(self, speed: float) -> None: ...
    def set_right_speed(self, speed: float) -> None: ...
    def stop(self) -> None: ...
    def set_pattern_led(self, row: int, col: int, on: bool) -> None: ...   # Typen/Parsing im Controller (F-22, M7)
    def sensor_values(self) -> list[int]: ...              # nach Index, Länge = Anzahl Sensoren (Sensor-Cache, M8.1)

    # Szene (nur Web); "robot" = Robi: verschieben (Achsmitte) und drehen (um Achse), nicht entfernen
    def move_object(self, object_id: str, x: float, y: float) -> None: ...      # m, Encoder unverändert
    def rotate_object(self, object_id: str, angle: float) -> None: ...          # rad, relativ
    def remove_object(self, object_id: str) -> None: ...
    def load_scene(self, scene: Scene) -> None: ...        # wird neue Ursprungsszene, danach reset()
    def reset(self) -> None: ...                           # Szene, Startpose, Befehle, Encoder, LEDs, Zeit
    def set_paused(self, paused: bool) -> None: ...

    # Status
    def set_client_connected(self, connected: bool) -> None: ...   # False → Motoren stoppen
    def snapshot(self) -> Snapshot: ...                    # unveränderlich, ohne Seiteneffekte
```

Verhalten: Jede Aktion berechnet zuerst und übernimmt erst bei Erfolg.
Ungültige Aktionen werfen `ValueError` bzw. `KeyError` ohne Teiländerung.
`reset` und `load_scene` setzen Motoren, Encoder, LEDs, Pose und
Simulationszeit zurück und erhalten den **tatsächlichen Verbindungsstatus**
sowie den **Pause-Status**. Der Pause-Status ist unabhängig vom
Simulationszustand und wird ausschliesslich bewusst durch den Benutzer über
`set_paused` verändert (Vorschlag der KI in M6, akzeptiert in Prompt 024).
Getestet: `test_reset_restores_everything_except_connection_and_pause`,
`test_load_scene_switches_and_resets`.
Snapshot-Typen: `Snapshot(time, paused, client_connected, scene, robot)`,
`RobotSnapshot(pose, left_command, right_command, encoders, pattern_leds,
sensors, outline, wheels, collision_center, collision_radius, overlapping)`,
`SensorReading(index, kind, value, origin, direction, distance, hit, ray_end,
color)`. Trefferpunkte sind geometrisch (nicht aus gerundeten Werten), und
Sensoren werden pro Snapshot genau einmal berechnet (`sensors.sense`).

**Sensor-Cache (M8.1, Prompt 029, ADR-18):**
- `sensor_values()` und `snapshot()` verwenden dieselben Messungen
  (`Simulation._sensor_readings`), solange Pose (Gleichheit), Szene und
  Profil (beide Identität) unverändert sind. Das sind genau die Eingaben von
  `sensors.sense`. Das Profil ist zur Laufzeit fest, steht aber zur
  Sicherheit im Schlüssel (Prompt 030).
- Invalidierung automatisch bei Bewegung, Verschieben oder Drehen von Robi,
  Hindernis oder Markierung, beim Entfernen, bei `reset` und `load_scene`.
- Keine Neuberechnung bei Motorbefehlen, LEDs, Verbindung, Pause, Zeit allein
  oder Blockade.
- Keine zeitbasierte Gültigkeit, kein fachlicher Zustand, keine Änderung des
  beobachtbaren Verhaltens. `sensor_cache_stats` dient nur der Messung.
- Voraussetzung sind unveränderliche Szenen und Profile (F-30, vorgezogen;
  Listen werden beim Erzeugen in Tupel umgewandelt).
- Details: performance.md §2.5.

**Exakte Vorfilter im Sensorpfad (M8.1, korrigiert in M9 wegen F-34):**
- `geometry.hit_box` (Bounding Box, erweitert um `hit_tolerance`), `in_box`
  (± `EPS`) und `ray_may_hit_box` (Slab-Test, zusätzlicher Rand 10⁻⁶ m für
  Rundungsfehler) überspringen Formen, die sicher nicht getroffen werden oder
  den Punkt sicher nicht enthalten.
- `hit_tolerance` deckt die Treffertoleranzen des Raycastings ab: Kreis
  √(r² + EPS) − r (Diskriminante bis `-EPS`), Polygon EPS · (längste Kante + 2)
  (Kantenparameter bis `1 + EPS`). Ein fester Rand allein reichte bei sehr
  kleinen Kreisen und sehr langen Kanten nicht (F-34).
- Verwendet nur in `sensors.nearest_hit` und `environment.floor_color_at`.
  Die Kollision ist unverändert.
- Die Randwände werden pro Spielfeldgrösse zwischengespeichert (F-20).
**Ausnahme für die Visualisierung (F-31):** Liegt der Ursprung eines
Distanzsensors in oder auf einem Hindernis, gilt `value = 0`,
`distance = 0.0` und `hit == ray_end == origin` (Sensorursprung, **nicht** der
Hindernisrand). Die View zeichnet dann keinen Strahl, sondern markiert den
Sensor als „im Hindernis“.

Einheiten und Koordinatensystem (**ADR-15, festgelegt in Prompt 005**):
**SI-Einheiten** (m, s, rad). Mathematisches System: x nach rechts, **y nach oben**,
Winkel 0 = Blick nach +x, **positiv gegen den Uhrzeigersinn**. Umrechnungen
erfolgen **nur an den Schnittstellen**:

| Schnittstelle | Umrechnung | Ort |
|---------------|-----------|-----|
| Protokoll `speed` [-100, 100] → Radgeschwindigkeit | `speed / 100 · v_max` (m/s, PAR-07) | `model.robot` |
| `turn(+speed)` → Drehsinn | Vorzeichen gemäss W-06 / Profil | `model.robot` |
| Distanz (m) → Sensorwert | Kennlinie (PAR-01/02), Ganzzahl | `model.sensors` |
| Bodenhelligkeit → Sensorwert | Kennlinie (PAR-04), Ganzzahl | `model.sensors` |
| Model (y oben) → Bildschirm (y unten) | SVG-Transformation `scale(1, -1)`, reine Darstellung | View |

Snapshot (§3.3) und Szenendateien (§3.4) verwenden ebenfalls SI.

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
    S->>PR: split_lines(rest, data) → parse_request(line)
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

### 3.2.1 Zeilentrenner (Paket 2, ADR-16)

**Aufteilung Logik und Netzwerk:**

| Teil | Ort | Aufgabe |
|------|-----|---------|
| `split_lines(rest, data, max_line_bytes)` | `tcp.protocol` (rein) | Bytes → vollständige, nicht-leere Zeilen + unvollständiger Rest |
| `parse_request(line)` / `format_response(result)` | `tcp.protocol` (rein) | Zeile → `Command`, Ergebnis → `"…\r\n"` |
| Session-Handler | `tcp.server` (I/O) | `data = await reader.read(4096)`, Rest halten, pro Zeile genau eine Antwort schreiben, bei `LineTooLongError` Verbindung schliessen |

**Regeln:**
1. CR und LF beenden **je** eine Zeile. Leere Zeilen und Zeilen nur mit
   Leerraum sind keine Requests und werden verworfen (COM-08).
2. Daraus folgt: CRLF ergibt **genau eine** Zeile, auch wenn CR und LF in
   verschiedenen Paketen ankommen. Ein Zustand „CR anhängig“ ist **nicht
   nötig**, weil das LF nur eine leere Zeile erzeugt.
3. Es wird auf Byte-Ebene getrennt und erst danach dekodiert (UTF-8,
   ungültige Bytes werden ersetzt). Mehrbyte-Zeichen über Paketgrenzen
   bleiben damit korrekt.
4. Länge begrenzt (COM-14): Jede Zeile **und** der unvollständige Rest
   ≤ `max_line_bytes` (Default 1024). Sonst `LineTooLongError` → Verbindung
   schliessen (festgelegt, OQ-28, Prompt 025).
5. Invariante der Sitzung: **pro zurückgegebener Zeile genau eine Antwort.**

**Umsetzung (M7b):** `controller/tcp/protocol.py` (`split_lines`,
`parse_request`, `format_response`, `ProtocolError`, `LineTooLongError`).
Grundlage war der in Prompt 006 validierte Referenzentwurf. Einzige
Abweichung: `LineTooLongError.complete_lines` enthält die gültigen Zeilen
vor einer überlangen Zeile.

Überlange Requests sind die einzige Ausnahme von „genau eine Antwort pro
Request“ (COM-14, OQ-28, ADR-16):

1. `split_lines` wirft `LineTooLongError`. Sie enthält in `complete_lines` die
   gültigen, vollständigen Zeilen **vor** der überlangen Zeile, in
   Reihenfolge.
2. Der Server (M8) beantwortet diese Zeilen noch normal, je genau eine Antwort
   in Request-Reihenfolge.
3. Die überlange Zeile selbst erhält **keine** Antwort. Alles danach im selben
   Datenblock und im Puffer wird verworfen.
4. Der Server protokolliert den Fehler, stoppt die Motoren und schliesst die
   Verbindung.

Das gilt **unabhängig von der Paketaufteilung**: Ob die gültigen Zeilen
in früheren Aufrufen von `split_lines` oder in `complete_lines` geliefert
werden, die Folge der beantworteten Requests ist dieselbe (Eigenschaftstest
`test_valid_requests_before_overlong_line_independent_of_packet_split`,
Prompt 027).

Die `RobiAPI` sendet streng abwechselnd, also immer nur einen Request vor der
Antwort. Der Fall „gültige und überlange Requests im selben Block“ entsteht
deshalb nur bei Raw-Clients. Ein Client, der auf eine Antwort wartet, erhält
nach dem Schliessen `""` (`Verbindung.receive`, 1 s) und hängt nicht. Liegen
beim Schliessen noch ungelesene Client-Daten beim Server (Rest nach der
überlangen Zeile), sendet der Kernel statt FIN ein RST. Der Client sieht dann
`ConnectionResetError`, nachdem er die vorher gesendeten Antworten gelesen hat
(gemessen in M8).

**Abgedeckte Fälle** (Doctests oben; Prüfliste in test_strategy §4.1):

| Fall | Ergebnis |
|------|----------|
| CR, LF, CRLF als Zeilenende | je eine Zeile |
| CRLF über zwei Pakete (`…\r` + `\n`) | eine Zeile, keine Zusatzantwort |
| mehrere Requests in einem Paket | mehrere Zeilen in Reihenfolge |
| Request über mehrere Pakete | Rest wird gehalten, Zeile erst bei Zeilenende |
| leere Zeilen / nur Leerraum | verworfen, keine Antwort |
| unvollständiger Request im Puffer | bleibt als `rest` erhalten |
| Puffer > `max_line_bytes` | `LineTooLongError` |

### 3.2.2 TCP-Sitzung (M8, Prompt 028)

```text
accept ─► _closing? ──ja──► schliessen (Herunterfahren)
   │nein
   ▼
SessionSlot.try_acquire(token) ──nein──► Log, schliessen (Simulation unberührt, OQ-14)
   │ja (ohne await, R2) → set_client_connected(True)
   ▼
┌► read(4096) mit Rest des Inaktivitäts-Timeouts ──Timeout──────────┐
│     │ b"" (EOF) / OSError (Abbruch) ─────────────────────────────┤
│  split_lines ──LineTooLongError──► complete_lines beantworten ────┤
│     ▼                                                              │
│  Zeilen vorhanden → Timer-Reset; je Zeile answer_line (synchron)   │
│  alle N=4 Requests: write + drain (≤ Sende-Timeout) + sleep(0)    │
└─ write + drain (Sende-Timeout ──► abort) ──────────────────────────┤
                                                                     ▼
finally: SessionSlot.release(token) → nur falls noch Besitzer:
         set_client_connected(False)  (Motorstopp + idle), ohne await
         danach Socket schliessen (geordnet, nach 1 s abort; bei Sende-Timeout/Fehler sofort abort)
```

- **Inaktivitäts-Timer (OQ-15):** Er startet beim Verbindungsaufbau und wird
  **nur** zurückgesetzt, wenn ein Datenblock mindestens einen vollständigen,
  nicht-leeren Request enthält (gültig oder ungültig, also eine fällige
  Antwort). Leere Zeilen, unvollständige Fragmente und das Senden setzen ihn
  nicht zurück.
- **Antwortreihenfolge:** Alle Zeilen eines Blocks werden der Reihe nach
  synchron beantwortet (R1). Die Antworten werden gesammelt und spätestens
  nach N Requests geschrieben. Ein unvollständiger Rest beim Verbindungsende
  wird nie ausgeführt.
- **Sende-Timeout (1 s, konfigurierbar):** Ein Client, der nicht liest, füllt
  die Puffer. `drain` wartet dann höchstens das Sende-Timeout, danach bricht
  der Server die Verbindung ab (RST). Andere Tasks laufen in der Zwischenzeit
  weiter.
- **Verspäteter Cleanup:** Die Sitzung wird nur im `finally` ihres eigenen
  Handlers freigegeben, und nur der Besitzer des Tokens kann freigeben. Eine
  neue Verbindung kann den Platz erst danach belegen. Der Cleanup einer alten
  Verbindung berührt sie also nicht.
- **Herunterfahren (`TcpServer.close`):** `_closing` setzen, Port schliessen,
  laufende Handler abbrechen, bis keiner mehr unfertig ist, dann
  `wait_closed`. Handler, die erst danach starten (Verbindung im selben
  Moment angenommen), schliessen sofort. Getestet für 0–15 Loop-Iterationen
  zwischen Verbindung und Schliessen.
- **Bekannte Einschränkung (asyncio 3.12):** Nimmt der Kernel eine
  Verbindung an, deren Transport asyncio erst **nach** `Server.close()`
  erzeugt, scheitert intern `Server._attach` (`assert`). Der Socket wird dann
  erst von der Garbage Collection geschlossen (`ResourceWarning`). Es bleiben
  weder Tasks noch dauerhaft offene Sockets übrig (Integrationstest).
- **Logging:** Logger `robiemu.tcp`. INFO: Verbindung, Ende, Start/Stopp.
  WARNING: Abweisung, Timeout, Überlänge, Abbruch, ungültiger Request. DEBUG:
  jeder Request mit Antwort (COM-13).

### 3.3 WebSocket-Vertrag (Controller ↔ View)

> Umgesetzt in M9 (`controller/web/messages.py`, Doctests; Vertragstest
> `tests/integration/test_web_app.py::test_snapshot_contract_all_fields_and_types`).
> Grundlage ist der Model-`Snapshot` (§3.1). Alle Koordinaten sind
> SI-Weltkoordinaten (m, rad, y nach oben); nur die View spiegelt y für SVG.
> Punkte sind `[x, y]`. Werte werden nicht gerundet.

**Ablauf:** Nach dem Verbinden sendet der Server `hello` und danach einen
vollständigen `snapshot`. Nach jeder erfolgreichen Aktion erhalten **alle**
Browser sofort einen neuen Snapshot. `pong` und `error` gehen nur an den
Absender. Ab M10 kommt der **periodische Snapshot** mit 30 Hz dazu (nur
solange mindestens ein Browser verbunden ist). Beide Arten sind gleich
aufgebaut; ein Browser kann sie nicht unterscheiden und muss es nicht (§4.2).

**Server → Browser:**

```text
{"type": "hello", "app": "RobiEmu", "version": "0.1.0"}
{"type": "pong", "id": <wie im ping>, "server_time": <Unix-Zeit s>}
{"type": "error", "message": "<Text>"}
{"type": "snapshot",
 "time": 0.0,                                   # Simulationszeit s
 "paused": false,
 "robot": {
   "pose": {"x": 0.3, "y": 0.75, "heading": 0.0},
   "motors": {"left": 0, "right": 0},           # Sollwerte [-100, 100]
   "encoders": {"left": 0, "right": 0},
   "pattern_leds": [[false, false, false], …],  # 4 × 3
   "outline": [[x, y], …],                      # Kontur, Welt
   "wheels": [[[x, y] ×4], [[x, y] ×4]],        # links, rechts
   "collision": {"center": [x, y], "radius": 0.11, "overlapping": false},
   "sensors": [                                 # nach Index 0–9
     {"index": 0, "kind": "floor", "value": 100, "origin": [x, y],
      "direction": null, "distance": null, "hit": null, "ray_end": null, "color": "#ffffff"},
     {"index": 2, "kind": "distance", "value": 1000, "origin": [x, y],
      "direction": [dx, dy], "distance": null, "hit": null, "ray_end": [x, y], "color": null}
   ]},
 "scene": {…},                                  # Format wie Szenendateien (§3.4, scene_io.scene_to_dict)
 "walls": [[[x, y], …], …],                     # Randwände als Polygone (leer bei walls=false)
 "connection": {"client_connected": false,      # Status im Model
                "tcp": {"host": "127.0.0.1",    # Controller-Metadaten (null, wenn kein
                        "port": 3000,           #   TCP-Server läuft); tatsächlich
                        "peer": "127.0.0.1:50123"}}}  # gebundener Port, Peer oder null
```

- `hit` und `distance` sind geometrisch und fehlen ohne Treffer. `ray_end` ist
  der Treffer oder das Ende des Messbereichs.
- SEN-11/F-31: Liegt ein Distanzsensor in einem Hindernis, gilt
  `distance = 0.0` und `hit = ray_end = origin`. Die View zeichnet dann keinen
  Strahl und markiert den Sensor.
- `walls` liefert die Randwände genau so, wie das Model mit ihnen rechnet. Die
  View muss keine Wanddicke kennen.
- `connection.tcp` ist `null`, solange kein TCP-Server läuft (z. B.
  `with_runtime=False` oder beim Herunterfahren). Sonst `{"host", "port",
  "peer"}`: `port` ist der **tatsächlich gebundene** Port (auch bei Port 0),
  `peer` ist `"host:port"` des verbundenen Steuerprogramms oder `null`.
  Port und Peer gehören nicht ins Model; `client_connected` kommt aus dem
  Model (Status `in use` bzw. `idle` in der View).

**Browser → Server:**

| `type` | Felder (genau diese) | Wirkung |
|--------|----------------------|---------|
| `ping` | optional `id`: `null`, Text ≤ 64 Zeichen, Ganzzahl ≤ ±2⁵³ oder endliche Zahl (F-35) | `pong` mit derselben `id` |
| `command` | `name`, `args` (Liste, positionsgleich wie TCP) | `drive [v]`, `turn [v]`, `setLeftDriveSpeed [v]`, `setRightDriveSpeed [v]`, `stop []`, `setPatternLED [row, col, on]` über `commands.execute`. Bei verbundenem TCP-Client sind die vier Fahrbefehle und `setPatternLED` gesperrt (`error`), `stop` nicht (UI-12, OQ-25). |
| `move_object` | `id`, `x`, `y` (m) | Objekt bzw. Robi (`"robot"`, Achsmitte) verschieben |
| `rotate_object` | `id`, `angle` (rad, relativ) | drehen |
| `remove_object` | `id` | Hindernis bzw. Markierung entfernen (Robi nicht) |
| `set_paused` | `paused` (bool) | Pause ein/aus |
| `reset` | – | Startzustand der Szene |
| `load_scene` | `name` | Szene aus dem Katalog: `"beispiel"` und die Startszene unter ihrem Namen. Keine Dateipfade. |

**Validierung (F-29, ADR-19):** Der Controller prüft nur die Struktur:
JSON-Objekt, bekannter `type`, fehlende oder zusätzliche Felder, `args` als
Liste mit passender Länge, `id`/`name` als nicht-leerer Text. `NaN`,
`Infinity` und `-Infinity` sind schon beim Einlesen ungültig. Die **Werte**
prüft ausschliesslich das Model: echte, endliche Zahl (`geometry.finite_number`:
kein `bool`, kein Text, zu grosse Zahlen abgelehnt), Geschwindigkeitsbegrenzung,
LED-Index und -Zustand, Objekt-IDs. Ungültiges → `error`, die Verbindung
bleibt, der Zustand bleibt vollständig unverändert. Binärnachrichten werden
mit `error` beantwortet.

**F-35 (M10):** Nachrichten über 16 384 Zeichen, Zahlen ausserhalb des
`float`-Bereichs (z. B. `1e400`), Ganzzahlen über der Ziffern-Grenze von
Python und Verschachtelung, die den Parser überfordert, werden beim Einlesen
kontrolliert mit `error` abgelehnt. Ein unerwarteter Fehler bei einer
Nachricht wird protokolliert und als `error` („interner Fehler“) gemeldet;
der Handler bricht nicht ab.

### 3.4 Szenen-Format (Datei, `scenes/*.json`)

Umgesetzt in M2 (`model/scene_io.py`, Regeln im Modul-Docstring):

```json
{
  "name": "kante_folgen",
  "arena": {"width": 2.0, "height": 1.5, "walls": true},
  "robot_start": {"x": 0.3, "y": 0.75, "heading": 0.0},
  "floor_color": "#ffffff",
  "markings":  [{"id": "dunkel", "shape": {"type": "rect", "x": 1.0, "y": 0.0, "w": 1.0, "h": 1.5}, "color": "#2ecc71"}],
  "obstacles": [{"id": "zylinder", "shape": {"type": "circle", "cx": 0.5, "cy": 0.5, "r": 0.1}}]
}
```

- Das Spielfeld belegt [0, width] × [0, height]. Bei `walls: true`
  (Standard, Vorschlag zu OQ-09) liegen 4 Randwände ausserhalb des Felds.
- Formen: `circle` (`cx`, `cy`, `r`), `polygon` (`points`), `rect` (`x`, `y`,
  `w`, `h`; nur als Eingabe, wird zu `polygon` normalisiert).
- Optional mit Standardwert: `walls` (true), `floor_color` (weiss), `color`
  (Hindernis lila, Markierung grün), `obstacles`/`markings` (leer).
- Die Reihenfolge von `markings` ist die Stapelreihenfolge: Die letzte liegt
  oben und bestimmt die Bodenfarbe.
- IDs sind eindeutig über Hindernisse und Markierungen; `robot` ist
  reserviert.
- Unbekannte Felder, nicht endliche Zahlen, ungültige Farben und ungültige
  Formen (F-17) werden mit Pfadangabe abgelehnt (`SceneFormatError`).

## 4. Nebenläufigkeit und Zeit

```mermaid
flowchart TB
    subgraph Loop["asyncio-Event-Loop (uvicorn)"]
        T1["Task: Sim-Loop (überwacht)<br/>fester Schritt dt = 10 ms<br/>Akkumulator gegen Wanduhr"]
        T2["Task: Broadcast (überwacht)<br/>30 Hz, nur mit Browsern<br/>1 Snapshot pro Takt → hub.publish"]
        T5["Task je Browser: Sender<br/>Snapshot-Platz (latest wins)<br/>+ Antwort-FIFO"]
        T3["TCP-Server<br/>pro Verbindung ein Handler-Task"]
        T4["FastAPI<br/>HTTP + WS-Handler (Empfang via hub.receive)"]
    end
    T1 & T2 & T3 & T4 --> SIM[(Simulation)]
    T2 -. publish ohne await .-> T5
    T4 -. Aktion: publish / Antwort: reply .-> T5
```

- **Eine Event-Loop, keine Threads (ADR-02, ADR-03):** Jeder einzelne
  Model-Aufruf ist **atomar**, weil die Model-API synchron ist (kein `await`).
  Im Model braucht es deshalb keine Locks. Race Conditions sind aber an
  `await`-Punkten **möglich** (F-02). Sie werden durch folgende Regeln
  vermieden:
  - **R1:** Die Model-API ist vollständig synchron. Ein Controller-Befehl
    führt Lesen und abhängiges Schreiben ohne `await` dazwischen aus.
  - **R2:** Prüfung und Belegung der TCP-Sitzung (nur eine Verbindung,
    COM-09) erfolgen ohne `await` dazwischen.
  - **R3:** Der Broadcast erzeugt den Snapshot **einmal** pro Tick
    (unveränderlich) und iteriert über eine **Kopie** der Client-Menge.
  - **R4:** Der TCP-Handler gibt nach spätestens N verarbeiteten Zeilen ohne
    Suspendierung mit `await asyncio.sleep(0)` ab. So können gepipelinte
    Requests Sim-Loop und Broadcast nicht aushungern. **N = 4**
    (`Settings.tcp_yield_every`, Entscheid Prompt 029; in M8 vorläufig 16),
    gezählt über Datenblöcke hinweg. Gemessen in M8 (mit langsamer
    Sensorberechnung): Mit N = 16 wuchs der Loop-Abstand unter gepipelinter
    Last bis 47 ms. Nach M8.1 liegt er für N = 4 und N = 16 bei ~10,6 ms.
    N = 4 kostet bei gepipelinter Last 20–40 % Durchsatz, ohne Folgen für die
    RobiAPI (performance.md §2.6).
- **Langsame Browser (F-03, ADR-07, umgesetzt in M9 als `web.hub`):** Jeder
  WebSocket-Client hat einen eigenen Sender-Task mit einem Snapshot-Platz
  („latest wins“) und einer begrenzten FIFO für direkte Antworten
  (`pong`/`error`, gehen nie verloren; Überlauf → Client entfernt). Wer
  veröffentlicht, legt nur ab (ohne `await`). Ein langsamer Client verpasst
  Zwischenstände, bremst aber niemanden. Bei Sende-Timeout (1 s) oder Fehler
  wird der Client entfernt und geschlossen. Die Sim-Loop wartet **nie** auf
  den Broadcast. Getestet mit einem echten, nicht lesenden Socket
  (`test_slow_browser_does_not_block_others`).
- **R1 im Web-Controller (M9):** Eine Browser-Nachricht wird vollständig
  synchron verarbeitet: parsen, OQ-25-Prüfung, Ausführung und Erzeugen des
  Snapshots ohne `await` dazwischen (`actions.handle_client_message`).
- **Entfernte Browser (F-36, M10):** Der Endpunkt empfängt über
  `hub.receive`. Wird ein Browser entfernt (Sende-Timeout, Überlauf,
  Herunterfahren), liefert `receive` sofort `None`, auch wenn der Empfang noch
  wartet oder gleichzeitig eine Nachricht eintrifft. Ein entfernter Browser
  löst deshalb keine Aktion mehr aus; Sender-, Empfangs- und Close-Task enden
  spätestens nach dem Sende-Timeout.
- **Echtzeit (ENV-08, ADR-04):** Die Sim-Loop misst mit `time.monotonic()`
  die vergangene Zeit und führt so viele Schritte mit festem `dt` aus, wie
  aufgelaufen sind (Akkumulator). Das Model selbst kennt keine Uhr, `dt` wird
  übergeben.
- **Sofortige Antworten:** Befehle wirken sofort auf den Zustand. Sensorwerte
  werden bei der Abfrage aus der aktuellen Pose berechnet. Ein TCP-Request
  wartet nie auf den nächsten Sim-Schritt (NFR-02).
- **Last (F-06):** Die Original-`RobiAPI` erzeugt lokal bis zu ca. 25'000–49'000
  Requests/s. Das ist eine Basislinie **ohne** Model, gemessen in Prompt 004.
  **Gemessen in M10** (performance.md §3): NFR-02, NFR-03 und NFR-10 sind
  gleichzeitig erfüllt, mit Sim-Loop 100 Hz, Broadcast 30 Hz, echtem Browser
  und TCP-Last ohne Pause (bis ~34'000 Requests/s), in 9 Szenarien und 2
  Durchläufen.

### 4.1 Lebenszyklus der Runtime (M10, F-32)

1. **Start** (`lifespan` bzw. `run_headless`): Sim-Loop als überwachter Task,
   dann TCP-Server binden, dann (Webapp) Broadcast als überwachter Task.
   Scheitert ein Schritt (z. B. Port belegt) oder wird der Start abgebrochen,
   beendet `start()` alles bereits Gestartete und reicht den Fehler weiter.
   uvicorn bricht dann den Start ab, `python -m robiemu` endet mit Exit-Code 1.
2. **Betrieb:** Ein überwachter Task darf nur durch `stop()` enden. Endet er
   anders (Ausnahme, normales Ende, fremder Abbruch), holt der done-Callback
   den Fehler ab (keine unbeobachtete Task-Exception), protokolliert ihn,
   hält ihn in `Runtime.failure` fest und ruft genau einmal `on_failure`.
   `__main__` beendet daraufhin den Server kontrolliert (Exit-Code 1); es gibt
   keine scheinbar laufende App mit toter Simulationsschleife.
3. **Stop:** zuerst TCP-Server schliessen (Sitzung beenden, Motorstopp,
   `idle`), dann **immer** (`finally`) alle überwachten Tasks abbrechen und
   abwarten, auch wenn `tcp.close()` scheitert oder der Stop selbst
   abgebrochen wird. `stop()` ist idempotent. Danach schliesst der Hub alle
   Browser-Verbindungen.

### 4.2 Periodische und aktionsbezogene Snapshots (M10)

- **Periodisch:** `run_broadcast` taktet nach `BroadcastSchedule` (30 Hz,
  monotone Uhr). Pro Takt wird der Snapshot **genau einmal** erzeugt
  (Sensor-Cache der Fassade) und kodiert und mit `hub.publish` an alle
  Browser abgelegt (ohne `await`, R3). Ohne verbundene Browser wird nichts
  erzeugt. Verpasste Takte werden übersprungen und gezählt, nicht nachgeholt.
- **Nach einer Aktion:** Der Web-Controller legt sofort einen Snapshot für
  alle Browser ab (wie M9). Er belegt denselben Platz wie der periodische:
  Ist der vorige noch nicht gesendet, wird er ersetzt (latest wins). Ein
  Browser sieht die Wirkung seiner Aktion also spätestens mit dem nächsten
  Senden, ohne auf den Takt zu warten.
- **Antworten** (`pong`, `error`) stehen in der eigenen FIFO, werden vor dem
  Snapshot gesendet und nie durch Snapshots ersetzt.
- **Browser:** Die View stellt pro Bildschirm-Frame (`requestAnimationFrame`)
  den jeweils neuesten empfangenen Snapshot dar; Zähler `received`,
  `rendered`, `replaced` (für NFR-10).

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
│   ├── app.py                  # Composition Root, lifespan (ab M10: startet Runtime + Broadcast)
│   ├── runtime.py              # Sim-Loop, Broadcast, Runtime (M8 headless, M10 im lifespan)
│   ├── realtime.py             # fester Zeitschritt, Broadcast-Zeitplan (rein)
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
│   │   │   ├── session.py      # Ein-Verbindungs-Regel, Antwort pro Zeile (rein)
│   │   │   └── server.py
│   │   └── web/
│   │       ├── __init__.py
│   │       ├── messages.py     # Vertrag (rein)
│   │       ├── actions.py      # Aktionen, OQ-25, Szenenkatalog (rein)
│   │       ├── hub.py          # Zustellung pro Browser (ADR-07)
│   │       └── app.py
│   └── view/static/
│       ├── index.html
│       ├── css/style.css
│       └── js/{main,connection,geometry,scene_view}.js   # M11: panels, interaction
├── scenes/                     # vordefinierte Szenen (JSON) ⚑ OQ-19; M10: frei.json
├── tools/run_robi_program.py   # Original-Steuerprogramm aus dem Notebook unverändert ausführen (M10)
├── benchmarks/                 # Messskripte (M8 tcp_performance, M10 combined_performance + web_server), Szenen, Rohdaten
├── tests/
│   ├── unit/                   # ergänzende Unit-Tests (Doctests liegen im Code)
│   ├── integration/            # TCP mit Original-RobiAPI, WebSocket mit TestClient, echter Browser (CDP)
│   ├── view/                   # JS-Unit-Tests (node --test)
│   ├── (e2e)                   # M10: integration/test_e2e_pendeln.py, Marker e2e (langsam)
│   ├── architecture/           # Abhängigkeitsregeln (Model importiert keine Frameworks)
│   ├── fixtures/robi_client/   # (geplant) Kopie der Clientbibliothek ⚑ OQ-27; M8 lädt sie aus references/ (ADR-13)
│   ├── fixtures/programs/      # Steuerprogramme aus den Notebooks (als .py) ⚑ OQ-01
│   └── test_prompt_diary_hook.py
├── docs/
└── .claude/                    # Hook für Prompt-Tagebuch
```

## 6. Konfigurierbare Punkte wegen offener Fragen

| Offene Frage | Ort im Design | Vorläufiger Default (Vorschlag, nicht festgelegt) |
|--------------|---------------|---------------------------------------------------|
| ~~W-01~~, W-07, OQ-06 Robotermodell | `model/profiles.py` (`RobotProfile`) | **Robi V4.1, 10 Sensoren (festgelegt, Prompt 005)**; Abmessungen offen |
| ~~W-02~~, OQ-04 Distanzkennlinie | `RobotProfile.distance_characteristic` (`characteristics.py`) | Semantik festgelegt (SEN-06); **M5:** mm, 0–1000, ohne Treffer 1000 (Annahmen PAR-01…03) |
| ~~W-03~~, OQ-05 Bodenkennlinie | `RobotProfile.floor_characteristic` (`characteristics.py`) | Semantik festgelegt (SEN-07/08); **M5:** weiss 100, schwarz 900, grün 700, Schwelle 400, Farbtonregel (Annahmen PAR-04/05) |
| W-06 Drehrichtung | `RobotProfile.turn_positive_clockwise` | `True` (vorläufig festgelegt, Prompt 013; Validierung PAR-09) |
| ~~OQ-07~~ Begrenzung, Dynamik | `robot.clamp_speed` | **festgelegt (Prompt 013):** begrenzen, Sollwerte sofort, keine Rampe |
| ~~OQ-08~~ Port | `config.tcp_port` | **festgelegt (Prompt 028):** 127.0.0.1:3000, Port 0 = automatisch |
| ~~OQ-09~~ Kollision | `RobotProfile.collision_center/collision_radius`, `collision.move` | **festgelegt (Prompt 013/015/016), umgesetzt in M4:** Kreis um die Gehäusemitte, umschliesst Kontur und Räder; blockieren, Sollwerte bleiben, kein Tunneln (Bahnprüfung + Bisektion), Herauslösen, Encoder nur bei Bewegung |
| ~~OQ-14/15~~ Sitzung | `config` + `tcp.session`/`tcp.server` | **festgelegt (Prompt 028), umgesetzt in M8:** zweite Verbindung sofort schliessen, Timeout 60 s (Reset nur bei vollständigen Requests), Sende-Timeout 1 s, Motorstopp + `idle` beim Trennen |
| OQ-25 manuell vs. TCP | `web.actions` | manuelle Fahr- und LED-Befehle gesperrt, solange TCP verbunden; `stop` erlaubt |
