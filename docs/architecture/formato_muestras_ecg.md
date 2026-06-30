# Formato de muestras ECG para transmisión MQTT

## Objetivo del documento

Este documento define el formato de las muestras ECG capturadas por el dispositivo físico del TFG para su transmisión mediante MQTT y su posterior uso dentro del sistema de información.

El objetivo es establecer una estructura de datos sencilla, trazable y ampliable que permita enviar las lecturas capturadas por el dispositivo ECG desde el firmware hacia los componentes posteriores del sistema, como el backend, el almacenamiento, la visualización web y las futuras fases de análisis de señal o machine learning.

La primera versión de este documento se elaboró durante el Sprint 2, centrado en la programación inicial del dispositivo ECG real y la transmisión de muestras mediante MQTT. Durante el Sprint 4 se actualiza para reflejar la configuración actual del firmware, la frecuencia real de adquisición y la diferencia entre adquisición, publicación MQTT y visualización local.

## Contexto dentro del TFG

Durante el Sprint 1 se trabajó con un dataset público de señales ECG procedente de Kaggle, derivado de bases de datos biomédicas como MIT-BIH. Esos datos estaban ya segmentados, preprocesados y etiquetados, por lo que fueron útiles para validar una primera fase experimental con modelos clásicos de aprendizaje automático.

Sin embargo, el sistema final del TFG debe trabajar también con señales capturadas desde un dispositivo físico tipo Holter de 3 derivaciones. Por este motivo, a partir del Sprint 2 se comenzó a trabajar con hardware real, formado por un ECG-SENSOR conectado a una placa compatible con ESP8266 / WeMos D1 mini.

En esta fase ya se ha verificado que el dispositivo puede:

* leer valores analógicos desde la entrada `A0`;
* conectarse a una red WiFi;
* publicar muestras mediante MQTT sobre TLS;
* mostrar información básica en una pantalla OLED;
* representar la señal localmente mediante Arduino Serial Plotter;
* generar capturas experimentales para su posterior almacenamiento y análisis.

El Sprint 4 consolida esta base y prepara la visualización web inicial de la señal ECG. Por ello, resulta necesario documentar con precisión el formato actual de las muestras y la frecuencia real de adquisición utilizada por el dispositivo.

## Protocolo de transmisión elegido

El protocolo elegido para la transmisión inicial de muestras ECG es MQTT.

MQTT resulta adecuado para este caso porque está orientado a comunicación ligera entre dispositivos, permite trabajar con un modelo publicador/suscriptor y encaja con la arquitectura prevista del sistema de información:

```text
Dispositivo ECG → WiFi móvil → MQTT/TLS → Broker Mosquitto → Backend/API → Visualización / Almacenamiento
```

En esta fase no se plantea HTTP como protocolo principal de transmisión desde el dispositivo. La comunicación entre el dispositivo y el sistema de información se diseña tomando MQTT como referencia.

El uso de TLS permite añadir una capa de seguridad en la comunicación con el broker Mosquitto. En el firmware actual, la validación TLS se realiza mediante la huella del certificado del broker, definida en el archivo local `secrets.h`.

## Requisitos del formato

El formato de muestra debe cumplir los siguientes requisitos:

* ser sencillo de generar desde el firmware del ESP8266;
* poder representarse en JSON;
* incluir el identificador del dispositivo;
* incluir el identificador de sesión;
* indicar la fuente de la señal, inicialmente `A0`;
* incluir información temporal de la muestra;
* incluir el índice incremental de la muestra;
* incluir el valor analógico capturado;
* incluir la frecuencia de adquisición utilizada;
* incluir el intervalo de publicación MQTT;
* permitir indicar la derivación asociada, aunque inicialmente no esté confirmada;
* ser compatible con una transmisión mediante MQTT;
* ser compatible con capturas posteriores en CSV o JSON;
* ser ampliable para futuras versiones del sistema.

## Frecuencia de adquisición, publicación y visualización

En el firmware del dispositivo ECG se distinguen tres intervalos principales relacionados con la señal: adquisición, publicación MQTT y visualización local mediante Arduino Serial Plotter. Estos intervalos no representan el mismo proceso y deben interpretarse de forma separada.

