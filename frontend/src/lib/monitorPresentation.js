// Labels only: the canvas and analytical consumer retain their original clocks.
export function traceClockLabel({ dataSourceMode, referenceProfile, sample }) {
  if (dataSourceMode !== "replay") return "Tiempo relativo a la vista (s)";
  if (referenceProfile) return "Tiempo original del registro (s)";
  if (sample?.time_source === "recorded") return "Tiempo original del dispositivo (s)";
  if (sample?.time_source === "generated") return "Tiempo visual generado (s) · sin reloj original";
  if (sample?.time_source === "adjusted") return "Tiempo visual ajustado (s) · consultar advertencias";
  return "Tiempo del visor (s) · reloj original no acreditado";
}
