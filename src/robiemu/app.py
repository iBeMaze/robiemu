"""Composition Root: setzt Model, Controller und View zusammen.

Hier entsteht die **eine** Simulation der Webapp (Startszene aus ``--scene``
oder die Beispielszene). Web-Controller, Runtime (Sim-Loop) und TCP-Server
verwenden **dieselbe** Instanz (ADR-17); es gibt keine Simulation pro Browser
und keine zweite Simulationsschleife.

M10: Der ``lifespan`` startet die :class:`robiemu.runtime.Runtime` (Sim-Loop
100 Hz und TCP-Server) und den periodischen Broadcast (30 Hz) als überwachten
Task der Runtime. Fällt einer dieser Tasks aus, ruft die Runtime ``on_fatal``
auf (``__main__`` beendet dann den Server mit Exit-Code 1, F-32).

``with_runtime=False`` liefert nur den Web-Controller ohne Sim-Loop, TCP-Server
und Broadcast (Vertragstests aus M9, deterministisch).

I/O-Einstiegspunkt, durch Integrationstests abgedeckt.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI

from robiemu.config import Settings
from robiemu.controller.web.actions import scene_catalog
from robiemu.controller.web.app import create_web_app
from robiemu.controller.web.messages import TcpStatus
from robiemu.model.simulation import Simulation
from robiemu.runtime import BroadcastStats, Runtime, load_scene, run_broadcast

log = logging.getLogger("robiemu.app")


def create_app(
    settings: Settings,
    simulation: Simulation | None = None,
    *,
    with_runtime: bool = True,
    on_fatal: Callable[[BaseException], None] | None = None,
) -> FastAPI:
    """Erzeugt die vollständige Anwendung; ``simulation`` nur für Tests vorgeben."""
    if simulation is None:
        simulation = Simulation(load_scene(settings.scene_path))
    scenes = scene_catalog(simulation.initial_scene)
    if not with_runtime:
        app = create_web_app(simulation, scenes)
        app.state.settings = settings
        app.state.simulation = simulation
        app.state.runtime = None
        return app

    runtime = Runtime(settings, simulation, on_failure=on_fatal)
    broadcast = BroadcastStats()

    def tcp_status() -> TcpStatus | None:
        """Metadaten für den Snapshot: tatsächlich gebundener Port und Peer (nur solange der Server läuft)."""
        if not runtime.tcp.running:
            return None
        return TcpStatus(settings.host, runtime.tcp.port, runtime.tcp.peer)

    @asynccontextmanager
    async def run(app: FastAPI) -> AsyncIterator[None]:
        await runtime.start()                    # Fehler (z. B. Port belegt) → Start der App scheitert
        hub = app.state.hub
        runtime.spawn("broadcast", run_broadcast(
            lambda: hub.clients > 0, app.state.snapshot_text, hub.publish, settings.broadcast_period, broadcast,
        ))
        log.info("Simulation %g Hz, Broadcast %g Hz, TCP-Server %s:%d",
                 settings.physics_hz, settings.broadcast_hz, settings.host, runtime.tcp.port)
        try:
            yield
        finally:
            await runtime.stop()
            print(f"RobiEmu beendet. {runtime.summary()}", flush=True)
            print(f"Broadcast: {broadcast.ticks} Takte, {broadcast.generated} Snapshots erzeugt, "
                  f"{broadcast.skipped} Takte übersprungen, max. Taktabstand {broadcast.max_gap * 1000:.1f} ms; "
                  f"Hub: {hub.snapshots_sent} Snapshots gesendet, {hub.snapshots_replaced} ersetzt, "
                  f"{hub.replies_sent} Antworten, {hub.dropped} Browser entfernt", flush=True)

    app = create_web_app(simulation, scenes, tcp_status=tcp_status, lifespan_hook=run)
    app.state.settings = settings
    app.state.simulation = simulation
    app.state.runtime = runtime
    app.state.broadcast = broadcast
    return app
