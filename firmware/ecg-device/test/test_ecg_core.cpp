#include <EcgCore.h>
#include <assert.h>
#include <string.h>
#include <iostream>
#include <string>

using namespace EcgCore;

void testCooperativeAcquisition() {
  SampleQueue queue;
  unsigned reads = 0;
  auto read = [&]() -> uint16_t { ++reads; return 512; };
  assert(queue.acquireIfDue(0, read));
  assert(!queue.acquireIfDue(0, read));
  assert(!queue.acquireIfDue(4, read));
  assert(queue.acquireIfDue(5, read));
  assert(queue.acquireIfDue(110, read)); // Un bloqueo no genera 21 lecturas ficticias.
  assert(reads == 3 && queue.maxSampleGapMs() == 105);
  assert(queue.at(2).time_ms == 110 && queue.at(2).sample_index == 2);
  assert(queue.acquireIfDue(115, [&]() -> uint16_t {
    assert(!queue.acquireIfDue(115, read)); // Reentrada no duplica A0.
    return read();
  }));
  assert(reads == 4);
  SampleQueue wrap;
  assert(wrap.acquireIfDue(UINT32_MAX - 2, read));
  assert(!wrap.acquireIfDue(1, read));
  assert(wrap.acquireIfDue(2, read));
  assert(wrap.maxSampleGapMs() == 5);

  // El publish síncrono cede CPU: nuevas lecturas se añaden mientras el
  // payload ya serializado sigue en vuelo. Se retira sólo el lote enviado.
  for (bool accepted : {false, true}) {
    SampleQueue pending;
    char payload[PAYLOAD_BUFFER_BYTES];
    for (uint32_t t = 0; t < 100; t += 5) pending.acquireIfDue(t, read);
    assert(publishBatch(pending, payload, sizeof(payload), [&](const char* body, size_t bytes) {
      const std::string snapshot(body, bytes);
      for (uint32_t t = 100; t < 205; t += 5) pending.acquireIfDue(t, read);
      assert(std::string(body, bytes) == snapshot);
      return accepted;
    }) == accepted);
    assert(pending.size() == (accepted ? 21 : 41));
    assert(pending.at(0).sample_index == (accepted ? 20 : 0));
    assert(pending.at(pending.size() - 1).time_ms == 200);
    assert(pending.maxSampleGapMs() == 5);
  }

  // Espera prolongada: descartar nuevos no modifica ni el payload ni las
  // pendientes, tampoco detiene la cuenta de lecturas reales cuando está llena.
  SampleQueue full;
  char payload[PAYLOAD_BUFFER_BYTES];
  for (uint32_t t = 0; t < FIFO_CAPACITY * 5; t += 5) full.acquireIfDue(t, read);
  assert(publishBatch(full, payload, sizeof(payload), [&](const char* body, size_t bytes) {
    const std::string snapshot(body, bytes);
    for (uint32_t t = FIFO_CAPACITY * 5; t < (FIFO_CAPACITY + 4) * 5; t += 5) full.acquireIfDue(t, read);
    assert(std::string(body, bytes) == snapshot);
    return true;
  }));
  assert(full.size() == FIFO_CAPACITY - 32 && full.droppedSamples() == 4 && full.nextIndex() == FIFO_CAPACITY + 4);
  assert(full.at(0).sample_index == 32 && full.at(FIFO_CAPACITY - 33).sample_index == FIFO_CAPACITY - 1);
  assert(full.acquireIfDue((FIFO_CAPACITY + 4) * 5, read));
  assert(full.at(FIFO_CAPACITY - 32).sample_index == FIFO_CAPACITY + 4);

  // Simulación determinista, NO medición física: 105 ms de red por envío,
  // cesiones cada 5 ms y cadencia desde inicio conservan 200 lecturas/s sin overflow.
  SampleQueue stream;
  uint32_t now = 0;
  uint32_t lastStart = 0;
  uint32_t delivered = 0;
  while (now < 10000) {
    stream.acquireIfDue(now, read);
    if (now - lastStart >= PUBLISH_INTERVAL_MS) {
      lastStart = now;
      const size_t batchSize = stream.size() < MAX_BATCH_SAMPLES ? stream.size() : MAX_BATCH_SAMPLES;
      assert(publishBatch(stream, payload, sizeof(payload), [&](const char*, size_t) {
        for (unsigned i = 0; i < 21; ++i) {
          now += 5;
          stream.acquireIfDue(now, read);
        }
        return true;
      }));
      delivered += batchSize;
      assert(stream.size() == 21);
    } else {
      ++now;
    }
  }
  assert(stream.maxSampleGapMs() == 5 && stream.droppedSamples() == 0);
  assert(delivered + stream.size() == stream.nextIndex());
  assert(stream.nextIndex() == now / 5 + 1);
}

