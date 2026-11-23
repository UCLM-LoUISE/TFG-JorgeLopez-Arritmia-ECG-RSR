// Run after preparing the originals: node frontend/scripts/auditRealFcReplay.mjs private/avisos-fc-reales
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseEcgCsv } from '../src/lib/ecgCsv.js';
import { createEcgIngestion } from '../src/lib/ecgIngestion.js';
import { estimateExperimentalPulse, MAX_RR_INTERVAL_MS, MIN_PEAK_DISTANCE_MS } from '../src/lib/ecgPulse.js';
import { createFcSnapshot, fcPresentationContext, isFcReplayGap, resolveFcValidity } from '../src/lib/fcVisualRetention.js';
import { createFcSoundMonitor, FC_ALERT_MIN_DURATION_MS, FC_ALERT_MIN_ESTIMATES, FC_ALERT_REMINDER_MS } from '../src/lib/fcSoundAlert.js';
import { ADC_CONTINUITY_LIMIT_MS, resolveObservationPulse } from '../src/lib/signalObservation.js';

const out = path.resolve(process.argv[2] ?? 'private/avisos-fc-reales');
const frameMs = 20; // Deterministic delivery grouping at 1x, independent of the recorded sample clock.
const manifest = JSON.parse(readFileSync(path.join(out, 'manifiesto-capturas.json'), 'utf8'));
const round = x => Math.round(x * 1000) / 1000;
function sourceHashes() {
  const files = ['./auditRealFcReplay.mjs', '../src/lib/ecgCsv.js', '../src/lib/ecgIngestion.js',
    '../src/lib/signalObservation.js', '../src/lib/ecgPulse.js', '../src/lib/pulseEvidence.js',
    '../src/lib/fcVisualRetention.js', '../src/lib/fcSoundAlert.js'];
  return Object.fromEntries(files.map(file => {
    const bytes = readFileSync(fileURLToPath(new URL(file, import.meta.url)));
    return [file, createHash('sha256').update(bytes).digest('hex')];
  }));
}
const hashesAtStart = sourceHashes();

function writeJson(filename, data) {
  writeFileSync(path.join(out, filename), JSON.stringify(data, null, 2) + '\n');
}

function gapIntervals(samples) {
  const start = samples[0].time_ms;
  const gaps = [];
  for (let i = 1; i < samples.length; i++) {
    const previous = samples[i - 1], current = samples[i];
    const delta = current.time_ms - previous.time_ms;
    const missingIndices = current.sample_index - previous.sample_index - 1;
    if (delta > ADC_CONTINUITY_LIMIT_MS || missingIndices !== 0) {
      gaps.push({startMs: previous.time_ms - start, endMs: current.time_ms - start, missingIndices});
    }
  }
  return gaps;
}

// Evaluate the historical quality guard at *every original sample*. Sampling only
// once per UI frame could miss a short rejection on a 1,000 ms rolling window.
function auditLowRate(samples) {
  const origin = samples[0].time_ms;
  const qualityCounts = {};
  let first = 0, nearRun = null, longestNear = null;
  let lowToUnavailable = 0, previousBpm = null;
  const withdrawalsByCause = {};
  for (let i = 0; i < samples.length; i++) {
    const sample = samples[i];
    if (i && (sample.time_ms - samples[i - 1].time_ms > ADC_CONTINUITY_LIMIT_MS ||
        sample.sample_index !== samples[i - 1].sample_index + 1)) first = i;
    while (sample.time_ms - samples[first].time_ms > 10000) first++;
    const result = estimateExperimentalPulse(samples.slice(first, i + 1));
    const reason = result.quality.sufficient ? 'sufficient' : result.quality.reason;
    qualityCounts[reason] = (qualityCounts[reason] ?? 0) + 1;
    if (Number.isFinite(previousBpm) && previousBpm < 60 && result.pulseBpm == null) {
      lowToUnavailable++;
      withdrawalsByCause[reason] = (withdrawalsByCause[reason] ?? 0) + 1;
    }
    previousBpm = result.pulseBpm;
    if (previousBpm != null && previousBpm >= 45 && previousBpm <= 55) {
      const time = sample.time_ms - origin;
      if (nearRun === null) nearRun = time;
      if (!longestNear || time - nearRun > longestNear.endMs - longestNear.startMs) {
        longestNear = {startMs: nearRun, endMs: time};
      }
    } else nearRun = null;
  }
  return {near50BandLpm:[45,55], longestContinuousNear50:longestNear, lowToUnavailable,
    withdrawalsByQualityAtFirstUnavailableSample: withdrawalsByCause, qualityCounts};
}

