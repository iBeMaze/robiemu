"""Sensoren des Robi (M5): Distanzsensoren (ToF) und Bodensensoren.

* **Distanz:** Strahl ab Montagepunkt in Blickrichtung (Weltkoordinaten), ideales
  Strahlmodell ohne Rauschen. Hindernisse sind die Formen aus
  ``obstacle_shapes(scene)``, also Hindernisse und aktivierte Randwände.
  Bodenmarkierungen und der Robi selbst sind **keine** Hindernisse. Liegt der
  Sensorursprung in oder auf einem Hindernis, wird die Distanz 0 geliefert,
  nicht der Austrittspunkt. Die Begrenzung auf den Messbereich und die
  Umrechnung in eine Ganzzahl übernimmt die Kennlinie des Profils.
* **Boden:** Punktmessung am Montagepunkt. Die Farbe kommt aus
  ``floor_color_at`` (oberste Markierung), der Wert aus der Kennlinie.
* :func:`read_all_sensors` liefert die Werte **nach Sensorindex sortiert**
  (V4.1: genau 10), unabhängig von der Reihenfolge im Profil.
"""

from __future__ import annotations

from dataclasses import dataclass

from robiemu.model.characteristics import DistanceCharacteristic, FloorCharacteristic
from robiemu.model.environment import Scene, floor_color_at, obstacle_shapes
from robiemu.model.geometry import (
    Box,
    Pose,
    Shape,
    Vec2,
    hit_box,
    contains,
    in_box,
    ray_may_hit_box,
    ray_shape_distance,
    unit_vector,
)
from robiemu.model.robot import RobotProfile, RobotState, SensorKind, SensorMount


def sensor_point(pose: Pose, mount: SensorMount) -> Vec2:
    """Position eines Sensors in Weltkoordinaten.

    >>> import math
    >>> from robiemu.model.robot import SensorKind
    >>> mount = SensorMount(2, SensorKind.DISTANCE, Vec2(0.1, 0.05), 0.0)
    >>> sensor_point(Pose(1.0, 1.0, math.pi / 2), mount).rounded()
    Vec2(x=0.95, y=1.1)
    """
    return pose.to_world(mount.position)


def sensor_ray(pose: Pose, mount: SensorMount) -> tuple[Vec2, Vec2]:
    """Ursprung und Blickrichtung (Einheitsvektor) eines Sensors in Weltkoordinaten.

    >>> import math
    >>> mount = SensorMount(6, SensorKind.DISTANCE, Vec2(0.05, 0.06), math.pi / 2)
    >>> origin, direction = sensor_ray(Pose(0.0, 0.0, 0.0), mount)
    >>> origin, direction.rounded()
    (Vec2(x=0.05, y=0.06), Vec2(x=0.0, y=1.0))
    """
    return sensor_point(pose, mount), unit_vector(pose.heading + mount.direction)


