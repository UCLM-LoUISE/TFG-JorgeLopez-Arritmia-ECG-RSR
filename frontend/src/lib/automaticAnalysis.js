// Orchestration only. Admission, prospective support, cancellation and remote
// session identity remain enforced by the existing inference clients.
export function createAutomaticAnalysis({ changed = () => {} } = {}) {
  let suspended = false, attempted = null, prepared = null, pending = false, fault = false, context = null, revision = 0;
  const snapshot = () => ({ manualSuspended: suspended, pending, fault });
  function stop(actions) {
    suspended = true; revision += 1; changed(); // latch BEFORE any asynchronous STOP
    return actions.stop();
  }
  function resume() { suspended = false; attempted = null; prepared = null; fault = false; revision += 1; changed(); }
  async function evaluate(input, actions) {
    if (context !== input.runKey) {
      context = input.runKey; revision += 1; fault = false; prepared = null; attempted = null;
    }
    if (suspended || pending || input.blocked || input.error || input.finished || !input.eligible) return;
    const operation = revision;
    const failed = () => { if (revision === operation && !suspended) fault = true; };
    if (input.prepare && !input.ready && prepared !== input.runKey) {
      prepared = input.runKey; pending = true; changed();
      try { if (!await actions.prepare()) failed(); }
      catch { failed(); }
      finally { pending = false; changed(); }
      return;
    }
    if (!input.ready || !input.advancing || input.finished || input.active || fault || attempted === input.runKey) return;
    attempted = input.runKey; pending = true; changed();
    try { if (!await actions.start()) failed(); }
    catch { failed(); }
    finally { pending = false; changed(); }
  }
  return { snapshot, stop, resume, evaluate };
}

export function originalSourceAdvancing({ mode, replayStatus, connected, hasOriginalInput, receivedAt, now }) {
  if (mode === 'replay') return replayStatus === 'playing';
  const timestamp = typeof receivedAt === 'number' ? receivedAt : Date.parse(receivedAt);
  return connected && hasOriginalInput && Number.isFinite(timestamp) && now - timestamp < 5000 && now >= timestamp - 1000;
}

export function automaticAnalysisPhase(input, state) {
  if (input.stopPending) return 'stopping';
  if (input.stopUnconfirmed) return 'stop_unconfirmed';
  if (state.manualSuspended) return 'stopped';
  if (input.error || state.fault) return 'error';
  if (input.finished && !input.busy) return 'finished';
  if (input.busy) return 'analysing';
  if (input.armed) return 'waiting';
  if (input.active) return input.starting ? 'starting' : 'active';
  if (!input.eligible) return input.incompatible ? 'incompatible' : 'waiting';
  if (!input.ready) return 'preparing';
  if (state.pending) return 'starting';
  return input.advancing ? 'waiting' : 'ready';
}