function profiles(archive) {
  const ranges = [[60,100]];
  if (archive === 'session_020') ranges.push([45,125],[30,50],[120,145],[30,60]);
  if (archive === 'session_021') ranges.push([30,50],[30,82]);
  if (archive === 'session_022') ranges.push([30,71]);
  return ranges.map(([lower,upper]) => ({
    reference:{lower,upper}, monitor:createFcSoundMonitor(), events:[], lastEventTime:null, previousContext:null,
    recoveryEvidence:[]
  }));
}

function updateProfile(profile, {context, snapshot, monitoring}, elapsed, finished, origin, unavailableReason) {
  const {monitor, events, reference} = profile;
  const previousSide = monitor.getConfirmedSide();
  const previousRecovery = monitor.getRecoveryCount();
  const alert = monitor.update({context, reference, snapshot, monitoring: monitoring && !finished}, elapsed);
  const evidence = snapshot.support?.end_time_ms;
  if (previousSide && !monitor.getConfirmedSide()) {
    const newInternal = snapshot.value >= reference.lower && snapshot.value <= reference.upper &&
      evidence != null && evidence > profile.lastEventTime && evidence - profile.lastEventTime <= MAX_RR_INTERVAL_MS;
    const reason = finished ? 'fin de captura' : !monitoring ? unavailableReason :
      profile.previousContext !== context ? 'cambio de contexto' :
      previousRecovery === 2 && newInternal ? 'recuperación con tres estimaciones nuevas' :
        'cambio de lado, revisión o discontinuidad del soporte';
    const ending = {type:'fin', previousSide, elapsedMs:elapsed, reason, supportMs:evidence == null ? null : evidence-origin};
    if (reason.startsWith('recuperación')) {
      ending.recoveryEvidenceMs = [...profile.recoveryEvidence, evidence - origin];
      assert.equal(new Set(ending.recoveryEvidenceMs).size, 3);
      assert.ok(ending.recoveryEvidenceMs.slice(1).every((time, i) =>
        time-ending.recoveryEvidenceMs[i] >= MIN_PEAK_DISTANCE_MS));
    }
    events.push(ending);
  }
  if (alert) {
    events.push({type:alert.kind, side:alert.side, elapsedMs:elapsed, sourceTimeMs:snapshot.sourceTimeMs,
      supportMs:evidence-origin, initialEvidenceMs:alert.startedAtMs-origin, confirmedEvidenceMs:alert.confirmedAtMs-origin,
      estimatedLpm:round(alert.bpm)});
  }
  profile.previousContext = context;
  const recoveryCount = monitor.getRecoveryCount();
  if (recoveryCount === 0) profile.recoveryEvidence = [];
  if (recoveryCount > previousRecovery) profile.recoveryEvidence.push(evidence - origin);
  if (evidence != null) profile.lastEventTime = evidence;
}

