"""Vordefinierte Roboterprofile (M3).

``ROBI_V4_1`` bildet den Robi V4.1 (Python) mit zehn Sensoren nach (GEN-04).

Herkunft der Werte (Requirements §7 und §7.1):

=================  =========================  ==========================================
Grösse             Wert                       Herkunft
=================  =========================  ==========================================
Sensoranzahl       10 (2 Boden, 8 ToF)        **Referenz** DOC4 §2.1, Abb. S. 5
Sensorbelegung     Index 0–9 wie DOC4 S. 5    **Referenz** (Positionen: Annahme, s. u.)
Encoder            528 Schritte/Umdrehung     **Referenz** DOC4 §2.1.1 (ENC-01)
Drehsinn turn(+)   Uhrzeigersinn              **vorläufige Festlegung** (MOT-13, PAR-09)
ω_max              1.396 rad/s (80 °/s)       **Annahme, kalibriert** (MOT-11, PAR-07)
Radabstand b       0.14 m                     **Annahme** (PAR-06)
Raddurchmesser d   0.065 m                    **Annahme** (PAR-06)
v_max              ω_max · b / 2 ≈ 0.098 m/s  **abgeleitet** aus den Annahmen oben
Kontur, Sensoren   siehe unten                **Annahme** (PAR-06)
Radbreite          0.026 m                    **Annahme** (PAR-06)
Kollisionskreis    Gehäusemitte, r ≈ 0.110 m  **abgeleitet** (ADR-11, F-23): umschliesst
                                              Kontur und Räder
Distanzwerte       mm, 0–1000, ohne Treffer   **Annahme** (PAR-01, PAR-02); Semantik
                   1000; idealer Strahl       SEN-06 (klein = nah), PAR-03
Bodenwerte         weiss 100, schwarz 900,    **Annahme** (PAR-04); Semantik SEN-07/08
                   grün 700, Schwelle 400     (< 400 hell, grün dunkel); Punktmessung
                                              (PAR-05)
=================  =========================  ==========================================

Begründung der Annahmen (alle noch zu validieren, OQ-16):

* **ω_max:** NBA ``einparken`` dreht mit ``turn(50)`` während 2250 ms, angenommen
  90°. Linear skaliert ergibt das (π/2) / 2.25 s · 2 = 1.396 rad/s. Plausibilität:
  RP ``einparken`` liefert −6 %, NBA ``achtFahren`` −15 % (Prompt 013).
* **Radabstand 0.14 m, Kontur:** Die Abbildung in DOC4 S. 5 zeigt ein
  rechteckiges Gehäuse, etwas breiter als ein 9-V-Block lang ist, mit seitlich
  angebrachten Rädern. Es gibt keine Massangaben. Gewählt sind Werte in der
  Grössenordnung eines kleinen Schulroboters: Gehäuse 0.16 m × 0.12 m,
  Antriebsachse 0.04 m vor dem Heck (Räder im hinteren Teil der Abbildung).
* **Raddurchmesser 0.065 m, Radbreite 0.026 m:** Die Räder im Foto (DOC4 S. 5)
  entsprechen in Form und Grösse gängigen 65-mm-Hobbyrädern (typisch etwa 26 mm
  breit). Der Durchmesser beeinflusst die Encoder-Zählung, beide Masse den
  Kollisionskreis. Bei b = 0.14 m ragen die Räder seitlich über das Gehäuse
  hinaus (Radmitte bei ±0.07 m, Gehäuse ±0.06 m), wie in der Zeichnung.
* **Kollisionskreis (ADR-11):** Der Mittelpunkt liegt in der Gehäusemitte
  (Mitte des Konturrechtecks, 0.04 m vor der Achse). Der Radius ist der
  grösste Abstand zu einer Kontur- oder Radecke und wird berechnet, nicht
  geschätzt.
* **Distanzkennlinie:** Werte in mm (DOC4: „auf ein paar Millimeter genau“),
  Messbereich 0–1000 mm, ohne Treffer 1000. Die Schwellen der Programme (100,
  400, 450/500) liegen damit im Messbereich (Prompt 019).
* **Bodenkennlinie:** weiss 100, schwarz 900, grün 700 und Schwelle 400
  (Semantik aus NBA, W-03). Grün liegt deutlich über der Schwelle; weitere
  Farben über Farbtonregel und Luma (``characteristics.py``).
* **Sensorpositionen:** Proportional zur Zeichnung DOC4 S. 5 auf die
  angenommene Kontur übertragen (vorne 2/3, diagonal 4/5, seitlich 6/7,
  hinten 8/9, Boden 0/1 vorne innen). Blickrichtungen gemäss Pfeilen.
"""

from __future__ import annotations

import math
from dataclasses import replace

from robiemu.model.characteristics import DistanceCharacteristic, FloorCharacteristic
from robiemu.model.geometry import Vec2, max_distance
from robiemu.model.robot import RobotProfile, SensorKind, SensorMount

CALIBRATED_MAX_ANGULAR_SPEED = (math.pi / 2) / 2.25 * (100 / 50)
"""ω_max in rad/s aus NBA ``einparken`` (turn(50), 2250 ms ≈ 90°), Annahme PAR-07."""

