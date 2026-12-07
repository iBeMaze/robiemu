# Problem Decomposition (Top-down-Entwurf)

> **Status:** Entwurf (Prompt 003), wartet auf Review durch den Benutzer.
> Grundlage: [`requirements.md`](requirements.md),
> [`open_questions.md`](open_questions.md), Architekturvorgaben aus Prompt 003.

## Vorgehen

Die Zerlegung folgt dem Kurs (KURS Kap. 6): **Entwurf top-down, Implementierung
bottom-up**. Das Gesamtproblem wird so lange in Teilprobleme zerlegt, bis
jedes Blatt eine kleine, klar definierte Funktion ist (Richtwert 10–20 Zeilen).
Diese Funktion lässt sich isoliert mit Doctests prüfen.

Regeln für die Zerlegung:

1. Jedes Teilproblem hat **eine** Verantwortung (SRP).
2. Die Abhängigkeiten zeigen nur **nach unten** im Baum bzw. nach innen
   zum Model. Geschwister-Teilprobleme hängen nur über klar definierte
   Datentypen voneinander ab.
3. Blätter des Models sind **reine Funktionen**: kein I/O, keine Uhrzeit,
   kein Zufall. Damit sind sie deterministisch testbar.
4. Werte, die von offenen Fragen abhängen, sind **Parameter** (Robot-Profil,
   Sensorkennlinie, Konfiguration) und keine Konstanten im Code.

Legende: `→ REQ` = abgedeckte Anforderungen, `⚑ OQ` = abhängig von einer
offenen Frage, `ƒ` = Blattfunktion (Doctest-Pflicht).

## Ebene 0 – Gesamtproblem

```text
RobiEmu: Bestehende Robi-Steuerprogramme ohne realen Robi testen
├── 1  Model       – den Robi und seine Umgebung simulieren
├── 2  Controller  – das Model von aussen steuern (TCP + Web)
├── 3  View        – Zustand im Browser darstellen und Eingaben erfassen
└── 4  Runtime     – alles zusammensetzen, Echtzeit-Takt, Start
```

## Ebene 1–3 – Baum

