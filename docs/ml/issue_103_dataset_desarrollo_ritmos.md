# Issue #103 — Dataset de desarrollo de ritmos: construcción y cobertura

**Estado actual: Fase B completada, pendiente de revisión humana para el cierre de #103.** La regla predeclarada selecciona 10 s. Ambos RF tienen sensibilidad AFIB muy baja y esta decisión no acredita un predictor adecuado. **RF duración consumidos = 2/2.** Resultados y validación final en los apartados R–Y.

Los apartados A–P conservan el checkpoint histórico de Fase A. Sus referencias a gates pendientes y a cero ajustes describen ese momento, no el estado de la continuación. La Fase B se documenta separadamente a partir del apartado Q, sin modificar la configuración, el manifiesto ni los resultados históricos.

**Fase A completa — esperando cierre de alcance #102.** No se declara #103 terminada ni se ejecuta RF. La evidencia actual permite revisar el alcance antes de ajustar modelos.

## A. Estado Git inicial

La ejecución parte de `develop` limpio en `19a67aa`, merge del PR #110. Incluye la revisión `0f24c4d` de #102: T/VT descartados para el protocolo principal y B como única candidata condicionada. Se creó `feature/issue-103-dataset-desarrollo-ritmos`. Las referencias locales `develop` y `origin/develop` coincidían. `git fetch --all --prune` no pudo autenticarse, por lo que no se afirma una consulta remota actualizada. No se han realizado commit, push, PR, merge ni cambios remotos.

## B. Fuentes revisadas

La revisión siguió el orden del prompt de #103: planificación, adenda, #92, #95, #102, #94, búsqueda de #104, manifiesto, pertenencia del split, código anterior y tests. No existe todavía un artefacto de #104. No se consumen las tablas de soporte histórico incluidas en el split ni los informes globales de #86.

- `docs/architecture/decisiones_post_tutoria_2026-10-06.md`
- `docs/architecture/issue_94_contrato_senal_procesamiento_inferencia.md`
- `docs/ml/issue_102_auditoria_alcance_ritmos.md`
- `docs/ml/issue_92_protocolo_ritmos_ecg.md`
- `docs/ml/issue_95_candidatos_entorno_ritmos.md`
- `docs/sprint/planSprint08_post_tutoria.md`
- `ml/configs/rhythm_v1/criterios_predeclarados_v1.json`
- `ml/data/manifests/mitbih_original.json`
- `ml/data/splits/mitbih_original/rhythm_protocol_v1.json`
- `ml/src/data/audit_mitbih_original.py`
- `ml/src/data/audit_rhythm_development.py`
- `ml/src/data/prepare_rhythm_protocol.py`
- `ml/tests/test_audit_rhythm_development.py`
- `ml/tests/test_rhythm_protocol.py`
- `.gitignore`

## C. Decisiones previas

El mapping principal conserva `(N`→0 y `(AFIB`→1, positiva AFIB. B no entra en el mapping ni en el índice principal. T/VT no se reabren. Se conserva exactamente la pertenencia v1: 28 registros/27 grupos en train y 8 registros/8 grupos en validation. 201/202 comparten grupo, pero mantienen relojes y señales separados.

Las rejillas nativas parten de muestra 0, con L=S=1800/3600/10800 muestras para 5/10/30 s. Pureza 100 %. 30 s es secundario y no hay solapamiento L/2. La referencia documental inicial es MLII/mV/360 Hz, sin filtrado, remuestreo ni normalización. `preparation_ref=null` deja pendiente su identificación mínima de receta con #104. Esto no contradice la semántica ya fijada en #92/#95 ni exige cerrar toda #104.

El cierre documental del alcance #102 es el primer gate de RF. También falta fijar la especificación exacta G2 antes de cualquier ajuste. Se han consumido **0 de los 2 ajustes de duración** reservados.

## D. Artefactos e identidad

Identidad científica SHA-256: `345a1bc1730f6f1f847fae8e99fa1d51778b04358f295a49a608f7a84aed39cd`. La identidad incluye entorno, fuentes protegidas, código y hashes de todos los artefactos. No incorpora fecha volátil ni rutas personales. El manifiesto no puede incluir su propio hash sin circularidad: `scientific_identity_sha256` se calcula sobre su contenido antes de añadir ese campo.

| Ruta | Estado | Función |
|---|---|---|
| `ml/src/data/build_rhythm_development.py` | Nuevo, para versionar | Lógica reusable, guarda RAW, construcción y cobertura |
| `ml/configs/rhythm_v1/construccion_desarrollo_v1.json` | Nuevo, para versionar | Política Fase A y hashes de fuentes protegidas |
| `ml/notebooks/09_construccion_dataset_desarrollo_ritmos.ipynb` | Nuevo, para versionar | Ejecución explicada en español, sin ajustes de modelos |
| `ml/tests/test_build_rhythm_development.py` | Nuevo, para versionar | 40 pruebas sintéticas |
| `ml/data/manifests/rhythm_development_build_v1.json` | Nuevo, para versionar | Evidencia seleccionada y todos los hashes del bundle |
| `docs/ml/issue_103_cobertura_desarrollo.csv` | Nuevo, para versionar | 315 filas: duración/split/grupo/clase, incluidos ceros |
| `docs/ml/issue_103_dataset_desarrollo_ritmos.md` | Nuevo, para versionar | Este informe |
| `ml/data/processed/rhythm_v1/development_build_v1/` | Local, ignorado | Bundle reproducible de 215 MiB |

