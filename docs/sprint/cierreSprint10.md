# Documentación de cierre técnico de Sprint 10

**Periodo nominal:** 20–25 de octubre de 2026, ambos incluidos.

**Fecha efectiva de consolidación:** 29 de octubre de 2026, Europe/Madrid.

**Milestone de referencia:** Sprint 10 - Cribado de modelos de ritmos e integración de la plataforma web.

**Issue de consolidación:** [#145](https://github.com/UCLM-LoUISE/TFG-JorgeLopez-Arritmia-ECG-RSR/issues/145), código local S10-13.

**Base local:** `develop`, `4bfbc2bef9d86bea2218de37257194490d1bd716`, merge de PR #155; árbol e índice limpios al comenzar.

**Rama de documentación:** `docs/issue-145-cierre-sprint10`.

**Dictamen técnico:** `CIERRE_DOCUMENTAL_PREPARADO / ALCANCE_PARCIAL`; informe e inventario listos para revisión del autor. La aceptación final de #145 y el cierre administrativo permanecen pendientes.

Este cierre documenta lo alcanzado, los resultados negativos y las deudas. No declara el sprint al 100 %, freeze científico, test evaluado ni suficiencia académica del TFG. Las entregas posteriores al 25 se identifican con sus fechas reales; no se amplía retroactivamente el sprint.

## 1. Resumen ejecutivo y autoridad

El trabajo científico produjo cuatro cribados nuevos: TCN y TST COMPLETED, BiLSTM FAILED con entrenamiento y recarga conservados, y Andreotti INTERRUPTED con resultados parciales. El escenario A de #139 completó dos seeds FCN adicionales y cinco controles por sujetos. Se eligió para integración el artefacto FCN seed 42, checkpoint original 14, con `NO_REFIT_THIS_VERSION`. Los controles no acreditan detección fiable de AFIB entre sujetos; el freeze global sigue `FREEZE_BLOCKED`.

El consumidor independiente del canvas, el servicio y las dos fuentes Replay, el filtro visual y los perfiles de FC están integrados en el historial local. C142 verificó cuatro parejas offline/web idénticas con ocho operaciones consumidas: las cuatro predicciones fueron N, incluida la AFIB anotada de 203 en 10–20 s. La corrección posterior de Directo hace trazables eventos, intervalos y FC; su candidato de detector nuevo no superó calidad y permanece `NOT_PROMOTED` fuera del producto.

La DoD local de #145 permite cierre parcial/replanificación y no exige ejecutar ramas condicionadas ni completar C5/C6. Se contrasta con la ficha S10-13 aportada por el autor, el alcance aprobado de [#135, especialmente §11](issue_135_alcance_recursos_sprint10.md), y los informes integrados. La ficha preparatoria del 20/10 conserva rótulos `NO_PUBLICADA/PENDIENTE_ID_REAL`; #135 §2 registra la publicación de #135–#145 comunicada posteriormente por el autor. No se duplican tareas ni se interpreta aquella ficha como estado remoto actual.

El autor comunica #145 **Open** en el encargo de este cierre. Una consulta de lectura mediante el conector GitHub devolvió HTTP 404; no acredita inexistencia, estado de issues, checks o milestone. Se emplean estos niveles de evidencia:

- **VERIFICADO_LOCAL:** objetos Git, archivos o metadatos comprobados durante esta consolidación.
- **DOCUMENTADO:** resultados y pruebas de informes identificados, sin repetir su ejecución.
- **COMUNICADO_POR_EL_AUTOR:** aceptación o revisión humana atribuida expresamente al autor.
- **NO_VERIFICADO:** falta evidencia suficiente; en administración, `REMOTE_NOT_VERIFIED`.

## 2. Corte nominal y realización posterior

| Fecha | Evidencia identificada | Interpretación temporal |
|---|---|---|
| 20/10 | Acta inicial #135 y plan 57+3 h | Alcance y previsión, no trabajo ya realizado ni GO científico |
| 21/10 | Terminales BiLSTM FAILED y TCN COMPLETED | Dos cribados realizados; fallo y consumo conservados |
| 22/10 | Checkpoint #135 §11, diagnóstico documental PASS y decisiones GO/ADAPT/STOP de planificación; Andreotti INTERRUPTED | El checkpoint sí existe. Las decisiones de planificación no sustituyen GO individuales |
| 23/10 | TST COMPLETED; integración de su informe por PR #150 | Campaña científica, distinta del smoke artificial de #126 |
| 24/10 | Dos seeds y cinco controles FCN COMPLETED; último terminal 19:20:03 Madrid | Siete fits del escenario A terminados antes del corte |
| 25/10 | Decisiones de #139 y merge PR #151 | Artefacto experimental y NO_REFIT fijados; freeze global bloqueado |
| 26/10 | Aceptación/merge #141 mediante PR #152; corrección de doble scrollbar `9679a6a` | Integración posterior al plazo nominal |
| 27/10 | Separación técnica de D02, C142 real y merge #142 mediante PR #153 | Equivalencia informática posterior; no resolución académica |
| 28/10 | Merge #143 mediante PR #154 y evidencias posteriores de Directo | Ingeniería ampliada fuera del corte del 25 |
| 29/10 | Commits `6a00a9f` y `71e8883`; merge PR #155 `4bfbc2b`; este cierre | La corrección y documentación ya están en la base local; no quedan pendientes de integrar en ella |

Las afirmaciones «fuera de develop» o «sin commit» de informes anteriores al merge #155 describen sus cortes históricos. Este informe registra la integración posterior sin reescribir aquellos cortes. Una fecha Git o terminal de campaña no mide horas humanas.

## 3. Matriz de objetivos, evidencia y pendientes

Los merges acreditan integración en el Git disponible localmente. El estado remoto actual de las issues no se ha certificado. #140 y #144 estaban inicialmente en Product Backlog, sin milestone ni reserva; sus filas no implican que fueran compromisos financiados del sprint.

| Issue / objetivo | Resultado técnico o científico | Evidencia e integración local | Pendiente conservado |
|---|---|---|---|
| #135 alcance/recursos/#122 | Acta y checkpoint del 22 con diagnóstico documental PASS, decisiones por rama y presupuestos | [#135 §§2 y 11](issue_135_alcance_recursos_sprint10.md); PR #146, `5cbb5a3` | No sustituye aceptación académica, capacidad futura o GO de campañas |
| #136 BiLSTM y TCN | Dos smokes COMPLETED; BiLSTM FAILED tras entrenamiento/recarga, costes ausentes; TCN COMPLETED | [#136 §§17–19](../ml/issue_136_bilstm_tcn_ritmos.md); PR #147, `2ba2516` | Excepción de costes BiLSTM aceptada por el autor; no declarar cumplida íntegramente su DoD original ni inventar mediciones |
| #137 TST-Zerveas | Screening COMPLETED, 23 épocas, checkpoint 15, recarga y costes acreditados; aceptación del autor §17 | [#137](../ml/issue_137_tst_zerveas_ritmos.md); PR #150, `3dd550d` | Baja sensibilidad, puntuaciones saturadas y generalización limitada |
| #138 Andreotti-ResNet | Ingeniería probada; smoke COMPLETED; screening INTERRUPTED por KeyboardInterrupt | [#138 §§17–19](../ml/issue_138_andreotti_resnet_ritmos.md); PR #148, `5ec8753` | Tarea aceptada por alternativa de fallo documentado; campaña parcial, recarga final NOT_VERIFIED y costes NOT_MEASURED |
| #139 selección/estabilidad/freeze | Dos seeds y cinco controles completos, comparación y artefacto FCN42/época14 identificados | [#139 §§15–25](../ml/issue_139_finalistas_estabilidad_freeze.md); PR #151, `ef9762e` | DoD científica integral PARTIAL; FREEZE_BLOCKED y D02 pendiente. No faltan otros controles iguales por ejecutar |
| #140 evaluación final | NOT_PERFORMED en la evidencia disponible; test reservado | Dependencias de #135 y [#139](../ml/issue_139_finalistas_estabilidad_freeze.md) | Requiere freeze revisado y autorización posterior específica; no se sustituye por C142 |
| #141 consumidor analítico | Operativo, probado y aceptado en su alcance de ingeniería | [#141 §16](../architecture/issue_141_consumidor_analitico.md); PR #152, `bab68e1` | No acredita detector R, clasificación o transporte físico completo |
| #142 inferencia y dos Replay | Servicio y recorridos integrados; C real 4/4 equivalencias, 8/8 consumos, aceptada como integración | [#142 §§22–23](../architecture/issue_142_inferencia_replay_dos_fuentes.md); PR #153, `4ae7442` | Error AFIB→N explícito; D02/#139/#122 independientes; C142 no reiniciable |
| #143 filtro, FC y perfiles | RAW/filtro aislados, FC/contextos, dictamen de incompatibilidad ADC→FCN y biblioteca integrados | [#143 §§1–6 y 13](../architecture/issue_143_filtro_visual_fc_perfiles.md); PR #154, `1b766aa` | Episodios DESIGNED/NOT_IMPLEMENTED/NOT_PERFORMED; FC exacta no validada; zonas deportivas/FCmáx/FN pendientes |
| #144 generador técnico | Método reducido McSharry seleccionado en #106; implementación/validación no acreditada | [#106](../ml/issue_106_generacion_ecg_sintetica.md); reserva inicial 0 h | Decidir mínimo o diferimiento. Fixtures y ejemplos artificiales no satisfacen por sí solos el generador protocolizado |
| #145 consolidación | Este informe, [inventario C7](inventarioSprint10_C7.md), matriz DoD y propuesta de continuidad preparados | Rama documental desde `4bfbc2b`; sin commit ni publicación en esta intervención | Revisión/aceptación del autor y destinos de deuda; administración posterior verificada |
| #122 heredada | RF-G1G2 NOT_PERFORMED/BLOCKED; diferimiento del autor documentado en #139 | [#121](../ml/issue_121_xqrs_viabilidad_rr.md), [#139 §20](../ml/issue_139_finalistas_estabilidad_freeze.md), [#142 §20.2](../architecture/issue_142_inferencia_replay_dos_fuentes.md) | Valor incremental RR no contestado; no volver a pedir el diferimiento ya aceptado ni simular métricas |

La corrección posterior de Directo forma parte de la base por PR #155: trazabilidad, frescura MQTT y representación mejoradas, con detección PARTIAL. Su integración no concede una aprobación clínica ni obliga a resolver otro detector para preparar #145.

## 4. Protocolo y resultados de desarrollo

La línea de latidos N/S/V/F/Q de #85 permanece congelada. La línea de ritmos usa MIT-BIH original, MLII seleccionado por nombre, mV, 360 Hz, ventanas puras de 10 s/3.600 muestras, rejilla desde 0 y stride L. Se conservan split por grupos, clases N/AFIB y separación de anotaciones respecto a X. 201/202 comparten grupo, no señal ni reloj.

Desarrollo: **4.165 train** (3.883 N/282 AFIB) y **1.154 validation** (1.019 N/135 AFIB). En validation, 126 AFIB pertenecen a 203 y nueve a 217. Las ventanas de una persona no son sujetos independientes. La selección de duración/checkpoints usó validation: las cifras siguientes son de desarrollo, no test independiente.

| Sistema | Estado del intento | Macro-F1 validation | Sensibilidad AFIB |
|---|---|---:|---:|
| Dummy histórico | COMPLETED | 0,468937 | 0/135 |
| RF-G2 histórico | COMPLETED, reutilizado | 0,463447 | 1/135 |
| SVM-RBF G2 | COMPLETED | 0,443434 | 5/135 |
| LightGBM G2 | COMPLETED | 0,468937 | 0/135 |
| FCN42, checkpoint 14 | COMPLETED | 0,695932 | 66/135 |
| BiLSTM, checkpoint 1 | FAILED, métricas preservadas | 0,621250 | 42/135 |
| TCN, checkpoint 14 | COMPLETED | 0,612495 | 110/135 |
| TST, checkpoint 15 | COMPLETED | 0,572298 | 20/135 |
| Andreotti, checkpoint parcial 11 | INTERRUPTED | 0,813359 | 76/135 |
| RF-G1G2 | NOT_PERFORMED/BLOCKED | NA | NA |

Fuentes: [síntesis de IA §§1–3](../ml/estado_ia_ritmos_2026-10-29.md) y [#139 §18](../ml/issue_139_finalistas_estabilidad_freeze.md), contrastadas con los informes individuales. Se transcriben cifras redondeadas, sin nuevas predicciones o métricas. Las preparaciones, optimizadores y fronteras de costes difieren; no se aísla causalmente el efecto de la arquitectura. Andreotti parcial no es ganador completo. TCN conserva 296 falsos positivos; FCN42, 82. Salvo BiLSTM (3/9), ninguno de esos representantes detectó AFIB en 217.

Las seeds FCN 42/43/44 obtuvieron macro-F1 **0,6959315971 / 0,7212237168 / 0,6426391469**, con AFIB **66/135 / 48/135 / 48/135** y 0/9 en 217. Media macro-F1 0,6865981536, desviación muestral 0,0401150661 y sensibilidad media AFIB 40 %. No se escoge retrospectivamente la mejor seed ni se crea un ensemble.

Los cinco controles por sujetos detectaron **111/111, 46/126, 168/169, 0/9 y 0/2** AFIB. La concatenación de cinco modelos distintos da 325/417 AFIB, 1.242 falsos positivos y precisión AFIB 0,2074026803. Sensibilidad ponderada por ventanas 77,94 %; media con igual peso por grupo AFIB 47,18 %. No son prestaciones del checkpoint servido por la web ni test independiente.

#121 conserva disponibilidad/soporte e integridad aceptados, pero **47/78 estratos obligatorios FAIL**. Su F1 QRS global 0,984088 no superó los criterios específicos de correspondencia/cobertura R-R. El fallo justifica suspender G1 bajo ese protocolo; no demuestra inutilidad universal de R-R o superioridad de G2 frente a una comparación G1G2 no realizada.

## 5. Consumo científico y costes

El ledger `ml/reports/rhythm_v1/sprint09/attempts.json` se leyó exclusivamente como JSON de metadatos y bytes para hash, sin ejecutar el validador productivo. Conserva SHA-256 **`567184660bd6aefe02699ab07ab116a2ddc301a7c3428e93a0978fd697d592ae`**, 66 eventos y 22 intentos: 20 COMPLETED, uno FAILED y uno INTERRUPTED; cero activos. El snapshot incorpora además tres fits históricos. No se presenta esta lectura como nueva auditoría completa de cadena/transiciones.

| Categoría global | Consumido / máximo | Límite de interpretación |
|---|---:|---|
| Fits pre-freeze, agregado | 17/36 | Incluye duración, cribados, repeticiones y controles; no duplicar suma |
| Duración/preparación/stride | 2/6 | Dos RF históricos; duración congelada |
| Screenings | 8/9 | Incluye BiLSTM FAILED y Andreotti INTERRUPTED; fallo no devuelve cupo |
| Repeticiones adicionales | 2/4 | Seeds 43/44 ya realizadas |
| Controles por sujetos | 5/10 | Cinco modelos completos de #139 |
| Refinamientos / RR ideal | 0/6 y 0/1 | No autorizados por saldo |
| Smokes | 7/11 | El smoke TST procede de #126/S9 |
| Retries técnicos, dentro de smokes | 0/2 | No dos smokes adicionales automáticos |
| Configuraciones QRS | 1/2 | Gate FAIL conservado |
| Refits post-freeze, fuera de los 36 | 0/2 | NO_REFIT_THIS_VERSION; sin permiso nuevo |

Incremento de #136–#139 respecto al inicio S10: **11 fits** (cuatro cribados, dos seeds, cinco controles) y **tres smokes**. Veintidós intentos del ledger no significan veintidós fits. Las ocho operaciones de C142 pertenecen a su campaña de integración separada, no se suman a los fits ni se reutilizan. El presupuesto global de 60 forwards de la nueva demostración tampoco constituye un GO ni exige consumirse para este cierre.

| Modelo/campaña | Fit registrado, s | Mediana / p95 integral residente, ms | Procedencia y límite |
|---|---:|---:|---|
| FCN42 histórica | 235,036626 | 1,066891 / 1,125165 | #123; frontera histórica de fit incluye I/O |
| TCN | 349,690333 | 2,503867 / 2,725448 | #136; costes MEASURED |
| TST | 5.792,078267 | 15,317890 / 15,787539 | #137; costes MEASURED |
| FCN43 | 311,337420 | 1,075792 / 1,124963 | #139; carga inicial excluida del fit |
| FCN44 | 185,275343 | 1,080288 / 1,134555 | #139; misma cautela de frontera |
| Cinco controles FCN | 128,547444–138,926827 | Desglose conservado en #139 §19 | Cien IDs y diez calentamientos prefijados, batch 1 |
| BiLSTM / Andreotti | NOT_MEASURED | NOT_MEASURED | No reconstruir mediciones ausentes desde tiempos de supervisor |

Se reutilizan mediciones persistidas: [#136](../ml/issue_136_bilstm_tcn_ritmos.md), [#137](../ml/issue_137_tst_zerveas_ritmos.md), [#139 §19](../ml/issue_139_finalistas_estabilidad_freeze.md). No son latencia extremo a extremo de adquisición/web ni una comparación controlada de speedup. Tiempo máquina distinto de esfuerzo humano.

## 6. Integración, señal propia y límites

La cadena Directo conserva A0→MQTT/TLS→backend→WebSocket→ingestión original; RAW no se sustituye por ejemplos sintéticos. OFF muestra RAW y ON una rama derivada causal, independiente de la receta IA y de los eventos usados para FC. Los ejemplos artificiales son recursos explícitos de pruebas/Replay.

La biblioteca contiene un catálogo de 48 registros; el acceso local ordinario acreditado históricamente abarca 28 train y ocho validation. Ocho test y cuatro excluidos están bloqueados. La disponibilidad se documenta desde las comprobaciones previas; #145 no reabre amplitudes para repetirlas.

C142 preserva **4/4 parejas equivalentes, tolerancias cero y 8/8 operaciones consumidas**, CPU/FP32/batch 1/cuatro hilos. Cuatro salidas N y el falso negativo AFIB→N de 203/10–20 s. No se reinicia campaña ni se altera el artefacto para ocultar ese error.

En Directo, E1… identifica eventos provisionales; los corchetes muestran intervalos con tiempos originales y la FC conserva soporte de tres intervalos aceptados. Congelar retiene una instantánea histórica de curva/eventos mientras la tarjeta actual sigue su reloj. El cotejo archivado verificó **5.266/5.266 muestras** en amplitud, índice y tiempo a través de los recorridos reconstruidos, con 275 mensajes y 275 recibos. No existía archivo WS de esa sesión para certificar su entrega histórica completa al navegador.

El candidato causal nuevo conserva su caso adverso de 150 lpm frente a referencia artificial 75, TP=8/FP=8/FN=0 y cobertura de pares 0/7, además de disponibilidad 6,54–7,91 % en los archivos de desarrollo ensayados. Sus regresiones PASS reproducen también el fallo; exactitud FAIL y **NOT_PROMOTED**. Sigue privado e inactivo. Los eventos del producto no están validados como R anatómica ni la FC como medición clínica.

Las cadencias archivadas 189,501/190,125/190,335 muestras/s no acreditan 200 conversiones ADC físicas/s. Derivación, calibración, origen físico del ruido y aislamiento permanecen sin acreditación suficiente. Este cierre no necesita nuevos ensayos humanos. A0/ADC no satisface el perfil FCN MLII/mV/360 Hz: la inferencia propia permanece incompatible/no habilitada. Cinco colores de reposo no equivalen a las zonas deportivas 50–100 % FCmáx; FCmáx/FN y episodios conservan sus decisiones pendientes.

## 7. Inventario para C7 y evidencia de pruebas

El [inventario independiente para C7](inventarioSprint10_C7.md) relaciona matrices, métricas por grupos, cobertura, fallos, costes, figuras/tablas existentes, pruebas y decisiones con su fuente y límite. Es material para redactar resultados/discusión; no escribe C7/C8 ni promete figuras que no existen. Los archivos privados y pesos no se incorporan al repositorio.

| Entrega / versión | Pruebas históricas documentadas | Qué acreditan y qué no se reejecutó aquí |
|---|---|---|
| #136 | 203 pruebas de ingeniería PASS tras hotfix | No atribuir las 262 de una ampliación archivada al código activo |
| #137 | 243 pruebas de ingeniería PASS | Separadas del screening científico y de la recarga histórica |
| #138 | 196 pruebas históricas PASS | No convierten el screening interrumpido en completo |
| #139 | 215 pruebas artificiales CPU PASS | Guardas/ingeniería, distintas de los siete fits reales posteriores |
| #141 cierre | 133 frontend + seis puente PASS, lint/build | Fixtures artificiales CPU, con revisión manual del autor delimitada |
| #143/biblioteca | 508 pruebas PASS; 83 + 27 escenarios Chrome artificiales; lint/build | Evidencia de la versión fuente, sin sumar rondas como una suite única |
| Directo/eventos final | 357 frontend + 13 backend PASS; después 32 regresiones afectadas, lint/build y 16 controles Chrome finales | El último ajuste no repitió la suite completa. Chrome usó build productivo, WS simulado/API bloqueada y archivo, sin adquisición humana nueva |
| Candidato privado | 50 aserciones artificiales PASS | Calidad FAIL/NOT_PROMOTED; fuera del producto y de la PR |

La revisión de cabecera al 200 % de #142 está comunicada por el autor; #143 dispone de imagen aportada al 200 %. Eso no se extiende a una batería completa de los controles de eventos añadidos después. Su revisión visual mínima, si se quiere aceptar ese alcance, puede hacerse con ejemplos identificados o capturas archivadas, sin conectar personas ni activar modelos. No bloquea la redacción de este cierre.

**Verificaciones propias de #145:** Git y cronología local; metadatos del ledger/hash; coherencia de tablas y estados; enlaces nuevos, preservación de fuentes protegidas, diff/whitespace y exclusión de datos/artefactos privados del cambio. No se ejecutan suites de producto porque solo cambian documentos; no se anuncian los PASS históricos como pruebas nuevas de hoy.

## 8. Capacidad, memoria, desviaciones y retrospectiva

| Magnitud | Estado acreditado |
|---|---|
| Plan global S10 | 60 h previstas = 57 de sprint + tres académicas paralelas; máximo planificado 10 h/día |
| Distribución | 53 h de issues (46 por fases + siete condicionadas) + cuatro de contingencia; C5/C6 dos + una aparte dentro de las 60 |
| Reserva #145 | Dos horas humanas previstas para consolidación; no horas reales |
| Horas realmente dedicadas | NO_REPORTADAS en las evidencias disponibles; no derivadas de sesiones Codex, commits o ejecución GPU |
| Esfuerzo/capacidad restantes | NO_DETERMINADOS hasta declaración del autor; no se calcula un saldo humano por resta de tiempo máquina |
| C5/C6 | Obligaciones paralelas heredadas de #124, con seguimiento local; avance editorial actual NO_VERIFICADO en este cierre |
| C7/C8 | Redacción principal prevista S11, con inventario técnico ahora preparado; no capítulos terminados |

C4 conserva la aceptación histórica del autor. No se vuelve a auditar memoria, LaTeX, PDF u Overleaf ni se declara sincronización. La actualización de contextos del 29 no prueba escritura nueva de C5/C6. Estos capítulos y su aceptación académica no son gates para documentar #145, pero sus obligaciones permanecen.

Desviaciones sustantivas: cuatro cribados objetivo con dos terminales incompletos; escenario A realizado sin freeze; integración principal y corrección realizadas después del 25; episodios y generador no realizados; calidad de FC y transferencia ADC no demostradas. No se explica la desviación con un ahorro supuesto de Codex ni se promete absorberla automáticamente en S11.

La infraestructura separó ingeniería, consumo y decisiones; conservar fallos y perfiles incompatibles evitó presentar un mock como eficacia clínica. La mayor dificultad sigue en soporte AFIB por sujetos, correspondencia QRS/R-R y contribución académica pendiente, además de costes ausentes de dos campañas. La mejora de planificación propuesta es cerrar una pregunta verificable por vez y mantener tiempo declarado para memoria y revisión.

## 9. Deudas, responsables y propuesta de continuidad

Los destinos siguientes son **propuestas para aceptación del autor**, no traslados administrativos ya ejecutados. S11 conserva su periodo nominal 26/10–01/11; la fecha 1/11 no está acreditada como viable para resolver investigación central adicional. Si el tutor exige esa investigación, corresponde revisar explícitamente alcance/fecha antes de prometer una entrega.

| Deuda / ID local de seguimiento | Estado | Responsable y condición de cierre | Destino propuesto / efecto |
|---|---|---|---|
| D02, suficiencia de aportación propia | PENDING_ACADEMIC_SCOPE_RESOLUTION | Autor y Roberto: acordar si G2 + estudio negativo QRS bastan; si no, una hipótesis adicional con criterio de cierre | Primera decisión de tutoría; afecta freeze y relato de C7/C8, no la equivalencia ya aceptada |
| #122 / valor incremental RR | NOT_PERFORMED/BLOCKED; diferimiento ya aceptado | Autor mantiene deuda; cualquier estudio nuevo exige gate/protocolo/presupuesto/GO propios | Investigación posterior delimitada, sin activar ahora G1 ni borrar su pregunta |
| #139 freeze / #140 test | FREEZE_BLOCKED / NOT_PERFORMED | Resolver alcance y requisitos científicos; después autorización de test específica | Lista de control tras D02; no usar test para escoger mejoras ni para cerrar una fecha |
| BiLSTM y Andreotti | FAILED / INTERRUPTED; excepción de costes BiLSTM y aceptación del fallo Andreotti documentadas | Autor/tutor deciden necesidad académica de más evidencia; mantener NA y métricas parciales | Conservar como resultados actuales; no repetir automáticamente para que una tabla quede completa |
| IA sobre señal propia | Incompatible para entrada FCN directa | Autor/tutor fijan estudio de dominio/compatibilidad y referencia necesaria | Decisión de alcance; no inventar calibración, etiquetas o inferencia válida |
| Eventos/R-R/FC | Trazabilidad probada; exactitud no acreditada; candidato NOT_PROMOTED | Autor delimita revisión visual; anotación competente y protocolo para una futura validación fisiológica | Integración actual documentada; investigación de detector en tarea independiente si se exige |
| Episodios | DESIGNED/NOT_IMPLEMENTED/NOT_PERFORMED | Autor/tutor acuerdan mínimo y criterios temporales antes de implementar/evaluar | Diferimiento explícito a propuesta posterior; ventanas/historial no se convierten en episodios validados |
| #144 sintético técnico | Implementación/validación no acreditadas; 0 h iniciales | Decidir implementar mínimo McSharry o diferir con motivo | Backlog visible; no confundir fixtures web con cumplimiento científico |
| FCmáx, zonas deportivas y FN | Definición pendiente | Aclaración con Roberto y especificación del perfil | Mantener colores contextuales actuales; sin fórmula o umbrales inventados |
| C5–C8 y capacidad | Avance no verificado / horas NO_REPORTADAS | Autor declara estado, dedicación restante y plan; tutor revisa entregables reales | Escritura paralela priorizada con fuentes del inventario; calendario no garantizado |
| Administración #145/milestone | Open comunicado; remoto no verificado | Aceptar informe/DoD y destinos; consultar issues/transferencias antes del cierre | Publicación y cierre posteriores con autorización; sin ocultar tareas abiertas |

La consulta preparada para la tutoría anunciada por el autor el **29/10 hacia las 16:00** reúne estas decisiones. Está en su planificación personal junto al estado/pending del mismo día; no se copia contenido personal ni se envía a Roberto en #145. La posible tutoría 26/27 del plan original no consta celebrada; tampoco se declara celebrada la reunión del 29 ni recibida una aprobación académica.

## 10. Integridad, privacidad y comprobaciones de la entrega

El cambio de #145 contiene únicamente documentación. Se conservan autoridades #92/#95/#102/#103/#104/#105/#109, #139/D01, decisiones de tutoría, política temporal, #85, configuraciones, splits, código/firmware y ledger. No se accede a amplitudes, anotaciones de test, modelos ni pesos; no se inicializa CUDA ni se consumen smokes, fits, QRS o forwards. La lectura del ledger es de metadatos.

Los datos reales, modelos, autorizaciones, credenciales, capturas, logs y evidencias privadas siguen excluidos. El cambio no incorpora `private/`, datasets, imágenes personales o resultados pesados. La inspección se limita a archivos cambiados y exclusiones aplicables; no se presenta como una nueva auditoría exhaustiva de secretos de todo el repositorio. Los respaldos y registros de hashes de esta consolidación permanecen privados.

Se revisan los enlaces nuevos y Markdown/UTF-8, la exactitud de las transcripciones respecto a sus fuentes, la ausencia de modificaciones de archivos protegidos y el diff completo. No se reescriben los cierres S1–S9 ni el acta #135 para cambiar lo que ocurrió en sus fechas.

## 11. Matriz DoD de #145 y aceptación

| Requisito de la ficha S10-13 | Evidencia de este cierre | Estado |
|---|---|---|
| Consolidar estados/DoD por issue y #122, con fases y resultados negativos | §§2–4 y matriz #135–#145/#122 | PASS documental |
| Informe e inventario C7: matrices/grupos/cobertura/fallos/costes/pruebas/figuras | Este archivo y [inventario C7](inventarioSprint10_C7.md) | PASS documental |
| Revisar protocolo y preservación #85/test, privacidad y regresiones pertinentes | §§4, 7 y 10; fuentes protegidas/diff/enlaces; pruebas históricas con versión | PASS dentro del alcance documental; sin nueva validación científica |
| Actualizar documentación técnica/README cuando proceda | Guía raíz y enlaces de continuidad; integración PR #155 correctamente atribuida | PASS documental |
| Registrar C5/C6 solo con evidencia y conservar obligaciones #124 | §8; avance NO_VERIFICADO, sin capítulos/PDF como gate | PASS de identificación; obligaciones académicas pendientes |
| Paquete de tutoría/revisión externa y situación administrativa sin inventar acuerdos | §§1 y 9; consulta preparada, reunión anunciada, lectura remota fallida | PASS de preparación; respuesta externa pendiente |
| Destino/reserva de cada deuda e impacto en S11/C7/C8 | §9; responsables, condiciones y destinos propuestos; horas no inventadas | PREPARADO; acuerdo del autor pendiente |
| Fuentes, pruebas efectivas, límites y evidencia apta para repositorio | §§3–7 y 10; inventario localizable sin artefactos privados | PASS documental |
| Revisión y aceptación final antes de marcar Done | Informe disponible para el autor | PENDING_AUTHOR_ACCEPTANCE |
| Verificar issues/transferencias antes de cerrar milestone | Ningún cambio remoto; 404 no certifica estado | PENDING_REMOTE_VERIFICATION para administración posterior |

**Conclusión:** el informe y su inventario permiten revisar y aceptar un **cierre técnico documental con alcance parcial**. D02, el freeze, G1G2, episodios y calidad predictiva no tienen que resolverse mediante otra campaña para documentar este cierre; sí deben conservarse y recibir destino explícito. Ninguna discrepancia científica identificada se ha ocultado ni convertido en PASS. La aceptación de este informe no resuelve aquellas deudas.

Próxima acción mínima: **el autor revisa/acepta el cierre parcial y el mapa de deudas**. Después se podrán autorizar commit/PR y comprobar la administración real de #145/milestone antes de cerrarlos. Esta intervención termina con documentos revisables, sin staging, commit, push, PR, merge ni cierre remoto.
