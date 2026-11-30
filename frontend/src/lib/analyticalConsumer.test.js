import assert from "node:assert/strict";
import test from "node:test";
import {createHash} from "node:crypto";
import {createAnalyticalConsumer, TEMPORAL_POLICY_REF} from "./analyticalConsumer.js";

function source({record = "fixture-100", device = false, origin = 0, epoch = "fixture-epoch"} = {}) {
  return {
    contract_version: "ecg_signal_inference/1.0.0", fragment_id: "fixture-fragment",
    identity: {source_type: device ? "capture_replay" : "annotated_reference", source_id: `fixture/${record}`,
      capture_id: device ? `fixture/${record}` : null, device_session_id: device ? "fixture-device-session" : null,
      record_id: device ? null : record, subject_id: null, group_id: "fixture-group", device_id: null, firmware_build_id: null},
    signal_epoch_id: epoch,
    channel: {channel_id: device ? "A0" : "MLII", name: device ? "A0" : "MLII", lead: device ? "unknown" : "MLII", unit: device ? "ADC_count" : "mV", calibration_ref: device ? null : "fixture-calibration"},
    nominal_sampling_rate_hz: device ? 200 : 360,
    timebase: {clock_id: `fixture-clock/${record}`, ticks_per_second: device ? 1000 : 360,
      timestamp_origin: device ? "source_observed" : "uniform_source_reconstructed", resolution_ticks: 1,
      grid_origin_tick: origin, uniform_period_ticks: device ? null : 1},
    representation: "raw", raw_ref: `fixture-raw/${record}`, processing_ref: null,
    continuity: {policy_ref: device ? "device_observed_200_v1" : "reference_uniform_v1", status: "continuous", events: []},
    provenance: {adapter_ref: "artificial-cpu-fixture-v1", origin_ref: "fabricated-not-ecg", dataset_id: null,
      dataset_version: null, artifact_hashes: {}, identity_mapping: {source_id: "fixture"}},
    samples: {values: [], time_ticks: [], source_indices: []}
  };
}
function delivery(signal, ticks, {indices = ticks, values = ticks.map((x) => (x % 17) / 20), complete, eof = false} = {}) {
  return {signal: {...signal, samples: {values, source_indices: indices, time_ticks: ticks}}, reader_state: {
    data_complete_until_tick: complete ?? (ticks.length ? ticks.at(-1) + (signal.timebase.uniform_period_ticks ?? 0) : signal.timebase.grid_origin_tick), end_of_source: eof
  }};
}
function runReference(count, batch = 32, {signal = source(), values, maxSamples} = {}) {
  const consumer = createAnalyticalConsumer({maxSamples}), windows = [];
  for (let start = 0; start < count; start += batch) {
    const ticks = Array.from({length: Math.min(batch, count - start)}, (_, i) => start + i);
    windows.push(...consumer.ingest(delivery(signal, ticks, {values: values?.slice(start, start + ticks.length), eof: start + ticks.length === count})).windows);
  }
  return {consumer, windows};
}
function semantic(window) {
  const rest = {...window}; delete rest.execution_id; return rest;
}

test("reference batches 1/10/32/irregular preserve exact windows, X and all semantic evidence", () => {
  const baseline = runReference(7300, 32).windows.map(semantic);
  assert.equal(baseline.length, 3);
  for (const batch of [1, 10, 17, 97, 7300]) assert.deepEqual(runReference(7300, batch).windows.map(semantic), baseline);
  assert.deepEqual(baseline.map((w) => [w.start_tick, w.end_tick, w.raw_sample_count, w.availability]), [[0, 3600, 3600, "ready"], [3600, 7200, 3600, "ready"], [7200, 10800, 100, "not_ready"]]);
  assert.equal(baseline[2].reason_code, "insufficient_data"); assert.equal(baseline[2].decision_time, null);
});

test("semiopen boundaries contain each original sample once and exclude successor values", () => {
  const {windows} = runReference(7200, 13);
  assert.equal(windows.length, 2);
  assert.equal(windows[0].samples.time_ticks.at(-1), 3599);
  assert.equal(windows[1].samples.time_ticks[0], 3600);
  assert.deepEqual(windows.flatMap((w) => w.samples.source_indices), Array.from({length:7200}, (_, i) => i));
  const changed = Array.from({length:7200}, (_, i) => i < 3600 ? (i % 17) / 20 : 1000 + i);
  assert.deepEqual(runReference(7200, 7200, {values:changed}).windows[0].X, windows[0].X);
});

