"""Unit-Tests für model.sensors und model.characteristics (M5).

Die erwarteten Distanzen werden geometrisch von Hand hergeleitet (Sensorposition
aus dem Profil, Wandkoordinaten aus der Szene), nicht mit ``ray_shape_distance``.
"""

from __future__ import annotations

import math
import random
from dataclasses import replace

import pytest

from robiemu.model.characteristics import DistanceCharacteristic, FloorCharacteristic
from robiemu.model.environment import Arena, FloorMarking, Obstacle, Scene, example_scene, obstacle_shapes
from robiemu.model.geometry import Circle, Pose, Vec2, rectangle
from robiemu.model.profiles import ROBI_V4_1
from robiemu.model.robot import RobotState, SensorKind, SensorMount
from robiemu.model.sensors import distance_value, floor_value, nearest_hit, read_all_sensors, sensor_point, sensor_ray

P = ROBI_V4_1
DIST = P.distance_characteristic
FLOOR = P.floor_characteristic
S = {m.index: m for m in P.sensors}
CENTER = Pose(1.5, 1.5, 0.0)


def _scene(obstacles=(), markings=(), walls=False, size=3.0, start=CENTER) -> Scene:
    return Scene("t", Arena(size, size, walls), start, tuple(obstacles), tuple(markings))


def _read(scene: Scene, pose: Pose = CENTER) -> list[int]:
    return read_all_sensors(RobotState(pose), P, scene)


# --------------------------------------------------------------------------- Distanzsensoren


def test_no_obstacle_in_range() -> None:
    values = _read(_scene())
    assert values[2:] == [DIST.no_hit_value] * 8 == [1000] * 8


def test_obstacle_at_known_distance() -> None:
    """Wand senkrecht vor Sensor 2/3 in 0.3 m Abstand zur Front (x = 0.12 vor der Achse)."""
    front_x = CENTER.x + S[2].position.x
    wall = Obstacle("w", rectangle(front_x + 0.3, 0.0, 0.05, 3.0))
    values = _read(_scene([wall]))
    assert values[2] == values[3] == 300


def test_nearest_of_several_obstacles_is_detected() -> None:
    front_x = CENTER.x + S[2].position.x
    far = Obstacle("far", rectangle(front_x + 0.6, 0.0, 0.05, 3.0))
    near = Obstacle("near", rectangle(front_x + 0.25, 1.0, 0.05, 1.0))
    assert _read(_scene([far, near]))[2] == 250
    assert _read(_scene([near, far]))[2] == 250          # Reihenfolge egal


def test_obstacle_behind_sensor_is_ignored() -> None:
    behind = Obstacle("b", rectangle(CENTER.x + S[2].position.x - 0.05, 0.0, 0.02, 3.0))  # hinter der Front
    values = _read(_scene([behind]))
    assert values[2] == values[3] == 1000


def test_obstacle_outside_measuring_range() -> None:
    front_x = CENTER.x + S[2].position.x
    for gap, expected in [(0.999, 999), (1.0, 1000), (1.001, 1000), (1.5, 1000)]:
        wall = Obstacle("w", rectangle(front_x + gap, 0.0, 0.05, 3.0))
        assert _read(_scene([wall]))[2] == expected, gap


def test_sensor_at_or_inside_obstacle_returns_minimum() -> None:
    """Ursprung auf dem Rand oder im Hindernis: 0, nicht die Distanz zum Austrittspunkt."""
    origin = sensor_point(CENTER, S[2])
    touching = Obstacle("t", rectangle(origin.x, 0.0, 0.2, 3.0))                  # Rand genau am Sensor
    inside = Obstacle("i", Circle(origin, 0.05))                                   # Sensor im Kreis
    assert _read(_scene([touching]))[2] == 0
    assert _read(_scene([inside]))[2] == 0
    assert nearest_hit(origin, Vec2(1.0, 0.0), (inside.shape,), 1.0) == 0.0


