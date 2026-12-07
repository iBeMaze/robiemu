"""Gemeinsame Hilfsmittel für die TCP-Integrationstests (M8).

* ``robi_api``: die **unveränderte** Original-``RobiAPI`` aus ``references/``
  (OQ-27, Prompt 029: nicht im Repository). Fehlen die Dateien, werden die
  Kompatibilitätstests ausdrücklich **übersprungen**. Weichen vorhandene
  Dateien von den Originalen ab (SHA-256), **schlagen** sie mit verständlicher
  Meldung **fehl**. Der Ort lässt sich mit ``ROBIEMU_ROBI_DIR`` überschreiben
  (z. B. zum Prüfen des Verhaltens ohne Referenzen).
* ``runtime_factory``: startet die echte :class:`robiemu.runtime.Runtime`
  (Sim-Loop mit 100 Hz und TCP-Server) in einer eigenen Event-Loop in einem
  Hilfs-Thread. Die synchronen Clients laufen im Test-Thread, also ausserhalb
  der Server-Event-Loop. Zustandsabfragen laufen über ``call`` threadsicher
  in der Server-Loop. Beim Abbau wird geprüft, dass keine Tasks übrig bleiben.
"""

from __future__ import annotations

import asyncio
import dataclasses
import hashlib
import importlib.util
import os
import socket
import sys
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from robiemu.config import Settings
from robiemu.model.environment import Scene, example_scene
from robiemu.model.simulation import Simulation
from robiemu.runtime import Runtime

ROBI_DIR = Path(os.environ.get(
    "ROBIEMU_ROBI_DIR", Path(__file__).resolve().parents[2] / "references" / "Robi4" / "Robi"
))
ORIGINAL_SHA256 = {
    "RobiAPI.py": "61e7f45deb88ad07c276fc3efaaa68b5c5085fda17b5908973bf0eec521eb48b",
    "Verbindung.py": "9e79e1aa9fd86d8b989c9b278bad1ee646c8d4e433e5ca3f24b25feba7784e59",
}
CLIENT_TIMEOUT = 5.0   # s, Schutz gegen hängende Tests (Socket-Option, Dateien unverändert)


def reference_problem() -> tuple[str, str] | None:
    """Prüft die Referenzdateien: ``None`` (in Ordnung), ``("fehlt", Meldung)`` oder ``("abweichend", Meldung)``."""
    for name, digest in ORIGINAL_SHA256.items():
        path = ROBI_DIR / name
        if not path.is_file():
            return "fehlt", f"Original-Referenz fehlt: {path} (Kompatibilitätstest NICHT ausgeführt)"
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != digest:
            return "abweichend", (
                f"Referenzdatei {path} ist nicht das unveränderte Original: SHA-256 {actual}, "
                f"erwartet {digest}. Originaldatei wiederherstellen; die Kompatibilität mit der "
                f"Original-RobiAPI lässt sich mit einer veränderten Datei nicht nachweisen."
            )
    return None


