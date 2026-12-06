"""Erzeugt den Vorher-Stand für den Vergleich M8 → M8.1 (Prompt 029) in einem eigenen Verzeichnis.

Aufruf (aus dem Projektverzeichnis)::

    python benchmarks/before_state.py ZIELVERZEICHNIS
    PYTHONPATH=ZIELVERZEICHNIS/src python benchmarks/tcp_performance.py --scenarios m8 --out ...
    ROBIEMU_SRC=ZIELVERZEICHNIS/src python benchmarks/model_sensors.py --label Vorher

Der Vorher-Stand ist der Code von M8 vor der Optimierung:

* ``src/`` aus dem aktuellen Arbeitsstand (TCP-Server, Runtime von M8)
* das ganze Model (``src/robiemu/model``) aus Commit ``dee522a`` (M7). Das
  Model blieb in M8 unverändert, alle Model-Änderungen gehören zu M8.1.
* R4 mit N = 16 (Wert von Prompt 028)
* ``Runtime.summary`` meldet den Cache als 0 / 0, weil das alte Model keinen
  Sensor-Cache hat. Die übrigen Kennzahlen bleiben gleich.

Das Ergebnis ist Byte für Byte der Vorher-Stand, mit dem die Messungen in
``docs/performance.md`` §2 entstanden sind.

Das Zielverzeichnis wird neu angelegt; existiert es, bricht das Skript ab.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE_COMMIT = "dee522a"
MODEL_DIR = "src/robiemu/model"

PATCHES = {
    "src/robiemu/config.py": [
        ("DEFAULT_TCP_YIELD_EVERY = 4          # R4: Prompt 028 vorläufig 16, Prompt 029 auf 4 reduziert",
         "DEFAULT_TCP_YIELD_EVERY = 16         # Vorher-Stand M8"),
    ],
    "src/robiemu/runtime.py": [
        ("        hits, misses = self.simulation.sensor_cache_stats\n",
         "        hits, misses = getattr(self.simulation, 'sensor_cache_stats', (0, 0))   # Vorher-Stand: kein Cache\n"),
    ],
}


def apply_patches(text: str, patches: list[tuple[str, str]]) -> str:
    """Ersetzt jedes ``(alt, neu)`` genau einmal; fehlt ein Text, ist der Stand ein anderer.

    >>> apply_patches("N = 4 # R4", [("N = 4 ", "N = 16 ")])
    'N = 16 # R4'
    >>> try:
    ...     apply_patches("x", [("y", "z")])
    ... except ValueError as exc:
    ...     print(exc)
    Text nicht genau einmal vorhanden: 'y'
    """
    for old, new in patches:
        if text.count(old) != 1:
            raise ValueError(f"Text nicht genau einmal vorhanden: {old!r}")
        text = text.replace(old, new)
    return text


def git(*args: str) -> str:
    """Führt ``git`` im Projektverzeichnis aus und liefert die Ausgabe."""
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def build(target: Path) -> None:
    """Legt den Vorher-Stand unter ``target/src`` an."""
    shutil.copytree(ROOT / "src", target / "src", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.rmtree(target / MODEL_DIR)
    (target / MODEL_DIR).mkdir()
    for path in git("ls-tree", "--name-only", f"{BASE_COMMIT}:{MODEL_DIR}").split():
        content = git("show", f"{BASE_COMMIT}:{MODEL_DIR}/{path}")
        (target / MODEL_DIR / path).write_text(content, encoding="utf-8")
    for relative, patches in PATCHES.items():
        file = target / relative
        file.write_text(apply_patches(file.read_text(encoding="utf-8"), patches), encoding="utf-8")


def main() -> None:
    """Kommandozeile: Zielverzeichnis."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("target", type=Path)
    target = parser.parse_args().target
    target.mkdir(parents=True)                         # FileExistsError, falls vorhanden
    build(target)
    print(f"Vorher-Stand in {target / 'src'} (Model {BASE_COMMIT}, R4 N = 16)")


if __name__ == "__main__":
    main()
