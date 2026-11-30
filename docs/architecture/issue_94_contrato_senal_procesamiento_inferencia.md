# Issue #94 — Contrato común de señal, procesamiento e inferencia

**Contrato:** `ecg_signal_inference`, revisión **1.0.0**. Fecha: 29/09/2026.
**Estado:** especificación para revisión; no implementada. Base: `develop`, `a5b4274e3e9ea15fcca2c939a821352fbdfc3631`, con #92 y #93 integrados.

**Nota posterior, 7 de octubre de 2026:** la [adenda post-tutoría del 6 de octubre](decisiones_post_tutoria_2026-10-06.md) precisa el alcance futuro: Replay con MIT-BIH y capturas propias como fuentes principales, sintéticos como recurso de desarrollo con Replay opcional, filtro visual requerido y estudio de episodios y FC/zonas. HF/LF/200/25 ya están aclarados como extremos de FC en lpm. FN y la obtención de FC máxima siguen pendientes. El texto que sigue conserva íntegra la especificación 1.0.0 de septiembre y su contexto, incluidas las cuestiones entonces abiertas. La adenda no modifica formatos implementados ni convierte los ejemplos o A01–A21 en tests ejecutados.

## 1. Alcance y fuentes normativas

Este documento define las entidades, invariantes y casos de aceptación para compartir preparación offline, Replay y Directo. «Debe» establece un requisito de implementación futura; los ejemplos no describen una API existente. No se elige transporte, servicio, base de datos ni infraestructura nueva.

