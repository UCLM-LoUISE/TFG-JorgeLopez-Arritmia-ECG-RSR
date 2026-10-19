# Documentación de cierre técnico de Sprint 09

**Periodo nominal:** 12–18 de octubre de 2026.
**Fecha efectiva de auditoría e informe:** 19 de octubre de 2026.
**Milestone de referencia:** Sprint 09 - RR automático y comparación inicial de ritmos.
**Base local:** develop, 4059ff4a0bf52b16118a9063975b90a66314dcca, merge del PR #134.
**Estado del documento:** CIERRE_DOCUMENTAL_LOCAL, preparado para revisión del autor.
**Issue de consolidación:** #128; comunicada como abierta/In progress, P0, XS e inicio 19/10. No se certifica su estado remoto.

Este informe audita evidencia persistida y prepara el cierre. No acredita cumplimiento íntegro de todos los compromisos, cierre de issues/milestone, selección final, freeze, autorización de test o integración completa. No se retrodata al plazo nominal.

## 1. Resumen ejecutivo y alcance de la evidencia

Se integraron localmente la infraestructura de evaluación #120, la investigación XQRS/RR #121, la FCN #123, el adaptador MIT-BIH #125, un smoke técnico TST #126 y los dos modelos clásicos G2 de #127. El gate de calidad QRS falló: G1 continúa suspendido y RF-G1G2 #122 no se entrenó. SVM y LightGBM sí completaron sus campañas; no deben volver a figurar como fits pendientes.

C4 está revisado y aprobado por el autor para el estado actual. C5 no está redactado ni incorporado. Se aprobó y aplicó solo en planificación personal el reparto C5/C6 en S10 y C7/C8 en S11. El alcance remoto de #124 y los vínculos de las sucesoras siguen pendientes de formalización.

La integridad cotejada permite emitir un dictamen de estado defendible. No existe capacidad humana futura confirmada ni un desglose suficiente de ingeniería/escritura para justificar el freeze nominal del 25/10. Los resultados negativos no se ocultan ni se confunden con corrupción de evidencia.

Niveles utilizados:

- **VERIFICADO_LOCAL:** historial, archivos, hashes o agregados comprobados en esta auditoría.
- **VERIFICADO_REMOTO:** reservado a lecturas remotas satisfactorias; no se obtuvo ninguna.
- **DOCUMENTADO:** afirmación de informes o registros históricos identificados, sin repetir la operación.
- **COMUNICADO_POR_EL_AUTOR:** aprobación académica, metadatos o comentario aportados por el autor.
- **NO_VERIFICADO / REMOTE_NOT_VERIFIED:** falta de evidencia suficiente o de acceso remoto.

Las consultas de lectura a #122/#124/#127/#128 y comentarios de #124 devolvieron 404; la búsqueda de equivalentes S10/S11 devolvió 422 sin acceso. Esto no demuestra inexistencia de recursos. No hubo autenticación interactiva ni cambios en GitHub.

## 2. Matriz de las nueve issues S9

MUST/SHOULD procede del plan aprobado local. PR y hashes son integración en Git local, no prueba de cierre remoto. Las filas separan estado científico/técnico y administrativo.

