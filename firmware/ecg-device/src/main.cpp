#include <Arduino.h>
#include <ESP8266WiFi.h>
#include <WiFiClientSecureBearSSL.h>
#include <PubSubClient.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <time.h>
#include <EcgCore.h>
#include <Schedule.h>

#include "secrets.h"

// ===============================
// Configuración general
// ===============================

const int ECG_PIN = A0;

using namespace EcgCore;

// La huella SHA1 del certificado TLS del broker MQTT se define en secrets.h.
// Si se regenera server.crt, debe actualizarse MQTT_SERVER_FINGERPRINT.

// Cadencias OBJETIVO, capacidad FIFO y límites de paquete en EcgCore.h.
// WiFi/TLS comparte CPU: los huecos reales se conservan, no se hace catch-up.

// Modo de visualización para Arduino Serial Plotter.
// Si está activado, la salida serie muestra únicamente valores numéricos.
const bool SERIAL_PLOTTER_MODE = false;

// Intervalo de salida hacia Arduino Serial Plotter.
// La adquisición tiene un objetivo de 200 Hz; se reduce la frecuencia de impresión
// para que el plotter muestre una ventana temporal mayor.
// 40 ms ≈ 25 puntos/s. Si el plotter muestra unas 50 muestras, se ven ≈ 2 s.
const unsigned long SERIAL_PLOTTER_INTERVAL_MS = 40;

// Logs de depuración por serie.
// Se desactivan automáticamente cuando se usa el modo Serial Plotter.
const bool DEBUG_SERIAL_LOGS = false;

// Actualización de pantalla OLED.
// Desactivada durante adquisición normal: transferir la pantalla por I2C
// interrumpe el loop. Permanecen los avisos de arranque/conexión.
const bool LIVE_DISPLAY_ENABLED = false;
const unsigned long DISPLAY_UPDATE_INTERVAL_MS = 1000;

// Estado general del dispositivo.
// En modo Serial Plotter no se imprime por serie para no ensuciar la gráfica.
const unsigned long STATUS_INTERVAL_MS = 60000;

// Intervalos de reconexión no bloqueantes.
const unsigned long WIFI_RECONNECT_INTERVAL_MS = 10000;
const unsigned long MQTT_RECONNECT_INTERVAL_MS = 5000;
const unsigned long NTP_CHECK_INTERVAL_MS = 5000;

// ===============================
// Configuración OLED
// ===============================

#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64
#define OLED_RESET -1
#define OLED_ADDRESS 0x3C

Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, OLED_RESET);

// ===============================
// Variables globales
// ===============================

SampleQueue sampleQueue;
char mqttPayload[PAYLOAD_BUFFER_BYTES];
bool mqttBufferReady = false;
uint32_t maxPublishDurationMs = 0;
uint32_t lastPublishDurationMs = 0;

#if ECG_ACQUISITION_DIAGNOSTICS
uint32_t diagnosticClockUs() { return static_cast<uint32_t>(micros()); }
EcgInstrumentation::AcquisitionDiagnostics acquisitionDiagnostics(diagnosticClockUs);

EcgInstrumentation::HeapSnapshot diagnosticHeapSnapshot() {
  EcgInstrumentation::HeapSnapshot snapshot;
  snapshot.freeAvailable = true;
#if defined(UMM_INFO)
  ESP.getHeapStats(&snapshot.freeBytes, &snapshot.largestBlock, &snapshot.fragmentationPct);
  snapshot.largestAvailable = true;
  snapshot.fragmentationAvailable = true;
#else
  snapshot.freeBytes = ESP.getFreeHeap();
  // Unavailable API remains JSON null; it does not mean zero fragmentation.
#endif
  return snapshot;
}

template <typename Work>
void diagnosticService(EcgInstrumentation::Service service, Work work) {
  const uint32_t start = micros();
  work();
  acquisitionDiagnostics.observeService(service, static_cast<uint32_t>(micros()) - start);
}
#endif

uint32_t publishPacingAnchorMs = 0;
unsigned long lastDisplayUpdateTime = 0;
unsigned long lastStatusTime = 0;
unsigned long lastSerialPlotterTime = 0;

unsigned long lastWifiReconnectAttempt = 0;
unsigned long lastMqttReconnectAttempt = 0;
unsigned long lastNtpCheckTime = 0;

int lastEcgValue = 0;
int lastSerialPlotterValue = 0;

// Última muestra adquirida realmente.
// Se usan en MQTT para que sample_index y time_ms correspondan a la muestra,
// no al instante posterior de publicación.
unsigned long lastEcgSampleIndex = 0;
unsigned long lastEcgTimeMs = 0;

