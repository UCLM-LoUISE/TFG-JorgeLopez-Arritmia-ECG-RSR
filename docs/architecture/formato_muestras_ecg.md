# Formato inicial de muestras ECG para transmisión MQTT

## Objetivo del documento

Este documento define el formato inicial de las muestras ECG capturadas por el dispositivo físico del TFG para su posterior transmisión mediante MQTT.

El objetivo es establecer una estructura de datos sencilla, trazable y ampliable que permita enviar las lecturas capturadas por el dispositivo ECG desde el firmware hacia el sistema de información.

Esta definición forma parte del Sprint 2, centrado en la programación inicial del dispositivo ECG real, la lectura analógica de la señal y la preparación de la comunicación mediante WiFi y MQTT.

## Contexto dentro del TFG

Durante el Sprint 1 se trabajó con un dataset público de señales ECG procedente de Kaggle, derivado de bases de datos biomédicas como MIT-BIH. Esos datos estaban ya segmentados, preprocesados y etiquetados, por lo que fueron útiles para validar una primera fase experimental con modelos clásicos de aprendizaje automático.

Sin embargo, el sistema final del TFG debe trabajar también con señales capturadas desde un dispositivo físico tipo Holter de 3 derivaciones. Por este motivo, en el Sprint 2 se comienza a trabajar con el hardware real, formado por un ECG-SENSOR conectado a una placa compatible con ESP8266/Wemos D1.

En esta fase ya se ha verificado que el dispositivo puede:

* leer valores analógicos desde el pin `A0`;
* conectarse correctamente a una red WiFi;
* obtener una dirección IP;
* mantener la lectura analógica mientras permanece conectado;
* mostrar por monitor serie el estado de la conexión y las muestras capturadas.

El siguiente paso es definir cómo se representarán esas muestras para poder enviarlas mediante MQTT.

## Protocolo de transmisión elegido

El protocolo elegido para la transmisión inicial de muestras ECG es MQTT.

MQTT resulta adecuado para este caso porque está orientado a comunicación ligera entre dispositivos, permite trabajar con un modelo publicador/suscriptor y encaja con la arquitectura prevista del sistema de información:

```text
Dispositivo ECG → WiFi móvil → MQTT → Backend / receptor → almacenamiento → visualización
```

En esta fase no se plantea HTTP como protocolo principal de transmisión. La comunicación se diseñará tomando MQTT como referencia.

## Requisitos del formato

El formato inicial debe cumplir los siguientes requisitos:

* ser sencillo de generar desde el firmware del ESP8266;
* poder representarse en JSON;
* incluir el identificador del dispositivo;
* indicar la fuente de la señal, inicialmente `A0`;
* incluir información temporal de la muestra;
* incluir el valor analógico capturado;
* incluir la frecuencia de muestreo utilizada;
* permitir indicar la derivación asociada, aunque inicialmente no esté confirmada;
* ser compatible con una transmisión mediante MQTT;
* ser ampliable para futuras versiones del sistema.

## Frecuencia de muestreo

En la prueba inicial del Sprint 2 se ha utilizado una frecuencia aproximada de 100 Hz, equivalente a una muestra cada 10 ms.

Esta frecuencia se considera adecuada para validar la adquisición básica, la conexión WiFi y la transmisión inicial mediante MQTT sin sobrecargar el prototipo.

No obstante, esta frecuencia no se considera necesariamente definitiva para el uso final del dispositivo. En fases posteriores del TFG se podrá estudiar una frecuencia de muestreo superior, por ejemplo 250 Hz, si el hardware, la transmisión y el sistema de almacenamiento lo permiten.

Por tanto, el formato de muestra incluye explícitamente el campo `sampling_rate_hz`, de forma que el sistema pueda conocer la frecuencia utilizada en cada captura.

## Formato de muestra individual

El formato inicial de una muestra ECG será un objeto JSON con la siguiente estructura:

```json
{
  "device_id": "ecg_001",
  "protocol": "mqtt",
  "source": "A0",
  "lead": "unknown",
  "sample_index": 125,
  "time_ms": 12345,
  "sampling_rate_hz": 100,
  "value": 532
}
```

