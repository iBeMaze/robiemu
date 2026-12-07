"""Gemeinsamer Betrieb (M10): Webapp + Echtzeit-Simulation + TCP-Server + Broadcast in einer Event-Loop.

Jeder Test startet die vollständige App aus der Composition Root
(``create_app`` mit Runtime) in einem echten uvicorn-Server (eigener Thread,
freie Ports). Browser sind ``websockets``-Clients, das Steuerprogramm ist die
**unveränderte Original-RobiAPI** bzw. ein Raw-Socket. Alle Empfänge haben
Timeouts; ein fehlerhafter Test schlägt fehl statt zu hängen.
"""

from __future__ import annotations

import json
import socket
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import pytest
import uvicorn
from websockets.sync.client import ClientConnection, connect

from robiemu.app import create_app
from robiemu.config import Settings
from robiemu.model.environment import example_scene
from robiemu.model.simulation import Simulation

TIMEOUT_S = 5.0


class LiveApp:
    """Vollständige RobiEmu-App in einem echten uvicorn-Server (Thread)."""

    def __init__(self, settings: Settings | None = None, simulation: Simulation | None = None) -> None:
        self.settings = settings or Settings(tcp_port=0)
        self.simulation = simulation or Simulation(example_scene())
        self.failures: list[BaseException] = []
        self.app = create_app(self.settings, self.simulation, on_fatal=self.failures.append)
        config = uvicorn.Config(self.app, host="127.0.0.1", port=0, log_level="warning", ws_ping_interval=None)
        self.server = uvicorn.Server(config)
        self.thread = threading.Thread(target=self.server.run, daemon=True, name="uvicorn-m10")
        self.thread.start()
        deadline = time.monotonic() + 10
        while not self.server.started:
            assert self.thread.is_alive() and time.monotonic() < deadline, "uvicorn nicht gestartet"
            time.sleep(0.01)
        self.http_port: int = self.server.servers[0].sockets[0].getsockname()[1]
        self.tcp_port: int = self.app.state.runtime.tcp.port

    @property
    def hub(self) -> Any:
        return self.app.state.hub

    @contextmanager
    def browser(self) -> Iterator[ClientConnection]:
        """Neuer Browser-Client (Kontextmanager); ``hello`` ist bereits gelesen."""
        url = f"ws://127.0.0.1:{self.http_port}/ws"
        with connect(url, open_timeout=TIMEOUT_S, max_size=None, max_queue=None) as ws:
            assert json.loads(ws.recv(timeout=TIMEOUT_S))["type"] == "hello"
            yield ws

    def stop(self, timeout: float = 10.0) -> None:
        self.server.should_exit = True
        self.thread.join(timeout=timeout)
        assert not self.thread.is_alive(), "Server wurde nicht beendet"


@pytest.fixture
def live() -> Iterator[Callable[..., LiveApp]]:
    apps: list[LiveApp] = []

    def start(**kwargs: Any) -> LiveApp:
        app = LiveApp(**kwargs)
        apps.append(app)
        return app

    yield start
    for app in apps:
        if app.thread.is_alive():
            app.stop()
        assert not app.failures, app.failures


def next_snapshot(ws: ClientConnection, timeout: float = TIMEOUT_S) -> dict:
    """Nächster Snapshot (andere Nachrichten werden übersprungen)."""
    deadline = time.monotonic() + timeout
    while True:
        message = json.loads(ws.recv(timeout=max(0.01, deadline - time.monotonic())))
        if message["type"] == "snapshot":
            return message


def latest_snapshot(ws: ClientConnection) -> dict:
    """Neuester Snapshot: gepufferte Nachrichten verwerfen, dann ggf. auf den nächsten warten."""
    latest = None
    while True:
        try:
            message = json.loads(ws.recv(timeout=0))
        except TimeoutError:
            break
        if message["type"] == "snapshot":
            latest = message
    return latest if latest is not None else next_snapshot(ws)


