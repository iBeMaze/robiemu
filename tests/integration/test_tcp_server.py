"""Integrationstests M8: TCP-Server mit echter Runtime (Sim-Loop 100 Hz) und Original-RobiAPI.

Fallliste test_strategy.md §4.2 plus die Fälle aus Prompt 028. Der Server
läuft in einer eigenen Event-Loop (Hilfs-Thread); die synchronen Clients laufen
im Test-Thread, also ausserhalb der Server-Loop.
"""

from __future__ import annotations

import asyncio
import gc
import socket
import struct
import threading
import time
import warnings

import pytest

from robiemu.model.environment import example_scene

# --------------------------------------------------------------------------- Original-RobiAPI


def test_all_api_methods_with_original_robiapi(runtime_factory, robi_api, capsys) -> None:
    rt = runtime_factory()
    api = robi_api(rt.port, protokollierung=True)
    rt.wait_until(lambda sim: sim.client_connected)                     # Status "in use"

    api.setLeftDriveSpeed(30)
    api.setRightDriveSpeed(-20)
    assert rt.call(lambda: (rt.sim.state.left_command, rt.sim.state.right_command)) == (30, -20)
    api.drive(50)
    assert rt.call(lambda: (rt.sim.state.left_command, rt.sim.state.right_command)) == (50, 50)
    api.turn(20)
    assert rt.call(lambda: (rt.sim.state.left_command, rt.sim.state.right_command)) == (20, -20)
    api.stop()
    assert rt.call(lambda: (rt.sim.state.left_command, rt.sim.state.right_command)) == (0, 0)

    api.getDistSensorValues()                                           # W-01: kein IndexError
    expected = rt.call(rt.sim.sensor_values)                            # Motoren stehen: Pose konstant
    assert api.sensorwerte == expected and len(expected) == 10
    assert all(type(v) is int for v in api.sensorwerte)
    assert [api.readSensor(i) for i in range(10)] == expected

    api.setPatternLED(0, 0, True)
    api.setPatternLEDColor(1, 2, 5)                                     # Ganzzahl ≠ 0 = an (LED-02)
    assert rt.call(lambda: (rt.sim.state.pattern_leds[0][0], rt.sim.state.pattern_leds[1][2])) == (True, True)
    api.setPatternLED(0, 0, False)
    api.setPatternLEDColor(1, 2, 0)
    assert rt.call(lambda: (rt.sim.state.pattern_leds[0][0], rt.sim.state.pattern_leds[1][2])) == (False, False)

    api.drive(40)
    api.disconnect()
    rt.wait_until(lambda sim: not sim.client_connected)                 # Status "idle"
    assert rt.call(lambda: rt.sim.state.left_command) == 0              # Motoren stehen (OQ-15)
    out = capsys.readouterr().out
    assert "drive 50 \r\n" in out and "getDistSensorValues " + " ".join(map(str, expected)) in out


def test_german_aliases_verbinden_trennen(runtime_factory, robi_api_class) -> None:
    rt = runtime_factory()
    api = robi_api_class("127.0.0.1", rt.port)
    api.verbinden()
    api.drive(25)
    assert rt.call(lambda: rt.sim.state.left_command) == 25
    api.trennen()
    rt.wait_until(lambda sim: not sim.client_connected and sim.state.left_command == 0)


def test_unknown_request_does_not_block_original_client(runtime_factory, robi_api) -> None:
    """W-04: leere Antwortzeile, der Client hängt nicht (receive wartet sonst 1 s)."""
    rt = runtime_factory()
    api = robi_api(rt.port)
    before = rt.call(lambda: rt.sim.state)
    start = time.monotonic()
    api.verbindung.send("fly 3\r\n")
    assert api.verbindung.receive() == "\r"                          # receive liest bis LF: CRLF → "\r"
    assert time.monotonic() - start < 0.5
    assert rt.call(lambda: rt.sim.state) == before
    api.getDistSensorValues()
    assert api.sensorwerte == rt.call(rt.sim.sensor_values)


def test_fragmented_crlf_does_not_shift_responses(runtime_factory, robi_api) -> None:
    """Regression „Antwortverschiebung“ (F-05) mit der Original-RobiAPI."""
    rt = runtime_factory()
    api = robi_api(rt.port)
    api.verbindung.gibSocket().setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    api.verbindung.send("stop\r")
    time.sleep(0.05)
    api.verbindung.send("\n")                                         # eigenes Paket
    assert api.verbindung.receive() == "\r"
    api.getDistSensorValues()
    assert api.sensorwerte == rt.call(rt.sim.sensor_values) != [0] * 10


