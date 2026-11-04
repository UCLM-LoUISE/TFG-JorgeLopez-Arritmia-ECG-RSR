# E2 · Demostración reproducible de N, AFIB y cambio de ritmo

Actualizado el **4 de noviembre de 2026**. Esta guía acompaña el
[protocolo previo y el inventario completo](demo_n_afib_e2_protocolo.md).
La selección quedó fijada por las anotaciones antes de ejecutar V3. Los tres
recorridos son tramos reales de MIT-BIH Arrhythmia Database, conservan su reloj
y amplitudes originales y no concatenan registros.

## Qué se puede enseñar

| Acceso de Replay | Registro / grupo | Split | Tramo original | Referencia del tramo |
| --- | --- | --- | --- | --- |
| Caso N · referencia anotada | 100 / `mitdb_subject_100` | train | 00:10–00:50 · 40 s | N |
| Caso AFIB · referencia anotada | 210 / `mitdb_subject_210` | train | 18:40–19:20 · 40 s | AFIB |
| Caso mixto · referencia anotada | 201 / `mitdb_subject_201_202` | train | 07:30–09:10 · 100 s | N→AFIB→NOD→N |

Canal de los tres casos: **MLII, índice 0, mV, 360 Hz**. Son tres participantes
distintos. El registro 202 pertenece al mismo participante que 201; no se cuenta
como un cuarto sujeto independiente.

N es la etiqueta de **ritmo** de las anotaciones de referencia; no equivale a
ausencia de cualquier anomalía cardíaca. El control AFIB corresponde al recorte
seleccionado: el registro 210 también contiene otros ritmos fuera de ese rango.

El caso mixto incluye **NOD, ritmo nodal**, entre AFIB y la vuelta a N. Se conserva
sin convertirlo en una de las clases binarias. No hay entre los datos autorizados
un N→AFIB→N directo que aporte una ventana pura de los tres estados con el paso
actual de 10 s; el protocolo explica por qué los candidatos de 202 no cumplen
esa condición. El recorrido 201 permite mostrar ambos ritmos y la transición
real con su estado intermedio.

## Preparación

