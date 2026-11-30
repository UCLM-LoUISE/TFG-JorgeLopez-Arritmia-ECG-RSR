#ifndef ACQUISITION_DIAGNOSTICS_H
#define ACQUISITION_DIAGNOSTICS_H

#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

#ifndef ECG_ACQUISITION_DIAGNOSTICS
#define ECG_ACQUISITION_DIAGNOSTICS 0
#endif
#if ECG_ACQUISITION_DIAGNOSTICS != 0 && ECG_ACQUISITION_DIAGNOSTICS != 1
#error "ECG_ACQUISITION_DIAGNOSTICS must be 0 or 1"
#endif

namespace EcgInstrumentation {

// acq108/1. Arrays are positional; units are explicit in their names below.
// Current transport identity and previous completed identity are independent.
// One completed record is cached: consecutive failures and the capture tail
// can leave unreported attempts. No ACK, exhaustive trace or physical result.
enum PreviousField {
  P_EPOCH, P_ID, P_START_MS, P_END_MS, P_START_US, P_END_US,
  P_TOTAL_US, P_PREPARE_US, P_SERIALIZE_US, P_PUBLISH_US,
  P_PUBLISH_CALLED, P_PUBLISH_OK, P_BATCH_SIZE, P_FIRST_INDEX, P_LAST_INDEX,
  P_QUEUE_BEFORE, P_QUEUE_AFTER, P_DISCARD_BEFORE, P_DISCARD_AFTER,
  P_DISCARD_DELTA, P_OLDEST_BEFORE_MS, P_OLDEST_AFTER_MS,
  P_FREE_BEFORE, P_FREE_AFTER, P_LARGEST_BEFORE, P_LARGEST_AFTER,
  P_FRAGMENTATION_BEFORE_PCT, P_FRAGMENTATION_AFTER_PCT,
  P_MIN_OBSERVED_FREE, P_READS_DURING_ATTEMPT, P_HEAP_SNAPSHOT_US,
  PREVIOUS_FIELD_COUNT
};
enum Service { WIFI_HANDLER, NTP_HANDLER, MQTT_CONNECT_CALL, MQTT_LOOP_CALL, SERVICE_COUNT };
// acquisition: read_count, last_read_ms|null, last_gap_ms|null, max_gap_ms,
// max_lateness_ms, last_read_call_us, max_read_call_us, nominal_slots_elapsed.
// services (order above): [calls,last_us,max_us,total_us].
// attempts: [started,local_ok,local_fail,publish_not_called].
// All counters/ticks are uint32 modular. Durations use unsigned end-start and
// require an interval shorter than one micros() cycle (~71.58 min).
constexpr size_t MAX_ACQUISITION_DIAGNOSTICS_JSON_ADDITION_BYTES =
  sizeof(",\"acquisition_diagnostics\":{\"schema\":\"acq108/1\",\"publish_attempt_id\":,"
         "\"attempt_epoch\":,\"previous\":,\"acquisition\":,\"services\":,\"attempts\":}") - 1
  + 2 * 10
  + (2 + (PREVIOUS_FIELD_COUNT - 1) + PREVIOUS_FIELD_COUNT * 10)
  + (2 + 7 + 8 * 10)
  + (2 + (SERVICE_COUNT - 1) + SERVICE_COUNT * (2 + 3 + 4 * 10))
  + (2 + 3 + 4 * 10);

struct HeapSnapshot {
  uint32_t freeBytes = 0;
  uint32_t largestBlock = 0;
  uint8_t fragmentationPct = 0;
  bool freeAvailable = false;
  bool largestAvailable = false;
  bool fragmentationAvailable = false;
};

struct AttemptRecord {
  uint32_t fields[PREVIOUS_FIELD_COUNT] = {};
  uint32_t nullMask = (1UL << P_PUBLISH_OK) | (1UL << P_FIRST_INDEX) | (1UL << P_LAST_INDEX)
    | (1UL << P_OLDEST_BEFORE_MS) | (1UL << P_OLDEST_AFTER_MS)
    | (1UL << P_FREE_BEFORE) | (1UL << P_FREE_AFTER)
    | (1UL << P_LARGEST_BEFORE) | (1UL << P_LARGEST_AFTER)
    | (1UL << P_FRAGMENTATION_BEFORE_PCT) | (1UL << P_FRAGMENTATION_AFTER_PCT)
    | (1UL << P_MIN_OBSERVED_FREE);
  void set(PreviousField field, uint32_t value) {
    fields[field] = value;
    nullMask &= ~(1UL << field);
  }
  bool isNull(PreviousField field) const { return (nullMask & (1UL << field)) != 0; }
  void setNull(PreviousField field) { nullMask |= (1UL << field); }
};

class AcquisitionDiagnostics {
 public:
  explicit AcquisitionDiagnostics(uint32_t (*clockUs)(), uint32_t firstId = 1,
                                  uint32_t firstEpoch = 0)
    : clockUs_(clockUs), nextId_(firstId), nextEpoch_(firstEpoch) {}

