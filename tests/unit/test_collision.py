"""Unit- und Grenzfalltests für model.collision (M4) sowie F-21/F-23."""

from __future__ import annotations

import math
import random
from dataclasses import replace

import pytest

from robiemu.model.collision import (
    MAX_SAMPLE_SPACING,
    allowed_duration,
    collision_center,
    move,
    move_in_scene,
    overlaps,
    penetration,
)
from robiemu.model.environment import Arena, FloorMarking, Obstacle, Scene
from robiemu.model.geometry import EPS, Circle, Pose, Vec2, max_distance, rectangle
from robiemu.model.kinematics import encoder_counts, integrate_pose, step, wheel_rotation, wheel_speeds
from robiemu.model.profiles import ROBI_V4_1
from robiemu.model.robot import RobotState, drive, set_left_speed, set_right_speed, stop, turn

P = ROBI_V4_1
R = P.collision_radius
OFFSET = P.collision_center.x            # Gehäusemitte vor der Achse
WALL_X = 0.5
WALL = (rectangle(WALL_X, -1.0, 0.1, 2.0),)
CONTACT_X = WALL_X - OFFSET - R          # Achsposition bei Berührung der Wand (Fahrt in +x)


def _max_penetration(state: RobotState, shapes) -> float:
    center = collision_center(state.pose, P)
    return max((penetration(s, center, R) for s in shapes), default=-math.inf)


def _run(state: RobotState, shapes, seconds: float, steps: int) -> RobotState:
    for _ in range(steps):
        state = move(state, P, shapes, seconds / steps)
    return state


# --------------------------------------------------------------------------- Profil (F-23)


def test_collision_circle_encloses_outline_and_wheels() -> None:
    points = P.outline + P.wheel_corners()
    assert max_distance(P.collision_center, points) <= R + EPS
    assert any(abs(max_distance(P.collision_center, (p,)) - R) < 1e-12 for p in points)  # eng anliegend
    assert max(abs(c.y) for c in P.wheel_corners()) > max(abs(v.y) for v in P.outline)  # Räder ragen hinaus


def test_collision_center_is_housing_center_not_axle() -> None:
    assert P.collision_center.x == pytest.approx(0.04) and P.collision_center.y == 0.0


@pytest.mark.parametrize("change", [
    {"collision_radius": 0.10},                                      # Kontur ja, Räder nein
    {"collision_radius": float("nan")},
    {"collision_center": Vec2(0.3, 0.0)},                            # verschoben
    {"collision_center": Vec2(float("inf"), 0.0)},
    {"wheel_width": 0.0},
])
def test_invalid_collision_profiles_are_rejected(change: dict) -> None:
    with pytest.raises(ValueError):
        replace(P, **change)


def test_radius_without_wheels_would_be_too_small() -> None:
    """Gegenprobe F-23: Nur die Kontur zu umschliessen reicht nicht."""
    outline_only = max_distance(P.collision_center, P.outline)
    assert outline_only < R
    with pytest.raises(ValueError, match="Räder"):
        replace(P, collision_radius=outline_only)


# --------------------------------------------------------------------------- Grundverhalten


def test_free_motion_equals_kinematics() -> None:
    rng = random.Random(4)
    for _ in range(200):
        state = set_right_speed(set_left_speed(RobotState(Pose(0.0, 0.0, rng.uniform(-3, 3))),
                                               rng.randint(-100, 100)), rng.randint(-100, 100))
        dt = rng.uniform(0, 5)
        assert move(state, P, (), dt) == step(state, P, dt)


def test_straight_into_wall_stops_at_contact() -> None:
    state = _run(drive(RobotState(Pose(0.0, 0.0, 0.0)), 100), WALL, 10.0, 1000)
    assert state.pose.x == pytest.approx(CONTACT_X, abs=1e-9)
    assert _max_penetration(state, WALL) <= EPS
    assert (state.left_command, state.right_command) == (100, 100)          # Sollwerte bleiben
    expected_ticks = int(wheel_rotation(CONTACT_X, P.wheel_diameter, 1.0) / (2 * math.pi) * 528)
    assert encoder_counts(state, P)[0] == pytest.approx(expected_ticks, abs=1)  # nur ausgeführte Strecke


def test_fully_blocked_changes_nothing_including_encoders() -> None:
    contact = _run(drive(RobotState(Pose(0.0, 0.0, 0.0)), 100), WALL, 10.0, 1)
    after = _run(contact, WALL, 5.0, 500)
    assert after == contact                                                   # Pose, Encoder, Sollwerte


def test_reversing_away_from_contact_is_possible() -> None:
    contact = _run(drive(RobotState(Pose(0.0, 0.0, 0.0)), 100), WALL, 10.0, 1)
    back = move(drive(contact, -100), P, WALL, 1.0)
    assert back.pose.x == pytest.approx(contact.pose.x - P.max_wheel_speed)


