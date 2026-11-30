# Formato de muestras ECG para transmisión MQTT

## Objetivo del documento

Este documento define el formato actualmente utilizado para representar y transmitir las muestras ECG adquiridas por el dispositivo físico del TFG mediante MQTT sobre TLS.

El objetivo es mantener una estructura de datos sencilla, trazable y ampliable que permita conservar la relación entre:

- dispositivo;
- sesión;
- sujeto pseudónimo;
- origen físico de la señal;
- índice de muestra;
- referencia temporal;
- frecuencia objetivo de adquisición;
- intervalo de publicación;
- valor analógico adquirido.

La primera versión de este documento se elaboró durante el Sprint 2. La Issue #84 incorpora el contrato de lotes descrito aquí; las capturas `session_010` a `session_016` documentan su cadencia medida y las pérdidas que aún persisten bajo latencia de red prolongada.

El sistema tiene carácter experimental y no diagnóstico.

## Contexto dentro del TFG

El TFG distingue tres fuentes de señal ECG con funciones diferentes:

1. el `ECG Heartbeat Categorization Dataset` de Kaggle, derivado de MIT-BIH y utilizado para clasificación de latidos individuales;
2. la MIT-BIH Arrhythmia Database original distribuida por PhysioNet, destinada a la futura clasificación de ritmos cardíacos sobre registros continuos;
3. las capturas experimentales generadas por el dispositivo físico.

Tras la tutoría del 06/10/2026, la generación reproducible de ECG sintético se incorpora como recurso futuro de desarrollo y experimentación. No constituye una fuente física ni un dataset implementado y queda fuera del payload MQTT/A0. Las dos fuentes principales previstas de Replay siguen siendo MIT-BIH original y capturas propias. Replay sintético es opcional.

El dispositivo propio utiliza una configuración de **tres electrodos físicos** conectados a un módulo ECG cuya salida se adquiere mediante **un único canal analógico** en `A0`.

Por tanto:

```text
Electrodos físicos: 3
Canales analógicos adquiridos: 1
Derivación clínica confirmada: no
lead: unknown
```

No debe describirse el prototipo como un sistema que adquiere tres derivaciones simultáneamente.

## Arquitectura de transmisión

La cadena actualmente implementada es:

```text
Electrodos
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

Las capturas experimentales pueden almacenarse localmente bajo:

```text
ml/data/real/
```

InfluxDB no forma parte actualmente de la arquitectura implementada.

## Protocolo de transmisión

El dispositivo utiliza MQTT sobre TLS para publicar la señal.

MQTT se adapta al prototipo porque permite una comunicación ligera basada en publicador/suscriptor.

En la arquitectura actual:

- el ESP8266/Wemos D1 actúa como publicador;
- Mosquitto actúa como broker;
- el backend Node.js se suscribe a los mensajes;
- el backend reenvía las muestras al frontend mediante WebSocket.

La comunicación segura utiliza:

- TLS;
- autenticación MQTT mediante usuario y contraseña;
- conexiones anónimas deshabilitadas;
- ACL básica;
- validación del broker desde el ESP8266 mediante fingerprint;
- credenciales reales mantenidas fuera del repositorio.

## Requisitos del formato

El formato debe:

- poder generarse de forma eficiente desde el ESP8266;
- representarse en JSON;
- identificar dispositivo, sesión y sujeto pseudónimo;
- indicar la fuente física de la señal;
- evitar asumir una derivación clínica no confirmada;
- incluir índice y referencia temporal;
- distinguir adquisición de publicación;
- incluir el valor ADC crudo;
- ser procesable por el backend;
- permitir su almacenamiento y reproducción;
- conservar todas las lecturas encoladas en lotes, con overflow observable.

## Frecuencia objetivo, cadencia observada y transmisión

La frecuencia objetivo, la cadencia observada y las salidas MQTT/Serial describen magnitudes distintas. Ninguna certifica por sí sola la frecuencia física de conversión ADC.

### Frecuencia objetivo de adquisición

La configuración actual del firmware utiliza:

```cpp
const unsigned long SAMPLE_INTERVAL_MS = 5;
```

y calcula:

```cpp
const unsigned long ACQUISITION_SAMPLING_RATE_HZ =
    1000UL / SAMPLE_INTERVAL_MS;