def read_sensors(api: Any) -> list[int]:
    """Original-RobiAPI: ``getDistSensorValues`` holt alle Werte, ``readSensor`` liest einen davon."""
    api.getDistSensorValues()
    return [api.readSensor(i) for i in range(10)]


def wait_snapshot(ws: ClientConnection, predicate: Callable[[dict], bool], timeout: float = TIMEOUT_S) -> dict:
    """Liest Snapshots, bis einer ``predicate`` erfüllt (sonst Fehler nach ``timeout``)."""
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        last = next_snapshot(ws, deadline - time.monotonic())
        if predicate(last):
            return last
    raise AssertionError(f"Bedingung nicht erreicht; letzter Snapshot: {json.dumps(last)[:400]}")


def send_action(ws: ClientConnection, message: dict) -> dict:
    """Sendet eine Aktion und liefert die erste Nicht-Snapshot-Antwort bzw. den Snapshot danach.

    Bei laufendem Broadcast kann vor der Antwort ein periodischer Snapshot kommen;
    ``error``/``pong`` werden deshalb gezielt gesucht.
    """
    ws.send(json.dumps(message))
    deadline = time.monotonic() + TIMEOUT_S
    while True:
        reply = json.loads(ws.recv(timeout=max(0.01, deadline - time.monotonic())))
        if reply["type"] != "snapshot":
            return reply
        if message["type"] != "ping" and _reflects(message, reply):
            return reply


def _reflects(message: dict, snapshot: dict) -> bool:
    """Zeigt der Snapshot die Wirkung einer erlaubten Aktion?"""
    kind = message["type"]
    if kind == "set_paused":
        return snapshot["paused"] is message["paused"]
    if kind == "move_object" and message["id"] == "robot":
        return abs(snapshot["robot"]["pose"]["x"] - message["x"]) < 1e-9
    if kind == "command" and message["name"] == "stop":
        return snapshot["robot"]["motors"] == {"left": 0, "right": 0}
    if kind in ("reset", "load_scene"):
        return snapshot["time"] == 0.0 or snapshot["paused"]
    return True


@contextmanager
def tcp_client(port: int) -> Iterator[tuple[socket.socket, Any]]:
    sock = socket.create_connection(("127.0.0.1", port), timeout=TIMEOUT_S)
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    rfile = sock.makefile("rb")
    try:
        yield sock, rfile
    finally:
        rfile.close()
        sock.close()


def ask(conn: tuple[socket.socket, Any], line: str) -> str:
    sock, rfile = conn
    sock.sendall(line.encode() + b"\r\n")
    return rfile.readline().decode().rstrip("\r\n")


# --------------------------------------------------------------------------- Status und Bewegung


def test_one_simulation_for_runtime_tcp_and_web(live) -> None:
    app = live()
    assert app.app.state.runtime.simulation is app.simulation is app.app.state.simulation
    assert app.app.state.runtime.running


def test_tcp_connection_changes_status_shows_bound_port_and_peer(live, robi_api) -> None:
    app = live()
    with app.browser() as ws:
        idle = next_snapshot(ws)
        assert idle["connection"] == {"client_connected": False,
                                      "tcp": {"host": "127.0.0.1", "port": app.tcp_port, "peer": None}}
        assert app.tcp_port != 0                                   # Port 0 → tatsächlich gebundener Port
        api = robi_api(app.tcp_port)
        local = api.verbindung.gibSocket().getsockname()
        busy = wait_snapshot(ws, lambda s: s["connection"]["client_connected"])
        assert busy["connection"]["tcp"]["peer"] == f"{local[0]}:{local[1]}"
        api.drive(60)
        wait_snapshot(ws, lambda s: s["robot"]["motors"] == {"left": 60, "right": 60})
        api.disconnect()
        after = wait_snapshot(ws, lambda s: not s["connection"]["client_connected"])
        assert after["connection"]["tcp"]["peer"] is None
        assert after["robot"]["motors"] == {"left": 0, "right": 0}       # Disconnect stoppt die Motoren


