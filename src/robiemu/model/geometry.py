"""Geometrische Grundfunktionen des Models (M1).

Konventionen (ADR-15):

* SI-Einheiten: Längen in m, Winkel in rad.
* Mathematisches Koordinatensystem: x nach rechts, y nach oben, Winkel 0 zeigt
  nach +x, positive Winkel drehen **gegen** den Uhrzeigersinn.
* Vergleiche verwenden die Toleranz :data:`EPS`.

Festgelegte Semantik der Grenzfälle:

* Richtungsvektor der Länge 0 → ``ValueError``.
* Punkte auf dem Rand gelten als *enthalten*.
* Strahlen liefern die Distanz zum **nächsten Randpunkt in Strahlrichtung**
  (Tangenten zählen als Treffer). Liegt der Ursprung in einer Form, ist das der
  Austrittspunkt; liegt er auf dem Rand, ist die Distanz 0.
* :func:`circle_intersects` verlangt eine echte Überlappung; reine Berührung
  ist keine Kollision.
* Formen werden beim Erzeugen validiert (F-17): Koordinaten und Radien sind
  endlich, Polygone sind einfach (keine Selbstüberschneidung, keine doppelten
  Ecken) und haben eine Fläche.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

EPS = 1e-9
"""Toleranz für geometrische Vergleiche (in m bzw. m²)."""


def finite_number(value: object, name: str) -> float:
    """Prüft, dass ``value`` eine echte, endliche Zahl ist, und liefert sie als ``float`` (F-29).

    ``bool`` und Texte (auch numerische wie ``"0.5"``) sind keine Zahlen. Zu
    grosse Ganzzahlen, z. B. aus langen JSON-Literalen, werden mit
    ``ValueError`` abgelehnt statt mit ``OverflowError``.

    >>> finite_number(2, "x"), finite_number(-0.5, "x")
    (2.0, -0.5)
    >>> for bad in (True, "0.5", None, float("nan"), float("inf"), 10**400):
    ...     try:
    ...         finite_number(bad, "x")
    ...     except ValueError as exc:
    ...         print(exc)
    x muss eine Zahl sein, erhalten bool: True
    x muss eine Zahl sein, erhalten str: '0.5'
    x muss eine Zahl sein, erhalten NoneType: None
    x muss endlich sein: nan
    x muss endlich sein: inf
    x muss endlich sein: Zahl zu gross
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} muss eine Zahl sein, erhalten {type(value).__name__}: {value!r}")
    try:
        number = float(value)
    except OverflowError:
        raise ValueError(f"{name} muss endlich sein: Zahl zu gross") from None
    if not math.isfinite(number):
        raise ValueError(f"{name} muss endlich sein: {number}")
    return number


@dataclass(frozen=True, slots=True)
class Vec2:
    """Zweidimensionaler Vektor bzw. Punkt (Komponenten in m).

    >>> Vec2(1.0, 2.0)
    Vec2(x=1.0, y=2.0)
    """

    x: float
    y: float

    def __add__(self, other: Vec2) -> Vec2:
        """Vektoraddition.

        >>> Vec2(1.0, 2.0) + Vec2(0.5, -1.0)
        Vec2(x=1.5, y=1.0)
        """
        return Vec2(self.x + other.x, self.y + other.y)

    def __sub__(self, other: Vec2) -> Vec2:
        """Vektorsubtraktion.

        >>> Vec2(1.0, 2.0) - Vec2(0.5, -1.0)
        Vec2(x=0.5, y=3.0)
        """
        return Vec2(self.x - other.x, self.y - other.y)

    def __mul__(self, factor: float) -> Vec2:
        """Multiplikation mit einem Skalar.

        >>> Vec2(1.0, -2.0) * 0.5
        Vec2(x=0.5, y=-1.0)
        """
        return Vec2(self.x * factor, self.y * factor)

    def __neg__(self) -> Vec2:
        """Gegenvektor.

        >>> -Vec2(1.0, -2.0)
        Vec2(x=-1.0, y=2.0)
        """
        return Vec2(-self.x, -self.y)

    def dot(self, other: Vec2) -> float:
        """Skalarprodukt.

        >>> Vec2(1.0, 2.0).dot(Vec2(3.0, 4.0))
        11.0
        >>> Vec2(1.0, 0.0).dot(Vec2(0.0, 1.0))
        0.0
        """
        return self.x * other.x + self.y * other.y

    def cross(self, other: Vec2) -> float:
        """z-Komponente des Kreuzprodukts; positiv, wenn ``other`` links liegt.

        >>> Vec2(1.0, 0.0).cross(Vec2(0.0, 1.0))
        1.0
        >>> Vec2(1.0, 0.0).cross(Vec2(0.0, -1.0))
        -1.0
        >>> Vec2(2.0, 2.0).cross(Vec2(1.0, 1.0))
        0.0
        """
        return self.x * other.y - self.y * other.x

    def length(self) -> float:
        """Euklidische Länge.

        >>> Vec2(3.0, 4.0).length()
        5.0
        >>> Vec2(0.0, 0.0).length()
        0.0
        """
        return math.hypot(self.x, self.y)

    def normalized(self) -> Vec2:
        """Einheitsvektor gleicher Richtung; ``ValueError`` beim Nullvektor.

        >>> Vec2(3.0, 4.0).normalized()
        Vec2(x=0.6, y=0.8)
        >>> Vec2(0.0, 0.0).normalized()
        Traceback (most recent call last):
        ...
        ValueError: Nullvektor hat keine Richtung
        """
        length = self.length()
        if length <= EPS:
            raise ValueError("Nullvektor hat keine Richtung")
        return Vec2(self.x / length, self.y / length)

    def rotated(self, angle: float) -> Vec2:
        """Dreht den Vektor um ``angle`` (rad, gegen den Uhrzeigersinn).

        >>> Vec2(1.0, 0.0).rotated(math.pi / 2).rounded()
        Vec2(x=0.0, y=1.0)
        >>> Vec2(1.0, 0.0).rotated(-math.pi / 2).rounded()
        Vec2(x=0.0, y=-1.0)
        """
        cos_a, sin_a = math.cos(angle), math.sin(angle)
        return Vec2(self.x * cos_a - self.y * sin_a, self.x * sin_a + self.y * cos_a)

    def rounded(self, ndigits: int = 9) -> Vec2:
        """Rundet beide Komponenten (``-0.0`` wird zu ``0.0``), z. B. für Ausgaben.

        >>> Vec2(6.1e-17, -1e-17).rounded()
        Vec2(x=0.0, y=0.0)
        >>> Vec2(0.123456, 1.0).rounded(3)
        Vec2(x=0.123, y=1.0)
        """
        return Vec2(round(self.x, ndigits) + 0.0, round(self.y, ndigits) + 0.0)

    def is_finite(self) -> bool:
        """Prüft, ob beide Komponenten endlich sind (kein ``nan``, kein ``inf``).

        >>> Vec2(1.0, -2.0).is_finite()
        True
        >>> Vec2(float("nan"), 0.0).is_finite(), Vec2(0.0, float("inf")).is_finite()
        (False, False)
        """
        return math.isfinite(self.x) and math.isfinite(self.y)