void testNetworkStalls() {
  // Escenario sintético inspirado en session_014, sin reconstruir su RAW:
  // una espera de 1500 ms, seis envíos normales y otra espera de 1050 ms.
  SampleQueue queue;
  char payload[PAYLOAD_BUFFER_BYTES];
  uint32_t now = 100;
  uint32_t delivered = 0;
  auto read = []() -> uint16_t { return 512; };
  for (uint32_t t = 0; t <= now; t += 5) queue.acquireIfDue(t, read);
  auto send = [&](uint32_t durationMs, bool success) {
    const size_t count = queue.size() < MAX_BATCH_SAMPLES ? queue.size() : MAX_BATCH_SAMPLES;
    for (size_t i = 0; i < count; ++i) assert(queue.at(i).sample_index == delivered + i);
    PublishDiagnostics diagnostics;
    diagnostics.freeHeapBytes = 12000;
    diagnostics.oldestSampleAgeMs = now - queue.at(0).time_ms;
    const std::string expectedDepth = "\"queue_depth\":" + std::to_string(queue.size()) + ",";
    assert(publishBatch(queue, payload, sizeof(payload), [&](const char* body, size_t bytes) {
      const std::string snapshot(body, bytes);
      assert(snapshot.find(expectedDepth) != std::string::npos);
      assert(snapshot.find("\"free_heap_bytes\":12000") != std::string::npos);
      const uint32_t end = now + durationMs;
      while (now < end) {
        now += 5;
        queue.acquireIfDue(now, read);
      }
      assert(std::string(body, bytes) == snapshot);
      return success;
    }, 0, 0, diagnostics) == success);
    if (success) delivered += count;
  };
  send(1500, true);
  assert(queue.size() == 300 && queue.droppedSamples() == 0);
  for (unsigned i = 0; i < 6; ++i) send(100, true);
  send(1050, true);
  assert(queue.highWatermark() == 438); // La cola anterior de 256 no cubría este escenario.
  assert(queue.droppedSamples() == 0);
  for (unsigned i = 0; i < 40 && queue.size() > 20; ++i) send(100, true);
  assert(queue.size() == 20); // Backlog drenado, no sólo retrasado indefinidamente.
  send(1500, false); // Fallo local: retener el lote y lecturas nuevas para reintentar.
  assert(queue.size() == 320 && queue.droppedSamples() == 0);
  for (unsigned i = 0; i < 40 && queue.size() > 20; ++i) send(100, true);
  assert(queue.size() == 20 && queue.droppedSamples() == 0);
  assert(delivered + queue.size() == queue.nextIndex());

  // Límite explícito: 3 s sin retirar muestras todavía desbordan una FIFO de 512.
  const uint32_t priorIndex = queue.nextIndex();
  send(3000, true);
  assert(queue.droppedSamples() == 108); // 20 pendientes + 600 lecturas - 512.
  assert(queue.nextIndex() == priorIndex + 600);
  assert(queue.highWatermark() == FIFO_CAPACITY);
  assert(queue.size() == FIFO_CAPACITY - 20);
}