test("annotated-reference targets remain outside X and never determine eligibility", () => {
  const a = createAnalyticalConsumer(), b = createAnalyticalConsumer(), input = delivery(source(), Array.from({length:3600}, (_, i) => i), {eof:true});
  const left = a.ingest(input, {annotations:{intervals:[{label:"(N"}]}}).windows[0];
  const right = b.ingest(input, {annotations:{intervals:[{label:"(AFIB"}], excluded:true}}).windows[0];
  assert.deepEqual(left.X, right.X); assert.equal(left.availability, right.availability);
  assert.notDeepEqual(left.annotations, right.annotations); assert.equal(left.expected, null);
  assert.ok(left.X.every((x) => typeof x === "number"));
});

test("source metadata and output arrays are snapshots without mutating input", () => {
  const s = source(), c = createAnalyticalConsumer();
  const first = delivery(s, Array.from({length:100}, (_, i) => i)); const original = JSON.stringify(first);
  c.ingest(first); assert.equal(JSON.stringify(first), original);
  s.identity.source_id = "changed-in-caller"; s.provenance.identity_mapping.source_id = "changed";
  assert.equal(c.getState().source_ref, "fixture/fixture-100");
  const fixed = source(); const w = c.ingest(delivery(fixed, Array.from({length:3500}, (_, i) => i + 100), {eof:true})).windows[0];
  assert.equal(w.identity.source_id, "fixture/fixture-100");
  w.identity.source_id = "mutated-output"; assert.equal(c.getState().source_ref, "fixture/fixture-100");
});

test("presentation metadata binds to the original source window and clears on execution reset", () => {
  const fields = ["source_ref", "signal_epoch_id", "clock_id", "channel_ref", "execution_id", "window_policy_ref", "temporal_policy_ref"];
  for (const device of [false, true]) {
    const c = createAnalyticalConsumer(), signal = source({ device });
    const ticks = Array.from({ length: device ? 2001 : 3601 }, (_, i) => i * (device ? 5 : 1));
    const { windows: [window] } = c.ingest(delivery(signal, ticks, { indices: ticks.map((_, i) => i) }));
    const state = c.getState();
    assert.ok(window);
    for (const field of fields) assert.equal(state[field], window[field]);
    assert.equal(state.ticks_per_second, device ? 1000 : 360);
    state.channel_ref = 'caller-change';
    assert.equal(c.getState().channel_ref, window.channel_ref);
    c.beginExecution({ reason: "reset", reconstruction: "from_origin" });
    assert.notEqual(c.getState().execution_id, state.execution_id);
    for (const field of [...fields.filter(field => field !== 'execution_id'), 'ticks_per_second']) {
      assert.equal(c.getState()[field], null);
    }
  }
});

test("gap inside a batch and the same gap between batches have identical effects", () => {
  const ticks = Array.from({length:7200}, (_, i) => i).filter((i) => i !== 100);
  const a = createAnalyticalConsumer(); const one = a.ingest(delivery(source(), ticks, {eof:true})).windows;
  const b = createAnalyticalConsumer(), many=[];
  for (let i=0;i<ticks.length;i+=10) {const part=ticks.slice(i,i+10); many.push(...b.ingest(delivery(source(), part,{eof:i+10>=ticks.length})).windows);}
  assert.deepEqual(one.map(semantic), many.map(semantic)); assert.equal(one[0].reason_code,"gap"); assert.equal(one[1].availability,"ready");
});

test("open gap crossing a shared boundary invalidates both supports", () => {
  const ticks = Array.from({length:7200}, (_, i) => i).filter((i) => i !== 3600);
  const {windows} = (() => {const c=createAnalyticalConsumer(); return c.ingest(delivery(source(),ticks,{eof:true}));})();
  assert.deepEqual(windows.map((w)=>w.reason_code),["gap","gap"]);
});

test("a gap ending exactly at the next start does not invalidate the later complete window", () => {
  const ticks = Array.from({length:7200}, (_, i) => i).filter((i) => i !== 3599);
  const c=createAnalyticalConsumer(); const windows=c.ingest(delivery(source(),ticks,{eof:true})).windows;
  assert.equal(windows[0].reason_code,"gap"); assert.equal(windows[1].availability,"ready");
});