# --------------------------------------------------------------------------- Raw-Socket: Zeilen


def test_fragmented_crlf_and_bytewise_request_give_exactly_two_lines(runtime_factory, net) -> None:
    rt = runtime_factory()
    with net.raw_client(rt.port) as sock:
        sock.sendall(b"drive 10\r")
        time.sleep(0.05)
        sock.sendall(b"\n")
        for byte in b"getDistSensorValues\r\n":
            sock.sendall(bytes([byte]))
            time.sleep(0.002)
        lines = net.read_lines(sock, 2)
        net.assert_no_more_data(sock)
    assert lines[0] == b"\r\n"
    assert [int(v) for v in lines[1].split()] and len(lines[1].split()) == 10


def test_bytewise_fragmentation_of_several_requests(runtime_factory, net) -> None:
    rt = runtime_factory()
    stream = b"setPatternLED 0 0 True\r\nDRIVE 20\nturn -5\rgetDistSensorValues\r\n"
    with net.raw_client(rt.port) as sock:
        for byte in stream:
            sock.sendall(bytes([byte]))
        lines = net.read_lines(sock, 4)
        net.assert_no_more_data(sock)
        assert rt.call(lambda: (rt.sim.state.left_command, rt.sim.state.pattern_leds[0][0])) == (-5, True)
    assert lines[:3] == [b"\r\n"] * 3 and len(lines[3].split()) == 10


def test_multiple_requests_in_one_block_answered_in_order(runtime_factory, net) -> None:
    rt = runtime_factory()
    with net.raw_client(rt.port) as sock:
        sock.sendall(b"drive 10\r\nturn 5\nstop\rgetDistSensorValues\r\nsetPatternLED 0 0 True\r\n"
                     b"setPatternLED 0 0 False\r\n")
        sock.sendall(b"drive 33\r\n")
        lines = net.read_lines(sock, 7)
        net.assert_no_more_data(sock)
        assert rt.call(lambda: (rt.sim.state.left_command, rt.sim.state.pattern_leds[0][0])) == (33, False)
    assert lines[:3] == [b"\r\n"] * 3 and len(lines[3].split()) == 10 and lines[4:] == [b"\r\n"] * 3


def test_empty_lines_are_not_answered(runtime_factory, net) -> None:
    rt = runtime_factory()
    with net.raw_client(rt.port) as sock:
        sock.sendall(b"\r\n\n   \r\n\t\r")
        net.assert_no_more_data(sock)
        sock.sendall(b"stop\r\n")
        assert net.read_lines(sock, 1) == [b"\r\n"]


@pytest.mark.parametrize("request_line", [
    b"fly 3", b"drive", b"drive 1 2", b"drive abc", b"drive nan", b"drive 1e400",
    b"setPatternLED 9 0 True", b"setPatternLED 0 0 maybe", b"setPatternLED 1.0 0 True",
])
def test_invalid_requests_get_one_empty_line_and_keep_state(runtime_factory, net, request_line) -> None:
    rt = runtime_factory()
    before = rt.call(lambda: rt.sim.state)                              # Motoren 0: Pose konstant
    with net.raw_client(rt.port) as sock:
        sock.sendall(request_line + b"\r\n")
        assert net.read_lines(sock, 1) == [b"\r\n"]
        net.assert_no_more_data(sock)
        assert rt.call(lambda: rt.sim.state) == before
        sock.sendall(b"getDistSensorValues\r\n")                         # Verbindung bleibt nutzbar
        assert len(net.read_lines(sock, 1)[0].split()) == 10


# --------------------------------------------------------------------------- Überlänge (COM-14)


def test_overlong_line_answers_preceding_requests_then_closes(runtime_factory, net) -> None:
    rt = runtime_factory()
    with net.raw_client(rt.port) as sock:
        sock.sendall(b"drive 40\r\nsetPatternLED 0 0 True\r\n" + b"x" * 2000 + b"\r\nsetPatternLED 1 1 True\r\n")
        assert net.assert_closed_by_server(sock) == b"\r\n\r\n"          # 2 Antworten, dann EOF
    rt.wait_until(lambda sim: not sim.client_connected)
    leds, left = rt.call(lambda: (rt.sim.state.pattern_leds, rt.sim.state.left_command))
    assert leds[0][0] is True and leds[1][1] is False and left == 0     # danach verworfen, Motorstopp
    with net.raw_client(rt.port) as sock:                               # neue Verbindung möglich
        sock.sendall(b"stop\r\n")
        assert net.read_lines(sock, 1) == [b"\r\n"]


