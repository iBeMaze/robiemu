"""Umgebungsmodell (M2): Spielfeld, Hindernisse, Bodenmarkierungen, Szene.

Konventionen:

* SI-Einheiten und mathematisches Koordinatensystem (ADR-15). Das Spielfeld
  belegt das Rechteck [0, width] × [0, height].
* **Hindernisse** (Standardfarbe lila, ENV-02) sind mechanisch wirksam und für
  die Distanzsensoren sichtbar.
* **Bodenmarkierungen** (Standardfarbe grün, ENV-01) wirken nur auf die
  Bodensensoren und sind **keine** Hindernisse.
* Überlagerte Markierungen: Die Reihenfolge in ``Scene.markings`` ist die
  Stapelreihenfolge; die **letzte** Markierung liegt oben und bestimmt die Farbe.
* Szenen sind unveränderlich. Bearbeitungen liefern eine neue Szene.
* Objekt-IDs sind eindeutig über Hindernisse und Markierungen; ``"robot"`` ist
  für den Robi reserviert.
"""

from __future__ import annotations

import functools
import math
import re
from dataclasses import dataclass, replace

from robiemu.model.geometry import (
    Circle,
    Pose,
    Shape,
    Vec2,
    bounding_box,
    contains,
    in_box,
    rectangle,
    rotate_shape,
    shape_center,
    translate_shape,
)

MARKING_GREEN = "#2ecc71"
OBSTACLE_PURPLE = "#9b59b6"
FLOOR_WHITE = "#ffffff"
WALL_THICKNESS = 0.05
"""Dicke der Randwände in m (liegen ausserhalb des Spielfelds)."""
ROBOT_ID = "robot"
"""Reservierte ID für den Robi (wird ab M6 von der Simulation verwendet)."""

_HEX_COLOR = re.compile(r"#[0-9a-fA-F]{6}")


def is_hex_color(text: str) -> bool:
    """Prüft das Farbformat ``#rrggbb``.

    >>> is_hex_color("#2ecc71"), is_hex_color("#2ECC71")
    (True, True)
    >>> is_hex_color("grün"), is_hex_color("#2ecc7"), is_hex_color("2ecc71")
    (False, False, False)
    """
    return isinstance(text, str) and _HEX_COLOR.fullmatch(text) is not None


def _require_color(color: str, what: str) -> None:
    """Wirft ``ValueError`` bei ungültiger Farbe.

    >>> _require_color("#000000", "Test")
    >>> _require_color("rot", "Hindernis 'a'")
    Traceback (most recent call last):
    ...
    ValueError: Hindernis 'a': ungültige Farbe 'rot' (erwartet #rrggbb)
    """
    if not is_hex_color(color):
        raise ValueError(f"{what}: ungültige Farbe {color!r} (erwartet #rrggbb)")


@dataclass(frozen=True)
class Arena:
    """Rechteckiges Spielfeld [0, width] × [0, height] in m, optional mit Randwänden.

    >>> Arena(2.0, 1.5)
    Arena(width=2.0, height=1.5, walls=True)
    >>> Arena(0.0, 1.0)
    Traceback (most recent call last):
    ...
    ValueError: Spielfeld braucht endliche, positive Masse: 0.0 x 1.0
    """

    width: float
    height: float
    walls: bool = True

    def __post_init__(self) -> None:
        """Verlangt endliche, positive Masse.

        >>> Arena(float("inf"), 1.0)
        Traceback (most recent call last):
        ...
        ValueError: Spielfeld braucht endliche, positive Masse: inf x 1.0
        """
        if not all(math.isfinite(v) and v > 0 for v in (self.width, self.height)):
            raise ValueError(f"Spielfeld braucht endliche, positive Masse: {self.width} x {self.height}")

    def wall_shapes(self) -> tuple[Shape, ...]:
        """Vier Randwände ausserhalb des Spielfelds (leer, falls ``walls=False``).

        >>> [shape_center(s).rounded(3) for s in Arena(2.0, 1.0).wall_shapes()]
        [Vec2(x=1.0, y=-0.025), Vec2(x=1.0, y=1.025), Vec2(x=-0.025, y=0.5), Vec2(x=2.025, y=0.5)]
        >>> Arena(2.0, 1.0, walls=False).wall_shapes()
        ()
        """
        if not self.walls:
            return ()
        return _wall_shapes(self.width, self.height)


@functools.lru_cache(maxsize=16)
def _wall_shapes(width: float, height: float) -> tuple[Shape, ...]:
    """Randwände eines Spielfelds, zwischengespeichert (F-20, M8.1).

    Die Formen sind unveränderlich und hängen nur von Breite und Höhe ab. Gleiche
    Masse liefern deshalb dasselbe Tupel, die Polygone werden nur einmal erzeugt
    und validiert.

    >>> _wall_shapes(2.0, 1.0) is _wall_shapes(2.0, 1.0)
    True
    >>> len(_wall_shapes(2.0, 1.0)), _wall_shapes(2.0, 1.0) == _wall_shapes(3.0, 1.0)
    (4, False)
    """
    t, w, h = WALL_THICKNESS, width, height
    return (
        rectangle(-t, -t, w + 2 * t, t),   # Süd
        rectangle(-t, h, w + 2 * t, t),    # Nord
        rectangle(-t, 0.0, t, h),          # West
        rectangle(w, 0.0, t, h),           # Ost
    )


