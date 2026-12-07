// SVG-Darstellung von Spielfeld, Wänden, Markierungen, Hindernissen, Robi und Sensoren (M9).
// Zeigt ausschliesslich den letzten Snapshot des Servers (ADR-07): keine Physik,
// keine Sensorberechnung, keine aus gerundeten Werten rekonstruierten Trefferpunkte.
//
// Aufbau: Die Geometrie liegt in einer Gruppe mit `scale(1,-1)` (Welt-y nach oben →
// SVG-y nach unten). Beschriftungen liegen in einer eigenen, ungespiegelten Gruppe
// und werden mit `toSvg` positioniert, damit Text nicht gespiegelt erscheint.

import { headingTriangle, labelPoint, pointsAttr, sensorState, toSvg, viewBox } from "./geometry.js";

const SVG_NS = "http://www.w3.org/2000/svg";
const VIEW_MARGIN_M = 0.04;
const GRID_STEP_M = 0.1;
const LABEL_SIZE_M = 0.022;
const LABEL_OFFSET_M = 0.022;
const SENSOR_RADIUS_M = 0.008;
const HIT_RADIUS_M = 0.009;
const HEADING_LENGTH_M = 0.075;
const HEADING_HALF_WIDTH_M = 0.016;

/**
 * Erzeugt ein SVG-Element mit Attributen.
 * @param {string} tag
 * @param {Record<string, string|number>} attributes
 * @returns {SVGElement}
 */
function svgElement(tag, attributes = {}) {
  const element = document.createElementNS(SVG_NS, tag);
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, String(value));
  return element;
}

/**
 * Form aus dem Szenenformat (circle/polygon, Weltkoordinaten) → SVG-Element.
 * @param {{type: string, cx?: number, cy?: number, r?: number, points?: Array<[number, number]>}} shape
 * @param {Record<string, string|number>} attributes
 * @returns {SVGElement}
 */
function shapeElement(shape, attributes) {
  if (shape.type === "circle") {
    return svgElement("circle", { cx: shape.cx, cy: shape.cy, r: shape.r, ...attributes });
  }
  return svgElement("polygon", { points: pointsAttr(shape.points), ...attributes });
}

/**
 * Hilfslinien alle 10 cm im Spielfeld (Orientierung, keine Messung).
 * @param {SVGElement} group
 * @param {{width: number, height: number}} arena
 */
function drawGrid(group, arena) {
  for (let i = 1; i * GRID_STEP_M < arena.width - 1e-9; i++) {
    const x = i * GRID_STEP_M;
    group.append(svgElement("line", { x1: x, y1: 0, x2: x, y2: arena.height, class: "grid" }));
  }
  for (let i = 1; i * GRID_STEP_M < arena.height - 1e-9; i++) {
    const y = i * GRID_STEP_M;
    group.append(svgElement("line", { x1: 0, y1: y, x2: arena.width, y2: y, class: "grid" }));
  }
}

/**
 * Szene: Boden, Raster, Markierungen (Stapelreihenfolge = Listenreihenfolge, die letzte
 * liegt oben), Hindernisse und Randwände.
 * @param {SVGElement} world
 * @param {object} snapshot
 */
function drawScene(world, snapshot) {
  const { scene, walls } = snapshot;
  world.append(svgElement("rect", {
    x: 0, y: 0, width: scene.arena.width, height: scene.arena.height,
    fill: scene.floor_color, class: "floor",
  }));
  const grid = svgElement("g", { class: "grid-lines" });
  drawGrid(grid, scene.arena);
  world.append(grid);
  for (const marking of scene.markings) {
    world.append(shapeElement(marking.shape, { fill: marking.color, class: "marking", "data-id": marking.id }));
  }
  for (const obstacle of scene.obstacles) {
    world.append(shapeElement(obstacle.shape, { fill: obstacle.color, class: "obstacle", "data-id": obstacle.id }));
  }
  for (const wall of walls) {
    world.append(svgElement("polygon", { points: pointsAttr(wall), class: "wall" }));
  }
}