El bundle contiene 36 señales `signals/<record_id>.npy` float64 little-endian y seis índices/informes: `intervals.jsonl`, `windows.jsonl`, `main_index.jsonl`, `common_validation.jsonl`, `coverage_by_group.csv` y `coverage.json`. Son **42 artefactos**, identificados individualmente por SHA-256 en el manifiesto. Los arrays no usan pickle. `main_index.jsonl` incluye solo N/AFIB a 5/10 s. Las ventanas secundarias de 30 s quedan en `windows.jsonl`, identificadas como `secondary_coverage`.

Los manifiestos e índices seleccionados no contienen muestras de ECG. La señal física se materializa una sola vez por registro: cada ventana se reconstruye por `[start_sample:end_sample]`, sin concatenar fuentes ni duplicar arrays de ventanas. Los hashes de config y código figuran en `provenance`.

## E. Construcción

La asignación se valida antes de cualquier lectura RAW. Una segunda guarda mediante audit hook restringe todas las aperturas del árbol RAW a los 36 registros autorizados y a RECORDS/SHA256SUMS, rechazando test, otros IDs, symlinks y escrituras. Los .hea/.atr/.dat de desarrollo se contrastan con la referencia oficial fijada antes de usarlos. Se registran los nombres realmente abiertos. No se ejecutan los auditores globales ni se regenera el split.

WFDB selecciona el índice correspondiente al nombre MLII. Se conservan ganancia, baseline e índice RAW, y se usa DAC de WFDB para `(digital-baseline)/gain`. La máscara digital -2048 de formato 212 conserva las ausencias, que quedan como NaN físico y generan rechazo técnico. No se trata ADC como mV.

Los intervalos se reconstruyen con el parser RHYTHM (+/aux_note) ya auditado. Se eliminan NUL terminales, se fusionan repeticiones, se conserva el desconocido inicial y se extiende el último estado hasta EOF. Todos los ritmos ajenos permanecen en intervalos y en las intersecciones de ventanas, sin convertirlos en N.

La validez técnica se separa de la etiqueta: una ventana desconocida o ajena puede ser técnicamente válida y quedar fuera del problema. Se rechazan ausencias, no finitos, constantes exactas, incoherencia de longitud/índices/tiempo, canal/unidades/frecuencia incompatibles, gaps conocidos y colas incompletas. No se usa SNR, baja varianza, umbrales de amplitud ni anotaciones de calidad como umbrales clínicos.

La señal original MIT-BIH tiene reloj de índices uniforme definido por el header. No se dispone de tiempos originales por muestra para inferir pérdidas del dispositivo de adquisición histórico. Las ausencias digitales y gaps explícitamente conocidos se conservan sin interpolación.

Cada fila conserva origen, split/grupo, reloj, intervalo nominal y observado, intersecciones RHYTHM, pureza, clase si aplica, `technical_quality`, todos los flags y un motivo primario con precedencia fija. Los códigos técnicos principales reutilizan #94: incompatibilidad → datos inválidos → gap → insuficiencia. Los flags de etiqueta se aplican después y no convierten ausencia de ground truth en datos inválidos.

Los gaps son abiertos entre extremos. Se rechaza si `left_sample < observed_end_sample` y `right_sample > start_sample`. El gap que termina exactamente en el inicio queda fuera de la ventana posterior, sin contexto previo en esta referencia. Una pérdida que cruza una frontera puede invalidar ambas ventanas adyacentes.

## F. Cobertura efectiva

La tabla completa por duración/split/grupo/clase está en [issue_103_cobertura_desarrollo.csv](issue_103_cobertura_desarrollo.csv), incluidos grupos con cero aportación. Aquí se resume N/AFIB.

**Denominadores:** las candidatas son todas las ventanas completas de la rejilla. Se repiten para cada clase y no se suman entre etiquetas. `pure` es el subconjunto puro de esa clase, `valid_pure` añade calidad técnica y `eligible` añade pertenencia al mapping principal. Los conteos globales de flags se repiten por clase y pueden coincidir. Las pérdidas específicas de una etiqueta están en `label_impure_candidates`, `pure_quality_losses` y `label_related_exclusions`. Las colas no son candidatas completas.

| Duración | Split | Clase | Candidatas | Puras | Válidas puras | Elegibles | No puras de clase* | Pérdida técnica de puras | Grupos | Tiempo representado (s) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 5 | train | N | 10108 | 8042 | 8042 | 8042 | 2066 | 0 | 26 | 40210 |
| 5 | train | AFIB | 10108 | 584 | 584 | 584 | 9524 | 0 | 3 | 2920 |
| 5 | validation | N | 2888 | 2079 | 2079 | 2079 | 809 | 0 | 6 | 10395 |
| 5 | validation | AFIB | 2888 | 303 | 303 | 303 | 2585 | 0 | 2 | 1515 |
| 10 | train | N | 5040 | 3883 | 3883 | 3883 | 1157 | 0 | 26 | 38830 |
| 10 | train | AFIB | 5040 | 282 | 282 | 282 | 4758 | 0 | 3 | 2820 |
| 10 | validation | N | 1440 | 1019 | 1019 | 1019 | 421 | 0 | 6 | 10190 |
| 10 | validation | AFIB | 1440 | 135 | 135 | 135 | 1305 | 0 | 2 | 1350 |
| 30 | train | N | 1680 | 1189 | 1189 | 1189 | 491 | 0 | 26 | 35670 |
| 30 | train | AFIB | 1680 | 85 | 85 | 85 | 1595 | 0 | 2 | 2550 |
| 30 | validation | N | 480 | 321 | 321 | 321 | 159 | 0 | 6 | 9630 |
| 30 | validation | AFIB | 480 | 32 | 32 | 32 | 448 | 0 | 2 | 960 |