def nearest_hit(
    origin: Vec2,
    direction: Vec2,
    shapes: tuple[Shape, ...],
    max_range: float,
    boxes: tuple[Box, ...] | None = None,
) -> float | None:
    """Distanz zum nächsten Hindernis in Blickrichtung innerhalb ``max_range``.

    Liegt der Ursprung in oder auf einem Hindernis, ist das Ergebnis 0.0.
    ``boxes`` sind die Treffer-Boxen (:func:`~robiemu.model.geometry.hit_box`)
    der ``shapes`` in gleicher Reihenfolge, also Bounding Boxes, erweitert um die
    Treffertoleranz des Raycastings (F-34). Sie dienen als exakte Vorfilter für
    die Prüfung „Ursprung im Hindernis“ und für das Raycasting (Strahl-Box-Test).
    Ohne Angabe werden sie hier berechnet (M8.1).

    >>> from robiemu.model.geometry import Circle, rectangle
    >>> shapes = (rectangle(0.5, -1.0, 0.1, 2.0), Circle(Vec2(0.3, 0.0), 0.05))
    >>> round(nearest_hit(Vec2(0.0, 0.0), Vec2(1.0, 0.0), shapes, 1.0), 9)
    0.25
    >>> nearest_hit(Vec2(0.0, 0.0), Vec2(-1.0, 0.0), shapes, 1.0) is None
    True
    >>> nearest_hit(Vec2(0.0, 0.0), Vec2(1.0, 0.0), shapes, 0.2) is None
    True
    >>> nearest_hit(Vec2(0.3, 0.0), Vec2(1.0, 0.0), shapes, 1.0)
    0.0
    >>> nearest_hit(Vec2(0.3, 0.0), Vec2(1.0, 0.0), shapes, 1.0, tuple(map(hit_box, shapes)))
    0.0

    F-34: Ein sehr kleiner Kreis wird auch knapp neben dem Strahl getroffen,
    genau wie beim Raycasting ohne Vorfilter:

    >>> nearest_hit(Vec2(0.0, 2e-5), Vec2(1.0, 0.0), (Circle(Vec2(0.5, 0.0), 1e-5),), 1.0)
    0.5
    """
    if boxes is None:
        boxes = tuple(hit_box(shape) for shape in shapes)
    if any(in_box(origin, box) and contains(shape, origin) for shape, box in zip(shapes, boxes)):
        return 0.0
    unit = direction.normalized()
    hits = (
        ray_shape_distance(origin, direction, shape)
        for shape, box in zip(shapes, boxes)
        if ray_may_hit_box(origin, unit, max_range, box)
    )
    return min((hit for hit in hits if hit is not None and hit <= max_range), default=None)


@dataclass(frozen=True)
class SensorReading:
    """Ergebnis einer Sensormessung inklusive Geometrie für die Darstellung.

    ``distance`` und ``hit`` sind **geometrisch** (nicht aus dem gerundeten Wert
    abgeleitet). ``ray_end`` ist der Trefferpunkt oder das Ende des Messbereichs.
    Bodensensoren haben keine Richtung; ``color`` ist die gemessene Bodenfarbe.
    Ausnahme (SEN-11, F-31): Liegt der Ursprung eines Distanzsensors in oder auf
    einem Hindernis, gilt ``distance == 0.0`` und ``hit == ray_end == origin``
    (Sensorursprung, nicht der Hindernisrand).

    >>> SensorReading(0, SensorKind.FLOOR, 100, Vec2(0.0, 0.0), None, None, None, None, "#ffffff").color
    '#ffffff'
    """

    index: int
    kind: SensorKind
    value: int
    origin: Vec2
    direction: Vec2 | None
    distance: float | None
    hit: Vec2 | None
    ray_end: Vec2 | None
    color: str | None


def _distance_reading(
    pose: Pose,
    mount: SensorMount,
    shapes: tuple[Shape, ...],
    characteristic: DistanceCharacteristic,
    boxes: tuple[Box, ...] | None = None,
) -> SensorReading:
    """Messung eines Distanzsensors: eine Raycast-Berechnung für Wert und Geometrie.

    >>> from robiemu.model.geometry import rectangle
    >>> c = DistanceCharacteristic(max_range=1.0, values_per_meter=1000.0)
    >>> mount = SensorMount(2, SensorKind.DISTANCE, Vec2(0.0, 0.0), 0.0)
    >>> r = _distance_reading(Pose(0.0, 0.0, 0.0), mount, (rectangle(0.3456, -1.0, 0.1, 2.0),), c)
    >>> r.value, round(r.distance, 9), r.hit.rounded(), r.ray_end == r.hit
    (346, 0.3456, Vec2(x=0.3456, y=0.0), True)
    >>> r = _distance_reading(Pose(0.0, 0.0, 0.0), mount, (), c)
    >>> r.value, r.distance, r.hit, r.ray_end
    (1000, None, None, Vec2(x=1.0, y=0.0))
    """
    origin, direction = sensor_ray(pose, mount)
    distance = nearest_hit(origin, direction, shapes, characteristic.max_range, boxes)
    hit = None if distance is None else origin + direction * distance
    ray_end = hit if hit is not None else origin + direction * characteristic.max_range
    return SensorReading(
        mount.index, mount.kind, characteristic.value(distance), origin, direction, distance, hit, ray_end, None
    )


