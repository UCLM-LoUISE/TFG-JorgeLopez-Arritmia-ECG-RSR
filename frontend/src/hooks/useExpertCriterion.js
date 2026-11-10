import { useEffect, useRef, useState } from 'react';
import { createExpertCriterion, EXPERT_API } from '../lib/expertCriterion.js';
import { requestResearchJson } from '../lib/apiConfig.js';

export function useExpertCriterion() {
  const mounted = useRef(true), client = useRef(null);
  const [snapshot, setSnapshot] = useState(null);
  if (!client.current) client.current = createExpertCriterion({
    // STOP has a small body and must be allowed to leave the page even when
    // the browser is navigating away. Never keep signal windows alive.
    call: (route, options) => requestResearchJson(`${EXPERT_API}${route}`, { ...options,
      keepalive: options.method === 'DELETE', timeoutMs: 60000, maxResponseBytes: 2 * 1024 * 1024 }),
    onChange: next => { if (mounted.current) setSnapshot(next); }
  });
  useEffect(() => {
    mounted.current = true; client.current.mount();
    // React cleanup does not run when a tab is closed or navigated away.
    // The client retains its exact session identity and shares pending STOP.
    const leavePage = () => { mounted.current = false; client.current.dispose('closed'); };
    const showPage = () => {
      mounted.current = true; client.current.mount(); setSnapshot(client.current.getState());
    };
    globalThis.addEventListener?.('pagehide', leavePage);
    globalThis.addEventListener?.('pageshow', showPage);
    return () => {
      globalThis.removeEventListener?.('pagehide', leavePage);
      globalThis.removeEventListener?.('pageshow', showPage);
      mounted.current = false; client.current.dispose();
    };
  }, []);
  return { ...(snapshot || client.current.getState()), prepare: client.current.prepare, start: client.current.start, stop: client.current.stop, resetSource: client.current.resetSource,
    submit: client.current.submit, finish: client.current.finish };
}
