# E5-C · Monitorización automática y comparación de referencia

Revisión del 10/11/2026 sobre `feat/e5c-ux-criterio-expertos-final`, base
`2c98a3d3d7c889cc8669ac0ebedd5ffe20555dd6`. Esta entrega modifica la coordinación
y la presentación del análisis; conserva las políticas científicas y las
salidas históricas. El sistema sigue siendo un prototipo académico sin
validación clínica ni autorización para dirigir actuaciones en emergencias.
La comodidad de consulta no demuestra eficacia sanitaria.

## Preparar, iniciar y predecir son operaciones distintas

La carga de modelos verifica sus artefactos y deja residentes los pesos. No
clasifica una señal, no crea una verdad de referencia y no equivale a tener
una sesión activa. V3 conserva tres miembros C1; el Criterio prepara seis
checkpoints que componen cuatro bloques: V3, C2, FCN y TCN.

La política de inicio automático elimina las dos activaciones manuales
ordinarias en MIT-BIH: seleccionar una fuente permite preparar modelos;
avanzar el productor permite iniciar sesiones autorizadas. Abrir el catálogo,
cambiar tema o consultar un resultado histórico no ejecuta clasificaciones.
Cada predicción requiere una ventana real, completa y posterior a la frontera
autorizada de su sesión. El transporte y el ECG no esperan a que termine la
preparación del modelo.

V3 conserva su estado local `ARMED`. El primer soporte completo admisible
origina el POST de creación de sesión y, tras verificar su identidad, el envío
de la ventana. La precarga independiente del Criterio llama únicamente a
`/prepare`: termina en `READY`, sin POST `/sessions` ni ventanas. Al iniciar,
`expertScope` vuelve a calcular la frontera sobre el cursor actual. No usa la
posición antigua en la que terminó la precarga para recuperar ventanas previas.

La precarga del Criterio reutiliza la preparación en `READY` solo para la misma
identidad. `start()` sigue revalidando la autoridad en el backend; una carga
correcta no concede un permiso permanente. Dos llamadas concurrentes no crean
dos preparaciones/sesiones. `ERROR` exige reintento explícito de preparación;
`STOP_UNCONFIRMED` no admite ni preparación ni START nuevos.

## Control del usuario y del ciclo temporal

Cada análisis tiene una suspensión manual explícita. **Detener análisis** la
activa; **Reanudar análisis** es la acción que permite volver a iniciar. El
cambio de registro, canal, CSV o modo no debe levantarla. La detención del
análisis deja funcionar la recepción del ECG y los controles de reproducción.

| Suceso | Comportamiento esperado y verificado por las regresiones correspondientes |
|---|---|
| Sin fuente, catálogo abierto o Replay seleccionado y quieto | Puede existir precarga; no hay clasificación ni sesión por abrir el diálogo |
| Replay avanza | Admisión de fuente y rearme único de cada análisis elegible |
| Directo recibe muestras | V3 espera identidad original y autorización; conectar un socket sin muestras no basta |
| STOP manual | Suspensión persistente para ese análisis, también al cambiar de fuente |
| Reanudar análisis | Levanta la suspensión; la siguiente sesión parte de una frontera nueva |
| Pausa Replay | Conserva la política de invalidación/cancelación existente; al reproducir se puede crear otra sesión si no está suspendida |
| Seek o restart | Cambia la generación temporal; descarta asociaciones y respuestas de la generación anterior |
| EOF normal | Drena únicamente soportes completos ya aceptados; la cola incompleta no se rellena ni clasifica |
| STOP pendiente | Ningún START hasta la confirmación correspondiente a la identidad original |
| STOP sin confirmar | Estado visible y reintento explícito; no se descubre ni detiene una sesión ajena por aproximación |
| START V3 sin ACK verificable | Queda bloqueada la creación automática; comprobar el servicio, sin inventar el ID ni enviar un STOP aproximado |

Las generaciones del cliente, las identidades del productor y el ACK del
servicio son barreras distintas. Cancelar HTTP es una optimización; una
respuesta tardía nunca recupera el derecho a publicar por haber terminado.
Cuando START ya está en vuelo se conserva su respuesta acotada para conocer
el identificador remoto y completar su STOP compensatorio. `resetSource()`
limpia inmediatamente los resultados visibles, pero conserva internamente la
identidad necesaria para cerrar exactamente la sesión anterior.

