# E7 · Tres vistas operativas de ECG Research Monitor

## Alcance y base

E7 organiza la presentación del monitor en tres vistas. La base es `develop`,
`7e5d4f78a4bd8566263913df75ab1a6a64d7a6d1`, integración E5 mediante PR #167.
El árbol inicial estaba limpio, sin staging. Rama: `feat/e7-vistas-operativas-ecg`.
La rama E6, sus cambios y sus evidencias locales se habían retirado por decisión
expresa del autor antes de E7. No se reconstruyen sus atribuciones ni sus mapas.
La explicación matemática ya integrada en E5 se conserva.

No se modifican modelos, pesos, preparación, umbrales, FC/R-R, perfiles temporales,
permisos, datos ni recibos científicos. La comprobación de interfaz utiliza
transportes y salidas controladas, identificadas como fixtures; no ejecuta redes
entrenadas ni conecta MQTT físico. Una captura de esas pruebas acredita la
presentación y el recorrido de la aplicación, no precisión de clasificación.

## Diagnóstico y lectura de los bocetos

Los tres PDF del autor se renderizaron e inspeccionaron antes de implementar.
Las imágenes de esta revisión permanecen fuera de Git en
`private/e7-vistas/bocetos/`. Cada PDF tiene una página de 600 × 423 puntos.

1. Vista 1: trazado grande a la izquierda y columna lateral a la derecha.
   Coincide con la aplicación existente; se conserva como **Monitor**.
2. Vista 2: señal arriba a la izquierda, zona lateral y banda inferior amplia.
   Sugiere separar controles, señal e indicadores. Se elige **Panorámica**:
   controles a la izquierda, ECG dominante en la zona principal e indicadores
   debajo. El espacio inferior se adapta al contenido disponible para cada fuente.
3. Vista 3: columna izquierda estrecha, región central superior y espacio inferior
   y lateral. No identifica qué debe contener cada rectángulo. Se interpreta como
   oportunidad de consulta detallada junto al trazado: **Revisión** ofrece una
   lista de decisiones conservadas y su explicación sin desplazar Replay.

Tras la primera revisión, el autor autorizó refinar la composición utilizando
las referencias PNG. Este ajuste concreta la ubicación de navegación, controles,
historial y detalles; conserva la lectura inicial de los PDF y el alcance de E7.
Las referencias visuales orientan la distribución, sin aportar señales,
predicciones ni nuevos requisitos clínicos. La composición vigente es la descrita
a continuación; las capturas anteriores documentan iteraciones, no el diseño final.

Los rectángulos vacíos no se interpretan como nuevas funciones clínicas. Se
descarta implementar tres copias de la aplicación, tres canvas ocultos o simples
variaciones del ancho del ECG. Tampoco se añade una señal sintética decorativa.

Fortalezas de E5: fuentes y sesiones centralizadas, renderer con ResizeObserver,
historial conservado, contraste por tema, STOP explícito y referencia independiente.
Problemas que E7 aborda: una única composición lateral y necesidad de abrir
diálogos para revisar decisiones. La columna lateral continúa siendo útil para
monitorización; las nuevas vistas responden a otras tareas, no la sustituyen.

## Decisiones de diseño

| Vista | Necesidad y tarea principal | Información secundaria | Compromiso |
|---|---|---|---|
| Monitor | Seguir ECG y consultar análisis actual en paralelo | Historia y explicación en los diálogos existentes | Conserva la composición original y todo su contenido; la columna lateral reduce la anchura del trazado |
| Panorámica | Dar prioridad al ECG y reunir los controles de señal en un lateral | Indicadores actuales y sus controles en una banda inferior | La banda adopta la altura de su contenido y muestra las tarjetas completas; con poca altura se desplaza el área de trabajo |
| Revisión | Elegir un intervalo histórico a la izquierda y leer su detalle debajo del ECG | Indicadores operativos actuales en una columna derecha independiente | El historial describe su propio intervalo; no se sincroniza artificialmente con la posición actual del ECG |

Los controles **Monitor / Panorámica / Revisión** se sitúan en la cabecera,
inmediatamente antes del grupo **Directo / Replay**, con el mismo estilo de
controles segmentados. Son grupos distintos: uno selecciona distribución y el
otro selecciona fuente. Tienen nombre, marca de disposición y estado
`aria-pressed`. Se operan con Tab, Enter y Espacio;
las flechas izquierda/derecha y Home/End permiten recorrer el grupo. No se guarda
señal ni resultados en almacenamiento del navegador. Al recargar se inicia Monitor.

La composición de escritorio reserva 224 px para los controles laterales de
Panorámica. La banda inferior adopta la altura natural de los indicadores, sin
recortar las tarjetas ni añadir desplazamiento dentro de ellas; el ECG ocupa el
espacio restante con un mínimo de 280 px. Si falta altura, se desplaza el área de
trabajo completa. En Revisión, la lista histórica ocupa una columna izquierda
de 210 px, el ECG permanece en el centro y los indicadores actuales ocupan una
columna derecha de 310 px. El detalle seleccionado aparece debajo del ECG, con
su intervalo original, referencia anotada y predicción diferenciados. Si no hay
selección, esa región muestra una indicación compacta. El resultado histórico
adopta la altura natural de su contenido, sin límite de altura ni desplazamiento
interno: cuando hace falta, se desplaza el área de trabajo exterior. En escritorio,
la comparación distribuye en tres columnas la referencia y los dos resultados
cuando están disponibles; los metadatos se organizan en dos columnas. En pantallas
estrechas ambas regiones pasan a una columna.

