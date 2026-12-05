"""Unit- und Eigenschaftstests für model.geometry (M1).

Ergänzt die Doctests um Grenzfalltabellen und zufällige, reproduzierbare
Prüfungen (fester Seed) gegen unabhängige Kontrollrechnungen.
"""

from __future__ import annotations

import math
import random

import pytest

from robiemu.model.geometry import (
    EPS,
    Circle,
    Polygon,
    Pose,
    Vec2,
    circle_intersects,
    contains,
    normalize_angle,
    point_in_polygon,
    point_segment_distance,
    ray_circle_distance,
    ray_segment_distance,
    ray_shape_distance,
    rectangle,
)

SEED = 20261205
N = 2000
TOL = 1e-9


def _rand_vec(rng: random.Random, span: float = 2.0) -> Vec2:
    return Vec2(rng.uniform(-span, span), rng.uniform(-span, span))


# --------------------------------------------------------------------------- Grenzfälle


ORIGIN, EAST = Vec2(0.0, 0.0), Vec2(1.0, 0.0)


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        (Vec2(2, -1), Vec2(2, 1), 2.0),          # senkrechter Treffer
        (Vec2(2, 0), Vec2(2, 1), 2.0),           # Endpunkt
        (Vec2(2, -1), Vec2(2, -EPS / 2), 2.0),   # Endpunkt innerhalb der Toleranz
        (Vec2(0, 1), Vec2(3, 1), None),          # parallel, versetzt
        (Vec2(3, 0), Vec2(5, 0), 3.0),           # kollinear vor dem Ursprung
        (Vec2(-5, 0), Vec2(-3, 0), None),        # kollinear hinter dem Ursprung
        (Vec2(-1, 0), Vec2(1, 0), 0.0),          # kollinear, Ursprung auf der Strecke
        (Vec2(-2, -1), Vec2(-2, 1), None),       # hinter dem Ursprung
        (Vec2(0, -1), Vec2(0, 1), 0.0),          # Ursprung auf der Strecke
        (Vec2(2, 2), Vec2(2, 2), None),          # entartete Strecke neben dem Strahl
        (Vec2(2, 0), Vec2(2, 0), 2.0),           # entartete Strecke auf dem Strahl
    ],
)
def test_ray_segment_edge_cases(a: Vec2, b: Vec2, expected: float | None) -> None:
    result = ray_segment_distance(ORIGIN, EAST, a, b)
    assert result == pytest.approx(expected) if expected is not None else result is None


@pytest.mark.parametrize(
    ("origin", "direction", "expected"),
    [
        (Vec2(0, 0), Vec2(1, 0), 2.0),    # von aussen
        (Vec2(0, 1), Vec2(1, 0), 3.0),    # Tangente oben
        (Vec2(0, -1), Vec2(1, 0), 3.0),   # Tangente unten
        (Vec2(0, 1.0 + 1e-6), Vec2(1, 0), None),  # knapp vorbei
        (Vec2(3, 0), Vec2(0, 1), 1.0),    # vom Mittelpunkt aus
        (Vec2(2, 0), Vec2(1, 0), 0.0),    # vom Rand ins Innere → Rand = 0 (Modulsemantik)
        (Vec2(2.5, 0), Vec2(1, 0), 1.5),  # aus dem Inneren → Austritt
        (Vec2(2, 0), Vec2(-1, 0), 0.0),   # vom Rand nach aussen
        (Vec2(5, 0), Vec2(1, 0), None),   # Kreis hinter dem Ursprung
    ],
)
def test_ray_circle_edge_cases(origin: Vec2, direction: Vec2, expected: float | None) -> None:
    result = ray_circle_distance(origin, direction, Circle(Vec2(3, 0), 1.0))
    assert result == pytest.approx(expected) if expected is not None else result is None


@pytest.mark.parametrize("call", [
    lambda: ray_segment_distance(ORIGIN, Vec2(0, 0), Vec2(1, 0), Vec2(1, 1)),
    lambda: ray_circle_distance(ORIGIN, Vec2(0, 0), Circle(Vec2(1, 0), 1.0)),
    lambda: Vec2(EPS / 10, 0.0).normalized(),
])
def test_zero_direction_is_rejected(call) -> None:
    with pytest.raises(ValueError, match="Nullvektor"):
        call()


