#include <Arduino.h>

const int ECG_PIN = A0;

unsigned long sampleIndex = 0;
unsigned long lastSampleTime = 0;

// 100 Hz aproximados: una muestra cada 10 ms
const unsigned long SAMPLE_INTERVAL_MS = 10;

void setup() {
  Serial.begin(115200);
  delay(1000);

  Serial.println();
  Serial.println("=================================");
  Serial.println("Prueba de lectura analogica ECG");
  Serial.println("Placa: WeMos D1 R2 and mini");
  Serial.println("Pin de lectura: A0");
  Serial.println("=================================");
}

void loop() {
  unsigned long currentTime = millis();

  if (currentTime - lastSampleTime >= SAMPLE_INTERVAL_MS) {
    lastSampleTime = currentTime;

    int ecgValue = analogRead(ECG_PIN);

    Serial.print("sample=");
    Serial.print(sampleIndex);
    Serial.print(", time_ms=");
    Serial.print(currentTime);
    Serial.print(", A0=");
    Serial.println(ecgValue);

    sampleIndex++;
  }
}