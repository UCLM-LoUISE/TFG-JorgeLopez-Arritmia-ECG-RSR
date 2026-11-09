import assert from 'node:assert/strict';
import test from 'node:test';
import { readFile } from 'node:fs/promises';
import { transformSync } from 'rolldown/utils';
import { ARCHIVE_TITLE, AGREEMENT_LABELS, archiveInterval, archiveNumber, disagreementNote } from './committeeArchive.js';

const KEY = '__committeeArchiveTest';
const moduleUrl = source => `data:text/javascript;base64,${Buffer.from(source).toString('base64')}`;
const react = moduleUrl(['useState', 'useRef', 'useEffect'].map(name => `export const ${name}=(...args)=>globalThis.${KEY}.${name}(...args);`).join('\n'));
const location = new URL('../components/CommitteeArchiveDialog.jsx', import.meta.url);
const productionSource = await readFile(location, 'utf8');
const transformed = transformSync(location.pathname, productionSource, { lang: 'jsx', jsx: { runtime: 'classic', pragma: 'jsx', pragmaFrag: 'fragment' } });
assert.deepEqual(transformed.errors, []);
const transformedSource = transformed.code.replace(/from\s+(["'])([^"']+)\1/g, (_all, _q, specifier) => `from ${JSON.stringify(specifier === 'react' ? react
  : specifier === './AppDialog' ? moduleUrl('export function AppDialog() {}') : new URL(specifier, location).href)}`);
const { CommitteeArchiveDialog, DecisionDetails, ExpertRows } = await import(moduleUrl(`const fragment='fragment'; const jsx=(type,attributes,...children)=>({type,attributes:attributes||{},children});\n${transformedSource}\nexport {DecisionDetails, ExpertRows};`));
const nodes = node => Array.isArray(node) ? node.flatMap(nodes) : node && typeof node === 'object' ? [node, ...nodes(node.children)] : [];
const text = node => Array.isArray(node) ? node.map(text).join(' ') : node && typeof node === 'object' ? text(node.children) : ['string','number'].includes(typeof node) ? String(node) : '';
const response = value => new Response(JSON.stringify(value), { headers: { 'content-type': 'application/json' } });
const delayed = () => { let resolve; const promise = new Promise(done => { resolve = done; }); return { promise, resolve }; };
const identity = { dataset:'mitbih', record_id:'116', participant_id:'116', split:'validation', channel:'MLII', unit:'mV', start_tick:0, end_tick:3600, sample_rate:360 };
const configuration = { id:'A_uniform_P_to_Q', label:'A · iguales', level:'A', weighting:'uniform', fold:'P_to_Q', count:1 };
const catalog = { archive_id:'artificial-browser-fixture', configurations:[configuration,
  {...configuration,id:'B_joint_Q_to_P',label:'B · conjunto',level:'B',weighting:'joint',fold:'Q_to_P'}] };
const agreement = {status:'majority_AFIB',counts:{N:1,AFIB:2,unavailable:0},weight_mass:{N:.8,AFIB:.2}};
const row = {id:'fixture-116-0', identity, reference:{label:'AFIB'},result:{status:'available',decision:'N',score:.2,threshold:.5,missing:[]},agreement,outcome:'FN'};
const page = { archive_id:catalog.archive_id, configuration, total:1, offset:0, page_size:20, records:['116'],experts:[{id:'expert',label:'Modelo artificial'}],decisions:[row] };
const full = {...row,configuration_id:configuration.id,weighting:{method:'uniform',explanation:'Artificial fixture.',vector_id:'fixture-vector',adjustment_participants:['108']},experts:[],explanation:{signal_attribution:'not_calculated',expert_review:'pending'}};

function fixture(handler) {
  const oldFetch = globalThis.fetch, slots = [], calls = [];
  let cursor=0, dirty=false, effects=[], mounted=true;
  globalThis.fetch = async (url, options={}) => {
    const parsed = new URL(url); assert.ok(parsed.pathname.startsWith('/api/research/committee-archive/'));
    assert.ok(!options.method || options.method === 'GET', 'inspection makes no mutation requests');
    calls.push({url:parsed,options});
    return handler ? handler(parsed,options,calls.length) : response(parsed.pathname.endsWith('/catalog') ? catalog : parsed.pathname.endsWith('/decisions') ? page : {decision:full});
  };
  const h={tree:null,props:{open:false,onClose:()=>{}},calls,writesAfterUnmount:0,
    useRef(initial){const i=cursor++;slots[i] ||= {current:initial};return slots[i];},
    useState(initial){const i=cursor++;if(!slots[i])slots[i]={value:typeof initial==='function'?initial():initial};return [slots[i].value,next=>{if(!mounted){h.writesAfterUnmount++;return;}const value=typeof next==='function'?next(slots[i].value):next;if(!Object.is(value,slots[i].value)){slots[i].value=value;dirty=true;}}];},
    useEffect(effect,deps){const i=cursor++,old=slots[i];if(!old||deps.some((value,index)=>!Object.is(value,old.deps[index]))){const slot={deps};slots[i]=slot;effects.push(()=>{old?.cleanup?.();slot.cleanup=effect();});}},
    flush(){if(!mounted)return;let limit=40;do{assert.ok(limit--);cursor=0;dirty=false;effects=[];globalThis[KEY]=h;h.tree=CommitteeArchiveDialog(h.props);effects.forEach(effect=>effect());}while(dirty);},
    setOpen(value){h.props.open=value;h.flush();},
    change(label,value){const target=nodes(h.tree).find(node=>node.type==='label' && String(node.children[0])===label);assert.ok(target,`label ${label}`);nodes(target).find(node=>['select','input'].includes(node.type)).attributes.onChange({target:{value}});h.flush();},
    button(label){const all=nodes(h.tree).filter(node=>node.type==='button' && text(node).replace(/\s+/g,' ').trim().startsWith(label));assert.equal(all.length,1,`button ${label}`);return all[0];},
    click(label){const button=h.button(label);assert.ok(!button.attributes.disabled);button.attributes.onClick();h.flush();},
    detail(){return nodes(h.tree).find(node=>node.type===DecisionDetails);},
    dispose(){slots.forEach(slot=>slot?.cleanup?.());mounted=false;globalThis.fetch=oldFetch;delete globalThis[KEY];}
  };h.flush();return h;
}
async function settle(h){for(let i=0;i<35;i++){await Promise.resolve();h.flush();}}
async function open(h){h.setOpen(true);await settle(h);}
async function selectConfiguration(h){h.change('Configuración y repetición',configuration.id);await settle(h);}

test('closed inspector makes zero requests; opening reads catalog only, with explicit historical identity',async()=>{
  const h=fixture();try{assert.equal(h.calls.length,0);await open(h);assert.equal(h.calls.length,1);assert.match(text(h.tree),new RegExp(ARCHIVE_TITLE));assert.match(text(h.tree),/no inicia análisis/);assert.equal(h.detail(),undefined);}finally{h.dispose();}
});
test('selecting a configuration and segment uses exact read-only endpoints, no ECG source or session changes',async()=>{
  const h=fixture();try{await open(h);await selectConfiguration(h);h.click('Registro 116');await settle(h);assert.equal(h.calls.length,3);assert.equal(h.calls[1].url.searchParams.get('configuration'),configuration.id);assert.equal(h.calls[2].url.pathname,`/api/research/committee-archive/decisions/${configuration.id}/${row.id}`);assert.deepEqual(h.detail().attributes.decision,full);}finally{h.dispose();}
});
test('changing a view clears the old detail and requires explicit configuration selection',async()=>{
  const h=fixture();try{await open(h);await selectConfiguration(h);h.click('Registro 116');await settle(h);h.change('Conjunto','B');await settle(h);assert.equal(h.detail(),undefined);assert.equal(h.calls.length,3);const selects=nodes(h.tree).filter(node=>node.type==='select');assert.equal(selects[2].attributes.value,'');assert.match(text(selects[2]),/B · conjunto/);assert.doesNotMatch(text(selects[2]),/A · iguales/);}finally{h.dispose();}
});
test('changing weighting hides incompatible configurations without loading or starting models',async()=>{
  const h=fixture();try{await open(h);h.change('Ponderación','joint');await settle(h);assert.equal(h.calls.length,1);const select=nodes(h.tree).filter(node=>node.type==='select')[2];assert.match(text(select),/B · conjunto/);assert.doesNotMatch(text(select),/A · iguales/);}finally{h.dispose();}
});
test('record, model, outcome and range filters are sent to the backend and clear selection',async()=>{
  const h=fixture();try{await open(h);await selectConfiguration(h);for(const [label,value,key] of [['Registro','116','record'],['Modelo','expert','expert'],['Caso','FN','outcome'],['Desde (s)','15','start'],['Hasta (s)','30','end']]){h.change(label,value);await settle(h);assert.equal(h.calls.at(-1).url.searchParams.get(key),value);assert.equal(h.detail(),undefined);}}finally{h.dispose();}
});
test('late detail after closing the dialog cannot reappear on reopening',async()=>{
  const late=delayed();const h=fixture(url=>url.pathname.endsWith('/catalog')?response(catalog):url.pathname.endsWith('/decisions')?response(page):late.promise);
  try{await open(h);await selectConfiguration(h);h.click('Registro 116');h.setOpen(false);late.resolve(response({decision:full}));await settle(h);assert.equal(h.detail(),undefined);await open(h);assert.equal(h.detail(),undefined);}finally{h.dispose();}
});
test('late response for a hidden segment is discarded after filtering',async()=>{
  const late=delayed();const h=fixture(url=>url.pathname.endsWith('/catalog')?response(catalog):url.pathname.endsWith('/decisions')?response(url.searchParams.has('outcome')?{...page,decisions:[],total:0}:page):late.promise);
  try{await open(h);await selectConfiguration(h);h.click('Registro 116');h.change('Caso','TP');await settle(h);late.resolve(response({decision:full}));await settle(h);assert.equal(h.detail(),undefined);assert.match(text(h.tree),/No hay decisiones/);}finally{h.dispose();}
});
test('unmount aborts pending requests without state updates',async()=>{
  const late=delayed();const h=fixture(()=>late.promise);h.setOpen(true);h.dispose();late.resolve(response(catalog));for(let i=0;i<20;i++)await Promise.resolve();assert.equal(h.writesAfterUnmount,0);assert.equal(h.calls[0].options.signal.aborted,true);
});
test('absent bundle reports unavailable and retry, never synthetic opinions',async()=>{
  const h=fixture(()=>new Response(JSON.stringify({code:'E5B_ARCHIVE_UNAVAILABLE',error:'Archivo local no disponible.'}),{status:503}));
  try{await open(h);assert.match(text(h.tree),/Archivo local no disponible/);h.button('Reintentar archivo');assert.equal(h.detail(),undefined);}finally{h.dispose();}
});
test('exact numerical display and vote/weighted-decision discrepancy do not reclassify',()=>{
  assert.equal(disagreementNote(agreement,'N').startsWith('La mayoría'),true);
  assert.equal(disagreementNote(agreement,'AFIB'),null);assert.equal(disagreementNote({...agreement,status:'tie'},'N'),null);
  assert.equal(archiveInterval(identity),'0–10 s');assert.equal(archiveNumber(null),'No disponible');assert.equal(archiveInterval(null),'Intervalo no disponible');
  assert.equal(AGREEMENT_LABELS.not_estimable,'Acuerdo no estimable');
});
test('detail separates annotation, aggregate, agreement, exact values and E6 pending state',()=>{
  globalThis[KEY]={useRef:()=>({current:null}),useEffect:()=>{}};
  try{const tree=DecisionDetails({decision:full});const display=text(tree);assert.match(display,/Referencia anotada · independiente/);assert.match(display,/Decisión del ensemble/);assert.match(display,/mayoría de votos difiere/);assert.match(display,/Carlos: pendiente/);assert.match(display,/Atribución a la señal: no disponible/);assert.match(display,/no muestra ni reproduce/);assert.match(display,/'?signal_attribution"?: "not_calculated"/);}finally{delete globalThis[KEY];}
});
test('hierarchy exposes leaves, zero effective weight and provenance without adding family votes',()=>{
  const leaf={id:'leaf',label:'Semilla 42',family:'C2',vote:'AFIB',native_score:.7,native_kind:'bounded_score',transformed_score:.8,
    nominal_weight:1/3,effective_weight:0,contribution:0,preparation:'fixture',calibrator:{id:'cal-fixture',adjustment_participants:['108'],slope:-1}};
  const tree=ExpertRows({experts:[{...leaf,id:'family',label:'Familia C2',leaves:[leaf,{...leaf,id:'leaf2'},{...leaf,id:'leaf3'}]}]});
  assert.match(text(tree),/3\s+miembros/);assert.match(text(tree),/Peso cero/);assert.match(text(tree),/orientación invertida/);
  assert.equal(nodes(tree).filter(node=>node.type===ExpertRows).length,1);
  const familyRow=nodes(tree).find(node=>node.type==='tr'&&node.attributes.className==='committee-family-members');
  assert.ok(familyRow,'family disclosure has a separate row');
  const cell=nodes(familyRow).find(node=>node.type==='td');assert.equal(cell.attributes.colSpan,6);
  assert.equal(nodes(cell).filter(node=>node.type===ExpertRows).length,1,'leaves use all columns');
  assert.equal(nodes(tree).filter(node=>node.type==='th'&&nodes(node).some(child=>child.type===ExpertRows)).length,0,'leaves are not confined to the expert-name cell');
});
test('weight justification shows fit metrics and bounded-search evidence separately from evaluation',()=>{
  globalThis[KEY]={useRef:()=>({current:null}),useEffect:()=>{}};
  try {
    const data={...full,weighting:{...full.weighting,method:'joint',individual_adjustment_metrics:{TCN:{macro_f1:.75,FP:8,FN:3}},selection_metric:{macro_f1:.8,FP:5,FN:2},selection_rule:'Rejilla finita; desempates congelados.'}};
    const display=text(DecisionDetails({decision:data}));assert.match(display,/Cómo se determinaron los pesos/);assert.match(display,/no a su bloque de evaluación/);assert.match(display,/0,75/);assert.match(display,/FP: 8/);assert.match(display,/FN 2/);assert.match(display,/desempates congelados/);
  }finally{delete globalThis[KEY];}
});
test('production inspector has no inference, replay, MQTT or source-changing imports',()=>{
  assert.doesNotMatch(productionSource,/useInferenceService|submitWindow|loadOwnModel|startOwnSession|useEcgReplay|useEcgWebSocket|fetchDevelopment|onLoadDemoCase/);
});
