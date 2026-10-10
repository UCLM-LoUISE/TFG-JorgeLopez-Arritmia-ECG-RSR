# Issue #105 · Métodos publicados y comparación del pipeline propio

**Fecha:** 10 de octubre de 2026. **Base revisada:** `develop`, `8b497115a0002b14543291b699d85f37d7f5ec8a`. **Estado:** selección y plan documental congelados para revisión humana. No se implementan ni entrenan métodos en esta issue. El gate QRS y la viabilidad práctica de la red siguen condicionados a comprobaciones posteriores.

## 1. Objetivo, evidencia y restricciones

Se selecciona una referencia publicada verificable y se preregistra su adaptación y comparación con un pipeline propio. No se exige superioridad. El [plan legible por máquina](../../ml/configs/rhythm_v1/comparacion_publicada_v1.json) es declarativo, no una configuración ejecutada ni un permiso para entrenar ahora.

Se distinguen **P**: artículo, **R**: repositorio oficial, **E**: evidencia existente del proyecto y **D**: decisión nueva de adaptación. Los resultados anteriores se consultan documentalmente, sin recalcularlos.

| Restricción E | Valor conservado |
|---|---|
| Problema | N=0 frente a AFIB=1, AFIB positiva |
| Fuente | MIT-BIH Arrhythmia Database v1.0.0, MLII por nombre, mV, 360 Hz |
| Ventana | 10 s, 3.600 muestras, completa, por registro/reloj y sin contexto exterior |
| Etiqueta | Anotaciones RHYTHM `(N` / `(AFIB`, intervalos semiabiertos y pureza 100 % |
| Población | Train/validation existentes, separación por sujeto/grupo, 201/202 juntos sin concatenar relojes |
| Preparación común | Identidad #104, RAW conservado, sin filtro, remuestreo ni normalización externa |
| Referencia #104 | `mitbih_mlii_identity_v1/1.0.0/sha256:46785b2f414c9c9403fd3bddf559a496b80d4aeeb5ad1e3e61957780232cda5e` |
| Validation operacional | 1.154 ventanas: 1.019 N, 135 AFIB, ocho grupos. 126 AFIB pertenecen a 203 |
| Evidencia #103 | Exactamente RF-G2 5 s y RF-G2 10 s, dos fits consumidos. No se repiten ni se alteran G2 o sus resultados |
| Fuera de selección | Test reservado, #85 congelado, transiciones/desconocidos/otros ritmos fuera de la métrica pura |