Si V3 pierde la respuesta de creación y no conoce el identificador remoto,
el estado distingue esa incertidumbre de un STOP fallido sobre una sesión
conocida. Solo este último permite repetir DELETE con el ID exacto. El mensaje
**Verificar servicio** no afirma que la sesión desconocida se haya detenido.

Al abandonar o cerrar la página, el cliente del Criterio se retira y solicita
STOP con el identificador exacto mediante un DELETE pequeño con `keepalive`.
No conserva solicitudes de ventanas ni reinicia sesiones desde el documento
saliente. El retorno desde la caché de navegación recupera el estado del cliente.
Si START termina tras desconectarse su petición HTTP, el router cierra la sesión
recién creada. Estas medidas no garantizan la entrega de STOP ante una caída
abrupta del proceso o de la red; no se ha añadido un TTL de sesión al servidor.

## Fuentes elegibles y límites del dispositivo

| Fuente | V3 | Criterio completo |
|---|---|---|
| MIT-BIH original autorizado, canal MLII, mV, 360 Hz | Perfiles 10/10, 10/5, 7/5 y 5/5 ya autorizados | 10 s de contexto y salto 10 s, con los cuatro bloques |
| Capturas/CSV A0 con tiempos originales y contrato ADC vigente | Ruta experimental anterior, con sus controles de continuidad y preparación | No disponible: falta admisión física y científica para todos los expertos |
| Directo A0 identificado | Misma ruta experimental ADC de V3, cuando sus ventanas son aptas | No disponible por los mismos requisitos físicos pendientes |
| CSV que solo declara MLII/mV | Sus metadatos no acreditan procedencia de la biblioteca | No se autoriza por renombrar unidades o canal |

La [decisión E5-D B](e5d_decision_final.md) oculta la tarjeta operativa del
Criterio en Directo y Capturas/CSV. Su alcance permanece accesible en
**Información técnica**; no se sustituye el bloqueo por N ni por un comité
con menos expertos. La [auditoría de adquisición](e5c_fuentes_admision.md)
conserva el detalle del montaje, los metadatos y las preparaciones de cada red.

Para avanzar hacia ADC compatible, el autor debe aportar:

1. Transferencia medida del circuito completo: referencia efectiva, ganancia,
   offset, rango útil, incertidumbre y trazabilidad de calibración por equipo.
2. Colocación de electrodos, derivación diferencial y polaridad verificadas;
   no asumir equivalencia con MLII por el número de electrodos.
3. Frecuencia observada, tiempos originales, índices y continuidad; conservar
   los huecos, reinicios y descartes de adquisición/transporte.
4. Preparaciones específicas autorizadas y pruebas de paridad para V3, C2,
   FCN y TCN. El z-score por ventana no equivale al normalizador global de FCN
   ni a las amplitudes mV utilizadas por TCN.
5. Comparación con referencia independiente del dispositivo, incluyendo AFIB,
   errores y no disponibilidad, con protocolo y presupuesto propios. Una
   captura sin AFIB conocida no es automáticamente una referencia N validada.

## Referencia y predicción independientes

La referencia proviene de las anotaciones autorizadas de MIT-BIH. Se conserva
fuera de las entradas HTTP de los predictores; no modifica logits, scores,
umbral, votos ni decisión. El motor del Criterio vuelve a comprobar las
amplitudes originales autorizadas, no consulta `.atr` para decidir. La
comparación es una operación de presentación sobre resultados ya recibidos.

Solo una etiqueta N o AFIB inequívoca, con cobertura completa del mismo
intervalo, permite declarar coincidencia o discrepancia. Una mezcla, una
transición, NOD, AFL u otro ritmo no se convierte en N. Si no hay autoridad o
cobertura suficiente se informa la ausencia de referencia comparable.

La fila compacta distingue **Referencia**, **Predicción V3** y, únicamente
cuando procede, **Criterio de expertos**. El emparejamiento no depende de una
hora visual parecida: comprueba fuente/dataset y registro, canal, reloj,
época, principio y final, política/ventana y procedencia. Cada resultado debe
ser coherente con su propia ejecución y sesión; los constructores V3 y Criterio
pueden tener identificadores de ejecución distintos. Para relacionarlos se
exige el mismo `producer_run_ref` acreditado y el mismo soporte exacto. Un
resultado V3 7/5 y un resultado del Criterio 10/10 con distinto soporte no
comparten esa tercera columna. Sus resultados conservan sus propios tiempos.
La consulta de historial no repite inferencias. Mostrar, ocultar o actualizar
la referencia tampoco cambia la predicción original.