def test_turning_in_place_at_front_contact_is_possible() -> None:
    """Front an der Wand: Drehen bewegt den versetzten Mittelpunkt von der Wand weg."""
    contact = _run(drive(RobotState(Pose(0.0, 0.0, 0.0)), 100), WALL, 10.0, 1)
    turned = move(turn(contact, 100, P), P, WALL, 0.5)
    assert turned.pose.heading == pytest.approx(-P.max_angular_speed * 0.5)
    assert (turned.pose.x, turned.pose.y) == pytest.approx((contact.pose.x, contact.pose.y))


def test_turning_toward_side_wall_is_blocked_by_offset_center() -> None:
    """Wand seitlich, Robi parallel: Drehen schwenkt den versetzten Mittelpunkt zur Wand."""
    wall = (rectangle(-1.0, -1.0, 2.0, 1.0 - 0.01),)              # Oberkante bei y = -0.01
    start = RobotState(Pose(0.0, -0.01 + R, 0.0))                 # Mittelpunkt berührt genau
    assert _max_penetration(start, wall) == pytest.approx(0.0, abs=1e-12)
    turned = move(turn(start, 100, P), P, wall, 1.0)              # im Uhrzeigersinn: Front nach rechts/unten
    assert _max_penetration(turned, wall) <= EPS
    assert turned.pose.heading == pytest.approx(0.0, abs=1e-6)    # praktisch sofort blockiert
    away = move(turn(start, -100, P), P, wall, 1.0)               # Gegenrichtung: frei
    assert away.pose.heading == pytest.approx(P.max_angular_speed * 1.0)


def test_touching_is_not_collision() -> None:
    """Exakt berührend parallel zur Wand fahren ist erlaubt."""
    wall = (rectangle(-1.0, -1.0, 3.0, 0.5),)                     # Oberkante y = -0.5
    start = RobotState(Pose(0.0, -0.5 + R, 0.0))
    moved = move(drive(start, 100), P, wall, 2.0)
    assert moved.pose.x == pytest.approx(2 * P.max_wheel_speed)
    assert not overlaps(moved, P, wall)


def test_floor_markings_do_not_collide() -> None:
    scene = Scene("m", Arena(3.0, 2.0), Pose(0.5, 1.0, 0.0),
                  markings=(FloorMarking("streifen", rectangle(0.8, 0.0, 0.05, 2.0)),))
    moved = move_in_scene(drive(RobotState(scene.robot_start), 100), P, scene, 5.0)
    assert moved.pose.x == pytest.approx(0.5 + 5 * P.max_wheel_speed)


def test_obstacle_in_scene_collides() -> None:
    scene = Scene("o", Arena(3.0, 2.0), Pose(0.5, 1.0, 0.0),
                  obstacles=(Obstacle("block", rectangle(1.0, 0.0, 0.05, 2.0)),))
    moved = move_in_scene(drive(RobotState(scene.robot_start), 100), P, scene, 20.0)
    assert moved.pose.x == pytest.approx(1.0 - OFFSET - R, abs=1e-9)


# --------------------------------------------------------------------------- Tunneling (ENV-10)


@pytest.mark.parametrize("thickness", [0.05, 0.001, 1e-6])
@pytest.mark.parametrize("dt", [0.01, 1.0, 10.0, 100.0])
def test_thin_wall_is_never_skipped(thickness: float, dt: float) -> None:
    wall = (rectangle(WALL_X, -1.0, thickness, 2.0),)
    state = _run(drive(RobotState(Pose(0.0, 0.0, 0.0)), 100), wall, 30.0, max(1, int(30.0 / dt)))
    assert state.pose.x == pytest.approx(CONTACT_X, abs=1e-9)


def test_thin_circle_on_curved_path_is_never_skipped() -> None:
    """Dünner Pfosten auf der Kurvenbahn, ein einziger grosser Zeitschritt."""
    start = set_right_speed(set_left_speed(RobotState(Pose(0.0, 0.0, 0.0)), 100), 60)
    full = step(start, P, 20.0)                                       # ohne Hindernis
    probe_t = 7.0
    post = Circle(collision_center(step(start, P, probe_t).pose, P), 1e-4)
    stopped = move(start, P, (post,), 20.0)
    assert stopped != full
    assert _max_penetration(stopped, (post,)) <= EPS
    assert _max_penetration(stopped, (post,)) == pytest.approx(0.0, abs=1e-6)   # am Kontakt


def test_one_large_step_equals_many_small_steps_at_contact() -> None:
    rng = random.Random(9)
    for _ in range(10):
        start = set_right_speed(set_left_speed(RobotState(Pose(0.0, 0.0, rng.uniform(-0.5, 0.5))),
                                               rng.randint(60, 100)), rng.randint(60, 100))
        big = move(start, P, WALL, 20.0)
        small = _run(start, WALL, 20.0, 500)
        assert (big.pose.x, big.pose.y) == pytest.approx((small.pose.x, small.pose.y), abs=1e-6)
        assert _max_penetration(big, WALL) <= EPS