### Frecuencia de adquisición

La frecuencia de adquisición representa la frecuencia con la que el dispositivo lee la señal ECG desde la entrada analógica `A0`.

En la versión actual del firmware, la adquisición se define mediante la constante `SAMPLE_INTERVAL_MS`:

```cpp
const unsigned long SAMPLE_INTERVAL_MS = 5;
```

Este valor equivale aproximadamente a una frecuencia de adquisición de 200 Hz:

```text
1000 ms / 5 ms = 200 muestras por segundo
```

Por tanto, el dispositivo realiza una lectura analógica de la entrada `A0` aproximadamente cada 5 ms. Esta lectura constituye el dato base del sistema y se obtiene como valor ADC crudo mediante `analogRead(A0)`.

Para evitar valores duplicados o inconsistentes, el firmware actual calcula la frecuencia de adquisición a partir del intervalo de muestreo:

```cpp
const unsigned long ACQUISITION_SAMPLING_RATE_HZ = 1000UL / SAMPLE_INTERVAL_MS;
```

### Frecuencia de publicación MQTT

La frecuencia de publicación MQTT no debe confundirse con la frecuencia de adquisición.

En la versión actual del firmware, la publicación MQTT se realiza mediante el intervalo `PUBLISH_INTERVAL_MS`:

```cpp
const unsigned long PUBLISH_INTERVAL_MS = 100;
```

Este valor implica que el dispositivo intenta publicar un mensaje MQTT aproximadamente cada 100 ms, es decir, unos 10 mensajes por segundo:

```text
1000 ms / 100 ms = 10 publicaciones por segundo
```

En esta fase, el dispositivo adquiere la señal aproximadamente a 200 Hz, pero publica por MQTT la última muestra disponible cada 100 ms. Por tanto, la frecuencia efectiva de publicación de mensajes MQTT es menor que la frecuencia real de adquisición.

Esta decisión reduce la carga de comunicación durante las pruebas iniciales del prototipo, pero deja pendiente como mejora futura la publicación por lotes de muestras para transmitir más información temporal sin enviar un mensaje MQTT por cada lectura individual.

### Frecuencia de salida hacia Arduino Serial Plotter

La salida hacia Arduino Serial Plotter también utiliza un intervalo propio, definido mediante `SERIAL_PLOTTER_INTERVAL_MS`:

```cpp
const unsigned long SERIAL_PLOTTER_INTERVAL_MS = 40;
```

Este valor equivale aproximadamente a 25 valores por segundo:

```text
1000 ms / 40 ms = 25 valores por segundo
```

La adquisición de la señal se mantiene a 200 Hz, pero la salida por serie se reduce para facilitar la visualización local y evitar que el Serial Plotter muestre una ventana temporal demasiado estrecha.

En modo Serial Plotter, la salida serie imprime únicamente valores numéricos de la señal ECG, evitando logs de texto que puedan interferir con la gráfica.

### Resumen de intervalos

| Proceso              |                    Constante | Intervalo | Frecuencia aproximada | Función                         |
| -------------------- | ---------------------------: | --------: | --------------------: | ------------------------------- |
| Adquisición de señal |         `SAMPLE_INTERVAL_MS` |      5 ms |                200 Hz | Lectura analógica de `A0`       |
| Publicación MQTT     |        `PUBLISH_INTERVAL_MS` |    100 ms |         10 mensajes/s | Envío periódico al broker MQTT  |
| Serial Plotter       | `SERIAL_PLOTTER_INTERVAL_MS` |     40 ms |          25 valores/s | Visualización local limpia      |
| OLED                 | `DISPLAY_UPDATE_INTERVAL_MS` |    250 ms |   4 actualizaciones/s | Estado local del dispositivo    |
| Estado/logs          |         `STATUS_INTERVAL_MS` |  60000 ms |         1 mensaje/min | Información periódica de estado |

## Formato actual de muestra individual

El formato actual de una muestra ECG publicada por MQTT es un objeto JSON con la siguiente estructura:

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

Este formato sustituye al formato inicial utilizado en Sprint 2, en el que se empleaba el campo `sampling_rate_hz`. A partir del Sprint 4 se utiliza el campo `acquisition_sampling_rate_hz` para dejar claro que representa la frecuencia aproximada de adquisición de la señal, no la frecuencia de publicación MQTT.

