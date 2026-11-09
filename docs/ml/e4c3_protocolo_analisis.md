# E4-C3 · Protocolo prospectivo de métricas y análisis temporal

Este documento fija las definiciones **antes del primer forward de E4-C3**.
Complementa el manifiesto completo, la auditoría de procedencia y el presupuesto
congelados de la campaña. No altera las decisiones históricas tomadas tras ver
validación o el piloto. No es un protocolo de test independiente ni clínico.

Implementación nueva y separada: `ml/src/rhythm/e4c3_analysis.py` y
`ml/src/rhythm/e4c3_temporal.py`. Pruebas artificiales:
`ml/tests/test_e4c3_analysis.py` y `ml/tests/test_e4c3_temporal.py`.
Estos módulos usan únicamente biblioteca estándar; no importan predictor,
trabajador, `torch`, lector de ECG, checkpoints ni aplicación web.

## 1. Unidad de análisis y poblaciones

La referencia procede del **plan congelado**, no del estado de ejecución ni de
la predicción. Los resultados se unen por `job_id`; duplicados, trabajos no
planificados, soportes incompatibles y contradicciones con el umbral fijo se
rechazan. Ausencias de resultados, fallos e interrupciones se conservan como
no disponibles. La ausencia no se transforma en N. Una salida marcada como
completada con puntuación inválida o un ensemble explícitamente incompleto se
mantiene como indisponibilidad, con motivo visible.

Validación principal: 108, 116, 118, 203, 209, 212, 217 y 233. Entrenamiento se
analiza aparte con la lista autorizada de 28 registros. No existe una métrica
principal agrupada de las dos particiones. Los registros 201 y 202 comparten
participante; sus identidades de registro, relojes y episodios nunca se unen.

Los trabajos `common` tienen finales originales 10, 15, 20… s y soportes
[t−L,t), con L = 5, 7 o 10 s. Los tres soportes de cada instante deben estar
planificados, incluso si no se ejecutan correctamente.

- **Pareada común:** instantes con referencia pura N o AFIB, igual en las tres
  longitudes. La misma lista y composición se utiliza en las tres matrices.
- **Puras propias sobre finales comunes:** todos los soportes puros N/AFIB
  de cada longitud en aquella rejilla. Sus composiciones pueden diferir.
- **Primer soporte 5/5:** [0,5) se presenta separadamente (`initial5`). No
  entra en las dos comparaciones anteriores. Se ofrece además una tabla
  explícita `operational_pure_with_initial5` para los soportes puros del
  recorrido operativo completo de cada longitud, conservando el denominador
  diferente de 5 s.
- **Recorrido temporal:** todas las decisiones programadas, incluidas
  referencias mixtas, otros ritmos, desconocidas y operaciones sin respuesta.
  Incluye el primer soporte de 5 s cuando cabe.

Paridades y operaciones ajenas al recorrido principal no entran en matrices,
cohortes ni medidas temporales de clasificación. La pertenencia a cohortes no
cambia por fallar una operación, quedar pendiente o recibir una clase errónea.

## 2. Matriz, ausencias y denominadores

Orden fijo de filas: N, AFIB. Orden fijo de columnas: N, AFIB, no disponible.

| Referencia | Predicción N | Predicción AFIB | No disponible |
| --- | ---: | ---: | ---: |
| N | TN | FP | U_N |
| AFIB | FN | TP | U_AFIB |

N_N = TN + FP + U_N; N_AFIB = FN + TP + U_AFIB.
Los porcentajes de cada fila usan **todo** su soporte anotado, no solo las
respuestas. Cobertura = (TN + FP + FN + TP) / (N_N + N_AFIB).
FP y FN designan errores de clase observados; las ausencias por clase se
muestran aparte. No se suman U_AFIB a FN en la tabla de matriz convencional.

**Convención operativa:** ausencia de respuesta cuenta como falta de acierto
de la clase real. No constituye una matriz binaria convencional cuando U > 0.

