"""Regressionstests für den zustandsabhängigen Sensor-Cache der Simulation-Fassade (M8.1, Prompt 029).

Gezählt werden die tatsächlichen Aufrufe von ``sensors.sense`` (über den Namen,
den die Fassade verwendet). Jedes Ergebnis wird zusätzlich mit einer direkten,
ungecachten Berechnung verglichen.
"""

from __future__ import annotations

import dataclasses
import math
import random

import pytest

from robiemu.model import simulation as simulation_module
from robiemu.model.environment import Arena, FloorMarking, Obstacle, Scene, example_scene
from robiemu.model.geometry import Circle, Pose, Vec2, rectangle
from robiemu.model.sensors import sense
from robiemu.model.simulation import Simulation


@pytest.fixture
def sense_calls(monkeypatch) -> list[int]:
    """Zählt die Aufrufe von ``sense`` durch die Fassade."""
    calls: list[int] = []

    def counting(state, profile, scene):
        calls.append(1)
        return sense(state, profile, scene)

    monkeypatch.setattr(simulation_module, "sense", counting)
    return calls


def uncached(sim: Simulation) -> list[int]:
    """Referenz: Sensorwerte direkt aus dem aktuellen Zustand, ohne Cache."""
    return [r.value for r in sense(sim.state, sim.profile, sim.scene)]


def wall_scene() -> Scene:
    """Robi 0.3 m vor einer Wand, Markierung links hinten."""
    return Scene(
        "wand", Arena(1.0, 1.0), Pose(0.3, 0.5, 0.0),
        (Obstacle("wand", rectangle(0.5, 0.0, 0.05, 1.0)),),
        (FloorMarking("fleck", Circle(Vec2(0.4, 0.5), 0.05), "#000000"),),
    )


# --------------------------------------------------------------------------- keine unnötige Neuberechnung


def test_repeated_queries_compute_once(sense_calls) -> None:
    sim = Simulation(example_scene())
    results = [sim.sensor_values() for _ in range(5)]
    assert len(sense_calls) == 1 and all(r == results[0] for r in results)
    assert sim.sensor_cache_stats == (4, 1)


def test_query_and_snapshot_share_one_computation(sense_calls) -> None:
    sim = Simulation(example_scene())
    values = sim.sensor_values()
    snap = sim.snapshot()
    assert len(sense_calls) == 1
    assert [r.value for r in snap.robot.sensors] == values == uncached(sim)
    sim.snapshot()
    sim.sensor_values()
    assert len(sense_calls) == 1


def test_motor_led_connection_commands_do_not_invalidate(sense_calls) -> None:
    sim = Simulation(example_scene())
    sim.sensor_values()
    sim.drive(50)
    sim.turn(-20)
    sim.set_left_speed(10)
    sim.set_right_speed(-10)
    sim.stop()
    sim.set_pattern_led(1, 2, True)
    sim.set_client_connected(True)
    sim.set_client_connected(False)
    sim.set_paused(True)
    sim.set_paused(False)
    assert sim.sensor_values() == uncached(sim)
    assert len(sense_calls) == 1


def test_time_advancing_with_unchanged_pose_does_not_invalidate(sense_calls) -> None:
    sim = Simulation(example_scene())
    sim.sensor_values()
    for _ in range(20):
        sim.step(0.01)                                         # Motoren aus: Pose bleibt, Zeit läuft
        assert sim.sensor_values() == uncached(sim)
    assert sim.time == pytest.approx(0.2) and len(sense_calls) == 1


def test_queries_during_pause_use_cache(sense_calls) -> None:
    sim = Simulation(example_scene())
    sim.drive(100)
    sim.set_paused(True)
    first = sim.sensor_values()
    for _ in range(10):
        sim.step(0.01)                                         # Pause: Pose und Zeit unverändert
        assert sim.sensor_values() == first == uncached(sim)
    assert len(sense_calls) == 1


