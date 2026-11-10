// E5-D: independent 10/10 RAW consumer. Shares original ingress with V3,
// never its preparation, selected duration, visual buffer or arrival clock.
import { canonicalJson, sha256Hex } from './analyticalIdentity.js';
import { createAnalyticalConsumer } from './analyticalConsumer.js';
import { V3_DEFAULT_TEMPORAL_REF } from './v3TemporalPolicy.js';
const clone = value => JSON.parse(JSON.stringify(value));
const pick = (object, keys) => Object.fromEntries(keys.map(key => [key, object?.[key] ?? null]));
export function createExpertDeviceProducer({ onWindow } = {}) {
  let current = null, descriptor = null;
  const consumer = createAnalyticalConsumer({ temporalPolicyRef: V3_DEFAULT_TEMPORAL_REF,
    onWindow(window) {
      const raw = current?.signal;
      if (!raw || !['live', 'capture_replay'].includes(window.identity?.source_type)) return;
      const guard = (tick, index, value) => ({ time_tick: tick, source_index: index, value,
        source_ref: window.source_ref, signal_epoch_id: window.signal_epoch_id, clock_id: window.clock_id });
      const rightIndex = raw.samples?.time_ticks?.findIndex(tick => tick >= window.end_tick) ?? -1;
      const antecedent = window.own_preparation_context?.antecedent;
      const input = { ...window,
        window_id: `e5d-device-window:sha256:${sha256Hex(canonicalJson([window.source_ref, window.signal_epoch_id, window.clock_id, window.channel_ref, window.start_tick, window.end_tick, window.temporal_policy_ref]))}`,
        data_complete_until_tick: rightIndex >= 0 ? raw.samples.time_ticks[rightIndex] : raw.samples?.time_ticks?.at(-1) ?? null,
        device_identity: deviceIdentity(raw),
        left_context: antecedent ? guard(antecedent.tick, antecedent.index, antecedent.value) : null,
        right_context: rightIndex >= 0 ? guard(raw.samples.time_ticks[rightIndex], raw.samples.source_indices?.[rightIndex], raw.samples.values[rightIndex]) : null };
      onWindow?.(input);
    }
  });
  function deviceIdentity(signal) {
    return { ...pick(signal?.identity, ['device_id', 'device_session_id', 'firmware_build_id']),
      capture_sha256: signal?.identity?.source_type === 'capture_replay'
        ? signal.provenance?.artifact_hashes?.csv_text_utf8 ?? null : null };
  }
  const getSource = () => {
    const state = consumer.getState();
    if (!descriptor || state.source_ref !== descriptor.source_ref || state.signal_epoch_id !== descriptor.signal_epoch_id) return null;
    return { ...clone(descriptor), execution_id: state.execution_id,
      start_tick: state.window_policy?.grid_origin_tick, cursor_tick: state.data_complete_until_tick,
      end_of_source: state.end_of_source };
  };
  return {
    ingest(delivery) {
      // Retained broker messages are not a new acquisition. Do not use their
      // values, timestamps or metadata to establish the committee's context.
      if (delivery?.retained === true || delivery?.signal?.provenance?.retained === true) return consumer.getState();
      current = delivery;
      const signal = delivery?.signal;
      const result = consumer.ingest(delivery);
      if (signal && ['live', 'capture_replay'].includes(signal.identity?.source_type)) descriptor = {
        source_type: signal.identity.source_type, source_ref: signal.identity.source_id,
        signal_epoch_id: signal.signal_epoch_id, clock_id: signal.timebase?.clock_id,
        channel_ref: signal.channel?.channel_id, channel: clone(signal.channel), timebase: clone(signal.timebase),
        ticks_per_second: signal.timebase?.ticks_per_second, grid_origin_tick: signal.timebase?.grid_origin_tick,
        device_identity: deviceIdentity(signal), nominal_sampling_rate_hz: signal.nominal_sampling_rate_hz
      };
      current = null;
      return result.state;
    },
    beginExecution(options) { descriptor = null; current = null; return consumer.beginExecution(options); },
    finish(readerState) { current = null; return consumer.finish(readerState); },
    getSource, getState: consumer.getState, dispose: consumer.dispose
  };
}
