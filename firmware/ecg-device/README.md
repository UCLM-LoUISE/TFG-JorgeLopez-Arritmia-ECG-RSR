# Firmware del dispositivo ECG

Este directorio contiene el firmware inicial del dispositivo ECG utilizado en el TFG.

El objetivo del firmware durante el Sprint 2 es validar una primera cadena funcional de adquisición, visualización local y transmisión segura de muestras ECG desde el dispositivo físico hacia un broker MQTT de pruebas.

La versión actual del firmware permite:

* leer valores analógicos desde el ECG-SENSOR mediante el pin `A0`;
* conectar el ESP8266/Wemos D1 a una red WiFi compartida desde el teléfono móvil;
* sincronizar la hora mediante NTP para permitir la validación TLS;
* conectar con un broker Mosquitto mediante MQTT sobre TLS;
* autenticarse mediante usuario y contraseña MQTT;
* validar el broker mediante fingerprint del certificado TLS;
* publicar muestras ECG en formato JSON;
* mostrar el estado básico del dispositivo en la pantalla OLED integrada.

## Placa utilizada

El proyecto está configurado con PlatformIO para una placa compatible con ESP8266/Wemos D1.

Configuración principal:

```ini
platform = espressif8266
board = d1_mini
framework = arduino
monitor_speed = 115200
upload_speed = 115200
```

La placa utilizada se ha configurado en PlatformIO como `WeMos D1 R2 and mini`.

## Estructura del proyecto

```text
firmware/
└── ecg-device/
    ├── include/
    │   ├── secrets.example.h
    │   └── secrets.h
    ├── lib/
    ├── src/
    │   └── main.cpp
    ├── test/
    ├── platformio.ini
    └── README.md
```

El archivo `secrets.h` es local y no debe subirse al repositorio.

## Dependencias utilizadas

El firmware utiliza las siguientes librerías:

```ini
lib_deps =
    knolleary/PubSubClient
    adafruit/Adafruit GFX Library
    adafruit/Adafruit SSD1306
```

Estas dependencias permiten:

* publicar mensajes MQTT;
* controlar la pantalla OLED;
* mostrar información básica del estado del dispositivo.

## Configuración local de credenciales

El firmware necesita un archivo local:

```text
firmware/ecg-device/include/secrets.h
```

Este archivo contiene credenciales y parámetros de conexión reales, por lo que no debe subirse al repositorio.

Ejemplo de estructura:

```cpp
#ifndef SECRETS_H
#define SECRETS_H

#define WIFI_SSID "nombre_de_la_red_wifi"
#define WIFI_PASSWORD "contrasena_de_la_red_wifi"

#define MQTT_SERVER "ip_o_hostname_del_broker_mqtt"
#define MQTT_PORT 8883

#define MQTT_USER "usuario_mqtt"
#define MQTT_PASSWORD "contrasena_mqtt"

#endif
```

En el repositorio se mantiene únicamente la plantilla:

```text
firmware/ecg-device/include/secrets.example.h
```

Esta plantilla documenta los campos necesarios sin incluir credenciales reales.

## Lectura analógica inicial

La señal procedente del ECG-SENSOR se lee desde el pin analógico `A0`.

La lectura se realiza con:

```cpp
analogRead(A0)
```

La frecuencia de lectura configurada en el firmware es aproximadamente de 100 Hz, equivalente a una lectura cada 10 ms.

En esta fase, la señal se identifica como:

```text
source = A0
lead = unknown
```

Esto se debe a que todavía no se confirma de forma definitiva que la salida del sensor corresponda a una derivación concreta como `Lead I` o `Lead II`.

## Pantalla OLED integrada

El dispositivo dispone de una pantalla OLED conectada mediante I2C.

Durante el Sprint 2 se verificó que la pantalla responde en la dirección:

```text
0x3C
```

La pantalla muestra información resumida del estado del dispositivo, por ejemplo:

```text
ECG DEVICE
WiFi:OK   TLS:OK
MQTT:OK
A0:520    PUB:OK
IP:10.59.233.101
```

Esta pantalla permite comprobar el estado del prototipo sin depender únicamente del monitor serie.

## Comunicación MQTT segura

La comunicación entre el dispositivo ECG y el broker se realiza mediante MQTT sobre TLS.

La configuración utilizada es:

