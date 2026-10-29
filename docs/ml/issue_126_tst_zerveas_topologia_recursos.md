# Issue #126 — Topología TST-Zerveas y recursos del smoke técnico

## Lectura de continuidad — 29/10/2026

El smoke de #126 conserva exclusivamente su alcance **técnico con minibatch fabricado**. Después, [#137](issue_137_tst_zerveas_ritmos.md) completó el screening científico TST: 23 épocas, checkpoint 15, recarga VERIFIED y costes MEASURED, con macro-F1 0,5722984063112194 y 20/135 AFIB detectadas. El estado adverso corresponde a rendimiento bajo de una campaña completada, no a un entrenamiento TST interrumpido ni a resultados obtenidos por este smoke.

La comparación y las decisiones pendientes se consolidan en [estado_ia_ritmos_2026-10-29.md](estado_ia_ritmos_2026-10-29.md). No se repiten smokes, entrenamiento, CUDA o test. Las referencias originales a publicación pendiente se conservan como cronología de su entrega, sin certificar mediante esta nota un estado remoto.

Fecha de esta revisión: **16 de octubre de 2026**. Sprint 09, S9-07.

## 1. Alcance y estado

Se implementa una topología supervisada TST-Zerveas para comprobar la capacidad del equipo con una secuencia completa de 3.600 pasos. La prueba prevista en el diseño original contiene **un minibatch fabricado**, batch 1 y seed 42. No se solicita el segundo minibatch opcional de train. La pérdida del lote solo comprueba el cálculo y su finitud, sin medir clasificación N/AFIB.

**Dictamen de la ejecución: `ISSUE126_COMPLETED_LOCAL`.** Tras la nueva autorización del operador, el preflight superó los mínimos intactos de RAM/VRAM y se ejecutó exactamente un smoke técnico con resultado PASS. Se comprobó forward, pérdida, backward, actualización, finitud, serialización y recarga de un minibatch fabricado, sin fit científico ni lectura de ECG real. El intento `issue126_tst_smoke_01` terminó en `COMPLETED`; la verificación posterior de solo lectura fue PASS. Después se verificó un respaldo privado y se creó el commit local de la entrega. La revisión posterior H4–H5 se describe en §9; PR, merge y cierre remoto siguen pendientes.

El primer preflight había quedado bloqueado por RAM antes de toda reserva (§6.1). Después se corrigieron H1–H3 mediante pruebas CPU (§6.3). Se conservan ambos checkpoints históricos y sus hashes. La nueva preparación y ejecución autorizadas se describen en §6.4: el bloqueo anterior queda superado, sin reducir requisitos ni repetir un intento técnico.

| Estado | Resultado comprobado |
|---|---|
| `TOPOLOGY_IMPLEMENTED` | Implementada y comprobada con fixtures CPU |
| `TECHNICAL_SMOKE` | `PASS`, un minibatch fabricado |
| `RESOURCE_VERDICT` | `PASS`, limitado al smoke local |
| `SCIENCE_FIT` | `NOT_PERFORMED` |
| `S10_FIT` | `NOT_AUTHORIZED_YET` |

## 2. Autoridades y procedencia

