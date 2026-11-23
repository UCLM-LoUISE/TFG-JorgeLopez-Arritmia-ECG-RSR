#ifndef ECG_CORE_H
#define ECG_CORE_H

#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <AcquisitionDiagnostics.h>

namespace EcgCore {

constexpr char DEVICE_ID[] = "ecg_001";
constexpr char SESSION_ID[] = "session_001";
constexpr char SUBJECT_ID[] = "subject_001";
constexpr char MQTT_TOPIC[] = "ecg/devices/ecg_001/samples";
constexpr uint32_t SAMPLE_INTERVAL_MS = 5; // Objetivo; no frecuencia garantizada.
constexpr uint32_t ACQUISITION_SAMPLING_RATE_HZ = 1000 / SAMPLE_INTERVAL_MS;
constexpr uint32_t PUBLISH_INTERVAL_MS = 100;

// Un envío normal agrupa unas 20 lecturas. Tras una pausa se siguen enviando
// lotes FIFO de hasta 32, con una cadencia temporalmente mayor.
constexpr size_t MAX_BATCH_SAMPLES = 32;
constexpr uint32_t RECOVERY_PUBLISH_INTERVAL_MS = 50;

inline bool batchPublishDue(uint32_t nowMs, uint32_t pacingAnchorMs,
                            size_t queuedSamples, bool lastPublishOk) {
  const bool draining = lastPublishOk && queuedSamples >= 2 * MAX_BATCH_SAMPLES;
  const uint32_t interval = draining ? RECOVERY_PUBLISH_INTERVAL_MS : PUBLISH_INTERVAL_MS;
  return nowMs - pacingAnchorMs >= interval;
}

// Un símbolo por lectura a 5, 6 o 7 ms, dos o más para otros intervalos.
// 4096 símbolos de 12 bits = 6144 bytes (hasta 20,48 s a 200 Hz).
constexpr size_t FIFO_CAPACITY = 4096;
static_assert((FIFO_CAPACITY & (FIFO_CAPACITY - 1)) == 0, "FIFO circular en potencia de dos");

struct Sample {
  uint32_t sample_index;
  uint32_t time_ms;
  uint16_t value;
};

// Cota con todos los uint32 a diez dígitos y ADC hasta 1023. Los IDs
// configurados arriba deben ser literales JSON seguros (sin comillas/control).
constexpr size_t MAX_HEADER_BYTES = sizeof(
  "{\"type\":\"ecg_batch\",\"device_id\":\"\",\"session_id\":\"\",\"subject_id\":\"\","
  "\"protocol\":\"mqtt_tls\",\"source\":\"A0\",\"lead\":\"unknown\","
  "\"acquisition_sampling_rate_hz\":4294967295,\"publish_interval_ms\":4294967295,"
  "\"dropped_samples\":4294967295,\"max_sample_gap_ms\":4294967295,"
  "\"max_publish_duration_ms\":4294967295,\"last_publish_duration_ms\":4294967295,"
  "\"queue_capacity\":4294967295,\"queue_depth\":4294967295,\"queue_high_watermark\":4294967295,"
  "\"free_heap_bytes\":4294967295,\"oldest_sample_age_ms\":4294967295,\"samples\":[") - 1
  + sizeof(DEVICE_ID) - 1 + sizeof(SESSION_ID) - 1 + sizeof(SUBJECT_ID) - 1;
constexpr size_t MAX_SAMPLE_BYTES = sizeof(
  "{\"sample_index\":4294967295,\"time_ms\":4294967295,\"value\":1023}") - 1;
constexpr size_t BASE_MAX_PAYLOAD_BYTES = MAX_HEADER_BYTES
  + MAX_BATCH_SAMPLES * MAX_SAMPLE_BYTES + (MAX_BATCH_SAMPLES - 1) + 2;
constexpr size_t MAX_PAYLOAD_BYTES = BASE_MAX_PAYLOAD_BYTES
#if ECG_ACQUISITION_DIAGNOSTICS
  + EcgInstrumentation::MAX_ACQUISITION_DIAGNOSTICS_JSON_ADDITION_BYTES
#endif
  ;
constexpr size_t PAYLOAD_BUFFER_BYTES = MAX_PAYLOAD_BYTES + 1; // NUL, fuera del MQTT.
// PubSubClient reserva hasta 5 bytes de cabecera + 2 de longitud del topic.
constexpr size_t REQUIRED_MQTT_BYTES = 5 + 2 + sizeof(MQTT_TOPIC) - 1 + MAX_PAYLOAD_BYTES;
// Redondeo superior a bloques de 128 bytes: margen explícito, sin payload truncado.
constexpr size_t MQTT_BUFFER_BYTES = ((REQUIRED_MQTT_BYTES + 127) / 128) * 128;
static_assert(MQTT_BUFFER_BYTES <= UINT16_MAX, "Buffer PubSubClient fuera de rango");
// BearSSL 3.1.2 redondea el fragmento a potencias de dos. El paquete máximo
// necesita 4096 de aplicación (véase REQUIRED_MQTT_BYTES), no basta 2048.
// Sustituye TX por defecto de 512: +3584 bytes de heap TLS, sin cambiar RX.
constexpr size_t TLS_TX_BUFFER_BYTES = 4096;
static_assert(REQUIRED_MQTT_BYTES <= TLS_TX_BUFFER_BYTES, "El lote no cabe en un fragmento TLS");
static_assert(TLS_TX_BUFFER_BYTES <= 16384 &&
              (TLS_TX_BUFFER_BYTES & (TLS_TX_BUFFER_BYTES - 1)) == 0,
              "BearSSL requiere capacidad de fragmento en potencia de dos");

class SampleQueue {
 public:
  explicit SampleQueue(uint32_t firstIndex = 0) : nextIndex_(firstIndex) {}

