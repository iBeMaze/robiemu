"""Echter Browsertest der View (M9): Chromium headless gegen einen echten uvicorn-Server.

Geprüft wird die tatsächlich gerenderte Seite, nicht nur HTTP 200:
SVG-Elemente, Werte aus dem Snapshot in Weltkoordinaten, nicht gespiegelte
Beschriftungen, Reaktion auf Aktionen, Konsole ohne Fehler und Layout in
mehreren Fenstergrössen. Ohne Chromium wird der Test übersprungen.
Screenshots werden gespeichert, falls ``ROBIEMU_SCREENSHOT_DIR`` gesetzt ist.
"""

from __future__ import annotations

import importlib.util
import json
import math
import os
import sys
import time
from pathlib import Path

import pytest
from websockets.sync.client import connect as ws_connect

from robiemu.app import create_app
from robiemu.config import Settings
from robiemu.model.environment import example_scene
from robiemu.model.simulation import Simulation


def _load_cdp():
    spec = importlib.util.spec_from_file_location("robiemu_test_cdp", Path(__file__).with_name("cdp.py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


cdp = _load_cdp()
BROWSER = cdp.find_browser()
pytestmark = pytest.mark.skipif(BROWSER is None, reason="kein Chromium-Browser installiert")

VIEWPORTS = [(1920, 1080), (1280, 800), (900, 900), (420, 860)]


@pytest.fixture()
def page(web_server):
    simulation = Simulation(example_scene())
    port = web_server(create_app(Settings(), simulation, with_runtime=False))
    browser = cdp.Browser(BROWSER)
    try:
        browser.viewport(1280, 800)
        browser.navigate(f"http://127.0.0.1:{port}/")
        browser.wait_for("document.querySelector('#scene .robot') !== null")
        yield browser, port, simulation
    finally:
        browser.close()


def _count(browser, selector: str) -> int:
    return browser.evaluate(f"document.querySelectorAll({json.dumps(selector)}).length")


def _snapshot(port: int) -> dict:
    with ws_connect(f"ws://127.0.0.1:{port}/ws", max_size=None) as ws:
        ws.recv(timeout=5)
        return json.loads(ws.recv(timeout=5))


def test_view_renders_scene_robot_and_sensors(page) -> None:
    browser, port, _ = page
    assert _count(browser, "#scene .marking") == 4                  # 3 grüne Streifen + schwarzer Fleck
    assert _count(browser, "#scene .obstacle") == 2                 # Zylinder + Mauer (lila)
    assert _count(browser, "#scene .wall") == 4
    assert _count(browser, "#scene .robot .wheel") == 2
    assert _count(browser, "#scene .robot .body") == 1
    assert _count(browser, "#scene .robot .heading") == 1
    assert _count(browser, "#scene .sensor--floor") == 2
    assert _count(browser, "#scene .sensor--distance, #scene .sensor--inside") == 8
    assert _count(browser, "#scene .ray") == 8
    assert browser.evaluate("[...document.querySelectorAll('#scene .sensor-label')].map(t => t.textContent).join()") \
        == "0,1,2,3,4,5,6,7,8,9"
    colors = browser.evaluate("[...document.querySelectorAll('#scene .obstacle')].map(e => e.getAttribute('fill'))")
    assert colors == ["#9b59b6", "#9b59b6"]
    markings = browser.evaluate("[...document.querySelectorAll('#scene .marking')].map(e => e.dataset.id)")
    assert markings == ["streifen-1", "streifen-2", "streifen-3", "fleck"]    # Stapelreihenfolge
    assert browser.evaluate("document.getElementById('ws-state').textContent") == "WebSocket verbunden"
    assert browser.evaluate("document.getElementById('tcp-state').textContent") == "TCP-Server nicht gestartet"
    assert not browser.exceptions
    assert [m for m in browser.console if m["level"] in ("error", "warning")] == []


def test_view_uses_server_world_coordinates_and_unmirrored_text(page) -> None:
    browser, port, _ = page
    snap = _snapshot(port)
    lines = browser.evaluate("""[...document.querySelectorAll('#scene .ray')].map(l =>
        [Number(l.dataset.index), +l.getAttribute('x1'), +l.getAttribute('y1'), +l.getAttribute('x2'), +l.getAttribute('y2')])""")
    sensors = {s["index"]: s for s in snap["robot"]["sensors"]}
    for index, x1, y1, x2, y2 in lines:
        assert [x1, y1] == sensors[index]["origin"] and [x2, y2] == sensors[index]["ray_end"]
    hits = browser.evaluate("""[...document.querySelectorAll('#scene .hit')].map(c =>
        [Number(c.dataset.index), +c.getAttribute('cx'), +c.getAttribute('cy')])""")
    assert hits and all([cx, cy] == sensors[i]["hit"] for i, cx, cy in hits)
    # Geometrie gespiegelt (y nach oben), Text nicht gespiegelt
    assert browser.evaluate("document.querySelector('#scene .world').getCTM().d") < 0
    assert all(d > 0 for d in browser.evaluate(
        "[...document.querySelectorAll('#scene .sensor-label')].map(t => t.getCTM().d)"))
    # Oben im Bild liegt grosses Welt-y: Nord-Wand über der Süd-Wand
    tops = browser.evaluate("[...document.querySelectorAll('#scene .wall')].map(w => w.getBoundingClientRect().top)")
    assert tops[1] < tops[0]


def test_view_follows_actions_and_shows_sensor_inside_obstacle(page) -> None:
    browser, _, simulation = page
    browser.evaluate("window.robiemu.send({type: 'move_object', id: 'robot', x: 0.58, y: 0.3})")
    browser.evaluate("window.robiemu.send({type: 'rotate_object', id: 'robot', angle: 0.5})")
    # Beide Snapshots abwarten: Seit M10 wird pro Frame dargestellt, dazwischen kann ein Frame liegen.
    browser.wait_for("(t => t.startsWith('x 0.580') && t.endsWith('28.6°'))"
                     "(document.getElementById('robot-pose').textContent)")
    assert _count(browser, "#scene .sensor--inside") >= 1           # SEN-11: kein Strahl, Markierung
    assert _count(browser, "#scene .robot--overlap") == 1
    inside = browser.evaluate("[...document.querySelectorAll('#scene .sensor--inside')].map(c => +c.dataset.index)")
    rays = browser.evaluate("[...document.querySelectorAll('#scene .ray')].map(l => +l.dataset.index)")
    assert not set(inside) & set(rays)
    heading = browser.evaluate("document.getElementById('robot-pose').textContent")
    assert heading.endswith(f"{math.degrees(simulation.state.pose.heading):.1f}°")
    browser.evaluate("window.robiemu.send({type: 'command', name: 'drive', args: ['50']})")
    browser.wait_for("document.getElementById('last-error').textContent.includes('muss eine Zahl sein')")
    assert simulation.state.left_command == 0
    browser.evaluate("window.robiemu.send({type: 'reset'})")
    browser.wait_for("document.getElementById('robot-pose').textContent.startsWith('x 0.300')")
    assert not browser.exceptions


@pytest.mark.parametrize(("width", "height"), VIEWPORTS)
def test_view_layout_at_window_sizes(page, width: int, height: int) -> None:
    browser, _, _ = page
    browser.viewport(width, height)
    time.sleep(0.2)
    box = browser.evaluate("(() => { const r = document.getElementById('scene').getBoundingClientRect();"
                           " return [r.left, r.top, r.width, r.height]; })()")
    left, top, svg_width, svg_height = box
    assert svg_width > 0.5 * min(width, 1920 - 18 * 16) and svg_height > 150, box
    assert left >= 0 and left + svg_width <= width + 1
    assert browser.evaluate("document.documentElement.scrollWidth") <= width     # kein horizontales Scrollen
    field = browser.evaluate("(() => { const r = document.querySelector('#scene .floor').getBoundingClientRect();"
                             " return r.width / r.height; })()")
    assert math.isclose(field, 2.0 / 1.5, rel_tol=0.02)                # Seitenverhältnis bleibt erhalten
    if directory := os.environ.get("ROBIEMU_SCREENSHOT_DIR"):
        browser.screenshot(Path(directory) / f"m9_{width}x{height}.png")
    assert not browser.exceptions