La familia se fijó en [#95, §5.1](issue_95_candidatos_entorno_ritmos.md): proyección continua, posiciones aprendibles, BatchNorm y concatenación temporal antes de una cabeza lineal binaria. Ese documento no publicó los valores numéricos usados aquí. [#105](issue_105_metodos_publicados_comparacion_propia.md) conserva TST como candidato principal y reasigna a Andreotti el cupo opcional de PatchTST. Un problema de memoria de TST no reactiva PatchTST.

Se mantienen el [protocolo #92](issue_92_protocolo_ritmos_ecg.md), la [construcción y duración #103](issue_103_dataset_desarrollo_ritmos.md), la [preparación identidad #104](issue_104_preparacion_perfiles_ecg.md) y el [contrato de evaluación y contabilidad #120](issue_120_preregistro_evaluacion_reproducible.md). Los patrones de [#123](issue_123_fcn_inicial_ritmos.md) se consultan para operaciones técnicas seguras. Su normalización, checkpoint y resultados no se utilizan en TST. El [adaptador #125](issue_125_replay_mitbih_anotaciones.md) conserva su alcance propio de Replay.

La referencia arquitectónica es Zerveas et al., *A Transformer-based Framework for Multivariate Time Series Representation Learning*, KDD 2021, [DOI 10.1145/3447548.3467401](https://doi.org/10.1145/3447548.3467401). Se consultó el repositorio oficial el 16/10/2026:

- Commit: `823935f1657d04503cd412e1f30d58a20f37e0f5`.
- [Módulo oficial `ts_transformer.py`](https://github.com/gzerveas/mvts_transformer/blob/823935f1657d04503cd412e1f30d58a20f37e0f5/src/models/ts_transformer.py).
- [Licencia MIT](https://github.com/gzerveas/mvts_transformer/blob/823935f1657d04503cd412e1f30d58a20f37e0f5/LICENSE), copyright 2021 George Zerveas.
- SHA-256 del módulo público consultado: `4de2990e94673d48e92a27ebf653623e6be8e96a77198f94cc8082e0ce0322b4`.
- SHA-256 de su licencia: `6d013c1e5fb342957dfa0057692b82e5f6a478b13183600738127a6bd6f1aa81`.

Se contrastaron `TSTransformerEncoderClassiregressor`, `TransformerBatchNormEncoderLayer` y `LearnablePositionalEncoding`. La implementación local reproduce su organización mediante PyTorch, sin importar el repositorio ni añadir `tsai`/`fastai`. La disposición `batch_first`, la ausencia de padding y la ruta de atención se documentan como adaptaciones. No se afirma equivalencia numérica bit a bit con la implementación del artículo.

## 3. Configuración fijada

La configuración [tst_zerveas_supervised_v1.json](../../ml/configs/rhythm_v1/tst_zerveas_supervised_v1.json) identifica la única variante autorizada. El módulo [tst_zerveas_model.py](../../ml/src/rhythm/tst_zerveas_model.py) mantiene las dimensiones de producción fijas. Los fixtures CPU cortos tienen una construcción explícita separada y rechazan ejecución en GPU.

| Elemento | Valor aplicado | Procedencia y decisión |
|---|---|---|
| Entrada externa | `(B,3600,1)`, `float32`, amplitudes finitas | Ventana de 10 s y forma común #95/#103. No hay metadata dentro de X |
| Perfil físico previsto | MIT-BIH original 1.0.0, MLII/mV/360 Hz | Contratos #92/#94/#104. Es un perfil futuro, no la unidad del fixture |
| Preparación y amplitud | Identidad, sin normalización adicional | #104. No se ajustan estadísticas de train ni validation |
| Proyección | `Linear(1,64)` con bias, multiplicada por `sqrt(64)=8` | Operación de Zerveas. Dimensión 64 fijada por el encargo #126 |
| Posición | Parámetro `[1,3600,64]`, uniforme `[-0.02,0.02]`, dropout 0,10 | Posiciones aprendibles e inicialización de Zerveas. Longitud adaptada |
| Encoder | Dos bloques, 4 heads, dimensión 64, FFN 128 | Dimensiones fijadas por el encargo. Los bloques se copian de un bloque inicial, con parámetros independientes |
| Atención | Completa, bidireccional, no causal, dropout 0,10 | Conserva los 3.600 tokens. `need_weights=False` evita devolver matrices de pesos |
| Primer residual | Atención → dropout 0,10 → suma → BatchNorm | Organización de Zerveas. BN sobre `(B,D,L)` |
| FFN y segundo residual | Linear 64→128 → GELU → dropout 0,10 → Linear 128→64 → dropout 0,10 → suma → BatchNorm | Organización de Zerveas y dimensiones del encargo |
| BatchNorm | `eps=1e-5`, `momentum=0.1`, afín, estadísticas persistidas | Normaliza cada canal sobre batch y tiempo. Se conservan pesos y buffers |
| Máscaras | `attn_mask=None`, `key_padding_mask=None`, `is_causal=False` | Todas las posiciones existen. Equivale semánticamente a presencia completa en el clasificador original |
| Cabeza | GELU → dropout 0,10 → flatten `(B,L,D)` → Linear 230400→2 | Organización de Zerveas. Sin CLS, pooling, patches ni reducción temporal |
| Salida | Dos logits, orden N=0/AFIB=1 | Sin softmax antes de `CrossEntropyLoss` |
| Ejecución técnica | Seed 42, batch 1, un minibatch | Decisión previa de #126. Sin ajuste automático de batch |
| Optimizador técnico | AdamW, lr 0,001, betas `(0.9,0.999)`, eps `1e-8`, weight decay 0, `foreach=False`, `fused=False` | Comprueba también actualización y estado del optimizador. No fija el optimizador del fit S10 |

El conteo analítico previsto es **758.274 parámetros entrenables**:

| Componente | Cálculo | Parámetros |
|---|---|---:|
| Proyección | `1×64+64` | 128 |
| Posición | `3600×64` | 230.400 |
| Atención de cada bloque | `3×64×64+3×64+64×64+64` | 16.640 |
| FFN de cada bloque | `64×128+128+128×64+64` | 16.576 |
| Dos BN afines por bloque | `2×(64+64)` | 256 |
| Dos bloques completos | `2×(16640+16576+256)` | 66.944 |
| Cabeza | `230400×2+2` | 460.802 |
| **Total** | `128+230400+66944+460802` | **758.274** |

Los buffers de BatchNorm no cuentan como parámetros. La comparación con el conteo efectivo forma parte de los gates anteriores al smoke.

## 4. Identidad de datos y barreras de acceso

El único lote es `ISSUE126-FABRICATED-TECHNICAL-01`: valores `float32` calculados como `(arange(3600) % 31 - 15) / 16`, forma `(1,3600,1)` y target artificial 0 para la pérdida técnica. No representa un ECG fisiológico ni contiene una unidad física clínicamente calibrada. Su identidad se calcula sobre el descriptor completo del fixture.

El tensor puede acreditar forma, dtype y finitud. La procedencia MLII/mV/360 Hz exige metadata externa y un lector autorizado, no una heurística basada en amplitudes. La configuración identifica ese perfil y el hash del contrato de señal, pero no atribuye mV físicos al fixture. El lector técnico de esta entrega solo admite el fixture y rechaza cualquier petición de train, validation, test, fuente ADC o ruta real antes de abrir archivos.

Se conservan como autoridades, sin usarlas como población medida:

- Contrato #120, identidad canónica: `87f5f14668a167211754f4be03ec0173afcca6598b47de5dc2d59840840e6e4c`.
- Split: `28459b8816b6fd50f7a2c4d0860001f6488f4273b93f7c99b9f814311807af6c`.
- IDs de train autorizados: `8cf245d89a6f483c1f00aaf04cf859cc4f11dea6370d661f2c2a9fe04d08a13f`.
- Preparación: `mitbih_mlii_identity_v1/1.0.0/sha256:46785b2f414c9c9403fd3bddf559a496b80d4aeeb5ad1e3e61957780232cda5e`.

No se cargan señales, anotaciones reales, predicciones previas ni modelos históricos. La ausencia del segundo lote limita el dictamen a la factibilidad del tensor técnico. No demuestra transferencia a capturas A0/ADC ni calidad predictiva.

## 5. Determinismo, recursos y supervisión

El runner aplica un perfil FP32, sin AMP ni TF32, semilla 42 en Python/NumPy/PyTorch, algoritmos deterministas estrictos, cuDNN determinista y sin benchmark. El protocolo fija `CUBLAS_WORKSPACE_CONFIG=:4096:8` antes de inicializar CUDA y solicita precisión de matmul `highest`. Estos flags quedaron registrados en la ejecución GPU de §6.4.

El runner ejecuta la atención bajo `sdpa_kernel(SDPBackend.MATH)` y comprueba los flags efectivos: math activo, Flash/memory-efficient/cuDNN SDPA desactivados. También desactiva el fastpath MHA para que `eval()` con `no_grad()` no utilice una ruta nativa que eluda SDPA. El mismo contexto se aplicó a forward, backward, evaluación fija y recarga, con restauración de las opciones de atención anteriores al salir.

Fuentes oficiales consultadas: [control de backend SDPA](https://docs.pytorch.org/docs/2.10/generated/torch.nn.attention.sdpa_kernel.html), [comportamiento y límites numéricos de SDPA](https://docs.pytorch.org/docs/2.10/generated/torch.nn.functional.scaled_dot_product_attention.html) y [reproducibilidad de PyTorch](https://docs.pytorch.org/docs/2.10/notes/randomness.html). La elección de Math-only fija un perfil conservador. No demuestra igualdad entre GPU, versiones o backends distintos.

El [runner técnico](../../ml/src/rhythm/tst_zerveas_smoke.py) verifica configuración, fuentes, ledger existente, visibilidad de procesos y memoria antes de reservar. Las cotas fijadas son 900 s de pared, RSS de 10 GiB, al menos 4 GiB CUDA libres y 4 GiB RAM disponibles. Son condiciones operativas, no predicciones del consumo final.

Como referencia analítica, una matriz densa `B×heads×L×L` FP32 ocupa `1×4×3600²×4 = 207360000 bytes`, aproximadamente **197,75 MiB**. No es una medición de VRAM ni suma todos los intermediarios del backward, dropout, optimizador y recarga.

La reserva única usa `technical_smoke`, familia `TST_Zerveas`, `smoke_kind=initial` e ID `issue126_tst_smoke_01`. Se registraron `RESERVED`, `STARTED` y `COMPLETED` mediante la API #120. Los fallos posteriores a la reserva también consumirían el intento. No hay retry automático ni modificación del perfil para conseguir éxito.

El supervisor controla tiempo y RSS del hijo. Un marcador exclusivo impide repetir el worker. Se comprueba la identidad del supervisor y se establece terminación del hijo si desaparece su padre. La recuperación posterior reconcilia el intento existente y sus evidencias, sin volver a ejecutar el modelo. Un worker activo impide la reconciliación anticipada.

La recarga usa una instancia fresca, pesos y buffers BN completos, estado del optimizador y `weights_only=True`. Se contrastaron en GPU, en `eval()` con entrada fija y Math-only, estados y clases iguales y diferencia máxima de logits **0,0**, frente al límite `1e-6`. Es una comprobación técnica de recarga, no una métrica de detección. La validación posterior también abrió y comprobó el checkpoint real en CPU, sin forward.

## 6. Pruebas y evidencias de ejecución

La primera suite de 124 tests y el preflight de §6.1 son evidencias históricas anteriores a la corrección H1–H3. La ampliación a 144 tests se registra en §6.3; su nueva ejecución y el smoke autorizado se registran por separado en §6.4. Los estados de §6.1–§6.3 corresponden a sus respectivos checkpoints históricos.

Se ejecutó una suite conjunta protegida, exclusivamente CPU, con fixtures cortos y ledgers temporales. La guarda rechazaba lecturas de artefactos reales protegidos y escrituras en el repositorio durante los tests. Sus forwards no se contabilizan ni se presentan como el smoke de 3.600 pasos en GPU. El arnés se ejecutó desde una ubicación temporal y después se conservó una copia idéntica en las evidencias locales.

Comando equivalente para reproducir las pruebas desde la copia conservada; no se ha repetido:

```bash
.venv-ritmos/bin/python -B ml/reports/rhythm_v1/issue126_tst_resource_smoke_v1/cpu_test_guard.py
```

| Suite | Tests | Resultado |
|---|---:|---|
| `test_tst_zerveas_model` | 21 | PASS |
| `test_tst_zerveas_smoke` | 39 | PASS |
| `test_attempt_ledger` | 45 | PASS |
| `test_evaluation_guards` | 19 | PASS |
| **Total de la ejecución protegida** | **124** | **0 fallos, 0 errores, 0 omisiones** |

El registro conserva `forbidden_opens=[]` y `cuda_initialized=false`. El tiempo de la suite fue 8,060 s, sin representar horas de trabajo humano ni rendimiento del modelo. No se suman ejecuciones de desarrollo anteriores como tests adicionales.

Se comprobaron topología y conteo efectivo de 758.274 parámetros, escalado, posiciones, eje BN, atención completa, separación de entradas, finitud, recarga, ausencia de efectos al importar, rechazo previo a lecturas, reserva única y recuperación tras fallos/interrupciones. Los defectos encontrados durante el desarrollo se corrigieron antes de cualquier reserva. La revisión independiente añadió comprobaciones de coherencia del preregistro, snapshot del ledger, terminación del worker y persistencia de fallos. No se ha validado con estas pruebas la capacidad GPU para 3.600 pasos.

### 6.1 Histórico: primer preflight real detenido

Se invocó una vez el modo de preparación, que no reserva ni ejecuta el modelo:

```bash
.venv-ritmos/bin/python -B ml/src/rhythm/tst_zerveas_smoke.py --prepare
```

Terminó con código 1 y el motivo:

```text
RuntimeError: RESOURCE_BLOCKED: menos de 4 GiB RAM disponibles.
```

El fallo ocurrió en la comprobación de RAM de `runtime_environment()`. El proceso había llegado a consultar CUDA, pero no completó el inventario ni persistió un preregistro sellado. La causa observada es disponibilidad insuficiente de RAM bajo el umbral operativo, no un OOM de la topología ni una prueba de insuficiencia de VRAM. No se dispone del valor exacto de RAM de ese instante y no se reconstruye usando una observación posterior.

Una lectura posterior, de solo consulta, registró **3.890.692.096 bytes de RAM disponibles, aproximadamente 3,6235 GiB**, el 16/10/2026 a las 11:54:38,767864 de Europe/Madrid (09:54:38,767864 UTC). Su instante e identidad figuran en `preflight_failure.json`. Esta observación no sustituye al valor exacto del fallo, conservado expresamente como `NOT_PERSISTED`.

| Evidencia de la campaña real | Estado |
|---|---|
| Configuración y fuentes identificadas antes del preflight | PASS |
| Preregistro sellado `preregistration.json` | NOT_PERFORMED, gate de recursos interrumpido |
| ID previsto `issue126_tst_smoke_01` | No reservado |
| Eventos RESERVED / STARTED / terminal de #126 | Ninguno |
| Minibatches reales ejecutados | 0 |
| Forward / loss / backward / actualización GPU | NOT_PERFORMED |
| Checkpoint técnico GPU y recarga | NOT_PERFORMED |
| Tiempos de fases, pico RSS y pico CUDA del smoke | NOT_MEASURED |
| `--execute` / repetición / retry / fit científico | NOT_PERFORMED |

### 6.2 Histórico: identidades e integridad anteriores al smoke

| Elemento | SHA-256 |
|---|---|
| Configuración canónica #126 | `f78457ef4e14827df4f744b1eea027a1052c4b531b6b86904b3c60a7cab19dfc` |
| Archivo de configuración #126 | `1f0d9383ab989ce258c2ff0f62bfe336dcabfc91bd7cfe26cd6b510cc71a8ecb` |
| Modelo #126 | `7fa8a24c0e13120ab87361d5d75d65348a67548b1d3b8efe5747f184f3fc7c86` |
| Runner que produjo el preflight histórico, antes de H1–H3 | `8058d5188d33e32c8015fdc3bcd1ed6d400e5ad9424f2fd84c5c05e687a15865` |
| Ledger común, sin cambios | `4758f21060713e6da749c9073194de49795719440d972646be8be5e0e668b420` |
| Manifiesto local del bloqueo | `55bf6d60d4bb935c651abac15e6381a11e0976e4750add85c4b4c8e73391d4c7` |
| Evidencia local del preflight detenido | `ab05d47ec394d91548eeeb171723f6cc811f1463ccddcab6d49ef1e64987c530` |
| Inventario local de artefactos | `11cc21291a8788f83a2ff5a10a522b7be75d54f757904703cae6116b23a9adba` |

Las 36 autoridades incluidas en el inventario previo conservan sus hashes. El ledger permanece byte a byte idéntico. Las identidades de configuración y código son comprobables, pero no sustituyen el preregistro de recursos que no llegó a sellarse.

| Presupuesto | Antes | Después |
|---|---:|---:|
| Fits científicos | 4/36 | 4/36 |
| Invocaciones smoke | 1/11 | 1/11 |
| Reintentos técnicos globales | 0/2 | 0/2 |
| Configuraciones QRS | 1/2 | 1/2 |

El bloqueo anterior a la reserva consume cero intentos. No se elimina ni modifica ninguna ejecución histórica.

### 6.3 Histórico: auditoría adversarial H1-H3

El 16/10/2026 se corrigieron tres defectos reproducidos con fixtures CPU aislados. Solo cambiaron el runner, sus tests y este informe respecto a la entrega local anterior. No se modificaron modelo, configuración científica, parámetros, umbrales, preparación, semilla, batch, perfil de atención u optimizador.

| Hallazgo | Comportamiento anterior reproducido | Corrección y comprobación posterior |
|---|---|---|
| H1: resultado JSON con tipos incorrectos | Cada raíz `[]`, `null`, `123` y `"example"` provocaba `AttributeError`, dejando el intento de fixture en `STARTED` | Se comprueban raíz, identidad, estado y tipos anidados antes de acceder a claves. Los cuatro casos terminan en `FAILED`, con motivo y SHA del archivo conservado, sin nueva reserva. `supervise` y `verify` también rechazan estructuras incompatibles |
| H2: éxito sustentado solo en banderas | Un resultado con banderas verdaderas y un supuesto checkpoint de texto acababa en `COMPLETED` | El éxito exige telemetría tipada, coherencia temporal y de memoria, identidades, topología, lote único, determinismo y checkpoint real. El mismo caso termina en `FAILED` |
| H3: interrupción administrativa antes de reserva | Tras conservar `resource_recheck.json` y fallar `reserve`, la siguiente llamada terminaba en `FileExistsError` | Se conservan observaciones create-only secuenciadas con hashes encadenados, incluido el archivo anterior. Una segunda llamada administrativa puede llegar a una única reserva si no existió ninguna; `RESERVED`, `STARTED` o cualquier terminal impiden otro probe e intento |

Se ejecutaron **los mismos ocho tests dirigidos** sobre la copia del runner anterior y sobre el corregido:

- Antes: **2 PASS, 1 fallo y 5 errores**, sin omisiones. Los cuatro errores de raíz corresponden a H1, el fallo a H2 y el quinto error a H3.
- Después: **8/8 PASS**, sin fallos, errores u omisiones.
- Dos controles ya pasaban antes: rechazo de un tipo anidado incorrecto y prohibición de repetir un intento ya reservado. No se presentan como defectos nuevos.

La suite conjunta protegida final ejecutó **144 tests en 9,992 s**: 21 del modelo, 59 del runner, 45 del ledger y 19 de las guardas. Resultado: **0 fallos, 0 errores y 0 omisiones**, `forbidden_operations=[]` y `cuda_initialized=false`. Los ocho casos dirigidos están incluidos en los tests pertinentes; no se suman para anunciar 152 tests distintos.

La guarda impidió probes CUDA, invocaciones reales de la CLI y forwards de producción. Las pruebas reales del validador guardan y cargan `.pt` sintéticos en CPU con `weights_only=True` y `map_location='cpu'`, sin ejecutar el modelo. Comprueban tensores, claves, formas, dtype, finitud, buffers BN, estado AdamW, identidad y procedencia `technical_only`. En tests dedicados únicamente a transiciones del ledger se simula explícitamente ese validador. El checkpoint de texto, SHA incorrecto, telemetría incompleta, tiempos negativos/NaN, CUDA ausente y topología incompatible no acreditan éxito.

La validación de éxito contrasta las once fases medidas y su suma frente a wall, memoria CUDA inicial/final/picos en bytes y RSS frente a RAM y límites. Exige un minibatch de forma `(1,3600,1)`, target artificial 0, logits `(1,2)`, 758.274 parámetros, Math-only sin fastpath MHA, finitud y recarga con diferencia máxima ≤`1e-6`. Comprobar coherencia, hashes y estructura no prueba por sí mismo la autenticidad de una ejecución; no es una firma digital ni sustituye la supervisión y conservación de evidencias.

Un marcador de worker inválido o un proceso cuyo estado no puede determinarse bloquean expresamente la recuperación; no se declara muerto el proceso ni se relanza. La repetición administrativa de H3 solo existe antes de toda reserva, bajo el lock y conservando las observaciones anteriores. **No autoriza un retry técnico.**

| Archivo modificado | SHA-256 final tras H1–H3 |
|---|---|
| `ml/src/rhythm/tst_zerveas_smoke.py` | `0a30d99bfffa564ea4ac25d078fe34e8496a3f0b2f66264ebdffee8f8a6d0245` |
| `ml/tests/test_tst_zerveas_smoke.py` | `13747bcd7a6dc891c07566197c8689811729b7c0ce92f5f617792c06954a637b` |
| Evidencia local `hardening_20261016/validation.json` | `3194bf142a91f589babd041f5792efa20c9e07e41c71bf3bc17a5314811c68a0` |

El hash previo del test era `1624cbb12c158808fe1b129922e6e954e1adcd0914520ef46dcc847f6c271fbd`. Las identidades anteriores del runner y de las evidencias de §6.2 se conservan como históricas. El nuevo runner no estaba sellado ni se utilizó en el preflight previo. El SHA final de este documento se entrega externamente para evitar una referencia circular.

Se conservaron byte a byte **36 autoridades y 10 archivos de metadata histórica** comprobados. El modelo, la configuración y la suite de topología no cambiaron. El ledger real conserva `4758f21060713e6da749c9073194de49795719440d972646be8be5e0e668b420`: **4/36 fits, 1/11 smokes, 0/2 retries y QRS 1/2**, con **cero reservas añadidas**. Las tres reservas previas que muestra el resumen del ledger son históricas; no pertenecen a esta intervención.

Durante H1–H3 no se ejecutó ningún nuevo preflight real, smoke, forward de producción, entrenamiento, QRS ni lectura de ECG, validation o test. Al cerrar esa intervención todavía no existían preregistro sellado ni reserva TST. No se hizo commit, push, PR, merge ni cierre remoto. El resultado de robustez fue **READY_FOR_REVIEW**, manteniendo entonces `ISSUE126_BLOCKED`, `TECHNICAL_SMOKE=NOT_RUN` y `RESOURCE_VERDICT=RESOURCE_BLOCKED`. El estado posterior se registra a continuación.

### 6.4 Ejecución técnica autorizada y cierre local

El operador autorizó posteriormente un único smoke, condicionado al preflight actual. No se cambió código, configuración ni tests para ejecutarlo. La revisión estática acotada confirmó su coherencia. Se volvieron a ejecutar las cuatro suites CPU mediante el arnés protegido conservado: **144/144 PASS en 10,003 s**, 0 fallos, 0 errores, 0 omisiones, `forbidden_operations=[]` y `cuda_initialized=false`. Son los mismos 21 + 59 + 45 + 19 tests existentes; **cero tests nuevos** en esta continuación. No se suman las ejecuciones históricas para inflar el número de pruebas distintas.

La nueva llamada a `--prepare` selló el preregistro el **16/10/2026 a las 12:34:15,940592 UTC (14:34:15,940592 Europe/Madrid)**, sin reservar. Registró RAM disponible de **5.154.779.136 bytes (4,8008 GiB)** y CUDA libre de **5.949.751.296 bytes (5,5411 GiB)** sobre **6.088.359.936 bytes (5,6702 GiB)**. Se mantuvieron los mínimos de 4 GiB de RAM y CUDA. La GPU fue **NVIDIA GeForce RTX 3060 Laptop GPU**, capability 8.6, PyTorch 2.10.0+cu128, CUDA runtime 12.8 y Python 3.12.3.

NVML continuó fallando: código 18 de `nvidia-smi`, `Driver/library version mismatch` (biblioteca 595.99 frente al módulo 595.91.07). No se repararon ni cambiaron dependencias o drivers. La advertencia no impidió las consultas CUDA de PyTorch ni el smoke. La ausencia de otros procesos NVIDIA se comprobó mediante `fuser` sobre los dispositivos del host, antes y al final; no se atribuye esta comprobación a NVML.

Una sola invocación de `--execute` conservó un nuevo control de recursos antes de reservar y creó exactamente los eventos **`RESERVED → STARTED → COMPLETED`**. El worker también verificó los recursos antes del cálculo: RAM disponible **5.360.922.624 bytes (4,9927 GiB)**, misma GPU y misma VRAM libre inicial. Comenzó a las **12:34:43,025289 UTC** y terminó a las **12:34:44,957839 UTC**. No hubo segundo intento, retry ni minibatch real de train.

| Comprobación técnica | Resultado medido |
|---|---|
| Parámetros totales / entrenables | 758.274 / 758.274 |
| Entrada / logits | `(1,3600,1)` / `(1,2)`, ambos `float32` |
| Target | Artificial 0, `int64`, solo para calcular la pérdida |
| Minibatches efectivos | 1 fabricado, seed 42, batch 1 |
| Forward / pérdida / backward / actualización | PASS; una actualización AdamW técnica |
| Pérdida técnica | 0,8922361135482788; no es una métrica predictiva |
| Finitud | Logits, pérdida, gradientes, parámetros, buffers y optimizador: PASS |
| Serialización / recarga | Checkpoint de 9.140.479 bytes, estado completo y clases idénticos |
| Diferencia máxima de logits de recarga | 0,0, frente al límite 1e-6 |
| Pico CUDA asignado | 1.391.566.848 bytes (1,2960 GiB) |
| Pico CUDA reservado | 1.482.686.464 bytes (1,3809 GiB) |
| CUDA final asignado / reservado | 90.147.328 / 1.482.686.464 bytes |
| RSS máximo del worker | 1.209.884.672 bytes (1,1268 GiB), `getrusage` Linux, incluye inicialización |
| RSS máximo muestreado por supervisor | 1.210.527.744 bytes, muestreo cada 0,2 s; método distinto de `getrusage` |
| Pared del worker / supervisión | 1,932491 / 3,804360 s; no son tiempos de entrenamiento completo |

Tiempos de fases sincronizados con CUDA, en segundos:

| Fase | Tiempo |
|---|---:|
| Construcción y envío del modelo a GPU | 0,023862 |
| Transferencia del lote | 0,000070 |
| Forward | 0,281166 |
| Pérdida | 0,007832 |
| Backward | 0,072004 |
| Paso del optimizador | 0,053658 |
| Guardado | 0,020556 |
| Evaluación fija previa a recarga | 0,015227 |
| Construcción de la instancia de recarga | 0,007347 |
| Recarga | 0,017542 |
| Evaluación fija tras recarga | 0,014664 |

El preflight del worker duró 1,249994 s; la pared incluye también comprobaciones y operaciones fuera de esas fases. Las dos evaluaciones fijas comprueban la recarga del mismo fixture: no son otros minibatches de entrenamiento ni inferencias sobre ECG real. No se extrapolan los tiempos a épocas, al dataset ni a un fit de S10.

Se ejecutó después una vez el modo de solo lectura:

```bash
.venv-ritmos/bin/python -B ml/src/rhythm/tst_zerveas_smoke.py --verify-only
```

Resultado: **`verification=PASS`, `technical_smoke=SMOKE_PASS`, `ledger_state=COMPLETED`**. Incluye lectura real del checkpoint técnico con `weights_only=True`, validación CPU de tensores, buffers BN y estado AdamW, y contraste con el resultado, preregistro y ledger. No ejecuta forward, no reserva ni repite el smoke. La revisión independiente de JSON, hashes y ledger confirmó la coherencia de la evidencia sin ejecutar modelos.

| Nueva evidencia | SHA-256 |
|---|---|
| Preregistro sellado | `a9a8738050770b270f792d554e6148fa09d3fb859a58b3c4a0a35f4cff3c3614` |
| Resultado del smoke | `9bbe4273d4bd78478f4b3044f3c196082d668f99056ee9a9eb9b10b246250f68` |
| Checkpoint técnico | `1424ef3e4c622625e06d2296f247f758e376f42af63f62081e1831a222587ce6` |
| Supervisor | `9e9d6b7828a499caeb4490354ddfe612cf8f8215c75eaef5bb95e76b7d57a85d` |
| Nuevo control previo a reserva | `51de79e0369e1d8bb6497475fbb9d94f8a223b9cf4820b4040a6ab04c2e955c3` |
| Ledger posterior | `b3f7d27ed5123ef273aa6e153f85ecb4e99110871e49f6facc7fd0e08f52f4c5` |

Las identidades de configuración, modelo y runner sellados coinciden con §6.2–§6.3. Se contrastaron los hashes de **36 autoridades**, todas intactas. Los nueve eventos anteriores del ledger permanecen idénticos; solo se añadieron los tres de #126. Consultar estos hashes y la metadata no equivale a leer ECG, anotaciones o modelos históricos. No se accedió al test ni a #85; no se modificaron los entregables de #120, #121, #123 ni #125, los entornos o la memoria académica.

| Presupuesto acumulado | Antes del smoke | Después |
|---|---:|---:|
| Fits científicos | 4/36 | 4/36 |
| Smokes técnicos | 1/11 | 2/11 |
| Reintentos técnicos | 0/2 | 0/2 |
| Configuraciones QRS | 1/2 | 1/2 |

Se consume exactamente **un smoke efectivamente ejecutado**, sin cambios en las demás categorías. La validación de JSON, AST, UTF-8, enlaces relativos y whitespace se registra en el inventario final local; ningún artefacto generado forma parte de los seis archivos versionables de aquel checkpoint.

## 7. Dictamen limitado y continuidad

**`LOCAL_SMOKE_FEASIBLE`: verificada la viabilidad técnica local del lote fabricado batch 1 de 3.600 pasos.** El preflight autorizado superó el bloqueo previo de RAM, y el único intento terminó con todas sus comprobaciones correctas. Configuración, modelo, runner y tests se conservaron sin cambios respecto al checkpoint H1–H3. En la continuación de §6.4 solo se actualizaron el informe y las evidencias locales ignoradas.

Comando ejecutado **una sola vez**, después de la nueva preparación y del preregistro sellado. Se conserva como trazabilidad, no como instrucción para repetir el intento:

```bash
.venv-ritmos/bin/python -B ml/src/rhythm/tst_zerveas_smoke.py --execute
```

El resultado no demuestra que 60 épocas quepan en 7.200 s, que el entrenamiento converja ni que exista capacidad predictiva N/AFIB. Los tiempos de un lote no se extrapolan a un fit completo. El fit base S10 exige autorización, preregistro y presupuesto propios, lector y metadata del perfil real autorizados, procedimiento de entrenamiento/selección fijado y comprobación de recursos bajo esas condiciones. Este checkpoint técnico no sirve como inicialización de un modelo científico.

La factibilidad solo está acreditada para el equipo, versiones, precisión, atención y batch registrados. Cambiar recurso, backend, precisión o batch exige revisar su identidad y requisitos. No se cambian ventanas, frecuencia ni topología a partir de este resultado. Colab permanece como contingencia no comprobada.

Se conservan `G1=SUSPENDED`, `#122=NOT_PERFORMED`, `#123=FROZEN` y `#125=ADAPTER_ONLY`. El test científico sigue reservado y #85 permanece intacto. Esta entrega no cierra Sprint 09, no inicia otras issues ni cambia el orden acordado: #124 penúltima y #128 última.

La banda aprobada de **3–5 h** es una estimación de ingeniería. No se transforma en dedicación real ni se deducen horas humanas a partir de tests, timestamps o duración del smoke.

## 8. Entrega y privacidad

El conjunto previsto para la PR contiene **ocho archivos**: los seis originales de configuración, modelo, runner, dos suites técnicas e informe, más un verificador histórico y su suite específica. Los dos adicionales son infraestructura de auditoría histórica: no incorporan otra arquitectura ni una nueva ejecución. **Existe un commit local de la entrega original; publicación, PR y merge permanecen pendientes.** El SHA de la revisión local se consulta en Git, sin introducir una referencia circular dentro del propio informe. Los archivos previos y la memoria académica permanecen fuera de la edición de #126.

- `ml/configs/rhythm_v1/tst_zerveas_supervised_v1.json`.
- `ml/src/rhythm/tst_zerveas_model.py`.
- `ml/src/rhythm/tst_zerveas_smoke.py`.
- [Suite de topología](../../ml/tests/test_tst_zerveas_model.py).
- [Suite de control y recuperación](../../ml/tests/test_tst_zerveas_smoke.py).
- Este informe, `docs/ml/issue_126_tst_zerveas_topologia_recursos.md`.
- [Verificador histórico de solo lectura](../../ml/src/rhythm/tst_zerveas_history_verify.py).
- [Suite de verificación histórica](../../ml/tests/test_tst_zerveas_history_verify.py).

La evidencia se guarda en `ml/reports/rhythm_v1/issue126_tst_resource_smoke_v1/`, ignorado por Git. Se conservan los archivos históricos `authority_hashes_before.json`, `ledger_before.json`, `cpu_test_guard.py`, `cpu_tests.log`, `cpu_validation.json`, `preflight_failure.json`, `smoke_manifest.json` y `artifact_hashes.json`. El manifiesto histórico sigue describiendo correctamente el primer bloqueo y cero minibatches en aquel checkpoint; no se sobrescribe para atribuirle el éxito posterior.

La nueva ejecución conserva `preregistration.json`, `resource_recheck_000001.json`, `worker_started.json`, `supervisor.json`, `stdout.log`, `stderr.log`, `result.json` y `checkpoint.pt`. El ledger común `ml/reports/rhythm_v1/sprint09/attempts.json` añade únicamente los tres eventos de este intento; conserva íntegro su historial previo. `execution_20261016/` guarda los nuevos logs de CPU, preparación, ejecución y verificación, el manifiesto actual y el inventario SHA-256. Son artefactos locales, no archivos para versionar.

La subcarpeta local ignorada `hardening_20261016/` conserva `before.log`, `after.log`, `combined_cpu.log`, `target_regressions.py`, `safe_tests.py`, `baseline.json` y `validation.json`. Sus fixtures y ledgers de prueba son artificiales. Los logs locales no se incluyen entre los ocho archivos propuestos para versionar.

El checkpoint resultante pertenece exclusivamente a esta comprobación y no se reutiliza como modelo de cribado. Ningún modelo, array, dato privado, credencial o registro real forma parte de los ocho archivos propuestos. La publicación, PR, merge y cierre remoto quedan fuera de esta revisión.

Antes del commit original se creó un respaldo privado fuera del repositorio: **35 archivos, 9.356.456 bytes**, con inventario SHA-256 y coincidencia archivo a archivo. Incluye el directorio histórico completo y una copia separada del ledger posterior al smoke; no confunde esta última con `ledger_before.json`. Permanece en el mismo equipo y no se ha modificado durante H4–H5. Sigue pendiente copiarlo a un soporte seguro independiente; no se afirma disponer de respaldo externo o en la nube.

## 9. Cierre local y verificabilidad histórica

La secuencia del 16/10/2026 distingue el preflight bloqueado por RAM (§6.1–§6.2), el hardening H1–H3 (§6.3), el único smoke autorizado PASS (§6.4), el respaldo privado y el commit local posterior. H4–H5 añaden auditoría histórica y corrigen la cronología documental después de ese commit. Las afirmaciones de ausencia de commit o ejecución de los apartados históricos describen sus respectivos checkpoints, no el estado actual.

### 9.1 H4: verificación independiente del saldo global posterior

El `--verify-only` sellado exige el saldo exacto de la campaña de #126. Un fit posterior legítimo de otra issue puede invalidar esa condición sin alterar el smoke histórico. Se conserva ese runner byte a byte y se añade un comando separado de solo lectura:

```bash
.venv-ritmos/bin/python -B ml/src/rhythm/tst_zerveas_history_verify.py
```

El nuevo verificador reutiliza las guardas y el ledger de #120, `validate_seal` y el validador H2 de evidencia. Ancla los SHA históricos de preregistro, resultado, checkpoint y ledger anterior, comprueba el código sellado y el contrato y valida la cadena completa del ledger vivo. Exige los nueve eventos anteriores como prefijo idéntico y exactamente `RESERVED → STARTED → COMPLETED` para `issue126_tst_smoke_01`. Reconstruye solo en memoria el prefijo de doce eventos y contrasta su SHA con el ledger posterior al smoke registrado en §6.4. Los eventos posteriores legítimos se validan y conservan; su presupuesto global se informa sin exigir que siga siendo el de #126.

Las lecturas se limitan a rutas autorizadas de evidencias y autoridades. La carga del checkpoint técnico usa CPU, `weights_only=True` y `map_location='cpu'`, sin forward. El CLI no acepta órdenes de ejecución, mutación, rutas alternativas ni hashes de sustitución; devuelve PASS o FAIL con fase y motivo, sin reparar ni guardar resultados. Estas guardas no constituyen un sandbox del sistema operativo y los hashes no son firmas digitales. La verificación requiere conservar los archivos locales ignorados y las autoridades selladas.

### 9.2 Pruebas y comprobación de la evidencia original

La suite protegida ejecutó **162 tests en CPU en 15,044 s**, con **0 fallos, 0 errores y 0 omisiones**, `forbidden_operations=[]` y `cuda_initialized=false`:

| Suite | Casos distintos | Resultado |
|---|---:|---|
| Modelo TST | 21 | PASS |
| Runner sellado | 59 | PASS |
| Ledger #120 | 45 | PASS |
| Guardas #120 | 19 | PASS |
| Nuevo verificador histórico | 18 | PASS |
| Total | 162 | PASS |

Son **144 tests existentes y 18 nuevos**; las ejecuciones anteriores no se suman como casos adicionales. Los nuevos fixtures usan directorios temporales y el ledger real de #120 sobre datos ficticios. Comprueban PASS después de un SVM RBF completado, de un LightGBM en curso y de otros intentos válidos, aunque el saldo global ya no cumpla la condición del verificador original. Rechazan evidencias o código alterados, sustitución del historial, eventos perdidos/reordenados/duplicados, intento TST no terminal, SHA terminal incorrecto, cadena posterior corrupta y rutas no autorizadas. Se comprueba que PASS y FAIL no escriben evidencias, ledger o respaldo ficticio ni consultan CUDA o ejecutan forward.

En los fixtures del historial se simula la validación del checkpoint, manteniendo reales la validación del sello, la telemetría y la cadena del ledger. La carga segura CPU se comprueba con los tests existentes de H2 y, adicionalmente, con el checkpoint original en la única invocación real autorizada del nuevo verificador. No se presenta el mock como comprobación del checkpoint original.

Esa invocación devolvió **`HISTORICAL_TST_SMOKE_VERIFIED=PASS`**, intento `issue126_tst_smoke_01`, estado `COMPLETED`, `SMOKE_PASS`, prefijo anterior de **9 eventos**, prefijo hasta el cierre de **12 eventos** y **0 eventos posteriores**. Se ejecutó bajo una guarda de lectura con escrituras, CUDA, forward y mutaciones del ledger bloqueados; registró `forbidden_operations=[]`, `cuda_initialized=false` y salida 0. El `--verify-only` original no se repitió durante H4–H5.

| Evidencia de H4–H5 | SHA-256 |
|---|---|
| Nuevo verificador histórico | `1b83d51f6ccc9cc8843cc44a1a4e8be4810e267d888b55ce6e681d0f226183de` |
| Nueva suite de fixtures | `05190149268e944565fc92eed456f9b4e2c96a0b809e406eb234d0e28848dd25` |
| Log local de los 162 tests CPU | `f0556e4957d6560ffd8e54a974eeccc8cd01d3b62f5ebe61d0799e6843fd362d` |
| Salida JSON local de la única verificación histórica real | `4f79056148d5e55ace5930a6b2c4903baa03acf73e928de62ec3221e863fef1c` |

Los logs de esta revisión se conservan en el directorio temporal de auditoría; no se incorporan al respaldo histórico ni se sobrescriben sus manifiestos. El presupuesto observado permanece **4/36 fits, 2/11 smokes, 0/2 retries y QRS 1/2**. El SHA del ledger real antes y después de H4–H5 es `b3f7d27ed5123ef273aa6e153f85ecb4e99110871e49f6facc7fd0e08f52f4c5`. Se mantienen las identidades selladas de configuración, modelo y runner de §6.2–§6.3 y las evidencias originales de §6.4, sin nuevos intentos, mediciones GPU ni gasto científico.

### 9.3 Estado de entrega y límites

La revisión se incorpora al único commit local de la rama `feat/issue-126-tst-zerveas-resource-smoke` mediante el `amend` autorizado, después de comprobar que la consulta remota de esa rama devuelve salida vacía y código 2. El identificador resultante se consulta en Git. La entrega consta de los ocho archivos de §8; durante H4–H5 solo se modifica este informe y se añaden el verificador histórico y su suite. **Publicación, PR, merge y cierre remoto permanecen pendientes.**

`LOCAL_SMOKE_FEASIBLE` continúa limitado al lote fabricado batch 1 registrado; **`S10_FIT=NOT_AUTHORIZED_YET`**. El nuevo verificador no evalúa ni autoriza ese fit futuro. No acredita rendimiento N/AFIB, transferencia a A0/ADC ni entrenamiento completo. No se ha cambiado el experimento ni corregido retrospectivamente sus mediciones. La copia a un soporte independiente del respaldo privado continúa pendiente.