/**
 * Robi: Räder, Kontur, Kollisionskreis und Fahrtrichtung (alles Weltkoordinaten vom Server).
 * @param {SVGElement} world
 * @param {object} robot
 */
function drawRobot(world, robot) {
  const group = svgElement("g", { class: robot.collision.overlapping ? "robot robot--overlap" : "robot" });
  for (const wheel of robot.wheels) {
    group.append(svgElement("polygon", { points: pointsAttr(wheel), class: "wheel" }));
  }
  group.append(svgElement("polygon", { points: pointsAttr(robot.outline), class: "body" }));
  const [cx, cy] = robot.collision.center;
  group.append(svgElement("circle", { cx, cy, r: robot.collision.radius, class: "collision" }));
  group.append(svgElement("polygon", {
    points: pointsAttr(headingTriangle(robot.pose, HEADING_LENGTH_M, HEADING_HALF_WIDTH_M)),
    class: "heading",
  }));
  group.append(svgElement("circle", { cx: robot.pose.x, cy: robot.pose.y, r: 0.006, class: "axle" }));
  world.append(group);
}

/**
 * Sensoren: Strahlen bis zum geometrischen Trefferpunkt bzw. Ende des Messbereichs,
 * Trefferpunkte, Sensorursprünge und Bodensensoren (Farbe = gemessene Bodenfarbe).
 * @param {SVGElement} world
 * @param {SVGElement} labels
 * @param {Array<object>} sensors
 * @param {{x: number, y: number}} pose Achsmittelpunkt (für die Lage der Beschriftungen)
 */
function drawSensors(world, labels, sensors, pose) {
  const rays = svgElement("g", { class: "rays" });
  const marks = svgElement("g", { class: "sensors" });
  for (const sensor of sensors) {
    const state = sensorState(sensor);
    const [ox, oy] = sensor.origin;
    if (state === "floor") {
      const s = SENSOR_RADIUS_M;
      marks.append(svgElement("rect", {
        x: ox - s, y: oy - s, width: 2 * s, height: 2 * s,
        fill: sensor.color, class: "sensor sensor--floor", "data-index": sensor.index,
      }));
    } else {
      if (state !== "inside") {
        const [ex, ey] = sensor.ray_end;
        rays.append(svgElement("line", {
          x1: ox, y1: oy, x2: ex, y2: ey,
          class: state === "hit" ? "ray ray--hit" : "ray ray--free", "data-index": sensor.index,
        }));
      }
      if (state === "hit") {
        const [hx, hy] = sensor.hit;
        marks.append(svgElement("circle", { cx: hx, cy: hy, r: HIT_RADIUS_M, class: "hit", "data-index": sensor.index }));
      }
      marks.append(svgElement("circle", {
        cx: ox, cy: oy, r: SENSOR_RADIUS_M,
        class: state === "inside" ? "sensor sensor--inside" : "sensor sensor--distance",
        "data-index": sensor.index,
      }));
    }
    const [lx, ly] = toSvg(labelPoint(sensor.origin, pose, LABEL_OFFSET_M));
    const label = svgElement("text", {
      x: lx, y: ly, "font-size": LABEL_SIZE_M, "dominant-baseline": "central", class: "sensor-label",
    });
    label.textContent = String(sensor.index);
    labels.append(label);
  }
  world.append(rays, marks);
}

/**
 * Erzeugt die Spielfeldansicht in einem vorhandenen `<svg>`.
 * @param {SVGSVGElement} svg
 * @returns {{render: (snapshot: object) => void}}
 */
export function createSceneView(svg) {
  return {
    render(snapshot) {
      const box = viewBox(snapshot.scene.arena, snapshot.walls, VIEW_MARGIN_M);
      svg.setAttribute("viewBox", `${box.x} ${box.y} ${box.width} ${box.height}`);
      const world = svgElement("g", { class: "world", transform: "scale(1,-1)" });
      const labels = svgElement("g", { class: "labels" });
      drawScene(world, snapshot);
      drawRobot(world, snapshot.robot);
      drawSensors(world, labels, snapshot.robot.sensors, snapshot.robot.pose);
      svg.replaceChildren(world, labels);
    },
  };
}
