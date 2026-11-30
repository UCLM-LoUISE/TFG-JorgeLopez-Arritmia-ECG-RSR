#include <EcgCore.h>
#include <assert.h>
#ifdef NDEBUG
#error "EcgCore tests require assertions. Compile without -DNDEBUG."
#endif
#include <string.h>
#include <algorithm>
#include <deque>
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
  uint32_t reads = 0;
  auto read = [&]() -> uint16_t { return (73 * reads++) % 1024; };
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
      std::string samples = "\"samples\":[";
      for (size_t i = 0; i < count; ++i) {
        const uint32_t index = delivered + i;
        if (i) samples += ",";
        samples += "{\"sample_index\":" + std::to_string(index)
          + ",\"time_ms\":" + std::to_string(index * SAMPLE_INTERVAL_MS)
          + ",\"value\":" + std::to_string((73 * index) % 1024) + "}";
      }
      assert(snapshot.find(samples + "]") != std::string::npos);
      const uint32_t end = now + durationMs;
      for (uint32_t t = (now / SAMPLE_INTERVAL_MS + 1) * SAMPLE_INTERVAL_MS;
           t <= end; t += SAMPLE_INTERVAL_MS) queue.acquireIfDue(t, read);
      now = end;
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

  // Duraciones de publicación observadas el 23/11 a las 17:07. Simulamos
  // las lecturas a 200 Hz durante las esperas, no el enlace WiFi/TLS.
  send(1430, true);
  send(4413, true);
  send(4491, true);
  assert(queue.size() > 1900 && queue.droppedSamples() == 0);
  while (queue.size() > 20) send(100, true);
  assert(queue.size() == 20 && queue.droppedSamples() == 0);
  assert(delivered + queue.size() == reads && reads == queue.nextIndex());

  // Incluso con la cola ampliada, una espera superior al margen disponible
  // debe conservar las muestras pendientes y contabilizar las rechazadas.
  const uint32_t priorIndex = queue.nextIndex();
  const uint32_t newReads = FIFO_CAPACITY - queue.size() + 108;
  send(newReads * SAMPLE_INTERVAL_MS, true);
  assert(queue.droppedSamples() == 108);
  assert(queue.nextIndex() == priorIndex + newReads);
  assert(queue.highWatermark() == FIFO_CAPACITY);
  assert(queue.size() == FIFO_CAPACITY - 20);
}

static void assertSample(const Sample& actual, const Sample& expected) {
  assert(actual.sample_index == expected.sample_index);
  assert(actual.time_ms == expected.time_ms);
  assert(actual.value == expected.value);
}

static void testPublishCadence() {
  const uint32_t anchor = UINT32_MAX - 20;
  const size_t backlog = 2 * MAX_BATCH_SAMPLES;
  assert(!batchPublishDue(anchor + 49U, anchor, backlog, true));
  assert(batchPublishDue(anchor + 50U, anchor, backlog, true));
  assert(!batchPublishDue(anchor + 99U, anchor, backlog - 1, true));
  assert(batchPublishDue(anchor + 100U, anchor, backlog - 1, true));
  assert(!batchPublishDue(anchor + 99U, anchor, backlog, false));
  assert(batchPublishDue(anchor + 100U, anchor, backlog, false));
}

static uint32_t simulateBacklogRecovery(bool adaptive) {
  // Duración de cinco intentos de publicación observados el 23/11 a las
  // 19:04. Las lecturas a 200 Hz y los envíos posteriores de 25 ms son simulados.
  const uint32_t observed[] = {1442, 26, 4377, 65, 4448};
  const size_t incidentAttempts = sizeof(observed) / sizeof(observed[0]);
  SampleQueue queue;
  char payload[PAYLOAD_BUFFER_BYTES];
  uint32_t readAt = 0, started = 0, now = 0, recoveredLinkAt = 0, delivered = 0;
  size_t attempts = 0;
  auto acquireThrough = [&](uint32_t end) {
    while (readAt <= end) {
      const uint16_t adc = queue.nextIndex() % 1024;
      assert(queue.acquireIfDue(readAt, [adc]() { return adc; }));
      readAt += SAMPLE_INTERVAL_MS;
    }
  };
  while (now < 60000) {
    acquireThrough(now);
    const bool due = adaptive ? batchPublishDue(now, started, queue.size(), attempts != 0)
                              : now - started >= PUBLISH_INTERVAL_MS;
    if (!due) {
      ++now;
      continue;
    }
    started = now;
    const size_t count = std::min(queue.size(), MAX_BATCH_SAMPLES);
    for (size_t i = 0; i < count; ++i) {
      const uint32_t index = delivered + i;
      assertSample(queue.at(i), {index, index * SAMPLE_INTERVAL_MS,
                                 static_cast<uint16_t>(index % 1024)});
    }
    const uint32_t duration = attempts < incidentAttempts ? observed[attempts] : 25U;
    assert(publishBatch(queue, payload, sizeof(payload), [&](const char*, size_t) {
      now += duration;
      acquireThrough(now);
      return true;
    }));
    delivered += count;
    ++attempts;
    assert(queue.droppedSamples() == 0 && delivered + queue.size() == queue.nextIndex());
    if (attempts == incidentAttempts) recoveredLinkAt = now;
    if (attempts > incidentAttempts && queue.size() <= PUBLISH_INTERVAL_MS / SAMPLE_INTERVAL_MS) {
      return now - recoveredLinkAt;
    }
  }
  assert(false && "La cola debe recuperar la profundidad normal");
  return 0;
}

