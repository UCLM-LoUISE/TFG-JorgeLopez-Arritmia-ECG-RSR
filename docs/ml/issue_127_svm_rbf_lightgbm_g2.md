# Issue #127 — SVM RBF y LightGBM sobre G2: preparación de Fase A

## Lectura de continuidad — 29/10/2026

El estado de Fase A que aparece debajo es histórico. El resultado científico posterior está en **§16: B1 completada**, con dos smokes y dos fits sin reintentos. SVM detectó 5/135 AFIB y LightGBM 0/135; sus macro-F1 fueron 0,4434343185 y 0,4689369535. La aceptación de una entrega reproducible no convierte esas cifras en un clasificador adecuado ni habilita nuevos ajustes.

La comparación posterior con las otras familias, los controles FCN y la consulta académica pendiente figuran en [estado_ia_ritmos_2026-10-29.md](estado_ia_ritmos_2026-10-29.md). Se conservan literalmente las fases y evidencias inferiores, incluidos sus estados DRAFT/NOT_PERFORMED anteriores a B1. No se ejecutan modelos, se renuevan autorizaciones ni se verifica el estado remoto de la issue.

**Fecha:** 16/10/2026. **Rama:** `feat/issue-127-svm-rbf-lightgbm-g2`. **Base esperada:** `develop`, `9ce2423`, integración de #126 mediante PR #133.

**Estado vigente al 17/10/2026:** `ISSUE127_PHASE_A_ACCEPTED_READY_FOR_B_DECISION`. Aceptación técnica de la ingeniería de Fase A, según la revisión de §14. Configuraciones y manifiesto continúan `DRAFT`, con `sealed=false`; `B_AUTHORIZED=NO`. No se autoriza reservar, entrenar o medir con señales reales y #127 no está terminada.

> Los apartados 1–13 conservan el checkpoint histórico H11 del 16/10, incluidas sus identidades, pruebas y pendientes de aquella fecha. La revisión del 17/10 completa la preparación de la comparación y del método integral en §14. Las latencias científicas integrales siguen sin medirse. Las identidades actuales y sus diferencias respecto a H11 están en §14; no se reescribe el manifiesto H11 conservado.

## 1. Objetivo y autoridades

Preparar una única referencia de margen SVM RBF y una de boosting LightGBM, ambas sobre las seis características G2 congeladas. El objetivo posterior es ampliar mecanismos de clasificación bajo condiciones comparables, sin exigir superar las referencias existentes ni buscar hiperparámetros a partir de validation.

Autoridades locales:

- [#92: protocolo](issue_92_protocolo_ritmos_ecg.md), especialmente soporte, agrupación, pureza, temporalidad y reserva de test.
- [#95: candidatos y presupuesto](issue_95_candidatos_entorno_ritmos.md), §§3–4 y §§9–10: pipeline SVM, LightGBM CPU, cotas, smoke, promoción y costes.
- [#103: construcción y duración](issue_103_dataset_desarrollo_ritmos.md), §§Q–R: G2, preparación, poblaciones e identidades.
- [#104: preparación](issue_104_preparacion_perfiles_ecg.md): identidad MLII/mV/360 Hz y separación del filtro visual.
- [#105: comparación publicada y propia](issue_105_metodos_publicados_comparacion_propia.md), §§7–9: G1 condicionado y ramas sin RR independientes.
- [#109: referencias históricas](issue_109_referencias_iniciales_cierre.md): RF reutilizado y único Dummy, preservados.
- [#120: infraestructura](issue_120_preregistro_evaluacion_reproducible.md): evaluador, guardas, contabilidad y coste.
- [#123: FCN](issue_123_fcn_inicial_ritmos.md): referencia congelada; no aporta pesos ni normalización a los nuevos clásicos.
- [#126: TST](issue_126_tst_zerveas_topologia_recursos.md): smoke histórico y verificación independiente del saldo futuro.

El plan aprobado de Sprint 09, bloque S9-08/#127, mantiene P1, M, SHOULD y 3–5 h **estimadas** para las dos configuraciones base. Su alcance exige hasta dos smokes iniciales y dos fits, sin ajustes adicionales. La fase actual es un paso previo de ingeniería y no consume esos cupos.

La consulta remota de #127 no resultó accesible (404). El contenido se contrastó con el bloque S9-08 del plan local aprobado, `sprint09_plan_aprobado_2026-10-13.md`; no se afirma una nueva lectura de la issue o de sus comentarios en GitHub.

El gate de calidad de #121 mantiene G1 suspendido y #122 no ejecutada. Esta dependencia no impide trabajar sobre G2. No se añade QRS/G1/G3 ni se modifica el alcance de esas issues.

## 2. Qué se hereda y qué se propone ahora

| Decisión | Autoridad previa | Concreción nueva de Fase A |
|---|---|---|
| SVM RBF y scaler | #95 §3; scaler solo train y `probability=False` | C=1, gamma=scale, tol=0,001, shrinking, caché 200 MB y restantes parámetros explícitos |
| Iteraciones SVM | #95 §9.2: máximo 20.000 | Se fija esa cota; no aumentarla tras no convergencia |
| LightGBM CPU | #95 §3 | 15 hojas, learning rate 0,05, balance mediante ratio train y parámetros completos del wrapper |
| LightGBM y parada | #95 §9.2: máximo 500, posible early stopping 30 con métrica primaria | Se activa para cribado sobre macro-F1 operacional no ponderada; desactiva métrica nativa; primer empate conserva primera iteración |
| Recursos | #95 §10 y #120: 7.200 s y RSS 10 GiB | CPU con cuatro hilos objetivo y mínimo de 4 GiB RAM disponible antes de reservar; este mínimo es propuesta nueva, no una cifra atribuida a #95 |
| Smoke | #95 §9.2: fabricados y después lote pequeño de train | 64 filas fabricadas y 32 filas train predefinidas: primeras 16 por clase, unión en orden original |
| Reintentos | #127: cero ajustes adicionales y presupuesto acotado | Cero retries autorizados, aunque existan dos globales no consumidos |

No se ha identificado una configuración numérica previa contradictoria. Las propuestas se fijan antes de cualquier resultado nuevo de validation y permanecen sujetas a revisión independiente. Cambiar una configuración después de sellar exigirá una decisión explícita, sin sobrescribir el intento previo.

## 3. Preregistros DRAFT

- [SVM RBF G2 v1](../../ml/configs/rhythm_v1/svm_rbf_g2_v1.json).
- [LightGBM G2 v1](../../ml/configs/rhythm_v1/lightgbm_g2_v1.json).

Cada JSON declara familia, seed, población, representación, balance, scores, límites, entorno, política de smoke, presupuesto y estado sin autorización para Fase B. `config_hash` es SHA-256 del JSON UTF-8 con claves ordenadas, separadores compactos, `ensure_ascii=False` y `allow_nan=False`, excluyendo únicamente el propio campo. Las referencias de archivos usan SHA-256 de sus bytes.

| Configuración | Hash canónico DRAFT |
|---|---|
| `svm_rbf_g2_v1` | `f36046aa98400406c7667711b0243ce00dcd5f1c222433d9ff67328b39119f91` |
| `lightgbm_g2_v1` | `8db7611fcca60993401be2cb39efefef488768df0051c3c6bb2d2723d2b4ebfb` |

El [manifiesto de Fase A](../../ml/configs/rhythm_v1/classical_g2_phase_a_manifest_v1.json) registra código, configs, pruebas, entorno, autoridades y snapshot del ledger. Hash canónico: `be73452e2dc4aaad0be51e9e65219e4f572d04fe9cd525c4440f76d2a4416609`. SHA-256 de sus bytes: `1a4704c2ec9fb75d8245a2a1921eee3b06e07f4bde4256ebc041e3dc57c543e1`.

| Implementación | SHA-256 de archivo |
|---|---|
| `classical_g2_data.py` | `7898cd43e0b7012f3e417b6d8e507f77df56714319bc5e95712f709a460537a3` |
| `classical_g2_models.py` | `d5251b79e8388bead731938c21250a5c14804c295e8b42f2cafe0b98a7cf5a08` |
| `classical_g2_workflow.py` | `6de4a790263b46254e9ac8be7a49618e9625eb7a250473d63e627e0d1bbff88c` |
| `classical_g2_experiment.py` | `953a572d1b2747be517697e9d8965283a9faacab747e7b46501acb347d6aeae2` |

Estas identidades se registran aparte para evitar un hash circular entre código y configuración. El documento de informe no participa en el hash del manifiesto. Un manifiesto de ingeniería DRAFT no sustituye al futuro sellado anterior a una reserva real.

Entorno inspeccionado sin instalar o actualizar paquetes: Python 3.12.3, NumPy 2.4.4, SciPy 1.17.1, scikit-learn 1.8.0, LightGBM 4.6.0, joblib 1.5.3, psutil 7.2.2 y threadpoolctl 3.6.0. Se explicitan los parámetros del wrapper sklearn; los defaults nativos de LightGBM se vinculan a su versión 4.6.0 y la evidencia futura deberá conservar también `booster.params`. No se promete reproducibilidad binaria entre plataformas distintas.

## 4. Datos y separación de información

Se conserva MIT-BIH original 1.0.0, canal MLII, mV, 360 Hz, ventanas completas puras de 10 s/3.600 muestras, stride 3.600 y rejilla de origen 0 por registro. Las fuentes y relojes no se concatenan. N=0 y AFIB=1; ritmo N no equivale a paciente sano. RAW se conserva y el filtro visual no modifica la receta científica.

G2 mantiene el orden `std`, `median`, `iqr`, `rms`, `robust_range`, `mean_abs_diff`, `float64` y finitud. Referencia: `g2_simple_ecg_v1/1.0.0/sha256:4b7f23370891be7ddf07db8aa3fbe090b1251b87be25543b9d7c983db63f96ee`. No se recalcula G2 de desarrollo ni se regeneran arrays para entrenar.

| Población fija | Total | N | AFIB | Grupos |
|---|---:|---:|---:|---:|
| Train 10 s | 4.165 | 3.883 | 282 | 27 |
| Validation común | 1.154 | 1.019 | 135 | 8 |

Train AFIB: 201/202=111, 210=169 y 222=2. Validation AFIB: 203=126 y 217=9. Las ventanas no son sujetos independientes; 126/135 AFIB de validation proceden de 203. Se mantienen las limitaciones de soporte y no se reemplazan sujetos.

El [manifest B](../../ml/data/manifests/rhythm_duration_comparison_v1.json) identifica cuatro arrays oficiales `10s_{train,common_validation}_{X,y}.npy` y `window_references.json`. Las configuraciones copian sus hashes declarados. En Fase A los arrays no se abren ni se cargan para validar los modelos. Su lectura futura requerirá primero comprobar contrato, manifest, allowlist, identidad, etiquetas/IDs/grupos y SHA-256, y después `np.load(..., allow_pickle=False)`.

El [lector G2](../../ml/src/rhythm/classical_g2_data.py) conserva las guardas de #120. X es exclusivamente `(N,6)`; etiquetas, grupos, ID, registro, tiempo, edad y anotaciones quedan separados. Se exige el orden original autorizado y no se realinean automáticamente filas o predicciones discrepantes. No hay acceso a test, ECG propio/ADC, RAW, anotaciones WFDB ni artefactos de #85.

## 5. Modelos, selección y scores

Los [adaptadores CPU](../../ml/src/rhythm/classical_g2_models.py) utilizan componentes instalados y la evaluación operacional existente. No cargan datos implícitos ni reservan intentos al importarlos.

**SVM:** `Pipeline([('scaler', StandardScaler()), ('svc', SVC(...))])`. Scaler con `copy=True`, `with_mean=True`, `with_std=True`, ajustado exclusivamente con train y serializado junto al clasificador. Se verifican forma, orden, estadísticas aprendidas y finitud. Balance `n_train/(2*n_train_clase)` a través de `class_weight='balanced'`, sin pesos adicionales ni remuestreo.

SVC fija C=1, RBF, gamma=scale, probability=False, max_iter=20.000, tol=0,001, shrinking=True y caché 200 MB. Los defaults irrelevantes para RBF también se documentan: degree=3, coef0=0, decision_function_shape=ovr, break_ties=False y verbose=False. Seed 42 queda registrada; `random_state` no introduce aleatoriedad relevante de estimación de probabilidades con `probability=False`.

Las etiquetas proceden de `predict`. El score AFIB es `decision_function`, margen no calibrado con clases `[0,1]`; no se usa `predict_proba` ni se ajusta un umbral. `fit_status_`, `n_iter_`, `n_support_`, `ConvergenceWarning` y mensajes se conservan. No converger impide promocionar, conserva consumo y no permite otro fit con más iteraciones.

**LightGBM:** binario CPU, gbdt, 500 estimadores como cota, learning rate 0,05, 15 hojas, min_child_samples=20, max_depth=-1, min_split_gain=0, reg_alpha=reg_lambda=0, subsample=colsample_bytree=1, seed 42 y n_jobs=4. Se conservan min_child_weight=0,001, subsample_for_bin=200.000, subsample_freq=0 e importance_type=split. No se introduce búsqueda de parámetros nativos.

Único balance: `scale_pos_weight=n_train_N/n_train_AFIB`, calculado al ajustar exclusivamente sobre train autorizado. `class_weight=None`, `is_unbalance=False`, ningún sample_weight ni remuestreo adicional. El valor esperado de train completo procede de los conteos históricos 3883/282; no se aprende con validation.

En el futuro fit, `metric='None'` es la cadena literal que desactiva métricas nativas. Un callback verifica que la única observación es `validation/macro_f1`; `early_stopping(30, first_metric_only=True, min_delta=0.0)` conserva la primera iteración en empates. La macro-F1 es operacional y no ponderada. El callback de métrica usa AFIB si `p > 0.5`, con N en empate exacto, igual que `predict`. La aparición de `binary_logloss` invalida esta ruta antes de seleccionar.

Las etiquetas finales proceden de `predict`; `predict_proba[:,1]` es un score de tipo probabilidad **no calibrado**, especialmente por el balance de clases. No representa riesgo clínico. Se conservan best_iteration_, n_estimators_, evals_result_, versiones y avisos, incluidos mensajes sin split. Validation interviene legítimamente en la selección dentro de este fit: su resultado no es una evaluación final independiente.

## 6. Smoke y contabilidad futuros

La única invocación smoke por familia contiene dos subcomprobaciones técnicas consecutivas: primero el fixture fabricado de 64 filas y luego 32 filas de train. Cada subcomprobación crea un estimador fresco, sin conservar sus pesos para el fit científico. Se prueban forma, finitud, ajuste mínimo, predict y recarga. Sus resultados no seleccionan hiperparámetros ni se presentan como rendimiento de generalización.

El fixture usa `X=(arange(384).reshape(64,6)%31-15)/16`, float64, e `y=arange(64)%2`. Es una construcción de software, sin simulación fisiológica. El sublote toma las primeras 16 filas de cada clase del índice autorizado y conserva su orden original conjunto; sus IDs deben sellarse antes de reservar. No usa validation ni selecciona ventanas favorables. LightGBM técnico no utiliza early stopping ni selección por métrica; mantiene la cota de 500 iteraciones y nunca recibe validation en esa fase.

Cada fase futura debe identificar código, configuración, entorno, población y snapshot del ledger antes de reservar, usar un ID único y conservar `RESERVED → STARTED → terminal`. Un fallo posterior a reserva consume presupuesto. Una recuperación administrativa no relanza modelos ni reutiliza ID. Las escrituras deben ser atómicas, los artefactos create-only y la concurrencia controlada. Ninguna reserva se ejecuta en Fase A.

El [control de intentos](../../ml/src/rhythm/classical_g2_workflow.py) concentra esas operaciones reutilizando `AttemptLedger`. La [CLI](../../ml/src/rhythm/classical_g2_experiment.py) debe denegar por defecto `--prepare`, `--smoke` y `--fit`; su apertura posterior exige autorización de Fase B y un sello revisado. Las opciones de usuario no pueden alterar hiperparámetros, umbral, split o rutas de datos.

Secuencia prevista exclusivamente para una Fase B autorizada, que **no se ejecuta en esta revisión**:

```bash
.venv-ritmos/bin/python -B ml/src/rhythm/classical_g2_experiment.py --prepare svm --kind smoke
.venv-ritmos/bin/python -B ml/src/rhythm/classical_g2_experiment.py --smoke svm
.venv-ritmos/bin/python -B ml/src/rhythm/classical_g2_experiment.py --prepare svm --kind fit
.venv-ritmos/bin/python -B ml/src/rhythm/classical_g2_experiment.py --fit svm
.venv-ritmos/bin/python -B ml/src/rhythm/classical_g2_experiment.py --prepare lightgbm --kind smoke
.venv-ritmos/bin/python -B ml/src/rhythm/classical_g2_experiment.py --smoke lightgbm
.venv-ritmos/bin/python -B ml/src/rhythm/classical_g2_experiment.py --prepare lightgbm --kind fit
.venv-ritmos/bin/python -B ml/src/rhythm/classical_g2_experiment.py --fit lightgbm
```

Cada paso depende del permiso correspondiente, de la conservación de identidades y del resultado legítimo del anterior. La lista no constituye una autorización ni una orden de ejecución automática.

| Categoría | Saldo declarado anterior | Consumo autorizado Fase A | Proyección máxima tras ambas familias en Fase B |
|---|---:|---:|---:|
| Fits científicos | 4/36 | 0 | 6/36 |
| Smokes | 2/11 | 0 | 4/11 |
| Retries globales | 0/2 | 0 | 0/2 |
| QRS | 1/2 | 0 | 1/2 |

La proyección es condicional, no una ejecución efectuada. Si un smoke falla, no habilita el fit de su familia. Un resultado adverso válido del fit se conserva. Los intentos históricos RF/Dummy/FCN/TST no se repiten y las categorías no son intercambiables.

Los límites futuros son 7.200 s y 10 GiB RSS con supervisor capaz de terminar el proceso. Se observa el RSS del único worker, incluidos sus hilos, cada 50 ms; ese máximo muestreado puede omitir picos entre sondeos. Si no se obtiene ninguna muestra, se registra `sampled_peak_rss_bytes=null`, `rss_samples=0` y `rss_observation_status=NOT_MEASURED`, sin inventar un pico cero. El worker del fit comunica por separado su máximo `getrusage` cuando puede finalizar. No se promete contabilizar descendientes arbitrarios: estos adaptadores usan hilos, sin una granja de procesos. Se bloquea antes de reserva si no hay al menos 4 GiB disponibles. Esta cifra mínima es una nueva guarda propuesta, no una predicción de consumo ni una garantía de viabilidad. No se cambia después de observar un fallo sin revisión explícita.

El futuro registro privado `phase_b_authorization.json`, bajo el directorio ignored de informes de #127, deberá identificar `issue=127`, `phase=B`, `approved=true`, `approved_by`, `implementation_manifest_hash`, los `config_hashes` por familia y la lista exacta de `attempt_ids` autorizados. No existe como resultado de esta fase. Su formato es una guarda de aplicación, no una firma digital ni un sustituto de la autorización expresa del operador. `--prepare` crea un sello separado sin reservar; `--smoke` o `--fit` reservan únicamente después de validarlo y contrastar el snapshot del ledger. La política de IDs solo admite un smoke y un fit por familia.

La recuperación verifica hashes de resultado, supervisor y artefactos antes de recuperar un `COMPLETED`; no carga estimadores ni genera predicciones. Un proceso activo o de estado desconocido bloquea la recuperación. Un worker huérfano sin telemetría final queda interrumpido y no se repite. Se conservan diagnósticos y el estimador parcial disponible si el backend falla; ninguna de esas evidencias promociona el intento.

La revisión H6–H8 añade observaciones de precheck secuenciadas y encadenadas por SHA, recuperación tipada de JSON inválido y contraste del wall observado al terminar. Estas observaciones administrativas no autorizan volver a ejecutar un intento reservado; su detalle y sus regresiones se registran en §11.

Inmediatamente antes de reservar, y bajo el lock de campaña, se vuelven a comprobar los hashes de los arrays autorizados y, para un fit, la evidencia completa del smoke de esa misma configuración/implementación. Una corrupción entre `--prepare` y la ejecución bloquea sin consumo. El worker del fit vuelve a exigir ese smoke antes de cargar matrices. La corrupción o interrupción posterior a reserva conserva el consumo.

## 7. Evaluación y coste preparados

La futura evaluación usa `evaluate_windows` de #120 sobre las 1.154 ventanas, sus etiquetas/grupos separados y su identidad esperada. Conserva macro-F1 primaria, balanced accuracy, recall AFIB, especificidad N, confusión 2×3, indisponibilidad, cobertura y resultados por grupo. Un fallo genuino no se convierte en N, no se elimina por conveniencia ni se rellena con NaN transformado en cero.

La comparación con Dummy, RF-G2 y FCN requiere igualdad de población, soporte temporal y protocolo; no necesita entrenarlos o predecirlos otra vez. La interfaz `compare_persisted_evaluations` recibe informes operacionales normalizados e identidades externas verificadas; comprueba hashes, IDs, orden, etiquetas/grupos, denominadores y confusiones, y copia las métricas persistidas sin recalcularlas, ordenar un ranking o afirmar superioridad. Los resúmenes históricos 2×2 requieren una adaptación explícita auditada antes de usar esa interfaz: no se infiere su identidad ni se inventa detalle por grupo. No se han cargado ni comparado resultados científicos históricos mediante esta interfaz durante Fase A.

El coste sigue #120: 100 IDs prefijados, batch 1, diez calentamientos sobre los primeros diez IDs de la política, mediana y p95. Latencia completa incluye preparación identidad, extracción G2, transformación intrínseca si existe y predictor; model-only y fit se declaran por separado. No se sustituye latencia completa por la inferencia sobre G2 ya precalculado. El runner preparado mide el ajuste y las llamadas sobre G2 precalculado; conserva la latencia completa y el tamaño desplegable completo como `NOT_MEASURED`, con registro `PARTIALLY_MEASURED`. El tamaño del fichero del estimador/pipeline sí se mide, sin equipararlo al inventario desplegable de preparación, G2 y configuración.

Medir el recorrido completo necesita una futura decisión explícita sobre el lector autorizado de ventanas de desarrollo, antes del sellado correspondiente. No se amplía silenciosamente esta fase para abrir señales. **Gate explícito previo a una Fase B:** completar y revisar el método de coste entero y la adaptación/comparación de históricos auditados, o autorizar formalmente una ejecución parcial con esos pendientes destinados a S10. Si se autoriza el runner actual, su resultado de costes será parcial y no acreditará por sí solo el criterio de costes completos de la issue. Ninguna de las dos rutas permite declarar completa la DoD de #127 mientras falten esas evidencias. La comparación normalizada y la política de costes están preparadas; la adaptación de históricos y la medición completa permanecen pendientes.

CPU implica CUDA `NOT_APPLICABLE` con razón, no cero inventado. Modelos y transformaciones se serializan con hash/tamaño y recarga comprobada. Un registro sin campos aplicables completos conserva `PARTIALLY_MEASURED`; las plantillas de Fase A permanecen `TEMPLATE_NOT_EXECUTED`. Los tiempos de fixtures no estiman el coste científico.

## 8. Validación de ingeniería

Comando final ejecutado:

```bash
.venv-ritmos/bin/python -B ml/tests/run_issue127_safe_tests.py
```

Resultado final tras H11: **522 tests distintos PASS; 0 fallos, 0 errores y 0 omisiones; salida 0**. Se deduplican por ID, sin sumar pasadas anteriores. Tiempo de esta batería: 67,846 s, únicamente coste de verificación de software; no es coste ni dedicación científica.

| Batería | Tests distintos | Resultado |
|---|---:|---|
| Nuevos #127: datos y comparación | 43 | PASS |
| Nuevos #127: adaptadores de modelos | 27 | PASS |
| Nuevos #127: ciclo de intento y supervisor | 59 | PASS |
| Nuevos #127: integración y CLI | 28 | PASS |
| Regresiones #120, incluidas #103/#109 | 188 | PASS |
| Regresiones FCN #123 | 79 | PASS |
| Regresiones TST #126 | 98 | PASS |
| **Total** | **522** | **PASS** |

El [arnés](../../ml/tests/run_issue127_safe_tests.py) registra `forbidden_operations=[]`, `cuda_attempts=[]` y `cuda_initialized=false`. Protege también los 19 lanzamientos de hijos Python y los procesos fork de fixtures. Solo permite las lecturas científicas de metadata enumeradas: los dos índices de desarrollo, los dos JSON de consumo histórico y el ledger actual, todos en lectura. Niega escrituras en el repositorio, ECG, arrays reales, anotaciones, test, capturas y modelos históricos. El arnés no es un sandbox de sistema operativo.

Una primera batería de 457 casos detectó 11 fallos y un error de integración del propio arnés: importaba Torch antes de pruebas de import frío, instalaba tarde la guarda de procesos, no permitía metadata histórica autorizada y cambiaba el tipo de excepción de un tensor no CPU. Se corrigió exclusivamente el nuevo arnés, sin modificar las suites congeladas. Después se añadieron tres regresiones de prerrequisitos antes de reserva. La pasada de 460 fue el checkpoint anterior a la auditoría H6–H8. La pasada de 489 fue el checkpoint H6–H8; la de 518 corresponde a H9–H10 y la de 522 a H11; no se suman ejecuciones repetidas.

Los avisos de convergencia SVM y de backend están cubiertos por fixtures dirigidos; se conservan junto a stdout/stderr y diagnósticos. No existen avisos ni resultados científicos nuevos de desarrollo. Las simulaciones de ajuste CPU no se presentan como smoke o fit de la campaña.

Antes del hardening se ejecutó `dry_run` bajo un hook de lectura con allowlist, sin ejecutar opciones de producción: `ISSUE127_PHASE_A_DRAFT`, `real_execution=NOT_AUTHORIZED`, ambas familias DRAFT/sin sellar y costes `TEMPLATE_NOT_EXECUTED`. Esta comprobación añade únicamente `window_references.json` a la allowlist de metadata; no abre los cuatro arrays. Los campos de esta salida no se incorporan al ledger. Ese registro corresponde al manifiesto anterior, no certifica la implementación final H11. No se repite ninguna opción de producción para esta revisión.

Snapshot real antes/después: schema `rhythm_attempt_ledger/1.1.0`, 12 eventos y SHA-256 `b3f7d27ed5123ef273aa6e153f85ecb4e99110871e49f6facc7fd0e08f52f4c5`. Saldo observado sin cambios: 4/36 fits, 2/11 smoke, 0/2 retries y QRS 1/2. Reservas reales nuevas en Fase A: cero. El contrato #120 y sus 21 fuentes congeladas se validan mediante su lector original; ningún archivo previamente versionado tiene diff.

Evidencias actuales de validación: `/tmp/issue127_h11_full_final_20261016.log` y los registros dirigidos de §13. El checkpoint H9–H10 queda identificado en §12. El checkpoint H6–H8 queda identificado en §11. Los anteriores `/tmp/issue127_phaseA_tests_v2.log`, `/tmp/issue127_metadata_checkpoint.json` y `/tmp/issue127_phaseA_dry_run.json` conservan su papel de checkpoints previos. Son registros temporales, fuera de la entrega versionable; no sustituyen al revisor independiente ni a CI remoto.

Casos exigidos: aprendizaje del scaler y pesos solo en train; no convergencia; métrica custom igual al evaluador; parada realmente guiada por macro-F1 y primer empate; ausencia de doble balance; scores y recarga; orden/forma/dtype/finitud G2; rutas, symlinks, hashes y manifest; reservas simuladas únicas, carreras e interrupciones; límites simulados, fallos de persistencia y ausencia de falsos PASS; denegación de CUDA/datos reales y ledger real durante tests.

Los tests se cuentan una vez por caso distinto. Una nueva pasada de la misma suite no se suma como pruebas adicionales. Los resultados de la revisión independiente posterior deben distinguirse de la validación local realizada por quien implementa.

## 9. Continuidad, capacidad y límites

#127 sigue siendo SHOULD. Antes de autorizar Fase B debe existir capacidad expresamente compatible con #124, penúltima entre los trabajos ejecutados, y #128, última. La reserva vigente es 4–6 h estimadas para C4/inicio de C5 y ≈1 h para cierre: **5–7 h** a proteger, además del trabajo real pendiente de #127. No hay declaración actual de horas disponibles que permita afirmar que todo cabe.

Recomendación: mantener esta ingeniería para revisión y priorizar esa reserva MUST. Si no existe margen suficiente, trasladar uno o ambos cribados a S10 con estado `NOT_PERFORMED`/parcial, sin ocultar el pendiente ni cambiar prioridades. La preparación no autoriza entrenar de forma automática después de aprobar tests.

No hay mediciones reales nuevas, predicciones de validation, reservas, fit, smoke, QRS, acceso a test, cambios en la memoria académica o cierre de Sprint 09. Se mantienen separados el resultado técnico de Fase A, la autorización posterior del operador y la futura ejecución científica.

## 10. Entrega local y frontera de revisión

La rama es `feat/issue-127-svm-rbf-lightgbm-g2`; HEAD, `develop` y la referencia local `origin/develop` permanecen en `9ce2423eb814bba26a79c900c852cb46ee4dae50`. Esta igualdad no afirma un fetch remoto nuevo. No hay commit, stage, push, PR, merge o cierre remoto en esta fase.

La entrega comprende exactamente 13 archivos nuevos; todos están sin seguimiento y no hay archivos previamente versionados modificados:

```text
docs/ml/issue_127_svm_rbf_lightgbm_g2.md
ml/configs/rhythm_v1/classical_g2_phase_a_manifest_v1.json
ml/configs/rhythm_v1/lightgbm_g2_v1.json
ml/configs/rhythm_v1/svm_rbf_g2_v1.json
ml/src/rhythm/classical_g2_data.py
ml/src/rhythm/classical_g2_experiment.py
ml/src/rhythm/classical_g2_models.py
ml/src/rhythm/classical_g2_workflow.py
ml/tests/run_issue127_safe_tests.py
ml/tests/test_classical_g2_data.py
ml/tests/test_classical_g2_experiment.py
ml/tests/test_classical_g2_models.py
ml/tests/test_classical_g2_workflow.py
```

Comprobaciones finales: nueve AST Python, tres JSON estrictos con hashes canónicos válidos, 13 archivos UTF-8 y 18 enlaces relativos existentes. `git diff --check` pasa y los 13 archivos nuevos pasan además `git diff --no-index --check /dev/null <archivo>`, porque el diff normal no muestra contenido untracked. El índice permanece vacío. El inventario y la revisión de texto no detectan datos científicos, modelos o credenciales entre estos entregables.

Los modelos y demás evidencias que pudiera producir Fase B quedan bajo rutas ignored de #127; no se añaden binarios, arrays, capturas, entornos o credenciales. La memoria académica y la planificación local permanecen sin modificaciones. Test, #85 y referencias anteriores se preservan sin abrir sus modelos científicos.

La revisión puede examinar el diff de estos archivos nuevos, el manifiesto, las políticas DRAFT y los casos de aceptación. El siguiente paso permitido es esa revisión; una autorización de Fase B debe identificar expresamente implementación, configuraciones e intentos. La preparación por sí sola no completa #127.


## 11. Hardening H6–H8 y evidencia roja/verde

La revisión independiente suministrada por el operador identificó H6–H8 sobre el checkpoint anterior. Su reproducción de 95 casos nuevos y su worker spawn ficticio no son ejecuciones científicas ni validaciones del dataset. La batería local usa los módulos históricos originales del repositorio; no introduce el sustituto G2 de aquella revisión en producción.

Antes de corregir el workflow se añadieron seis tests dirigidos: uno H6, cuatro H7 (raíces lista, null, entero y cadena) y uno H8. Resultado rojo: seis casos, un fallo y cinco errores, cero omisiones, 0,107 s; las guardas registraron cero operaciones prohibidas y cero llamadas CUDA. Después de la corrección, los mismos seis casos pasaron sin fallos, errores u omisiones en 0,159 s. No se confunde una prueba que reproduce un fallo con un test de ciencia ejecutado.

| Hallazgo | Reproducción roja | Corrección | Evidencia verde final |
|---|---|---|---|
| H6 | `reserve` falla antes de persistir; el segundo precheck produce `FileExistsError` | Observaciones create-only `resource_precheck.json`, `resource_precheck_000002.json`, etc., con secuencia, intento y SHA del anterior; observación RAM actual antes de reservar | Reanudación sin reserva previa; bytes originales conservados; bloqueo tras reserva persistida, con markers huérfanos, alias o cadena rota; ninguna segunda ejecución por recuperación |
| H7 | Raíces JSON no objeto provocan `AttributeError` | Validación tipada antes de acceder a claves; observación `recovery_invalid_<hash>.json` con SHA de los archivos inválidos; estados terminales preservados | Raíces y tipos anidados rechazados, evidencia y ledger conservados si hay ambigüedad; `FAILED` con motivo y SHA solo al acreditar worker inactivo; recuperación válida sigue idempotente |
| H8 | Worker ya muerto devuelve `COMPLETED` a 7.200,1 s | Contrastar una única duración final observada tras confirmar terminación; `>` censura y `==` conserva el límite permitido | Pared fuera/en límite, salida no cero, causa RSS observada, reserva consumida y ausencia de muestra RSS explícita |

H6 se resuelve enteramente bajo `campaign_lock`: solo admite una observación administrativa adicional si no hay evento del intento ni evidencia de inicio/worker/finalización. Una excepción posterior a persistir `RESERVED` conserva el consumo y no permite relanzar. Se admite el precheck antiguo sin campos de cadena únicamente como primera observación, con sus bytes intactos y límites compatibles; el siguiente registro incorpora su SHA. La cadena detecta alteraciones accidentales; sus hashes no son firmas digitales.

En H7, las estructuras incoherentes no se sobrescriben. El registro de diagnóstico es create-only y su SHA se incorpora al motivo del fallo si la inactividad está acreditada mediante PID/tiempo de creación o ausencia del proceso. Si falta identidad, está mal formada, el worker sigue activo o no puede establecerse su situación, se devuelve un rechazo controlado `BLOCKED_INVALID_RECOVERY_EVIDENCE` y el ledger no cambia. No se deduce muerte de la mera presencia de `result.json`. Si el intento ya era terminal, su historia permanece intacta. Los resultados que pretenden `COMPLETED` deben respetar además los límites de pared/RSS de su propia reserva, con tipos numéricos válidos; no se recupera como éxito una salida del antiguo H8 fuera de límite.

La revisión adicional detectó dos casos con enteros JSON extremadamente grandes que escapaban como `OverflowError`. Ambos se reprodujeron en rojo (dos errores, 0,081 s) y se incluyen en el rechazo controlado sin modificar el estado ante identidad ambigua. Las 59 pruebas actuales del workflow incluyen estos casos. Las 57 que precedían a este ajuste ya habían pasado; ese número no se suma a las 59.

Para H8, el wall comunicado es el observado hasta terminar la supervisión, no el instante exacto de salida del hijo. Una censura RSS ya observada conserva su causa aunque la espera de cierre prolongue la pared. El muestreo de 50 ms no acredita picos entre sondeos; cero sondeos produce RSS `null/NOT_MEASURED`, nunca una medida ficticia de cero bytes.

En el checkpoint histórico H6–H8, el arnés original dio 489 casos distintos: 124 nuevos #127 y 365 regresiones históricas, 0 fallos, 0 errores, 0 omisiones, 47,403 s y salida 0. Registra `forbidden_operations=[]`, `cuda_attempts=[]`, `cuda_initialized=false`; el ledger real conserva sus 12 eventos y su SHA inicial. Son pruebas locales sobre fixtures, no CI remoto ni campañas de desarrollo.

Registros temporales de evidencia, identificados por SHA en el manifiesto DRAFT:

- `/tmp/issue127_h6_h8_red_20261016.log`.
- `/tmp/issue127_h6_h8_green_directed_20261016.log`.
- `/tmp/issue127_h6_h8_workflow_green_20261016.log`.
- `/tmp/issue127_h7_overflow_red_20261016.log`.
- `/tmp/issue127_hardening_full_final_20261016.log`.

El manifiesto conserva la identidad de su predecesor `c51f6eea1ae20f734c3c964ae5ac4be59914cc1965c0598c464d767a9ccd75b7` y actualiza exactamente los hashes del workflow y su suite. SHA final de `test_classical_g2_workflow.py`: `11b103e1a3ce8cfc79a9579cd40ec09380d3e03cd4c4da9e7e0dfe23fa61e8a3`. En aquel checkpoint H6–H8, las dos configuraciones numéricas, los otros tres módulos y las demás suites conservaron sus identidades iniciales. Aquella revisión cambió solo el workflow, su suite, este informe y el manifiesto; los 13 archivos siguen sin stage ni commit.

No se han ejecutado smokes o fits reales, nuevas predicciones de validation, mediciones científicas, lectura de arrays ECG reales/test, reservas reales, sellado ni creación de autorización B. El gate pendiente de §7 sigue siendo obligatorio: comparación histórica auditada y costes completos, o autorización formal de entrega parcial con pendientes a S10, sin cerrar indebidamente #127.

```text
SVM_REAL_FIT=NOT_PERFORMED
LIGHTGBM_REAL_FIT=NOT_PERFORMED
SMOKES_REALES=0
VALIDATION_RESULTS_NEW=0
TEST_READ=NO
B_AUTHORIZED=NO
```

## 12. Validación de evidencias H9–H10, sin ejecución científica

Se reprodujeron primero los dos ejemplos suministrados, contra el verificador anterior y en directorios temporales: dos tests, dos fallos por `ValueError not raised`, cero errores u omisiones (0,048 s). Los hashes de los bytes eran verdaderos; aun así se aceptaban los binarios de texto, los diagnósticos no JSON y, en el supuesto fit, IDs inventados, etiquetas BAD y métricas imposibles. Los mismos dos casos pasan ahora: el nuevo verificador los rechaza con `ValueError` (dos tests, cero fallos/errores/omisiones, 0,082 s). Ambos registros tienen guardas limpias. Son reproducciones de defectos de software, no intentos científicos.

**H9.** El worker confiable obtiene del estimador en memoria una descripción JSON de familia/tipo, clases [0,1], seis entradas, parámetros, versiones y estado aprendido. Para SVM incluye scaler, soporte e iteraciones; para LightGBM, parámetros del Booster, árboles e historial de selección. Se contrasta con diagnósticos JSON finitos, convergencia, estado técnico, conteos de clases e IDs de entrenamiento autorizados. Un smoke exige las dos subcomprobaciones completas, fabricada y sublote train; un fit exige su etapa correspondiente.

La serialización calcula primero el SHA de los bytes propios en memoria, publica create-only y comprueba tamaño/hash del archivo. La recarga del worker usa esos mismos bytes recién serializados mediante BytesIO, y conserva coincidencia de clases, scores y descripción. `reload.json` enlaza estos resultados, binarios y diagnósticos con sello, implementación/configuración y población. En validación posterior y recuperación, los binarios solo se hashean: no se llama a joblib.load, fit, predict, forward ni al lector de arrays.

La frontera de confianza es explícita: esta evidencia acredita coherencia técnica con el worker confiable, las fuentes congeladas y la metadata autorizada. Los hashes no son firmas y el verificador no autentica por sí solo que cualquier secuencia nueva de bytes sea un estimador. Una falsificación coordinada de binarios, descripciones, autoridades y todos sus hashes queda fuera de ese contrato. No se inventa una cabecera de joblib ni se deserializan pickles potencialmente manipulados para aparentar mayor garantía. Evidencia incompleta, corrupta o incompatible se rechaza.

**H10.** La autoridad procede de load_metadata/#120: exactamente 1.154 IDs de validation, únicos y en su orden original, con etiquetas/grupos e identidad verificados. No se deriva de metrics.json ni predictions.json. Se contrastan clases enteras N=0/AFIB=1 y scores finitos con tipo/orientación de familia; se mantiene el umbral intrínseco, sin optimización. El margen SVC cero corresponde a AFIB; LightGBM p=0,5 corresponde a N. A partir de las predicciones persistidas y esas referencias se reconstruye el informe entero con evaluate_windows de #120 y se compara como JSON canónico: identidad, confusión 2×3, denominadores, cobertura, métricas y desglose por grupos. No se generan predicciones científicas nuevas.

Los positivos usan SVM y LightGBM instalados en CPU con arrays y autoridades íntegramente inventados en /tmp. Se acepta su salida legítima; la posterior recuperación prohíbe explícitamente deserialización, ajuste, predicción y lectura de arrays. Las 22 variantes de corrupción del test de integración renuevan los hashes pertinentes para comprobar contenido, además de integridad: métricas imposibles, grupos/identidad/IDs/clases/scores inválidos, diagnósticos no JSON o no convergentes, familia/parámetros/procedencia incorrectos, recarga incompleta y sustitución del binario. Los estados FAILED/INTERRUPTED permanecen terminales y la recuperación válida no reserva ni ejecuta de nuevo.

Una primera ejecución completa se interrumpió (salida 130) al bloquearse el fixture LightGBM que hacía fork tras inicialización OpenMP en otras pruebas. No se cuenta como PASS. Se aisló únicamente ese fixture en un Python protegido fresco con timeout de 90 s; producción conserva spawn, parámetros y límites. La nueva batería completa final certifica el archivo de tests corregido. La pasada aislada de runner contiene 24 tests; no se suma a los 518 casos distintos del total.

Se conservan en el manifiesto los SHA de los logs temporales RED, GREEN dirigido, runner final, batería completa final, pasada interrumpida y checkpoint de metadata. Son evidencia local de ingeniería, fuera del conjunto versionable; no se presentan como CI remoto. El detalle de pruebas y guardas vigente está en §8 y en evidence_validation_h9_h10 del manifiesto. La anterior sección hardening conserva el checkpoint H6–H8 con sus identidades históricas.

En la revisión H9–H10 cambiaron exactamente ocho archivos dentro de los 13 entregables: este informe, manifiesto, classical_g2_data.py, classical_g2_models.py, classical_g2_experiment.py y sus tres suites. Configuraciones, workflow, suite workflow y arnés permanecen intactos. El manifiesto incorpora las nuevas identidades sin referencias circulares; sigue DRAFT y sealed=false.

La comparación/adaptación auditada de las referencias históricas y los costes completos señal → preparación → G2 → predictor siguen pendientes para la DoD de #127. PARTIALLY_MEASURED sigue siendo parcial; no se equipara model-only al recorrido completo. Su resolución, o una autorización formal posterior de alcance parcial/S10, sigue siendo el gate de §7. Esta corrección no habilita Fase B ni completa la issue.

```text
ISSUE127_PHASE_A_H9_H10_READY_FOR_REVIEW
B_AUTHORIZED=NO
SVM_REAL_FIT=NOT_PERFORMED
LIGHTGBM_REAL_FIT=NOT_PERFORMED
SMOKES_REALES=0
VALIDATION_RESULTS_NEW=0
TEST_READ=NO
```

## 13. H11: integridad de costes secundarios, antes de Fase B

Esta revisión continúa cronológicamente el checkpoint H9–H10; no sustituye sus evidencias históricas ni reabre ciencia. El defecto se reprodujo sobre un fit SVM CPU íntegramente inventado: primero se aceptó su salida válida y luego se cambió únicamente costs.json, restaurándolo en cada variante y recalculando su SHA del inventario. Antes de la corrección, los cuatro ejemplos obligatorios (mediana negativa, IDs fantasma, pipeline completo ficticio y tamaño de modelo incorrecto) seguían aceptándose.

El RED contiene tres métodos de test: 28 fallos de subcasos, cero errores u omisiones, en 6,715 s. Son 28 aceptaciones falsas entre 37 alteraciones directas: los cuatro casos obligatorios y 24 preventivos adicionales. Nueve variantes preventivas ya eran rechazadas por las guardas anteriores. La recuperación terminal anterior también rechazaba por otra guarda, por lo que no se atribuye a H11 como fallo rojo adicional. El GREEN conserva esas mutaciones y refuerza la prueba de recuperación: acredita primero recuperación válida, comprueba la llamada al helper de costes y exige su causa específica de rechazo; el ledger temporal terminal queda intacto.

La validación nueva exige las claves exactas del formato ya emitido por _partial_costs, sin modificar productor, configuración ni formato serializado. Contrasta policy, 100 IDs únicos en orden congelado, scope model-only y diez warmups contra la autoridad #120. Exige 100 muestras numéricas finitas no negativas; bool, listas incompletas, cadenas, NaN e infinitos se rechazan. Cero medido es válido: dos lecturas de perf_counter pueden ser iguales, lo que no equivale a NOT_MEASURED.

Se recomputan mediana con NumPy, p95 con percentile(method='linear') y total con float(sum(samples)), usando las mismas operaciones y orden que el productor. La tolerancia absoluta y relativa es explícitamente cero: JSON conserva los valores binary64 y se utiliza la misma versión congelada de NumPy/Python. No se permite una discrepancia material ni se introduce redondeo para aceptar evidencia alterada. La suma debe reproducir record.timings.model_wall_seconds y model_only_size_bytes debe coincidir exactamente con los bytes del model.joblib local ya identificado por hash.

El registro completo se contrasta con la plantilla de costes CPU autorizada; solo se admiten sus cuatro observaciones realmente emitidas (fit wall, model wall, RSS de proceso y bytes del modelo), con estado MEASURED, unidades, tipos y procedencia exactos. El registro agregado sigue exclusivamente PARTIALLY_MEASURED. Preparación, extracción G2, inferencia integral, latencia principal e inventario desplegable completo conservan NOT_MEASURED; las no aplicabilidades CPU/G1/transferencia permanecen justificadas. Se rechazan campos extras, ausentes, falsos MEASURED y afirmaciones de pipeline completo. No se deserializa, ajusta, predice ni abre arrays al validar o recuperar.

El GREEN dirigido contiene cuatro métodos (incluido un positivo con 100 tiempos cero coherentes); la suite de runner contiene 28. Los positivos SVM y LightGBM CPU usan el productor real de costes sobre inputs y autoridades ficticios; LightGBM conserva su aislamiento en Python protegido fresco. Los resultados exactos y el tiempo de la batería completa vigente figuran en §8; no se suman las pasadas ni se cuentan los subcasos como métodos únicos. Los logs RED, GREEN dirigido, runner y suite completa, junto con los checkpoints de metadata antes/después, quedan identificados por SHA en evidence_validation_h11 del manifiesto DRAFT.

La frontera de confianza sigue siendo consistencia de evidencia procedente del worker confiable, no autenticación frente a una falsificación coordinada de muestras, resúmenes, total y todas sus referencias. Ni los hashes ni la validación semántica prueban por sí solos que unos tiempos inventados sean mediciones auténticas. Esta limitación no habilita deserializar binarios no confiables ni repetir ciencia.

Cambian exclusivamente este informe, el manifiesto, classical_g2_experiment.py y test_classical_g2_experiment.py. Los demás nueve archivos de la entrega, ambas configuraciones (hash canónico y bytes), las 21 autoridades históricas y el ledger real conservan sus identidades. El saldo sigue 4/36 fits, 2/11 smokes, 0/2 retries y QRS 1/2, con 12 eventos. Los 13 archivos siguen untracked y sin stage; no hay commit, publicación ni CI remoto.

Los costes científicos completos desde señal → preparación → G2 → predictor y la adaptación/comparación histórica auditada siguen PENDIENTES para la DoD de #127, o requieren una decisión formal posterior de alcance parcial/S10. Esta revisión H11 no cumple por sí sola esa DoD, no completa #127 ni autoriza B. Manifiesto/configuraciones siguen DRAFT, sealed=false; no se ha abierto ninguna autorización B real.

```text
ISSUE127_PHASE_A_H11_READY_FOR_REVIEW
SVM_REAL_FIT=NOT_PERFORMED
LIGHTGBM_REAL_FIT=NOT_PERFORMED
SMOKES_REALES=0
VALIDATION_RESULTS_NEW=0
TEST_READ=NO
B_AUTHORIZED=NO
```


## 14. Finalización y aceptación técnica de Fase A — 17/10/2026

### 14.1. Dictamen y alcance

**`ISSUE127_PHASE_A_ACCEPTED_READY_FOR_B_DECISION`.** Se acepta la ingeniería preparatoria de Fase A dentro del alcance solicitado. No se declara terminada #127, no se sella una configuración, no se crea autorización B y no se cierra Sprint 09. La decisión del operador sobre B, su capacidad y el recorrido concreto a ejecutar siguen separados.

| Criterio | Estado | Evidencia y límite |
|---|---|---|
| A. Implementación y configuraciones | PASS | SVM/LightGBM y sus transformaciones coinciden con los JSON DRAFT y los límites del protocolo; los dos JSON científicos conservan sus bytes y hashes. No se presenta DRAFT como autorización. |
| B. Guardas, intentos y evaluación | PASS | Regresiones del contrato #120, arnés protegido y cinco ciclos reales con `spawn` sobre workers fabricados; recuperación sin relanzar, fallos y censura conservados. |
| C. Comparación histórica preparada y auditada | PASS | Tres referencias derivadas únicamente de predicciones persistidas; 1.154 IDs y orden, 1.019 N/135 AFIB y ocho grupos comprobados; interfaz de comparación histórica ejercitada sin inventar SVM/LightGBM actuales. |
| D. Método integral preparado | PASS | API versionada, identificada y probada con fixtures usando lector, preparación y G2 existentes. El worker CLI conserva sus costes parciales; la API integral no se invoca automáticamente. No hay mediciones científicas nuevas. |
| E. Defectos materiales de A | PASS | No queda un defecto material reproducible observado que invalide la preparación dentro del alcance revisado. No es garantía de ausencia universal de bugs, sandbox o validación clínica. |
| F. Integridad y presupuesto | PASS | 21 fuentes congeladas, infraestructura #120 y evidencias históricas preservadas; ledger con 12 eventos y el mismo SHA; cero intentos de #127. |

### 14.2. Comparación real de evidencias históricas

`normalize_historical_evaluation` es un adaptador puro: recibe bytes y autoridades externas ya verificadas, no abre modelos ni datos. Valida los hashes originales, candidatos, IDs y orden, etiquetas/grupos, registro y extremo temporal de los CSV, soporte, métricas globales y por grupo. La ausencia de unavailable se demuestra mediante las 1.154 predicciones binarias; no se deduce solamente de las matrices 2×2. Los alias de métricas de los informes antiguos se contrastan explícitamente con el contrato operacional.

FCN conserva sus scores y evaluación 2×3; su procedencia se identifica mediante preregistro e implementación congelados, sin inventar un campo histórico scientific_identity. La normalización vuelve a calcular métricas desde las predicciones guardadas, nunca llama `fit`, `predict`, `predict_proba` o `decision_function`.

| Referencia | Confusión derivada N/AFIB × N/AFIB/unavailable | Macro-F1 | Balanced accuracy | Recall AFIB |
|---|---|---:|---:|---:|
| Dummy | `[[1019,0,0],[135,0,0]]` | 0.4689369535204786 | 0.5 | 0 |
| RF-G2 10 s | `[[974,45,0],[134,1,0]]` | 0.463446817684753 | 0.48162323265365464 | 1/135 |
| FCN | `[[937,82,0],[69,66,0]]` | 0.6959315970858962 | 0.7042089194199106 | 66/135 |

Las tres referencias tienen cobertura 1 y cero unavailable sobre la misma población. Se preservan los NA en grupos sin soporte de una clase. La comparación `compare_persisted_evaluations(None, ..., current_method=None)` se ejercitó realmente sobre las tres evaluaciones derivadas: no introduce un clasificador actual ficticio ni un ranking nuevo. Los 14 archivos de procedencia leídos mantienen sus hashes antes/después.

La identidad #120 de la población es `bf110fcc7728f1fd068e60e257415dc73e1c722cb3c00739975de15ba764aa6f` (SHA canónico de IDs ordenados). Validation sirvió previamente para seleccionar duración y checkpoint FCN: esta adaptación no convierte los resultados en evaluación independiente. Tampoco acredita un speedup controlado entre ejecuciones históricas.

Evidencias locales ignoradas: [auditoría de comparación](../../ml/reports/rhythm_v1/issue127_classical_v1/phase_a_acceptance_20261017/historical_comparison_audit.json), [comparación derivada](../../ml/reports/rhythm_v1/issue127_classical_v1/phase_a_acceptance_20261017/historical_comparison_derived.json) y los tres informes normalizados de esa misma carpeta. Contienen detalle por ventana y no forman parte de Git. Sus rutas originales `/tmp` se conservan en los recibos; el manifiesto actual identifica las copias duraderas y sus hashes, sin alterar los bytes originales.

### 14.3. Metodología integral implementada, no medida científicamente

`integral_cost_method(metadata, family)` define `issue127_integral_cost_method/1.0.0`, estado `DRAFT_NOT_EXECUTED`, con SHA de dependencias, los 100 IDs y diez warmups históricos. `measure_integral_costs` implementa una interfaz futura sin CLI nueva, sin persistencia propia ni reservas. No se ha invocado sobre señales reales.

Recorrido comprobado en fixtures: `fcn_data.load_amplitudes` → `DevelopmentReader` con identidad y hashes → amplitudes físicas float64 de ventanas completas → `prepare_fragment` de #104 → `extract_g2` congelado → transformación intrínseca/predictor. No se usa la normalización FCN para estas entradas. El acceso/carga/decodificación de registros y hashes queda separado de la latencia sobre ventanas residentes, conforme a #120. El lector puede cargar los registros completos de validation antes de seleccionar los 100 IDs; su memoria pertenece al proceso y no se presenta como streaming mínimo.

Antes de predecir, se exige igualdad de los 100 vectores con G2 oficial (`rtol=atol=0`), en orden, sin sobrescribir arrays. Esta equivalencia está comprobada con fixtures; su contraste científico real sigue pendiente de una ejecución autorizada. La medición futura conserva batch 1, diez calentamientos, 100 observaciones, mediana/p95 lineal y reloj integral propio, separado de tiempos por fase. SVM incluye scaler y predictor dentro de `predict_scores`; no se inventa una duración aislada del scaler ni se cuenta dos veces en el tamaño. Fallos detienen nuevas llamadas sin retries, conservando las observaciones y los IDs no medidos.

La interfaz exige autorización B válida, aprobación adicional del hash del método, sello coincidente, una reserva STARTED con el mismo preregistro, smoke válido y procedencia del modelo vinculada al binario/descripcion del worker confiable, antes de leer amplitudes. No deserializa modelos para comprobarlos. El inventario identifica 16 archivos locales de modelo/configuración/código y tooling, rechaza alias/hardlinks y declara excluidos los datos de entrada y paquetes del entorno. No pretende ser una imagen instalable de la futura web; esta todavía no está integrada. Hardware y entorno medidos se diferencian de la configuración declarada.

**Límite de integración:** `_partial_costs`, su validación H11 y `scientific_worker` permanecen intactos. El worker CLI actual seguirá emitiendo costes parciales; aprobar B ordinaria no llama por sí solo a la API integral. Antes de sellar una campaña que vaya a usarla debe decidirse expresamente su invocación y la persistencia/validación versionada de su evidencia. El criterio D de este encargo acepta la metodología implementada y la interfaz verificable con fixtures; no se presenta esa preparación como campaña conectada o como medición real.

Las observaciones científicas actuales de coste integral permanecen `NOT_MEASURED`; los registros parciales existentes permanecen `PARTIALLY_MEASURED`. Los valores temporales producidos por fixtures son verificaciones de software y no estimaciones del coste científico.

| Método DRAFT | SHA canónico del método |
|---|---|
| lightgbm | `806348130c4ad72678e781b5b7210a0d6c4f0d5b09dc3d334e6f4f2add4b4d71` |
| svm | `2de3b469f0653539f89bab26cb7ab38143df51afe4ed9483eedb32a6f8341901` |

La [definición completa de ambos métodos](../../ml/reports/rhythm_v1/issue127_classical_v1/phase_a_acceptance_20261017/integral_method_definitions.json) está preservada fuera del conjunto versionable.

### 14.4. Pruebas, spawn y evidencia adversa

- H11 del 16/10: 522 casos PASS, antecedente conservado sin sumar pasadas anteriores.
- Revisión del 17/10: **548 casos únicos PASS**, 0 fallos, 0 errores, 0 omisiones, salida 0, 78.367 s. Son 26 casos nuevos: ocho de normalización, trece de método integral y cinco de spawn. Los otros 522 son regresiones reutilizadas.
- Desglose actual: datos 51, modelos 27, workflow 64, runner/CLI 41, regresiones #120 188, FCN 79 y TST 98. Total 548.
- Guardas finales: `forbidden_operations=[]`, `cuda_attempts=[]`, `cuda_initialized=false`; 19 hijos Python protegidos y cinco workers spawn protegidos.

Las cinco pruebas nuevas toman la fábrica productiva predeterminada `multiprocessing.get_context('spawn').Process`, sin cambiarla por fork: éxito/recuperación, fallo del worker, timeout con censura, interrupción del supervisor y recuperación tras fallo de persistencia. Comprueban PID distinto, método spawn y guarda activa desde bootstrap. El arnés instala sus guardas antes de `spawn_main` y de reconstruir el worker; no cambia el proceso productivo. El resource_tracker estándar administra recursos y no ejecuta workers de pruebas. Las guardas Python no son aislamiento del SO.

El RED de spawn acreditó la falta de bootstrap protegido y el GREEN cinco casos correctos. El RED del adaptador histórico acredita APIs aún ausentes, no un defecto de los resultados científicos; su primera invocación incluyó además un error en el script de reporte, que se conserva separado del RED corregido y del GREEN. El método integral es funcionalidad nueva comprobada en fixtures; sus negativos prueban denegación, drift G2, corrupción de señal fabricada, sellos/reservas/modelos incompatibles, fallos y datos no medidos. No se presenta una pasada fallida como PASS. Los avisos de LightGBM sobre nombres de features se conservan en los logs, no se convierten en resultados científicos.

La revisión focalizada de fuentes por otro agente confirmó el alcance de la normalización y la API integral, sin identificar un defecto material pendiente. No es un dictamen externo del tutor, CI remoto ni certificación clínica.

Evidencia: [batería completa](../../ml/reports/rhythm_v1/issue127_classical_v1/phase_a_acceptance_20261017/full_safe_suite.log), [spawn RED](../../ml/reports/rhythm_v1/issue127_classical_v1/phase_a_acceptance_20261017/spawn_red.log), [spawn GREEN](../../ml/reports/rhythm_v1/issue127_classical_v1/phase_a_acceptance_20261017/spawn_green.log), [método integral dirigido](../../ml/reports/rhythm_v1/issue127_classical_v1/phase_a_acceptance_20261017/issue127_integral_costs_directed_20261017.log). No se repitió una campaña científica.

### 14.5. Identidades actuales y conjunto versionable

Se ajustan ocho archivos respecto al checkpoint H11: este informe, manifiesto, módulo de datos, runner, sus dos suites, suite workflow y arnés. Se mantienen exactamente los trece archivos untracked; no hay stage, commit, publicación, PR o cierre remoto. Configuraciones, adaptador de modelos, workflow productivo y su suite de modelos conservan sus bytes H11. Las 21 autoridades originales y la infraestructura congelada no cambian.

| Archivo ajustado (respecto a H11) | SHA-256 de bytes |
|---|---|
| `ml/configs/rhythm_v1/classical_g2_phase_a_manifest_v1.json` | `608737998b839b8d1e4966d074f657cd4812159442ce25bcb3987f077422dced` |
| `ml/src/rhythm/classical_g2_data.py` | `a17b54fde8f715485056d7f21358aed7ee46495c4e4a1709e3ddee0203ae63e3` |
| `ml/src/rhythm/classical_g2_experiment.py` | `d347f77ca854b5e23d16fd0ed12eddeea0d14fbf26084283e24a6184f1696da1` |
| `ml/tests/run_issue127_safe_tests.py` | `d8e5f1b0bb9830657e27f3475d1ffebfb94039960ced4e60772aa0e14c99dc79` |
| `ml/tests/test_classical_g2_data.py` | `6f9f1ef2b7b8d72a3072fac14c6c93673222ce775c00948734472a438e357eae` |
| `ml/tests/test_classical_g2_experiment.py` | `44aadd3f5b4968aa80fd85179cc33caf4d090c9961e9b4c0c61e04b4c1901051` |
| `ml/tests/test_classical_g2_workflow.py` | `43d16de4f0910607ea6f8f7059bf9b82df4e1ffd87322ea0d6f52f820ee02e64` |

El hash de este propio Markdown se registra en el informe local final de integridad, evitando una autorreferencia circular. Manifiesto canónico actual: `5e914a7d225d6dbdcca9fb13465aeab131d8b0c87b9964ed4b7ba12dd1d8cff4`. El manifiesto H11 original conserva `be73452e2dc4aaad0be51e9e65219e4f572d04fe9cd525c4440f76d2a4416609` y bytes `1a4704c2ec9fb75d8245a2a1921eee3b06e07f4bde4256ebc041e3dc57c543e1`, preservados en una copia independiente.

[Integridad final, hashes y estado Git](../../ml/reports/rhythm_v1/issue127_classical_v1/phase_a_acceptance_20261017/final_integrity.json) es evidencia local ignored; no se publica detalle de predicciones, ECG, modelos, entornos, credenciales o rutas personales.

### 14.6. Presupuesto y siguiente decisión

Ledger: 12 eventos, SHA `b3f7d27ed5123ef273aa6e153f85ecb4e99110871e49f6facc7fd0e08f52f4c5`, sin cambios. Consumo: 4/36 fits, 2/11 smokes, 0/2 retries y QRS 1/2. Nuevas reservas, smokes, fits e inferencias científicas de #127: cero. No se consultó test, cargó un modelo histórico o modificó #85, split o G2 oficial. Solo se leyeron las predicciones históricas de desarrollo expresamente autorizadas.

La siguiente decisión es aceptar esta preparación técnica y valorar separadamente capacidad, método/invocación integral y autorización B, con implementación/configuraciones/IDs de intento identificados. No se genera permiso ni se adelanta ejecución. Se preservan 4–6 h estimadas para #124, penúltima, y ≈1 h para #128, última, sin atribuir horas reales nuevas.

Mensaje de commit recomendado, sin ejecutarlo:

```text
feat(ml): completar preparación técnica de Fase A de SVM RBF y LightGBM G2 (#127)

Refs #127
```

```text
ISSUE127_PHASE_A_ACCEPTED_READY_FOR_B_DECISION
B_AUTHORIZED=NO
ISSUE127_COMPLETED=NO
SPRINT09_CLOSED=NO
```


## 15. Informe 1 — B0 completada y gate B1 — 17/10/2026

### A. Veredicto y antecedente

**`B_NO_GO`. Ingeniería B0: PASS. Capacidad del operador: pendiente de declaración.**
El preflight final registra 1.981 GiB disponibles frente al mínimo de 4 GiB; estado de recursos: `FAIL`. No se aprueba ni se inicia la campaña científica.

Base comprobada: rama `feat/issue-127-svm-rbf-lightgbm-g2`, HEAD `1e838295c31ddda4d375189d1b11745ca48e7ec0`. El árbol estaba limpio al inicio. El commit `1e83829` contiene la aceptación A; los apartados 1–14 de este informe permanecen idénticos a ese commit. Este apartado es una actualización posterior, no una reescritura de la aceptación.

El manifiesto de A conserva hash canónico `5e914a7d225d6dbdcca9fb13465aeab131d8b0c87b9964ed4b7ba12dd1d8cff4` y SHA de archivo `608737998b839b8d1e4966d074f657cd4812159442ce25bcb3987f077422dced`. Sus 21 evidencias locales, incluidas las dos verificaciones finales, se conservan byte a byte; 19 están además identificadas en la aceptación original. Las 21 autoridades científicas y los 14 archivos de procedencia de Dummy/RF/FCN mantienen sus hashes.

### B. Capacidad y prioridades

No hay declaración actual de horas restantes ni de franjas de trabajo. No se deducen horas de Git, ejecuciones o estimaciones. Se mantienen protegidas #124, penúltima, con 4–6 h estimadas para C4 e inicio de C5, y #128, última, con ≈1 h estimada. Ninguna se ejecuta en este encargo.

Las 3–5 h históricas de #127 cubrían ambas configuraciones base. No acreditan tiempo disponible y la ingeniería adicional no se considera gratuita. La viabilidad de dos familias, una o ninguna queda pendiente de capacidad declarada, RAM y GO. No se elimina una familia del protocolo ni se decide un traslado a S10 por inferencia.

### C. Integración implementada y comprobada

El fit conserva una sola reserva `STARTED` y un único worker: ajuste → serialización y recarga propia → predicciones/evaluación #120 → costes parciales H11 → costes integrales → validación → terminal. El smoke no mide el recorrido integral.

`costs.json`, `_partial_costs` y su validador conservan el formato H11, siempre con ámbito model-only y agregado `PARTIALLY_MEASURED`. El nuevo `integral_costs_v1.json` es independiente, create-only y usa `issue127_integral_cost_observations/1.0.0`. Se incluye por SHA en los siete artefactos requeridos del payload del fit; los smokes mantienen sus cinco artefactos. Un fit sin evidencia integral completa no acredita `COMPLETED`.

El nuevo validador puro reconstruye política/plantilla #120 y contrasta método, inventario externo, 100 IDs en orden, diez warmups, observaciones, estados, clases/scores, fases, segundos/bytes, sumas, mediana/p95 lineal, entorno, modelo y coste del mismo fit. Las fases no tienen que sumar exactamente el reloj integral: este incluye overhead. Se rechazan JSON truncados o manipulación semántica incluso después de recalcular hashes. La validación y recuperación no deserializan modelos ni llaman a `fit`, `predict` o al lector de amplitudes.

Si la medición falla después del ajuste, los pesos, diagnósticos, recarga, predicciones, métricas y costes parciales ya escritos permanecen. Un fallo administrado añade `integral_cost_failure_v1.json`; una muerte abrupta del proceso puede impedir ese recibo y queda identificada por el supervisor. Ambos consumen el intento; la recuperación no repite ciencia. Un fallo parcial conserva las observaciones y los 100 denominadores, con `PARTIALLY_MEASURED`/`NOT_MEASURED`, y no promociona el fit.

La autorización estricta utiliza nueve campos y `integral_cost_method_hashes` por familia, junto con las configuraciones y una allowlist exacta de intentos. Se rechazan el escalar antiguo, permisos cruzados y ampliaciones de alcance. El primer preregistro ancla el SHA del archivo para toda la campaña: ningún cambio de operador, contenido o serialización puede pasar a la siguiente familia sin invalidar el permiso. Configuración, implementación, permiso y sello se vuelven a comprobar bajo lock antes de reservar. **No se ha creado la autorización operativa.**

El método mantiene `issue127_integral_cost_method/1.0.0`: lector autorizado de desarrollo → MLII/mV/360 Hz residente → identidad #104 → G2 congelado → transformación intrínseca/predictor. El scaler SVM se cuenta una sola vez. La equivalencia de 100 vectores exige `rtol=atol=0` antes de las llamadas de latencia. Acceso a registros/hash/decodificación se mide aparte y se excluye de la latencia residente. El inventario local explícito contiene 18 archivos únicos, con código/configuración/modelo; no incluye datos ni paquetes del entorno y no representa una imagen Docker o web desplegada.

`preflight_integral_inputs(root, family)` permite comprobar lector/G2/RAM antes de la primera reserva, únicamente tras GO que autorice acceso a desarrollo. No crea sellos, reservas o predicciones. No tiene ejecución implícita desde import, ayuda, dry-run o recuperación. Su recorrido positivo y el rechazo por RAM insuficiente están comprobados con fixtures; el preflight de señal real sigue `NOT_PERFORMED`.

**Pruebas locales:** 586 IDs únicos PASS, 0 errores, 0 fallos, 0 omisiones, salida 0, 177.531 s. Son 548 regresiones y 38 casos nuevos: 12 de autorización, 12 del validador integral, 12 de integración spawn y dos de identidades bajo lock. No se suman pasadas dirigidas. El chequeo positivo adicional del preflight es una comprobación ad hoc y no incrementa ese contador.

Guardas: `forbidden_operations=[]`, `cuda_attempts=[]`, `cuda_initialized=false`; 24 hijos spawn y 19 hijos Python protegidos. Las guardas no son un sandbox del SO. Los fixtures usan modelos/señales inventados en directorios temporales; sus tiempos no son mediciones científicas.

La revisión independiente reprodujo y corrigió dos defectos: autorización mutable entre familias y drift de código/configuración al entrar en el lock. Sus RED/GREEN están preservados. Los fallos iniciales por ajustes de fixtures, comparador de entornos de distinto esquema y modificaciones concurrentes de código durante pruebas también se conservan como fallos de ingeniería; no se presentan como PASS ni como resultados científicos.

### D. Identidades finales

Nuevo [manifiesto B0](../../ml/configs/rhythm_v1/classical_g2_phase_b_manifest_v1.json): canónico `066c0955755a0a42f5a22134d3c0a7ede99212c36129dc28e7084e97bed95a71`; SHA de bytes `19fc2a0e03a26f67b2257531ec4bb47ee6c85cf9c902c5550bb13f09913d7717`. Sigue `DRAFT`, `sealed=false` y no concede permisos. Identifica el commit/manifiesto A precedente, código, pruebas, entorno, autoridades y evidencia de la batería.

| Configuración | Hash canónico, sin cambios | SHA de bytes, sin cambios |
|---|---|---|
| SVM | `f36046aa98400406c7667711b0243ce00dcd5f1c222433d9ff67328b39119f91` | `d8fe36c05d9c27ea4d0f1a3e9b93162c60d416a30217ddc9b4c03b71979c1eea` |
| LightGBM | `8db7611fcca60993401be2cb39efefef488768df0051c3c6bb2d2723d2b4ebfb` | `b626476123a005dfee84a81d27144e815b1c18dd7caa7e0ff4e064a96001f094` |

| Método integral B0 | Hash canónico |
|---|---|
| SVM | `047af2156e848af78b4d40adc80721a730ac7f295bfe67e62c513f7b777c539f` |
| LightGBM | `2aa9afe65745b95d9fec58ca5b0ed38511584d36691dce00affabdb26c1989e2` |

Los dos hashes de método de §14 son históricos de A. Cambian por las dependencias de integración B0; no se reutilizan para la campaña futura. Las fórmulas, preparación, población, parámetros y comparador científico permanecen congelados.

| Fuente | SHA de bytes |
|---|---|
| `ml/src/rhythm/classical_g2_authorization.py` | `a3dc4757e662e9f4097b51e56b54fe1a0490f30ec4e7c01dba6b8237125fb031` |
| `ml/src/rhythm/classical_g2_data.py` | `a17b54fde8f715485056d7f21358aed7ee46495c4e4a1709e3ddee0203ae63e3` |
| `ml/src/rhythm/classical_g2_experiment.py` | `ececf50566ca83124483636927fb2fc2503ffc6d8be4e66e905d46e0b69bfc3f` |
| `ml/src/rhythm/classical_g2_integral_validation.py` | `3f53aa1b3f493ea741d8dc202195356fa01d0853dd0f0041bceb8a688b2c0b86` |
| `ml/src/rhythm/classical_g2_models.py` | `d5251b79e8388bead731938c21250a5c14804c295e8b42f2cafe0b98a7cf5a08` |
| `ml/src/rhythm/classical_g2_workflow.py` | `6de4a790263b46254e9ac8be7a49618e9625eb7a250473d63e627e0d1bbff88c` |

Entorno comprobado: Python, plataforma y las siete bibliotecas coinciden con los JSON aceptados. Las políticas declaradas de hilos se distinguen del inventario de versiones. El recibo preliminar comparaba diccionarios de entorno de distinto esquema; el recibo final contrasta sus tres claves científicas comunes y confirma que no hay drift de versiones.

Evidencia duradera, ignorada por Git: [batería completa](../../ml/reports/rhythm_v1/issue127_classical_v1/phase_b0_20261017/full_safe_suite.log), [resumen de pruebas](../../ml/reports/rhythm_v1/issue127_classical_v1/phase_b0_20261017/suite_summary.json), [preflight final](../../ml/reports/rhythm_v1/issue127_classical_v1/phase_b0_20261017/preflight_metadata_final.json), [integridad inicial](../../ml/reports/rhythm_v1/issue127_classical_v1/phase_b0_20261017/initial_integrity.json) y [verificación final](../../ml/reports/rhythm_v1/issue127_classical_v1/phase_b0_20261017/final_integrity.json). Las copias duraderas de los logs dirigidos complementan sus originales temporales. No se publica detalle por ventana, señales, arrays, pesos o entornos.

### E. Presupuesto y propuesta no operativa

Ledger: 12 eventos, SHA `b3f7d27ed5123ef273aa6e153f85ecb4e99110871e49f6facc7fd0e08f52f4c5`, sin cambios. Saldo real: 4/36 fits, 2/9 cribados, 2/11 smokes, 0/2 retries globales y QRS 1/2. Las cuatro reservas históricas nuevas de S9 son un QRS, dos smokes y un fit; no cuatro fits. #127 conserva cero reservas, fits y smokes científicos.

Orden candidato, fijado antes de observar nuevas métricas:

1. `issue127_svm_smoke_01`
2. `issue127_svm_fit_01`
3. `issue127_lightgbm_smoke_01`
4. `issue127_lightgbm_fit_01`

Ambas familias proyectarían como máximo 6/36 fits y 4/11 smokes, con 4/9 cribados y sin retries de #127 en S9. Son cifras futuras condicionales, no consumo realizado. No existen directorios de esos intentos ni procesos productivos del runner en el preflight.

STOP: falta de capacidad/GO, RAM menor de 4 GiB, identidad distinta, smoke fallido, agotamiento de cupo, 7.200 s, 10 GiB RSS de proceso, no convergencia o evidencia integral insuficiente. El RSS se muestrea cada 50 ms y puede omitir picos intermedios. No hay reintentos, cambio de parámetros, umbral, split, IDs o tolerancia para rescatar resultados.

### F. Decisión pendiente y parada

**B0 terminada; B1 `NO_GO`, pendiente de capacidad declarada y de recursos suficientes.** Se solicitó al operador su disponibilidad real y franjas, sin respuesta registrada en este checkpoint. No es defendible decidir ahora cuántas familias caben.

Después de resolver esas condiciones, el operador deberá autorizar o rechazar explícitamente dos familias, una o ninguna y los IDs exactos, vinculados a este manifiesto/configuraciones/métodos. Solo ese GO permitirá crear una única autorización local inmutable y realizar el preflight de señal real antes de reservar. No se solicita ni supone permiso automático por haber aceptado A.

No hay stage, commit, push, PR, merge, actualización remota, modificación de memoria académica o ejecución de #124/#128. Los resultados históricos, test reservado, split, #85 y entornos permanecen fuera de la ejecución científica de este encargo.

```text
ISSUE127_PHASE_A_ACCEPTED_READY_FOR_B_DECISION=historical predecessor 1e83829
B0_ENGINEERING=PASS
B1=B_NO_GO
B_OPERATOR_GO=NO
SVM_SMOKE=NOT_PERFORMED
SVM_FIT=NOT_PERFORMED
LIGHTGBM_SMOKE=NOT_PERFORMED
LIGHTGBM_FIT=NOT_PERFORMED
FULL_INTEGRAL_COSTS_SVM=NOT_MEASURED
FULL_INTEGRAL_COSTS_LIGHTGBM=NOT_MEASURED
TEST_READ=NO
ISSUE127_COMPLETED=NO
SPRINT09_CLOSED=NO
```


## 16. Informe 2 — B1 ejecutada y revisión científica de cierre — 18/10/2026

### A. Decisión del operador y alcance de esta actualización

**B1 completada: dos smokes iniciales y dos fits de cribado, sin reintentos. La DoD de #127 queda satisfecha y la entrega está lista para revisión de cierre.** Los resultados son desfavorables: SVM detecta 5/135 AFIB y LightGBM 0/135. Completar el estudio no acredita un detector adecuado ni promociona automáticamente estos modelos a finalistas.

Los apartados 1–15 se conservan íntegros como checkpoints históricos. Sus estados `B_NO_GO`, ausencia de autorización y ausencia de mediciones describen aquellos checkpoints; el estado posterior es el de este apartado. Base de ejecución: rama `feat/issue-127-svm-rbf-lightgbm-g2`, HEAD `13c4b20d3340ac6272085e327f9d22824730a5cd`, con ingeniería B0 ya comprometida localmente y árbol limpio al comenzar B1.

El operador autorizó expresamente los cuatro intentos y la medición integral sobre desarrollo. Antes de crear el permiso, se detuvo la ejecución por un hash LightGBM incompleto en el primer GO. El operador lo corrigió expresamente al canónico de 64 caracteres de §15.D; no se cambió la configuración para ajustarla al texto erróneo. Tras esa corrección se creó una sola autorización operativa, anclada por SHA en todos los preregistros.

Se registra **`S9_REPRIORITIZED_BY_OPERATOR`**: #127 se ejecuta antes de #124 por decisión expresa del responsable. **`MUST_ASSURED=NOT_VERIFIED`**; #124 y #128 siguen MUST/P0 y pendientes. La excepción afecta al orden y no suprime guardas científicas, de RAM o de presupuesto. Se mantiene la reserva estimada de 5–7 h para esas dos issues sin acreditar disponibilidad futura ni cumplimiento. Las 22 h declaradas son esfuerzo estimado anterior. No se modifica retroactivamente el plan aprobado, la memoria académica ni documentación general de S10.

Evidencias locales: [declaración y checkpoint GO](../../ml/reports/rhythm_v1/issue127_classical_v1/b1_campaign_20261018/operator_go_checkpoint.json), SHA `61bf369c3596cf7fc124eab163a0d349740d142c0928592db1a29b49aa2410a7`; [identidad del permiso](../../ml/reports/rhythm_v1/issue127_classical_v1/b1_campaign_20261018/authorization_identity.json). El SHA del permiso inmutable es `78839edb8ddbac49854b9ee075bfdfa6d5bf463685a8e87f39751057f32ceee9`. Estos archivos y los artefactos científicos permanecen ignorados por Git.

### B. Identidades, preflight y ejecución real

Se mantienen las identidades exactas de §15.D: manifiesto B0 canónico `066c0955755a0a42f5a22134d3c0a7ede99212c36129dc28e7084e97bed95a71`, ambos hashes de configuración, ambos métodos integrales y los bytes del runner. Los manifiestos/configuraciones `DRAFT`, `sealed=false` son snapshots de preparación que no se reescriben; los sellos operativos por intento y el permiso posterior acreditan la campaña real.

Los [preflight SVM](../../ml/reports/rhythm_v1/issue127_classical_v1/b1_campaign_20261018/input_preflight_svm_PASS.json) y [LightGBM](../../ml/reports/rhythm_v1/issue127_classical_v1/b1_campaign_20261018/input_preflight_lightgbm_PASS.json) fueron PASS antes de reservar: identidades, ventanas y G2 exacto en los 100 IDs de coste prefijados, `rtol=atol=0`. No se regeneró el dataset ni se sustituyó el G2 oficial. La señal para latencia es MLII/mV/360 Hz de validation autorizada, residente en memoria tras lectura/hash/decodificación medidos aparte.

Train conserva 4.165 ventanas (3.883 N + 282 AFIB), 27 grupos; validation común conserva 1.154 (1.019 N + 135 AFIB), ocho grupos. Se mantiene la partición por sujeto, con 201/202 agrupados, ventanas puras de 10 s, 3.600 muestras, rejilla original y preparación identidad. Las AFIB de train siguen distribuidas como 111 + 169 + 2; las de validation, 126 + 9. No se accedió a señales o anotaciones del test reservado.

Cada invocación productiva utilizó un worker independiente mediante `spawn`, CPU, seed 42 y cuatro hilos, sin GPU. Se volvió a comprobar la autorización, las identidades, el presupuesto y RAM antes de cada reserva. Los cuatro intentos siguen exactamente el orden autorizado y la secuencia `RESERVED → STARTED → COMPLETED`.

| Orden e intento | Estado | RAM disponible antes de reservar (bytes) | Pared supervisada (s) | Pico RSS muestreado (bytes) |
|---|---|---:|---:|---:|
| 1. `issue127_svm_smoke_01` | COMPLETED | 6.239.457.280 | 3,065097 | 326.123.520 |
| 2. `issue127_svm_fit_01` | COMPLETED | 6.297.018.368 | 8,643287 | 438.829.056 |
| 3. `issue127_lightgbm_smoke_01` | COMPLETED | 6.317.940.736 | 2,914441 | 329.920.512 |
| 4. `issue127_lightgbm_fit_01` | COMPLETED | 6.228.865.024 | 8,493308 | 441.344.000 |

Guardas preservadas: mínimo 4 GiB disponibles; máximo 7.200 s y 10 GiB RSS por worker; cero retries. El supervisor muestrea RSS cada 50 ms, por lo que puede omitir picos intermedios. No se confunde su pared con el tiempo del ajuste ni con horas de dedicación humana.

Los smokes contienen los dos subchequeos ya preregistrados: fixture fabricado de 64 filas y subconjunto train de 32 filas (16 por clase), con instancias nuevas. Son dos smokes técnicos, no cuatro fits científicos. En el smoke LightGBM el fixture produce 500 árboles y el subconjunto train uno; no se usa validation ni early stopping en esos subchequeos. Todos los payloads y recargas son válidos; las cuatro recargas registran clases idénticas y diferencia máxima de scores 0. Las recargas se hicieron dentro de los intentos, sin volver a cargar o predecir durante esta auditoría final.

| Intento | SHA-256 del preregistro anterior a la reserva |
|---|---|
| SVM smoke | `d8f38a27ea57d6cd0ea59e5fe087d3731a135d0c91c957bc62f8eb2a3ca1f9d4` |
| SVM fit | `db5497bbb24974f52b9c4b37176f723d153c677446615c97d11061f05f02ba0c` |
| LightGBM smoke | `320dc56bbad8c404fb3372e1a00140dd8bcb85e8ecb2ca2109e28b549c23a323` |
| LightGBM fit | `b3653066b81c3fa6301f4d04f918ec2022954fd1cf3450923c5f21800b59a755` |

### C. Ajuste, scores y selección realmente observados

**SVM RBF:** un único `Pipeline(StandardScaler, SVC)` entrenado en las 4.165 filas train, `C=1`, `gamma="scale"`, `class_weight="balanced"`, `probability=False`, `max_iter=20000`. Resultado: `fit_status=0`, 1.066 iteraciones, soportes `[677,52]`, sin avisos de convergencia. El scaler registra 4.165 filas; los pesos aprendidos solo de train son `[0.5363121297965491, 7.384751773049645]`. El margen `decision_function` no es probabilidad calibrada. Se conserva `predict` y no se ajusta el umbral con validation.

**LightGBM CPU:** un único fit, tasa 0,05, 15 hojas, máximo 500 rondas y `scale_pos_weight=3883/282=13.76950354609929`, procedente solo de train. Única métrica de selección: macro-F1 operacional no ponderado de validation; métrica nativa `"None"`, paciencia 30, `min_delta=0`, primer máximo en los empates. Se observaron **31 rondas**, con el máximo empatado en las primeras 11; `best_iteration_=1`, `n_estimators_=1` y modelo final con un árbol. Las 31 rondas son parte del mismo fit, no 31 intentos ni un refit. No se cambia la selección porque el resultado sea todo N.

Los diagnósticos del fit no registran avisos Python de ajuste. Los logs preservan los mensajes nativos y los avisos posteriores de LightGBM sobre nombres de features en predicción/recarga/costes; el orden de las seis columnas permanece fijado y comprobado. También se conserva un aviso de caché temporal de Matplotlib por falta de escritura en la ubicación predeterminada. No se ocultan los avisos ni se repiten experimentos por ellos. La marca técnica `promotable` del payload acredita validez del ajuste, no utilidad clínica ni selección como finalista.

### D. Resultados operacionales y comparación histórica

Evaluación #120 con filas N/AFIB y columnas N/AFIB/unavailable, sin eliminar filas. Los cinco métodos tienen los mismos 1.154 IDs, ocho grupos, cobertura 100 % y cero unavailable. Dummy, RF-G2 y FCN se contrastan desde predicciones históricas conservadas, sin entrenarlos ni ejecutar nuevas inferencias con ellos. Se verificaron los 14 archivos históricos de procedencia y los tres informes normalizados de A.

| Método | Macro-F1 | Balanced accuracy | Recall AFIB | Especificidad frente a AFIB (recall N) |
|---|---:|---:|---:|---:|
| Dummy histórico | 0,4689369535 | 0,5000000000 | 0/135 | 1,0000000000 |
| RF-G2 histórico | 0,4634468177 | 0,4816232327 | 1/135 | 0,9558390579 |
| FCN histórica | 0,6959315971 | 0,7042089194 | 66/135 | 0,9195289500 |
| SVM RBF G2 | 0,4434343185 | 0,4385381456 | 5/135 | 0,8400392542 |
| LightGBM G2 | 0,4689369535 | 0,5000000000 | 0/135 | 1,0000000000 |

Las cifras redondeadas de esta tabla no sustituyen la precisión completa de los JSON. Es una comparación descriptiva de desarrollo, sin prueba de superioridad estadística ni ranking de finalistas.

Matrices nuevas, con el orden operacional indicado:

```text
SVM:      [[856,163,0],[130,5,0]]
LightGBM: [[1019,0,0],[135,0,0]]
```

| Método / clase | Precisión | Recall | F1 |
|---|---:|---:|---:|
| SVM / N | 0,8681541582 | 0,8400392542 | 0,8538653367 |
| SVM / AFIB | 0,0297619048 | 0,0370370370 | 0,0330033003 |
| LightGBM / N | 0,8830155979 | 1,0000000000 | 0,9378739070 |
| LightGBM / AFIB | No definida | 0 | 0 |

LightGBM no predice ninguna AFIB: la precisión AFIB no tiene denominador positivo. El evaluador conserva `precision_defined=false` y valor operacional 0 por la convención #120; no se interpreta como una PPV empírica medida. Los recalls/F1 de clases sin soporte por grupo permanecen NA, nunca se rellenan con cero.

**Desglose completo por grupo.** Cada matriz abreviada es `[[TN,FP],[FN,TP]]` respecto a AFIB; en todos los grupos y familias hay cobertura 100 % y cero unavailable.

| Grupo | N / AFIB | SVM: matriz | Recall AFIB SVM | LightGBM: matriz | Recall AFIB LightGBM |
|---|---:|---|---:|---|---:|
| 108 | 179 / 0 | `[[62,117],[0,0]]` | NA | `[[179,0],[0,0]]` | NA |
| 116 | 179 / 0 | `[[179,0],[0,0]]` | NA | `[[179,0],[0,0]]` | NA |
| 118 | 179 / 0 | `[[179,0],[0,0]]` | NA | `[[179,0],[0,0]]` | NA |
| 203 | 0 / 126 | `[[0,0],[121,5]]` | 5/126 | `[[0,0],[126,0]]` | 0/126 |
| 209 | 161 / 0 | `[[152,9],[0,0]]` | NA | `[[161,0],[0,0]]` | NA |
| 212 | 179 / 0 | `[[142,37],[0,0]]` | NA | `[[179,0],[0,0]]` | NA |
| 217 | 0 / 9 | `[[0,0],[9,0]]` | 0/9 | `[[0,0],[9,0]]` | 0/9 |
| 233 | 142 / 0 | `[[142,0],[0,0]]` | NA | `[[142,0],[0,0]]` | NA |

Los cinco aciertos SVM AFIB pertenecen a 203; 217 queda en 0/9. Sus 163 falsos positivos se concentran en 108 (117), 212 (37) y 209 (9). LightGBM reproduce las decisiones todo N y las métricas de Dummy. SVM no mejora macro-F1 ni balanced accuracy de RF/Dummy; detectar cuatro AFIB más que RF no compensa globalmente sus errores. Ninguna de las dos configuraciones resuelve la detección de AFIB. El mecanismo causal del fallo no queda demostrado por esta comparación y no se modifica C/gamma, hojas, pesos, features o umbrales a posteriori.

Comparaciones persistidas: [SVM frente a históricos](../../ml/reports/rhythm_v1/issue127_classical_v1/b1_campaign_20261018/comparison_svm_vs_frozen.json), SHA `b07521c0be2998cfe2db2818ce2157aac2716bacfb948e8c09c3fd0cdffd6352`; [LightGBM frente a históricos](../../ml/reports/rhythm_v1/issue127_classical_v1/b1_campaign_20261018/comparison_lightgbm_vs_frozen.json), SHA `efc9170bdc1cd0da36dfc89f63d0acc6961b9fb9a4e765f8e42af1cc1c7e069f`; [recomprobación de procedencia y tabla conjunta](../../ml/reports/rhythm_v1/issue127_classical_v1/b1_campaign_20261018/historical_reference_recheck.json), SHA `7efd808113b2a755754f4497165df919edeba0fec472b45f769c37c5e9cbd4bf`.

### E. Costes reales completos y sus límites

Ambos `integral_costs_v1.json` son **MEASURED**: diez calentamientos y 100 mediciones, batch 1, sobre los IDs históricos prefijados; 100 predicciones disponibles, cero fallos y cero no medidos. El SHA del listado de 100 IDs es `d74e71e847a920c00fda7e9d1b6985829d465414474dcf871721865aa422da3a`. El método incluye preparación identidad, extracción de G2 y predictor con su transformación intrínseca. En SVM el scaler se cuenta una sola vez, dentro del pipeline.

| Coste observado | SVM | LightGBM |
|---|---:|---:|
| Fit científico, pared (s) | 0,934382 | 0,978917 |
| Latencia integral mediana (ms/ventana) | 1,886637 | 2,352101 |
| Latencia integral p95 (ms/ventana) | 2,024134 | 2,546896 |
| Reloj integral, suma de 100 llamadas (s) | 0,190273 | 0,238498 |
| Preparación, suma de 100 llamadas (s) | 0,016134 | 0,016372 |
| G2, suma de 100 llamadas (s) | 0,031898 | 0,032012 |
| Predictor y transformación intrínseca, suma (s) | 0,141770 | 0,189674 |
| Acceso/hash/decodificación de señal, fuera de latencia (s) | 0,674830 | 0,676607 |
| Pico RSS de proceso, `getrusage` (bytes) | 438.407.168 | 440.926.208 |
| Modelo persistido (bytes) | 51.805 | 7.124 |
| Inventario local explícito, 18 archivos únicos (bytes) | 373.506 | 329.232 |
| Latencia secundaria model-only mediana (ms) | 1,346170 | 1,825652 |
| Latencia secundaria model-only p95 (ms) | 1,467157 | 1,985120 |

La suma de fases no tiene que coincidir exactamente con el reloj integral independiente, que incluye overhead. El acceso a disco/decodificación, carga del modelo, entrenamiento y adquisición no se incluyen en la latencia residente. La pared total del worker en §16.B incluye tareas adicionales de evaluación, persistencia, recarga y validación. El pico `getrusage` y el RSS muestreado del supervisor son observaciones distintas y se conservan como tales.

`costs.json` sigue **PARTIALLY_MEASURED** con ámbito model-only: no se cambia su formato ni se presenta como coste integral. El inventario integral identifica código/configuración/modelo, excluye datasets y paquetes del entorno, y no equivale a una aplicación web desplegada. GPU, transferencia CPU/GPU, G1 y minibatches de entrenamiento son no aplicables con motivo explícito; no son costes cero medidos.

Entorno: AMD Ryzen 7 5800H, 16 CPU lógicas, 16.066.945.024 bytes de RAM; cuatro hilos CPU; Python 3.12.3, NumPy 2.4.4, SciPy 1.17.1, scikit-learn 1.8.0, LightGBM 4.6.0, joblib 1.5.3, psutil 7.2.2 y threadpoolctl 3.6.0. Hardware identificado por `hardware_sha256:6fc8ea2b356c16f2502eaf9fcb0e345ad71e43d900bf2231498b59b7c4b3115e`. Son mediciones locales de una campaña, sin garantía de igualdad binaria entre plataformas ni speedup controlado frente a las latencias históricas de Dummy/RF/FCN, obtenidas en otros recorridos/ejecuciones.

### F. Presupuesto, artefactos e integridad

| Categoría no fungible | Antes B1 | Después B1 |
|---|---:|---:|
| Fits científicos acumulados | 4/36 | 6/36 |
| Cribados | 2/9 | 4/9 |
| Smokes técnicos | 2/11 | 4/11 |
| Retries | 0/2 | 0/2 |
| Configuraciones QRS | 1/2 | 1/2 |

Ledger: de 12 a **24 eventos**, SHA anterior `b3f7d27ed5123ef273aa6e153f85ecb4e99110871e49f6facc7fd0e08f52f4c5`, final `75ea7ccee26ce99b4752e3b419750892096844f41a7bc5537993834e26f41df3`. Se añaden exactamente las tres transiciones de cada uno de los cuatro intentos autorizados. Sus ocho reservas nuevas acumuladas de S9 son categorías mixtas, no ocho fits. No se repite Dummy, RF, FCN, QRS ni un intento #127.

Los cuatro directorios de intento quedan bajo `ml/reports/rhythm_v1/issue127_classical_v1/`; cada uno conserva sello, precheck, supervisor, worker, resultado y payload. Los fits tienen modelo, diagnósticos, recarga, métricas, predicciones, costes secundarios e integrales. Los smokes tienen cinco artefactos de payload, incluidos los modelos técnicos fabricado/train. Todo permanece ignored; las rutas de modelos reales son las de cada intento, no un directorio de modelos supuesto.

| Artefacto del fit | SHA-256 SVM | SHA-256 LightGBM |
|---|---|---|
| `model.joblib` | `12d8f3d9cec3c29112d5d8e80a907ef49b1aad1ffdeb3d8c24aaecf9de54a384` | `9e6c9f4797d459e78bd9567ba0d7403c6ae977c5646876c471e3fd3f6fcec47c` |
| `metrics.json` | `073b8557561ef4bf75812888325ada2dde1e1522b6692b542a88d97c83fa4c12` | `c898f18e287f38d2904ec0d93f5fcd106b48a3e9ed6019f021122e4014b2d689` |
| `predictions.json` | `2eba0fca57314aa7c379f5e6a06e554c9a51dd880456503ae20fe5739988f2d8` | `972c0d6288c6494d9a774a6efb1711aff12654a9d722e28491e682b2f1fc8b0e` |
| `integral_costs_v1.json` | `8cf3c3d3b429d7c5b4bf007121998379ea218c1cff137575e9da749100201af9` | `527f32ce87d5da9976d8a32deb50024a408132c1cb103e186a252ad737742aa0` |

El [inventario SHA-256 de campaña](../../ml/reports/rhythm_v1/issue127_classical_v1/b1_campaign_20261018/artifact_inventory.json) identifica tamaños/rutas de todas las evidencias nuevas, sin versionar sus contenidos. El [resumen estructurado](../../ml/reports/rhythm_v1/issue127_classical_v1/b1_campaign_20261018/campaign_results.json) y la [verificación final](../../ml/reports/rhythm_v1/issue127_classical_v1/b1_campaign_20261018/final_integrity.json) registran resultados, hashes y comprobaciones de este cierre. El recibo final contiene el hash de este Markdown, evitando autorreferencia circular.

Las 21 autoridades congeladas, split, G2, configuración #104, fuentes/test de B0, evidencias A/B0 y referencias históricas mantienen sus bytes. #85 permanece preservado. El único cambio versionable de B1 es este apéndice documental; no se incorporan señales, datos propios, modelos, arrays, predicciones individuales, entornos, credenciales o rutas personales. No se modifica memoria LaTeX, bibliografía, firmware, backend o frontend.

### G. Validación, límites científicos y matriz de aceptación

La batería de ingeniería conserva **586 pruebas únicas PASS en dos ejecuciones independientes anteriores**. No se vuelve a ejecutar porque las fuentes no cambian, no se suman ambas pasadas y esos tests de fixtures no se convierten en evidencia de rendimiento clínico. En B1 sí se ejecutaron los cuatro intentos reales autorizados y, después, validadores de lectura de payloads, sellos, autorización, ledger, recargas, métricas, costes y comparación. Dos revisiones focalizadas independientes corroboraron los artefactos sin nuevos `fit`, `predict` ni deserializaciones. La validación estática del apéndice comprueba UTF-8, enlaces relativos, privacidad y `git diff --check`. Son comprobaciones locales; CI remoto no consultado.

La DoD se contrasta con S9-08 del plan aprobado y los requisitos conservados en este informe. El acceso remoto de lectura a #127 no quedó acreditado; por ello no se afirma que el estado GitHub actual haya sido verificado ni actualizado.

| Tarea / criterio | Evidencia concreta | Estado y pendiente |
|---|---|---|
| T1. Preregistrar SVM RBF y LightGBM CPU | Configuraciones de §15.D y cuatro sellos de §16.B, anteriores a reservas; seed, scores, parámetros y balance fijados | PASS; sin cambios post hoc |
| T2. Seis G2, misma población y aprendizaje solo train | Manifiestos #103/#104, metadata de 4.165/1.154 filas, scaler/pesos de §16.C y preflight de igualdad exacta | PASS |
| T3. Un smoke inicial y máximo un fit base por familia | Cuatro intentos COMPLETED y sus 12 eventos nuevos; SVM 1.066/20.000; LightGBM 31 rondas observadas/500 y primer máximo 1 con paciencia 30 | PASS; no más ejecuciones autorizadas |
| T4. Configuraciones, modelos, predicciones, grupos, avisos y costes completos | Payloads verificables, matrices de §16.D, ambos costes integrales MEASURED y costes secundarios separados | PASS |
| T5. Comparar con históricos sin tuning ni sustitución adversa | Dos comparaciones puras, tres informes históricos normalizados y 14 fuentes revalidadas | PASS; no se exige mejora |
| DoD1. Un fit por familia o estado explícito, con manifest y artefactos | Ambos fits COMPLETED, sellos/modelos/recargas/predicciones/costes identificados por SHA | PASS; ninguna familia queda sin ejecutar |
| DoD2. SVM convergida y margen sin interpretación probabilística | `fit_status=0`, sin avisos de convergencia, `probability=False` y `score_type=decision_margin` | PASS |
| DoD3. Scaler/balance train-only, población y denominadores intactos | Scaler 4.165 filas, pesos SVM y ratio LightGBM calculados solo con 3.883/282; validation 1.154/8 grupos | PASS |
| DoD4. Ambas configuraciones comparadas con costes y límites | §16.D–E y JSON de comparación; resultados negativos íntegros, sin reemplazar históricos | PASS |
| DoD5. Si solo cabe una, parcialidad y destino S10 explícitos | La condición de ejecución parcial no se da: ambas familias están COMPLETED | PASS; no queda una familia de #127 trasladada a S10 |

La separación entre sujetos se conserva, pero no demuestra generalización clínica: 126/135 AFIB de validation pertenecen a 203, solo hay nueve en 217, y train mantiene apenas dos ventanas AFIB de 222. Cada grupo de validation aporta una sola clase en esta población pura; macro-F1/BA binarios por grupo quedan NA donde falta soporte. El JSON conserva todas las métricas por clase/grupo con esa semántica. No se consideran ventanas como sujetos independientes.

Validation ya intervino en la elección de duración de #103 y en la selección de época FCN; ahora también determina el early stopping LightGBM. Por tanto, no es una evaluación final independiente. No se añade test, calibración, RR/G1, HRV ni una conclusión de transferencia a señales A0/ADC propias, que no equivalen a MLII/mV y carecen de ground truth clínico independiente. G1 sigue suspendido según #121 y esta entrega no ejecuta #122.

### H. Dictamen y siguiente acción administrativa

**#127 satisface sus tareas y criterios científicos/técnicos con resultados negativos documentados. Puede proponerse su cierre tras revisar e integrar esta entrega.** No queda entrenamiento SVM/LightGBM pendiente de esta issue para S10. Cualquier refinamiento futuro necesitaría otro preregistro, cupo y autorización; no queda autorizado por este cierre.

No se ha hecho stage, commit, push, PR, merge o cierre remoto en B1. El HEAD permanece `13c4b20d3340ac6272085e327f9d22824730a5cd`; el único diff versionable es este informe. No se declara #127 CLOSED ni Sprint 09 terminado: la revisión/integración administrativa sigue pendiente, y #124/#128 conservan sus obligaciones.

Commit propuesto para autorización posterior, únicamente con `docs/ml/issue_127_svm_rbf_lightgbm_g2.md`:

```text
docs(ml): documentar resultados científicos de SVM y LightGBM G2 (#127)

Refs #127
```

```text
B0_ENGINEERING=PASS
B1_SCIENTIFIC_CAMPAIGN=COMPLETED
SVM_SMOKE=COMPLETED
SVM_FIT=COMPLETED
LIGHTGBM_SMOKE=COMPLETED
LIGHTGBM_FIT=COMPLETED
FULL_INTEGRAL_COSTS_SVM=MEASURED
FULL_INTEGRAL_COSTS_LIGHTGBM=MEASURED
ISSUE127_DOD=PASS
ISSUE127_READY_TO_CLOSE=YES
ISSUE127_REMOTE_STATE=NOT_VERIFIED
GIT_STAGE_COMMIT_PUSH_PR_MERGE=NOT_PERFORMED
S9_REPRIORITIZED_BY_OPERATOR=YES
MUST_ASSURED=NOT_VERIFIED
ISSUE124=PENDING
ISSUE128=PENDING
SPRINT09_CLOSED=NO
TEST_READ=NO
NEW_RETRIES=0
```