bool lastPublishOk = false;
bool timeSynced = false;
bool ntpConfigured = false;

// ===============================
// Cliente TLS + MQTT
// ===============================

BearSSL::WiFiClientSecure secureClient;
PubSubClient mqttClient(secureClient);

// ===============================
// Utilidades OLED
// ===============================

void showBootMessage(const char* line1, const char* line2 = "", const char* line3 = "") {
  display.clearDisplay();
  display.setTextSize(1);
  display.setTextColor(SSD1306_WHITE);

  display.setCursor(0, 0);
  display.println("ECG DEVICE");

  display.setCursor(0, 16);
  display.println(line1);

  if (strlen(line2) > 0) {
    display.setCursor(0, 28);
    display.println(line2);
  }

  if (strlen(line3) > 0) {
    display.setCursor(0, 40);
    display.println(line3);
  }

  display.display();
}

void updateDisplay() {
  display.clearDisplay();
  display.setTextSize(1);
  display.setTextColor(SSD1306_WHITE);

  display.setCursor(0, 0);
  display.println("ECG DEVICE");

  display.setCursor(0, 12);
  display.print("WiFi:");
  display.print(WiFi.status() == WL_CONNECTED ? "OK" : "ERR");

  display.setCursor(64, 12);
  display.print("TLS:");
  display.print(timeSynced ? "OK" : "TIME?");

  display.setCursor(0, 24);
  display.print("MQTT:");
  display.print(mqttClient.connected() ? "OK" : "ERR");

  display.setCursor(0, 36);
  display.print("A0:");
  display.print(lastEcgValue);

  display.setCursor(64, 36);
  display.print("PUB:");
  display.print(lastPublishOk ? "OK" : "--");

  if (WiFi.status() == WL_CONNECTED) {
    display.setCursor(0, 52);
    display.print("IP:");
    display.print(WiFi.localIP());
  }

  display.display();
}

void initDisplay() {
  Wire.begin(D2, D1); // SDA = D2, SCL = D1 en Wemos D1 mini

  if (!display.begin(SSD1306_SWITCHCAPVCC, OLED_ADDRESS)) {
    if (DEBUG_SERIAL_LOGS) {
      Serial.println("No se ha podido inicializar la pantalla OLED.");
    }

    while (true) {
      delay(1000);
    }
  }

  showBootMessage("OLED: OK", "MQTT TLS", "Iniciando...");
  delay(1500);
}

// ===============================
// WiFi no bloqueante
// ===============================

void startWiFiConnection(unsigned long currentTime) {
  lastWifiReconnectAttempt = currentTime;

  if (DEBUG_SERIAL_LOGS) {
    Serial.println();
    Serial.println("=================================");
    Serial.println("Iniciando conexion WiFi...");
    Serial.print("SSID: ");
    Serial.println(WIFI_SSID);
    Serial.println("=================================");
  }

  showBootMessage("WiFi...", WIFI_SSID);

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
}

void handleWiFiConnection(unsigned long currentTime) {
  if (WiFi.status() == WL_CONNECTED) {
    return;
  }

  if (currentTime - lastWifiReconnectAttempt >= WIFI_RECONNECT_INTERVAL_MS) {
    if (DEBUG_SERIAL_LOGS) {
      Serial.println("WiFi desconectado. Reintentando conexion...");
    }

    startWiFiConnection(currentTime);
  }
}

// ===============================
// Sincronización horaria no bloqueante
// ===============================

void handleTimeSync(unsigned long currentTime) {
  if (WiFi.status() != WL_CONNECTED) {
    ntpConfigured = false;
    timeSynced = false;
    return;
  }

  if (!ntpConfigured) {
    if (DEBUG_SERIAL_LOGS) {
      Serial.println("Configurando NTP para TLS...");
    }

    configTime(0, 0, "pool.ntp.org", "time.nist.gov");
    ntpConfigured = true;
    lastNtpCheckTime = currentTime;
    return;
  }

  if (timeSynced) {
    return;
  }

  if (currentTime - lastNtpCheckTime >= NTP_CHECK_INTERVAL_MS) {
    lastNtpCheckTime = currentTime;

    time_t now = time(nullptr);

    if (now >= 100000) {
      timeSynced = true;

      if (DEBUG_SERIAL_LOGS) {
        Serial.println("Hora sincronizada correctamente.");
        Serial.print("Epoch: ");
        Serial.println(now);
      }
    } else if (DEBUG_SERIAL_LOGS) {
      Serial.println("Hora NTP todavia no sincronizada.");
    }
  }
}

// ===============================
// Reintentos MQTT espaciados; connect/write TLS son operaciones síncronas.
// ===============================

