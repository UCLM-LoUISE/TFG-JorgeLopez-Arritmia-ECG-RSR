import { useEffect, useRef, useState } from 'react';
import { createLibraryReplay, librarySeekTick } from '../lib/mitbihLibrary.js';
import { createDemoController } from '../lib/mitbihDemo.js';
import { requestResearchJson } from '../lib/apiConfig.js';

export function useMitbihLibrary({ enabled, onWindow, onReset, onExpertWindow, onExpertReset, temporalPolicyRef }) {
  const callbacks = useRef({onWindow,onReset,onExpertWindow,onExpertReset}); callbacks.current={onWindow,onReset,onExpertWindow,onExpertReset};
  const mounted = useRef(false), ref = useRef(null);
  const demoRef = useRef(null);
  const [demoState, setDemoState] = useState(null);
  if (!demoRef.current) demoRef.current = createDemoController({call: (route, options) => requestResearchJson(`/api/inference/demo${route}`, {...options, timeoutMs:35000}), onChange: state => {if(mounted.current)setDemoState(state);}});
  const [snapshot, setSnapshot] = useState(null);
  if (!ref.current) ref.current = createLibraryReplay({
    onWindow: window => demoRef.current.window(window), onAnalyticalWindow: window => callbacks.current.onWindow?.(window),
    onExpertWindow: window => callbacks.current.onExpertWindow?.(window),
    onReset: reason => {
      if (reason === 'pause') demoRef.current.cancel();
      else demoRef.current.resetSource();
      callbacks.current.onExpertReset?.(reason);
      // Pausing stops page reads and discards only the incomplete accumulator.
      // Already submitted closed windows keep their original support/history,
      // just as in CSV replay. Source/seek/unmount still invalidate responses.
      if (reason !== 'pause') callbacks.current.onReset?.('library_source_or_seek');
    },
    readPage: (request, options) => requestResearchJson('/api/replay/library/page', { ...options, method: 'POST', body: JSON.stringify(request), timeoutMs: 12000, maxResponseBytes: 2 * 1024 * 1024 }),
    onChange: state => { if (mounted.current) setSnapshot(state); }
  });
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; ref.current.cancel(); }; }, []);
  useEffect(() => { if (temporalPolicyRef) ref.current.setTemporalPolicy(temporalPolicyRef); }, [temporalPolicyRef]);
  useEffect(() => {
    if (!enabled) { ref.current.pause(); demoRef.current.resetSource(); return undefined; }
    void demoRef.current.refresh();
    let last = performance.now();
    const timer = setInterval(() => { const current = performance.now(); ref.current.checkExpiry(); void ref.current.advance(current - last); last = current; }, 50);
    return () => { clearInterval(timer); ref.current.pause(); };
  }, [enabled]);
  const stream = snapshot || ref.current.getState();
  const tick = () => ref.current.getState().replayState.currentTimeMs * .36;
  return { ...stream, demo: demoState || demoRef.current.getState(), activateDemo: demoRef.current.activate,
    deactivateDemo: demoRef.current.cancel, resetDemo: demoRef.current.resetSource, refreshDemo: demoRef.current.refresh,
    load: ref.current.load, cancelPendingLoad: ref.current.cancel,
    play: ref.current.play, pause: ref.current.pause, setSpeed: ref.current.setSpeed, clearSamples: ref.current.clearVisual,
    restart: () => ref.current.seek(ref.current.getState().playbackRange?.start_tick || 0),
    seekToPercent: value => {
      const tick=librarySeekTick(value,ref.current.getState().playbackRange);
      if(tick!==null)return ref.current.seek(tick);
    },
    skipByMs: value => ref.current.seek(tick() + Number(value) * .36) };
}
