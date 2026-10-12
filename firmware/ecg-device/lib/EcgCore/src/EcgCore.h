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

// 20 lecturas/100 ms nominales. 32 permite drenar backlog (320/s teóricos).
constexpr size_t MAX_BATCH_SAMPLES = 32;
// 512 * sizeof(Sample) = 6144 bytes en ESP8266; 2.56 s al objetivo.
// +3072 bytes frente a session_014; margen para esperas de red de 1.5 s.
// Una desconexión más larga pierde lecturas nuevas de forma contabilizada.
constexpr size_t FIFO_CAPACITY = 512;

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
    if (size_ == FIFO_CAPACITY) {
      ++droppedSamples_;
      return false; // Drop-newest: nunca sobrescribir las pendientes.
    }
    samples_[(head_ + size_) % FIFO_CAPACITY] = sample;
    ++size_;
    if (size_ > highWatermark_) highWatermark_ = size_;
    return true;
  }

  size_t size() const { return size_; }
  size_t highWatermark() const { return highWatermark_; }
  uint32_t nextIndex() const { return nextIndex_; }
  uint32_t droppedSamples() const { return droppedSamples_; }
  uint32_t maxSampleGapMs() const { return maxSampleGapMs_; }
  const Sample& at(size_t offset) const { return samples_[(head_ + offset) % FIFO_CAPACITY]; }

  // count proviene exclusivamente del lote aceptado localmente por publish().
  void acceptPublished(size_t count) {
    if (count > size_) return;
    head_ = (head_ + count) % FIFO_CAPACITY;
    size_ -= count;
  }

 private:
  Sample samples_[FIFO_CAPACITY] = {};
  size_t head_ = 0;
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
  for (size_t i = 0; i < count; ++i) {
    const Sample& sample = queue.at(i);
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
