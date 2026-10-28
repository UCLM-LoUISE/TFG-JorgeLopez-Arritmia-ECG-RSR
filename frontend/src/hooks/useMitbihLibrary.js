import { useEffect, useRef, useState } from 'react';
import { createLibraryReplay } from '../lib/mitbihLibrary.js';
import { createDemoController } from '../lib/mitbihDemo.js';
import { requestResearchJson } from '../lib/apiConfig.js';

export function useMitbihLibrary({ enabled }) {
  const mounted = useRef(false), ref = useRef(null);
  const demoRef = useRef(null);
  const [demoState, setDemoState] = useState(null);
  if (!demoRef.current) demoRef.current = createDemoController({call: (route, options) => requestResearchJson(`/api/inference/demo${route}`, {...options, timeoutMs:35000}), onChange: state => {if(mounted.current)setDemoState(state);}});
  const [snapshot, setSnapshot] = useState(null);
  if (!ref.current) ref.current = createLibraryReplay({
    onWindow: window => demoRef.current.window(window), onReset: () => demoRef.current.cancel(),
    readPage: (request, options) => requestResearchJson('/api/replay/library/page', { ...options, method: 'POST', body: JSON.stringify(request), timeoutMs: 12000, maxResponseBytes: 2 * 1024 * 1024 }),
    onChange: state => { if (mounted.current) setSnapshot(state); }
  });
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; ref.current.cancel(); }; }, []);
  useEffect(() => {
    if (!enabled) { ref.current.pause(); return undefined; }
    void demoRef.current.refresh();
    let last = performance.now();
    const timer = setInterval(() => { const current = performance.now(); ref.current.checkExpiry(); void ref.current.advance(current - last); last = current; }, 50);
    return () => { clearInterval(timer); ref.current.pause(); };
  }, [enabled]);
  const stream = snapshot || ref.current.getState();
  const tick = () => ref.current.getState().replayState.currentTimeMs * .36;
  return { ...stream, demo: demoState || demoRef.current.getState(), activateDemo: demoRef.current.activate, deactivateDemo: demoRef.current.cancel, refreshDemo: demoRef.current.refresh, load: ref.current.load, cancelPendingLoad: ref.current.cancel,
    play: ref.current.play, pause: ref.current.pause, setSpeed: ref.current.setSpeed, clearSamples: ref.current.clearVisual,
    restart: () => ref.current.seek(stream.record?.scope.start_tick || 0),
    seekToPercent: value => ref.current.seek(Math.round(Number(value) / 100 * (stream.record?.scope.end_tick || 0))),
    skipByMs: value => ref.current.seek(tick() + Number(value) * .36) };
}