@pytest.mark.parametrize("radius", [0.0, -1.0, float("nan")])
def test_invalid_radius_is_rejected(radius: float) -> None:
    with pytest.raises(ValueError, match="Radius"):
        Circle(Vec2(0, 0), radius)


def test_polygon_boundary_points_are_contained() -> None:
    square = rectangle(0.0, 0.0, 1.0, 1.0)
    for point in [Vec2(0, 0), Vec2(1, 1), Vec2(0.5, 0), Vec2(1, 0.25), Vec2(0, 0.999)]:
        assert contains(square, point), point
    for point in [Vec2(-1e-6, 0.5), Vec2(1 + 1e-6, 0.5), Vec2(0.5, 1 + 1e-6)]:
        assert not contains(square, point), point


def test_point_in_polygon_at_vertex_height() -> None:
    """Strahl durch eine Ecke darf nicht doppelt zählen (Diamant)."""
    diamond = Polygon((Vec2(1, 0), Vec2(2, 1), Vec2(1, 2), Vec2(0, 1)))
    assert point_in_polygon(Vec2(1.0, 1.0), diamond)
    assert not point_in_polygon(Vec2(-0.5, 1.0), diamond)
    assert not point_in_polygon(Vec2(2.5, 1.0), diamond)


def test_touching_is_not_collision() -> None:
    wall = rectangle(0.0, 0.0, 1.0, 0.1)
    assert not circle_intersects(wall, Vec2(0.5, 0.2), 0.1)          # berührt exakt
    assert circle_intersects(wall, Vec2(0.5, 0.2), 0.1 + 1e-6)       # überlappt
    assert not circle_intersects(Circle(Vec2(0, 0), 1.0), Vec2(2, 0), 1.0)


def test_normalize_angle_range_and_boundaries() -> None:
    assert normalize_angle(math.pi) == math.pi
    assert normalize_angle(-math.pi) == math.pi
    assert normalize_angle(4 * math.tau + 0.5) == pytest.approx(0.5)


# --------------------------------------------------------------------------- Eigenschaften


def test_pose_transform_roundtrip() -> None:
    rng = random.Random(SEED)
    for _ in range(N):
        pose = Pose(rng.uniform(-5, 5), rng.uniform(-5, 5), rng.uniform(-10, 10))
        point = _rand_vec(rng)
        back = pose.to_local(pose.to_world(point))
        assert (back - point).length() < TOL


def test_rotation_preserves_length_and_composes() -> None:
    rng = random.Random(SEED + 1)
    for _ in range(N):
        v, a, b = _rand_vec(rng), rng.uniform(-7, 7), rng.uniform(-7, 7)
        assert v.rotated(a).length() == pytest.approx(v.length(), abs=TOL)
        assert (v.rotated(a).rotated(b) - v.rotated(a + b)).length() < TOL


def test_normalize_angle_property() -> None:
    rng = random.Random(SEED + 2)
    for _ in range(N):
        angle = rng.uniform(-100, 100)
        wrapped = normalize_angle(angle)
        assert -math.pi < wrapped <= math.pi
        assert math.cos(wrapped) == pytest.approx(math.cos(angle), abs=1e-9)
        assert math.sin(wrapped) == pytest.approx(math.sin(angle), abs=1e-9)


def _expected_ray_segment(origin: Vec2, direction: Vec2, a: Vec2, b: Vec2) -> float | None:
    """Analytische Kontrollrechnung (F-18), unabhängig formuliert.

    Statt des 2x2-Gleichungssystems der Implementierung: vorzeichenbehaftete
    Abstände der Endpunkte zur Strahlgeraden. Haben beide dasselbe Vorzeichen,
    gibt es keinen Schnitt; sonst liegt der Schnittpunkt bei der Interpolation
    s_a / (s_a - s_b) auf der Strecke.
    """
    s_a, s_b = direction.cross(a - origin), direction.cross(b - origin)
    if s_a * s_b > 0:
        return None
    crossing = a + (b - a) * (s_a / (s_a - s_b))
    t = (crossing - origin).dot(direction)
    return t if t >= 0 else None


