export function StatusPanel({ connection, lastSample, wsUrl, onClear }) {
  return (
    <aside className="status-panel">
      <section className="panel-section">
        <h2>Estado</h2>

        <div className="status-row">
          <span>WebSocket</span>
          <strong className={connection.websocketConnected ? "ok" : "error"}>
            {connection.websocketConnected ? "Conectado" : "Desconectado"}
          </strong>
        </div>

        <div className="status-row">
          <span>MQTT</span>
          <strong className={connection.mqttConnected ? "ok" : "error"}>
            {connection.mqttConnected ? "Conectado" : "Desconectado"}
          </strong>
        </div>

        <div className="status-row small">
          <span>WS URL</span>
          <code>{wsUrl}</code>
        </div>
      </section>

      <section className="panel-section">
        <h2>Muestra actual</h2>

        <div className="main-value">
          {lastSample ? lastSample.value : "--"}
          <span>ADC</span>
        </div>

        <div className="status-row">
          <span>sample_index</span>
          <strong>{lastSample?.sample_index ?? "--"}</strong>
        </div>

        <div className="status-row">
          <span>time_ms</span>
          <strong>{lastSample?.time_ms ?? "--"}</strong>
        </div>
      </section>

      <section className="panel-section">
        <h2>Sesión</h2>

        <div className="status-row">
          <span>device_id</span>
          <strong>{lastSample?.device_id ?? "--"}</strong>
        </div>

        <div className="status-row">
          <span>session_id</span>
          <strong>{lastSample?.session_id ?? "--"}</strong>
        </div>

        <div className="status-row">
          <span>source</span>
          <strong>{lastSample?.source ?? "--"}</strong>
        </div>

        <div className="status-row">
          <span>lead</span>
          <strong>{lastSample?.lead ?? "--"}</strong>
        </div>
      </section>

      <section className="panel-section">
        <h2>Configuración</h2>

        <div className="status-row">
          <span>Adquisición</span>
          <strong>
            {lastSample?.acquisition_sampling_rate_hz
              ? `${lastSample.acquisition_sampling_rate_hz} Hz`
              : "--"}
          </strong>
        </div>

        <div className="status-row">
          <span>Publicación</span>
          <strong>
            {lastSample?.publish_interval_ms
              ? `${lastSample.publish_interval_ms} ms`
              : "--"}
          </strong>
        </div>
      </section>

      {connection.error && (
        <section className="panel-section">
          <h2>Aviso</h2>
          <p className="error-message">{connection.error}</p>
        </section>
      )}

      <button className="clear-button" type="button" onClick={onClear}>
        Limpiar ventana
      </button>
    </aside>
  );
}
