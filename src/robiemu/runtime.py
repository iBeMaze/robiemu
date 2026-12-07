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
import json
import logging
import signal
import sys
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
from robiemu.realtime import BroadcastSchedule, FixedStepAccumulator

log = logging.getLogger("robiemu.runtime")


@dataclass
class LoopStats:
    """Messwerte der Sim-Loop für NFR-03 (Simulationszeit gegenüber Laufzeit)."""

    started: float = 0.0          # Wanduhr (monotonic) beim Start
    steps: int = 0                # ausgeführte Physikschritte
    dropped: float = 0.0          # verworfene Zeit in s (Rückstau > max_steps)
    max_gap: float = 0.0          # grösster Abstand zweier Loop-Durchläufe in s
    long_gaps: int = 0            # Loop-Abstände > 2 · dt (Indikator für Blockaden)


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
        if gap > 2 * dt:
            stats.long_gaps += 1
        for _ in range(accumulator.advance(gap)):
            simulation.step(dt)
            stats.steps += 1
        stats.dropped = accumulator.dropped


@dataclass
class BroadcastStats:
    """Messwerte des periodischen Broadcasts (NFR-10): Takte, erzeugte Snapshots, Abstände."""

    ticks: int = 0                # ausgeführte Takte
    generated: int = 0            # erzeugte und kodierte Snapshots (nur mit verbundenen Browsern)
    skipped: int = 0              # verpasste Takte (übersprungen, nicht nachgeholt)
    max_gap: float = 0.0          # grösster Abstand zweier Takte in s
    started: float = 0.0


async def run_broadcast(
    has_clients: Callable[[], bool],
    make_snapshot: Callable[[], str],
    publish: Callable[[str], None],
    period: float,
    stats: BroadcastStats,
    clock: Callable[[], float] = time.monotonic,
) -> None:
    """Verteilt mit festem Takt den aktuellen Zustand, bis der Task abgebrochen wird (M10, ADR-07).

    Pro Takt wird der Snapshot **einmal** erzeugt und kodiert und mit
    ``publish`` an alle Browser abgelegt (ohne ``await``, latest wins). Ohne
    verbundene Browser wird nichts berechnet. Verpasste Takte werden
    übersprungen (:class:`robiemu.realtime.BroadcastSchedule`).
    """
    schedule = BroadcastSchedule(period, clock())
    last = stats.started = clock()
    while True:
        await asyncio.sleep(schedule.delay(clock()))
        now = clock()
        schedule.tick(now)
        stats.ticks += 1
        stats.skipped = schedule.skipped
        stats.max_gap = max(stats.max_gap, now - last)
        last = now
        if has_clients():
            publish(make_snapshot())           # erzeugen + verteilen ohne await dazwischen (R3)
            stats.generated += 1


