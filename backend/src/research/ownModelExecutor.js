// New prospective campaign. No FCN/C142 authority, paths, or budget are reused.
const fs = require('node:fs');
const path = require('node:path');
const { spawn } = require('node:child_process');
const { sha256 } = require('./artifactRegistry');
const ID = 'own-nafib-multiscale-v1', VERSION = '20261030-v1';
const CAMPAIGN = 'own-nafib-20261030-v1';
const DEFAULT_MANIFEST = 'ml/models/rhythm_v1/own_nafib_20261030_v1/selected.json';
const PROTOCOL = 'ml/configs/rhythm_v1/own_nafib_20261030_v1.json';
const HASH = /^[a-f0-9]{64}$/;
const failure = code => Object.assign(new Error(code), {code, statusCode:403});

function safeFile(root, relative, maxBytes) {
  if (typeof relative !== 'string' || !relative || relative.includes('\0')) throw failure('own_artifact_path');
  const base = fs.realpathSync(root), filename = path.resolve(base, relative);
  if (!filename.startsWith(base + path.sep)) throw failure('own_artifact_path');
  let cursor = base;
  for (const part of path.relative(base, filename).split(path.sep)) {
    cursor = path.join(cursor, part);
    if (fs.lstatSync(cursor).isSymbolicLink()) throw failure('own_artifact_symlink');
  }
  const stat = fs.statSync(filename);
  if (!stat.isFile() || stat.size > maxBytes) throw failure('own_artifact_size');
  return fs.readFileSync(filename);
}

function selectedArtifact(root, manifestPath = DEFAULT_MANIFEST) {
  if (fs.existsSync(path.join(root,'ml/reports/rhythm_v1/own_nafib_20261030_v1/STOP'))) throw failure('own_campaign_stopped');
  const bytes = safeFile(root, manifestPath, 65536), manifest = JSON.parse(bytes);
  if (manifest.schema !== 'own_nafib_selected/1.0.0' || manifest.campaign_id !== CAMPAIGN ||
      manifest.model_id !== ID || manifest.model_version !== VERSION || !['C1','C2'].includes(manifest.configuration) ||
      manifest.seed !== 42 || !Number.isSafeInteger(manifest.checkpoint_epoch) || manifest.checkpoint_epoch < 1 ||
      manifest.authorized !== true || manifest.experimental !== true || manifest.clinical_validated !== false ||
      manifest.scientific_freeze !== 'FREEZE_BLOCKED' || manifest.academic_D02 !== 'PENDING_ACADEMIC_SCOPE_RESOLUTION' ||
      manifest.test_executed !== false || manifest.device_efficacy !== 'NOT_EVALUABLE' ||
      JSON.stringify(manifest.source_profiles) !== '["mitbih_mlii","device_adc"]' ||
      !HASH.test(manifest.protocol_sha256 || '') || !HASH.test(manifest.checkpoint_sha256 || '') ||
      typeof manifest.preparation?.version !== 'string' || !HASH.test(manifest.preparation?.sha256 || '') ||
      manifest.checkpoint_path !== `ml/models/rhythm_v1/own_nafib_20261030_v1/${manifest.configuration}_seed42/checkpoint.pt` ||
      !manifest.implementation || !['ml/src/rhythm/own_model.py', 'ml/src/rhythm/own_preparation.py', 'ml/src/rhythm/own_worker.py']
        .every(filename => HASH.test(manifest.implementation[filename] || ''))) throw failure('own_manifest_invalid');
  for (const [filename, digest] of Object.entries(manifest.implementation)) {
    if (!HASH.test(digest) || sha256(safeFile(root, filename, 2 * 1024 * 1024)) !== digest) throw failure('own_implementation_changed');
  }
  if (manifest.protocol_path !== PROTOCOL) throw failure('own_protocol_identity');
  const protocolBytes = safeFile(root, PROTOCOL, 2 * 1024 * 1024);
  if (sha256(protocolBytes) !== manifest.protocol_sha256) throw failure('own_protocol_changed');
  let protocol;
  try { protocol = JSON.parse(protocolBytes); } catch { throw failure('own_protocol_changed'); }
  if (protocol.schema !== 'own_nafib_campaign/1.0.0' ||
      protocol.campaign_id !== CAMPAIGN || protocol.model_id !== ID || protocol.model_version !== VERSION ||
      protocol.data?.test_access !== false || JSON.stringify(protocol.data?.partitions) !== '["train","validation"]' ||
      protocol.selection?.representative_seed !== 42 || protocol.budget?.max_fits !== 11 ||
      protocol.preparation?.name !== manifest.preparation.version) throw failure('own_protocol_changed');
  if (sha256(safeFile(root, manifest.checkpoint_path, 32 * 1024 * 1024)) !== manifest.checkpoint_sha256) throw failure('own_checkpoint_changed');
  return {manifest, manifestHash:sha256(bytes), manifestPath};
}