def _expected_ray(pose: Pose, mount: SensorMount) -> tuple[Vec2, Vec2]:
    """Unabhängige Handrechnung (nicht sensor_ray): Rotation der Montage und Blickwinkel."""
    c, s = math.cos(pose.heading), math.sin(pose.heading)
    px, py = mount.position.x, mount.position.y
    origin = Vec2(pose.x + c * px - s * py, pose.y + s * px + c * py)
    angle = pose.heading + mount.direction
    return origin, Vec2(math.cos(angle), math.sin(angle))


@pytest.mark.parametrize("heading_deg", [0, 37, 90, 180, -135])
def test_rotated_robot_pose(heading_deg: float) -> None:
    """Hindernis 0.4 m vor dem Sensor in dessen (unabhängig berechneter) Blickrichtung."""
    pose = Pose(1.5, 1.5, math.radians(heading_deg))
    origin, direction = _expected_ray(pose, S[2])
    post = Obstacle("p", Circle(origin + direction * 0.42, 0.02))                   # Kreis berührt bei 0.4 m
    assert _read(_scene([post]), pose)[2] == 400


@pytest.mark.parametrize("index", range(2, 10))
def test_each_sensor_looks_in_its_own_direction(index: int) -> None:
    """Pfosten 0.2 m in Blickrichtung genau dieses Sensors; nur dieser misst 200."""
    pose = Pose(1.5, 1.5, 0.6)                                                     # gedreht, unabhängige Referenz
    origin, direction = _expected_ray(pose, S[index])
    post = Obstacle("p", Circle(origin + direction * 0.21, 0.01))
    values = _read(_scene([post], start=pose), pose)
    assert values[index] == 200
    actual_origin, actual_direction = sensor_ray(pose, S[index])
    assert (actual_origin - origin).length() < 1e-12 and (actual_direction - direction).length() < 1e-12


def test_walls_enabled_and_disabled() -> None:
    pose = Pose(0.5, 1.5, 0.0)
    rear_x = pose.x + S[8].position.x                     # Hecksensor blickt nach −x zur Westwand
    with_walls = _read(_scene(walls=True, start=pose), pose)
    without = _read(_scene(walls=False, start=pose), pose)
    assert with_walls[8] == round(rear_x * 1000)
    assert without[8] == 1000


def test_floor_markings_do_not_affect_distance_sensors() -> None:
    marking = FloorMarking("m", rectangle(1.6, 0.0, 0.3, 3.0))
    assert _read(_scene(markings=[marking]))[2:] == _read(_scene())[2:]


def test_robot_itself_is_not_an_obstacle() -> None:
    """Alle Sensoren liegen im eigenen Kollisionskreis; trotzdem misst keiner 0."""
    assert all(v == 1000 for v in _read(_scene())[2:])


# --------------------------------------------------------------------------- Bodensensoren


def _floor_scene(color: str | None, start: Pose = CENTER) -> Scene:
    markings = [] if color is None else [FloorMarking("m", rectangle(0.0, 0.0, 3.0, 3.0), color)]
    return _scene(markings=markings, start=start)


@pytest.mark.parametrize(("color", "expected", "dark"), [
    (None, 100, False),                 # weisser Boden
    ("#000000", 900, True),             # schwarz
    ("#2ecc71", 700, True),             # Standardgrün (Markierung)
    ("#90ee90", 700, True),             # helles Grün: Farbtonregel, nicht Luma
    ("#00ff00", 700, True),
    ("#ffffff", 100, False),
])
def test_floor_colors(color, expected: int, dark: bool) -> None:
    values = _read(_floor_scene(color))
    assert values[0] == values[1] == expected
    assert FLOOR.is_dark(values[0]) is dark


def test_overlapping_markings_topmost_wins() -> None:
    lower = FloorMarking("unten", rectangle(0.0, 0.0, 3.0, 3.0), "#000000")
    upper = FloorMarking("oben", rectangle(0.0, 0.0, 3.0, 3.0), "#2ecc71")
    assert _read(_scene(markings=[lower, upper]))[0] == 700
    assert _read(_scene(markings=[upper, lower]))[0] == 900