@dataclass(frozen=True)
class Obstacle:
    """Mechanisches Hindernis (Standard: lila).

    >>> Obstacle("zylinder", Circle(Vec2(1.0, 1.0), 0.1)).color
    '#9b59b6'
    """

    id: str
    shape: Shape
    color: str = OBSTACLE_PURPLE


@dataclass(frozen=True)
class FloorMarking:
    """Bodenmarkierung (Standard: grün), nur für die Bodensensoren relevant.

    >>> FloorMarking("streifen", rectangle(1.0, 0.0, 0.1, 0.5)).color
    '#2ecc71'
    """

    id: str
    shape: Shape
    color: str = MARKING_GREEN


SceneObject = Obstacle | FloorMarking


@dataclass(frozen=True)
class Scene:
    """Vollständige, validierte Umgebung inklusive Startpose des Robi.

    >>> scene = Scene("leer", Arena(1.0, 1.0), Pose(0.5, 0.5, 0.0))
    >>> scene.obstacles, scene.markings, scene.floor_color
    ((), (), '#ffffff')
    """

    name: str
    arena: Arena
    robot_start: Pose
    obstacles: tuple[Obstacle, ...] = ()
    markings: tuple[FloorMarking, ...] = ()
    floor_color: str = FLOOR_WHITE

    def __post_init__(self) -> None:
        """Prüft IDs (nicht leer, eindeutig, nicht reserviert), Farben und Startpose.

        >>> c = Circle(Vec2(0.5, 0.5), 0.1)
        >>> Scene("x", Arena(1, 1), Pose(0, 0, 0), (Obstacle("a", c),), (FloorMarking("a", c),))
        Traceback (most recent call last):
        ...
        ValueError: Objekt-ID nicht eindeutig: 'a'
        >>> Scene("x", Arena(1, 1), Pose(0, 0, 0), (Obstacle("robot", c),))
        Traceback (most recent call last):
        ...
        ValueError: Objekt-ID 'robot' ist für den Robi reserviert
        >>> Scene("x", Arena(1, 1), Pose(float("nan"), 0, 0))
        Traceback (most recent call last):
        ...
        ValueError: Startpose muss endlich sein: Pose(x=nan, y=0, heading=0)

        Listen werden in Tupel umgewandelt (F-30): Eine Szene ist danach auch dann
        unveränderlich, wenn sie mit Listen erzeugt wurde.

        >>> objects = [Obstacle("a", c)]
        >>> scene = Scene("x", Arena(1, 1), Pose(0.5, 0.5, 0), objects)
        >>> objects.append(Obstacle("b", c)); type(scene.obstacles).__name__, len(scene.obstacles)
        ('tuple', 1)
        """
        object.__setattr__(self, "obstacles", tuple(self.obstacles))
        object.__setattr__(self, "markings", tuple(self.markings))
        seen: set[str] = set()
        for obj in (*self.obstacles, *self.markings):
            if not isinstance(obj.id, str) or not obj.id:
                raise ValueError(f"Objekt-ID muss ein nicht-leerer Text sein: {obj.id!r}")
            if obj.id == ROBOT_ID:
                raise ValueError(f"Objekt-ID {ROBOT_ID!r} ist für den Robi reserviert")
            if obj.id in seen:
                raise ValueError(f"Objekt-ID nicht eindeutig: {obj.id!r}")
            seen.add(obj.id)
            _require_color(obj.color, f"Objekt {obj.id!r}")
        _require_color(self.floor_color, "Bodenfarbe")
        start = self.robot_start
        if not all(math.isfinite(v) for v in (start.x, start.y, start.heading)):
            raise ValueError(f"Startpose muss endlich sein: {start}")


def floor_color_at(scene: Scene, point: Vec2) -> str:
    """Farbe des Bodens an ``point``: oberste Markierung, sonst die Bodenfarbe.

    >>> scene = example_scene()
    >>> floor_color_at(scene, Vec2(0.3, 0.75))
    '#ffffff'
    >>> floor_color_at(scene, Vec2(1.05, 0.75))
    '#2ecc71'
    >>> floor_color_at(scene, Vec2(1.25, 0.75))
    '#000000'
    """
    for marking in reversed(scene.markings):
        if in_box(point, bounding_box(marking.shape)) and contains(marking.shape, point):   # exakter Vorfilter (M8.1)
            return marking.color
    return scene.floor_color


def obstacle_shapes(scene: Scene) -> tuple[Shape, ...]:
    """Alle mechanisch wirksamen Formen: Hindernisse und Randwände (ohne Markierungen).

    >>> len(obstacle_shapes(example_scene()))
    6
    """
    return tuple(obstacle.shape for obstacle in scene.obstacles) + scene.arena.wall_shapes()


