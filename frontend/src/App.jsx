import { EcgMonitor } from "./components/EcgMonitor";
import { StatusPanel } from "./components/StatusPanel";
import { useEcgWebSocket } from "./hooks/useEcgWebSocket";
import "./styles/app.css";

const WINDOW_SECONDS = 8;

const SIGNAL_CHAIN = [
  "Electrodos",
  "Sensor ECG",
  "Entrada A0",
  "MQTT/TLS",
  "Backend",
  "Web"
];

function getRuntimeState(connection) {
  if (!connection.websocketConnected) {
    return {
      label: "SIN WS",
      tone: "offline"
    };
  }

  if (!connection.mqttConnected) {
    return {
      label: "SIN MQTT",
      tone: "standby"
    };
  }

  return {
    label: "DIRECTO",
    tone: "live"
  };
}

function App() {
  const {
    wsUrl,
    sampleBufferRef,
    sampleCount,
    lastSample,
    monitorStats,
    connection,
    clearSamples
  } = useEcgWebSocket();

  const runtimeState = getRuntimeState(connection);

  return (
    <main className="app-shell">
      <section className="monitor-console" aria-label="Monitor ECG experimental">
        <header className="console-header">
          <div className="brand-block">
            <span className="eyebrow">TFG ECG Monitor</span>
            <h1>Monitor web de señal ECG experimental</h1>
            <p>
              Visualización en directo desde un prototipo portátil. La señal se
              presenta como valor digital de A0, en escala cruda 0-1023.
            </p>
          </div>

          <div className="header-readouts" aria-label="Estado operativo">
            <div className={`live-badge ${runtimeState.tone}`}>
              <span className="pulse-dot" />
              {runtimeState.label}
            </div>
            <div className="header-metric">
              <span>Buffer</span>
              <strong>{sampleCount}</strong>
            </div>
            <div className="header-metric">
              <span>Ventana</span>
              <strong>{WINDOW_SECONDS}s</strong>
            </div>
          </div>
        </header>

        <div className="signal-chain" aria-label="Cadena de señal del sistema">
          {SIGNAL_CHAIN.map((step, index) => (
            <div className="chain-step" key={step}>
              <span>{step}</span>
              {index < SIGNAL_CHAIN.length - 1 && <b aria-hidden="true" />}
            </div>
          ))}
        </div>

        <section className="monitor-layout">
          <div className="wave-column">
            <div className="wave-toolbar">
              <div>
                <span className="lead-label">Canal principal</span>
                <strong>ECG experimental / entrada A0</strong>
              </div>
              <div className="toolbar-tags">
                <span>Escala adaptativa</span>
                <span>A0 crudo 0-1023</span>
                <span>{monitorStats.mode === "live" ? "Directo" : monitorStats.mode}</span>
              </div>
            </div>

            <EcgMonitor
              sampleBufferRef={sampleBufferRef}
              sampleCount={sampleCount}
              lastSample={lastSample}
              connection={connection}
              windowSeconds={WINDOW_SECONDS}
            />

            <div className="clinical-disclaimer">
              Prototipo académico sin finalidad diagnóstica. La derivación clínica
              no está confirmada y A0 no está calibrado en mV.
            </div>
          </div>

          <StatusPanel
            connection={connection}
            lastSample={lastSample}
            monitorStats={monitorStats}
            wsUrl={wsUrl}
            windowSeconds={WINDOW_SECONDS}
            onClear={clearSamples}
          />
        </section>
      </section>
    </main>
  );
}

export default App;
