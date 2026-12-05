"""Kollision des Robi mit Hindernissen und Wänden (M4, ADR-11).

Modell und Regeln:

* Der Robi wird als Kreis angenähert: Mittelpunkt ``profile.collision_center``
  (lokal, Gehäusemitte), Radius ``profile.collision_radius`` (umschliesst
  Kontur und Räder). Weil der Mittelpunkt nicht auf der Achse liegt, bewegt er
  sich auch bei Drehung an Ort (auf einem Kreis um die Achse).
* Kollision heisst echte Überlappung: Eindringtiefe > EPS. Reine Berührung
  ist keine Kollision.
* Bodenmarkierungen sind keine Hindernisse: Geprüft werden nur die übergebenen
  Formen (z. B. ``obstacle_shapes(scene)``).
* Eine Bewegung ist zulässig, solange keine Eindringtiefe über ihr **Limit**
  wächst. Das Limit ist ``max(EPS, Eindringtiefe am Start)``. So kann sich der
  Robi aus einer Überlappung herausbewegen, die durch manuelle Bearbeitung
  entstanden ist (ENV-11); tiefer hinein geht es nicht.
* Bei einer Kollision wird die Bewegung am Kontaktpunkt gestoppt; die
  **Motor-Sollwerte bleiben erhalten**. Die Encoder zählen nur die
  tatsächlich ausgeführte Bewegung (ENC-03).

Verfahren gegen Tunneling (ENV-10):

* Bei konstanten Radgeschwindigkeiten bewegt sich der Kollisionsmittelpunkt
  exakt auf einem Kreisbogen bzw. einer Geraden. Zwischenposen liefert
  :func:`robiemu.model.kinematics.integrate_pose` für Teilzeiten.
* Die Bahn wird in gleichen Zeitabständen geprüft, sodass der Mittelpunkt
  zwischen zwei Prüfpunkten höchstens ``δ = min(MAX_SAMPLE_SPACING, r/2)``
  zurücklegt (:func:`sample_spacing`, F-24: auch für sehr kleine Radien gilt
  δ/2 < r).
  Um ein Hindernis zu durchqueren, müsste der Mittelpunkt es kreuzen; dabei
  liegt er an einem Prüfpunkt höchstens ``δ / 2 ≤ r / 4`` daneben,
  was viel kleiner als der Radius ist. Unentdeckt bleiben kann nur ein
  streifender Kontakt mit einer Eindringtiefe von höchstens
  ``r − √(r² − δ²/4) ≈ δ²/(8r)`` auf geraden Bahnen (V4.1: 4.54 µm) bzw.
  zusätzlich der Bogenhöhe ``δ²/(8ρ)`` auf gekrümmten Bahnen mit Bahnradius ρ
  (V4.1, Drehung an Ort, ρ = 0.04 m: insgesamt ≤ 17.04 µm). Herleitung und
  Gültigkeitsgrenzen: ``docs/collision_model.md``.
* Am ersten unzulässigen Prüfpunkt bestimmt eine Bisektion den letzten
  zulässigen Zeitpunkt. Sie halbiert so oft, bis der Mittelpunkt im
  verbleibenden Intervall höchstens ``CONTACT_TOLERANCE`` zurücklegt
  (:func:`bisection_steps`).
"""

from __future__ import annotations

import math
from collections.abc import Callable

from robiemu.model.environment import Scene, obstacle_shapes
from robiemu.model.geometry import EPS, Pose, Shape, Vec2, signed_distance
from robiemu.model.kinematics import integrate_pose, step, wheel_speeds
from robiemu.model.robot import RobotProfile, RobotState

MAX_SAMPLE_SPACING = 0.002
"""Obergrenze für den Weg des Kollisionsmittelpunkts zwischen zwei Prüfpunkten (m)."""
CONTACT_TOLERANCE = 1e-10
"""Genauigkeit des Kontaktpunkts entlang der Bahn (m); bestimmt die Zahl der Halbierungen."""


