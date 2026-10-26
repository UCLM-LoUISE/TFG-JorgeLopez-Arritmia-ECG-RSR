const express = require('express');
const { createResearchService } = require('./researchService');
const MESSAGES = {
  python_environment_unavailable: 'Falta el entorno .venv-ritmos en la raíz del repositorio; restaura el entorno existente para cargar las referencias artificiales.',
  replay_timeout: 'La referencia tardó demasiado. Puedes volver a solicitar el ejemplo.',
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

function createResearchRouter(options) {
  const router = express.Router();
  const service = createResearchService(options);
  const action = operation => async (req, res) => {
    try { res.json(await operation(req)); }
    catch (error) {
      const code = error.code || 'research_service_error';
      res.status(error.statusCode || 500).json({ code,
        error: MESSAGES[code] || 'La petición no supera los controles del servicio. Revisa la fuente y vuelve a cargar el ejemplo.' });
    }
  };
  router.get('/inference/capabilities', action(() => service.capabilities()));
  router.get('/replay/examples', action(() => service.examples()));
  router.get('/replay/examples/:id', action(req => service.example(req.params.id)));
  router.get('/replay/development/catalog', action(() => service.developmentCatalog()));
  router.post('/replay/development/:recordId', action(req => service.development(req.params.recordId, req.body)));
  router.post('/inference/windows', action(req => service.infer(req.body)));
  return router;
}
module.exports = { createResearchRouter };