## Descripción de campos

| Campo              | Tipo    | Ejemplo   | Descripción                                                                                                                                                                                     |
| ------------------ | ------- | --------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `device_id`        | string  | `ecg_001` | Identificador lógico del dispositivo ECG que genera la muestra.                                                                                                                                 |
| `protocol`         | string  | `mqtt`    | Protocolo utilizado para transmitir la muestra. En esta fase se fija como `mqtt`.                                                                                                               |
| `source`           | string  | `A0`      | Entrada física desde la que se captura la señal. En la fase actual corresponde al pin analógico `A0`.                                                                                           |
| `lead`             | string  | `unknown` | Derivación asociada a la señal. Inicialmente se mantiene como `unknown` porque todavía no se ha confirmado de forma definitiva si la señal corresponde a `Lead I`, `Lead II` u otra derivación. |
| `sample_index`     | integer | `125`     | Índice incremental de la muestra desde el inicio de la ejecución del firmware.                                                                                                                  |
| `time_ms`          | integer | `12345`   | Tiempo transcurrido en milisegundos desde el arranque del dispositivo.                                                                                                                          |
| `sampling_rate_hz` | integer | `100`     | Frecuencia de muestreo aproximada configurada en el firmware.                                                                                                                                   |
| `value`            | integer | `532`     | Valor analógico leído desde `A0` mediante `analogRead(A0)`.                                                                                                                                     |

## Justificación del diseño

El formato se ha definido para representar muestras individuales capturadas desde el dispositivo ECG real.

En esta primera fase no se envían todavía latidos segmentados ni ventanas completas de señal, sino lecturas analógicas generadas por el firmware. Por ello, el campo principal es `value`, que representa el valor leído desde `A0`.

El campo `device_id` permite identificar el dispositivo de origen. Esto será útil si en el futuro se utilizan varios dispositivos o varias sesiones de captura.

El campo `source` permite distinguir la entrada física utilizada. Actualmente se usa `A0`, pero el formato queda preparado para futuras ampliaciones.

El campo `lead` se mantiene como `unknown`, ya que en esta fase no se debe asumir todavía que la señal capturada corresponde de forma definitiva a una derivación clínica concreta. Más adelante, si se confirma la correspondencia de la señal, este campo podrá tomar valores como:

```text
Lead I
Lead II
Lead III
```

El campo `sample_index` permite ordenar las muestras y detectar posibles saltos en la secuencia.

El campo `time_ms` proporciona una referencia temporal relativa al arranque del dispositivo.

El campo `sampling_rate_hz` permite documentar la frecuencia utilizada durante la captura, algo importante si posteriormente se comparan pruebas realizadas con distintas frecuencias.

## Topic MQTT propuesto

