// Independent E5-C lifecycle. No operational V3 state or weights are changed.
const fs = require('node:fs');
const path = require('node:path');
const { randomBytes } = require('node:crypto');
const { canonical, sha256 } = require('./artifactRegistry');
const { readLocalAuthority } = require('./libraryAuthority');
const { createExpertCriterionExecutor, POLICY_SHA256 } = require('./expertCriterionExecutor');
const { fail, requireValue, text, SESSION, normalizeScope, projectWindow, windowBinding, validateOutput } = require('./expertCriterionContract');
const { inspectSourceReadiness, inspectDeviceWindow } = require('./expertSourceAdmission');
const { createDeviceRegistry, devicePolicy } = require('./expertDeviceRegistry');
const { DEVICE_KINDS, normalizeDeviceScope, projectDeviceWindow, deviceSupportHash, validateDeviceOutput } = require('./expertDeviceContract');
const SESSION_ROOT = 'private/e5c-criterio-expertos/sessions';
function createJournal(repoRoot) {
  function directory(id) {
    requireValue(SESSION.test(id), 'expert_session_invalid');
    let cursor = fs.realpathSync(repoRoot);
    for (const part of `${SESSION_ROOT}/${id}`.split('/')) {
      cursor = path.join(cursor, part);
      try { fs.mkdirSync(cursor, { mode: 0o700 }); } catch (e) { if (e.code !== 'EEXIST') throw e; }
      const stat = fs.lstatSync(cursor);
      requireValue(stat.isDirectory() && !stat.isSymbolicLink() && stat.uid === process.getuid(), 'expert_session_path', 403);
    }
    return cursor;
  }
  function write(id, name, data, exclusive = false) {
    const filename = path.join(directory(id), name);
    const fd = fs.openSync(filename, fs.constants.O_WRONLY | fs.constants.O_CREAT | fs.constants.O_NOFOLLOW | (exclusive ? fs.constants.O_EXCL : fs.constants.O_APPEND), 0o600);
    try {
      const stat = fs.fstatSync(fd);
      requireValue(stat.isFile() && stat.nlink === 1 && stat.uid === process.getuid() && (stat.mode & 0o777) === 0o600, 'expert_session_path', 403);
      fs.writeFileSync(fd, data); fs.fsyncSync(fd);
    } finally { fs.closeSync(fd); }
  }
  return {
    create(id, metadata) { write(id, 'session.json', JSON.stringify(metadata) + '\n', true); },
    append(id, event) { write(id, 'events.jsonl', JSON.stringify(event) + '\n'); },
    stop(id) { write(id, 'STOP', 'Stopped by local application\n'); },
    stopPath(id) { directory(id); return `${SESSION_ROOT}/${id}/STOP`; },
  };
}
function publicPolicy(policy) {
  if (!policy) return null;
  return { id: policy.id, sha256: policy.sha256, label: 'Criterio de expertos', context_seconds: 10, stride_seconds: 10,
    rule: policy.rule, weight_basis: policy.weight_basis, weight_fit: policy.weight_fit,
    ...(policy.domain === 'device_research' ? { domain: policy.domain, adapter_version: policy.adapter_version,
      physical_profile_id: policy.physical_profile_id, physical_profile_sha256: policy.physical_profile_sha256,
      registry_sha256: policy.registry_sha256, generalization: policy.generalization } : {}),
    members: policy.members.map(({ id, family, label, weight, native_rule, fit_metrics, reliability }) => ({ id, family, label, weight, native_rule, fit_metrics, reliability })) };
}
function createExpertCriterionService({ repoRoot, isolated = false, researchDeviceEnabled = false,
  executor = createExpertCriterionExecutor({ repoRoot, isolated, researchDeviceEnabled }),
  accessReader = () => readLocalAuthority(repoRoot, { isolated }), journal = createJournal(repoRoot), now = Date.now,
  deviceRegistry = createDeviceRegistry({ repoRoot }) } = {}) {
  let active = null, running = null, queue = [], closed = false, starting = false, preparedScope = null;
  const sessions = new Map();
  const get = id => { const s = sessions.get(id); requireValue(s && SESSION.test(id || ''), 'expert_session_unknown', 404); return s; };
  const view = s => s ? { session_id: s.id, status: s.status, scope: structuredClone(s.scope), completed: s.history.length, pending: s.pending.size, reason: s.reason || null } : null;
  const capabilities = () => { const e = executor.capabilities(active && ['ACTIVE','DRAINING','STOPPING','STOP_FAILED'].includes(active.status) ? active.scope : preparedScope); return { ...e, policy: publicPolicy(e.policy), session: view(active),
    state: closed ? 'CLOSED' : active && ['ACTIVE','DRAINING'].includes(active.status) ? (running ? 'ANALYZING' : active.status) : e.state,
    reuse: 'same_criterion_session_only', operational_scope: researchDeviceEnabled === true ? 'device_research_enabled' : 'mitbih_only',
    device_admission: researchDeviceEnabled === true ? 'backend_registered_physical_profile_and_frozen_support_required' : 'research_inactive' }; };
  function sourceReadiness(source) { return inspectSourceReadiness(source, { accessReader,
    operationalMitbihOnly: researchDeviceEnabled !== true, resolvePhysical: value => {
    const authority = deviceRegistry.resolve(value); normalizeDeviceScope(value, authority);
    const identity = devicePolicy({ sha256: POLICY_SHA256 }, authority);
    return { ...authority.admission, policy_id: identity.id, policy_sha256: identity.sha256 };
  } }); }
  function inspectSourceWindow(source, window) { return inspectDeviceWindow(window, source); }
  function scopeAccess(scope) {
    requireValue(!closed, 'expert_service_closed', 503);
    if (DEVICE_KINDS.has(scope?.source_type)) {
      // E5-D decision B: only an explicit research harness may enable this
      // infrastructure. HTTP payloads and registry/budget environment cannot.
      requireValue(researchDeviceEnabled === true, 'expert_mitbih_only', 422);
      // The registry is reread at preparation, START, each queued execution and
      // publication. A revoked/altered binding never inherits an old session.
      const authority = deviceRegistry.resolve(scope);
      return normalizeDeviceScope(scope, authority);
    }
    return normalizeScope(scope, accessReader());
  }
  function audit(s, type, extra = {}) { journal.append(s.id, { time_unix_ms: now(), type, session_id: s.id, policy_id: s.policy.id, policy_sha256: s.policy.sha256, ...extra }); }
  async function prepare(scope) {
    const admitted = scopeAccess(scope); requireValue(!starting && !running && queue.length === 0 && !active?.pending.size
      && !['STOPPING','STOP_FAILED'].includes(active?.status), 'expert_busy', 409);
    await executor.load(admitted); scopeAccess(scope); preparedScope = admitted;
    const e = executor.capabilities(admitted);
    return { ...capabilities(), ...e, policy: publicPolicy(e.policy) };
  }
  async function start(scope) {
    const admitted = scopeAccess(scope);
    requireValue(!starting && !running && queue.length === 0 && !['ACTIVE','DRAINING','STOPPING','STOP_FAILED'].includes(active?.status), 'expert_session_active', 409);
    starting = true;
    try {
      await executor.load(admitted); requireValue(!closed, 'expert_service_closed', 503);
      // A revocation while weights were loading cannot authorize a session.
      const verified = scopeAccess(scope); requireValue(canonical(admitted) === canonical(verified), 'expert_source_changed', 409);
      const policy = executor.capabilities(verified).policy;
      requireValue(policy && executor.capabilities(verified).loaded, 'expert_not_prepared', 503);
      const s = { id: randomBytes(16).toString('hex'), scope: verified, policy: structuredClone(policy), status: 'ACTIVE', history: [],
        originalScope: structuredClone(scope), results: new Map(), attempts: new Map(), requests: new Map(), pending: new Map(), lastAcceptedEnd: verified.first_start_tick, drain: [] };
      journal.create(s.id, { schema: 'e5c_application_session/1.0.0', session_id: s.id, scope: s.scope, policy_id: policy.id, policy_sha256: policy.sha256, created_unix_ms: now() });
      active = s; sessions.set(s.id, s);
      while (sessions.size > 8) sessions.delete(sessions.keys().next().value);
      return { state: 'ACTIVE', session: view(s), policy: publicPolicy(policy) };
    } finally { starting = false; }
  }
  function stop(id, reason = 'stop') {
    const s = get(id); requireValue(['stop','source_changed','seek','pause','closed','client_disconnected','error'].includes(reason), 'expert_stop_reason');
    if (!['ACTIVE','DRAINING','STOPPING','STOP_FAILED'].includes(s.status)) return { session: view(s) };
    s.status = 'STOPPING'; s.reason = reason;
    let persistenceFailed = false;
    try {
      // The resident checks this durable marker before every forward.
      journal.stop(s.id); audit(s, 'stopped', { reason });
    } catch { persistenceFailed = true; }
    finally {
      // Cancellation is mandatory even when a full/unwritable disk prevents STOP.
      const cancelled = queue.filter(job => job.session === s); queue = queue.filter(job => job.session !== s);
      for (const job of cancelled) { s.pending.delete(job.key); job.reject(fail('expert_cancelled', 409)); }
      if (running?.session === s) { running.controller.abort(); running.reject(fail('expert_cancelled', 409)); }
      if (persistenceFailed) { try { executor.close(); } catch { /* State remains unconfirmed; retry must persist STOP. */ } }
      s.status = persistenceFailed ? 'STOP_FAILED' : 'STOPPED';
      settleDrain(s);
    }
    requireValue(!persistenceFailed, 'expert_stop_persistence_failed', 503);
    return { session: view(s) };
  }
  function settleDrain(s) {
    if (s.pending.size) return;
    let error = null;
    if (s.status === 'DRAINING') {
      try { audit(s, 'eof_completed'); s.status = 'COMPLETED'; }
      catch {
        s.status = 'STOP_FAILED'; s.reason = 'journal_failure';
        try { executor.close(); } catch { /* Never confirm completion after a persistence failure. */ }
        error = fail('expert_journal_failed', 503);
      }
    }
    if (s.status === 'STOP_FAILED') error ||= fail('expert_stop_persistence_failed', 503);
    for (const waiter of s.drain.splice(0)) {
      if (error) waiter.reject(error); else waiter.resolve({ session: view(s) });
    }
    return error;
  }
  function eof(id) {
    const s = get(id); requireValue(s === active && ['ACTIVE','DRAINING','COMPLETED'].includes(s.status), 'expert_session_inactive', 409);
    if (s.status === 'ACTIVE') {
      try { audit(s, 'eof'); s.status = 'DRAINING'; }
      catch { try { stop(s.id, 'error'); } catch { /* stop always cancels pending work. */ } throw fail('expert_journal_failed', 503); }
    }
    if (!s.pending.size) { const error = settleDrain(s); return error ? Promise.reject(error) : Promise.resolve({ session: view(s) }); }
    return new Promise((resolve, reject) => s.drain.push({ resolve, reject }));
  }
  function envelope(s, result, request, reused) {
    return { request_id: request.request_id, generation: request.generation, session_id: s.id, binding: structuredClone(result.binding), result: structuredClone(result), reused };
  }
  function normalizedResult(s, window, output) {
    return { result_id: `expert-result:${s.id}:${sha256(canonical(windowBinding(window)))}`, session_id: s.id,
      policy_id: s.policy.id, policy_sha256: s.policy.sha256, binding: windowBinding(window),
      interval: { start_tick: window.start_tick, end_tick: window.end_tick, ticks_per_second: s.scope.ticks_per_second },
      status: output.result.status, decision: output.result.predicted_class,
      experts: structuredClone(output.experts), vote_mass: { N: output.result.n_mass, AFIB: output.result.afib_mass },
      agreement: { ...output.opinions }, disagreement: output.disagreement, rule: s.policy.rule,
      explanation: { signal_attribution: 'not_calculated', expert_review: 'pending', mathematical: 'Opiniones nativas ponderadas por fiabilidad fijada en ajuste P.' },
      execution: { kind: 'real', receipt_ref: output.execution_receipt.receipt_ref, receipt_sha256: output.execution_receipt.sha256,
        operation_id: output.execution_receipt.operation_id, checkpoint_forwards: output.execution_receipt.checkpoint_forwards, reused: false },
      ...(DEVICE_KINDS.has(s.scope.source_type) ? { physical_adaptation: structuredClone(output.execution_receipt.source),
        generalization: 'not_evaluated', independent_reference: 'not_available' } : {}),
      timings: structuredClone(output.timings) };
  }
  function drain() {
    if (running || !queue.length || closed) return;
    const job = queue.shift(), s = job.session; running = job;
    (async () => {
      try {
        requireValue(['ACTIVE','DRAINING'].includes(s.status), 'expert_cancelled', 409);
        const scope = scopeAccess(job.originalScope);
        requireValue(canonical(scope) === canonical(s.scope), 'expert_source_changed', 409);
        requireValue(executor.capabilities(s.scope).policy?.sha256 === s.policy.sha256, 'expert_policy_changed', 409);
        audit(s, 'attempt', { request_id: job.request.request_id, binding: windowBinding(job.window), support_sha256: job.supportHash });
        const output = await executor.execute(job.window, { session_id: s.id, request_id: job.request.request_id,
          stop_path: journal.stopPath(s.id), signal: job.controller.signal, scope: s.scope });
        requireValue(['ACTIVE','DRAINING'].includes(s.status) && !job.controller.signal.aborted, 'expert_cancelled', 409);
        // Permissions may be revoked while inference runs; never publish a late result.
        const after = scopeAccess(job.originalScope);
        requireValue(canonical(after) === canonical(s.scope), 'expert_source_changed', 409);
        validateOutput(output, s.policy, job.window, s.id);
        if (DEVICE_KINDS.has(s.scope.source_type)) validateDeviceOutput(output, s.scope, s.policy, job.window);
        const result = normalizedResult(s, job.window, output);
        audit(s, 'result', { result }); s.results.set(job.key, result); s.history.push(result);
        job.resolve(result);
      } catch (error) {
        try {
          audit(s, 'error', { request_id: job.request.request_id, binding: windowBinding(job.window), code: error.code || 'expert_execution_failed' });
          job.reject(error.code ? error : fail('expert_execution_failed', 503));
        } catch {
          // Settle this failure before cancelling, and keep cleanup in one finally.
          job.reject(fail('expert_journal_failed', 503));
          try { stop(s.id, 'error'); } catch { /* STOP already cancelled and closed the worker. */ }
        }
      } finally {
        s.pending.delete(job.key); running = null; settleDrain(s); drain();
      }
    })().catch(error => {
      job.reject(fail(error.code || 'expert_journal_failed', 503)); s.pending.delete(job.key);
      // Never clear a successor that the finally block already started.
      if (running === job) { running = null; settleDrain(s); drain(); }
    });
  }
  function submit(id, request) {
    const s = get(id);
    requireValue(request && Object.keys(request).every(k => ['request_id','generation','window'].includes(k)) && text(request.request_id)
      && /^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$/.test(request.request_id)
      && Number.isSafeInteger(request.generation) && request.generation >= 0, 'expert_request_invalid');
    requireValue(!closed && s === active && ['ACTIVE','DRAINING','COMPLETED'].includes(s.status), 'expert_session_inactive', 409);
    const originalScope = s.originalScope;
    const verified = scopeAccess(originalScope); requireValue(canonical(verified) === canonical(s.scope), 'expert_source_changed', 409);
    const device = DEVICE_KINDS.has(s.scope.source_type);
    const window = device ? projectDeviceWindow(request.window, s.scope) : projectWindow(request.window, s.scope);
    const supportHash = device ? deviceSupportHash(window) : sha256(canonical(window.X));
    const key = sha256(canonical({ binding: windowBinding(window), policy: s.policy.sha256 }));
    const previousRequest = s.requests.get(request.request_id);
    requireValue(!previousRequest || previousRequest === key, 'expert_request_identity_conflict', 409);
    requireValue(!s.attempts.has(key) || s.attempts.get(key) === supportHash, 'expert_duplicate_support_changed', 409);
    if (s.results.has(key)) { s.requests.set(request.request_id, key); return Promise.resolve(envelope(s, s.results.get(key), request, true)); }
    if (s.pending.has(key)) { s.requests.set(request.request_id, key); return s.pending.get(key).promise.then(result => envelope(s, result, request, true)); }
    requireValue(s.status === 'ACTIVE', 'expert_eof_closed', 409);
    requireValue(!s.attempts.has(key), 'expert_attempt_already_used', 409);
    requireValue(s.attempts.size < s.scope.max_windows && window.start_tick >= s.lastAcceptedEnd, 'expert_window_out_of_order', 409);
    requireValue(queue.length + Number(Boolean(running)) < 2, 'expert_queue_full', 429);
    let resolve, reject; const promise = new Promise((yes, no) => { resolve = yes; reject = no; });
    const job = { session: s, request: { request_id: request.request_id, generation: request.generation }, window, key, supportHash, originalScope,
      controller: new AbortController(), promise, resolve, reject };
    s.requests.set(request.request_id, key); s.attempts.set(key, supportHash); s.lastAcceptedEnd = window.end_tick; s.pending.set(key, job); queue.push(job); drain();
    return promise.then(result => envelope(s, result, request, false));
  }
  function history(id) { const s = get(id); return { session: view(s), policy: publicPolicy(s.policy), results: structuredClone(s.history) }; }
  function close() { if (closed) return; try { if (active && ['ACTIVE','DRAINING','STOPPING','STOP_FAILED'].includes(active.status)) stop(active.id, 'closed'); }
    finally { closed = true; executor.close(); } }
  return { capabilities, sourceReadiness, inspectSourceWindow, prepare, start, submit, stop, eof, history, close };
}
module.exports = { createExpertCriterionService, createJournal, publicPolicy, SESSION_ROOT };
