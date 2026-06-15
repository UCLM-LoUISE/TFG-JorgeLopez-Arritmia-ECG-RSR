#include <Arduino.h>
#include <ESP8266WiFi.h>
#include <WiFiClientSecureBearSSL.h>
#include <PubSubClient.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <time.h>

#include "secrets.h"

// ===============================
// Configuración general
// ===============================

const int ECG_PIN = A0;

const char* DEVICE_ID = "ecg_001";
const char* SESSION_ID = "session_001";
const char* SUBJECT_ID = "subject_001";

const char* MQTT_TOPIC = "ecg/devices/ecg_001/samples";

// Huella SHA1 del certificado TLS del broker Mosquitto de pruebas.
// No es una credencial secreta: se utiliza para validar que el ESP8266
// se conecta al broker esperado durante el prototipo del TFG.
// Si se regenera el certificado del broker, esta huella debe actualizarse.
//
// Esta solución se considera adecuada para el prototipo académico.
// En un despliegue real sería recomendable una gestión formal de certificados,
// rotación de credenciales, control de acceso más completo y auditoría.
static const uint8_t MQTT_SERVER_FINGERPRINT[20] = {
  0x54, 0x0C, 0xFB, 0x3A, 0x54,
  0xFC, 0x39, 0xC0, 0xE1, 0xFB,
  0x27, 0x4E, 0x74, 0x76, 0x28,
  0x85, 0x55, 0x8C, 0x6D, 0x23
};

// 100 Hz aproximados: una lectura cada 10 ms.
const unsigned long SAMPLE_INTERVAL_MS = 10;

// Publicación MQTT inicial: 10 mensajes por segundo.
// Se publica menos que la frecuencia de lectura para no sobrecargar
// el prototipo durante las pruebas iniciales.
const unsigned long PUBLISH_INTERVAL_MS = 100;

// Modo de visualización para Arduino Serial Plotter.
// Si está activado, la salida serie muestra únicamente el valor leído desde A0.
const bool SERIAL_PLOTTER_MODE = true;

// Logs de depuración por serie.
// Se desactivan automáticamente cuando se usa el modo Serial Plotter.
const bool DEBUG_SERIAL_LOGS = !SERIAL_PLOTTER_MODE;

// Actualización de pantalla OLED.
const unsigned long DISPLAY_UPDATE_INTERVAL_MS = 250;

const unsigned long WIFI_TIMEOUT_MS = 20000;
const unsigned long NTP_TIMEOUT_MS = 20000;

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

unsigned long sampleIndex = 0;
unsigned long lastSampleTime = 0;
unsigned long lastPublishTime = 0;
unsigned long lastDisplayUpdateTime = 0;

int lastEcgValue = 0;
bool lastPublishOk = false;
bool timeSynced = false;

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
// Conexión WiFi
// ===============================

void connectToWiFi() {
  if (DEBUG_SERIAL_LOGS) {
    Serial.println();
    Serial.println("=================================");
    Serial.println("Conectando a WiFi...");
    Serial.print("SSID: ");
    Serial.println(WIFI_SSID);
    Serial.println("=================================");
  }

  showBootMessage("WiFi...", WIFI_SSID);

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  unsigned long startAttemptTime = millis();

  while (WiFi.status() != WL_CONNECTED &&
         millis() - startAttemptTime < WIFI_TIMEOUT_MS) {
    if (DEBUG_SERIAL_LOGS) {
      Serial.print(".");
    }

    delay(500);
  }

  if (DEBUG_SERIAL_LOGS) {
    Serial.println();
  }

  if (WiFi.status() == WL_CONNECTED) {
    if (DEBUG_SERIAL_LOGS) {
      Serial.println("Conexion WiFi establecida correctamente.");
      Serial.print("Direccion IP: ");
      Serial.println(WiFi.localIP());
      Serial.print("Intensidad de senal RSSI: ");
      Serial.print(WiFi.RSSI());
      Serial.println(" dBm");
    }

    showBootMessage("WiFi: OK", WiFi.localIP().toString().c_str());
    delay(1000);
  } else {
    if (DEBUG_SERIAL_LOGS) {
      Serial.println("No se pudo conectar a la red WiFi.");
    }

    showBootMessage("WiFi: ERROR", "Revisar red");
    delay(2000);
  }
}

// ===============================
// Sincronización horaria para TLS
// ===============================

void syncTimeForTLS() {
  if (DEBUG_SERIAL_LOGS) {
    Serial.println();
    Serial.println("Sincronizando hora mediante NTP para validar TLS...");
  }

  showBootMessage("NTP...", "Sincronizando");

  configTime(0, 0, "pool.ntp.org", "time.nist.gov");

  unsigned long startAttemptTime = millis();
  time_t now = time(nullptr);

  while (now < 100000 &&
         millis() - startAttemptTime < NTP_TIMEOUT_MS) {
    delay(500);

    if (DEBUG_SERIAL_LOGS) {
      Serial.print(".");
    }

    now = time(nullptr);
  }

  if (DEBUG_SERIAL_LOGS) {
    Serial.println();
  }

  if (now >= 100000) {
    timeSynced = true;

    if (DEBUG_SERIAL_LOGS) {
      Serial.println("Hora sincronizada correctamente.");
      Serial.print("Epoch: ");
      Serial.println(now);
    }

    showBootMessage("NTP: OK", "TLS preparado");
    delay(1000);
  } else {
    timeSynced = false;

    if (DEBUG_SERIAL_LOGS) {
      Serial.println("No se pudo sincronizar la hora.");
      Serial.println("TLS puede fallar si el certificado requiere fecha valida.");
    }

    showBootMessage("NTP: ERROR", "TLS puede fallar");
    delay(1500);
  }
}

