// Unit-Tests der reinen Darstellungsfunktionen (node --test, ohne npm/Build).
import assert from "node:assert/strict";
import { test } from "node:test";

import {
  fixed, headingTriangle, labelPoint, pointsAttr, sensorState, tcpStatus, toSvg, viewBox,
} from "../../src/robiemu/view/static/js/geometry.js";

const close = (actual, expected, eps = 1e-12) =>
  assert.ok(Math.abs(actual - expected) <= eps, `${actual} != ${expected}`);

test("toSvg spiegelt nur y (Welt y oben → SVG y unten)", () => {
  assert.deepEqual(toSvg([0.5, 1.25]), [0.5, -1.25]);
});

test("pointsAttr übernimmt Weltkoordinaten unverändert", () => {
  assert.equal(pointsAttr([[0, 0], [1.5, 0.25]]), "0,0 1.5,0.25");
});

test("viewBox umfasst Feld, Wände und Rand im gespiegelten System", () => {
  const walls = [[[-0.05, -0.05], [2.05, -0.05], [2.05, 0], [-0.05, 0]],
                 [[-0.05, 1.5], [2.05, 1.5], [2.05, 1.55], [-0.05, 1.55]]];
  const box = viewBox({ width: 2, height: 1.5 }, walls, 0.04);
  close(box.x, -0.09); close(box.y, -1.59); close(box.width, 2.18); close(box.height, 1.68);
  const noWalls = viewBox({ width: 2, height: 1.5 }, [], 0);
  assert.deepEqual(noWalls, { x: 0, y: -1.5, width: 2, height: 1.5 });
});

test("headingTriangle zeigt in Fahrtrichtung (Spitze vorne, mathematischer Drehsinn)", () => {
  const [tip, a, b] = headingTriangle({ x: 1, y: 1, heading: Math.PI / 2 }, 0.1, 0.02);
  close(tip[0], 1); close(tip[1], 1.1);
  close((a[1] + b[1]) / 2, 1.03);              // Basis hinter der Spitze
  assert.ok(Math.abs(a[0] - b[0]) > 0.039);    // Basis quer zur Fahrtrichtung
});

test("labelPoint versetzt radial nach aussen", () => {
  const [x, y] = labelPoint([1.1, 1.0], { x: 1.0, y: 1.0 }, 0.02);
  close(x, 1.12); close(y, 1.0);
  assert.deepEqual(labelPoint([1, 1], { x: 1, y: 1 }, 0.02), [1, 1.02]);
});

test("sensorState: Boden, Treffer, frei und im Hindernis (SEN-11)", () => {
  assert.equal(sensorState({ kind: "floor", distance: null, hit: null }), "floor");
  assert.equal(sensorState({ kind: "distance", distance: 0.3, hit: [1, 1] }), "hit");
  assert.equal(sensorState({ kind: "distance", distance: null, hit: null }), "free");
  assert.equal(sensorState({ kind: "distance", distance: 0, hit: [1, 1] }), "inside");
});

test("tcpStatus: nicht gestartet (M9), idle und in use", () => {
  assert.deepEqual(tcpStatus({ client_connected: false, tcp: null }),
                   { text: "TCP-Server nicht gestartet", state: "off" });
  const tcp = { host: "127.0.0.1", port: 3000, peer: null };
  assert.equal(tcpStatus({ client_connected: false, tcp }).state, "idle");
  const busy = tcpStatus({ client_connected: true, tcp: { ...tcp, peer: "127.0.0.1:5555" } });
  assert.equal(busy.state, "busy");
  assert.match(busy.text, /in use \(127\.0\.0\.1:5555\)/);
});

test("fixed formatiert mit fester Stellenzahl", () => {
  assert.equal(fixed(0.5, 3), "0.500");
});
