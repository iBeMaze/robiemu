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
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from enum import Enum

from robiemu.model.geometry import Polygon, Pose, Vec2, contains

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
    """Wirft ``ValueError``, falls ein Wert nicht endlich ist.

    >>> _require_finite(a=1.0, b=-2.0)
    >>> _require_finite(a=float("nan"))
    Traceback (most recent call last):
    ...
    ValueError: a muss endlich sein: nan
    """
    for name, value in values.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"{name} muss endlich sein: {value}")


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

    def __post_init__(self) -> None:
        """Validiert alle Parameter (endlich, positiv, Sensorindizes 0..n-1, Kontur).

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
        """
        for name in ("wheel_base", "wheel_diameter", "max_wheel_speed"):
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


def set_pattern_led(state: RobotState, row: int, col: int, on: bool) -> RobotState:
    """Schaltet eine Pattern-LED (Zeile 0–3, Spalte 0–2).

    >>> set_pattern_led(RobotState(Pose(0, 0, 0)), 1, 2, True).pattern_leds[1]
    (False, False, True)
    >>> set_pattern_led(RobotState(Pose(0, 0, 0)), 4, 0, True)
    Traceback (most recent call last):
    ...
    ValueError: LED-Position ausserhalb von 4x3: (4, 0)
    """
    if not (0 <= row < LED_ROWS and 0 <= col < LED_COLS):
        raise ValueError(f"LED-Position ausserhalb von {LED_ROWS}x{LED_COLS}: ({row}, {col})")
    leds = tuple(
        tuple(on if (r, c) == (row, col) else value for c, value in enumerate(line))
        for r, line in enumerate(state.pattern_leds)
    )
    return replace(state, pattern_leds=leds)