def test_floor_sensors_measure_at_their_own_point() -> None:
    """Kante zwischen den Bodensensoren: links hell, rechts dunkel (Kante folgen)."""
    edge_y = CENTER.y                                     # Sensor 0 bei +0.02, Sensor 1 bei −0.02
    dark_right = FloorMarking("dunkel", rectangle(0.0, 0.0, 3.0, edge_y), "#000000")
    values = _read(_scene(markings=[dark_right]))
    assert (values[0], values[1]) == (100, 900)


# --------------------------------------------------------------------------- Zuordnung, Konfiguration, Determinismus


def test_values_are_ordered_by_sensor_index_regardless_of_profile_order() -> None:
    rng = random.Random(3)
    shuffled = list(P.sensors)
    rng.shuffle(shuffled)
    profile = replace(P, sensors=tuple(shuffled))
    front_x = CENTER.x + S[2].position.x
    scene = _scene([Obstacle("w", rectangle(front_x + 0.3, 0.0, 0.05, 3.0))], walls=True)
    assert [m.index for m in profile.sensors] != list(range(10))
    assert read_all_sensors(RobotState(CENTER), profile, scene) == read_all_sensors(RobotState(CENTER), P, scene)


def test_exactly_ten_integer_values_in_index_order() -> None:
    scene = example_scene()
    values = read_all_sensors(RobotState(scene.robot_start), P, scene)
    assert len(values) == 10 and all(type(v) is int for v in values)
    kinds = [S[i].kind for i in range(10)]
    assert kinds[:2] == [SensorKind.FLOOR] * 2 and set(kinds[2:]) == {SensorKind.DISTANCE}


def test_configurable_characteristics() -> None:
    cm = replace(P, distance_characteristic=DistanceCharacteristic(max_range=0.5, values_per_meter=100.0))
    front_x = CENTER.x + S[2].position.x
    scene = _scene([Obstacle("w", rectangle(front_x + 0.3, 0.0, 0.05, 3.0))])
    values = read_all_sensors(RobotState(CENTER), cm, scene)
    assert values[2] == 30 and values[6] == 50              # cm-Skala, Reichweite 0.5 m
    inverted = replace(P, floor_characteristic=FloorCharacteristic(10, 990, 800, 500, overrides=(("#000000", 999),)))
    floor = read_all_sensors(RobotState(CENTER), inverted, _floor_scene("#000000"))
    assert floor[0] == 999


@pytest.mark.parametrize("kwargs", [
    {"white_value": 450, "black_value": 900, "green_value": 700, "dark_threshold": 400},   # weiss nicht hell
    {"white_value": 100, "black_value": 300, "green_value": 700, "dark_threshold": 400},   # schwarz nicht dunkel
    {"white_value": 100, "black_value": 900, "green_value": 399, "dark_threshold": 400},   # grün nicht dunkel
    {"white_value": 100.0, "black_value": 900, "green_value": 700, "dark_threshold": 400},
])
def test_invalid_floor_characteristics_are_rejected(kwargs: dict) -> None:
    with pytest.raises(ValueError):
        FloorCharacteristic(**kwargs)


@pytest.mark.parametrize("kwargs", [{"max_range": 0.0, "values_per_meter": 1000.0},
                                    {"max_range": 1.0, "values_per_meter": float("nan")}])
def test_invalid_distance_characteristics_are_rejected(kwargs: dict) -> None:
    with pytest.raises(ValueError):
        DistanceCharacteristic(**kwargs)


def test_green_is_dark_for_many_green_tones() -> None:
    """SEN-08: jede Farbe mit dominantem Grünanteil ist dunkel, auch sehr helle Grüntöne."""
    rng = random.Random(5)
    for _ in range(500):
        g = rng.randint(1, 255)
        r, b = rng.randint(0, g - 1), rng.randint(0, g - 1)
        assert FLOOR.is_dark(FLOOR.value(f"#{r:02x}{g:02x}{b:02x}"))


def test_luma_line_for_grays_is_monotonic() -> None:
    values = [FLOOR.value(f"#{v:02x}{v:02x}{v:02x}") for v in range(256)]
    assert values[0] == 900 and values[-1] == 100
    assert all(a >= b for a, b in zip(values, values[1:]))


