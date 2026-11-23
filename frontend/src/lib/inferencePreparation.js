import { OWN_V3_ID, OWN_V3_IDENTITY_FIELDS } from './ownV3Contract.js';

// A configured initial selection is deliberate. The old hard-coded fixture
// default is not a user preference, and must not hide the operational model.
export const configuredInferenceModel = () => import.meta.env?.VITE_ECG_MODEL_ID?.trim() || null;
export const initialInferenceModel = () => configuredInferenceModel() || OWN_V3_ID;
export const preparationIdentity = model => JSON.stringify([model?.id, model?.version, model?.hash,
  ...OWN_V3_IDENTITY_FIELDS.map(key => model?.[key] ?? null)]);

export function preparationErrorText(error) {
  if (!error) return null;
  const messages = {
    ENOENT: 'No se encuentran los archivos locales del modelo. Comprueba la instalación del paquete.',
    own_v3_artifact_unavailable: 'No se encuentran los archivos locales del modelo. Comprueba la instalación del paquete.',
    own_v3_environment_unavailable: 'El entorno local del modelo no está disponible. Revisa su instalación.',
    own_v3_worker_timeout: 'La preparación tardó demasiado. Reintenta cuando el servicio esté disponible.',
    own_v3_worker_closed: 'El proceso del modelo se ha cerrado. Reintenta la preparación.',
    own_v3_worker_error: 'El proceso del modelo ha fallado. Revisa el servicio y reintenta.',
    own_v3_preparation_identity_conflict: 'El paquete ha cambiado durante una operación. Detén la sesión antes de preparar la nueva versión.'
  };
  return messages[error] || (/^own_[a-z0-9_]+$/.test(error)
    ? 'No se ha podido verificar el paquete del modelo. Revisa los archivos y la configuración del servicio.' : error);
}

export function preparationPresentation({ serviceState, modelId, ownPreparation } = {}) {
  const model = serviceState?.capabilities?.models?.find(item => item.id === modelId);
  if (serviceState?.status !== 'ready') return { ready: false, busy: false, retry: false,
    label: serviceState?.status === 'loading' ? 'Comprobando el modelo…' : 'Sin conexión con el modelo',
    detail: serviceState?.error || null };
  if (!model) return { ready: false, busy: false, retry: false, label: 'Modelo no disponible',
    detail: 'El servicio no ofrece el modelo seleccionado. Actualiza el backend y consulta su configuración.' };
  const local = ownPreparation?.identity === preparationIdentity(model) ? ownPreparation : null;
  const busy = local?.status === 'PREPARING' || model.preparation_state === 'PREPARING';
  const ready = model.preparation_state === 'READY' && model.loaded === true && model.authorized === true;
  const error = local?.error || model.preparation_error;
  return { ready, busy, retry: !ready && !busy && model.load_allowed !== false,
    label: ready ? 'Modelo preparado' : busy ? 'Preparando el modelo…' : error || model.preparation_state === 'ERROR'
      ? 'No se pudo preparar el modelo' : 'Modelo pendiente de preparación',
    detail: preparationErrorText(error) || (!model.authorized ? 'Los archivos o permisos del modelo no se han podido verificar.' : null) };
}

// This is an early UI gate, not an assertion that every subsequent window is
// compatible. The consumer and backend still verify signal/profile/permission.
export function preparationSourcePresentation({ mode, replayState, analyticalState, referenceProfile, sampleCount } = {}) {
  if (mode === 'replay' && (replayState?.loading || replayState?.status === 'loading'))
    return { canStart: false, label: 'Preparando la fuente…' };
  if (mode === 'replay' && (replayState?.error || replayState?.status === 'error'))
    return { canStart: false, label: replayState?.error || 'No se pudo preparar la fuente. Vuelve a cargarla y revisa su disponibilidad.' };
  if (mode === 'replay' && !(Number.isFinite(replayState?.loadedCount) && replayState.loadedCount > 0))
    return { canStart: false, label: 'Selecciona una captura o un registro permitido.' };
  if (mode === 'live' && !(sampleCount > 0 || analyticalState?.total_samples_received > 0))
    return { canStart: false, label: 'Esperando señal del dispositivo.' };
  if (['invalid_data', 'incompatible_input'].includes(analyticalState?.reason_code))
    return { canStart: false, label: 'Fuente no compatible: revisa el perfil, el canal y los tiempos originales.' };
  if (mode === 'replay' && !referenceProfile && !Number.isSafeInteger(replayState?.inferenceEndTick))
    return { canStart: false, label: 'La captura no acredita sus tiempos originales. Selecciona otra captura.' };
  return { canStart: true, label: 'Fuente disponible · cada intervalo se verificará antes de analizarlo.' };
}