test("duplicates and out-of-order ticks reject the execution rather than repair RAW", () => {
  for (const ticks of [[0,1,1,2],[0,2,1,3]]) {
    const c=createAnalyticalConsumer(), d=delivery(source(),ticks,{eof:true}); const before=JSON.stringify(d);
    const r=c.ingest(d); assert.equal(r.state.reason_code,"invalid_data"); assert.equal(JSON.stringify(d),before);
    assert.ok(r.windows.every((w)=>w.X===null)); assert.ok(r.state.flags.length>0);
  }
});

test("nonfinite samples become explicit invalid nulls, never finite replacements", () => {
  const values=Array.from({length:3600},(_,i)=>(i%17)/20); values[100]=Infinity;
  const {windows}=runReference(3600,17,{values}); assert.equal(windows[0].reason_code,"invalid_data");
  assert.equal(windows[0].X,null); assert.equal(windows[0].samples.values[100],null); assert.equal(values[100],Infinity);
});

test("constant reference window is invalid under conservative #94 quality", () => {
  const {windows}=runReference(3600,32,{values:Array(3600).fill(2)});
  assert.equal(windows[0].reason_code,"invalid_data"); assert.ok(windows[0].technical_quality.flags.includes("constant_signal"));
});

test("source-index discontinuity is preserved independently of regular ticks", () => {
  const c=createAnalyticalConsumer(), ticks=Array.from({length:3600},(_,i)=>i),indices=ticks.map((i)=>i>=100?i+1:i);
  const r=c.ingest(delivery(source(),ticks,{indices,eof:true})); assert.equal(r.windows[0].reason_code,"invalid_data");
  assert.ok(r.windows[0].technical_quality.flags.includes("reference_index_tick_mismatch"));
});

test("ADC irregular observed ticks preserve variable counts, values and null ground truth", () => {
  const s=source({device:true}),ticks=[0];
  while(ticks.at(-1)<10000) ticks.push(ticks.at(-1)+(ticks.length%2?4:6));
  const c=createAnalyticalConsumer();const r=c.ingest(delivery(s,ticks,{indices:ticks.map((_,i)=>4502+i),eof:true}));
  const first=r.windows[0]; assert.equal(first.availability,"ready"); assert.equal(first.raw_sample_count,ticks.filter((t)=>t<10000).length);
  assert.deepEqual(first.samples.time_ticks,ticks.filter((t)=>t<10000)); assert.equal(first.channel.unit,"ADC_count"); assert.equal(first.expected,null);
  assert.deepEqual(first.X,first.samples.values); assert.equal(first.samples.source_indices[0],4502);
});

test("ADC sample count is observed, not nominal 2000, and grid origin is retained", () => {
  const s=source({device:true,origin:27000}),ticks=Array.from({length:1001},(_,i)=>27000+i*10);
  const c=createAnalyticalConsumer();const r=c.ingest(delivery(s,ticks,{indices:ticks.map((_,i)=>i),eof:true}));
  assert.equal(r.windows[0].raw_sample_count,1000);assert.equal(r.windows[0].availability,"ready");
  assert.equal(r.windows[0].start_tick,27000);assert.equal(r.windows[0].end_tick,37000);
});

test("ADC EOF does not extend final observed time by a nominal period", () => {
  const s=source({device:true}),ticks=Array.from({length:2000},(_,i)=>i*5),c=createAnalyticalConsumer();
  const r=c.ingest(delivery(s,ticks,{indices:ticks.map((_,i)=>i),eof:true}));assert.equal(r.windows.length,1);assert.equal(r.windows[0].availability,"not_ready");
  assert.equal(r.windows[0].reason_code,"insufficient_data");assert.equal(r.windows[0].decision_time,null);
});

test("ADC source_indices=null remains null and references RAW positions explicitly", () => {
  const s=source({device:true}),ticks=Array.from({length:1001},(_,i)=>i*10),c=createAnalyticalConsumer();
  const w=c.ingest(delivery(s,ticks,{indices:null,eof:true})).windows[0];assert.equal(w.samples.source_indices,null);
  assert.match(w.first_sample_ref,/raw_position/);assert.doesNotMatch(w.first_sample_ref,/source_index/);
});

