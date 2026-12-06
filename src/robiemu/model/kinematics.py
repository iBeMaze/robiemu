"""Kinematik des Differentialantriebs (M3).

* Motor-Sollwert [-100, 100] → Radgeschwindigkeit in m/s (linear, PAR-07).
* Bei konstanten Radgeschwindigkeiten innerhalb eines Schritts wird die Pose
  **analytisch** integriert (exakter Kreisbogen bzw. Gerade). Ein grosser
  Zeitschritt liefert dasselbe Ergebnis wie viele kleine.
* Geradeausfahrt und sehr kleine Winkelgeschwindigkeiten werden ohne
  Fallunterscheidung numerisch stabil behandelt: Die Sehnenlänge
  ``v·dt·sinc(ω·dt/2)`` nutzt für kleine Argumente eine Reihenentwicklung.
  Es gibt keine Division durch ω.
* Encoder: Der Radwinkel wird kontinuierlich aufsummiert. Erst bei der Abfrage
  wird in ganze Schritte umgerechnet, daher gehen keine Nachkommastellen
  verloren (ENC-01).
* Keine Kollision (M4) und keine Sensoren (M5).
"""

from __future__ import annotations

import math
from dataclasses import replace

from robiemu.model.geometry import Pose, normalize_angle
from robiemu.model.robot import MAX_COMMAND, RobotProfile, RobotState

_SINC_SERIES_LIMIT = 1e-4
_ENCODER_TOLERANCE = 1e-6
"""Schritte; gleicht Rundungsfehler beim Aufsummieren vieler kleiner Winkel aus."""


def command_to_wheel_speed(command: int, profile: RobotProfile) -> float:
    """Motor-Sollwert → Radgeschwindigkeit in m/s (linear skaliert).

    >>> from robiemu.model.profiles import ROBI_V4_1
    >>> command_to_wheel_speed(100, ROBI_V4_1) == ROBI_V4_1.max_wheel_speed
    True
    >>> command_to_wheel_speed(-50, ROBI_V4_1) == -ROBI_V4_1.max_wheel_speed / 2
    True
    >>> command_to_wheel_speed(0, ROBI_V4_1)
    0.0
    """
    return command / MAX_COMMAND * profile.max_wheel_speed


def wheel_speeds(state: RobotState, profile: RobotProfile) -> tuple[float, float]:
    """Aktuelle Radgeschwindigkeiten (links, rechts) in m/s.

    >>> from robiemu.model.profiles import ROBI_V4_1
    >>> from robiemu.model.robot import drive
    >>> v_l, v_r = wheel_speeds(drive(RobotState(Pose(0, 0, 0)), 100), ROBI_V4_1)
    >>> v_l == v_r == ROBI_V4_1.max_wheel_speed
    True
    """
    return (
        command_to_wheel_speed(state.left_command, profile),
        command_to_wheel_speed(state.right_command, profile),
    )


def sinc(x: float) -> float:
    """sin(x)/x, numerisch stabil (Reihenentwicklung für kleine ``x``, sinc(0) = 1).

    >>> sinc(0.0)
    1.0
    >>> round(sinc(math.pi / 2), 12) == round(2 / math.pi, 12)
    True
    >>> abs(sinc(1e-5) - math.sin(1e-5) / 1e-5) < 1e-15
    True
    """
    if abs(x) < _SINC_SERIES_LIMIT:
        return 1.0 - x * x / 6.0
    return math.sin(x) / x


