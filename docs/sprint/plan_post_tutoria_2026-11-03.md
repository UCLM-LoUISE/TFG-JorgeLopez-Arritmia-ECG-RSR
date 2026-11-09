# Plan de trabajo tras la tutoría del 3 de noviembre de 2026

**Origen:** requisitos comunicados por Jorge tras reunirse con Roberto, junto
con sus notas y capturas. La tutoría se registra como comunicada por el autor;
las decisiones de implementación y de evaluación que siguen son propuestas
técnicas, no acuerdos adicionales atribuidos al tutor.

**Objetivo:** avanzar por entregas pequeñas antes de la semana del 9 de
noviembre. Una entrega terminada debe poder demostrarse y revisarse por sí
sola. Este plan no promete que todos los experimentos mejoren el modelo ni
convierte la demostración en una validación para emergencias.

**Base auditada:** `develop`, `ef521a4`, merge de PR #159. Rama de esta
documentación: `docs/plan-tutoria-2026-11-03`. Esta intervención únicamente
documenta y audita: no cambia la aplicación, modelos, sesiones ni servicios.

**Actualización posterior, E1 (03/11):** la planificación se conservó en el
commit local `105c39b` de `develop`. La rama
`feat/precarga-v3-directo-replay` implementa la preparación automática, con
pruebas de software y carga real sin inferencia verificadas. Véase el
[cierre técnico de E1](../architecture/precarga_v3_directo_replay.md).
En aquella revisión E1 quedó preparada en un commit local, pendiente de
integración; E2–E7 seguían pendientes.

**Corte anterior, 04/11 — E2, antes del commit:** `develop` contiene E1 mediante el merge
PR #160 (`94575bc`, entrega `974711e`). La rama
`feat/demo-ritmos-n-afib-e2` parte de esa base limpia. El alcance autorizado
de E2 pasa a **tres demostraciones seleccionadas por anotaciones antes de
inferir**: N estable, AFIB sostenida y un recorrido mixto del mismo participante.
El [protocolo congelado](../ml/demo_n_afib_e2_protocolo.md) acredita el inventario
de 36 registros permitidos / 35 grupos y fija los registros 100 [10,50) s,
210 [1120,1160) s y 201 [450,550) s. El último incluye NOD y no se presenta
como una transición directa AFIB→N. El registro 221 es test y queda excluido.
La [guía y resultados de E2](../ml/demo_n_afib_e2_guia.md) recoge la ejecución
real y las verificaciones. **E2 está implementada y verificada localmente,
sin commit ni integración todavía**. Las 18 ventanas previstas se completaron:
A dio cuatro N, B cuatro AFIB y C mostró ambos resultados, conservando sus tres
ventanas mixtas y el NOD anotado. La contabilidad total es 21 operaciones / 63
forwards, incluida la primera pasada parcial de A y su repetición técnica
completa documentada.
E3–E7 no se han iniciado. No se alteran V3, FC/R-R
ni la política de ventanas de 10 s.

**Estado vigente, 04/11 — E3:** Git local acredita que `develop` contiene
E2 (`5f1a64a2eee96d739bb46557918857bff5343f38`) mediante el merge de PR #161,
`6f12a8abf46ce45bf74252fb0faa0c7f6997658a`. Por tanto, «sin commit ni integración»
describe el corte anterior, no el estado actual. No se ha podido actualizar
la referencia remota mediante `fetch` por falta de autenticación; no se
presupone información posterior del servidor.

La rama `feat/fc-estable-mosaico-e3` parte de esa integración local limpia e
implementa exclusivamente la retención visual de FC principal a 1000 ms, la última
estimación en pequeño y el mosaico permanente. Se conservan cálculo, señal,
sesiones, modelos y los tres recorridos de E2. La
[guía técnica E3](../architecture/fc_estable_mosaico_e3.md) registra contratos,
mediciones y verificaciones. La primera distribución completó 561/561 pruebas
frontend, lint/build y comprobaciones de navegador. La segunda revisión
compactó las tarjetas de FC y análisis, todavía con selector 500/1000 ms,
y completó **564/564** pruebas, lint, build y comprobaciones de navegador
en ambos temas a 1366×768 y 1920×1080, incluido zoom nativo al 200 % y teclado.
En el estado medido de
Replay pausado sin sesión de análisis, las tres tarjetas caben sin scroll;
los detalles abiertos y las incidencias pueden requerirlo. La guía distingue
la geometría anterior de la nueva y
documenta ejemplos de equipos con actualización visual a 1 s, sin convertirlo
en una norma universal ni modificar el cálculo.