def test_repeated_reads_are_identical() -> None:
    scene = example_scene()
    rng = random.Random(8)
    for _ in range(50):
        state = RobotState(Pose(rng.uniform(0.2, 1.8), rng.uniform(0.2, 1.3), rng.uniform(-math.pi, math.pi)))
        first = read_all_sensors(state, P, scene)
        assert all(read_all_sensors(state, P, scene) == first for _ in range(3))


def test_distance_value_matches_reference_on_random_walls() -> None:
    """Zufällige senkrechte Wände: Sensorwert = gerundete Handrechnung."""
    rng = random.Random(12)
    for _ in range(300):
        gap = rng.uniform(0.0005, 1.2)
        origin = sensor_point(CENTER, S[3])
        wall = rectangle(origin.x + gap, 0.0, 0.01, 3.0)
        expected = 1000 if gap > 1.0 else round(gap * 1000)
        assert distance_value(CENTER, S[3], (wall,), DIST) == expected


def test_example_scene_reference_values() -> None:
    """Handrechnung (Prompt 019): Startpose (0.3, 0.75, 0) in der Beispielszene."""
    scene = example_scene()
    assert read_all_sensors(RobotState(scene.robot_start), P, scene) == [100, 100, 1000, 1000, 983, 983, 690, 690, 260, 260]
    assert obstacle_shapes(scene)  # Randwände aktiv


# --------------------------------------------------------------------------- Regression F-27, F-28


@pytest.mark.parametrize(("color", "value", "message"), [
    ("#2ecc71", 300, "grün muss dunkel"),
    ("#2ECC71", 399, "grün muss dunkel"),            # Gross-/Kleinschreibung
    ("#90ee90", 100, "grün muss dunkel"),            # jeder grüne Farbton
    ("#ffffff", 400, "weiss muss hell"),
    ("#FFFFFF", 900, "weiss muss hell"),
    ("#000000", 399, "schwarz muss dunkel"),
])
def test_overrides_cannot_violate_light_dark_semantics(color: str, value: int, message: str) -> None:
    """F-27: Overrides dürfen SEN-07/SEN-08 nicht verletzen."""
    with pytest.raises(ValueError, match=message):
        FloorCharacteristic(100, 900, 700, 400, overrides=((color, value),))


def test_valid_overrides_are_still_allowed() -> None:
    """Gegenprobe F-27: semantikkonforme Overrides und andere Farben bleiben möglich."""
    c = FloorCharacteristic(100, 900, 700, 400, overrides=(("#2ecc71", 650), ("#ffffff", 120), ("#000000", 950), ("#808080", 50)))
    assert (c.value("#2ecc71"), c.value("#ffffff"), c.value("#000000"), c.value("#808080")) == (650, 120, 950, 50)


@pytest.mark.parametrize(("max_range", "per_meter"), [(1e200, 1e200), (1e308, 10.0)])
def test_distance_characteristic_product_must_be_finite(max_range: float, per_meter: float) -> None:
    """F-28: Einzelwerte endlich, Produkt unendlich → ValueError statt OverflowError in no_hit_value."""
    with pytest.raises(ValueError, match="muss endlich sein"):
        DistanceCharacteristic(max_range=max_range, values_per_meter=per_meter)



# --------------------------------------------------------------------------- M8.1: Box-Vorfilter (Prompt 029)


def _reference_nearest_hit(origin, direction, shapes, max_range):
    """Bisherige Berechnung ohne Vorfilter (Stand M5)."""
    from robiemu.model.geometry import contains, ray_shape_distance

    if any(contains(shape, origin) for shape in shapes):
        return 0.0
    hits = (ray_shape_distance(origin, direction, shape) for shape in shapes)
    return min((hit for hit in hits if hit is not None and hit <= max_range), default=None)