## Descripción de campos

| Campo                          |    Tipo |       Ejemplo | Descripción                                                                                                                                                                                     |
| ------------------------------ | ------: | ------------: | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `device_id`                    |  string |     `ecg_001` | Identificador lógico del dispositivo ECG que genera la muestra.                                                                                                                                 |
| `session_id`                   |  string | `session_001` | Identificador de la sesión de captura. Permite agrupar muestras pertenecientes a una misma prueba.                                                                                              |
| `subject_id`                   |  string | `subject_001` | Identificador del sujeto o prueba experimental. No debe contener datos personales identificativos.                                                                                              |
| `protocol`                     |  string |    `mqtt_tls` | Protocolo utilizado para transmitir la muestra. En la versión actual se emplea MQTT sobre TLS.                                                                                                  |
| `source`                       |  string |          `A0` | Entrada física desde la que se captura la señal. En la fase actual corresponde a la entrada analógica `A0`.                                                                                     |
| `lead`                         |  string |     `unknown` | Derivación asociada a la señal. Inicialmente se mantiene como `unknown` porque todavía no se ha confirmado de forma definitiva si la señal corresponde a `Lead I`, `Lead II` u otra derivación. |
| `sample_index`                 | integer |         `125` | Índice incremental de la muestra desde el inicio de la ejecución del firmware.                                                                                                                  |
| `time_ms`                      | integer |       `12345` | Tiempo transcurrido en milisegundos desde el arranque del dispositivo.                                                                                                                          |
| `acquisition_sampling_rate_hz` | integer |         `200` | Frecuencia aproximada de adquisición configurada en el firmware.                                                                                                                                |
| `publish_interval_ms`          | integer |         `100` | Intervalo de publicación MQTT configurado en el firmware.                                                                                                                                       |
| `value`                        | integer |         `532` | Valor analógico crudo leído desde `A0` mediante `analogRead(A0)`.                                                                                                                               |

## Justificación del diseño

El formato se ha definido para representar muestras individuales capturadas desde el dispositivo ECG real.

En esta fase no se envían todavía latidos segmentados ni ventanas completas de señal, sino lecturas analógicas generadas por el firmware. Por ello, el campo principal es `value`, que representa el valor leído desde `A0`.

El campo `device_id` permite identificar el dispositivo de origen. Esto será útil si en el futuro se utilizan varios dispositivos o varias sesiones de captura.

El campo `session_id` permite agrupar muestras que pertenecen a una misma sesión experimental. Esto será especialmente importante cuando se generen capturas reales, archivos CSV o registros asociados a una prueba concreta.

El campo `subject_id` permite diferenciar pruebas experimentales sin incluir datos personales identificativos.

El campo `source` permite distinguir la entrada física utilizada. Actualmente se usa `A0`, pero el formato queda preparado para futuras ampliaciones.

El campo `lead` se mantiene como `unknown`, ya que en esta fase no se debe asumir todavía que la señal capturada corresponde de forma definitiva a una derivación clínica concreta. Más adelante, si se confirma la correspondencia de la señal, este campo podrá tomar valores como:

```text
Lead I
Lead II
Lead III
```

El campo `sample_index` permite ordenar las muestras y detectar posibles saltos en la secuencia.

El campo `time_ms` proporciona una referencia temporal relativa al arranque del dispositivo.

El campo `acquisition_sampling_rate_hz` permite documentar la frecuencia de adquisición utilizada durante la captura, algo importante si posteriormente se comparan pruebas realizadas con distintas configuraciones.

El campo `publish_interval_ms` permite conocer cada cuánto se publican mensajes MQTT, diferenciando este proceso de la adquisición real de la señal.

## Topic MQTT utilizado

Para el envío de muestras individuales se utiliza el siguiente topic MQTT:

```text
ecg/devices/ecg_001/samples
```

Donde:

```text
ecg        → dominio funcional de la aplicación
devices    → origen de los datos
ecg_001    → identificador del dispositivo
samples    → tipo de mensaje enviado
```