```text
RobiEmu
│
├── 1 Model (robiemu.model)  ─────────────────────────── reines Python, keine Frameworks
│   ├── 1.1 Geometrie (geometry) ✅ M1 – SI, mathematisches System  → ENV-03, SEN-05, ADR-15
│   │   ├── Daten: Vec2(x, y) · Pose(x, y, heading) · Circle(center, radius) · Polygon(vertices) · Shape = Circle | Polygon
│   │   ├── ƒ Vektor-Arithmetik: Vec2 + − ·k, neg, dot, cross, length, normalized, rotated, rounded
│   │   ├── ƒ Winkel: unit_vector(angle), normalize_angle(angle) → (−π, π]
│   │   ├── ƒ Transformation: Pose.to_world(local), Pose.to_local(world)
│   │   ├── ƒ Formen: signed_area(vertices), rectangle(x, y, w, h), Polygon.edges()
│   │   ├── ƒ Distanz: point_segment_distance(p, a, b)
│   │   ├── ƒ Strahl ∩ Strecke: ray_segment_distance(origin, direction, a, b) → float | None
│   │   ├── ƒ Strahl ∩ Kreis: ray_circle_distance(origin, direction, circle) → float | None
│   │   ├── ƒ Strahl ∩ Form: ray_shape_distance(origin, direction, shape) → float | None
│   │   ├── ƒ Punkt in Form: point_in_circle, point_in_polygon, contains(shape, point)
│   │   ├── ƒ Kreis ∩ Form: circle_intersects(shape, center, radius) (Berührung ≠ Kollision)
│   │   ├── ƒ Validierung (M2, F-17): Vec2.is_finite, segments_intersect, is_simple_polygon
│   │   └── ƒ Transformation (M2): shape_center, translate_shape, rotate_shape
│   │
│   ├── 1.2 Umgebung (environment) ✅ M2                          → ENV-01..07
│   │   ├── 1.2.1 Formen: aus 1.1 (Circle, Polygon; rect → Polygon), Transformationen in geometry
│   │   ├── 1.2.2 Hindernis: Obstacle(id, shape, color=lila)
│   │   ├── 1.2.3 Bodenmarkierung: FloorMarking(id, shape, color=grün); Listenreihenfolge = Stapel
│   │   ├── 1.2.4 Spielfeld: Arena(width, height, walls) → ƒ wall_shapes()  ⚑ OQ-09 (konfigurierbar)
│   │   ├── 1.2.5 Szene: Scene(name, arena, robot_start, obstacles, markings, floor_color)
│   │   │   ├── ƒ is_hex_color, Validierung in Scene.__post_init__ (IDs, Farben, Startpose)
│   │   │   ├── ƒ floor_color_at(scene, point) – oberste Markierung
│   │   │   ├── ƒ obstacle_shapes(scene) – Hindernisse + Wände, ohne Markierungen
│   │   │   ├── ƒ find_object / move_object / rotate_object / remove_object (by id, neue Szene)
│   │   │   └── ƒ example_scene()
│   │   └── 1.2.6 Szenen-Persistenz (scene_io): ƒ scene_to_dict / scene_from_dict, SceneFormatError  → ENV-09 (O)
│   │
│   ├── 1.3 Roboter (robot, profiles) ✅ M3                       → MOT-01..08, MOT-12/13, SEN-03, LED-01, ENC-01
│   │   ├── 1.3.1 RobotProfile(name, outline, wheel_base, wheel_diameter, max_wheel_speed,
│   │   │         turn_positive_clockwise, encoder_ticks_per_rev, sensors) + max_angular_speed
│   │   │         SensorMount(index, kind, position, direction), SensorKind{FLOOR, DISTANCE}
│   │   ├── 1.3.2 RobotState(pose, left/right_command, left/right_wheel_angle, pattern_leds)
│   │   │         Pose = Achsmittelpunkt; lokale Koordinaten x vorwärts, y links
│   │   ├── ƒ clamp_speed(speed) → int in [-100, 100]             → MOT-06, MOT-08
│   │   ├── ƒ drive / turn(state, speed, profile) / set_left_speed / set_right_speed / stop  → MOT-02..05, MOT-13
│   │   ├── ƒ set_pattern_led(state, row, col, on)                → LED-01
│   │   └── 1.3.3 profiles: ROBI_V4_1, max_wheel_speed_for(ω_max, b)  → GEN-04; Annahmen PAR-06/07/09
│   │
│   ├── 1.4 Kinematik (kinematics) ✅ M3                          → MOT-07..11, ENC-01
│   │   ├── ƒ command_to_wheel_speed(command, profile) → m/s, wheel_speeds(state, profile)
│   │   ├── ƒ sinc(x) (stabil), integrate_pose(pose, v_l, v_r, wheel_base, dt) → Pose (exakter Kreisbogen)
│   │   ├── ƒ wheel_rotation(v, wheel_diameter, dt) → rad, encoder_count(angle, ticks), encoder_counts(state, profile)
│   │   └── ƒ step(state, profile, dt) → RobotState (ohne Kollision; dt ≥ 0, endlich)
│   │
│   ├── 1.5 Kollision (collision) ✅ M4                            → ENV-07, ENV-10, ENV-11, ENC-03, ADR-11
│   │   ├── Profil: collision_center, collision_radius, wheel_width, wheel_corners() (F-23)
│   │   ├── ƒ geometry: signed_distance(shape, point), max_distance(center, points)
│   │   ├── ƒ collision_center(pose, profile), penetration(shape, center, radius)
│   │   ├── ƒ overlap_limits / is_admissible – Limit max(EPS, Startüberlappung) → Herauslösen
│   │   ├── ƒ center_path_speed, sample_count, bisection_steps – Bahnprüfung gegen Tunneling
│   │   ├── ƒ allowed_duration(state, profile, shapes, dt) → zulässige Zeit (Sampling + Bisektion)
│   │   └── ƒ move / move_in_scene / overlaps – step(state, zulässige Zeit): Sollwerte bleiben, Encoder nur ausgeführt
│   │
│   ├── 1.6 Sensoren (sensors, characteristics) ✅ M5             → SEN-01..12  (M8.1: Sensor-Cache in der Fassade, exakte Vorfilter)
│   │   ├── 1.6.0 Kennlinien (characteristics): DistanceCharacteristic(max_range, values_per_meter).value(d|None),
│   │   │         FloorCharacteristic(white, black, green, threshold, overrides).value(color), is_dark;
│   │   │         ƒ hex_to_rgb, luma, is_greenish                    PAR-01…05 (Annahmen)
│   │   ├── 1.6.1 Distanzsensor
│   │   │   ├── ƒ sensor_point(pose, mount), sensor_ray(pose, mount) → (origin, direction)
│   │   │   ├── ƒ nearest_hit(origin, direction, shapes, max_range) → Distanz | None (im Hindernis: 0, SEN-11)
│   │   │   └── ƒ distance_value(pose, mount, shapes, characteristic) → int
│   │   ├── 1.6.2 Bodensensor
│   │   │   └── ƒ floor_value(scene, point, characteristic) → int  (floor_color_at, Punktmessung)
│   │   └── ƒ read_all_sensors(state, profile, scene) → list[int]  (sortiert nach Index, SEN-12)
│   │
│   └── 1.7 Simulation (simulation) ✅ M6 – Fassade, einziger Einstieg für Controller
│       ├── Zustand: scene, initial_scene, profile, state, time, paused, client_connected
│       ├── step(dt): collision.move_in_scene (Kinematik + Kollision + Encoder), Zeit += dt (auch blockiert)
│       ├── Befehle: drive, turn, set_left_speed, set_right_speed, stop, set_pattern_led (auch in Pause)
│       ├── Abfragen: sensor_values(), snapshot() → Snapshot / RobotSnapshot / SensorReading (sensors.sense)
│       ├── Szene: move_object / rotate_object (inkl. "robot"), remove_object, load_scene, reset
│       └── Status: set_paused, set_client_connected (Trennen → Motoren stoppen)
│
├── 2 Controller (robiemu.controller)
│   ├── 2.1 Befehlsschicht (commands) ✅ M7a – gemeinsam für TCP und Web (DRY)
│   │   ├── Command-Datentypen (frozen): Drive, Turn, SetLeftDriveSpeed, SetRightDriveSpeed, Stop, GetSensorValues, SetPatternLED
│   │   └── ƒ execute(command, simulation) → Ergebnis (None | list[int])
│   │
│   ├── 2.2 TCP Controller (controller.tcp) – 2.2.1–2.2.3 ✅ M7b, 2.2.4 ✅ M8/M8.1 → COM-01..13, KOMP-*
│   │   ├── 2.2.1 Zeilentrenner: ƒ split_lines(rest, data, max_line_bytes) → (lines, rest)
│   │   │         CR|LF trennen, leere Zeilen verwerfen, Länge begrenzen  → COM-07, COM-08, COM-14 (ADR-16)
│   │   ├── 2.2.2 Protokoll-Parser: ƒ parse_request(line) → Command | ProtocolError  (line: nicht-leer, ohne Zeilenende)
│   │   │         ├── ƒ parse_int (tolerant: "50.0" → 50)          ⚑ OQ-12
│   │   │         └── ƒ parse_led_value ("True"/"false"/int)      → LED-02, W-05
│   │   ├── 2.2.3 Antwort-Formatierung: ƒ format_response(result) → "...\r\n"  → COM-03/04/06
│   │   └── 2.2.4 Sitzungsverwaltung (asyncio): SessionSlot, ƒ answer_line, TcpServer (M8)
│   │       ├── genau eine Verbindung, weitere abweisen             (OQ-14, M8: tcp.session)
│   │       ├── Inaktivitäts-Timeout                                (OQ-15, M8: tcp.server)
│   │       └── beim Trennen: stop + Status idle                     (OQ-15, M8: tcp.server)
│   │
│   └── 2.3 Web Controller (controller.web) ✅ M9
│       ├── 2.3.1 HTTP: statische View ausliefern (index.html, js, css)
│       ├── 2.3.2 WebSocket-Nachrichten (web.messages, rein)
│       │   ├── ƒ parse_client_message(text) → Ping | CommandAction | Szenen-Aktion | MessageError
│       │   └── ƒ snapshot_message(snapshot, tcp) → dict
│       ├── 2.3.3 Manuelle Steuerung → Commands (gleiche Befehlsschicht), OQ-25 → UI-12 (web.actions)
│       ├── 2.3.4 Szenen-Aktionen: verschieben, drehen, entfernen, reset, Szene laden (Katalog)
│       └── 2.3.5 Zustellung pro Browser, latest wins (web.hub, ADR-07)
│
├── 3 View (robiemu/view/static) – Browser, keine Physik  (3.1/3.2 ✅ M9 ohne Spur; 3.3/3.4 M11)
│   ├── 3.1 Verbindung: WebSocket öffnen, Snapshots empfangen, Aktionen senden
│   ├── 3.2 Darstellung (SVG): Spielfeld, Markierungen (grün), Hindernisse (lila),
│   │        Robi (Pose, Räder, Sensoren, Sensorstrahlen), Spur      → UI-01, UI-02, UI-08, UI-09
│   ├── 3.3 Panels: Sensorwert-Tabelle, Pattern-LEDs, Status-LEDs, Verbindung/Port,
│   │        Radgeschwindigkeiten, Encoder                            → UI-03, UI-04, UI-07, UI-10
│   └── 3.4 Interaktion: Ziehen/Drehen/Entfernen, manuelle Steuerung, Reset → UI-05, UI-06
│
└── 4 Runtime / Komposition (robiemu.app, robiemu.config, __main__)
    ├── 4.1 Konfiguration laden (Port, Takt, Profil, Startszene)     → COM-12, MOT-12
    ├── 4.2 Echtzeit-Simulationsschleife (fester Zeitschritt) ✅ M8 (realtime, runtime) → ENV-08, NFR-03
    ├── 4.3 Snapshot-Broadcast an alle Browser (~30 Hz)
    └── 4.4 Start: FastAPI + TCP-Server in **einer** asyncio-Event-Loop  → NFR-02, KOMP-05
              M8: Runtime headless (`--headless`); M10: dieselbe Runtime im lifespan (ADR-17)
```