def _check_finite(name: str, value: float) -> None:
    """Wert muss eine endliche Zahl sein (F-21).

    >>> _check_finite("v_left", 0.1)
    >>> _check_finite("v_left", float("nan"))
    Traceback (most recent call last):
    ...
    ValueError: v_left muss endlich sein: nan
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} muss endlich sein: {value}")


def _check_positive(name: str, value: float) -> None:
    """Wert muss endlich und > 0 sein (F-21).

    >>> _check_positive("wheel_base", 0.14)
    >>> _check_positive("wheel_base", 0.0)
    Traceback (most recent call last):
    ...
    ValueError: wheel_base muss positiv sein: 0.0
    """
    _check_finite(name, value)
    if value <= 0:
        raise ValueError(f"{name} muss positiv sein: {value}")


def check_time_step(dt: float) -> None:
    """Zeitschritt muss endlich und ≥ 0 sein.

    >>> check_time_step(0.0)
    >>> check_time_step(-0.01)
    Traceback (most recent call last):
    ...
    ValueError: Zeitschritt muss endlich und >= 0 sein: -0.01
    """
    if isinstance(dt, bool) or not isinstance(dt, (int, float)) or not math.isfinite(dt) or dt < 0:
        raise ValueError(f"Zeitschritt muss endlich und >= 0 sein: {dt}")


def integrate_pose(pose: Pose, v_left: float, v_right: float, wheel_base: float, dt: float) -> Pose:
    """Pose nach ``dt`` Sekunden bei konstanten Radgeschwindigkeiten (exakt).

    v = (v_l + v_r) / 2, ω = (v_r − v_l) / b. Der Robi bewegt sich auf einem
    Kreisbogen. Die Sehne hat die Länge v·dt·sinc(ω·dt/2) und zeigt in Richtung
    θ + ω·dt/2.

    Geradeaus, Drehung an Ort (gegen den Uhrzeigersinn) und Viertelkreis:

    >>> integrate_pose(Pose(0.0, 0.0, 0.0), 0.1, 0.1, 0.14, 2.0)
    Pose(x=0.2, y=0.0, heading=0.0)
    >>> p = integrate_pose(Pose(1.0, 1.0, 0.0), -0.07, 0.07, 0.14, math.pi / 2)
    >>> (p.x, p.y, round(p.heading, 12) == round(math.pi / 2, 12))
    (1.0, 1.0, True)
    >>> r, b = 0.5, 0.14
    >>> p = integrate_pose(Pose(0.0, 0.0, 0.0), 0.1 * (r - b / 2) / r, 0.1 * (r + b / 2) / r, b, math.pi / 2 * r / 0.1)
    >>> round(p.x, 9), round(p.y, 9), round(p.heading, 9) == round(math.pi / 2, 9)
    (0.5, 0.5, True)

    Ungültige physikalische Eingaben werden abgelehnt (F-21):

    >>> integrate_pose(Pose(0.0, 0.0, 0.0), float("nan"), 0.1, 0.14, 1.0)
    Traceback (most recent call last):
    ...
    ValueError: v_left muss endlich sein: nan
    >>> integrate_pose(Pose(0.0, 0.0, 0.0), 0.1, 0.1, -0.14, 1.0)
    Traceback (most recent call last):
    ...
    ValueError: wheel_base muss positiv sein: -0.14
    """
    check_time_step(dt)
    _check_finite("v_left", v_left)
    _check_finite("v_right", v_right)
    _check_positive("wheel_base", wheel_base)
    v = (v_left + v_right) / 2
    omega = (v_right - v_left) / wheel_base
    half_turn = omega * dt / 2
    chord = v * dt * sinc(half_turn)
    direction = pose.heading + half_turn
    return Pose(
        pose.x + chord * math.cos(direction),
        pose.y + chord * math.sin(direction),
        normalize_angle(pose.heading + omega * dt),
    )


def wheel_rotation(speed: float, wheel_diameter: float, dt: float) -> float:
    """Drehwinkel eines Rades (rad) bei Umfangsgeschwindigkeit ``speed`` während ``dt``.

    >>> round(wheel_rotation(math.pi * 0.065, 0.065, 1.0), 12) == round(2 * math.pi, 12)
    True
    >>> wheel_rotation(-0.1, 0.05, 0.5)
    -2.0
    >>> wheel_rotation(0.1, 0.0, 1.0)
    Traceback (most recent call last):
    ...
    ValueError: wheel_diameter muss positiv sein: 0.0
    """
    check_time_step(dt)
    _check_finite("speed", speed)
    _check_positive("wheel_diameter", wheel_diameter)
    return speed * dt / (wheel_diameter / 2)


def encoder_count(wheel_angle: float, ticks_per_rev: int) -> int:
    """Ganze Encoder-Schritte für einen kontinuierlichen Radwinkel (zur Null hin gerundet).

    Eine Toleranz von 1e-6 Schritten gleicht Summationsfehler aus.

    >>> encoder_count(2 * math.pi, 528), encoder_count(-2 * math.pi, 528)
    (528, -528)
    >>> encoder_count(2 * math.pi * 0.999, 528), encoder_count(-0.001, 528)
    (527, 0)
    """
    ticks = wheel_angle / (2 * math.pi) * ticks_per_rev
    return int(ticks + math.copysign(_ENCODER_TOLERANCE, ticks))


def encoder_counts(state: RobotState, profile: RobotProfile) -> tuple[int, int]:
    """Encoder-Stände (links, rechts) des Zustands.

    >>> from robiemu.model.profiles import ROBI_V4_1
    >>> encoder_counts(RobotState(Pose(0, 0, 0), left_wheel_angle=4 * math.pi), ROBI_V4_1)
    (1056, 0)
    """
    ticks = profile.encoder_ticks_per_rev
    return encoder_count(state.left_wheel_angle, ticks), encoder_count(state.right_wheel_angle, ticks)


def step(state: RobotState, profile: RobotProfile, dt: float) -> RobotState:
    """Bewegt den Robi um ``dt`` Sekunden (Pose und Radwinkel); ohne Kollision.

    >>> from robiemu.model.profiles import ROBI_V4_1
    >>> from robiemu.model.robot import drive
    >>> s = step(drive(RobotState(Pose(0.0, 0.0, 0.0)), 100), ROBI_V4_1, 1.0)
    >>> round(s.pose.x, 6) == round(ROBI_V4_1.max_wheel_speed, 6), s.pose.y, s.pose.heading
    (True, 0.0, 0.0)
    >>> step(s, ROBI_V4_1, 0.0) == s
    True
    """
    v_left, v_right = wheel_speeds(state, profile)
    return replace(
        state,
        pose=integrate_pose(state.pose, v_left, v_right, profile.wheel_base, dt),
        left_wheel_angle=state.left_wheel_angle + wheel_rotation(v_left, profile.wheel_diameter, dt),
        right_wheel_angle=state.right_wheel_angle + wheel_rotation(v_right, profile.wheel_diameter, dt),
    )
