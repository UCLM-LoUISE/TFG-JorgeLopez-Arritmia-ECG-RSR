import { useState } from 'react';
import { DEFAULT_FC_REFERENCE } from '../lib/heartRatePresentation.js';

// The recording token is the parser's first sample object, shared across play,
// pause and seeks but newly allocated on every load, even for the same filename.
export function useFcReference(source, identity) {
  const [settings, setSettings] = useState(() => ({
    source, identity, revision: 0, sessionRevision: 0, reference: DEFAULT_FC_REFERENCE
  }));
  let current = settings;
  const sourceChanged = source !== settings.source;
  if (sourceChanged || (identity !== null && identity !== settings.identity)) {
    // A range prepared before the first observation belongs to the incoming
    // session. Once identified, the next subject/session starts at the default.
    const newSession = sourceChanged || settings.identity !== null;
    current = {
      source, identity, revision: settings.revision + 1,
      sessionRevision: settings.sessionRevision + Number(newSession),
      reference: newSession ? DEFAULT_FC_REFERENCE : settings.reference
    };
    setSettings(current);
  }

  function save(reference) {
    setSettings(previous => previous.revision === current.revision ? { ...previous, reference } : previous);
  }
  return { reference: current.reference, context: current.revision, sessionRevision: current.sessionRevision, save };
}
