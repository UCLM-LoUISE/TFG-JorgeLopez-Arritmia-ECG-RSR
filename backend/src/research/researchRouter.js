const express = require('express');
const { createResearchService } = require('./researchService');
const { createMitbihLibrary, LABELS: LIBRARY_MESSAGES } = require('./mitbihLibrary');
const { createDemo } = require('./mitbihDemo');
const { localDevelopment } = require('./localDevelopment');
const MESSAGES = {
  python_environment_unavailable: 'Falta el entorno .venv-ritmos en la raíz del repositorio; restaura el entorno existente para cargar las referencias artificiales.',
  replay_timeout: 'La referencia tardó demasiado. Puedes volver a solicitar el registro autorizado.',
  replay_cancelled: 'Carga cancelada. No se incorporó la respuesta anterior.',
  replay_busy: 'Hay una referencia cargándose. Espera a que termine antes de cargar otra.',
  replay_bridge_rejected: 'El adaptador rechazó la referencia por identidad, soporte o integridad. Revisa el permiso y el bundle configurados.',
  development_replay_not_authorized: 'MIT-BIH de desarrollo requiere un permiso local de lectura vigente; esta decisión es independiente de la inferencia.',
  development_scope_rejected: 'El registro, partición o intervalo no pertenece al alcance de lectura autorizado.',
  development_authorization_changed: 'El permiso de lectura cambió durante la carga. Los datos no se entregaron.',
  fixture_source_not_registered: 'Esta fuente no pertenece al registro de ejemplos artificiales.',
  fixture_samples_mismatch: 'Las muestras no coinciden con el ejemplo artificial identificado.',
  fixture_provenance_mismatch: 'La procedencia no coincide con el ejemplo artificial identificado.',
  fixture_support_mismatch: 'El soporte temporal no coincide con el ejemplo artificial identificado.',
  unknown_model: 'El motor solicitado no está registrado.',
  unknown_example: 'El ejemplo solicitado no existe en este catálogo.'
};
Object.assign(MESSAGES, {
  own_v3_environment_unavailable: 'Falta el entorno local de V3. Restaura .venv-ritmos y vuelve a preparar el modelo.',
  own_v3_worker_closed: 'El trabajador de V3 se ha detenido. Vuelve a preparar el modelo.',
  own_v3_worker_timeout: 'V3 no respondió a tiempo. Vuelve a preparar el modelo.',
  own_v3_load_response: 'No se pudo confirmar la carga completa de V3. Reintenta la preparación.',
  own_v3_preparation_identity_conflict: 'El paquete V3 cambió. Detén la sesión antes de preparar otra versión.',
  own_v3_authority_changed: 'El paquete V3 cambió durante la preparación. Revisa la instalación y vuelve a intentarlo.',
  ENOENT: 'Faltan archivos locales necesarios para el modelo o su entorno. Restaura la instalación y reintenta la preparación.',
  own_v3_session_required: 'Inicia explícitamente una sesión v3 para esta fuente.',
  own_v3_session_scope: 'La ventana no pertenece a la fuente, reloj o intervalo de esta sesión.',
  own_v3_session_stopped: 'La sesión v3 está detenida. Puedes iniciar otra conservando su historial.',
  own_v3_session_expired: 'La sesión delimitada terminó. Inicia otra explícitamente.',
  own_v3_busy: 'Hay una operación v3 en curso. No se ejecuta otra en paralelo.',
  own_v3_cancelled: 'Ejecución v3 cancelada; no se publica una combinación parcial.',
  own_v3_worker_output_invalid: 'La respuesta v3 no acredita los tres miembros y su identidad.',
  own_v3_artifact_unavailable: 'El paquete operativo v3 no está disponible o no supera la verificación.',
  own_v3_context_profile_invalid: 'Selecciona uno de los cuatro perfiles de duración y cadencia disponibles.',
  own_v3_context_profile_binding: 'El perfil recibido no coincide con su preparación. Actualiza el estado y configura una nueva sesión.',
  own_v3_context_profile_unsupported: 'El servicio no ofrece ese perfil. Comprueba la instalación y actualiza su estado.',
  own_v3_context_runtime_required: 'Esta instalación no tiene disponible el adaptador de segmentos experimentales.',
  own_v3_context_source_unsupported: 'El perfil requiere MLII en mV a 360 Hz o A0 en cuentas ADC con el reloj original en milisegundos.',
  own_v3_session_context_profile: 'La duración o preparación no coincide con la sesión activa. Detén la sesión antes de cambiar el perfil.',
  EXPLICIT_ACTIVATION_REQUIRED: 'Pulsa Activar clasificación después de aprobar el GO local.',
  WINDOW_ALREADY_CONSUMED: 'Esta ventana ya consumió su operación; no se repite. Consulta el historial.',
  BUDGET_EXHAUSTED: 'El cupo de demostración está agotado. No se reinicia automáticamente.',
  OWN_V2_BUDGET_EXHAUSTED: 'Cupo del modelo propio v2 agotado para este servicio. No se ejecuta otra inferencia ni se reinicia el presupuesto.',
  OWN_V2_BUDGET_BUSY: 'Hay una operación v2 reservada o interrumpida. No se inicia otra operación.',
  OWN_V2_BUDGET_MISSING: 'Falta el registro de presupuesto v2. No se crea ni se reinicia automáticamente.',
  OWN_V2_BUDGET_INVALID: 'No se puede acreditar la integridad del presupuesto v2. La inferencia permanece bloqueada.',
  CAMPAIGN_STOPPED: 'La campaña está detenida o tiene una operación interrumpida. Conserva sus evidencias para revisión.',
  GO_EXPIRED_OR_NOT_YET_VALID: 'El GO de demostración no está vigente.',
  REFERENCE_NOT_ELIGIBLE: 'La referencia de esta ventana es desconocida, mixta o de otro ritmo; no se evalúa.',
  DEMO_BUSY: 'Hay una operación de clasificación en curso.',
  comparison_not_authorized: 'La comparación real sigue bloqueada por sus decisiones y permisos científicos. No se ejecutó el modelo.',
  comparison_activation_required: 'Prepara explícitamente la comparación antes de cargar o ejecutar el modelo.',
  artificial_preparation_incomplete_no_reset: 'La preparación artificial anterior está incompleta. Se conserva para revisión; no se reinicia su cupo.',
  fcn_explicit_load_required: 'Carga el modelo con el botón explícito antes de ejecutar la comparación.',
  fcn_equivalence_discrepancy: 'Las rutas offline y web no coinciden exactamente. La comparación ha quedado detenida.',
  web_offline_input_mismatch: 'La entrada web no coincide con la fuente offline. La comparación ha quedado detenida.'
});