def test_motor_commands_move_robot_visibly_with_time_encoders_and_sensors(live, robi_api) -> None:
    app = live()
    with app.browser() as ws:
        start = latest_snapshot(ws)
        api = robi_api(app.tcp_port)
        api.drive(100)
        sensor_series = []
        for _ in range(3):
            time.sleep(0.4)
            sensor_series.append(tuple(read_sensors(api)))
        # Ab Simulationszeit +1 s muss der Robi (vmax ≈ 0,098 m/s) deutlich vorwärts gefahren sein.
        moved = wait_snapshot(ws, lambda s: s["time"] >= start["time"] + 1.0)
        assert moved["robot"]["pose"]["x"] > start["robot"]["pose"]["x"] + 0.05
        assert moved["robot"]["encoders"]["left"] > start["robot"]["encoders"]["left"] + 100
        assert len(set(sensor_series)) > 1                                  # Sensorwerte ändern sich
        api.stop()


def test_snapshots_arrive_at_about_30_hz_and_are_continuous(live) -> None:
    app = live()
    with app.browser() as ws:
        next_snapshot(ws)
        start = time.monotonic()
        times = []
        while time.monotonic() - start < 2.0:
            times.append(next_snapshot(ws)["time"])
        rate = len(times) / (time.monotonic() - start)
        assert 25 <= rate <= 35, rate
        assert times == sorted(times) and times[-1] > times[0] + 1.5           # Simulationszeit läuft


def test_no_snapshots_generated_without_browsers(live) -> None:
    app = live()
    time.sleep(0.5)
    stats = app.app.state.broadcast
    assert stats.ticks >= 10 and stats.generated == 0
    with app.browser() as ws:
        next_snapshot(ws)
        next_snapshot(ws)
    assert stats.generated >= 1


def test_multiple_browsers_see_the_same_simulation(live) -> None:
    app = live()
    with app.browser() as a, app.browser() as b:
        assert send_action(a, {"type": "set_paused", "paused": True})["paused"] is True
        sa = wait_snapshot(a, lambda s: s["paused"])
        sb = wait_snapshot(b, lambda s: s["paused"])
        assert sa["time"] == sb["time"] and sa["robot"] == sb["robot"]
        send_action(b, {"type": "move_object", "id": "robot", "x": 0.9, "y": 0.9})
        assert wait_snapshot(a, lambda s: s["robot"]["pose"]["x"] == 0.9)["robot"]["pose"]["y"] == 0.9


# --------------------------------------------------------------------------- OQ-25 im gemeinsamen Betrieb


def test_browser_motor_and_led_rejected_while_tcp_connected_stop_allowed(live, robi_api) -> None:
    app = live()
    with app.browser() as ws:
        api = robi_api(app.tcp_port)
        wait_snapshot(ws, lambda s: s["connection"]["client_connected"])
        api.drive(40)
        api.setPatternLED(1, 1, True)
        for name, args in (("drive", [80]), ("turn", [10]), ("setLeftDriveSpeed", [5]),
                           ("setRightDriveSpeed", [5]), ("setPatternLED", [1, 1, False])):
            reply = send_action(ws, {"type": "command", "name": name, "args": args})
            assert reply["type"] == "error" and "OQ-25" in reply["message"], (name, reply)
        state = next_snapshot(ws)
        assert state["robot"]["motors"] == {"left": 40, "right": 40}
        assert state["robot"]["pattern_leds"][1][1] is True
        stopped = send_action(ws, {"type": "command", "name": "stop", "args": []})
        assert stopped["robot"]["motors"] == {"left": 0, "right": 0}
        api.drive(-30)                                                   # nach Stop wirken TCP-Befehle weiter
        wait_snapshot(ws, lambda s: s["robot"]["motors"] == {"left": -30, "right": -30})


