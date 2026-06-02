#include <Arduino.h>
#include <ESP8266WiFi.h>
#include "secrets.h"

const int ECG_PIN = A0;

unsigned long sampleIndex = 0;
unsigned long lastSampleTime = 0;
const unsigned long SAMPLE_INTERVAL_MS = 10;

const unsigned long WIFI_TIMEOUT_MS = 20000;

void connectToWiFi() {
  Serial.println();
  Serial.println("=================================");
  Serial.println("Conectando a WiFi...");
  Serial.print("SSID: ");
  Serial.println(WIFI_SSID);
  Serial.println("=================================");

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
  } else {
    Serial.println("No se pudo conectar a la red WiFi.");
    Serial.println("Revisa SSID, contrasena o hotspot del telefono.");
  }
}

void setup() {
  Serial.begin(115200);
  delay(1000);

  Serial.println();
  Serial.println("=================================");
  Serial.println("Dispositivo ECG - Prueba WiFi + A0");
  Serial.println("Placa: WeMos D1 R2 and mini");
  Serial.println("Entrada analogica: A0");
  Serial.println("=================================");

  connectToWiFi();
}

void loop() {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("WiFi desconectado. Reintentando conexion...");
    connectToWiFi();
  }

  unsigned long currentTime = millis();

  if (currentTime - lastSampleTime >= SAMPLE_INTERVAL_MS) {
    lastSampleTime = currentTime;

    int ecgValue = analogRead(ECG_PIN);

    Serial.print("sample=");
    Serial.print(sampleIndex);
    Serial.print(", time_ms=");
    Serial.print(currentTime);
    Serial.print(", A0=");
    Serial.print(ecgValue);
    Serial.print(", wifi_status=");
    Serial.print(WiFi.status() == WL_CONNECTED ? "connected" : "disconnected");

    if (WiFi.status() == WL_CONNECTED) {
      Serial.print(", ip=");
      Serial.print(WiFi.localIP());
    }

    Serial.println();

    sampleIndex++;
  }
}