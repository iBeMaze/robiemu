// Reine Hilfsfunktionen der Darstellung (M9). Keine Physik, keine Sensorberechnung:
// Alle Koordinaten kommen als SI-Weltkoordinaten (m, y nach oben) vom Server.
// Die einzige Umrechnung ist y nach oben → SVG-y nach unten (ADR-15).

/**
 * Weltpunkt → SVG-Punkt (y gespiegelt). Nur für Elemente ausserhalb der
 * gespiegelten Weltgruppe, z. B. Beschriftungen, die nicht gespiegelt werden dürfen.
 * @param {[number, number]} point
 * @returns {[number, number]}
 */
export function toSvg([x, y]) {
  return [x, -y];
}

/**
 * Punktliste für das SVG-Attribut `points` (Weltkoordinaten, in der gespiegelten Gruppe).
 * @param {Array<[number, number]>} points
 * @returns {string}
 */
export function pointsAttr(points) {
  return points.map(([x, y]) => `${x},${y}`).join(" ");
}

/**
 * Sichtbereich im SVG-Koordinatensystem: Spielfeld und Randwände plus Rand.
 * @param {{width: number, height: number}} arena
 * @param {Array<Array<[number, number]>>} walls Wandpolygone (Weltkoordinaten)
 * @param {number} margin Rand in m
 * @returns {{x: number, y: number, width: number, height: number}}
 */
export function viewBox(arena, walls, margin) {
  let minX = 0, minY = 0, maxX = arena.width, maxY = arena.height;
  for (const polygon of walls) {
    for (const [x, y] of polygon) {
      minX = Math.min(minX, x); maxX = Math.max(maxX, x);
      minY = Math.min(minY, y); maxY = Math.max(maxY, y);
    }
  }
  // Gespiegelt: SVG-y = -Welt-y, die Oberkante des Sichtbereichs ist -maxY.
  return {
    x: minX - margin,
    y: -maxY - margin,
    width: maxX - minX + 2 * margin,
    height: maxY - minY + 2 * margin,
  };
}

/**
 * Dreieck an der Vorderseite des Robi, zeigt die Fahrtrichtung (Weltkoordinaten).
 * @param {{x: number, y: number, heading: number}} pose
 * @param {number} length Abstand der Spitze von der Achse in m
 * @param {number} halfWidth halbe Basisbreite in m
 * @returns {Array<[number, number]>}
 */
export function headingTriangle(pose, length, halfWidth) {
  const dx = Math.cos(pose.heading), dy = Math.sin(pose.heading);
  const base = length * 0.3;
  return [
    [pose.x + dx * length, pose.y + dy * length],
    [pose.x + dx * base - dy * halfWidth, pose.y + dy * base + dx * halfWidth],
    [pose.x + dx * base + dy * halfWidth, pose.y + dy * base - dx * halfWidth],
  ];
}

/**
 * Position einer Beschriftung: vom Achsmittelpunkt aus radial nach aussen versetzt,
 * damit sich die Nummern benachbarter Sensoren nicht überdecken (reine Darstellung).
 * @param {[number, number]} origin Sensorursprung (Welt)
 * @param {{x: number, y: number}} center Achsmittelpunkt (Welt)
 * @param {number} offset Abstand in m
 * @returns {[number, number]} Weltpunkt
 */
export function labelPoint(origin, center, offset) {
  const dx = origin[0] - center.x, dy = origin[1] - center.y;
  const length = Math.hypot(dx, dy);
  if (length === 0) return [origin[0], origin[1] + offset];
  return [origin[0] + (dx / length) * offset, origin[1] + (dy / length) * offset];
}

/**
 * Darstellungsart eines Distanzsensors aus den Serverdaten (keine Berechnung):
 * - "inside": Ursprung im Hindernis (SEN-11: distance 0, hit = origin), kein Strahl
 * - "hit": Strahl bis zum geometrischen Trefferpunkt
 * - "free": Strahl bis zum Ende des Messbereichs (ray_end)
 * @param {{kind: string, distance: number|null, hit: [number, number]|null}} sensor
 * @returns {"inside"|"hit"|"free"|"floor"}
 */
export function sensorState(sensor) {
  if (sensor.kind === "floor") return "floor";
  if (sensor.hit !== null && sensor.distance === 0) return "inside";
  return sensor.hit !== null ? "hit" : "free";
}

/**
 * Zahl mit fester Stellenzahl für Anzeigen.
 * @param {number} value
 * @param {number} digits
 * @returns {string}
 */
export function fixed(value, digits) {
  return Number(value).toFixed(digits);
}

/**
 * Text für den TCP-Status. In M9 läuft im Webserver kein TCP-Server (`tcp: null`).
 * @param {{client_connected: boolean, tcp: null|{host: string, port: number, peer: string|null}}} connection
 * @returns {{text: string, state: "off"|"idle"|"busy"}}
 */
export function tcpStatus(connection) {
  if (connection.tcp === null) return { text: "TCP-Server nicht gestartet", state: "off" };
  const where = `${connection.tcp.host}:${connection.tcp.port}`;
  if (connection.client_connected) {
    const peer = connection.tcp.peer ? ` (${connection.tcp.peer})` : "";
    return { text: `TCP ${where} · in use${peer}`, state: "busy" };
  }
  return { text: `TCP ${where} · idle`, state: "idle" };
}