# --------------------------------------------------------------------------- Pause, Reset, Szene


def test_pause_freezes_pose_encoders_and_time_but_not_network(live, robi_api) -> None:
    app = live()
    with app.browser() as ws:
        api = robi_api(app.tcp_port)
        api.drive(100)
        time.sleep(0.3)
        send_action(ws, {"type": "set_paused", "paused": True})
        frozen = wait_snapshot(ws, lambda s: s["paused"])
        start = time.monotonic()
        later = []
        while time.monotonic() - start < 1.0:
            later.append(next_snapshot(ws))
        assert len(later) >= 25                                          # Broadcast läuft weiter
        for snapshot in later:
            assert snapshot["time"] == frozen["time"]
            assert snapshot["robot"]["pose"] == frozen["robot"]["pose"]
            assert snapshot["robot"]["encoders"] == frozen["robot"]["encoders"]
        values = read_sensors(api)                                       # TCP-Abfrage während Pause
        assert len(values) == 10 and read_sensors(api) == values         # eingefroren: gleiche Werte
        assert ask_ping(ws)["type"] == "pong"
        send_action(ws, {"type": "set_paused", "paused": False})
        wait_snapshot(ws, lambda s: s["time"] > frozen["time"] + 0.2)


def ask_ping(ws: ClientConnection) -> dict:
    return send_action(ws, {"type": "ping", "id": 42})


def test_reset_and_scene_change_keep_pause_and_connection_status(live, robi_api) -> None:
    app = live()
    with app.browser() as ws:
        api = robi_api(app.tcp_port)
        wait_snapshot(ws, lambda s: s["connection"]["client_connected"])
        send_action(ws, {"type": "set_paused", "paused": True})
        for action in ({"type": "reset"}, {"type": "load_scene", "name": "beispiel"}):
            after = send_action(ws, action)
            assert after["type"] == "snapshot", after
            assert after["paused"] is True and after["connection"]["client_connected"] is True
            assert after["connection"]["tcp"]["peer"] is not None
        assert len(read_sensors(api)) == 10


def test_reconnect_without_restart(live, robi_api) -> None:
    app = live()
    with app.browser() as ws:
        for speed in (30, -20):
            api = robi_api(app.tcp_port)
            api.drive(speed)
            wait_snapshot(ws, lambda s, v=speed: s["robot"]["motors"]["left"] == v)
            api.disconnect()
            wait_snapshot(ws, lambda s: not s["connection"]["client_connected"]
                          and s["robot"]["motors"]["left"] == 0)


# --------------------------------------------------------------------------- Zustellung unter Broadcast


def test_pong_and_error_never_lost_between_periodic_snapshots(live) -> None:
    app = live()
    with app.browser() as ws:
        for i in range(30):
            ws.send(json.dumps({"type": "ping", "id": i}))
            ws.send(json.dumps({"type": "remove_object", "id": f"fehlt-{i}"}))
        pongs, errors = [], 0
        deadline = time.monotonic() + TIMEOUT_S
        while (len(pongs) < 30 or errors < 30) and time.monotonic() < deadline:
            message = json.loads(ws.recv(timeout=TIMEOUT_S))
            if message["type"] == "pong":
                pongs.append(message["id"])
            elif message["type"] == "error":
                errors += 1
        assert pongs == list(range(30)) and errors == 30


def test_slow_browser_does_not_block_fast_browser_under_broadcast(live) -> None:
    app = live(simulation=Simulation(_big_scene()))
    app.hub.send_timeout = 0.5
    raw = _raw_websocket(app.http_port)                                  # liest nach dem Handshake nichts
    try:
        with app.browser() as fast:
            next_snapshot(fast)
            start = time.monotonic()
            count = 0
            while time.monotonic() - start < 3.0:
                next_snapshot(fast, timeout=1.0)
                count += 1
            assert count / (time.monotonic() - start) >= 25
    finally:
        raw.close()


