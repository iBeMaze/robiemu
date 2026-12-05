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
* **Raddurchmesser 0.065 m:** Die Räder im Foto (DOC4 S. 5) entsprechen in Form
  und Grösse gängigen 65-mm-Hobbyrädern. Der Durchmesser beeinflusst nur die
  Encoder-Zählung, nicht die Bewegung.
* **Sensorpositionen:** Proportional zur Zeichnung DOC4 S. 5 auf die
  angenommene Kontur übertragen (vorne 2/3, diagonal 4/5, seitlich 6/7,
  hinten 8/9, Boden 0/1 vorne innen). Blickrichtungen gemäss Pfeilen.
"""

from __future__ import annotations

import math

from robiemu.model.geometry import Vec2
from robiemu.model.robot import RobotProfile, SensorKind, SensorMount

CALIBRATED_MAX_ANGULAR_SPEED = (math.pi / 2) / 2.25 * (100 / 50)
"""ω_max in rad/s aus NBA ``einparken`` (turn(50), 2250 ms ≈ 90°), Annahme PAR-07."""

V41_WHEEL_BASE = 0.14          # m, Annahme PAR-06
V41_WHEEL_DIAMETER = 0.065     # m, Annahme PAR-06
V41_REAR = -0.04               # m, Heck relativ zur Achse (Annahme PAR-06)
V41_FRONT = 0.12               # m, Front relativ zur Achse (Annahme PAR-06)
V41_HALF_WIDTH = 0.06          # m, halbe Gehäusebreite (Annahme PAR-06)


def max_wheel_speed_for(max_angular_speed: float, wheel_base: float) -> float:
    """Radgeschwindigkeit (m/s), die bei Drehung an Ort ``max_angular_speed`` ergibt.

    v_max = ω_max · b / 2.

    >>> round(max_wheel_speed_for(1.396, 0.14), 5)
    0.09772
    """
    return max_angular_speed * wheel_base / 2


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


ROBI_V4_1 = RobotProfile(
    name="Robi V4.1 (Python)",
    outline=(
        Vec2(V41_REAR, -V41_HALF_WIDTH), Vec2(V41_FRONT, -V41_HALF_WIDTH),
        Vec2(V41_FRONT, V41_HALF_WIDTH), Vec2(V41_REAR, V41_HALF_WIDTH),
    ),
    wheel_base=V41_WHEEL_BASE,
    wheel_diameter=V41_WHEEL_DIAMETER,
    max_wheel_speed=max_wheel_speed_for(CALIBRATED_MAX_ANGULAR_SPEED, V41_WHEEL_BASE),
    turn_positive_clockwise=True,
    encoder_ticks_per_rev=528,
    sensors=_v41_sensors(),
)
"""Standardprofil Robi V4.1 (10 Sensoren). Annahmen siehe Modul-Docstring."""