  struct Cursor {
    size_t position;
    Sample previous;
  };

  Cursor beginRead() const { return head_; }

  // El delta es el tiempo medido entre lecturas conservadas. Si hay un salto
  // de índice o el delta no cabe, el registro lleva sus coordenadas absolutas.
  Sample readNext(Cursor& cursor) const {
    const uint16_t header = readSymbol(cursor.position);
    const uint16_t code = header >> ADC_BITS;
    cursor.previous.value = header & ADC_MASK;
    const uint16_t delta = code == EXTENDED ? readSymbol(cursor.position) : SAMPLE_INTERVAL_MS + code;
    if (delta >= ABSOLUTE) {
      cursor.previous.sample_index = readUint32(cursor.position);
      cursor.previous.time_ms = readUint32(cursor.position);
      if (delta == ABSOLUTE_WIDE) cursor.previous.value |= readSymbol(cursor.position) << ADC_BITS;
    } else {
      ++cursor.previous.sample_index;
      cursor.previous.time_ms += delta;
    }
    return cursor.previous;
  }

  // Compartido por loop y tarea recurrente cooperativa (no ISR). Una lectura
  // real por vencimiento, sin catch-up; protegido frente a entrada anidada.
  // read debe ser breve, sin yield/delay ni operaciones de red/serie.
  template <typename Read>
  bool acquireIfDue(uint32_t timeMs, Read read) {
    if (acquiring_ || (hasPrevious_ &&
        static_cast<uint32_t>(timeMs - previousTime_) < SAMPLE_INTERVAL_MS)) return false;
    acquiring_ = true;
    const uint16_t value = read();
    record(timeMs, value);
    acquiring_ = false;
    return true; // Se leyó A0, incluso si la FIFO llena rechazó la lectura.
  }

  // El índice avanza por llamada real, incluso si se rechaza por overflow.
  bool record(uint32_t timeMs, uint16_t value) {
    const Sample sample = {nextIndex_++, timeMs, value};
    if (hasPrevious_) {
      const uint32_t gap = timeMs - previousTime_;
      if (gap > maxSampleGapMs_) maxSampleGapMs_ = gap;
    }
    previousTime_ = timeMs;
    hasPrevious_ = true;
    // Una cola vacía puede anclarse al nuevo origen, incluso tras un reinicio
    // del contador de milisegundos o un periodo largo sin ninguna lectura.
    if (size_ == 0) {
      head_.previous = {sample.sample_index - 1U, timeMs - SAMPLE_INTERVAL_MS, 0};
      lastAccepted_ = head_.previous;
    }
    const uint32_t delta = timeMs - lastAccepted_.time_ms;
    const bool wide = value > ADC_MASK;
    const bool absolute = wide || delta >= ABSOLUTE || sample.sample_index != lastAccepted_.sample_index + 1U;
    const bool shortDelta = delta >= SAMPLE_INTERVAL_MS && delta < SAMPLE_INTERVAL_MS + EXTENDED;
    const uint32_t code = !absolute && shortDelta ? delta - SAMPLE_INTERVAL_MS : EXTENDED;
    // Cabecera, extensión, índice (3 símbolos), tiempo (3), ADC alto opcional.
    size_t needed = 1;
    if (code == EXTENDED) ++needed;
    if (absolute) needed += 6;
    if (wide) ++needed;
    if (needed > FIFO_CAPACITY - (tail_ - head_.position)) {
      ++droppedSamples_;
      return false; // Drop-newest: nunca sobrescribir las pendientes.
    }
    writeSymbol((code << ADC_BITS) | (value & ADC_MASK));
    if (absolute) {
      writeSymbol(wide ? ABSOLUTE_WIDE : ABSOLUTE);
      writeUint32(sample.sample_index);
      writeUint32(timeMs);
      if (wide) writeSymbol(value >> ADC_BITS);
    } else if (code == EXTENDED) {
      writeSymbol(delta);
    }
    lastAccepted_ = sample;
    ++size_;
    if (size_ > highWatermark_) highWatermark_ = size_;
    return true;
  }

