import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { transformSync } from "rolldown/utils";
import { sha256Hex } from "./analyticalIdentity.js";
import { V3_TEMPORAL_POLICIES, V3_CONTEXT_PROFILES, temporalPolicyForStride } from './v3TemporalPolicy.js';
import { OWN_V3_ID } from "./ownV3Contract.js";
import { analysisAutomationAction } from './analysisAutomationPresentation.js';
import { arrhythmiaEntryKey, selectArrhythmiaOverlays } from './arrhythmiaOverlay.js';
import { analysisPresentation, expectedPresentation, formatOriginalInterval, intervalPresentation,
  modelPresentation, ownBudgetPresentation, originalEofNote, servicePresentation, sourcePresentation,
  technicalClipboardText, technicalMetadata } from "./inferencePresentation.js";

// Pure projections plus production components rendered on CPU through React
// server rendering. This neither runs a model nor asserts browser interaction.
const models = [
  { id: "fixture-v1", kind: "fixture", authorized: true, label: "Motor técnico de ejemplo", version: "1.0.0", hash: "a".repeat(64) },
  { id: "fcn-wang-seed42", kind: "real", authorized: false, label: "FCN-Wang · modelo real", version: "issue123_fcn_screening_01", hash: "b".repeat(64) }
];
const source = "issue142-artificial-reference-v1/201";
const window = { source_ref: source, signal_epoch_id: `${source}/epoch/0`, clock_id: `${source}/clock/source-index`,
  execution_id: "fixture-execution", window_id: "canonical-window-with-full-identity", start_tick: 3600, end_tick: 7200,
  ticks_per_second: 360, availability: "ready", reason_code: null, temporal_policy_ref: "full-policy-value", window_policy_ref: "full-materialized-policy" };
const example = { kind: "reference", manifest: { artificial: true, clinical_data: false },
  fragments: [{ signal: { identity: { source_id: source } } }] };
function entry(overrides = {}) { return { window: { ...window }, model_id: models[0].id,
  expected: { expected_label: "AFIB", eligible: true, reason: null }, result: { status: "available", predicted_class: "FIXTURE_A", technical_label: "FIXTURE_A", reason_code: null, detail_code: null }, ...overrides }; }
