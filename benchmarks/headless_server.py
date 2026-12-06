"""Headless-Server für Messungen (M8.1): wie ``python -m robiemu --headless`` plus Messoptionen.

Aufruf::

    python benchmarks/headless_server.py [robiemu-Optionen] [--yield-every N] [--edit-hz F]

* ``--yield-every N``: R4-Wert für Vergleichsmessungen (Standard aus ``config``).
* ``--edit-hz F``: dreht ``F``-mal pro Sekunde das Hindernis ``--edit-object``
  abwechselnd um ±0,01 rad, wie beim Ziehen in der Weboberfläche. Jede
  Änderung erzeugt eine neue Szene und macht den Sensor-Cache ungültig.

Nur für Messungen. Die Anwendung startet mit ``python -m robiemu``.
"""

from __future__ import annotations

import argparse
import asyncio
import dataclasses
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from robiemu.config import parse_args  # noqa: E402
from robiemu.runtime import Runtime, run_headless  # noqa: E402


def split_args(argv: list[str]) -> tuple[argparse.Namespace, list[str]]:
    """Trennt die Messoptionen von den robiemu-Optionen.

    >>> extra, rest = split_args(["--headless", "--yield-every", "16", "--tcp-port", "0"])
    >>> extra.yield_every, extra.edit_hz, rest
    (16, 0.0, ['--headless', '--tcp-port', '0'])
    """
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--yield-every", type=int, default=None)
    parser.add_argument("--edit-hz", type=float, default=0.0)
    parser.add_argument("--edit-object", default="mauer")
    return parser.parse_known_args(argv)


def scene_editor(object_id: str, hz: float):
    """Erzeugt den Zusatz-Task: Hindernis periodisch hin und her drehen.

    >>> callable(scene_editor("mauer", 30.0))
    True
    """
    async def edit(runtime: Runtime) -> None:
        sign = 1.0
        while True:
            await asyncio.sleep(1.0 / hz)
            runtime.simulation.rotate_object(object_id, 0.01 * sign)
            sign = -sign
    return edit


def main() -> None:
    """Startet den Messserver."""
    extra, rest = split_args(sys.argv[1:])
    settings = parse_args(rest)
    if extra.yield_every is not None:
        settings = dataclasses.replace(settings, tcp_yield_every=extra.yield_every)
    editor = scene_editor(extra.edit_object, extra.edit_hz) if extra.edit_hz > 0 else None
    asyncio.run(run_headless(settings, editor))


if __name__ == "__main__":
    main()
