import { useEffect, useRef, useState } from 'react';
import { createExpertSourceReadiness, expertSourceReadinessPresentation } from '../lib/expertSourceReadiness.js';
import { requestResearchJson } from '../lib/apiConfig.js';
import { EXPERT_API } from '../lib/expertCriterion.js';

export function useExpertSourceReadiness(descriptor, enabled) {
  const [snapshot, setSnapshot] = useState(null), client = useRef(null);
  if (!client.current) client.current = createExpertSourceReadiness({
    call: (route, options) => requestResearchJson(`${EXPERT_API}${route}`, { ...options, maxResponseBytes: 32768 }),
    onChange: setSnapshot,
  });
  const key = JSON.stringify(descriptor);
  useEffect(() => {
    if (enabled) void client.current.check(JSON.parse(key));
    return () => client.current.cancel();
  }, [key, enabled]);
  const current = snapshot && JSON.stringify(snapshot.source) === key ? snapshot : null;
  return expertSourceReadinessPresentation(descriptor, current?.response, current?.status || 'checking');
}
