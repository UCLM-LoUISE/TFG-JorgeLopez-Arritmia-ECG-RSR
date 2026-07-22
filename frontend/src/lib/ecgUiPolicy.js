export function canFreezeVisualization(dataSourceMode) {
  return dataSourceMode === "live";
}

export function deriveAnalysisDisplay({ pulseBpm, peakCount = 0, bufferCount = 0 }) {
  if (Number.isFinite(pulseBpm)) {
    return {
      label: "Estimación disponible",
      tone: "available"
    };
  }

  if (bufferCount <= 0) {
    return {
      label: "Sin datos",
      tone: "standby"
    };
  }

  if (peakCount > 1) {
    return {
      label: "Sin intervalo válido",
      tone: "pending"
    };
  }

  return {
    label: "Analizando señal",
    tone: "pending"
  };
}

export function deriveEmptyContextDisplay({ dataSourceMode, fileName }) {
  if (dataSourceMode === "replay") {
    if (fileName) {
      return {
        title: fileName,
        heading: "Captura preparada",
        detail: "Los metadatos incluidos en el CSV se muestran antes de iniciar la reproducción."
      };
    }

    return {
      title: "Sin captura seleccionada",
      heading: "Aún no hay contexto de captura",
      detail: "Selecciona un CSV para consultar su sesión y sus metadatos."
    };
  }

  return {
    title: "Sin muestra identificada",
    heading: "Esperando contexto de adquisición",
    detail: "Dispositivo, sujeto y protocolo aparecerán con la primera muestra válida."
  };
}
