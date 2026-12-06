"""TCP-Protokoll der Robi-API (M7b): reine Logik, ohne Socket und ohne ``asyncio``.

Zeilentrennung (ADR-16, COM-07, COM-08, COM-14):

* CR und LF beenden je eine Zeile; leere bzw. nur aus Leerraum bestehende
  Zeilen sind keine Requests. CRLF ergibt daher genau eine Zeile, auch über
  Paketgrenzen.
* Es wird auf Byte-Ebene getrennt und danach als UTF-8 dekodiert (ungültige
  Bytes → Ersatzzeichen).
* Jede Zeile und der unvollständige Rest sind höchstens ``MAX_LINE_BYTES``
  (1024) Bytes lang, ohne Zeilenende. Bei Überschreitung entsteht
  :class:`LineTooLongError`. Sie enthält die gültigen Zeilen **vor** der
  überlangen Zeile, damit der Server diese noch beantworten kann.

Requests (W-04, W-05, OQ-11, OQ-12, OQ-13):

* Befehlsnamen unabhängig von Gross- und Kleinschreibung, beliebiger Leerraum
  zwischen den Teilen, exakte Parameteranzahl.
* Geschwindigkeit: Dezimalzahl (``50``, ``-10``, ``50.0``, ``1e1``), endlich.
  Begrenzung und Rundung erfolgen **nur** im Model (``robot.clamp_speed``).
* LED: Zeile und Spalte als Ganzzahl (Bereich gemäss ``robot.check_led_position``).
  Zustand ``true``/``false`` (gross/klein egal) oder Ganzzahl: 0 = aus, sonst an.
* Alles andere ergibt :class:`ProtocolError`. Die Antwort darauf (eine leere
  Zeile) und das Schliessen bei :class:`LineTooLongError` setzt der Server in
  M8 um.
"""

from __future__ import annotations

import math
import re

from robiemu.controller.commands import (
    Command,
    Drive,
    GetSensorValues,
    SetLeftDriveSpeed,
    SetPatternLED,
    SetRightDriveSpeed,
    Stop,
    Turn,
)
from robiemu.model.robot import check_led_position

MAX_LINE_BYTES = 1024
"""Maximale Länge einer Request-Zeile in Bytes, ohne Zeilenende (OQ-28, ADR-16)."""
LINE_END = "\r\n"

_TERMINATOR = re.compile(rb"[\r\n]")
_DECIMAL = re.compile(r"[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?")
_INTEGER = re.compile(r"[+-]?\d+")


class ProtocolError(ValueError):
    """Unbekannter oder fehlerhafter Request (W-04).

    >>> isinstance(ProtocolError("x"), ValueError)
    True
    """


class LineTooLongError(ValueError):
    """Eine Zeile oder der unvollständige Rest überschreitet die Maximallänge.

    ``complete_lines`` enthält die gültigen, vollständigen Zeilen **vor** der
    überlangen Zeile, in Reihenfolge.

    >>> LineTooLongError("zu lang", ["stop"]).complete_lines
    ['stop']
    """

    def __init__(self, message: str, complete_lines: list[str]) -> None:
        """Speichert Meldung und die vorangehenden gültigen Zeilen.

        >>> str(LineTooLongError("Zeile länger als 4 Bytes", []))
        'Zeile länger als 4 Bytes'
        """
        super().__init__(message)
        self.complete_lines = complete_lines


def _decode(part: bytes) -> str:
    """Bytes → bereinigter Text (UTF-8, ungültige Bytes ersetzt, Leerraum gekürzt).

    >>> _decode(b"  drive 5 "), _decode(b"\\xff")
    ('drive 5', '\\ufffd')
    """
    return part.decode("utf-8", errors="replace").strip()