// Version-specific artifact validation stays outside this shared process transport.
// The default continues to execute the exact frozen v1 worker and weights.
function createOwnModelExecutor({repoRoot, isolated = false, manifestPath = process.env.OWN_NAFIB_MANIFEST || DEFAULT_MANIFEST, spawnWorker = spawn,
  profile = {id:ID,version:VERSION,campaign:CAMPAIGN,label:'Modelo propio N/AFIB v1 · experimental',
    workerModule:'rhythm.own_worker',readArtifact:selectedArtifact}} = {}) {
  let child = null, pending = null, loadedHash = null, output = '';
  const state = () => {
    try { if (isolated) throw failure('own_isolated_fixture_only'); return profile.readArtifact(repoRoot, manifestPath); }
    catch (error) { return {error:error.code || 'own_artifact_unavailable'}; }
  };
  function capabilities() {
    const selection = state(), m = selection.manifest;
    return { id:profile.id, version:profile.version, kind:'own_experimental', label:profile.label,
      hash:m?.checkpoint_sha256 || sha256('own-nafib:no-selected-artifact'), authorized:Boolean(m),
      loaded:Boolean(child && loadedHash === selection.manifestHash), available:Boolean(m && child && loadedHash === selection.manifestHash),
      state:m ? loadedHash === selection.manifestHash ? 'LOADED' : 'EXPLICIT_LOAD_REQUIRED' : selection.error,
      class_order:['N','AFIB'], preparation_ref:m?.preparation?.version || null, preparation_sha256:m?.preparation?.sha256 || null,
      manifest_sha256:selection.manifestHash || null, campaign_id:profile.campaign, clinical:false,
      ...(profile.serviceRevision ? {service_revision:profile.serviceRevision,
        decision_policy_id:m?.decision_policy?.id || null,decision_policy_sha256:m?.decision_policy?.sha256 || null,
        decision_delta:selection.policy?.delta ?? null} : {}),
      device_efficacy:'NOT_EVALUABLE', source_profiles:m?.source_profiles || [] };
  }
  function close() {
    const current = pending; pending = null;
    current?.finish(failure('own_worker_closed'));
    child?.kill('SIGKILL'); child = null; loadedHash = null; output = '';
  }
  function rpc(message, signal) {
    if (signal?.aborted) return Promise.reject(failure('own_cancelled'));
    if (pending) return Promise.reject(failure('own_busy'));
    return new Promise((resolve, reject) => {
      const rpcChild = child;
      const closeCurrent = () => {if(child === rpcChild && pending === token)close();};
      const timer = setTimeout(closeCurrent, 30000);
      const abort = closeCurrent;
      const token = {finish(error, result) { clearTimeout(timer); signal?.removeEventListener('abort', abort); if (pending === token) pending = null; error ? reject(error) : resolve(result); }};
      pending = token; signal?.addEventListener('abort', abort, {once:true});
      rpcChild.stdin.write(JSON.stringify(message) + '\n', error => {if(error)closeCurrent();});
    });
  }
  async function load({signal} = {}) {
    const selection = state(); if (!selection.manifest) throw failure(selection.error);
    if (signal?.aborted) throw failure('own_cancelled');
    if (child && loadedHash === selection.manifestHash) return capabilities();
    if (pending) throw failure('own_busy');
    close();
    child = spawnWorker(path.join(repoRoot, '.venv-ritmos/bin/python'), ['-B', '-m', profile.workerModule], {
      cwd:repoRoot, stdio:['pipe','pipe','pipe'], env:{...process.env, PYTHONPATH:path.join(repoRoot,'ml/src'),
        PYTHONDONTWRITEBYTECODE:'1', CUDA_VISIBLE_DEVICES:'', OMP_NUM_THREADS:'4', OPENBLAS_NUM_THREADS:'4', MKL_NUM_THREADS:'4'} });
    const current = child;
    child.stderr.resume(); child.on('error', () => { if(child===current)close(); }); child.on('exit', () => {if(child===current)close();});
    child.stdin.on('error', () => {if(child===current)close();});
    child.stdout.on('data', bytes => {
      if (child !== current) return;
      output += bytes;
      if(Buffer.byteLength(output)>1024*1024) {close();return;}
      const end = output.indexOf('\n'); if(end<0)return;
      try {const response=JSON.parse(output.slice(0,end)); output=output.slice(end+1);
        if(!pending) {close();return;} pending.finish(response.ok?null:failure(response.error||'own_worker_error'), response.result);
        if(!response.ok)close();
      } catch {close();}
    });
    try {const result=await rpc({op:'load',repo_root:repoRoot,manifest_path:manifestPath,manifest_sha256:selection.manifestHash,...profile.loadMetadata},signal);
      if (child !== current) throw failure('own_worker_closed');
      if(result?.loaded!==true || result.forwards!==0)throw failure('own_invalid_load_response');
      const after=state();
      if(signal?.aborted || !after.manifest || after.manifestHash!==selection.manifestHash)
        throw failure(signal?.aborted ? 'own_cancelled' : after.error || 'own_authority_changed');
      loadedHash=selection.manifestHash;return capabilities();}
    catch(error){if(child === current)close();throw error;}
  }
  async function execute(window, {signal} = {}) {
    const selection = state(); if(!selection.manifest)throw failure(selection.error);
    if(!child || loadedHash!==selection.manifestHash)throw failure('own_explicit_load_required');
    const current = child;
    const result = await rpc({op:'predict',window},signal);
    if (child !== current) throw failure('own_worker_closed');
    const after = state();
    if (signal?.aborted || !after.manifest || after.manifestHash !== selection.manifestHash) {
      close(); throw failure(signal?.aborted ? 'own_cancelled' : after.error || 'own_authority_changed');
    }
    return result;
  }
  return {capabilities,load,execute,close};
}
module.exports = {createOwnModelExecutor, selectedArtifact, safeFile, ID, VERSION, CAMPAIGN, DEFAULT_MANIFEST};
