export function LiveSourceBar({ connection, monitorStats, runtimeState }) {
  const hasSamples = monitorStats?.bufferCount > 0;
  return (
    <section className="source-workbench live-source-bar" aria-label="Estado de la fuente directa">
      <strong>{runtimeState?.label || "Preparando conexión"}</strong>
      <span>{connection?.websocketConnected
        ? hasSamples ? "Canal conectado; consulta el estado de recepción."
          : "Canal conectado · todavía sin muestras en el visor."
        : "Canal de datos no disponible."}</span>
      {hasSamples && runtimeState?.tone !== "live" && runtimeState?.description &&
        <span className="live-source-incidence">{runtimeState.description}</span>}
    </section>
  );
}
