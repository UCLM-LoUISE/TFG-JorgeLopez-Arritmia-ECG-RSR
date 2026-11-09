# E4-C3 · Evaluación ampliada de V3 en registros completos de desarrollo

Evaluación ampliada de los registros de desarrollo de MIT-BIH, con entrenamiento
y validación analizados por separado. Campaña del 09/11/2026; base conservada
`13f985903ed7378aa4e5237aa24f8dd2b0c87c3e`, rama
`experiment/contextos-multiescala-e4c`.

**En la validación pareada ampliada, 10 s obtiene la mayor Macro-F1 y menos falsos
positivos.** 7 s recupera un soporte AFIB adicional en términos netos, con once
falsos positivos más; 5 s reduce el coste de cómputo, pero empeora ambas tasas de
error frente a 10 s. Son resultados de desarrollo sobre solo dos participantes
con AFIB, no una demostración clínica ni una estimación poblacional independiente.
La aplicación mantiene sus perfiles y opción inicial, sin cambios.

Este informe procede de las filas individuales y de una auditoría independiente.
Las definiciones prospectivas permanecen en
[e4c3_protocolo_analisis.md](e4c3_protocolo_analisis.md), y la procedencia en
[e4c3_auditoria_procedencia.md](e4c3_auditoria_procedencia.md).

## Alcance, modelo y ejecución

Se analizaron MLII en mV a 360 Hz de MIT-BIH Arrhythmia Database original 1.0.0.
Cada registro tiene 650.000 muestras, equivalentes a 1.805,555556 s. Las fuentes,
particiones, referencias y trabajos se congelaron antes del primer forward;
SHA-256 del protocolo:
`4a9dd610d65c16f04b47ef2d55daff63d6e5607376e65407777110c4a8e7d72a`.

| Partición | Registros / participantes | Participantes N / AFIB | Duración disponible | Soportes comunes + iniciales 5 s |
| --- | --- | --- | --- | --- |
| Validación principal | 8 / 8 | 6 / 2 | 14.444,444444 s | 8.640 + 8 |
| Entrenamiento, diagnóstico | 28 / 27 | 26 / 3 | 50.555,555556 s | 30.240 + 28 |

Validación: 108, 116, 118, 203, 209, 212, 217 y 233. Entrenamiento: 100, 103,
106, 109, 112, 113, 115, 117, 119, 121, 122, 123, 124, 200, 201, 202, 205, 207,
208, 210, 214, 215, 220, 222, 223, 228, 230 y 234. 201 y 202 conservan un mismo
participante, con relojes y episodios separados. Los reservados y excluidos no
se abrieron; sus identidades solo figuran en la auditoría de metadatos.

Se conserva V3: tres C1 de semillas 42, 43 y 44, checkpoints originales, CPU/FP32,
modo evaluación sin gradientes, media `math.fsum(scores_AFIB)/3`, umbral
`0.21533401574318606`, comparación estricta `>` y empate N. Las entradas reales
son 1.800, 2.520 y 3.600 muestras. Se prepara cada soporte independientemente,
sin rellenar, estirar, filtrar el registro completo ni normalizar con futuro.
5/7 s transfieren pesos entrenados con 10 s; no son modelos entrenados
específicamente para esas duraciones.

La campaña completó **38.922 ensembles / 116.766 invocaciones de miembros**:
6 ensembles de paridad y 38.916 de evaluación. Fallidos, interrumpidos,
pendientes y reutilizados: **0**. El techo independiente era 40.000 / 120.000;
quedan 1.078 / 3.234 unidades sin utilizar. Validación se ejecutó antes que
entrenamiento. El orden de longitudes rota de manera determinista, fijada antes
de ver resultados. No se reentrenó ni se ajustó ninguna decisión.

La rejilla común termina en 10, 15, …, 1.805 s; quedan 0,555556 s sin un nuevo
soporte completo. La unión de los soportes de 10 s cubre [0,1.805), la de 7 s
[3,1.805), y 5 s cubre [0,1.805) al añadir su primer [0,5). Las duraciones
solapadas no se suman como si fueran horas independientes. El estado publicado
comienza al primer cierre: 10 s para 10/5 y 7/5, 5 s para 5/5. 10/10 deriva
sus cierres 10, 20, …, 1.800 s del mismo archivo de resultados y conserva el
último estado hasta EOF; la cola no se rellena ni genera otra inferencia.

## Resultado principal: validación pareada

