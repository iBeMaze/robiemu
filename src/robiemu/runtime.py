"""Laufzeitumgebung: Simulation in Echtzeit plus TCP-Server in **einer** Event-Loop.

M8 startet sie headless (``python -m robiemu --headless``). M10 startet
dieselbe :class:`Runtime` im FastAPI-``lifespan`` und ergänzt den Broadcast.
Es gibt also keine zweite Runtime-Architektur (architecture.md §2.4).
I/O-Einstiegspunkt, abgedeckt durch die Integrationstests
(``tests/integration/test_tcp_server.py``, ``test_headless.py``). Die reine
Zeitlogik liegt in ``realtime``.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import signal
import time
from collections.abc import Callable, Coroutine
from typing import Any
from dataclasses import dataclass
from pathlib import Path

from robiemu.config import Settings
from robiemu.controller.tcp.server import TcpServer
from robiemu.model.environment import Scene, example_scene
from robiemu.model.scene_io import scene_from_dict
from robiemu.model.simulation import Simulation
from robiemu.realtime import FixedStepAccumulator

log = logging.getLogger("robiemu.runtime")


@dataclass
class LoopStats:
    """Messwerte der Sim-Loop für NFR-03 (Simulationszeit gegenüber Laufzeit)."""

    started: float = 0.0          # Wanduhr (monotonic) beim Start
    steps: int = 0                # ausgeführte Physikschritte
    dropped: float = 0.0          # verworfene Zeit in s (Rückstau > max_steps)
    max_gap: float = 0.0          # grösster Abstand zweier Loop-Durchläufe in s


async def run_simulation_loop(
    simulation: Simulation,
    dt: float,
    stats: LoopStats,
    clock: Callable[[], float] = time.monotonic,
) -> None:
    """Schreibt die Simulation mit festem ``dt`` gegen die Wanduhr fort, bis sie abgebrochen wird.

    Alle fälligen Schritte laufen synchron hintereinander (R1). Gewartet wird
    nur mit ``asyncio.sleep``. Andere Tasks (TCP) laufen dazwischen.
    """
    accumulator = FixedStepAccumulator(dt)
    last = stats.started = clock()
    while True:
        await asyncio.sleep(accumulator.time_to_next_step())
        now = clock()
        gap = now - last
        last = now
        stats.max_gap = max(stats.max_gap, gap)
        for _ in range(accumulator.advance(gap)):
            simulation.step(dt)
            stats.steps += 1
        stats.dropped = accumulator.dropped


class Runtime:
    """Simulation, Sim-Loop und TCP-Server; kontrolliert start- und stoppbar."""

    def __init__(self, settings: Settings, simulation: Simulation) -> None:
        """Erzeugt die Bestandteile; :meth:`start` startet sie."""
        self.settings = settings
        self.simulation = simulation
        self.stats = LoopStats()
        self.tcp = TcpServer(
            simulation,
            settings.host,
            settings.tcp_port,
            idle_timeout=settings.tcp_idle_timeout,
            send_timeout=settings.tcp_send_timeout,
            max_line_bytes=settings.tcp_max_line_bytes,
            yield_every=settings.tcp_yield_every,
        )
        self._loop_task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        """Startet Sim-Loop und TCP-Server."""
        self._loop_task = asyncio.create_task(
            run_simulation_loop(self.simulation, self.settings.physics_dt, self.stats), name="sim-loop"
        )
        await self.tcp.start()

    async def stop(self) -> None:
        """Beendet zuerst den TCP-Server (Motorstopp), dann die Sim-Loop."""
        await self.tcp.close()
        if self._loop_task is not None:
            self._loop_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._loop_task
            self._loop_task = None

    def summary(self, clock: Callable[[], float] = time.monotonic) -> str:
        """Simulationszeit gegenüber Laufzeit (NFR-03) als eine Zeile."""
        wall = clock() - self.stats.started
        sim = self.stats.steps * self.settings.physics_dt
        deviation = (sim - wall) / wall * 100 if wall > 0 else 0.0
        hits, misses = self.simulation.sensor_cache_stats
        rate = hits / (hits + misses) * 100 if hits + misses else 0.0
        return (
            f"Laufzeit {wall:.3f} s, Physikschritte {self.stats.steps}, Schrittzeit {sim:.3f} s "
            f"(Abweichung {deviation:+.2f} %), Simulationszeit {self.simulation.time:.3f} s, "
            f"verworfen {self.stats.dropped:.3f} s, max. Loop-Abstand {self.stats.max_gap * 1000:.1f} ms, "
            f"Sensor-Cache {hits} Treffer / {misses} Berechnungen ({rate:.1f} % Treffer)"
        )


def load_scene(path: str | None) -> Scene:
    """Lädt eine Szene aus einer JSON-Datei; ohne Pfad die Beispielszene."""
    if path is None:
        return example_scene()
    return scene_from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


async def run_headless(
    settings: Settings, extra: Callable[[Runtime], Coroutine[Any, Any, None]] | None = None
) -> None:
    """Headless-Betrieb (M8): Simulation + TCP-Server bis SIGINT/SIGTERM.

    ``extra`` startet optional einen zusätzlichen Task in derselben Loop (nur für
    Messungen, z. B. regelmässige Szenenänderungen in ``benchmarks/``).
    """
    runtime = Runtime(settings, Simulation(load_scene(settings.scene_path)))
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)
    await runtime.start()
    print(
        f"RobiEmu (headless) TCP-Server läuft auf {settings.host}:{runtime.tcp.port}, "
        f"Physik {settings.physics_hz:g} Hz  (Beenden mit Ctrl+C)",
        flush=True,
    )
    extra_task = asyncio.create_task(extra(runtime), name="extra") if extra else None
    try:
        await stop.wait()
    finally:
        if extra_task is not None:
            extra_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await extra_task
        await runtime.stop()
        print(f"RobiEmu beendet. {runtime.summary()}", flush=True)
