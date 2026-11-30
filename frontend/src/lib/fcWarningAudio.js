// One oscillator plays a short two-note cue for either direction of excursion.
// All times are relative to the audio clock in seconds.
const NOTES = [
  { offset: 0, frequency: 640, duration: 0.17 },
  { offset: 0.28, frequency: 760, duration: 0.22 }
];

export function createFcWarningAudio({ onUnavailable } = {}) {
  let context = null;
  let voice = null;

  function stop() {
    if (!voice) return;
    const { oscillator, gain } = voice;
    voice = null;
    oscillator.onended = null;
    gain.disconnect();
    oscillator.disconnect();
    // A scheduling error can leave an oscillator allocated but not started.
    try { oscillator.stop(); } catch { /* Already stopped or never started. */ }
  }

  function disable() {
    stop();
    const audio = context;
    context = null;
    if (!audio) return;
    audio.onstatechange = null;
    if (audio.state !== 'closed') audio.close().catch(() => {});
  }

  function unavailable() {
    disable();
    onUnavailable?.();
  }

  // Called synchronously from a user gesture. Opening the context emits no cue.
  async function enable() {
    if (context?.state === 'running' && context.onstatechange) return true;
    disable();
    let audio;
    let timeout;
    try {
      const Audio = globalThis.AudioContext || globalThis.webkitAudioContext;
      if (!Audio) return false;
      audio = new Audio();
      context = audio;
      if (audio.state !== 'running') {
        // A blocked resume may remain pending rather than rejecting.
        await Promise.race([
          audio.resume(),
          new Promise((_, reject) => {
            timeout = setTimeout(() => reject(new Error('Audio activation timed out')), 2500);
          })
        ]);
      }
      if (context !== audio) return false;
      if (audio.state !== 'running') {
        disable();
        return false;
      }
      audio.onstatechange = () => {
        if (context === audio && audio.state !== 'running') unavailable();
      };
      return true;
    } catch {
      if (context === audio) disable();
      return false;
    } finally {
      clearTimeout(timeout);
    }
  }

  function play() {
    if (!context) return false;
    if (context.state !== 'running') {
      unavailable();
      return false;
    }
    try {
      stop();
      const oscillator = context.createOscillator();
      const gain = context.createGain();
      voice = { oscillator, gain };
      oscillator.type = 'sine';
      oscillator.connect(gain);
      gain.connect(context.destination);
      const start = context.currentTime + 0.012;
      let end;
      for (const note of NOTES) {
        const onset = start + note.offset;
        end = onset + note.duration;
        oscillator.frequency.setValueAtTime(note.frequency, onset);
        gain.gain.setValueAtTime(0, onset);
        gain.gain.linearRampToValueAtTime(0.12, onset + 0.018);
        gain.gain.linearRampToValueAtTime(0.09, end - 0.045);
        gain.gain.linearRampToValueAtTime(0, end);
      }
      oscillator.onended = () => {
        oscillator.disconnect();
        gain.disconnect();
        if (voice?.oscillator === oscillator) voice = null;
      };
      oscillator.start(start);
      oscillator.stop(end);
      return true;
    } catch {
      unavailable();
      return false;
    }
  }

  return { enable, play, stop, disable };
}
