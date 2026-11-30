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

## Dirección confirmada tras la tutoría del 06/10/2026

El firmware mantiene adquisición A0/ADC y transmisión RAW como base de Directo y de capturas reproducibles. Replay tendrá **dos fuentes principales**: capturas propias y registros ECG reales anotados de MIT-BIH. El ECG sintético es un recurso requerido de desarrollo y experimentación, con usos en entrenamiento/augmentación/pruebas por justificar y Replay opcional.

La web deberá permitir filtro OFF/ON preservando RAW y la receta científica del modelo, FC estimada y zonas visuales de 50–100 % de una FC máxima todavía por justificar. HF > 200 lpm y LF < 25 lpm expresan extremos de FC, independientes de las zonas; FN sigue pendiente. Estas funciones y la localización de episodios permanecen pendientes y no establecen cambios de firmware ni ubicación de cómputo.

Las capturas propias tendrán presencia en IA mediante compatibilidad de dominio, evaluación técnica o inferencia experimental; entrenamiento/adaptación requiere justificación y no permite inventar etiquetas clínicas. La FIFO de 512 lecturas es la referencia histórica para comparar cambios de adquisición. Véanse las [decisiones post-tutoría](../../docs/architecture/decisiones_post_tutoria_2026-10-06.md) y el [plan revisado de Sprint 08](../../docs/sprint/planSprint08_post_tutoria.md).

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

Antes de #84, el firmware adquiría varias muestras entre publicaciones, pero transmitía únicamente la muestra más reciente disponible.

Por tanto:

```text
200 Hz objetivo de adquisición ≠ 200 muestras/s transmitidas
```

El firmware publica lotes de hasta 32 lecturas en orden. Tras un envío aceptado, mide la espera desde el inicio de ese envío. Espera 100 ms en condiciones ordinarias y puede enviar a partir de los 50 ms cuando quedan al menos 64 lecturas pendientes. Tras un fallo, espera 100 ms desde que terminó el intento antes de reintentar. Cada vuelta del bucle atiende la adquisición y MQTT antes de enviar como máximo un lote.

