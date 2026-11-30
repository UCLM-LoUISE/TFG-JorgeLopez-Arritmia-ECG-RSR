import assert from 'node:assert/strict';
import test from 'node:test';
import { readFile } from 'node:fs/promises';
import { transformSync } from 'rolldown/utils';
import { ARCHIVE_TITLE, AGREEMENT_LABELS, archiveInterval, archiveNumber, archiveInfluence, disagreementNote } from './committeeArchive.js';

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
    const parsed = new URL(url);
    calls.push({url:parsed,options});
    assert.ok(parsed.pathname.startsWith('/api/research/committee-archive/'));
    assert.ok(!options.method || options.method === 'GET', 'inspection makes no mutation requests');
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
test('clicking the selected segment again preserves its detail without another request',async()=>{
  const h=fixture();try{await open(h);await selectConfiguration(h);h.click('Registro 116');await settle(h);const before=h.detail().attributes.decision;h.click('Registro 116');await settle(h);assert.equal(h.detail().attributes.decision,before);assert.equal(h.calls.length,3);}finally{h.dispose();}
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
  try{const tree=DecisionDetails({decision:full});const display=text(tree);assert.match(display,/Referencia anotada · independiente/);assert.match(display,/Decisión ponderada del ensemble/);assert.match(display,/mayoría de votos difiere/);assert.match(display,/Revisión sanitaria pendiente/);assert.match(display,/Carlos no ha revisado/);assert.match(display,/Atribución a la señal no calculada/);assert.match(display,/no validado clínicamente/);assert.match(display,/no muestra ni reproduce/);assert.match(display,/'?signal_attribution"?: "not_calculated"/);}finally{delete globalThis[KEY];}
});
test('hierarchy exposes leaves, zero effective weight and provenance without adding family votes',()=>{
  const leaf={id:'C2_42',label:'C2 · semilla 42',family:'C2',vote:'AFIB',native_score:.7,native_kind:'bounded_score',transformed_score:.8,
    nominal_weight:1/3,effective_weight:0,contribution:0,preparation:'fixture',calibrator:{id:'cal-fixture',adjustment_participants:['108'],slope:-1}};
  const leaves = [leaf, {...leaf, id:'C2_43'}, {...leaf, id:'C2_44'}];
  const tree=ExpertRows({experts:[{...leaf,id:'family:C2',label:'Familia C2',leaves}]});
  assert.match(text(tree), /Familia de CNN 1D multiescala dilatada/);
  const leafTable = ExpertRows({experts: leaves, hierarchy: true});
  for (const seed of [42, 43, 44]) assert.ok(text(leafTable).includes(`CNN 1D multiescala dilatada · semilla ${seed}`));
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
test('retrying a failed archive read loads the catalog once and only sends read requests', async () => {
  assert.doesNotMatch(productionSource,/useInferenceService|submitWindow|loadOwnModel|startOwnSession|useEcgReplay|useEcgWebSocket|fetchDevelopment|onLoadDemoCase/);
  const h = fixture((_url, _options, attempt) => attempt === 1
    ? new Response('{}', { status: 503 })
    : response(catalog));
  try {
    await open(h);
    h.click('Reintentar archivo');
    await settle(h);
    assert.match(text(h.tree), /A · iguales/);
    assert.equal(h.detail(), undefined);
    assert.deepEqual(h.calls.map(({ url, options }) => [options.method ?? 'GET', url.pathname]), [
      ['GET', '/api/research/committee-archive/catalog'],
      ['GET', '/api/research/committee-archive/catalog'],
    ]);
  } finally {
    h.dispose();
  }
});
const expert = (id, weight, score = .6) => ({id,label:id,family:'fixture',status:'available',effective_weight:weight,nominal_weight:weight,transformed_score:score,native_score:score,native_kind:'afib_score',vote:'AFIB',contribution:weight*score});
const renderDetail = decision => {
  globalThis[KEY]={useRef:()=>({current:null}),useEffect:()=>{}};
  try{return DecisionDetails({decision});}finally{delete globalThis[KEY];}
};
test('inventory counts all archived predictions but only positive weights have effective influence',()=>{
  const experts=Array.from({length:13},(_,i)=>expert(`fixture-${i}`,i===4?1:0));
  assert.deepEqual(archiveInfluence(experts),{total:13,available:13,positive:1,availablePositive:1,zero:12,families:0,individuals:13,leaves:null});
  const changed=experts.map((item,i)=>({...item,effective_weight:i<3?1/3:0}));
  assert.equal(archiveInfluence(changed).positive,3);
});
test('hierarchical counts distinguish blocks and leaves without counting atomic V3 checkpoints as extra votes',()=>{
  const family={...expert('family:C2',1),leaves:[1,2,3].map(i=>expert(`C2_${i}`,1/3))};
  const zeroFamily={...expert('family:C1',0),leaves:[1,2,3].map(i=>expert(`C1_${i}`,0))};
  const counts=archiveInfluence([family,zeroFamily,expert('TCN',0)]);
  assert.equal(counts.total,3);assert.equal(counts.families,2);assert.equal(counts.individuals,1);assert.equal(counts.positive,1);
  assert.deepEqual(counts.leaves,{total:7,available:7,positive:3,availablePositive:3,zero:4});
  assert.equal(archiveInfluence([{...expert('V3',1),checkpoint_sha256s:['a','b','c']}]).total,1);
  assert.equal(archiveInfluence([{...expert('V3',1),checkpoint_sha256s:['a','b','c']}]).leaves,null);
});
test('single-positive-weight display keeps zero-weight opinions and explains their selection without claiming uselessness',()=>{
  const experts=Array.from({length:13},(_,i)=>expert(`fixture-${i}`,i===4?1:0));
  const decision={...full,experts,weighting:{...full.weighting,method:'joint'}};
  const display=text(renderDetail(decision)).replace(/\s+/g,' ');
  assert.match(display,/13 modelos evaluados/);assert.match(display,/13 de 13 disponibles/);assert.match(display,/1 modelo con peso positivo/);
  assert.match(display,/12 con peso cero/);assert.match(display,/Solo un modelo/);assert.match(display,/regla de rendimiento conjunto/);assert.match(display,/No demuestran que esos modelos carezcan de utilidad/);
  const table=ExpertRows({experts});assert.equal(nodes(table).filter(node=>node.type==='tbody').length,13);
  assert.match(text(table),/Solo descriptivo/);assert.match(text(table),/Peso cero · sin influencia en la suma/);
});
test('unavailable expert remains in configured and positive-weight counts without fabricating an aggregate or a vote',()=>{
  const missing={...expert('missing',.5),status:'unavailable',vote:null,transformed_score:null,native_score:null,contribution:null};
  const experts=[expert('present',.5),missing],counts=archiveInfluence(experts);
  assert.deepEqual(counts,{total:2,available:1,positive:2,availablePositive:1,zero:0,families:0,individuals:2,leaves:null});
  const decision={...full,experts,result:{...full.result,status:'unavailable',score:null,decision:null,missing:['missing']},agreement:{status:'not_estimable',counts:{N:0,AFIB:1,unavailable:1},weight_mass:{N:0,AFIB:.5}}};
  const display=text(renderDetail(decision)).replace(/\s+/g,' ');
  assert.match(display,/1 modelo evaluado/);assert.match(display,/1 de 2 disponibles/);assert.match(display,/2 modelos con peso positivo/);
  assert.match(display,/No se reconstruye una decisión/);assert.match(display,/Decisión no disponible/);assert.match(display,/Acuerdo no estimable/);assert.match(display,/No se redistribuyen sus pesos/);
});
test('extremely small nonzero scores, weights and contributions remain visible and retain full precision',()=>{
  for(const value of [1e-12,-1e-12,Number.MIN_VALUE])assert.notEqual(archiveNumber(value),'0');
  assert.equal(archiveNumber(0),'0');assert.equal(archiveNumber(-0),'0');assert.match(archiveNumber(1e-12),/E-12/);
  const tiny=expert('tiny',1e-12,.75);assert.equal(archiveInfluence([tiny]).positive,1);
  const tree=ExpertRows({experts:[tiny]});assert.match(text(tree),/E-12/);assert.match(text(tree),/E-13/);assert.doesNotMatch(text(tree),/Peso cero/);
  assert.ok(nodes(tree).some(node=>node.type==='td'&&node.attributes.title==='1e-12'));
  assert.match(text(renderDetail({...full,experts:[tiny]})),/"effective_weight": 1e-12/);
});
test('all agreement categories preserve archived descriptions, vote mass and weighted result independently',()=>{
  for(const [status,label] of Object.entries(AGREEMENT_LABELS)){
    const data={...full,experts:[expert('example',1)],agreement:{...full.agreement,status}};
    const display=text(renderDetail(data));assert.match(display,new RegExp(label));assert.match(display,/Acuerdo descriptivo/);assert.match(display,/Votos sin ponderar/);assert.match(display,/Masa ponderada por voto/);
    assert.equal(data.result.decision,'N');assert.equal(data.agreement.counts.AFIB,2,'presentation does not reclassify or replace archived votes');
  }
});