| Issue | Banda | Estado científico/técnico | Estado administrativo | Evidencia exacta e integración local | Pendiente/bloqueo | Destino | Efecto sobre freeze |
|---|---|---|---|---|---|---|---|
| #120 | MUST | Infraestructura implementada; evaluador operacional, ledger, preregistro y costes | REMOTE_NOT_VERIFIED | [Informe #120](../ml/issue_120_preregistro_evaluacion_reproducible.md), [contrato](../../ml/configs/rhythm_v1/evaluacion_preregistro_v1.json); PR #129, 5428a2a | Los runners posteriores requieren su propio preregistro/autorización | Conservar y reutilizar | Habilita controles; no autoriza experimentos |
| #121 | MUST | Investigación ejecutada; integridad PASS, calidad FAIL; G1 suspendido | REMOTE_NOT_VERIFIED | [Informe final #121](../ml/issue_121_xqrs_viabilidad_rr.md), dictamen y corrección de referencias; PR #130, af78924 | No equivale a clasificador N/AFIB ni a inutilidad universal de RR | Conservar resultado negativo | No habilita G1 |
| #122 | MUST condicionada | RF-G1G2 NOT_PERFORMED por gate #121 | REMOTE_NOT_VERIFIED; resolución explícita pendiente | #121, dictamen; [#127 §16](../ml/issue_127_svm_rbf_lightgbm_g2.md) | Resolver pregunta propia y estado administrativo sin inventar fit | Acuerdo específico en cierre/replanificación; no traslado automático | Comparación G2/G1+G2 no resuelta |
| #123 | MUST | FCN ejecutada: un smoke y un fit de cribado | REMOTE_NOT_VERIFIED | [Informe #123](../ml/issue_123_fcn_inicial_ritmos.md), result.json persistido; PR #131, 11ec525 | Selección de época con validation; no finalista global ni test | Selección/controles condicionados S10 | Evidencia de desarrollo, no freeze |
| #124 | MUST, alcance revisado localmente | C4 aprobado; C5 SIN_REDACTAR/SIN_INCORPORAR | Autor: abierta; alcance remoto PENDIENTE_DE_APLICAR, lectura fallida | Adenda personal de 19/10 descrita en §7; PDF y fuentes identificados | Formalizar alcance y vincular sucesora C5; no satisfacer retrospectivamente la DoD original | C4/S9; C5/C6/S10; C7/C8/S11 | Consume capacidad; no bloquea por sí sola el protocolo |
| #125 | SHOULD | ADAPTER implementado/probado con fixtures | REMOTE_NOT_VERIFIED | [Informe #125](../ml/issue_125_replay_mitbih_anotaciones.md); PR #132, a56f67e | Consumidor, inferencia e integración Replay pendientes | Ingeniería S10 y validación posterior | No acredita aplicación integral |
| #126 | SHOULD | TECHNICAL_SMOKE_ONLY, minibatch ficticio; cero fit científico TST | REMOTE_NOT_VERIFIED | [Informe #126](../ml/issue_126_tst_zerveas_topologia_recursos.md), §6.4; PR #133, 9ce2423 | Runner/receta y viabilidad de entrenamiento completo | S10, condicionado | Smoke no garantiza fit viable |
| #127 | SHOULD | SVM RBF y LightGBM G2: dos smokes y dos fits COMPLETED, resultados negativos conservados | REMOTE_NOT_VERIFIED | [Informe #127 §16](../ml/issue_127_svm_rbf_lightgbm_g2.md), campaña B1 e inventario; PR #134, 4059ff4 | No promoción automática; cierre remoto no acreditado | HECHA en su alcance; controles solo si procede | Aporta resultados/costes, no viabilidad GPU |
| #128 | MUST | Consolidación documental local y dictamen de este informe | Autor: abierta; cierre PENDIENTE | Este archivo; base Git indicada arriba | Revisión del autor, capacidad, alcance #124, #122 y sucesoras | Autorización/integración/cierre posteriores | No habilita freeze ni test |

No se necesita un informe independiente de #122 para reconocer el bloqueo ya documentado en #121 y #127; tampoco se presenta esa ausencia como ejecución o resolución administrativa.

## 3. Protocolo y comparación de desarrollo

Se preservan los ámbitos separados: latidos N/S/V/F/Q de #85, ritmos N/AFIB y capturas A0/ADC sin referencia clínica independiente. La evaluación final histórica de latidos permanece congelada, incluida su exposición previa; no se reabrió.