## Unabhängigkeit der Teilprobleme

| Teilproblem | hängt ab von | testbar ohne |
|-------------|--------------|--------------|
| 1.1 Geometrie | – | alles andere |
| 1.2 Umgebung | 1.1 | Robot, Controller, View |
| 1.3 Roboter | – (nur Datentypen) | Umgebung, Geometrie |
| 1.4 Kinematik | 1.1 (Pose) | Umgebung, Sensoren |
| 1.5 Kollision | 1.1, 1.2 | Sensoren, Controller |
| 1.6 Sensoren | 1.1, 1.2, 1.3 | Kinematik, Controller |
| 1.7 Simulation | 1.2–1.6 | Netzwerk, Browser, Echtzeit |
| 2.1 Befehlsschicht | 1.7 (Schnittstelle) | Netzwerk |
| 2.2.1–2.2.3 Protokoll | 2.1 (Datentypen) | Socket, Simulation |
| 2.2.4 TCP-Sitzung | 2.1, 2.2.1–3 | Browser |
| 2.3 Web Controller | 2.1, 1.7 | TCP |
| 3 View | nur JSON-Vertrag (Snapshot, Aktionen) | Python-Code |
| 4 Runtime | alles | – (Integrationsebene) |

Die Blätter in 1.x und 2.2.1–2.2.3 sind reine Funktionen. Sie werden mit
Doctests (TST-01) entwickelt und brauchen weder Netzwerk noch Browser noch
Echtzeit.

## Rückverfolgbarkeit (Auszug)

| Anforderung | Teilproblem |
|-------------|-------------|
| GEN-03, COM-05 | 2.1, 2.2.2 |
| COM-06, W-01 | 1.3.1 (Profil bestimmt Sensoranzahl), 2.2.3 |
| COM-07, COM-08 (nicht-leere Requests beantworten), COM-14 | 2.2.1 (`split_lines`), 2.2.2 (ProtocolError → leere Zeile), 2.2.4 |
| ENV-01, ENV-02 | 1.2.2, 1.2.3, 3.2 |
| ENV-06 (Hindernis entfernen) | 1.2.5, 2.3.4, 3.4 |
| ENV-08, NFR-03 (Echtzeit) | 4.2 |
| KOMP-05, NFR-02 (Last) | 4.4, 2.2.4 |
| SEN-09, UI-03 | 1.7 `snapshot`, 3.3 |
| TST-01 | alle ƒ-Blätter |
