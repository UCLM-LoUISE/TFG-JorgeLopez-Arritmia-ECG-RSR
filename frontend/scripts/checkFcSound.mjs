// Optional local integration evidence. These four file aliases
// select separate recordings even when the embedded device identifiers match.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';

export async function checkFcSound({ evaluate, until, click, cmd, fixture, view, theme, check, shot, pause, delay, root, output }) {
  const folder = process.env.FC_SOUND_CAPTURE_DIR || path.join(root, 'private/avisos-fc-reales');
  const group = process.env.FC_SOUND_CASE || 'all';
  const ids = ['020', '021', '019', '022'];
  assert.ok(['all', 'controls', 'recovery', 'continuity', 'live-archive', 'defaults', ...ids].includes(group), 'Unknown FC_SOUND_CASE');
  const status = '.fc-sound-status';
  const toggle = '.fc-sound-toggle';
  const element = selector => 'document.querySelector(' + JSON.stringify(selector) + ')';
  const cueCount = () => evaluate('window.fcProbe.cues.length');

  // Keep the real audio nodes, envelopes and browser clock. Record scheduling;
  // the host speaker and the listener are outside this test.
  await evaluate(`(() => {
    const text = s => document.querySelector(s)?.textContent.trim() || '';
    const probe = window.fcProbe = { cues: [], changes: [], activations: [], label: '', tracking: false };
    probe.position = () => text('.replay-timeline > span');
    const audio = window.AudioContext;
    window.AudioContext = new Proxy(audio, { construct(target, args, type) {
      probe.activations.push(navigator.userActivation.isActive);
      return Reflect.construct(target, args, type);
    }});
    const changes = new WeakMap();
    const setValue = AudioParam.prototype.setValueAtTime;
    AudioParam.prototype.setValueAtTime = function(value, at) {
      const result = setValue.call(this, value, at);
      if (!changes.has(this)) changes.set(this, []);
      changes.get(this).push({ value, at });
      return result;
    };
    const start = OscillatorNode.prototype.start;
    OscillatorNode.prototype.start = function(...args) {
      const result = start.apply(this, args);
      probe.cues.push({ wallMs: performance.now(), elapsed: probe.position(), context: this.context.state,
        notes: changes.get(this.frequency) || [], label: probe.label });
      return result;
    };
    let previous;
    setInterval(() => {
      if (!probe.tracking) { previous = null; return; }
      const latest = text('.fc-latest strong'), state = text('.fc-state'), alert = text('.fc-sound-status');
      const key = JSON.stringify([latest,state,alert,probe.label]);
      if (key === previous) return;
      previous = key;
      probe.changes.push({ elapsed: probe.position(), wallMs: performance.now(), latest, state, alert });
    }, 50);
  })()`);
  const switchAudio = async on => {
    const label = on ? 'Activar sonido' : 'Desactivar sonido';
    await until(`${element(toggle)}?.textContent.trim() === ${JSON.stringify(label)}`);
    await evaluate(`${element(toggle)}.focus()`);
    const key = { key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13 };
    await cmd('Input.dispatchKeyEvent', { ...key, type: 'keyDown', text: '\r', unmodifiedText: '\r' });
    await cmd('Input.dispatchKeyEvent', { ...key, type: 'keyUp' });
    await until(`${element(toggle)}?.textContent.trim() !== ${JSON.stringify(label)}`);
  };
  const load = async id => {
    const name = 'session_' + id + '.csv';
    const file = path.resolve(folder, name);
    const bytes = readFileSync(file);
    const { root: document } = await cmd('DOM.getDocument');
    const { nodeId } = await cmd('DOM.querySelector', { nodeId: document.nodeId, selector: 'input[type=file]' });
    await cmd('DOM.setFileInputFiles', { nodeId, files: [file] });
    await until(`document.body.innerText.includes(${JSON.stringify(name)}) && document.body.innerText.includes('Captura preparada')`);
    assert.equal(await evaluate(`${element(toggle)}?.textContent.trim()`), 'Activar sonido');
    assert.equal(await evaluate(`${element('.fc-reference-bar strong')}?.textContent`), '60–100 lpm');
    return { name, sha256: createHash('sha256').update(bytes).digest('hex') };
  };
  const setRange = async (low, high) => {
    await click('Ajustar rango');
    for (const [name, value] of [['lower', low], ['upper', high]]) {
      const input = element(`.fc-reference-dialog[open] input[name=${name}]`);
      await evaluate(`(() => { const input=${input}; input.focus(); input.select(); })()`);
      await cmd('Input.insertText', { text: String(value) });
    }
    await click('Guardar');
    await until(`${element('.fc-reference-bar strong')}?.textContent === '${low}–${high} lpm'`);
  };
  const startTrace = async tag => {
    await evaluate(`Object.assign(window.fcProbe, { label:${JSON.stringify(tag)}, changes: [], tracking:true })`);
    return cueCount();
  };
  const saveTrace = async (tag, base, source, range) => {
    const data = await evaluate(`(() => { window.fcProbe.tracking=false; return { changes:window.fcProbe.changes, cues:window.fcProbe.cues.slice(${base}) }; })()`);
    for (const cue of data.cues) {
      assert.equal(cue.context, 'running');
      assert.equal(cue.notes.length, 2);
      assert.ok(cue.notes[1].at > cue.notes[0].at);
    }
    const result = { ...source, range, ...data };
    writeFileSync(path.join(output, tag + '.json'), JSON.stringify(result, null, 2));
    return result;
  };
  const startPlayback = async () => {
    await evaluate(`(() => { const b=[...document.querySelectorAll('button')].find(b=>['Reanudar','Reproducir'].includes(b.textContent.trim())); if(!b) throw Error('Missing Replay control'); b.click(); })()`);
  };
  const finish = async () => {
    const limit = Date.now() + 200000;
    while (Date.now() < limit) {
      if (await evaluate("document.querySelector('.fc-context')?.textContent.includes('Reproducción finalizada')")) return;
      await delay(300);
    }
    throw Error('Replay did not reach the end of the original recording');
  };
  const playCase = async (id, range, name, during) => {
    const source = await load(id);
    if (range[0] !== 60 || range[1] !== 100) await setRange(...range);
    await click('1×');
    const base = await startTrace(name);
    await switchAudio(true);
    assert.equal(await cueCount(), base);
    await startPlayback();
    if (during) await during(base);
    await finish();
    const trace = await saveTrace(name, base, source, range);
    assert.ok(trace.changes.some(row => Number.isFinite(parseFloat(row.latest))), 'Expected an available estimate');
    check(name, { ...source, range, cues: trace.cues, traceFile: name + '.json' });
    return trace;
  };
  if (group === 'live-archive' || group === 'all') {
    const raw = readFileSync(path.join(root,'ml/data/real/raw/subject_001/session_020/captura_mqtt_original.txt'));
    const batches = raw.toString().trim().split('\n').map(line => JSON.parse(line));
    const origin = batches[0].samples[0].time_ms;
    await setRange(30, 50);
    const first = await startTrace('directo-archivo-020');
    await switchAudio(true);
    const start = performance.now();
    for (const batch of batches) {
      const elapsed = batch.samples.at(-1).time_ms - origin;
      await delay(Math.max(0, start + elapsed - performance.now()));
      fixture.archivedBatch(batch);
    }
    await until(`${element('.fc-state')}.textContent.includes('reciente')`);
    const trace = await saveTrace('directo-archivo-020', first,
      { name:'session_020/captura_mqtt_original.txt', sha256:createHash('sha256').update(raw).digest('hex') }, [30, 50]);
    assert.equal(trace.cues.length, 2);
    assert.ok(trace.cues[1].wallMs - trace.cues[0].wallMs >= 15000);
    assert.equal(await evaluate(`${element(status)}.textContent`), 'Aviso fuera de rango');
    check('Directo: local re-delivery of 020 original batches, one initial cue, one reminder and expiry after delivery stops',
      { path:'archived MQTT JSON → local test WebSocket → live frontend', batchCount:batches.length, cues:trace.cues });
  }
  await click('Replay');
  if (group === 'defaults' || group === 'all' || ids.includes(group)) {
    for (const id of ids.filter(id => group === 'all' || group === 'defaults' || group === id)) {
      const trace = await playCase(id, [60, 100], 'default-' + id);
      assert.equal(trace.cues.length, 0, `Se esperaba silencio con el rango 60–100 lpm en la captura ${id}`);
      if (id === '021') assert.ok(trace.changes.some(row => row.state.includes('sin muestras en la grabación')),
        'The recording clock must withdraw FC inside the original gaps');
    }
  }
  if (group === 'controls' || group === 'all') {
    const normal = await playCase('020', [45, 125], 'control-dentro');
    assert.equal(normal.cues.length, 0);
    for (const [name, range] of [['alto', [30, 50]], ['bajo', [120, 145]]]) {
      const trace = await playCase('020', range, 'control-' + name, async base => {
        await until('window.fcProbe.cues.length > ' + base);
        await until(`${element(status)}?.textContent.includes('${name === 'alto' ? 'por encima' : 'por debajo'}')`);
        if (name === 'alto') for (const palette of ['light', 'dark']) {
          await theme(palette);
          for (const layout of ['monitor', 'focus', 'review']) {
            await view(layout);
            assert.equal(await evaluate(`document.querySelectorAll('${toggle}').length`), 1);
            assert.equal(await evaluate(`${element(toggle)}.textContent.trim()`), 'Desactivar sonido');
            assert.match(await evaluate(`${element(status)}.textContent`), /por encima/);
          }
          await shot('aviso-fc-' + palette);
        }
      });
      assert.equal(trace.cues.length, 2);
      assert.ok(trace.cues[1].wallMs - trace.cues[0].wallMs >= 15000);
    }
    await view('monitor');
    // Exercise replay transport and edits during a confirmed excursion.
    await load('020');
    await click('2×');
    await setRange(30, 50);
    const base = await startTrace('controles-transporte');
    await switchAudio(true);
    await startPlayback();
    await until('window.fcProbe.cues.length > ' + base);
    const changedAt = await evaluate('performance.now()');
    await setRange(120, 145);
    await delay(1200);
    assert.equal(await cueCount(), base + 1);
    await until('window.fcProbe.cues.length > ' + (base + 1));
    assert.ok(await evaluate('window.fcProbe.cues.at(-1).wallMs') - changedAt >= 2500);
    await pause();
    await until(`!${element(status)}.textContent.includes('por debajo')`);
    await click('0.5×');
    await click('Retroceder 5 segundos');
    await startPlayback();
    await delay(2500);
    assert.equal(await cueCount(), base + 2);
    await click('2×');
    await until('window.fcProbe.cues.length > ' + (base + 2));
    await switchAudio(false);
    const mutedAt = await cueCount();
    await finish();
    assert.equal(await cueCount(), mutedAt);
    await saveTrace('controles-transporte', base, { name:'session_020.csv' }, [[30,50],[120,145]]);
    check('Changing limits, pausing, seeking, changing speed and muting discard or retain evidence as appropriate');
    await load('019');
    await switchAudio(true);
    await load('022');
    check('A different source with the same original device, session and subject starts muted at 60–100');
    await click('MIT-BIH');
    await until('!' + element(toggle));
    await click('Capturas / CSV');
  }
  if (group === 'all' || group === 'recovery') {
    const recovery = await playCase('022', [30, 71], 'recuperacion-natural');
    assert.ok(recovery.cues.length >= 1);
    const confirming = recovery.changes.findIndex(row => row.alert.includes('vuelta al rango')
      && row.elapsed >= '00:49.0' && row.elapsed < '00:53.0');
    assert.ok(confirming >= 0, 'Observe the pending recovery in the original 022 passage');
    assert.ok(recovery.changes.slice(confirming + 1).some(row => row.elapsed < '00:53.5'
      && row.alert === 'Aviso de la grabación' && Number.isFinite(parseFloat(row.latest))),
    'Within-range availability and fixed limits after stable recovery');
  }
  if (group === 'continuity' || group === 'all') {
    const source = await load('021');
    await setRange(30, 50);
    await click('1×');
    const base = await startTrace('interrupciones-021');
    await switchAudio(true);
    await startPlayback();
    await until('window.fcProbe.cues.length > ' + base);
    await until(`${element('.fc-state')}.textContent.includes('sin muestras en la grabación')`);
    assert.equal(await evaluate(`${element(status)}.textContent`), 'Aviso de la grabación');
    assert.equal(await evaluate(`${element('.fc-latest strong')}.textContent`), '—');
    await until("window.fcProbe.position().startsWith('00:31.')");
    await pause();
    const gaps = await saveTrace('interrupciones-021', base, source, [30, 50]);
    assert.equal(gaps.cues.length, 1);
    check('Original discontinuities interrupt a confirmed high excursion on 021; no cue through 31 s', { cues:gaps.cues });

    const clockSource = await load('020');
    await setRange(120, 145);
    const clockBase = await startTrace('velocidad-recordatorio');
    await switchAudio(true);
    await startPlayback();
    await until('window.fcProbe.cues.length > ' + clockBase);
    await click('0.5×');
    await delay(6200);
    await click('2×');
    await finish();
    const clocks = await saveTrace('velocidad-recordatorio', clockBase, clockSource, [120, 145]);
    assert.equal(clocks.cues.length, 2);
    const delta = clocks.cues[1].wallMs - clocks.cues[0].wallMs;
    assert.ok(delta >= 15000);
    check('A running episode survives 1× → 0.5× → 2×; reminders use monotonic real time', { delta, cues:clocks.cues });
  }
  assert.ok((await evaluate('window.fcProbe.activations')).every(Boolean));
}
