"""Unit- und Eigenschaftstests für controller.tcp.protocol (M7b), ohne Netzwerk."""

from __future__ import annotations

import random

import pytest

from robiemu.controller.commands import (
    Drive,
    GetSensorValues,
    SetLeftDriveSpeed,
    SetPatternLED,
    SetRightDriveSpeed,
    Stop,
    Turn,
    execute,
)
from robiemu.controller.tcp.protocol import (
    MAX_LINE_BYTES,
    LineTooLongError,
    ProtocolError,
    format_response,
    parse_request,
    split_lines,
)
from robiemu.model.environment import example_scene
from robiemu.model.simulation import Simulation

# --------------------------------------------------------------------------- Requests (robi_api.md §3.3)


@pytest.mark.parametrize(("line", "command"), [
    ("drive 10", Drive(10.0)),
    ("drive -100", Drive(-100.0)),
    ("turn 20", Turn(20.0)),
    ("setLeftDriveSpeed -5", SetLeftDriveSpeed(-5.0)),
    ("setRightDriveSpeed 100", SetRightDriveSpeed(100.0)),
    ("stop", Stop()),
    ("getDistSensorValues", GetSensorValues()),
    ("setPatternLED 0 0 True", SetPatternLED(0, 0, True)),       # RobiAPI.setPatternLED (Python-bool)
    ("setPatternLED 2 1 true", SetPatternLED(2, 1, True)),       # DOC4 Anhang A
    ("setPatternLED 3 2 False", SetPatternLED(3, 2, False)),
    ("setPatternLED 1 1 5", SetPatternLED(1, 1, True)),          # setPatternLEDColor: Ganzzahl ≠ 0 = an
    ("setPatternLED 1 1 0", SetPatternLED(1, 1, False)),
])
def test_all_api_requests(line: str, command) -> None:
    assert parse_request(line) == command


@pytest.mark.parametrize("line", ["DRIVE 10", "Drive 10", "dRiVe 10", "SETLEFTDRIVESPEED 10", "GETDISTSENSORVALUES",
                                  "setpatternled 1 1 TRUE", "Stop"])
def test_command_names_are_case_insensitive(line: str) -> None:
    parse_request(line)


@pytest.mark.parametrize(("text", "speed"), [("-10", -10.0), ("50.0", 50.0), ("49.6", 49.6), ("-0.5", -0.5),
                                              ("+7", 7.0), ("1e2", 100.0), ("250", 250.0), (".5", 0.5)])
def test_negative_and_decimal_speeds_are_passed_unchanged(text: str, speed: float) -> None:
    """Keine zweite Begrenzung/Rundung im Parser; das macht nur das Model."""
    assert parse_request(f"drive {text}") == Drive(speed)


def test_decimal_speeds_are_rounded_by_the_model_only() -> None:
    sim = Simulation(example_scene())
    for text, expected in [("49.6", 50), ("50.0", 50), ("250", 100), ("-0.4", 0), ("-0.6", -1)]:
        execute(parse_request(f"drive {text}"), sim)
        assert sim.state.left_command == expected, text


def test_extra_whitespace_is_tolerated() -> None:
    assert parse_request("  setPatternLED\t 1   2 \t true  ") == SetPatternLED(1, 2, True)


@pytest.mark.parametrize("line", [
    "drive abc", "drive nan", "drive NaN", "drive inf", "drive -Infinity", "drive 1e400", "drive " + "9" * 400,
    "drive 1_0", "drive 0x10", "drive 5,0", "drive 1.2.3", "turn --5", "turn ++5",
])
def test_invalid_numbers_are_rejected(line: str) -> None:
    with pytest.raises(ProtocolError):
        parse_request(line)


@pytest.mark.parametrize("line", ["drive", "turn", "setLeftDriveSpeed", "drive 1 2", "stop 0", "getDistSensorValues x",
                                  "setPatternLED 1 1", "setPatternLED 1 1 true extra", "setPatternLED"])
def test_missing_or_extra_parameters_are_rejected(line: str) -> None:
    with pytest.raises(ProtocolError, match="Parameter"):
        parse_request(line)


@pytest.mark.parametrize("line", [
    "setPatternLED 4 0 true", "setPatternLED -1 0 true", "setPatternLED 0 3 true", "setPatternLED 0 -1 true",
    "setPatternLED 1.0 0 true", "setPatternLED True 0 true", "setPatternLED 0 0 yes", "setPatternLED 0 0 1.0",
    "setPatternLED 0 0 truee", "setPatternLED 99999999999999999999 0 true",
])
def test_led_edge_cases_are_rejected(line: str) -> None:
    with pytest.raises(ProtocolError):
        parse_request(line)


@pytest.mark.parametrize(("line", "command"), [("setPatternLED 0 0 TRUE", SetPatternLED(0, 0, True)),
                                               ("setPatternLED 3 2 fAlSe", SetPatternLED(3, 2, False)),
                                               ("setPatternLED +1 +2 -3", SetPatternLED(1, 2, True))])