def test_box_prefilter_gives_identical_results() -> None:
    """Der Vorfilter ändert kein Ergebnis: Zufallspunkte, Punkte in Formen, auf Kanten und Ecken."""
    import random

    from robiemu.model.environment import example_scene, obstacle_shapes
    from robiemu.model.geometry import EPS, Circle, Vec2, hit_box, unit_vector
    from robiemu.model.sensors import nearest_hit

    shapes = obstacle_shapes(example_scene())
    boxes = tuple(hit_box(s) for s in shapes)
    rng = random.Random(8)
    points = [Vec2(rng.uniform(-0.2, 2.2), rng.uniform(-0.2, 1.7)) for _ in range(3000)]
    for shape in shapes:                                       # Rand- und Eckpunkte gezielt
        if isinstance(shape, Circle):
            points += [shape.center + unit_vector(a) * (shape.radius + d)
                       for a in (0.0, 1.0, 2.5) for d in (-EPS, 0.0, EPS / 2, 2 * EPS)]
        else:
            for a, b in shape.edges():
                points += [a, (a + b) * 0.5, a + Vec2(EPS / 2, 0.0), a - Vec2(2 * EPS, 2 * EPS)]
    for point in points:
        for max_range in (0.05, 0.3, 1.0):
            direction = unit_vector(rng.uniform(-3.2, 3.2))
            expected = _reference_nearest_hit(point, direction, shapes, max_range)
            assert nearest_hit(point, direction, shapes, max_range, boxes) == expected
            assert nearest_hit(point, direction, shapes, max_range) == expected


def test_ray_box_prefilter_keeps_grazing_and_tangent_hits() -> None:
    """Strahlen, die Ecken streifen oder Kreise tangential berühren, und Treffer genau bei max_range."""
    from robiemu.model.environment import example_scene, obstacle_shapes
    from robiemu.model.geometry import EPS, Circle, Vec2, hit_box
    from robiemu.model.sensors import nearest_hit

    shapes = obstacle_shapes(example_scene())
    boxes = tuple(hit_box(s) for s in shapes)
    cases = []
    for shape in shapes:
        if isinstance(shape, Circle):
            c, r = shape.center, shape.radius
            for d in (0.0, EPS / 4, -EPS / 4):                  # tangential, knapp aussen/innen
                cases.append((Vec2(c.x - 0.5, c.y + r + d), Vec2(1.0, 0.0), 0.5))
        else:
            for a, _ in shape.edges():                         # Ecke streifend, Treffer genau bei max_range
                for dy in (0.0, EPS / 2, -EPS / 2):
                    cases.append((Vec2(a.x - 0.3, a.y + dy), Vec2(1.0, 0.0), 0.3))
                    cases.append((Vec2(a.x + dy, a.y - 0.3), Vec2(0.0, 1.0), 0.3))
    for origin, direction, max_range in cases:
        expected = _reference_nearest_hit(origin, direction, shapes, max_range)
        assert nearest_hit(origin, direction, shapes, max_range, boxes) == expected, (origin, direction)


def test_floor_prefilter_gives_identical_colors() -> None:
    """Der Box-Vorfilter in floor_color_at ändert keine Farbe (Zufallspunkte, Ränder, Ecken)."""
    import random

    from robiemu.model.environment import example_scene, floor_color_at
    from robiemu.model.geometry import EPS, Circle, Vec2, contains, unit_vector

    scene = example_scene()

    def reference(point):
        for marking in reversed(scene.markings):
            if contains(marking.shape, point):
                return marking.color
        return scene.floor_color

    rng = random.Random(81)
    points = [Vec2(rng.uniform(0.0, 2.0), rng.uniform(0.0, 1.5)) for _ in range(3000)]
    for marking in scene.markings:
        shape = marking.shape
        if isinstance(shape, Circle):
            points += [shape.center + unit_vector(a) * (shape.radius + d) for a in (0.0, 2.0) for d in (0.0, EPS / 2, 2 * EPS)]
        else:
            for a, b in shape.edges():
                points += [a, (a + b) * 0.5, a + Vec2(EPS / 2, EPS / 2), a - Vec2(2 * EPS, 0.0)]
    assert all(floor_color_at(scene, p) == reference(p) for p in points)


