# Documentación cierre Sprint 08

**Periodo nominal:** 5–11 de octubre de 2026.
**Inicio efectivo de ejecución:** 7 de octubre de 2026, después de la revisión post-tutoría.
**Fecha de revisión y cierre técnico:** 13 de octubre de 2026. La integración y el cierre remoto permanecen pendientes.
**Milestone:** Sprint 08 - Dataset de ritmos, preparación y diseño experimental.
**Base revisada:** `develop`, commit `93e82f05fd8e36d5761399901f56bbdbe15c16ac`, merge del PR #118 de #108.
**Rama de #109:** `feat/issue-109-initial-baselines-sprint08-closeout`.
**Estado técnico:** `COMPLETE / READY_TO_MERGE`. Referencias iniciales y gates científicos verificados. Esfuerzo registrado: ≈23 h declaradas para #102–#108 y 4 h estimadas para #109, aceptadas por el operador, total mixto ≈27 h. No se declara aún la issue o el milestone cerrados remotamente.

## Objetivo del sprint

Sprint 08 debe dejar materializado el desarrollo de ritmos, resolver el alcance y la duración, identificar una preparación científica reproducible y comprobar el recorrido inicial con Dummy y una referencia RF-G2 válida. También debe conservar los diseños de métodos publicados, generación sintética, Replay, FC y episodios, y distinguirlos de sus implementaciones posteriores.

El cierre técnico se apoya en [el plan del sprint](planSprint08_post_tutoria.md), la [adenda post-tutoría](../architecture/decisiones_post_tutoria_2026-10-06.md) y los entregables integrados. No implica completar todas las funcionalidades finales del TFG, seleccionar un modelo definitivo o resolver la adquisición. La [preparación de Sprint 07](cierreSprint07.md) permanece como antecedente histórico.

Se mantienen separados los tres ámbitos:

| Ámbito | Estado y límite |
|---|---|
| Latidos N/S/V/F/Q, derivado de Kaggle | #85 congelado. Su modelo, datos y métricas no son referencias del problema de ritmos. |
| Ritmos N/AFIB, MIT-BIH original | Desarrollo materializado y ventana de 10 s seleccionada. Referencias iniciales verificables, sin test ni validación clínica. |
| Señal propia A0/ADC | Instrumentación y control físico realizados. Sin ground truth clínico ni equivalencia automática con MLII/mV. |

## Alcance real, issues y evidencias

`IMPLEMENTED` identifica código existente, `TESTED` una prueba delimitada, `EXECUTED` una ejecución identificada y `OBSERVED` sus resultados. `DESIGN_ONLY` y `SPECIFIED` no acreditan implementación. `INTEGRATED` acredita presencia en el historial local de develop, sin certificar por sí solo el estado remoto CLOSED de una issue.

| Issue | Estado técnico real | Entregado y evidencia | Pendiente y destino |
|---|---|---|---|
| #102 · Auditar el alcance | EXECUTED, OBSERVED, INTEGRATED | [Auditoría y dictamen](../ml/issue_102_auditoria_alcance_ritmos.md), [criterios predeclarados](../../ml/configs/rhythm_v1/criterios_predeclarados_v1.json). Benchmark principal N/AFIB, sin adicionales aceptadas. | No reabrir el alcance en #109. Cualquier ampliación exige revisión distinta sobre desarrollo. |
| #103 · Construir el dataset | IMPLEMENTED, TESTED, EXECUTED, INTEGRATED | [Construcción y comparación](../ml/issue_103_dataset_desarrollo_ritmos.md), [cobertura](../ml/issue_103_cobertura_desarrollo.csv), [manifiesto A](../../ml/data/manifests/rhythm_development_build_v1.json), [manifiesto B](../../ml/data/manifests/rhythm_duration_comparison_v1.json), notebooks [09](../../ml/notebooks/09_construccion_dataset_desarrollo_ritmos.ipynb) y [10](../../ml/notebooks/10_comparacion_duracion_rf_g2.ipynb). Dos RF consumidos, duración 10 s seleccionada. | Ampliación de modelos y controles en S9/S10. No repetir 5/10 s. 30 s es cobertura secundaria, L/2 no ejecutado. |
| #104 · Perfiles y preparación | IMPLEMENTED y TESTED para identidad y separación de referencias. DESIGN_ONLY para filtro | [Informe](../ml/issue_104_preparacion_perfiles_ecg.md), [perfiles](../../ml/configs/rhythm_v1/preparacion_perfiles_v1.json) y [helper](../../ml/src/rhythm/signal_preparation.py). Identidad MLII/mV y preservación ADC separadas. | Filtro elegido, producto FILTERED, botón e integración web en S9. Estudio propio/IA en S9–S10. |
| #105 · Método publicado y comparación propia | SPECIFIED, DESIGN_ONLY, INTEGRATED | [Ficha Andreotti y comparación](../ml/issue_105_metodos_publicados_comparacion_propia.md), [configuración declarativa](../../ml/configs/rhythm_v1/comparacion_publicada_v1.json). Adaptación moderada, G2 frente a G1+G2 condicionado y cupos reasignados. | Implementación, atribución/licencias y smoke Andreotti en S9. QRS/G1 antes de usar RR. Comparación/refinamiento en S9–S10. |
| #106 · ECG sintético | SPECIFIED, DESIGN_ONLY, INTEGRATED | [Selección y protocolo](../ml/issue_106_generacion_ecg_sintetica.md), [especificación](../../ml/configs/rhythm_v1/synthetic_ecg_protocol_v1.json). McSharry reducido con RR constante para pruebas técnicas. | Implementar y comprobar tres controles en S9. AFIB sintética y augmentación siguen deshabilitadas. Replay sintético opcional. |
| #107 · Replay, FC y episodios | SPECIFIED, DESIGN_ONLY, INTEGRATED | [Interfaces y 21 casos](../architecture/issue_107_replay_fc_localizacion_temporal.md). Dos fuentes principales, relojes originales, referencia fuera de X, procedimientos posteriores. | 21 casos integrales pendientes, ninguno implementado ni probado integralmente. Adaptadores/filtro/FC en S9. Propia y episodios en S9–S10. |
| #108 · Diagnóstico de adquisición | IMPLEMENTED, TESTED, EXECUTED, PHYSICALLY_VALIDATED, INTEGRATED | [Instrumentación y campaña C1–I3](../architecture/issue_108_instrumentacion_diagnostico_adquisicion.md), builds e informes privados identificados. Gate PASS y frontera publish dominante. | Causa interna e histórica no localizada. Subdivisión diagnóstica posterior antes de elegir intervención. No se declara adquisición solucionada. |
| #109 · Referencias iniciales y cierre | IMPLEMENTED, TESTED, EXECUTED, OBSERVED, REUSED y READY_TO_MERGE | [Informe](../ml/issue_109_referencias_iniciales_cierre.md), [configuración](../../ml/configs/rhythm_v1/referencias_iniciales_v1.json), [manifiesto](../../ml/data/manifests/rhythm_initial_baselines_v1.json), [notebook 11](../../ml/notebooks/11_referencias_iniciales_ritmos.ipynb), runner y tests. Un Dummy ejecutado, RF histórico reutilizado sin fit. Registro de esfuerzo aceptado. | Integración y cierre remoto pendientes. |

