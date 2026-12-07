"""Simulation (M6): zentrale Fassade des Models für beide Controller.

Die Klasse :class:`Simulation` hält den **einzigen veränderlichen Zustand** des
Models: aktuelle und ursprüngliche Szene, Profil, Roboterzustand,
Simulationszeit, Pause- und Verbindungsstatus. Alle Berechnungen delegiert sie
an die bestehenden reinen Funktionen (``robot``, ``kinematics``, ``collision``,
``sensors``, ``environment``).

Regeln:

* Die Zeit wird nur über ``step(dt)`` fortgeschrieben (keine Systemuhr, ADR-05).
  Sie läuft auch bei mechanischer Blockade weiter.
* Während einer Pause bleiben Pose, Encoder und Zeit unverändert. Befehle,
  Sensorabfragen und Szenenbearbeitung funktionieren weiterhin.
* Jede Aktion berechnet zuerst den neuen Zustand und übernimmt ihn erst danach.
  Ungültige Aktionen werfen eine Ausnahme und hinterlassen **keinen** teilweise
  veränderten Zustand.
* Die reservierte ID ``"robot"`` verschiebt (Achsmittelpunkt) bzw. dreht (um die
  Achse) den Robi; die Encoder bleiben dabei unverändert. Entfernen ist nicht
  erlaubt.
* ``reset``/``load_scene`` stellen Szene, Startpose, Befehle, Encoder, LEDs und
  Zeit wieder her. Der Verbindungs- und der Pause-Status bleiben erhalten.
* Der Pause-Status ist unabhängig vom Simulationszustand und wird
  **ausschliesslich** über :meth:`Simulation.set_paused` verändert, also bewusst
  durch den Benutzer (akzeptiert in Prompt 024).
* Beim Trennen des TCP-Clients werden die Motoren gestoppt.
* :meth:`Simulation.snapshot` liefert eine unveränderliche Momentaufnahme ohne
  Seiteneffekte; JSON, Port und Peer ergänzt der Controller.
* **Sensor-Cache (M8.1):** ``sensor_values`` und ``snapshot`` teilen sich die
  zuletzt berechneten Messungen. Der Schlüssel besteht genau aus den Eingaben
  von ``sensors.sense``: Pose (Gleichheit) und Szene (Identität, Szenen sind
  unveränderlich, F-30). Das Profil ist pro Simulation fest. Jede Änderung von
  Pose oder Szene (Bewegung, Verschieben, Drehen, Entfernen, Reset,
  Szenenwechsel) führt deshalb automatisch zur Neuberechnung. Motorbefehle,
  LEDs, Verbindung, Encoder, Pause und Zeit allein nicht. Der Cache ist kein
  fachlicher Zustand: Er ist nicht Teil von ``state``/``snapshot`` und ändert
  kein beobachtbares Ergebnis, nur die Rechenzeit.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from robiemu.model import robot as robot_commands
from robiemu.model.collision import collision_center, move_in_scene, overlaps
from robiemu.model.environment import ROBOT_ID, Scene, move_object, obstacle_shapes, remove_object, rotate_object
from robiemu.model.geometry import Pose, Vec2, finite_number, normalize_angle
from robiemu.model.kinematics import check_time_step, encoder_counts
from robiemu.model.profiles import ROBI_V4_1
from robiemu.model.robot import RobotProfile, RobotState
from robiemu.model.sensors import SensorReading, sense


@dataclass(frozen=True)
class RobotSnapshot:
    """Unveränderliche Momentaufnahme des Robi (Weltkoordinaten, SI).

    >>> snap = Simulation(_demo_scene()).snapshot().robot
    >>> snap.pose, snap.encoders, len(snap.sensors), len(snap.outline), len(snap.wheels)
    (Pose(x=0.3, y=0.5, heading=0.0), (0, 0), 10, 4, 2)
    """

    pose: Pose
    left_command: int
    right_command: int
    encoders: tuple[int, int]
    pattern_leds: tuple[tuple[bool, ...], ...]
    sensors: tuple[SensorReading, ...]
    outline: tuple[Vec2, ...]
    wheels: tuple[tuple[Vec2, ...], ...]
    collision_center: Vec2
    collision_radius: float
    overlapping: bool


@dataclass(frozen=True)
class Snapshot:
    """Unveränderliche Momentaufnahme der gesamten Simulation (Grundlage für architecture.md §3.3).

    >>> snap = Simulation(_demo_scene()).snapshot()
    >>> snap.time, snap.paused, snap.client_connected, snap.scene.name
    (0.0, False, False, 'demo')
    """

    time: float
    paused: bool
    client_connected: bool
    scene: Scene
    robot: RobotSnapshot


def _demo_scene() -> Scene:
    """Kleine Szene für die Doctests: Wand bei x = 1.0.

    >>> [o.id for o in _demo_scene().obstacles]
    ['wand']
    """
    from robiemu.model.environment import Arena, Obstacle
    from robiemu.model.geometry import rectangle

    return Scene("demo", Arena(2.0, 1.0), Pose(0.3, 0.5, 0.0), (Obstacle("wand", rectangle(1.0, 0.0, 0.05, 1.0)),))


def _robot_snapshot(
    state: RobotState, profile: RobotProfile, scene: Scene, sensors: tuple[SensorReading, ...]
) -> RobotSnapshot:
    """Baut die Momentaufnahme des Robi aus bereits berechneten Sensormessungen.

    >>> state = RobotState(Pose(0.3, 0.5, 0.0))
    >>> s = _robot_snapshot(state, ROBI_V4_1, _demo_scene(), sense(state, ROBI_V4_1, _demo_scene()))
    >>> s.collision_center.rounded(), round(s.collision_radius, 4), s.overlapping, len(s.sensors)
    (Vec2(x=0.34, y=0.5), 0.1102, False, 10)
    >>> _robot_snapshot(RobotState(Pose(0.0, 0.0, 0.0)), ROBI_V4_1, _demo_scene(), ()).overlapping   # Ecke: Randwände
    True
    """
    pose = state.pose
    return RobotSnapshot(
        pose=pose,
        left_command=state.left_command,
        right_command=state.right_command,
        encoders=encoder_counts(state, profile),
        pattern_leds=state.pattern_leds,
        sensors=sensors,
        outline=tuple(pose.to_world(v) for v in profile.outline),
        wheels=tuple(tuple(pose.to_world(v) for v in wheel) for wheel in profile.wheel_outlines()),
        collision_center=collision_center(pose, profile),
        collision_radius=profile.collision_radius,
        overlapping=overlaps(state, profile, obstacle_shapes(scene)),
    )


class Simulation:
    """Zentrale Fassade des Models (architecture.md §3.1).

    >>> sim = Simulation(_demo_scene())
    >>> sim.drive(100)
    >>> sim.step(1.0)
    >>> round(sim.state.pose.x, 4), sim.time
    (0.3977, 1.0)
    """

    def __init__(self, scene: Scene, profile: RobotProfile = ROBI_V4_1) -> None:
        """Startet mit ``scene`` im Ausgangszustand (Zeit 0, nicht pausiert, nicht verbunden).

        >>> Simulation(_demo_scene()).state.pose
        Pose(x=0.3, y=0.5, heading=0.0)
        """
        self._profile = profile
        self._initial_scene = scene
        self._scene = scene
        self._state = RobotState(scene.robot_start)
        self._time = 0.0
        self._paused = False
        self._client_connected = False
        self._sensor_cache: tuple[Pose, Scene, RobotProfile, tuple[SensorReading, ...]] | None = None
        self._sensor_hits = 0
        self._sensor_misses = 0

    # ------------------------------------------------------------------ Lesezugriff

    @property
    def scene(self) -> Scene:
        """Aktuelle Szene.

        >>> Simulation(_demo_scene()).scene.name
        'demo'
        """
        return self._scene

    @property
    def initial_scene(self) -> Scene:
        """Szene, die ``reset`` wiederherstellt.

        >>> sim = Simulation(_demo_scene()); sim.remove_object("wand")
        >>> len(sim.scene.obstacles), len(sim.initial_scene.obstacles)
        (0, 1)
        """
        return self._initial_scene

    @property
    def profile(self) -> RobotProfile:
        """Roboterprofil.

        >>> Simulation(_demo_scene()).profile.name
        'Robi V4.1 (Python)'
        """
        return self._profile

    @property
    def state(self) -> RobotState:
        """Aktueller (unveränderlicher) Roboterzustand.

        >>> Simulation(_demo_scene()).state.left_command
        0
        """
        return self._state

    @property
    def time(self) -> float:
        """Simulationszeit in s (nur über ``step`` fortgeschrieben).

        >>> Simulation(_demo_scene()).time
        0.0
        """
        return self._time

    @property
    def paused(self) -> bool:
        """Pause-Status.

        >>> Simulation(_demo_scene()).paused
        False
        """
        return self._paused

    @property
    def client_connected(self) -> bool:
        """Ist ein TCP-Client verbunden?

        >>> Simulation(_demo_scene()).client_connected
        False
        """
        return self._client_connected

    # ------------------------------------------------------------------ Zeit

    def step(self, dt: float) -> None:
        """Schreibt die Simulation um ``dt`` Sekunden fort (mit Kollision); in der Pause ohne Wirkung.

        >>> sim = Simulation(_demo_scene()); sim.drive(100); sim.step(20.0)
        >>> round(sim.state.pose.x + 0.04 + sim.profile.collision_radius, 6), sim.time   # Kontakt (± EPS)
        (1.0, 20.0)
        >>> sim.step(-1.0)
        Traceback (most recent call last):
        ...
        ValueError: Zeitschritt muss endlich und >= 0 sein: -1.0
        """
        check_time_step(dt)
        if self._paused:
            return
        new_state = move_in_scene(self._state, self._profile, self._scene, dt)
        self._state = new_state
        self._time += dt

    # ------------------------------------------------------------------ Befehle

    def drive(self, speed: float) -> None:
        """Beide Motoren gleich (``RobiAPI.drive``).

        >>> sim = Simulation(_demo_scene()); sim.drive(150); sim.state.left_command
        100
        """
        self._state = robot_commands.drive(self._state, speed)

    def turn(self, speed: float) -> None:
        """Drehen an Ort gemäss Profil (``RobiAPI.turn``).

        >>> sim = Simulation(_demo_scene()); sim.turn(30)
        >>> sim.state.left_command, sim.state.right_command
        (30, -30)
        """
        self._state = robot_commands.turn(self._state, speed, self._profile)

    def set_left_speed(self, speed: float) -> None:
        """Linker Motor (``RobiAPI.setLeftDriveSpeed``).

        >>> sim = Simulation(_demo_scene()); sim.set_left_speed(-5); sim.state.left_command
        -5
        """
        self._state = robot_commands.set_left_speed(self._state, speed)

    def set_right_speed(self, speed: float) -> None:
        """Rechter Motor (``RobiAPI.setRightDriveSpeed``).

        >>> sim = Simulation(_demo_scene()); sim.set_right_speed(7); sim.state.right_command
        7
        """
        self._state = robot_commands.set_right_speed(self._state, speed)

    def stop(self) -> None:
        """Beide Motoren aus (``RobiAPI.stop``).

        >>> sim = Simulation(_demo_scene()); sim.drive(50); sim.stop()
        >>> sim.state.left_command, sim.state.right_command
        (0, 0)
        """
        self._state = robot_commands.stop(self._state)

    def set_pattern_led(self, row: int, col: int, on: bool) -> None:
        """Pattern-LED schalten (``RobiAPI.setPatternLED``).

        >>> sim = Simulation(_demo_scene()); sim.set_pattern_led(3, 2, True); sim.state.pattern_leds[3]
        (False, False, True)
        """
        self._state = robot_commands.set_pattern_led(self._state, row, col, on)

    def sensor_values(self) -> list[int]:
        """Aktuelle Sensorwerte nach Index (``getDistSensorValues``), ohne Seiteneffekte.

        >>> Simulation(_demo_scene()).sensor_values()[2]
        580
        """
        return [reading.value for reading in self._sensor_readings()]

    def _sensor_readings(self) -> tuple[SensorReading, ...]:
        """Sensormessungen des aktuellen Zustands, bei gleicher Pose, Szene und Profil aus dem Cache.

        ``sense()`` hängt nur von Pose, Szene und Profil ab. Szene und Profil sind
        unveränderlich und werden über ihre Identität verglichen, die Pose über
        Gleichheit. Jede Änderung erzeugt neue Objekte und damit eine Neuberechnung.

        >>> sim = Simulation(_demo_scene())
        >>> first = sim._sensor_readings(); sim.drive(50); sim.set_pattern_led(0, 0, True)
        >>> sim._sensor_readings() is first, sim.sensor_cache_stats    # Befehl/LED: keine Neuberechnung
        (True, (1, 1))
        >>> sim.step(0.1); sim._sensor_readings() is first, sim.sensor_cache_stats   # neue Pose
        (False, (1, 2))
        """
        pose, scene, profile = self._state.pose, self._scene, self._profile
        cached = self._sensor_cache
        if cached is not None and cached[1] is scene and cached[2] is profile and cached[0] == pose:
            self._sensor_hits += 1
            return cached[3]
        readings = sense(self._state, profile, scene)
        self._sensor_cache = (pose, scene, profile, readings)
        self._sensor_misses += 1
        return readings

    @property
    def sensor_cache_stats(self) -> tuple[int, int]:
        """Treffer und Neuberechnungen des Sensor-Caches seit dem Start (Messung, kein fachlicher Zustand).

        >>> sim = Simulation(_demo_scene())
        >>> values, snap = sim.sensor_values(), sim.snapshot()     # Snapshot nutzt die Messung der Abfrage
        >>> sim.sensor_cache_stats
        (1, 1)
        """
        return self._sensor_hits, self._sensor_misses

    # ------------------------------------------------------------------ Szene

    def move_object(self, object_id: str, x: float, y: float) -> None:
        """Verschiebt ein Objekt (Bezugspunkt) bzw. den Robi (Achsmittelpunkt); Encoder bleiben.

        >>> sim = Simulation(_demo_scene()); sim.move_object("robot", 0.5, 0.25)
        >>> sim.state.pose, sim.state.left_wheel_angle
        (Pose(x=0.5, y=0.25, heading=0.0), 0.0)

        F-29: ``bool`` und numerische Texte sind keine Koordinaten; der Zustand bleibt unverändert.

        >>> for args in ((True, 0.5), (0.5, "0.5")):
        ...     try:
        ...         sim.move_object("robot", *args)
        ...     except ValueError as exc:
        ...         print(exc)
        x muss eine Zahl sein, erhalten bool: True
        y muss eine Zahl sein, erhalten str: '0.5'
        >>> sim.state.pose
        Pose(x=0.5, y=0.25, heading=0.0)
        """
        position = Vec2(finite_number(x, "x"), finite_number(y, "y"))      # F-29: kein bool, kein Text
        if object_id == ROBOT_ID:
            pose = self._state.pose
            self._state = replace(self._state, pose=Pose(position.x, position.y, pose.heading))
        else:
            self._scene = move_object(self._scene, object_id, position)

    def rotate_object(self, object_id: str, angle: float) -> None:
        """Dreht ein Objekt (um seinen Bezugspunkt) bzw. den Robi (um die Achse) relativ um ``angle``.

        >>> import math
        >>> sim = Simulation(_demo_scene()); sim.rotate_object("robot", math.pi / 2)
        >>> round(sim.state.pose.heading, 9) == round(math.pi / 2, 9), sim.state.pose.x
        (True, 0.3)
        >>> try:
        ...     sim.rotate_object("robot", "1.0")          # F-29
        ... except ValueError as exc:
        ...     print(exc)
        Winkel muss eine Zahl sein, erhalten str: '1.0'
        """
        angle = finite_number(angle, "Winkel")                              # F-29
        if object_id == ROBOT_ID:
            pose = self._state.pose
            self._state = replace(self._state, pose=Pose(pose.x, pose.y, normalize_angle(pose.heading + angle)))
        else:
            self._scene = rotate_object(self._scene, object_id, angle)

    def remove_object(self, object_id: str) -> None:
        """Entfernt ein Hindernis oder eine Markierung; der Robi kann nicht entfernt werden.

        >>> sim = Simulation(_demo_scene()); sim.remove_object("robot")
        Traceback (most recent call last):
        ...
        ValueError: Der Robi kann nicht entfernt werden
        """
        if object_id == ROBOT_ID:
            raise ValueError("Der Robi kann nicht entfernt werden")
        self._scene = remove_object(self._scene, object_id)

    def load_scene(self, scene: Scene) -> None:
        """Lädt eine neue Szene und setzt alles darauf zurück (Verbindung, Pause bleiben).

        >>> sim = Simulation(_demo_scene()); sim.set_client_connected(True)
        >>> sim.load_scene(replace(_demo_scene(), name="neu"))
        >>> sim.scene.name, sim.initial_scene.name, sim.client_connected
        ('neu', 'neu', True)
        """
        if not isinstance(scene, Scene):
            raise ValueError("load_scene erwartet eine Scene")
        self._initial_scene = scene
        self.reset()

    def reset(self) -> None:
        """Stellt Ursprungsszene, Startpose, Befehle, Encoder, LEDs und Zeit wieder her.

        >>> sim = Simulation(_demo_scene()); sim.drive(100); sim.step(2.0); sim.remove_object("wand")
        >>> sim.reset()
        >>> sim.state == RobotState(sim.scene.robot_start), sim.time, len(sim.scene.obstacles)
        (True, 0.0, 1)
        """
        self._scene = self._initial_scene
        self._state = RobotState(self._initial_scene.robot_start)
        self._time = 0.0

    # ------------------------------------------------------------------ Status

    def set_paused(self, paused: bool) -> None:
        """Pausiert bzw. setzt fort.

        >>> sim = Simulation(_demo_scene()); sim.set_paused(True); sim.drive(100); sim.step(1.0)
        >>> sim.state.pose.x, sim.time
        (0.3, 0.0)
        """
        if not isinstance(paused, bool):
            raise ValueError(f"paused muss bool sein: {paused!r}")
        self._paused = paused

    def set_client_connected(self, connected: bool) -> None:
        """Setzt den TCP-Verbindungsstatus; beim Trennen werden die Motoren gestoppt.

        >>> sim = Simulation(_demo_scene()); sim.set_client_connected(True); sim.drive(80)
        >>> sim.set_client_connected(False)
        >>> sim.state.left_command, sim.client_connected
        (0, False)
        """
        if not isinstance(connected, bool):
            raise ValueError(f"connected muss bool sein: {connected!r}")
        if not connected:
            self._state = robot_commands.stop(self._state)
        self._client_connected = connected

    # ------------------------------------------------------------------ Momentaufnahme

    def snapshot(self) -> Snapshot:
        """Unveränderliche Momentaufnahme ohne Seiteneffekte.

        >>> sim = Simulation(_demo_scene()); first = sim.snapshot()
        >>> sim.drive(100); sim.step(1.0)
        >>> first.robot.pose.x, first.time, sim.snapshot().time
        (0.3, 0.0, 1.0)
        """
        return Snapshot(
            time=self._time,
            paused=self._paused,
            client_connected=self._client_connected,
            scene=self._scene,
            robot=_robot_snapshot(self._state, self._profile, self._scene, self._sensor_readings()),
        )