**Decisión vigente de cierre:** FC principal fija a **1 s**, sin selector
0,5/1 s ni opción oculta. Se conserva «Última estimación» del mismo cálculo,
el indicador «Visual: 1 s», el mosaico y la distribución compacta. Las pruebas
de 500 ms siguen siendo cobertura interna del controlador. Esta interfaz pasa
564/564 pruebas frontend, lint/build y nuevas comprobaciones de navegador:
cuatro vistas normales, ocho fixtures de candidato/incidencia y zoom nativo
al 200 % en aplicación y fixtures. STOP permanece accesible con desplazamiento
cuando hace falta. La traza DOM registra 9 lecturas principales en 12,0367 s
y un mínimo observado de 999,9 ms, con los límites de instrumentación descritos
en la guía; el contrato monótono se prueba por separado. Estas pruebas no se
confunden con las dos revisiones anteriores. E3 permanece sin staging final,
commit, push, PR ni merge. **E4–E7 siguen pendientes.**

Los hallazgos de partida y el encargo original siguientes son históricos.

## 1. Estado comprobado y nueve peticiones

| Petición de la tutoría | Situación comprobada | Entrega |
| --- | --- | --- |
| Precargar antes de analizar en Directo y Replay | La web selecciona inicialmente el simulador. V3 se carga explícitamente y después se inicia una sesión aparte. Hay residente reutilizable. | E1 |
| Un participante con ambos ritmos | Registro 202 contiene N→AFIB→N; 201 ofrece ambos con un tramo NOD intermedio. Son entrenamiento; predicciones de este recorrido pendientes. | E2 |
| FC legible y fallo aparente por encima de 120 lpm | Actualizaciones frecuentes verificadas; causa del fallo no reproducida. No existe una frontera especial en 120. | E3 |
| Colores siempre visibles en un mosaico | Leyenda actual en un desplegable; umbrales ya definidos. | E3 |
| Combinar modelos con pesos distintos | V3 ya promedia tres CNN C1; combinar distintas familias es un experimento nuevo. | E5 |
| Comprobar si 10 s es óptimo | Duración y salto actuales de referencia: 10 s. No hay una evaluación nueva de latencia o de ventanas solapadas. | E4 |
| Explicabilidad | Identidad, scores y decisión pueden hacerse trazables; una explicación de la señal exige validación propia. | E6 |
| Mejor lectura para sanitarios | La gráfica y el panel compiten por espacio; faltan pruebas de usabilidad con tareas concretas. | E3, E7 |
| Tres vistas elegibles | Hay una distribución principal; pantalla completa no es otra distribución. | E7 |

La versión de partida es **CNN 1D multiescala · ensemble v3**, con tres C1
residuales, semillas 42/43/44 y épocas 6/5/13. Su macro-F1 histórica es
**0,922407**, sensibilidad AFIB **91,85 %**, con **28 FP y 11 FN** en 1154
ventanas de validación reutilizada para desarrollo. No son resultados de test
independiente ni del ecg-device. Véase la
[auditoría del detector](../ml/auditoria_detector_v3_2026-11-02.md).

## 2. Orden y alcance de cada entrega

| Orden | Resultado revisable | Condición de cierre |
| --- | --- | --- |
| E1. Preparación automática | V3 preparada y estado de disponibilidad comprensible en ambas fuentes | Una carga por residente; cero clasificaciones antes de iniciar análisis; fallos recuperables |
| E2. Recorrido de demostración | Registro, canal, tiempos y referencia anotada, con resultado real de V3 documentado después | Demostración repetible con aciertos y errores conservados; entrenamiento identificado |
| E3. FC y leyenda | FC visualmente estable, mosaico permanente y panel compacto | Medición antes/después; mismos resultados analíticos; invalidez inmediata |
| E4. Tiempo de detección | Comparación acotada de salto y, si procede, duración | Latencia, errores y cobertura medidos; una decisión reproducible |
| E5. Combinación de modelos | Inventario compatible y comparación de ensemble ponderado frente a V3 | Pesos/umbral elegidos sin test; beneficio y coste medidos, o resultado negativo documentado |
| E6. Explicación | Desglose verificable de la decisión y estudio de atribución si aporta valor | Explicación fiel al cálculo; límites y pruebas del método |
| E7. Tres vistas y ensayo | Monitor, Análisis y Señal ampliada con una misma sesión | Cambio de vista sin reinicios, duplicados ni pérdida de contexto; revisión con el tutor |