def unit_vector(angle: float) -> Vec2:
    """Einheitsvektor in Richtung ``angle`` (rad).

    >>> unit_vector(0.0)
    Vec2(x=1.0, y=0.0)
    >>> unit_vector(math.pi / 2).rounded()
    Vec2(x=0.0, y=1.0)
    """
    return Vec2(math.cos(angle), math.sin(angle))


def normalize_angle(angle: float) -> float:
    """Normiert einen Winkel auf das Intervall (−π, π].

    >>> normalize_angle(0.0)
    0.0
    >>> round(normalize_angle(3 * math.pi / 2), 9) == round(-math.pi / 2, 9)
    True
    >>> normalize_angle(-math.pi) == math.pi
    True
    >>> normalize_angle(math.pi) == math.pi
    True
    """
    wrapped = math.remainder(angle, math.tau)
    return math.pi if wrapped <= -math.pi else wrapped


@dataclass(frozen=True, slots=True)
class Pose:
    """Lage im Raum: Position (m) und Ausrichtung ``heading`` (rad).

    >>> Pose(1.0, 2.0, 0.0).position
    Vec2(x=1.0, y=2.0)
    """

    x: float
    y: float
    heading: float

    @property
    def position(self) -> Vec2:
        """Position als Vektor.

        >>> Pose(0.5, -0.5, 1.0).position
        Vec2(x=0.5, y=-0.5)
        """
        return Vec2(self.x, self.y)

    def to_world(self, local: Vec2) -> Vec2:
        """Rechnet einen Punkt aus Robi-Koordinaten in Weltkoordinaten um.

        Robi-Koordinaten: x zeigt in Fahrtrichtung, y nach links.

        >>> Pose(1.0, 1.0, math.pi / 2).to_world(Vec2(0.1, 0.0)).rounded()
        Vec2(x=1.0, y=1.1)
        >>> Pose(1.0, 1.0, 0.0).to_world(Vec2(0.0, 0.0))
        Vec2(x=1.0, y=1.0)
        """
        return self.position + local.rotated(self.heading)

    def to_local(self, world: Vec2) -> Vec2:
        """Rechnet einen Punkt aus Weltkoordinaten in Robi-Koordinaten um.

        >>> Pose(1.0, 1.0, math.pi / 2).to_local(Vec2(1.0, 1.1)).rounded()
        Vec2(x=0.1, y=0.0)
        """
        return (world - self.position).rotated(-self.heading)