class Runtime:
    """Simulation, Sim-Loop, TCP-Server und weitere Hintergrund-Tasks; kontrolliert start- und stoppbar.

    Lebenszyklus (F-32):

    * :meth:`start` startet die Sim-Loop, dann den TCP-Server. Schlägt das fehl
      oder wird der Start abgebrochen, werden alle bereits gestarteten Teile
      beendet, bevor der Fehler weitergereicht wird.
    * :meth:`spawn` startet weitere überwachte Tasks (z. B. den Broadcast).
    * Endet ein überwachter Task unerwartet (Ausnahme oder ohne Abbruch), wird
      das protokolliert, in :attr:`failure` festgehalten und ``on_failure``
      aufgerufen. Die Anwendung beendet sich dann, statt mit toter
      Simulationsschleife scheinbar weiterzulaufen.
    * :meth:`stop` schliesst zuerst den TCP-Server (Motorstopp) und beendet
      danach **immer** alle Tasks, auch wenn das Schliessen scheitert oder der
      Stop selbst abgebrochen wird.
    """

    def __init__(
        self,
        settings: Settings,
        simulation: Simulation,
        on_failure: Callable[[BaseException], None] | None = None,
    ) -> None:
        """Erzeugt die Bestandteile; :meth:`start` startet sie."""
        self.settings = settings
        self.simulation = simulation
        self.stats = LoopStats()
        self.on_failure = on_failure
        self.failure: BaseException | None = None
        self.tcp = TcpServer(
            simulation,
            settings.host,
            settings.tcp_port,
            idle_timeout=settings.tcp_idle_timeout,
            send_timeout=settings.tcp_send_timeout,
            max_line_bytes=settings.tcp_max_line_bytes,
            yield_every=settings.tcp_yield_every,
        )
        self._tasks: list[asyncio.Task[None]] = []
        self._stopping = False
        self._started = False

    async def start(self) -> None:
        """Startet Sim-Loop und TCP-Server; bei Fehler oder Abbruch bleibt nichts zurück."""
        if self._started:
            raise RuntimeError("Runtime wurde bereits gestartet")
        self._started = True
        try:
            self.spawn("sim-loop", run_simulation_loop(self.simulation, self.settings.physics_dt, self.stats))
            await self.tcp.start()
        except BaseException:
            await self._shutdown()
            raise

    def spawn(self, name: str, coroutine: Coroutine[Any, Any, None]) -> asyncio.Task[None]:
        """Startet einen überwachten Hintergrund-Task (läuft bis :meth:`stop`)."""
        task = asyncio.create_task(coroutine, name=name)
        self._tasks.append(task)
        task.add_done_callback(self._task_done)
        return task

    def _task_done(self, task: asyncio.Task[None]) -> None:
        """Erkennt das unerwartete Ende eines überwachten Tasks und meldet es genau einmal."""
        if task.cancelled():
            if self._stopping:
                return
            error: BaseException = RuntimeError(f"Task {task.get_name()} wurde unerwartet abgebrochen")
        else:
            error = task.exception() or RuntimeError(f"Task {task.get_name()} wurde unerwartet beendet")
            if self._stopping and task.exception() is None:
                return
        log.error("Hintergrund-Task %s ausgefallen: %r", task.get_name(), error, exc_info=error)
        if self.failure is None:
            self.failure = error
            if self.on_failure is not None:
                self.on_failure(error)

    @property
    def running(self) -> bool:
        """Laufen Sim-Loop und TCP-Server, ohne dass ein Task ausgefallen ist?"""
        return self._started and not self._stopping and self.failure is None and self.tcp.running

    async def stop(self) -> None:
        """Beendet zuerst den TCP-Server (Motorstopp), dann alle Tasks (idempotent)."""
        await self._shutdown()

    async def _shutdown(self) -> None:
        """TCP schliessen; die Tasks werden in jedem Fall beendet (``finally``)."""
        self._stopping = True
        try:
            await self.tcp.close()
        except Exception:                                   # Schliessen gescheitert: Loop trotzdem beenden
            log.exception("TCP-Server liess sich nicht sauber schliessen")
        finally:
            tasks, self._tasks = self._tasks, []
            for task in tasks:
                task.cancel()
            if tasks:
                await asyncio.wait(tasks)                   # Ergebnisse beobachtet der done-Callback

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
) -> int:
    """Headless-Betrieb (M8): Simulation + TCP-Server bis SIGINT/SIGTERM; liefert den Exit-Code.

    ``extra`` startet optional einen zusätzlichen Task in derselben Loop (nur für
    Messungen, z. B. regelmässige Szenenänderungen in ``benchmarks/``). Fällt ein
    Hintergrund-Task aus, endet der Betrieb mit Exit-Code 1 (F-32).
    """
    stop = asyncio.Event()
    runtime = Runtime(settings, Simulation(load_scene(settings.scene_path)), on_failure=lambda _: stop.set())
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)
    await runtime.start()
    print(
        f"RobiEmu (headless) TCP-Server läuft auf {settings.host}:{runtime.tcp.port}, "
        f"Physik {settings.physics_hz:g} Hz  (Beenden mit Ctrl+C)",
        flush=True,
    )
    if extra is not None:
        runtime.spawn("extra", extra(runtime))
    try:
        await stop.wait()
    finally:
        await runtime.stop()
        print(f"RobiEmu beendet. {runtime.summary()}", flush=True)
    if runtime.failure is not None:
        print(f"RobiEmu wegen eines Fehlers beendet: {runtime.failure!r}", file=sys.stderr, flush=True)
        return 1
    return 0