function createResearchRouter(options) {
  const router = express.Router();
  // The prospective own-model authorization is local-only. It cannot open the
  // older equivalence or demo routes, and a browser never supplies a path.
  router.use(['/inference/windows','/inference/model/load','/inference/session'], (req,res,next) =>
    ['own-nafib-multiscale-v1','own-nafib-multiscale-v2','own-nafib-c1-mean3-v3'].includes(req.body?.model_id) ? localDevelopment(req,res,next) : next());
  router.use('/replay/library', localDevelopment);
  router.use('/inference/demo', localDevelopment);
  const service = createResearchService(options);
  let library;
  const demo = createDemo(options);
  const getLibrary = () => (library ||= createMitbihLibrary(options));
  let reading = false;
  const singleReader = operation => async (req, signal) => {
    if (reading) throw Object.assign(new Error('replay_busy'), { code: 'replay_busy', statusCode: 429 });
    reading = true;
    try { return await operation(req, signal); } finally { reading = false; }
  };
  const action = operation => async (req, res) => {
    const controller = new AbortController();
    const abort = () => { if (!res.writableEnded) controller.abort(); };
    res.on('close', abort);
    try { res.json(await operation(req, controller.signal)); }
    catch (error) {
      const code = error.code || 'research_service_error';
      res.status(error.statusCode || 500).json({ code,
        error: MESSAGES[code] || LIBRARY_MESSAGES[code] || 'La petición no supera los controles del servicio. Revisa la fuente y sus permisos.' });
    }
    finally { res.removeListener('close', abort); }
  };
  router.get('/inference/capabilities', action(() => service.capabilities()));
  router.post('/inference/model/load', action((req, signal) => service.loadModel(req.body, { signal })));
  router.post('/inference/session/start', localDevelopment, action((req,signal)=>service.startSession(req.body,{signal})));
  router.post('/inference/session/stop', localDevelopment, action(req=>service.stopSession(req.body)));
  router.get('/inference/equivalence/status', action(() => service.comparisonStatus()));
  router.post('/inference/equivalence/start', action((req, signal) => service.startComparison(req.body, { signal })));
  router.post('/inference/equivalence/offline', action((req, signal) => service.runOfflineComparison(req.body, { signal })));
  router.post('/inference/equivalence/stop', action(req => service.stopComparison(req.body)));
  router.get('/replay/examples', action(() => service.examples()));
  router.get('/inference/demo/capabilities', action(() => demo.capabilities()));
  router.post('/inference/demo/activate', action((req, signal) => demo.load({signal})));
  router.post('/inference/demo/windows', action((req, signal) => demo.predict(req.body, {signal})));
  router.post('/inference/demo/deactivate', action(async () => { await demo.stop(); return {loaded:false}; }));
  router.get('/replay/library/catalog', action(() => getLibrary().catalog()));
  router.post('/replay/library/page', action(singleReader((req, signal) => getLibrary().page(req.body, { signal }))));
  router.get('/replay/examples/:id', action(singleReader(req => service.example(req.params.id))));
  router.get('/replay/development/catalog', action(() => service.developmentCatalog()));
  router.post('/replay/development/:recordId', action(singleReader((req, signal) => service.development(req.params.recordId, req.body, { signal }))));
  router.post('/inference/windows', action((req, signal) => service.infer(req.body, { signal })));
  router.close = () => { service.close(); void demo.close(); };
  return router;
}
module.exports = { createResearchRouter };
