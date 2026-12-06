"""Unit-Tests für model.simulation (M6).

Erwartungswerte werden aus der Geometrie hergeleitet (Profilmasse, Wandkoordinaten),
nicht aus Simulationsausgaben.
"""

from __future__ import annotations

import copy
import math
import random
from dataclasses import replace

import pytest

from robiemu.model.environment import Arena, FloorMarking, Obstacle, Scene, example_scene
from robiemu.model.geometry import Pose, Vec2, rectangle, signed_distance
from robiemu.model.kinematics import encoder_counts
from robiemu.model.profiles import ROBI_V4_1
from robiemu.model.robot import RobotState
from robiemu.model.simulation import Simulation, Snapshot

P = ROBI_V4_1
V = P.max_wheel_speed
R = P.collision_radius
OFFSET = P.collision_center.x
FRONT = P.sensors[2].position.x                       # Sensoren 2/3 an der Front (0.12 m vor der Achse)
WALL_X = 1.0
CONTACT_X = WALL_X - OFFSET - R


def _scene(walls: bool = True) -> Scene:
    return Scene("wand", Arena(2.0, 1.0, walls), Pose(0.3, 0.5, 0.0),
                 (Obstacle("wand", rectangle(WALL_X, 0.0, 0.05, 1.0)),),
                 (FloorMarking("streifen", rectangle(0.6, 0.0, 0.1, 1.0)),))


def _run(sim: Simulation, seconds: float, dt: float = 0.01) -> None:
    for _ in range(round(seconds / dt)):
        sim.step(dt)


# --------------------------------------------------------------------------- Bewegung und Zeit


def test_multi_step_free_motion_known_result() -> None:
    sim = Simulation(_scene())
    sim.drive(100)
    _run(sim, 2.0)
    assert sim.state.pose.x == pytest.approx(0.3 + 2 * V, abs=1e-9)
    assert sim.state.pose.y == pytest.approx(0.5) and sim.state.pose.heading == pytest.approx(0.0)
    assert sim.time == pytest.approx(2.0)
    expected_ticks = int(2 * V / (P.wheel_diameter / 2) / (2 * math.pi) * 528)
    assert encoder_counts(sim.state, P) == (expected_ticks, expected_ticks)


def test_turn_in_place_known_result() -> None:
    sim = Simulation(_scene())
    sim.turn(50)
    _run(sim, 2.25)
    assert sim.state.pose.heading == pytest.approx(-math.pi / 2, abs=1e-9)   # Kalibrierung, Uhrzeigersinn
    assert (sim.state.pose.x, sim.state.pose.y) == pytest.approx((0.3, 0.5))


def test_collision_stops_robot_while_time_continues() -> None:
    sim = Simulation(_scene())
    sim.drive(100)
    _run(sim, 10.0)
    assert sim.state.pose.x == pytest.approx(CONTACT_X, abs=1e-6)
    assert sim.time == pytest.approx(10.0)                                   # Zeit läuft weiter
    assert (sim.state.left_command, sim.state.right_command) == (100, 100)   # Sollwerte bleiben
    blocked = sim.state
    _run(sim, 1.0)
    assert sim.state == blocked and sim.time == pytest.approx(11.0)


def test_sensor_values_before_during_and_after_motion() -> None:
    sim = Simulation(_scene())
    before = sim.sensor_values()
    assert before[2] == before[3] == round((WALL_X - (0.3 + FRONT)) * 1000)       # 580
    sim.drive(100)
    _run(sim, 1.0)
    during = sim.sensor_values()
    assert during[2] == round((WALL_X - (0.3 + V + FRONT)) * 1000)
    _run(sim, 10.0)
    after = sim.sensor_values()
    assert after[2] == round((WALL_X - (CONTACT_X + FRONT)) * 1000)               # 30 mm an der Wand
    assert before[2] > during[2] > after[2]


def test_floor_sensors_see_marking_while_driving_over_it() -> None:
    sim = Simulation(_scene())
    floor_x = P.sensors[0].position.x
    sim.move_object("robot", 0.65 - floor_x, 0.5)                                 # Bodensensoren über dem Streifen
    assert sim.sensor_values()[:2] == [700, 700]
    sim.move_object("robot", 0.75 - floor_x, 0.5)
    assert sim.sensor_values()[:2] == [100, 100]


def test_remove_obstacle_and_continue() -> None:
    sim = Simulation(_scene())
    sim.drive(100)
    _run(sim, 10.0)
    contact = sim.state.pose.x
    sim.remove_object("wand")
    _run(sim, 1.0)
    assert sim.state.pose.x == pytest.approx(contact + V, abs=1e-9)
    _run(sim, 30.0)                                                                # jetzt bis zur Ostwand
    assert sim.state.pose.x == pytest.approx(2.0 - OFFSET - R, abs=1e-6)


# --------------------------------------------------------------------------- Pause


