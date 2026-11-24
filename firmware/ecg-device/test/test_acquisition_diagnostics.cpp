#include <EcgCore.h>
#include <assert.h>
#ifdef NDEBUG
#error "Acquisition diagnostics tests require assertions. Compile without -DNDEBUG."
#endif
#include <string.h>
#include <iostream>
#include <string>

using namespace EcgCore;
using namespace EcgInstrumentation;

static uint32_t clockTick = 0;
static uint32_t fakeMicros() { clockTick += 3; return clockTick; }

static std::string signalOnly(std::string payload) {
  const size_t position = payload.find(",\"acquisition_diagnostics\":");
  if (position != std::string::npos) payload = payload.substr(0, position) + "}";
  return payload;
}

static HeapSnapshot heap(uint32_t freeBytes, uint32_t largest, uint8_t fragmentation) {
  HeapSnapshot value;
  value.freeBytes = freeBytes;
  value.largestBlock = largest;
  value.fragmentationPct = fragmentation;
  value.freeAvailable = value.largestAvailable = value.fragmentationAvailable = true;
  return value;
}

static void finish(AcquisitionDiagnostics& observer, const SampleQueue& queue,
                   uint32_t timeMs = 50) {
  observer.heapAfter(heap(11000, 7000, 7), 2);
  observer.completeAttempt(queue, timeMs, fakeMicros());
}

static void testControlBytesAndFunctionalEquivalence() {
  SampleQueue control, instrumented;
  for (uint32_t i = 0; i < 20; ++i) {
    control.record(i * 5, static_cast<uint16_t>(i));
    instrumented.record(i * 5, static_cast<uint16_t>(i));
  }
  char plain[PAYLOAD_BUFFER_BYTES];
  char observed[BASE_MAX_PAYLOAD_BYTES + MAX_ACQUISITION_DIAGNOSTICS_JSON_ADDITION_BYTES + 1];
  AcquisitionDiagnostics observer(fakeMicros);
  observer.beginAttempt(instrumented, 100, fakeMicros());
  observer.heapBefore(heap(12000, 8000, 5), 2);
  const auto plainSend = [&](const char*, size_t) {
    for (uint32_t i = 20; i < 25; ++i) control.record(i * 5, 512);
    return true;
  };
  const auto observedSend = [&](const char* body, size_t bytes) {
    const std::string immutable(body, bytes);
    for (uint32_t i = 20; i < 25; ++i) instrumented.record(i * 5, 512);
    assert(std::string(body, bytes) == immutable);
    return true;
  };
  assert(publishBatch(control, plain, sizeof(plain), plainSend));
  assert(publishBatchWithObserver(instrumented, observed, sizeof(observed), observedSend,
    0, 0, PublishDiagnostics(), observer));
  finish(observer, instrumented, 130);
  assert(signalOnly(observed) == plain);
  assert(strstr(plain, "acquisition_diagnostics") == nullptr);
  assert(control.size() == instrumented.size() && control.size() == 5);
  for (size_t i = 0; i < control.size(); ++i) {
    assert(control.at(i).sample_index == instrumented.at(i).sample_index);
    assert(control.at(i).time_ms == instrumented.at(i).time_ms);
    assert(control.at(i).value == instrumented.at(i).value);
  }
  const AttemptRecord& record = observer.previous();
  assert(record.fields[P_BATCH_SIZE] == 20 && record.fields[P_READS_DURING_ATTEMPT] == 5);
  assert(record.fields[P_QUEUE_BEFORE] == 20 && record.fields[P_QUEUE_AFTER] == 5);
  assert(record.fields[P_PUBLISH_OK] == 1);
  assert(strstr(observed, "\"previous\":null") != nullptr);
}

