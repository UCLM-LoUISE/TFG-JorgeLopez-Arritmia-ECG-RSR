#include <Arduino.h>
#include <ESP8266WiFi.h>
#include <PubSubClient.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include "secrets.h"

// ===============================
// Configuracion general
// ===============================

const int ECG_PIN = A0;

const char* DEVICE_ID = "ecg_001";
const char* MQTT_TOPIC = "ecg/devices/ecg_001/samples";

// 100 Hz de lectura aproximada: una muestra cada 10 ms
const unsigned long SAMPLE_INTERVAL_MS = 10;

// Publicacion inicial MQTT: 10 mensajes por segundo
// Se mantiene menor que la frecuencia de lectura para no sobrecargar la prueba inicial.
const unsigned long PUBLISH_INTERVAL_MS = 100;

const unsigned long WIFI_TIMEOUT_MS = 20000;

// ===============================
// Configuracion OLED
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

const unsigned long DISPLAY_UPDATE_INTERVAL_MS = 250;

int lastEcgValue = 0;
bool lastPublishOk = false;

WiFiClient espClient;
PubSubClient mqttClient(espClient);

// ===============================
// Pantalla OLED
// ===============================

void updateDisplay() {
  display.clearDisplay();
  display.setTextSize(1);
  display.setTextColor(SSD1306_WHITE);

  display.setCursor(0, 0);
  display.println("ECG DEVICE");

  display.setCursor(0, 12);
  display.print("WiFi: ");
  display.println(WiFi.status() == WL_CONNECTED ? "OK" : "ERROR");

  display.setCursor(0, 24);
  display.print("MQTT: ");
  display.println(mqttClient.connected() ? "OK" : "ERROR");

  display.setCursor(0, 36);
  display.print("A0: ");
  display.println(lastEcgValue);

  display.setCursor(0, 48);
  display.print("Pub: ");
  display.print(lastPublishOk ? "OK" : "--");

  if (WiFi.status() == WL_CONNECTED) {
    display.setCursor(64, 48);
    display.print("IP:");
    display.print(WiFi.localIP()[3]);
  }

  display.display();
}

void initDisplay() {
  Wire.begin(D2, D1); // SDA = D2, SCL = D1 en Wemos D1 mini

  if (!display.begin(SSD1306_SWITCHCAPVCC, OLED_ADDRESS)) {
    Serial.println("No se ha podido inicializar la pantalla OLED.");
    while (true) {
      delay(1000);
    }
  }

  display.clearDisplay();
  display.setTextSize(1);
  display.setTextColor(SSD1306_WHITE);

  display.setCursor(0, 0);
  display.println("ECG DEVICE");
  display.println("OLED: OK");
  display.println("I2C: 0x3C");
  display.println("Iniciando...");
  display.display();

  delay(1500);
}

// ===============================
// Conexion WiFi
// ===============================

void connectToWiFi() {
  Serial.println();
  Serial.println("=================================");
  Serial.println("Conectando a WiFi...");
  Serial.print("SSID: ");
  Serial.println(WIFI_SSID);
  Serial.println("=================================");

  display.clearDisplay();
  display.setCursor(0, 0);
  display.println("ECG DEVICE");
  display.println("WiFi...");
  display.display();

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  unsigned long startAttemptTime = millis();

  while (WiFi.status() != WL_CONNECTED &&
         millis() - startAttemptTime < WIFI_TIMEOUT_MS) {
    Serial.print(".");
    delay(500);
  }

  Serial.println();

  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("Conexion WiFi establecida correctamente.");
    Serial.print("Direccion IP: ");
    Serial.println(WiFi.localIP());
    Serial.print("Intensidad de senal RSSI: ");
    Serial.print(WiFi.RSSI());
    Serial.println(" dBm");

    display.clearDisplay();
    display.setCursor(0, 0);
    display.println("ECG DEVICE");
    display.println("WiFi: OK");
    display.print("IP: ");
    display.println(WiFi.localIP());
    display.display();
    delay(1000);
  } else {
    Serial.println("No se pudo conectar a la red WiFi.");
    Serial.println("Revisa SSID, contrasena o hotspot del telefono.");

    display.clearDisplay();
    display.setCursor(0, 0);
    display.println("ECG DEVICE");
    display.println("WiFi: ERROR");
    display.println("Revisar red");
    display.display();
  }
}

