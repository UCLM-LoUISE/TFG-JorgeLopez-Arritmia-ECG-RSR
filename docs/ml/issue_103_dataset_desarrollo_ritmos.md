# Issue #103 — Dataset de desarrollo de ritmos: construcción y cobertura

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
