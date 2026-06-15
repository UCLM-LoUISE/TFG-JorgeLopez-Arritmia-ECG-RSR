# Firmware del dispositivo ECG

Este directorio contiene el firmware del dispositivo ECG utilizado en el TFG.

El objetivo del firmware es validar una cadena funcional de adquisición, visualización local y transmisión segura de muestras ECG desde el dispositivo físico hacia un broker MQTT de pruebas. Durante el Sprint 2 se validó la adquisición inicial, la pantalla OLED y la comunicación MQTT sobre TLS. Durante el Sprint 3 se ha añadido un modo de visualización limpia para Arduino Serial Plotter y se ha separado la adquisición de señal de los logs y del estado WiFi/MQTT.

La versión actual del firmware permite:

* leer valores analógicos desde el ECG-SENSOR mediante el pin `A0`;
* conectar el ESP8266/Wemos D1 a una red WiFi compartida desde el teléfono móvil;
* sincronizar la hora mediante NTP para permitir la validación TLS;
* conectar con un broker Mosquitto mediante MQTT sobre TLS;
* autenticarse mediante usuario y contraseña MQTT;
* validar el broker mediante fingerprint del certificado TLS;
* publicar muestras ECG en formato JSON;
* mostrar el estado básico del dispositivo en la pantalla OLED integrada;
* visualizar la señal localmente mediante Arduino Serial Plotter;
* mantener la lectura de `A0` aunque MQTT no esté disponible;
* evitar que los logs de estado se mezclen con cada muestra ECG.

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
* mostrar información básica del estado del dispositivo;
* gestionar la comunicación segura mediante TLS.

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

#include <stdint.h>

#define WIFI_SSID "nombre_de_la_red_wifi"
#define WIFI_PASSWORD "contrasena_de_la_red_wifi"

#define MQTT_SERVER "ip_o_hostname_del_broker_mqtt"
#define MQTT_PORT 8883

#define MQTT_USER "usuario_mqtt"
#define MQTT_PASSWORD "contrasena_mqtt"

// Fingerprint SHA1 del certificado TLS del broker MQTT.
// Debe actualizarse si se regenera server.crt.
static const uint8_t MQTT_SERVER_FINGERPRINT[20] = {
  0x00, 0x00, 0x00, 0x00, 0x00,
  0x00, 0x00, 0x00, 0x00, 0x00,
  0x00, 0x00, 0x00, 0x00, 0x00,
  0x00, 0x00, 0x00, 0x00, 0x00
};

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

## Modo Serial Plotter

Durante el Sprint 3 se ha añadido un modo de visualización local mediante Arduino Serial Plotter.

Cuando `SERIAL_PLOTTER_MODE` está activado, la salida serie muestra únicamente el valor leído desde `A0`. Esto permite representar la señal como una gráfica en tiempo real sin mezclarla con logs de estado, mensajes MQTT ni payloads JSON.

Salida esperada en modo Serial Plotter:

```text
505
535
505
537
504
535
```

Este modo se utiliza para validar visualmente la señal ECG real antes de desarrollar la plataforma web de visualización.

## Gestión de logs y estado del dispositivo

El firmware separa la adquisición de señal ECG de los mensajes de estado del dispositivo.

En modo Serial Plotter, el puerto serie queda reservado para los valores numéricos de la señal. Por tanto, no se imprimen con cada muestra campos como:

```text
wifi_status
mqtt_tls_status
mqtt_topic
payload
```

El estado general del dispositivo se controla de forma periódica mediante:

```cpp
STATUS_INTERVAL_MS = 60000
```

El intervalo está configurado inicialmente en 60 segundos y puede modificarse fácilmente a 120 segundos si se desea reducir todavía más la frecuencia de comprobación o publicación de estado.

## Reconexión WiFi/MQTT no bloqueante

Durante el Sprint 3 se ha modificado la lógica de conexión para que los reintentos WiFi/MQTT no bloqueen indefinidamente la adquisición de señal.

El dispositivo sigue intentando reconectar WiFi y MQTT si se pierde la conexión, pero la lectura de `A0` y la salida hacia Serial Plotter continúan funcionando aunque el broker MQTT no esté disponible.

Comportamiento esperado:

```text
Mosquitto disponible:
    Serial Plotter -> valores numéricos de A0
    MQTT           -> publicación de mensajes JSON
    OLED           -> WiFi:OK, MQTT:OK, TLS:OK, PUB:OK

Mosquitto no disponible:
    Serial Plotter -> valores numéricos de A0
    MQTT           -> sin publicación
    OLED           -> WiFi:OK, MQTT:ERR, TLS:OK, PUB:--
```

Este comportamiento permite comprobar la señal localmente aunque la comunicación MQTT falle temporalmente.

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
IP:10.102.131.101
```

En caso de que MQTT no esté disponible, la pantalla puede mostrar:

```text
ECG DEVICE
WiFi:OK   TLS:OK
MQTT:ERR
A0:485    PUB:--
IP:10.102.131.101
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

