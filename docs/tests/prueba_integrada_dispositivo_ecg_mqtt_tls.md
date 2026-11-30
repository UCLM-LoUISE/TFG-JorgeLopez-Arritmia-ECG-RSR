# Prueba funcional integrada del dispositivo ECG con MQTT sobre TLS

## Objetivo de la prueba

El objetivo de esta prueba es validar el funcionamiento integrado del prototipo físico del dispositivo ECG desarrollado durante el Sprint 2.

La prueba comprueba que el dispositivo es capaz de:

* leer valores analógicos desde el ECG-SENSOR mediante `A0`;
* conectarse a una red WiFi compartida desde el teléfono móvil;
* sincronizar la hora mediante NTP;
* establecer una conexión MQTT segura mediante TLS;
* autenticarse contra el broker Mosquitto;
* validar el broker mediante fingerprint del certificado TLS;
* publicar muestras ECG en formato JSON;
* mostrar el estado del sistema en la pantalla OLED integrada;
* permitir la recepción de muestras desde un cliente `mosquitto_sub`.

Esta prueba tiene carácter técnico y académico. No supone validación clínica de la señal ECG ni permite realizar diagnóstico médico.

## Contexto dentro del Sprint 2

Durante el Sprint 2 se ha evolucionado desde una primera lectura analógica desde `A0` hasta una cadena funcional de adquisición y transmisión segura.

El firmware integra actualmente:

* lectura analógica desde `A0`;
* visualización local mediante pantalla OLED;
* conexión WiFi mediante hotspot móvil;
* comunicación MQTT sobre TLS;
* autenticación MQTT;
* validación del broker mediante fingerprint;
* publicación de muestras ECG en formato JSON.

La prueba integrada permite comprobar que todos estos elementos funcionan de forma conjunta.

## Hardware utilizado

El hardware utilizado en la prueba es:

| Elemento            | Descripción                                                           |
| ------------------- | --------------------------------------------------------------------- |
| Dispositivo ECG     | Prototipo físico utilizado en el TFG.                                 |
| ECG-SENSOR          | Módulo encargado de entregar una señal analógica al microcontrolador. |
| ESP8266/Wemos D1    | Placa encargada de ejecutar el firmware.                              |
| Pantalla OLED       | Pantalla integrada conectada por I2C.                                 |
| Cable de electrodos | Cable con electrodos `R`, `L` y `F`.                                  |
| Portátil            | Equipo donde se ejecuta Mosquitto y `mosquitto_sub`.                  |
| Teléfono móvil      | Proporciona la red WiFi mediante hotspot.                             |

## Software utilizado

El software utilizado en la prueba es:

| Componente        | Uso                                                |
| ----------------- | -------------------------------------------------- |
| PlatformIO        | Compilación, subida y monitorización del firmware. |
| Arduino framework | Desarrollo del firmware del ESP8266.               |
| Mosquitto         | Broker MQTT de pruebas.                            |
| mosquitto_sub     | Cliente para comprobar la recepción de mensajes.   |
| MQTT sobre TLS    | Comunicación segura entre dispositivo y broker.    |
| VS Code           | Entorno de desarrollo.                             |

## Arquitectura de la prueba

La arquitectura validada en esta prueba es:

```text
ECG-SENSOR
    ↓
ESP8266/Wemos D1
    ↓
Lectura analógica desde A0
    ↓
Pantalla OLED
    ↓
WiFi mediante hotspot móvil
    ↓
MQTT sobre TLS
    ↓
Broker Mosquitto en puerto 8883
    ↓
Cliente mosquitto_sub
```

## Configuración de red

La prueba se realiza usando una red WiFi compartida desde el teléfono móvil.

Tanto el dispositivo ECG como el portátil se conectan a esta misma red. El portátil actúa como broker MQTT local mediante Mosquitto.

Durante la prueba, el dispositivo obtuvo una IP dentro de la red del hotspot móvil similar a:

```text
10.59.233.101
```

El broker Mosquitto se ejecutó en el portátil con una IP similar a:

```text
10.59.233.5
```

Estas direcciones pueden cambiar entre ejecuciones, por lo que deben verificarse en cada prueba.

## Configuración MQTT segura

La comunicación MQTT se realiza mediante TLS en el puerto:

```text
8883
```

El firmware utiliza:

* usuario MQTT;
* contraseña MQTT;
* validación del broker mediante fingerprint;
* topic específico para las muestras ECG.

El topic utilizado es:

```text
ecg/devices/ecg_001/samples
```

El payload utiliza el campo:

```text
protocol = mqtt_tls
```

para indicar que la transmisión se realiza mediante MQTT sobre TLS.

## Preparación de la prueba