def test_queries_while_mechanically_blocked(sense_calls) -> None:
    sim = Simulation(wall_scene())
    sim.drive(100)
    for _ in range(400):                                       # an die Wand fahren
        sim.step(0.01)
    blocked_pose = sim.state.pose
    sim.sensor_values()
    before = len(sense_calls)
    for _ in range(20):
        sim.step(0.01)
        assert sim.sensor_values() == uncached(sim)
    assert sim.state.pose == blocked_pose                      # Kollision liefert exakt dieselbe Pose
    assert len(sense_calls) == before
    assert sim.sensor_values()[2] < 100                        # Wand direkt voraus


# --------------------------------------------------------------------------- Invalidierung


def test_robot_motion_invalidates(sense_calls) -> None:
    sim = Simulation(example_scene())
    first = sim.sensor_values()
    sim.drive(100)
    sim.step(0.5)
    assert sim.sensor_values() == uncached(sim) != first
    assert len(sense_calls) == 2


@pytest.mark.parametrize("action", [
    lambda sim: sim.move_object("robot", 0.6, 0.9),
    lambda sim: sim.rotate_object("robot", math.pi / 2),
])
def test_manual_robot_move_and_rotate_invalidate(sense_calls, action) -> None:
    sim = Simulation(example_scene())
    first = sim.sensor_values()
    action(sim)
    assert sim.sensor_values() == uncached(sim) != first
    assert len(sense_calls) == 2


@pytest.mark.parametrize("action", [
    lambda sim: sim.remove_object("wand"),
    lambda sim: sim.move_object("wand", 0.45, 0.0),
    lambda sim: sim.rotate_object("wand", math.pi / 4),
])
def test_obstacle_changes_invalidate(sense_calls, action) -> None:
    sim = Simulation(wall_scene())
    first = sim.sensor_values()
    action(sim)
    assert sim.sensor_values() == uncached(sim) != first
    assert len(sense_calls) == 2


@pytest.mark.parametrize("action", [
    lambda sim: sim.move_object("fleck", 0.1, 0.1),
    lambda sim: sim.remove_object("fleck"),
])
def test_floor_marking_changes_invalidate(sense_calls, action) -> None:
    sim = Simulation(wall_scene())
    first = sim.sensor_values()
    assert first[:2] == [900, 900]                             # Bodensensoren auf dem schwarzen Fleck
    action(sim)
    assert sim.sensor_values() == uncached(sim)
    assert sim.sensor_values()[:2] == [100, 100]
    assert len(sense_calls) == 2


def test_reset_and_scene_change_invalidate(sense_calls) -> None:
    sim = Simulation(wall_scene())
    sim.remove_object("wand")
    moved = sim.sensor_values()
    sim.reset()                                                # Wand wieder da
    assert sim.sensor_values() == uncached(sim) != moved
    sim.load_scene(example_scene())
    assert sim.sensor_values() == uncached(sim)
    assert len(sense_calls) == 3


def test_equal_but_new_scene_object_recomputes(sense_calls) -> None:
    """Szenen werden über Identität erkannt: Ein neues, gleiches Objekt rechnet neu (sicher, nie veraltet)."""
    sim = Simulation(example_scene())
    sim.sensor_values()
    sim.load_scene(example_scene())
    sim.sensor_values()
    assert len(sense_calls) == 2


# --------------------------------------------------------------------------- Gleichwertigkeit und Unveränderlichkeit


def test_identical_results_with_and_without_cache_random_operations() -> None:
    """Zufällige Folge von Aktionen: Ergebnisse mit Cache = direkte Berechnung."""
    rng = random.Random(29)
    sim = Simulation(wall_scene())
    actions = [
        lambda: sim.step(rng.choice([0.0, 0.01, 0.05])),
        lambda: sim.drive(rng.uniform(-100, 100)),
        lambda: sim.turn(rng.uniform(-100, 100)),
        lambda: sim.stop(),
        lambda: sim.set_pattern_led(rng.randrange(4), rng.randrange(3), rng.random() < 0.5),
        lambda: sim.move_object("robot", rng.uniform(0.15, 0.85), rng.uniform(0.15, 0.85)),
        lambda: sim.rotate_object("robot", rng.uniform(-3, 3)),
        lambda: sim.move_object("wand", rng.uniform(0.4, 0.8), 0.0),
        lambda: sim.set_paused(rng.random() < 0.3),
        lambda: sim.reset(),
    ]
    for _ in range(600):
        rng.choice(actions)()
        if rng.random() < 0.5:
            assert sim.sensor_values() == uncached(sim)
        else:
            assert sim.snapshot().robot.sensors == sense(sim.state, sim.profile, sim.scene)
    hits, misses = sim.sensor_cache_stats
    assert hits > 0 and misses > 0


