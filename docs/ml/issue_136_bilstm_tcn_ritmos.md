# Issue #136 — BiLSTM y TCN para N/AFIB

> **Estado vigente — 21/10/2026:** véase la sección 17. Smoke BiLSTM **COMPLETED**; screening BiLSTM **FAILED**, con métricas de validation persistidas; costes faltantes **NOT_MEASURED**; TCN **NOT_PERFORMED**; DoD de #136 **PARTIAL**. Las secciones 1–16 conservan los antecedentes según sus fechas.
>
> `--describe` devuelve una descripción estática de la configuración y la implementación. Sus campos sobre intentos y autorizaciones no constituyen un recuento actualizado del ledger ni de las autorizaciones existentes.

## 1. Objetivo y alcance

Etapa autorizada: ingeniería y propuestas de preregistro de dos familias independientes. Base: `develop`, `9a8dc4646655e9eefe7c215631d40c9571a14bb6`; rama `feat/issue-136-bilstm-tcn-ritmos`, creada sin incorporar el commit de #135. Fecha: 20/10/2026.

No se autorizan ni ejecutan smokes formales, fits, predicciones reales, costes científicos, QRS o test. Configuraciones `PROPOSED_PENDING_OPERATOR`; una propuesta identificada no constituye un GO. #135/PR #146 se conservan en su rama; su checkpoint del 22 continúa pendiente. #122 sigue bloqueada. Durante la etapa de ingeniería anterior a la consolidación del 20/10/2026 no se realizaron commit, push o PR. La posterior autorización de integración documental no habilita ciencia ni modifica planificación/memoria.

## 2. Fuentes y decisiones previas

