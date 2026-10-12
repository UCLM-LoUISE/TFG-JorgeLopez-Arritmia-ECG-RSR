# Issue #108 — Instrumentación de adquisición, Fases 1 y 1B

**Fecha:** 12 de octubre de 2026. **Base:** `725860a6936a47b62436836d2e84dbe248a2c956`, develop con PR #117 integrado.
**Rama local:** `feat/issue-108-acquisition-diagnostics`. No se crea desde la rama no integrada de #107 ni se modifica su documento.

## Estado tras Fase 1

**Veredicto:** `INSTRUMENTATION_PREPARED_PHYSICAL_VALIDATION_PENDING`. Instrumentación implementada, pruebas técnicas correctas y ambos builds compilados. La aceptación de su efecto instrumental requiere el experimento físico posterior.

No se realizaron capturas físicas nuevas.
No se utilizaron electrodos.
No se localizó todavía causalmente ninguna fase.

`HISTORICAL (#93)`, `IMPLEMENTED INSTRUMENTATION`, `TESTED WITHOUT HARDWARE`, `PENDING PHYSICAL VALIDATION` y `PENDING DIAGNOSIS` son estados distintos. Esta entrega no termina la parte física de #108 ni declara solucionada la adquisición.

## 1. Fuentes, contexto y protección

