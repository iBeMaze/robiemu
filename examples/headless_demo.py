"""Headless-Demo der Simulation (M6): ohne Webserver, ohne TCP.

Aufruf (aus dem Projektverzeichnis, mit aktivierter venv)::

    python examples/headless_demo.py

Ablauf: Szene mit Wand laden → vorwärts fahren bis zur Wand (Stopp sichtbar an
konstanter Position bei weiterlaufender Zeit) → rückwärts fahren → Reset.
Ausgegeben werden Zeit, Pose, Frontsensoren (2/3), Bodensensoren (0/1),
Encoder und Motor-Sollwerte.
"""

from __future__ import annotations

import math

from robiemu.model.environment import Arena, FloorMarking, Obstacle, Scene
from robiemu.model.geometry import Pose, rectangle
from robiemu.model.kinematics import encoder_counts
from robiemu.model.simulation import Simulation

DT = 0.01            # s, Physikschritt
REPORT_EVERY = 1.0   # s, Ausgabeintervall


def demo_scene() -> Scene:
    """Spielfeld 2 m × 1 m mit Wand bei x = 1.0 m und grünem Streifen bei x = 0.6 m."""
    return Scene(
        name="demo-wand",
        arena=Arena(2.0, 1.0),
        robot_start=Pose(0.3, 0.5, 0.0),
        obstacles=(Obstacle("wand", rectangle(1.0, 0.0, 0.05, 1.0)),),
        markings=(FloorMarking("streifen", rectangle(0.6, 0.0, 0.1, 1.0)),),
    )


def report(sim: Simulation, phase: str) -> None:
    """Gibt eine Zeile mit dem aktuellen Zustand aus."""
    pose, values = sim.state.pose, sim.sensor_values()
    left, right = encoder_counts(sim.state, sim.profile)
    print(
        f"{phase:11s} t={sim.time:5.2f}s  x={pose.x:6.4f} y={pose.y:6.4f} θ={math.degrees(pose.heading):7.2f}°  "
        f"vorne={values[2]:4d}/{values[3]:4d}  boden={values[0]:3d}/{values[1]:3d}  "
        f"enc={left:5d}/{right:5d}  soll={sim.state.left_command:4d}/{sim.state.right_command:4d}"
    )


def run_phase(sim: Simulation, phase: str, seconds: float) -> None:
    """Simuliert ``seconds`` Sekunden in Schritten von DT und meldet jede Sekunde."""
    steps_per_report = round(REPORT_EVERY / DT)
    for step in range(1, round(seconds / DT) + 1):
        sim.step(DT)
        if step % steps_per_report == 0:
            report(sim, phase)


def main() -> None:
    """Führt die Demo aus."""
    sim = Simulation(demo_scene())
    print(f"Szene '{sim.scene.name}', Profil '{sim.profile.name}', "
          f"v_max = {sim.profile.max_wheel_speed:.4f} m/s, Kollisionsradius = {sim.profile.collision_radius:.4f} m")
    report(sim, "Start")

    sim.drive(100)
    run_phase(sim, "vorwärts", 8.0)          # Kontakt nach ca. 5.6 s, danach blockiert
    contact_x = sim.state.pose.x

    sim.drive(-100)
    run_phase(sim, "rückwärts", 3.0)

    sim.reset()
    report(sim, "nach Reset")
    print(f"Ergebnis: Stopp an der Wand bei x = {contact_x:.4f} m "
          f"(erwartet {1.0 - sim.profile.collision_center.x - sim.profile.collision_radius:.4f} m)")


if __name__ == "__main__":
    main()
