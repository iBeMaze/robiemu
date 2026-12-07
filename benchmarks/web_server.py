"""Webserver für Messungen (M10): wie ``python -m robiemu`` plus Messpunkt ``GET /bench/stats``.

Aufruf::

    python benchmarks/web_server.py [robiemu-Optionen]

Der Messpunkt liefert die Zähler von Sim-Loop, Broadcast, Hub und Sensor-Cache
sowie die CPU-Zeit des Prozesses. Mit ``?reset=1`` werden die Höchstwerte
(grösster Loop- und Taktabstand, lange Abstände) für ein neues Messfenster
zurückgesetzt. Die Zähler werden in derselben Event-Loop gelesen wie sie
geschrieben werden (kein Thread). Die eigentliche Anwendung bleibt
unverändert; nur für Messungen, die Anwendung startet mit ``python -m robiemu``.
"""

from __future__ import annotations

import asyncio
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fastapi import FastAPI  # noqa: E402
from starlette.routing import Route  # noqa: E402
from starlette.requests import Request  # noqa: E402
from starlette.responses import JSONResponse  # noqa: E402

from robiemu.__main__ import _ignore_signal, serve_web  # noqa: E402
from robiemu.config import parse_args  # noqa: E402


def add_stats_route(app: FastAPI) -> None:
    """Hängt ``/bench/stats`` vor die statische View (die ``/`` sonst abfangen würde)."""

    async def stats(request: Request) -> JSONResponse:
        runtime, broadcast, hub = app.state.runtime, app.state.broadcast, app.state.hub
        hits, misses = runtime.simulation.sensor_cache_stats
        times = os.times()
        data = {
            "monotonic": time.monotonic(),
            "cpu_s": times.user + times.system,
            "steps": runtime.stats.steps,
            "dropped_s": runtime.stats.dropped,
            "loop_max_gap_ms": runtime.stats.max_gap * 1000,
            "loop_long_gaps": runtime.stats.long_gaps,
            "sim_time": runtime.simulation.time,
            "paused": runtime.simulation.paused,
            "cache_hits": hits,
            "cache_misses": misses,
            "broadcast_ticks": broadcast.ticks,
            "broadcast_generated": broadcast.generated,
            "broadcast_skipped": broadcast.skipped,
            "broadcast_max_gap_ms": broadcast.max_gap * 1000,
            "hub_clients": hub.clients,
            "hub_snapshots_sent": hub.snapshots_sent,
            "hub_snapshots_replaced": hub.snapshots_replaced,
            "hub_replies_sent": hub.replies_sent,
            "hub_dropped": hub.dropped,
            "tcp_connected": runtime.tcp.connected,
        }
        if request.query_params.get("reset"):
            runtime.stats.max_gap = 0.0
            runtime.stats.long_gaps = 0
            broadcast.max_gap = 0.0
        return JSONResponse(data)

    app.router.routes.insert(0, Route("/bench/stats", stats))


if __name__ == "__main__":
    import signal

    settings = parse_args(sys.argv[1:])
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, _ignore_signal)
    sys.exit(asyncio.run(serve_web(settings, add_stats_route)))
