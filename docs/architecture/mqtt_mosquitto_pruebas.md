# Configuración y prueba del broker MQTT con Mosquitto

## Objetivo del documento

Este documento describe la configuración y prueba inicial del broker MQTT utilizado durante el Sprint 2 para recibir las muestras ECG publicadas por el dispositivo físico.

El objetivo es dejar documentado cómo se ha configurado Mosquitto como broker MQTT de pruebas, cómo se ha conectado el dispositivo ECG a la misma red mediante el hotspot del teléfono móvil y cómo se ha verificado la recepción de mensajes mediante `mosquitto_sub`.

Esta documentación forma parte del Sprint 2, centrado en la programación inicial del dispositivo ECG, la lectura analógica desde `A0` y la transmisión de muestras mediante MQTT.

## Contexto de la prueba

Durante el Sprint 2 se ha desarrollado una primera versión funcional del firmware del dispositivo ECG. Esta versión permite:

* leer valores analógicos desde el pin `A0`;
* conectarse a una red WiFi compartida desde el teléfono móvil;
* publicar muestras ECG mediante MQTT;
* mostrar información básica de estado en la pantalla OLED integrada;
* enviar mensajes JSON con el formato definido para muestras ECG.

Para validar la comunicación MQTT se ha utilizado Mosquitto como broker local ejecutado en el portátil. El portátil y el dispositivo ECG se han conectado a la misma red WiFi creada mediante el hotspot del teléfono móvil.

La arquitectura de prueba utilizada es:

```text
Dispositivo ECG
      ↓
ESP8266/Wemos D1
      ↓
WiFi mediante hotspot móvil
      ↓
MQTT
      ↓
Broker Mosquitto en portátil
      ↓
Cliente mosquitto_sub
```

## Componentes utilizados

Los componentes principales de la prueba son:

| Componente       | Función                                                        |
| ---------------- | -------------------------------------------------------------- |
| Dispositivo ECG  | Captura valores analógicos desde `A0` y publica muestras MQTT. |
| ESP8266/Wemos D1 | Ejecuta el firmware de adquisición y comunicación.             |
| Pantalla OLED    | Muestra estado local del dispositivo.                          |
| Teléfono móvil   | Proporciona la red WiFi mediante hotspot.                      |
| Portátil         | Ejecuta Mosquitto como broker MQTT.                            |
| Mosquitto        | Broker MQTT utilizado para la prueba.                          |
| `mosquitto_sub`  | Cliente utilizado para verificar la recepción de mensajes.     |
| `mosquitto_pub`  | Cliente utilizado para comprobar el broker localmente.         |

## Instalación de Mosquitto

En el portátil se instala Mosquitto y los clientes MQTT mediante:

```bash
sudo apt update
sudo apt install mosquitto mosquitto-clients
```

El paquete `mosquitto` proporciona el broker MQTT y `mosquitto-clients` proporciona herramientas de prueba como `mosquitto_sub` y `mosquitto_pub`.

## Comprobación del servicio Mosquitto

Una vez instalado, se comprueba el estado del servicio con:

```bash
sudo systemctl status mosquitto
```

Si el servicio no está activo, puede iniciarse con:

```bash
sudo systemctl start mosquitto
```

Opcionalmente, puede habilitarse para que se inicie automáticamente:

```bash
sudo systemctl enable mosquitto
```

## Configuración para aceptar conexiones externas

Por defecto, Mosquitto puede quedar configurado para aceptar conexiones únicamente desde `localhost`. Para que el ESP8266 pueda conectarse desde la red WiFi del hotspot móvil, se configura un listener accesible desde la red local.

Se crea o edita el archivo:

```bash
sudo nano /etc/mosquitto/conf.d/listener.conf
```

Con el siguiente contenido:

```text
listener 1883 0.0.0.0
allow_anonymous true
```

Después se reinicia el servicio:

```bash
sudo systemctl restart mosquitto
```

Para comprobar que Mosquitto escucha en el puerto `1883`, se puede ejecutar:

```bash
sudo ss -tulpen | grep 1883
```

El resultado debe indicar que el broker escucha en el puerto `1883`.

## Red utilizada en la prueba

La prueba se realiza utilizando la red WiFi compartida desde el teléfono móvil.

Tanto el portátil como el ESP8266/Wemos D1 se conectan a esta misma red. Esto permite que el dispositivo pueda acceder al broker Mosquitto ejecutado en el portátil.

Para obtener la IP del portátil dentro de la red del hotspot móvil se utiliza:

```bash
hostname -I
```

Durante la prueba se obtuvo una IP del tipo:

```text
10.59.233.5
```

Esta IP se utiliza como dirección del broker MQTT en el archivo local `secrets.h` del firmware:

```cpp
#define MQTT_SERVER "10.59.233.5"
#define MQTT_PORT 1883
```

El archivo `secrets.h` contiene credenciales y datos locales de conexión, por lo que no debe subirse al repositorio.

## Topic MQTT utilizado

El topic utilizado para la publicación de muestras ECG individuales es:

```text
ecg/devices/ecg_001/samples
```

La estructura del topic permite identificar el dominio funcional, el dispositivo y el tipo de mensaje:

```text
ecg        → dominio funcional del sistema
devices    → origen de los datos
ecg_001    → identificador del dispositivo
samples    → muestras individuales
```

## Prueba local del broker

Antes de probar el dispositivo ECG, se verifica que Mosquitto funciona correctamente de forma local.

En una terminal se abre un suscriptor:

```bash
mosquitto_sub -h localhost -t "ecg/devices/ecg_001/samples" -v
```

En otra terminal se publica un mensaje de prueba:

```bash
mosquitto_pub -h localhost -t "ecg/devices/ecg_001/samples" -m '{"test":"ok"}'
```

El suscriptor debe mostrar:

```text
ecg/devices/ecg_001/samples {"test":"ok"}
```

Esta prueba confirma que Mosquitto funciona correctamente en local.

## Prueba usando la IP del portátil

A continuación se comprueba que Mosquitto acepta conexiones usando la IP del portátil en la red del hotspot móvil.

En una terminal se ejecuta:

```bash
mosquitto_sub -h 10.59.233.5 -t "ecg/devices/ecg_001/samples" -v
```

En otra terminal se publica:

```bash
mosquitto_pub -h 10.59.233.5 -t "ecg/devices/ecg_001/samples" -m '{"test":"ok"}'
```

El suscriptor debe recibir:

```text
ecg/devices/ecg_001/samples {"test":"ok"}
```

Esta prueba confirma que el broker MQTT es accesible desde la red del hotspot móvil.

## Publicación desde el dispositivo ECG

Una vez validado el broker, se ejecuta el firmware del dispositivo ECG.

El firmware realiza las siguientes acciones:

* conecta el ESP8266/Wemos D1 a la red WiFi del teléfono móvil;
* conecta con el broker Mosquitto;
* lee valores analógicos desde `A0`;
* construye mensajes JSON;
* publica las muestras en el topic MQTT;
* muestra el estado en la pantalla OLED.

En el monitor serie se observa una salida similar a:

```text
sample=2764, time_ms=42074, A0=522, wifi_status=connected, mqtt_status=connected
mqtt_topic=ecg/devices/ecg_001/samples, published=true, payload={"device_id":"ecg_001","protocol":"mqtt","source":"A0","lead":"unknown","sample_index":2765,"time_ms":42076,"sampling_rate_hz":100,"value":522}
```

La presencia de `wifi_status=connected`, `mqtt_status=connected` y `published=true` confirma que el dispositivo se encuentra conectado y publica correctamente.

## Recepción de mensajes reales

La recepción de mensajes publicados por el dispositivo se comprueba con:

```bash
mosquitto_sub -h 10.59.233.5 -t "ecg/devices/ecg_001/samples" -v
```

Durante la prueba se recibieron mensajes con el siguiente formato:

```text
ecg/devices/ecg_001/samples {"device_id":"ecg_001","protocol":"mqtt","source":"A0","lead":"unknown","sample_index":6215,"time_ms":82976,"sampling_rate_hz":100,"value":518}
ecg/devices/ecg_001/samples {"device_id":"ecg_001","protocol":"mqtt","source":"A0","lead":"unknown","sample_index":6222,"time_ms":83076,"sampling_rate_hz":100,"value":520}
ecg/devices/ecg_001/samples {"device_id":"ecg_001","protocol":"mqtt","source":"A0","lead":"unknown","sample_index":6231,"time_ms":83176,"sampling_rate_hz":100,"value":523}
```

Esto confirma que el broker recibe mensajes reales publicados por el firmware del dispositivo ECG.

## Formato del payload recibido

El payload recibido sigue el formato JSON definido para las muestras ECG:

```json
{
  "device_id": "ecg_001",
  "protocol": "mqtt",
  "source": "A0",
  "lead": "unknown",
  "sample_index": 6215,
  "time_ms": 82976,
  "sampling_rate_hz": 100,
  "value": 518
}
```

Los campos principales permiten identificar el dispositivo, la fuente de adquisición, la derivación pendiente de confirmar, el índice de muestra, el tiempo relativo, la frecuencia de muestreo y el valor analógico capturado.

## Relación con el firmware

El firmware utiliza la librería `PubSubClient` para la comunicación MQTT.

La configuración del broker se define localmente en `secrets.h`:

```cpp
#define MQTT_SERVER "10.59.233.5"
#define MQTT_PORT 1883
```

El archivo `secrets.example.h` se mantiene en el repositorio como plantilla segura, sin credenciales reales ni direcciones específicas de la red local.

## Limitaciones de la prueba

Esta configuración presenta varias limitaciones:

* Mosquitto se ejecuta en el portátil y no en un servidor definitivo;
* la IP del broker depende de la red WiFi utilizada en cada prueba;
* `allow_anonymous true` es aceptable para pruebas locales, pero no para un entorno final;
* no se utiliza cifrado TLS;
* no se utilizan usuarios ni contraseñas MQTT;
* no se almacena todavía la señal recibida;
* no existe todavía integración con backend;
* no se realiza validación clínica de la señal capturada;
* la prueba se centra en validar comunicación, no en diagnóstico médico.

Estas limitaciones son coherentes con el objetivo del Sprint 2, que consiste en validar una primera cadena funcional de adquisición y transmisión.

## Trabajo futuro

A partir de esta prueba, los siguientes pasos podrán incluir:

* recepción de mensajes MQTT desde un backend;
* almacenamiento temporal en InfluxDB;
* visualización básica de señal en la plataforma web;
* autenticación del broker MQTT;
* uso de TLS si se plantea comunicación fuera de red local;
* gestión de sesiones de captura;
* envío por lotes para reducir carga de red;
* análisis de calidad de señal;
* primera captura técnica real con el Holter.

## Conclusión

Se ha configurado Mosquitto como broker MQTT local y se ha validado la recepción de mensajes publicados por el dispositivo ECG.

La prueba confirma que el firmware puede enviar muestras ECG en formato JSON mediante MQTT y que dichas muestras pueden recibirse desde un cliente suscrito al topic correspondiente.

Esta validación permite avanzar hacia pruebas integradas del dispositivo y hacia futuras fases de backend, almacenamiento y visualización.