Los estados históricos de los documentos se conservan. El RF 0/2 de Fase A de #103, la preparación entonces pendiente y las propuestas iniciales describen aquel checkpoint. La Fase B posterior documenta dos fits completados y duración 10 s. No se alteran manifiestos históricos para actualizar sus hashes a documentos posteriores.

### Integración local

| Entrega | PR y merge local |
|---|---|
| #102, auditoría | PR #110, `19a67aa` |
| #103, Fase A | PR #111, `253f53a` |
| #102, dictamen final | PR #112, `5b129b4` |
| #104 | PR #113, `bc7c2b9` |
| #103, Fase B | PR #114, `8b49711` |
| #105 | PR #115, `6e6b6a9` |
| #106 | PR #116, `c526f49` |
| #107 | PR #117, `725860a` |
| #108 | PR #118, `93e82f0` |

Esta tabla procede del historial local. La ejecución de #109 no crea ni modifica milestones, issues, PR o estados de Projects.

## Protocolo, dataset y cobertura

Fuente MIT-BIH Arrhythmia Database 1.0.0, MLII seleccionado por nombre, amplitud física en mV y reloj de 360 Hz. N=0 significa ritmo anotado normal, AFIB=1 es la clase positiva. No significa paciente sano ni detector universal de arritmias.

La [asignación congelada](../../ml/data/splits/mitbih_original/rhythm_protocol_v1.json) conserva 44 registros y 43 grupos: 28/8/8 registros y 27/8/8 grupos en train/validation/test. 201/202 siguen agrupados, sin concatenar sus señales o relojes. Se verifica pertenencia, no se consultan señales, etiquetas o soporte científico de test.

```text
split_sha256 = 28459b8816b6fd50f7a2c4d0860001f6488f4273b93f7c99b9f814311807af6c
phase_a_scientific_identity = 345a1bc1730f6f1f847fae8e99fa1d51778b04358f295a49a608f7a84aed39cd
duration_seconds = 10
window_samples = 3600
grid_origin_sample = 0
stride_samples = 3600
purity = 1.0
```

Las ventanas completas utilizan intervalos semiabiertos por registro. No se desplaza la rejilla, se imputan ausencias o se convierte un ritmo ajeno/desconocido en N. Cinco segundos conserva su papel histórico. Treinta segundos queda fuera del ranking y L/2 no se ha ejecutado.

| Población 10 s | Ventanas | N | AFIB | Grupos totales | Grupos N | Grupos AFIB |
|---|---:|---:|---:|---:|---:|---:|
| Train nativo | 4.165 | 3.883 | 282 | 27 | 26 | 3 |
| Validation nativa/común | 1.154 | 1.019 | 135 | 8 | 6 | 2 |

| Grupo con AFIB | Split | Ventanas elegibles de 10 s | Mínimo previo | Estado |
|---|---|---:|---:|---|
| 201/202 | train | 111 | 2 | PASS |
| 210 | train | 169 | 2 | PASS |
| 222 | train | 2 | 2 | PASS, soporte frágil |
| 203 | validation | 126 | 2 | PASS |
| 217 | validation | 9 | 2 | PASS |

Los mínimos de #92/#95 se cumplen: tres grupos AFIB train y dos validation, con dos ventanas elegibles por grupo como mínimo. Son mínimos operativos, no potencia estadística. Una modificación futura de receta o disponibilidad requiere revisar cobertura sin mover sujetos ni rescatar test.

En la rejilla 10 s hay 5.040 candidatas completas train y 1.440 validation. Las no elegibles no son todas pérdidas técnicas: incluyen otros ritmos, desconocidos y mezclas. Los motivos y las intersecciones permanecen en los índices de Fase A. Cada rejilla conserva 36 colas incompletas, 28 train y ocho validation. Las ventanas puras N/AFIB no presentan pérdidas técnicas bajo la política inicial, sin que esto certifique señal clínicamente limpia.

Se distinguen cobertura del dataset, cobertura de evaluación y rendimiento del predictor. El benchmark puro no mide clasificación de transiciones, ritmos desconocidos ni localización de episodios. 126 de las 135 ventanas AFIB evaluadas proceden del grupo 203.

## Preparación científica y representación

```text
model_preprocessing_ref = mitbih_mlii_identity_v1/1.0.0/sha256:46785b2f414c9c9403fd3bddf559a496b80d4aeeb5ad1e3e61957780232cda5e
representation_ref = g2_simple_ecg_v1/1.0.0/sha256:4b7f23370891be7ddf07db8aa3fbe090b1251b87be25543b9d7c983db63f96ee
g2_implementation_sha256 = 3fdb2228217ca89d95b6335f3ee6780b2666e93f09099a38712619cad2511aae
```

La preparación es identidad, sin filtro, remuestreo, normalización aprendida ni contexto externo. G2 conserva el orden `std`, `median`, `iqr`, `rms`, `robust_range`, `mean_abs_diff`, en float64. Usa desviación poblacional, cuantiles lineales, RMS, Q95−Q05 y media de diferencias absolutas. No usa RR, QRS, anotaciones, identidades, pureza ni muestras exteriores.

