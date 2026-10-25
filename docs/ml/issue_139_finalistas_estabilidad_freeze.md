# Issue #139 — Preparación técnica del escenario A de estabilidad FCN

**Estado vigente — revisión documental final, 25/10/2026 (§25).**
Las dos repeticiones y los cinco controles del escenario A están COMPLETED.
Se conservan las decisiones del autor: diferir RF-G1G2, elegir FCN seed 42,
checkpoint original 14 con su normalizador/configuración, y NO_REFIT_THIS_VERSION.
La política temporal común ya está identificada en una especificación
**nueva**, revisión 1.0.0 y hash real, pendiente de revisión del autor con el
manifiesto; no se atribuye ese identificador a los experimentos históricos.

**Dictamen PARTIAL-BLOCKED; freeze_state=FREEZE_BLOCKED; DoD integral PARTIAL.**
La aplicabilidad de revisión con Roberto sigue APPLICABILITY_NOT_VERIFIED.
El manifiesto conserva approved=false y requiere aceptación expresa posterior;
este encargo no la concede. No se declara freeze, integración, permiso de test
ni ejecución científica. La documentación fiel, aun parcial, queda preparada
para el único commit local autorizado; su identidad se entrega externamente.

Las secciones 1–14 y las estadísticas/resultados de §§16–19 se conservan
literalmente. Las decisiones de §24 y toda la consolidación previa permanecen;
§25 precisa los puntos resueltos y pendientes tras esta revisión. La matriz
vigente de §23 es un desglose operativo de las obligaciones originales
aportadas por el autor, no una enumeración literal inventada ni una verificación
directa de GitHub. Se conserva NOT_VERIFIED_REMOTE sin certificar vigencia remota.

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

## 15. Fase C: procedencia, identidades y presupuesto verificados — 24/10/2026

Esta fase consolida exclusivamente salidas persistidas. Se recalculan métricas
con las predicciones guardadas y se verifican hashes, metadatos, sellos,
inventarios y la cadena del ledger; no se deserializan checkpoints, leen
amplitudes ni ejecutan modelos, CUDA, pruebas o nuevos benchmarks. Las 215
pruebas PASS de ingeniería siguen siendo evidencia histórica, no una nueva
batería ni una medida de calidad predictiva.

Rama `feat/issue-139-finalistas-estabilidad-freeze`, HEAD
`e38cd01f49c28d64a34f4316d79d09a7cba801de`, árbol inicialmente limpio. Se
revalidan las identidades de §§9/12/14, sin cambiar configuración ni runtime:

| Identidad | SHA-256 |
|---|---|
| Configuración canónica | `4194f6a35e2195e003a4e2a4fd7c9f5f73c1826494c8854f9f36d39bab5e13ef` |
| Runtime, 21 fuentes | `8c0ea354d6f351100d6b14bb6a7f2ea1a428ebd0a7a9f0a26f5bd02d6b54cdc3` |
| Plan de seeds/controles | `b999cdfe0e92d249d27b6461000dd1bf5a56f79b33d91550895e22010e95f13f` |
| Población de desarrollo | `a6995d9d938558f3aaea04eb589f42acbcf98a67cd3d946bd51966133d1d2dab` |
| Receta/estimador invariante | `7d51f1e5eae2dbd4fcb91a7652e88e4016ea7d067b4624947ab7742879258009` |
| Ledger final, 66 eventos | `567184660bd6aefe02699ab07ab116a2ddc301a7c3428e93a0978fd697d592ae` |
| Aprobación privada del escenario A | `f7fe32f80bbef709e7cb9053ca1c53dd38493e62793676e4141c92668703575f` |
| Aprobación privada de 14 épocas | `4bb77ab0590c50ff3cded8d0f7a531ecb69ce34063268173cc96128b6343a464` |
| Presupuesto de épocas derivado, hash canónico | `1a3daee79d59fd5a256d5a787ea8a7640f6c29c9b185295fe37dbf3788f21ba3` |

Las dos aprobaciones externas se conservan en
`ml/reports/rhythm_v1/issue139_campaign_v1/authorizations/`, respectivamente
`scope_approval_scenario_a_fcn_e38cd01_20261024.json` y
`epoch_approval_14_scenario_a_fcn_e38cd01_20261024.json`. No se crean nuevos
permisos. Los campos históricos de propuesta del JSON se interpretan con esas
aprobaciones; no se reescriben para actualizar retrospectivamente su estado.

Los siete intentos de #139 tienen exactamente RESERVED → STARTED → COMPLETED,
con tres eventos por intento: seeds 43 (46–48), 44 (49–51), controles 201_202
(52–54), 203 (55–57), 210 (58–60), 217 (61–63) y 222 (64–66). No hay intentos
activos ni reservas duplicadas. Se contrastan resultado, worker, supervisor,
sello/autorización, recarga y los 14 artefactos exigidos por cada intento.

| Categoría global | Consumido / máximo | Consumo del escenario A |
|---|---:|---:|
| Fits científicos anteriores al freeze | 17/36 | 7 |
| Repeticiones de semillas | 2/4 | 2/2 aprobadas |
| Controles por sujetos | 5/10 | 5/5 aprobados |
| Screenings | 8/9 | 0 |
| Smokes | 7/11 | 0 |
| Retries técnicos de smoke | 0/2 | 0 |
| QRS | 1/2 | 0 |
| Duración/preparación/stride | 2/6 | 0 |
| Refinamientos | 0/6 | 0 |
| RR ideal | 0/1 | 0 |
| Refit posterior al freeze | 0/2 | 0 |

**Escenario A completo en ejecuciones: siete fits, sin otros cinco controles
pendientes.** Los saldos globales no son permisos ni cupos fungibles. Esta
consolidación consume cero intentos. Las horas humanas reales y la capacidad
restante siguen NO_REPORTADAS: fechas de commits, sesiones y tiempo máquina
no acreditan dedicación humana. No se amplía el corte del 25/10 ni se traslada
automáticamente deuda a Sprint 11; se conservan 57 h de sprint y 3 h académicas
paralelas previstas, sin atribuirles ejecución real.

### 15.1 Fuentes normativas y procedencia de la DoD

