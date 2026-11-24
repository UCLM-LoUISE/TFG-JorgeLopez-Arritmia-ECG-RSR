// Actual React frontend in isolated Chromium. HTTP/WS amplitudes and predictions
// are fabricated by default. E7_ARCHIVED_SAMPLES may supply permitted archived
// signals/references, with fabricated predictions. No trained inference or MQTT.
// Run from repository root: node frontend/scripts/checkE7OperationalViewsBrowser.mjs
// E7_BASELINE_ROOT can point at a git-archived frontend for before captures.
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import crypto from 'node:crypto';
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {createServer} from '../node_modules/vite/dist/node/index.js';
import react from '../node_modules/@vitejs/plugin-react/dist/index.js';
import {createE7Fixture} from './e7BrowserFixtures.mjs';
import {checkFcReference} from './checkFcReference.mjs';
import {checkFcSound} from './checkFcSound.mjs';
import contextContract from '../../shared/v3ContextProfiles.json' with {type:'json'};
const root=fileURLToPath(new URL('../..',import.meta.url));
const frontendRoot=process.env.E7_BASELINE_ROOT||path.join(root,'frontend');
const baseline=Boolean(process.env.E7_BASELINE_ROOT);
const phase=process.env.E7_BROWSER_PHASE||'all';
const output=path.resolve(process.env.E7_EVIDENCE_DIR||path.join(root,'private/e7-vistas',`${baseline?'before':'browser'}-${Date.now()}`));
fs.mkdirSync(output,{recursive:true});
if(baseline&&!fs.existsSync(path.join(frontendRoot,'node_modules')))fs.symlinkSync(path.join(root,'frontend/node_modules'),path.join(frontendRoot,'node_modules'),'dir');
const fixture=await createE7Fixture(root),delay=ms=>new Promise(r=>setTimeout(r,ms));
const hash=file=>crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
const sourceFiles=dir=>fs.readdirSync(dir,{withFileTypes:true}).flatMap(e=>e.isDirectory()?sourceFiles(path.join(dir,e.name)):[path.join(dir,e.name)]);
const sourceHashes=()=>Object.fromEntries(sourceFiles(path.join(frontendRoot,'src')).map(f=>[path.relative(frontendRoot,f),hash(f)]));
const evidence={kind:'Real frontend; fabricated HTTP/WS software fixtures',baseline,frontendRoot,checks:[],viewSwitchTimings:[],screenshots:[],exceptions:[],consoleErrors:[],sourceHashesBefore:sourceHashes(),archivedSamplesSha256:process.env.E7_ARCHIVED_SAMPLES?hash(process.env.E7_ARCHIVED_SAMPLES):null,newTrainedForwards:0,physicalAcquisition:false,physicalMqtt:false,limitations:['Synthetic amplitudes and model answers exercise UI contracts; no ECG diagnostic accuracy is measured.','No human or clinician usability study; automated keyboard and geometry checks do not certify WCAG compliance.']};
const vite=await createServer({configFile:false,root:frontendRoot,plugins:[react()],define:{'import.meta.env.VITE_ECG_API_URL':JSON.stringify(fixture.url),'import.meta.env.VITE_ECG_WS_URL':JSON.stringify(fixture.url.replace('http','ws'))},server:{host:'127.0.0.1',port:0},cacheDir:path.join(output,'vite-cache'),logLevel:'error'});await vite.listen();
const frontendUrl='http://127.0.0.1:'+vite.httpServer.address().port;
const profile=fs.mkdtempSync(path.join(os.tmpdir(),'e7-browser-'));
const chrome=spawn(process.env.CHROME_BIN||'/usr/bin/google-chrome',['--headless=new','--no-sandbox','--disable-gpu','--disable-background-networking','--disable-component-update','--no-first-run','--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'],{stdio:['ignore','ignore','pipe']});let stderr='',ws,captureFailure;
chrome.stderr.on('data',d=>stderr+=d);
try{
 const active=path.join(profile,'DevToolsActivePort');for(let i=0;i<100&&!fs.existsSync(active);i++)await delay(100);assert.ok(fs.existsSync(active),stderr);
 const[port,endpoint]=fs.readFileSync(active,'utf8').trim().split('\n');ws=new WebSocket(`ws://127.0.0.1:${port}${endpoint}`);await new Promise((yes,no)=>{ws.onopen=yes;ws.onerror=no;});let serial=0;const pending=new Map();
 ws.onmessage=({data})=>{const m=JSON.parse(data);if(m.method==='Runtime.exceptionThrown')evidence.exceptions.push(m.params.exceptionDetails);if(m.method==='Runtime.consoleAPICalled'&&m.params.type==='error')evidence.consoleErrors.push(m.params.args.map(a=>a.value??a.description));if(m.id){const p=pending.get(m.id);pending.delete(m.id);if(m.error)p.reject(Error(JSON.stringify(m.error)));else p.resolve(m.result);}};
 const call=(method,params={},sessionId)=>new Promise((resolve,reject)=>{const id=++serial;pending.set(id,{resolve,reject});ws.send(JSON.stringify({id,method,params,...(sessionId?{sessionId}:{})}));});
 const{targetId}=await call('Target.createTarget',{url:'about:blank'}),{sessionId}=await call('Target.attachToTarget',{targetId,flatten:true});const cmd=(method,params={})=>call(method,params,sessionId);
 const evaluate=async expression=>{const r=await cmd('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true,userGesture:phase!=='fc-sound'});if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result.value;};
 const until=async expression=>{for(let i=0;i<300;i++){if(await evaluate('Boolean('+expression+')'))return;await delay(100);}throw Error('Timeout '+expression+'\n'+await evaluate('document.body.innerText'));};
 const click=async label=>{await evaluate(`(()=>{const x=[...document.querySelectorAll('button')].find(b=>b.textContent.trim()===${JSON.stringify(label)}||b.getAttribute('aria-label')===${JSON.stringify(label)});if(!x||x.disabled)throw Error('Missing/disabled button '+${JSON.stringify(label)});x.focus();x.click()})()`);await delay(100);};
 const key=async(key,code)=>{await cmd('Input.dispatchKeyEvent',{type:'keyDown',key,windowsVirtualKeyCode:code});await cmd('Input.dispatchKeyEvent',{type:'keyUp',key,windowsVirtualKeyCode:code});await delay(40);};
 const pointerView=async id=>{
  const point=await evaluate(`(()=>{const e=document.querySelector('[data-view-id="${id}"]');e.scrollIntoView({block:'nearest'});const r=e.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2;if(!e.contains(document.elementFromPoint(x,y)))throw Error('View button is covered');return{x,y};})()`);
  await cmd('Input.dispatchMouseEvent',{type:'mouseMoved',...point});await cmd('Input.dispatchMouseEvent',{type:'mousePressed',...point,button:'left',clickCount:1});await cmd('Input.dispatchMouseEvent',{type:'mouseReleased',...point,button:'left',clickCount:1});
  await until(`document.querySelector('.research-monitor').dataset.operationalView==='${id}'`);
 };
 const shot=async name=>{const s=await cmd('Page.captureScreenshot',{format:'png'});fs.writeFileSync(path.join(output,name+'.png'),Buffer.from(s.data,'base64'));evidence.screenshots.push(name+'.png');};
 captureFailure=async()=>{await shot('failure');evidence.failureText=await evaluate('document.body.innerText');};
 const check=(name,details={})=>{evidence.checks.push({name,pass:true,...details});console.log('PASS '+name);};
 const viewport=(width=1920,height=1080)=>cmd('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:false});
 const theme=async name=>{if((await evaluate("document.querySelector('.research-monitor').classList.contains('light-theme')"))!==(name==='light'))await click(name==='light'?'Modo claro':'Modo oscuro');};
 const badge=()=>evaluate(`(()=>{const b=document.createElement('div');b.id='e7-review-badge';b.textContent=${JSON.stringify(fixture.archived?'PRUEBA UI · señal archivada · predicciones simuladas · 0 inferencias':'PRUEBA UI · señal y predicciones simuladas · 0 inferencias')};b.style.cssText='position:fixed;bottom:0;right:0;z-index:99999;background:#fff5c2;color:#202020;font:11px sans-serif;padding:3px;pointer-events:none';document.body.append(b)})()`);
 const measure=async name=>{
  // Compare equivalent resting states after the native pointer exercise.
  await cmd('Input.dispatchMouseEvent',{type:'mouseMoved',x:1,y:1});
  await delay(180);
  const g=await evaluate(`(()=>{
   const d=document.documentElement,root=document.querySelector('.research-monitor'),nav=document.querySelector('.operational-view-nav'),source=document.querySelector('[aria-label="Fuente de datos"]');
   const rect=selector=>document.querySelector(selector)?.getBoundingClientRect().toJSON()??null;
   const selectedStyle=group=>{const e=group?.querySelector('[aria-pressed="true"]');if(!e)return null;const s=getComputedStyle(e);return {color:s.color,background:s.backgroundColor,borderColor:s.borderColor,borderRadius:s.borderRadius,fontWeight:s.fontWeight};};
   return {width:innerWidth,height:innerHeight,scrollWidth:d.scrollWidth,clientWidth:d.clientWidth,
    canvas:[...document.querySelectorAll('canvas')].map(c=>({rect:c.getBoundingClientRect().toJSON(),width:c.width,height:c.height})),view:root.dataset.operationalView,
    header:{rect:rect('.app-header'),navigation:nav?.getBoundingClientRect().toJSON(),source:source?.getBoundingClientRect().toJSON(),inside:!!nav?.closest('.app-header'),immediatelyBefore:source?.previousElementSibling===nav,selectedView:selectedStyle(nav),selectedSource:selectedStyle(source),controls:[...document.querySelectorAll('.app-header [role=group],.app-header-runtime,.app-header button')].map(e=>({label:e.getAttribute('aria-label')||e.textContent,rect:e.getBoundingClientRect().toJSON()}))},
    workspace:rect('.monitor-workspace'),signal:rect('.signal-workspace'),metrics:rect('.metrics-panel'),review:rect('.review-workspace'),
    rail:rect(root.dataset.operationalView==='focus'?'.signal-controls':'.review-library'),detail:rect('.review-detail'),
    toolbar:[...document.querySelectorAll('.ecg-toolbar,.toolbar-actions,.toolbar-actions button')].map(x=>({className:x.className,text:x.textContent,rect:x.getBoundingClientRect().toJSON(),overflow:getComputedStyle(x).overflow,flexShrink:getComputedStyle(x).flexShrink}))};
  })()`);
  assert.ok(g.scrollWidth<=g.clientWidth+1,'Horizontal overflow '+name+JSON.stringify(g));
  assert.equal(g.canvas.length,1,'Exactly one ECG canvas');
  const canvas=g.canvas[0].rect;
  assert.ok(canvas.width>100&&canvas.height>100,'Usable canvas '+name);
  // A toolbar may now sit to the left of the ECG. Only horizontally overlapping
  // actions need to end above its plotting area; the old all-above test is invalid.
  const overlappingActions=g.toolbar.filter(x=>x.className.includes('tool-button')&&x.rect.right>canvas.left+1&&x.rect.left<canvas.right-1);
  assert.ok(overlappingActions.every(x=>x.rect.bottom<=canvas.top+1||x.rect.top>=canvas.bottom-1),'Toolbar overlaps ECG '+name+' '+JSON.stringify({canvas,toolbar:g.toolbar}));
  if(!baseline){
   assert.ok(g.header.controls.every(x=>x.rect.width===0||x.rect.left>=-1&&x.rect.right<=g.clientWidth+1),'Header control clipped horizontally '+name+' '+JSON.stringify(g.header.controls));
   assert.ok(g.header.inside&&g.header.immediatelyBefore,'View navigation immediately precedes source controls inside header '+name);
   assert.deepEqual(g.header.selectedView,g.header.selectedSource,'Selected view reuses source segmented-control treatment '+name);
   if(g.width>=1280&&g.view!=='monitor'){
    assert.ok(g.rail&&g.rail.width>100&&g.rail.right<=canvas.left+1,'Desktop rail stays left of ECG '+name+' '+JSON.stringify({rail:g.rail,canvas}));
    assert.ok(canvas.width>g.rail.width*2&&canvas.width>g.workspace.width*.45,'ECG remains dominant over rail '+name);
    assert.ok(canvas.height>=250,'Desktop ECG has usable height '+name+' '+JSON.stringify(canvas));
   }
  }
  g.ecgAreaFraction=canvas.width*canvas.height/(g.width*g.height);
  check(name,{geometry:g});return g;
 };
 const contrast=async name=>{const samples=await evaluate(`(()=>{
 const rgba=s=>{const v=s.match(/[0-9.]+/g)?.map(Number)||[0,0,0,0];if(s.startsWith('color(srgb'))return [...v.slice(0,3).map(x=>255*x),v[3]??1];return [...v.slice(0,3),v[3]??1]};
 const luminance=c=>c.map(x=>{x/=255;return x<=.04045?x/12.92:((x+.055)/1.055)**2.4}).reduce((v,x,i)=>v+x*[.2126,.7152,.0722][i],0);
 return [...document.querySelectorAll('[data-view-id],.source-identity,.inference-panel h2,.expert-decision-label')].filter(e=>e.getClientRects().length).map(e=>{const s=getComputedStyle(e);let p=e,a=0,acc=[0,0,0],layers=[];while(p&&a<.999){const b=getComputedStyle(p).backgroundColor,c=rgba(b);layers.push(b);acc=acc.map((x,i)=>x+c[i]*c[3]*(1-a));a+=c[3]*(1-a);p=p.parentElement;}const bg=acc.map(x=>x+255*(1-a));const x=luminance(rgba(s.color).slice(0,3)),y=luminance(bg);return{selector:e.dataset.viewId||e.className||e.tagName,foreground:s.color,backgroundLayers:layers,compositedBackground:bg,ratio:(Math.max(x,y)+.05)/(Math.min(x,y)+.05),fontSize:s.fontSize,fontWeight:s.fontWeight};});})()`);
  // The visual phase opens an analyzed interval before measuring these five targets.
  for (const selector of ['monitor', 'focus', 'review', 'H2', 'expert-decision-label']) {
    assert.ok(samples.some(row => row.selector.split(' ').includes(selector)),
      `${name}: missing visible contrast sample for ${selector}`);
  }
  for (const row of samples) {
    const size = parseFloat(row.fontSize);
    const large = size >= 24 || (size >= 18.66 && Number(row.fontWeight) >= 700);
    assert.ok(row.ratio >= (large ? 3 : 4.5), name + ' text contrast ' + JSON.stringify(row));
  }
  check(name + ' sampled text contrast', {samples, scope: 'Selected navigation/source/heading/result text; alpha backgrounds composited through ancestors; not complete WCAG audit'});
 };
 const play=async()=>{await click('2×');await evaluate("(()=>{const b=[...document.querySelectorAll('button')].find(b=>['Reanudar','Reproducir'].includes(b.textContent.trim()));if(!b)throw Error('Replay action missing');b.click()})()");};
 const pause=async()=>{if(await evaluate("[...document.querySelectorAll('button')].some(b=>b.textContent.trim()==='Pausar')"))await click('Pausar');};
 const record=async id=>{await click('Elegir registro (48)');await until(`document.querySelector('input[value="record:${id}"]')`);await evaluate(`document.querySelector('input[value="record:${id}"]').click()`);await click('Abrir registro');await until("!document.querySelector('dialog[open]')&&!document.querySelector('[aria-label=\"Avanzar 5 segundos\"]').disabled");};
 const view=async id=>{const timing=await evaluate(`new Promise(resolve=>{const b=document.querySelector('[data-view-id="${id}"]');if(!b)throw Error('View missing');const start=performance.now();b.focus();b.click();requestAnimationFrame(()=>requestAnimationFrame(()=>resolve({view:'${id}',clickToTwoAnimationFramesMs:performance.now()-start})))})`);evidence.viewSwitchTimings.push(timing);await until(`document.querySelector('.research-monitor').dataset.operationalView==='${id}'`);};
 const zoom=async factor=>{const{targetId:zid}=await call('Target.createTarget',{url:'chrome://settings/appearance'}),{sessionId:zs}=await call('Target.attachToTarget',{targetId:zid,flatten:true});await delay(300);await call('Runtime.evaluate',{expression:`new Promise(r=>chrome.settingsPrivate.setDefaultZoom(${factor},()=>r(true)))`,awaitPromise:true},zs);await call('Target.closeTarget',{targetId:zid});await cmd('Page.bringToFront');await delay(200);};
 await cmd('Page.enable');await cmd('Runtime.enable');await cmd('Page.bringToFront');await cmd('Emulation.setFocusEmulationEnabled',{enabled:true});await viewport();await cmd('Page.navigate',{url:frontendUrl});await until("document.querySelector('.research-monitor')");await badge();await theme('light');
 const upload=async()=>{const csv=fixture.archived?.csv;const text=csv?.text||['device_id,device_session_id,firmware_build_id,source,sample_index,time_ms,acquisition_sampling_rate_hz,value',...Array.from({length:6001},(_,i)=>['ARTIFICIAL-E7','ARTIFICIAL-FC','test-fw','A0',i,i*5,200,500+200*Math.exp(-(((i%160-60)/4)**2))].join(','))].join('\n');await evaluate(`(()=>{const d=new DataTransfer();d.items.add(new File([${JSON.stringify(text)}],${JSON.stringify(csv?.name||'E7-ARTIFICIAL.csv')},{type:'text/csv'}));const x=document.querySelector('input[type=file]');x.files=d.files;x.dispatchEvent(new Event('change',{bubbles:true}));})()`);await until("!document.querySelector('[aria-label=\"Avanzar 5 segundos\"]').disabled");};
 if (phase === 'fc-reference') {
   await checkFcReference({ evaluate, until, click, key, cmd, fixture, view, theme, viewport, check, shot, upload, play, pause });
   assert.deepEqual(evidence.consoleErrors, []);
 } else if (phase === 'fc-sound') {
   evidence.kind='Archived physical device recordings via local CSV Replay or a local WebSocket fixture; real frontend and Web Audio scheduler';
   evidence.limitations=['Archived captures have no independent heart-rate or rhythm reference.', 'Audio scheduling is observed in Chromium. Physical audibility, a new Directo acquisition and clinical performance are outside this test.'];
   await evaluate("document.querySelector('#e7-review-badge').textContent='PRUEBA · captura física archivada · sin referencia clínica'");
   await checkFcSound({ evaluate, until, click, cmd, fixture, view, theme, check, shot, pause, delay, root, output });
   assert.deepEqual(evidence.consoleErrors, []);
 } else {
 await shot('directo-sin-senal-light');
 if(!baseline&&!['lifecycle','archived','profiles','preview','cards','review'].includes(phase)){
  for(const t of ['light','dark'])for(const id of ['monitor','focus','review']){await theme(t);await view(id);await measure(`empty-${id}-${t}`);await shot(`empty-${id}-${t}`);}
  await view('monitor');await theme('light');
 }
 await click('Replay');await click('MIT-BIH');await record('210');await play();await until("document.querySelector('.expert-decision-label')?.textContent==='AFIB'");await until("document.querySelector('.inference-panel .reference-cell:nth-child(2) dd')?.textContent==='AFIB'");if(phase==='review')await until("/Historial \\([2-9]/.test(document.querySelector('.expert-criterion-links button:last-child')?.textContent)");await pause();
 if(baseline){for(const t of ['light','dark']){await theme(t);await measure('baseline-'+t);await shot('baseline-'+t);}check('Baseline actual preserved frontend, synthetic boundaries');}
 else{
  // Lifecycle assertions added below: same React node, source, sessions and history.
  // Pausing ends the run. Wait for the committee to finish preparing the paused source.
  await until("document.querySelector('.expert-criterion-status')?.dataset.phase === 'ready'");
  await evaluate("window.__e7Canvas=document.querySelector('canvas');true");
  const identity=await evaluate("({source:document.querySelector('.source-identity')?.innerText||document.querySelector('.library-source-notice')?.innerText,clock:document.querySelector('.replay-timeline')?.innerText,v3:document.querySelector('.rhythm-result')?.innerText,expert:document.querySelector('.expert-criterion')?.innerText})");
  for (const field of ['source', 'clock', 'v3', 'expert']) {
    assert.ok(identity[field]?.trim(), 'Missing paused view snapshot field: ' + field);
  }
  const counts=fixture.counts();for(const id of ['focus','review','monitor']){await view(id);assert.ok(await evaluate("window.__e7Canvas===document.querySelector('canvas')"));assert.deepEqual(fixture.counts(),counts,'View switch must not perform network lifecycle work');}
  assert.deepEqual(await evaluate("({source:document.querySelector('.source-identity')?.innerText||document.querySelector('.library-source-notice')?.innerText,clock:document.querySelector('.replay-timeline')?.innerText,v3:document.querySelector('.rhythm-result')?.innerText,expert:document.querySelector('.expert-criterion')?.innerText})"),identity);
  check('Three views preserve paused source, clock, results, exact canvas DOM and network counts',{counts});
  for(const id of ['focus','review','monitor'])await pointerView(id);
  assert.deepEqual(fixture.counts(),counts);assert.ok(await evaluate("window.__e7Canvas===document.querySelector('canvas')"));check('Native pointer reaches all header view controls without overlay interception or lifecycle requests');
  await evaluate("document.querySelector('[data-view-id=monitor]').focus()");await key('ArrowRight',39);assert.equal(await evaluate("document.activeElement.dataset.viewId"),'focus');await key('Enter',13);await until("document.querySelector('.research-monitor').dataset.operationalView==='focus'");await key('End',35);await key('Enter',13);await until("document.querySelector('.research-monitor').dataset.operationalView==='review'");const focus=await evaluate("(()=>{const e=document.activeElement,s=getComputedStyle(e),r=e.getBoundingClientRect();return {id:e.dataset.viewId,outline:s.outlineStyle,outlineWidth:s.outlineWidth,width:r.width,height:r.height}})()");assert.ok(focus.outline!=='none'&&parseFloat(focus.outlineWidth)>=1);check('Keyboard Arrow/End/Enter navigation and visible focus',{focus});
  if(!['lifecycle','archived','profiles','preview','cards','review'].includes(phase))for(const t of ['light','dark'])for(const[w,h]of[[1920,1080],[1536,864],[1366,768],[1280,800],[390,844],[320,740]])for(const id of ['monitor','focus','review']){await viewport(w,h);await theme(t);await view(id);await measure(`${id}-${t}-${w}`);if(w===1920)await contrast(`${id}-${t}`);if(w===1920||w===1366||w===390||w===320)await shot(`${id}-${t}-${w}`);}
  if(!['lifecycle','archived','profiles','preview','cards','review'].includes(phase)){await viewport();await theme('light');await zoom(2);for(const id of ['monitor','focus','review']){await view(id);await measure(`${id}-native200`);await shot(`${id}-native200`);}await zoom(1);await view('monitor');
  await click('Pantalla completa');await until('document.fullscreenElement');for(const id of ['focus','review','monitor'])await view(id);await shot('fullscreen');await click('Salir de pantalla completa');check('Native fullscreen preserves one canvas through all views');}

  const waitFor=async test=>{for(let i=0;i<300;i++){if(test())return;await delay(100);}throw Error('Fixture condition timeout');};
  const cycle=async()=>{for(const id of ['focus','review','monitor'])await view(id);};
  const frozenClock=()=>evaluate("document.querySelector('.replay-timeline input').value");
  const fresh=async()=>{for(const k of ['start','window','stop'])fixture.release(k);Object.assign(fixture.behavior,{holdStart:false,holdWindow:false,holdStop:false,failStop:false,committeeDisagreement:false});await cmd('Page.navigate',{url:'about:blank'});await delay(300);await viewport();await cmd('Page.navigate',{url:frontendUrl});await until("document.querySelector('.research-monitor')");await badge();await view('monitor');await theme('light');};
  const setup=async id=>{await fresh();await click('Replay');await click('MIT-BIH');await record(id);};
  const setRange=async value=>{await evaluate(`(()=>{const x=document.querySelector('.replay-timeline input');Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(x,${value});x.dispatchEvent(new Event('input',{bubbles:true}));x.dispatchEvent(new Event('change',{bubbles:true}));})()`);await delay(150);};
  if(phase==='review'){
   assert.ok(fixture.archived,'Review regression requires original permitted archived samples');
   evidence.kind='Actual React review UI with original permitted archived samples and fabricated agreement/disagreement responses';
   evidence.limitations[0]='Only history presentation is tested. Both the agreement and disagreement examples are fabricated model responses; no scientific performance is measured.';
   const element=async selector=>evaluate(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});if(!e)throw Error('Missing '+${JSON.stringify(selector)});e.scrollIntoView({block:'center',inline:'nearest'});const r=e.getBoundingClientRect();return {rect:r.toJSON(),point:{x:r.left+r.width/2,y:r.top+r.height/2},hit:e.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2)),disabled:!!e.disabled,viewport:{width:innerWidth,height:innerHeight},outline:getComputedStyle(e).outlineStyle};})()`);
   const nativeClick=async selector=>{const g=await element(selector);assert.ok(g.hit&&!g.disabled,'Action reachable '+selector);await cmd('Input.dispatchMouseEvent',{type:'mouseMoved',...g.point});await cmd('Input.dispatchMouseEvent',{type:'mousePressed',...g.point,button:'left',clickCount:1});await cmd('Input.dispatchMouseEvent',{type:'mouseReleased',...g.point,button:'left',clickCount:1});await delay(100);return g;};
   const chooser=kind=>'.review-kind-controls button:nth-child('+(kind==='v3'?1:2)+')';
   const choose=async(kind,label)=>{
    const previous=await evaluate("document.querySelector('.review-history').dataset.reviewKind");
    await nativeClick(chooser(kind));
    assert.equal(await evaluate("document.querySelector('.review-history').dataset.reviewKind"),kind);
    assert.ok(await evaluate(`document.querySelector(${JSON.stringify(chooser(kind))}).getAttribute('aria-pressed')==='true'`));
    if(previous!==kind)assert.equal(await evaluate("document.querySelector('.review-detail').dataset.hasSelection"),'false','Changing producer clears prior detail');
    await until("document.querySelector('.review-history-item button')");
    const list=await evaluate("({heading:document.querySelector('.review-history-heading').innerText,aria:document.querySelector('.review-history').getAttribute('aria-label'),items:[...document.querySelectorAll('.review-history-item button')].map(b=>b.innerText)})");
    assert.ok(list.aria.includes(kind==='v3'?'ensemble de CNN':'Criterio de expertos'));
    assert.ok(list.heading.includes(kind==='v3'?'ensemble de CNN':'Criterio'));
    await nativeClick('.review-history-item button');await until("document.querySelector('.review-detail-heading')");
    const selected=await evaluate("({heading:document.querySelector('.review-detail-heading').innerText,label:document.querySelector('.review-detail-heading [data-result]').dataset.result,body:document.querySelector('.review-detail').innerText,interval:document.querySelector('.review-detail-heading h3').textContent})");
    assert.equal(selected.label,label);assert.ok(selected.heading.toLocaleLowerCase('es').includes(kind==='v3'?'ensemble de 3 cnn':'criterio de expertos'),JSON.stringify(selected));
    await nativeClick(chooser(kind));assert.equal(await evaluate("document.querySelector('.review-detail').dataset.hasSelection"),'true','Clicking selected producer preserves selected interval');
    assert.equal(await evaluate("document.querySelector('.review-detail-heading h3').textContent"),selected.interval);
    return {kind,list,selected};
   };
   const detailGeometry=async name=>{
    const g=await evaluate(`(()=>{const d=document.querySelector('.review-detail'),s=getComputedStyle(d);return {width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,rect:d.getBoundingClientRect().toJSON(),clientHeight:d.clientHeight,scrollHeight:d.scrollHeight,clientWidth:d.clientWidth,scrollWidth:d.scrollWidth,scrollTop:d.scrollTop,maxHeight:s.maxHeight,overflowY:s.overflowY,workspaceScroll:document.querySelector('.monitor-workspace').scrollTop,producer:document.querySelector('.review-history').dataset.reviewKind,heading:document.querySelector('.review-detail-heading')?.innerText}})()`);
    assert.equal(g.overflowY,'visible',name+' no internal history-detail scroller');assert.equal(g.maxHeight,'none',name+' no fixed height cap');assert.ok(g.scrollHeight<=g.clientHeight+2,name+' detail content fits natural height '+JSON.stringify(g));assert.equal(g.scrollTop,0);assert.ok(g.documentWidth<=g.width+1&&g.scrollWidth<=g.clientWidth+2,name+' no horizontal overflow');check(name,{geometry:g});
   };
   const openExplanation=async()=>{if(!await evaluate("document.querySelector('.review-explanation').open"))await nativeClick('.review-explanation > summary');await until("document.querySelector('.review-explanation').open");if(!await evaluate("!!document.querySelector('.review-explanation .expert-technical-details')"))await nativeClick('.review-explanation .expert-explanation-content > button:last-child');await until("document.querySelector('.review-explanation .expert-technical-details')");};
   const reachable=async(name,selectors)=>{const targets=[];for(const selector of selectors){const g=await element(selector);assert.ok(g.hit&&!g.disabled&&g.rect.top>=-1&&g.rect.bottom<=g.viewport.height+1&&g.rect.left>=-1&&g.rect.right<=g.viewport.width+1,name+' target cropped '+JSON.stringify({selector,...g}));targets.push({selector,...g});}check(name,{targets});};
   await viewport();await view('review');await delay(300);const countsBefore=fixture.counts(),clockBefore=await frozenClock();
   const agreement=[];for(const kind of ['v3','criterion']){agreement.push(await choose(kind,'AFIB'));await shot('review-agreement-'+kind);}
   assert.notEqual(agreement[0].selected.body,agreement[1].selected.body);assert.deepEqual(fixture.counts(),countsBefore);assert.equal(await frozenClock(),clockBefore);check('Equal AFIB labels still switch producer, history heading and distinct selected detail; active filter retains selection',{agreement});
   for(const t of ['light','dark'])for(const[w,h]of[[1920,1080],[1366,768]]){
    await viewport(w,h);await theme(t);await view('review');
    for(const kind of ['v3','criterion']){
     await choose(kind,'AFIB');if(kind==='criterion')await openExplanation();
     await detailGeometry(`review-${kind}-${t}-${w}-natural-height`);
     await reachable(`review-${kind}-${t}-${w}-controls`,kind==='criterion'?['.review-detail-heading button','.review-explanation > summary','.review-explanation .expert-technical-details > button']:['.review-detail-heading button','.review-metadata']);
     await evaluate("document.querySelector('.review-detail').scrollIntoView({block:'start'})");await shot(`review-${kind}-${t}-${w}-detail`);
     if(kind==='criterion'){await evaluate("document.querySelector('.expert-technical-details > button').scrollIntoView({block:'center'})");await shot(`review-${kind}-${t}-${w}-bottom`);}
    }
   }
   await viewport();await zoom(2);await choose('criterion','AFIB');await openExplanation();await detailGeometry('review-criterion-native200-natural-height');await reachable('review-criterion-native200-controls',['.review-detail-heading button','.review-explanation > summary','.review-explanation .expert-technical-details > button']);await shot('review-native200-technical-bottom');await zoom(1);
   // This card has its own presentation selection. Opening its existing history
   // and returning to latest must not transport, seek, or recompute anything.
   for(const t of ['light','dark'])for(const layout of ['monitor','focus']){
    await viewport();await theme(t);await view(layout);await nativeClick('.expert-criterion-links button:last-child');await until("document.querySelector('dialog[open] .expert-history-row')");
    await evaluate("[...document.querySelectorAll('dialog[open] .expert-history-row')].at(-1).click()");await until("!document.querySelector('dialog[open]')&&document.querySelector('.expert-text-button')");
    const g=await element('.expert-text-button');const style=await evaluate("(()=>{const s=getComputedStyle(document.querySelector('.expert-text-button'));return {borderWidth:s.borderWidth,borderStyle:s.borderStyle,background:s.backgroundColor,color:s.color,padding:s.padding}})()");assert.ok(g.rect.height>=44&&g.hit&&!g.disabled,'Return-to-latest must be a visible standard-size button');assert.ok(parseFloat(style.borderWidth)>0&&style.borderStyle!=='none');await shot(`return-latest-${layout}-${t}`);await nativeClick('.expert-text-button');await until("!document.querySelector('.expert-text-button')");check(`Return-to-latest ${layout} ${t} is visible, bordered and at least44px`,{geometry:g,style});
   }
   await view('review');assert.ok(await evaluate("window.__e7Canvas===document.querySelector('canvas')"));assert.deepEqual(fixture.counts(),countsBefore);assert.equal(await frozenClock(),clockBefore);check('Review filters, explanations, technical detail and card return-to-latest preserve canvas, paused clock and HTTP/WS lifecycle');
   await setup('210');fixture.behavior.committeeDisagreement=true;await play();await until("document.querySelector('.expert-decision-label')?.textContent==='N'");await until("document.querySelector('.inference-panel .reference-cell:nth-child(2) dd')?.textContent==='AFIB'");await pause();await delay(300);await view('review');
   const disagreementClock=await frozenClock(),disagreementCounts=fixture.counts();const disagreement=[];
   for(const kind of ['v3','criterion']){disagreement.push(await choose(kind,kind==='v3'?'AFIB':'N'));await evaluate("document.querySelector('.review-detail').scrollIntoView({block:'start'})");await shot('review-controlled-disagreement-'+kind);}
   assert.notEqual(disagreement[0].selected.label,disagreement[1].selected.label);assert.deepEqual(fixture.counts(),disagreementCounts);assert.equal(await frozenClock(),disagreementClock);check('Controlled fabricated disagreement changes both list and selected outcome: V3 AFIB versus committee N',{disagreement,scope:'Original MIT-BIH210 samples; all votes fabricated. This is a UI counterexample, not measured model behavior.'});
  }
  if(phase==='cards'){
   assert.ok(fixture.archived,'Cards regression requires original permitted archived samples');
   evidence.kind='Actual React frontend and original permitted archived samples; fabricated analysis responses; focused card geometry regression';
   evidence.limitations[0]='Only archived sample replay and UI contracts are tested. Model responses are fabricated; no trained inference or diagnostic accuracy measurement.';
   const inspectCards=async(name,fullyVisible=false)=>{
    await delay(200);
    const g=await evaluate(`(()=>{const pack=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return {className:e.className,rect:r.toJSON(),clientHeight:e.clientHeight,scrollHeight:e.scrollHeight,clientWidth:e.clientWidth,scrollWidth:e.scrollWidth,scrollTop:e.scrollTop,overflowY:s.overflowY,overflowX:s.overflowX}};return {width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,runtime:document.querySelector('.app-header-runtime')?.innerText,replayClock:document.querySelector('.replay-timeline')?.innerText,workspace:pack(document.querySelector('.monitor-workspace')),dock:pack(document.querySelector('.metrics-panel')),cards:[...document.querySelectorAll('.metrics-panel > section')].map(pack)}})()`);
    assert.ok(g.documentWidth<=g.width+1,name+' horizontal overflow');
    for(const card of g.cards){
     assert.equal(card.overflowY,'visible',name+' card must not have internal scrolling '+JSON.stringify(card));
     assert.ok(card.scrollHeight<=card.clientHeight+2,name+' clipped card content '+JSON.stringify(card));
     assert.ok(card.scrollWidth<=card.clientWidth+2,name+' card horizontal overflow '+JSON.stringify(card));
     assert.equal(card.scrollTop,0,name+' cards must not be scroll containers');
     if(fullyVisible)assert.ok(card.rect.top>=0&&card.rect.bottom<=g.height+1,name+' entire card visible at desktop '+JSON.stringify(card));
    }
    assert.equal(g.dock.overflowY,'visible',name+' dock has no internal scroll');
    check(name,{geometry:g,fullyVisible});return g;
   };
   const targetPoint=async(selector,scroll=false)=>evaluate(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});if(!e)throw Error('Missing card action '+${JSON.stringify(selector)});if(${scroll})e.scrollIntoView({block:'center',inline:'nearest'});const r=e.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2,s=getComputedStyle(e);return {rect:r.toJSON(),width:innerWidth,height:innerHeight,hit:e.contains(document.elementFromPoint(x,y)),disabled:!!e.disabled,point:{x,y},outline:s.outlineStyle,workspaceScroll:document.querySelector('.monitor-workspace').scrollTop,documentScroll:scrollY};})()`);
   const assertReachable=async(name,selectors,scroll=false)=>{
    const actions=[];for(const selector of selectors){const g=await targetPoint(selector,scroll);assert.ok(g.rect.top>=-1&&g.rect.bottom<=g.height+1&&g.rect.left>=-1&&g.rect.right<=g.width+1,name+' action clipped '+selector+' '+JSON.stringify(g));assert.ok(g.hit&&!g.disabled,name+' action covered/disabled '+selector+' '+JSON.stringify(g));actions.push({selector,...g});}
    check(name,{actions,outerScrollAllowed:scroll});
   };
   const pointerAction=async selector=>{const g=await targetPoint(selector,true);assert.ok(g.hit&&!g.disabled);await cmd('Input.dispatchMouseEvent',{type:'mouseMoved',...g.point});await cmd('Input.dispatchMouseEvent',{type:'mousePressed',...g.point,button:'left',clickCount:1});await cmd('Input.dispatchMouseEvent',{type:'mouseReleased',...g.point,button:'left',clickCount:1});await until("document.querySelector('dialog[open]')");await key('Escape',27);await until("!document.querySelector('dialog[open]')");};
   const resetOuterScroll=()=>evaluate("document.querySelector('.monitor-workspace').scrollTop=0;scrollTo(0,0)");
   const mitActions=['.inference-action-bar button:last-child','.candidate-button','.expert-criterion-links button:first-child','.expert-criterion-links button:last-child','.expert-context-action'];
   const csvActions=['.fc-color-legend','.fc-support > summary','.inference-action-bar button:last-child','.paired-metrics .compact-reading:first-child strong','.paired-metrics .compact-reading:last-child strong'];
   await viewport();await view('focus');await play();await delay(300);await until("document.querySelector('.candidate-button')");await click('0.5×');await until("document.querySelector('[aria-label=\"Detener análisis del Criterio de expertos\"]')&&!document.querySelector('[aria-label=\"Detener análisis del Criterio de expertos\"]').disabled");
   for(const t of ['light','dark']){await theme(t);await resetOuterScroll();await inspectCards('cards-mitbih-results-'+t+'-1920',true);await assertReachable('cards-mitbih-actions-'+t+'-1920',mitActions);await shot('cards-mitbih-results-'+t+'-1920');console.log('SCREENSHOT '+path.join(output,'cards-mitbih-results-'+t+'-1920.png'));}
   await pause();
   for(const [w,h] of [[1536,864],[1366,768],[1201,800]]){await viewport(w,h);await theme('light');await resetOuterScroll();await inspectCards('cards-mitbih-'+w);await assertReachable('cards-mitbih-reachable-'+w,mitActions,true);await shot('cards-mitbih-'+w+'-outer-scroll');}
   await viewport();await zoom(2);await inspectCards('cards-mitbih-native200');await assertReachable('cards-mitbih-native200-reachable',mitActions,true);await shot('cards-mitbih-native200-actions');await zoom(1);
   const clock=await frozenClock(),network=fixture.counts();
   for(const selector of mitActions.slice(0,4))await pointerAction(selector);
   assert.equal(await frozenClock(),clock);assert.deepEqual(fixture.counts(),network);check('All four Panorámica history/candidate/explanation actions open and close through native pointer without transport or clock changes');
   await evaluate("document.querySelector('.inference-action-bar button:last-child').focus()");let focused=false;for(let n=0;n<30;n++){await key('Tab',9);if(await evaluate("document.activeElement===document.querySelector('.expert-criterion-links button:last-child')")){focused=true;break;}}assert.ok(focused);const keyboardTarget=await targetPoint('.expert-criterion-links button:last-child');assert.ok(keyboardTarget.hit&&keyboardTarget.rect.bottom<=keyboardTarget.height+1&&keyboardTarget.rect.top>=0);check('Keyboard Tab reaches lower committee history with visible focus',{geometry:keyboardTarget});
   for(const id of ['monitor','review']){await view(id);await measure('cards-preserved-'+id);assert.ok(await evaluate("window.__e7Canvas===document.querySelector('canvas')"));await shot('cards-preserved-'+id);}assert.equal(await frozenClock(),clock);assert.deepEqual(fixture.counts(),network);check('Focused layout correction preserves exact ECG canvas, paused source clock and analysis network counts in Monitor and Revisión');
   await fresh();await click('Replay');await upload();await play();await until("Number.parseFloat(document.querySelector('.fc-reading strong')?.textContent)>0");await click('0.5×');await view('focus');
   for(const t of ['light','dark']){await theme(t);await resetOuterScroll();await inspectCards('cards-csv-results-'+t+'-1920',true);await assertReachable('cards-csv-actions-'+t+'-1920',csvActions);await shot('cards-csv-results-'+t+'-1920');console.log('SCREENSHOT '+path.join(output,'cards-csv-results-'+t+'-1920.png'));}
   await pause();
   for(const [w,h] of [[1536,864],[1366,768],[1201,800]]){await viewport(w,h);await theme('light');await resetOuterScroll();await inspectCards('cards-csv-'+w);await assertReachable('cards-csv-reachable-'+w,csvActions,true);await shot('cards-csv-'+w+'-outer-scroll');}
   await evaluate("document.querySelector('.fc-support').open=true");await inspectCards('cards-csv-1201-fc-expanded');await assertReachable('cards-csv-1201-expanded-reachable',csvActions,true);await shot('cards-csv-1201-fc-expanded');
   await viewport();await zoom(2);await inspectCards('cards-csv-native200-expanded');await assertReachable('cards-csv-native200-expanded-reachable',csvActions,true);await shot('cards-csv-native200-expanded-actions');await zoom(1);
   check('Cards phase uses original permitted archived MIT-BIH 210 and CSV only; no trained inference or acquisition',{archivedSamplesSha256:evidence.archivedSamplesSha256});
  }
  if(phase==='preview'){
   await viewport();await theme('light');await view('focus');await measure('preview-focus-1920-mitbih');await shot('preview-focus-1920-mitbih');
   await viewport(1366,768);await view('review');await until("document.querySelector('.review-history-item button')");await evaluate("document.querySelector('.review-history-item button').click()");await until("document.querySelector('.review-detail-heading')");await measure('preview-review-1366-selected');await shot('preview-review-1366-selected');
   await fresh();await click('Replay');await upload();await play();await delay(3500);await pause();await view('focus');await measure('preview-focus-1920-csv');await shot('preview-focus-1920-csv');
   for(const id of ['monitor','focus','review']){await viewport(320,740);await view(id);await measure('preview-'+id+'-320');await shot('preview-'+id+'-320');}
  }
  if(!['visual','archived','profiles','preview','cards','review'].includes(phase)){
   await viewport();await theme('light');await view('review');const c=fixture.counts(),clockBefore=await frozenClock();
   await until("document.querySelector('.review-history-item button')");await evaluate("document.querySelector('.review-history-item button').click()");await until("document.querySelector('.review-detail-heading')");await shot('review-v3-historical-detail');
   await evaluate("document.querySelectorAll('.review-kind-controls button')[1].click()");await until("document.querySelector('.review-history-item button')");await evaluate("document.querySelector('.review-history-item button').click()");await until("document.querySelector('.review-explanation')");await evaluate("document.querySelector('.review-explanation').open=true;document.querySelector('.review-explanation').scrollIntoView({block:'start'})");await shot('review-criterion-mathematical-detail');
   await viewport(390,844);await evaluate("document.querySelector('.review-detail').scrollIntoView({block:'start'})");await shot('mobile-historical-detail-reachable');
   const reachStop=async name=>{await evaluate("document.querySelector('.inference-action-bar button:last-child').focus()");let reached=false;for(let n=0;n<50;n++){await key('Tab',9);if(await evaluate("document.activeElement===document.querySelector('.expert-context-action')")){reached=true;break;}}assert.ok(reached,name+' keyboard must reach committee STOP');const g=await evaluate("(()=>{const e=document.activeElement,r=e.getBoundingClientRect();return {top:r.top,bottom:r.bottom,left:r.left,right:r.right,width:r.width,height:r.height,viewportWidth:innerWidth,viewportHeight:innerHeight,outline:getComputedStyle(e).outlineStyle}})()");assert.ok(g.top>=-1&&g.bottom<=g.viewportHeight+1&&g.left>=-1&&g.right<=g.viewportWidth+1,name+' keyboard focus scroll');check(name,{geometry:g});await shot(name);};
   await reachStop('mobile-keyboard-stop-reachable');await viewport();await zoom(2);await reachStop('native200-keyboard-stop-reachable');await zoom(1);await viewport();
   assert.equal(await frozenClock(),clockBefore);assert.deepEqual(fixture.counts(),c);check('Historical V3/committee inspection preserves original paused ECG position and causes no request');
   await view('monitor');await play();const playingStart=Number(await frozenClock()),networkBefore=fixture.counts();await cycle();await delay(700);assert.ok(Number(await frozenClock())>playingStart);assert.equal(fixture.counts().starts,networkBefore.starts);assert.equal(fixture.counts().sockets,networkBefore.sockets);await pause();check('Playing replay advances continuously across all views without new START or websocket');
   await setup('100');fixture.behavior.holdStart=true;await play();await waitFor(()=>fixture.held.start.length===2);const pendingStart=fixture.counts();await cycle();assert.deepEqual(fixture.counts(),pendingStart);fixture.behavior.holdStart=false;fixture.release('start');await until("document.querySelector('.inference-panel .reference-cell:nth-child(2) dd')?.textContent==='N'");await until("document.querySelector('.expert-decision-label')?.textContent==='N'");check('V3 and committee pending START survive view switching; exactly two isolated sessions');
   fixture.behavior.holdStop=true;await click('Detener análisis del ensemble de CNN');await click('Detener análisis del Criterio de expertos');await waitFor(()=>fixture.held.stop.length===2);const pendingStop=fixture.counts();await cycle();assert.deepEqual(fixture.counts(),pendingStop);fixture.behavior.holdStop=false;fixture.release('stop');await until("document.querySelector('[aria-label=\"Reanudar análisis del ensemble de CNN\"]')&&!document.querySelector('[aria-label=\"Reanudar análisis del ensemble de CNN\"]').disabled");await until("document.querySelector('[aria-label=\"Reanudar análisis del Criterio de expertos\"]')");await shot('manual-stop-both');const stopStarts=fixture.counts().starts;await cycle();await delay(700);assert.equal(fixture.counts().starts,stopStarts);await pause();check('Pending STOP then manual suspension persist for V3/committee across all views and replay advance');
   await click('Reanudar análisis del ensemble de CNN');await click('Reanudar análisis del Criterio de expertos');await play();await waitFor(()=>fixture.counts().starts===stopStarts+2);await pause();check('Explicit resume creates exactly one replacement session per analysis');
   await setup('201');fixture.behavior.holdWindow=true;await play();await waitFor(()=>fixture.held.window.length>=2);const pendingWindow=fixture.counts();await cycle();assert.deepEqual(fixture.counts(),pendingWindow);fixture.behavior.holdWindow=false;fixture.release('window');await until("document.querySelector('.expert-decision-label')");await until("document.querySelector('.inference-panel .reference-cell:nth-child(2) dd')?.textContent==='AFIB'");await pause();check('Pending V3 and committee outputs retained in current source during view switching');await shot('record-201-both');
   await view('review');await setRange(40);await cycle();assert.equal(await frozenClock(),'40');await until("!document.querySelector('.review-detail-heading')");check('Seek remains an explicit source execution reset; views do not resurrect selected old history');
   await setup('210');fixture.behavior.holdWindow=true;await play();await waitFor(()=>fixture.held.window.length>=2);await view('review');await click('Capturas / CSV');await cycle();fixture.behavior.holdWindow=false;fixture.release('window');await delay(300);assert.equal(await evaluate("document.querySelectorAll('.expert-decision-label').length"),0);assert.ok(!await evaluate("document.querySelector('.rhythm-result')?.getAttribute('data-window-id')?.includes('/210')"));await view('review');assert.equal(await evaluate("document.querySelectorAll('.review-detail-heading').length"),0);check('Late V3/committee responses after actual source change cannot repopulate any view');await shot('late-response-source-invalidated');
   await setup('100');await play();await until("document.querySelector('.expert-decision-label')?.textContent==='N'");fixture.behavior.failStop=true;await click('Detener análisis del Criterio de expertos');await until("document.querySelector('.expert-criterion-status')?.textContent.includes('Parada sin confirmar')");await cycle();await shot('stop-unconfirmed');const retryStarts=fixture.counts().starts;fixture.behavior.failStop=false;await click('Reintentar parada del Criterio de expertos');await until("document.querySelector('[aria-label=\"Reanudar análisis del Criterio de expertos\"]')");assert.equal(fixture.counts().starts,retryStarts);check('Unconfirmed committee STOP remains visible in each view; explicit retry creates no new session');
   await fresh();await click('Replay');await upload();await play();await until("Number.parseFloat(document.querySelector('.fc-reading strong')?.textContent)>0");await pause();const adcRequests=fixture.requests.filter(r=>r.url.includes('expert-criterion')).length;const fc=await evaluate("document.querySelector('.fc-reading').textContent");for(const id of ['monitor','focus','review']){await view(id);assert.equal(await evaluate("document.querySelectorAll('.expert-criterion').length"),0);assert.equal(await evaluate("document.querySelector('.fc-reading').textContent"),fc);await measure('csv-'+id);await shot('csv-'+id);}assert.equal(fixture.requests.filter(r=>r.url.includes('expert-criterion')).length,adcRequests);check('CSV retains FC and excludes committee across every view');
   await view('monitor');await setRange(90);await play();await until("[...document.querySelectorAll('button')].some(b=>b.textContent.trim()==='Reproducir')");await cycle();check('Normal CSV EOF remains ended across all views');await shot('csv-eof');
   await click('Directo');await waitFor(()=>fixture.counts().openSockets>0);fixture.live();await until("document.querySelector('.fc-reading strong')?.textContent==='75'");fixture.live(4001,4000);await delay(250);const liveCounts=fixture.counts();for(const id of ['focus','review','monitor']){await view(id);assert.equal(fixture.counts().sockets,liveCounts.sockets);assert.equal(await evaluate("document.querySelectorAll('.expert-criterion').length"),0);await measure('directo-'+id);await shot('directo-'+id);}check('Local WebSocket Directo keeps connection and excludes committee across views');
   fixture.disconnect();await delay(100);await cycle();await waitFor(()=>fixture.counts().sockets>liveCounts.sockets);fixture.live(8001,4000);check('Controlled WebSocket disconnection/reconnection survives view switching');
  }


  if(phase==='all'||phase==='profiles'){
   const profilesStart = fixture.requests.length;
   const expectedProfiles = new Set(contextContract.policies.map(profile => profile.ref));
   assert.ok(expectedProfiles.size > 0, 'The temporal profile contract must declare profiles to exercise');
   for(const profile of contextContract.policies){
    await setup('100');await click('Configurar análisis');
    await until("document.querySelector('[aria-label=\"Perfil de análisis\"]')&&!document.querySelector('[aria-label=\"Perfil de análisis\"]').disabled");
    const ref=JSON.stringify(profile.ref);
    // The select is editable before capabilities finish loading. Wait for the
    // requested advertised option, instead of mistaking preparation for denial.
    await until(`[...document.querySelector('[aria-label="Perfil de análisis"]').options].some(option=>option.value===${ref}&&!option.disabled)`);
    await evaluate(`(()=>{const x=document.querySelector('[aria-label="Perfil de análisis"]');const option=[...x.options].find(o=>o.value===${ref});if(!option||option.disabled)throw Error('Existing profile unavailable');Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(x,${ref});x.dispatchEvent(new Event('change',{bubbles:true}));})()`);
    await key('Escape',27);await until("!document.querySelector('dialog[open]')");
    const startIndex = fixture.requests.length;
    await play();await until("document.querySelector('.inference-panel .reference-cell:nth-child(2) dd')?.textContent==='N'");await pause();
    const windows = fixture.requests.slice(startIndex).filter(r => r.url === '/api/inference/windows');
    assert.ok(windows.length > 0, 'Playback must submit a window for ' + profile.ref);
    for (const {body: {window}} of windows) {
      assert.equal(window.temporal_policy_ref, profile.ref);
      assert.equal(window.end_tick - window.start_tick, profile.context_seconds * window.timebase.ticks_per_second);
    }
    const request = windows.at(-1), binding = request.body.window;
    const counter=fixture.counts(),result=await evaluate("document.querySelector('.rhythm-result').innerText");
    for(const id of ['focus','review','monitor']){await view(id);assert.equal(await evaluate("document.querySelector('.inference-panel [data-temporal-policy-ref]').dataset.temporalPolicyRef"),profile.ref);assert.equal(await evaluate("document.querySelector('.rhythm-result').innerText"),result);}
    assert.deepEqual(fixture.counts(),counter);
    check(`Existing ${profile.context_seconds}/${profile.stride_seconds} profile and original support retained across views`,{source:'synthetic software fixture',policy:profile.ref,support:{start:binding.start_tick,end:binding.end_tick,ticksPerSecond:binding.timebase.ticks_per_second},session:request.body.session_id});
   }
   const windowRequests = fixture.requests.slice(profilesStart).filter(r => r.url === '/api/inference/windows');
   assert.deepEqual(new Set(windowRequests.map(r => r.body.window.temporal_policy_ref)), expectedProfiles,
     'Every declared profile must produce a window receipt');
   for (const r of windowRequests) assert.equal(r.fixtureResponseValid, true, 'Invalid fixture receipt: ' + r.body.window.window_id);
   check('Synthetic V3 receipts satisfy existing pure frontend contract validator', {windows: windowRequests.length, profiles: expectedProfiles.size});
  }

  if(phase==='archived'){
   assert.ok(fixture.archived,'Archived mode requires explicit permitted inputs');
   evidence.kind='Actual frontend with archived original ECG and annotations; only model responses simulated';
   for(const id of ['210','100','201']){
    if(id!=='210'){await setup(id);await play();await until("document.querySelector('.inference-panel .reference-cell:nth-child(2) dd')?.textContent==='"+(id==='100'?'N':'AFIB')+"'");await pause();}
    for(const layout of ['monitor','focus','review']){await view(layout);await measure('archived-'+id+'-'+layout);await shot('archived-'+id+'-'+layout);}check('Original permitted '+id+' samples and independent reference displayed in three views; answers simulated');
    if(id==='210'){
     await theme('dark');for(const layout of ['focus','review']){await view(layout);await measure('archived-210-'+layout+'-dark-1920');await shot('archived-210-'+layout+'-dark-1920');}
     await theme('light');await viewport(1366,768);await view('review');await until("document.querySelector('.review-history-item button')");await evaluate("document.querySelector('.review-history-item button').click()");await until("document.querySelector('.review-detail-heading')");await measure('archived-210-review-selected-1366');await shot('archived-210-review-selected-1366');await viewport();
    }
   }
   await view('monitor');await setRange(19);await play();await until("document.querySelector('.inference-panel .reference-comparison')?.dataset.referenceStatus==='not_comparable'");await pause();await shot('archived-201-original-mixed-reference');check('Original annotated 201 transition retained as non-comparable reference, separate from fabricated model answer');
   await fresh();await click('Replay');await upload();await play();await delay(3500);await pause();for(const layout of ['monitor','focus','review']){await view(layout);await measure('archived-csv-'+layout);await shot('archived-csv-'+layout);}check('Original archived CSV ingestion/replay in three views; no committee or physical acquisition');
  }

 }
 }
 assert.deepEqual(evidence.exceptions,[]);check('No uncaught JavaScript exceptions');evidence.status='PASS';
}catch(error){if(captureFailure)await captureFailure().catch(()=>{});evidence.status='FAIL';evidence.error=error.stack;console.error(error);process.exitCode=1;}
finally{evidence.counts=fixture.counts();evidence.performanceInterpretation='Browser click to two requestAnimationFrame callbacks, including layout/compositor scheduling; neither model latency nor a human response-time measure.';evidence.requests=fixture.requests.map(r=>({method:r.method,url:r.url,created_session_id:r.created_session_id,stopped_session_id:r.stopped_session_id,held:r.held,fixture_response_valid:r.fixtureResponseValid,session_id:r.body?.session_id,binding:r.body?.window?{source:r.body.window.source_ref,window:r.body.window.window_id,start:r.body.window.start_tick,end:r.body.window.end_tick,ticks_per_second:r.body.window.timebase?.ticks_per_second,temporal_policy_ref:r.body.window.temporal_policy_ref}:null}));evidence.sourceHashesAfter=sourceHashes();evidence.changedDuringRun=Object.keys(evidence.sourceHashesBefore).filter(p=>evidence.sourceHashesBefore[p]!==evidence.sourceHashesAfter[p]);fs.writeFileSync(path.join(output,'receipt.json'),JSON.stringify(evidence,null,2));console.log(output);ws?.close();chrome.kill();await vite.close();await fixture.close();}