def collision_center(pose: Pose, profile: RobotProfile) -> Vec2:
    """Kollisionsmittelpunkt in Weltkoordinaten.

    >>> from robiemu.model.profiles import ROBI_V4_1
    >>> collision_center(Pose(1.0, 1.0, 0.0), ROBI_V4_1).rounded()
    Vec2(x=1.04, y=1.0)
    >>> collision_center(Pose(1.0, 1.0, math.pi / 2), ROBI_V4_1).rounded()
    Vec2(x=1.0, y=1.04)
    """
    return pose.to_world(profile.collision_center)


def penetration(shape: Shape, center: Vec2, radius: float) -> float:
    """Eindringtiefe des Kreises in eine Form (≤ 0: keine Überlappung, 0: Berührung).

    >>> from robiemu.model.geometry import rectangle
    >>> wall = rectangle(0.0, 0.0, 1.0, 0.1)
    >>> round(penetration(wall, Vec2(0.5, 0.15), 0.1), 9), round(penetration(wall, Vec2(0.5, 0.2), 0.1), 9)
    (0.05, 0.0)
    >>> round(penetration(wall, Vec2(0.5, 0.5), 0.1), 9)
    -0.3
    """
    return radius - signed_distance(shape, center)


def overlap_limits(shapes: tuple[Shape, ...], center: Vec2, radius: float) -> tuple[float, ...]:
    """Zulässige Eindringtiefe je Form: ``max(EPS, Eindringtiefe am Start)`` (ENV-11).

    >>> from robiemu.model.geometry import Circle
    >>> obstacle = Circle(Vec2(0.0, 0.0), 0.1)
    >>> overlap_limits((obstacle,), Vec2(1.0, 0.0), 0.1) == (EPS,)
    True
    >>> round(overlap_limits((obstacle,), Vec2(0.15, 0.0), 0.1)[0], 9)
    0.05
    """
    return tuple(max(EPS, penetration(shape, center, radius)) for shape in shapes)


def is_admissible(shapes: tuple[Shape, ...], center: Vec2, radius: float, limits: tuple[float, ...]) -> bool:
    """Prüft, ob an ``center`` keine Eindringtiefe ihr Limit überschreitet.

    >>> from robiemu.model.geometry import Circle
    >>> shapes = (Circle(Vec2(0.0, 0.0), 0.1),)
    >>> is_admissible(shapes, Vec2(0.2, 0.0), 0.1, (EPS,)), is_admissible(shapes, Vec2(0.19, 0.0), 0.1, (EPS,))
    (True, False)
    """
    return all(penetration(shape, center, radius) <= limit for shape, limit in zip(shapes, limits))


def center_path_speed(state: RobotState, profile: RobotProfile) -> float:
    """Bahngeschwindigkeit des Kollisionsmittelpunkts (m/s), konstant innerhalb eines Schritts.

    Starrkörper: Geschwindigkeit des lokalen Punkts (ox, oy) ist (v − ω·oy, ω·ox).

    >>> from robiemu.model.profiles import ROBI_V4_1
    >>> from robiemu.model.robot import drive, turn
    >>> center_path_speed(drive(RobotState(Pose(0, 0, 0)), 100), ROBI_V4_1) == ROBI_V4_1.max_wheel_speed
    True
    >>> s = turn(RobotState(Pose(0, 0, 0)), 100, ROBI_V4_1)
    >>> round(center_path_speed(s, ROBI_V4_1), 6) == round(ROBI_V4_1.max_angular_speed * 0.04, 6)
    True
    """
    v_left, v_right = wheel_speeds(state, profile)
    v, omega = (v_left + v_right) / 2, (v_right - v_left) / profile.wheel_base
    offset = profile.collision_center
    return math.hypot(v - omega * offset.y, omega * offset.x)


def sample_spacing(radius: float) -> float:
    """Prüfabstand für einen Kollisionsradius: min(MAX_SAMPLE_SPACING, r/2) (F-24).

    Ein Durchqueren ist ausgeschlossen, solange δ/2 < r gilt. Mit δ ≤ r/2
    bleibt eine Marge: Am nächsten Prüfpunkt beträgt die Eindringtiefe
    mindestens 3r/4.

    >>> sample_spacing(0.11), sample_spacing(0.001)
    (0.002, 0.0005)
    """
    return min(MAX_SAMPLE_SPACING, radius / 2)


