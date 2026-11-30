# Issue #108 — Instrumentación y diagnóstico de adquisición

**Fecha:** 12 de octubre de 2026. **Base:** `725860a6936a47b62436836d2e84dbe248a2c956`, develop con PR #117 integrado.
**Rama local:** `feat/issue-108-acquisition-diagnostics`. No se crea desde la rama no integrada de #107 ni se modifica su documento.
**Auditoría final de cierre:** 13 de octubre de 2026. La fecha de la campaña física y los estados históricos se conservan.

## Estado actual después de Fase 2

La campaña de octubre corresponde a una FIFO de 512 lecturas. Para ensayar el firmware con FIFO compacta de 12 bits, el wrapper conserva los nuevos binarios e identidades en `firmware/ecg-device/.pio/issue108/fifo-4096/{control,instrumented}/`. En el manifiesto del nuevo ensayo se debe declarar `protocol.fifo_capacity = 4096`. El analizador contrasta esa capacidad con las identidades de los seis builds y con la telemetría de cada adquisición. Los manifiestos históricos conservan su valor implícito de 512. La variante intermedia requiere declarar 2560.

La campaña física C1–I3 del **12 de octubre de 2026** superó el gate predeclarado en las tres parejas. La evaluación posterior localiza el tiempo de envío observado en la frontera medida de la llamada síncrona MQTT publish. No localiza su causa interna ni reproduce las pérdidas históricas de #93. El apartado 11 identifica evidencias, límites y trabajo posterior. #108 queda técnicamente listo para revisión y cierre manual del diagnóstico, sin declarar solucionada la adquisición.

Las secciones de Fase 1/1B siguientes son históricas: los estados NO/PENDING y los hashes preliminares describen ese momento, no la campaña física posterior. Esta revisión no realizó nuevas capturas, cargas de firmware o intervenciones.

## Estado histórico al finalizar Fase 1

**Veredicto:** `INSTRUMENTATION_PREPARED_PHYSICAL_VALIDATION_PENDING`. Instrumentación implementada, pruebas técnicas correctas y ambos builds compilados. La aceptación de su efecto instrumental requiere el experimento físico posterior.

No se realizaron capturas físicas nuevas.
No se utilizaron electrodos.
No se localizó todavía causalmente ninguna fase.

`HISTORICAL (#93)`, `IMPLEMENTED INSTRUMENTATION`, `TESTED WITHOUT HARDWARE`, `PENDING PHYSICAL VALIDATION` y `PENDING DIAGNOSIS` son estados distintos. Esta entrega no termina la parte física de #108 ni declara solucionada la adquisición.

## 1. Fuentes, contexto y protección