La cohorte contiene **2.316 instantes idénticos por longitud: 2.043 N y 273 AFIB,
8 participantes**. Exige referencia pura e igual en los tres soportes. La
selección depende de la referencia planificada, nunca de que el modelo acierte.
Cobertura técnica: 100 % en las tres longitudes; no hay ausencias por clase.
Por ello coinciden aquí las métricas operativas y las condicionadas a respuesta.
Las matrices conservan la columna «no disponible», aunque sea cero.

| Entrada | TN | FP | FN | TP | Macro-F1 operativa | Sensibilidad AFIB | Precisión AFIB | N correcto / N |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 5 s | 1970 | 73 | 32 | 241 | 0,89758 | 88,28 % | 76,75 % | 96,43 % |
| 7 s | 1982 | 61 | 26 | 247 | 0,91439 | 90,48 % | 80,19 % | 97,01 % |
| 10 s | 1993 | 50 | 27 | 246 | 0,92286 | 90,11 % | 83,11 % | 97,55 % |

| Entrada | F1 N | F1 AFIB | ROC-AUC | Average precision |
| --- | --- | --- | --- | --- |
| 5 s | 0,97404 | 0,82112 | 0,98207 | 0,92154 |
| 7 s | 0,97852 | 0,85026 | 0,98686 | 0,94089 |
| 10 s | 0,98105 | 0,86467 | 0,99072 | 0,94811 |

ROC-AUC y AP se calculan con los 2.316 scores disponibles, con empates tratados
como grupos. AP es la suma escalonada precisión × incremento de sensibilidad,
no área trapezoidal. No se utiliza ninguna curva para seleccionar otro umbral.
«N correcto / N» coincide con la especificidad binaria en esta ejecución sin
ausencias; la definición operativa general cuenta las ausencias como falta de
acierto y las conserva separadas de los FN/FP convencionales.

Comparación contra 10 s, con los mismos instantes:

| Alternativa | Δ Macro-F1 (pp) | Δ sensibilidad (pp) | Δ precisión (pp) | Errores de 10 s corregidos | Errores nuevos |
| --- | --- | --- | --- | --- | --- |
| 5 s | -2,528 | -1,832 | -6,357 | 32 | 60 |
| 7 s | -0,847 | 0,366 | -2,913 | 18 | 28 |

7 s reduce los FN de 27 a 26, pero sube los FP de 50 a 61. 5 s sube los FN a
32 y los FP a 73. Los errores corregidos y nuevos son cambios individuales,
no nuevas personas ni episodios independientes. Una ventaja en un caso no
acredita una mejora global.

## Participantes, 203/217 e influencia

Ningún participante de validación contiene ambos ritmos binarios: seis aportan
N y los otros dos, AFIB/otros ritmos. No se puede separar plenamente la
información de ritmo de otras características asociadas a cada participante.
Una Macro-F1 binaria individual se muestra como «no estimable» cuando falta
una clase; no se promedian valores artificiales de registros monoclase.

| Registro | Soportes N / AFIB | FP 5 / 7 / 10 s | FN 5 / 7 / 10 s |
| --- | --- | --- | --- |
| 108 | 359 / 0 | 8 / 8 / 6 | 0 / 0 / 0 |
| 116 | 359 / 0 | 30 / 17 / 13 | 0 / 0 / 0 |
| 118 | 359 / 0 | 1 / 0 / 1 | 0 / 0 / 0 |
| 203 | 0 / 255 | 0 / 0 / 0 | 27 / 22 / 24 |
| 209 | 323 / 0 | 1 / 2 / 1 | 0 / 0 / 0 |
| 212 | 359 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 217 | 0 / 18 | 0 / 0 / 0 | 5 / 4 / 3 |
| 233 | 284 / 0 | 33 / 34 / 29 | 0 / 0 / 0 |

| Registro AFIB | Sensibilidad 5 s | Sensibilidad 7 s | Sensibilidad 10 s |
| --- | --- | --- | --- |
| 203 | 89,41 % | 91,37 % | 90,59 % |
| 217 | 72,22 % | 77,78 % | 83,33 % |

203 aporta 255 de los 273 soportes AFIB; 217 aporta solo 18. En 203, 7 s reduce
dos FN frente a 10 s; en 217 añade uno. La sensibilidad agrupada oculta parte
de esa diferencia entre participantes.

La matriz ponderada asigna a cada uno de los ocho participantes peso total
1/8 y a cada soporte de ese participante peso 1/(8 × n). Se calculan las
métricas sobre la matriz ponderada; no se promedian F1 individuales.

