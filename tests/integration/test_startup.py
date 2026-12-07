"""Startet RobiEmu wie ein Benutzer (``python -m robiemu``) und ruft die Startseite ab."""

from __future__ import annotations

import socket
import subprocess
import sys
import time
import urllib.request

STARTUP_TIMEOUT_S = 15.0


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def test_python_m_robiemu_serves_start_page() -> None:
    port = _free_port()
    process = subprocess.Popen(
        [sys.executable, "-m", "robiemu", "--http-port", str(port), "--tcp-port", "0"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        deadline = time.monotonic() + STARTUP_TIMEOUT_S
        while True:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=1) as response:
                    body = response.read().decode("utf-8")
                    break
            except OSError:
                assert process.poll() is None, process.stdout.read()
                assert time.monotonic() < deadline, "Server ist nicht rechtzeitig gestartet"
                time.sleep(0.1)
        assert response.status == 200
        assert "<h1>RobiEmu</h1>" in body
    finally:
        process.terminate()
        try:
            output, _ = process.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()                                     # kein verwaister Server
            output, _ = process.communicate()
            raise AssertionError(f"Server reagiert nicht auf SIGTERM und wurde getötet:\n{output}") from None
    assert f"RobiEmu läuft auf http://127.0.0.1:{port}/" in output
