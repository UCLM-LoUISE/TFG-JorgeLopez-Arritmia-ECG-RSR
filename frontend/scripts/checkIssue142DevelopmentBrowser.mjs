/** Explicitly authorized #142 development READING browser review.
 * Refuses artificial isolation and ordinary personal-capture servers. The real
 * review profile disables MQTT and captures, enables only the private 100/203
 * read grant, and keeps FCN unavailable. Positive HTTP responses are untouched.
 * Negative injected responses are labelled. No loader or inference is called.
 */
import assert from 'node:assert/strict';
import { expandTechnicalSection } from './inspectTechnicalDialog.mjs';
import fs from 'node:fs/promises';
import path from 'node:path';
import { createHash, randomUUID } from 'node:crypto';
import { alignExpected } from '../src/lib/inferenceClient.js';
import { canonicalJson } from '../src/lib/analyticalIdentity.js';
const args = Object.fromEntries(process.argv.slice(2).map(arg => arg.replace(/^--/, '').split('=')));
const ui = args.ui || 'http://127.0.0.1:5180';
const api = args.api || 'http://127.0.0.1:4110';
const cdp = args.cdp || 'http://127.0.0.1:9449';
const output = path.resolve(args.output || `private/issue142/review-browser/${randomUUID()}`);
assert.ok(output.startsWith(path.resolve('private/issue142') + path.sep) || output.startsWith('/tmp/issue142-real-'), 'Evidence must stay in the private review roots');
for (const address of [ui, api, cdp]) assert.ok(['localhost', '127.0.0.1'].includes(new URL(address).hostname), 'Local review only');
const capabilities = await (await fetch(`${api}/api/inference/capabilities`)).json();
assert.equal(capabilities.replay_read_review, true); assert.equal(capabilities.isolated, false);
const fcn = capabilities.models.find(item => item.id === 'fcn-wang-seed42');
assert.equal(fcn.authorized, false); assert.equal(fcn.loaded, false); assert.equal(fcn.available, false);
const catalogue = await (await fetch(`${api}/api/replay/development/catalog`)).json();
assert.equal(catalogue.authorized, true);
assert.deepEqual(catalogue.records.map(({ record_id, split, start_tick, end_tick }) => ({ record_id, split, start_tick, end_tick })), [
  { record_id: '100', split: 'train', start_tick: 0, end_tick: 7200 },
  { record_id: '203', split: 'validation', start_tick: 0, end_tick: 7200 }
]);
assert.ok(Date.parse(catalogue.expires_at) > Date.now(), 'Read authority must still be current');
await fs.mkdir(output, { recursive: true, mode: 0o700 });
const tabs = await (await fetch(`${cdp}/json`)).json();
const ws = new WebSocket(tabs.find(tab => tab.type === 'page').webSocketDebuggerUrl);
await new Promise(resolve => ws.addEventListener('open', resolve, { once: true }));
let serial = 0, interception = null, held = null;
const pending = new Map(), events = [], checks = [], proofs = [], screenshots = [], layouts = [];
ws.addEventListener('message', ({ data }) => {
  const message = JSON.parse(data);
  if (message.id) {
    const callback = pending.get(message.id); pending.delete(message.id);
    if (message.error) callback?.reject(message.error); else callback?.resolve(message.result);
  } else {
    events.push(message);
    if (message.method === 'Fetch.requestPaused') {
      if (message.params.request.method !== 'POST') void send('Fetch.continueRequest', { requestId: message.params.requestId });
      else if (interception === 'invalid') void send('Fetch.fulfillRequest', { requestId: message.params.requestId,
        responseCode: 200, responseHeaders: [{ name: 'Content-Type', value: 'application/json' },
          { name: 'Access-Control-Allow-Origin', value: new URL(ui).origin }],
        body: Buffer.from(JSON.stringify({ kind: 'reference', fragments: [], negative_fixture: true })).toString('base64') });
      else if (interception === 'hold') held = message.params;
      else void send('Fetch.continueRequest', { requestId: message.params.requestId });
    }
  }
});
const send = (method, params = {}) => new Promise((resolve, reject) => {
  const id = ++serial; pending.set(id, { resolve, reject }); ws.send(JSON.stringify({ id, method, params }));
});
const evaluate = async expression => {
  const result = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true, userGesture: true });
  if (result.exceptionDetails) throw new Error(JSON.stringify(result.exceptionDetails));
  return result.result.value;
};
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
const waitFor = async (expression, timeout = 25000) => {
  const until = Date.now() + timeout;
  while (Date.now() < until) { if (await evaluate(`Boolean(${expression})`)) return; await delay(80); }
  throw new Error(`Timed out: ${expression}\n${await evaluate('document.body.innerText.slice(-1800)')}`);
};
const click = async label => {
  const point = await evaluate(`(() => {const e=[...document.querySelectorAll('button')].find(e=>e.textContent.trim()===${JSON.stringify(label)}&&e.getClientRects().length);if(!e||e.disabled)throw Error('Button unavailable: '+${JSON.stringify(label)});e.scrollIntoView({block:'center'});const r=e.getBoundingClientRect();return{x:r.x+r.width/2,y:r.y+r.height/2};})()`);
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', button: 'left', clickCount: 1, ...point });
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', button: 'left', clickCount: 1, ...point }); await delay(100);
};
const key = async name => { for (const type of ['keyDown', 'keyUp']) await send('Input.dispatchKeyEvent', {
  type, key: name, code: name, windowsVirtualKeyCode: { Escape: 27, Enter: 13, Tab: 9 }[name], ...(name === 'Enter' && type === 'keyDown' ? { text: '\r', unmodifiedText: '\r' } : {}) }); await delay(60); };
