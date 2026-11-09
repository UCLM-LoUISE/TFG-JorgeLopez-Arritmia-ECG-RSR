# E4-B: cadencia opcional de V3 con contexto de diez segundos

Base: `21c46581f2e8012d1d04d06b0a103e467619c95e`, integración de la biblioteca
de tres vistas mediante PR #165. Rama `feat/cadencia-v3-5-10s-e4b`.
La actualización remota no estuvo disponible por autenticación HTTPS; esta es
la base local acreditada, con E1–E3 y E4-A/A2 integrados.

## Contrato y alcance

`shared/v3TemporalPolicies.json` define el contexto, el salto, la revisión y la
regla de origen. La opción inicial es **Cada 10 s · referencia**. La opción
**Cada 5 s · experimental** conserva diez segundos de ECG por decisión y
solapa cinco segundos con la ventana anterior. No cambia los tres checkpoints,
su media de scores, el umbral ni la preparación numérica original.

La política temporal tiene identidad propia, separada de la política binaria
N/AFIB. Las nuevas sesiones vinculan `temporal_policy_ref` y `grid_origin_tick`
en su alcance. El servidor confirma ambos campos y calcula el presupuesto de
intervalos completos; el cliente no puede concederse una política distinta.
La ausencia de ambos campos conserva la interpretación histórica de 10/10.
Campos parciales, contradictorios o no admitidos se rechazan.

Para un alcance semiabierto `[a,b)`, origen `o`, contexto `c=10·fs` y salto
`s`, el primer inicio es `o + ceil((a-o)/s)·s`. El número de operaciones es
`max(0, floor((b-c-primer_inicio)/s)+1)`. No se cuentan colas incompletas como
decisiones. MIT-BIH conserva origen cero; ADC conserva su reloj original, sin
atribuirle una adquisición a 360 Hz. La rejilla derivada de preparación es otra
representación, no el reloj de adquisición.

Los módulos Python históricos verificados por el paquete V3 permanecen
intactos. La extensión productiva comprueba por hash sus propios módulos y el
contrato compartido antes de aceptar trabajo. No importa los ejecutores E4 ni
reescribe manifiestos, certificados, pesos o diarios históricos.

## Uso y temporalidad

En **Configurar análisis → Frecuencia de análisis**, elige la cadencia antes
de iniciar una sesión. Cambiarla no inicia reproducción ni clasificación. Si
hay una sesión activa o una parada remota pendiente, confirma primero la parada
y crea una sesión nueva. La información del panel y del historial corresponde
a la política aceptada por el servidor.

Para MIT-BIH con alcance desde cero, 10/5 analiza `[0,10)`, `[5,15)`,
`[10,20)`, etc. Un recorte que empiece fuera de la rejilla espera al primer
intervalo alineado que quepa entero: no se promete una salida exactamente diez
segundos después de abrir cualquier recorte. Las velocidades de Replay afectan
al tiempo de reproducción, no a los soportes originales de las decisiones.

El búfer conserva las muestras necesarias para el solapamiento y el antecedente
ADC real. El sucesor puede acreditar el cierre temporal; su amplitud no se usa
para preparar la ventana anterior. No se rellenan huecos, extrapolan amplitudes
ni aprovechan páginas futuras para adelantar una decisión.

Los resaltados representan soportes de ventanas analizadas, no límites exactos
de episodios. Dos ventanas AFIB solapadas no son dos episodios. Su relleno no
debe oscurecerse por acumulación. Una salida N posterior no elimina una ventana
AFIB histórica; cada intervalo y su política siguen disponibles para inspección.
El comienzo del soporte y el instante en que el resultado estuvo disponible son
datos distintos. Las anotaciones nunca entran en el tensor ni deciden su color.

## Verificación finita y evidencias

