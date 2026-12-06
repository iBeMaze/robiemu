"""Gemeinsame Befehlsschicht für TCP- und Web-Controller (M7a, ADR-06).

Die Commands sind reine, unveränderliche Datentypen. Die Validierung (Begrenzung
und Rundung der Geschwindigkeit, LED-Position und -Zustand) liegt ausschliesslich
im Model. :func:`execute` delegiert an die Simulation-Fassade. Ungültige Werte
führen dort zu ``ValueError``, ohne den Zustand zu verändern. Kein Netzwerk,
kein ``asyncio``, kein FastAPI.
"""

from __future__ import annotations

from dataclasses import dataclass

from robiemu.model.simulation import Simulation


@dataclass(frozen=True)
class Drive:
    """Beide Motoren gleich (``drive <speed>``).

    >>> Drive(50.0)
    Drive(speed=50.0)
    """

    speed: float


@dataclass(frozen=True)
class Turn:
    """Drehen an Ort (``turn <speed>``).

    >>> Turn(-20.0).speed
    -20.0
    """

    speed: float


@dataclass(frozen=True)
class SetLeftDriveSpeed:
    """Linker Motor (``setLeftDriveSpeed <speed>``).

    >>> SetLeftDriveSpeed(10.0).speed
    10.0
    """

    speed: float


@dataclass(frozen=True)
class SetRightDriveSpeed:
    """Rechter Motor (``setRightDriveSpeed <speed>``).

    >>> SetRightDriveSpeed(5.0).speed
    5.0
    """

    speed: float


@dataclass(frozen=True)
class Stop:
    """Beide Motoren aus (``stop``).

    >>> Stop()
    Stop()
    """


@dataclass(frozen=True)
class GetSensorValues:
    """Alle Sensorwerte abfragen (``getDistSensorValues``).

    >>> GetSensorValues()
    GetSensorValues()
    """


@dataclass(frozen=True)
class SetPatternLED:
    """Pattern-LED schalten (``setPatternLED <row> <col> <state>``); ``on`` ist bereits ``bool``.

    >>> SetPatternLED(1, 2, True)
    SetPatternLED(row=1, col=2, on=True)
    """

    row: int
    col: int
    on: bool


Command = Drive | Turn | SetLeftDriveSpeed | SetRightDriveSpeed | Stop | GetSensorValues | SetPatternLED
"""Alle Befehle der Robi-API, die das Model betreffen."""


def execute(command: Command, simulation: Simulation) -> list[int] | None:
    """Führt einen Command auf der Simulation aus.

    Motor- und LED-Befehle liefern ``None``, ``GetSensorValues`` die aktuellen
    Sensorwerte. Ungültige Werte führen zu ``ValueError`` ohne Zustandsänderung,
    ein unbekannter Typ zu ``TypeError``.

    >>> from robiemu.model.environment import example_scene
    >>> sim = Simulation(example_scene())
    >>> execute(Drive(55.0), sim), sim.state.left_command, sim.state.right_command
    (None, 55, 55)
    >>> execute(Turn(20.0), sim), (sim.state.left_command, sim.state.right_command)
    (None, (20, -20))
    >>> execute(SetLeftDriveSpeed(-7.0), sim), execute(SetRightDriveSpeed(3.0), sim), sim.state.left_command
    (None, None, -7)
    >>> execute(SetPatternLED(0, 1, True), sim), sim.state.pattern_leds[0]
    (None, (False, True, False))
    >>> execute(Stop(), sim), sim.state.left_command
    (None, 0)
    >>> execute(GetSensorValues(), sim)
    [100, 100, 1000, 1000, 983, 983, 690, 690, 260, 260]
    >>> execute("drive 10", sim)
    Traceback (most recent call last):
    ...
    TypeError: unbekannter Command: 'drive 10'
    """
    match command:
        case Drive(speed=speed):
            simulation.drive(speed)
        case Turn(speed=speed):
            simulation.turn(speed)
        case SetLeftDriveSpeed(speed=speed):
            simulation.set_left_speed(speed)
        case SetRightDriveSpeed(speed=speed):
            simulation.set_right_speed(speed)
        case Stop():
            simulation.stop()
        case GetSensorValues():
            return simulation.sensor_values()
        case SetPatternLED(row=row, col=col, on=on):
            simulation.set_pattern_led(row, col, on)
        case _:
            raise TypeError(f"unbekannter Command: {command!r}")
    return None
