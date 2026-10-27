/** Productive header geometry with an artificial reference; no model forwards.
 * A halved CSS viewport approximates the space at 200%; it is not native zoom.
 * Native Ctrl+Plus is probed separately and reported only if it changes zoom.
 */
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
const args = Object.fromEntries(process.argv.slice(2).map(arg => arg.replace(/^--/, '').split('=')));
const ui = args.ui || 'http://127.0.0.1:5186', api = args.api || 'http://127.0.0.1:4116';
const cdp = args.cdp || 'http://127.0.0.1:9456', output = args.output || '/tmp/issue142-header-layout';
for (const value of [ui, api, cdp]) assert.ok(['localhost', '127.0.0.1'].includes(new URL(value).hostname));
assert.equal((await (await fetch(`${api}/api/inference/capabilities`)).json()).isolated, true);
await fs.mkdir(output, { recursive: true });
const tabs = await (await fetch(`${cdp}/json`)).json();
const ws = new WebSocket(tabs.find(tab => tab.type === 'page').webSocketDebuggerUrl);
await new Promise(resolve => ws.addEventListener('open', resolve, { once: true }));
let serial = 0;
const commands = new Map(), events = [], cases = [];
ws.addEventListener('message', ({ data }) => {
  const message = JSON.parse(data);
  if (!message.id) { events.push(message); return; }
  const pending = commands.get(message.id); commands.delete(message.id);
  if (message.error) pending?.reject(message.error); else pending?.resolve(message.result);
});
const send = (method, params = {}) => new Promise((resolve, reject) => {
  const id = ++serial; commands.set(id, { resolve, reject }); ws.send(JSON.stringify({ id, method, params }));
});
async function evaluate(expression) {
  const result = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true, userGesture: true });
  if (result.exceptionDetails) throw new Error(JSON.stringify(result.exceptionDetails));
  return result.result.value;
}
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
async function waitFor(expression) {
  const until = Date.now() + 20000;
  while (Date.now() < until) { if (await evaluate(`Boolean(${expression})`)) return; await pause(60); }
  throw new Error(`Timeout ${expression}`);
}
async function click(label) {
  const point = await evaluate(`(() => {const e=[...document.querySelectorAll('button')].find(e=>e.textContent.trim()===${JSON.stringify(label)}&&e.getClientRects().length);if(!e||e.disabled)throw Error('Unavailable '+${JSON.stringify(label)});e.scrollIntoView({block:'center'});const r=e.getBoundingClientRect();return{x:r.x+r.width/2,y:r.y+r.height/2};})()`);
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', button: 'left', clickCount: 1, ...point });
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', button: 'left', clickCount: 1, ...point });
  await pause(80);
}
async function key(key, code, modifiers = 0) {
  const physical = { Enter: 'Enter', Escape: 'Escape', '+': 'Equal', 0: 'Digit0' }[key];
  await send('Input.dispatchKeyEvent', { type: 'keyDown', key, code: physical, windowsVirtualKeyCode: code, modifiers,
    ...(key === 'Enter' ? { text: '\r' } : {}) });
  await send('Input.dispatchKeyEvent', { type: 'keyUp', key, code: physical, windowsVirtualKeyCode: code, modifiers });
}
const viewport = (width, height) => send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: false });
const screenshot = async name => {
  const shot = await send('Page.captureScreenshot', { format: 'png' });
  await fs.writeFile(path.join(output, `${name}.png`), Buffer.from(shot.data, 'base64'));
};
let nativeProbe;
try {
  await send('Page.enable'); await send('Runtime.enable'); await send('Network.enable');
  await viewport(1649, 928); await send('Page.navigate', { url: ui });
  await waitFor("document.querySelector('.inference-service-state')?.innerText.includes('Servicio de análisis disponible')");
  const before = await evaluate('({width:innerWidth,height:innerHeight,dpr:devicePixelRatio,visualScale:visualViewport.scale})');
  for (let i = 0; i < 5; i += 1) await key('+', 187, 2);
  await pause(100);
  const after = await evaluate('({width:innerWidth,height:innerHeight,dpr:devicePixelRatio,visualScale:visualViewport.scale})');
  nativeProbe = { before, after, method: 'CDP Input Ctrl+Plus; no OS keyboard/virtual desktop available',
    status: after.dpr !== before.dpr || after.width !== before.width ? 'CHANGED_REQUIRES_VERIFICATION' : 'NATIVE_ZOOM_NOT_ACTUATED' };
  await key('0', 48, 2);
  await click('Replay'); await click('MIT-BIH'); await click('Probar con datos de ejemplo');
  await waitFor("document.querySelector('.example-selector select option[value=\"reference-202\"]')");
  await evaluate(`(() => {const e=document.querySelector('.example-selector select');Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(e,'reference-202');e.dispatchEvent(new Event('change',{bubbles:true}));})()`);
  await click('Cargar ejemplo'); await waitFor("!document.querySelector('.examples-dialog').open");
  const matrix = [];
  for (const theme of ['dark', 'light']) for (const [screenWidth, screenHeight] of [[1649, 928], [1366, 768]])
    for (const ratio of [1, 2]) for (const fullscreen of [false, true])
      matrix.push({ theme, screenWidth, screenHeight, ratio, fullscreen, width: Math.ceil(screenWidth / ratio), height: Math.ceil(screenHeight / ratio) });
  // This breakpoint keeps the fullscreen shell height constrained while the
  // header occupies two rows, exercising the real flex-shrink failure.
  for (const theme of ['dark', 'light']) matrix.push({ theme, screenWidth: 1920, screenHeight: 960, ratio: 2, fullscreen: true, width: 960, height: 480, stress: true });
  for (const item of matrix) {
    await viewport(item.width, item.height);
    const themeLabel = item.theme === 'light' ? 'Modo claro' : 'Modo oscuro';
    if (await evaluate(`[...document.querySelectorAll('button')].some(e=>e.textContent.trim()===${JSON.stringify(themeLabel)})`)) await click(themeLabel);
    const isFullscreen = await evaluate('Boolean(document.fullscreenElement)');
    if (isFullscreen !== item.fullscreen) await click(item.fullscreen ? 'Pantalla completa' : 'Salir de pantalla completa');
    await evaluate('window.scrollTo(0,0); new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))');
    const geometry = await evaluate(`(() => {
      const rect=selector=>document.querySelector(selector).getBoundingClientRect().toJSON();
      const header=rect('.app-header'), workspace=rect('.monitor-workspace'), signal=rect('.signal-heading'), lateral=rect('.metrics-panel');
      const actions=[...document.querySelectorAll('.app-header button')].map(e=>({label:e.getAttribute('aria-label')||e.innerText,rect:e.getBoundingClientRect().toJSON()}));
      const violations=[];
      for(const action of actions){if(action.rect.bottom>header.bottom+1||action.rect.top<header.top-1)violations.push('header-height:'+action.label);if(action.rect.right>innerWidth+1||action.rect.left< -1)violations.push('control-horizontal:'+action.label);}
      for(const [name,r] of [['workspace',workspace],['signal',signal],['lateral',lateral]])if(r.top<header.bottom-1)violations.push('header-overlap:'+name);
      const topControls=[...document.querySelectorAll('.app-header button,.signal-heading .experimental-tag')];
      for(let i=0;i<topControls.length;i++)for(let j=i+1;j<topControls.length;j++){const a=topControls[i].getBoundingClientRect(),b=topControls[j].getBoundingClientRect();if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>1&&Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>1)violations.push('controls-overlap');}
      if(document.documentElement.scrollWidth>innerWidth+1)violations.push('page-horizontal-overflow');
      return {viewport:{width:innerWidth,height:innerHeight,dpr:devicePixelRatio,visualScale:visualViewport.scale},fullscreen:Boolean(document.fullscreenElement),header,workspace,signal,lateral,actions,headerStyle:{flexShrink:getComputedStyle(document.querySelector('.app-header')).flexShrink,height:getComputedStyle(document.querySelector('.app-header')).height},violations};
    })()`);
    // Open the actual dialog with the keyboard and verify bounded scrolling.
    await evaluate("document.querySelector('button[aria-label=\"Información técnica\"]').focus()"); await key('Enter', 13);
    await waitFor("document.querySelector('.technical-dialog').open");
    const dialog = await evaluate(`(() => {const d=document.querySelector('.technical-dialog');return {scrolls:[d,...d.querySelectorAll('*')].filter(e=>['auto','scroll'].includes(getComputedStyle(e).overflowY)&&e.scrollHeight>e.clientHeight+1).map(e=>e.className),width:d.getBoundingClientRect().width,viewport:innerWidth};})()`);
    assert.ok(dialog.scrolls.length <= 1, JSON.stringify(dialog));
    await key('Escape', 27); await waitFor("!document.querySelector('.technical-dialog').open");
    const name = `${item.theme}-${item.screenWidth}x${item.screenHeight}-${item.ratio === 1 ? '100' : '200-viewport-approx'}-${item.fullscreen ? 'fullscreen' : 'normal'}`;
    await screenshot(name);
    cases.push({ ...item, name, ...geometry, dialog, result: geometry.violations.length ? 'FAIL' : 'PASS' });
    console.log(`${geometry.violations.length ? 'FAIL' : 'PASS'} ${name}: ${geometry.violations.join(',')}`);
  }
  const forwards = events.filter(e => e.method === 'Network.requestWillBeSent' && /\/inference\/(windows|model\/load|equivalence\/offline)$/.test(new URL(e.params.request.url).pathname));
  assert.equal(forwards.length, 0);
  await fs.writeFile(path.join(output, 'header-layout.json'), JSON.stringify({ nativeProbe, cases,
    artificial_reference: 'reference-202; loaded and paused, no model operation', forward_requests: 0,
    approximation: 'CSS viewport width/height divided by 2, deviceScaleFactor 1; not CSS zoom, not native Chrome zoom' }, null, 2));
  assert.ok(cases.every(item => item.result === 'PASS'), `${cases.filter(item => item.result !== 'PASS').length} geometry cases fail`);
  console.log(`PASS ${cases.length} geometry scenarios`);
} catch (error) {
  await screenshot('failure').catch(() => {});
  await fs.writeFile(path.join(output, 'header-layout-partial.json'), JSON.stringify({ nativeProbe, cases, error: String(error) }, null, 2));
  throw error;
} finally { ws.close(); }
