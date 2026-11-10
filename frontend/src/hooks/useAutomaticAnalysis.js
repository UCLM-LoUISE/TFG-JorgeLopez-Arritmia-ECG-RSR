import { useEffect, useRef, useState } from 'react';
import { automaticAnalysisPhase, createAutomaticAnalysis } from '../lib/automaticAnalysis.js';

const labels = { ready: 'Análisis automático listo', waiting: 'Esperando ECG', preparing: 'Preparando modelo…', starting: 'Iniciando análisis…',
  active: 'Análisis activo', analysing: 'Analizando…', stopping: 'Deteniendo…', stopped: 'Detenido manualmente',
  stop_unconfirmed: 'Parada sin confirmar', finished: 'Fuente finalizada', error: 'Análisis interrumpido',
  incompatible: 'No disponible para esta fuente' };

export function useAutomaticAnalysis(input, actions) {
  const [, render] = useState(0), mounted = useRef(true), latest = useRef(actions), controller = useRef(null);
  latest.current = actions;
  if (!controller.current) controller.current = createAutomaticAnalysis({ changed: () => {
    if (mounted.current) render(value => value + 1);
  } });
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);
  // evaluate is single-flight and deduplicates by producer run, not render.
  useEffect(() => { void controller.current.evaluate(input, latest.current); });
  const state = controller.current.snapshot(), phase = automaticAnalysisPhase(input, state);
  return { ...state, phase, status: labels[phase], canStop: input.eligible || input.active,
    // Called in the successful Play event before the producer's next timer.
    // This avoids missing the first complete support due to passive effect lag.
    advance: () => controller.current.evaluate({ ...input, advancing: true }, latest.current),
    stop: () => controller.current.stop(latest.current),
    resume: () => controller.current.resume(),
    retry: async () => {
      if (input.stopUnconfirmed) return latest.current.retryStop?.();
      await latest.current.retry?.();
      controller.current.resume();
    } };
}