El botón compartido «Volver al último» de la tarjeta del Criterio tiene borde
visible y una altura mínima de 44 px. En Panorámica se coloca debajo de la clase
N/AFIB, para evitar que compitan por el mismo espacio. Este ajuste sólo modifica
su presentación: conserva los manejadores y el comportamiento existente del
Criterio.

Estas medidas describen la composición amplia y no son dimensiones universales.
Las reglas adaptables reorganizan controles y regiones cuando disminuye el ancho.
En móvil o con zoom, el contenido se apila y puede requerir desplazamiento vertical
para alcanzar los indicadores, la explicación y las acciones. No se reduce
globalmente el texto para conservar la composición de escritorio.

La información experimental y los significados de color conservan la política
existente. Un resultado ausente nunca se convierte en N. Las anotaciones MIT-BIH
siguen siendo independientes de los modelos. En Directo/CSV no se habilita el
Criterio; en biblioteca MIT-BIH se mantiene oculta la tarjeta FC.

## Arquitectura y ciclo de vida

```mermaid
flowchart TD
  A[App: fuente, época, reloj, Replay, sesiones] --> S[Un EcgMonitor / un canvas]
  A --> M[Un StatusPanel: FC, V3 y Criterio compatible]
  A --> R[ReviewWorkspace: lectura de resultados conservados]
  V[OperationalViewNav: preferencia visual] --> L[Distribución CSS de los mismos componentes]
  H[AppHeader: navegación antes de Directo / Replay] --> V
  L -. geometría mediante ResizeObserver .-> S
  A --> D[Diálogos existentes de biblioteca, captura y detalles]
```

`App` conserva los hooks de WebSocket, captura, Replay, biblioteca, inferencia,
Criterio y autoanálisis. `operationalView` no forma parte de `source_ref`, época,
reloj, `execution_id`, política temporal, claves de sesión ni `runKey` automático.
Ningún cambio de vista llama a START, STOP, seek, reset o carga de modelo.

Se mantienen la posición y las claves React de `EcgMonitor` y `StatusPanel` entre
vistas. Esto conserva buffer, playout, instantánea congelada, eventos, candidatos
y retención visual de FC a un segundo. El canvas se redimensiona con su observador
existente. No se sustituye el algoritmo de preparación ni la escala declarada.

`ReviewWorkspace` consume datos aceptados que ya están en memoria. Se filtran por
fuente, época, reloj y canal y se comprueba la coherencia de la ejecución de cada
recibo. Una pausa puede cambiar la ejecución del productor sin invalidar los
recibos anteriores. La selección es de presentación y se limpia al cambiar la
fuente, hacer seek o retirar/cambiar la procedencia referencial. Consultar historia
no vuelve a ejecutar modelos ni cambia la reproducción. La explicación del
Criterio reutiliza los componentes de E5. Una decisión seleccionada permanece
fija cuando llegan nuevas; «Limpiar selección» permite elegir otra. La lista tiene
páginas de ocho elementos y conserva el límite existente de cien recibos, más
una única selección explícita si esta abandona el historial rodante.

Los controles V3 y Criterio de expertos muestran historiales mutuamente excluyentes.
El encabezado activo distingue las predicciones conservadas de V3 de las decisiones
ponderadas del comité. Ambos pueden contener los mismos intervalos y clases; esa
coincidencia no convierte sus recibos en un único resultado. Cambiar de historial
limpia la selección y vuelve a su primera página. Pulsar el control ya activo
conserva la selección y la página actuales.

### Responsabilidades conservadas

| Flujo | Componentes y estado reutilizados | Qué cambia con la vista |
|---|---|---|
| Directo | `useEcgWebSocket`, buffer de `ecgStream`, `EcgMonitor`, consumidor analítico | Sólo distribución y geometría; ninguna llamada MQTT/WebSocket nueva |
| CSV | `useEcgReplay`, lectura original, reloj, controles de transporte, eventos y FC | Sólo distribución; conserva velocidad, posición, pausa y EOF |
| MIT-BIH | `useMitbihLibrary`, páginas autorizadas y anotaciones, biblioteca y demostraciones E2 | Sólo distribución y consulta histórica; no se modifica la selección del registro |
| V3 | `useInferenceService`, `useAutomaticAnalysis`, `InferencePanel` | Ninguna clave de sesión o política depende de la vista |
| Criterio | `useExpertCriterion`, `ExpertCriterionPanel`, `ExpertCriterionDetails` | Los recibos existentes alimentan también la revisión, sólo para MIT-BIH compatible |
| FC/R-R | `StatusPanel`, retención visual y detector originales | Mismo componente y clave React; sin cambios del cálculo ni del mosaico |