test("unverified seek emits no invented windows and deterministic reconstruction repeats semantic IDs", () => {
  // The successor closes temporal continuity at 3600; it stays outside X.
  const c=createAnalyticalConsumer();const first=c.ingest(delivery(source(),Array.from({length:3601},(_,i)=>i))).windows[0];
  c.beginExecution({reconstruction:"unverified"});const bad=c.ingest(delivery(source(),[4000,4001,4002],{complete:0}));
  assert.equal(bad.windows.length,0);assert.ok(bad.state.flags.includes("reconstruction_not_verified"));
  c.beginExecution({reconstruction:"from_origin"});const repeated=c.ingest(delivery(source(),Array.from({length:3601},(_,i)=>i))).windows[0];
  assert.deepEqual(semantic(repeated),semantic(first));assert.notEqual(repeated.execution_id,first.execution_id);
});

test("stale deliveries and stale EOF cannot complete or close a new execution", () => {
  const c=createAnalyticalConsumer();const old=c.getState().execution_id;c.beginExecution();const current=c.getState().execution_id;
  const r=c.ingest(delivery(source(),Array.from({length:3600},(_,i)=>i)),{executionId:old});assert.equal(r.windows.length,0);assert.equal(c.getState().retained_samples,0);
  c.finish({end_of_source:true},{executionId:old});assert.equal(c.getState().end_of_source,false);
  assert.equal(c.ingest(delivery(source(),Array.from({length:3601},(_,i)=>i)),{executionId:current}).windows[0].availability,"ready");
});

test("source/record/clock/epoch changes never concatenate 201 and 202", () => {
  const c=createAnalyticalConsumer(),a=source({record:"201"}),b=source({record:"202"});
  c.ingest(delivery(a,Array.from({length:2000},(_,i)=>i)));
  const r=c.ingest(delivery(b,Array.from({length:1600},(_,i)=>i),{eof:true}));
  assert.equal(r.windows.length,1);assert.equal(r.windows[0].raw_sample_count,1600);assert.equal(r.windows[0].identity.record_id,"202");assert.equal(r.windows[0].reason_code,"insufficient_data");
});

test("new epoch starts from its own source anchor and old state is cleared", () => {
  const c=createAnalyticalConsumer();c.ingest(delivery(source(),Array.from({length:1000},(_,i)=>i)));
  const s=source({epoch:"new-epoch"});const r=c.ingest(delivery(s,Array.from({length:3600},(_,i)=>i),{eof:true}));
  assert.equal(r.windows[0].signal_epoch_id,"new-epoch");assert.equal(r.windows[0].raw_sample_count,3600);
});

test("incompatible channel/unit and unknown timing policies remain unavailable", () => {
  for(const mutate of [(s)=>{s.channel.unit="ADC_count";},(s)=>{s.timebase.timestamp_origin="unknown";},(s)=>{s.continuity.policy_ref="guessed";}]) {
    const s=source();mutate(s);const r=createAnalyticalConsumer().ingest(delivery(s,[0,1]));assert.equal(r.windows.length,0);assert.notEqual(r.state.reason_code,"warming_up");
  }
});

test("metadata/channel mutation in the source creates a separate context, not mixed windows", () => {
  const c=createAnalyticalConsumer(),s=source();c.ingest(delivery(s,Array.from({length:100},(_,i)=>i)));
  const changed=source();changed.timebase.clock_id="new-clock";
  const r=c.ingest(delivery(changed,Array.from({length:3600},(_,i)=>i),{eof:true}));assert.equal(r.windows[0].clock_id,"new-clock");assert.equal(r.windows[0].raw_sample_count,3600);
});

test("lying future frontier cannot manufacture data or complete an incomplete file", () => {
  const c=createAnalyticalConsumer();const r=c.ingest(delivery(source(),[0,1,2],{complete:3600,eof:true}));
  assert.equal(r.state.reason_code,"invalid_data");assert.ok(r.windows.every((w)=>w.availability==="not_ready"));
});

test("retention has a hard bound and evictions are explicit unavailability", () => {
  const {consumer,windows}=runReference(7200,32,{maxSamples:100});assert.ok(consumer.getState().retained_samples<=100);
  assert.ok(consumer.getState().evicted_samples>0);assert.ok(windows.every((w)=>w.X===null));
  assert.ok(windows[0].technical_quality.flags.includes("analytical_buffer_limit"));
});