Esta estructura permite organizar los mensajes por dispositivo y facilita la ampliación futura del sistema.

## Ejemplo de publicación MQTT

Ejemplo de payload publicado en el topic:

```text
ecg/devices/ecg_001/samples
```

Payload:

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

## Relación con el firmware

El firmware actual define la entrada de señal, los identificadores de sesión, el topic MQTT y los intervalos de adquisición, publicación y visualización local.

La lectura de la señal se realiza desde la entrada analógica `A0`:

```cpp
const int ECG_PIN = A0;
```

La adquisición actual se configura mediante:

```cpp
const unsigned long SAMPLE_INTERVAL_MS = 5;
const unsigned long ACQUISITION_SAMPLING_RATE_HZ = 1000UL / SAMPLE_INTERVAL_MS;
```

La publicación MQTT se configura mediante:

```cpp
const unsigned long PUBLISH_INTERVAL_MS = 100;
```

La salida hacia Arduino Serial Plotter se configura mediante:

```cpp
const unsigned long SERIAL_PLOTTER_INTERVAL_MS = 40;
```

Para que el mensaje MQTT represente correctamente la última muestra adquirida, el firmware almacena internamente:

```cpp
unsigned long lastEcgSampleIndex = 0;
unsigned long lastEcgTimeMs = 0;
int lastEcgValue = 0;
```

De este modo, los campos `sample_index`, `time_ms` y `value` publicados por MQTT corresponden a la última muestra adquirida realmente, no únicamente al instante de publicación del mensaje.

## Relación con el almacenamiento

El formato definido facilita su almacenamiento posterior en archivos o bases de datos temporales.

Las capturas reales podrán almacenarse en distintos formatos según su finalidad:

* TXT como captura bruta o log de mensajes;
* JSON o JSONL como representación cercana al payload MQTT;
* CSV como formato estructurado para análisis, visualización y machine learning;
* InfluxDB como almacenamiento temporal orientado a series temporales.

Una posible correspondencia para InfluxDB sería:

| Elemento    | Valor                                                                          |
| ----------- | ------------------------------------------------------------------------------ |
| Measurement | `ecg_samples`                                                                  |
| Tags        | `device_id`, `session_id`, `subject_id`, `source`, `lead`                      |
| Fields      | `value`, `sample_index`, `acquisition_sampling_rate_hz`, `publish_interval_ms` |
| Timestamp   | generado por el backend o derivado de `time_ms`                                |

Esta estructura permitiría consultar la evolución temporal de la señal y visualizarla posteriormente en la plataforma web.

## Relación con la visualización web

La plataforma web podrá utilizar los campos `time_ms` y `value` para representar la señal ECG en una gráfica temporal.

En una primera versión, la visualización podrá mostrar:

* eje X: tiempo o índice de muestra;
* eje Y: valor analógico leído;
* estado del dispositivo;
* identificador de sesión;
* fuente de la señal;
* frecuencia de adquisición;
* intervalo de publicación;
* derivación asociada, cuando esté confirmada.

La señal se representará inicialmente como valor ADC crudo, no como señal calibrada en milivoltios. Por tanto, la interfaz no deberá presentar los valores como mediciones clínicas ni afirmar que la señal tiene calibración diagnóstica.

El visor web deberá tener en cuenta que la adquisición se realiza aproximadamente a 200 Hz, pero la publicación MQTT actual transmite únicamente la última muestra disponible cada 100 ms. Por ello, la visualización en directo puede recibir menos puntos que los adquiridos internamente por el dispositivo.

Para mejorar la fluidez del visor ECG web, se contempla como mejora posterior el envío por lotes de muestras.

## Relación con las derivaciones ECG

El dispositivo dispone de electrodos identificados como `R`, `L` y `F`.

Teóricamente, a partir de estos electrodos pueden definirse derivaciones como:

```text
Lead I  = L - R
Lead II = F - R
```

No obstante, en esta fase la señal se documenta como lectura analógica desde `A0`, sin confirmar todavía una derivación clínica concreta.

Por este motivo, el campo `lead` se mantiene inicialmente como:

```json
"lead": "unknown"
```

Esta decisión evita asumir información clínica que todavía no se ha validado experimentalmente.