void handleMqttConnection(unsigned long currentTime) {
  if (!mqttBufferReady) return;
  if (WiFi.status() != WL_CONNECTED) {
    lastPublishOk = false;
    return;
  }

  if (mqttClient.connected()) {
    return;
  }

  if (currentTime - lastMqttReconnectAttempt < MQTT_RECONNECT_INTERVAL_MS) {
    return;
  }

  lastMqttReconnectAttempt = currentTime;

  if (DEBUG_SERIAL_LOGS) {
    Serial.println();
    Serial.print("Intentando conexion MQTT TLS: ");
    Serial.print(MQTT_SERVER);
    Serial.print(":");
    Serial.println(MQTT_PORT);
  }

  String clientId = String("ecg-device-") + DEVICE_ID + "-" + String(ESP.getChipId());

#if ECG_ACQUISITION_DIAGNOSTICS
  const uint32_t connectStartUs = micros();
#endif
  const bool connected = mqttClient.connect(clientId.c_str(), MQTT_USER, MQTT_PASSWORD);
#if ECG_ACQUISITION_DIAGNOSTICS
  acquisitionDiagnostics.observeService(EcgInstrumentation::MQTT_CONNECT_CALL,
    static_cast<uint32_t>(micros()) - connectStartUs);
#endif
  if (connected) {
    if (DEBUG_SERIAL_LOGS) {
      Serial.println("Conexion MQTT TLS establecida correctamente.");
    }

    showBootMessage("MQTT TLS: OK", "Broker conectado");
  } else {
    lastPublishOk = false;

    if (DEBUG_SERIAL_LOGS) {
      Serial.print("Error MQTT TLS, rc=");
      Serial.print(mqttClient.state());
      Serial.println(". Se reintentara mas adelante.");
    }

    showBootMessage("MQTT TLS: ERROR", "Reintento posterior");
  }
}

// ===============================
// Estado del dispositivo
// ===============================

void handleDeviceStatus(unsigned long currentTime) {
  if (currentTime - lastStatusTime < STATUS_INTERVAL_MS) {
    return;
  }

  lastStatusTime = currentTime;

  // En modo Serial Plotter no se imprime estado por serie,
  // porque cualquier texto rompería la visualización.
  if (DEBUG_SERIAL_LOGS) {
    Serial.println();
    Serial.println("===== Estado dispositivo ECG =====");
    Serial.print("time_ms=");
    Serial.println(currentTime);
    Serial.print("wifi_status=");
    Serial.println(WiFi.status() == WL_CONNECTED ? "connected" : "disconnected");
    Serial.print("mqtt_tls_status=");
    Serial.println(mqttClient.connected() ? "connected" : "disconnected");
    Serial.print("time_synced=");
    Serial.println(timeSynced ? "true" : "false");
    Serial.print("last_ecg_value=");
    Serial.println(lastEcgValue);
    Serial.print("last_ecg_sample_index=");
    Serial.println(lastEcgSampleIndex);
    Serial.print("last_ecg_time_ms=");
    Serial.println(lastEcgTimeMs);
    Serial.print("last_serial_plotter_value=");
    Serial.println(lastSerialPlotterValue);
    Serial.print("last_publish_ok=");
    Serial.println(lastPublishOk ? "true" : "false");
    Serial.println("==================================");
  }
}

// ===============================
// Visualización Serial Plotter
// ===============================

void handleSerialPlotterOutput(unsigned long currentTime, int rawValue) {
  if (currentTime - lastSerialPlotterTime < SERIAL_PLOTTER_INTERVAL_MS) {
    return;
  }

  lastSerialPlotterTime = currentTime;
  lastSerialPlotterValue = rawValue;

  // Se imprime el valor crudo de A0, sin filtrado ni transformación.
  Serial.println(lastSerialPlotterValue);
}

// ===============================
// Publicación MQTT
// ===============================