function checkTrials(results, frames, origin, archive) {
  for (const { reference, events } of results) {
    let lastEmission = null;
    for (const event of events) {
      if (event.type === 'fin') { lastEmission = null; continue; }
      if (event.type === 'reminder') {
        assert.ok(lastEmission !== null && event.elapsedMs - lastEmission >= FC_ALERT_REMINDER_MS);
      } else {
        assert.ok(event.confirmedEvidenceMs - event.initialEvidenceMs >= FC_ALERT_MIN_DURATION_MS);
        const newTimes = new Set();
        for (const frame of frames) {
          if (frame.elapsedMs > event.elapsedMs) break;
          const time = frame.supportTimeMs;
          if (time == null || time-origin < event.initialEvidenceMs || time-origin > event.confirmedEvidenceMs ||
              !(event.side === 'high' ? frame.estimatedLpm > reference.upper : frame.estimatedLpm != null && frame.estimatedLpm < reference.lower)) continue;
          newTimes.add(time);
        }
        assert.ok(newTimes.size >= FC_ALERT_MIN_ESTIMATES);
      }
      lastEmission = event.elapsedMs;
    }
  }
  assert.equal(results[0].events.length, 0, archive + ': baseline replay regression');
  if (archive === 'session_020') {
    const find = (lower,upper) => results.find(r => r.reference.lower === lower && r.reference.upper === upper).events;
    assert.equal(find(45,125).length,0);
    for (const [lower,upper,side] of [[30,50,'high'],[120,145,'low']]) {
      assert.deepEqual(find(lower,upper).filter(e => e.type !== 'fin').map(e => [e.type,e.side]),
        [['initial',side],['reminder',side]]);
    }
    // Three maxima revised within ~40 ms must not recover the original warning.
    assert.ok(!find(30,60).some(e => e.recoveryEvidenceMs));
  }
  if (archive === 'session_021') {
    assert.ok(results[1].events.some(e => e.reason === 'Tramo sin muestras en la grabación'));
    assert.ok(results[2].events.some(e => e.recoveryEvidenceMs));
  }
  if (archive === 'session_022') {
    assert.ok(results[1].events.some(e => e.recoveryEvidenceMs));
  }
}

function addSpan(spans, startMs, endMs, reason) {
  if (endMs <= startMs) return;
  const last = spans.at(-1);
  if (last?.reason === reason && last.endMs === startMs) last.endMs = endMs;
  else spans.push({startMs,endMs,reason});
}

// Non-overlapping duration accounting: the entire gap between bounding samples is
// classified separately even when the screen has not yet had time to observe it.
function addFrameDuration(spans, startMs, endMs, reason, gaps) {
  let from = startMs;
  for (const gap of gaps) {
    if (from >= gap.endMs || endMs <= gap.startMs) continue;
    addSpan(spans, from, Math.min(gap.startMs,endMs), reason);
    from = Math.max(from, gap.startMs);
    const end = Math.min(endMs, gap.endMs);
    addSpan(spans, from, end, 'hueco entre muestras');
    from = end;
  }
  addSpan(spans, from, endMs, reason);
}

