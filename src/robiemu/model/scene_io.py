"""Szenen ↔ JSON-kompatible Dictionaries (M2), ohne Datei- oder Netzwerkzugriff.

Format (SI-Einheiten, mathematisches Koordinatensystem, ADR-15)::

    {
      "name": "beispiel",
      "arena": {"width": 2.0, "height": 1.5, "walls": true},
      "robot_start": {"x": 0.3, "y": 0.75, "heading": 0.0},
      "floor_color": "#ffffff",
      "obstacles": [{"id": "zylinder", "color": "#9b59b6",
                     "shape": {"type": "circle", "cx": 1.7, "cy": 1.2, "r": 0.1}}],
      "markings":  [{"id": "streifen-1", "color": "#2ecc71",
                     "shape": {"type": "polygon", "points": [[1.0, 0.45], [1.1, 0.45], [1.1, 1.05]]}}]
    }

Regeln:

* Pflichtfelder: ``name``, ``arena`` (``width``, ``height``), ``robot_start``.
  Optional mit Standardwert: ``arena.walls`` (true), ``floor_color`` (weiss),
  ``obstacles``/``markings`` (leer), ``color`` (lila bzw. grün).
* Unbekannte Felder sind Fehler (Tippfehler fallen sofort auf).
* Zahlen müssen endlich sein; ``true``/``false`` gelten nicht als Zahlen.
* ``{"type": "rect", "x", "y", "w", "h"}`` ist als Eingabe erlaubt und wird zu
  einem Polygon normalisiert. Die Ausgabe kennt nur ``circle`` und ``polygon``.
* Roundtrip: ``scene_from_dict(scene_to_dict(s)) == s``; kanonische Dicts
  (Ausgabe von :func:`scene_to_dict`) bleiben unverändert.
"""

from __future__ import annotations

import math
from typing import Any

from robiemu.model.environment import (
    FLOOR_WHITE,
    MARKING_GREEN,
    OBSTACLE_PURPLE,
    Arena,
    FloorMarking,
    Obstacle,
    Scene,
)
from robiemu.model.geometry import Circle, Polygon, Pose, Shape, Vec2, rectangle

Data = dict[str, Any]


class SceneFormatError(ValueError):
    """Ungültige Szenendaten; die Meldung beginnt mit dem Pfad zum Fehler.

    >>> isinstance(SceneFormatError("arena.width: Zahl erwartet"), ValueError)
    True
    """


# --------------------------------------------------------------------------- Ausgabe


def _shape_to_dict(shape: Shape) -> Data:
    """Form → Dict.

    >>> _shape_to_dict(Circle(Vec2(1.0, 2.0), 0.5))
    {'type': 'circle', 'cx': 1.0, 'cy': 2.0, 'r': 0.5}
    >>> _shape_to_dict(rectangle(0.0, 0.0, 1.0, 1.0))["points"]
    [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]]
    """
    if isinstance(shape, Circle):
        return {"type": "circle", "cx": shape.center.x, "cy": shape.center.y, "r": shape.radius}
    return {"type": "polygon", "points": [[v.x, v.y] for v in shape.vertices]}


def _objects_to_list(items: tuple) -> list[Data]:
    """Hindernisse bzw. Markierungen → Liste von Dicts.

    >>> _objects_to_list((Obstacle("a", Circle(Vec2(0.0, 0.0), 1.0)),))
    [{'id': 'a', 'color': '#9b59b6', 'shape': {'type': 'circle', 'cx': 0.0, 'cy': 0.0, 'r': 1.0}}]
    """
    return [{"id": o.id, "color": o.color, "shape": _shape_to_dict(o.shape)} for o in items]


def scene_to_dict(scene: Scene) -> Data:
    """Szene → kanonisches, JSON-kompatibles Dict (alle Felder explizit).

    >>> data = scene_to_dict(Scene("leer", Arena(1.0, 2.0), Pose(0.5, 0.5, 0.0)))
    >>> data["arena"], data["robot_start"], data["obstacles"]
    ({'width': 1.0, 'height': 2.0, 'walls': True}, {'x': 0.5, 'y': 0.5, 'heading': 0.0}, [])
    """
    return {
        "name": scene.name,
        "arena": {"width": scene.arena.width, "height": scene.arena.height, "walls": scene.arena.walls},
        "robot_start": {"x": scene.robot_start.x, "y": scene.robot_start.y, "heading": scene.robot_start.heading},
        "floor_color": scene.floor_color,
        "obstacles": _objects_to_list(scene.obstacles),
        "markings": _objects_to_list(scene.markings),
    }


