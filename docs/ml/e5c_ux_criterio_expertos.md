# E5-C UX · Lectura del criterio, explicación e historial

Refinamiento y corrección final de interfaz del 10/11/2026 sobre E5-C, sin iniciar E6 ni el rediseño
general E7. Base: `2c98a3d3d7c889cc8669ac0ebedd5ffe20555dd6`.
Rama: `feat/e5c-ux-criterio-expertos-final`. Aquella revisión se entregó sin
staging, commit, PR, push o merge. La autorización posterior de cierre permite
commits selectivos una vez comprobados; no cambia los recibos históricos.

La revisión de coordinación y comparación **`automatic-20261110-04`** está
descrita en [Monitorización automática y referencia](e5c_monitorizacion_automatica.md).
La [decisión E5-D B](e5d_decision_final.md) establece el alcance actual: el
Criterio operativo solo aparece en MIT-BIH. El [refinamiento anterior](#refinamiento-vigente-y-entrega-20261110-03) y las
tablas de `correction-20261110-02` se conservan como historia verificada; sus
anchos, activaciones manuales y totales de pruebas no describen la nueva entrega.

## Problema y alcance

La tarjeta anterior mezclaba operación, matemáticas, recibos JSON y una lista
creciente de decisiones. La reproducción del estado original en Chrome, con
V3 preparada y una decisión auténtica archivada de 203:10–20 s, midió:

| Escritorio a 100 % | Espacio lateral | Contenido lateral | Exceso vertical |
|---|---:|---:|---:|
| 1920×1080 | 1007 px | 1207 px | 200 px |
| 1366×768 | 695 px | 1025 px | 330 px |

Estos números describen esas capturas y estados concretos. No son mediciones
de velocidad de respuesta humana ni de eficacia clínica. La línea base se
conservó mediante `git archive` antes de editar el frontend.

## Tres niveles de lectura

| Información | Destino y comportamiento |
|---|---|
| Fuente, ECG, transporte y advertencia experimental | Pantalla principal; se conservan sus controles y tiempos originales. |
| V3, último resultado y controles de sesión | Identidad visible «Análisis de ritmo · CNN 1D multiescala · ensemble V3» también en MIT-BIH; una línea temporal y controles. Referencia y límites detallados en configuración e historial. |
| Ventanas V3 resaltadas en el trazado | Resumen automático, sin desplegable. Se muestra una candidata: la de mayor soporte visible, con prioridad a la más reciente en caso de empate. Se conserva el total, el intervalo, la cobertura y «Ver todas» en el historial; ningún resultado ni sombreado se elimina. |
| Decisión conjunta, registro, intervalo, acuerdo y cuatro votos | Tarjeta Criterio de expertos; porcentajes obtenidos del recibo, sin recalcular el voto global en React. |
| Inicio, parada, parada pendiente y reintento | Un mismo espacio en el encabezado; nombre accesible completo. |
| Opiniones, reglas, scores, pesos y contribuciones | «¿Por qué esta decisión?» y selección de experto. Las métricas de ajuste se despliegan bajo demanda. |
| Decisiones anteriores | Diálogo paginado, diez filas por página; conserva identidad de sesión y ventana. |
| Identidades, hashes, preparación y latencias | Información técnica global o detalle técnico de la decisión. Identificadores abreviados visualmente y completos al copiar/exportar. |
| JSON y rutas privadas | No se imprimen en el criterio. Los originales permanecen en el servicio; la exportación permite únicamente campos acotados. |

Se retiran del resumen las fórmulas repetidas, el nombre largo de cada red,
los avisos de atribución repetidos por experto, la lista extensa del historial
y el botón de ocultación. La advertencia global «Uso experimental · no
diagnóstico» sigue presente. Los errores y la parada sin confirmar mantienen
prioridad visible.

Los votos son botones con texto N/AFIB/no disponible. La decisión no depende
solo del color. N no equivale a ausencia de enfermedad y AFIB no se presenta
como alarma médica. El apoyo ponderado expresa influencia, no probabilidad
clínica.

## FC por fuente

La condición se deriva de `libraryActive`, que acredita el modo Replay, la
fuente de referencia y el origen biblioteca. No se deduce de un título ni de
la mera palabra «Replay».

| Fuente | Tarjeta FC |
|---|---|
| Directo, con o sin recepción/estimación | Visible; conserva el estado de disponibilidad real. |
| Capturas/CSV, con o sin FC válida | Visible, incluidos pausa, búsqueda y final. |
| Biblioteca MIT-BIH original | Ausente, sin tarjeta sustitutiva ni espacio reservado. |
| Otros ejemplos de referencia | Conservan la presentación previa de disponibilidad; no se confunden con la biblioteca. |

Se oculta únicamente la sección de FC del `StatusPanel`; sus hijos de análisis
permanecen. El hook de retención, su periodo de 1 s, la estimación, los eventos,
R-R, el mosaico y el flujo de muestras no cambian. La aplicación actual no
ofrece una FC calculada para MIT-BIH; esto no implica que sea imposible
estimar FC a partir de ECG.

## Sesiones, consulta e historial

«Iniciar» prepara y solicita la sesión por el flujo original. No reproduce ni
mueve la señal. Cuando hace falta, se indica «Pulsa Reproducir». Durante una
sesión, la misma posición contiene «Detener»; una cancelación pendiente o no
confirmada bloquea un nuevo inicio.

Abrir explicación, seleccionar un experto, cambiar tema, abrir historial o
consultar una decisión no llama al motor ni altera Replay, la fuente o V3.
Al abrir el historial se conserva una instantánea de sus filas, para que la
llegada de nuevos resultados no desplace la página que se está leyendo.
«Volver al último» recupera la lectura más reciente; no reproduce otra vez.
Una decisión anterior de la misma fuente o de una sesión detenida puede
consultarse como histórico. Al cambiar realmente de fuente, ese historial
operativo se vacía y se cierran sus detalles; no se muestra como histórico del
nuevo ECG. «Último segmento analizado» no afirma que ese segmento coincida
con todo el trazado visible.

Se conserva la regla previa de Replay: pausar su productor invalida la
ejecución analítica y detiene las sesiones. La interfaz distingue el transporte
en pausa del análisis detenido. Para retomarlo se inicia otra sesión y se
reanuda Replay; no se presenta una sesión detenida como activa.

EOF conserva el drenaje de ventanas completas y STOP la cancelación de
pendientes. La revisión añadió una regresión para el inicio cancelado antes
de recibir la identidad de sesión: la aplicación espera la resolución y la
parada de la sesión tardía antes de aceptar un nuevo inicio. Un fallo al
confirmar esa parada mantiene el reintento, sin sustituir otra identidad.
Si la creación pierde su respuesta y no se puede recuperar la identidad, queda
en «Parada sin confirmar» y no permite iniciar otra sesión. Se pide comprobar
el servicio antes de recargar; la interfaz no busca ni detiene sesiones ajenas
por aproximación. La misma protección se aplica aunque no se hubiese pulsado
STOP antes del fallo de la respuesta.

## Trazabilidad y ciencia conservadas

La exportación técnica usa una lista explícita de campos, tamaños acotados y
validación de identificadores, hashes y números. Omite vectores de muestras,
rutas privadas, credenciales, campos desconocidos y objetos de respuesta
completos. No reescribe recibos históricos. El tiempo de cálculo se identifica
como medido y se distingue de los diez segundos necesarios para reunir ECG.

Se mantienen los cuatro expertos y los pesos operativos:
V3 34,144460 %, C2 28,776523 %, FCN 13,728699 %, TCN 23,350318 %.
La auditoría de candidatos y de atribución está en
[e5c_ux_auditoria_cientifica.md](e5c_ux_auditoria_cientifica.md).

No se añade TST, SVM-RBF ni LightGBM: su sensibilidad AFIB histórica no
justifica un quinto experto. No se habilitan mapas de regiones ECG: el control
de aleatorización de Integrated Gradients no se superó. La explicación
acreditada es la regla matemática y las salidas nativas, sin atribuir ondas P,
irregularidad R-R ni criterios sanitarios no verificados. La revisión
sanitaria continúa pendiente.

Las cifras originales no cambian. P→Q usa la política operativa: macro-F1
0,720044, FP 21 y FN 0, con solo nueve ventanas AFIB en Q. Q→P utiliza otros
pesos: macro-F1 0,930260 y FN 26, frente a 11 de V3. No son el mismo modelo
ponderado ni evidencia de mejora general. La validación histórica reutilizada
contiene ocho participantes y solo dos con AFIB; no representa todos los
registros de MIT-BIH ni un test independiente.

## Comprobación reproducible

La primera revisión se conserva sin sobrescribir bajo
`private/e5c-ux-criterio-expertos/revision-20261110-01/`. La corrección anterior
se acredita por separado bajo
`private/e5c-ux-criterio-expertos/correction-20261110-02/`, fuera de Git.
Se distinguen:

1. Capturas de la aplicación productiva con señal permitida y decisiones
   auténticas archivadas, transportadas por una API local de presentación.
   No son nuevas ejecuciones de modelos.
2. Casos artificiales identificados: empates, indisponibilidad, errores,
   muchas filas históricas y estados de sesión. No acreditan eficacia.
3. Regresiones de componentes, consumidor y contratos, con datos fabricados.

Se comprueban temas claro/oscuro, 1920×1080 y 1366×768 a 100 %, explicación,
historial, teclado, foco, 200 % y móvil 390×844. Las medidas incluyen altura
de tarjetas, ECG, transporte, scroll y controles fuera del viewport. En móvil
y zoom elevado se permite desplazamiento vertical para conservar el acceso;
no se usa escala del 80 %, reducción general de fuentes ni recorte de controles.

WCAG 2.2 AA se usa como referencia de
[contraste](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html),
[reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html),
[foco visible no oculto](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html)
y [tamaño de objetivos](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html).
Las comprobaciones realizadas no constituyen una certificación WCAG completa.

El diario científico conserva 225 invocaciones de las 300 autorizadas,
sin pendientes y sin consumo nuevo. No se conectó MQTT físico ni se adquirieron
señales humanas. Tampoco se entrenaron modelos ni se abrió el test reservado.

## Uso para la demostración

1. Arrancar el servicio local habitual y el frontend de esta rama, con sus
   artefactos autorizados ya instalados. Elegir modo claro y zoom 100 %.
2. Replay → MIT-BIH → Elegir registro. Abrir registro o tramo según la biblioteca
   existente; no se cambian las demostraciones E2.
3. En Criterio de expertos pulsar Iniciar; después Reproducir si estaba parado.
4. Leer el resultado y el intervalo. Pulsar un experto o «¿Por qué esta
   decisión?» para consultar votos, pesos y reglas.
5. Historial permite revisar intervalos anteriores; Escape cierra el diálogo.
6. Detener confirma el cierre y conserva resultados de la misma fuente.
   Cambiar a Capturas/CSV o Directo limpia las decisiones del criterio y
   devuelve la tarjeta FC sin inventar una estimación.
7. Al regresar a MIT-BIH, abrir el registro y pulsar Iniciar para una nueva
   sesión. No se recuperan automáticamente votos ni análisis anteriores.

El criterio sigue limitado a MIT-BIH MLII, mV, 360 Hz y contexto/cadencia
10/10 s. Los perfiles V3 de 5, 7 y 10 s, la biblioteca y el resto de funciones
mantienen sus contratos. La mejora observada es de distribución y carga visual;
no se ha medido una mejora clínica ni del tiempo de respuesta del usuario.

## Corrección de la asociación entre señal y decisiones

El problema procedía de reutilizar `stop()` para cambiar de fuente: ese método
conserva deliberadamente las filas para poder revisar una pausa. Además, la
clave del criterio era nula tanto en CSV como en Directo y no distinguía sus
transiciones. El estado local del diálogo podía mantener una decisión anterior.

`resetSource()` es ahora una operación distinta de `stop()`:

- Vacía de forma síncrona decisiones, política, votos, cola e historial
  operativo y aumenta la generación de invalidación.
- Aborta peticiones de preparación/inferencia y rechaza respuestas tardías.
  Si START ya salió, conserva su respuesta acotada para recuperar el ID remoto
  y detenerlo; abortarlo prematuramente podría perder ese identificador.
- Conserva privadamente el ID mínimo de la sesión mientras se confirma STOP.
  El estado público ya no expone la sesión ni su decisión como actuales.
- Comparte la parada pendiente y los DELETE en curso. Un fallo mantiene
  «Parada sin confirmar» y bloquea START. Los cambios posteriores de fuente no
  reintentan la parada automáticamente; el botón de reintento actúa sobre el
  mismo ID, nunca sobre una sesión ajena.

App emite el reset antes de una carga asíncrona o cambio real de modo/origen,
registro, canal, CSV o referencia. Una clave semántica adicional incorpora
modo, origen, identidad, época, reloj y canal para detectar cambios del
productor antes de pintar. Excluye `execution_id`: pausar cambia la ejecución
interna pero conserva la misma señal. Seek y reinicio tienen reset explícito.
Los clics redundantes sobre el modo o pestaña ya activos no reinician nada.

La tarjeta y sus diálogos filtran por identidad de fuente y por generación de
reset durante el propio render. Directo/CSV muestran los requisitos físicos
y de política pendientes de la fuente, consultados al servicio sin inferencia;
si la parada sigue pendiente, también muestran ese estado y su acción.
No se ofrecen votos ni historial de MIT-BIH en esas fuentes. Una pausa en
MIT-BIH conserva su historial correctamente identificado. Los recibos, diario,
hashes y evidencias científicas del disco permanecen intactos.

## Explicación y espacio de trabajo

El diálogo «¿Por qué esta decisión?» utiliza hasta 1020 px de ancho, con
resultado, acuerdo y apoyo ponderado arriba, cuatro expertos seleccionables y
el detalle de uno solo. Sus métricas utilizan columnas en escritorio. Las
métricas de ajuste, reglas completas, referencia y limitaciones extensas quedan
bajo demanda. Los pesos siguen siendo influencia matemática, no probabilidades
clínicas.

«← Volver a la explicación» es un botón con área de interacción de al menos
44 px, hover y foco. Mantiene experto y segmento, y devuelve el foco al experto
seleccionado. No solicita inferencia ni reinicia la sesión. Cambiar de fuente
invalida el diálogo, por lo que Volver no restaura una decisión obsoleta.

La corrección anterior utilizó 440 px en escritorio amplio y 420 px en
portátiles. El refinamiento vigente los reduce a **380 y 360 px**, respectivamente,
conservando tipografías y controles sin escalar la aplicación ni recortar contenido.
Los cuatro votos mantienen una fila en escritorio. Las medidas actuales y sus
límites aparecen en la sección de entrega vigente, separadas de los recibos históricos.

## Verificación de la corrección

La evidencia original de la primera revisión y sus capturas se conservan. Sus
medidas de 380/400 px y el antiguo desplegable describen esa versión anterior,
no el estado de aquella corrección. Sus recibos distinguen fallos iniciales de fixture,
hallazgos reales del navegador y comprobaciones repetidas después de corregirlos.

La comprobación científica independiente confirma 1.038 archivos protegidos
idénticos y 225/300 invocaciones históricas (22 operaciones completas, ninguna
pendiente). Esta intervención no añade inferencias entrenadas. La adquisición
física no se ensaya: el navegador emplea señal archivada permitida, la decisión
del criterio ya conservada, estados V3 artificiales y WebSocket local artificial.

### Resultado archivado de correction-20261110-02 (10/11/2026)

| Comprobación | Resultado real |
|---|---|
| Frontend completo, 38 archivos | **847/847 casos** aprobados; incluye todas las regresiones específicas. |
| Backend completo, 15 archivos | **556/556 casos** aprobados, con ejecutores artificiales. |
| Total sin duplicar subconjuntos | **1.403 casos**; sin fallos, omisiones ni cancelaciones finales. |
| Lint, build, revisión del diff | Correctos. Vite advierte del chunk principal de 538,72 kB; no bloquea la compilación. |
| Ciencia y evidencias previas | **1.038 archivos protegidos idénticos**; los 17 archivos pendientes iniciales tienen copia íntegra verificada. |
| Presupuesto | **225/300 histórico; 0 nuevas invocaciones** y ninguna operación pendiente. |

Las suites se ejecutaron directamente con Node para contar los casos TAP reales,
no solo sus archivos. La primera suite frontend detectó siete fallos del
simulador de selección: extraía el callback de App sin proporcionar su nueva
dependencia `resetExpertSource`. Se completó ese simulador y se reforzó la
aserción del reset previo a la carga; no se cambió la biblioteca. La repetición
completa pasó con fuentes y dependencias idénticas antes y después.

Las baterías de navegador se conservan por separado: 32 comprobaciones visuales,
24 de ciclo de vida, 9 de ventanas superpuestas y 9 adicionales del diálogo en
ambos temas y tamaños. Algunas recorren estados comunes; no se presentan como
un total de casos independientes ni se suman a las pruebas unitarias.

| Estado comprobado | Ancho lateral | Contenido / altura lateral | Resultado |
|---|---:|---:|---|
| MIT-BIH, ambos temas, 1920×1080 | 440 px | 1007 / 1007 px | Sin scroll; V3, criterio y seis acciones visibles. |
| MIT-BIH, ambos temas, 1366×768 | 420 px | 695 / 695 px | Sin scroll; V3, criterio y seis acciones visibles. |
| CSV/Directo, ambos temas, 1920×1080 | 440 px | 1007 / 1007 px | FC, análisis, criterio incompatible y ADC accesibles sin desplazar. |
| CSV/Directo, ambos temas, 1366×768 | 420 px | 786 / 695 px | FC y acciones V3 visibles; 91 px de scroll para contenido secundario. |

V3 mide aproximadamente 326/322 px y el criterio 336/332 px en los dos
escritorios con una decisión archivada. El ECG conserva 1457×740 y 923×428 px,
respectivamente. El diálogo de explicación mide **1020×672,3 px** en 1920,
con cuerpo 600/600 px (sin scroll). También se verifica en 1366 y ambos temas.
El botón de retorno conserva FCN/C2 según el recorrido, registro e intervalo,
restaura el foco al experto y no añade solicitudes de inicio ni clasificación.

A zoom nativo del 200 % y en 390×844 se conserva reflow sin desbordamiento
horizontal; existe desplazamiento vertical accesible. No se afirma que toda
la auditoría expandida quepa sin scroll. Chrome headless y la emulación móvil
no sustituyen ensayos en teléfonos físicos ni una auditoría WCAG completa.
Las comprobaciones con teclado incluyen el retorno del detalle, la apertura
del historial de las cuatro ventanas y Escape; no certifican cada control de
la aplicación. El modo claro ha sido inspeccionado visualmente.

Se conservaron los fallos intermedios: altura insuficiente inicial de 1366,
reintento automático de STOP tras fallo (corregido), falta de identidad de
sesión/cobertura de anotación en fixtures y eventos Enter incompletos del
controlador del navegador. No se atribuyen los fallos de fixtures al modelo.
El recibo estático inicial que no detectó el reintento de STOP sigue disponible,
con una revisión posterior que reconoce y corrige esa omisión.

En aquella corrección no se identificaron bloqueantes de interfaz. No se ensayaron
adquisición física, MQTT real ni nuevas inferencias. Las salidas V3 son
artificiales y el criterio utiliza su recibo auténtico archivado de 203:10–20 s;
los escenarios HTTP retrasados/fallidos son simulados. No hay nueva evidencia
de rendimiento clínico ni de mejora de la clasificación.

Recibos históricos conservados bajo `private/e5c-ux-criterio-expertos/correction-20261110-02/`:

- `verification/frontend-final-02/receipt.json`.
- `verification/backend-final-01/receipt.json`.
- `verification/static-final-01/receipt.json`.
- `visual-1794308030300/receipt.json`.
- `lifecycle-1794308026652/receipt.json`.
- `stress-overlap-1794308070189/receipt.json`.
- `dialog-matrix-1794308185582/receipt.json`.
- `science/preservation-final.json` e `inventory-final.json`.

### Inventario histórico de correction-20261110-02: 19 archivos

- `docs/ml/e5c_ux_auditoria_cientifica.md`
- `docs/ml/e5c_ux_criterio_expertos.md`
- `frontend/src/App.jsx`
- `frontend/src/components/ExpertCriterionDetails.jsx`
- `frontend/src/components/ExpertCriterionPanel.jsx`
- `frontend/src/components/InferencePanel.jsx`
- `frontend/src/components/StatusPanel.jsx`
- `frontend/src/components/TechnicalPanel.jsx`
- `frontend/src/hooks/useExpertCriterion.js`
- `frontend/src/lib/expertCriterion.js`
- `frontend/src/lib/expertCriterion.test.js`
- `frontend/src/lib/expertCriterionPanel.test.js`
- `frontend/src/lib/expertCriterionPresentation.js`
- `frontend/src/lib/inferencePresentation.test.js`
- `frontend/src/lib/issue142Mode.test.js`
- `frontend/src/lib/mitbihLibrarySelector.test.js`
- `frontend/src/lib/signalHierarchy.test.js`
- `frontend/src/styles/app.css`
- `frontend/src/styles/expertCriterion.css`

Se conservan los cambios de la entrega anterior. Los dos archivos adicionales
son el hook que expone `resetSource` y la adaptación del simulador de pruebas
de la biblioteca. No hay staging, commit, push, PR ni merge. La rama y HEAD
indicados al comienzo permanecen intactos. Las capturas y el paquete de revisión
se guardan fuera de Git en `artifacts/tfg/e5c_ux_correccion_final_2026-11-10/`.


## Refinamiento vigente y entrega 20261110-03

Esta sección corresponde al encargo de estrechar el panel, recuperar la identidad
V3 y auditar la admisión de Directo/CSV. Conserva íntegros los paquetes y recibos
anteriores. Evidencia nueva: `private/e5c-ux-criterio-expertos/refinement-20261110-03/`.
No añade E6/E7, campañas ni inferencias entrenadas.

### Distribución medida

| Estado, zoom 100 % | Panel anterior → actual | ECG anterior → actual | Ganancia horizontal |
|---|---:|---:|---:|
| 1920×1080, claro y oscuro | 440 → **380 px** | 1457×740 → **1517×740 px** | **60 px**, misma altura |
| 1366×768, claro y oscuro | 420 → **360 px** | 923×428 → **983×428 px** | **60 px**, misma altura |

En MIT-BIH a 1920 no hace falta desplazamiento lateral interno. A 1366 hay
5 px de desplazamiento secundario en el estado medido; los resultados y las
acciones de sesión permanecen accesibles. En CSV a 1366 son 86 px para contenido
secundario, con FC y acciones V3 visibles. Móvil y zoom nativo 200 % utilizan
reflow y desplazamiento vertical; no se promete que todo el contenido expandido
quepa a la vez. No hay zoom CSS global, reducción general de letra ni recorte
para esconder acciones. Estas medidas describen las capturas ensayadas, no
cualquier historial o combinación posible de contenido.

### Matriz de admisión actual

| Fuente | Entrada física acreditada | Adaptador/admisión | Inferencia real nueva | Bloqueo o limitación |
|---|---|---|---|---|
| MIT-BIH original autorizado | MLII, mV, 360 Hz y muestras contrastadas por la ruta existente | Ruta original 10/10 y autoridad conservadas | **0**; recibo auténtico archivado reutilizado para interfaz | Desarrollo autorizado; no evaluación clínica |
| Capturas/CSV A0 | Cuentas y tiempos originales según el archivo; no calibración ni derivación equivalente | Descriptor e inspección original condicionados, sin conversión | **No** | Calibración ADC→mV, derivación, polaridad, cadencia física y política de dominio de los cuatro expertos pendientes |
| Directo A0 | Contrato de transporte documentado; sin ensayo físico nuevo | Mismo criterio visible y admisión condicionada; adquisición independiente | **No** | Las mismas carencias; sin muestras no se acredita soporte completo |

La [auditoría de fuentes y contrato de admisión](e5c_fuentes_admision.md) describe
hardware, metadatos, preparaciones independientes y protocolo futuro. El resultado
actual para ADC es un bloqueo explicado, **no un clasificador validado ni una
predicción N por defecto**. V3 conserva su ruta ADC experimental previa; eso no
acredita la admisión del comité completo.

### Los 21 puntos de entrega

1. **Rama y HEAD:** `feat/e5c-ux-criterio-expertos-final`,
   `2c98a3d3d7c889cc8669ac0ebedd5ffe20555dd6`. Sin staging, commit, push, PR ni merge.
2. **Conservación:** permanecen los 19 archivos pendientes anteriores, `resetSource`,
   el historial separado, detalle por experto, retorno con foco, botón único
   Iniciar/Detener, muestras y recibos científicos. Se añaden únicamente cambios
   autorizados de admisión, presentación, documentación y regresiones.
3. **Anchura:** 380 px en 1920 y 360 px en 1366, medidas en claro y oscuro.
4. **Gráfica:** gana 60 px en ambos tamaños; conserva 740/428 px de altura.
5. **Capturas:** los recibos visuales, configuración, ciclo de vida, fuentes,
   ventanas superpuestas y diálogos citados abajo
   contienen 77 capturas en seis baterías: claro/oscuro, escritorio, presentación, 200 % y móvil.
   No son una nueva ejecución de modelos ni pruebas en teléfonos físicos.
6. **V3:** «Análisis de ritmo» y «CNN 1D multiescala · ensemble V3» identifican el
   modelo en MIT-BIH, CSV y Directo. Una sola línea expresa segmento/cadencia;
   se conservan sesión, intervalo, decisión, controles y resaltado automático.
   Un MIT-BIH cargado se reconoce antes de que su productor emita muestras;
   la tarjeta distingue selección de fuente, preparación y sesión.
7. **Configuración:** modelo, perfil y estado se leen primero. Los detalles están
   en «Cómo funciona el modelo», «Limitaciones y evaluación», «Explicación de
   ventanas AFIB» e «Información técnica avanzada». Simuladores/pruebas aparecen
   agrupados aparte, conservando su función y selección.
8. **Información técnica:** se conservan arquitectura, semillas, épocas,
   parámetros, umbral exacto, métricas históricas, versiones, política, hashes,
   identidad del segmento y límites. Se mantienen bajo demanda, sin perder datos.
9. **Restricción original:** E5-C verifica señal MLII/mV/360 Hz de MIT-BIH contra
   autoridad y amplitudes originales; su preparación no acredita cuentas ADC.
10. **Contratos requeridos:** identidad física, referencia/ganancia/offset,
    derivación y polaridad verificadas, reloj real, continuidad, soporte 10/10,
    procedencia y preparación autorizada para cada uno de V3, C2, FCN y TCN.
11. **Adaptador implementado:** `expert-source-admission/1.0.0` expone inspecciones
    `/source-readiness` y `/source-window-inspection`. Comprueba metadatos y
    soportes originales sin convertir ADC, remuestrear, cargar redes ni emitir votos.
    Un soporte coherente queda `consistent_unvalidated`, con `model_input: null`.
12. **Compatibilidad vigente:** la clasificación del criterio continúa disponible
    solo en MIT-BIH autorizado conforme al contrato original. V3 no cambia.
13. **Bloqueo ADC:** falta acreditar calibración, derivación, polaridad, cadencia
    física y política de dominio. Un `calibration_ref` declarado por el cliente
    no desbloquea nada; no se omiten expertos ni se redistribuyen pesos.
14. **Verificación de entrada:** pruebas del descriptor y de ventanas con
    identidades, ticks, índices, unidades, canal, frecuencia observada, huecos,
    colas EOF, saturación y constancia. También se importan el productor real
    `createEcgIngestion` y el parser CSV con datos artificiales. El límite >20 ms
    de inspección procede del consumidor existente; no reemplaza >15 ms de la
    preparación V3. Ruido fisiológico: `not_assessed`.
15. **Ciclo seguro:** `resetSource` limpia antes de pintar y rechaza respuestas
    tardías; conserva privadamente el ID hasta confirmar STOP. Pausa conserva
    el histórico de la misma fuente; seek/restart/cambio de fuente lo invalidan.
    STOP no confirmado bloquea START y solo se reintenta expresamente. EOF drena
    ventanas completas. La consulta de admisión usa cancelación y generación.
16. **FC/R-R:** cálculos, eventos, retención de 1 s y mosaico intactos. FC visible
    en CSV/Directo, ausente en biblioteca MIT-BIH original según su perfil existente.
17. **Explicación:** votos, pesos fijos, reglas y contribuciones matemáticas.
    Integrated Gradients sigue sin habilitarse tras su control negativo;
    revisión sanitaria pendiente. No se inventan causas fisiológicas.
18. **Pruebas:** frontend **872/872 en 39 archivos**; backend **598/598 en 16**;
    total real **1.470**, sin sumar otra vez subconjuntos. Los recibos certifican
    fuentes/dependencias estables durante cada ejecución. El recibo backend se
    reutiliza tras acreditar que sus archivos y dependencias siguen idénticos.
    Las seis baterías Chrome se solapan y no se suman a los casos de las suites.
    Lint, build y revisión del diff aprobados según `verification/static-final02/receipt.json`.
    Vite advierte del chunk principal de 547,20 kB; no es un fallo de compilación.
19. **Presupuesto:** **0 forwards nuevos**; diario E5-C **225/300**, 22 operaciones
    completas, ninguna pendiente. No entrenamiento, recalibración, atribuciones,
    test reservado, conexión MQTT física ni nueva adquisición humana.
20. **Inventario:** 31 archivos pendientes detallados a continuación; incorpora
    el trabajo previo completo. Evidencias privadas, capturas y ZIP quedan fuera de Git.
21. **Limitaciones pendientes:** habilitar el comité ADC requiere la evidencia
    física y política citadas, además de evaluar generalización. Los datos
    artificiales y recibos históricos prueban integración, no eficacia clínica.
    No se identifica un bloqueo técnico en los recorridos verificados; se conserva
    la indisponibilidad científica de CSV/Directo como resultado explícito.

### Recibos vigentes y límites de la evidencia

Bajo `private/e5c-ux-criterio-expertos/refinement-20261110-03/`:

- `verification/frontend-final03/receipt.json`: 872 casos, 39 archivos.
- `verification/backend-final01/receipt.json`: 598 casos, 16 archivos.
- `verification/static-final02/receipt.json`: lint, build y diff aprobados.
- `visual-1794313490244/receipt.json`: 35 comprobaciones, 23 capturas.
- `configuration-1794313461834/receipt.json`: 25 comprobaciones, 23 capturas.
- `lifecycle-1794313458506/receipt.json`: 24 comprobaciones, 10 capturas.
- `stress-overlap-1794313459777/receipt.json`: 9 comprobaciones, 6 capturas.
- `dialog-matrix-1794313459723/receipt.json`: 9 comprobaciones, 8 capturas.
- `sources-1794313491161/receipt.json`: 17 comprobaciones, 7 capturas.
- `science/acquisition-audit-preservation.json`: comparación de 1.038 archivos;
  1.036 iguales y dos cambios autorizados en router/servicio, sin alterar pesos,
  preparación, política, resultados ni diario científico.

Las salidas V3 usadas en Chrome son fixtures identificados. Los valores del
criterio proceden del recibo auténtico archivado de 203:10–20 s, con identidades
locales de transporte para presentar la interfaz actual. Los estados START/STOP,
HTTP retrasado/fallido, CSV y WebSocket son artificiales. Se mantienen también
los intentos intermedios y sus fallos; solo los recibos anteriores acreditan el
cierre actual. Chrome headless y emulación móvil no equivalen a validación de
usabilidad por sanitarios, dispositivo físico ni certificación WCAG completa.

En la revisión independiente apareció un problema de diagnóstico P2: el descriptor
se apoyaba en la última muestra visual, que podía carecer de unidad y reloj,
aunque la envolvente analítica original sí los proporcionaba. App conserva ahora
solo los metadatos mínimos de una envolvente original válida; su identidad y
su ejecución deben coincidir con la fuente vigente antes de utilizarlos. No
inventa unidad ni reloj y no envía RAW en la consulta de disponibilidad. Las
nuevas regresiones y la batería `sources` verifican CSV y WebSocket artificiales
con el productor real; el servicio devuelve los cinco bloqueos físicos reales,
sin añadir carencias espurias de canal/reloj. También se comprueba el resultado
AFIB artificial de V3 en CSV y la accesibilidad de STOP en 1920/1366.

Los intentos intermedios se conservan: doce fallos del harness por faltar el
nuevo hook React de admisión, dos aserciones que contabilizaban como ejecución
la consulta HTTP informativa y ajustes de fixtures ADC de número de ventanas y
texto del detector. Se corrigieron sus contratos y se repitieron las pruebas.
No son errores atribuidos al modelo ni resultados de inferencias entrenadas.
El recibo frontend vigente es `frontend-final03`; los anteriores no se presentan
como verificación del árbol definitivo.

Paquete local de revisión:
[ZIP](../../artifacts/tfg/e5c_ux_fuentes_refinamiento_2026-11-10.zip) y
[galería de capturas](../../artifacts/tfg/e5c_ux_fuentes_refinamiento_2026-11-10/index.html).
Son artefactos locales excluidos de Git, no dependencias de arranque del frontend.

### Inventario vigente completo: 31 archivos

- `backend/src/research/expertCriterionRouter.js`
- `backend/src/research/expertCriterionService.js`
- `backend/test/expertCriterionRouter.test.js`
- `frontend/src/App.jsx`
- `frontend/src/components/ExpertCriterionPanel.jsx`
- `frontend/src/components/InferencePanel.jsx`
- `frontend/src/components/StatusPanel.jsx`
- `frontend/src/components/TechnicalPanel.jsx`
- `frontend/src/hooks/useExpertCriterion.js`
- `frontend/src/lib/ecgCaptureSelection.test.js`
- `frontend/src/lib/expertCriterion.js`
- `frontend/src/lib/expertCriterion.test.js`
- `frontend/src/lib/expertCriterionPanel.test.js`
- `frontend/src/lib/inferencePreparation.js`
- `frontend/src/lib/inferencePresentation.test.js`
- `frontend/src/lib/issue142Mode.test.js`
- `frontend/src/lib/mitbihLibrarySelector.test.js`
- `frontend/src/lib/runTests.js`
- `frontend/src/lib/signalHierarchy.test.js`
- `frontend/src/styles/app.css`
- `backend/src/research/expertSourceAdmission.js`
- `backend/test/expertSourceAdmission.test.js`
- `docs/ml/e5c_fuentes_admision.md`
- `docs/ml/e5c_ux_auditoria_cientifica.md`
- `docs/ml/e5c_ux_criterio_expertos.md`
- `frontend/src/components/ExpertCriterionDetails.jsx`
- `frontend/src/hooks/useExpertSourceReadiness.js`
- `frontend/src/lib/expertCriterionPresentation.js`
- `frontend/src/lib/expertSourceReadiness.js`
- `frontend/src/lib/expertSourceReadiness.test.js`
- `frontend/src/styles/expertCriterion.css`
