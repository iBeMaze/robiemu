// WebSocket-Verbindung zum RobiEmu-Server mit automatischem Neuverbinden.
// Reine Transportschicht: keine Darstellung, keine Physik (ADR-07).

const RECONNECT_MIN_MS = 1000;
const RECONNECT_MAX_MS = 5000;

/**
 * Baut die WebSocket-URL relativ zur aktuellen Seite.
 * @param {Location} location
 * @returns {string}
 */
export function websocketUrl(location) {
  const scheme = location.protocol === "https:" ? "wss:" : "ws:";
  return `${scheme}//${location.host}/ws`;
}

/**
 * Öffnet eine Verbindung und verbindet bei Abbruch automatisch neu.
 * @param {string} url
 * @param {{onOpen?: Function, onClose?: Function, onMessage?: Function}} handlers
 * @returns {{send: (message: object) => boolean}}
 */
export function connect(url, handlers) {
  let socket = null;
  let delay = RECONNECT_MIN_MS;

  function open() {
    socket = new WebSocket(url);
    socket.addEventListener("open", () => {
      delay = RECONNECT_MIN_MS;
      handlers.onOpen?.();
    });
    socket.addEventListener("message", (event) => {
      handlers.onMessage?.(JSON.parse(event.data));
    });
    socket.addEventListener("close", () => {
      handlers.onClose?.();
      setTimeout(open, delay);
      delay = Math.min(delay * 2, RECONNECT_MAX_MS);
    });
  }

  open();
  return {
    send(message) {
      if (socket?.readyState !== WebSocket.OPEN) return false;
      socket.send(JSON.stringify(message));
      return true;
    },
  };
}
