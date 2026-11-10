const express = require('express');
const { localDevelopment } = require('./localDevelopment');
const { createExpertCriterionService } = require('./expertCriterionService');
const { requireValue } = require('./expertCriterionContract');
function publicError(code) {
  if (code === 'expert_mitbih_only') return 'El criterio de expertos está disponible únicamente para MIT-BIH. La ruta del dispositivo se conserva como investigación inactiva.';
  if (/^e5d_.*(?:registry|calibration|profile|hardware|source_binding|device_identity|uncalibrated)/.test(code)) return 'Pendiente de calibración ADC→mV del dispositivo: falta un perfil físico acreditado y vinculado a esta fuente. No se ejecutará el criterio.';
  if (/^e5d_.*(?:gap|jitter|saturation|constant|amplitude|rate|extrapolation|guard|support|window)/.test(code) && !/budget/.test(code)) return 'El segmento original no cumple el soporte temporal o la calidad de adquisición requerida. No hay una nueva clasificación válida.';
  if (code === 'expert_device_physical_contract_unverified') return 'Falta acreditar calibración ADC→mV, derivación, polaridad y preparación de los cuatro expertos para esta fuente. No se ejecutará el criterio.';
  if (/stop_persistence_failed|journal_failed/.test(code)) return 'Se ha cancelado el análisis, pero no se ha podido guardar el cierre de la sesión. Reintenta detenerla antes de iniciar otra.';
  if (/budget|presupuesto/.test(code)) return 'Se ha agotado el presupuesto técnico autorizado. No se ejecutará otro análisis.';
  if (/source_unsupported|only_mitbih|physical_profile|isolated/.test(code)) return 'Este criterio admite únicamente Replay MIT-BIH, canal MLII en mV a 360 Hz.';
  if (/source_not_authorized|reserved|excluded|REVOKED|EXPIRED/.test(code)) return 'Este registro no tiene acceso autorizado para la sesión actual.';
  if (/incomplete|no_eligible|window_support/.test(code)) return 'Hace falta un segmento completo de 10 segundos dentro del tramo elegido.';
  if (/queue_full|busy|session_active/.test(code)) return 'Hay una operación en curso. Espera a que termine o detén la sesión.';
  if (/cancelled|session_inactive|session_unknown|eof_closed/.test(code)) return 'La sesión ya no admite análisis. Inicia una nueva sesión para continuar.';
  if (/ENOENT|artifact_unavailable|start_failed|not_prepared/.test(code)) return 'No se encuentran disponibles los archivos locales del criterio de expertos.';
  if (/timeout/.test(code)) return 'El análisis ha superado el tiempo de espera. El resultado no se ha publicado.';
  if (/changed|mismatch|identity|invalid|hash|scope|policy|output|member|aggregation|receipt|integrity/.test(code)) return 'La señal o la identidad del análisis no coincide con lo esperado. Se ha rechazado el resultado.';
  return 'No se ha podido completar el criterio de expertos. No hay una nueva clasificación válida.';
}
function createExpertCriterionRouter(options = {}) {
  const router = express.Router(), service = options.service || createExpertCriterionService(options);
  router.use(localDevelopment);
  router.use(express.json({ limit: '1mb', strict: true }));
  const bodyKeys = (req, keys) => requireValue(req.body && !Array.isArray(req.body) && Object.keys(req.body).every(k => keys.includes(k)), 'expert_request_invalid');
  const route = (fn, cancelOnDisconnect = false) => async (req, res) => {
    const disconnected = () => { if (cancelOnDisconnect && !res.writableEnded && req.params.id) {
      try { service.stop(req.params.id, 'client_disconnected'); } catch { /* Unknown/finished session has no work to cancel. */ }
    } };
    res.once('close', disconnected);
    try { const value = await fn(req); if (!res.destroyed) res.json(value);
      else if (cancelOnDisconnect && value.session?.session_id) service.stop(value.session.session_id, 'client_disconnected'); }
    catch (error) { if (!res.destroyed) res.status(error.statusCode || 503).json({ code: error.code || 'expert_unavailable', error: publicError(error.code || '') }); }
    finally { res.off('close', disconnected); }
  };
  router.get('/capabilities', route(() => service.capabilities()));
  router.post('/source-readiness', route(req => { bodyKeys(req, ['source']); return service.sourceReadiness(req.body.source); }));
  router.post('/source-window-inspection', route(req => { bodyKeys(req, ['source', 'window']); return service.inspectSourceWindow(req.body.source, req.body.window); }));
  router.post('/prepare', route(req => { bodyKeys(req, ['scope']); return service.prepare(req.body.scope); }));
  router.post('/sessions', route(req => { bodyKeys(req, ['scope']); return service.start(req.body.scope); }, true));
  router.post('/sessions/:id/windows', route(req => { bodyKeys(req, ['request_id','generation','window']); return service.submit(req.params.id, req.body); }, true));
  router.get('/sessions/:id/history', route(req => service.history(req.params.id)));
  router.delete('/sessions/:id', route(req => { bodyKeys(req, ['reason']); return service.stop(req.params.id, req.body.reason || 'stop'); }));
  router.post('/sessions/:id/eof', route(req => { bodyKeys(req, []); return service.eof(req.params.id); }));
  router.close = () => service.close();
  return router;
}
module.exports = { createExpertCriterionRouter, publicError };