*Candidatas menos puras de esa clase: incluye la otra clase objetivo, ritmos ajenos, desconocido y mezclas. No es un conteo de pérdidas técnicas ni de fallos del modelo.

Cada rejilla produce 36 colas incompletas (28 train, 8 validation). En total se conservan **21.744 filas**, incluidas 108 colas/eventos, y **16.327 entradas principales** a 5/10 s. No hay pérdidas técnicas entre las ventanas puras de N/AFIB/B. Esto expresa validez técnica bajo la política inicial, sin equivaler a ECG clínicamente limpio.

### Gate AFIB

| Split | Grupo | Elegibles 5 s | Elegibles 10 s | Mínimo por duración | Resultado |
|---|---|---:|---:|---:|---|
| train | mitdb_subject_201_202 | 230 | 111 | 2 | Cumple |
| train | mitdb_subject_210 | 346 | 169 | 2 | Cumple |
| train | mitdb_subject_222 | 8 | 2 | 2 | Cumple |
| validation | mitdb_subject_203 | 274 | 126 | 2 | Cumple |
| validation | mitdb_subject_217 | 29 | 9 | 2 | Cumple |

Se conservan los tres grupos AFIB de train y los dos de validation. El grupo 222 conserva exactamente dos ventanas de 10 s: no hay margen para afirmar que una preparación futura mantendrá este soporte. Hay que volver a comprobarlo si cambia explícitamente la receta, sin mover grupos ni consultar test.

## G. Evidencia para #102: B

| Split | Grupo | Candidatas que intersectan B | Puras B 5 s | Válidas B 5 s | Mixtas con B | Pérdida técnica de puras |
|---|---|---:|---:|---:|---:|---:|
| train | mitdb_subject_106 | 102 | 69 | 69 | 33 | 0 |
| train | mitdb_subject_119 | 87 | 15 | 15 | 72 | 0 |
| train | mitdb_subject_200 | 226 | 105 | 105 | 121 | 0 |
| train | mitdb_subject_207 | 36 | 28 | 28 | 8 | 0 |
| train | mitdb_subject_210 | 9 | 1 | 1 | 8 | 0 |
| train | mitdb_subject_223 | 58 | 46 | 46 | 12 | 0 |
| train | mitdb_subject_228 | 89 | 50 | 50 | 39 | 0 |
| validation | mitdb_subject_217 | 18 | 1 | 1 | 17 | 0 |
| validation | mitdb_subject_233 | 46 | 1 | 1 | 45 | 0 |

B conserva **314 ventanas potenciales de 5 s en siete grupos train** y **dos ventanas en dos grupos validation**, una en 217 y otra en 233. Cumple la condición necesaria de dos grupos con alguna ventana válida por split. No se introduce para B el mínimo de dos ventanas por grupo, que pertenece solo a AFIB. Tampoco se interpreta esta condición necesaria como aceptación automática.

La rejilla real deja fuera 293 candidatas mixtas con B en train y 62 en validation. No hay pérdidas técnicas de ventanas puras. El tiempo anotado B en validation es 149,413889 s, pero la cobertura pura alineada representa solo 10 s. Estos segundos no equivalen a sujetos ni a 149 s evaluables con pureza 100 %. A 10 s B no conserva ventanas puras en validation.

**Conclusión para revisión de #102:** B mantiene evidencia de una candidatura limitada a 5 s, con validation muy escasa. No permite incorporar B a la comparación común vigente, que exige bloques puros de 10 s. Mantener N/AFIB como comparación 5/10 es la opción compatible con la construcción actual. Si se aprueba B, hace falta una revisión explícita de alcance, mapping y compatibilidad temporal antes de entrenar. Esta recomendación no sustituye el dictamen humano/documental de #102. T/VT siguen descartados y test permanece intacto.

## H. Población común 5/10

Validation conserva **1.154 pares**: **1.019 N** y **135 AFIB**, en ocho grupos. En cada t=10,20,… s se empareja `[t−5,t)` con `[t−10,t)`, con igual etiqueta e instante. La selección exige pureza del bloque completo de 10 s y validez técnica de ambas ventanas, sin observar predicciones.

| Grupo validation | Pares N | Pares AFIB |
|---|---:|---:|
| mitdb_subject_108 | 179 | 0 |
| mitdb_subject_116 | 179 | 0 |
| mitdb_subject_118 | 179 | 0 |
| mitdb_subject_203 | 0 | 126 |
| mitdb_subject_209 | 161 | 0 |
| mitdb_subject_212 | 179 | 0 |
| mitdb_subject_217 | 0 | 9 |
| mitdb_subject_233 | 142 | 0 |

La unión de contextos de 10 s representa 11.540 s y la de vistas de 5 s, 5.770 s. No se suman como tiempos independientes. Los entrenamientos nativos futuros tienen distintas poblaciones a 5/10 s: la comparación de instantes comunes no aísla causalmente la duración como única variable.

## I. RF-G2

**No ejecutado. Ajustes consumidos de duración: 0/2.** #102 no tiene todavía alcance final documentado después de esta evidencia. Tampoco existe artefacto mínimo de preparación de #104, aunque la semántica sin filtrado es inequívoca en #92/#95. Se conserva `preparation_ref=null`.

G2 enumera desviación, mediana, IQR, RMS, rango robusto y media de abs(diff), pero no fija ddof, método de cuantiles ni percentiles del rango robusto. No se han elegido silenciosamente ni implementado fórmulas nuevas. Esa definición operacional deberá justificarse y congelarse con hash antes de autorizar el RF. No se usan resultados para decidirla.