| Entrada | Macro-F1 ponderada | Sensibilidad AFIB ponderada |
| --- | --- | --- |
| 5 s | 0,89530 | 80,82 % |
| 7 s | 0,91436 | 84,58 % |
| 10 s | 0,92851 | 86,96 % |

En las ocho retiradas de un participante del resumen archivado, 10 s conserva
la mayor Macro-F1. Esto es **análisis de influencia**, no LOPO ni validación
cruzada: no hay reentrenamiento. Al retirar 203 quedan solo 18 soportes AFIB;
las Macro-F1 de 5/7/10 s pasan a 0,61529 / 0,64247 / 0,67416. La dependencia
de tan pocos participantes impide una afirmación poblacional sólida. No se
calculan p-valores ni bootstrap de ventanas correlacionadas.

## Cohortes propias y referencias ajenas a la tarea binaria

Las cohortes puras propias sobre finales comunes cambian de composición:

| Entrada | N | AFIB | Puros propios | Macro-F1 | Mixtos | Otros ritmos puros | Referencia incompleta |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 5 s | 2079 | 303 | 2382 | 0,89892 | 152 | 346 | 0 |
| 7 s | 2064 | 292 | 2356 | 0,91304 | 195 | 329 | 0 |
| 10 s | 2043 | 273 | 2316 | 0,92286 | 239 | 317 | 8 |

Estas cifras no sustituyen la comparación pareada. El primer soporte 5/5 se
conserva aparte; la tabla técnica `operational_pure_with_initial5` permite
consultar el recorrido operativo completo con su denominador propio.

Ejemplos exhaustivos de categorías no binarias puras presentes en validación:

| Referencia | Salidas AFIB / soportes, 5 s | 7 s | 10 s |
| --- | --- | --- | --- |
| (AFL | 60 / 61 (98,36 %) | 58 / 59 (98,31 %) | 59 / 59 (100,00 %) |
| (B | 0 / 2 (0,00 %) | no hay soportes puros | no hay soportes puros |
| (P | 115 / 272 (42,28 %) | 145 / 261 (55,56 %) | 111 / 251 (44,22 %) |
| (SVTA | 10 / 11 (90,91 %) | 8 / 9 (88,89 %) | 6 / 7 (85,71 %) |

AFL, ritmo estimulado `(P`, bigeminismo `(B` y SVTA permanecen fuera de la matriz
N/AFIB y dentro de la cronología. Una salida N sobre esas referencias no las
convierte en ritmo normal. Las tablas técnicas conservan también cada categoría
mixta y desconocida, sin suprimir casos por su resultado.

## Episodios y falsas salidas: cronología ideal simulada

La decisión se sitúa al **cierre del soporte**, sin tiempos de procesamiento,
transporte, cola o navegador. Esta disponibilidad ideal es una simulación offline,
no latencia clínica ni medición de la web. La salida se sostiene hasta el
siguiente cierre previsto o EOF. Una ausencia obligaría a estado no disponible,
sin arrastrar una predicción anterior.

Hay **45 episodios AFIB anotados**, 21 en 203 y 24 en 217. Uno queda censurado
por el final del registro; ninguno por el principio. Se conserva cada episodio
corto o sin respuesta. Respuesta AFIB durante el episodio, estado AFIB previo
y nueva activación N/no disponible → AFIB son conceptos diferentes:

| Perfil segmento/salto | Con / sin respuesta | Con nueva activación | Ya AFIB antes | Solo respuesta posterior | Mediana / p95 hasta respuesta (s) |
| --- | --- | --- | --- | --- | --- |
| 10/10 | 30 / 15 | 14 | 30 | 4 | 6,351 / 17,591 |
| 10/5 | 32 / 13 | 18 | 27 | 4 | 3,850 / 12,272 |
| 7/5 | 33 / 12 | 21 | 27 | 4 | 4,314 / 10,918 |
| 5/5 | 33 / 12 | 24 | 27 | 7 | 3,875 / 8,198 |

Los retrasos se resumen únicamente entre quienes recibieron respuesta y deben
leerse junto a los episodios omitidos. No son medianas de los 45 episodios. La
observación posterior se limita al horizonte prefijado de 10 s, recortado ante
el siguiente episodio AFIB o EOF. Una respuesta solo posterior no se acredita
como detección durante el episodio.

En 10/5, 203 recibe respuesta en 20/21 episodios y 217 en 12/24. En 7/5 y 5/5
las cifras son 20/21 y 13/24. El aumento agregado de un episodio con respuesta
no elimina la concentración de omisiones en 217. El perfil 10/10 es un
subanálisis de cierres ya calculados, sin nuevas inferencias ni ejecución web.

Denominador de falsas activaciones: **2,946476080 horas anotadas N**. Se incluye
calentamiento, cuya falta de respuesta explica la indisponibilidad temporal
aunque todas las operaciones previstas completasen correctamente.

| Perfil | Activaciones nuevas | Por hora N | Estado AFIB sobre N (s) | Sin salida sobre N (s) | Rachas falsas | Mediana / p95 de racha (s) |
| --- | --- | --- | --- | --- | --- | --- |
| 10/10 | 25 | 8,485 | 312,919 | 58,828 | 27 | 10,000 / 27,000 |
| 10/5 | 38 | 12,897 | 274,281 | 58,828 | 40 | 5,000 / 15,500 |
| 7/5 | 42 | 14,254 | 339,458 | 58,828 | 49 | 5,000 / 16,000 |
| 5/5 | 56 | 19,006 | 391,253 | 28,828 | 63 | 5,000 / 14,522 |

Una racha puede empezar al entrar en N con AFIB ya publicada desde otro ritmo;
no equivale necesariamente a una nueva activación. Esas entradas arrastradas
son 2 / 2 / 7 / 7 para 10/10, 10/5, 7/5 y 5/5. Se conservan sus referencias
previas y sus duraciones. No se aplicó histéresis, persistencia ni suavizado.

## Diagnóstico separado de entrenamiento

La cohorte pareada de entrenamiento contiene **8.364 instantes: 7.798 N y
566 AFIB, 28 registros y 27 participantes**. Su cobertura es 100 %.

| Entrada | Macro-F1 train | FP / FN train | Sensibilidad train | Precisión AFIB train | Macro-F1 validación |
| --- | --- | --- | --- | --- | --- |
| 5 s | 0,89234 | 278 / 0 | 100,00 % | 67,06 % | 0,89758 |
| 7 s | 0,89458 | 271 / 0 | 100,00 % | 67,62 % | 0,91439 |
| 10 s | 0,89458 | 271 / 0 | 100,00 % | 67,62 % | 0,92286 |

Diferencias train − validación, conservando sus poblaciones diferentes:

| Entrada | Δ Macro-F1 (pp) | Δ sensibilidad (pp) | Δ FP (recuentos) | Δ cobertura (pp) |
| --- | --- | --- | --- | --- |
| 5 s | -0,524 | 11,722 | 205 | 0,000 |
| 7 s | -1,981 | 9,524 | 210 | 0,000 |
| 10 s | -2,828 | 9,890 | 221 | 0,000 |

Los FP son recuentos sobre distintos tamaños de muestra; su diferencia no
estima por sí sola una diferencia de tasa. La Macro-F1 train inferior no descarta sobreajuste: cambia la prevalencia y la
dificultad, la sensibilidad AFIB de entrenamiento es 100 % y la precisión se
reduce por sus falsos positivos. No existe una Macro-F1 conjunta de los 36
registros presentada como generalización.

El cruce con los `train_ids` de los tres miembros acredita 4.165 soportes
históricos exactos de 10 s. Los resultados puros de 10 s se separan así:

| Soportes de 10 s en entrenamiento | N / AFIB | FP / FN | Macro-F1 |
| --- | --- | --- | --- |
| 4.165 históricos exactos | 3883 / 282 | 131 / 0 | 0,89718 |
| 4.199 puros restantes del mismo conjunto de participantes | 3915 / 284 | 140 / 0 | 0,89203 |

5 y 7 s tienen cero coincidencias exactas con soportes entrenados de 10 s,
pero proceden de los mismos participantes: no son una validación externa ni
una partición de sujetos nuevos. El cruce identifica fuente, canal, unidades,
frecuencia y límites; no presume igualdad de tensores preparados por el mero
solapamiento temporal.

La auditoría histórica encontró que los checkpoints se seleccionaron con
validación, al igual que arquitectura y decisiones posteriores del ensemble y
umbral. En las tres curvas auténticas, continuar después del checkpoint elegido
reduce la pérdida train mientras empeora validación. Por ejemplo, en semilla 42
la pérdida train pasa de 0,01984 a 0,00435 y la pérdida val de 0,70206 a 1,32598;
en semillas 43/44 también sube la pérdida val y cae la Macro-F1. Son indicios
compatibles con sobreajuste o inestabilidad tardía, no una explicación causal
completa. Las métricas individuales históricas con argmax no se mezclan con
las del ensemble al umbral fijo.

Los IDs, hashes y procedencia disponibles no revelaron una fuga bloqueante entre
participantes; no descartan derivados semánticos no documentados. La línea
histórica Kaggle de latidos fue distinta de los tres C1 finales. Ampliar la
validación ya utilizada no borra la selección previa ni la convierte en test.

## Fidelidad al piloto y cambio de muestra

Se localizaron **240/240 soportes exactos del piloto** dentro de la campaña.
La auditoría separada confirmó fuente, tensor, preparación, checkpoints,
logits/scores y decisiones; máxima diferencia observada de score: 0. Los
62 instantes pareados históricos se conservaron, con 51 N y 11 AFIB:

| Entrada | Macro-F1 piloto, mismos 62 instantes | Macro-F1 validación ampliada, 2.316 instantes |
| --- | --- | --- |
| 5 s | 0,94038 | 0,89758 |
| 7 s | 0,97134 | 0,91439 |
| 10 s | 0,94038 | 0,92286 |

Las cifras del piloto son idénticas al reconstruir esos mismos soportes con
E4-C3. El menor rendimiento observado en la evaluación ampliada y el cambio
de orden entre 7 y 10 s corresponden a otra muestra, no a un deterioro causado
por modificar el modelo.

Cuatro referencias históricas de [0,10) —108, 116, 118 y 212— conservaban
explícitamente el tramo inicial `None`; E4-C3 lo expresa como falta de cobertura.
Hay 236 coincidencias literales y 240 semánticas. Esa normalización documental
se comprobó contra los intervalos congelados, sin mirar el acierto ni rellenar
con N: las cuatro ventanas siguen fuera de la cohorte pura. Los 62 instantes
pareados y sus métricas no cambiaron. Se conservan las revisiones del auditor
y las representaciones originales; no se modificó E4-C1.

## Coste medido, separado de la cronología ideal

CPU/FP32, batch 1, cuatro hilos intraoperador y un hilo entre operadores. Cada
inferencia medida suma los tres forwards más softmax, no el servicio HTTP.
El total instrumentado incluye proyección, preparación, controles e invocaciones,
además de los hooks de persistencia SQLite; no representa cómputo puro de red.
No se mezclan tiempos del piloto, de E4-C2 ni de caché histórica. Los seis
controles de paridad quedan fuera de estas tablas; no se descartan valores
extremos ni se hacen pasadas adicionales para mejorar el benchmark.

| Partición | Entrada | n tiempos | Preparación med / p95 (ms) | Ensemble med / p95 (ms) | Total med / p95 (ms) |
| --- | --- | --- | --- | --- | --- |
| Validación | 5 s | 2880 | 4,908 / 5,366 | 15,868 / 17,892 | 26,388 / 29,504 |
| Validación | 7 s | 2880 | 5,057 / 5,547 | 18,577 / 20,801 | 29,346 / 32,660 |
| Validación | 10 s | 2880 | 5,117 / 5,656 | 22,312 / 24,878 | 33,282 / 36,874 |
| Entrenamiento | 5 s | 10080 | 4,892 / 5,213 | 15,676 / 17,389 | 26,127 / 28,724 |
| Entrenamiento | 7 s | 10080 | 5,064 / 5,399 | 18,358 / 20,152 | 29,033 / 31,668 |
| Entrenamiento | 10 s | 10080 | 5,132 / 5,490 | 22,075 / 24,086 | 32,969 / 35,803 |

Reducir duración reduce cómputo en esta CPU, pero los milisegundos de ejecución
no incluyen el ECG que debe llegar antes del cierre. La duración de contexto y
el salto no deben confundirse con latencia de diagnóstico. El coste de carga
y lectura del registro se conserva en los recibos correspondientes, fuera de
la suma de forwards. No se extrapola este benchmark a adquisición física,
latencia web ni equipamiento sanitario.

## Verificación y reproducción sin nuevas inferencias

La suite E4-C3 suma **130 pruebas artificiales: 114 antes de inferir y 16 del
contraste específico del piloto antes de su auditoría final**. No son 130
pruebas de eficacia. La revisión independiente de resultados realizó
**3.871.373 comprobaciones, cero discrepancias**, reconstruyendo planificación,
contabilidad, matrices, métricas, participantes, costes y cronología sin importar
el predictor ni los módulos productores de métricas. La auditoría de piloto
confirmó 240/240 soportes. Su alcance científico y los límites de procedencia
siguen siendo los descritos arriba.

Evidencias privadas conservadas en `private/e4c3-mitbih-completo/`:
`protocol.json`, `freeze-receipt.json`, `inventory.json`, `campaign.sqlite3`,
`results.jsonl`, `analysis/summary.json`, `analysis/temporal.json`,
`analysis/rows.jsonl`, `analysis/training-overlap.json`, `independent-audit.json`
y `pilot-audit.json`. No incluyen una autorización para volver a inferir.

**Errata del ejemplo prospectivo:** donde el documento congelado muestra
`protocolo.json`, el nombre real es **`protocol.json`**. El documento congelado
se conserva sin alterar; los comandos de reproducción siguientes usan la ruta
real. Esta errata no afectó al manifiesto ejecutado, su hash, las métricas ni
los límites de consumo.

Desde la raíz del repositorio, para recalcular en destinos nuevos:

```bash
.venv-ritmos/bin/python -m ml.src.rhythm.e4c3_analysis \
  --manifest private/e4c3-mitbih-completo/protocol.json \
  --results private/e4c3-mitbih-completo/results.jsonl \
  --pilot-results private/e4c1-longitudes/analysis/pilot-results.jsonl \
  --output-dir private/e4c3-mitbih-completo/reproduction-analysis

.venv-ritmos/bin/python ml/scripts/e4c3_training_overlap.py \
  --analysis-dir private/e4c3-mitbih-completo/reproduction-analysis \
  --output private/e4c3-mitbih-completo/reproduction-analysis/training-overlap.json

.venv-ritmos/bin/python ml/scripts/e4c3_audit_results.py \
  --campaign private/e4c3-mitbih-completo \
  --analysis private/e4c3-mitbih-completo/reproduction-analysis \
  --output private/e4c3-mitbih-completo/reproduction-independent-audit.json

MPLCONFIGDIR=/tmp/e4c3-mpl-reproduction .venv-ritmos/bin/python \
  ml/scripts/e4c3_render_report.py \
  --analysis private/e4c3-mitbih-completo/reproduction-analysis/summary.json \
  --audit private/e4c3-mitbih-completo/reproduction-independent-audit.json \
  --private private/e4c3-mitbih-completo \
  --output artifacts/tfg/mitbih_multiescala_e4c3_reproduction
```

Estos comandos reconstruyen métricas y documentos desde archivos archivados;
no cargan pesos ni clasifican señales. Exigen los archivos privados originales
y un destino nuevo, además del entorno de Python y navegador requerido para
renderizar el PDF. Los recibos de auditoría se vinculan mediante hashes a las
entradas que verifican. La documentación no sustituye la comprobación visual
separada de figuras y páginas.

La entrega visual está en `artifacts/tfg/mitbih_multiescala_e4c3/`; su carpeta
`PARA_ENVIAR_POR_TEAMS/` contiene el PDF y tres figuras para compartir. El
borrador `04_Mensaje_Teams.txt` no se envía automáticamente. JSON/JSONL/SQLite,
RAW y pesos no pertenecen a esa carpeta visual. El paquete técnico y su
inventario se generan en el cierre, conservando las evidencias privadas.

## Interpretación y siguiente paso científico

10 s conserva la mejor Macro-F1 agrupada y ponderada, mayor precisión y menos
FP en esta validación ampliada. 7 s presenta un compromiso pequeño de
sensibilidad agrupada y falsas salidas; esa mejora de sensibilidad no se
mantiene al ponderar por igual a los participantes. 5 s acelera el cómputo y
permite el primer cierre antes, con más errores y falsas activaciones en estos
datos. Ningún resultado justifica proclamar una duración universalmente óptima.

Antes de una futura evaluación separada habría que fijar el modelo, duración,
cadencia y criterios de comparación, y obtener autorización específica para
esa evaluación. El test reservado y una validación externa siguen pendientes;
no se han usado aquí. Una comparación con entrenamiento específico por longitud
sería otra campaña, distinta de esta transferencia de pesos. E4-C3 no cambia
la opción inicial de la aplicación ni modifica IA, FC/R-R, biblioteca,
demostraciones, mosaico o permisos.