void publishEcgBatch() {
  if (!mqttClient.connected()) {
    lastPublishOk = false;
    return;
  }

  const uint32_t started = millis();
#if ECG_ACQUISITION_DIAGNOSTICS
  const uint32_t attemptStartUs = micros();
  acquisitionDiagnostics.beginAttempt(sampleQueue, millis(), attemptStartUs);
  const uint32_t heapBeforeStartUs = micros();
  const EcgInstrumentation::HeapSnapshot heapBefore = diagnosticHeapSnapshot();
  acquisitionDiagnostics.heapBefore(heapBefore, static_cast<uint32_t>(micros()) - heapBeforeStartUs);
#endif
  PublishDiagnostics diagnostics;
#if ECG_ACQUISITION_DIAGNOSTICS
  diagnostics.freeHeapBytes = heapBefore.freeBytes;
#else
  diagnostics.freeHeapBytes = ESP.getFreeHeap();
#endif
  diagnostics.oldestSampleAgeMs = sampleQueue.size() ? started - sampleQueue.at(0).time_ms : 0;
  const auto publish = [](const char* payload, size_t length) {
      return mqttClient.publish(MQTT_TOPIC,
        reinterpret_cast<const uint8_t*>(payload), static_cast<unsigned int>(length), false);
    };
#if ECG_ACQUISITION_DIAGNOSTICS
  lastPublishOk = publishBatchWithObserver(sampleQueue, mqttPayload, sizeof(mqttPayload),
    publish, maxPublishDurationMs, lastPublishDurationMs, diagnostics, acquisitionDiagnostics);
#else
  lastPublishOk = publishBatch(sampleQueue, mqttPayload, sizeof(mqttPayload),
    publish, maxPublishDurationMs, lastPublishDurationMs, diagnostics);
#endif
  // El lote actual informa del intento anterior; su propio coste aún no se conoce.
  lastPublishDurationMs = millis() - started;
  if (lastPublishDurationMs > maxPublishDurationMs) maxPublishDurationMs = lastPublishDurationMs;

#if ECG_ACQUISITION_DIAGNOSTICS
  const uint32_t heapAfterStartUs = micros();
  const EcgInstrumentation::HeapSnapshot heapAfter = diagnosticHeapSnapshot();
  acquisitionDiagnostics.heapAfter(heapAfter, static_cast<uint32_t>(micros()) - heapAfterStartUs);
  const uint32_t attemptEndUs = micros();
  acquisitionDiagnostics.completeAttempt(sampleQueue, millis(), attemptEndUs);
#endif

  if (DEBUG_SERIAL_LOGS && !lastPublishOk) {
    Serial.print("Error publicando MQTT. mqtt_connected=");
    Serial.print(mqttClient.connected() ? "true" : "false");
    Serial.print(", mqtt_state=");
    Serial.println(mqttClient.state());
  }

  if (DEBUG_SERIAL_LOGS) {
    Serial.print("mqtt_topic=");
    Serial.print(MQTT_TOPIC);
    Serial.print(", published=");
    Serial.print(lastPublishOk ? "true" : "false");
    Serial.print(", payload=");
    Serial.println(mqttPayload);
  }
}

// ===============================
// Setup
// ===============================

void acquireIfDue();

void setup() {
  Serial.begin(115200);
  delay(1000);

  if (DEBUG_SERIAL_LOGS) {
    Serial.println();
    Serial.println("=================================");
    Serial.println("Dispositivo ECG - MQTT TLS + A0 + OLED");
    Serial.println("Placa: WeMos D1 R2 and mini");
    Serial.println("Entrada analogica: A0");
    Serial.println("Pantalla OLED: 0x3C");
    Serial.println("Protocolo: MQTT sobre TLS");
    Serial.println("Validacion TLS: fingerprint del broker");
    Serial.print("Device ID: ");
    Serial.println(DEVICE_ID);
    Serial.print("Session ID: ");
    Serial.println(SESSION_ID);
    Serial.print("Subject ID: ");
    Serial.println(SUBJECT_ID);
    Serial.print("Frecuencia adquisicion Hz: ");
    Serial.println(ACQUISITION_SAMPLING_RATE_HZ);
    Serial.print("Intervalo adquisicion ms: ");
    Serial.println(SAMPLE_INTERVAL_MS);
    Serial.print("Intervalo publicacion MQTT ms: ");
    Serial.println(PUBLISH_INTERVAL_MS);
    Serial.print("Modo Serial Plotter: ");
    Serial.println(SERIAL_PLOTTER_MODE ? "ACTIVADO" : "DESACTIVADO");
    Serial.println("Salida Serial Plotter: A0_CRUDO");
    Serial.print("Intervalo Serial Plotter ms: ");
    Serial.println(SERIAL_PLOTTER_INTERVAL_MS);
    Serial.println("Reintentos espaciados; TLS/MQTT sincrono puede bloquear");
    Serial.println("=================================");
  }

  initDisplay();

  unsigned long currentTime = millis();

  // Se inicia la conexión WiFi, pero no se bloquea indefinidamente
  // esperando a que esté disponible.
  startWiFiConnection(currentTime);

  // Validación del certificado del broker mediante fingerprint.
  // Esto evita usar setInsecure() y permite comprobar que se conecta
  // al broker esperado.
  secureClient.setFingerprint(MQTT_SERVER_FINGERPRINT);

  // session_010: todos los huecos grandes separaban lotes. TX por defecto
  // (512 bytes) fragmentaba cada lote y BearSSL esperaba ACK TCP por fragmento.
  // RX conserva el máximo estándar de 16 KiB; TX permite un lote completo.
  // Sigue siendo síncrono: reducir fragmentos no garantiza lecturas cada 5 ms.
  secureClient.setBufferSizes(16384, TLS_TX_BUFFER_BYTES);

  // Reserva única del buffer interno de PubSubClient; sin allocation por muestra.
  mqttBufferReady = mqttClient.setBufferSize(MQTT_BUFFER_BYTES);
  if (!mqttBufferReady) showBootMessage("MQTT BUFFER ERROR", "No se publicara");

  // Reduce el tiempo de espera interno de PubSubClient.
  // Si MQTT falla, el firmware no debe bloquear indefinidamente
  // la lectura de A0 ni la salida hacia Serial Plotter.
  mqttClient.setSocketTimeout(2);

  mqttClient.setServer(MQTT_SERVER, MQTT_PORT);

  if (mqttBufferReady) updateDisplay();

  // CONT/usuario, no interrupción: se atiende también cuando TCP cede CPU
  // esperando ACK. Una sola reserva al registrar; sin allocation por lectura.
  if (!schedule_recurrent_function_us([]() {
        acquireIfDue();
        return true;
      }, SAMPLE_INTERVAL_MS * 1000)) {
    mqttBufferReady = false;
    showBootMessage("ACQ SCHEDULE ERROR", "No se publicara");
  }
}

