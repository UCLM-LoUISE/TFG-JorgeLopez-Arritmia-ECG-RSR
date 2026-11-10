# E5-B · contrato del visor archivado

Esta ruta inspecciona resultados experimentales guardados. No ejecuta modelos,
no adquiere ECG y no cambia la fuente, la sesión, el perfil ni la reproducción
operativos. La referencia anotada se presenta separada del cálculo de la decisión.

## Activación local

El backend lee `ECG_E5B_ARCHIVE_INDEX`, una ruta absoluta o relativa a la raíz
del repositorio que debe permanecer dentro de `private/e5b-comite-expertos/`.
No se admiten enlaces simbólicos, rutas fuera de esa carpeta ni rutas elegidas
por parámetros HTTP. Sin índice local verificado, muestra indisponibilidad;
no utiliza un simulador de sustitución. V3 conserva sus rutas operativas.

En la aplicación: **Análisis de ritmo → Comité de expertos · archivo**.
Seleccionar conjunto, ponderación y repetición, después un soporte del historial.
Se pueden filtrar registro, modelo, resultado respecto a la referencia y rango
temporal. La consulta muestra aciertos y errores; no escoge únicamente aciertos.
Con poco alto o zoom, el cuerpo del diálogo se desplaza. Las tablas tienen su
propio desplazamiento horizontal y los bloques de familia permiten abrir hojas.

## Transporte de solo lectura

Prefijo: `/api/research/committee-archive`.

| GET | Contenido |
| --- | --- |
| `/catalog` | Archivo y configuraciones; no entrega rutas privadas de los datos |
| `/decisions?configuration=…` | Lista paginada de 20 resúmenes |
| `/decisions/:configuration/:id` | Desglose íntegro de una decisión del archivo |

Filtros de lista: `record`, `expert`, `outcome` (`TP`, `TN`, `FP`, `FN`,
`unavailable`), `start`/`end` en segundos y `offset`. El rango selecciona soportes
que intersectan el intervalo; no recorta señales ni cambia la duración analizada.
Las respuestas llevan `Cache-Control: no-store`. Una cancelación aborta la petición
y una respuesta tardía no puede restaurar una selección oculta o cerrada.

## Índice y manifiesto

`index.json` utiliza `schema: e5b-archive-index/1.0` y contiene:

- `archive_id`, `title`, `manifest_sha256` y `provenance`.
- `configurations`: `id`, `label`, `level`, `weighting`, `fold`, `count`,
  `decisions_file` y `decisions_sha256`.
- Niveles: `A`, `B`, `C_flat`, `C_hier`.
- Métodos: `uniform`, `macro_f1`, `joint`.
- Repeticiones principales: `P_to_Q`, `Q_to_P`.

Cada fichero de configuración usa `schema: e5b-archive-decisions/1.0`,
`configuration_id` y `decisions`. Su SHA-256 corresponde a los bytes completos,
no a una reserialización JSON. El backend revalida el índice y el hash del fichero
seleccionado en cada consulta; conserva como máximo una configuración decodificada.

El cierre añade un anclaje local versionado en `committeeArchiveAnchor.js`: hashes
del índice, manifiesto, cohorte, recibos, calibradores, evaluaciones, diario,
candidatos, resumen y auditoría. No admite sustituirlo mediante HTTP o variables
de entorno. Cambiar conjuntamente los JSON y sus hashes internos no basta para
superar ese anclaje. Su procedencia se contrastó con el ZIP original preservado,
el recibo de congelación y los blobs históricos del protocolo/código científico.
El manifiesto no estaba versionado: la confianza inicial depende de esas copias
locales y del código que contiene el anclaje. **No es una firma, autenticación
de terceros ni protección frente a quien pueda alterar también ese código.**

Se distinguen el hash canónico Python del manifiesto/cohorte y el hash de sus
bytes en disco. Para calibradores, se conserva la representación numérica Python
original al comprobar el hash; una reserialización JavaScript de `1.0` cambiaría
el resultado. La comprobación independiente Python reconstruye además los hashes
canónicos, los scores, los pesos y las métricas de todas las decisiones.

## Lectura y concurrencia

Un único worker, creado al abrir el archivo, realiza lectura, SHA-256, análisis
JSON y validación fuera del hilo HTTP/WebSocket del ECG. La cola admite como
máximo ocho solicitudes en total; rechaza el exceso con indisponibilidad y
limita cada operación a 60 segundos. El worker tiene un límite de 384 MiB para
su generación antigua de V8, que **no es un límite de RSS del proceso completo**.
Se cierra al apagar el backend; un error de worker rechaza sus peticiones.

La primera consulta comprueba la cadena congelada. Las siguientes comprueban
identidad de los recibos (dispositivo, inode, tamaño, mtime y ctime) antes de
reutilizar su verificación; si cambia, se vuelve a leer y contrastar el hash.
El índice y el archivo de decisiones solicitado se leen y verifican siempre;
una coincidencia permite reutilizar el JSON de esa única configuración.
Cualquier fallo invalida las cachés. No se decodifican las 24 configuraciones
a la vez ni se precargan modelos.

Las rutas se limitan a la carpeta privada autorizada. Se rechazan componentes
simbólicos y se abre el descriptor con `O_NOFOLLOW`; se cotejan identidad y
metadatos antes/después de leer y también los componentes de la ruta. Las pruebas
incluyen sustituciones durante la lectura. Es una defensa ante cambios de archivo,
no una garantía frente a un adversario con control del sistema operativo.

