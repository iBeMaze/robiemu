"""WebSocket-Nachrichten zwischen Browser und Server (reine Logik, ohne I/O).

Vertrag: architecture.md §3.3 (M9, Prompt 031).

* **Server → Browser:** ``hello`` (nach dem Verbinden), ``snapshot``
  (vollständiger Zustand), ``pong`` und ``error``.
* **Browser → Server:** ``ping`` sowie die Aktionen ``command``,
  ``move_object``, ``rotate_object``, ``remove_object``, ``set_paused``,
  ``reset`` und ``load_scene``.

Aufgabenteilung bei der Validierung (F-29):

* Hier wird die **Struktur** geprüft: JSON-Objekt, bekannter Typ, genau die
  erlaubten Felder, ``args`` als Liste mit der richtigen Länge, IDs und
  Szenennamen als Text. ``NaN`` und ``Infinity`` sind schon beim Einlesen
  ungültig (kein gültiges JSON).
* Die **Werte** (echte, endliche Zahl, kein ``bool``, kein Text,
  Geschwindigkeitsbegrenzung, LED-Bereich und -Zustand, Objekt-IDs) prüft
  ausschliesslich das Model. Es gibt keine doppelte Bereichslogik.

Alle Koordinaten sind SI-Weltkoordinaten (m, rad, y nach oben, ADR-15). Die
View rechnet nur für die Darstellung um.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Any

from robiemu.controller.commands import (
    Command,
    Drive,
    SetLeftDriveSpeed,
    SetPatternLED,
    SetRightDriveSpeed,
    Stop,
    Turn,
)
from robiemu.model.geometry import Vec2
from robiemu.model.scene_io import scene_to_dict
from robiemu.model.sensors import SensorReading
from robiemu.model.simulation import RobotSnapshot, Snapshot

Message = dict[str, Any]


class MessageError(ValueError):
    """Ungültige Nachricht des Browsers; der Text geht als ``error`` zurück.

    >>> str(MessageError("unbekannter Nachrichtentyp: 'x'"))
    "unbekannter Nachrichtentyp: 'x'"
    """


# --------------------------------------------------------------------------- Server → Browser


def hello_message(version: str) -> Message:
    """Begrüssung, die der Server direkt nach dem Verbindungsaufbau sendet.

    >>> hello_message("0.1.0")
    {'type': 'hello', 'app': 'RobiEmu', 'version': '0.1.0'}
    """
    return {"type": "hello", "app": "RobiEmu", "version": version}


def error_message(text: str) -> Message:
    """Fehlermeldung an den Browser; die Verbindung bleibt bestehen.

    >>> error_message("unbekannter Typ")
    {'type': 'error', 'message': 'unbekannter Typ'}
    """
    return {"type": "error", "message": text}


def pong_message(ping_id: Any, server_time: float) -> Message:
    """Antwort auf ``ping``; die ``id`` kommt unverändert zurück (Umlaufzeit im Browser).

    >>> pong_message(7, 12.5)
    {'type': 'pong', 'id': 7, 'server_time': 12.5}
    """
    return {"type": "pong", "id": ping_id, "server_time": server_time}


@dataclass(frozen=True)
class TcpStatus:
    """Metadaten des TCP-Servers (Controller/Runtime, nicht Model).

    In M9 läuft im Webserver noch kein TCP-Server; der Snapshot enthält dann
    ``"tcp": null`` (die View zeigt „nicht gestartet“). Ab M10 liefert die
    Runtime Adresse, Port und ggf. den verbundenen Client.

    >>> TcpStatus("127.0.0.1", 3000, None)
    TcpStatus(host='127.0.0.1', port=3000, peer=None)
    """

    host: str
    port: int
    peer: str | None


def _point(point: Vec2 | None) -> list[float] | None:
    """Punkt → ``[x, y]`` (oder ``None``).

    >>> _point(Vec2(0.5, -1.0)), _point(None)
    ([0.5, -1.0], None)
    """
    return None if point is None else [point.x, point.y]


def _sensor(reading: SensorReading) -> Message:
    """Eine Sensormessung mit Geometrie (geometrische Werte, nicht aus dem gerundeten Wert).

    SEN-11/F-31: Liegt ein Distanzsensor in einem Hindernis, sind ``distance``
    0.0 und ``hit == ray_end == origin``.

    >>> from robiemu.model.sensors import SensorKind
    >>> _sensor(SensorReading(2, SensorKind.DISTANCE, 350, Vec2(0.4, 0.5), Vec2(1.0, 0.0), 0.35,
    ...                       Vec2(0.75, 0.5), Vec2(0.75, 0.5), None))
    ... # doctest: +NORMALIZE_WHITESPACE
    {'index': 2, 'kind': 'distance', 'value': 350, 'origin': [0.4, 0.5], 'direction': [1.0, 0.0],
     'distance': 0.35, 'hit': [0.75, 0.5], 'ray_end': [0.75, 0.5], 'color': None}
    """
    return {
        "index": reading.index,
        "kind": reading.kind.value,
        "value": reading.value,
        "origin": _point(reading.origin),
        "direction": _point(reading.direction),
        "distance": reading.distance,
        "hit": _point(reading.hit),
        "ray_end": _point(reading.ray_end),
        "color": reading.color,
    }


def _robot(robot: RobotSnapshot) -> Message:
    """Roboterteil des Snapshots in Weltkoordinaten.

    >>> from robiemu.model.environment import example_scene
    >>> from robiemu.model.simulation import Simulation
    >>> data = _robot(Simulation(example_scene()).snapshot().robot)
    >>> data["pose"], data["motors"], data["encoders"]
    ({'x': 0.3, 'y': 0.75, 'heading': 0.0}, {'left': 0, 'right': 0}, {'left': 0, 'right': 0})
    >>> len(data["outline"]), [len(w) for w in data["wheels"]], len(data["sensors"]), data["pattern_leds"][0]
    (4, [4, 4], 10, [False, False, False])
    >>> sorted(data["collision"])
    ['center', 'overlapping', 'radius']
    """
    return {
        "pose": {"x": robot.pose.x, "y": robot.pose.y, "heading": robot.pose.heading},
        "motors": {"left": robot.left_command, "right": robot.right_command},
        "encoders": {"left": robot.encoders[0], "right": robot.encoders[1]},
        "pattern_leds": [list(row) for row in robot.pattern_leds],
        "outline": [_point(v) for v in robot.outline],
        "wheels": [[_point(v) for v in wheel] for wheel in robot.wheels],
        "collision": {
            "center": _point(robot.collision_center),
            "radius": robot.collision_radius,
            "overlapping": robot.overlapping,
        },
        "sensors": [_sensor(reading) for reading in robot.sensors],
    }


def snapshot_message(snapshot: Snapshot, tcp: TcpStatus | None) -> Message:
    """Vollständiger Zustand für die View (Server ist die einzige Quelle, ADR-07).

    Die Szene hat dasselbe Format wie Szenendateien (``scene_io.scene_to_dict``,
    architecture.md §3.4). ``walls`` sind die Randwände als Polygone in
    Weltkoordinaten, genau die Formen, mit denen das Model rechnet (leer bei
    ``arena.walls == false``); die View braucht so keine Wanddicke zu kennen.
    ``connection.client_connected`` ist der Status im Model;
    ``connection.tcp`` sind Metadaten des Controllers (M9: ``None``).

    >>> from robiemu.model.environment import example_scene
    >>> from robiemu.model.simulation import Simulation
    >>> msg = snapshot_message(Simulation(example_scene()).snapshot(), None)
    >>> sorted(msg)
    ['connection', 'paused', 'robot', 'scene', 'time', 'type', 'walls']
    >>> len(msg["walls"]), [[round(c, 9) for c in p] for p in msg["walls"][0]]   # Süd-Wand unter dem Feld
    (4, [[-0.05, -0.05], [2.05, -0.05], [2.05, 0.0], [-0.05, 0.0]])
    >>> msg["type"], msg["time"], msg["paused"], msg["connection"]
    ('snapshot', 0.0, False, {'client_connected': False, 'tcp': None})
    >>> msg["scene"]["arena"], [o["id"] for o in msg["scene"]["obstacles"]]
    ({'width': 2.0, 'height': 1.5, 'walls': True}, ['zylinder', 'mauer'])
    >>> snapshot_message(Simulation(example_scene()).snapshot(), TcpStatus("127.0.0.1", 3000, None))["connection"]
    {'client_connected': False, 'tcp': {'host': '127.0.0.1', 'port': 3000, 'peer': None}}
    """
    return {
        "type": "snapshot",
        "time": snapshot.time,
        "paused": snapshot.paused,
        "robot": _robot(snapshot.robot),
        "scene": scene_to_dict(snapshot.scene),
        "walls": [[_point(v) for v in wall.vertices] for wall in snapshot.scene.arena.wall_shapes()],
        "connection": {
            "client_connected": snapshot.client_connected,
            "tcp": None if tcp is None else {"host": tcp.host, "port": tcp.port, "peer": tcp.peer},
        },
    }


def encode(message: Message) -> str:
    """Nachricht → JSON-Text; ``NaN``/``Infinity`` sind kein gültiges JSON und werden abgelehnt.

    >>> encode({"type": "pong", "id": 1})
    '{"type":"pong","id":1}'
    >>> try:
    ...     encode({"x": float("nan")})
    ... except ValueError as exc:
    ...     print(exc)
    Out of range float values are not JSON compliant: nan
    """
    return json.dumps(message, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


# --------------------------------------------------------------------------- Browser → Server


@dataclass(frozen=True)
class Ping:
    """``{"type": "ping", "id": …}``; ``id`` ist optional und ein einfacher Wert (:func:`_ping_id`).

    >>> Ping(3)
    Ping(id=3)
    """

    id: Any


@dataclass(frozen=True)
class CommandAction:
    """``{"type": "command", "name": …, "args": [...]}`` → Befehl der gemeinsamen Befehlsschicht.

    >>> CommandAction(Drive(50))
    CommandAction(command=Drive(speed=50))
    """

    command: Command


@dataclass(frozen=True)
class MoveObject:
    """``{"type": "move_object", "id": …, "x": …, "y": …}`` (m, Weltkoordinaten).

    >>> MoveObject("robot", 0.5, 0.25).object_id
    'robot'
    """

    object_id: str
    x: Any
    y: Any


@dataclass(frozen=True)
class RotateObject:
    """``{"type": "rotate_object", "id": …, "angle": …}`` (rad, relativ).

    >>> RotateObject("mauer", 0.1).angle
    0.1
    """

    object_id: str
    angle: Any


@dataclass(frozen=True)
class RemoveObject:
    """``{"type": "remove_object", "id": …}``.

    >>> RemoveObject("zylinder")
    RemoveObject(object_id='zylinder')
    """

    object_id: str


@dataclass(frozen=True)
class SetPaused:
    """``{"type": "set_paused", "paused": …}``.

    >>> SetPaused(True)
    SetPaused(paused=True)
    """

    paused: Any


@dataclass(frozen=True)
class Reset:
    """``{"type": "reset"}``.

    >>> Reset()
    Reset()
    """


@dataclass(frozen=True)
class LoadScene:
    """``{"type": "load_scene", "name": …}``: nur Namen aus dem Szenenkatalog, keine Pfade.

    >>> LoadScene("beispiel")
    LoadScene(name='beispiel')
    """

    name: str


ClientMessage = Ping | CommandAction | MoveObject | RotateObject | RemoveObject | SetPaused | Reset | LoadScene
"""Alle gültigen Nachrichten des Browsers."""

Action = CommandAction | MoveObject | RotateObject | RemoveObject | SetPaused | Reset | LoadScene
"""Nachrichten, die den Simulationszustand verändern können."""

COMMANDS: dict[str, tuple[type, int]] = {
    "drive": (Drive, 1),
    "turn": (Turn, 1),
    "setLeftDriveSpeed": (SetLeftDriveSpeed, 1),
    "setRightDriveSpeed": (SetRightDriveSpeed, 1),
    "stop": (Stop, 0),
    "setPatternLED": (SetPatternLED, 3),
}
"""Befehlsname (wie im TCP-Protokoll) → (Command-Typ, Anzahl Argumente). ``args`` sind positionsgleich."""

FIELDS: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    "ping": (frozenset(), frozenset({"id"})),
    "command": (frozenset({"name", "args"}), frozenset()),
    "move_object": (frozenset({"id", "x", "y"}), frozenset()),
    "rotate_object": (frozenset({"id", "angle"}), frozenset()),
    "remove_object": (frozenset({"id"}), frozenset()),
    "set_paused": (frozenset({"paused"}), frozenset()),
    "reset": (frozenset(), frozenset()),
    "load_scene": (frozenset({"name"}), frozenset()),
}
"""Nachrichtentyp → (Pflichtfelder, optionale Felder), jeweils ohne ``type``."""


MAX_MESSAGE_CHARS = 16_384
"""Obergrenze für eine Browser-Nachricht (F-35). Gültige Nachrichten sind < 200 Zeichen lang."""

MAX_PING_ID_CHARS = 64
MAX_PING_ID_INT = 2**53
"""Ping-IDs: Text bis 64 Zeichen bzw. Ganzzahl bis ±2⁵³ (in JavaScript exakt darstellbar)."""


def _reject_constant(name: str) -> None:
    """``NaN``, ``Infinity`` und ``-Infinity`` sind kein gültiges JSON (F-29).

    >>> try:
    ...     _reject_constant("NaN")
    ... except MessageError as exc:
    ...     print(exc)
    ungültige Nachricht: NaN ist kein gültiges JSON
    """
    raise MessageError(f"ungültige Nachricht: {name} ist kein gültiges JSON")


def _finite_float(text: str) -> float:
    """JSON-Dezimalzahl → ``float``; Überlauf wie ``1e400`` (→ ``inf``) ist ungültig (F-35).

    >>> _finite_float("0.25")
    0.25
    >>> try:
    ...     _finite_float("1e400")
    ... except MessageError as exc:
    ...     print(exc)
    ungültige Nachricht: Zahl ausserhalb des Wertebereichs: 1e400
    """
    value = float(text)
    if not math.isfinite(value):
        raise MessageError(f"ungültige Nachricht: Zahl ausserhalb des Wertebereichs: {text[:20]}")
    return value


def decode(raw: str) -> Message:
    """Dekodiert ein JSON-Objekt; alles andere ist eine ``MessageError``.

    >>> decode('{"type": "ping"}')
    {'type': 'ping'}
    >>> for raw in ("kein json", "[1, 2]", '{"type": "move_object", "x": NaN}', '{"x": -Infinity}'):
    ...     try:
    ...         decode(raw)
    ...     except MessageError as exc:
    ...         print(exc)
    ungültige Nachricht: JSON-Objekt erwartet
    ungültige Nachricht: JSON-Objekt erwartet
    ungültige Nachricht: NaN ist kein gültiges JSON
    ungültige Nachricht: -Infinity ist kein gültiges JSON

    F-35: Überlauf, überlange Ganzzahlen, tiefe Verschachtelung und übergrosse
    Nachrichten werden kontrolliert abgelehnt (immer ``MessageError``):

    >>> cases = ('{"id": 1e400}', '{"id": ' + "9" * 5000 + '}', "[" * 100_000 + "]" * 100_000,
    ...          '{"x": "' + "a" * MAX_MESSAGE_CHARS + '"}')
    >>> for raw in cases:
    ...     try:
    ...         decode(raw)
    ...     except MessageError as exc:
    ...         print(exc)
    ungültige Nachricht: Zahl ausserhalb des Wertebereichs: 1e400
    ungültige Nachricht: Ganzzahl zu lang
    ungültige Nachricht: zu lang (200000 Zeichen, höchstens 16384)
    ungültige Nachricht: zu lang (16393 Zeichen, höchstens 16384)

    Tiefe Verschachtelung innerhalb der Längengrenze dekodiert Python ohne
    Fehler; die Feldprüfung lehnt sie danach ab (siehe :func:`parse_client_message`).
    Ein ``RecursionError`` des Parsers würde ebenfalls zur ``MessageError``.
    """
    if len(raw) > MAX_MESSAGE_CHARS:
        raise MessageError(f"ungültige Nachricht: zu lang ({len(raw)} Zeichen, höchstens {MAX_MESSAGE_CHARS})")
    try:
        data = json.loads(raw, parse_constant=_reject_constant, parse_float=_finite_float)
    except MessageError:                                 # aus _reject_constant/_finite_float, unverändert
        raise
    except json.JSONDecodeError:
        raise MessageError("ungültige Nachricht: JSON-Objekt erwartet") from None
    except RecursionError:
        raise MessageError("ungültige Nachricht: zu tief verschachtelt") from None
    except ValueError:                                   # Ganzzahl über der Ziffern-Grenze von int()
        raise MessageError("ungültige Nachricht: Ganzzahl zu lang") from None
    if not isinstance(data, dict):
        raise MessageError("ungültige Nachricht: JSON-Objekt erwartet")
    return data


def _check_fields(message: Message, kind: str) -> None:
    """Genau die Pflichtfelder plus erlaubte optionale Felder (fehlende und zusätzliche → Fehler).

    >>> _check_fields({"type": "reset"}, "reset")
    >>> for msg in ({"type": "remove_object"}, {"type": "reset", "x": 1}):
    ...     try:
    ...         _check_fields(msg, msg["type"])
    ...     except MessageError as exc:
    ...         print(exc)
    remove_object: fehlende Felder ['id']
    reset: unbekannte Felder ['x']
    """
    required, optional = FIELDS[kind]
    present = message.keys() - {"type"}
    missing = sorted(required - present)
    unknown = sorted(present - required - optional)
    if missing:
        raise MessageError(f"{kind}: fehlende Felder {missing}")
    if unknown:
        raise MessageError(f"{kind}: unbekannte Felder {unknown}")


def _text(value: Any, what: str) -> str:
    """Nicht-leerer Text (Objekt-ID, Szenenname, Befehlsname).

    >>> _text("mauer", "id")
    'mauer'
    >>> try:
    ...     _text(5, "id")
    ... except MessageError as exc:
    ...     print(exc)
    id muss ein nicht-leerer Text sein, erhalten int
    """
    if not isinstance(value, str) or not value:
        raise MessageError(f"{what} muss ein nicht-leerer Text sein, erhalten {type(value).__name__}")
    return value


def build_command(name: Any, args: Any) -> Command:
    """Befehlsname und Argumentliste → Command der gemeinsamen Befehlsschicht (M7a).

    Nur die Anzahl wird hier geprüft; Typ und Bereich der Werte prüft das Model
    beim Ausführen (keine doppelte Logik). ``getDistSensorValues`` gehört nicht
    zum Web-Vertrag (Sensorwerte stehen im Snapshot).

    >>> build_command("drive", [50]), build_command("stop", []), build_command("setPatternLED", [0, 1, True])
    (Drive(speed=50), Stop(), SetPatternLED(row=0, col=1, on=True))
    >>> for name, args in (("fly", []), ("drive", []), ("drive", "50"), ("getDistSensorValues", [])):
    ...     try:
    ...         build_command(name, args)
    ...     except MessageError as exc:
    ...         print(exc)
    unbekannter Befehl: 'fly'
    drive: 1 Argument(e) erwartet, erhalten 0
    command: args muss eine Liste sein, erhalten str
    unbekannter Befehl: 'getDistSensorValues'
    """
    if not isinstance(name, str) or name not in COMMANDS:
        raise MessageError(f"unbekannter Befehl: {name!r}")
    if not isinstance(args, list):
        raise MessageError(f"command: args muss eine Liste sein, erhalten {type(args).__name__}")
    command_type, arity = COMMANDS[name]
    if len(args) != arity:
        raise MessageError(f"{name}: {arity} Argument(e) erwartet, erhalten {len(args)}")
    return command_type(*args)


def _ping_id(value: Any) -> Any:
    """Ping-ID prüfen (F-35): ``null``, Text bis 64 Zeichen, Ganzzahl bis ±2⁵³ oder endliche Zahl.

    Die ID wird unverändert zurückgeschickt; sie muss deshalb sicher kodierbar sein.

    >>> _ping_id(None), _ping_id(7), _ping_id("a-1"), _ping_id(2.5)
    (None, 7, 'a-1', 2.5)
    >>> for bad in (True, 2**60, "x" * 65, [1], {"a": 1}):
    ...     try:
    ...         _ping_id(bad)
    ...     except MessageError as exc:
    ...         print(exc)
    ping: id muss null, Zahl oder Text sein, erhalten bool
    ping: id ausserhalb des Bereichs ±2^53
    ping: id höchstens 64 Zeichen
    ping: id muss null, Zahl oder Text sein, erhalten list
    ping: id muss null, Zahl oder Text sein, erhalten dict
    """
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise MessageError(f"ping: id muss null, Zahl oder Text sein, erhalten {type(value).__name__}")
    if isinstance(value, str):
        if len(value) > MAX_PING_ID_CHARS:
            raise MessageError(f"ping: id höchstens {MAX_PING_ID_CHARS} Zeichen")
        return value
    if isinstance(value, int) and abs(value) > MAX_PING_ID_INT:
        raise MessageError("ping: id ausserhalb des Bereichs ±2^53")
    return value                                         # float ist dank _finite_float endlich


def parse_client_message(raw: str) -> ClientMessage:
    """Text des Browsers → typisierte Nachricht; ungültige Struktur → ``MessageError``.

    >>> parse_client_message('{"type": "ping", "id": 7}')
    Ping(id=7)
    >>> parse_client_message('{"type": "command", "name": "turn", "args": [-20]}')
    CommandAction(command=Turn(speed=-20))
    >>> parse_client_message('{"type": "move_object", "id": "robot", "x": 0.5, "y": 0.25}')
    MoveObject(object_id='robot', x=0.5, y=0.25)
    >>> parse_client_message('{"type": "load_scene", "name": "beispiel"}')
    LoadScene(name='beispiel')

    Werte werden durchgereicht; das Model lehnt z. B. ``True`` oder ``"0.5"`` ab (F-29):

    >>> parse_client_message('{"type": "move_object", "id": "robot", "x": true, "y": "0.5"}')
    MoveObject(object_id='robot', x=True, y='0.5')
    >>> for raw in ('{"type": "fly"}', '{"id": 1}', '{"type": 5}', '{"type": "remove_object", "id": 3}'):
    ...     try:
    ...         parse_client_message(raw)
    ...     except MessageError as exc:
    ...         print(exc)
    unbekannter Nachrichtentyp: 'fly'
    unbekannter Nachrichtentyp: None
    unbekannter Nachrichtentyp: 5
    id muss ein nicht-leerer Text sein, erhalten int

    F-35: Tief verschachtelte Werte gelangen nicht in die Antwort:

    >>> deep = "[" * 8000 + "]" * 8000
    >>> for raw in ('{"type": "ping", "id": ' + deep + '}', deep):
    ...     try:
    ...         parse_client_message(raw)
    ...     except MessageError as exc:
    ...         print(exc)
    ping: id muss null, Zahl oder Text sein, erhalten list
    ungültige Nachricht: JSON-Objekt erwartet
    """
    message = decode(raw)
    kind = message.get("type")
    if not isinstance(kind, str) or kind not in FIELDS:
        raise MessageError(f"unbekannter Nachrichtentyp: {kind!r}")
    _check_fields(message, kind)
    match kind:
        case "ping":
            return Ping(_ping_id(message.get("id")))
        case "command":
            return CommandAction(build_command(message["name"], message["args"]))
        case "move_object":
            return MoveObject(_text(message["id"], "id"), message["x"], message["y"])
        case "rotate_object":
            return RotateObject(_text(message["id"], "id"), message["angle"])
        case "remove_object":
            return RemoveObject(_text(message["id"], "id"))
        case "set_paused":
            return SetPaused(message["paused"])
        case "reset":
            return Reset()
        case _:
            return LoadScene(_text(message["name"], "name"))
