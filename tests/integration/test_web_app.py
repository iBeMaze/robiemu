"""Integrationstests des Web-Controllers (M9): statische View, WebSocket-Vertrag, Aktionen.

Alle Tests laufen gegen die echte App aus der Composition Root
(``robiemu.app.create_app``) mit FastAPI-``TestClient``. Der Test für langsame
Browser läuft gegen einen echten uvicorn-Server mit echten Sockets.
"""

from __future__ import annotations

import json
import math
import re
import socket
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import anyio
import pytest
from fastapi.testclient import TestClient
from websockets.sync.client import connect as ws_connect

from robiemu import __version__
from robiemu.app import create_app
from robiemu.config import Settings
from robiemu.controller.web.actions import scene_catalog
from robiemu.controller.web.app import STATIC_DIR, create_web_app
from robiemu.model.environment import Obstacle, example_scene
from robiemu.model.geometry import Circle, Vec2
from robiemu.model.simulation import Simulation

ROBOT_KEYS = {"pose", "motors", "encoders", "pattern_leds", "outline", "wheels", "collision", "sensors"}
SENSOR_KEYS = {"index", "kind", "value", "origin", "direction", "distance", "hit", "ray_end", "color"}


# --------------------------------------------------------------------------- Hilfen


@pytest.fixture()
def simulation() -> Simulation:
    return Simulation(example_scene())


@pytest.fixture()
def client(simulation: Simulation) -> Iterator[TestClient]:
    with TestClient(create_app(Settings(), simulation, with_runtime=False)) as test_client:
        yield test_client


RECEIVE_TIMEOUT_S = 5.0


async def _receive_within(stream, timeout: float):
    with anyio.fail_after(timeout):
        return await stream.receive()


def receive_json(session, timeout: float = RECEIVE_TIMEOUT_S) -> dict:
    """Wie ``session.receive_json()``, aber mit Timeout: Eine fehlende Nachricht lässt den Test
    fehlschlagen statt ihn endlos hängen zu lassen (TestClient wartet sonst unbegrenzt).

    Nutzt das Portal und den Empfangsstrom der Starlette-Testsitzung.
    """
    try:
        message = session.portal.call(_receive_within, session._send_rx, timeout)
    except TimeoutError:
        raise AssertionError(f"keine Nachricht innerhalb von {timeout} s") from None
    assert message["type"] == "websocket.send", message
    return json.loads(message["text"])


@contextmanager
def open_ws(client: TestClient) -> Iterator[tuple[object, dict, dict]]:
    """Verbindet und liest ``hello`` und den ersten Snapshot; schliesst am Ende."""
    with client.websocket_connect("/ws") as session:
        hello = receive_json(session)
        snapshot = receive_json(session)
        yield session, hello, snapshot


def send(session, message) -> dict:
    """Sendet eine Nachricht (dict oder roher Text) und liefert die nächste Antwort."""
    if isinstance(message, str):
        session.send_text(message)
    else:
        session.send_json(message)
    return receive_json(session)


def is_point(value) -> bool:
    return isinstance(value, list) and len(value) == 2 and all(isinstance(c, float) for c in value)


# --------------------------------------------------------------------------- HTTP und statische Dateien