## J. Decisión temporal

**Bloqueada por el gate de alcance #102.** No se elige 5 ni 10 s a partir de su cobertura. Tras cerrar los gates, se aplicará el criterio predeclarado de #92/#95: macro-F1, tolerancia 0,005, balanced accuracy, latencia mediana completa, tamaño e ID como desempates. No hay métricas de modelo ni ranking en esta fase.

## K. Cobertura secundaria 30 s

30 s conserva N/AFIB = 1.189/85 ventanas train y 321/32 validation. AFIB queda en dos grupos train y dos validation: 222 deja de aportar. No se intenta rescatarlo ni promover 30 s. Es evidencia secundaria, fuera de `main_index.jsonl`, sin RF ni decisión principal.

## L. Tests y validaciones

- **40 tests nuevos y 31 existentes pertinentes: 71/71 correctos.** Los nuevos son sintéticos e incluyen DAC WFDB, rechazo previo de test, symlinks/escrituras RAW, grupos, relojes, intervalos, pureza, colas, gaps y pares comunes. Los existentes se ejecutaron también bajo guarda RAW: solo abrieron metadata autorizada 203.hea/203.atr.
- Dos construcciones independientes producen **42 hashes idénticos y manifiestos byte a byte idénticos**.
- Los conteos puros se contrastaron con `grid_count` sobre los intervalos reconstruidos actuales, sin consumir soporte histórico.
- Se comprobaron 21.744 IDs únicos, pertenencia heredada, límites por registro, pureza de 16.327 entradas principales y concordancia de 1.154 pares.
- La guarda registra **110 archivos RAW permitidos**: 36×(.hea/.atr/.dat) más RECORDS y SHA256SUMS. **Cero aperturas de archivos de test o excluidos**. Leer la lista de hashes oficial como identidad no implica abrir ni calcular hashes analíticos de archivos test.
- Los **151 archivos versionados anteriores** coinciden con el snapshot inicial. #85, #92, #102, manifiesto y split permanecen intactos.
- El bundle está ignorado por `.gitignore`, sin cambiar este archivo. No hay ECG pesado, credenciales ni rutas personales en los entregables nuevos.
- AST Python, JSON y estructura notebook validados.
- Notebook ejecutado de forma no interactiva: **5 celdas de código correctas**, con `.venv-ritmos`, sin RF y con la misma identidad científica. El sandbox no permite sockets locales de Jupyter. La ejecución fuera de esa restricción utilizó directorios de runtime/IPython en `/tmp`, sin alterar el notebook versionable ni instalar dependencias. La copia ejecutada con outputs queda únicamente en `/tmp`.
- `git diff --check` correcto. Los archivos nuevos también se revisan aparte, dado que `git diff` no los incluye sin staging.

Comandos de reproducción (sin instalación):

```bash
.venv-ritmos/bin/python -B ml/src/data/build_rhythm_development.py
.venv-ritmos/bin/python -B ml/src/data/build_rhythm_development.py --output-dir /tmp/issue103_reproduction_v1
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p "test_build_rhythm_development.py"
git diff --check
git status --short
```

Las dos salidas usan el mismo esquema relativo de artefactos. La salida alternativa no altera la identidad científica. El código admite únicamente su carpeta ignorada específica dentro del repositorio, o una salida externa.

## M. Definition of Done literal de #103

| Criterio | Estado | Evidencia | Bloqueo si existe |
|---|---|---|---|
| Notebook explicado en español | Cumplido | 09_construccion_dataset_desarrollo_ritmos.ipynb | — |
| Construcción reproducible | Cumplido | 42 hashes y manifiesto idénticos en dos ejecuciones | — |
| Datos locales identificados | Cumplido | build_manifest.json, arrays .npy e índices | — |
| Tests de grupos, etiquetas, límites, reloj y exclusiones correctos | Cumplido | 40 tests específicos y 31 relacionados | — |
| Cobertura efectiva por sujeto/grupo y clase | Cumplido | CSV por grupo y coverage.json | — |
| Decisión 5/10 justificada o bloqueo explícito | Bloqueo documentado | Apartados I/J, cero ajustes | Alcance final #102 antes de RF |
| Intervalos conservados | Cumplido | intervals.jsonl e intersecciones de ventanas | — |
| Exclusiones conservadas | Cumplido | windows.jsonl y flags reproducibles | — |
| Registros/relojes no concatenados | Cumplido | clock_id y tests 201/202/colas | — |
| Test intacto | Cumplido | Guarda y lista de aperturas RAW | — |
| Dataset principal coherente con #102 | Cumplido para mínimo v1 | Solo N/AFIB, B fuera del mapping | Ampliación no aprobada ni aplicada |
| Si falta soporte, no se amplía entrenamiento ni se mueven sujetos | Cumplido | Split intacto, gates por grupo | — |
| Dos RF-G2 como máximo y solo tras gates | Cumplido como restricción | 0 ajustes, ninguna ruta fit en Fase A | RF pendiente hasta gates |
| 30 s secundario sin ranking | Cumplido | purpose=secondary_coverage, fuera del índice principal | — |
| No se ejecuta L/2 sin receta/cupo | Cumplido | L=S, origen0, config y tests | — |

Esta lista valida Fase A y registra el bloqueo permitido por la DoD. No equivale a declarar toda #103 completada ni habilita entrenamiento.

## N. Estado de #102 tras la evidencia

