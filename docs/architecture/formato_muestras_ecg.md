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

La primera versión de este documento se elaboró durante el Sprint 2 y fue ampliada durante los Sprints posteriores. Esta versión representa el estado técnico previo a la corrección de la pérdida de muestras prevista en la Issue #84.

El sistema tiene carácter experimental y no diagnóstico.

## Contexto dentro del TFG

El TFG distingue tres fuentes de señal ECG con funciones diferentes:

1. el `ECG Heartbeat Categorization Dataset` de Kaggle, derivado de MIT-BIH y utilizado para clasificación de latidos individuales;
2. la MIT-BIH Arrhythmia Database original distribuida por PhysioNet, destinada a la futura clasificación de ritmos cardíacos sobre registros continuos;
3. las capturas experimentales generadas por el dispositivo físico.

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
- ser ampliable para futuros lotes de muestras.

## Frecuencia objetivo, frecuencia efectiva y transmisión

Deben distinguirse tres conceptos diferentes.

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

### Frecuencia efectiva de adquisición

La frecuencia efectiva es la realmente observada durante una captura.

Puede ser inferior a la frecuencia objetivo debido a tareas concurrentes del firmware, entre ellas:

- WiFi;
- MQTT/TLS;
- actualización de pantalla;
- operaciones del bucle principal.

Por ello, el campo `acquisition_sampling_rate_hz` documenta la **configuración objetivo del firmware**, no una medición directa de la frecuencia efectiva alcanzada.

La frecuencia efectiva debe calcularse posteriormente a partir de los datos de adquisición cuando se necesite caracterizar una sesión.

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
| Publicación MQTT | `PUBLISH_INTERVAL_MS` | 100 ms | ~10 mensajes/s | Frecuencia de envío de mensajes |
| Serial Plotter | `SERIAL_PLOTTER_INTERVAL_MS` | 40 ms | ~25 valores/s | Visualización local |
| OLED | `DISPLAY_UPDATE_INTERVAL_MS` | 250 ms | ~4 actualizaciones/s | Estado local |
| Logs de estado | `STATUS_INTERVAL_MS` | 60000 ms | 1/min | Información periódica |

## Formato actual de muestra individual

Antes de la corrección prevista en la Issue #84, el dispositivo publica una muestra individual por mensaje MQTT.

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
| `publish_interval_ms` | integer | `100` | Intervalo nominal entre publicaciones MQTT |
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

El firmware conserva información de la última muestra adquirida:

```cpp
unsigned long lastEcgSampleIndex = 0;
unsigned long lastEcgTimeMs = 0;
int lastEcgValue = 0;
```

Por ello, los campos:

```text
sample_index
time_ms
value
```

corresponden a la muestra adquirida que se selecciona para la publicación MQTT.

`sample_index` permite:

- ordenar muestras;
- detectar saltos;
- estudiar pérdidas;
- comprobar continuidad.

`time_ms` proporciona una referencia temporal relativa a la ejecución del dispositivo.

No debe confundirse con una marca temporal clínica absoluta.

## Limitación actual: pérdida de muestras

La implementación actual adquiere a una frecuencia objetivo mayor que la frecuencia de publicación.

Entre dos publicaciones MQTT pueden adquirirse varias muestras.

Sin embargo, el firmware actual conserva para el envío únicamente la muestra más reciente.

Por tanto:

```text
adquirir una muestra ≠ transmitir esa muestra
```

y:

```text
200 Hz objetivo de adquisición ≠ 200 muestras/s retenidas por MQTT
```

Las muestras intermedias se pierden en el flujo transmitido.

Esta limitación es precisamente el objeto de la Issue #84.

Hasta que dicha issue se implemente y valide, el formato de muestra individual descrito en este documento representa el comportamiento actual.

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
- cálculo posterior de frecuencia efectiva;
- validación de la integración.

Los valores se conservan como ADC crudo y no como milivoltios clínicamente calibrados.

## Relación con el backend

El backend Node.js recibe actualmente los mensajes MQTT y normaliza las muestras para su uso por los componentes posteriores.

