"""Unit-Tests für model.robot, model.profiles und model.kinematics (M3).

Die Erwartungswerte werden unabhängig von der Implementierung hergeleitet
(Kreisgeometrie über Mittelpunkt und Radius statt Sehnenformel).
"""

from __future__ import annotations

import math
import random
from dataclasses import replace

import pytest

from robiemu.model.geometry import Pose, Vec2
from robiemu.model.kinematics import (
    command_to_wheel_speed,
    encoder_count,
    encoder_counts,
    integrate_pose,
    sinc,
    step,
    wheel_rotation,
)
from robiemu.model.profiles import CALIBRATED_MAX_ANGULAR_SPEED, ROBI_V4_1
from robiemu.model.robot import (
    RobotState,
    SensorKind,
    clamp_speed,
    drive,
    set_left_speed,
    set_pattern_led,
    set_right_speed,
    stop,
    turn,
)

P = ROBI_V4_1
B = P.wheel_base
V_MAX = P.max_wheel_speed
ORIGIN = Pose(0.0, 0.0, 0.0)


def _run(state: RobotState, seconds: float, steps: int = 1) -> RobotState:
    for _ in range(steps):
        state = step(state, P, seconds / steps)
    return state


def _circle_reference(pose: Pose, v_left: float, v_right: float, t: float) -> Pose:
    """Unabhängige Referenz: Bewegung auf dem Kreis um den Momentanpol (ω ≠ 0)."""
    v, omega = (v_left + v_right) / 2, (v_right - v_left) / B
    radius = v / omega
    center = Vec2(pose.x - radius * math.sin(pose.heading), pose.y + radius * math.cos(pose.heading))
    heading = pose.heading + omega * t
    return Pose(center.x + radius * math.sin(heading), center.y - radius * math.cos(heading), heading)


def _assert_pose(actual: Pose, expected: Pose, tol: float = 1e-9) -> None:
    assert actual.x == pytest.approx(expected.x, abs=tol)
    assert actual.y == pytest.approx(expected.y, abs=tol)
    diff = math.remainder(actual.heading - expected.heading, math.tau)
    assert abs(diff) < tol, (actual.heading, expected.heading)


# --------------------------------------------------------------------------- Bewegungsarten


def test_standstill() -> None:
    state = _run(RobotState(Pose(0.3, 0.4, 1.0)), 5.0, steps=50)
    assert state.pose == Pose(0.3, 0.4, 1.0)
    assert encoder_counts(state, P) == (0, 0)


@pytest.mark.parametrize(("command", "sign"), [(100, 1), (40, 1), (-100, -1), (-25, -1)])
def test_straight_forward_and_backward(command: int, sign: int) -> None:
    heading = 0.7
    state = _run(drive(RobotState(Pose(1.0, 1.0, heading)), command), 3.0, steps=30)
    distance = command / 100 * V_MAX * 3.0
    _assert_pose(state.pose, Pose(1.0 + distance * math.cos(heading), 1.0 + distance * math.sin(heading), heading))
    left, right = encoder_counts(state, P)
    assert left == right and (left > 0) == (sign > 0)


@pytest.mark.parametrize("speed", [50, -50, 100, -10])
def test_turn_in_place_both_directions(speed: int) -> None:
    """turn(+) dreht im Uhrzeigersinn (Heading nimmt ab), Position bleibt."""
    state = _run(turn(RobotState(Pose(0.5, 0.5, 0.0)), speed, P), 1.5, steps=15)
    omega = -speed / 100 * P.max_angular_speed           # Uhrzeigersinn = negativ
    _assert_pose(state.pose, Pose(0.5, 0.5, omega * 1.5))
    left, right = encoder_counts(state, P)
    assert left == -right and (left > 0) == (speed > 0)    # turn(+): links vorwärts


