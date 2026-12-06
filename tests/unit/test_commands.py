"""Unit-Tests der gemeinsamen Befehlsschicht (M7a) mit echter Simulation."""

from __future__ import annotations

import dataclasses
import math

import pytest

from robiemu.controller.commands import (
    Drive,
    GetSensorValues,
    SetLeftDriveSpeed,
    SetPatternLED,
    SetRightDriveSpeed,
    Stop,
    Turn,
    execute,
)
from robiemu.model.environment import example_scene
from robiemu.model.simulation import Simulation


@pytest.fixture()
def sim() -> Simulation:
    return Simulation(example_scene())


def _state(sim: Simulation):
    return sim.snapshot(), sim.state, sim.time, sim.scene


@pytest.mark.parametrize(("command", "left", "right"), [
    (Drive(60.0), 60, 60),
    (Drive(-100.0), -100, -100),
    (Drive(250.0), 100, 100),                 # Begrenzung im Model
    (Drive(49.6), 50, 50),                    # Rundung im Model
    (Turn(30.0), 30, -30),                    # turn(+) = Uhrzeigersinn
    (Turn(-30.0), -30, 30),
    (SetLeftDriveSpeed(-12.0), -12, 0),
    (SetRightDriveSpeed(15.0), 0, 15),
])
def test_motor_commands_change_motors_and_return_none(sim: Simulation, command, left: int, right: int) -> None:
    assert execute(command, sim) is None
    assert (sim.state.left_command, sim.state.right_command) == (left, right)


def test_stop(sim: Simulation) -> None:
    execute(Drive(80.0), sim)
    assert execute(Stop(), sim) is None
    assert (sim.state.left_command, sim.state.right_command) == (0, 0)


def test_set_pattern_led(sim: Simulation) -> None:
    assert execute(SetPatternLED(3, 2, True), sim) is None
    assert sim.state.pattern_leds[3][2] is True
    execute(SetPatternLED(3, 2, False), sim)
    assert sim.state.pattern_leds[3][2] is False


def test_get_sensor_values_returns_current_values_without_side_effects(sim: Simulation) -> None:
    before = _state(sim)
    values = execute(GetSensorValues(), sim)
    assert values == sim.sensor_values() and len(values) == 10 and all(type(v) is int for v in values)
    assert _state(sim) == before
    execute(Drive(100.0), sim)
    for _ in range(100):
        sim.step(0.01)
    assert execute(GetSensorValues(), sim) != values                # Werte folgen der Bewegung


@pytest.mark.parametrize("command", [
    Drive(math.nan), Turn(math.inf), SetLeftDriveSpeed(-math.inf), SetRightDriveSpeed(math.nan),
    SetPatternLED(4, 0, True), SetPatternLED(0, 3, True), SetPatternLED(True, 0, True),
    SetPatternLED(0, 0, 1), SetPatternLED(1.0, 0, True), SetPatternLED(0, 0, "True"),
])
def test_invalid_commands_leave_state_unchanged(sim: Simulation, command) -> None:
    execute(Drive(40.0), sim)
    sim.step(0.5)
    before = _state(sim)
    with pytest.raises(ValueError):
        execute(command, sim)
    assert _state(sim) == before


@pytest.mark.parametrize("command", ["drive 10", None, 42, object()])
def test_unknown_command_type_raises_type_error(sim: Simulation, command) -> None:
    before = _state(sim)
    with pytest.raises(TypeError):
        execute(command, sim)
    assert _state(sim) == before


def test_commands_are_immutable() -> None:
    command = Drive(10.0)
    with pytest.raises(dataclasses.FrozenInstanceError):
        command.speed = 20.0  # type: ignore[misc]
    assert Drive(10.0) == Drive(10.0) and hash(Drive(10.0)) == hash(Drive(10.0))


def test_commands_work_during_pause(sim: Simulation) -> None:
    sim.set_paused(True)
    execute(Drive(50.0), sim)
    sim.step(1.0)
    assert sim.state.left_command == 50 and sim.state.pose == example_scene().robot_start
