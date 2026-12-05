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

from robiemu.model.characteristics import DistanceCharacteristic, FloorCharacteristic
from robiemu.model.environment import Scene, floor_color_at, obstacle_shapes
from robiemu.model.geometry import Pose, Shape, Vec2, contains, ray_shape_distance, unit_vector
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


def nearest_hit(origin: Vec2, direction: Vec2, shapes: tuple[Shape, ...], max_range: float) -> float | None:
    """Distanz zum nächsten Hindernis in Blickrichtung innerhalb ``max_range``.

    Liegt der Ursprung in oder auf einem Hindernis, ist das Ergebnis 0.0.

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
    """
    if any(contains(shape, origin) for shape in shapes):
        return 0.0
    hits = (ray_shape_distance(origin, direction, shape) for shape in shapes)
    return min((hit for hit in hits if hit is not None and hit <= max_range), default=None)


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
    origin, direction = sensor_ray(pose, mount)
    return characteristic.value(nearest_hit(origin, direction, shapes, characteristic.max_range))


def floor_value(scene: Scene, point: Vec2, characteristic: FloorCharacteristic) -> int:
    """Ganzzahliger Wert eines Bodensensors (Punktmessung, oberste Markierung).

    >>> from robiemu.model.environment import example_scene
    >>> c = FloorCharacteristic(100, 900, 700, 400)
    >>> scene = example_scene()
    >>> floor_value(scene, Vec2(0.3, 0.75), c), floor_value(scene, Vec2(1.05, 0.75), c), floor_value(scene, Vec2(1.25, 0.75), c)
    (100, 700, 900)
    """
    return characteristic.value(floor_color_at(scene, point))


def _sensor_value(state: RobotState, profile: RobotProfile, scene: Scene, shapes: tuple[Shape, ...], mount: SensorMount) -> int:
    """Wert eines einzelnen Sensors je nach Art.

    >>> from robiemu.model.environment import example_scene
    >>> from robiemu.model.profiles import ROBI_V4_1 as P
    >>> scene = example_scene()
    >>> state = RobotState(scene.robot_start)
    >>> _sensor_value(state, P, scene, obstacle_shapes(scene), P.sensors[0])
    100
    """
    if mount.kind is SensorKind.FLOOR:
        return floor_value(scene, sensor_point(state.pose, mount), profile.floor_characteristic)
    return distance_value(state.pose, mount, shapes, profile.distance_characteristic)


def read_all_sensors(state: RobotState, profile: RobotProfile, scene: Scene) -> list[int]:
    """Alle Sensorwerte, sortiert nach Sensorindex (V4.1: Index 0–9).

    >>> from robiemu.model.environment import example_scene
    >>> from robiemu.model.profiles import ROBI_V4_1 as P
    >>> scene = example_scene()
    >>> values = read_all_sensors(RobotState(scene.robot_start), P, scene)
    >>> len(values), all(isinstance(v, int) for v in values), values[:2]
    (10, True, [100, 100])
    """
    shapes = obstacle_shapes(scene)
    mounts = sorted(profile.sensors, key=lambda mount: mount.index)
    return [_sensor_value(state, profile, scene, shapes, mount) for mount in mounts]