def test_sampling_spacing_bounds_center_motion() -> None:
    """Zwischen Prüfpunkten bewegt sich der Mittelpunkt höchstens MAX_SAMPLE_SPACING."""
    from robiemu.model.collision import center_path_speed, sample_count
    state = set_right_speed(set_left_speed(RobotState(Pose(0, 0, 0)), 100), -40)
    dt = 3.0
    length = center_path_speed(state, P) * dt
    count = sample_count(length)
    centers = [collision_center(integrate_pose(state.pose, *wheel_speeds(state, P), P.wheel_base, dt * k / count), P)
               for k in range(count + 1)]
    assert max((b - a).length() for a, b in zip(centers, centers[1:])) <= MAX_SAMPLE_SPACING + 1e-12


# --------------------------------------------------------------------------- Überlappung (ENV-11)


def test_escape_from_manual_overlap() -> None:
    """Robi wurde manuell ins Hindernis geschoben: tiefer geht nicht, heraus schon."""
    obstacle = (Circle(Vec2(0.15, 0.0), 0.05),)
    start = RobotState(Pose(0.0, 0.0, 0.0))                        # Mittelpunkt 0.04, Abstand 0.11 < R + 0.05
    depth = _max_penetration(start, obstacle)
    assert depth > 0.01 and overlaps(start, P, obstacle)
    deeper = move(drive(start, 100), P, obstacle, 1.0)
    assert deeper.pose == start.pose and encoder_counts(deeper, P) == (0, 0)
    out = _run(drive(start, -100), obstacle, 5.0, 50)
    assert not overlaps(out, P, obstacle)
    assert out.pose.x < 0


def test_overlap_never_increases_while_escaping() -> None:
    rng = random.Random(11)
    obstacle = (rectangle(0.1, -0.5, 0.3, 1.0),)
    for _ in range(100):
        state = RobotState(Pose(rng.uniform(-0.05, 0.1), rng.uniform(-0.1, 0.1), rng.uniform(-math.pi, math.pi)))
        state = set_right_speed(set_left_speed(state, rng.randint(-100, 100)), rng.randint(-100, 100))
        before = _max_penetration(state, obstacle)
        after = move(state, P, obstacle, rng.uniform(0.01, 2.0))
        assert _max_penetration(after, obstacle) <= max(before, EPS) + 1e-12


def test_encoders_count_only_executed_motion() -> None:
    start = drive(RobotState(Pose(CONTACT_X - 0.01, 0.0, 0.0)), 100)   # 1 cm bis zur Wand
    moved = move(start, P, WALL, 5.0)
    executed = moved.pose.x - start.pose.x
    assert executed == pytest.approx(0.01, abs=1e-9)
    assert moved.left_wheel_angle == pytest.approx(executed / (P.wheel_diameter / 2), rel=1e-9)


def test_stop_command_keeps_robot_at_rest() -> None:
    contact = _run(drive(RobotState(Pose(0.0, 0.0, 0.0)), 100), WALL, 10.0, 1)
    assert move(stop(contact), P, WALL, 3.0) == stop(contact)


def test_zero_and_negative_dt() -> None:
    state = drive(RobotState(Pose(0, 0, 0)), 50)
    assert allowed_duration(state, P, WALL, 0.0) == 0.0
    with pytest.raises(ValueError, match="Zeitschritt"):
        move(state, P, WALL, -0.1)


# --------------------------------------------------------------------------- Regression F-24


def _tiny_profile():
    """Mini-Robi mit Kollisionsradius < 1 mm (unter dem festen Prüfabstand von 2 mm)."""
    outline = (Vec2(-0.0002, -0.0002), Vec2(0.0002, -0.0002), Vec2(0.0002, 0.0002), Vec2(-0.0002, 0.0002))
    base = replace(P, outline=outline, wheel_base=0.0003, wheel_diameter=0.0001, wheel_width=0.00005,
                   max_wheel_speed=0.1, sensors=(), collision_center=Vec2(0.0, 0.0), collision_radius=1.0)
    return replace(base, collision_radius=max_distance(Vec2(0.0, 0.0), base.outline + base.wheel_corners()))


def test_small_radius_does_not_tunnel_through_thin_wall() -> None:
    """F-24: Mit festem 2-mm-Abstand sprang ein Robi mit r ≈ 0.28 mm durch eine 1-µm-Wand."""
    tiny = _tiny_profile()
    assert tiny.collision_radius < MAX_SAMPLE_SPACING / 2
    wall = (rectangle(0.001, -1.0, 1e-6, 2.0),)               # 1 mm vor dem Mittelpunkt
    moved = move(drive(RobotState(Pose(0.0, 0.0, 0.0)), 100), tiny, wall, 0.004 / 0.1)
    assert moved.pose.x == pytest.approx(0.001 - tiny.collision_radius, abs=1e-9)
    assert not overlaps(moved, tiny, wall)