test("a pathological temporal jump has bounded output and explicit source rejection", () => {
  const c=createAnalyticalConsumer();const r=c.ingest(delivery(source(),[0,1,1_000_000_000]));
  assert.ok(r.windows.length<=256);assert.equal(r.state.reason_code,"invalid_data");assert.ok(r.state.flags.includes("analytical_window_delivery_limit"));
});

test("EOF and dispose are idempotent and leave no retained buffers or duplicate windows", () => {
  const {consumer}=runReference(3700,32);assert.equal(consumer.finish({data_complete_until_tick:3700}).windows.length,0);
  consumer.dispose();assert.equal(consumer.getState().retained_samples,0);assert.equal(consumer.ingest(delivery(source(),[0])).windows.length,0);
  assert.throws(()=>consumer.beginExecution(),/disposed/);
});

test("consumer exposes a proposed temporal identity, not an approval or a prediction", () => {
  const w=runReference(3600).windows[0];assert.equal(w.temporal_policy_ref,TEMPORAL_POLICY_REF);
  assert.equal(Object.hasOwn(w,"predicted_class"),false);assert.equal(Object.hasOwn(w,"scores"),false);
});


test("contradictory sampling profiles cannot become analytically ready", () => {
  const mutations=[(s)=>{s.nominal_sampling_rate_hz=200;},(s)=>{s.channel.lead="unknown";},(s)=>{s.channel.calibration_ref=null;},(s)=>{s.timebase.resolution_ticks=5;}];
  for(const mutate of mutations){const s=source();mutate(s);const r=createAnalyticalConsumer().ingest(delivery(s,[0,1]));assert.equal(r.state.reason_code,"incompatible_input");}
  const adc=source({device:true});adc.nominal_sampling_rate_hz=500;assert.equal(createAnalyticalConsumer().ingest(delivery(adc,[0,5],{indices:[0,1]})).state.reason_code,"incompatible_input");
  const unknown=source({device:true});unknown.nominal_sampling_rate_hz=null;assert.equal(createAnalyticalConsumer().ingest(delivery(unknown,[0,5],{indices:[0,1]})).state.reason_code,"warming_up");
});

test("repeated EOF preserves an invalid reconstruction terminal reason", () => {
  const c=createAnalyticalConsumer();c.beginExecution({reconstruction:"unverified"});c.ingest(delivery(source(),[3600,3601],{complete:0}));
  const first=c.finish({data_complete_until_tick:0});const again=c.finish({data_complete_until_tick:0});
  assert.deepEqual(again.state,first.state);assert.equal(again.state.reason_code,"invalid_data");assert.ok(again.state.flags.includes("reconstruction_not_verified"));
});


test("WindowPolicy is recoverable, exact, and identified by a genuine canonical SHA-256", () => {
  const c=createAnalyticalConsumer({purpose:"application"});const w=c.ingest(delivery(source(),Array.from({length:3600},(_,i)=>i),{eof:true})).windows[0];
  const {sha256,ref,...policy}=w.window_policy;const sorted=Object.fromEntries(Object.keys(policy).sort().map((k)=>[k,policy[k]]));
  assert.equal(sha256,createHash("sha256").update(JSON.stringify(sorted)).digest("hex"));
  assert.equal(ref,`${policy.window_policy_id}/1.0.0/sha256:${sha256}`);assert.equal(w.window_policy_ref,ref);
  assert.equal(policy.clock_id,w.clock_id);assert.equal(policy.signal_epoch_id,w.signal_epoch_id);assert.equal(policy.duration_ticks,3600);assert.equal(policy.stride_ticks,3600);
  assert.equal(policy.grid_origin_tick,0);assert.equal(policy.first_decision_tick,3600);assert.equal(policy.context_before_ticks,0);assert.equal(policy.context_after_ticks,0);assert.equal(policy.warmup_ticks,0);
  assert.equal(policy.temporal_policy_ref,TEMPORAL_POLICY_REF);assert.equal(policy.quality_policy_ref,w.technical_quality.policy_ref);
  w.window_policy.clock_id="caller-mutation";assert.notEqual(c.getState().window_policy.clock_id,"caller-mutation");
});

