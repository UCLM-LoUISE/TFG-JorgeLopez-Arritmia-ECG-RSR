# E4-A · Resultados del estudio de cadencia de V3

Se conserva el salto de 10 s: ninguna candidata satisface conjuntamente la regla congelada de retraso, errores, cobertura y coste. Los compromisos observados se detallan sin ajustar el umbral ni introducir tolerancias posteriores.

Campaña terminada: `2026-11-04T20:28:12.412226+00:00`. Rama `feat/estudio-cadencia-afib-e4`, base `826bb7e2c7c71dad4bdacc7b03d9fa6517b8004b` (PR #162; E3 integrada). Protocolo y selección congelados antes de los nuevos forwards; SHA-256 del manifiesto: `b46926d0edbe7d1d2121b6f4c2878bb0d26cffcf4d868c6396dfd32b55f21550`. Documento generado exclusivamente desde la campaña completada y su auditoría de cierre, sin reevaluar ni entrenar el modelo.

**Incidencia conservada:** la campaña inicial se interrumpió y el diario original no se borró. Su registro `run-failed.json` conserva estados de salida `COMPLETED: 3337; UNAVAILABLE: 2`, tipo `RuntimeError` y motivo `Campaign stopped without retry after preserved result: e4_operation_failed_journal_terminal_unavailable`. La reanudación técnica requirió una enmienda explícita, conciliación del diario y exclusión de todas las ventanas ya observadas, incluidos sus fallos; no se repitieron para reemplazar errores por aciertos. El cierre siguiente incluye las salidas no disponibles, reservas incompletas y tiempos conservados. La incidencia no se interpreta como un fallo científico de clasificación ni como un resultado N.

La enmienda técnica `cc468bcdba1e86284a187e239ff0542f193843395c21e1faec3ec30a314ca5d1` conserva selección, métricas, pesos y umbral. Solo añade una espera SQLite de 5 s en el conector del ejecutor y elimina lectores simultáneos del diario durante la ejecución; no aumenta el timeout del cliente (8 s) ni del RPC (30 s). La contención SQLite se reprodujo como mecanismo compatible, pero la excepción original completa no quedó registrada y no se presenta como una causa demostrada. La evidencia inicial permanece en `attempt-01-preserved/`; [la continuación técnica](e4_cadencia_continuacion_tecnica.md) documenta las ventanas ya consumidas, el cierre explícito de una reserva huérfana sin miembros y la continuación sin repetir ninguno de los soportes intentados.

**Interpretación:** macro-F1 y errores de ventana proceden de inferencia real offline. Los retrasos de episodio, la cola y la disponibilidad en el reloj de la señal son **simulaciones a velocidad 1× con costes offline medidos**. No se midieron transporte, recepción ni pintado del navegador. Validation fue reutilizada para desarrollar V3; no es test independiente ni validación clínica.

## Alcance ejecutado y conservación del sistema

Se evaluó el mismo ensemble de tres CNN 1D C1, semillas 42/43/44, con contexto de 10 s, CPU/FP32 y preparación congelada. Los scores AFIB se promedian de forma uniforme; se decide AFIB si el score es estrictamente mayor que `0.21533401574318606`. La igualdad produce N. No se usa argmax ni una votación temporal. No se modificaron pesos, entrenamiento, umbral, FC/R-R, FC visual a 1 s, mosaico, demostraciones E2, anchos de visualización 5/8/10/20 s ni política productiva 10/10. El adaptador E4 no representa una sesión de la aplicación ni amplía sus permisos.

| Política | Contexto | Salto | Ventanas validation | Ventanas train diagnósticas |
| --- | --- | --- | --- | --- |
| 10/10 | 10 s | 10 s | 1440 | 23 |
| 10/2 | 10 s | 2 s | 7184 | 101 |
| 10/1 | 10 s | 1 s | 14368 | 199 |

La población principal contiene 8 registros y 8 participantes: 108, 116, 118, 203, 209, 212, 217, 233. Hay 45 episodios AFIB, 44 con inicio observado, distribuidos en 2 participantes. Los registros con AFIB no contienen N anotado; los errores sobre N y la detección de AFIB pertenecen a grupos diferentes. Los casos train 100/210/201/202 se presentan aparte y no deciden la recomendación. 201 y 202 comparten participante. No se abrieron señales ni anotaciones del test reservado o de registros excluidos.

| Registro | Partición | Grupo | Rango original | Canal |
| --- | --- | --- | --- | --- |
| 108 | validation | mitdb_subject_108 | [0,000, 1805,556) s | MLII |
| 116 | validation | mitdb_subject_116 | [0,000, 1805,556) s | MLII |
| 118 | validation | mitdb_subject_118 | [0,000, 1805,556) s | MLII |
| 203 | validation | mitdb_subject_203 | [0,000, 1805,556) s | MLII |
| 209 | validation | mitdb_subject_209 | [0,000, 1805,556) s | MLII |
| 212 | validation | mitdb_subject_212 | [0,000, 1805,556) s | MLII |
| 217 | validation | mitdb_subject_217 | [0,000, 1805,556) s | MLII |
| 233 | validation | mitdb_subject_233 | [0,000, 1805,556) s | MLII |
| 100 | train | mitdb_subject_100 | [10,000, 50,000) s | MLII |
| 210 | train | mitdb_subject_210 | [1120,000, 1160,000) s | MLII |
| 201 | train | mitdb_subject_201_202 | [450,000, 550,000) s | MLII |
| 202 | train | mitdb_subject_201_202 | [1120,000, 1175,000) s | MLII |

## Ventanas: clasificación N/AFIB y cobertura efectiva

Las matrices usan filas de referencia `[N, AFIB]` y columnas de predicción `[N, AFIB]`. Solo puntúan ventanas íntegramente anotadas N o AFIB. Las mixtas y los ritmos NOD/AFL/P/otros/desconocidos se conservan como tales; no se convierten en N. A mayor solapamiento cambian el número y la composición de ventanas: macro-F1 es descriptiva y no decide por sí sola. No son tres evaluaciones independientes.

| Política | Matriz [[TN, FP], [FN, TP]] | Macro-F1 | Precisión AFIB | Sensibilidad AFIB | Especificidad | Exactitud |
| --- | --- | --- | --- | --- | --- | --- |
| 10/10 | [[991, 28], [11, 124]] | 0,9224 | 81,58 % | 91,85 % | 97,25 % | 96,62 % |
| 10/2 | [[4957, 141], [72, 602]] | 0,9143 | 81,02 % | 89,32 % | 97,23 % | 96,31 % |
| 10/1 | [[9915, 287], [147, 1201]] | 0,9128 | 80,71 % | 89,09 % | 97,19 % | 96,24 % |

| Política | Completas previstas | Clasificadas (todas) | Puras N/AFIB elegibles | Puras puntuadas | Cobertura elegible | Estados |
| --- | --- | --- | --- | --- | --- | --- |
| 10/10 | 1440 | 1440 | 1154 | 1154 | 100,00 % | COMPLETED: 1440 |
| 10/2 | 7184 | 7183 | 5773 | 5772 | 99,98 % | COMPLETED: 7183; UNAVAILABLE: 1 |
| 10/1 | 14368 | 14366 | 11552 | 11550 | 99,98 % | COMPLETED: 14366; UNAVAILABLE: 2 |

| Referencia de ventana | 10/10 | 10/2 | 10/1 |
| --- | --- | --- | --- |
| AFIB | 135 | 674 | 1348 |
| AFL | 30 | 147 | 293 |
| MIXED | 127 | 619 | 1235 |
| N | 1019 | 5099 | 10204 |
| P | 125 | 626 | 1251 |
| SVTA | 4 | 19 | 37 |

| Política | UNAVAILABLE (aquí fallos técnicos) | Respuestas con estado FAILED/ERROR | Faltantes | Pendientes | No clasificadas |
| --- | --- | --- | --- | --- | --- |
| 10/10 | 0 | 0 | 0 | 0 | 0 |
| 10/2 | 1 | 0 | 0 | 0 | 1 |
| 10/1 | 2 | 0 | 0 | 0 | 2 |

El evaluador agrupa las respuestas `UNAVAILABLE` en el campo técnico `abstained`; en esta campaña son fallos técnicos, no abstenciones por baja confianza. El cero en `FAILED/ERROR` describe los códigos de las respuestas, no ausencia de fallos: el diario conserva dos operaciones `FAILED`. Una de esas ventanas también pertenece a la política 10/2, donde se conserva como no disponible.

Los soportes y fracciones de cada ventana mixta permanecen en `evaluation.json → by_split → policies → records → window_rows → reference`; las muestras o episodios difíciles no se eliminaron después de ver las predicciones. La cola final incompleta se excluye sin padding. Se obtiene restando el `end_tick` de la última ventana al final autorizado del rango: en cada registro de validation quedan 5,555556 / 1,555556 / 0,555556 s para los saltos 10 / 2 / 1 s; en 202 quedan 5 / 1 / 0 s y en los otros diagnósticos, 0 s. No se atribuyen al JSON campos adicionales de resumen de cola que el evaluador no emite.

## Episodios: nuevas activaciones, positivos previos y retrasos

Una activación nueva requiere que una salida AFIB se haga disponible durante el episodio, que su ventana solape ese episodio y que el estado anterior no sea AFIB. Un positivo ya activo antes del inicio no recibe retraso cero. **«Sin nueva activación» no equivale automáticamente a falso negativo**: puede coexistir un estado AFIB previo. Los falsos negativos de ventana están en las matrices y las muestras AFIB con N o sin salida están en la evaluación temporal. El análisis conserva episodios cortos, omitidos, tardíos y censurados.

| Política | Episodios | Inicios observados | Nueva activación dentro | Sin nueva: positivo previo | Sin nueva: sin positivo previo | Tardíos (subconjunto) | Censura final |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 10/10 | 45 | 44 | 14 | 21 | 10 | 2 | 1 |
| 10/2 | 45 | 44 | 21 | 15 | 9 | 6 | 1 |
| 10/1 | 45 | 44 | 22 | 14 | 9 | 10 | 1 |

| Política | Inicios observados con retraso | p50 simulado (s) | p95 simulado (s) | Máximo simulado (s) | Inicios observados sin nueva activación |
| --- | --- | --- | --- | --- | --- |
| 10/10 | 13 | 15,860 | 37,706 | 50,615 | 31 |
| 10/2 | 20 | 7,016 | 21,944 | 152,708 | 24 |
| 10/1 | 21 | 6,835 | 12,588 | 149,708 | 23 |

Las distribuciones anteriores condicionan a los episodios con nueva activación dentro del intervalo; el denominador completo y las omisiones se muestran al lado. La disponibilidad combina el final causal de la ventana, espera FIFO simulada y duración medida offline. Ningún resultado representa latencia clínica medida.

| Candidata frente a 10/10 | Pares con detección en ambas | Ganados | Perdidos | p50 reducción simulada (s) | p95 reducción (s) | Pares que empeoran | Otros criterios deteriorados (campo JSON) | Decisión congelada |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 10/2 | 13 | 7 | 0 | 7,999 | 30,397 | 0 | temporal_coverage, eligible_window_coverage, false_alert_runs_on_n | keep_10s_reference |
| 10/1 | 13 | 8 | 0 | 8,006 | 30,798 | 1 | temporal_coverage, eligible_window_coverage, false_alert_runs_on_n | keep_10s_reference |

Reducción positiva significa menor retraso para la candidata. La regla exige que mejore la mediana de los pares y que ninguno empeore, además de conservar cobertura, omisiones y falsos avisos/carga N. No se sustituyen episodios perdidos por una media más favorable de los detectados.

En 10/1 empeora el episodio `217:316518:321324`, observado entre 879,217 y 892,567 s: el retraso simulado pasa de 1,062862 a 8,042069 s, un aumento de 6,979207 s. El criterio de pares del evaluador lo rechaza. Su campo `deterioration` enumera por separado cobertura, omisiones y falsos avisos; no es una lista exhaustiva de todos los motivos para descartar una candidata.

**10/2: episodios ganados/perdidos.** Ganados: `203:110710:183892`, `203:38291:96818`, `217:284647:289435`, `217:298753:300578`, `217:326545:330618`, `217:350868:368756`, `217:378125:379457`. Perdidos: ninguno.

**10/1: episodios ganados/perdidos.** Ganados: `203:110710:183892`, `203:38291:96818`, `203:415623:432952`, `217:284647:289435`, `217:298753:300578`, `217:326545:330618`, `217:350868:368756`, `217:378125:379457`. Perdidos: ninguno.

### Inventario completo de episodios de validation

| Registro e intervalo observado | Condición | 10/10 | 10/2 | 10/1 |
| --- | --- | --- | --- | --- |
| 203 [0,039, 46,358) s | inicio no observado/desconocido | 10,200 s | 10,200 s | 10,200 s |
| 203 [47,656, 91,758) s | inicio observado | sin nueva; AFIB previo | sin nueva; AFIB previo | sin nueva; AFIB previo |
| 203 [93,339, 105,103) s | inicio observado | sin nueva; AFIB previo | sin nueva; AFIB previo | sin nueva; AFIB previo |
| 203 [106,364, 268,939) s | inicio observado | sin nueva; AFIB previo | 9,870 s | 9,870 s |
| 203 [270,319, 301,492) s | inicio observado | sin nueva; AFIB previo | sin nueva; AFIB previo | sin nueva; AFIB previo |
| 203 [302,997, 303,592) s | <10 s | sin nueva; AFIB previo | sin nueva; AFIB previo | sin nueva; AFIB previo |
| 203 [307,528, 510,811) s | inicio observado | sin nueva; AFIB previo | 152,708 s | 149,708 s |
| 203 [512,094, 641,200) s | inicio observado | 18,142 s | 10,143 s | 10,143 s |
| 203 [642,794, 667,381) s | inicio observado | 17,447 s | 9,441 s | 9,441 s |
| 203 [671,139, 710,008) s | inicio observado | 29,100 s | 9,098 s | 9,098 s |
| 203 [711,172, 741,303) s | inicio observado | 19,066 s | 15,062 s | 10,063 s |
| 203 [742,839, 757,961) s | inicio observado | sin nueva; AFIB previo | sin nueva; AFIB previo | sin nueva; AFIB previo |
| 203 [1076,125, 1125,875) s | inicio observado | sin nueva; AFIB previo | sin nueva; AFIB previo | sin nueva; AFIB previo |
| 203 [1127,031, 1148,083) s | inicio observado | sin nueva; AFIB previo | sin nueva; AFIB previo | sin nueva; AFIB previo |
| 203 [1149,458, 1152,822) s | <10 s | sin nueva; AFIB previo | sin nueva; AFIB previo | sin nueva; AFIB previo |
| 203 [1154,508, 1202,644) s | inicio observado | sin nueva; AFIB previo | sin nueva; AFIB previo | 1,728 s |
| 203 [1203,958, 1496,833) s | inicio observado | sin nueva; AFIB previo | sin nueva; AFIB previo | sin nueva; AFIB previo |
| 203 [1498,033, 1605,422) s | inicio observado | 12,203 s | 6,200 s | 6,200 s |
| 203 [1607,806, 1638,203) s | inicio observado | 22,434 s | 2,434 s | 2,434 s |
| 203 [1639,625, 1696,108) s | inicio observado | 50,615 s | 4,625 s | 3,623 s |
| 203 [1697,647, 1805,556) s | censura final | 12,588 s | 12,588 s | 12,588 s |
| 217 [186,742, 188,794) s | <10 s | sin nueva | tardía: 5,503 s | tardía: 4,503 s |
| 217 [262,106, 266,603) s | <10 s | tardía: 8,144 s | tardía: 8,144 s | tardía: 7,144 s |
| 217 [437,656, 440,881) s | <10 s | sin nueva; AFIB previo | sin nueva; AFIB previo | sin nueva; AFIB previo |
| 217 [460,147, 464,008) s | <10 s | sin nueva | sin nueva | sin nueva |
| 217 [476,403, 478,947) s | <10 s | sin nueva | sin nueva | tardía: 4,844 s |
| 217 [790,686, 803,986) s | inicio observado | sin nueva; AFIB previo | 5,589 s | 4,573 s |
| 217 [807,272, 820,272) s | inicio observado | sin nueva; AFIB previo | sin nueva; AFIB previo | sin nueva; AFIB previo |
| 217 [829,869, 834,939) s | <10 s | sin nueva; AFIB previo | 2,377 s | 1,377 s |
| 217 [838,786, 848,992) s | inicio observado | sin nueva | sin nueva | sin nueva |
| 217 [853,597, 859,311) s | <10 s | sin nueva | sin nueva | sin nueva |
| 217 [879,217, 892,567) s | inicio observado | 1,063 s | 1,063 s | 8,042 s |
| 217 [907,069, 918,383) s | inicio observado | tardía: 13,178 s | 9,179 s | 8,185 s |
| 217 [924,731, 948,244) s | inicio observado | sin nueva; AFIB previo | sin nueva; AFIB previo | sin nueva; AFIB previo |
| 217 [950,753, 960,953) s | inicio observado | 9,527 s | 3,501 s | 3,501 s |
| 217 [965,461, 972,075) s | <10 s | sin nueva; AFIB previo | sin nueva; AFIB previo | sin nueva; AFIB previo |
| 217 [974,633, 1024,322) s | inicio observado | sin nueva; AFIB previo | 9,626 s | 9,626 s |
| 217 [1030,150, 1047,106) s | inicio observado | 10,111 s | 2,105 s | 2,105 s |
| 217 [1050,347, 1054,047) s | <10 s | sin nueva | 1,937 s | 1,937 s |
| 217 [1058,097, 1074,092) s | inicio observado | 12,183 s | 6,168 s | 5,172 s |
| 217 [1086,317, 1088,628) s | <10 s | sin nueva; AFIB previo | tardía: 3,944 s | tardía: 3,944 s |
| 217 [1091,161, 1098,558) s | <10 s | sin nueva; AFIB previo | sin nueva; AFIB previo | sin nueva; AFIB previo |
| 217 [1199,844, 1203,022) s | <10 s | sin nueva | sin nueva | sin nueva |
| 217 [1272,031, 1275,931) s | <10 s | sin nueva | sin nueva | sin nueva |
| 217 [1344,425, 1365,272) s | inicio observado | 15,860 s | 7,831 s | 6,835 s |

Las filas cuyo inicio no se observó se conservan, pero no forman parte de la distribución de retraso de inicio ni de las comparaciones emparejadas de onset. Los tiempos son simulados; «sin nueva» sigue la definición anterior y no asigna una etiqueta clínica al participante.

## Tiempo común: cobertura, falsos avisos y oscilaciones

Se muestreó el estado en los segundos enteros originales de cada rango, con idéntico denominador entre políticas. Los recuentos son **puntos de la rejilla de 1 s**, no una integración temporal exacta. El estado solo se aplica después de su disponibilidad y caduca con la siguiente respuesta, `disponibilidad + salto + 8 s` o el final del rango. Calentamiento, fallo y falta de análisis permanecen no disponibles; no son N.

| Política | Puntos comunes | Cobertura | Puntos N | AFIB predicha durante N | Carga positiva N | Rachas falsas N | Rachas por hora N muestreada | Cambios N↔AFIB |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 10/10 | 14448 | 99,39 % | 10605 | 314 | 2,96 % | 26 | 8,826 | 158 |
| 10/2 | 14448 | 99,38 % | 10605 | 312 | 2,94 % | 68 | 23,083 | 464 |
| 10/1 | 14448 | 99,38 % | 10605 | 313 | 2,95 % | 106 | 35,983 | 644 |

| Política | Puntos AFIB anotada | AFIB con N predicha | AFIB sin salida | AFIB con N o sin salida | Sin salida, todas las referencias |
| --- | --- | --- | --- | --- | --- |
| 10/10 | 1705 | 257 | 10 | 267 | 88 |
| 10/2 | 1705 | 272 | 10 | 282 | 90 |
| 10/1 | 1705 | 274 | 10 | 284 | 90 |

Un falso aviso es una racha contigua de puntos con referencia N y estado AFIB, no cada ventana solapada positiva. La tasa usa horas N del denominador común. No se introdujeron histéresis, votación temporal, alarmas nuevas ni selección de fragmentos con buen resultado.

### Resultados por participante de validation

| Participante | Registro | Política | Soporte puro N/AFIB | [[TN,FP],[FN,TP]] | Macro-F1 con ambas clases | Cobertura | AFIB sobre N | Rachas falsas N | AFIB negativa/no disponible | Nuevas/episodios |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| mitdb_subject_108 | 108 | 10/10 | 179/0 | [[174, 5], [0, 0]] | — (una clase o ninguna) | 99,39 % | 50 | 4 | 0 | 0/0 |
| mitdb_subject_108 | 108 | 10/2 | 897/0 | [[880, 17], [0, 0]] | — (una clase o ninguna) | 99,39 % | 33 | 10 | 0 | 0/0 |
| mitdb_subject_108 | 108 | 10/1 | 1795/0 | [[1758, 37], [0, 0]] | — (una clase o ninguna) | 99,39 % | 37 | 17 | 0 | 0/0 |
| mitdb_subject_116 | 116 | 10/10 | 179/0 | [[173, 6], [0, 0]] | — (una clase o ninguna) | 99,39 % | 60 | 5 | 0 | 0/0 |
| mitdb_subject_116 | 116 | 10/2 | 897/0 | [[854, 42], [0, 0]] | — (una clase o ninguna) | 99,28 % | 84 | 19 | 0 | 0/0 |
| mitdb_subject_116 | 116 | 10/1 | 1795/0 | [[1709, 84], [0, 0]] | — (una clase o ninguna) | 99,28 % | 84 | 37 | 0 | 0/0 |
| mitdb_subject_118 | 118 | 10/10 | 179/0 | [[179, 0], [0, 0]] | — (una clase o ninguna) | 99,39 % | 0 | 0 | 0 | 0/0 |
| mitdb_subject_118 | 118 | 10/2 | 897/0 | [[894, 3], [0, 0]] | — (una clase o ninguna) | 99,39 % | 6 | 1 | 0 | 0/0 |
| mitdb_subject_118 | 118 | 10/1 | 1795/0 | [[1790, 5], [0, 0]] | — (una clase o ninguna) | 99,39 % | 5 | 1 | 0 | 0/0 |
| mitdb_subject_203 | 203 | 10/10 | 0/126 | [[0, 0], [11, 115]] | — (una clase o ninguna) | 99,39 % | 0 | 0 | 170 | 9/21 |
| mitdb_subject_203 | 203 | 10/2 | 0/630 | [[0, 0], [65, 565]] | — (una clase o ninguna) | 99,39 % | 0 | 0 | 185 | 11/21 |
| mitdb_subject_203 | 203 | 10/1 | 0/1260 | [[0, 0], [128, 1132]] | — (una clase o ninguna) | 99,39 % | 0 | 0 | 187 | 12/21 |
| mitdb_subject_209 | 209 | 10/10 | 161/0 | [[161, 0], [0, 0]] | — (una clase o ninguna) | 99,39 % | 29 | 3 | 0 | 0/0 |
| mitdb_subject_209 | 209 | 10/2 | 800/0 | [[795, 5], [0, 0]] | — (una clase o ninguna) | 99,39 % | 36 | 8 | 0 | 0/0 |
| mitdb_subject_209 | 209 | 10/1 | 1603/0 | [[1589, 14], [0, 0]] | — (una clase o ninguna) | 99,39 % | 34 | 10 | 0 | 0/0 |
| mitdb_subject_212 | 212 | 10/10 | 179/0 | [[179, 0], [0, 0]] | — (una clase o ninguna) | 99,39 % | 0 | 0 | 0 | 0/0 |
| mitdb_subject_212 | 212 | 10/2 | 897/0 | [[897, 0], [0, 0]] | — (una clase o ninguna) | 99,39 % | 0 | 0 | 0 | 0/0 |
| mitdb_subject_212 | 212 | 10/1 | 1795/0 | [[1795, 0], [0, 0]] | — (una clase o ninguna) | 99,39 % | 0 | 0 | 0 | 0/0 |
| mitdb_subject_217 | 217 | 10/10 | 0/9 | [[0, 0], [0, 9]] | — (una clase o ninguna) | 99,39 % | 0 | 0 | 97 | 5/24 |
| mitdb_subject_217 | 217 | 10/2 | 0/44 | [[0, 0], [7, 37]] | — (una clase o ninguna) | 99,39 % | 0 | 0 | 97 | 10/24 |
| mitdb_subject_217 | 217 | 10/1 | 0/88 | [[0, 0], [19, 69]] | — (una clase o ninguna) | 99,39 % | 0 | 0 | 97 | 10/24 |
| mitdb_subject_233 | 233 | 10/10 | 142/0 | [[125, 17], [0, 0]] | — (una clase o ninguna) | 99,39 % | 175 | 14 | 0 | 0/0 |
| mitdb_subject_233 | 233 | 10/2 | 711/0 | [[637, 74], [0, 0]] | — (una clase o ninguna) | 99,39 % | 153 | 30 | 0 | 0/0 |
| mitdb_subject_233 | 233 | 10/1 | 1421/0 | [[1274, 147], [0, 0]] | — (una clase o ninguna) | 99,39 % | 153 | 41 | 0 | 0/0 |

La tabla no ofrece macro-F1 como comparación binaria cuando solo hay una clase puntuada: muestra sus soportes y matriz y marca la métrica con «—». El evaluador conserva en el JSON la convención fija de dos clases con F1=0 para la ausente; por ejemplo, N perfecta sin AFIB genera macro-F1=0,5, lo que no significa que el clasificador falle la mitad de los casos ni evalúe AFIB en ese participante. Las matrices y soportes por registro/grupo permanecen completos en el informe técnico. No se calculan intervalos de confianza sobre ventanas solapadas ni se aumenta artificialmente el tamaño muestral.

## Casos train de demostración: diagnóstico separado

| Registro | Política | Rango | Ventanas | Referencias | [[TN,FP],[FN,TP]] | Macro-F1 descriptiva | Nuevas/episodios |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 100 | 10/10 | [10,000, 50,000) s | 4 | N: 4 | [[4, 0], [0, 0]] | — (una clase) | 0/0 |
| 210 | 10/10 | [1120,000, 1160,000) s | 4 | AFIB: 4 | [[0, 0], [0, 4]] | — (una clase) | 1/1 |
| 201 | 10/10 | [450,000, 550,000) s | 10 | AFIB: 3; MIXED: 3; N: 4 | [[4, 0], [0, 3]] | 1,0000 | 1/1 |
| 202 | 10/10 | [1120,000, 1175,000) s | 5 | MIXED: 2; N: 3 | [[1, 2], [0, 0]] | — (una clase) | 0/1 |
| 100 | 10/2 | [10,000, 50,000) s | 16 | N: 16 | [[16, 0], [0, 0]] | — (una clase) | 0/0 |
| 210 | 10/2 | [1120,000, 1160,000) s | 16 | AFIB: 16 | [[0, 0], [0, 16]] | — (una clase) | 1/1 |
| 201 | 10/2 | [450,000, 550,000) s | 46 | AFIB: 14; MIXED: 14; N: 18 | [[18, 0], [0, 14]] | 1,0000 | 1/1 |
| 202 | 10/2 | [1120,000, 1175,000) s | 23 | AFIB: 2; MIXED: 10; N: 11 | [[5, 6], [0, 2]] | 0,5125 | 0/1 |
| 100 | 10/1 | [10,000, 50,000) s | 31 | N: 31 | [[31, 0], [0, 0]] | — (una clase) | 0/0 |
| 210 | 10/1 | [1120,000, 1160,000) s | 31 | AFIB: 31 | [[0, 0], [0, 31]] | — (una clase) | 1/1 |
| 201 | 10/1 | [450,000, 550,000) s | 91 | AFIB: 27; MIXED: 29; N: 35 | [[35, 0], [0, 27]] | 1,0000 | 1/1 |
| 202 | 10/1 | [1120,000, 1175,000) s | 46 | AFIB: 5; MIXED: 20; N: 21 | [[9, 12], [0, 5]] | 0,5273 | 0/1 |

100 es el control N; 210 aporta un tramo AFIB ya presente al inicio de su recorte. 201 contiene N→AFIB→NOD→N y 202 contiene N→AFIB→N. Las demostraciones E2 y sus cortes originales no se modifican. Los fallos se conservan; estos controles de train no constituyen test nuevo ni pueden justificar cambiar la política.

Se omite la macro-F1 binaria en las filas con una sola clase puntuada, con la misma convención de presentación que en la tabla por participante. Los valores de la convención fija de dos clases permanecen en el JSON; no se han cambiado las matrices ni los resultados del evaluador.

**Registro 201.**

| Política | Episodio observado | Retraso simulado (s) | Retraso nominal de rejilla (s) | AFIB previo | Tardía | Referencia posterior | Nueva recuperación N simulada (s) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 10/10 | 201 [477,264, 514,078) s | 12,990 | 12,736111 | no | no | NOD | no aplicable |
| 10/2 | 201 [477,264, 514,078) s | 4,991 | 4,736111 | no | no | NOD | no aplicable |
| 10/1 | 201 [477,264, 514,078) s | 4,991 | 4,736111 | no | no | NOD | no aplicable |

**Registro 202.**

| Política | Episodio observado | Retraso simulado (s) | Retraso nominal de rejilla (s) | AFIB previo | Tardía | Referencia posterior | Nueva recuperación N simulada (s) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 10/10 | 202 [1142,606, 1157,839) s | — | — | sí | no | N | — |
| 10/2 | 202 [1142,606, 1157,839) s | — | — | sí | no | N | — |
| 10/1 | 202 [1142,606, 1157,839) s | — | — | sí | no | N | — |

En 201, 10/10 **reproduce el valor histórico de 12,736111 s** para la diferencia entre final nominal de la primera ventana con nueva activación e inicio anotado. El retraso reconstruido incluyendo el coste de esta campaña es 12,989910 s. El primer valor corresponde al reloj de la señal y el segundo es simulado; ninguno es una medición clínica extremo a extremo. AFIB→NOD permanece una transición a NOD, no una recuperación normal.

## Coste: mediciones offline y simulación de llegada a 1×

Las etapas siguientes se midieron sobre las ventanas únicas completadas, incluidas validation y train diagnóstico; las repeticiones técnicas se informan aparte. Los miembros se ejecutaron secuencialmente, no en paralelo, con cuatro hilos Torch y uno interop, CPU y FP32. La operación completa incluye comprobaciones de autoridad, preparación, diario persistente, tres miembros y combinación. Excluye lectura RAW, espera de cola, transporte y navegador. Su sobrecoste no se atribuye exclusivamente a la CNN ni al backend productivo.

| Etapa medida offline | n | p50 (ms) | p95 (ms) | Máximo (ms) |
| --- | --- | --- | --- | --- |
| Preparación | 14565 | 1,428 | 2,354 | 3,827 |
| Miembro C1, semilla 42 | 14565 | 7,532 | 8,563 | 61,769 |
| Miembro C1, semilla 43 | 14565 | 7,499 | 8,534 | 36,988 |
| Miembro C1, semilla 44 | 14565 | 7,483 | 8,535 | 29,968 |
| Inferencia residente: tres miembros | 14565 | 22,632 | 25,066 | 78,589 |
| Combinación de scores | 14565 | 0,054 | 0,071 | 0,204 |
| Operación E4 completa | 14565 | 239,581 | 265,794 | 518,126 |

**Operaciones no completadas: coste y estado conservados.** No forman parte de los cuantiles de inferencia completa anteriores, pero su duración registrada sí entra en la simulación de servicio y sus salidas se tratan como no disponibles.

| Registro | Ventana | Estado | Motivo | Miembros intentados según salida | Duración registrada (s) | Duraciones de miembro registradas |
| --- | --- | --- | --- | --- | --- | --- |
| 116 | [1087,000, 1097,000) s | UNAVAILABLE | e4_operation_failed | 2 | 0,165 | 2 |
| 116 | [1542,000, 1552,000) s | UNAVAILABLE | e4_operation_failed_journal_terminal_unavailable | 0 | 0,053 | 0 |

| Magnitud | Valor | Método / alcance |
| --- | --- | --- |
| Pared acumulada de las dos fases activas | 3601,184 s | sum of two measured execution phases; excludes diagnosis/repair pause |
| Tiempo desde inicio hasta final | 4137,523 s | Incluye pausa de diagnóstico y reparación; diferencia de fechas UTC |
| Pared de continuación | 2816,430 s | Reloj local de la segunda fase |
| CPU de continuación | 3942,724 s | continuation process only; first-process total CPU unavailable |
| CPU/pared de continuación | 1,400 núcleos equivalentes | Promedio solo del segundo proceso; no utilización global del equipo |
| CPU total del primer proceso | no disponible | No se reconstruye a partir de una muestra ni se inventa un total acumulado |
| RSS observado del primer proceso | 721,8 MiB | Muestra puntual preservada; NO es pico |
| Pico RSS del primer proceso | no disponible | La muestra puntual no acredita el máximo |
| Pico RSS de continuación | 787,8 MiB | Linux getrusage RUSAGE_SELF high water mark, continuation process only |
| Carga fría fase 1 | 2,904 s | Una carga por proceso; excluye hash inicial del freeze y apertura del diario |
| Carga fría fase 2 | 2,736 s | Una carga por proceso; excluye hash inicial del freeze y apertura del diario |
| CPU de carga fría de continuación | 3,182 s | time.process_time; n=1 en el segundo proceso |

Los costes por operación incluyen observaciones de ambas fases. La espera SQLite cambió de 0 a 5 s en la continuación; por ello no se atribuye toda diferencia temporal a la CNN o a una cadencia. Los errores iniciales siguen formando parte del análisis y el tiempo de reparación no se oculta: se informa separado de la ejecución activa. Las dos cargas frías son observaciones de procesos distintos, no una distribución estable ni una prueba de carga. La CPU global y el pico global de toda la campaña no están disponibles.

El pico RSS acreditado procede del máximo de `getrusage`, no de un único muestreo instantáneo. No incluye el consumo de los servicios habituales ni acredita memoria o CPU necesarias en otro equipo. Los modelos ya estaban residentes para las operaciones de la tabla; la primera ejecución puede incluir calentamiento de kernels. No se oculta esa primera operación ni se repiten casos por obtener un tiempo alto.

### Repeticiones técnicas prefijadas

Se ejecutaron 48 operaciones adicionales reales: seis sobre `[10,20)` s por registro de validation, en orden fijo `10,2,1,1,2,10`, con 16 observaciones por etiqueta. La etiqueta identifica el turno de medida; **no es una carga concurrente de esa cadencia ni mide una cola real**. El tensor y la decisión deben coincidir, y logits/scores respetar las tolerancias congeladas; la auditoría verificó las repeticiones completadas sin efectuar forwards adicionales. Los estados no completados se conservan, no se reintentan para sustituirlos.

| Etiqueta | Salidas | Completadas (n cuantiles) | Operación p50 (ms) | p95 (ms) | Máximo (ms) | Inferencia residente p50 (ms) | p95 (ms) | Miembros intentados según salidas |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 10/10 | 16 | 16 | 239,247 | 252,495 | 258,089 | 22,569 | 23,674 | 48 |
| 10/2 | 16 | 16 | 240,140 | 253,736 | 262,765 | 22,694 | 23,779 | 48 |
| 10/1 | 16 | 16 | 241,435 | 255,997 | 263,926 | 23,009 | 23,503 | 48 |

### Cola y coste reconstruidos por política

Se simularon llegadas a 1× desde la frontera causal, un trabajador activo y ocho pendientes. El timeout cliente comienza al despachar, a los 8 s; el RPC mantiene 30 s. STOP/timeout/pérdida de proceso invalidan la sesión y las respuestas posteriores no se aceptan. La última ventana completa puede finalizar tras EOF para registrar tardanza; la evaluación temporal termina en el límite del alcance. Este resultado no acredita una sesión web densa real.

| Política | Ventanas validation | Servicio medido p50 (ms) | p95 (ms) | Suma servicio reutilizado (s) | Máx. pendientes simulado | Espera p95 simulada (s) | Sesiones terminadas | Estados simulados | Tardías ignoradas |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 10/10 | 1440 | 240,302 | 265,921 | 350,204 | 0 | 0,000 | 0 | DELIVERED: 1440 | 0 |
| 10/2 | 7184 | 239,432 | 265,835 | 1742,371 | 0 | 0,000 | 0 | DELIVERED: 7183; UNAVAILABLE: 1 | 0 |
| 10/1 | 14368 | 239,374 | 265,803 | 3483,037 | 0 | 0,000 | 0 | DELIVERED: 14366; UNAVAILABLE: 2 | 0 |

Las sumas por política reutilizan las medidas de las mismas ventanas y no son tres campañas nuevas. Los factores teóricos de frecuencia son 5× y 10× frente a 10/10; no se presentan como factores de CPU medidos. Un timeout, descarte o una cola grande se conserva; no se aumentaron límites para ocultarlos.

La simulación reproduce el coste registrado de cada ventana y las dos salidas no disponibles, pero **no simula la pausa humana de reparación** como una sesión clínica continua. No puede interpretarse como disponibilidad del sistema durante toda la duración de pared de la campaña.

En todas las ventanas MIT-BIH ejecutadas, la auditoría acreditó que frontera observada, frontera requerida y final de ventana coinciden. La reconstrucción de llegada usa ese final verificado. Esta igualdad no se extrapola al ADC: su cierre puede exigir una muestra posterior y no se evaluaron políticas densas sobre el dispositivo.

## Dispositivo archivado: compatibilidad y preparación, sin clasificación

Se auditó exclusivamente la captura archivada `ml/data/real/processed/issue108_subject01/issue108_I3/samples.csv`, SHA-256 `a77d7c12153041697e6ed3a316fc769934f51bac94bc64b07aeeb420f55cc2c2`. Tiene 32887 muestras y 0 discontinuidades registradas por la guardia; se prepararon 17 intervalos prefijados no solapados. Estados: prepared: 17. Máximo búfer: 1890 muestras. Se preservan milisegundos del reloj original del dispositivo, sin reinterpretarlos como ticks de 360 Hz.

| Medida técnica ADC | n | p50 | p95 | Máximo | Interpretación |
| --- | --- | --- | --- | --- | --- |
| Preparación | 17 | 1,499 | 1,772 | 1,773 | ms de pared local medidos |
| Espera de cierre en archivo | 17 | 2,000 | 7,000 | 7,000 | ms observados en reloj archivado; no latencia MQTT medida |

Forwards de dispositivo: **0**. No se ejecutaron políticas ADC solapadas ni MQTT físico. Sin anotaciones independientes no se informa sensibilidad, especificidad, macro-F1 o retraso clínico del dispositivo. La continuidad y preparación correctas no demuestran clasificación clínica correcta.

## Contabilidad y comprobaciones de cierre

| Concepto | Ejecutado / comprobado |
| --- | --- |
| Oportunidades MIT-BIH de las tres políticas | 23315 |
| Ventanas únicas | 14567 |
| Reutilizaciones para comparación 10/10 y 10/2 | 8748 |
| Reutilizaciones de scores completos | 8747 |
| Reutilizaciones de estados no disponibles | 1 |
| Operaciones técnicas repetidas con salida conservada | 48 |
| Operaciones ensemble reservadas | 14615 |
| Invocaciones de miembros reservadas | 43841 |
| Miembros intentados según salidas únicas y repetidas | 43841 |
| Estados de ensembles en diario | COMPLETED: 14613; FAILED: 2 |
| Salidas únicas no disponibles | 2 |
| Techo autorizado de ensembles / miembros | 18000 / 54000 |
| Margen no consumido de ensembles | 3385 |
| Paridades exactas con tensor de producción | 1511 |
| Archivos congelados comprobados | 256 |
| Archivos protegidos comprobados | 203 |
| Conciliación de diario | PASS |
| Identidad, fuente y alcance | PASS |
| Hashes de salidas | PASS |
| Decisión recomputada desde scores, sin inferencia | PASS |

Una reutilización identifica la misma ventana, fuente, canal, reloj, tensor, preparación y miembros; no añade una inferencia ni una medida de latencia. Las reservas se conservan ante fallo o interrupción. El margen de presupuesto restante no implica permiso para repetir automáticamente la campaña. El ejecutor E4 utiliza autorización y diario propios y no consume operaciones en los diarios E2.

Las 8748 oportunidades reutilizadas contienen 8747 scores completos y 1 estado no disponible. Reutilizar ese estado no fabrica un score ni transforma el fallo en N; su pérdida de cobertura permanece en cada política que contiene la misma ventana.

| Pruebas conservadas | Resultado | Registro privado |
| --- | --- | --- |
| Fixtures E4: fuentes, causalidad, presupuesto, preparación, simulador y métricas | 60 superadas | `private/e4-cadencia-afib/tests-prefreeze-final.log` |
| Regresión de preparación existente | 22 superadas | `private/e4-cadencia-afib/regression-preparation.log` |
| Continuación técnica: conservación, reservas y exclusión de soportes intentados | 12 superadas | `private/e4-cadencia-afib/tests-recovery.log` |

Total de comprobaciones automatizadas registradas: **94 pruebas superadas**. Las tres suites se ejecutaron antes de sus fases de inferencia correspondientes; sus logs se conservan.

Tras completar la campaña se volvió a ejecutar conjuntamente la suite E4: **72 pruebas superadas** en `private/e4-cadencia-afib/tests-final-e4.log`. Es una repetición de las 60 pruebas iniciales más las 12 de recuperación, no 72 pruebas adicionales a las 94 anteriores.

Las pruebas usan fixtures artificiales y no consumen forwards del modelo entrenado. No se ejecutan suites web completas como prueba de una cadencia productiva nueva: el frontend/backend permanecen protegidos y E4-A no cambia su política. Las comprobaciones de cierre son de lectura; no entrenan ni vuelven a predecir.

## Limitaciones y decisión para E4-B

Se conserva el salto de 10 s: ninguna candidata satisface conjuntamente la regla congelada de retraso, errores, cobertura y coste. Los compromisos observados se detallan sin ajustar el umbral ni introducir tolerancias posteriores.

- Validation se reutilizó durante desarrollo y selección de V3: estos resultados no estiman rendimiento en test independiente, pacientes nuevos ni práctica clínica.
- Hay ocho participantes, pero AFIB se concentra en dos. Los errores sobre N y AFIB proceden de grupos distintos, y los casos 201/202 comparten sujeto y son train. No se compensó esta limitación abriendo test.
- Las ventanas solapadas están correlacionadas. Ni su mayor número ni una macro-F1 mayor prueban mejora independiente, superioridad clínica o una duración óptima de 10 s.
- El umbral y los pesos no se tocaron. No se añadieron histéresis, calibración, ensemble de otros modelos ni explicaciones que alteren las decisiones.
- La temporización de episodios y colas es simulada usando duración offline de E4, incluida la sobrecarga de sus guardas/diario. No incluye coste de transporte ni pintado.
- Las repeticiones tienen n=16 por etiqueta y cada carga fría es una observación de un proceso. No son una prueba de resistencia del servicio ni una campaña de adquisición en directo.
- Los puntos de la rejilla temporal no son duración integrada exacta. Positivos preexistentes, estados no disponibles, episodios cortos y censura permanecen separados.
- La auditoría ADC no evalúa eficacia N/AFIB ni política densa del dispositivo; no hay nuevas adquisiciones humanas.

La interrupción añade una limitación operativa: los cuantiles reúnen dos fases con distinto tiempo de espera del diario. Los dos errores no se corrigieron repitiendo sus ventanas. La CPU y el pico RSS globales no pueden recuperarse; se informa la continuación y la muestra puntual del primer proceso con su alcance real.

E4-B requeriría, si se autoriza: una identidad y autorización de política explícitas; acumuladores solapados con conservación de contexto, fuente, época y reloj; nuevas cuotas por sesión; adaptación de paginación y descartes; pruebas reales del flujo frontend→backend→worker, STOP y respuestas tardías; medición de transporte y pintado; y revisión de histórico/resaltado para evitar duplicar episodios. Nada de ello se activa en E4-A. La aplicación sigue usando 10/10.

## Reproducción, figuras y archivos

El protocolo versionable es [e4_cadencia_protocolo.md](e4_cadencia_protocolo.md). El código reproducible está en `scripts/e4_cadencia.py`, `scripts/e4_figuras.py` y `ml/src/rhythm/e4_{sources,runtime,evaluation}.py`; las pruebas están en `ml/tests/test_e4_*.py`. Los pesos y datos autorizados deben existir localmente y conservar sus hashes; un clon sin estos artefactos no puede fabricar resultados equivalentes.

```bash
# Solo en una copia limpia autorizada con datos/pesos idénticos y sin campaña E4 anterior.
.venv-ritmos/bin/python -B scripts/e4_cadencia.py freeze
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_e4_*.py' -v
.venv-ritmos/bin/python -B scripts/e4_cadencia.py run
.venv-ritmos/bin/python -B scripts/e4_cadencia.py report
```

El ejecutor conserva una ruta de salida fija: la reproducción completa exige una copia de trabajo autorizada sin diario E4 previo, no renombrar o borrar el diario de esta campaña. En el directorio ya ejecutado, `freeze` y `run` rechazan sobrescritura o reinicio automático, y `report` protege los artefactos finales. Estos comandos documentan la secuencia de reproducción; no deben ejecutarse otra vez para ocultar fallos o cambiar selección. La verificación privada de cierre puede leerse o repetirse sin inferencia mediante `.venv-ritmos/bin/python -B private/e4-cadencia-afib/verify_completed.py`.

La campaña de esta entrega siguió además la continuación documentada, cuyo código está en `scripts/e4_reanudar.py`. Sus comprobaciones son específicas de la evidencia inicial preservada: no es un mecanismo genérico para reintentar fallos o reiniciar presupuestos. La secuencia usada tras preservar y conciliar la interrupción fue:

```bash
.venv-ritmos/bin/python -B scripts/e4_reanudar.py freeze
.venv-ritmos/bin/python -B scripts/e4_reanudar.py run
.venv-ritmos/bin/python -B private/e4-cadencia-afib/verify_completed.py
.venv-ritmos/bin/python -B scripts/e4_reanudar.py report
```

La última verificación genera el registro de cierre mediante la redirección controlada a `closure-verification.json` usada por el responsable de la ejecución. No se sobrescriben ni eliminan los registros anteriores. Reproducibilidad numérica de entradas/decisiones no significa que una contención transitoria o los tiempos de pared deban repetirse exactamente.

| Figura local para memoria | SVG | PNG |
| --- | --- | --- |
| Recorrido 201: N→AFIB→NOD→N, ventanas y disponibilidad | [SVG](../../artifacts/tfg/latencia_afib_e4/01_tiempo_201.svg) | [PNG](../../artifacts/tfg/latencia_afib_e4/01_tiempo_201.png) |
| Episodios AFIB, activaciones nuevas y omisiones | [SVG](../../artifacts/tfg/latencia_afib_e4/02_episodios_incluidos.svg) | [PNG](../../artifacts/tfg/latencia_afib_e4/02_episodios_incluidos.png) |
| Errores, cobertura temporal y falsos avisos | [SVG](../../artifacts/tfg/latencia_afib_e4/03_errores_cobertura.svg) | [PNG](../../artifacts/tfg/latencia_afib_e4/03_errores_cobertura.png) |
| Costes medidos offline y colas simuladas | [SVG](../../artifacts/tfg/latencia_afib_e4/04_coste_y_cola.svg) | [PNG](../../artifacts/tfg/latencia_afib_e4/04_coste_y_cola.png) |
| Matrices N/AFIB sobre ventanas puras | [SVG](../../artifacts/tfg/latencia_afib_e4/05_matrices_confusion.svg) | [PNG](../../artifacts/tfg/latencia_afib_e4/05_matrices_confusion.png) |

Las figuras y su guía quedan en `artifacts/tfg/latencia_afib_e4/`, fuera de Git; los enlaces anteriores son locales y no se resolverán en un clon sin regenerarlas. No se depositan CSV ni JSON en esa carpeta visual. `private/e4-cadencia-afib/` conserva freeze, autorización, diario, predicciones y repeticiones individuales, evaluación completa, auditoría de dispositivo, logs y verificación de cierre; no se incorpora al repositorio. Los documentos y scripts sí están preparados para revisión.

La revisión visual final ajustó únicamente la disposición de las figuras 03/04/05: espacio para leyendas, etiquetas «0» en cola y separación de cabeceras. El código científico congelado y los resultados no se modificaron. Los seis originales se preservan en `private/e4-cadencia-afib/figures-original/`; `figures-presentation-manifest.json` vincula sus hashes con los seis finales y el auxiliar privado de presentación. Las instrucciones para reproducir esta disposición local están en `private/e4-cadencia-afib/figure_layout_reproduction.txt`. La figura 02 debe mostrarse a página completa o como anexo por su inventario de 45 episodios.

Identidades de cierre: verificador `83700b967fe0dfa41c06bdc035c4177c875dd7917cea75330880b6dc2f0fe4f3`; predicciones `3a91a3dacb22b6f52fd4eca7d2ba4452ff5283f3f4763bf2f605bb80ecc2a63f`; repeticiones `e339b1c1a13ef672f36dfe4e76b9f1abc979b69e40f829ec603945ae93fd2ebe`; evaluación `8c593e222e4a72627b9c93157896ad3079be28d65903a86285ad4329713029af`. El informe no crea commits, push, PR ni merge. La situación final de Git y de los servicios habituales se comprueba y comunica por separado antes de la entrega.
