# Issue #139 — Preparación técnica del escenario A de estabilidad FCN

**Estado vigente — aprobación científica limitada del autor, 24/10/2026 (§14).**
Tras la aceptación técnica de §13, FCN-Wang queda promovida como único
finalista del escenario A exclusivamente para preparar estudios de estabilidad.
Se aprueban el alcance máximo de dos repeticiones y cinco controles y la
fórmula `median_best_epoch_42_43_44`; su valor numérico continúa pendiente de
aceptación separada. Esta aprobación no concede GO ni permite reservas;
el artefacto web sigue pendiente. Permanece
`FREEZE_BLOCKED_PENDING_122_SCOPE_DECISION`; la DoD integral continúa PARTIAL.

Las referencias a FCN provisional y a la fórmula pendiente en §§1–13 se
conservan como antecedentes cronológicos. Las tablas de §§2 y 10 reflejan la
aceptación técnica anterior a esta decisión; el estado vigente figura en §14.

## 1. Alcance y procedencia

Base: `develop`, commit `3dd550d1829480d10da94eae419b273d9130718f`, árbol e
índice inicialmente limpios. Rama de trabajo autorizada:
`feat/issue-139-finalistas-estabilidad-freeze`. No se modifica ningún archivo
histórico de otras issues, receta científica original, resultado ni ledger.

La auditoría anterior produjo `PHASE_A_READY_FOR_AUTHOR_REVIEW`. Su resultado
aritmético provisional fue `fcn_wang_nafib_v1`: macro-F1 de validation
0,6959315970858962 y BA 0,7042089194199106. La aceptación actual **no es una
selección científica definitiva** ni una nueva comparación de candidatos.

Fuentes normativas:

- [#92, controles y evaluación](issue_92_protocolo_ritmos_ecg.md), §6.1.1 y §6.3.
- [#95, candidatos, cuotas y selección](issue_95_candidatos_entorno_ritmos.md), §§9–10.
- [#120, preregistro, ledger y costes](issue_120_preregistro_evaluacion_reproducible.md).
- [#123, FCN original](issue_123_fcn_inicial_ritmos.md) y su
  [configuración inalterada](../../ml/configs/rhythm_v1/fcn_inicial_v1.json).
- [#135, alcance y recursos](../sprint/issue_135_alcance_recursos_sprint10.md), §11.

Las consultas remotas de la auditoría anterior devolvieron 404. La integración
local de #137 mediante PR #150 consta en la base Git; no se certifica aquí un
nuevo estado administrativo de GitHub ni se modifica ninguna issue.

## 2. Separación entre preparación, decisión y ejecución

| Nivel | Estado tras la aceptación técnica del 24/10/2026 | Alcance |
|---|---|---|
| Auditoría de Fase A | Aceptada por el autor para planificación | Base del escenario A |
| Preparación técnica | Aceptada expresamente por el autor tras H1–H4 | 215 pruebas artificiales CPU históricas; no consume fits ni constituye smoke |
| FCN como finalista | PROVISIONAL | Requiere decisión científica posterior |
| Regla de épocas | PENDING_AUTHOR_APPROVAL | No está aprobada por figurar en el código |
| Seeds 43/44 | NOT_PERFORMED | Requieren alcance aprobado y GO individual |
| Cinco controles | NOT_PERFORMED | Requieren además regla y presupuesto de épocas aprobados |
| Nuevas mediciones científicas | NOT_PERFORMED | Solo después del GO correspondiente |
| Costes científicos nuevos | NOT_MEASURED | Los costes artificiales de fixtures no son mediciones científicas |
| Freeze | BLOCKED | Controles, revisión, decisión del autor y alcance #122 pendientes |
| Test/refit final | Fuera de esta entrega | No se habilitan rutas ni permisos |

Una aprobación técnica, un hash o un documento propuesto no sustituyen la
decisión científica del autor. Los futuros permisos deben identificar el
intento, la población, la configuración, el código, el commit y el estado
vigente del ledger; no se producen autorizaciones operativas aprobadas en esta
fase. Los permisos aprobados que aparecen en tests son objetos artificiales
confinados a fixtures, no decisiones del autor. Los hashes identifican contenido;
no son firmas digitales ni acreditan por sí solos una autorización.

## 3. Receta FCN conservada

Se reutilizan las primitivas originales de FCN, sin pesos preentrenados:
MLII/mV, 360 Hz, 10 s, 3.600 muestras y preparación común identidad. La
transformación específica continúa siendo z-score global aprendido sobre
las amplitudes del training efectivo, con acumulación float64, `ddof=0`,
epsilon `1e-8` y salida float32. No se ajusta sobre evaluation ni sobre la
población completa de desarrollo en las repeticiones ordinarias.

Arquitectura, inicialización, Adam, pérdida ponderada, decisión argmax,
desempate de clase N y tolerancias de recarga se conservan. El batch científico
es **16**, sin fallback automático 16→8→4: esa secuencia pertenecía al smoke
histórico de #123 y no autoriza nuevos intentos ni cambios de batch en #139.
Pesos de clase y BatchNorm se aprenden exclusivamente en el training efectivo.
No se añaden scheduler, clipping, augmentación ni umbrales optimizados.

Las seeds 43/44 usan el procedimiento de permutación por época original con
la semilla del run, máximo 60 épocas, paciencia 8 y el primer máximo estricto
de macro-F1 operacional de validation. Los controles son entrenamientos
nuevos, con seed 42 y número de épocas fijo; durante cada nuevo control, su
grupo reservado no interviene en selección, early stopping, normalización,
balance o actualizaciones BN. La dependencia de la selección previa del
presupuesto de épocas se precisa en §5.

Los campos de alcance de #123 que prohibían seeds adicionales y controles
permanecen intactos en su archivo histórico. El nuevo alcance preparado para
#139 se identifica por separado y todavía necesita aprobación científica.

## 4. Población y controles sin fuga

Las repeticiones ordinarias conservan train 4.165 (3.883 N/282 AFIB) y
validation 1.154 (1.019 N/135 AFIB). Los controles utilizan solo los 35 grupos
de desarrollo, 5.319 ventanas (4.902 N/417 AFIB), sin alterar el split principal.
Los registros 201/202 forman un grupo y mantienen relojes separados.

Todos los identificadores de esta tabla llevan el prefijo `mitdb_subject_`.
Los seis grupos N se reconstruyen mediante SHA-256 de `UTF8("42|" + group_id)`,
orden ascendente y posición módulo cinco, conforme a #92.

| AFIB reservado íntegro | Seis grupos N reservados | Eval N/AFIB | Train N/AFIB |
|---|---|---:|---:|
| 201_202 | 124,112,208,122,121,118 | 1.182/111 | 3.720/306 |
| 203 | 214,103,106,119,115,233 | 874/126 | 4.028/291 |
| 210 | 230,200,113,117,215,108 | 817/169 | 4.085/248 |
| 217 | 228,100,109,123,205,212 | 1.013/9 | 3.889/408 |
| 222 | 223,207,234,220,209,116 | 1.016/2 | 3.886/415 |

Cada control reserva siete grupos y entrena con los 28 restantes. No se
seleccionan ventanas favorables ni se mezclan IDs, etiquetas o metadatos en X.
La lectura futura de amplitudes conserva las particiones originales del
lector #123; las poblaciones del control se forman después mediante IDs
validados, sin reetiquetar el split histórico de los archivos fuente.

Las cinco evaluaciones son disjuntas y cubren desarrollo. El análisis sin 203
retira solo sus 126 ventanas, conservando los seis grupos N de su evaluación:
quedan 5.193 ventanas (4.902 N/291 AFIB). No se elimina el fold completo.
El grupo 222 tiene dos AFIB: su sensibilidad será muy granular y no se omite.

## 5. Propuesta pendiente de regla de épocas

**PROPUESTA; NO APROBADA.** Utilizar la mediana entera de las épocas del primer
máximo estricto de macro-F1 de los tres runs equivalentes de seeds 42/43/44.
El run42 histórico seleccionó época14; los otros dos no se han ejecutado.
No se deriva ahora un número de épocas ni se adopta14 como sustituto.

Antes de cualquier control deben existir las tres evidencias válidas, la
verificación de equivalencia para reutilizar42 y una aprobación expresa de la
regla y de su presupuesto resultante, identificados mediante hashes. Si falta
un run válido o se produce un fallo, no hay fallback, repetición automática ni
regla alternativa. Se eleva una decisión de alcance antes de continuar.

El presupuesto deriva de la selección anterior sobre validation de desarrollo,
que contiene los grupos 203 y 217: existe dependencia indirecta respecto a sus
resultados. Una vez fijado y aprobado, el mismo presupuesto se mantiene en los
cinco controles. Los resultados de cada nuevo control reservado no modifican
sus épocas, checkpoint, parámetros ni umbral; se conserva el checkpoint final
del presupuesto. Son análisis de sensibilidad posteriores a selección, no
test independiente ni validación cruzada anidada. No se afirma independencia
metodológica completa. La regla sigue `PENDING_AUTHOR_APPROVAL`.

## 6. Presupuesto y recursos

Estado de partida leído, sin modificación:

```text
Ledger: ml/reports/rhythm_v1/sprint09/attempts.json
SHA-256: e45a0a5bd27c784ec1674d28da4e4a3befef04c77f3f72400126bd1f9f63cd09
45 eventos; cero intentos activos.
Fits10/36; screenings8/9; smokes7/11; retries0/2; QRS1/2.
Refinamientos0/6; repeticiones0/4; controles0/10.
```

El escenario A contempla como máximo dos `finalist_seed_repetitions` y cinco
`subject_controls`: siete fits adicionales, hasta 17/36, con repeticiones 2/4
y controles 5/10 si se reservasen todos. No utiliza screenings, refinamientos,
smokes, retries, RR ideal, QRS ni refits. Un fallo no devuelve consumo.

Se mantienen cuatro hilos CPU, RAM disponible y VRAM libre mínimas de 4 GiB,
RSS máximo 10 GiB, cota de 7.200 s y exclusión global de campañas. La disponibilidad
debe comprobarse inmediatamente antes de una futura reserva. No se realiza
un sondeo CUDA ni se acredita capacidad futura en esta entrega.

La reserva de 7 h humanas continúa condicionada; horas reales y capacidad
restante no se inventan. El fit FCN histórico no predice exactamente nuevas
semillas o controles. No se amplían fechas ni se traslada deuda a Sprint 11.

## 7. Evaluación, persistencia y costes preparados

Se conserva #120: denominadores completos, matriz N/AFIB/unavailable,
métricas globales y por grupo y NA cuando falte soporte. Las repeticiones
se agregarán mediante media y dispersión por seed, sin elegir la mejor ni
crear un ensemble. Las predicciones de los cinco controles se agruparán fuera
del entrenamiento, calculando la métrica desde la confusión acumulada.

La telemetría de fit debe persistirse antes de recarga y benchmark. Un fallo
tardío conserva las mediciones y artefactos ya escritos y el terminal real;
no se recupera automáticamente ni se reabre el intento. Se identifican
checkpoint, normalizador, curvas, evaluación, recarga, costes y manifiesto.

Los costes usan los 100 IDs y diez calentamientos prefijados de #120, batch 1,
con fronteras separadas de carga/I/O, preparación, transferencia, modelo e
integral residente. En controles, esa muestra técnica común puede contener
ventanas del training del fold: no es su evaluación reservada y sus scores
no se utilizan para escoger épocas, receta o finalista. No se presentan como
predicciones fuera del entrenamiento. El GO debe abarcar esas mediciones.

Cambios de driver, entorno o frontera respecto a #123 se registran; no se
promete equivalencia bit a bit ni se publican speedups sin comparabilidad.
No existe todavía evidencia de estabilidad, eficacia clínica o integración web.

## 8. Bloqueos científicos y administrativos

- FCN sigue siendo candidatura provisional: decisión de finalista pendiente.
- Regla y presupuesto de épocas: pendientes de aprobación expresa.
- Equivalencia y reutilización de seed 42: revalidación previa a ejecución.
- Recursos, ledger y GO: comprobaciones individuales futuras, no permisos actuales.
- `FREEZE_BLOCKED_PENDING_122_SCOPE_DECISION`: la pregunta G1/G2 sigue sin
  resolución expresa localizada; no se cambia su DoD ni se ejecuta G1.
- Seeds, controles, comparación agregada, elección de artefacto web, revisión
  de freeze e integración: pendientes. #139 no está completa por esta ingeniería.
- No se declara aprobada la DoD integral ni se cierra ninguna issue.

## 9. Componentes y verificación de ingeniería

Los once archivos nuevos son:

- Este informe.
- [Configuración propuesta](../../ml/configs/rhythm_v1/fcn_stability_scenario_a_v1.json).
- [Preregistro e identidades](../../ml/src/rhythm/finalist_preregistration.py).
- [Entrenamiento FCN](../../ml/src/rhythm/fcn_stability_training.py).
- [Runner supervisado](../../ml/src/rhythm/fcn_stability_experiment.py).
- [Agregación descriptiva pura](../../ml/src/rhythm/finalist_analysis.py).
- [Tests de preregistro](../../ml/tests/test_finalist_preregistration.py).
- [Tests de entrenamiento](../../ml/tests/test_fcn_stability_training.py).
- [Tests de runner](../../ml/tests/test_fcn_stability_experiment.py).
- [Tests de agregación](../../ml/tests/test_finalist_analysis.py).
- [Arnés protegido](../../ml/tests/run_issue139_safe_tests.py).

Los módulos originales se reutilizan sin editarlos. La identidad runtime nueva
incluye 21 archivos de configuración, fuentes locales transitivas y dependencias
congeladas, obtenidos sin importar el modelo mediante un recorrido AST. No
reemplaza la identidad histórica del fit de seed 42. Informe y tests no forman parte de
esa identidad ejecutable.

```text
Configuración canónica propuesta:
4194f6a35e2195e003a4e2a4fd7c9f5f73c1826494c8854f9f36d39bab5e13ef

Runtime previo a la corrección H1–H4 (identidad vigente en §12):
df71d0937d5ab9ff7f339e4798ade57011285b687256c0976745768aa1f0389e

Plan derivado de los metadatos originales, sin amplitudes:
b999cdfe0e92d249d27b6461000dd1bf5a56f79b33d91550895e22010e95f13f
```

Comando efectivamente ejecutado de verificación artificial:

```bash
.venv-ritmos/bin/python -B ml/tests/run_issue139_safe_tests.py
```

El arnés deriva de las guardas históricas127/136/137: restringe E/S científica
a un directorio temporal de fixtures, bloquea datos/modelos/informes reales,
red, CUDA y forwards de producción, y protege los procesos Python hijos.
Solo admite FCN artificial CPU con ventanas cortas. Estas guardas Python
no constituyen un sandbox de sistema operativo ni un smoke científico.

Resultado anterior a la revisión H1–H4: **201 pruebas distintas PASS**, en 15,494 s de ejecución del
runner unittest; cero fallos, errores y omisiones. Este tiempo es de pruebas
artificiales y no una medida de entrenamiento científico.

| Suite | Pruebas distintas |
|---|---:|
| test_finalist_preregistration | 23 |
| test_fcn_stability_training | 19 |
| test_fcn_stability_experiment | 25 |
| test_finalist_analysis | 10 |
| test_operational_evaluation | 29 |
| test_attempt_ledger | 45 |
| test_cost_protocol | 31 |
| test_evaluation_guards | 19 |
| **Total** | **201** |

Son 77 pruebas nuevas y 124 regresiones pertinentes de los contratos históricos;
no se suma la repetición de pruebas para inflar el número de casos distintos.
El resumen del arnés registra `cuda_initialized=false`, cero intentos CUDA,
cero operaciones prohibidas, cero accesos a metadatos reales, cero red y cero
forwards de producción. Los 86 forwards cortos pertenecen exclusivamente a
fixtures CPU. No se lanzaron procesos científicos; los fixtures de composición
utilizan un supervisor doble y un ledger artificial en memoria. El recorrido
spawn histórico se reutiliza, pero no se ensayó aquí una campaña GPU real.

Entre las comprobaciones positivas y negativas están: equivalencia de la
receta seed 42 con el trainer original sobre datos CPU fabricados; RNG por run;
normalizador/balance/BN solo train; controles sin evaluación durante fit;
checkpoint fijo y recarga; permisos ausentes/revocados/incompatibles; ledger
compartido y categorías; telemetría durable; costes con reloj/predictor
artificiales; denominadores/NA; y agregación sin elegir seeds o eliminar fallos.

La revisión detectó y corrigió únicamente en código nuevo el rol del
normalizador para el inventario (`representation`), la equivalencia exacta de
la tolerancia NumPy de recarga y la codificación de contadores de determinismo
para las seeds 43/44 en el contrato de costes. Hay regresiones de esos contratos;
no se reinterpretan resultados científicos históricos.

Separadamente se comprobó `build_plan` con los índices originales mediante
lectura de metadatos: reproduce las cinco poblaciones de §4, sin importar Torch
ni abrir amplitudes. La descripción estática también funciona sin Torch, sin
leer el ledger y sin permisos; expone FCN provisional, bloqueo antes de reserva,
épocas pendientes y el bloqueo explícito de #122. `--describe` no es un recuento
actualizado de intentos, recursos o autorizaciones.

## 10. Matriz de DoD

| Requisito | Evidencia preparada | Estado de esta entrega |
|---|---|---|
| Auditoría y elegibilidad | Auditoría anterior aceptada para planificación | PASS en ese alcance |
| Ingeniería de seeds/folds sin alterar originales | Nuevos módulos; 215 fixtures/regresiones PASS tras H1–H4 (§12) | PASS técnico aceptado expresamente por el autor el 24/10/2026 (§13) |
| Receta FCN original | Fuentes congeladas; equivalencia CPU fabricada con trainer original | PASS de ingeniería; no prueba equivalencia GPU futura |
| Preregistro/autorizaciones/presupuesto | Gates separados; compatibilidad con ledger histórico verificada artificialmente | PASS de ingeniería; sin autorización de ciencia |
| Controles de fuga | Plan real de metadatos y fixtures train-only/held-out | PASS de ingeniería; no ejecución de controles |
| Regla de épocas | Propuesta mediana42/43/44 | PENDING_AUTHOR_APPROVAL |
| Decisión científica de finalista | FCN provisional | PENDING_AUTHOR_APPROVAL |
| Fits de seeds y controles | Ninguno ejecutado | NOT_PERFORMED |
| Estabilidad/costes nuevos | Sin mediciones científicas | NOT_MEASURED |
| Alcance de #122 | Bloqueo conservado | BLOCKED para freeze |
| Modelo web y freeze revisado | No se declaran | PENDING |
| DoD integral de #139 | Ingeniería no equivale a ciencia ejecutada | PARTIAL |

## 11. Próximo paso separado — antecedente anterior a la aceptación de §13

El siguiente texto conserva el estado de la primera entrega, previo a la
aceptación técnica y a la autorización del primer commit local del 24/10/2026:

Revisión técnica por el autor de esta implementación y sus fixtures. Después,
versionado únicamente mediante un encargo posterior autorizado, decisiones
científicas y autorizaciones individuales, si proceden. El runner futuro exige
un árbol limpio y un commit identificado: el estado actual con archivos nuevos
sin commit no habilita ciencia. No existe un GO automático por aceptar Fase A o
superar pruebas CPU. La revisión de recursos/horas sigue pendiente y el freeze
continúa bloqueado por #122 y los controles/revisión aún no realizados.

El dictamen de la primera entrega fue `ENGINEERING_READY_FOR_AUTHOR_REVIEW`.
La revisión independiente posterior lo sustituyó por
`ENGINEERING_REQUIRES_CORRECTIONS` al identificar H1–H4; el estado de la
corrección se recoge en §12. La DoD integral permanece PARTIAL. No se ha
realizado ninguna reserva, entrenamiento real, commit o publicación Git.

## 12. Correcciones H1–H4 y validación integrada — 24/10/2026

La revisión independiente identificó un bloqueo de ejecución, una carencia de
integración probada y dos precisiones de procedencia. El autor autorizó
exclusivamente corregirlos y verificar ingeniería artificial. No se ha
aceptado el escenario científico, seleccionado definitivamente FCN ni creado
un GO operativo.

| Hallazgo | Corrección y evidencia | Estado |
|---|---|---|
| H1, logging de producción | Importación de `json`; helper puro `_log_epoch` usado por el trainer. Regresiones de serialización seed/control con `fixture=False`, `flush=True`, sin mutación, y rechazo de NaN sin salida | PASS |
| H2, integración de evidencias | Dos recorridos positivos, seed y control, con productores reales, inventario de 14 artefactos, `validate_result` y ledger temporal terminal COMPLETED; negativos de alteración, discrepancias y fallo tardío | PASS en el alcance artificial descrito abajo |
| H3, dependencia de épocas | §3 y §5 distinguen la selección previa que incluye 203/217 de la ausencia de adaptación a los resultados del nuevo control | PASS documental; regla aún PENDING_AUTHOR_APPROVAL |
| H4, fuente de referencias | La identidad del control identifica `main_index.jsonl` como referencia primaria, conserva las rutas y hashes de ambos índices originales y vincula subconjunto, orden, etiquetas/grupos, fold y plan. La identidad seed se conserva | PASS; siete regresiones de procedencia y población |

El recorrido integrado llama a `execute`, genera una autorización **ficticia**
en el temporal, valida el preregistro y realiza una reserva única en un
`AttemptLedger` temporal real. Reutiliza `run_attempt`, el worker,
`_scientific_worker`, entrenamiento, recarga, persistencia y validadores reales.
Produce checkpoint, normalizador, curva, telemetría anterior a recarga/costes,
predicciones y resúmenes, además de los 14 artefactos de `FIT_FILES`.
Los costes pasan por el productor real `measure_inference_costs` y su
reconstrucción/validación, con predictor y reloj artificiales: los estados
MEASURED de esos fixtures son comprobaciones del contrato, no mediciones
científicas de la FCN.

Se sustituyen explícitamente las fronteras externas: Git/configuración y
runtime de fixture, población/plan de ocho filas ficticias y arrays de ocho
muestras, evidencias previas de seeds, recursos/GPU, lectura de amplitudes,
reinicio de contadores CUDA, predictor/reloj de costes y lanzamiento del
proceso. La envoltura OS de `_child` se simula; `run_attempt` y `supervise`
permanecen reales sobre un proceso simulado ya terminado. Su RSS figura
NOT_MEASURED. La carga de checkpoints queda limitada a los nuevos archivos
temporales artificiales, nunca a los históricos.

El trainer mantiene los marcadores `fixture=True` en sus evidencias. Los
validadores admiten ese alcance únicamente mediante un booleano explícito de
la API Python, usado por la prueba protegida; no hay opción CLI ni permiso
operativo de fixture. Las llamadas productivas conservan `fixture=False` y
rechazan estas evidencias artificiales, como comprueba una regresión. No se
relajan épocas, patience, selección, integridad ni las guardas del arnés.
El caso seed termina naturalmente con nueve épocas y primer máximo en la
primera, por empate sobre datos ficticios idénticos; el control usa un
presupuesto ficticio de una época, derivado de evidencias igualmente ficticias.
Ninguna de esas cifras propone un presupuesto científico.

Se comprueba además que una alteración sellada impide COMPLETED y deja FAILED,
que discrepancias de métricas, IDs, checkpoint o `freeze_approved=True` son
rechazadas incluso al recalcular el hash exterior, y que un fallo de costes
posterior al fit conserva checkpoint, telemetría y resumen previo con costes
NOT_MEASURED, sin convertir la campaña fallida en COMPLETED. Un ID consumido
no se reserva de nuevo ni inicia otro entrenamiento.

La primera ejecución del arnés tras añadir estos casos detectó un formato de
versión Python inválido en el entorno ficticio: 215 casos, un fallo y cuatro
errores, antes del entrenamiento de integración. Se corrigió solo ese fixture
(`3.12.3`), conservando la validación histórica. La ejecución posterior del
mismo comando autorizado terminó con **215 pruebas distintas PASS**, cero
fallos, errores y omisiones, en **17,558 s** de unittest. No se suman ambas
ejecuciones ni los 201 casos históricos.

| Suite | Pruebas distintas de la ejecución final |
|---|---:|
| test_finalist_preregistration | 23 |
| test_fcn_stability_training | 21 |
| test_fcn_stability_experiment | 37 |
| test_finalist_analysis | 10 |
| test_operational_evaluation | 29 |
| test_attempt_ledger | 45 |
| test_cost_protocol | 31 |
| test_evaluation_guards | 19 |
| **Total** | **215** |

Son 91 casos de #139 y 124 regresiones compartidas: 14 casos añadidos respecto
a la entrega de 201. El resumen final registra `cuda_initialized=false`,
`cuda_attempts=[]`, `forbidden_operations=[]`, `authorized_metadata_opened=[]`,
`network_attempts=[]`, `production_forwards=[]`; 149 forwards FCN cortos CPU,
cero lanzamientos protegidos child/spawn y ninguna campaña científica.
El arnés permanece idéntico al anterior; sus escrituras se confinan al temporal.
El log local de esta ejecución se identifica por SHA-256:
`34985b40d48911461089a6c41157d5e88f0499f47ddec386ac765d5e0598be3d`.

Identidad runtime corregida, calculada desde las 21 fuentes ejecutables:

```text
8c0ea354d6f351100d6b14bb6a7f2ea1a428ebd0a7a9f0a26f5bd02d6b54cdc3
```

La configuración canónica y el plan conservan las identidades de §9. Las doce
fuentes históricas congeladas siguen íntegras. La comprobación de procedencia
con los índices originales se efectuó separadamente en lectura de metadatos,
sin importar Torch ni abrir amplitudes; no forma parte de los accesos del arnés.
El ledger real conserva 45 eventos, cero intentos activos y cero eventos de
#139, SHA-256 `e45a0a5bd27c784ec1674d28da4e4a3befef04c77f3f72400126bd1f9f63cd09`.
El presupuesto real permanece en 10/36 fits, 8/9 screenings, 7/11 smokes,
0/2 retries de smoke y 1/2 QRS; la reserva propuesta de siete fits no se activa.

**NOT_VERIFIED:** lanzamiento OS/spawn de esta campaña, supervisión efectiva
de recursos en un worker vivo, recorrido computacional CUDA, disponibilidad
futura, duración/memoria del fit completo y resultados de estabilidad reales.
Los fixtures no resuelven estos gates. Se mantienen FCN provisional, épocas
pendientes, `FREEZE_BLOCKED_PENDING_122_SCOPE_DECISION` y DoD integral PARTIAL.

**Dictamen tras H1–H4, anterior a la aceptación de §13:
ENGINEERING_READY_FOR_AUTHOR_REVIEW.** Aceptación del
autor, versionado y cualquier decisión científica continúan separados y
pendientes. No hay staging, commit, push, PR, merge ni cambios remotos.

## 13. Aceptación técnica expresa del autor — 24/10/2026

El autor acepta formalmente la entrega de ingeniería del escenario A de #139,
incluidas las correcciones H1–H4, el preregistro, runner, autorizaciones y
controles de presupuesto, la preparación de seeds 43/44 y cinco controles por
sujeto, los productores y validadores de evidencias y los recorridos positivos
de integración artificial. La aceptación se apoya en la evidencia histórica
de las **215 pruebas protegidas PASS** de §12, no en pruebas nuevas.

Esta decisión es exclusivamente técnica. Las pruebas usan fixtures artificiales
CPU y no constituyen entrenamiento, inferencia ni medición científica sobre
ECG real. No se modifica código, configuración, receta ni tests para registrar
la aceptación. Se autoriza únicamente su consolidación mediante un primer
commit local de los once archivos de §9; publicación e integración quedan
fuera de esta intervención.

FCN permanece como candidatura provisional, sin selección definitiva como
finalista ni como artefacto web. La regla `median_best_epoch_42_43_44` y su
presupuesto concreto siguen pendientes de aprobación expresa. Las seeds 43/44
y los cinco controles permanecen NOT_PERFORMED; los costes científicos nuevos,
NOT_MEASURED. No se concede ningún GO ni se activa el cupo de siete fits;
tampoco se realiza ninguna reserva nueva.

El ledger histórico conserva su integridad y presupuesto. No se resuelve el
alcance de #122 ni se aprueba un manifiesto de freeze: permanece
`FREEZE_BLOCKED_PENDING_122_SCOPE_DECISION`. La **DoD integral de #139 continúa
PARTIAL**, sin aceptación integral, cierre ni cambio a Done. Las revisiones de
§§9–12 se conservan como antecedentes cronológicos; esta sección y la cabecera
expresan la aceptación técnica vigente.

La próxima decisión científica es la eventual aceptación de FCN como
finalista del escenario A y de su alcance de estabilidad, separada de la
elección del artefacto web y del GO individual. La regla de épocas requiere
también una decisión expresa; su valor dependerá de las tres evidencias de
seeds verificadas. Nada de ello queda aprobado por este commit técnico.

## 14. Aprobación científica limitada del escenario A y fórmula de épocas — 24/10/2026

Tras revisar Fase A y la ingeniería aceptada en §13, el autor aprueba
científicamente la promoción limitada de FCN-Wang como **único finalista del
escenario A para sus estudios de estabilidad**. La aceptación técnica anterior
y sus 215 pruebas artificiales PASS se mantienen; no se repiten pruebas ni se
ejecuta ciencia para registrar esta decisión.

La decisión aplica la elegibilidad técnica antes de la banda de #95: FCN es
la única campaña completa y admisible que permanece a no más de 0,005 del
máximo de macro-F1 entre candidatos admisibles, con macro-F1 de validation
`0.6959315970858962` y balanced accuracy `0.7042089194199106`. Se conservan
BiLSTM FAILED y Andreotti INTERRUPTED, sin convertir sus resultados parciales
en campañas completas. TCN y TST conservan sus resultados y limitaciones,
aunque quedan fuera de esa primera banda. Esta promoción no demuestra eficacia
clínica, robustez entre sujetos ni superioridad universal y no selecciona el
checkpoint definitivo de la aplicación web.

Compatibilidad comprobada mediante lectura focalizada de los protocolos:

| Fuente | Condición que conserva la decisión |
|---|---|
| [#92](issue_92_protocolo_ritmos_ecg.md), §§6.1.1 y 6.3 | Seeds agregadas, cinco controles solo sobre desarrollo, entrenamiento sin adaptación al grupo reservado y sensibilidad posterior a selección |
| [#95](issue_95_candidatos_entorno_ritmos.md), §§9.2 y 10 | Un finalista dentro del máximo de dos, dos seeds adicionales, cinco controles, categorías no fungibles y mediana de presupuestos de desarrollo expresamente contemplada |
| [#120](issue_120_preregistro_evaluacion_reproducible.md), §6 | Snapshot finalista invariante; preregistro y reserva individual; el consumo empieza en RESERVED y no se devuelve tras fallo |
| [#123](issue_123_fcn_inicial_ritmos.md), «Secuencia autorizada y presupuesto» | La prohibición histórica de nuevas seeds limita aquella autorización; no impide el nuevo alcance explícito de #139 ni modifica su receta o evidencias |
| #139, preregistro y runner de §9 | Aprobación externa de alcance, GO individual y aceptación numérica para controles separados; sin cambio de JSON o runtime |

Se aprueban como máximo **dos repeticiones, seeds 43/44, y cinco controles** en
el orden 201_202, 203, 210, 217 y 222, con sus seis grupos N de §4/#92. Son
siete fits adicionales como máximo: dos de `finalist_seed_repetitions` y cinco
de `subject_controls`. No se autorizan refinamientos, nuevos smokes, retries,
QRS, RR ideal ni refits. La aprobación de alcance no activa esos cupos ni
permite una campaña en lote; cada fit requiere su propio GO posterior.
Las siete horas humanas siguen CONDICIONALES: capacidad operativa y calendario
deben justificarse antes de reservar, sin ampliaciones automáticas.

La fórmula **`median_best_epoch_42_43_44` queda aprobada metodológicamente**.
Utiliza la mediana entera de las épocas del primer máximo estricto de macro-F1
de las tres ejecuciones equivalentes. La seed 42 histórica solo se reutiliza
con equivalencia acreditada; 43 y 44 deben estar COMPLETED y conservar evidencias
íntegras. No se calcula una mediana con fallos, resultados parciales o ausentes.
La época 14 de seed 42 no es por sí sola un presupuesto aprobado. El número
derivado se presentará al autor junto con las tres evidencias y sus hashes
para aceptación numérica separada antes de cualquier control.

La fórmula no puede cambiarse después de observar los controles. Se reconoce
la dependencia indirecta de 203/217, presentes en validation original. Una vez
fijado el presupuesto, cada control entrena exactamente esas épocas sin usar
su grupo reservado para adaptar entrenamiento, normalizador/balance/BN,
selección de checkpoint o umbral. Se conserva el checkpoint final; son análisis
posteriores a selección, no test independiente ni validación cruzada anidada.

El JSON conserva literalmente `PROPOSAL_PENDING_AUTHOR_APPROVAL` y sus otros
estados de propuesta para no alterar la identidad científica congelada. Son
campos de la propuesta original, no un registro actualizado de decisiones del
autor. Esta sección documenta externamente la aprobación vigente. Se mantienen
configuración, runtime y plan de §§9/12, verificados sobre el HEAD de ingeniería
`b99cda973b17f23f2c8ac7c64ac1ae3ffa2b903f`; esta intervención solo cambia el informe.

Para materializar posteriormente la aprobación de alcance, el validador exige
un `scope_approval` externo con esquema `rhythm_finalist_scope_acceptance/1.0.0`,
issue 139, escenario A, familia FCN_1D, decisión
`APPROVE_SCENARIO_A_AND_FCN_FINALIST`, `approved=true`, autor, hashes de
configuración/runtime y commit. No se crea ese archivo ni un GO operativo en
esta intervención. Su futura representación y el GO individual deben vincularse
al mismo HEAD limpio que vaya a ejecutar, revalidando la identidad tras el
commit documental; no se copia automáticamente el HEAD anterior.

El GO de `issue139_fcn_seed43_01` y el de seed 44 son decisiones separadas de
esa aprobación de alcance. Para las seeds, `epoch_approval` será nulo y se
mantendrá el early stopping original. Después de las tres evidencias completas,
la aceptación numérica `APPROVE_FIXED_CONTROL_EPOCHS` deberá identificar
presupuesto derivado, fórmula, evidencias y hashes. Tampoco sustituirá los
cinco GO individuales de los controles.

El primer preflight deberá contrastar commit limpio, fuentes/configuración/
runtime/plan, metadata original train 4.165 y validation 1.154, ledger vigente y
capacidad de categoría, ausencia de intentos activos o de cualquier evento del
ID seed 43, destinos privados nuevos sin aliases, aprobación de alcance y futura
autorización individual. Verificará además entorno/contrato de costes, GPU y
UUID, RAM/VRAM libres de al menos 4 GiB, ausencia de compute concurrente y mutex
común, cuatro hilos, RSS máximo 10 GiB y límite 7.200 s. Se repetirán los gates
inmediatamente antes de una eventual reserva; aquí no se observan ni certifican
recursos actuales o futuros. Capacidad y calendario continúan pendientes.

El ledger permanece íntegro con 45 eventos, cero activos y cero eventos #139,
SHA-256 `e45a0a5bd27c784ec1674d28da4e4a3befef04c77f3f72400126bd1f9f63cd09`.
Sin consumo nuevo: fits 10/36, screenings 8/9, smokes 7/11, retries 0/2 y QRS 1/2;
repeticiones 0/4 y controles 0/10. Una futura reserva de seed 43 consumiría un
fit y una repetición (11/36 y 1/4), incluso si falla; no está autorizada ahora.

| Decisión o evidencia | Estado vigente tras esta aprobación |
|---|---|
| Ingeniería H1–H4 y 215 pruebas históricas | Aceptación técnica conservada |
| FCN y escenario A | Aprobados únicamente para preparar estabilidad, máximo dos seeds y cinco controles |
| Fórmula de épocas | APPROVED_METHOD_ONLY |
| Número fijo de épocas | PENDING_NUMERIC_AUTHOR_ACCEPTANCE; sin mediana calculada |
| Representación operativa externa de alcance | No materializada; aprobación científica registrada en esta sección |
| GO individuales | No autorizados ni creados |
| Seeds 43/44 y cinco controles | NOT_PERFORMED |
| Costes científicos nuevos | NOT_MEASURED |
| Artefacto web definitivo | PENDING |
| Resolución de #122 y freeze | FREEZE_BLOCKED_PENDING_122_SCOPE_DECISION |
| DoD integral de #139 | PARTIAL; sin cierre ni cambio a Done |

Se conservan los resultados históricos y el test excluido. No se modifica
ninguna otra issue, no se declara freeze y no se realiza publicación remota.