@pytest.mark.parametrize("count", [1, 1000, 20_000])
def test_all_answers_before_overlong_line_are_delivered(runtime_factory, net, count) -> None:
    """COM-14 (S9, Prompt 029): Jede Antwort auf die gültigen Requests vor der überlangen Zeile
    kommt vollständig an, danach EOF. Ob der Server geordnet schliesst oder abbricht, ist auf
    Linux-Loopback nicht beobachtbar (Kernel-Puffer); geprüft wird die fachliche Anforderung."""
    rt = runtime_factory()
    with net.raw_client(rt.port) as sock:
        sock.sendall(b"stop\r\n" * count + b"x" * 2000 + b"\r\nsetPatternLED 0 0 True\r\n")
        time.sleep(0.3)                                                 # erst verzögert lesen
        assert net.assert_closed_by_server(sock) == b"\r\n" * count
    rt.wait_until(lambda sim: not sim.client_connected)
    assert rt.call(lambda: rt.sim.state.pattern_leds[0][0]) is False   # nach der Überlänge verworfen


def test_overlong_incomplete_line_closes_without_answer(runtime_factory, net) -> None:
    rt = runtime_factory()
    with net.raw_client(rt.port) as sock:
        sock.sendall(b"drive 30\r\n")
        assert net.read_lines(sock, 1) == [b"\r\n"]
        sock.sendall(b"x" * 1024)                                       # 1024 Bytes Rest: noch erlaubt
        net.assert_no_more_data(sock)
        assert rt.call(lambda: rt.sim.client_connected)
        sock.sendall(b"x")                                              # 1025 Bytes
        assert net.assert_closed_by_server(sock) == b""
    rt.wait_until(lambda sim: not sim.client_connected and sim.state.left_command == 0)


# --------------------------------------------------------------------------- Sitzung (OQ-14, OQ-15)


def test_regular_disconnect_stops_motors_and_immediate_reconnect(runtime_factory, net) -> None:
    """COM-11: 50 Verbindungen direkt nacheinander, jede wird angenommen."""
    rt = runtime_factory()
    for i in range(50):
        with net.raw_client(rt.port) as sock:
            sock.sendall(f"drive {i + 1}\r\n".encode())
            assert net.read_lines(sock, 1) == [b"\r\n"], f"Verbindung {i} abgewiesen"
    rt.wait_until(lambda sim: not sim.client_connected and sim.state.left_command == 0)


def test_abrupt_abort_stops_motors(runtime_factory, net) -> None:
    rt = runtime_factory()
    sock = net.raw_client(rt.port)
    sock.sendall(b"drive 60\r\n")
    assert net.read_lines(sock, 1) == [b"\r\n"]
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
    sock.close()                                                        # RST statt FIN
    rt.wait_until(lambda sim: not sim.client_connected and sim.state.left_command == 0)
    with net.raw_client(rt.port) as again:
        again.sendall(b"stop\r\n")
        assert net.read_lines(again, 1) == [b"\r\n"]


def test_abort_with_unread_request_in_flight(runtime_factory, net) -> None:
    """Abbruch mitten im Request: der unvollständige Request wird nicht ausgeführt."""
    rt = runtime_factory()
    sock = net.raw_client(rt.port)
    sock.sendall(b"drive 60\r\nsetPatternLED 0 0 Tr")
    assert net.read_lines(sock, 1) == [b"\r\n"]
    sock.close()
    rt.wait_until(lambda sim: not sim.client_connected)
    assert rt.call(lambda: (rt.sim.state.left_command, rt.sim.state.pattern_leds[0][0])) == (0, False)


def test_second_connection_is_rejected_without_side_effects(runtime_factory, net) -> None:
    rt = runtime_factory()
    with net.raw_client(rt.port) as first:
        first.sendall(b"drive 70\r\n")
        assert net.read_lines(first, 1) == [b"\r\n"]
        with net.raw_client(rt.port) as second:
            try:
                second.sendall(b"stop\r\n")
            except OSError:
                pass
            assert net.assert_closed_by_server(second) == b""           # abgewiesen, keine Antwort
        assert rt.call(lambda: (rt.sim.client_connected, rt.sim.state.left_command)) == (True, 70)
        first.sendall(b"getDistSensorValues\r\n")                       # erste funktioniert weiter
        assert len(net.read_lines(first, 1)[0].split()) == 10
    rt.wait_until(lambda sim: not sim.client_connected)


