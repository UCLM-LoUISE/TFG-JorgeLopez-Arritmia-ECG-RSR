const { parentPort, workerData } = require('node:worker_threads');
const { createCommitteeArchiveCore } = require('./committeeArchiveCore');
const archive = createCommitteeArchiveCore(workerData);
parentPort.on('message', ({ id, method, args }) => {
  try {
    if (!['catalog', 'list', 'detail', 'diagnostics'].includes(method)) throw new Error('Operación desconocida.');
    parentPort.postMessage({ id, value: archive[method](...args) });
  } catch (error) {
    parentPort.postMessage({ id, error: { code: 'E5B_ARCHIVE_UNAVAILABLE', statusCode: 503,
      message: error.code === 'E5B_ARCHIVE_UNAVAILABLE' ? error.message : 'El archivo E5-B no está disponible o no ha superado la verificación.' } });
  }
});
