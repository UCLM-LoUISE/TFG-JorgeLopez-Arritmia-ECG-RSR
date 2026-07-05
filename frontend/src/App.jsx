import { EcgMonitor } from "./components/EcgMonitor";
import { StatusPanel } from "./components/StatusPanel";
import { useEcgWebSocket } from "./hooks/useEcgWebSocket";
import "./styles/app.css";

const WINDOW_SECONDS = 8;

const SIGNAL_CHAIN = [
  "Electrodos R/L/F",
  "ECG-SENSOR",
  "ESP8266 A0",
  "MQTT/TLS",
  "Backend WS",
  "React"
];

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

  const isLive = connection.websocketConnected && connection.mqttConnected;

  return (
    <main className="app-shell">
      <section className="monitor-console" aria-label="Monitor ECG experimental">
        <header className="console-header">
          <div className="brand-block">
            <span className="eyebrow">TFG ECG Monitor</span>
            <h1>Plataforma web de señal ECG real</h1>
            <p>
              Visualización en directo desde dispositivo portátil de 3 derivaciones,
              con escala ADC cruda y trazabilidad MQTT/WebSocket.
            </p>
          </div>

          <div className="header-readouts" aria-label="Estado operativo">
            <div className={isLive ? "live-badge live" : "live-badge offline"}>
              <span className="pulse-dot" />
              {isLive ? "LIVE" : "OFFLINE"}
            </div>
            <div className="header-metric">
              <span>Muestras</span>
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
                <strong>ECG / entrada analógica A0</strong>
              </div>
              <div className="toolbar-tags">
                <span>Escala adaptativa</span>
                <span>RAW ADC 0-1023</span>
                <span>{monitorStats.mode === "live" ? "Directo" : monitorStats.mode}</span>
              </div>
            </div>

            <EcgMonitor
              sampleBufferRef={sampleBufferRef}
              sampleCount={sampleCount}
              lastSample={lastSample}
              windowSeconds={WINDOW_SECONDS}
            />

            <div className="clinical-disclaimer">
              Prototipo académico sin finalidad diagnóstica. La derivación clínica no
              está confirmada y la señal no está calibrada en mV.
            </div>
          </div>

          <StatusPanel
            connection={connection}
            lastSample={lastSample}
            monitorStats={monitorStats}
            wsUrl={wsUrl}
            onClear={clearSamples}
          />
        </section>
      </section>
    </main>
  );
}

export default App;
