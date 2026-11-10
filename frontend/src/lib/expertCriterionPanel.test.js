import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { transformSync } from 'rolldown/utils';
const KEY='__expertPanelTest',moduleUrl=s=>`data:text/javascript;base64,${Buffer.from(s).toString('base64')}`;
const react=moduleUrl(`export const useState=(...args)=>globalThis.${KEY}.useState(...args);`);
const location=new URL('../components/ExpertCriterionPanel.jsx',import.meta.url);
const source=await readFile(location,'utf8'),compiled=transformSync(location.pathname,source,{lang:'jsx',jsx:{runtime:'classic',pragma:'jsx',pragmaFrag:'fragment'}});
assert.deepEqual(compiled.errors,[]);
const code=compiled.code.replace(/from\s+(["'])([^"']+)\1/g,(_a,_q,s)=>`from ${JSON.stringify(s==='react'?react:new URL(s,location).href)}`);
const{ExpertCriterionPanel}=await import(moduleUrl(`const fragment='fragment',jsx=(type,attributes,...children)=>({type,attributes:attributes||{},children});\n${code}`));
const nodes=n=>Array.isArray(n)?n.flatMap(nodes):n&&typeof n==='object'?[n,...nodes(n.children)]:[];
const text=n=>Array.isArray(n)?n.map(text).join(' '):n&&typeof n==='object'?text(n.children):typeof n==='string'||typeof n==='number'?String(n):'';
function fixture(criterion){const slots=[];let cursor=0,starts=0,stops=0;
 const props={criterion:{state:'IDLE',message:'',rows:[],queued:0,...criterion,stop:()=>stops++},replayStatus:'paused',onStart:()=>starts++};
 const f={tree:null,props,useState(value){const i=cursor++;if(!(i in slots))slots[i]=value;return[slots[i],next=>slots[i]=typeof next==='function'?next(slots[i]):next];},
 render(){cursor=0;globalThis[KEY]=f;f.tree=ExpertCriterionPanel(props);return f.tree;},
 click(label){const found=nodes(f.tree).filter(n=>n.type==='button'&&text(n).replace(/\s+/g,' ').trim()===label);assert.equal(found.length,1,label);found[0].attributes.onClick();f.render();},
 get starts(){return starts;},get stops(){return stops;}};f.render();return f;}
const row=(index=0)=>({record_id:'203',session_id:'ARTIFICIAL-session',binding:{window_id:'w'+index,start_tick:index*3600,end_tick:(index+1)*3600},
 reference:{intervals:[{start_tick:0,end_tick:7200,label:'(AFIB'}]},policy:{weight_basis:'ARTIFICIAL fixture, no scientific validation'},
 result:{result_id:'fixture'+index,status:'available',decision:'N',experts:[{id:'fixture1',label:'Modelo artificial uno',family:'FAKE',vote:'AFIB',weight:.2,native_score:.9,contribution_N:0,contribution_AFIB:.2},
 {id:'fixture2',label:'Modelo artificial dos',family:'FAKE',vote:'N',weight:.8,native_score:.1,contribution_N:.8,contribution_AFIB:0}],
 disagreement:true,agreement:{N:1,AFIB:1},vote_mass:{N:.8,AFIB:.2},execution:{receipt_ref:'ARTIFICIAL'},explanation:{mathematical:'Votación artificial verificable'}}});
test('E5-C panel has exactly one principal entry, no dialog, configuration or weight selectors',()=>{
 const f=fixture();assert.equal(nodes(f.tree).filter(n=>n.type==='button').length,1);assert.match(text(f.tree),/Criterio de expertos/);
 assert.equal(nodes(f.tree).some(n=>n.type==='dialog'||n.type==='select'||n.type==='input'),false);f.click('Criterio de expertos');assert.equal(f.starts,1);
});
test('E5-C active entry opens details without starting twice; STOP remains outside collapsible content',()=>{
 const f=fixture({state:'ACTIVE',rows:[row()]});f.click('Criterio de expertos');assert.equal(f.starts,0);assert.match(text(f.tree),/Reproduce el ECG/);
 f.click('Ocultar detalle');assert.ok(nodes(f.tree).some(n=>n.type==='button'&&text(n)==='Detener criterio'));
 f.click('Detener criterio');assert.equal(f.stops,1);
});
test('E5-C opinions and mathematical contributions remain distinct from the independent reference',()=>{
 const f=fixture({state:'ACTIVE',rows:[row()]});f.click('Criterio de expertos');const display=text(f.tree);
 assert.match(display,/Los expertos discrepan/);assert.match(display,/Referencia anotada · independiente/);assert.match(display,/no se envían/);
 assert.match(display,/Score original/);assert.match(display,/no representan una probabilidad clínica/);
 const labels=nodes(f.tree).filter(n=>n.attributes.className==='expert-decision-label');assert.equal(text(labels[0]),'N');
 assert.match(display,/Explicación de la señal no disponible/);assert.match(display,/Carlos no ha revisado/);
});
test('E5-C history consultation creates no analysis and identifies previous source/interval',()=>{
 const f=fixture({state:'ACTIVE',rows:[row(),row(1)]});f.click('Criterio de expertos');
 f.click('Registro 203 · 0–10 s · N');assert.equal(f.starts,0);assert.match(text(f.tree),/Decisión anterior · historial/);
 const heading=nodes(f.tree).find(n=>n.type==='h3');assert.match(text(heading),/0–10 s/);
});
test('E5-C unavailable and inconclusive results never appear as N',()=>{
 for(const status of ['unavailable','inconclusive']){const r=row();r.result.status=status;r.result.decision=null;
 const f=fixture({state:'STOPPED',rows:[r]});f.click('Criterio de expertos');const label=nodes(f.tree).find(n=>n.attributes.className==='expert-decision-label');assert.equal(text(label),status==='inconclusive'?'No concluyente':'No disponible');}
});
test('E5-C a previous session result is historical while a new session is waiting',()=>{
 const f=fixture({state:'ACTIVE',session:{session_id:'NEW-session'},rows:[row()]});f.click('Criterio de expertos');
 assert.match(text(f.tree),/Decisión anterior · historial/);assert.doesNotMatch(text(f.tree),/Último segmento analizado/);
});
test('E5-C zero weights and tiny positive contributions remain visible without rounding to zero',()=>{
 const r=row();r.result.experts[0].weight=1e-12;r.result.experts[0].contribution_AFIB=1e-12;r.result.experts[1].weight=0;
 const f=fixture({state:'ACTIVE',rows:[r]});f.click('Criterio de expertos');assert.match(text(f.tree),/1E-12/);assert.match(text(f.tree),/peso cero no influye/);
});
test('E5-C real expert names, native rule and weight evidence come from the returned fixed policy',()=>{
 const r=row();delete r.result.experts[0].label;r.policy.members=[{id:'fixture1',label:'Nombre del artefacto',weight:.2,native_rule:{threshold:.215},fit_metrics:{macro_f1:.8,sensitivity_AFIB:.9},reliability:.72}];
 r.policy.weight_fit={participants:['108','203']};const f=fixture({state:'ACTIVE',rows:[r]});f.click('Criterio de expertos');
 const display=text(f.tree).replace(/\s+/g,' ');assert.match(display,/Nombre del artefacto/);assert.match(display,/score supera 0,215/);assert.match(display,/Macro-F1: 0,8/);assert.match(display,/sensibilidad AFIB: 0,9/);assert.match(display,/no son una evaluación independiente/);
});
