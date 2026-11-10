// Read-only archived inspection. All file reads, hashes, parsing and validation
// run in one dedicated worker, never on the ECG HTTP/WebSocket event loop.
const path = require('node:path');
const { Worker } = require('node:worker_threads');
const express = require('express');
const { unavailable, validateDecision, agreementFor, outcome, TOLERANCE } = require('./committeeArchiveContract');
const MAX_PENDING = 8;
function createCommitteeArchive({ repoRoot, indexPath = process.env.ECG_E5B_ARCHIVE_INDEX, trust, workerFactory = (file, options) => new Worker(file, options) } = {}) {
  let worker = null, terminating = null, closed = false, active = null, sequence = 0;
  const queue = [];
  function fail(error) {
    if (active) { clearTimeout(active.timer); active.reject(error); active = null; }
    for (const item of queue.splice(0)) item.reject(error);
  }
  function stop(error) {
    const previous = worker; worker = null; fail(error);
    if (previous) {
      terminating = previous.terminate().catch(() => {}).finally(() => { terminating = null; dispatch(); });
    }
  }
  function dispatch() {
    if (closed || terminating || active || !queue.length) return;
    if (!worker) {
      let instance;
      try {
        instance = workerFactory(path.join(__dirname, 'committeeArchiveWorker.js'), {
          workerData: { repoRoot, indexPath, ...(trust ? { trust } : {}) }, resourceLimits: { maxOldGenerationSizeMb: 384 }
        });
      } catch {
        fail(unavailable('No se pudo iniciar el proceso de revisión archivada. V3 sigue disponible.')); return;
      }
      worker = instance;
      instance.on('message', message => {
        if (instance !== worker || !active || message.id !== active.id) return;
        const item = active; active = null; clearTimeout(item.timer);
        if (message.error) item.reject(Object.assign(new Error(message.error.message), message.error)); else item.resolve(message.value);
        if (!queue.length) instance.unref();
        dispatch();
      });
      instance.on('error', () => { if (instance === worker) stop(unavailable('El proceso de revisión archivada ha fallado. V3 sigue disponible.')); });
      instance.on('exit', () => { if (instance === worker) stop(unavailable('El proceso de revisión archivada se ha detenido.')); });
    }
    worker.ref(); active = queue.shift();
    active.timer = setTimeout(() => stop(unavailable('La revisión archivada excedió el tiempo máximo.')), 60000);
    worker.postMessage({ id: active.id, method: active.method, args: active.args });
  }
  function request(method, ...args) {
    if (closed) return Promise.reject(unavailable('La revisión archivada está cerrada.'));
    if (queue.length + Number(Boolean(active)) >= MAX_PENDING) return Promise.reject(unavailable('La revisión archivada está ocupada. Inténtalo de nuevo.'));
    return new Promise((resolve, reject) => { queue.push({ id: ++sequence, method, args, resolve, reject }); dispatch(); });
  }
  return {
    catalog: () => request('catalog'), list: query => request('list', query), detail: (configuration, id) => request('detail', configuration, id),
    diagnostics: () => request('diagnostics'),
    close() { closed = true; const previous = worker; worker = null; fail(unavailable('La revisión archivada está cerrada.')); return previous?.terminate() || terminating || Promise.resolve(); }
  };
}
function createCommitteeArchiveRouter(options) {
  const router = express.Router(), archive = createCommitteeArchive(options);
  router.use((_req, res, next) => { res.set('Cache-Control', 'no-store'); next(); });
  const respond = handler => async (req, res) => {
    try { const value = await handler(req); if (!res.destroyed) res.json(value); }
    catch (error) { if (!res.destroyed) res.status(error.statusCode || 503).json({ status: 'unavailable', code: 'E5B_ARCHIVE_UNAVAILABLE',
      error: error.code === 'E5B_ARCHIVE_UNAVAILABLE' ? error.message : 'El archivo E5-B no está disponible o no ha superado la verificación.' }); }
  };
  router.get('/catalog', respond(() => archive.catalog()));
  router.get('/decisions', respond(req => archive.list(req.query)));
  router.get('/decisions/:configuration/:id', respond(req => archive.detail(req.params.configuration, req.params.id)));
  router.close = () => archive.close();
  return router;
}
module.exports = { createCommitteeArchive, createCommitteeArchiveRouter, validateDecision, agreementFor, outcome, TOLERANCE, MAX_PENDING };
