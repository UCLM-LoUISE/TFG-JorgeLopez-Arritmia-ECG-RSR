import assert from "node:assert/strict";
import test from "node:test";
import { parseEcgCsv } from "./ecgCsv.js";

test("normaliza un CSV temporal válido sin cambiar sus muestras", () => {
  const parsed = parseEcgCsv("value,time_ms,source\n500,0,A0\n620,100,A0\n510,200,A0");

  assert.equal(parsed.samples.length, 3);
  assert.equal(parsed.durationMs, 200);
  assert.equal(parsed.detectedSamplingRateHz, 10);
  assert.deepEqual(parsed.timelineMs, [0, 100, 200]);
  assert.deepEqual(parsed.recognizedFields, ["value", "time_ms", "source"]);
  assert.equal(parsed.samples[1].value, 620);
  assert.equal(parsed.samples[1].mode, "replay");
});

test("informa filas ignoradas y conserva valores ADC fuera del rango esperado", () => {
  const parsed = parseEcgCsv("value;time_ms\n500;0\nno-numérico;100\n1200;200");

  assert.equal(parsed.samples.length, 2);
  assert.equal(parsed.ignoredRows, 1);
  assert.equal(parsed.samples[1].value, 1200);
  assert.ok(parsed.warnings.some((warning) => warning.includes("ignoraron")));
  assert.ok(parsed.warnings.some((warning) => warning.includes("0-1023")));
});

test("genera una cronología reproducible cuando no hay campos de tiempo", () => {
  const parsed = parseEcgCsv("value,publish_interval_ms\n500,40\n510,40\n520,40");

  assert.deepEqual(parsed.timelineMs, [0, 40, 80]);
  assert.equal(parsed.detectedSamplingRateHz, 25);
  assert.ok(parsed.warnings.some((warning) => warning.includes("línea temporal")));
});

test("conserva el intervalo ocupado por filas inválidas sin tiempo explícito", () => {
  const parsed = parseEcgCsv("value,publish_interval_ms\n500,40\ninválido,40\n520,40");

  assert.deepEqual(parsed.timelineMs, [0, 80]);
  assert.equal(parsed.ignoredRows, 1);
});

test("rechaza CSV sin la columna value o sin valores numéricos", () => {
  assert.throws(() => parseEcgCsv("time_ms\n0"), /columna obligatoria value/);
  assert.throws(() => parseEcgCsv("value\ntexto"), /ninguna fila/);
});