```

Por tanto, la frecuencia **objetivo o programada** es:

```text
200 Hz
```

Esta cifra no significa que el dispositivo alcance exactamente 200 muestras por segundo durante toda la ejecución.

### Cadencia de muestras recibidas u observadas

La cadencia recibida se calcula como `(N−1)/T`, donde N cuenta las muestras recibidas y T es la duración en segundos entre sus marcas extremas. En `session_016` y `session_017` es 187,080 y 183,923 muestras/s, respectivamente, según [#93](issue_93_caracterizacion_ruido_discontinuidades.md). Describe el flujo recibido, no la frecuencia física exacta de conversión ADC.

Las marcas de `millis()` preceden a `analogRead(A0)` y no identifican el instante interno de conversión. Con WiFi, el core puede devolver un valor ADC cacheado aproximadamente durante 5 ms, por lo que una llamada no certifica una conversión física nueva.

La cadencia de lecturas registradas o de muestras recibidas puede ser inferior a la frecuencia objetivo debido a tareas concurrentes del firmware, entre ellas:

- WiFi;
- MQTT/TLS;
- actualización de pantalla;
- operaciones del bucle principal.

Por ello, el campo `acquisition_sampling_rate_hz` documenta la **configuración objetivo del firmware**, no una medición de la cadencia observada ni de la frecuencia física de conversión ADC.

Al calcular una cadencia deben identificarse el flujo analizado y las marcas utilizadas. Las lecturas registradas por el firmware y las muestras recibidas no son equivalentes cuando hay descartes o pérdidas de entrega.

### Frecuencia de publicación MQTT

La publicación utiliza actualmente:

```cpp
const unsigned long PUBLISH_INTERVAL_MS = 100;
```

lo que corresponde aproximadamente a:

```text
10 publicaciones por segundo
```

La frecuencia de publicación no es equivalente a la frecuencia de adquisición.

### Serial Plotter

La salida local hacia Arduino Serial Plotter utiliza:

```cpp
const unsigned long SERIAL_PLOTTER_INTERVAL_MS = 40;
```

equivalente aproximadamente a:

```text
25 valores por segundo
```

Su finalidad es únicamente facilitar la visualización local.

### Resumen

| Proceso | Constante | Intervalo nominal | Frecuencia nominal | Significado |
|---|---|---:|---:|---|
| Adquisición | `SAMPLE_INTERVAL_MS` | 5 ms | 200 Hz | Objetivo programado de lectura de `A0` |
| Publicación MQTT | `PUBLISH_INTERVAL_MS` | 100 ms ordinarios, 50 ms durante el drenaje | Hasta 10 o 20 mensajes/s, respectivamente | Hasta 32 muestras por lote, sujeto a la duración del envío |
| Serial Plotter | `SERIAL_PLOTTER_INTERVAL_MS` | 40 ms | ~25 valores/s | Opcional; desactivado por defecto |
| OLED periódica | `DISPLAY_UPDATE_INTERVAL_MS` | 1000 ms | ~1 actualización/s | Opcional; desactivada por defecto; se mantienen avisos de conexión |
| Logs de estado | `STATUS_INTERVAL_MS` | 60000 ms | 1/min | Información periódica |

## Formato histórico de muestra individual (compatible)

Antes de #84, el dispositivo publicaba una muestra individual por mensaje MQTT. Este formato continúa siendo aceptado por los consumidores.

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

El topic utilizado es:

```text
ecg/devices/ecg_001/samples
```

## Descripción de campos

| Campo | Tipo | Ejemplo | Descripción |
|---|---:|---:|---|
| `device_id` | string | `ecg_001` | Identificador lógico del dispositivo |
| `session_id` | string | `session_001` | Identificador pseudónimo de la sesión |
| `subject_id` | string | `subject_001` | Identificador pseudónimo del sujeto experimental |
| `protocol` | string | `mqtt_tls` | Protocolo utilizado para la transmisión |
| `source` | string | `A0` | Entrada analógica desde la que se obtiene la señal |
| `lead` | string | `unknown` | Derivación no confirmada |
| `sample_index` | integer | `125` | Índice incremental de la muestra adquirida |
| `time_ms` | integer | `12345` | Tiempo relativo en milisegundos asociado a la adquisición |
| `acquisition_sampling_rate_hz` | integer | `200` | Frecuencia objetivo configurada en firmware |
| `publish_interval_ms` | integer | `100` | Intervalo nominal de publicación ordinaria. Durante el drenaje los lotes pueden salir antes |
| `value` | integer | `532` | Valor ADC crudo leído mediante `analogRead(A0)` |

## Significado de `source` y `lead`

La señal se adquiere mediante:

```text
source = A0
```

El campo `lead` se mantiene como:

```text
lead = unknown
```

porque el hecho de utilizar tres electrodos `R`, `L` y `F` no permite afirmar por sí solo qué derivación entrega el módulo ECG en su salida analógica.

Aunque teóricamente puedan definirse relaciones como:

```text
Lead I   = L - R
Lead II  = F - R
Lead III = F - L
```

el dispositivo no adquiere simultáneamente esas tres derivaciones.

La salida del módulo es única y se lee mediante `A0`.

El valor de `lead` solo deberá cambiarse si existe evidencia técnica suficiente para justificar una derivación concreta.

## Significado de `sample_index` y `time_ms`

Al leer la FIFO, el firmware recupera exactamente los tres campos que componen cada muestra:

```cpp
struct Sample {
  uint32_t sample_index;
  uint32_t time_ms;
  uint16_t value;
};
```

Por ello, los campos:

```text
sample_index
time_ms
value
```

corresponden a la llamada real a `analogRead(A0)`, con `millis()` inmediatamente antes de ella. Con WiFi el core puede devolver un ADC cacheado unos 5 ms: una llamada no certifica una conversión física nueva.

`sample_index` permite:

- ordenar muestras;
- detectar saltos;
- estudiar pérdidas;
- comprobar continuidad.

`time_ms` proporciona una referencia temporal relativa a la ejecución del dispositivo.

No debe confundirse con una marca temporal clínica absoluta.

## Conservación y límites: pérdidas A y B

Antes de #84 se sobrescribían las lecturas intermedias antes de MQTT (pérdida A). La FIFO actual conserva en orden hasta 4096 lecturas. Si falta espacio para el siguiente registro, se rechaza la lectura nueva y aumenta `dropped_samples`. El índice avanza igualmente y permite localizar el descarte en los lotes siguientes.

Una llamada que no llega a ejecutarse por ocupación del loop (pérdida B) no crea entrada ni índice. El hueco aparece en `time_ms`; no se generan lecturas de compensación. Por tanto:

```text
adquirir una muestra ≠ transmitir esa muestra
```

y:

```text
200 Hz objetivo de adquisición ≠ 200 muestras/s retenidas por MQTT
```

RAW-A0 designa las lecturas realmente realizadas (con la limitación de cache del core); RAW-MQTT, las que llegan al consumidor. Este último no se denomina «RAW completo»: puede haber overflow, desconexión o pérdida QoS 0. Reinicio de dispositivo reinicia índices, tiempos y contadores; los uint32 también pueden dar la vuelta.

## Relación con las capturas reales

Las muestras recibidas pueden convertirse en capturas locales bajo:

```text
ml/data/real/
```

Estas capturas permiten:

- análisis técnico;
- replay;
- visualización;
- comprobación de continuidad;
- cálculo posterior de cadencia recibida;
- validación de la integración.

Los valores se conservan como ADC crudo y no como milivoltios clínicamente calibrados.

## Relación con el backend

El backend Node.js recibe actualmente los mensajes MQTT y normaliza las muestras para su uso por los componentes posteriores.

También gestiona capturas locales y comunica los datos al frontend mediante WebSocket.

Por tanto, el backend ya forma parte de la arquitectura implementada y no debe describirse como componente futuro.

## Relación con el frontend

La [adenda post-tutoría del 6 de octubre de 2026](decisiones_post_tutoria_2026-10-06.md) recoge la adaptación futura de referencias MIT-BIH y capturas para Replay e inferencia. Esa adaptación no extiende el payload MQTT implementado ni convierte registros de referencia o sintéticos en lecturas A0. Se conservan RAW, índices, tiempos y significado de los contadores.

El frontend React/Vite dispone actualmente de:

- visualización en modo `Directo`;
- reproducción mediante `Replay CSV`;
- panel de telemetría;
- representación de la señal;
- lógica experimental asociada a picos compatibles con complejos R, intervalos R-R y estimación aproximada de pulso.

La visualización en directo recibe únicamente las muestras que han llegado al backend.

El navegador expande los lotes recibidos sin reconstruir muestras ausentes. CSV conserva una fila por muestra y TXT conserva el payload original por mensaje, incluidos los contadores de firmware.

## Relación con Machine Learning

Las muestras propias no son equivalentes a los datos utilizados para entrenamiento supervisado.

### Kaggle

El dataset de Kaggle contiene latidos ECG ya segmentados y etiquetados.

Los modelos entrenados sobre esos datos requieren una representación compatible antes de poder aplicarse a señal propia continua.

### MIT-BIH original

La línea de clasificación de ritmos utilizará registros continuos anotados de la MIT-BIH Arrhythmia Database original.

Esta línea dispone del [protocolo #92](../ml/issue_92_protocolo_ritmos_ecg.md) y de una [asignación persistida por grupos](../../ml/data/splits/mitbih_original/rhythm_protocol_v1.json), independientes de los latidos de Kaggle. El dataset definitivo de ventanas y el pipeline de inferencia permanecen pendientes, conforme al [cierre del Sprint 07](../sprint/cierreSprint07.md).

### Capturas propias

Las capturas del dispositivo no disponen actualmente de ground truth clínico.

Su utilización será principalmente para:

- inferencia experimental;
- integración;
- latencia;
- estabilidad;
- visualización;
- validación técnica extremo a extremo.

No deben utilizarse para afirmar rendimiento clínico supervisado sin etiquetas de referencia válidas.

## Contrato de lote implementado en la Issue #84

La implementación se basa en:

- almacenar temporalmente las muestras adquiridas;
- agrupar varias muestras en cada publicación MQTT;
- mantener el orden mediante índices y tiempos;
- permitir que backend y frontend procesen el lote completo.

Se mantiene `ecg/devices/ecg_001/samples`. Ejemplo ilustrativo del JSON implementado (no es una nueva captura física):

```json
{
  "type": "ecg_batch",
  "device_id": "ecg_001",
  "session_id": "session_001",
  "subject_id": "subject_001",
  "protocol": "mqtt_tls",
  "source": "A0",
  "lead": "unknown",
  "acquisition_sampling_rate_hz": 200,
  "publish_interval_ms": 100,
  "dropped_samples": 0,
  "max_sample_gap_ms": 12,
  "max_publish_duration_ms": 7,
  "last_publish_duration_ms": 6,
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
    }
  ]
}
```

`samples` contiene entre 1 y 32 objetos, ordenados, cada uno con índice, tiempo y ADC originales. Los metadatos se heredan del lote. El backend sigue aceptando `ecg_sample` histórico y detecta lotes por `samples`.

| Diagnóstico | Semántica |
|---|---|
| `dropped_samples` | Lecturas rechazadas por FIFO llena desde el arranque (uint32) |
| `max_sample_gap_ms` | Máximo intervalo entre llamadas de adquisición desde arranque, incluidas lecturas descartadas |
| `max_publish_duration_ms` | Máximo tiempo de serialización + `publish()` desde arranque; el lote actual sólo puede informar de envíos anteriores |
| `last_publish_duration_ms` | Duración de serialización + publicación del intento anterior, también si falló; cero antes del primer intento. No es un máximo ni la duración del lote que lo contiene |
| `queue_capacity` | Límite superior de lecturas pendientes del firmware emisor. La FIFO histórica declaraba 512, la variante intermedia 2560 y la compacta de 12 bits declara 4096. La ocupación alcanzable depende del espacio que requieran las lecturas |
| `queue_depth` | Lecturas pendientes justo antes de serializar, incluidas las del lote que se enviará |
| `queue_high_watermark` | Máxima ocupación de FIFO desde arranque; no se reinicia al iniciar captura ni al retirar muestras |
| `free_heap_bytes` | Heap libre observado en loop antes de serializar con TLS conectado; no incluye mínimos transitorios del handshake ni mide fragmentación |
| `oldest_sample_age_ms` | Antigüedad de la lectura más antigua pendiente al preparar el lote, en reloj del dispositivo; resta uint32 que admite rollover. No es latencia extremo a extremo |

Estos cinco diagnósticos se incorporan después de `session_014`, sin cambiar los objetos `samples`. Son opcionales para consumidores históricos: su ausencia significa que no hay medición, no cero. El TXT RAW conserva los campos completos; el CSV mantiene sus columnas de muestras. Cada diagnóstico corresponde al lote, no a una medición individual de cada lectura.

`session_015` los valida con `queue_capacity = 512`: heap libre observado de 3768–5112 bytes y edad máxima pendiente de 10743 ms. El incremento de 1871 descartes coincide con todos los índices ausentes; persisten pérdidas ante envíos largos encadenados. El [informe del ensayo](issue_84_tolerancia_latencia.md#resultado-físico-session_015) evita confundir éxito de serialización y almacenamiento con integridad total de la captura.

El [control `session_016`](issue_84_tolerancia_latencia.md#validación-física-final-session_016) conserva 15613 muestras a 187,080 Hz recibidos, con dos saltos que explican los 61 descartes nuevos y 42,977 s como mayor tramo continuo. El resultado es compatible con una adquisición útil para el prototipo y pérdidas puntuales observables, no con una garantía de retención completa.

Los máximos no se reinician al iniciar una captura: una conexión inicial lenta puede dominarlos. Para evaluar estabilidad se calculan dt del CSV y el incremento de `dropped_samples` entre mensajes RAW del tramo estable; no se exige contador absoluto cero.

### Memoria y tamaño máximo

Las cotas se calculan en `lib/EcgCore/src/EcgCore.h` con los identificadores configurados, todos los uint32 a diez dígitos y ADC hasta 1023:

- cabecera JSON: como máximo 520 bytes;
- objeto de muestra: 61 bytes; 32 objetos, 31 comas y cierre `]}`;
- payload máximo: `520 + 32 × 61 + 31 + 2 = 2505` bytes; buffer C de 2506 con NUL;
- reserva MQTT: `5 + 2 + 27 + 2505 = 2539` bytes (cabecera máxima de PubSubClient, longitud del topic y topic);
- buffer MQTT: 2560 bytes, redondeado al bloque superior de 128, margen 21 bytes;
- La FIFO compacta almacena 4096 símbolos de 12 bits en 6144 bytes. Una lectura consecutiva de A0 a los 5, 6 o 7 ms ocupa un símbolo con el ADC y el intervalo. Para otros intervalos inferiores a 4094 ms usa dos símbolos. Un salto de índice o un intervalo mayor o igual a 4094 ms requiere codificar el índice y el tiempo absolutos. La duración nominal máxima desde vacío es 20,48 s a 200 Hz. Las capturas históricas con FIFO de 512 lecturas corresponden a 2,56 s nominales y al mismo presupuesto de almacenamiento para las muestras.

Tras un envío aceptado, el siguiente lote puede comenzar a los 100 ms de su inicio o a los 50 ms si quedan al menos 64 lecturas pendientes. Tras un fallo, la espera de 100 ms empieza al terminar el intento. El bucle intenta un solo lote por vuelta. El tiempo que ocupe la escritura TLS limita la cadencia efectiva.

Tras `session_011`, una tarea recurrente cooperativa del core comprueba adquisición durante las cesiones de CPU de red, además del loop. Ejecuta en contexto de usuario, sin ISR, con el mismo control de vencimiento de 5 ms y sin compensar lecturas pasadas. El registro de la tarea reserva memoria una vez; las lecturas no reservan. Las muestras añadidas durante un envío permanecen para el siguiente lote. Las secciones sin cesiones pueden seguir causando huecos: véanse las [mediciones de adquisición cooperativa](../../firmware/ecg-device/README.md#segunda-validación-física-session_011).

`session_012` valida esa mejora a 80 MHz: 178,285 muestras recibidas/s, sin nuevos descartes ni saltos de índice, ningún intervalo >20 ms y máximo de 19 ms. Quedan 179 intervalos >15 ms que cortan el trazo. La configuración posterior usa CPU a 160 MHz, recomendada por BearSSL para TLS; no cambia el contrato ni convierte los 200 Hz nominales en una garantía.

`session_014`, tras el ajuste a 160 MHz, registra 183,915 muestras recibidas/s y un tramo continuo de 37,987 s. Los pares con índices consecutivos tienen dt de 5–13 ms. Hay siete saltos de índice que suman 295 lecturas, coincidiendo con el incremento de `dropped_samples`; el mayor hueco es 779 ms. Publicaciones de hasta 1488 ms superan la cobertura disponible de la FIFO. Mejora la continuidad estable, pero persiste pérdida por overflow con latencias prolongadas. El [análisis de la captura](../../firmware/ecg-device/README.md#cuarta-validación-física-session_014) separa esos resultados de la validación del detector de pulso.

La FIFO y el payload son estáticos. PubSubClient reserva su buffer una vez; se comprueba el resultado de `setBufferSize`. `snprintf` comprueba truncado y un lote incompleto nunca se publica ni se retira.

Tras medir `session_010`, el buffer de salida TLS se configura con 4096 bytes de aplicación, manteniendo recepción de 16384. BearSSL 3.1.2 usa por defecto salida de 512 y espera al ACK TCP por cada fragmento. Sus tamaños efectivos son potencias de dos: 2432 daría 2048, insuficiente para el paquete máximo de 2389; 4096 permite un lote completo. El incremento de heap TLS es 3584 bytes frente a la configuración inicial, más los overheads que la librería ya reservaba. Las comprobaciones estáticas impiden que el contrato supere esa capacidad. `session_011` mejoró de 94,466 a 112,843 muestras recibidas/s, pero mantuvo huecos entre lotes: ampliar el buffer no resolvió la continuidad. Fuente: [implementación de BearSSL en ESP8266 3.1.2](https://github.com/esp8266/Arduino/blob/3.1.2/libraries/ESP8266WiFi/src/WiFiClientSecureBearSSL.cpp).

Las entradas sólo se retiran si `PubSubClient::publish()` devuelve `true`. Para QoS 0 eso indica éxito local según la librería, **no ACK del broker ni recepción backend**. Una desconexión/reinicio aún puede perder datos. Fuente: [código de PubSubClient 2.8](https://github.com/knolleary/pubsubclient/blob/v2.8/src/PubSubClient.cpp).

## Posibles ampliaciones futuras

El formato podría ampliarse posteriormente con campos como:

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

Cualquier ampliación debe mantener compatibilidad, trazabilidad y una semántica claramente documentada.

## Limitaciones del formato actual

El formato actual presenta las siguientes limitaciones:

- `time_ms` es relativo a la ejecución del dispositivo;
- `acquisition_sampling_rate_hz` representa el objetivo programado, no una medición de cadencia ni de conversión ADC;
- una FIFO finita puede desbordarse y QoS 0 no confirma recepción extremo a extremo;
- `lead` permanece como `unknown`;
- la señal se expresa como ADC crudo, no en milivoltios calibrados;
- no incluye una métrica validada de calidad de señal;
- el loop cooperativo puede dejar intervalos sin adquisición durante WiFi/TLS;
- no incluye compresión;
- no aporta ground truth clínico;
- el sistema no tiene finalidad diagnóstica.

## Decisión técnica vigente

El estado implementado, con cadencia medida y pérdidas puntuales documentadas en `session_014` a `session_016`, es:

```text
Adquisición objetivo:
SAMPLE_INTERVAL_MS = 5 ms
→ 200 Hz programados