La FIFO compacta conserva hasta 4096 lecturas en 6144 bytes de almacenamiento de muestras. A 200 lecturas/s y partiendo de una cola vacía, equivale a un máximo nominal de 20,48 s. Las variaciones de cadencia y las discontinuidades pueden reducir ese margen. Si falta espacio, la FIFO conserva las lecturas pendientes y contabiliza la nueva como descartada. Cada lote transporta el índice, el tiempo y el valor ADC originales. [Contrato de muestras y límites de memoria](../../docs/architecture/formato_muestras_ecg.md#memoria-y-tamaño-máximo)

**Prueba en placa del 23 de noviembre de 2026.** Con la FIFO de 512 lecturas se perdieron 1422 muestras a las 17:07 y otras 1360 a las 17:17 (hora de Madrid). En ambos casos, los saltos de índice recibidos por MQTT y WebSocket coincidieron con los descartes de la placa. Los dos episodios observados con el firmware de 4096 produjeron los siguientes resultados.

| Hora | Máxima pausa entre entregas | Máxima antigüedad de una muestra pendiente | Lecturas descartadas | Índices ausentes en MQTT y WebSocket |
| --- | ---: | ---: | ---: | ---: |
| 17:37 | 4,61 s | 9,85 s | 0 | 0 |
| 17:47 | 7,80 s | 8,93 s | 0 | 0 |

Desde el primer lote del nuevo arranque a las 17:31:07 hasta el cierre a las 17:50:47, la sonda WebSocket recibió 223 242 lecturas en 11 555 lotes, con índices consecutivos y cero descartes declarados. A las 17:37 la cola llegó a almacenar 1939 lecturas. En ambos episodios el intervalo máximo entre lecturas consecutivas fue de 14 ms durante el corte y el drenaje. Después la cola volvió a 19 muestras pendientes y la más antigua llevaba 92 ms. Durante el segundo episodio también aumentaron los reintentos de transmisión Wi-Fi del portátil. Son contadores de toda su interfaz y por sí solos no identifican el origen de la pausa.

**Recuperación del directo.** A las 19:04, con la cadencia fija de 100 ms, MQTT y WebSocket registraron dos pausas de 4,45 y 4,52 s. La cola llegó a 1885 muestras, con 9,75 s de antigüedad, y ambos canales volvieron a recibir índices consecutivos. Para comparar los planificadores se usaron las duraciones de envío observadas en esa ráfaga en una prueba nativa con adquisición simulada a 200 Hz. Desde que terminó el último bloqueo hasta quedar como máximo 20 pendientes transcurrieron 16,03 s con el intervalo fijo y 4,56 s con el drenaje acelerado. La prueba comprueba el orden, los tiempos y los valores de las muestras. La duración del silencio inicial depende de la disponibilidad del enlace.

En la misma red de 2,4 GHz de un punto de acceso Samsung A54 se midieron interrupciones espontáneas antes y después de cambiar el planificador de la placa. Se excluyó el reinicio por USB entre versiones. Se midió la recuperación en el receptor desde el final de la última pausa de al menos 1 s hasta recibir un lote con como máximo 20 lecturas pendientes y una antigüedad de la primera lectura de como máximo 150 ms. Para esos lotes se comprobó también que el extremo recibido había recuperado su desfase habitual con respecto al reloj del dispositivo, con un margen de 150 ms.

| Hora local | Cadencia durante el vaciado | Pausa máxima entre entregas | Máximo de lecturas pendientes | Recuperación | Índices ausentes / nuevos descartes |
| --- | --- | ---: | ---: | ---: | ---: |
| 19:14 | Fija | 4,52 s | 1537 | 11,02 s | 0 / 0 |
| 19:20 | Adaptativa | 4,55 s | 1753 | 4,64 s | 0 / 0 |
| 19:30 | Adaptativa | 4,39 s | 1553 | 3,63 s | 0 / 0 |

Entre las 19:18:55 y las 19:38:02, tras la carga de la versión adaptativa, la sonda WebSocket recibió 218 577 lecturas con índices consecutivos de 0 a 218 576. El contador de descartes de la placa se mantuvo en cero.

Los cortes tuvieron distinta duración y generaron volúmenes de cola diferentes. Desde el momento en que la cola volvió a bajar de 1000 lecturas, la recuperación restante fue de 7,09 s con el planificador fijo y de 2,41 y 2,33 s con el adaptativo. La mediana entre preparaciones de lotes completos con al menos 64 lecturas pendientes pasó de 100 a 50 ms. Los intervalos máximos entre lecturas consecutivas durante las tres ráfagas fueron de 15, 13 y 17 ms, respectivamente.

Las ráfagas principales de las 19:20 y 19:30 comenzaron con 600,018 s de diferencia. En ambas, las sondas locales al móvil y al ESP8266 también registraron más latencia. Durante la segunda, las 11 sondas a cada destino obtuvieron respuesta, con máximos de 176 ms al móvil y 629 ms a la placa. La interfaz Wi-Fi del portátil registró 104 reintentos y cuatro fallos de transmisión durante los segundos interiores de la ráfaga. Los contadores corresponden al conjunto de la interfaz. Esta medición identifica una degradación del enlace local y deja abierta su causa concreta.

**Cómo comprobar otra interrupción.** Confirmar `queue_capacity` en el lote. Dentro de un mismo arranque, comparar el incremento de `dropped_samples` con los saltos de `sample_index` una vez drenada la cola. Revisar también `time_ms` entre índices consecutivos para detectar periodos en los que la placa no llegó a leer el ADC. En los arranques de las 17:31 y las 19:18 se observaron 886 ms entre dos lecturas consecutivas. La cola solo puede conservar las lecturas que el dispositivo ya realizó. El campo `oldest_sample_age_ms` permite seguir cuánto retraso acumula la señal antes del envío.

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

`SERIAL_PLOTTER_MODE` y `DEBUG_SERIAL_LOGS` están desactivados por defecto para quitar trabajo serie de la ruta de adquisición. La primera opción permite recuperar la salida numérica de diagnóstico; los logs ya no se activan automáticamente al desactivar el plotter.

## Gestión de logs y estado

El estado general del dispositivo se registra periódicamente mediante:

```cpp
STATUS_INTERVAL_MS = 60000
```

La adquisición de señal se mantiene separada de los logs.

Esto permite que la salida numérica continúe siendo utilizable para visualización local.

## Temporización y reconexión

Los reintentos están espaciados, pero `connect()` y `publish()` de MQTT/TLS son síncronos. `setSocketTimeout(2)` no limita a 2 s todo el handshake o cada escritura TLS. No se garantiza adquisición mientras una llamada bloquea.

La adquisición se comprueba en el loop y mediante una tarea recurrente del core durante las cesiones de CPU de red. Ambas comparten el control de vencimiento de 5 ms y de reentrada. Se toma `millis()` inmediatamente antes de `analogRead`, una lectura como máximo por comprobación, sin catch-up ni marcas temporales ficticias. La [documentación del core ESP8266](https://arduino-esp8266.readthedocs.io/en/latest/reference.html#analog-input) advierte de cache del ADC de al menos 5 ms con WiFi: 200 Hz es un objetivo en ese límite, no prueba de 200 conversiones físicas independientes/s. [BearSSL](https://arduino-esp8266.readthedocs.io/en/latest/esp8266wifi/bearssl-client-secure-class.html#cpu-requirements) también documenta el coste de CPU de TLS.

Comportamiento esperado:

```text
Mosquitto disponible:
    Serial Plotter -> opcional
    MQTT           -> publicación JSON agrupada
    OLED           -> WiFi:OK, MQTT:OK, TLS:OK, PUB:OK

Mosquitto no disponible:
    Serial Plotter -> opcional; los bloqueos de red producen huecos
    MQTT           -> sin publicación
    OLED           -> WiFi:OK, MQTT:ERR, TLS:OK, PUB:--
```

Entre reintentos puede continuar la adquisición local. Una desconexión larga desborda la FIFO; no hay almacenamiento duradero en el dispositivo.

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

La actualización periódica está desactivada (`LIVE_DISPLAY_ENABLED = false`) para evitar transferir toda la pantalla por I2C durante adquisición. Permanecen los mensajes de arranque/conexión. Si se activa para diagnóstico, se actualiza cada 1000 ms y debe medirse su efecto sobre los huecos; la pantalla por defecto no es telemetría continua.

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

Si cambian la IP o el certificado, debe recompilarse y subirse el firmware.
El arranque conjunto `./scripts/iniciar_ecg.sh`, desde la raíz del repositorio,
ofrece hacerlo automáticamente por USB antes de iniciar la web. Primero pide
confirmar que el prototipo y los electrodos están desconectados del sujeto.
Sin dispositivo o si se omite la carga, continúa con la web para usar Replay.
Consulta las opciones en el [README principal](../../README.md#configurar-directo-y-tls).

Para realizar la carga manualmente, con el prototipo y los electrodos desconectados
del sujeto:

```bash
cd firmware/ecg-device
pio run
pio run --target upload
```

## Formato histórico compatible del mensaje MQTT

Antes de #84, el firmware publicaba una muestra individual en:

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

El firmware actual publica `type: "ecg_batch"` con `samples: [{sample_index, time_ms, value}, ...]` y metadatos comunes. Los IDs y cotas residen en `lib/EcgCore/src/EcgCore.h`.

## Conservación de lecturas y límites

El firmware mantiene internamente la información de la última muestra adquirida:

```cpp
unsigned long lastEcgSampleIndex = 0;
unsigned long lastEcgTimeMs = 0;
int lastEcgValue = 0;
```

Estas variables sirven para diagnóstico; cada lectura se copia además a la FIFO con índice y tiempo. Sólo se retira un lote después de éxito local de `publish()`. QoS 0 no da ACK del broker ni confirma recepción extremo a extremo.

Se distinguen:

- Pérdida A: lecturas realizadas y no conservadas por el transporte. La sobrescritura se elimina; overflow queda contabilizado y QoS 0 sigue sin garantía de entrega.
- Pérdida B: `analogRead()` no ejecutado durante un intervalo ocupado. La FIFO no lo reconstruye; aparece como hueco temporal.
- RAW-A0: lecturas realizadas, sujetas al posible cache del core. RAW-MQTT: subconjunto recibido; nunca se denomina RAW completo sin evidencia.

El lote incluye `dropped_samples`, `max_sample_gap_ms` y `max_publish_duration_ms`. Los tres se acumulan desde arranque; la duración de la publicación actual sólo puede verse en lotes posteriores. Para un tramo estable debe observarse el incremento del contador y analizar su propio CSV, sin exigir `dropped_samples == 0` desde arranque.

Además, `last_publish_duration_ms` informa de la duración del intento anterior (serialización y publicación, también si falló), para relacionarla con los intervalos entre lotes cuando no haya reconexiones/backlog. Un máximo desde arranque no permite hacer esa comparación por evento.

## Pruebas de conservación sin hardware

Desde la raíz del repositorio, con compilador C++ del sistema:

```bash
g++ -std=c++11 -Wall -Wextra -Werror -pedantic \
  -I firmware/ecg-device/lib/EcgCore/src \
  firmware/ecg-device/test/test_ecg_core.cpp -o /tmp/test_ecg_core
/tmp/test_ecg_core
```

Comprueba orden, overflow, wrap del índice/tiempo, JSON de extremos, límites de buffer, truncado y conservación tras fallo local. Incluye esperas simuladas con oportunidades de adquisición para evaluar la capacidad y el drenaje de la FIFO; no reproduce el funcionamiento físico de WiFi/TLS ni añade entornos PlatformIO.

## Primera validación física: session_010

La captura de 46,715 s del dispositivo conserva 4414 muestras en 211 lotes; frecuencia efectiva 94,466 Hz frente al objetivo de 200. Índices 4245–8658 consecutivos, CSV idéntico al RAW y `dropped_samples` constante en 324: no se observan nuevos descartes de la FIFO en ese tramo.

Sin embargo, hay 210 huecos >20 ms, todos entre lotes; 187 >50 ms y 162 >100 ms. El máximo de la captura es 237 ms. Dentro de los lotes, dt mediano/p95/p99 = 5 ms; entre lotes, mediana 106 ms y media 122,319 ms. Ningún segmento continuo supera 100 ms. El visor representa estos huecos reales y correctamente deja el pulso sin estimación. ADC observado 412–594, sin saturación; esto no valida calidad ECG.

El código instalado de BearSSL 3.1.2 usa salida de 512 bytes y hace `flush()` con espera de ACK TCP por fragmento. Los paquetes MQTT de esta captura ocupan 1281–1381 bytes: tres fragmentos. Esto identifica trabajo síncrono evitable; la captura no distingue por sí sola retraso de ACK, latencia WiFi y coste criptográfico.

Se ajusta exclusivamente la capacidad de salida TLS a 4096 bytes (recepción intacta en 16384), suficiente para el peor lote. El motor redondea a potencias de dos: 2432 permitiría sólo 2048. Este cambio añade 3584 bytes de heap TLS y reduce la fragmentación de aplicación, pero **no elimina la espera TCP ni garantiza 200 Hz**. Se añade `last_publish_duration_ms` para medir el próximo ensayo. No se cambian cadencias, CPU, ahorro WiFi, filtros ni umbral de huecos.

## Segunda validación física: session_011

Con TX TLS ampliado se reciben 9044 muestras en 432 lotes, con 80,138 s entre primera y última muestra: **112,843 Hz efectivos**. El CSV reproduce exactamente índices, tiempos y valores del RAW. Los índices son consecutivos y `dropped_samples` permanece en 340. La duración de captura de la web (86,4 s) incluye tiempo fuera de ese intervalo de muestras.

Persisten 431 huecos >20 ms, todos entre lotes; 344 >50 ms y 291 >100 ms, máximo 148 ms. El tramo continuo más largo sigue siendo de 100 ms. La mediana de `last_publish_duration_ms` es 104 ms; al restarla del hueco inmediatamente anterior al lote que la informa, la mediana de la diferencia es 0 ms. Esto confirma que ampliar TX no basta: el loop no atendía A0 durante la espera del envío.

### Corrección tras session_011: adquisición durante las cesiones de CPU

Se registra una única `schedule_recurrent_function_us` a 5000 µs. El core la atiende en contexto CONT (usuario), también al volver de `yield`, sin ISR ni temporizador que lea ADC en interrupción. `ClientContext::wait_until_acked()` cede CPU durante su espera; la tarea puede adquirir y añadir lecturas a la FIFO mientras `publish()` sigue pendiente. Fuentes del core 3.1.2: [Schedule.h](https://github.com/esp8266/Arduino/blob/3.1.2/cores/esp8266/Schedule.h), [ClientContext.h](https://github.com/esp8266/Arduino/blob/3.1.2/libraries/ESP8266WiFi/src/include/ClientContext.h).

La tarea sólo comprueba el tiempo, lee A0 y registra en la FIFO estática: sin serie, pantalla, red, `delay`, `yield` ni reserva por muestra. El registro de la tarea reserva memoria una vez; si falla se deshabilita la conexión MQTT y se muestra error en OLED. Las secciones que no ceden CPU aún pueden retrasarla: no es una garantía de tiempo real.

El payload se serializa antes del envío. Las lecturas añadidas durante éste quedan para el lote siguiente; sólo se retira el número originalmente serializado si la publicación se acepta localmente. La cadencia se cuenta ahora desde el **inicio** del envío: añadir 100 ms al final de un envío de 104 ms limitaría la salida a unas 157 muestras/s incluso con lotes completos de 32, insuficiente para adquirir a 200 Hz.

Pruebas host con ASan/UBSan: vencimiento, ausencia de catch-up, reentrada, rollover, lecturas durante envíos aceptados/fallidos y overflow durante envío. Una simulación con esperas de 105 ms y cesiones cada 5 ms mantiene intervalos de 5 ms sin overflow; **es una simulación, no un resultado del dispositivo**. Compilación `d1_mini` correcta: RAM estática 35636/81920 bytes y flash 397343/1044464 bytes. Heap y continuidad física aún deben medirse.

## Tercera validación física: session_012

Con la tarea recurrente y CPU todavía a 80 MHz se reciben 18215 muestras en 965 lotes, a **178,285 Hz efectivos** durante 102,162 s de señal. El CSV coincide con índices, tiempos y valores del RAW; índices consecutivos y `dropped_samples` constante en 541. No hay intervalos >20 ms (tampoco >50 ni >100); el máximo baja de 148 a 19 ms. Esto confirma la mejora física de atender adquisición durante las esperas.

Persisten 179 intervalos de 16–19 ms, 127 en fronteras entre lotes. El visor considera discontinuidad un intervalo >15 ms a 200 Hz y reinicia ahí el detector. Hay 12 segmentos de al menos 2 s y el mayor dura 5,524 s, pero el último es más corto de 2 s. Reproduciendo el detector al final de cada lote, 773/965 evaluaciones fallan por continuidad y 192 superan las guardas de calidad; superar esas guardas no asegura suficientes R-R ni detección QRS válida. Los cortes pequeños y el mensaje de la captura concuerdan con la implementación.

El siguiente ajuste establece `board_build.f_cpu = 160000000L` en `platformio.ini`. [BearSSL para ESP8266 recomienda 160 MHz para TLS](https://arduino-esp8266.readthedocs.io/en/3.1.2/esp8266wifi/bearssl-client-secure-class.html#cpu-requirements). Se espera reducir las secciones de procesamiento que no ceden CPU; atribuir el coste restante exclusivamente al cifrado sería una inferencia, no una medición separada. No se altera la escala de `millis()`, la cadencia objetivo de 5 ms, los valores ADC ni el umbral de discontinuidad. La mejora de continuidad y el consumo con esta frecuencia deben validarse físicamente.

Compilación `pio run -e d1_mini` a 160 MHz: correcta, RAM estática 35636/81920 bytes y flash 397359/1044464 bytes. Las advertencias corresponden a comparación de signos en PubSubClient y escapes de Python en `elf2bin.py`.

## Cuarta validación física: session_014

La captura posterior al ajuste a 160 MHz contiene 13932 muestras en 655 lotes durante 75,747 s de señal: **183,915 muestras recibidas/s**. El CSV coincide exactamente con los índices, tiempos y valores del RAW. En pares de índices consecutivos, los intervalos son de 5–13 ms: desaparecen los cortes periódicos de 16–19 ms de `session_012`. El tramo continuo más largo dura **37,987 s**. Excluyendo los siete pares con saltos de índice, la cadencia observada es 187,716 Hz; no debe confundirse con la tasa global recibida ni con una garantía de 200 Hz.

La sesión aún presenta pérdidas puntuales: `dropped_samples` aumenta de 1998 a 2293 (**295 descartes nuevos**). Los siete saltos omiten 30, 52, 1, 149, 33, 21 y 9 índices, sumando exactamente 295. Sus intervalos son 166, 271, 13, 779, 179, 112 y 51 ms; el salto de un índice debe seguir cortando la línea aunque su intervalo sea menor de 15 ms. Todos los intervalos >15 ms de esta captura están asociados a índices perdidos.

La mediana de `last_publish_duration_ms` es 34 ms, pero seis intentos superan 1 s y el mayor alcanza 1488 ms. Los incrementos de descartes y los lotes completos posteriores son coherentes con FIFO llena durante esperas prolongadas y su drenaje. La cola de 256 entradas cubre nominalmente 1,28 s a 200 Hz si empieza vacía; las lecturas del lote pendiente siguen ocupándola hasta el retorno de `publish()`. El timestamp del lote con el salto puede aparecer después del mensaje que informó del descarte, porque primero se transmiten las lecturas antiguas conservadas. No hay evidencia de pérdidas adicionales a los descartes contabilizados en este tramo.

Al reproducir el detector existente al final de cada lote, 589/655 evaluaciones superan sus guardas, 66 quedan sin continuidad suficiente y 550 producen estimación de pulso. La última devuelve 95,745 bpm a partir de tres intervalos. No corresponde necesariamente al instante de la captura de pantalla, que muestra 97 bpm. Esto verifica el funcionamiento del algoritmo sobre el registro; no valida la identificación de ondas R ni su exactitud fisiológica.

Resultado: la continuidad durante operación estable mejora físicamente y permite analizar ventanas largas. **No se considera una captura íntegra sin pérdidas**: queda por caracterizar la tolerancia a latencias de red prolongadas y el heap libre bajo TLS antes de cambiar la capacidad de almacenamiento. Se conservan firmware, RAW y umbrales del visor en esta revisión de resultados.

## Validación de robustez ante latencia de red

El ensayo posterior a `session_014` amplía la FIFO a **512 lecturas** y añade diagnósticos de cola, antigüedad y heap al lote. La compilación utiliza 38976/81920 bytes de RAM estática (47,6 %) y 397539/1044464 de flash. No implica que ese resto sea heap disponible durante TLS. `session_015` verifica la configuración y mide heap libre de 3768–5112 bytes antes de serializar.

Las pruebas sintéticas cubren dos bloqueos cercanos de 1500 y 1050 ms sin pérdida, máximo de 438 entradas y posterior drenaje; un fallo de publicación de 1500 ms conserva las pendientes para reintentar. Un bloqueo de 3000 ms con 20 pendientes provoca 108 descartes, correctamente contabilizados. No se presentan estas simulaciones como reproducción exacta de `session_014`.

La validación física de `session_015` conserva 13001 muestras en 79,345 s, a 163,841 Hz recibidos; CSV y RAW coinciden. Hay un segmento continuo de 39,716 s. Se absorben varios envíos aislados de 1,3–2,2 s sin nuevos descartes inmediatos, pero los bloqueos encadenados, hasta 3597 ms por envío, provocan 1871 descartes nuevos y diez saltos de índice. La muestra más antigua acumula hasta 10743 ms; al final la cola se recupera a 26 pendientes y 134 ms. La ampliación es una mejora parcial, no una solución a pérdidas bajo cualquier condición de red.

`session_016`, con la misma configuración, recibe 15613 muestras en 83,451 s (187,080 Hz), con RAW y CSV idénticos y un tramo continuo de 42,977 s. Se observan dos saltos que suman 61 descartes nuevos (0,389 % del rango de índices), dt máximo de 256 ms, publicación máxima de 2606 ms y heap observado de 3768–5112 bytes. Al final la cola tiene 18 pendientes y 92 ms de edad. Esta variación entre sesiones confirma la dependencia de las condiciones de red, no una garantía de 200 Hz o de cero pérdidas.

El [registro del ensayo y trabajo futuro](../../docs/architecture/issue_84_tolerancia_latencia.md#resultado-físico-session_015) contiene las métricas, el margen de memoria, los criterios de evaluación y la reversión. Permite aplazar el problema de latencia acumulada sin presentarlo como resuelto.

1. `pio run -e d1_mini` y `pio run -e d1_mini -t upload` con las credenciales locales ya configuradas.
2. Arrancar Mosquitto TLS, backend (`npm run dev`) y frontend (`npm run dev`).
3. Esperar conexión estable; electrodos según el montaje habitual, permanecer quieto.
4. Iniciar captura desde la web, registrar 2–3 minutos para observar bloqueos intermitentes y detenerla; conservar CSV y TXT RAW.
5. Calcular `(N-1)*1000/(time_final-time_inicial)`, mediana/media/p95/p99 de dt, conteos dt >20/50/100 ms, máximo, saltos de índice y delta de `dropped_samples` en TXT. Comprobar que las lecturas continúan durante publicaciones largas, que no aumenta el backlog y que existen segmentos continuos de al menos 2 s (condición necesaria, no suficiente, para estimar pulso).

Índices consecutivos con huecos indican intervalos sin lectura; saltos de índice indican lecturas ausentes del flujo recibido, atribuibles a overflow sólo si los contadores lo sustentan. La estabilidad real de 200 Hz y la latencia extremo a extremo no se deducen de que compile. La tarea recurrente está medida en `session_012` y el ajuste a 160 MHz en `session_014`. Contar también intervalos >15 ms y saltos de índice, pues ambos interrumpen el trazo y el análisis del pulso.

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

La línea de ritmos utilizará MIT-BIH Arrhythmia Database original y parte del protocolo N/AFIB de #92, independiente de Kaggle. La fibrilación auricular es prioritaria; hasta una o dos clases adicionales requieren auditoría de soporte sin utilizar test ni regenerar particiones.

El papel técnico y de integración previsto incluye:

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
- overflow posible con FIFO llena y entrega QoS 0 sin confirmación del broker;
- intervalos sin lectura durante operaciones bloqueantes de WiFi/TLS;
- señal expresada en valores ADC crudos;
- ausencia de ground truth clínico en las capturas propias;
- ausencia de filtrado avanzado integrado;
- modelos de Machine Learning todavía no integrados en tiempo real;
- posible necesidad de actualizar certificados/fingerprint si cambia la configuración local del broker.

## Trabajo posterior

Las siguientes tareas relacionadas con el firmware incluyen:

- caracterizar la tolerancia a bloqueos acumulados y reconexiones;
- validar que se conserva el orden temporal tras reconexiones;
- comprobar continuidad mediante `sample_index` y `time_ms`;
- medir la frecuencia efectiva;
- caracterizar duración de TLS/publicaciones y memoria libre con hardware;
- integrar posteriormente inferencia con modelos seleccionados;
- medir latencia y estabilidad extremo a extremo.

## Nota sobre la señal ECG

El firmware valida la adquisición y transmisión segura de señal analógica experimental desde el dispositivo físico.

No supone una validación clínica de la señal ECG y no permite realizar diagnóstico médico.