  size_t size() const { return size_; }
  size_t highWatermark() const { return highWatermark_; }
  uint32_t nextIndex() const { return nextIndex_; }
  uint32_t droppedSamples() const { return droppedSamples_; }
  uint32_t maxSampleGapMs() const { return maxSampleGapMs_; }
  Sample at(size_t offset) const {
    Cursor cursor = beginRead();
    for (size_t i = 0; i < offset; ++i) readNext(cursor);
    return readNext(cursor);
  }

  // count proviene exclusivamente del lote aceptado localmente por publish().
  void acceptPublished(size_t count) {
    if (count > size_) return;
    for (size_t i = 0; i < count; ++i) readNext(head_);
    size_ -= count;
  }

 private:
  static constexpr unsigned ADC_BITS = 10;
  static constexpr uint16_t ADC_MASK = (1U << ADC_BITS) - 1;
  static constexpr uint16_t EXTENDED = 3;
  static constexpr uint16_t ABSOLUTE = 4094;
  static constexpr uint16_t ABSOLUTE_WIDE = 4095;

  // La posición lógica avanza incluso al dar la vuelta al anillo. Sólo la
  // dirección física se enmascara. La resta sin signo da los símbolos en uso.
  uint16_t readSymbol(size_t& position) const {
    const size_t slot = position++ & (FIFO_CAPACITY - 1);
    const unsigned shift = (slot & 1) * 4;
    return low_[slot] | (((upper_[slot / 2] >> shift) & 0x0fU) << 8);
  }
  uint32_t readUint32(size_t& position) const {
    const uint32_t low = readSymbol(position);
    const uint32_t middle = readSymbol(position);
    return low | (middle << 12) | (static_cast<uint32_t>(readSymbol(position)) << 24);
  }
  void writeSymbol(uint32_t value) {
    const size_t slot = tail_++ & (FIFO_CAPACITY - 1);
    const unsigned shift = (slot & 1) * 4;
    low_[slot] = static_cast<uint8_t>(value);
    uint8_t& upper = upper_[slot / 2];
    upper = (upper & ~(0x0fU << shift)) | (((value >> 8) & 0x0fU) << shift);
  }
  void writeUint32(uint32_t value) {
    writeSymbol(value);
    writeSymbol(value >> 12);
    writeSymbol(value >> 24);
  }
  uint8_t low_[FIFO_CAPACITY];
  uint8_t upper_[FIFO_CAPACITY / 2] = {}; // Dos símbolos comparten este byte.
  Cursor head_ = {};
  Sample lastAccepted_ = {};
  size_t tail_ = 0;
  size_t size_ = 0;
  size_t highWatermark_ = 0;
  uint32_t nextIndex_ = 0;
  uint32_t droppedSamples_ = 0;
  uint32_t previousTime_ = 0;
  uint32_t maxSampleGapMs_ = 0;
  bool hasPrevious_ = false;
  bool acquiring_ = false;
};

// Snapshot tomado en loop antes de serializar; cero en pruebas sin dispositivo.
// No se consulta heap ni se serializa desde la tarea de adquisición.
struct PublishDiagnostics {
  uint32_t freeHeapBytes = 0;
  uint32_t oldestSampleAgeMs = 0;
};

struct NullPublishObserver {
  template <typename Queue> void prepareBatch(const Queue&, size_t) {}
  void serializationStarted() {}
  void serializationFinished(size_t) {}
  void publishStarted() {}
  void publishFinished(bool) {}
  size_t append(char*, size_t, size_t used) const { return used; }
};

template <typename DiagnosticWriter>
inline size_t serializeBatchWithWriter(const SampleQueue& queue, char* payload, size_t capacity,
                                      size_t& sampleCount, uint32_t maxPublishDurationMs,
                                      uint32_t lastPublishDurationMs,
                                      const PublishDiagnostics& diagnostics,
                                      const DiagnosticWriter& writer) {
  sampleCount = 0;
  if (!payload || capacity == 0 || queue.size() == 0) return 0;
  int written = snprintf(payload, capacity,
    "{\"type\":\"ecg_batch\",\"device_id\":\"%s\",\"session_id\":\"%s\",\"subject_id\":\"%s\","
    "\"protocol\":\"mqtt_tls\",\"source\":\"A0\",\"lead\":\"unknown\","
    "\"acquisition_sampling_rate_hz\":%lu,\"publish_interval_ms\":%lu,"
    "\"dropped_samples\":%lu,\"max_sample_gap_ms\":%lu,\"max_publish_duration_ms\":%lu,"
    "\"last_publish_duration_ms\":%lu,\"queue_capacity\":%lu,\"queue_depth\":%lu,"
    "\"queue_high_watermark\":%lu,\"free_heap_bytes\":%lu,\"oldest_sample_age_ms\":%lu,\"samples\":[",
    DEVICE_ID, SESSION_ID, SUBJECT_ID,
    static_cast<unsigned long>(ACQUISITION_SAMPLING_RATE_HZ),
    static_cast<unsigned long>(PUBLISH_INTERVAL_MS),
    static_cast<unsigned long>(queue.droppedSamples()),
    static_cast<unsigned long>(queue.maxSampleGapMs()),
    static_cast<unsigned long>(maxPublishDurationMs),
    static_cast<unsigned long>(lastPublishDurationMs),
    static_cast<unsigned long>(FIFO_CAPACITY),
    static_cast<unsigned long>(queue.size()),
    static_cast<unsigned long>(queue.highWatermark()),
    static_cast<unsigned long>(diagnostics.freeHeapBytes),
    static_cast<unsigned long>(diagnostics.oldestSampleAgeMs));
  if (written < 0 || static_cast<size_t>(written) >= capacity) return 0;
  size_t used = static_cast<size_t>(written);
  const size_t count = queue.size() < MAX_BATCH_SAMPLES ? queue.size() : MAX_BATCH_SAMPLES;
  SampleQueue::Cursor cursor = queue.beginRead();
  for (size_t i = 0; i < count; ++i) {
    const Sample sample = queue.readNext(cursor);
    written = snprintf(payload + used, capacity - used,
      "%s{\"sample_index\":%lu,\"time_ms\":%lu,\"value\":%u}", i ? "," : "",
      static_cast<unsigned long>(sample.sample_index),
      static_cast<unsigned long>(sample.time_ms), static_cast<unsigned int>(sample.value));
    if (written < 0 || static_cast<size_t>(written) >= capacity - used) return 0;
    used += static_cast<size_t>(written);
  }
  if (capacity - used < 3) return 0;
  payload[used++] = ']';
  used = writer.append(payload, capacity, used);
  if (used == 0 || used >= capacity - 1) return 0;
  payload[used++] = '}';
  payload[used] = '\0';
  sampleCount = count;
  return used;
}

inline size_t serializeBatch(const SampleQueue& queue, char* payload, size_t capacity,
                             size_t& sampleCount, uint32_t maxPublishDurationMs = 0,
                             uint32_t lastPublishDurationMs = 0,
                             const PublishDiagnostics& diagnostics = PublishDiagnostics()) {
  return serializeBatchWithWriter(queue, payload, capacity, sampleCount,
    maxPublishDurationMs, lastPublishDurationMs, diagnostics, NullPublishObserver());
}

// One policy for CONTROL and INSTRUMENTED: same serializer, publish callback,
// and removal only after local acceptance. Null observers add no telemetry.
template <typename Publish, typename Observer>
bool publishBatchWithObserver(SampleQueue& queue, char* payload, size_t capacity,
                              Publish publish, uint32_t maxPublishDurationMs,
                              uint32_t lastPublishDurationMs,
                              const PublishDiagnostics& diagnostics, Observer& observer) {
  observer.prepareBatch(queue, MAX_BATCH_SAMPLES);
  size_t count = 0;
  observer.serializationStarted();
  const size_t length = serializeBatchWithWriter(queue, payload, capacity, count,
    maxPublishDurationMs, lastPublishDurationMs, diagnostics, observer);
  observer.serializationFinished(count);
  if (length == 0) return false;
  observer.publishStarted();
  const bool accepted = publish(payload, length);
  observer.publishFinished(accepted);
  if (!accepted) return false;
  // QoS 0: aceptación local de la librería. NO es ACK del broker/backend.
  queue.acceptPublished(count);
  return true;
}

template <typename Publish>
bool publishBatch(SampleQueue& queue, char* payload, size_t capacity,
                  Publish publish, uint32_t maxPublishDurationMs = 0,
                  uint32_t lastPublishDurationMs = 0,
                  const PublishDiagnostics& diagnostics = PublishDiagnostics()) {
  NullPublishObserver observer;
  return publishBatchWithObserver(queue, payload, capacity, publish,
    maxPublishDurationMs, lastPublishDurationMs, diagnostics, observer);
}

} // namespace EcgCore
#endif