También gestiona capturas locales y comunica los datos al frontend mediante WebSocket.

Por tanto, el backend ya forma parte de la arquitectura implementada y no debe describirse como componente futuro.

## Relación con el frontend

El frontend React/Vite dispone actualmente de:

- visualización en modo `Directo`;
- reproducción mediante `Replay CSV`;
- panel de telemetría;
- representación de la señal;
- lógica experimental asociada a picos compatibles con complejos R, intervalos R-R y estimación aproximada de pulso.

La visualización en directo recibe únicamente las muestras que han llegado al backend.

Por tanto, con la implementación actual previa a la Issue #84, el navegador no recibe todas las muestras adquiridas internamente por el dispositivo.

## Relación con Machine Learning

Las muestras propias no son equivalentes a los datos utilizados para entrenamiento supervisado.

### Kaggle

El dataset de Kaggle contiene latidos ECG ya segmentados y etiquetados.

Los modelos entrenados sobre esos datos requieren una representación compatible antes de poder aplicarse a señal propia continua.

### MIT-BIH original

La línea de clasificación de ritmos utilizará registros continuos anotados de la MIT-BIH Arrhythmia Database original.

Esta línea tendrá su propio protocolo y particionado.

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

## Evolución prevista en la Issue #84

La Issue #84 modificará el mecanismo de transmisión para evitar la pérdida de las muestras adquiridas entre publicaciones.

La solución prevista se basa en:

- almacenar temporalmente las muestras adquiridas;
- agrupar varias muestras en cada publicación MQTT;
- mantener el orden mediante índices y tiempos;
- permitir que backend y frontend procesen el lote completo.

El formato exacto debe documentarse **después de implementar y validar** la solución.

Por tanto, el siguiente ejemplo es únicamente conceptual y no representa todavía el contrato vigente:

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

No debe asumirse todavía:

- el nombre definitivo del topic de lotes;
- los nombres finales de todos los campos;
- el número máximo de muestras por lote;
- el mecanismo final de buffering.

Estas decisiones pertenecen a la implementación y validación de la Issue #84.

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
- `acquisition_sampling_rate_hz` representa el objetivo programado y no la frecuencia efectiva medida;
- la publicación individual actual pierde muestras intermedias;
- `lead` permanece como `unknown`;
- la señal se expresa como ADC crudo, no en milivoltios calibrados;
- no incluye una métrica validada de calidad de señal;
- no representa todavía lotes de muestras;
- no incluye compresión;
- no aporta ground truth clínico;
- el sistema no tiene finalidad diagnóstica.

## Decisión técnica vigente

Antes de resolver la Issue #84, el estado vigente es:

```text
Adquisición objetivo:
SAMPLE_INTERVAL_MS = 5 ms
→ 200 Hz programados

Publicación:
PUBLISH_INTERVAL_MS = 100 ms
→ ~10 mensajes/s

Serial Plotter:
SERIAL_PLOTTER_INTERVAL_MS = 40 ms
→ ~25 valores/s

Formato MQTT:
una muestra individual por publicación

Limitación:
se transmite únicamente la última muestra disponible
```

Estas magnitudes deben mantenerse separadas en toda la documentación y en la memoria del TFG.

## Conclusión

El formato actual permite identificar y transmitir muestras ECG experimentales desde el dispositivo hacia la plataforma mediante MQTT sobre TLS.

Cada mensaje conserva información de dispositivo, sesión, sujeto pseudónimo, fuente, derivación no confirmada, índice, tiempo relativo, frecuencia objetivo de adquisición, intervalo de publicación y valor ADC.

La configuración actual utiliza una frecuencia objetivo de 200 Hz y un intervalo de publicación de aproximadamente 100 ms, pero estos valores no implican que se transmitan 200 muestras por segundo.

La pérdida de muestras intermedias es una limitación conocida que se resolverá en la Issue #84. Hasta entonces, este documento describe explícitamente el comportamiento real del sistema previo a dicha corrección.