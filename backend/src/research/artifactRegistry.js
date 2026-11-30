const { createHash } = require('node:crypto');
const sha256 = (bytes) => createHash('sha256').update(bytes).digest('hex');
const CONTRACT = 'ecg_signal_inference/1.0.0';
const TEMPORAL_POLICY = 'rhythm_nonoverlap_10s/1.0.0/sha256:00180f34060389cfcbe3243b803bf1de63f49a80626803687960c61deaf4d731';
const FIXTURE_MODEL = Object.freeze({ id: 'fixture-v1', version: '1.0.0',
  hash: sha256('issue142-fixture-v1:mean(X)>=0?FIXTURE_A:FIXTURE_B'),
  label: 'Motor técnico de ejemplo', kind: 'fixture', authorized: true,
  class_order: ['FIXTURE_A', 'FIXTURE_B'], clinical: false, scores: null });
const FCN_MODEL = Object.freeze({ id: 'fcn-wang-seed42', version: 'issue123_fcn_screening_01',
  hash: 'ec14c35675bf5ebd5200d21bdc93820a1e3b1f28b2a557a86f867bdd431cfff5',
  label: 'FCN-Wang · modelo real', kind: 'real', authorized: false,
  state: 'PENDING_SPECIFIC_GO', checkpoint_epoch: 14,
  gates: ['FREEZE_MANIFEST_APPROVAL', 'TEMPORAL_POLICY_APPROVAL', 'SPECIFIC_INFERENCE_GO', 'OFFLINE_WEB_TOLERANCES_AND_IDS'],
  transform_sha256: '57fb8b4f120fe290ddb1f3198dd875ed2960c7d9862780c2d8cb2c2b710fb4d4',
  executed_config_sha256: '860668abf62374acaf857366ee8658decdb2193c390f9841cdb7e61a0de91ef2' });

function canonical(value) {
  if (Array.isArray(value)) return `[${value.map(canonical).join(',')}]`;
  if (value && typeof value === 'object') return `{${Object.keys(value).sort().map(k => `${JSON.stringify(k)}:${canonical(value[k])}`).join(',')}}`;
  if (typeof value === 'number' && !Number.isFinite(value)) throw new TypeError('Nonfinite identity');
  return JSON.stringify(value);
}

// Replaceable engine boundary: an amplitude vector only, no traceability or
// target sidecar. The registry still decides which sources may invoke it.
function predictFixture(X) {
  return X.reduce((sum, value) => sum + value, 0) / X.length >= 0 ? 'FIXTURE_A' : 'FIXTURE_B';
}

// Preparation for C: verifies bytes supplied by a trusted local loader; never
// deserializes tensors, imports torch or opens paths supplied by an HTTP client.
function validateArtifact(manifest, blobs, authority) {
  if (!authority || authority.approved !== true || authority.operation !== 'load_model'
      || !manifest || manifest.approved !== true || manifest.contract_version !== CONTRACT
      || manifest.id !== authority.model_id || manifest.version !== authority.model_version
      || sha256(canonical(manifest)) !== authority.manifest_sha256) throw new Error('model_authorization_required');
  if (manifest.channel !== 'MLII' || manifest.unit !== 'mV' || manifest.fs_hz !== 360
      || canonical(manifest.shape) !== '[1,3600,1]' || canonical(manifest.class_order) !== '["N","AFIB"]'
      || manifest.temporal_policy_ref !== TEMPORAL_POLICY) throw new Error('artifact_profile_mismatch');
  if (!['fixture', 'real'].includes(manifest.kind)) throw new Error('artifact_kind_required');
  if (manifest.kind === 'real' && (manifest.id !== FCN_MODEL.id || manifest.version !== FCN_MODEL.version
      || manifest.hashes?.checkpoint !== FCN_MODEL.hash
      || manifest.hashes?.transform !== FCN_MODEL.transform_sha256
      || manifest.hashes?.executed_config !== FCN_MODEL.executed_config_sha256)) throw new Error('selected_artifact_mismatch');
  for (const name of ['checkpoint', 'transform', 'executed_config']) {
    if (!Buffer.isBuffer(blobs?.[name]) || !/^[a-f0-9]{64}$/.test(manifest.hashes?.[name] || '')
        || sha256(blobs[name]) !== manifest.hashes[name]) throw new Error('artifact_hash_mismatch');
  }
  return Object.freeze({ id: manifest.id, version: manifest.version,
    manifest_sha256: authority.manifest_sha256, checkpoint_sha256: manifest.hashes.checkpoint,
    reload: 'NOT_PERFORMED', inference: 'NOT_PERFORMED' });
}
module.exports = { CONTRACT, TEMPORAL_POLICY, FIXTURE_MODEL, FCN_MODEL, canonical, sha256, validateArtifact, predictFixture };
