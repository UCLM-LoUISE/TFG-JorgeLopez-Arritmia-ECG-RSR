function getFlowSteps(connection, monitorStats) {
  const bufferCount = Number.isFinite(monitorStats?.bufferCount)
    ? monitorStats.bufferCount
    : 0;

  return [
    {
      label: "Dispositivo",
      value: "No verificable",
      tone: "unknown"
    },
    {
      label: "MQTT/TLS",
      value: connection?.mqttConnected ? "Disponible" : "Sin confirmar",
      tone: connection?.mqttConnected ? "available" : "unknown"
    },
    {
      label: "Backend · WS",
      value: connection?.websocketConnected ? "Disponible" : "Sin conexión",
      tone: connection?.websocketConnected ? "available" : "offline"
    },
    {
      label: "Visor",
      value: bufferCount > 0 ? `${bufferCount} muestras` : "Sin muestras",
      tone: bufferCount > 0 ? "available" : "unknown"
    }
  ];
}

export function LiveSourceBar({ connection, monitorStats }) {
  const flowSteps = getFlowSteps(connection, monitorStats);

  return (
    <section className="source-workbench live-source-bar" aria-label="Flujo de la fuente directa">
      <div className="live-flow-heading">
        <span className="section-eyebrow">Ruta técnica</span>
        <strong>Adquisición en directo</strong>
      </div>

      <div className="live-flow" aria-label="Dispositivo a visor mediante MQTT, backend y WebSocket">
        {flowSteps.map((step, index) => (
          <div className={`live-flow-step ${step.tone}`} key={step.label}>
            <span aria-hidden="true" className="flow-state-dot" />
            <div>
              <strong>{step.label}</strong>
              <small>{step.value}</small>
            </div>
            {index < flowSteps.length - 1 && <b aria-hidden="true" />}
          </div>
        ))}
      </div>
    </section>
  );
}
