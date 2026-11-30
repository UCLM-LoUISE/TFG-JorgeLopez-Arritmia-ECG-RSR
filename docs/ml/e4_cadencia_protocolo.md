# E4-A · Protocolo previo de cadencia de V3

Fecha: 04/11/2026. Base verificada `826bb7e2c7c71dad4bdacc7b03d9fa6517b8004b`,
merge de PR #162 en `develop`, con E1, E2 y E3 ancestrales. Rama:
`feat/estudio-cadencia-afib-e4`. La autorización es el encargo explícito del autor
y su prompt E4-A, SHA-256
`1b09e8763a419cc89a63edef797e5b9881ec342c3d74e3c12259f6fd273f2da2`.

Este protocolo se escribe **antes de cualquier forward nuevo**. El comando
`freeze` materializa un manifiesto privado inmutable con la selección, hashes
de fuentes, particiones, código, modelo, política, este documento y autorización.
El ejecutor verifica ese manifiesto antes de operar; el informe de resultados
publicará su hash. No se modificará la selección después de consultar scores.

## Pregunta y alcance

¿Analizar los últimos 10 s con mayor frecuencia reduce el retraso observado sin
deteriorar errores, cobertura o funcionamiento? Se conserva el contexto de 10 s:

| Política experimental | Contexto | Salto | Origen | Entrada nativa |
| --- | ---: | ---: | ---: | --- |
| A, referencia | 10 s | 10 s | 0 | 3600 muestras MLII/mV, 360 Hz |
| B | 10 s | 2 s | 0 | idéntica preparación |
| C | 10 s | 1 s | 0 | idéntica preparación |

Ventanas semiabiertas `[fin−3600,fin)` en ticks originales; fin múltiplo de
3600/720/360 según política. La ventana debe estar íntegramente dentro del
alcance seleccionado. No se desplaza la rejilla al inicio de una arritmia ni se
rellenan colas. Cambiar el salto no prueba que 10 s sea una duración óptima ni
que una actualización cada segundo detecte AFIB en un segundo.

La aplicación conserva 10/10, FC visual a 1 s, cálculo FC/R-R, mosaico, vistas
5/8/10/20 s y demostraciones E2. No hay entrenamiento, ajuste de umbral, búsqueda
de pesos, test reservado, nuevas adquisiciones humanas ni MQTT físico.

## Modelo y barreras de integración

V3: `own-nafib-c1-mean3-v3`, versión `20261030-v3-local`. Tres CNN C1, semillas
42/43/44, épocas 6/5/13; CPU, FP32, evaluación, sin gradientes, cuatro hilos
Torch y un hilo interop. Orden de clases `[N, AFIB]`. Se usa
`math.fsum(scores_AFIB) / 3.0`, con comparación estricta
`score > 0.21533401574318606`; la igualdad produce N. No se usa argmax.

| Identidad | SHA-256 |
| --- | --- |
| Manifiesto de modelo | `81646069249c26cef651758791aaceddda439f25f44b021f07f434363d6b9276` |
| Ensemble | `d892fdde6af90747b5ae8fe13ed942b9d9fae98b699032f0b7b5ec2f96da01b0` |
| Preparación científica | `058efc1de53b4a617f12548f9dd80be4f2aab70a7047f121834e3bb00d5d9138` |
| Política de decisión | `cfa878fe989e21c377e912cecac08c6aa6b2851720a9b74ac21785cac6ed41d4` |
| Partición | `28459b8816b6fd50f7a2c4d0860001f6488f4273b93f7c99b9f814311807af6c` |

La preparación nativa productiva exige inicio múltiplo de 3600; la guardia V2
exige duración=salto=10 s y una identidad temporal fija. Las sesiones V3 limitan
las operaciones a `ceil(duración/10 s)`. Los generadores web consumen y descartan
ventanas no solapadas. Por tanto, no basta con cambiar un temporizador.

E4 usa un adaptador temporal explícito y un diario propios: valida fuente,
canal, época, reloj, rango, rejilla y soporte, y reutiliza el núcleo numérico
`own_preparation._finish` sin copiarlo ni modificarlo. No simula que una sesión
productiva aceptó una ventana solapada. Conserva las verificaciones del paquete,
pesos, permisos de lectura y STOP. Los permisos y diarios anteriores no cambian.

## Selección congelada y presupuesto

Se verifica primero la partición y `mitbih_library.read_authority`. Solo después
se leen HEA/ATR/DAT de los registros permitidos. La lectura de DAT para comprobar
hash abarca el fichero autorizado; su decodificación se hace por páginas de
hasta 7200 muestras, conservando un búfer acotado. Las anotaciones se entregan
al evaluador, nunca al modelo.

