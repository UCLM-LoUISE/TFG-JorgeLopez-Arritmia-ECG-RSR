# Issue #135 — Alcance, recursos y continuidad de #122

## 1. Identificación y alcance

- **Issue:** [#135](https://github.com/UCLM-LoUISE/TFG-JorgeLopez-Arritmia-ECG-RSR/issues/135), «Fijar alcance, recursos y continuidad de #122»; código local S10-01.
- **Sprint:** Sprint 10 - Cribado de modelos de ritmos e integración de la plataforma web; 20–25/10/2026.
- **Fecha del acta inicial:** 20/10/2026. Checkpoint pendiente: 22/10; corte: 25/10.
- **Rama:** `docs/issue-135-alcance-recursos-s10`.
- **Base:** `develop`, `9a8dc4646655e9eefe7c215631d40c9571a14bb6` (cierre técnico de S09, #128).
- **Entrega:** `READY_FOR_REVIEW` del acta inicial; **DoD completa de #135: PARTIAL**, pendiente de revisión del autor y del checkpoint del 22. No se cierra la issue.

Autorizado: rama local, consulta focalizada de fuentes, diagnóstico ligero de recursos, lectura del ledger y esta acta. Sin stage, commit, operaciones remotas, autorización científica, reservas, smokes, fits, QRS o nuevas predicciones. No se leen señales, anotaciones, arrays, modelos ni test. No se replanifica el sprint ni se modifican protocolos, entornos, memoria o resultados.

## 2. Evidencias de partida

### Autoridad y procedencia

1. El encargo del autor del 20/10 confirma milestone e issues **ya publicados** y el mapa real #135–#145. #135 consta comunicada como Open/In progress, P0, S, Task, Project Arritmia-ECG. Son estados **COMUNICADOS_POR_EL_AUTOR**, no certificados mediante API en esta intervención; no se realizan consultas remotas.
2. La planificación local vigente (`15_INDICE_Y_PLAN_60H.md`, decisión administrativa del 20/10, y adenda de `sprint10_propuesta_auditada_2026-10-20.md`) conserva 57+3 horas y once issues. Sus rótulos preparatorios `NO_PUBLICADO/PENDIENTE_ID_REAL` están superados por la publicación comunicada. No se duplican issues ni se retocan esos documentos en #135.
3. El [cierre S09](cierreSprint09.md), §§1–4 y 8–10, documenta el punto de partida y `S10_REPLAN_REQUIRED`. Su falta de capacidad futura confirmada era válida en ese checkpoint; las 60 horas aprobadas después actualizan la disponibilidad humana, sin demostrar cabida de todos los entrenamientos o todas las DoD. No se borra el diagnóstico histórico ni se declara un freeze.
4. Autoridades científicas: [protocolo #92](../ml/issue_92_protocolo_ritmos_ecg.md), [candidatos y presupuesto #95](../ml/issue_95_candidatos_entorno_ritmos.md), [comparación propia #105](../ml/issue_105_metodos_publicados_comparacion_propia.md), [contrato #120](../ml/issue_120_preregistro_evaluacion_reproducible.md), [dictamen #121](../ml/issue_121_xqrs_viabilidad_rr.md) y [smoke TST #126](../ml/issue_126_tst_zerveas_topologia_recursos.md). Se consultan los estados finales de cada informe, no sus checkpoints preliminares como si fueran actuales.

Prioridades conservadas: cuatro cribados (BiLSTM, TCN, TST y Andreotti), plataforma web y C5/C6 paralelos sin issues propias. Sprint 11 mantiene integración, validación y demostración, junto con C7/C8; no absorbe automáticamente toda deuda.

### Resultados históricos y presupuesto observado

S09 conserva FCN y SVM/LightGBM ejecutados; Dummy y RF-G2 son referencias históricas reutilizables sin repetir sus modelos. Los resultados son de desarrollo: la FCN detectó 66/135 AFIB, todas de 203, y 0/9 en 217; 81/82 falsos positivos procedieron de 108. Validation participó en selección. No hay generalización clínica ni transferencia a A0/ADC demostradas ([FCN §6](../ml/issue_123_fcn_inicial_ritmos.md), [#127 §16](../ml/issue_127_svm_rbf_lightgbm_g2.md)). No se recalculan métricas en #135.

El ledger `ml/reports/rhythm_v1/sprint09/attempts.json` se comprobó **en lectura** mediante `AttemptLedger.read()` y `budget()` de [#120](../../ml/src/rhythm/attempt_ledger.py): schema, cadena, transiciones, cupos y snapshot histórico incorporado válidos; **24 eventos, ocho intentos, todos COMPLETED**. SHA-256 observado:

`75ea7ccee26ce99b4752e3b419750892096844f41a7bc5537993834e26f41df3`

Coincide con cierre S09 §4. No se reabren los ledgers fuente #103/#109 ni los artefactos científicos: el alcance es el ledger actual y su snapshot, anclados al hash documental del cierre. COMPLETED es estado operativo; no convierte el resultado de calidad QRS en PASS. El contador de la API `new_reserved_attempts=8` representa reservas históricas S09; **reservas añadidas por #135: cero**.

| Categoría | Consumido / máximo observado | Interpretación |
|---|---:|---|
| Fits pre-freeze, agregado | 6/36 | No sumar de nuevo sus categorías |
| Duración/preparación/stride | 2/6 | RF históricos; no reabre duración, receta o stride |
| Cribados | 4/9 | Dummy, FCN, SVM y LightGBM |
| Refinamientos | 0/6 | Hasta tres familias y dos variantes por familia |
| Seeds adicionales de finalistas | 0/4 | 43/44 cuando procedan; no seleccionar la mejor seed |
| Controles por sujetos | 0/10 | Cinco por finalista, con reglas de #92/#95 |
| RR ideal descriptivo | 0/1 | Condicionado; fuera del ranking desplegable |
| Smokes | 4/11 | FCN, TST, SVM y LightGBM |
| Retries técnicos | 0/2 | Subcupo de once smokes; no dos intentos extra |
| Configuraciones QRS | 1/2 | La segunda no queda autorizada |
| Refits post-freeze | 0/2 | Fuera de los 36; requieren freeze y GO posterior |

**Hipótesis, no consumo ni permiso:** cuatro cribados base llevarían a 10/36 fits y 8/9 cribados. Con tres smokes nuevos (BiLSTM, TCN, Andreotti), sin otro inicial TST, serían 7/11 smokes. Seeds, controles o refinamientos se contabilizarían aparte en sus categorías; un fallo tras reserva también consume.

## 3. Inventario de recursos y preflight

Sondeo ligero del 20/10, anterior a redactar esta acta. Son observaciones puntuales, no recursos reservados para campañas futuras.

| Recurso | Evidencia y estado |
|---|---|
| CPU | `lscpu`: AMD Ryzen 7 5800H, 8 núcleos / 16 CPU lógicas; **VERIFICADO** |
| RAM | `/proc/meminfo`: 16.066.904.064 B totales; MemAvailable 5.719.432 KiB = **5,454 GiB** en ese sondeo; mínimo 4 GiB cumplido entonces. Swap: 0 |
| Kernel | `uname -r`: `7.0.0-38-generic`; **VERIFICADO**. Linux Mint es contexto declarado, no una identificación nueva de distribución |
| GPU/driver | Consulta NVIDIA fuera del sandbox: RTX 3060 Laptop GPU, driver **595.99.02**, total 6.144 MiB, usados 15 MiB, libres **5.792 MiB**; **VERIFICADO** |
| Python | `./.venv-ritmos/bin/python -B`: **3.12.3**; entorno de la raíz confirmado |
| PyTorch instalado | `importlib.metadata.version('torch')`: **2.10.0+cu128**, sin importar torch ni inicializar CUDA |
| PyTorch/CUDA funcional | **VERIFICADO SEGÚN SALIDA APORTADA POR EL AUTOR** el 20/10: CUDA disponible, misma GPU y operación mínima 14,0 en `cuda:0`; no repetida aquí |
| Fit completo por arquitectura | **NO_VERIFICADO**: batch viable, VRAM máxima, duración, convergencia y disponibilidad futura |

**Procedencia de la VRAM:** los valores 6.144 MiB totales, 15 MiB usados y 5.792 MiB libres proceden juntos de una única consulta realizada fuera del sandbox durante #135 el 20/10/2026: `nvidia-smi --query-gpu=name,driver_version,memory.total,memory.used,memory.free --format=csv,noheader`. Su salida no incluía hora exacta. Es distinta de la salida aportada por el autor a las 12:29:40 del mismo día, que mostraba total y uso, pero no memoria libre. En los valores reportados, `6144 − 15 − 5792 = 337 MiB`; la consulta no incluía un desglose de esa diferencia ni el campo de memoria reservada, por lo que no se le atribuye una causa. Se conserva la memoria libre reportada, sin sustituirla por `total − usada`. Esta revisión documental no repite el sondeo ni actualiza aquella disponibilidad puntual.

El problema NVML previo queda como antecedente resuelto tras reinicio según el autor. En esta intervención la consulta NVIDIA dentro del sandbox no pudo comunicarse con el driver; la misma consulta de lectura fuera del sandbox terminó con salida 0. No se presenta aquella restricción como recaída del controlador. No se instalaron ni cambiaron drivers, CUDA o dependencias.

Antes de **cada** reserva futura: RAM disponible ≥4 GiB, GPU utilizable y memoria suficiente bajo la receta aprobada; cuatro hilos CPU; RSS por worker ≤10 GiB y ajuste ≤7.200 s. Una campaña GPU y un escritor de ledger simultáneos como máximo, sin retries automáticos. El smoke histórico TST tuvo su guarda técnica propia de 900 s y 4 GiB CUDA libres; no se modifica retrospectivamente. Los límites son guardas, no estimaciones de consumo o duración. Sin un gate verificable, detener antes de reservar.

## 4. Matriz de los cuatro modelos pendientes

La inspección acotada de fuentes/configuraciones distingue especificación de implementación. Los cuatro fits siguen **NOT_PERFORMED** en las evidencias consultadas; esta acta no los autoriza.

| Familia / issue | Implementación existente | Ingeniería y entrenamiento pendientes | Dependencias y gates | Cupo propuesto, riesgo y próxima decisión |
|---|---|---|---|---|
| BiLSTM / #136 | Especificación en #95; no se localizó modelo ejecutable en las rutas de ritmos inspeccionadas | Fijar arquitectura, representación, balance, optimizador, batch y runner; probar recuperación/costes con fixtures; después primer fit | #92/#95/#120, desarrollo #103 y preparación #104; identidades, recursos y GO individual | Un initial smoke y un cribado. Contexto nuevo por ventana; riesgo de memoria/tiempo no medido. Próximo: ingeniería y preregistro |
| TCN / #136 | Especificación de bloques Conv1D causales dilatados en #95; no implementación localizada en esas rutas | Fijar bloques, dilataciones, campo receptivo, padding/recorte y cabeza; receta/runner/pruebas; después primer fit | Mismos gates; campaña e identidad propias, separadas de BiLSTM | Un initial smoke y un cribado. No atribuir validez clínica al campo receptivo. Próximo: concretar y comprobar arquitectura |
| TST / #137 | Modelo, configuración técnica, supervisor, pruebas y verificador histórico #126; un smoke artificial COMPLETED | Receta supervisada y lector real autorizado, pérdida/balance, optimizador científico, batch, selección, costes y manifiesto; después primer fit | #95/#120/#126 y desarrollo #103/#104; resolver cobertura del smoke previo, identidades/recursos/GO | Un cribado; initial ya consumido. Un batch artificial no demuestra viabilidad del fit. Próximo: resolución documental indicada debajo |
| ResNet Andreotti / #138 | Adaptación y receta especificadas en #105; no implementación ejecutable localizada en esas rutas | Implementación trazable, atribución/licencias, topología/bordes/pooling y normalización, pruebas, runner y preregistro; después primer fit | #105 y gates comunes; equivalencia con la adaptación propia declarada, no reproducción literal de todos los resultados publicados | Un initial smoke y un cribado; cero refinamientos por defecto. Próximo: ingeniería y comprobación de atribución/licencias |

Fuentes: #95 §§3 y 9–10; #105 §§4–7 y reasignación de cupos; #126 §§3, 6.4, 7 y 9. La presencia de un nombre de familia en el ledger no implementa esa red.

Se conservan MLII/mV/360 Hz, ventanas de 10 s/3.600 muestras y población por sujetos de #103; 201/202 comparten grupo y split, con relojes independientes. Train: 4.165 ventanas; validation: 1.154. Anotaciones y metadatos quedan fuera de X; parámetros aprendidos solo del train efectivo. Las seis G2 congeladas no cambian; ninguna de estas campañas habilita G1. No se impone un normalizador común: TST conserva entrada identidad y BatchNorm aprendida en train; Andreotti conserva el z-score por ventana de #105. Redes: máximo 60 épocas, patience 8 y primer máximo de macro-F1 de validation en empate, conforme #95. No se fijan aquí hiperparámetros aún pendientes.

### Resolución contable TST, anterior a cualquier reserva

`issue126_tst_smoke_01` comprobó un minibatch **fabricado** `(1,3600,1)`, 758.274 parámetros, forward, pérdida, backward, una actualización, finitud, serialización y recarga. Su checkpoint es técnico, no inicialización científica. El [JSON de #126](../../ml/configs/rhythm_v1/tst_zerveas_supervised_v1.json), pese a su nombre, declara `s10_fit=NOT_AUTHORIZED_YET` y `science_fit=NOT_PERFORMED`; AdamW es técnico y no fija el fit.

**Regla resuelta:** se conserva ese consumo; no se reabre el intento ni se añade un segundo `initial` gratuito. **Decisión pendiente de #137:** identificar la receta científica separada y justificar qué invariantes quedan cubiertos por el smoke histórico. Si equivalencia y pruebas de ingeniería bastan, solicitar GO específico del cribado sin repetirlo. Si se considera imprescindible otra ejecución real, detener esa ruta hasta documentar causa, clasificación, antecedente, cupo y autorización legítimos según #95/#120. Un cambio de optimizador no inventa por sí solo derecho a un retry. Ninguna alternativa se ejecuta en #135.

## 5. Continuidad de #122

**Pregunta pendiente:** cuánto aporta añadir irregularidad RR automática (G1) a G2 frente a RF-G2, con población y comparación válidas (#105 §7). La comparación RF-G1G2 no se ha ejecutado.

**Bloqueo científico:** #121 terminó con integridad/disponibilidad/soporte aceptados pero **calidad FAIL**, por lo que G1 está suspendido. La corrección de referencias resolvió el decoder sin repetir XQRS; no es un defecto pendiente que habilite recalcular o cambiar el comparador. La adenda v3 aprobada de #121 prevalece sobre descripciones antiguas de #95/#105 en ese punto.

**Resultados válidos:** la campaña y su dictamen negativo frente a criterios prefijados son investigación completada dentro de su alcance. **Conclusiones no justificadas:** superioridad de G2 sobre G1+G2, inutilidad universal de RR/XQRS, equivalencia de RR anotado y automático o rendimiento de un RF-G1G2 inexistente. Tampoco se sustituye G1 por RR ideal, picos anotados, otro detector o fallback oculto.

| Decisión pendiente | Condiciones y responsable |
|---|---|
| Mantener la investigación aplazada | Recomendación actual: conservar #122 Open/blocked/Product Backlog y RF-G1G2 NOT_PERFORMED, sin alterar su DoD. El autor decide el destino administrativo y explicita el efecto sobre la pregunta propia |
| Investigar una segunda configuración XQRS | Solo propuesta futura: justificación, preregistro anterior a medir, cupo restante, población/criterios preservados o revisión explícita del diseño, recursos y GO específico. El saldo QRS 1/2 no autoriza esa campaña ni garantiza habilitar G1 |
| Habilitar posteriormente RF-G1G2 | Requiere gate automático válido, soporte efectivo/máscaras y comparación emparejada conforme #92/#95/#105, receta/identidades y autorización propia. No mover sujetos ni seleccionar ventanas favorables |
| Cambiar pregunta, criterio, detector o contribución | No se decide en #135. Requiere propuesta expresa del autor y revisión académica con Roberto cuando afecte al objetivo o compromiso de tutoría; no se presupone aprobación del tutor |
| Proponer traslado S09 → S10 | Preparado solo como **arrastre condicionado**, conservando identidad, bloqueo, 0 h iniciales y ausencia de permiso experimental. Pendiente de aprobación posterior; no se aplica aquí |

Los estados administrativos anteriores son comunicados por el autor. No se publica comentario ni se cambia etiqueta, milestone o DoD. Antes de cualquier futura actuación remota deben contrastarse el estado real y el permiso específico. Una adaptación científica guiada por el resultado conocido deberá reconocer su carácter exploratorio; no se presentará como réplica independiente.

El bloqueo no impide ingeniería con fixtures ni candidatos sin RR. Para #139, la selección compara configuraciones realmente ejecutadas; la fila RF-G1G2 permanece NOT_PERFORMED, nunca como puntuación cero. El freeze exige dejar explícitos la pregunta no respondida, su destino y las limitaciones. Registrar la deuda o una consulta futura no lo habilita: **antes del freeze, el autor debe aceptar explícitamente la resolución del alcance científico**, con revisión académica cuando proceda. #135 no acredita por sí sola un freeze válido ni elimina esa obligación. Se propone revisar con Roberto el alcance científico si no es viable completar la comparación, sin reemplazarla silenciosamente por otra aportación.

## 6. Dependencias de la plataforma

Autoridades: [contrato #94](../architecture/issue_94_contrato_senal_procesamiento_inferencia.md), [preparación #104](../ml/issue_104_preparacion_perfiles_ecg.md), [diseño #107](../architecture/issue_107_replay_fc_localizacion_temporal.md), [diagnóstico #108](../architecture/issue_108_instrumentacion_diagnostico_adquisicion.md), [adaptador #125](../ml/issue_125_replay_mitbih_anotaciones.md) y [decisiones de tutoría](../architecture/decisiones_post_tutoria_2026-10-06.md).

| Issue / componente | Estado de partida y siguiente dependencia |
|---|---|
| #141 consumidor | Contrato/diseño documentados; falta consumidor analítico operativo independiente del canvas. Debe conservar relojes, orden, huecos y ventanas completas sin depender de zoom, velocidad o descartes visuales. Ingeniería con fixtures independiente de los cuatro fits |
| #142 servicio e inferencia | ML aún no integrado en la web. Contrato, validadores y servicio pueden probarse con fixtures; conectar de verdad modelo/receta requiere artefacto elegido en desarrollo y autorización pertinente. API o mock no acreditan inferencia ni equivalencia científica |
| #142 Replay MIT-BIH | #125 implementó el adaptador y pruebas con fixtures, no el recorrido web integral. Requiere #141, unidades/perfil y alineación temporal; anotaciones separadas de X. La referencia MIT-BIH no se usa para seleccionar entradas favorables |
| #142 Replay de capturas | El Replay CSV visual ya existe. Debe integrarse con el consumidor y estados del servicio; `expected=null` sin ground truth clínico. A0/ADC no se convierte en MLII/mV por cambiar el formato |
| #143 A1/A2 | Filtro OFF=RAW/ON=derivado y estudio de perfil/FC pueden empezar con fixtures y evidencia existente, sin esperar a #142. El toggle no cambia la receta IA. Solo un dictamen suficiente del perfil puede habilitar inferencia propia |
| #143 B | Episodios y comprobación integral dependen del recorrido #142, reglas temporales, criterios y permisos. Zonas, FC máxima/FN y extremos tienen decisiones pendientes; no se presentan como implementados |

No hay dependencia circular: #143 A2 no espera a la inferencia propia que pueda habilitar; #143 B sí necesita integración. El diagnóstico #108 localizó la frontera `publish`, no una causa interna ni una mejora funcional ya validada. #144 conserva el generador técnico de #106 en backlog; no equivale a AFIB etiquetada ni habilita augmentación.

## 7. Capacidad vigente

La distribución aprobada se conserva, sin reinterpretar las 22 horas estimadas anteriores como disponibilidad futura ni atribuir un ahorro no medido a Codex.

| Issue real / responsabilidad | Horas humanas previstas S10 |
|---|---:|
| #135 alcance y checkpoint | 2 |
| #136 BiLSTM + TCN | 8 |
| #137 TST | 5 |
| #138 Andreotti | 7 |
| #139 selección/controles | 7, condicionadas |
| #140 evaluación final | 0; Product Backlog, sin milestone inicial |
| #141 consumidor | 9 |
| #142 inferencia/dos Replay | 10 |
| #143 filtro/perfil/FC por subfases | 3 |
| #144 generador técnico | 0; Product Backlog, sin milestone inicial |
| #145 cierre, código local S10-13 | 2 |
| **Subtotal issues** | **53 = 46 por fases + 7 condicionadas** |
| Contingencia protegida | 4 |
| **Sprint 10** | **57** |
| C5/C6 paralelos, sin issues | 3 = 2 + 1 |
| **Total global, 20–25/10** | **60; máximo 10 h/día** |

#122 conserva 0 h iniciales; su análisis está dentro de #135, no añade otra reserva. Los códigos históricos S10-11/C5 y S10-12/C6 no se publican; el cierre conserva S10-13/#145. **Horas reales: NO_REPORTADAS**. Tiempo máquina separado; el trabajo humano durante una espera GPU no se cuenta dos veces.

Orden científico orientativo aprobado: **#138 → #136 (dos campañas) → #137 → #139**, siempre con GO por intento; #139 necesita resultados y controles, no solo código. En paralelo puede prepararse #141 y la ingeniería independiente de #142/#143 con fixtures. #140 permanece sin ejecutar hasta freeze revisado y permiso posterior; test no se abre para cumplir una fecha.

**Checkpoint 22/10, aún futuro:** registrar por rama evidencia, ingeniería realmente terminada, campañas/consumo si posteriormente se autorizan, recursos y esfuerzo restante; emitir GO/ADAPT/STOP razonado. En #135 solo se prepara ese seguimiento, no se inventa su resultado. **Corte 25/10:** #145 registra lo alcanzado, deudas, freeze o bloqueo y capacidad pendiente de S11. No se amplían fechas ni se trasladan obligaciones automáticamente. Las 3 h de #143 no garantizan filtro/estudio completo, las 0 h de #144 no financian su implementación y las 3 h académicas no equivalen a C5/C6 completos.

## 8. Matriz de riesgos y mitigaciones

| Riesgo y evidencia | Severidad razonada | Mitigación permitida / dependencia / decisión |
|---|---|---|
| 6 GiB y smoke batch 1 no demuestran cuatro fits completos (#126 §7) | Alta: puede impedir campañas | Preflight y límites por familia; recetas/fixtures primero. Cambios de recurso o receta exigen revisión, identidad y permiso; no OOM ni retry provocados para justificar variantes |
| RAM disponible puntual 5,454 GiB, sin swap | Alta cerca del gate: consumo ajeno variable | Repetir lectura antes de cada reserva; no reservar con <4 GiB. No matar procesos ni cambiar el sistema en esta issue |
| Encaje TST entre smoke técnico y receta futura | Alta para esa ruta: riesgo de consumo ilegítimo | Aplicar §4; conservar initial histórico. Clasificación y GO anteriores a cualquier prueba adicional; otras familias no dependen de ese bloqueo |
| AFIB concentrada y validation usada en selección (S09 §3) | Alta para las conclusiones | Mantener informes por grupo, unavailable y controles #139; no cambiar población/umbral ni prometer clínica |
| #122 no responde todavía a la pregunta propia | Alta para alcance/freeze | Decisión explícita §5 y consulta académica cuando proceda; no sustituirla por otro modelo ni declarar superioridad |
| Replay visual o A0/ADC confundidos con inferencia válida | Alta para corrección funcional/científica | Consumidor #141, perfiles, reloj original, separación de anotaciones y equivalencia #142; incompatibilidad bloquea IA propia, no su visualización |
| Alcance #143 y generador sin capacidad integral reservada | Alta para cumplimiento global de tutoría | Conservar subentregables y deudas en 22/25; promoción solo con capacidad observada y decisión expresa, sin recortar criterios |
| S11 acumula integración/demo y escritura pendiente | Alta para calendario: capacidad integral no acreditada | Medir remanente en 22/25 y elevar decisión al autor; no prometer absorción automática ni modificar S11 |
| Metadatos remotos comunicados y rótulos locales anteriores | Media administrativa, no gate de modelos sin RR | Usar mapa real autorizado, no duplicar; lectura/remotos solo en fase posterior autorizada |

## 9. Matriz de aceptación de #135

PASS acredita el requisito concreto y su alcance, no una campaña o producto terminados. Se separa revisión del acta inicial de cierre completo.

| Requisito | Evidencia | Estado | Pendiente concreto |
|---|---|---|---|
| Base limpia y rama propia desde develop | §1; HEAD de partida y comprobaciones Git | PASS | Revisión del cambio; sin commit |
| Recursos actuales contrastados y límites conservados | §3; lscpu, meminfo, NVIDIA y metadata Python | PASS | Fit por modelo y recursos futuros: NO_VERIFICADO; gates de sus issues |
| Presupuesto no fungible y saldo real identificado | §2; ledger 24 eventos y hash igual a cierre S09 | PASS | Cero consumo nuevo; cada futura reserva necesita sus gates |
| Prioridades aprobadas y 57+3 preservadas | §§2 y 7; encargo actual y planificación vigente | PASS | No garantiza todas las DoD; medir avance |
| TST y contabilidad de pruebas adicionales | §4; #126 y reglas #95/#120 | PASS | #137 debe justificar cobertura del smoke bajo su receta; si requiere otra prueba, resolver clasificación y GO antes de reservar |
| Conservar #122 y preparar traslado condicionado | §5 | PASS documental | Estado comunicado, no comprobado remotamente; autor debe aprobar cualquier actuación posterior |
| Contribución pendiente y decisión de tutoría identificadas | §5; #105/#121 | PASS de identificación | Aceptación del autor y consulta con Roberto si cambia alcance; no se presume acuerdo |
| Orden, cortes, reserva académica y mapa de deudas | §§6–8 | PASS | Registrar avance real, sin transferencias automáticas |
| Acta inicial revisada y aceptada por el responsable | Documento preparado para revisión | PARTIAL | Revisión y aceptación del autor todavía pendientes |
| Checkpoint 22 con GO/ADAPT/STOP por rama | Procedimiento de §7; fecha aún futura | NO_VERIFICADO | Ejecutar y registrar el 22/10; no marcarlo completado hoy |
| Fuentes, límites, comprobaciones y privacidad | §§2–3 y 10; enlaces a evidencia versionada | PASS en alcance documental | No auditoría nueva de modelos/231 fuentes ni validación clínica |
| DoD final de #135 aceptada antes de Done | Acta inicial y pendientes anteriores | PARTIAL | Checkpoint y revisión pendientes; no cerrar #135 |

Las rutas científicas siguen bloqueadas para ejecución por falta de GO individual y gates propios. Esto no bloquea la revisión documental ni autoriza trabajo fuera de #135.

## 10. Conclusiones y próxima acción

Las observaciones de Git y la ausencia de operaciones remotas registradas en esta acta corresponden al checkpoint de preparación del **20/10/2026, anterior a la integración documental**. Describen esa fase y no certifican el estado posterior del commit o de la PR. La matriz de aceptación conserva los estados de aquel checkpoint; la integración documental no acredita la realización del seguimiento del 22.

**Acta inicial: READY_FOR_REVIEW. DoD completa de #135: PARTIAL.** Alcance aprobado conservado; recursos básicos comprobados en su alcance; ledger válido y sin cambios; TST y #122 mantienen sus pendientes explícitos. No se declara freeze, superioridad de G2, fit nuevo o aplicación integrada. No corresponde cerrar #135 antes de la revisión y del seguimiento previsto para el 22.

Tras revisar esta entrega, la siguiente issue científica orientativa es **#138, empezando por ingeniería/atribución/preregistro**, sin permiso de campaña implícito. #141 puede avanzar independientemente con fixtures cuando se autorice su ejecución. #137 conserva el gate técnico-documental de §4. Ninguna de ellas se inicia como parte de esta acta.

Comprobaciones efectuadas en ese checkpoint: instrucciones/Git, consulta focalizada de fuentes, recursos ligeros, lector y contabilidad del ledger sin mutación; revisión de UTF-8/Markdown, enlaces y whitespace incluyendo el archivo entonces no seguido. No se ejecutaron suites del producto o ML, verificadores que cargasen modelos, CUDA, capturas, QRS o ciencia. No se revalidaron artefactos privados ni se presentaron pruebas históricas como nuevas. Antes de la integración, el único cambio versionable era este Markdown, develop conservaba el SHA de §1, el índice estaba vacío y el ledger conservaba el hash de §2.