## Decisión versionada

El esquema del contenedor versiona todas sus decisiones. Cada una incluye:

| Campo | Contrato |
| --- | --- |
| `id`, `configuration_id` | Identidad única dentro de la configuración |
| `identity` | Dataset `mitbih`, versión, participante/registro, split, MLII/mV, source_ref, reloj, epoch, ejecución, sesión y ventana |
| `start_tick`, `end_tick`, `sample_rate` dentro de `identity` | Soporte original semiabierto; 360 Hz, 3.600 ticks |
| `duration_seconds`, `stride_seconds` dentro de `identity` | 10/10 para esta primera campaña archivada |
| `reference.label` | N/AFIB anotada; separada de los scores |
| `result` | `status`, `decision`, `score`, `threshold`, `operator`, `missing` |
| `weighting` | Método, explicación verificable, vector y participantes de ajuste; puede incluir métrica y evidencia de selección |
| `experts` | Bloques o checkpoints que realmente participaron |
| `agreement` | Votos N/AFIB/no disponibles y masas de pesos; calculado y conservado por el productor |
| `leaf_agreement` | Votos de hojas, cuando la estructura tiene familias |
| `explanation` | `signal_attribution: not_calculated`, `expert_review: pending` |
| `timings`, `provenance` | Tiempos medidos y recibos de la generación archivada, sin fingir adquisición física |

Cada experto conserva `id`, nombre, familia, estado, preparación, hashes de
checkpoints, score nativo y su tipo, calibrador, score transformado, voto, pesos
nominal/efectivo y contribución. Un bloque V3 atómico tiene tres
`checkpoint_sha256s`; no se añaden sus C1 como otros tres votos.

Una familia jerárquica tiene `leaves` y ninguna sigmoide adicional. Su score es
la media interna fija de los miembros ya calibrados. En las hojas,
`nominal_weight` es el peso interno y `effective_weight` el peso final en el
comité; `contribution = effective_weight × transformed_score`. En el nivel
superior, los pesos nominales/efectivos suman uno. Una hoja de peso cero mantiene
su voto descriptivo y se identifica como tal; ese voto no añade score a la suma.

Las hojas guardan el identificador/hash del calibrador y los participantes de
ajuste. El panel técnico conserva todos los parámetros y cifras sin redondear;
la tabla redondea únicamente para lectura y utiliza notación científica para
valores no nulos menores de 0,0001, evitando mostrarlos como peso cero. Una pendiente negativa se señala
como inversión de orientación y no se oculta.

El resumen distingue predicciones disponibles, modelos con peso positivo, votos
descriptivos sin ponderar, masa ponderada por voto y decisión del ensemble.
En C jerárquico separa bloques/familias de hojas individuales. En
`Q_to_P/C_flat/joint` solo C2/44 tiene peso positivo; en
`Q_to_P/C_hier/joint` solo lo tiene el bloque C2. Se conservan las opiniones
de peso cero sin atribuirles influencia en la suma ni inutilidad científica.

## Verificaciones y límites

El backend rechaza soportes ajenos a los ocho registros de validación autorizados,
canal/unidad/duración/cadencia incompatibles, checkpoints contados dos veces,
scores/pesos no finitos, incoherencias de suma, decisión, votos y masas de pesos.
La tolerancia de reconstrucción aritmética es `1e-10`; AFIB exige `score > 0.5`
y el empate es N. La referencia solo interviene en el etiquetado descriptivo
TP/TN/FP/FN, nunca en la suma ni en la decisión.

La pertenencia de participantes se verifica como conjuntos exactos, sin
duplicados, ausencias ni extras, con independencia del orden:

| Repetición | Ajuste de pesos y de cada calibrador | Evaluación |
| --- | --- | --- |
| P_to_Q | 108, 118, 209, 203 | 116, 212, 233, 217 |
| Q_to_P | 116, 212, 233, 217 | 108, 118, 209, 203 |

También se verifican las hojas jerárquicas, identificadores de calibradores,
configuración, población y soportes exactos frente a los recibos congelados.
No basta con que el participante evaluado esté ausente del ajuste.

Faltar un experto requerido hace indisponible el conjunto. No se redistribuyen
pesos ni se anuncia unanimidad con miembros ausentes. Una mayoría de votos puede
diferir de la decisión ponderada; se muestran ambas y se advierte la discrepancia.

El visor no ejecuta la preparación o calibración ni valida eficacia clínica:
comprueba la coherencia del resultado archivado producido por la campaña y su
auditor independiente. No ofrece un comité operativo para Directo/Replay.
Tampoco muestra una señal de otro registro para acompañar la decisión: el soporte
se identifica textualmente y la señal operativa permanece independiente.

E6 sigue pendiente: no hay atribución a la señal ni aprobación de Carlos. Las
pruebas artificiales de interfaz y contrato no se contabilizan como inferencias
de modelos entrenados ni como adquisición física.

La [auditoría de cierre](../ml/e5b_cierre_integridad.md) recoge la comprobación
completa del archivo, las mediciones antes/después, los casos visuales y los
límites de estas verificaciones. Las pruebas de integración conservan sesión,
fuente, historial y petición pendiente al abrir/cerrar. Escape devuelve el foco;
STOP vuelve a estar accesible al cerrar el diálogo modal, no detrás de él.