function replayCapture(capture) {
  const text = readFileSync(path.join(out,capture.filename),'utf8');
  const hash = createHash('sha256').update(text).digest('hex');
  assert.equal(hash,capture.sha256_csv);
  const parsed = parseEcgCsv(text);
  assert.equal(parsed.ignoredRows,0);
  const origin = parsed.samples[0].time_ms;
  parsed.samples.forEach((sample,i) => {
    assert.equal(sample.time_source,'recorded');
    assert.equal(parsed.timelineMs[i],sample.source_time_ms-origin);
  });
  const gaps = gapIntervals(parsed.samples);
  const ingestion = createEcgIngestion();
  ingestion.loadReplay(parsed,{sourceId:'local-csv-text:sha256:'+hash, artifactHash:hash});
  const trials = profiles(capture.archive);
  const spans = [], frames = [];
  let next = 0, context, input, snapshot, minBpm = Infinity, maxBpm = -Infinity;
  for (let elapsed = 0;; elapsed = Math.min(elapsed + frameMs,parsed.durationMs)) {
    const before = next;
    while (next < parsed.samples.length && parsed.timelineMs[next] <= elapsed) next++;
    if (before !== next) {
      ingestion.deliverReplayThrough(next,{visual:false});
      const observation = ingestion.observation.getState();
      const pulseEstimate = resolveObservationPulse(observation,{hasRaw:true,estimate:estimateExperimentalPulse});
      context = fcPresentationContext({mode:'replay',referenceProfile:false,observation,
        analyticalState:ingestion.getState(),pulseEstimate});
      input = {dataSourceMode:'replay',lastSample:observation.lastSample,pulseEstimate};
      snapshot = createFcSnapshot(input);
    }
    const cursor = {previewSample: parsed.samples[0], currentTimeMs: elapsed,
      lastSamplePositionMs: parsed.timelineMs[next - 1]};
    const replayGap = isFcReplayGap(cursor);
    const validity = resolveFcValidity({...input,replayGap},elapsed);
    const monitoring = Boolean(validity.valid && snapshot.support && input.pulseEstimate.availability?.state === 'available');
    const reason = monitoring ? 'disponible' : replayGap ? validity.reason :
      input.pulseEstimate.availability?.reason ?? validity.reason;
    const bpm = monitoring ? snapshot.value : null;
    const band = !monitoring ? reason : bpm < 60 ? 'por debajo' : bpm > 100 ? 'por encima' : 'dentro';
    if (monitoring) {minBpm=Math.min(minBpm,bpm); maxBpm=Math.max(maxBpm,bpm);}
    frames.push({elapsedMs:elapsed,sampleTimeMs:snapshot.sourceTimeMs,supportTimeMs:snapshot.support?.end_time_ms ?? null,
      estimatedLpm:bpm,status:band});
    const finished = elapsed === parsed.durationMs;
    for (const profile of trials) {
      updateProfile(profile,{context,snapshot,monitoring},elapsed,finished,origin,reason);
    }
    if (finished) break;
    addFrameDuration(spans, elapsed, Math.min(elapsed+frameMs,parsed.durationMs), band, gaps);
  }
  ingestion.finishReplay();
  ingestion.dispose();
  const durationsMs = {};
  for (const span of spans) durationsMs[span.reason]=(durationsMs[span.reason]??0)+span.endMs-span.startMs;
  assert.equal(Object.values(durationsMs).reduce((a,b)=>a+b,0),parsed.durationMs);
  writeJson('frames_'+capture.archive.slice(-3)+'.json',frames);
  const results = trials.map(({reference,events}) => ({reference,events}));
  checkTrials(results,frames,origin,capture.archive);
  return {file:capture.filename,csvSha256:hash,originMs:origin,durationMs:parsed.durationMs,gaps,
    durationsMs,availableMs:['dentro','por encima','por debajo'].reduce((a,k)=>a+(durationsMs[k]??0),0),
    minEstimatedLpm:round(minBpm),maxEstimatedLpm:round(maxBpm),spans,profiles:results,
    sampleQualityAudit:auditLowRate(parsed.samples)};
}

const results = [];
for (const capture of manifest.captures) {
  const result = replayCapture(capture);
  results.push(result);
  console.log(capture.archive, result.availableMs, result.profiles.map(p=>p.events.filter(e=>e.type!=='fin').length));
}
assert.deepEqual(sourceHashes(), hashesAtStart, 'Audit inputs changed during playback');
writeJson('auditoria-fc-replay.json', {
  method:'Replay CSV e ingesta originales. Reloj de entrega determinista a 1× cada 20 ms. Tiempo relativo al primer sello del archivo. Emisiones son decisiones del monitor, no sonido físico. Mientras se muestrean los estados, se contabilizan aparte los huecos exactos de origen. Para la guarda reciente y el análisis de 45–55 lpm se evalúa adicionalmente el detector en cada muestra original.',
  captureOrder:manifest.captures.map(c=>c.filename), frameMs, sourceHashes:hashesAtStart, results
});
