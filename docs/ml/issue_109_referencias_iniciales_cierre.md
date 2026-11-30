# Issue #109 — Referencias iniciales y cierre técnico de Sprint 08

**Fecha de revisión:** 13 de octubre de 2026. **Base:** `develop`, `93e82f05fd8e36d5761399901f56bbdbe15c16ac`, tras integrar #108 mediante PR #118.
**Rama:** `feat/issue-109-initial-baselines-sprint08-closeout`.
**Estado técnico:** `COMPLETE / READY_TO_MERGE`, revisado el 13/10/2026. El único Dummy está ejecutado y verificado y el RF se reutiliza sin nuevo fit. El registro de esfuerzo incluye ≈23 h declaradas para #102–#108 y 4 h estimadas para #109, aceptadas por el operador. La integración y el cierre remoto permanecen pendientes.

## 1. Alcance y autoridad

Se comprueba el recorrido inicial N/AFIB de MIT-BIH original, con MLII por nombre, mV, 360 Hz, ventanas completas y puras de 10 s, 3.600 muestras, rejilla anclada en 0 y stride L sin solapamiento. N identifica ritmo anotado normal, no un paciente sano. No se convierten desconocidos, transiciones o ritmos ajenos en N.

La receta científica conserva la identidad de [#104](issue_104_preparacion_perfiles_ecg.md), sin filtro adicional, normalización o remuestreo. El control visual y la señal ADC propia permanecen separados. G2 conserva su definición de [#103](issue_103_dataset_desarrollo_ritmos.md): `std`, `median`, `iqr`, `rms`, `robust_range`, `mean_abs_diff`, en ese orden y float64, sin RR/QRS, etiquetas o muestras exteriores como características.

Autoridad: configuraciones, código, artefactos y ledger actuales, seguidos de los entregables integrados [#102](issue_102_auditoria_alcance_ritmos.md), #103 y #104. [#95](issue_95_candidatos_entorno_ritmos.md) fija Dummy, recursos y cupos, y [#105](issue_105_metodos_publicados_comparacion_propia.md) reasigna el cupo opcional a Andreotti. No se realiza selección final, tuning, entrenamiento neuronal o reapertura de duración.

## 2. Gate de reutilización RF-G2

Se verificó la igualdad de los IDs y su orden. La validation nativa de 10 s coincide exactamente con la población común del estudio temporal, no solo en sus recuentos.

| Dimensión | RF histórico | Referencia requerida por #109 | Coincide |
|---|---|---|---|
| Dataset | MIT-BIH original, Fase A `345a1bc1730f6f1f847fae8e99fa1d51778b04358f295a49a608f7a84aed39cd` | Mismo bundle, sin reconstrucción | Sí |
| Split | `28459b8816b6fd50f7a2c4d0860001f6488f4273b93f7c99b9f814311807af6c` | Asignación v1 inmutable | Sí |
| Train | 4.165 ventanas, 3.883 N y 282 AFIB, 27 grupos/28 registros | Mismos IDs ordenados | Sí |
| Validation | 1.154 ventanas, 1.019 N y 135 AFIB, 8 grupos | Mismos IDs ordenados, comunes = nativos 10 s | Sí |
| Ventana y rejilla | 10 s/3.600 muestras, origen 0 | Sin cambiar duración o rejilla | Sí |
| Stride | L, sin solapamiento | L | Sí |
| Pureza | 100 %, completas y elegibles | Misma política y exclusiones | Sí |
| Preparación | Identidad MLII/mV/360 Hz de #104 | Sin filtro/escalado/remuestreo | Sí |
| Representación | G2 v1, float64 | G2 v1 | Sí |
| Feature order | std, median, iqr, rms, robust_range, mean_abs_diff | Mismo orden | Sí |
| Modelo | RandomForestClassifier | Referencia inicial existente | Sí |
| Hiperparámetros | 200 árboles, min_samples_leaf=5, max_features=sqrt, n_jobs=4 | Sin modificar | Sí |
| Seed | 42 | 42 | Sí |
| class_weight | balanced, solo train | Mismos 4.165 ejemplos | Sí |
| Versiones | Python 3.12.3, NumPy 2.4.4, scikit-learn 1.8.0, SciPy 1.17.1, joblib 1.5.3 | `.venv-ritmos`, mismas versiones científicas | Sí |

Pesos de train: N `0.5363121297965491`, AFIB `7.384751773049645`. Los grupos 201/202 siguen unidos, con registros y relojes separados.

```text
RF_G2_REUSE = VALID
REUSED_FROM = #103
NEW_RF_FIT = NO
RF_FIT_COST_109 = 0
```

Identidad original compuesta: experimento `rhythm_duration_comparison_v1`, candidato `rf_g2_10s`, preflight `34e755452f3fa44141ce20ce93efd27a2841b7c9ba952fc6627618b6ce5230f0`. El artefacto histórico no registró un campo execution_id ni commit/dirty específicos. Se declara `NOT_RECORDED`, sin inventar campos retroactivos.

| Referencia | SHA-256 |
|---|---|
| RF 10 s | `6938771616eb3f589b3abcb74875b9002181da85cda64f156772bcd29adc54bb` |
| Configuración canónica G2 | `4b7f23370891be7ddf07db8aa3fbe090b1251b87be25543b9d7c983db63f96ee` |
| Implementación G2 | `3fdb2228217ca89d95b6335f3ee6780b2666e93f09099a38712619cad2511aae` |
| Protocolo B canónico | `acb98efa7fb8d1582cf10d202e59393f618b9fe99419bf6f28f2868e63b1b2f3` |
| Resultado B canónico | `1097d9b28678e3cd49086886adacb38873fce1b26427ae661ec10d3df17ebf65` |

Se comprobaron 17/17 artefactos de Fase B. Sus métricas se contrastaron con las predicciones persistidas, sin nuevo fit ni predict RF. El modelo local no se copia ni se altera su fecha original.

### Cambio documental autorizado de #95

El hash histórico `ce788d032087b4ceb43ab65396a53e278a1b3a08d2c1759d5e2dd800c9e0eccb` difiere del actual `c03f248a2bb226fd53df7e27e72c752ae6fc7828cc571a89935a03fd8bfa2ebf`. El único cambio corresponde a la sección 9.3 añadida por #105, commit `a73b539`, para reasignar PatchTST a Andreotti. No cambia la receta RF o Dummy ni los resultados de #103.

No se llama al preflight o execute histórico de #103: exigirían su snapshot documental anterior y el execute intentaría los dos RF ya consumidos. #109 utiliza una verificación y un receipt propios, conservando las recetas distintas de hash: Fase A usa JSON indentado con newline, G2/configs/resultado B usan JSON canónico compacto excluyendo únicamente el campo de identidad correspondiente, y los hashes de archivos usan bytes originales.

## 3. Dummy heredado, no elegido después de observar resultados

[#95, tabla de candidatos y sección 11](issue_95_candidatos_entorno_ritmos.md) fija `DummyClassifier(strategy="most_frequent")`, una sola ejecución después de seleccionar duración y preparación, dentro del cribado. #104 aporta la preparación, no una estrategia Dummy distinta.

Se hereda seed 42 y se registra que most_frequent es determinista y no utiliza esa semilla para decidir la clase. Aprende únicamente desde las 4.165 etiquetas train, consume las mismas entradas G2 y evalúa las mismas 1.154 ventanas validation. No se cambia población, representación, estrategia o métrica a partir del resultado.

Antes del ajuste se debe persistir el preflight con UTC, HEAD, dirty y hashes de fuentes no versionadas, entorno, identidades y poblaciones, salidas y categoría. Un ledger exclusivo conserva el intento antes de llamar fit. Un fallo no se borra ni se reintenta automáticamente. Las comprobaciones unitarias con estimadores simulados no son fits científicos ni smoke de modelos.

## 4. Cobertura, exclusiones y límites

| Split 10 s | Filas incluidas colas | Completas | Elegibles N/AFIB | Excluidas | Motivos primarios disjuntos |
|---|---:|---:|---:|---:|---|
| Train | 5.068 | 5.040 | 4.165 | 903 | 618 mixed, 257 other, 28 incomplete |
| Validation | 1.448 | 1.440 | 1.154 | 294 | 127 mixed, 159 other, 8 incomplete |

Los flags secundarios se solapan y no se suman como exclusiones independientes. Se conservan desconocidos/transiciones/ajenos fuera de la clasificación pura. No hay pérdida técnica entre ventanas puras N/AFIB bajo esta receta. Esto no acredita calidad clínica.

AFIB train: 201/202=111, 210=169, 222=2. AFIB validation: 203=126, 217=9. El gate vigente de 3 grupos train/2 validation y al menos 2 ventanas por grupo pasa. El soporte de 222 es frágil y 126/135 ventanas AFIB de validation pertenecen a 203. No se compensan estas limitaciones moviendo sujetos o consultando test.

Cobertura del dataset, disponibilidad de predicciones y rendimiento son dimensiones distintas. El RF tiene predicciones válidas para las 1.154 ventanas y los 8 grupos, pero solo acierta 1 AFIB. El grupo 217 tiene cero detecciones AFIB, no cero predicciones válidas.

## 5. Resultados RF y coste histórico preservados

| Métrica validation | RF-G2 10 s reutilizado |
|---|---:|
| Macro-F1 | 0.463446817684753 |
| Balanced accuracy | 0.48162323265365464 |
| Precision N | 0.8790613718411552 |
| Recall N | 0.9558390578999019 |
| F1 N | 0.9158439116125999 |
| Support N | 1.019 |
| Precision AFIB | 0.021739130434782608 |
| Recall AFIB | 0.007407407407407408 |
| F1 AFIB | 0.011049723756906077 |
| Support AFIB | 135 |

Confusión `[[974,45],[134,1]]`, filas true y columnas predicted, orden N/AFIB. Macro-F1 es principal, balanced accuracy secundaria. RF es una referencia inicial con muy pobre sensibilidad AFIB, no detector final ni modelo promovido automáticamente.

Coste histórico del 8 de octubre: fit `0.2615089869941585` s, latencia completa mediana `23.75648799352348` ms, p95 lineal `24.264494332601316` ms, 100 ventanas y 10 warmups. Modelo 1.977.625 bytes y soporte común 27.014 bytes, total 2.004.639 bytes. RSS máximo numérico histórico no persistido. La guarda de 10 GiB no se presenta como medición de RSS.

La inferencia completa incluye preparación, G2 y predictor, excluyendo carga inicial, E/S de datasets y espera de adquisición. El coste incremental de fit RF en #109 es cero, distinto de su coste histórico. El coste de Dummy se registró con el mismo scope de inferencia completa y la política de IDs de coste ya fijada, sin repetir las mediciones RF. Los tiempos corresponden a fechas diferentes y no prueban un speedup controlado.

## 6. Reserva y preservación

```text
TEST_ACCESSED_FOR_MODEL_SELECTION = NO
TEST_METRICS_COMPUTED = NO
TEST_REMAINS_RESERVED = YES
HEARTBEAT_LINE_85_UNCHANGED = YES
```

Antes de cargar matrices se verifica una lista exacta de entradas de desarrollo. El recorrido científico no reconstruye RAW, no carga datos propios ni abre derivados de test. La única lectura de split incluye metadata de pertenencia necesaria para comprobar separación, sin señales o etiquetas científicas del test. No se ejecutan notebooks #85 ni se deserializa su modelo para inferencia.

El modelo congelado de latidos mantiene SHA-256 `42219934ea662d8987a499ff9dd84326c5a587f9f1085021cb31a173e5f3425e`. El snapshot inicial privado protege 292 archivos versionados y artefactos existentes de #85/Fases A y B. La comprobación posterior confirmó los 292 hashes intactos.

## 7. Entregables, cierre y horas

La ejecución científica se organiza mediante CLI/configuración. El notebook 11 es de lectura, sin fit en celdas. Modelos, métricas completas, ledger, preflight, predicciones y receipts permanecen en las carpetas ignoradas existentes. No se modifican requirements ni entornos.

El [cierre de Sprint 08](../sprint/cierreSprint08.md) consolida estados reales #102–#108, cupos por categoría, pendientes S9/S10, resumen de tutoría e inventario futuro de memoria. No se edita LaTeX, bibliografía, PDF u Overleaf.

El operador declaró y confirmó el 13/10/2026 **≈23 h agregadas para #102–#108**, sin desglose individual, y posteriormente aceptó registrar **4 h estimadas para #109**. El total registrado es **≈27 h**, suma de dedicación declarada y estimación aceptada, no un total íntegramente medido. No se reparte el agregado por issues ni se deduce dedicación de timestamps, ejecución de Codex o duración de tests. La petición posterior autoriza este registro mixto para el cierre documental, conservando explícitamente su procedencia y su incertidumbre.

## 8. Resultado ejecutado y verificaciones finales

La ejecución `EXECUTED` y su verificación posterior `TESTED` pertenecen a:

```text
execution_id = issue109_dummy_20261013T103409990110Z
scientific_identity_sha256 = 78fe8399dda2dbda2cabf24ab4a43f5217c2deca172a7a99e32a75fc41f86758
config_canonical_hash = 848688f51cc7f9645b3d6b67a739afb6dfa60264459b680a156f0bcda3a893be
config_file_sha256 = 3a0cbc647e8d0cc040ca87a5190ce473d69384590a5897ea1cc674ae6f5a20ed
source_sha256 = e254f3003a6a3b8468bac68cfe07fe2b89485604069d688392499b744649493f
preflight_utc = 2026-10-13T10:34:09.990129+00:00
git_HEAD = 93e82f05fd8e36d5761399901f56bbdbe15c16ac
git_dirty_at_preflight = true
Dummy_fit_attempts = 1
Dummy_fits_completed = 1
NEW_RF_FIT = NO
```

Dirty es el estado real de código/configuración/documentos nuevos sin commit. El preflight identifica los hashes de los archivos modificados/no versionados presentes al inicio. No se afirma que HEAD identifique por sí solo esa ejecución. Las fuentes científicas y configuraciones congeladas no cambiaron después del fit.

### Métricas y cobertura de predicción

| Métrica validation | Dummy | RF-G2 reutilizado |
|---|---:|---:|
| Macro-F1 | 0.468936953520479 | 0.463446817684753 |
| Balanced accuracy | 0.500000000000000 | 0.481623232653655 |
| Precision N | 0.883015597920277 | 0.879061371841155 |
| Recall N | 1.000000000000000 | 0.955839057899902 |
| F1 N | 0.937873907040957 | 0.915843911612600 |
| Precision AFIB | 0.000000000000000 | 0.021739130434783 |
| Recall AFIB | 0.000000000000000 | 0.007407407407407 |
| F1 AFIB | 0.000000000000000 | 0.011049723756906 |
| Support N | 1019 | 1019 |
| Support AFIB | 135 | 135 |
| Total evaluado | 1154 | 1154 |
| Grupos representados | 8 | 8 |
| Confusión | `[[1019, 0], [135, 0]]` | `[[974, 45], [134, 1]]` |

Filas true, columnas predicted, orden N/AFIB. Precision/F1 sin predicciones de una clase usa zero_division=0, heredado de #103. No hay fallos de predicción ni exclusiones adicionales: cobertura de evaluación 1154/1154. Todos los grupos reciben predicciones válidas. Dummy no detecta AFIB en 203 o 217. RF solo detecta una ventana de 203 y ninguna de 217.

| Grupo | N | AFIB | Confusión Dummy | Confusión RF histórico |
|---|---:|---:|---|---|
| mitdb_subject_108 | 179 | 0 | `[[179, 0], [0, 0]]` | `[[141, 38], [0, 0]]` |
| mitdb_subject_116 | 179 | 0 | `[[179, 0], [0, 0]]` | `[[179, 0], [0, 0]]` |
| mitdb_subject_118 | 179 | 0 | `[[179, 0], [0, 0]]` | `[[179, 0], [0, 0]]` |
| mitdb_subject_203 | 0 | 126 | `[[0, 0], [126, 0]]` | `[[0, 0], [125, 1]]` |
| mitdb_subject_209 | 161 | 0 | `[[161, 0], [0, 0]]` | `[[160, 1], [0, 0]]` |
| mitdb_subject_212 | 179 | 0 | `[[179, 0], [0, 0]]` | `[[173, 6], [0, 0]]` |
| mitdb_subject_217 | 0 | 9 | `[[0, 0], [9, 0]]` | `[[0, 0], [9, 0]]` |
| mitdb_subject_233 | 142 | 0 | `[[142, 0], [0, 0]]` | `[[142, 0], [0, 0]]` |

Las balanced accuracies por grupo monoclase permanecen null. No se promedian convirtiendo ausencia de clase en cero.

Dummy supera ligeramente a RF en macro-F1 y balanced accuracy, pero predice siempre N. Ninguno aporta aquí sensibilidad AFIB adecuada. Esta evidencia verifica referencias iniciales, sin elegir modelo final, mejorar artificialmente RF o cambiar receta/soporte. No constituye validación clínica.

### Coste incremental y memoria

| Concepto | Dummy ejecutado | RF histórico reutilizado |
|---|---:|---:|
| Nuevos fits en #109 | 1 cribado | 0 |
| Fit, s | 0.001535683986731 | 0.261508986994158 |
| Mediana completa, ms | 0.849942996865138 | 23.756487993523479 |
| p95 completo lineal, ms | 0.923551287269220 | 24.264494332601316 |
| Modelo, bytes | 583 | 1977625 |
| Modelo y soporte común, bytes | 27597 | 2004639 |

Dummy predict sobre las 1154 filas ya preparadas: `0.000342873041518` s. Ese tiempo batch no se confunde con latencia completa batch1. La medida completa usa los 100 IDs preseleccionados de #103 y diez warmups, sin E/S de datasets/modelo ni espera de adquisición. Las comprobaciones internas de preparación/G2 sí entran en el reloj.

RSS máximo observado del proceso: **264904704 bytes**. Incluye verificación y carga de evidencia RF, no exclusivamente el fit Dummy. La guarda de 10 GiB se conserva. El RSS histórico RF no consta y no se reconstruye a partir de esta cifra. No se ejecutó CUDA ni se mezclaron `.venv` y `.venv-ritmos`.

### Artefactos y reproducción sin otro fit

[Configuración congelada](../../ml/configs/rhythm_v1/referencias_iniciales_v1.json), [manifiesto de ejecución](../../ml/data/manifests/rhythm_initial_baselines_v1.json), [runner](../../ml/src/rhythm/initial_baselines.py), [tests](../../ml/tests/test_initial_baselines.py) y [notebook 11](../../ml/notebooks/11_referencias_iniciales_ritmos.ipynb).

El manifiesto público y `ml/reports/rhythm_v1/issue109_initial_baselines_v1/initial_baselines_result.json` local son byte a byte iguales. Identifican ocho artefactos del nuevo run por hashes, incluidas predicciones, métricas, ledger, preflight, config snapshot, receipt RF, latencias y modelo. El receipt enlaza el RF original y no copia su binario.

| Artefacto | SHA-256 |
|---|---|
| Modelo Dummy | `039dd1c89769be61205fa86f8f413921984282b1797d2231ea7fb331dcb7039a` |
| Métricas Dummy | `4d52732bb92482f83c379d39f89d433187de9ebf3071a96f4bd7c58b0f8e038b` |
| Predicciones validation | `c9737a12cb33fee8197225a925d3eedaee3b4a92677b40552109784d346f461d` |
| Preflight | `534bb9566dcaaa6596ecf0563e44b0ee95a96200be67095b1f28e435c61178bf` |
| Ledger | `97faf44163000f2535ea43ef65328d97cd8f7a851bc22ebbc8bfb869ea7648a5` |

Comandos ejecutados desde la raíz, sin instalar dependencias:

```bash
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_initial_baselines.py'
.venv-ritmos/bin/python -B ml/src/rhythm/initial_baselines.py --verify-only
# EJECUTADO UNA VEZ: no repetir para reproducir resultados.
.venv-ritmos/bin/python -B ml/src/rhythm/initial_baselines.py --execute-once
# Reproducción posterior sin fit:
.venv-ritmos/bin/python -B ml/src/rhythm/initial_baselines.py --verify-only
```

26 tests de software correctos con fixtures/estimadores simulados. No realizan fits científicos, smoke de modelos o acceso al test reservado. La CLI de lectura valida métricas desde CSV, costes desde latencias, tamaños, hashes, preflight/ledger y recarga Dummy con predicciones idénticas. Un resultado existente impide repetir el ajuste. Si hay fallo técnico, el ledger y los archivos se conservan, sin reintento automático.

Las aperturas del run se limitan a 55 nombres únicos autorizados de metadata/derivados de desarrollo, sin RAW, datos propios ni contenido científico del test. Se conserva exclusivamente la metadata de pertenencia del split ya pública. No se cambió ninguna regla después de observar métricas.

### Presupuesto y cierre

Consumo total antes del freeze: 2 fits históricos de duración + 1 Dummy de cribado. Categorías restantes: duración/preparación/stride 4/6, cribado 8/9, refinamiento 6/6, seeds 4/4, sujetos 10/10, RR ideal 1/1. No son cupos fungibles ni una obligación de agotarlos. Smoke, QRS y refits postfreeze permanecen con consumo nuevo cero.

El cierre técnico y el resumen para tutoría están en cierreSprint08.md. Los gates científicos/de integridad pasan para estas referencias y el registro de esfuerzo solicitado está completo, distinguiendo declaración y estimación. La continuación S9 exige preregistros y gates de cada candidato, QRS/G1 o integración, sin promociones automáticas por este resultado. La entrega está `COMPLETE / READY_TO_MERGE` en su alcance técnico y documental. Su integración, checks y cierre remoto deben verificarse por separado. No se ha realizado commit, push, PR o cambio remoto.

## 9. Revisión final de entrega

Las 26 pruebas de software pasan sin fallos o advertencias. Se verificaron UTF-8, AST de Python, JSON, enlaces locales y bloques Markdown. El notebook 11 es de lectura y no contiene fit. Su archivo final valida con nbformat, tiene nueve celdas, cero outputs y cero execution_count no nulos. La validación de esta revisión no ejecutó sus celdas ni ningún fit. El único Dummy científico sigue siendo el registrado en el ledger y no se repitió su ejecución. No se repitieron suites ajenas a los componentes modificados.

### Saneamiento del notebook y checkpoint histórico

Al comenzar esta revisión el notebook contenía cuatro execution_count no nulos y cuatro outputs. Se vaciaron exclusivamente outputs y contadores de ejecución, conservando fuentes Markdown, código, orden, IDs y metadata estructural. No había metadata de ejecución en las celdas que retirar.

| Archivo o checkpoint | SHA-256 |
|---|---|
| Notebook recibido, con outputs | `748d1470efdf5fde614c8270121719a8cc2b0e6c889e53a9f0323252e37ccfa3` |
| Notebook final, sin outputs | `f6eb820da47391420e1f59d81d58458f8c2b30a8debcb91728c59d26a8a05a79` |
| Checkpoint anterior al fit, conservado en preflight | `80088169adba972f189c2fd4ea8e4c108756bc88ea1f35746f4102f5fc80b7c2` |

El hash final no coincide con el histórico: no se afirma una recuperación byte a byte del checkpoint anterior al fit. La comparación semántica antes/después del saneamiento acredita que solo cambiaron los campos de ejecución y outputs. El preflight conserva correctamente su checkpoint original, sin sustituirlo por el hash final. La modificación posterior del notebook de lectura no cambia la ejecución científica: configuración, runner, preflight, ledger, resultados y modelos mantienen sus identidades congeladas.

Los siete entregables nuevos son este informe, cierreSprint08.md, runner, tests, configuración, manifiesto pequeño y notebook 11. Permanecen sin stage. Git no tiene cambios en archivos previamente tracked y su diff/stat habitual está vacío porque todos los nuevos son untracked. Se revisaron mediante diff no-index individual y `git diff --check`, sin errores de whitespace. No existen untracked inesperados.

Los nueve archivos generados privados de #109 (modelo, siete reportes identificados y resultado local) están ignorados y no tracked. Los ocho hashes del manifiesto coinciden, resultado público/local es byte idéntico y código/configuración conservan su identidad anterior al fit. Los 292 archivos originales protegidos mantienen sus hashes, incluido el modelo #85 y los 42/17 artefactos A/B. No se versionan ECG privado, arrays, modelos, credenciales o rutas personales.

No se realizaron stage, commit, push, PR, merge, cierre remoto ni edición académica. La única mutación Git previa fue crear la rama local autorizada de #109 desde la base integrada. Registro de esfuerzo: ≈23 h #102–#108 por declaración del operador y 4 h estimadas #109 aceptadas por él, total mixto ≈27 h. No se presenta la estimación como medición real. Esfuerzo de ingeniería no se deduce del tiempo de fit o de Codex.

La consulta autenticada disponible del repositorio privado y los PR #118/#117/#116 devuelve `404 NOT_FOUND`. No hay credenciales Git locales disponibles para la integración alternativa. El historial local conserva merge commits con dos padres como convención de esos PR, pero no permite acreditar checks actuales, estados remotos de issues o milestone. No se declara #109 ni Sprint 08 `CLOSED`.
