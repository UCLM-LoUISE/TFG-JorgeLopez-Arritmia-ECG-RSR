# Firmware del dispositivo ECG

Este directorio contiene el firmware del dispositivo ECG utilizado en el TFG.

El firmware implementa la adquisición experimental de señal ECG desde una entrada analógica, la visualización local del estado del dispositivo y la transmisión segura de muestras mediante MQTT sobre TLS.

El sistema tiene carácter académico y experimental. No constituye un dispositivo médico ni una solución clínicamente validada.

## Papel del firmware dentro del TFG

El dispositivo forma parte de la línea de integración tecnológica del proyecto.

Su objetivo es permitir una cadena funcional:

```text
Electrodos R / L / F
        ↓
ECG-SENSOR
        ↓
Salida analógica única
        ↓
A0 del ESP8266/Wemos D1
        ↓
Firmware
        ↓
WiFi
        ↓
MQTT sobre TLS
        ↓
Mosquitto
        ↓
Backend Node.js
        ↓
WebSocket
        ↓
Frontend React/Vite
```

Las capturas propias obtenidas con este dispositivo se utilizan para validación técnica, almacenamiento, visualización e inferencia experimental posterior.

No disponen actualmente de etiquetas clínicas de referencia y no se utilizan como conjunto principal de entrenamiento supervisado.

## Configuración física

El prototipo utiliza:

- tres electrodos físicos identificados como `R`, `L` y `F`;
- un módulo `ECG-SENSOR`;
- una única salida analógica del módulo;
- una placa compatible con ESP8266/Wemos D1;
- la entrada analógica `A0`;
- una pantalla OLED integrada.

Debe distinguirse:

```text
Electrodos físicos: 3
Canales analógicos adquiridos: 1
Derivación clínica confirmada: no
lead: unknown
```

La presencia de tres electrodos no implica que el firmware adquiera tres derivaciones ECG simultáneamente.

La salida del módulo ECG es única y se lee mediante `A0`.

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

La placa se configura en PlatformIO como `WeMos D1 R2 and mini`.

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

El archivo:

```text
include/secrets.h
```

es local y no debe subirse al repositorio.

## Dependencias utilizadas

El firmware utiliza:

```ini
lib_deps =
    knolleary/PubSubClient
    adafruit/Adafruit GFX Library
    adafruit/Adafruit SSD1306
```

Estas dependencias permiten:

- comunicación MQTT;
- control de la pantalla OLED;
- representación local del estado del dispositivo.

La conexión TLS se gestiona mediante las capacidades seguras disponibles en el entorno ESP8266.

## Configuración local de credenciales

El firmware necesita:

```text
firmware/ecg-device/include/secrets.h
```

Este archivo contiene parámetros locales de conexión y no debe versionarse.

Ejemplo:

```cpp
#ifndef SECRETS_H
#define SECRETS_H

#include <stdint.h>

#define WIFI_SSID "nombre_de_la_red_wifi"
#define WIFI_PASSWORD "contrasena_de_la_red_wifi"

#define MQTT_SERVER "ip_o_hostname_del_broker_mqtt"
#define MQTT_PORT 8883

#define MQTT_USER "usuario_mqtt"
#define MQTT_PASSWORD "contrasena_mqtt"

static const uint8_t MQTT_SERVER_FINGERPRINT[20] = {
  0x00, 0x00, 0x00, 0x00, 0x00,
  0x00, 0x00, 0x00, 0x00, 0x00,
  0x00, 0x00, 0x00, 0x00, 0x00,
  0x00, 0x00, 0x00, 0x00, 0x00
};

#endif
```

En el repositorio se mantiene únicamente:

```text
firmware/ecg-device/include/secrets.example.h
```

## Adquisición analógica

La señal procedente del `ECG-SENSOR` se adquiere mediante:

```cpp
analogRead(A0)
```

La entrada se identifica como:

```text
source = A0
lead = unknown
```

El campo `lead` permanece como `unknown` porque no se ha confirmado clínicamente qué derivación representa la salida analógica del módulo.

Los valores obtenidos son valores ADC crudos y no deben interpretarse directamente como milivoltios clínicamente calibrados.

## Frecuencia objetivo de adquisición

Durante las primeras pruebas del Sprint 2 se utilizó una configuración aproximada de 100 Hz.

La configuración actual utiliza:

```cpp
const unsigned long SAMPLE_INTERVAL_MS = 5;
```

lo que define una frecuencia **objetivo o programada** de aproximadamente:

```text
200 Hz
```

mediante:

```cpp
const unsigned long ACQUISITION_SAMPLING_RATE_HZ =
    1000UL / SAMPLE_INTERVAL_MS;
```

Esta cifra no debe describirse como frecuencia efectiva garantizada.

La frecuencia efectiva puede ser inferior debido a tareas como:

- WiFi;
- MQTT/TLS;
- actualización OLED;
- gestión del bucle principal.