El protocolo local de integración es
`private/e4b-cadencia-5-10/protocol-final.json`. La enmienda y el freeze archivados
lo identifican como previo a las operaciones registradas; los límites de esa
trazabilidad se explican más abajo. Se conserva también la primera propuesta.
El adaptador productivo ADC usa
el primer tick original recuperado como origen, mientras el adaptador técnico
histórico E4 había usado cero. Se verifica el reloj de la aplicación, sin
inventar un ancla cero ni elegir el tramo por sus predicciones.
Los recortes E2 son 100 MLII
`[10,50)`, 210 MLII `[1120,1160)` y 201 MLII `[450,550)` segundos,
conservando la referencia NOD. Se prevén 51 operaciones entre ambas cadencias.
La captura ADC archivada usada en E3/E4 aporta sus primeros treinta segundos,
`[402.058,432.058)` s del dispositivo, con origen original recuperado 402058 ms:
tres ventanas a 10/10 y cinco a 10/5 por recorrido.
Replay y Directo reproducido localmente suman otras 16 operaciones previstas.

El plan suma **67 ensembles / 201 miembros**, con techo **100 / 300** que incluye
fallos y repeticiones técnicas. La reserva solo cubre incidencias técnicas
documentadas; no permite repetir por desacuerdo con la clase. No se abre test
reservado, no se adquieren nuevas señales humanas ni se conecta MQTT físico.

La paridad exige SHA-256 de tensor idéntico en soportes comunes, clase idéntica
y scores con `atol=1e-7`, `rtol=1e-6`, fijados antes de la ejecución. Preparación,
inferencia, comunicación y DOM se miden por separado donde hay instrumentación,
sin restar relojes de máquinas o procesos distintos. La duración del soporte
tampoco se presenta como latencia clínica.

Las evidencias técnicas nuevas se conservan en `private/e4b-cadencia-5-10/` y
las capturas en `artifacts/tfg/cadencia_5_10_e4b/`, fuera de Git. La entrega
debe acompañarse de resultados de ejecución, contabilidad y limitaciones por
fuente; el protocolo por sí solo no acredita haber ejecutado los recorridos.

## Interpretación

E4-A/A2 conserva sus conclusiones: 10/5 tiene ventajas y contrapartidas, sin
superioridad demostrada. La sensibilidad de ventanas AFIB puras bajó del 91,85 %
al 90,11 %, mientras aumentaron las rachas falsas sobre N. Estas comprobaciones
de integración sobre entrenamiento no son otra evaluación de generalización.
ADC carece de referencia independiente y no permite medir acierto clínico.

## Resultado de esta integración

Comprobación histórica de integración del 05/11/2026: **67 operaciones reales, 201 forwards de
miembros, cero fallos, descartes o repeticiones**. No se consumió la reserva
técnica de 33 operaciones. Las diez sesiones creadas para la comprobación están
`STOPPED`, con sus archivos STOP y diarios conservados; cada operación y cada
miembro constan como `COMPLETED`. Se auditó SQLite en lectura después de terminar
las operaciones, sin consultar sus transacciones mientras se ejecutaban.

| Recorrido | 10/10 | 10/5 | Alcance de la prueba real |
|---|---:|---:|---|
| MIT-BIH 100, MLII, caso A | 4 | 7 | Aplicación completa en Chrome, API y tres miembros originales |
| MIT-BIH 210, MLII, caso B | 4 | 7 | Aplicación completa en Chrome, API y tres miembros originales |
| MIT-BIH 201, MLII, caso C | 10 | 19 | Aplicación completa en Chrome, API y tres miembros originales |
| Replay ADC archivado | 3 | 5 | Parser, ingestión, consumidor, cliente, API y trabajador productivos |
| Directo ADC archivado | 3 | 5 | Mensajes originales, ingestión, consumidor, cliente, API y trabajador productivos |

Los recorridos ADC se dirigieron desde módulos, sin una nueva adquisición ni
transporte MQTT. No se midieron su DOM ni una sesión física. Tampoco se presenta
el ensayo modular de Directo como una prueba real de transporte WebSocket con
el dispositivo. Esa parte de campo permanece sin ensayar. Las etiquetas ADC
obtenidas son salidas del modelo, no referencias verdaderas.