test("WindowPolicy uses the actual ADC epoch anchor and rejects an unaccredited shifted prefix", () => {
  const s=source({device:true,origin:27000}),c=createAnalyticalConsumer();c.ingest(delivery(s,[27000,27005],{indices:[2,3]}));
  assert.equal(c.getState().window_policy.grid_origin_tick,27000);assert.equal(c.getState().window_policy.first_decision_tick,37000);assert.equal(c.getState().window_policy.duration_ticks,10000);
  const shifted=source({device:true,origin:26000});const r=createAnalyticalConsumer().ingest(delivery(shifted,[27000,27005],{indices:[2,3]}));assert.equal(r.state.reason_code,"invalid_data");assert.ok(r.state.flags.includes("reconstruction_not_verified"));
});

test("undeclared epoch boundary inside an unchanged context cannot yield a ready window", () => {
  const s=source();s.continuity.events=[{event_id:"fixture-event",kind:"epoch_boundary",left_tick:99,right_tick:100}];
  const r=createAnalyticalConsumer().ingest(delivery(s,Array.from({length:3600},(_,i)=>i),{eof:true}));assert.equal(r.windows.length,0);assert.equal(r.state.reason_code,"invalid_data");assert.ok(r.state.flags.includes("undeclared_epoch_boundary"));
});


test("continuity event references resolve to complete source evidence without changing RAW", () => {
  const ticks=Array.from({length:3600},(_,i)=>i).filter((i)=>i!==100),input=delivery(source(),ticks,{eof:true}),before=JSON.stringify(input);
  const w=createAnalyticalConsumer().ingest(input).windows[0];assert.equal(w.reason_code,"gap");
  assert.deepEqual(w.technical_quality.event_refs,w.continuity_events.map((event)=>event.event_id));
  const gap=w.continuity_events.find((event)=>event.kind==="index_gap");assert.equal(gap.left_tick,99);assert.equal(gap.right_tick,101);assert.equal(gap.missing_source_samples,1);
  assert.ok(gap.left_sample_ref);assert.ok(gap.right_sample_ref);assert.equal(gap.rule_ref,"reference_uniform_v1");assert.equal(gap.evidence.raw_preserved,true);assert.equal(JSON.stringify(input),before);
});


test("malformed or unlocated continuity evidence rejects the source without a crash or invented tick", () => {
  for(const events of [[null],[{kind:"time_gap",left_tick:null,right_tick:null}],[]]){
    const s=source();s.continuity={...s.continuity,status:"discontinuous",events};
    const r=createAnalyticalConsumer().ingest(delivery(s,Array.from({length:7200},(_,i)=>i),{eof:true}));
    assert.equal(r.windows.length,0);assert.equal(r.state.reason_code,"invalid_data");assert.ok(r.state.flags.length>0);
  }
});

test("an initially rejected context cannot contaminate a different identifiable source", () => {
  const c=createAnalyticalConsumer(),bad=source({record:"invalid-A"});bad.channel.name=null;
  const rejected=c.ingest(delivery(bad,[0,1]));assert.equal(rejected.state.reason_code,"invalid_data");
  const valid=source({record:"valid-B"});
  const accepted=c.ingest(delivery(valid,Array.from({length:3600},(_,i)=>i),{eof:true}));
  assert.equal(accepted.windows.length,1);assert.equal(accepted.windows[0].availability,"ready");
  assert.equal(accepted.windows[0].source_ref,"fixture/valid-B");
  assert.notEqual(accepted.state.execution_id,rejected.state.execution_id);
});

test("a later metadata correction cannot silently rehabilitate the same rejected source epoch", () => {
  const c=createAnalyticalConsumer(),bad=source();bad.channel.name=null;
  const rejected=c.ingest(delivery(bad,[0,1]));
  const unchanged=c.ingest(delivery(source(),Array.from({length:3600},(_,i)=>i),{eof:true}));
  assert.equal(unchanged.windows.length,0);assert.equal(unchanged.state.reason_code,"invalid_data");
  assert.equal(unchanged.state.execution_id,rejected.state.execution_id);
  c.beginExecution({reason:"reset",reconstruction:"from_origin"});
  assert.equal(c.ingest(delivery(source(),Array.from({length:3600},(_,i)=>i),{eof:true})).windows[0].availability,"ready");
});

