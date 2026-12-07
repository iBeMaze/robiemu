"""Minimaler Chrome-DevTools-Protokoll-Client für echte Browsertests der View (M9).

Startet Chromium headless mit eigenem, temporärem Profil, verbindet sich über
das DevTools-Protokoll und sammelt Konsolenmeldungen und JavaScript-Ausnahmen.
Der Browserprozess wird in jedem Fall beendet (``close``, auch bei Fehlern).

Kein Bestandteil der Anwendung; nur für Tests und die manuelle Prüfung.
"""

from __future__ import annotations

import base64
import itertools
import json
import os
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any

from websockets.sync.client import connect

BROWSER_CANDIDATES = ("chromium-browser", "chromium", "google-chrome", "google-chrome-stable")
STARTUP_TIMEOUT_S = 15.0


def find_browser() -> str | None:
    """Pfad zu einem Chromium-basierten Browser oder ``None``."""
    return next((path for name in BROWSER_CANDIDATES if (path := shutil.which(name))), None)


class Browser:
    """Chromium headless mit einer Seite; Konsole und Ausnahmen werden mitgeschrieben."""

    def __init__(self, executable: str, width: int = 1280, height: int = 800) -> None:
        self.profile = Path(tempfile.mkdtemp(prefix="robiemu-cdp-"))
        scratch = self.profile / "tmp"            # Chromium legt hier sein Singleton-Verzeichnis an,
        scratch.mkdir()                           # das sonst nach SIGTERM in /tmp liegen bliebe
        self.process = subprocess.Popen(
            [executable, "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={self.profile}",
             "--no-first-run", "--no-default-browser-check", "--disable-gpu", "--disable-extensions",
             f"--window-size={width},{height}", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**os.environ, "TMPDIR": str(scratch)},
            start_new_session=True,               # eigene Prozessgruppe: close() beendet auch alle Kindprozesse
        )
        self.console: list[dict[str, Any]] = []
        self.exceptions: list[str] = []
        self._ids = itertools.count(1)
        self._responses: dict[int, dict[str, Any]] = {}
        self._cond = threading.Condition()
        try:
            port = self._debug_port()
            pages = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=5).read())
            page = next(p for p in pages if p["type"] == "page")
            self._connection = connect(page["webSocketDebuggerUrl"], max_size=None)
            self.ws = self._connection.__enter__()
            self._reader = threading.Thread(target=self._read, daemon=True)
            self._reader.start()
            for domain in ("Page", "Runtime", "Log"):
                self.call(f"{domain}.enable")
        except BaseException:
            self.close()
            raise

    def _debug_port(self) -> int:
        """Liest den vom Browser gewählten DevTools-Port (Datei im Profil)."""
        marker = self.profile / "DevToolsActivePort"
        deadline = time.monotonic() + STARTUP_TIMEOUT_S
        while time.monotonic() < deadline:
            if marker.exists() and (text := marker.read_text().split()):
                return int(text[0])
            if self.process.poll() is not None:
                raise RuntimeError("Browser vorzeitig beendet")
            time.sleep(0.05)
        raise RuntimeError("Browser nicht rechtzeitig gestartet")

    def _read(self) -> None:
        """Empfängt Antworten und Ereignisse (eigener Thread)."""
        try:
            for raw in self.ws:
                message = json.loads(raw)
                method = message.get("method")
                if method == "Runtime.consoleAPICalled":
                    params = message["params"]
                    text = " ".join(str(a.get("value", a.get("description", ""))) for a in params["args"])
                    self.console.append({"level": params["type"], "text": text})
                elif method == "Log.entryAdded":
                    entry = message["params"]["entry"]
                    self.console.append({"level": entry["level"], "text": entry.get("text", "")})
                elif method == "Runtime.exceptionThrown":
                    details = message["params"]["exceptionDetails"]
                    self.exceptions.append(details.get("exception", {}).get("description") or details.get("text", ""))
                elif "id" in message:
                    with self._cond:
                        self._responses[message["id"]] = message
                        self._cond.notify_all()
        except Exception:                               # Verbindung beim Schliessen beendet
            return

    def call(self, method: str, params: dict[str, Any] | None = None, timeout: float = 10.0) -> dict[str, Any]:
        """Sendet einen DevTools-Befehl und wartet auf die Antwort."""
        request_id = next(self._ids)
        self.ws.send(json.dumps({"id": request_id, "method": method, "params": params or {}}))
        with self._cond:
            if not self._cond.wait_for(lambda: request_id in self._responses, timeout):
                raise TimeoutError(f"keine Antwort auf {method}")
            response = self._responses.pop(request_id)
        if "error" in response:
            raise RuntimeError(f"{method}: {response['error']}")
        return response.get("result", {})

    def evaluate(self, expression: str) -> Any:
        """Wertet JavaScript in der Seite aus und liefert das Ergebnis als JSON-Wert."""
        result = self.call("Runtime.evaluate", {"expression": expression, "returnByValue": True, "awaitPromise": True})
        if "exceptionDetails" in result:
            raise RuntimeError(f"JavaScript-Fehler: {result['exceptionDetails']}")
        return result["result"].get("value")

    def wait_for(self, expression: str, timeout: float = 10.0) -> Any:
        """Wartet, bis ``expression`` einen wahren Wert liefert."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if value := self.evaluate(expression):
                return value
            time.sleep(0.05)
        raise TimeoutError(f"Bedingung nicht erfüllt: {expression}")

    def navigate(self, url: str) -> None:
        """Lädt eine Seite neu, ohne Cache (aktueller Stand der statischen Dateien)."""
        self.call("Network.enable")
        self.call("Network.setCacheDisabled", {"cacheDisabled": True})
        self.call("Page.navigate", {"url": url})
        self.wait_for("document.readyState === 'complete'")

    def viewport(self, width: int, height: int) -> None:
        """Setzt die Fenstergrösse (CSS-Pixel)."""
        self.call("Emulation.setDeviceMetricsOverride",
                  {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})

    def screenshot(self, path: Path) -> None:
        """Speichert einen PNG-Screenshot der sichtbaren Seite."""
        data = self.call("Page.captureScreenshot", {"format": "png"})["data"]
        path.write_bytes(base64.b64decode(data))

    def close(self) -> None:
        """Beendet Verbindung und Browser und löscht das temporäre Profil."""
        connection = getattr(self, "_connection", None)
        if connection is not None:
            connection.__exit__(None, None, None)
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self._kill_group()
        # Erst löschen, wenn kein Kindprozess mehr ins Profil schreiben kann; kurz wiederholen,
        # falls ein Kindprozess gerade noch eine Datei angelegt hat (sonst bleibt ein Rest in /tmp).
        for _ in range(20):
            shutil.rmtree(self.profile, ignore_errors=True)
            if not self.profile.exists():
                break
            time.sleep(0.05)

    def _kill_group(self) -> None:
        """Beendet verbliebene Kindprozesse (Renderer, Zygote, …) der Chromium-Prozessgruppe."""
        try:
            os.killpg(self.process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            return
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            try:
                os.killpg(self.process.pid, 0)
            except (ProcessLookupError, PermissionError):
                return
            time.sleep(0.02)
