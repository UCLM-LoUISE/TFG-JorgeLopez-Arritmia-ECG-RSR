import { useEffect, useRef, useState } from 'react';
import { createExpertCriterion, EXPERT_API } from '../lib/expertCriterion.js';
import { requestResearchJson } from '../lib/apiConfig.js';

export function useExpertCriterion() {
  const mounted = useRef(true), client = useRef(null);
  const [snapshot, setSnapshot] = useState(null);
  if (!client.current) client.current = createExpertCriterion({
    call: (route, options) => requestResearchJson(`${EXPERT_API}${route}`, { ...options, timeoutMs: 60000, maxResponseBytes: 2 * 1024 * 1024 }),
    onChange: next => { if (mounted.current) setSnapshot(next); }
  });
  useEffect(() => { mounted.current = true; client.current.mount(); return () => { mounted.current = false; client.current.dispose(); }; }, []);
  return { ...(snapshot || client.current.getState()), start: client.current.start, stop: client.current.stop,
    submit: client.current.submit, finish: client.current.finish };
}