function context(overrides = {}) {
  return { mode: "replay", sourceKind: "reference", referenceProfile: true, example, sampleCount: 100,
    replayState: { loadedCount: 9000 }, analyticalState: { ...window, total_samples_received: 7200 },
    inference: { modelId: models[0].id, serviceState: { status: "ready", capabilities: { models } },
      state: { results: [entry()], generation: 2, pending: 0, inFlight: 0, dropped: 0, discardedHistory: 0 } }, ...overrides };
}
function freeze(value) {
  if (value && typeof value === "object") { Object.values(value).forEach(freeze); Object.freeze(value); }
  return value;
}
async function componentUrl(relativePath) {
  const url = new URL(relativePath, import.meta.url);
  const dialogUrl = relativePath.endsWith("InferencePanel.jsx") ? await componentUrl("../components/AppDialog.jsx") : null;
  const referenceUrl = relativePath.endsWith("InferencePanel.jsx") ? await componentUrl("../components/ReferenceComparison.jsx") : null;
  const iconsUrl = relativePath.endsWith("AppDialog.jsx") ? await componentUrl("../components/Icons.jsx") : null;
  let code = (await readFile(url, "utf8")).replace(/from\s+(["'])([^"']+)\1/g, (_match, _quote, specifier) =>
    `from ${JSON.stringify(specifier === "react" ? new URL("../../node_modules/react/index.js", import.meta.url).href : specifier === "./AppDialog" ? dialogUrl : specifier === './ReferenceComparison.jsx' ? referenceUrl : specifier === "./Icons" ? iconsUrl : new URL(specifier, url).href)}`);
  const transformed = transformSync(url.pathname, code, { lang: "jsx", jsx: { runtime: "classic", pragma: "React.createElement", pragmaFrag: "React.Fragment" } });
  assert.deepEqual(transformed.errors, []);
  code = `import React from ${JSON.stringify(new URL("../../node_modules/react/index.js", import.meta.url).href)};\n${transformed.code}`;
  return `data:text/javascript;base64,${Buffer.from(code).toString("base64")}`;
}
const component = async path => import(await componentUrl(path));
const { InferencePanel } = await component("../components/InferencePanel.jsx");

// Artificial accepted evidence for presentation only: no trained prediction,
// clinical sample, request acceptance shortcut or accuracy measurement.
function candidateContext(windowSeconds=8,fragments=[{startMs:14000,endMs:20000}]) {
  const model = { id:OWN_V3_ID, kind:'own_experimental', version:'test-v3', hash:'c'.repeat(64),
    class_order:['N','AFIB'], authorized:true, loaded:true, available:true };
  const originalWindow = {...window, channel_ref:'MLII'};
  const binding = {...originalWindow}; delete binding.ticks_per_second;
  const item = entry({window:originalWindow, binding, model_id:model.id, model_version:model.version,
    model_hash:model.hash, session_id:'artificial-session', expected:null,
    result:{...binding,status:'available',predicted_class:'AFIB',scores:[.7,.3],result_kind:'model',
      session_id:'artificial-session',window_ref:originalWindow.window_id,
      interval:{start_tick:3600,end_tick:7200,ticks_per_second:360},
      model_ref:`${model.id}/${model.version}/sha256:${model.hash}`} });
  const overlaySelection = selectArrhythmiaOverlays({results:[item],context:originalWindow,model});
  assert.equal(overlaySelection.intervals.length,1);
  const key = overlaySelection.intervals[0].key;
  const ctx = context({example:null,overlaySelection,
    visibleCandidates:{contextKey:overlaySelection.contextKey,windowSeconds,keys:[key],
      partialKeys:fragments.length===1&&fragments[0].startMs===10000&&fragments[0].endMs===20000?[]:[key],
      coverage:[{key,startMs:10000,endMs:20000,fragments,
        visibleDurationMs:fragments.reduce((sum,item)=>sum+item.endMs-item.startMs,0)}]}});
  ctx.inference = {...ctx.inference,modelId:model.id,serviceState:{status:'ready',capabilities:{models:[model]}},
    state:{...ctx.inference.state,results:[item],v3Session:{status:'STOPPED'}}};
  return ctx;
}

test('E5-C UX compact V3 preserves the accepted output, interval, visible candidates and independent reference in detail', () => {
  const ctx = candidateContext(); ctx.compact = true;
  const before = JSON.stringify(ctx); freeze(ctx);
  const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  const [main, details] = html.split('<dialog class="app-dialog analysis-dialog"');
  assert.match(main, /Análisis de ritmo/);
  assert.match(main, /Ensemble de 3 CNN 1D multiescala/);
  assert.match(main, /Resultado del modelo<\/dt><dd\b[^>]*>AFIB/);
  assert.match(main, /10,00–20,00 s/);
  assert.match(main, /Posible AFIB/);
  assert.match(main, /<section class="candidate-panel" aria-label="Ventanas candidatas visibles">/);
  assert.doesNotMatch(main, /<details[^>]*class="candidate-panel"/);
  assert.match(main, /En la gráfica · 1 ventana/);
  assert.doesNotMatch(main, /Referencia anotada/);
  assert.match(details, /La referencia anotada se consulta por separado/);
  assert.match(details, /Limitaciones y evaluación/);
  assert.equal(JSON.stringify(ctx), before);
});
test('E5-C UX compact V3 retains stop, source errors and unconfirmed cancellation above closed dialogs', () => {
  const ctx = candidateContext(); ctx.compact = true;
  ctx.inference.state.v3Session = { status: 'ACTIVE', error: 'Fallo de sesión artificial' };
  ctx.inference.stopWarning = 'Parada artificial sin confirmar';
  const main = renderToStaticMarkup(React.createElement(InferencePanel, ctx)).split('<dialog')[0];
  assert.match(main, /Detener sesión/);
  assert.match(main, /Fallo de sesión artificial/);
  assert.match(main, /Parada artificial sin confirmar/);
  assert.match(main, /Configurar/); assert.match(main, /Historial/);
});
test('E5-C UX compact presentation cannot replace an unavailable V3 result with a binary class', () => {
  const ctx = candidateContext(); ctx.compact = true;
  ctx.inference.state.results[0].result = { status: 'unavailable', predicted_class: null, reason_code: 'invalid_data' };
  ctx.overlaySelection = null; ctx.visibleCandidates = null;
  const main = renderToStaticMarkup(React.createElement(InferencePanel, ctx)).split('<dialog')[0];
  assert.doesNotMatch(main, /<dd\b[^>]*>(N|AFIB)<\/dd>/);
});

test('Automatic V3 ready presentation has no required start and does not call controls while rendering', () => {
  const ctx=candidateContext();ctx.inference.state.results=[];let calls=0;
  ctx.automation={phase:'ready',status:'Análisis automático listo',canStop:false,stop:()=>calls++,resume:()=>calls++};
  const main=renderToStaticMarkup(React.createElement(InferencePanel,ctx)).split('<dialog')[0];
  assert.match(main,/Análisis automático listo/);assert.doesNotMatch(main,/Iniciar sesión|Sin iniciar|Detener análisis/);
  assert.equal(calls,0);
});
test('Automatic V3 can be stopped before its first complete segment and keeps an explicit manual resume', () => {
  const ctx=candidateContext();ctx.inference.state.results=[];
  ctx.automation={phase:'waiting',status:'Esperando ECG',canStop:true,stop:()=>{},resume:()=>{}};
  let main=renderToStaticMarkup(React.createElement(InferencePanel,ctx)).split('<dialog')[0];
  assert.match(main,/aria-label="Detener análisis del ensemble de CNN"/);assert.doesNotMatch(main,/Iniciar sesión/);
  ctx.automation={...ctx.automation,phase:'stopped',status:'Detenido manualmente',manualSuspended:true};
  main=renderToStaticMarkup(React.createElement(InferencePanel,ctx)).split('<dialog')[0];
  assert.match(main,/Detenido manualmente/);assert.match(main,/aria-label="Reanudar análisis del ensemble de CNN"/);
  assert.doesNotMatch(main,/aria-label="Detener análisis del ensemble de CNN"/);
});
test('Automatic V3 pending STOP and unconfirmed STOP take precedence over resume and preparation readiness', () => {
  const ctx=candidateContext();ctx.automation={phase:'stopped',status:'Detenido manualmente',manualSuspended:true,resume:()=>{},stop:()=>{},retry:()=>{}};
  ctx.inference.state.v3StopPending=true;
  let main=renderToStaticMarkup(React.createElement(InferencePanel,ctx)).split('<dialog')[0];
  assert.match(main,/<button[^>]*disabled=""[^>]*aria-label="Deteniendo… del ensemble de CNN"/);assert.doesNotMatch(main,/Reanudar análisis/);
  ctx.inference.state.v3StopPending=false;ctx.inference.state.v3StopUnconfirmed=true;
  main=renderToStaticMarkup(React.createElement(InferencePanel,ctx)).split('<dialog')[0];
  assert.match(main,/aria-label="Reintentar parada del ensemble de CNN"/);assert.doesNotMatch(main,/Reanudar análisis/);
});
test('Unconfirmed V3 creation without remote identity shows no unsafe retry or resume and locks the profile', () => {
  const ctx=candidateContext();ctx.automation={phase:'stop_unconfirmed',status:'Parada sin confirmar',manualSuspended:true,
    resume:()=>{},stop:()=>{},retry:()=>{}};
  ctx.inference.state.v3CreationUnconfirmed=true;ctx.inference.state.v3StopUnconfirmed=true;
  const html=renderToStaticMarkup(React.createElement(InferencePanel,ctx)),main=html.split('<dialog')[0];
  assert.match(main,/Inicio sin confirmar · revisa el servicio/);
  assert.doesNotMatch(main,/Reintentar parada|Reanudar análisis|Iniciar sesión|Detener análisis/);
  assert.match(html,/<select[^>]*aria-label="Perfil de análisis"[^>]*disabled=""/);
  assert.equal(analysisAutomationAction(ctx.automation,{creationUnconfirmed:true,stopUnconfirmed:true}),null);
});
test('Automatic V3 presentation preserves accepted prediction and support for every phase', () => {
  for(const phase of ['ready','waiting','starting','active','analysing','stopping','stopped','stop_unconfirmed','finished','error']) {
    const ctx=candidateContext();ctx.compact=true;const receipt=JSON.stringify(ctx.inference.state.results);
    ctx.automation={phase,status:`Estado ${phase}`,canStop:true,manualSuspended:phase==='stopped',stop:()=>{},resume:()=>{},retry:()=>{}};
    const main=renderToStaticMarkup(React.createElement(InferencePanel,ctx)).split('<dialog')[0];
    assert.match(main,/Resultado del modelo<\/dt><dd\b[^>]*>AFIB/);assert.match(main,/10,00–20,00 s/);
    assert.equal(JSON.stringify(ctx.inference.state.results),receipt);
  }
});
test('Automatic presentation actions only delegate explicit stop, resume and retry callbacks', () => {
  const calls=[];const automation={canStop:true,stop:()=>calls.push('stop'),resume:()=>calls.push('resume'),retry:()=>calls.push('retry')};
  analysisAutomationAction(automation).run();analysisAutomationAction({...automation,manualSuspended:true}).run();
  analysisAutomationAction(automation,{stopUnconfirmed:true}).run();analysisAutomationAction({...automation,phase:'error'}).run();
  assert.deepEqual(calls,['stop','resume','retry','retry']);
  assert.equal(analysisAutomationAction(automation,{stopPending:true}).run,null);
  assert.equal(analysisAutomationAction({...automation,canStop:false}),null);assert.equal(analysisAutomationAction(null),null);
});

test('production candidate controls stay in the analysis panel with original partially visible bounds', () => {
  const ctx = candidateContext(), before = JSON.stringify(ctx); freeze(ctx);
  const html = renderToStaticMarkup(React.createElement(InferencePanel,ctx));
  const panel = html.match(/<section class="candidate-panel"[\s\S]*?<\/section>/)?.[0];
  assert.ok(panel); assert.match(panel,/Ventanas candidatas visibles/);
  assert.equal((panel.match(/class="candidate-button"/g)||[]).length,1);
  assert.match(panel,/data-start-ms="10000"/);assert.match(panel,/data-end-ms="20000"/);
  assert.match(panel,/Ver detalle: Posible AFIB, 10,00–20,00 s, parcialmente visible/);
  assert.match(panel,/class="candidate-view-label">Vista 8 s/);
  assert.match(panel,/class="candidate-coverage-label">Visible: ≈6 de 10 s/);
  assert.match(panel,/aria-describedby="candidate-coverage-0"/);assert.match(panel,/id="candidate-coverage-0"/);
  assert.match(panel,/vista parcial/);assert.equal(JSON.stringify(ctx),before);
});

const candidateButtons=html=>html.match(/<button\b[^>]*class="candidate-button"[\s\S]*?<\/button>/g)||[];
function railFragments(html){
  return (html.match(/<span\b[^>]*class="candidate-coverage-fragment"[^>]*>/g)||[]).map(fragment=>({
    startMs:Number(fragment.match(/data-start-ms="([^"]+)"/)[1]),
    endMs:Number(fragment.match(/data-end-ms="([^"]+)"/)[1]),
    left:parseFloat(fragment.match(/left:([^;" ]+)/)[1]),
    width:parseFloat(fragment.match(/width:([^;" ]+)/)[1])
  }));
}

test('production sidebar rail adapts to 5, 8, 10 and 20 second views while its analysis stays 10 seconds',()=>{
  for(const [windowSeconds,startMs,visibleSeconds] of [[5,17000,3],[8,14000,6],[10,12000,8],[20,10000,10]]){
    const ctx=candidateContext(windowSeconds,[{startMs,endMs:20000}]),before=JSON.stringify(ctx);freeze(ctx);
    const html=renderToStaticMarkup(React.createElement(InferencePanel,ctx)),buttons=candidateButtons(html);
    assert.equal(buttons.length,1);assert.match(html,new RegExp(`class="candidate-view-label">Vista ${windowSeconds} s`));
    assert.match(html,/10 s de ECG · cada 10 s/);assert.match(buttons[0],/10,00–20,00 s/);
    assert.match(buttons[0],new RegExp(`class="candidate-coverage-label">Visible: ≈${visibleSeconds} de 10 s`));
    assert.match(buttons[0],/class="candidate-coverage-track" aria-hidden="true"/);
    assert.deepEqual(railFragments(buttons[0]),[{startMs,endMs:20000,left:(startMs-10000)/100,width:visibleSeconds*10}]);
    assert.equal(JSON.stringify(ctx),before);
  }
});

test('production sidebar rail leaves internal gaps empty and associates coverage with accessible text',()=>{
  const ctx=candidateContext(8,[{startMs:14000,endMs:15000},{startMs:17000,endMs:20000}]);
  const html=renderToStaticMarkup(React.createElement(InferencePanel,ctx)),[button]=candidateButtons(html);
  assert.deepEqual(railFragments(button),[{startMs:14000,endMs:15000,left:40,width:10},
    {startMs:17000,endMs:20000,left:70,width:30}]);
  assert.match(button,/Visible: ≈4 de 10 s · 2 tramos/);
  const descriptionId=button.match(/aria-describedby="([^"]+)"/)[1];
  assert.ok(button.includes(`id="${descriptionId}"`));
  assert.doesNotMatch(button,/role="progressbar"/,'coverage is not analysis progress or probability');
});

function candidateAt(item,startMs){
  const start_tick=startMs*360/1000,end_tick=start_tick+3600,window_id=`candidate-window-${startMs}`;
  const originalWindow={...item.window,start_tick,end_tick,window_id};
  const binding={...item.binding,start_tick,end_tick,window_id};
  return {...item,window:originalWindow,binding,result:{...item.result,...binding,window_ref:window_id,
    interval:{start_tick,end_tick,ticks_per_second:360}}};
}

test('production sidebar bounds intersecting summaries while keeping original decisions and overlays separate',()=>{
  for(const [windowSeconds,fragments] of [
    [20,[[20000,22000],[2000,10000],[10000,20000]]],
    [5,[[7000,10000],[10000,12000]]]
  ]){
    const ctx=candidateContext(),original=ctx.inference.state.results[0];
    const starts=windowSeconds===20?[20000,0,10000]:[0,10000];
    const items=starts.map(start=>candidateAt(original,start));
    // Input arrival order, selection order and coverage order are all independent
    // of the desired original-time ordering of the sidebar.
    ctx.inference.state.results=items;
    ctx.overlaySelection=selectArrhythmiaOverlays({results:items,context:original.window,
      model:ctx.inference.serviceState.capabilities.models[0]});
    ctx.visibleCandidates={contextKey:ctx.overlaySelection.contextKey,windowSeconds,
      keys:items.map(arrhythmiaEntryKey),partialKeys:items.filter((_item,i)=>fragments[i][1]-fragments[i][0]<10000).map(arrhythmiaEntryKey),
      coverage:items.map((item,i)=>({key:arrhythmiaEntryKey(item),startMs:starts[i],endMs:starts[i]+10000,
        visibleDurationMs:fragments[i][1]-fragments[i][0],fragments:[{startMs:fragments[i][0],endMs:fragments[i][1]}]}))};
    const before=JSON.stringify(ctx);freeze(ctx);
    const html=renderToStaticMarkup(React.createElement(InferencePanel,ctx)),buttons=candidateButtons(html);
    assert.equal(buttons.length,1);
    assert.match(html, new RegExp(`Ver las ${items.length} ventanas en el historial`));
    assert.equal(Number(buttons[0].match(/data-start-ms="([^"]+)"/)[1]),windowSeconds===20?10000:0);
    assert.equal(ctx.overlaySelection.intervals.length,items.length);
    assert.equal(ctx.inference.state.results.length,items.length);
    const ids=buttons.map(button=>button.match(/aria-describedby="([^"]+)"/)[1]);
    assert.equal(new Set(ids).size,buttons.length);
    for(const button of buttons){assert.equal(railFragments(button).length,1);assert.match(button,/de 10 s/);}
    assert.equal(JSON.stringify(ctx),before);
  }
});

test('production candidate panel fails closed for stale context, retired results, empty signal and offscreen windows', () => {
  const cases = [
    ['old canvas context',ctx=>ctx.visibleCandidates.contextKey='old-source-context'],
    ['new source before next canvas frame',ctx=>ctx.overlaySelection.contextKey='new-source-context'],
    ['offscreen',ctx=>ctx.visibleCandidates.keys=[]],
    ['missing visibility callback',ctx=>ctx.visibleCandidates=null],
    ['clear signal',ctx=>ctx.sampleCount=0],
    ['one signal sample',ctx=>ctx.sampleCount=1],
    ['retired current result',ctx=>ctx.inference.state.results=[]],
    ['previous-session history only',ctx=>{ctx.inference.state.previousResults=ctx.inference.state.results;ctx.inference.state.results=[];}],
    ['selection cleared before next canvas frame',ctx=>ctx.overlaySelection={...ctx.overlaySelection,intervals:[]}]
  ];
  for(const [reason,change] of cases){
    const ctx=candidateContext();change(ctx);
    const before=JSON.stringify(ctx);freeze(ctx);
    const html=renderToStaticMarkup(React.createElement(InferencePanel,ctx));
    assert.doesNotMatch(html,/class="candidate-panel"|class="candidate-button"/,reason);
    assert.equal(JSON.stringify(ctx),before,reason);
  }
});

// A bounded hook adapter exercises actual production click/state/focus code.
// The dialog shell is inert; browser geometry and native dialog behavior are
// intentionally not claimed by this CPU test.
const INTERACTION_KEY='__inferencePresentationInteraction';
const dataModule=code=>`data:text/javascript;base64,${Buffer.from(code).toString('base64')}`;
const hookUrl=dataModule(['useState','useRef','useEffect'].map(name=>
  `export const ${name}=(...args)=>globalThis.${INTERACTION_KEY}.${name}(...args);`).join('\n')+'\nexport const memo=component=>component;');
async function interactionComponent(){
  const url=new URL('../components/InferencePanel.jsx',import.meta.url);
  const referenceUrl=await componentUrl('../components/ReferenceComparison.jsx');
  let code=(await readFile(url,'utf8')).replace(/import \{ AppDialog \} from [^;]+;/,'const AppDialog=()=>null;');
  code=code.replace(/from\s+(["'])([^"']+)\1/g,(_match,_quote,specifier)=>
    `from ${JSON.stringify(specifier==='react'?hookUrl:specifier==='./ReferenceComparison.jsx'?referenceUrl:new URL(specifier,url).href)}`);
  const transformed=transformSync(url.pathname,code,{lang:'jsx',jsx:{runtime:'classic',pragma:'React.createElement',pragmaFrag:'React.Fragment'}});
  assert.deepEqual(transformed.errors,[]);
  return import(dataModule(`import React from ${JSON.stringify(new URL('../../node_modules/react/index.js',import.meta.url).href)};\n${transformed.code}`));
}
const {InferencePanel: InteractivePanel}=await interactionComponent();
function interactionHarness(Component,initial){
  const slots=[];let cursor=0,props=initial,effects=[];
  const instance={
    useState(initialValue){const i=cursor++;slots[i]||={value:initialValue};return [slots[i].value,next=>{
      slots[i].value=typeof next==='function'?next(slots[i].value):next;}];},
    useRef(value){const i=cursor++;return slots[i]||=( {current:value} );},
    useEffect(effect,deps){const i=cursor++,previous=slots[i];
      if(!previous||deps.some((value,index)=>value!==previous.deps[index])){
        slots[i]={deps,cleanup:previous?.cleanup};effects.push(()=>{slots[i].cleanup?.();slots[i].cleanup=effect();});}},
    render(next={}){props={...props,...next};cursor=0;effects=[];globalThis[INTERACTION_KEY]=instance;
      instance.tree=Component(props);effects.forEach(effect=>effect());return instance.tree;},
    unmount(){slots.forEach(slot=>slot?.cleanup?.());}
  };
  instance.render();return instance;
}
function findElement(node,predicate){
  if(!node||typeof node!=='object')return null;
  if(predicate(node))return node;
  for(const child of React.Children.toArray(node.props?.children)){
    const found=findElement(child,predicate);if(found)return found;
  }
  return null;
}

test('candidate click expands the retained original interval and focuses its summary without running analysis',()=>{
  const previousHooks=Object.getOwnPropertyDescriptor(globalThis,INTERACTION_KEY);
  const previousWindow=Object.getOwnPropertyDescriptor(globalThis,'window');
  const frames=new Map(),calls=[];let frame=0,panel,history,card;
  Object.defineProperty(globalThis,'window',{configurable:true,writable:true,value:{
    requestAnimationFrame(callback){const id=++frame;frames.set(id,callback);return id;},
    cancelAnimationFrame(id){frames.delete(id);}}});
  const ctx=candidateContext(),original=ctx.inference.state.results[0],key=arrhythmiaEntryKey(original);
  ctx.inference.state.results.push(entry({model_id:original.model_id,model_version:original.model_version,
    window:{...original.window,window_id:'later-window',start_tick:7200,end_tick:10800},
    result:{status:'available',result_kind:'model',predicted_class:'N',scores:[.9,.1]}}));
  ctx.inference.refresh=()=>calls.push('refresh');ctx.inference.setModelId=()=>calls.push('model');
  ctx.inference.stopOwnSession=()=>calls.push('stop');ctx.onStartOwnSession=()=>calls.push('start');
  const before=JSON.stringify(ctx.inference.state.results);
  try{
    panel=interactionHarness(InteractivePanel,ctx);
    let dialog=findElement(panel.tree,node=>node.props?.title==='Historial de intervalos');
    assert.equal(dialog.props.open,false);
    const button=findElement(panel.tree,node=>node.type==='button'&&node.props.className==='candidate-button');
    assert.ok(button);button.props.onClick();panel.render();
    dialog=findElement(panel.tree,node=>node.props?.title==='Historial de intervalos');
    assert.equal(dialog.props.open,true);
    const retained=findElement(dialog,node=>typeof node.type==='function'&&node.props?.results===ctx.inference.state.results);
    assert.ok(retained);assert.equal(retained.props.inspectionRequest.key,key);assert.equal(retained.props.historyOpen,true);
    history=interactionHarness(retained.type,retained.props);
    const target=findElement(history.tree,node=>typeof node.type==='function'&&node.props?.entry===original);
    assert.ok(target);card=interactionHarness(target.type,target.props);
    assert.equal(card.tree.props['data-window-id'],original.window.window_id);
    const disclosure=findElement(card.tree,node=>node.type==='details');
    const summary=findElement(disclosure,node=>node.type==='summary');
    assert.ok(summary);
    const detailsElement={open:false};
    summary.props.ref.current={parentElement:detailsElement,focus:options=>calls.push(['focus',options]),scrollIntoView:options=>calls.push(['scroll',options])};
    for(const callback of frames.values())callback();frames.clear();
    assert.equal(detailsElement.open,true);
    assert.deepEqual(calls,[['focus',{preventScroll:true}],['scroll',{block:'nearest'}]]);
    dialog.props.onClose();panel.render();
    findElement(panel.tree,node=>node.type==='button'&&node.props.children==='Historial').props.onClick();
    panel.render();
    dialog=findElement(panel.tree,node=>node.props?.title==='Historial de intervalos');
    const reopened=findElement(dialog,node=>node.props?.results===ctx.inference.state.results);
    assert.equal(dialog.props.open,true);
    assert.equal(reopened.props.inspectionRequest,null);
    assert.equal(JSON.stringify(ctx.inference.state.results),before);
  }finally{
    card?.unmount();history?.unmount();panel?.unmount();
    if(previousHooks)Object.defineProperty(globalThis,INTERACTION_KEY,previousHooks);else delete globalThis[INTERACTION_KEY];
    if(previousWindow)Object.defineProperty(globalThis,'window',previousWindow);else delete globalThis.window;
  }
});

function overlappingCompactCandidates() {
  const ctx = candidateContext(20); ctx.compact = true;
  const original = ctx.inference.state.results[0], starts = [0, 5000, 10000, 15000];
  ctx.inference.state.results = starts.map(start => candidateAt(original, start));
  ctx.overlaySelection = selectArrhythmiaOverlays({ results: ctx.inference.state.results, context: original.window,
    model: ctx.inference.serviceState.capabilities.models[0] });
  ctx.visibleCandidates = { contextKey: ctx.overlaySelection.contextKey, windowSeconds: 20,
    keys: ctx.overlaySelection.intervals.map(item => item.key), partialKeys: [ctx.overlaySelection.intervals[0].key],
    coverage: ctx.overlaySelection.intervals.map(item => ({ key: item.key, startMs: item.startMs, endMs: item.endMs,
      fragments: [{ startMs: Math.max(5000, item.startMs), endMs: item.endMs }],
      visibleDurationMs: item.endMs - Math.max(5000, item.startMs) })) };
  return ctx;
}

test('compact candidates appear without disclosure and remain bounded with all four overlapping decisions retained', () => {
  const ctx = overlappingCompactCandidates(), before = JSON.stringify(ctx); freeze(ctx);
  const main = renderToStaticMarkup(React.createElement(InferencePanel, ctx)).split('<dialog')[0];
  assert.equal(candidateButtons(main).length, 1);
  assert.match(main, /En la gráfica · 4 ventanas/);
  assert.match(main, /Ver las 4 ventanas en el historial/);
  assert.match(main, /data-start-ms="15000"/); // maximal support, latest on equal coverage
  assert.doesNotMatch(main, /<details[^>]*candidate-panel|<summary>Ventanas/);
  assert.equal(ctx.overlaySelection.intervals.length, 4);
  assert.equal(ctx.inference.state.results.length, 4);
  assert.equal(JSON.stringify(ctx), before);
});

test('compact automatic candidates preserve partial bounds across visual widths, pause and EOF and reject old source projections', () => {
  for (const width of [5, 8, 10, 20]) for (const status of ['playing', 'paused', 'finished']) {
    const ctx = candidateContext(width); ctx.compact = true; ctx.replayState.status = status;
    const before = JSON.stringify(ctx), html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
    assert.equal(candidateButtons(html).length, 1);
    assert.match(candidateButtons(html)[0], /10,00–20,00 s · parcial/);
    assert.match(candidateButtons(html)[0], /Visible: ≈6 de 10 s/);
    assert.equal(JSON.stringify(ctx), before);
    ctx.overlaySelection = { ...ctx.overlaySelection, contextKey: 'changed-source-or-seek' };
    assert.equal(candidateButtons(renderToStaticMarkup(React.createElement(InferencePanel, ctx))).length, 0);
  }
});

test('all-windows action opens the existing complete history without analysis, stopping or changing source', () => {
  const previous = Object.getOwnPropertyDescriptor(globalThis, INTERACTION_KEY), calls = [], ctx = overlappingCompactCandidates();
  ctx.onStartOwnSession = () => calls.push('start'); ctx.inference.stopOwnSession = () => calls.push('stop');
  ctx.inference.setModelId = () => calls.push('model'); ctx.inference.refresh = () => calls.push('refresh');
  const before = JSON.stringify(ctx.inference.state.results); let panel;
  try {
    panel = interactionHarness(InteractivePanel, ctx);
    const all = findElement(panel.tree, node => node.type === 'button' && node.props.className === 'candidate-history-button');
    assert.ok(all); all.props.onClick(); panel.render();
    const dialog = findElement(panel.tree, node => node.props?.title === 'Historial de intervalos');
    assert.equal(dialog.props.open, true);
    const history = findElement(dialog, node => typeof node.type === 'function' && node.props?.results === ctx.inference.state.results);
    assert.equal(history.props.results.length, 4);
    assert.equal(history.props.inspectionRequest, null);
    const rows = interactionHarness(history.type, history.props);
    try {
      const receipts = ctx.inference.state.results;
      const keys = () => receipts.map(receipt => findElement(rows.tree, node => node.props?.entry === receipt)?.key);
      const originalKeys = keys();
      assert.ok(originalKeys.every(Boolean));
      assert.equal(new Set(originalKeys).size, receipts.length);
      rows.render({ results: [...receipts, candidateAt(receipts[0], 25000)] });
      assert.deepEqual(keys(), originalKeys, 'new arrivals preserve identity for expanded or focused rows');
    } finally {
      rows.unmount();
    }
    assert.equal(JSON.stringify(ctx.inference.state.results), before); assert.deepEqual(calls, []);
  } finally {
    panel?.unmount();
    if (previous) Object.defineProperty(globalThis, INTERACTION_KEY, previous); else delete globalThis[INTERACTION_KEY];
  }
});

test('accepted AFIB history retains original bounds, score order and location reason without capabilities', () => {
  const model = { id: OWN_V3_ID, kind: 'own_experimental', class_order: ['N', 'AFIB'], version: 'test-v3' };
  const item = entry({ model_id: model.id, model_version: model.version,
    window: { ...window, channel_ref: 'MLII' }, expected: { expected_label: 'N', eligible: true },
    result: { status: 'available', result_kind: 'model', predicted_class: 'AFIB', scores: [.70, .30] } });
  const ctx = context({ example: null, overlaySelection: { entries: [{ key: arrhythmiaEntryKey(item), candidate: true,
    located: false, reason: 'No se puede situar: falta el reloj original.', reasonCode: 'missing_metadata' }] } });
  ctx.inference = { ...ctx.inference, modelId: model.id,
    serviceState: { status: 'ready', capabilities: { models: [model] } }, state: { results: [item] } };
  const before = JSON.stringify(item);
  let html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  const card = html.match(/<li[^>]*class="interval-result"[\s\S]*?<\/li>/)?.[0];
  assert.ok(card);
  assert.match(card, /Posible AFIB/); assert.match(card, /10,00–20,00 s/);
  assert.match(card, /Score AFIB/); assert.match(card, /0,3 · no es una probabilidad clínica calibrada/);
  assert.match(card, /No se puede situar/); assert.match(card, /MLII/);
  ctx.inference.serviceState = { status: 'backend_unavailable', capabilities: null };
  html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  assert.match(html, /Resultado conservado · modelo no disponible/);
  assert.match(html, /Salida aceptada<\/dt><dd\b[^>]*>AFIB/); assert.match(html, /No se puede situar/);
  assert.equal(JSON.stringify(item), before);
});

test('MIT-BIH history summary keeps the prediction bound to its window and the annotation independent', () => {
  const ctx = candidateContext();
  const receipt = ctx.inference.state.results[0];
  const sourceRef = 'mitbih_original/1.0.0/201';
  const identity = { source_ref: sourceRef, clock_id: `${sourceRef}/clock/source-index`,
    signal_epoch_id: `${sourceRef}/epoch/0` };
  for (const value of [receipt.window, receipt.binding, receipt.result]) Object.assign(value, identity);
  // An expected label alone has no accredited MIT-BIH annotation.
  receipt.expected = { expected_label: 'N', eligible: true };
  const summary = () => {
    const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
    const history = html.split('<dialog class="app-dialog history-dialog"')[1];
    return history.match(/<li\b[^>]*data-window-id="[^"]+"[^>]*>[\s\S]*?<summary\b[^>]*>([\s\S]*?)<\/summary>/)[1];
  };
  const bound = summary();
  assert.match(bound, /10,00–20,00 s/);
  assert.match(bound, /data-result="AFIB"/);
  assert.match(bound, /Referencia anotada:[\s\S]*?No disponible/);
  assert.doesNotMatch(bound, />N<\/|data-result="N"/);
  receipt.result.window_ref = 'another-window';
  assert.doesNotMatch(summary(), /data-result="(?:N|AFIB)"/);
});

test('a stored prediction with unverifiable ECG time stays unclassified in the history summary', () => {
  const ctx = candidateContext();
  delete ctx.inference.state.results[0].window.ticks_per_second;
  for (const capabilities of [ctx.inference.serviceState.capabilities, null]) {
    ctx.inference.serviceState.capabilities = capabilities;
    const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
    const history = html.split('<dialog class="app-dialog history-dialog"')[1];
    const summary = history.match(/<summary\b[^>]*>([\s\S]*?)<\/summary>/)[1];
    assert.match(summary, /Tiempo no verificable/);
    assert.doesNotMatch(summary, /data-result="(?:N|AFIB)"|>AFIB<\/|>N<\//);
  }
});

test('v2 exhausted budget is explicit in the real panel, preserving loaded identity and reserved stage balances',()=>{
  const model={id:'own-nafib-multiscale-v2',kind:'own_experimental',authorized:true,loaded:true,available:false,
    load_allowed:false,state:'OWN_V2_BUDGET_EXHAUSTED',label:'Modelo propio v2',budget:{stage:'validation_service',
      consumed:1154,limit:1154,remaining:0,scope:'normal_service_conservative',stages:{archived_device:{remaining:12},browser:{remaining:8}}}};
  const ctx=context();ctx.inference={...ctx.inference,modelId:model.id,serviceState:{status:'ready',capabilities:{models:[model]}},state:{results:[]}};
  const original=JSON.stringify(model),html=renderToStaticMarkup(React.createElement(InferencePanel,ctx));
  assert.match(html,/Cupo de inferencias agotado/);assert.match(html,/Último saldo confirmado/);assert.match(html,/1154\/1154 operaciones consumidas; 0 disponibles/);
  assert.match(html,/no utiliza los cupos reservados/);assert.equal(JSON.stringify(model),original);
  assert.match(ownBudgetPresentation({...model,budget:{stage:'browser',consumed:4,limit:8,remaining:4,scope:'dedicated_stage'}}),/4\/8 operaciones consumidas; 4 disponibles/);
  for(const state of ['OWN_V2_BUDGET_MISSING','OWN_V2_BUDGET_INVALID','OWN_V2_BUDGET_BUSY'])
    assert.match(ownBudgetPresentation({state}),/bloquead|reservada/);
});
const { InferenceTechnicalDetails } = await component("../components/InferenceTechnicalDetails.jsx");

test("v3 separates operating instructions from preserved evaluation limits without starting analysis", () => {
  const model = { id: OWN_V3_ID, kind: 'own_experimental', authorized: true,
    loaded: true, available: true, preparation_state: 'READY', decision_policy_id: 'fixture-policy-only',
    decision_policy_sha256: 'c'.repeat(64), service_revision: 'fixture-service-only' };
  const ctx = context({ referenceProfile: false });
  const calls = [];
  ctx.inference = { ...ctx.inference, modelId: model.id,
    serviceState: { status: 'ready', capabilities: { models: [model] } },
    state: { results: [], v3Session: { status: 'IDLE' } },
    loadOwnModel: () => calls.push('load'), stopOwnSession: () => calls.push('stop') };
  ctx.onStartOwnSession = () => calls.push('start');
  const before = JSON.stringify(ctx);
  const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  const details = html.match(/<details class="inference-analysis-note"><summary>Limitaciones y evaluación<\/summary>[\s\S]*?<\/details>/)?.[0];
  const technical = html.match(/<details class="inference-technical-details">[\s\S]*?<\/details>/)?.[0];
  assert.ok(technical);
  assert.ok(details);
  assert.match(details, /28 ventanas anotadas como N/);
  assert.match(details, /20 falsos positivos/);
  assert.match(details, /no constituyen una evaluación independiente de test/);
  assert.match(details, /probabilidad clínica calibrada/);
  assert.match(technical, /fixture-policy-only/);
  const operating = html.replace(details, '').replace(technical, '');
  assert.match(operating, /Modelo preparado/);
  assert.match(details, /Clasificación experimental N\/AFIB/);
  assert.doesNotMatch(operating, /fixture-policy-only|20 falsos positivos/);
  assert.deepEqual(calls, []);
  assert.equal(JSON.stringify(ctx), before);
});

test('an empty current history never displays a previous session as a fallback', () => {
  const ctx = candidateContext();
  ctx.historySourceLabel = 'MIT-BIH · Registro 203';
  ctx.inference.state.previousResults = ctx.inference.state.results;
  ctx.inference.state.results = [];
  const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  const history = html.split('<dialog class="app-dialog history-dialog"')[1];
  assert.ok(history.includes(`<h3>${ctx.historySourceLabel}</h3>`));
  assert.match(history, /0 intervalos/);
  assert.match(history, /intervalos en esta sesión/i);
  assert.doesNotMatch(history, /data-window-id=|Sesiones anteriores|Último recibido/);
});

for (const [mode, sourceKind, sourceRef, historySourceLabel] of [
  ['live', 'capture', 'dispositivo-001', 'Directo · Sesión 001'],
  ['replay', 'capture', 'captura-022', 'Replay · captura-022.csv'],
  ['replay', 'reference', 'mitbih_original/1.0.0/203', 'Registro 203']
]) {
  test(`rhythm history for ${mode}/${sourceKind} only shows receipts from the selected analysis`, () => {
    const ctx = candidateContext();
    Object.assign(ctx, { mode, sourceKind, historySourceLabel, referenceProfile: mode === 'replay' && sourceKind === 'reference' });
    const current = ctx.inference.state.results[0];
    const binding = { source_ref: sourceRef, signal_epoch_id: `${sourceRef}/epoch/0`, clock_id: `${sourceRef}/clock/source-index` };
    for (const identity of [current.window, current.binding, current.result]) Object.assign(identity, binding);
    ctx.analyticalState = { ...ctx.analyticalState, ...current.window };
    ctx.inference.state.v3Session = { status: 'ACTIVE', session: { session_id: current.session_id } };

    // The original time, window and source can coincide when a recording is analysed again.
    const oldRun = structuredClone(current);
    oldRun.session_id = oldRun.result.session_id = 'previous-run-of-same-source';
    const otherSource = structuredClone(oldRun);
    otherSource.session_id = otherSource.result.session_id = 'previous-run-of-another-source';
    const oldSourceRef = 'mitbih_original/1.0.0/201';
    for (const identity of [otherSource.window, otherSource.binding, otherSource.result]) {
      Object.assign(identity, { source_ref: oldSourceRef, signal_epoch_id: `${oldSourceRef}/epoch/0`,
        clock_id: `${oldSourceRef}/clock/source-index` });
    }
    ctx.inference.state.previousResults = [oldRun, otherSource];

    function assertCurrentOnly() {
      const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
      const history = html.split('<dialog class="app-dialog history-dialog"')[1];
      assert.ok(history.includes(`<h3>${historySourceLabel}</h3>`));
      assert.deepEqual([...history.matchAll(/data-window-id="([^"]+)"/g)].map(row => row[1]), [current.window.window_id]);
      assert.ok(history.includes(current.session_id));
      assert.ok(!history.includes(oldRun.session_id));
      assert.ok(!history.includes(otherSource.session_id));
      assert.doesNotMatch(history, /Sesiones anteriores/);
    }
    assertCurrentOnly();
    if (mode === 'replay') {
      ctx.replayState = { ...ctx.replayState, status: 'finished' };
      ctx.inference.state.v3Session = { status: 'FINISHED', session: null };
      assertCurrentOnly();
    }
  });
}

test('E1 the production panel separates ready model, unavailable source and stopped session in Directo/Replay', () => {
  for (const mode of ['live', 'replay']) {
    const model = { id: OWN_V3_ID, kind: 'own_experimental', authorized: true, loaded: true,
      available: true, preparation_state: 'READY' };
    const ctx = context({ mode, referenceProfile: false, sampleCount: 0,
      analyticalState: null, replayState: { loadedCount: 0, status: 'idle' } });
    ctx.inference = { ...ctx.inference, modelId: model.id,
      serviceState: { status: 'ready', capabilities: { models: [model] } },
      state: { results: [], v3Session: { status: 'STOPPED' } } };
    const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
    assert.match(html, /Modelo preparado/);
    assert.match(html, /Detenido · puedes iniciar otra sesión/);
    assert.match(html, mode === 'live' ? /Esperando señal del dispositivo/ : /Selecciona una captura o un registro permitido/);
    assert.match(html, /<button[^>]*disabled=""[^>]*>Iniciar sesión/);
    assert.doesNotMatch(html, /Perfil ADC no compatible/);
  }
});

test('E1 preparing/error controls never enable analysis and keep a concise retry cause visible', () => {
  for (const state of ['PREPARING', 'ERROR']) {
    const model = { id: OWN_V3_ID, kind: 'own_experimental', authorized: true, loaded: false,
      available: false, preparation_state: state, preparation_error: state === 'ERROR' ? 'own_v3_worker_timeout' : null };
    const ctx = context({ referenceProfile: true });
    ctx.inference = { ...ctx.inference, modelId: model.id,
      serviceState: { status: 'ready', capabilities: { models: [model] } }, state: { results: [], v3Session: { status: 'IDLE' } } };
    const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
    assert.match(html, state === 'PREPARING' ? /Preparando el modelo…/ : /No se pudo preparar el modelo/);
    assert.match(html, /<button[^>]*disabled=""[^>]*>Iniciar sesión/);
    if (state === 'ERROR') assert.match(html, /La preparación tardó demasiado/);
    assert.doesNotMatch(html, />own_v3_worker_timeout</);
  }
});

test('E1 a lost resident describes interruption while preserving the explicit STOP control and session', () => {
  const model = { id: OWN_V3_ID, kind: 'own_experimental', authorized: true, loaded: false,
    available: false, preparation_state: 'ERROR', preparation_error: 'own_v3_worker_closed' };
  const ctx = context({ referenceProfile: true });
  ctx.inference = { ...ctx.inference, modelId: model.id,
    serviceState: { status: 'ready', capabilities: { models: [model] } },
    state: { results: [], v3Session: { status: 'ACTIVE', session: { session_id: 'retained-session' } } } };
  const before = JSON.stringify(ctx.inference.state);
  const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  assert.match(html, /Análisis interrumpido · comprueba el modelo y detén la sesión/);
  assert.doesNotMatch(html, /Sesión activa · esperando/);
  assert.match(html, /<button class="tool-button session-stop">Detener sesión/);
  assert.doesNotMatch(html, /<button[^>]*>Iniciar sesión/);
  assert.equal(JSON.stringify(ctx.inference.state), before);
});

test('compact V3 panel keeps warnings and operating controls visible while moving repeated metadata to configuration', () => {
  const model = { id: OWN_V3_ID, kind: 'own_experimental', authorized: true, loaded: true,
    available: true, preparation_state: 'READY' };
  const ctx = context({ referenceProfile: false,
    replayState: { loadedCount: 9000, status: 'ready', inferenceEndTick: 7200, fileName: 'ARTIFICIAL-SOURCE-DETAIL.csv' },
    overlaySelection: { entries: [], intervals: [] } });
  ctx.inference = { ...ctx.inference, modelId: model.id,
    serviceState: { status: 'ready', capabilities: { models: [model] } },
    state: { results: [], v3Session: { status: 'IDLE' } } };
  const before = JSON.stringify(ctx);
  const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  const [main, configuration] = html.split('<dialog class="app-dialog analysis-dialog"');
  assert.match(main, /Modelo preparado/);
  assert.match(main, /Sin iniciar/);
  assert.match(main, /Experimental N\/AFIB/);
  assert.match(main, /sin validar en dispositivo/);
  assert.match(main, /N no descarta otras alteraciones/);
  assert.doesNotMatch(main, /ARTIFICIAL-SOURCE-DETAIL|Cada red calcula una puntuación para AFIB|Sobre el resaltado|Fuente disponible/);
  assert.match(configuration, /ARTIFICIAL-SOURCE-DETAIL/);
  assert.match(configuration, /Cada red calcula una puntuación para AFIB/);
  assert.match(configuration, /Explicación de ventanas AFIB/);
  assert.equal((main.match(/<button\b/g) || []).length, 3);
  assert.match(main, /<button class="tool-button">Iniciar sesión/);
  assert.match(main, /aria-label="Configurar análisis">Configurar/);
  assert.match(main, />Historial<\/button>/);
  assert.equal(JSON.stringify(ctx), before);
});

test('compact V3 session action preserves explicit start/STOP and opening dialogs performs no analysis', () => {
  const previous = Object.getOwnPropertyDescriptor(globalThis, INTERACTION_KEY);
  const calls = [], model = { id: OWN_V3_ID, kind: 'own_experimental', authorized: true, loaded: true,
    available: true, preparation_state: 'READY' };
  const ctx = context({ replayState: { loadedCount: 9000, status: 'ready', inferenceEndTick: 7200 },
    onStartOwnSession: () => calls.push('start') });
  ctx.inference = { ...ctx.inference, modelId: model.id,
    serviceState: { status: 'ready', capabilities: { models: [model] } },
    state: { results: [], v3Session: { status: 'IDLE' } },
    stopOwnSession: reason => calls.push(['stop', reason]) };
  let panel;
  try {
    panel = interactionHarness(InteractivePanel, ctx);
    const button = label => findElement(panel.tree, node => node.type === 'button' && node.props.children === label);
    assert.deepEqual(calls, []);
    assert.equal(Boolean(button('Iniciar sesión').props.disabled), false);
    assert.equal(button('Detener sesión'), null);
    button('Configurar').props.onClick(); panel.render();
    assert.equal(findElement(panel.tree, node => node.props?.title === 'Configurar análisis').props.open, true);
    button('Historial').props.onClick(); panel.render();
    assert.equal(findElement(panel.tree, node => node.props?.title === 'Historial de intervalos').props.open, true);
    assert.deepEqual(calls, []);
    button('Iniciar sesión').props.onClick();
    assert.deepEqual(calls, ['start']);
    for (const status of ['ARMED', 'STARTING', 'ACTIVE']) {
      panel.render({ inference: { ...ctx.inference, state: { results: [], v3Session: { status } } } });
      assert.equal(button('Iniciar sesión'), null, status);
      assert.equal(Boolean(button('Detener sesión').props.disabled), false, status);
    }
    button('Detener sesión').props.onClick();
    assert.deepEqual(calls, ['start', ['stop', 'author_stop']]);
  } finally {
    panel?.unmount();
    if (previous) Object.defineProperty(globalThis, INTERACTION_KEY, previous);
    else delete globalThis[INTERACTION_KEY];
  }
});

test('compact V3 panel never folds preparation, STOP, session or data failure notices into configuration', () => {
  const model = { id: OWN_V3_ID, kind: 'own_experimental', authorized: true, loaded: false,
    available: false, preparation_state: 'ERROR', preparation_error: 'own_v3_worker_timeout' };
  const ctx = context({ referenceProfile: true, analyticalState: { ...window, reason_code: 'invalid_data' } });
  ctx.inference = { ...ctx.inference, modelId: model.id,
    serviceState: { status: 'ready', capabilities: { models: [model] } },
    stopWarning: 'ARTIFICIAL-STOP-NO-CONFIRMADO', state: { results: [], dropped: 2,
      v3Session: { status: 'ERROR', error: 'ARTIFICIAL-ERROR-DE-SESIÓN' } } };
  const main = renderToStaticMarkup(React.createElement(InferencePanel, ctx)).split('<dialog')[0];
  assert.match(main, /La preparación tardó demasiado/);
  assert.match(main, /Reintentar preparación/);
  assert.match(main, /ARTIFICIAL-STOP-NO-CONFIRMADO/);
  assert.match(main, /ARTIFICIAL-ERROR-DE-SESIÓN/);
  assert.match(main, /No se puede verificar el tiempo original/);
  assert.match(main, /Cola llena: 2 intervalos no procesados/);
  assert.match(main, /<button[^>]*disabled=""[^>]*>Iniciar sesión/);
  const ready = { ...model, loaded: true, available: true, preparation_state: 'READY', preparation_error: null };
  ctx.inference = { ...ctx.inference, serviceState: { status: 'ready', capabilities: { models: [ready] } },
    stopWarning: null, state: { results: [], dropped: 0, v3Session: { status: 'STOPPED' } } };
  ctx.analyticalState = { ...window, pending_sample_count: 10 };
  for (const [status, expected] of [['loading', /Preparando la fuente/], ['error', /ARTIFICIAL-ERROR-CSV/]]) {
    ctx.replayState = { status, loadedCount: 0,
      error: status === 'error' ? 'ARTIFICIAL-ERROR-CSV' : null };
    const visible = renderToStaticMarkup(React.createElement(InferencePanel, ctx)).split('<dialog')[0];
    assert.match(visible, expected, status);
    assert.match(visible, /Detenido · puedes iniciar otra sesión/, status);
    assert.doesNotMatch(visible, /<button[^>]*>Detener sesión/, status);
    assert.match(visible, /<button[^>]*disabled=""[^>]*>Iniciar sesión/);
  }
  for (const status of ['IDLE', 'STOPPED', 'FINISHED']) {
    ctx.inference.state.v3Session.status = status;
    for (const replayStatus of ['paused', 'finished']) {
      ctx.replayState = { status: replayStatus, loadedCount: 9000 };
      const visible = renderToStaticMarkup(React.createElement(InferencePanel, ctx)).split('<dialog')[0];
      assert.doesNotMatch(visible, /Reproducción pausada|Reproducción finalizada|Intervalo todavía incompleto/,
        `${status}/${replayStatus}: no analysis started, pending or retained`);
      assert.match(visible, /sin validación clínica/);
    }
  }
  const retained = candidateContext();
  retained.replayState = { status: 'paused', loadedCount: 9000 };
  retained.analyticalState.pending_sample_count = 10;
  let visible = renderToStaticMarkup(React.createElement(InferencePanel, retained)).split('<dialog')[0];
  assert.match(visible, /Reproducción pausada\. Intervalo todavía incompleto/,
    'a stopped V3 session retains the summary for its existing result');
  retained.replayState.status = 'finished';
  visible = renderToStaticMarkup(React.createElement(InferencePanel, retained)).split('<dialog')[0];
  assert.match(visible, /Reproducción finalizada/);
  retained.inference.state.results = [];
  retained.inference.state.v3Session.status = 'ACTIVE';
  retained.replayState.status = 'paused';
  visible = renderToStaticMarkup(React.createElement(InferencePanel, retained)).split('<dialog')[0];
  assert.match(visible, /Reproducción pausada\. Intervalo todavía incompleto/,
    'an active V3 session keeps its paused incomplete-window summary');
});

test('E1 recovered READY keeps the stopped-session message and requires explicit start; an unconfirmed STOP still blocks it', () => {
  const model = { id: OWN_V3_ID, kind: 'own_experimental', authorized: true, loaded: true,
    available: true, preparation_state: 'READY' };
  const interruption = 'Análisis interrumpido. Prepara el modelo e inicia una nueva sesión.';
  const stopWarning = 'La parada local está aplicada; el servidor no confirmó el cierre.';
  for (const unconfirmed of [false, true]) {
    const calls = [], ctx = context({ referenceProfile: true });
    ctx.inference = { ...ctx.inference, modelId: model.id,
      serviceState: { status: 'ready', capabilities: { models: [model] } },
      stopWarning: unconfirmed ? stopWarning : null,
      state: { results: [], v3Session: { status: 'STOPPED', session: null, error: interruption } },
      stopOwnSession: () => calls.push('stop') };
    ctx.onStartOwnSession = () => calls.push('start');
    const before = JSON.stringify(ctx.inference);
    const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
    assert.match(html, /Modelo preparado/);
    assert.match(html, /Detenido · puedes iniciar otra sesión/);
    assert.ok(html.includes(interruption), 'the earlier interruption remains visible after model recovery');
    assert.doesNotMatch(html, /Sesión activa · esperando/);
    if (unconfirmed) {
      assert.ok(html.includes(stopWarning));
      assert.match(html, /<button[^>]*disabled=""[^>]*>Iniciar sesión/);
    } else {
      assert.match(html, /<button class="tool-button">Iniciar sesión/);
    }
    assert.deepEqual(calls, [], 'rendering READY does not start or stop any session');
    assert.equal(JSON.stringify(ctx.inference), before);
  }
});

test("#142 conserved real comparison is explicitly named without claiming a new analysis", () => {
  const item = entry({ model_id: models[1].id, result: { status: "available", predicted_class: "N", detail_code: "conserved_comparison_result" } });
  assert.equal(intervalPresentation(item, { models }).heading, "Resultado conservado de la comprobación");
  item.result.detail_code = "authorized_bounded_comparison";
  assert.equal(intervalPresentation(item, { models }).heading, "Resultado experimental");
});

 test("#142 UX service availability is separate from selected-model permission", () => {
  assert.deepEqual(servicePresentation({ status: "ready" }), { key: "ready", label: "Servicio de análisis disponible", retry: false });
  assert.equal(servicePresentation({ status: "loading" }).label, "Comprobando disponibilidad…");
  for (const status of ["backend_unavailable", "network_error", "timeout"]) assert.equal(servicePresentation({ status }).key, "disconnected");
  for (const status of ["invalid_response", "route_unavailable", "incompatible_service"]) assert.equal(servicePresentation({ status }).key, "error");
  assert.equal(servicePresentation().key, "unchecked");
});

test("#142 UX model authorization comes from capability, never kind", () => {
  assert.equal(modelPresentation({ kind: "real", authorized: true }).permission, "enabled");
  assert.equal(modelPresentation({ kind: "fixture", authorized: false }).permission, "blocked");
  assert.equal(modelPresentation({ kind: "real" }).permission, "unchecked");
  assert.equal(modelPresentation({ kind: "fixture" }).permission, "unchecked");
});

test("#142 UX artificial source with blocked FCN never claims simulator output or switches model", () => {
  const ctx = context(); ctx.inference.modelId = models[1].id;
  const before = JSON.stringify(ctx); freeze(ctx);
  const view = analysisPresentation(ctx);
  assert.match(view.note, /Datos de ejemplo · modelo real no habilitado/);
  assert.doesNotMatch(view.note, /Salida artificial/);
  assert.equal(view.simulatorId, "fixture-v1");
  assert.equal(JSON.stringify(ctx), before);
  assert.equal(analysisPresentation(context()).note, "Prueba de integración: resultados A/B técnicos, sin clasificación clínica.");
});

test("#142 UX explicit simulator action requires recognized reference and enabled capability", () => {
  for (const change of [
    { example: null }, { mode: "live", example: null }, { referenceProfile: false },
    { example: { ...example, manifest: { artificial: true, clinical_data: true } } },
    { example: { ...example, fragments: [] } }
  ]) {
    const ctx = context(change); ctx.inference.modelId = models[1].id;
    assert.equal(analysisPresentation(ctx).simulatorId, null);
  }
  const ctx = context(); ctx.inference.modelId = models[1].id;
  ctx.inference.serviceState.capabilities = { models: [{ ...models[0], authorized: false }, models[1]] };
  assert.equal(analysisPresentation(ctx).simulatorId, null);
});

test("#142 UX no-source and live states do not request Replay in Directo", () => {
  const live = context({ mode: "live", example: null, sampleCount: 0, analyticalState: {} });
  assert.equal(analysisPresentation(live).interval, "Esperando señal del dispositivo");
  assert.equal(sourcePresentation(live).key, "none");
  const empty = context({ example: null, replayState: { loadedCount: 0 } });
  assert.match(analysisPresentation(empty).interval, /Selecciona una captura o una referencia/);
  assert.match(analysisPresentation(empty).interval, /Seleccionar CSV/);
  const capture = context({ referenceProfile: false, example: null });
  assert.match(analysisPresentation(capture).note, /Clasificación no habilitada para estas capturas/);
  assert.equal(sourcePresentation(capture).key, "capture");
});

test("#142 UX pending requests and invalid clock remain explicit", () => {
  const ctx = context(); ctx.inference.state.pending = 1;
  assert.equal(analysisPresentation(ctx).interval, "Esperando el resultado de un intervalo disponible");
  ctx.analyticalState.reason_code = "invalid_data";
  assert.match(analysisPresentation(ctx).interval, /No se puede verificar el tiempo original/);
  ctx.inference.serviceState.status = "loading";
  assert.doesNotMatch(analysisPresentation(ctx).note, /denegado|bloqueado|no habilitado/);
});

test("#142 UX original time rejects missing clock scale, strings, infinities and invalid ticks", () => {
  assert.equal(formatOriginalInterval(window), "10,00–20,00 s");
  for (const patch of [{ ticks_per_second: undefined }, { ticks_per_second: null }, { ticks_per_second: 0 },
    { ticks_per_second: "360" }, { ticks_per_second: Infinity }, { start_tick: NaN }, { start_tick: -1 },
    { end_tick: 3600 }, { end_tick: 7200.5 }]) {
    assert.equal(formatOriginalInterval({ ...window, ...patch }), "Tiempo original no verificable");
  }
});

test("#142 UX expected remains annotation; fictitious labels never become simulator classes", () => {
  const view = intervalPresentation(entry(), { example, models });
  assert.equal(view.expected.text, "AFIB — etiqueta ficticia");
  assert.equal(view.output, "Resultado de prueba A");
  assert.equal(view.outputLabel, "Salida del simulador");
  const b = entry({ result: { status: "available", predicted_class: "FIXTURE_B", technical_label: "FIXTURE_B" } });
  assert.equal(intervalPresentation(b, { example, models }).output, "Resultado de prueba B");
  assert.equal(expectedPresentation({ expected_label: "N" }, false).text, "N · ritmo normal anotado");
  assert.equal(expectedPresentation({ expected_label: "AFIB" }, false).text, "AFIB · fibrilación auricular");
  assert.equal(expectedPresentation(null, false).text, "Sin anotación de referencia");
});

test("#142 UX annotation missing, incomplete, transition and wrong identity remain distinct", () => {
  const reasons = ["no_reference", "incomplete_reference", "incomplete_or_overlapping_reference", "transition_or_outside_target", "reference_identity_mismatch"];
  const texts = reasons.map(reason => expectedPresentation({ expected_label: null, reason }, false).text);
  assert.equal(new Set(texts).size, 5);
  assert.ok(texts.every(text => !/sin arritmia|ritmo normal/i.test(text)));
});

test("#142 UX model blocked, gap, timeout, queue and response mismatch retain availability", () => {
  for (const [reason, detail, expected] of [
    ["inference_error", "model_not_authorized", /modelo pendiente de habilitación/],
    ["gap", "input_not_ready", /faltan datos/],
    ["inference_error", "timeout", /Tiempo de respuesta agotado/],
    ["inference_error", "queue_full", /Cola llena/],
    ["inference_error", "response_identity_mismatch", /Respuesta descartada/]
  ]) {
    const view = intervalPresentation(entry({ model_id: models[1].id, result: { status: "unavailable", reason_code: reason, detail_code: detail } }), { models, example });
    assert.match(view.output, expected); assert.equal(view.kind, "unavailable");
    assert.equal(view.expected.text, "AFIB — etiqueta ficticia");
  }
});

test("#142 UX EOF explanation requires identical original source epoch clock execution and scale", () => {
  const tail = { ...window, start_tick: 7200, end_tick: 10800 };
  const state = { ...window, data_complete_until_tick: 9000, end_of_source: true, window_policy: { ticks_per_second: 360 } };
  assert.equal(originalEofNote(tail, state), "El registro termina a 25,00 s");
  for (const patch of [{ source_ref: "other" }, { signal_epoch_id: "other" }, { clock_id: "other" },
    { execution_id: "other" }, { end_of_source: false }, { window_policy: { ticks_per_second: 1000 } },
    { data_complete_until_tick: 10800 }, { data_complete_until_tick: 7199 }, { data_complete_until_tick: null }]) {
    assert.equal(originalEofNote(tail, { ...state, ...patch }), null);
  }
  assert.equal(originalEofNote({ ...tail, ticks_per_second: undefined }, state), null);
  assert.equal(originalEofNote(tail, { durationMs: 25000, loadedCount: 9000 }), null);
});

test("#142 UX incomplete 20–30 s keeps contract interval with separate observed EOF", () => {
  const tail = entry({ window: { ...window, start_tick: 7200, end_tick: 10800 },
    expected: { expected_label: null, reason: "incomplete_reference" },
    result: { status: "unavailable", reason_code: "insufficient_data", detail_code: "input_not_ready" } });
  const view = intervalPresentation(tail, { example, models,
    analyticalState: { ...window, end_of_source: true, data_complete_until_tick: 9000, window_policy: { ticks_per_second: 360 } } });
  assert.equal(view.interval, "20,00–30,00 s"); assert.equal(view.heading, "Intervalo incompleto");
  assert.equal(view.eof, "El registro termina a 25,00 s"); assert.equal(tail.window.end_tick, 10800);
});

test("#142 UX technical sheet exports bounded safe whitelist, no X paths personal IDs or canonical blobs", () => {
  const ctx = context(); const e = ctx.inference.state.results[0];
  e.window.source_ref = "private-person-123:/home/someone/private.csv";
  e.window.window_id = `window:${JSON.stringify({ personal_id: "private-person-123", X: Array(100).fill(99), path: "/home/someone/private.csv" })}`;
  e.X = [1, 2, 3]; e.token = "secret-token"; e.env = "private-env";
  const rows = technicalMetadata(ctx.inference, ctx.analyticalState);
  const text = technicalClipboardText(rows);
  assert.match(text, /source_fingerprint: sha256:[a-f0-9]{64}/);
  assert.match(text, /model_hash: b|model_hash: a/);
  assert.doesNotMatch(text, /private-person|private.csv|someone|secret-token|private-env|personal_id|\bX\b/);
  assert.equal(rows.find(row => row.key === "window_fingerprint").value, `sha256:${sha256Hex(e.window.window_id)}`);
  assert.ok(text.length <= 4096);
  assert.doesNotMatch(technicalClipboardText([...rows, { key: "secret", value: "secret-token" }]), /secret-token/);
});

test("#142 UX projection cannot mutate signal amplitudes support identity or result order", () => {
  const ctx = context(); ctx.inference.state.results.push(entry({ window: { ...window, start_tick: 0, end_tick: 3600 }, X: [1, 2, 3] }));
  const before = JSON.stringify(ctx); freeze(ctx);
  analysisPresentation(ctx);
  ctx.inference.state.results.forEach(item => intervalPresentation(item, { example, analyticalState: ctx.analyticalState, models }));
  technicalClipboardText(technicalMetadata(ctx.inference, ctx.analyticalState));
  assert.equal(JSON.stringify(ctx), before);
});

test("#142 UX production panel contains readable technical result and no raw JSON or internal issue codes", () => {
  const ctx = context(); const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  assert.match(html, /Resultado de prueba A/); assert.match(html, /AFIB — etiqueta ficticia/);
  assert.doesNotMatch(html, /<pre|JSON|PENDING_SPECIFIC_GO|FREEZE_BLOCKED/);
  assert.doesNotMatch(html, /Predicción: AFIB/);
});

test("history opens with one collapsed summary per receipt, newest arrival first, keeping fixture outputs identifiable", () => {
  const ctx = context();
  ctx.inference.state.results = Array.from({ length: 5 }, (_, i) => entry({ window: { ...window, window_id: `window-${i}`, start_tick: i * 3600, end_tick: (i + 1) * 3600 } }));
  const before = JSON.stringify(ctx); freeze(ctx);
  const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  const [visible, history] = [html.split('<dialog')[0], html.split('<dialog class="app-dialog history-dialog"')[1]];
  assert.equal((visible.match(/class="rhythm-result"/g) || []).length, 1);
  const rows = [...history.matchAll(/<li\b[^>]*\bdata-window-id="([^"]+)"[^>]*>([\s\S]*?)<\/li>/g)];
  assert.deepEqual(rows.map(row => row[1]), ['window-4', 'window-3', 'window-2', 'window-1', 'window-0']);
  for (const [, id, row] of rows) {
    const disclosure = row.match(/<details\b([^>]*)>\s*<summary\b[^>]*>([\s\S]*?)<\/summary>/);
    assert.ok(disclosure, id);
    assert.doesNotMatch(disclosure[1], /\sopen\b/, id);
    assert.match(disclosure[2], /prueba A/i);
    assert.doesNotMatch(disclosure[2], /data-result="(?:N|AFIB)"|Versión|Política temporal/);
  }
  assert.match(visible, /data-window-id="window-4"/);
  assert.match(history, /Historial de intervalos/);
  assert.equal(JSON.stringify(ctx), before);
});

test("#142 UX selecting explicit simulator invokes model change once; rendering invokes nothing", () => {
  const ctx = context(); ctx.inference.modelId = models[1].id;
  const calls = []; ctx.inference.setModelId = value => calls.push(value); ctx.inference.refresh = () => calls.push("refresh");
  let tree;
  function Capture() { tree = InferencePanel(ctx); return null; }
  renderToStaticMarkup(React.createElement(Capture));
  function visit(node) { if (!node || typeof node !== "object") return null;
    if (node.type === "button" && node.props.children === "Usar simulador con este ejemplo") return node;
    for (const child of React.Children.toArray(node.props?.children)) { const found = visit(child); if (found) return found; }
    return null;
  }
  const button = visit(tree); assert.ok(button); assert.deepEqual(calls, []);
  button.props.onClick(); assert.deepEqual(calls, ["fixture-v1"]);
});

test("#142 UX technical component exposes complete fingerprint metadata and abbreviates only visible value", () => {
  const ctx = context();
  const before = JSON.stringify(ctx); freeze(ctx);
  const html = renderToStaticMarkup(React.createElement(InferenceTechnicalDetails, ctx));
  assert.match(html, /data-technical-field="source_fingerprint"/);
  assert.ok(html.includes(`data-technical-value="sha256:${sha256Hex(source)}"`));
  assert.match(html, /Copiar ficha técnica/); assert.doesNotMatch(html, /<pre|canonical-window-with-full-identity/);
  assert.equal(JSON.stringify(ctx), before);
});

test("#142 UX display source cache follows changed provenance CSV and reference identities", () => {
  const payload = { kind: "capture", csv: "value,time_ms\n1,0\n2,5\n", manifest: { artificial: true, clinical_data: false } };
  const ctx = context({ example: payload, referenceProfile: false });
  assert.equal(sourcePresentation(ctx).artificial, true);
  const firstSource = `local-csv-text:sha256:${sha256Hex(payload.csv)}`;
  const captured = entry({ window: { ...window, source_ref: firstSource } });
  assert.equal(intervalPresentation(captured, { example: payload, models }).expected.label, "Referencia de prueba");
  payload.csv += "3,10\n";
  assert.equal(intervalPresentation(captured, { example: payload, models }).expected.label, "Referencia anotada");
  payload.manifest.clinical_data = true;
  assert.equal(sourcePresentation(ctx).artificial, false);
  const changed = structuredClone(example);
  assert.equal(intervalPresentation(entry(), { example: changed, models }).expected.label, "Referencia de prueba");
  changed.fragments[0].signal.identity.source_id = "other-original-source";
  assert.equal(intervalPresentation(entry(), { example: changed, models }).expected.label, "Referencia anotada");
});

test("#142 hierarchy Replay ready with zero played samples is prepared, never accumulating", () => {
  for (const referenceProfile of [false, true]) {
    const ctx = context({ referenceProfile, sampleCount: 0, replayState: { status: "ready", loadedCount: 5000, playedCount: 0, currentTimeMs: 0 },
      analyticalState: { reason_code: "reset", total_samples_received: 0 } });
    ctx.inference.state.results = [];
    assert.equal(analysisPresentation(ctx).interval, `${referenceProfile ? "Referencia" : "Captura"} preparada. Pulsa Reproducir`);
    const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
    assert.doesNotMatch(html, /Acumulando|Reuniendo muestras/);
  }
});

test("#142 hierarchy Replay loading playing paused finished have explicit distinct summaries", () => {
  const ctx = context({ replayState: { status: "loading", loadedCount: 0 }, analyticalState: { reason_code: "warming_up" } });
  ctx.inference.state.results = [];
  assert.equal(analysisPresentation(ctx).interval, "Preparando captura o referencia");
  ctx.replayState = { status: "playing", loadedCount: 5000, playedCount: 100 };
  assert.equal(analysisPresentation(ctx).interval, "Reuniendo muestras para el primer intervalo de 10 s");
  ctx.replayState.status = "paused";
  assert.equal(analysisPresentation(ctx).interval, "Reproducción pausada. Intervalo todavía incompleto");
  ctx.replayState.status = "finished";
  assert.equal(analysisPresentation(ctx).interval, "Reproducción finalizada");
  ctx.analyticalState.reason_code = "insufficient_data";
  assert.equal(analysisPresentation(ctx).interval, "Reproducción finalizada", "terminal state alone is not an incomplete tail");
  ctx.analyticalState.last_window = { availability: "not_ready", reason_code: "insufficient_data" };
  assert.equal(analysisPresentation(ctx).interval, "Reproducción finalizada. El intervalo final está incompleto");
  ctx.replayState.fragmentLimited = true;
  assert.equal(analysisPresentation(ctx).interval, 'Fragmento autorizado finalizado; el registro original continúa');
  ctx.replayState.endReason = 'demo_range';
  assert.equal(analysisPresentation(ctx).interval, 'Demostración finalizada; el registro original continúa');
});

test("#142 hierarchy data and load errors precede generic playback or pending messages", () => {
  const ctx = context({ replayState: { status: "playing", loadedCount: 5000 }, analyticalState: { reason_code: "invalid_data" } });
  ctx.inference.state.results = [];
  ctx.inference.state.pending = 1;
  assert.match(analysisPresentation(ctx).interval, /No se puede verificar el tiempo original/);
  ctx.analyticalState.reason_code = "gap";
  assert.match(analysisPresentation(ctx).interval, /faltan datos/);
  ctx.replayState.status = "error"; ctx.replayState.error = "CSV no válido";
  assert.match(analysisPresentation(ctx).interval, /No se pudo preparar/);
  assert.doesNotMatch(analysisPresentation(ctx).interval, /Pulsa Reproducir|Reuniendo muestras/);
});

test("#142 hierarchy old results remain visible with a current invalid clock or paused state", () => {
  const ctx = context({ replayState: { status: "paused", loadedCount: 9000 }, analyticalState: { pending_sample_count: 0 } });
  let html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  assert.match(html, /Reproducción pausada/); assert.doesNotMatch(html, /Intervalo todavía incompleto/);
  assert.match(html, /Resultado de prueba A/);
  ctx.analyticalState.pending_sample_count = 32;
  html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  assert.match(html, /Intervalo todavía incompleto/);
  ctx.analyticalState.reason_code = "invalid_data";
  html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  assert.match(html, /No se puede verificar el tiempo original/); assert.match(html, /Resultado de prueba A/);
});

test("#142 hierarchy selected name and permission stay outside closed configuration and option text", () => {
  const ctx = context(); ctx.inference.modelId = models[1].id;
  const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  const [main, configuration] = html.split('<dialog class="app-dialog analysis-dialog"');
  assert.match(main, /class="inference-model-name">FCN 1D de Wang/);
  assert.match(main, /class="rhythm-state">Pendiente de habilitación/);
  assert.match(configuration, /Configurar análisis/);
  const options = [...configuration.matchAll(/<option[^>]*>(.*?)<\/option>/g)].map(match => match[1]);
  assert.deepEqual(options, ["FCN 1D de Wang", "Simulador de integración"]);
  assert.match(configuration, /<optgroup label="Pruebas de integración · datos o pesos artificiales">/);
  assert.doesNotMatch(html, /<dialog[^>]*\bopen(?:>|=| )/);
  const before = JSON.stringify(ctx); freeze(ctx);
  renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  assert.equal(JSON.stringify(ctx), before);
});

test("#142 hierarchy missing capabilities keep known selected name without granting authorization", () => {
  const ctx = context(); ctx.inference.modelId = models[1].id;
  ctx.inference.serviceState = { status: "backend_unavailable", capabilities: null };
  const view = analysisPresentation(ctx);
  assert.equal(view.model.name, "FCN 1D de Wang"); assert.equal(view.model.permission, "unchecked");
  assert.equal(view.model.permissionLabel, "Permiso sin comprobar");
  assert.equal(view.simulatorId, null);
  assert.match(renderToStaticMarkup(React.createElement(InferencePanel, ctx)), /No se puede conectar/);
});

test("#142 hierarchy latest means arrival, all previous reasons bindings and nonzero times retained", () => {
  const ctx = context();
  const details = ["queue_full", "timeout", "response_identity_mismatch"];
  ctx.inference.state.results = details.map((detail_code, index) => entry({
    window: { ...window, window_id: `original-${index}`, start_tick: (50 - index * 10) * 1000,
      end_tick: (60 - index * 10) * 1000, ticks_per_second: 1000 },
    result: { status: "unavailable", reason_code: "inference_error", detail_code }
  }));
  const before = JSON.stringify(ctx); freeze(ctx);
  const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  const [latest, history] = [html.split('<dialog')[0], html.split('<dialog class="app-dialog history-dialog"')[1]];
  assert.match(latest, /30,00–40,00 s/); assert.match(latest, /original-2/);
  assert.doesNotMatch(latest, /original-0|original-1/);
  assert.match(history, /40,00–50,00 s/); assert.match(history, /50,00–60,00 s/);
  assert.deepEqual([...history.matchAll(/<li\b[^>]*\bdata-window-id="([^"]+)"/g)].map(row => row[1]),
    ['original-2', 'original-1', 'original-0']);
  assert.match(history, /Tiempo de respuesta agotado/); assert.match(history, /Cola llena/);
  assert.match(latest, /Respuesta descartada/);
  assert.equal(JSON.stringify(ctx), before);
});

test("#142 hierarchy long unknown model name remains complete outside the select and distinct from permission", () => {
  const label = "Modelo experimental de integración con nombre descriptivo largo";
  const ctx = context(); ctx.inference.modelId = "long-model";
  ctx.inference.serviceState.capabilities = { models: [{ id: "long-model", kind: "real", authorized: false, label }] };
  const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  const [main] = html.split('<dialog class="app-dialog analysis-dialog"');
  assert.ok(main.includes(label)); assert.match(main, /Pendiente de habilitación/);
  assert.doesNotMatch(main, /long-model/);
});


test('E4-B cadence selector offers exclusively 10/10 and 10/5 while the panel reports server-confirmed policy', () => {
  const ctx = candidateContext(), model = ctx.inference.serviceState.capabilities.models[0];
  Object.assign(model, { temporal_policies: V3_TEMPORAL_POLICIES,
    temporal_policy_sources: { annotated_reference: V3_TEMPORAL_POLICIES.map(p => p.ref) } });
  ctx.inference.temporalPolicyRef = temporalPolicyForStride(5).ref;
  ctx.inference.state.v3Session = { status: 'ACTIVE', session: { scope: { temporal_policy_ref: temporalPolicyForStride(10).ref } } };
  const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  const [main, configuration] = html.split('<dialog class="app-dialog analysis-dialog"');
  assert.match(main, /10 s de ECG · cada 10 s/);
  assert.doesNotMatch(main, /10 s de ECG · cada 5 s/);
  assert.match(configuration, /Perfil de análisis/);
  assert.match(configuration, /Cada 10 s · referencia/); assert.match(configuration, /Cada 5 s · experimental/);
  assert.match(configuration, /<option[^>]*selected=""[^>]*>Segmento 10 s · Cada 10 s · referencia<\/option>/);
  assert.doesNotMatch(configuration, /<option[^>]*selected=""[^>]*>Segmento 10 s · Cada 5 s · experimental<\/option>/);
  assert.match(configuration, /no garantizan un tiempo de detección/);
  assert.match(configuration, /aria-label="Perfil de análisis"[^>]*disabled/);
});
for (const flags of [{ v3StopPending: true }, { v3StopUnconfirmed: true }]) {
  test(`E4-B cadence change is disabled during ${Object.keys(flags)[0]}`, () => {
    const ctx = candidateContext(); Object.assign(ctx.inference.state, flags);
    const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
    assert.match(html, /aria-label="Perfil de análisis"[^>]*disabled/);
    assert.match(html, /espera la confirmación de parada/);
  });
}
test('E4-B history retains distinct overlapping windows and their confirmed policies without assigning episodes', () => {
  const ctx = candidateContext(), first = ctx.inference.state.results[0];
  first.temporal_policy_ref = temporalPolicyForStride(5).ref; first.received_at_unix_ms = 1700000000000;
  const second = structuredClone(first); second.window.window_id = 'overlap-N'; second.window.start_tick += 1800; second.window.end_tick += 1800;
  second.result.predicted_class = 'N'; ctx.inference.state.results.push(second);
  const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  assert.match(html, /Segmento: 10 s · Análisis cada 5 s/);
  assert.match(html, /Respuesta recibida en el navegador/);
  assert.match(html, /ventanas pueden solaparse/i);
  assert.match(html, /Posible AFIB/); assert.match(html, /overlap-N/);
});


for (const unsupported of ['canal V1', 'captura sin reloj acreditado', 'Directo sin señal']) {
  test(`E4-B five-second option is disabled with a reason for ${unsupported}, while ten-second reference remains selectable`, () => {
    const ctx = candidateContext(), model = ctx.inference.serviceState.capabilities.models[0];
    Object.assign(model, { temporal_policies: V3_TEMPORAL_POLICIES,
      temporal_policy_sources: { annotated_reference: V3_TEMPORAL_POLICIES.map(p => p.ref),
        capture_replay: V3_TEMPORAL_POLICIES.map(p => p.ref), live: V3_TEMPORAL_POLICIES.map(p => p.ref) } });
    ctx.inference.temporalPolicyRef = temporalPolicyForStride(10).ref;
    if (unsupported === 'canal V1') ctx.cadenceSourceIssue = 'El análisis cada 5 s requiere el canal MLII. Selecciona ese canal en la biblioteca.';
    if (unsupported === 'captura sin reloj acreditado') { ctx.referenceProfile = false; ctx.sourceKind = 'capture'; }
    if (unsupported === 'Directo sin señal') { ctx.mode = 'live'; ctx.referenceProfile = false; ctx.sampleCount = 0; ctx.analyticalState = {}; }
    const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
    const cadence = html.match(/<select aria-label="Perfil de análisis"[\s\S]*?<\/select>/)[0];
    const ten = cadence.match(/<option[^>]*>Segmento 10 s · Cada 10 s · referencia<\/option>/)[0];
    const five = cadence.match(/<option[^>]*>Segmento 10 s · Cada 5 s · experimental<\/option>/)[0];
    assert.doesNotMatch(ten, /disabled/); assert.match(five, /disabled/);
    assert.match(html, unsupported === 'canal V1' ? /requiere el canal MLII/ : unsupported === 'Directo sin señal'
      ? /Esperando señal del dispositivo/ : /La captura no acredita sus tiempos originales/);
  });
}
test('E4-B verified MLII keeps overlap selectable and a stale five-second preference cannot start on V1', () => {
  const ctx = candidateContext(), model = ctx.inference.serviceState.capabilities.models[0];
  Object.assign(model, { temporal_policies: V3_TEMPORAL_POLICIES,
    temporal_policy_sources: { annotated_reference: V3_TEMPORAL_POLICIES.map(p => p.ref) } });
  ctx.inference.temporalPolicyRef = temporalPolicyForStride(5).ref;
  let html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  assert.doesNotMatch(html.match(/<option[^>]*>Segmento 10 s · Cada 5 s · experimental<\/option>/)[0], /disabled/);
  ctx.cadenceSourceIssue = 'El análisis cada 5 s requiere el canal MLII. Selecciona ese canal en la biblioteca.';
  html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  assert.match(html, /perfil elegido no es compatible con esta fuente/);
  assert.match(html, /<button class="tool-button" disabled="">Iniciar sesión<\/button>/);
});
test('E4-B App derives the overlap channel issue from the currently selected library channel only', async () => {
  const app = await readFile(new URL('../App.jsx', import.meta.url), 'utf8');
  const expression = app.match(/cadenceSourceIssue=\{([\s\S]*?)\}/)?.[1];
  assert.ok(expression);
  const issue = new Function('libraryActive', 'libraryStream', `return (${expression});`);
  const library = { record: { channels: [{ name: 'MLII' }, { name: 'V1' }] }, channel: 0 };
  assert.equal(issue(true, library), null);
  library.channel = 1; assert.match(issue(true, library), /requiere el canal MLII/);
  assert.equal(issue(false, library), null);
  assert.equal(issue(true, { record: null }), null);
});

for (const seconds of [5,7]) test(`E4-C2 ${seconds}s shows complete profiles, confirmed own support and preserves historical10s results`,()=>{
  const ctx=candidateContext(),model=ctx.inference.serviceState.capabilities.models[0];
  model.context_profiles=V3_CONTEXT_PROFILES.map(p=>({...p,adapter_revision:'own-v3-context-adapter-e4c2/1.0.0',profile_preparation_ref:`fixture-${p.context_seconds}`,
    profile_preparation_sha256:'a'.repeat(64),profile_representation_ref:`own_sequence/derived360Hz/${p.context_seconds*360}/float32`}));
  model.context_profile_sources={annotated_reference:V3_CONTEXT_PROFILES.map(p=>p.ref)};
  const profile=V3_CONTEXT_PROFILES.find(p=>p.context_seconds===seconds);
  ctx.inference.temporalPolicyRef=profile.ref;
  ctx.inference.state.v3Session={status:'ACTIVE',session:{scope:{temporal_policy_ref:profile.ref}}};
  ctx.inference.state.results[0].temporal_policy_ref=temporalPolicyForStride(10).ref;
  const html=renderToStaticMarkup(React.createElement(InferencePanel,ctx));
  const [main,configuration]=html.split('<dialog class="app-dialog analysis-dialog"');
  assert.match(main,new RegExp(`${seconds} s de ECG · cada 5 s`));
  assert.match(configuration,/Segmento: 10 s · Análisis cada 10 s/);
  const select=configuration.match(/<select aria-label="Perfil de análisis"[\s\S]*?<\/select>/)[0];
  assert.equal((select.match(/<option /g)||[]).length,4);
  assert.match(select,/disabled/);assert.match(configuration,/Los pesos se entrenaron con segmentos de 10 s/);
  assert.match(configuration,/transferencia experimental/);
});

function completeContextProfiles(ctx) {
  const model = ctx.inference.serviceState.capabilities.models[0];
  model.context_profiles = V3_CONTEXT_PROFILES.map(profile => ({ ...profile,
    adapter_revision: 'own-v3-context-adapter-e4c2/1.0.0',
    profile_preparation_ref: `presentation-fixture-${profile.context_seconds}`,
    profile_preparation_sha256: 'a'.repeat(64),
    profile_representation_ref: `own_sequence/derived360Hz/${profile.context_seconds * 360}/float32` }));
  model.context_profile_sources = { annotated_reference: V3_CONTEXT_PROFILES.map(profile => profile.ref) };
  return ctx;
}

for (const seconds of [5, 7]) test(`E4-C2 closure ${seconds}s help distinguishes training, input, cadence and visible scale`, () => {
  const ctx = completeContextProfiles(candidateContext());
  const profile = V3_CONTEXT_PROFILES.find(item => item.context_seconds === seconds);
  ctx.inference.temporalPolicyRef = profile.ref;
  ctx.inference.state.v3Session = { status: 'ACTIVE', session: { scope: { temporal_policy_ref: profile.ref } } };
  const before = JSON.stringify(ctx); freeze(ctx);
  const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  const help = html.match(/<details class="candidate-legend">[\s\S]*?<\/details>/)?.[0];
  const limits = html.match(/<details class="inference-analysis-note">[\s\S]*?<\/details>/)?.[0];
  assert.ok(help); assert.ok(limits);
  assert.match(html, new RegExp(`${seconds} s de ECG · cada 5 s`));
  assert.match(help, /Las vistas de 5, 8, 10 y 20 s solo cambian el tramo visible/);
  assert.match(help, /El análisis utiliza la duración y la cadencia del perfil confirmado para cada sesión/);
  assert.doesNotMatch(help, /modelo sigue analizando ventanas de 10 s|entrada fija|siempre.{0,30}10 s/);
  assert.match(help, /ventanas candidatas a AFIB, no el inicio y final de un episodio clínico/);
  assert.match(help, /Sin resaltado no significa ritmo normal ni análisis realizado/);
  assert.match(limits, /Los pesos se entrenaron con segmentos de 10 s/);
  assert.match(limits, /Los segmentos de 5 y 7 s son transferencia experimental de esos mismos pesos/);
  assert.match(limits, /cifras históricas de desarrollo no son una evaluación de eficacia de cada perfil nuevo/);
  assert.match(limits, /28 ventanas anotadas como N/); assert.match(limits, /20 falsos positivos/);
  assert.match(limits, /no constituyen una evaluación independiente de test/);
  assert.equal(JSON.stringify(ctx), before);
});

test('E4-C2 closure accessible profile selector retains exactly four options and initial 10/10', () => {
  const ctx = completeContextProfiles(candidateContext());
  ctx.inference.state.v3Session = { status: 'IDLE' };
  delete ctx.inference.temporalPolicyRef;
  const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  const select = html.match(/<select aria-label="Perfil de análisis"[\s\S]*?<\/select>/)?.[0];
  assert.ok(select); assert.match(html, /<label>Perfil temporal/);
  assert.doesNotMatch(html, /aria-label="Frecuencia de análisis"/);
  assert.doesNotMatch(select, /disabled/);
  const options = [...select.matchAll(/<option value="([^"]+)"([^>]*)>([^<]+)<\/option>/g)];
  assert.deepEqual(options.map(item => [item[1], item[3]]), V3_CONTEXT_PROFILES.map(profile => [profile.ref,
    `Segmento ${profile.context_seconds} s · Cada ${profile.stride_seconds} s · ${profile.stride_seconds === 10 ? 'referencia' : 'experimental'}`]));
  assert.equal(options.length, 4);
  assert.deepEqual(options.filter(item => /selected/.test(item[2])).map(item => item[1]), [temporalPolicyForStride(10).ref]);
});

test('E4-C2 closure every profile stays locked through session start, activity and unconfirmed stop', () => {
  const locks = [
    { status: 'ARMED' }, { status: 'STARTING' }, { status: 'ACTIVE' },
    { status: 'STOPPED', state: { v3StopPending: true } },
    { status: 'STOPPED', state: { v3StopUnconfirmed: true } },
    { status: 'STOPPED', stopWarning: 'Confirmación de parada pendiente' }
  ];
  for (const profile of V3_CONTEXT_PROFILES) for (const lock of locks) {
    const ctx = completeContextProfiles(candidateContext());
    ctx.inference.temporalPolicyRef = profile.ref;
    ctx.inference.state.v3Session = { status: lock.status, session: { scope: { temporal_policy_ref: profile.ref } } };
    Object.assign(ctx.inference.state, lock.state);
    ctx.inference.stopWarning = lock.stopWarning;
    const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
    const select = html.match(/<select aria-label="Perfil de análisis"[\s\S]*?<\/select>/)?.[0];
    assert.ok(select, `${profile.ref}: ${lock.status}`);
    assert.match(select, /^<select[^>]*disabled=""/);
    assert.equal((select.match(/<option /g) || []).length, 4);
    assert.match(select, new RegExp(`<option value="${profile.ref}"[^>]*selected=""`));
    assert.match(html, /espera la confirmación de parada antes de cambiar el modelo o el perfil/);
  }
});

// Refinement: these are presentation and admission tests with artificial state;
// no prepared checkpoint is loaded and no analysis request is submitted.
test('E5-C refinement identifies V3 and one temporal contract in MIT-BIH, CSV and Directo', () => {
  for (const [mode, referenceProfile, compact] of [['replay', true, true], ['replay', false, false], ['live', false, false]]) {
    const ctx = candidateContext(); Object.assign(ctx, { mode, referenceProfile, compact });
    ctx.replayState = { status: 'playing', loadedCount: 7200, inferenceEndTick: 7200 };
    const model = ctx.inference.serviceState.capabilities.models[0]; model.preparation_state = 'READY';
    ctx.inference.state.v3Session = { status: 'ACTIVE', session: { scope: { temporal_policy_ref: temporalPolicyForStride(10).ref } } };
    const before = JSON.stringify(ctx); freeze(ctx);
    const main = renderToStaticMarkup(React.createElement(InferencePanel, ctx)).split('<dialog')[0];
    assert.match(main, /<h2 id="inference-title">Análisis de ritmo<\/h2>/);
    assert.match(main, /Ensemble de 3 CNN 1D multiescala/);
    assert.equal((main.match(/10 s de ECG · cada 10 s/g) || []).length, 1);
    assert.doesNotMatch(main, /Segmento:|Cadencia pendiente|Modelo preparado/);
    assert.match(main, /Sesión activa/); assert.match(main, /Detener sesión/);
    assert.match(main, /10,00–20,00 s/); assert.match(main, /AFIB/);
    assert.equal(JSON.stringify(ctx), before);
  }
});

test('E5-C refinement never asks for a new source when the reference is already loaded without an optional display name', () => {
  const ctx = candidateContext(); ctx.compact = true; ctx.sampleCount = 0;
  ctx.analyticalState = { status: 'development_windows', reason_code: 'separate_demo_authority' };
  ctx.replayState = { status: 'ready', loadedCount: 7200, inferenceEndTick: 7200 };
  ctx.inference.serviceState.capabilities.models[0].preparation_state = 'READY';
  ctx.inference.state = { results: [], v3Session: { status: 'IDLE' } };
  const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  assert.match(html, /Fuente disponible/); assert.match(html, /Referencia cargada/);
  assert.doesNotMatch(html, /Selecciona una captura|Selecciona una grabación/);
  assert.match(html.split('<dialog')[0], /<button class="tool-button">Iniciar sesión<\/button>/);
});

test('E5-C refinement explicitly distinguishes loading, absent source, failed source and selected original reference', async () => {
  const { preparationSourcePresentation } = await import('./inferencePreparation.js');
  const base = { mode: 'replay', referenceProfile: true, sampleCount: 0 };
  const cases = [
    [{ status: 'idle', loadedCount: 0 }, false, /Selecciona una captura/],
    [{ status: 'loading', loadedCount: 7200 }, false, /Preparando la fuente/],
    [{ status: 'error', loadedCount: 7200 }, false, /No se pudo preparar la fuente/],
    [{ status: 'ready', loadedCount: 7200, error: 'ARTIFICIAL: permiso caducado' }, false, /permiso caducado/],
    [{ status: 'ready', loadedCount: -1 }, false, /Selecciona una captura/],
    [{ status: 'ready', loadedCount: Infinity }, false, /Selecciona una captura/],
    [{ status: 'ready', loadedCount: 7200 }, true, /Fuente disponible/],
    [{ status: 'finished', loadedCount: 7200 }, true, /Fuente disponible/]
  ];
  for (const [replayState, canStart, label] of cases) {
    const result = preparationSourcePresentation({ ...base, replayState });
    assert.equal(result.canStart, canStart); assert.match(result.label, label);
  }
});

test('E5-C refinement configuration keeps four closed technical sections and complete original scientific details', () => {
  const ctx = candidateContext(); ctx.compact = true;
  Object.assign(ctx.inference.serviceState.capabilities.models[0], { preparation_state: 'READY',
    decision_policy_id: 'ARTIFICIAL-POLICY', decision_policy_sha256: 'b'.repeat(64), service_revision: 'ARTIFICIAL-SERVICE' });
  const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  const configuration = html.split('<dialog class="app-dialog analysis-dialog"')[1].split('</dialog>')[0];
  const sections = [...configuration.matchAll(/<details\b[^>]*>[\s\S]*?<\/details>/g)].map(match => match[0]);
  assert.equal(sections.length, 4);
  for (const title of ['Cómo funciona el modelo', 'Limitaciones y evaluación', 'Explicación de ventanas AFIB', 'Información técnica avanzada'])
    assert.ok(sections.some(section => section.includes(`<summary>${title}</summary>`)));
  assert.ok(sections.every(section => !/^<details[^>]*\bopen(?: |>|=)/.test(section)));
  const visible = sections.reduce((body, section) => body.replace(section, ''), configuration);
  assert.match(visible, /Modelo seleccionado/); assert.match(visible, /Perfil temporal/);
  assert.match(visible, /Modelo preparado/); assert.match(visible, /Las tres redes analizan el mismo segmento de ECG/);
  assert.doesNotMatch(visible, /semillas|54\.634|163\.902|0,215334|28 ventanas|ARTIFICIAL-POLICY|Transformer/);
  const advanced = sections.find(section => section.includes('Información técnica avanzada'));
  for (const required of ['OwnRhythmNet C1', '42, 43 y 44', '6, 5 y 13', '54.634', '163.902', '0,21533401574318606', 'ARTIFICIAL-POLICY', 'ARTIFICIAL-SERVICE', 'b'.repeat(64)])
    assert.ok(advanced.includes(required), required);
  const limits = sections.find(section => section.includes('Limitaciones y evaluación'));
  assert.match(limits, /28 ventanas anotadas como N/); assert.match(limits, /20 falsos positivos/);
  assert.match(limits, /no constituyen una evaluación independiente de test/);
  assert.match(limits, /probabilidad clínica calibrada/);
});

test('E5-C refinement switching the next temporal profile never relabels an older accepted result', () => {
  const ctx = completeContextProfiles(candidateContext());
  ctx.inference.temporalPolicyRef = V3_CONTEXT_PROFILES.find(profile => profile.context_seconds === 7).ref;
  ctx.inference.state.v3Session = { status: 'STOPPED' };
  ctx.inference.state.results[0].temporal_policy_ref = temporalPolicyForStride(10).ref;
  const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  const [main, dialogs] = html.split('<dialog class="app-dialog analysis-dialog"');
  assert.match(main, /7 s de ECG · cada 5 s/); assert.match(main, /data-temporal-state="selected"/);
  assert.match(main, /10,00–20,00 s/); assert.match(main, /AFIB/);
  assert.match(dialogs, /Segmento: 10 s · Análisis cada 10 s/);
});

test('E5-C refinement model/profile controls lock until STOP acknowledgement and reopen without changing their selections', () => {
  const previous = Object.getOwnPropertyDescriptor(globalThis, INTERACTION_KEY);
  const ctx = completeContextProfiles(candidateContext()), calls = [];
  const selected = V3_CONTEXT_PROFILES.find(profile => profile.context_seconds === 7).ref;
  ctx.inference.temporalPolicyRef = selected;
  ctx.inference.setModelId = id => calls.push(['model', id]);
  ctx.inference.setTemporalPolicyRef = (...args) => calls.push(['profile', ...args]);
  let panel;
  try {
    panel = interactionHarness(InteractivePanel, ctx);
    const find = label => findElement(panel.tree, node => node.type === 'select' && node.props['aria-label'] === label);
    for (let repeat = 0; repeat < 2; repeat++) {
      findElement(panel.tree, node => node.type === 'button' && node.props.children === 'Configurar').props.onClick(); panel.render();
      assert.equal(find('Análisis seleccionado').props.value, OWN_V3_ID);
      assert.equal(find('Perfil de análisis').props.value, selected);
      findElement(panel.tree, node => node.props?.title === 'Configurar análisis').props.onClose(); panel.render();
    }
    assert.deepEqual(calls, []);
    for (const flags of [{ v3Session: { status: 'ARMED' } }, { v3Session: { status: 'STARTING' } },
      { v3Session: { status: 'ACTIVE' } }, { v3StopPending: true }, { v3StopUnconfirmed: true }]) {
      panel.render({ inference: { ...ctx.inference, state: { ...ctx.inference.state, ...flags } } });
      assert.equal(Boolean(find('Análisis seleccionado').props.disabled), true);
      assert.equal(Boolean(find('Perfil de análisis').props.disabled), true);
    }
    panel.render({ inference: ctx.inference });
    assert.equal(Boolean(find('Análisis seleccionado').props.disabled), false);
    assert.equal(Boolean(find('Perfil de análisis').props.disabled), false);
    find('Análisis seleccionado').props.onChange({ target: { value: 'fixture-v1' } });
    find('Perfil de análisis').props.onChange({ target: { value: temporalPolicyForStride(10).ref } });
    assert.deepEqual(calls, [['model', 'fixture-v1'], ['profile', temporalPolicyForStride(10).ref, 'annotated_reference']]);
  } finally {
    panel?.unmount();
    if (previous) Object.defineProperty(globalThis, INTERACTION_KEY, previous);
    else delete globalThis[INTERACTION_KEY];
  }
});

test('E5-C refinement never substitutes comparison tools for a selected V3 during capability loading or failure', () => {
  for (const status of ['loading', 'backend_unavailable']) {
    const ctx = candidateContext();
    ctx.inference.serviceState = { status, capabilities: null };
    ctx.inference.prepareComparison = () => { throw Error('No campaign may start during presentation'); };
    const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
    assert.match(html, /Ensemble de 3 CNN 1D multiescala/);
    assert.doesNotMatch(html, /Pruebas técnicas de integración|Preparar comparación artificial|Preparar comparación real autorizada/);
    assert.match(html, /Cómo funciona el modelo/); assert.match(html, /Limitaciones y evaluación/);
    assert.match(html, /<select aria-label="Análisis seleccionado" disabled="">/);
  }
});