- F1_N = 2 TN / (2 TN + FN + FP + U_N).
- F1_AFIB = 2 TP / (2 TP + FP + FN + U_AFIB).
- Macro-F1 operativa = (F1_N + F1_AFIB) / 2, con las clases fijas.
- Sensibilidad AFIB = TP / N_AFIB.
- Precisión positiva AFIB = TP / (TP + FP).
- Tasa operativa de N correcto = TN / N_N. Se presenta en el campo
  `specificity` con definición explícita; **si hay ausencias, no se describe
  como especificidad binaria convencional**.

**Convención condicionada a respuesta:** se retiran exclusivamente U_N y
U_AFIB de los denominadores anteriores; se muestran n respondido y cobertura.
No cambia el conjunto planificado ni se ocultan las ausencias.

Un denominador cero produce `null`/«no estimable», nunca 0 o 1 por defecto.
La Macro-F1 no se considera estimable como discriminación N/AFIB cuando falta
una clase de referencia en la población correspondiente. Las F1 por clase
conservan su fórmula cuando tiene denominador; las clases ausentes se indican
explícitamente. Esta presentación evita atribuir rendimiento binario a un
registro de una sola clase. En particular, no se promedian valores 0,5 de
registros solo N como si midieran discriminación de AFIB.

## 3. Scores, participantes e influencia

ROC-AUC y **average precision (AP)** son análisis secundarios de respuestas
binarias con score finito disponible y ambas clases de referencia. Se publican
n, positivos, negativos y exclusiones. AP es la suma escalonada
Σ Δrecall × precision al incorporar simultáneamente todos los casos con el
mismo score; no es área trapezoidal de la curva PR. ROC-AUC usa la probabilidad
positiva-negativa de ordenación correcta, asignando 0,5 a empates. No se busca
ni cambia ningún umbral; AFIB continúa requiriendo score >
0,21533401574318606 y el empate produce N.

Se calculan matrices agrupadas y desgloses por registro y participante,
incluidos 203 y 217. **Macro-F1 entre clases no es un promedio entre personas.**
Para la versión ponderada se asigna a cada participante representado peso total
1/G y a cada uno de sus n_g soportes peso 1/(G × n_g). Se suman las matrices
ponderadas y se calculan sobre esa matriz las mismas fórmulas. Sus celdas son
masa ponderada, no recuentos de pacientes. Participantes sin soportes elegibles
se listan aparte y no reciben un peso ficticio.

El análisis de influencia retira **del resumen archivado** un participante
cada vez y recalcula las métricas y las diferencias entre longitudes. No
reentrena, no es LOPO ni validación cruzada, y no convierte las ventanas en
observaciones independientes. No se calculan bootstrap por ventanas, p-valores
por ventana ni intervalos poblacionales a partir de las tres semillas.

Contra la referencia de 10 s, cada instante pareado se clasifica como ambos
correctos, error corregido, error nuevo o ambos incorrectos. Una ausencia es
incorrecta para esta comparación, pero se conserva su identidad de no
respuesta. Se muestran diferencias en puntos porcentuales y cambios de
predicción individuales; los denominadores son los mismos.

Mixtas, no binarias y desconocidas quedan fuera de la matriz binaria y se
presentan por categoría de referencia, con N, AFIB, no disponible, proporción
AFIB sobre planificados y sobre respondidos. Una salida N sobre AFL, NOD u
otro ritmo **no convierte su referencia en normal**.

## 4. Cronología causal ideal y estado publicado

Este análisis se limita a los registros completos de validación. La
**disponibilidad ideal al cierre de soporte es una simulación offline**.
Excluye cómputo, transporte, cola y navegador. Los tiempos medidos del runner
se presentan aparte y no se añaden a estas cronologías ni se llaman latencia
clínica.

Perfiles: 10/10, 10/5, 7/5 y 5/5. El primero se deriva de los resultados 10/5
con finales 10, 20, 30… s; no requiere forwards nuevos. 7/5 empieza con [3,10),
no con una decisión a los 7 s. 5/5 empieza con [0,5). Cada perfil conserva su
rejilla aunque existan operaciones fallidas o pendientes.

