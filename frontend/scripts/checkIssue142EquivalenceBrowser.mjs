/** Same App + HTTP + Python FCN, manufactured weights and signals only.
 * Requires an isolated backend with a dedicated artificial campaign directory.
 * Positive replies are observed, never fabricated. Final negative test injects
 * malformed scores and verifies both visible abstention and durable STOP. */
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
const args = Object.fromEntries(process.argv.slice(2).map(x => x.replace(/^--/, '').split('=')));
const ui = args.ui || 'http://127.0.0.1:5182', api = args.api || 'http://127.0.0.1:4112';
const cdp = args.cdp || 'http://127.0.0.1:9452', output = args.output || '/tmp/issue142-equivalence-browser';
for (const url of [ui, api, cdp]) assert.ok(['127.0.0.1', 'localhost'].includes(new URL(url).hostname));
const capabilities = await (await fetch(`${api}/api/inference/capabilities`)).json();
assert.equal(capabilities.isolated, true); assert.equal(capabilities.models.find(x => x.kind === 'real').authorized, false);
await fs.mkdir(output, { recursive: true });
const tabs = await (await fetch(`${cdp}/json`)).json();
const ws = new WebSocket(tabs.find(x => x.type === 'page').webSocketDebuggerUrl);
await new Promise(resolve => ws.addEventListener('open', resolve, { once: true }));
let id = 0, corruptNext = false;
const pending = new Map(), events = [], checks = [], proofs = [];
ws.addEventListener('message', async ({ data }) => {
  const message = JSON.parse(data);
  if (message.id) { const item = pending.get(message.id); pending.delete(message.id);
    if (message.error) item?.reject(message.error); else item?.resolve(message.result); }
  else {
    events.push(message);
    if (message.method === 'Page.javascriptDialogOpening') await send('Page.handleJavaScriptDialog', { accept: true });
    if (message.method === 'Fetch.requestPaused') {
      const p = message.params;
      if (corruptNext && p.request.method === 'POST' && p.responseStatusCode === 200) {
        corruptNext = false;
        const raw = await send('Fetch.getResponseBody', { requestId: p.requestId });
        const body = JSON.parse(raw.base64Encoded ? Buffer.from(raw.body, 'base64').toString() : raw.body);
        body.result.scores = [2, -1]; // Explicit negative transport fixture.
        await send('Fetch.fulfillRequest', { requestId: p.requestId, responseCode: 200,
          responseHeaders: [{ name: 'Content-Type', value: 'application/json' }, { name: 'Access-Control-Allow-Origin', value: new URL(ui).origin }],
          body: Buffer.from(JSON.stringify(body)).toString('base64') });
      } else await send('Fetch.continueRequest', { requestId: p.requestId });
    }
  }
});
const send = (method, params = {}) => new Promise((resolve, reject) => {
  const next = ++id; pending.set(next, { resolve, reject }); ws.send(JSON.stringify({ id: next, method, params }));
});
async function evaluate(expression) {
  const result = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true, userGesture: true });
  if (result.exceptionDetails) throw new Error(JSON.stringify(result.exceptionDetails));
  return result.result.value;
}
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
async function waitFor(expression, timeout = 30000) {
  const end = Date.now() + timeout;
  while (Date.now() < end) { if (await evaluate(`Boolean(${expression})`)) return; await delay(100); }
  throw new Error(`Timeout: ${expression}\n${await evaluate('document.body.innerText.slice(-2500)')}`);
}
async function click(label) {
  const point = await evaluate(`(() => {const b=[...document.querySelectorAll('button')].find(e=>e.textContent.trim()===${JSON.stringify(label)}&&e.getClientRects().length);if(!b||b.disabled)throw Error('Unavailable button: '+${JSON.stringify(label)});b.scrollIntoView({block:'center'});const r=b.getBoundingClientRect();return{x:r.x+r.width/2,y:r.y+r.height/2};})()`);
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', button: 'left', clickCount: 1, ...point });
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', button: 'left', clickCount: 1, ...point }); await delay(120);
}
const status = async () => (await fetch(`${api}/api/inference/equivalence/status`)).json();
const startPlayback = async () => click(await evaluate("[...document.querySelectorAll('button')].find(e=>['Reproducir','Reanudar'].includes(e.textContent.trim())&&!e.disabled&&e.getClientRects().length).textContent.trim()"));
const screenshot = async name => { const shot = await send('Page.captureScreenshot', { format: 'png' });
  await fs.writeFile(path.join(output, `${name}.png`), Buffer.from(shot.data, 'base64')); };