No se desplazan nodos mediante portales ni se desmonta un motor para montar otro.
Revisión añade una proyección acotada de recibos; no añade canvas, temporizadores,
listeners de adquisición o suscripciones. Su memoización depende de los historiales
y de la identidad, no del avance del cursor a cada frame.

`AppHeader` recibe la navegación como contenido de presentación. Las regiones de
señal, controles, indicadores e historial permanecen en la misma estructura React;
CSS Grid y `display: contents` permiten distribuirlas sin trasladar sus motores.
En Revisión, `review-library` y `review-detail` son hijos hermanos: el historial
forma la columna izquierda y el detalle ocupa la región inferior del ECG.

### Inventario de implementación

| Archivo | Responsabilidad en E7 |
|---|---|
| `frontend/src/App.jsx` | Estado de vista y composición compartida; conserva adquisición y análisis |
| `frontend/src/components/AppHeader.jsx` | Ubica la navegación de vistas antes de Directo / Replay |
| `frontend/src/components/OperationalViewNav.jsx` | Selector visible, estado activo y navegación por teclado |
| `frontend/src/lib/operationalViews.js` | Nombres, descripciones y desplazamiento entre vistas |
| `frontend/src/components/ReviewWorkspace.jsx` | Lista histórica lateral y detalle independiente debajo del ECG |
| `frontend/src/lib/operationalReview.js` | Proyección acotada, identidad de fuente y paginación de recibos |
| `frontend/src/styles/operationalViews.css` | Composiciones amplias y redistribución adaptable |
| `frontend/src/styles/expertCriterion.css` | Presentación compartida del botón «Volver al último», sin modificar sus manejadores |

Las pruebas específicas, la integración en el ejecutor y los scripts de navegador
se relacionan junto con sus resultados en la documentación de verificación.

### Uso de las vistas

1. Selecciona Directo o Replay y la fuente como en E5. Monitor es la vista inicial.
2. Cambia a Panorámica para consultar el ECG ampliado con controles de señal a la
   izquierda e indicadores debajo. Conservan sus acciones y desplegables.
3. Cambia a Revisión, elige V3 o Criterio de expertos y comprueba el encabezado del
   historial activo. Selecciona un intervalo de la lista izquierda. Su detalle e
   intervalo original aparecen debajo del ECG; los
   indicadores actuales permanecen a la derecha. La gráfica sigue su recorrido
   actual: seleccionar una fila no hace seek ni vuelve a analizarla.
4. En una fila del Criterio, abre «Cómo se obtuvo esta decisión» para consultar los
   votos y contribuciones de E5. No es un mapa de atribución de la señal.
5. STOP y la reanudación explícita están en las tarjetas originales de análisis:
   a la derecha en Monitor y Revisión, y debajo en Panorámica en la composición
   amplia. Con poca altura, móvil o zoom puede ser necesario desplazarse hasta
   las acciones. Las vistas no anulan una suspensión manual.

La preferencia de vista permanece ajena a STOP manual, START/STOP pendientes,
respuestas tardías y EOF. Los cambios reales de fuente conservan sus protecciones
anteriores; E7 no los sustituye por un cambio de distribución.

## Accesibilidad y evaluación por tareas

Se usan como objetivos de diseño la [redistribución del contenido](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html),
el [foco visible](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html)
y el [contraste mínimo de texto](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html)
documentados por W3C. Esta revisión no acredita conformidad WCAG completa,
certificación clínica ni un estudio con profesionales sanitarios.

| Estado inicial y tarea | Recorrido esperado | Riesgo que se comprueba |
|---|---|---|
| Replay en marcha; cambiar distribución | Un clic en otra vista; volver con otro clic | Reinicio, otra fuente, duplicación de sesiones o ventanas |
| Resultado disponible; distinguir predicción/referencia | Tarjeta actual o Revisión → recibo | Confundir anotación y salida de IA |
| Decisión anterior; explicar sus votos | Revisión → Criterio → decisión → contribución | Presentar una decisión histórica como actual o recalcular pesos |
| Análisis suspendido; cambiar de vista | STOP → otra vista → continuar solo explícitamente | Pérdida de suspensión manual |
| Sin fuente o desconectado | Contexto de señal y estado operativo | Inventar muestra, FC o clase N |
| Portátil, móvil o zoom | Reflow y desplazamiento hasta acciones | Controles cortados, texto pequeño y scroll horizontal general |

Los recuentos de interacción son recorridos de controles, no tiempos humanos
medidos. En pantallas estrechas las regiones se apilan; el desplazamiento vertical
es parte del diseño. Las tarjetas no se comprimen mediante escala global.

## Verificación y evidencias

La ejecución final, sus recuentos y límites se documentan en
`docs/verification/e7_vistas_operativas.md`. Los recibos, capturas y renderizados
de PDF se conservan en `private/e7-vistas/`, fuera de Git. La instantánea inicial
registra hashes de los archivos versionados para verificar conservación del alcance.
