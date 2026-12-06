"""TCP-Performance-Messung für M8 (NFR-02, NFR-11), ohne Weboberfläche.

Aufruf (aus dem Projektverzeichnis, venv aktiv)::

    python benchmarks/tcp_performance.py [--out ergebnisse.json] [--requests 5000]

Je Szenario startet das Skript einen eigenen Server-Prozess
(``python -m robiemu --headless --tcp-port 0``) mit laufender Simulation
(100 Hz). Der Client ist dieser Prozess: ein Raw-Socket mit ``TCP_NODELAY``.
Gemessen wird die Antwortzeit aus Client-Sicht (``perf_counter_ns`` vom Senden
bis zum vollständigen Empfang der Antwortzeile). Am Ende meldet der Server
Laufzeit, Physikschritte, den grössten Loop-Abstand (NFR-03-Indikator) und
die Trefferquote des Sensor-Caches. CPU-Auslastung im Messfenster: Server über
``/proc/<pid>/stat`` (nur Linux, sonst ``None``), Client über ``process_time``;
100 % = ein voll ausgelasteter Kern. Szenarien mit
Szenenänderungen oder anderem R4-Wert verwenden ``benchmarks/headless_server.py``.
Die kombinierte Abnahme mit WebSocket-Broadcast folgt in M10.
"""

from __future__ import annotations

import argparse
import json
import math
import platform
import os
import re
import signal
import socket
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WALL_SCENE = Path(__file__).with_name("scenes") / "wall_contact.json"
MEASURE_SERVER = Path(__file__).with_name("headless_server.py")
STARTUP_TIMEOUT_S = 15.0
SUMMARY = re.compile(
    r"Laufzeit (?P<wall>[\d.]+) s, Physikschritte (?P<steps>\d+), Schrittzeit (?P<sim>[\d.]+) s "
    r"\(Abweichung (?P<dev>[+-][\d.]+) %\).*verworfen (?P<dropped>[\d.]+) s, "
    r"max\. Loop-Abstand (?P<gap>[\d.]+) ms"
    r"(?:, Sensor-Cache (?P<hits>\d+) Treffer / (?P<misses>\d+) Berechnungen)?"
)


def process_cpu_s(pid: int) -> float | None:
    """CPU-Zeit (user + system) eines laufenden Prozesses in s (Linux ``/proc``), sonst ``None``.

    >>> value = process_cpu_s(os.getpid())
    >>> value is None or value >= 0.0
    True
    """
    try:
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    except OSError:
        return None
    return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")


def percentile(sorted_values: list[float], q: float) -> float:
    """Perzentil nach Nearest-Rank (``q`` in 0..1) einer sortierten Liste.

    >>> percentile([1.0, 2.0, 3.0, 4.0], 0.5), percentile([1.0, 2.0, 3.0, 4.0], 0.99)
    (2.0, 4.0)
    """
    return sorted_values[max(0, math.ceil(q * len(sorted_values)) - 1)]


def latency_stats(latencies_ns: list[int], duration_s: float) -> dict[str, float]:
    """Kennzahlen in ms sowie Requests/s.

    >>> latency_stats([1_000_000, 2_000_000], 1.0)["median_ms"]
    1.0
    """
    values = sorted(v / 1e6 for v in latencies_ns)
    return {
        "count": len(values),
        "median_ms": percentile(values, 0.5),
        "p95_ms": percentile(values, 0.95),
        "p99_ms": percentile(values, 0.99),
        "max_ms": values[-1],
        "requests_per_s": len(values) / duration_s,
        "duration_s": duration_s,
    }