Conjunto principal: **108, 116, 118, 203, 209, 212, 217, 233**, ocho registros y
ocho participantes de validation, canal 0 MLII, alcance original `[0,650000)`
ticks por registro. Se incluyen todos, sin selección por predicción. Validation
ya se reutilizó para desarrollo; no es test independiente ni validación externa.

Diagnóstico separado, train: 100 `[10,50)` s, 210 `[1120,1160)` s,
201 `[450,550)` s y 202 `[1120,1175)` s. Se verificó N→AFIB→N para 202;
201 conserva N→AFIB→NOD→N. **201 y 202 comparten participante**.

| Población | A: 10 s | B: 2 s | C: 1 s |
| --- | ---: | ---: | ---: |
| Cada registro validation | 180 | 898 | 1796 |
| Validation total | 1440 | 7184 | 14368 |
| 100 | 4 | 16 | 31 |
| 210 | 4 | 16 | 31 |
| 201 | 10 | 46 | 91 |
| 202 | 5 | 23 | 46 |
| Total MIT-BIH | **1463** | **7285** | **14567** |

Se calculan 14567 ventanas únicas en la rejilla de 1 s y se reutilizan 8748
resultados idénticos en A/B, con procedencia de fuente, canal, soporte, tensor,
preparación y miembros. Una reutilización no añade forwards ni mide inferencia.
Máximo autorizado: **18000 ensembles / 54000 miembros**, incluidos fallos y
repeticiones. Reserva técnica máxima: 300 ensembles, dentro del techo.
Plan efectivo: 48 repeticiones (seis por registro validation de `[10,20)` s),
etiquetadas en orden fijo A,B,C,C,B,A, sobre el mismo soporte independientemente
del resultado. Total planificado: **14615 ensembles / 43845 miembros**.
No se repite por desacuerdo del modelo. Una interrupción no borra reservas.

Dispositivo: captura archivada `issue108_subject01/issue108_I3/samples.csv`,
ya utilizada en E3. Solo auditoría de reloj, continuidad y preparación productiva
de 17 intervalos alineados `[410,420)` … `[570,580)` s del reloj original.
**Cero forwards del dispositivo** en esta campaña. No se extiende el adaptador
ADC a solapamiento: sus guardas actuales permanecen intactas. Sin etiquetas
independientes no hay métricas clínicas N/AFIB ni retrasos del dispositivo.

## Causalidad y paridad

Cada entrada nativa contiene únicamente las 3600 muestras anteriores a su fin;
la frontera acreditada es ese fin. Una página precargada no permite acceder a
su futuro. El filtro Butterworth causal de orden 2, 40 Hz, reinicia su estado con
la primera muestra de cada ventana. La normalización z-score usa la ventana
completa cerrada; no hay salida antes de completar el contexto. No hay soporte
futuro de amplitud ni calentamiento exterior numérico.

En ADC se conserva el antecedente real contiguo cuando hace falta, interpolación
interior y retención derecha máxima de 15 ms. La frontera observada puede ser el
sucesor o EOF acreditado; su amplitud no participa en la ventana anterior.

Paridad del tensor: igualdad exacta de SHA-256 frente a `prepare_mitbih` en todas
las ventanas comunes alineadas. Repeticiones: logits/scores por miembro y score
final con `atol=1e-7`, `rtol=1e-6`, identidad de decisión y tensor exactos.
Las pruebas artificiales alteran muestras posteriores a la frontera y exigen
que no cambien entradas anteriores. No se promedian discrepancias de paridad.

## Métricas fijadas

**Ventanas.** Matriz N/AFIB, macro-F1, sensibilidad y precisión AFIB, especificidad,
soportes por clase/registro/grupo, solo en ventanas puras. Mixtas conservan
fracciones y etiquetas; NOD/AFL/P/VT/otros/desconocido no se convierten en N.
Se cuentan previstas, completas, clasificadas, abstenciones, fallos, descartes
y pendientes; cobertura condicionada y sobre todas las oportunidades. Train y
validation se presentan por separado. Más ventanas no son más pacientes.

**Episodios.** Se conserva cada episodio AFIB, aunque sea corto u omitido. Una
detección nueva requiere una salida AFIB disponible durante el episodio, soporte
que lo solape y ausencia de estado positivo preexistente. Un positivo previo no
recibe retraso cero. Salidas posteriores al final se registran como tardías.
Se separan inicios observados, presentes al inicio/después de cobertura desconocida
y censura por el final del alcance. Retraso = disponibilidad causal − inicio
anotado; nunca inicio del rectángulo. Se comparan episodios detectados por ambas
políticas y se muestran ganados/perdidos. AFIB→NOD no es recuperación a N.