La construcción aporta cobertura real N/AFIB, gates AFIB, pérdidas por pureza y calidad, y B por grupo en rejilla origen0. #102 puede emitir ahora un dictamen documentado sobre su alcance, con las limitaciones de B a 5 s y su ausencia a 10 s en validation. No se cambia su documento, mapping ni estado remoto. El dictamen final sigue pendiente.

## O. Archivos cambiados

Se añaden exactamente los siete archivos para versionar de la tabla D. No se modifican archivos existentes, memoria académica, código de adquisición, frontend, backend, firmware, tests históricos, datos propios ni artefactos de #85. Las salidas locales ignoradas pertenecen exclusivamente a #103.

## P. Gate de fase y siguiente paso

**Fase A completa — esperando cierre de alcance #102.**

El siguiente gate real es revisar esta evidencia y documentar el alcance final de #102. Después podrán comprobarse la identificación mínima de preparación y la especificación exacta G2 antes de autorizar los dos ajustes RF.

## Q. Fase B: predeclaración antes del primer fit

La continuación parte de `develop` limpio en `bc7c2b9`, con #102 y #104 integradas, en la nueva rama `feature/issue-103-fase-b-rf-g2-duration`. El alcance final es N/AFIB, con AFIB positiva. Se consume el bundle identificado de Fase A, sin reconstruirlo sobre documentos posteriores ni alterar su `preparation_ref=null`.

La configuración propia [comparacion_duracion_v1.json](../../ml/configs/rhythm_v1/comparacion_duracion_v1.json) enlaza Fase A, cierre #102, preparación identidad #104, G2, RF, población común y regla de selección. Antes de entrenar se verifica y conserva un preflight con hashes y entorno. Las dos únicas configuraciones autorizadas son RF-G2 5 s y RF-G2 10 s. No hay Dummy, 30 s, L/2 ni otras familias en esta ejecución.

### G2 congelado

La búsqueda de una definición operacional previa en documentación, configuraciones, código, tests y fuentes de notebooks no encontró una especificación exacta. Se fija v1 antes de observar resultados, en [g2_features_v1.json](../../ml/configs/rhythm_v1/g2_features_v1.json), mediante [g2_features.py](../../ml/src/rhythm/g2_features.py). Orden: `std`, `median`, `iqr`, `rms`, `robust_range`, `mean_abs_diff`. Cálculo float64, todas las salidas en mV, sin escalado, normalización, RR, QRS, etiquetas ni muestras exteriores.

| Característica | Fórmula fijada |
|---|---|
| std | `np.std(x, ddof=0)` |
| median | `np.median(x)` |
| iqr | `quantile(x,0.75,method="linear") - quantile(x,0.25,method="linear")` |
| rms | `sqrt(mean(x**2))` |
| robust_range | `quantile(x,0.95,method="linear") - quantile(x,0.05,method="linear")` |
| mean_abs_diff | `mean(abs(diff(x)))` |

Se rechazan entradas no finitas, longitud menor de dos muestras y desbordamientos sin reparar ni reescalar datos.

Referencia G2: `g2_simple_ecg_v1/1.0.0/sha256:4b7f23370891be7ddf07db8aa3fbe090b1251b87be25543b9d7c983db63f96ee`.

### RF, población y coste fijados

Se mantiene exactamente #95 §9.1: 200 árboles, `min_samples_leaf=5`, `max_features="sqrt"`, `class_weight="balanced"` exclusivamente desde train, seed 42 y cuatro hilos. Train nativo: 8.626 ventanas a 5 s y 4.165 a 10 s. Validation común: 1.154 pares fijos, 1.019 N y 135 AFIB, ocho grupos, sin selección por predicciones.

El coste sigue #95 §10: batch 1, `perf_counter`, diez calentamientos, mediana y p95. Se concreta antes del fit una pasada de cien pares comunes seleccionados por recorrido circular de grupos ordenados y orden original de pares dentro de cada grupo. Incluye los ocho grupos, con nueve pares de 217 y trece de cada otro grupo. Los IDs y su hash se conservan en la configuración, iguales para ambas duraciones, sin consultar aciertos.

La latencia completa incluye la llamada al preparador #104 con sus comprobaciones internas, extracción G2, transferencia CPU de las características y `predict` del RF. Incluye también las lecturas y hashes de implementación que realizan los validadores de #104/G2. Excluye carga desde disco de señales y modelos, verificación del bundle, entrenamiento y espera de adquisición de L segundos. Se registra una medición por ventana tras el calentamiento, en ms. El tamaño de inferencia suma el modelo serializado y las configuraciones e implementaciones G2/#104 requeridas, con desglose del componente RF y del soporte común. Los IDs de coste corresponden a `window_id_10s`, que identifica de forma única el registro e instante del par común.

### Regla exacta

Se aplica #92 §6.3 y #95 §10 sin cambios: conservar macro-F1 a no más de 0,005 del máximo, después balanced accuracy a no más de 0,005 del máximo del subconjunto, después menor mediana de latencia completa, menor tamaño serializado y menor ID lexicográfico. Los márgenes son operativos, no significación estadística. No se escoge duración por cobertura, accuracy aislada ni tiempo de entrenamiento.

## R. Fase B: gates, poblaciones e identidades verificadas

#102 está integrada mediante `2d72a9b` y su merge `5b129b4`. Su dictamen cierra N/AFIB, mapping `(N -> 0`, `(AFIB -> 1`, con AFIB positiva. B, T y VT quedan fuera del benchmark principal. No se regeneró el split, no se movieron sujetos y 201/202 sigue siendo un grupo con dos registros y relojes separados.