1. Sigue el [arranque local de V3](GUIA_USO_MODELO_PROPIO_V3.md#arranque).
   Para esta demostración usa el backend con `ECG_MQTT_DISABLED=true`.
   Si hay servicios habituales activos, utiliza instancias y puertos separados.
2. Comprueba que están disponibles el RAW MIT-BIH autorizado, el entorno Python,
   el paquete operativo V3 y los tres checkpoints originales. Estos artefactos
   locales no se incorporan a Git ni se descargan al seleccionar un caso.
3. Abre la aplicación. E1 prepara V3 automáticamente; **V3 preparada** confirma
   la carga. La selección del caso no reproduce señal ni inicia clasificaciones.

La aplicación utiliza la CNN 1D multiescala · ensemble v3: tres redes C1, semillas
42/43/44, épocas 6/5/13. E2 añade recorridos de demostración y sus límites;
no actualiza el algoritmo, pesos, preparación, umbral, política temporal ni FC/R-R.
La identidad completa está congelada en el protocolo.

## Recorrer cada caso

1. Entra en **Replay → MIT-BIH** y selecciona **Caso N**, **Caso AFIB** o
   **Caso mixto**. El registro queda preparado y pausado en el inicio de su tramo.
2. Espera **V3 preparada** y verifica en pantalla el caso, registro y rango.
3. Pulsa **Iniciar sesión** y después **Reanudar**, a velocidad **1×**.
4. Observa por separado **Referencia anotada** y **Resultado del modelo**.
   Cada resultado corresponde a un intervalo original completo de 10 s.
   La primera salida requiere reunir ese intervalo; no aparece al cargar el caso.
5. Deja terminar el recorrido. Se detiene en el final del recorte y conserva los
   resultados. Este final no significa que haya terminado todo el registro MIT-BIH.
6. Abre **Historial** para revisar ventanas, referencias y predicciones, incluidos
   desacuerdos y resultados no disponibles. Selecciona después otro caso para
   prepararlo y realiza un nuevo inicio explícito.

Los controles **5/8/10/20 s** cambian cuánto ECG se ve. El modelo conserva contexto
10 s, paso 10 s y origen cero. El resaltado utiliza únicamente una predicción AFIB
válida del modelo y los límites originales de su ventana; no copia la anotación
de referencia ni delimita con exactitud el episodio fisiológico.

**Pausa y STOP:** pausar Replay detiene el avance e invalida la sesión de análisis
según el comportamiento existente. Para volver a clasificar, pulsa **Iniciar
sesión** y luego **Reanudar**. **Detener sesión** tiene prioridad y conserva los
resultados aceptados. Seek, cambio de caso/fuente/modelo y respuestas tardías deben
mantener el aislamiento entre sesiones; reanudar el trazado por sí solo no reactiva
una sesión detenida. E1 conserva su recuperación tras una interrupción del trabajador.

## Qué ventanas contiene la demostración

Todos los límites son semiabiertos `[inicio, fin)` y permanecen en el reloj
original. Ninguno de los tres recortes seleccionados tiene cola incompleta.

| Caso | Ventanas, segundos | Referencia |
| --- | --- | --- |
| A | 10–20; 20–30; 30–40; 40–50 | N; N; N; N |
| B | 1120–1130; 1130–1140; 1140–1150; 1150–1160 | AFIB; AFIB; AFIB; AFIB |
| C | 450–460; 460–470; 470–480; 480–490; 490–500 | N; N; mixta N/AFIB; AFIB; AFIB |
| C | 500–510; 510–520; 520–530; 530–540; 540–550 | AFIB; mixta AFIB/NOD; mixta NOD/N; N; N |

El caso C cambia de referencia en 477,263889 s (N→AFIB), 514,077778 s
(AFIB→NOD) y 523,297222 s (NOD→N). Esas fronteras no se desplazan para coincidir
con el modelo. Las tres ventanas mixtas no reciben un FP/FN binario.

## Resultado observado y evidencia

La comprobación final se completó el 04/11/2026 mediante **Chrome real**, servicio
productivo aislado en loopback:4018, pesos locales, **1× y MQTT desactivado**.
Los tres recorridos terminaron en 50, 1160 y 550 s respectivamente, conservaron
el Historial y dejaron sus sesiones en estado STOPPED. Se recibieron las
**18 respuestas disponibles previstas, todas HTTP 200**, con los mismos
ticks, identidad V3, preparación y política fijados antes de ejecutar.

| Caso | Ventanas completas | Predicciones observadas, en orden temporal | FP/FN en ventanas puras | No disponibles |
| --- | ---: | --- | --- | --- |
| A | 4 | N, N, N, N | FP = 0 sobre 4 N; sin ventanas AFIB | 0 |
| B | 4 | AFIB, AFIB, AFIB, AFIB | FN = 0 sobre 4 AFIB; sin ventanas N | 0 |
| C | 10 | N, N, N, AFIB, AFIB, AFIB, AFIB, N, N, N | FP = 0 sobre 4 N; FN = 0 sobre 3 AFIB; excluir las 3 mixtas | 0 |

Detalle del recorrido C, manteniendo las transiciones:

| Intervalo original, s | Referencia | Predicción V3 | Lectura del resultado |
| --- | --- | --- | --- |
| 450–460 | N | N | Coincide en ventana pura |
| 460–470 | N | N | Coincide en ventana pura |
| 470–480 | N→AFIB | N | Mixta: no asignar FP/FN binario |
| 480–490 | AFIB | AFIB | Coincide en ventana pura |
| 490–500 | AFIB | AFIB | Coincide en ventana pura |
| 500–510 | AFIB | AFIB | Coincide en ventana pura |
| 510–520 | AFIB→NOD | AFIB | Mixta: no asignar FP/FN binario |
| 520–530 | NOD→N | N | Mixta: no asignar FP/FN binario |
| 530–540 | N | N | Coincide en ventana pura |
| 540–550 | N | N | Coincide en ventana pura |

En estos tres recorridos hay 15 ventanas puras: 8 N y 7 AFIB, todas coincidentes
con la referencia. Este recuento pertenece exclusivamente a los recortes fijados
de entrenamiento. No se calcula macro-F1 global ni se extrapola a otras señales.
Las tres predicciones mixtas se conservan sin presentarlas como aciertos binarios.

### Inicio de AFIB: alcance del recuento y demora observable

La revisión de las 18 respuestas originales contra las ventanas congeladas
confirma **0 FP y 0 FN en las 15 ventanas puras**. Excluir las ventanas mixtas
de ese recuento no significa que el modelo reconozca inmediatamente una transición.

En el caso C, la referencia AFIB empieza en **477,263889 s**. La ventana
**470–480 s devuelve N**, aunque sus últimos **2,736111 s contienen AFIB**.
La primera ventana clasificada AFIB es **480–490 s**; el sistema necesita reunirla
hasta 490 s antes de emitir ese resultado. Entre el inicio anotado y ese límite
transcurren **12,736111 s de señal**, a los que se añade el procesamiento y la
entrega. Este cálculo no mide la latencia de extremo a extremo del navegador.

Ese tramo inicial de AFIB no queda reconocido como AFIB por la ventana mixta.
No se registra como FN de ventana pura bajo el protocolo congelado, pero es una
limitación temporal explícita, no un acierto ni una garantía de ausencia de
omisiones. Tampoco la salida N de una ventana previa describe necesariamente el
ritmo en el instante actual. El binario no identifica NOD ni todas las arritmias.

Para la presentación, A/B muestran aciertos en estados estables y C permite
explicar tanto el cambio de resultado como esta demora. Se mantiene la selección
previa por anotaciones, sin sustituir casos tras conocer predicciones. Evaluar
latencia de detección, episodios omitidos y ventanas alternativas pertenece a
una evaluación posterior; esta revisión no ejecuta nuevos forwards ni modifica
el modelo o su política temporal.

### Incidencia técnica de la automatización

La primera pasada de A se interrumpió después de tres ventanas completas. El
auditor de navegador contabilizaba las solicitudes CORS `OPTIONS` junto a los
`POST` de inferencia y disparó prematuramente su STOP de protección. Es una
incidencia del contador de la comprobación; no se cambió la aplicación, el modelo
ni la selección de casos para corregirla.

Se conservaron `browser-real-pass.json` y la exposición de tres operaciones
completas / nueve forwards iniciales. El auditor corregido filtra `POST`.
Se realizó una repetición idéntica de A para completar su recorrido, seguida
de las primeras pasadas de B y C, sin buscar un resultado distinto. Las tres
ventanas repetidas de A dieron N con scores exactamente iguales en ambas pasadas.

`journal-accounting.json`, contrastado con las respuestas HTTP, confirma:

| Ejecución | Operaciones completas | Forwards completos | Motivo de cierre |
| --- | ---: | ---: | --- |
| A inicial, interrumpida por el auditor | 3 | 9 | STOP explícito técnico |
| A repetida, recorrido completo | 4 | 12 | Final del recorte |
| B, recorrido completo | 4 | 12 | Final del recorte |
| C, recorrido completo | 10 | 30 | Final del recorte |
| **Total real de E2** | **21** | **63** | Cuatro sesiones detenidas |

Las 21 operaciones tienen los tres miembros completados: **0 operaciones
parciales, fallidas o canceladas**. La interrupción inicial ocurrió entre ventanas.
Las respuestas observadas corresponden a operaciones ejecutadas; no se sustituyeron
por predicciones archivadas. La repetición técnica cuenta como nuevos forwards.
Los 21 identificadores de operación HTTP son únicos y coinciden uno a uno con
los diarios: **0 reutilizaciones** de resultados en estas comprobaciones.

Los registros técnicos se conservan en
`private/demo-n-afib-e2/browser-real-pass.json` (primera pasada) y
`private/demo-n-afib-e2/browser-corrected-pass.json` (auditor corregido).
El inventario, selección y congelación de identidades están en la misma carpeta.
La guía visual y las capturas se guardan en `artifacts/tfg/demo_n_afib_e2/`.
Ambos directorios permanecen
fuera de Git. La entrega visual no contiene CSV/JSON.

Huellas de la evidencia final:

| Archivo técnico local | SHA-256 |
| --- | --- |
| `browser-real-pass.json` | `a5fc473606ea461bb573997e22d4949e82800080ec3b4bbb02f9555c321d4025` |
| `browser-corrected-pass.json` | `2562190564e9f9148e815af14e88c02681719d0c7085f678e1bfbf386859be37` |
| `journal-accounting.json` | `f093571e6a51837c716b0741b5bc4eef8434ab5e8e30867ce0f7994924efcf56` |

Se consiguieron los tres objetivos observables: **recorridos completos**,
**N y AFIB coincidentes en los controles estables**, y **ambos resultados dentro
del mismo recorrido mixto**, incluyendo N posterior. La referencia de ese
recorrido mantiene NOD y las tres ventanas mixtas; no se afirma una transición
binaria directa ni una delimitación exacta del episodio.

### Verificación de software y navegación

| Comprobación | Resultado | Tipo de evidencia |
| --- | --- | --- |
| Suite completa del frontend | 514/514, 28 archivos | Datos, relojes y servicios simulados; incluye recuperación E1, FC/R-R, historial y resaltado |
| Backend: biblioteca MIT-BIH y sesiones V3 | 30/30 | Trabajadores/datos simulados; sin forwards adicionales |
| Inventario y selección | 7/7 | Anotaciones artificiales para cubrir huecos, desconocido, NOD, alineación y colas |
| Lint, build y `git diff --check` | Correctos | Código y empaquetado |
| Chrome: 5/8/10/20 s en ambos temas | 8 vistas, sin desbordamiento horizontal | Navegador real; análisis detenido |
| Chrome: seek, reinicio y pausa en A/B/C; Directo→Replay | Correctos, 0 peticiones de inferencia y 0 forwards nuevos | Navegador y lector reales, comparando contadores antes/después |
| Chrome: ancho de 1280 px | Tres accesos visibles, sin desbordamiento horizontal | Navegador real |

La navegación rápida detectó una carrera: cancelar una página en el navegador
podía terminar antes de cerrar el lector del backend. Un seek seguido de reinicio
recibía `429 replay_busy`. Se corrige solo en la lectura de biblioteca: hasta
cinco intentos, esperas de 100/200/400/800 ms, cancelables y ligadas a la generación
y al permiso vigente. No se reintentan inferencias, errores de integridad, permisos
ni otros errores HTTP. Nueve regresiones cubren recuperación, agotamiento,
cancelación, cambio de fuente y caducidad durante la espera.

La comprobación anterior al arreglo se conserva en
`private/demo-n-afib-e2/browser-controls-before-read-fix.json`; la posterior,
en `browser-controls.json`, confirma tres recorridos de controles y cero
inferencias adicionales. No fue necesario repetir las pasadas del modelo.

El inventario y sus siete pruebas sintéticas verifican selección y límites sin
usar pesos. La pasada anterior verifica además navegador, servicio y pesos reales.
Estos resultados de demostración sobre entrenamiento no constituyen una nueva
evaluación independiente, una métrica global ni una validación para decisiones
asistenciales. E3–E7 permanecen fuera de esta entrega.

## Cierre mínimo y contraste de evidencia · 04/11/2026

Revisión posterior a las comprobaciones anteriores. Rama
`feat/demo-ritmos-n-afib-e2`, HEAD/base `94575bc443d7416e4bdbe4950bbdb036028b7094`,
merge de E1 mediante PR #160. E2 queda lista para un commit y PR dentro de su
alcance académico; **no se ha creado commit ni realizado push, PR o merge**.
E3–E7 siguen pendientes. La conclusión del plan se ha corregido para reflejar
ese estado, conservando su corte histórico.

### Corrección del reloj

`DataSourceControls.formatClock` calculaba los minutos antes de redondear los
segundos. El mismo código ya estaba en la base `94575bc`: el defecto no nace
en E2. Se añadió primero la regresión al arnés existente
`signalHierarchy.test.js`: fallaron los tres grupos de cambio de minuto y
pasaron los dos de valores ordinarios/progreso. Después se corrigió solo el
formato, redondeando a décimas enteras antes de separar minutos y segundos.

| Entrada | Antes | Después |
| --- | --- | --- |
| 59 950 ms | `00:60.0` | `01:00.0` |
| 479 999 ms | `07:60.0` | `08:00.0` |
| 1 139 999 ms | `18:60.0` | `19:00.0` |

Se verifican ambos lados de los tres límites, ceros, valores ordinarios,
minutos de tres cifras y entradas negativas/no finitas. Progreso y callback
de seek conservan sus valores originales, aunque el texto redondeado coincida
con el minuto siguiente. No cambian ticks, muestras, rangos ni modelo. La
comprobación usa el componente real con estados fabricados; no es una nueva
captura de navegador ni una ejecución de inferencia.

### Evidencia existente contrastada

| Evidencia | Resultado del cierre |
| --- | --- |
| `browser-real-pass.json`, `browser-corrected-pass.json`, `journal-accounting.json` | **PASS**: hashes publicados idénticos |
| `annotation-inventory.json`, `annotation-selection.json`, `execution-freeze.json` y protocolo previo | **PASS**: hashes congelados y enlaces entre documentos idénticos |
| Catálogo, splits, fuentes de desarrollo y script selector | **PASS**: hashes iguales; selección A/B/C intacta |
| Manifiesto, política, tres checkpoints y nueve RAW HEA/ATR/DAT de A/B/C | **PASS**: lectura para hash, sin cargar ni ejecutar el modelo |
| Cuatro diarios SQLite, abiertos con `mode=ro` | **PASS**: idénticos al accounting guardado; cuatro sesiones STOPPED |
| Operaciones y miembros | **PASS**: 3 iniciales A + 18 finales = 21 operaciones únicas / 63 miembros completados; cero parciales, fallidas, canceladas o reutilizadas |
| Tres ventanas repetidas de A | **PASS**: mismo contexto, preparación, tensor, logits, scores y clase; sesiones/operaciones distintas. No se cuentan como evidencia independiente adicional |
| Fuente, canal, ticks, sesión, modelo, preparación y política de las respuestas | **PASS**: coinciden con la congelación; OPTIONS no se cuentan como operaciones |
| Referencia y predicciones | **PASS**: 15 ventanas puras train (8 N y 7 AFIB), FP=0/FN=0 solo en ellas; tres mixtas separadas |
| Inicio de AFIB del caso C | **PASS**: N en [470,480), con 2,736111 s finales AFIB; primer AFIB [480,490), demora de señal 12,736111 s más procesamiento/entrega; no es latencia medida de navegador |
| `browser-controls-before-read-fix.json` / `browser-controls.json` | **PASS** de existencia y consistencia: se conserva el fallo previo; el posterior registra ocho vistas, tres casos y cero POST de inferencia nuevos |
| Once PNG, guía visual y enlaces | **PASS** de existencia y legibilidad; sin CSV/JSON en la entrega visual |
| Inmutabilidad histórica de PNG y controles | **NO DISPONIBLE**: no hay hashes publicados previos con los que compararlos; no se inventan huellas retrospectivas |
| `REVISION_E2_DEMOS_N_AFIB_2026-11-04.md` citado por el encargo | **NO DISPONIBLE**: no localizado en Escritorio, Documentos o Descargas; no se atribuyen como comprobadas sus 12 verificaciones independientes |

La nueva auditoría local está en
`private/demo-n-afib-e2/closure-evidence-audit.py` y su salida en
`closure-evidence-audit.json`: **20 grupos PASS, 0 FAIL y 1 NO DISPONIBLE**
(hashes históricos de capturas/controles). El informe externo ausente se
documenta aparte. Son registros nuevos de verificación de archivos existentes;
los originales no se han reescrito. **Este cierre ejecuta cero forwards nuevos.**
El caso C conserva N→AFIB→NOD→N y las limitaciones temporales anteriores.

### Pruebas ejecutadas de nuevo en este cierre

Cada proceso se limitó con `systemd-run --user --scope --quiet
-p MemoryMax=1536M -p MemorySwapMax=0`; los procesos Node/npm añadieron
`env NODE_OPTIONS=--max-old-space-size=1024` antes del comando. Los siguientes
comandos son el contenido ejecutado tras ese prefijo:

| Directorio | Comando | Resultado |
| --- | --- | --- |
| `frontend/` | `node --test --test-name-pattern='Replay clock' src/lib/signalHierarchy.test.js` | Antes: 3 fallos/2 pasan; después: **5/5** |
| `frontend/` | `node --test src/lib/mitbihLibrary.test.js` | **29/29** |
| `frontend/` | `npm test` | **519/519**, 28 archivos; incluye las cinco nuevas regresiones |
| raíz | `node --test backend/test/mitbihLibrary.test.js backend/test/ownV3Inference.test.js` | **30/30**, ejecutores simulados |
| raíz | `python3 -m unittest discover -s scripts -p test_inventory_e2_mitbih.py -v` | **7/7**, anotaciones artificiales |
| `frontend/` | `npm run lint` | **PASS** |
| `frontend/` | `npm run build` | **PASS**, 65 módulos |
| raíz | `git diff --check` | **PASS** |
| raíz | `python3 private/demo-n-afib-e2/closure-evidence-audit.py` | Contraste local de evidencia existente; sin inferencia |

Logs nuevos, ignorados: `closure-clock-before.log`, `closure-clock-after.log`,
`closure-replay-tests.log`, `closure-frontend-tests.log`,
`closure-backend-tests.log`, `closure-python-tests.log`, `closure-lint.log` y
`closure-build.log`, bajo `private/demo-n-afib-e2/`. Las 514 pruebas y capturas
de navegador de la verificación anterior siguen siendo evidencia histórica;
las pruebas actuales no se presentan como una repetición de esas inferencias.

### Alcance candidato a Git

Se mantienen seis archivos nuevos necesarios: `demo_n_afib_e2_guia.md`,
`demo_n_afib_e2_protocolo.md`, `mitbihDemoCases.js`, `mitbihDemoCases.test.js`,
`inventory_e2_mitbih.py` y `test_inventory_e2_mitbih.py`. Con los 14 archivos
modificados, son **20 candidatos**, sin staging. La corrección del reloj
reutiliza un archivo de pruebas existente y no añade otro archivo.

El diff contra `94575bc` comprende presets, límites de Replay, guardas de
selección/cancelación, espera acotada del lector ocupado, estado de fin de
demostración, pruebas, documentación y formato del reloj. La precarga y
recuperación de E1 ya están en la base. Contratos, backend, preparación, modelos,
pesos, FC/R-R, resaltado y política temporal no tienen cambios nuevos en E2.
La revisión conserva el fin exclusivo, descarte de respuestas tardías, vaciado
de inferencias ya pendientes al terminar y acceso al historial.

`private/`, `artifacts/tfg/`, pesos, señales y `frontend/dist/` siguen excluidos
del conjunto candidato. No se han iniciado servicios ni detenido los habituales.
