"""Unit-Tests für model.scene_io (M2): Laden, Validierung, verlustfreier Roundtrip."""

from __future__ import annotations

import copy
import json
import math
import random
from pathlib import Path

import pytest

from robiemu.model.environment import Arena, FloorMarking, Obstacle, Scene, example_scene
from robiemu.model.geometry import Circle, Polygon, Pose, Vec2
from robiemu.model.scene_io import SceneFormatError, scene_from_dict, scene_to_dict

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "scenes" / "example.json"


def _json_roundtrip(data: dict) -> dict:
    return json.loads(json.dumps(data, allow_nan=False))


def test_handwritten_json_fixture_loads_as_example_scene() -> None:
    """M2-Abnahme: Szene aus JSON laden (inkl. rect-Kurzform und Standardfarben)."""
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert scene_from_dict(data) == example_scene()


def test_scene_roundtrip_is_lossless() -> None:
    """M2-Abnahme: Laden und wieder Speichern ergibt identische Daten."""
    scene = example_scene()
    data = _json_roundtrip(scene_to_dict(scene))
    assert scene_from_dict(data) == scene
    assert scene_to_dict(scene_from_dict(data)) == data          # kanonisches Dict stabil


def test_random_scenes_roundtrip_through_json() -> None:
    rng = random.Random(20261205)
    for n in range(100):
        obstacles, markings = [], []
        for i in range(rng.randint(0, 5)):
            obstacles.append(Obstacle(f"o{i}", Circle(Vec2(rng.uniform(0, 3), rng.uniform(0, 2)), rng.uniform(0.01, 0.5))))
        for i in range(rng.randint(0, 5)):
            center, radius = Vec2(rng.uniform(0, 3), rng.uniform(0, 2)), rng.uniform(0.05, 0.5)
            angles = sorted(rng.uniform(0, math.tau) for _ in range(rng.randint(3, 8)))
            try:
                polygon = Polygon(tuple(center + Vec2(radius, 0).rotated(a) for a in angles))
            except ValueError:
                continue
            markings.append(FloorMarking(f"m{i}", polygon, f"#{rng.randrange(16**6):06x}"))
        scene = Scene(f"zufall-{n}", Arena(rng.uniform(0.5, 5), rng.uniform(0.5, 5), rng.random() < 0.5),
                      Pose(rng.uniform(0, 3), rng.uniform(0, 2), rng.uniform(-math.pi, math.pi)),
                      tuple(obstacles), tuple(markings), f"#{rng.randrange(16**6):06x}")
        assert scene_from_dict(_json_roundtrip(scene_to_dict(scene))) == scene


def test_defaults_are_applied() -> None:
    scene = scene_from_dict({
        "name": "mini", "arena": {"width": 1, "height": 1},
        "robot_start": {"x": 0.5, "y": 0.5, "heading": 0},
        "obstacles": [{"id": "o", "shape": {"type": "circle", "cx": 0.2, "cy": 0.2, "r": 0.1}}],
        "markings": [{"id": "m", "shape": {"type": "rect", "x": 0, "y": 0, "w": 0.5, "h": 0.5}}],
    })
    assert scene.arena.walls is True
    assert (scene.obstacles[0].color, scene.markings[0].color, scene.floor_color) == ("#9b59b6", "#2ecc71", "#ffffff")


def _valid() -> dict:
    return scene_to_dict(example_scene())


def _set(path: list, value):
    data = _valid()
    target = data
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    return data


@pytest.mark.parametrize(("data", "message"), [
    ({k: v for k, v in _valid().items() if k != "name"}, "Szene: fehlende Felder ['name']"),
    (_set(["arena", "hight"], 1.0), "arena: unbekannte Felder ['hight']"),
    (_set(["arena", "width"], True), "arena.width: Zahl erwartet, erhalten bool"),
    (_set(["arena", "width"], "2"), "arena.width: Zahl erwartet, erhalten str"),
    (_set(["arena", "walls"], 1), "arena.walls: bool erwartet"),
    (_set(["robot_start", "heading"], float("nan")), "robot_start.heading: endliche Zahl erwartet"),
    (_set(["obstacles", 0, "shape", "r"], float("inf")), "obstacles[0].shape.r: endliche Zahl erwartet"),
    (_set(["obstacles", 0, "shape", "type"], "stern"), "obstacles[0].shape.type: unbekannter Formtyp"),
    (_set(["markings", 0, "shape", "points"], [[0, 0], [1, 1], [1, 0], [0, 1]]), "markings[0].shape: Polygon"),
    (_set(["markings", 0, "shape", "points"], [[0, 0], [2, 0], [2, 2], [1, -1], [0, 2]]),
     "markings[0].shape: Polygon überschneidet sich selbst"),
    (_set(["markings", 0, "shape", "points"], [[0, 0], [1, 0, 5], [0, 1]]), "markings[0].shape.points[1]: Punkt"),
    (_set(["markings", 1, "id"], "streifen-1"), "Szene: Objekt-ID nicht eindeutig: 'streifen-1'"),
    (_set(["markings", 0, "color"], "grün"), "Szene: Objekt 'streifen-1': ungültige Farbe"),
    (_set(["obstacles"], {"id": "x"}), "obstacles: list erwartet"),
    (_set(["arena", "width"], 0), "Szene: Spielfeld braucht endliche, positive Masse"),
    ([], "Szene: Objekt erwartet, erhalten list"),
])
def test_invalid_data_is_rejected_with_path(data, message: str) -> None:
    with pytest.raises(SceneFormatError) as info:
        scene_from_dict(data)
    assert str(info.value).startswith(message), str(info.value)


def test_input_is_not_modified() -> None:
    data = _valid()
    original = copy.deepcopy(data)
    scene_from_dict(data)
    assert data == original


@pytest.mark.parametrize("path", [["arena", "width"], ["robot_start", "x"], ["obstacles", 0, "shape", "r"]])
def test_huge_integers_are_rejected_without_overflow(path: list) -> None:
    """F-19: Sehr grosse Ganzzahlen (z. B. lange JSON-Literale) ergeben SceneFormatError statt OverflowError."""
    data = json.loads(json.dumps(_set(path, 10**400)))      # int überlebt JSON unverändert
    with pytest.raises(SceneFormatError, match="ausserhalb des darstellbaren Bereichs"):
        scene_from_dict(data)
