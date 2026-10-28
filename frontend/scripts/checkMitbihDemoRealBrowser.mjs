// Authorized local visual read of development record203. No model activation.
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
await click('Elegir registro (48)');await until("document.querySelectorAll('.library-row').length===36");
assert.equal(await evaluate("document.querySelector('.library-search input[type=checkbox]').checked"),true);
assert.ok(await evaluate("[...document.querySelectorAll('.library-row')].every(e=>!e.innerText.includes('Test reservado')&&!e.innerText.includes('Excluido'))"));
await evaluate("[...document.querySelectorAll('input[type=radio]')].find(e=>e.value==='203').click()");await delay(50);await click('Abrir registro');await until("!document.querySelector('.library-dialog').open");
await until("document.querySelector('.library-source-notice')?.innerText.includes('203')");
assert.ok(await evaluate("document.querySelector('.library-rhythm-title')===null"));
assert.match(await evaluate("document.querySelector('.inference-panel').innerText"),/Sin predicción disponible/);
assert.ok(await evaluate("[...document.querySelectorAll('button')].find(e=>e.textContent==='Activar clasificación').disabled"));
await geometry('real-development-203');
await setInput('.replay-timeline input', 2);await delay(1500);await screenshot('real-development-seek');
assert.match(await evaluate("document.querySelector('.library-source-notice').innerText"),/203/);
await click('Reanudar');await delay(1100);await click('Pausar');
assert.equal(requests.filter(p=>/\/demo\/(activate|windows)|\/model\/load|\/equivalence\/(start|offline)/.test(p)).length,0);
await fs.writeFile(`${dir}/${tag}-checks.json`,JSON.stringify({source:'Actual review backend, original public development record203, no HTTP interception',cases,requests,errors,trainedForwards:0,nativeZoom:'MANUAL_PENDING'},null,2));
assert.deepEqual(errors,[]);console.log('PASS real HTTP/browser development Replay, 36 available, no inference operations');ws.close();