#104 está integrada mediante `11941af` y su merge `bc7c2b9`. Su referencia comprobada es `mitbih_mlii_identity_v1/1.0.0/sha256:46785b2f414c9c9403fd3bddf559a496b80d4aeeb5ad1e3e61957780232cda5e`: MIT-BIH v1.0.0, canal MLII por nombre, mV, 360 Hz, identidad sin filtro, remuestreo, normalización ni contexto futuro, con RAW conservado. Cada ventana elegible pasa por ese preparador y por G2 sin reducir soporte. No se modificó la implementación de #104.

| Población nativa | Total | N | AFIB |
|---|---:|---:|---:|
| Train 5 s | 8.626 | 8.042 | 584 |
| Train 10 s | 4.165 | 3.883 | 282 |
| Validation 5 s | 2.382 | 2.079 | 303 |
| Validation 10 s | 1.154 | 1.019 | 135 |
| Validation común 5/10 | 1.154 pares | 1.019 | 135 |

| Gate AFIB train | 201/202 | 210 | 222 | Estado |
|---|---:|---:|---:|---|
| 5 s | 230 | 346 | 8 | Tres grupos, mínimo dos ventanas por grupo |
| 10 s | 111 | 169 | 2 | Tres grupos, mínimo dos ventanas por grupo |

Validation AFIB nativa conserva 274/29 ventanas a 5 s y 126/9 a 10 s en 203/217. La población común mantiene exactamente los ocho grupos y conteos del apartado H. Los pares se fijaron por instante, pureza y calidad, antes de observar predicciones. La preparación identidad no cambió etiquetas, exclusiones ni elegibilidad.

Identidades de esta continuación:

- Fase A histórica: `345a1bc1730f6f1f847fae8e99fa1d51778b04358f295a49a608f7a84aed39cd`, con `preparation_ref=null` intacto.
- Protocolo Fase B: `acb98efa7fb8d1582cf10d202e59393f618b9fe99419bf6f28f2868e63b1b2f3`.
- Preflight estable: `34e755452f3fa44141ce20ce93efd27a2841b7c9ba952fc6627618b6ce5230f0`, persistido el 8 de octubre de 2026 a las 16:45:37 UTC, antes del primer fit a las 16:46:20 UTC.
- Resultado Fase B: `1097d9b28678e3cd49086886adacb38873fce1b26427ae661ec10d3df17ebf65`.

El [manifiesto Fase B](../../ml/data/manifests/rhythm_duration_comparison_v1.json) identifica explícitamente Fase A, cierre #102, preparación #104, G2, RF, población común, configuración, entorno y los 17 artefactos locales con sus hashes. G2 y el runner conservan las identidades fijadas antes del entrenamiento.

## S. Resultados RF sobre validation común

Los dos RF utilizaron la misma configuración del apartado Q. Los pesos equilibrados calculados desde train fueron N/AFIB = 0,536309376/7,385273973 a 5 s y 0,536312130/7,384751773 a 10 s. No se aplicó selección de características ni ajuste de umbral.

| Métrica | RF-G2 5 s | RF-G2 10 s |
|---|---:|---:|
| Macro-F1 | 0,456429581 | 0,463446818 |
| Balanced accuracy | 0,475466143 | 0,481623233 |
| Precision N | 0,877717391 | 0,879061372 |
| Recall N / especificidad N | 0,950932287 | 0,955839058 |
| F1 N | 0,912859162 | 0,915843912 |
| Precision AFIB | 0 | 0,021739130 |
| Recall / sensibilidad AFIB | 0 | 0,007407407 |
| F1 AFIB | 0 | 0,011049724 |
| Pares evaluados | 1.154 | 1.154 |
| Latencia completa mediana, ms | 23,631211021 | 23,756487994 |
| Latencia completa p95, ms | 24,536328897 | 24,264494333 |
| RF serializado, bytes | 3.983.065 | 1.977.625 |
| Tamaño total de inferencia, bytes | 4.010.079 | 2.004.639 |
| Tiempo de fit, s | 0,398902946 | 0,261508987 |

Matrices de confusión, filas reales y columnas predichas en orden N/AFIB:

```text
5 s:  [[969, 50], [135, 0]]
10 s: [[974, 45], [134, 1]]
```

El manifiesto conserva también las matrices normalizadas por fila y las métricas por grupo. La balanced accuracy por grupo se registra como `null` cuando falta una clase de referencia, sin sustituir ese dato por cero ni interpretarlo como una evaluación binaria completa.

| Grupo común | N | AFIB | Correctas N, 5 s / 10 s | Correctas AFIB, 5 s / 10 s |
|---|---:|---:|---:|---:|
| 108 | 179 | 0 | 132 / 141 | — |
| 116 | 179 | 0 | 179 / 179 | — |
| 118 | 179 | 0 | 179 / 179 | — |
| 203 | 0 | 126 | — | 0 / 1 |
| 209 | 161 | 0 | 161 / 160 | — |
| 212 | 179 | 0 | 176 / 173 | — |
| 217 | 0 | 9 | — | 0 / 0 |
| 233 | 142 | 0 | 142 / 142 | — |

**El RF de 5 s no detecta ninguna de las 135 ventanas AFIB. El de 10 s detecta una de 135, sensibilidad del 0,74 %. Ambos resultados son muy desfavorables para la detección de AFIB.** Las cifras se conservan sin introducir un tercer ajuste ni cambiar features, datos, población o regla.