El desarrollo de ritmos ya construido usa MLII por nombre, amplitud física mV, 360 Hz, ventanas completas de 10 s y preparación identidad de [#104](../ml/issue_104_preparacion_perfiles_ecg.md). G2 conserva sus seis descriptores congelados, sin RR, etiquetas ni identidad como features. Scaler SVM y normalización FCN se aprenden con train. La partición y reglas de [#92](../ml/issue_92_protocolo_ritmos_ecg.md) no se regeneran; 201/202 comparten grupo sin unir señales o relojes.

Según construcción y agregados persistidos: train contiene 4.165 ventanas (3.883 N y 282 AFIB); validation común contiene 1.154 (1.019 N y 135 AFIB), ocho grupos. AFIB train: 111 + 169 + 2 = 282; validation: 126 + 9 = 135. Son mínimos operativos y soporte observado, no independencia entre ventanas ni potencia clínica.

El resumen B1 y el resultado FCN coinciden en las cinco matrices agregadas y en el hash persistido de IDs de validation. Se contrastaron sumas, macro-F1 y balanced accuracy desde esas matrices con aritmética básica y tolerancia 1e-15, sin nuevas predicciones ni interpretación de registros individuales de predicción. El cotejo del inventario sí lee bytes de artefactos de desarrollo para calcular sus hashes.

| Método | Macro-F1 | Balanced accuracy | Recall AFIB | Cobertura |
|---|---:|---:|---:|---:|
| Dummy mayoritario #109 | 0,4689369535 | 0,5000000000 | 0/135 | 100 % |
| RF-G2 10 s #103, reutilizado #109 | 0,4634468177 | 0,4816232327 | 1/135 | 100 % |
| FCN #123 | 0,6959315971 | 0,7042089194 | 66/135 | 100 % |
| SVM RBF-G2 #127 | 0,4434343185 | 0,4385381456 | 5/135 | 100 % |
| LightGBM-G2 #127 | 0,4689369535 | 0,5000000000 | 0/135 | 100 % |

La cobertura 100 % describe esta población, no disponibilidad universal. Las matrices operacionales son 2×3 con unavailable; aquí su tercera columna es cero. Los cinco métodos conservan denominadores completos. Las métricas binarias por grupo monoclase no definidas no se convierten en ceros.

Los aciertos AFIB de RF, FCN y SVM proceden de 203; ningún método detecta las nueve AFIB de 217. FCN concentra 81/82 falsos positivos en 108. La concentración 126/135 en 203 limita la diversidad efectiva. Validation intervino en selección temporal, checkpoint FCN y parada temprana LightGBM: no es test independiente.

FCN es una referencia inspirada en Wang, no reproducción fiel de todo su estudio. SVM convergió; LightGBM seleccionó el primer máximo y terminó con un árbol, sin cambiar el criterio por su resultado desfavorable. TST solo tiene evidencia técnica; Andreotti sigue como diseño, BiLSTM/TCN pendientes y PatchTST inactivo. El fallo QRS no demuestra superioridad de G2 frente a G1+G2.

## 4. Presupuesto reconciliado y procedencia

Los topes proceden de [#95 §9](../ml/issue_95_candidatos_entorno_ritmos.md) y budget_caps del contrato #120. Se cotejaron el ledger S9, sus hashes canónicos/encadenamiento y los ledgers históricos #103/#109, sin mutarlos.

| Categoría | Consumido / máximo | Saldo nominal | Interpretación |
|---|---:|---:|---|
| Fits científicos pre-freeze, agregado | 6/36 | 30 | Agregado de las seis categorías siguientes; no sumar otra vez |
| Duración/preparación/stride | 2/6 | 4 | Dos RF históricos; saldo no reabre decisiones congeladas |
| Cribados | 4/9 | 5 | Dummy, FCN, SVM y LightGBM |
| Refinamientos | 0/6 | 6 | Solo promociones y variantes autorizadas |
| Repeticiones de finalistas | 0/4 | 4 | Si proceden; no seleccionar la mejor semilla |
| Controles por sujetos | 0/10 | 10 | Condicionados a selección y protocolo |
| RR ideal descriptivo | 0/1 | 1 | No predictor desplegable ni sustituto del gate automático |
| Smokes técnicos | 4/11 | 7 | FCN, TST, SVM y LightGBM |
| Reintentos técnicos globales | 0/2 | 2 | Subcupo dentro de once smokes, no dos extras |
| Configuraciones QRS | 1/2 | 1 | Sin autorización automática para otra configuración |
| Refits post-freeze, fuera de 36 | 0/2 | 2 | Solo receta fijada y autorización posterior |

Los seis fits son RF 5 s y RF 10 s de #103, Dummy #109, FCN #123, SVM y LightGBM #127. El RF de #109 es REUSED: cero nuevo fit. Los saldos no son fungibles, autorizaciones ni objetivos que deban agotarse.

El ledger local ml/reports/rhythm_v1/sprint09/attempts.json conserva 24 eventos y ocho intentos S9, todos RESERVED → STARTED → COMPLETED:

- issue121_xqrs_default_01: una configuración QRS.
- issue123_fcn_smoke_01 e issue123_fcn_screening_01.
- issue126_tst_smoke_01.
- issue127_svm_smoke_01 e issue127_svm_fit_01.
- issue127_lightgbm_smoke_01 e issue127_lightgbm_fit_01.

No hay reservas abiertas, FAILED, censuradas ni retries en ese ledger. COMPLETED es estado operativo: el terminal histórico QRS conserva NOT_EVALUABLE; la corrección posterior de referencias y el dictamen de calidad FAIL se leen desde #121, sin reescribir el terminal ni contar otro XQRS. El preflight RAM fallido de #126 fue previo a reserva y no consume un intento ni demuestra OOM.

| Evidencia local ignorada por Git | Identidad SHA-256 verificada |
|---|---|
| Ledger S9, attempts.json | 75ea7ccee26ce99b4752e3b419750892096844f41a7bc5537993834e26f41df3 |
| Resumen B1, campaign_results.json | 6677c24317eec6175f880cfdddf5a05208ec806a5ef786b92377d44a99786760 |
| Inventario B1, artifact_inventory.json | e16a5c986e742ddb3fbb9ce6412843e3bc295300463b7181e1ce94b34230314b |

Los dos últimos están en ml/reports/rhythm_v1/issue127_classical_v1/b1_campaign_20261018/. Se comprobaron tamaño y hash de 66/66 artefactos inventariados, los cuatro resultados B1 y su vínculo con el ledger. Los modelos se verificaron como bytes, sin deserialización. Los artefactos siguen ignored y no se incorporan al cierre.

## 5. Costes observados e interpretación

| Medida histórica persistida | FCN | SVM G2 | LightGBM G2 |
|---|---:|---:|---:|
| Fit, segundos de pared | 235,036626 | 0,934382 | 0,978917 |
| Worker supervisado, segundos | Alcance distinto | 8,643287 | 8,493308 |
| Mediana integral residente, ms | 1,066891 | 1,886637 | 2,352101 |
| p95 integral residente, ms | 1,125165 | 2,024134 | 2,546896 |

Fuente: costes de [#123](../ml/issue_123_fcn_inicial_ritmos.md) y [#127 §16.E](../ml/issue_127_svm_rbf_lightgbm_g2.md). Se leyeron resultados persistidos; no se midió de nuevo.

En #127, integral_costs_v1.json es MEASURED: diez calentamientos, cien IDs prefijados y batch 1; señal residente → identidad → G2 → transformación/predictor. Excluye acceso a disco/hash/decodificación, carga de modelo, adquisición y entrenamiento. El costs.json model-only separado mantiene PARTIALLY_MEASURED. La FCN tiene otro recorrido y campaña; históricos RF/Dummy tampoco usan un alcance idéntico. No hay speedup controlado acreditado entre todos estos tiempos.

TST solo observó un minibatch ficticio: worker 1,932491 s, supervisor 3,804360 s, pico CUDA asignado aproximadamente 1,296 GiB y RSS 1,127 GiB. No se extrapola a épocas, entrenamiento completo o horas humanas. Las medidas de memoria y los problemas NVML descritos en #126 son históricos, no disponibilidad actual certificada.

## 6. Ingeniería: implementación frente a integración

Fuente principal: [#125 §§1,7,9](../ml/issue_125_replay_mitbih_anotaciones.md), [contrato #94](../architecture/issue_94_contrato_senal_procesamiento_inferencia.md) y [diseño #107](../architecture/issue_107_replay_fc_localizacion_temporal.md).

| Componente | Estado acreditado | Límite |
|---|---|---|
| ADAPTER | IMPLEMENTED / TESTED con fixtures | Lector de desarrollo y anotaciones separadas; no prueba completa sobre señales reales |
| ANALYTIC_CONSUMER | PENDING; #125 usa ANALYTICAL_CONSUMER | Falta consumidor de reloj/ventanas independiente del canvas |
| MODEL_INFERENCE | PENDING | No inferencia de ritmos integrada en la web |
| FULL_REPLAY_INTEGRATION | PENDING; #125 usa FULL_REPLAY | Faltan casos integrales de dos fuentes, pausa, seek, velocidad, gaps y cambios |

El adaptador verifica y carga el NumPy completo del registro pedido antes de devolver un fragmento: no acredita streaming de bytes ni velocidad web. Un rechazo incompatible_input de ADC evita una entrada inválida, pero no completa el estudio de compatibilidad propia/IA.

La plataforma existente conserva adquisición, MQTT/TLS, backend, WebSocket, capturas y visualización. A0/ADC y cadencia recibida variable no equivalen a MLII/mV/360 Hz. Sin ground truth clínico propio no hay evaluación supervisada de transferencia.

[#108](../architecture/issue_108_instrumentacion_diagnostico_adquisicion.md) localizó una frontera de tiempo dominante alrededor de publish, no su causa interna ni una solución de adquisición. [#106](../ml/issue_106_generacion_ecg_sintetica.md) especificó McSharry técnico reducido, todavía sin generador implementado. Filtro visual, FC/zonas y episodios conservan procedimientos o decisiones pendientes; no se presentan como funcionalidades terminadas.

## 7. Replanificación académica y #124

La autoridad personal vigente es replanificacion_academica_issue124_s10_s11_2026-10-19.md: decisión APROBADA y aplicación documental local APLICADA. Es evidencia externa a este repositorio, no un archivo versionado aquí. Se revisaron también las adendas superiores del 19 en LEEME, maestro S9, plan aprobado y planificación general; no prevalecen sus checkpoints inferiores contradictorios del 17/18.

C4 tiene seis secciones y cuatro cuadros aprobados; termina en p.45 del PDF académico aportado. El PDF y las fuentes actuales se identificaron y conservaron en la reconciliación; esta issue no los modifica ni certifica sincronización con Overleaf. C5 conserva plantilla de Conclusiones y su inclusión comentada: no está redactado/activo. El índice de cinco secciones/siete subsecciones y 8–9 páginas es propuesta, no DoD realizada.

Reparto aprobado: C5 y C6 en S10, C7 y C8 en S11. C5 al final de S10 antes del cierre; C6 puede avanzar en paralelo. C7 recopila sus evidencias desde S10. S10-04/S11-04 conservan consolidación, validación, demostración, revisión global, tutores y cierres; no son números de issues remotas verificados.

La propuesta revisada de #124 conserva literalmente:

> La replanificación de #124 y las obligaciones trasladadas quedan documentadas y referenciadas en el seguimiento previsto para #128. Su verificación definitiva corresponde al cierre de Sprint 09.

Por tanto, #124 puede cerrarse antes de ejecutar #128 si formaliza su alcance y vincula la sucesora; no se introduce dependencia circular. Actualmente alcance remoto, vínculo C5 y cierre siguen pendientes. Retirar plantilla, estructura/incorporación, primer apartado, estados de modelos y diff/verificaciones se trasladan íntegros, no se marcan cumplidos.

Objetivos editoriales: C5 8–9, C6 7–8, C7 9–10, C8 3–4 páginas. Con blancos 46/56, el escenario 47–55 / 57–64 / 65–74 / 75–78 deja dos páginas hasta 80. Es capacidad orientativa sujeta a compilación; no ocultar evidencia esencial en anexos ni reducir discusión para encajar C5. La tutoría del 26/27 es posibilidad, no cita confirmada.

## 8. Backlog clasificado y dependencias S10/S11

La condición de gate no elimina una deuda aprobada. No se crean issues, números ni autorizaciones mediante esta tabla.

| Trabajo | Clasificación | Dependencias, recursos y aceptación | Destino / criticidad |
|---|---|---|---|
| Infraestructura, FCN, adaptador, smoke TST y SVM/LightGBM | HECHA en alcance acotado | Mantener artefactos; no repetirlos | Base conservada |
| BiLSTM y TCN | DEUDA_OBLIGATORIA; CONDICIONADA_A_GATE | Implementación/preregistro, recursos, smoke/fit autorizados; GPU exclusiva | S10 científico / alta |
| Fit científico TST | DEUDA_OBLIGATORIA; CONDICIONADA_A_GATE | Receta/runner y viabilidad de fit; smoke existente no basta para inferir duración | S10 / alta |
| Andreotti adaptado | DEUDA_OBLIGATORIA; CONDICIONADA_A_GATE | Implementar, atribución/licencias, normalización propia, smoke/fit; GPU exclusiva | S10 / alta |
| G1 y RF-G1G2 #122 | BLOQUEADA / NOT_PERFORMED | Resolver pregunta y alcance; no activar otro detector, configuración o fit por defecto | Acuerdo explícito / alta |
| Refinamientos | OPCIONAL/DEFERIBLE dentro del protocolo | Solo promociones y cupos; no agotar variantes por obligación | S10 condicionado |
| Seeds y controles de finalistas | CONDICIONADA_A_GATE; obligatorios cuando proceden | Configuración fijada, hasta dos finalistas; controles por grupos sin seleccionar con el sujeto reservado | S10 / alta |
| RF-G2_common y RR ideal | CONDICIONADA_A_GATE; RR ideal opcional | Condiciones específicas de #95/#105; no sustituir RR automático ni ranking desplegable | Sin ruta automática |
| Selección y freeze | DEUDA_OBLIGATORIA; CONDICIONADA_A_GATE | Evidencia, controles, coste, capacidad y alcance resueltos | S10 / crítica |
| Test final y posibles refits | CONDICIONADA_A_GATE | Freeze y receta/lista fijadas; autorización posterior específica; fuera de #128 | S10 si procede / crítica |
| Consumidor analítico | DEUDA_OBLIGATORIA | Reloj/ventanas independiente del canvas, continuidad y seek | S10 ingeniería / alta |
| Inferencia y Replay integral MIT-BIH/capturas | DEUDA_OBLIGATORIA; CONDICIONADA_A_GATE | Artefacto elegido por desarrollo, receta, asincronía, esperado/predicho, lotes/velocidad/gaps | S10 / alta |
| Compatibilidad A0/ADC con IA | DEUDA_OBLIGATORIA de estudio; inferencia condicionada | Perfil, derivación/calibración, reloj y calidad; sin promesa clínica | S10 / alta |
| Filtro visual OFF/ON | DEUDA_OBLIGATORIA; elección condicionada | RAW, visual y receta IA separados; no alterar benchmark | S10 producto |
| FC, extremos y zonas | DEUDA_OBLIGATORIA de evaluación; decisiones BLOQUEADAS | Guardas actuales no cubren ambos extremos; FC máxima/FN requieren aclaración; no fórmula/colores por intuición | S10 condicionado |
| Episodios | DEUDA_OBLIGATORIA de especificación; ejecución condicionada | Agrupación temporal, gaps/abstención y aceptación previas; ventanas puras no validan episodios | S10 condicionado |
| McSharry técnico mínimo | DEUDA_OBLIGATORIA diferida | CPU, RR constante, tres controles técnicos; sin clase clínica | S10 timebox / bajo freeze |
| Replay sintético | OPCIONAL/DEFERIBLE | No requisito del mínimo #106; AFIB sintética/augmentación deshabilitadas | No activar por defecto |
| Diagnóstico interno publish/intervención | CONDICIONADA_A_GATE; timebox | Evidencia #108 y repetición física pertinente; no FIFO/RTOS/hardware nuevo por iniciativa | Pendiente técnico |
| C5/C6 y evidencias C7 | DEUDA_OBLIGATORIA | Reservas humanas independientes y revisión académica | S10 / alta |
| Validación física/e2e, reproducción, regresiones y demo | DEUDA_OBLIGATORIA | Integración efectiva y permisos pertinentes; no validación clínica por una demo | S11 / alta |
| C7/C8 y coherencia global | DEUDA_OBLIGATORIA | Resultados trazables, objetivos y validación real; revisión con tutores según disponibilidad | S11 / alta |
| Sucesoras y cierres remotos | NO_VERIFICADA | Recuperar lectura y evitar duplicados antes de acciones autorizadas | Gestión pendiente |

## 9. Matriz temporal y capacidad real

Las duraciones observadas son de máquina, no horas del autor. Las estimaciones históricas conservan su procedencia y no se presentan como reserva futura confirmada.

| Trabajo | Observado / estimación documentada | Horas humanas futuras | Recursos e incertidumbre |
|---|---|---|---|
| Fits ya ejecutados | FCN/SVM/LightGBM: §5 | No deducibles de esos tiempos | No extrapolar a nuevas familias |
| Adaptador #125 | Estimación histórica 3–5 h; trabajo ya hecho | No contabilizar como remanente | No equivale a integración integral |
| Consumidor analítico | Estimación previa 8–12 h, backlog personal | No confirmadas | No incluye automáticamente toda API/inferencia |
| BiLSTM/TCN/TST/Andreotti | Fits completos pendientes sin duración observada pertinente | PENDIENTE_DE_CAPACIDAD | GPU local exclusiva por turno; ingeniería adicional |
| Seeds/controles/refinamientos | Sin medida de las ejecuciones pendientes | PENDIENTE_DE_CAPACIDAD | 7.200 s/fit y 10 GiB RSS son guardas, no estimación |
| Inferencia/Replay/perfil propio/filtro/FC/episodios | Sin estimación integral verificada | PENDIENTE_DE_CAPACIDAD | Dependencias, hardware y pruebas; incertidumbre alta |
| Generador técnico | 2–3 h históricas, backlog personal | No confirmadas | CPU; sin implementación acreditada |
| C5/C6 | 15–17 páginas objetivo, no horas | PENDIENTE_DE_CAPACIDAD | Más revisión, citas y compilación |
| C7/C8, validación y demostración | 12–14 páginas más trabajo técnico | PENDIENTE_DE_CAPACIDAD | S11 no es una semana vacía para escribir |
| #124 / #128 | Estimate=4 / objetivo ≈1 h | Horas reales NO_DOCUMENTADAS | Fechas y estimaciones no miden dedicación |

Fuentes de estimaciones: backlog histórico y adenda vigente de planificación personal, resumidos aquí para no depender de enlaces privados inexistentes en Git. Las 22 h comunicadas son esfuerzo estimado acumulado; 25–30 h/semana era hipótesis del plan, no disponibilidad confirmada.

**CAPACIDAD_FUTURA_AUTOR = NO_DOCUMENTADA.**

Quedan cuatro cribados de familia, no seis: BiLSTM, TCN, TST y Andreotti. Como escenarios condicionales, cuatro cribados + dos seeds + cinco controles de un finalista estocástico suman once fits adicionales; con dos finalistas, dieciocho, antes de refinamientos, RR ideal o refits. No son órdenes ni estimaciones de tiempo; los escenarios históricos de trece/veinte no describen el estado actual.

Para valorar el 25/10 faltan franjas concretas del autor, reservas de escritura/revisión, desglose de integración, tiempos de las familias pendientes y verificación de recursos. No se comprometen horas por multiplicar la guarda de dos horas ni por contar días nominales del sprint.

## 10. Veredicto único y medidas necesarias

VEREDICTO_FREEZE_S10 = S10_REPLAN_REQUIRED

Justificación:

1. No hay capacidad humana futura documentada para ciencia, integración y escritura.
2. Cuatro familias y los controles de finalistas siguen pendientes; los ajustes CPU breves y el smoke TST no prueban su viabilidad.
3. Consumidor, inferencia y Replay integral siguen sin completar, con coste integral humano sin desglose.
4. C5/C6 y C7/C8 están reprogramados, pero sin reservas de dedicación acreditadas.
5. G1 permanece suspendido y la comparación propia de #122 necesita resolución explícita; no puede darse por realizada mediante FCN o G2.

La integridad principal cotejada permite este dictamen; resultados adversos, acceso remoto fallido o retraso no prueban por sí solos un defecto esencial del experimento. Este veredicto no declara FROZEN ni autoriza test, entrenamiento adicional, integración o cierre administrativo.

Medidas: confirmar capacidad, desglosar y priorizar deuda, resolver la pregunta G1/#122 y formalizar el alcance académico. Si la carga no cabe, revisar explícitamente alcance o calendario antes de más ejecuciones. No eliminar familias silenciosamente ni abrir test para ahorrar tiempo.

## 11. Pendientes administrativos y condiciones de cierre

ESTADO_CIERRE_ADMINISTRATIVO = PENDIENTE

- #124: aplicar expresamente título/DoD revisados y vincular sucesora C5; la DoD original relativa a C5 no está satisfecha. Su seguimiento previsto aquí no exige haber ejecutado #128 antes de cerrar #124.
- Sucesoras C5/C6/C7/C8: verificar equivalentes y vínculos antes de crear o duplicar tareas.
- #122: acordar su resolución documentada como NOT_PERFORMED por gate fallido o una replanificación explícita; sin fit ni traslado automático.
- #127 y demás issues: integración local no certifica CLOSED remoto.
- #128: revisión del autor, validaciones del documento y eventual autorización de integración/cierre siguen pendientes.
- Milestone S9: comprobar issues abiertas y sus resoluciones; no se cierra por existir este Markdown ni por estar vencido.

El informe puede servir de cierre técnico revisable con objetivos no alcanzados. No acredita que el sprint esté formalmente finalizado ni que deba emitir un resultado favorable para cerrarse.

## 12. Comprobaciones, límites y siguiente acción

Efectuadas en esta auditoría: preflight Git; lectura de protocolos, informes y metadatos autorizados; cotejo del ledger y de 66 artefactos B1 por tamaño/hash; fuentes/configuraciones de #120/#123/#127 contra sus inventarios; sumas y métricas desde matrices agregadas; identidad como bytes del modelo histórico #85, sin cargarlo.

Precisión de alcance: se verificaron veinte fuentes de autoridad por separado y, en el cotejo automático del manifiesto B0, también se calculó SHA-256 de los bytes completos del JSON documental de asignación ml/data/splits/mitbih_original/rhythm_protocol_v1.json. Ese JSON no se parseó ni se mostraron o interpretaron asignaciones. No se abrieron señales, etiquetas científicas, índices de ventanas ni predicciones del test reservado. Esta huella documental no certifica los datos reservados ni una ausencia universal de leakage.

Las pruebas de software citadas en los informes son históricas, no reejecutadas: en particular, 586 pruebas únicas de #127 en dos pasadas no son 1.172 casos. No se ejecutaron runners, notebooks, verify-only, fit, smoke, QRS, inferencia, captura o regeneración. No hubo deserialización de modelos ni nueva evaluación científica. La auditoría no es réplica experimental.

Comprobaciones documentales de entrega: UTF-8, enlaces relativos, whitespace y diff del único Markdown autorizado; comparación de archivos protegidos y del índice Git con el preflight. No se añaden modelos, arrays, datos privados, credenciales o rutas personales. Los artefactos locales ignorados se identifican como tales y no se enlazan como si estuvieran disponibles en GitHub.

Fuentes de contraste complementarias: [construcción #103](../ml/issue_103_dataset_desarrollo_ritmos.md), [referencias #109](../ml/issue_109_referencias_iniciales_cierre.md), [método publicado #105](../ml/issue_105_metodos_publicados_comparacion_propia.md), [latidos #85](../ml/issue_85_modelos_clasicos_ecg.md) y los antecedentes [S07](cierreSprint07.md)/[S08](cierreSprint08.md). Sus estados antiguos conservan fecha y no se copian como estado S9 actual.

**Pendiente de evidencia:** capacidad por franjas, desglose de pendientes, recursos de campañas futuras, lectura remota y vínculos de sucesoras.

**Pendiente de autorización:** cambios remotos, integración Git/PR y cierres. Los nuevos experimentos o evaluación final requerirán sus gates y autorización específica posterior.

Siguiente acción: el autor revisa este informe y su diff; después se formalizan alcance/dependencias y una programación compatible con capacidad comprobada. No se hace stage, commit, push, PR ni cierre en esta tarea.
