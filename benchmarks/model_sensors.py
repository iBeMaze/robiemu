"""Mikromessung der Sensorberechnung im Model (M8.1, Prompt 029), ohne Netzwerk.

Aufruf (aus dem Projektverzeichnis, venv aktiv)::

    python benchmarks/model_sensors.py [--label TEXT] [--stage O0|O1|O2|O3|O4|O5]
    ROBIEMU_SRC=/pfad/zu/src python benchmarks/model_sensors.py   # anderer Code-Stand

Misst je Zustand (frei drehend in der Beispielszene, blockiert an der Wand)
das Minimum aus 7 Wiederholungen. Die Werte sind µs pro Aufruf:

* ``sense()``: reine Sensorberechnung, immer ohne Cache
* ``obstacle_shapes()``: Hindernisformen inkl. Randwände
* ``step(0.01)``: ein Physikschritt (Kollision unverändert)
* ``sensor_values()`` Cache-Miss: Pose vor jeder Abfrage verändert
* ``sensor_values()`` Cache-Hit: wiederholte Abfrage bei gleichem Zustand
* ``snapshot()`` nach ``sensor_values()`` (gleicher Zustand)

``--stage`` schaltet die Optimierungen aus M8.1 im aktuellen Code kumulativ zu
(O0 = alle aus … O5 = alle an): O1 Randwände gecacht, O2 Box-Vorfilter „Sensor
im Hindernis“, O3 Sensor-Cache, O4 Strahl-Box-Vorfilter, O5 Box-Vorfilter
Boden. „Aus“ heisst, der Vorfilter lässt alles durch bzw. der Cache wird
umgangen. Die Ergebnisse sind identisch, nur die Rechenzeit ändert sich.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import sys
import timeit
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, os.environ.get("ROBIEMU_SRC", str(ROOT / "src")))
STAGES = ("O0", "O1", "O2", "O3", "O4", "O5")

from robiemu.model.environment import example_scene, obstacle_shapes  # noqa: E402
from robiemu.model.scene_io import scene_from_dict  # noqa: E402
from robiemu.model.sensors import sense  # noqa: E402
from robiemu.model.simulation import Simulation  # noqa: E402

WALL_SCENE = Path(__file__).with_name("scenes") / "wall_contact.json"


def best_us(function, number: int = 300, repeat: int = 7) -> float:
    """Minimum aus ``repeat`` Läufen in µs pro Aufruf.

    >>> best_us(lambda: None, number=10, repeat=2) < 100
    True
    """
    return min(timeit.repeat(function, number=number, repeat=repeat)) / number * 1e6


def states() -> dict[str, Simulation]:
    """Referenzzustände: frei drehend (Beispielszene) und blockiert an der Wand.

    >>> sorted(states())
    ['blockiert', 'frei']
    """
    free = Simulation(example_scene())
    free.turn(40)
    for _ in range(30):
        free.step(0.01)
    wall = Simulation(scene_from_dict(json.loads(WALL_SCENE.read_text(encoding="utf-8"))))
    wall.drive(100)
    for _ in range(300):
        wall.step(0.01)
    return {"frei": free, "blockiert": wall}


def measure() -> dict[str, dict[str, float]]:
    """Alle Mikromessungen je Zustand (µs pro Aufruf)."""
    results = {}
    for name, sim in states().items():
        row = {
            "sense": best_us(lambda: sense(sim.state, sim.profile, sim.scene)),
            "obstacle_shapes": best_us(lambda: obstacle_shapes(sim.scene)),
        }
        stepper = states()[name]
        row["step"] = best_us(lambda: stepper.step(0.01))
        angle = [0.0]

        def miss() -> None:
            angle[0] = -angle[0] if angle[0] else 1e-6
            sim.rotate_object("robot", angle[0])       # neue Pose → Cache ungültig
            sim.sensor_values()

        row["rotate_only"] = best_us(lambda: sim.rotate_object("robot", 0.0))
        row["sensor_values_miss"] = best_us(miss) - row["rotate_only"]
        sim.sensor_values()
        row["sensor_values_hit"] = best_us(sim.sensor_values)
        row["snapshot_after_query"] = best_us(lambda: (sim.sensor_values(), sim.snapshot()))
        results[name] = {k: round(v, 1) for k, v in row.items()}
    return results


@contextlib.contextmanager
def stage(name: str):
    """Schaltet die Optimierungen nach ``name`` (kumulativ) zu; die übrigen sind aus.

    >>> with stage("O5"):
    ...     pass
    """
    from robiemu.model import environment, sensors, simulation

    level = STAGES.index(name)
    originals = {
        (environment, "_wall_shapes"): environment._wall_shapes,
        (sensors, "in_box"): sensors.in_box,
        (simulation.Simulation, "_sensor_readings"): simulation.Simulation._sensor_readings,
        (sensors, "ray_may_hit_box"): sensors.ray_may_hit_box,
        (environment, "in_box"): environment.in_box,
    }
    off = {
        (environment, "_wall_shapes"): environment._wall_shapes.__wrapped__,
        (sensors, "in_box"): lambda point, box: True,
        (simulation.Simulation, "_sensor_readings"): lambda self: simulation.sense(self._state, self._profile, self._scene),
        (sensors, "ray_may_hit_box"): lambda origin, direction, max_range, box, margin=0.0: True,
        (environment, "in_box"): lambda point, box: True,
    }
    for number, key in enumerate(originals, start=1):
        if number > level:
            setattr(*key, off[key])
    try:
        yield
    finally:
        for key, value in originals.items():
            setattr(*key, value)


def main() -> None:
    """Gibt die Messung als JSON-Zeile aus."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--label", default="")
    parser.add_argument("--stage", choices=STAGES, default=None)
    args = parser.parse_args()
    with stage(args.stage) if args.stage else contextlib.nullcontext():
        print(json.dumps({"label": args.label or args.stage or "", **measure()}, ensure_ascii=False))


if __name__ == "__main__":
    main()