RAW, filtro visual y `model_preprocessing_ref` permanecen separados. #104 implementa un helper de referencias, sin acreditar un filtro real o un botón OFF/ON integrado. A0/ADC propio conserva otro perfil, derivación desconocida y ausencia de ground truth. No se utiliza en este entrenamiento o evaluación.

## Referencias clásicas iniciales

### Auditoría de reutilización RF-G2

No se entrenó un tercer RF para completar #109. El recibo conservado comprueba estas dimensiones contra las identidades y artefactos originales de #103:

| Dimensión | RF histórico 10 s | Referencia requerida en #109 | Coincide |
|---|---|---|---|
| Dataset | Bundle A `345a1bc...` y derivados B identificados | El mismo bundle y derivados, sin reconstrucción | Sí |
| Split | SHA-256 `28459b...` | Misma asignación, sin cambios | Sí |
| Train | 4.165 ventanas, 27 grupos, N=3.883/AFIB=282 | Mismos IDs, grupos y counts | Sí |
| Validation | 1.154 ventanas comunes, ocho grupos, N=1.019/AFIB=135 | Mismos IDs y denominador | Sí |
| Ventana y stride | 10 s, 3.600 muestras, S=L, origen 0 | Idénticos | Sí |
| Pureza | 100 %, ventanas completas | Idéntica | Sí |
| Preparación | Identidad #104, MLII/mV/360 Hz | Misma referencia y código | Sí |
| Representación y feature order | G2 congelado, seis características | Misma configuración, orden e implementación | Sí |
| Modelo | RandomForestClassifier | Mismo artefacto serializado | Sí |
| Hiperparámetros | 200 árboles, min_samples_leaf=5, max_features=sqrt | Idénticos | Sí |
| Seed y threads | 42 y n_jobs=4 | Idénticos | Sí |
| Class weight | balanced desde train | Misma política y train | Sí |
| Versiones relevantes | Python 3.12.3, NumPy 2.4.4, sklearn 1.8.0, SciPy 1.17.1, joblib 1.5.3 | Versiones efectivas comprobadas y compatibles | Sí |
| Ejecución original | Ledger #103, dos fits de duración | Sin fit ficticio ni nuevo timestamp de entrenamiento | Sí |

Las quince dimensiones del recibo de reutilización resultan MATCH. Se verificaron configuración, versiones científicas, IDs y hashes con las recetas originales, sin normalizar arbitrariamente JSON históricos. Las métricas se contrastaron con las predicciones persistidas y el modelo recargado. No hubo fit RF adicional.

El hash histórico de #95 pertenece a la revisión usada por #103. Su adenda #105 posterior reasigna PatchTST a Andreotti y no modifica retroactivamente aquella identidad. Se contrasta la versión histórica correspondiente, sin actualizar los manifiestos anteriores para aparentar que conocían esa adenda.

El run RF original no registró execution_id autónomo, commit Git ni dirty state. Se conservan como NOT_RECORDED. Su identidad compuesta recuperable es experimento `rhythm_duration_comparison_v1`, candidato `rf_g2_10s` y preflight `34e755...0f0`, además de hashes de artefactos y ledger. El ajuste original comenzó el 08/10/2026 a las 16:46:24.244971 UTC y terminó a las 16:46:24.507730 UTC. No se inventan campos históricos ni se sustituye su fecha por la de #109.

```text
REUSED_FROM = #103
RF_G2_REUSE = VALID
NEW_RF_FIT = NO
RF_FIT_COST_109 = 0
original_preflight_sha256 = 34e755452f3fa44141ce20ce93efd27a2841b7c9ba952fc6627618b6ce5230f0
original_rf_10s_sha256 = 6938771616eb3f589b3abcb74875b9002181da85cda64f156772bcd29adc54bb
```

La equivalencia válida permite REUSED_FROM=#103. Un futuro cambio científicamente relevante invalidaría esta reutilización y exigiría revisión/cupo antes de entrenar, sin optimización post hoc.

### Dummy preregistrado

La estrategia está fijada en #95 §3: `DummyClassifier(strategy="most_frequent")`. #95 §11 ordena un único ajuste después de seleccionar duración, dentro del cribado. Aprende la clase mayoritaria exclusivamente de train e ignora los valores de G2. Se registra random_state=42 por continuidad con el protocolo, sin que esta estrategia determinista utilice la semilla para producir predicciones.

Se mantuvieron población 10 s, preparación, representación y clases de RF. El preflight se persistió a las 10:34:09.990129 UTC del 13/10/2026, antes del intento iniciado a las 10:34:10.197778 UTC. El ledger conserva un intento y un fit científico completado, sin fallos o reintentos. La recarga del Dummy devuelve predicciones idénticas. No hubo fit SVM, LightGBM, red o Transformer.

```text
DUMMY_GATE = PASS
DUMMY_EXECUTION_ID = issue109_dummy_20261013T103409990110Z
DUMMY_SCIENTIFIC_FITS = 1
DUMMY_BUDGET_CATEGORY = screening
NEW_RF_FIT = NO
RF_FIT_COST_109 = 0
```

Identidad reproducible de #109:

| Elemento | Identidad |
|---|---|
| Configuración canónica | `848688f51cc7f9645b3d6b67a739afb6dfa60264459b680a156f0bcda3a893be` |
| SHA-256 del archivo de configuración | `3a0cbc647e8d0cc040ca87a5190ce473d69384590a5897ea1cc674ae6f5a20ed` |
| Fuente del runner | `e254f3003a6a3b8468bac68cfe07fe2b89485604069d688392499b744649493f` |
| Preflight de ejecución | `534bb9566dcaaa6596ecf0563e44b0ee95a96200be67095b1f28e435c61178bf` |
| Identidad científica del resultado | `78fe8399dda2dbda2cabf24ab4a43f5217c2deca172a7a99e32a75fc41f86758` |
| Train window IDs | `8cf245d89a6f483c1f00aaf04cf859cc4f11dea6370d661f2c2a9fe04d08a13f` |
| Validation window IDs | `bf110fcc7728f1fd068e60e257415dc73e1c722cb3c00739975de15ba764aa6f` |