def test_nearest_hit_accepts_non_unit_directions() -> None:
    """Wie vor M8.1: Die Richtung muss kein Einheitsvektor sein (der Vorfilter normiert selbst)."""
    from robiemu.model.geometry import Vec2, rectangle
    from robiemu.model.sensors import nearest_hit

    shapes = (rectangle(0.25, -1.0, 0.1, 2.0),)
    for direction in (Vec2(0.1, 0.0), Vec2(1.0, 0.0), Vec2(7.0, 0.0)):
        assert round(nearest_hit(Vec2(0.0, 0.0), direction, shapes, 0.3), 9) == 0.25
        assert nearest_hit(Vec2(0.0, 0.0), direction, shapes, 0.2) is None


def test_prefilters_identical_for_rotated_shapes_edges_and_vertices() -> None:
    """Gedrehte Polygone: Sensor auf Kante/Ecke, Strahl entlang einer Kante, schräg streifende Ecken."""
    import math
    import random

    from robiemu.model.geometry import EPS, Circle, Polygon, Vec2, hit_box, unit_vector
    from robiemu.model.sensors import nearest_hit

    rng = random.Random(30)
    for _ in range(40):
        center, angle = Vec2(rng.uniform(0.3, 0.7), rng.uniform(0.3, 0.7)), rng.uniform(0, math.pi)
        corners = [Vec2(-0.1, -0.05), Vec2(0.1, -0.05), Vec2(0.1, 0.05), Vec2(-0.1, 0.05)]
        shapes = (
            Polygon(tuple(center + c.rotated(angle) for c in corners)),
            Circle(center + unit_vector(angle) * 0.25, rng.uniform(0.02, 0.1)),
        )
        boxes = tuple(hit_box(s) for s in shapes)
        cases = []
        for a, b in shapes[0].edges():
            along = (b - a).normalized()
            for t in (0.0, 0.5, 1.0):                          # Sensor auf Kante bzw. Ecke
                cases += [(a + (b - a) * t, unit_vector(rng.uniform(-3.2, 3.2))) for _ in range(3)]
            for d in (0.0, EPS / 2, -EPS / 2):                 # Strahl entlang der Kante, knapp daneben
                normal = Vec2(-along.y, along.x)
                cases.append((a - along * 0.2 + normal * d, along))
            for spread in (-0.3, 0.3):                         # schräg auf die Ecke
                direction = unit_vector(math.atan2(along.y, along.x) + spread)
                cases.append((a - direction * 0.2, direction))
        circle = shapes[1]
        for phi in (0.0, 1.1, 2.7):                            # tangential an den Kreis, schräg
            touch = circle.center + unit_vector(phi) * circle.radius
            tangent = unit_vector(phi + math.pi / 2)
            for d in (0.0, EPS / 4, -EPS / 4):
                cases.append((touch - tangent * 0.2 + unit_vector(phi) * d, tangent))
        for origin, direction in cases:
            for max_range in (0.1, 0.2, 1.0):
                expected = _reference_nearest_hit(origin, direction, shapes, max_range)
                assert nearest_hit(origin, direction, shapes, max_range, boxes) == expected, (origin, direction)


# --------------------------------------------------------------------------- F-34: Vorfilter und Treffertoleranzen


def test_f34_counterexample_small_circle_is_hit_like_reference() -> None:
    """Review-Gegenbeispiel: r = 1e-5 m, Mittelpunkt (0.5, 0), Ursprung (0, 2e-5), Richtung (1, 0), Bereich 1 m."""
    from robiemu.model.geometry import Circle, Vec2
    from robiemu.model.sensors import nearest_hit

    shapes = (Circle(Vec2(0.5, 0.0), 1e-5),)
    origin, direction = Vec2(0.0, 2e-5), Vec2(1.0, 0.0)
    expected = _reference_nearest_hit(origin, direction, shapes, 1.0)
    assert expected == 0.5                                     # das Raycasting akzeptiert den Treffer
    assert nearest_hit(origin, direction, shapes, 1.0) == expected