Antes de ejecutar la prueba se comprueba que:

* el broker Mosquitto está activo;
* Mosquitto escucha en el puerto `8883`;
* existe usuario MQTT para el dispositivo;
* existe una ACL básica para el topic del dispositivo;
* el firmware contiene la fingerprint correcta del certificado del broker;
* `secrets.h` contiene los valores locales necesarios;
* `secrets.h` no está incluido en el repositorio;
* el portátil y el dispositivo están conectados al mismo hotspot móvil.

Para comprobar Mosquitto:

```bash
sudo systemctl status mosquitto
```

Para comprobar el puerto TLS:

```bash
sudo ss -tulpen | grep 8883
```

## Compilación y subida del firmware

Desde el directorio del firmware:

```bash
cd firmware/ecg-device
```

Se compila el proyecto:

```bash
pio run
```

Se sube el firmware al dispositivo:

```bash
pio run --target upload
```

Y se abre el monitor serie:

```bash
pio device monitor
```

## Recepción de mensajes MQTT

En el portátil se abre un suscriptor MQTT usando TLS:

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

Durante la prueba se utilizó el topic:

```text
ecg/devices/ecg_001/samples
```

## Resultado observado en monitor serie

Durante la prueba, el monitor serie mostró una ejecución correcta del firmware.

La salida esperada es similar a:

```text
Conectando a WiFi...
Conexion WiFi establecida correctamente.
Direccion IP: 10.59.233.101
Intensidad de senal RSSI: -40 dBm

Sincronizando hora mediante NTP para validar TLS...
Hora sincronizada correctamente.

Conectando a broker MQTT TLS: 10.59.233.5:8883
Conexion MQTT TLS establecida correctamente.

sample=0, time_ms=11655, A0=519, wifi_status=connected, mqtt_tls_status=connected
mqtt_topic=ecg/devices/ecg_001/samples, published=true, payload={...}
```

Esta salida permite comprobar que:

* la conexión WiFi funciona;
* la sincronización NTP funciona;
* la conexión MQTT TLS se establece correctamente;
* la lectura desde `A0` funciona;
* los mensajes se publican correctamente.

## Resultado observado en OLED

La pantalla OLED mostró información resumida del estado del dispositivo.

La salida esperada es similar a:

```text
ECG DEVICE
WiFi:OK   TLS:OK
MQTT:OK
A0:520    PUB:OK
IP:10.59.233.101
```

Esto permite verificar el estado del dispositivo sin depender únicamente del monitor serie.

## Mensajes MQTT recibidos

El cliente `mosquitto_sub` recibió mensajes publicados por el dispositivo.

Ejemplo de payload recibido:

```json
{
  "device_id": "ecg_001",
  "protocol": "mqtt_tls",
  "source": "A0",
  "lead": "unknown",
  "sample_index": 1,
  "time_ms": 11655,
  "sampling_rate_hz": 100,
  "value": 519
}
```

El mensaje incluye los campos definidos para la transmisión inicial de muestras ECG.

## Validación de la prueba

La prueba se considera superada porque se verifican los siguientes puntos:

* el dispositivo arranca correctamente;
* el firmware se ejecuta sin errores críticos;
* el ESP8266 se conecta al WiFi del hotspot móvil;
* se sincroniza la hora mediante NTP;
* se establece conexión MQTT sobre TLS;
* el dispositivo se autentica en el broker;
* se valida el broker mediante fingerprint;
* el dispositivo lee valores desde `A0`;
* se publican mensajes JSON con `published=true`;
* los mensajes se reciben mediante `mosquitto_sub`;
* la OLED muestra el estado del sistema.

## Limitaciones de la prueba

Esta prueba valida la integración técnica del prototipo, pero presenta las siguientes limitaciones:

* no valida clínicamente la señal ECG;
* no confirma que la señal corresponda a `Lead I` o `Lead II`;
* no almacena datos en InfluxDB;
* no integra todavía backend definitivo;
* no visualiza la señal en una plataforma web;
* no realiza filtrado de señal;
* no detecta complejos QRS;
* no segmenta latidos;
* no ejecuta modelos de aprendizaje automático;
* no debe interpretarse como prueba médica o diagnóstica.

## Conclusión

La prueba funcional integrada confirma que el dispositivo ECG físico funciona como un primer prototipo conectado.

El sistema es capaz de adquirir muestras analógicas desde `A0`, mostrar información local en la pantalla OLED, conectarse al WiFi del teléfono móvil y publicar mensajes ECG mediante MQTT sobre TLS hacia un broker Mosquitto.

Este resultado deja preparada la base para realizar una primera captura técnica real con el Holter y, en sprints posteriores, integrar backend, almacenamiento temporal y visualización web.