Esta huella se define en:

```text
firmware/ecg-device/include/secrets.h
```

El archivo de plantilla `secrets.example.h` incluye la estructura esperada, pero no contiene valores reales.

La huella no es una contraseña ni una clave privada. Se utiliza para comprobar que el ESP8266 se conecta al broker esperado.

Si se regenera el certificado TLS del broker, esta huella debe actualizarse en `secrets.h`.

## Actualización TLS cuando cambia la IP del broker

Durante las pruebas con hotspot móvil, la IP del portátil que ejecuta Mosquitto puede cambiar entre sesiones. Si el certificado TLS del broker fue generado para una IP anterior, clientes como `mosquitto_sub` pueden rechazar la conexión por error de verificación del nombre del host.

Para evitar este problema se incluye un script de apoyo:

```text
scripts/mqtt/actualizar_tls_broker_ip_actual.sh
```

Este script realiza las siguientes acciones:

* detecta la IP local actual del portátil;
* regenera `server.crt` incluyendo la IP actual como `Subject Alternative Name`;
* copia `ca.crt`, `server.crt` y `server.key` a la carpeta de certificados de Mosquitto;
* reinicia el servicio Mosquitto;
* calcula el nuevo fingerprint SHA1 del certificado;
* actualiza `MQTT_SERVER` y `MQTT_SERVER_FINGERPRINT` en `secrets.h`.

Uso desde la raíz del repositorio:

```bash
./scripts/mqtt/actualizar_tls_broker_ip_actual.sh
```

Después de ejecutar el script, es necesario recompilar y volver a subir el firmware al ESP8266:

```bash
cd firmware/ecg-device
pio run
pio run --target upload
```

Esta solución permite mantener la validación TLS sin usar la opción `--insecure` en las pruebas locales.

## Formato de mensaje MQTT

El dispositivo publica muestras en el topic:

```text
ecg/devices/ecg_001/samples
```

Ejemplo de payload:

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
  "acquisition_sampling_rate_hz": 100,
  "publish_interval_ms": 100,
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

Subir el firmware y abrir el monitor serie:

```bash
pio run --target upload --target monitor --environment d1_mini
```

Abrir únicamente el monitor serie:

```bash
pio device monitor -b 115200
```

## Prueba de recepción MQTT TLS

En el portátil, con Mosquitto configurado en el puerto `8883`, se puede abrir un suscriptor:

```bash
mosquitto_sub   -h <IP_DEL_BROKER>   -p 8883   --cafile <RUTA_CA_CRT>   -u <USUARIO_MQTT>   -P "<PASSWORD_MQTT>"   -t "ecg/devices/ecg_001/samples"   -v   -V mqttv311
```

Si el dispositivo funciona correctamente, se recibirán mensajes JSON publicados por el firmware.

También se puede guardar la captura en un archivo:

```bash
mkdir -p ~/ecg-captures

mosquitto_sub   -h <IP_DEL_BROKER>   -p 8883   --cafile <RUTA_CA_CRT>   -u <USUARIO_MQTT>   -P "<PASSWORD_MQTT>"   -t "ecg/devices/ecg_001/samples"   -v   -V mqttv311 | tee ~/ecg-captures/captura_prueba_mqtt.txt
```

## Resultado esperado en monitor serie

Con `SERIAL_PLOTTER_MODE` activado, una ejecución correcta debe mostrar únicamente valores numéricos:

```text
505
535
505
537
504
535
```

No deben aparecer logs, estados WiFi/MQTT ni payloads JSON en la salida serie, ya que esto interferiría con Arduino Serial Plotter.

## Validación realizada en el Sprint 3

Durante el Sprint 3 se han realizado dos pruebas técnicas principales.

### Prueba A: Mosquitto disponible

Con Mosquitto funcionando en el puerto `8883`:

* el monitor serie mostró únicamente valores numéricos de `A0`;
* `mosquitto_sub` recibió mensajes JSON en el topic `ecg/devices/ecg_001/samples`;
* la comunicación MQTT se realizó mediante TLS sin usar `--insecure`;
* la OLED mostró estados correctos de WiFi, TLS, MQTT y publicación.

### Prueba B: Mosquitto no disponible

Con Mosquitto detenido o no disponible:

* el monitor serie siguió mostrando valores numéricos de `A0`;
* la OLED mostró `MQTT:ERR` y `PUB:--`;
* el firmware no quedó bloqueado intentando conectar al broker;
* la adquisición local siguió funcionando.

Estas pruebas verifican que la visualización local de la señal no depende completamente del estado de la comunicación MQTT.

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
* no ejecuta modelos de aprendizaje automático en tiempo real;
* la IP del broker puede cambiar si se usa hotspot móvil, por lo que puede ser necesario ejecutar de nuevo el script de actualización TLS y volver a subir el firmware.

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