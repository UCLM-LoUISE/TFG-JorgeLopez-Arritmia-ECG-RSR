# Dispositivo ECG

## Objetivo del documento

Este documento describe el hardware utilizado para la adquisición experimental de señales ECG dentro del TFG, su relación con el firmware desarrollado y las limitaciones técnicas que deben tenerse en cuenta al interpretar las capturas obtenidas.

El dispositivo forma parte de la línea de integración tecnológica del proyecto. Su finalidad es validar la cadena de adquisición, transmisión, almacenamiento y visualización, y servir como base para la futura integración e inferencia experimental sobre señal propia, cuando exista un perfil de entrada compatible y justificado. No constituye un dispositivo médico ni un sistema clínicamente validado.

Actualización de alcance tras la tutoría del **06/10/2026**: las capturas propias deben tener presencia en IA, además de la integración. Directo representa adquisición real; Replay tendrá como fuentes principales capturas propias y registros reales de MIT-BIH. El sintético será un recurso de desarrollo/experimentación y entrenamiento o augmentación si se justifica; Replay sintético es opcional. El filtro visual OFF/ON, FC y zonas visuales, y localización de episodios son objetivos futuros con decisiones experimentales pendientes. Véanse las [decisiones post-tutoría](../architecture/decisiones_post_tutoria_2026-10-06.md) y el [plan revisado de Sprint 08](../sprint/planSprint08_post_tutoria.md).

## Contexto dentro del TFG

El TFG distingue cuatro orígenes o recursos de datos, con funciones diferentes:

- el `ECG Heartbeat Categorization Dataset` de Kaggle, derivado de MIT-BIH, utilizado para la clasificación de latidos individuales y congelado en #85;
- la MIT-BIH Arrhythmia Database original distribuida por PhysioNet, destinada a la futura detección y clasificación de ritmos cardíacos sobre registros continuos;
- las capturas experimentales obtenidas mediante el dispositivo físico descrito en este documento;
- el ECG sintético que se generará para el proyecto, con método y usos por justificar.

Las capturas propias se mantienen separadas de los datasets públicos en:

```text
ml/data/real/
```

No disponen de etiquetas clínicas de referencia y, por tanto, no se utilizan como conjunto principal de entrenamiento supervisado ni para calcular métricas clínicas como accuracy o F1 frente a un diagnóstico real.

## Descripción general del dispositivo

El prototipo de adquisición ECG está compuesto por:

- un módulo de adquisición `ECG-SENSOR`;
- un microcontrolador compatible con ESP8266/Wemos D1;
- una pantalla OLED integrada;
- alimentación y programación mediante USB;
- un cable de tres electrodos identificados como `R`, `L` y `F`;
- firmware desarrollado con PlatformIO y framework Arduino.

La arquitectura física puede resumirse así:

```text
Electrodos R / L / F
        ↓
ECG-SENSOR
        ↓
Salida analógica única
        ↓
Pin A0 del ESP8266/Wemos D1
        ↓
Firmware
        ↓
WiFi
        ↓
MQTT sobre TLS
```

El aspecto fundamental de esta arquitectura es que el sistema utiliza **tres electrodos físicos**, pero el microcontrolador recibe **una única salida analógica** procedente del módulo ECG.

Por tanto, el prototipo dispone de **un único canal de adquisición analógica**.

## Componentes principales

### ECG-SENSOR

El `ECG-SENSOR` recibe la señal procedente de los electrodos y proporciona una salida analógica que se adquiere mediante el pin `A0`.

En la documentación actual el módulo se trata como un front-end o sensor ECG de salida analógica.

No se asume que dicha salida corresponda clínicamente a una derivación concreta como `Lead I`, `Lead II` o `Lead III`, porque esa correspondencia depende de:

- la arquitectura interna del módulo;
- la forma en que combina los electrodos;
- la colocación física utilizada;
- la documentación técnica específica del sensor.

Mientras no se disponga de evidencia suficiente para confirmarlo, la derivación se mantiene como:

```text
lead = unknown
```

### Microcontrolador ESP8266/Wemos D1

El dispositivo utiliza una placa compatible con ESP8266/Wemos D1.