def find_object(scene: Scene, object_id: str) -> SceneObject:
    """Sucht ein Hindernis oder eine Markierung anhand der ID.

    >>> find_object(example_scene(), "zylinder").color
    '#9b59b6'
    >>> find_object(example_scene(), "gibt-es-nicht")
    Traceback (most recent call last):
    ...
    KeyError: "unbekannte Objekt-ID: 'gibt-es-nicht'"
    """
    for obj in (*scene.obstacles, *scene.markings):
        if obj.id == object_id:
            return obj
    raise KeyError(f"unbekannte Objekt-ID: {object_id!r}")


def _updated(objects: tuple, object_id: str, new: SceneObject | None) -> tuple:
    """Ersetzt das Objekt mit ``object_id`` durch ``new`` bzw. entfernt es (``None``).

    >>> c = Circle(Vec2(0.0, 0.0), 1.0)
    >>> [o.id for o in _updated((Obstacle("a", c), Obstacle("b", c)), "a", None)]
    ['b']
    >>> [o.id for o in _updated((Obstacle("a", c), Obstacle("b", c)), "a", Obstacle("z", c))]
    ['z', 'b']
    """
    if new is None:
        return tuple(obj for obj in objects if obj.id != object_id)
    return tuple(new if obj.id == object_id else obj for obj in objects)


def _replace_object(scene: Scene, object_id: str, new: SceneObject | None) -> Scene:
    """Ersetzt (oder entfernt, falls ``new is None``) ein Objekt; Reihenfolge bleibt.

    >>> scene = _replace_object(example_scene(), "mauer", None)
    >>> [o.id for o in scene.obstacles]
    ['zylinder']
    """
    find_object(scene, object_id)  # KeyError bei unbekannter ID
    return replace(
        scene,
        obstacles=_updated(scene.obstacles, object_id, new),
        markings=_updated(scene.markings, object_id, new),
    )


def move_object(scene: Scene, object_id: str, position: Vec2) -> Scene:
    """Verschiebt ein Objekt so, dass sein Bezugspunkt (``shape_center``) auf ``position`` liegt.

    >>> moved = move_object(example_scene(), "zylinder", Vec2(0.5, 0.5))
    >>> find_object(moved, "zylinder").shape.center
    Vec2(x=0.5, y=0.5)
    """
    obj = find_object(scene, object_id)
    offset = position - shape_center(obj.shape)
    return _replace_object(scene, object_id, replace(obj, shape=translate_shape(obj.shape, offset)))


def rotate_object(scene: Scene, object_id: str, angle: float) -> Scene:
    """Dreht ein Objekt um ``angle`` (rad, relativ, gegen den Uhrzeigersinn) um seinen Bezugspunkt.

    >>> rotated = rotate_object(example_scene(), "mauer", math.pi / 2)
    >>> sorted({round(v.y, 3) for v in find_object(rotated, "mauer").shape.vertices})
    [0.175, 0.225]
    """
    obj = find_object(scene, object_id)
    shape = rotate_shape(obj.shape, angle, shape_center(obj.shape))
    return _replace_object(scene, object_id, replace(obj, shape=shape))


def remove_object(scene: Scene, object_id: str) -> Scene:
    """Entfernt ein Hindernis oder eine Markierung (z. B. Hindernis während eines Programms).

    >>> scene = remove_object(example_scene(), "zylinder")
    >>> [o.id for o in scene.obstacles]
    ['mauer']
    >>> remove_object(scene, "zylinder")
    Traceback (most recent call last):
    ...
    KeyError: "unbekannte Objekt-ID: 'zylinder'"
    """
    return _replace_object(scene, object_id, None)


def example_scene() -> Scene:
    """Einfache Beispielszene: Zebrastreifen, überlagerte Markierung, Zylinder, Mauer.

    Die vollständige Szenenauswahl folgt in M12.

    >>> scene = example_scene()
    >>> [m.id for m in scene.markings], [o.id for o in scene.obstacles]
    (['streifen-1', 'streifen-2', 'streifen-3', 'fleck'], ['zylinder', 'mauer'])
    """
    stripes = tuple(
        FloorMarking(f"streifen-{i}", rectangle(x, 0.45, 0.1, 0.6))
        for i, x in enumerate((1.0, 1.2, 1.4), start=1)  # explizit, entspricht 1:1 dem JSON-Fixture
    )
    spot = FloorMarking("fleck", Circle(Vec2(1.25, 0.75), 0.08), color="#000000")  # liegt oben
    return Scene(
        name="beispiel",
        arena=Arena(2.0, 1.5),
        robot_start=Pose(0.3, 0.75, 0.0),
        obstacles=(
            Obstacle("zylinder", Circle(Vec2(1.7, 1.2), 0.1)),
            Obstacle("mauer", rectangle(0.6, 0.0, 0.05, 0.4)),
        ),
        markings=(*stripes, spot),
    )