Un acuerdo con las anotaciones en un registro de entrenamiento es un ejemplo
de funcionamiento, no una evaluación independiente. Se conservan los errores
reales documentados, incluido el falso negativo histórico de 203:550–560 s.

## Independencia de servicios y coste computacional

No se ha establecido una caché compartida entre V3 y el Criterio. V3 ejecuta
tres checkpoints C1 por soporte. El Criterio ejecuta esos tres miembros, C2,
FCN y TCN: seis forwards por soporte. **Cuando ambos completan el mismo
10/10, el coste es nueve forwards**, salvo cancelación/error antes de completar
alguno. Solo existe una sesión por análisis, no dos sesiones operativas V3.

Aunque los checkpoints C1 y la preparación nominal coincidan, las rutas tienen
sesiones, recibos y controles de STOP independientes. V3 fija cuatro hilos de
cómputo y el Criterio dos. La comprobación histórica de dos soportes por una
ruta original a dos hilos no acredita equivalencia exacta universal ni una
caché entre los dos servicios operativos. No se combinan resultados solo por
compartir registro o por comparar scores redondeados.

Las colas existentes permanecen acotadas:

| Ruta | Límite y comportamiento |
|---|---|
| V3 frontend | Una petición en vuelo y hasta ocho pendientes; timeout de inferencia de 8 s; generación y ventana verificadas |
| Criterio frontend | Una petición en vuelo y una pendiente; omisiones explícitas si se llena la cola |
| Criterio backend | Máximo de dos operaciones entre ejecución y cola; rechazo HTTP 429 al superar el límite |
| Worker del Criterio | Un RPC simultáneo; timeout 60 s; seis miembros obligatorios |

Los límites de cola evitan crecimiento ilimitado, pero no acreditan por sí
solos que toda máquina soporte ambos servicios sin retraso. Los resultados
conservan el soporte y sus tiempos originales; un resultado tardío no describe
por sí mismo el ECG que se está dibujando ahora.

Se han consultado las mediciones **históricas**, sin repetir la campaña:

- `technical/parity-01/receipt.json`: siete ventanas del Criterio; carga medida
  3,1542 s; tiempo total por ventana entre 388,6 y 492,2 ms; cómputo de modelos
  entre 61,6 y 133,5 ms, con dos hilos.
- `technical/runtime-resources-observation.json`: RSS del worker 751.040 KiB
  en aquel instante; es memoria de proceso residente, no asignación por ventana.

Estas cifras no son un benchmark nuevo, no corresponden a V3 y Criterio
simultáneos y no demuestran rendimiento de adquisición física. Las pruebas
actuales con ejecutores simulados acreditan coordinación y límites, no tiempos
de inferencia entrenada ni eficacia del modelo.

## Preservación y naturaleza de las verificaciones

La inspección previa verificó los 31 archivos pendientes y sus copias de
conservación, la rama/HEAD esperados y el staging vacío. Los nueve recibos de
la revisión anterior siguen intactos. Sus 872 pruebas frontend y 598 backend
son resultados históricos de aquel árbol; el cierre de esta entrega enumera
por separado las suites ejecutadas sobre los cambios actuales.

El ledger E5-C se leyó con SQLite en modo de solo lectura: 225 llamadas
reservadas y realizadas, 22 operaciones `COMPLETED`, techo 300. Su SHA-256
antes/después es
`693760f5dda490f2d5ad45644f732cb6fd8d8327ccc01401945e7bc153cb3792`.
El recibo es
`private/e5c-ux-criterio-expertos/automatic-20261110-04/science/preservation-audit-before.json`.

El presupuesto nuevo de verificación con pesos entrenados es **cero**.
No se importaron workers ni checkpoints para las pruebas de precarga del
cliente. Las diez regresiones añadidas para su separación de START forman
parte de los 50 casos de `expertCriterion.test.js`, ejecutados con Node y
respuestas artificiales. No se suman de nuevo al total de la suite que las
incluya.

Las cuatro regresiones diferidas de preparación/inicio comprueban el cambio
A → B, un seek durante START, STOP/reanudación con una operación antigua en
vuelo y la vuelta rápida A → B → A. Pertenecen a los 19 casos del coordinador
automático; no son otra campaña ni cuatro pruebas adicionales a ese total.