static void testFailureRetentionAndPreviousIdentity() {
  SampleQueue queue;
  for (uint32_t i = 0; i < FIFO_CAPACITY; ++i) queue.record(i * 5, 512);
  const uint32_t fullAtMs = FIFO_CAPACITY * SAMPLE_INTERVAL_MS;
  char payload[BASE_MAX_PAYLOAD_BYTES + MAX_ACQUISITION_DIAGNOSTICS_JSON_ADDITION_BYTES + 1];
  AcquisitionDiagnostics observer(fakeMicros);
  observer.beginAttempt(queue, fullAtMs, fakeMicros());
  assert(!publishBatchWithObserver(queue, payload, sizeof(payload), [&](const char* body, size_t size) {
    const std::string immutable(body, size);
    for (uint32_t i = 0; i < 4; ++i) queue.record(fullAtMs + i * SAMPLE_INTERVAL_MS, 512);
    assert(std::string(body, size) == immutable);
    return false;
  }, 0, 0, PublishDiagnostics(), observer));
  finish(observer, queue, fullAtMs + 40);
  assert(queue.size() == FIFO_CAPACITY && queue.at(0).sample_index == 0);
  const AttemptRecord& failed = observer.previous();
  assert(failed.fields[P_DISCARD_DELTA] == 4 && failed.fields[P_READS_DURING_ATTEMPT] == 4);
  assert(failed.fields[P_PUBLISH_CALLED] == 1 && failed.fields[P_PUBLISH_OK] == 0);
  observer.beginAttempt(queue, fullAtMs + 40, fakeMicros());
  assert(!publishBatchWithObserver(queue, payload, sizeof(payload), [](const char*, size_t) { return false; },
    0, 0, PublishDiagnostics(), observer));
  assert(strstr(payload, "\"publish_attempt_id\":2,\"attempt_epoch\":0,\"previous\":[0,1,") != nullptr);
  assert(strstr(payload, "\"attempts\":[2,0,1,0]") != nullptr);
  finish(observer, queue, fullAtMs + 50);
  observer.beginAttempt(queue, fullAtMs + 50, fakeMicros());
  assert(publishBatchWithObserver(queue, payload, sizeof(payload), [](const char*, size_t) { return true; },
    0, 0, PublishDiagnostics(), observer));
  assert(strstr(payload, "\"publish_attempt_id\":3,\"attempt_epoch\":0,\"previous\":[0,2,") != nullptr);
  assert(strstr(payload, "\"attempts\":[3,0,2,0]") != nullptr);
  // This delivered payload caches only attempt 2; attempt 1 was carried by a
  // failed message. Counts preserve failures, not their complete event trace.
  finish(observer, queue, fullAtMs + 60);
  assert(queue.size() == FIFO_CAPACITY - MAX_BATCH_SAMPLES && queue.at(0).sample_index == 32);
}

static void testTruncationNeverPublishesOrDequeues() {
  SampleQueue queue;
  queue.record(0, 512);
  AcquisitionDiagnostics observer(fakeMicros);
  observer.beginAttempt(queue, 10, fakeMicros());
  char tiny[32];
  bool called = false;
  assert(!publishBatchWithObserver(queue, tiny, sizeof(tiny), [&](const char*, size_t) {
    called = true; return true;
  }, 0, 0, PublishDiagnostics(), observer));
  observer.completeAttempt(queue, 11, fakeMicros());
  assert(!called && queue.size() == 1);
  const AttemptRecord& record = observer.previous();
  assert(record.fields[P_PUBLISH_CALLED] == 0 && record.fields[P_BATCH_SIZE] == 0);
  assert(record.isNull(P_PUBLISH_OK)); // No call is not a library rejection.
  assert(record.isNull(P_FIRST_INDEX) && record.isNull(P_LAST_INDEX));
  char payload[BASE_MAX_PAYLOAD_BYTES + MAX_ACQUISITION_DIAGNOSTICS_JSON_ADDITION_BYTES + 1];
  observer.beginAttempt(queue, 12, fakeMicros());
  size_t count = 0;
  assert(serializeBatchWithWriter(queue, payload, sizeof(payload), count,
    0, 0, PublishDiagnostics(), observer));
  assert(strstr(payload, "\"attempts\":[2,0,0,1]") != nullptr);
  assert(strstr(payload, ",false,null,0,null,null,") != nullptr);
}

