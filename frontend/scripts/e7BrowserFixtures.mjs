// Isolated E7 UI fixtures. Responses are fabricated, never trained inference.
// Signals/references are synthetic unless E7_ARCHIVED_SAMPLES explicitly supplies
// the already authorized local archive. No physical acquisition or MQTT.
import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import {createRequire} from 'node:module';
import {eligibleTemporalWindows, contextProfile} from '../src/lib/v3TemporalPolicy.js';
import contextContract from '../../shared/v3ContextProfiles.json' with {type:'json'};
import {validateOwnV3Response} from '../src/lib/ownV3Contract.js';
const require=createRequire(import.meta.url);
const {WebSocketServer}=require('../../backend/node_modules/ws');
const fixture=require('../../backend/test/fixtures/expertCriterionFixture.js');
const {inspectSourceReadiness}=require('../../backend/src/research/expertSourceAdmission.js');
export async function createE7Fixture(root){
const archived=process.env.E7_ARCHIVED_SAMPLES?JSON.parse(fs.readFileSync(process.env.E7_ARCHIVED_SAMPLES,'utf8')):null;
const requests=[],behavior={holdStart:false,holdWindow:false,holdStop:false,failStop:false,committeeDisagreement:false},held={start:[],window:[],stop:[]};
const policy={...fixture.policy(),context_seconds:10,stride_seconds:10};
let session=null,number=0;
const sessions=new Map();
const v3={id:'own-nafib-c1-mean3-v3',label:'CNN 1D multiescala · ensemble v3',kind:'own_experimental',version:'UI-STATE-FIXTURE',hash:'e'.repeat(64),manifest_sha256:'f'.repeat(64),ensemble_sha256:'e'.repeat(64),preparation_sha256:'1'.repeat(64),decision_policy_id:'UI-STATE-FIXTURE',decision_policy_sha256:'2'.repeat(64),service_revision:'own-nafib-service/3.0.0',authorized:true,loaded:true,available:true,load_allowed:true,preparation_state:'READY',session:null,state:'SESSION_REQUIRED'};
Object.assign(v3,{preparation_ref:'fabricated-preparation-v3',decision_tau:0.21533401574318606,members:[42,43,44].map((seed,i)=>({configuration:'C1',seed,epoch:[6,5,13][i],checkpoint_sha256:String(i+1).repeat(64)}))});
v3.context_profiles=contextContract.policies.map(p=>({...p,adapter_revision:contextContract.adapter_revision,
 profile_preparation_ref:'ARTIFICIAL-E7-context-'+p.context_seconds,
 profile_preparation_sha256:String(p.context_seconds===10?1:p.context_seconds===7?7:5).repeat(64),
 profile_representation_ref:`own_sequence/derived360Hz/${p.context_seconds*360}/float32`}));
v3.context_profile_sources=Object.fromEntries(['live','capture_replay','annotated_reference'].map(type=>[type,v3.context_profiles.map(p=>p.ref)]));
v3.temporal_runtime_revision='ARTIFICIAL-E7-context-runtime';
v3.temporal_runtime_sha256='3'.repeat(64);
const identity=Object.fromEntries(['decision_policy_id','decision_policy_sha256','service_revision','preparation_sha256','manifest_sha256','ensemble_sha256'].map(k=>[k,v3[k]]));
const windowBinding=w=>Object.fromEntries(['window_id','execution_id','source_ref','signal_epoch_id','clock_id','channel_ref','start_tick','end_tick','window_policy_ref','temporal_policy_ref'].map(k=>[k,w[k]]));
let v3Session=null,v3Number=0;
function v3Output(request) {
  const w = request.window, vote = w.identity?.record_id === '100' ? 'N' : 'AFIB', score=vote==='N'?0.1:0.3, scores = [1-score, score], profile=contextProfile(v3,w.temporal_policy_ref), binding = {...windowBinding(w),...profile};
  const proof = { status: 'COMPLETED', model_id: v3.id, model_version: v3.version, ...identity,
    campaign_id: 'own-nafib-v3-local-20261030', session_id: request.session_id, request_id: 'e'.repeat(32),
    operation_id: 'f'.repeat(32), tensor_sha256: '0'.repeat(64), binding,
    ...profile,tensor_shape:[1,profile.context_seconds*360,1],
    preparation_ref: profile.profile_preparation_ref, preparation: { raw_preserved: true, tensor_sha256: '0'.repeat(64),
      preparation_sha256:profile.profile_preparation_sha256,output_shape:[profile.context_seconds*360,1],start_tick:w.start_tick,end_tick:w.end_tick },
    members: v3.members.map(member => ({ ...member, tensor_sha256: '0'.repeat(64),
      logits: scores.map(Math.log), scores })),
    scores, ensemble_score: score, scores_kind: 'complement_and_mean_of_member_AFIB_softmax', predicted_class: vote,
    decision_certificate: { rule: 'math_fsum_cpu_afib_scores_mean3_strict_gt', member_seeds: [42, 43, 44],
      score, tau: v3.decision_tau, tie: 'N', predicted_class: vote },
    member_forwards: 3, route: 'web', class_order: ['N', 'AFIB'], device: 'cpu', precision: 'float32', batch: 1, threads: 4,
    model_state_unchanged: true, clinical_confidence: false };
  return { request_id: request.request_id, generation: request.generation, model_id: v3.id, model_version: v3.version,
    model_hash: v3.hash, session_id: request.session_id, ...identity, ...profile, binding,
    result: { contract_version: w.contract_version, result_id: `result-${request.session_id}-${w.window_id}`,
      execution_id: w.execution_id, window_ref: w.window_id, source_ref: w.source_ref, signal_epoch_id: w.signal_epoch_id,
      clock_id: w.clock_id, channel_ref: w.channel_ref, interval: { start_tick: w.start_tick, end_tick: w.end_tick, ticks_per_second: w.timebase.ticks_per_second },
      decision_time: w.decision_time, model_ref: `${v3.id}/${v3.version}/sha256:${v3.hash}`,
      status: 'available', reason_code: null, technical_label: null, result_kind: 'model', predicted_class: vote, scores,
      session_id: request.session_id, ...identity, ...profile, preparation_ref: profile.profile_preparation_ref,
      representation_ref: profile.profile_representation_ref, clinical_confidence: false,
      detail_code: 'own_v3_experimental_inference', execution_evidence: proof } };
}

const canonical=JSON.parse(fs.readFileSync(path.join(root,'backend/src/research/mitbihCatalog.json'),'utf8'));
const catalog={...canonical,inference_authorized:false,records:canonical.records.map(r=>({...r,authorized:['100','201','210'].includes(r.record_id),annotations_authorized:['100','201','210'].includes(r.record_id),source_present:true,inference_authorized:false,
 scope:['100','201','210'].includes(r.record_id)?{start_tick:archived?.records?.[r.record_id]?.start_tick??0,end_tick:archived?.records?.[r.record_id]?.end_tick??r.samples_per_channel,channels:archived?[0]:[0,1],amplitudes:true}:null,expires_at:'2099-01-01T00:00:00Z'}))};
function sendResponse(res,data,status=200){if(res.destroyed)return false;res.writeHead(status,{'Content-Type':'application/json'});res.end(JSON.stringify(data));return true;}
const hold=(kind,res,data,item)=>{held[kind].push({res,data,item});item.held=kind;};
function expertOutput(body,id){
 // UI-only counterexample: keep the V3 block AFIB while the other fabricated
 // votes yield committee N. No policy weights or production code are changed.
 const w=body.window,votes=behavior.committeeDisagreement?['AFIB','N','N','N']:w.identity.record_id==='100'?['N','N','N','N']:['AFIB','AFIB','N','AFIB'];
 const o=fixture.output(w,id,policy,votes),binding=windowBinding(w);
 const result={result_id:body.request_id,session_id:id,policy_id:policy.id,policy_sha256:policy.sha256,binding,
  interval:{start_tick:w.start_tick,end_tick:w.end_tick,ticks_per_second:360},status:o.result.status,decision:o.result.predicted_class,
  experts:o.experts,vote_mass:{N:o.result.n_mass,AFIB:o.result.afib_mass},agreement:o.opinions,disagreement:o.disagreement,rule:policy.rule,
  explanation:{signal_attribution:'not_calculated',expert_review:'pending'},execution:{kind:'real',receipt_ref:'ARTIFICIAL-E7-UI-NO-INFERENCE',checkpoint_forwards:0},timings:{total_ms:0}};
 return {request_id:body.request_id,generation:body.generation,session_id:id,binding,result};
}
const api=http.createServer(async(req,res)=>{res.setHeader('Access-Control-Allow-Origin','*');res.setHeader('Access-Control-Allow-Headers','Content-Type');res.setHeader('Access-Control-Allow-Methods','GET,POST,DELETE,OPTIONS');
 if(req.method==='OPTIONS'){res.writeHead(204);res.end();return;}let body='';for await(const chunk of req)body+=chunk;body=body?JSON.parse(body):{};
 const item={method:req.method,url:req.url,body};requests.push(item);res.once('close',()=>{item.responseClosed=true;item.responseEnded=res.writableEnded;});
 const send=(data,status=200)=>sendResponse(res,data,status);
 if(req.url==='/api/captures')return send({subjects:[],active_capture:null});
 if(req.url==='/api/inference/capabilities')return send({contract_version:'ecg_signal_inference/1.0.0',service_version:'issue142/1.0.0',status:'operational',default_model_id:v3.id,models:[v3]});
 if(req.url==='/api/inference/equivalence/status')return send({activated:false,descriptor:null,campaign:{status:'NOT_PREPARED'},sources:[]});
 if(req.url==='/api/inference/demo/capabilities')return send({available:false,activated:false});
 if(req.url==='/api/inference/session/start'){
  v3Session={session_id:String(++v3Number).padStart(32,'0'),status:'ACTIVE',scope:{...body.scope,max_windows:body.scope.temporal_policy_ref?eligibleTemporalWindows(body.scope).count:Math.ceil((body.scope.end_tick-body.scope.start_tick)/body.scope.ticks_per_second/10),expires_at_unix_ms:Date.now()+86400000,purpose:'manual_demo'},member_forwards:0};v3.session=v3Session;
  item.created_session_id=v3Session.session_id;const data={model:v3,session:v3Session};return behavior.holdStart?hold('start',res,data,item):send(data);
 }
 if(req.url==='/api/inference/session/stop'){if(v3Session?.session_id===body.session_id)v3Session.status='STOPPED';item.stopped_session_id=body.session_id;const data={session:{session_id:body.session_id,status:'STOPPED'}};return behavior.holdStop?hold('stop',res,data,item):send(data);}
 if(req.url==='/api/inference/windows'){const data=v3Output(body);item.fixtureResponseValid=validateOwnV3Response(data,body,v3);return behavior.holdWindow?hold('window',res,data,item):send(data);}
 if(req.url==='/api/research/expert-criterion/source-readiness')return send(inspectSourceReadiness(body.source));
 if(req.url==='/api/research/expert-criterion/prepare')return send({state:'READY',policy});
 if(req.url==='/api/research/expert-criterion/capabilities')return send({state:'READY',policy,session});
 if(req.url==='/api/research/expert-criterion/sessions'&&req.method==='POST'){
  session={session_id:'ARTIFICIAL-E7-'+(++number),status:'ACTIVE',scope:body.scope};sessions.set(session.session_id,session);item.created_session_id=session.session_id;
  const data={state:'ACTIVE',session,policy};return behavior.holdStart?hold('start',res,data,item):send(data);
 }
 if(req.url.endsWith('/windows')){const data=expertOutput(body,decodeURIComponent(req.url.split('/').at(-2)));return behavior.holdWindow?hold('window',res,data,item):send(data);}
 if(req.url.endsWith('/eof'))return send({session:{session_id:session.session_id,status:'COMPLETED'}});
 if(req.method==='DELETE'&&req.url.includes('/expert-criterion/sessions/')){
  const id=decodeURIComponent(req.url.split('/').at(-1));item.stopped_session_id=id;
  if(behavior.failStop)return send({code:'ARTIFICIAL_STOP_FAILURE'},503);
  if(sessions.has(id))sessions.get(id).status='STOPPED';const data={session:{session_id:id,status:'STOPPED'}};return behavior.holdStop?hold('stop',res,data,item):send(data);
 }
 if(req.url==='/api/replay/library/catalog')return send(catalog);
 if(req.url==='/api/replay/library/page'){
  const r=catalog.records.find(r=>r.record_id===body.record_id),start=body.start_tick,end=start+body.count,source=`mitbih_original/1.0.0/${r.record_id}`,channel=r.channels[body.channel];
  return send({kind:'library_page',artificial:false,inference_authorized:false,start_tick:start,end_tick:end,scope:r.scope,source_end_tick:r.samples_per_channel,expires_at:r.expires_at,end_of_page:true,end_of_scope:end===r.scope.end_tick,end_of_source:end===r.samples_per_channel,
   signal:{identity:{source_type:'annotated_reference',source_id:source,record_id:r.record_id,group_id:r.group_id},signal_epoch_id:source+'/epoch/0',split:r.split,channel:{...channel,channel_id:channel.name,lead:channel.name},nominal_sampling_rate_hz:360,representation:'raw',
    timebase:{clock_id:source+'/clock/source-index',timestamp_origin:'uniform_source_reconstructed',ticks_per_second:360,uniform_period_ticks:1,resolution_ticks:1,grid_origin_tick:0},
    samples:{values:Array.from({length:body.count},(_,i)=>{const tick=start+i;if(archived){const signal=archived.records[r.record_id];if(!signal||tick<signal.start_tick||tick>=signal.end_tick)throw Error('Archived scope exceeded');return signal.values[tick-signal.start_tick];}return 0.7*Math.exp(-(((tick%288-80)/9)**2))-0.12*Math.sin(tick/33);}),time_ticks:Array.from({length:body.count},(_,i)=>start+i),source_indices:Array.from({length:body.count},(_,i)=>start+i)}},annotations:body.annotations?(archived?archived.records[r.record_id].annotations.map(x=>({...x,start_tick:Math.max(start,x.start_tick),end_tick:Math.min(end,x.end_tick)})).filter(x=>x.end_tick>x.start_tick):[{start_tick:start,end_tick:end,label:r.record_id==='100'?'(N':'(AFIB'}]):null});
 }
 send({code:'ARTIFICIAL_UNAVAILABLE',error:'No route in isolated E7 fixture'},503);
});
const wsServer=new WebSocketServer({server:api});let socketConnections=0;wsServer.on('connection',()=>socketConnections++);
await new Promise(done=>api.listen(0,'127.0.0.1',done));
return {archived,url:'http://127.0.0.1:'+api.address().port,requests,behavior,held,
 counts:()=>({sockets:socketConnections,openSockets:wsServer.clients.size,starts:requests.filter(r=>r.created_session_id).length,stops:requests.filter(r=>r.stopped_session_id).length,windows:requests.filter(r=>r.url.endsWith('/windows')).length}),
 release:kind=>{for(const x of held[kind].splice(0))x.item.deliveredOnRelease=sendResponse(x.res,x.data);},
 archivedBatch:batch=>{for(const c of wsServer.clients)c.send(JSON.stringify({...batch,received_at:new Date().toISOString()}));},
 live:(start=0,count=4001)=>{for(const c of wsServer.clients)c.send(JSON.stringify({type:'ecg_batch',device_id:'ARTIFICIAL-E7',session_id:'ARTIFICIAL-FC',device_session_id:'ARTIFICIAL-FC',firmware_build_id:'test-fw',source:'A0',unit:'ADC_count',acquisition_sampling_rate_hz:200,received_at:new Date().toISOString(),samples:Array.from({length:count},(_,j)=>{const i=start+j;return{sample_index:i,time_ms:i*5,value:500+200*Math.exp(-(((i%160-60)/4)**2))};})}));},
 disconnect:()=>{for(const c of wsServer.clients)c.close();},
 close:async()=>{for(const c of wsServer.clients)c.terminate();wsServer.close();api.closeAllConnections();await new Promise(done=>api.close(done));}};
}