def test_f34_small_circles_near_tolerance_boundary() -> None:
    """Kreise von 1e-7 bis 1 m, Strahlen um die Toleranzgrenze √(r² + EPS) herum, schräg und achsparallel."""
    import math
    import random

    from robiemu.model.geometry import EPS, Circle, Vec2, hit_box, unit_vector
    from robiemu.model.sensors import nearest_hit

    rng = random.Random(34)
    accepted = 0
    for radius in (1e-7, 1e-6, 1e-5, 3e-5, 1e-4, 1e-3, 0.05, 1.0):
        limit = math.sqrt(radius * radius + EPS)
        for _ in range(60):
            center = Vec2(rng.uniform(0.2, 1.8), rng.uniform(0.2, 1.3))
            angle = rng.choice([0.0, math.pi / 2, rng.uniform(-math.pi, math.pi)])
            direction = unit_vector(angle)
            normal = Vec2(-direction.y, direction.x)
            offset = limit * rng.choice([0.5, 0.9, 0.999, 0.99999, 1.0, 1.00001, 1.01])
            distance = rng.uniform(0.05, 0.9)
            origin = center - direction * distance + normal * offset * rng.choice([-1.0, 1.0])
            shapes = (Circle(center, radius),)
            for max_range in (distance - 2e-5, distance, 1.0):
                expected = _reference_nearest_hit(origin, direction, shapes, max_range)
                accepted += expected is not None
                assert nearest_hit(origin, direction, shapes, max_range, (hit_box(shapes[0]),)) == expected, (
                    radius, origin, direction, max_range)
    assert accepted > 100                                      # die Grenzfälle enthalten tatsächlich Treffer


def test_f34_long_polygon_edges_hits_beyond_vertex() -> None:
    """Kantenlängen bis 4000 m: Treffer bis EPS · Kantenlänge hinter einer Ecke gehen nicht verloren."""
    import random

    from robiemu.model.geometry import EPS, Polygon, Vec2, hit_box, rectangle, rotate_shape
    from robiemu.model.sensors import nearest_hit

    rng = random.Random(341)
    accepted = 0
    for length in (1.0, 50.0, 1000.0, 4000.0):
        for _ in range(40):
            shape = rotate_shape(rectangle(0.0, 0.0, length, 1.0), rng.choice([0.0, rng.uniform(-3, 3)]), Vec2(0, 0))
            corners = shape.vertices
            for i, corner in enumerate(corners):
                edge = corners[(i + 1) % len(corners)] - corner
                along = edge.normalized()
                for factor in (0.25, 0.5, 0.9, 1.0, 1.5, 3.0):
                    beyond = corner - along * (EPS * edge.length() * factor)      # hinter der Ecke
                    normal = Vec2(-along.y, along.x)
                    for sign in (1.0, -1.0):
                        origin = beyond + normal * (0.5 * sign)
                        direction = normal * -sign
                        shapes: tuple[Polygon, ...] = (shape,)
                        expected = _reference_nearest_hit(origin, direction, shapes, 1.0)
                        accepted += expected is not None
                        assert nearest_hit(origin, direction, shapes, 1.0, (hit_box(shape),)) == expected
    assert accepted > 100


def test_f34_nearly_parallel_rays_along_long_edges() -> None:
    """Fast parallele Strahlen (Nenner knapp über EPS, kollinearer Zweig) entlang langer Kanten."""
    import math
    import random

    from robiemu.model.geometry import EPS, Vec2, hit_box, rectangle, unit_vector
    from robiemu.model.sensors import nearest_hit

    rng = random.Random(342)
    for length in (1.0, 100.0, 2000.0):
        shape = rectangle(0.0, 0.0, length, 1.0)
        for _ in range(300):
            tilt = rng.choice([0.0, 0.5, 0.99, 1.01, 2.0, 10.0]) * EPS / length * rng.choice([-1, 1])
            direction = unit_vector(math.pi + tilt)              # entlang der Unterkante nach links
            origin = Vec2(length + rng.uniform(-0.5, 0.5), rng.uniform(-3, 3) * EPS)
            for max_range in (0.2, 1.0, length + 1.0):
                expected = _reference_nearest_hit(origin, direction, (shape,), max_range)
                assert nearest_hit(origin, direction, (shape,), max_range, (hit_box(shape),)) == expected
