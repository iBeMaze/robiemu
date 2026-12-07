"""End-to-End (M10, TST-04): das originale Steuerprogramm ``pendeln`` bewegt den Robi sichtbar im Browser.

* Server: ``python -m robiemu`` wie beim Benutzer (eigener Prozess, freie Ports,
  freie Szene ``scenes/frei.json``).
* Programm: ``tools/run_robi_program.py pendeln 1`` führt die unveränderte
  Notebook-Zelle aus ``RobiV0_Abgabe.ipynb`` mit der unveränderten RobiAPI aus
  (eigener Prozess). Nur Host, Port und das Argument sind Startparameter.
* Beobachter: ein echter Chromium (DevTools-Protokoll) liest die angezeigte
  Pose und die Darstellungszähler; parallel zeichnet ein WebSocket-Client die
  Snapshots des Servers auf.

Erwartung (Notebook-Logik): 2 s warten, 2 s ``drive(100)``, 1 s Stopp, 4 s
``drive(-50)``, 3 s warten, dasselbe ein zweites Mal, dann ``stop`` und
Trennen. Vorwärts und rückwärts ergeben denselben Weg (2 s · v = 4 s · v/2),
der Robi endet also wieder an der Startposition. Läuft in Echtzeit (≈ 19 s),
deshalb ``e2e``.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
from websockets.sync.client import connect

from robiemu.model.profiles import ROBI_V4_1

ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "tools" / "run_robi_program.py"
SCENE = ROOT / "scenes" / "frei.json"
START_X, START_Y = 0.6, 0.75
TIMEOUT_S = 15.0


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


cdp = _load("robiemu_test_cdp_e2e", Path(__file__).with_name("cdp.py"))
runner = _load("robiemu_run_robi_program", RUNNER)
BROWSER = cdp.find_browser()

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.skipif(BROWSER is None, reason="kein Chromium-Browser installiert"),
    pytest.mark.skipif(not (runner.ROBI_DIR / "RobiV0_Abgabe.ipynb").exists(),
                       reason="Referenzunterlagen fehlen (references/ ist nicht im Repository)"),
]


class ServerProcess:
    """``python -m robiemu`` als eigener Prozess; Ports aus der Startmeldung."""

    def __init__(self, *args: str) -> None:
        self.process = subprocess.Popen(
            [sys.executable, "-m", "robiemu", "--http-port", "0", "--tcp-port", "0", *args],
            cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        self.lines: list[str] = []
        deadline = time.monotonic() + TIMEOUT_S
        while True:
            assert time.monotonic() < deadline and self.process.poll() is None, "".join(self.lines)
            line = self.process.stdout.readline()
            self.lines.append(line)
            match = re.search(r"läuft auf http://127\.0\.0\.1:(\d+)/ – TCP-Server 127\.0\.0\.1:(\d+)", line)
            if match:
                self.http_port, self.tcp_port = int(match[1]), int(match[2])
                break
        self._reader = threading.Thread(target=self._read, daemon=True)
        self._reader.start()

    def _read(self) -> None:
        for line in self.process.stdout:
            self.lines.append(line)

    def stop(self) -> str:
        self.process.terminate()
        try:
            self.process.wait(timeout=TIMEOUT_S)
        finally:
            if self.process.poll() is None:
                self.process.kill()
                self.process.wait()
        self._reader.join(timeout=5)
        return "".join(self.lines)


def _runs(values: list[int]) -> list[int]:
    """Folge ohne Wiederholungen: [0, 0, 100, 100, 0] → [0, 100, 0]."""
    return [v for i, v in enumerate(values) if i == 0 or v != values[i - 1]]


def test_original_pendeln_moves_robot_visibly_in_browser(tmp_path: Path) -> None:
    server = ServerProcess("--scene", str(SCENE))
    browser = cdp.Browser(BROWSER)
    snapshots: list[dict] = []
    displayed: list[tuple[float, str, str]] = []
    try:
        browser.navigate(f"http://127.0.0.1:{server.http_port}/")
        browser.wait_for("document.getElementById('robot-pose').textContent.startsWith('x 0.600')")
        with connect(f"ws://127.0.0.1:{server.http_port}/ws", max_queue=None, max_size=None) as ws:
            program = subprocess.Popen(
                [sys.executable, str(RUNNER), "pendeln", "1", "--host", "localhost", "--port", str(server.tcp_port)],
                cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            )
            started = time.monotonic()
            next_sample = started
            try:
                while program.poll() is None:
                    assert time.monotonic() - started < 40, "pendeln endet nicht"
                    try:
                        message = json.loads(ws.recv(timeout=0.05))
                        if message["type"] == "snapshot":
                            snapshots.append(message)
                    except TimeoutError:
                        pass
                    if time.monotonic() >= next_sample:          # angezeigte Werte im Browser (≈ 10 Hz)
                        next_sample += 0.1
                        displayed.append((time.monotonic() - started,
                                          browser.evaluate("document.getElementById('robot-pose').textContent"),
                                          browser.evaluate("document.getElementById('tcp-state').textContent")))
                output = program.communicate(timeout=TIMEOUT_S)[0]
            finally:
                if program.poll() is None:
                    program.kill()
                    program.communicate()
            duration = time.monotonic() - started
            time.sleep(0.5)
            final_text = browser.evaluate("document.getElementById('robot-pose').textContent")
            final_tcp = browser.evaluate("document.getElementById('tcp-state').textContent")
            stats = browser.evaluate("window.robiemu.stats")
            if os.environ.get("ROBIEMU_SCREENSHOT_DIR"):
                browser.screenshot(Path(os.environ["ROBIEMU_SCREENSHOT_DIR"]) / "m10_pendeln_ende.png")
        console_problems = [m for m in browser.console if m["level"] in ("error", "warning")]
        exceptions = list(browser.exceptions)
    finally:
        browser.close()
        log = server.stop()

    # Programm: unverändertes Original, ordnungsgemäss beendet
    assert program.returncode == 0, output
    assert "Pendeln" in output and "Programm beendet." in output
    assert 17.0 < duration < 25.0, duration                              # 2 + 2·(2+1+4) + 3 s ≈ 19 s

    # Bewegungsablauf laut Server-Snapshots: vorwärts, Stopp, rückwärts, Stopp, zweimal
    # (das letzte stop() und das Trennen folgen unmittelbar aufeinander; der Stillstand am Ende liegt nach dem Trennen)
    assert _runs([s["robot"]["motors"]["left"] for s in snapshots]) == [0, 100, 0, -50, 0, 100, 0, -50, 0]
    assert _runs([s["connection"]["client_connected"] for s in snapshots]) == [False, True, False]
    xs = [s["robot"]["pose"]["x"] for s in snapshots]
    excursion = 2.0 * ROBI_V4_1.max_wheel_speed                          # 2 s mit voller Geschwindigkeit
    assert max(xs) == pytest.approx(START_X + excursion, abs=0.005)        # Fahrtrichtung: vorwärts = +x
    assert min(xs) == pytest.approx(START_X, abs=0.005)                    # nie hinter den Start
    end = snapshots[-1]["robot"]["pose"]
    assert end["x"] == pytest.approx(START_X, abs=0.005) and end["y"] == pytest.approx(START_Y, abs=1e-9)
    assert end["heading"] == pytest.approx(0.0, abs=1e-9)
    assert snapshots[-1]["robot"]["motors"] == {"left": 0, "right": 0}

    # Sichtbar im Browser: angezeigte Pose folgt der Bewegung, Status in use → idle
    shown_x = [float(text.split()[1]) for _, text, _ in displayed if text.startswith("x ")]
    assert max(shown_x) == pytest.approx(START_X + excursion, abs=0.01)
    assert any("in use" in tcp for _, _, tcp in displayed)
    assert final_text.startswith("x 0.600") and "idle" in final_tcp
    assert stats["rendered"] / duration >= 25, stats                     # NFR-10 im Browser (dargestellt)
    assert console_problems == [] and exceptions == []
    assert "RobiEmu beendet." in log