test("unidentifiable initial rejection requires an explicit reset before accepting any source", () => {
  const c=createAnalyticalConsumer();c.ingest({signal:null});
  const rejected=c.ingest(delivery(source(),[0,1]));assert.equal(rejected.windows.length,0);
  assert.equal(rejected.state.reason_code,"invalid_data");assert.ok(rejected.state.flags.includes("invalid_contract"));
  c.beginExecution();assert.equal(c.ingest(delivery(source(),[0,1])).state.total_samples_received,2);
});

test("EOF without a valid context preserves an earlier rejection and still marks a genuinely empty source insufficient", () => {
  const rejected=createAnalyticalConsumer();const before=rejected.ingest({signal:null}).state;
  const after=rejected.finish().state;assert.equal(after.end_of_source,true);
  assert.equal(after.reason_code,before.reason_code);assert.deepEqual(after.flags,before.flags);
  assert.deepEqual(rejected.finish().state,after);
  const empty=createAnalyticalConsumer().finish();assert.equal(empty.windows.length,0);
  assert.equal(empty.state.end_of_source,true);assert.equal(empty.state.reason_code,"insufficient_data");
  assert.deepEqual(empty.state.flags,["end_of_source"]);
});

for (const missingTick of [3599, 3600, 3601]) {
  test(`boundary gap at tick ${missingTick} has identical complete semantic evidence for batches 1/10/32/large`, () => {
    const ticks=Array.from({length:7200},(_,i)=>i).filter((tick)=>tick!==missingTick);
    const runs=[];
    for (const batchSize of [1,10,32,ticks.length]) {
      const c=createAnalyticalConsumer(),windows=[];
      for(let start=0;start<ticks.length;start+=batchSize){
        const part=ticks.slice(start,start+batchSize);
        windows.push(...c.ingest(delivery(source(),part,{eof:start+part.length===ticks.length})).windows);
      }
      assert.equal(windows.length,2);
      const reasons=missingTick===3599?["gap",null]:missingTick===3600?["gap","gap"]:[null,"gap"];
      assert.deepEqual(windows.map((w)=>w.reason_code),reasons);
      assert.deepEqual(windows.flatMap((w)=>w.samples.time_ticks),ticks);
      assert.ok(windows.every((w)=>w.decision_time===w.end_tick));
      for(const w of windows.filter((window)=>window.reason_code==="gap")){
        assert.equal(w.X,null);
        assert.deepEqual(w.continuity_events.map((event)=>[event.kind,event.left_tick,event.right_tick]),
          [["index_gap",missingTick-1,missingTick+1],["time_gap",missingTick-1,missingTick+1]]);
      }
      runs.push(windows.map(semantic));
    }
    for(const run of runs.slice(1))assert.deepEqual(run,runs[0]);
  });
}

test("a non-EOF frontier at a window boundary waits for its temporal edge, while successor amplitudes stay outside X", () => {
  const prefix=Array.from({length:3600},(_,i)=>i),outputs=[];
  for(const successorValue of [0,999999,Number.NaN]){
    const c=createAnalyticalConsumer();const before=c.ingest(delivery(source(),prefix));
    assert.equal(before.windows.length,0);assert.equal(before.state.data_complete_until_tick,3600);
    assert.equal(before.state.pending_sample_count,3600);
    const completed=c.ingest(delivery(source(),[3600],{values:[successorValue]}));
    assert.equal(completed.windows.length,1);const w=completed.windows[0];
    assert.equal(w.availability,"ready");assert.equal(w.decision_time,3600);
    assert.equal(w.samples.time_ticks.at(-1),3599);assert.equal(w.samples.values.length,3600);
    assert.equal(w.raw_support_refs.length,3600);assert.equal(w.continuity_events.length,0);
    outputs.push(semantic(w));
  }
  assert.deepEqual(outputs[1],outputs[0]);assert.deepEqual(outputs[2],outputs[0]);
});