Los costes corresponden a CPU AMD Ryzen 7 5800H, Linux x86_64, Python 3.12.3, NumPy 2.4.4, scikit-learn 1.8.0, SciPy 1.17.1, joblib 1.5.3, threadpoolctl 3.6.0 y WFDB 4.3.1, con cuatro hilos. Se conservaron cien mediciones por duración sobre los mismos pares y diez calentamientos. El soporte común de inferencia ocupa 27.014 bytes en ambas duraciones y comprende el esquema G2, la configuración #104 y sus dos implementaciones. El tamaño total es el utilizado por la regla predeclarada.

La latencia incluye las validaciones y lecturas/hashes internos de implementación, por lo que no representa exclusivamente el coste matemático de seis estadísticas y un RF. Tampoco incluye adquirir una ventana ni representa el rendimiento de la web desplegada. Se aplicaron guardas de RSS máximo de 10 GiB y de fit de 7.200 s. No se persistió el valor numérico de RSS máximo, por lo que no se atribuye un consumo de memoria medido a cada modelo.

## T. Aplicación de la regla y decisión 5/10

Se aplica literalmente la regla del apartado Q, tomada de #92 §6.3 y #95 §10:

1. Máximo macro-F1 = 0,463446817684753, correspondiente a `rf_g2_10s`.
2. Umbral de conservación = máximo − 0,005 = 0,458446817684753.
3. `rf_g2_5s` obtiene 0,45642958078191237, inferior al umbral. La diferencia es 0,007017236902840618 y supera 0,005.
4. Solo queda `rf_g2_10s`. Balanced accuracy, latencia, tamaño e ID no intervienen en la elección. Se registran para completar la comparación, pero no se les atribuye la decisión.

**Duración elegida: 10 s.** Es la duración seleccionada para continuar el experimento bajo esta regla de desarrollo. No significa que RF-G2 sea un predictor final adecuado ni que la diferencia sea estadísticamente significativa. La comparación sobre instantes comunes hace comparable la evaluación, pero no aísla causalmente la duración porque los train nativos son distintos.

## U. Limitaciones de Fase B

1. El 93,33 % de AFIB común de validation procede del grupo 203, 126 de 135 ventanas.
2. Solo nueve ventanas AFIB comunes proceden del grupo 217. Ninguno de los dos RF acierta esas nueve.
3. Las poblaciones train 5/10 difieren, tanto en tamaño como en muestras.
4. La comparación común mejora la comparabilidad de evaluación, pero no constituye un aislamiento causal perfecto de la duración.
5. Los resultados son de desarrollo, exclusivamente train/validation. No se ha evaluado test.
6. No constituyen validación clínica ni permiten confirmar arritmias de una persona.
7. G2 contiene amplitud y estadísticas, y puede explotar diferencias de sujeto o adquisición. Los resultados no demuestran que haya aprendido patrones de ritmo transferibles.
8. No se ha evaluado transferencia a las capturas propias A0/ADC, que no equivalen directamente a MLII/mV ni tienen ground truth clínico.
9. No se ha utilizado 30 s para entrenamiento, ranking o promoción. Sigue como `secondary_coverage` histórica.
10. No se ha ejecutado L/2. Se conserva `stride=L`, origen de rejilla 0 y pureza del 100 %.

Además, el grupo 222 aporta exactamente dos ventanas AFIB train de 10 s. Cumple el gate fijado, pero su soporte es frágil. La selección de duración no elimina la necesidad de los controles posteriores de robustez previstos en #92/#95. Los RF de este estudio no acreditan una detección útil de AFIB.

## V. Presupuesto y artefactos

**RF duración consumidos = 2/2.** El ledger registra dos intentos y dos ajustes científicos completados, sin intentos fallidos, reintentos ni tercer RF. Las pruebas utilizan estimadores simulados y prohíben fits reales. No se entrenaron Dummy, 30 s, otras familias ni solapamiento.

| Archivo para versionar | Función |
|---|---|
| `ml/configs/rhythm_v1/g2_features_v1.json` | Esquema G2 congelado e identidad |
| `ml/configs/rhythm_v1/comparacion_duracion_v1.json` | Referencias, gates, RF, regla y costes predeclarados |
| `ml/src/rhythm/g2_features.py` | Extracción G2 independiente de #104 |
| `ml/src/rhythm/compare_duration.py` | Preflight, guardas, dos fits, persistencia y selección |
| `ml/tests/test_g2_features.py` | Fórmulas, orden, identidad y rechazos |
| `ml/tests/test_compare_duration.py` | Gates, población, regla, guardas y presupuesto |
| `ml/notebooks/10_comparacion_duracion_rf_g2.ipynb` | Explicación en español y lectura de resultados sin fits |
| `ml/data/manifests/rhythm_duration_comparison_v1.json` | Identidad científica, resultados, costes y hashes |
| `docs/ml/issue_103_dataset_desarrollo_ritmos.md` | Informe histórico A y cierre técnico B |

Los ocho primeros archivos son nuevos. Solo se modifica este informe entre los archivos previamente versionados. No se cambian requisitos, entornos ni `.gitignore`.

Las salidas locales ignoradas siguen la política existente:

- `ml/data/processed/rhythm_v1/phase_b_duration_v1/`: ocho arrays X/y y referencias de ventanas.
- `ml/models/rhythm_v1/issue103_duration_v1/`: RF 5/10 s, identificados por SHA-256.
- `ml/reports/rhythm_v1/issue103_duration_v1/`: preflight, ledger, resultados por duración, predicciones comunes, latencias y comparación.

SHA-256 RF 5 s: `3724390cdf26eafb1b80a174d2d7432049e870ca5bc20b6a0732f2b67f4d209f`.

