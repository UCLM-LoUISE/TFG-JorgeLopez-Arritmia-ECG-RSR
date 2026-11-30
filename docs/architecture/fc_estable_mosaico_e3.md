# E3 · Lectura de FC y mosaico permanente

Entrega del **4 de noviembre de 2026**, rama `feat/fc-estable-mosaico-e3`.
Base local verificada: `6f12a8abf46ce45bf74252fb0faa0c7f6997658a`, merge de
PR #161 en `develop`, que contiene E2 (`5f1a64a2eee96d739bb46557918857bff5343f38`)
y E1. E3 parte de la integración local de ambas entregas; no necesita una
rama dependiente de E2. La actualización remota mediante `fetch` no pudo
completarse por falta de autenticación: esta constatación corresponde a Git
local, sin afirmar novedades del servidor.

**Estado de esta revisión:** implementación local, sin staging final, commit,
push, PR ni merge. El cierre acotado del 04/11 adopta una cadencia productiva
fija de **1 s**, sin selector, conservando la distribución compacta. Su
verificación funcional y visual final se describe a continuación. Las comprobaciones de las
dos revisiones anteriores, con selector 500/1000 ms, se conservan como
históricas; no acreditan por sí solas esta interfaz final. Los protocolos y
resultados históricos de E2 permanecen intactos.

## Comportamiento

Antes, la cifra grande seguía cada cambio de la estimación y la leyenda
requería abrir un desplegable. Ahora hay tres niveles:

| Elemento | Contrato |
| --- | --- |
| FC principal | Primera lectura válida inmediata; en continuidad válida, publicaciones separadas al menos 1000 ms monótonos, tomando la última estimación disponible. |
| Última estimación | Número pequeño con la salida más reciente del mismo estimador. Puede diferir temporalmente de la cifra principal. |
| Mosaico | Cinco celdas siempre desplegadas, con intervalo y significado. La celda activa, el color y la etiqueta corresponden a la cifra principal. |

La cifra principal y la última estimación comparten fila cuando hay anchura
suficiente. El mosaico conserva sus cinco celdas visibles, con menos separación.
El periodo fijo permanece visible como **Visual: 1 s**. `StatusPanel` utiliza
`DEFAULT_FC_VISUAL_PERIOD_MS`, cuyo valor es 1000 ms. No existe selector ni
opción productiva oculta de 500 ms. El controlador parametrizado y sus pruebas
de 500 ms se conservan como cobertura interna, sin habilitar esa elección en
la aplicación. **Cálculo y actualización de FC** contiene la explicación y
el soporte de la cifra retenida; Información técnica usa el mismo nombre.
La retención no cambia el muestreo, la velocidad de Replay, el ritmo del
trazado ni las ventanas de IA.
No hay media adicional, interpolación, animación numérica ni alarma nueva.
El cálculo sigue siendo `60000 / media(últimos tres intervalos consecutivos
aceptados)`. El último intervalo y su FC instantánea conservan sus significados
independientes de la cifra agregada y de su publicación visual.

La tarjeta de análisis reúne las acciones de iniciar/detener, configurar e
historial. Los metadatos del modelo y de la fuente se consultan en Configurar;
preparación, errores, avisos de sesión y resultados siguen en la tarjeta.
Se evita repetir el mensaje genérico de espera antes de iniciar V3, sin
ocultar incidencias de datos, pausas, final de reproducción o ventanas en curso.

### Por qué 1 s

