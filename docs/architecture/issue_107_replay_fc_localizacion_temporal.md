# Issue #107 — Replay, frecuencia cardíaca y localización temporal

**Fecha:** 11 de octubre de 2026. **Base local auditada:** `c526f498a858a01109b1f244623d0ddbf272a27e`.
**Rama creada desde develop limpio:** `docs/issue-107-replay-fc-localizacion-temporal`.
**Veredicto documental:** `ISSUE_107_COMPLETE_WITH_FOLLOWUPS`. **Cambios de código:** `NO CODE CHANGE`.

## 1. Alcance y estados de evidencia

Se cierran las interfaces y los casos de aceptación de las dos fuentes principales de Replay, MIT-BIH anotado y capturas propias, y de Directo físico. También se especifican la separación de referencia/predicción y los estudios posteriores de FC, compatibilidad propia/IA y episodios. Cerrar este diseño no significa que exista ya un clasificador integrado, un filtro visual, un estimador de extremos o un detector de episodios.

| Estado | Significado en este documento |
|---|---|
| `SPECIFIED` | Decisión contractual o caso de aceptación escrito, comprobable cuando se implemente. |
| `IMPLEMENTED` | Comportamiento localizado en el código de la base auditada. La lectura no acredita su prueba. |
| `TESTED` | Prueba concreta ejecutada en esta revisión, con fixture y alcance en apartado 18. |
| `PENDING` | Decisión, implementación o validación posterior. Puede coexistir con una especificación completa. |

Las decisiones de apartados 4–10, los requisitos de apartados 11–13 y los casos de apartado 15 son `SPECIFIED`. Su integración futura es `PENDING` salvo evidencia delimitada en apartados 3, 11 y 18. No se atribuye a una prueba de un helper el comportamiento de una aplicación completa.

## 2. Fuentes y decisiones conservadas