def test_two_simultaneous_connection_attempts_exactly_one_wins(runtime_factory, net) -> None:
    rt = runtime_factory()
    barrier = threading.Barrier(2)
    results: dict[int, bytes] = {}

    def attempt(index: int) -> None:
        barrier.wait()
        with net.raw_client(rt.port) as sock:
            try:
                sock.sendall(b"stop\r\n")
            except OSError:
                pass
            sock.settimeout(1.0)
            try:
                results[index] = sock.recv(100)
            except ConnectionResetError:
                results[index] = b""                                    # abgewiesen (RST statt FIN)
            except TimeoutError:
                results[index] = b"<keine Reaktion>"
            time.sleep(0.3)                                             # Sitzung offen halten

    threads = [threading.Thread(target=attempt, args=(i,)) for i in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(5)
    assert sorted(results.values()) == [b"", b"\r\n"]                   # genau einer bedient
    rt.wait_until(lambda sim: not sim.client_connected)


def test_inactivity_timeout_stops_motors(runtime_factory, net) -> None:
    rt = runtime_factory(tcp_idle_timeout=0.5)
    with net.raw_client(rt.port) as sock:
        sock.sendall(b"drive 50\r\n")
        assert net.read_lines(sock, 1) == [b"\r\n"]
        start = time.monotonic()
        assert net.assert_closed_by_server(sock) == b""
        elapsed = time.monotonic() - start
    assert 0.4 <= elapsed < 1.5, elapsed
    rt.wait_until(lambda sim: not sim.client_connected and sim.state.left_command == 0)
    with net.raw_client(rt.port) as again:                              # erneut verbindbar
        again.sendall(b"stop\r\n")
        assert net.read_lines(again, 1) == [b"\r\n"]


def test_inactivity_timer_reset_only_by_complete_requests(runtime_factory, net) -> None:
    rt = runtime_factory(tcp_idle_timeout=0.5)
    with net.raw_client(rt.port) as sock:
        for _ in range(6):                                              # 1.2 s mit Requests: bleibt offen
            sock.sendall(b"stop\r\n")
            assert net.read_lines(sock, 1) == [b"\r\n"]
            time.sleep(0.2)
        assert rt.call(lambda: rt.sim.client_connected)
        start = time.monotonic()
        with pytest.raises(OSError):                                    # leere Zeilen, dann Fragmente: kein Reset
            for chunk in [b"\r\n", b"\n", b"  \r\n"] + [b"s", b"t", b"o", b"p"] * 10:
                sock.sendall(chunk)
                time.sleep(0.1)
        assert net.assert_closed_by_server(sock) == b""
        assert 0.4 <= time.monotonic() - start < 1.5


def test_non_reading_client_does_not_block_server(runtime_factory, net) -> None:
    """Sende-Timeout: Ein Client, der nicht liest, wird getrennt; Sim-Loop läuft weiter."""
    rt = runtime_factory(tcp_send_timeout=0.3)
    sock = socket.socket()
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
    sock.connect(("127.0.0.1", rt.port))
    sock.setblocking(False)
    sim_start, wall_start = rt.call(lambda: rt.sim.time), time.monotonic()
    request = b"getDistSensorValues\r\n" * 1024                        # ~40 Byte Antwort je Request (Cache-Treffer)
    closed = False
    while time.monotonic() - wall_start < 10 and not closed:
        try:
            sock.send(request)
        except BlockingIOError:
            time.sleep(0.01)                                            # Server liest nicht mehr
        except OSError:
            closed = True                                               # Server hat abgebrochen (RST)
        if not rt.call(lambda: rt.sim.client_connected):
            closed = True
    sock.close()
    sim_elapsed, wall_elapsed = rt.call(lambda: rt.sim.time) - sim_start, time.monotonic() - wall_start
    assert closed, "Server hat den nicht lesenden Client nicht getrennt"
    rt.wait_until(lambda sim: not sim.client_connected)
    assert sim_elapsed > 0.5 * wall_elapsed, (sim_elapsed, wall_elapsed)  # Sim-Loop nicht blockiert
    with net.raw_client(rt.port) as again:
        again.sendall(b"stop\r\n")
        assert net.read_lines(again, 1) == [b"\r\n"]


# --------------------------------------------------------------------------- Herunterfahren


def test_controlled_shutdown_without_leftover_tasks_or_sockets(runtime_factory, robi_api, net) -> None:
    baseline = net.open_socket_count()
    rt = runtime_factory()
    api = robi_api(rt.port)
    api.drive(50)
    idle = net.raw_client(rt.port)                                      # Zweitclient
    assert net.assert_closed_by_server(idle) == b""                     # abgewiesen, bevor gestoppt wird
    assert rt.stop() == []                                              # keine übrigen Tasks
    assert net.assert_closed_by_server(api.verbindung.gibSocket()) == b""
    assert rt.runtime.simulation.client_connected is False
    assert rt.runtime.simulation.state.left_command == 0
    with pytest.raises(ConnectionRefusedError):
        socket.create_connection(("127.0.0.1", rt.port), timeout=1).close()
    idle.close()
    api.disconnect()
    if baseline is not None:
        assert net.open_socket_count() == baseline


def test_example_scene_used_by_default(runtime_factory) -> None:
    rt = runtime_factory()
    assert rt.call(lambda: rt.sim.scene) == example_scene()


def test_connection_racing_with_shutdown_leaks_no_socket_permanently(runtime_factory, net) -> None:
    """Grenzfall asyncio 3.12: Eine im selben Moment wie ``Server.close()`` angenommene Verbindung
    wird nicht vom Server geschlossen, sondern erst von der Garbage Collection (dokumentiert in
    architecture.md §3.2.2). Es bleiben weder Tasks noch dauerhaft offene Sockets."""
    baseline = net.open_socket_count()
    if baseline is None:
        pytest.skip("/proc/self/fd nicht verfügbar (nur Linux)")
    rt = runtime_factory()
    late = net.raw_client(rt.port)
    assert rt.stop() == []
    late.close()
    _collect_leaked_sockets()
    assert net.open_socket_count() == baseline


def test_pipelined_flood_does_not_starve_simulation_loop(runtime_factory, net) -> None:
    """R4: Ein Client, der ununterbrochen gepipelinte Requests sendet, hungert die Sim-Loop nicht aus."""
    rt = runtime_factory()
    sock = net.raw_client(rt.port, timeout=0.1)                         # Reader prüft "stop" alle 0.1 s
    stop = threading.Event()
    received = [0]

    def reader() -> None:
        while not stop.is_set():
            try:
                chunk = sock.recv(1 << 16)
            except TimeoutError:
                continue
            if not chunk:
                return
            received[0] += chunk.count(b"\n")

    thread = threading.Thread(target=reader)
    thread.start()
    block = b"stop\r\n" * 2000
    rt.call(lambda: setattr(rt.runtime.stats, "max_gap", 0.0))
    sim_start, wall_start = rt.call(lambda: rt.sim.time), time.monotonic()
    sent = 0
    for _ in range(60):                                                 # 120'000 Requests am Stück
        sock.sendall(block)
        sent += 2000
    deadline = time.monotonic() + 20
    while received[0] < sent and time.monotonic() < deadline:
        time.sleep(0.01)
    sim_elapsed, wall_elapsed = rt.call(lambda: rt.sim.time) - sim_start, time.monotonic() - wall_start
    max_gap = rt.call(lambda: rt.runtime.stats.max_gap)
    stop.set()
    thread.join(5)
    assert not thread.is_alive()
    sock.close()
    assert received[0] == sent                                          # jede Zeile beantwortet
    assert sim_elapsed > 0.8 * wall_elapsed, (sim_elapsed, wall_elapsed)
    assert max_gap < 0.1, max_gap                                       # Loop läuft mindestens alle 100 ms


@pytest.mark.parametrize("iterations", range(16))
def test_close_while_connection_is_being_accepted(runtime_factory, iterations) -> None:
    """Schliessen in jeder Phase der Annahme (0–15 Loop-Iterationen nach dem Verbinden):
    ``close`` endet sofort, auch wenn der Handler erst nach dem Abbrechen startet (``_closing``)."""
    rt = runtime_factory()

    async def connect_then_close() -> list[str]:
        sock = socket.socket()                                          # Verbindung nur über den Kernel,
        sock.setblocking(False)                                         # ohne Beteiligung der Loop
        sock.connect_ex(("127.0.0.1", rt.port))
        for _ in range(iterations):
            await asyncio.sleep(0)
        await asyncio.wait_for(rt.runtime.stop(), 3.0)                # Inaktivitäts-Timeout wäre 60 s
        sock.close()
        current = asyncio.current_task()
        return [t.get_name() for t in asyncio.all_tasks() if t is not current and not t.done()]

    assert rt.run(connect_then_close()) == []
    assert rt.call(lambda: rt.sim.client_connected) is False
    _collect_leaked_sockets()


def _collect_leaked_sockets() -> None:
    """Gibt im asyncio-Grenzfall angenommene, nie übergebene Sockets sofort frei (statt später irgendwo)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ResourceWarning)
        gc.collect()