En particular, la prueba modular ADC no llegó al EOF del archivo por los hooks
y `App`, con la última respuesta todavía pendiente. Su alcance de sesión
`[402058,432058)` tampoco es el límite que calcula el cargador del CSV completo:
este contiene 5.544 muestras, termina en 432062 y delimita su alcance en
432063 ms. Se conserva esa diferencia; no se amplía ni rellena el archivo para
hacer que una cola parcial quepa en el alcance.

Las **24 ventanas comunes** (18 MIT-BIH y seis ADC) tienen SHA de tensor,
scores y clase idénticos en esta ejecución; se habían fijado tolerancias de
scores antes de ejecutarla, sin necesitarlas para absorber discrepancias.
Las referencias NOD de 201 se conservaron como nodal o transición de referencia;
no se incorporaron a N por conveniencia. No se deduce una nueva exactitud de
estos casos de entrenamiento.

La aplicación real completó seis recorridos MIT-BIH a 2×, sin perder la última
ventana en EOF y con la frecuencia elegida acreditada por el servidor. El
máximo observado de operaciones simultáneas en el servicio fue uno y no hubo
cola pendiente al terminar. En ADC se drenó cada resultado antes de aportar el
siguiente soporte al cliente; esto acredita integración, no una prueba de
estrés de ráfagas del dispositivo. Los límites de cola y timeout no se ampliaron.

En el navegador, la espera inicial a 2× fue aproximadamente 5,43–5,47 segundos
de pared para reunir diez segundos de señal. Se conservaron 51 mediciones de
comunicación/actualización DOM en el reloj del navegador y las duraciones de
preparación/inferencia del trabajador en su propio reloj. No se suman tiempos
entre procesos como si sus orígenes estuvieran sincronizados.

El cierre original registró **634 casos frontend**, **331 backend** y **95 Python**
dentro de las suites afectadas. Son resultados históricos; no significan que
esta corrección de EOF haya repetido 1.060 pruebas. Sus subconjuntos nuevos
están incluidos en esas cifras.
Tras la corrección final del selector para V1/V5 se repitieron las pruebas de
presentación y biblioteca afectadas, lint y build; el resto de casos se
reutiliza con sus mismos archivos y hashes. Los dobles de las pruebas automáticas
se contabilizan aparte de las 67 operaciones con los pesos originales.

Las ocho combinaciones visuales usan la aplicación y API reales, sin respuestas
de modelo fabricadas: claro/oscuro, 1366×768 y 1920×1080 con viewport CSS
emulado al 100 %, y zoom nativo de Chrome al 200 % en ventana normal (683×312 y
960×468 CSS efectivos). No es un ensayo de pantalla completa. Se verificaron
teclado, foco, Escape, opción inicial 10 s, selección sin inferencia, bloqueo
durante sesión y explicación de incompatibilidad para el canal V5. La revisión
visual añadió cero operaciones al modelo.

Antes de ADC se corrigió únicamente la presentación de incompatibilidad del
selector. Se conservan los dos freezes de implementación: el primero acredita
MIT-BIH y el segundo solo cambia App y el panel. No se repitió ninguna inferencia
ni se modificaron tensores, preparación, generadores o trabajador. Las incidencias
de los arneses y sus límites de instrumentación se conservan en
`private/e4b-cadencia-5-10/instrumentation-notes.json`; los controles de sesión
se acreditan con trazas del navegador/cliente y con sus diez diarios.

Para revisar la evidencia: `mitbih-browser.json`, `mitbih-timing.json`,
`adc-real-results.json`, `adc-parity.json`, `session-audit.json`,
`visual-browser.json` y `post-visual-status.json` en el directorio privado nuevo.
Las capturas se indexan en `artifacts/tfg/cadencia_5_10_e4b/README.md`.

## Fe de erratas: identidad del protocolo y límites de la evidencia

Los SHA-256 de los bytes conservados corresponden a dos archivos diferentes:

| Archivo privado | SHA-256 |
|---|---|
| `protocol.json`, propuesta ADC con origen cero | `6a3d227fac826aaa7b9b8d9645613535d901918e69d30614947e34ff11063eb9` |
| `protocol-final.json`, soporte ADC con origen original 402058 | `4427631df53ad4ba917a36288cb06966801aef1d13ab94faf400da722ddb746d` |

El servidor privado conservado carga `protocol-final.json` para controlar
soportes y presupuesto. Su endpoint auxiliar `/test/status` calcula el hash de
`protocol.json`: ese error explica que el campo `server_status.protocol_sha256`
del recibo MIT-BIH y los estados anterior/posterior del recibo ADC muestren la
propuesta, mientras la cabecera MIT-BIH y ambos freezes identifican el protocolo
final. No se sobrescriben esos recibos para ocultar la discrepancia.

Seis ventanas ADC aceptadas empiezan antes de 410000 ms, fuera del soporte de
la propuesta. Esto corrobora la aplicación del soporte final. Las trazas CDP
también acreditan, en el mismo reloj, preparación del modelo → inicio de sesión
→ primera ventana. Las fechas internas de enmienda, freeze y primera reserva
son coherentes con ese orden, pero no hay un recibo inmutable del arranque que
acredite todos los bytes del servidor privado ni una aprobación con sello de
tiempo independiente. No se deduce ese extremo del `mtime` o del resumen.

El segundo freeze conserva `real_operations_before_freeze: 0` del primero; su
contador efectivo al enmendar la interfaz es
`technical_amendment.previous_real_operations: 51`, con 153 miembros. No se
reinició la contabilidad. La inspección detallada, SHA y límites están en
`private/e4b-cadencia-5-10/eof-correction/protocol-traceability.md` y su JSON.
La revisión de trazabilidad no ejecuta modelos ni consume el margen histórico.

Para revisar los módulos originales hay que conservar sus rutas:
`frontend/src/lib/v3TemporalPolicy.js` es ESM;
`backend/src/research/v3TemporalPolicy.js` es CommonJS. El contrato original es
`shared/v3TemporalPolicies.json`, SHA-256
`57b02ac4b1a5b4655c22590fb5899f06f224c27433a5fd0eec36c947253f5aac`.
Las copias de revisión mantienen la estructura de directorios y sus hashes.

## Corrección del cierre de Replay ADC

Se reprodujo el defecto antes de modificar producción, con el CSV archivado,
el parser, ingestión, consumidor, cliente y helper temporal originales, y HTTP
simulado: la regresión falló a 10/10 y 10/5 porque EOF incrementaba la generación
activa de 2 a 3. La misma regresión de 10/10 falla sobre una exportación completa
de los módulos de la base `21c46581f2e8012d1d04d06b0a103e467619c95e`.
Por tanto, el defecto ya existía en la base anterior a E4-B.

El consumidor emite una cola no lista cuya duración nominal sigue siendo diez
segundos. A 10/10 es `[432058,442058)` y a 10/5 `[427058,437058)` ms; ambas
rebasan el final real de la fuente. El cliente comprobaba su encaje como una
ventana clasificable antes de comprobar su indisponibilidad. Interpretaba ese
EOF como un cambio de fuente/reloj, cancelaba la respuesta activa y vaciaba
ventanas completas en cola. Esto también podía ocurrir cuando la última ventana
completa y la cola se emitían en el mismo frame de la interfaz.

La corrección identifica por separado una cola final incompleta emitida por el
lector al alcanzar el final de esa misma fuente. Exige identidad de fuente,
época, ejecución, reloj, canal, política, rejilla y frontera real coherentes con
el alcance; no flexibiliza el alcance de ninguna petición clasificable. Guarda
esa indisponibilidad como `eofTail`, separada de las predicciones: no entra al
modelo, no reserva operaciones, no sustituye el último resultado válido y no
cancela el trabajo completo pendiente. El cierre normal espera a drenar ese
trabajo; STOP, cambio de contexto y cierre de vista conservan su invalidación.