static void testIdentityAndClockRollover() {
  SampleQueue queue;
  queue.record(UINT32_MAX - 2, 1023);
  AcquisitionDiagnostics observer(fakeMicros, UINT32_MAX, 7);
  clockTick = UINT32_MAX - 25;
  observer.beginAttempt(queue, UINT32_MAX - 2, fakeMicros());
  char payload[BASE_MAX_PAYLOAD_BYTES + MAX_ACQUISITION_DIAGNOSTICS_JSON_ADDITION_BYTES + 1];
  assert(publishBatchWithObserver(queue, payload, sizeof(payload), [](const char*, size_t) {
    clockTick += 50; return false;
  }, 0, 0, PublishDiagnostics(), observer) == false);
  observer.completeAttempt(queue, 2, fakeMicros());
  const AttemptRecord& previous = observer.previous();
  assert(previous.fields[P_PUBLISH_US] == 53);
  assert(previous.fields[P_TOTAL_US] == previous.fields[P_END_US] - previous.fields[P_START_US]);
  const uint32_t phases = previous.fields[P_PREPARE_US] + previous.fields[P_SERIALIZE_US]
    + previous.fields[P_PUBLISH_US] + previous.fields[P_HEAP_SNAPSHOT_US];
  assert(phases <= previous.fields[P_TOTAL_US]);
  observer.beginAttempt(queue, 3, fakeMicros());
  size_t count = 0;
  assert(serializeBatchWithWriter(queue, payload, sizeof(payload), count,
    0, 0, PublishDiagnostics(), observer));
  assert(strstr(payload, "\"publish_attempt_id\":0,\"attempt_epoch\":8,\"previous\":[7,4294967295,") != nullptr);

  // Technical before/after counter views exercise rollover without billions
  // of artificial reads. This is not a new acquisition algorithm or capture.
  struct CounterView {
    uint32_t drops = UINT32_MAX;
    uint32_t reads = UINT32_MAX;
    Sample first = {UINT32_MAX, 0, 512};
    size_t size() const { return 1; }
    uint32_t droppedSamples() const { return drops; }
    uint32_t nextIndex() const { return reads; }
    const Sample& at(size_t) const { return first; }
  } counters;
  AcquisitionDiagnostics deltaObserver(fakeMicros);
  deltaObserver.beginAttempt(counters, 10, fakeMicros());
  counters.drops = 0;
  counters.reads = 1;
  deltaObserver.completeAttempt(counters, 11, fakeMicros());
  assert(deltaObserver.previous().fields[P_DISCARD_DELTA] == 1);
  assert(deltaObserver.previous().fields[P_READS_DURING_ATTEMPT] == 2);
}

static void testRealReadStatisticsWithoutCatchup() {
  SampleQueue queue;
  AcquisitionDiagnostics observer(fakeMicros);
  unsigned reads = 0;
  const auto read = [&](uint32_t timeMs) {
    return queue.acquireIfDue(timeMs, [&]() -> uint16_t {
      ++reads;
      observer.observeAcquisition(timeMs, 11, SAMPLE_INTERVAL_MS);
      return 512;
    });
  };
  assert(read(UINT32_MAX - 2));
  assert(!read(1));
  assert(read(2));
  assert(read(107));
  assert(reads == 3 && queue.nextIndex() == 3);
  observer.observeService(WIFI_HANDLER, 4);
  observer.observeService(WIFI_HANDLER, 9);
  observer.beginAttempt(queue, 108, fakeMicros());
  char payload[BASE_MAX_PAYLOAD_BYTES + MAX_ACQUISITION_DIAGNOSTICS_JSON_ADDITION_BYTES + 1];
  size_t count = 0;
  assert(serializeBatchWithWriter(queue, payload, sizeof(payload), count,
    0, 0, PublishDiagnostics(), observer));
  assert(strstr(payload, "\"acquisition\":[3,107,105,105,100,11,11,22]") != nullptr);
  assert(strstr(payload, "\"services\":[[2,9,9,13],[0,0,0,0]") != nullptr);
}

static void testUnavailableAndObservedMemory() {
  SampleQueue queue;
  queue.record(0, 512);
  AcquisitionDiagnostics observer(fakeMicros);
  observer.beginAttempt(queue, 10, fakeMicros());
  observer.heapBefore(HeapSnapshot(), 1);
  observer.heapAfter(HeapSnapshot(), 1);
  observer.completeAttempt(queue, 20, fakeMicros());
  const AttemptRecord& absent = observer.previous();
  for (int i = P_FREE_BEFORE; i <= P_MIN_OBSERVED_FREE; ++i)
    assert(absent.isNull(static_cast<PreviousField>(i)));
  observer.beginAttempt(queue, 21, fakeMicros());
  observer.heapBefore(heap(10000, 5000, 10), 2);
  observer.heapAfter(heap(9000, 4000, 12), 2);
  observer.completeAttempt(queue, 30, fakeMicros());
  assert(observer.previous().fields[P_MIN_OBSERVED_FREE] == 9000);
  observer.beginAttempt(queue, 31, fakeMicros());
  observer.heapBefore(heap(12000, 8000, 3), 2);
  observer.completeAttempt(queue, 32, fakeMicros());
  assert(observer.previous().fields[P_MIN_OBSERVED_FREE] == 9000);
}

