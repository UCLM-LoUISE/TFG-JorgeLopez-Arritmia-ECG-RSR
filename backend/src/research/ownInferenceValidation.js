// Shared service repair; this does not change the frozen v1 Python predictor.
const HASH = /^[a-f0-9]{64}$/;
const BINDING = ['execution_id','window_id','source_ref','signal_epoch_id','clock_id','channel_ref',
  'start_tick','end_tick','window_policy_ref','temporal_policy_ref'];
const finitePair = value => Array.isArray(value) && value.length === 2 && value.every(Number.isFinite);
const invalid = () => Object.assign(new Error('own_worker_output_invalid'), {code:'own_worker_output_invalid',statusCode:502});

function validateOwnOutput(output, model, window) {
  if (!output || typeof output !== 'object' || Array.isArray(output)) throw invalid();
  if (output.status === 'UNAVAILABLE') {
    if (typeof output.reason !== 'string' || !/^[a-z][a-z0-9_]{0,100}$/.test(output.reason) ||
        output.forward_executed !== false || output.predicted_class != null || output.logits != null || output.scores != null) throw invalid();
    if(model.id==='own-nafib-multiscale-v2' && ['model_id','model_version','decision_policy_id','decision_policy_sha256','service_revision']
      .some(key=>output[key]!==({model_id:model.id,model_version:model.version,...model})[key]))throw invalid();
    return output;
  }
  if (output.status !== 'COMPLETED' || !['N','AFIB'].includes(output.predicted_class) ||
      !finitePair(output.logits) || !finitePair(output.scores) || output.scores.some(v=>v<0 || v>1) ||
      Math.abs(output.scores[0]+output.scores[1]-1)>1e-6 ||
      output.model_id !== model.id || output.model_version !== model.version ||
      output.checkpoint_sha256 !== model.hash || output.manifest_sha256 !== model.manifest_sha256 ||
      output.campaign_id !== model.campaign_id || JSON.stringify(output.class_order) !== '["N","AFIB"]' ||
      !HASH.test(output.tensor_sha256 || '') || !/^[a-f0-9]{32}$/.test(output.operation_id || '') ||
      !output.binding || BINDING.some(key=>output.binding[key] !== window[key]) ||
      output.preparation_ref !== model.preparation_ref || output.preparation_sha256 !== model.preparation_sha256 ||
      output.preparation?.tensor_sha256 !== output.tensor_sha256 || output.preparation?.raw_preserved !== true ||
      output.route !== 'web' || output.device !== 'cpu' || output.precision !== 'float32' ||
      output.batch !== 1 || output.threads !== 4 || output.model_state_unchanged !== true || output.clinical_confidence !== false) throw invalid();
  const maximum=Math.max(...output.logits), n=Math.exp(output.logits[0]-maximum), a=Math.exp(output.logits[1]-maximum);
  if (Math.abs(output.scores[1]-a/(n+a))>1e-6) throw invalid();
  if (model.id === 'own-nafib-multiscale-v1') {
    if (output.predicted_class !== (output.logits[1]>output.logits[0] ? 'AFIB' : 'N')) throw invalid();
  } else {
    // The common Python decision implementation owns the threshold comparison.
    // Node checks its certificate and provenance, never applies a second cutoff.
    const decision=output.decision_certificate;
    if (output.decision_policy_id !== model.decision_policy_id || output.decision_policy_sha256 !== model.decision_policy_sha256 ||
        output.service_revision !== model.service_revision || !decision ||
        decision.rule !== 'float64_logit_margin_strict_gt' || decision.tie !== 'N' ||
        decision.predicted_class !== output.predicted_class || !Number.isFinite(decision.margin) || !Number.isFinite(decision.delta) ||
        decision.delta !== model.decision_delta || output.decision_margin !== decision.margin ||
        decision.margin !== output.logits[1]-output.logits[0]) throw invalid();
  }
  return output;
}
module.exports={validateOwnOutput};