Para el envío de muestras individuales se propone el siguiente topic MQTT:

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
  "protocol": "mqtt",
  "source": "A0",
  "lead": "unknown",
  "sample_index": 125,
  "time_ms": 12345,
  "sampling_rate_hz": 100,
  "value": 532
}
```

## Formato de lote de muestras

Aunque la primera versión puede enviar muestras individuales, para una señal ECG real puede ser más eficiente enviar lotes de muestras.

El envío por lotes reduce el número de mensajes MQTT y puede facilitar el almacenamiento posterior.

Un posible formato de lote sería:

```json
{
  "device_id": "ecg_001",
  "protocol": "mqtt",
  "source": "A0",
  "lead": "unknown",
  "sampling_rate_hz": 100,
  "batch_start_time_ms": 12345,
  "samples": [
    {
      "sample_index": 125,
      "time_ms": 12345,
      "value": 532
    },
    {
      "sample_index": 126,
      "time_ms": 12355,
      "value": 508
    },
    {
      "sample_index": 127,
      "time_ms": 12365,
      "value": 533
    }
  ]
}
```

Para este caso se propone el topic:

```text
ecg/devices/ecg_001/batches
```

No obstante, para la primera validación del Sprint 2 se puede comenzar con muestras individuales y dejar el envío por lotes como mejora posterior.

## Relación con el firmware

El firmware actual ya muestra por monitor serie información similar a la que formará parte del mensaje MQTT:

```text
sample=1731, time_ms=22725, A0=511, wifi_status=connected, ip=10.59.233.101
```

A partir de esta información, el firmware podrá construir un objeto JSON con los campos definidos en este documento.

La lectura actual desde `A0` se mantendrá como fuente inicial de señal:

```cpp
analogRead(A0)
```

La transmisión MQTT se implementará en una tarea posterior del Sprint 2.

## Relación con el almacenamiento

El formato definido facilita su almacenamiento posterior en una base de datos temporal como InfluxDB.

Una posible correspondencia sería:

| Elemento    | Valor                                           |
| ----------- | ----------------------------------------------- |
| Measurement | `ecg_samples`                                   |
| Tags        | `device_id`, `source`, `lead`                   |
| Fields      | `value`, `sample_index`, `sampling_rate_hz`     |
| Timestamp   | generado por el backend o derivado de `time_ms` |

Esta estructura permitiría consultar la evolución temporal de la señal y visualizarla posteriormente en la plataforma web.

## Relación con la visualización

La plataforma web podrá utilizar los campos `time_ms` y `value` para representar la señal ECG en una gráfica temporal.

En una primera versión, la visualización podría mostrar:

* eje X: tiempo o índice de muestra;
* eje Y: valor analógico leído;
* estado del dispositivo;
* fuente de la señal;
* frecuencia de muestreo;
* derivación asociada, cuando esté confirmada.

## Relación con las derivaciones ECG

El dispositivo dispone de electrodos identificados como `R`, `L` y `F`.

Teóricamente, a partir de estos electrodos pueden definirse derivaciones como:

```text
Lead I  = L - R
Lead II = F - R
```

No obstante, en esta fase la señal se documenta como lectura analógica desde `A0`, sin confirmar todavía una derivación concreta.

Por este motivo, el campo `lead` se mantiene inicialmente como:

```json
"lead": "unknown"
```

Esta decisión evita asumir información clínica que todavía no se ha validado experimentalmente.

## Limitaciones del formato inicial

El formato definido es una primera versión y presenta algunas limitaciones:

* utiliza `time_ms` relativo al arranque del dispositivo, no una marca temporal absoluta;
* no incluye todavía sincronización temporal con el servidor;
* no incluye información de calidad de señal;
* no incluye información de batería;
* no incluye todavía filtrado ni preprocesamiento;
* no confirma una derivación clínica concreta;
* no representa todavía ventanas completas de señal;
* no incluye compresión;
* no optimiza aún el envío para frecuencias de muestreo superiores.

Estas limitaciones son aceptables para esta fase inicial del Sprint 2.

## Posibles ampliaciones futuras

En fases posteriores, el formato podrá ampliarse con campos como:

```json
{
  "firmware_version": "0.1.0",
  "wifi_rssi": -55,
  "battery_level": 87,
  "signal_quality": "unknown",
  "session_id": "session_001"
}
```

También podrá evolucionar hacia un formato de lotes más eficiente si se detecta que enviar muestra a muestra genera demasiada carga de red.

## Decisión adoptada

Para el Sprint 2 se adopta la siguiente decisión técnica:

```text
La transmisión inicial de muestras ECG se diseñará mediante MQTT.
```

La frecuencia de muestreo inicial se mantiene en:

```text
100 Hz
```

Esta frecuencia se utilizará para validar adquisición, conexión WiFi y transmisión MQTT.

En fases posteriores se estudiará si conviene aumentar la frecuencia de muestreo, por ejemplo a 250 Hz, en función de las capacidades del dispositivo, la estabilidad de la transmisión y los requisitos de análisis de señal.

## Conclusión

Se define un formato inicial de muestras ECG basado en JSON y orientado a transmisión MQTT.

El formato incluye la información mínima necesaria para enviar una lectura analógica desde el dispositivo ECG hacia el sistema de información: identificador de dispositivo, protocolo, fuente de señal, derivación, índice de muestra, tiempo relativo, frecuencia de muestreo y valor leído.

Esta definición permite avanzar hacia la siguiente tarea del Sprint 2: preparar una primera prueba de envío de muestras ECG mediante MQTT.
