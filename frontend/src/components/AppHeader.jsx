import { BrandMark } from "./BrandMark";
import { Icon } from "./Icons";

const RUNTIME_TONES = new Set(["live", "replay", "standby", "offline"]);

function HeaderAction({ icon, label, onClick, pressed, title }) {
  return (
    <button
      aria-label={label}
      aria-pressed={typeof pressed === "boolean" ? pressed : undefined}
      className="app-header-action"
      onClick={onClick}
      title={title || label}
      type="button"
    >
      <Icon name={icon} size={18} />
      <span>{label}</span>
    </button>
  );
}

export function AppHeader({
  viewNavigation,
  mode,
  onModeChange,
  captureActive,
  runtimeState,
  onOpenCaptures,
  onOpenTechnical,
  onTogglePresentation,
  presentationMode,
  colorMode,
  onToggleColorMode
}) {
  const runtimeLabel = runtimeState?.shortLabel || "INICIANDO";
  const runtimeTone = RUNTIME_TONES.has(runtimeState?.tone)
    ? runtimeState.tone
    : "standby";
  const isLightMode = colorMode === "light";
  const themeActionLabel = isLightMode ? "Modo oscuro" : "Modo claro";

  return (
    <header className="app-header">
      <div className="app-header-identity">
        <span className="app-header-mark" aria-hidden="true">
          <BrandMark size="100%" />
        </span>
        <div>
          <h1>ECG Research Monitor</h1>
          <p>Adquisición y visualización de señal ECG</p>
        </div>
      </div>

      {viewNavigation}
      <div className="app-header-source" role="group" aria-label="Fuente de datos">
        <button
          aria-pressed={mode === "live"}
          className={mode === "live" ? "active" : undefined}
          onClick={() => onModeChange("live")}
          type="button"
        >
          Directo
        </button>
        <button
          aria-label={
            captureActive
              ? "Replay. No disponible mientras se guarda una captura."
              : "Replay"
          }
          aria-disabled={captureActive || undefined}
          aria-pressed={mode === "replay"}
          className={mode === "replay" ? "active" : undefined}
          onClick={() => {
            if (!captureActive) {
              onModeChange("replay");
            }
          }}
          type="button"
        >
          Replay
        </button>
      </div>

      <div
        aria-atomic="true"
        aria-label={runtimeState?.label || runtimeLabel}
        aria-live="polite"
        className={`app-header-runtime ${runtimeTone}`}
        role="status"
        title={runtimeState?.description || runtimeState?.label}
      >
        <Icon name="activity" size={18} />
        <span>{runtimeLabel}</span>
      </div>

      <div
        className="app-header-actions"
        role="group"
        aria-label="Acciones de la aplicación"
      >
        <HeaderAction
          icon="archive"
          label={captureActive ? "Capturas · guardando" : "Capturas"}
          onClick={onOpenCaptures}
        />
        <HeaderAction
          icon="info"
          label="Información técnica"
          onClick={onOpenTechnical}
        />
        <HeaderAction
          icon={presentationMode ? "minimize" : "maximize"}
          label={presentationMode ? "Salir de pantalla completa" : "Pantalla completa"}
          onClick={onTogglePresentation}
          pressed={Boolean(presentationMode)}
        />
        <HeaderAction
          icon={isLightMode ? "moon" : "sun"}
          label={themeActionLabel}
          onClick={onToggleColorMode}
          title={`Cambiar a ${themeActionLabel.toLowerCase()}`}
        />
      </div>
    </header>
  );
}