// ===============================
// Conexion MQTT
// ===============================

void connectToMqtt() {
  while (!mqttClient.connected()) {
    Serial.println();
    Serial.print("Conectando a broker MQTT: ");
    Serial.print(MQTT_SERVER);
    Serial.print(":");
    Serial.println(MQTT_PORT);

    display.clearDisplay();
    display.setCursor(0, 0);
    display.println("ECG DEVICE");
    display.println("MQTT...");
    display.display();

    String clientId = String("ecg-device-") + DEVICE_ID + "-" + String(ESP.getChipId());

    if (mqttClient.connect(clientId.c_str())) {
      Serial.println("Conexion MQTT establecida correctamente.");

      display.clearDisplay();
      display.setCursor(0, 0);
      display.println("ECG DEVICE");
      display.println("MQTT: OK");
      display.display();
      delay(1000);
    } else {
      Serial.print("Error MQTT, rc=");
      Serial.print(mqttClient.state());
      Serial.println(". Reintentando en 5 segundos...");

      display.clearDisplay();
      display.setCursor(0, 0);
      display.println("ECG DEVICE");
      display.println("MQTT: ERROR");
      display.print("rc=");
      display.println(mqttClient.state());
      display.display();

      delay(5000);
    }
  }
}

// ===============================
// Publicacion MQTT
// ===============================

void publishEcgSample(unsigned long currentTime) {
  char payload[256];

  snprintf(
    payload,
    sizeof(payload),
    "{\"device_id\":\"%s\",\"protocol\":\"mqtt\",\"source\":\"A0\",\"lead\":\"unknown\",\"sample_index\":%lu,\"time_ms\":%lu,\"sampling_rate_hz\":100,\"value\":%d}",
    DEVICE_ID,
    sampleIndex,
    currentTime,
    lastEcgValue
  );

  lastPublishOk = mqttClient.publish(MQTT_TOPIC, payload);

  Serial.print("mqtt_topic=");
  Serial.print(MQTT_TOPIC);
  Serial.print(", published=");
  Serial.print(lastPublishOk ? "true" : "false");
  Serial.print(", payload=");
  Serial.println(payload);
}

// ===============================
// Setup
// ===============================

void setup() {
  Serial.begin(115200);
  delay(1000);

  Serial.println();
  Serial.println("=================================");
  Serial.println("Dispositivo ECG - MQTT + A0 + OLED");
  Serial.println("Placa: WeMos D1 R2 and mini");
  Serial.println("Entrada analogica: A0");
  Serial.println("Pantalla OLED: 0x3C");
  Serial.println("Protocolo: MQTT");
  Serial.println("=================================");

  initDisplay();

  connectToWiFi();

  mqttClient.setServer(MQTT_SERVER, MQTT_PORT);
  connectToMqtt();

  updateDisplay();
}

// ===============================
// Loop principal
// ===============================

void loop() {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("WiFi desconectado. Reintentando conexion...");
    connectToWiFi();
  }

  if (!mqttClient.connected()) {
    connectToMqtt();
  }

  mqttClient.loop();

  unsigned long currentTime = millis();

  if (currentTime - lastSampleTime >= SAMPLE_INTERVAL_MS) {
    lastSampleTime = currentTime;

    lastEcgValue = analogRead(ECG_PIN);

    Serial.print("sample=");
    Serial.print(sampleIndex);
    Serial.print(", time_ms=");
    Serial.print(currentTime);
    Serial.print(", A0=");
    Serial.print(lastEcgValue);
    Serial.print(", wifi_status=");
    Serial.print(WiFi.status() == WL_CONNECTED ? "connected" : "disconnected");
    Serial.print(", mqtt_status=");
    Serial.println(mqttClient.connected() ? "connected" : "disconnected");

    sampleIndex++;
  }

  if (currentTime - lastPublishTime >= PUBLISH_INTERVAL_MS) {
    lastPublishTime = currentTime;
    publishEcgSample(currentTime);
  }

  if (currentTime - lastDisplayUpdateTime >= DISPLAY_UPDATE_INTERVAL_MS) {
    lastDisplayUpdateTime = currentTime;
    updateDisplay();
  }
}