El preflight identifica HEAD `93e82f0`, rama de #109 y dirty=true, con hashes de los seis archivos nuevos presentes antes del fit. Incluye entorno, poblaciones/grupos, dataset, split, receta, G2, mapping, estrategia, seed, métricas, rutas y categoría. Las actualizaciones documentales posteriores no reescriben esos hashes del checkpoint previo.

Entorno efectivo: Python 3.12.3, NumPy 2.4.4, pandas 3.0.2, SciPy 1.17.1, scikit-learn 1.8.0, joblib 1.5.3, WFDB 4.3.1 y threadpoolctl 3.6.0, Linux x86_64, Ryzen 7 5800H, cuatro hilos. La instantánea RAM del sistema registra MemTotal=16.066.945.024 y MemAvailable=4.006.400.000 bytes, sin prometer disponibilidad constante. Se utilizó `.venv-ritmos`, sin mezclarlo con `.venv`, instalar dependencias o tocar CUDA/PyTorch.

### Métricas y comparación

RF conserva sus resultados históricos de #103, sin nuevo entrenamiento. Dummy se ejecutó una sola vez en #109. La métrica principal es macro-F1, balanced accuracy es complementaria obligatoria. Confusión con filas reales y columnas predichas, clases en orden N, AFIB. Las clases fijas permanecen 0 y 1 y zero_division=0, sin convertir una clase sin predicciones en ausencia de soporte real.

| Métrica en validation | RF-G2 10 s reutilizado | Dummy most_frequent |
|---|---:|---:|
| Macro-F1 | 0,463446817684753 | 0,468936953520479 |
| Balanced accuracy | 0,481623232653655 | 0,5 |
| Precision N | 0,879061371841155 | 0,883015597920277 |
| Recall N / especificidad N | 0,955839057899902 | 1 |
| F1 N | 0,9158439116126 | 0,937873907040957 |
| Support N | 1.019 | 1.019 |
| Precision AFIB | 0,021739130434783 | 0 |
| Recall AFIB / sensibilidad AFIB | 0,007407407407407 | 0 |
| F1 AFIB | 0,011049723756906 | 0 |
| Support AFIB | 135 | 135 |
| Total evaluado | 1.154 | 1.154 |
| Grupos evaluados | 8 | 8 |
| Predicciones disponibles | 1.154/1.154 | 1.154/1.154 |
| Fallos/abstenciones | 0 | 0 |
| Confusión | `[[974,45],[134,1]]` | `[[1019,0],[135,0]]` |

La cobertura de evaluación es del 100 % de las 1.154 ventanas objetivo para ambas referencias, sin exclusiones añadidas por resultados. No se confunde con cobertura del recorrido continuo. Ningún grupo carece de predicciones válidas, pero Dummy no detecta AFIB en ninguno de sus dos grupos y RF no detecta ninguna de las nueve ventanas AFIB de 217.

| Grupo validation | N | AFIB | Correctas N RF / Dummy | Correctas AFIB RF / Dummy |
|---|---:|---:|---:|---:|
| 108 | 179 | 0 | 141 / 179 | No aplicable |
| 116 | 179 | 0 | 179 / 179 | No aplicable |
| 118 | 179 | 0 | 179 / 179 | No aplicable |
| 203 | 0 | 126 | No aplicable | 1 / 0 |
| 209 | 161 | 0 | 160 / 161 | No aplicable |
| 212 | 179 | 0 | 173 / 179 | No aplicable |
| 217 | 0 | 9 | No aplicable | 0 / 0 |
| 233 | 142 | 0 | 142 / 142 | No aplicable |

Los grupos monoclase conservan balanced accuracy=null y recall de la clase ausente=null. No se sustituyen por cero para simular una evaluación binaria completa por grupo.

Dummy predice N en todas las ventanas y obtiene macro-F1≈0,468937 y balanced accuracy=0,5. RF queda por debajo en ambas métricas y detecta una de 135 AFIB, sin demostrar un detector útil. El resultado adverso se conserva. No se cambia ventana, features, seed, balanceo, threshold o split, ni se selecciona un modelo final mediante esta comparación. Ambas referencias permiten comprobar el recorrido, no cerrar el ranking ni promover automáticamente RF.

### Coste e identidad de artefactos

| Concepto | RF-G2 10 s reutilizado | Dummy #109 |
|---|---|---|
| SCIENTIFIC_FIT_COST | Un fit histórico de #103, cero fits nuevos en #109 | Un nuevo fit, categoría cribado |
| Tiempo de fit, s | 0,261508986994158 | 0,001535683986731 |
| Latencia completa mediana, ms | 23,756487993523479 | 0,849942996865138 |
| Latencia completa p95, ms | 24,264494332601316 | 0,92355128726922 |
| Modelo serializado, bytes | 1.977.625 | 583 |
| Artefactos de inferencia, bytes | 2.004.639 | 27.597 |
| Predicción de validation | Resultado histórico conservado | 1.154 filas en 0,000342873041518 s |
| ENGINEERING_TIME | No derivable del fit o de timestamps | ≈23 h declaradas #102–#108 + 4 h estimadas #109 aceptadas por el operador. Total mixto ≈27 h |

La política completa incluye preparación, verificaciones internas/hashes, G2 y predict, con batch 1, diez calentamientos y las mismas cien ventanas preseleccionadas. Excluye carga inicial y espera de adquirir 10 s. Dummy usa una pasada de cien mediciones, sin repetir el fit. La diferencia de fechas/condiciones impide atribuir un speedup controlado a comparar estas latencias históricas. No acreditan latencia de la aplicación desplegada.

RSS máximo de proceso #109: 264.904.704 bytes. Incluye el recorrido del proceso, sin atribuirlo al coste aislado del ajuste Dummy. El valor numérico de RSS de RF #103 no se persistió y no se inventa. La guarda de 10 GiB y el límite de fit de 7.200 s son límites operativos, no mediciones.

Los artefactos originales RF no se copian como resultados nuevos. El recibo #109 conserva identidad original y hash. Dummy y los siete archivos de reportes identificados, además del resultado local, quedan locales ignorados, bajo `ml/models/rhythm_v1/issue109_initial_baselines_v1/` y `ml/reports/rhythm_v1/issue109_initial_baselines_v1/`. El [manifiesto pequeño versionable](../../ml/data/manifests/rhythm_initial_baselines_v1.json) enumera los ocho hashes.