E1–E3 son la primera prioridad para una aplicación demostrable. E4 y E5 se
cierran como estudios acotados: si una variante no mejora, se conserva V3 y se
documenta el resultado. No se encadenan reentrenamientos hasta obtener una
cifra favorable. E7 puede avanzar independientemente una vez estabilizados los
componentes de E3; no necesita esperar a una nueva red. Cada entrega tendrá su
rama y PR de alcance coherente, desde la base integrada más reciente.

La revisión previa a la próxima tutoría debe incluir una versión operativa,
un recorrido conocido y un resumen de qué se ha medido y qué queda pendiente.
La fecha exacta de esa reunión no se ha comunicado; no se inventa una hora ni
una capacidad de trabajo disponible.

## 3. E1: precarga y análisis en Directo/Replay

### Hallazgos

- `frontend/src/hooks/useInferenceService.js` comienza con `fixture-v1` y
  consulta capacidades; la carga es una operación explícita.
- `backend/src/server.js` expone `/health`, que no acredita que los pesos estén
  preparados. Servicio disponible y modelo listo son estados diferentes.
- `backend/src/research/ownModelV3Executor.js` ya reutiliza el residente y exige
  confirmación de tres miembros cargados y cero forwards durante la carga.
- `ml/src/rhythm/own_worker_v3.py` carga en CPU/FP32, evaluación y sin gradientes.
  Detener una sesión conserva normalmente el residente; un fallo puede cerrarlo.
- Directo, CSV y MIT-BIH comparten cliente de inferencia, pero conservan sus
  identidades de fuente, reloj, alcance y sesión.
- No se ha encontrado un `start.sh` versionado. El arranque documentado usa
  los comandos npm de backend y frontend.

### Cambio propuesto

Precargar el **modelo operativo configurado**, inicialmente V3, al preparar el
servicio. Mostrar «Preparando análisis», «Listo» o una causa de error con
reintento. La disponibilidad se confirma mediante una respuesta real del
residente; no mediante un `sleep 10` ni un temporizador optimista.

La carga debe ser única ante peticiones concurrentes, pestañas y recargas.
Cambiar Directo/Replay reutiliza pesos y crea el contexto analítico adecuado.
Preparar el modelo no inicia adquisición ni clasifica automáticamente: el
usuario conserva un control explícito de inicio/parada del análisis.

No se cargan indiscriminadamente todos los experimentos antiguos. Algunos
tienen contratos, permisos, dependencias o presupuestos propios. La futura
combinación podrá tener su propio paquete operativo una vez evaluada.

Un checkout sin pesos debe permitir visualizar señal y explicar que falta el
paquete del modelo; no mostrar «Listo», sustituirlo silenciosamente por un
simulador ni depender de figuras de `artifacts/`.

### Comprobación

1. Arranque frío y dos peticiones simultáneas: un residente, tres miembros,
   ninguna predicción antes del inicio de sesión.
2. Modelo preparado: recarga de página o cambio de modo sin duplicar carga.
3. Archivo ausente, identidad incorrecta, trabajador caído y timeout: estado
   coherente, reintento acotado y visualización disponible.
4. Inicio, pausa, STOP, EOF, cambio de fuente y seek: no reutilizar una sesión
   ni resultados ajenos; conservar las reglas del recorrido actual.
5. Medir tiempo de carga y memoria máxima en el equipo. Si se plantea un
   calentamiento con forward, contabilizarlo por separado: no es solo cargar.

Las pruebas existentes `backend/test/ownV3Inference.test.js` y
`frontend/src/lib/ownV3Inference.test.js` son el punto de partida. La entrega
no cambia pesos, preparación, umbral ni longitud de ventana.

## 4. E2: participante con N y AFIB

**Lectura actual:** este apartado conserva la exploración inicial de la tutoría.
La selección definitiva de los tres casos, sus límites y el presupuesto están
en el protocolo E2 enlazado arriba; las propuestas 202/201 siguientes no son
un permiso para cambiar el origen de las ventanas ni sustituir los casos
después de observar sus predicciones.

Se revisó el split antes de consultar las anotaciones del bundle de
desarrollo. La fuente fueron **anotaciones de ritmo**, no el símbolo N de un
latido ni predicciones del modelo. Los únicos registros de desarrollo con N
y AFIB son 201, 202 y 222. Los registros 203 y 217 no contienen intervalos
anotados como ritmo N y no sirven para ese contraste.

### Candidato principal: registro 202, MLII

201 y 202 pertenecen al mismo participante y al grupo de **entrenamiento**.
El registro 202 permite recorrer N→AFIB→N de forma continua:

| Ritmo anotado | Intervalo original, s | Ticks, intervalo semiabierto |
| --- | ---: | --- |
| N | 0,508333–1142,605556 | [183, 411338) |
| AFIB | 1142,605556–1157,838889 | [411338, 416822) |
| N | 1157,838889–1176,330556 | [416822, 423479) |
| AFIB | 1176,330556–1291,650000 | [423479, 464994) |
| N | 1291,650000–1301,883333 | [464994, 468678) |

**Recorrido propuesto: 1130–1175 s, aproximadamente 18:50–19:35.**
Los intervalos 1130–1140 N, 1145–1155 AFIB y 1160–1170 N son puros según la
referencia. Esto verifica que el caso existe; no que V3 vaya a acertarlo.

El primer tramo AFIB dura 15,233 s, pero **no contiene una ventana pura en la
rejilla de 10 s anclada a cero**: 1140–1150 y 1150–1160 son mixtas. La ventana
pura 1145–1155 requiere otro desplazamiento. Es un caso útil para estudiar el
salto de análisis. La segunda vuelta a N también queda mal situada respecto
a esa rejilla. Una predicción sobre una ventana mixta no localiza por sí sola
el inicio o el final de la arritmia.

Se ha comprobado también el productor web: `mitbihDemo.js` alinea el siguiente
inicio al múltiplo de 3600 ticks, `mitbihLibrary.js` conserva ese origen tras
seek y `ownModelWindow.js` declara origen cero y salto de 3600 ticks. Buscar
1145 s espera el inicio 1150 s; **no genera 1145–1155**. Iniciar otra sesión
tampoco modifica la rejilla. Por tanto, no se promete una demo de tres ventanas
puras con 202 en la política actual. Mostrar sus ventanas mixtas honestamente
o evaluar otra política temporal son alternativas distintas.

### Alternativa con ventanas puras cada 10 s: registro 201

Recorrido **450–550 s (07:30–09:10)**, también MLII y entrenamiento:

| Ritmo anotado | Intervalo original, s | Ticks |
| --- | ---: | --- |
| N | 384,866667–477,263889 | [138552, 171815) |
| AFIB | 477,263889–514,077778 | [171815, 185068) |
| NOD | 514,077778–523,297222 | [185068, 188387) |
| N | 523,297222–554,472222 | [188387, 199610) |

Ventanas de referencia puras: 450–460 N; 480–490 y 500–510 AFIB; 530–540 y
540–550 N. Se debe conservar visible el tramo **NOD** intermedio, fuera del
objetivo binario. Este recorrido demuestra ambos ritmos del mismo participante,
pero no una transición directa AFIB→N. No convertir NOD en N ni ocultarlo.

### Alcance y procedencia

Estos ejemplos son demostraciones funcionales sobre entrenamiento, no pruebas
de generalización. N significa la etiqueta de ritmo de referencia; no garantiza
ausencia de otras anomalías. No se han inspeccionado amplitudes ni anotaciones
de latidos, ni ejecutado inferencias para escoger un caso que acierte.

- Split versionado: `ml/data/splits/mitbih_original/rhythm_protocol_v1.json`.
- Catálogo versionado: `backend/src/research/mitbihCatalog.json`.
- Intervalos locales: `ml/data/processed/rhythm_v1/development_build_v1/intervals.jsonl`.
- SHA-256 comprobado contra
  `ml/data/manifests/rhythm_development_build_v1.json`:
  `a3220b88fa732e11827e46f763f972d42fb9d5c97a02f7ed84684f3c6fd0f1b0`.
