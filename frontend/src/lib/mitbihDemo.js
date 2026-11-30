/** Original-clock, bounded window builder. Seek discards partial support; no
 * virtual prefix, resampling or visual-filter input. References never enter X. */
import { temporalPolicy, eligibleTemporalWindows, V3_DEFAULT_TEMPORAL_REF } from './v3TemporalPolicy.js';
export function createDemoWindows(onWindow, { temporalPolicyRef = V3_DEFAULT_TEMPORAL_REF } = {}) {
  let values=[], start=null, next=0, generation=0, temporalRef=temporalPolicyRef;
  const stride = () => temporalPolicy(temporalRef).stride_seconds * 360;
  const duration = () => temporalPolicy(temporalRef).context_seconds * 360;
  const alignedStart = tick => eligibleTemporalWindows({ start_tick: tick, end_tick: tick,
    ticks_per_second: 360, grid_origin_tick: 0, temporal_policy_ref: temporalRef }).first_start_tick;
  if (!temporalPolicy(temporalRef)) throw new TypeError('Unsupported temporal policy');
  return {
    reset(tick=0) { values=[]; start=null; next=alignedStart(tick); generation++; },
    setTemporalPolicy(ref, tick=0) {
      if (!temporalPolicy(ref)) throw new TypeError('Unsupported temporal policy');
      if (ref===temporalRef) return false;
      temporalRef=ref; generation++;
      const aligned=alignedStart(tick);
      if (start!==null && aligned>=start && aligned<=start+values.length) {
        values=values.slice(aligned-start); start=values.length?aligned:null;
      } else { values=[]; start=null; }
      next=aligned; return true;
    },
    feed(signal,first,end,referenceFor) {
      const s=signal.samples;
      for(let tick=first;tick<end;tick++) {
        if(tick<next)continue;
        if(start===null) { if((tick+duration())%stride()!==0){next=alignedStart(tick);continue;}start=tick; }
        const i=tick-s.time_ticks[0];
        if(s.time_ticks[i]!==tick || s.source_indices[i]!==tick || tick!==start+values.length) {
          values=[];start=null;next=alignedStart(tick+1);continue;
        }
        values.push(s.values[i]);
        if(values.length===duration()) {
          const reference=referenceFor(start,start+duration());
          const compatible=signal.channel.name==='MLII' && signal.channel.unit==='mV' && signal.timebase.grid_origin_tick===0 && signal.timebase.ticks_per_second===360;
          const valid=compatible && values.every(v=>typeof v==='number'&&Number.isFinite(v)) && values.some(v=>v!==values[0]);
          onWindow({record_id:signal.identity.record_id,channel:signal.channel.index,start_tick:start,end_tick:start+duration(),generation,
            temporal_policy_ref:temporalRef, X:valid?values.slice():null,reference,eligible:valid,
            reason:!compatible?'Derivación incompatible':!valid?'Datos incompletos o no válidos':null}, signal);
          next=start+stride();values=values.slice(stride());start=values.length?next:null;
        }
      }
    },
    retained:()=>values.length
  };
}

// Reference eligibility is only an evaluation rule, never an execution gate.
export function demoComparison(result, reference) {
  if (!reference?.eligible || !['N','AFIB'].includes(reference.label)) return 'Sin comparación binaria';
  return result.predicted_class === reference.label ? 'Coincidencia' : 'Discrepancia';
}

export function createDemoController({call,onChange=()=>{},executionId=null}) {
  let active=false,status='GO pendiente · el modelo no se ha ejecutado',generation=0,busy=false,queue=[],rows=[],abort=null,caps=null;
  // The campaign admits at most 60 completed windows across activations.
  // Keep their identities independently of the visible session's rows.
  const completedWindows = new Set();
  const emit=()=>onChange({active,status,busy,queued:queue.length,rows:[...rows],capabilities:caps});
  const publish=row=>{rows=[...rows.filter(r=>r.key!==row.key),row].slice(-60);emit();};
  const key=w=>`${w.record_id}:${w.channel}:${w.start_tick}`;
  async function refresh(){try{caps=await call('/capabilities');if(!caps.available)status=`Modelo no ejecutado · ${caps.reason}`;}catch{caps=null;status='Servicio de clasificación no disponible';}emit();}
  async function activate(){
    if(active||busy)return;executionId ||= globalThis.crypto.randomUUID();const token=generation;busy=true;rows=[];status='Preparando FCN en CPU…';emit();
    const controller=new AbortController();abort=controller;
    try{await call('/activate',{signal:controller.signal,method:'POST',body:'{}'});if(token!==generation)return;active=true;status='Activado · esperando ventana completa de 10 s';}
    catch(e){if(token===generation){active=false;status=e.message;}}
    finally{if(token===generation){busy=false;abort=null;emit();}}
  }
  async function drain(){
    if(!active||busy||!queue.length)return;
    const w=queue.shift(),token=generation;busy=true;abort=new AbortController();status='Clasificando ventana en CPU…';emit();
    // Explicit projection: no reference, annotations, expected or synthetic labels.
    const request={record_id:w.record_id,channel:w.channel,start_tick:w.start_tick,end_tick:w.end_tick,generation:token,execution_id:executionId,X:w.X};
    try{
      const result=await call('/windows',{method:'POST',body:JSON.stringify(request),signal:abort.signal});
      if(token!==generation)return;
      const binding={...request};delete binding.X;
      if(result.artificial!==false || result.status!=='COMPLETED' || !['N','AFIB'].includes(result.predicted_class) ||
         JSON.stringify(result.binding)!==JSON.stringify(binding))throw Error('Identidad de resultado incorrecta');
      completedWindows.add(key(w));
      publish({...w,X:undefined,key:key(w),result,status:'completed'});
      status=`${result.consumed}/${result.max_forwards} operaciones consumidas`;
    }catch(e){if(token===generation){active=false;status=`Clasificación detenida: ${e.message}`;publish({...w,X:undefined,key:key(w),status:'unavailable',reason:e.message});
      for(const waiting of queue)publish({...waiting,X:undefined,key:key(waiting),status:'unavailable',reason:'Campaña detenida'});queue=[];}}
    finally{if(token===generation){busy=false;abort=null;emit();void drain();}}
  }
  function cancel() {
    const had=active||busy;generation++;active=false;busy=false;queue=[];abort?.abort();abort=null;
    status=caps?.available?'Clasificación desactivada':'Modelo no ejecutado · GO pendiente';
    if(had)void call('/deactivate',{method:'POST',body:'{}'}).catch(()=>{});emit();
  }
  return {refresh,activate,cancel,
    resetSource(){rows=[];cancel();},
    window(w){
      if(!active)return;
      if(completedWindows.has(key(w))){status='Ventana ya evaluada en esta campaña';emit();return;}
      if(!w.eligible){publish({...w,X:undefined,key:key(w),status:'unavailable'});return;}
      if(queue.length>=2){publish({...w,X:undefined,key:key(w),status:'unavailable',reason:'Atraso: cola limitada a dos ventanas'});return;}
      queue.push(w);void drain();
    },
    getState:()=>({active,status,busy,queued:queue.length,rows:[...rows],capabilities:caps})
  };
}