def test_calibration_turn50_for_2250ms_is_quarter_turn() -> None:
    """MOT-11/PAR-07: NBA einparken (turn(50), 2250 ms) ergibt −90° (Uhrzeigersinn)."""
    state = _run(turn(RobotState(ORIGIN), 50, P), 2.25, steps=225)
    assert state.pose.heading == pytest.approx(-math.pi / 2, abs=1e-9)
    assert P.max_angular_speed == pytest.approx(CALIBRATED_MAX_ANGULAR_SPEED)


@pytest.mark.parametrize(("left", "right"), [(100, 30), (30, 100), (-60, -20), (80, -20), (5, 2)])
def test_curve_matches_circle_reference(left: int, right: int) -> None:
    start = Pose(0.2, -0.3, 0.4)
    state = set_right_speed(set_left_speed(RobotState(start), left), right)
    result = _run(state, 4.0, steps=40)
    _assert_pose(result.pose, _circle_reference(start, *(c / 100 * V_MAX for c in (left, right)), 4.0))


@pytest.mark.parametrize("side", ["left", "right"])
def test_single_driven_wheel_pivots_around_other_wheel(side: str) -> None:
    """Nur ein Rad dreht: Der Aufstandspunkt des stehenden Rades bleibt fest."""
    state = RobotState(Pose(1.0, 1.0, 0.3))
    state = set_left_speed(state, 60) if side == "left" else set_right_speed(state, 60)
    fixed_local = Vec2(0.0, -B / 2) if side == "left" else Vec2(0.0, B / 2)
    anchor = state.pose.to_world(fixed_local)
    for _ in range(200):
        state = step(state, P, 0.05)
        assert (state.pose.to_world(fixed_local) - anchor).length() < 1e-12
    left, right = encoder_counts(state, P)
    assert (left, right)[0 if side == "right" else 1] == 0


@pytest.mark.parametrize("delta", [1e-15, 1e-12, 1e-9, 1e-6, 1e-4 * B / 4, 2e-4 * B / 4, 1e-3])
def test_very_small_angular_speed_is_stable(delta: float) -> None:
    """Sehr kleine ω (auch um die Grenze der Reihenentwicklung): keine Division durch ω, stetig."""
    v_left, v_right, t = 0.08, 0.08 + delta, 2.0
    pose = integrate_pose(ORIGIN, v_left, v_right, B, t)
    assert all(math.isfinite(value) for value in (pose.x, pose.y, pose.heading))
    omega, v = delta / B, 0.08 + delta / 2
    # stabile Referenz: x = v/ω·sin(ωt), y = 2v/ω·sin²(ωt/2); für ω → 0: x = v·t, y = 0
    ref_x = v * t * (math.sin(omega * t) / (omega * t))
    ref_y = v * t * math.sin(omega * t / 2) ** 2 / (omega * t / 2)
    _assert_pose(pose, Pose(ref_x, ref_y, omega * t), tol=1e-12)


def test_sinc_is_continuous_at_series_limit() -> None:
    for x in (1e-4 * (1 - 1e-9), 1e-4, 1e-4 * (1 + 1e-9)):
        assert sinc(x) == pytest.approx(math.sin(x) / x, abs=1e-15)  # wenige ulp; Referenz rundet selbst


# --------------------------------------------------------------------------- Begrenzung, LEDs


@pytest.mark.parametrize(("raw", "expected"), [(0, 0), (100, 100), (101, 100), (1e9, 100), (-100, -100), (-101, -100)])
def test_speed_limit(raw: float, expected: int) -> None:
    assert clamp_speed(raw) == expected
    state = drive(RobotState(ORIGIN), raw)
    assert (state.left_command, state.right_command) == (expected, expected)


def test_limit_also_bounds_the_motion() -> None:
    fast = _run(drive(RobotState(ORIGIN), 1000), 1.0)
    assert fast.pose.x == pytest.approx(V_MAX)


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -float("inf"), "50", None])
def test_invalid_commands_are_rejected(bad) -> None:
    with pytest.raises(ValueError):
        drive(RobotState(ORIGIN), bad)