- Conversión: segundos = tick / 360; intervalos [inicio, fin).
- Fuente pública: [MIT-BIH Arrhythmia Database](https://physionet.org/content/mitdb/1.0.0/).

El ensayo siguiente fijará previamente registro, canal, rango, origen/salto,
versión y política del modelo. Separará en pantalla referencia y resultado,
guardará también errores y transiciones y no usará test para elegir la demo.

## 5. E3: FC estable y mosaico permanente

**Continuidad del 04/11:** la propuesta siguiente es el diseño de partida.
Su implementación local y comprobaciones se describen en la
[guía técnica de E3](../architecture/fc_estable_mosaico_e3.md). La retención
afecta solo a la cifra principal; la lectura secundaria sigue la última
estimación y el mosaico permanece desplegado. Borrar el trazado conserva su
semántica exclusivamente visual; pausa y EOF permiten revisión histórica
rotulada. MIT-BIH mantiene FC no disponible. La primera verificación está
completada; la revisión compacta, todavía con selector 500/1000 ms, pasó
564/564 pruebas, lint/build y comprobaciones de navegador, incluido zoom y
teclado. La cadencia y el cálculo siguen
separados; no se afirma una mejora de CPU ni exactitud del detector.
La decisión posterior de cierre elimina el selector y fija 1 s en producción;
pasa 564/564 pruebas, lint/build y nuevas comprobaciones de navegador,
incluidos estados con candidato/incidencia y STOP accesible al 200 %.
La evidencia anterior de
500/1000 ms se conserva como histórica. No se inician las entregas posteriores.

### Diagnóstico pendiente

`useEcgReplay.js` publica estado con los frames que traen muestras: su condición
`bufferChanged || ... >= 100` no limita a 100 ms cuando cambia el buffer.
`useEcgWebSocket.js` publica por mensaje. `App.jsx` recalcula el estimador al
cambiar la revisión de muestras. El reloj general de un segundo no limita
esas actualizaciones.

La FC actual usa `60000 / media(últimos tres intervalos consecutivos aceptados)`.
No es una media de cinco segundos y no contiene una condición especial para
120 lpm. El fallo comunicado sigue **pendiente de reproducción**. Reducir la
frecuencia del número visible puede mejorar lectura, pero no demuestra que
se resuelva el coste del detector o del canvas.

### Propuesta y aceptación históricas de partida

- Medir commits de React, coste del estimador, dibujo y cambios de tamaño con
  la captura aportada. Comparar cargas alrededor de 100, 120 y 150 lpm sin
  presentar fixtures de rendimiento como validación fisiológica.
- Actualizar la **presentación principal** con retención visual de 1 s por
  defecto y opción de 0,5 s si se configura, con anchura estable. Mantener
  adquisición y tiempos originales. Precisión posterior del autor en el
  prompt E1 del 03/11; pendiente de implementación en E3.
- Retener un snapshot coherente de valor, soporte e instante. Cambio de fuente,
  seek, discontinuidad, desconexión o invalidación retiran inmediatamente el
  dato obsoleto, sin esperar al siguiente segundo.
- Usar un indicador pequeño con la última estimación disponible, su tiempo
  y significado. Evitar añadir otra cifra que vuelva a parpadear cada frame.
- La sugerencia manuscrita de «FC 5 s» se conserva como alternativa a estudiar;
  cambiar la agregación exige una evaluación diferente del ajuste visual a 1 Hz.
- Sustituir el desplegable por cinco celdas compactas siempre visibles: color,
  intervalo y significado. Conservar rangos 25/60/100/200 y estado sin estimación;
  no introducir una frontera en 120. Compartir rangos con la lógica de color.
- Llevar la explicación extensa a Información técnica. Mantener la referencia
  contextual breve: el color de FC no clasifica N/AFIB.

Comprobar mismos eventos, intervalos y valores analíticos antes/después, sin
pérdida de muestras; Directo/Replay, pausa/EOF/seek/congelación; 5/8/10/20 s;
velocidades 0,5×/1×/2×; claro/oscuro; 1366×768 y zoom 200 %. Registrar mediciones
comparables en el mismo equipo. Las pruebas de reloj deben verificar la
cadencia y la invalidación, además de las capturas de pantalla.

## 6. E4: duración de ventana y retraso de detección

Se deben distinguir cuatro magnitudes:

| Magnitud | Significado |
| --- | --- |
| Ventana | Historia de señal que utiliza cada clasificación, actualmente 10 s |
| Salto | Cuánto avanza entre clasificaciones; puede ser menor que la ventana |
| Latencia informática | Preparación, cola, inferencia, transporte y presentación |
| Retraso respecto al episodio | Tiempo desde el comienzo anotado hasta el aviso; depende también del contenido de cada ventana y de los errores |

La vista de 5/8/10/20 s es una quinta magnitud: solo cambia la superficie
temporal mostrada. No debe cambiar silenciosamente la entrada de la red.

**Primer estudio propuesto:** conservar 10 s de entrada y comparar saltos
prefijados de 10, 2 y 1 s. Tras reunir la primera ventana completa, el último
podría producir un resultado cada segundo. No significa detectar AFIB un
segundo después de su inicio. Reduce la separación entre oportunidades de
análisis, a costa de más cómputo y resultados correlacionados.

V3 espera 3600 muestras. Si después se comparan entradas de 5 s, hace falta
una preparación y evaluación compatibles; recortar, rellenar o cambiar un
texto no acredita un modelo validado a esa duración. La ventana de 10 s se
mantendrá como referencia, sin presumir que sea la óptima.

La simulación debe ser causal, con muestras disponibles hasta cada instante,
misma política de reseteo de filtros/normalización y sin información futura.
Definir antes cómo puntuar ventanas mixtas y cómo asociar alertas con episodios;
los episodios no detectados no se excluyen del cálculo de cobertura.

Medir sensibilidad por episodio y por ventana, FP por tiempo N evaluable,
precisión, cobertura/abstenciones, retraso de inicio y recuperación, p50/p95 de
latencia informática, CPU/RAM y cola. Tratar otros ritmos y señal desconocida
por separado. No contar ventanas solapadas como sujetos independientes.

El cliente actual serializa solicitudes, limita cola a ocho y tiene timeout
de 8 s; el RPC de V3 usa 30 s. Revisar estas fronteras con medidas y presión
de cola antes de aumentar frecuencia; no ampliar plazos para ocultar retrasos.
Los rangos resaltados deben corresponder a lo realmente analizado. Ni su
solapamiento ni una nueva frecuencia acreditan límites exactos de un episodio.

## 7. E5: ensemble ponderado de distintas familias

La idea de Roberto se puede formular como una combinación ponderada de salidas
N/AFIB. Hay que comprobar si aporta información complementaria. Un modelo con
menos macro-F1 puede aportar casos útiles, pero también empeorar el conjunto;
no se le asigna peso positivo solo por haber sido entrenado.

Inventariar todos los candidatos históricos de **ritmos**: RF-G2, SVM-RBF,
LightGBM, FCN, BiLSTM, TCN, TST, Andreotti y variantes propias. Registrar tarea,
clases, checkpoint, preparación, split, estado final, scores disponibles,
recarga, coste y permiso de ejecución. Los modelos de latidos N/S/V/F/Q no
se combinan directamente con clasificadores de ritmo. BiLSTM FAILED y
Andreotti INTERRUPTED conservan ese estado hasta resolver su uso; no se
presentan como campañas completadas. Precisión posterior del autor en el
prompt E1 del 03/11: **Andreotti queda reservado como comparador y excluido
del ensemble propio**. La combinación de familias diferentes se evaluará;
no es un requisito para cerrar E1.

V3 ya combina tres C1 con media uniforme. Se ejecutan secuencialmente en un
residente con cuatro hilos CPU. **Combinar expertos y ejecutarlos físicamente
en paralelo son decisiones distintas**. Varios residentes multihilo podrían
empeorar la latencia; medir antes. Tampoco sumar V1/V2/V3 como tres opiniones
independientes sin comprobar qué miembros y pesos comparten.

Protocolo de comparación propuesto:

1. Congelar V3 como referencia y fijar un pequeño conjunto de combinaciones,
   presupuesto, métricas y regla de parada antes de nuevas ejecuciones.
2. Alinear predicciones por la misma ventana, sujeto y clase. Comprobar errores
   complementarios, integridad de checkpoints y disponibilidad de scores.
3. Elegir pesos y umbral solo con predicciones fuera de entrenamiento dentro
   de una separación por sujetos; separar también los pasos de calibración,
   selección y evaluación. Si faltan esas predicciones, planificar su coste
   antes de generar nuevos fits. No calibrar con predicciones sobre su train.
4. Comparar V3, promedio uniforme de candidatos compatibles y combinación
   ponderada. No convertir automáticamente macro-F1 en probabilidad o peso.
5. Medir macro-F1, sensibilidad/precisión AFIB, especificidad, matriz de
   confusión, cobertura, resultados por sujeto y coste. Predefinir tolerancias
   de deterioro, no elegirlas después de ver los resultados.
6. Integrar un paquete nuevo solo si la comparación justifica el cambio.
   Conservar V3 y todos los resultados si no mejora. Documentar fallos o falta
   de un miembro; no renormalizar pesos silenciosamente en producción.

La documentación de [votación de scikit-learn](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.VotingClassifier.html)
describe la combinación ponderada y recomienda clasificadores bien calibrados
para promediar probabilidades. Eso no acredita la calibración de nuestros
scores. [Guo et al.](https://proceedings.mlr.press/v70/guo17a.html) estudian ese
problema; calibración, rendimiento y transferencia a otro dispositivo son
propiedades distintas.

La validación histórica ya reutilizada permite análisis exploratorio, pero no
se convierte en una evaluación independiente al añadir otro ensemble. Test
permanece reservado hasta congelar el procedimiento y su evaluación final.

## 8. E6: explicación útil y verificable

Primero mostrar una explicación del **cálculo**: intervalo original, fuente,
modelos/miembros, scores, pesos, regla de decisión, calidad disponible y grado
de desacuerdo. En V3 conservar su media y umbral reales; un porcentaje del
score no se rotula como probabilidad clínica de tener AFIB.

Esto aporta trazabilidad, pero no explica todavía qué rasgos de ECG causaron
la decisión. Como segunda etapa, estudiar atribución temporal u oclusión en
ejemplos fijados previamente. Registrar coste, sensibilidad a perturbaciones,
baseline y controles de aleatorización. No dibujar una zona llamativa y
afirmar que representa la causa clínica: las pruebas de
[Adebayo et al.](https://proceedings.neurips.cc/paper/2018/hash/294a8ed24b1ad22ec2e7efea049b8737-Abstract.html)
muestran por qué la apariencia visual no basta para validar una explicación.

No afirmar «ausencia de P» o «R-R irregular» si no hay un detector que lo
mida y una evaluación que lo sostenga. La anotación de referencia debe seguir
separada de la entrada al clasificador y del cálculo de la explicación.

## 9. E7: tres vistas y legibilidad

| Vista | Distribución propuesta | Uso |
| --- | --- | --- |
| Monitor | ECG dominante y resumen lateral compacto | Seguimiento habitual |
| Análisis | ECG arriba y detalle inferior | Revisar intervalos, historial, comparación y explicaciones disponibles |
| Señal ampliada | Máxima superficie ECG con franja de datos esenciales | Observación de la señal y proyección |

Una sola fuente, adquisición, sesión y resultado alimentan las tres vistas.
Cambiar distribución no monta otro consumidor ni duplica llamadas al modelo.
Tema, pantalla completa y duración visible son controles independientes.
Mantener accesibles inicio/parada, fuente, estado de calidad/disponibilidad,
antigüedad del resultado y mosaico de referencia FC.

No colocar bloques de texto sobre la curva. Colores acompañados de texto,
jerarquía clara entre referencia y predicción y textos operativos breves. El
detalle de ingeniería queda en Información técnica o Análisis. Comprobar
teclado, foco, orden de lectura, contraste, zoom y tamaños reales de pantalla.

Ensayo con el tutor: identificar la fuente, distinguir referencia/predicción,
encontrar un intervalo, reconocer ausencia de análisis y detenerlo. Registrar
problemas observados. Un buen resultado de usabilidad no acredita exactitud
clínica ni sustituye una validación del sistema para emergencias.

## 10. Siguiente encargo, acotado a E1

> Implementa la preparación automática del modelo operativo V3 para Directo y
> Replay según E1 de este plan. Empieza desde la base integrada actual en una
> rama propia, conserva los cambios ajenos y comprueba el estado real antes de
> actuar. Reutiliza el residente existente y separa preparación de inicio de
> sesión. Deduplica cargas, expón estados de preparación/listo/error y conserva
> aislamiento por fuente. No uses una espera fija para declarar disponibilidad.
> Cubre arranque frío, peticiones concurrentes, modelo ausente, timeout, reintento
> y cambio de modo. Documenta qué se ha medido. No cambies pesos, umbral,
> preparación de señal, duración, stride, mosaico ni layouts en esta entrega.

## 11. Qué se hizo en esta preparación

Se revisaron código y documentación vigentes, se actualizó el grafo de código
y se verificaron exclusivamente metadatos/anotaciones del bundle de desarrollo.
Se consultaron fuentes primarias sobre el dataset, combinación de modelos,
calibración y explicabilidad. No se abrieron señales de test ni se ejecutaron
entrenamientos, nuevas inferencias, adquisiciones humanas o servicios.

La documentación histórica fechada y los artefactos científicos no se
reescriben. Este plan y sus enlaces se guardan en Git; los pesos y capturas
conservan sus ubicaciones locales. En el corte documental original, E1–E7
estaban pendientes de implementación o evaluación. El estado vigente se recoge
al comienzo del documento: E1 y E2 están integradas en la base local verificada;
E3 conserva las verificaciones de la revisión compacta con selector; el cierre
vigente a 1 s fijo pasa regresiones y comprobaciones de navegador, sin commit.
E4–E7 continúan
pendientes.
Los hallazgos de auditoría, intervalos anotados y resultados observados de E2
se conservan en su protocolo y guía, sin reescribir este corte histórico.

## 12. Nota de continuidad · 09/11/2026 · E5-A

Este apunte conserva los cortes históricos anteriores. La base local verificada
es `develop`, commit `715c0a0781f67caaf4ad614fe5709dc511dec96a`, merge de la
PR #166. Contiene E4-B, E4-C1, E4-C2, E4-C3 y la corrección de rutas; se han
comprobado sus ancestros, incluidos `d34831632b9f230f57bc206ca972c1c717faa766`
y `2f95aab1a510a05de1aae0036587418ea25d855d`. La referencia local
`origin/develop` coincide con esa base. El acceso remoto autenticado no está
disponible: esto acredita la integración local, no el estado actual del servidor.

E5-A se desarrolla en `feat/ensemble-ritmos-e5a`, sin commit ni publicación.
La auditoría documenta 30 entradas y 27 artefactos entrenados distintos, con
duplicaciones V1/V2/C1 identificadas. El diagnóstico utiliza exclusivamente
predicciones archivadas, con 1.154 soportes comunes de validación: ocho
participantes, solo dos con AFIB. No demuestra superioridad de una combinación
nueva. C2/42 corrige 22 errores de V3 pero introduce 21, incluidos 19 AFIB
clasificados como N; esa contrapartida se conserva en el análisis.

La [comparación E5-B propuesta](../ml/e5b_protocolo_propuesto.md) contempla V3,
individuales, pesos iguales, proporcionales a Macro-F1 y una búsqueda acotada
de pesos sobre el mismo conjunto. Es exploratoria, declara la reutilización
de validación y sigue **NO EJECUTADA**: no se han ajustado nuevos pesos,
calibradores ni umbrales.

Se reconstruyen cuatro decisiones archivadas de V3 —TN, TP, FP y FN— con su
aritmética original. La [preparación de explicabilidad](../ml/e5a_explicabilidad_y_criterio_experto.md)
separa cálculo, atribución al ECG e interpretación sanitaria. El
[protocolo E6](../ml/e6_protocolo_explicabilidad_propuesto.md) y la
[ficha para revisión experta](../ml/e6_ficha_revision_experta.md) son propuestas:
atribuciones no calculadas, mediciones fisiológicas no disponibles y revisión
de Carlos pendiente. No se atribuye a Carlos ninguna regla o aprobación.

El [inventario](../ml/e5a_inventario_modelos_ritmo.md) y la
[compatibilidad/complementariedad](../ml/e5a_compatibilidad_y_complementariedad.md)
recogen fuentes, límites y reproducción. Las evidencias quedan fuera de Git en
`private/e5a-auditoria-ensemble/revision-20261109-01/`; el informe y las fichas,
en `artifacts/tfg/e5a_ensemble_explicabilidad/revision-20261109-01/`.
E5-A no carga modelos, ejecuta inferencias o atribuciones, abre test reservado
ni modifica la aplicación, FC/R-R o las evidencias congeladas de E4. E5-B y E6
quedan pendientes de autorización; E7 no se ha iniciado.

## 13. Continuidad · 09/11/2026 · cierre E5-A y alcance E5-B ampliado

Este apunte se añade sin reescribir el corte anterior. E5-A se prepara para
conservar íntegramente en un único commit local de `feat/ensemble-ritmos-e5a`,
con base `715c0a0781f67caaf4ad614fe5709dc511dec96a`; la integración local E4
mediante PR #166 sigue acreditada. No se publica ni se crea una PR en este paso.

El inventario de 30 entradas/27 artefactos, los 14 comparadores sobre 1.154 soportes
y las cuatro fichas TN/TP/FP/FN conservan sus evidencias. La revisión02 del informe
lee metadatos desde recibos y se conserva junto a la 01; las 96 regresiones son
pruebas únicas de software, no inferencias nuevas. Las comprobaciones de este
cierre se archivan aparte en `private/e5a-auditoria-ensemble/revision-20261109-03/`.

El [protocolo E5-B](../ml/e5b_protocolo_propuesto.md) sustituye prospectivamente
el alcance mínimo anterior por tres niveles: **A**, V3+C2/42; **B**, una
representación por familia compatible; **C**, todos los checkpoints elegibles,
con contraste plano/jerárquico. Hasta 14 checkpoints de ocho familias, 13 con
scores/márgenes archivados y RF10 condicionado. V3 no se suma a sus propios
miembros C1. Elegibilidad, elección de conjunto, calibración y ponderación se
distinguen, con controles individuales y tres reglas de pesos comparables.

Los límites de ajuste y de predicciones adicionales se fijan por nivel antes
de ejecutar. La próxima autorización propuesta es solo A, desde scores
archivados: máximo 16 calibradores, ocho vectores proporcionales y 88 evaluaciones
de rejilla incluyendo sensibilidad, cero inferencias base y cero búsqueda de
umbral. B/C no dependen de que A mejore a V3; requieren una autorización posterior.

E5-B y E6 siguen **NO EJECUTADOS**. La muestra de validación reutilizada, con
solo dos participantes AFIB, no acredita generalización clínica. La explicabilidad
futura debe enlazar expertos, señal y revisión sanitaria real; no se atribuyen
a Carlos dictámenes pendientes. Aplicación, FC/R-R, pesos, umbral y evidencias
congeladas E4 no cambian; tampoco se abre test reservado ni se inicia E7.