def test_led_valid_edge_cases(line: str, command) -> None:
    assert parse_request(line) == command


@pytest.mark.parametrize("line", ["fly 10", "setPatternLEDColor 0 0 1", "getDistSensorValue", "trennen", "x", "�"])
def test_unknown_commands_are_rejected(line: str) -> None:
    with pytest.raises(ProtocolError, match="unbekannter Befehl"):
        parse_request(line)


# --------------------------------------------------------------------------- Antworten


def test_format_response() -> None:
    assert format_response(None) == "\r\n"
    assert format_response([1, 22, 333]) == "1 22 333\r\n"
    with pytest.raises(TypeError):
        format_response([True])


# --------------------------------------------------------------------------- Zeilentrennung (test_strategy §4.1)


@pytest.mark.parametrize(("data", "lines", "rest"), [
    (b"stop\rstop\nstop\r\n", ["stop"] * 3, b""),                       # 1 CR, LF, CRLF
    (b"drive 10\r\ngetDistSensorValues\r\n", ["drive 10", "getDistSensorValues"], b""),   # 3 mehrere Requests
    (b"\r\n\n  \t \r\n\r", [], b""),                                    # 5 leere Zeilen / Leerraum
    (b"drive 1", [], b"drive 1"),                                       # 6 unvollständig
    (b"\xff\xfe\n", ["��"], b""),                             # 8 ungültiges UTF-8
])
def test_split_lines_cases(data: bytes, lines: list[str], rest: bytes) -> None:
    assert split_lines(b"", data) == (lines, rest)


def test_crlf_split_across_packets_gives_one_line() -> None:
    lines, rest = split_lines(b"", b"drive 10\r")
    assert lines == ["drive 10"]
    assert split_lines(rest, b"\n") == ([], b"")


def test_request_split_across_packets() -> None:
    lines, rest = split_lines(b"", b"setPattern")
    lines2, rest = split_lines(rest, b"LED 1 2 ")
    assert (lines, lines2) == ([], [])
    assert split_lines(rest, b"true\r\n") == (["setPatternLED 1 2 true"], b"")


def test_utf8_multibyte_across_packets() -> None:
    encoded = "xä€\n".encode()
    lines, rest = [], b""
    for i in range(len(encoded)):
        new, rest = split_lines(rest, encoded[i:i + 1])
        lines += new
    assert lines == ["xä€"] and rest == b""


@pytest.mark.parametrize(("length", "ok"), [(1023, True), (1024, True), (1025, False)])
def test_line_length_limits_complete_and_incomplete(length: int, ok: bool) -> None:
    assert MAX_LINE_BYTES == 1024
    line = b"x" * length
    for data in (line + b"\r\n", line):                                  # vollständig / unvollständiger Rest
        if ok:
            lines, rest = split_lines(b"", data)
            assert lines == (["x" * length] if data.endswith(b"\n") else []) and len(rest) == (0 if lines else length)
        else:
            with pytest.raises(LineTooLongError):
                split_lines(b"", data)


def test_limit_counts_accumulated_rest() -> None:
    rest = b""
    for _ in range(4):
        _, rest = split_lines(rest, b"x" * 256)                          # 1024 im Rest: noch erlaubt
    with pytest.raises(LineTooLongError):
        split_lines(rest, b"x")


def test_limit_counts_bytes_not_characters() -> None:
    ok = ("ä" * 512).encode()                                            # 1024 Bytes, 512 Zeichen
    assert split_lines(b"", ok + b"\n")[0] == ["ä" * 512]
    with pytest.raises(LineTooLongError):
        split_lines(b"", ok + b"x\n")


def test_overlong_line_keeps_preceding_valid_lines() -> None:
    """Gültige Requests vor der überlangen Zeile bleiben erhalten; danach wird verworfen."""
    data = b"drive 10\r\ngetDistSensorValues\r\n" + b"x" * 2000 + b"\r\nstop\r\n"
    with pytest.raises(LineTooLongError) as info:
        split_lines(b"", data)
    assert info.value.complete_lines == ["drive 10", "getDistSensorValues"]
    with pytest.raises(LineTooLongError) as info:
        split_lines(b"", b"stop\r\n" + b"x" * 1025)                      # überlanger unvollständiger Rest
    assert info.value.complete_lines == ["stop"]


# --------------------------------------------------------------------------- Eigenschaften


VALID = ["drive 10", "DRIVE -50.5", "turn 20", "setLeftDriveSpeed -5", "setRightDriveSpeed 100", "stop",
         "getDistSensorValues", "setPatternLED 0 0 True", "setPatternLED 3 2 false", "setpatternled 1 1 7"]
ENDINGS = [b"\r\n", b"\n", b"\r"]


def _stream(rng: random.Random) -> tuple[bytes, list[str]]:
    requests = [rng.choice(VALID) for _ in range(rng.randint(1, 25))]
    parts = []
    for request in requests:
        parts.append(b" " * rng.randint(0, 2) + request.encode() + rng.choice(ENDINGS))
        if rng.random() < 0.2:
            parts.append(rng.choice(ENDINGS + [b"  \r\n"]))
    return b"".join(parts), requests