def test_stop_and_leds() -> None:
    state = stop(drive(RobotState(ORIGIN), 70))
    assert (state.left_command, state.right_command) == (0, 0)
    state = set_pattern_led(set_pattern_led(state, 0, 0, True), 3, 2, True)
    assert state.pattern_leds[0][0] and state.pattern_leds[3][2]
    assert sum(map(sum, state.pattern_leds)) == 2
    with pytest.raises(ValueError):
        set_pattern_led(state, 0, 3, True)


# --------------------------------------------------------------------------- Encoder


def test_encoder_after_one_wheel_revolution() -> None:
    circumference = math.pi * P.wheel_diameter
    state = _run(drive(RobotState(ORIGIN), 100), circumference / V_MAX)
    assert encoder_counts(state, P) == (528, 528)
    back = _run(drive(state, -100), 2 * circumference / V_MAX)
    assert encoder_counts(back, P) == (-528, -528)


def test_encoder_with_many_small_steps_loses_no_fractions() -> None:
    """10 000 Schritte für eine Umdrehung (je ~0.05 Schritte) ergeben exakt 528."""
    circumference = math.pi * P.wheel_diameter
    state = _run(drive(RobotState(ORIGIN), 100), circumference / V_MAX, steps=10_000)
    assert encoder_counts(state, P) == (528, 528)
    # Gegenprobe: Pro Schritt gerundete Zählung würde alles verlieren
    per_step = 528 / 10_000
    assert sum(int(per_step) for _ in range(10_000)) == 0


def test_encoder_fractions_accumulate_across_steps() -> None:
    tick_angle = 2 * math.pi / 528
    state = RobotState(ORIGIN)
    for _ in range(10):
        state = replace(state, left_wheel_angle=state.left_wheel_angle + 0.3 * tick_angle)
    assert encoder_counts(state, P)[0] == 3


def test_encoder_rounds_toward_zero() -> None:
    tick = 2 * math.pi / 528
    assert encoder_count(0.7 * tick, 528) == 0
    assert encoder_count(-0.7 * tick, 528) == 0
    assert encoder_count(-1.7 * tick, 528) == -1


# --------------------------------------------------------------------------- Zeitschritte


def test_one_large_step_equals_many_small_steps() -> None:
    rng = random.Random(20261205)
    for _ in range(300):
        start = RobotState(Pose(rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-math.pi, math.pi)))
        state = set_right_speed(set_left_speed(start, rng.randint(-100, 100)), rng.randint(-100, 100))
        total = rng.uniform(0.0, 10.0)
        big, small = _run(state, total), _run(state, total, steps=1000)
        _assert_pose(big.pose, small.pose, tol=1e-9)
        assert encoder_counts(big, P) == encoder_counts(small, P)


def test_step_composition_property() -> None:
    rng = random.Random(7)
    for _ in range(300):
        state = set_right_speed(set_left_speed(RobotState(ORIGIN), rng.randint(-100, 100)), rng.randint(-100, 100))
        a, b = rng.uniform(0, 3), rng.uniform(0, 3)
        _assert_pose(step(step(state, P, a), P, b).pose, step(state, P, a + b).pose, tol=1e-12)


def test_heading_stays_normalized_on_long_rotation() -> None:
    state = _run(turn(RobotState(ORIGIN), -100, P), 60.0, steps=600)
    assert -math.pi < state.pose.heading <= math.pi


@pytest.mark.parametrize("dt", [-0.001, float("nan"), float("inf"), -float("inf")])
def test_invalid_time_step_is_rejected(dt: float) -> None:
    with pytest.raises(ValueError, match="Zeitschritt"):
        step(drive(RobotState(ORIGIN), 10), P, dt)


def test_zero_time_step_changes_nothing() -> None:
    state = drive(RobotState(Pose(0.1, 0.2, 0.3)), 77)
    assert step(state, P, 0.0) == state


# --------------------------------------------------------------------------- Profil


def test_v41_profile_reference_values() -> None:
    assert len(P.sensors) == 10
    assert [s.kind for s in P.sensors[:2]] == [SensorKind.FLOOR] * 2
    assert all(s.kind is SensorKind.DISTANCE for s in P.sensors[2:])
    assert P.encoder_ticks_per_rev == 528
    assert P.turn_positive_clockwise is True
    assert P.max_angular_speed == pytest.approx(1.396, abs=1e-3)
    assert command_to_wheel_speed(100, P) == pytest.approx(1.396 * B / 2, rel=1e-3)


