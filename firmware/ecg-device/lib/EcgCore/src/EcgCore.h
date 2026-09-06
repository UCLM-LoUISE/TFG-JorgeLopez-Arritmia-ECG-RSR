#ifndef ECG_CORE_H
#define ECG_CORE_H

#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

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
// 256 * sizeof(Sample) = 3072 bytes en ESP8266; 1.28 s al objetivo.
// Una desconexión más larga pierde lecturas nuevas de forma contabilizada.
constexpr size_t FIFO_CAPACITY = 256;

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
  "\"max_publish_duration_ms\":4294967295,\"last_publish_duration_ms\":4294967295,\"samples\":[") - 1
  + sizeof(DEVICE_ID) - 1 + sizeof(SESSION_ID) - 1 + sizeof(SUBJECT_ID) - 1;
constexpr size_t MAX_SAMPLE_BYTES = sizeof(
  "{\"sample_index\":4294967295,\"time_ms\":4294967295,\"value\":1023}") - 1;
constexpr size_t MAX_PAYLOAD_BYTES = MAX_HEADER_BYTES
  + MAX_BATCH_SAMPLES * MAX_SAMPLE_BYTES + (MAX_BATCH_SAMPLES - 1) + 2;
constexpr size_t PAYLOAD_BUFFER_BYTES = MAX_PAYLOAD_BYTES + 1; // NUL, fuera del MQTT.
// PubSubClient reserva hasta 5 bytes de cabecera + 2 de longitud del topic.
constexpr size_t REQUIRED_MQTT_BYTES = 5 + 2 + sizeof(MQTT_TOPIC) - 1 + MAX_PAYLOAD_BYTES;
// Redondeo superior a bloques de 128 bytes: margen explícito, sin payload truncado.
constexpr size_t MQTT_BUFFER_BYTES = ((REQUIRED_MQTT_BYTES + 127) / 128) * 128;
static_assert(MQTT_BUFFER_BYTES <= UINT16_MAX, "Buffer PubSubClient fuera de rango");
// BearSSL 3.1.2 redondea el fragmento a potencias de dos. El paquete máximo
// de 2389 bytes necesita 4096 de aplicación, no basta un buffer de 2432.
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
    return true;
  }

  size_t size() const { return size_; }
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
  uint32_t nextIndex_ = 0;
  uint32_t droppedSamples_ = 0;
  uint32_t previousTime_ = 0;
  uint32_t maxSampleGapMs_ = 0;
  bool hasPrevious_ = false;
  bool acquiring_ = false;
};

inline size_t serializeBatch(const SampleQueue& queue, char* payload, size_t capacity,
                             size_t& sampleCount, uint32_t maxPublishDurationMs = 0,
                             uint32_t lastPublishDurationMs = 0) {
  sampleCount = 0;
  if (!payload || capacity == 0 || queue.size() == 0) return 0;
  int written = snprintf(payload, capacity,
    "{\"type\":\"ecg_batch\",\"device_id\":\"%s\",\"session_id\":\"%s\",\"subject_id\":\"%s\","
    "\"protocol\":\"mqtt_tls\",\"source\":\"A0\",\"lead\":\"unknown\","
    "\"acquisition_sampling_rate_hz\":%lu,\"publish_interval_ms\":%lu,"
    "\"dropped_samples\":%lu,\"max_sample_gap_ms\":%lu,\"max_publish_duration_ms\":%lu,"
    "\"last_publish_duration_ms\":%lu,\"samples\":[",
    DEVICE_ID, SESSION_ID, SUBJECT_ID,
    static_cast<unsigned long>(ACQUISITION_SAMPLING_RATE_HZ),
    static_cast<unsigned long>(PUBLISH_INTERVAL_MS),
    static_cast<unsigned long>(queue.droppedSamples()),
    static_cast<unsigned long>(queue.maxSampleGapMs()),
    static_cast<unsigned long>(maxPublishDurationMs),
    static_cast<unsigned long>(lastPublishDurationMs));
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
  payload[used++] = '}';
  payload[used] = '\0';
  sampleCount = count;
  return used;
}

template <typename Publish>
bool publishBatch(SampleQueue& queue, char* payload, size_t capacity,
                  Publish publish, uint32_t maxPublishDurationMs = 0,
                  uint32_t lastPublishDurationMs = 0) {
  size_t count = 0;
  const size_t length = serializeBatch(queue, payload, capacity, count,
                                       maxPublishDurationMs, lastPublishDurationMs);
  if (length == 0 || !publish(payload, length)) return false;
  // QoS 0: aceptación local de la librería. NO es ACK del broker/backend.
  queue.acceptPublished(count);
  return true;
}

} // namespace EcgCore
#endif