def split_lines(rest: bytes, data: bytes, max_line_bytes: int = MAX_LINE_BYTES) -> tuple[list[str], bytes]:
    """Zerlegt empfangene Bytes in vollständige, nicht-leere Request-Zeilen.

    ``rest`` ist der unvollständige Rest des vorherigen Aufrufs, ``data`` die
    neu empfangenen Bytes. Rückgabe: (Zeilen in Reihenfolge, neuer Rest).

    CR, LF, CRLF; CRLF über zwei Pakete; mehrere Requests in einem Paket:

    >>> split_lines(b"", b"stop\\rstop\\nstop\\r\\n")
    (['stop', 'stop', 'stop'], b'')
    >>> lines, rest = split_lines(b"", b"drive 10\\r")
    >>> lines, split_lines(rest, b"\\n")
    (['drive 10'], ([], b''))

    Fragmentierter Request, leere Zeilen, UTF-8 über Paketgrenzen:

    >>> lines, rest = split_lines(b"", b"getDist")
    >>> lines, rest, split_lines(rest, b"SensorValues\\r\\n")
    ([], b'getDist', (['getDistSensorValues'], b''))
    >>> split_lines(b"", b"\\r\\n\\n  \\t \\r\\n")
    ([], b'')
    >>> lines, rest = split_lines(b"", "x\\u00e4".encode()[:2])
    >>> split_lines(rest, "x\\u00e4\\n".encode()[2:])
    (['x\\xe4'], b'')

    Maximallänge (ohne Zeilenende) für vollständige Zeilen und den Rest:

    >>> split_lines(b"", b"x" * 4 + b"\\n", max_line_bytes=4)
    (['xxxx'], b'')
    >>> for data in (b"x" * 5, b"stop\\n" + b"x" * 5 + b"\\nstop\\n"):
    ...     try:
    ...         split_lines(b"", data, max_line_bytes=4)
    ...     except LineTooLongError as exc:
    ...         print(exc, exc.complete_lines)
    Zeile länger als 4 Bytes []
    Zeile länger als 4 Bytes ['stop']
    """
    *complete, new_rest = _TERMINATOR.split(rest + data)
    lines: list[str] = []
    for part in complete:
        if len(part) > max_line_bytes:
            raise LineTooLongError(f"Zeile länger als {max_line_bytes} Bytes", lines)
        if line := _decode(part):
            lines.append(line)
    if len(new_rest) > max_line_bytes:
        raise LineTooLongError(f"Zeile länger als {max_line_bytes} Bytes", lines)
    return lines, new_rest


def _parse_speed(text: str) -> float:
    """Dezimalzahl → endliche Geschwindigkeit; Begrenzung/Rundung macht das Model.

    >>> _parse_speed("50"), _parse_speed("-10"), _parse_speed("50.0"), _parse_speed("1e1"), _parse_speed("+.5")
    (50.0, -10.0, 50.0, 10.0, 0.5)
    >>> for bad in ("abc", "nan", "inf", "1e400", "1_0", "0x10", ""):
    ...     try:
    ...         _parse_speed(bad)
    ...     except ProtocolError as exc:
    ...         print(exc)
    ungültige Geschwindigkeit: 'abc'
    ungültige Geschwindigkeit: 'nan'
    ungültige Geschwindigkeit: 'inf'
    ungültige Geschwindigkeit: '1e400'
    ungültige Geschwindigkeit: '1_0'
    ungültige Geschwindigkeit: '0x10'
    ungültige Geschwindigkeit: ''
    """
    if not _DECIMAL.fullmatch(text):
        raise ProtocolError(f"ungültige Geschwindigkeit: {text!r}")
    value = float(text)
    if not math.isfinite(value):
        raise ProtocolError(f"ungültige Geschwindigkeit: {text!r}")
    return value


def _parse_led_index(text: str) -> int:
    """Ganzzahliger LED-Index (Bereichsprüfung separat).

    >>> _parse_led_index("2"), _parse_led_index("+1")
    (2, 1)
    >>> try:
    ...     _parse_led_index("1.0")
    ... except ProtocolError as exc:
    ...     print(exc)
    LED-Index muss eine Ganzzahl sein: '1.0'
    """
    if not _INTEGER.fullmatch(text):
        raise ProtocolError(f"LED-Index muss eine Ganzzahl sein: {text!r}")
    return int(text)


def _parse_led_state(text: str) -> bool:
    """LED-Zustand: ``true``/``false`` (gross/klein egal) oder Ganzzahl (0 = aus, sonst an).

    >>> [_parse_led_state(t) for t in ("True", "false", "TRUE", "0", "1", "7", "-1")]
    [True, False, True, False, True, True, True]
    >>> try:
    ...     _parse_led_state("an")
    ... except ProtocolError as exc:
    ...     print(exc)
    ungültiger LED-Zustand: 'an'
    """
    lowered = text.lower()
    if lowered in ("true", "false"):
        return lowered == "true"
    if _INTEGER.fullmatch(text):
        return int(text) != 0
    raise ProtocolError(f"ungültiger LED-Zustand: {text!r}")


