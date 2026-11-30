// Presentation only: this does not start, prepare or stop a session. A supplied
// callback owns the explicit manual suspension and the existing STOP contract.
export function analysisAutomationAction(automation, { stopPending = false, stopUnconfirmed = false, creationUnconfirmed = false } = {}) {
  if (!automation) return null;
  // There is no accredited remote identity to stop. Do not advertise an
  // inoperative retry, much less manufacture an approximate session target.
  if (creationUnconfirmed) return null;
  if (stopPending || automation.phase === 'stopping') return { label: 'Deteniendo…', disabled: true, kind: 'stop', run: null };
  if (stopUnconfirmed || automation.phase === 'stop_unconfirmed') return {
    label: 'Reintentar parada', disabled: false, kind: 'stop', run: automation.retry || automation.stop
  };
  if (automation.manualSuspended) return { label: 'Reanudar análisis', disabled: false, kind: 'resume', run: automation.resume };
  if (automation.phase === 'error' && automation.retry) return {
    label: 'Reintentar análisis', disabled: false, kind: 'retry', run: automation.retry
  };
  return automation.canStop ? { label: 'Detener análisis', disabled: false, kind: 'stop', run: automation.stop } : null;
}