static void testIrregularReadsAcrossRingWraps() {
  uint32_t index = UINT32_MAX - 100;
  uint32_t time = UINT32_MAX - 200;
  SampleQueue queue(index);
  std::deque<Sample> expected;
  const uint32_t gaps[] = {0, 5, 6, 7, 8, 62, 63, 4093, 4094, 4095, 120000};
  // Mezclar lecturas compactas con saltos largos mientras ambos extremos
  // de la cola atraviesan varias veces el final del almacenamiento.
  for (size_t i = 0; i < 3 * FIFO_CAPACITY; ++i) {
    time += gaps[i % (sizeof(gaps) / sizeof(gaps[0]))];
    const uint16_t value = i % 17 == 0 ? UINT16_MAX : (71 * i) % 1024;
    assert(queue.record(time, value));
    expected.push_back({index++, time, value});
    if (expected.size() == MAX_BATCH_SAMPLES) {
      for (size_t j = 0; j < expected.size(); ++j) assertSample(queue.at(j), expected[j]);
      queue.acceptPublished(7);
      for (unsigned j = 0; j < 7; ++j) expected.pop_front();
    }
  }
  while (!expected.empty()) {
    assertSample(queue.at(0), expected.front());
    queue.acceptPublished(1);
    expected.pop_front();
  }
  assert(queue.size() == 0 && queue.droppedSamples() == 0);
  assert(queue.record(time + 70, 1023));
  assertSample(queue.at(0), {index, time + 70, 1023});
}

static void testHistoricalBacklogWithAcquisitionJitter() {
  // El pico de 3310 lecturas procede de las oportunidades de envío del
  // 16/11. Los tiempos y valores de esta prueba son sintéticos.
  constexpr uint32_t historicalBacklog = 3310;
  const uint32_t gaps[] = {5, 5, 6, 5, 7, 5, 5, 8, 5, 5, 6, 5, 5, 13, 5, 5};
  uint32_t time = UINT32_MAX - 1000;
  SampleQueue queue;
  std::deque<Sample> expected;
  for (uint32_t index = 0; index < historicalBacklog; ++index) {
    time += gaps[index % (sizeof(gaps) / sizeof(gaps[0]))];
    const uint16_t adc = (index * 773U + 59U) % 1024;
    assert(queue.record(time, adc));
    expected.push_back({index, time, adc});
  }
  assert(queue.size() == historicalBacklog && queue.droppedSamples() == 0);
  while (!expected.empty()) {
    const size_t count = std::min(expected.size(), MAX_BATCH_SAMPLES);
    for (size_t i = 0; i < count; ++i) {
      assertSample(queue.at(i), expected.front());
      expected.pop_front();
    }
    queue.acceptPublished(count);
  }
  assert(queue.size() == 0);
}

static void testCapacityWithLongGaps() {
  SampleQueue queue;
  uint32_t time = 100;
  size_t accepted = 0;
  while (accepted < FIFO_CAPACITY && queue.record(time, 1023)) {
    ++accepted;
    time += 1000;
  }
  // Una sucesión de marcas temporales distantes puede agotar el espacio
  // disponible para la codificación antes del máximo nominal de lecturas.
  assert(accepted > MAX_BATCH_SAMPLES && accepted < FIFO_CAPACITY);
  assert(queue.size() == accepted && queue.droppedSamples() == 1);
  uint32_t next = queue.nextIndex();
  assert(!queue.record(time + 5, 1000));
  assert(queue.nextIndex() == next + 1 && queue.droppedSamples() == 2);
  queue.acceptPublished(MAX_BATCH_SAMPLES);
  assert(queue.record(time + 10, 1001));
  for (size_t i = MAX_BATCH_SAMPLES; i < accepted; ++i) {
    assertSample(queue.at(0), {static_cast<uint32_t>(i),
      static_cast<uint32_t>(100 + 1000 * i), 1023});
    queue.acceptPublished(1);
  }
  assert(queue.size() == 1);
  assertSample(queue.at(0), {next + 1, time + 10, 1001});
}

int main(int argc, char**) {
  static_assert(sizeof(SampleQueue) <= 6144 + 128, "Presupuesto RAM de la FIFO y su estado");
  static_assert(FIFO_CAPACITY >= 4096, "Capacidad nominal con lecturas ordinarias");
  testCooperativeAcquisition();
  testNetworkStalls();
  testPublishCadence();
  const uint32_t fixedRecoveryMs = simulateBacklogRecovery(false);
  const uint32_t adaptiveRecoveryMs = simulateBacklogRecovery(true);
  assert(adaptiveRecoveryMs < fixedRecoveryMs / 2);
  testIrregularReadsAcrossRingWraps();
  testHistoricalBacklogWithAcquisitionJitter();
  testCapacityWithLongGaps();
  SampleQueue queue;
  for (size_t i = 0; i < FIFO_CAPACITY; ++i) {
    assert(queue.record(static_cast<uint32_t>(i * 5), static_cast<uint16_t>(i % 1024)));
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
    << " fifo_capacity=" << FIFO_CAPACITY << " fifo_object_bytes=" << sizeof(SampleQueue)
    << " simulated_recovery_ms=" << adaptiveRecoveryMs << " fixed_recovery_ms=" << fixedRecoveryMs
    << " header=" << MAX_HEADER_BYTES << " sample_json=" << MAX_SAMPLE_BYTES
    << " payload=" << MAX_PAYLOAD_BYTES << " mqtt_required=" << REQUIRED_MQTT_BYTES
    << " mqtt_buffer=" << MQTT_BUFFER_BYTES << " tls_tx=" << TLS_TX_BUFFER_BYTES << '\n';
}