def sample_count(path_length: float, spacing: float = MAX_SAMPLE_SPACING) -> int:
    """Anzahl gleichmässiger Prüfpunkte, sodass der Abstand höchstens ``spacing`` beträgt.

    >>> sample_count(0.0), sample_count(0.001), sample_count(0.002), sample_count(0.0021), sample_count(0.1)
    (1, 1, 1, 2, 50)
    """
    return max(1, math.ceil(path_length / spacing - 1e-12))


def bisection_steps(segment_length: float, tolerance: float = CONTACT_TOLERANCE) -> int:
    """Halbierungen, bis ein Bahnabschnitt der Länge ``segment_length`` ≤ ``tolerance`` ist.

    >>> bisection_steps(0.002), bisection_steps(0.001), bisection_steps(1e-10), bisection_steps(0.0)
    (25, 24, 0, 0)
    """
    if segment_length <= tolerance:
        return 0
    return math.ceil(math.log2(segment_length / tolerance))


def _first_blocked_index(admissible: Callable[[int], bool], count: int) -> int | None:
    """Erster Index 1..count, an dem ``admissible`` falsch ist (sonst ``None``).

    >>> _first_blocked_index(lambda k: k < 3, 5), _first_blocked_index(lambda k: True, 5)
    (3, None)
    """
    return next((k for k in range(1, count + 1) if not admissible(k)), None)


def _bisect(admissible: Callable[[float], bool], low: float, high: float, steps: int) -> float:
    """Letzter zulässiger Zeitpunkt zwischen ``low`` (zulässig) und ``high`` (unzulässig).

    >>> round(_bisect(lambda t: t <= 0.3, 0.0, 1.0, 40), 9)
    0.3
    """
    for _ in range(steps):
        middle = (low + high) / 2
        if admissible(middle):
            low = middle
        else:
            high = middle
    return low


def _center_at(state: RobotState, profile: RobotProfile, t: float) -> Vec2:
    """Kollisionsmittelpunkt nach ``t`` Sekunden Bewegung mit den aktuellen Sollwerten.

    >>> from robiemu.model.profiles import ROBI_V4_1 as P
    >>> from robiemu.model.robot import drive
    >>> _center_at(drive(RobotState(Pose(0.0, 0.0, 0.0)), 100), P, 1.0).x == 0.04 + P.max_wheel_speed
    True
    """
    v_left, v_right = wheel_speeds(state, profile)
    return collision_center(integrate_pose(state.pose, v_left, v_right, profile.wheel_base, t), profile)


def _admissible_at(
    state: RobotState, profile: RobotProfile, shapes: tuple[Shape, ...], limits: tuple[float, ...], t: float
) -> bool:
    """Ist die Pose nach ``t`` Sekunden zulässig (keine Eindringtiefe über ihrem Limit)?

    >>> from robiemu.model.geometry import rectangle
    >>> from robiemu.model.profiles import ROBI_V4_1 as P
    >>> from robiemu.model.robot import drive
    >>> s, wall = drive(RobotState(Pose(0.0, 0.0, 0.0)), 100), (rectangle(0.5, -1.0, 0.1, 2.0),)
    >>> _admissible_at(s, P, wall, (EPS,), 1.0), _admissible_at(s, P, wall, (EPS,), 4.0)
    (True, False)

    Nur den Endpunkt zu prüfen, genügt nicht: Nach 10 s läge der Kreis hinter
    der Wand (Tunneling). Deshalb prüft :func:`allowed_duration` die Bahn.

    >>> _admissible_at(s, P, wall, (EPS,), 10.0)
    True
    """
    return is_admissible(shapes, _center_at(state, profile, t), profile.collision_radius, limits)


