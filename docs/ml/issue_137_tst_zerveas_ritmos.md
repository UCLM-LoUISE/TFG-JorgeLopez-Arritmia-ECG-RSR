# Issue #137 — Receta y recorrido científico TST-Zerveas, Fase A

Fecha: **23/10/2026**. S10-03, Sprint 10 del 20 al 25/10/2026.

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