def test_start_page_is_served(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "<h1>RobiEmu</h1>" in response.text and '<svg id="scene"' in response.text


@pytest.mark.parametrize(
    ("path", "content_type"),
    [
        ("/css/style.css", "text/css"),
        ("/js/main.js", "javascript"),
        ("/js/connection.js", "javascript"),
        ("/js/geometry.js", "javascript"),
        ("/js/scene_view.js", "javascript"),
    ],
)
def test_static_assets_are_served(client: TestClient, path: str, content_type: str) -> None:
    response = client.get(path)
    assert response.status_code == 200
    assert content_type in response.headers["content-type"]


def test_all_referenced_static_files_exist(client: TestClient) -> None:
    """Jede in index.html verlinkte Datei und jeder JS-Import wird ausgeliefert."""
    html = client.get("/").text
    paths = set(re.findall(r'(?:href|src)="((?:css|js)/[^"]+)"', html))
    for script in (STATIC_DIR / "js").glob("*.js"):
        paths |= {f"js/{name}" for name in re.findall(r'from "\./([^"]+)"', script.read_text(encoding="utf-8"))}
    assert {"css/style.css", "js/main.js", "js/connection.js", "js/geometry.js", "js/scene_view.js"} <= paths
    for path in sorted(paths):
        assert client.get(f"/{path}").status_code == 200, path


def test_unknown_path_returns_404(client: TestClient) -> None:
    assert client.get("/gibt-es-nicht.html").status_code == 404


# --------------------------------------------------------------------------- Verbindung, hello, ping


def test_websocket_hello_then_full_snapshot(client: TestClient, simulation: Simulation) -> None:
    with open_ws(client) as (session, hello, snapshot):
        assert hello == {"type": "hello", "app": "RobiEmu", "version": __version__}
        assert snapshot["type"] == "snapshot"
        assert snapshot["robot"]["pose"] == {"x": 0.3, "y": 0.75, "heading": 0.0}


def test_websocket_ping_pong_contract_unchanged(client: TestClient) -> None:
    with open_ws(client) as (session, _, _):
        pong = send(session, {"type": "ping", "id": 1})
        assert pong["type"] == "pong" and pong["id"] == 1 and isinstance(pong["server_time"], float)
        assert send(session, {"type": "ping"}) == {"type": "pong", "id": None, "server_time": pytest.approx(time.time(), abs=60)}
        assert send(session, {"type": "ping", "id": "abc"})["id"] == "abc"


# --------------------------------------------------------------------------- Snapshot-Vertrag


def test_snapshot_contract_all_fields_and_types(client: TestClient) -> None:
    """Vertragstest: genau die Felder und Typen, die die View erwartet (architecture.md §3.3)."""
    with open_ws(client) as (_, _, snap):
        pass
    assert set(snap) == {"type", "time", "paused", "robot", "scene", "walls", "connection"}
    assert isinstance(snap["time"], float) and snap["paused"] is False
    robot = snap["robot"]
    assert set(robot) == ROBOT_KEYS
    assert set(robot["pose"]) == {"x", "y", "heading"} and all(isinstance(v, float) for v in robot["pose"].values())
    assert robot["motors"] == {"left": 0, "right": 0} and robot["encoders"] == {"left": 0, "right": 0}
    assert len(robot["pattern_leds"]) == 4 and all(len(row) == 3 and all(v is False for v in row)
                                                  for row in robot["pattern_leds"])
    assert len(robot["outline"]) >= 3 and all(is_point(p) for p in robot["outline"])
    assert len(robot["wheels"]) == 2 and all(len(w) == 4 and all(is_point(p) for p in w) for w in robot["wheels"])
    assert set(robot["collision"]) == {"center", "radius", "overlapping"}
    assert is_point(robot["collision"]["center"]) and robot["collision"]["radius"] > 0
    assert robot["collision"]["overlapping"] is False
    assert [s["index"] for s in robot["sensors"]] == list(range(10))
    for sensor in robot["sensors"]:
        assert set(sensor) == SENSOR_KEYS and isinstance(sensor["value"], int) and is_point(sensor["origin"])
        if sensor["kind"] == "floor":
            assert sensor["direction"] is sensor["distance"] is sensor["hit"] is sensor["ray_end"] is None
            assert re.fullmatch(r"#[0-9a-f]{6}", sensor["color"])
        else:
            assert sensor["kind"] == "distance" and sensor["color"] is None
            assert is_point(sensor["direction"]) and is_point(sensor["ray_end"])
            assert (sensor["hit"] is None) == (sensor["distance"] is None)
    assert [s["kind"] for s in robot["sensors"]].count("floor") == 2
    scene = snap["scene"]
    assert set(scene) == {"name", "arena", "robot_start", "floor_color", "obstacles", "markings"}
    assert scene["arena"] == {"width": 2.0, "height": 1.5, "walls": True}
    assert scene["floor_color"] == "#ffffff"
    for item in scene["obstacles"] + scene["markings"]:
        assert set(item) == {"id", "color", "shape"} and item["shape"]["type"] in {"circle", "polygon"}
    assert {o["color"] for o in scene["obstacles"]} == {"#9b59b6"}
    assert "#2ecc71" in {m["color"] for m in scene["markings"]}
    assert len(snap["walls"]) == 4 and all(all(is_point(p) for p in wall) for wall in snap["walls"])
    assert snap["connection"] == {"client_connected": False, "tcp": None}     # M9: kein TCP-Server


def test_snapshot_sensor_values_and_hit_points_match_model(client: TestClient, simulation: Simulation) -> None:
    """Werte und geometrische Trefferpunkte exakt wie im Model (nicht aus gerundeten Werten)."""
    with open_ws(client) as (_, _, snap):
        pass
    model = simulation.snapshot().robot.sensors
    assert [s["value"] for s in snap["robot"]["sensors"]] == simulation.sensor_values()
    for sent, reading in zip(snap["robot"]["sensors"], model):
        assert sent["origin"] == [reading.origin.x, reading.origin.y]
        if reading.hit is not None:
            assert sent["hit"] == [reading.hit.x, reading.hit.y] and sent["distance"] == reading.distance
            # Treffer liegt geometrisch auf dem Strahl im Abstand distance
            expected = reading.origin + reading.direction * reading.distance
            assert math.isclose(sent["hit"][0], expected.x, abs_tol=1e-12)
            assert math.isclose(sent["hit"][1], expected.y, abs_tol=1e-12)
    assert any(s["hit"] is not None for s in snap["robot"]["sensors"])
    assert any(s["kind"] == "distance" and s["hit"] is None for s in snap["robot"]["sensors"])


def test_snapshot_geometry_is_world_coordinates(client: TestClient, simulation: Simulation) -> None:
    """Kontur, Räder und Kollisionskreis in Weltkoordinaten (SI, y nach oben), auch gedreht."""
    simulation.move_object("robot", 1.0, 0.4)
    simulation.rotate_object("robot", math.pi / 2)
    with open_ws(client) as (_, _, snap):
        pass
    model = simulation.snapshot().robot
    robot = snap["robot"]
    assert robot["outline"] == [[v.x, v.y] for v in model.outline]
    assert robot["wheels"] == [[[v.x, v.y] for v in wheel] for wheel in model.wheels]
    assert robot["collision"]["center"] == [model.collision_center.x, model.collision_center.y]
    # Kontur liegt um die Pose; bei 90° zeigt die Front (Sensoren 2/3) nach +y
    xs, ys = zip(*robot["outline"])
    assert min(xs) < 1.0 < max(xs) and min(ys) < 0.4 < max(ys)
    front = [s for s in robot["sensors"] if s["index"] in (2, 3)]
    assert all(s["origin"][1] > 0.4 and math.isclose(s["direction"][1], 1.0) for s in front)


def test_snapshot_reports_sensor_inside_obstacle_sen11(client: TestClient, simulation: Simulation) -> None:
    simulation.move_object("robot", 0.58, 0.3)
    simulation.rotate_object("robot", 0.5)
    with open_ws(client) as (_, _, snap):
        pass
    inside = [s for s in snap["robot"]["sensors"] if s["kind"] == "distance" and s["distance"] == 0.0]
    assert inside and all(s["hit"] == s["ray_end"] == s["origin"] and s["value"] == 0 for s in inside)
    assert snap["robot"]["collision"]["overlapping"] is True


def test_walls_follow_arena_setting(simulation: Simulation) -> None:
    scene = replace(example_scene(), name="offen", arena=replace(example_scene().arena, walls=False))
    with TestClient(create_app(Settings(), Simulation(scene), with_runtime=False)) as client:
        with open_ws(client) as (_, _, snap):
            pass
    assert snap["scene"]["arena"]["walls"] is False and snap["walls"] == []


# --------------------------------------------------------------------------- Aktionen


@pytest.mark.parametrize(
    ("name", "args", "expected"),
    [
        ("drive", [55], {"left": 55, "right": 55}),
        ("drive", [150.4], {"left": 100, "right": 100}),            # Begrenzung im Model
        ("turn", [20], {"left": 20, "right": -20}),
        ("setLeftDriveSpeed", [-7], {"left": -7, "right": 0}),
        ("setRightDriveSpeed", [3.6], {"left": 0, "right": 4}),
        ("stop", [], {"left": 0, "right": 0}),
    ],
)
def test_motor_commands_via_shared_command_layer(client: TestClient, name, args, expected) -> None:
    with open_ws(client) as (session, _, _):
        snap = send(session, {"type": "command", "name": name, "args": args})
    assert snap["type"] == "snapshot" and snap["robot"]["motors"] == expected


def test_led_command(client: TestClient) -> None:
    with open_ws(client) as (session, _, _):
        snap = send(session, {"type": "command", "name": "setPatternLED", "args": [3, 2, True]})
        assert snap["robot"]["pattern_leds"][3] == [False, False, True]
        snap = send(session, {"type": "command", "name": "setPatternLED", "args": [3, 2, False]})
        assert snap["robot"]["pattern_leds"][3] == [False, False, False]


def test_scene_actions(client: TestClient, simulation: Simulation) -> None:
    with open_ws(client) as (session, _, _):
        snap = send(session, {"type": "move_object", "id": "robot", "x": 0.5, "y": 0.25})
        assert snap["robot"]["pose"] == {"x": 0.5, "y": 0.25, "heading": 0.0}
        snap = send(session, {"type": "rotate_object", "id": "robot", "angle": 1.0})
        assert snap["robot"]["pose"]["heading"] == 1.0
        snap = send(session, {"type": "move_object", "id": "zylinder", "x": 1.5, "y": 1.0})
        zylinder = next(o for o in snap["scene"]["obstacles"] if o["id"] == "zylinder")
        assert zylinder["shape"]["cx"] == 1.5 and zylinder["shape"]["cy"] == 1.0
        snap = send(session, {"type": "rotate_object", "id": "mauer", "angle": math.pi / 2})
        mauer = next(o for o in snap["scene"]["obstacles"] if o["id"] == "mauer")
        assert mauer["shape"]["points"] != [[0.6, 0.0], [0.65, 0.0], [0.65, 0.4], [0.6, 0.4]]
        snap = send(session, {"type": "remove_object", "id": "fleck"})
        assert "fleck" not in [m["id"] for m in snap["scene"]["markings"]]
        snap = send(session, {"type": "set_paused", "paused": True})
        assert snap["paused"] is True
        snap = send(session, {"type": "reset"})
        assert snap["robot"]["pose"] == {"x": 0.3, "y": 0.75, "heading": 0.0}
        assert "fleck" in [m["id"] for m in snap["scene"]["markings"]]
        assert snap["paused"] is True                                # Reset erhält den Pause-Status
        snap = send(session, {"type": "set_paused", "paused": False})
        assert snap["paused"] is False
    assert simulation.paused is False


def test_load_scene_from_catalog_only(tmp_path: Path) -> None:
    """Nur bekannte Namen; der Startname aus --scene ist enthalten, Pfade sind keine Namen."""
    start = replace(example_scene(), name="wand", obstacles=())
    simulation = Simulation(start)
    with TestClient(create_app(Settings(), simulation, with_runtime=False)) as client:
        with open_ws(client) as (session, _, snap):
            assert snap["scene"]["name"] == "wand"
            simulation.drive(30)
            loaded = send(session, {"type": "load_scene", "name": "beispiel"})
            assert loaded["scene"]["name"] == "beispiel" and len(loaded["scene"]["obstacles"]) == 2
            assert loaded["robot"]["motors"] == {"left": 0, "right": 0} and loaded["time"] == 0.0
            back = send(session, {"type": "load_scene", "name": "wand"})
            assert back["scene"]["name"] == "wand"
            for name in ("../scenes/x.json", str(tmp_path / "x.json"), "/etc/passwd", "Beispiel"):
                error = send(session, {"type": "load_scene", "name": name})
                assert error["type"] == "error" and "unbekannte Szene" in error["message"]
            assert send(session, {"type": "load_scene", "name": ["beispiel"]})["type"] == "error"
    assert simulation.scene.name == "wand"


def test_load_scene_from_settings_scene_file(tmp_path: Path) -> None:
    """Composition Root: --scene wird die Startszene und ist im Katalog."""
    path = tmp_path / "wand.json"
    path.write_text(json.dumps({
        "name": "wand", "arena": {"width": 1.0, "height": 1.0},
        "robot_start": {"x": 0.3, "y": 0.5, "heading": 0.0},
        "obstacles": [{"id": "w", "shape": {"type": "rect", "x": 0.5, "y": 0.0, "w": 0.05, "h": 1.0}}],
    }), encoding="utf-8")
    app = create_app(Settings(scene_path=str(path)), with_runtime=False)
    assert app.state.simulation.scene.name == "wand"
    with TestClient(app) as client:
        with open_ws(client) as (session, _, snap):
            assert snap["scene"]["arena"]["width"] == 1.0
            assert send(session, {"type": "load_scene", "name": "beispiel"})["scene"]["name"] == "beispiel"


# --------------------------------------------------------------------------- OQ-25


@pytest.mark.parametrize(("name", "args"), [
    ("drive", [50]), ("turn", [-30]), ("setLeftDriveSpeed", [10]), ("setRightDriveSpeed", [10]),
])
def test_manual_drive_rejected_while_tcp_client_connected(simulation: Simulation, name, args) -> None:
    simulation.set_client_connected(True)
    simulation.drive(40)                                            # das Steuerprogramm fährt
    with TestClient(create_app(Settings(), simulation, with_runtime=False)) as client:
        with open_ws(client) as (session, _, snap):
            assert snap["connection"]["client_connected"] is True
            error = send(session, {"type": "command", "name": name, "args": args})
            assert error["type"] == "error" and "OQ-25" in error["message"] and name in error["message"]
            assert send(session, {"type": "ping", "id": 9})["id"] == 9   # kein Snapshot dazwischen
    assert (simulation.state.left_command, simulation.state.right_command) == (40, 40)


@pytest.mark.parametrize("on", [True, False])
def test_pattern_led_rejected_while_tcp_client_connected(simulation: Simulation, on: bool) -> None:
    """OQ-25 (Prompt 037): Das Steuerprogramm hat auch die Hoheit über die Pattern-LEDs."""
    simulation.set_client_connected(True)
    simulation.set_pattern_led(1, 2, True)                           # vom Steuerprogramm gesetzt
    before = simulation.state.pattern_leds
    with TestClient(create_app(Settings(), simulation, with_runtime=False)) as client:
        with open_ws(client) as (session, _, _):
            for row, col in ((1, 2), (0, 0)):
                error = send(session, {"type": "command", "name": "setPatternLED", "args": [row, col, on]})
                assert error["type"] == "error" and "OQ-25" in error["message"]
                assert "setPatternLED" in error["message"]
            assert send(session, {"type": "ping", "id": 7})["id"] == 7   # kein Snapshot dazwischen
    assert simulation.state.pattern_leds == before
    simulation.set_pattern_led(1, 2, False)                          # TCP-Befehl wirkt weiter
    assert simulation.state.pattern_leds[1][2] is False


def test_lock_ends_when_tcp_client_disconnects(simulation: Simulation) -> None:
    """Die Sperre ist kein Latch: Nach dem Trennen sind Fahr- und LED-Befehle wieder erlaubt."""
    with TestClient(create_app(Settings(), simulation, with_runtime=False)) as client:
        with open_ws(client) as (session, _, _):
            simulation.set_client_connected(True)
            assert send(session, {"type": "command", "name": "setPatternLED", "args": [0, 1, True]})["type"] == "error"
            assert send(session, {"type": "command", "name": "drive", "args": [20]})["type"] == "error"
            simulation.set_client_connected(False)
            snap = send(session, {"type": "command", "name": "setPatternLED", "args": [0, 1, True]})
            assert snap["type"] == "snapshot" and snap["robot"]["pattern_leds"][0][1] is True
            assert send(session, {"type": "command", "name": "drive", "args": [20]})["robot"]["motors"] == \
                {"left": 20, "right": 20}


def test_stop_and_other_actions_allowed_while_tcp_client_connected(simulation: Simulation) -> None:
    simulation.set_client_connected(True)
    simulation.drive(40)
    with TestClient(create_app(Settings(), simulation, with_runtime=False)) as client:
        with open_ws(client) as (session, _, _):
            assert send(session, {"type": "command", "name": "stop", "args": []})["robot"]["motors"] == \
                {"left": 0, "right": 0}
            for message in ({"type": "move_object", "id": "robot", "x": 0.4, "y": 0.4},
                            {"type": "rotate_object", "id": "robot", "angle": 0.2},
                            {"type": "remove_object", "id": "zylinder"},
                            {"type": "set_paused", "paused": True},
                            {"type": "reset"},
                            {"type": "load_scene", "name": "beispiel"}):
                assert send(session, message)["type"] == "snapshot", message
    simulation.drive(25)                                            # späterer TCP-Befehl wirkt weiter
    assert simulation.state.left_command == 25 and simulation.client_connected is True


# --------------------------------------------------------------------------- Mehrere Browser


def test_multiple_browsers_see_same_simulation(client: TestClient, simulation: Simulation) -> None:
    with open_ws(client) as (a, _, snap_a), open_ws(client) as (b, _, snap_b):
        assert snap_a == snap_b
        from_a = send(a, {"type": "move_object", "id": "robot", "x": 0.9, "y": 0.9})
        at_b = receive_json(b)
        assert from_a == at_b and at_b["robot"]["pose"]["x"] == 0.9
        from_b = send(b, {"type": "remove_object", "id": "mauer"})
        assert receive_json(a) == from_b
        error = send(b, {"type": "remove_object", "id": "mauer"})          # Fehler nur an den Absender
        assert error["type"] == "error"
        assert send(a, {"type": "ping", "id": 1})["type"] == "pong"
    assert simulation.state.pose.x == 0.9 and client.app.state.hub.clients == 0


def test_disconnect_and_reconnect(client: TestClient) -> None:
    with open_ws(client) as (session, _, _):
        send(session, {"type": "move_object", "id": "robot", "x": 1.2, "y": 0.3})
    with open_ws(client) as (session2, hello, snap):
        assert hello["type"] == "hello" and snap["robot"]["pose"]["x"] == 1.2
        assert client.app.state.hub.clients == 1
    assert client.app.state.hub.clients == 0


# --------------------------------------------------------------------------- Ungültige Nachrichten (F-29)


INVALID = [
    ("kein json", "JSON-Objekt erwartet"),
    ("[1, 2]", "JSON-Objekt erwartet"),
    ('{"type": "fly"}', "unbekannter Nachrichtentyp"),
    ('{"id": 1}', "unbekannter Nachrichtentyp"),
    ('{"type": "command", "name": "fly", "args": []}', "unbekannter Befehl"),
    ('{"type": "command", "name": "getDistSensorValues", "args": []}', "unbekannter Befehl"),
    ('{"type": "command", "name": "drive", "args": []}', "1 Argument(e) erwartet"),
    ('{"type": "command", "name": "drive", "args": [1, 2]}', "1 Argument(e) erwartet"),
    ('{"type": "command", "name": "drive", "args": 50}', "args muss eine Liste sein"),
    ('{"type": "command", "name": "drive"}', "fehlende Felder"),
    ('{"type": "command", "name": "drive", "args": [true]}', "muss eine Zahl sein"),
    ('{"type": "command", "name": "drive", "args": ["50"]}', "muss eine Zahl sein"),
    ('{"type": "command", "name": "drive", "args": [NaN]}', "NaN ist kein gültiges JSON"),
    ('{"type": "command", "name": "drive", "args": [Infinity]}', "Infinity ist kein gültiges JSON"),
    ('{"type": "command", "name": "drive", "args": [1e999]}', "Zahl ausserhalb des Wertebereichs"),   # F-35: schon beim Dekodieren
    ('{"type": "command", "name": "drive", "args": [' + "9" * 400 + "]}", "muss endlich sein"),
    ('{"type": "command", "name": "setPatternLED", "args": [4, 0, true]}', "LED-Position"),
    ('{"type": "command", "name": "setPatternLED", "args": [0, 1.5, true]}', "Ganzzahl"),
    ('{"type": "command", "name": "setPatternLED", "args": [true, 0, true]}', "Ganzzahl"),
    ('{"type": "command", "name": "setPatternLED", "args": [0, 0, 1]}', "LED-Zustand muss bool"),
    ('{"type": "command", "name": "setPatternLED", "args": [0, 0, "true"]}', "LED-Zustand muss bool"),
    ('{"type": "move_object", "id": "robot", "x": true, "y": 0.5}', "x muss eine Zahl sein"),
    ('{"type": "move_object", "id": "robot", "x": 0.5, "y": "0.5"}', "y muss eine Zahl sein"),
    ('{"type": "move_object", "id": "robot", "x": 0.5, "y": -Infinity}', "-Infinity ist kein gültiges JSON"),
    ('{"type": "move_object", "id": "robot", "x": 0.5}', "fehlende Felder ['y']"),
    ('{"type": "move_object", "id": "robot", "x": 0.5, "y": 0.5, "z": 1}', "unbekannte Felder ['z']"),
    ('{"type": "move_object", "id": "gibt-es-nicht", "x": 0.5, "y": 0.5}', "unbekannte Objekt-ID"),
    ('{"type": "move_object", "id": 7, "x": 0.5, "y": 0.5}', "id muss ein nicht-leerer Text sein"),
    ('{"type": "move_object", "id": "", "x": 0.5, "y": 0.5}', "id muss ein nicht-leerer Text sein"),
    ('{"type": "rotate_object", "id": "robot", "angle": "1.0"}', "Winkel muss eine Zahl sein"),
    ('{"type": "rotate_object", "id": "robot", "angle": false}', "Winkel muss eine Zahl sein"),
    ('{"type": "rotate_object", "id": "nichts", "angle": 1.0}', "unbekannte Objekt-ID"),
    ('{"type": "remove_object", "id": "robot"}', "Robi kann nicht entfernt werden"),
    ('{"type": "remove_object", "id": "nichts"}', "unbekannte Objekt-ID"),
    ('{"type": "set_paused", "paused": 1}', "paused muss bool sein"),
    ('{"type": "set_paused", "paused": "true"}', "paused muss bool sein"),
    ('{"type": "reset", "hard": true}', "unbekannte Felder"),
    ('{"type": "load_scene"}', "fehlende Felder"),
]


@pytest.mark.parametrize(("raw", "expected"), INVALID)
def test_invalid_messages_error_without_state_change(client: TestClient, simulation: Simulation, raw, expected) -> None:
    before = simulation.snapshot()
    with open_ws(client) as (session, _, _):
        error = send(session, raw)
        assert error["type"] == "error" and expected in error["message"], error
        assert send(session, {"type": "ping", "id": 5})["id"] == 5            # Verbindung bleibt, kein Snapshot
    assert simulation.snapshot() == before                                   # keine (Teil-)Änderung


def test_binary_frame_is_rejected(client: TestClient, simulation: Simulation) -> None:
    before = simulation.snapshot()
    with open_ws(client) as (session, _, _):
        session.send_bytes(b'{"type": "reset"}')
        error = receive_json(session)
        assert error["type"] == "error" and "Textnachricht" in error["message"]
        assert send(session, {"type": "ping", "id": 1})["type"] == "pong"
    assert simulation.snapshot() == before


def test_no_partial_change_when_second_coordinate_invalid(client: TestClient, simulation: Simulation) -> None:
    """F-29: x gültig, y ungültig → weder x noch y übernommen."""
    with open_ws(client) as (session, _, _):
        assert send(session, {"type": "move_object", "id": "robot", "x": 1.5, "y": True})["type"] == "error"
        assert send(session, {"type": "move_object", "id": "zylinder", "x": 0.2, "y": "1"})["type"] == "error"
    assert simulation.state.pose.x == 0.3
    assert next(o for o in simulation.scene.obstacles if o.id == "zylinder").shape.center == Vec2(1.7, 1.2)


# --------------------------------------------------------------------------- Langsamer Browser (ADR-07, echter Server)


def _big_scene():
    """Beispielszene mit vielen Hindernissen: grosse Snapshots füllen Socket-Puffer schnell."""
    extra = tuple(Obstacle(f"p{i}", Circle(Vec2(0.05 + (i % 40) * 0.048, 1.45 - (i // 40) * 0.01), 0.002))
                  for i in range(400))
    scene = example_scene()
    return replace(scene, obstacles=scene.obstacles + extra)


@pytest.fixture()
def live_server(web_server):
    """Echter uvicorn-Server mit grosser Szene und kurzem Sende-Timeout (0.5 s)."""
    simulation = Simulation(_big_scene())
    app = create_web_app(simulation, scene_catalog(simulation.initial_scene), send_timeout=0.5)
    return app, web_server(app)


def _open_raw_websocket(port: int) -> socket.socket:
    """WebSocket-Handshake über einen rohen Socket, der danach garantiert nichts mehr liest."""
    raw = socket.socket()
    raw.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)     # kleiner Empfangspuffer → schneller Gegendruck
    raw.settimeout(RECEIVE_TIMEOUT_S)                              # Handshake ohne Antwort → Fehler statt Hänger
    raw.connect(("127.0.0.1", port))
    raw.sendall(b"GET /ws HTTP/1.1\r\nHost: 127.0.0.1\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                b"Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n\r\n")
    assert raw.recv(64).startswith(b"HTTP/1.1 101")
    return raw


def test_slow_browser_does_not_block_others(live_server) -> None:
    """ADR-07: Ein Browser, der nicht liest, verzögert die anderen nicht und wird nach dem Sende-Timeout entfernt."""
    app, port = live_server
    raw = _open_raw_websocket(port)
    try:
        with ws_connect(f"ws://127.0.0.1:{port}/ws", max_size=None) as fast:
            assert json.loads(fast.recv(timeout=5))["type"] == "hello"
            assert len(fast.recv(timeout=5)) > 30_000                # grosser Snapshot
            assert app.state.hub.clients == 2
            latencies, removed_at, i = [], None, 0
            start = time.monotonic()
            while time.monotonic() - start < 10:
                sent = time.monotonic()
                fast.send(json.dumps({"type": "set_paused", "paused": i % 2 == 0}))
                snap = json.loads(fast.recv(timeout=5))
                latencies.append(time.monotonic() - sent)
                assert snap["type"] == "snapshot" and snap["paused"] is (i % 2 == 0)
                i += 1
                if removed_at is None and app.state.hub.clients == 1:
                    removed_at = time.monotonic() - start
                if removed_at is not None and time.monotonic() - start > removed_at + 0.2:
                    break
            assert removed_at is not None, "langsamer Browser wurde nicht entfernt"
            assert 0.5 <= removed_at < 5, removed_at                   # nach dem Sende-Timeout (0.5 s)
            assert max(latencies) < 0.25, max(latencies)               # schneller Browser nie aufgehalten
    finally:
        raw.close()
