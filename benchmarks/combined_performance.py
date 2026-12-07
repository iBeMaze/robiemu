"""Kombinierte Performance-Abnahme M10: NFR-02, NFR-03, NFR-10 und NFR-11 gleichzeitig bei laufender Webapp.

Aufruf (aus dem Projektverzeichnis, venv aktiv)::

    python benchmarks/combined_performance.py --out benchmarks/results/m10_run1.json [--duration 20]

Je Szenario läuft ein eigener Server-Prozess (``benchmarks/web_server.py`` =
``python -m robiemu`` plus Messpunkt ``/bench/stats``) mit Physik 100 Hz und
Broadcast 30 Hz. Gleichzeitig aktiv sind:

* mindestens ein **echter Chromium** (headless, DevTools-Protokoll), der die
  Seite darstellt; gezählt werden empfangene und tatsächlich dargestellte
  Snapshots (``window.robiemu.stats``, Darstellung pro ``requestAnimationFrame``),
* ein **TCP-Client** mit laufenden Requests in einem **eigenen Prozess**
  (Raw-Socket mit ``TCP_NODELAY``, Antwortzeit aus Client-Sicht),
* je nach Szenario ein zweiter Browser, ein nicht lesender („blockierter“)
  Browser oder Browser, die laufend verbinden und trennen.

Der Robi bewegt sich (Kreisfahrt bzw. Fahrt gegen eine Wand), die Simulation
ist nicht pausiert. Das Messfenster wird durch zwei Abfragen von
``/bench/stats`` und ``window.robiemu.stats`` begrenzt. Unterschieden werden
**erzeugte** (Broadcast), **gesendete** (Hub), **empfangene** und
**dargestellte** Snapshots (Browser).
"""

from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import os
import platform
import re
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tests" / "integration"))

import cdp  # noqa: E402
from tcp_performance import _cpu_model, latency_stats, process_cpu_s  # noqa: E402

SERVER = HERE / "web_server.py"
EXAMPLE = ROOT / "tests" / "fixtures" / "scenes" / "example.json"
WALL = HERE / "scenes" / "wall_contact.json"
STARTUP_TIMEOUT_S = 20.0
CIRCLE = (b"setLeftDriveSpeed 60\r\n", b"setRightDriveSpeed 20\r\n")       # Kreis r ≈ 0,14 m, frei
CRITERIA = {"tcp_median_ms": 1.0, "tcp_p99_ms": 5.0, "realtime_deviation_percent": 1.0, "browser_rendered_per_s": 25.0}


# --------------------------------------------------------------------------- Server


class Server:
    """Messserver als eigener Prozess."""

    def __init__(self, scene: Path) -> None:
        self.process = subprocess.Popen(
            [sys.executable, str(SERVER), "--http-port", "0", "--tcp-port", "0", "--scene", str(scene)],
            cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
        )
        watchdog = threading.Timer(STARTUP_TIMEOUT_S, self.process.kill)
        watchdog.start()
        try:
            for line in self.process.stdout:
                match = re.search(r"läuft auf http://127\.0\.0\.1:(\d+)/ – TCP-Server 127\.0\.0\.1:(\d+)", line)
                if match:
                    self.http_port, self.tcp_port = int(match[1]), int(match[2])
                    break
            else:
                raise RuntimeError("Server nicht gestartet")
        except BaseException:
            self.kill()
            raise
        finally:
            watchdog.cancel()

    def stats(self, reset: bool = False) -> dict[str, Any]:
        url = f"http://127.0.0.1:{self.http_port}/bench/stats" + ("?reset=1" if reset else "")
        with urllib.request.urlopen(url, timeout=5) as response:
            return json.loads(response.read())

    def kill(self) -> None:
        if self.process.poll() is None:
            self.process.kill()
        self.process.communicate()

    def stop(self) -> str:
        """SIGINT; liefert die Abschlusszeilen (Zeit- und Broadcast-Statistik)."""
        self.process.send_signal(signal.SIGINT)
        try:
            output, _ = self.process.communicate(timeout=20)
        except subprocess.TimeoutExpired:
            self.kill()
            raise RuntimeError("Server reagiert nicht auf SIGINT und wurde getötet") from None
        if self.process.returncode != 0:
            raise RuntimeError(f"Server-Exit-Code {self.process.returncode}: {output[-500:]}")
        return "".join(line for line in output.splitlines(True) if line.startswith(("RobiEmu beendet", "Broadcast:")))


