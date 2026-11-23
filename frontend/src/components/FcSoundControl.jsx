import { useLayoutEffect, useRef, useState } from 'react';
import { createFcWarningAudio } from '../lib/fcWarningAudio.js';
import { createFcSoundMonitor } from '../lib/fcSoundAlert.js';
import { Icon } from './Icons';

export function FcSoundControl({ context, reference, snapshot, monitoring, replay }) {
  const [monitor] = useState(createFcSoundMonitor);
  const [status, setStatus] = useState('off');
  const [condition, setCondition] = useState(null);
  const audio = useRef(null);
  const enabled = status === 'on' || status === 'starting';
  const { lower, upper } = reference;

  useLayoutEffect(() => () => {
    const current = audio.current;
    audio.current = null;
    current?.disable();
  }, []);

  async function toggle() {
    if (audio.current) {
      const current = audio.current;
      audio.current = null;
      current.disable();
      setStatus('off');
      return;
    }
    function unavailable() {
      if (audio.current !== device) return;
      audio.current = null;
      setStatus('unavailable');
    }
    const device = createFcWarningAudio({ onUnavailable: unavailable });
    audio.current = device;
    setStatus('starting');
    const ready = await device.enable();
    if (audio.current !== device) return;
    if (ready) setStatus('on');
    else unavailable();
  }

  useLayoutEffect(() => {
    const alert = monitor.update({ context, reference, snapshot, monitoring: status === 'on' && monitoring && Boolean(audio.current) });
    const side = monitor.getConfirmedSide();
    const recovering = side && snapshot.value >= lower && snapshot.value <= upper;
    if (alert) audio.current?.play();
    if (!side || recovering) audio.current?.stop();
    setCondition(recovering ? 'recovering' : side);
  }, [context, lower, upper, reference, monitoring, snapshot, monitor, status]);

  let label = replay ? 'Aviso de la grabación' : 'Aviso fuera de rango';
  if (status === 'unavailable') label = 'Sonido no disponible. Vuelve a intentarlo.';
  else if (condition === 'recovering') label = `${replay ? 'Grabación · ' : ''}Confirmando vuelta al rango`;
  else if (condition) {
    const limit = condition === 'high' ? `por encima de ${upper}` : `por debajo de ${lower}`;
    label = `${replay ? 'Grabación · ' : ''}FC ${limit} lpm`;
  }
  return <div className="fc-sound-row">
    <span role="status" className="fc-sound-status">{label}</span>
    <button type="button" className="control-button fc-sound-toggle" data-enabled={enabled}
      aria-busy={status === 'starting'} onClick={toggle}>
      <Icon name={enabled ? 'sound' : 'muted'} size={16} />
      {enabled ? 'Desactivar sonido' : 'Activar sonido'}
    </button>
  </div>;
}