@dataclass(frozen=True, slots=True)
class Circle:
    """Kreis mit Mittelpunkt (m) und Radius > 0 (m).

    >>> Circle(Vec2(0.0, 0.0), 0.5).radius
    0.5
    >>> Circle(Vec2(0.0, 0.0), 0.0)
    Traceback (most recent call last):
    ...
    ValueError: Radius muss positiv sein: 0.0
    """

    center: Vec2
    radius: float

    def __post_init__(self) -> None:
        """Verlangt einen endlichen Mittelpunkt und einen endlichen Radius > 0 (F-17).

        >>> Circle(Vec2(0.0, 0.0), float("nan"))
        Traceback (most recent call last):
        ...
        ValueError: Radius muss positiv sein: nan
        >>> Circle(Vec2(0.0, 0.0), float("inf"))
        Traceback (most recent call last):
        ...
        ValueError: Radius muss endlich sein: inf
        >>> Circle(Vec2(float("nan"), 0.0), 1.0)
        Traceback (most recent call last):
        ...
        ValueError: Mittelpunkt muss endlich sein: Vec2(x=nan, y=0.0)
        """
        if not self.radius > 0:
            raise ValueError(f"Radius muss positiv sein: {self.radius}")
        if not math.isfinite(self.radius):
            raise ValueError(f"Radius muss endlich sein: {self.radius}")
        if not self.center.is_finite():
            raise ValueError(f"Mittelpunkt muss endlich sein: {self.center}")


def signed_area(vertices: tuple[Vec2, ...]) -> float:
    """Vorzeichenbehaftete Fläche (Gaussche Trapezformel); positiv gegen den Uhrzeigersinn.

    >>> signed_area((Vec2(0.0, 0.0), Vec2(1.0, 0.0), Vec2(0.0, 1.0)))
    0.5
    >>> signed_area((Vec2(0.0, 0.0), Vec2(0.0, 1.0), Vec2(1.0, 0.0)))
    -0.5
    """
    pairs = zip(vertices, vertices[1:] + vertices[:1])
    return sum(a.cross(b) for a, b in pairs) / 2


@dataclass(frozen=True, slots=True)
class Polygon:
    """Einfaches Polygon (konvex oder konkav) aus mindestens drei Ecken.

    >>> len(Polygon((Vec2(0.0, 0.0), Vec2(1.0, 0.0), Vec2(0.0, 1.0))).vertices)
    3
    """

    vertices: tuple[Vec2, ...]

    def __post_init__(self) -> None:
        """Verlangt ≥ 3 endliche, verschiedene Ecken, Fläche ≠ 0 und keine Selbstüberschneidung.

        >>> Polygon((Vec2(0.0, 0.0), Vec2(1.0, 0.0)))
        Traceback (most recent call last):
        ...
        ValueError: Polygon braucht mindestens 3 Ecken, erhalten: 2
        >>> Polygon((Vec2(0.0, 0.0), Vec2(1.0, 0.0), Vec2(float("inf"), 1.0)))
        Traceback (most recent call last):
        ...
        ValueError: Polygon-Ecken müssen endlich sein
        >>> Polygon((Vec2(0.0, 0.0), Vec2(1.0, 0.0), Vec2(1.0, 0.0), Vec2(0.0, 1.0)))
        Traceback (most recent call last):
        ...
        ValueError: Polygon hat doppelte aufeinanderfolgende Ecken
        >>> Polygon((Vec2(0.0, 0.0), Vec2(1.0, 0.0), Vec2(2.0, 0.0)))
        Traceback (most recent call last):
        ...
        ValueError: Polygon hat keine Fläche
        >>> Polygon((Vec2(0, 0), Vec2(2, 0), Vec2(2, 2), Vec2(1, -1), Vec2(0, 2)))
        Traceback (most recent call last):
        ...
        ValueError: Polygon überschneidet sich selbst

        Eine Eckenliste wird in ein Tupel umgewandelt (F-30):

        >>> type(Polygon([Vec2(0, 0), Vec2(1, 0), Vec2(0, 1)]).vertices).__name__
        'tuple'
        """
        object.__setattr__(self, "vertices", tuple(self.vertices))
        if len(self.vertices) < 3:
            raise ValueError(f"Polygon braucht mindestens 3 Ecken, erhalten: {len(self.vertices)}")
        if not all(vertex.is_finite() for vertex in self.vertices):
            raise ValueError("Polygon-Ecken müssen endlich sein")
        if any((b - a).length() <= EPS for a, b in self.edges()):
            raise ValueError("Polygon hat doppelte aufeinanderfolgende Ecken")
        if abs(signed_area(self.vertices)) <= EPS:
            raise ValueError("Polygon hat keine Fläche")
        if not is_simple_polygon(self.vertices):
            raise ValueError("Polygon überschneidet sich selbst")

    def edges(self) -> list[tuple[Vec2, Vec2]]:
        """Kanten als Punktpaare, inklusive der schliessenden Kante.

        >>> [(a.x, b.x) for a, b in Polygon((Vec2(0, 0), Vec2(1, 0), Vec2(0, 1))).edges()]
        [(0, 1), (1, 0), (0, 0)]
        """
        return list(zip(self.vertices, self.vertices[1:] + self.vertices[:1]))


Shape = Circle | Polygon
"""Formen für Hindernisse und Bodenmarkierungen."""