class Server:
    """Headless-Server als eigener Prozess."""

    def __init__(self, scene: Path | None = None, extra: list[str] | None = None) -> None:
        if extra:
            args = [sys.executable, str(MEASURE_SERVER), "--headless", "--tcp-port", "0", *extra]
        else:
            args = [sys.executable, "-m", "robiemu", "--headless", "--tcp-port", "0"]
        if scene is not None:
            args += ["--scene", str(scene)]
        self.process = subprocess.Popen(args, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        watchdog = threading.Timer(STARTUP_TIMEOUT_S, self.process.kill)   # readline blockiert sonst ewig
        watchdog.start()
        try:
            line = self.process.stdout.readline()
            match = re.search(r"läuft auf 127\.0\.0\.1:(\d+)", line)
            if not match:
                raise RuntimeError(f"Server nicht gestartet: {line!r}")
        except BaseException:
            self.kill()
            raise
        finally:
            watchdog.cancel()
        self.port = int(match.group(1))

    def kill(self) -> None:
        """Beendet den Server sofort (Fehlerpfad, kein verwaister Prozess)."""
        if self.process.poll() is None:
            self.process.kill()
        self.process.communicate()

    def stop(self) -> dict[str, float]:
        """Beendet den Server (SIGINT) und liefert dessen Zeitstatistik; hängt er, wird er getötet."""
        self.process.send_signal(signal.SIGINT)
        try:
            output, _ = self.process.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            self.kill()
            raise RuntimeError("Server reagiert nicht auf SIGINT und wurde getötet") from None
        match = SUMMARY.search(output)
        if not match:
            raise RuntimeError(f"keine Zusammenfassung: {output!r}")
        hits, misses = int(match["hits"] or 0), int(match["misses"] or 0)
        return {
            "cache_hits": hits,
            "cache_misses": misses,
            "cache_hit_rate_percent": round(hits / (hits + misses) * 100, 1) if hits + misses else None,
            "wall_s": float(match["wall"]),
            "physics_steps": int(match["steps"]),
            "step_time_s": float(match["sim"]),
            "deviation_percent": float(match["dev"]),
            "dropped_s": float(match["dropped"]),
            "max_loop_gap_ms": float(match["gap"]),
        }


class Client:
    """Raw-Socket-Client mit ``TCP_NODELAY``."""

    def __init__(self, port: int) -> None:
        self.sock = socket.create_connection(("127.0.0.1", port))
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.rfile = self.sock.makefile("rb")

    def request(self, line: bytes) -> tuple[bytes, int]:
        """Sendet einen Request und liefert (Antwort, Dauer in ns)."""
        start = time.perf_counter_ns()
        self.sock.sendall(line)
        response = self.rfile.readline()
        return response, time.perf_counter_ns() - start

    def batch(self, lines: list[bytes]) -> list[int]:
        """Sendet alle Requests in einem Block; Dauer je Antwort ab dem Senden des Blocks."""
        start = time.perf_counter_ns()
        self.sock.sendall(b"".join(lines))
        latencies = []
        for _ in lines:
            self.rfile.readline()
            latencies.append(time.perf_counter_ns() - start)
        return latencies

    def close(self) -> None:
        self.rfile.close()
        self.sock.close()


def sequential(client: Client, requests: list[bytes]) -> tuple[list[int], float, list[bytes]]:
    """Requests nacheinander (wie die RobiAPI): Latenzen, Dauer, Antworten."""
    latencies, responses = [], []
    start = time.perf_counter()
    for line in requests:
        response, ns = client.request(line)
        latencies.append(ns)
        responses.append(response)
    return latencies, time.perf_counter() - start, responses


def run_scenario(
    name: str, description: str, body: Callable[[Client], dict], scene: Path | None = None,
    extra: list[str] | None = None,
) -> dict:
    """Startet Server, verbindet, misst, beendet; Ergebnis inkl. Server-Zeit-, CPU- und Cache-Statistik."""
    server = Server(scene, extra)
    try:
        client = Client(server.port)
        server_cpu_start = process_cpu_s(server.process.pid)
        cpu_start, wall_start = time.process_time(), time.perf_counter()
        try:
            result = body(client)
        finally:
            client_cpu = time.process_time() - cpu_start
            window = time.perf_counter() - wall_start
            server_cpu_end = process_cpu_s(server.process.pid)
            client.close()
            time.sleep(0.2)
    except BaseException:
        server.kill()                                   # Fehler im Szenario: Server nicht verwaisen lassen
        raise
    server_cpu = None if server_cpu_start is None or server_cpu_end is None else server_cpu_end - server_cpu_start
    result.update(name=name, description=description, scene="wall_contact" if scene else "example",
                  server_options=extra or [],
                  measurement_window_s=round(window, 3),
                  server_cpu_percent=None if server_cpu is None else round(server_cpu / window * 100, 1),
                  client_cpu_percent=round(client_cpu / window * 100, 1),
                  server=server.stop())
    print(f"{name}: {json.dumps({k: v for k, v in result.items() if k != 'description'}, default=str)}",
          flush=True)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--requests", type=int, default=5000)
    parser.add_argument("--sustained", type=float, default=15.0, help="Dauer der Dauerlast in s")
    parser.add_argument("--idle", type=float, default=10.0, help="Dauer der Leerlaufmessung in s")
    parser.add_argument("--scenarios", choices=("all", "m8", "paced"), default="all",
                        help="m8 = nur die 8 Szenarien aus Prompt 028; paced = nur die getakteten Szenarien")
    args = parser.parse_args()
    n = args.requests
    results = []

    def idle(_: Client) -> dict:
        time.sleep(args.idle)
        return {"requests": 0}

    def motor_free(client: Client) -> dict:
        lat, dur, _ = sequential(client, [b"turn 40\r\n", b"turn -40\r\n"] * (n // 2))
        return {"requests": n, "kind": "turn ±40 (frei)", **latency_stats(lat, dur)}

    def sensor_free(client: Client) -> dict:
        client.request(b"turn 40\r\n")
        lat, dur, responses = sequential(client, [b"getDistSensorValues\r\n"] * n)
        assert all(len(r.split()) == 10 for r in responses)
        return {"requests": n, "kind": "getDistSensorValues, Robi dreht (frei)", **latency_stats(lat, dur)}

    def blocked(kind: bytes, label: str) -> Callable[[Client], dict]:
        def body(client: Client) -> dict:
            client.request(b"drive 100\r\n")
            time.sleep(3.0)                                    # Robi fährt an die Wand
            before = client.request(b"getDistSensorValues\r\n")[0]
            lat, dur, _ = sequential(client, [kind] * n)
            after = client.request(b"getDistSensorValues\r\n")[0]
            return {"requests": n, "kind": label, "blocked_confirmed": before == after,
                    "front_sensor_before_after": [before.split()[2].decode(), after.split()[2].decode()],
                    **latency_stats(lat, dur)}
        return body

    def pipelined(size: int) -> Callable[[Client], dict]:
        def body(client: Client) -> dict:
            block = [b"turn 40\r\n", b"getDistSensorValues\r\n"] * (size // 2)
            latencies: list[int] = []
            start = time.perf_counter()
            for _ in range(n // size):
                latencies += client.batch(block)
            return {"requests": len(latencies), "kind": f"Blöcke à {size} (turn/getDistSensorValues)",
                    **latency_stats(latencies, time.perf_counter() - start)}
        return body

    def paced(pause_s: float, count: int, line: bytes = b"getDistSensorValues\r\n") -> Callable[[Client], dict]:
        def body(client: Client) -> dict:
            client.request(b"turn 40\r\n")                        # Robi bewegt sich dauernd
            latencies = []
            start = time.perf_counter()
            for _ in range(count):
                latencies.append(client.request(line)[1])
                time.sleep(pause_s)
            return {"requests": count, "kind": f"{line.strip().decode()}, Pause {pause_s * 1000:g} ms, Robi dreht",
                    **latency_stats(latencies, time.perf_counter() - start)}
        return body

    def sustained(client: Client) -> dict:
        latencies: list[int] = []
        start = time.perf_counter()
        while time.perf_counter() - start < args.sustained:
            for line in (b"turn 40\r\n", b"getDistSensorValues\r\n") * 50:
                latencies.append(client.request(line)[1])
        return {"requests": len(latencies), "kind": "Dauerlast turn/getDistSensorValues abwechselnd, ohne Pause",
                **latency_stats(latencies, time.perf_counter() - start)}

    if args.scenarios == "paced":
        _paced_scenarios(results, paced, n)
        _finish(args, results)
        return
    results.append(run_scenario("idle", f"Leerlauf {args.idle:g} s, verbunden, keine Requests", idle))
    results.append(run_scenario("motor_free", f"{n} Motorbefehle nacheinander", motor_free))
    results.append(run_scenario("sensor_free", f"{n} Sensorabfragen nacheinander", sensor_free))
    results.append(run_scenario("motor_blocked", f"{n} Motorbefehle, Robi an der Wand",
                                blocked(b"drive 100\r\n", "drive 100 (blockiert)"), WALL_SCENE))
    results.append(run_scenario("sensor_blocked", f"{n} Sensorabfragen, Robi an der Wand",
                                blocked(b"getDistSensorValues\r\n", "getDistSensorValues (blockiert)"), WALL_SCENE))
    results.append(run_scenario("pipelined_16", f"{n} Requests in Blöcken à 16", pipelined(16)))
    results.append(run_scenario("pipelined_100", f"{n} Requests in Blöcken à 100", pipelined(100)))
    results.append(run_scenario("sustained", f"Dauerlast {args.sustained:g} s", sustained))
    # M8.1 (Prompt 029): zusätzliche Szenarien
    if args.scenarios == "m8":
        _finish(args, results)
        return
    _paced_scenarios(results, paced, n)
    results.append(run_scenario("sensor_scene_edits", f"{n} Sensorabfragen, Hindernis 30×/s gedreht",
                                sensor_free, extra=["--edit-hz", "30"]))
    for size in (16, 100):
        results.append(run_scenario(f"pipelined_{size}_N16", f"{n} Requests in Blöcken à {size}, R4 N=16",
                                    pipelined(size), extra=["--yield-every", "16"]))

    _finish(args, results)


def _paced_scenarios(results: list[dict], paced: Callable[..., Callable[[Client], dict]], n: int) -> None:
    """Getaktete Abfragen nach Leerlauf (nur ``python -m robiemu``, auch für den Vorher-Stand)."""
    results.append(run_scenario("sensor_paced_1ms", f"{n} Sensorabfragen mit 1 ms Pause (wie RP)",
                                paced(0.001, n)))
    results.append(run_scenario("sensor_paced_10ms", "1500 Sensorabfragen mit 10 ms Pause (fast nur Cache-Miss)",
                                paced(0.010, 1500)))
    results.append(run_scenario("motor_paced_10ms", "1500 Motorbefehle mit 10 ms Pause (Referenz Aufwachlatenz)",
                                paced(0.010, 1500, b"turn 40\r\n")))


def _finish(args: argparse.Namespace, results: list[dict]) -> None:
    """Schreibt Umgebung und Ergebnisse (JSON)."""
    environment = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "processor": _cpu_model(),
        "cpus": __import__("os").cpu_count(),
        "date": time.strftime("%Y-%m-%d %H:%M:%S %z"),
        "clients": 1,
        "physics_hz": 100,
        "server_src": os.environ.get("PYTHONPATH", "installiertes Paket (src/)"),
    }
    report = {"environment": environment, "results": results}
    if args.out:
        args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(environment, ensure_ascii=False))


def _cpu_model() -> str:
    """CPU-Bezeichnung (Linux: /proc/cpuinfo), sonst ``platform.processor()``."""
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.is_file():
        for line in cpuinfo.read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor()


if __name__ == "__main__":
    main()