El proyecto de firmware se encuentra en:

```text
firmware/ecg-device/
```

La configuración PlatformIO utiliza:

```ini
platform = espressif8266
board = d1_mini
framework = arduino
```

El ESP8266 se encarga actualmente de:

- adquirir la señal analógica desde `A0`;
- mantener el índice y tiempo de adquisición;
- conectarse a una red WiFi;
- sincronizar la hora mediante NTP;
- establecer comunicación MQTT sobre TLS;
- publicar muestras ECG;
- actualizar la información básica mostrada en la pantalla OLED.

### Pantalla OLED

La pantalla conserva los avisos de arranque y conexión. Su refresco periódico de estado está desactivado por defecto en #84 para reducir pausas de adquisición; puede habilitarse para diagnóstico durante las pruebas.

Entre los datos disponibles en ese modo de diagnóstico se encuentran:

- estado WiFi;
- estado TLS;
- estado MQTT;
- valor instantáneo leído desde `A0`;
- estado de publicación;
- dirección IP local.

Su finalidad es facilitar la validación técnica del prototipo y no mostrar información diagnóstica.

### Alimentación y programación

El dispositivo se alimenta mediante USB.

La conexión USB también permite:

- cargar el firmware;
- utilizar el monitor serie;
- depurar el funcionamiento durante las pruebas.

### Cable de electrodos R/L/F

El dispositivo dispone de tres electrodos identificados como:

```text
R
L
F
```

Estos identificadores corresponden a **electrodos físicos** y no a canales de señal ni a clases del modelo.

En nomenclatura convencional de electrodos de miembros pueden asociarse de forma orientativa a:

```text
R = Right
L = Left
F = Foot
```

Sin embargo, esta nomenclatura por sí sola **no permite afirmar qué derivación está entregando el módulo ECG en su salida analógica**.

## Diferencia entre electrodos, derivaciones, canales y clases

Es importante distinguir los siguientes conceptos:

| Concepto | Significado | Ejemplo en el proyecto |
|---|---|---|
| Electrodo | Punto físico de contacto con el cuerpo | `R`, `L`, `F` |
| Derivación ECG | Diferencia de potencial definida entre puntos de medida | `Lead I`, `Lead II`, `Lead III` |
| Canal de adquisición | Señal independiente adquirida por el sistema | Un único canal analógico en `A0` |
| Clase del modelo | Categoría que predice un clasificador | `N/S/V/F/Q` en latidos (#85). `N/AFIB` como punto de partida en ritmos, con posibles clases adicionales pendientes de auditoría. |

Por tanto:

```text
3 electrodos ≠ 3 derivaciones adquiridas
```

y también:

```text
3 electrodos ≠ 3 canales de adquisición
```

En el estado actual del prototipo:

```text
Electrodos físicos: 3
Canales analógicos adquiridos: 1
Derivación clínica confirmada: no
lead: unknown
```

## Lectura analógica desde A0

La adquisición se realiza en:

```text
firmware/ecg-device/src/main.cpp
```

mediante:

```cpp
analogRead(A0)
```

Los valores brutos del ADC se encuentran en el rango esperado del ESP8266:

```text
0 - 1023
```

Las pruebas realizadas han confirmado que la lectura de `A0` varía con el tiempo y no permanece permanentemente saturada en los extremos del conversor.

Esta comprobación valida técnicamente la lectura analógica, pero no demuestra por sí sola calidad clínica de la señal.

## Frecuencia de adquisición

Durante las primeras pruebas del Sprint 2 se utilizó una configuración aproximada de:

```text
100 Hz
```

correspondiente a una lectura cada 10 ms.

La configuración actual del firmware utiliza como objetivo programado:

```text
200 Hz
```

mediante un intervalo nominal de adquisición de aproximadamente:

```text
5 ms
```

Esta cifra debe describirse como **frecuencia objetivo o programada**, no como frecuencia garantizada.

La cadencia de lecturas registradas puede ser inferior al objetivo debido al tiempo empleado por otras tareas del firmware, como:

- comunicación WiFi;
- MQTT/TLS;
- actualización de pantalla cuando se habilita el refresco de diagnóstico;
- gestión del bucle principal.

Por ello, en el proyecto se distinguen siempre:

1. frecuencia objetivo de adquisición;
2. cadencia de lecturas registradas o de muestras recibidas, indicando el flujo medido;
3. frecuencia de publicación MQTT, que cuenta lotes.

Estas cadencias no certifican la frecuencia física exacta de conversión ADC. Las marcas preceden a `analogRead(A0)` y el core puede devolver un valor cacheado aproximadamente durante 5 ms, como explica el [contrato de muestras](../architecture/formato_muestras_ecg.md#cadencia-de-muestras-recibidas-u-observadas).

## Publicación MQTT y conservación de lecturas

El firmware publica información mediante MQTT sobre TLS.

El intervalo nominal de publicación se encuentra actualmente alrededor de:

```text
100 ms
```

equivalente a un objetivo de unas 10 publicaciones por segundo, que puede reducirse por las operaciones síncronas.

Antes de #84 se publicaba solo la última lectura disponible, sobrescribiendo muestras ya adquiridas. El firmware actual conserva hasta 4096 lecturas en una FIFO compacta y publica hasta 32 por lote `ecg_batch`. En condiciones ordinarias el intervalo es de 100 ms. Durante el vaciado de la cola puede reducirse a 50 ms según el [planificador de publicación](../architecture/formato_muestras_ecg.md#memoria-y-tamaño-máximo). Las sesiones citadas a continuación se adquirieron con la FIFO histórica.

El overflow rechaza lecturas nuevas y aumenta `dropped_samples`. Las pendientes solo se retiran tras el éxito local de `PubSubClient::publish()`; con QoS 0 esto no significa ACK del broker. La FIFO no reconstruye periodos en los que no se ejecutó `analogRead()`.

La cadencia de muestras recibidas y la continuidad están medidas en capturas físicas. `session_015` verifica FIFO512 y segmentos continuos, pero también 1871 descartes ante bloqueos acumulados; véase el [ensayo y sus límites](../architecture/issue_84_tolerancia_latencia.md#resultado-físico-session_015). El [contrato de muestras](../architecture/formato_muestras_ecg.md) describe el lote, los contadores y la compatibilidad con el formato individual histórico.

## Comunicación implementada

La cadena de comunicación actualmente implementada es:

```text
Electrodos
    ↓
ECG-SENSOR
    ↓
A0
    ↓
ESP8266/Wemos D1
    ↓
WiFi
    ↓
MQTT sobre TLS
    ↓
Mosquitto
```

La comunicación utiliza:

- conexión WiFi;
- sincronización NTP;
- MQTT sobre TLS;
- autenticación mediante usuario y contraseña;
- validación del broker mediante fingerprint;
- identificadores pseudónimos de dispositivo, sujeto y sesión.

La arquitectura completa de integración con la plataforma se documenta de forma independiente en `docs/architecture/`.

## Formato conceptual de las muestras

Las muestras publicadas incluyen metadatos que permiten conservar trazabilidad, entre ellos:

```text
device_id
session_id
subject_id
protocol
source
lead
sample_index
time_ms
acquisition_sampling_rate_hz
publish_interval_ms
value
```

En el estado actual:

```text
source = A0
lead = unknown
```

El campo `acquisition_sampling_rate_hz` representa la frecuencia objetivo configurada en firmware, no una medición de cadencia ni de conversión ADC.

## Relación con derivaciones ECG

Con tres electrodos de miembros es posible definir teóricamente relaciones como:

```text
Lead I   = L - R
Lead II  = F - R
Lead III = F - L
```

Sin embargo, estas expresiones describen derivaciones electrocardiográficas teóricas y **no implican que el prototipo esté adquiriendo simultáneamente esas tres derivaciones**.

El microcontrolador recibe una única salida analógica del `ECG-SENSOR`.

Por este motivo, mientras no se confirme mediante documentación técnica del módulo y configuración física del montaje qué combinación representa dicha salida, la señal se documenta exclusivamente como:

```text
Señal ECG experimental adquirida mediante A0
lead = unknown
```

No se establece equivalencia directa entre esta señal y los canales de la MIT-BIH Arrhythmia Database original.

## Integración con la plataforma web

El dispositivo ya forma parte de una cadena funcional de integración:

```text
ecg-device
    ↓
MQTT/TLS
    ↓
backend Node.js
    ↓
WebSocket
    ↓
frontend React/Vite
```

Esta arquitectura permite:

- visualizar señal recibida en directo;
- guardar capturas experimentales;
- reproducir sesiones almacenadas;
- consultar telemetría del dispositivo;
- realizar análisis técnicos preliminares sobre la señal.

La plataforma mantiene un carácter experimental y no diagnóstico.

## Papel de las capturas propias en Machine Learning

Las capturas obtenidas con el dispositivo no se consideran equivalentes a:

- los latidos segmentados del dataset de Kaggle;
- los registros continuos anotados de la MIT-BIH Arrhythmia Database original.

Actualmente no disponen de ground truth clínico.

El papel técnico ya previsto incluye:

- validar técnicamente el funcionamiento del hardware;
- verificar adquisición y transmisión;
- comprobar almacenamiento y reproducción;
- aplicar posteriormente inferencia con modelos seleccionados;
- estudiar latencia y estabilidad;
- comprobar la integración extremo a extremo;
- visualizar predicciones de forma experimental.

Tras la tutoría del 06/10/2026 se estudiará además su papel científico en comparación de dominio, evaluación técnica e inferencia, y si resulta defendible alguna adaptación o uso en entrenamiento. Se requieren perfiles explícitos de canal, unidades, tiempos, discontinuidades y preparación: MIT-BIH MLII/mV a 360 Hz no equivale a A0/ADC con cadencia observada variable. No se concatenarán directamente las fuentes ni se etiquetarán las capturas como normales por ausencia de anotación.

No se utilizarán para afirmar rendimiento clínico supervisado mientras no exista una referencia válida.

## Limitaciones actuales

Las principales limitaciones del prototipo son:

- un único canal analógico de adquisición;
- derivación ECG concreta no confirmada;
- señal sin validación clínica;
- ausencia de etiquetas clínicas en las capturas propias;
- cadencia de muestras recibidas inferior o variable respecto a la frecuencia objetivo;
- posibles huecos de adquisición, overflow de FIFO y pérdidas de entrega QoS 0; tolerancia a bloqueos prolongados y reconexiones pendiente de ampliar;
- dependencia de la calidad de contacto y colocación de los electrodos;
- sensibilidad a movimiento, ruido y artefactos;
- ausencia de calibración clínica del sistema.

Estas limitaciones delimitan el alcance experimental del dispositivo, pero no impiden utilizarlo para validar la arquitectura tecnológica del TFG.

## Trabajo posterior

Las tareas posteriores relacionadas con el dispositivo incluyen:

- caracterizar la conservación de lecturas ante bloqueos acumulados y reconexiones;
- medir de forma reproducible la cadencia de lecturas registradas y de muestras recibidas por separado;
- validar la continuidad temporal de las capturas;
- justificar el filtro visual requerido para OFF/ON, conservando RAW y separándolo de la receta científica del modelo;
- estudiar FC y zonas visuales sin fijar una fórmula de FC máxima ni atribuir exactitud clínica al estimador;
- integrar modelos seleccionados con la plataforma;
- aplicar inferencia sobre señal propia;
- medir latencia, estabilidad y comportamiento extremo a extremo;
- mantener documentadas las limitaciones respecto a cualquier interpretación clínica.

La identificación de una derivación concreta solo deberá modificarse si existe evidencia técnica suficiente para justificarla.

## Conclusión

El dispositivo ECG constituye la plataforma física experimental del TFG para adquirir señal propia e integrarla con el sistema software desarrollado.

El montaje utiliza **tres electrodos físicos**, pero la adquisición se realiza mediante **una única salida analógica conectada a `A0`**. Por ello, no debe describirse como un sistema que adquiere tres derivaciones simultáneamente.

La derivación concreta permanece sin confirmar y se identifica como `unknown`.

El prototipo ya permite adquisición, conectividad WiFi, comunicación MQTT sobre TLS y conexión con la plataforma web. Su utilización dentro del TFG es técnica y experimental, sin finalidad diagnóstica ni validación clínica.
