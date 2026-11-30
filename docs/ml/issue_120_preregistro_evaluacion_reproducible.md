# Issue #120 — Preregistro y evaluación reproducible

## Lectura de continuidad — 29/10/2026

La infraestructura de preregistro, evaluación, intentos y costes aquí documentada fue utilizada por las campañas posteriores. [#139 §15](issue_139_finalistas_estabilidad_freeze.md) conserva el checkpoint de 66 eventos, cero activos y 17/36 fits consumidos; son cifras históricas identificadas, no un permiso ni un sondeo operativo nuevo. La campaña informática C142 tiene su contabilidad independiente de ocho operaciones consumidas y no se reinicia al publicar la web. [Estado integrado y límites](estado_ia_ritmos_2026-10-29.md).

No se repiten en esta actualización tests o experimentos ni se reserva, reconcilia o modifica el ledger. Las métricas y las pruebas inferiores mantienen la procedencia y fecha originales; los estados «local/sin commit» describen aquella entrega. D02 y el freeze científico global siguen pendientes y test permanece reservado.

**Fecha:** 14 de octubre de 2026, Europe/Madrid. **Estado:** `IMPLEMENTED_AND_TESTED_LOCAL`, pendiente de revisión del diff. **Base:** `develop`, `0ad065a9f85d28bf1ca0c20deee86b09ca52ffb5`. **Rama local:** `feat/issue-120-rhythm-evaluation-preregistration`. Sin commit, stage ni acciones remotas en esta intervención.

**Contexto temporal:** las referencias a la ausencia de stage, commit y acciones remotas describen el checkpoint de implementación y auditoría. La entrega posterior autorizada se registra en Git y, si se publica, en la PR, sin alterar este historial ni anticipar su integración o cierre.

## 1. Alcance y fuentes

Se implementa la infraestructura de S9-01/#120: evaluador operacional, registro de intentos, guardas de identidad y contrato de costes. No se ejecutan experimentos, arquitecturas ni detectores. Las configuraciones específicas de las issues posteriores siguen pendientes.

Fuentes científicas de lectura:

- [#92, protocolo y separación por grupos](issue_92_protocolo_ritmos_ecg.md).
- [#95, candidatos, presupuesto y recursos](issue_95_candidatos_entorno_ritmos.md), §§6 y 9–11.
- [#103, construcción y decisión temporal](issue_103_dataset_desarrollo_ritmos.md).
- [#104, identidad de preparación](issue_104_preparacion_perfiles_ecg.md).
- [#105, comparación publicada y reasignación de cupos](issue_105_metodos_publicados_comparacion_propia.md).
- [#109, referencias iniciales](issue_109_referencias_iniciales_cierre.md) y [cierre S8](../sprint/cierreSprint08.md).

También se contrastaron el plan local aprobado S9-01, el contexto post-S8 y la planificación viva. No se modificaron esos documentos locales. El acuerdo de ejecución mantiene #124 penúltima y #128 última, sin ejecutar ninguna de ellas aquí.

El preflight encontró `develop` limpio, sincronizado con la referencia local `origin/develop`, sin rama #120 previa ni cambios inesperados. Se creó exclusivamente la rama local indicada. No se consultó GitHub para certificar estados remotos.

## 2. Entregables y reutilización

| Archivo | Función |
|---|---|
| [operational_evaluation.py](../../ml/src/rhythm/operational_evaluation.py) | Evaluador puro de clases, abstenciones, grupos, identidad y scores opcionales |
| [evaluation_guards.py](../../ml/src/rhythm/evaluation_guards.py) | Identidad científica, alineación, X sin metadata privilegiada y autorización anterior a lectura |
| [attempt_ledger.py](../../ml/src/rhythm/attempt_ledger.py) | Adaptador histórico de lectura, borradores, reservas, estados, cupos y persistencia atómica |
| [cost_protocol.py](../../ml/src/rhythm/cost_protocol.py) | Política determinista y plantilla comprobable, sin benchmark |
| [evaluacion_preregistro_v1.json](../../ml/configs/rhythm_v1/evaluacion_preregistro_v1.json) | Contrato versionable, fuentes/hashes, poblaciones, snapshot histórico y plantillas pendientes |
| [test_operational_evaluation.py](../../ml/tests/test_operational_evaluation.py) | Fixtures y regresiones de métricas |
| [test_evaluation_guards.py](../../ml/tests/test_evaluation_guards.py) | Rechazos de leakage, grupos, reloj, identidad, rutas y test simulado |
| [test_attempt_ledger.py](../../ml/tests/test_attempt_ledger.py) | Contabilidad, fallos, concurrencia, atomicidad y límites |
| [test_cost_protocol.py](../../ml/tests/test_cost_protocol.py) | Costes no medidos, selección, unidades, inventario y validación |
| [test_rhythm_evaluation_contract.py](../../ml/tests/test_rhythm_evaluation_contract.py) | Integración con contratos y metadata de desarrollo permitida |
| [run_issue120_safe_tests.py](../../ml/tests/run_issue120_safe_tests.py) | Arnés protector reproducible que ejecuta solo las siete suites auditadas |
| Este documento | Contratos, validaciones, evidencias y límites |

Se reutilizan la serialización canónica de #103/#109, las identidades existentes, los índices, la receta de coste y los ledgers persistidos. No se altera ningún módulo histórico. El evaluador anterior es 2×2 y no define abstención operacional, por lo que no se fuerza su reutilización para 2×3. Los módulos nuevos no importan estimadores, runners de entrenamiento, PyTorch ni WFDB. Los helpers de hash siguen la receta existente sin arrastrar imports científicos al módulo nuevo.

## 3. Identidad y población

La tarea es `rhythm_N_AFIB_v1`, N=0 y AFIB=1 positiva. No se equipara N de latidos con ritmo normal ni con paciente sano. Entrada científica: MIT-BIH original, MLII por nombre, mV, 360 Hz, 10 s/3.600 muestras, rejilla 0, stride L, ventanas completas y pureza 100 %. Preparación común identidad #104. No se cambian G2, filtro, duración, normalización, split ni dataset.

| Identidad histórica | Valor |
|---|---|
| Split, SHA-256 de bytes | `28459b8816b6fd50f7a2c4d0860001f6488f4273b93f7c99b9f814311807af6c` |
| Preparación #104 | `mitbih_mlii_identity_v1/1.0.0/sha256:46785b2f414c9c9403fd3bddf559a496b80d4aeeb5ad1e3e61957780232cda5e` |
| G2 | `g2_simple_ecg_v1/1.0.0/sha256:4b7f23370891be7ddf07db8aa3fbe090b1251b87be25543b9d7c983db63f96ee` |
| IDs train, hash canónico ordenado | `8cf245d89a6f483c1f00aaf04cf859cc4f11dea6370d661f2c2a9fe04d08a13f` |
| IDs validation, hash canónico ordenado | `bf110fcc7728f1fd068e60e257415dc73e1c722cb3c00739975de15ba764aa6f` |
| Índice común, SHA-256 de bytes | `8f59e82d40d94d75bcbfc4f867901debb194ba80002412b926d7501202c3b88c` |
| Modelo de latidos #85, solo hash del binario | `42219934ea662d8987a499ff9dd84326c5a587f9f1085021cb31a173e5f3425e` |

| Desarrollo 10 s | Total | N | AFIB | Grupos |
|---|---:|---:|---:|---:|
| Train | 4.165 | 3.883 | 282 | 27 |
| Validation objetivo | 1.154 | 1.019 | 135 | 8 |

AFIB train: 201/202=111, 210=169, 222=2. AFIB validation: 203=126, 217=9. La concentración en 203 y la fragilidad de 222 se conservan. No se interpretan ventanas como sujetos independientes. 201/202 comparten grupo y mantienen registros/relojes distintos.

La comprobación de poblaciones leyó exclusivamente `main_index.jsonl` y `common_validation.jsonl` de Fase A, después de verificar sus hashes. Son metadata de desarrollo con referencia de clase separada de X. No se abrieron arrays ECG ni anotaciones WFDB. La lectura del split utiliza la pertenencia train/validation y su identidad, sin consultar el soporte científico reservado.

Los hashes de archivos se calculan sobre bytes. Los hashes canónicos utilizan SHA-256 de JSON UTF-8, claves ordenadas, `ensure_ascii=False`, separadores compactos y `allow_nan=False`. El hash de contrato excluye únicamente `config_hash`. Las identidades históricas no se recalculan para sustituirlas. El contrato nuevo identifica infraestructura, no una ejecución científica nueva. Su `config_hash` canónico final es `87f5f14668a167211754f4be03ec0173afcca6598b47de5dc2d59840840e6e4c`. Las cuatro implementaciones nuevas tienen SHA-256 en `implementation_refs`.

## 4. Evaluador operacional

`evaluate_windows` recibe `authorized_ids`, `window_ids`, `predicted_ids`, `y_true`, `group_ids`, `y_pred`, `identity` y `expected_identity`. Los tres vectores de IDs son únicos e idénticos en contenido y orden. Las tablas de etiquetas y grupos deben proceder del índice validado. No se ordenan ni emparejan filas automáticamente. Una población vacía, valores inválidos o identidades diferentes producen error.

La identidad de evaluación identifica tarea, split, receta y población. El evaluador contrasta `population_ids_sha256` con los IDs autorizados reales y `reference_rows_sha256` con las filas ordenadas `{window_id, target_class, group_id}`. Cambiar conjuntamente IDs, etiquetas o grupos no permite conservar una identidad antigua. La representación y el modelo se identifican por separado en el preregistro, ya que una comparación puede incluir representaciones distintas sobre la misma población. `expected_identity` debe venir de la configuración revisada, no de la misma predicción que se desea aceptar.

Salidas permitidas: `0`, `1` o `"unavailable"`. Una salida no disponible exige estado y motivo separados. No se transforma `None`, NaN o un valor ausente en N. Scores AFIB opcionales requieren tipo, fuente y declaración de calibración. No se recalibran ni se convierten en decisiones. Una salida unavailable tiene score nulo.

Para la matriz `[[a,b,c],[d,e,f]]`:

| Real / predicho | N | AFIB | unavailable |
|---|---:|---:|---:|
| N | a | b | c |
| AFIB | d | e | f |

- N: TP=a, FP=d, FN=b+c, TN disponible=e.
- AFIB: TP=e, FP=b, FN=d+f, TN disponible=a.
- F1 N=`2a/(2a+b+c+d)`.
- F1 AFIB=`2e/(2e+b+d+f)`.
- Macro-F1 operacional: media de ambos F1, manteniendo todas las ventanas objetivo.
- Recall AFIB=`e/(d+e+f)`.
- Especificidad operacional AFIB / reconocimiento N=`a/(a+b+c)`.
- Balanced accuracy operacional: media de ambos recalls.
- Cobertura=`(a+b+d+e)/(a+b+c+d+e+f)`.

Las indisponibilidades cuentan como FN de su clase real y no crean FP de otra clase. Esta penalización no elimina toda ventaja posible de abstenerse frente a una predicción errónea. La cobertura y el análisis condicionado deben publicarse junto con las métricas principales. Los negativos no disponibles se publican por separado de TN. Por eso `TN/(TN+FP)` sobre los negativos con decisión no reproduce la especificidad operacional.

Una clase sin soporte real tiene recall y F1 `null`/NA. Las medias binarias quedan NA si falta una clase. Si existe soporte pero no predicciones de una clase, su precisión se publica como 0 con `precision_defined=False` y denominador 0 explícito, conservando la convención histórica `zero_division=0`. Sin soporte ni predicciones, la precisión es NA. Con ambas clases presentes y todas las salidas unavailable, F1, recalls y balanced accuracy son 0, sin borrar ventanas.

Los resultados por grupo conservan soporte, matriz, IDs, motivos y métricas. No se promedian ceros artificiales de grupos monoclase. El análisis opcional sobre disponibles se rotula `SECONDARY_CONDITIONAL_ON_AVAILABLE`, conserva IDs/denominadores y nunca sustituye `PRIMARY_OPERATIONAL` sobre las 1.154 ventanas.

## 5. Guardas y flujo de lectura

1. `load_evaluation_contract` autoriza una ruta fija antes de resolver/abrir. Verifica esquema, hash canónico, fuentes exactas, código de infraestructura y pertenencia train/validation contra la asignación persistida.
2. `load_development_indices` acepta solo las dos rutas de índices A indicadas, verifica bytes contra manifiesto A y valida IDs, orden, grupos, rejilla, clase, canal, unidades y reloj. No carga señales.
3. `validate_scientific_identity` fija la tarea de ritmos, split, preparación, mapping, fuente y población. `assert_alignment` exige el orden autorizado también para máscaras y predicciones.
4. `validate_feature_input` admite exclusivamente una matriz numérica finita con columnas declaradas y orden fijo. Rechaza etiquetas, anotaciones, grupos, metadata anidada y la tarea de latidos. La referencia `y_true` permanece fuera de X.
5. `DevelopmentReader` aplica allowlist exacta de rutas/hashes/partición/registros antes de `resolve`, hash o lector. Sus registros deben pertenecer al desarrollo congelado de ese split. Deniega test, RAW, capturas propias, rutas ajenas, traversal y symlinks.

Las pruebas adversariales utilizan un identificador ficticio de test y un lector espía. El rechazo ocurre sin llamar al lector ni resolver la ruta prohibida. No se utiliza el conjunto científico test para probar la guarda.

Límites: la infraestructura no es un sandbox de sistema operativo. La configuración/allowlist esperadas son una entrada confiable revisada. Ningún validador de columnas puede detectar por sí solo una etiqueta numérica disfrazada con un nombre legítimo. También se debe revisar el extractor y su procedencia. Los runners posteriores deberán integrar estas guardas antes de sus lecturas y ejecución.

## 6. Preregistro, ledger y presupuesto

Campos comunes obligatorios de una reserva: categoría, familia, configuración, representación, seed, protocolo, split, receta, hashes de configuración/población/código, entorno y recursos. El mínimo común de entorno exige `python_version`, `platform`, `libraries` y `dependencies_sha256` coherente con esas versiones declaradas. Recursos exige `compute_backend`, `cpu_threads`, `maximum_wall_seconds` y `maximum_process_rss_bytes` positivos, con `gpu_device` si se usa CUDA. Un placeholder no permite reservar ni consume cupo. Esto valida la declaración, no certifica por sí mismo el entorno físico. Los campos específicos de las técnicas tienen plantillas con valores pendientes. `PREREG_TEMPLATE_READY` no significa `METHOD_PREREGISTERED`, smoke pasado o fit ejecutado.

`load_historical_consumption` lee solo los dos JSON de ledger exactos de #103/#109, con hashes anclados en el contrato. Importa un snapshot de dos RF de duración y un cribado Dummy. No migra ni reescribe los ledgers originales.

El ciclo de vida diferencia:

- `DRAFT`: borrador, no consume. Puede quedar `BLOCKED` sin consumo.
- `RESERVED`: preregistro validado y cupo consumido de forma conservadora antes de cualquier ejecución.
- `STARTED`: intento iniciado, conserva consumo.
- `COMPLETED`, `FAILED`, `INTERRUPTED`, `CENSORED`, `BLOCKED`: estados terminales. Los fallos exigen motivo y no liberan una reserva previa.

No se reutilizan IDs ni se reabren terminales. Un borrador bloqueado nunca sirve como antecedente de un retry técnico. Los reintentos se contabilizan y conservan el vínculo a una invocación previa reservada. El primer refit post-freeze solo se puede reservar cuando todos los intentos pre-freeze ya reservados/iniciados están cerrados. Después no se aceptan nuevas reservas ni nuevos `STARTED` pre-freeze, smoke o QRS. El cierre administrativo de fallos/interrupciones/censuras mantiene el consumo y no autoriza otra ejecución. El segundo refit autorizado sigue permitido.

Las categorías finalistas requieren un snapshot invariante y su hash, separado del hash variable del run. Representación, receta e hiperparámetros quedan anclados con `finalist_ref`. Las seeds conservan población y solo cambia su semilla. Los controles por sujeto y refits pueden cambiar la población conforme a su categoría y presupuesto fijo. El control RR ideal declara explícitamente la referencia anotada, sin cambiar el modelo seleccionado o incorporarse al ranking. Los hiperparámetros legítimos nulos, como `max_depth=None`, no se confunden con metadata de entorno pendiente. El ledger nuevo usa `rhythm_attempt_ledger/1.1.0`, sin migrar #103/#109.

Persistencia: lock `flock` entre procesos cooperantes, temporal exclusivo, `fsync`, reemplazo atómico y `fsync` de directorio. La relectura valida secuencia y cadena de hashes antes de añadir eventos. Los tests simulan doble llamada, procesos concurrentes y fallo del reemplazo. Una interrupción después de persistir la reserva no reinicia su contador.

La ruta futura única es `ml/reports/rhythm_v1/sprint09/attempts.json`, ignorada por Git. No se ha creado en #120. El nombre evita interferir con la guarda histórica de #109 que rechaza otros `*ledger*.json`. Leer el presupuesto o construir el objeto no reserva cupo ni crea el archivo.

| Categoría | Máximo | Consumido histórico | Restante | #120 |
|---|---:|---:|---:|---:|
| Duración/preparación/stride | 6 | 2 | 4 | 0 |
| Cribado | 9 | 1 Dummy | 8 | 0 |
| Refinamiento | 6 | 0 | 6 | 0 |
| Seeds adicionales | 4 | 0 | 4 | 0 |
| Controles por sujeto | 10 | 0 | 10 | 0 |
| RR ideal | 1 | 0 | 1 | 0 |
| **Científicos pre-freeze** | **36** | **3** | **33 no fungibles** | **0** |
| Smoke iniciales + reintentos globales | 9+2 | 0 | 11 | 0 |
| Configuraciones QRS | 2 | 0 | 2 | 0 |
| Refits post-freeze | 2 | 0 | 2 | 0 |

Se comprueban también subcupos: dos variantes de refinamiento por cada una de hasta tres familias, dos configuraciones finalistas, seeds 43/44 únicas, cinco controles prefijados por finalista, un refit por finalista y dos retries smoke globales. Andreotti ocupa el slot reasignado de PatchTST y no tiene refinamiento por defecto. No se reactiva PatchTST ni se suman categorías como bolsa libre.

El hash `policy_sha256` del ledger identifica sus cotas `CAPS`. Las demás reglas se identifican mediante el hash del código en el contrato. La cadena protege corrupción accidental, no es firma digital contra un operador que reescriba deliberadamente todo el historial. La ruta única y la conservación de los archivos son obligaciones operativas, no una protección frente a borrar o crear otro ledger por fuera de la API.

## 7. Coste preparado, sin medición

`make_cost_policy` fija la población antes de observar resultados. Se conserva el round-robin de grupos ordenados de #103 y el orden original dentro de grupo. Para desarrollo actual reproduce exactamente sus 100 IDs:

```text
cost_window_ids_sha256 = d74e71e847a920c00fda7e9d1b6985829d465414474dcf871721865aa422da3a
batch = 1
warmups = 10
cost_experiment_executed_in_issue120 = NO
```

Los diez calentamientos futuros ocurren después del ajuste y antes de medir, sobre las primeras diez ventanas seleccionadas en orden. Con fixtures de menos de diez se cicla la misma muestra para completar diez. No se eligen ventanas por acierto, disponibilidad o error. Una técnica que no produzca decisión en un ID conserva ese ID, su estado y su motivo.

La plantilla recoge:

- Tiempos de fit, preparación, extracción G1/G2, transferencia, modelo e inferencia completa. Reloj `time.perf_counter`, monotónico de tiempo transcurrido. GPU sincronizada antes/después cuando proceda.
- Latencia batch 1, tiempos por ID, mediana y p95 lineal. Se separa carga de disco/modelo, espera de adquisición y entrenamiento. Los tiempos de fases no se suponen aditivos.
- CPU/GPU, RAM, CUDA/driver, versiones, hilos, batch de entrenamiento, seed y determinismo.
- RSS y memoria CUDA máxima asignada/reservada, con unidades y origen explícito.
- Parámetros entrenables/totales e inventario de modelo/receta/transformaciones, formato, SHA-256 y tamaño en bytes.
- Estado de predicción disponible, no disponible, fallida o no medida por cada ID, independiente del éxito del cronómetro.

Todos los valores de #120 están en `NOT_MEASURED`, sin inventar ceros o recursos observados. `elapsed_seconds` se prueba con lecturas de reloj falsas. Los validadores rechazan datos no finitos, unidades inconsistentes, IDs omitidos y resúmenes que no reproducen las observaciones aportadas. El registro `rhythm_cost_record/1.1.0` distingue `TEMPLATE_NOT_EXECUTED`, `PARTIALLY_MEASURED` y `MEASURED`. Este último exige entorno común y contexto completos y todas las observaciones aplicables. `execution_context` declara método, backend, dispositivo usado y etapas G1/G2/transferencia. CUDA disponible no significa GPU utilizada. `NOT_APPLICABLE` lleva razón explícita y ningún valor numérico: no se inventan memoria CUDA=0 en CPU ni parámetros entrenables de un método para el que no se definió ese recuento. Los faltantes aplicables permanecen incompletos. Las rutas de inventario deben ser POSIX canónicas, sin alias `./` o `//` que dupliquen tamaños. La política de muestreo conserva su versión y los cien IDs históricos.

La plantilla no ejecuta guardas de recursos sobre un entrenamiento inexistente. El contrato conserva los límites de #95: dos horas de pared por ajuste inicial/refinado, RSS operativo 10 GiB y un proceso de entrenamiento GPU. Los futuros runners deberán aplicarlos y registrar censura cuando corresponda.

## 8. Validación realizada

| Suite | Pruebas | Resultado |
|---|---:|---|
| `test_operational_evaluation.py` | 29 | PASS |
| `test_evaluation_guards.py` | 19 | PASS |
| `test_attempt_ledger.py` | 45 | PASS |
| `test_cost_protocol.py` | 31 | PASS |
| `test_rhythm_evaluation_contract.py` | 15 | PASS |
| `test_initial_baselines.py`, histórica | 26 | PASS |
| `test_compare_duration.py`, histórica | 23 | PASS |
| **Total** | **188** | **188 PASS, 0 FAIL, 0 ERROR, 0 SKIP** |

Las cinco suites nuevas suman 139 pruebas. Las dos históricas añaden 49. Los fixtures no contienen señal clínica. La integración de población solo consulta los dos índices de metadata autorizados. En un clon sin esos índices, esa parte se omite explícitamente y no reconstruye datos.

La ejecución conjunta utiliza ahora el arnés versionable `ml/tests/run_issue120_safe_tests.py`, con cero intentos prohibidos. Su SHA queda registrado en `verification_harness_ref` y se valida al cargar el contrato. El arnés anterior temporal no se presenta como única vía de reproducción. Solo autorizó `main_index.jsonl` y `common_validation.jsonl` dentro de datos procesados. Además bloqueó `fit`/`predict` de RF y Dummy reales. La recarga de un estimador falso creado por la suite histórica se permitió únicamente en su directorio temporal. No se cargaron modelos históricos. El primer arnés bloqueaba también esa recarga falsa y produjo un fallo de infraestructura de prueba, resuelto delimitando el permiso al temporal, sin modificar la suite histórica.

**No se ejecutó `initial_baselines.py --verify-only`:** aunque es de lectura, su implementación recarga Dummy y llama `predict`, prohibido expresamente en #120. Tampoco se ejecutaron notebooks, preflight de #103, QRS, smoke, fits o construcción de datos.

Regresión calculada exclusivamente desde matrices guardadas, con tolerancia absoluta `1e-15` por aritmética IEEE-754:

| Referencia | Matriz histórica | Macro-F1 | Balanced accuracy | Recall AFIB |
|---|---|---:|---:|---:|
| Dummy | `[[1019,0],[135,0]]` | 0.4689369535204786 | 0.5 | 0 |
| RF-G2 10 s | `[[974,45],[134,1]]` | 0.463446817684753 | 0.48162323265365464 | 1/135 |

Solo se añade una tercera columna de ceros al evaluar esas matrices en el contrato 2×3. Se contrastan también precisión, recall y F1 de ambas clases con el manifiesto #109. No se generaron nuevas predicciones, ni siquiera para sustituir las históricas. Los resultados adversos permanecen intactos.

La lectura de un ledger ausente se prueba en un temporal. Para un ledger local ya existente se comparan bytes y presupuesto antes/después de leerlo, sin exigir cero reservas, borrarlo o reiniciarlo. Así las pruebas no dejan de pasar cuando se use correctamente la infraestructura.

Comando conjunto protector, desde la raíz y sin instalar dependencias:

```bash
.venv-ritmos/bin/python -B ml/tests/run_issue120_safe_tests.py
```

Comandos individuales:

```bash
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_operational_evaluation.py'
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_evaluation_guards.py'
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_attempt_ledger.py'
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_cost_protocol.py'
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_rhythm_evaluation_contract.py'
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_initial_baselines.py'
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_compare_duration.py'
git diff --check
git status --short
```

Las suites históricas se inspeccionaron antes de ejecutarlas. Usan estimadores falsos y datos temporales. Ninguna requiere señales train/validation reales ni test reservado.

## 9. Integridad, privacidad y límites

El snapshot inicial contiene 188 archivos previamente versionados y 67 artefactos históricos locales: 42 A, 17 B y 8 de #109. Se conserva también el hash del modelo #85. Las comprobaciones finales confirman igualdad de todos esos bytes. No se modifica ningún archivo previamente versionado, entorno, requisito, señal, modelo o informe científico histórico.

Los doce entregables nuevos se revisaron por separado con diff no-index, ya que `git diff` normal no muestra archivos untracked. UTF-8, diez AST Python, JSON sin duplicados/no finitos, enlaces relativos, whitespace y revisión de privacidad: PASS. `git diff --check`: PASS. Los 188 archivos previos y los 67 artefactos históricos conservan sus hashes. No hay archivos inesperados ni cambios en el índice de Git. No se añaden ECG, capturas propias, arrays, modelos, credenciales, rutas personales, certificados, BIN/ELF ni entornos. Los índices, modelos, informes detallados y ledgers científicos continúan locales/ignored.

No se edita firmware, backend, frontend, memoria académica, bibliografía o PDF. No se instalan dependencias. El sistema no se presenta como detector de AFIB validado clínicamente. Las guardas y pruebas de infraestructura no prueban utilidad clínica, validez de G1 o capacidad de una arquitectura futura.

## 10. Gates posteriores y aceptación local

| Issue | Pendiente antes de ejecutar | Infraestructura disponible |
|---|---|---|
| #121 | Parámetros XQRS, mapping de beats, bordes, fórmulas G1/unidades/ddof y criterios de aceptación | Plantilla pendiente, categorías QRS, población/guardas, evaluación y coste |
| #122 | Gate QRS y soporte PASS, train efectivo, configuración específica y smoke | Registro de intento RF, matriz operacional/condicional, referencias históricas sin repetir |
| #123 | Topología FCN, normalización intrínseca, loss, optimizer, batch y patience | Plantilla pendiente, cupos de smoke/cribado y evaluación/coste comunes |
| #126 | Topología TST, recursos y batch técnico | Plantilla pendiente y cupos técnicos globales, sin smoke realizado |
| #127 | Configuraciones SVM/LightGBM, escalado de train y decisiones de ajuste | Plantillas pendientes y categorías de cribado, sin modelos ejecutados |

- [x] Evaluador 2×3, grupos/NA y abstenciones con denominadores completos.
- [x] Regresión aritmética de Dummy/RF desde matrices persistidas.
- [x] Preregistros, estados y categorías con reservas conservadoras y fallos no reiniciables.
- [x] Guardas de test antes de lectura, identidad, grupos, orden y metadata fuera de X.
- [x] Plantilla completa de costes y población determinista sin benchmark.
- [x] Fixtures adversariales y suites seguras superadas.
- [x] Código/documentación local revisables y presupuesto científico #120 cero.
- [x] Ciencia histórica, #85, test y ámbitos excluidos preservados.
- [x] Sin stage, commit, push, PR, merge o cierre remoto.

```text
SCIENTIFIC_FITS_NEW = 0
SMOKE_ARCHITECTURES_NEW = 0
QRS_CONFIGURATIONS_NEW = 0
HISTORICAL_RF_PREDICT_NEW = 0
HISTORICAL_DUMMY_PREDICT_NEW = 0
RHYTHM_TEST_READ = NO
HEARTBEAT_85_CHANGED = NO
ISSUE120_IMPLEMENTED_AND_TESTED_LOCAL
```

Siguiente paso único: revisar el diff local y cerrar esta fase de implementación de #120. No iniciar #121 ni realizar acciones remotas automáticamente.


## 11. Auditoría independiente y correcciones del 14/10/2026

El informe externo `auditoria_issue120_2026-10-14.md` detectó seis casos reales de infraestructura. Se reprodujeron antes de corregirlos. La valoración inicial basada en 154 pruebas no bastaba para declarar cubiertos esos contratos y queda sustituida por esta revisión. No había motivo para repetir experimentos científicos.

| Hallazgo | Reproducción previa | Corrección y regresión |
|---|---|---|
| H1 Entorno/recursos pendientes aceptados | Reserva con placeholders aceptada | Mínimo común semántico, versiones/hash coherente y recursos concretos antes de reservar |
| H2 Finalista cambia representación entre seeds | Dos runs incompatibles aceptados como mismo finalista | Snapshot invariante anclado, separado del hash de ejecución y con variaciones por categoría |
| H3 STARTED pre-freeze tardío | Inicio antes reservado aceptado tras barrera | Cierre previo de intentos pendientes y prohibición defensiva de nuevos inicios |
| H4 Test exige ledger nunca utilizado | Un ledger temporal con reserva válida hacía fallar la prueba | Lectura ausente en temporal y verificación no destructiva de un ledger existente |
| H5 Coste MEASURED incompleto | Registro sin entorno/parámetros o memoria GPU aplicable aceptado | Aplicabilidad explícita, N/A con razón y MEASURED condicionado a campos completos |
| H5b Doble conteo por alias de ruta | `models/file` y `models/./file` aceptados conjuntamente | Rechazo de rutas no canónicas sin abrir artefactos ni deduplicar archivos distintos por hash |

Evidencia de regresiones antes de cambiar módulos: ledger, cuatro fallos en 32 pruebas; costes, cuatro fallos en cuatro regresiones dirigidas y cinco subcasos adicionales de placeholders; H4, un fallo en dos pruebas dirigidas con un ledger temporal ya reservado. Las suites corregidas pasan en el entorno local. Ninguna reproducción ejecutó ciencia o escribió en el ledger real.

Se contrastaron además, de forma independiente y solo con fixtures, 4.095 matrices 2×3 no vacías con conteos 0..3 frente a fracciones racionales y 250 casos aleatorios seed `20261014`. Resultado PASS para aritmética, grupos, orden, serialización e inmutabilidad. Estas comprobaciones complementarias no se suman al número de tests unittest.

El auditor externo había ejecutado 94 pruebas en otro entorno con adjuntos incompletos, no las 154 locales ni las 188 actuales. No se le atribuye certificación del sistema de archivos, de los artefactos privados o de Git remoto. La conservación de 188 archivos previos, 67 artefactos históricos y #85 se comprueba localmente mediante sus hashes.

Solo cambian la infraestructura nueva #120 y su evidencia. El hash previo `d4cd3aab471478707ae17c1b11845ae4577c6ceeafdab2796bf581c5b8bab925` identifica el checkpoint auditado, no el contrato corregido. Ningún hash de #103/#109/#85 se sustituye. La política de coste conserva exactamente los cien IDs y todos los valores de la plantilla permanecen sin medir.

### Ejemplos mínimos sin ejecución científica

Desde una sesión Python con `ml/src/rhythm` en el path:

```python
from pathlib import Path
from evaluation_guards import load_evaluation_contract, load_development_indices
from attempt_ledger import AttemptLedger, method_preregistration_template
from cost_protocol import make_cost_record, validate_cost_record
from operational_evaluation import metrics_from_confusion

root = Path.cwd()  # raíz del repositorio
contract = load_evaluation_contract(root)
indices, common = load_development_indices(root, contract)  # solo metadata
historical = contract["historical_budget_snapshot"]
ledger = AttemptLedger(root / contract["future_ledger_path"], historical)
budget = ledger.budget()  # no crea archivo ni reserva un intento
pending = method_preregistration_template("FCN_1D")  # parámetros pendientes
cost = make_cost_record(contract["cost_policy"])  # todo NOT_MEASURED
validate_cost_record(cost, contract["cost_policy"])
report = metrics_from_confusion([[1019, 0, 0], [135, 0, 0]])  # matriz guardada
```

Para evaluar salidas futuras, el runner deberá verificar primero contrato y población, mantener `y_true`/grupos fuera de X, validar el preregistro específico y reservar el intento antes de iniciarlo. Después registrará su resultado o fallo sin liberar cupo. `evaluate_windows` recibe únicamente salidas ya identificadas y contrasta los hashes de IDs/filas con la identidad confiable. Este ejemplo no reserva ni inicia nada, no carga señales/modelos y no pasa los gates de #121–#127.