V41_WHEEL_BASE = 0.14          # m, Annahme PAR-06
V41_WHEEL_DIAMETER = 0.065     # m, Annahme PAR-06
V41_REAR = -0.04               # m, Heck relativ zur Achse (Annahme PAR-06)
V41_FRONT = 0.12               # m, Front relativ zur Achse (Annahme PAR-06)
V41_HALF_WIDTH = 0.06          # m, halbe Gehäusebreite (Annahme PAR-06)
V41_WHEEL_WIDTH = 0.026        # m, Radbreite (Annahme PAR-06)
V41_DISTANCE = DistanceCharacteristic(max_range=1.0, values_per_meter=1000.0)   # mm, 0–1000 (PAR-01/02)
V41_FLOOR = FloorCharacteristic(white_value=100, black_value=900, green_value=700, dark_threshold=400)  # PAR-04


def max_wheel_speed_for(max_angular_speed: float, wheel_base: float) -> float:
    """Radgeschwindigkeit (m/s), die bei Drehung an Ort ``max_angular_speed`` ergibt.

    v_max = ω_max · b / 2.

    >>> round(max_wheel_speed_for(1.396, 0.14), 5)
    0.09772
    """
    return max_angular_speed * wheel_base / 2


def outline_center(outline: tuple[Vec2, ...]) -> Vec2:
    """Mitte des achsenparallelen Begrenzungsrechtecks einer Kontur (Gehäusemitte).

    >>> outline_center((Vec2(-0.04, -0.06), Vec2(0.12, -0.06), Vec2(0.12, 0.06), Vec2(-0.04, 0.06))).rounded()
    Vec2(x=0.04, y=0.0)
    """
    xs, ys = [v.x for v in outline], [v.y for v in outline]
    return Vec2((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)


def _v41_sensors() -> tuple[SensorMount, ...]:
    """Sensor-Montagepunkte des Robi V4.1 (Index wie DOC4 S. 5).

    >>> [(s.index, s.kind.value) for s in _v41_sensors()][:3]
    [(0, 'floor'), (1, 'floor'), (2, 'distance')]
    >>> round(math.degrees(_v41_sensors()[6].direction))
    90
    """
    floor, dist = SensorKind.FLOOR, SensorKind.DISTANCE
    front, rear, side = V41_FRONT, V41_REAR, V41_HALF_WIDTH
    return (
        SensorMount(0, floor, Vec2(front - 0.02, 0.02), 0.0),            # Boden vorne links
        SensorMount(1, floor, Vec2(front - 0.02, -0.02), 0.0),           # Boden vorne rechts
        SensorMount(2, dist, Vec2(front, 0.045), 0.0),                   # vorne links, nach vorne
        SensorMount(3, dist, Vec2(front, -0.045), 0.0),                  # vorne rechts, nach vorne
        SensorMount(4, dist, Vec2(front - 0.03, side - 0.005), math.pi / 4),    # diagonal links
        SensorMount(5, dist, Vec2(front - 0.03, -side + 0.005), -math.pi / 4),  # diagonal rechts
        SensorMount(6, dist, Vec2(0.05, side), math.pi / 2),             # links, seitlich
        SensorMount(7, dist, Vec2(0.05, -side), -math.pi / 2),           # rechts, seitlich
        SensorMount(8, dist, Vec2(rear, 0.045), math.pi),                # hinten links
        SensorMount(9, dist, Vec2(rear, -0.045), math.pi),               # hinten rechts
    )


def _v41_profile() -> RobotProfile:
    """Baut das V4.1-Profil; der Kollisionskreis wird aus Kontur und Rädern berechnet.

    >>> profile = _v41_profile()
    >>> profile.collision_center.rounded(), round(profile.collision_radius, 4)
    (Vec2(x=0.04, y=0.0), 0.1102)
    """
    outline = (
        Vec2(V41_REAR, -V41_HALF_WIDTH), Vec2(V41_FRONT, -V41_HALF_WIDTH),
        Vec2(V41_FRONT, V41_HALF_WIDTH), Vec2(V41_REAR, V41_HALF_WIDTH),
    )
    base = RobotProfile(
        name="Robi V4.1 (Python)",
        outline=outline,
        wheel_base=V41_WHEEL_BASE,
        wheel_diameter=V41_WHEEL_DIAMETER,
        max_wheel_speed=max_wheel_speed_for(CALIBRATED_MAX_ANGULAR_SPEED, V41_WHEEL_BASE),
        turn_positive_clockwise=True,
        encoder_ticks_per_rev=528,
        sensors=_v41_sensors(),
        wheel_width=V41_WHEEL_WIDTH,
        collision_center=outline_center(outline),
        collision_radius=1.0,  # vorläufig gross genug; wird unten exakt berechnet
        distance_characteristic=V41_DISTANCE,
        floor_characteristic=V41_FLOOR,
    )
    radius = max_distance(base.collision_center, base.outline + base.wheel_corners())
    return replace(base, collision_radius=radius)


ROBI_V4_1 = _v41_profile()
"""Standardprofil Robi V4.1 (10 Sensoren). Annahmen siehe Modul-Docstring."""