def segments_intersect(a: Vec2, b: Vec2, c: Vec2, d: Vec2) -> bool:
    """Prüft, ob sich die Strecken ``a``–``b`` und ``c``–``d`` schneiden oder berühren.

    >>> segments_intersect(Vec2(0, 0), Vec2(2, 2), Vec2(0, 2), Vec2(2, 0))
    True
    >>> segments_intersect(Vec2(0, 0), Vec2(1, 0), Vec2(1, 0), Vec2(1, 1))
    True
    >>> segments_intersect(Vec2(0, 0), Vec2(1, 0), Vec2(0, 1), Vec2(1, 1))
    False
    >>> segments_intersect(Vec2(0, 0), Vec2(2, 0), Vec2(1, 0), Vec2(3, 0))
    True
    >>> segments_intersect(Vec2(0, 0), Vec2(1, 0), Vec2(2, 0), Vec2(3, 0))
    False
    """
    d1, d2 = (b - a).cross(c - a), (b - a).cross(d - a)
    d3, d4 = (d - c).cross(a - c), (d - c).cross(b - c)
    if ((d1 > EPS and d2 < -EPS) or (d1 < -EPS and d2 > EPS)) and (
        (d3 > EPS and d4 < -EPS) or (d3 < -EPS and d4 > EPS)
    ):
        return True
    return any(
        point_segment_distance(p, s, e) <= EPS
        for p, s, e in ((c, a, b), (d, a, b), (a, c, d), (b, c, d))
    )