| Artefacto local #109 | SHA-256 |
|---|---|
| dummy_most_frequent_10s.joblib | `039dd1c89769be61205fa86f8f413921984282b1797d2231ea7fb331dcb7039a` |
| config_snapshot.json | `3a0cbc647e8d0cc040ca87a5190ce473d69384590a5897ea1cc674ae6f5a20ed` |
| fit_ledger.json | `97faf44163000f2535ea43ef65328d97cd8f7a851bc22ebbc8bfb869ea7648a5` |
| frozen_preflight.json | `534bb9566dcaaa6596ecf0563e44b0ee95a96200be67095b1f28e435c61178bf` |
| full_selected_latencies.csv | `9358393d3d7cea68426bda1ce5e99fb163af7008db2ea46871f387fd6d8384be` |
| metrics.json | `4d52732bb92482f83c379d39f89d433187de9ebf3071a96f4bd7c58b0f8e038b` |
| rf_reuse_receipt.json | `0934aaeeddd4a035e461df52c9ac2690d65d16dc63f2daa35d2623743ebf0134` |
| validation_predictions.csv | `c9737a12cb33fee8197225a925d3eedaee3b4a92677b40552109784d346f461d` |

## Presupuesto científico

Autoridad: [#95 §§9.2–9.3](../ml/issue_95_candidatos_entorno_ritmos.md) y [#105 §9](../ml/issue_105_metodos_publicados_comparacion_propia.md). La cota anterior al freeze es 36 fits, repartidos por categorías. No existe una bolsa de 34 ajustes libres después de #103.

| Categoría | Máximo | Consumido antes de #109 | Consumido #109 | Restante |
|---|---:|---:|---|---|
| Duración/preparación/stride | 6 | 2 | 0 | 4, sin reabrir decisiones congeladas |
| Cribado | 9 | 0 | 1, Dummy | 8 |
| Refinamiento | 6 | 0 | 0 | 6 |
| Seeds finalistas | 4 | 0 | 0 | 4 |
| Controles por sujetos | 10 | 0 | 0 | 10 |
| RR ideal descriptivo | 1 | 0 | 0 | 1 |

Los dos fits previos están registrados en el ledger de #103. #102/#104/#105/#106/#107/#108 no añaden fits científicos. La reutilización RF cuesta cero ajustes nuevos. El ledger de #109 conserva un intento Dummy completado, sin fallos o reintentos. Consumo científico acumulado: tres fits, dos duración y un cribado. La cifra restante de 33 es solo suma de cupos separados, sin bolsa fungible ni obligación de gastarlos. No se ejecutaron smoke o QRS en #109.

El cribado conserva siete principales, Dummy y Andreotti. El cupo opcional de PatchTST fue reasignado en #105 y permanece inactivo. Hay hasta 11 invocaciones smoke, dos configuraciones QRS y hasta dos refits train+validation posteriores al freeze. Son cotas separadas, sin consumo nuevo por el mero cierre de un sprint. La generación técnica McSharry tampoco crea un cupo de entrenamiento generativo.

## Adquisición, aplicación y límites

La campaña física #108 del 12/10/2026 supera su gate emparejado de p95 y descartes, con diferencias +1/+1/0 ms y sin incremento observado de descartes dentro de las seis capturas. Se conservan los contadores absolutos desde arranque y las cadencias menores de 200 Hz. El gate no demuestra ausencia general de impacto instrumental, pérdida cero ni 200 Hz efectivos.

Los 5.358 reportes sitúan aproximadamente el 94 % del tiempo del intento dentro de `publish_call_us`. Esta es una frontera agregada que incluye trabajo, espera y callbacks cooperativos, no causa interna discriminada. La causa de los descartes históricos de #93 permanece sin localizar. Las 212 lecturas de I2/2021 corresponden al intento completo, sin afirmar que todas ocurrieron exclusivamente dentro de publish.

La mejora no se escoge por intuición. #108 propone una subdivisión diagnóstica interna identificada, con control instrumental, antes de una intervención funcional. No se aumenta FIFO, se cambia concurrencia ni se sustituye hardware en #109. Los builds e informes físicos siguen privados y preservados.

Replay CSV y Directo visual existentes no equivalen a implementar el contrato completo. Replay MIT-BIH, consumidor analítico, expected/predicted, filtro visual, perfil propio/IA y episodios siguen tareas posteriores. La señal propia mantiene expected clínico ausente. HF>200 y LF<25 lpm son consignas estrictas, separadas de HRV y zonas porcentuales. Las guardas del estimador actual no cubren esos extremos. FC máxima y FN siguen pendientes de aclaración, sin elegir fórmula, colores o significado.

## Reserva del test y preservación de #85

#86 exploró el corpus completo antes de fijar el split. Esa exposición se mantiene declarada. Desde la asignación no se usa test de ritmos para clases, ejemplos visuales, ventanas, preparación, features, arquitecturas, hiperparámetros, seeds o selección. #109 no materializa test, calcula sus métricas ni predice sobre él.

La comprobación antes/después de #109 debe conservar split y archivos protegidos de #85. El modelo final de latidos conserva su identidad conocida, sin cargarse como referencia RF de ritmos:

```text
heartbeat_model_sha256 = 42219934ea662d8987a499ff9dd84326c5a587f9f1085021cb31a173e5f3425e
TEST_ACCESSED_FOR_MODEL_SELECTION = NO
TEST_METRICS_COMPUTED = NO
TEST_REMAINS_RESERVED = YES
HEARTBEAT_LINE_85_UNCHANGED = YES
```

El runner limita sus entradas al bundle de desarrollo identificado y sus poblaciones autorizadas. La guarda registra sus accesos y deniega RAW o datos científicos ajenos a la allowlist. No se han abierto señales/anotaciones de test, computado métricas test o reejecutado notebooks de #85. Su modelo y los archivos protegidos conservan los hashes. Tests de software con fixtures no equivalen al test científico reservado.

## Validaciones de #109 y evidencias históricas

| Comprobación de #109 | Resultado actual | Evidencia |
|---|---|---|
| Git/base e integración #108 | PASS | Historial local, base `93e82f0`, rama de #109 |
| Integridad de bundle/config/split | PASS | 42 hashes A y17 hashes B coherentes, recetas originales, split sin cambios |
| Equivalencia y recibo RF | PASS | Quince dimensiones MATCH, métricas/predicciones/recarga y coste originales |
| Preflight/ledger/fit Dummy | PASS | Preflight anterior al ajuste, un intento y un fit completado |
| Métricas, coste y recarga Dummy | PASS | Validation1.154, ocho hashes locales, predicciones recargadas iguales |
| Componente nuevo de #109 | 26/26 tests correctos | Fixtures y estimadores falsos, cero fits científicos en los tests |
| Integridad archivos previos | PASS | 292 archivos originales intactos, incluidas evidencias protegidas #85 |
| Documento nuevo | PASS en revisión estática | Enlaces locales, UTF-8, bloques y revisión no-index de whitespace |

El [runner](../../ml/src/rhythm/initial_baselines.py), sus [tests](../../ml/tests/test_initial_baselines.py), la [configuración](../../ml/configs/rhythm_v1/referencias_iniciales_v1.json), [manifiesto](../../ml/data/manifests/rhythm_initial_baselines_v1.json), [notebook 11](../../ml/notebooks/11_referencias_iniciales_ritmos.ipynb) e [informe técnico](../ml/issue_109_referencias_iniciales_cierre.md) permiten localizar la evidencia. El notebook es de lectura y no contiene fit. En esta revisión se saneó el archivo sin ejecutar sus celdas: nbformat válido, nueve celdas, cero outputs y cero execution_count no nulos. Su hash final es `f6eb820da47391420e1f59d81d58458f8c2b30a8debcb91728c59d26a8a05a79`. No coincide con el checkpoint anterior al fit conservado en preflight, `80088169adba972f189c2fd4ea8e4c108756bc88ea1f35746f4102f5fc80b7c2`. La comparación semántica del saneamiento confirma fuentes, código, orden y metadata estructural intactos. El [informe técnico](../ml/issue_109_referencias_iniciales_cierre.md) registra también el hash recibido y los límites de esa comparación. No se reescribe preflight ni se repite el único Dummy científico.

Las suites de #103/#104/#107/#108 y su control físico son evidencia histórica, no pruebas nuevas de #109. No se repiten notebooks finales, auditoría global de MIT-BIH, construcción A o los dos fits de duración. No se recompilan/sobrescriben los builds físicos ni se reabren las capturas.

Comandos pertinentes desde la raíz:

```bash
.venv-ritmos/bin/python -B ml/src/rhythm/initial_baselines.py --verify-only
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_initial_baselines.py'
git diff --check
git diff --no-index --check /dev/null docs/sprint/cierreSprint08.md
```

El modo verify-only es solo lectura y produce `verified_read_only`, RF_G2_REUSE=VALID, NEW_RF_FIT=NO y la identidad científica del resultado existente. La única ejecución científica usó `--execute-once`, después del preflight. **No repetir ese comando:** el runner rechaza un segundo ajuste y conserva el ledger. Los tests usan estimadores simulados y no crean un fit científico oculto. El exit1 del diff no-index contra /dev/null indica un archivo nuevo, sin errores de whitespace.

El informe técnico registra las validaciones finales adicionales de notebook, JSON, identidad, privacidad y Git. Los dos entornos permanecen separados y no se instalan paquetes.

## Seguridad, privacidad y entregables locales

La evidencia pública del cierre consiste en código/configuraciones/manifiestos pequeños e informes agregados. Modelos, arrays de desarrollo y resultados detallados permanecen locales e ignorados, según la organización existente. El clon Git no contiene toda la evidencia científica necesaria para reconstruir las ejecuciones.

El ECG propio, RAW, CSV, receipts, metadata física, informes privados y BIN/ELF no entran en Git. Los binarios pueden incorporar configuración local. No se publican secretos, rutas personales absolutas, certificados, tokens o contenido de entornos. #109 no copia datos privados a fixtures o notebooks.

Se distinguen los archivos nuevos versionables, las salidas ignoradas y los artefactos privados. `git diff --check` no cubre los archivos nuevos sin versionar, revisados por separado. El informe técnico reúne el status, stat y revisión de archivos finales. No se añade ningún modelo, array, captura física o entorno a Git, ni se realizan stage, commit, push o PR durante esta ejecución.

## Esfuerzo, desviaciones y retrospectiva

La planificación original suma 28–38 h de issues y 3–4 h de margen. Son rangos planificados, sin redacción académica, y no horas realizadas. No se extrae dedicación de fechas de commits, tests o mensajes.

**Registro aceptado por el operador el 13/10/2026:** **≈23 h agregadas declaradas para #102–#108** y **4 h estimadas para #109**. El operador pidió omitir el desglose individual del agregado y aceptó la estimación de #109. No se reparte el agregado por estimaciones ni se atribuyen ocho horas reales a #108 a partir de una estimación anterior.

| Ámbito | Dedicación | Procedencia |
|---|---|---|
| Agregado #102–#108 | ≈23 h | Declaración del operador, confirmada el 13/10/2026, sin incluir #109 |
| #109 | 4 h estimadas | Estimación propuesta por Codex y aceptada para el registro por el operador el 13/10/2026 |
| Total registrado Sprint 08 | ≈27 h | Suma mixta: ≈23 h declaradas + 4 h estimadas. No es un total íntegramente medido |

El registro de esfuerzo queda completo conforme a la petición posterior del operador y deja de bloquear el cierre documental. G16 comprueba la existencia y procedencia de ese registro declarado/estimado, no certifica horas reales medidas para todas las issues. Se conserva la distinción entre ≈23 h declaradas y 4 h estimadas, sin inventar un registro individual ni presentar ≈27 h como una medición completa.

El cierre técnico del 13 se sitúa dos días calendario después del vencimiento nominal 11 por las validaciones y el cierre pendientes. No implica dos días completos de trabajo ni cierre remoto en esa fecha. No se simula ejecución desde el 5. El tiempo disponible para S9 se reduce y obliga a revisar capacidad al comprometer su backlog, sin modificar aquí calendario, prioridades o gates.

La preparación produjo resultados poco favorables y diseños todavía sin implementación. Se preservan ambos: RF-G2 no aporta detección AFIB adecuada y la instrumentación #108 localiza una frontera, sin demostrar solución. La principal aportación del sprint es una base verificable, con cupos y estados explícitos, que permite continuar sin presentar las hipótesis como resultados.

## Backlog trasladado a Sprint 09 y Sprint 10

Este inventario consolida el plan aprobado y los límites de los entregables. No crea issues, cambia prioridades o promete que todas las tareas quepan en la semana nominal.

| Línea | Sprint 09 | Sprint 10 y condiciones |
|---|---|---|
| Clásicos y QRS | SVM RBF/LightGBM, RR/G1 solo tras preregistro y gate XQRS. No duplicar RF histórico. | Refinamiento de familias promovidas, comparación G2/G1+G2 con denominadores completos y ablación solo si conserva cupo. |
| Deep Learning | FCN, BiLSTM y TCN, con configuraciones y smoke antes de fit. | Hasta tres familias refinadas, hasta dos finalistas y seeds/controles compartidos. |
| Transformer | TST-Zerveas, topología/recursos identificados. PatchTST inactivo. | Refinar solo si promociona, sin contingencia automática que abra otra búsqueda. |
| Método publicado | Implementar adaptación Andreotti con atribución/licencias y smoke, desde cero. | Comparar métodos completos y aportación propia dentro del presupuesto, sin exigir superioridad. |
| Sintético | McSharry reducido, tres controles técnicos, manifiestos y validación numérica/morfológica. | Augmentación deshabilitada. Cualquier propuesta distinta exige justificación y revisión previa de presupuesto. Replay sintético opcional. |
| Aplicación | Adaptadores MIT-BIH/capturas, consumidores, expected separado de X, filtro visual justificado e inferencia provisional compatible. | Integrar artefacto seleccionado y comprobar equivalencia offline/Replay/Directo. |
| Propia/FC | Estudiar dominio ADC, reloj/continuidad, estimador/contexto/extremos y referencia FC máxima. FN permanece pendiente. | Predicción propia experimental solo con perfil justificado. Zonas/consignas con referencia y estimador defendibles, sin afirmaciones clínicas. |
| Episodios | Preservar recorrido continuo e intervalos, preregistrar agrupación y evaluación. | Implementar/medir si sus gates pasan, sin equiparar macro-F1 puro a precisión temporal. |
| Adquisición | Subdivisión diagnóstica única del interior de publish, con control instrumental. Intervención funcional solo cuando se discrimine mecanismo. | Comparación física de eventual mejora y consolidación de límites, preservando datos históricos. |
| Freeze y test | Desarrollo autorizado y configuraciones trazables. | Seeds, cinco controles por sujeto AFIB con controles N, freeze revisado, hasta dos refits permitidos y evaluación final reservada. |
| Memoria | Actualización controlada en una tarea académica posterior abierta expresamente. | Métodos/resultados/integración con evidencias, sin editar memoria durante #109. |

Se conservan las fechas orientativas S9 12–18 y S10 19–25 octubre, y la meta 26 octubre–1 noviembre para validación y borrador completo. Son objetivos revisables, no hechos o garantía de cumplimiento. Test no se abre para alcanzar una fecha.

## Cambios futuros de memoria — solo inventario

La copia académica no se edita ni se compila en #109. El inventario inicial #96 es histórico y no se reaplica. Los hechos siguientes se incorporarán cuando se abra su revisión, con fuentes actuales y sin redactar capítulos ahora.

| Parte | FUTURE_MEMORY_UPDATE y evidencia |
|---|---|
| C4, fuentes y alcance | Alcance N/AFIB cerrado en #102, sin adicionales. Distinguir dataset original, latidos derivados, ADC propio y sintético técnico. |
| C4, ventanas/cobertura | Desarrollo materializado #103, 10 s/3.600 muestras, rejilla0, strideL, pureza100 %, exclusiones y soporte por grupo.30 s secundario, L/2 no ejecutado. |
| C4, preparación y trazabilidad | Identidad #104, G2 congelado, hashes y ledger. Filtro visual separado, sin normalización poblacional de validation o acceso test. |
| C4, propia/adquisición | #108 con gate físico limitado y frontera publish dominante. Causa interna/histórica pendiente, cadencia observada distinta de 200 Hz y ausencia de ground truth clínico. |
| C5, modelado | Dummy preregistrado y resultado ejecutado de #109, RF reutilizado con costo incremental cero, resultado adverso preservado, presupuesto finito. Andreotti es diseño de adaptación y G1 depende de QRS. |
| C6, plataforma | Separar componentes existentes de Replay MIT-BIH, filtro, predictor, FC extrema y episodios pendientes de implementación/validación. |
| C7, resultados | Métricas completas iniciales, cobertura, errores, coste, sensibilidad RF 1/135 y concentración 126/135 en 203, sin validación clínica. |
| Sintéticos | McSharry reducido para TECHNICAL_TESTS, unidad abstracta y technical_periodic_pqrst. model_class_id=null, no mapping N/AFIB, no augmentación habilitada. |
| C3, planificación | Periodo nominal/inicio efectivo, cierre técnico del 13, ≈23 h agregadas #102–#108 declaradas + 4 h estimadas #109 aceptadas, total mixto ≈27 h, backlog real y desviaciones. |
| C8, conclusiones | Cumplimiento respaldado por evidencia y limitaciones/trabajo posterior, sin convertir diseños en implementación. |
| Resumen/Abstract | Actualizar conjuntamente cuando existan los resultados y funciones descritos. No anticipar integraciones. |

No se modifican LaTeX, bibliografía, Resumen, Abstract, anexos, PDF ni Overleaf. La inclusión del inventario no certifica el estado actual completo de la memoria ni su sincronización remota.

## Resumen técnico para tutoría

- El benchmark queda N/AFIB en MLII/mV, con separación por grupos y 10 s. Se conserva la exploración previa #86 y el test reservado desde la asignación.
- Desarrollo está materializado y los mínimos AFIB operativos se cumplen, con fuerte influencia de 203 y soporte train 222 de solo dos ventanas.
- RF-G2 10 s obtiene macro-F1≈0,4634 y detecta una de135 ventanas AFIB. Es una referencia inicial desfavorable, sin calidad suficiente para presentarlo como detector final.
- Dummy se ejecutó una vez: macro-F1≈0,468937, balanced accuracy=0,5 y ninguna AFIB detectada. RF se reutiliza con equivalencia válida y cero fits nuevos. Dummy supera estas métricas de RF, sin seleccionar modelo final o modificar reglas.
- #108 supera el gate instrumental y localiza la frontera temporal publish, no su causa interna ni la de las pérdidas históricas. Mejora pendiente.
- Andreotti, McSharry, Replay/FC y episodios tienen diseños identificados. Su implementación y validación siguen en S9/S10.
- S9 recibe comparación clásica/neural/Transformer y primeras integraciones, condicionadas a gates y recursos. S10 recibe refinamiento, controles, freeze y test posterior.
- Presupuesto acumulado: dos fits de duración y un cribado Dummy. La reutilización RF consume cero fits nuevos. No existe presupuesto nuevo por sprint.
- Jorge confirma ≈23 h agregadas para #102–#108, pide omitir el desglose individual y acepta 4 h estimadas para #109. Total mixto registrado ≈27 h. El cierre técnico está completo y quedan pendientes la integración y el cierre remoto.
- No se abre test, altera #85 o edita memoria para cerrar por calendario.

## Matriz de gates de cierre

Los gates científicos y de integridad pasan con evidencia de #109. El registro de esfuerzo declarado/estimado está aceptado por el operador. Las funcionalidades futuras de S9/S10 siguen separadas de los criterios de cierre técnico de Sprint 08.

| Gate | Evidencia | Estado | Bloqueante |
|---|---|---|---|
| G1 Alcance N/AFIB | Dictamen #102, mapping fijo | PASS | No |
| G2 Split | Hash y pertenencia originales, grupos disjuntos y 201/202 unidos | PASS | No |
| G3 Dataset | Bundle A/B y hashes verificados, sin reconstrucción | PASS | No |
| G4 Cobertura | Gates AFIB, 3/2 grupos y mínimo 2 ventanas | PASS | No bajo receta vigente |
| G5 Duración 10 s | Regla #103 y dos fits previos intactos | PASS | No |
| G6 Preparación/perfiles | Identidad #104 y dominios separados | PASS | No para referencias científicas |
| G7 Identidad/configuración | Config/preflight/resultados/artefactos identificados | PASS | No |
| G8 Dummy | Un fit de estrategia preregistrada y recarga correcta | PASS | No |
| G9 RF-G2 | Quince dimensiones MATCH y recibo REUSED | PASS | No |
| G10 Métricas reproducibles | Predicciones y métricas de validation contrastadas | PASS | No |
| G11 Presupuesto | Ledgers originales y #109, 2 duración + 1 cribado | PASS | No |
| G12 Test reservado | Allowlist/guarda, sin aperturas o métricas test | PASS | No |
| G13 #85 intacto | Modelo y snapshot de archivos protegidos sin cambios | PASS | No |
| G14 Privacidad | Archivos nuevos revisados, evidencia/modelos ignorados | PASS | No |
| G15 Cierre técnico | Referencias, evidencias, costes, desviaciones y resumen presentes | PASS | No |
| G16 Dedicación registrada | ≈23 h declaradas #102–#108 y 4 h estimadas #109 aceptadas por el operador. Total mixto ≈27 h | PASS para registro declarado/estimado | No |
| G17 Backlog S9/S10 | Pendientes y gates conservados | PASS | No |
| G18 Inventario memoria | FUTURE_MEMORY_UPDATE, sin edición académica | PASS | No |

La base científica permite comenzar trabajo S9 condicionado a sus gates particulares, como QRS/G1, smoke/recursos y compatibilidad de perfil. No acredita esos gates futuros, un modelo final o una integración completa. Un fallo posterior de cobertura/receta impediría ampliar arquitecturas y no autorizaría rescatar test.

## Definition of Done de #109 y conclusión

| Requisito | Estado | Evidencia o pendiente |
|---|---|---|
| Referencias iniciales y coste reproducibles o bloqueo explícito | PASS | Dummy ejecutado, RF válido reutilizado, métricas, costes y recibos |
| Configuración y artefactos locales con identidad | PASS | Preflight, configuración, modelo, métricas, predicciones y hashes |
| Cierre con enlaces, horas, presupuesto y desviaciones | PASS | Evidencias, cupos, desviación y registro aceptado: ≈23 h declaradas + 4 h estimadas, total mixto ≈27 h |
| Test intacto | PASS | Guardas y ausencia de aperturas/selección/métricas test |
| #85 intacto | PASS | Snapshot de archivos originales y modelo congelado sin cambios |
| No habilitar arquitecturas si cobertura/receta falla | PASS | Gates científicos satisfechos para receta vigente, condicionantes posteriores explícitos |
| Funcionalidades incompletas conservan tareas | PASS | Estado real por issue y backlog S9/S10 |

**Estado técnico: COMPLETE / READY_TO_MERGE.** Las referencias, las comprobaciones y la documentación de cierre están completas en el alcance de #109. El registro de esfuerzo está aceptado y conserva la distinción entre declaración y estimación. La integración del PR y el cierre remoto de #109 y del milestone aún deben verificarse. No se declaran realizados por preparar esta documentación.

Las consultas del repositorio privado y de los PR #118/#117/#116 mediante la conexión disponible de GitHub devuelven `404 NOT_FOUND`. El historial local muestra merge commits con dos padres, pero no acredita checks actuales ni estados remotos. No se efectuaron stage, commit, push, PR, merge o cierres remotos.

El cierre técnico se registra el 13 de octubre de 2026. El periodo nominal 5–11 y el inicio efectivo 7 permanecen sin cambios. No se presenta el sprint como cerrado el 11 o cerrado remotamente, ni RF-G2 como un buen detector AFIB. La continuación científica conserva sus gates, cupos y test reservado. La memoria y la documentación general de los sprints posteriores no se modifican en esta revisión.
