// Einstieg der View (M0): zeigt den Verbindungsstatus und misst die Ping-Umlaufzeit.
import { connect, websocketUrl } from "./connection.js";

const PING_INTERVAL_MS = 1000;

const ui = {
  state: document.getElementById("ws-state"),
  version: document.getElementById("server-version"),
  rtt: document.getElementById("ping-rtt"),
  pongs: document.getElementById("pong-count"),
};

const pendingPings = new Map(); // id -> Sendezeitpunkt (performance.now)
let nextPingId = 1;
let pongCount = 0;

function showConnected(connected) {
  ui.state.textContent = connected ? "verbunden" : "getrennt";
  ui.state.className = `badge ${connected ? "badge--on" : "badge--off"}`;
  if (!connected) ui.rtt.textContent = "–";
}

function handleMessage(message) {
  switch (message.type) {
    case "hello":
      ui.version.textContent = `${message.app} ${message.version}`;
      break;
    case "pong": {
      const sentAt = pendingPings.get(message.id);
      pendingPings.delete(message.id);
      if (sentAt !== undefined) {
        ui.rtt.textContent = `${(performance.now() - sentAt).toFixed(1)} ms`;
      }
      ui.pongs.textContent = String(++pongCount);
      break;
    }
    case "error":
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
  if (connection.send({ type: "ping", id })) {
    pendingPings.set(id, performance.now());
  }
}, PING_INTERVAL_MS);