def test_browsers_join_and_leave_during_broadcast(live) -> None:
    app = live()
    with app.browser() as steady:
        next_snapshot(steady)
        start = time.monotonic()
        received = 0
        for _ in range(20):
            with app.browser() as short:
                next_snapshot(short)
            received += 1
        while time.monotonic() - start < 2.0:
            next_snapshot(steady)
        deadline = time.monotonic() + TIMEOUT_S
        while app.hub.clients != 1 and time.monotonic() < deadline:
            time.sleep(0.02)
        assert app.hub.clients == 1 and received == 20
    assert not app.failures


def _big_scene() -> Any:
    """Beispielszene plus 400 winzige Hindernisse (Snapshot ≈ 40 kB, wie im M9-Test)."""
    from dataclasses import replace

    from robiemu.model.environment import Obstacle
    from robiemu.model.geometry import Circle, Vec2

    scene = example_scene()
    extra = tuple(Obstacle(f"p{i}", Circle(Vec2(0.05 + (i % 40) * 0.048, 1.45 - (i // 40) * 0.01), 0.002))
                  for i in range(400))
    return replace(scene, obstacles=scene.obstacles + extra)


def _raw_websocket(port: int) -> socket.socket:
    raw = socket.socket()
    raw.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
    raw.settimeout(TIMEOUT_S)
    raw.connect(("127.0.0.1", port))
    raw.sendall(b"GET /ws HTTP/1.1\r\nHost: 127.0.0.1\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                b"Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n\r\n")
    assert raw.recv(64).startswith(b"HTTP/1.1 101")
    return raw


def _masked_text_frame(text: str) -> bytes:
    """WebSocket-Textframe vom Client (maskiert, Maske 0 → Nutzdaten unverändert)."""
    payload = text.encode()
    assert len(payload) < 126
    return bytes([0x81, 0x80 | len(payload)]) + b"\0\0\0\0" + payload


def test_f36_dropped_browser_cannot_change_state(live) -> None:
    """Regression F-36: Nach dem Entfernen (Sende-Timeout) löst der Browser keine Aktion mehr aus.

    Grosse Snapshots (viele kleine Hindernisse) füllen die Socket-Puffer schnell.
    """
    app = live(simulation=Simulation(_big_scene()))
    app.hub.send_timeout = 0.3
    raw = _raw_websocket(app.http_port)
    try:
        deadline = time.monotonic() + 10
        while app.hub.dropped == 0:                    # Snapshots stauen sich, bis der Sende-Timeout greift
            assert time.monotonic() < deadline, "langsamer Browser wurde nicht entfernt"
            time.sleep(0.05)
        try:
            raw.sendall(_masked_text_frame('{"type": "set_paused", "paused": true}'))
        except OSError:
            pass                                       # Verbindung bereits geschlossen: ebenso gut
        time.sleep(0.3)
        with app.browser() as ws:
            assert next_snapshot(ws)["paused"] is False
    finally:
        raw.close()


# --------------------------------------------------------------------------- Herunterfahren


def test_controlled_shutdown_with_active_tcp_and_websocket_connections(live, robi_api) -> None:
    app = live()
    with app.browser() as ws:
        api = robi_api(app.tcp_port)
        api.drive(50)
        next_snapshot(ws)
        started = time.monotonic()
        app.stop(timeout=10)
        assert time.monotonic() - started < 5
        assert app.simulation.state.left_command == 0                     # Motorstopp beim Schliessen
        assert app.hub.clients == 0 and app.app.state.runtime._tasks == []
        with pytest.raises(Exception):
            while True:                                                    # WebSocket ist geschlossen
                ws.recv(timeout=2)
        sock = api.verbindung.gibSocket()
        sock.settimeout(2)
        assert sock.recv(1) == b""                                         # TCP vom Server geschlossen
