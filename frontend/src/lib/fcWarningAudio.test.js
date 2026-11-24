import test from 'node:test';
import assert from 'node:assert/strict';
import { createFcWarningAudio } from './fcWarningAudio.js';

function audioNode() {
  return {
    outputs: new Set(),
    connect(destination) { this.outputs.add(destination); return destination; },
    disconnect() { this.outputs.clear(); }
  };
}

function audioFixture(t) {
  const contexts = [];
  const original = Object.getOwnPropertyDescriptor(globalThis, 'AudioContext');
  class FakeContext {
    state = 'suspended';
    currentTime = 7;
    destination = {};
    voices = [];
    gains = [];
    constructor() { contexts.push(this); }
    async resume() { this.state = 'running'; }
    async close() { this.state = 'closed'; }
    createOscillator() {
      const oscillator = {
        ...audioNode(), pitches: [], stops: [],
        start(time) { this.startTime = time; }, stop(time) { this.stops.push(time); }
      };
      oscillator.frequency = { setValueAtTime: (...args) => oscillator.pitches.push(args) };
      this.voices.push(oscillator);
      return oscillator;
    }
    createGain() {
      const gain = { ...audioNode(), levels: [] };
      gain.gain = {
        setValueAtTime: (...args) => gain.levels.push(args),
        linearRampToValueAtTime: (...args) => gain.levels.push(args)
      };
      this.gains.push(gain);
      return gain;
    }
  }
  Object.defineProperty(globalThis, 'AudioContext', { configurable: true, value: FakeContext });
  t.after(() => {
    if (original) Object.defineProperty(globalThis, 'AudioContext', original);
    else delete globalThis.AudioContext;
  });
  return { contexts, FakeContext };
}

test('preparation is silent, then the two soft pulses are scheduled on the audio clock', async t => {
  const { contexts } = audioFixture(t);
  const sound = createFcWarningAudio();
  assert.equal(contexts.length, 0);
  assert.equal(sound.play(), false);
  assert.equal(await sound.enable(), true);
  assert.equal(await sound.enable(), true);
  assert.equal(contexts.length, 1);
  const [context] = contexts;
  assert.equal(context.voices.length, 0);
  assert.equal(sound.play(), true);
  const [voice] = context.voices;
  const [gain] = context.gains;
  assert.equal(voice.outputs.size, 1);
  assert.ok(voice.outputs.has(gain), 'the oscillator feeds the gain node');
  assert.equal(gain.outputs.size, 1);
  assert.ok(gain.outputs.has(context.destination), 'the gain feeds the audio output');
  assert.equal(voice.pitches.length, 2);
  assert.ok(voice.startTime >= context.currentTime);
  const levels = gain.levels.map(([level]) => level);
  assert.deepEqual(levels, [0, 0.12, 0.09, 0, 0, 0.12, 0.09, 0]);
  assert.ok(gain.levels[4][1] - gain.levels[3][1] > 0.1);
  assert.ok(Math.abs(voice.stops[0] - voice.startTime - 0.5) < 1e-6);
  voice.onended();
  assert.equal(voice.outputs.size, 0);
  assert.equal(gain.outputs.size, 0);
  sound.disable();
});

test('stop cancels the whole cue and disabling closes the context until the next gesture', async t => {
  const { contexts } = audioFixture(t);
  const sound = createFcWarningAudio();
  await sound.enable();
  sound.play();
  sound.stop();
  const [first] = contexts;
  assert.equal(first.voices[0].outputs.size, 0);
  assert.equal(first.voices[0].stops.at(-1), undefined);
  assert.equal(first.gains[0].outputs.size, 0);
  assert.equal(first.state, 'running');
  assert.equal(sound.play(), true);
  sound.disable();
  assert.equal(first.voices[1].outputs.size, 0);
  assert.equal(first.gains[1].outputs.size, 0);
  assert.equal(first.state, 'closed');
  assert.equal(sound.play(), false);
  assert.equal(await sound.enable(), true);
  assert.equal(contexts.length, 2);
  sound.disable();
});

test('only one output voice remains connected even if two cues are requested together', async t => {
  const { contexts } = audioFixture(t);
  const sound = createFcWarningAudio();
  await sound.enable();
  assert.equal(sound.play(), true);
  assert.equal(sound.play(), true);
  const [context] = contexts;
  assert.equal(context.voices.length, 2);
  assert.equal(context.voices[0].outputs.size, 0);
  assert.equal(context.gains[0].outputs.size, 0);
  assert.ok(context.voices[1].outputs.has(context.gains[1]));
  assert.ok(context.gains[1].outputs.has(context.destination));
  sound.disable();
  assert.equal(context.voices[1].outputs.size, 0);
  assert.equal(context.gains[1].outputs.size, 0);
});

test('suspension clears the active cue and reports unavailability once', async t => {
  const { contexts } = audioFixture(t);
  let unavailable = 0;
  const sound = createFcWarningAudio({ onUnavailable: () => { unavailable++; } });
  await sound.enable();
  sound.play();
  const [context] = contexts;
  context.state = 'suspended';
  context.onstatechange();
  assert.equal(context.voices[0].outputs.size, 0);
  assert.equal(context.gains[0].outputs.size, 0);
  assert.equal(context.state, 'closed');
  assert.equal(unavailable, 1);
  assert.equal(sound.play(), false);
  assert.equal(unavailable, 1);
});

test('denied or cancelled activation does not re-arm the audio', async t => {
  const { contexts, FakeContext } = audioFixture(t);
  const sound = createFcWarningAudio();
  FakeContext.prototype.resume = async () => { throw new Error('blocked'); };
  assert.equal(await sound.enable(), false);
  assert.equal(contexts[0].state, 'closed');
  let finishResume;
  FakeContext.prototype.resume = () => new Promise(resolve => { finishResume = resolve; });
  const pending = sound.enable();
  sound.disable();
  finishResume();
  assert.equal(await pending, false);
  assert.equal(contexts[1].state, 'closed');
  assert.equal(sound.play(), false);
});