Antes del primer cierre el estado es no disponible (`warmup`). A partir de
cada cierre t, la salida se sostiene en [t, siguiente cierre programado),
recortado al EOF. Si falta o falla la operación en un cierre programado, el
estado pasa a no disponible: **no se arrastra una salida antigua por ese
hueco**. Tras el último cierre válido se conserva el estado hasta EOF o el
siguiente cierre programado, lo que ocurra antes. Una decisión exactamente
en EOF tiene soporte válido, pero duración publicada cero en el registro.

Los intervalos de referencia son semiabiertos. Los huecos se representan como
referencia desconocida. Solo `(N` y `(AFIB` se mapean a las clases binarias;
`N` como marca de latido no se usa como ritmo. Las anotaciones contiguas del
mismo ritmo se fusionan; los solapamientos se rechazan.

## 5. Episodios AFIB y observación después del final

Cada intervalo AFIB anotado se conserva, incluidos los cortos. Se registra
inicio, final, duración, registro y participante. Se marcan recorte por inicio
o final del registro y comienzo precedido por referencia desconocida. La
primera respuesta y sus tiempos siempre se refieren al comienzo **anotado**;
la bandera `onset_observed` distingue si hubo referencia previa conocida.

Se separan expresamente:

1. Estado AFIB publicado **antes** del inicio (límite por la izquierda).
2. Cualquier tiempo de estado AFIB durante el episodio, incluso arrastrado.
3. Nueva respuesta AFIB con cierre dentro de [inicio, final).
4. Nueva activación N/no disponible → AFIB dentro de ese intervalo.
5. Primera respuesta y primera activación, sus retrasos ideales y sus ausencias.

Una respuesta exactamente en inicio cuenta dentro; una respuesta exactamente
en final no cuenta dentro. Estar ya marcando AFIB no acredita una nueva
activación. Los resúmenes de retrasos entre quienes respondieron siempre
acompañan recuentos con/sin respuesta, con estado previo y con/sin activación.
No se eliminan episodios sin respuesta para interpretar una mediana favorable.

**Regla posterior prefijada:** se observa la primera respuesta AFIB en
[final, min(final + 10 s, siguiente inicio AFIB, EOF)). El horizonte de 10 s
corresponde a la máxima duración evaluada y es igual para todos los perfiles.
Se marca si queda recortado. Si no hubo respuesta dentro pero sí en este
horizonte, se describe como «respuesta solo posterior al episodio»;
**no es una detección acreditada de aquel episodio**. No se atribuyen a un
episodio respuestas indefinidamente posteriores ni las de otro episodio.
La secuencia completa de decisiones se conserva para revisión.

## 6. Falsas salidas sobre referencia N

El denominador principal es el tiempo completo anotado `(N`, expresado en
segundos y horas, incluidos calentamiento e indisponibilidades. Se informan
por separado tiempo disponible, no disponible y tiempo con estado AFIB.
La suma disponible + no disponible debe igualar exactamente el tiempo N.

Una **nueva activación falsa** es una transición de estado N/no disponible a
AFIB en un cierre situado dentro de referencia N. Se desglosa por estado
previo y por contexto de referencia: interior de N, entrada desde AFIB,
otro ritmo o desconocido. Tasa = activaciones / horas N; si no hay N, no
estimable.

Una **racha falsa** es una intersección máxima continua de estado AFIB
publicado con un intervalo N. Varias respuestas positivas consecutivas no
forman varias rachas. Al entrar en N puede existir estado AFIB arrastrado de
otra referencia: se cuenta su tiempo y su racha, se marca su origen, pero
no se cuenta como activación nueva. Una operación no disponible rompe la
racha. El final N y EOF recortan las rachas y se marcan como límites de
observación. Se publican recuentos, tasas, duraciones y distribución, sin
histéresis, persistencia añadida ni suavizado.

## 7. Coste, piloto y diagnóstico de entrenamiento