def test_ray_segment_matches_analytic_control() -> None:
    """Treffer und Nicht-Treffer samt Distanz stimmen mit der Kontrollrechnung überein (F-18)."""
    rng = random.Random(SEED + 3)
    hits = misses = 0
    for _ in range(N):
        origin, a, b = _rand_vec(rng), _rand_vec(rng), _rand_vec(rng)
        direction = Vec2(1.0, 0.0).rotated(rng.uniform(0, math.tau))
        s_a, s_b = direction.cross(a - origin), direction.cross(b - origin)
        if min(abs(s_a), abs(s_b), abs(s_a - s_b)) < 1e-6:
            continue  # Endpunkt fast auf der Geraden bzw. fast parallel: Toleranzbereich
        expected = _expected_ray_segment(origin, direction, a, b)
        if expected is not None and expected < 1e-6:
            continue  # Schnitt fast im Ursprung: Toleranzbereich
        actual = ray_segment_distance(origin, direction, a, b)
        if expected is None:
            misses += 1
            assert actual is None
        else:
            hits += 1
            assert actual == pytest.approx(expected, abs=1e-9)
            assert point_segment_distance(origin + direction * actual, a, b) < 1e-7
    assert hits > N // 10 and misses > N // 10  # beide Fälle ausreichend abgedeckt


def test_ray_circle_hit_is_first_boundary_point() -> None:
    rng = random.Random(SEED + 4)
    hits = 0
    for _ in range(N):
        circle = Circle(_rand_vec(rng), rng.uniform(0.05, 1.0))
        origin = _rand_vec(rng)
        direction = Vec2(1.0, 0.0).rotated(rng.uniform(0, math.tau))
        t = ray_circle_distance(origin, direction, circle)
        if t is None:
            # Kein Punkt des Strahls liegt im Kreis (Kontrolle über Lotfusspunkt)
            s = max(0.0, (circle.center - origin).dot(direction))
            assert (origin + direction * s - circle.center).length() > circle.radius - 1e-9
            continue
        hits += 1
        hit = origin + direction * t
        assert (hit - circle.center).length() == pytest.approx(circle.radius, abs=1e-7)
        inside_start = (origin - circle.center).length() < circle.radius
        if not inside_start and t > 1e-6:
            # vor dem Treffer kein Punkt im Kreis
            before = origin + direction * (t * 0.999)
            assert (before - circle.center).length() >= circle.radius - 1e-9
    assert hits > N // 10


def test_point_in_convex_polygon_matches_half_planes() -> None:
    """Punkt-in-Polygon stimmt für konvexe Polygone mit dem Halbebenen-Test überein."""
    rng = random.Random(SEED + 5)
    for _ in range(200):
        center, radius, count = _rand_vec(rng), rng.uniform(0.2, 1.5), rng.randint(3, 9)
        angles = sorted(rng.uniform(0, math.tau) for _ in range(count))
        vertices = tuple(center + Vec2(radius, 0).rotated(a) for a in angles)
        try:
            polygon = Polygon(vertices)
        except ValueError:
            continue
        for _ in range(50):
            p = _rand_vec(rng, 2.5)
            crosses = [(b - a).cross(p - a) for a, b in polygon.edges()]
            if min(abs(c) for c in crosses) < 1e-6:
                continue  # zu nahe am Rand für einen eindeutigen Vergleich
            assert point_in_polygon(p, polygon) == all(c > 0 for c in crosses)


def test_ray_shape_polygon_from_inside_hits_exit() -> None:
    rng = random.Random(SEED + 6)
    box = rectangle(-1.0, -1.0, 2.0, 2.0)
    for _ in range(N):
        origin = Vec2(rng.uniform(-0.99, 0.99), rng.uniform(-0.99, 0.99))
        direction = Vec2(1.0, 0.0).rotated(rng.uniform(0, math.tau))
        t = ray_shape_distance(origin, direction, box)
        assert t is not None and t > 0
        exit_point = origin + direction * t
        assert max(abs(exit_point.x), abs(exit_point.y)) == pytest.approx(1.0, abs=1e-9)


