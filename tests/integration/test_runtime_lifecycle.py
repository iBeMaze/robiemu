"""Lebenszyklus der Runtime und des Webservers (M10): F-32, F-15 und ausfallende Hintergrund-Tasks.

Geprüft wird, dass nach Fehlern, Abbrüchen und Ausfällen keine Tasks, Sockets
oder Prozesse zurückbleiben und dass ein Ausfall nicht unbemerkt bleibt.
"""

from __future__ import annotations

import asyncio
import logging
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from robiemu.__main__ import serve_web, uvicorn_config
from robiemu.config import Settings
from robiemu.model.environment import example_scene
from robiemu.model.simulation import Simulation
from robiemu.runtime import Runtime, run_headless

ROOT = Path(__file__).resolve().parents[2]
TIMEOUT_S = 15.0


@contextmanager
def busy_port() -> Iterator[int]:
    """Ein belegter TCP-Port (lauschender Socket)."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        yield sock.getsockname()[1]


def other_tasks() -> set[asyncio.Task]:
    """Alle Tasks der laufenden Loop ausser dem eigenen."""
    return {task for task in asyncio.all_tasks() if task is not asyncio.current_task()}


def port_is_free(port: int) -> bool:
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            return False
        return True


def runtime(port: int = 0, failures: list | None = None) -> Runtime:
    return Runtime(Settings(tcp_port=port), Simulation(example_scene()),
                   on_failure=None if failures is None else failures.append)


# --------------------------------------------------------------------------- F-32: Start


def test_f32_busy_tcp_port_start_fails_and_releases_everything() -> None:
    async def scenario() -> None:
        with busy_port() as port:
            rt = runtime(port)
            with pytest.raises(OSError):
                await rt.start()
            assert rt._tasks == [] and other_tasks() == set()            # Sim-Loop wurde beendet
            steps = rt.stats.steps
            await asyncio.sleep(0.05)
            assert rt.stats.steps == steps and not rt.running            # Simulation läuft nicht weiter
    asyncio.run(scenario())


def test_f32_cancel_during_start_leaves_nothing(monkeypatch) -> None:
    async def scenario() -> None:
        rt = runtime()

        async def hanging_start() -> None:
            await asyncio.sleep(3600)

        monkeypatch.setattr(rt.tcp, "start", hanging_start)
        starting = asyncio.create_task(rt.start())
        await asyncio.sleep(0.05)
        starting.cancel()
        with pytest.raises(asyncio.CancelledError):
            await starting
        assert rt._tasks == [] and other_tasks() == set()
    asyncio.run(scenario())


def test_f32_start_twice_is_rejected() -> None:
    async def scenario() -> None:
        rt = runtime()
        await rt.start()
        try:
            with pytest.raises(RuntimeError, match="bereits gestartet"):
                await rt.start()
        finally:
            await rt.stop()
        assert other_tasks() == set()
    asyncio.run(scenario())


# --------------------------------------------------------------------------- F-32: Stop


def test_f32_tcp_close_error_does_not_prevent_loop_stop(monkeypatch, caplog) -> None:
    async def scenario() -> None:
        rt = runtime()
        await rt.start()
        port = rt.tcp.port
        original_close = rt.tcp.close

        async def broken_close() -> None:
            raise OSError("Schliessen gescheitert (Test)")

        monkeypatch.setattr(rt.tcp, "close", broken_close)
        with caplog.at_level(logging.ERROR, logger="robiemu.runtime"):
            await rt.stop()                                              # kein Fehler nach aussen
        assert "liess sich nicht sauber schliessen" in caplog.text
        assert rt._tasks == [] and other_tasks() == set()               # Sim-Loop trotzdem beendet
        assert rt.failure is None
        await original_close()                                           # Port für die Prüfung freigeben
        assert port_is_free(port)
    asyncio.run(scenario())


def test_f32_cancel_during_stop_still_ends_loop(monkeypatch) -> None:
    async def scenario() -> None:
        rt = runtime()
        await rt.start()
        original_close = rt.tcp.close

        async def hanging_close() -> None:
            await asyncio.sleep(3600)

        monkeypatch.setattr(rt.tcp, "close", hanging_close)
        stopping = asyncio.create_task(rt.stop())
        await asyncio.sleep(0.05)
        stopping.cancel()
        with pytest.raises(asyncio.CancelledError):
            await stopping
        assert rt._tasks == [] and other_tasks() == set()
        await original_close()
    asyncio.run(scenario())


def test_f32_stop_releases_port_and_stops_motors() -> None:
    async def scenario() -> None:
        rt = runtime()
        await rt.start()
        port = rt.tcp.port
        await rt.stop()
        await rt.stop()                                                  # idempotent
        assert port_is_free(port) and other_tasks() == set()
    asyncio.run(scenario())


# --------------------------------------------------------------------------- Ausfall eines Hintergrund-Tasks


def test_crashing_simulation_loop_is_reported_once(monkeypatch, caplog) -> None:
    calls = {"n": 0}
    original_step = Simulation.step

    def crashing_step(self, dt):
        calls["n"] += 1
        if calls["n"] == 5:
            raise RuntimeError("Absturz in step (Test)")
        original_step(self, dt)

    monkeypatch.setattr(Simulation, "step", crashing_step)

    async def scenario() -> None:
        failures: list[BaseException] = []
        rt = runtime(failures=failures)
        with caplog.at_level(logging.ERROR, logger="robiemu.runtime"):
            await rt.start()
            deadline = time.monotonic() + 3
            while not failures and time.monotonic() < deadline:
                await asyncio.sleep(0.01)
            assert [str(f) for f in failures] == ["Absturz in step (Test)"]
            assert rt.failure is failures[0] and not rt.running
            await rt.stop()
        assert "Hintergrund-Task sim-loop ausgefallen" in caplog.text
        assert other_tasks() == set()
    asyncio.run(scenario())


def test_background_task_that_ends_or_fails_is_reported() -> None:
    async def scenario() -> None:
        failures: list[BaseException] = []
        rt = runtime(failures=failures)
        await rt.start()

        async def ends() -> None:
            return None

        async def fails() -> None:
            raise ValueError("kaputt")

        rt.spawn("endet", ends())
        rt.spawn("fehler", fails())
        await asyncio.sleep(0.05)
        await rt.stop()
        assert len(failures) == 1                                        # genau einmal gemeldet
        assert "endet" in str(failures[0]) or "kaputt" in str(failures[0])
        assert rt.failure is failures[0]
    asyncio.run(scenario())


def test_no_unobserved_task_exception(monkeypatch) -> None:
    """Der Ausfall wird im done-Callback abgeholt: kein 'Task exception was never retrieved'."""
    reported: list[dict] = []

    async def scenario() -> None:
        asyncio.get_running_loop().set_exception_handler(lambda loop, context: reported.append(context))
        rt = runtime(failures=[])

        async def fails() -> None:
            raise ValueError("kaputt")

        await rt.start()
        rt.spawn("fehler", fails())
        await asyncio.sleep(0.05)
        await rt.stop()

    asyncio.run(scenario())
    import gc
    gc.collect()
    assert reported == []


def test_headless_exits_with_code_1_when_a_task_fails() -> None:
    async def failing(_: Runtime) -> None:
        await asyncio.sleep(0.05)
        raise RuntimeError("Messtask fällt aus (Test)")

    code = asyncio.run(asyncio.wait_for(run_headless(Settings(tcp_port=0, headless=True), failing), TIMEOUT_S))
    assert code == 1


# --------------------------------------------------------------------------- Webserver: Start, Ausfall, F-15


def test_web_start_fails_with_exit_code_1_on_busy_tcp_port() -> None:
    with busy_port() as port:
        code = asyncio.run(asyncio.wait_for(serve_web(Settings(http_port=0, tcp_port=port)), TIMEOUT_S))
    assert code == 1


def test_web_server_exits_with_code_1_when_simulation_crashes(monkeypatch) -> None:
    calls = {"n": 0}
    original_step = Simulation.step

    def crashing_step(self, dt):
        calls["n"] += 1
        if calls["n"] == 20:
            raise RuntimeError("Absturz in step (Test)")
        original_step(self, dt)

    monkeypatch.setattr(Simulation, "step", crashing_step)
    started = time.monotonic()
    code = asyncio.run(asyncio.wait_for(serve_web(Settings(http_port=0, tcp_port=0)), TIMEOUT_S))
    assert code == 1 and time.monotonic() - started < 5


def test_f15_uvicorn_config_has_one_worker_despite_web_concurrency(monkeypatch) -> None:
    monkeypatch.setenv("WEB_CONCURRENCY", "4")
    config = uvicorn_config(object(), Settings())
    assert config.workers == 1 and not config.reload and not config.use_subprocess


def _children(pid: int) -> list[int]:
    children: list[int] = []
    for task in Path(f"/proc/{pid}/task").iterdir():
        text = (task / "children").read_text().split()
        children += [int(c) for c in text]
    return children


@pytest.mark.skipif(not Path("/proc/self/task").exists(), reason="braucht Linux /proc")
def test_f15_web_concurrency_does_not_create_more_processes() -> None:
    """Regression F-15: Mit WEB_CONCURRENCY=4 startet genau ein Prozess mit einer Simulation."""
    env = {**os.environ, "WEB_CONCURRENCY": "4"}
    process = subprocess.Popen(
        [sys.executable, "-m", "robiemu", "--http-port", "0", "--tcp-port", "0"],
        cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    try:
        deadline = time.monotonic() + TIMEOUT_S
        line = ""
        while "RobiEmu läuft auf" not in line:
            assert time.monotonic() < deadline and process.poll() is None, line
            line = process.stdout.readline()
        http_port = int(line.split("http://127.0.0.1:")[1].split("/")[0])
        with urllib.request.urlopen(f"http://127.0.0.1:{http_port}/", timeout=5) as response:
            assert response.status == 200
        assert _children(process.pid) == []                              # keine Worker-Prozesse
        process.send_signal(signal.SIGTERM)
        output, _ = process.communicate(timeout=TIMEOUT_S)
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate()
    assert process.returncode == 0, output
    assert "RobiEmu beendet." in output and "Broadcast:" in output