La norma es [#94, ecg_signal_inference/1.0.0](issue_94_contrato_senal_procesamiento_inferencia.md), complementada por la [adenda de tutoría](decisiones_post_tutoria_2026-10-06.md). Este documento desarrolla esa norma sin cambiar sus enums, entidades ni ejemplos históricos.

| Fuente | Papel en #107 |
|---|---|
| [#93](issue_93_caracterizacion_ruido_discontinuidades.md) | Identidad de capturas, marcas originales, pérdidas y ruido ya caracterizados. No se recalculan. |
| [#92](../ml/issue_92_protocolo_ritmos_ecg.md), [#102](../ml/issue_102_auditoria_alcance_ritmos.md) | Split congelado, grupos, alcance N/AFIB y reserva del test. |
| [#103](../ml/issue_103_dataset_desarrollo_ritmos.md) | Construcción de desarrollo y elección cerrada de 10 s. Índices de fixtures, sin abrir señal. |
| [#104](../ml/issue_104_preparacion_perfiles_ecg.md) | Identidad MLII/mV y preservación A0/ADC, filtro visual pendiente. |
| [#95](../ml/issue_95_candidatos_entorno_ritmos.md), [#105](../ml/issue_105_metodos_publicados_comparacion_propia.md) | Entradas, presupuesto global, adaptación Andreotti y gate QRS futuro. |
| [#106](../ml/issue_106_generacion_ecg_sintetica.md) | Sintéticos técnicos de desarrollo, generación posterior y Replay opcional. |
| [Plan S8](../sprint/planSprint08_post_tutoria.md), [cierre S 7](../sprint/cierreSprint07.md) | #107 es diseño, separado de #108/#109 y de la memoria académica. |

Los contextos locales maestro y v2 corregida del 11 de octubre se usan como continuidad de trabajo. No sustituyen los entregables y configuraciones versionados.

**SPECIFIED, sin nueva ejecución:** N=0 y AFIB=1, AFIB positiva. Ventanas principales completas de 10 s y 3.600 muestras, stride 10 s, origen 0 por registro, intervalos semiabiertos y pureza 100 % para la evaluación supervisada principal. 201/202 comparten grupo y split, manteniendo registros y relojes separados. No se reabren 5/10 s, G2, preparación ni resultados. No se incorporan clases adicionales al predictor. Las anotaciones de ritmos ajenos se conservan fuera de la evaluación binaria.

La exploración global de #86 fue previa al split y permanece declarada. Desde el particionado el test queda reservado, también para seleccionar ejemplos visuales o diseñar interfaces. #85 permanece congelado. Se conserva el presupuesto de #95/#105, sin consumir fits, smoke ni QRS en #107.

## 3. Estado observado y discrepancias

**IMPLEMENTED** en la base, con las líneas indicadas como evidencia de lectura. **TESTED** únicamente para los componentes y escenarios de apartado 18.

| Área / componente | Entrada, salida y comportamiento actual | Diferencia respecto al diseño |
|---|---|---|
| [Normalización backend](../../backend/src/utils/normalizeEcgMessage.js), líneas 21–28 | Payload MQTT → objeto conservado con `type`, `mode=live`, tópico y `received_at` backend. | Recepción no es adquisición. No produce SignalFragment ni ventana ML. |
| [MQTT](../../backend/src/mqtt/mqttClient.js), líneas 71–81, y [WS](../../backend/src/websocket/websocketServer.js), líneas 31–37 | Transmite el mensaje normalizado y lo entrega a capturas. | Lote no equivale a ventana ni garantiza continuidad. Sin servicio de inferencia. |
| [captureStore](../../backend/src/captures/captureStore.js), líneas 111–138, 283–323 | Payload original → RAW, filas CSV y metadata. Conserva orden, valores, índices y tiempos disponibles. El CSV sustituye `session_id` por la sesión de captura backend. | Falta identidad contractual de dispositivo/época. Validar que existe un valor no valida reloj, unidad, gaps o calidad. |
| [Firmware](../../firmware/ecg-device/src/main.cpp), líneas 501–509, y [EcgCore](../../firmware/ecg-device/lib/EcgCore/src/EcgCore.h), líneas 69–90 | `millis()` antes de `analogRead(A0)`. Índice por lectura real, incluso si FIFO la descarta. | No son 200 Hz efectivos ni una marca certificada de conversión. Oportunidades sin lectura no generan índice. |
| EcgCore, líneas 10–23 y 139–173 | IDs constantes, objetivo 5 ms, FIFO 512 y lotes hasta 32. | `session_id` no prueba unicidad de arranque. `firmware_build_id` ausente. No se modifica buffer/concurrencia. |
| [useEcgCapture](../../frontend/src/hooks/useEcgCapture.js), líneas 214–237 | API → texto CSV y nombre de sujeto/sesión. | No entrega descriptor con RAW, metadata, reloj y procedencia completa. |
| [ecgCsv](../../frontend/src/lib/ecgCsv.js), líneas 129–142, 300–357 | CSV → muestras válidas, tiempo visual monotónico, `source_time_ms` y `time_source`. Puede generar índice/tiempo. | No conserva todas las columnas de procedencia ni aplica reserva de test. Índice generado sin procedencia propia. Véase apartado 7. |
| [useEcgReplay](../../frontend/src/hooks/useEcgReplay.js), líneas 148–175, 246–309 | Carga CSV completo. Seek repuebla hasta 12.000 muestras visuales. | No hay adaptador WFDB, referencia externa, ejecución analítica ni reconstrucción causal contractual. |
| useEcgReplay, líneas 366–433 | Pausa conserva posición/buffer, restart los reinicia, velocidad reancla `performance.now()`. | Implementación de reproducción visual, sin prueba integrada de equivalencia científica. |
| useEcgReplay, líneas 450–516 | RAF entrega posiciones hasta el cursor y finaliza en el último tiempo. Un frame que supera 12.000 puede omitir muestras antiguas del buffer. | Contador reproducido no es contador analizado. EOF visual no prueba completitud científica. |
| [useEcgWebSocket](../../frontend/src/hooks/useEcgWebSocket.js), líneas 115–205, 258–265 | Recibe single/batch, acumula buffer y estadísticas. Guardas de socket descartan callbacks antiguos. | Reconectar no crea automáticamente una época contractual ni limpia todo pasado. No equivale a guarda de ejecución/modelo. |
| [ecgStream](../../frontend/src/lib/ecgStream.js), líneas 1–4, 35–118, 223–239 | Buffer 12.000, herencia batch y cortes de línea por heurísticas de continuidad. | `droppedCount` del visor es retirada de su buffer, distinto de descartes del dispositivo. No valida todo #94. |
| [App](../../frontend/src/App.jsx), líneas 36–39, 103–145 | Selecciona Directo/Replay y calcula pulso desde buffer compartido con la vista. | `lookbackMs=max(windowSeconds,10)*1000`: ventana visual 20 s cambia contexto de FC. Sin consumidor analítico independiente. |
| [EcgMonitor](../../frontend/src/components/EcgMonitor.jsx), líneas 178–245, 440–472 | Buffer → canvas según reloj visual/RAF, cortando líneas en discontinuidades. | Dibujo no es evidencia de clasificación, completitud ni equivalencia tras seek. |
| FC / filtro / anotaciones / predicciones / episodios | FC experimental en apartado 11. No se ha localizado integración del filtro visual, referencia MIT-BIH, predictor de ritmos o episodios. | Integración `PENDING`. #104 tiene un helper de política visual, no un botón ni un filtro ejecutado en la web. |

No hay bloqueo material para diseñar #107. Estas diferencias son trabajo posterior, no motivos para alterar la ciencia o ampliar ahora backend/frontend.

**OUT_OF_SCOPE OBSERVATION:** las APIs de capturas y WS carecen de autenticación propia en esta base. Esta observación no constituye un requisito ni una tarea de #107 y no acredita la seguridad de un despliegue público.

## 4. Arquitectura e interfaces lógicas — SPECIFIED

```mermaid
flowchart TD
    S[Fuente] --> A[Adaptador de fuente]
    A --> C[SignalFragment y continuidad]
    C --> V[Consumidor visual RAW]
    C --> F[Filtro visual identificado]
    F --> FV[Consumidor visual procesado]
    C --> AC[Consumidor analítico]
    AC --> P[Preparación científica]
    P --> M[Modelo]
    M --> R[Resultados identificados]
    AN[Anotaciones externas] --> AL[Alineación por soporte]
    R --> AL
```

`canvas ≠ analytical consumer`, `visual filter ≠ model preprocessing`, `UI time ≠ scientific source time` y `transport batch ≠ scientific window`. Son requisitos de integración, no un refactor realizado aquí.

| Interfaz lógica | Entrada → salida | Estado propio y guarda |
|---|---|---|
| SignalSource | Origen autorizado → muestras originales y fin conocido si existe | Contenido/identidad, época, reloj. No usa render para inventar datos. |
| SourceAdapter | Datos + descriptor → SignalFragment RAW, eventos y frontera | Última muestra entre lotes, procedencia y política de continuidad. Error de identidad detiene adaptación. |
| VisualConsumer | Fragmentos → vista RAW o derivado identificado | FPS/zoom/decimación/buffer. Su descarte no autoriza perder muestras analíticas. |
| AnalyticalConsumer | Fragmentos ordenados → InferenceWindow | Origen de rejilla, soporte/contexto, frontera, disponibilidad y ejecución. No lee canvas. |
| ScientificPreparation / Model | Ventana compatible + refs congeladas → representación / InferenceResult | Receta, representación y manifiesto resolubles. Nunca anotaciones. |
| ReferenceAlignment | ReferenceAnnotations + EvaluationTarget + resultado → comparación | Misma fuente/época/reloj/canal/soporte y contexto de ejecución. No cambia X ni clase predicha. |

No se prescribe en #107 una API HTTP nueva, FastAPI, threading, checkpoint o esquema incompatible con #94.

## 5. Adaptadores e identidad — SPECIFIED

| Fuente principal | Adaptación requerida | Procedencia y límite |
|---|---|---|
| Replay MIT-BIH | `identity.source_type=annotated_reference`. Seleccionar MLII por nombre, mV físicos según cabecera, 360 Hz, ticks de muestra originales. | Verificar manifest/split de desarrollo antes de leer contenido. Anotaciones van por ReferenceAnnotations. No cargar ni seleccionar test. 201/202 no se concatenan. |
| Replay captura | `identity.source_type=capture_replay`. A0, `ADC_count`, `lead=unknown`, marcas/índices observados y nominal declarado. | Descriptor recuperable desde CSV, metadata y RAW identificados. Si falta procedencia, null/unknown e incidencia, sin inventarla. `clinical_ground_truth=false` describe el origen, no una etiqueta de entrenamiento. |
| Directo físico | `identity.source_type=live`. Electrodos → A0 → ESP 8266 → MQTT/TLS → backend → WS → consumidores. | Separar recepción, tiempo de dispositivo y publicación. Captura opcional no cambia el origen. Reinicio/reconexión sin continuidad demostrable delimita época nueva. |

`source_kind` es un nombre conceptual del prompt. El campo canónico sigue siendo `identity.source_type`. El payload actual `source=A0` describe un canal, no el tipo de fuente.

### Matriz de campos

`REQUIRED` exige valor o, si #94 lo permite, null explícito. `OPTIONAL` significa que el valor de fuente puede faltar, **no que se omita un campo R anulable de #94**. `NOT_APPLICABLE` se representa como null en esos campos. `FORBIDDEN_TO_INFER` prohíbe rellenar por suposición. Los campos de ejecución/modelo pertenecen a sus entidades, no se añaden indiscriminadamente a SignalFragment.

| Campo canónico o equivalente | MIT-BIH Replay | Captura Replay | Directo |
|---|---|---|---|
| `source_type` / source_kind | REQUIRED: annotated_reference | REQUIRED: capture_replay | REQUIRED: live |
| `source_id` | REQUIRED: dataset/versión/registro | REQUIRED: origen local identificado | REQUIRED: flujo/origen, no solo nombre A0 |
| `capture_id` | NOT_APPLICABLE | REQUIRED: captura cualificada | OPTIONAL: null sin grabación |
| `device_session_id` | NOT_APPLICABLE | OPTIONAL: literal RAW o null | OPTIONAL: literal payload o null |
| `device_id` | NOT_APPLICABLE | OPTIONAL: fuente identificada | OPTIONAL: payload |
| `firmware_build_id` | NOT_APPLICABLE | OPTIONAL y FORBIDDEN_TO_INFER | OPTIONAL y FORBIDDEN_TO_INFER |
| `record_id` | REQUIRED: nombre cualificado | NOT_APPLICABLE | NOT_APPLICABLE |
| `subject_id` | OPTIONAL, null si fuente no lo aporta | OPTIONAL: seudónimo registrado | OPTIONAL: seudónimo aportado |
| `group_id` | REQUIRED: grupo congelado | OPTIONAL, no identidad clínica inferida | OPTIONAL, no identidad clínica inferida |
| `execution_id` | REQUIRED en ejecución/resultados | REQUIRED en ejecución/resultados | REQUIRED en ejecución/resultados |
| `signal_epoch_id` / `clock_id` | REQUIRED por registro | REQUIRED por época observada | REQUIRED por época de flujo |
| `channel.name` / `lead` | REQUIRED: MLII / MLII | REQUIRED: A0 / unknown | REQUIRED: A0 / unknown |
| `channel.unit` | REQUIRED: mV | REQUIRED: ADC_count | REQUIRED: ADC_count |
| `channel.calibration_ref` | REQUIRED: cabecera/conversión | FORBIDDEN_TO_INFER: null | FORBIDDEN_TO_INFER: null |
| `nominal_sampling_rate_hz` | REQUIRED:360 | REQUIRED:200 si declarado, null si falta | REQUIRED: valor declarado, null si falta |
| `samples.time_ticks` / source_tick | REQUIRED: índices originales | REQUIRED: time_ms observado o incidencia | REQUIRED: time_ms observado o incidencia |
| `timebase.ticks_per_second` | REQUIRED:360 | REQUIRED:1000 para millis identificado | REQUIRED:1000 para millis identificado |
| source_time | OPTIONAL: representación exacta de ticks/360 | OPTIONAL: original recuperable, nunca UI | OPTIONAL: original recuperable, nunca recepción |
| `timebase.timestamp_origin` | REQUIRED: uniform_source_reconstructed | REQUIRED: source_observed o unknown | REQUIRED: source_observed o unknown |
| `samples.source_indices` / sample_index | REQUIRED: índices de fuente | REQUIRED: originales o null con procedencia | REQUIRED: originales o null con procedencia |
| split | REQUIRED en descriptor externo: train/validation | NOT_APPLICABLE al benchmark | NOT_APPLICABLE al benchmark |
| `processing_ref` | REQUIRED:null para RAW | REQUIRED:null para RAW | REQUIRED:null para RAW |
| `model_ref` | REQUIRED en resultado de modelo configurado | REQUIRED en resultado de modelo configurado | REQUIRED en resultado de modelo configurado |

En 016/017, sujeto/sesión de metadata/CSV identifica `capture_id`. El `session_id=session_001` del RAW identifica `device_session_id`. No son intercambiables ni prueban unicidad de arranque. `firmware_build_id=null` no se rellena desde la fecha o la rama Git. Si solo se dispone del CSV, la sesión del dispositivo permanece null hasta recuperación fiable.

El CSV actual no conserva explícitamente unidad, clock/origen, device_session_id, firmware ni todos los diagnósticos. El futuro adaptador registra para cada campo su archivo/payload de origen y hash cuando proceda. Consultará RAW/metadata autorizados cuando sean necesarios, sin exigir versionar ECG privado. Un descriptor ausente no permite asumir que cualquier CSV numérico es A0 o MLII.

Comparar un Replay de captura con su Directo exige demostrar o registrar el mapeo del mismo origen, época y reloj. Igualdad de dispositivo o session_id no basta. Sin ese mapeo son señales distintas y no se acredita equivalencia contractual entre ambas vías.

## 6. Relojes, soporte y estados — SPECIFIED

MIT-BIH conserva ticks enteros de muestra, 360 ticks/s y periodo 1. Captura/Directo conservan `time_ticks=time_ms`, 1000 ticks/s y resolución 1 ms cuando la procedencia millis está identificada. Periodo uniforme=null para ADC observado. No se sustituyen marcas por `i/200`. Ni UTC backend ni NTP convierten esas marcas en conversión ADC certificada.

Se distinguen tiempo científico de datos, decisión lógica, cursor/UI y ejecución de cómputo. `decision_time=end_tick` solo cuando `data_complete_until_tick` alcanza ese final, incluso si después la ventana falla. Antes es null. Horas de emisión y tiempo de cómputo no son tiempo ECG. No se estima latencia extremo a extremo restando relojes sin sincronización demostrada.

`grid_origin_tick` se conserva por época. MIT-BIH usa 0. En el perfil genérico `device_a0_adc_identity_v1` de #104, `grid_origin_tick=null` significa que el perfil no fija un origen global; al materializar una fuente/época bajo #94 se registra y conserva su origen numérico concreto. Captura/Directo registran el anclaje recuperable al iniciar época, sin desplazarlo por lote, gap o seek. Un extracto sin anclaje compartido no promete las mismas ventanas que otro. `WindowPolicy` materializa exactamente la política temporal común en ese reloj. Diez segundos son 3600 ticks MIT-BIH o 10000 ticks millis, **no una promesa de 2000 muestras ADC**.

La frontera del adaptador declara entrega de todos los elementos disponibles con marca menor que el límite. No declara ausencia de pérdidas. Un sucesor puede cerrar una frontera anterior, pero su valor no entra al soporte `[start_tick,end_tick)`. El archivo completo cargado en Replay tampoco permite usar futuro para preparar una decisión.

Se reutilizan `InferenceWindow.availability=ready|not_ready` e `InferenceResult.status=available|unavailable`. No se crean enums invalid/rejected ni se fuerza abstención por una anotación ajena.

| Motivo de resultado #94 | Uso contractual |
|---|---|
| `warming_up` | Falta soporte/contexto inicial y la fuente puede avanzar. |
| `insufficient_data` | Cola o intervalo cerrado sin soporte suficiente. |
| `gap` | Discontinuidad conocida intersecta soporte/contexto requerido. |
| `invalid_data` | Valores, índices, tiempos o calidad técnica inválidos/indeterminados. |
| `incompatible_input` | Perfil, unidad, canal, representación o política no admitidos. |
| `source_changed` | Transición de control al cambiar fuente. |
| `reset` | Seek/reinicio/cambio de receta o modelo, distinguido en flags. |
| `inference_error` | Error de extracción/inferencia o salida no válida. |

Se conservan todas las causas en flags y la precedencia de #94: control activo, incompatibilidad, datos inválidos, gap, insuficiencia/warm-up, error del predictor. `unavailable` implica clase/scores=null. Una predicción antigua puede mostrarse como histórica con intervalo, nunca como actual.

Sin ModelManifest y artefactos configurados no se inventan referencias ni un InferenceResult válido. La aplicación podrá indicar que el predictor no está integrado. Los futuros casos de resultados usan un modelo ficticio identificado o un manifiesto real autorizado, sin ejecutarlo ahora.

## 7. CSV y procedencia temporal

**IMPLEMENTED:** ecgCsv puede derivar tiempo de publicación nominal, frecuencia nominal o fallback 100 ms. Conserva `source_time_ms` y diferencia `recorded`, `generated` y `adjusted` para la cronología de presentación. Puede crear `sample_index` a partir de filas válidas sin un indicador de su procedencia.

`ecgCsv.time_source` pertenece al parser/presentación y no equivale a `timebase.timestamp_origin` de #94, cuyo enum es `source_observed`, `uniform_source_reconstructed` o `unknown`. No existe una conversión automática `recorded` → `source_observed`: el adaptador debe verificar las marcas originales y su procedencia.

**Discrepancia IMPLEMENTED:** tras corregir un tiempo no creciente, una fila posterior puede volver a marcarse `recorded` aunque su `time_ms` siga desplazado respecto a `source_time_ms`. Tampoco un campo `time_source` ausente prueba tiempo observado. Por tanto, ni `recorded` aislado ni un índice numérico bastan para acreditar reloj/índice original.

**SPECIFIED:** el adaptador reconstruye el contrato desde las marcas originales y su procedencia verificable. Documenta posiciones RAW separadas de índices adquiridos. Índices generados no se rotulan originales. Si no existen originales, `source_indices=null` y refs a posiciones inequívocas del archivo. Ajustes visuales no reparan timestamps científicos no crecientes. Se conserva la incidencia y se delimitan épocas solo con evidencia.

| Consumidor | Reloj permitido |
|---|---|
| Visor / scheduler Replay | Cronología de presentación normalizada y performance.now, rotulada como tal. |
| Analítica / FC científica futura | Tiempo original verificado, época y ticks de fuente. generated/adjusted/unknown no habilitan análisis científico por sí solos. |
| Alineación con referencia | Mismo reloj original, canal y soporte, sin offsets UI. |
| Diagnósticos de transporte | received_at y reloj de recepción identificados, fuera de X. |

CSV sin tiempo fiable puede visualizarse, indicando la limitación, sin fabricar FC, duración de episodio o comparación científica. La duración de metadata de captureStore usa UTC de inicio/fin backend, distinta del intervalo de marcas de muestras.

## 8. Controles, asincronía, gaps y EOF — SPECIFIED

| Evento | Conservación / invalidación | Resultado exigido |
|---|---|---|
| Pause/resume Replay | Congelar frontera reproducida, conservar soporte y estado. | Sin decisiones nuevas sin avance. Un trabajo ya lanzado para ventana completa puede finalizar una sola vez. |
| Pausa visual Directo | Solo congelar vista. | Adquisición y consumidor analítico siguen independientes. |
| Velocidad 0,5x/1x/2x y lotes | Conservar RAW, reloj, índices, origen, receta y estado causal. | Procesar todas las muestras analíticas. Puede crecer latencia, nunca saltarse ventanas para alcanzar canvas. |
| Seek atrás/adelante | Nueva execution_id, invalidar respuestas, buffer analítico y estado incompatible. | Reconstruir desde época o checkpoint equivalente verificable hasta cursor. reset/warm-up, sin valores futuros. |
| Restart Replay | Nueva ejecución, época archivada y origen conservados. | Repetir desde inicio, sin mezclar final anterior con principio. |
| Cambio de fuente | Nueva ejecución/contexto, retirar referencia, canal, unidad y respuestas anteriores. | source_changed y preparación de la fuente nueva. Cubrir MIT-BIH↔captura y Replay↔Directo. |
| Cambio de modelo/receta | Nueva ejecución/configuración y estado afectado invalidado. | reset, reconstrucción compatible, sin mostrar resultados previos bajo refs nuevas. |
| Reinicio dispositivo / reconexión incierta | No confiar en session_id fijo. Nueva época conservadora si no se demuestra continuidad. | No combinar relojes ni ventanas incompletas. |
| Gap / anomalía | Conservar RAW/eventos, origen y rejilla. Invalidar soportes y estados afectados. | gap/invalid_data. Recuperar tras soporte continuo/contexto y warm-up suficientes. |
| EOF | end_of_source=true y frontera demostrable. | No crear muestras, prolongar tiempo ni completar cola. EOF no es un gap RAW. |

Seek no es gap de fuente. Sin reconstrucción verificable la analítica permanece no disponible con motivo, sin fingirla a partir de las 12.000 muestras del visor. No se implementan checkpoints aquí. Ventanas reconstruidas se identifican por su soporte y no se cuentan como nuevos sucesos ECG por volver a dibujarlas.

Una respuesta asíncrona se aplica solo si coinciden ejecución, fuente, época, reloj/canal, ventana/intervalo, política y refs de modelo/preparación/representación activas. Esta guarda también se exige a cargas de captura o anotaciones tardías. Llegadas tardías contradictorias no reescriben resultados finalizados: incidencia invalid_data y revisión/nueva ejecución identificada.

Continuidad usa eventos #94: index_gap, time_gap, invalid_timestamp, invalid_sample, epoch_boundary. Se comprueban interiores y bordes entre lotes. El perfil histórico propio `dt>15 ms` es específico de device_observed_200_v1, no umbral universal MIT-BIH. No se interpolan gaps. Para hueco abierto `(left_tick,right_tick)` y soporte `[start_tick,end_tick)`, afecta si `left_tick<end_tick` y `right_tick>start_tick`. Un gap que termina justo en inicio no invalida por sí solo el soporte posterior completo. unknown no equivale a continuous.

**Invariancia requerida:** misma fuente/época, intervalo científico, preparación, modelo y estado causal o reconstrucción equivalente → mismo input científico, con independencia del zoom, FPS, canvas, velocidad y lote visual. En inferencia determinista → misma predicción. Entorno diferente requiere tolerancias predeclaradas por artefacto según #94, sin cambio de clase. ejecución/latencia pueden diferir. Esta propiedad está `SPECIFIED/PENDING` y no se acredita con las pruebas visuales actuales.

## 9. RAW, filtro visual y entrada del predictor — SPECIFIED

RAW conserva valores, marcas, índices y origen inmutables, `representation=raw` y `processing_ref=null`. OFF selecciona RAW. ON requiere un derivado visual identificado, con relación temporal con RAW, estado/reset/contexto y unidad declarados. Si no existe filtro, FILTERED está indisponible y no se renombra RAW.

La entrada del modelo viene de `model_preprocessing_ref`, no del toggle. La referencia existente de #104 es:

```text
mitbih_mlii_identity_v1/1.0.0/sha256:46785b2f414c9c9403fd3bddf559a496b80d4aeeb5ad1e3e61957780232cda5e
```

La representación se identifica aparte. G2 conserva sus seis estadísticas congeladas, sin RR. La adaptación Andreotti añade su z-score stateless de ventana según #105, sin modificar la identidad RAW ni presentar unidades adimensionales como mV originales. Ningún camino entra automáticamente en Directo por existir offline. G1/RR sigue condicionado al gate QRS, distinto del estimador visual.

El helper select_view de #104 y sus pruebas históricas son evidencia previa del aislamiento de refs, no una integración web ejecutada ahora. El filtro final y su evaluación visual siguen `PENDING` con el procedimiento ya fijado en #104.

## 10. Referencia y predicción — SPECIFIED

ReferenceAnnotations contiene intervalos de fuente `[a,b)` con RHYTHM y procedencia. EvaluationTarget deriva elegibilidad/etiqueta para un soporte y política. Ambos circulan por un camino exterior al predictor.

**Fuera de X:** expected_label, anotaciones de ritmo/latido, split, subject/group, identidad de registro/dispositivo, pureza, motivos de exclusión, paths, tiempos absolutos y metadata privilegiada. Las reglas técnicas de aptitud necesarias para operar no consultan ritmo esperado. El soporte temporal y las refs identifican decisiones, no se convierten en características privilegiadas.

MIT-BIH permite expected junto a predicted solo para la misma fuente/época/reloj/canal y ventana. Además, la comparación identifica ejecución y refs del resultado. No se alinean por pixel, posición de render, orden de llegada o lote. Ejemplo conceptual expected=AFIB y predicted=N representa desacuerdo, no permiso para corregir la predicción.

Si expected existe y predicted está unavailable, se conserva el esperado y se registra la indisponibilidad en la cobertura/denominador aplicable. Si el modelo no está integrado, no se fabrica predicción.

Una transición, unknown u otro ritmo se conserva con intervalos y motivo, fuera de la métrica binaria pura. EvaluationTarget.eligible=false y expected_label=null cuando no hay una única clase objetivo pura. Esto no impone abstención al predictor ni lo convierte en detector de clases desconocidas. Una predicción binaria fuera del alcance no acredita pertenencia clínica.

Captura/Directo carecen de expected clínico independiente. Una salida futura será predicción experimental, sin usarla como referencia ni afirmar «tengo una arritmia». Se conserva el estado de anotación ausente, que no es por sí solo invalid_data.

## 11. Auditoría FC y consignas

**IMPLEMENTED:** [ecgPulse](../../frontend/src/lib/ecgPulse.js), líneas 3–19, 40–52, 89–132, 150–198, 214–297. Detector experimental sobre cuentas ADC, distinto de QRS clínico y del gate XQRS/G1.

| Elemento | Comportamiento actual |
|---|---|
| Contexto | Default 10 s, mínimo 2 s continuos, calidad reciente 1 s. App lo amplía con ventana visual 20 s. |
| Segmento | Solo último segmento continuo dentro de lookback. Un gap no permite reutilizar RR anteriores. |
| Picos | Máximo local, umbral min+0,65·rango, ancho 20–180 ms. Separación mínima 300 ms, reemplazo por pico más alto si demasiado próximo. |
| RR / conversión | Intervalos positivos del mismo segmento, aceptados inclusivamente 300–2200 ms. Tras RR rechazado reinicia serie, usa últimos 3 aceptados consecutivos. BPM = 60000/media_RR. |
| Rango matemático | 27,2727…–200 lpm. No garantiza que cada valor sea estimable ni clínicamente correcto. |
| Calidad | Rango mínimo 35 niveles, intervalo esperado≤20 ms, saturación≤2 o≥1021, variación media≤0,25·rango robusto. Guardas técnicas del prototipo, no criterios clínicos. |
| Tiempo | Rechaza time_source presente distinto de recorded. Ausencia del campo no prueba procedencia y recorded aislado tiene la limitación CSV de apartado 7. |
| Actualidad | Lote Directo con oldest_sample_age_ms>2200 invalida actualidad. Último pico atrasado>2200 ms anula BPM. No es latencia extremo a extremo. |
| Stale recepción | isPulseEstimateStale compara UTC recepción/ahora, >2200 ms, igualdad no stale. [StatusPanel](../../frontend/src/components/StatusPanel.jsx), líneas 83–87, solo lo aplica en Directo. |
| Ausencia | pulse_bpm=null e insufficient_data, «Sin estimación/Pendiente» en StatusPanel, líneas 196–204. Nunca FC=0. |

**TESTED:** fixtures técnicos de apartado 18 prueban varios de estos helpers, incluyendo 75 lpm, cortes, señal plana/ruidosa/saturada y stale 2200/2201. No validan límites fisiológicos, exactitud clínica, ausencia de reloj científico ni hooks integrados.

| Requisito | Estado actual / evidencia | Gap y seguimiento |
|---|---|---|
| Segmento continuo | IMPLEMENTED, ecgPulse 40–52. TESTED dentro de helpers. | PENDING integración por consumidor propio/contexto fijo. |
| Reloj fiable | IMPLEMENTED rechazo de generated/adjusted presentes. TESTED rechazo de generated y marcado/corte de continuidad de adjusted, sin prueba del estimador sobre adjusted. | PENDING validar origen original, tiempo desplazado y procedencia ausente. |
| FC ausente distinta de 0 | IMPLEMENTED y TESTED en helpers. | SPECIFIED ausencia no activa LF ni zonas. Integración de consignas PENDING. |
| HF: FC > 200 lpm | SPECIFIED por adenda. Detector no lo puede emitir con guardas actuales. | PENDING evaluación del estimador en extremos antes de cambiar límites. |
| LF: FC < 25 lpm | SPECIFIED por adenda. Detector no lo puede emitir con guardas actuales. | PENDING contexto/detección suficiente y evaluación, sin convertir ausencia en FC = 0. |
| Igualdad 200/25 | SPECIFIED: ninguna satisface su extremo estricto. | PENDING pruebas puras de fronteras, separadas de capacidad del detector. |
| FC máxima | PENDING decisión. | Jorge consulta/revisa con Roberto método y procedencia antes de computar porcentajes. No elegir 220 − edad. |
| Zonas 50–60/60–70/70–80/80–90/90–100% | SPECIFIED como referencia aproximada de tutoría. | PENDING FC máxima, fronteras compartidas, fuera de rango y presentación. Sin referencia no hay porcentaje ni zona calculados. |
| FN | PENDING CLARIFICATION. | Roberto debe definir significado y comportamiento antes de diseñarlo. No asumir falsos negativos ni HRV. |

HF/LF son aquí consignas sobre FC, no bandas de HRV ni umbrales médicos universales. No se eligen colores. Los casos de >200/<25 se especifican con **BPM inyectados ficticios** para comprobar desigualdades, sin fingir que el detector actual los produce.

**Procedimiento futuro PENDING:** Jorge preregistrará población de desarrollo, referencia temporal disponible, contexto, parámetros y métricas antes de validar el estimador. Separará errores de detección/RR/FC, disponibilidad, antigüedad, límites y ruido/gaps. Si usa anotaciones de latido, serán referencia de evaluación fuera del detector. Carlos podrá aportar revisión experta, sin convertir automáticamente capturas sin ground truth en aciertos clínicos. La evaluación de extremos usará controles técnicos identificados y, cuando exista soporte anotado autorizado, referencias de desarrollo. No se extrapolará de un fixture 75 lpm a extremos. Cambiar guardas o sustituir algoritmo requiere resultados y receta posterior, no se ejecuta aquí.

## 12. Compatibilidad propia / IA — SPECIFIED, estudio PENDING

| Dimensión | MIT-BIH principal | Captura/Directo propio |
|---|---|---|
| Canal / derivación | MLII seleccionada por fuente | A0, lead=unknown, tres electrodos y un canal |
| Unidad / calibración | mV mediante cabecera WFDB | ADC_count, sin calibración clínica mV |
| Frecuencia / reloj | 360 Hz, ticks uniformes por registro | 200 Hz nominal si declarado, millis observado/irregular |
| Gaps | Política aplicada al soporte del dataset | Pérdidas/discontinuidades ya observadas en #93 |
| Ground truth | Anotaciones de referencia | Sin anotación clínica independiente |
| Perfil #104 de predictor MIT-BIH | Compatible como fuente, aptitud por ventana | Compatibilidad no demostrada, perfil ADC de preservación |

incompatible_input es la respuesta técnica conservadora del perfil MIT-BIH ante A0/ADC, **no la conclusión final del estudio de compatibilidad requerido**.

**Procedimiento posterior**, responsable Jorge, revisión científica con Roberto y revisión experta con Carlos cuando corresponda. Con la evidencia de calidad/procedencia de #93/#104, incorporando los resultados de #108 cuando estén disponibles, y antes de presentar propia/IA como demostración aceptada:

1. Identificar captura, build si existe, canal, contexto y calidad, conservando RAW y hashes privados.
2. Medir cadencia recibida/frecuencia efectiva con intervalo y denominador declarados, estudiar marcas/índices/gaps. No confundir recepción con frecuencia exacta ADC.
3. Caracterizar amplitud, distribución, ruido y morfología en cuentas ADC. Comparar dominios separados con desarrollo MIT-BIH autorizado, sin inventar mV.
4. Proponer y justificar, si procede, calibración, filtro, remuestreo o adaptación como revisión de perfil. No se elige ninguna ahora. Transformaciones aprendidas solo con train/fold autorizado.
5. Preregistrar aceptación técnica, identidad, reloj, soporte, trazabilidad, equivalencia entre fragmentaciones, cobertura/estabilidad y coste antes de evaluar el perfil. No adjudicar cifras no medidas.
6. Distinguir incompatibilidad técnica de ausencia de ground truth. Compatibilidad técnica no mide sensibilidad, especificidad ni acierto de ritmos en el propio sujeto.
7. Registrar revisión experta y límites. Para evaluar exactitud clínica se necesitarían referencias independientes y protocolo adecuado, que hoy no existen. Si el perfil no supera sus criterios, conservar modo visual y motivo técnico, sin habilitar comparación supervisada.

**Cierre futuro comprobable:** informe y perfil identificado, criterios previos contrastados, fallos/cobertura publicados y aplicación probada en el soporte que admite. La predicción propia sigue experimental, con expected=null. No se declara compatible ahora ni se cancela esa investigación por la escala distinta.

## 13. Episodios estimados — SPECIFIED, algoritmo PENDING

El benchmark de ventanas puras 10 s no acredita inicio/final exactos ni duración clínica. Un episodio futuro es una agrupación de resultados predichos identificados, no copia de la anotación de referencia ni suma de latencias de ejecución.

| Campo semántico mínimo | Significado requerido |
|---|---|
| predicted_class | Clase del mapping del modelo que sustenta la estimación. |
| start_tick | Inicio estimado en reloj original, con regla de estimación identificada. |
| end_tick | Final estimado exclusivo. Para estimación cerrada debe ser>start_tick. Sin final determinado no fingir duración final. |
| duration | Para episodio cerrado:(end_tick−start_tick)/ticks_per_second, unidad segundos y cobertura temporal declaradas. |
| Procedencia suficiente | source_ref, signal_epoch_id, clock_id/escala, canal, execution_id, mapping y refs modelo/preparación/representación/política. Impide mezclar recorridos. |

episode_id, support_window_ids, state, close_reason y gap_boundary son campos adicionales a estudiar, no API final. Se requerirá trazabilidad recuperable a ventanas aunque su forma de serialización siga pendiente. Si se permite solapamiento futuro, duración no suma soportes superpuestos. Las fronteras serán estimadas según la regla y resolución/cadencia declaradas, sin precisión clínica implícita de 10 s.

**Reglas cerradas:** conservar transiciones y cronología fuera de la métrica pura. No unir episodios a través de gaps, fuentes, épocas, recetas o ejecuciones distintas. Seek invalida estado dependiente del recorrido anterior. Referencia y episodios predichos permanecen separados. Respuestas tardías solo contribuyen con las guardas de apartado 8.

**PENDING:** persistencia para abrir/cerrar, cadencia de aplicación, número de ventanas, umbral, hysteresis/smoothing, tratamiento de abstenciones/ajenos/transiciones, matching temporal, tolerancias, latencia máxima y final abierto en EOF. No se interpreta una abstención como N ni se atraviesa un gap para mejorar una gráfica. Sin política de EOF no se fabrica cierre.

**Estudio posterior**, Jorge en integración/evaluación S9–S10, antes de congelar episodios: preregistrar agregación y evaluación con intervalos anotados de desarrollo, sin seleccionar reglas en test. Un piloto se declarará exploratorio. Definir emparejamiento de episodios y denominadores evaluables, informar error de inicio/final/duración, latencia identificando reloj, cobertura, falsas alarmas, omitidos, fragmentación, fusión, gaps y abstenciones, por grupo. Referencia unknown/ajena no se convierte en normal para el denominador. Describir oportunidades no evaluables y su tiempo. macro-F1 de ventanas no sustituye métricas de episodios. No se ejecuta este estudio en #107.

## 14. Fixtures identificados

### Referencia de desarrollo — identidad verificada, casos SPECIFIED/PENDING

Selección desde split congelado e índices JSONL ya persistidos, por orden determinista de registro y comienzo dentro de cada caso. No por curvas, predicciones o ejemplos «buenos». Solo se consultaron metadata/intervalos/índices de desarrollo, no valores ECG.

Todos usan MLII/mV, 360 ticks/s y soporte semiabierto. Los índices son locales, no se copian a este entregable.

| Fixture | record_id / group_id / split | Intervalo ticks y finalidad |
|---|---|---|
| I107-F-N | 100 / mitdb_subject_100 / train | [3600, 7200), N puro, decisión completa y comparación expected/predicted. |
| I107-F-AF | 203 / mitdb_subject_203 / validation | [3600, 7200), AFIB puro. Caso de desacuerdo/indisponibilidad, sin inferir ni entrenar ahora. |
| I107-F-TR | 201 / mitdb_subject_201_202 / train | [169200, 172800), N hasta 171815 y AFIB desde 171815. Conservación de transición, eligible=false aunque calidad técnica pass. |
| I107-F-EOF | 100 / mitdb_subject_100 / train | Candidata [648000,651600), soporte real [648000,650000). Cola incompleta, decision_time=null, insufficient_data. |

Rutas locales completas de los índices: `ml/data/processed/rhythm_v1/development_build_v1/main_index.jsonl`, `windows.jsonl` e `intervals.jsonl` en el mismo directorio. Las líneas siguientes son numeradas desde 1 y permiten localizar cada objeto sin abrir señal.

| Fixture | window_id existente | Línea del índice |
|---|---|---|
| I107-F-N | `0da78659cfa334653f6474ffd3fe3d4e089ab1a65704838e8ee134b353965ca4` | main_index:361, windows:364, intervals:1 |
| I107-F-AF | `5de052686c887991b0446237b11e4914e7d643019c8a54cc586828d9ce266018` | main_index:9541, windows:11840, intervals:20 |
| I107-F-TR | `8bc1c0af555ba812d273025eb810e609cb570081abed93244db84373163a64ff` | windows:10678, intervals:18 |
| I107-F-EOF | `e83a56251eae8553cbb73ed765aeb1363a25036cc8210c419e0a5a57164e0b1d` | windows:543, intervals:1 |

El primer N puro comienza en 3600 porque el candidato [0, 3600) contiene [0, 18) sin etiqueta y no es elegible para la evaluación pura (windows:363). Eso no significa que falle su calidad técnica ni que el predictor pueda conocer esa etiqueta para abstenerse.

Split leído únicamente como metadata: [rhythm_protocol_v1.json](../../ml/data/splits/mitbih_original/rhythm_protocol_v1.json), SHA-256 de bytes `28459b8816b6fd50f7a2c4d0860001f6488f4273b93f7c99b9f814311807af6c`. No se emplea su contenido científico de test.

Identidad local de Fase A: `345a1bc1730f6f1f847fae8e99fa1d51778b04358f295a49a608f7a84aed39cd`, [manifiesto](../../ml/data/manifests/rhythm_development_build_v1.json). SHA-256 de bytes del manifiesto: `22e5a08a7bcd01e95cb4ccd105bc4e886f749cab5c80f28a1a841f31e4841607`. Los hashes de los índices de `development_build_v1` coinciden con su manifest:

| Índice local | SHA-256 |
|---|---|
| main_index.jsonl | `9b3163298bca54c3d5c2479ea002604cdc99ebb64e045d1e2203083815a1c3d5` |
| windows.jsonl | `677f301569ad9ef3ba849153e5096ea5ff888e532dc4f63eb74f4bcb33c13e3f` |
| intervals.jsonl | `a3220b88fa732e11827e46f763f972d42fb9d5c97a02f7ed84684f3c6fd0f1b0` |

La verificación de índices identifica soporte existente, no es nueva evaluación de modelo/calidad ni reproducción de construcción. La pertenencia train/validation es requisito previo a una futura carga. No se accedió a archivos de señal ni anotaciones del test para esta selección.

### Capturas y fixtures técnicos

I107-F-C16 y C17 referencian session_016 principal y session_017 contraste de #93. Sujeto local subject_001, sin split supervisado. C16: índices 4502–20175 y marcas 27744–111195 ms. C17: 11002–45451 y 61958–243822 ms. Extremos de muestras inclusivos, **no intervalos de ventana**. RAW SHA-256 C16: `fb4a27371e0af9fb5e70986329912410fad37b4a696322c08a2958c9331c7728`. C17: `8d2fa9008da08559df7bcb19c046736b8de4a802683fc4756eda1229a7d6bcfe`. Evidencia documental ya existente, no nuevas pruebas sobre estas capturas ni lectura de RAW privado.

I107-F-U agrupa fixtures mínimos futuros en memoria: fragmentos/CSV con tiempo observado, ausente y no creciente, índice original o generado, lotes alternativos, gap en frontera, EOF, metadata ficticia split=test, respuesta con ejecución/intervalo/modelo incorrectos y BPM 25/200/20/205/null. Sus identidades ficticias no representan sujetos ni una señal AFIB generada. Sin nuevos archivos/tests ni McSharry.

I107-F-EX identifica los fixtures **existentes** de las suites de apartado 18. Su ejecución técnica no valida el generador #106 ni un ECG clínico. Directo se especifica con fragmentos técnicos, no una nueva captura física.

## 15. Casos de aceptación comprobables — SPECIFIED

Todos los casos tienen `status=SPECIFIED` y ejecución integral `PENDING`. **21 especificados, 0 implementados integralmente, 0 probados integralmente, 21 pendientes de integración/validación.** Algunas piezas están IMPLEMENTED/TESTED según apartados 3/18, sin promover por ello todo el caso. Variantes relacionadas se agrupan, sin inflar el recuento.

**Campos comunes:** evidence=sección normativa citada + resultado futuro identificado, hoy sin evidencia de ejecución integral. follow-up=trabajo de integración de apartado 17, salvo decisión pendiente expresamente indicada. Cada bloque define objective, source, precondition, action, expected, invariants y fixture. No se reutilizan A01–A21 de #94.

### I107-AC01 — Fuentes MIT-BIH y referencia externa

**Objetivo/fuente:** cargar N y AFIB de desarrollo. **Precondición:** split/descriptor autorizados y fuente identificada. **Acción:** adaptar F-N/F-AF y entregar señal y anotaciones por caminos distintos. **Esperado:** MLII/mV/360 ticks, soporte original y expected por intervalo, sin expected/identidad/split en X. **Invariantes:** apartados 5–6/10. **Fixture:** I107-F-N/F-AF. **Evidence/follow-up:** apartados 5/10, futuro adaptador de referencia.

### I107-AC02 — Reserva del test antes de lectura

**Objetivo/fuente:** impedir carga de test en Replay de desarrollo. **Precondición:** descriptor técnico ficticio split=test. **Acción:** solicitar adaptación. **Esperado:** denegación previa a cualquier acceso de contenido, sin ventana ni anotación real. **Invariantes:** apartado 2. **Fixture:** I107-F-U. **Evidence/follow-up:** apartado 5, futura guarda comprobada con spy/mock, nunca abriendo test real.

### I107-AC03 — Captura e identidad sin equivalencias inventadas

**Objetivo/fuente:** Replay ADC. **Precondición:** descriptor C16/C17 o equivalente técnico con capture_id y sesión device distintos. **Acción:** importar y resolver procedencia, también CSV sin RAW recuperable. **Esperado:** A0/ADC_count/unknown, índices/tiempos originales, device_session_id literal o null, nunca MLII/mV/expected clínico. **Invariantes:** apartados 5/7. **Fixture:** I107-F-C16/C17 como referencias, F-U para pruebas. **Evidence/follow-up:** apartado 5, adaptador de captura.

### I107-AC04 — Directo y épocas

**Objetivo/fuente:** A0 vivo. **Precondición:** fragmentos técnicos single/batch y reinicio o reconexión incierta. **Acción:** entregar y separar época. **Esperado:** tiempo observado conservado, sin 200 Hz efectivos asumidos, nueva época si no se demuestra continuidad, recepción fuera del reloj científico. **Invariantes:** apartados 6/8. **Fixture:** I107-F-U. **Evidence/follow-up:** apartados 5/8, futuro adaptador live.

### I107-AC05 — CSV observado, generado, ajustado y desconocido

**Objetivo/fuente:** conservar procedencia. **Precondición:** CSV mínimo con tiempos ausentes/no crecientes y fila recorded cuyo tiempo normalizado sigue desplazado. **Acción:** parsear para vista y adaptar desde original. **Esperado:** separar relojes/índices, no análisis científico desde tiempos corregidos/generados o procedencia desconocida. **Invariantes:** apartado 7. **Fixture:** I107-F-U/F-EX. **Evidence/follow-up:** apartados 7/18, futura recuperación original.

### I107-AC06 — Expected frente a predicted y respuestas inválidas

**Objetivo/fuente:** comparación trazable MIT-BIH. **Precondición:** resultado ficticio y expected para la misma ventana. **Acción:** parametrizar expectedN/predictedN, expectedAFIB/predictedN, expected+unavailable y respuesta con ejecución antigua, intervalo o modelo distintos. **Esperado:** acuerdo/desacuerdo/indisponibilidad sin corregir el modelo, descarte de respuestas incompatibles, conservación de referencia/denominador. **Invariantes:** apartados 8/10. **Fixture:** I107-F-N/F-AF/F-U. **Evidence/follow-up:** apartado 10, alineador.

### I107-AC07 — Transiciones, ajenos, unknown y ausencia de expected

**Objetivo/fuente:** representar límites de evaluación. **Precondición:** transición F-TR y variantes técnicas ajeno/unknown/captura/live. **Acción:** construir EvaluationTarget y presentar resultado ficticio si existe. **Esperado:** eligible=false fuera del soporte puro, referencias conservadas, ninguna etiqueta convertida a N. Captura/live sin expected. No imponer unavailable por anotación fuera del scope. **Invariantes:** apartado 10. **Fixture:** I107-F-TR/F-U. **Evidence/follow-up:** apartado 10, alineador/evaluación.

### I107-AC08 — Pause/resume y pausa de vista Directo

**Objetivo/fuente:** no alterar soporte. **Precondición:** ejecución estable y trabajo de ventana ya lanzado. **Acción:** pausar/reanudar Replay o congelar vista live. **Esperado:** Replay sin nuevas decisiones sin avance, trabajo previo a lo sumo una vez. En live sigue adquisición/analítica. **Invariantes:** apartado 8. **Fixture:** I107-F-U. **Evidence/follow-up:** apartado 8, controlador analítico.

### I107-AC09 — Velocidad y fragmentación

**Objetivo/fuente:** equivalencia Replay/live. **Precondición:** mismo soporte/receta/modelo y estado equivalente, con mapeo de origen/época/reloj demostrado si se comparan vías. **Acción:** 0,5x/1x/2x y lotes 1/10/32 manteniendo orden. **Esperado:** mismas ventanas, aptitud e inputs, predicciones iguales para modelo determinista, sin omisiones analíticas. **Invariantes:** apartados 5/8. **Fixture:** I107-F-U/F-N. **Evidence/follow-up:** apartado 8, pruebas de consumidor independiente.

### I107-AC10 — Seek y restart

**Objetivo/fuente:** reconstrucción causal Replay. **Precondición:** fuente/época archivada y configuración identificada. **Acción:** seek atrás/adelante o restart. **Esperado:** nueva ejecución, respuestas/estado anterior invalidados, reconstrucción hasta cursor sin futuro ni gap RAW ficticio. Si falla, indisponibilidad explícita. **Invariantes:** apartado 8. **Fixture:** I107-F-U/F-N. **Evidence/follow-up:** apartado 8, reconstrucción sin implementar checkpoints en #107.

### I107-AC11 — Cambio de fuente/configuración y asincronía

**Objetivo/fuente:** evitar mezcla. **Precondición:** carga/predicción pendiente. **Acción:** MIT-BIH↔captura, Replay↔live, cambio de modelo/receta y llegada tardía. **Esperado:** nuevos contextos/ejecución, retirada de expected anterior, rechazo de respuestas incompatibles. **Invariantes:** apartados 8/10. **Fixture:** I107-F-U. **Evidence/follow-up:** apartado 8, guardas de ejecución.

### I107-AC12 — Gap, bordes y recuperación

**Objetivo/fuente:** preservar pérdida real. **Precondición:** gap interno, entre lotes, que cruza frontera o termina justo en inicio. **Acción:** construir soportes con política identificada. **Esperado:** no interpolar, invalidar soportes afectados y mantener rejilla. Recuperar solo con contexto continuo suficiente. **Invariantes:** apartados 6/8. **Fixture:** I107-F-U. **Evidence/follow-up:** apartado 8, evaluador de continuidad.

### I107-AC13 — EOF completo/incompleto

**Objetivo/fuente:** no inventar soporte. **Precondición:** frontera conocida o cola F-EOF. **Acción:** finalizar lector. **Esperado:** decisiones completas solo hasta frontera, cola insufficient_data y decision_time=null si no alcanza final. Sin nueva muestra/gap ni cierre ficticio de episodio. **Invariantes:** apartados 6/8/13. **Fixture:** I107-F-EOF/F-U. **Evidence/follow-up:** apartado 8, EOF del adaptador.

### I107-AC14 — Vista, filtro y predictor independientes

**Objetivo/fuente:** invariancia de ciencia. **Precondición:** RAW y receta fija, filtro visual inexistente o futuro identificado. **Acción:** toggle/zoom/FPS/tamaño canvas/ventana visible. **Esperado:** FILTERED indisponible si no existe, nunca RAW renombrado, preparación/input/predicción científica invariantes. FC futura usa contexto propio. **Invariantes:** apartados 8/9. **Fixture:** I107-F-U. **Evidence/follow-up:** apartados 3/9/11, separación de consumidores y filtro futuro.

### I107-AC15 — FC disponible e insuficiencia/calidad

**Objetivo/fuente:** FC experimental ADC. **Precondición:** fixture continuo con tiempo fiable o RR insuficientes/planitud/saturación/ruido. **Acción:** estimar con receta identificada. **Esperado:** disponible solo bajo sus guardas, de otro modo null y motivo, sin promesa clínica. **Invariantes:** apartado 11. **Fixture:** I107-F-EX/F-U. **Evidence/follow-up:** apartados 11/18, evaluación del estimador fuera del visor.

### I107-AC16 — FC, gaps, tiempo y stale

**Objetivo/fuente:** no rescatar FC antigua. **Precondición:** gap, tiempo generated/adjusted/unknown/desplazado o recepción atrasada. **Acción:** avanzar cursor/flujo. **Esperado:** usar solo último segmento fiable, no RR previo al gap ni reloj UI científico. Stale recepción solo en live, distinguirlo de actualidad de datos. **Invariantes:** apartados 7/11. **Fixture:** I107-F-U/F-EX. **Evidence/follow-up:** apartado 11, procedencia/estimador.

### I107-AC17 — Fronteras HF/LF y ausencia

**Objetivo/fuente:** desigualdades de consignas. **Precondición:** BPM ficticios válidos 25/200/20/205 o null. **Acción:** evaluar requisitos lógicos. **Esperado:** HF solo>200, LF solo<25, igualdad no activa extremo, ausencia no se transforma en 0/LF. **Invariantes:** apartado 11. **Fixture:** I107-F-U. **Evidence/follow-up:** apartado 11, pruebas de lógica separadas del detector.

### I107-AC18 — FC máxima, zonas y FN pendientes

**Objetivo/fuente:** no inventar parámetros. **Precondición:** FC máxima/FN sin aclaración. **Acción:** solicitar porcentaje/zona/consigna. **Esperado:** referencia pendiente sin porcentaje calculado ni lógica FN/fórmula/colores elegidos. **Invariantes:** apartado 11. **Fixture:** I107-F-U. **Evidence/follow-up:** apartado 11, decisión con Roberto antes de implementación.

### I107-AC19 — Episodios consecutivos y cambios N↔AFIB

**Objetivo/fuente:** localización estimada trazable. **Precondición:** política de agregación futura preregistrada y resultados ficticios consecutivos. **Acción:** agrupar y cambiar N→AFIB→N. **Esperado:** clase, soporte, inicio inclusivo y final exclusivo, duración por ticks y ventanas recuperables. Sin exactitud clínica implícita. **Invariantes:** apartado 13. **Fixture:** I107-F-U. **Evidence/follow-up:** apartado 13, política y evaluación de episodios.

### I107-AC20 — Episodios, discontinuidad/abstención/ajenos/EOF

**Objetivo/fuente:** no ocultar falta de soporte. **Precondición:** recorrido con gap, unavailable, otro ritmo, transición o EOF. **Acción:** aplicar política futura identificada. **Esperado:** nunca unir a través de gap, ni unavailable/ajeno como N por defecto. Preservar incertidumbre. Sin política EOF aprobada no fabricar final/duración. **Invariantes:** apartado 13. **Fixture:** I107-F-TR/F-EOF/F-U. **Evidence/follow-up:** apartado 13, reglas pendientes y validación.

### I107-AC21 — Episodios y ejecuciones distintas

**Objetivo/fuente:** impedir mezcla de recorridos. **Precondición:** episodio estimado y respuesta pendiente. **Acción:** seek, nueva execution, cambio fuente/modelo y respuesta tardía. **Esperado:** invalidación/archivo identificado, ninguna unión entre contextos ni duración derivada de canvas. **Invariantes:** apartados 8/13. **Fixture:** I107-F-U. **Evidence/follow-up:** apartado 13, agrupador y guardas futuros.

## 16. Matriz de madurez y límites

| Área | SPECIFIED | IMPLEMENTED actual | TESTED en esta revisión | PENDING |
|---|---|---|---|---|
| Captura/CSV | apartados 5/7 | Preservación parcial y parser (apartado 3) | Helpers CSV/captura, apartado 18 | Descriptor completo y recuperación de procedencia |
| Replay propio | apartados 5–8 | Visor CSV, controles y buffer (apartado 3) | Parser/continuidad pura, no hook | Semántica analítica, seek causal/guardas |
| Replay MIT-BIH | apartados 5/10/14 | Sin integración web localizada | Ningún adaptador WFDB ejecutado | Adaptador y alineación con referencia |
| Directo | apartados 5/8 | MQTT/WS y visor (apartado 3) | Normalización/captura técnica, no transporte real | Épocas/continuidad/consumidor contractual |
| RAW/filtro/model input | apartado 9 | Helper #104 existente y vista RAW | Sin volver a ejecutar tests #104 | Filtro y separación web completa |
| Inferencia / expected | apartados 6/10 | Sin predictor web integrado | Ningún modelo evaluado | Conexión a manifiesto/modelo congelado |
| FC | apartado 11 | Detector experimental ADC | Helpers apartado 18 | Independencia UI, origen temporal y extremos |
| FC máxima/zonas/FN | apartado 11 requisitos/procedimiento | No acreditado | Sin pruebas de zonas/consignas | Decisiones y aceptación futura |
| Propia/IA | apartado 12 | Perfil ADC de preservación #104 | Estudio no ejecutado | Compatibilidad técnica y evaluación independiente |
| Episodios | apartado 13 | Sin agrupador final | Sin evaluación de episodios | Política, algoritmo y evaluación |
| Sintéticos | apartados 2/17 | Generador #106 no implementado | Fixtures técnicos no son generador | Mínimo #106 posterior, Replay opcional |

Hay límites científicos ya conocidos: muy pocos sujetos AFIB, dependencia de 203, benchmark puro diferente de recorrido continuo y dominio propio sin anotación. Los fixtures no amplían soporte poblacional. El diseño no promete diagnóstico, superioridad de modelos ni validación clínica por revisión visual.

## 17. Seguimientos y momento de resolución — PENDING

No se crean nuevas issues ni se cambian prioridad, presupuesto o backlog. Se enlaza trabajo posterior ya previsto.

| Seguimiento | Responsable / momento | Evidencia de cierre posterior |
|---|---|---|
| Integrar adaptadores, consumidor analítico, referencia, guardas y reconstrucción | Jorge, integración Replay/Directo S9, tras aprobar este diseño | Casos apartado 15 ejecutados con refs/fixtures y sin utilizar el test reservado |
| Elegir/probar filtro visual | Jorge, estudio S9 de #104 | Receta, retardo/estado/gaps y comparaciones técnicas predeclaradas |
| Evaluar FC, extremos y tiempo original | Jorge, FC S9 antes de activar consignas | Criterios previos, referencias, cobertura/errores y contexto independiente |
| FC máxima/zonas y FN | Roberto aclara/revisa, Jorge documenta antes de implementar | Método/procedencia, fronteras/estados y aclaración FN, sin intuición |
| Estudiar perfil propio/IA | Jorge con revisión Roberto/Carlos, S9–S10 con evidencia #93/#104 e incorporación de #108 cuando esté disponible | apartado 12, informe, perfil y criterios técnicos, sin aciertos clínicos inventados |
| Agregación/evaluación de episodios | Jorge con revisión científica, S9–S10 antes del freeze pertinente | Política preregistrada y métricas temporales por grupo, apartado 13 |
| Sintéticos mínimos #106 | Jorge, S9, separadamente de las dos fuentes Replay | mcsharry_constant_rr_technical_v1, TECHNICAL_TESTS, SYNTH_MODEL_Z/model_z_unit y technical_periodic_pqrst, model_class_id=null |

Los sintéticos no se mapean a N/AFIB ni son ground truth clínico. No se añade un valor al enum de #94 para ellos. Su Replay requiere una decisión de versionado si se elige integrarlo, y sigue opcional. Augmentación y AFIB sintética permanecen deshabilitadas según #106. No se inicia aquí ese generador ni #108/#109.

## 18. Verificaciones de esta entrega

### Preflight Git y exploración

**TESTED, comprobación técnica:** develop limpio, HEAD igual a base y referencia local origin/develop, ahead/behind 0/0. No commits posteriores a la instantánea conocida. Se creó la rama local autorizada, inicialmente en el mismo HEAD. La carpeta .git requirió autorización del sandbox para crear la referencia local. No se hizo fetch ni se verificó el remoto real actualizado.

Se consultó el grafo primero, conforme a AGENTS.md. La vista disponible cubre Python de ML y las consultas de componentes frontend no devolvieron nodos. Se continuó con inventario/búsqueda/lectura del código sin presentarla como ejecución.

### Pruebas existentes ejecutadas

Node v22.23.1. No instalaciones. Fixtures técnicos ya existentes, sin datos privados ni ECG de test.

| Comando | Fixture y resultado | Alcance TESTED y límite |
|---|---|---|
| `node frontend/src/lib/runTests.js` | F-EX en memoria, 21/21, 0 fail/skipped. 5 CSV, 3 estado runtime, 3 política UI, 10 stream/pulse. | Parser, herencia/continuidad, límite visual, playout puro y guardas FC en esos fixtures. No React/DOM/canvas/RAF reales, seek/speed integrados ni modelo. |
| `node backend/test/ecgCapture.test.js` | JSON mínimo y archivos temporales eliminados en /tmp, 5/5. | ADC/cero, CSV, herencia/orden RAW, normalización y JSON inválido. No MQTT/TLS/WS/API físicos, ausencia de pérdidas ni contrato completo. |

Total de casos con desglose: **26/26 correctos**. También se invocó el runner `node --test backend/test/ecgCapture.test.js`, que informó un archivo correcto. No se cuenta como un caso adicional ni validación de integración. Pruebas firmware leídas, no ejecutadas. Pruebas científicas anteriores no se vuelven a ejecutar ni se presentan como nuevas.

### Validación estática y protección

Se comprueban enlaces locales versionados, estructura/IDs de los 21 casos, presencia de los campos exigidos, marcadores de estado, ausencia de secretos/datos añadidos y whitespace. Como el documento nuevo es untracked, se revisa además con `git diff --no-index --check /dev/null docs/architecture/issue_107_replay_fc_localizacion_temporal.md`. Se revisan el diff completo del archivo nuevo y el status, además de `git diff --check`, `git diff --stat` y `git diff`. Un diff normal de untracked no aparece hasta incluirlo explícitamente, no se omite esa revisión. Resultado: 29 enlaces locales correctos y 21 casos con IDs únicos y campos completos. Markdown equilibrado y sin whitespace. git diff --check termina en 0. La comprobación no-index no informa errores de whitespace y termina en 1 por la diferencia con /dev/null, esperada para un archivo nuevo. El diff completo añade únicamente este documento y conserva todos los archivos versionados.

```text
dataset added: NO
model added: NO
secret added: NO
reserved test signal accessed: NO
reserved test annotations accessed: NO
reserved test materialized: NO
reserved test used for fixture selection: NO
reserved test split metadata inspected: YES
split modified: NO
#85 modified: NO
#104 / G2 / results modified: NO
firmware modified: NO
memory modified: NO
dependency installed: NO
training fits: 0
smokes: 0
QRS runs: 0
new model evaluations: 0
synthetic executions: 0
commits: 0
pushes: 0
PRs: 0
merges: 0
remote issue changes: 0
```

Solo se inspeccionaron metadata congelada del split y los índices/intervalos de desarrollo para identidad de fixtures. No se regeneraron splits ni derivados, no se leyeron señales para diseño y no se abrió RAW propio. Ejecutar fixtures unitarios existentes no constituye ejecutar #106.

## 19. Definition of Done documental de #107

| DoD | Estado | Evidencia | Pendiente posterior |
|---|---|---|---|
| Matriz de interfaces | SPECIFIED, cumplido documental | apartados 4/5 | Integración de adaptadores |
| Casos comprobables | SPECIFIED, cumplido documental | apartado 15, 21 casos parametrizados | Ejecución integral |
| Procedencia | SPECIFIED y metadata de fixtures verificada | apartados 5/7/14 | Recuperación completa de fuentes en aplicación |
| Estados | SPECIFIED, enums vigentes | apartados 6/8/16 | Emisión/integración |
| Vínculo #94 y adenda | SPECIFIED, cumplido documental | apartado 2, referencias canónicas | Ningún cambio normativo requerido aquí |
| Separación SPECIFIED/IMPLEMENTED/TESTED/PENDING | Cumplido documental | apartados 1/3/15/16/18 | No equiparar helpers a casos integrales |
| RAW/FILTERED/model input separados | SPECIFIED, cumplido documental | apartado 9, #104 intacto | Filtro/integración visual |
| MIT-BIH Replay diseñado | SPECIFIED, cumplido documental | apartados 5/10/14, fixtures de desarrollo | Adaptador sin test reservado |
| Captura Replay y Directo diseñados | SPECIFIED, cumplido documental | apartados 5–8, identidad/reloj explícitos | Implementación completa |
| Sintético separado | SPECIFIED, cumplido documental | apartado 17, no enum nuevo ni clases clínicas | #106 posterior, Replay opcional |
| Procedimiento FC máxima | SPECIFIED, cumplido documental | apartados 11/17 | Decisión con Roberto y zonas |
| Procedimiento de evaluación del estimador | SPECIFIED, cumplido documental | apartados 11/15, auditoría y guardas | Extremos/contexto/reloj y métricas |
| Procedimiento propia/IA | SPECIFIED, cumplido documental | apartados 12/17, aceptación futura definida | Estudio de dominio, no solo incompatible_input |
| Procedimiento episodios | SPECIFIED, cumplido documental | apartados 13/15/17 | Política/matching/evaluación |
| Ausencia de promesas clínicas | Cumplido documental | apartados 10–13/16 | Ground truth independiente si cambia objetivo |

El diseño permite continuar la integración y los estudios posteriores con pendientes identificados, responsables y gates. No acredita esos productos futuros como terminados. Esta entrega no cierra #107 remotamente. Siguiente paso seguro: revisión humana del documento antes de versionarlo y, después, continuar por las issues ya planificadas sin alterar las restricciones.
