import assert from "node:assert/strict";
import test from "node:test";
import {
  canFreezeVisualization,
  deriveAnalysisDisplay,
  deriveEmptyContextDisplay
} from "./ecgUiPolicy.js";

test("la congelación visual solo está disponible en Directo", () => {
  assert.equal(canFreezeVisualization("live"), true);
  assert.equal(canFreezeVisualization("replay"), false);
  assert.equal(canFreezeVisualization("unknown"), false);
});

test("el análisis distingue ausencia de datos, procesamiento, intervalo inválido y estimación", () => {
  assert.deepEqual(
    deriveAnalysisDisplay({ pulseBpm: null, peakCount: 0, bufferCount: 0 }),
    { label: "Sin datos", tone: "standby" }
  );
  assert.deepEqual(
    deriveAnalysisDisplay({ pulseBpm: null, peakCount: 1, bufferCount: 8 }),
    { label: "Analizando señal", tone: "pending" }
  );
  assert.deepEqual(
    deriveAnalysisDisplay({ pulseBpm: null, peakCount: 3, bufferCount: 18 }),
    { label: "Sin intervalo válido", tone: "pending" }
  );
  assert.deepEqual(
    deriveAnalysisDisplay({ pulseBpm: 72, peakCount: 4, bufferCount: 30 }),
    { label: "Estimación disponible", tone: "available" }
  );
});

test("el contexto vacío explica de forma distinta Directo y Replay", () => {
  assert.equal(
    deriveEmptyContextDisplay({ dataSourceMode: "live" }).title,
    "Sin muestra identificada"
  );
  assert.equal(
    deriveEmptyContextDisplay({ dataSourceMode: "replay", fileName: "captura.csv", replayStatus: "ready" }).heading,
    "Captura preparada"
  );
  assert.equal(
    deriveEmptyContextDisplay({ dataSourceMode: "replay" }).heading,
    "Aún no hay contexto de captura"
  );
});

test("el contexto conserva las etiquetas del CSV validado durante su ciclo de reproducción", () => {
  for (const replayStatus of ["ready", "playing", "paused", "finished"]) {
    assert.deepEqual(deriveEmptyContextDisplay({ dataSourceMode: "replay", fileName: "captura.csv", replayStatus }), {
      title: "captura.csv",
      heading: "Captura preparada",
      detail: "Los metadatos incluidos en el CSV se muestran antes de iniciar la reproducción."
    });
  }
});

test("un nombre de CSV rechazado no se presenta como captura preparada", () => {
  assert.deepEqual(deriveEmptyContextDisplay({ dataSourceMode: "replay", fileName: "rechazada.csv", replayStatus: "error" }), {
    title: "rechazada.csv",
    heading: "Captura no disponible",
    detail: "No se ha podido preparar el CSV. No hay metadatos de captura validados."
  });
});

test("un CSV pendiente o sin estado acreditado no se presenta como preparado", () => {
  for (const replayStatus of ["loading", "idle", undefined, "unknown"]) {
    const display = deriveEmptyContextDisplay({ dataSourceMode: "replay", fileName: "pendiente.csv", replayStatus });
    assert.equal(display.title, "pendiente.csv");
    assert.equal(display.heading, replayStatus === "loading" ? "Validando captura" : "Captura no preparada");
    assert.notEqual(display.heading, "Captura preparada");
  }
});

test("cambiar a Directo no reutiliza el contexto de un CSV preparado o rechazado", () => {
  for (const replayStatus of ["ready", "error"]) {
    assert.deepEqual(deriveEmptyContextDisplay({ dataSourceMode: "live", fileName: "captura.csv", replayStatus }), {
      title: "Sin muestra identificada",
      heading: "Esperando contexto de adquisición",
      detail: "Dispositivo, sujeto y protocolo aparecerán con la primera muestra válida."
    });
  }
  assert.equal(deriveEmptyContextDisplay({ dataSourceMode: "replay", replayStatus: "idle" }).title,
    "Sin captura seleccionada");
});