Se mantienen sin cambios el [protocolo #92](../ml/issue_92_protocolo_ritmos_ecg.md), su [asignación congelada](../../ml/data/splits/mitbih_original/rhythm_protocol_v1.json), la [caracterización #93](issue_93_caracterizacion_ruido_discontinuidades.md) y la línea de latidos #85. No se abren señales ni anotaciones reservadas de test para redactar este contrato.

La interpretación de la fuente MIT-BIH procede de [#86](../ml/issue_86_auditoria_mitbih_original.md) y #92: versión 1.0.0, canal MLII seleccionado por nombre, 360 Hz, amplitud física mV obtenida con ganancia/baseline de cabecera. No se supone que MLII sea siempre el canal 0.

### Situación actual y adaptación futura necesaria

| Evidencia local revisada | Situación actual | Obligación del futuro adaptador |
|---|---|---|
| [EcgCore](../../firmware/ecg-device/lib/EcgCore/src/EcgCore.h), [adquisición](../../firmware/ecg-device/src/main.cpp) | `sample_index` por lectura, `time_ms` anterior a `analogRead`, A0, `lead=unknown`, ADC 0–1023, objetivo 200 Hz. | Conservar índices/marcas y su significado; no certificar conversión ADC ni reconstruir un reloj uniforme a 200 Hz. |
| [Normalización MQTT](../../backend/src/utils/normalizeEcgMessage.js), [captura](../../backend/src/captures/captureStore.js) | El mensaje mantiene la sesión del dispositivo; el CSV escribe en `session_id` la identidad de captura. Hay hora de recepción en el mensaje normalizado, pero no una traza completa de recepción por muestra en las capturas de #93. | Mapear por procedencia; no adivinar qué significa un `session_id` aislado. Los relojes de recepción son diagnósticos, no tiempo ECG. |
| [Parser CSV](../../frontend/src/lib/ecgCsv.js) | Puede generar índices/tiempos y ajustar tiempos no crecientes para Replay; expone `source_time_ms` y `time_source`. | Inferencia deberá partir de los campos originales y marcar ausencia/anomalía. Los tiempos `generated/adjusted` para visualización no certifican adquisición. |
| [Continuidad y buffer](../../frontend/src/lib/ecgStream.js) | Umbral visual relativo a tres periodos esperados; buffer gráfico limitado y reloj visual propio. | Detectar continuidad fuera del buffer gráfico, con política de fuente identificada; no heredar 15 ms como ley universal del modelo. |
| [Replay](../../frontend/src/hooks/useEcgReplay.js), [visor](../../frontend/src/App.jsx) | Pausa/seek/velocidad reconstruyen presentación; la estimación de pulso actual consulta el buffer visible. | La futura clasificación de ritmos tendrá estado independiente del dibujo. El pulso actual no es el predictor de ritmos ni una implementación de este contrato. |

## 2. Flujo y frontera del predictor

```text
Referencia anotada / captura en Replay / Directo
                    ↓
           Adaptación de fuente
                    ↓
        RAW inmutable + identidad + tiempo
                    ↓
         Continuidad técnica de fuente
                    ↓
   Preparación versionada + ventanas + validación
                    ↓
       Proyección de entrada permitida → modelo
                    ↓
           Resultado estructurado → visor

Anotaciones → etiquetado/evaluación externa ← resultado
RAW o rama procesada → visor OFF/ON (selección independiente)
```

El predictor solo recibe valores preparados, máscara técnica si está declarada y tiempos relativos/características calculados de la señal autorizada. Su manifiesto fija esa lista de entradas. No recibe IDs, rutas, sujeto, split, instante absoluto dentro del registro, ground truth, pureza, ritmo de referencia, exclusiones por etiqueta, picos QRS anotados ni comentarios. Los IDs se conservan en la envoltura de trazabilidad, fuera de las características/tensores del modelo.

En entrenamiento, las etiquetas son objetivos separados `y`, nunca columnas de `X`. Las anotaciones pueden determinar elegibilidad del benchmark según #92; la disponibilidad técnica del predictor en despliegue no puede consultarlas para evitar ejemplos difíciles o ritmos ajenos.

## 3. Convenciones de tipos e identidad

Tipos conceptuales: `id` = cadena no vacía, `int` = entero, `number` = número finito, `enum` = valor de lista cerrada, `ref` = identificador resoluble, `array<T>` = lista ordenada. `null` significa desconocido/no aplicable, nunca cero ni un identificador inventado. **R** = requerido; **C** = condicionado al caso; **O** = opcional. Los campos R anulables deben estar presentes incluso si valen `null`.

Cada fragmento contiene una identidad común para todas sus muestras; no se repite por muestra:

| Campo de `identity` | Tipo / obligación | Semántica |
|---|---|---|
| `source_type` | enum R | `annotated_reference`, `capture_replay` o `live`. Describe la procedencia/vía de entrada, no el dispositivo. |
| `source_id` | id R | Identidad estable de la secuencia de origen, cualificada por repositorio/dataset o espacio local. No cambia por velocidad, fragmentación o vista. |
| `capture_id` | id o null R | Identidad de captura almacenada; requerida no nula en `capture_replay`. Puede ser null en Directo sin grabación. Única dentro del espacio local, no solo un nombre de fichero repetible. |
| `device_session_id` | id o null R | Sesión declarada por el dispositivo, conservada literalmente; no prueba unicidad de arranque. |
| `record_id` | id o null R | Registro de referencia; requerido en `annotated_reference`, cualificado por `provenance.dataset_id/version`. |
| `subject_id` | id o null R | Seudónimo aportado por la fuente cuando exista; no se inventa una identidad clínica. |
| `group_id` | id o null R | Grupo operativo para impedir fugas entre splits. Obligatorio para el experimento supervisado; no es entrada del modelo. |
| `device_id` | id o null R | Identidad del dispositivo cuando la fuente la aporte; distinta de fuente/captura. |
| `firmware_build_id` | id o null R | Compilación verificable, null en las capturas actuales; no inferirla de la rama Git o la fecha. |

`source_id` identifica contenido/origen; `source_type` y el modo de ejecución no son características. Para comparar una captura con su Directo se debe conservar o registrar el mapeo de identidad del mismo origen y reloj. Si no puede demostrarse ese mapeo, solo hay comparación de señales distintas, no equivalencia contractual.

**Resolución de #93:** metadata/CSV de `session_016` o `session_017` → `capture_id`; `session_id=session_001` del payload RAW → `device_session_id`. El espacio local cualifica el primero, por ejemplo `local/subject_001/session_016`. Si solo existe el CSV y no se recupera de forma fiable la sesión del dispositivo, esta queda `null`. Nunca se copia `capture_id` a `device_session_id` para rellenar el dato. La importación registra el origen de cada identidad.

Para MIT-BIH se conserva `record_id` y el grupo de #92: 201 y 202 comparten `mitdb_subject_201_202`, pero permanecen registros, relojes y ventanas separados. El resto usa el grupo operativo ya asignado. `subject_id` puede ser null aunque `group_id` sea conocido.

## 4. Entidad SignalFragment

Un fragmento es una porción ordenada de una fuente, canal y época de reloj. No equivale a una ventana ni garantiza continuidad interna. Los lotes de transporte pueden dividirse o agruparse sin cambiar su significado.

| Campo | Tipo / obligación | Unidad y regla |
|---|---|---|
| `contract_version` | id R | `ecg_signal_inference/1.0.0`. |
| `fragment_id` | id R | Identifica esta entrega; puede variar al refragmentar. No determina ventanas. |
| `identity` | objeto R | Tabla anterior. |
| `signal_epoch_id` | id R | Época de reloj/orden de la fuente; cambia ante reinicio o discontinuidad de identidad. No cambia por cada lote ni por pausa. |
| `channel` | objeto R | `channel_id`, `name`, `lead`, `unit`, `calibration_ref`; véase abajo. |
| `nominal_sampling_rate_hz` | number positivo o null R | Frecuencia declarada/configurada, Hz. No autoriza uniformización. |
| `timebase` | objeto R | Reloj, resolución, origen y procedencia, §5. |
| `samples.values` | `array<number o null>` R | Valores de la representación declarada: con `representation=raw`, valores RAW; con `representation=processed`, resultados de `processing_ref`, en las unidades y marcas de esa representación y trazables a `raw_ref`. El RAW original nunca se sobrescribe ni el procesado se presenta como RAW. null solo para ausencia explícita, que invalida su uso según política. Inf/NaN se conservan en el archivo original y se representan como null con incidencia. |
| `samples.source_indices` | `array<int>` o null R | Índice original no negativo por muestra, si existe. No se genera a partir del número de fila ni se renumera tras pérdidas. |
| `samples.time_ticks` | `array<number o null>` R | Tiempo en el reloj declarado. Reconstrucción uniforme legítima se materializa o expresa mediante fórmula equivalente, sin cambiar sus valores. |
| `representation` | enum R | `raw` o `processed`. |
| `raw_ref` | ref R | Origen inmutable recuperable; en datos vivos, identidad del flujo/época y referencias de muestras. No obliga a grabar indefinidamente. |
| `processing_ref` | ref o null R | null para RAW; obligatorio no nulo para procesado. |
| `continuity` | objeto R | `policy_ref`, `status`, `events`; §6. |
| `provenance` | objeto R | `adapter_ref`, `origin_ref`, `dataset_id`, `dataset_version`, `artifact_hashes`, `identity_mapping`. Dataset/hash pueden ser null/vacíos para flujo vivo. |
| `diagnostics` | objeto O | Cadencia recibida, contadores, llegada o recursos, siempre con alcance/reloj. Fuera de las características del predictor. |

Arrays presentes de muestras deben tener igual longitud; `sample_count` se deriva de `values`, no se mantiene un segundo contador contradictorio. Array vacío no es ventana lista. Duplicados, desorden y marcas inválidas permanecen trazables como incidencias: no se ordenan, eliminan o reparan silenciosamente. Error de identidad aborta la adaptación de esa fuente hasta aclararlo, conforme a #92. En RAW sin índices de origen, el array completo es null y las referencias usan posiciones del archivo original; perder un índice en una fuente que sí los suministra es una incidencia, no permiso para renumerarla. Tras remuestreo, `source_indices` es null y el mapa de contribuciones enlaza los índices RAW, evitando atribuir un índice adquirido a cada valor sintetizado.

En `provenance`, `adapter_ref` y `origin_ref` son refs requeridas; `dataset_id/dataset_version` son cadenas requeridas anulables; `artifact_hashes` es un mapa requerido de nombre de artefacto a SHA-256 y `identity_mapping` un mapa requerido de campo de identidad a procedencia. Los ejemplos sintéticos usan hashes vacíos; un archivo real debe tener identidad de contenido verificable. Un flujo en curso puede carecer de hash final, pero conserva fuente, época y posición.

`channel` requiere `channel_id` (id estable dentro de fuente), `name` (cadena), `lead` (cadena o `unknown`), `unit` (`mV`, `ADC_count` o unidad derivada explícita) y `calibration_ref` (ref o null). MIT-BIH físico: MLII/mV y referencia a ganancia/baseline/cabecera; RAW se entiende como señal fuente sin filtrado, conservando también el archivo digital y la conversión documentada. Dispositivo: A0, `lead=unknown`, `ADC_count`, `calibration_ref=null`; un canal analógico con tres electrodos, no tres derivaciones.

No se convierte ADC a mV sin calibración. Si una normalización futura produce una magnitud adimensional, se declara una representación procesada con unidad propia, sin reescribir la unidad RAW. Un modelo que solo acepte MLII/mV no acepta A0/ADC por compartir nombres de campos: devuelve `incompatible_input`. Una futura compatibilidad experimental requerirá un perfil de entrada/preparación explícito y evidencia de desarrollo; no certificará equivalencia de dominios ni diagnóstico.

## 5. Temporalidad, épocas y completitud

| Campo de `timebase` | Tipo / obligación | Definición |
|---|---|---|
| `clock_id` | id R | Reloj de datos, independiente del reloj de recepción y del navegador. |
| `ticks_per_second` | number positivo R | Escala para convertir ticks a segundos. MIT-BIH: 360; dispositivo `millis()`: 1000. |
| `timestamp_origin` | enum R | `source_observed`, `uniform_source_reconstructed` o `unknown`. |
| `resolution_ticks` | number positivo o null R | Resolución declarada de las marcas; 1 tick para ambos ejemplos, con significado de fuente distinto. |
| `grid_origin_tick` | number R | Anclaje canónico de la rejilla, propiedad de `timebase` y persistido por época; no es un segundo origen del reloj ni depende del primer lote. Su copia en `WindowPolicy` debe coincidir exactamente; una discrepancia invalida la configuración. |
| `uniform_period_ticks` | number positivo o null R | 1 para la rejilla conocida de MIT-BIH; null para ADC observado irregular. |

MIT-BIH usa exactamente `t(i)=i/360` s a partir del índice y cabecera: los ticks enteros evitan redondear cada muestra a milisegundos. En el dispositivo se conservan `time_ticks=time_ms`, resolución 1 ms, antes de la lectura; no significan conversión ADC independiente. Su valor absoluto relativo al arranque no se sustituye por hora UTC.

La cadencia descriptiva opcional contiene `received_rate_hz=(N−1)/(t_última−t_primera)` en segundos, `sample_count` y extremos del intervalo. Para N<2 o duración no positiva es null. Debe calcularse sobre un intervalo de datos identificado, no reiniciarse al cambiar lotes. Nunca determina por sí sola una rejilla uniforme o un remuestreo.

En referencia, `grid_origin_tick=0` por registro. En captura/Directo se fija al iniciar la época y se conserva para Replay; si la captura empieza a mitad de un flujo, se registra el origen que realmente permite reproducir. Sin origen común no se prometen las mismas ventanas de dos extractos distintos. Un gap no desplaza la rejilla. Un reinicio real crea una época nueva con origen explícito. Seek y reinicio de reproducción no cambian el origen de los datos archivados.

El estado del lector/adaptador incluye `data_complete_until_tick` y `end_of_source` (booleano): declara que ya se entregaron todos los elementos de fuente disponibles con marca **menor que** ese límite. No significa señal completa sin pérdidas. En MIT-BIH puede progresar por índice conocido; en Directo un sucesor ordenado con marca >= límite permite cerrar el intervalo anterior, registrando los gaps entre ambos. En archivos ADC el fin conocido o una marca sucesora permite cerrar una ventana; no se inventa duración adicional al acabar el fichero. Sin evidencia de frontera suficiente la cola final queda `insufficient_data`.

El avance de esta frontera no depende del temporizador de pantalla, la hora del PC ni el silencio de red. Las muestras que llegan a continuación del límite sirven para establecer completitud/eventos temporales, pero **sus valores no se usan** para preparar o predecir la ventana anterior. Resultados ya finalizados no se reescriben silenciosamente con paquetes tardíos: una entrega tardía contradictoria es `invalid_data`, conserva la incidencia y exige revisión o nueva ejecución identificada.

## 6. Continuidad de fuente y aptitud de ventana

`continuity.status` es `continuous`, `discontinuous` o `unknown`. Un fragmento de una sola muestra puede no permitir verificar su borde izquierdo: el evaluador conserva el último elemento de la entrega anterior. Un corte de lote no es un gap. El inicio de época queda marcado como tal, no como pérdida.

Cada evento tiene `event_id` (id), `kind` (enum), `left_sample_ref/right_sample_ref` (ref o null en extremos), `left_tick/right_tick` (number o null), `missing_source_samples` (int no negativo o null), `rule_ref` (ref) y `evidence` (objeto técnico sin atribución causal). Refs de muestra = fuente/época/canal/índice original, o posición inequívoca en RAW si el índice no existe.

| `kind` | Significado y tratamiento |
|---|---|
| `index_gap` | Índices originales no consecutivos; cuantifica omitidos si es calculable. No equivale a todas las oportunidades ADC no ejecutadas. |
| `time_gap` | Intervalo entre marcas que viola la política técnica específica de fuente. Se conserva el intervalo; no se rellena. |
| `invalid_timestamp` | Tiempo ausente, no creciente, duplicado o no interpretable. No reparar usando el nominal. |
| `invalid_sample` | Valor ausente/no finito o inconsistencia de índices/arrays. Se registra su ubicación. |
| `epoch_boundary` | Reinicio, cambio de contexto o rollover no resoluble de forma demostrable. Separa épocas. |

Un mismo borde puede tener `index_gap` y `time_gap`; no se duplica la pérdida. El intervalo desconocido entre dos muestras válidas se interpreta como **abierto entre sus marcas** `(t_izquierda,t_derecha)`: conserva ambas muestras sin atribuirles valores intermedios. Su duración entre extremos es descriptiva, no duración demostrada de un bloqueo físico.

Dos políticas distintas y versionadas:

- `continuity_policy_ref`: qué incidencias detecta cada fuente. El perfil histórico `device_observed_200_v1` puede representar `dt>15 ms` o índice no consecutivo de #93. Solo corresponde a esa configuración, no a todos los modelos ni a 360 Hz.
- `window_quality_policy_ref`: qué condiciones permiten usar una ventana y qué estado/inicialización requiere su preparación. Para el perfil inicial conservador de #92/#94, un gap conocido que intersecte su soporte requerido la hace no disponible; no se interpola. Otras tolerancias solo podrán introducirse como revisión explícita justificada en desarrollo.

El soporte requerido incluye la ventana y cualquier contexto pasado de inicialización declarado. La política comprueba también sus bordes: no basta con que las muestras interiores no tengan huecos. Si un gap queda estrictamente fuera del soporte, no invalida esa ventana. Si cruza su inicio/final o el contexto necesario, sí. En ventanas adyacentes, una pérdida de duración positiva cerca de la frontera puede afectar a una o a ambas; no se acepta solo porque sus índices queden en lotes distintos. Una marca de discontinuidad sin duración justo en la frontera impide continuidad de estado, pero una ventana posterior completa puede volver a estar disponible tras su warm-up. El caso A05 concreta ambas variantes.

Sin política compatible o sin tiempo verificable, `unknown` no se convierte en `continuous`: inferencia no disponible. Se aceptan marcas irregulares como evidencia; preparación/modelo decidirán su admisibilidad según perfil congelado, sin sustituirlas por `i/200`.

## 7. Procesamiento, RAW y modos del visor

Una receta de procesamiento requiere `processing_id`, `version`, `config_hash`, operaciones ordenadas y parámetros, perfil de canal/unidades/tiempo de entrada/salida, política de estado y warm-up, contexto pasado requerido, y `fit_artifact_ref` (null si no aprende parámetros). El artefacto aprendido identifica datos/split de ajuste autorizado y hash. Se ajusta solo en el training autorizado de #92, incluido el training propio de cada fold cuando corresponda. No se reajusta al abrir validation/test o al variar Replay. El contexto temporal autorizado debe ser común en la comparación entre familias; una representación no obtiene más pasado por requerir un estado oculto distinto.

Los productos procesados referencian RAW, receta y correspondencia temporal/índices. Tras remuestreo, la posición procesada nunca se presenta como índice adquirido: se declara rejilla de salida, mapa de contribuciones de origen y máscara de valores sintetizados si procede. Toda interpolación es explícita/versionada; el perfil inicial no autoriza rellenar pérdidas. Filtros, frecuencia de trabajo, características, representación y parámetros se decidirán en Sprint 8, no aquí.

Para cada resultado con fin t, todo soporte de preparación debe estar en el pasado permitido, con extremo máximo <t para la convención `[inicio,t)`. Está prohibido filtrar o normalizar primero el registro completo si emplea muestras posteriores a t. Un procesamiento de ventana completa puede usar todas sus muestras internas, incluso con BiLSTM/Transformer; esto no autoriza contexto futuro exterior. En transformaciones con estado se declara cuándo se inicializa, qué pasado usa y cuánto tarda en estar listo; no se transmite estado entre sujetos/registros. Se deben medir/documentar borde y retardo de la receta que se elija.

`viewer_mode=raw|processed` selecciona la curva visible. `viewer_processing_ref` identifica la rama visual; `model_preprocessing_ref` identifica la receta fijada por el modelo. Pueden coincidir de forma explícita, pero el interruptor OFF/ON solo cambia la primera. Si no existe rama procesada, ON informa que no está disponible; no etiqueta RAW como procesado. Buffer gráfico, zoom, ventana visible, refresco y congelación del trazado no intervienen en la inferencia. La configuración del modelo no cambia al cambiar la apariencia.

## 8. Anotaciones y evaluación: entidad separada

`ReferenceAnnotations` requiere `annotation_set_id`, `version`, `origin_ref/hash`, `source_id`, `record_id`, `group_id`, `clock_id`, `signal_epoch_id`, `annotation_type` y `intervals`. Cada intervalo contiene `start_tick`, `end_tick` exclusivo y `label` (cadena o null para desconocido). Deben estar ordenados, dentro de su fuente y no superponerse para una misma pista de ritmo. Su procedencia es una anotación de referencia, no una predicción del modelo.

Para #92, la pista de ritmos procede de `.atr` RHYTHM `+`/`aux_note`; conserva estados desconocidos y ajenos, sin convertirlos en N. Clases objetivo: `(N`→0 y `(AFIB`→1. Las anotaciones QRS/calidad, si se usan para evaluación específica, tienen pistas distintas y tampoco entran en el predictor.

Una entidad externa `EvaluationTarget` enlaza `window_id`, `annotation_set_ref`, `labeling_policy_ref`, `expected_label`, `purity`, `eligible` y `exclusion_reasons`. Calcula pureza por duración, no por número de muestras. Conforme a #92, el análisis binario principal exige 100 % de etiqueta objetivo y validez técnica; transiciones, desconocidos y ritmos ajenos se contabilizan fuera de esa métrica. Su exclusión supervisada **no** implica que el sistema en Directo pueda reconocerlos y abstenerse automáticamente.

El enlace esperado↔predicho se realiza después, por fuente/época/canal/intervalo y política; nunca por posición de filas tras omitir fallos. La señal propia tiene anotación ausente, no etiqueta normal por defecto. Puede ofrecer predicciones experimentales si es compatible con el perfil del modelo, pero no métricas supervisadas ni confirmación clínica. Ground truth reservado tampoco se carga para Replay de desarrollo.

## 9. Política de ventanas y decisión temporal

`WindowPolicy` es la **materialización para un reloj y época concretos**, con ID/revisión/hash propios. Requiere `temporal_policy_ref` (ref a la política temporal común), `clock_id` (id), `signal_epoch_id` (id), `ticks_per_second` (number positivo), `duration_ticks`, `stride_ticks`, `grid_origin_tick`, `first_decision_tick`, `purpose`, `quality_policy_ref` y reglas de contexto/warm-up. Reloj, época y escala deben coincidir con la señal; `grid_origin_tick` es una copia validada del anclaje de `timebase`, no una opción independiente. Duración/stride son números positivos; `first_decision_tick >= grid_origin_tick + duration_ticks`. `purpose` distingue `benchmark_native`, `development_duration_comparison` y `application`; no permite mezclar métricas entre protocolos distintos. Las decisiones se enumeran como `t=first_decision_tick+k·stride_ticks`, k entero no negativo, con ventana `[t−duration_ticks,t)`.

`temporal_policy_ref` identifica exclusivamente una configuración temporal común inmutable con ID/revisión/hash: duración, stride y desplazamiento de primera decisión respecto al anclaje, expresados exactamente en segundos enteros o racionales (numerador/denominador). La materialización combina esa política temporal con el reloj y la época concretos; `purpose`, `quality_policy_ref` y los requisitos de contexto/warm-up permanecen declarados en `WindowPolicy` y no se duplican dentro de la política temporal común. Materializar multiplica esas tres magnitudes por `ticks_per_second`; la primera decisión suma además `grid_origin_tick`. Se mantiene aritmética exacta, sin redondeo implícito ni uso del nominal ADC para convertir tiempo. Así, 5/10 s son 1800/3600 ticks a 360 ticks/s y 5000/10000 ticks a 1000 ticks/s; en ADC esos ticks no son un recuento de muestras. La comparación 5/10 s conserva desplazamiento inicial y stride de 10 s en ambas candidatas. Distintas materializaciones de una misma política comparten `temporal_policy_ref`, no su ID/hash materializado. Esto no remuestrea ni modifica las marcas observadas.

Para #92: rejilla nativa `[o+kS,o+kS+L)`, con `first_decision_tick=o+L`, k entero no negativo y sin exceder el registro. 5/10 s siguen candidatas principales; 30 s solo estudio secundario. Train parte de S=L y puede estudiar L/2; validation/test principales mantienen S=L. La comparación 5/10 s usa primera decisión a 10 s desde origen y stride 10 s en ambas candidatas: decisiones comunes t=10,20,… s, ventanas `[t−L,t)` y bloques puros/validez común externos al predictor. No se elige ventana, stride adicional ni preparación aquí; tampoco se mueve el origen para coincidir con episodios o picos anotados.

| Campo de `InferenceWindow` | Tipo / obligación | Significado |
|---|---|---|
| `window_id` | id R | Clave estable de fuente/época/canal, intervalo y política. Independiente del lote, velocidad y contador de frames. |
| `source_ref`, `signal_epoch_id`, `channel_ref`, `clock_id` | refs R | Identidad y reloj, nunca mezcla de fuentes. |
| `start_tick`, `end_tick` | number R | Intervalo semiabierto de análisis. `end_tick>start_tick`. |
| `decision_time` | number o null R | **Igual a `end_tick`** cuando la frontera de datos alcanza ese final; null mientras no lo alcance. El final previsto de una candidata sigue en `end_tick`. Nunca es hora de emisión. |
| `window_policy_ref` | ref R | Referencia la materialización para el reloj/época de esta ventana; incluye duración/stride/origen y `temporal_policy_ref`. |
| `first_sample_ref`, `last_sample_ref` | refs o null R | Primera/última muestra realmente utilizada; última inclusiva. null si no hay datos utilizables. |
| `raw_sample_count`, `prepared_sample_count` | int R / int o null R | Número recibido en intervalo y número preparado; no se deduce uno del nominal. |
| `raw_support_refs`, `context_support_refs` | listas de refs R | Muestras RAW del intervalo y contexto pasado, respectivamente. Listas vacías si faltan. |
| `preparation_ref`, `representation_ref` | refs o null R | Receta temporal común y representación específica (características/secuencia) cuando estén definidas. |
| `technical_quality` | objeto R | Política, estado y eventos/flags; §10. |
| `availability`, `reason_code` | enums R | `ready`/`not_ready`; motivo null en ready o estructurado en not_ready. |

Se distinguen índice original, posición `j=0…N−1` dentro de la ventana y tiempo. Un índice saltado no se corrige restando filas; un remuestreo genera posiciones nuevas con trazabilidad, no índices originales ficticios.

La ventana se finaliza solo cuando la frontera de datos alcanza su final y su contexto está definido. Llegada tardía o cómputo pueden retrasar la emisión, nunca extender el soporte. Se distinguen cuatro tiempos: datos (`time_ticks`), decisión lógica (`decision_time`), reproducción/interfaz (cursor/reloj visual) y ejecución (`emitted_at_utc`, duración de cómputo opcionales con reloj identificado). No se calcula latencia extremo a extremo restando relojes no sincronizados.

## 10. Calidad, modelo y resultado

`technical_quality` contiene `policy_ref`, `status=pass|fail|unknown`, `event_refs` y `flags`. Una métrica futura, si existe, debe añadir definición, versión, unidad y origen. No se introduce un score clínico de calidad. Fallos técnicos iniciales de #92: ventana incompleta, tiempo/índice incoherente, datos no finitos/ausentes, canal/unidades incompatibles y señal exactamente constante en toda la ventana. Ruido, amplitud baja, clipping analógico y fallos QRS requieren criterios posteriores justificados. Una familia que no consiga sus características registra fallo/cobertura, no elimina su ejemplo de la comparación.

Un `ModelManifest` requiere `model_id`, `model_version`, `artifact_ref/hash`, `config_hash`, `class_mapping_ref`, perfil de entrada compatible, `model_preprocessing_ref`, `representation_ref`, `temporal_policy_ref`, `quality_policy_ref` y receta de ejecución determinista (entorno/semilla si procede). El modelo fija la política temporal común; cada ventana referencia su materialización compatible mediante `window_policy_ref`, sin vincular el modelo a un `clock_id` de un registro concreto. Declara tipo de scores, calibración (null si no existe) y tolerancias numéricas fijadas antes de validar equivalencia. Versionado no equivale a validación científica o clínica.

| Campo de `InferenceResult` | Tipo / obligación | Regla |
|---|---|---|
| `contract_version`, `result_id`, `execution_id` | ids R | Contrato, resultado y ejecución. `execution_id` separa reconstrucciones/cambios; no es característica. |
| `window_ref` | ref o null R | Obligatorio no nulo para una decisión de ventana; null solo en transición de control sin intervalo candidato. |
| `source_ref`, `signal_epoch_id`, `clock_id` | refs R | Contexto que invalida resultados de otra fuente/época. |
| `interval` | objeto o null R | `{start_tick,end_tick}` de ventana candidata; null en transición sin ventana. |
| `decision_time` | number o null R | Fin lógico al alcanzar la frontera de la ventana, incluso si entonces falla por gap/warm-up. null sin frontera alcanzada o en transición sin ventana. |
| `model_ref`, `preparation_ref`, `representation_ref` | refs R | Configuración/artefactos exactos; no etiquetas genéricas como «último modelo». |
| `status` | enum R | `available` o `unavailable`. |
| `reason_code` | enum o null R | null solo si available; vocabulario de abajo. |
| `predicted_class` | int/cadena o null R | Clase del mapping fijo; null si unavailable. |
| `scores` | objeto o null R | `kind`, `class_order`, `values`, `calibration_ref`. null si no hay scores o no disponible. |
| `technical_quality` | objeto R | Resultado técnico con referencia a política/eventos. |
| `emitted_at_utc`, `compute_duration_ms` | cadena / number no negativo O | Diagnóstico de ejecución, nunca tiempo ECG ni entrada del modelo. |

`available` exige ventana ready, perfil compatible, preparación válida y salida finita del modelo congelado. Los scores pueden ser `decision_function`, `logits` o `class_probability`; estos últimos son probabilidades matemáticas del clasificador, no probabilidad clínica ni calibración demostrada. Orden de clases y transformación son explícitos. Un umbral, si existe, pertenece a la configuración congelada.

`unavailable` exige clase y scores null. El visor muestra motivo/intervalo vigente; un resultado previo puede conservarse solo como histórico con su intervalo, nunca como predicción actual. Los errores no generan una clase de reserva.

| `reason_code` | Uso |
|---|---|
| `warming_up` | Aún falta ventana inicial o contexto de preparación, pero la fuente puede seguir avanzando. |
| `insufficient_data` | Fin de fuente o intervalo cerrado sin soporte suficiente. |
| `gap` | Gap conocido incompatible con soporte/contexto requerido. |
| `invalid_data` | Valores, tiempos, índices o calidad técnica inválidos/indeterminados; flags explican la causa. |
| `incompatible_input` | Canal, unidad, representación o políticas no admitidos por el manifiesto. |
| `source_changed` | Estado transitorio al cambiar fuente, antes de construir una ventana propia. |
| `reset` | Invalidación por reinicio, seek o cambio de modelo/preparación; `flags` distingue el desencadenante. |
| `inference_error` | Fallo de ejecución/extracción de características o salida inválida. |

Si concurren causas se conservan todas en flags y se escoge un motivo principal de forma estable: transición de control activa; incompatibilidad; datos inválidos; gap; insuficiencia/warm-up; error del predictor. Una señal válida sin anotación no es `invalid_data`. La pérdida de datos por sobrecarga de cómputo debe declararse, no atribuirse al ECG ni ocultarse como omisión de ventanas.

## 11. Estado, Replay y equivalencia

El estado de ejecución conserva contexto activo, frontera de datos, última muestra entre lotes, incidencias, buffer analítico, receta/estado de procesamiento, cursor de la rejilla y resultados identificados por ventana. El buffer analítico depende del soporte requerido, nunca del límite de 12 000 muestras o de la ventana visible del visor. No se mantienen estados ocultos de modelo entre ventanas salvo que el manifiesto declare su reinicio/reconstrucción y soporte causal.

| Evento | Estado que se conserva/invalida | Resultado exigido |
|---|---|---|
| Velocidad 0,5x/1x/2x o refresco gráfico | Se conserva todo estado analítico; cambia planificación de reproducción. | Mismas ventanas/resultados por clave. Se procesan todas las muestras; no se saltan ventanas para alcanzar el dibujo. Puede aumentar la latencia. |
| Pausa Replay | Se detiene frontera de reproducción; se conserva buffer/estado. | No se generan ventanas/decisiones nuevas sin avance. Un trabajo ya lanzado puede finalizar una única vez para su ventana ya completada; no crea una decisión nueva. Al continuar, mismo resultado que sin pausa. |
| Seek hacia delante/atrás | Nueva `execution_id`; invalidar buffer, estado dependiente del pasado y respuestas pendientes. Conservar RAW, origen y configuración. | **Reconstrucción determinista** desde inicio de época o checkpoint verificable equivalente, hasta el cursor objetivo. No usar muestras posteriores al cursor ni conservar cola incompatible. Durante reconstrucción: reset/warm-up. Recuperar solo resultados de ventanas completas hasta el cursor; no duplicarlos como eventos nuevos de tiempo ECG. |
| Reinicio Replay | Nueva ejecución, cursor al origen; invalidar estado analítico y resultados actuales, conservar época archivada. | Repetición equivalente a leer desde el comienzo; warm-up sin mezclar finales/inicios. |
| Reinicio de dispositivo/stream/captura | Invalidar estado y ventanas incompletas; nueva época de señal cuando cambia reloj/contexto. | `reset`, después warm-up. Un `device_session_id` repetido no autoriza continuidad. En reconexión sin prueba de continuidad, nueva época conservadora documentada. |
| Cambio de captura/registro/Replay→Directo | Nuevo contexto y ejecución, invalidar buffer, procesamiento, cursor y resultados pendientes. | `source_changed`, después warm-up; ninguna ventana mezcla fuentes, aunque IDs del dispositivo coincidan. |
| Cambio de modelo/preparación/política | Nueva ejecución/configuración; invalidar ventanas preparadas y estado afectado, respuestas antiguas descartadas. | `reset`; reconstruir desde origen/checkpoint compatible con la nueva receta. No presentar un resultado antiguo bajo el modelo nuevo. |
| Gap o anomalía | Mantener RAW/eventos; invalidar ventanas afectadas y estados que no puedan cruzar el borde según receta. Mantener rejilla global. | Gap/invalid_data; reanudar solo tras soporte completo y warm-up. No rellenar ni desplazar ventanas hacia el siguiente pico. |

La reconstrucción tras seek puede reutilizar un checkpoint solo si identifica fuente/época, posición, configuración y contenido equivalente al procesamiento desde origen. Si no puede reconstruirse, el sistema permanece no disponible y explica por qué; no finge equivalencia usando únicamente lo que cabe en pantalla. Un seek no fabrica un gap en RAW: es discontinuidad de ejecución, distinta del gap de adquisición.

**Equivalencia:** con idénticos valores, marcas, índices, metadata relevante, origen, estado inicial, perfiles y artefactos, deben coincidir límites/soporte de ventanas, disponibilidad, motivos y clases. Los scores coinciden exactamente bajo ejecución determinista en el mismo entorno; si otra plataforma requiere tolerancia numérica, se predeclara por artefacto, se compara y no se admite cambio de clase. IDs de ejecución, tiempos de emisión y latencia pueden diferir. Los identificadores semánticos de ventana se conservan o se mapean verificablemente si cambia la vía de entrada.

Se evalúa cada decisión sobre su prefijo de datos, aunque offline/Replay tengan cargado el archivo completo. Cambiar los valores de muestras posteriores a t no debe modificar preparación ni resultado en t. El empaquetado en lotes 1/10/32, la velocidad, pausas, refresco y buffer gráfico no intervienen. Una pausa de visualización en Directo no es una pausa de adquisición y no debe detener el consumidor analítico.

## 12. Ejemplos conceptuales, exclusivamente sintéticos

Son estructuras ilustrativas válidas como JSON, no formatos implementados ni muestras extraídas del corpus/capturas. Los IDs `demo-*` identifican configuraciones y resultados ficticios; no artefactos entrenados. Las referencias de procedencia son simbólicas y deberán resolverse en una implementación.

### A. Referencia MIT-BIH y anotación separada

Fragmento ilustrativo de tres muestras: basta para explicar reloj/canal; no para inferir. El ID 100 y su grupo siguen la convención de #92, pero los valores y etiqueta siguientes son inventados.

```json
{
  "contract_version": "ecg_signal_inference/1.0.0",
  "fragment_id": "demo-ref-fragment-1",
  "identity": {
    "source_type": "annotated_reference", "source_id": "demo/mitdb/1.0.0/100",
    "capture_id": null, "device_session_id": null, "record_id": "100",
    "subject_id": null, "group_id": "mitdb_subject_100",
    "device_id": null, "firmware_build_id": null
  },
  "signal_epoch_id": "demo-record-100-epoch",
  "channel": {"channel_id": "MLII", "name": "MLII", "lead": "MLII", "unit": "mV", "calibration_ref": "demo-header-gain-baseline"},
  "nominal_sampling_rate_hz": 360,
  "timebase": {"clock_id": "demo-record-clock", "ticks_per_second": 360, "timestamp_origin": "uniform_source_reconstructed", "resolution_ticks": 1, "grid_origin_tick": 0, "uniform_period_ticks": 1},
  "samples": {"values": [0.1, 0.12, 0.09], "source_indices": [0, 1, 2], "time_ticks": [0, 1, 2]},
  "representation": "raw", "raw_ref": "demo-original-digital-and-header", "processing_ref": null,
  "continuity": {"policy_ref": "reference_uniform_v1", "status": "continuous", "events": []},
  "provenance": {"adapter_ref": "reference-adapter-spec-v1", "origin_ref": "synthetic-example", "dataset_id": "mitdb", "dataset_version": "1.0.0", "artifact_hashes": {}, "identity_mapping": {"record_id": "demo-record-name", "group_id": "demo-convention-issue92"}}
}
```

Entidad externa, nunca incrustada en `samples` ni proyectada hacia el predictor:

```json
{
  "annotation_set_id": "demo-annotations", "version": "1", "origin_ref": "synthetic-labels", "hash": null,
  "source_id": "demo/mitdb/1.0.0/100", "record_id": "100", "group_id": "mitdb_subject_100",
  "clock_id": "demo-record-clock", "signal_epoch_id": "demo-record-100-epoch", "annotation_type": "rhythm",
  "intervals": [{"start_tick": 0, "end_tick": 3, "label": "(N"}]
}
```

### B. Captura propia en Replay

Valores/marcas inventados, con dt irregular de 5 y 7 ms. Índices originales 4502–4504, independientes de la posición 0–2 del array. El perfil histórico los considera continuos; eso no certifica aptitud para cualquier modelo.

```json
{
  "contract_version": "ecg_signal_inference/1.0.0",
  "fragment_id": "demo-adc-fragment-1",
  "identity": {
    "source_type": "capture_replay", "source_id": "demo/local/capture-1",
    "capture_id": "demo/capture-1", "device_session_id": "session_001", "record_id": null,
    "subject_id": "demo-subject", "group_id": null,
    "device_id": "demo-ecg-device", "firmware_build_id": null
  },
  "signal_epoch_id": "demo-device-epoch-1",
  "channel": {"channel_id": "A0", "name": "A0", "lead": "unknown", "unit": "ADC_count", "calibration_ref": null},
  "nominal_sampling_rate_hz": 200,
  "timebase": {"clock_id": "demo-device-millis", "ticks_per_second": 1000, "timestamp_origin": "source_observed", "resolution_ticks": 1, "grid_origin_tick": 27000, "uniform_period_ticks": null},
  "samples": {"values": [500, 504, 502], "source_indices": [4502, 4503, 4504], "time_ticks": [27000, 27005, 27012]},
  "representation": "raw", "raw_ref": "demo-original-payload", "processing_ref": null,
  "continuity": {"policy_ref": "device_observed_200_v1", "status": "continuous", "events": []},
  "provenance": {"adapter_ref": "capture-adapter-spec-v1", "origin_ref": "synthetic-example", "dataset_id": null, "dataset_version": null, "artifact_hashes": {}, "identity_mapping": {"capture_id": "capture-metadata", "device_session_id": "original-payload"}}
}
```

### C. Predicción disponible

Caso independiente de A: se supone una ventana sintética completa de 1 800 muestras en `[0,1800)` ticks a 360 Hz, índices 0–1799, estado inicial suficiente, perfil MLII/mV compatible y preparación ficticia `demo-prep-v1`. Se ilustra 5 s **sin elegirla** frente a 10 s. El mapping `demo-classes` usa 0=N, 1=AFIB. La política común `demo-temporal-5s` fija duración, stride y desplazamiento inicial de 5 s; su materialización `demo-window-policy-5s` para `demo-record-clock`, época `demo-record-100-epoch` y 360 ticks/s fija L=S=1800, origen0 y primera decisión1800. `demo-window-0` referencia esa ventana y su soporte completo, no el fragmento de tres muestras de A.

```json
{
  "contract_version": "ecg_signal_inference/1.0.0", "result_id": "demo-result-0", "execution_id": "demo-run-1",
  "window_ref": "demo-window-0", "source_ref": "demo/mitdb/1.0.0/100", "signal_epoch_id": "demo-record-100-epoch", "clock_id": "demo-record-clock",
  "interval": {"start_tick": 0, "end_tick": 1800}, "decision_time": 1800,
  "model_ref": "demo-model-v1-configA", "preparation_ref": "demo-prep-v1", "representation_ref": "demo-sequence-v1",
  "status": "available", "reason_code": null, "predicted_class": 0,
  "scores": {"kind": "class_probability", "class_order": [0, 1], "values": [0.8, 0.2], "calibration_ref": null},
  "technical_quality": {"policy_ref": "demo-quality-v1", "status": "pass", "event_refs": [], "flags": []}
}
```

El manifiesto ficticio referencia `demo-classes`, `demo-temporal-5s`, preparación y calidad anteriores; la ventana referencia `demo-window-policy-5s`. En uso real deberán existir hashes/artefactos y todas las referencias resolverse antes de inferir. Los scores del ejemplo no son evidencia de rendimiento.

### D. No disponible: datos insuficientes

Misma ventana candidata, pero la fuente termina tras 900 muestras. No se alcanza la frontera de 1800; no existe decisión válida ni se extrapolan datos.

```json
{
  "contract_version": "ecg_signal_inference/1.0.0", "result_id": "demo-result-short", "execution_id": "demo-run-short",
  "window_ref": "demo-window-short", "source_ref": "demo/mitdb/1.0.0/100", "signal_epoch_id": "demo-record-100-epoch", "clock_id": "demo-record-clock",
  "interval": {"start_tick": 0, "end_tick": 1800}, "decision_time": null,
  "model_ref": "demo-model-v1-configA", "preparation_ref": "demo-prep-v1", "representation_ref": "demo-sequence-v1",
  "status": "unavailable", "reason_code": "insufficient_data", "predicted_class": null, "scores": null,
  "technical_quality": {"policy_ref": "demo-quality-v1", "status": "fail", "event_refs": [], "flags": ["incomplete_window", "end_of_source"]}
}
```

### E. No disponible: gap

La ventana llega a su frontera final, pero faltan índices 500–509 en su interior; `demo-gap-1` identifica los bordes 499→510 y diez índices omitidos. No se invoca el modelo ni se insertan diez valores ficticios.

```json
{
  "contract_version": "ecg_signal_inference/1.0.0", "result_id": "demo-result-gap", "execution_id": "demo-run-gap",
  "window_ref": "demo-window-gap", "source_ref": "demo/mitdb/1.0.0/100", "signal_epoch_id": "demo-record-100-epoch", "clock_id": "demo-record-clock",
  "interval": {"start_tick": 0, "end_tick": 1800}, "decision_time": 1800,
  "model_ref": "demo-model-v1-configA", "preparation_ref": "demo-prep-v1", "representation_ref": "demo-sequence-v1",
  "status": "unavailable", "reason_code": "gap", "predicted_class": null, "scores": null,
  "technical_quality": {"policy_ref": "demo-quality-v1", "status": "fail", "event_refs": ["demo-gap-1"], "flags": ["missing_source_indices"]}
}
```

## 13. Casos de aceptación para implementar después

No se implementan tests en #94. Salvo indicación distinta, usar señal sintética identificada, modelo de prueba determinista con perfil compatible, misma configuración y soporte inicial suficiente. La comparación usa las claves de ventana; no orden de llegada o frames.

| ID | Entrada | Acción | Estado esperado | Ventanas/predicciones esperadas | Invariante comprobada |
|---|---|---|---|---|---|
| A01 | Referencia MLII/mV continua, 360 Hz y anotación separada | Adaptar y recorrer hasta t con perfil compatible | Available al completar soporte | Índices originales, intervalo `[t−L,t)`; esperado se enlaza después | Unidades/reloj legítimos; ground truth fuera del predictor |
| A02 | ADC A0 continuo, marcas observadas | Aplicar perfil de prueba que declare ADC; repetir con modelo solo MLII/mV | Available en compatible; incompatible_input en el segundo | Sin convertir ADC a mV; sin afirmar transferencia clínica | Compatibilidad explícita de dominio y unidades |
| A03 | Prefijo inferior a L/contexto | Iniciar y después finalizar fuente antes de completarla | Warming_up; después insufficient_data | Sin clase ni scores; conserva ventana candidata | No clasificación fabricada |
| A04 | Índices 500–509 ausentes dentro de `[0,1800)` | Cerrar intervalo con sucesor válido | Unavailable/gap | Una ventana fallida registrada, diez omitidos; sin rellenar | Pérdida preservada y cobertura visible |
| A05 | Ventanas `[0,5)` y `[10,15)` s, sin contexto previo; gap `(6,9)` s | Procesar ambas; variante: ventanas adyacentes `[0,5)`/`[5,10)` con gap `(4.9,5.1)` | Primera pareja available si soporte completo; variante ambas gap | Gap fuera de soporte no invalida la pareja; cruzar la frontera sí invalida | Frontera geométrica, no «entre lotes»; estado posterior se reinicia si corresponde |
| A06 | Idéntica secuencia con un gap que cae justo en borde de lote | Entregar muestras de 1 en 1, de 10 y de 32 | Misma disponibilidad y eventos | Mismos límites, soporte, clases y scores; sin pérdidas/duplicados por partición | Independencia del empaquetado, continuidad entre entregas |
| A07 | Mismo archivo/receta/modelo | Replay 0,5x, 1x y 2x | Idéntica secuencia semántica | Mismas ventanas/resultados, distinta emisión en tiempo de pared | Velocidad no altera ECG ni ground truth |
| A08 | Replay pausado entre dos muestras | Pausar sin avance y continuar | Estado conservado; sin nuevas decisiones | Ninguna ventana adicional en pausa; al continuar igual que sin pausa | La pausa no crea tiempo ECG; trabajo previo finaliza como máximo una vez |
| A09 | Replay a mitad de época | Seek adelante y atrás | Reset/reconstrucción; luego disponible solo con soporte | Resultado por ventana igual al recorrido desde origen; no mezcla de buffers | Reconstrucción causal, rejilla estable y descarte de respuestas antiguas |
| A10 | Ventana incompleta | Reiniciar dispositivo; variante reiniciar Replay | Reset y warm-up | Dispositivo: nueva época; Replay: misma época archivada, ejecución nueva | No concatenar finales/inicios ni fiarse de sesión repetida |
| A11 | Dos capturas con `device_session_id=session_001` | Cambiar `capture_id` | Source_changed, warm-up | Nuevas ventanas exclusivas de captura destino | Identidad de captura independiente del dispositivo |
| A12 | Captura en Replay activa | Cambiar a Directo o a otro registro | Source_changed, warm-up | Sin muestras/estado de la fuente anterior | Separación de fuentes y relojes |
| A13 | Misma señal/modelo; rama visual disponible | OFF→ON, zoom, cambio de refresco y límite gráfico | Inferencia sin cambios | Solo curva visible cambia; mismas clases/scores | Preprocesamiento del modelo independiente del visor |
| A14 | Referencia con dos copias de etiquetas distintas | Mantener señal/configuración y cambiar solo anotaciones | Disponibilidad técnica idéntica | Misma predicción por ventana; cambia únicamente evaluación/elegibilidad externa | Las etiquetas/pureza no entran al predictor |
| A15 | Señal propia sin anotación | Inferir con perfil experimental compatible | Available si apta; referencia ausente | Predicción experimental sin etiqueta esperada ni métrica supervisada | No asumir normalidad ni confirmación clínica |
| A16 | Ventana en curso y trabajo del modelo anterior pendiente | Cambiar modelo/preparación | Reset y reconstrucción | Resultado antiguo no ocupa salida actual; cada nuevo resultado referencia nueva receta | Estado/configuración y trazabilidad consistentes |
| A17 | Nominal 200 Hz, ticks `[0,5,12,...]` observados | Adaptar sin cambiar valores/marcas | Según perfil irregular explícito; incompatible_input si exige uniformidad sin receta | No sustituir por `[0,5,10,...]`; cadencia solo descriptiva | Nominal distinto de observado y preparado |
| A18 | Ventana hasta t y prefijo idéntico | Cambiar todos los valores con tiempo >=t, incluido resto del registro | Resultado en t idéntico | Mismo soporte preparado y scores en t | Ausencia de información futura en preparación/modelo |
| A19 | Tiempo duplicado/decreciente, índice ausente en una fuente indexada o valores no finitos | Adaptar y validar | Invalid_data o reset ante época demostrada | Ninguna clasificación sobre una reparación silenciosa | Preservar anomalías y origen de índices/tiempos |
| A20 | Señal exactamente constante; variante sin compatibilidad de canal | Evaluar política inicial #92 | Invalid_data; variante incompatible_input | Clase/scores null y fallo incluido en cobertura | Calidad técnica común, sin score clínico arbitrario |
| A21 | Registro 201 seguido del 202, mismo grupo | Construir dataset/recorrer fuentes | Cambio de registro y warm-up | Split compartido, ninguna ventana cruza registros | Grupo no equivale a reloj continuo ni a una sola señal |

Además, en A05 se probará una frontera de estado sin duración justo en 5 s: con ventanas adyacentes completas y receta sin contexto previo, el reinicio entre ventanas no inventa muestras perdidas; con receta que requiera warm-up, la siguiente no queda ready hasta satisfacerlo. Los ejemplos temporales de A05 prueban la mecánica del contrato, no el stride elegido para el benchmark.

## 14. Versionado mínimo y decisiones pendientes

Contrato con revisión semántica; cambios de significado/campos requeridos exigen revisión incompatible, ampliaciones opcionales compatibles una revisión menor y aclaraciones sin cambio de semántica una revisión correctiva. Una versión no soportada se rechaza explícitamente. No se negocia un protocolo de transporte aquí.

Recetas, representaciones, ventanas, continuidad/calidad, mapping de clases, adaptadores y modelo tienen ID/revisión y hash de configuración/contenido cuando exista artefacto. Identidades inmutables: cambiar parámetros/pesos nunca reutiliza el mismo hash. No es necesario un registro central nuevo; bastan manifiestos experimentales resolubles junto a los resultados. Las revisiones textuales de este contrato no modifican los artefactos congelados de #85/#92.

| Pendiente | Cuándo / evidencia necesaria | Principio ya fijado |
|---|---|---|
| Ventana principal 5/10 s, preparación, frecuencia de trabajo y stride train autorizado | Sprint 8, desarrollo y comparación común de #92 | Test reservado; origen, pureza y grupos intactos; 30 s secundario |
| Filtros o ausencia de filtrado, parámetros, contexto, warm-up, características y representación | Sprint 8, estudios acotados de #92/#93 | RAW preservado, causalidad hasta t, receta común trazable; OFF/ON independiente |
| Políticas adicionales de calidad/continuidad y posible remuestreo | Sprint 8, señal y cobertura de desarrollo; evidencia de #93 | 15 ms no universal, ninguna reparación silenciosa ni score clínico inventado |
| Perfil experimental admisible para ADC propio | Sprint 8/9, compatibilidad y limitaciones de dominio documentadas | No equiparar A0/ADC con MLII/mV ni usar capturas sin anotación como ground truth |
| Modelos/artefactos, formato final de entradas, scores y tolerancias numéricas | Candidatos #95 y experimentos posteriores | Mapping y receta congelados; fallos/cobertura reportados; sin decisiones con test |
| Adaptadores, soporte de estado/checkpoints, ubicación del cómputo e integración UI | Implementación Sprint 8/9 según recursos medidos | Cumplir A01–A21; sin dependencia del buffer gráfico ni infraestructura anticipada |

El test permanece reservado conforme a #92, declarando la exploración global anterior de #86. No se altera ningún split ni se elige modelo, ventana ganadora, filtro o servicio en #94. Consignas/FN/HF/LF/200/25 siguen fuera del alcance pendiente de aclaración.

## 15. Cierre de la especificación

La revisión comprueba campos/unidades/obligatoriedad, separación de identidades, anotaciones fuera del predictor, soporte causal, independencia de lotes/visor, estados y casos A01–A21. La aceptación de implementación requerirá ejecutar esos casos en sprints posteriores: documentarlos aquí no significa haberlos superado.

El único entregable de #94 es este Markdown. No se añaden clases, schemas, tests, adaptadores ni funciones; no se ejecutan entrenamientos o análisis sobre test. Comprobaciones locales de cierre: `git status --short`, `git diff --check` y comprobación adicional `git diff --no-index --check /dev/null docs/architecture/issue_94_contrato_senal_procesamiento_inferencia.md` mientras sea un archivo nuevo sin seguimiento. Código, datos, resultados y configuraciones previos permanecen fuera de la modificación.