// ===============================
// Conexión MQTT TLS
// ===============================

void connectToMqtt() {
  while (!mqttClient.connected()) {
    if (DEBUG_SERIAL_LOGS) {
      Serial.println();
      Serial.print("Conectando a broker MQTT TLS: ");
      Serial.print(MQTT_SERVER);
      Serial.print(":");
      Serial.println(MQTT_PORT);
    }

    showBootMessage("MQTT TLS...", MQTT_SERVER);

    String clientId = String("ecg-device-") + DEVICE_ID + "-" + String(ESP.getChipId());

    if (mqttClient.connect(clientId.c_str(), MQTT_USER, MQTT_PASSWORD)) {
      if (DEBUG_SERIAL_LOGS) {
        Serial.println("Conexion MQTT TLS establecida correctamente.");
      }

      showBootMessage("MQTT TLS: OK", "Broker conectado");
      delay(1000);
    } else {
      if (DEBUG_SERIAL_LOGS) {
        Serial.print("Error MQTT TLS, rc=");
        Serial.print(mqttClient.state());
        Serial.println(". Reintentando en 5 segundos...");
      }

      char errorLine[24];
      snprintf(errorLine, sizeof(errorLine), "rc=%d", mqttClient.state());

      showBootMessage("MQTT TLS: ERROR", errorLine);
      delay(5000);
    }
  }
}

// ===============================
// Publicación MQTT
// ===============================

void publishEcgSample(unsigned long currentTime) {
  char payload[400];

  snprintf(
    payload,
    sizeof(payload),
    "{\"device_id\":\"%s\",\"session_id\":\"%s\",\"subject_id\":\"%s\",\"protocol\":\"mqtt_tls\",\"source\":\"A0\",\"lead\":\"unknown\",\"sample_index\":%lu,\"time_ms\":%lu,\"acquisition_sampling_rate_hz\":100,\"publish_interval_ms\":100,\"value\":%d}",
    DEVICE_ID,
    SESSION_ID,
    SUBJECT_ID,
    sampleIndex,
    currentTime,
    lastEcgValue
  );

  lastPublishOk = mqttClient.publish(MQTT_TOPIC, payload);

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
    Serial.println(payload);
  }
}

// ===============================
// Setup
// ===============================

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

    if (SERIAL_PLOTTER_MODE) {
      Serial.println("Modo Serial Plotter: ACTIVADO");
    } else {
      Serial.println("Modo Serial Plotter: DESACTIVADO");
    }

    Serial.println("=================================");
  }

  initDisplay();

  connectToWiFi();

  if (WiFi.status() == WL_CONNECTED) {
    syncTimeForTLS();
  }

  // Validación del certificado del broker mediante fingerprint.
  // Esto evita usar setInsecure() y permite comprobar que se conecta
  // al broker esperado.
  secureClient.setFingerprint(MQTT_SERVER_FINGERPRINT);

  // Aumenta el tamaño máximo del paquete MQTT.
  // Es necesario porque el payload JSON incluye identificadores,
  // metadatos de adquisición y parámetros de publicación.
  mqttClient.setBufferSize(512);

  mqttClient.setServer(MQTT_SERVER, MQTT_PORT);

  if (WiFi.status() == WL_CONNECTED) {
    connectToMqtt();
  }

  updateDisplay();
}

// ===============================
// Loop principal
// ===============================

void loop() {
  if (WiFi.status() != WL_CONNECTED) {
    if (DEBUG_SERIAL_LOGS) {
      Serial.println("WiFi desconectado. Reintentando conexion...");
    }

    connectToWiFi();

    if (WiFi.status() == WL_CONNECTED) {
      syncTimeForTLS();
    }
  }

  if (!mqttClient.connected()) {
    connectToMqtt();
  }

  mqttClient.loop();

  unsigned long currentTime = millis();

  if (currentTime - lastSampleTime >= SAMPLE_INTERVAL_MS) {
    lastSampleTime = currentTime;

    lastEcgValue = analogRead(ECG_PIN);

    if (SERIAL_PLOTTER_MODE) {
      Serial.println(lastEcgValue);
    } else {
      Serial.print("sample=");
      Serial.print(sampleIndex);
      Serial.print(", time_ms=");
      Serial.print(currentTime);
      Serial.print(", A0=");
      Serial.print(lastEcgValue);
      Serial.print(", wifi_status=");
      Serial.print(WiFi.status() == WL_CONNECTED ? "connected" : "disconnected");
      Serial.print(", mqtt_tls_status=");
      Serial.println(mqttClient.connected() ? "connected" : "disconnected");
    }

    sampleIndex++;
  }

  if (currentTime - lastPublishTime >= PUBLISH_INTERVAL_MS) {
    lastPublishTime = currentTime;

    if (mqttClient.connected()) {
      publishEcgSample(currentTime);
    } else {
      lastPublishOk = false;
    }
  }

  if (currentTime - lastDisplayUpdateTime >= DISPLAY_UPDATE_INTERVAL_MS) {
    lastDisplayUpdateTime = currentTime;
    updateDisplay();
  }
}