La prueba de ciclo de vida en Chrome usa la aplicación real con HTTP artificial
y señal previamente archivada, sin inferencia entrenada. Comprueba 24 casos:
pausa y consultas conservan los resultados; cambiar fuente, registro, canal,
seek o reinicio los invalida; STOP pendiente impide START; una creación tardía
se cancela por su ID exacto; un STOP fallido permite reintentar ese mismo ID.
Sus diez capturas y su recibo están en
`private/e5c-ux-criterio-expertos/automatic-20261110-04/lifecycle-1794316637423/`.
El recibo acredita las fuentes presentes durante aquella ejecución; los
ajustes visuales posteriores se verifican con los recibos finales de interfaz.
Estas comprobaciones de navegador no se suman como casos unitarios Node.

El cierre conserva tres baterías del navegador, **66 comprobaciones y 44
capturas** en total. Son verificaciones de interfaz, separadas de las suites
unitarias y de las cifras científicas históricas:

| Batería bajo `automatic-20261110-04` | Comprobaciones | Capturas | Alcance |
|---|---:|---:|---|
| `visual-1794316811264` | 33 | 28 | Jerarquía, comparación, claro/oscuro, tamaños y zoom |
| `sources-1794316740907` | 9 | 6 | V3 automático en CSV/Directo artificial y suspensión manual |
| `lifecycle-1794316637423` | 24 | 10 | Cancelación, pausas, respuestas tardías e identidad de sesiones |

La evidencia lifecycle se **reutiliza**: su recibo no se altera. La revalidación
derivada `lifecycle-revalidation-final.json` acredita los mismos hashes de
lógica y señala como única diferencia posterior `app.css`, cuya versión final
está en la batería visual citada. No se atribuye aquel CSS nuevo a una ejecución
anterior. El recinto lateral final mide 380 px a 1920×1080 y 360 px a
1366×768. En los estados medidos, el primer tamaño muestra los seis controles
sin desplazamiento; el segundo conserva STOP visible y necesita hasta 93 px
de desplazamiento lateral. El área del ECG es de 1517×740 y 983×428 px,
respectivamente. Estas medidas no prometen que cualquier contenido quepa
siempre sin scroll; al aumentar zoom se conserva el acceso por desplazamiento.

**Todas las respuestas V3, del Criterio y de referencia anotada empleadas en
estas tres baterías son SIMULADAS.** Se usa ECG archivado y una plantilla
numérica histórica para ejercitar la aplicación. La reasignación de identidades
e intervalos de esa plantilla no es una nueva predicción real ni prueba un
acierto clínico o científico sobre el soporte representado. Tampoco se ensaya
adquisición física ni MQTT con un dispositivo.

El ledger científico es optativo mediante las dos variables de verificación
`E5C_VERIFICATION_LEDGER` y `E5C_VERIFICATION_PROTOCOL`. La aplicación ordinaria
conserva sus propios recibos de sesión; no se reescribe la campaña anterior
para atribuirle esas ejecuciones ni se reinicia su presupuesto. No deben
heredarse accidentalmente variables de una campaña al servir la aplicación.

## Figuras reproducibles

Las tres figuras de arquitectura se generan como SVG vectoriales, con título
y descripción accesibles, sin muestras ECG ni modelos:

- [Estados del análisis automático](../../artifacts/tfg/e5c_monitorizacion_automatica_2026-11-10/figuras/01_estados_analisis_automatico.svg).
- [Flujo señal → ventana → modelos](../../artifacts/tfg/e5c_monitorizacion_automatica_2026-11-10/figuras/02_flujo_senal_ventana_modelos.svg).
- [Independencia de anotación y predicción](../../artifacts/tfg/e5c_monitorizacion_automatica_2026-11-10/figuras/03_independencia_referencia_prediccion.svg).

Son artefactos locales para la memoria; no son dependencias de la aplicación.
El generador queda en
`private/e5c-ux-criterio-expertos/automatic-20261110-04/generate_academic_figures.py`,
y el recibo de hashes en la carpeta `figuras`. La revisión visual usa Chrome
headless aislado y no acredita adquisición física ni validación clínica.
Las capturas de panel y la coincidencia/discrepancia se entregan con el cierre
visual, identificando expresamente resultados archivados frente a fixtures.
