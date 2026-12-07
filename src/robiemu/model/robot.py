"""Roboter: Profil (Parameter), Zustand und Befehlslogik (M3).

Konventionen:

* SI-Einheiten, mathematisches Koordinatensystem (ADR-15).
* Lokales Roboterkoordinatensystem: Ursprung in der **Mitte der Antriebsachse**,
  x zeigt nach vorne (Fahrtrichtung), y nach links. ``RobotState.pose`` ist die
  Pose dieses Ursprungs; Kontur und Sensorpositionen beziehen sich darauf.
* Motor-Sollwerte sind Ganzzahlen in [-100, 100] (MOT-06), werden sofort
  übernommen (MOT-08); positive Werte drehen das Rad vorwärts (MOT-07).
* Der Drehsinn von ``turn`` ist im Profil konfigurierbar (MOT-13).
* Encoder werden als kontinuierlicher Radwinkel geführt (keine Rundungsverluste);
  die Umrechnung in Schritte erfolgt in :mod:`robiemu.model.kinematics`.
* Kollision (ADR-11, M4): Kreis mit ``collision_center`` (lokal, z. B. Gehäusemitte)
  und ``collision_radius``; er muss Kontur **und** Räder umschliessen (F-23).
* Sensorkennlinien (M5): ``distance_characteristic`` und ``floor_characteristic``
  (siehe :mod:`robiemu.model.characteristics`).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import Enum

from robiemu.model.characteristics import DistanceCharacteristic, FloorCharacteristic
from robiemu.model.geometry import EPS, Polygon, Pose, Vec2, contains, finite_number, max_distance

MAX_COMMAND = 100
LED_ROWS = 4
LED_COLS = 3


class SensorKind(Enum):
    """Art eines Sensors.

    >>> SensorKind.DISTANCE.value
    'distance'
    """

    FLOOR = "floor"
    DISTANCE = "distance"


def _require_finite(**values: float) -> None:
    """Wirft ``ValueError``, falls ein Wert keine echte, endliche Zahl ist (:func:`finite_number`).

    >>> _require_finite(a=1.0, b=-2.0)
    >>> _require_finite(a=float("nan"))
    Traceback (most recent call last):
    ...
    ValueError: a muss endlich sein: nan
    >>> _require_finite(speed=10**400)                 # vorher OverflowError
    Traceback (most recent call last):
    ...
    ValueError: speed muss endlich sein: Zahl zu gross
    """
    for name, value in values.items():
        finite_number(value, name)


@dataclass(frozen=True)
class SensorMount:
    """Montagepunkt eines Sensors im lokalen Roboterkoordinatensystem.

    ``direction`` ist die Blickrichtung relativ zur Fahrtrichtung (rad, gegen
    den Uhrzeigersinn positiv); für Bodensensoren ohne Bedeutung.

    >>> SensorMount(2, SensorKind.DISTANCE, Vec2(0.12, 0.045), 0.0).kind
    <SensorKind.DISTANCE: 'distance'>
    >>> SensorMount(0, SensorKind.FLOOR, Vec2(float("inf"), 0.0), 0.0)
    Traceback (most recent call last):
    ...
    ValueError: Sensor 0: Position muss endlich sein: Vec2(x=inf, y=0.0)
    """

    index: int
    kind: SensorKind
    position: Vec2
    direction: float

    def __post_init__(self) -> None:
        """Prüft Index, Position und Richtung.

        >>> SensorMount(-1, SensorKind.FLOOR, Vec2(0.0, 0.0), 0.0)
        Traceback (most recent call last):
        ...
        ValueError: Sensorindex muss eine Ganzzahl >= 0 sein: -1
        """
        if isinstance(self.index, bool) or not isinstance(self.index, int) or self.index < 0:
            raise ValueError(f"Sensorindex muss eine Ganzzahl >= 0 sein: {self.index}")
        if not self.position.is_finite():
            raise ValueError(f"Sensor {self.index}: Position muss endlich sein: {self.position}")
        _require_finite(**{f"Sensor {self.index}: Richtung": self.direction})


@dataclass(frozen=True)
class RobotProfile:
    """Unveränderliche Parameter eines Robi-Modells (ADR-09).

    >>> from robiemu.model.profiles import ROBI_V4_1
    >>> round(ROBI_V4_1.max_angular_speed, 3)
    1.396
    """

    name: str
    outline: tuple[Vec2, ...]
    wheel_base: float
    wheel_diameter: float
    max_wheel_speed: float
    turn_positive_clockwise: bool
    encoder_ticks_per_rev: int
    sensors: tuple[SensorMount, ...]
    wheel_width: float
    collision_center: Vec2
    collision_radius: float
    distance_characteristic: DistanceCharacteristic
    floor_characteristic: FloorCharacteristic

    def __post_init__(self) -> None:
        """Validiert alle Parameter (endlich, positiv, Sensorindizes 0..n-1, Kontur, Kollisionskreis).

        >>> from robiemu.model.profiles import ROBI_V4_1
        >>> replace(ROBI_V4_1, wheel_base=0.0)
        Traceback (most recent call last):
        ...
        ValueError: wheel_base muss positiv sein: 0.0
        >>> replace(ROBI_V4_1, encoder_ticks_per_rev=0)
        Traceback (most recent call last):
        ...
        ValueError: encoder_ticks_per_rev muss eine Ganzzahl > 0 sein: 0
        >>> replace(ROBI_V4_1, sensors=ROBI_V4_1.sensors[1:])
        Traceback (most recent call last):
        ...
        ValueError: Sensorindizes müssen 0..n-1 lückenlos sein: [1, 2, 3, 4, 5, 6, 7, 8, 9]
        >>> replace(ROBI_V4_1, collision_radius=0.1)
        Traceback (most recent call last):
        ...
        ValueError: Kollisionskreis umschliesst Kontur und Räder nicht (benötigt >= 0.1102 m)

        Kontur und Sensoren werden als Tupel gespeichert; eine Liste von aussen
        kann das Profil nachträglich nicht verändern (Sensor-Cache, F-30):

        >>> sensors = list(ROBI_V4_1.sensors)
        >>> profile = replace(ROBI_V4_1, sensors=sensors, outline=list(ROBI_V4_1.outline)); sensors.clear()
        >>> type(profile.outline).__name__, len(profile.sensors)
        ('tuple', 10)
        """
        object.__setattr__(self, "outline", tuple(self.outline))
        object.__setattr__(self, "sensors", tuple(self.sensors))
        for name in ("wheel_base", "wheel_diameter", "max_wheel_speed", "wheel_width", "collision_radius"):
            value = getattr(self, name)
            _require_finite(**{name: value})
            if value <= 0:
                raise ValueError(f"{name} muss positiv sein: {value}")
        ticks = self.encoder_ticks_per_rev
        if isinstance(ticks, bool) or not isinstance(ticks, int) or ticks <= 0:
            raise ValueError(f"encoder_ticks_per_rev muss eine Ganzzahl > 0 sein: {ticks}")
        if not isinstance(self.turn_positive_clockwise, bool):
            raise ValueError("turn_positive_clockwise muss bool sein")
        indices = sorted(s.index for s in self.sensors)
        if indices != list(range(len(self.sensors))):
            raise ValueError(f"Sensorindizes müssen 0..n-1 lückenlos sein: {indices}")
        if not contains(Polygon(self.outline), Vec2(0.0, 0.0)):
            raise ValueError("Kontur muss den Achsmittelpunkt (Ursprung) enthalten")
        if not isinstance(self.distance_characteristic, DistanceCharacteristic):
            raise ValueError("distance_characteristic muss eine DistanceCharacteristic sein")
        if not isinstance(self.floor_characteristic, FloorCharacteristic):
            raise ValueError("floor_characteristic muss eine FloorCharacteristic sein")
        if not self.collision_center.is_finite():
            raise ValueError(f"collision_center muss endlich sein: {self.collision_center}")
        needed = max_distance(self.collision_center, self.outline + self.wheel_corners())
        if self.collision_radius < needed - EPS:
            raise ValueError(f"Kollisionskreis umschliesst Kontur und Räder nicht (benötigt >= {needed:.4f} m)")

    def wheel_outlines(self) -> tuple[tuple[Vec2, ...], ...]:
        """Beide Radrechtecke (Draufsicht) als geordnete Polygone im lokalen System (links, rechts).

        >>> from robiemu.model.profiles import ROBI_V4_1
        >>> left, right = ROBI_V4_1.wheel_outlines()
        >>> [v.rounded(4) for v in left]
        [Vec2(x=-0.0325, y=0.057), Vec2(x=0.0325, y=0.057), Vec2(x=0.0325, y=0.083), Vec2(x=-0.0325, y=0.083)]
        """
        half_length, half_width = self.wheel_diameter / 2, self.wheel_width / 2
        return tuple(
            (
                Vec2(-half_length, y - half_width), Vec2(half_length, y - half_width),
                Vec2(half_length, y + half_width), Vec2(-half_length, y + half_width),
            )
            for y in (self.wheel_base / 2, -self.wheel_base / 2)
        )

    def wheel_corners(self) -> tuple[Vec2, ...]:
        """Alle Ecken beider Radrechtecke im lokalen System (für den Kollisionsradius).

        >>> from robiemu.model.profiles import ROBI_V4_1
        >>> corners = ROBI_V4_1.wheel_corners()
        >>> len(corners), round(max(c.y for c in corners), 4), round(max(c.x for c in corners), 4)
        (8, 0.083, 0.0325)
        """
        return tuple(corner for outline in self.wheel_outlines() for corner in outline)

    @property
    def max_angular_speed(self) -> float:
        """Winkelgeschwindigkeit (rad/s) bei Drehung an Ort mit voller Radgeschwindigkeit.

        ω_max = 2 · v_max / b (Differentialantrieb).

        >>> from robiemu.model.profiles import ROBI_V4_1
        >>> ROBI_V4_1.max_angular_speed == 2 * ROBI_V4_1.max_wheel_speed / ROBI_V4_1.wheel_base
        True
        """
        return 2 * self.max_wheel_speed / self.wheel_base


def _led_off() -> tuple[tuple[bool, ...], ...]:
    """Alle Pattern-LEDs aus (4 Zeilen × 3 Spalten).

    >>> _led_off()
    ((False, False, False), (False, False, False), (False, False, False), (False, False, False))
    """
    return tuple((False,) * LED_COLS for _ in range(LED_ROWS))


@dataclass(frozen=True)
class RobotState:
    """Veränderlicher Zustand des Robi als unveränderliche Momentaufnahme.

    Radwinkel in rad (kontinuierlich, vorwärts positiv) dienen den Encodern.

    >>> state = RobotState(Pose(0.5, 0.5, 0.0))
    >>> state.left_command, state.right_command, state.left_wheel_angle
    (0, 0, 0.0)
    """

    pose: Pose
    left_command: int = 0
    right_command: int = 0
    left_wheel_angle: float = 0.0
    right_wheel_angle: float = 0.0
    pattern_leds: tuple[tuple[bool, ...], ...] = field(default_factory=_led_off)


def clamp_speed(speed: float) -> int:
    """Begrenzt einen Motor-Sollwert auf [-100, 100] und rundet auf eine Ganzzahl.

    >>> clamp_speed(50), clamp_speed(150), clamp_speed(-250), clamp_speed(49.6)
    (50, 100, -100, 50)
    >>> clamp_speed(float("nan"))
    Traceback (most recent call last):
    ...
    ValueError: speed muss endlich sein: nan
    """
    _require_finite(speed=speed)
    return int(round(max(-MAX_COMMAND, min(MAX_COMMAND, speed))))


def drive(state: RobotState, speed: float) -> RobotState:
    """Beide Räder gleich schnell: geradeaus vorwärts (+) bzw. rückwärts (−).

    >>> s = drive(RobotState(Pose(0, 0, 0)), 120)
    >>> s.left_command, s.right_command
    (100, 100)
    """
    command = clamp_speed(speed)
    return replace(state, left_command=command, right_command=command)


def turn(state: RobotState, speed: float, profile: RobotProfile) -> RobotState:
    """Drehung an Ort; Drehsinn gemäss Profil (V4.1: ``turn(+)`` im Uhrzeigersinn).

    Im Uhrzeigersinn heisst: linkes Rad vorwärts, rechtes Rad rückwärts.

    >>> from robiemu.model.profiles import ROBI_V4_1
    >>> s = turn(RobotState(Pose(0, 0, 0)), 30, ROBI_V4_1)
    >>> s.left_command, s.right_command
    (30, -30)
    >>> s = turn(RobotState(Pose(0, 0, 0)), 30, replace(ROBI_V4_1, turn_positive_clockwise=False))
    >>> s.left_command, s.right_command
    (-30, 30)
    """
    command = clamp_speed(speed)
    sign = 1 if profile.turn_positive_clockwise else -1
    return replace(state, left_command=sign * command, right_command=-sign * command)


def set_left_speed(state: RobotState, speed: float) -> RobotState:
    """Setzt nur den linken Motor.

    >>> set_left_speed(RobotState(Pose(0, 0, 0)), -5).left_command
    -5
    """
    return replace(state, left_command=clamp_speed(speed))


def set_right_speed(state: RobotState, speed: float) -> RobotState:
    """Setzt nur den rechten Motor.

    >>> set_right_speed(RobotState(Pose(0, 0, 0)), 101).right_command
    100
    """
    return replace(state, right_command=clamp_speed(speed))


def stop(state: RobotState) -> RobotState:
    """Stoppt beide Motoren.

    >>> s = stop(drive(RobotState(Pose(0, 0, 0)), 40))
    >>> s.left_command, s.right_command
    (0, 0)
    """
    return replace(state, left_command=0, right_command=0)


def check_led_position(row: int, col: int) -> None:
    """Prüft eine LED-Position: echte Ganzzahlen (kein ``bool``), Zeile 0–3, Spalte 0–2 (F-22).

    >>> check_led_position(3, 2)
    >>> check_led_position(True, 0)
    Traceback (most recent call last):
    ...
    ValueError: LED-Index muss eine Ganzzahl sein: True
    >>> check_led_position(1.0, 0)
    Traceback (most recent call last):
    ...
    ValueError: LED-Index muss eine Ganzzahl sein: 1.0
    >>> check_led_position(4, 0)
    Traceback (most recent call last):
    ...
    ValueError: LED-Position ausserhalb von 4x3: (4, 0)
    """
    for index in (row, col):
        if isinstance(index, bool) or not isinstance(index, int):
            raise ValueError(f"LED-Index muss eine Ganzzahl sein: {index!r}")
    if not (0 <= row < LED_ROWS and 0 <= col < LED_COLS):
        raise ValueError(f"LED-Position ausserhalb von {LED_ROWS}x{LED_COLS}: ({row}, {col})")


def set_pattern_led(state: RobotState, row: int, col: int, on: bool) -> RobotState:
    """Schaltet eine Pattern-LED (Zeile 0–3, Spalte 0–2); ``on`` muss ``bool`` sein (F-22).

    Die Umwandlung externer Parameter (z. B. ``"True"`` oder ``1``) erfolgt im Controller.

    >>> set_pattern_led(RobotState(Pose(0, 0, 0)), 1, 2, True).pattern_leds[1]
    (False, False, True)
    >>> set_pattern_led(RobotState(Pose(0, 0, 0)), 4, 0, True)
    Traceback (most recent call last):
    ...
    ValueError: LED-Position ausserhalb von 4x3: (4, 0)
    >>> set_pattern_led(RobotState(Pose(0, 0, 0)), 0, 0, "nein")
    Traceback (most recent call last):
    ...
    ValueError: LED-Zustand muss bool sein: 'nein'
    """
    check_led_position(row, col)
    if not isinstance(on, bool):
        raise ValueError(f"LED-Zustand muss bool sein: {on!r}")
    leds = tuple(
        tuple(on if (r, c) == (row, col) else value for c, value in enumerate(line))
        for r, line in enumerate(state.pattern_leds)
    )
    return replace(state, pattern_leds=leds)