int main(int argc, char**) {
  testCooperativeAcquisition();
  testNetworkStalls();
  SampleQueue queue;
  for (size_t i = 0; i < FIFO_CAPACITY; ++i) {
    assert(queue.record(static_cast<uint32_t>(i * 5), static_cast<uint16_t>(i)));
  }
  assert(!queue.record(FIFO_CAPACITY * 5, 1023));
  assert(queue.droppedSamples() == 1 && queue.nextIndex() == FIFO_CAPACITY + 1);
  assert(queue.at(0).sample_index == 0 && queue.at(FIFO_CAPACITY - 1).sample_index == FIFO_CAPACITY - 1);
  char payload[PAYLOAD_BUFFER_BYTES];
  size_t count = 0;
  const size_t length = serializeBatch(queue, payload, sizeof(payload), count);
  assert(count == 32 && length == strlen(payload));
  assert(strstr(payload, "\"type\":\"ecg_batch\"") != nullptr);
  assert(strstr(payload, "\"dropped_samples\":1") != nullptr);
  assert(strstr(payload, "{\"sample_index\":0,\"time_ms\":0,\"value\":0}") != nullptr);
  assert(strstr(payload, "{\"sample_index\":31,\"time_ms\":155,\"value\":31}") != nullptr);
  const std::string pending(payload);
  assert(!publishBatch(queue, payload, sizeof(payload), [&](const char* body, size_t bytes) {
    assert(std::string(body, bytes) == pending);
    return false;
  }));
  assert(queue.size() == FIFO_CAPACITY && queue.at(0).sample_index == 0);
  bool called = false;
  assert(!publishBatch(queue, payload, 20, [&](const char*, size_t) { called = true; return true; }));
  assert(!called && queue.size() == FIFO_CAPACITY);
  assert(publishBatch(queue, payload, sizeof(payload), [](const char*, size_t) { return true; }));
  assert(queue.size() == FIFO_CAPACITY - 32 && queue.at(0).sample_index == 32);
  assert(queue.record((FIFO_CAPACITY + 1) * 5, 512));
  assert(queue.at(FIFO_CAPACITY - 32).sample_index == FIFO_CAPACITY + 1); // El overflow queda visible en el índice.
  for (size_t i = 0; i < FIFO_CAPACITY - 32; ++i) assert(queue.at(i).sample_index == i + 32);
  while (queue.size()) {
    const size_t before = queue.size();
    assert(publishBatch(queue, payload, sizeof(payload), [](const char*, size_t) { return true; }));
    assert(queue.size() == (before > 32 ? before - 32 : 0));
  }
  assert(!publishBatch(queue, payload, sizeof(payload), [](const char*, size_t) {
    assert(false); return true;
  }));

  SampleQueue rollover(UINT32_MAX);
  rollover.record(UINT32_MAX - 2, 1023);
  rollover.record(2, 0);
  assert(rollover.at(0).sample_index == UINT32_MAX && rollover.at(1).sample_index == 0);
  assert(rollover.maxSampleGapMs() == 5);

  SampleQueue maximum(UINT32_MAX - 31);
  for (size_t i = 0; i < 32; ++i) maximum.record(UINT32_MAX, 1023);
  PublishDiagnostics maximumDiagnostics;
  maximumDiagnostics.freeHeapBytes = UINT32_MAX;
  maximumDiagnostics.oldestSampleAgeMs = UINT32_MAX;
  const size_t maximumLength = serializeBatch(maximum, payload, sizeof(payload), count, UINT32_MAX, UINT32_MAX, maximumDiagnostics);
  assert(maximumLength > 0 && count == 32 && maximumLength <= MAX_PAYLOAD_BYTES);
  assert(strstr(payload, "{\"sample_index\":4294967295,\"time_ms\":4294967295,\"value\":1023}") != nullptr);
  assert(strstr(payload, "\"max_publish_duration_ms\":4294967295") != nullptr);
  assert(strstr(payload, "\"last_publish_duration_ms\":4294967295") != nullptr);
  assert(strstr(payload, "\"free_heap_bytes\":4294967295") != nullptr);
  assert(strstr(payload, "\"oldest_sample_age_ms\":4294967295") != nullptr);
  assert(MQTT_BUFFER_BYTES >= 5 + 2 + strlen(MQTT_TOPIC) + MAX_PAYLOAD_BYTES);
  assert(MQTT_BUFFER_BYTES - REQUIRED_MQTT_BYTES < 128);
  // Exact-fit/NUL y truncado en la cola: ninguna publicación parcial elimina datos.
  assert(serializeBatch(maximum, payload, maximumLength + 1, count, UINT32_MAX, UINT32_MAX, maximumDiagnostics) == maximumLength);
  assert(serializeBatch(maximum, payload, maximumLength, count, UINT32_MAX, UINT32_MAX, maximumDiagnostics) == 0 && count == 0);
  assert(!publishBatch(maximum, payload, sizeof(payload), [](const char* body, size_t) {
    assert(strstr(body, "\"max_publish_duration_ms\":276") != nullptr);
    assert(strstr(body, "\"last_publish_duration_ms\":106") != nullptr);
    return false;
  }, 276, 106));
  assert(maximum.size() == 32);
  serializeBatch(maximum, payload, sizeof(payload), count, UINT32_MAX, UINT32_MAX, maximumDiagnostics);
  if (argc > 1) std::cout << payload << '\n'; // Fixture sintético para validar JSON extremo a extremo.
  else std::cout << "EcgCore OK: sample=" << sizeof(Sample)
    << " fifo=" << sizeof(Sample) * FIFO_CAPACITY
    << " header=" << MAX_HEADER_BYTES << " sample_json=" << MAX_SAMPLE_BYTES
    << " payload=" << MAX_PAYLOAD_BYTES << " mqtt_required=" << REQUIRED_MQTT_BYTES
    << " mqtt_buffer=" << MQTT_BUFFER_BYTES << " tls_tx=" << TLS_TX_BUFFER_BYTES << '\n';
}