# --------------------------------------------------------------------------- Eingabe


def _fields(data: Any, path: str, required: set[str], optional: set[str] = frozenset()) -> Data:
    """Prüft, dass ``data`` ein Dict mit genau den erlaubten Feldern ist.

    >>> _fields({"a": 1}, "x", {"a"})
    {'a': 1}
    >>> try:
    ...     _fields({"a": 1, "z": 2}, "x", {"a"})
    ... except SceneFormatError as exc:
    ...     print(exc)
    x: unbekannte Felder ['z']
    >>> try:
    ...     _fields([], "x", {"a"})
    ... except SceneFormatError as exc:
    ...     print(exc)
    x: Objekt erwartet, erhalten list
    """
    if not isinstance(data, dict):
        raise SceneFormatError(f"{path}: Objekt erwartet, erhalten {type(data).__name__}")
    missing = sorted(required - data.keys())
    unknown = sorted(data.keys() - required - optional)
    if missing:
        raise SceneFormatError(f"{path}: fehlende Felder {missing}")
    if unknown:
        raise SceneFormatError(f"{path}: unbekannte Felder {unknown}")
    return data


def _number(value: Any, path: str) -> float:
    """Liest eine endliche Zahl (``bool`` ist keine Zahl).

    >>> _number(2, "x"), _number(0.5, "x")
    (2.0, 0.5)
    >>> try:
    ...     _number(True, "arena.width")
    ... except SceneFormatError as exc:
    ...     print(exc)
    arena.width: Zahl erwartet, erhalten bool
    >>> try:
    ...     _number(float("nan"), "r")
    ... except SceneFormatError as exc:
    ...     print(exc)
    r: endliche Zahl erwartet, erhalten nan

    Zu grosse Ganzzahlen (z. B. aus langen JSON-Literalen) werden abgelehnt (F-19):

    >>> try:
    ...     _number(10**400, "arena.width")
    ... except SceneFormatError as exc:
    ...     print(exc)
    arena.width: Zahl ausserhalb des darstellbaren Bereichs
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SceneFormatError(f"{path}: Zahl erwartet, erhalten {type(value).__name__}")
    try:
        number = float(value)
    except OverflowError:
        raise SceneFormatError(f"{path}: Zahl ausserhalb des darstellbaren Bereichs") from None
    if not math.isfinite(number):
        raise SceneFormatError(f"{path}: endliche Zahl erwartet, erhalten {value}")
    return number


def _typed(value: Any, kind: type, path: str) -> Any:
    """Prüft den Typ eines Werts (z. B. Text oder Wahrheitswert).

    >>> _typed("abc", str, "name")
    'abc'
    >>> try:
    ...     _typed(1, bool, "arena.walls")
    ... except SceneFormatError as exc:
    ...     print(exc)
    arena.walls: bool erwartet, erhalten int
    """
    if not isinstance(value, kind):
        raise SceneFormatError(f"{path}: {kind.__name__} erwartet, erhalten {type(value).__name__}")
    return value


def _point(value: Any, path: str) -> Vec2:
    """Liest einen Punkt ``[x, y]``.

    >>> _point([1, 2.5], "p")
    Vec2(x=1.0, y=2.5)
    >>> try:
    ...     _point([1, 2, 3], "p")
    ... except SceneFormatError as exc:
    ...     print(exc)
    p: Punkt [x, y] erwartet
    """
    if not isinstance(value, list) or len(value) != 2:
        raise SceneFormatError(f"{path}: Punkt [x, y] erwartet")
    return Vec2(_number(value[0], f"{path}[0]"), _number(value[1], f"{path}[1]"))


def _shape_from_dict(data: Any, path: str) -> Shape:
    """Dict → Form (``circle``, ``polygon`` oder ``rect`` → Polygon).

    >>> _shape_from_dict({"type": "circle", "cx": 1, "cy": 2, "r": 0.5}, "s")
    Circle(center=Vec2(x=1.0, y=2.0), radius=0.5)
    >>> len(_shape_from_dict({"type": "rect", "x": 0, "y": 0, "w": 1, "h": 2}, "s").vertices)
    4
    >>> try:
    ...     _shape_from_dict({"type": "stern"}, "s")
    ... except SceneFormatError as exc:
    ...     print(exc)
    s.type: unbekannter Formtyp 'stern'
    >>> try:
    ...     _shape_from_dict({"type": "circle", "cx": 0, "cy": 0, "r": -1}, "s")
    ... except SceneFormatError as exc:
    ...     print(exc)
    s: Radius muss positiv sein: -1.0
    """
    kind = _fields(data, path, {"type"}, {"cx", "cy", "r", "points", "x", "y", "w", "h"})["type"]
    try:
        if kind == "circle":
            d = _fields(data, path, {"type", "cx", "cy", "r"})
            center = Vec2(_number(d["cx"], f"{path}.cx"), _number(d["cy"], f"{path}.cy"))
            return Circle(center, _number(d["r"], f"{path}.r"))
        if kind == "polygon":
            points = _typed(_fields(data, path, {"type", "points"})["points"], list, f"{path}.points")
            return Polygon(tuple(_point(p, f"{path}.points[{i}]") for i, p in enumerate(points)))
        if kind == "rect":
            d = _fields(data, path, {"type", "x", "y", "w", "h"})
            x, y, w, h = (_number(d[k], f"{path}.{k}") for k in ("x", "y", "w", "h"))
            return rectangle(x, y, w, h)
    except SceneFormatError:
        raise
    except ValueError as exc:  # Geometrie-Validierung (F-17)
        raise SceneFormatError(f"{path}: {exc}") from None
    raise SceneFormatError(f"{path}.type: unbekannter Formtyp {kind!r}")


def _objects_from_list(data: Any, path: str, cls: type, default_color: str) -> tuple:
    """Liest eine Liste von Hindernissen bzw. Markierungen.

    >>> _objects_from_list([{"id": "a", "shape": {"type": "circle", "cx": 0, "cy": 0, "r": 1}}],
    ...                    "obstacles", Obstacle, OBSTACLE_PURPLE)[0].color
    '#9b59b6'
    """
    items = _typed(data, list, path)
    result = []
    for i, item in enumerate(items):
        p = f"{path}[{i}]"
        d = _fields(item, p, {"id", "shape"}, {"color"})
        result.append(cls(
            id=_typed(d["id"], str, f"{p}.id"),
            shape=_shape_from_dict(d["shape"], f"{p}.shape"),
            color=_typed(d.get("color", default_color), str, f"{p}.color"),
        ))
    return tuple(result)


def scene_from_dict(data: Any) -> Scene:
    """Dict → validierte Szene; Fehler als :class:`SceneFormatError` mit Pfad.

    >>> scene = scene_from_dict({"name": "mini", "arena": {"width": 1, "height": 1},
    ...                          "robot_start": {"x": 0.5, "y": 0.5, "heading": 0}})
    >>> scene.arena, scene.floor_color
    (Arena(width=1.0, height=1.0, walls=True), '#ffffff')
    >>> try:
    ...     scene_from_dict({"name": "x", "arena": {"width": 1, "height": 1},
    ...                      "robot_start": {"x": 0, "y": 0, "heading": 0},
    ...                      "obstacles": [{"id": "robot", "shape": {"type": "circle", "cx": 0, "cy": 0, "r": 1}}]})
    ... except SceneFormatError as exc:
    ...     print(exc)
    Szene: Objekt-ID 'robot' ist für den Robi reserviert
    """
    d = _fields(data, "Szene", {"name", "arena", "robot_start"}, {"floor_color", "obstacles", "markings"})
    arena = _fields(d["arena"], "arena", {"width", "height"}, {"walls"})
    start = _fields(d["robot_start"], "robot_start", {"x", "y", "heading"})
    try:
        return Scene(
            name=_typed(d["name"], str, "name"),
            arena=Arena(
                _number(arena["width"], "arena.width"),
                _number(arena["height"], "arena.height"),
                _typed(arena.get("walls", True), bool, "arena.walls"),
            ),
            robot_start=Pose(*(_number(start[k], f"robot_start.{k}") for k in ("x", "y", "heading"))),
            obstacles=_objects_from_list(d.get("obstacles", []), "obstacles", Obstacle, OBSTACLE_PURPLE),
            markings=_objects_from_list(d.get("markings", []), "markings", FloorMarking, MARKING_GREEN),
            floor_color=_typed(d.get("floor_color", FLOOR_WHITE), str, "floor_color"),
        )
    except SceneFormatError:
        raise
    except ValueError as exc:  # fachliche Validierung von Arena und Scene
        raise SceneFormatError(f"Szene: {exc}") from None
