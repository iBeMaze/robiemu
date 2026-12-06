"""Sensorkennlinien (M5): Abbildung physikalischer Grössen auf ganzzahlige Sensorwerte.

Festgelegte Semantik (Requirements SEN-06…08):

* Distanz: kleiner Wert = kleine Distanz (ToF), ideales Strahlmodell ohne Rauschen.
* Boden: Werte unter ``dark_threshold`` = hell, ab ``dark_threshold`` = dunkel;
  grüne Markierungen gelten als dunkel.

Die **Zahlenwerte** stehen im Profil (``profiles.py``) und sind vorläufige
Annahmen (PAR-01…05, Kalibrierung offen: OQ-16).

Bodenkennlinie, in dieser Reihenfolge:

1. ``overrides``: exakte Farbe → Wert (optional). Overrides für Weiss, Schwarz
   und grüne Farbtöne müssen deren Hell-Dunkel-Klasse einhalten (F-27).
2. **Grüner Farbton** (G > R und G > B): ``green_value``. Diese Regel sichert
   SEN-08 unabhängig von der Helligkeit des Grüns; reine Luma würde helle
   Grüntöne als hell einstufen.
3. Sonst linear über die Luma Y = 0.299 R + 0.587 G + 0.114 B (R, G, B in
   [0, 1]): ``black_value + (white_value − black_value) · Y``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from robiemu.model.environment import is_hex_color


def hex_to_rgb(color: str) -> tuple[float, float, float]:
    """``#rrggbb`` → (R, G, B) in [0, 1].

    >>> hex_to_rgb("#ff8000")
    (1.0, 0.5019607843137255, 0.0)
    >>> hex_to_rgb("grün")
    Traceback (most recent call last):
    ...
    ValueError: ungültige Farbe 'grün' (erwartet #rrggbb)
    """
    if not is_hex_color(color):
        raise ValueError(f"ungültige Farbe {color!r} (erwartet #rrggbb)")
    return tuple(int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))  # type: ignore[return-value]


def luma(color: str) -> float:
    """Relative Helligkeit nach ITU-R BT.601 (0 = schwarz, 1 = weiss).

    >>> round(luma("#ffffff"), 9), luma("#000000"), round(luma("#2ecc71"), 4)
    (1.0, 0.0, 0.5741)
    """
    r, g, b = hex_to_rgb(color)
    return 0.299 * r + 0.587 * g + 0.114 * b


def is_greenish(color: str) -> bool:
    """Grüner Farbton: Grünanteil grösser als Rot- und Blauanteil.

    >>> is_greenish("#2ecc71"), is_greenish("#90ee90"), is_greenish("#00ff00")
    (True, True, True)
    >>> is_greenish("#ffffff"), is_greenish("#ffff00"), is_greenish("#9b59b6")
    (False, False, False)
    """
    r, g, b = hex_to_rgb(color)
    return g > r and g > b


def _require_int(name: str, value: int) -> None:
    """Sensorwerte sind Ganzzahlen ≥ 0 (kein ``bool``).

    >>> _require_int("white_value", 100)
    >>> _require_int("white_value", 1.5)
    Traceback (most recent call last):
    ...
    ValueError: white_value muss eine Ganzzahl >= 0 sein: 1.5
    """
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} muss eine Ganzzahl >= 0 sein: {value}")


def _check_override_semantics(color: str, value: int, threshold: int) -> None:
    """Overrides dürfen die Semantik nicht verletzen: Weiss hell, Schwarz und Grün dunkel (F-27).

    >>> _check_override_semantics("#808080", 50, 400)            # Grau: frei wählbar
    >>> _check_override_semantics("#2ECC71", 300, 400)
    Traceback (most recent call last):
    ...
    ValueError: Override #2ECC71 -> 300 verletzt die Semantik: grün muss dunkel sein (>= 400)
    >>> _check_override_semantics("#FFFFFF", 400, 400)
    Traceback (most recent call last):
    ...
    ValueError: Override #FFFFFF -> 400 verletzt die Semantik: weiss muss hell sein (< 400)
    """
    normalized = color.lower()
    if normalized == "#ffffff" and value >= threshold:
        raise ValueError(f"Override {color} -> {value} verletzt die Semantik: weiss muss hell sein (< {threshold})")
    if normalized == "#000000" and value < threshold:
        raise ValueError(f"Override {color} -> {value} verletzt die Semantik: schwarz muss dunkel sein (>= {threshold})")
    if is_greenish(color) and value < threshold:
        raise ValueError(f"Override {color} -> {value} verletzt die Semantik: grün muss dunkel sein (>= {threshold})")


@dataclass(frozen=True)
class DistanceCharacteristic:
    """Kennlinie der Distanzsensoren: Distanz (m) → Ganzzahl.

    >>> c = DistanceCharacteristic(max_range=1.0, values_per_meter=1000.0)
    >>> c.value(0.3456), c.value(None), c.value(2.5), c.value(0.0)
    (346, 1000, 1000, 0)
    """

    max_range: float
    values_per_meter: float

    def __post_init__(self) -> None:
        """Messbereich und Skalierung müssen endlich und positiv sein.

        >>> DistanceCharacteristic(max_range=float("inf"), values_per_meter=1000.0)
        Traceback (most recent call last):
        ...
        ValueError: max_range muss endlich und positiv sein: inf

        Auch das Produkt (grösster Sensorwert) muss endlich sein (F-28):

        >>> DistanceCharacteristic(max_range=1e200, values_per_meter=1e200)
        Traceback (most recent call last):
        ...
        ValueError: max_range * values_per_meter muss endlich sein: inf
        """
        for name in ("max_range", "values_per_meter"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} muss endlich und positiv sein: {value}")
        product = self.max_range * self.values_per_meter
        if not math.isfinite(product):
            raise ValueError(f"max_range * values_per_meter muss endlich sein: {product}")

    @property
    def no_hit_value(self) -> int:
        """Wert ohne Hindernis im Messbereich (= Wert bei maximaler Reichweite).

        >>> DistanceCharacteristic(max_range=1.0, values_per_meter=1000.0).no_hit_value
        1000
        """
        return round(self.max_range * self.values_per_meter)

    def value(self, distance: float | None) -> int:
        """Ganzzahliger Sensorwert; ``None`` bedeutet kein Treffer im Messbereich.

        >>> DistanceCharacteristic(max_range=0.5, values_per_meter=100.0).value(0.123)
        12
        """
        if distance is None:
            return self.no_hit_value
        return round(min(max(distance, 0.0), self.max_range) * self.values_per_meter)


@dataclass(frozen=True)
class FloorCharacteristic:
    """Kennlinie der Bodensensoren: Bodenfarbe → Ganzzahl (siehe Modul-Docstring).

    >>> c = FloorCharacteristic(white_value=100, black_value=900, green_value=700, dark_threshold=400)
    >>> c.value("#ffffff"), c.value("#000000"), c.value("#2ecc71"), c.value("#90ee90"), c.value("#808080")
    (100, 900, 700, 700, 498)
    """

    white_value: int
    black_value: int
    green_value: int
    dark_threshold: int
    overrides: tuple[tuple[str, int], ...] = ()

    def __post_init__(self) -> None:
        """Sichert die Semantik: weiss hell, schwarz und grün dunkel (SEN-07, SEN-08).

        >>> FloorCharacteristic(white_value=100, black_value=900, green_value=300, dark_threshold=400)
        Traceback (most recent call last):
        ...
        ValueError: Kennlinie verletzt hell < 400 <= dunkel/grün: weiss 100, schwarz 900, grün 300

        Overrides werden als Tupel gespeichert; eine Liste von aussen kann die
        Kennlinie nachträglich nicht verändern (Sensor-Cache, F-30):

        >>> pairs = [("#123456", 555)]
        >>> c = FloorCharacteristic(100, 900, 700, 400, overrides=pairs); pairs.clear(); c.overrides
        (('#123456', 555),)
        """
        object.__setattr__(self, "overrides", tuple(tuple(pair) for pair in self.overrides))
        for name in ("white_value", "black_value", "green_value", "dark_threshold"):
            _require_int(name, getattr(self, name))
        t = self.dark_threshold
        if not (self.white_value < t <= self.black_value and self.green_value >= t):
            raise ValueError(
                f"Kennlinie verletzt hell < {t} <= dunkel/grün: weiss {self.white_value}, "
                f"schwarz {self.black_value}, grün {self.green_value}"
            )
        for color, value in self.overrides:
            hex_to_rgb(color)
            _require_int(f"overrides[{color}]", value)
            _check_override_semantics(color, value, t)

    def value(self, color: str) -> int:
        """Sensorwert für eine Bodenfarbe.

        >>> c = FloorCharacteristic(100, 900, 700, 400, overrides=(("#123456", 555),))
        >>> c.value("#123456"), c.value("#ffff00")
        (555, 191)
        """
        for override_color, value in self.overrides:
            if override_color.lower() == color.lower():
                return value
        if is_greenish(color):
            return self.green_value
        return round(self.black_value + (self.white_value - self.black_value) * luma(color))

    def is_dark(self, value: int) -> bool:
        """Klassifikation eines Sensorwerts gemäss Schwelle (für Tests und Dokumentation).

        >>> c = FloorCharacteristic(100, 900, 700, 400)
        >>> c.is_dark(399), c.is_dark(400)
        (False, True)
        """
        return value >= self.dark_threshold
