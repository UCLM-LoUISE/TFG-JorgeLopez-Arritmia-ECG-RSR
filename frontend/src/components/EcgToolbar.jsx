import { Icon } from "./Icons";
import { canFreezeVisualization } from "../lib/ecgUiPolicy";

const WINDOW_OPTIONS = [5, 8, 10, 20];

function ToggleButton({ active, disabled = false, icon, label, onClick, title }) {
  return (
    <button
      className={`tool-button ${active ? "is-active" : ""}`}
      disabled={disabled}
      type="button"
      aria-label={label}
      aria-pressed={active}
      onClick={onClick}
      title={title || label}
    >
      <Icon name={icon} size={17} />
      <span>{label}</span>
    </button>
  );
}

export function EcgToolbar({
  dataSourceMode = "live",
  referenceProfile = false,
  visualFilter = false, onToggleFilter,
  windowSeconds,
  onWindowChange,
  scaleMode,
  onScaleModeChange,
  showGrid,
  onToggleGrid,
  showPeakMarkers,
  onTogglePeakMarkers,
  freezeAvailable = true,
  visualizationPaused,
  onToggleVisualization,
  onClear
}) {
  const showFreezeControl = canFreezeVisualization(dataSourceMode);

  return (
    <section className="ecg-toolbar" aria-label="Herramientas del visor ECG">
      <div className="toolbar-group window-group">
        <span className="toolbar-label" title="Solo cambia el tramo visible; los intervalos analíticos siguen siendo de 10 segundos">Ventana visible</span>
        <div className="segmented-control" role="group" aria-label="Ventana visible del gráfico">
          {WINDOW_OPTIONS.map((seconds) => (
            <button
              className={windowSeconds === seconds ? "is-active" : ""}
              key={seconds}
              type="button"
              aria-pressed={windowSeconds === seconds}
              onClick={() => onWindowChange(seconds)}
            >
              {seconds} s
            </button>
          ))}
        </div>
      </div>

      <label className="toolbar-select">
        <span>Escala</span>
        <select
          aria-label="Escala vertical del trazado"
          value={scaleMode}
          onChange={(event) => onScaleModeChange(event.target.value)}
        >
          <option value="auto">Automática</option>
          <option value="full">{referenceProfile ? "Referencia ±2 mV" : "ADC completa 0–1023"}</option>
        </select>
      </label>

      <div className="toolbar-actions" role="group" aria-label="Opciones del trazado">
        <button className="tool-button" type="button" aria-pressed={visualFilter} disabled={visualizationPaused}
          title={visualizationPaused ? "Reanuda el trazado para cambiar de representación" : "Solo modifica el dibujo"}
          onClick={onToggleFilter}>Filtro visual: {visualFilter ? "ON" : "OFF"}</button>
        <ToggleButton
          active={showGrid}
          icon="grid"
          label="Cuadrícula"
          onClick={onToggleGrid}
        />
        <ToggleButton
          active={showPeakMarkers}
          disabled={referenceProfile || visualFilter}
          icon="peak"
          label="Eventos estimados"
          title={visualFilter ? "Eventos RAW ocultos: el filtro visual no acredita alineación de máximos" : referenceProfile ? "Estimador ADC no validado para este perfil MLII" : "Eventos e intervalos provisionales del detector; no identifica R anatómica"}
          onClick={onTogglePeakMarkers}
        />
        {showFreezeControl && (
          <ToggleButton
            active={visualizationPaused}
            disabled={!freezeAvailable}
            icon={visualizationPaused ? "play" : "pause"}
            label={visualizationPaused ? "Reanudar trazado" : "Congelar trazado"}
            onClick={onToggleVisualization}
            title={freezeAvailable ? undefined : "Disponible cuando haya al menos dos muestras en el visor"}
          />
        )}
        <button
          aria-label="Limpiar vista"
          title="Limpia solo el trazado; conserva el archivo, los resultados y el estado analítico"
          className="tool-button"
          type="button"
          onClick={onClear}
        >
          <Icon name="clear" size={17} />
          <span>Limpiar vista</span>
        </button>
      </div>
    </section>
  );
}