SHA-256 RF 10 s: `6938771616eb3f589b3abcb74875b9002181da85cda64f156772bcd29adc54bb`.

Ambos modelos guardados se recargaron y produjeron las mismas predicciones, sin reentrenamiento.

## W. Validación final y revisión reproducible

- **124/124 tests correctos**: 18 G2, 23 comparación, 40 construcción #103, 26 preparación #104 y 17 auditoría de alcance #102. La ejecución final se realizó bajo guarda que prohibía abrir RAW, datos reales y derivados locales. Hubo cero intentos de esas aperturas.
- Las ocho celdas de código del notebook 10 se ejecutaron en memoria, sin entrenar, abrir datos reales ni modificar el notebook o los resultados.
- Los 17 hashes de artefactos B coinciden. La identidad científica B se recalculó desde el JSON canónico y coincide. El manifiesto versionable y el informe local son byte a byte idénticos.
- Matrices, macro-F1 y balanced accuracy se contrastaron con las predicciones persistidas, y mediana/p95 con el CSV de costes. La revisión independiente reprodujo las predicciones con los modelos guardados y las características de validation ya persistidas. No se extrajeron nuevas ventanas ni se ajustaron modelos.
- Los 42 artefactos de A coinciden con el snapshot previo. Sus configuración y manifiesto históricos permanecen intactos.
- De los 162 archivos versionados previos, solo cambia este informe. #104, #102, #92, #95, split y #85 conservan sus hashes. Los 134 modelos e informes locales previos conservan también sus hashes.
- Las guardas y el resultado registran cero aperturas RAW o test en B, cero features o inferencias test, cero clases nuevas, ningún split regenerado, ningún RF 30 s y ningún L/2.
- JSON, AST Python, notebook, rutas relativas y archivos nuevos se revisaron por separado. `git diff --check` correcto. No se incluyeron secretos, rutas absolutas personales ni binarios pesados en los entregables para versionar.

Comandos de revisión que no consumen fits:

```bash
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_g2_features.py'
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_compare_duration.py'
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_build_rhythm_development.py'
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_signal_preparation.py'
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_audit_rhythm_development.py'
git diff --check
git status --short
```

La ejecución original congeló mediante `--preflight-only` y después lanzó el runner una sola vez para los dos ajustes. El ledger impide repetirlos. **No borrar el ledger ni volver a entrenar para revisar este cierre.** El notebook 10 consulta el manifiesto sin ejecutar el runner.

Los comandos de construcción del apartado L pertenecen al checkpoint histórico A. Su configuración conserva referencias documentales anteriores al cierre #102, por lo que no debe ejecutarse el constructor sobre esta base actual para sustituir el bundle. B consume y verifica el bundle existente. Reproducir A desde cero requiere su revisión histórica identificada, preservando esta evidencia y sin autorización implícita para nuevos fits.

## X. Definition of Done final de #103

| Criterio | Estado | Evidencia | Bloqueo |
|---|---|---|---|
| notebook explicado en español | Cumplido | Notebooks 09 y 10, ocho celdas B verificadas | — |
| construcción reproducible | Cumplido | Dos construcciones A idénticas y 42 hashes conservados | — |
| datos locales identificados | Cumplido | Manifiestos A/B y hashes de artefactos | — |
| grupos/etiquetas/límites/reloj/exclusiones correctos | Cumplido | 40 tests A, gates B y grupo 201/202 intacto | — |
| cobertura efectiva por sujeto/clase | Cumplido | CSV A y población nativa/común B | — |
| intervalos y exclusiones conservados | Cumplido | Índices A intactos y referencias B | — |
| sin concatenar fuentes | Cumplido | Ventanas y relojes por registro | — |
| test intacto | Cumplido | Guardas, cero aperturas y split intacto | — |
| dataset coherente con #102 | Cumplido | N/AFIB exclusivamente, dictamen integrado | — |
| preparación inicial coherente con #104 | Cumplido | Referencia identidad exacta verificada | — |
| G2 congelado antes del primer fit | Cumplido | Esquema, hashes y preflight anterior al ledger | — |
| exactamente RF 5 s + RF 10 s | Cumplido | Dos entradas completas del ledger | — |
| population common fija | Cumplido | 1.154 pares, referencia inmutable y hash | — |
| regla 5/10 predeclarada aplicada | Cumplido | #92 §6.3, #95 §10 y pasos persistidos | — |
| decisión 5/10 justificada | Cumplido | 10 s por macro-F1, apartado T | — |
| resultados/config/modelos identificados | Cumplido | Manifiesto B, configuración y hashes RF | — |
| 30 s secundario | Cumplido | Cobertura A conservada, sin RF/ranking | — |
| sin L/2 | Cumplido | stride=L y guardas de configuración | — |
| presupuesto = 2/2 | Cumplido | Dos intentos, dos fits y ningún tercero | — |
| limitaciones documentadas | Cumplido | Apartados S/U y notebook 10 | — |
| Fase A histórica intacta | Cumplido | Identidad, preparation_ref=null y 42 hashes | — |

## Y. Veredicto técnico

No quedan bloqueos para el cierre técnico de #103 conforme a su DoD. La selección de 10 s queda resuelta y se conserva el resultado desfavorable de ambos RF sin alterarlo. El cierre no acredita calidad predictiva suficiente ni habilita conclusiones clínicas. No se realizaron commit, push, PR, merge, cierre remoto, cambios del Project ni modificaciones de la memoria.

**#103 lista para revisión final y cierre**