```text
MQTT_PORT = 8883
protocol = mqtt_tls
```

El firmware utiliza `WiFiClientSecure` para establecer la conexión cifrada.

Además, el dispositivo se autentica con usuario y contraseña MQTT.

## Validación del broker

El firmware valida el broker mediante la huella SHA1 del certificado TLS del servidor Mosquitto.

Esta huella se encuentra definida en `main.cpp`:

```cpp
static const uint8_t MQTT_SERVER_FINGERPRINT[20] = {
  0x54, 0x0C, 0xFB, 0x3A, 0x54,
  0xFC, 0x39, 0xC0, 0xE1, 0xFB,
  0x27, 0x4E, 0x74, 0x76, 0x28,
  0x85, 0x55, 0x8C, 0x6D, 0x23
};
```

Esta huella no es una credencial secreta. Se utiliza para comprobar que el ESP8266 se conecta al broker esperado.

Si se regenera el certificado TLS del broker, esta huella debe actualizarse.

## Formato de mensaje MQTT

El dispositivo publica muestras en el topic:

```text
ecg/devices/ecg_001/samples
```

Ejemplo de payload:

```json
{
  "device_id": "ecg_001",
  "protocol": "mqtt_tls",
  "source": "A0",
  "lead": "unknown",
  "sample_index": 125,
  "time_ms": 12345,
  "sampling_rate_hz": 100,
  "value": 532
}
```

El campo `protocol` permite identificar que la muestra se ha transmitido mediante MQTT sobre TLS.

## Comandos básicos

Los siguientes comandos deben ejecutarse desde el directorio:

```text
firmware/ecg-device/
```

Compilar el firmware:

```bash
pio run
```

Subir el firmware al dispositivo:

```bash
pio run --target upload
```

Abrir el monitor serie:

```bash
pio device monitor
```

## Prueba de recepción MQTT TLS

En el portátil, con Mosquitto configurado en el puerto `8883`, se puede abrir un suscriptor:

```bash
mosquitto_sub \
  -h <IP_DEL_BROKER> \
  -p 8883 \
  --cafile <RUTA_CA_CRT> \
  -u <USUARIO_MQTT> \
  -P "<PASSWORD_MQTT>" \
  -t "ecg/devices/ecg_001/samples" \
  -v
```

Si el dispositivo funciona correctamente, se recibirán mensajes JSON publicados por el firmware.

## Resultado esperado en monitor serie

Una ejecución correcta debe mostrar una salida similar a:

```text
Conexion WiFi establecida correctamente.
Hora sincronizada correctamente.
Conexion MQTT TLS establecida correctamente.
sample=0, time_ms=11655, A0=519, wifi_status=connected, mqtt_tls_status=connected
mqtt_topic=ecg/devices/ecg_001/samples, published=true, payload={...}
```

## Seguridad y privacidad

La comunicación MQTT se ha reforzado mediante:

* TLS;
* usuario y contraseña MQTT;
* ACL en el broker;
* fingerprint del certificado del broker;
* exclusión de credenciales reales del repositorio.

No deben incluirse datos personales o identificativos en los mensajes MQTT.

La documentación detallada de seguridad se encuentra en:

```text
docs/security/mqtt_tls_seguridad.md
```

## Limitaciones actuales

Esta versión del firmware es un prototipo académico y presenta varias limitaciones:

* no realiza validación clínica de la señal ECG;
* no confirma todavía una derivación concreta como `Lead I` o `Lead II`;
* no almacena muestras en InfluxDB;
* no integra todavía backend definitivo;
* no realiza filtrado avanzado;
* no detecta complejos QRS;
* no segmenta latidos;
* no ejecuta modelos de aprendizaje automático en tiempo real.

## Trabajo posterior

Las siguientes fases podrán incluir:

* prueba funcional integrada completa;
* primera captura técnica real con el Holter;
* recepción de mensajes desde un backend;
* almacenamiento temporal en InfluxDB;
* visualización web de la señal;
* filtrado básico;
* análisis de calidad de señal;
* segmentación de latidos;
* integración progresiva con modelos de aprendizaje automático.

## Nota sobre la señal ECG

Esta versión valida la adquisición y transmisión segura de muestras analógicas desde el dispositivo físico.

No supone una validación clínica de la señal ECG ni permite realizar diagnóstico médico.