const choose = async (selector, value) => {
  await evaluate(`(() => {const e=document.querySelector(${JSON.stringify(selector)});Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(e,${JSON.stringify(value)});e.dispatchEvent(new Event('change',{bubbles:true}));})()`); await delay(80);
};
const seek = async percent => {
  await evaluate(`(() => {const e=document.querySelector('.replay-timeline input');Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,${JSON.stringify(String(percent))});e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}));})()`); await delay(180);
};
const screen = async name => {
  const data = await send('Page.captureScreenshot', { format: 'png' }), filename = `${name}.png`;
  const bytes = Buffer.from(data.data, 'base64'); await fs.writeFile(path.join(output, filename), bytes, { mode: 0o600 });
  screenshots.push({ filename, sha256: createHash('sha256').update(bytes).digest('hex') });
};
const check = async (name, action) => { await action(); checks.push({ name, result: 'PASS' }); console.log(`PASS ${name}`); };
const requestEvents = () => events.filter(event => event.method === 'Network.requestWillBeSent').map(event => event.params.request);
const noInference = () => {
  assert.equal(requestEvents().filter(request => request.url.includes('/api/inference/windows') && request.method === 'POST').length, 0);
  assert.equal(requestEvents().filter(request => /\/api\/inference\/.+load/.test(request.url)).length, 0);
};
const openRecord = async record => {
  await click('Registros reales de desarrollo');
  await waitFor(`document.querySelector('.examples-dialog[open] select option[value="${record === '100' ? 'train' : 'validation'}:${record}:0:7200"]')&&!document.querySelector('.examples-dialog[open] select').disabled`);
  await choose('.examples-dialog[open] select', `${record === '100' ? 'train' : 'validation'}:${record}:0:7200`);
};
const loadRecord = async record => {
  await openRecord(record); const mark = events.length; await click('Cargar registro');
  await waitFor("!document.querySelector('.examples-dialog').open&&document.querySelector('.replay-source-status')?.textContent.includes('Preparado')");
  const response = events.slice(mark).find(event => event.method === 'Network.responseReceived'
    && event.params.response.url === `${api}/api/replay/development/${record}`
    && events.some(request => request.method === 'Network.requestWillBeSent'
      && request.params.requestId === event.params.requestId && request.params.request.method === 'POST'));
  assert.equal(response?.params.response.status, 200, 'Untouched positive server response');
  const body = await send('Network.getResponseBody', { requestId: response.params.requestId });
  const payload = JSON.parse(body.base64Encoded ? Buffer.from(body.body, 'base64').toString() : body.body);
  assert.equal(payload.manifest.artificial, false); assert.equal(payload.fragments[0].signal.identity.record_id, record);
  return payload;
};
const selectModel = async id => {
  await evaluate("document.querySelector('.inference-configuration').open=true");
  await choose('[aria-label="Análisis seleccionado"]', id);
  await evaluate("document.querySelector('.inference-configuration').open=false");
};
// Observe the already-existing consumer used by the live App. The wrapper
// neither changes arguments nor replaces windows; the exact return is retained.
const observe = async () => {
  const count = await evaluate(`(() => {let fiber=document.querySelector('.research-monitor');const key=Object.keys(fiber).find(k=>k.startsWith('__reactFiber$'));fiber=fiber[key];while(fiber&&fiber.type?.name!=='App')fiber=fiber.return;if(!fiber)throw Error('Productive App fiber unavailable');let hook=fiber.memoizedState,found=0;window.__readReviewWindows=[];while(hook){const controller=hook.memoizedState?.current;if(controller?.advanceTo&&controller?.unload&&controller?.getConsumer){window.__readReviewController=controller;const consumer=controller.getConsumer();if(!consumer.__readReviewObserved){const ingest=consumer.ingest;consumer.ingest=function(...args){const output=ingest.apply(this,args);window.__readReviewWindows.push(...output.windows);return output;};consumer.__readReviewObserved=true;}found++;}hook=hook.next;}return found;})()`);
  assert.equal(count, 1);
};
const hash = value => createHash('sha256').update(canonicalJson(value)).digest('hex');
const assertWindows = async (record, payload) => {
  const observed = await evaluate('window.__readReviewWindows');
  assert.equal(observed.length, 2); assert.deepEqual(observed.map(w => [w.start_tick, w.end_tick, w.availability]), [[0, 3600, 'ready'], [3600, 7200, 'ready']]);
  const values = payload.fragments.flatMap(f => f.signal.samples.values), ticks = payload.fragments.flatMap(f => f.signal.samples.time_ticks), indices = payload.fragments.flatMap(f => f.signal.samples.source_indices);
  const windows = [];
  for (const w of observed) {
    const positions = ticks.flatMap((tick, i) => tick >= w.start_tick && tick < w.end_tick ? [i] : []);
    assert.deepEqual(w.X, positions.map(i => values[i])); assert.deepEqual(w.samples.time_ticks, positions.map(i => ticks[i])); assert.deepEqual(w.samples.source_indices, positions.map(i => indices[i]));
    assert.deepEqual(w.annotations, payload.annotations); assert.equal(w.channel.name, 'MLII'); assert.equal(w.channel.unit, 'mV');
    assert.equal(w.clock_id, payload.fragments[0].signal.timebase.clock_id); assert.equal(w.signal_epoch_id, payload.fragments[0].signal.signal_epoch_id);
    assert.equal(w.identity.record_id, record); assert.equal(w.X.length, 3600);
    windows.push({ start_tick: w.start_tick, end_tick: w.end_tick, window_id_sha256: hash(w.window_id),
      X_canonical_sha256: hash(w.X), ticks_canonical_sha256: hash(w.samples.time_ticks), indices_canonical_sha256: hash(w.samples.source_indices),
      source_ref: w.source_ref, clock_id: w.clock_id, signal_epoch_id: w.signal_epoch_id, expected: alignExpected(w, payload.annotations) });
  }
  const state = await evaluate('window.__readReviewController.getState()');
  assert.equal(state.loadedCount, 7200); assert.equal(state.playedCount, 7200); assert.equal(state.durationMs, 20000);
  assert.equal(state.analyticalState.total_samples_received, 7201); assert.equal(state.analyticalState.end_of_source, false);
  assert.equal(state.analyticalState.windows_emitted, 2); assert.equal(state.lastSample.time_ticks, 7199);
  const text = await evaluate("document.querySelector('.inference-panel').textContent");
  assert.match(text, /Fragmento autorizado finalizado/); assert.doesNotMatch(text, /Resultado de prueba [AB]|Intervalo final está incompleto/);
  assert.equal(await evaluate('document.querySelectorAll(".interval-result").length'), 2);
  proofs.push({ record, split: payload.manifest.split, windows, visible_samples: state.loadedCount,
    analytical_samples_with_context: state.analyticalState.total_samples_received, final_visual_tick: state.lastSample.time_ticks,
    source_end_tick: payload.fragments.at(-1).reader_state.source_end_tick, source_eof: false, forwards: 0 });
  noInference();
};
const layout = async (width, height, theme) => {
  await send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: false });
  const desired = theme === 'light' ? 'Modo claro' : 'Modo oscuro';
  if (await evaluate(`[...document.querySelectorAll('button')].some(e=>e.textContent.trim()===${JSON.stringify(desired)}&&e.getClientRects().length)`)) await click(desired);
  await delay(140);
  const metrics = await evaluate(`(() => {const dialog=document.querySelector('dialog[open]');return{width:innerWidth,scrollWidth:document.documentElement.scrollWidth,scrolls:dialog?[dialog,...dialog.querySelectorAll('*')].filter(e=>['auto','scroll'].includes(getComputedStyle(e).overflowY)&&e.scrollHeight>e.clientHeight+1).map(e=>e.className):[],canvas:document.querySelector('canvas')?.getBoundingClientRect().toJSON(),generalButtons:[...document.querySelectorAll('button')].filter(e=>e.textContent.trim()==='Información técnica'&&e.getClientRects().length).length};})()`);
  assert.ok(metrics.scrollWidth <= width + 1); assert.ok(metrics.scrolls.length <= 1); assert.equal(metrics.generalButtons, 1);
  layouts.push({ width, height, theme, ...metrics });
};
try {
  await send('Page.bringToFront'); await send('Runtime.enable'); await send('Network.enable', { maxTotalBufferSize: 12000000, maxResourceBufferSize: 4000000 }); await send('Page.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: 1649, height: 928, deviceScaleFactor: 1, mobile: false });
  await send('Page.navigate', { url: ui });
  await waitFor("document.querySelector('.inference-service-state')?.textContent.includes('Servicio de análisis disponible')");
  await check('principal_real_route_keyboard_access_and_grant_metadata', async () => {
    await click('Replay'); await click('MIT-BIH'); await observe();
    await evaluate("[...document.querySelectorAll('button')].find(e=>e.textContent.trim()==='Registros reales de desarrollo').focus()"); await key('Enter');
    await waitFor("document.querySelector('.examples-dialog').open&&document.querySelector('.examples-dialog select option[value=\"train:100:0:7200\"]')");
    const text = await evaluate("document.querySelector('.examples-dialog').innerText");
    assert.match(text, /Registros reales de desarrollo/); assert.match(text, /Fragmento autorizado: 0–20 s/); assert.match(text, /MLII · mV · 360 Hz/);
    assert.match(text, /Permiso de lectura hasta/); assert.doesNotMatch(text, /Cargar ejemplo/); await screen('real-catalogue-dark-1649');
    await key('Escape'); await waitFor("!document.querySelector('.examples-dialog').open");
  });
  await check('100_original_HTTP_to_actual_App_consumer_two_complete_windows_FCN_blocked_zero_forwards', async () => {
    await selectModel('fcn-wang-seed42'); const payload = await loadRecord('100'); await observe();
    await click('Reproducir'); await delay(300); await seek(100);
    await assertWindows('100', payload); await screen('record-100-fcn-blocked-dark-1649');
  });
  await check('203_switch_invalidates_100_context_real_annotations_remain_separate_even_with_simulator_selected', async () => {
    await selectModel('fixture-v1'); const payload = await loadRecord('203'); await observe();
    assert.equal(await evaluate('document.querySelectorAll(".interval-result").length'), 0);
    assert.equal(await evaluate(`document.querySelector('[aria-label="Análisis seleccionado"]').value`), 'fixture-v1');
    await seek(100); await assertWindows('203', payload);
    assert.equal(await evaluate("document.querySelectorAll('.pulse-metric').length"), 0);
    assert.match(await evaluate("document.querySelector('.real-source-notice').textContent"), /203.*validation/);
    await screen('record-203-reference-simulator-blocked-dark-1649');
  });
  await check('pause_seek_speeds_restart_keep_bounded_source_without_forwards', async () => {
    for (const speed of ['0.5×', '1×', '2×']) {
      await seek(25); await click(speed); await evaluate("document.querySelector('[aria-label=\"Iniciar reproducción\"]')?.click()");
      if (await evaluate("[...document.querySelectorAll('button')].some(e=>e.textContent.trim()==='Reanudar'&&e.getClientRects().length)")) await click('Reanudar');
      await delay(160); await click('Pausar');
      const time = await evaluate('window.__readReviewController.getState().currentTimeMs'); assert.ok(time >= 5000 && time < 8000);
    }
    await evaluate("document.querySelector('[aria-label=\"Avanzar 5 segundos\"]').click()"); await delay(80);
    await evaluate("document.querySelector('[aria-label=\"Retroceder 5 segundos\"]').click()"); await delay(80);
    await evaluate("document.querySelector('[aria-label=\"Reiniciar replay desde el principio\"]').click()"); await delay(80);
    assert.equal(await evaluate('window.__readReviewController.getState().currentTimeMs'), 0);
    await seek(100); noInference();
  });
  await check('responsive_themes_single_scroll_and_original_clock_metadata', async () => {
    for (const [width, height] of [[1649, 928], [1366, 768], [390, 844]]) for (const theme of ['dark', 'light']) {
      await layout(width, height, theme); await screen(`record-203-${theme}-${width}`);
      await click('Información técnica'); await waitFor("document.querySelector('.technical-dialog').open");
      await layout(width, height, theme);
      await expandTechnicalSection(evaluate, '#technical-buffer-title');
      const text = await evaluate("document.querySelector('.technical-dialog').innerText");
      assert.match(text, /Reloj analítico/); assert.match(text, /Época analítica/); assert.match(text, /Tick 7200/); assert.match(text, /no es EOF/);
      await screen(`technical-${theme}-${width}`); await key('Escape'); await waitFor("!document.querySelector('.technical-dialog').open");
    }
  });
  await check('negative_HTTP200_invalid_payload_has_error_no_success_no_artificial_fallback', async () => {
    await layout(1649, 928, 'dark'); interception = 'invalid';
    await send('Fetch.enable', { patterns: [{ urlPattern: `${api}/api/replay/development/100`, requestStage: 'Request' }] });
    await openRecord('100'); await click('Cargar registro');
    await waitFor("document.querySelector('.examples-dialog').innerText.includes('Referencia sin fragmentos contractuales')");
    assert.equal(await evaluate('window.__readReviewController.getState().loadedCount'), 0);
    assert.equal(await evaluate('document.querySelectorAll(".interval-result").length'), 0);
    await screen('negative-invalid-payload'); await key('Escape'); await send('Fetch.disable'); interception = null; noInference();
  });
  await check('negative_held_100_load_cancelled_before_positive_203_no_stale_result', async () => {
    interception = 'hold'; held = null;
    await send('Fetch.enable', { patterns: [{ urlPattern: `${api}/api/replay/development/100`, requestStage: 'Request' }] });
    await openRecord('100'); await click('Cargar registro');
    for (let i = 0; i < 30 && !held; i += 1) await delay(100);
    assert.ok(held); await key('Escape');
    const payload = await loadRecord('203'); await observe();
    try { await send('Fetch.fulfillRequest', { requestId: held.requestId, responseCode: 403,
      responseHeaders: [{ name: 'Content-Type', value: 'application/json' }, { name: 'Access-Control-Allow-Origin', value: new URL(ui).origin }],
      body: Buffer.from(JSON.stringify({ error: 'IDENTIFIED_OBSOLETE_NEGATIVE_FIXTURE', code: 'negative_fixture' })).toString('base64') }); } catch { /* browser already cancelled this obsolete transport */ }
    await send('Fetch.disable'); interception = null; await seek(100); await assertWindows('203', payload);
    assert.doesNotMatch(await evaluate('document.body.innerText'), /IDENTIFIED_OBSOLETE_NEGATIVE_FIXTURE/);
  });
  noInference();
  assert.equal(requestEvents().filter(request => /\/api\/captures/.test(request.url) && !request.url.endsWith('/api/captures')).length, 0);
  const current = await (await fetch(`${api}/api/inference/capabilities`)).json();
  assert.equal(current.models.find(model => model.id === 'fcn-wang-seed42').loaded, false);
  const evidence = { status: 'PASS', created_at: new Date().toISOString(), ui, api, cdp,
    review_profile: 'replay_read_review=true; isolated=false; MQTT/personal captures disabled', grant_expires_at: catalogue.expires_at,
    checks, proofs, layouts, screenshots, forwards_real: 0, post_inference_requests: 0, real_model_loaded: false,
    positive_response_interception: false, observation: 'Non-transforming wrapper around the actual App analytical consumer ingest method; exact output retained',
    limitations: ['Alternate ports 4110/5180; author manual review on 4000/5173 pending', 'Native browser zoom 200% not performed', 'Only authorized 0–20 s prefixes; not integral record navigation', 'Injected negative network responses are technical checks, not real data outcomes'],
    network: requestEvents().map(request => ({ method: request.method, path: new URL(request.url).pathname })).filter(request => request.path.startsWith('/api/')) };
  await fs.writeFile(path.join(output, 'development-browser.json'), JSON.stringify(evidence, null, 2), { mode: 0o600 });
  console.log(JSON.stringify({ status: 'PASS', checks: checks.length, output, real_forwards: 0, screenshots: screenshots.length }));
} catch (error) {
  try { await screen('failure'); } catch { /* retain original failure */ }
  await fs.writeFile(path.join(output, 'development-browser-failure.json'), JSON.stringify({ status: 'FAIL', checks, error: String(error.stack || error), proofs, screenshots }, null, 2), { mode: 0o600 });
  throw error;
} finally { ws.close(); }