def _expect_args(name: str, args: list[str], count: int) -> None:
    """Prüft die exakte Anzahl der Parameter.

    >>> _expect_args("stop", [], 0)
    >>> try:
    ...     _expect_args("drive", [], 1)
    ... except ProtocolError as exc:
    ...     print(exc)
    drive erwartet 1 Parameter, erhalten 0
    """
    if len(args) != count:
        raise ProtocolError(f"{name} erwartet {count} Parameter, erhalten {len(args)}")


_SPEED_COMMANDS = {
    "drive": Drive,
    "turn": Turn,
    "setleftdrivespeed": SetLeftDriveSpeed,
    "setrightdrivespeed": SetRightDriveSpeed,
}
_NO_ARG_COMMANDS = {"stop": Stop, "getdistsensorvalues": GetSensorValues}


def _parse_pattern_led(args: list[str]) -> SetPatternLED:
    """Parameter von ``setPatternLED`` → Command (Indizes über das Model geprüft).

    >>> _parse_pattern_led(["3", "2", "true"])
    SetPatternLED(row=3, col=2, on=True)
    >>> try:
    ...     _parse_pattern_led(["4", "0", "1"])
    ... except ProtocolError as exc:
    ...     print(exc)
    LED-Position ausserhalb von 4x3: (4, 0)
    """
    _expect_args("setPatternLED", args, 3)
    row, col = _parse_led_index(args[0]), _parse_led_index(args[1])
    try:
        check_led_position(row, col)
    except ValueError as exc:
        raise ProtocolError(str(exc)) from None
    return SetPatternLED(row, col, _parse_led_state(args[2]))


def parse_request(line: str) -> Command:
    """Nicht-leere Request-Zeile → Command; sonst :class:`ProtocolError`.

    >>> parse_request("drive 10"), parse_request("  TURN   -50.0 "), parse_request("stop")
    (Drive(speed=10.0), Turn(speed=-50.0), Stop())
    >>> parse_request("setLeftDriveSpeed 5"), parse_request("getdistsensorvalues")
    (SetLeftDriveSpeed(speed=5.0), GetSensorValues())
    >>> parse_request("setPatternLED 2 1 True")
    SetPatternLED(row=2, col=1, on=True)
    >>> for bad in ("fly 10", "drive", "drive 1 2", "stop now", "", "drive nan"):
    ...     try:
    ...         parse_request(bad)
    ...     except ProtocolError as exc:
    ...         print(exc)
    unbekannter Befehl: 'fly'
    drive erwartet 1 Parameter, erhalten 0
    drive erwartet 1 Parameter, erhalten 2
    stop erwartet 0 Parameter, erhalten 1
    leerer Request
    ungültige Geschwindigkeit: 'nan'
    """
    tokens = line.split()
    if not tokens:
        raise ProtocolError("leerer Request")
    name, args = tokens[0].lower(), tokens[1:]
    if name in _SPEED_COMMANDS:
        _expect_args(name, args, 1)
        return _SPEED_COMMANDS[name](_parse_speed(args[0]))
    if name in _NO_ARG_COMMANDS:
        _expect_args(name, args, 0)
        return _NO_ARG_COMMANDS[name]()
    if name == "setpatternled":
        return _parse_pattern_led(args)
    raise ProtocolError(f"unbekannter Befehl: {tokens[0]!r}")


def format_response(result: list[int] | None) -> str:
    """Ergebnis → genau eine Antwortzeile mit CRLF.

    >>> format_response(None)
    '\\r\\n'
    >>> format_response([100, 900, 1000])
    '100 900 1000\\r\\n'
    >>> format_response([1.5])
    Traceback (most recent call last):
    ...
    TypeError: Sensorwerte müssen Ganzzahlen sein: [1.5]
    """
    if result is None:
        return LINE_END
    if not all(type(value) is int for value in result):
        raise TypeError(f"Sensorwerte müssen Ganzzahlen sein: {result!r}")
    return " ".join(str(value) for value in result) + LINE_END