Fuentes internas: [#92](issue_92_protocolo_ritmos_ecg.md), [#95](issue_95_candidatos_entorno_ritmos.md), [#102](issue_102_auditoria_alcance_ritmos.md), [#103](issue_103_dataset_desarrollo_ritmos.md), [#104](issue_104_preparacion_perfiles_ecg.md) y [G2 congelado](../../ml/configs/rhythm_v1/g2_features_v1.json). La exploración global de #86 fue anterior al split y se mantiene declarada. Desde el particionado no se usa test para ninguna selección.

Las capturas propias A0/ADC_count carecen de derivación clínica confirmada, calibración mV y ground truth clínico. No se incorporan al entrenamiento etiquetado ni se presume transferencia desde MLII. Replay y Directo deberán conservar la receta del predictor, independientemente del filtro visual. Esa integración no se declara implementada aquí. Consignas/FN/HF/LF/200/25 siguen fuera de este trabajo.

## 2. Selección bibliográfica y segunda referencia

Criterios: tarea pertinente, fuente primaria, identidad verificable del método, disponibilidad y licencia del código, entradas/anotaciones, adaptación acotada y recursos. La decisión no depende de métricas de test ni del prestigio del nombre.

| Candidato revisado | Dictamen operativo y límite |
|---|---|
| **Andreotti et al. 2017, ResNet RAW** | **Seleccionado**: método monocanal, código y licencia oficiales, variante histórica identificada y sin QRS como entrada |
| Xiong, Stiles y Zhao 2017, `066-138.pdf` | No seleccionado: segmentos de 5 s y agregación por registro, familia residual cercana y otra adaptación. **Código oficial de entrada localizado en PhysioNet**. Contenido, licencia específica y correspondencia exacta con el artículo no auditados |
| RhythmNet, Xiong et al. 2018 | Reserva bibliográfica. Implementación oficial reproducible no localizada en la revisión previa. No extrapolar ese resultado al archivo de entrada de Xiong 2017 |
| ECG-DETR, Hu et al. 2022 | Reserva: tarea, etiquetado y reproducción más distantes, sin código oficial localizado en la revisión |
| FRM-CNN, Fan et al. | Reserva: rama QRS entrenada y ventanas de 20 s, mayor adaptación y coste, código oficial no localizado |
| RawECGNet | Reserva: contexto y protocolo distintos de la ventana stateless fijada |
| Gündüz/Talu | No seleccionado: repositorio parcial, licencia y dependencias insuficientemente resueltas |
| Ramesh et al. | No seleccionado: las heurísticas de etiquetado descritas no equivalen al ground truth RHYTHM propio |
| Cai et al. | No seleccionado: doce derivaciones y datos/receta que no permiten reproducción directa en este diseño |
| Mathunjwa et al. | No seleccionado: información disponible insuficiente para una reproducción operativa segura |
| Andreotti, rama de características | No seleccionada: consenso de varios detectores y delineación, trabajo adicional que no responde a una pregunta imprescindible |

Para Xiong 2017 se revisaron sus cuatro páginas y la [fila oficial de resultados y código de entrada](https://moody-challenge.physionet.org/2017/results/), que enlaza `zhaohan-xiong-282.zip`. DOI: [10.22489/CinC.2017.066-138](https://doi.org/10.22489/CinC.2017.066-138). No se descargó el archivo, que podría contener pesos. Se corrige la anterior interpretación de ausencia de código: **código localizado no equivale a reproducción/licencia ya verificadas**.

**D: `SEGUNDA_REFERENCIA_NO_NECESARIA`.** Una referencia verificada basta para #105. Ninguna alternativa ya auditada demuestra una ventaja operativa que justifique otra implementación ahora. Esto no afirma inferioridad predictiva ni descarta revisarlas en otro trabajo. Hannun permanece como antecedente metodológico de #95, no como segunda reproducción ejecutable de #105.

## 3. Fuentes primarias y ficha de Andreotti

**P:** Fernando Andreotti, Oliver Carr, Marco A. F. Pimentel, Adam Mahdi y Maarten De Vos. *Comparing Feature-Based Classifiers and Convolutional Neural Networks to Detect Arrhythmia from Short Segments of ECG*. Computing in Cardiology, 2017. DOI [10.22489/CinC.2017.360-239](https://doi.org/10.22489/CinC.2017.360-239). [Artículo completo en PhysioNet](https://physionet.org/files/challenge-2017/1.0.0/papers/360-239.pdf).

**R:** el apartado 6 del artículo enlaza directamente al [repositorio oficial](https://github.com/fernandoandreotti/cinc-challenge2017). Su [README histórico](https://github.com/fernandoandreotti/cinc-challenge2017/blob/db7a0c08a5a7196febf698cd98839768416704fb/README.md) cita el mismo trabajo y autores. No se infiere oficialidad solo por el nombre de la cuenta.

| Elemento original | Evidencia / límite |
|---|---|
| Tarea y datos | P: CinC 2017, ECG monocanal a 300 Hz, clases A/N/O/ruido. El artículo estudia también entrenamiento aumentado |
| Rama seleccionada | R: ResNet sobre señal, sin RR ni picos anotados como entrada. No se selecciona la variante con cancelación QRS-T |
| Release | R: `Andreotti_official_release_30s_34lay_16CF`, input 9.000×1 y salida de cuatro clases |
| Snapshot | R: `db7a0c08a5a7196febf698cd98839768416704fb` |
| Dependencias originales | R: Python 3.5, Keras 2.0.2 y TensorFlow 1.0.0. No se instalan en este trabajo |
| Reproducción | Arquitectura verificable, pero experimentos/stack histórico no reproducidos aquí. No se garantiza equivalencia numérica entre frameworks |
| Recursos | E/D: futuro entorno `.venv-ritmos`, CPU/GPU local de #95. VRAM, tiempo y batch de la arquitectura no medidos |
| Alcance científico | No se transfieren cifras del artículo ni se promete diagnóstico, generalización clínica o superioridad |

Fuentes técnicas ancladas al mismo snapshot: [entrenamiento](https://github.com/fernandoandreotti/cinc-challenge2017/blob/db7a0c08a5a7196febf698cd98839768416704fb/deeplearn-approach/train_model.py), [preparación](https://github.com/fernandoandreotti/cinc-challenge2017/blob/db7a0c08a5a7196febf698cd98839768416704fb/deeplearn-approach/cincset_files2matrix.py), [inferencia](https://github.com/fernandoandreotti/cinc-challenge2017/blob/db7a0c08a5a7196febf698cd98839768416704fb/deeplearn-approach/predict.py), [README de la red](https://github.com/fernandoandreotti/cinc-challenge2017/blob/db7a0c08a5a7196febf698cd98839768416704fb/deeplearn-approach/README.md) y [LICENSE](https://github.com/fernandoandreotti/cinc-challenge2017/blob/db7a0c08a5a7196febf698cd98839768416704fb/LICENSE).

## 4. Variante exacta y adaptación moderada

**R:** el snapshot fija 16 filtros iniciales, canales 16→32→48→64, kernel 16 y dropout 0,5. `16conv` no significa 16 capas. El [cambio posterior](https://github.com/fernandoandreotti/cinc-challenge2017/commit/5c903904c93174b37bbfdc90cdc20d403c669e02) introduce 64 filtros, inicialización He y otro orden ReLU/BatchNorm. No se usa `master` cambiando solamente un número. SHA-256 del texto histórico reverificado: `1ce599ae6a6c16820757e9eb934b472672584629c7c07ea02569287ca328f5d8`.

La correspondencia con `ResNet_30s_34lay_16conv.hdf5` fue inspeccionada en metadatos durante la auditoría del **9 de octubre**, no en esta ejecución. Identidad previamente observada: SHA-256 `fc500a0dca24994bfcb82af62afedffe6894c03e36e776e10bf330391c65d190`. No se descargan ni usan pesos aquí. No está demostrada su equivalencia con una fila concreta de resultados del artículo, y no se atribuyen esas cifras al release.

**D:** se conserva la topología histórica: 33 convoluciones principales de kernel 16 y tres proyecciones de kernel 1, stride convolucional 1, `same` interno, bias, 16 bloques residuales y ocho MaxPooling válidos de kernel/stride 2. Primeros bloques Conv→ReLU→BN, después preactivación. Inicialización Glorot uniforme, BN epsilon 0,001 y actualización equivalente a momentum Keras 0,99. Se conserva `Flatten`.

| Cálculo estático | Original | Adaptación D |
|---|---:|---:|
| Entrada | 9.000×1 | 3.600×1 |
| Longitudes tras ocho reducciones | 4500/2250/1125/562/281/140/70/35 | 1800/900/450/225/112/56/28/14 |
| Salida residual | 35×64 | 14×64 |
| Flatten / cabeza | 2.240→4 | 896→2 |
| Parámetros entrenables calculados | 841.380 | 834.210 |

El campo receptivo convolucional máximo antes de Dense es 23.221 muestras, con salto 256. Supera ambas ventanas e incluye padding interno, no información exterior. A 360 Hz kernel 16 equivale a 44,44 ms frente a 53,33 ms a 300 Hz. No se ajustan kernels ni se añade promedio global para buscar mejores resultados. Bordes, campo receptivo efectivo y recursos deberán comprobarse posteriormente. Los cálculos no equivalen a ejecutar una red ni verifican que un batch quepa en GPU.

Cambios explícitos: **dataset, clases, sampling, duración, cabeza y evaluación**, además de una receta de normalización uniforme y entrenamiento según #95. Se reemplaza la selección original por el split y protocolo del TFG.

```text
reproducción_fiel = false
adaptación_controlada = true
arquitectura_candidata = false
grado_adaptacion = moderada
```

Esta clasificación identifica un método adaptado, no una arquitectura genérica ni una reproducción de sus resultados.

## 5. Preparación específica y configuración base preregistrada

**P/R:** la ResNet recibe señal estandarizada. El converter aplica tratamiento de no finitos y z-score al registro completo antes de truncar/rellenar hasta 60 s, y entrenamiento recorta a 30 s. Inferencia recorta primero a 30 s y después normaliza antes del relleno. Esa discrepancia de dominio estadístico no se copia.

**D:** `entrada identidad #104 → z-score de la ventana actual → ResNet adaptada`. Media y desviación poblacional se calculan en float64 sobre exactamente las 3.600 muestras: `mu=mean(x)`, `sigma=sqrt(mean((x-mu)^2))`, `z=(x-mu)/sigma`, `ddof=0`. Después se convierte a float32, comprobando finitud. El tensor del método es adimensional, la fuente sigue siendo MLII/mV. No hay filtro, remuestreo, padding temporal externo ni augmentación externa.

La transformación es idéntica en train e inferencia y solo usa `[t-10,t)`. No se ajusta un normalizador poblacional en validation/test. No finitos, sigma cero o conversión no finita producen indisponibilidad trazable. No se imputa, no se oculta el fallo y no se reduce el denominador operacional. Las exclusiones de entrenamiento específicas se registran por método.

**Aclaración de #95 para esta comparación:** la preparación temporal común termina en la salida identidad #104. La transformación stateless posterior es parte identificada de Andreotti. No modifica #104 ni el G2 de los clásicos. Los normalizadores aprendidos de una población siguen ajustándose exclusivamente en train/fold. Se comparan métodos completos, no el efecto aislado de sus arquitecturas. Esta aclaración se registra aquí sin reescribir #95.

| Parámetro D | Valor congelado | Procedencia |
|---|---|---|
| Input / cabeza | 3.600×1 / dos logits, N=0 y AFIB=1 | Adaptación al proyecto |
| Pesos y augmentación | Desde cero, sin pesos externos ni augmentación adicional | #95 y decisión #105 |
| Optimizer | Adam, LR 0,001, betas 0,9/0,999, epsilon 1e-8, weight_decay=0 | Adam del script y defaults históricos verificados, adoptados como adaptación |
| Loss / balanceo | Cross-entropy ponderada, mean. Peso de clase `n_train/(2*n_clase)` usando solo el train efectivo | Adaptación, sin búsqueda. Loss original multiclase, pesos no heredados |
| Seeds | 42 inicial, 43/44 únicamente si finalista | #95 |
| Parada / selección | Máximo 60 épocas, patience 8, macro-F1 de validation, primera época en empate | #95, distinto de val_loss del script original |
| Scheduler | Ninguno en esta configuración base | Adaptación para no añadir otra búsqueda |
| Batch | 16 nominal. Solo reducción técnica 16→8→4 antes del fit si el smoke lo exige y queda cupo global | Adaptación de recursos, sin seleccionar por métricas |
| Guardas | 2 h por ajuste inicial/refinado, 10 GiB RSS, un proceso GPU | #95 |
| Decisión | Argmax de dos logits, empate N, sin tuning de threshold | Adaptación. No llamar probabilidad calibrada al softmax |

El batch efectivo se registra en la configuración del run antes del fit. Las reducciones consumen los dos reintentos globales smoke, no un cupo propio. Si no hay recursos o finitud se registra fallo, sin cambiar frecuencia, ventanas o población. No se asume que el LR guardado en un checkpoint fuera el inicial. Referencia de defaults: [Adam en Keras 2.0.2](https://github.com/keras-team/keras/blob/2.0.2/keras/optimizers.py).

```text
pretrained_weights_policy = pretrained_weights_prohibited
```

No se transfiere ni siquiera el tronco: introduciría transfer learning y entrenamiento externo como otra pregunta. No se modifica el experimento #85 para obtener pesos.

## 6. Cumplimiento práctico/académico y atribución

**R:** LICENSE contiene GPLv3 y los headers permiten GPLv3 o posterior, con autoría de los cinco autores del artículo. El acceso abierto al paper no determina la licencia del código. La publicidad de un repositorio tampoco elimina sus restricciones.

**E/D: MIT del proyecto y regla de integración.** El [LICENSE raíz](../../LICENSE) se ha verificado como MIT. #105 incorpora solo documentación, especificaciones y metadatos propios, sin código ni pesos GPL. Una implementación realmente nueva desde la descripción del método puede mantenerse bajo MIT si no incorpora expresión protegible del código oficial. Si se copia, porta o traduce código GPL, se detendrá su integración hasta revisar licencia y distribución. [Compatibilidad MIT/GPL](https://www.gnu.org/licenses/license-list.html#Expat) no permite distribuir código GPL exclusivamente bajo MIT. Las obligaciones concretas dependen del componente derivado y de su distribución integrada, según [GPLv3](https://www.gnu.org/licenses/gpl-3.0.html), sin concluir automáticamente que deba relicenciarse todo el sistema.

**D: `reimplementation_from_method_description`.** Es científicamente suficiente escribir una implementación propia desde esta especificación de operaciones y diferencias, citando paper y snapshot y usando el repo para verificar detalles. No se copia código, no se traduce línea a línea y no se presenta la ResNet publicada como arquitectura original del TFG. Hoy solo se documenta esa estrategia, no se certifica una implementación inexistente.

| Acción futura | Tratamiento práctico |
|---|---|
| Estudiar código | Permitido por la fuente observada, con citas académicas |
| Reimplementar el método | Código nuevo desde especificación, procedencia documentada. No afirmar independencia jurídica garantizada ni clean room |
| Portar o copiar fragmentos | Reclasificar como `port_of_official_code` o reutilización directa. Un cambio de framework no acredita independencia |
| Redistribuir código derivado | Revisar antes de distribuir, preservar autoría, licencia y avisos de cambios, y cumplir la distribución del código fuente correspondiente exigida por GPL |

La futura revisión comprobará la implementación realmente escrita y su integración con la licencia del proyecto. Si acaba siendo derivada, se documentarán las condiciones correspondientes antes de incorporarla/distribuirla. No se asegura exención de GPL por llamar reimplementación a un port ni se concluye automáticamente que todo el sistema web deba relicenciarse.

**Atribución prevista:** identificar la implementación como adaptación del release de Andreotti et al. (2017), citar DOI, repo y commit, separar autoría de la arquitectura y autoría de la adaptación. No se incluyen código GPL, avisos legales largos, datasets ni checkpoints en estos entregables. Esta es una revisión práctica/académica, no una garantía jurídica definitiva.

## 7. Pipeline propio, gate QRS y comparación

**E:** G1 ya aparece en #95 §6.1 antes de los resultados de #103. **D:** la aportación se formula como pipeline propio reproducible, no nuevo algoritmo clínico. Pregunta: **¿qué valor aporta la irregularidad RR automática frente a G2 en N/AFIB, considerando errores QRS, cobertura por sujeto, indisponibilidad y coste completo?** G2 conserva sus seis estadísticas y su identidad. No equivale a delineación P/QRS/T.

### Gate condicionado, antes de usar G1

Estado: `GATE_QRS_CONDICIONAL`, `threshold_pending_pre_registration`. Responsable: Jorge López Gómez, tarea QRS de Sprint 9, antes de ejecutar el gate confirmatorio y cualquier entrenamiento G1. No depende de abrir test.

Se conserva #95: XQRS WFDB 4.3.1 nuevo por ventana completa, sin pasado/futuro exterior, matching uno a uno con `abs(diff)<36` muestras a 360 Hz. Banda/integración internas y fallback a parámetros por defecto se documentan, no se convierten en filtro global de #104. No se inicializa con picos anotados. TP/FP/FN, Se/PPV/F1, error temporal, fallback y disponibilidad por clase/grupo permanecen previstos.

Antes del gate se preregistran parámetros, mapping de beats incluidos ectópicos y excluidas marcas no beat, IDs/población, bordes, fórmulas/unidades/ddof de G1 y aceptación defendible. Mínimo operacional previsto: tres RR positivos finitos, no umbral fisiológico. Se añaden al diseño errores RR sobre pares consecutivos emparejados y recuento de intervalos divididos/fusionados, sin esconder los fallos. Un piloto necesario se declarará exploratorio, sin presentarlo como validación independiente.

La aceptación final todavía no es numérica y no se inventa un porcentaje. **Si el gate falla, G1 se suspende**, se publica el motivo y se continúa con métodos sin RR. No se mueve ningún sujeto para compensar pérdida de soporte. El control RR ideal es separado, descriptivo y limitado al único cupo #95 de una familia clásica finalista. No hay fallback por ventana del clasificador G1+G2 a RF-G2 sin diseñar y autorizar otro sistema.

### Comparación operacional y ablación condicional

La evaluación operacional conserva las **1.154 ventanas objetivo**, independientemente de fallos QRS/normalización. Abstenciones: FN de la clase real sin FP de otra clase, clases fijas 0/1, sensibilidad AFIB y especificidad N con denominadores completos, confusión 2×3 incluyendo indisponibilidad. Las métricas condicionales son complementarias. Como reconoce #95, la convención no elimina toda ventaja posible de abstenerse.

El RF-G1G2 inicial usa 200 árboles, min_samples_leaf=5, max_features=sqrt, class_weight=balanced calculado en su train efectivo, seed 42 y cuatro hilos. Es el cribado RF ya previsto, no una familia adicional. Train efectivo son las ventanas train elegibles donde G1 automático es disponible, fijadas antes de predicciones. Si no conserva el soporte mínimo de #92/#95, no se ejecuta el fit G1.

1. Si sus IDs de train coinciden exactamente con las 4.165 ventanas del RF-G2 histórico y coincide configuración/procedencia, puede reutilizarse RF-G2 10 s, sin otro fit. Con condiciones iguales, la comparación disponible permite estudiar representación.
2. Si G1 reduce train, la comparación operacional **no aísla el efecto de G1**. Se predeclara `RF-G2_common` frente a `RF-G1G2_common`: mismos IDs de train, hiperparámetros, balanceo, seed y clasificador. El fit G1G2 es el inicial ya realizado, no se repite.
3. `validation_common` son los IDs con G1 disponible, fijados por extracción automática antes de ver aciertos, etiquetas como criterio de selección o errores contra picos anotados. Ambos modelos se evalúan ahí como análisis emparejado condicional. No sustituye la población operacional ni demuestra rendimiento fuera de ese subconjunto.
4. El RF-G2_common adicional consume un refinamiento RF **solo si RF pertenece a las hasta tres familias promovidas** según #95 y queda uno de sus dos ajustes adicionales. Si RF no promociona, queda `paired_ablation_not_executed_under_current_budget`, con comparación operacional y limitación explícitas. No hay fit oculto.

Los IDs/motivos/hashes se registrarán antes de entrenar. Si no coincide el RF histórico no se finge una pareja exacta. Configuraciones refinadas posteriores no sustituyen silenciosamente esta pareja inicial. Ningún análisis condicionado permite escoger el subconjunto favorable ni reinterpretar el bajo rendimiento previo como modelo final.

## 8. Condiciones comunes, métricas y coste

Comunes: fuente, sujetos/grupos y splits, MLII/360 Hz, 10 s, etiquetas/pureza, preparación de entrada #104, población objetivo, evaluador/denominadores, reserva del test y regla de promoción #95. Específicos y preregistrados: representación, transformación intrínseca, arquitectura, optimizer, loss, balanceo, batch, QRS/RR y recursos de parada. Normalizadores/pesos aprendidos se ajustan exclusivamente en el train autorizado de cada run/fold.

Principal macro-F1, complementarias balanced accuracy y precision/recall/F1 por clase, confusión absoluta/normalizada, soporte, cobertura e indisponibilidad por clase/grupo. Sensibilidad AFIB y especificidad N son recalls bajo las reglas completas, no métricas independientes adicionales. Valores no aplicables de grupos monoclase se identifican, no se convierten en cero para promediar.

Se conserva el desempate #95: macro-F1 a 0,005 del máximo, BA a 0,005 del máximo del subconjunto, menor latencia mediana completa, menor tamaño e ID lexicográfico. Seeds 42/43/44 de finalistas se agregan como prescribe #95, sin seleccionar la mejor. No se añaden p-valores por ventanas independientes ni promesas de equivalencia clínica.

Coste: tiempo de pared de entrenamiento, latencia completa mediana/p95, artefacto y transformaciones necesarias, RSS máximo, CUDA asignada/reservada máximas, parámetros, hardware/versiones/threads/batch y determinismo. Inferencia incluye identidad, normalización o QRS/features, transferencias y modelo. Mismo equipo/población, batch 1, diez calentamientos y hasta cien ventanas de desarrollo fijadas sin aciertos. Se separan carga de modelo/datos y espera de adquisición. FLOPs opcionales, solo útiles y reproducibles. No se atribuyen recursos medidos al conteo estático ni a los RF anteriores sin esa evidencia.

## 9. Presupuesto mínimo y reasignación explícita de #95

Se conserva la cota nominal **36 = 6+9+6+4+10+1**. Los dos fits #103 pertenecen al primer bloque de seis. Las 34 unidades nominales restantes no son una bolsa libre.

| Categoría | Cota previa | Cota posterior |
|---|---:|---:|
| Duración/preparación/stride | 6, dos consumidos | 6, sin reabrir decisiones congeladas |
| Cribado | 9: siete principales, Dummy, PatchTST opcional | 9: siete principales, Dummy, Andreotti |
| Refinamiento | 6: hasta tres familias, dos variantes por familia | 6, incluye el RF-G2_common condicional si se habilita |
| Seeds finalistas | 4: dos configuraciones, 43/44 | 4 compartidos |
| Controles por sujeto | 10: cinco por finalista | 10 compartidos |
| RR ideal | 1 | 1 descriptivo y condicionado |

**D:** el único cribado y el único smoke opcionales de PatchTST se reasignan a Andreotti. PatchTST queda inactivo. TST y los otros seis principales se conservan. Su posible alternativa por problemas de recursos necesitaría revisión explícita, no reactivación automática. Se mantienen nueve smoke iniciales y dos reintentos globales, hasta once invocaciones, dos configuraciones QRS y hasta dos reajustes train+validation posteriores al freeze.

Andreotti: **un fit base seed 42 y cero refinamientos por defecto**. Solo si promociona: dos seeds adicionales y cinco controles por sujeto. Máximo condicional anterior al freeze del método: **ocho**, dentro de los cupos compartidos. Un reajuste train+validation si es finalista, dentro de los dos posteriores. No se reservan diez fits ni se suma otro bloque de ocho a 36. Fallos/reintentos consumen su categoría y los smoke tienen contabilidad técnica separada.

El RF-G1G2 usa su cribado RF existente. Reutilizar RF-G2 #103 cuesta cero. El RF-G2_common condicional cuesta como máximo un refinamiento RF, sin seeds/controles independientes ni búsqueda propia. Los controles por sujeto se ejecutan después de seleccionar, con parámetros fijos y sin early stopping sobre el sujeto evaluado. La receta temporal permanece congelada.

La única modificación de [#95 §9.3](issue_95_candidatos_entorno_ritmos.md) registra esa reasignación. Los manifiestos históricos de #103 conservan hashes de la revisión de #95 utilizada entonces. No se reescriben para apuntar a esta adenda: su validación histórica debe contrastar aquella revisión del commit correspondiente, no exigir que el documento actual siga teniendo el hash anterior. No se reejecuta el runner de #103.

## 10. Limitaciones y condiciones posteriores

- Solo ocho grupos y dos aportantes AFIB en validation, con 126/135 ventanas AFIB de 203. Miles de ventanas no equivalen a miles de pacientes.
- La disponibilidad G1 puede reducir soporte, especialmente el grupo train 222. No se compensa moviendo sujetos.
- La métrica de ventanas puras no acredita clasificación de transiciones ni detección temporal continua completa.
- El release no queda asociado a una cifra concreta del paper. El cambio de frecuencia y los bordes pueden afectar al aprendizaje.
- El smoke y las verificaciones futuras de topología, serialización y recursos preceden al fit. Un fallo práctico suspende el candidato o requiere revisión explícita, sin seleccionar otro solo por su nombre.
- Gate QRS, especificación G1 e implementación de evaluación con abstenciones se completan en S9 antes de usar RR.
- La implementación nueva y su procedencia/licencia se revisan antes de distribución. No se acredita transferencia clínica a capturas propias.

Estas condiciones corresponden a la ejecución futura, no a fuentes o decisiones bibliográficas sin resolver. No se afirman resultados todavía inexistentes.

## 11. Auditoría de Definition of Done #105

- [x] Referencia única seleccionada y justificada, con ficha, dependencias y procedimiento de adaptación (§2–5).
- [x] Fuentes primarias, relación oficial, snapshot y licencia verificados (§3–6).
- [x] Reproducción frente a adaptación declarada y variante exacta congelada (§4).
- [x] Preprocessing específico y política de pesos congelados, #104 intacto (§5).
- [x] Segunda referencia decidida sin exigir dos métodos (§2).
- [x] Pipeline propio formulado sin exagerar originalidad (§7).
- [x] Gate QRS condicionado, responsable, momento y acción si falla documentados (§7).
- [x] Comparación operacional y ablación emparejada condicional con cupo definidos (§7 y §9).
- [x] Condiciones comunes, métricas y coste fijados (§8).
- [x] Presupuesto reasignado explícitamente dentro de #95, sin bolsa extra (§9).
- [x] Estrategia de implementación, atribución y condiciones prácticas de licencia documentadas (§6).
- [x] Test reservado y #85/#102/#103/#104/G2 preservados, sin entrenamiento en #105 (§1).

**#105 lista documentalmente para revisión humana y commit/PR.** No significa red reproducida, gate superado o modelo final seleccionado. No se ha realizado ninguna acción remota.
