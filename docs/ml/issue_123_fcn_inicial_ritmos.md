# Issue #123 — FCN inicial para N/AFIB

## Lectura de continuidad — 29/10/2026

El screening original sigue **COMPLETED**, con checkpoint de época 14, macro-F1 validation 0,6959315970858962 y 66/135 AFIB detectadas, ninguna de las nueve de 217. [#139 §§16–21](issue_139_finalistas_estabilidad_freeze.md) añadió las dos seeds y los cinco controles, y eligió este artefacto original para integración experimental con **NO_REFIT_THIS_VERSION**. Esas ejecuciones posteriores no se atribuyen a #123 ni permiten sustituir retrospectivamente su checkpoint por el de la seed más favorable.

[#142 §§22–23](../architecture/issue_142_inferencia_replay_dos_fuentes.md) acreditó cuatro parejas offline/web equivalentes y ocho consumos, conservando las cuatro salidas N y el error AFIB→N de 203/10–20 s. Es evidencia informática, no eficacia clínica ni aprobación del freeze global. El [estado científico del 29/10](estado_ia_ritmos_2026-10-29.md) identifica los pendientes. Se mantiene íntegro el informe original, sin cargar pesos, inferir, entrenar o abrir test.

## Estado y alcance

**Fecha:** 15/10/2026. **Estado técnico:** `ISSUE123_COMPLETED_LOCAL`.

Entrega local completada: un smoke inicial y un fit de cribado, con evaluación, recarga y costes verificados. La revisión y publicación remotas siguen pendientes. No se ha hecho push, PR, merge ni cierre de la issue.

El objetivo es evaluar una primera FCN sobre amplitudes de las ventanas congeladas y compararla con Dummy y RF-G2 históricos. Es independiente del detector QRS. El gate de calidad de #121 es FAIL, G1 permanece suspendido y #122 figura como `NOT_PERFORMED`, sin métricas sustituidas por ceros.

Fuentes de autoridad: [protocolo #92](issue_92_protocolo_ritmos_ecg.md), [candidatos y presupuesto #95](issue_95_candidatos_entorno_ritmos.md), [dataset #103](issue_103_dataset_desarrollo_ritmos.md), [preparación #104](issue_104_preparacion_perfiles_ecg.md), [referencias #109](issue_109_referencias_iniciales_cierre.md), [infraestructura #120](issue_120_preregistro_evaluacion_reproducible.md) y el bloque S9-04 del plan aprobado. El encargo específico de #123 autoriza un smoke inicial y un único intento de cribado bajo sus guardas, sin acciones remotas.

## Diseño y procedencia

La configuración numérica está en [fcn_inicial_v1.json](../../ml/configs/rhythm_v1/fcn_inicial_v1.json). Se implementa en PyTorch desde cero, sin pesos externos. La referencia B05 es Wang, Yan y Oates, *Time Series Classification from Scratch with Deep Neural Networks: A Strong Baseline*, [artículo](https://arxiv.org/abs/1611.06455), [DOI](https://doi.org/10.1109/IJCNN.2017.7966039) y [código de autores](https://github.com/cauchyturing/UCR_Time_Series_Classification_Deep_Learning_Baseline/blob/master/FCN.py). La publicación no valida este benchmark N/AFIB ni su partición por sujetos.

| Elemento | Decisión fijada | Procedencia |
|---|---|---|
| Extractor | Tres bloques Conv1D → BatchNorm → ReLU, canales 128/256/128, kernels 8/5/3 | Arquitectura FCN de Wang |
| Agregación y salida | Promedio temporal global y capa lineal de 128 a 2 logits | Agregación de la FCN y adaptación binaria N/AFIB |
| Adam básico | `lr=0.001`, betas `(0.9, 0.999)` | Configuración básica de la referencia |
| Entrada y comparación | MLII/mV, 360 Hz, 10 s, población común y preparación identidad | #92/#103/#104/#120 |
| Entrenamiento | Seed 42, máximo 60 épocas, paciencia 8, primera época en empate | #95 y S9-04 |
| Normalización, balanceo y detalles de ejecución | Transformación global de train, CE ponderada, tolerancias, batch y determinismo descritos debajo | Concreción de este TFG anterior a resultados nuevos |

La entrada conceptual es `(batch, 3600, 1)` y se permuta internamente a `(batch, 1, 3600)`. Las convoluciones usan stride 1, dilatación 1, grupos 1 y bias. El padding por lado es `(3,4)`, `(2,2)` y `(1,1)`, conservando longitud. BatchNorm usa `eps=1e-5`, momentum 0,1, parámetros afines y estadísticas móviles. La inicialización es Glorot uniforme en convoluciones/cabeza, bias cero y BatchNorm con gamma 1, beta 0, media 0 y varianza 1. El conteo esperado es **264.962 parámetros**, todos entrenables.

Con la convención `k/f_s`, a 360 Hz los kernels de 8, 5 y 3 muestras tienen duraciones de `8/360 s ≈ 0,022222 s = 22,222 ms`, `5/360 s ≈ 0,013889 s = 13,889 ms` y `3/360 s ≈ 0,008333 s = 8,333 ms`, respectivamente. Estas duraciones convencionales de cada kernel se distinguen de la separación temporal entre su primera y última muestra, `(k-1)/f_s`, y del campo receptivo conjunto descrito a continuación. No representan umbrales fisiológicos ni clínicos.

El descriptor convolucional interior abarca **14 muestras**, con offsets `[-6,+7]`. A 360 Hz corresponden a 38,889 ms por la convención `14/fs`, o 36,111 ms entre la primera y última muestra por `13/fs`. El promedio global agrega descriptores de toda la ventana de 10 s. Durante entrenamiento BatchNorm también depende de las estadísticas del batch y del eje temporal. Las 14 muestras describen el soporte convolucional local, no una restricción de toda la dependencia del entrenamiento ni un detector RR.

La transformación intrínseca es `z=(x-mu_train)/max(sigma_train,1e-8 mV)`. Se aprende una única media y desviación de todas las amplitudes de train en `float64`, con `ddof=0`, dentro del intento reservado. Los tensores se convierten a `float32`. Esta escala común conserva las diferencias relativas entre ventanas y evita estimar parámetros con validation. Un train global constante o valores no finitos producen error, sin imputación. Una ventana individual constante no cambia la fórmula ni elimina las exclusiones históricas de calidad. No hay normalización por ventana, remuestreo, filtro nuevo ni augmentación. Los parámetros se conservan con el checkpoint y no modifican la receta común identidad de #104.

Se fija cross entropy ponderada con `w_c=n_train/(2*n_c_train)`, calculada solo con train, y reducción `sum(w_y*CE)/sum(w_y)`. Responde al desequilibrio N/AFIB sin duplicar su corrección mediante oversampling. No hay label smoothing. Adam usa `eps=1e-8`, weight decay 0 y las opciones adicionales explícitas de la configuración. No se usan scheduler, clipping ni AMP. La decisión es argmax de logits, con N en empate. El score AFIB es softmax no calibrado, sin ajuste de umbral.

Se reinician Python, NumPy y PyTorch con seed 42. El barajado de train usa nuevas permutaciones del generador NumPy inicializado a 42. Se fijan cuatro threads CPU, uno interop, cero workers, algoritmos deterministas, TF32 desactivado, `cudnn.benchmark=False` y configuración CUBLAS `:4096:8`. Esto no garantiza identidad binaria entre plataformas distintas.

## Población e integridad

| Población | N | AFIB | Total | Grupos |
|---|---:|---:|---:|---:|
| Train 10 s | 3.883 | 282 | 4.165 | 27 |
| Validation común | 1.019 | 135 | 1.154 | 8 |

Train AFIB contiene 111 ventanas del grupo 201/202, 169 de 210 y 2 de 222. Validation contiene 126 AFIB de 203 y 9 de 217. Por tanto, 203 aporta el 93,33 % de las ventanas AFIB de validation. Las ventanas no son sujetos independientes. 201 y 202 comparten grupo, conservando señales y relojes separados.

El [cargador](../../ml/src/rhythm/fcn_data.py) verifica primero el contrato de #120 y sus fuentes congeladas. Revalida los índices completos y autoriza registro, split y ruta antes de abrir cada array materializado de #103. Comprueba su SHA-256 y decodifica sin pickle. Solo entonces recorta los intervalos semiabiertos de 3.600 muestras, en el orden autorizado. Los arrays históricos no se modifican. No se reconstruye el dataset desde RAW ni se decodifican anotaciones.

X contiene exclusivamente amplitudes. Grupo, etiqueta, registro, ID, tiempo, pureza y anotaciones quedan fuera. Los IDs se conservan para alinear predicciones y evaluación. Las máscaras de disponibilidad G1 no intervienen. Test no se abre para estadísticas, normalización, depuración o selección. #85, #103, #104, #109 y #121 se preservan.

Referencias de integridad acreditadas por el preregistro y la verificación final:

| Referencia | Identidad congelada |
|---|---|
| Contrato canónico #120 | `87f5f14668a167211754f4be03ec0173afcca6598b47de5dc2d59840840e6e4c` |
| Split | `28459b8816b6fd50f7a2c4d0860001f6488f4273b93f7c99b9f814311807af6c` |
| Manifest de construcción #103, SHA de archivo | `22e5a08a7bcd01e95cb4ccd105bc4e886f749cab5c80f28a1a841f31e4841607` |
| Preparación común | `mitbih_mlii_identity_v1/1.0.0/sha256:46785b2f414c9c9403fd3bddf559a496b80d4aeeb5ad1e3e61957780232cda5e` |

La identidad de implementación congelada antes del smoke es `2a79c58d66af0b3f0f8cd1f71b112a24ad7434e67cd4ce57b19ce0d99c69a051`. El SHA-256 del archivo local `preregistration.json` es `91010687555c94ed17e9933f417d3f10473a6a8ea6b85c85ea6fce92edb737af`. Este conserva configuración, cuatro módulos, commit base, índices/IDs, entorno, referencias históricas y ledger anterior. No sustituye las identidades históricas.

## Secuencia autorizada y presupuesto

El [orquestador](../../ml/src/rhythm/fcn_experiment.py) utiliza el ledger común existente `ml/reports/rhythm_v1/sprint09/attempts.json`. No reconstruye el consumo desde cero si falta. El saldo inicial contrastado fue 3/36 fits científicos, QRS 1/2, smoke 0/11 y retries globales 0/2. El saldo efectivo se comprobó antes de las reservas. Las categorías no son intercambiables.

1. Pruebas artificiales, metadatos e integridad, entorno real y GPU disponible para un único entrenamiento.
2. Preregistro de diseño e implementación, copia de las fuentes y del ledger anterior, sin reserva científica.
3. Reserva `technical_smoke` / `FCN_1D` para `issue123_fcn_smoke_01`, batch inicial 16. Hasta **dos minibatches en total**, uno fabricado y el primer batch de train en orden congelado. Normalizador artificial `mu=0, sigma=1` y pesos de loss 1/1. Se comprueban formas, finitud, backward y serialización/recarga, sin evaluar toda validation.
4. Solo ante OOM del smoke, reducción previa al fit `16 → 8 → 4`, con cada retry registrado y ligado al anterior dentro del saldo de los **dos retries globales**, no dos nuevos para #123. Sin cambios de topología o precisión ni selección por métricas.
5. Smoke PASS y batch definitivo acreditados permiten reservar **un único** `screening` / `FCN_1D`, `issue123_fcn_screening_01`. Se crean modelo, optimizer y buffers nuevos y se reinician semillas. El fit no hereda el entrenamiento del smoke.
6. Entrenamiento con máximo 60 épocas. Validation completa se evalúa sin gradientes ni actualización de BatchNorm. Mejora estricta de macro-F1 operacional global guarda una copia del checkpoint. El empate conserva la primera época. Ocho épocas consecutivas sin mejora detienen el fit.
7. Recarga del checkpoint elegido en un proceso limpio, comparación de predicciones y medición de costes. Clases idénticas y scores con `atol=1e-6`, `rtol=1e-5`, fijados antes de medir. Se conservan buffers BatchNorm y transformación.

Los límites son 7.200 s de pared y 10 GiB operativos de RSS por ajuste. La VRAM se mide en la GPU real y no se confunde con ese límite RAM. Pérdida, gradientes o salidas no finitos, OOM, exceso de límites, leakage o identidad incorrecta detienen la ruta, conservando el intento y sus evidencias. No hay retry automático de fit ni reducción de batch durante el ajuste. Una ejecución interrumpida no libera cupo.

Early stopping normal, alcanzar 60 épocas o no superar Dummy no constituyen por sí mismos un fallo técnico. Un resultado pobre válido se conserva. Este trabajo no autoriza otro modelo, seed adicional, refinamiento, controles por sujeto ni promoción a finalista.

## Ejecución y resultados observados

Los archivos ejecutados conservan exactamente la identidad preregistrada. Se trabajó en `feat/issue-123-fcn-initial-baseline`, desde `af78924946c48c2a11f246f63217e27bd440290a`. La configuración y los cuatro módulos nuevos se conservaron por sus bytes, sin atribuirlos al commit base que todavía no los contenía.

Cronología del 15/10/2026 en UTC:

| Hito | Hora | Evidencia |
|---|---|---|
| Preregistro sin reserva | 2026-10-15T16:53:35.343805+00:00 | `preregistration.json` |
| issue123_fcn_smoke_01 `RESERVED` | 2026-10-15T16:53:47.856093+00:00 | Ledger común, evento 4 |
| issue123_fcn_smoke_01 `STARTED` | 2026-10-15T16:53:47.861860+00:00 | Ledger común, evento 5 |
| issue123_fcn_smoke_01 `COMPLETED` | 2026-10-15T16:53:49.260786+00:00 | Ledger común, evento 6 |
| issue123_fcn_screening_01 `RESERVED` | 2026-10-15T16:54:09.968316+00:00 | Ledger común, evento 7 |
| issue123_fcn_screening_01 `STARTED` | 2026-10-15T16:54:09.973946+00:00 | Ledger común, evento 8 |
| issue123_fcn_screening_01 `COMPLETED` | 2026-10-15T16:58:45.187974+00:00 | Ledger común, evento 9 |

El smoke hizo exactamente dos minibatches con batch 16, en 1,393302 s. Empleó targets alternos en el fixture y las etiquetas materializadas en el lote train, normalizador artificial y pesos 1/1. Su máximo CUDA asignado fue 455.263.744 bytes. No hubo retries. El proceso siguiente creó el modelo y optimizer de cribado desde cero, con seed 42.

El fit completó **22 épocas**, con **época 14 seleccionada** y ocho épocas posteriores sin mejora. El tiempo de pared fue **235,036626 s**. No se redujo batch, repitió fit ni modificó configuración. La media aprendida fue −0,40324062358276647 mV y la desviación 0,4438291238219716 mV, a partir de las 14.994.000 amplitudes de las 4.165 ventanas train. Estos son resultados del ajuste, no decisiones elegidas después de observar validation.

La curva completa persiste en `curve.json`. Sus valores de selección son:

| Época | Loss train ponderada | Macro-F1 validation | Nuevo mejor | Paciencia |
|---|---:|---:|---|---:|
| 1 | 0.397297 | 0.488161113 | Sí | 0 |
| 2 | 0.308053 | 0.490999979 | Sí | 0 |
| 3 | 0.258512 | 0.448374761 | No | 1 |
| 4 | 0.254228 | 0.473358642 | No | 2 |
| 5 | 0.246669 | 0.496356082 | Sí | 0 |
| 6 | 0.250032 | 0.522683734 | Sí | 0 |
| 7 | 0.236864 | 0.485369816 | No | 1 |
| 8 | 0.197426 | 0.534582047 | Sí | 0 |
| 9 | 0.218263 | 0.503049348 | No | 1 |
| 10 | 0.211647 | 0.543515854 | Sí | 0 |
| 11 | 0.178200 | 0.585680464 | Sí | 0 |
| 12 | 0.168261 | 0.551430731 | No | 1 |
| 13 | 0.199759 | 0.605602529 | Sí | 0 |
| 14 | 0.157875 | 0.695931597 | Sí | 0 |
| 15 | 0.207828 | 0.595446120 | No | 1 |
| 16 | 0.144030 | 0.649639469 | No | 2 |
| 17 | 0.134456 | 0.600194013 | No | 3 |
| 18 | 0.125939 | 0.631012890 | No | 4 |
| 19 | 0.127244 | 0.595560748 | No | 5 |
| 20 | 0.110100 | 0.625312024 | No | 6 |
| 21 | 0.126665 | 0.607230397 | No | 7 |
| 22 | 0.115947 | 0.596044748 | No | 8 |

Se evaluó la población completa de 1.154 ventanas, sin descartar fallos o grupos. Las columnas de confusión son N, AFIB y `unavailable`, con filas N y AFIB. La cobertura FCN es **1.154/1.154, 100 %**, con cero indisponibles y sin motivos de abstención registrados.

| Referencia | Confusión operacional 2×3 | Macro-F1 | Balanced accuracy | Recall AFIB |
|---|---|---:|---:|---:|
| Dummy #109 | `[[1019,0,0],[135,0,0]]` | 0,4689369535204786 | 0,5 | 0 |
| RF-G2 10 s #103 | `[[974,45,0],[134,1,0]]` | 0,463446817684753 | 0,48162323265365464 | 0,007407407407407408 |
| FCN, época 14 | `[[937,82,0],[69,66,0]]` | 0,6959315970858962 | 0,7042089194199106 | 0,4888888888888889 |
| RF-G1G2 #122 | `NOT_PERFORMED`, G1 suspendido | NA | NA | NA |

La especificidad operacional N es **0,9195289499509323**. Las referencias se contrastaron desde predicciones históricas persistidas con identidad verificada, sin cargar ni ejecutar sus modelos. No se cambió umbral ni se seleccionó otro subconjunto.

| Clase | Soporte | Precisión | Recall | F1 |
|---|---:|---:|---:|---:|
| N | 1019 | 0.931411531 | 0.919528950 | 0.925432099 |
| AFIB | 135 | 0.445945946 | 0.488888889 | 0.466431095 |

Desglose por grupo, siempre con cobertura 100 %. NA significa que falta soporte de la clase correspondiente, no cero:

| Grupo | N | AFIB | N→N | N→AFIB | AFIB→N | AFIB→AFIB | Recall AFIB | Especificidad N |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 108 | 179 | 0 | 98 | 81 | 0 | 0 | NA | 0.547486 |
| 116 | 179 | 0 | 179 | 0 | 0 | 0 | NA | 1.000000 |
| 118 | 179 | 0 | 179 | 0 | 0 | 0 | NA | 1.000000 |
| 203 | 0 | 126 | 0 | 0 | 60 | 66 | 0.523810 | NA |
| 209 | 161 | 0 | 161 | 0 | 0 | 0 | NA | 1.000000 |
| 212 | 179 | 0 | 179 | 0 | 0 | 0 | NA | 1.000000 |
| 217 | 0 | 9 | 0 | 0 | 9 | 0 | 0.000000 | NA |
| 233 | 142 | 0 | 141 | 1 | 0 | 0 | NA | 0.992958 |

Cada grupo de esta población tiene una sola clase de referencia. Conforme a #120, su macro-F1 y balanced accuracy binarias son NA. El JSON conserva además precisión, recall, F1 y soporte por clase y grupo.

**Límites:** se detectan 66/135 AFIB, todas del grupo 203. Quedan 60/126 AFIB sin detectar en 203 y 9/9 en 217. De los 82 falsos positivos, 81 pertenecen a 108 y uno a 233. La diferencia respecto a los baselines es descriptiva y no demuestra generalización entre sujetos. Validation ha elegido la época, por lo que no es una evaluación final independiente. La sensibilidad AFIB es inferior al 50 %, hay concentración por grupo y no existe validación clínica ni evaluación de transferencia a A0/ADC propio. No se ha promovido un finalista ni abierto test.

La recarga en otro proceso conserva pesos y buffers BatchNorm. Las clases son idénticas y la diferencia máxima de scores es **0,0**, dentro de las tolerancias preregistradas. `--verify-only` vuelve a calcular métricas desde esas predicciones guardadas y verifica costes desde observaciones, sin nuevos forwards.

## Costes, presupuesto y evidencias

Entorno observado: Python 3.12.3, PyTorch 2.10.0+cu128, NumPy 2.4.4, psutil 7.2.2, AMD Ryzen 7 5800H y NVIDIA RTX 3060 Laptop GPU. CUDA runtime 12.8, controlador cargado 595.91.07, cuatro threads y batch train 16. La GPU declaró 6.088.359.936 bytes totales y 5.949.751.296 libres en el preflight. `fuser` no observó otros usuarios del dispositivo en las comprobaciones previas.

NVML no inicializó por discrepancia entre la biblioteca 595.99 y el controlador cargado. Se conserva ese diagnóstico. El acceso directo CUDA de PyTorch, el smoke, el fit y la recarga sí funcionaron. No se cambiaron drivers, bibliotecas o entornos. Esto no equivale a certificar un entorno NVML reparado.

El [registro de costes](../../ml/src/rhythm/fcn_costs.py) aplicó la política #120, diez calentamientos y cien IDs prefijados, batch 1, sin fallos. La latencia incluye validaciones de la entrada/receta, normalización, transferencias necesarias y predictor, con sincronización CUDA. Excluye carga inicial/disco, adquisición y entrenamiento.

| Medida | Valor observado | Alcance |
|---|---:|---|
| Pared del fit | 235.036626 | s, carga y ajuste hasta cierre del bucle |
| CPU del proceso fit | 234.656094 | s, tiempo CPU, no suma adicional de pared |
| Carga y hashes de desarrollo | 1.782531 | s, dentro del fit |
| Estimación del normalizador | 0.128542 | s, dentro del fit |
| Entrenamiento por épocas | 216.001687 | s, dentro del fit |
| Validation por épocas | 16.715853 | s, dentro del fit |
| Selección/persistencia de mejor checkpoint | 0.175156 | s, dentro del fit |
| Carga del modelo final | 0.019778 | s, proceso de recarga |
| Carga de validation final | 0.679057 | s, fuera de latencia |
| Evaluación de recarga | 1.048100 | s, fuera de latencia |
| CPU de finalización | 2.447289 | s, proceso de recarga/costes |
| Mediana de latencia | 1.066891 | ms por ventana de 10 s, batch 1 |
| p95 de latencia | 1.125165 | ms, cuantil lineal de las 100 observaciones |
| Latencia total de 100 llamadas | 0.107191334 | s, tiempos medidos y no extrapolados |
| Preparación de 100 llamadas | 0.004015988 | s, tiempos medidos y no extrapolados |
| Transferencia de 100 llamadas | 0.011727095 | s, tiempos medidos y no extrapolados |
| Predictor de 100 llamadas | 0.088264368 | s, tiempos medidos y no extrapolados |
| `cuda_peak_allocated_bytes` | 455033856 | bytes |
| `cuda_peak_reserved_bytes` | 538968064 | bytes |
| `deployment_artifacts_size_bytes` | 1094761 | bytes |
| `model_only_size_bytes` | 1071262 | bytes |
| `process_peak_RSS_bytes` | 1606557696 | bytes |

RSS y máximos CUDA corresponden al máximo entre fit y finalización, sin sumar procesos sucesivos. El smoke se registra por separado. La latencia total se mide independientemente de sus subfases, incluye sus guardas y no se reconstruye sumándolas. G1/G2 son etapas no aplicables, no tiempos cero. Los 264.962 parámetros son entrenables. El tamaño de checkpoint incluye el contenedor serializado y su transformación, y el paquete de despliegue cuenta únicamente los archivos explícitos del inventario, no el entorno Python. No se afirma un speedup controlado frente a RF/Dummy.

Contabilidad final y no intercambiable:

| Categoría | Consumido / máximo |
|---|---:|
| `duration_preparation_stride` | 2/6 |
| `finalist_seed_repetitions` | 0/4 |
| `ideal_rr_control` | 0/1 |
| `postfreeze_refit` | 0/2 |
| `qrs_configuration` | 1/2 |
| `refinement` | 0/6 |
| `screening` | 2/9 |
| `subject_controls` | 0/10 |
| `technical_smoke` | 1/11 |

El total pre-freeze es **4/36 fits**: dos RF históricos de duración, un Dummy y esta FCN. El smoke técnico no es un fit de cribado. Los retries globales permanecen **0/2**, y QRS permanece **1/2**. La cadena anterior del ledger y su snapshot histórico son idénticos. #123 añade únicamente un smoke y un cribado. No se declaran horas humanas, que no se deducen de estos tiempos de cómputo.

Los artefactos locales ignored están bajo `ml/reports/rhythm_v1/issue123_fcn_v1/` y `ml/models/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/`. El primero conserva preregistro, copia de cinco fuentes/configuración, históricos derivados sin nuevas predicciones, ledger antes/después y subdirectorios por intento. El intento de cribado conserva `preregistration.json`, `training_finished.json`, `finalization_started.json`, `reload_predictions.json`, `costs.json`, `cost_observations.json` y `result.json`. El segundo contiene `checkpoint.pt`, `transform.json`, `executed_config.json`, `curve.json` y `selected_predictions.json`. `result.json` es el manifiesto de resultados y hashes, anclado en el evento terminal del ledger.

| Artefacto | SHA-256 |
|---|---|
| `fcn_inicial_v1.json` | `e52b2db1ac22d59203ba50a2ea3da7287870d2f0a80c668a4c2550dc0325d241` |
| `fcn_experiment.py` | `cf7e0f59a693426fc1d0e5982a7643d9e7135cbb1e2382878e08fbd93d32f47e` |
| `checkpoint.pt` | `ec14c35675bf5ebd5200d21bdc93820a1e3b1f28b2a557a86f867bdd431cfff5` |
| `transform.json` | `57fb8b4f120fe290ddb1f3198dd875ed2960c7d9862780c2d8cb2c2b710fb4d4` |
| `result.json` | `30a7eee8092804243df5b4fab1c67fb4c6facb3d4fef3cd4fb5f0fec32fb3dd2` |
| `costs.json` | `316c9849aad2f0f75d9b8a82197a587374124041e117eb8d8967e65637348240` |
| `cost_observations.json` | `2e1ae697dc75fcc2dd9b09dc6398ee3c4cc734abe4a33d7e8b9506f7e5e6846e` |

El hash canónico de implementación y todos los hashes de fuentes ejecutadas se verifican contra el preregistro. No se cambió código científico después de medir. Las rutas de artefactos son localizables en la máquina con el desarrollo autorizado, pero no se versionan modelos, señales o resultados individuales.

## Verificación, operación y Definition of Done

Pruebas ejecutadas antes de reservar, con fixtures CPU y sin GPU:

```bash
CUDA_VISIBLE_DEVICES='' .venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_fcn_*.py' -v
CUDA_VISIBLE_DEVICES='' .venv-ritmos/bin/python -B ml/tests/run_issue120_safe_tests.py
```

**79 tests FCN PASS**, distribuidos en modelo 18, datos 21, costes 13, orquestador 20 y entrega 7. **188 regresiones #120 PASS**, cero fallos, errores u omisiones y ninguna apertura prohibida en su arnés. Son tests artificiales, separados del único smoke real. Cubren fórmulas, población/recortes, BN, empate/paciencia, reserva previa, doble invocación, interrupción, escritura fallida, recarga en proceso limpio y recuperación administrativa sin otro fit.

Secuencia científica ya ejecutada, una vez por fase y sin repetir este bloque:

```bash
.venv-ritmos/bin/python -B ml/src/rhythm/fcn_experiment.py --prepare
.venv-ritmos/bin/python -B ml/src/rhythm/fcn_experiment.py --smoke --batch 16
.venv-ritmos/bin/python -B ml/src/rhythm/fcn_experiment.py --fit
.venv-ritmos/bin/python -B ml/src/rhythm/fcn_experiment.py --finalize
```

La recarga autorizada fue `--finalize` en otro proceso. Si la entrega completa ya existe, ese comando verifica lo guardado sin repetir predicciones. Si la finalización quedó incierta antes de producir un resultado completo, se detiene. No hay resume de entrenamiento.

Verificación repetible de lectura, ya superada:

```bash
CUDA_VISIBLE_DEVICES='' .venv-ritmos/bin/python -B ml/src/rhythm/fcn_experiment.py --verify-only
```

Los logs y comprobaciones se concentran en `ml/reports/rhythm_v1/issue123_fcn_v1/validation/`. La revisión de fuentes acredita JSON estricto, AST, UTF-8, enlaces locales y whitespace, incluidos archivos nuevos. Los hashes de #85, RF-G2 10 s y Dummy coinciden con sus referencias históricas. El cargador verifica las fuentes e índices de #120 y solo abre amplitudes de desarrollo autorizadas. No se accede a test ni se cambia su asignación. No se editan archivos preexistentes, memoria, firmware, frontend, backend, entornos o planificación.

| Criterio de aceptación S9-04 | Evidencia | Estado |
|---|---|---|
| Topología y transformaciones comprobadas y fijadas antes del fit, sin atribuir a Wang validación de este benchmark | Configuración, 79 pruebas y preregistro anterior al smoke/fit | PASS |
| Un fit válido produce checkpoint, manifest, hashes y evaluación sobre la población común, sin confundir smoke con fit | `training_finished.json`, `result.json`, checkpoint y recarga exacta | PASS |
| Fallos de recursos/convergencia conservados como fallidos/censurados, sin declarar la familia evaluada ante fallo | Pruebas de fallos/interrupción y ledger, ejecución real completa sin fallos | PASS |
| Métricas, sensibilidad AFIB, indisponibilidad y concentración por grupo acompañan referencias congeladas, sin exigir superioridad | Tablas globales/por clase/grupo y predicciones persistidas | PASS |
| Un único intento base, guardas #95 y preservación de test/#85/duración/split/preparación | Ledger antes/después, verificación de identidades y cuatro fits acumulados | PASS |

**Veredicto:** `ISSUE123_COMPLETED_LOCAL`. La FCN inicial queda evaluada dentro de este benchmark de desarrollo, con límites por grupo y sensibilidad explícitos. La entrega no declara integración web, compatibilidad con A0/ADC propio, cierre remoto o terminación de Sprint 09. #124 y #128 no se han iniciado ni modificado.
