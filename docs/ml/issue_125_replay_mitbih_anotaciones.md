# Issue #125 — Adaptador Replay MIT-BIH y anotaciones separadas

## Lectura de continuidad — 29/10/2026

El adaptador documentado aquí se integró posteriormente con el [consumidor #141](../architecture/issue_141_consumidor_analitico.md) y los [dos recorridos Replay #142](../architecture/issue_142_inferencia_replay_dos_fuentes.md). La tabla original de componentes pendientes describe la frontera de #125, no la ausencia actual de consumidor o web. La equivalencia informática real posterior se limita a cuatro parejas FCN, con ocho operaciones consumidas; no se atribuye esa ejecución a los fixtures originales de este informe.

La separación X/referencias, la conservación de reloj/identidad y la reserva de test continúan vigentes. El [estado de IA del 29/10](estado_ia_ritmos_2026-10-29.md) distingue integración, resultados adversos y D02 pendiente. Se conserva íntegro el cuerpo histórico y no se abre ningún registro para esta actualización.

**Fecha:** 15 de octubre de 2026. **Base:** `develop`, `11ec525`, con #123 integrada mediante PR #131. **Rama:** `feat/issue-125-mitbih-replay-adapter`.

## 1. Alcance y evidencia

Se implementa un lector de desarrollo que entrega el descriptor de MIT-BIH, fragmentos RAW físicos y anotaciones de ritmo por interfaces separadas. No crea un consumidor analítico, ventanas, predicciones ni integración web. Las comprobaciones de #125 usan exclusivamente archivos temporales fabricados. No se abren señales ni anotaciones reales para probar el lector.

La norma sigue siendo [ecg_signal_inference/1.0.0 de #94](../architecture/issue_94_contrato_senal_procesamiento_inferencia.md), con la [adenda post-tutoría](../architecture/decisiones_post_tutoria_2026-10-06.md), la [preparación identidad #104](issue_104_preparacion_perfiles_ecg.md) y el [diseño #107](../architecture/issue_107_replay_fc_localizacion_temporal.md). Los documentos de autoridad no se modifican. La ruta efectiva de #107 es `docs/architecture`, aunque el encargo la citaba bajo `docs/ml`.

| Producto | Estado de esta entrega |
|---|---|
| `ADAPTER` | `IMPLEMENTED` y `TESTED` para las interfaces y fixtures identificadas en §8 |
| `ANALYTICAL_CONSUMER` | `PENDING` |
| `MODEL_INFERENCE` | `PENDING` |
| `FULL_REPLAY` | `PENDING` |
| `WEB_INTEGRATION` | `PENDING` |
| `VISUAL_FILTER` | `PENDING` |
| `EPISODES` | `PENDING` |
| `OWN_ADC_CLINICAL_VALIDATION` | `NOT_PERFORMED` |

`TESTED` en este informe solo acredita las pruebas identificadas del componente. No convierte ninguno de los 21 casos integrales de #107 en una prueba de sistema superada.

## 2. Fuente y procedencia conservadas

El adaptador reutiliza el bundle de [Fase A de #103](issue_103_dataset_desarrollo_ritmos.md). Su esquema se comprobó en el [constructor existente](../../ml/src/data/build_rhythm_development.py) y el [manifiesto versionado](../../ml/data/manifests/rhythm_development_build_v1.json), sin reconstruir el dataset ni volver a decodificar `.atr`.

| Artefacto | Identidad congelada |
|---|---|
| Manifiesto `rhythm_development_build_v1.json`, SHA-256 de bytes | `22e5a08a7bcd01e95cb4ccd105bc4e886f749cab5c80f28a1a841f31e4841607` |
| Identidad científica de Fase A | `345a1bc1730f6f1f847fae8e99fa1d51778b04358f295a49a608f7a84aed39cd` |
| Split de #92, SHA-256 de bytes | `28459b8816b6fd50f7a2c4d0860001f6488f4273b93f7c99b9f814311807af6c` |
| `intervals.jsonl`, hash declarado por el manifiesto | `a3220b88fa732e11827e46f763f972d42fb9d5c97a02f7ed84684f3c6fd0f1b0` |

Las señales `signals/<record_id>.npy` son vectores `<f8` de amplitudes físicas mV, con MLII elegido por nombre. #103 aplicó la conversión WFDB DAC mediante ganancia y baseline de cabecera. La ausencia digital se preservó como NaN físico, sin un segundo archivo de máscara. El adaptador no vuelve a convertir ni altera esos valores almacenados. La salida JSON representa cada valor no finito como `null`, acompañado de una incidencia `invalid_sample`.

`intervals.jsonl` contiene una fila por registro, con su descriptor y una lista `episodes`. Cada episodio usa `start_sample`, `end_sample` exclusivo y `label`. El adaptador conserva sus posiciones originales al expresarlas como ticks. `null` significa desconocido, `(N` y `(AFIB` conservan su etiqueta original, y los ritmos ajenos no se descartan ni se convierten en N. El último intervalo termina en el final del registro. No se emplean los índices de ventanas puras como sustituto de esta pista continua.

El archivo de intervalos reúne train y validation del bundle autorizado. Verificarlo requiere leer ese artefacto compartido cuando se solicitan anotaciones, pero no abre señales de otros registros ni contenido de test. Las pruebas de esta entrega sustituyen el bundle por archivos de fixture con la misma estructura.

`preparation_ref=null` permanece intacto en el manifiesto histórico de Fase A. El descriptor actual expone por separado la preparación #104:

```text
mitbih_mlii_identity_v1/1.0.0/sha256:46785b2f414c9c9403fd3bddf559a496b80d4aeeb5ad1e3e61957780232cda5e
```

Esa referencia identifica una operación identidad sin filtro, normalización, remuestreo ni parámetros aprendidos. No aplica el z-score interno de la FCN.

## 3. API implementada

Módulo: [mitbih_replay.py](../../ml/src/rhythm/mitbih_replay.py). La interfaz de producción recibe un identificador, no una ruta elegida por el llamador:

```python
adapter = MitBihReplayAdapter(record_id, split="train")
descriptor = adapter.describe()
delivery = adapter.read_chunk(32)
signal = delivery["signal"]
reader_state = delivery["reader_state"]
annotations = adapter.read_annotations()
adapter.seek(tick)
```

Este ejemplo describe las firmas. No se ejecutó sobre el bundle real en #125. El ejemplo reproducible con fixture se recoge en §6.

| Interfaz | Resultado y frontera |
|---|---|
| Constructor y `describe()` | Autorización y descriptor. Identidad, canal, reloj, procedencia, split externo, referencia #104 y final de fuente. No lee amplitudes ni anotaciones. |
| `read_chunk(count)` | Como máximo 4.096 muestras de salida, `SignalFragment` y estado del lector. Usa la señal autorizada, sin anexar etiquetas. |
| `read_annotations()` | `ReferenceAnnotations` independiente, con los intervalos originales completos del registro. No produce `EvaluationTarget`. |
| `seek(tick)` | Cambia el cursor y el comienzo del recorrido declarado. Descarta el borde anterior. No cambia la época de los datos archivados. |

Cada `read_chunk` verifica y carga el archivo NumPy completo del registro solicitado antes de entregar el fragmento. No carga el corpus de señales, pero tampoco implementa lectura incremental de bytes ni promete rendimiento de reproducción web. `read_annotations` verifica el JSONL compartido y devuelve la pista completa del registro, sin recortes implícitos.

El descriptor es una envoltura de la API local, no una nueva entidad requerida por #94. `SignalFragment` conserva todos los campos requeridos, incluidos los anulables de `identity`. MIT-BIH usa `source_type=annotated_reference`, `capture_id=null`, `device_session_id=null`, `subject_id=null`, `device_id=null` y `firmware_build_id=null`. `group_id` viene del split operativo, sin inventar una identidad clínica.

El canal declara MLII/mV y una referencia trazable a la conversión original y cabecera. `representation=raw`, `processing_ref=null` y `raw_ref` verificable. La procedencia identifica adaptador, origen, dataset, versión, hashes y origen de los campos de identidad. Los IDs no incorporan rutas personales absolutas.

`ReferenceAnnotations` conserva `annotation_set_id`, versión, `origin_ref`, `hash`, fuente, registro, grupo, reloj, época, `annotation_type=rhythm` e intervalos ordenados. No se incrusta en el fragmento. El adaptador no recorta ni reetiqueta los intervalos para favorecer una métrica.

### Frontera de un consumidor posterior

El futuro consumidor debe verificar fuente, época, canal, política temporal, soporte, continuidad, preparación y manifiesto del modelo antes de inferir. La proyección de amplitudes parte únicamente de `signal["samples"]["values"]`. Esa lista puede contener `null` técnico, que no se imputa ni convierte en cero. No constituye por sí sola una ventana apta ni una entrada ya preparada para la FCN.

Las referencias, clases esperadas, pureza, IDs, grupo, split, rutas y tiempos absolutos permanecen fuera de X. Cualquier máscara o tiempo relativo admisible requiere la declaración del consumidor/modelo correspondiente. #125 no construye ese predictor para demostrar la separación.

## 4. Reloj, continuidad y fin de fuente

Cada registro conserva su propio `source_id`, `clock_id` y `signal_epoch_id`. 201 y 202 comparten `mitdb_subject_201_202`, pero nunca señal, archivo, reloj o fragmentos. Un nuevo adaptador no arrastra el cursor, las muestras o las anotaciones de otro registro.

El reloj usa `time_ticks=source_indices=i`, 360 ticks/s, `timestamp_origin=uniform_source_reconstructed`, resolución y periodo de un tick y `grid_origin_tick=0`. Fragmentar no renumera las muestras ni desplaza el origen. Los soportes son semiabiertos. La política de discontinuidad pertenece a MIT-BIH y no aplica `dt>15 ms` del perfil ADC.

Se conserva el extremo previo entre entregas contiguas. Un inicio en cero identifica la frontera de época, sin pérdida ficticia. Tras `seek` a un tick positivo, el primer borde sin antecedente comprobado permanece `unknown`. Las entregas posteriores comprueban el borde contra la entrega anterior. `continuous`, `discontinuous` y `unknown` expresan evidencia técnica distinta. Los eventos preservan referencias a muestras y ticks originales, sin interpolar, ordenar o reparar anomalías.

El helper `assess_continuity` recibe valores, índices, ticks, identidad y extremo previo. Las variantes de índices saltados o tiempos incompatibles se prueban mediante ese helper usado por el lector. En la ruta de archivo físico, el array es denso y sus posiciones originales determinan `tick=i`. No existe una opción para reemplazar ese reloj por marcas arbitrarias del llamador.

El estado del lector separa el intervalo recorrido (`delivered_start_tick`, `delivered_end_tick`), la completitud y `end_of_source`. `data_complete_until_tick` conserva un límite seguro del prefijo realmente entregado desde cero. Un seek positivo no adelanta ese límite a través de muestras omitidas. Un lector nuevo que salta a 648000 y entrega 2.000 muestras declara `delivered_end_tick=650000`, `end_of_source=true` y `data_complete_until_tick=0`. No afirma haber entregado el prefijo anterior. La lectura secuencial desde cero sí permite avanzar la completitud junto al cursor.

El final conocido limita el cursor y las muestras disponibles. Pedir un lote mayor que la cola no prolonga el registro ni fabrica una ventana completa, una decisión o un episodio. El consumidor futuro deberá reconstruir el prefijo/estado que requiera su receta después de seek. Los campos auxiliares de recorrido no redefinen la semántica de completitud de #94.

## 5. Acceso antes de lectura e integridad

La autorización se comprueba antes de resolver o abrir señales o anotaciones. Se exige simultáneamente split train/validation e inclusión del registro en la asignación congelada. Un `split="train"` declarado por el llamador no autoriza un registro ajeno. Un rechazo es un error explícito, nunca N, `unavailable` ni una salida vacía aparentemente válida.

La ruta de producción usa autoridades y raíz fijas, con hashes esperados independientes del manifiesto que se lee. Las rutas de señales se derivan del registro autorizado. Se rechazan traversal, alias, enlaces simbólicos, ficheros externos, tipos inesperados e incoherencias de descriptor. Los bytes de un artefacto se verifican antes de interpretar sus valores. La carga NumPy no permite pickle y comprueba dimensión, dtype y longitud.

El descriptor de cada registro se contrasta con el grupo/split congelados, MLII, mV, 360 Hz, longitud y procedencia de cabecera/conversión. La fila de anotaciones debe corresponder al mismo descriptor. Los intervalos se validan por orden, límites, no solapamiento y final de fuente. No se abre `.atr` para subsanar un bundle incompatible.

La autoridad de fixture se inyecta únicamente desde los tests con hashes fijados por ellos, fuera del JSON bajo validación. Recorre las mismas comprobaciones del lector. No existe una opción pública de producción para confiar en una raíz o manifiesto suministrado libremente por el usuario. Estas guardas no constituyen un sandbox frente a código Python hostil ejecutado en el mismo proceso.

## 6. Fixtures y reproducción técnica

Los archivos temporales contienen arrays numéricos fabricados y reconocibles como pruebas. Los IDs 100/201/202/203 ejercitan la asignación, pero sus amplitudes no son las señales de esos registros ni una simulación fisiológica de ECG/AFIB.

| Referencia documental #107 | Correspondencia técnica en #125 |
|---|---|
| `I107-F-N`, registro 100, `[3600,7200)` | El caso técnico reducido usa un array fabricado de 64 muestras con etiquetas originales separadas. No reproduce la ventana clínica. |
| `I107-F-AF`, registro 203, `[3600,7200)` | Misma autoridad de fixture y canal de anotaciones con AFIB. No usa el soporte clínico de 203. |
| `I107-F-TR`, registro 201, `[169200,172800)`, frontera 171815 | Variante fabricada que conserva exactamente el cambio de etiqueta en tick 171815. |
| `I107-F-EOF`, registro 100, solicitud `[648000,651600)`, fin 650000 | La prueba combina el dominio documental de EOF con el registro ficticio 201. Entrega 2.000 muestras de cola y no extrapola. No afirma haber abierto F-EOF real. |
| `I107-F-U` | Variantes artificiales de desconocido, ritmo ajeno, no finitos, errores de integridad y accesos denegados |

La fixture se identifica mediante el namespace `ISSUE125-FABRICATED-FIXTURE`. La serie numérica es determinista y sus hashes se calculan sobre los archivos que crea el propio test. El ejemplo siguiente reutiliza esa misma ruta de lectura y validación, sin acceder al bundle real:

```bash
.venv-ritmos/bin/python -B - <<'PY'
import json
import sys
import tempfile

sys.path.insert(0, "ml/tests")
from test_mitbih_replay import ReplayFixture

with tempfile.TemporaryDirectory(prefix="issue125-example-") as directory:
    fixture = ReplayFixture(directory)
    adapter = fixture.adapter("100", "train")
    descriptor = adapter.describe()
    delivery = adapter.read_chunk(10)
    references = adapter.read_annotations()
    print(json.dumps({"descriptor": descriptor, "delivery": delivery,
                      "annotations": references}, allow_nan=False))
PY
```

La autoridad privada `_Authority` y `_initialize` permiten inyección controlada desde la fixture. No son una vía pública de importación de datos arbitrarios.

## 7. Correspondencia con los 21 casos de #107

La matriz delimita la pieza del adaptador. Los nombres de prueba corresponden a [test_mitbih_replay.py](../../ml/tests/test_mitbih_replay.py). Ninguna fila acredita equivalencia de predicción, inferencia web o caso integral de #107.

| Caso | Componente y prueba concreta | Fixture | Estado acotado | Parte integral pendiente |
|---|---|---|---|---|
| I107-AC01 | Descriptor, RAW y referencia separada. `test_signal_contract_and_annotation_channel_are_separate` y `test_authorized_validation_reads_its_own_signal_and_reference` | F-N/F-AF reducidas | `ADAPTER_COMPONENT_TESTED` | Alineación expected/predicted y consumidor |
| I107-AC02 | Autorización previa. `test_test_wrong_partition_unknown_and_traversal_rejected_before_any_open_or_hash` | F-U | `ADAPTER_COMPONENT_TESTED` | Aplicación de la barrera en integración web |
| I107-AC03 | No adaptador de captura. La exclusión ADC se prueba en `test_adc_unit_channel_or_incompatible_sampling_and_gain_are_rejected` | F-U, sin capturas reales | `NOT_APPLICABLE_TO_125` | Recuperar identidad/RAW de capturas y estudio de dominio |
| I107-AC04 | Ningún adaptador live ni prueba de transporte | No ejecutada | `NOT_APPLICABLE_TO_125` | Épocas, reconexión y transporte físico |
| I107-AC05 | No interpreta CSV ni tiempos del visor | No ejecutada | `NOT_APPLICABLE_TO_125` | Recuperación de marcas originales de captura |
| I107-AC06 | Referencia externa disponible, sin alineador ni resultados | No ejecutada | `SPECIFIED_ONLY` | Desacuerdos, indisponibilidad y respuestas antiguas |
| I107-AC07 | `test_annotations_preserve_unknown_foreign_rhythm_and_original_intervals` y prueba de transición de AC13 | F-U/F-TR | `ADAPTER_COMPONENT_TESTED` | EvaluationTarget, elegibilidad y presentación |
| I107-AC08 | No controlador de pausa | No ejecutada | `SPECIFIED_ONLY` | Pause/resume analítico y adquisición live independiente |
| I107-AC09 | `test_fragment_sizes_1_10_32_preserve_raw_indices_ticks_and_continuity` | F-N reducida/F-U | `ADAPTER_COMPONENT_TESTED` | Velocidades, ventanas, entradas y predicciones equivalentes |
| I107-AC10 | `test_seek_preserves_data_epoch_and_origin_but_does_not_assume_left_continuity` y `test_seek_does_not_claim_undelivered_prefix_complete` | F-U | `ADAPTER_COMPONENT_TESTED` | Reconstrucción causal del consumidor y guardas de ejecución |
| I107-AC11 | `test_group_201_202_does_not_merge_source_clock_epoch_or_samples` y `test_changed_context_cannot_inherit_previous_continuity` | F-U | `ADAPTER_COMPONENT_TESTED` | Asincronía, cambios de modelo y respuestas tardías |
| I107-AC12 | `test_gap_is_detected_across_batch_and_uses_one_tick_not_adc_threshold` y `test_missing_nonfinite_values_and_invalid_timestamps_are_reported` | F-U | `ADAPTER_COMPONENT_TESTED` | Calidad de ventana, soporte y recuperación de estados |
| I107-AC13 | `test_documental_transition_171815_and_eof_650000_are_not_extrapolated` | Variante F-TR/F-EOF | `ADAPTER_COMPONENT_TESTED` | Ventanas/decision_time y tratamiento de episodios |
| I107-AC14 | RAW y referencia de preparación separados, sin control visual | No ejecutada integralmente | `SPECIFIED_ONLY` | Filtro visual, controles y equivalencia integral |
| I107-AC15 | No estimador FC | No ejecutada | `NOT_APPLICABLE_TO_125` | Evaluación FC y disponibilidad |
| I107-AC16 | No estimador FC ni recepción live | No ejecutada | `NOT_APPLICABLE_TO_125` | FC por segmento fiable y stale |
| I107-AC17 | No lógica HF/LF | No ejecutada | `NOT_APPLICABLE_TO_125` | Guardas de extremos y ausencia |
| I107-AC18 | No FC máxima/zonas/FN | No ejecutada | `NOT_APPLICABLE_TO_125` | Aclaración con tutor y procedimiento de zonas |
| I107-AC19 | No agrupador de episodios | No ejecutada | `NOT_APPLICABLE_TO_125` | Política y evaluación temporal preregistradas |
| I107-AC20 | Conserva referencias/EOF, sin agrupar | No prueba de episodios | `NOT_APPLICABLE_TO_125` | Abstenciones, gaps y final incierto de episodio |
| I107-AC21 | No ejecución/modelo/episodio | No ejecutada | `NOT_APPLICABLE_TO_125` | Guardas entre recorridos y resultados asíncronos |

Resumen: ocho casos tienen una pieza del adaptador probada, tres conservan solo la especificación integral y diez pertenecen a componentes fuera de esta issue. **Casos integrales de #107 probados en #125: cero.** Los casos A01–A21 de #94 tampoco se promueven a pruebas integrales.

## 8. Validación de esta entrega

Comando de la suite nueva:

```bash
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_mitbih_replay.py' -v
```

Resultado final de la suite nueva: **34 tests, cero fallos, cero errores y cero omisiones**. Las pruebas leen y modifican solo los archivos que fabrican en directorios temporales. La primera ejecución detectó un problema de importación del módulo nuevo, corregido antes de repetir la suite. La revisión de completitud detectó además que el cursor después de seek no acreditaba un prefijo entregado desde cero. Se corrigió el lector y se añadió una regresión explícita. También se comprobó que un borde previo con índice o reloj inválido no pudiera convertirse en continuidad. Estas correcciones son del adaptador nuevo y no alteran contratos ni datos históricos.

El spy de autorización cubre nueve solicitudes inválidas, incluidas `split=test`, registro en partición incorrecta, registro desconocido, traversal y tipos inválidos. En cada una, los contadores de `Path.open`, `Path.read_bytes`, `hashlib.sha256` y `numpy.load` son **0/0/0/0**, con `PermissionError`. No se intenta abrir un archivo real de test. Otra prueba confirma que `describe()` no abre amplitudes ni anotaciones.

`test_public_production_path_checks_pinned_split_using_only_fixture` ejercita también el constructor público y su comprobación de split. Sustituye la autoridad interna y el hash esperado por un split temporal fabricado. Un split alterado se rechaza antes de `numpy.load`, cuyo contador es cero. No sustituye ni modifica el split real.

Se comprueban además manipulación del manifiesto/señal/intervalos, symlinks, unidad/canal/ganancia, grupo, dtype/forma/longitud, pickle, orden/límites de episodios, archivo de otro registro y ausencia de escrituras al adaptar. Importación y `--help` se ejecutan en procesos con una guarda de apertura que bloquea datos, modelos e informes reales. La idempotencia compara el contenido semántico de dos adaptaciones y los bytes del bundle artificial.

Se ejecutaron también las regresiones directamente relacionadas, bajo una guarda de aperturas que excluye los datos y artefactos reales. Los comandos de cada suite son:

```bash
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_build_rhythm_development.py'
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_signal_preparation.py'
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_evaluation_guards.py'
```

| Suite | Pruebas correctas | Función comprobada |
|---|---:|---|
| #125, `test_mitbih_replay.py` | 34 | Adaptador, archivos de fixture, integridad y acceso |
| #103, `test_build_rhythm_development.py` | 40 | Semántica de construcción con fixtures |
| #104, `test_signal_preparation.py` | 26 | Identidad y perfiles sin transformar RAW |
| #120, `test_evaluation_guards.py` | 19 | Primitivas de autorización e integridad reutilizadas |

La ejecución conjunta protegida inicial completó 33 pruebas nuevas y las 85 regresiones, con **cero fallos/errores/omisiones y cero aperturas prohibidas**. Tras añadir el caso del constructor público, la suite nueva completa terminó con 34/34 correctos. El total de casos distintos verificados es **119**, sin sumar las repeticiones. El ejemplo de §6 se comprobó además con diez muestras artificiales y JSON estricto. No se cuenta como un nuevo test científico ni como una ejecución de modelos. No se repitieron entrenamientos, evaluación o costes de #123.

La evidencia de validación se conserva localmente e ignorada por Git bajo `ml/reports/rhythm_v1/issue125_replay_adapter_v1/validation/`. Incluye runner de la guarda, salida de pruebas y comprobaciones de hashes. No forma parte de los tres archivos versionables de esta entrega.

Se revisaron UTF-8, sintaxis, serialización estricta, enlaces relativos, nombres de pruebas de la matriz y whitespace. La matriz contiene exactamente los 21 IDs, sin duplicados. El diff nuevo se revisa explícitamente, pues `git diff` no incluye por sí solo los archivos aún no seguidos. Los hashes de las autoridades consultadas se contrastan con la base, sin recorrer el corpus reservado ni abrir modelos históricos.

Identidades SHA-256 de la implementación y suite finales:

| Archivo | SHA-256 |
|---|---|
| `ml/src/rhythm/mitbih_replay.py` | `84af016d3bbed73fbf73dcbfcc7a05ac8446546ee7ccc686fa9e5d6eabb933c2` |
| `ml/tests/test_mitbih_replay.py` | `8ce5538a5dee9c40402addd290bc7fb9fd65a24c92a9697199b3f251cb1e023a` |

## 9. Brecha de aplicación y límites

El [parser CSV actual](../../frontend/src/lib/ecgCsv.js) trabaja con convenciones A0/ADC y puede generar índices o ajustar tiempos para presentación. [useEcgReplay](../../frontend/src/hooks/useEcgReplay.js) consume ese CSV, reconstruye un buffer visual limitado y usa RAF. [ecgStream](../../frontend/src/lib/ecgStream.js) aplica una heurística visual de discontinuidad. Ninguno se ha modificado ni se presenta como consumidor del adaptador Python.

La integración posterior deberá conectar las salidas independientes, conservar el reloj científico al pausar o cambiar velocidad, reconstruir el estado causal tras seek y validar resultados por identidad/intervalo. El adaptador aporta los datos y sus límites, no esas funcionalidades. Replay de capturas y MIT-BIH siguen siendo las dos fuentes principales previstas. Los sintéticos son recursos de desarrollo con Replay opcional.

Las capturas propias conservan A0/`ADC_count`, derivación desconocida, tres electrodos y un canal analógico. Su reloj observado no equivale al de MIT-BIH y no disponen de ground truth clínico independiente. Rechazar ADC bajo el perfil MLII/mV es una guarda correcta, pero no completa el estudio de compatibilidad propia/IA.

## 10. Presupuesto y alcance Git

Los únicos tres archivos versionables nuevos son:

- `ml/src/rhythm/mitbih_replay.py`, adaptador y política de continuidad utilizada por él.
- `ml/tests/test_mitbih_replay.py`, fixtures y 34 pruebas técnicas.
- `docs/ml/issue_125_replay_mitbih_anotaciones.md`, este informe y matriz de alcance.

No se modifica ningún archivo previo. El diff se contrasta contra `develop` y se revisa la ausencia de señales, anotaciones clínicas reales, capturas, modelos, credenciales, rutas personales o artefactos generados entre esos tres archivos.

Consumo #125: **0 fits, 0 smoke científicos, 0 QRS, 0 nuevas predicciones y 0 mediciones de modelos**. Saldo sin cambios: **4/36 fits, 1/11 smoke técnicos, 0/2 reintentos globales y QRS 1/2**. Las pruebas del adaptador con fixtures no son cribados de clasificadores.

#121 mantiene G1 suspendido por calidad y #122 continúa `NOT_PERFORMED`. #123 permanece congelada. Test reservado, #85, dataset/split/preparación y experimentos anteriores intactos. No se edita memoria ni planificación. #124 sigue penúltima entre los trabajos ejecutados y #128 última. No se inicia #126/#127 ni se cierra Sprint 09.

La estimación aprobada de 3–5 h no se convierte en dedicación real. No se ha declarado aquí un registro de horas humanas. La entrega autoriza únicamente el commit local de #125 una vez validada. Push, PR, merge y cierre remoto no se realizan en esta tarea.
