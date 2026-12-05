"""Unit-Tests für model.environment (M2)."""

from __future__ import annotations

import math
from dataclasses import replace

import pytest

from robiemu.model.environment import (
    MARKING_GREEN,
    OBSTACLE_PURPLE,
    WALL_THICKNESS,
    Arena,
    FloorMarking,
    Obstacle,
    Scene,
    example_scene,
    find_object,
    floor_color_at,
    move_object,
    obstacle_shapes,
    remove_object,
    rotate_object,
)
from robiemu.model.geometry import Circle, Pose, Vec2, circle_intersects, contains, rectangle


def _scene_with(markings: tuple[FloorMarking, ...] = (), obstacles: tuple[Obstacle, ...] = ()) -> Scene:
    return Scene("test", Arena(2.0, 1.0), Pose(0.5, 0.5, 0.0), obstacles, markings)


# --------------------------------------------------------------------------- Bodenfarbe


def test_topmost_marking_determines_floor_color() -> None:
    lower = FloorMarking("unten", rectangle(0.0, 0.0, 1.0, 1.0), "#00ff00")
    upper = FloorMarking("oben", Circle(Vec2(0.5, 0.5), 0.2), "#000000")
    point = Vec2(0.5, 0.5)
    assert floor_color_at(_scene_with((lower, upper)), point) == "#000000"
    assert floor_color_at(_scene_with((upper, lower)), point) == "#00ff00"   # Reihenfolge zählt
    assert floor_color_at(_scene_with((lower, upper)), Vec2(0.9, 0.9)) == "#00ff00"


def test_floor_color_boundaries_and_outside() -> None:
    scene = _scene_with((FloorMarking("m", rectangle(0.0, 0.0, 1.0, 1.0)),))
    assert floor_color_at(scene, Vec2(1.0, 0.5)) == MARKING_GREEN      # Rand zählt dazu
    assert floor_color_at(scene, Vec2(1.0 + 1e-6, 0.5)) == "#ffffff"
    assert floor_color_at(scene, Vec2(-5.0, -5.0)) == "#ffffff"        # ausserhalb des Spielfelds


# --------------------------------------------------------------------------- Hindernisse und Wände


def test_markings_are_not_obstacles() -> None:
    scene = _scene_with(
        markings=(FloorMarking("m", Circle(Vec2(1.0, 0.5), 0.3)),),
        obstacles=(Obstacle("o", Circle(Vec2(0.2, 0.2), 0.1)),),
    )
    shapes = obstacle_shapes(scene)
    assert len(shapes) == 1 + 4
    assert not any(contains(shape, Vec2(1.0, 0.5)) for shape in shapes)


def test_walls_enclose_arena_without_overlapping_it() -> None:
    arena = Arena(2.0, 1.0)
    walls = arena.wall_shapes()
    assert len(walls) == 4
    outside = [Vec2(1.0, -WALL_THICKNESS / 2), Vec2(1.0, 1.0 + WALL_THICKNESS / 2),
               Vec2(-WALL_THICKNESS / 2, 0.5), Vec2(2.0 + WALL_THICKNESS / 2, 0.5),
               Vec2(-WALL_THICKNESS / 2, -WALL_THICKNESS / 2)]                     # auch die Ecke
    for point in outside:
        assert any(contains(wall, point) for wall in walls), point
    assert not any(contains(wall, Vec2(1.0, 0.5)) for wall in walls)
    # Ein Robi, der die Wand innen genau berührt, kollidiert nicht (Semantik aus M1)
    assert not any(circle_intersects(wall, Vec2(0.1, 0.5), 0.1) for wall in walls)
    assert any(circle_intersects(wall, Vec2(0.09, 0.5), 0.1) for wall in walls)


def test_arena_without_walls() -> None:
    assert Arena(1.0, 1.0, walls=False).wall_shapes() == ()


# --------------------------------------------------------------------------- Bearbeitung


def test_move_object_translates_shape_and_keeps_original() -> None:
    scene = example_scene()
    moved = move_object(scene, "mauer", Vec2(1.0, 1.0))
    old, new = find_object(scene, "mauer").shape, find_object(moved, "mauer").shape
    offsets = {(n - o).rounded() for o, n in zip(old.vertices, new.vertices)}
    assert len(offsets) == 1                                 # reine Verschiebung
    assert find_object(scene, "mauer").shape == old          # Original unverändert
    marking = move_object(scene, "fleck", Vec2(0.2, 0.2))    # auch Markierungen
    assert (find_object(marking, "fleck").shape.center - Vec2(0.2, 0.2)).length() < 1e-12  # Gleitkomma


def test_rotate_object_about_center() -> None:
    scene = example_scene()
    circle_rotated = rotate_object(scene, "zylinder", 1.0)
    assert find_object(circle_rotated, "zylinder") == find_object(scene, "zylinder")
    full_turn = rotate_object(scene, "mauer", math.tau)
    for a, b in zip(find_object(scene, "mauer").shape.vertices, find_object(full_turn, "mauer").shape.vertices):
        assert (a - b).length() < 1e-12


def test_remove_object_keeps_order_and_ids() -> None:
    scene = remove_object(example_scene(), "streifen-2")
    assert [m.id for m in scene.markings] == ["streifen-1", "streifen-3", "fleck"]
    assert len(scene.obstacles) == 2


@pytest.mark.parametrize("operation", [
    lambda s: move_object(s, "fehlt", Vec2(0, 0)),
    lambda s: rotate_object(s, "fehlt", 1.0),
    lambda s: remove_object(s, "fehlt"),
    lambda s: find_object(s, "fehlt"),
])
def test_unknown_id_raises_key_error(operation) -> None:
    with pytest.raises(KeyError, match="unbekannte Objekt-ID"):
        operation(example_scene())


# --------------------------------------------------------------------------- Validierung


CIRCLE = Circle(Vec2(0.5, 0.5), 0.1)


@pytest.mark.parametrize(("make", "message"), [
    (lambda: _scene_with((FloorMarking("x", CIRCLE),), (Obstacle("x", CIRCLE),)), "nicht eindeutig"),
    (lambda: _scene_with((FloorMarking("a", CIRCLE), FloorMarking("a", CIRCLE))), "nicht eindeutig"),
    (lambda: _scene_with(obstacles=(Obstacle("", CIRCLE),)), "nicht-leerer Text"),
    (lambda: _scene_with(obstacles=(Obstacle("robot", CIRCLE),)), "reserviert"),
    (lambda: _scene_with(obstacles=(Obstacle("o", CIRCLE, "lila"),)), "ungültige Farbe"),
    (lambda: replace(_scene_with(), floor_color="#fff"), "ungültige Farbe"),
    (lambda: replace(_scene_with(), robot_start=Pose(0.0, math.inf, 0.0)), "Startpose"),
    (lambda: Arena(1.0, -1.0), "positive Masse"),
])
def test_invalid_scenes_are_rejected(make, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        make()


def test_example_scene_uses_required_colors() -> None:
    """ENV-01/ENV-02: grüne Markierungen, lila Hindernisse (Standardfarben)."""
    scene = example_scene()
    assert all(o.color == OBSTACLE_PURPLE for o in scene.obstacles)
    assert [m.color for m in scene.markings[:3]] == [MARKING_GREEN] * 3