def test_circle_intersects_matches_distance() -> None:
    rng = random.Random(SEED + 7)
    obstacle = Circle(Vec2(0.0, 0.0), 0.5)
    for _ in range(N):
        center, radius = _rand_vec(rng), rng.uniform(0.01, 0.5)
        gap = (center - obstacle.center).length() - (obstacle.radius + radius)
        if abs(gap) < 1e-6:
            continue
        assert circle_intersects(obstacle, center, radius) == (gap < 0)


# --------------------------------------------------------------------------- Regression F-16, F-17


def test_ray_circle_distance_never_negative_near_boundary() -> None:
    """F-16: Ursprünge knapp ausserhalb des Rands liefern nie eine negative Distanz."""
    rng = random.Random(SEED + 8)
    circle = Circle(Vec2(0.3, -0.2), 0.7)
    for _ in range(N):
        normal = Vec2(1.0, 0.0).rotated(rng.uniform(0, math.tau))
        origin = circle.center + normal * (circle.radius + rng.uniform(-2 * EPS, 2 * EPS))
        direction = Vec2(1.0, 0.0).rotated(rng.uniform(0, math.tau))
        result = ray_circle_distance(origin, direction, circle)
        assert result is None or result >= 0.0


def test_ray_circle_distance_regression_case() -> None:
    """F-16: konkreter Fall aus dem Review (vorher -5e-10)."""
    origin = Vec2(1.0 + EPS / 2, 0.0)
    assert ray_circle_distance(origin, Vec2(1.0, 0.0), Circle(Vec2(0.0, 0.0), 1.0)) == 0.0


NAN, INF = float("nan"), float("inf")


@pytest.mark.parametrize(
    ("make", "message"),
    [
        (lambda: Circle(Vec2(0, 0), INF), "Radius muss endlich"),
        (lambda: Circle(Vec2(NAN, 0), 1.0), "Mittelpunkt muss endlich"),
        (lambda: Circle(Vec2(0, -INF), 1.0), "Mittelpunkt muss endlich"),
        (lambda: Polygon((Vec2(0, 0), Vec2(1, 0), Vec2(NAN, 1))), "endlich"),
        (lambda: Polygon((Vec2(0, 0), Vec2(INF, 0), Vec2(0, 1))), "endlich"),
        (lambda: Polygon((Vec2(0, 0), Vec2(1, 0), Vec2(1, 0), Vec2(0, 1))), "doppelte"),
        (lambda: Polygon((Vec2(0, 0), Vec2(1, 1), Vec2(1, 0), Vec2(0, 1))), "keine Fläche"),
        (lambda: Polygon((Vec2(0, 0), Vec2(2, 0), Vec2(2, 2), Vec2(1, -1), Vec2(0, 2))), "überschneidet"),
        (lambda: Polygon((Vec2(0, 0), Vec2(3, 0), Vec2(3, 1), Vec2(1, 0), Vec2(0, 1))), "überschneidet"),
        (lambda: Polygon((Vec2(0, 0), Vec2(2, 0), Vec2(1, 0), Vec2(1, 1))), "überschneidet"),
    ],
)
def test_invalid_shapes_are_rejected(make, message: str) -> None:
    """F-17: unendliche oder NaN-Werte und selbstüberschneidende Polygone werden abgelehnt."""
    with pytest.raises(ValueError, match=message):
        make()


def test_simple_concave_polygons_are_accepted() -> None:
    """Gegenprobe F-17: einfache konkave Polygone (L, U) bleiben gültig."""
    Polygon((Vec2(0, 0), Vec2(2, 0), Vec2(2, 1), Vec2(1, 1), Vec2(1, 2), Vec2(0, 2)))
    Polygon((Vec2(0, 0), Vec2(3, 0), Vec2(3, 2), Vec2(2, 2), Vec2(2, 1), Vec2(1, 1), Vec2(1, 2), Vec2(0, 2)))
