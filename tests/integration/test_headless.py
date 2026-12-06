"""Startet ``python -m robiemu --headless`` als eigenen Prozess und steuert ihn mit der Original-RobiAPI."""

from __future__ import annotations

import re
import signal
import subprocess
import sys
import threading
import time

import pytest

STARTUP_TIMEOUT_S = 15.0
SHUTDOWN_TIMEOUT_S = 10.0


def _stop(process: subprocess.Popen[str], sig: int) -> str:
    """Sendet ``sig`` und wartet auf das Ende; hängt der Prozess, wird er getötet (kein verwaister Server)."""
    process.send_signal(sig)
    try:
        output, _ = process.communicate(timeout=SHUTDOWN_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        process.kill()
        output, _ = process.communicate()
        raise AssertionError(f"Server reagiert nicht auf Signal {sig} und wurde getötet:\n{output}") from None
    return output


def _spawn_until(command: list[str], pattern: str) -> tuple[subprocess.Popen[str], re.Match[str], list[str]]:
    """Startet ``command`` und liest Zeilen, bis ``pattern`` erscheint.

    Ein Wächter-Timer tötet den Prozess nach ``STARTUP_TIMEOUT_S``. Damit endet
    ein blockierendes ``readline``. Bei jedem Fehler (Timeout, vorzeitiges Ende,
    Exception, Abbruch) wird der Prozess getötet und eingesammelt.
    """
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    watchdog = threading.Timer(STARTUP_TIMEOUT_S, process.kill)
    watchdog.start()
    lines: list[str] = []
    try:
        while line := process.stdout.readline():
            lines.append(line)
            match = re.search(pattern, line)
            if match:
                return process, match, lines
        raise AssertionError("Prozess nicht rechtzeitig gestartet oder vorzeitig beendet:\n" + "".join(lines))
    except BaseException:
        process.kill()
        process.communicate()
        raise
    finally:
        watchdog.cancel()


def _start_headless(*args: str) -> tuple[subprocess.Popen[str], int, list[str]]:
    process, match, lines = _spawn_until(
        [sys.executable, "-m", "robiemu", "--headless", "--tcp-port", "0", *args],
        r"RobiEmu \(headless\) TCP-Server läuft auf 127\.0\.0\.1:(\d+)",
    )
    return process, int(match.group(1)), lines


def test_headless_server_with_original_robiapi(robi_api) -> None:
    process, port, lines = _start_headless()
    try:
        api = robi_api(port)
        api.drive(50)
        api.getDistSensorValues()
        assert len(api.sensorwerte) == 10 and all(isinstance(v, int) for v in api.sensorwerte)
        api.setPatternLED(0, 0, True)
        api.stop()
        api.disconnect()
        time.sleep(0.2)
    finally:
        output = _stop(process, signal.SIGINT)                  # Ctrl+C
    log = "".join(lines) + output
    assert process.returncode == 0, log
    assert "Steuerprogramm verbunden" in log and "regulär beendet" in log
    assert "TCP-Server beendet" in log
    assert re.search(r"RobiEmu beendet\. Laufzeit [\d.]+ s, Physikschritte \d+", log), log


def test_headless_server_loads_scene_file(robi_api, tmp_path) -> None:
    scene = tmp_path / "wand.json"
    scene.write_text(
        '{"name": "wand", "arena": {"width": 1.0, "height": 1.0},'
        ' "robot_start": {"x": 0.3, "y": 0.5, "heading": 0.0},'
        ' "obstacles": [{"id": "w", "shape": {"type": "rect", "x": 0.5, "y": 0.0, "w": 0.05, "h": 1.0}}]}',
        encoding="utf-8",
    )
    process, port, _ = _start_headless("--scene", str(scene))
    try:
        api = robi_api(port)
        api.getDistSensorValues()
        assert api.sensorwerte[2] < 1000                       # Wand vor dem Robi sichtbar
        api.disconnect()
    finally:
        _stop(process, signal.SIGTERM)
    assert process.returncode == 0


# --------------------------------------------------------------------------- Prozess-Aufräumen (keine verwaisten Server)


@pytest.fixture
def spawned(monkeypatch) -> list[subprocess.Popen[str]]:
    """Merkt sich alle von ``_spawn_until`` gestarteten Prozesse."""
    processes: list[subprocess.Popen[str]] = []
    real_popen = subprocess.Popen

    def recording(*args, **kwargs):
        process = real_popen(*args, **kwargs)
        processes.append(process)
        return process

    monkeypatch.setattr(subprocess, "Popen", recording)
    return processes


def test_startup_timeout_kills_silent_process(monkeypatch, spawned) -> None:
    monkeypatch.setattr(sys.modules[__name__], "STARTUP_TIMEOUT_S", 0.5)
    started = time.monotonic()
    with pytest.raises(AssertionError, match="nicht rechtzeitig"):
        _spawn_until([sys.executable, "-c", "import time; time.sleep(60)"], "nie")
    assert time.monotonic() - started < 10
    assert spawned and spawned[0].returncode is not None      # getötet und eingesammelt


def test_startup_exception_kills_process(spawned) -> None:
    with pytest.raises(re.error):                              # Exception beim Auswerten der ersten Zeile
        _spawn_until([sys.executable, "-c", "print('bereit', flush=True); import time; time.sleep(60)"], "(")
    assert spawned[0].returncode is not None


def test_stop_kills_process_ignoring_signal(monkeypatch, spawned) -> None:
    monkeypatch.setattr(sys.modules[__name__], "SHUTDOWN_TIMEOUT_S", 0.5)
    process, _, _ = _spawn_until([sys.executable, "-c", (
        "import signal, time; signal.signal(signal.SIGINT, signal.SIG_IGN);"
        " print('bereit', flush=True); time.sleep(60)")], "bereit")
    with pytest.raises(AssertionError, match="getötet"):
        _stop(process, signal.SIGINT)
    assert process.returncode is not None
