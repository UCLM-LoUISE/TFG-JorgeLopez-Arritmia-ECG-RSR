/** Chrome E2E, artificial CPU only. Start the ordinary servers with
 * ECG_ISOLATED_TEST=true; never point this runner at the author's live backend.
 * No external test framework or clinical files required. */
import assert from 'node:assert/strict';
import { inspectTechnicalDialog } from './inspectTechnicalDialog.mjs';
import fs from 'node:fs/promises';
import path from 'node:path';
import { createHash } from 'node:crypto';
const args = Object.fromEntries(process.argv.slice(2).map(arg => arg.replace(/^--/, '').split('=')));
const ui = args.ui || 'http://127.0.0.1:5173';
const api = args.api || 'http://127.0.0.1:4000';
const cdp = args.cdp || 'http://127.0.0.1:9448';
const output = args.output || '/tmp/issue142-browser';
const caps = await (await fetch(`${api}/api/inference/capabilities`)).json();
assert.equal(caps.isolated, true, 'Requires explicitly isolated SAME application backend');
await fs.mkdir(output, { recursive: true });
const tabs = await (await fetch(`${cdp}/json`)).json();
const ws = new WebSocket(tabs.find(tab => tab.type === 'page').webSocketDebuggerUrl);
await new Promise(resolve => ws.addEventListener('open', resolve, { once: true }));
let serial = 0; const pending = new Map(), events = [], checks = [], observations = [];
ws.addEventListener('message', ({ data }) => {
  const message = JSON.parse(data);
  if (message.id) {
    const item = pending.get(message.id); pending.delete(message.id);
    if (message.error) item?.reject(message.error);
    else item?.resolve(message.result);
  } else events.push(message);
});
const send = (method, params = {}) => new Promise((resolve, reject) => {
  const id = ++serial; pending.set(id, { resolve, reject }); ws.send(JSON.stringify({ id, method, params }));
});
const evaluate = async expression => {
  const result = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
  if (result.exceptionDetails) throw new Error(JSON.stringify(result.exceptionDetails));
  return result.result.value;
};
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
const waitFor = async (expression, timeout = 10000) => {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) { if (await evaluate(expression)) return; await delay(100); }
  throw new Error(`Timed out: ${expression}\n${await evaluate('document.body.innerText.slice(-2200)')}`);
};
const click = async label => { await evaluate(`(() => { const b = [...document.querySelectorAll('button')].find(x => x.textContent.trim() === ${JSON.stringify(label)} && x.getClientRects().length); if (!b || b.disabled) throw new Error('Button unavailable: '+${JSON.stringify(label)}); b.click(); })()`); await delay(80); };
const choose = async (selector, value) => {
  if(selector==='[aria-label="Análisis seleccionado"]')await evaluate("document.querySelector('.inference-configuration').open=true"); await evaluate(`(() => {const element=document.querySelector(${JSON.stringify(selector)}); Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(element,${JSON.stringify(value)}); element.dispatchEvent(new Event('change',{bubbles:true}));})()`); await delay(100); };