def test_pause_freezes_pose_encoders_and_time() -> None:
    sim = Simulation(_scene())
    sim.drive(100)
    _run(sim, 1.0)
    frozen = (sim.state, sim.time)
    sim.set_paused(True)
    _run(sim, 3.0)
    assert (sim.state, sim.time) == frozen
    assert sim.sensor_values()[2] == round((WALL_X - (0.3 + V + FRONT)) * 1000)       # Abfrage in der Pause
    sim.set_paused(False)
    _run(sim, 1.0)
    assert sim.state.pose.x == pytest.approx(0.3 + 2 * V, abs=1e-9) and sim.time == pytest.approx(2.0)


def test_commands_sensors_and_scene_edits_work_during_pause() -> None:
    sim = Simulation(_scene())
    sim.set_paused(True)
    sim.turn(40)
    sim.set_pattern_led(0, 1, True)
    sim.remove_object("wand")
    assert (sim.state.left_command, sim.state.right_command) == (40, -40)
    assert sim.state.pattern_leds[0][1] is True
    assert sim.sensor_values()[2] == 1000                                          # Wand entfernt, Abfrage geht
    _run(sim, 1.0)
    assert sim.state.pose.heading == 0.0                                           # keine Bewegung in der Pause
    sim.set_paused(False)
    _run(sim, 1.0)
    assert sim.state.pose.heading == pytest.approx(-0.4 * P.max_angular_speed)


# --------------------------------------------------------------------------- Manuelle Positionierung


def test_manual_move_and_rotate_robot_keep_encoders() -> None:
    sim = Simulation(_scene())
    sim.drive(100)
    _run(sim, 1.0)
    angles = (sim.state.left_wheel_angle, sim.state.right_wheel_angle)
    sim.move_object("robot", 0.2, 0.3)
    sim.rotate_object("robot", math.pi / 3)
    assert sim.state.pose == Pose(0.2, 0.3, pytest.approx(math.pi / 3))
    assert (sim.state.left_wheel_angle, sim.state.right_wheel_angle) == angles
    assert sim.state.left_command == 100                                           # Sollwerte unverändert


def test_manual_move_of_scene_objects() -> None:
    sim = Simulation(_scene())
    sim.move_object("wand", 1.5, 0.5)
    sim.rotate_object("wand", math.pi / 2)
    shape = sim.scene.obstacles[0].shape
    assert min(v.x for v in shape.vertices) == pytest.approx(1.0, abs=1e-9)        # gedreht: 1.0 m breit
    assert sim.initial_scene.obstacles[0].shape == _scene().obstacles[0].shape


def test_robot_cannot_be_removed() -> None:
    sim = Simulation(_scene())
    with pytest.raises(ValueError, match="nicht entfernt"):
        sim.remove_object("robot")


# --------------------------------------------------------------------------- Reset, Szenenwechsel, Verbindung


def test_reset_restores_everything_except_connection_and_pause() -> None:
    sim = Simulation(_scene())
    sim.set_client_connected(True)
    sim.drive(100)
    sim.set_pattern_led(1, 1, True)
    _run(sim, 3.0)
    sim.remove_object("wand")
    sim.set_paused(True)
    sim.reset()
    assert sim.state == RobotState(_scene().robot_start)                           # Pose, Befehle, Encoder, LEDs
    assert sim.time == 0.0 and sim.scene == _scene()
    assert sim.client_connected is True and sim.paused is True


def test_load_scene_switches_and_resets() -> None:
    sim = Simulation(_scene())
    sim.set_client_connected(True)
    sim.drive(60)
    _run(sim, 1.0)
    sim.set_paused(True)
    other = example_scene()
    sim.load_scene(other)
    assert sim.scene == other and sim.initial_scene == other
    assert sim.state == RobotState(other.robot_start) and sim.time == 0.0
    assert sim.client_connected is True and sim.paused is True       # bleiben beim Szenenwechsel erhalten
    sim.set_paused(False)
    sim.remove_object("zylinder")
    sim.reset()
    assert sim.scene == other                                                      # Reset auf die neue Szene


def test_disconnect_stops_motors() -> None:
    sim = Simulation(_scene())
    sim.set_client_connected(True)
    sim.set_left_speed(70)
    sim.set_right_speed(-20)
    sim.set_client_connected(False)
    assert (sim.state.left_command, sim.state.right_command) == (0, 0)
    pose = sim.state.pose
    _run(sim, 1.0)
    assert sim.state.pose == pose


def test_connect_does_not_change_motors() -> None:
    sim = Simulation(_scene())
    sim.drive(30)
    sim.set_client_connected(True)
    assert sim.state.left_command == 30


# --------------------------------------------------------------------------- Snapshots


def test_earlier_snapshots_are_immutable() -> None:
    sim = Simulation(_scene())
    first = sim.snapshot()
    saved = copy.deepcopy(first)
    sim.drive(100)
    sim.set_pattern_led(0, 0, True)
    _run(sim, 2.0)
    sim.remove_object("wand")
    assert first == saved
    with pytest.raises(AttributeError):
        first.time = 5.0  # type: ignore[misc]