Publicación:
PUBLISH_INTERVAL_MS = 100 ms ordinarios desde el inicio del envío
→ hasta 10 lotes/s en régimen ordinario y hasta 20 lotes/s durante el drenaje

Serial Plotter:
SERIAL_PLOTTER_INTERVAL_MS = 40 ms
→ ~25 valores/s cuando se activa (desactivado por defecto)

Formato MQTT:
ecg_batch con objetos, topic conservado y compatibilidad individual

Limitación:
overflow explícito, pérdida B y entrega QoS 0 no garantizada
```

Estas magnitudes deben mantenerse separadas en toda la documentación y en la memoria del TFG.

## Conclusión

El formato actual permite identificar y transmitir muestras ECG experimentales desde el dispositivo hacia la plataforma mediante MQTT sobre TLS.

Cada lote conserva información de dispositivo, sesión, sujeto pseudónimo, fuente, derivación no confirmada y contadores; cada muestra conserva su índice, tiempo relativo y valor ADC.

La configuración actual utiliza una frecuencia objetivo de 200 Hz y un intervalo de publicación de aproximadamente 100 ms, pero estos valores no implican que se transmitan 200 muestras por segundo.

La FIFO elimina la sobrescritura silenciosa, pero no recupera lecturas que nunca se ejecutaron ni proporciona entrega confirmada. La aceptación física requiere medir continuidad, cadencia recibida y evolución del overflow tras estabilizar la conexión.