## Limitaciones del formato actual

El formato definido es una versión inicial y presenta varias limitaciones:

* utiliza `time_ms` relativo al arranque del dispositivo, no una marca temporal absoluta;
* no incluye todavía sincronización temporal con el servidor;
* no incluye información de calidad de señal;
* no incluye información de batería;
* no incluye todavía filtrado ni preprocesamiento digital avanzado;
* no confirma una derivación clínica concreta;
* no representa todavía ventanas completas de señal;
* no incluye compresión;
* la publicación MQTT actual no transmite todas las muestras adquiridas;
* la señal no está calibrada en milivoltios;
* el sistema no tiene finalidad diagnóstica.

Estas limitaciones son aceptables para esta fase experimental del TFG, siempre que queden documentadas y no se presenten como un sistema clínico validado.

## Formato de lote de muestras como mejora futura

Aunque la versión actual publica muestras individuales, para una señal ECG real puede ser más eficiente enviar lotes de muestras.

El envío por lotes reduciría el número de mensajes MQTT y permitiría conservar mayor resolución temporal en el backend y en el visor web.

Un posible formato de lote sería:

```json
{
  "device_id": "ecg_001",
  "session_id": "session_001",
  "subject_id": "subject_001",
  "protocol": "mqtt_tls",
  "source": "A0",
  "lead": "unknown",
  "acquisition_sampling_rate_hz": 200,
  "publish_interval_ms": 100,
  "batch_start_index": 1200,
  "batch_start_time_ms": 6000,
  "samples": [
    {
      "sample_index": 1200,
      "time_ms": 6000,
      "value": 512
    },
    {
      "sample_index": 1201,
      "time_ms": 6005,
      "value": 515
    },
    {
      "sample_index": 1202,
      "time_ms": 6010,
      "value": 518
    }
  ]
}
```

Para este caso se podría utilizar un topic específico:

```text
ecg/devices/ecg_001/batches
```

No obstante, para la validación inicial del Sprint 4 se mantiene el topic de muestras individuales:

```text
ecg/devices/ecg_001/samples
```

La publicación por lotes queda identificada como mejora futura para mejorar la visualización web y facilitar el análisis temporal avanzado.

## Posibles ampliaciones futuras

En fases posteriores, el formato podrá ampliarse con campos como:

```json
{
  "firmware_version": "0.1.0",
  "wifi_rssi": -55,
  "battery_level": 87,
  "signal_quality": "unknown",
  "filtering": "none",
  "calibration": "adc_raw"
}
```

También podrá evolucionar hacia un formato de lotes más eficiente si se detecta que enviar muestra a muestra o publicar únicamente la última muestra disponible no es suficiente para la visualización web o para el análisis temporal.

## Decisión adoptada

Para el Sprint 4 se adopta la siguiente decisión técnica:

```text
La señal ECG se adquiere aproximadamente a 200 Hz mediante lectura analógica en A0.
```

La adquisición se configura mediante:

```text
SAMPLE_INTERVAL_MS = 5 ms
```

La publicación MQTT se mantiene en:

```text
PUBLISH_INTERVAL_MS = 100 ms
```

La salida hacia Arduino Serial Plotter se mantiene en:

```text
SERIAL_PLOTTER_INTERVAL_MS = 40 ms
```

Por tanto, la adquisición, la publicación MQTT y la visualización local se consideran procesos distintos y deben documentarse por separado.

## Conclusión

Se actualiza el formato de muestras ECG para reflejar el estado actual del dispositivo durante el Sprint 4.

El formato actual se basa en JSON y está orientado a transmisión MQTT sobre TLS. Incluye la información mínima necesaria para enviar una lectura analógica desde el dispositivo ECG hacia el sistema de información: identificador de dispositivo, identificador de sesión, sujeto experimental, protocolo, fuente de señal, derivación, índice de muestra, tiempo relativo, frecuencia de adquisición, intervalo de publicación y valor leído.

Esta definición permite avanzar hacia la visualización web inicial del Sprint 4, manteniendo la trazabilidad de las muestras y dejando preparada la evolución hacia almacenamiento, replay de capturas, publicación por lotes, análisis temporal y modelos de machine learning.