// ===============================
// Loop principal
// ===============================

void acquireIfDue() {
  const uint32_t currentTime = millis();
  sampleQueue.acquireIfDue(currentTime, [currentTime]() -> uint16_t {
    // Timestamp inmediatamente antes de la llamada real. El core con WiFi
    // puede cachear analogRead unos 5 ms: esto no certifica conversión nueva.
    lastEcgSampleIndex = sampleQueue.nextIndex();
    lastEcgTimeMs = currentTime;
#if ECG_ACQUISITION_DIAGNOSTICS
    const uint32_t readStartUs = micros();
#endif
    lastEcgValue = analogRead(ECG_PIN);
#if ECG_ACQUISITION_DIAGNOSTICS
    acquisitionDiagnostics.observeAcquisition(currentTime,
      static_cast<uint32_t>(micros()) - readStartUs, SAMPLE_INTERVAL_MS);
#endif
    return static_cast<uint16_t>(lastEcgValue);
  });
}

void loop() {
  // Una lectura como máximo por comprobación. Nunca se atribuyen lecturas al pasado.
  acquireIfDue();
#if ECG_ACQUISITION_DIAGNOSTICS
  diagnosticService(EcgInstrumentation::WIFI_HANDLER, []() { handleWiFiConnection(millis()); });
  diagnosticService(EcgInstrumentation::NTP_HANDLER, []() { handleTimeSync(millis()); });
#else
  handleWiFiConnection(millis());
  handleTimeSync(millis());
#endif
  handleMqttConnection(millis());
  acquireIfDue(); // Permite observar el hueco real de una conexión TLS lenta.

  if (mqttClient.connected()) {
#if ECG_ACQUISITION_DIAGNOSTICS
    diagnosticService(EcgInstrumentation::MQTT_LOOP_CALL, []() { mqttClient.loop(); });
#else
    mqttClient.loop();
#endif
  }
  acquireIfDue();

  unsigned long currentTime = millis();
  if (batchPublishDue(currentTime, publishPacingAnchorMs, sampleQueue.size(), lastPublishOk)) {
    if (mqttClient.connected() && sampleQueue.size() > 0) {
      publishEcgBatch();
    } else {
      lastPublishOk = false;
    }
    // Un éxito se espacia desde el inicio. Un fallo deja un intervalo normal
    // desde el final del intento, aunque la llamada de red haya sido lenta.
    publishPacingAnchorMs = lastPublishOk ? currentTime : millis();
    // Un lote por turno, sin bucle de drenaje que monopolice adquisición.
    acquireIfDue();
  }

  currentTime = millis();
  // La tarea recurrente no puede imprimir ni ceder CPU; salida sólo en loop.
  if (SERIAL_PLOTTER_MODE) handleSerialPlotterOutput(currentTime, lastEcgValue);
  if (LIVE_DISPLAY_ENABLED && currentTime - lastDisplayUpdateTime >= DISPLAY_UPDATE_INTERVAL_MS) {
    lastDisplayUpdateTime = currentTime;
    updateDisplay();
  }
  handleDeviceStatus(millis());
}