Autoridades: [#92](issue_92_protocolo_ritmos_ecg.md), [#95](issue_95_candidatos_entorno_ritmos.md) §§3–4 y 9–10, [#120](issue_120_preregistro_evaluacion_reproducible.md), [#103](issue_103_dataset_desarrollo_ritmos.md), [#104](issue_104_preparacion_perfiles_ecg.md), [FCN #123](issue_123_fcn_inicial_ritmos.md), [#127](issue_127_svm_rbf_lightgbm_g2.md) y [cierre S09](../sprint/cierreSprint09.md). Se reutilizan componentes sin modificar sus archivos históricos.

Fuentes primarias consultadas el 20/10/2026: [LSTM, PyTorch 2.10](https://docs.pytorch.org/docs/2.10/generated/torch.nn.LSTM.html), [Bai et al., 2018](https://arxiv.org/abs/1803.01271) y [implementación oficial TCN](https://github.com/locuslab/TCN/blob/master/TCN/tcn.py). Implementación propia mínima, sin copiar código externo o añadir dependencias. El diseño recurrente de referencia ya estaba seleccionado en #95. Estas fuentes justifican mecanismos; no acreditan rendimiento N/AFIB de las propuestas.

Ya fijado: dos familias separadas, entrada de ventana completa, estado nuevo por ventana, TCN residual causal con campo receptivo declarado, protocolo de selección, población y presupuesto. No estaban fijados tamaños/capas/dilataciones, agregación, dropout, optimizador ni batch. Las siguientes elecciones son **propuestas explícitas pendientes de aprobación**, no hiperparámetros elegidos mediante resultados o pruebas de recursos.

## 3. Arquitectura BiLSTM propuesta

`(B,3600,1) → LSTM bidireccional, una capa, hidden_size=32 → concatenación de los dos estados h_n finales → Linear(64,2)`.

Sesgos activos, dropout 0, sin proyección ni estado externo. Se concatenan los estados finales de ambos sentidos; el último elemento de `output` no es un sustituto equivalente para el sentido inverso. Estado inicial cero nuevo en cada llamada. Matrices completas Xavier uniforme y todos los sesgos cero, incluido forget; no se afirma inicialización ortogonal por puerta. Conteo estático y por construcción: **9.090 parámetros entrenables**.

Justificación de la propuesta: representante secuencial compacto, una sola receta base y menor complejidad que una pila profunda ante pocos sujetos. No constituye una garantía de memoria, convergencia o sensibilidad AFIB. La dirección inversa usa posiciones posteriores **dentro** de la ventana cerrada; no es causal muestra a muestra. Necesita completar 10 s antes de decidir, además de transporte, colas y cómputo; el tiempo de forward no es toda la latencia de la aplicación.

## 4. Arquitectura TCN propuesta y causalidad

Diez bloques residuales de 32 canales, dos Conv1D por bloque, kernel 3, stride 1 y dilataciones `1,2,4,8,16,32,64,128,256,512`. Cada convolución añade únicamente `(k−1)*d` ceros a la izquierda y conserva L. ReLU y dropout 0,1 tras cada convolución; proyección residual 1×1 solo al cambiar canales. Sin BatchNorm ni normalización sobre tiempo o batch. Agregación media de toda la ventana y Linear(32,2). Xavier uniforme y sesgos cero. **59.234 parámetros entrenables** por cálculo y construcción.

Campo receptivo teórico de una posición final de la pila: `R=1+2*(k−1)*(2^b−1)=4093` muestras. A 360 Hz son aproximadamente 11,369 s de extensión expresada por número de muestras, o 11,367 s entre extremos. El dato disponible sigue siendo solo la ventana de 3.600 muestras: el soporte adicional procede de ceros de arquitectura, nunca contexto exterior ni relleno de pérdidas. R no es una duración fisiológica mínima ni garantiza dependencia numérica de cada muestra.

Las features en posición t no usan muestras posteriores a t. La cabeza media combina la ventana completa; por tanto, la causalidad de la pila no permite emitir antes del cierre de 10 s. La ausencia de estadísticas temporales evita introducir futuro a través de una normalización durante train. Se prueban perturbaciones de sufijos, longitud y alcance por gradiente con fixtures cortos.

Adaptaciones respecto al código oficial de Bai: canales/profundidad/kernel fijados aquí, media y cabeza de ventana, sin weight normalization y con inicialización Xavier en lugar de su inicialización normal. No se presenta como reproducción literal de su benchmark ni como validación ECG publicada. La propuesta cubre el soporte de la ventana con una red pequeña, con riesgo de padding y tiempo/memoria todavía no medidos a escala científica.

## 5. Datos, preparación y ausencia de leakage

MIT-BIH original, N=0/AFIB=1, MLII por nombre, amplitudes físicas mV, 360 Hz y 10 s/3.600 muestras. Split, stride, pureza y ventanas completas congelados. 201/202 comparten sujeto/partición con registros y relojes separados. La representación solo contiene amplitudes `(B,L,1)`, convertidas a float32 sin reescalar, normalizar, imputar o regenerar datos. Ni IDs, grupos, anotaciones ni etiquetas entran en X.

Train documentado: **4.165 = 3.883 N + 282 AFIB**; validation: **1.154 = 1.019 N + 135 AFIB**. Los parámetros del modelo y los pesos de clase se aprenden solo del train efectivo. Validation interviene en checkpoint/parada; no es evaluación independiente. No se impone el normalizador aprendido por la FCN. NaN, Inf, metadatos como entrada y conversión no finita se rechazan explícitamente.

El lector de desarrollo existente verifica contrato #120, fuentes congeladas, particiones, IDs/orden y población antes de amplitudes; la futura ejecución lo invoca solo después de validar su autorización. Las etiquetas y grupos se enlazan además en el hash propio de población, sin convertirlos en features. En esta etapa no se ejecuta el lector real.

## 6. Recetas independientes y parámetros propuestos

| Decisión | BiLSTM | TCN | Procedencia / aprobación |
|---|---|---|---|
| Arquitectura | §3 | §4 | Propuestas numéricas pendientes |
| Entrada | Identidad y float32 | Identidad y float32 | Preparación #104 y este contrato |
| Pérdida | Cross-entropy ponderada | Igual | Pesos `n_train/(2*n_clase_train)`; sin oversampling ni doble balance |
| Optimizador | Adam, lr=0,001 | Igual | Propuesta; opciones explícitas reutilizadas de #123: betas 0,9/0,999, eps 1e−8, decay 0, foreach/fused desactivados |
| Batch | 16 | 16 | Propuesto, no medido ni reducible automáticamente |
| Inicialización | §3, seed 42 | §4, seed 42 | Estado científico nuevo; nunca pesos del smoke |
| Selección | Máximo 60 épocas, patience 8 | Igual | #95; primer máximo exacto de macro-F1 de validation |
| Salida | Dos logits; argmax, empate N | Igual | Softmax AFIB no calibrado; sin tuning de threshold |

No se añaden variantes ni reintentos al no conocer el rendimiento. Cada familia tiene configuración, IDs, preregistro, checkpoint, salida y evaluación propios. Una futura autorización debe aprobar su configuración/implementación exactas y un único intento, no las cuatro campañas de forma implícita.

## 7. Implementación y reutilización

- `sequence_models.py`: módulos puros BiLSTM/TCN y fábrica; sin datos o campañas al importar.
- `sequence_preregistration.py`: propuestas, validación estricta, transformación identidad, hashes y permisos separados por intento.
- `sequence_training.py`: entrenamiento común, selección, inferencia y checkpoint estricto, probado con CPU artificial.
- `sequence_experiment.py`: orquestador futuro, gates previos, workers supervisados, persistencia y recuperación sin refit.
- Dos JSON independientes: `bilstm_inicial_v1.json` y `tcn_inicial_v1.json`.
- Tres suites propias y `run_issue136_safe_tests.py`: arnés protector y regresiones pertinentes.

Se reutilizan #120 (evaluación, identidades, ledger y contrato de costes), `fcn_data` (lector autorizado), helpers puros de `fcn_model` (determinismo, pérdida, balance y scores), selección/persistencia de `fcn_experiment`, medición de `fcn_costs` con contexto de familia explícito y supervisión/recuperación `spawn` de #127. No se refactorizan esas fuentes ni se crea otra implementación de métricas o ledger.

Inventario de entrega: **11 archivos nuevos**, cero archivos históricos modificados. Además de las configuraciones, los cuatro módulos runtime y el presente informe, las pruebas son [modelos](../../ml/tests/test_sequence_models.py), [preregistro](../../ml/tests/test_sequence_preregistration.py), [entrenamiento/orquestación](../../ml/tests/test_sequence_experiment.py) y [arnés protegido](../../ml/tests/run_issue136_safe_tests.py). No se añaden dependencias ni se descargan pesos. El código es propio; las referencias de §2 se atribuyen como fuentes de arquitectura, sin copiar su implementación.

La adaptación local de procedencia de costes sustituye únicamente los textos FCN heredados por la familia real, sobre una copia profunda y revalidando #120. No altera mediciones, unidades, IDs, estados, observaciones o resultados históricos. Las fases de carga, ajuste/selección y latencia residente se conservan separadas; batch 1 incluye preparación identidad, transferencias y modelo con sincronización. No incluye adquisición de la ventana, colas, red o interfaz web, ni equivale a solo forward. No se ejecutan estas mediciones durante ingeniería.

## 8. Pruebas de ingeniería

Comando de verificación conjunta protegida:

```bash
.venv-ritmos/bin/python -B ml/tests/run_issue136_safe_tests.py
```

**Resultado final tras revisión focalizada: 192 pruebas únicas PASS; cero fallos, errores u omisiones.** Salida 0. Distribución:

| Suite | Pruebas |
|---|---:|
| `test_attempt_ledger` | 45 |
| `test_cost_protocol` | 31 |
| `test_operational_evaluation` | 29 |
| `test_sequence_experiment` | 49 |
| `test_sequence_models` | 26 |
| `test_sequence_preregistration` | 12 |

Guardas finales: cero metadata real abierta, cero operaciones prohibidas, cero consultas/inicialización CUDA y cero forwards formales; tres procesos `spawn` artificiales protegidos. No se acumulan las ejecuciones anteriores como pruebas adicionales.

Logs locales temporales, consultados en lectura tras la ejecución:

```text
/tmp/issue136_focal_review_20261020/safe_tests_final_stderr.log
SHA-256 c5c300bcbee2c00e75204ee1e9e46baf85af1f99c55c02ec97834a7ca693e308
/tmp/issue136_focal_review_20261020/safe_tests_final_stdout.log
SHA-256 4e249766e9a86d09a951247cb1188489d268cd748f62c6750efd74efeeb9f953
```

El arnés definitivo, SHA-256 `6154371c827f3ad5eb6945e2616e14d68d19d6a3c1ba7fa3341b5b63f1deedc7`, coincide con el ejecutado. Los logs TMP no sustituyen una evidencia científica ni un CI remoto; podrían desaparecer al limpiar temporales. El arnés instala las guardas heredadas antes de importar modelos/suites y en los procesos `spawn`. Niega toda la metadata/datos reales de `ml/data`, informes/modelos reales, autorizaciones operativas, escrituras del repositorio, CUDA y forwards formales de 3.600 muestras. Las serializaciones, entrenamientos cortos y ledgers ficticios quedan limitados a su directorio temporal propio. Los formatos científicos temporales contienen únicamente fixtures fabricados.

Cobertura relevante: shapes/dtypes/finitud, gradientes y pérdida ponderada, semilla e inicialización, ausencia de estado entre llamadas/lotes, causalidad de prefijos TCN en train/eval, longitud y campo receptivo por gradiente, recarga estricta, rechazo de checkpoints corruptos o de otra familia/población, pesos aprendidos solo con train, primer máximo y patience, autorizaciones incompletas/cruzadas, ledger cambiado, discrepancias de contrato, rutas/alias, exclusión entre familias, recuperación y fallos `spawn`, no sobrescritura de evidencia y compatibilidad con evaluación/ledger/costes #120. Los casos de datos ausentes o fallidos conservan errores/`unavailable`; no los convierten en predicciones N o métricas cero.

Comprobaciones parciales previas realmente ejecutadas: 20 pruebas de modelos y 12 de preregistro. Están incluidas en la batería conjunta; no se suman otra vez. Las corridas de 167, 170 y 177 pruebas fueron satisfactorias sobre revisiones anteriores: no sustituyen la verificación de las fuentes finales. Ninguna de estas cifras son horas trabajadas o resultados de CI remoto.

Defectos localizados y corregidos con evidencia artificial: identidad de población que inicialmente solo enlazaba IDs (ahora incluye etiqueta/grupo/partición); uso relativo incompatible con el helper histórico de rutas ignoradas (ahora recibe rutas absolutas comprobadas); recuperación sin el mismo bloqueo de campaña y posibles artefactos huérfanos antes de reserva. La revisión independiente también identificó la confusión entre procesos gráficos de Xorg y campañas CUDA y las procedencias FCN heredadas por el recolector de costes; sus regresiones y correcciones se incluyen en la comprobación final. No se modifican helpers históricos para resolverlos.

No se han ejecutado smokes oficiales, fits reales, forward de producción, prueba de viabilidad en CUDA, lectura de población real o medición científica de rendimiento/latencia. Los fixtures cortos CPU validan software; no acreditan generalización N/AFIB ni memoria/tiempo a longitud completa. La recuperación artificial prueba persistencia y ausencia de reejecución, no la recuperación de una campaña científica ya existente de #136.

## 9. Recursos y preflight técnico

Los tests son CPU; no se ejecuta un forward formal de 3.600 muestras, sondeo CUDA, benchmark o prueba de carga. Construir las arquitecturas permite comprobar parámetros, no medir VRAM. El entorno existente de ritmos se conserva, sin instalaciones.

Antes de cada intento futuro: mínimo 4 GiB RAM disponible y 4 GiB VRAM libre, GPU utilizable, cuatro hilos CPU, RSS máximo 10 GiB y pared máxima 7.200 s por ajuste. El mínimo de VRAM es una guarda propuesta, no una estimación de la memoria necesaria ni garantía de que quepa el modelo. Una campaña GPU y un escritor de ledger a la vez; sin retries automáticos. La disponibilidad actual para campañas completas no queda acreditada por esta ingeniería. El sondeo del 20/10 registrado en #135 y la operación CUDA mínima aportada por el autor son antecedentes, no un preflight del futuro fit.

El mutex cooperativo común es `ml/reports/rhythm_v1/sprint09/.campaign.lock`, junto al ledger canónico. Se mantiene durante ejecución y recuperación de #136 y debe ser el mismo en futuros runners #137/#138/#139; sus rutas de resultados/autorizaciones siguen separadas. Antes de reservar o recuperar se rechazan otros intentos cuyo último estado sea `RESERVED` o `STARTED`. Esto no fusiona contabilidad ni terminaliza intentos ajenos. Los locks de escritura del ledger protegen cada append, no toda una campaña. La adopción por los futuros runners todavía inexistentes es **NO_VERIFICADA**: ni el snapshot ni un sondeo de GPU sustituyen esa cooperación atómica.

La comprobación de ocupación distingue cómputo de visualización gráfica y falla si no puede verificarse. El worker vuelve a comprobar dispositivo/UUID, API CUDA, recursos, fuentes, autorización y población antes de amplitudes. El inventario distingue expresamente API disponible de operación aritmética/forward: no declara verificada una operación numérica que no ejecuta. El smoke futuro es el que probará forward/backward formales. Un fallo posterior a reserva conserva el consumo. Un runner que no respete el mutex común puede arrancar después del sondeo o de la comprobación del ledger; no se garantiza exclusión frente a ese software. Los límites del supervisor y la prohibición operativa de concurrencia siguen siendo necesarios.

## 10. Presupuesto y consumos

Base documental S09: **6/36 fits**, screening **4/9**, smokes **4/11**, retries **0/2** (subcupo) y QRS **1/2**. Ledger común antes de esta etapa: 24 eventos, SHA-256 `75ea7ccee26ce99b4752e3b419750892096844f41a7bc5537993834e26f41df3`. No se reserva ni se actualiza en #136 etapa A.

Verificación de cierre de esta etapa: el ledger conserva **53.078 bytes y exactamente el mismo SHA-256**. Consumo nuevo de #136: **0 fits, 0 screening, 0 smokes, 0 retries y 0 QRS**. No existen las carpetas operativas de las dos familias ni la autorización real de campaña; los cinco destinos previstos están ignorados por Git. Los checkpoints unitarios solo existieron en TMP artificial.

Máximo propio: un smoke initial y un screening por familia. Escenario futuro de solo estas dos campañas base: 8/36 fits, 6/9 screening y 6/11 smokes. No incluye otras issues, controles ni variantes y no constituye saldo actual. Los ensayos unitarios de CPU fabricada no son los smokes formales de #95.

## 11. Gates y autorizaciones pendientes

### Identidades y alcance del permiso

| Identidad | SHA-256 |
|---|---|
| Configuración BiLSTM, canónica | `edfd9cde2e44d7a7ceaccafb2a604cc769ed26a4726d3bfb37fd656945525e9a` |
| Archivo JSON BiLSTM, bytes | `fdcd028f5cebda45425a67e224501a3d46138f0aa7480eaff4301f1110f0f7e5` |
| Configuración TCN, canónica | `043b223cc6add6127a00aa8477faa40de1e708d0eef749c9eaa2d69bf62b0d45` |
| Archivo JSON TCN, bytes | `f3c06b84c7329a1f0c91602052b18e2d4c0a437f3008bf4d3dd23013380ef196` |
| Implementación runtime conjunta | `8571840f055aa9d894fd2e8731788dcd67f1c81eeef444e8973aff4806012be2` |

Mapa exacto de implementación, ordenado por ruta:

| Archivo | SHA-256 de sus bytes |
|---|---|
| `ml/configs/rhythm_v1/bilstm_inicial_v1.json` | `fdcd028f5cebda45425a67e224501a3d46138f0aa7480eaff4301f1110f0f7e5` |
| `ml/configs/rhythm_v1/tcn_inicial_v1.json` | `f3c06b84c7329a1f0c91602052b18e2d4c0a437f3008bf4d3dd23013380ef196` |
| `ml/src/rhythm/attempt_ledger.py` | `e46ded12b0bf50814f580122a23fae6d31fe5c11d87fd1a18141844b08c1974d` |
| `ml/src/rhythm/classical_g2_workflow.py` | `6de4a790263b46254e9ac8be7a49618e9625eb7a250473d63e627e0d1bbff88c` |
| `ml/src/rhythm/cost_protocol.py` | `1c15ad96865545c328ea42880826ec2c43d06073217c9159c8af44ad7a49aeee` |
| `ml/src/rhythm/evaluation_guards.py` | `b60fd7142dccfb8a99cdf90865c4b5eba26970f7b77f80ffd04c26252f99c4c6` |
| `ml/src/rhythm/fcn_costs.py` | `a1128f54a1444a6dec145d1ee68109cfcb3a62941ea7aab14c063fee894bb347` |
| `ml/src/rhythm/fcn_data.py` | `8ff377e978e0a32149504a9e0ba6b4173336cb472b41aa07ccd9f9d5fee1f1f4` |
| `ml/src/rhythm/fcn_experiment.py` | `cf7e0f59a693426fc1d0e5982a7643d9e7135cbb1e2382878e08fbd93d32f47e` |
| `ml/src/rhythm/fcn_model.py` | `42c0079b50f8df9c5b168aebee223f7131dd7049435c4c05ac69cf95a41cdb8a` |
| `ml/src/rhythm/operational_evaluation.py` | `f7a4463c7ed14dbb41fddfc356d6b653f137f81a603ecdee77dc96e3cc0d08a5` |
| `ml/src/rhythm/sequence_experiment.py` | `d68bd27bcf7f33cb68097d1ea1578409921328e9e8461bb04c8f863262833899` |
| `ml/src/rhythm/sequence_models.py` | `c1d1e371e3196ff274336436ed0671f4e9235b99214367b0c634593d8dac1049` |
| `ml/src/rhythm/sequence_preregistration.py` | `66849f970088021829936f7093b0d622045e1a7766654917297b0b63245cea95` |
| `ml/src/rhythm/sequence_training.py` | `ae01588e965132ac830bafc62fc0a100a58dc735e817b74a4c91ad35e616a9fd` |

Fuentes de pruebas y arnés, fuera de la identidad runtime:

| Archivo | SHA-256 |
|---|---|
| `ml/tests/run_issue136_safe_tests.py` | `6154371c827f3ad5eb6945e2616e14d68d19d6a3c1ba7fa3341b5b63f1deedc7` |
| `ml/tests/test_sequence_experiment.py` | `12ac2e04b5cec974b0d36aaa8d659cd0bb0db646af62bda703507ebe13896c18` |
| `ml/tests/test_sequence_models.py` | `ebb44224be8893ff5a0266ea4671fa051197ae85e019e3895b34baaa62cdf8b9` |
| `ml/tests/test_sequence_preregistration.py` | `1ce526c07e37b52dc71a293a7152c932f990e4d9e1e9776eea4a74e11a237ed3` |

El hash de configuración es canónico, excluyendo su campo `config_hash`; el SHA-256 de archivo identifica sus bytes. La implementación se identifica por el hash canónico de un mapa de 15 archivos: las dos configuraciones, los cuatro módulos nuevos y los nueve módulos históricos utilizados directamente. Los hashes individuales se consignan junto a esa identidad. Los JSON permanecen `PROPOSED_PENDING_OPERATOR`: aprobar una receta no modifica silenciosamente sus bytes; un futuro GO operativo separado debe enlazar su hash.

No se crea ninguna autorización real ni se ejecuta el runner científico. Los permisos se depositarían, solo tras aprobación individual, en archivos diferentes bajo `ml/reports/rhythm_v1/issue136_campaign_v1/authorizations/`; no se publican en Git. Cada uno exige operador, familia, tipo, ID, configuración, implementación y snapshot de ledger exactos, acceso solo a desarrollo y aprobación expresa de costes si corresponde. El sello de intento se crea una vez y no se sobrescribe.

El screening requiere smoke `COMPLETED` válido de su misma familia, receta, código, entrada y población; no basta un archivo que declare PASS. La recuperación valida las evidencias y el ledger, toma el bloqueo de campaña y no ejecuta workers, modelos ni nuevas predicciones. Puede publicar evidencia administrativa y terminalizar un intento incompleto mediante `reconcile`: no es una operación estrictamente de solo lectura. Si falta evidencia suficiente se conserva el fallo o se bloquea la recuperación; nunca se reconstruye entrenando.

### Cuatro intentos previstos, sin solicitud de GO en esta revisión

No se solicita ni crea autorización operativa durante la revisión focalizada. Las siguientes invocaciones conservan el plan preparatorio anterior; no habilitan su ejecución ni piden su aprobación en esta entrega.

**1. Smoke BiLSTM — pendiente de GO.** ID `issue136_bilstm_smoke_01`, configuración BiLSTM identificada arriba, misma implementación final. Propósito: dos minibatches técnicos prefijados, uno artificial y los primeros 16 IDs de train en su orden congelado; una actualización por caso, finitud, memoria y recarga. Se permite metadata de desarrollo para verificar identidades; no amplitudes de validation ni test. Consume un `technical_smoke/initial` incluso si falla. Desde la base actual pasaría a 5/11 smokes; fits 6/36 y screening 4/9 permanecen. Evidencia: sello, preregistro, `smoke.json`, dos checkpoints técnicos, inventario, telemetría y estado terminal en ledger. No representa estimación de rendimiento.

```bash
.venv-ritmos/bin/python -B ml/src/rhythm/sequence_experiment.py --family bilstm --kind smoke --authorization ml/reports/rhythm_v1/issue136_campaign_v1/authorizations/issue136_bilstm_smoke_01.json --ledger-sha256 75ea7ccee26ce99b4752e3b419750892096844f41a7bc5537993834e26f41df3 --execute
```

Este comando no se ha ejecutado. Solo sería utilizable tras crear su autorización aprobada y verificar que ese snapshot sigue siendo el vigente; si ha cambiado, se requiere revisar el permiso, no sustituir su hash durante la ejecución.

**2. Screening BiLSTM — pendiente de GO y de smoke.** ID `issue136_bilstm_screening_01`, misma configuración/implementación. Entrenamiento nuevo exclusivamente con las 4.165 ventanas train, seed 42, batch 16, máximo 60 épocas y patience 8. Validation completa de 1.154 ventanas para seleccionar checkpoint, recarga y evaluación operacional/por grupo. Autorizar expresamente también diez calentamientos y 100 llamadas batch 1 sobre IDs de validation prefijados por #120, sin repetirlos en recuperación. Consume un screening y un fit pre-freeze. Si lo anterior acaba legalmente y no hay otras reservas: 7/36 fits, 5/9 screening y 5/11 smokes. Evidencia: checkpoint cargable, receta ejecutada, curva, predicciones seleccionadas/recargadas, métricas, costes/observaciones, inventario y supervisor. La comparación histórica se redactará después desde persistidos, sin inferencia con modelos anteriores.

```bash
.venv-ritmos/bin/python -B ml/src/rhythm/sequence_experiment.py --family bilstm --kind screening --authorization ml/reports/rhythm_v1/issue136_campaign_v1/authorizations/issue136_bilstm_screening_01.json --ledger-sha256 <SHA_LEDGER_APROBADO_TRAS_SMOKE_BILSTM> --execute
```

**3. Smoke TCN — pendiente de GO independiente.** ID `issue136_tcn_smoke_01`, configuración TCN e implementación final identificadas arriba. Dos minibatches y la misma frontera técnica/lectura del smoke BiLSTM, inicializados con pesos propios TCN. No reutiliza el smoke recurrente. Consume su propio `technical_smoke/initial`. En el orden ilustrado y sin otras reservas: 6/11 smokes, 7/36 fits y 5/9 screening. Evidencias técnicas separadas en las carpetas de TCN.

```bash
.venv-ritmos/bin/python -B ml/src/rhythm/sequence_experiment.py --family tcn --kind smoke --authorization ml/reports/rhythm_v1/issue136_campaign_v1/authorizations/issue136_tcn_smoke_01.json --ledger-sha256 <SHA_LEDGER_APROBADO_ANTES_SMOKE_TCN> --execute
```

**4. Screening TCN — pendiente de GO y de su smoke.** ID `issue136_tcn_screening_01`, configuración TCN/implementación indicadas arriba. Misma población, política de selección y frontera de evaluación/costes que el screening BiLSTM, con entrenamiento, checkpoint, presupuesto y resultado TCN independientes. Exige aprobación propia de las inferencias/calentamientos de costes. En el escenario de cuatro intentos válidos sin otros consumos: 8/36 fits, 6/9 screening y 6/11 smokes. No habilita controles, refinamientos ni finalistas de #139.

```bash
.venv-ritmos/bin/python -B ml/src/rhythm/sequence_experiment.py --family tcn --kind screening --authorization ml/reports/rhythm_v1/issue136_campaign_v1/authorizations/issue136_tcn_screening_01.json --ledger-sha256 <SHA_LEDGER_APROBADO_TRAS_SMOKE_TCN> --execute
```

Los tres argumentos entre ángulos son **marcadores documentales pendientes, no comandos ejecutables ni hashes inventados**. Se completarán con la identidad realmente observada y aprobada para cada intento. Las cuatro descripciones no constituyen autorización conjunta ni obligación de continuar tras un fallo.

En todos los casos siguen pendientes el GO individual, el preflight real de integridad/población y recursos y la suficiencia de cupos. Límites: §9, cuatro hilos, GPU0, sin GPU competidora de cómputo, sin CPU fallback ni ajustes/retries automáticos. Riesgos: OOM a longitud completa, tiempo, errores no finitos, cambios de código/contrato/ledger/GO, incompatibilidad CUDA, soporte reducido o artefactos incoherentes. Gate fallido antes de reservar: STOP sin consumo; fallo después: conservar reserva/evidencias y no repetir. Una familia fallida no constituye por sí sola una autorización ni un bloqueo científico de la otra.

El snapshot de ledger de un screening todavía no existe antes de su smoke. No se inventa ese hash ni se concede hoy el permiso dependiente de una evidencia futura. El checkpoint del 22 de #135 no se marca realizado y la selección de finalistas/controles pertenece a #139.

## 12. Limitaciones y calidad académica

Pocos sujetos AFIB, concentración por grupo (126/135 AFIB de validation en 203, nueve en 217; 222 solo dos ventanas AFIB train), desequilibrio y uso reiterado de validation limitan las conclusiones. Ventanas correlacionadas no son sujetos independientes; los controles posteriores no se sustituyen por estos tests. Más parámetros o familias no garantizan mejor detección. El resultado negativo se conservará sin ampliar búsqueda para obtener una victoria.

No hay transferencia validada a A0/ADC propio, validación clínica o causalidad de una decisión de AFIB. Coste residente de una ventana no es latencia extremo a extremo: formación de 10 s, carga, colas y transporte se distinguen. Las guardas y hashes son controles de aplicación y corrupción accidental, no un sandbox de SO ni firmas digitales. Los resultados históricos se reutilizarán desde persistidos, sin ejecutar sus modelos; su comparación queda pendiente junto con las campañas.

## 13. Aceptación por familia

**BiLSTM: `ENGINEERING_READY`. TCN: `ENGINEERING_READY`.** El dictamen acredita la etapa técnica con fixtures, no aprobación de receta, disponibilidad de GPU completa ni ejecución científica. Para ambas: `SMOKE_NOT_PERFORMED`, `SCREENING_NOT_PERFORMED`, ciencia `NOT_AUTHORIZED`. La issue permanece `PARTIAL`; no está completada por disponer de código y pruebas.

| Requisito de #136 | BiLSTM | TCN | Evidencia / pendiente |
|---|---|---|---|
| Arquitectura e interfaz implementadas | PASS técnico | PASS técnico | Modelos, shapes, inicialización y causalidad donde procede |
| Receta científica identificada | PROPUESTA | PROPUESTA | Dos JSON; parámetros numéricos y optimización pendientes de aprobación |
| Preparación y balance de train | PASS con fixtures | PASS con fixtures | Identidad sin escalado; pesos solo train; población real no leída aquí |
| Preregistro y permisos separados | PASS técnico | PASS técnico | Helpers puros; falta materializar cada preregistro real con GO y preflight |
| Ledger, supervisor y recuperación | PASS con fixtures | PASS con fixtures | Guardas, spawn y recuperación TMP; ninguna campaña real #136 |
| Checkpoint cargable y recarga | PASS con fixtures | PASS con fixtures | No existe todavía modelo científico de estas familias |
| Smoke oficial | NOT_PERFORMED | NOT_PERFORMED | Requiere sus permisos y presupuesto propios |
| Screening oficial | NOT_PERFORMED | NOT_PERFORMED | Requiere su smoke válido y autorización independiente |
| Validation completa, métricas y grupos reales | NOT_PERFORMED | NOT_PERFORMED | Evaluador #120 integrado; resultados reales pendientes |
| Curvas, costes y artefactos científicos | NOT_PERFORMED | NOT_PERFORMED | Implementación preparada; cero mediciones/modelos reales |
| Comparación histórica sin reejecución | PENDIENTE | PENDIENTE | Contrastar Dummy/RF-G2/FCN desde persistidos tras futuros screenings |
| DoD científica de la familia / issue | PARTIAL | PARTIAL | No procede cierre ni presentar las familias como evaluadas |

## 14. Próxima acción

Revisar las propuestas arquitectónicas y de receta, las identidades y los tests reales. Solo después podrá solicitarse un GO individual para un smoke; cada screening necesitará su propia aprobación y los gates anteriores. Ninguna autorización científica se infiere de este documento. La integración de ingeniería se mantiene separada de esos permisos.

Checkpoint previo a la integración de ingeniería, 20/10/2026: AST de ocho Python nuevos, dos JSON estrictos/canónicos, UTF-8, enlaces relativos, whitespace de archivos nuevos por separado y `git diff --check` correctos. Los archivos históricos no tenían diff y el índice estaba vacío. `HEAD` y `develop` conservaban el commit base; la rama de #135 mantenía `18ea17f505797df0c8ec939245fc1acfbd23b312`. En aquel checkpoint solo se contrastaron referencias Git locales; no se hizo fetch ni se acreditó frescura del remoto, y no se modificaron issues o PR. Estas observaciones describen el estado anterior al commit, no su resultado posterior.

## 15. Revisión focalizada previa a aprobación de recetas — 20/10/2026

Esta revisión no aprueba las recetas ni solicita permisos operativos. Solo se corrigen defectos reproducidos con fixtures CPU; los JSON científicos, modelos, infraestructuras históricas, ledger y presupuesto se conservan. No se consulta GPU, ECG, anotaciones, población real o test.

| Riesgo | Evidencia y veredicto | Corrección / límite pendiente |
|---|---|---|
| 1. Sincronizaciones y finitud | **DEFECTO** de sobrecoste evitable, corregido. En entradas finitas, los bucles de gradientes/estado materializaban un booleano por tensor: 20 controles para BiLSTM y 88 para TCN por minibatch, solo en esos dos bucles. El RED CPU contó diez consultas en un control de estado BiLSTM donde bastaba una. | `require_finite_tensors` reduce flags en el mismo dispositivo y materializa un bool por grupo: dos controles entre gradientes y estado, manteniendo las paradas antes/después del optimizador. Conserva NaN/Inf, todos los tensores y generadores; el smoke reutiliza el helper para sus gradientes. Tiempo GPU y suficiencia de 7.200 s: **NO_VERIFICADOS**. |
| 2. Exclusión global | **DEFECTO**: locks en directorios diferentes no se excluían. El lock de ledger dura un append; no toda una campaña. Fixtures reprodujeron dos locks locales retenidos simultáneamente y acreditan contención con la ruta común. | Se reutiliza la primitiva histórica sin editarla: mutex junto al ledger y rechazo de intentos ajenos activos por su último estado. La adopción por #137/#138/#139 es **NO_VERIFICADA**: no se encontraron sus runners científicos. Deben usar el mismo mutex; no se garantiza exclusión de software no cooperante. |
| 3. Recorrido CUDA/preregistro | **PASS estático**. Las llamadas coinciden con la firma/esquema de `collect_environment`; el preregistro usa campos compatibles entre padre/worker. PyTorch instalado declara UUID de dispositivo como string, normalizado antes de comparar. Población real se verifica mediante el lector histórico y se liga a IDs, etiquetas, grupos y split. | Funcionamiento real NVML/CUDA, igualdad de UUID/nombre, forward/backward, memoria y tiempo siguen **NO_VERIFICADOS**. Los fixtures no convierten compatibilidad estática en viabilidad real. La recuperación no relanza cálculo, pero puede escribir estado administrativo. |
| 4. Evidencias y fallos tardíos | **DEFECTOS** reproducidos: el adaptador de procedencia rechazaba el motivo conocido de una observación de costes fallida antes de conservar sus costes; `allclose` aceptaba un único score, booleanos o vectores anidados por broadcasting. | Se admite exclusivamente el motivo de excepción conocido del recolector y se conserva el fallo/NA sin nuevas llamadas. Scores recargados pasan por el evaluador #120 antes de comparar; se mantiene la tolerancia histórica, sin exigir igualdad exacta de probabilidades. Fixture válido pasa sin deserializar modelos; malformados se rechazan. |

En el recorrido nominal, el recuento estático de consultas/materializaciones host de esos controles pasa aproximadamente de 28 a 10 para BiLSTM y de 97 a 11 para TCN por minibatch, incluyendo las otras comprobaciones y la lectura de pérdida. Con 4.165 ejemplos y batch 16 hay 261 minibatches por época. Son recuentos de código, no tiempos medidos ni una predicción de speedup. No se eliminan las comprobaciones públicas de entrada/salida, finitud de la pérdida o las sincronizaciones que fijan las fronteras de costes #120. La viabilidad del límite temporal completo solo podrá observarse en una ejecución autorizada.

Se revisó también el rechazo de artefactos huérfanos del supervisor: `_resource_observation` ya valida `worker_started.json`, `worker_result.json`, `supervisor.json`, `result.json` y la cadena precheck **antes de reservar**. Ese requisito ya estaba satisfecho por la infraestructura histórica; no se modifica ni duplica.

Los RED y GREEN dirigidos están en `/tmp/issue136_focal_review_20261020/` (R2 conserva su RED previo en `/tmp/issue136_engineering_20261020/r2_red_stderr.log`). Se añadieron pruebas de tolerancia no nula para impedir que la corrección de forma endureciera accidentalmente el contrato de recarga. La batería integrada vigente y sus identidades figuran en §§8 y 11; sus tests dirigidos están incluidos en el total, no se suman de nuevo.

Cambios respecto a la entrega de 177 pruebas: solo `sequence_training.py`, `sequence_experiment.py`, `test_sequence_models.py`, `test_sequence_experiment.py` y este informe. `sequence_models.py`, ambos JSON, preregistro, arnés y todas las fuentes históricas permanecen byte a byte. No hay nuevos archivos versionables adicionales a los once de la entrega inicial.

Antes del primer smoke faltan revisión/aprobación de la receta y de esta implementación final, autorización individual aún inexistente, integridad real del desarrollo, ledger/cupos vigentes y preflight de recursos. Debe asegurarse una única campaña y el uso del mutex común por cualquier runner que vaya a coexistir. La operación formal CUDA será parte del smoke contabilizado; no se ha realizado un ensayo gratuito previo para acreditar esa viabilidad. No procede declarar #136 científicamente terminada.

## 16. Consolidación de ingeniería y candidata conjunta v1 — 20/10/2026

Se conservan sin cambios ambas configuraciones y los quince archivos de la identidad runtime como **candidata conjunta v1**, pendiente de aprobación científica. La identidad continúa siendo `8571840f055aa9d894fd2e8731788dcd67f1c81eeef444e8973aff4806012be2`. Mantener esas fuentes inmutables desde antes del primer smoke evita que el cambio de la otra receta invalide la identidad necesaria para reutilizarlo en su screening. La aprobación posterior se registra por separado, sin modificar `PROPOSED_PENDING_OPERATOR` ni los bytes de los JSON. Una modificación posterior de cualquiera de esas fuentes requiere revisar identidad, permisos y compatibilidad del smoke; no se conserva artificialmente el hash anterior.

Por instrucción expresa se repitió exclusivamente el arnés protegido de §8: **192 pruebas únicas PASS**, salida 0, cero errores, fallos u omisiones. Las 15 fuentes/configuraciones runtime y los cuatro archivos de pruebas/arnés conservaron sus hashes antes y después. Se verificaron cero aperturas de metadata real, cero operaciones prohibidas, CUDA sin inicializar, cero forwards formales y tres procesos `spawn` artificiales protegidos. Esta repetición no duplica el número de pruebas ni constituye un smoke científico.

Evidencia de consolidación: `/tmp/issue136_consolidation_20261020/safe_tests_stdout.log`, `safe_tests_stderr.log` y `code_hashes_before.sha256`. Son evidencias locales temporales, no CI remoto. Los resultados y hashes de la revisión focalizada conservados en §8 siguen siendo antecedentes válidos sobre las mismas fuentes runtime.

El alcance de integración es exclusivamente los once archivos de #136, sin incorporar #135 o su PR #146. BiLSTM y TCN continúan `ENGINEERING_READY`; ambos smokes y screenings, `NOT_PERFORMED`; DoD general, `PARTIAL`. La consolidación no crea permisos operativos, reservas o artefactos científicos. La siguiente decisión se limita al primer smoke BiLSTM; TCN y screenings requieren decisiones posteriores independientes.

## 17. Estado actual, ejecución BiLSTM y hotfix posterior — 21/10/2026

**Esta sección recoge el estado posterior a los checkpoints históricos de §§1–16.** Sus estados de ejecución se conservan según la fecha en que se documentaron; para los dos intentos BiLSTM posteriores prevalece esta sección. Los JSON de receta mantienen sus bytes y el rótulo `PROPOSED_PENDING_OPERATOR`; las aprobaciones operativas se registraron por separado para cada intento.

### Identidad de las ejecuciones conservadas

El smoke y el screening se ejecutaron con el commit `e01ebef9882a1671e8c7228e059acb8bf4ac1de7` y la identidad runtime original `8571840f055aa9d894fd2e8731788dcd67f1c81eeef444e8973aff4806012be2`. La configuración canónica BiLSTM fue `edfd9cde2e44d7a7ceaccafb2a604cc769ed26a4726d3bfb37fd656945525e9a`; SHA-256 del archivo JSON: `fdcd028f5cebda45425a67e224501a3d46138f0aa7480eaff4301f1110f0f7e5`. Esas identidades describen los intentos originales, no el hotfix posterior.

| Intento autorizado | Estado real | Evidencia y alcance |
|---|---|---|
| `issue136_bilstm_smoke_01` | **COMPLETED; PASS técnico** | Dos casos prefijados, artificial y minibatch fijo de train; dos actualizaciones y recarga con clases idénticas. No es una estimación de rendimiento |
| `issue136_bilstm_screening_01` | **FAILED** | Conserva entrenamiento, selección y recarga; el worker falló antes de comenzar los calentamientos y las mediciones de costes |
| Smoke y screening TCN | **NOT_PERFORMED** | Ningún intento TCN se ejecutó; no hay permiso implícito por completar o fallar BiLSTM |
| DoD científica de #136 | **PARTIAL** | No se completa por conservar métricas parciales ni por corregir después el software |

Los resultados y hashes se contrastaron en lectura, sin deserializar checkpoints, generar predicciones nuevas ni llamar a recuperación. Las autorizaciones originales y los sellos permanecen intactos. Los artefactos privados corresponden a `ml/reports/rhythm_v1/issue136_bilstm_v1/` y `ml/models/rhythm_v1/issue136_bilstm_v1/`, separados por ID de intento y fuera de Git.

### Resultado de desarrollo conservado del screening fallido

La curva contiene **9 épocas**: el primer máximo de macro-F1 se alcanzó en la **época 1**, seguido de ocho épocas sin mejora, coherentes con patience 8. Las predicciones seleccionadas y recargadas conservan los mismos 1.154 IDs y clases; la diferencia máxima absoluta de scores persistida es **0,0**, con `atol=1e-6` y `rtol=1e-5`. Esa comprobación es evidencia de la recarga ya realizada, no una nueva inferencia de la auditoría.

| Métrica persistida | Valor |
|---|---:|
| Validation | 1.154 ventanas: 1.019 N y 135 AFIB, ocho grupos |
| Confusión operacional, filas N/AFIB y columnas N/AFIB/unavailable | `[[939,80,0],[93,42,0]]` |
| Macro-F1 | 0,6212495755131311 |
| Balanced accuracy | 0,6163013847999128 |
| Precision AFIB | 0,3442622950819672 |
| Recall AFIB | 42/135 = 0,3111111111111111 |
| F1 AFIB | 0,32684824902723736 |
| Reconocimiento N / especificidad operacional | 0,9214916584887144 |
| Cobertura | 100 %, cero unavailable |

La aritmética de las matrices y su concordancia con las predicciones persistidas se comprobaron sin ejecutar el modelo. Se conserva la distribución de errores, sin seleccionar subconjuntos favorables:

| Grupo | N / AFIB | TP AFIB | FP AFIB | FN AFIB |
|---|---:|---:|---:|---:|
| 108 | 179 / 0 | 0 | 4 | 0 |
| 116 | 179 / 0 | 0 | 2 | 0 |
| 118 | 179 / 0 | 0 | 0 | 0 |
| 203 | 0 / 126 | 39 | 0 | 87 |
| 209 | 161 / 0 | 0 | 17 | 0 |
| 212 | 179 / 0 | 0 | 5 | 0 |
| 217 | 0 / 9 | 3 | 0 | 6 |
| 233 | 142 / 0 | 0 | 52 | 0 |
| **Total** | **1.019 / 135** | **42** | **80** | **93** |

Los grupos son monoclase: macro-F1 y balanced accuracy binarios por grupo permanecen **NA**, no cero. El grupo 203 aporta 39/126 detecciones AFIB y 217 aporta 3/9; 233 concentra 52 de los 80 falsos positivos. La concentración del soporte, la correlación entre ventanas y el uso de validation para escoger época limitan las conclusiones. No son una evaluación final independiente, evidencia clínica o transferencia a A0/ADC. El fallo de costes impide presentar el screening como una entrega íntegra o atribuirle una comparación completa de rendimiento/coste.

### Fallo de costes, evidencias disponibles y presupuesto

El worker registró `ValueError: Determinismo requiere flags/política explícitos o NOT_MEASURED.` El diccionario de determinismo enviado al contrato de costes contenía metadatos enteros de semilla e hilos; ese campo admite flags booleanos y políticas textuales. El validador lo rechazó **antes** del bucle de costes. Se realizaron **cero calentamientos y cero llamadas de latencia** de ese estudio; las predicciones de selección y recarga anteriores son operaciones distintas y sí quedaron persistidas.

El supervisor y `result.json` conservan **FAILED / WORKER_EXIT_1**. La CLI original terminó con código de salida 0 porque imprimía el resultado del supervisor sin traducir un estado fallido al código de proceso. Por tanto, aquel exit 0 no acredita COMPLETED. Son fallos de integración de metadatos y comunicación del estado; no justifican repetir el entrenamiento.

| Observación conservada | Valor y límite de interpretación |
|---|---|
| Pared del worker supervisado | 37,84715599100309 s; incluye arranque, carga, ajuste/selección, recarga y fallo. **No es el tiempo exclusivo del fit** |
| RSS máximo muestreado | 1.564.540.928 bytes, aproximadamente 1,457 GiB; 753 muestras con intervalo nominal 0,05 s. No es un máximo continuo garantizado |
| Guardas reservadas | 7.200 s y 10 GiB RSS; no se superaron en la observación conservada |
| Tiempo exclusivo de fit | **No persistido**: la variable se iba a guardar en el resumen que no llegó a escribirse |
| Latencia, calentamientos y memoria GPU máxima del estudio de costes | **NOT_MEASURED** en los artefactos conservados; no se rellenan con ceros ni se miden retrospectivamente sin autorización |
| Entrega final de ocho artefactos | Incompleta: faltan `summary.json`, `costs.json` y `cost_observations.json`; no hay payload final de éxito con ese inventario |

Inventario parcial observado e identificado, sin reemplazar los archivos originales:

| Artefacto del screening | SHA-256 |
|---|---|
| `checkpoint.pt` | `072a40cb8a5fa51d5cb33c1b02a88ab7978bf8933964b11c92282f6f083c9575` |
| `curve.json` | `b482025713b30bcf9f86703250415067767cd163740e502b9802ff1c3ca8926c` |
| `selected_predictions.json` | `98585c838b5f3a88fd2e2c56ef0eb17cc16a6aa298b106d968f26e6c6aa2501f` |
| `reload_predictions.json` | `bb4d83ddce8cc7fd1346950e0cfb6ef8741fd86c01ad382aa24afacf442582cf` |
| `result.json` | `bac31d3d6280e69001908f5133670f1764e760641492fe221fe8f64d8626e034` |

El ledger final conserva **30 eventos** y el SHA-256 `a10d6a250b18d64f5ad1bca68a340cc88806d23bfb3fa213c5c51c2eda7802eb`. Su lectura y presupuesto se validaron sin mutación: **7/36 fits pre-freeze, 5/9 screenings, 5/11 smokes, 0/2 retries y QRS 1/2**. El smoke consumió su invocación y el screening fallido conserva su ajuste; un fallo no libera cupo. Se conserva la transición terminal original, sin completar ni reclasificar retrospectivamente el intento.

### Ingeniería del hotfix y condiciones de continuidad

El hotfix posterior autorizado se limita a adaptar la representación del determinismo al contrato de costes y a devolver un código CLI no nulo cuando el intento no termina COMPLETED. La nueva identidad runtime verificada es `6018e46e28047485c83d7e77041a484e58fd6c972a5b5f3781aed28c4ad9d577`. De sus quince archivos, solo cambia `ml/src/rhythm/sequence_experiment.py`: SHA-256 anterior `d68bd27bcf7f33cb68097d1ea1578409921328e9e8461bb04c8f863262833899`, posterior `20a7e5289895f7f5a2e584187fb104ed370527b94a6a7bd75002c2d4129a1e10`. Esta identidad corresponde a ingeniería posterior; no es la identidad aprobada ni utilizada en los dos intentos conservados.

La verificación del hotfix conserva **11 regresiones dirigidas PASS** y **203 pruebas únicas PASS** en el arnés principal, con cero fallos, errores u omisiones: modelos 26, preregistro 12, experimento 60, evaluación operacional 29, ledger 45 y costes 31. Las once regresiones forman parte de esas 203 pruebas y no se suman como pruebas distintas. Las pruebas RED contra el archivo original reproducen ambos defectos; los fallos de subcasos no se contabilizan como nuevas pruebas científicas. Los logs de la batería GREEN se conservaron en el directorio temporal de revisión del hotfix y se contrastaron en lectura: cero aperturas de metadatos reales, operaciones prohibidas, intentos CUDA o forwards de producción; CUDA no inicializada y tres procesos `spawn` protegidos con fixtures artificiales. No se ejecutó otro experimento ni se consumió presupuesto científico.

La comparación con el respaldo previo al hotfix confirmó que los **27/27 archivos históricos de evidencia, autorizaciones y ledger**, así como las **21 fuentes congeladas**, mantienen sus hashes. Las configuraciones y las evidencias científicas anteriores permanecen intactas; el estado FAILED del screening no cambia por superar las pruebas del hotfix.

La identidad conjunta incluye quince archivos. Alterar cualquiera de ellos modifica el hash runtime y el contrato estricto de recarga, que comprueba configuración, identidad conjunta y mapa completo de hashes: el checkpoint original no debe presentarse como generado con el código nuevo ni cargarse falseando su identidad. Antes de cualquier uso posterior habrá que revisar su compatibilidad explícita, los nuevos hashes y el permiso correspondiente. El hotfix no autoriza otro fit, smoke, inferencia, medición o recuperación. Los futuros intentos TCN requieren aprobación explícita de la nueva identidad y un GO propio; la autorización histórica no los habilita.

No se ha creado una herramienta de costes sin reentrenamiento ni una autorización para ejecutarla. Una posible medición complementaria requeriría propuesta, identidad propia, fuentes/entradas y frontera temporal claras, revisión del tratamiento presupuestario y GO específico; no se inventa una categoría gratuita. No puede recuperar el tiempo exclusivo del fit perdido, cambiar el FAILED original ni prometer un registro integral MEASURED sin los datos exigidos. Hasta resolver esos puntos, los costes faltantes y la DoD científica permanecen pendientes.