const check = async (name, run) => { await run(); checks.push({ name, result: 'PASS' }); console.log(`PASS ${name}`); };
try {
  await send('Page.enable'); await send('Runtime.enable'); await send('Network.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
  await send('Page.navigate', { url: ui });
  await waitFor("document.querySelector('.inference-service-state')?.innerText.includes('Servicio de análisis disponible')");
  await check('startup_does_not_load_or_forward_and_real_model_remains_blocked', async () => {
    const initial = await status(); assert.equal(initial.activated, false);
    await click('Replay'); await click('MIT-BIH');
    await evaluate("document.querySelector('.inference-configuration').open=true");
    assert.equal(await evaluate("[...document.querySelectorAll('button')].find(e=>e.textContent==='Preparar comparación real autorizada').disabled"), true);
  });
  await check('visible_preparation_and_explicit_load_are_separate', async () => {
    await click('Preparar comparación artificial');
    await waitFor("document.querySelector('.inference-comparison-controls')?.innerText.includes('Datos y pesos fabricados')");
    let current = await status(); assert.equal(current.model.loaded, false); assert.equal(current.campaign.forwards_reserved, 0);
    await waitFor("[...document.querySelectorAll('button')].some(e=>e.textContent==='Cargar modelo de comparación'&&!e.disabled)");
    await click('Cargar modelo de comparación');
    await waitFor("[...document.querySelectorAll('button')].some(e=>e.textContent==='Ejecutar vía offline'&&!e.disabled)");
    current = await status(); assert.equal(current.model.loaded, true); assert.equal(current.campaign.forwards_reserved, 0);
  });
  await check('offline_is_four_independent_operations_and_no_complete_pairs', async () => {
    await click('Ejecutar vía offline');
    await waitFor("document.querySelector('.inference-comparison-controls')?.innerText.includes('Operaciones consumidas: 4/8')");
    const current = await status(); assert.equal(current.campaign.completed_pairs, 0); assert.equal(current.campaign.status, 'PENDING');
  });
  for (const record of ['100', '203']) await check(`app_consumer_web_${record}_two_aligned_intervals`, async () => {
    await click(`Cargar caso ${record} de comparación`);
    assert.equal((await status()).campaign.forwards_reserved, record === '100' ? 4 : 6, 'Loading alone does not forward');
    await click('2×'); await startPlayback();
    await waitFor("/finalizado|fin del fragmento/i.test(document.querySelector('.replay-source-status')?.textContent)", 16000);
    await waitFor("document.querySelectorAll('.interval-result').length===2");
    const current = await status(); assert.equal(current.campaign.forwards_reserved, record === '100' ? 6 : 8);
    assert.ok(current.campaign.pairs.filter(p => p.binding.record_id === record).every(p => p.status === 'PASS'));
    const responses = events.filter(e => e.method === 'Network.responseReceived' && e.params.response.url.endsWith('/api/inference/windows') && e.params.response.status === 200);
    for (const response of responses.slice(-2)) {
      const body = JSON.parse((await send('Network.getResponseBody', { requestId: response.params.requestId })).body);
      assert.equal(body.result.result_kind, 'artificial_fcn'); assert.equal(body.result.execution_evidence.reused, false);
      assert.match(body.binding.source_ref, new RegExp(`/${record}$`));
      proofs.push({ binding: body.binding, evidence: body.result.execution_evidence });
    }
    await screenshot(`artificial-${record}-aligned`);
  });
  await check('all_four_pairs_exact_and_seek_reuses_without_new_budget', async () => {
    const current = await status(); assert.equal(current.campaign.status, 'COMPLETED');
    assert.equal(current.campaign.completed_pairs, 4); assert.equal(current.campaign.forwards_reserved, 8);
    assert.ok(current.campaign.pairs.every(p => p.atol === 0 && p.rtol === 0 && p.max_logits_difference === 0 && p.max_scores_difference === 0));
    await click('Reiniciar'); await startPlayback();
    await waitFor("/finalizado|fin del fragmento/i.test(document.querySelector('.replay-source-status')?.textContent)", 16000);
    assert.equal((await status()).campaign.forwards_reserved, 8);
    const responses = events.filter(e => e.method === 'Network.responseReceived' && e.params.response.url.endsWith('/api/inference/windows') && e.params.response.status === 200);
    const body = JSON.parse((await send('Network.getResponseBody', { requestId: responses.at(-1).params.requestId })).body);
    assert.equal(body.result.execution_evidence.reused, true);
  });
  await check('directo_hides_retained_reference_metadata_and_does_not_forward', async () => {
    await click('Directo'); await click('Información técnica');
    const text = await evaluate("document.querySelector('.technical-dialog').innerText");
    assert.doesNotMatch(text, /Soporte visible|Contexto causal auxiliar|Lectura acotada/);
    await evaluate("document.querySelector('.technical-dialog').close()");
    assert.equal((await status()).campaign.forwards_reserved, 8);
    await click('Replay');
  });
  await check('negative_corrupt_scores_visible_unavailable_and_durable_STOP', async () => {
    await evaluate("document.querySelector('.inference-configuration').open=true");
    await send('Fetch.enable', { patterns: [{ urlPattern: `${api}/api/inference/windows`, requestStage: 'Response' }] });
    corruptNext = true;
    await click('Reiniciar'); await startPlayback();
    await waitFor("document.querySelector('.inference-comparison-controls')?.innerText.includes('Comparación detenida')", 16000);
    const stopped = await status(); assert.equal(stopped.campaign.status, 'STOPPED'); assert.equal(stopped.campaign.forwards_reserved, 8);
    assert.match(await evaluate("document.querySelector('.inference-panel').innerText"), /Sin clasificación/);
    assert.match(await evaluate("document.querySelector('.inference-panel').innerText"), /Respuesta descartada/);
    await screenshot('negative-response-stop'); await send('Fetch.disable');
  });
  const exceptions = events.filter(e => e.method === 'Runtime.exceptionThrown');
  assert.equal(exceptions.length, 0, JSON.stringify(exceptions));
  await fs.writeFile(path.join(output, 'equivalence-browser.json'), JSON.stringify({ checks, proofs, final: await status(),
    scope: 'artificial-only; no genuine FCN/ECG/CUDA; final malformed response explicitly injected', exceptions }, null, 2));
  console.log(`PASS ${checks.length} browser checks`);
} catch (error) {
  await screenshot('failure').catch(() => {}); throw error;
} finally { ws.close(); }