  template <typename Queue>
  void beginAttempt(const Queue& queue, uint32_t nowMs, uint32_t nowUs) {
    current_ = AttemptRecord();
    current_.set(P_ID, nextId_);
    current_.set(P_EPOCH, nextEpoch_);
    if (++nextId_ == 0) ++nextEpoch_;
    ++attempts_[0];
    current_.set(P_START_MS, nowMs);
    current_.set(P_START_US, nowUs);
    current_.set(P_QUEUE_BEFORE, static_cast<uint32_t>(queue.size()));
    current_.set(P_DISCARD_BEFORE, queue.droppedSamples());
    if (queue.size()) current_.set(P_OLDEST_BEFORE_MS, nowMs - queue.at(0).time_ms);
    readsAtStart_ = queue.nextIndex();
  }

  void heapBefore(const HeapSnapshot& snapshot, uint32_t costUs) {
    applyHeap(snapshot, false);
    current_.fields[P_HEAP_SNAPSHOT_US] += costUs;
  }
  void heapAfter(const HeapSnapshot& snapshot, uint32_t costUs) {
    applyHeap(snapshot, true);
    current_.fields[P_HEAP_SNAPSHOT_US] += costUs;
  }

  template <typename Queue>
  void prepareBatch(const Queue& queue, size_t maximum) {
    const uint32_t start = clockUs_();
    const size_t count = queue.size() < maximum ? queue.size() : maximum;
    current_.set(P_BATCH_SIZE, static_cast<uint32_t>(count));
    if (count) {
      current_.set(P_FIRST_INDEX, queue.at(0).sample_index);
      current_.set(P_LAST_INDEX, queue.at(count - 1).sample_index);
    }
    current_.set(P_PREPARE_US, clockUs_() - start);
  }
  void serializationStarted() { phaseStartUs_ = clockUs_(); }
  void serializationFinished(size_t count) {
    current_.set(P_SERIALIZE_US, clockUs_() - phaseStartUs_);
    current_.set(P_BATCH_SIZE, static_cast<uint32_t>(count));
    if (!count) {
      current_.setNull(P_FIRST_INDEX);
      current_.setNull(P_LAST_INDEX);
    }
  }
  void publishStarted() {
    current_.set(P_PUBLISH_CALLED, 1);
    phaseStartUs_ = clockUs_();
  }
  void publishFinished(bool accepted) {
    current_.set(P_PUBLISH_US, clockUs_() - phaseStartUs_);
    current_.set(P_PUBLISH_OK, accepted ? 1 : 0);
  }

  template <typename Queue>
  void completeAttempt(const Queue& queue, uint32_t nowMs, uint32_t nowUs) {
    current_.set(P_END_MS, nowMs);
    current_.set(P_END_US, nowUs);
    current_.set(P_TOTAL_US, nowUs - current_.fields[P_START_US]);
    current_.set(P_QUEUE_AFTER, static_cast<uint32_t>(queue.size()));
    current_.set(P_DISCARD_AFTER, queue.droppedSamples());
    current_.set(P_DISCARD_DELTA, queue.droppedSamples() - current_.fields[P_DISCARD_BEFORE]);
    current_.set(P_READS_DURING_ATTEMPT, queue.nextIndex() - readsAtStart_);
    if (queue.size()) current_.set(P_OLDEST_AFTER_MS, nowMs - queue.at(0).time_ms);
    if (hasHeapMinimum_) current_.set(P_MIN_OBSERVED_FREE, minObservedFree_);
    if (!current_.fields[P_PUBLISH_CALLED]) ++attempts_[3];
    else if (current_.fields[P_PUBLISH_OK]) ++attempts_[1];
    else ++attempts_[2];
    previous_ = current_;
    hasPrevious_ = true;
  }

  // Called only for a real ADC call, never for an unexecuted nominal slot.
  // Constant work; no heap query, allocation, serial output or yield here.
  void observeAcquisition(uint32_t timeMs, uint32_t readCallUs, uint32_t nominalIntervalMs) {
    if (hasRead_) {
      const uint32_t gap = timeMs - acquisition_[1];
      acquisition_[2] = gap;
      hasGap_ = true;
      if (gap > acquisition_[3]) acquisition_[3] = gap;
      const uint32_t lateness = gap > nominalIntervalMs ? gap - nominalIntervalMs : 0;
      if (lateness > acquisition_[4]) acquisition_[4] = lateness;
      if (nominalIntervalMs) acquisition_[7] += gap / nominalIntervalMs;
      // Elapsed slots, NOT lost ADC samples.
    }
    ++acquisition_[0];
    acquisition_[1] = timeMs;
    acquisition_[5] = readCallUs;
    if (readCallUs > acquisition_[6]) acquisition_[6] = readCallUs;
    hasRead_ = true;
  }
  void observeService(Service service, uint32_t durationUs) {
    uint32_t* values = services_[service];
    ++values[0];
    values[1] = durationUs;
    if (durationUs > values[2]) values[2] = durationUs;
    values[3] += durationUs;
  }