def _load_robi_api() -> type:
    """Lädt die Original-RobiAPI unverändert; fehlend → ``skip``, verändert → ``fail``."""
    problem = reference_problem()
    if problem is not None:
        kind, message = problem
        if kind == "fehlt":
            pytest.skip(message)
        pytest.fail(message, pytrace=False)
    if "Verbindung" not in sys.modules:          # RobiAPI.py macht "from Verbindung import *"
        spec = importlib.util.spec_from_file_location("Verbindung", ROBI_DIR / "Verbindung.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules["Verbindung"] = module
        spec.loader.exec_module(module)       # type: ignore[union-attr]
    spec = importlib.util.spec_from_file_location("RobiAPI", ROBI_DIR / "RobiAPI.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)           # type: ignore[union-attr]
    return module.RobiAPI


@pytest.fixture(scope="session")
def robi_api_class() -> type:
    """Klasse ``RobiAPI`` aus den unveränderten Referenzdateien."""
    return _load_robi_api()


@pytest.fixture
def robi_api(robi_api_class: type, request: pytest.FixtureRequest) -> Callable[..., Any]:
    """Fabrik: verbundene ``RobiAPI`` mit Schutz-Timeout; trennt beim Abbau."""
    clients: list[Any] = []

    def connect(port: int, protokollierung: bool = False) -> Any:
        api = robi_api_class("127.0.0.1", port, protokollierung)
        api.verbindung.gibSocket().settimeout(CLIENT_TIMEOUT)
        api.connect()
        clients.append(api)
        return api

    yield connect
    for api in clients:
        api.disconnect()


class RuntimeHandle:
    """Laufende Runtime in einem Hilfs-Thread mit eigener Event-Loop."""

    def __init__(self, settings: Settings, scene: Scene) -> None:
        """Startet Loop-Thread und Runtime (Sim-Loop + TCP-Server)."""
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self.loop.run_forever, name="robiemu-test-loop", daemon=True)
        self.thread.start()
        self.runtime = self.run(self._create(settings, scene))
        self.port: int = self.call(lambda: self.runtime.tcp.port)

    @staticmethod
    async def _create(settings: Settings, scene: Scene) -> Runtime:
        runtime = Runtime(settings, Simulation(scene))
        await runtime.start()
        return runtime

    def run(self, coroutine: Any, timeout: float = 10.0) -> Any:
        """Führt eine Coroutine in der Server-Loop aus und wartet auf das Ergebnis."""
        return asyncio.run_coroutine_threadsafe(coroutine, self.loop).result(timeout)

    def call(self, function: Callable[[], Any]) -> Any:
        """Führt eine synchrone Funktion in der Server-Loop aus (threadsicherer Model-Zugriff)."""
        async def wrapper() -> Any:
            return function()
        return self.run(wrapper())

    @property
    def sim(self) -> Simulation:
        """Simulation (nur über :meth:`call` lesen)."""
        return self.runtime.simulation

    def wait_until(self, predicate: Callable[[Simulation], bool], timeout: float = 3.0) -> None:
        """Wartet, bis ``predicate(sim)`` in der Server-Loop wahr ist."""
        deadline = time.monotonic() + timeout
        while not self.call(lambda: predicate(self.sim)):
            assert time.monotonic() < deadline, "Bedingung nicht rechtzeitig erfüllt"
            time.sleep(0.01)

    def stop(self) -> list[str]:
        """Stoppt die Runtime kontrolliert; liefert die Namen übrig gebliebener Tasks."""
        async def shutdown() -> list[str]:
            await self.runtime.stop()
            current = asyncio.current_task()
            return [t.get_name() for t in asyncio.all_tasks() if t is not current and not t.done()]
        leftovers = self.run(shutdown())
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.thread.join(5)
        self.loop.close()
        return leftovers


def open_socket_count() -> int | None:
    """Anzahl offener Socket-Deskriptoren dieses Prozesses (nur Linux, sonst ``None``)."""
    fd_dir = Path("/proc/self/fd")
    if not fd_dir.is_dir():
        return None
    count = 0
    for fd in fd_dir.iterdir():
        try:
            count += os.readlink(fd).startswith("socket:")
        except OSError:
            pass
    return count


@pytest.fixture
def runtime_factory() -> Iterator[Callable[..., RuntimeHandle]]:
    """Fabrik für laufende Runtimes (TCP-Port 0); Abbau prüft das kontrollierte Herunterfahren."""
    handles: list[RuntimeHandle] = []

    def start(scene: Scene | None = None, **overrides: Any) -> RuntimeHandle:
        settings = dataclasses.replace(Settings(tcp_port=0), **overrides)
        handle = RuntimeHandle(settings, scene or example_scene())
        handles.append(handle)
        return handle

    yield start
    for handle in handles:
        if handle.loop.is_running():
            assert handle.stop() == []


def raw_client(port: int, timeout: float = CLIENT_TIMEOUT) -> socket.socket:
    """Raw-Socket mit ``TCP_NODELAY`` (jedes ``send`` als eigenes Paket)."""
    sock = socket.create_connection(("127.0.0.1", port), timeout=timeout)
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    return sock


def read_lines(sock: socket.socket, count: int) -> list[bytes]:
    """Liest genau ``count`` Zeilen (inkl. ``\\r\\n``); bricht bei EOF ab."""
    buffer, lines = b"", []
    while len(lines) < count:
        chunk = sock.recv(65536)
        if not chunk:
            break
        buffer += chunk
        while b"\n" in buffer and len(lines) < count:
            line, buffer = buffer.split(b"\n", 1)
            lines.append(line + b"\n")
    assert buffer == b"", f"unerwartete zusätzliche Daten: {buffer!r}"
    return lines


def assert_closed_by_server(sock: socket.socket, timeout: float = 3.0) -> bytes:
    """Liest bis EOF (Server hat geschlossen) und liefert die restlichen Daten."""
    sock.settimeout(timeout)
    data = b""
    while True:
        try:
            chunk = sock.recv(65536)
        except ConnectionResetError:
            return data
        if not chunk:
            return data
        data += chunk


def assert_no_more_data(sock: socket.socket, wait: float = 0.2) -> None:
    """Innerhalb von ``wait`` Sekunden kommen keine weiteren Daten."""
    sock.settimeout(wait)
    try:
        data = sock.recv(65536)
    except TimeoutError:
        return
    finally:
        sock.settimeout(CLIENT_TIMEOUT)
    raise AssertionError(f"unerwartete Daten: {data!r}")


@pytest.fixture
def net() -> SimpleNamespace:
    """Hilfsfunktionen für Raw-Socket-Clients (als Fixture, wegen ``--import-mode=importlib``)."""
    return SimpleNamespace(
        raw_client=raw_client,
        read_lines=read_lines,
        assert_closed_by_server=assert_closed_by_server,
        assert_no_more_data=assert_no_more_data,
        open_socket_count=open_socket_count,
    )


@pytest.fixture
def robi_reference_check() -> Callable[[], tuple[str, str] | None]:
    """Prüffunktion für die Referenzdateien (für ``test_reference_files.py``)."""
    return reference_problem


# --------------------------------------------------------------------------- Web: echter uvicorn-Server (M9)


@pytest.fixture
def web_server() -> Iterator[Callable[[Any], int]]:
    """Startet eine ASGI-App in einem echten uvicorn-Server (eigener Thread, freier Port).

    Liefert eine Fabrik ``start(app) -> port``. Alle Server werden am Testende
    kontrolliert beendet; ein hängender Server lässt den Test fehlschlagen.
    """
    import uvicorn

    started: list[tuple[Any, threading.Thread]] = []

    def start(app: Any) -> int:
        config = uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning", ws_ping_interval=None)
        server = uvicorn.Server(config)
        thread = threading.Thread(target=server.run, daemon=True, name="uvicorn-test")
        thread.start()
        started.append((server, thread))
        deadline = time.monotonic() + 10
        while not server.started:
            assert thread.is_alive() and time.monotonic() < deadline, "uvicorn nicht gestartet"
            time.sleep(0.01)
        return server.servers[0].sockets[0].getsockname()[1]

    yield start
    for server, _ in started:
        server.should_exit = True
    for _, thread in started:
        thread.join(timeout=10)
        assert not thread.is_alive(), "uvicorn wurde nicht beendet"