def _floor_reading(pose: Pose, mount: SensorMount, scene: Scene, characteristic: FloorCharacteristic) -> SensorReading:
    """Messung eines Bodensensors (Punktmessung, oberste Markierung).

    >>> from robiemu.model.environment import example_scene
    >>> c = FloorCharacteristic(100, 900, 700, 400)
    >>> mount = SensorMount(0, SensorKind.FLOOR, Vec2(0.0, 0.0), 0.0)
    >>> r = _floor_reading(Pose(1.05, 0.75, 0.0), mount, example_scene(), c)
    >>> r.value, r.color, r.origin
    (700, '#2ecc71', Vec2(x=1.05, y=0.75))
    """
    point = sensor_point(pose, mount)
    color = floor_color_at(scene, point)
    return SensorReading(mount.index, mount.kind, characteristic.value(color), point, None, None, None, None, color)


def distance_value(
    pose: Pose, mount: SensorMount, shapes: tuple[Shape, ...], characteristic: DistanceCharacteristic
) -> int:
    """Ganzzahliger Wert eines Distanzsensors.

    >>> from robiemu.model.geometry import rectangle
    >>> c = DistanceCharacteristic(max_range=1.0, values_per_meter=1000.0)
    >>> mount = SensorMount(2, SensorKind.DISTANCE, Vec2(0.0, 0.0), 0.0)
    >>> distance_value(Pose(0.0, 0.0, 0.0), mount, (rectangle(0.35, -1.0, 0.1, 2.0),), c)
    350
    >>> distance_value(Pose(0.0, 0.0, 0.0), mount, (), c)
    1000
    """
    return _distance_reading(pose, mount, shapes, characteristic).value


def floor_value(scene: Scene, point: Vec2, characteristic: FloorCharacteristic) -> int:
    """Ganzzahliger Wert eines Bodensensors an einem Weltpunkt.

    >>> from robiemu.model.environment import example_scene
    >>> c = FloorCharacteristic(100, 900, 700, 400)
    >>> scene = example_scene()
    >>> floor_value(scene, Vec2(0.3, 0.75), c), floor_value(scene, Vec2(1.05, 0.75), c), floor_value(scene, Vec2(1.25, 0.75), c)
    (100, 700, 900)
    """
    return characteristic.value(floor_color_at(scene, point))


def sense(state: RobotState, profile: RobotProfile, scene: Scene) -> tuple[SensorReading, ...]:
    """Alle Sensormessungen, sortiert nach Sensorindex; einziger Rechenweg für Sensoren.

    >>> from robiemu.model.environment import example_scene
    >>> from robiemu.model.profiles import ROBI_V4_1 as P
    >>> scene = example_scene()
    >>> readings = sense(RobotState(scene.robot_start), P, scene)
    >>> [r.index for r in readings], readings[8].value, round(readings[8].distance, 9)
    ([0, 1, 2, 3, 4, 5, 6, 7, 8, 9], 260, 0.26)
    """
    shapes = obstacle_shapes(scene)
    boxes = tuple(hit_box(shape) for shape in shapes)            # einmal pro Aufruf (M8.1, F-34)
    mounts = sorted(profile.sensors, key=lambda mount: mount.index)
    return tuple(
        _floor_reading(state.pose, mount, scene, profile.floor_characteristic)
        if mount.kind is SensorKind.FLOOR
        else _distance_reading(state.pose, mount, shapes, profile.distance_characteristic, boxes)
        for mount in mounts
    )


def read_all_sensors(state: RobotState, profile: RobotProfile, scene: Scene) -> list[int]:
    """Alle Sensorwerte, sortiert nach Sensorindex (V4.1: Index 0–9).

    >>> from robiemu.model.environment import example_scene
    >>> from robiemu.model.profiles import ROBI_V4_1 as P
    >>> scene = example_scene()
    >>> values = read_all_sensors(RobotState(scene.robot_start), P, scene)
    >>> len(values), all(isinstance(v, int) for v in values), values[:2]
    (10, True, [100, 100])
    """
    return [reading.value for reading in sense(state, profile, scene)]