Hay 45 episodios AFIB de validation en solo dos grupos: 21 en 203 y 24 en 217.
El primero de 203 procede de cobertura desconocida y el último alcanza EOF.
Quince episodios duran menos de 10 s. Ninguno de ambos registros tiene N anotado:
la carga de falsos avisos sobre N y la detección AFIB proceden de grupos distintos.
No se estimarán intervalos de confianza sobre ventanas solapadas.

**Tiempo común.** Rejilla de segundos enteros del tiempo original dentro del
mismo alcance para las tres políticas. Sus recuentos representan segundos
muestreados, no integración exacta. El estado se aplica solo hacia adelante desde
su disponibilidad; expira al llegar una nueva respuesta, a disponibilidad+salto+8 s
o al fin del alcance. Fallo/abstención elimina el estado disponible. Calentamiento,
huecos y ausencia de análisis permanecen no disponibles. Falso aviso: secuencia
contigua de puntos con AFIB predicha y referencia N; se divide por horas N del
denominador común. Se informa carga positiva durante N, omisión temporal AFIB,
oscilaciones, cobertura y resultados por participante. Sin histéresis ni votos.

## Medición, simulación y recursos

Se miden con reloj monótono local carga fría, preparación, cada miembro,
combinación y operación completa (incluidas comprobaciones/contabilidad), con
p50/p95/máximo/n. El total por operación excluye lectura RAW, cola, transporte y
pintado; el tiempo global de campaña sí incluye lectura. La carga fría medida
empieza después del hash inicial del manifiesto congelado y de abrir el diario.
El coste del ejecutor E4 incluye sus guardas adicionales y no se atribuye a la
red ni al rendimiento exacto de producción. Las 48 repeticiones no se presentan como entrenamiento ni como
evaluación clínica. CPU se obtiene de tiempo de proceso; memoria máxima mediante
`resource.getrusage` y memoria muestreada del proceso cuando esté disponible,
indicando método y duración. No se atribuye a un muestreo un pico exacto.

La reconstrucción de llegadas a velocidad 1× y disponibilidad es **simulada** a
partir de costes locales medidos: un trabajador, ocho pendientes más uno activo,
timeout cliente de 8 s desde despacho (no desde entrada a cola), RPC 30 s.
Cola llena conserva descarte. Timeout invalida la sesión y descarta respuestas
tardías; fixtures prueban STOP, trabajador lento y pérdida de proceso. No se
aumentan esos límites. La última operación completa puede terminar después de
EOF para registrar su tardanza; no extiende el tiempo evaluado ni la lectura.
No hay transporte, recepción ni pintado de navegador medidos en esta campaña.

Ejecución serial, CPU, sin campañas paralelas y con límite de memoria propio.
Los servicios habituales 4000/5173 y sus sesiones permanecen intactos. Los
artefactos de E4 no son dependencias del frontend.

## Regla de decisión y reproducción

Se mantiene A. Una candidata solo puede recomendarse para revisión si reduce el
retraso en episodios emparejados sin deterioro observado en cobertura, episodios
omitidos, falsos avisos ni carga positiva sobre N, y con cola/cancelación/coste
compatibles. Se exige reducción de la mediana de retrasos emparejados y que
ninguno de esos episodios empeore. También se conserva la cobertura de ventanas
puras elegibles. Ante compromisos se conserva A; no se inventan tolerancias a
posteriori. Entre candidatas indistinguibles se prefiere menor coste; evidencia
insuficiente implica inconclusión, no equivalencia. Ningún resultado activa B/C.

Desde la raíz, con el entorno existente:

```bash
.venv-ritmos/bin/python -B scripts/e4_cadencia.py freeze
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_e4_*.py' -v
.venv-ritmos/bin/python -B scripts/e4_cadencia.py run
.venv-ritmos/bin/python -B scripts/e4_cadencia.py report
```

`freeze` rechaza sobrescrituras; `run` rechaza repetir una campaña terminada y
no reintenta operaciones fallidas silenciosamente. Datos técnicos y diarios en
`private/e4-cadencia-afib/`; figuras SVG/PNG y guía en
`artifacts/tfg/latencia_afib_e4/`. No se guardan CSV/JSON en la carpeta visual.
El informe de resultados distingue lo ejecutado, lo simulado y lo pendiente.