const seek = async value => { await evaluate(`(() => {const element=document.querySelector('.replay-timeline input'); Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(element,${JSON.stringify(String(value))}); element.dispatchEvent(new Event('input',{bubbles:true})); element.dispatchEvent(new Event('change',{bubbles:true}));})()`); await delay(180); };
const panel = async () => { await evaluate("document.querySelectorAll('.inference-history').forEach(e=>e.open=true)"); return evaluate("document.querySelector('.inference-panel').innerText"); };
const load = async id => {
  await click('Probar con datos de ejemplo'); await waitFor(`document.querySelector('.example-selector select option[value="${id}"]') && !document.querySelector('.example-selector select').disabled`);
  await choose('.example-selector select', id); await click('Cargar ejemplo');
  await waitFor("!document.querySelector('.examples-dialog').open", 15000);
  await waitFor("document.querySelector('.replay-source-status')?.innerText.includes('Preparado')");
};
const screenshot = async name => { const shot = await send('Page.captureScreenshot', { format: 'png' }); await fs.writeFile(path.join(output, `${name}.png`), Buffer.from(shot.data, 'base64')); };
const check = async (name, run) => { await run(); checks.push({ name, result: 'PASS' }); console.log(`PASS ${name}`); };
const dimensions = async (width, height) => { await send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: false }); await delay(160); };
try {
  await send('Runtime.enable'); await send('Network.enable'); await dimensions(1649, 928);
  await send('Page.navigate', { url: ui }); await waitFor("document.querySelector('.inference-service-state')?.innerText.includes('Servicio de análisis disponible')");
  await check('same_application_capabilities_and_isolation', async () => {
    assert.equal(await evaluate('document.title'), 'ECG Research Monitor');
    assert.equal((await (await fetch(`${api}/api/captures`)).json()).isolated, true);
    const catalog = await (await fetch(`${api}/api/replay/development/catalog`)).json();
    assert.equal(catalog.authorized, false);
  });
  await check('reference_visible_controls_adapter_consumer_http_result', async () => {
    await click('Replay'); await click('MIT-BIH'); await load('reference-201');
    await click('2×'); await click('Reproducir');
    await waitFor("document.querySelector('.inference-panel').textContent.includes('Resultado de prueba A')", 12000);
    await click('Pausar');
    const text = await panel(); assert.match(text, /0,00–10,00 s/); assert.match(text, /Referencia de prueba\nN — etiqueta ficticia/);
    assert.match(text, /Salida del simulador\nResultado de prueba A/);
    assert.ok(events.some(e => e.method === 'Network.responseReceived' && e.params.response.url.endsWith('/api/inference/windows') && e.params.response.status === 200));
  });
  await check('pause_speeds_no_hidden_advance', async () => {
    const before = await evaluate("document.querySelector('.replay-timeline').innerText"); await delay(500);
    assert.equal(await evaluate("document.querySelector('.replay-timeline').innerText"), before);
    for (const speed of ['0.5×', '1×', '2×']) await click(speed);
    assert.equal(await evaluate("document.querySelector('.replay-timeline').innerText"), before);
  });
  await check('playing_seek_skip_pause_restart_and_EOF_follow_new_anchor', async () => {
    const cursor = () => evaluate("Number(document.querySelector('.replay-timeline input').value) * 250");
    const within = (value, expected, tolerance = 450) => assert.ok(value >= expected - 50 && value <= expected + tolerance, `${value} around ${expected}`);
    await click('1×'); await seek(48); await click('Reanudar');
    within(await cursor(), 12000);
    await seek(20); within(await cursor(), 5000);
    assert.equal(await evaluate("document.querySelectorAll('.interval-result').length"), 0);
    await seek(72); within(await cursor(), 18000);
    await waitFor("document.querySelectorAll('.interval-result').length === 1");
    let before = await cursor();
    await evaluate("document.querySelector('[aria-label=\"Retroceder 5 segundos\"]').click()"); await delay(120);
    within(await cursor(), before - 5000);
    before = await cursor();
    await evaluate("document.querySelector('[aria-label=\"Avanzar 5 segundos\"]').click()"); await delay(120);
    within(await cursor(), before + 5000);
    await click('Pausar'); const paused = await cursor(); await delay(150); assert.equal(await cursor(), paused);
    await click('Reanudar'); await delay(150); assert.ok(await cursor() > paused);
    await click('2×'); await seek(99.96); await waitFor("document.querySelector('.replay-source-status').innerText.includes('Finalizado')");
    assert.equal(await cursor(), 25000);
    await click('Reiniciar'); assert.equal(await cursor(), 0);
    assert.equal(await evaluate("document.querySelectorAll('.interval-result').length"), 0);
  });
  await check('active_Replay_preserves_playing_paused_EOF_results_and_generation', async () => {
    const generation = () => evaluate("[...document.querySelectorAll('.inference-technical-grid > div')].find(e=>e.querySelector('dt').textContent==='Generación').querySelector('dd').textContent");
    await click('1×'); await seek(48); await click('Reanudar');
    await waitFor("document.querySelectorAll('.interval-result').length === 1");
    let before = await generation(), text = await panel();
    await click('Replay'); assert.equal(await generation(), before); assert.equal(await panel(), text);
    assert.ok(await evaluate("Boolean(document.querySelector('[aria-label=\"Pausar reproducción\"]'))"));
    await click('Pausar'); before = await generation(); text = await panel();
    const time = await evaluate("document.querySelector('.replay-timeline').innerText");
    await click('Replay'); assert.equal(await generation(), before); assert.equal(await panel(), text);
    assert.equal(await evaluate("document.querySelector('.replay-timeline').innerText"), time);
    await seek(100); await waitFor("document.querySelectorAll('.interval-result').length === 3");
    before = await generation(); text = await panel(); await click('Replay');
    assert.equal(await generation(), before); assert.equal(await panel(), text);
    assert.match(await evaluate("document.querySelector('.replay-source-status').innerText"), /Finalizado/);
  });
  await check('active_mode_preserves_pending_HTTP_and_real_mode_change_invalidates', async () => {
    await click('Reiniciar');
    await send('Fetch.enable', { patterns: [{ urlPattern: `${api}/api/inference/windows`, requestStage: 'Response' }] });
    const start = events.length; await seek(50);
    let held; const deadline = Date.now() + 8000;
    while (!held && Date.now() < deadline) { held = events.slice(start).find(e=>e.method === 'Fetch.requestPaused'); if (!held) await delay(50); }
    assert.ok(held, 'Hold actual HTTP response for the unchanged mode');
    const before = await evaluate("document.querySelector('.inference-technical-grid').textContent");
    await click('Replay'); assert.equal(await evaluate("document.querySelector('.inference-technical-grid').textContent"), before);
    await send('Fetch.continueRequest', { requestId: held.params.requestId }); await send('Fetch.disable');
    await waitFor("document.querySelector('.inference-panel').textContent.includes('Resultado de prueba A')");
    const replayGeneration = await evaluate("document.querySelector('.inference-technical-grid').textContent");
    await click('Directo'); assert.equal(await evaluate("document.querySelectorAll('.interval-result').length"), 0);
    const live = await evaluate("document.querySelector('.inference-technical-grid').textContent"); assert.notEqual(live, replayGeneration);
    await click('Directo'); assert.equal(await evaluate("document.querySelector('.inference-technical-grid').textContent"), live);
    await click('Replay'); await waitFor("document.querySelector('.inference-panel').textContent.includes('Resultado de prueba A')");
  });
  await check('seek_eof_tail_and_restart', async () => {
    await seek(100); await waitFor("document.querySelectorAll('.interval-result').length === 3");
    const text = await panel(); assert.match(text, /Resultado de prueba B/); assert.match(text, /Intervalo incompleto/); assert.match(text, /20,00–30,00 s/);
    await screenshot('reference-dark-1649');
    await click('Reiniciar'); assert.equal(await evaluate("document.querySelectorAll('.interval-result').length"), 0);
    await seek(80); await waitFor("document.querySelectorAll('.interval-result').length === 2");
    await seek(45); await waitFor("document.querySelectorAll('.interval-result').length === 1");
  });
  await check('independent_reference_clock_and_model_gate', async () => {
    await load('reference-202'); await seek(100); await waitFor("document.querySelectorAll('.interval-result').length === 3");
    const metadata = await inspectTechnicalDialog(evaluate, waitFor, "document.querySelector('[data-technical-field=source_fingerprint] dd')?.dataset.technicalValue");
    const responses = events.filter(e => e.method === 'Network.responseReceived' && e.params.response.url.endsWith('/api/inference/windows'));
    const body = await send('Network.getResponseBody', {requestId:responses.at(-1).params.requestId});
    const original = JSON.parse(body.body).binding.source_ref;
    assert.match(original, /reference-v1\/202/);
    assert.equal(metadata, 'sha256:' + createHash('sha256').update(original).digest('hex'), 'structured fingerprint preserves complete original 202 source identity');
    await choose('[aria-label="Análisis seleccionado"]', 'fcn-wang-seed42');
    await seek(50); await waitFor("document.querySelector('.inference-panel').textContent.includes('modelo pendiente de habilitación') && document.querySelectorAll('.interval-result').length > 0");
    assert.doesNotMatch(await panel(), /Resultado de prueba [AB]/);
    await choose('[aria-label="Análisis seleccionado"]', 'fixture-v1'); await seek(100);
    await waitFor("document.querySelector('.inference-panel').textContent.includes('Resultado de prueba A')");
  });
  await check('adc_csv_example_no_reference_profile_abstention', async () => {
    await click('Capturas / CSV'); await load('adc-clean'); await seek(100);
    await waitFor("document.querySelectorAll('.interval-result').length >= 2");
    assert.match(await panel(), /Sin anotación de referencia/); assert.match(await panel(), /Clasificación no habilitada/); assert.doesNotMatch(await panel(), /Resultado de prueba [AB]/);
    assert.match(await evaluate("document.querySelector('.signal-context').innerText"), /ADC crudo/);
    await screenshot('adc-dark-1649');
  });
  await check('source_switch_both_directions_and_live_roundtrip', async () => {
    await click('MIT-BIH'); await waitFor("document.querySelector('.inference-panel').textContent.includes('Resultado de prueba A')");
    assert.doesNotMatch(await panel(), /Fuente pendiente de autorización/);
    await click('Capturas / CSV'); await waitFor("document.querySelectorAll('.interval-result').length >= 2");
    assert.doesNotMatch(await panel(), /Fuente pendiente de autorización/);
    const time = await evaluate("document.querySelector('.replay-timeline').innerText");
    await click('Directo'); await delay(300); await click('Replay'); await waitFor("document.querySelectorAll('.interval-result').length >= 2");
    assert.equal(await evaluate("document.querySelector('.replay-timeline').innerText"), time);
  });
  await check('gap_missing_clock_and_EOF_states', async () => {
    await load('adc-gap'); await seek(100); await waitFor("document.querySelector('.inference-panel').textContent.includes('faltan datos')");
    await load('adc-no-clock'); await seek(100); await waitFor("document.querySelector('.inference-panel').textContent.includes('No se puede verificar el tiempo original')");
    assert.doesNotMatch(await panel(), /Resultado de prueba [AB]/);
  });
  await check('invalid_csv_no_false_success_then_valid_recovery', async () => {
    await evaluate(`(() => {const transfer=new DataTransfer();transfer.items.add(new File(['bad_not_csv'],'invalid-artificial.csv',{type:'text/csv'}));const input=document.querySelector('input[type=file]');input.files=transfer.files;input.dispatchEvent(new Event('change',{bubbles:true}));})()`);
    await waitFor("document.querySelector('.replay-error')?.innerText.includes('value')");
    assert.doesNotMatch(await evaluate('document.body.innerText'), /Captura cargada correctamente|Captura preparada/);
    await load('adc-clean'); assert.match(await evaluate('document.body.innerText'), /Captura preparada/);
  });
  await check('network_failure_recovery_keeps_visual_replay', async () => {
    await send('Network.setBlockedURLs', { urls: [`${api}/api/inference/*`] });
    await seek(100); await waitFor("document.querySelector('.inference-service-state').innerText.includes('No se puede conectar')");
    assert.match(await evaluate("document.querySelector('.replay-source-status').innerText"), /Finalizado/);
    await send('Network.setBlockedURLs', { urls: [] }); await click('Reintentar conexión');
    await waitFor("document.querySelector('.inference-service-state').innerText.includes('Servicio de análisis disponible')");
    await seek(50); await waitFor("document.querySelectorAll('.interval-result').length >= 1");
  });
  await click('MIT-BIH'); await load('reference-201'); await seek(100);
  await waitFor("document.querySelector('.inference-panel').textContent.includes('Resultado de prueba A')");
  await check('late_response_after_source_change_is_discarded', async () => {
    await click('Reiniciar');
    const start = events.length;
    await send('Fetch.enable', { patterns: [{ urlPattern: `${api}/api/inference/windows`, requestStage: 'Response' }] });
    await seek(50);
    const deadline = Date.now() + 8000;
    let paused;
    while (!paused && Date.now() < deadline) { paused = events.slice(start).find(e => e.method === 'Fetch.requestPaused'); if (!paused) await delay(70); }
    assert.ok(paused, 'Real HTTP response must be held, never replaced by canned payload');
    await click('Capturas / CSV');
    try { await send('Fetch.continueRequest', { requestId: paused.params.requestId }); } catch { /* source reset may have cancelled transport */ }
    await send('Fetch.disable'); await delay(250);
    assert.doesNotMatch(await panel(), /Resultado de prueba [AB]/);
    await click('MIT-BIH'); await seek(100); await waitFor("document.querySelector('.inference-panel').textContent.includes('Resultado de prueba A')");
  });
  await check('cancelled_CSV_load_does_not_revive_after_mode_switch', async () => {
    await click('Capturas / CSV');
    await evaluate(`(() => {const transfer=new DataTransfer();const file=new File(['value,time_ms\\n510,0\\n511,5'],'cancelled-artificial.csv',{type:'text/csv'});file.text=()=>new Promise(resolve=>{window.__issue142ResolveCsv=resolve});transfer.items.add(file);const input=document.querySelector('input[type=file]');input.files=transfer.files;input.dispatchEvent(new Event('change',{bubbles:true}));})()`);
    await waitFor("document.querySelector('.replay-source-status')?.innerText.includes('Validando') || document.body.innerText.includes('Leyendo captura CSV')");
    await click('Directo');
    await evaluate(`window.__issue142ResolveCsv('value,time_ms\\n510,0\\n511,5')`);await delay(150);await click('Replay');
    assert.doesNotMatch(await evaluate('document.body.innerText'), /Captura preparada|Captura cargada correctamente/);
    await click('MIT-BIH'); await seek(100);await waitFor("document.querySelector('.inference-panel').textContent.includes('Resultado de prueba A')");
  });
  await check('visual_controls_do_not_change_results', async () => {
    const before = await panel();
    for (const win of ['5 s', '8 s', '10 s', '20 s']) await evaluate(`[...document.querySelectorAll('.window-group button')].find(x=>x.textContent.trim()===${JSON.stringify(win)}).click()`);
    await choose('[aria-label="Escala vertical del trazado"]', 'full'); await click('Cuadrícula');
    assert.equal(await panel(), before); await click('Cuadrícula'); await choose('[aria-label="Escala vertical del trazado"]', 'auto');
  });
  await check('responsive_themes_and_single_dialog_scroll', async () => {
    for (const theme of ['dark','light']) {
      if (theme === 'light') await click('Modo claro');
      for (const [width,height] of [[1920,1080],[1649,928],[1440,900],[1366,768],[820,720],[390,844],[320,844]]) {
        await dimensions(width,height);
        const layout = await evaluate(`({width:innerWidth,scroll:document.documentElement.scrollWidth,header:document.querySelector('.app-header').getBoundingClientRect().right,canvas:document.querySelector('canvas').getBoundingClientRect().height})`);
        assert.ok(layout.scroll <= layout.width + 1, JSON.stringify(layout)); assert.ok(layout.header <= width + 1); assert.ok(layout.canvas >= 100);
        const overlaps = await evaluate(`(() => {
          const errors = [];
          for (const selector of ['.replay-transport', '.replay-timeline', '.transport-buttons']) {
            const parent = document.querySelector(selector), box = parent.getBoundingClientRect();
            const children = [...parent.children].map(child => child.getBoundingClientRect());
            children.forEach((rect, index) => {
              if (rect.left < box.left - 1 || rect.right > box.right + 1) errors.push(selector + ': overflow');
              children.slice(index + 1).forEach(other => {
                if (Math.min(rect.right, other.right) - Math.max(rect.left, other.left) > 1 &&
                    Math.min(rect.bottom, other.bottom) - Math.max(rect.top, other.top) > 1) errors.push(selector + ': overlap');
              });
            });
          }
          return errors;
        })()`);
        assert.deepEqual(overlaps, [], JSON.stringify({width,height,overlaps}));
        observations.push({theme,width,height,...layout}); await screenshot(`reference-${theme}-${width}`);
      }
    }
    await dimensions(1366,768);
    for (const [button, selector] of [['Información técnica','.technical-dialog'],['Capturas','.capture-dialog']]) {
      await click(button); await waitFor(`document.querySelector('${selector}').open`);
      const scrolls = await evaluate(`[document.querySelector('${selector}'),...document.querySelector('${selector}').querySelectorAll('*')].filter(e=>['auto','scroll'].includes(getComputedStyle(e).overflowY)&&e.scrollHeight>e.clientHeight+1).map(e=>e.className)`);
      assert.ok(scrolls.length <= 1, JSON.stringify(scrolls));
      assert.equal(await evaluate(`document.querySelector('${selector}').contains(document.activeElement)`), true);
      await send('Input.dispatchKeyEvent',{type:'keyDown',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});await send('Input.dispatchKeyEvent',{type:'keyUp',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});
      await waitFor(`!document.querySelector('${selector}').open`);
    }
  });
  const exceptions=events.filter(e=>e.method==='Runtime.exceptionThrown');assert.deepEqual(exceptions,[]);
  const version=await send('Browser.getVersion');
  await fs.writeFile(path.join(output,'browser-results.json'),JSON.stringify({version,ui,api,fixtureOnly:true,checks,observations,exceptions},null,2));
  console.log(`${checks.length} browser cases PASS; evidence ${output}`);
} catch(error) {
  await screenshot('failure'); await fs.writeFile(path.join(output,'browser-failure.json'),JSON.stringify({error:String(error),checks,observations},null,2));
  throw error;
} finally { await send('Network.setBlockedURLs',{urls:[]}); await send('Fetch.disable'); ws.close(); }
