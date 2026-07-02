const { WebSocket, WebSocketServer } = require("ws");

function createEcgWebSocketServer(server, wsPath, getStatus) {
  const wss = new WebSocketServer({
    server,
    path: wsPath
  });

  wss.on("connection", (socket) => {
    console.log(`[ws] Cliente conectado. Clientes activos: ${wss.clients.size}`);

    socket.send(JSON.stringify({
      type: "connection_status",
      websocket_connected: true,
      ...getStatus(),
      timestamp: new Date().toISOString()
    }));

    socket.on("close", () => {
      console.log(`[ws] Cliente desconectado. Clientes activos: ${wss.clients.size}`);
    });

    socket.on("error", (error) => {
      console.error("[ws] Error en cliente WebSocket:", error.message);
    });
  });

  return wss;
}

function broadcastJson(wss, message) {
  const serializedMessage = JSON.stringify(message);

  for (const client of wss.clients) {
    if (client.readyState === WebSocket.OPEN) {
      client.send(serializedMessage);
    }
  }
}

module.exports = {
  createEcgWebSocketServer,
  broadcastJson
};