# --------------------------------------------------------------------------- TCP-Last (eigener Prozess)


def tcp_load(port: int, kind: str, setup: list[bytes], duration: float, ready: Any, go: Any, out: Any) -> None:
    """Läuft im Kindprozess: verbinden, Setup, auf Start warten, ``duration`` s Last, Latenzen zurück."""
    sock = socket.create_connection(("127.0.0.1", port), timeout=10)
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    rfile = sock.makefile("rb")
    for line in setup:
        sock.sendall(line)
        rfile.readline()
    if kind == "blocked":
        time.sleep(3.0)                                         # Robi fährt an die Wand
    ready.set()
    go.wait()
    latencies: list[int] = []
    cpu0, start = time.process_time(), time.perf_counter()
    if kind.startswith("pipelined"):
        size = int(kind.split("_")[1])
        block = b"".join([CIRCLE[0], b"getDistSensorValues\r\n"] * (size // 2))
        while time.perf_counter() - start < duration:
            sent = time.perf_counter_ns()
            sock.sendall(block)
            for _ in range(size):
                rfile.readline()
                latencies.append(time.perf_counter_ns() - sent)
    else:
        cycle = {
            "free": [b"getDistSensorValues\r\n", CIRCLE[0]],
            "blocked": [b"drive 100\r\n", b"getDistSensorValues\r\n"],
            "sensor": [b"getDistSensorValues\r\n"],
            "sensor_paced_10ms": [b"getDistSensorValues\r\n"],
        }[kind]
        pause = 0.010 if kind == "sensor_paced_10ms" else 0.0
        i = 0
        while time.perf_counter() - start < duration:
            line = cycle[i % len(cycle)]
            i += 1
            sent = time.perf_counter_ns()
            sock.sendall(line)
            response = rfile.readline()
            latencies.append(time.perf_counter_ns() - sent)
            if line.startswith(b"getDist") and len(response.split()) != 10:
                raise RuntimeError(f"ungültige Antwort: {response!r}")
            if pause:
                time.sleep(pause)
    elapsed = time.perf_counter() - start
    out.put({"latencies": latencies, "elapsed": elapsed, "cpu_s": time.process_time() - cpu0})
    rfile.close()
    sock.close()


# --------------------------------------------------------------------------- Zusätzliche Browser


def raw_blocked_browser(port: int) -> socket.socket:
    """WebSocket-Handshake über einen Socket, der danach nie liest (blockierter Browser)."""
    raw = socket.socket()
    raw.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
    raw.settimeout(5)
    raw.connect(("127.0.0.1", port))
    raw.sendall(b"GET /ws HTTP/1.1\r\nHost: 127.0.0.1\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                b"Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n\r\n")
    if not raw.recv(64).startswith(b"HTTP/1.1 101"):
        raise RuntimeError("Handshake fehlgeschlagen")
    return raw


class Churn(threading.Thread):
    """Browser, die laufend verbinden (hello + 1 Snapshot lesen) und wieder trennen."""

    def __init__(self, port: int, per_second: float) -> None:
        super().__init__(daemon=True)
        self.port, self.period = port, 1.0 / per_second
        self.stop_event = threading.Event()
        self.cycles = 0
        self.errors: list[str] = []

    def run(self) -> None:
        from websockets.sync.client import connect
        while not self.stop_event.is_set():
            started = time.monotonic()
            try:
                with connect(f"ws://127.0.0.1:{self.port}/ws", open_timeout=5, max_size=None) as ws:
                    ws.recv(timeout=5)
                    ws.recv(timeout=5)
                self.cycles += 1
            except Exception as exc:                            # wird im Ergebnis ausgewiesen
                self.errors.append(repr(exc))
            self.stop_event.wait(max(0.0, self.period - (time.monotonic() - started)))


# --------------------------------------------------------------------------- Szenario


def run_scenario(name: str, description: str, scene: Path, kind: str, setup: list[bytes], duration: float,
                 browsers: int = 1, blocked_browser: bool = False, churn_per_s: float = 0.0) -> dict[str, Any]:
    executable = cdp.find_browser()
    if executable is None:
        raise SystemExit("Kein Chromium gefunden – die Abnahme braucht einen echten Browser.")
    server = Server(scene)
    opened: list[cdp.Browser] = []
    extra: dict[str, Any] = {}
    ctx = mp.get_context("spawn")
    ready, go, out = ctx.Event(), ctx.Event(), ctx.Queue()
    load = ctx.Process(target=tcp_load, args=(server.tcp_port, kind, setup, duration, ready, go, out), daemon=True)
    raw = churn = None
    try:
        for _ in range(browsers):
            browser = cdp.Browser(executable)
            opened.append(browser)
            browser.navigate(f"http://127.0.0.1:{server.http_port}/")
            browser.wait_for("window.robiemu && window.robiemu.stats.rendered > 0")
        if blocked_browser:
            raw = raw_blocked_browser(server.http_port)
        if churn_per_s:
            churn = Churn(server.http_port, churn_per_s)
            churn.start()
        load.start()
        if not ready.wait(15):
            raise RuntimeError("TCP-Last nicht bereit")
        time.sleep(1.0)                                         # Einschwingen (Browser, Bewegung)
        s0 = server.stats(reset=True)
        b0 = [b.evaluate("JSON.stringify(window.robiemu.stats)") for b in opened]
        load_avg0 = os.getloadavg()
        go.set()
        result = out.get(timeout=duration + 30)
        s1 = server.stats()
        b1 = [b.evaluate("JSON.stringify(window.robiemu.stats)") for b in opened]
        load_avg1 = os.getloadavg()
        load.join(10)
        if churn is not None:
            churn.stop_event.set()
            churn.join(10)
            extra["churn"] = {"cycles": churn.cycles, "errors": churn.errors[:5], "per_s": churn_per_s}
        extra["console_problems"] = [m for b in opened for m in b.console if m["level"] in ("error", "warning")]
        extra["page_exceptions"] = [e for b in opened for e in b.exceptions]
    except BaseException:
        if load.is_alive():
            load.kill()
        for browser in opened:
            browser.close()
        if raw is not None:
            raw.close()
        server.kill()
        raise
    for browser in opened:
        browser.close()
    if raw is not None:
        raw.close()
    summary = server.stop()

    wall = s1["monotonic"] - s0["monotonic"]
    steps = s1["steps"] - s0["steps"]
    hits, misses = s1["cache_hits"] - s0["cache_hits"], s1["cache_misses"] - s0["cache_misses"]
    browser_rates = []
    for before, after in zip(b0, b1):
        before, after = json.loads(before), json.loads(after)
        browser_rates.append({
            "received_per_s": round((after["received"] - before["received"]) / wall, 2),
            "rendered_per_s": round((after["rendered"] - before["rendered"]) / wall, 2),
            "replaced_before_render": after["replaced"] - before["replaced"],
        })
    tcp = latency_stats(result["latencies"], result["elapsed"])
    report = {
        "name": name, "description": description, "scene": scene.stem, "tcp_kind": kind,
        "window_s": round(wall, 3),
        "tcp": {k: (round(v, 4) if isinstance(v, float) else v) for k, v in tcp.items()},
        "tcp_client_cpu_percent": round(result["cpu_s"] / result["elapsed"] * 100, 1),
        "realtime": {
            "steps": steps,
            "step_time_s": round(steps * 0.01, 3),
            "sim_time_delta_s": round(s1["sim_time"] - s0["sim_time"], 3),
            "deviation_percent": round((steps * 0.01 - wall) / wall * 100, 3),
            "dropped_s": round(s1["dropped_s"] - s0["dropped_s"], 4),
            "loop_max_gap_ms": round(s1["loop_max_gap_ms"], 2),
            "loop_long_gaps": s1["loop_long_gaps"],
            "paused": s1["paused"],
        },
        "snapshots": {
            "broadcast_ticks_per_s": round((s1["broadcast_ticks"] - s0["broadcast_ticks"]) / wall, 2),
            "generated_per_s": round((s1["broadcast_generated"] - s0["broadcast_generated"]) / wall, 2),
            "sent_per_s_all_browsers": round((s1["hub_snapshots_sent"] - s0["hub_snapshots_sent"]) / wall, 2),
            "replaced_on_server": s1["hub_snapshots_replaced"] - s0["hub_snapshots_replaced"],
            "skipped_ticks": s1["broadcast_skipped"] - s0["broadcast_skipped"],
            "broadcast_max_gap_ms": round(s1["broadcast_max_gap_ms"], 2),
            "browsers_dropped": s1["hub_dropped"] - s0["hub_dropped"],
            "clients_at_end": s1["hub_clients"],
            "browsers": browser_rates,
        },
        "cache_hit_rate_percent": round(hits / (hits + misses) * 100, 1) if hits + misses else None,
        "cache_hits": hits, "cache_misses": misses,
        "server_cpu_percent": round((s1["cpu_s"] - s0["cpu_s"]) / wall * 100, 1),
        "load_average": [round(x, 2) for x in (*load_avg0, *load_avg1)],
        "server_summary": summary.strip(),
        **extra,
    }
    report["acceptance"] = {
        "tcp_median_ok": tcp["median_ms"] < CRITERIA["tcp_median_ms"],
        "tcp_p99_ok": tcp["p99_ms"] < CRITERIA["tcp_p99_ms"],
        "realtime_ok": abs(report["realtime"]["deviation_percent"]) < CRITERIA["realtime_deviation_percent"],
        "browser_rate_ok": all(b["rendered_per_s"] >= CRITERIA["browser_rendered_per_s"] for b in browser_rates),
    }
    print(f"{name}: TCP median {tcp['median_ms']:.3f} ms, p99 {tcp['p99_ms']:.3f} ms, {tcp['requests_per_s']:.0f} req/s; "
          f"Abweichung {report['realtime']['deviation_percent']:+.3f} %, max Loop {report['realtime']['loop_max_gap_ms']} ms; "
          f"Browser {[b['rendered_per_s'] for b in browser_rates]}/s dargestellt; "
          f"Cache {report['cache_hit_rate_percent']} %; CPU {report['server_cpu_percent']} %; "
          f"{report['acceptance']}", flush=True)
    return report


def system_busy_percent(interval: float = 1.0) -> float | None:
    """Ausgelastete CPU-Zeit aller Kerne in % (100 % = alle Kerne voll) über ``interval`` (Linux)."""
    def sample() -> tuple[int, int]:
        values = [int(v) for v in Path("/proc/stat").read_text().splitlines()[0].split()[1:]]
        idle = values[3] + values[4]
        return sum(values) - idle, sum(values)
    try:
        busy0, total0 = sample()
        time.sleep(interval)
        busy1, total1 = sample()
    except OSError:
        return None
    return round((busy1 - busy0) / (total1 - total0) * 100, 1)


def current_top_processes() -> list[str]:
    """Prozesse mit der höchsten **aktuellen** CPU-Last (zweite ``top``-Messung, 1 s)."""
    output = subprocess.run(["top", "-b", "-n", "2", "-d", "1", "-o", "%CPU", "-w", "200"],
                            capture_output=True, text=True).stdout
    second = output.split("\ntop - ")[-1].splitlines()
    header = next(i for i, line in enumerate(second) if line.lstrip().startswith("PID"))
    return [" ".join(line.split()[8:9] + line.split()[11:12]) for line in second[header + 1: header + 6]]


def environment() -> dict[str, Any]:
    browser = cdp.find_browser()
    version = subprocess.run([browser, "--version"], capture_output=True, text=True).stdout.strip() if browser else None
    return {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "processor": _cpu_model(),
        "cpus": os.cpu_count(),
        "browser": version,
        "date": time.strftime("%Y-%m-%d %H:%M:%S %z"),
        "load_average_before": [round(x, 2) for x in os.getloadavg()],
        "system_cpu_busy_percent_before": system_busy_percent(),
        "top_processes_before_cpu_percent_command": current_top_processes(),
        "robiemu_processes_before": subprocess.run(["pgrep", "-af", "robiemu"], capture_output=True,
                                                   text=True).stdout.splitlines(),
        "physics_hz": 100, "broadcast_hz": 30,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--duration", type=float, default=20.0, help="Messfenster je Szenario in s")
    parser.add_argument("--only", default=None, help="nur dieses Szenario (Name)")
    args = parser.parse_args()
    d = args.duration
    circle = list(CIRCLE)
    scenarios: list[tuple[str, str, Callable[[], dict]]] = [
        ("free_drive", "Freie Kreisfahrt, Sensorabfrage und Motorbefehl abwechselnd ohne Pause, 1 Browser",
         lambda: run_scenario("free_drive", "", EXAMPLE, "free", circle, d)),
        ("blocked", "Robi fährt gegen eine Wand (blockiert), drive/getDistSensorValues ohne Pause, 1 Browser",
         lambda: run_scenario("blocked", "", WALL, "blocked", [b"drive 100\r\n"], d)),
        ("sensor_continuous", "Kreisfahrt, getDistSensorValues ohne Pause, 1 Browser",
         lambda: run_scenario("sensor_continuous", "", EXAMPLE, "sensor", circle, d)),
        ("sensor_low_hit", "Kreisfahrt, getDistSensorValues alle 10 ms (Cache-Treffer selten), 1 Browser",
         lambda: run_scenario("sensor_low_hit", "", EXAMPLE, "sensor_paced_10ms", circle, d)),
        ("pipelined_16", "Kreisfahrt, Blöcke à 16 Requests gepipelint, 1 Browser",
         lambda: run_scenario("pipelined_16", "", EXAMPLE, "pipelined_16", circle, d)),
        ("pipelined_100", "Kreisfahrt, Blöcke à 100 Requests gepipelint, 1 Browser",
         lambda: run_scenario("pipelined_100", "", EXAMPLE, "pipelined_100", circle, d)),
        ("two_browsers", "Kreisfahrt, Sensorabfragen ohne Pause, 2 Browser",
         lambda: run_scenario("two_browsers", "", EXAMPLE, "sensor", circle, d, browsers=2)),
        ("fast_and_blocked", "Kreisfahrt, Sensorabfragen ohne Pause, 1 Browser + 1 nicht lesender Browser",
         lambda: run_scenario("fast_and_blocked", "", EXAMPLE, "sensor", circle, d, blocked_browser=True)),
        ("browser_churn", "Kreisfahrt, Sensorabfragen ohne Pause, 1 Browser + 5 Browser-Verbindungen/s auf- und abgebaut",
         lambda: run_scenario("browser_churn", "", EXAMPLE, "sensor", circle, d, churn_per_s=5.0)),
    ]
    env = environment()
    print(json.dumps(env, ensure_ascii=False), flush=True)
    results = []
    for name, description, body in scenarios:
        if args.only and name != args.only:
            continue
        result = body()
        result["description"] = description
        results.append(result)
    report = {"environment": env, "duration_s": d, "criteria": CRITERIA, "results": results,
              "all_ok": all(all(r["acceptance"].values()) for r in results)}
    if args.out:
        args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Alle Kriterien erfüllt: {report['all_ok']}", flush=True)


if __name__ == "__main__":
    main()
