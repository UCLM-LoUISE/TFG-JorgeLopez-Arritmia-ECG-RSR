const fs = require('node:fs');
const path = require('node:path');
const { spawn } = require('node:child_process');
const authority = require('./libraryAuthority');

const LABELS = { ISOLATED_FIXTURE_ONLY: 'Modo de pruebas · vista real no autorizada', NOT_AUTHORIZED: 'Permiso de lectura pendiente',
  EXPIRED: 'Permiso caducado', REVOKED: 'Permiso revocado', NOT_YET_VALID: 'Permiso todavía no vigente',
  SOURCE_MISSING: 'Archivo ausente', SCOPE_REJECTED: 'Fuera del alcance autorizado', TEST_RESERVED: 'Test reservado', EXCLUDED: 'Excluido del protocolo · sin permiso' };
const error = (code, status = 403) => Object.assign(new Error(LABELS[code] || 'Lectura rechazada por integridad o permisos'), { code, statusCode: status });

function runWorker(root, request, signal) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) return reject(error('CANCELLED', 499));
    const child = spawn(path.join(root, '.venv-ritmos/bin/python'), ['-B', '-m', 'rhythm.mitbih_library'], {
      cwd: root, env: { ...process.env, PYTHONPATH: path.join(root, 'ml/src'), PYTHONDONTWRITEBYTECODE: '1', OMP_NUM_THREADS: '1', OPENBLAS_NUM_THREADS: '1' }, stdio: ['pipe', 'pipe', 'pipe'] });
    let output = '', failure = null;
    const stop = e => { failure ||= e; child.kill('SIGKILL'); };
    const abort = () => stop(error('CANCELLED', 499));
    const timer = setTimeout(() => stop(error('TIMEOUT', 504)), 10000);
    signal?.addEventListener('abort', abort, { once: true });
    if (signal?.aborted) abort();
    child.stdout.on('data', bytes => { output += bytes; if (Buffer.byteLength(output) > 2 * 1024 * 1024) stop(error('RESPONSE_LIMIT', 413)); });
    child.stderr.resume();
    child.on('error', () => { failure ||= error('WORKER_UNAVAILABLE', 503); });
    child.stdin.on('error', () => stop(error('WORKER_INPUT', 502)));
    child.on('close', code => {
      clearTimeout(timer); signal?.removeEventListener('abort', abort);
      if (failure || code !== 0) return reject(failure || error('LIBRARY_READ_REJECTED', 422));
      try { resolve(authority.strictJson(output)); } catch { reject(error('INVALID_RESPONSE', 502)); }
    });
    child.stdin.end(JSON.stringify(request));
  });
}

function createMitbihLibrary({ repoRoot, isolated = false, now = Date.now, worker = runWorker, accessReader = authority.readLocalAuthority } = {}) {
  const ctx = authority.context(repoRoot); // Metadata only; never spawn per record.
  let busy = false;
  const current = () => accessReader(repoRoot, { isolated, now: now() });
  function catalog() {
    const access = current();
    return { schema: ctx.catalog.schema, dataset: ctx.catalog.dataset, doi: ctx.catalog.doi, license: ctx.catalog.license,
      catalog_sha256: ctx.catalogHash, view_policy: authority.LOCAL_POLICY, inference_authorized: false, reason: access.authorized ? null : access.code,
      records: ctx.catalog.records.map(r => {
        const scope = access.authorized ? access.grant.records.find(g => g.record_id === r.record_id) : null;
        let code = r.split === 'test' ? 'TEST_RESERVED' : r.split === 'excluded' ? 'EXCLUDED' : access.code;
        const present = ['hea', 'dat', ...(scope?.annotations ? ['atr'] : [])].every(ext => {
          try { authority.safePath(repoRoot, `${ctx.catalog.raw_relative_path}/${r.record_id}.${ext}`); return true; } catch { return false; }
        });
        if (!code && !scope?.amplitudes) code = 'SCOPE_REJECTED';
        if (!code && !present) code = 'SOURCE_MISSING';
        const mlii = r.channels.find(c => c.name === 'MLII');
        return { record_id: r.record_id, group_id: r.group_id, split: r.split, channels: r.channels,
          samples_per_channel: r.samples_per_channel, fs_hz: r.fs_hz, mlii_index: mlii?.index ?? null,
          source_present: present, authorized: !code, reason: code || null,
          status: code ? LABELS[code] || 'Integridad o permiso no acreditados' : 'Disponible para visualización',
          annotations_authorized: !code && scope.annotations, scope: !code ? scope : null,
          view_policy: authority.LOCAL_POLICY, expires_at: !code ? access.grant.expires_at : null, inference_authorized: false };
      }) };
  }
  async function page(request, { signal } = {}) {
    const access = current();
    if (!access.authorized) throw error(access.code);
    authority.validateRequest(request, access.grant, ctx.catalog);
    if (signal?.aborted) throw error('CANCELLED', 499);
    if (busy) throw error('LIBRARY_BUSY', 429);
    busy = true;
    try {
      const result = await worker(repoRoot, request, signal);
      if (signal?.aborted) throw error('CANCELLED', 499);
      const after = current();
      if (!after.authorized || after.hash !== access.hash) throw error('AUTHORITY_CHANGED');
      if (result?.kind !== 'library_page' || result.inference_authorized !== false || result.artificial !== false ||
          result.signal?.identity?.record_id !== request.record_id || result.start_tick !== request.start_tick ||
          result.end_tick !== request.start_tick + request.count || result.signal?.samples?.values?.length !== request.count ||
          Buffer.byteLength(JSON.stringify(result)) > 2 * 1024 * 1024) throw error('INVALID_RESPONSE', 502);
      return result;
    } finally { busy = false; }
  }
  return { catalog, page };
}
module.exports = { createMitbihLibrary, runWorker, LABELS };