test("EOF closes an exactly complete reference prefix without a fictional following gap or added sample", () => {
  const ticks=Array.from({length:3600},(_,i)=>i),runs=[];
  for(const batchSize of [1,10,32,3600]){
    const c=createAnalyticalConsumer(),windows=[];
    for(let start=0;start<ticks.length;start+=batchSize){
      windows.push(...c.ingest(delivery(source(),ticks.slice(start,start+batchSize))).windows);
    }
    assert.equal(windows.length,0);
    const final=c.finish({data_complete_until_tick:3600});windows.push(...final.windows);
    assert.equal(windows.length,1);assert.equal(windows[0].availability,"ready");
    assert.equal(windows[0].decision_time,3600);assert.equal(windows[0].raw_sample_count,3600);
    assert.deepEqual(windows[0].samples.time_ticks,ticks);assert.deepEqual(windows[0].continuity_events,[]);
    assert.equal(c.finish({data_complete_until_tick:3600}).windows.length,0);
    runs.push(windows.map(semantic));
  }
  for(const run of runs.slice(1))assert.deepEqual(run,runs[0]);
});

test("a final absent boundary sample remains an incomplete EOF tail, without inferred duration or future gap", () => {
  const ticks=Array.from({length:3599},(_,i)=>i),runs=[];
  for(const batchSize of [1,10,32,3599]){
    const c=createAnalyticalConsumer(),windows=[];
    for(let start=0;start<ticks.length;start+=batchSize){
      const part=ticks.slice(start,start+batchSize);
      windows.push(...c.ingest(delivery(source(),part,{eof:start+part.length===ticks.length})).windows);
    }
    assert.equal(windows.length,1);assert.equal(windows[0].reason_code,"insufficient_data");
    assert.equal(windows[0].decision_time,null);assert.deepEqual(windows[0].continuity_events,[]);
    assert.deepEqual(windows[0].samples.time_ticks,ticks);runs.push(windows.map(semantic));
  }
  for(const run of runs.slice(1))assert.deepEqual(run,runs[0]);
});

test("shifted annotated-reference origins are rejected without repairing ticks, while the device origin stays source-defined", () => {
  const ticks=Array.from({length:3600},(_,i)=>100+i),input=delivery(source({origin:100}),ticks,{eof:true});
  const before=JSON.stringify(input),r=createAnalyticalConsumer().ingest(input);
  assert.equal(r.windows.length,0);assert.equal(r.state.reason_code,"incompatible_input");
  assert.ok(r.state.flags.includes("reference_grid_origin_must_be_zero"));assert.equal(JSON.stringify(input),before);
  const deviceTicks=Array.from({length:1001},(_,i)=>27000+i*10);
  const device=createAnalyticalConsumer().ingest(delivery(source({device:true,origin:27000}),deviceTicks,
    {indices:deviceTicks.map((_,i)=>i),eof:true}));
  assert.equal(device.windows[0].availability,"ready");assert.equal(device.windows[0].start_tick,27000);
  assert.equal(device.windows[0].end_tick,37000);assert.deepEqual(device.windows[0].samples.time_ticks,deviceTicks.slice(0,-1));
});

test("an unverified epoch anchor is explicit unavailability, while a declared nonzero device anchor preserves original indices", () => {
  const ticks=Array.from({length:2001},(_,i)=>5005+i*5),indices=ticks.map((_,i)=>1001+i);
  for(const origin of [null,undefined,Number.NaN,Infinity]){
    const s=source({device:true});s.timebase.grid_origin_tick=origin;
    if(origin===undefined)delete s.timebase.grid_origin_tick;
    const input=delivery(s,ticks,{indices,eof:true}),before=structuredClone(input);
    const result=createAnalyticalConsumer().ingest(input);
    assert.equal(result.windows.length,0);assert.equal(result.state.availability,"not_ready");
    assert.equal(result.state.reason_code,"invalid_data");
    assert.deepEqual(result.state.flags,["reconstruction_not_verified"]);
    assert.equal(result.state.reconstruction_verified,false);assert.equal(result.state.window_policy,null);
    assert.deepEqual(input,before);
  }
  const identified=createAnalyticalConsumer().ingest(delivery(source({device:true,origin:5005}),ticks,{indices,eof:true}));
  assert.equal(identified.state.reconstruction_verified,true);assert.equal(identified.windows[0].availability,"ready");
  assert.equal(identified.windows[0].start_tick,5005);assert.equal(identified.windows[0].end_tick,15005);
  assert.deepEqual(identified.windows[0].samples.source_indices,indices.slice(0,-1));
  assert.deepEqual(identified.windows[0].samples.time_ticks,ticks.slice(0,-1));
});