def test_snapshot_has_no_side_effects() -> None:
    sim = Simulation(_scene())
    sim.drive(50)
    _run(sim, 1.0)
    before = (sim.state, sim.time, sim.scene)
    a, b = sim.snapshot(), sim.snapshot()
    assert a == b and (sim.state, sim.time, sim.scene) == before


def test_snapshot_data_is_consistent() -> None:
    sim = Simulation(_scene())
    sim.drive(100)
    _run(sim, 3.7)
    snap: Snapshot = sim.snapshot()
    robot = snap.robot
    assert [r.value for r in robot.sensors] == sim.sensor_values()
    assert [r.index for r in robot.sensors] == list(range(10))
    assert robot.encoders == encoder_counts(sim.state, P)
    assert robot.pose == sim.state.pose and snap.time == sim.time
    assert robot.outline == tuple(sim.state.pose.to_world(v) for v in P.outline)
    assert robot.collision_center == sim.state.pose.to_world(P.collision_center)
    wall = sim.scene.obstacles[0].shape
    for r in robot.sensors[2:]:
        assert (r.ray_end - r.origin).length() <= 1.0 + 1e-12
        if r.hit is not None:
            assert (r.hit - r.origin).length() == pytest.approx(r.distance, abs=1e-12)   # geometrisch
            assert r.value == round(r.distance * 1000)
    front = robot.sensors[2]
    assert signed_distance(wall, front.hit) == pytest.approx(0.0, abs=1e-12)       # Treffer auf der Wand
    assert robot.sensors[0].color == "#ffffff" and robot.sensors[0].direction is None


def test_hit_points_are_not_derived_from_rounded_values() -> None:
    """Trefferpunkt liegt exakt auf der Wand, auch wenn der Wert gerundet ist."""
    sim = Simulation(_scene())
    sim.move_object("robot", 0.3 + 0.0004, 0.5)                                    # 0.4 mm → Rundung wirkt
    front = sim.snapshot().robot.sensors[2]
    assert front.distance == pytest.approx(WALL_X - (0.3004 + FRONT), abs=1e-12)
    assert front.value == round(front.distance * 1000) and front.value / 1000 != front.distance
    assert front.hit.x == pytest.approx(WALL_X, abs=1e-12)


# --------------------------------------------------------------------------- Ungültige Aktionen, Determinismus


@pytest.mark.parametrize("action", [
    lambda s: s.step(-0.01),
    lambda s: s.step(float("nan")),
    lambda s: s.drive(float("nan")),
    lambda s: s.turn(float("inf")),
    lambda s: s.set_pattern_led(4, 0, True),
    lambda s: s.move_object("fehlt", 0.5, 0.5),
    lambda s: s.move_object("robot", float("nan"), 0.5),
    lambda s: s.move_object("wand", 0.5, float("inf")),
    lambda s: s.rotate_object("fehlt", 1.0),
    lambda s: s.rotate_object("robot", float("nan")),
    lambda s: s.remove_object("robot"),
    lambda s: s.remove_object("fehlt"),
    lambda s: s.set_paused("ja"),
    lambda s: s.set_client_connected(1),
    lambda s: s.load_scene("keine Szene"),
])
def test_invalid_actions_leave_no_partial_changes(action) -> None:
    sim = Simulation(_scene())
    sim.drive(40)
    _run(sim, 0.5)
    sim.set_client_connected(True)
    before = (sim.snapshot(), sim.initial_scene, sim.state)
    with pytest.raises((ValueError, KeyError)):
        action(sim)
    assert (sim.snapshot(), sim.initial_scene, sim.state) == before


def test_deterministic_results_for_same_commands_and_steps() -> None:
    rng = random.Random(21)
    commands = [(rng.choice(["drive", "turn", "left", "right", "stop"]), rng.randint(-100, 100), rng.uniform(0.0, 0.05))
                for _ in range(400)]

    def run() -> Snapshot:
        sim = Simulation(example_scene())
        for name, speed, dt in commands:
            {"drive": sim.drive, "turn": sim.turn, "left": sim.set_left_speed, "right": sim.set_right_speed}.get(
                name, lambda _s: sim.stop())(speed)
            sim.step(dt)
        return sim.snapshot()

    assert run() == run()


def test_profile_and_default() -> None:
    assert Simulation(_scene()).profile is P
    custom = replace(P, name="anders")
    assert Simulation(_scene(), custom).profile.name == "anders"


def test_robot_start_pose_from_scene_and_walls_flag() -> None:
    sim = Simulation(_scene(walls=False))
    sim.turn(100)
    _run(sim, 1.0)
    assert sim.state.pose.x == 0.3 and not sim.snapshot().robot.overlapping
    assert Vec2(sim.state.pose.x, sim.state.pose.y) == Vec2(0.3, 0.5)