Es una decisión de legibilidad y simplificación para este proyecto, apoyada
en ejemplos documentados, sin afirmar una regla universal para los monitores.
El manual Mindray Passport 12m/17m especifica una actualización de la cifra de
FC cada segundo (apéndice A-10). [Manual del fabricante](https://www.mindray.com/content/dam/xpace/en_us/service-and-support/training-and-education/resource--library/technical--documents/operators-manuals-1/legacy/H-046-005013-00-Passport-17m12m-ops-manual-FDA-17.0.pdf#page=334).
La guía de sistemas de esfuerzo de GE describe también una actualización cada
segundo, con un cálculo propio basado en un promedio móvil de 16 latidos
(p. 29). [Guía del fabricante](https://landing1.gehealthcare.com/rs/005-SHS-767/images/45351-CASE-17Nov2022-5-1-Quick-Reference-Guide-LP-Diagnostic-Cardiology.pdf#page=29).

La coincidencia de cadencia no implica equivalencia del cálculo, del detector
o de su validación. E3 conserva el estimador de tres intervalos del proyecto;
no reproduce los algoritmos de esos equipos. El segundo de publicación visual
tampoco equivale a latencia de detección de AFIB: las ventanas de IA siguen
siendo de 10 s y su estudio corresponde a E4.

## Tiempo, soporte y validez

`fcVisualRetention.js` aplica un controlador de última lectura con un solo
temporizador pendiente. Las llegadas no reinician el plazo; al vencer se toma
la última lectura válida, incluso si no llega otra muestra en ese instante.
No se acumula una cola ni se reproducen ticks atrasados al volver de una
pestaña oculta. La cadencia usa reloj monótono; la antigüedad de recepción
continúa usando tiempo de pared. El navegador puede retrasar una publicación:
no se promete tiempo real duro.

Cada lectura retenida contiene valor sin redondeo analítico, contexto,
revisión, tiempo original, recepción y una copia congelada del soporte de
tres intervalos y cuatro eventos. No se copian los buffers de adquisición.
Los detalles de «Cálculo y actualización de FC» explican ese mismo soporte; el último
intervalo recibido se identifica aparte. Una nueva revisión puede tener el
mismo número y distinto soporte. Un tick visual no renueva la recepción ni
convierte una lectura antigua en reciente.

El contexto reúne modo/perfil, identidad original de la observación, fuente,
ejecución, época, reloj, canal y segmento. Así, volver a abrir el mismo nombre
de archivo o hacer seek no permite rescatar una lectura de otra ejecución.
La guarda se aplica también durante el render, antes de los efectos, evitando
un frame con FC ADC al cambiar a una referencia MLII.

| Situación | Presentación conservada |
| --- | --- |
| Desconexión WS/MQTT en Directo, calidad insuficiente, reloj no verificable o error de integración | Retirada inmediata de ambas cifras vigentes; estado neutro y motivo. |
| Sin recepción reciente en Directo | Se conserva la frontera previa: válido hasta 2200 ms inclusive; no válido a partir de 2201 ms. Se comprueba aunque no llegue otra muestra. |
| Pausa o final de Replay | Se permite revisar la última FC histórica válida, rotulada como pausada/finalizada. No se renueva su antigüedad ni se recupera una lectura ya invalidada. |
| Fuente nueva, seek, reinicio o discontinuidad | Se descarta el contexto retenido anterior; solo la nueva estimación válida puede iniciar otro ciclo. |
| Congelar trazado o detener IA | La FC continúa si siguen siendo válidas la recepción y la estimación. |
| Borrar trazado | Se conserva la política existente: borra la vista, no la observación analítica ni su FC. No equivale a reiniciar la fuente. |
| MIT-BIH / referencia MLII | Sigue mostrando «FC no disponible para este perfil»; no hereda FC ni R-R de ADC. |

`useFcVisualRetention.js` limpia temporizadores y el listener de visibilidad
al desmontar; las generaciones canceladas no pueden escribir después. El
contexto de FC no remonta el panel de análisis ni reinicia su sesión.

## Política cromática y distribución

La leyenda y la clasificación comparten las fronteras de
`heartRatePresentation.js`. Para valores positivos y válidos:

| Color | Intervalo, lpm | Significado |
| --- | --- | --- |
| Cian | 25 ≤ FC < 60 | Bajo la referencia |
| Verde | 60 ≤ FC ≤ 100 | En referencia |
| Naranja | 100 < FC ≤ 200 | Sobre la referencia |
| Rojo | FC < 25 o FC > 200 | Extremos definidos por el proyecto |
| Neutro | Sin estimación válida | FC no disponible |

Ausencia, cero, negativos y valores no finitos no se presentan como FC.
La categoría se decide antes de formatear; se conservan las indicaciones
`<`/`>` cuando el redondeo podría ocultar una frontera. No existe un corte en
120 lpm. **Los colores de FC no clasifican N/AFIB**; 25 y 200 son consignas del
proyecto, no umbrales clínicos. La explicación extensa permanece en Información
técnica. En la primera distribución de E3, el contraste medido en Chrome para el mosaico activo fue
≥9,21:1 en su texto secundario y ≥4,28:1 en el borde en tema claro;
en oscuro, ≥9,15:1 y ≥6,37:1, respectivamente. La cifra grande mantiene
≥3,41:1 en claro y ≥7,34:1 en oscuro; son medidas sobre los fondos reales,
no una auditoría global de accesibilidad. La revisión compacta conserva los
tokens de color y tiene comprobación geométrica propia; no se recalcularon
esas ratios y no se presentan como una nueva auditoría de contraste.
Las cifras tabulares y el ancho reservado evitan mover las unidades
al pasar de dos a tres cifras. El mosaico permite desplazamiento vertical
cuando el tamaño de pantalla o el zoom lo requieren. El cierre a 1 s conserva
la tipografía del mosaico: rangos a 0,8125 rem y explicaciones a 0,75 rem.
No se reduce el texto para forzar el encaje de estados ampliados.

## Verificación y evidencia

Las pruebas de reloj son fixtures técnicos identificados. Comprueban los
periodos internos 1000/500 ms, flujo continuo, última lectura, memoria acotada,
inmutabilidad/procedencia, invalidación, caducidad, cambio de contexto,
pausa/EOF, visibilidad, limpieza de efectos y separación de render/publicación.
El arnés del hook ejecuta código productivo con reloj y scheduler artificiales;
no se presenta como React DOM ni como prueba de geometría de navegador.

### Revisión vigente: 1 s fijo sin selector

Respecto a la revisión compacta anterior, este cierre modifica solo
`StatusPanel.jsx`, `TechnicalPanel.jsx`, `signalHierarchy.test.js`,
`styles/app.css` y los dos documentos de E3. Controlador, hook, cálculo
analítico e inferencia permanecen iguales a ese corte.

La suite frontend final completa **564/564 pruebas en 31 archivos**, sin fallos,
omisiones ni cancelaciones; lint, build de 67 módulos y `git diff --check`
correctos. Logs `private/fc-mosaico-e3/fixed1s-tests-final.log`,
`fixed1s-lint-final.log` y `fixed1s-build-final.log`, ejecutados con el límite
de recursos descrito al final de esta guía.

La nueva traza DOM sobre I3, con IA sin iniciar, queda en
`private/fc-mosaico-e3/fixed1s-real.json`:

| Medida de la interfaz final sin selector | Observación |
| --- | ---: |
| Tiempo registrado | 12 036,7 ms |
| Lecturas principales válidas, incluida la primera | 9 (8 cambios posteriores) |
| Lecturas pequeñas válidas, incluida la primera | 94 (93 cambios posteriores) |
| Mínimo entre cambios principales observados en DOM | 999,9 ms |
| Resto de intervalos entre cambios principales | 1000–1013,6 ms, más uno de 2002,8 ms |

El mínimo de 999,9 ms se conserva tal como se midió, sin repetir el ensayo
para sustituirlo por un número favorable. Son tiempos de avisos DOM mediante
`MutationObserver`, sujetos a entrega y resolución; no acreditan por sí solos
el mínimo estricto del controlador. El contrato monótono de 1000 ms se
comprueba con reloj controlado. Una cifra repetida no produce un cambio
numérico: por ello hay un intervalo de aproximadamente 2 s entre cambios.
La primera lectura y las recuperaciones válidas son inmediatas; esta traza
breve no convierte al navegador en un sistema de tiempo real duro.

Los cuatro recorridos normales actuales (dos tamaños × dos temas) confirman
ausencia del selector y «Visual: 1 s», sin desplazamiento del panel en Replay
pausado sin sesión. Las alturas FC/análisis son 366,84/214,16 px a 1366×768 y
370,84/218,16 px a 1920×1080; intervalo/ADC ocupa 79 px. Los canvas miden
943×431 y 1557×743 px respectivamente. Son medidas nuevas, coincidentes con
la geometría compacta anterior. Se registran cero POST de ventanas/inicios,
cero bloqueos y cero errores.

`fixed1s-fixtures.json` documenta ocho casos de presentación con componentes
productivos y resultados fabricados: dos tamaños × dos temas × candidato o
incidencia. A 1366×768 el panel necesita desplazamiento vertical (932/937 px
de contenido frente a 695 px disponibles). STOP es alcanzable y ejecuta el
callback local del fixture; a 1920×1080 es visible desde el principio. Son
comprobaciones de interfaz, no predicciones ni sesiones reales del modelo.

`fixed1s-accessibility.json` añade dos recorridos de la aplicación real y
cuatro de fixtures al 200 % nativo. La ventana exterior de 1366×768 produce
un viewport de 683×340, DPR 2 y escala visual 1. En ambos temas se alcanzan
las cinco celdas, Enter abre la ayuda de FC, no aparece selector y permanece
«Visual: 1 s»; Configurar e Historial abren y cierran. En los fixtures de
candidato/incidencia, STOP conserva 44 px de altura y sigue accesible mediante
scroll, con callback local comprobado y avisos visibles. No hay desbordamiento
horizontal. Ambos informes registran cero POST de ventanas/inicios, bloqueos
y errores. La tipografía del mosaico se mantiene.

Esta comprobación nueva comprende cuatro vistas normales, ocho fixtures,
dos recorridos de aplicación con zoom y cuatro fixtures con zoom; no se
presenta como repetición de las 48 combinaciones iniciales. Hay 26 PNG nuevos
`fixed1s*` en la guía visual, 63 PNG en total al sumar las dos revisiones
históricas. `fixed1s-e2-journal-before.json` y `fixed1s-e2-journal-after.json`
coinciden: las cuatro sesiones E2 explícitas conservan 21 operaciones y 63
forwards; no es un contador global de sesiones ajenas. La identidad final de
código y CSV queda en `fixed1s-source-identity.json`.

`fixed1s-services-closed.json` confirma el cierre de 4019/5179/9499 y su
trabajador. Los servicios habituales 4000/5173 conservan sus PID. No se
hicieron nuevas adquisiciones ni inferencias. La evidencia nueva se conserva
separada de las mediciones históricas siguientes.

### Evidencia previa reutilizada

La comparación de ingestión/estimador usa las mismas entradas y llamadas en
52 lotes: valores, eventos, intervalos y ventanas deben coincidir. Existe
además una comparación local entre App de la base y App modificada, con
igualdad exacta de las siete peticiones, sus muestras, ticks, índices, ventanas,
resultados simulados y estado analítico. Su traza compartida tiene SHA-256
`8bcf255b1bd910ec32c99542f7f35bcff06ad24324c35a68809bf9a1e26b0b34`;
usa dobles de transporte sin ejecutar clasificadores reales. El informe local
es `private/fc-mosaico-e3/numerical-before-after.json`. Los recorridos previos
E1/E2 forman parte de las regresiones de la suite frontend.

La primera distribución de E3 completó las comprobaciones siguientes. Estas
evidencias preceden a la compactación y a la retirada final del selector;
no se reinterpretan como verificaciones de la interfaz vigente.

| Comprobación anterior a la compactación | Resultado |
| --- | --- |
| Suite frontend completa | **561/561**, 31 archivos. Incluye E1/E2, retención y vínculos reales de contexto en App. |
| Lint, build y `git diff --check` | **PASS** en ese corte; build de 67 módulos. Backend/Python no se repiten porque sus dependencias no cambian. |
| Comparación temporal/geométrica en navegador | **PASS**: 48 combinaciones (2 temas × 2 tamaños × 4 ventanas × 3 velocidades), teclado y zoom nativo 200 % en ambos temas. |
| Contabilidad final de nuevas inferencias | 0 POST de ventanas y 0 inicios de sesión en el navegador aislado; V3 precargada, `session=null` antes/después. La API no expone contador numérico cuando no hay sesión; no se inventa una diferencia de contadores. Las cuatro sesiones E2 conocidas conservan 21 operaciones/63 forwards completados: delta 0, lectura SQLite solo lectura. |

Para el navegador se utiliza la captura ADC **I3 archivada**, cuyos bytes no
se modifican, SHA-256
`a77d7c12153041697e6ed3a316fc769934f51bac94bc64b07aeeb420f55cc2c2`.
Se añaden fixtures explícitos de interfaz para valores alrededor de 100, 120
y 150 lpm. Reproducir esa captura no es una nueva adquisición humana. Directo
se comprueba en el arnés de App/ingestión con datos artificiales: congelación, continuidad y validez. No se presenta ese arnés como adquisición física ni como una sesión MQTT de navegador. No se autorizan entrenamientos, test ni nuevas clasificaciones
N/AFIB; la preparación E1 se mantiene separada del inicio de análisis.

La comparación inicial en Chrome de desarrollo con StrictMode usa la misma captura,
Replay 1×, tema claro y 1366×768. Son dos recorridos independientes de unos
12 s; sus frames y agrupaciones concretas no tienen por qué ser idénticos.

| Medida observada | Base previa a E3 | Primera E3, antes de compactar; 1000 ms |
| --- | ---: | ---: |
| Duración registrada | 12,032 s | 12,026 s |
| Lecturas numéricas principales distintas observadas (incluye primera válida) | 94 | 9 |
| Cambios numéricos de la cifra secundaria | No existía | 93 |
| Intervalo mínimo / mediano entre cambios principales | 13,6 / 89,1 ms | 1000,1 / 1003,1 ms |
| Invocaciones de `StatusPanel` | 1394 | 1438 |
| Commits del panel | 697 | 719 |
| Llamadas instrumentadas al estimador | 1388 | 1386 |
| Llamadas al dibujo | 679 | 675 |
| Coste mediano por llamada al estimador | 0,5 ms | 0,5 ms |
| Coste mediano por dibujo | 0,3 ms | 0,3 ms |
| Ancho de la cifra principal | 68,64–102,92 px | 120,11 px, estable |
| Altura de tarjeta válida / área ECG | 277,08 / 431 px | 518 / 431 px |

La altura de 518 px corresponde a la primera tarjeta E3, no a la revisión
compacta. La corrección posterior reúne las dos cifras, desplaza el selector
a los detalles y reduce el espaciado de FC, mosaico y valores R-R/ADC. El panel
de análisis reduce información repetida y conserva acciones y avisos. No se
presenta la altura anterior como una medición del diseño corregido.

**Verificación histórica de la revisión compacta con selector:** suite frontend **564/564**, 31
archivos, sin fallos ni omisiones; lint y build correctos. Los tres casos
adicionales comprueban la presentación del análisis. Logs en
`private/fc-mosaico-e3/compact-tests-final.log`, `compact-lint-final.log` y
`compact-build-final.log`. La geometría de ese corte pasó en ambos temas y
tamaños, junto con zoom nativo al 200 % y controles por teclado.

La comparación geométrica propia de esta corrección utiliza I3 en Replay
pausado, V3 precargada y sin sesión de análisis. Los detalles permanecen
cerrados. Los resultados son iguales en tema claro y oscuro; no equivalen a
una promesa de encaje sin desplazamiento con todos los detalles, incidencias
y resultados abiertos.

| Medida histórica, compacta con selector | Primera E3 | Compacta 1366×768 | Compacta 1920×1080 |
| --- | ---: | ---: | ---: |
| Altura de tarjeta FC | 518,22 px | 366,84 px | 370,84 px |
| Altura de tarjeta de análisis | 511,17 px | 214,16 px | 218,16 px |
| Altura del bloque intervalo/ADC | 95 px | 79 px | 79 px |
| Desplazamiento vertical del panel en el estado medido | Necesario en ambos tamaños | No: 695/695 px | No: 1007/1007 px |
| Canvas completo, ancho × alto | 1003×431 / 1557×743 px | 943×431 px | 1557×743 px |

La fila de desplazamiento compara `scrollHeight/clientHeight`; la fila de
canvas usa el rectángulo DOM completo, no su área de dibujo interior. A
1366×768 la columna lateral se amplía de 340 a 400 px: el ECG cede 60 px de
anchura y conserva sus 431 px de altura. A 1920×1080 el canvas no cambia.
Iniciar sesión, Configurar e Historial quedan visibles, con 44 px de altura.
Evidencia: `compact-before.json`, `compact-after.json` y cuatro capturas
`compact_after_*`. El navegador registró cero POST de ventanas o inicios de
sesión, cero peticiones bloqueadas y cero errores en este recorrido.

La comprobación `compact-accessibility.json` usa zoom nativo del 200 % en
ambos temas: `outerWidth/Height=1366/768`, `innerWidth/Height=683/340`,
`devicePixelRatio=2` y `visualViewport.scale=1`. Las cinco celdas y las acciones
permanecen accesibles mediante desplazamiento vertical; `scrollWidth=675`
frente a 683 px de viewport, sin desbordamiento horizontal. Enter abre los
detalles de FC y Tab alcanza el selector de 44 px; se prueban 0,5 s y 1 s,
además de abrir/cerrar Configurar e Historial. Las diez capturas
`compact_zoom200_*` muestran FC, mosaico, análisis, R-R/ADC y selector.
V3 permanece preparada sin sesión; también en este recorrido hay cero POST
de ventanas/inicios, bloqueos y errores. La lectura final de los cuatro
diarios E2 explícitos conserva exactamente 21 operaciones y 63 forwards
(`compact-e2-journal-after.json`), sin extrapolarlo a sesiones ajenas.

Estas magnitudes son distintas: retener un número no hace que React renderice
a 1 Hz ni demuestra ahorro de CPU/FPS. El coste mediano observado de cálculo
y dibujo no disminuye. Los contadores de desarrollo incluyen los efectos de
StrictMode y no equivalen al número de latidos, ni a nuevas inferencias IA.

Se comprobaron 1366×768 y 1920×1080, ventanas 5/8/10/20 s y velocidades
0,5×/1×/2×. El zoom nativo se fijó en 200 % desde la configuración de Chrome:
`outerWidth=1366`, `innerWidth=683`, `devicePixelRatio=2`, `visualViewport.scale=1`.
El mosaico y los controles siguen accesibles con desplazamiento vertical,
sin desbordamiento horizontal. En ese corte inicial, el panel era más alto
para mantener la leyenda visible y no reducía el área ECG de escritorio.
La petición posterior se centra en aprovechar mejor esa altura; las medidas
de la nueva distribución y su zoom se registran separadamente arriba.

Los fixtures de interfaz provocan lecturas alrededor de 100/120/150 y cambios
de dos a tres cifras. Son entradas artificiales, no una demostración de exactitud
del detector. Las capturas fijas acreditan aspecto; la cadencia se contrasta con
trazas DOM y relojes controlados. No se reprodujo el supuesto fallo específico
por superar 120 lpm y no se declara corregido. La mejora demostrada es la
retención visual. Las comprobaciones no incluyen nueva adquisición humana,
MQTT físico, entrenamiento, acceso a test ni evaluación clínica.

## Archivos y reproducción

| Archivos | Motivo |
| --- | --- |
| `App.jsx`, `StatusPanel.jsx` | Identidad de presentación, lectura retenida/secundaria a cadencia principal fija y mosaico compacto. |
| `InferencePanel.jsx`, `lib/inferencePresentation.test.js` | Resumen de análisis compacto, conservando acciones, avisos y acceso a información del modelo. |
| `lib/fcVisualRetention.js`, `hooks/useFcVisualRetention.js` | Control temporal, snapshot, guardas y ciclo de vida. |
| `lib/ecgPulse.js` | Solo expone la fecha de caducidad mediante `pulseReceiptExpiryAt`; conserva el límite y el cálculo existentes. |
| `lib/heartRatePresentation.js`, `styles/app.css`, `TechnicalPanel.jsx` | Política única, distribución y explicación accesible. |
| Nuevas pruebas de retención/hook/colores; regresiones de jerarquía/soporte/contexto de App y `runTests.js` | Verificar comportamiento y ejecutar efectivamente la cobertura añadida. |
| Esta guía y plan postutoría | Contrato técnico y continuidad de entregas. |

Capturas y guía visual quedan en `artifacts/tfg/fc_mosaico_e3/`; logs,
trazas temporales e instrumentación aislada en `private/fc-mosaico-e3/`.
Ambas carpetas están excluidas de Git; no se incorporan señales, pesos,
salidas de entrenamiento ni artefactos visuales al commit. Se conservan los
intentos fallidos de instrumentación junto a la evidencia final.

El conjunto candidato contiene **19 archivos: 13 modificados y 6 nuevos**.
Los nuevos son esta guía, controlador, hook y tres archivos de pruebas; los
modificados se limitan a los consumidores, estilos, runner, pruebas y plan de
la tabla. El índice de Git permanece vacío; HEAD sigue en la base de E3.

Desde la raíz, sin iniciar IA:

```bash
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
git diff --check
git diff 6f12a8abf46ce45bf74252fb0faa0c7f6997658a -- frontend docs
```

Para repetir manualmente la presentación: abrir una captura ADC compatible
en Replay, dejar la IA sin iniciar y reproducir. Comprobar «Visual: 1 s»,
la cifra principal retenida y la última estimación pequeña; abrir «Cálculo y
actualización de FC» para consultar el soporte, sin selector de cadencia.
Los tres accesos MIT-BIH de E2 siguen destinados a clasificación
N/AFIB, no a habilitar FC. No cambian sus recortes, anotaciones, NOD, ventanas
mixtas ni resultados históricos. E4–E7 quedan fuera de E3.

En la primera verificación, los comandos anteriores se ejecutaron con `systemd-run --user --scope --quiet
-p MemoryMax=1536M -p MemorySwapMax=0 env NODE_OPTIONS=--max-old-space-size=1024`
como prefijo. Resultados de ese corte en `frontend-tests-final.log`, `lint-final.log`
y `build-final.log`, dentro de `private/fc-mosaico-e3/`.
La comparación adicional con la base está en `baseline-parity.test.mjs` y
`baseline-parity.log`; su primer fallo de importación del arnés se conserva en
`baseline-parity-import-failure.log`. No fue un fallo del producto.

Las comprobaciones de E3 no enviaron nuevas inferencias. La evidencia distingue
la observación de red del entorno aislado y la igualdad de los cuatro diarios
E2 explícitos (`e2-journal-delta.json`); no pretende ser un contador global de
sesiones ajenas. Los servicios habituales del autor se conservaron.

Antes del cierre a 1 s fijo, la guía visual local
`artifacts/tfg/fc_mosaico_e3/README.md` enlazaba 37 PNG de las dos revisiones
con selector. Al terminar la primera verificación, los procesos aislados
de los puertos 4019/5179/9499 y su trabajador se cerraron;
4000/5173 conservaron sus PID (`services-closed.json`).
`INCIDENCIAS.md` conserva y explica los intentos del arnés. Las capturas finales
de ese corte incluyen el ajuste del borde del selector. La compactación
posterior tiene capturas y comprobaciones propias; los dos intentos intermedios
que aún requerían scroll se conservan como incidencias.
`compact-services-closed.json` confirma también el cierre de 4019/5179/9499
y su trabajador después de la segunda verificación; los servicios habituales
4000/5173 conservaron sus PID. No hubo nueva adquisición ni clasificación.
