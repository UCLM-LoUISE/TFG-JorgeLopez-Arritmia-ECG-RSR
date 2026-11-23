/** Presentation hierarchy #142 browser checks against the ordinary product servers and real Chrome.
 * Requires ECG_ISOLATED_TEST=true. Positive responses use the real artificial
 * adapter/consumer/HTTP engine; only negative network failures are injected.
 * No real ECG, model, CUDA, reserved test or scientific authorization is used. */
import assert from 'node:assert/strict';
import { inspectTechnicalDialog } from './inspectTechnicalDialog.mjs';
import fs from 'node:fs/promises';
import path from 'node:path';

const args = Object.fromEntries(process.argv.slice(2).map(arg => arg.replace(/^--/, '').split('=')));
const ui = args.ui || 'http://127.0.0.1:5179';
const api = args.api || 'http://127.0.0.1:4109';
const cdp = args.cdp || 'http://127.0.0.1:9448';
const output = args.output || '/tmp/issue142-hierarchy-review/after';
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
  await evaluate(`(() => {const element=document.querySelector(${JSON.stringify(selector)});if(!element||element.disabled)throw new Error('Select unavailable');Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(element,${JSON.stringify(value)});element.dispatchEvent(new Event('change',{bubbles:true}));})()`);
  await delay(120);
};
const seek = async value => {
  await evaluate(`(() => {const element=document.querySelector('.replay-timeline input');Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(element,${JSON.stringify(String(value))});element.dispatchEvent(new Event('input',{bubbles:true}));element.dispatchEvent(new Event('change',{bubbles:true}));})()`);
  await delay(180);
};
const panel = () => evaluate("document.querySelector('.inference-panel').textContent");
const semanticSnapshot = () => inspectTechnicalDialog(evaluate, waitFor, `({
  cursor: document.querySelector('.replay-timeline input')?.value,
  model: document.querySelector('[aria-label="Análisis seleccionado"]').value,
  retained: document.querySelector('[data-technical-field=window_fingerprint] dd')?.dataset.technicalValue,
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
  if (!await evaluate('Boolean(document.querySelector("dialog[open]"))')) {
    const controls=await evaluate(`(() => {
      const visible=e=>e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden';
      const elements=[...document.querySelectorAll('.ecg-toolbar button,.ecg-toolbar select,.replay-workbench button,.replay-workbench .file-button,.replay-workbench input[type=range]')].filter(visible);
      const label=e=>e.getAttribute('aria-label')||e.textContent.trim();
      const clipped=[];
      for(const e of elements){
        const r=e.getBoundingClientRect();
        for(let a=e.parentElement;a&&a!==document.body&&a!==document.documentElement;a=a.parentElement){
          const s=getComputedStyle(a),b=a.getBoundingClientRect();
          const bounds={left:b.left+a.clientLeft,top:b.top+a.clientTop,right:b.left+a.clientLeft+a.clientWidth,bottom:b.top+a.clientTop+a.clientHeight};
          const x=['hidden','clip'].includes(s.overflowX)&&(r.left<bounds.left-1||r.right>bounds.right+1);
          const y=['hidden','clip'].includes(s.overflowY)&&(r.top<bounds.top-1||r.bottom>bounds.bottom+1);
          if(x||y)clipped.push({label:label(e),ancestor:a.className,axes:{x,y},rect:r.toJSON(),bounds});
        }
      }
      const overlaps=[];
      for(let i=0;i<elements.length;i++)for(let j=i+1;j<elements.length;j++){
        const a=elements[i],b=elements[j];if(a.contains(b)||b.contains(a))continue;
        const x=a.getBoundingClientRect(),y=b.getBoundingClientRect();
        const width=Math.min(x.right,y.right)-Math.max(x.left,y.left),height=Math.min(x.bottom,y.bottom)-Math.max(x.top,y.top);
        if(width>1&&height>1)overlaps.push({first:label(a),second:label(b),width,height});
      }
      return{count:elements.length,controls:elements.map(e=>({label:label(e),rect:e.getBoundingClientRect().toJSON()})),clipped,overlaps};
    })()`);
    measurements.push({type:'control-geometry',theme,width,height,context,...controls});
    assert.ok(controls.count>=8, `${context}: expected productive toolbar controls`);
    assert.deepEqual(controls.clipped,[],`${context}: clipped interactive controls ${JSON.stringify(controls.clipped)}`);
    assert.deepEqual(controls.overlaps,[],`${context}: overlapping controls ${JSON.stringify(controls.overlaps)}`);
  }
};

const toggle = async (selector, open) => {
  const current = await evaluate(`document.querySelector(${JSON.stringify(selector)})?.open`);
  if (current === undefined || current === open) return;
  const point = await evaluate(`(() => {const e=document.querySelector(${JSON.stringify(selector)}).querySelector('summary');e.scrollIntoView({block:'center'});const r=e.getBoundingClientRect();return{x:r.x+r.width/2,y:r.y+r.height/2};})()`);
  await send('Input.dispatchMouseEvent', {type:'mousePressed', button:'left',clickCount:1,...point});
  await send('Input.dispatchMouseEvent', {type:'mouseReleased', button:'left',clickCount:1,...point});
  await delay(60);
};
const selectModel = async value => {
  await toggle('.inference-configuration',true);
  await choose('[aria-label="Análisis seleccionado"]',value);
  await toggle('.inference-configuration',false);
};
const applyTheme = async theme => {
  const label=theme==='dark'?'Modo oscuro':'Modo claro';
  if(await evaluate(`[...document.querySelectorAll('button')].some(e=>e.textContent.trim()===${JSON.stringify(label)}&&e.getClientRects().length)`))await click(label);
};
const readPlot = async (theme,view,width,height) => {
  await evaluate('window.__hierarchyPlot=null');
  await delay(200);
  const data=await evaluate(`(() => {const rect=s=>document.querySelector(s)?.getBoundingClientRect().toJSON(),canvas=rect('canvas'),clip=window.__hierarchyPlot;return{canvas,plot:clip?{x:canvas.x+clip.x,y:canvas.y+clip.y,width:clip.width,height:clip.height,provenance:'productive canvas rect/clip observation'}:{x:canvas.x+(canvas.width<520?42:56),y:canvas.y+18,width:Math.max(80,canvas.width-(canvas.width<520?58:76)),height:Math.max(100,canvas.height-58),provenance:'current drawMonitor geometry from measured canvas and fixed margins; no new clip observation available'},sidebar:rect('.metrics-panel'),footer:rect('.replay-workbench'),pulse:rect('.pulse-metric'),inference:rect('.inference-panel'),viewport:{width:innerWidth,height:innerHeight}}})()`);
  measurements.push({type:'plot',theme,view,width,height,...data});
  await screenshot(`after-${view}-${theme}-${width}x${height}`);
};
const upload = async (name, csv) => {
  await evaluate(`(() => {const transfer=new DataTransfer();transfer.items.add(new File([${JSON.stringify(csv)}],${JSON.stringify(name)},{type:'text/csv'}));const input=document.querySelector('input[type=file]');input.files=transfer.files;input.dispatchEvent(new Event('change',{bubbles:true}));})()`);
};
const textSelectors='.pulse-metric h2,.pulse-metric p,.pulse-metric strong,.pulse-metric span,.paired-metrics dt,.paired-metrics dd,.paired-metrics strong,.paired-metrics span,.estimation-detail h2,.estimation-detail p,.estimation-detail summary,.inference-panel p,.inference-panel h2,.inference-panel h3,.inference-panel strong,.inference-panel summary,.inference-panel dt,.inference-panel dd,.inference-panel button,.replay-workbench button,.replay-workbench p,.replay-workbench summary,.replay-workbench strong,.signal-context span';

try {
  await send('Runtime.enable');await send('Network.enable');await send('Page.enable');
  await send('Page.addScriptToEvaluateOnNewDocument',{source:`(() => {
    const rect=CanvasRenderingContext2D.prototype.rect;
    CanvasRenderingContext2D.prototype.rect=function(x,y,width,height){if(this.canvas.classList.contains('ecg-canvas'))window.__hierarchyPlot={x,y,width,height};return rect.apply(this,arguments);};
    const text=CanvasRenderingContext2D.prototype.fillText;
    CanvasRenderingContext2D.prototype.fillText=function(value){if(this.canvas.classList.contains('ecg-canvas')){window.__hierarchyAxisTexts??=[];window.__hierarchyAxisTexts.push(String(value));if(window.__hierarchyAxisTexts.length>100)window.__hierarchyAxisTexts.shift();}return text.apply(this,arguments);};
    const Socket=window.WebSocket;window.__hierarchySockets=[];
    window.WebSocket=class extends Socket{constructor(...args){super(...args);window.__hierarchySockets.push(this);}};
  })()`});
  await dimensions(1649,928);await send('Page.navigate',{url:ui});
  await waitFor("document.querySelector('.inference-service-state')?.textContent.includes('Servicio de análisis disponible')");
  await check('live_empty_pulse_first_in_DOM_and_screen_without_redundant_HUD',async()=>{
    await noJson('.inference-panel');
    const result=await evaluate(`(() => {const p=document.querySelector('.pulse-metric'),r=document.querySelector('.paired-metrics'),d=document.querySelector('.estimation-detail'),i=document.querySelector('.inference-panel');return{order:[p,r,d].every((e,n,a)=>n===0||Boolean(a[n-1].compareDocumentPosition(e)&Node.DOCUMENT_POSITION_FOLLOWING))&&Boolean(d.compareDocumentPosition(i)&Node.DOCUMENT_POSITION_FOLLOWING),pulse:p.getBoundingClientRect().top,inference:i.getBoundingClientRect().top,detailOpen:document.querySelector('.peak-details').open,pulseText:p.innerText,hud:document.querySelector('.monitor-hud')?.innerText||'',generalButtons:[...document.querySelectorAll('button')].filter(e=>e.textContent.trim()==='Información técnica'&&e.getClientRects().length).length,scale:[...document.querySelectorAll('select option')].map(e=>e.textContent)};})()`);
    assert.equal(result.order,true);assert.ok(result.pulse<result.inference);assert.equal(result.detailOpen,false);
    assert.doesNotMatch(result.pulseText,/0\s*bpm|normal|estable/i);assert.equal(result.hud,'');assert.equal(result.generalButtons,1);
    assert.ok(result.scale.some(s=>s.includes('ADC completa')));assert.match(await panel(),/Esperando señal del dispositivo/);
  });
  await check('controlled_artificial_live_input_and_loss_are_honest',async()=>{
    // Dispatch identified artificial messages into the real browser WebSocket
    // event boundary. MQTT and the author's device remain absent and isolated.
    await evaluate(`(() => {const samples=Array.from({length:2400},(_,i)=>({sample_index:i,time_ms:i*5,value:512+150*Math.exp(-(((i%200)-35)**2)/18)+8*Math.sin(i/30)}));const socket=window.__hierarchySockets.findLast(e=>e.url.includes('/ws/ecg')&&e.readyState===WebSocket.OPEN&&typeof e.onmessage==='function');if(!socket)throw Error('No productive WebSocket');socket.dispatchEvent(new MessageEvent('message',{data:JSON.stringify({type:'ecg_batch',received_at:new Date().toISOString(),device_id:'fixture_hierarchy_device',session_id:'fixture_hierarchy_session',source:'A0',clock_id:'fixture_hierarchy_clock',signal_epoch_id:'fixture_hierarchy_epoch',grid_origin_tick:0,acquisition_sampling_rate_hz:200,publish_interval_ms:100,samples})}));})()`);
    await waitFor("document.querySelector('.paired-metrics').textContent.includes('512') || !document.querySelector('.paired-metrics').textContent.includes('Sin muestra')");
    await delay(300);const present=await evaluate("document.querySelector('.pulse-metric').innerText");assert.doesNotMatch(present,/caducado|sin recepción reciente/i);await delay(4300);
    const after=await evaluate("document.querySelector('.pulse-metric').innerText");
    assert.doesNotMatch(after,/normal|estable/i);assert.match(after,/caducado|sin recepción reciente/i);
    measurements.push({type:'live-artificial-boundary',present,after,provenance:'controlled MessageEvent on ordinary browser WebSocket; no MQTT publication'});
  });
  await click('Replay');await click('Capturas / CSV');await load('adc-clean');
  await check('ADC_ready_playing_pause_EOF_presentation_and_compact_footer',async()=>{
    assert.match(await panel(),/Captura preparada\. Pulsa Reproducir/);assert.doesNotMatch(await panel(),/Acumulando|Reuniendo muestras/);
    const footer=await evaluate("document.querySelector('.replay-workbench').innerText");
    assert.doesNotMatch(footer,/Filas|Válidas|Ignoradas|Campos reconocidos|Frecuencia temporal|muestras|sample_index|acquisition_sampling_rate_hz/);
    await click('Reproducir');await delay(600);assert.match(await panel(),/Reuniendo muestras/);
    await click('Pausar');assert.match(await panel(),/Reproducción pausada/);
    await seek(100);await waitFor("document.querySelectorAll('.interval-result').length>=2");
    assert.doesNotMatch(await panel(),/siguen llegando|Reuniendo muestras|Acumulando/);
    assert.match(await evaluate("document.querySelector('.replay-source-status').innerText"),/Finalizado/);
  });
  await check('details_theme_scale_window_fullscreen_do_not_restart_or_analyse',async()=>{
    const before=await semanticSnapshot(),start=events.length;
    for(const selector of ['.peak-details','.inference-configuration','.inference-history','.replay-file-identity']){await toggle(selector,true);await toggle(selector,false);}
    await click('Información técnica');await waitFor("document.querySelector('.technical-dialog').open");
    assert.match(await evaluate("document.querySelector('.technical-dialog').innerText"), /Diagnóstico técnico/);
    assert.doesNotMatch(await evaluate("document.querySelector('.technical-dialog').innerText"), /Columnas originales/);
    await toggle('.technical-diagnostics', true);
    await toggle('.technical-group:has(#technical-file-title)', true);
    assert.match(await evaluate("document.querySelector('.technical-dialog').innerText"),/Archivo e importación/);
    await closeDialog('.technical-dialog');await applyTheme('light');await applyTheme('dark');
    await click('10 s');await click('8 s');
    const scaleSelector='.toolbar-select select';
    const values=await evaluate(`([...document.querySelector(${JSON.stringify(scaleSelector)}).options].map(o=>o.value))`);
    assert.ok(values.length>=2);
    for(const value of values)await choose(scaleSelector,value);await choose(scaleSelector,values[0]);
    await click('Pantalla completa');await waitFor('Boolean(document.fullscreenElement)');await click('Salir de pantalla completa');await waitFor('!document.fullscreenElement');
    assert.deepEqual(await semanticSnapshot(),before);assert.deepEqual(scientificRequests(requestsSince(start)),[]);
  });
  await check('MLII_disables_ADC_pulse_and_keeps_last_history_reference_and_result_distinct',async()=>{
    await click('MIT-BIH');await load('reference-201');await selectModel('fixture-v1');await seek(100);
    await waitFor("document.querySelector('.inference-panel').textContent.includes('Resultado de prueba B')");
    assert.equal(await evaluate("document.querySelector('.pulse-metric')"),null);
    assert.match(await evaluate("document.querySelector('.reference-pulse-note').innerText"),/no aplicables|no se aplica|no aplicable/i);
    assert.equal(await evaluate("document.querySelector('.inference-history').open"),false);
    assert.equal(await evaluate("document.querySelectorAll('.inference-latest .interval-result').length"),1);
    assert.equal(await evaluate("document.querySelectorAll('.interval-result').length"),3);
    const last=await evaluate("document.querySelector('.inference-latest').innerText");assert.match(last,/20,00–30,00 s/);assert.match(last,/25,00 s/);assert.match(last,/incompleto/i);
    const before=await semanticSnapshot(),start=events.length;await toggle('.inference-history',true);
    const history=await evaluate("document.querySelector('.inference-history').innerText");assert.match(history,/N — etiqueta ficticia/);assert.match(history,/AFIB — etiqueta ficticia/);assert.match(history,/Resultado de prueba A/);assert.match(history,/Resultado de prueba B/);
    assert.deepEqual(await semanticSnapshot(),before);assert.deepEqual(scientificRequests(requestsSince(start)),[]);await toggle('.inference-history',false);
    assert.equal(await evaluate("getComputedStyle(document.querySelector('.inference-history')).overflowY"),'visible');
  });
  await check('FCN_permission_stays_visible_complete_without_fallback',async()=>{
    await selectModel('fcn-wang-seed42');await click('Reiniciar');await seek(100);await waitFor("document.querySelectorAll('.interval-result').length===3");
    assert.match(await evaluate("document.querySelector('.inference-model-summary').innerText"),/FCN 1D de Wang/);
    assert.match(await evaluate("document.querySelector('.inference-model-permission').innerText"),/pendiente|no habilitad|bloquead/i);
    assert.doesNotMatch(await panel(),/Resultado de prueba [AB]/);
    assert.equal(await evaluate("document.querySelector('[aria-label=\"Análisis seleccionado\"]').value"),'fcn-wang-seed42');
    const before=await semanticSnapshot(),start=events.length;await toggle('.inference-configuration',true);await toggle('.inference-configuration',false);
    assert.deepEqual(await semanticSnapshot(),before);assert.deepEqual(scientificRequests(requestsSince(start)),[]);
  });
  await check('ADC_gap_missing_clock_invalid_CSV_and_warning_remain_visible',async()=>{
    await click('Capturas / CSV');await load('adc-gap');await seek(100);await waitFor("document.querySelector('.inference-panel').textContent.includes('faltan datos')");
    await load('adc-no-clock');await seek(100);await waitFor("document.querySelector('.inference-panel').textContent.includes('No se puede verificar el tiempo original')");
    assert.match(await evaluate("document.querySelector('.replay-import-notice')?.innerText||''"),/reloj|tiempo|advertencia/i);
    await upload('invalid-artificial.csv','bad_not_csv');await waitFor("document.querySelector('.replay-error')?.textContent.includes('value')");
    assert.doesNotMatch(await panel(),/Captura preparada|Reuniendo muestras/);
    await load('adc-clean');assert.match(await panel(),/Captura preparada/);
  });
  await check('nonzero_original_clock_is_not_rebased_for_visual_labels',async()=>{
    const csv='device_id,session_id,source,sample_index,time_ms,acquisition_sampling_rate_hz,value\n'+Array.from({length:2400},(_,i)=>`fixture_clock,fixture_nonzero,A0,${i},${60000+i*5},200,${512+Math.round(40*Math.sin(i/11))}`).join('\n');
    await upload('artificial-origin-60000ms.csv',csv);await waitFor("document.querySelector('.replay-source-status').textContent.includes('Preparado')");await seek(100);await delay(200);
    const ticks=await evaluate('window.__hierarchyAxisTexts');assert.ok(ticks.includes(`${(71995/1000).toFixed(1)} s`),JSON.stringify(ticks));
    const timeline=await evaluate("document.querySelector('.replay-timeline').innerText");assert.match(timeline,/00:12\.0/);
    assert.match(await evaluate("document.querySelector('.signal-plot-caption').textContent"),/original del dispositivo/i);
    measurements.push({type:'nonzero-clock',originMs:60000,lastSampleMs:71995,timeline,axisTexts:[...new Set(ticks)]});
  });
  await check('before_after_images_plot_and_first_screen_controls_both_themes',async()=>{
    // Discard only the instrumented browser session before the comparison;
    // Directo must match the empty baseline, not the earlier injected fixture.
    await send('Page.navigate',{url:ui});
    await waitFor("document.querySelector('.inference-service-state')?.textContent.includes('Servicio de análisis disponible')");
    for(const theme of ['dark','light']){
      await applyTheme(theme);
      for(const [width,height] of [[1649,928],[1366,768]]){
        await dimensions(width,height);await click('Directo');await evaluate("window.__hierarchyPlot=null;window.scrollTo(0,0);document.querySelector('.metrics-panel').scrollTo(0,0)");await readPlot(theme,'live-empty',width,height);
        await click('Replay');await click('Capturas / CSV');await load('adc-clean');await readPlot(theme,'adc-ready',width,height);
        await click('Reproducir');await delay(2500);await readPlot(theme,'adc-playing',width,height);await click('Pausar');
        const desktop=await evaluate("({pulse:document.querySelector('.pulse-metric').getBoundingClientRect().toJSON(),footer:document.querySelector('.replay-workbench').getBoundingClientRect().toJSON(),inference:document.querySelector('.inference-panel').getBoundingClientRect().toJSON(),height:innerHeight})");
        assert.ok(desktop.pulse.bottom<desktop.height);assert.ok(desktop.pulse.top<desktop.inference.top);assert.ok(desktop.footer.bottom<=desktop.height+1);
        await click('MIT-BIH');await load('reference-201');await selectModel('fixture-v1');await seek(100);await waitFor("document.querySelectorAll('.interval-result').length===3");await readPlot(theme,'reference-simulator',width,height);
        await selectModel('fcn-wang-seed42');await click('Reiniciar');await seek(100);await waitFor("document.querySelectorAll('.interval-result').length===3");await readPlot(theme,'fcn-blocked',width,height);
        await selectModel('fixture-v1');
      }
    }
  });
  await check('seven_viewports_both_themes_controls_contrast_focus_single_scroll',async()=>{
    for(const theme of ['dark','light']){
      await applyTheme(theme);await click('Capturas / CSV');await load('adc-clean');await seek(100);await waitFor("document.querySelectorAll('.interval-result').length>=2");
      await contrast(theme,'ADC hierarchy',textSelectors);
      for(const [width,height] of [[1920,1080],[1649,928],[1440,900],[1366,768],[820,720],[390,844],[320,844]]){
        await dimensions(width,height);await viewportCheck(theme,width,height,'hierarchy ADC');
        await click('Directo');await viewportCheck(theme,width,height,'hierarchy Directo');
        await click('Replay');await click('MIT-BIH');await viewportCheck(theme,width,height,'hierarchy reference');
        await click('Capturas / CSV');await waitFor("document.querySelectorAll('.interval-result').length>=2");
        await toggle('.peak-details',true);await toggle('.inference-history',true);await viewportCheck(theme,width,height,'expanded details');await toggle('.peak-details',false);await toggle('.inference-history',false);
        for(const [button,selector] of [['Información técnica','.technical-dialog'],['Probar con datos de ejemplo','.examples-dialog']]){
          await click(button);await waitFor(`document.querySelector('${selector}').open`);await viewportCheck(theme,width,height,selector);
          for(let index=0;index<8;index++){await key('Tab',index<4?0:8);assert.equal(await evaluate(`document.querySelector('${selector}').contains(document.activeElement)`),true);}
          await closeDialog(selector);assert.equal(await evaluate('document.activeElement.textContent.trim()'),button);
        }
        if(width<=390)await screenshot(`after-hierarchy-${theme}-${width}x${height}`);
      }
      await dimensions(1649,928);await click('Información técnica');await contrast(theme,'technical relocated fields','.technical-dialog[open] dt,.technical-dialog[open] dd,.technical-dialog[open] p,.technical-dialog[open] button,.technical-dialog[open] h3');await closeDialog('.technical-dialog');
    }
  });
  const exceptions=events.filter(e=>e.method==='Runtime.exceptionThrown');assert.deepEqual(exceptions,[]);
  limitations.push('Native Chrome zoom 200% NOT_PERFORMED; manually use Chrome menu Zoom 200%, inspect work/dialogs at desktop size and return to 100%. Viewport reflow is not equivalent.');
  limitations.push('Computed contrast and keyboard scenarios are scoped checks, not complete WCAG certification or clinical/user validation.');
  await fs.writeFile(path.join(output,'hierarchy-browser-results.json'),JSON.stringify({version:await send('Browser.getVersion'),ui,api,fixtureOnly:true,checks,measurements,limitations,exceptions},null,2));
  console.log(`${checks.length} hierarchy scenarios PASS; evidence ${output}`);
}catch(error){await screenshot('hierarchy-failure');await fs.writeFile(path.join(output,'hierarchy-browser-failure.json'),JSON.stringify({error:String(error),checks,measurements,limitations},null,2));throw error;}
finally{ws.close();}