Por ello deben distinguirse:

1. frecuencia objetivo de adquisición;
2. frecuencia efectiva realmente medida;
3. frecuencia de transmisión o retención de muestras.

## Publicación MQTT

La publicación MQTT utiliza actualmente:

```cpp
const unsigned long PUBLISH_INTERVAL_MS = 100;
```

equivalente aproximadamente a:

```text
10 publicaciones por segundo
```

La publicación no se realiza a la misma frecuencia que la adquisición.

Antes de resolver la Issue #84, el firmware adquiere varias muestras entre publicaciones, pero transmite únicamente la muestra más reciente disponible.

Por tanto:

```text
200 Hz objetivo de adquisición ≠ 200 muestras/s transmitidas
```

Esta limitación provoca pérdida de muestras intermedias en el flujo MQTT.

La Issue #84 se encargará de corregir este comportamiento mediante almacenamiento temporal y publicación agrupada.

## Modo Serial Plotter

La salida hacia Arduino Serial Plotter utiliza:

```cpp
const unsigned long SERIAL_PLOTTER_INTERVAL_MS = 40;
```

equivalente aproximadamente a:

```text
25 valores por segundo
```

Cuando `SERIAL_PLOTTER_MODE` está activado, la salida serie contiene únicamente valores numéricos:

```text
505
535
505
537
504
535
```

Esto evita mezclar la señal con logs de WiFi, MQTT o mensajes JSON.

El Serial Plotter es una herramienta de validación local y no representa la frecuencia completa de adquisición.

## Gestión de logs y estado

El estado general del dispositivo se registra periódicamente mediante:

```cpp
STATUS_INTERVAL_MS = 60000
```

La adquisición de señal se mantiene separada de los logs.

Esto permite que la salida numérica continúe siendo utilizable para visualización local.

## Reconexión WiFi/MQTT no bloqueante

La lógica de conexión está diseñada para que los reintentos de WiFi y MQTT no bloqueen indefinidamente la lectura de `A0`.

Comportamiento esperado:

```text
Mosquitto disponible:
    Serial Plotter -> señal local
    MQTT           -> publicación JSON
    OLED           -> WiFi:OK, MQTT:OK, TLS:OK, PUB:OK

Mosquitto no disponible:
    Serial Plotter -> señal local
    MQTT           -> sin publicación
    OLED           -> WiFi:OK, MQTT:ERR, TLS:OK, PUB:--
```

La adquisición local puede continuar aunque el broker no esté temporalmente disponible.

## Pantalla OLED

El dispositivo dispone de una pantalla OLED conectada mediante I2C.

Durante las pruebas se ha utilizado la dirección:

```text
0x3C
```

La pantalla muestra información técnica resumida como:

```text
ECG DEVICE
WiFi:OK   TLS:OK
MQTT:OK
A0:520    PUB:OK
IP:10.102.131.101
```

Su finalidad es supervisar el funcionamiento del prototipo.

No muestra información diagnóstica.

## Comunicación MQTT sobre TLS

La comunicación con el broker utiliza:

```text
MQTT_PORT = 8883
protocol = mqtt_tls
```

El firmware utiliza conexión segura y autenticación mediante usuario y contraseña.

La validación del broker se realiza mediante fingerprint del certificado TLS.

La huella se mantiene en:

```text
include/secrets.h
```

Si cambia el certificado del broker, el fingerprint debe actualizarse.

## Actualización TLS cuando cambia la IP del broker

Durante pruebas con hotspot móvil, la IP del portátil puede cambiar.

El repositorio incluye:

```text
scripts/mqtt/actualizar_tls_broker_ip_actual.sh
```

El script permite actualizar la configuración TLS local para la IP actual del broker.

Entre sus tareas se incluyen:

- detectar la IP local;
- regenerar el certificado del servidor cuando corresponda;
- copiar certificados al entorno de Mosquitto;
- reiniciar Mosquitto;
- calcular el nuevo fingerprint;
- actualizar parámetros locales del firmware.

Uso desde la raíz:

```bash
./scripts/mqtt/actualizar_tls_broker_ip_actual.sh
```

Después debe recompilarse y subirse el firmware:

```bash
cd firmware/ecg-device
pio run
pio run --target upload
```

## Formato actual del mensaje MQTT

Antes de resolver la Issue #84, el firmware publica una muestra individual en:

```text
ecg/devices/ecg_001/samples
```

Ejemplo:

```json
{
  "device_id": "ecg_001",
  "session_id": "session_001",
  "subject_id": "subject_001",
  "protocol": "mqtt_tls",
  "source": "A0",
  "lead": "unknown",
  "sample_index": 125,
  "time_ms": 12345,
  "acquisition_sampling_rate_hz": 200,
  "publish_interval_ms": 100,
  "value": 532
}
```

