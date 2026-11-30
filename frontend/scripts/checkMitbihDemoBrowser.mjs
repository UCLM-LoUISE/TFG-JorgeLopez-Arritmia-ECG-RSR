// Chrome UI verification. First the real ISOLATED backend, then explicitly
// intercepted HTTP fixtures. No real grant, amplitudes, annotations or models.
import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
const dir = process.env.MITBIH_LIBRARY_EVIDENCE_DIR;
if (!dir) throw Error('Explicit evidence directory required');
const tag = process.argv[2] || 'browser';
const tabs = await (await fetch('http://127.0.0.1:9493/json')).json();
const ws = new WebSocket(tabs.find(t => t.type === 'page').webSocketDebuggerUrl);
await new Promise(r => ws.addEventListener('open', r, { once: true }));
let serial = 0; const pending = new Map(), errors = [], cases = [], requests = [];
const send = (method, params = {}) => new Promise((resolve, reject) => {
  const id = ++serial, timer = setTimeout(() => { pending.delete(id); reject(Error('CDP timeout ' + method)); }, 15000);
  pending.set(id, { resolve: r => { clearTimeout(timer); resolve(r); }, reject: e => { clearTimeout(timer); reject(e); } });
  ws.send(JSON.stringify({ id, method, params }));
});
ws.addEventListener('message', ({ data }) => {
  const m = JSON.parse(data);
  if (m.id) { const p = pending.get(m.id); pending.delete(m.id); if (m.error) p?.reject(m.error); else p?.resolve(m.result); }
  if (m.method === 'Runtime.exceptionThrown') errors.push(m.params.exceptionDetails.text);
  if (m.method === 'Network.requestWillBeSent' && m.params.request.url.includes('/api/')) requests.push(new URL(m.params.request.url).pathname);
});
const evaluate = async expression => {
  const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true, userGesture: true });
  if (r.exceptionDetails) throw Error(JSON.stringify(r.exceptionDetails)); return r.result.value;
};
process.on('uncaughtException', async error => {
  console.error(error);
  try {
    await fs.writeFile(`${dir}/${tag}-failure.json`, JSON.stringify({ errors, cases, requests, visible: await evaluate("document.querySelector('.library-dialog')?.innerText || document.body.innerText") }, null, 2));
    await screenshot('failure');
  } finally { ws.close(); process.exitCode = 1; }
});
const delay = ms => new Promise(r => setTimeout(r, ms));
async function until(expression) { for (let i = 0; i < 150; i++) { if (await evaluate(`Boolean(${expression})`)) return; await delay(50); } throw Error('Timeout: ' + expression); }
async function click(label) {
  const point = await evaluate(`(()=>{const b=[...document.querySelectorAll('button')].find(b=>(b.textContent.trim()===${JSON.stringify(label)}||b.getAttribute('aria-label')===${JSON.stringify(label)})&&b.getClientRects().length);if(!b||b.disabled)throw Error(${JSON.stringify(label)});b.scrollIntoView({block:'nearest'});const r=b.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}})()`);
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', button: 'left', clickCount: 1, ...point });
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', button: 'left', clickCount: 1, ...point }); await delay(60);
}
async function key(key, code, modifiers = 0) {
  await send('Input.dispatchKeyEvent', { type: 'keyDown', key, windowsVirtualKeyCode: code, modifiers });
  await send('Input.dispatchKeyEvent', { type: 'keyUp', key, windowsVirtualKeyCode: code, modifiers }); await delay(30);
}
async function setInput(selector, value) {
  await evaluate(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});const p=e.tagName==='SELECT'?HTMLSelectElement.prototype:HTMLInputElement.prototype;Object.getOwnPropertyDescriptor(p,'value').set.call(e,${JSON.stringify(String(value))});e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}));})()`); await delay(60);
}
async function screenshot(name) { const r = await send('Page.captureScreenshot', { format: 'png' }); await fs.writeFile(`${dir}/${tag}-${name}.png`, Buffer.from(r.data, 'base64')); }
async function geometry(name, desktop = true) {
  await delay(200);
  const g = await evaluate(`(()=>{const d=document.documentElement;const rect=s=>document.querySelector(s)?.getBoundingClientRect().toJSON();const fc=rect('.pulse-metric'),rhythm=rect('.inference-panel');return {width:innerWidth,height:innerHeight,scrollWidth:d.scrollWidth,clientWidth:d.clientWidth,fc,rhythm,dialog:rect('.library-dialog[open]'),heap:performance.memory?.usedJSHeapSize}})()`);
  assert.ok(g.scrollWidth <= g.clientWidth + 1, 'horizontal overflow ' + name);
  if (desktop) { assert.ok(g.fc.bottom <= g.height, 'FC clipped'); assert.ok(g.rhythm.bottom <= g.height, 'rhythm clipped'); }
  if (g.dialog) {
    const scroll = await evaluate(`(()=>{const d=document.querySelector('.library-dialog[open]');return [d,...d.querySelectorAll('*')].filter(e=>['auto','scroll'].includes(getComputedStyle(e).overflowY)&&e.scrollHeight>e.clientHeight+1).map(e=>e.className)})()`);
    assert.deepEqual(scroll, ['dialog-body'], 'one vertical scroll region '+name);
    assert.equal(await evaluate('document.documentElement.style.overflow'),'hidden');g.scrollRegions=scroll;
  }
  cases.push({ name, ...g }); await screenshot(name);
}
await send('Runtime.enable'); await send('Page.enable'); await send('Network.enable');
await send('Emulation.setDeviceMetricsOverride', { width: 1649, height: 928, deviceScaleFactor: 1, mobile: false });
await send('Page.navigate', { url: 'http://127.0.0.1:5193' }); await until("document.querySelector('.inference-panel')");
await click('Replay'); await click('MIT-BIH');
const started = performance.now(); await click('Elegir registro (48)'); await until("document.querySelector('.library-search input[type=checkbox]')"); await evaluate("document.querySelector('.library-search input[type=checkbox]').click()"); await until("document.querySelectorAll('.library-row').length===48");
const catalogMs = performance.now() - started;
assert.ok(await evaluate("document.querySelector('.library-dialog').innerText.includes('Modo de pruebas')"));
assert.ok(await evaluate("[...document.querySelectorAll('.library-selection button')].every(b=>b.disabled)"));
assert.equal(await evaluate("[...document.querySelectorAll('.library-row strong')].map(e=>e.textContent).join(',')"),
  '100,101,102,103,104,105,106,107,108,109,111,112,113,114,115,116,117,118,119,121,122,123,124,200,201,202,203,205,207,208,209,210,212,213,214,215,217,219,220,221,222,223,228,230,231,232,233,234');
for (let i=0;i<10;i++) { await key('Tab',9,i%2?1:0); assert.ok(await evaluate("document.querySelector('.library-dialog').contains(document.activeElement)")); }
await setInput('.library-search input[type=search]','114');assert.equal(await evaluate("document.querySelectorAll('.library-row').length"),1);
assert.match(await evaluate("document.querySelector('.library-row').innerText"),/V5 \/ MLII/);
for(const query of ['114','999']) {
  await setInput('.library-search input[type=search]',query);
  const scroll=await evaluate("[document.querySelector('.library-dialog'),...document.querySelector('.library-dialog').querySelectorAll('*')].filter(e=>['auto','scroll'].includes(getComputedStyle(e).overflowY)&&e.scrollHeight>e.clientHeight+1).map(e=>e.className)");
  assert.ok(scroll.length<=1); if(scroll.length)assert.equal(scroll[0],'dialog-body');
  cases.push({name:'filtered-'+query,scrollRegions:scroll});
}
await setInput('.library-search input[type=search]','');await screenshot('catalog-isolated');await key('Escape',27);
assert.equal(await evaluate('document.activeElement.textContent'),'Elegir registro (48)');
const denied = await (await fetch('http://127.0.0.1:4143/api/replay/library/page', { method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({record_id:'100',channel:0,start_tick:0,count:3600,annotations:false}) })).json();
assert.equal(denied.code,'ISOLATED_FIXTURE_ONLY');
cases.push({name:'actual isolated catalog and denial',catalogMs,readDenied:denied.code});

// From this point ALL library reads are fabricated HTTP replies intercepted
// in this Chrome process; the backend remains isolated and has no grant.
const catalog = await (await fetch('http://127.0.0.1:4143/api/replay/library/catalog')).json();
for (const r of catalog.records) if (['201','202'].includes(r.record_id)) {
  r.authorized=true;r.status='Fixture HTTP de navegador';r.annotations_authorized=true;
  r.scope={start_tick:0,end_tick:650000,channels:[0,1],amplitudes:true};r.expires_at='2099-01-01T00:00:00Z';
}
catalog.reason=null;
const pageCalls=[];let slowNext=false, cancelledFixtureReplies=0;
ws.addEventListener('message', async ({data}) => {
  const m=JSON.parse(data);if(m.method!=='Fetch.requestPaused')return;
  const {requestId,request}=m.params;
  let intentionallyDelayed=false;
  try {
    if(request.method==='OPTIONS') {
      await send('Fetch.fulfillRequest',{requestId,responseCode:204,responseHeaders:[{name:'Access-Control-Allow-Origin',value:'*'},{name:'Access-Control-Allow-Methods',value:'GET,POST,OPTIONS'},{name:'Access-Control-Allow-Headers',value:'Content-Type'}]});return;
    }
    let body;
    if(request.url.endsWith('/catalog')) body=catalog;
    else {
      const q=JSON.parse(request.postData),r=catalog.records.find(r=>r.record_id===q.record_id);
      pageCalls.push(q);assert.ok(q.count<=7200);
      const start=q.start_tick,end=start+q.count,source=`mitbih_original/1.0.0/${r.record_id}`;
      body={kind:'library_page',artificial:false,inference_authorized:false,start_tick:start,end_tick:end,scope:r.scope,source_end_tick:650000,
        expires_at:r.expires_at,end_of_page:true,end_of_scope:end===650000,end_of_source:end===650000,
        signal:{identity:{source_type:'annotated_reference',source_id:source,record_id:r.record_id,group_id:r.group_id},signal_epoch_id:source+'/epoch/0',split:r.split,
          channel:{...r.channels[q.channel],channel_id:r.channels[q.channel].name,lead:r.channels[q.channel].name},representation:'raw',nominal_sampling_rate_hz:360,
          timebase:{clock_id:source+'/clock/source-index',ticks_per_second:360,grid_origin_tick:0,uniform_period_ticks:1},
          samples:{values:Array.from({length:q.count},(_,i)=>Math.sin((start+i)/25)/5),time_ticks:Array.from({length:q.count},(_,i)=>start+i),source_indices:Array.from({length:q.count},(_,i)=>start+i)}},
        annotations:[{start_tick:start,end_tick:end,label:'(AFIB'}]};
      if(slowNext){slowNext=false;intentionallyDelayed=true;await delay(700);}
    }
    await send('Fetch.fulfillRequest',{requestId,responseCode:200,responseHeaders:[{name:'Content-Type',value:'application/json'},{name:'Access-Control-Allow-Origin',value:'*'}],body:Buffer.from(JSON.stringify(body)).toString('base64')});
  }catch(e){
    if(intentionallyDelayed && e.message==='Invalid InterceptionId.') cancelledFixtureReplies++;
    else errors.push('fixture interception '+e.message);
  }
});
await send('Fetch.enable',{patterns:[{urlPattern:'*/api/replay/library/*',requestStage:'Request'}]});
async function loadRecord(id,channel=0){
  await click('Elegir registro (48)');await until("document.querySelectorAll('.library-row').length===48");
  await evaluate(`(()=>{const e=document.querySelector('input[name="mitbih-record"][value="${id}"]');e.click();})()`);
  await setInput('.library-selection select',channel);await click('Abrir registro');await until("!document.querySelector('.library-dialog')?.open");
}
await loadRecord('201');
await evaluate(`(()=>{const b=document.createElement('div');b.textContent='PRUEBA CPU · respuesta HTTP artificial · NO ECG real';b.style.cssText='position:fixed;bottom:4px;left:5px;z-index:99999;background:#fff;color:#111;font:11px sans-serif;padding:3px;pointer-events:none';document.body.append(b);})()`);
const baselineRequests=requests.filter(p=>p==='/api/inference/windows').length;
await setInput('.replay-timeline input',50);await until("document.querySelector('.library-reference')?.innerText.includes('AFIB')");
assert.match(await evaluate("document.querySelector('.inference-panel').innerText"),/Sin predicción disponible/);
const seeks=[];
for(const percent of [0,3.323076923,49.846153846,99.692307692,100,50]) {
  const t=performance.now(),before=pageCalls.length;await setInput('.replay-timeline input',percent);await delay(150);
  assert.equal(pageCalls.length-before,1,'bounded seek requests');seeks.push({percent,ms:performance.now()-t});
}
const beforeVisual=pageCalls.length;
for(const label of ['Filtro visual: OFF','Filtro visual: ON','5 s','20 s','8 s'])await click(label);
assert.equal(pageCalls.length,beforeVisual,'visual controls do not reread or infer');
await click('Reanudar');await delay(600);await click('Pausar');
await loadRecord('202',1);await setInput('.replay-timeline input',50);await delay(150);
assert.match(await evaluate("document.querySelector('.library-source-notice').innerText"),/202 · V1/);
assert.match(await evaluate("document.querySelector('.rhythm-state').innerText"),/no compatible/);
await loadRecord('201',0);await setInput('.replay-timeline input',50);await delay(150);
for(const theme of ['dark','light']) {
  if(await evaluate(`document.querySelector('.research-monitor').classList.contains('${theme==='dark'?'light':'dark'}-theme')`))await click(theme==='dark'?'Modo oscuro':'Modo claro');
  for(const [width,height] of [[1649,928],[1366,768],[1280,720],[1024,768],[824,464],[320,568]]) {
    await send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:false});await geometry(`fixture-view-${theme}-${width}`,width>1024);
    await click('Elegir registro (48)');await until("document.querySelectorAll('.library-row').length===48");await geometry(`catalog-${theme}-${width}`,false);await key('Escape',27);
  }
}
await send('Emulation.setDeviceMetricsOverride',{width:1649,height:928,deviceScaleFactor:1,mobile:false});
await evaluate('window.scrollTo(0,0)');
const heapBefore=await evaluate('performance.memory?.usedJSHeapSize');
for(let i=0;i<12;i++){await setInput('.replay-timeline input',i%2?70:10);await delay(80);}
await send('HeapProfiler.collectGarbage');const heapAfter=await evaluate('performance.memory?.usedJSHeapSize');
assert.equal(requests.filter(p=>p==='/api/inference/windows').length,baselineRequests,'library has no inference route');
slowNext=true;await setInput('.replay-timeline input',40);await click('Directo');await delay(800);await click('Replay');
assert.ok(!await evaluate("document.querySelector('.library-source-notice').innerText.includes('Registro 201')"),'obsolete response retired');
await click('Probar con datos de ejemplo');await until("document.querySelector('.example-selector option[value="+'"reference-201"'+"]')");
await setInput('.example-selector select','reference-201');await click('Cargar ejemplo');await until("!document.querySelector('.examples-dialog')?.open");
assert.match(await evaluate("document.querySelector('.artificial-source-notice').innerText"),/Datos artificiales/);
assert.ok(!await evaluate("Boolean(document.querySelector('.library-source-notice'))"));
await screenshot('explicit-artificial-return');
await fs.writeFile(`${dir}/${tag}-checks.json`,JSON.stringify({cases,seeks,pageCalls,errors,cancelledFixtureReplies,catalogMs,heapBefore,heapAfter,
  source:'Actual isolated backend catalog + intercepted artificial library HTTP; NO actual signal reads',
  actualModelOperations:requests.filter(p=>/\/model\/load|\/equivalence\/(start|offline)/.test(p)).length,nativeZoom:'MANUAL_PENDING'},null,2));
assert.deepEqual(errors,[]);console.log('PASS',cases.length,'browser checks; fabricated page requests',pageCalls.length);ws.close();