Autoridad: código y configuración actuales, seguidos de [#93](issue_93_caracterizacion_ruido_discontinuidades.md), [adenda](decisiones_post_tutoria_2026-10-06.md) y [S8-07](../sprint/planSprint08_post_tutoria.md). El [contrato #94](issue_94_contrato_senal_procesamiento_inferencia.md) se consulta para identidad/reloj, sin editarlo.

Los contextos maestro y v2 del 11 de octubre se reutilizan como continuidad, sin sustituir la base actual. La v2 no está en planificación: se utiliza la copia inequívoca `Escritorio/contexto_total_TFG_para_Codex_2026-10-11_v2_corregido.md`. El maestro conserva su hash `5f5554972ee159655f5907994e40af62398c6aeaa4cb53fe584665c1c12e8bb8`.

Grafo consultado primero: en Fase 1 cubría Python/ML y no contenía main.cpp ni backend. En Fase 1B ya incluye CaptureStore, pero no sustituye la lectura del firmware y herramientas no cubiertos. Se utiliza búsqueda global y lectura de las zonas relevantes, no una reconstrucción indiscriminada del TFG. Solo hay un analogRead productivo, compartido por loop y callback cooperativo. El capturador alternativo Python/shell existe, pero no se intercambia con CaptureStore durante el experimento.

En Fase 1/1B no se abre ECG, RAW privado, MIT-BIH ni test reservado. En Fase 2 se verifica exclusivamente la evidencia privada de #108. No se recalculan #93 o sus espectros, no se alteran #85/#94/#104/#107, no se modifica ML, no se inicia #109 ni se edita memoria. Los helpers estadísticos de #93 se importan en un wrapper fuera de ML. No se ejecutan sus entradas automáticas ni su generación de informes.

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

## 5. Pruebas y compilación preliminar sin hardware — Fase 1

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

## 6. Protocolo físico congelado — especificado antes de Fase 2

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

### PRE_PHYSICAL_SMOKE_CHECK — futuro, no ejecutado en Fase 1/1B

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

## 9. Registro histórico de validaciones y límites — Fase 1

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

## 10. Auditoría histórica Fase 1B pre-hardware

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

## 11. Fase 2 — Validación física y diagnóstico

### 11.1. Fecha, procedencia y alcance

Campaña realizada por el operador el **12/10/2026**, con capturas entre las 22:06 y 23:09, hora Europe/Madrid. Revisión posterior en la rama feat/issue-108-acquisition-diagnostics, HEAD `d47e6b5403dee57d8358a9ed741a43af9d51e52f`, inicialmente limpio. Los seis registros son nuevos y se mantienen separados. Session_016/017 conservan su carácter histórico.

Se verificaron manifest, informe oficial, seis metadata y sus RAW/receipts/CSV, binarios/ELF/identidades físicos y código de publicación. Los 24 hashes de entradas del informe coinciden. Una reejecución del analizador oficial, sin modificaciones, produjo un informe idéntico byte a byte. La evaluación de localización que sigue es posterior al informe: su campo diagnosis=NOT_PERFORMED permanece intacto porque el analizador solo ejecuta el gate de efecto instrumental.

Esta revisión no conecta hardware, no carga firmware, no toma capturas adicionales, no modifica ECG, firmware, backend, analizador/gate, ML, #85/#93/#94/#107 o memoria académica. No realiza commit, push, PR, merge o cierre remoto.

### 11.2. Protocolo y condiciones ejecutados

Se conserva el protocolo predeclarado: 180 s, tolerancia backend ±1 s, diferencia emparejada ≤1 s, orden C1→I1→I2→C2→C3→I3 y parejas C1/I1, C2/I2, C3/I3. El informe verifica orden cronológico sin solapamiento, perfiles, identidad de captura y requisitos del manifiesto.

El operador confirmó reinicio previo, recepción estable y preparación de 20 s por repetición, mismo montaje/postura, movimiento mínimo, habitación, hotspot móvil y broker/backend. El portátil utilizó batería interna, sin cargador AC, con ECG por USB al mismo portátil y CaptureStore con receipts. Los tres parches permanecieron en las mismas posiciones. Antes de reflashear se desconectaron los cables del sujeto. I1 registra una reconexión manual de conectores antes de estabilizar, sin cambiar las posiciones de los parches.

Estas condiciones y la correspondencia build→firmware cargado son **declaraciones del operador**, no mediciones independientes de ambiente, reinicio o readback de flash. No se inventan logs de upload ni condiciones adicionales. El hardware sigue siendo ESP8266/D1 mini a 160 MHz, tres electrodos/un A0, ADC 0–1023 no calibrado a mV y lead desconocida. No hay ground truth clínico ni evaluación de ritmos en este experimento.

#### Smoke técnico anterior a C1 — evidencia recuperada

Las capturas privadas issue108_smoke_CONTROL e issue108_smoke_INSTRUMENTED, ambas bajo el pseudónimo issue108_smoke, verifican recepción, escritura CaptureStore e integridad RAW/receipts/CSV. Sus metadata están en `ml/data/real/metadata/issue108_smoke/`, con los mismos basenames de sesión. El análisis por captura es válido, sin incidencias ni líneas inválidas.

| Smoke | Intervalo UTC del 12/10/2026 | Mensajes RAW/recibos | Muestras | Diagnóstico |
|---|---|---:|---:|---|
| CONTROL | 19:32:14.973–19:40:06.750 | 4.578 | 88.441 | Ausente, acorde con flag0. |
| INSTRUMENTED | 19:44:43.648–19:45:13.658 | 299 | 5.402 | 299 objetos acq108/1 y 299 previous válidos. |

Ambos terminaron antes de C1, iniciado a las 20:06:18.886 UTC. No forman parte de C1–I3 ni del gate, no validan ECG ni overhead temporal y no requieren electrodos sobre el cuerpo. El protocolo exigía realizarlos sin electrodos, pero los archivos conservados no registran ni permiten confirmar retrospectivamente la ausencia de contacto corporal. Se declara esta limitación sin convertir una instrucción del protocolo en un hecho observado.

### 11.3. Identidad de los builds físicos finales

La identidad común de fuentes se mantiene: `57174c74aec08fb14bae270458555ac8f484d2791cc81b19ba31672e34352039`. Los hashes siguientes se comprobaron contra los archivos reales, identity.json y manifest. Son los builds de la campaña, **distintos de los preliminares del apartado 5**.

| Perfil | SHA-256 firmware.bin | build_id |
|---|---|---|
| CONTROL, diagnostics=false | `6761d087f2660f52f0563e6d0601b38213867042ba93228c0efe862b32144f10` | `62d6b614626d7885a82b59587909a098041d4b0849d389bef1f5a82e539d2e30` |
| INSTRUMENTED, diagnostics=true | `cde8f0db2b707095d8dd5fd3da1dbe463614fd8ba606dbb08fe8f1e23f07d05d` | `392432a86400b6d86a0e2fe4b23c545da1895afb3bf11fa84ca1092d8de3b453` |

| Recurso físico compilado | CONTROL | INSTRUMENTED |
|---|---:|---:|
| RAM estática, bytes | 38.972 | 40.364 |
| Flash informada, bytes | 397.535 | 401.527 |
| firmware.bin, bytes | 401.680 | 405.680 |

Se verificaron ambos ELF, las identidades canónicas y los seis hashes de fuentes. FIFO 512, batch 32, muestreo nominal de 200 Hz, publicación cada 100 ms, política drop-newest, QoS0/TLS y contexto cooperativo permanecen iguales. Los logs de los builds físicos terminan en SUCCESS y conservan los warnings de escape de elf2bin.py. No se recompila sobre sus directorios ni se sustituye ningún artefacto físico.

Los campos upload_performed=false y physical_validation=PENDING de identity.json describen el wrapper en el momento de compilar. No se editan para reflejar hechos posteriores. Hash local, perfil diagnóstico de RAW y declaración del operador sustentan la correspondencia, sin afirmar verificación independiente de la flash cargada.

### 11.4. Capturas y gate físico

| Repetición | Muestras | Lotes | Duración backend, s | Duración de marcas, s | Cadencia `(N−1)/T`, muestras/s | p95 dt, ms | Δdescartes | Índices omitidos |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| C1 | 34.004 | 1.767 | 180,004 | 180,008 | 188,897 | 7 | 0 | 0 |
| I1 | 32.710 | 1.796 | 180,004 | 180,631 | 181,082 | 8 | 0 | 0 |
| I2 | 32.950 | 1.764 | 180,006 | 180,009 | 183,041 | 8 | 0 | 0 |
| C2 | 34.089 | 1.791 | 180,004 | 179,977 | 189,402 | 7 | 0 | 0 |
| C3 | 34.071 | 1.791 | 180,004 | 179,954 | 189,326 | 8 | 0 | 0 |
| I3 | 32.887 | 1.798 | 180,004 | 180,034 | 182,665 | 8 | 0 | 0 |

Las seis capturas son válidas según el analizador. Duración UTC de registro y duración de marcas de muestra tienen relojes/fronteras diferentes y no se fuerzan a coincidir ni se restan para estimar latencia. El nominal sigue siendo 200 Hz. Las cadencias observadas son menores y las diferencias de número de muestras no prueban por sí solas un mecanismo causal.

| Pareja | p95_I−p95_C, ms | Descartes_I−descartes_C | Criterio predeclarado |
|---|---:|---:|---|
| C1/I1 | +1 | 0 | PASS |
| C2/I2 | +1 | 0 | PASS |
| C3/I3 | 0 | 0 | PASS |

**PHYSICAL_INSTRUMENTATION_GATE = PASS**, criteria_pass=true, issues=[]. Se aplican los criterios originales por pareja, sin promediar ni introducir nuevas métricas de aceptación. El efecto instrumental pasa este gate bajo estas condiciones/duraciones, no una validación universal de ausencia de efectos.

INSTRUMENTED presenta menos muestras y menor cadencia que CONTROL en las tres parejas. Es un contraste descriptivo compatible con impacto instrumental que este gate no excluye. No identifica por sí solo el mecanismo ni cuantifica un efecto causal aislado de la variación entre repeticiones. PASS se limita a p95 y descartes predeclarados, no acredita igualdad de cadencia ni ausencia general de impacto.

Los contadores de descartes acumulados desde arranque no son cero: C1 387→387, I1 505→505, I2 441→441, C2 707→707, C3 710→710 e I3 223→223. Lo observado es ausencia de **incremento dentro de las fronteras recibidas**, con índices consecutivos en esos registros. No cuantifica oportunidades de 5 ms nunca ejecutadas ni acredita entrega garantizada, pérdida cero o 200 Hz efectivos.

### 11.5. Distribución de fases y comprobación por intento

Se analizaron los **5.358 reportes completados observados**, manteniendo repeticiones separadas: I1 1.796, I2 1.764 e I3 1.798. La conservación FIFO, los deltas y la suma de fases respecto a total son coherentes. Todos los resultados locales reportados son OK, sin failed/not_called observados. No se convierten en ACK del broker.

En cada repetición instrumentada hay cero IDs internos ausentes, un carrier recibido sin reporte de completion posterior y un completion cuyo carrier no está entre los recibidos de la captura. Es coherente con el cache previous y las fronteras inicial/final. Ese tail no se interpreta como fallo MQTT. El primer reporte puede pertenecer a un intento anterior al inicio de recepción de la captura. No se afirma una traza exhaustiva de todos los tiempos de servicio o de red.

Tiempos en µs. Cada celda contiene mediana / p95 / máximo, con percentiles lower de #93:

| Fase | I1 | I2 | I3 |
|---|---|---|---|
| total_us | 70.653 / 90.940 / 131.744 | 70.791 / 93.179 / 1.092.481 | 69.562 / 82.330 / 145.243 |
| batch_prepare_us | 8 / 9 / 9 | 8 / 9 / 9 | 8 / 9 / 10 |
| serialization_us | 3.861 / 3.959 / 5.095 | 3.746 / 3.850 / 5.051 | 3.803 / 3.935 / 4.565 |
| publish_call_us | 66.537 / 86.853 / 127.632 | 66.811 / 89.193 / 1.087.308 | 65.483 / 78.233 / 141.294 |
| heap_snapshot_us | 163 / 211 / 250 | 163 / 210 / 250 | 163 / 211 / 250 |

Para evitar inferir concentración a partir de medias agregadas se calcularon, **por intento**, publish_fraction=publish_call_us/total_us y residual_us=total_us−publish_call_us. El residual incluye todas las otras fases y bookkeeping, no una nueva fase física aislada.

| Resumen por intento | I1 | I2 | I3 |
|---|---:|---:|---:|
| n | 1.796 | 1.764 | 1.798 |
| Fracción publish mínima, % | 82,263 | 82,116 | 83,543 |
| Fracción publish mediana, % | 94,198 | 94,367 | 94,166 |
| Fracción publish p95, % | 95,450 | 95,694 | 95,084 |
| Fracción publish máxima, % | 96,879 | 99,526 | 97,281 |
| Residual mediana, µs | 4.093 | 3.983 | 4.051 |
| Residual p95, µs | 4.221 | 4.129 | 4.175 |
| Residual máximo, µs | 5.342 | 5.310 | 4.777 |

La concentración temporal en publish se reproduce en las tres repeticiones, con residual del orden de 4 ms y máximos muy inferiores a los de publicación. Esta lectura corresponde al tiempo dentro de la envoltura, que también puede incluir ejecución de callbacks cooperativos. No separa tiempo de CPU, espera de red o cesiones.

### 11.6. Eventos correlacionados por ID y matiz de I2

Extremos relevantes, sin muestras ECG. Todos tienen attempt_epoch=0:

| Run/ID | publish, µs | total, µs | Lote | Cola antes→después | Edad antes→después, ms | Lecturas durante intento | Δdescartes |
|---|---:|---:|---:|---|---|---:|---:|
| I1/7206 | 127.632 | 131.744 | 18 | 18→23 | 89→120 | 23 | 0 |
| I2/2021 | 1.087.308 | 1.092.481 | 32 | 62→242 | 309→1.239 | 212 | 0 |
| I3/4396 | 141.294 | 145.243 | 17 | 17→27 | 89→134 | 27 | 0 |

En I2, máximos de total, publish y lecturas sí coinciden en ID 2021. **Los máximos de cola y edad no pertenecen a ese intento.** Cola posterior 326 y edad posterior 1.684 ms corresponden a ID 2455. Cola previa 326 y edad previa 1.685 ms corresponden a ID 2456. La secuencia que acumula esa cola se conserva:

| ID de I2 | publish, µs | total, µs | Lote | Cola antes→después | Edad antes→después, ms | Lecturas | Δdescartes |
|---|---:|---:|---:|---|---|---:|---:|
| 2452 | 319.038 | 323.094 | 19 | 19→63 | 97→319 | 63 | 0 |
| 2453 | 818.542 | 823.770 | 32 | 64→191 | 319→979 | 159 | 0 |
| 2454 | 711.210 | 716.520 | 32 | 191→297 | 979→1.535 | 138 | 0 |
| 2455 | 314.543 | 319.809 | 32 | 297→326 | 1.536→1.684 | 61 | 0 |
| 2456 | 29.059 | 34.255 | 32 | 326→299 | 1.685→1.552 | 5 | 0 |

Las 212 lecturas de ID2021 corresponden al intervalo completo entre beginAttempt y completeAttempt, no exclusivamente a publish_call_us. La adquisición cooperativa puede ejecutarse durante cesiones de CPU de la publicación, sin paralelismo, threads ni ISR de adquisición. El contador no localiza cada lectura dentro de una subfase, pero descarta una suspensión total de adquisición durante todo el intento. El lote seleccionado permanece en FIFO hasta que publish retorna con aceptación local. Los aumentos entre cola posterior de un intento y previa del siguiente pueden incluir lecturas fuera del scope del intento.

**EXPLORATORY SUPPORTING ANALYSIS:** se compararon los 18 intentos de mayor publish_call_us por repetición (ceil(n·0,01), desempate por epoch/ID) frente al resto. Es una exploración posterior, no un nuevo gate ni una prueba causal.

| Mediana top1 % / resto | I1 | I2 | I3 |
|---|---|---|---|
| Cola posterior | 20 / 12 | 25 / 12 | 19 / 12 |
| Edad posterior, ms | 104 / 64 | 128 / 65 | 102 / 63 |
| Lecturas durante intento | 20 / 12 | 25 / 12 | 19 / 12 |
| Cambio neto de cola | +2 / −6 | +7 / −6 | +1 / −6 |

Los top10 completos de cada repetición y los extremos por campo quedan en el suplemento privado identificado en 11.9. La comprobación utiliza cada ID, no cruza máximos de distribuciones diferentes. No se calculan p-values ni se tratan intentos sucesivos como sujetos independientes.

Errata comprobada del prompt de trabajo: en I2 el p95 de oldest_after_ms es **93 ms**, no 94. Se obtiene con lower sobre 1.764 reportes. No hay defecto del analizador ni cambio de resultados o del gate.

### 11.7. Memoria y otros servicios

I1 tiene endpoints de heap constantes de 2824 B libres, bloque mayor de 2760 B y fragmentación del 3 %. Su min_observed_free_heap=2176 B ya aparece en el primer reporte: ese acumulado desde arranque no fecha un mínimo dentro de la captura.

I2 tiene valores modales de 2824 B/2256 B/19 %. El mínimo libre de 1480 B aparece después de 2020/2452 y antes de 2021/2453, coincidiendo con algunos intentos prolongados. El bloque mínimo de 960 B también aparece después de 1908 y antes de 1909. La fragmentación máxima del 42 % corresponde a 1908 después/1909 antes, mientras publish de 1909 dura 64.270 µs, sin ser extremo. No se atribuye automáticamente el máximo de fragmentación al máximo de publicación.

I3 presenta un snapshot posterior aislado en ID 5711 con 2176 B libres, bloque de 1464 B y 27 % de fragmentación. Su publish dura 74.020 µs, fuera de los top10. Por tanto, generalmente estable no significa constante en todos los instantes.

La memoria es una **observación secundaria y posible factor concomitante**, no causa raíz demostrada. Los cambios también aparecen con publicaciones ordinarias y la fragmentación modal difiere entre repeticiones. No se inventa una violación de condiciones físicas para explicar esa diferencia ni se reconstruyen mínimos transitorios entre snapshots.

WiFi/NTP muestran p95 observado de 3 µs y mqtt_loop de 22 µs. MQTT connect conserva una sola observación por arranque: I1 693.017 µs, I2 950.431 µs e I3 1.004.771 µs. Son últimas llamadas observadas/acumulados, no una cronología completa. No se asignan a episodios durante captura solo por su magnitud.

### 11.8. Localización, alcance causal y siguiente trabajo único

```text
PHYSICAL_RUNS_COMPLETED = YES
PHYSICAL_INSTRUMENTATION_GATE = PASS
DIAGNOSTIC_EXECUTED = YES
PHASE_LOCALIZED = synchronous MQTT publish call
ROOT_CAUSE_INSIDE_PUBLISH = NOT_LOCALIZED
HISTORICAL_DROP_CAUSE = NOT_LOCALIZED
ZERO_LOSS_CLAIM = NO
EFFECTIVE_200_HZ_CLAIM = NO
```

PHASE_LOCALIZED significa **frontera dominante de tiempo transcurrido medida dentro del intento de envío**, no causa demostrada de las discontinuidades históricas de #93. La frontera incluye trabajo y cesiones, por lo que no mide exclusivamente espera inactiva.

**OBSERVED:** el tiempo de los intentos se concentra repetidamente en publish_call_us y los eventos identificados de publicación prolongada se acompañan de lecturas y acumulación de cola/edad coherentes. **INFERRED:** se localiza la espera a esa frontera medida, con la resolución disponible. **NOT DETERMINED:** reparto interno entre MQTT/copia, TCP, WiFi, BearSSL/TLS, cifrado, socket, broker y callbacks. No se ha reproducido ni identificado causalmente el origen de los descartes históricos de #93: en C1–I3 no aumentaron los contadores observados.

La frontera publish_call_us mide la lambda que invoca PubSubClient::publish, incluida su comprobación interna connected(), la consulta de recepción de BearSSL, validación de capacidad, copia de topic/payload y cabecera MQTT. La ruta principal de escritura continúa por BearSSL _write/flush→WiFiClient flush→wait_until_acked. mqttClient.loop() exterior se mide por separado. Existe espera de ACK **TCP**, sin PUBACK MQTT por QoS0. La aceptación local no acredita recepción en la aplicación backend. setSocketTimeout(2) de PubSubClient gobierna lecturas/CONNACK, no acota este write TLS/TCP. El límite de 300 ms de espera TCP reinicia su temporizador cuando hay progreso y no constituye un límite total del intento. Que exista esa ruta no demuestra qué submecanismo consumió cada espera observada.

Con esta evidencia **no se justifica escoger una mejora funcional única**. Activar setNoDelay, retirar flush o sustituir la publicación por una ruta asíncrona elegiría un submecanismo no medido y podría cambiar datos pendientes, memoria o entrega. No se propone una solución artificial para cerrar la issue.

El condicional «si existe evidencia suficiente» de #108 fue evaluado: la evidencia justifica localizar la frontera dominante, pero no discrimina una modificación funcional única. La siguiente acción acotada es una subdivisión diagnóstica, no una optimización escogida sin esa discriminación.

Siguiendo la alternativa prevista en el encargo, se propone **un único siguiente trabajo: subdividir diagnósticamente el interior de publish_call_us**, sin cambiar las políticas actuales. Medir copia/cabecera MQTT, envoltura TLS, escritura/encolado TCP y espera ACK con scopes jerárquicos ligados al intento, sin sumar duraciones anidadas como fases independientes. El objetivo es discriminar el submecanismo antes de elegir una intervención.

La única variable de ese trabajo sería la resolución instrumental interna. Riesgos: mayor coste de medición/payload y presión de heap. Acceder a fronteras internas de PubSubClient/BearSSL/TCP podría requerir patch local, fork, wrapper, flags o modificación del core, con versiones y hashes identificados. No se presupone acceso trivial ni se suman scopes anidados como tiempos independientes. Requeriría un control con la instrumentación actual frente a la nueva, condiciones/repeticiones equivalentes y el gate vigente de efecto instrumental. No es una comparación antes/después de una mejora. Solo tras localizar un submecanismo se elegiría una modificación funcional única, se declararía el invariante afectado y se preregistraría una comparación física antes/después sin prometer eficacia.

```text
BOUNDED_INTERVENTION_PROPOSED_NOT_EXECUTED = NO
FINER_PUBLISH_DIAGNOSTICS_PROPOSED_NOT_EXECUTED = YES
FUNCTIONAL_INTERVENTION_JUSTIFIED_BY_CURRENT_EVIDENCE = NO
FUNCTIONAL_INTERVENTION_EXECUTED = NO
PHYSICAL_BEFORE_AFTER_INTERVENTION = PENDING_FUTURE_WORK
```

La resolución insuficiente para una mejora concreta no invalida la localización de frontera ni debe interpretarse como root cause localizada. No se implementa aquí esa subdivisión ni se inicia #109.

### 11.9. Evidencia privada preservada y reproducción

Antes de copiar se comprobó git check-ignore -v: la regla ml/data/real/metadata/** excluye todos los destinos. Las copias son byte a byte, no versionadas, y se mantienen fuera de docs/tests. No se duplican RAW, CSV ni receipts. Se conservan manifest/report, suplemento reproducible y copias de las identidades y BIN/ELF físicos para evitar sustituirlos accidentalmente en compilaciones futuras.

| Basename lógico privado | SHA-256 |
|---|---|
| issue108_physical_manifest_20261012T211506Z.json | `eb61eab4a730e4da385334aadc47c1250a9425b75af2987973db210622394a24` |
| issue108_physical_report_20261012T211731Z.json | `2ba0376e21adbf9f7fad653c7ee0d604dd756007c6b7fa6508c89a19e0af4c34` |
| issue108_quantitative_phase_review.py | `d6a6ffd9f4d1c0dee81e24e6fa66fe86f75b6990ee7abe67970a131077403a7b` |
| issue108_quantitative_phase_review_20261012T2138.json | `8be4ded3301fbf32297b75384d2ab21f889683a3a05f70a6dd5a7fc7c6517782` |

El informe oficial conserva los 24 hashes de RAW/receipts/metadata/CSV. El suplemento solo contiene telemetría y agregados, sin muestras ECG. No se publican rutas personales absolutas, direcciones de red/hotspot, identidades personales o secretos. BIN/ELF siguen privados porque pueden incorporar configuración local.

Reproducción con rutas privadas explícitas y salidas nuevas, sin sobrescribir:

```bash
.venv/bin/python -B firmware/ecg-device/tools/analyze_acquisition_diagnostics.py --manifest '<MANIFEST PRIVADO VERIFICADO>' --output '<REPORT NUEVO FUERA DEL REPO>'
.venv/bin/python -B '<SCRIPT PRIVADO PRESERVADO>' --report '<REPORT PRIVADO VERIFICADO>' --output '<SUPLEMENTO NUEVO PRIVADO>'
```

Ambas reejecuciones de esta revisión son byte a byte idénticas a sus informes de origen. El suplemento verificó 24 cuantiles contra numpy.quantile(method="lower"). No se recalcularon #93, espectros, filtros, modelos, QRS o datos MIT-BIH.

### 11.10. Validación y cierre técnico

Pruebas pertinentes: EcgCore CONTROL/INSTRUMENTED correctos, AcquisitionDiagnostics siete escenarios por perfil, backend siete casos definidos correctos y Python **38/38 tests correctos**. Node informa un archivo de tests. Los hashes de entradas, reportes y artefactos físicos permanecen intactos. No se recompila sobre los builds conservados. El aviso de caché temporal Matplotlib y los warnings históricos de elf2bin.py se distinguen de fallos de pruebas.

Solo cambia este Markdown entre los archivos versionados. Sin RAW, CSV privados, receipts, manifest/report o binarios en el índice. Se comprueban git diff --check, status, stat y diff antes de entregar. Las copias privadas anteriores son adiciones ignoradas, no cambios de datos físicos o código ML.

**Definition of Done del diagnóstico satisfecho, técnicamente listo para revisión y cierre manual de #108.** Hay evidencias identificadas, condiciones registradas, coherencia temporal/contadores, validación software y control físico, localización de frontera y límites explícitos. La mejora queda como trabajo posterior, con subdivisión diagnóstica única propuesta antes de elegirla. No se declara adquisición corregida, pérdida cero, 200 Hz efectivos o causa interna localizada.

La auditoría final del **13/10/2026** reprodujo el informe oficial y el suplemento byte a byte, comprobó independientemente 210 valores de las tablas y volvió a ejecutar las cuatro suites nativas, los siete casos definidos del backend y los 38 tests Python, todos correctos. No recompiló los artefactos físicos. El cierre reconoce dos límites de trazabilidad: no hay readback independiente del firmware cargado ni registro corporal específico de los smoke. No invalidan el gate de C1–I3 ni se presentan como hechos verificados. La issue puede cerrarse tras integrar la documentación revisada mediante el workflow de PR/merge a develop.