static std::string maximumPayload() {
  SampleQueue queue(UINT32_MAX - 31);
  for (size_t i = 0; i < MAX_BATCH_SAMPLES; ++i) queue.record(UINT32_MAX, 1023);
  AcquisitionDiagnostics observer(fakeMicros, UINT32_MAX, UINT32_MAX - 1);
  for (unsigned i = 0; i < SERVICE_COUNT; ++i)
    observer.observeService(static_cast<Service>(i), UINT32_MAX);
  observer.observeAcquisition(UINT32_MAX, UINT32_MAX, SAMPLE_INTERVAL_MS);
  observer.beginAttempt(queue, UINT32_MAX, fakeMicros());
  observer.heapBefore(heap(UINT32_MAX, UINT32_MAX, 100), 3);
  char payload[BASE_MAX_PAYLOAD_BYTES + MAX_ACQUISITION_DIAGNOSTICS_JSON_ADDITION_BYTES + 1];
  PublishDiagnostics old;
  old.freeHeapBytes = old.oldestSampleAgeMs = UINT32_MAX;
  assert(!publishBatchWithObserver(queue, payload, sizeof(payload), [](const char*, size_t) { return false; },
    UINT32_MAX, UINT32_MAX, old, observer));
  observer.heapAfter(heap(UINT32_MAX, UINT32_MAX, 100), 3);
  observer.completeAttempt(queue, UINT32_MAX, fakeMicros());
  observer.beginAttempt(queue, UINT32_MAX, fakeMicros());
  size_t count = 0;
  const size_t length = serializeBatchWithWriter(queue, payload, sizeof(payload), count,
    UINT32_MAX, UINT32_MAX, old, observer);
  assert(length && count == 32);
  assert(length <= BASE_MAX_PAYLOAD_BYTES + MAX_ACQUISITION_DIAGNOSTICS_JSON_ADDITION_BYTES);
  assert(serializeBatchWithWriter(queue, payload, length + 1, count,
    UINT32_MAX, UINT32_MAX, old, observer) == length);
  assert(serializeBatchWithWriter(queue, payload, length, count,
    UINT32_MAX, UINT32_MAX, old, observer) == 0 && count == 0);
  assert(serializeBatchWithWriter(queue, payload, sizeof(payload), count,
    UINT32_MAX, UINT32_MAX, old, observer) == length);
  return std::string(payload, length);
}

static void testBoundsAndExtremes() {
  assert(MAX_BATCH_SAMPLES == 32);
  assert(SAMPLE_INTERVAL_MS == 5 && PUBLISH_INTERVAL_MS == 100 && TLS_TX_BUFFER_BYTES == 4096);
  assert(BASE_MAX_PAYLOAD_BYTES == 2505);
#if ECG_ACQUISITION_DIAGNOSTICS
  assert(MAX_PAYLOAD_BYTES == BASE_MAX_PAYLOAD_BYTES + MAX_ACQUISITION_DIAGNOSTICS_JSON_ADDITION_BYTES);
#else
  assert(MAX_PAYLOAD_BYTES == BASE_MAX_PAYLOAD_BYTES && MQTT_BUFFER_BYTES == 2560);
#endif
  assert(REQUIRED_MQTT_BYTES <= MQTT_BUFFER_BYTES && REQUIRED_MQTT_BYTES <= TLS_TX_BUFFER_BYTES);
  const std::string payload = maximumPayload();
  assert(payload.find("\"schema\":\"acq108/1\"") != std::string::npos);
  assert(payload.find("\"publish_attempt_id\":0,\"attempt_epoch\":4294967295,\"previous\":[4294967294,4294967295,") != std::string::npos);
}

int main(int argc, char** argv) {
  if (argc == 2 && strcmp(argv[1], "json") == 0) {
    std::cout << maximumPayload() << '\n';
    return 0;
  }
  const struct { const char* name; void (*run)(); } tests[] = {
    {"control bytes and cooperative functional equivalence", testControlBytesAndFunctionalEquivalence},
    {"failure retention and independent previous identity", testFailureRetentionAndPreviousIdentity},
    {"truncation cannot publish or dequeue", testTruncationNeverPublishesOrDequeues},
    {"attempt identity and clock rollover", testIdentityAndClockRollover},
    {"real reads, nominal slots and no catchup", testRealReadStatisticsWithoutCatchup},
    {"unavailable memory and observed minimum", testUnavailableAndObservedMemory},
    {"invariants, exact-fit and numeric extrema", testBoundsAndExtremes}
  };
  for (const auto& test : tests) { test.run(); std::cout << "PASS " << test.name << '\n'; }
  std::cout << "7 scenarios; diagnostics=" << ECG_ACQUISITION_DIAGNOSTICS
    << " tracker=" << sizeof(AcquisitionDiagnostics)
    << " record=" << sizeof(AttemptRecord)
    << " diag_json_bound=" << MAX_ACQUISITION_DIAGNOSTICS_JSON_ADDITION_BYTES
    << " payload=" << MAX_PAYLOAD_BYTES << " mqtt_required=" << REQUIRED_MQTT_BYTES
    << " mqtt_buffer=" << MQTT_BUFFER_BYTES << " tls_tx=" << TLS_TX_BUFFER_BYTES << '\n';
}
