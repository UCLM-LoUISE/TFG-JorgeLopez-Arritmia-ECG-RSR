/** Focused #142 UX checks against the ordinary product servers and real Chrome.
 * Requires ECG_ISOLATED_TEST=true. Positive responses use the real artificial
 * adapter/consumer/HTTP engine; only negative network failures are injected.
 * No real ECG, model, CUDA, reserved test or scientific authorization is used. */
import assert from 'node:assert/strict';
import { expandTechnicalSection, inspectTechnicalDialog } from './inspectTechnicalDialog.mjs';
import fs from 'node:fs/promises';
import path from 'node:path';

const args = Object.fromEntries(process.argv.slice(2).map(arg => arg.replace(/^--/, '').split('=')));
const ui = args.ui || 'http://127.0.0.1:5179';
const api = args.api || 'http://127.0.0.1:4109';
const cdp = args.cdp || 'http://127.0.0.1:9448';
const output = args.output || '/tmp/issue142-ux-review/ux-browser';
assert.equal((await (await fetch(`${api}/api/inference/capabilities`)).json()).isolated, true,
  'Refuse any backend that is not explicitly isolated from personal data');
await fs.mkdir(output, { recursive: true });
const tabs = await (await fetch(`${cdp}/json`)).json();
const ws = new WebSocket(tabs.find(tab => tab.type === 'page').webSocketDebuggerUrl);
await new Promise(resolve => ws.addEventListener('open', resolve, { once: true }));
let serial = 0;
const pending = new Map(), events = [], checks = [], measurements = [], limitations = [];
ws.addEventListener('message', ({ data }) => {
  const message = JSON.parse(data);
  if (message.id) {
    const waiter = pending.get(message.id); pending.delete(message.id);
    if (message.error) waiter?.reject(message.error); else waiter?.resolve(message.result);
  } else events.push(message);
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
const waitFor = async (expression, timeout = 15000) => {
  const until = Date.now() + timeout;
  while (Date.now() < until) { if (await evaluate(expression)) return; await delay(80); }
  throw new Error(`Timed out: ${expression}\n${await evaluate('document.body.innerText.slice(-1800)')}`);
};
const click = async label => {
  const point = await evaluate(`(() => {const element=[...document.querySelectorAll('button')].find(e=>e.textContent.trim()===${JSON.stringify(label)}&&e.getClientRects().length);if(!element||element.disabled)throw new Error('Button unavailable: '+${JSON.stringify(label)});element.scrollIntoView({block:'center',inline:'nearest'});const r=element.getBoundingClientRect();return{x:r.left+r.width/2,y:r.top+r.height/2};})()`);
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', button: 'left', clickCount: 1, ...point });
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', button: 'left', clickCount: 1, ...point });
  await delay(100);
};
const key = async (name, modifiers = 0) => {
  const code = { Escape: 27, Tab: 9, Enter: 13 }[name];
  await send('Input.dispatchKeyEvent', { type: 'keyDown', key: name, code: name, windowsVirtualKeyCode: code, modifiers });
  await send('Input.dispatchKeyEvent', { type: 'keyUp', key: name, code: name, windowsVirtualKeyCode: code, modifiers });
  await delay(60);
};
const choose = async (selector, value) => {
  if(selector==='[aria-label="Análisis seleccionado"]')await evaluate("document.querySelector('.inference-configuration').open=true");
  await evaluate(`(() => {const element=document.querySelector(${JSON.stringify(selector)});if(!element||element.disabled)throw new Error('Select unavailable');Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(element,${JSON.stringify(value)});element.dispatchEvent(new Event('change',{bubbles:true}));})()`);
  await delay(120);
};
const seek = async value => {
  await evaluate(`(() => {const element=document.querySelector('.replay-timeline input');Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(element,${JSON.stringify(String(value))});element.dispatchEvent(new Event('input',{bubbles:true}));element.dispatchEvent(new Event('change',{bubbles:true}));})()`);
  await delay(180);
};
const panel = async () => { await evaluate("document.querySelectorAll('.inference-history').forEach(e=>e.open=true)"); return evaluate("document.querySelector('.inference-panel').innerText"); };
const stateSnapshot = () => inspectTechnicalDialog(evaluate, waitFor, `({
  cursor: document.querySelector('.replay-timeline input')?.value,
  model: document.querySelector('[aria-label="Análisis seleccionado"]').value,
  generation: document.querySelector('[data-technical-field=generation] dd').dataset.technicalValue,
  windows: [...document.querySelectorAll('.interval-result')].map(e => [e.dataset.windowId, e.textContent])
})`);
const requestsSince = start => events.slice(start).filter(e => e.method === 'Network.requestWillBeSent').map(e => e.params.request);
const scientificRequests = requests => requests.filter(r => r.url.includes('/api/inference/windows') || /\/api\/replay\/examples\//.test(r.url) || /\/api\/replay\/development\/[^/]+$/.test(r.url) && !r.url.endsWith('/catalog'));
const screenshot = async name => {
  const data = await send('Page.captureScreenshot', { format: 'png' });
  await fs.writeFile(path.join(output, `${name}.png`), Buffer.from(data.data, 'base64'));
};
const dimensions = async (width, height) => {
  await send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: false }); await delay(140);
};
const check = async (name, run) => { await run(); checks.push({ name, result: 'PASS' }); console.log(`PASS ${name}`); };
const closeDialog = async selector => { await key('Escape'); await waitFor(`!document.querySelector(${JSON.stringify(selector)}).open`); };
const load = async id => {
  await click('Probar con datos de ejemplo');
  await waitFor(`document.querySelector('.example-selector select option[value="${id}"]')&&!document.querySelector('.example-selector select').disabled`);
  await choose('.example-selector select', id); await click('Cargar ejemplo');
  await waitFor("!document.querySelector('.examples-dialog').open");
  await waitFor("document.querySelector('.replay-source-status').innerText.includes('Preparado')");
};
const noJson = async selector => {
  const result = await evaluate(`(() => {const root=document.querySelector(${JSON.stringify(selector)});return{pres:root.querySelectorAll('pre').length,text:root.innerText};})()`);
  assert.equal(result.pres, 0); assert.doesNotMatch(result.text, /"(?:source_id|window_id|clock_id|approved|records)"\s*:|window:\[/);
};

// CSS foreground/background alpha compositing, using the nearest opaque surface.
// Gradients and element opacity are reported as unmeasured, never guessed.
const contrastFunction = `(() => {
  const rgba=value=>{const values=value.match(/[\\d.]+/g)?.map(Number);return values&&values.length>=3?[...values.slice(0,3),values[3]??1]:null;};
  const over=(front,back)=>{const a=front[3]+back[3]*(1-front[3]);return [0,1,2].map(i=>(front[i]*front[3]+back[i]*back[3]*(1-front[3]))/(a||1)).concat(a);};
  const background=element=>{const layers=[];for(let e=element;e;e=e.parentElement){const style=getComputedStyle(e),color=rgba(style.backgroundColor);if(style.backgroundImage!=='none'||Number(style.opacity)!==1||!color)return null;layers.push(color);if(color[3]>=1)break;}let result=[255,255,255,1];for(const layer of layers.reverse())result=over(layer,result);return result;};
  const lum=rgb=>rgb.slice(0,3).map(n=>{const v=n/255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4;}).reduce((sum,v,i)=>sum+v*[.2126,.7152,.0722][i],0);
  const ratio=(a,b)=>{const x=lum(a),y=lum(b);return(Math.max(x,y)+.05)/(Math.min(x,y)+.05);};
  return {rgba,over,background,ratio};
})()`;
const contrast = async (theme, view, selector) => {
  const data = await evaluate(`(() => {const c=${contrastFunction},rows=[];for(const e of document.querySelectorAll(${JSON.stringify(selector)})){const style=getComputedStyle(e),text=e.innerText?.trim(),rect=e.getBoundingClientRect();if(!text||!e.getClientRects().length||style.visibility==='hidden'||rect.height===0||e.disabled)continue;const bg=c.background(e),fg=c.rgba(style.color),large=parseFloat(style.fontSize)>=24||(parseFloat(style.fontSize)>=18.66&&parseFloat(style.fontWeight)>=700);rows.push({tag:e.tagName,text:text.slice(0,90),fontSize:style.fontSize,fontWeight:style.fontWeight,foreground:style.color,background:bg,ratio:bg&&fg?c.ratio(c.over(fg,bg),bg):null,threshold:large?3:4.5});}return rows;})()`);
  assert.ok(data.length > 0, `No contrast samples ${view}`);
  measurements.push({ type: 'text-contrast', theme, view, samples: data });
  const failures = data.filter(row => row.ratio !== null && row.ratio + .005 < row.threshold);
  assert.deepEqual(failures, [], `${theme}/${view} contrast: ${JSON.stringify(failures)}`);
  if (data.some(row => row.ratio === null)) limitations.push(`Unmeasured compositing with gradient/opacity in ${theme}/${view}; see samples.`);
};
const viewportCheck = async (theme, width, height, context) => {
  const result = await evaluate(`(() => {const visible=e=>e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden';const overflow=[...document.querySelectorAll('.inference-panel p,.inference-panel dt,.inference-panel dd,.inference-panel select,.replay-source-controls button,.examples-dialog[open] p,.examples-dialog[open] select,.examples-dialog[open] button,.technical-dialog[open] dt,.technical-dialog[open] dd,.dialog-header button')].filter(visible).filter(e=>e.scrollWidth>e.clientWidth+2).map(e=>({tag:e.tagName,text:e.innerText?.slice(0,70),width:e.clientWidth,scroll:e.scrollWidth}));const dialog=document.querySelector('dialog[open]');return{width:innerWidth,scroll:document.documentElement.scrollWidth,overflow,dialogScrolls:dialog?[dialog,...dialog.querySelectorAll('*')].filter(e=>['auto','scroll'].includes(getComputedStyle(e).overflowY)&&e.scrollHeight>e.clientHeight+1).map(e=>e.className):[],canvas:document.querySelector('canvas')?.getBoundingClientRect().toJSON()};})()`);
  measurements.push({ type: 'layout', theme, width, height, context, ...result });
  assert.ok(result.scroll <= result.width + 1, `${context}: page overflows ${result.scroll}/${result.width}`);
  assert.deepEqual(result.overflow, [], `${context}: text/control overflow ${JSON.stringify(result.overflow)}`);
  assert.ok(result.dialogScrolls.length <= 1, `${context}: nested scrolling ${result.dialogScrolls}`);
};

try {
  await send('Runtime.enable'); await send('Network.enable'); await send('Page.enable');
  await dimensions(1649, 928); await send('Page.navigate', { url: ui });
  await waitFor("document.querySelector('.inference-service-state')?.innerText.includes('Servicio de análisis disponible')");
  await check('direct_empty_has_device_instruction_and_no_raw_JSON', async () => {
    assert.match(await panel(), /Esperando señal del dispositivo/); assert.doesNotMatch(await panel(), /Reproduce una fuente/);
    await noJson('.inference-panel');
  });
  await click('Replay'); await click('MIT-BIH'); await load('reference-201'); await seek(100);
  await waitFor("document.querySelector('.inference-panel').textContent.includes('Resultado de prueba B')");
  await check('real_HTTP_fixture_results_reference_and_incomplete_tail_are_separate', async () => {
    const text = await panel(); assert.match(text, /N — etiqueta ficticia/); assert.match(text, /AFIB — etiqueta ficticia/);
    assert.match(text, /Salida del simulador/); assert.match(text, /Resultado de prueba [AB]/);
    assert.match(text, /Intervalo incompleto/); assert.match(text, /25,00 s/); assert.doesNotMatch(text, /Predicción: AFIB/);
    await noJson('.inference-panel');
    assert.ok(events.some(e=>e.method==='Network.responseReceived'&&e.params.response.url.endsWith('/api/inference/windows')&&e.params.response.status===200));
  });
  await check('refresh_catalog_preserves_selection_cursor_results_and_only_GETs_metadata', async () => {
    const before = await stateSnapshot();
    await click('Probar con datos de ejemplo'); await waitFor("!document.querySelector('.example-selector select').disabled");
    await choose('.example-selector select','reference-202'); const start=events.length;
    await click('Actualizar lista'); await waitFor("!document.querySelector('.example-selector select').disabled"); await delay(180);
    assert.equal(await evaluate("document.querySelector('.example-selector select').value"),'reference-202');
    await noJson('.examples-dialog'); await closeDialog('.examples-dialog');
    assert.deepEqual(await stateSnapshot(),before); assert.deepEqual(scientificRequests(requestsSince(start)),[]);
    assert.ok(requestsSince(start).some(r=>r.url.endsWith('/api/replay/examples')&&r.method==='GET'));
    assert.ok(requestsSince(start).some(r=>r.url.endsWith('/api/replay/development/catalog')&&r.method==='GET'));
  });
  await check('development_catalog_network_failure_does_not_disable_artificial_catalog', async () => {
    await send('Network.setBlockedURLs',{urls:[`${api}/api/replay/development/catalog`]});
    await click('Registros reales de desarrollo');
    await waitFor("document.querySelector('.example-real-details')?.textContent.includes('No se ha podido comprobar')");
    assert.match(await evaluate("document.querySelector('.example-real-details').innerText"),/No se ha podido comprobar/);
    await closeDialog('.examples-dialog');
    await click('Probar con datos de ejemplo');
    await waitFor("document.querySelector('.example-selector select') && !document.querySelector('.example-selector select').disabled");
    assert.equal(await evaluate("[...document.querySelectorAll('.examples-dialog button')].find(e=>e.textContent.trim()==='Cargar ejemplo').disabled"),false);
    await choose('.example-selector select','reference-201'); await click('Cargar ejemplo');
    await waitFor("!document.querySelector('.examples-dialog').open");
    await send('Network.setBlockedURLs',{urls:[]}); await seek(100);
    await waitFor("document.querySelector('.inference-panel').textContent.includes('Resultado de prueba B')");
  });
  await check('blocked_FCN_keeps_model_and_never_substitutes_simulator', async () => {
    await choose('[aria-label="Análisis seleccionado"]','fcn-wang-seed42');
    await load('reference-202'); assert.equal(await evaluate("document.querySelector('[aria-label=\"Análisis seleccionado\"]').value"),'fcn-wang-seed42');
    await seek(100); await waitFor("document.querySelectorAll('.interval-result').length===3");
    assert.match(await panel(),/modelo pendiente de habilitación/i); assert.doesNotMatch(await panel(),/Resultado de prueba [AB]|Salida del simulador/);
    await click('Usar simulador con este ejemplo'); await click('Reiniciar'); await seek(100);
    await waitFor("document.querySelector('.inference-panel').textContent.includes('Resultado de prueba B')");
    assert.equal(await evaluate("document.querySelector('[aria-label=\"Análisis seleccionado\"]').value"),'fixture-v1');
  });
  await check('structured_technical_copy_is_bounded_safe_and_does_not_reset_or_infer', async () => {
    const before=await stateSnapshot(),start=events.length;
    await click('Información técnica'); await waitFor("document.querySelector('.technical-dialog').open");
    await expandTechnicalSection(evaluate, '.inference-technical-details');
    await noJson('.technical-dialog');
    const fields=await evaluate("[...document.querySelectorAll('[data-technical-field]')].map(e=>({key:e.dataset.technicalField,value:e.querySelector('dd').dataset.technicalValue}))");
    for(const name of ['model_id','model_hash','source_fingerprint','epoch_fingerprint','clock_fingerprint','window_fingerprint','interval'])assert.ok(fields.some(row=>row.key===name&&row.value),name);
    await send('Browser.setPermission',{permission:{name:'clipboard-read'},setting:'granted',origin:new URL(ui).origin});
    await click('Copiar ficha técnica'); await waitFor("document.querySelector('.inference-technical-details').innerText.includes('Ficha copiada')");
    const copied=await evaluate('navigator.clipboard.readText()');
    assert.ok(copied.length<=4096); assert.match(copied,/^Ficha técnica de intervalos/);
    const allowed=new Set(fields.map(row=>row.key));
    for(const line of copied.split('\n').slice(1)){const colon=line.indexOf(':');assert.ok(allowed.has(line.slice(0,colon)),line);assert.ok(line.slice(colon+2).length<=120);}
    assert.doesNotMatch(copied,/(?:"X"|samples|source_ref|subject_id|device_id|password|authorization|\.env|\/home\/|window:\[)/i);
    await closeDialog('.technical-dialog'); assert.deepEqual(await stateSnapshot(),before);
    assert.deepEqual(scientificRequests(requestsSince(start)),[]); measurements.push({type:'clipboard',characters:copied.length,keys:copied.split('\n').slice(1).map(line=>line.split(':')[0])});
  });
  await check('keyboard_dialog_focus_Tab_ShiftTab_Escape_and_return', async () => {
    for(const [button,selector] of [['Probar con datos de ejemplo','.examples-dialog'],['Información técnica','.technical-dialog']]){
      await click(button); await waitFor(`document.querySelector('${selector}').open`);
      assert.equal(await evaluate(`document.querySelector('${selector}').contains(document.activeElement)`),true);
      for(let index=0;index<12;index++){await key('Tab',index>=6?8:0);assert.equal(await evaluate(`document.querySelector('${selector}').contains(document.activeElement)`),true);}
      await closeDialog(selector); assert.equal(await evaluate('document.activeElement.textContent.trim()'),button);
    }
  });
  await check('themes_screenshots_contrast_and_dialog_layout', async () => {
    for(const theme of ['dark','light']){
      const themeButton=theme==='dark'?'Modo oscuro':'Modo claro';
      if(await evaluate(`[...document.querySelectorAll('button')].some(e=>e.textContent.trim()===${JSON.stringify(themeButton)}&&e.getClientRects().length)`))await click(themeButton);
      await dimensions(1649,928); await click('Directo'); await screenshot(`after-live-${theme}`);
      await contrast(theme,'direct-empty','.inference-panel p,.inference-panel dt,.inference-panel dd,.inference-panel select,.inference-panel h2');
      await click('Replay'); await click('MIT-BIH'); await load('reference-201'); await seek(100);
      await waitFor("document.querySelector('.inference-panel').textContent.includes('Resultado de prueba B')");
      await evaluate("document.querySelector('.status-panel')?.scrollTo(0,0);window.scrollTo(0,0)");
      await screenshot(`after-simulator-${theme}`); await contrast(theme,'simulator','.inference-panel p,.inference-panel dt,.inference-panel dd,.inference-panel strong,.inference-panel select,.inference-panel button');
      await choose('[aria-label="Análisis seleccionado"]','fcn-wang-seed42'); await click('Reiniciar'); await seek(100);
      await waitFor("document.querySelectorAll('.interval-result').length===3"); await screenshot(`after-fcn-${theme}`);
      await contrast(theme,'fcn-blocked','.inference-panel p,.inference-panel dt,.inference-panel dd,.inference-panel select,.inference-panel button');
      await click('Usar simulador con este ejemplo'); await click('Reiniciar'); await seek(100);
      await waitFor("document.querySelector('.inference-panel').textContent.includes('Resultado de prueba B')");
      await click('Probar con datos de ejemplo'); await waitFor("!document.querySelector('.example-selector select').disabled");
      await screenshot(`after-catalog-${theme}`);
      await contrast(theme,'catalog','.examples-dialog[open] p,.examples-dialog[open] button,.examples-dialog[open] select,.examples-dialog[open] summary,.examples-dialog[open] h2');
      await viewportCheck(theme,1649,928,'catalog'); await closeDialog('.examples-dialog');
      await click('Registros reales de desarrollo'); await waitFor("document.querySelector('.example-real-details') && !document.querySelector('.example-real-details').textContent.includes('Consultando')");
      await screenshot(`after-development-catalog-${theme}`);
      await contrast(theme,'development-catalog','.examples-dialog[open] p,.examples-dialog[open] button,.examples-dialog[open] select,.examples-dialog[open] h2');
      await viewportCheck(theme,1649,928,'development-catalog'); await closeDialog('.examples-dialog');
      await click('Información técnica'); await waitFor("document.querySelector('.technical-dialog').open");
      await screenshot(`after-technical-${theme}`);
      await contrast(theme,'technical','.technical-dialog[open] p,.technical-dialog[open] dt,.technical-dialog[open] dd,.technical-dialog[open] button,.technical-dialog[open] h3');
      await viewportCheck(theme,1649,928,'technical'); await closeDialog('.technical-dialog');
      await click('Capturas / CSV'); await load('adc-clean'); await seek(100); await waitFor("document.querySelectorAll('.interval-result').length>=2");
      await screenshot(`after-adc-${theme}`); await contrast(theme,'adc','.inference-panel p,.inference-panel dt,.inference-panel dd,.inference-panel select');
      await click('MIT-BIH'); await seek(100); await waitFor("document.querySelector('.inference-panel').textContent.includes('Resultado de prueba B')");
    }
  });
  await check('responsive_text_controls_reflow_and_single_scroll', async () => {
    for(const theme of ['dark','light']){
      const label=theme==='dark'?'Modo oscuro':'Modo claro';
      if(await evaluate(`[...document.querySelectorAll('button')].some(e=>e.textContent.trim()===${JSON.stringify(label)}&&e.getClientRects().length)`))await click(label);
      for(const [width,height] of [[1920,1080],[1649,928],[1440,900],[1366,768],[820,720],[390,844],[320,844]]){
        await dimensions(width,height); await viewportCheck(theme,width,height,'work');
        for(const [button,selector] of [['Probar con datos de ejemplo','.examples-dialog'],['Información técnica','.technical-dialog']]){
          await click(button); await waitFor(`document.querySelector('${selector}').open`);
          await viewportCheck(theme,width,height,selector); await closeDialog(selector);
        }
        if(width===320||width===390)await screenshot(`after-reflow-${width}-${theme}`);
      }
    }
  });
  await check('focus_indicator_contrast_and_comfortable_controls', async () => {
    await dimensions(1366,768);
    for(const theme of ['dark','light']){
      const label=theme==='dark'?'Modo oscuro':'Modo claro';
      if(await evaluate(`[...document.querySelectorAll('button')].some(e=>e.textContent.trim()===${JSON.stringify(label)}&&e.getClientRects().length)`))await click(label);
      await click('Probar con datos de ejemplo'); await waitFor("!document.querySelector('.example-selector select').disabled");
      await key('Tab');
      const measured=await evaluate(`(() => {const c=${contrastFunction},e=document.activeElement,s=getComputedStyle(e),color=c.rgba(s.outlineColor),inside=c.background(e),outside=c.background(e.parentElement),rect=e.getBoundingClientRect();return{tag:e.tagName,outlineWidth:s.outlineWidth,outlineStyle:s.outlineStyle,color:s.outlineColor,insideRatio:inside&&color?c.ratio(c.over(color,inside),inside):null,outsideRatio:outside&&color?c.ratio(c.over(color,outside),outside):null,width:rect.width,height:rect.height,focusVisible:e.matches(':focus-visible')};})()`);
      measurements.push({type:'focus',theme,...measured});assert.equal(measured.focusVisible,true);assert.ok(parseFloat(measured.outlineWidth)>=2);assert.notEqual(measured.outlineStyle,'none');
      assert.ok(measured.insideRatio>=3&&measured.outsideRatio>=3,JSON.stringify(measured));assert.ok(measured.height>=44,JSON.stringify(measured));
      await closeDialog('.examples-dialog');
    }
  });
  await check('fullscreen_roundtrip_preserves_results', async () => {
    await dimensions(1649,928); const before=await stateSnapshot(),start=events.length;
    await click('Pantalla completa'); await waitFor('Boolean(document.fullscreenElement)');
    await screenshot('after-fullscreen'); await viewportCheck('light',1649,928,'fullscreen');
    await click('Salir de pantalla completa'); await waitFor('!document.fullscreenElement');
    assert.deepEqual(await stateSnapshot(),before);assert.deepEqual(scientificRequests(requestsSince(start)),[]);
  });
  await check('200_percent_layout_magnification_approximation_and_320_reflow', async () => {
    // CDP pageScaleFactor is pinch zoom, not desktop browser zoom. Instead use
    // an explicit CSS-zoom approximation for layout at 200%; do not certify
    // actual Chrome menu zoom. Independent 320 CSS px checks are above.
    await dimensions(1649,928);await evaluate("document.documentElement.style.zoom='2'");await delay(200);
    await viewportCheck('light',1649,928,'CSS zoom 200% approximation');await screenshot('after-css-zoom-200');
    await click('Información técnica');await waitFor("document.querySelector('.technical-dialog').open");
    await viewportCheck('light',1649,928,'technical CSS zoom 200% approximation');await closeDialog('.technical-dialog');
    await evaluate("document.documentElement.style.zoom=''");
    limitations.push('200% magnification used CSS zoom=2 as a layout approximation, not the native Chrome menu zoom. Native 200% zoom remains manual review.');
  });
  const exceptions=events.filter(event=>event.method==='Runtime.exceptionThrown');assert.deepEqual(exceptions,[]);
  limitations.push('Computed CSS contrast samples and keyboard scenarios are not a WCAG certification or a representative-user usability study. Native select popups and screen-reader speech were not measured.');
  await fs.writeFile(path.join(output,'ux-browser-results.json'),JSON.stringify({version:await send('Browser.getVersion'),ui,api,fixtureOnly:true,checks,measurements,limitations,exceptions},null,2));
  console.log(`${checks.length} UX scenarios PASS; evidence ${output}`);
} catch(error) {
  await screenshot('ux-failure');await fs.writeFile(path.join(output,'ux-browser-failure.json'),JSON.stringify({error:String(error),checks,measurements,limitations},null,2));throw error;
} finally {
  await send('Network.setBlockedURLs',{urls:[]});await send('Fetch.disable');await evaluate("document.documentElement.style.zoom=''").catch(()=>{});ws.close();
}
