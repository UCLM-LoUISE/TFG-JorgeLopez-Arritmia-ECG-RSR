import { useLayoutEffect, useRef, useState } from 'react';
import { createFcVisualRetention, resolveFcValidity } from '../lib/fcVisualRetention.js';

/** Only the FC view subscribes to this clock. No acquisition/IA dependencies. */
export function useFcVisualRetention(input, periodMs, wallNow = Date.now()) {
  const controller = useRef(null);
  const [held, setHeld] = useState(null);
  useLayoutEffect(() => {
    const current = createFcVisualRetention({ onChange: setHeld });
    controller.current = current;
    const visible = () => { if (!document.hidden) current.revalidate(); };
    document.addEventListener('visibilitychange', visible);
    return () => {
      current.dispose();
      document.removeEventListener('visibilitychange', visible);
      controller.current = null;
    };
  }, []);
  useLayoutEffect(() => { controller.current?.update(input, periodMs); });
  // Gate during render too: a prior context/profile can never paint one frame.
  const checkedAt = Math.max(wallNow, Date.now());
  const valid = resolveFcValidity(input, checkedAt).valid;
  return { snapshot: !valid ? null : held?.contextKey === input.contextKey ? held : input.snapshot, checkedAt };
}