def test_existing_snapshots_stay_unchanged() -> None:
    sim = Simulation(example_scene())
    first = sim.snapshot()
    readings = first.robot.sensors
    values = sim.sensor_values()
    values[0] = -1                                             # zurückgegebene Liste ist eine Kopie
    sim.drive(100)
    sim.step(1.0)
    sim.remove_object("zylinder")
    second = sim.snapshot()
    assert first.robot.sensors is readings and first.robot.pose == example_scene().robot_start
    assert sim.sensor_values()[0] != -1 and second.robot.sensors != first.robot.sensors
    with pytest.raises(dataclasses.FrozenInstanceError):
        readings[0].value = 0                                  # type: ignore[misc]


def test_scene_built_from_lists_cannot_go_stale() -> None:
    """F-30 (Voraussetzung des Caches): Listen werden beim Erzeugen in Tupel umgewandelt."""
    obstacles = [Obstacle("wand", rectangle(0.5, 0.0, 0.05, 1.0))]
    vertices = [Vec2(0.7, 0.0), Vec2(0.75, 0.0), Vec2(0.75, 1.0)]
    scene = Scene("liste", Arena(1.0, 1.0), Pose(0.3, 0.5, 0.0), obstacles)
    sim = Simulation(scene)
    before = sim.sensor_values()
    snap = sim.snapshot()
    obstacles.clear()                                          # Veränderung von aussen
    vertices.append(Vec2(0.7, 1.0))
    assert sim.scene.obstacles and snap.scene.obstacles
    assert sim.sensor_values() == before == uncached(sim)


# --------------------------------------------------------------------------- Sensorprofil


def test_profile_is_part_of_cache_key(sense_calls) -> None:
    """Das Profil ist zur Laufzeit fest; würde es dennoch ersetzt, rechnet der Cache neu (Identität)."""
    from robiemu.model.characteristics import DistanceCharacteristic
    from robiemu.model.profiles import ROBI_V4_1

    sim = Simulation(wall_scene())
    first = sim.sensor_values()
    other = dataclasses.replace(ROBI_V4_1, distance_characteristic=DistanceCharacteristic(1.0, 500.0))
    sim._profile = other                                       # simulierter Profilwechsel
    assert sim.sensor_values() == uncached(sim) != first
    assert len(sense_calls) == 2


def test_profile_built_from_lists_cannot_go_stale() -> None:
    """Profil-Container werden beim Erzeugen in Tupel umgewandelt (wie F-30 für Szenen)."""
    from robiemu.model.characteristics import FloorCharacteristic
    from robiemu.model.profiles import ROBI_V4_1

    sensors, overrides = list(ROBI_V4_1.sensors), [("#000000", 950)]
    profile = dataclasses.replace(
        ROBI_V4_1, sensors=sensors, outline=list(ROBI_V4_1.outline),
        floor_characteristic=FloorCharacteristic(100, 900, 700, 400, overrides=overrides),
    )
    sim = Simulation(wall_scene(), profile)
    before = sim.sensor_values()
    sensors.clear()
    overrides[0] = ("#000000", 400)
    assert len(profile.sensors) == 10 and profile.floor_characteristic.overrides == (("#000000", 950),)
    assert sim.sensor_values() == before == uncached(sim)
    assert before[:2] == [950, 950]                            # Bodensensoren auf dem schwarzen Fleck
