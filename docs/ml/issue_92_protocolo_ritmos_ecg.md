# Issue #92 · Protocolo experimental de clasificación temporal de ritmos ECG

**Identificador:** `mitbih_rhythm_v1`. **Revisión:** 1.0.0. **Fecha:** 28 de septiembre de 2026.

**Estado:** propuesta completa para revisión humana; asignación identificada y test reservado desde su generación. No se ha entrenado ni evaluado ningún modelo. La reserva se aplica también mientras se revisa el documento.

**Base de trabajo:** `develop`, commit `d862332ccdeccb31104053bfea0b03264ed3bde5`; rama `docs/issue-92-protocolo-ritmos`.

## 1. Objeto, evidencia y separación de experimentos

Se propone clasificación binaria por ventanas temporales entre los ritmos anotados `(N` y `(AFIB`, sobre un canal MLII de **MIT-BIH Arrhythmia Database original 1.0.0**. Es un benchmark exploratorio intersujeto, no diagnóstico, detección universal de arritmias ni validación del dispositivo.

La [fuente oficial](https://physionet.org/content/mitdb/1.0.0/) contiene 48 extractos de 47 sujetos y señales a 360 Hz. La selección de registros incluye fenómenos poco frecuentes: esta distribución no representa prevalencia poblacional. El [directorio oficial](https://physionet.org/physiobank/database/html/mitdbdir/intro.htm) fundamenta la relación 201/202 y las diferencias de canales.

Se reutilizan el [informe documental de #86](issue_86_auditoria_mitbih_original.md), su [manifiesto](../../ml/data/manifests/mitbih_original.json), el informe local `ml/reports/mitbih_original_audit.json` y las funciones de agrupación/episodios de su [auditor](../../ml/src/data/audit_mitbih_original.py). La consulta remota de la issue #86 devolvió 404; se ha trabajado con sus entregables integrados, sin afirmar haber revisado comentarios remotos no accesibles.

El [auxiliar de #92](../../ml/src/data/prepare_rhythm_protocol.py) verifica hashes de RECORDS, SHA256SUMS y los 48 pares .hea/.atr, contrasta cabeceras/episodios con #86 y cuenta rejillas aritméticamente. **No lee .dat, no materializa ventanas y no vuelve a ejecutar la auditoría completa.** El JSON derivado contiene metadata agregada pública, no valores ECG, datos personales ni modelos.

El [protocolo de latidos](protocolo_experimental.md), split, configuraciones, hashes, notebooks y productos de #85 permanecen intactos. Ni sus índices ni su test se reutilizan. Su clasificación N/S/V/F/Q no es este problema; `(N` de ritmo tampoco implica ausencia de ectopia o de cualquier patología.

Las capturas propias quedan fuera de entrenamiento y métricas supervisadas. La futura inferencia será experimental: una canalización común no demuestra transferencia entre dominios. Consignas/FN/HF/LF/200/25 continúan pendientes y no intervienen aquí.

## 2. Exposición exploratoria y reserva del test

**La auditoría exploratoria del Issue #86 se realizó sobre el corpus completo MIT-BIH antes de establecer las particiones definitivas, por lo que ya se conocen estadísticas globales de distribución y soporte.** #92 utiliza esa evidencia y recuentos de metadata, antes de fijar una única asignación, para comprobar su viabilidad.

**Una vez creadas las particiones del experimento de ritmos, el test deberá permanecer reservado y no utilizarse para seleccionar ventanas, preprocesamiento, características, arquitecturas, hiperparámetros o modelos.** También quedan prohibidas la elección de stride, filtros, balanceo, semillas, umbrales y reglas temporales mediante test.

No se afirmará que el futuro test fue completamente desconocido desde el inicio. La separación evalúa sujetos no usados para ajustar modelos, condicionada a una exploración previa del corpus y a una estratificación por soporte; no equivale a validación externa prospectiva.

Desde la creación del JSON se permite verificar hashes, pertenencia, exclusividad y reproducción exacta de la metadata ya registrada. No se permite inspeccionar nuevas curvas, distribuciones de calidad o predicciones del test para rediseñar el experimento. Las comprobaciones técnicas necesarias durante la futura construcción de test aplicarán reglas ya congeladas, sin decisiones iterativas basadas en sus resultados. Una discrepancia de integridad detiene el proceso; no autoriza otro reparto silencioso.

## 3. Viabilidad y clases

### 3.1 Criterios antes de asignar sujetos

La viabilidad se examina con canal y rejilla explícitos, no con la etiqueta «candidato fuerte» de #86. Para esta primera línea se requiere:

- Un problema interpretable, sin agregar ritmos heterogéneos para crear una clase artificial «otras arritmias».
- Presencia independiente de ambas clases en train, validation y test. Se fija como mínimo operativo dos sujetos aportantes por clase y partición antes de calidad, y se preservan tres sujetos AFIB en train para las ventanas cortas.
- Una representación monocal compatible con el propósito experimental y episodios suficientemente largos para los contextos propuestos.
- Soporte documentado tras seleccionar canal y rejilla. Estos mínimos no son un cálculo de potencia ni garantizan precisión estadística.

### 3.2 Comparación de etiquetas disponibles

La siguiente tabla utiliza los 46 registros con MLII **antes de restringir al problema binario**. Cada celda temporal muestra sujetos / ventanas puras en rejilla fija no solapada desde muestra 0. Son conteos antes de calidad, no ventanas extraídas. La tabla es distinta de las cotas ideales alineadas a episodios de #86.

| Ritmo | Sujetos MLII | Duración (s) | 5 s | 10 s | 30 s |
|---|---:|---:|---:|---:|---:|
| `(AB` | 1 | 88.289 | 1 / 16 | 1 / 6 | 1 / 1 |
| `(AFIB` | 7 | 7956.419 | 7 / 1502 | 7 / 712 | 6 / 205 |
| `(AFL` | 3 | 785.181 | 3 / 120 | 3 / 50 | 3 / 13 |
| `(B` | 12 | 2510.931 | 9 / 316 | 6 / 126 | 5 / 24 |
| `(BII` | 1 | 699.803 | 1 / 135 | 1 / 65 | 1 / 16 |
| `(IVR` | 2 | 146.389 | 2 / 26 | 2 / 11 | 1 / 3 |
| `(N` | 39 | 63012.792 | 39 / 12164 | 39 / 5903 | 39 / 1826 |
| `(NOD` | 3 | 279.075 | 3 / 21 | 2 / 3 | 0 / 0 |
| `(P` | 2 | 3314.933 | 2 / 632 | 2 / 304 | 2 / 89 |
| `(PREX` | 1 | 740.606 | 1 / 77 | 1 / 24 | 1 / 4 |
| `(SBR` | 1 | 1805.344 | 1 / 360 | 1 / 179 | 1 / 59 |
| `(SVTA` | 7 | 210.514 | 3 / 25 | 3 / 10 | 1 / 1 |
| `(T` | 12 | 1140.797 | 8 / 145 | 3 / 43 | 3 / 8 |
| `(VFL` | 1 | 143.864 | 1 / 24 | 1 / 10 | 1 / 2 |
| `(VT` | 13 | 214.050 | 1 / 17 | 1 / 8 | 1 / 2 |

Decisión propuesta:

- **Clases:** `(N` → 0 y `(AFIB` → 1. Son las que sostienen mejor una comparación intersujeto común con los contextos previstos. La clase positiva será AFIB.
- **Con reservas, fuera de esta comparación:** `(B` y `(T` tienen soporte en varios sujetos a ventanas cortas, pero lo pierden con contextos mayores; describen patrones de ectopia y ampliarlos cambiaría el problema. `(AFL` tiene tres sujetos; uno por partición no satisface el mínimo operativo elegido.
- **Sin soporte suficiente para este diseño:** `(NOD`, `(P`, `(SVTA`, `(VT` y las restantes etiquetas. La restricción a MLII deja `(P` en dos sujetos; la rejilla fija deja `(VT` en uno incluso a 5 s. Esto no invalida otros estudios de eventos breves ni otras bases.
- Un multiclase o una tarea AFIB frente a «todo lo demás» exigirían otro protocolo. Las exclusiones no se convierten en normal.

### 3.3 Cohorte, canal y unidades

Se incluyen **44 registros / 43 grupos operativos** con MLII y al menos un episodio de las clases objetivo. La identidad de grupos deriva únicamente de la fuente: `mitdb_subject_<registro>`, salvo `mitdb_subject_201_202`.

| Registros excluidos | Motivo |
|---|---|
| 102, 104 | Carecen de MLII; no se sustituye por V5 para mezclar derivaciones. |
| 107 | Solo aporta ritmo `(P` en esta anotación, sin N/AFIB. |
| 232 | Solo aporta `(SBR`, sin N/AFIB. |

Se conserva el registro 217 para sus intervalos AFIB; sus intervalos `(P` quedan fuera. Su historia de estimulación es una posible fuente de confusión, no un motivo para eliminarlo retrospectivamente por mal rendimiento. No se usarán marcapasos, identificadores o comentarios como características privilegiadas.

Se selecciona **MLII por nombre**, usando índice 1 en el registro 114 y el índice documentado en los demás. Todos los canales y derivados de un sujeto heredan su partición, aunque este experimento utilice solo MLII.

Representación de referencia: tiempo de muestra a **360 Hz** y amplitud física en **mV**, con conversión `(valor_digital - baseline) / adc_gain`. La lectura física futura se realizará mediante WFDB y la cabecera de cada canal, conservando la señal original. La [API WFDB](https://wfdb.readthedocs.io/en/latest/io.html) distingue señal digital y física y permite selección por nombre. No se reutiliza la escala Kaggle ni se equipara mV con el ADC propio 0–1023.

No se decide remuestreo aquí. Si Sprint 8 lo requiere por coste o compatibilidad, deberá justificar frecuencia/antialiasing sobre desarrollo, conservar tiempo/unidades y usar una preparación idéntica entre familias y en inferencia. No se reduce a 200 Hz solo porque sea el objetivo nominal del dispositivo.

## 4. Anotaciones, ventanas y calidad

### 4.1 Etiquetado y rejilla

Se usan `.atr` canónicos, código RHYTHM `+` y `aux_note`, con la misma semántica auditada: eliminar NUL terminal, fusionar estados iguales consecutivos e intervalos semiabiertos `[a,b)`. El último estado llega al final del extracto; antes del primer estado se conserva desconocido.

Cada registro tiene origen propio en la muestra 0. Para longitud L y stride S, las ventanas conceptuales son `[kS,kS+L)` con k entero no negativo y final dentro del registro. No se desplaza el origen al inicio de un episodio y no se concatenan registros, ni siquiera 201/202.

Una ventana con etiqueta r es elegible para el análisis principal únicamente si `duración anotada como r / duración total = 1`, r pertenece a las dos clases objetivo y supera las reglas técnicas comunes. **Pureza principal: 100%.** La pureza utiliza referencia para preparar/evaluar el experimento; no es información que pueda consultar el predictor desplegable.

El auxiliar cuenta para cada episodio `[a,b)`:

`max(0, floor((b-L)/S) - ceil(a/S) + 1)`.

No exporta índices de ventanas ni valores de señal. Las cantidades no descuentan rechazo por calidad, contexto de inicialización o requisitos del futuro procesamiento.

### 4.2 Duraciones y stride

| Duración | Muestras | Papel propuesto |
|---|---:|---|
| 5 s | 1.800 | Candidata principal de desarrollo. |
| 10 s | 3.600 | Candidata principal de desarrollo. |
| 30 s | 10.800 | Análisis secundario de cobertura/contexto; no candidata al ranking principal con el soporte actual. |

No se elige una ganadora entre 5 y 10 s en #92. A 30 s, 222 pierde todo su AFIB y 217 conserva una única ventana pura; quedan solo dos sujetos AFIB en train y validation queda prácticamente concentrada en 203 (31 de 32 ventanas AFIB). No se presenta esa alternativa como equivalente en diversidad.

Para el ranking temporal principal en Sprint 8 se exige conservar los tres sujetos AFIB de train y los dos de validation, con al menos dos ventanas elegibles por sujeto AFIB de desarrollo. Este mínimo operativo impide apoyar el resultado de un sujeto en una sola ventana; tampoco garantiza potencia. Con la metadata actual lo cumplen 5/10 s, no 30 s. Si la calidad reduce el soporte, se documenta y revisa la viabilidad **solo con desarrollo**; no se reemplazan sujetos de test para compensarlo.

El análisis de 30 s se conserva como evidencia secundaria en desarrollo, con sus pérdidas de cobertura y sin elegirlo como ganador del protocolo principal. Incorporarlo posteriormente al ranking requeriría una revisión metodológica explícita, previa al test y justificada con desarrollo.

- Referencia de entrenamiento: `S=L`, sin solapamiento.
- Única alternativa de solapamiento prevista: `S=L/2` en **train**, evaluada sobre la misma validación no solapada. Se estudia después de fijar duración/preparación; no se hace un producto exhaustivo.
- Validation/test principales: `S=L`; nunca se balancean ni se multiplican ventanas solapadas para aparentar más evidencia.
- Una futura cadencia más densa en Replay/Directo será una decisión de ingeniería/evaluación temporal separada; no se confunde con más sujetos independientes.

### 4.3 Transiciones, desconocidos y ritmos ajenos

Las ventanas que cruzan estados, contienen etiquetas desconocidas o ritmos ajenos quedan fuera de la métrica binaria principal y se contabilizan por motivo. No se asignan por mayoría ni se prueban umbrales 90/95% en esta revisión: así se limita la búsqueda y se mantiene una referencia inequívoca.

Se conservará su ubicación y el motivo en el futuro dataset. Se podrán mostrar aparte en Replay o estudiar como análisis descriptivo de transiciones después de congelar decisiones. Macro-F1 de ventanas puras no mide inicio/fin de episodios ni rendimiento sobre todas las señales que encontrará el sistema.

El predictor no conoce el ritmo verdadero para rechazar señales ajenas. Una salida N/AFIB en una señal fuera del alcance no prueba pertenencia a esas clases; no se promete un detector de ritmos desconocidos.

### 4.4 Calidad inicial y decisiones pendientes

Se fija ahora rechazo técnico para ventana incompleta, tiempos/índices incoherentes, datos no finitos o ausentes, canal/unidades incompatibles y señal exactamente constante en toda la ventana. No se rellena un hueco ni se interpola entre registros. Los fallos de identidad de la fuente hacen abortar la construcción, no descartar silenciosamente registros.

Estas reglas se implementarán y cuantificarán al construir el dataset. #92 no ha inspeccionado valores ECG y **no certifica la calidad de ninguna ventana**. Una etiqueta de ritmo no prueba señal limpia.

Deriva, ruido, saturación, amplitud baja o detección QRS fallida requieren criterios justificados sobre desarrollo; no se fijan umbrales clínicos ni se aplica un filtro aquí. Los símbolos de calidad, anotaciones de latido y comentarios no entran como características ni se utilizan para eliminar ejemplos «difíciles» por su resultado. Un eventual uso de anotaciones de calidad sería una evaluación separada, no una capacidad disponible en Directo.

Los criterios técnicos comunes serán iguales entre modelos. Si un método requiere RR y no los obtiene, se registra fallo/abstención y cobertura, sin eliminar sus ejemplos fallidos para compararlo sobre un subconjunto favorable. Se reportarán tanto rendimiento condicional como fallos y cobertura.

## 5. Asignación reproducible de sujetos

### 5.1 Procedimiento y justificación

Tras comprobar soporte y fijar restricciones, se hace **una única asignación**, sin buscar semillas ni maximizar métricas:

1. Agrupar por sujeto según manifiesto y seleccionar los 44 registros elegibles.
2. Estratificar sujetos: AFIB con soporte puro a 30 s (6); AFIB solo en ventanas cortas (222, 1); sin AFIB (36).
3. Ordenar cada estrato por el hexadecimal SHA-256 de `UTF8("42|" + group_id)`, ascendente. La semilla 42 es convencional y no se selecciona por rendimiento. No depende del RNG de una biblioteca.
4. Asignar cuotas train/validation/test de **2/2/2**, **1/0/0** y **24/6/6**, respectivamente.
5. Verificar exclusividad, exhaustividad y soporte sin reajustar la asignación al observar su composición.

Así se reservan dos sujetos AFIB para cada evaluación y se mantienen tres en train a 5/10 s. 222 permanece en train para que la duración no suprima por completo un sujeto AFIB de los conjuntos reservados. El estrato a 30 s conserva soporte contextual para el análisis secundario; no obliga a admitir 30 s como candidata principal.

Resultado: **27/8/8 grupos** y **28/8/8 registros**. No se fuerzan porcentajes por ventanas. El desequilibrio de duraciones y la debilidad de 217 se reportan; no se busca otro reparto «más bonito». El mínimo de dos sujetos de validación/test mejora sobre uno, pero sigue siendo muy escaso.

### 5.2 Listas exactas

**Train — 27 grupos / 28 registros**

Registros: `100`, `103`, `106`, `109`, `112`, `113`, `115`, `117`, `119`, `121`, `122`, `123`, `124`, `200`, `201`, `202`, `205`, `207`, `208`, `210`, `214`, `215`, `220`, `222`, `223`, `228`, `230`, `234`.

Grupos: `mitdb_subject_100`, `mitdb_subject_103`, `mitdb_subject_106`, `mitdb_subject_109`, `mitdb_subject_112`, `mitdb_subject_113`, `mitdb_subject_115`, `mitdb_subject_117`, `mitdb_subject_119`, `mitdb_subject_121`, `mitdb_subject_122`, `mitdb_subject_123`, `mitdb_subject_124`, `mitdb_subject_200`, `mitdb_subject_201_202`, `mitdb_subject_205`, `mitdb_subject_207`, `mitdb_subject_208`, `mitdb_subject_210`, `mitdb_subject_214`, `mitdb_subject_215`, `mitdb_subject_220`, `mitdb_subject_222`, `mitdb_subject_223`, `mitdb_subject_228`, `mitdb_subject_230`, `mitdb_subject_234`.

**Validation — 8 grupos / 8 registros**

Registros: `108`, `116`, `118`, `203`, `209`, `212`, `217`, `233`.

Grupos: `mitdb_subject_108`, `mitdb_subject_116`, `mitdb_subject_118`, `mitdb_subject_203`, `mitdb_subject_209`, `mitdb_subject_212`, `mitdb_subject_217`, `mitdb_subject_233`.

**Test — 8 grupos / 8 registros**

Registros: `101`, `105`, `111`, `114`, `213`, `219`, `221`, `231`.

Grupos: `mitdb_subject_101`, `mitdb_subject_105`, `mitdb_subject_111`, `mitdb_subject_114`, `mitdb_subject_213`, `mitdb_subject_219`, `mitdb_subject_221`, `mitdb_subject_231`.


### 5.3 Soporte por partición y clase

Duraciones y episodios corresponden a todos los intervalos anotados de la clase dentro de los registros seleccionados, antes de calidad. Los sujetos pueden aportar ambas clases: no deben sumarse para estimar el total de personas.

| Partición | Clase | Sujetos | Registros | Duración (s) | Episodios | Ventanas 5 s | 10 s | 30 s |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| train | `(N` | 26 | 27 | 41980.731 | 414 | 8042 | 3883 | 1189 |
| train | `(AFIB` | 3 | 4 | 3065.731 | 40 | 584 | 282 | 85 |
| validation | `(N` | 6 | 6 | 10607.314 | 51 | 2079 | 1019 | 321 |
| validation | `(AFIB` | 2 | 2 | 1707.414 | 45 | 303 | 135 | 32 |
| test | `(N` | 7 | 7 | 10424.747 | 41 | 2043 | 1001 | 316 |
| test | `(AFIB` | 2 | 2 | 3183.275 | 22 | 615 | 295 | 88 |

Las ventanas son conteos aritméticos sobre la rejilla no solapada; no datos preparados. El [JSON de evidencia](../../ml/data/splits/mitbih_original/rhythm_protocol_v1.json) incluye soporte por registro, índice de MLII y conteos con stride L y L/2, además de estratos, cuotas y hashes de procedencia. No contiene señales, episodios individuales ni predicciones.

**Aclaración histórica de 203.** La [tabla histórica del registro](https://physionet.org/physiobank/database/html/mitdbdir/records.htm#203) conserva estadísticas anteriores a la corrección de ritmo que PhysioNet [documenta en octubre de 1998](https://physionet.org/physiobank/database/html/mitdbdir/intro.htm). La comparación de los archivos oficiales sitúa el cambio de `(N` a `(AFIB` en la muestra 38291. Este experimento usa el [203.atr actual](https://physionet.org/files/mitdb/1.0.0/203.atr), verificado contra la [referencia oficial SHA256](https://physionet.org/files/mitdb/1.0.0/SHA256SUMS.txt): contiene **0 episodios N y 21 AFIB, con 523793 muestras AFIB (1454.980556 s)**. Los recuentos y la partición de #92 ya corresponden a esa anotación; no se modifican.

## 6. Validación, alternativas y selección exclusivamente en desarrollo

### 6.1 Estrategia principal

Se adopta **holdout agrupado train/validation** para desarrollo y test independiente de sujetos para evaluación final. Se ajusta con train y se elige con validation. No se establece una CV de cinco folds dentro de train para el cribado: solo hay tres sujetos AFIB en train a 5/10 s, y una CV agresiva dejaría un soporte insuficiente para ajuste por fold.

El cribado conserva este holdout. Antes del freeze se exige el control complementario por sujetos descrito a continuación, limitado a finalistas y a desarrollo. No se ejecuta en #92 ni cambia la asignación principal train/validation/test.

Validation se reutilizará en un número acotado de decisiones; puede sobreajustarse indirectamente. Por eso se limita la búsqueda, se conserva el historial de ensayos, se comparan las mismas ventanas y se reserva test. Los experimentos iniciales usan semilla 42; los finalistas estocásticos se repetirán con 42, 43 y 44 y se seleccionará por su rendimiento agregado, nunca por la mejor semilla aislada.

### 6.1.1 Control de robustez de finalistas antes del freeze

Se realizará una comprobación **leave-one-AFIB-subject-out con grupos de control N**, exclusivamente sobre los 35 sujetos de desarrollo (train + validation). Busca detectar dependencia de un sujeto, especialmente 203; no sustituye la selección principal por macro-F1 global y los resultados por sujeto siguen siendo obligatorios.

1. Fijar cinco evaluaciones, en este orden: `201_202`, `203`, `210`, `217`, `222` (IDs con prefijo `mitdb_subject_`). En cada evaluación se reserva íntegro el sujeto AFIB indicado, incluidos ambos registros de 201/202 y cualquier segmento N del sujeto.
2. Ordenar los 30 sujetos de desarrollo sin AFIB por SHA-256 de `UTF8("42|" + group_id)` y repartirlos cíclicamente entre las cinco evaluaciones (posición de ordenación módulo 5). Así cada evaluación reserva además seis sujetos sin AFIB y permite medir ambas clases; cada sujeto se evalúa una vez. Los 28 sujetos restantes forman su entrenamiento. Ningún sujeto de test participa ni se modifica el JSON principal.
3. Antes de ejecutar, guardar listas exactas de grupos/registros, soporte después de calidad, configuraciones finalistas y presupuesto. Mantener la preparación e hiperparámetros elegidos en el cribado, semilla 42 y presupuesto de entrenamiento/épocas prefijado: cinco ajustes por finalista, sin nueva búsqueda ni parada temprana sobre el grupo evaluado. Reajustar escalado, características aprendidas y balanceo únicamente dentro del entrenamiento de cada evaluación.
4. Reportar macro-F1 y balanced accuracy por evaluación, sensibilidad AFIB por sujeto, especificidad donde sea calculable, cobertura y soporte. Presentar también macro-F1 agrupado de las predicciones fuera del entrenamiento y un análisis descriptivo con/sin el sujeto 203, sin elegir retrospectivamente el subconjunto favorable. No tratar ventanas como sujetos independientes ni interpretar un fold monoclase como una evaluación binaria completa.
5. Antes del freeze, disponer del informe completo y explicar cambios de orden entre finalistas, dispersión y dependencia de 203. Si un fold pierde una clase por calidad, declararlo no evaluable y revisar la viabilidad antes de congelar, sin mover sujetos de test. Un resultado desfavorable obliga a limitar las conclusiones o a una revisión explícita sobre desarrollo, no autoriza cambiar automáticamente el ganador, el criterio principal o el test.

Esta es una comprobación de sensibilidad posterior a la selección: los hiperparámetros ya se eligieron usando desarrollo. **No es una nueva estimación independiente ni una CV anidada**, y no elimina el escaso soporte de cinco sujetos AFIB. La evaluación final reservada conserva su función.

### 6.2 Procedimiento de Sprint 8

1. Construir los índices y comprobar cobertura/calidad en train/validation con las reglas anteriores. Mantener test sin explorar para decisiones.
2. Comparar 5/10 s con una referencia ligera y una preparación de partida fijadas por escrito antes de ejecutar la comparación (identificación de candidatos en #95). No ajustar primero cada arquitectura a su ventana preferida.
3. Para comparar duraciones, usar **instantes de decisión comunes cada 10 s** desde el origen del registro en validation: 10 s usa `[t-10,t)` y 5 s `[t-5,t)`. Evaluar ambas sobre los mismos bloques de 10 s con etiqueta objetivo pura y validez común; no elegir la intersección a partir de aciertos. Registrar cobertura de este subconjunto y la de cada rejilla nativa. No se extrae ninguna ventana ahora.
4. Elegir duración con macro-F1 y desempates predefinidos. Las cantidades de la tabla anterior corresponden a rejillas nativas, no al subconjunto común de esta comparación.
5. Estudiar un conjunto pequeño y predeclarado de preparaciones justificadas (incluida ausencia de filtrado adicional), con la duración elegida. Filtros, normalización o remuestreo se decidirán por evidencia de desarrollo, compatibilidad temporal, rendimiento/cobertura y coste; no por estética de la curva.
6. Evaluar, si se justifica, stride L/2 solo en entrenamiento, contra la misma validation no solapada. Conservar L si la mejora no supera el margen operativo de selección.
7. Congelar la preparación temporal común antes de ampliar la comparación de familias. Cualquier cambio posterior obliga a repetir los candidatos afectados sobre desarrollo, no a comparar resultados incompatibles.

Las representaciones pueden diferir: características para clásicos y secuencias para redes; deben conservar la misma información disponible y población evaluada. No se usan RR perfectos de anotaciones como entrada del pipeline desplegable. Los controles ideales se identifican aparte.

### 6.3 Métricas y desempates

- **Principal:** macro-F1 calculado sobre ambas clases fijas, a partir de las predicciones agrupadas del conjunto de validación evaluado. Da igual peso a las clases, pero no igual peso a cada sujeto; se declara esta limitación y se acompaña obligatoriamente de resultados por sujeto.
- Complementarias: balanced accuracy, precisión/recall/F1 por clase, matriz de confusión absoluta y normalizada por filas, sensibilidad AFIB y especificidad N. En binario, balanced accuracy es la media de sensibilidad y especificidad.
- Una clase presente sin predicciones tiene F1=0. Si falta una clase real en el conjunto global evaluado, se considera evaluación no válida para selección, no se reduce silenciosamente la lista de clases.
- Por sujeto: soporte, cobertura, confusión y métricas calculables. Sensibilidad sin positivos o especificidad sin negativos se muestran como no aplicables; no se reemplazan por 0 para promediar. No se interpreta un macro-F1 de un sujeto monoclase como equivalente al benchmark binario global.
- Cobertura: ventanas objetivo elegibles/evaluables, motivos de exclusión, fracción temporal cubierta y número de sujetos por clase. Con solapamiento se informa tiempo mediante unión de intervalos, no suma duplicada de duraciones.
- Coste: tiempo de entrenamiento, latencia de inferencia incluyendo preparación/características, tamaño del modelo y recursos medidos bajo condiciones comparables.

Desempate operativo: se conservan los candidatos cuyo macro-F1 esté a no más de **0,005 del máximo observado en validation**; entre ellos se conservan los que estén a no más de 0,005 de la mayor balanced accuracy de ese subconjunto. Después se elige la menor latencia mediana de inferencia completa medida sobre desarrollo en el mismo equipo/condiciones, luego el menor tamaño de artefacto y finalmente el identificador de configuración en orden lexicográfico. Las tolerancias se aplican respecto al máximo de cada etapa, no mediante empates por parejas que dependan del orden. El margen no es significación estadística ni equivalencia clínica. No se favorece a Transformers por su novedad.

Para incertidumbre se priorizan resultados por sujeto y dispersión entre semillas, diferenciando sus fuentes. Un bootstrap futuro remuestreará sujetos completos, con los dos registros de 201/202 juntos; nunca ventanas como independientes. Si una réplica carece de alguna clase se registrará como no evaluable y se informará su frecuencia. Con solo dos sujetos AFIB en test, ningún intervalo se presentará como garantía de generalización; no se calcularán p-valores asumiendo miles de observaciones independientes.

## 7. Prevención explícita de data leakage

1. Sujetos disjuntos y 201/202 unidos antes de segmentar; todos sus canales y derivados heredan la partición.
2. Ventanas solapadas nunca cruzan particiones ni registros. No se mezcla el final de un extracto con el inicio de otro.
3. Escalado, imputación aprendida, selección de características, reducción dimensional, balanceo, calibración y cualquier preentrenamiento se ajustan solo en el training autorizado. Si hubiera folds, se reajustan en cada training del fold.
4. Balanceo/augmentación se limitan a train; validation/test conservan su distribución. Los aumentos y duplicados no generan sujetos nuevos.
5. Anotaciones RHYTHM/QRS/calidad, IDs, nombre de fichero, grabador, comentarios clínicos y tiempos absolutos del registro no son entradas privilegiadas del predictor.
6. La rejilla no se alinea a episodios ni picos verdaderos. No se usa su longitud, pureza o motivo de exclusión como característica.
7. No normalizar utilizando todo un registro de validation/test si eso proporciona futuro respecto a la ventana. Una transformación por ventana debe poder calcularse idénticamente con las muestras ya disponibles; no aprende parámetros con el resto del conjunto reservado.
8. No filtrar concatenando registros, cruzando sujetos o accediendo a muestras posteriores al instante de decisión. Los estados se inicializan por registro/sesión y su calentamiento tiene una política común.
9. Un detector QRS para características debe funcionar sobre señal nueva. Los picos anotados son referencia de evaluación o control ideal separado.
10. Test no interviene en ventana/stride, calidad, filtros, representaciones, arquitectura, hiperparámetros, balanceo, semillas, umbrales ni selección. No se modifica su composición por errores observados.
11. La procedencia de pesos externos o datos adicionales deberá comprobarse por posible solapamiento con MIT-BIH/test antes de usarlos; no forman parte automática de esta revisión.
12. Registrar intentos, configuraciones fallidas y cobertura evita selección retrospectiva y comparación sobre subconjuntos favorables. La exposición de metadata previa queda declarada, no borrada por la posterior reserva.

## 8. Congelación y evaluación final futura

Antes de abrir test deberá estar completado y revisado el control de robustez de finalistas de §6.1.1. Se conservarán protocolo/revisión, identidad del dataset, asignación y hashes, clases, canal/unidades, calidad, ventana/stride, filtros y su estado, frecuencia, características, escalado, balanceo, semillas, arquitectura/hiperparámetros/checkpoint, calibración o umbral si existen, código/entorno y esquema de métricas.

Se fijarán también los representantes de categorías que se evaluarán y el modelo destinado a la aplicación, escogidos por desarrollo. Si se decide reajustar con train+validation, se fijará previamente la receta y el número de épocas o regla de parada; no habrá early stopping sobre test. Esa decisión debe tomarse antes de la evaluación final y quedar en el manifiesto de congelación.

Test se utiliza en una etapa final predeclarada; puede evaluar varios representantes congelados. No se elige un nuevo ganador ni se retoca el pipeline por sus resultados. Una reproducción exacta de esa evaluación no es una nueva búsqueda; cualquier modificación posterior exige identificarse como desarrollo posterior y replantear una evaluación independiente.

No se han elegido modelos concretos, entrenado, implementado filtros, generado dataset masivo, modificado firmware, trabajado en #93–#97 ni cambiado #85 en esta issue.

## 9. Alternativas pendientes y fronteras de la revisión

| Decisión de Sprint 8 | Datos autorizados | Procedimiento | Condición de cierre |
|---|---|---|---|
| 5 frente a 10 s | Train/validation | Referencia predefinida, decisiones comunes a 10 s, macro-F1/cobertura/coste. | Una duración común; test no consultado. |
| Preparación y frecuencia de trabajo | Desarrollo | Pocas alternativas justificadas y compatibles con inferencia temporal; referencia sin filtro adicional. | Receta versionada, calidad y contexto documentados. |
| Stride train L frente a L/2 | Desarrollo | Misma validation no solapada y demás factores fijos. | Mejora que justifique coste según regla predefinida, o conservar L. |
| Parámetros técnicos de calidad adicionales | Desarrollo | Evidencia de señal y pérdida de cobertura por sujeto/clase. | Reglas comunes, no eliminación retrospectiva de errores. |
| Análisis secundario 30 s | Desarrollo | Cuantificar cobertura/contexto y concentración; fuera del ranking principal vigente. | Limitación explícita; sin reabrir test. |

Pureza 100%, MLII, clases, grupos y origen de rejilla quedan fijados para esta propuesta. La elección bibliográfica de modelos corresponde a #95; la caracterización de señal propia a #93; el contrato de aplicación a #94. Las decisiones de esas issues deberán respetar este protocolo o proponer una revisión explícita antes del test.

El documento histórico #86 proponía doce clásicos y más variantes profundas; este protocolo adopta el alcance posterior aprobado de 2–3 clásicos, CNN, una recurrente, TCN y 1–2 Transformers. No modifica aquella evidencia histórica ni adelanta su implementación.

## 10. Reproducción y comprobaciones de #92

Archivos nuevos mínimos:

- Este protocolo, con soporte y justificación.
- `ml/data/splits/mitbih_original/rhythm_protocol_v1.json`: asignación y metadata agregada versionables, no dataset extraído.
- `ml/src/data/prepare_rhythm_protocol.py`: verificación de fuentes y reproducción determinista limitada a #92.
- `ml/tests/test_rhythm_protocol.py`: casos sintéticos de invariantes y rechazo de entradas inválidas, más la regresión de 203 sobre .hea/.atr locales oficiales, sin leer .dat. Esta última se omite explícitamente si esos archivos no están disponibles; aquí se ejecutó, sin omisiones.

Con el informe local de #86 ya disponible, desde la raíz y con el entorno existente:

```bash
.venv/bin/python ml/src/data/prepare_rhythm_protocol.py
.venv/bin/python -m unittest discover -s ml/tests -p 'test_rhythm_protocol.py' -v
.venv/bin/python -m unittest discover -s ml/tests -p 'test_*.py' -v
git diff --check
git status --short
```

La primera generación se realizó con `--write`. El comando por defecto solo comprueba igualdad; incluso `--write` rechaza sobrescribir un artefacto distinto. No borrar la partición para permitir un cambio de semilla o de soporte inadvertido.

El JSON registra hashes de manifiesto, auditor, informe y auxiliar. Mismos inputs/código producen los mismos bytes. En un clon sin el informe local, se recupera o reproduce #86 siguiendo sus instrucciones y versiones; eso no obliga a repetir la auditoría completa en cada comprobación de #92. Un cambio de entorno que modifique la identidad del informe deberá revisarse; no se aceptan diferencias silenciosamente.

La comprobación de metadata actual no recertifica los .dat: su integridad procede de la auditoría previa y se comprobará al cargar señal en Sprint 8, antes de usarla. Las comprobaciones de metadata posteriores a la reserva solo contrastan la evidencia previamente fijada, sin seleccionar otra partición.

Resultados de comprobación de esta revisión: **44 pruebas ML superadas**, incluidas las 14 nuevas de #92 (regresión oficial de 203 ejecutada, sin omisiones); reproducción exacta del JSON; comprobación de los 96 archivos .hea/.atr; y ausencia de cambios en los 187 archivos de la evidencia inicial, incluidos los productos protegidos de #85 y los dos documentos personales. `git diff --check` y la comprobación de espacios de los cuatro archivos nuevos finalizaron sin incidencias. No se ha ejecutado entrenamiento experimental ni evaluación de modelos sobre test.

## 11. Limitaciones y revisión humana

- Solo siete sujetos AFIB y tres en entrenamiento; dos en validation y dos en test. Una buena cifra agregada no prueba generalización clínica.
- El tiempo AFIB de validation se concentra en 203 y 217 aporta poco, especialmente a 30 s. No se oculta ni se corrige buscando otro test.
- Los grupos son operativos según la relación publicada, no identidades clínicas verificadas independientemente.
- La exploración previa de todo el corpus condiciona el diseño; test está reservado desde esta asignación, no desde el inicio del proyecto.
- La calidad y cobertura final siguen sin medirse sobre valores ECG; pueden reducir el soporte y exigir revisión sobre desarrollo.
- La evaluación principal excluye otros ritmos y transiciones; no mide un sistema abierto de detección de cualquier arritmia.
- Modelos pueden aprender rasgos del sujeto, grabación, medicación o estimulación. La separación por grupos reduce fugas directas, pero no elimina confusores ni cambio de dominio.
- La señal propia carece de ground truth clínico y no se equipara a MLII calibrada de MIT-BIH.

Se solicita revisión humana del alcance binario, del compromiso 3/2/2 en sujetos AFIB, de la limitación de 30 s a análisis secundario y de la aceptación del carácter exploratorio del benchmark. No son decisiones tomadas por resultados de modelos. Hasta revisión, se mantiene el test reservado y no se avanza a otras issues.