def test_v41_sensor_layout_matches_drawing() -> None:
    """Links (y > 0) gerade Indizes ab 2, rechts ungerade; Blickrichtungen wie DOC4 S. 5."""
    by_index = {s.index: s for s in P.sensors}
    for left, right in ((0, 1), (2, 3), (4, 5), (6, 7), (8, 9)):
        assert by_index[left].position.y > 0 > by_index[right].position.y
    assert by_index[2].direction == by_index[3].direction == 0.0
    assert by_index[6].direction == pytest.approx(math.pi / 2)
    assert by_index[8].direction == pytest.approx(math.pi)
    assert by_index[8].position.x < 0 < by_index[2].position.x


@pytest.mark.parametrize("change", [
    {"wheel_base": float("nan")}, {"wheel_base": -0.1}, {"wheel_diameter": float("inf")},
    {"max_wheel_speed": 0.0}, {"encoder_ticks_per_rev": 528.0}, {"encoder_ticks_per_rev": True},
    {"turn_positive_clockwise": 1}, {"outline": (Vec2(1, 1), Vec2(2, 1), Vec2(2, 2))},
])
def test_invalid_profiles_are_rejected(change: dict) -> None:
    with pytest.raises(ValueError):
        replace(P, **change)


def test_wheel_rotation_sign_follows_motion() -> None:
    assert wheel_rotation(0.1, 0.065, 1.0) > 0 > wheel_rotation(-0.1, 0.065, 1.0)


# --------------------------------------------------------------------------- Regression F-21


@pytest.mark.parametrize(("args", "message"), [
    ((float("nan"), 0.1, 0.14, 1.0), "v_left"),
    ((0.1, float("inf"), 0.14, 1.0), "v_right"),
    ((0.1, 0.1, 0.0, 1.0), "wheel_base"),
    ((0.1, 0.1, -0.14, 1.0), "wheel_base"),
    ((0.1, 0.1, float("nan"), 1.0), "wheel_base"),
    ((0.1, 0.1, 0.14, float("nan")), "Zeitschritt"),
])
def test_integrate_pose_validates_physical_inputs(args, message: str) -> None:
    """F-21: keine stillen NaN-Ergebnisse, kein ZeroDivisionError, kein negativer Radabstand."""
    with pytest.raises(ValueError, match=message):
        integrate_pose(ORIGIN, *args)


@pytest.mark.parametrize(("args", "message"), [
    ((float("nan"), 0.065, 1.0), "speed"),
    ((0.1, 0.0, 1.0), "wheel_diameter"),
    ((0.1, -0.065, 1.0), "wheel_diameter"),
    ((0.1, 0.065, -1.0), "Zeitschritt"),
])
def test_wheel_rotation_validates_physical_inputs(args, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        wheel_rotation(*args)


# --------------------------------------------------------------------------- Regression F-22


@pytest.mark.parametrize(("row", "col", "on", "message"), [
    (True, 0, True, "Ganzzahl"),            # bool als Index
    (0, False, True, "Ganzzahl"),
    (1.0, 0, True, "Ganzzahl"),             # float als Index
    ("1", 0, True, "Ganzzahl"),             # Text als Index
    (0, 0, "nein", "bool"),                 # Text als Zustand
    (0, 0, 1, "bool"),                      # Ganzzahl als Zustand (Umwandlung im Controller)
    (-1, 0, True, "ausserhalb"),
    (0, 3, True, "ausserhalb"),
])
def test_pattern_led_types_are_validated(row, col, on, message: str) -> None:
    """F-22: LED-Indizes echte Ganzzahlen (kein bool), Zustand echtes bool, Bereich 4x3."""
    with pytest.raises(ValueError, match=message):
        set_pattern_led(RobotState(ORIGIN), row, col, on)