def is_simple_polygon(vertices: tuple[Vec2, ...]) -> bool:
    """Prüft, ob sich die Kanten eines geschlossenen Polygonzugs nur an gemeinsamen Ecken treffen.

    >>> is_simple_polygon((Vec2(0, 0), Vec2(1, 0), Vec2(1, 1), Vec2(0, 1)))
    True
    >>> is_simple_polygon((Vec2(0, 0), Vec2(1, 1), Vec2(1, 0), Vec2(0, 1)))
    False
    >>> is_simple_polygon((Vec2(0, 0), Vec2(2, 0), Vec2(1, 0), Vec2(1, 1)))
    False
    """
    n = len(vertices)
    edges = [(vertices[i], vertices[(i + 1) % n]) for i in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            (a, b), (c, d) = edges[i], edges[j]
            if j == i + 1:  # Nachbarn: gemeinsame Ecke b == c
                overlap = point_segment_distance(d, a, b) <= EPS or point_segment_distance(a, c, d) <= EPS
            elif i == 0 and j == n - 1:  # Nachbarn: gemeinsame Ecke a == d
                overlap = point_segment_distance(c, a, b) <= EPS or point_segment_distance(b, c, d) <= EPS
            else:
                overlap = segments_intersect(a, b, c, d)
            if overlap:
                return False
    return True


def rectangle(x: float, y: float, width: float, height: float) -> Polygon:
    """Achsenparalleles Rechteck mit linker unterer Ecke ``(x, y)``.

    >>> [(v.x, v.y) for v in rectangle(0.0, 0.0, 2.0, 1.0).vertices]
    [(0.0, 0.0), (2.0, 0.0), (2.0, 1.0), (0.0, 1.0)]
    >>> rectangle(0.0, 0.0, 0.0, 1.0)
    Traceback (most recent call last):
    ...
    ValueError: Breite und Höhe müssen positiv sein: 0.0 x 1.0
    """
    if not (width > 0 and height > 0):
        raise ValueError(f"Breite und Höhe müssen positiv sein: {width} x {height}")
    return Polygon((
        Vec2(x, y), Vec2(x + width, y), Vec2(x + width, y + height), Vec2(x, y + height),
    ))


def point_segment_distance(point: Vec2, a: Vec2, b: Vec2) -> float:
    """Kürzeste Distanz eines Punkts zur Strecke ``a``–``b``.

    >>> point_segment_distance(Vec2(0.5, 1.0), Vec2(0.0, 0.0), Vec2(1.0, 0.0))
    1.0
    >>> point_segment_distance(Vec2(2.0, 0.0), Vec2(0.0, 0.0), Vec2(1.0, 0.0))
    1.0
    >>> point_segment_distance(Vec2(3.0, 4.0), Vec2(0.0, 0.0), Vec2(0.0, 0.0))
    5.0
    """
    edge = b - a
    length_sq = edge.dot(edge)
    if length_sq <= EPS * EPS:
        return (point - a).length()
    t = min(1.0, max(0.0, (point - a).dot(edge) / length_sq))
    return (point - (a + edge * t)).length()


def ray_segment_distance(origin: Vec2, direction: Vec2, a: Vec2, b: Vec2) -> float | None:
    """Distanz vom Strahlursprung zum Schnittpunkt mit der Strecke ``a``–``b``.

    Liefert ``None`` ohne Schnitt (auch bei Treffern hinter dem Ursprung).
    Liegt der Strahl kollinear auf der Strecke, zählt der nächste Punkt der
    Strecke in Strahlrichtung.

    >>> ray_segment_distance(Vec2(0.0, 0.0), Vec2(1.0, 0.0), Vec2(2.0, -1.0), Vec2(2.0, 1.0))
    2.0
    >>> ray_segment_distance(Vec2(0.0, 0.0), Vec2(5.0, 0.0), Vec2(2.0, 1.0), Vec2(2.0, 3.0)) is None
    True
    >>> ray_segment_distance(Vec2(0.0, 0.0), Vec2(-1.0, 0.0), Vec2(2.0, -1.0), Vec2(2.0, 1.0)) is None
    True

    Endpunkt getroffen, parallel, kollinear und Ursprung auf der Strecke:

    >>> ray_segment_distance(Vec2(0.0, 0.0), Vec2(1.0, 0.0), Vec2(2.0, 0.0), Vec2(2.0, 1.0))
    2.0
    >>> ray_segment_distance(Vec2(0.0, 0.0), Vec2(1.0, 0.0), Vec2(0.0, 1.0), Vec2(3.0, 1.0)) is None
    True
    >>> ray_segment_distance(Vec2(0.0, 0.0), Vec2(1.0, 0.0), Vec2(3.0, 0.0), Vec2(5.0, 0.0))
    3.0
    >>> ray_segment_distance(Vec2(1.0, 0.0), Vec2(0.0, 1.0), Vec2(0.0, 0.0), Vec2(2.0, 0.0))
    0.0
    """
    unit = direction.normalized()
    edge = b - a
    offset = a - origin
    denom = unit.cross(edge)
    if abs(denom) <= EPS:
        return _collinear_ray_distance(origin, unit, a, b)
    t = offset.cross(edge) / denom
    u = offset.cross(unit) / denom
    if t < -EPS or u < -EPS or u > 1 + EPS:
        return None
    return max(t, 0.0)


def _collinear_ray_distance(origin: Vec2, unit: Vec2, a: Vec2, b: Vec2) -> float | None:
    """Distanz zur parallelen Strecke; ``None``, wenn sie nicht auf dem Strahl liegt.

    >>> _collinear_ray_distance(Vec2(0.0, 0.0), Vec2(1.0, 0.0), Vec2(-1.0, 0.0), Vec2(1.0, 0.0))
    0.0
    >>> _collinear_ray_distance(Vec2(0.0, 0.0), Vec2(1.0, 0.0), Vec2(-3.0, 0.0), Vec2(-1.0, 0.0)) is None
    True
    >>> _collinear_ray_distance(Vec2(0.0, 0.0), Vec2(1.0, 0.0), Vec2(1.0, 1.0), Vec2(2.0, 1.0)) is None
    True
    """
    if abs((a - origin).cross(unit)) > EPS:
        return None
    near, far = sorted(((a - origin).dot(unit), (b - origin).dot(unit)))
    if far < -EPS:
        return None
    return max(near, 0.0)


def ray_circle_distance(origin: Vec2, direction: Vec2, circle: Circle) -> float | None:
    """Distanz vom Strahlursprung zum Kreisrand in Strahlrichtung.

    >>> ray_circle_distance(Vec2(0.0, 0.0), Vec2(1.0, 0.0), Circle(Vec2(3.0, 0.0), 1.0))
    2.0
    >>> ray_circle_distance(Vec2(0.0, 0.0), Vec2(1.0, 0.0), Circle(Vec2(3.0, 2.0), 1.0)) is None
    True
    >>> ray_circle_distance(Vec2(0.0, 0.0), Vec2(-1.0, 0.0), Circle(Vec2(3.0, 0.0), 1.0)) is None
    True

    Tangente, Ursprung im Kreis (Austritt) und auf dem Rand:

    >>> ray_circle_distance(Vec2(0.0, 1.0), Vec2(1.0, 0.0), Circle(Vec2(3.0, 0.0), 1.0))
    3.0
    >>> ray_circle_distance(Vec2(3.0, 0.0), Vec2(1.0, 0.0), Circle(Vec2(3.0, 0.0), 1.0))
    1.0
    >>> ray_circle_distance(Vec2(2.0, 0.0), Vec2(-1.0, 0.0), Circle(Vec2(3.0, 0.0), 1.0))
    0.0

    Ursprung innerhalb der Toleranz ausserhalb, Strahl weg vom Kreis: nie negativ (F-16):

    >>> ray_circle_distance(Vec2(1.0 + EPS / 2, 0.0), Vec2(1.0, 0.0), Circle(Vec2(0.0, 0.0), 1.0))
    0.0
    """
    unit = direction.normalized()
    offset = origin - circle.center
    half_b = offset.dot(unit)
    discriminant = half_b * half_b - (offset.dot(offset) - circle.radius ** 2)
    if discriminant < -EPS:
        return None
    root = math.sqrt(max(discriminant, 0.0))
    near, far = -half_b - root, -half_b + root
    if far < -EPS:
        return None
    return max(near, 0.0) if near >= -EPS else max(far, 0.0)


def ray_shape_distance(origin: Vec2, direction: Vec2, shape: Shape) -> float | None:
    """Distanz vom Strahlursprung zum nächsten Rand einer Form.

    >>> ray_shape_distance(Vec2(0.0, 0.5), Vec2(1.0, 0.0), rectangle(2.0, 0.0, 1.0, 1.0))
    2.0
    >>> ray_shape_distance(Vec2(2.5, 0.5), Vec2(1.0, 0.0), rectangle(2.0, 0.0, 1.0, 1.0))
    0.5
    >>> ray_shape_distance(Vec2(0.0, 0.0), Vec2(0.0, 1.0), Circle(Vec2(0.0, 2.0), 0.5))
    1.5
    >>> ray_shape_distance(Vec2(0.0, 5.0), Vec2(1.0, 0.0), rectangle(2.0, 0.0, 1.0, 1.0)) is None
    True
    """
    if isinstance(shape, Circle):
        return ray_circle_distance(origin, direction, shape)
    hits = [ray_segment_distance(origin, direction, a, b) for a, b in shape.edges()]
    return min((hit for hit in hits if hit is not None), default=None)


def point_in_circle(point: Vec2, circle: Circle) -> bool:
    """Prüft, ob ein Punkt im Kreis oder auf dem Rand liegt.

    >>> point_in_circle(Vec2(0.5, 0.0), Circle(Vec2(0.0, 0.0), 1.0))
    True
    >>> point_in_circle(Vec2(1.0, 0.0), Circle(Vec2(0.0, 0.0), 1.0))
    True
    >>> point_in_circle(Vec2(1.0, 0.1), Circle(Vec2(0.0, 0.0), 1.0))
    False
    """
    return (point - circle.center).length() <= circle.radius + EPS


def point_in_polygon(point: Vec2, polygon: Polygon) -> bool:
    """Prüft, ob ein Punkt im Polygon oder auf dem Rand liegt (auch konkav).

    Strahlverfahren (Anzahl Kantenkreuzungen); Randpunkte werden vorab erkannt.

    >>> square = rectangle(0.0, 0.0, 1.0, 1.0)
    >>> point_in_polygon(Vec2(0.5, 0.5), square), point_in_polygon(Vec2(1.5, 0.5), square)
    (True, False)
    >>> point_in_polygon(Vec2(1.0, 0.5), square), point_in_polygon(Vec2(1.0, 1.0), square)
    (True, True)
    >>> l_shape = Polygon((Vec2(0, 0), Vec2(2, 0), Vec2(2, 1), Vec2(1, 1), Vec2(1, 2), Vec2(0, 2)))
    >>> point_in_polygon(Vec2(1.5, 1.5), l_shape), point_in_polygon(Vec2(0.5, 1.5), l_shape)
    (False, True)
    """
    edges = polygon.edges()
    if any(point_segment_distance(point, a, b) <= EPS for a, b in edges):
        return True
    inside = False
    for a, b in edges:
        if (a.y > point.y) != (b.y > point.y):
            x_cross = a.x + (point.y - a.y) * (b.x - a.x) / (b.y - a.y)
            if point.x < x_cross:
                inside = not inside
    return inside


Box = tuple[float, float, float, float]
"""Achsparallele Bounding Box ``(min_x, min_y, max_x, max_y)``."""


def bounding_box(shape: Shape) -> Box:
    """Achsparallele Bounding Box einer Form.

    >>> bounding_box(Circle(Vec2(1.0, 2.0), 0.5))
    (0.5, 1.5, 1.5, 2.5)
    >>> bounding_box(Polygon((Vec2(0.0, 0.0), Vec2(2.0, 1.0), Vec2(0.5, 3.0))))
    (0.0, 0.0, 2.0, 3.0)
    """
    if isinstance(shape, Circle):
        c, r = shape.center, shape.radius
        return (c.x - r, c.y - r, c.x + r, c.y + r)
    xs = [v.x for v in shape.vertices]
    ys = [v.y for v in shape.vertices]
    return (min(xs), min(ys), max(xs), max(ys))


def in_box(point: Vec2, box: Box) -> bool:
    """Liegt ``point`` in der um ``EPS`` erweiterten Box?

    Notwendige Bedingung für :func:`contains` (Rand mit ``EPS``-Toleranz). Ein
    ``False`` schliesst die Form damit **exakt** aus (Vorfilter, M8.1).

    >>> box = (0.0, 0.0, 1.0, 1.0)
    >>> in_box(Vec2(0.5, 0.5), box), in_box(Vec2(1.0 + EPS / 2, 0.5), box), in_box(Vec2(1.1, 0.5), box)
    (True, True, False)
    """
    return box[0] - EPS <= point.x <= box[2] + EPS and box[1] - EPS <= point.y <= box[3] + EPS


BOX_MARGIN = 1e-6
"""Zusätzlicher Sicherheitsrand (m) des Strahl-Box-Vorfilters für Rundungsfehler.

Die Treffertoleranzen des Raycastings selbst deckt :func:`hit_tolerance` pro
Form ab (F-34). Ein fester Rand allein reicht nicht: Bei einem Kreis mit
r = 1e-5 m akzeptiert ``ray_circle_distance`` Strahlen bis 3,3e-5 m vom
Mittelpunkt, bei einer Polygonkante von 4000 m liegt ein akzeptierter Treffer
bis 4e-6 m hinter der Ecke."""


def hit_tolerance(shape: Shape) -> float:
    """Wie weit ausserhalb der Form ``ray_shape_distance`` höchstens noch einen Treffer liefert (m, F-34).

    * Kreis: Die Diskriminante wird bis ``-EPS`` akzeptiert, also Strahlen mit
      Abstand bis √(r² + EPS) vom Mittelpunkt. Toleranz √(r² + EPS) − r.
    * Polygon: ``ray_segment_distance`` akzeptiert den Kantenparameter
      ``u ∈ [-EPS, 1 + EPS]``, also bis EPS · Kantenlänge hinter einer Ecke.
      Dazu kommen der kollineare Fall (Abstand ≤ EPS zur Kante) und ``t ≥ -EPS``.
      Toleranz EPS · (längste Kante + 2).

    >>> round(hit_tolerance(Circle(Vec2(0.5, 0.0), 1e-5)), 9)   # kleiner Kreis: ≈ 2,3e-5 m
    2.3166e-05
    >>> hit_tolerance(Circle(Vec2(0.0, 0.0), 1.0)) < 1e-9
    True
    >>> hit_tolerance(rectangle(0.0, 0.0, 4000.0, 1.0))          # lange Kante: ≈ 4e-6 m
    4.002e-06
    """
    if isinstance(shape, Circle):
        r = shape.radius
        return math.sqrt(r * r + EPS) - r
    longest = max((b - a).length() for a, b in shape.edges())
    return EPS * (longest + 2.0)


def hit_box(shape: Shape) -> Box:
    """Bounding Box, erweitert um :func:`hit_tolerance`: Enthält jeden akzeptierten Trefferpunkt (F-34).

    Ersetzt die reine Bounding Box in den Vorfiltern des Sensorpfads. Für
    :func:`in_box` ist die grössere Box weiterhin exakt (nur ein schwächerer Filter).

    >>> box = hit_box(Circle(Vec2(0.5, 0.0), 1e-5))
    >>> box[3] > 2e-5 > bounding_box(Circle(Vec2(0.5, 0.0), 1e-5))[3]
    True
    """
    tolerance = hit_tolerance(shape)
    low_x, low_y, high_x, high_y = bounding_box(shape)
    return (low_x - tolerance, low_y - tolerance, high_x + tolerance, high_y + tolerance)


def ray_may_hit_box(origin: Vec2, direction: Vec2, max_range: float, box: Box, margin: float = BOX_MARGIN) -> bool:
    """Kann der Strahl auf ``[0, max_range]`` die um ``margin`` erweiterte Box treffen? (Slab-Test)

    ``direction`` muss ein Einheitsvektor sein. ``False`` schliesst jeden Treffer
    auf die Form innerhalb von ``max_range`` aus (exakter Vorfilter, M8.1).

    >>> box = (2.0, -1.0, 3.0, 1.0)
    >>> ray_may_hit_box(Vec2(0, 0), Vec2(1, 0), 5.0, box), ray_may_hit_box(Vec2(0, 0), Vec2(-1, 0), 5.0, box)
    (True, False)
    >>> ray_may_hit_box(Vec2(0, 0), Vec2(1, 0), 1.5, box), ray_may_hit_box(Vec2(0, 2), Vec2(1, 0), 5.0, box)
    (False, False)
    >>> ray_may_hit_box(Vec2(2.5, 0), Vec2(0, 1), 0.1, box)                 # Ursprung in der Box
    True
    """
    t_min, t_max = -margin, max_range + margin
    for start, step, low, high in (
        (origin.x, direction.x, box[0] - margin, box[2] + margin),
        (origin.y, direction.y, box[1] - margin, box[3] + margin),
    ):
        if step == 0.0:
            if not low <= start <= high:
                return False
            continue
        t1, t2 = (low - start) / step, (high - start) / step
        if t1 > t2:
            t1, t2 = t2, t1
        t_min, t_max = max(t_min, t1), min(t_max, t2)
        if t_min > t_max:
            return False
    return True


def contains(shape: Shape, point: Vec2) -> bool:
    """Prüft, ob ein Punkt in einer Form oder auf ihrem Rand liegt.

    >>> contains(Circle(Vec2(0.0, 0.0), 1.0), Vec2(0.0, 0.5))
    True
    >>> contains(rectangle(0.0, 0.0, 1.0, 1.0), Vec2(2.0, 2.0))
    False
    """
    if isinstance(shape, Circle):
        return point_in_circle(point, shape)
    return point_in_polygon(point, shape)


def circle_intersects(shape: Shape, center: Vec2, radius: float) -> bool:
    """Prüft, ob ein Kreis (z. B. der Robi) eine Form echt überlappt.

    Reine Berührung (Abstand = Radius) gilt **nicht** als Überlappung.

    >>> circle_intersects(Circle(Vec2(0.0, 0.0), 1.0), Vec2(1.5, 0.0), 0.6)
    True
    >>> circle_intersects(Circle(Vec2(0.0, 0.0), 1.0), Vec2(1.5, 0.0), 0.5)
    False
    >>> wall = rectangle(0.0, 0.0, 2.0, 0.1)
    >>> circle_intersects(wall, Vec2(1.0, 0.3), 0.25), circle_intersects(wall, Vec2(1.0, 0.3), 0.2)
    (True, False)
    >>> circle_intersects(wall, Vec2(1.0, 0.05), 0.01)
    True
    >>> circle_intersects(wall, Vec2(1.0, 0.3), 0.0)
    Traceback (most recent call last):
    ...
    ValueError: Radius muss positiv sein: 0.0
    """
    if not radius > 0:
        raise ValueError(f"Radius muss positiv sein: {radius}")
    if isinstance(shape, Circle):
        return (center - shape.center).length() < shape.radius + radius - EPS
    if point_in_polygon(center, shape):
        return True
    return any(point_segment_distance(center, a, b) < radius - EPS for a, b in shape.edges())


def shape_center(shape: Shape) -> Vec2:
    """Bezugspunkt einer Form: Kreismittelpunkt bzw. Mittelwert der Polygonecken.

    >>> shape_center(Circle(Vec2(1.0, 2.0), 0.5))
    Vec2(x=1.0, y=2.0)
    >>> shape_center(rectangle(0.0, 0.0, 2.0, 1.0))
    Vec2(x=1.0, y=0.5)
    """
    if isinstance(shape, Circle):
        return shape.center
    count = len(shape.vertices)
    return Vec2(sum(v.x for v in shape.vertices) / count, sum(v.y for v in shape.vertices) / count)


def translate_shape(shape: Shape, offset: Vec2) -> Shape:
    """Verschiebt eine Form um ``offset``.

    >>> translate_shape(Circle(Vec2(1.0, 2.0), 0.5), Vec2(1.0, -1.0))
    Circle(center=Vec2(x=2.0, y=1.0), radius=0.5)
    >>> [(v.x, v.y) for v in translate_shape(rectangle(0.0, 0.0, 1.0, 1.0), Vec2(2.0, 0.0)).vertices]
    [(2.0, 0.0), (3.0, 0.0), (3.0, 1.0), (2.0, 1.0)]
    """
    if isinstance(shape, Circle):
        return Circle(shape.center + offset, shape.radius)
    return Polygon(tuple(v + offset for v in shape.vertices))


def rotate_shape(shape: Shape, angle: float, pivot: Vec2) -> Shape:
    """Dreht eine Form um ``angle`` (rad, gegen den Uhrzeigersinn) um den Punkt ``pivot``.

    >>> rotate_shape(Circle(Vec2(1.0, 0.0), 0.5), math.pi / 2, Vec2(0.0, 0.0)).center.rounded()
    Vec2(x=0.0, y=1.0)
    >>> square = rectangle(0.0, 0.0, 2.0, 2.0)
    >>> [v.rounded() for v in rotate_shape(square, math.pi / 2, Vec2(1.0, 1.0)).vertices][0]
    Vec2(x=2.0, y=0.0)
    """
    if isinstance(shape, Circle):
        return Circle(pivot + (shape.center - pivot).rotated(angle), shape.radius)
    return Polygon(tuple(pivot + (v - pivot).rotated(angle) for v in shape.vertices))


def signed_distance(shape: Shape, point: Vec2) -> float:
    """Abstand eines Punkts zum Rand einer Form; negativ im Inneren, 0 auf dem Rand.

    >>> signed_distance(Circle(Vec2(0.0, 0.0), 1.0), Vec2(3.0, 0.0))
    2.0
    >>> signed_distance(Circle(Vec2(0.0, 0.0), 1.0), Vec2(0.25, 0.0))
    -0.75
    >>> square = rectangle(0.0, 0.0, 2.0, 2.0)
    >>> signed_distance(square, Vec2(3.0, 1.0)), signed_distance(square, Vec2(0.5, 1.0)), signed_distance(square, Vec2(2.0, 1.0))
    (1.0, -0.5, 0.0)
    """
    if isinstance(shape, Circle):
        return (point - shape.center).length() - shape.radius
    distance = min(point_segment_distance(point, a, b) for a, b in shape.edges())
    return -distance if distance > 0 and point_in_polygon(point, shape) else distance


def max_distance(center: Vec2, points: tuple[Vec2, ...]) -> float:
    """Grösster Abstand von ``center`` zu einem der Punkte (Radius eines umschliessenden Kreises).

    >>> max_distance(Vec2(0.0, 0.0), (Vec2(3.0, 4.0), Vec2(-1.0, 0.0)))
    5.0
    """
    return max((p - center).length() for p in points)