Los recibos de reproducción previa se conservan en
`private/e4b-cadencia-5-10/eof-correction/regression-before.json` y
`base-head-regression.json`, con sus logs. No contienen una ejecución de redes.
Las verificaciones posteriores de esta corrección deben contabilizarse de forma
separada de las 67 operaciones históricas.

La comprobación adicional en Chrome carga el CSV archivado de 5.544 muestras
mediante el selector de archivos de la aplicación completa: parser, hooks,
`App`, consumidor, cliente, historial y EOF son los del repositorio. Todas las
respuestas HTTP de inferencia se simulan explícitamente; no se carga un
trabajador ni se ejecutan redes. A 10/10 se conservan tres resultados y a 10/5
cinco, sin enviar la cola. En ambos recorridos la penúltima petición queda
retenida mientras la última ventana completa permanece en FIFO al alcanzar
EOF, porque esa ventana y la cola pueden emitirse en el mismo frame. EOF no
aborta esa petición ni adelanta STOP. Al liberarla, se procesa la última ventana
`[422058,432058)` una sola vez, el historial actual permanece visible y se
confirma una única parada `source_finished`. Son ocho respuestas simuladas en
dos recorridos, **cero operaciones nuevas del modelo**. El recibo es
`eof-correction/browser-eof.json`; las cuatro capturas de antes y después están
en `artifacts/tfg/cadencia_5_10_e4b/eof-correction/`.

La suite frontend final ejecutada archivo a archivo contiene **680 casos en 34
archivos**, todos correctos: incluye las **46 regresiones nuevas** de EOF, que
no se suman otra vez al total. Esas 46 también pasan al sustituir la entrada
fabricada pública por el CSV original local; se trata de una segunda ejecución
de los mismos casos, no de otros 46 casos distintos. Se cubren respuesta final
retenida o ya recibida, FIFO pendiente, START remoto pendiente, frontera exacta
o fuera de rejilla, archivo corto, colas con incidencias, rechazo de identidades
incoherentes y respuestas tardías tras invalidación. Los tres recortes E2 y la
opción inicial 10/10 tienen regresiones.

También se repitieron **331 casos backend** y **95 Python** de las suites
afectadas, sin cambiar sus fuentes ni ejecutar pesos entrenados. Son **1.106
casos distintos** en esta comprobación, contando las regresiones nuevas una sola
vez. Los logs, manifiestos de archivos y dependencias están en
`private/e4b-cadencia-5-10/eof-correction/`. No se reutiliza el total histórico
1.060 como si fuera una ejecución nueva. Los recorridos del navegador con
transporte simulado se describen aparte de este recuento y de las operaciones
históricas con pesos.
El comando oficial `npm --prefix frontend test`, lint, build y `git diff --check`
también terminan correctamente. Los hashes de fuentes y dependencias se
conservan con los recibos de estas ejecuciones nuevas.

Directo añade cuatro recorridos de la aplicación completa con **WebSocket
local real y mensajes `ecg_batch` archivados**, enviados de forma acelerada;
la inferencia HTTP sigue siendo simulada. Se comprueban recepción por el hook,
ingestión, ventanas de ambas cadencias, resultados e historial. En los
recorridos sin STOP pendiente se conservan tres ventanas a 10/10 y cuatro a
10/5. La selección de 5 s se realiza después del primer paquete: el primer
soporte elegible de esa sesión empieza en 407058, manteniendo el origen
402058. No se recupera retrospectivamente una ventana anterior al alcance de
la sesión para forzar cinco resultados.

En los otros dos recorridos se pulsa STOP mientras la última respuesta está
retenida: quedan dos resultados aceptados a 10/10 y tres a 10/5. La petición
pendiente se cancela y su respuesta tardía no reaparece en el historial. El
recibo está en `eof-correction/browser-live.json`. Este ensayo acredita el
transporte WebSocket local de Directo y sus cancelaciones, **no MQTT físico,
latencia del dispositivo ni rendimiento clínico**. No hay personas conectadas
ni nuevos forwards entrenados. La reproducción acelerada no es una medida de
latencia de adquisición.
