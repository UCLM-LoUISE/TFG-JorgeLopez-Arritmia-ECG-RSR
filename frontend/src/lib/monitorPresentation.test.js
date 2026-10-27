import assert from "node:assert/strict";
import test from "node:test";
import { parseEcgCsv } from "./ecgCsv.js";
import { traceClockLabel } from "./monitorPresentation.js";

test("#142 nonzero original capture clock stays distinct from elapsed replay time", () => {
  const parsed = parseEcgCsv("value,time_ms,sample_index,source,lead\n500,5005,1001,A0,unknown\n503,5010,1002,A0,unknown\n498,5015,1003,A0,unknown");
  const before = structuredClone(parsed);
  assert.deepEqual(parsed.samples.map(s => s.time_ms), [5005, 5010, 5015]);
  assert.deepEqual(parsed.timelineMs, [0, 5, 10]);
  assert.deepEqual(parsed.samples.map(s => s.sample_index), [1001, 1002, 1003]);
  assert.equal(traceClockLabel({ dataSourceMode: "replay", sample: parsed.samples[0] }), "Tiempo original del dispositivo (s)");
  assert.deepEqual(parsed, before);
});

test("#142 generated, adjusted, absent, live and reference clocks do not claim the same provenance", () => {
  for (const [time_source, expected] of [["generated", /generado.*sin reloj original/], ["adjusted", /ajustado.*advertencias/], [undefined, /no acreditado/]]) {
    const sample = Object.freeze({ time_source, time_ms: 5005 });
    assert.match(traceClockLabel({ dataSourceMode: "replay", sample }), expected);
    assert.equal(sample.time_ms, 5005);
  }
  assert.equal(traceClockLabel({ dataSourceMode: "live" }), "Tiempo relativo a la vista (s)");
  assert.equal(traceClockLabel({ dataSourceMode: "replay", referenceProfile: true }), "Tiempo original del registro (s)");
});
