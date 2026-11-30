# Issue #137 — Receta, evaluación y consolidación científica TST-Zerveas

## Lectura de continuidad — 29/10/2026

Se mantiene la aceptación expresa del autor de **§17**, fundada en el protocolo y las evidencias, con el screening **COMPLETED**, 23 épocas y checkpoint 15. La sensibilidad AFIB es 20/135 (14,81 %), con cero detecciones en las nueve ventanas de 217 y puntuaciones saturadas documentadas. TST no es la campaña que quedó interrumpida; ese estado pertenece a Andreotti #138. El smoke artificial previo #126 no se confunde con el fit real de #137.

[#139](issue_139_finalistas_estabilidad_freeze.md) incorporó este resultado a la comparación posterior, sin elegir TST para la integración. [El estado de IA del 29/10](estado_ia_ritmos_2026-10-29.md) conserva esa distinción, el resultado adverso y D02 pendiente. No se cambia la selección histórica ni se autoriza otro fit; las referencias de publicación pendiente inferiores se leen en su fecha, sin una nueva certificación remota.

Fecha: **23/10/2026**. S10-03, Sprint 10 del 20 al 25/10/2026.

**Estado vigente tras la campaña y la consolidación local de Fase C — 23/10/2026.**
Fase A aceptada técnicamente; receta científica y gate histórico limitado
aceptados expresamente por el autor. Fase B: `issue137_tst_screening_01`
`COMPLETED`, 23 épocas, checkpoint de época 15, recarga `VERIFIED` y costes
`MEASURED`. Fase C: análisis y comparación documental realizados en §§10–17,
sin nuevos experimentos. Dictamen previo: `DOD_READY_FOR_AUTHOR_ACCEPTANCE`,
contrastado mediante doce controles operativos derivados de la DoD original
transcrita por el autor (§17). **DoD técnica y científica aceptada expresamente
por el autor el 23/10/2026.** El acceso remoto directo sigue sin verificarse.
La publicación y la integración en GitHub siguen pendientes.
No se marca la issue Done ni se autoriza otro intento.

**Lectura cronológica.** El bloque siguiente y las secciones 1–9 se conservan
literalmente como antecedentes de Fase A, anteriores a las aceptaciones y a la
campaña. Sus estados pendientes no describen el resultado vigente de §§10–17.

**Estado de ingeniería: Fase A aceptada técnicamente por el autor el 23/10/2026.
Receta científica: pendiente de aprobación. Gate #126 → #137:
`GATE_PENDING_POLICY_DECISION`. Fase B: `BLOCKED_BEFORE_RESERVATION`.
Fit científico TST: `NOT_PERFORMED`; costes científicos: `NOT_MEASURED`;
DoD integral: `PARTIAL`.** Este documento no constituye aceptación de receta,
de cobertura técnica ni GO. No se crea ninguna autorización operativa.

## 1. Alcance, fuentes y procedencia

Se completa el recorrido de ingeniería desde la topología y el smoke artificial
de [#126](issue_126_tst_zerveas_topologia_recursos.md), conservados sin cambios.
El método se inspira en Zerveas et al., *A Transformer-based Framework for
Multivariate Time Series Representation Learning*, KDD 2021,
[DOI 10.1145/3447548.3467401](https://doi.org/10.1145/3447548.3467401).
La referencia de implementación es el repositorio oficial `gzerveas/mvts_transformer`,
commit `823935f1657d04503cd412e1f30d58a20f37e0f5`, licencia MIT, copyright
2021 George Zerveas. La implementación local es propia; no importa upstream.
No se acredita equivalencia numérica ni se utiliza preentrenamiento enmascarado.

Autoridades: [#92](issue_92_protocolo_ritmos_ecg.md),
[#95, §§5.1 y 9–10](issue_95_candidatos_entorno_ritmos.md),
[#103](issue_103_dataset_desarrollo_ritmos.md),
[#104](issue_104_preparacion_perfiles_ecg.md),
[#120](issue_120_preregistro_evaluacion_reproducible.md) y
[#135, §4 y §11.4](../sprint/issue_135_alcance_recursos_sprint10.md).
La ficha local S10-03 y el encargo de implementación del autor delimitan las
fases. La consulta privada de #137 durante Fase 0 devolvió 404:
`NOT_VERIFIED_REMOTE`, sin inferir inexistencia ni certificar el cuerpo remoto.

La reserva original sigue siendo **5 horas humanas previstas**, no horas reales
reportadas. El tiempo de máquina se contabiliza por separado. No se amplían
fechas ni se traslada deuda automáticamente a Sprint 11. Se conserva 57+3 en
la planificación, sin modificar #135, #145 ni su seguimiento.

## 2. Base y separación histórica

Base comprobada: `develop` en `5ec8753eb94ecad721f31ca30e51bcc4700a5ee8`,
que incorpora #138. Rama propia: `feat/issue-137-tst-zerveas-ritmos`.
No se modifica `develop` ni se mezclan cambios pendientes de #138.

La configuración científica nueva es
[`tst_zerveas_screening_v1.json`](../../ml/configs/rhythm_v1/tst_zerveas_screening_v1.json).
La configuración técnica `tst_zerveas_supervised_v1.json`, el modelo, el runner,
el verificador y las evidencias de #126 permanecen históricos e intactos.
El checkpoint artificial no puede inicializar el fit.

| Identidad histórica comprobada | SHA-256 |
|---|---|
| Configuración técnica canónica | `f78457ef4e14827df4f744b1eea027a1052c4b531b6b86904b3c60a7cab19dfc` |
| Bytes de configuración técnica | `1f0d9383ab989ce258c2ff0f62bfe336dcabfc91bd7cfe26cd6b510cc71a8ecb` |
| Modelo histórico | `7fa8a24c0e13120ab87361d5d75d65348a67548b1d3b8efe5747f184f3fc7c86` |
| Runner técnico | `0a30d99bfffa564ea4ac25d078fe34e8496a3f0b2f66264ebdffee8f8a6d0245` |
| Mapa conjunto de implementación técnica | `58bede99ab39a7dd9b04ae7a56c5239c622c346fd8581658565f895012073852` |

La identidad runtime nueva cubre los imports Python locales transitivos, las
configuraciones y el lock de dependencias. Excluye tests, documentación y datos.
Cambiar esa identidad no cambia retrospectivamente la del smoke. Los hashes de
entrega se registran al finalizar las comprobaciones, sin autorreferencia.

| Identidad nueva de esta entrega | SHA-256 |
|---|---|
| Configuración científica canónica, todavía propuesta | `eb42cd810f7744163310700eb561286ed6704fa54c501ee02af43ee335168e6c` |
| Bytes de la nueva configuración | `1f909d7f310a5b53b145dd66207bc6c9a3fe709ca2dc0cdcb396b84493685e48` |
| Runtime nuevo: 22 fuentes/configuraciones transitivas | `869fb67d15fd5164217ddbd396b9f2667e9011912574da92e2d6166095e6e86e` |
| Evidencia estable del gate, sin aceptación | `1f0e8be7672bc4584d8bcd5574df94ce492d354647d1ad5587241a3ed12217cd` |

Las versiones relevantes se conservan como condición explícita: Python 3.12.3,
PyTorch 2.10.0+cu128, NumPy 2.4.4, psutil 7.2.2 y CUDA runtime 12.8;
lock `f19c222afa03b19f4665934e50af3524fdf00af0af100921c29c7691164630dd`.
El driver se identifica en un preflight futuro; no se exige reproducir la
discrepancia NVML histórica. El pin de versiones no es un sondeo de GPU actual.

## 3. Contrato de datos y modelo

MIT-BIH original, clasificación N/AFIB, MLII en mV a 360 Hz, ventanas de
10 segundos/3.600 muestras y partición por sujetos congelada. La preparación
externa es identidad: comprobación de forma/finitud y conversión a FP32, sin
filtro, remuestreo, imputación, z-score por ventana o normalizador FCN.
Referencias, etiquetas, grupos y anotaciones permanecen fuera de X.

| Partición de desarrollo | N | AFIB | Total | Grupos |
|---|---:|---:|---:|---:|
| Train | 3.883 | 282 | 4.165 | 27 |
| Validation | 1.019 | 135 | 1.154 | 8 |

201/202 comparten grupo y partición, con señales, índices y relojes separados.
AFIB train: 201_202=111, 210=169, 222=2; validation: 203=126 y 217=9.
Validation participa en selección, no es un test independiente. Su concentración
en pocos sujetos limita las conclusiones; no se afirma validez clínica ni
transferencia a A0/ADC. Test y #85 quedan excluidos.

Las entradas no elegibles se registran: exclusiones en train efectivo y salidas
`unavailable` con motivo en validation, conservando sus denominadores completos.
El soporte mínimo exige tres grupos AFIB en train, dos en validation y al menos
dos ventanas AFIB elegibles por grupo; no se sustituyen ventanas ni sujetos.
Errores de integridad del lector producen STOP, no una exclusión silenciosa.

Se reutiliza `TSTZerveas`: dimensión 64, cuatro cabezas, dos bloques, FFN 128,
GELU, posiciones aprendibles, dropout 0,1, atención completa no causal sin
máscaras ni reducción de tokens. Proyección 1→64 por √64; BN posterior a cada
residual, estadísticos sobre batch/tiempo; flatten 230.400→dos logits.
**758.274 parámetros entrenables**. Son dimensiones de la adaptación del TFG,
no una receta específica MIT-BIH impuesta por el artículo.

## 4. Único perfil científico candidato

| Elemento | Valor explícito | Estado / justificación |
|---|---|---|
| Datos, topología e identidad externa | §3 | `FROZEN_BY_SOURCE`, #103/#104/#126 |
| Seed, épocas, paciencia, selección | 42; máximo 60; 8; primer máximo estricto macro-F1 validation | `FROZEN_BY_SOURCE`, #95 |
| Optimizador | AdamW, lr 0,001, betas (0,9;0,999), eps 1e-8, decay 0, foreach/fused false | `DECISION_PENDING_APPROVAL`; continuidad numérica técnica, no aprobación heredada |
| Batch | 1 | `DECISION_PENDING_APPROVAL`; único tamaño GPU medido históricamente |
| Pérdida | Media de `w_y × CE_por_ejemplo`; pesos n/(2·n_clase) del train efectivo | `DECISION_PENDING_APPROVAL`; sin ponderación desde validation |
| Orden | Shuffle con generador CPU seed 42; sin drop_last ni workers paralelos | `DECISION_PENDING_APPROVAL`; todas las filas efectivas por época |
| Precisión y backend | FP32, Math-only, fastpath MHA false; sin AMP/TF32; determinismo estricto | `DECISION_PENDING_APPROVAL` para fit; conserva condiciones técnicas |
| Inicialización | Nueva, seed 42; posiciones uniformes; defaults PyTorch; bloques copiados con parámetros independientes | `DECISION_PENDING_APPROVAL`; sin pesos del smoke |
| Scheduler / clipping | Ninguno / ninguno | `DECISION_PENDING_APPROVAL`; ausencia explícita |
| Recarga | Estado estricto; clases exactas; scores AFIB atol 1e-6, rtol 0 | `DECISION_PENDING_APPROVAL`; no refit |

El AdamW técnico de #126 no aprobó el optimizador científico. Batch 1 tampoco
demuestra viabilidad de épocas completas. No hay búsqueda entre alternativas ni
fallback automático de batch, precisión, dispositivo o arquitectura.
La reducción divide por el número de ejemplos, no por la suma de sus pesos:
con batch 1, esta última cancelaría el peso de clase. El helper específico TST
y su regresión mantienen el balance propuesto sin cambiar productores históricos.

La configuración conserva `PROPOSED_PENDING_OPERATOR`. Para ejecutar se exigen
tres declaraciones externas vinculadas a hashes: aceptación de receta, aceptación
del gate histórico y GO individual del screening con snapshot de ledger y
lecturas/costes autorizados. El software verifica contenido y procedencia; no son
firmas criptográficas ni un mecanismo de autorización externo al operador.
No se generan esos documentos en Fase A.

## 5. Matriz del gate #126 → #137

| Invariante o recorrido | #126 | Cobertura nueva / límite | Dictamen |
|---|---|---|---|
| Modelo, longitud, dtype y posiciones | Hash y lote artificial B1/L3600/FP32 | Fuentes históricas ancladas sin edición | Cobertura técnica histórica |
| Atención y precisión | Math-only, sin AMP/TF32/fastpath | Misma política propuesta | Conservar y revisar identidad |
| BN, backward y AdamW | Una actualización; estados finitos | Fixtures de BN train/eval y balance | No acredita entrenamiento prolongado |
| Recarga | Equivalencia del fixture técnico | Checkpoint científico y selección con fixtures | Sin recarga científica real todavía |
| Lectura real y población | No ejecutadas | Guardas y metadatos; fixtures | No acredita ejecución real |
| Épocas, parada y primer máximo | No ejecutados | Trainer y pruebas artificiales | Ingeniería, no resultado predictivo |
| Costes y evaluación 2×3 | No medidos científicamente | APIs #120 y fakes | `NOT_MEASURED` en datos reales |
| Memoria/tiempo de fit | No verificados | Guardas futuras | `NOT_VERIFIED` |

`gate_evidence` verifica hashes, JSON y prefijo histórico del ledger sin cargar
pesos. Los eventos 10–12 siguen RESERVED/STARTED/COMPLETED; el digest de la
cobertura histórica no depende de consumos posteriores legítimos. La comprobación
no convierte por sí sola el gate en PASS.

**Dictamen provisional: `GATE_PENDING_POLICY_DECISION`.** #135 permite justificar
invariantes y fixtures para solicitar el único screening sin repetir initial,
pero el responsable todavía debe aceptar que esa cobertura basta. La regla de
igualdad completa smoke/receta de #136 no es una política universal del ledger.
Otra ejecución smoke TST no tiene encaje automático: el initial ya terminó
COMPLETED y no constituye antecedente fallido para retry. Si la cobertura se
considera insuficiente, Fase B permanece `BLOCKED_BEFORE_RESERVATION`.

## 6. Recorrido de ingeniería y persistencia

`tst_zerveas_preregistration.py` separa receta, runtime, evidencia y aprobaciones.
`tst_zerveas_training.py` implementa preparación identidad, soporte efectivo,
pesos train-only, épocas, BN train/eval, primer máximo y checkpoints estrictos.
`tst_zerveas_experiment.py` solo expone descripción estática y un futuro screening.
No ofrece smoke, retry, resume ni recuperación de un intento consumido.

Se reutilizan `evaluation_guards`, `fcn_data` (sin su normalizador),
`AttemptLedger`, `classical_g2_workflow`, `operational_evaluation` y
`cost_protocol`/`fcn_costs`. El mutex común está en el directorio del ledger;
no se crea uno privado que permita concurrencia con otras familias. El wrapper
de reserva rechaza IDs existentes antes de la vía histórica de reconciliación.

La validación de receta/gate/GO precede a metadatos, recursos y reserva; las
amplitudes solo se leerían en el worker STARTED autorizado. Se revalidan código,
configuración, población, autorización, UUID y versiones antes de ejecutarlo.
La integración de costes corrige atribuciones FCN a TST y conserva el contrato.
La revisión final corrige además el orden dentro del worker: comprueba el
alcance de la autorización externa antes de consultar la evidencia histórica
del gate, cuya validación completa se mantiene después.

Curva, selección, checkpoints, exclusiones y tiempos se guardan progresivamente.
La telemetría del fit se persiste antes de recarga y benchmark; un fallo posterior
no convierte sus medidas en cero ni obliga a repetir el entrenamiento. La recarga
conserva la selección canónica; la inferencia no puede modificar parámetros o BN.

Los fallos se conservan con motivo. El supervisor común registra censura por
tiempo/RSS y una interrupción del supervisor como INTERRUPTED. Una excepción
KeyboardInterrupt exclusiva del hijo se registra como FAILED con ese motivo por
la infraestructura histórica en `worker_result.json`; el ledger conserva
`WORKER_EXIT_1` como razón del fallo supervisado. No se cambia esa semántica ni
se presenta como COMPLETED. Una terminación forzada puede dejar únicamente snapshots anteriores,
que se identifican como parciales, sin inventar un tiempo final.

Costes #120: diez calentamientos, cien IDs prefijados, batch 1. Carga/I/O quedan
identificados por separado; la latencia de entrada residente incluye preparación,
transferencias, modelo y retorno. Model-only es complementaria; el tiempo del
smoke y la cadencia de captura no sustituyen costes científicos. No se infiere
un speedup entre fronteras o entornos distintos.

Los máximos de memoria se consultan al completar el benchmark: RSS es el máximo
acumulado desde el inicio del worker y CUDA desde el único reset anterior a la
construcción del modelo. Incluyen ajuste, recarga y benchmark; no son picos
exclusivos del fit o de inferencia ni máximos hasta la terminación del proceso.
#120 exige magnitud, unidades y origen, pero no picos independientes por fase;
el instante final sigue el precedente de #123. El registro se reconstruye con
las mismas diez observaciones de calentamiento y cien de medición, sin repetir
predicciones, cambiar el esquema ni crear artefactos. El tiempo de fit conserva
su frontera independiente y su persistencia anterior al benchmark.

## 7. Recursos y presupuesto observados

Preflight futuro: RAM disponible ≥4 GiB, cuatro hilos, GPU/UUID utilizables,
RSS por worker ≤10 GiB y pared ≤7.200 s. VRAM libre ≥4 GiB procede de #135
§11.3, no de un requisito nuevo deducido del éxito técnico. Una campaña GPU y un
escritor del ledger a la vez. No se ha sondeado CUDA ni disponibilidad actual.

Atención densa FP32: B×4×3600²×4 = B×207.360.000 bytes por matriz/capa.
Una matriz por cada capa suma aproximadamente 0,386 GiB con B1 y 6,180 GiB
con B16, antes de autograd/dropout/otros intermediarios. Es una hipótesis de
almacenamiento denso, no una medición ni prueba de OOM. El pico histórico B1
fue 1,296 GiB asignado/1,381 GiB reservado; no se extrapola al fit.

Ledger observado: **42 eventos**, cero activos, SHA-256
`c7600f312639566030800427150c977e19a32dcebd8718735759e8b06bfa4cfd`.
Fits 9/36; screenings 7/9; smokes 7/11; retries 0/2; QRS 1/2.
No existe reserva #137. Una reserva futura consumiría un fit/screening incluso
si falla: 10/36 y 8/9; no consumiría otro smoke ni retry. Esto no es GO.
El límite propio sigue siendo un screening, cero smokes nuevos, retries,
refinamientos o QRS. El saldo global no es fungible.

## 8. Pruebas e integridad de la entrega

Las únicas pruebas permitidas son fixtures artificiales CPU cortos, con ledger
temporal. El arnés bloquea datos/modelos/informes/autorizaciones reales, CUDA,
red y escrituras fuera del TMP de fixtures. El forward TST permitido usa
explícitamente `for_cpu_fixture`, longitud 2–64; no ejecuta el TST L3600.
Las guardas Python complementan, sin sustituir, el sandbox del sistema.

Comando realmente ejecutado, usando el entorno del repositorio:

```bash
.venv-ritmos/bin/python -B ml/tests/run_issue137_safe_tests.py
```

Resultado integrado tras las correcciones finales del 23/10: **243 pruebas
distintas en 16,224 s; 0 fallos,
0 errores, 0 omisiones; salida 0**.

| Suite ejecutada | Casos distintos | Resultado |
|---|---:|---|
| `test_tst_zerveas_preregistration` | 30 | PASS |
| `test_tst_zerveas_training` | 34 | PASS |
| `test_tst_zerveas_experiment` | 55 | PASS |
| `test_operational_evaluation` | 29 | PASS |
| `test_attempt_ledger` | 45 | PASS |
| `test_cost_protocol` | 31 | PASS |
| `test_evaluation_guards` | 19 | PASS |
| **Total** | **243** | **PASS** |

Son 119 casos propios de #137 y 124 regresiones existentes efectivamente ejecutadas, no
una suma de ejecuciones de desarrollo. Las 162 pruebas históricas #126 no se
repitieron. El arnés registra `cuda_initialized=false`, `cuda_attempts=[]`,
`production_forwards=[]`, `authorized_metadata_opened=[]`, `network_attempts=[]`
y `forbidden_operations=[]`; cuatro procesos spawn protegidos y 71 forwards
de fixtures TST cortos CPU. No son minibatches experimentales ni smokes nuevos.
La lectura de metadata/hashes históricos para esta entrega se realizó separada
del arnés, sin amplitudes, carga de pesos ni ejecución de modelos.

Respecto a las 234 pruebas anteriores, se añaden nueve: cinco sobre rechazo
del GO inválido en el worker; tres sobre composición positiva, revocación tras
STARTED e inventario manipulado; y una sobre picos posteriores al benchmark.
La composición conserva `execute`, `worker`, `validate_result`, preregistro,
ledger y supervisor reales, dentro del TMP. Simula el proceso y el trabajo
científico mediante metadatos inventados; no acredita CUDA ni un fit real.
El arnés y sus protecciones permanecen idénticos.

Una ejecución anterior de 225 casos tuvo dos expectativas de tests incorrectas
y un error del arnés al eliminar un enlace simbólico artificial. Se corrigieron
el rechazo más temprano del GO incompleto, la comprobación de la causa del hijo
en `worker_result.json` y el unlink seguro del alias propio del TMP. Se añadieron
regresiones de validación de evidencias antes de la ejecución integrada final.
No se relajaron accesos a datos/CUDA ni se modificó infraestructura histórica.

El resultado anterior de 234 pruebas se conserva en
`/tmp/issue137_phase_a_safe_tests_final_20261023.log`, SHA-256
`e48384e4a7815db91dca4eeb86aaf61876fc6cc8af16d5db7a29cc997ed624d9`.
El log final tras las correcciones está en
`/tmp/issue137_correcciones_safe_tests_20261023.log`, SHA-256
`8505c2b5574320d8593b7d08742a26716cb9a48e8e2e7eeb4313dde7923d5b6a`.
Los artefactos en `/tmp` no equivalen a un respaldo externo permanente.

Integridad final: los 175 archivos de fuentes y evidencias de metadata incluidos
en el baseline privado permanecen idénticos. Los índices de desarrollo coinciden
con los SHA congelados de #120, y el manifiesto #103 conserva
`22e5a08a7bcd01e95cb4ccd105bc4e886f749cab5c80f28a1a841f31e4841607`.
No se leen amplitudes privadas para recalcular hashes. El ledger conserva su SHA,
42 eventos y presupuesto; no hay reservas o GO operativos #137. La comprobación
de whitespace incluye expresamente los nueve archivos nuevos no rastreados.

Solo los nueve archivos #137 son versionables. No se incorporan datos, modelos,
checkpoints, predicciones, autorizaciones o logs privados. Las evidencias futuras
permanecerían en rutas ignoradas identificadas por configuración. Los logs de
estas pruebas de ingeniería se conservan fuera del repositorio.

## 9. Matriz de aceptación y siguiente decisión

| Requisito | Estado actual | Evidencia / condición |
|---|---|---|
| A: receta separada y trazable | PARTIAL | Candidato explícito, aprobación científica pendiente |
| A: runner/trainer/persistencia | PASS de ingeniería local | Entrega técnica aceptada por el autor el 23/10/2026 |
| A: fixtures protegidos | PASS | 243 casos integrados, sin CUDA/datos reales/red |
| Gate histórico | BLOCKED | Evidencia intacta no sustituye aceptación expresa |
| Recursos del fit completo | NOT_VERIFIED | Históricos no garantizan ejecución futura |
| B: screening real | NOT_PERFORMED | Sin GO ni reserva |
| C: métricas científicas TST | NOT_PERFORMED | No atribuir resultados al fixture |
| C: costes científicos | NOT_MEASURED | Sin benchmark real |
| Integridad y presupuesto | PASS | Baseline e índices congelados intactos; cero mutaciones científicas |
| DoD integral #137 | PARTIAL | No marcar DONE ni solicitar cierre |

**Aceptación de ingeniería — 23/10/2026.** El autor acepta la Fase A como
entrega técnica preparada para la siguiente decisión científica, con las
243 pruebas protegidas reportadas y las identidades de §2. Esta aceptación
no aprueba la receta científica, el gate histórico ni el GO; tampoco autoriza
reservas, nuevos smokes, reintentos, inferencias sobre ECG o acceso a test.
La viabilidad temporal y de memoria del screening sigue `NOT_VERIFIED`.
La consolidación en Git permanece pendiente; no se declara terminada #137.

Próxima decisión: revisar el perfil candidato y la matriz de cobertura. Si el
autor acepta receta y gate, preparar después un preflight vigente y solicitar
el GO individual del único screening. No se ejecuta Fase B ni se acepta ninguna
excepción en nombre del autor. Commit, push y PR permanecen fuera del encargo.

## 10. Decisiones del autor y único screening autorizado

El autor aceptó la ingeniería de Fase A y autorizó su consolidación local en
`63709f12f9f9333d148028ebb066cd0e48339db5`, sobre la base de §2. Las 243 pruebas
de §8 siguen siendo evidencia de ingeniería: se comprobaron el log y su SHA
sin volver a ejecutarlas. No sustituyen la campaña científica posterior.

Las decisiones posteriores, expresas y separadas, fueron:

1. **Receta aprobada:** configuración y runtime de §2, sin modificación de
   arquitectura, entrada identidad, semilla 42, AdamW lr 0,001, batch 1,
   ponderación calculada solo desde train efectivo, máximo 60 épocas, paciencia
   8 y primer máximo estricto de macro-F1 de validation. Inicialización nueva,
   FP32/Math-only, sin scheduler, clipping, AMP ni TF32. No se afirmó optimalidad.
2. **Gate #126 aceptado con alcance limitado:** evidencia estable de §2 y
   fixtures protegidos de Fase A. Acredita el minibatch artificial histórico,
   no un entrenamiento científico, generalización o recursos actuales. No se
   repitió el smoke ni se reutilizaron sus pesos como inicialización.
3. **GO individual:** consentimiento expreso del responsable para una sola
   ejecución de `issue137_tst_screening_01`, con lectura de train/validation,
   evaluación, recarga y costes #120. Se aceptó el consumo de un fit y un
   screening incluso ante fallo, interrupción o censura. Test, retries,
   reanudaciones y cambios de receta quedaron excluidos.

El GO privado conservado está en
`ml/reports/rhythm_v1/issue137_campaign_v1/authorizations/issue137_tst_screening_01.json`,
SHA-256 `eb6aec4dc96037f18796f0591a6b8a8b44827202025d233b40b8a1d0dfdbcc1a`.
Se verificaron esquema y tipos exactos: 15 claves exteriores, siete de aceptación
de receta y ocho de aceptación del gate; operador `JorgeLopezGomez`, identidades
aprobadas, permisos `0600` y snapshot vigente del ledger. Se referencia su ruta
y hash, sin incorporar el archivo operativo ni su contenido al repositorio.

Los estados `PROPOSED_PENDING_OPERATOR` de la configuración y
`GATE_PENDING_POLICY_DECISION` de la descripción estática se mantienen como
antecedentes congelados. Las aceptaciones son externas, quedan enlazadas al sello
y se validaron antes de reservar; no se reescribió la configuración para aprobarla.

El runner oficial se invocó **una vez**, en una sesión observable y supervisada:

```bash
.venv-ritmos/bin/python -B ml/src/rhythm/tst_zerveas_experiment.py \
  --execute \
  --authorization ml/reports/rhythm_v1/issue137_campaign_v1/authorizations/issue137_tst_screening_01.json \
  --ledger-sha256 c7600f312639566030800427150c977e19a32dcebd8718735759e8b06bfa4cfd
```

Este bloque registra una ejecución ya consumida, **no una instrucción para
repetirla**. El primer bloqueo de la herramienta ocurrió antes de crear un
proceso o reservar; tras el consentimiento literal adicional del autor solo
hubo una invocación científica efectiva, con los eventos de §11.

## 11. Integridad de Fase B, ledger e inventario

Auditoría posterior de solo lectura, 23/10/2026: **PASS**. Se verificaron bytes,
JSON, identidades y cálculos sobre predicciones existentes; no se cargaron pesos,
leyeron amplitudes, ejecutaron modelos ni escribieron artefactos científicos.

La cadena comprobada es GO → sello → preregistro de reserva → worker →
supervisor → resultado terminal → manifiesto de once artefactos. El preregistro
del sello coincide con RESERVED; el worker enlaza el sello y el resultado
enlaza los hashes reales del worker y supervisor. El evento terminal enlaza el
hash del resultado. Configuración y runtime actuales coinciden con el sello.

| Evento del único intento | UTC, 23/10/2026 | Estado |
|---|---|---|
| 43 | 13:17:51.197076 | RESERVED |
| 44 | 13:17:51.209413 | STARTED |
| 45 | 14:54:49.954658 | COMPLETED |

En Europe/Madrid corresponden a 15:17:51 y 16:54:49. El runner terminó con
salida 0 y sin razón de fallo del supervisor. El prefijo original de 42 eventos
conserva el SHA `c7600f312639566030800427150c977e19a32dcebd8718735759e8b06bfa4cfd`.
Ledger final: **45 eventos**, SHA-256
`e45a0a5bd27c784ec1674d28da4e4a3befef04c77f3f72400126bd1f9f63cd09`.
Cero intentos activos, cero borradores y ningún screening TST adicional.

| Categoría global | Consumido / límite |
|---|---:|
| Fits científicos | 10/36 |
| Screenings | 8/9 |
| Smokes | 7/11 |
| Retries técnicos | 0/2 |
| QRS | 1/2 |

La campaña añadió un fit y un screening respecto a §7. No consumió otro smoke
ni retry. Los saldos conservan sus categorías no fungibles y no autorizan otra
reserva, un refinamiento o una reasignación automática.

Para resolver las rutas del manifiesto se usan dos raíces privadas:

- `reports/` = `ml/reports/rhythm_v1/issue137_tst_zerveas_v1/issue137_tst_screening_01/`.
- `models/` = `ml/models/rhythm_v1/issue137_tst_zerveas_v1/issue137_tst_screening_01/`.

El campo `payload.artifacts` de `reports/worker_result.json` contiene exactamente
los **once artefactos obligatorios** siguientes; todos coinciden en tamaño y SHA:

| Artefacto sellado | Bytes | SHA-256 |
|---|---:|---|
| `models/checkpoint.pt` | 3.052.200 | `cf027ac3c84f21d434f5fa2d999005966838c446e1c91733f9e794dcca72403e` |
| `models/executed_config.json` | 7.145 | `1f909d7f310a5b53b145dd66207bc6c9a3fe709ca2dc0cdcb396b84493685e48` |
| `reports/cost_observations.json` | 53.502 | `a79b5cb6f5fb70c42b756ef7be6a924be9f26b2b5b755605e707bf137bc66577` |
| `reports/costs.json` | 43.070 | `891080f799f4b3d067f09f5acbaacefab8e6b467c1485faa7cc25c15d26526bf` |
| `reports/curve.json` | 7.089 | `2bd56dc4fd2ae7325c415f645b60f50c1120ee3d0cc1b5b9e2aaff0731f01c3c` |
| `reports/fit_telemetry.json` | 1.134 | `df2af0986bdd708c4e76b5f4df03ef95226e93e27b69cce874403c95431bf81e` |
| `reports/prebenchmark_summary.json` | 211.956 | `e6493537b22019ede93b5c6fc7d41e75385b190b14b25b3eec6ee26134f8053d` |
| `reports/preparation.json` | 555.139 | `376508c074596f8c7ebf750e7056cdb8ecd83a3a6f648cf4357d84a10736851b` |
| `reports/reload_predictions.json` | 113.469 | `a558f950549be0d744c5e3d85f150f719855a601db87cf6b36ad0c11374371c2` |
| `reports/selected_predictions.json` | 323.823 | `37c4d06e4c191914ab28b7565c2b34a49e850a7fa1405fc72ec373075ef5b805` |
| `reports/summary.json` | 211.988 | `d5138ee1943bebaa23647ab1316ab0e7422068daa79863721de3c716d7c5a6c4` |

El checkpoint se verificó únicamente leyendo bytes para calcular su hash,
**sin deserializarlo**. Los seis auxiliares de control siguientes no se cuentan
como parte de esos once:

| Auxiliar en `reports/` | Bytes | SHA-256 |
|---|---:|---|
| `attempt_seal.json` | 26.840 | `e34c94ed1b4c0ad891b43711c59591bcd830efb6480a028ebd81fbb5efd037be` |
| `resource_precheck.json` | 363 | `83481f60770178d79c8c07b89866e1623e4d6ade81a0a06c38f2d4d08794e133` |
| `result.json` | 509 | `3d34a776c48849d09af56540ac90aa76d97326ab92369adcfe9c19e64d789517` |
| `supervisor.json` | 219 | `58128a847cedc5c79e803c4c5d7fb6a3525ec64b12fc484aa90daf39575d423a` |
| `worker_result.json` | 1.446 | `022f7d26f2a24cdc90c4be72b29ce555ad884191ef6a06793a2fa0c58e82f952` |
| `worker_started.json` | 52 | `be61e463cc82e13adc32aeab79e03bec018e72a0e8c8d58bb4bfcd675fa30e4f` |

No se publican pesos, autorizaciones, arrays, predicciones individuales ni listas
de IDs de ventanas. La persistencia privada verificable no equivale por sí sola
a disponibilidad pública de los datos o a reproducción en otra máquina.

## 12. Entrenamiento real y selección del checkpoint

Fuentes: `reports/curve.json`, `reports/fit_telemetry.json`,
`reports/prebenchmark_summary.json` y `reports/summary.json`, identificados en §11.
La población efectiva conserva **4.165 train = 3.883 N + 282 AFIB** y
**1.154 validation = 1.019 N + 135 AFIB**, sin exclusiones técnicas adicionales.
Esto no elimina las exclusiones previas de construcción #103 ni acredita calidad
clínica. El balance se calculó exclusivamente desde train efectivo; sus pesos
FP32 son N=0,5363121032714844 y AFIB=7,384751796722412.

Se completaron **23 épocas** con seed 42, batch 1 y la receta aprobada. La pared
del fit es **5.792,078267046003 s**. Sus fases registradas son entrenamiento
5.396,318077586009 s, validation 395,02874607099875 s y selección
0,685947992005822 s; no se sustituyen por la duración del worker de §14.

Se reconstruyeron las métricas de las **23 matrices** de la curva y sus
contadores de paciencia. Las mejoras estrictas aparecen en las épocas
**1, 2, 3, 7, 12, 14 y 15**. La época 15 alcanza el primer máximo global;
las ocho épocas siguientes no lo superan y producen `patience_8` en la 23.
No se alcanzó el máximo de 60 épocas ni hubo censura por tiempo o memoria.

| Época | Macro-F1 validation | Paciencia |
|---:|---:|---:|
| 1 | 0,238977 | 0 |
| 2 | 0,296915 | 0 |
| 3 | 0,349764 | 0 |
| 4 | 0,114449 | 1 |
| 5 | 0,107912 | 2 |
| 6 | 0,107912 | 3 |
| 7 | 0,517772 | 0 |
| 8 | 0,123159 | 1 |
| 9 | 0,441316 | 2 |
| 10 | 0,428381 | 3 |
| 11 | 0,422822 | 4 |
| 12 | 0,571399 | 0 |
| 13 | 0,430365 | 1 |
| 14 | 0,572285987565758 | 0 |
| **15** | **0,5722984063112194** | **0** |
| 16 | 0,487017 | 1 |
| 17 | 0,468692 | 2 |
| 18 | 0,475020 | 3 |
| 19 | 0,433759 | 4 |
| 20 | 0,456430 | 5 |
| 21 | 0,468937 | 6 |
| 22 | 0,460496 | 7 |
| 23 | 0,468937 | 8 |

Los redondeos de esta tabla son de presentación; la selección utiliza los
valores completos persistidos. La pérdida ponderada de train no desciende
sostenidamente: mínimo 8,673571670772027 en época 5, máximo 32,633862205423334
en época 21 y valor final 26,65225668061427. Las épocas 5/6 predicen AFIB en
1.151/1.154 ventanas; las 21/23 predicen todo N. Se observa oscilación de las
decisiones agregadas, sin atribuir su causa a arquitectura, BatchNorm,
optimizador o desbordamiento a partir de esta única ejecución.

| Indicador | Época 14 | Época 15 seleccionada |
|---|---:|---:|
| N correctamente clasificadas | 860/1.019 | 987/1.019 |
| AFIB detectadas | 46/135 | 20/135 |
| Sensibilidad AFIB | 34,0741 % | 14,8148 % |
| F1 N | 0,8739837398373984 | 0,9306930693069307 |
| F1 AFIB | 0,27058823529411763 | 0,21390374331550802 |
| Macro-F1 | 0,572285987565758 | 0,5722984063112194 |

La ganancia de macro-F1 es solo **0,000012418745461428848**, mientras la
sensibilidad AFIB cae 19,2593 puntos porcentuales. El aumento de F1 N compensa
por muy poco la caída de F1 AFIB en su media. Seleccionar 15 es exactamente lo
preregistrado: macro-F1 no equivale a maximizar sensibilidad AFIB. No se
sustituye retrospectivamente por 14 ni se cambia el criterio al ver resultados.

## 13. Evaluación operacional, grupos, puntuaciones y recarga

Fuentes finales: `reports/summary.json.metrics` y
`reports/selected_predictions.json.metrics`, idénticos. Se contrastaron las
decisiones persistidas con las referencias de desarrollo, sin nuevas predicciones.
Matriz 2×3, filas reales N/AFIB y columnas N/AFIB/unavailable:

| Real | N | AFIB | unavailable |
|---|---:|---:|---:|
| N | 987 | 32 | 0 |
| AFIB | 115 | 20 | 0 |

| Métrica principal de validation | Valor |
|---|---:|
| Macro-F1 | 0,5722984063112194 |
| Balanced accuracy | 0,5583724057718169 |
| Precisión N | 0,895644283121597 |
| Recall N / especificidad operacional AFIB | 987/1.019 = 0,9685966633954858 |
| F1 N | 0,9306930693069307 |
| Precisión AFIB | 20/52 = 0,38461538461538464 |
| Sensibilidad AFIB | 20/135 = 0,14814814814814814 |
| F1 AFIB | 0,21390374331550802 |
| Cobertura | 1.154/1.154 = 100 % |
| unavailable | 0 |

| Grupo | N reales | AFIB reales | N→N | N→AFIB | AFIB→N | AFIB→AFIB |
|---|---:|---:|---:|---:|---:|---:|
| 108 | 179 | 0 | 178 | 1 | 0 | 0 |
| 116 | 179 | 0 | 156 | 23 | 0 | 0 |
| 118 | 179 | 0 | 178 | 1 | 0 | 0 |
| 203 | 0 | 126 | 0 | 0 | 106 | 20 |
| 209 | 161 | 0 | 161 | 0 | 0 | 0 |
| 212 | 179 | 0 | 179 | 0 | 0 | 0 |
| 217 | 0 | 9 | 0 | 0 | 9 | 0 |
| 233 | 142 | 0 | 135 | 7 | 0 | 0 |

Cada grupo tiene cobertura 100 % y cero unavailable. Recall de la clase presente:
N en 108/118=178/179, 116=156/179, 209=161/161, 212=179/179 y 233=135/142;
AFIB en 203=20/126 y 217=0/9. Recall y F1 de la clase ausente son NA; macro-F1
y balanced accuracy binarias por grupo también son NA. No se imputan ceros ni
se promedian como si todos los sujetos aportaran ambas clases.

Las veinte AFIB detectadas proceden de 203, que aporta 126/135=93,33 % del
soporte AFIB de validation. El grupo 217 conserva cero detecciones sobre nueve
ventanas. En train se mantiene el soporte 111/169/2 de 201_202/210/222. La
cobertura completa significa disponibilidad de respuesta, no sensibilidad alta,
calidad clínica o independencia estadística entre ventanas del mismo sujeto.

Las puntuaciones softmax AFIB guardadas presentan **1.144/1.154=99,1334 %**
de valores exactamente en los extremos: 1.094 ceros, 50 unos y diez valores
interiores; todos finitos. De 147 errores, 141 tienen puntuación extrema.
La metadata declara `TST_Zerveas_softmax_AFIB` y `calibrated=false`. Se documenta
la saturación de la salida almacenada, sin inferir su causa ni interpretar los
scores como probabilidades clínicas calibradas.

La evidencia posterior `reports/reload_predictions.json` acredita recarga
**VERIFIED**: mismos 1.154 IDs en el mismo orden, clases y motivos idénticos,
`classes_exact=true`, diferencia máxima de scores **0,0**, tolerancia
`atol=1e-6`, `rtol=0`. Se compararon los JSON ya guardados; no se cargó el
checkpoint ni se repitió inferencia durante esta auditoría.

## 14. Costes medidos, recursos y fronteras

`reports/costs.json.status=MEASURED`, contrato `rhythm_cost_record/1.1.0`.
Se reconstruyeron los resúmenes desde `reports/cost_observations.json`:
**diez calentamientos y cien mediciones**, batch 1, IDs prefijados y orden
exacto de #120; cien decisiones disponibles, cero fallos y cero faltantes.
Hash de los IDs de coste:
`d74e71e847a920c00fda7e9d1b6985829d465414474dcf871721865aa422da3a`.

| Tiempo registrado | Segundos | Frontera |
|---|---:|---|
| Carga de desarrollo | 1,7319450340000913 | I/O inicial separado, `summary.loading_data_seconds` |
| Fit | 5.792,078267046003 | Desde preparación/balance ya terminados hasta fin del bucle fit |
| Worker supervisado | 5.817,251966095002 | Proceso científico completo, límite 7.200 s |
| Preparación de cien llamadas | 0,007993133993295487 | Suma de observaciones de preparación |
| Transferencias de cien llamadas | 0,03173213393165497 | Transferencias CPU/GPU registradas |
| Modelo en cien llamadas | 1,4898730760614853 | Subfase model-only registrada |
| Inferencia completa de cien llamadas | 1,538263929054665 | Suma de latencias completas independientes |
| Mediana residente batch 1 | 0,015317889501602622 | 15,3178895016 ms |
| p95 residente batch 1 | 0,015787538549557213 | 15,7875385496 ms; cuantil lineal |

Los diez warmups se excluyen de mediana/p95. Las subfases no se fuerzan a sumar
la latencia completa. La frontera residente parte de una ventana en memoria e
incluye preparación, transferencias, predictor y retorno; excluye carga inicial
de datos/modelo, entrenamiento, calentamientos y espera de adquisición. No se
midió un E2E de adquisición, transporte, colas, servicio o interfaz, ni una
latencia clínica de diez segundos. G1/G2 son `NOT_APPLICABLE`, con razón y
valor nulo; no costes aplicables ausentes sustituidos por cero.

| Recurso | Valor | Alcance/origen |
|---|---:|---|
| Parámetros totales/entrenables | 758.274 / 758.274 | Conteo real del modelo |
| RSS máximo del registro de costes | 1.710.686.208 bytes | Máximo OS desde nacimiento del worker, consultado tras benchmark |
| CUDA máximo asignado | 1.397.867.008 bytes | Desde reset anterior al modelo hasta final del benchmark |
| CUDA máximo reservado | 1.484.783.616 bytes | Mismo intervalo |
| RSS pico muestreado del supervisor | 1.711.915.008 bytes | 115.659 observaciones a 0,05 s durante el worker |
| Checkpoint serializado | 3.052.200 bytes | Inventario sellado §11 |
| Inventario de despliegue del registro | 3.573.896 bytes | 24 archivos de modelo, receta, lock y fuentes identificados |

RSS/CUDA de costes incluyen ajuste, recarga y benchmark; no son picos separados
por fase ni necesariamente máximos hasta terminar el proceso. El muestreo del
supervisor y la consulta OS tienen fronteras y momentos diferentes; sus valores
no se fuerzan a coincidir. El inventario no es memoria de ejecución ni tamaño
de una aplicación completa desplegada.

Entorno persistido: Ryzen 7 5800H, RTX 3060 Laptop de 6 GiB, driver 595.99.02,
Python 3.12.3, PyTorch 2.10.0+cu128, CUDA runtime 12.8, NumPy 2.4.4 y psutil
7.2.2; cuatro hilos, seed 42, FP32/Math-only, sin AMP/TF32. El sello registra
VRAM libre 6.073.352.192 bytes, RAM disponible 8.731.402.240 bytes y cero
procesos compute antes de reservar. El precheck posterior registra RAM
8.689.434.624 bytes. Son sondeos distintos, ambos superiores a 4 GiB;
no se atribuyen a disponibilidad futura. Se respetaron RSS ≤10 GiB,
pared ≤7.200 s y exclusión global de campañas mediante mutex común.

`fit_telemetry.json` y `prebenchmark_summary.json` conservan `NOT_MEASURED`
para costes, y la telemetría `NOT_VERIFIED` para recarga: son snapshots
**anteriores** a esas etapas. `reload_predictions.json` y el `summary.json`
final acreditan el recorrido posterior. No se alteran los snapshots para
ocultar la cronología. La viabilidad quedó observada para esta campaña concreta;
no se extrapola a batch mayor, 60 épocas o disponibilidad futura.

## 15. Comparación documental con referencias de desarrollo

Se usaron exclusivamente predicciones y métricas ya persistidas, sin ejecutar
modelos. Se verificaron **los mismos 1.154 IDs y orden, etiquetas, ocho grupos
y denominadores** contra el índice común. Hash de IDs ordenados:
`bf110fcc7728f1fd068e60e257415dc73e1c722cb3c00739975de15ba764aa6f`;
referencias `{window_id,target_class,group_id}`:
`ea6f2bf3c45fa108bdd89156aea65580cf20a6b3b6a0ff7cfc61ee3ac4dcbc01`.
El índice común conserva el SHA de #120. Las matrices históricas 2×2 de
Dummy/RF admiten la columna unavailable=0; no se borran ventanas.

Los hashes de población del preregistro no son intercambiables: #136 serializa
además `split` en cada fila y obtiene `345255228605b2f099d5a2da335252a1194e4b6d1c657b485c5563955f6aa54c`;
TST/Andreotti usan `a6995d9d938558f3aaea04eb589f42acbcf98a67cd3d946bd51966133d1d2dab`.
Se reconstruyeron ambas recetas sobre las mismas filas; la diferencia de
serialización no representa distinta población.

Todos los métodos siguientes tienen cobertura **100 %**, cero unavailable,
MLII/mV/360 Hz y ventanas de desarrollo de 10 s. Métricas redondeadas a seis
decimales; las fuentes de §16 conservan precisión completa.

| Método / fuente | Estado real | Macro-F1 | BA | Recall AFIB | Recall N | F1 AFIB | F1 N |
|---|---|---:|---:|---:|---:|---:|---:|
| Dummy #109, A | Fit histórico completado/verificado | 0,468937 | 0,500000 | 0,000000 | 1,000000 | 0,000000 | 0,937874 |
| RF-G2 10 s #103/#109, B | Histórico ejecutado, reutilizado sin nuevo fit | 0,463447 | 0,481623 | 0,007407 | 0,955839 | 0,011050 | 0,915844 |
| SVM-RBF G2 #127, C | COMPLETED | 0,443434 | 0,438538 | 0,037037 | 0,840039 | 0,033003 | 0,853865 |
| LightGBM G2 #127, D | COMPLETED | 0,468937 | 0,500000 | 0,000000 | 1,000000 | 0,000000 | 0,937874 |
| FCN-Wang #123, E | COMPLETED | 0,695932 | 0,704209 | 0,488889 | 0,919529 | 0,466431 | 0,925432 |
| BiLSTM #136, F | FAILED; métricas conservadas | 0,621250 | 0,616301 | 0,311111 | 0,921492 | 0,326848 | 0,915651 |
| TCN #136, G | COMPLETED | 0,612495 | 0,762167 | 0,814815 | 0,709519 | 0,406654 | 0,818336 |
| ResNet-Andreotti #138, H | INTERRUPTED; métricas parciales | 0,813359 | 0,772649 | 0,562963 | 0,982336 | 0,663755 | 0,962963 |
| TST-Zerveas #137, I | COMPLETED | 0,572298 | 0,558372 | 0,148148 | 0,968597 | 0,213904 | 0,930693 |

Son comparables como **observaciones descriptivas sobre desarrollo**, sin
equiparar campañas completadas y parciales. FCN selecciona época 14; BiLSTM
conserva nueve épocas/checkpoint 1; TCN 22/14; Andreotti 14/11 y TST 23/15.
BiLSTM mantiene FAILED por el fallo posterior de metadatos de costes y la
excepción aceptada en #136. Andreotti mantiene INTERRUPTED por KeyboardInterrupt,
sin parada normal, recarga final ni costes integrales; la aceptación de #138
por fallo documentado no cambia ese estado.

AFIB detectadas en 203/217, sobre 126/9: Dummy 0/0, RF 1/0, SVM 5/0,
LightGBM 0/0, FCN 66/0, BiLSTM 39/3, TCN 110/0, Andreotti 76/0 y TST 20/0.
La concentración del soporte y las métricas por sujeto impiden interpretar las
ventanas como replicaciones independientes de generalización entre pacientes.

La preparación temporal común es identidad; las transformaciones propias
permanecen distintas: G2 para clásicos, StandardScaler train-only en SVM,
normalizador global train-only en FCN, identidad externa en BiLSTM/TCN/TST y
z-score por ventana en Andreotti. Cambian batch, optimizador y definición de
reducción ponderada; las pérdidas train no representan una función numérica
idéntica. Se comparan sistemas preregistrados, no un efecto causal aislado de
la arquitectura. Los RF de otras duraciones no se mezclan con esta población;
RF-G1G2 #122 permanece `NOT_PERFORMED`, sin métricas comparables ni cambios
en su bloqueo. No se utiliza #85 ni una evaluación de test.

| Método | Fit registrado, s | Mediana / p95 completos, ms | Alcance de la evidencia |
|---|---:|---:|---|
| Dummy | 0,001536 | 0,849943 / 0,923551 | Histórico #109, preparación+G2+predictor CPU |
| RF-G2 | 0,261509 | 23,756488 / 24,264494 | Histórico #103; RSS máximo NOT_RECORDED |
| SVM-G2 | 0,934382 | 1,886637 / 2,024134 | Integral #127 MEASURED, CPU |
| LightGBM-G2 | 0,978917 | 2,352101 / 2,546896 | Integral #127 MEASURED, CPU |
| FCN | 235,036626 | 1,066891 / 1,125165 | MEASURED, GPU y normalizador propio |
| BiLSTM | NOT_MEASURED | NOT_MEASURED | Costes integrales ausentes; pared supervisada no reconstruye fit |
| TCN | 349,690333 | 2,503867 / 2,725448 | MEASURED, GPU |
| Andreotti | NOT_MEASURED | NOT_MEASURED | No completó benchmark ni persistió tiempo final de fit |
| TST | 5.792,078267 | 15,317890 / 15,787539 | MEASURED, frontera de §14 |

Se conservan las diez observaciones de calentamiento/cien mediciones B1
prefijadas. Para SVM/LightGBM la fuente integral es
`integral_costs_v1.json.record.status=MEASURED`; sus `costs.json` model-only
siguen `PARTIALLY_MEASURED` y no sustituyen esa evidencia. RF/Dummy incluyen G2;
FCN incluye normalización y transferencia. No se infieren speedups entre CPU,
GPU, fechas, recetas, inventarios o fronteras diferentes.

TCN/TST comparten GPU física, driver 595.99.02 y población de coste, pero no
condiciones idénticas: TCN entrenó B16 y TST B1/Math-only. Sus fingerprints de
hardware difieren por la RAM total registrada (16.066.904.064 frente a
16.066.895.872 bytes); se comprobó la receta del fingerprint y el mismo UUID
GPU, sin inferir que se usaran equipos distintos. TCN mide la llamada completa
del trainer; TST empieza el cronómetro tras preparar y calcular balance. TCN
captura picos antes del benchmark y TST después. Tampoco sus subfases predictor
tienen controles idénticos. FCN registra driver 595.91.07 y otra frontera del
fit, con máximos entre procesos. Estos costes son descriptivos; no permiten
ratios causales de entrenamiento, memoria o arquitectura.

El resultado negativo de sensibilidad de TST se conserva. No se selecciona
ganador, finalista, nuevo umbral o checkpoint alternativo. La selección y la
consulta reiterada de validation durante desarrollo impiden tratar esta tabla
como test independiente; no demuestra eficacia clínica o transferencia a A0/ADC.

## 16. Fuentes concretas de la comparación

Cada letra de §15 corresponde a la evidencia original siguiente. Las rutas
relativas referencian artefactos JSON locales de evidencia; solo se incorporan
resúmenes y hashes, sin copiar sus predicciones individuales.

| Fuente | Identificador original | Métrica / decisión guardada y SHA-256 |
|---|---|---|
| A, [#109](issue_109_referencias_iniciales_cierre.md) | `issue109_dummy_20261013T103409990110Z` (execution_id histórico) | [metrics.json](../../ml/reports/rhythm_v1/issue109_initial_baselines_v1/metrics.json), `4d52732bb92482f83c379d39f89d433187de9ebf3071a96f4bd7c58b0f8e038b` |
| B, [#103](issue_103_dataset_desarrollo_ritmos.md)/#109 | Experimento `rhythm_duration_comparison_v1`, candidato `rf_g2_10s`; ID individual original NOT_RECORDED | [rf_g2_10s_result.json](../../ml/reports/rhythm_v1/issue103_duration_v1/rf_g2_10s_result.json), `00d62640f90d78d85c624a7daeac19dd1d62b93b884cf47c2de907fee371244a` |
| C, [#127](issue_127_svm_rbf_lightgbm_g2.md) | `issue127_svm_fit_01` | [metrics.json](../../ml/reports/rhythm_v1/issue127_classical_v1/issue127_svm_fit_01/metrics.json), `073b8557561ef4bf75812888325ada2dde1e1522b6692b542a88d97c83fa4c12` |
| D, #127 | `issue127_lightgbm_fit_01` | [metrics.json](../../ml/reports/rhythm_v1/issue127_classical_v1/issue127_lightgbm_fit_01/metrics.json), `c898f18e287f38d2904ec0d93f5fcd106b48a3e9ed6019f021122e4014b2d689` |
| E, [#123](issue_123_fcn_inicial_ritmos.md) | `issue123_fcn_screening_01`; ledger COMPLETED, result `ISSUE123_COMPLETED_LOCAL` | [selected_predictions.json](../../ml/models/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/selected_predictions.json), `2206789907fd0bec78fc653059b1110002503acf2dbb0fa9e50ed75cdc7d5847` |
| F, [#136, §19](issue_136_bilstm_tcn_ritmos.md) | `issue136_bilstm_screening_01`, FAILED | [selected_predictions.json](../../ml/reports/rhythm_v1/issue136_bilstm_v1/issue136_bilstm_screening_01/selected_predictions.json), `98585c838b5f3a88fd2e2c56ef0eb17cc16a6aa298b106d968f26e6c6aa2501f` |
| G, #136 | `issue136_tcn_screening_01`, COMPLETED | [selected_predictions.json](../../ml/reports/rhythm_v1/issue136_tcn_v1/issue136_tcn_screening_01/selected_predictions.json), `6aace4a026035f228fd3e891f593e6a86281a557b02348837d85c2f9f21cb8b5` |
| H, [#138, §19](issue_138_andreotti_resnet_ritmos.md) | `issue138_andreotti_screening_01`, INTERRUPTED | [selected_predictions.json](../../ml/reports/rhythm_v1/issue138_andreotti_v1/issue138_andreotti_screening_01/selected_predictions.json), `01b3109cfe68bad8138f91926b5b06b3d68495ff06349d8c8495b486e31753e0` |
| I, #137 | `issue137_tst_screening_01`, COMPLETED | `reports/summary.json` y manifiesto íntegro de §11 |

Fuentes de costes: históricos #103/#109 conservados en sus resultados;
SVM/LightGBM, `integral_costs_v1.json` en los directorios C/D, SHA respectivos
`8cf3c3d3b429d7c5b4bf007121998379ea218c1cff137575e9da749100201af9` y
`527f32ce87d5da9976d8a32deb50024a408132c1cb103e186a252ad737742aa0`;
FCN, [costs.json](../../ml/reports/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/costs.json), SHA
`316c9849aad2f0f75d9b8a82197a587374124041e117eb8d8967e65637348240`;
TCN, `costs.json` en G, SHA
`a2d28072d42204fcecef8bd1eaf64efb7d6ff940097cbc5359cbc8beb2fd091a`;
TST, §11. BiLSTM y Andreotti conservan explícitamente la ausencia de costes
integrales. Ninguna evidencia se reconstruyó mediante un nuevo predict.

## 17. Auditoría de Definition of Done y aceptación del autor

**Procedencia y límite de verificación.** La consulta de lectura del cuerpo y
comentarios de #137 mediante el conector GitHub volvió a devolver 404 el
23/10/2026. No acredita inexistencia ni constituye verificación remota directa.
**Fuente de la DoD: descripción original transcrita por el autor en la
conversación**, sin cotejo remoto. El autor aclaró el 23/10/2026 que el texto
estructurado recibido anteriormente era una reformulación preparada por ChatGPT
a partir de la descripción original que él había facilitado. Sus doce puntos
son un **desglose operativo de verificación derivado de la DoD original**, no
una enumeración literal de la issue de GitHub ni nuevos criterios de aceptación.
El acceso remoto directo permanece `NOT_VERIFIED_REMOTE`.

La rectificación de procedencia se conserva. En la entrega aceptada el
23/10/2026 también se corrige la cabecera: los doce controles son un desglose
analítico y no se atribuyen literalmente a GitHub. Las secciones 1–16 permanecen
intactas.

La DoD original transcrita por el autor establece:

> Receta y procedencia del gate técnico identificadas; fit realmente ejecutado
> o fallo de investigación transparente, con ledger, coste, artefactos y métricas.
>
> Sin fit: ingeniería preparada/PARTIAL o NOT_PERFORMED, nunca TST entrenado.
>
> Evidencias previstas: preregistro TST, runner/tests, dictamen e inventario local.
>
> Contrastar cada requisito anterior con su evidencia real; distinguir ingeniería,
> ejecución y validación.
>
> Revisar y aceptar la DoD final antes de marcar Done; registrar
> PARTIAL/BLOCKED/NOT_PERFORMED cuando falten requisitos.
>
> Identificar fuentes, pruebas efectivamente ejecutadas, versiones, límites y
> pendientes; sin datos privados o artefactos pesados publicados.

### 17.1. Contraste con la ficha local anterior

El bloque de DoD de `03_S10-03.md`, del paquete local preparado el 20/10/2026,
recoge las mismas obligaciones que el original transcrito, sin divergencias
materiales en ese bloque. La numeración en doce controles pertenece al análisis
posterior y no sustituye ni amplía esas obligaciones.

El contraste previo de fases y límites debe entenderse como análisis de la ficha
local, los protocolos y las decisiones documentadas, no como comprobación literal
de un cuerpo remoto completo. La política de VRAM procede de #135 y la selección
del checkpoint de #95 y del GO aceptado; no se atribuyen a una transcripción
literal de GitHub que no se pudo verificar. La reformulación intermedia tampoco
certifica campos administrativos ni cancela obligaciones de planificación.
Se mantienen los límites y las evidencias ya documentados, sin cambiarlos.

### 17.2. Desglose operativo de verificación derivado de la DoD original

| Control operativo derivado (numeración analítica) | Evidencia real | Resultado | Limitaciones | Pendiente |
|---|---|---|---|---|
| 1. Receta científica y procedencia del gate técnico identificadas. | §§2–5 y 10–11; aprobaciones externas, configuración/runtime/gate y sello | PASS | Gate artificial limitado; no equivalencia numérica upstream ni optimalidad | Ninguno técnico |
| 2. Fit realmente ejecutado o fallo de investigación transparente. | Único screening COMPLETED, 23 épocas, checkpoint15 y curva; §§11–12 | PASS, vía fit ejecutado | Sensibilidad AFIB baja; no acredita eficacia clínica | Ninguno científico |
| 3. Ledger, presupuesto y estado terminal correctamente conservados. | Prefijo42 intacto, eventos43–45 y cuotas; §11 | PASS | Saldo no fungible; no habilita otro intento | Ninguno |
| 4. Costes y artefactos persistidos. | Once artefactos y seis auxiliares, costes MEASURED; §§11 y 14 | PASS | Fronteras declaradas; no E2E de adquisición/plataforma | Conservar evidencias privadas |
| 5. Métricas y resultados científicos documentados. | Matriz2×3, clases, ocho grupos, NA, cobertura, curva y comparación; §§12–16 | PASS; revisión aceptada por el autor el 23/10/2026 | Validation de selección; observaciones descriptivas, no test | Integración pendiente |
| 6. Preregistro, runner y pruebas de ingeniería identificados. | Commit Fase A, runtime, preregistro del sello, 243 pruebas/log/SHA; §§6, 8, 10–11 | PASS | Fixtures históricos; no tests nuevos en esta fase | Ninguno técnico |
| 7. Dictamen e inventario de evidencias locales. | §11, catálogo §16 y dictamen de §17, rutas, tamaños y SHA | PASS | Persistencia privada no equivale a publicación o respaldo externo | Conservación posterior |
| 8. Contraste de cada requisito con su evidencia real. | Esta matriz y cobertura complementaria de §17.3 | PASS sobre DoD original transcrita | Sin cotejo remoto; controles derivados, no enumeración literal | Ninguno de contraste local |
| 9. Distinción explícita entre ingeniería, ejecución y validación. | Historia §§1–9; decisiones §10; campaña §§11–14; comparación §§15–16 | PASS | Evaluación de validation no es validación clínica | Ninguno |
| 10. Revisión y aceptación final de la DoD antes de marcar Done. | Decisión expresa del autor en la conversación, 23/10/2026 | PASS por aceptación formal del autor | Aceptación técnica y científica; no cierre administrativo ni integración | Publicación, revisión e integración posteriores |
| 11. Identificación de fuentes, versiones, pruebas efectivamente realizadas, límites y pendientes. | §§1–8 y 10–17; log histórico y fuentes contrastadas | PASS local | Horas reales NO_REPORTADAS; logs /tmp no son respaldo permanente | Conservar evidencias y registrar esfuerzo real cuando proceda |
| 12. Exclusión de datos privados y artefactos pesados de la publicación. | Solo informe versionable; rutas y hashes de evidencias privadas | PASS de preparación local | Esta consolidación no se ha publicado | Revisar diff y alcance antes de publicación autorizada |

La alternativa «fit realmente ejecutado o fallo de investigación transparente»
queda cubierta por el control 2; en esta campaña se cumple la vía de fit ejecutado,
sin exigir además un fallo. Si no hubiera fit o faltaran requisitos, se mantendrían
PARTIAL/BLOCKED/NOT_PERFORMED según correspondiera, sin presentar TST como entrenado.
Los controles 6–7 identifican preregistro, runner/tests, dictamen e inventario;
8–9 cubren el contraste y la distinción metodológica; 10 registra la revisión y
aceptación final expresas del autor el 23/10/2026; 11–12 cubren fuentes, pruebas realizadas,
versiones, límites, pendientes y exclusión de artefactos privados. El desglose
cubre la DoD original completa y no introduce un umbral predictivo nuevo.

### 17.3. Cobertura complementaria de la ficha local y los protocolos

| Marco o tarea | Evidencia | Resultado / límite |
|---|---|---|
| Fase A: arquitectura/versiones #126, identity sin normalizador externo FCN, optimizador/batch/checkpoint separados | §§2–4, 8 y 10; fuentes congeladas y receta aceptada | PASS; BN conserva estadísticas aprendidas desde train efectivo |
| Fase A: fixtures de runner, recuperación, costes y memoria; resolver gate antes de ejecutar | §8, aceptación §10 y sello §11 | PASS de ingeniería; se prueban rechazo de repetición y persistencia, sin habilitar reanudaciones ni recuperación automática |
| Fase B: autorización individual, seed42, 10s, máximo60, paciencia8, primer máximo estricto, receta aceptada y sin reselección de seed/threshold | §§10–12 | PASS; única reserva, 23 épocas y parada legítima por paciencia |
| Fase C: evaluación completa/grupo, unavailable, fallos, costes, checkpoint, resultados reales y NA | §§11–16 | PASS local; unavailable0, NA en clases/grupos sin soporte; estados adversos de otras familias visibles |
| Dependencias y gates: S10-01/#135, #95/#120/#126/#103/#104, RAM/VRAM, GPU, cuatro hilos, RSS y pared | §§1–8, 10–11 y 14; sello/prechecks/supervisor | PASS para la campaña realizada; sin certificar recursos futuros o estados administrativos por API |
| Concurrencia: una campaña GPU y un escritor del ledger; sin repetir smoke/initial/retry | Runner y mutex común, prefijo/sufijo del ledger, §§6 y 11 | PASS; un screening, cero smokes nuevos, retries, QRS o refinamientos |
| Marco científico: población, MLII/mV/360Hz, 3.600 muestras, identity, sujetos y 201/202 con relojes separados; no cambiar duración/stride/split/G2 | §§3, 10–13 y 15; índices y receta congelados | PASS; metadata/anotaciones fuera de X, balance/BN aprendidos en train efectivo |
| Evaluación/costes #120: matriz2×3, denominadores, clases/grupos, NA, diez warmups/cien IDs/B1 y fronteras separadas | §§13–14 | PASS; residentes/model-only/I/O distinguidos; sin inventar adquisición/E2E o speedup |
| Aceptación intermedia: receta/runner/gate resueltos; fixtures solos insuficientes; STOP antes de reservar si gate falla | §§10–11 y resultado real de Fase B | PASS; la campaña científica sí se ejecutó, no se sustituye por ingeniería |
| Presupuesto/exclusiones: un fit screening, sin PatchTST, nueva longitud, búsqueda, test o alteración #85 | §§10–11 y 15; Git y evidencias conservados | PASS de este alcance; no se seleccionan finalistas ni se concede autorización de test |
| Planificación: 5 h previstas, tiempo máquina separado, sin horas reales inventadas o ampliación de fechas | §1, §17.1 y tiempos §14 | Conservada; dedicación humana real NO_REPORTADA, sin deducirla del worker |
| Integración documental/GitHub | Consolidación documental para el commit local autorizado | PENDING_INTEGRATION; publicación, revisión remota, PR, merge y cierre administrativos pendientes |

**Dictamen previo a la aceptación: `DOD_READY_FOR_AUTHOR_ACCEPTANCE`.** Los requisitos técnicos y
científicos de la DoD original transcrita están respaldados, incluida la
campaña completa, recarga, costes y comparación documental. El rendimiento bajo
no constituye fallo de la DoD: no se exige alcanzar un umbral de calidad
predictiva.

**Aceptación formal del autor — 23/10/2026.** El responsable del proyecto acepta
expresamente la DoD técnica y científica de #137 tras revisar Fase C y sus
evidencias. El control 10 queda satisfecho mediante esa decisión del autor,
no mediante una aceptación del auditor. Se acepta el cumplimiento del protocolo
y de las evidencias exigidas, sin considerar TST el mejor modelo ni afirmar
rendimiento clínico suficiente. Permanecen las limitaciones documentadas:
sensibilidad AFIB baja, cero detecciones en 217, puntuaciones saturadas y
validation utilizada para selección, sin test independiente ni eficacia clínica
demostrada. Esta aceptación no autoriza nuevas ejecuciones, refinamientos,
reintentos, inferencias o acceso a test.

Estados finales de esta intervención: **A aceptada y versionada localmente;
B COMPLETED; C análisis y consolidación documental local realizados; entrega
aceptada formalmente por el autor**. Se contrastó la DoD original transcrita por
el autor mediante un desglose analítico de doce controles, conservando
`NOT_VERIFIED_REMOTE` para el acceso directo. La aceptación técnica y científica
no equivale a integración en GitHub, cierre de la issue o marcado Done.

Esta entrega registra la aceptación y constituye la consolidación documental
destinada al único commit local autorizado. La publicación de la rama, la revisión
remota, la integración y el cierre administrativo siguen pendientes y requieren
actuaciones posteriores autorizadas. No requieren repetir entrenamiento,
recarga, benchmark o smoke, seleccionar finalistas, abrir test o trasladar trabajo
a Sprint 11. Esta intervención modifica solo este informe; conserva código,
recetas, ledger, artefactos, resultados históricos y documentos de otras issues.
