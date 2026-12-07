// Einstieg der View (M9/M10): verbindet WebSocket, Spielfeld und Statusanzeigen.
// Die View speichert keinen eigenen Simulationszustand und rechnet keine Physik;
// sie zeigt immer den letzten Snapshot des Servers (ADR-07).
// M10: Snapshots werden pro Bildschirm-Frame dargestellt (requestAnimationFrame,
// "latest wins"): Treffen zwei Snapshots vor dem nächsten Frame ein, wird nur
// der neuere gezeichnet. Die Zähler in window.robiemu.stats unterscheiden
// empfangene und tatsächlich dargestellte Snapshots (Messung NFR-10).
import { connect, websocketUrl } from "./connection.js";
import { fixed, tcpStatus } from "./geometry.js";
import { createSceneView } from "./scene_view.js";

const PING_INTERVAL_MS = 2000;

const ui = {
  ws: document.getElementById("ws-state"),
  tcp: document.getElementById("tcp-state"),
  stage: document.querySelector(".stage"),
  note: document.getElementById("stage-note"),
  version: document.getElementById("server-version"),
  rtt: document.getElementById("ping-rtt"),
  error: document.getElementById("last-error"),
  sceneName: document.getElementById("scene-name"),
  time: document.getElementById("sim-time"),
  paused: document.getElementById("sim-paused"),
  pose: document.getElementById("robot-pose"),
  motors: document.getElementById("robot-motors"),
  overlap: document.getElementById("robot-overlap"),
};

const sceneView = createSceneView(document.getElementById("scene"));
const pendingPings = new Map(); // id -> Sendezeitpunkt (performance.now)
let nextPingId = 1;

// Zähler für Messungen: empfangen, dargestellt, vor dem Darstellen ersetzt.
const stats = { received: 0, rendered: 0, replaced: 0, lastRenderedTime: null };
let pendingSnapshot = null;
let frameRequested = false;

function renderPending() {
  frameRequested = false;
  const snapshot = pendingSnapshot;
  pendingSnapshot = null;
  if (snapshot === null) return;
  showSnapshot(snapshot);
  stats.rendered += 1;
  stats.lastRenderedTime = snapshot.time;
}

function scheduleSnapshot(snapshot) {
  stats.received += 1;
  if (pendingSnapshot !== null) stats.replaced += 1;
  pendingSnapshot = snapshot;
  if (!frameRequested) {
    frameRequested = true;
    requestAnimationFrame(renderPending);
  }
}

function setBadge(element, text, state) {
  element.textContent = text;
  element.className = `badge badge--${state}`;
}

function showConnected(connected) {
  setBadge(ui.ws, connected ? "WebSocket verbunden" : "WebSocket getrennt", connected ? "on" : "off");
  ui.stage.classList.toggle("stage--stale", !connected);
  if (!connected) {
    ui.rtt.textContent = "–";
    ui.note.textContent = "Verbindung getrennt – Anzeige zeigt den letzten bekannten Zustand.";
    ui.note.hidden = false;
  }
}

function showSnapshot(snapshot) {
  sceneView.render(snapshot);
  ui.note.hidden = true;
  const tcp = tcpStatus(snapshot.connection);
  setBadge(ui.tcp, tcp.text, tcp.state === "busy" ? "busy" : tcp.state === "idle" ? "on" : "neutral");
  const { pose, motors, collision } = snapshot.robot;
  ui.sceneName.textContent = snapshot.scene.name;
  ui.time.textContent = `${fixed(snapshot.time, 2)} s`;
  ui.paused.textContent = snapshot.paused ? "pausiert" : "läuft";
  ui.pose.textContent = `x ${fixed(pose.x, 3)} m, y ${fixed(pose.y, 3)} m, ${fixed(pose.heading * 180 / Math.PI, 1)}°`;
  ui.motors.textContent = `links ${motors.left}, rechts ${motors.right}`;
  ui.overlap.textContent = collision.overlapping ? "Überlappung!" : "keine";
}

function handleMessage(message) {
  switch (message.type) {
    case "hello":
      ui.version.textContent = `${message.app} ${message.version}`;
      break;
    case "snapshot":
      scheduleSnapshot(message);
      break;
    case "pong": {
      const sentAt = pendingPings.get(message.id);
      pendingPings.delete(message.id);
      if (sentAt !== undefined) ui.rtt.textContent = `${(performance.now() - sentAt).toFixed(1)} ms`;
      break;
    }
    case "error":
      ui.error.textContent = message.message;
      console.warn("Server meldet Fehler:", message.message);
      break;
    default:
      console.warn("Unbekannte Nachricht:", message);
  }
}

const connection = connect(websocketUrl(window.location), {
  onOpen: () => showConnected(true),
  onClose: () => showConnected(false),
  onMessage: handleMessage,
});

setInterval(() => {
  const id = nextPingId++;
  if (connection.send({ type: "ping", id })) pendingPings.set(id, performance.now());
}, PING_INTERVAL_MS);

// Für Tests im Browser und für M11 (Aktionen senden): kein Zustand, nur der Transport und Messzähler.
window.robiemu = { send: (message) => connection.send(message), stats };