def allowed_duration(state: RobotState, profile: RobotProfile, shapes: tuple[Shape, ...], dt: float) -> float:
    """Wie lange (≤ ``dt``) sich der Robi mit seinen Sollwerten kollisionsfrei bewegen kann.

    >>> from robiemu.model.geometry import rectangle
    >>> from robiemu.model.profiles import ROBI_V4_1 as P
    >>> from robiemu.model.robot import drive
    >>> wall = rectangle(0.5, -1.0, 0.1, 2.0)           # Wand bei x = 0.5
    >>> s = drive(RobotState(Pose(0.0, 0.0, 0.0)), 100)
    >>> t = allowed_duration(s, P, (wall,), 10.0)
    >>> gap = 0.5 - (0.04 + P.collision_radius)          # Weg bis zur Berührung
    >>> abs(t * P.max_wheel_speed - gap) < 1e-9
    True
    >>> allowed_duration(s, P, (), 10.0)
    10.0
    """
    if dt == 0:
        return 0.0
    limits = overlap_limits(shapes, _center_at(state, profile, 0.0), profile.collision_radius)
    path_length = center_path_speed(state, profile) * dt
    count = sample_count(path_length, sample_spacing(profile.collision_radius))
    blocked = _first_blocked_index(lambda k: _admissible_at(state, profile, shapes, limits, dt * k / count), count)
    if blocked is None:
        return dt
    return _bisect(
        lambda t: _admissible_at(state, profile, shapes, limits, t),
        dt * (blocked - 1) / count,
        dt * blocked / count,
        bisection_steps(path_length / count),
    )


def move(state: RobotState, profile: RobotProfile, shapes: tuple[Shape, ...], dt: float) -> RobotState:
    """Bewegt den Robi um bis zu ``dt`` Sekunden und stoppt an Hindernissen.

    Die Sollwerte bleiben erhalten; die Encoder zählen nur die ausgeführte Bewegung.

    >>> from robiemu.model.geometry import rectangle
    >>> from robiemu.model.profiles import ROBI_V4_1 as P
    >>> from robiemu.model.robot import drive
    >>> wall = (rectangle(0.5, -1.0, 0.1, 2.0),)
    >>> blocked = move(drive(RobotState(Pose(0.0, 0.0, 0.0)), 100), P, wall, 10.0)
    >>> blocked.left_command, round(blocked.pose.x, 6) == round(0.5 - 0.04 - P.collision_radius, 6)
    (100, True)
    >>> move(blocked, P, wall, 1.0) == blocked      # vollständig blockiert: nichts ändert sich
    True
    """
    return step(state, profile, allowed_duration(state, profile, shapes, dt))


def move_in_scene(state: RobotState, profile: RobotProfile, scene: Scene, dt: float) -> RobotState:
    """Wie :func:`move`, mit Hindernissen und Randwänden der Szene (ohne Markierungen).

    >>> from robiemu.model.environment import example_scene
    >>> from robiemu.model.profiles import ROBI_V4_1 as P
    >>> from robiemu.model.robot import drive
    >>> scene = example_scene()
    >>> s = move_in_scene(drive(RobotState(scene.robot_start), 100), P, scene, 60.0)
    >>> round(s.pose.x + 0.04 + P.collision_radius, 6) == scene.arena.width   # Ostwand berührt
    True
    """
    return move(state, profile, obstacle_shapes(scene), dt)


def overlaps(state: RobotState, profile: RobotProfile, shapes: tuple[Shape, ...]) -> bool:
    """Prüft, ob der Robi aktuell ein Hindernis überlappt (z. B. nach manueller Bearbeitung).

    >>> from robiemu.model.geometry import Circle
    >>> from robiemu.model.profiles import ROBI_V4_1 as P
    >>> overlaps(RobotState(Pose(0.0, 0.0, 0.0)), P, (Circle(Vec2(0.1, 0.0), 0.05),))
    True
    >>> overlaps(RobotState(Pose(0.0, 0.0, 0.0)), P, ())
    False
    """
    center = collision_center(state.pose, profile)
    return any(penetration(shape, center, profile.collision_radius) > EPS for shape in shapes)