Autoridad: código y configuración actuales, seguidos de [#93](issue_93_caracterizacion_ruido_discontinuidades.md), [adenda](decisiones_post_tutoria_2026-10-06.md) y [S8-07](../sprint/planSprint08_post_tutoria.md). El [contrato #94](issue_94_contrato_senal_procesamiento_inferencia.md) se consulta para identidad/reloj, sin editarlo.

Los contextos maestro y v2 del 11 de octubre se reutilizan como continuidad, sin sustituir la base actual. La v2 no está en planificación: se utiliza la copia inequívoca `Escritorio/contexto_total_TFG_para_Codex_2026-10-11_v2_corregido.md`. El maestro conserva su hash `5f5554972ee159655f5907994e40af62398c6aeaa4cb53fe584665c1c12e8bb8`.

Grafo consultado primero: en Fase 1 cubría Python/ML y no contenía main.cpp ni backend. En Fase 1B ya incluye CaptureStore, pero no sustituye la lectura del firmware y herramientas no cubiertos. Se utiliza búsqueda global y lectura de las zonas relevantes, no una reconstrucción indiscriminada del TFG. Solo hay un analogRead productivo, compartido por loop y callback cooperativo. El capturador alternativo Python/shell existe, pero no se intercambia con CaptureStore durante el experimento.

No se abre ECG, RAW privado, MIT-BIH ni test reservado. No se recalculan #93 o sus espectros, no se alteran #85/#94/#104/#107, no se modifica ML, no se inicia #109 ni se edita memoria. Los helpers estadísticos de #93 se importan en un wrapper fuera de ML. No se ejecutan sus entradas automáticas ni su generación de informes.

## 2. Auditoría anterior a programar

| Área | Código actual auditado | Qué observa | Límite / riesgo |
|---|---|---|---|
| Scheduler | [EcgCore](../../firmware/ecg-device/lib/EcgCore/src/EcgCore.h), acquireIfDue, y [main](../../firmware/ecg-device/src/main.cpp) | Diferencia respecto a última lectura, periodo 5 ms, una lectura real cuando vence | No hay next_due absoluto ni catch-up. Las oportunidades no ejecutadas no tienen índice. |
| Concurrencia | schedule_recurrent_function_us y loop | La misma lectura se atiende en contexto cooperativo/CONT, guardada contra reentrada | Depende de cesiones de CPU. No son ISR, threads ni garantía de 200 Hz. |
| FIFO | SampleQueue | Ring estático 512, O(1), máximo histórico y drop-newest contabilizado | Cola llena rechaza la nueva lectura, su índice sí avanza. |
| Lote | serializeBatch / publishBatch | Hasta 32, serialización O(32), retirada solo tras aceptación local | No hay extracción/copia separada de FIFO. Las lecturas cooperativas durante publish quedan pendientes. |
| Serialización/publicación | publishEcgBatch, serializeBatch y lambda mqttClient.publish | last_publish_duration_ms del intento anterior, incluyendo serialización y llamada síncrona | No separaba fases, resultado/ID anterior ni todos los fallos. |
| Red | WiFi, BearSSL, PubSubClient 2.8 | Reintentos espaciados, fingerprint, QoS0 y retorno local | connect/publish síncronos no separan TCP/TLS/cifrado/reintentos internos. El timeout de socket no acota todo TLS. |
| Memoria | ESP.getFreeHeap y APIs instaladas bajo UMM_INFO | Heap instantáneo; getHeapStats permite mayor bloque y fragmentación | Recorrer heap cuesta tiempo. No equivale a mínimo transitorio completo. |
| Backend | [normalización](../../backend/src/utils/normalizeEcgMessage.js) y [captura](../../backend/src/captures/captureStore.js) | RAW original íntegro y received_at en objeto normalizado | El UTC de cada mensaje no quedaba persistido. CSV solo contiene muestras. |
| Frontend | ecgStream/ecgCsv/StatusPanel | Telemetría recibida y descarte del buffer visual | Dibujo/CSV no son registro diagnóstico completo. droppedCount visual no es overflow del dispositivo. |

**OBSERVED_FROM_CODE:** configuración y fronteras de la tabla, sin atribuirles un coste físico medido.

**HISTORICAL_EVIDENCE_FROM_#93:** session_016 tiene 15.613 muestras, 83,451 s, 187,080 muestras/s, 61 índices omitidos y descartes +61. Session_017 tiene 33.450 muestras, 181,864 s, 183,923 muestras/s, 1.000 omitidos y descartes +1.000. Son dos sesiones históricas separadas, no repeticiones C/I.

En cinco aumentos de descartes se observaron acumulación, antigüedad y costes previos de publicación de 238–4.482 ms. **HYPOTHESES_TO_TEST:** publicación/servicio síncrono, serialización, planificación cooperativa y presión de memoria pueden contribuir a las discontinuidades. La asociación histórica no demuestra causalidad ni el coste de una subfase concreta.

**NOT_OBSERVABLE_WITH_CURRENT_TELEMETRY:** frecuencia exacta de conversión ADC, oportunidades no leídas, mínimo completo de heap, cada intento fallido, recepción garantizada y latencia absoluta entre relojes no sincronizados.

## 3. Instrumentación y semántica

`ECG_ACQUISITION_DIAGNOSTICS=0` es CONTROL y el valor por defecto. `=1` es INSTRUMENTED. No hay logs por muestra, asignación dinámica en la adquisición ni una cola adicional de ECG. El observer comparte serialización/publicación y su política de retirada con CONTROL. El payload CONTROL conserva sus bytes históricos.

El objeto diagnóstico aditivo `acquisition_diagnostics` usa `schema=acq108/1`. Para reducir tamaño se usan arrays posicionales, cuyo orden está fijado por [AcquisitionDiagnostics.h](../../firmware/ecg-device/lib/EcgCore/src/AcquisitionDiagnostics.h) y el [decodificador](../../firmware/ecg-device/tools/analyze_acquisition_diagnostics.py). No son valores ECG ni entradas de IA.

- `publish_attempt_id` y `attempt_epoch` identifican el intento transportador actual. ID uint32 comienza en 1 y al pasar UINT32_MAX→0 incrementa attempt_epoch. La identidad sigue limitada al arranque y su mapeo de captura: session_001 repetido no identifica un boot.
- `previous` es null al principio o el último intento completado. Tiene ID/epoch propios, distintos de los del mensaje que lo transporta.
- `acquisition` conserva ocho estadísticas acumuladas/últimas de lecturas reales.
- `services` conserva cuatro filas de mantenimiento, con cuatro campos cada una.
- `attempts` son contadores acumulados de iniciados, éxito local, fallo local y publicación no llamada.

### previous: orden fijo de 31 posiciones

| Posición | Nombre | Unidad / instante / alcance |
|---|---|---|
| 0–1 | attempt_epoch, publish_attempt_id | Identidad del intento **reportado**, no del transportador. |
| 2–5 | start_ms, end_ms, start_us, end_us | Marcas del dispositivo antes/después del intento. No son timestamps ADC ni UTC backend. |
| 6–9 | total_us, batch_prepare_us, serialization_us, publish_call_us | Duración total y fases del intento reportado. Preparación selecciona soporte O(1), no copia/extrae FIFO. Serialización incluye diagnóstico; publish incluye llamada opaca, copia interna y cesiones. |
| 10–11 | publish_called, publish_ok | publish_ok es null si la API no fue llamada, booleano si fue llamada. No es ACK del broker ni recepción extremo a extremo. |
| 12–14 | batch_size, first_sample_index, last_sample_index | Lote serializado original, máximo 32. Índices no renumerados; rollover debe tratarse explícitamente. |
| 15–19 | queue_before, queue_after, discard_before, discard_after, discard_delta | Snapshots y diferencia modular del intento. after se toma tras retirada del lote si hubo éxito local. Cola en [0,512]. |
| 20–21 | oldest_before_ms, oldest_after_ms | Edad de la muestra pendiente más antigua en los snapshots respectivos; null si no existe. |
| 22–25 | free_before, free_after, largest_before, largest_after | Bytes en dos puntos elegidos. API no disponible → null. |
| 26–28 | fragmentation_before_pct, fragmentation_after_pct, min_observed_free | Porcentaje de API y mínimo de bytes **observado** en snapshots desde arranque, no mínimo transitorio. |
| 29–30 | reads_during_attempt, heap_snapshot_us | Lecturas reales por diferencia modular de índice y coste acumulado de ambas consultas de heap. |

Las duraciones en microsegundos usan resta uint32 modular y requieren intervalos menores que un ciclo de micros (~71,58 min). Las marcas de muestra `time_ms` y `sample_index` no cambian. Un rollover/reset de muestras no se repara ordenando o concatenando épocas; el análisis declara la discrepancia y exige separarlas.

El campo heredado `last_publish_duration_ms` conserva inicio anterior al snapshot previo y final después de la publicación, antes del nuevo snapshot posterior. `total_us` incluye ambos snapshots y bookkeeping del diagnóstico. Sus fronteras y resolución no son idénticas, por lo que no se exige igualdad entre ambos.

El total incluye preparación, serialización, llamada de publicación, snapshots y bookkeeping. Las fases separadas no tienen por qué sumar exactamente el total. Se verifica consistencia, sin igualar forzosamente microsegundos con el diagnóstico heredado en milisegundos.

### acquisition, services y attempts

`acquisition`, en orden: read_count, last_read_ms, last_gap_ms, max_gap_ms, max_lateness_ms, last_read_call_us, max_read_call_us, estimated_nominal_slots_elapsed. Los dos campos iniciales desconocidos de tiempo/gap son null. Lateness describe exceso del intervalo real sobre el periodo nominal, no retraso contra una rejilla absoluta. Los slots nominales transcurridos no se denominan muestras ADC perdidas.

`services`, en orden: handleWiFiConnection, handleTimeSync, llamada mqttClient.connect y llamada mqttClient.loop. Cada fila contiene [calls,last_us,max_us,total_us], acumulados/última llamada desde arranque, hasta el snapshot serializado. No son una distribución exhaustiva de todas las llamadas ni sitúan exactamente cada máximo dentro de la captura.

`PHASE_NOT_SEPARATELY_OBSERVABLE`: cifrado TLS, espera TCP, fragmentación/reintentos internos, conversión analógica interna y mínimos transitorios de memoria. Se miden envolturas, no esos mecanismos aislados.

### Cobertura limitada y correlación

Solo se conserva el último intento completado, sin ring pesado de trazas. Fallos consecutivos, mensajes no observados o el final de captura pueden ocultar reportes. IDs/saltos y contadores permiten declarar cobertura parcial, no reconstruir duraciones ni inventar resultados. El primer previous puede preceder a la captura; el último intento transportador puede no tener reporte posterior.

La Fase 1B comprueba además la relación garantizada por esta implementación: previous solo puede ser null para el primer intento del arranque (epoch0, ID1). En los demás carriers corresponde al ordinal inmediatamente anterior, incluso si ese intento no llegó al backend. No tiene por qué ser el anterior carrier **recibido**. Un salto de carriers sigue permitido y el tail sin reporte sigue sin interpretarse como fallo.

La presencia de llamada publish debe concordar con un lote serializado no vacío. En este firmware una serialización fallida devuelve count=0 y no llama a MQTT, conservando índices extremos null. No se acepta un reporte que atribuya una llamada a un lote vacío ni un lote serializado completo sin esa llamada.

Backend añade un sidecar privado `receipts.jsonl` y su referencia `metadata.files.diagnostic_receipts_jsonl`. Contiene ordinal RAW/MQTT, received_at, topic e identidad de dispositivo/sesión/intento actual; nunca samples ni el array previous. Se escribe con la misma política en CONTROL e INSTRUMENTED, incluido JSON inválido. RAW original, columnas CSV y sus valores permanecen intactos.

`raw_line_1based` es el ordinal del mensaje que CaptureStore registra. Con el JSON compacto de este firmware corresponde a una línea física del RAW; no se promete esa equivalencia para mensajes arbitrarios con saltos de línea internos. received_at procede de la normalización backend; ausencia/valor inválido queda null. device_session_id conserva el literal del dispositivo y no se copia desde capture_id.

Correlación por identidad y ordinal acredita presencia/orden observado. `QoS0 local publish success != ACK broker != recepción end-to-end garantizada`. `device millis != backend UTC`: no se calcula latencia absoluta restando ambos relojes.

## 4. Builds e identidad reproducible

Se reutiliza el entorno existente `d1_mini`, placa WeMos D1 mini, Arduino ESP8266, CPU160 MHz. PlatformIO6.2.0, plataforma4.2.1, core3.1.2 y toolchain2.100300.220621 están disponibles localmente. No se instalan dependencias.

Fase 1B verifica el entorno efectivo mediante `run -e d1_mini -t envdump` normal, CONTROL e INSTRUMENTED, sin upload/monitor. platformio.ini no declara build_flags propios y el entorno normal tiene BUILD_FLAGS vacío. Ambos perfiles conservan CCFLAGS, CFLAGS, CXXFLAGS, LINKFLAGS, ASFLAGS, CPU y framework. CPPDEFINES solo añade ECG_ACQUISITION_DIAGNOSTICS=0 o =1. No se corrige el wrapper por una pérdida hipotética de flags que esta configuración no presenta.

```text
NORMAL_EFFECTIVE_FLAGS_VERIFIED: YES
CONTROL_EFFECTIVE_FLAGS_EQUIVALENT_PLUS_DIAGNOSTIC_FLAG: YES
INSTRUMENTED_EFFECTIVE_FLAGS_EQUIVALENT_PLUS_DIAGNOSTIC_FLAG: YES
```

Los resúmenes seguros de flags quedan en `/tmp/issue108b-effective-flags-{normal,control,instrumented}.json`. Los envdump completos son privados, pueden incluir variables de entorno y no se publican. Los inventarios de paquetes y librerías no cambiaron.

Desde la raíz:

```bash
python3 -B firmware/ecg-device/tools/build_acquisition_diagnostics.py --condition CONTROL
python3 -B firmware/ecg-device/tools/build_acquisition_diagnostics.py --condition INSTRUMENTED
```

El [wrapper](../../firmware/ecg-device/tools/build_acquisition_diagnostics.py) localiza PlatformIO ya instalado, verifica configuración/caches y ejecuta exclusivamente `run -e d1_mini -j 4`, con flag 0/1. Usa directorios de build aislados y conserva cada binario, ELF, log e identity.json bajo `firmware/ecg-device/.pio/issue108/{control,instrumented}/`, ignorados por Git. No ejecuta upload/monitor ni abre puertos.

La identidad registra commit, dirty, rama, entorno, placa, CPU, flag, invariantes, hashes de fuentes, hashes/bytes de binario y ELF, y timestamp UTC solo como metadata. Los flags no se incorporan silenciosamente al payload como firmware_build_id. La plantilla física debe enlazar el build realmente cargado. El binario puede contener credenciales locales: sigue privado y no se versiona.

source_identity identifica las fuentes enumeradas en identity.json y es común a ambos perfiles. No incluye secrets.h, cuyo contenido no se ha leído para esta auditoría. El hash del binario identifica el artefacto exacto compilado, incluidas sus diferencias locales. No se confunde commit con identidad completa de un árbol dirty.

**Invariantes:** FIFO512, drop-newest, batch32, 5 ms/200 Hz nominales, publicación100 ms desde inicio, un lote por turno, mismo contexto cooperativo, sin RTOS/threads/cambios de hardware, QoS0/TLS/fingerprint/timeout existentes. Solo las reservas de payload/MQTT pueden aumentar en INSTRUMENTED para alojar el diagnóstico. El fragmento TLS4096 permanece intacto. Es overhead instrumental medible, no una optimización de publicación ni una ampliación de FIFO.

## 5. Pruebas y compilación sin hardware

**TESTED WITHOUT HARDWARE.** Comandos ejecutados desde la raíz:

```bash
g++ -std=c++11 -Wall -Wextra -Werror -pedantic -I firmware/ecg-device/lib/EcgCore/src firmware/ecg-device/test/test_ecg_core.cpp -o /tmp/issue108-core-control
/tmp/issue108-core-control
g++ -std=c++11 -Wall -Wextra -Werror -pedantic -DECG_ACQUISITION_DIAGNOSTICS=1 -I firmware/ecg-device/lib/EcgCore/src firmware/ecg-device/test/test_ecg_core.cpp -o /tmp/issue108-core-instrumented
/tmp/issue108-core-instrumented
g++ -std=c++11 -Wall -Wextra -Werror -pedantic -DECG_ACQUISITION_DIAGNOSTICS=0 -I firmware/ecg-device/lib/EcgCore/src firmware/ecg-device/test/test_acquisition_diagnostics.cpp -o /tmp/issue108-diagnostics-control
/tmp/issue108-diagnostics-control
g++ -std=c++11 -Wall -Wextra -Werror -pedantic -DECG_ACQUISITION_DIAGNOSTICS=1 -I firmware/ecg-device/lib/EcgCore/src firmware/ecg-device/test/test_acquisition_diagnostics.cpp -o /tmp/issue108-diagnostics-instrumented
/tmp/issue108-diagnostics-instrumented
node --test backend/test/ecgCapture.test.js
.venv/bin/python -B -m unittest discover -s firmware/ecg-device/tools -p 'test_acquisition_diagnostics.py'
git diff --check
```

| Comprobación | Resultado y alcance | Qué no demuestra |
|---|---|---|
| EcgCore nativo, flag0 y flag1 | PASS en ambos. Cola, lote, desborde, retirada y reloj con fixtures. Suite existente sin modificar. | Temporización del ESP8266 o entrega MQTT física. |
| Instrumentación nativa, flag0 y flag1 | 7 escenarios correctos en cada build: equivalencia funcional/CONTROL, fallos sucesivos, truncación, rollovers, lecturas reales sin catch-up, memoria ausente y cotas de payload. | Coste físico de heap, red o ADC. |
| Fixture CONTROL contra header de HEAD | Payload idéntico byte a byte, 2.450 bytes sin LF. SHA-256 incluyendo LF: `8989ab8e48751deaa2028997d1c11c54936715c46a79b99434ba010b0668433b`. | Equivalencia temporal de ejecución. |
| Backend | PASS, 7 casos definidos en una suite que Node informa como 1 archivo. RAW/CSV preservados, sidecar y metadata, identidad actual, JSON inválido y allowlist sin secretos. | Transporte extremo a extremo ni rendimiento de disco. |
| Analizador | 27/27 tests correctos. Percentiles lower reutilizados de #93, fases/IDs, conservación FIFO, gaps/rollover, memoria observada/ausencias, UTC/CSV/procedencia, parejas y gate. Los fixtures técnicos nunca obtienen PASS físico. | Resultados de C1–I3, diagnóstico causal o continuidad real. |
| Diff y archivos nuevos | Sin errores de whitespace. Revisión separada de los archivos sin versionar y del alcance autorizado. | Validación experimental física. |

No se usan capturas históricas como fixtures ni se generan resultados físicos C1–I3. La comprobación adicional de interfaz usa únicamente metadata real de los builds y fixtures técnicos en memoria, sin abrir ECG.

### Compilación y overhead estático

Los dos comandos del apartado 4 terminaron correctamente con el PlatformIO local existente. No hubo instalación, upload ni monitor. Las fuentes enumeradas son idénticas en ambos builds.

| Recurso | CONTROL | INSTRUMENTED | Diferencia |
|---|---:|---:|---:|
| RAM estática del toolchain, límite 81.920 bytes | 38.976 | 40.368 | +1.392 bytes |
| Flash informada, límite 1.044.464 bytes | 397.539 | 401.531 | +3.992 bytes |
| Archivo firmware.bin | 401.696 | 405.680 | +3.984 bytes |
| Reserva de payload, incluido NUL | 2.506 | 3.325 | +819 bytes |
| Buffer MQTT configurado en heap | 2.560 | 3.456 | +896 bytes |

El símbolo estático del tracker ocupa 396 bytes en el ELF ESP8266. El buffer MQTT es una asignación del cliente y **no está incluido** en la diferencia de RAM estática. La FIFO sigue ocupando sus 512 entradas. No hay ring adicional ni crecimiento del buffer TLS TX de 4.096 bytes.

La cota conservadora del JSON es 2.505/3.324 bytes, y la capacidad MQTT necesaria es 2.539/3.358 bytes. El fixture extremo técnico observado genera 2.982 bytes, de los cuales 532 son el objeto diagnóstico. Son cotas/pruebas de representación, no tamaños medios medidos en capturas. El añadido transporta 31 posiciones de previous, ocho de adquisición, 16 de servicios, cuatro contadores de intentos e identidad/esquema.

Identidad común de fuentes: `57174c74aec08fb14bae270458555ac8f484d2791cc81b19ba31672e34352039`.

| Build | SHA-256 de firmware.bin | build_id |
|---|---|---|
| CONTROL | `c23a6943e8be7bd2402e3c8e2fc7e243098ce441853e5e79d8221edb5e5e2a94` | `2a60a76cd13bf7a5de37b71f5cd161289acf877ee57cee11e1af2c8c8eb61318` |
| INSTRUMENTED | `b7996de1fbeef0c956b90a1e442e1d11ed0ba2bc7805914f1eb6f2b3ff847522` | `cd71932a277175c48394e5f14a80a9b9d31806a8a20f398d32a4e9d79aaa3acc` |

Warnings de dependencias: comparación signed/unsigned de publish_P en PubSubClient y escape `\s` en elf2bin.py del core ESP8266. Ningún warning nuevo de las fuentes del proyecto. Los logs íntegros son privados en los directorios de build.

**Esto no sustituye el control físico.** No se declara overhead aceptable por compilar. #93 observó heap de unos pocos KiB, por lo que el incremento estático y la reserva MQTT deben contrastarse con memoria y descartes físicos. No se ha medido aún coste temporal real de los snapshots o del payload adicional.

## 6. Protocolo físico congelado — PENDING PHYSICAL VALIDATION

```text
PHYSICAL_RUN_DURATION_SECONDS = 180
duration_tolerance_s = 1.0
ORDER = C1, I1, I2, C2, C3, I3
PAIRS = (C1,I1), (C2,I2), (C3,I3)
CONTROL = ECG_ACQUISITION_DIAGNOSTICS=0
INSTRUMENTED = ECG_ACQUISITION_DIAGNOSTICS=1
```

180 s aproxima los 181,864 s de la captura histórica larga y mantiene un coste práctico de 18 min de captura. No garantiza observar eventos raros. La secuencia invierte una pareja, permite comparación emparejada y reduce cambios de build a tres, frente a cinco de la alternancia estricta. En cada repetición se reinicia el dispositivo, aunque no se cambie de build, para no confundir acumulados de arranques diferentes.

Antes de cada captura: misma alimentación/USB/host, AP/red, broker y backend, montaje, postura e instrucciones de movimiento. Usar el mismo CaptureStore con receipts en ambas condiciones. Esperar conexión y recepción estable, y luego 20 s de preparación fija antes de iniciar cada repetición. No ajustar esta espera según el resultado.

Las nueve condiciones categóricas de la plantilla y la base funcional de los builds deben coincidir en las **seis repeticiones**, no únicamente dentro de cada pareja. También se exige el mismo device.device_id y subject_id del backend, con una identidad de captura (subject_id, session_id) distinta por repetición. El literal de sesión del dispositivo puede repetirse. El gate mantiene las tres comparaciones emparejadas. Las anotaciones unexpected_events y la descripción del reinicio no se someten a igualdad de texto, pero las anomalías estructurales registradas impiden aceptar la repetición.

### Declaraciones operativas verificables del manifiesto

Los siguientes campos son obligatorios en cada run_metadata, tanto para fixtures técnicos explícitos como para una futura aceptación física:

| Campo | Valor exigido | Regla ya declarada que representa |
|---|---|---|
| device_restart_before_run | true booleano | Reinicio antes de cada repetición. |
| stable_reception_confirmed | true booleano | Confirmar recepción estable antes de la preparación. |
| pre_capture_stabilization_s | 20 numérico | Espera fija de 20 s después de confirmar estabilidad. |
| mqtt_buffer_ready | true booleano | setBufferSize comprobado en runtime, sin fallo de reserva. |
| structural_anomalies | Lista explícita vacía | Sin reset durante captura, watchdog, error fatal, interrupción/truncamiento o error de archivos que comprometa integridad. |

Estos campos son declaraciones del operador que deben apoyarse en comprobaciones y notas. No son autodetección del firmware ni prueba electrónica de reinicio. En esta entrega permanecen sin rellenar para ejecuciones físicas. Ausencia, valor incorrecto o anomalía estructural hacen que el gate devuelva INSUFFICIENT_PHYSICAL_DATA, aunque p95/descartes sean favorables. Si hay un reset, watchdog, fallo MQTT/buffer, captura interrumpida o error de escritura, registrarlo en structural_anomalies y conservar todos los archivos. No se añaden umbrales de p99, máximo gap o cadencia media.

Cada captura dura 180 s planificados mediante el mismo temporizador monotónico. Tolerancia operativa de ejecución UTC: ±1 s, y diferencia de duración backend entre miembros de una pareja ≤1 s. Es tolerancia para inicio/parada del registro, no criterio clínico ni modificación del gate de p95. El intervalo de marcas de muestras se reporta por separado y no se fuerza a 180 s, por backlog y fronteras distintas.

Interrupciones, reinicios, cambio de condiciones, duración fuera de tolerancia o datos incoherentes quedan conservados y registrados. No se descarta una repetición por p95/descartes desfavorables. Si falta comparabilidad, el gate queda pendiente; cualquier repetición adicional exige declarar motivo y conservar la anterior antes de tomar más datos.

### Gate de efecto instrumental

```text
al menos 3 repeticiones de igual duración por condición
p95(dt) instrumentado no puede empeorar > 1 ms
instrumentación no puede aumentar descartes en controles comparables
```

Se comprueba **cada pareja**, no un promedio que oculte una regresión: p95_I−p95_C≤1 ms y descartes_I≤descartes_C. Percentiles lower, como #93. El milisegundo es criterio técnico conservador ligado a la resolución de millis, no umbral médico/fisiológico. Datos ausentes/incoherentes/no comparables no producen PASS. Fixtures técnicos no validan el gate físico.

### Plantilla privada por repetición — campos físicos sin rellenar

```json
{
  "run_id": "<C1|I1|I2|C2|C3|I3>",
  "condition": "<CONTROL|INSTRUMENTED>",
  "evidence_kind": "physical",
  "planned_duration_s": 180,
  "device_restart_before_run": "<CONFIRMAR EN LA FUTURA REPETICION>",
  "stable_reception_confirmed": "<CONFIRMAR EN LA FUTURA REPETICION>",
  "pre_capture_stabilization_s": "<REGISTRAR SEGUNDOS REALES>",
  "mqtt_buffer_ready": "<VERIFICAR RESERVA RUNTIME>",
  "structural_anomalies": "<LISTA REAL, no rellenar ahora>",
  "build": "<contenido del identity.json del build realmente cargado>",
  "conditions": {
    "power_source": "<PENDIENTE>", "usb_host_connection": "<PENDIENTE>",
    "network_ap_condition": "<PENDIENTE, SIN SECRETOS>", "broker_backend_setup": "<PENDIENTE>",
    "subject_pseudonym": "<PENDIENTE>", "electrode_placement": "<PENDIENTE>",
    "posture": "<PENDIENTE>", "movement": "<PENDIENTE>",
    "environment": "<PENDIENTE>", "collector": "CaptureStore receipts"
  },
  "actual_capture_start_end": "<metadata.capture, no reloj ADC>",
  "capture_id": "<IDENTIDAD CUALIFICADA NUEVA>",
  "device_session_id": "<LITERAL O null>",
  "unexpected_events": "<REGISTRAR; no inventar ahora>",
  "restarts": "<REGISTRAR>",
  "raw_path": "<RUTA PRIVADA>", "csv_path": "<RUTA PRIVADA>",
  "metadata_path": "<RUTA PRIVADA>", "receipts_path": "<RUTA PRIVADA>",
  "hashes": "<CALCULAR DESPUÉS, NO RELLENAR AHORA>"
}
```

build debe ser el objeto identity.json, no una cadena placeholder. El wrapper proporciona source_identity común, artifact_sha256 individual, board, cpu_hz, fifo_capacity, batch_max, nominal_hz, qos, tls, functional_flags comunes y diagnostics_enabled. El gate exige identidades SHA-256 válidas, mismos parámetros funcionales y condiciones registradas sin placeholders. Conservar identity.json junto a cada repetición. Registrar también versiones Node/Python/collector, duración de marcas de muestras y verificación del binario cargado. No se deduce el build por fecha, session_001 o apariencia de la señal.

## 7. Operativa posterior para Jorge — no ejecutada en Fase 1

1. Revisar humanamente Fase 1B y comenzar Fase 2 únicamente cuando se acuerde explícitamente. Ejecutar primero el smoke no experimental del apartado siguiente, con CONTROL e INSTRUMENTED, sin electrodos sobre el cuerpo. Preparar los mismos servicios y configuración, sin cambiar red/broker para mejorar resultados.
2. Antes de **cualquier carga, reflasheo o reconfiguración del firmware**, desconectar el prototipo del sujeto y retirar/desconectar los electrodos del sistema. Cargar/verificar primero CONTROL y comprobar identidad, recepción, ADC y FIFO512. Esta instrucción se aplica también a I1, C2 e I3, no solo a la primera carga. No se ejecuta ningún upload en Fase 1/1B.
3. Preparar los electrodos según el montaje habitual confirmado, anotar alimentación/USB, postura y colocación, y mantener esas condiciones en todos los ensayos.
4. Iniciar C1 con un session_id nuevo, por ejemplo `issue108_C1`, y guardar la respuesta del backend. La API rechaza sesiones existentes: no sobrescribir.
5. Parar a los 180 s mediante el mismo temporizador. Guardar RAW, CSV, metadata, receipts e identidad/condiciones privadas. Comprobar captura terminada, archivos presentes y correspondencia de contadores; no usar la curva como gate.
6. Solo tras comprobar integridad técnica continuar según el orden congelado. Para I1/I2 usar flag1, para C2/C3 flag0 y para I3 flag1. Cumplir la desconexión previa a cada reflasheo. Tras cargar y verificar el firmware, preparar de nuevo el montaje y registrar condiciones. Reiniciar antes de cada repetición y aplicar la misma preparación fija en todas, incluso cuando el build no cambia.
7. Entregar manifiesto explícito y esos archivos privados para Fase 2. No subirlos a Git ni publicar credenciales o ECG.

Las APIs existentes son POST /api/captures/start con subject_id/session_id y POST /api/captures/stop. No hay parada automática en backend: debe usarse un temporizador común del cliente y conservar los tiempos UTC reales. Ejemplo **futuro**, nunca ejecutado en esta entrega:

```bash
curl --fail-with-body -X POST 'http://<HOST>:<PORT>/api/captures/start' \
  -H 'Content-Type: application/json' \
  --data '{"subject_id":"<PSEUDONIMO>","session_id":"issue108_C1"}'
# A los 180 s, usando el mismo temporizador:
curl --fail-with-body -X POST 'http://<HOST>:<PORT>/api/captures/stop'
```

Usar un cliente con reloj monotónico para programar start/stop a 180 s, no contar manualmente los segundos. El instante real y la tolerancia se comprueban en metadata.capture. Guardar las respuestas start/stop. Los tiempos de petición/respuesta no se convierten en latencia de la señal.

Las rutas privadas habituales son `ml/data/real/raw/<subject>/<session>/`, `processed/<subject>/<session>/` y `metadata/<subject>/<session>.json`. El sidecar está junto al RAW. No se elige session_018 por suponer cuál será la siguiente: guardar la identidad realmente creada.

### PRE_PHYSICAL_SMOKE_CHECK — futuro, no ejecutado

Antes de C1, revisar CONTROL e INSTRUMENTED sin electrodos sobre el cuerpo. Comprobar carga/identidad, WiFi/TLS/MQTT, recepción backend, escritura CaptureStore y ausencia de resets evidentes. En INSTRUMENTED comprobar además acq108/1, recibos, decodificación de previous/arrays y reserva MQTT runtime. No crear infraestructura nueva.

Usar identidades inequívocas distintas de C1–I3, por ejemplo issue108_smoke_CONTROL e issue108_smoke_INSTRUMENTED, y evidence_kind=pre_physical_smoke. Conservar separadamente sus archivos privados si se registra la comprobación. El analizador puede comprobar su estructura por run, pero el gate exige las seis repeticiones y evidence_kind=physical, por lo que un smoke no puede obtener PASS experimental.

El smoke **NO forma parte de C1–I3**, **NO valida overhead temporal**, **NO valida señal ECG**, **NO requiere electrodos sobre el cuerpo** y **NO sustituye las seis repeticiones**. Su duración no redefine los 180 s del experimento. Los resultados quedan como verificación técnica, nunca evidencia del efecto instrumental.

## 8. Análisis predeclarado para Fase 2

El wrapper reutiliza estadísticas lower/continuidad de #93 sin modificar ML ni invocar load_capture/characterize. CLI con entradas explícitas, no defaults para 016/017 ni glob de datos. Mantiene sesiones/épocas separadas y exige procedencia.

Por repetición: muestras, lotes, duración de marcas, cadencia (N−1)/T, dt mínimo/mediana/p95/p99/máximo, saltos e índices omitidos, descartes entre snapshots, cola/antigüedad, intentos/resultado/cobertura, duraciones de fases y memoria observada disponible. Registrar UTC/condiciones/errores/reinicios aparte.

memory_snapshots resume por separado free_heap_before/after, largest_block_before/after, fragmentation_before/after_pct y min_observed_free_heap. Cada campo declara available_n y stats lower de #93. Sin datos se devuelve stats=null, sin confundir ausencia con cero. min_observed_free_heap es el mínimo observado acumulado desde arranque, no el mínimo de todo instante de la captura.

Correlacionar incrementos de descartes con cola, antigüedad y fases del intento reportado por ID, nunca con el intento transportador por posición. No se atribuye una pérdida a una fase solo por correlación o duración. Los rangos de cola, tamaño, deltas, tiempos y relaciones de fase se validan; discrepancias/missing se hacen explícitos.

Dentro de los snapshots begin/end del mismo intento, el productor único y drop-newest garantizan `queue_after = queue_before + reads_during_attempt − discard_delta − removed`, siendo removed el tamaño del lote solo si publish_ok=true. Esta relación no iguala índices omitidos con descartes ni slots nominales con lecturas ADC. Para un lote no vacío se exigen índices extremos y distancia uint32 al menos batch_size−1, permitiendo gaps y rollover. Los recibos UTC deben caer dentro del intervalo backend y no retroceder, con timestamps iguales permitidos. Su orden no prueba latencia de red.

### Manifiesto y ejecución futura del analizador

El manifiesto privado contiene protocol y las seis entradas runs en el orden congelado. Ejemplo de **estructura de una entrada**, con placeholders: no es un experimento ejecutado ni un manifiesto listo hasta completar las seis repeticiones. El objeto run_metadata corresponde a la identidad, build y condiciones de la plantilla anterior. No debe sobrescribir capture, sample_range, files o topic procedentes del backend.

```json
{
  "protocol": {
    "duration_s": 180, "duration_tolerance_s": 1.0,
    "order": ["C1", "I1", "I2", "C2", "C3", "I3"],
    "pairs": [["C1", "I1"], ["C2", "I2"], ["C3", "I3"]]
  },
  "runs": [{
    "raw_path": "<RAW PRIVADO C1>",
    "receipts_path": "<SIDECAR PRIVADO C1>",
    "capture_metadata_path": "<METADATA BACKEND C1>",
    "csv_path": "<CSV PRIVADO C1>",
    "run_metadata": {
      "run_id": "C1", "condition": "CONTROL",
      "evidence_kind": "physical", "planned_duration_s": 180,
      "device_restart_before_run": "<CONFIRMACION REAL>",
      "stable_reception_confirmed": "<CONFIRMACION REAL>",
      "pre_capture_stabilization_s": "<SEGUNDOS REALES>",
      "mqtt_buffer_ready": "<CONFIRMACION RUNTIME>",
      "structural_anomalies": "<LISTA REAL>",
      "build": "<OBJETO identity.json REAL, no cadena>",
      "conditions": "<OBJETO de condiciones REALES, no cadena>",
      "unexpected_events": "<ANOTACIONES REALES>",
      "restarts": "<ANOTACIONES REALES>"
    }
  }]
}
```

Solo después de completar Fase 2:

```bash
.venv/bin/python -B firmware/ecg-device/tools/analyze_acquisition_diagnostics.py --manifest '<MANIFIESTO PRIVADO.json>' --output '<INFORME NUEVO FUERA DEL REPO.json>'
```

El analizador verifica CSV/RAW/identidad, calcula hashes de los cuatro archivos de entrada y exige un output nuevo, sin sobrescritura. No recorre rutas por defecto ni carga MIT-BIH o test. Datos incoherentes/ausentes impiden PASS, y el informe no localiza automáticamente una causa.

La integridad incluye el contexto CSV ya emitido por CaptureStore: dispositivo, sujeto y sesión de captura, source/lead/protocol, frecuencia nominal, publicación, topic y time_s, además de índice/time_ms/value y orden. La sesión CSV es la identidad de captura, no el literal de sesión del dispositivo. El perfil device de metadata debe concordar con RAW. run_metadata no puede reemplazar campos autoritativos del backend, incluidos subject_id, session_id, device y notes.

CaptureStore mantiene escrituras síncronas separadas de RAW, receipt y CSV, sin transacción atómica. Un error puede dejar archivos parciales. No se rediseña almacenamiento en #108: conservar el error, anotarlo como anomalía estructural y verificar estado terminado, contadores y correspondencia de archivos. Tener algún fichero o una curva visible no acredita integridad.

`PHASE_LOCALIZED` requerirá eventos reproducibles en repeticiones comparables, concentrados en una fase medida, con temporalidad/contadores coherentes. Una llamada agregada o cobertura insuficiente mantiene `PHASE_REMAINS_INDETERMINATE`. Solo después de ejecutar el protocolo físico podrá existir `DIAGNOSTIC_EXECUTED_INCONCLUSIVE`.

Una intervención posterior será única, acotada y justificada, `BOUNDED_INTERVENTION_PROPOSED_NOT_EXECUTED`. No se propone por defecto FIFO mayor, threads, RTOS, hardware nuevo, quitar TLS o bajar frecuencia. Nada de ello se implementa aquí.

## 9. Registro final de validaciones y límites

Fase 1 técnicamente preparada con los resultados del apartado 5. Ningún resultado de C1–I3 se rellena en esta fase. #108 permanece abierta para validación física y diagnóstico. La rama contiene únicamente cambios locales sin stage, commit, push o PR.

```text
physical captures performed: NO
electrodes required in this phase: NO
diagnosis executed: NO
cause localized: NO
intervention applied: NO
zero loss claimed: NO
200 Hz effective claimed: NO
reserved test accessed: NO
scientific fits / smokes / QRS / model evaluations / synthetic ECG generator executions: 0
commit / push / PR / merge / issue close: NO
```

## 10. Auditoría Fase 1B pre-hardware

**Estado inicial de la revisión:** reglas operativas documentadas sin validación ejecutable completa en el gate. La Fase 1B corrige únicamente esta integridad del protocolo/analizador y la documentación. No cambia firmware, backend, plataforma ni la adquisición.

| Hallazgo objetivo | Corrección dentro de #108 |
|---|---|
| Reinicio, recepción estable y espera20 s solo estaban en texto. | Declaraciones tipadas requeridas en cada run_metadata. |
| Condiciones/base funcional solo se comparaban por pareja. | Igualdad entre las seis repeticiones, manteniendo las métricas emparejadas. |
| Reinicios/watchdog/error fatal/truncamiento/buffer/escrituras no estaban representados para impedir PASS. | Lista structural_anomalies y confirmación mqtt_buffer_ready. |
| CSV numéricamente igual podía tener contexto alterado. | Verificación del contexto histórico y metadata contra RAW. |
| run_metadata podía reemplazar identidad/perfil del backend. | Protección de esos campos autoritativos. |
| previous ausente o ajeno al intento inmediatamente anterior podía pasar. | Comprobación de la relación real del cache y su rollover. |
| Reportes podían mezclar lote no vacío/publicación no llamada o llamada sin lote. | Comprobación de soporte serializado frente a publish_called, conforme a la ruta real de firmware. |
| Intervalos dt ausentes o contexto malformado podían provocar error en el gate. | Rechazo explícito sin inventar p95 ni añadir umbrales de rendimiento. |
| Operativa podía interpretarse como reflasheo durante conexión corporal tras C1. | Desconexión antes de cualquier carga/reconfiguración y smoke separado previo. |

**CONTROL_BASELINE_EQUIVALENCE = VERIFIED.** Comparación independiente contra el header original de HEAD: 30.000 pasos, 5.000 publicaciones, 4.036 fallos/truncaciones y 5.000 comprobaciones de capacidad exacta/insuficiente. Payload, muestras, índices, reloj, cola, nextIndex, descartes, high-watermark y max gap coinciden tras cada paso. Se ejercitan FIFO llena, productor durante publicación y rollover. El test temporal en `/tmp/issue108b_baseline_compare.cpp` no contiene ECG privado ni pasa a ser otro pipeline.

```text
STATIC_OVERHEAD_CHARACTERIZED = YES
PHYSICAL_OVERHEAD_VALIDATED = NO
```

**Veredicto final Fase 1B: READY_AFTER_MINOR_FIXES_APPLIED.** Las nuevas exigencias ejecutables representan reglas ya congeladas del experimento, no nuevos umbrales científicos. Los bool/listas físicos siguen pendientes de completar con hechos y no se rellenan automáticamente. Preparado para revisión humana y primer smoke físico sin electrodos sobre el cuerpo. No habilita C1 sin completar ese paso ni valida aún el overhead.

| Validación Fase 1B | Resultado |
|---|---|
| EcgCore nativo flag0/flag1 | PASS en ambos, sin cambios en la suite existente. |
| Instrumentación nativa flag0/flag1 | Siete escenarios PASS en cada perfil. |
| Comparación independiente CONTROL frente a HEAD | PASS en 30.000 pasos, incluida publicación con fallos y límites. |
| Backend | PASS, siete casos definidos, sin modificaciones en esta fase. |
| Analizador y gate | **38/38 tests correctos**, con casos parametrizados de aceptación técnica y rechazo. Frente a las 27 pruebas de Fase 1, once casos adicionales. |
| CaptureStore real y normalización → analizador | Fixtures técnicos CONTROL/INSTRUMENTED válidos, CSV contextual compatible. Archivos temporales, sin datos ECG privados. |
| Builds CONTROL/INSTRUMENTED | PASS con wrapper existente. Mismos BIN/ELF, hashes y recursos del apartado5. Sin instalaciones. |
| Flags efectivos normal/0/1 | Equivalentes salvo la definición diagnóstica. Sin cambio de dependencias. |
| Alcance | Solo tres archivos cambiados respecto al inicio de Fase 1B: este documento, analizador y sus tests. Sin stage/commit/push/PR. |

Las recompilaciones finales reutilizan caché porque firmware/backend no cambiaron. No produjeron warnings nuevos. Los warnings de dependencias de la compilación inicial permanecen declarados en el apartado5. La suite Python puede avisar de que Matplotlib usa un caché temporal bajo /tmp al importar los helpers de #93, sin afectar sus resultados ni leer capturas históricas.