  const AttemptRecord& previous() const { return previous_; }
  bool hasPrevious() const { return hasPrevious_; }
  uint32_t attemptId() const { return current_.fields[P_ID]; }
  uint32_t attemptEpoch() const { return current_.fields[P_EPOCH]; }

  // Append directly into the existing payload; no second JSON buffer.
  size_t append(char* payload, size_t capacity, size_t used) const {
    JsonWriter writer(payload, capacity, used);
    writer.literal(",\"acquisition_diagnostics\":{\"schema\":\"acq108/1\",\"publish_attempt_id\":");
    writer.number(attemptId());
    writer.literal(",\"attempt_epoch\":"); writer.number(attemptEpoch());
    writer.literal(",\"previous\":");
    if (!hasPrevious_) writer.literal("null");
    else {
      writer.literal("[");
      for (size_t i = 0; i < PREVIOUS_FIELD_COUNT; ++i) {
        if (i) writer.literal(",");
        if (previous_.isNull(static_cast<PreviousField>(i))) writer.literal("null");
        else if (i == P_PUBLISH_CALLED || i == P_PUBLISH_OK)
          writer.literal(previous_.fields[i] ? "true" : "false");
        else writer.number(previous_.fields[i]);
      }
      writer.literal("]");
    }
    writer.literal(",\"acquisition\":[");
    for (size_t i = 0; i < 8; ++i) {
      if (i) writer.literal(",");
      if ((i == 1 && !hasRead_) || (i == 2 && !hasGap_)) writer.literal("null");
      else writer.number(acquisition_[i]);
    }
    writer.literal("],\"services\":[");
    for (size_t i = 0; i < SERVICE_COUNT; ++i) {
      if (i) writer.literal(",");
      writer.literal("[");
      for (size_t j = 0; j < 4; ++j) {
        if (j) writer.literal(",");
        writer.number(services_[i][j]);
      }
      writer.literal("]");
    }
    writer.literal("],\"attempts\":[");
    for (size_t i = 0; i < 4; ++i) {
      if (i) writer.literal(",");
      writer.number(attempts_[i]);
    }
    writer.literal("]}");
    return writer.result();
  }

 private:
  class JsonWriter {
   public:
    JsonWriter(char* buffer, size_t capacity, size_t used)
      : buffer_(buffer), capacity_(capacity), used_(used) {}
    void literal(const char* value) { write("%s", value); }
    void number(uint32_t value) { write("%lu", static_cast<unsigned long>(value)); }
    size_t result() const { return failed_ ? 0 : used_; }
   private:
    template <typename Value>
    void write(const char* format, Value value) {
      if (failed_ || used_ >= capacity_) { failed_ = true; return; }
      const int written = snprintf(buffer_ + used_, capacity_ - used_, format, value);
      if (written < 0 || static_cast<size_t>(written) >= capacity_ - used_) {
        failed_ = true; return;
      }
      used_ += static_cast<size_t>(written);
    }
    char* buffer_;
    size_t capacity_;
    size_t used_;
    bool failed_ = false;
  };

  void applyHeap(const HeapSnapshot& snapshot, bool after) {
    if (snapshot.freeAvailable) {
      current_.set(after ? P_FREE_AFTER : P_FREE_BEFORE, snapshot.freeBytes);
      if (!hasHeapMinimum_ || snapshot.freeBytes < minObservedFree_)
        minObservedFree_ = snapshot.freeBytes;
      hasHeapMinimum_ = true;
    }
    if (snapshot.largestAvailable)
      current_.set(after ? P_LARGEST_AFTER : P_LARGEST_BEFORE, snapshot.largestBlock);
    if (snapshot.fragmentationAvailable)
      current_.set(after ? P_FRAGMENTATION_AFTER_PCT : P_FRAGMENTATION_BEFORE_PCT,
                   snapshot.fragmentationPct);
  }

  uint32_t (*clockUs_)();
  uint32_t nextId_;
  uint32_t nextEpoch_;
  AttemptRecord current_;
  AttemptRecord previous_;
  uint32_t acquisition_[8] = {};
  uint32_t services_[SERVICE_COUNT][4] = {};
  uint32_t attempts_[4] = {};
  uint32_t readsAtStart_ = 0;
  uint32_t phaseStartUs_ = 0;
  uint32_t minObservedFree_ = 0;
  bool hasHeapMinimum_ = false;
  bool hasPrevious_ = false;
  bool hasRead_ = false;
  bool hasGap_ = false;
};

} // namespace EcgInstrumentation
#endif