Se contrastan [#92](issue_92_protocolo_ritmos_ecg.md), §§6.1.1/6.3;
[#95](issue_95_candidatos_entorno_ritmos.md), §§9.2/10;
[#105](issue_105_metodos_publicados_comparacion_propia.md), §§6–7;
[#120](issue_120_preregistro_evaluacion_reproducible.md), §§6–7;
[#123](issue_123_fcn_inicial_ritmos.md), y
[#135](../sprint/issue_135_alcance_recursos_sprint10.md), §§5/11. Se conservan
la promoción limitada ya aceptada en §14 y las decisiones expresas posteriores
vinculadas a cada intento; no se reabre su aprobación ni se concede otra.

En la Fase C del 24/10, la consulta de lectura a GitHub de #139 devolvió 404;
no se repite ni se declara una nueva verificación remota en esta intervención.
Se conserva **NOT_VERIFIED_REMOTE**. El 25/10 el autor facilita en su encargo
los extractos originales de «Dependencias, gates y parada» y «Definition of
Done final y evidencias», transcritos por él. Son la fuente primaria aportada
por el autor para esos apartados, sin extender su literalidad al resto del
cuerpo ni certificar su vigencia remota.

El extracto de gates exige resolución expresa de #122 antes del freeze,
recursos y autorización por intento, promoción con convergencia/soporte y
freeze BLOCKED si faltan controles, decisiones o familias revisadas. El
extracto de DoD exige comparación/controles/selección trazables, artefacto web
elegido sin test, artefactos recuperables, freeze revisado, costes compatibles,
resultados agrupados y manifiesto aprobado e identificado por el autor. Añade
contraste de cada obligación con evidencia, separación ingeniería/ejecución/
validación, revisión y aceptación final antes de Done, estados honestos cuando
falten requisitos y fuentes/versiones/pruebas/límites identificados, sin datos
privados o artefactos pesados publicados. No exige ganar a Dummy ni ocultar
controles adversos. Todas esas obligaciones se conservan en §23.

La especificación local `05_S10-05.md` permanece como antecedente auxiliar,
identificado NO_PUBLICADA/PENDIENTE_ID_REAL, no como prueba de identidad remota:
`/home/jorgegmen/Documentos/TFG-planificacion-local/sprint10_github_ready_2026-10-20/05_S10-05.md`,
SHA-256 `774ae50ae6d16e1a1d15f9915112095e38305447fb0cdc1f7aafb4e11c235e6b`.
La matriz de §23 sigue siendo un **desglose operativo de verificación**,
contrastado ahora con los dos extractos originales facilitados por el autor
(fuente y hash en §24), con el resto del alcance previo y con el encargo
vigente. No constituye una numeración literal de la DoD ni acepta por sí misma
el manifiesto o la DoD integral. La identidad textual del resto del cuerpo
remoto no se ha verificado; no se sustituye por una reformulación de ChatGPT.

El nuevo encargo de cierre del 25/10 presenta como fuente original del autor
el objetivo de seleccionar por desarrollo artefacto y hasta dos finalistas,
la DoD de comparación/controles/selección trazables, artefactos recuperables
y freeze revisado, y la obligación de manifiesto aprobado e identificado y
aceptación final antes de Done. Se contrastan todas esas cláusulas en §23,
junto con los gates y obligaciones previas conservados; no se inventan otros
por exigir una victoria predictiva o terminar toda la plataforma. La fuente
exacta del encargo actual y su hash figuran en §25. No se realiza una nueva
consulta remota ni se equipara la transcripción a verificación de GitHub.

### 15.2 Inventario de la consolidación

El análisis nuevo se conserva privado e ignorado en:
`ml/reports/rhythm_v1/issue139_campaign_v1/analysis_phase_c_controls_and_seeds_20261024.json`.
Incluye predicciones ya persistidas concatenadas, métricas globales/por grupo,
medias/desviaciones, procedencia de 132 archivos y manifiestos originales;
no contiene nuevas inferencias. Se creó de forma exclusiva, sin sobrescribir
ninguna evidencia. SHA-256 de sus bytes: `0549b35cf4ed96682866a55a4a5874c899afd125e8f41e3fb9bcf6ef86f99541`.
El objeto puro `aggregate_subject_controls` tiene hash canónico
`b4a073970d29a9b697d18d08b56593e5d4036156553c4ad4eea3d805f4797f3c`.
El análisis anterior `analysis_seed42_43_44_and_epoch_proposal_20261024.json`
permanece intacto, SHA-256
`8ee5d9d9bc5ed3cc9c00ff0a70cbf6ec50f2a8c8239e2dbbd2c1571aa0accaf8`;
sus estados de propuesta son cronológicos y se completan con la aprobación
numérica externa. Los hashes canónicos de objetos se distinguen de los hashes
de bytes de archivos, y ninguno es una firma digital.

Las fuentes nuevas comparten raíz de informes
`ml/reports/rhythm_v1/issue139_fcn_stability_v1/<intento>/`; los modelos tienen
la raíz paralela `ml/models/rhythm_v1/issue139_fcn_stability_v1/<intento>/`.
En la tabla se abrevia únicamente el prefijo común `issue139_fcn_` del intento.

| Sufijo de intento | SHA-256 de result.json | SHA-256 de checkpoint.pt |
|---|---|---|
| `seed43_01` | `4e212ae9a9c3ea7c226a61f1ad18cbdc237dd46f188f32cb14c6ba99e3c107a6` | `b6d5c3a34cf9b834a9078ccb15c5cdbdc2c382e4f22c6ca1b6e1ae77d8dd629c` |
| `seed44_01` | `8f9ec812a27c352eabfdd91af18d050fc1a84b300225a0b51d51a2cc1ccf4ee5` | `5310737ee684b06a7ba03c28b2826d36ba7d8c337c1ce6cebf76f3e9c0ff8d5f` |
| `subject_201_202_01` | `04c98cab0a9131e4f3d54e8b1b0e882736e60a7886109755997c17b89d68bdaf` | `b4b7c7ae768c59b862f29acac9f0c9e9c2085dd80e1e6415be0fb70ecbc10824` |
| `subject_203_01` | `272cfef47ee11c7c02191affd3af08df131ccdce3600cd0b5ec3e6a39aaad31e` | `361c72d05663fde2e03d607643a67d1a08001573cfe05727e905ce98649c1184` |
| `subject_210_01` | `94d7ca35787d3f8fe470b12533645c5b116869bd8a89fabf8ce8b8b915cf0654` | `7c49be7ee94f28575393291d3f62acf473abe4dd0f078badacb8cff843bdd72d` |
| `subject_217_01` | `13035b90d93e4530a36a23d2398385c22ad1182d3dc71a42ed24ac5a36470182` | `ccf3a5453aa8c41c1ba8e66134459e34ba96d2afcff01eb46d401ec50293180f` |
| `subject_222_01` | `100f84098750b16817859a233d6562641d192956b69a9ae9cfc3633be04c0471` | `80e2fbcaf0aea15e6c864cb4b6140c61276313208f054bbe0b61eac61365f53f` |

## 16. Repeticiones equivalentes 42/43/44

Los tres runs están COMPLETED, con recarga y costes completos; conservan
train 4.165/validation 1.154, IDs/orden, representación, arquitectura,
optimizador y regla de selección. La equivalencia se comprueba contra fuentes
originales congeladas, identidades de población y evidencias, sin ejecutar el
modelo. La seed 42 de #123 usa runtime histórico
`2a79c58d66af0b3f0f8cd1f71b112a24ad7434e67cd4ce57b19ce0d99c69a051`
y driver 595.91.07; seeds 43/44 usan el runtime de §15 y driver 595.99.02.
La orquestación cambia; no se promete identidad numérica entre entornos ni
se atribuye toda diferencia exclusivamente a la semilla.

| Seed / procedencia | Épocas ejecutadas / checkpoint | Matriz operacional N/AFIB/unavailable | Macro-F1 | BA | P AFIB | R AFIB | F1 AFIB |
|---|---:|---|---:|---:|---:|---:|---:|
| 42 / #123 | 22 / 14 | `[[937,82,0],[69,66,0]]` | 0.6959315971 | 0.7042089194 | 0.4459459459 | 0.4888888889 | 0.4664310954 |
| 43 / #139 | 30 / 22 | `[[1006,13,0],[87,48,0]]` | 0.7212237168 | 0.6713989750 | 0.7868852459 | 0.3555555556 | 0.4897959184 |
| 44 / #139 | 18 / 10 | `[[940,79,0],[87,48,0]]` | 0.6426391469 | 0.6390142842 | 0.3779527559 | 0.3555555556 | 0.3664122137 |

Cobertura 1 y unavailable 0 en los tres. Detecciones AFIB 203/217: 66/0, 48/0
y 48/0, con soportes 126/9. Las métricas N y el agregado completo se conservan
sin fusionar predicciones ni construir un ensemble:

| Métrica | Media de las tres seeds | Desviación muestral (ddof=1) |
|---|---:|---:|
| Macro-F1 | 0.6865981536 | 0.0401150661 |
| BA | 0.6715407262 | 0.0325975488 |
| Precisión AFIB | 0.5369279826 | 0.2191226679 |
| Sensibilidad AFIB | 0.4000000000 | 0.0769800359 |
| F1 AFIB | 0.4408797425 | 0.0655403568 |
| Precisión N | 0.9223671123 | 0.0082397055 |
| Recall N = especificidad AFIB | 0.9430814524 | 0.0382728165 |
| F1 N | 0.9323165647 | 0.0179139836 |
| Cobertura | 1.0000000000 | 0.0000000000 |

La dispersión es descriptiva de tres runs, no un intervalo de confianza de
población. No se escoge seed 43 por su macro-F1 ni se usa otra seed para
sustituir el resultado histórico. La mediana **14/22/10 = 14**, ya aceptada,
se aplica por igual a todos los controles; no se solicita aprobarla otra vez.
El `source_ref` de las tres evidencias del presupuesto es
`a30cd3ace6d6a35786257cb99d8954ece8ed787827c269141d04eed7def4d47a`.

## 17. Cinco controles por sujetos: ejecución y resultados

Se verifican los IDs guardados frente al plan autenticado: los cinco held-outs
son disjuntos, cubren exactamente **5.319 ventanas y 35 grupos una sola vez**
y su unión coincide con el desarrollo original (4.902 N/417 AFIB). Cada fit usa
28 grupos y reserva siete, conserva seed 42, normalizador/balance/BN aprendidos
solo en su training efectivo y ejecuta exactamente **14 épocas**. Las curvas
no contienen métricas del held-out durante el ajuste. El checkpoint de época
14 es el último fijo, no un máximo seleccionado sobre ese grupo. Train y
evaluation de cada control son disjuntos; los entrenamientos de distintos
controles sí se solapan.

Cada entrega contiene recarga VERIFIED, costes MEASURED y los 14 artefactos
exigidos, con hashes concordantes con resultado y ledger. Los resúmenes
intermedios conservan NOT_VERIFIED/NOT_MEASURED antes de recarga/benchmark;
el resumen final registra sus resultados posteriores. Son snapshots
cronológicos, no estados terminales contradictorios.

| Control | N / AFIB reservadas | Matriz 2×3 (columnas N, AFIB, unavailable) | Macro-F1 | BA | P AFIB | R AFIB | F1 AFIB |
|---|---:|---|---:|---:|---:|---:|---:|
| 201_202 | 1182 / 111 | `[[600,582,0],[0,111,0]]` | 0.4747600382 | 0.7538071066 | 0.1601731602 | 1.0000000000 | 0.2761194030 |
| 203 | 874 / 126 | `[[630,244,0],[80,46,0]]` | 0.5083041958 | 0.5429515819 | 0.1586206897 | 0.3650793651 | 0.2211538462 |
| 210 | 817 / 169 | `[[595,222,0],[1,168,0]]` | 0.7216265523 | 0.8611785070 | 0.4307692308 | 0.9940828402 | 0.6010733453 |
| 217 | 1013 / 9 | `[[829,184,0],[9,0,0]]` | 0.4478660184 | 0.4091806515 | 0.0000000000 | 0.0000000000 | 0.0000000000 |
| 222 | 1016 / 2 | `[[1006,10,0],[2,0,0]]` | 0.4970355731 | 0.4950787402 | 0.0000000000 | 0.0000000000 | 0.0000000000 |

Cobertura 1 y unavailable 0 en cada control; los denominadores no se filtran.
Métricas de N complementarias:

| Control | Precisión N | Recall N = especificidad AFIB | F1 N |
|---|---:|---:|---:|
| 201_202 | 1.0000000000 | 0.5076142132 | 0.6734006734 |
| 203 | 0.8873239437 | 0.7208237986 | 0.7954545455 |
| 210 | 0.9983221477 | 0.7282741738 | 0.8421797594 |
| 217 | 0.9892601432 | 0.8183613031 | 0.8957320367 |
| 222 | 0.9980158730 | 0.9901574803 | 0.9940711462 |

### 17.1 Resultados de los 35 grupos

TN/FP cuenta N correctas/falsas AFIB; TP/FN, AFIB detectadas/omitidas.
Unavailable es cero y cobertura 1 en los 35 grupos. Un guion indica soporte
cero de esa clase, no un caso descartado. Los resultados completos por clase,
incluidas precisiones y valores NA, están en el agregado privado de §15.2.

| Grupo (prefijo mitdb_subject_) | N: TN/FP | AFIB: TP/FN | Especificidad AFIB | Sensibilidad AFIB | F1 N | F1 AFIB |
|---|---:|---:|---:|---:|---:|---:|
| 100 | 179/0 | — | 1.0000000000 | NA | 1.0000000000 | NA |
| 103 | 179/0 | — | 1.0000000000 | NA | 1.0000000000 | NA |
| 106 | 105/14 | — | 0.8823529412 | NA | 0.9375000000 | NA |
| 108 | 17/162 | — | 0.0949720670 | NA | 0.1734693878 | NA |
| 109 | 22/157 | — | 0.1229050279 | NA | 0.2189054726 | NA |
| 112 | 179/0 | — | 1.0000000000 | NA | 1.0000000000 | NA |
| 113 | 179/0 | — | 1.0000000000 | NA | 1.0000000000 | NA |
| 115 | 179/0 | — | 1.0000000000 | NA | 1.0000000000 | NA |
| 116 | 179/0 | — | 1.0000000000 | NA | 1.0000000000 | NA |
| 117 | 179/0 | — | 1.0000000000 | NA | 1.0000000000 | NA |
| 118 | 179/0 | — | 1.0000000000 | NA | 1.0000000000 | NA |
| 119 | 93/0 | — | 1.0000000000 | NA | 1.0000000000 | NA |
| 121 | 72/107 | — | 0.4022346369 | NA | 0.5737051793 | NA |
| 122 | 2/177 | — | 0.0111731844 | NA | 0.0220994475 | NA |
| 123 | 179/0 | — | 1.0000000000 | NA | 1.0000000000 | NA |
| 124 | 156/10 | — | 0.9397590361 | NA | 0.9689440994 | NA |
| 200 | 0/48 | — | 0.0000000000 | NA | 0.0000000000 | NA |
| 201_202 | 4/175 | 111/0 | 0.0223463687 | 1.0000000000 | 0.0437158470 | 0.5591939547 |
| 203 | — | 46/80 | NA | 0.3650793651 | NA | 0.5348837209 |
| 205 | 171/3 | — | 0.9827586207 | NA | 0.9913043478 | NA |
| 207 | 121/8 | — | 0.9379844961 | NA | 0.9680000000 | NA |
| 208 | 8/113 | — | 0.0661157025 | NA | 0.1240310078 | NA |
| 209 | 161/0 | — | 1.0000000000 | NA | 1.0000000000 | NA |
| 210 | — | 168/1 | NA | 0.9940828402 | NA | 0.9970326409 |
| 212 | 179/0 | — | 1.0000000000 | NA | 1.0000000000 | NA |
| 214 | 1/161 | — | 0.0061728395 | NA | 0.0122699387 | NA |
| 215 | 164/12 | — | 0.9318181818 | NA | 0.9647058824 | NA |
| 217 | — | 0/9 | NA | 0.0000000000 | NA | 0.0000000000 |
| 220 | 173/0 | — | 1.0000000000 | NA | 1.0000000000 | NA |
| 222 | 69/1 | 0/2 | 0.9857142857 | 0.0000000000 | 0.9787234043 | 0.0000000000 |
| 223 | 129/0 | — | 1.0000000000 | NA | 1.0000000000 | NA |
| 228 | 99/24 | — | 0.8048780488 | NA | 0.8918918919 | NA |
| 230 | 56/0 | — | 1.0000000000 | NA | 1.0000000000 | NA |
| 233 | 73/69 | — | 0.5140845070 | NA | 0.6790697674 | NA |
| 234 | 174/1 | — | 0.9942857143 | NA | 0.9971346705 | NA |

Solo 201_202 y 222 contienen ambas clases: macro-F1/BA respectivamente
0.3014549008/0.5111731844 y 0.4893617021/0.4928571429. En los otros 33 grupos,
macro-F1 y BA binarias son **NA**; las métricas con soporte se conservan.
La especificidad es NA en grupos sin N. Precisión AFIB sin predicción positiva
se informa como 0 cuando hay soporte real AFIB, con precisión matemáticamente
no definida identificada en los artefactos conforme al contrato histórico;
no se reemplazan valores NA por ceros donde falta soporte real.

Hay falsas AFIB concentradas en varios grupos N, por ejemplo 122 (177/179),
214 (161/162), 108 (162/179), 109 (157/179) y 200 (48/48). El grupo mixto
201_202 detecta sus 111 AFIB pero produce 175 falsas AFIB entre 179 N. No se
atribuye una causa fisiológica, de dispositivo o de aprendizaje no demostrada.

### 17.2 Tres agregaciones distintas

**Media no ponderada entre cinco controles**, con dispersión muestral:

| Métrica | Media | Desviación muestral (ddof=1) |
|---|---:|---:|
| Macro-F1 | 0.5299184756 | 0.1096306390 |
| BA | 0.6124393174 | 0.1882632280 |
| Precisión AFIB | 0.1499126161 | 0.1760746520 |
| Sensibilidad AFIB | 0.4718324411 | 0.5020842494 |
| F1 AFIB | 0.2196693189 | 0.2475717403 |
| Precisión N | 0.9745844215 | 0.0489597590 |
| Recall N = especificidad AFIB | 0.7530461938 | 0.1749118482 |
| F1 N | 0.8401676322 | 0.1189413953 |
| Cobertura | 1.0000000000 | 0.0000000000 |

**Concatenación de las predicciones held-out ya persistidas**, autenticadas y
sin IDs repetidos, no de las cien ventanas del benchmark:

```text
                       Pred. N  Pred. AFIB  unavailable
N (4.902)                 3660       1242           0
AFIB (417)                  92        325           0
```

| Métrica | Concatenación (5.319 ventanas) | Sin solo el grupo 203 (5.193 ventanas) |
|---|---:|---:|
| Macro-F1 | 0.5867362985 | 0.5808454484 |
| BA | 0.7630052629 | 0.8526984568 |
| Precisión AFIB | 0.2074026803 | 0.1834319527 |
| Sensibilidad AFIB | 0.7793764988 | 0.9587628866 |
| F1 AFIB | 0.3276209677 | 0.3079470199 |
| Precisión N | 0.9754797441 | 0.9967320261 |
| Recall N = especificidad AFIB | 0.7466340269 | 0.7466340269 |
| F1 N | 0.8458516293 | 0.8537438768 |
| Cobertura | 1.0000000000 | 1.0000000000 |

Sin 203 se eliminan exclusivamente sus 126 AFIB; se conservan los seis grupos
N de ese control. La matriz pasa a `[[3660,1242,0],[12,279,0]]`, soporte
4.902 N/291 AFIB. No es una mejora del modelo ni un motivo para elegir ese
subconjunto; el resultado principal incluye 203.

**Sensibilidad por grupo AFIB y media con igual peso por grupo:**

| Grupo AFIB | Detectadas / soporte | Sensibilidad |
|---|---:|---:|
| 201_202 | 111/111 | 1.0000000000 |
| 203 | 46/126 | 0.3650793651 |
| 210 | 168/169 | 0.9940828402 |
| 217 | 0/9 | 0.0000000000 |
| 222 | 0/2 | 0.0000000000 |

La sensibilidad concatenada **325/417 = 77,93765 %** pondera por ventanas;
la media no ponderada entre esos cinco grupos es **47,18324 %** (desviación
muestral 0.5020842494). Coincide aquí con la media de recalls de controles
porque cada control contiene un solo grupo con AFIB. Ambas magnitudes son
correctas y responden a ponderaciones diferentes. El 217 tiene nueve ventanas
AFIB y el 222 dos: una detección cambia sus sensibilidades 11,11 y 50 puntos
porcentuales, respectivamente. No se tratan ventanas como sujetos independientes.

Las predicciones concatenadas proceden de **cinco modelos distintos**, no de
un checkpoint web final. La dispersión entre controles no es un error estándar
ni un intervalo de confianza de generalización: hay entrenamientos compartidos,
solo cinco grupos AFIB y dependencia indirecta de validation original al fijar
épocas. Es sensibilidad posterior a selección, no test independiente, CV
anidada ni evidencia clínica. Los controles adversos limitan conclusiones;
no se usan para optimizar umbrales/épocas, cambiar el ganador automáticamente,
elegir el fold favorable o abrir test.

## 18. Comparación entre familias sin alterar sus estados

La tabla siguiente conserva el **cribado histórico seed 42** sobre las mismas
1.154 ventanas de validation (1.019 N/135 AFIB). No se mezcla con la media FCN
de §16: los demás cribados no pasan a tener tres repeticiones por esta tabla.
Todos tienen predicciones disponibles sobre ese denominador; los históricos
Dummy/RF usan matrices 2×2, no se inventan scores ni artefactos 2×3 históricos.
Los demás conservan matriz 2×3 y unavailable 0.

| Familia | Estado científico | Macro-F1 | BA | R AFIB | Especificidad N | AFIB detectadas 203 / 217 | Elegibilidad / limitación |
|---|---|---:|---:|---:|---:|---:|---|
| Dummy | Histórico completado | 0.4689369535 | 0.5000000000 | 0.0000000000 | 1.0000000000 | 0 / 0 | Referencia mayoritaria |
| RF-G2 | Histórico completado reutilizado | 0.4634468177 | 0.4816232327 | 0.0074074074 | 0.9558390579 | 1 / 0 | Referencia; costes no equivalen al registro pleno #120 |
| SVM-RBF G2 | COMPLETED | 0.4434343185 | 0.4385381456 | 0.0370370370 | 0.8400392542 | 5 / 0 | Válida; fuera de banda predictiva |
| LightGBM G2 | COMPLETED | 0.4689369535 | 0.5000000000 | 0.0000000000 | 1.0000000000 | 0 / 0 | Válida; fuera de banda predictiva |
| FCN-Wang 42 | COMPLETED | 0.6959315971 | 0.7042089194 | 0.4888888889 | 0.9195289500 | 66 / 0 | Promovida a estabilidad en §14 |
| BiLSTM | FAILED | 0.6212495755 | 0.6163013848 | 0.3111111111 | 0.9214916585 | 39 / 3 | Métricas persistidas; costes NOT_MEASURED |
| TCN | COMPLETED | 0.6124952534 | 0.7621669756 | 0.8148148148 | 0.7095191364 | 110 / 0 | Válida; fuera de banda macro-F1 |
| TST-Zerveas | COMPLETED | 0.5722984063 | 0.5583724058 | 0.1481481481 | 0.9685966634 | 20 / 0 | Válida; fuera de banda macro-F1 |
| Andreotti | INTERRUPTED, parcial | 0.8133592107 | 0.7726492931 | 0.5629629630 | 0.9823356232 | 76 / 0 | Recarga final NOT_VERIFIED; costes NOT_MEASURED |
| RF-G1G2 / #122 | NOT_PERFORMED | NA | NA | NA | NA | NA | G1 suspendido; no puntuación cero ni diferimiento aceptado |

La excepción aceptada de [#136, §19](issue_136_bilstm_tcn_ritmos.md) no cambia
BiLSTM FAILED ni completa sus costes: nueve épocas, checkpoint 1 y resultados
predictivos conservados; excluida de comparaciones que necesitan esos costes.
TCN conserva su campaña COMPLETED. [TST, #137](issue_137_tst_zerveas_ritmos.md)
completó 23 épocas, checkpoint 15, recarga VERIFIED/costes MEASURED; su baja
sensibilidad no es un fallo de protocolo.

[Andreotti, #138](issue_138_andreotti_resnet_ritmos.md) conserva 14 épocas,
checkpoint 11 y `KeyboardInterrupt`, sin causa más específica demostrada.
La aceptación de su tarea por la vía de fallo documentado no completa la
campaña. Su macro-F1 parcial más alta no le da automáticamente elegibilidad
ni permite proclamar convergencia o desplazar a FCN. PatchTST sigue inactivo
por la reasignación documentada de #105; no se activa para llenar un cupo.

La promoción histórica de §14 aplica elegibilidad antes de puntuar. Entre
campañas completas/admisibles, máximo macro-F1 FCN42 = 0.6959315970858962;
banda inicial ≥ 0.6909315970858962. Solo FCN permanece. La banda BA se calcula
**dentro del subconjunto superviviente**, ≥ 0.6992089194199106. Si persistieran
varias configuraciones: menor latencia mediana **integral comparable** bajo
iguales condiciones, menor tamaño serializado y después ID lexicográfico.
No se trata de empates por pares, ni se usa latencia model-only. No fue
necesario un desempate de coste en aquella promoción.

Conforme a #95, la valoración final de finalistas estocásticos usa agregados
42/43/44 y su dispersión, no su mejor seed. En el escenario A solo se promovió
FCN; su agregado es el de §16. No se simulan agregados de otros métodos, ni se
reabre el ranking usando folds o Andreotti parcial. Las representaciones son
las preregistradas de cada sistema (G2, z-score global FCN, identidad externa
en TCN/TST, z-score por ventana Andreotti), no un experimento causal que aísle
solo arquitectura. Validation interviene en selección: no es test independiente
ni demuestra transferencia de MIT-BIH MLII/mV a capturas propias A0/ADC.

### 18.1 Fuentes originales de la comparación

Rutas privadas relativas a `ml/reports/rhythm_v1/`; se comprueban sus bytes.
Las métricas de BiLSTM/Andreotti proceden de predicciones persistidas, no de
un nuevo forward ni de un resumen terminal COMPLETED inventado.

| Fuente | Ruta bajo esa raíz | SHA-256 |
|---|---|---|
| Dummy | `issue109_initial_baselines_v1/metrics.json` | `4d52732bb92482f83c379d39f89d433187de9ebf3071a96f4bd7c58b0f8e038b` |
| RF-G2 | `issue103_duration_v1/rf_g2_10s_result.json` | `00d62640f90d78d85c624a7daeac19dd1d62b93b884cf47c2de907fee371244a` |
| SVM | `issue127_classical_v1/issue127_svm_fit_01/metrics.json` | `073b8557561ef4bf75812888325ada2dde1e1522b6692b542a88d97c83fa4c12` |
| LightGBM | `issue127_classical_v1/issue127_lightgbm_fit_01/metrics.json` | `c898f18e287f38d2904ec0d93f5fcd106b48a3e9ed6019f021122e4014b2d689` |
| FCN42 | `issue123_fcn_v1/issue123_fcn_screening_01/result.json` | `30a7eee8092804243df5b4fab1c67fb4c6facb3d4fef3cd4fb5f0fec32fb3dd2` |
| BiLSTM | `issue136_bilstm_v1/issue136_bilstm_screening_01/selected_predictions.json` | `98585c838b5f3a88fd2e2c56ef0eb17cc16a6aa298b106d968f26e6c6aa2501f` |
| TCN | `issue136_tcn_v1/issue136_tcn_screening_01/summary.json` | `55efcf223464300b437bc128f05834f635c596393941593a77818e01b1c27db9` |
| TST | `issue137_tst_zerveas_v1/issue137_tst_screening_01/summary.json` | `d5138ee1943bebaa23647ab1316ab0e7422068daa79863721de3c716d7c5a6c4` |
| Andreotti | `issue138_andreotti_v1/issue138_andreotti_screening_01/selected_predictions.json` | `01b3109cfe68bad8138f91926b5b06b3d68495ff06349d8c8495b486e31753e0` |

## 19. Costes medidos y límites de comparabilidad

Costes originales persistidos; mediana/p95 de inferencia integral **residente**,
no adquisición ni carga inicial de modelo/disco ni latencia E2E de plataforma:

| Método / run | Fit (s) | Mediana / p95 residente (ms) | Estado y frontera |
|---|---:|---:|---|
| Dummy | 0.001536 | 0.849943 / 0.923551 | Histórico, no registro pleno #120 |
| RF-G2 | 0.261509 | 23.756488 / 24.264494 | Histórico; RSS RF no registrado |
| SVM-G2 | 0.934382 | 1.886637 / 2.024134 | Integral MEASURED, CPU identidad→G2→scaler/modelo |
| LightGBM-G2 | 0.978917 | 2.352101 / 2.546896 | Integral MEASURED, CPU identidad→G2→modelo |
| FCN42 | 235.036626 | 1.066891 / 1.125165 | MEASURED, frontera de fit histórica incluye I/O |
| BiLSTM | NOT_MEASURED | NOT_MEASURED | No reconstruir medidas desde tiempos del supervisor |
| TCN | 349.690333 | 2.503867 / 2.725448 | MEASURED, fit excluye I/O |
| TST | 5792.078267 | 15.317890 / 15.787539 | MEASURED, después de preparación/balance |
| Andreotti | NOT_MEASURED | NOT_MEASURED | Faltan telemetría/benchmark final completos |
| FCN seed43 | 311.337420 | 1.075792 / 1.124963 | MEASURED; fit excluye carga I/O inicial |
| FCN seed44 | 185.275343 | 1.080288 / 1.134555 | MEASURED; fit excluye carga I/O inicial |
| FCN subject_201_202 | 128.547444 | 1.036538 / 1.078795 | MEASURED; fit excluye carga I/O inicial |
| FCN subject_203 | 138.023511 | 1.043798 / 1.106905 | MEASURED; fit excluye carga I/O inicial |
| FCN subject_210 | 138.926827 | 1.031239 / 1.084022 | MEASURED; fit excluye carga I/O inicial |
| FCN subject_217 | 137.352926 | 1.029076 / 1.067089 | MEASURED; fit excluye carga I/O inicial |
| FCN subject_222 | 137.328015 | 1.235425 / 1.413732 | MEASURED; fit excluye carga I/O inicial |

Todos los siete nuevos runs usan los mismos 100 IDs prefijados, diez
calentamientos y batch 1. Hash de IDs:
`d74e71e847a920c00fda7e9d1b6985829d465414474dcf871721865aa422da3a`;
política de costes:
`6396dec79cb040a98f298c1ea7243dc264b1a34cc8df59b24e1de22c431cf7da`.
En controles, parte de esos IDs técnicos puede pertenecer al training del
fold: se usan solo para coste, no como evaluación held-out ni selección.

La frontera neuronal residente incorpora transformación propia, transferencias,
modelo, retorno y sincronización. El model-only es complementario. Los clásicos
CPU incorporan G2 y transformadores; hardware y representación difieren. Ni el
estado MEASURED ni compartir IDs bastan para un desempate entre condiciones no
homólogas. FCN42 usó driver 595.91.07; TCN/TST y los siete fits de #139,
595.99.02. Los nuevos FCN comparten RTX 3060 Laptop, PyTorch 2.10.0+cu128,
CUDA 12.8, Python 3.12.3, NumPy 2.4.4, cuatro hilos y FP32 sin AMP/TF32.
Las diferencias entre fits, épocas, población, carga y ambiente impiden
presentar cocientes como speedups causales.

Los siete nuevos FCN tienen 264.962 parámetros, pico CUDA asignado
455.033.856 bytes y reservado 538.968.064 bytes; el contador se reinicia antes
del fit, por lo que no es un pico aislado de inferencia. RSS de proceso y pico
muestreado del supervisor son mediciones distintas. TCN/TST/FCN42 tampoco
comparten exactamente el momento de lectura de memoria. Los inventarios de
artefactos incluyen elementos diferentes: su tamaño no equivale al de una
aplicación desplegada ni debe mezclarse con tamaño de solo checkpoint.

Para SVM/LightGBM la evidencia integral es `integral_costs_v1.json`, no sus
`costs.json` secundarios PARTIALLY_MEASURED. Las rutas son las mismas carpetas
que sus métricas en §18.1. Hashes de costes originales:

| Fuente de coste | SHA-256 |
|---|---|
| SVM integral_costs_v1.json | `8cf3c3d3b429d7c5b4bf007121998379ea218c1cff137575e9da749100201af9` |
| LightGBM integral_costs_v1.json | `527f32ce87d5da9976d8a32deb50024a408132c1cb103e186a252ad737742aa0` |
| FCN42 costs.json | `316c9849aad2f0f75d9b8a82197a587374124041e117eb8d8967e65637348240` |
| TCN costs.json | `a2d28072d42204fcecef8bd1eaf64efb7d6ff940097cbc5359cbc8beb2fd091a` |
| TST costs.json | `891080f799f4b3d067f09f5acbaacefab8e6b467c1485faa7cc25c15d26526bf` |

Los hashes de costes/observaciones de cada nuevo FCN figuran en los manifiestos
originales autenticados y en el agregado privado de §15.2. No se repiten
mediciones para homogeneizarlas artificialmente.

## 20. Alcance de #122: diferimiento expreso registrado — 25/10/2026

[#135, §5](../sprint/issue_135_alcance_recursos_sprint10.md) y
[#105, §7](issue_105_metodos_publicados_comparacion_propia.md) identifican la
pregunta propia: cuánto aporta G1 de RR automáticos a G2 frente a RF-G2.
El autor **decide no ejecutar RF-G1G2 en esta versión** y acepta que esa
pregunta permanece sin responder. El motivo es el resultado científico de
calidad FAIL de [#121](issue_121_xqrs_viabilidad_rr.md), que mantiene G1
suspendido. No se transforma en una avería técnica pendiente ni demuestra
superioridad de G2 o inutilidad general de RR/XQRS. #105 §7 contempla suspender
G1 y continuar métodos sin RR cuando falla el gate; no permite sustituir la
pregunta por RR anotados, otro detector o una contribución diferente sin revisión.

Se conserva #122 como investigación pendiente/bloqueada, con identidad y DoD
intactas y RF-G1G2 NOT_PERFORMED. Destino decidido: **backlog de investigación
pendiente de planificación específica**, sin fecha inventada, traslado automático
a Sprint 11 ni cierre como completada. Es una delimitación expresa del alcance
de esta versión, no comparación ejecutada ni autorización de otra investigación.
No se modifica aquí ningún estado, milestone, comentario o cuerpo de GitHub.

**Revisión académica: condición de aplicabilidad pendiente.** #135 §5 (líneas
106 y 111) exige revisión con Roberto cuando el cambio afecte al objetivo o
compromiso de tutoría, y resolución del alcance por el autor «con revisión
académica cuando proceda»; §11 conserva esa condición. No establece aprobación
incondicional del tutor para todo freeze. Las
[decisiones de tutoría](../architecture/decisiones_post_tutoria_2026-10-06.md),
§A y §E.7, conservan la comparación con la propuesta propia y su justificación;
no acreditan que este diferimiento cumpla o deje de afectar ese compromiso.

La decisión actual no modifica por sí sola los objetivos académicos acordados.
La propuesta formal localizada no exige específicamente RF-G1G2, pero el
compromiso posterior de tutoría sobre comparación con la aportación propia
sigue sin una revisión de alcance localizada. Tras contrastar ambas fuentes
(§25.2), el dictamen es **APPLICABILITY_NOT_VERIFIED**. Queda pendiente aclarar
esa aplicabilidad y, si procede, obtener la revisión; no se inventa aprobación
de Roberto ni una dispensa. La decisión del autor sí está satisfecha y no
vuelve a presentarse como ausente.

El antiguo FREEZE_BLOCKED_PENDING_122_SCOPE_DECISION se conserva en los
antecedentes y agregados históricos, sin reescribirlos. El estado descriptivo
actual es **FREEZE_BLOCKED**: decisión registrada, política temporal identificada
para revisión, aplicabilidad académica sin aclarar y aceptación del manifiesto/
DoD pendientes. Es un estado documental, no un cambio de enums de software. #135 conserva su
checkpoint histórico del 22/10; esta fase no crea otro ni declara realizado el
de #145. El corte de Sprint 10 sigue siendo el 25/10.

## 21. Artefacto experimental elegido: FCN seed 42, sin refit — 25/10/2026

El autor elige **issue123_fcn_screening_01, FCN-Wang seed 42, checkpoint original
de época 14**, con su normalizador y configuración ejecutada originales como
conjunto inseparable. Es elección para futura integración experimental, no
selección retrospectiva de la mejor seed ni de un control por sujetos.
No se atribuyen a este checkpoint las métricas concatenadas de cinco modelos.

Raíz histórica: `ml/models/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/`.
Los tres archivos coinciden por lectura de bytes con los hashes esperados,
sin cargarlos, copiarlos ni alterarlos:

| Archivo | Bytes | SHA-256 |
|---|---:|---|
| checkpoint.pt | 1.071.262 | `ec14c35675bf5ebd5200d21bdc93820a1e3b1f28b2a557a86f867bdd431cfff5` |
| transform.json | 266 | `57fb8b4f120fe290ddb1f3198dd875ed2960c7d9862780c2d8cb2c2b710fb4d4` |
| executed_config.json | 5.787 | `860668abf62374acaf857366ee8658decdb2193c390f9841cdb7e61a0de91ef2` |

Se conserva receta original `ml/configs/rhythm_v1/fcn_inicial_v1.json`, SHA de
bytes `e52b2db1ac22d59203ba50a2ea3da7287870d2f0a80c668a4c2550dc0325d241`:
MLII/mV/360 Hz, ventanas de 3.600 muestras, preparación externa identidad,
FCN 128/256/128 con kernels 8/5/3, BN/ReLU, global average pooling y dos logits;
264.962 parámetros. Normalizador global aprendido solo en las 4.165 ventanas
train originales: media −0.40324062358276647, desviación 0.4438291238219716,
14.994.000 muestras, acumulación float64, ddof=0, epsilon 1e−8 y salida float32.
No se recalcula ni se sustituye por el de otro fit o un z-score por ventana.

Adam lr 0,001, batch 16, pérdida ponderada exclusivamente desde train,
seed 42, máximo 60/patience 8 y primer máximo estricto de macro-F1 validation;
22 épocas ejecutadas y checkpoint 14. Se mantienen argmax con empate N y score
softmax AFIB no calibrado. Métricas del representante: macro-F1
0.6959315970858962, BA 0.7042089194199106 y sensibilidad AFIB 66/135; se
distinguen de la estabilidad agregada de §§16–17 y no son test independiente.

**Identidades históricas separadas.** #123 conserva runtime
`2a79c58d66af0b3f0f8cd1f71b112a24ad7434e67cd4ce57b19ce0d99c69a051`,
identificado por sus cinco archivos efectivos en result.json. El preregistro
general de #123 declara base Git `af78924946c48c2a11f246f63217e27bd440290a`:
es una base previa, no un commit que ya contuviera toda la nueva ingeniería
([#123, «Ejecución y resultados observados»](issue_123_fcn_inicial_ritmos.md)). Sus fuentes efectivas quedan
identificadas por hashes. El preregistro general tiene SHA-256
`91010687555c94ed17e9933f417d3f10473a6a8ea6b85c85ea6fce92edb737af`;
el específico del screening, `2e6bfc9cf59ff905fc847bdeba1575a28e9f759a36f6b9f1b6404bd2c3957994`.

El entorno persistido de #123 declara Python 3.12.3, PyTorch 2.10.0+cu128,
CUDA runtime 12.8, NumPy 2.4.4, psutil 7.2.2, RTX 3060 Laptop y driver
595.91.07; cuatro hilos y batch train 16. No se sustituye por el driver
595.99.02, runtime `8c0ea354d6f351100d6b14bb6a7f2ea1a428ebd0a7a9f0a26f5bd02d6b54cdc3`
y commit científico `e38cd01f49c28d64a34f4316d79d09a7cba801de` de #139.
Son observaciones históricas, no un sondeo nuevo ni garantía de disponibilidad.

**No refit en esta versión: decisión adoptada, no alternativa pendiente.**
#92 §8 contempla explícitamente decidir si reajustar train+validation; #95 §9.2
y #120 §6 acotan y protegen esa eventual fase, sin obligar a ejecutarla.
No se activa ese cupo ni se cambia la población, el balance, BN o el
normalizador del representante. Un cambio futuro requerirá revisión expresa
de alcance y los permisos correspondientes antes de ejecutar, sin elegir
retrospectivamente artefactos por test.

La elección no autoriza inferencias, recarga de modelo ni conexión al servicio.
Recuperar bytes e inventario no es una nueva prueba de despliegue. La
integración y equivalencia offline/web pertenecen a #141/#142, con sus gates;
no hay eficacia clínica ni compatibilidad automática de A0/ADC con MLII/mV.

## 22. Borrador completo del manifiesto seleccionado — NO APROBADO

El siguiente objeto es un **borrador documental propuesto**, no un esquema
operativo oficialmente validado ni un permiso utilizable por el runner.
Contiene la selección y el no-refit decididos; approved=false y la aceptación
del manifiesto/DoD siguen separados de esas dos decisiones limitadas.
No incorpora un hash de sí mismo ni inventa un commit documental posterior.

```json
{
  "proposed_schema_label": "rhythm_freeze_draft/1.0.0",
  "schema_operational_validation": "NOT_PERFORMED_DOCUMENTARY_DRAFT_ONLY",
  "status": "DRAFT_IDENTIFIED_PENDING_ACADEMIC_CLARIFICATION_AND_AUTHOR_REVIEW",
  "approved": false,
  "approved_by": null,
  "approved_at": null,
  "freeze_state": "FREEZE_BLOCKED",
  "issue": 139,
  "scenario": "A",
  "limited_author_decisions": {
    "date": "2026-10-25",
    "source_document_sha256": "a44f8a4e5c3c450af4fbb1f2ea62f665500a84cdbd63875acf9e0ce70df2abd9",
    "scope_122": "DEFER_RF_G1G2_THIS_VERSION",
    "selected_attempt": "issue123_fcn_screening_01",
    "selected_seed": 42,
    "selected_checkpoint_epoch": 14,
    "refit": "NO_REFIT_THIS_VERSION",
    "manifest_approval_granted": false,
    "dod_acceptance_granted": false,
    "execution_go_granted": false
  },
  "scope_122": {
    "research_state": "NOT_PERFORMED",
    "g1_state": "SUSPENDED_QRS_QUALITY_FAIL_ISSUE121",
    "question_unanswered": "Aportacion de G1 RR automatico a G2 frente a RF-G2",
    "destination": "RESEARCH_BACKLOG_PENDING_SPECIFIC_PLANNING",
    "automatic_sprint11_transfer": false,
    "original_issue_identity_and_dod": "UNCHANGED",
    "academic_scope_review": {
      "requirement": "CONDITIONAL_IF_OBJECTIVE_OR_TUTORIAL_COMMITMENT_AFFECTED_ISSUE135",
      "applicability": "APPLICABILITY_NOT_VERIFIED",
      "tutor_acceptance_evidence": null,
      "formal_proposal_evidence": {
        "source": "25-26_TFG_Jorge_López_Gómez.pdf",
        "page": 2,
        "sha256": "0f275b2ab7b7132f299b09dd23dd30217ba22e72b8a145c25c283b4af7155bdb",
        "finding": "No specific G1/RR/RF-G1G2 objective; later tutorial own-contribution comparison commitment remains to clarify",
        "institutional_acceptance": "NOT_CERTIFIED_FROM_LOCAL_COPY"
      }
    }
  },
  "data": {
    "dataset": "mitbih_original/1.0.0",
    "development_manifest": {
      "path": "ml/data/manifests/rhythm_development_build_v1.json",
      "sha256": "22e5a08a7bcd01e95cb4ccd105bc4e886f749cab5c80f28a1a841f31e4841607"
    },
    "build_scientific_identity": "345a1bc1730f6f1f847fae8e99fa1d51778b04358f295a49a608f7a84aed39cd",
    "main_development_index": {
      "path": "ml/data/processed/rhythm_v1/development_build_v1/main_index.jsonl",
      "sha256": "9b3163298bca54c3d5c2479ea002604cdc99ebb64e045d1e2203083815a1c3d5"
    },
    "validation_reference_index": {
      "path": "ml/data/processed/rhythm_v1/development_build_v1/common_validation.jsonl",
      "sha256": "8f59e82d40d94d75bcbfc4f867901debb194ba80002412b926d7501202c3b88c"
    },
    "split_reference": {
      "path": "ml/data/splits/mitbih_original/rhythm_protocol_v1.json",
      "sha256": "28459b8816b6fd50f7a2c4d0860001f6488f4273b93f7c99b9f814311807af6c",
      "verification_scope": "ANCHORED_REFERENCE_NO_TEST_FILE_REOPENED"
    },
    "original_populations": {
      "train": {
        "windows": 4165,
        "N": 3883,
        "AFIB": 282,
        "groups": 27,
        "window_ids_sha256": "8cf245d89a6f483c1f00aaf04cf859cc4f11dea6370d661f2c2a9fe04d08a13f"
      },
      "validation": {
        "windows": 1154,
        "N": 1019,
        "AFIB": 135,
        "groups": 8,
        "window_ids_sha256": "bf110fcc7728f1fd068e60e257415dc73e1c722cb3c00739975de15ba764aa6f"
      }
    },
    "development_windows": 5319,
    "development_groups": 35,
    "development_population_sha256": "a6995d9d938558f3aaea04eb589f42acbcf98a67cd3d946bd51966133d1d2dab",
    "grouping": "201_202_share_group_and_split_records_and_clocks_remain_separate",
    "private_group_and_id_lists": "Existing preregistration and authenticated development indices; individual IDs are not copied here"
  },
  "input": {
    "channel": "MLII",
    "unit": "mV",
    "fs_hz": 360,
    "shape": [
      null,
      3600,
      1
    ],
    "class_mapping": {
      "0": "N",
      "1": "AFIB"
    },
    "annotations_or_metadata_inside_X": false,
    "own_A0_ADC_compatibility": "NOT_ESTABLISHED"
  },
  "temporal": {
    "duration_seconds": 10,
    "stride_seconds": 10,
    "first_decision_offset_seconds": 10,
    "grid_origin_tick_per_record": 0,
    "interval": "[t-10s,t)",
    "ticks_per_second_for_MITBIH": 360,
    "window_samples": 3600,
    "temporal_policy_ref": "rhythm_nonoverlap_10s/1.0.0/sha256:00180f34060389cfcbe3243b803bf1de63f49a80626803687960c61deaf4d731",
    "temporal_policy_ref_status": "SPECIFIED_PENDING_AUTHOR_REVIEW",
    "windowpolicy_materialization_and_web_validation": "FUTURE_ISSUES_141_142_NOT_PERFORMED",
    "new_documentary_specification": {
      "path": "docs/architecture/temporal_policy_10s_nonoverlap_v1.md",
      "sha256": "bc201207cdeb38db8d7b6edd03cda34a34a475f097d8a0cb689871132ae9bd5c",
      "first_documented_on": "2026-10-25",
      "payload": {
        "temporal_policy_id": "rhythm_nonoverlap_10s",
        "revision": "1.0.0",
        "duration_seconds": 10,
        "stride_seconds": 10,
        "first_decision_offset_seconds": 10
      },
      "payload_canonical_sha256": "00180f34060389cfcbe3243b803bf1de63f49a80626803687960c61deaf4d731",
      "historical_experiments_rewritten": false,
      "normative_acceptance": "PENDING_WITH_CONCRETE_MANIFEST_REVIEW"
    }
  },
  "preparation": {
    "external": "identity",
    "preparation_ref": "mitbih_mlii_identity_v1/1.0.0/sha256:46785b2f414c9c9403fd3bddf559a496b80d4aeeb5ad1e3e61957780232cda5e",
    "configuration": {
      "path": "ml/configs/rhythm_v1/preparacion_perfiles_v1.json",
      "sha256": "232c386e3f9a89d58c975d44553449789ee1e60183bf2ccc9edbbcf6e9da62e3"
    },
    "technical_eligibility_policy": {
      "path": "ml/configs/rhythm_v1/construccion_desarrollo_v1.json",
      "sha256": "82eecfd19256a128d0e9a5b25fb2a86c2dfa9aa4fb66f489073f1500ea2e72a2"
    },
    "g1_g2_features": "NOT_APPLICABLE_TO_FCN",
    "representation": "train_global_zscore_v1",
    "normalizer": {
      "path": "ml/models/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/transform.json",
      "sha256": "57fb8b4f120fe290ddb1f3198dd875ed2960c7d9862780c2d8cb2c2b710fb4d4",
      "parameters": {
        "ddof": 0,
        "dtype_accumulation": "float64",
        "dtype_output": "float32",
        "epsilon": 1e-08,
        "method": "train_global_zscore_v1",
        "mu": -0.40324062358276647,
        "n": 14994000,
        "sigma": 0.4438291238219716,
        "window_count": 4165,
        "window_samples": 3600
      }
    },
    "normalizer_scope": "ORIGINAL_TRAIN_ONLY_4165_WINDOWS_NO_REFIT"
  },
  "architecture": {
    "activation": "ReLU",
    "batchnorm": {
      "affine": true,
      "eps": 1e-05,
      "momentum": 0.1,
      "track_running_stats": true
    },
    "bias": true,
    "channels": [
      128,
      256,
      128
    ],
    "dilation": 1,
    "expected_parameters": 264962,
    "groups": 1,
    "head_logits": 2,
    "initialization": "Glorot_uniform_Conv_Linear_zero_bias_BN_gamma1_beta0_mean0_var1",
    "kernels": [
      8,
      5,
      3
    ],
    "padding": [
      [
        3,
        4
      ],
      [
        2,
        2
      ],
      [
        1,
        1
      ]
    ],
    "pooling": "global_temporal_average",
    "receptive_field_interior_offsets": [
      -6,
      7
    ],
    "receptive_field_samples": 14,
    "stride": 1
  },
  "recipe": {
    "source_config": {
      "path": "ml/configs/rhythm_v1/fcn_inicial_v1.json",
      "sha256": "e52b2db1ac22d59203ba50a2ea3da7287870d2f0a80c668a4c2550dc0325d241"
    },
    "executed_config": {
      "path": "ml/models/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/executed_config.json",
      "sha256": "860668abf62374acaf857366ee8658decdb2193c390f9841cdb7e61a0de91ef2"
    },
    "optimizer": {
      "amsgrad": false,
      "betas": [
        0.9,
        0.999
      ],
      "capturable": false,
      "decoupled_weight_decay": false,
      "differentiable": false,
      "eps": 1e-08,
      "foreach": false,
      "fused": false,
      "lr": 0.001,
      "maximize": false,
      "name": "Adam",
      "weight_decay": 0
    },
    "loss": {
      "label_smoothing": 0,
      "name": "weighted_cross_entropy",
      "oversampling": false,
      "reduction": "sum(weight_y*CE)/sum(weight_y)",
      "weights": "n_train/(2*n_class_train)"
    },
    "balance_scope": "ORIGINAL_EFFECTIVE_TRAIN_ONLY",
    "train_class_support": {
      "N": 3883,
      "AFIB": 282
    },
    "batch": 16,
    "seed": 42,
    "precision": "float32",
    "max_epochs": 60,
    "patience": 8,
    "executed_epochs": 22,
    "checkpoint_epoch": 14,
    "checkpoint_selection": "FIRST_STRICT_MAXIMUM_OPERATIONAL_MACRO_F1_VALIDATION",
    "batchnorm_scope": "ORIGINAL_TRAIN_ONLY",
    "decision": "argmax_logits_tie_N",
    "score": "softmax_AFIB_uncalibrated",
    "scheduler": false,
    "clipping": false,
    "ensemble": false
  },
  "artifact": {
    "selected_checkpoint": {
      "path": "ml/models/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/checkpoint.pt",
      "sha256": "ec14c35675bf5ebd5200d21bdc93820a1e3b1f28b2a557a86f867bdd431cfff5"
    },
    "inseparable_selection": "checkpoint.pt + transform.json + executed_config.json",
    "original_result": {
      "path": "ml/reports/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/result.json",
      "sha256": "30a7eee8092804243df5b4fab1c67fb4c6facb3d4fef3cd4fb5f0fec32fb3dd2"
    },
    "historical_reload_state": "PASS",
    "current_verification": "BYTES_AND_HASHES_ONLY_NO_NEW_RELOAD_OR_INFERENCE",
    "original_five_file_cost_inventory": [
      {
        "path": "ml/models/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/checkpoint.pt",
        "sha256": "ec14c35675bf5ebd5200d21bdc93820a1e3b1f28b2a557a86f867bdd431cfff5",
        "role": "model",
        "size_bytes": 1071262
      },
      {
        "path": "ml/models/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/transform.json",
        "sha256": "57fb8b4f120fe290ddb1f3198dd875ed2960c7d9862780c2d8cb2c2b710fb4d4",
        "role": "recipe",
        "size_bytes": 266
      },
      {
        "path": "ml/models/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/executed_config.json",
        "sha256": "860668abf62374acaf857366ee8658decdb2193c390f9841cdb7e61a0de91ef2",
        "role": "recipe",
        "size_bytes": 5787
      },
      {
        "path": "ml/configs/rhythm_v1/fcn_inicial_v1.json",
        "sha256": "e52b2db1ac22d59203ba50a2ea3da7287870d2f0a80c668a4c2550dc0325d241",
        "role": "recipe",
        "size_bytes": 5250
      },
      {
        "path": "ml/src/rhythm/fcn_model.py",
        "sha256": "42c0079b50f8df9c5b168aebee223f7131dd7049435c4c05ac69cf95a41cdb8a",
        "role": "implementation",
        "size_bytes": 12196
      }
    ]
  },
  "selection_and_results": {
    "history": "Technical eligibility first; historical seed42 promotion to scenario A; final stochastic evidence aggregated across seeds",
    "tie_rule": [
      "macro_F1_at_least_maximum_minus_0.005",
      "BA_at_least_maximum_of_surviving_subset_minus_0.005",
      "lowest_comparable_integral_median_latency",
      "lowest_serialized_size",
      "lexicographic_configuration_ID"
    ],
    "selected_checkpoint_validation": {
      "confusion_matrix": [
        [
          937,
          82,
          0
        ],
        [
          69,
          66,
          0
        ]
      ],
      "macro_f1": 0.6959315970858962,
      "balanced_accuracy": 0.7042089194199106,
      "recall_AFIB": 0.4888888888888889,
      "specificity_AFIB": 0.9195289499509323,
      "coverage": 1.0
    },
    "seed_stability": {
      "seeds": [
        42,
        43,
        44
      ],
      "evidence": {
        "path": "ml/reports/rhythm_v1/issue139_campaign_v1/analysis_seed42_43_44_and_epoch_proposal_20261024.json",
        "sha256": "8ee5d9d9bc5ed3cc9c00ff0a70cbf6ec50f2a8c8239e2dbbd2c1571aa0accaf8"
      },
      "report_section": "16",
      "no_best_seed_selection": true
    },
    "subject_controls": {
      "count": 5,
      "seed": 42,
      "fixed_epochs": 14,
      "epoch_rule": "median_best_epoch_42_43_44",
      "epoch_budget_canonical_sha256": "1a3daee79d59fd5a256d5a787ea8a7640f6c29c9b185295fe37dbf3788f21ba3",
      "evidence": {
        "path": "ml/reports/rhythm_v1/issue139_campaign_v1/analysis_phase_c_controls_and_seeds_20261024.json",
        "sha256": "0549b35cf4ed96682866a55a4a5874c899afd125e8f41e3fb9bcf6ef86f99541"
      },
      "report_section": "17",
      "pooled_metrics_are_five_distinct_models_not_selected_checkpoint": true
    }
  },
  "costs": {
    "source": {
      "path": "ml/reports/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/costs.json",
      "sha256": "316c9849aad2f0f75d9b8a82197a587374124041e117eb8d8967e65637348240"
    },
    "status": "MEASURED_HISTORICAL",
    "fit_wall_seconds": 235.03662642801646,
    "fit_includes_initial_loading_io": true,
    "resident_median_seconds": 0.001066891010850668,
    "resident_p95_seconds": 0.0011251645802985877,
    "batch": 1,
    "warmups": 10,
    "cost_ids": 100,
    "cost_ids_sha256": "d74e71e847a920c00fda7e9d1b6985829d465414474dcf871721865aa422da3a",
    "resident_boundary": "validation + original_transform + transfers + predictor + return/synchronization; excludes acquisition and initial disk/model loading",
    "application_e2e_status": "NOT_MEASURED",
    "resources": {
      "cuda_peak_allocated_bytes": {
        "source": "maximum_of_fit_and_finalize_process_peaks",
        "status": "MEASURED",
        "unit": "bytes",
        "value": 455033856
      },
      "cuda_peak_reserved_bytes": {
        "source": "maximum_of_fit_and_finalize_process_peaks",
        "status": "MEASURED",
        "unit": "bytes",
        "value": 538968064
      },
      "deployment_artifacts_size_bytes": {
        "source": "explicit_FCN_artifact_inventory",
        "status": "MEASURED",
        "unit": "bytes",
        "value": 1094761
      },
      "model_only_size_bytes": {
        "source": "explicit_FCN_artifact_inventory",
        "status": "MEASURED",
        "unit": "bytes",
        "value": 1071262
      },
      "process_peak_RSS_bytes": {
        "source": "maximum_of_fit_and_finalize_process_peaks",
        "status": "MEASURED",
        "unit": "bytes",
        "value": 1606557696
      }
    },
    "not_causal_speedup_across_runs": true
  },
  "code_and_environment": {
    "historical_123_runtime": {
      "files": {
        "ml/configs/rhythm_v1/fcn_inicial_v1.json": "e52b2db1ac22d59203ba50a2ea3da7287870d2f0a80c668a4c2550dc0325d241",
        "ml/src/rhythm/fcn_costs.py": "a1128f54a1444a6dec145d1ee68109cfcb3a62941ea7aab14c063fee894bb347",
        "ml/src/rhythm/fcn_data.py": "8ff377e978e0a32149504a9e0ba6b4173336cb472b41aa07ccd9f9d5fee1f1f4",
        "ml/src/rhythm/fcn_experiment.py": "cf7e0f59a693426fc1d0e5982a7643d9e7135cbb1e2382878e08fbd93d32f47e",
        "ml/src/rhythm/fcn_model.py": "42c0079b50f8df9c5b168aebee223f7131dd7049435c4c05ac69cf95a41cdb8a"
      },
      "sha256": "2a79c58d66af0b3f0f8cd1f71b112a24ad7434e67cd4ce57b19ce0d99c69a051"
    },
    "historical_123_base_commit": "af78924946c48c2a11f246f63217e27bd440290a",
    "base_commit_scope": "PREVIOUS_BASE_NOT_COMPLETE_NEW_ENGINEERING_SNAPSHOT_USE_EFFECTIVE_SOURCE_HASHES",
    "historical_preregistration": {
      "path": "ml/reports/rhythm_v1/issue123_fcn_v1/preregistration.json",
      "sha256": "91010687555c94ed17e9933f417d3f10473a6a8ea6b85c85ea6fce92edb737af"
    },
    "fit_preregistration": {
      "path": "ml/reports/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/preregistration.json",
      "sha256": "2e6bfc9cf59ff905fc847bdeba1575a28e9f759a36f6b9f1b6404bd2c3957994"
    },
    "historical_environment": {
      "python_version": "3.12.3",
      "libraries": {
        "numpy": "2.4.4",
        "psutil": "7.2.2",
        "torch": "2.10.0+cu128"
      },
      "cpu_model": "AMD Ryzen 7 5800H with Radeon Graphics",
      "gpu_model": "NVIDIA GeForce RTX 3060 Laptop GPU",
      "cuda_runtime_version": "12.8",
      "seed": 42,
      "threads": 4,
      "training_batch_size": 16,
      "determinism": {
        "algorithms": true,
        "cross_platform_bitwise_guarantee": false,
        "cublas_workspace_config": ":4096:8",
        "cudnn_benchmark": false,
        "cudnn_deterministic": true,
        "tf32": false
      }
    },
    "historical_nvidia_driver": "595.91.07",
    "stability_139_scientific_commit": "e38cd01f49c28d64a34f4316d79d09a7cba801de",
    "stability_139_runtime_sha256": "8c0ea354d6f351100d6b14bb6a7f2ea1a428ebd0a7a9f0a26f5bd02d6b54cdc3",
    "stability_139_nvidia_driver": "595.99.02",
    "future_documentary_freeze_commit": null
  },
  "ledger": {
    "reference": {
      "path": "ml/reports/rhythm_v1/sprint09/attempts.json",
      "sha256": "567184660bd6aefe02699ab07ab116a2ddc301a7c3428e93a0978fd697d592ae"
    },
    "events": 66,
    "active_attempts": 0,
    "fits": "17/36",
    "seed_repetitions": "2/4",
    "subject_controls": "5/10",
    "scenario_a_consumed": "2/2_repetitions_and_5/5_controls",
    "new_consumption_this_documentary_update": 0
  },
  "refit": {
    "decision": "NO_REFIT_THIS_VERSION",
    "performed": false,
    "authorized": false,
    "future_change_requires": "Explicit scope review and separate permissions before any execution; no test-based retrospective choice"
  },
  "integration": {
    "artifact_selection": "DECIDED_BY_AUTHOR",
    "modelmanifest_formal_temporal_reference": "IDENTIFIED_NEW_DOCUMENTARY_SPECIFICATION_PENDING_AUTHOR_REVIEW",
    "windowpolicy_and_service_equivalence": "NOT_VALIDATED_FUTURE_141_142",
    "inference_authorized_by_this_record": false
  },
  "limitations": [
    "Development validation used for checkpoint selection, not independent test",
    "Seed aggregation is descriptive, not best-seed or ensemble selection",
    "Subject controls are post-selection with overlapping training and sparse AFIB support",
    "217 has 9 AFIB windows and 222 has 2; zero detections preserved",
    "Subject-control pooled predictions are not predictions of the selected checkpoint",
    "No clinical efficacy or own A0/ADC domain compatibility established",
    "RF-G1G2 contribution unanswered; academic review applicability unresolved",
    "Historical costs are resident boundaries, not application E2E or causal speedups"
  ],
  "test_access_authorized": false,
  "new_go_created": false,
  "human_hours": "NO_REPORTADAS",
  "dod_state": "PARTIAL",
  "dod_acceptance": "PENDING_AUTHOR_ACCEPTANCE",
  "pending_before_complete_manifest_acceptance": [
    "Review and accept the concrete new temporal specification together with the manifest; no historical approval implied",
    "Clarify conditional academic scope review applicability and obtain tutor review if required",
    "Review limitations and approve the complete concrete manifest explicitly with identified author",
    "Accept integral DoD separately before any administrative closure"
  ]
}
```

### 22.1 Política temporal identificada: nueva especificación y aceptación pendiente

La búsqueda documental en contratos, configuraciones y componentes pertinentes
no localiza una política formal reutilizable con ID/revisión/hash. Las
referencias conceptuales de #94/#95 no constituyen por sí solas ese objeto.
Por autorización expresa de este encargo se crea únicamente la
[especificación documental de política temporal](../architecture/temporal_policy_10s_nonoverlap_v1.md),
con fecha 25/10/2026, sin alterar código o configuraciones científicas.

| Identidad | Valor verificado |
|---|---|
| ID nuevo | rhythm_nonoverlap_10s |
| Revisión nueva | 1.0.0 |
| SHA-256 canónico del objeto | `00180f34060389cfcbe3243b803bf1de63f49a80626803687960c61deaf4d731` |
| SHA-256 de los bytes del Markdown | `bc201207cdeb38db8d7b6edd03cda34a34a475f097d8a0cb689871132ae9bd5c` |
| Estado de aceptación | SPECIFIED_PENDING_AUTHOR_REVIEW; no consta aprobación normativa de esta nueva identidad |

La semántica científica no cambia: duración/stride/desplazamiento de primera
decisión de 10 s, rejilla de origen 0 por registro, 3.600 muestras a 360 Hz,
intervalos [t−10,t), sin concatenar registros/relojes, incluidos 201/202.
[#95, §4](issue_95_candidatos_entorno_ritmos.md) y
[#94, §§9–10](../architecture/issue_94_contrato_senal_procesamiento_inferencia.md)
exigen identificar esa política en el manifiesto. El objeto común contiene
solo ID/revisión y las tres magnitudes temporales exactas; reloj, época,
purpose, calidad, anclaje concreto y contexto/warm-up pertenecen a WindowPolicy.
reference_uniform_v1 de continuidad no se usa como sustituto.

**Identificación documental resuelta; aceptación normativa no presumida.**
Se presenta una identidad nueva y auténtica para la semántica ya fijada, no
un hash supuestamente histórico ni una nueva receta experimental. La política
puede revisarse/aceptarse con el manifiesto concreto; no se inventa otra
aprobación humana independiente como requisito adicional. Mientras no conste
esa aceptación se mantiene su estado de propuesta y approved=false en el
manifiesto, sin declarar satisfecho el freeze completo.

#141 materializará WindowPolicy por fuente/reloj/época y #142 comprobará
compatibilidad/equivalencia offline/servicio/Replay, conforme a #94,
[#107](../architecture/issue_107_replay_fc_localizacion_temporal.md) y
[#125, frontera del consumidor](issue_125_replay_mitbih_anotaciones.md).
No se exige terminar toda esa implementación antes de identificar la política,
ni se declara validada. El nuevo Markdown no forma parte del runtime congelado
con el que se ejecutó #139 ni modifica el del representante #123.

Los hashes de objeto y de documento se calculan externamente y distinguen
contenido canónico y bytes. No son firmas, autorización de test o GO, ni se
inserta un hash del informe dentro del propio manifiesto. El commit documental
se identifica fuera del contenido versionado, separado del HEAD científico.

## 23. Matriz final de requisitos originales y estado real

Contraste individual de las obligaciones originales aportadas por el autor
(§15.1 y encargo de cierre §25), los extractos previos y gates conservados.
Es una matriz operativa, no una numeración literal de la issue ni un reemplazo
de su alcance. NOT_VERIFIED_REMOTE se conserva como límite de procedencia;
no se inventa una lectura remota ni un gate que exija acceso al conector.

| REQUISITO | EVIDENCIA | ESTADO | BLOQUEO SI EXISTE |
|---|---|---|---|
| Seleccionar por desarrollo artefacto de aplicación y hasta dos finalistas | FCN única promovida en §14; representante histórico seed42 y no-refit elegidos en §§21/24 | SATISFECHO como selección documentada | Ninguno para la elección; no equivale a integración |
| Comparación y elegibilidad trazables | §18, campañas completas y parciales con procedencia; regla #95 preservada | SATISFECHO documental | No convertir BiLSTM FAILED o Andreotti INTERRUPTED en COMPLETED |
| Estabilidad, sensibilidad por sujetos y cobertura | Tres seeds §§16; cinco controles §17, 5.319 ventanas/35 grupos, NA y errores preservados | SATISFECHO como evidencia descriptiva | No demuestra robustez satisfactoria, test independiente o eficacia clínica |
| Dos repeticiones y cinco controles del escenario A | Siete fits COMPLETED, 14 épocas fijas aprobadas para controles | SATISFECHO | No hay otros cinco controles pendientes ni permiso de usar saldo global |
| Coste defendible y fronteras compatibles | §19, recarga/costes persistidos; distinción hardware/driver/I/O/residente/model-only | SATISFECHO en fronteras declaradas | No inventar comparaciones de latencia ni speedups causales |
| Modelo web elegido sin test y decisiones de refit fijadas | issue123_fcn_screening_01, checkpoint14+transform/config originales; NO_REFIT_THIS_VERSION | SATISFECHO como elección limitada | Ningún test o despliegue autorizado; evaluación final requiere permiso propio |
| Artefactos recuperables, datos/receta/código/entorno identificados | §§15/21/22; hashes e inventario, normalizador train-only, runtime#123 separado#139 | SATISFECHO por bytes/evidencias | No se realizó una nueva recarga/inferencia en esta revisión |
| Política temporal formal para manifiesto | Documento nuevo ID/revisión/hash reales de §22.1, derivado de semántica ya fijada | IDENTIFICADA; SPECIFIED_PENDING_AUTHOR_REVIEW | Aceptación de esa versión con el manifiesto, sin aprobación histórica inventada |
| Resolver expresamente alcance de #122 antes del freeze | Diferimiento del autor, pregunta sin responder y destino backlog documentados | SATISFECHO como decisión del autor | #122 permanece pendiente/bloqueada y RF-G1G2 NOT_PERFORMED |
| Revisión académica cuando el alcance afecte objetivo/compromiso | Propuesta formal, tutoría, #105/#135 contrastados en §25.2 | APPLICABILITY_NOT_VERIFIED | Falta aclarar si procede y, en tal caso, obtener revisión de Roberto |
| Informe de selección y resultados agrupados | §§16–19, agregados privados autenticados sin seleccionar mejor seed/fold | SATISFECHO | No atribuir predicciones de cinco modelos al checkpoint elegido |
| Freeze revisado y manifiesto aprobado e identificado por el autor | Borrador concreto §22 completado e identificado; no hay aprobación posterior | PENDIENTE; approved=false | Revisión/aceptación expresa del autor; este encargo no la concede |
| Contrastar obligaciones y distinguir ingeniería, ejecución y validación | Matriz actual; 215 pruebas históricas separadas de siete fits y de esta revisión | SATISFECHO en el informe | No se repiten pruebas ni se presenta integración como validada |
| Revisar/aceptar DoD antes de Done y registrar faltantes | DoD integral PARTIAL, freeze_state FREEZE_BLOCKED | PENDIENTE | Aceptación final del autor tras resolver los pendientes aplicables |
| Fuentes, versiones, pruebas efectivas, límites; sin datos privados pesados publicados | Informe y único documento temporal; fuentes/hashes y contexto identificados, sin IDs/predicciones individuales | SATISFECHO en la entrega documental | Publicación no autorizada ni realizada |
| Gates #92/#95/#105/#120: integridad, presupuesto, test y límites | 66 eventos/cero activos, 17/36 fits; fuentes congeladas intactas; sin nueva ejecución | SATISFECHO para esta revisión | Saldos no fungibles y sin GO adicional; test sigue excluido |

**Dictamen final documental: PARTIAL-BLOCKED.** El componente técnico de
identificación temporal está preparado, pero su aceptación con el manifiesto
no consta y persiste APPLICABILITY_NOT_VERIFIED sobre el compromiso académico.
Por ello no se usa READY_FOR_AUTHOR_FREEZE_REVIEW como si solo faltara la
aceptación humana final sin ningún otro punto de alcance pendiente. No se
declara DONE, freeze, DoD integral aceptada ni cierre administrativo.

Las decisiones del autor no se vuelven a solicitar: diferimiento de #122,
representante FCN42 y no-refit ya constan. La consulta académica aclarará
exclusivamente la condición pendiente, sin autorizar ciencia. La integración
#141/#142 continúa como trabajo posterior separado, sin convertir toda la web
en requisito nuevo de este cierre científico. Horas reales NO_REPORTADAS;
57+3 previstas y corte del 25/10 conservados, sin reasignaciones automáticas.

## 24. Decisiones expresas del autor — 25/10/2026

Fuente: encargo «Issue #139 · Decisiones de alcance, artefacto experimental y
preparación del manifiesto» recibido del autor, conservado en su adjunto
`a5b073a4-2a4a-45ab-8cc6-2ae906d422ea/Texto pegado.txt`, SHA-256
`a44f8a4e5c3c450af4fbb1f2ea62f665500a84cdbd63875acf9e0ce70df2abd9`.
Contiene también las transcripciones originales de gates y DoD citadas en
§15.1; no es una consulta directa de GitHub ni una aceptación del tutor.

| Decisión limitada | Alcance registrado | Lo que no acredita |
|---|---|---|
| Diferir RF-G1G2 en esta versión | Pregunta G1 frente a G2 sin responder por calidad QRS FAIL; G1 suspendido; #122 pendiente/bloqueada en backlog de investigación, identidad/DoD intactas, sin fecha ni traslado automático a S11 | Comparación ejecutada, superioridad G2, inutilidad RR/XQRS, revisión académica dispensada o aprobada |
| Elegir representante histórico | issue123_fcn_screening_01, seed42, checkpoint14 + normalizador + configuración originales; hashes verificados por bytes | Mejor seed seleccionada, métrica concatenada atribuida a un checkpoint, nueva recarga, inferencia o integración validada |
| No realizar refit | NO_REFIT_THIS_VERSION; población y parámetros originales conservados | GO de otra campaña, cambio silencioso de receta o selección posterior usando test |

Son decisiones de alcance y selección del autor, **no aceptación final de
manifiesto/DoD, GO, consentimiento de Roberto ni declaración de freeze**.
Los estados de propuesta de §§1–14 y las referencias a decisiones aún ausentes
en los antecedentes de §§16–19 describen el estado anterior del 24/10 y se
conservan literalmente. También quedan intactos los agregados privados y sus
flags históricos de no-selección/no-freeze: esta decisión nueva no reescribe
su contenido ni sus hashes.

**Seguimiento posterior, sin editar otras fuentes ahora.** #135 §11 y el
seguimiento de #145 deberán recoger prospectivamente estas decisiones para
que sus pendientes históricos no se interpreten como estado actual. Se
mantienen las fechas reales de sus checkpoints y la deuda científica explícita;
no se declara realizado uno nuevo. Si la aclaración académica determina que
el diferimiento afecta al compromiso acordado, se requerirá la revisión prevista
y, si procede, su adenda de alcance, sin cambiar aquí objetivos de #105 o la
memoria. No se edita otra issue o documento ni se registra una aprobación ajena.

Esta intervención conserva HEAD científico
`e38cd01f49c28d64a34f4316d79d09a7cba801de`, ledger, recetas, identidades,
artefactos y presupuesto. El único cambio versionable es este informe, añadido
al diff previo de Fase C sin revertirlo. No se crea agregado privado nuevo,
autorización, reserva, staging, commit, push, PR, merge o cambio de GitHub.

## 25. Revisión final, política formal y entrega local condicionada — 25/10/2026

### 25.1 Fuente y alcance autorizado

Fuente: encargo del autor «Issue #139 · Cierre científico, manifiesto de freeze,
commit local y preparación de PR», adjunto
`47d47e75-dba2-473c-8f17-8ef9a07e8626/Texto pegado.txt`, SHA-256
`03fa90deaf51ace7774c9b5b3cd13b716e352377e1c8c0e42a28eee68343c937`. Autoriza esta revisión y la nueva especificación documental
temporal, además de un único commit local si la integridad es satisfactoria,
incluso con DoD parcial fielmente declarada. No aprueba manifiesto, DoD o tutoría.

Punto de partida: rama `feat/issue-139-finalistas-estabilidad-freeze`, HEAD
científico `e38cd01f49c28d64a34f4316d79d09a7cba801de`; informe revisado con
SHA-256 `813f1e40c76b3ea2c79000b33507fb38d64dcf76e3d1f27fc1e821e859bacdbf`,
único cambio conocido sin commit; índice vacío y sin cambios ajenos. Se conserva
todo ese trabajo, sin restauraciones ni descarte de Fase C/decisiones previas.
Las secciones 1–14, 16–19 y la aceptación limitada de §24 se mantienen literalmente;
solo se precisan cabecera, procedencia, pendientes y manifiesto vigentes.

### 25.2 Aplicabilidad de revisión con Roberto

Se localiza la copia del formulario de propuesta del TFG
`25-26_TFG_Jorge_López_Gómez.pdf`, SHA-256
`0f275b2ab7b7132f299b09dd23dd30217ba22e72b8a145c25c283b4af7155bdb`,
en el directorio local Descargas del autor. La copia alternativa tiene los
mismos bytes. Es un formulario cumplimentado; su presencia local no certifica
registro o aceptación institucional. No se añade el PDF ni sus datos personales
a Git. En p.2 sus objetivos específicos abarcan preparación de datasets,
adquisición experimental, diseñar/entrenar/optimizar un modelo ML e integración
web. No exige expresamente G1, RR, XQRS, RF-G1G2 o una arquitectura nueva.

No se concluye por ello que el compromiso posterior de tutoría esté resuelto.
Las [decisiones de tutoría, §A y §E.7](../architecture/decisiones_post_tutoria_2026-10-06.md)
recogen comparar métodos publicados con la aportación propia, identificada por
comparaciones controladas; no exigen superioridad ni arquitectura nueva.
[#105, §7](issue_105_metodos_publicados_comparacion_propia.md) concreta la
pregunta RR frente a G2 y contempla suspender G1 y continuar sin RR si falla
el gate. Esa vía científica no demuestra por sí misma el cierre del compromiso
académico de comparación con la aportación propia.

[#135, §5](../sprint/issue_135_alcance_recursos_sprint10.md), líneas 106/111,
exige revisión con Roberto **cuando afecte al objetivo o compromiso de tutoría**,
no una aprobación incondicional para cualquier freeze. No se localiza una
revisión que determine si el estudio negativo y el diferimiento aceptado bastan
para ese compromiso concreto. Dictamen **APPLICABILITY_NOT_VERIFIED**, sin
inferir consentimiento por silencio ni sustituir silenciosamente la contribución.
No se justifica NOT_REQUIRED_WITH_EVIDENCE y tampoco se afirma como demostrado
REQUIRED_PENDING_TUTOR_REVIEW: la aplicabilidad es precisamente lo pendiente.

Fuentes documentales adicionales identificadas por SHA-256:

| Fuente | SHA-256 |
|---|---|
| #135 | `5d445d6058bc270500e9528bef702b60bdcad5a83d48faa7f2d1be48328aeffe` |
| #105 | `05d2b05e8677e4bbbc9df776b6c62f7613584f3ca6d195063000caa10762ebe0` |
| Decisiones post-tutoría del 06/10 | `50408840561f2fa74b6faa1086a953d4d415bc4a13a1619e9993261e024c3351` |

### 25.3 Verificaciones y versión local

La comprobación focalizada revalida rama/origin, identidades canónicas de
configuración/runtime/plan y receta, integridad del ledger de 66 eventos,
cero activos y presupuesto sin cambios. Las tres piezas elegidas de #123 se
contrastan solo por bytes; sus hashes e inventario permanecen intactos.
También se preservan agregados, autorizaciones y evidencias de #139, sin
repetir auditorías de las siete campañas. Se comprueban JSON documental,
Markdown/enlaces, ausencia de material privado pesado y whitespace. No son
nuevas pruebas ML ni validación operativa del esquema de manifiesto o política.

La política nueva tiene identidad canónica y hash documental distintos, ambos
registrados en §22.1; ninguna referencia es autocircular. Se mantiene
approved=false, DoD PARTIAL y PARTIAL-BLOCKED. No hay nuevas inferencias,
recargas, smokes, fits, benchmarks, CUDA, amplitudes, test, GO o reservas.

El único alcance permitido para el commit local es este informe y
`docs/architecture/temporal_policy_10s_nonoverlap_v1.md`. Su SHA se identifica
externamente tras verificar el commit, sin inventarlo dentro de su propio
contenido y separado del HEAD científico e38cd01. El mensaje de commit y la
PR propuesta expresan preparación de freeze, no aprobación. Ningún commit
local autoriza publicación, integración o cierre; la PR solo se redacta,
con Refs #139, sin Closes/Fixes, mientras la DoD siga parcial.