El coste se calcula por partición y longitud sobre los trabajos `common` de
la campaña actual. Las reutilizaciones históricas se excluyen de ese
benchmark. Cada tiempo presenta número medido y ausente, mediana y p95
(interpolación lineal con índice (n−1)p). Si hay tiempos parciales de fallos,
se conservan junto a sus estados, no se hacen pasar por ejecuciones completas.
Lectura/preparación, suma de forwards+softmax del ensemble y tiempo total
conservan sus ámbitos originales; no se suman ni mezclan con HTTP/E4-C2.
El tiempo total de la operación instrumentada incluye también los tres hooks
de persistencia SQLite previos a los miembros; no se presenta como inferencia
pura ni se resta ese coste después de observarlo.

La comparación con el piloto usa identidad exacta
(registro, longitud, inicio, final), nunca proximidad temporal. Comprueba
procedencia, canal, unidades, tensor y estadísticas de preparación cuando
existen los certificados. Campos ausentes se declaran no verificados. Los
certificados globales congelados acreditan pesos y política; no se presume
igualdad porque coincida el nombre de un registro. Tolerancia de comparación
de scores prefijada: diferencia absoluta ≤ 1e−7; la clase debe coincidir.
Las métricas sobre el subconjunto de identidad acreditada se presentan en
ambos lados con los mismos instantes puros y las tres longitudes.

El piloto y la validación ampliada se muestran en tablas separadas, con sus
composiciones. No se interpreta una diferencia entre muestras como deterioro
del modelo. Entrenamiento y validación también se mantienen separados: una
brecha es compatible con dificultades distintas o sobreajuste, no prueba por
sí sola ninguna de las dos explicaciones. El cruce exacto con los soportes
históricos de entrenamiento, cuando la procedencia lo permite, es una
etiqueta de inventario; no cambia las cohortes ni significa que todos los
soportes de un registro se hubieran usado para entrenar.

**Regla de cruce fijada antes de la campaña:** se usa exclusivamente el índice
histórico `ml/data/processed/rhythm_v1/development_build_v1/main_index.jsonl`
(SHA-256 `9b3163298bca54c3d5c2479ea002604cdc99ebb64e045d1e2203083815a1c3d5`),
cuya ruta y hash deben coincidir con `evaluacion_preregistro_v1.json`. Se
comprueba la igualdad ordenada de sus 4.165 ventanas de entrenamiento de 10 s
con `prepared-train.json` y con `train_ids` de los tres miembros C1 (42, 43 y
44). La clave exacta es (registro, muestra inicial, muestra final, frecuencia
360 Hz, canal MLII, unidades mV). La longitud queda determinada por las
muestras; 5 y 7 s no pueden coincidir exactamente con soportes históricos de
10 s. El script nuevo `ml/scripts/e4c3_training_overlap.py` separa, para cada
longitud, «soporte histórico exacto» y «otro soporte de participantes usados
en entrenamiento» y conserva sus métricas binarias cuando son estimables.
No modifica las cohortes principales. La coincidencia del soporte no acredita
por sí sola igualdad de tensores preparados; un soporte distinto del mismo
participante tampoco constituye validación de participantes nuevos.

## 8. Reproducción sin inferencia y comprobación independiente

Pruebas artificiales antes de congelar:

```bash
.venv-ritmos/bin/python -m unittest \
  ml.tests.test_e4c3_analysis ml.tests.test_e4c3_temporal -v
```

Análisis posterior exclusivamente desde los archivos archivados (ruta de
salida nueva; el comando se niega a sobrescribir resultados anteriores):

```bash
.venv-ritmos/bin/python -m ml.src.rhythm.e4c3_analysis \
  --manifest private/e4c3-mitbih-completo/protocolo.json \
  --results private/e4c3-mitbih-completo/results.jsonl \
  --pilot-results private/e4c1-longitudes/analysis/pilot-results.jsonl \
  --output-dir private/e4c3-mitbih-completo/analysis
```

Se generan `summary.json`, `temporal.json` y `rows.jsonl`, sin importar el
predictor ni ejecutar modelos. Las rutas definitivas del manifiesto/diario
se contrastan con el recibo de congelación; no se inventan archivos ausentes.
Un auditor distinto reconstruye trabajos, matrices y métricas por un camino
independiente, contrasta el diario en solo lectura y comprueba las cifras de
los documentos finales. Pasar los tests del productor no sustituye ese
contraste independiente.