def _feed(stream: bytes, cuts: list[int]) -> list[str]:
    lines, rest, start = [], b"", 0
    for cut in [*cuts, len(stream)]:
        new, rest = split_lines(rest, stream[start:cut])
        lines += new
        start = cut
    assert rest == b""
    return lines


def test_random_packet_splits_give_same_requests_in_order() -> None:
    rng = random.Random(2512)
    for _ in range(1000):
        stream, requests = _stream(rng)
        cuts = sorted(rng.sample(range(1, len(stream)), k=min(len(stream) - 1, rng.randint(0, 40))))
        assert _feed(stream, cuts) == requests
        assert [parse_request(line) for line in _feed(stream, cuts)] == [parse_request(r) for r in requests]


def test_bytewise_fragmentation() -> None:
    rng = random.Random(7)
    for _ in range(200):
        stream, requests = _stream(rng)
        assert _feed(stream, list(range(1, len(stream)))) == requests


def _feed_until_overlong(stream: bytes, cuts: list[int]) -> list[str]:
    """Liefert alle Zeilen bis zum ``LineTooLongError`` (inkl. ``complete_lines``); danach wird nicht weitergelesen."""
    lines, rest, start = [], b"", 0
    for cut in [*cuts, len(stream)]:
        try:
            new, rest = split_lines(rest, stream[start:cut])
        except LineTooLongError as exc:
            return lines + exc.complete_lines
        lines += new
        start = cut
    raise AssertionError("LineTooLongError erwartet")


def test_valid_requests_before_overlong_line_independent_of_packet_split() -> None:
    """Prompt 027: Gültige Requests vor einer überlangen Zeile werden bei jeder Paketaufteilung
    vollständig und in Reihenfolge geliefert, Requests danach nie."""
    rng = random.Random(2701)
    for _ in range(500):
        before, requests = _stream(rng)
        after, _ = _stream(rng)
        overlong = b"x" * rng.randint(MAX_LINE_BYTES + 1, 3 * MAX_LINE_BYTES)
        stream = before + overlong + rng.choice([*ENDINGS, b""]) + after
        cuts = sorted(rng.sample(range(1, len(stream)), k=rng.randint(0, 40)))
        assert _feed_until_overlong(stream, cuts) == requests
    stream = b"stop\r\ndrive 10\r\n" + b"x" * (MAX_LINE_BYTES + 1) + b"\r\nturn 5\r\n"
    assert _feed_until_overlong(stream, list(range(1, len(stream)))) == ["stop", "drive 10"]  # byteweise


# --------------------------------------------------------------------------- Vollständiger logischer Ablauf


def _process(sim: Simulation, chunks: list[bytes]) -> list[str]:
    """split_lines → parse_request → execute → format_response, wie später der Server (ohne Netzwerk)."""
    responses, rest = [], b""
    for chunk in chunks:
        lines, rest = split_lines(rest, chunk)
        for line in lines:
            try:
                result = execute(parse_request(line), sim)
            except (ProtocolError, ValueError):
                result = None                                            # W-04: genau eine leere Zeile
            responses.append(format_response(result))
    return responses


def test_full_flow_with_real_simulation() -> None:
    sim = Simulation(example_scene())
    stream = (b"drive 100\r\ngetDistSensorValues\r\nsetPatternLED 0 1 True\r\nfly 3\r\n"
              b"setPatternLED 9 9 true\r\nTURN -30\r\nstop\r\n\r\ngetDistSensorValues\r")
    responses = _process(sim, [stream[:7], stream[7:31], stream[31:]] + [b"\n"])
    expected_sensors = "100 100 1000 1000 983 983 690 690 260 260\r\n"
    assert responses == ["\r\n", expected_sensors, "\r\n", "\r\n", "\r\n", "\r\n", "\r\n", expected_sensors]
    assert len(responses) == 8                                            # 9 Zeilen, eine leer → 8 Antworten
    assert sim.state.pattern_leds[0][1] is True and sim.state.left_command == 0


def test_full_flow_answers_in_request_order_and_follows_motion() -> None:
    sim = Simulation(example_scene())
    first = _process(sim, [b"getDistSensorValues\r\ndrive 100\r\n"])
    for _ in range(300):
        sim.step(0.01)
    second = _process(sim, [b"getDistSensorValues\r\n"])
    assert first[1] == "\r\n" and first[0] != second[0]
    assert all(r.endswith("\r\n") and r.count("\n") == 1 for r in first + second)


def test_invalid_requests_do_not_change_state() -> None:
    sim = Simulation(example_scene())
    _process(sim, [b"drive 40\r\n"])
    before = (sim.snapshot(), sim.state)
    responses = _process(sim, [b"drive nan\r\nsetPatternLED 0 0 maybe\r\nsetPatternLED 5 0 1\r\nturn\r\nunknown 1\r\n"])
    assert responses == ["\r\n"] * 5
    assert (sim.snapshot(), sim.state) == before
