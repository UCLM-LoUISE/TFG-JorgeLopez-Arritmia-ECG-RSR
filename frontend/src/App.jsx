import { EcgMonitor } from "./components/EcgMonitor";
import { StatusPanel } from "./components/StatusPanel";
import { useEcgWebSocket } from "./hooks/useEcgWebSocket";
import "./styles/app.css";

const WINDOW_SECONDS = 10;

function App() {
  const {
    wsUrl,
    samples,
    lastSample,
    connection,
    clearSamples
  } = useEcgWebSocket();

  return (
    <main className="app-shell">
      <header className="app-header">
        <div>
          <p className="eyebrow">TFG ECG Monitor</p>
          <h1>Visualización web de señal ECG real</h1>
          <p className="subtitle">
            Ventana temporal deslizante · Valores ADC crudos · Prototipo experimental
          </p>
        </div>

        <div className="live-badge">
          <span
            className={
              connection.websocketConnected
                ? "pulse-dot ok-bg"
                : "pulse-dot error-bg"
            }
          />
          {connection.websocketConnected ? "LIVE" : "OFFLINE"}
        </div>
      </header>

      <section className="warning-banner">
        Prototipo académico sin finalidad diagnóstica. La señal se muestra como valor ADC crudo procedente de A0, no como medición clínica calibrada en mV.
      </section>

      <section className="monitor-layout">
        <div className="monitor-card">
          <div className="monitor-card-header">
            <div>
              <span className="lead-label">ECG / A0</span>
              <strong>Ventana visible: {WINDOW_SECONDS}s</strong>
            </div>

            <div className="sample-counter">
              {samples.length} muestras en buffer
            </div>
          </div>

          <EcgMonitor samples={samples} windowSeconds={WINDOW_SECONDS} />
        </div>

        <StatusPanel
          connection={connection}
          lastSample={lastSample}
          wsUrl={wsUrl}
          onClear={clearSamples}
        />
      </section>
    </main>
  );
}

export default App;
