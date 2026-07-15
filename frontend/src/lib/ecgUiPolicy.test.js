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
    deriveEmptyContextDisplay({ dataSourceMode: "replay", fileName: "captura.csv" }).heading,
    "Captura preparada"
  );
  assert.equal(
    deriveEmptyContextDisplay({ dataSourceMode: "replay" }).heading,
    "Aún no hay contexto de captura"
  );
});