`acquisition_sampling_rate_hz` representa la frecuencia objetivo configurada, no una medición de la frecuencia efectiva.

El contrato completo del mensaje se documenta en:

```text
docs/architecture/formato_muestras_ecg.md
```

## Limitación actual de transmisión

El firmware mantiene internamente la información de la última muestra adquirida:

```cpp
unsigned long lastEcgSampleIndex = 0;
unsigned long lastEcgTimeMs = 0;
int lastEcgValue = 0;
```

Cuando llega el momento de publicar, se utiliza esa última muestra.

Por tanto, si entre dos publicaciones se han adquirido varias lecturas, las anteriores no se incluyen en el mensaje MQTT.

Esta limitación debe mantenerse explícita hasta que la Issue #84 implemente y valide el envío agrupado.

## Comandos básicos

Desde:

```text
firmware/ecg-device/
```

Compilar:

```bash
pio run
```

Subir:

```bash
pio run --target upload
```

Subir y abrir monitor:

```bash
pio run --target upload --target monitor --environment d1_mini
```

Abrir únicamente el monitor:

```bash
pio device monitor -b 115200
```

## Prueba de recepción MQTT TLS

Ejemplo de suscripción:

```bash
mosquitto_sub \
  -h <IP_DEL_BROKER> \
  -p 8883 \
  --cafile <RUTA_CA_CRT> \
  -u <USUARIO_MQTT> \
  -P "<PASSWORD_MQTT>" \
  -t "ecg/devices/ecg_001/samples" \
  -v \
  -V mqttv311
```

Para guardar una captura:

```bash
mkdir -p ~/ecg-captures

mosquitto_sub \
  -h <IP_DEL_BROKER> \
  -p 8883 \
  --cafile <RUTA_CA_CRT> \
  -u <USUARIO_MQTT> \
  -P "<PASSWORD_MQTT>" \
  -t "ecg/devices/ecg_001/samples" \
  -v \
  -V mqttv311 | tee ~/ecg-captures/captura_prueba_mqtt.txt
```

## Integración actual con backend y frontend

El firmware ya forma parte de una cadena funcional con:

```text
MQTT/TLS
    ↓
Backend Node.js
    ↓
WebSocket
    ↓
Frontend React/Vite
```

El backend recibe y normaliza las muestras MQTT.

El frontend permite:

- visualización en modo `Directo`;
- reproducción mediante `Replay CSV`;
- panel de telemetría;
- representación gráfica de la señal.

Las capturas pueden almacenarse localmente bajo:

```text
ml/data/real/
```

InfluxDB no forma parte actualmente de la arquitectura implementada.

## Relación con Machine Learning

La señal propia es continua y no equivale directamente a los latidos presegmentados del dataset de Kaggle.

La futura línea de clasificación de ritmos utilizará registros continuos de la MIT-BIH Arrhythmia Database original y un protocolo independiente.

Las capturas del dispositivo se utilizarán principalmente para:

- inferencia experimental;
- integración;
- latencia;
- estabilidad;
- visualización;
- validación técnica extremo a extremo.

Sin ground truth clínico no deben utilizarse para afirmar métricas supervisadas clínicas.

## Seguridad y privacidad

La comunicación MQTT utiliza:

- TLS;
- autenticación mediante usuario y contraseña;
- ACL;
- fingerprint del certificado del broker;
- exclusión de credenciales reales del repositorio.

No deben incluirse datos personales identificativos en los mensajes.

La documentación detallada se encuentra en:

```text
docs/security/mqtt_tls_seguridad.md
```

## Limitaciones actuales

La versión actual del firmware presenta, entre otras, las siguientes limitaciones:

- un único canal analógico de adquisición;
- derivación clínica no confirmada;
- señal sin validación clínica;
- frecuencia efectiva variable respecto al objetivo de 200 Hz;
- pérdida de muestras entre adquisición y publicación MQTT antes de la Issue #84;
- señal expresada en valores ADC crudos;
- ausencia de ground truth clínico en las capturas propias;
- ausencia de filtrado avanzado integrado;
- modelos de Machine Learning todavía no integrados en tiempo real;
- posible necesidad de actualizar certificados/fingerprint si cambia la configuración local del broker.

## Trabajo posterior

Las siguientes tareas relacionadas con el firmware incluyen:

- corregir la pérdida de muestras mediante buffering;
- publicar lotes de muestras;
- validar que se conserva el orden temporal;
- comprobar continuidad mediante `sample_index` y `time_ms`;
- medir la frecuencia efectiva;
- actualizar el contrato MQTT tras la Issue #84;
- integrar posteriormente inferencia con modelos seleccionados;
- medir latencia y estabilidad extremo a extremo.

## Nota sobre la señal ECG

El firmware valida la adquisición y transmisión segura de señal analógica experimental desde el dispositivo físico.

No supone una validación clínica de la señal ECG y no permite realizar diagnóstico médico.