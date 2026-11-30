# E7 · Verificación de las tres vistas operativas

## Entrega y conservación

Rama `feat/e7-vistas-operativas-ecg`, base original
`7e5d4f78a4bd8566263913df75ab1a6a64d7a6d1` (E5, PR #167).
El árbol estaba limpio antes de E7. `develop` y la referencia local
`origin/develop` coincidían con esa base; no se hace una afirmación sobre un fetch
remoto nuevo. En la revisión posterior de historiales, Git ya contiene E7 en
`e51de001d54d90b1158a879d38241e636559e212`. Se conserva ese commit existente;
las correcciones posteriores se dejan sin staging ni commit. Esta revisión no
realiza push, PR ni merge.

E6 ya se había retirado por la instrucción explícita anterior del autor. Se
comprobó que no quedaban su rama local, sus componentes nuevos ni procesos de
servicio E6. No se reconstruyen evidencias borradas en aquel descarte.

`private/e7-vistas/initial-state.json` recoge los hashes de los 679 archivos
versionados iniciales. `refinement-final.json` comprueba que los 385 archivos
versionados de `ml/`, `backend/` y `firmware/` son idénticos. Los únicos archivos
iniciales cambiados son App, AppHeader, dos suites frontend y el ejecutor que
registra la nueva suite. La corrección posterior también modifica el CSS del
botón del Criterio. Los demás archivos de E7 se incorporaron con el commit
existente. Se conservan biblioteca,
demostraciones, FC/R-R, mosaico, preparación, políticas temporales, pesos,
umbrales y explicación E5. No se abrió el test reservado ni se ejecutaron modelos.

La [memoria de arquitectura y diseño](../architecture/e7_vistas_operativas.md)
documenta los PDF inspeccionados, alternativas, tareas, componentes compartidos,
compromisos de las tres vistas y pasos de uso.

## Pruebas automatizadas

### Verificación del frontend del 24 de noviembre de 2026

Se ejecutaron **1.074 casos en 47 archivos**. Todos se superaron, con cero omisiones,
cancelaciones o casos pendientes. `npm --prefix frontend test` descubre los
archivos `*.test.js` de `frontend/src`, exige un recuento de casos por archivo
y muestra el total. El análisis estático y la compilación también finalizaron correctamente.

En un segundo pase se hizo fallar una aserción dentro de cada uno de los
1.074 casos. El ejecutor identificó los 1.074 fallos por archivo y nombre.
En pruebas separadas se introdujeron 22 cambios de comportamiento en copias
aisladas. Las pruebas detectaron los 22, entre ellos la desconexión de la salida
de audio, la pérdida de un resultado al terminar Replay y la unión de dos
tramos de ECG separados por un hueco.

En Chromium, el recorrido visual verificó 36 combinaciones de vista, tema y
tamaño de pantalla. Al medir el contraste exigió los tres selectores de vista,
el título del panel de análisis y el resultado del comité. Una prueba de
control confirmó que la ausencia de los elementos medidos hace fallar el
recorrido. Las comprobaciones de navegador se cuentan por separado.

### Verificación del 11 de noviembre de 2026

**1.013 pruebas distintas aprobadas, 0 fallos, 0 omitidas, en 44 archivos.**
Incluyen los 29 casos de revisión histórica y las regresiones de App/navegación
y renderer. No se suman de nuevo esos subconjuntos. La nueva prueba de cabecera
exige un único selector de vistas, inmediatamente antes de Directo/Replay, y
conserva las cuatro acciones y el cambio explícito de fuente.

En la primera revisión se ejecutaron `npm test`, los 44 archivos con Node directo para obtener el
recuento TAP real, `npm run lint` y `npm run build`. Todos terminaron correctamente.
La evidencia nueva está en
`private/e7-vistas/refinement-validation-20261111-094342-805905/summary.json`,
con logs, TAP y hashes antes/después de cada comando. Durante el pase de casos
sólo cambió CSS; el JavaScript y las dependencias permanecieron estables. La
compilación posterior usó el CSS final, comprobado también en navegador.
En aquella revisión sólo cambiaron después los dos scripts de navegador para completar sus fixtures;
se reejecutaron sus comprobaciones afectadas y lint con `--deny-warnings`. El
recibo final contrasta estos cambios con los hashes de la aplicación y las
dependencias, que siguen idénticos a los del build. No atribuye el nuevo diseño
a las comprobaciones históricas. El nuevo pase y la procedencia del recuento de
1.013 casos se detallan en «Revisión de historiales y regreso al último resultado».

| Cobertura | Verificación |
|---|---|
| Navegación | Tres vistas, selección, flechas/Home/End, foco solicitado, modificadores, vuelta a Monitor |
| Replay | Reproduciendo, pausado, EOF, velocidad/posición, seek y reinicio con sus efectos originales |
| Sesiones | START/ventana/STOP pendientes, resultado tardío, STOP manual y reanudación explícita de V3/Criterio |
| Identidad | Cambio de vista conserva respuestas; cambio real de fuente las descarta; épocas, reloj y canal coherentes |
| Historial | Referencia independiente, mixta o ausente; resultado ausente no se convierte en N; selección fija y paginación |
| Productor real | Pausa/reanudación de `createLibraryReplay` con páginas artificiales conserva ambos historiales entre ejecuciones |
| Canvas | Misma identidad, un observador/listener, resize agrupado en un frame, DPR, ejes y soporte de eventos conservados |
| FC | Retención y eventos conservados al cambiar de vista; Criterio ausente en ADC |

Los harness JSX prueban comportamiento y contratos; no acreditan por sí solos
React DOM, CSS ni hardware. El navegador real completa esa parte. No hay cambios
backend/Python en E7 ni tests de esos componentes afectados que ejecutar. La
lectura Python de los tres archivos WFDB autorizados sólo exportó sus muestras
para una prueba de presentación; no entrenó ni clasificó.

El ajuste posterior de Panorámica y los textos de Revisión se verifica por separado
en el apartado «Corrección del recorte inferior»; los recibos anteriores permanecen
intactos y no se atribuyen al CSS nuevo.

## Navegador real y procedencia de las señales

Se utiliza Chrome headless con el frontend React real, StrictMode, Vite y un
servidor HTTP/WebSocket local aislado. No se usa el backend habitual para estas
pruebas ni se conecta MQTT físico. Las respuestas de V3 y Criterio son fixtures
explícitos que ejercitan los validadores y estados de la interfaz. Sus votos,
pesos y pruebas de ejecución artificiales no son resultados científicos de E7.
Todas las capturas llevan una marca que distingue esos datos.

Hay dos recorridos diferentes:

1. Señal y respuestas sintéticas: concurrencia, fallos, geometría, teclado,
   estados y Directo mediante WebSocket local.
2. Señal y anotaciones originales archivadas: tramos canónicos E2 de los registros
   de entrenamiento 100 (10–50 s), 210 (1120–1160 s) y 201 (450–550 s), MLII,
   y una captura ADC existente. Se verificaron los hashes `.dat/.hea/.atr`
   contra el catálogo antes de leerlos. Se conservan muestras y ticks; sólo las
   respuestas del modelo siguen siendo simuladas. Una discrepancia visible entre
   referencia y respuesta simulada no mide la precisión del modelo entrenado.

`private/e7-vistas/archived-samples-receipt.json` identifica las fuentes, rangos,
hashes y anotaciones. Su exportación privada contiene datos que no deben subirse
a Git. El caso 201 conserva N → AFIB → nodal → N, sin recodificar el ritmo nodal.

El script reproducible es `frontend/scripts/checkE7OperationalViewsBrowser.mjs`;
sus fixtures están en `frontend/scripts/e7BrowserFixtures.mjs`. Requiere las
dependencias frontend y backend y Chrome local. Desde la raíz:

```sh
node frontend/scripts/checkE7OperationalViewsBrowser.mjs
```

Para el recorrido archivado, después de disponer del archivo privado comprobado:

```sh
E7_BROWSER_PHASE=archived \
E7_ARCHIVED_SAMPLES="$PWD/private/e7-vistas/archived-samples.json" \
node frontend/scripts/checkE7OperationalViewsBrowser.mjs
```

La ejecución sin ese archivo no necesita señales privadas. Cada ejecución escribe
un directorio nuevo en `private/e7-vistas/`, con hashes del frontend antes/después,
capturas, medidas y contador de requests. Los intentos fallidos se conservan;
no se presentan como aprobados ni se sobrescriben recibos.

### Refinamiento solicitado tras la primera revisión visual

Los recibos originales `browser-1794352565873/` y `browser-1794352594232/`
se conservan como antecedentes; sus capturas corresponden a la composición
anterior. La base E5 sigue en `before-1794351728606/`. No se sobrescriben.

El refinamiento traslada las vistas a la cabecera, comparte su tratamiento
seleccionado con Directo/Replay, convierte Panorámica en controles laterales y
banda inferior y distribuye Revisión entre historial izquierdo, ECG central,
detalle inferior e indicadores actuales a la derecha. Monitor conserva su
contenido y distribución. La guía explica el desplazamiento con poca altura.

La nueva matriz comprueba **36 combinaciones**: tres vistas × seis tamaños ×
dos temas. Tamaños: 1920 × 1080, 1536 × 864, 1366 × 768, 1280 × 800,
390 × 844 y 320 × 740. Incluye un solo canvas, ausencia de desbordamiento
horizontal, controles sin superposición al ECG, posición del selector en la
cabecera y equivalencia de colores/estilo de sus selecciones. Se añade clic real
mediante CDP, hit-testing, teclado, foco visible, zoom nativo al 200 %, pantalla
completa y acceso por Tab a STOP y detalle histórico con desplazamiento.

La ejecución general `browser-1794386996135/` acredita 77 comprobaciones
anteriores al fallo del ensayo adicional de perfiles: contiene la matriz completa,
los estados vacíos, Directo/CSV, concurrencia, EOF y la conservación de 10/10.
Su recibo conserva **FAIL**, porque el ensayo adicional consultó una opción antes
de que el servicio simulado la anunciase. No se transforma ese resultado en PASS.
Los intentos `browser-1794387233247/` y `browser-1794387417271/` conservaron
un segundo fallo del fixture: anunciaba perfiles sin la capacidad temporal
necesaria. El cliente rechazó correctamente la discrepancia entre plan y respuesta.
Se completó únicamente el contrato simulado, sin relajar validadores ni modificar
la aplicación. La revalidación `browser-1794387512826/` terminó **PASS: 9
comprobaciones**, incluidos los cuatro perfiles existentes (10/10, 10/5, 7/5 y
5/5), sus soportes originales y su conservación al cambiar de vista. Los recibos
simulados pasan también el validador puro de contrato existente.

`private/e7-vistas/refinement-final.json` enlaza todos estos recibos, separa los
fallos del harness de las comprobaciones aprobadas y acredita por hashes que no
cambió el código frontend entre recorridos. Los resultados visuales y de ciclo de
vida ya aprobados se reutilizan; el ensayo de perfiles se reejecutó por separado.
No se vuelve a sumar 10/10 ni los preparativos compartidos.

`browser-1794386994755/` termina **PASS: 24 comprobaciones y 17 capturas**
con las señales originales autorizadas de 100, 210, 201 y CSV archivado. Todas las
predicciones son simuladas y se identifican en las capturas. Los preparativos
comunes se repiten entre recorridos: no se suman estos números como casos únicos
ni al total de las 1.010 pruebas unitarias.

Dimensiones CSS del canvas de aquella iteración, antes de corregir el recorte de
las tarjetas inferiores, con MIT-BIH y tema claro, sin detalle seleccionado:

| Viewport | Monitor | Panorámica | Revisión |
|---|---|---|---|
| 1920 × 1080 | 1517 × 740 | 1674 × 608 | 1377 × 693 |
| 1366 × 768 | 983 × 376 | 1105 × 292 | 823 × 329 |

A 1920, Monitor recupera exactamente la geometría original de E5; desaparece la
fila adicional de 53 píxeles. Frente a la primera entrega E7, Panorámica pasa de
333 a 608 píxeles de altura y Revisión de 336 a 693. Seleccionar un detalle usa
espacio debajo del ECG. En portátil, móvil, zoom o con explicaciones abiertas
puede ser necesario desplazarse por las tarjetas y áreas secundarias.

El contraste muestreado entre texto y fondo compuesto está entre **7,12:1 y
16,56:1**. No equivale a una auditoría WCAG completa. Los tiempos almacenados son
clic hasta dos callbacks de animación del navegador; no son latencia de inferencia
ni tiempo de respuesta humana. El cambio de geometría no modifica datos ni unidades.

### Capturas representativas

La galería de aquella iteración es `private/e7-vistas/refinamiento-vistas.html`.
En `browser-1794386994755/`:

| Evidencia | Archivo |
|---|---|
| Monitor original | `archived-210-monitor.png` |
| Panorámica clara / oscura | `archived-210-focus.png` / `archived-210-focus-dark-1920.png` |
| Revisión clara / oscura | `archived-210-review.png` / `archived-210-review-dark-1920.png` |
| Revisión seleccionada en portátil | `archived-210-review-selected-1366.png` |
| FC, mosaico y captura ADC | `archived-csv-focus.png` |
| Referencia mixta independiente | `archived-201-original-mixed-reference.png` |

Se inspeccionaron visualmente las dos vistas rediseñadas en ambos temas, los
estados vacíos, la revisión seleccionada en portátil y el mosaico con ADC,
además de las comprobaciones automáticas y el detalle móvil/STOP al 200 %.
No participaron sanitarios. Estas comprobaciones iniciales permitían desplazamiento
interno en las tarjetas de Panorámica; la revisión del autor identificó el recorte
como un problema de presentación y motivó la corrección posterior.

### Corrección del recorte inferior

La banda inferior de Panorámica usa ahora la altura natural de sus tarjetas,
sin la fila fija de 264 px ni desplazamiento interno. El ECG recibe el espacio
restante, con un mínimo de 280 px para su región. Si falta altura, se desplaza
el área de trabajo; en móvil/zoom se mantiene el desplazamiento de página.
Las tarjetas contiguas conservan su propia altura al desplegar el cálculo de FC.
Monitor conserva su distribución. Revisión sólo cambia sus instrucciones:
elegir análisis y tramo para leer debajo del ECG un resultado ya conservado;
consultarlo no desplaza la gráfica ni ejecuta otro análisis.

`panorama-validation-20261111-102427/summary.json` acredita un nuevo `npm test`
y build aprobados, sin cambios de fuentes durante los comandos. El ejecutor
informa de 44 archivos; el inventario sigue siendo **1.010 pruebas distintas**.
Este recuento se reutiliza del TAP detallado anterior tras comprobar que los 44
archivos de pruebas, su ejecutor y los dos manifiestos de dependencias conservan
sus hashes (47 archivos). No se suman las 26 específicas ni los casos de navegador.
Después del último ajuste CSS de alineación, se repitieron build y lint con
`--deny-warnings`: ambos aprobados, recibo
`panorama-final-checks-20261111-103513/summary.json`.

La fase focalizada de navegador termina **PASS: 36 comprobaciones y 16 capturas**
en `browser-1794389676389/receipt.json`, sin cambios de fuentes durante el pase,
sin excepciones ni errores de consola. Comprueba:

- Tarjetas enteras y acciones visibles a 1920 × 1080, MIT-BIH y CSV, temas claro
  y oscuro; sin recorte ni desplazamiento interno vertical u horizontal.
- 1536 × 864, 1366 × 768 y 1201 × 800, con acceso mediante desplazamiento exterior.
- Zoom nativo al 200 % y explicación de FC desplegada.
- Apertura por puntero de historial V3, candidato AFIB, explicación e historial
  del Criterio; acceso por Tab al historial inferior.
- Mismo canvas, reloj pausado y contadores de análisis al volver a Monitor/Revisión.

Son muestras originales ya archivadas y predicciones simuladas. Las capturas
MIT-BIH muestran resultados conservados al finalizar el tramo; las de CSV
muestran Replay. No se presentan como ejecución de modelos entrenados. Los
intentos previos `browser-1794389434098/`, `browser-1794389522687/` y
`browser-1794389571107/` conservan su estado FAIL: recorrido genérico que agotaba
el tramo corto, candidato aún no visible y aserción que exigía encajar una tarjeta
expandida entera como si fuese un botón, respectivamente. El pase final corrige
el harness y comprueba cada acción o valor accesible sin relajar el criterio de
tarjetas completas. `browser-1794389455836/` conserva una vista previa aprobada
anterior al último ajuste de alineación; no sustituye al pase final.

La galería de esa corrección es `private/e7-vistas/panoramica-sin-recortes.html` y el recibo
de conservación es `private/e7-vistas/panorama-final.json`. En el directorio del
pase final, las capturas principales son:

| Evidencia | Archivo |
|---|---|
| MIT-BIH claro / oscuro | `cards-mitbih-results-light-1920.png` / `cards-mitbih-results-dark-1920.png` |
| CSV claro / oscuro | `cards-csv-results-light-1920.png` / `cards-csv-results-dark-1920.png` |

Se inspeccionaron visualmente las tarjetas completas y su acceso inferior. Las
limitaciones de hardware, precisión clínica y evaluación con sanitarios se
mantienen; esta corrección es de presentación.

### Revisión de historiales y regreso al último resultado

V3 consulta las predicciones conservadas de V3 y Criterio las decisiones del
comité. Los intervalos y clases pueden coincidir entre ambos. El encabezado
identifica ahora el historial seleccionado y el control activo tiene un borde
interior visible. Pulsarlo de nuevo conserva la selección; cambiar de historial
limpia selección y paginación. El detalle histórico crece con su contenido,
sin altura máxima ni scrollbar interno. En pantallas pequeñas o al desplegar
una explicación larga se utiliza el desplazamiento exterior del área de trabajo.

«Volver al último» conserva su acción original y adquiere borde visible, altura
mínima de 44 px y salto de línea cuando hace falta. En Panorámica aparece debajo
del resultado del Criterio. Restaura su resultado más reciente sin mover el ECG.

`review-validation-20261111-111327/summary.json` acredita `npm test`, build y
29 pruebas directas de Revisión aprobados, sin cambios de fuentes durante el
pase. El total real es **984 casos de las otras 43 suites + 29 de Revisión =
1.013**. Para contar las otras suites se reutiliza el TAP detallado anterior,
verificando los hashes de sus 43 archivos, el ejecutor y los dos manifiestos de
dependencias (46 archivos sin cambios). Las 29 específicas ya están incluidas,
no se suman otra vez. Lint con `--deny-warnings` y revisión de diff aprobados.

La fase `E7_BROWSER_PHASE=review`, con el mismo archivo de muestras archivadas,
termina **PASS: 29 comprobaciones y 22 capturas** en
`browser-1794392041986/receipt.json`: ningún error de consola ni excepción y
hashes de fuentes estables. Comprueba coincidencias entre ambos historiales,
una discrepancia controlada V3=AFIB/Criterio=N, selección conservada al pulsar
el filtro activo, explicación completa y acceso a sus acciones. Prueba ambos
temas a 1920 y 1366 px y zoom nativo al 200 %. Verifica el botón de regreso por
puntero en Monitor y Panorámica, con una caja de 136,6 × 44 px; el canvas, reloj
pausado y contadores HTTP/WebSocket permanecen intactos.

Las señales son archivadas autorizadas y todas las respuestas analíticas son
simuladas. La discrepancia controlada sólo prueba la interfaz. No hay nuevas
inferencias entrenadas ni adquisición física. El intento anterior del harness
se conserva fallido: comparaba el título transformado a mayúsculas por CSS con
una cadena de otra capitalización. La comparación corregida no cambia la app.

Se inspeccionaron las capturas del detalle y del botón. La galería nueva es
`private/e7-vistas/revision-historiales.html`; el recibo de conservación es
`private/e7-vistas/review-final.json`. Las evidencias anteriores siguen intactas.

## Incidencias detectadas y corregidas

- La primera fixture V3 tenía un presupuesto de ventanas incompatible con su
  contrato. Se corrigió el cálculo de la fixture y se repitió la captura base;
  no se modificaron los validadores de la aplicación para hacerla pasar.
- En Revisión, la pausa cambiaba la generación del productor de biblioteca y
  el filtro nuevo ocultaba recibos del Criterio aceptados. Ahora se valida la
  ejecución propia del recibo; se conserva el historial al pausar. Una regresión
  con el productor real reproduce ese caso.
- Con 1366 × 768 la barra de herramientas de Revisión se envolvía, pero su caja
  seguía comprimida y el canvas tapaba la segunda fila. Se evita su compresión
  y se reserva altura real. La matriz comprueba ahora que no se solapan.
- La revisión independiente detectó que la memoización debía incluir la
  procedencia referencial, además de la señal. Se corrigió y se añadieron casos
  con retirada, restitución e incompatibilidad de la procedencia; la pausa sigue
  conservando selección e historial.

## Rendimiento y límites

El cambio de vista conserva el mismo nodo canvas y los mismos clientes. Los
contadores de conexión, START, STOP y ventanas no aumentan por ese cambio con el
reloj pausado. Durante Replay sólo avanzan las operaciones que ya correspondían
a su reloj. StrictMode puede abrir/cerrar una conexión durante su montaje inicial;
la comprobación exige que las vistas no añadan conexiones, no que aquel montaje
de desarrollo tenga una sola apertura histórica.

La compilación termina correctamente. El JS principal pasa de 566,77 kB a
577,25 kB minificado (175,84 a 179,06 kB gzip). El CSS pasa de 77,77 a 94,14 kB
(13,65 a 15,55 kB gzip). Persiste el aviso Vite de bundle mayor de 500 kB, presente
también al compilar la base. No se introduce una refactorización general para
silenciarlo. Estos tamaños no son medidas de latencia clínica ni de inferencia.

No se ha hecho perfilado prolongado de memoria, pruebas en todos los navegadores,
adquisición física ni evaluación con personal sanitario. La inspección heurística
y los controles automáticos de contraste/foco/reflow no certifican WCAG AA.
En móvil, zoom y poca altura hace falta desplazarse hasta contenido y acciones.
Revisión conserva explícitamente el intervalo histórico; no sincroniza el trazado
actual con una fila, ni crea una predicción actual a partir de un resultado antiguo.

## Inventario de la entrega

| Archivo | Responsabilidad |
|---|---|
| `frontend/src/App.jsx` | Estado visual e integración de las vistas sin cambiar claves operativas |
| `frontend/src/components/AppHeader.jsx` | Aloja el selector antes de Directo/Replay |
| `frontend/src/components/OperationalViewNav.jsx` | Navegación visible y por teclado |
| `frontend/src/components/ReviewWorkspace.jsx` | Consulta de recibos y explicación E5 |
| `frontend/src/lib/operationalViews.js` | Tres vistas y navegación entre ellas |
| `frontend/src/lib/operationalReview.js` | Identidad, proyección y paginación histórica |
| `frontend/src/lib/operationalReview.test.js` | 29 regresiones de revisión/procedencia |
| `frontend/src/lib/issue142Mode.test.js` | Navegación y conservación de estado/sesiones |
| `frontend/src/lib/eventPresentation.test.js` | Conservación y redimensionamiento del renderer |
| `frontend/src/lib/runTests.js` | Registro de la nueva suite |
| `frontend/src/styles/operationalViews.css` | Composiciones y adaptación a contenedores |
| `frontend/src/styles/expertCriterion.css` | Botón de regreso al último resultado legible y accesible |
| `frontend/scripts/checkE7OperationalViewsBrowser.mjs` | Recorrido reproducible del navegador y recibos |
| `frontend/scripts/e7BrowserFixtures.mjs` | HTTP/WS aislados y respuestas simuladas |
| `docs/architecture/e7_vistas_operativas.md` | Decisiones, arquitectura, tareas y guía |
| `docs/verification/e7_vistas_operativas.md` | Verificación, alcance y limitaciones |

Son 16 archivos en el conjunto E7 respecto a su base original: seis modificados
y diez incorporados. El commit existente conserva los 15 originales; esta
corrección deja ocho archivos modificados respecto a él. Capturas, datos
archivados y recibos de pruebas permanecen en `private/e7-vistas/`, ignorado por
Git. No se preparan commits ni se inicia otra entrega.
