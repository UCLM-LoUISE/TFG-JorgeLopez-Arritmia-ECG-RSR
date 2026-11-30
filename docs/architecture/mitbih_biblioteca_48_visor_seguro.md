# Biblioteca MIT-BIH de 48 registros — visor autorizado

> **Continuidad documental — 29/10/2026.** Este informe describe la primera entrega, cuyo bloqueo de lectura fue sustituido posteriormente por la política local `mitbih_local_development_view/1.0.0`. El [informe posterior, §§2–5 y 11](mitbih_demostracion_fcn_local.md), acredita acceso local a los **36 registros de desarrollo** sin renovar un permiso diario, conservando **ocho test y cuatro excluidos bloqueados**. Esa evolución se incluye en el merge local de #143/PR #154 (`1b766aa01758b7a3685e2f912016f37d31e6d076`). El cuerpo inferior permanece como antecedente: no debe interpretarse que todas las señales siguen bloqueadas. La nueva inferencia FCN se mantiene diferida y desactivada sin GO; no se repite C142 ni se reutilizan sus ocho operaciones. [Estado de plataforma](estado_plataforma_ecg_2026-10-29.md). Sin cambios de permisos, nuevas lecturas o pruebas en esta actualización.

Fecha de entrega: **28/10/2026**. Dictamen: **ENGINEERING_READY_FOR_AUTHOR_REVIEW**;
lectura real **BLOCKED_PENDING_READ_GO**, inferencia real **NOT_PERFORMED**.

La aplicación habitual incorpora un catálogo auténtico de los 48 registros,
búsqueda por ID y canales, y un lector paginado con navegación por el reloj
original. Se conserva la jerarquía compacta de #143: trazado principal y tarjetas
separadas de FC y ritmo. No se ha creado otra aplicación ni renovado permisos.

Hoy pueden consultarse los 48 metadatos y usarse los ejemplos artificiales
identificados. Las señales y anotaciones originales siguen bloqueadas: el
permiso histórico de #142 está caducado y no existe el nuevo permiso de
biblioteca. En modo aislado también se deniegan, incluso si existiera un permiso.
La lectura preparada está probada con fixtures, no con amplitudes clínicas.

El split vigente contiene **28 train, 8 validation, 8 test y 4 excluidos**.
Los 12 fuera de desarrollo permanecen protegidos; no se presentan falsamente
como doce registros de test. 201 y 202 comparten grupo, pero conservan dos
registros, relojes y sesiones independientes. La biblioteca no amplía el split.

La referencia original de ritmo y la salida del modelo se representan por
separado. Una referencia AFIB no es una predicción. La biblioteca no llama a FCN;
indica «Sin predicción disponible». Se conserva la evidencia histórica C142:
4/4 equivalencias, 8/8 operaciones consumidas, cuatro salidas N y el falso
negativo AFIB→N en 203/10–20 s. No se ha repetido esa campaña.

Las pruebas CPU, Chrome, lint y build pasan bajo límites de memoria. No se ha
validado eficacia clínica, navegación real autorizada, uso prolongado ni zoom
nativo al 200 %. #143 conserva su propia revisión/aceptación pendiente; esta
biblioteca es una ampliación separable, sin asignación automática a Sprint 11.

## 1. Auditoría previa, 28/10/2026

Base local limpia `ba761608dee6442ecf685b91e1cc82057ebf7f5f`, rama
`feat/issue-143-filtro-visual-fc-perfiles`. #143 ya está versionada por el autor;
no se restaura ni recupera ninguna entrega descartada. Sin consulta remota.

| Capacidad | Existe | Bloqueo comprobado | Fuente | Continuación |
|---|---|---|---|---|
| Ejemplos | Sí, seis entradas artificiales | Ninguno en modo aislado | `researchService.js`, `web_replay_bridge.py` | Conservar |
| Catálogo real #142 | Solo permiso 100/train y 203/validation | Aislado: `ISOLATED_FIXTURE_ONLY`; normal: `DEVELOPMENT_REPLAY_AUTHORIZATION_EXPIRED` | Lectura local de `readReplayAuthority` | Biblioteca independiente |
| Alcance #142 | `[0,7200)` + sucesor 7200 | Contrato fijo; vencido 27/10 | `replayAuthorization.js`, `development()` | No renovar ni modificar |
| Materializado #125 | 36 arrays MLII completos e intervalos compartidos | Constructor verifica pertenencia; `read_chunk` lee/verifica array entero | `mitbih_replay.py` | Reutilizar semántica de continuidad y contrastar lector por rango con fixtures |
| Catálogo 48 | No en la web inicial | No exige lectura de señal | RECORDS, cabeceras técnicas y manifiesto #86 | Índice técnico sin comentarios personales |
| Inferencia | Separada de lectura | C142 agotada 8/8; sin GO nuevo | #142 §§22–23 | Intacta y sin ejecución |

**Discrepancia del encargo:** el split firmado tiene 28 train, 8 validation,
8 test y 4 excluidos (`102,104,107,232`). No tiene 12 registros asignados a test.
Se conservan los 12 fuera de desarrollo bloqueados, con categorías distintas.
STOP científico sobre cualquier ampliación que presuponga otro split; la
ingeniería con fixtures continúa sin modificar la asignación.

Corpus existente: `ml/data/raw/mitbih_original/1.0.0`. ZIP local
`/home/jorgegmen/Escritorio/mitbih_original.zip`: 74.991.490 bytes, 711 entradas,
109.337.739 bytes declarados descomprimidos; SHA-256
`ceff5956809a7990f952a0d5482221fd71ca13d41ceca544f5e364b16ca12177`.
Coincide con el ZIP comunicado. No se extrae ni se repite CRC de sus contenidos.
Se han contrastado RECORDS, SHA256SUMS y 48 cabeceras por hash; únicamente sus
tres líneas técnicas forman el catálogo. Cero `.dat`/`.atr` abiertos en esta
auditoría, incluidos los de desarrollo. Presencia de archivos comprobada por
metadatos del sistema de archivos; no equivale a validar sus amplitudes.

Memoria disponible inicial 6.256 MiB, RAM 15.322 MiB, swap cero, disco libre
18 GiB. Pruebas secuenciales bajo cgroup de 2 GiB; metas a verificar: catálogo
<1 s, página/seek artificial <5 s, respuesta <2 MiB, lector único, caché de
dos páginas como máximo y 7.200 muestras visibles por respuesta.

D02 permanece `PENDING_ACADEMIC_SCOPE_RESOLUTION`, #139 `FREEZE_BLOCKED`,
#122 `NOT_PERFORMED/BLOCKED`. No se acepta una nueva DoD ni se concede GO.


## 2. Implementación y límites del lector

- `GET /api/replay/library/catalog`: 48 metadatos sellados, estados de permiso y
  presencia de archivos. No abre señales/anotaciones ni lanza Python por registro.
- `POST /api/replay/library/page`: petición exacta
  `{record_id, channel, start_tick, count, annotations}`. Rangos enteros,
  `[start_tick,start_tick+count)`, 1–7200 muestras, canal y soporte permitidos.
- Node y Python verifican por separado el permiso privado, la identidad del
  catálogo, split y código. Contrato nuevo
  `mitbih_reference_library_view/1.0.0`, propósito
  `development_visualization_only`; máximo 24 h, revocable, sin autorrenovación.
  No acepta campos de promoción científica, modelo o freeze.
- `private/mitbih-library/authorization.json` **no existe**. Cuando haya aprobación
  posterior, directorios privados 0700, archivo 0600 y propietario local; rechazo
  de symlinks, traversal, JSON duplicado/ambiguo y permisos laxos. No admite
  un JSON de autoridad enviado por HTTP. Los fixtures crean autoridades ficticias
  únicamente en directorios temporales, fuera de la autoridad productiva.
- Un lector activo por instancia del backend, compartido con los recorridos
  anteriores de Replay; rechazo 429 a otro lector simultáneo. Worker con timeout
  de 10 s, salida ≤2 MiB, cancelación y espera de su cierre antes de liberar el
  turno. No constituye un mutex entre servidores Node independientes: debe
  arrancarse una sola instancia local de esta aplicación.
- Python utiliza `wfdb.rdrecord` con `sampfrom/sampto/channels`, conversión física
  float64 y validación de cabecera por registro. Reutiliza `_group` y
  `assess_continuity` del adaptador #125 y `rhythm_episodes` de #86. Extiende la
  lectura por rango; no sustituye el archivo histórico `mitbih_replay.py`.
  La equivalencia numérica exacta con #125 se comprueba mediante un materializado
  artificial independiente. No se escribe otro decoder productivo de fmt212.
- **No es streaming exclusivo de bytes del intervalo.** Para comprobar integridad
  se lee/hash el `.dat` completo del único registro (1.950.000 bytes), antes y
  después de decodificar el rango. Con permiso de anotaciones se lee/indexa
  el `.atr` canónico completo de ese registro y se entrega solo el soporte
  solicitado. Este acceso físico está incluido expresamente en la propuesta GO.
  No se lee el resto de registros ni se materializa todo el corpus en el navegador.
- El lector conserva origen cero, índices, ticks, canal, grupo, split, hashes,
  reloj y época. Nulo WFDB −2048 se representa como ausencia, no como cero.
  El perfil A0/ADC no se transforma en MLII.
- Se distinguen fin de página, fin del permiso y EOF original. 650.000 muestras
  permiten 180 intervalos completos y una cola de 2.000, sin padding.
  Notas de ritmo `+`/AUX se separan de latidos `N`: prefijo desconocido, cambios,
  otros ritmos, ventanas mixtas y colas no se convierten a N/AFIB arbitrariamente.
- El controlador visual conserva ≤7200 muestras RAW, como máximo dos páginas
  en caché y una precarga contigua. Página normal 3600; seek ≤7200, sin recorrer
  el prefijo de 30 min. Una página de seek puede contener contexto previo;
  no se usa para reconstruir una campaña científica ni crear ventanas de IA.
- Seek, cambio de canal/registro, pausa, Directo y desmontaje retiran peticiones
  obsoletas. Cambio de fuente elimina señal/referencia anteriores. Al volver
  desde Directo se selecciona de nuevo el registro; no se reabre silenciosamente.
  Caducidad retira señal y referencia. Error no produce retry automático.
- La biblioteca es una vía de **visualización**; no construye X para un modelo.
  #141 y la integración histórica #142 siguen en sus recorridos existentes.
  El filtro experimental de #143 conserva tau=5 ms y warmup=25 ms. Se permite
  el mismo derivado visual en MLII/V1/V2/V4/V5, sin habilitar FC ni clasificación
  para esos canales. OFF conserva RAW, ON puede alterar morfología/amplitud.

El lector acepta cualquier ID del catálogo por metadatos, sin casos de canales
hardcodeados por registro. La política v1 autoriza únicamente desarrollo.
Abrir los 12 restantes exigiría decisión científica, GO y revisión explícita
del contrato de alcance; no una lista oculta añadida a un permiso de desarrollo.
La arquitectura de lectura no tendría que reescribirse.

## 3. Catálogo auténtico de 48 registros

Metadatos de cabeceras; ningún comentario clínico personal. Todos declaran
360 Hz, 650.000 muestras/canal, formato 212, ganancia 200 ADC/mV, baseline 1024.
Presencia local `.hea/.dat/.atr` comprobada por stat, no por apertura de amplitudes.
Las celdas «MLII» solo describen compatibilidad de canal; no acreditan calidad,
permiso, elegibilidad científica ni predicciones. La inferencia está bloqueada
para **todos**. La columna de canal utiliza índice cero.

| ID | Canal 0 | Canal 1 | MLII (índice) | Split real | Señal hoy | Anotación hoy | Perfil FCN |
|---|---|---|---|---|---|---|---|
| 100 | MLII | V5 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 101 | MLII | V1 | Sí (0) | test | Protegido | Sin permiso | MLII; sin GO |
| 102 | V5 | V2 | No | excluded | Protegido | Sin permiso | Incompatible |
| 103 | MLII | V2 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 104 | V5 | V2 | No | excluded | Protegido | Sin permiso | Incompatible |
| 105 | MLII | V1 | Sí (0) | test | Protegido | Sin permiso | MLII; sin GO |
| 106 | MLII | V1 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 107 | MLII | V1 | Sí (0) | excluded | Protegido | Sin permiso | MLII; sin GO |
| 108 | MLII | V1 | Sí (0) | validation | Pendiente GO | Sin permiso | MLII; sin GO |
| 109 | MLII | V1 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 111 | MLII | V1 | Sí (0) | test | Protegido | Sin permiso | MLII; sin GO |
| 112 | MLII | V1 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 113 | MLII | V1 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 114 | V5 | MLII | Sí (1) | test | Protegido | Sin permiso | MLII; sin GO |
| 115 | MLII | V1 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 116 | MLII | V1 | Sí (0) | validation | Pendiente GO | Sin permiso | MLII; sin GO |
| 117 | MLII | V2 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 118 | MLII | V1 | Sí (0) | validation | Pendiente GO | Sin permiso | MLII; sin GO |
| 119 | MLII | V1 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 121 | MLII | V1 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 122 | MLII | V1 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 123 | MLII | V5 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 124 | MLII | V4 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 200 | MLII | V1 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 201 | MLII | V1 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 202 | MLII | V1 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 203 | MLII | V1 | Sí (0) | validation | Pendiente GO | Sin permiso | MLII; sin GO |
| 205 | MLII | V1 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 207 | MLII | V1 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 208 | MLII | V1 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 209 | MLII | V1 | Sí (0) | validation | Pendiente GO | Sin permiso | MLII; sin GO |
| 210 | MLII | V1 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 212 | MLII | V1 | Sí (0) | validation | Pendiente GO | Sin permiso | MLII; sin GO |
| 213 | MLII | V1 | Sí (0) | test | Protegido | Sin permiso | MLII; sin GO |
| 214 | MLII | V1 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 215 | MLII | V1 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 217 | MLII | V1 | Sí (0) | validation | Pendiente GO | Sin permiso | MLII; sin GO |
| 219 | MLII | V1 | Sí (0) | test | Protegido | Sin permiso | MLII; sin GO |
| 220 | MLII | V1 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 221 | MLII | V1 | Sí (0) | test | Protegido | Sin permiso | MLII; sin GO |
| 222 | MLII | V1 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 223 | MLII | V1 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 228 | MLII | V1 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 230 | MLII | V1 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |
| 231 | MLII | V1 | Sí (0) | test | Protegido | Sin permiso | MLII; sin GO |
| 232 | MLII | V1 | Sí (0) | excluded | Protegido | Sin permiso | MLII; sin GO |
| 233 | MLII | V1 | Sí (0) | validation | Pendiente GO | Sin permiso | MLII; sin GO |
| 234 | MLII | V1 | Sí (0) | train | Pendiente GO | Sin permiso | MLII; sin GO |

La cardinalidad 48 registros/47 sujetos y la distinción entre MIT-BIH Arrhythmia
(`mitdb`) y otras bases se apoyan en [PhysioNet MIT-BIH 1.0.0](https://physionet.org/content/mitdb/1.0.0/).
Atribución: DOI `10.13026/C2F305`, Open Data Commons Attribution 1.0.
Conversión/encabezados: [WFDB header](https://wfdb.io/spec/header-files.html),
[WFDB signal formats](https://wfdb.io/spec/signal-files.html).
Semántica de ritmo: [WFDB annotations](https://physionet.org/physiotools/wag/annot-5.htm).
No se usa AFDB ni el derivado de latidos de Kaggle como sustituto de `mitdb`.

## 4. Evidencias ejecutadas y mediciones

Evidencias locales ignoradas: `private/mitbih-library/20261028/`.
No deben incorporarse capturas, perfiles Chrome, logs ni autorizaciones a la PR.

| Batería efectivamente ejecutada | Resultado | Evidencia |
|---|---|---|
| Frontend completo, 20 archivos secuenciales | 319 PASS, 0 fallos/omisiones | `final-run.log`, bloque npm test |
| Backend, seis suites previas más biblioteca | 133 PASS, 0 fallos/omisiones | `final-run.log`, bloque node --test |
| Lector WFDB artificial, nuevo | 8 PASS | `final-run.log`, `test_mitbih_library.py` |
| Puente #125→#141 protegido | 6 PASS | `final-run.log` |
| Puente #142 artificial | 9 PASS | `final-run.log` |
| Chrome real, catálogo aislado + HTTP artificial interceptado | 21 comprobaciones PASS | `browser-final-checks.json` |
| Lint final | 0 warnings, 0 errores | `lint-build-run.log` |
| Build producción | PASS | `lint-build-run.log` |

Los 319 incluyen 308 regresiones anteriores y 11 nuevos casos. Los 133 incluyen
127 anteriores y seis nuevos. La paridad Node/Python de autoridades comprueba
un caso válido artificial y 17 variantes adversas. Se cubren caducidad,
revocación, alcance, split protegido, canal/rango/tipo, identidad, JSON duplicado,
symlink, permisos y concurrencia; no se promociona un permiso de lectura a GO
científico. Los ocho tests Python usan un registro binario **fabricado** con
extremos signed12, sentinel de ausencia, dos canales y notas artificiales.
Las 23 pruebas Python no entrenan modelos ni usan el corpus real.

Regresiones nuevas: seek 0/1/15/30 min y cola; reproducción 80 s con retención
acotada; doble seek pendiente; respuestas tardías al pausar, cambiar canal,
201→202, Directo o desmontar; fin exclusivo sin fabricar la última muestra;
reference desconocida/mixta/otros ritmos; identidad/rango de respuesta y tope
HTTP; RAW/referencia/requests invariantes al consultar el derivado visual.
Los tres harness React previos se adaptaron para enlazar el nuevo hook a su
React simulado. Se conservaron sus expectativas, no se eliminaron regresiones.

Chrome comprueba el catálogo **real de metadatos** con backend aislado y rechazo
HTTP real `ISOLATED_FIXTURE_ONLY`. Después intercepta exclusivamente las rutas de
biblioteca con ondas aritméticas y etiquetas **fabricadas**, incluyendo 201/202:
no son nuevas observaciones de esos registros. Las capturas de esa fase llevan
la marca «PRUEBA CPU · respuesta HTTP artificial · NO ECG real». El backend sigue
sin autoridad. Ninguna llamada a cargar modelo, iniciar C142 o inferir ventanas.
Se comprueban búsqueda, teclado/Escape y retorno de foco, cambio MLII→V1,
filtro/ventana sin solicitudes nuevas, cancelación de respuesta y vuelta al
catálogo de ejemplos inequívocamente artificiales.

Tamaños: 1649×928, 1366×768, 1280×720, 1024×768 y 320×568, ambos temas;
sin overflow horizontal, FC/ritmo completos en los tres primeros tamaños.
En estrecho se admite scroll vertical. No se atribuyen a esta revisión las
mediciones de contraste de #143 ni una nueva certificación de accesibilidad.
**Zoom nativo Chrome 200 %: MANUAL_PENDING.**

Capturas representativas, siempre dentro de la carpeta privada:
`browser-final-catalog-isolated.png`,
`browser-final-fixture-view-dark-1366.png`,
`browser-final-catalog-light-320.png`,
`browser-final-explicit-artificial-return.png`.

Catálogo aislado, pulsación hasta 48 filas: **68.67 ms**. Seis seeks del guion: **216.79–241.24 ms**, una solicitud por seek; incluyen esperas deliberadas CDP (~210 ms), no son latencia científica. Sesión corta: 25 páginas fabricadas, una respuesta cancelada retirada y cero errores finales. Heap JS antes/después de 12 seeks y GC: **43.489.850/14.978.513 bytes**. Esta muestra no acredita ausencia universal de fugas ni uso prolongado.

Medición separada del lector Python/WFDB real sobre archivo **artificial**,
incluidos hashes completos y anotaciones ficticias, en `fixture-performance.json`:

| Inicio tick | Muestras | Tiempo pared ms | CPU ms | Respuesta JSON bytes |
|---|---|---|---|---|
| 0 | 3600 | 20.811 | 20.811 | 60366 |
| 21600 | 3600 | 15.472 | 15.473 | 68536 |
| 324000 | 7200 | 23.116 | 23.116 | 150026 |
| 648000 | 2000 | 12.181 | 12.182 | 42748 |

Esta medición excluye arranque de proceso, HTTP y render; no se presenta como
latencia E2E ni costes #120. RSS máximo del proceso de fixture: 101.344 KiB.
No existe medición de navegación sobre ECG original autorizado en esta entrega.
El coste de seek no recorre el prefijo; el hash del único archivo sigue teniendo
coste fijo respecto a la posición y al tamaño del corpus actual.

| Grupo aislado | Pared s | `memory.peak` bytes | Resultado |
|---|---|---|---|
| final | 44.309 | 625221632 | exit 0; OOM 0 |
| lint-build | 0.665 | 275640320 | exit 0; OOM 0 |
| browser-final | 16.593 | 582606848 | exit 0; OOM 0 |
| fixture-performance | 0.565 | 86028288 | exit 0; OOM 0 |

Todos con `MemoryMax=2147483648`, `MemoryHigh=1800M`, `MemorySwapMax=0`,
`TasksMax=512`, un grupo cada vez y procesos propios recogidos. CPU de servicio
observada en salida de systemd: final 55,102 s; navegador final 12,697 s.
Pico cgroup incluye descendientes; no se confunde con el resumen residual
256/512 KiB de systemd ni con el límite de heap Node. Node22.23.4,
Vite8.1.3, Python del entorno local existente; no se instalaron dependencias.
Máximo observado final <600 MiB. No se tocó swap ni se cerraron procesos del autor.

Fallos de desarrollo conservados: cruce de páginas que volvía a solicitar
prefijos; doble evento del slider que duplicaba el seek; EOF cuando la última
muestra ya estaba dibujada; etiquetas MLII en otro canal; binding incompleto del
nuevo hook en harness históricos. Se corrigieron y sus regresiones pasan.
Los intentos Chrome anteriores también detectaron problemas de guion: OPTIONS
interceptado como JSON, etiqueta Reproducir frente a Reanudar y respuesta tardía
CDP cancelada. La cancelación solo se exceptúa cuando corresponde a la respuesta
artificial retardada deliberadamente; los demás errores hacen fallar el guion.
Un warning de cleanup quedó corregido y lint se repitió sin advertencias.

## 5. Identidades e inventario de publicación

Catálogo SHA-256: `c1c4c9b1f7861db00f93c048188d542a4aa65e21e4b9f1d48852a8dc45d41a52`.

Runtime Node/Python: `f59a54d01b71010f426e394418e08ec7e156395ddbe06e4ac03355c0f02743e1`. Ambas implementaciones lo calcularon por separado y coinciden.

La identidad runtime es SHA-256 de los SHA-256 en orden, unidos por `:`, de:
`libraryAuthority.js`, `mitbihLibrary.js`, `mitbih_library.py`,
`mitbih_replay.py`, `audit_mitbih_original.py` y `researchRouter.js`, con las rutas
completas declaradas en `RUNTIME_PATHS`. No es el hash de todo el frontend.
Los hashes de los archivos de entrega se detallan abajo, sin la autorreferencia
de este informe, cuyo SHA se entrega aparte.

| Fuente preservada | SHA-256 |
|---|---|
| `ml/data/manifests/mitbih_original.json` | `fe305b3f1d7dbb752e7f5b47afec7d667639ce53349cab0bfb418c9bea00b0e9` |
| `ml/data/manifests/rhythm_development_build_v1.json` | `22e5a08a7bcd01e95cb4ccd105bc4e886f749cab5c80f28a1a841f31e4841607` |
| `ml/data/splits/mitbih_original/rhythm_protocol_v1.json` | `28459b8816b6fd50f7a2c4d0860001f6488f4273b93f7c99b9f814311807af6c` |
| `ml/data/raw/mitbih_original/1.0.0/RECORDS` | `fcdca7ead9fc93f612f7e025029241cb6429ba2fcd05327b661bdc6b26fbcb57` |
| `ml/data/raw/mitbih_original/1.0.0/SHA256SUMS.txt` | `b61158a96d5f2ca80edfb354a9a66a6324836c390a84e1966dcee2b907d6be43` |

Los hashes individuales `.hea/.dat/.atr` proceden del manifiesto/checksums
verificado; las cabeceras sí se rehasharon. `.dat/.atr` no se rehasharon aquí.
Se comprobarán en una futura lectura autorizada. No se certifica su integridad
numérica real por haber probado archivos artificiales.

Cambios: **11 archivos rastreados modificados y 13 nuevos**. Las 24 rutas son
exclusivas de la ampliación; una es este informe. Los 23 archivos restantes:

| Ruta | SHA-256 |
|---|---|
| `backend/src/research/libraryAuthority.js` | `2bbfe082e4a081d1d7d5b010031ab6fb30e871f7779dac888283089a9f02d52f` |
| `backend/src/research/mitbihCatalog.json` | `c1c4c9b1f7861db00f93c048188d542a4aa65e21e4b9f1d48852a8dc45d41a52` |
| `backend/src/research/mitbihLibrary.js` | `72363f4def58f74d1f7c5f2b1f08b2fdc911fc92a86f3103b982bb67c6994cf0` |
| `backend/src/research/researchRouter.js` | `c234a78c7f79fdd7f4c042e67a53b823201e68d331f1e699f1d38ab190f7b274` |
| `backend/test/mitbihLibrary.test.js` | `74bee3fe443e8e2bed6b089a898f0e2d3d928c88541fc3cbc9093df81884dd67` |
| `frontend/scripts/checkMitbihLibraryBrowser.mjs` | `15e9ca84f64cf18fe9646483411dd409635fcb7f3632441e8704cffed8d5f533` |
| `frontend/src/App.jsx` | `40aae7084982031c2bb36f65be89931224cf8e158bff464fb7ab00712aeeb11e` |
| `frontend/src/components/LibraryRhythmPanel.jsx` | `09f2c084d207b0bdfdbe1b587f96245c153dff03524a6fc17824f8d6470870e0` |
| `frontend/src/components/MitbihLibrarySelector.jsx` | `a0f84d23dcbc54c026236e148348622e8cc2713a8edae567aad53f81ad349bcc` |
| `frontend/src/components/ReplaySourceControls.jsx` | `1ffa9a275a3b1fa53b6b44cec5217fa7c51121b8828473c8e02fcb1906c21c05` |
| `frontend/src/components/TechnicalPanel.jsx` | `039874746083e8832d1a3854a22b962df3e41c3c4af1f9b6c70e6b57f8e1fc24` |
| `frontend/src/hooks/useMitbihLibrary.js` | `4a8f7c2bf031b599cf6f5b6b5f67585aa4c29315296100e2ba258c9fe33fd7e2` |
| `frontend/src/lib/apiConfig.js` | `3b5ba72364dff94e772cc24a47e1bb1c49caefaed1058dddbe5f7199077fc31e` |
| `frontend/src/lib/ecgCaptureSelection.test.js` | `564896606923dcf8292cb3ba01d65ba812949d301c9f4fa4fb23862ed4fd72cf` |
| `frontend/src/lib/issue142Mode.test.js` | `4e7fc7e93fc787bf917d4cca56852d128d946ebad1d20b687a4f21664f64dba7` |
| `frontend/src/lib/mitbihLibrary.js` | `2216cf77fd23e1a79535c370f5058d2378ebf33bc16cfe756ff90f3ec474e5b1` |
| `frontend/src/lib/mitbihLibrary.test.js` | `d274e50605ed437f4749b9e3c5e6e0f9b07e1984eb9a506c0c0faa680ae2721a` |
| `frontend/src/lib/replaySourceControls.test.js` | `f3adb9ff9000d95a194670fee91589bdf01c076dbd103fc1094e7d551d162c49` |
| `frontend/src/lib/runTests.js` | `443de78b3b6aef4c88ba9547ee184fe4b5f03fa7077f06fc1960afac01c7f67e` |
| `frontend/src/lib/signalObservation.js` | `2e29d1fb55518fe7f63170c7622831cbdc1e673f329c3fb81074259eecdbff25` |
| `frontend/src/styles/app.css` | `f584f9d766e118bc2d941994f1e542d01de12eab25281922139ce195d5fe417b` |
| `ml/src/rhythm/mitbih_library.py` | `d8a39e6689e45d3348fab5ce40d4bdc383cb7ef220c64e7fe992543d4120e044` |
| `ml/tests/test_mitbih_library.py` | `1585320c246f293912865d9511b139e1a0dac567e37667c6fb0704ff53404ff2` |

Rama `feat/issue-143-filtro-visual-fc-perfiles`, HEAD conservado
`ba761608dee6442ecf685b91e1cc82057ebf7f5f`. El commit de #143 ya estaba hecho al
iniciar; no se ha creado otro. La comparación local de HEAD con develop contiene
sus 26 archivos anteriores; esta entrega nueva está sin staging. No se ha
consultado sincronización remota ni actualizado GitHub.

`integrity.json` verifica los seis hashes protegidos del preflight, incluido el
informe #143, permiso histórico y los dos adaptadores anteriores. Ledger:
`567184660bd6aefe02699ab07ab116a2ddc301a7c3428e93a0978fd697d592ae`.
Estado de operaciones C142:
`15ebbe7f7cfac42415d9ff2955011ba4f8b486b1682805ad6af945fca9cb2e3f`.
No se modifica el presupuesto, receta, checkpoint ni las decisiones adversas.
No hay archivos nuevos bajo `frontend/public` ni datos/modelos/credenciales
entre los candidatos a publicación. El índice permanece vacío.

`git diff --check` PASS. Se comprobó además whitespace de los trece nuevos
archivos, UTF-8, 48 filas y pares de delimitadores Markdown. `delivery.diff`
incluye rastreados y nuevos sin usar staging; `delivery-inventory.json` contiene
las 24 rutas y sus hashes finales, incluido este informe. `cleanup.json`
confirma procesos de prueba recogidos y ningún listener residual en 4143/5193/9493
mediante `/proc/net/tcp{,6}`. La consulta inicial `ss` no tenía permiso de netlink;
no se atribuye su resultado vacío a una verificación válida.

## 6. Matriz DoD y decisión de alcance

| Control | Estado | Evidencia / pendiente |
|---|---|---|
| CATALOG_48 | PASS | Índice sellado, 48 filas, split real, API y Chrome |
| REPLAY_DEV: ingeniería | PASS | Rango WFDB, equivalencia #125 artificial, seek/EOF/cancelación |
| REPLAY_DEV: uso real | BLOCKED | Falta GO nuevo; antigua autoridad vencida |
| ANNOTATIONS_DEV: ingeniería | PASS | Notas +/AUX, pureza/unknown/otros, permiso separado |
| ANNOTATIONS_DEV: uso real | BLOCKED | Sin lectura de `.atr` originales autorizada |
| FCN_COMPATIBLE_LEAD | PASS | Metadatos 114 canal1; 102/104 sin MLII; V1 no renombrado |
| FCN_INFERENCE | NOT_PERFORMED | Cero pesos cargados/forwards; UI muestra ausencia |
| TEST_RESERVED | PASS | 8 test +4 excluidos solo metadatos; contrato rechaza lectura |
| RESOURCE_GATES | PASS / PARTIAL | cgroup, buffers y sesión artificial PASS; sesión real/prolongada no medida |
| AUTHOR_VISUAL_REVIEW | PARTIAL | Ambos temas/reflow automatizados; revisión humana/zoom200 pendientes |
| CI remoto / PR | NOT_PERFORMED | Solo comprobaciones locales; no publicación autorizada |
| #143 A1/FC/filtro/UI | PASS de regresión | Se conserva commit y 308 pruebas anteriores; nuevos 11 añadidos |
| #143 A2 y episodios B | PARTIAL histórico | Procedimientos y limitaciones del informe original, no nuevos resultados |
| #143 aceptación/cierre | Pendiente autor | Informe conserva READY_FOR_AUTHOR_REVIEW; no se cierra por esta ampliación |

La biblioteca de 48 fuentes no debe añadirse retroactivamente como condición de
la DoD de #143. Recomiendo **subentregable separado de biblioteca**, con esta
misma implementación como propuesta revisable. Se puede revisar/aceptar #143
en su alcance aprobado cuando el autor confirme sus pendientes visuales y
aceptación; este trabajo no los da por realizados. No se asigna automáticamente
Sprint 11 ni se reescriben las fechas de Sprint 10: la entrega es del 28/10.
Para una PR que incluya la disponibilidad real prometida de biblioteca,
recomiendo **Draft** hasta GO de lectura, comprobación real delimitada y revisión
manual; una aceptación solo de ingeniería debe decirlo expresamente.

## 7. Una propuesta de GO de lectura — pendiente de aprobación

**Este texto es una propuesta, no una autorización emitida ni activada.**

> Autorizo una única habilitación local de la biblioteca
> `mitbih_reference_library_view/1.0.0`, ID propuesto
> `mitbih-library-dev-view-01`, autor Jorge López Gómez, propósito
> `development_visualization_only`. Vigencia: 24 horas desde el instante de mi
> aprobación expresa, registrado en UTC, sin renovación automática. Se fijarán
> `issued_at` y `expires_at` antes de leer, con máximo 24 h, y podré revocarlo.
>
> Alcance: los 36 registros de desarrollo y splits enumerados a continuación;
> canales originales 0 y 1, `[0,650000)` ticks a 360 Hz por registro
> (1805,555… s), una fuente/canal activo. Permito lectura de amplitudes y,
> separadamente, anotaciones originales de esos registros para visualización.
> Incluyo los hashes completos del `.dat` y el indexado del `.atr` del único
> registro solicitado, aunque la respuesta sea paginada. No autorizo otros
> archivos, comentarios clínicos ni los 12 registros fuera de desarrollo.
>
> Fuente local: `ml/data/raw/mitbih_original/1.0.0`, dataset mitdb/1.0.0.
> Acepto los hashes exactos de catálogo y runtime de §5, que deben revalidarse
> antes de materializar el permiso y en cada lectura, junto al split y archivos.
> Si cambian, esta propuesta deja de ser aplicable y no se sustituirán identidades.
>
> Máximo 7200 muestras por respuesta, páginas habituales 3600, caché de dos,
> una precarga contigua y un lector; el timeout o fallo de integridad detiene
> la operación. Sin acceso a test, entrenamiento, carga de pesos, inferencias,
> métricas científicas, ledger, reanudación C142 ni promoción del freeze.
> D02, #139 y #122 conservan sus estados. El permiso de lectura no habilita FCN.

- **train (28):** 100, 103, 106, 109, 112, 113, 115, 117, 119, 121, 122, 123, 124, 200, 201, 202, 205, 207, 208, 210, 214, 215, 220, 222, 223, 228, 230, 234.
- **validation (8):** 108, 116, 118, 203, 209, 212, 217, 233.

Tras aprobación genuina, siguiente intervención: revalidar las identidades,
registrar los dos instantes y el texto del autor, materializar una sola autoridad
privada 0600 bajo directorios 0700, comprobarla en Node/Python y abrir únicamente
los soportes permitidos. No cambiar el permiso antiguo de #142 ni `approved`
para sortear rechazos. Ante caducidad/revocación/integridad/discrepancia, STOP.
No se realizan estas acciones en la presente entrega. Una futura inferencia
o apertura de test requiere otra decisión metodológica y GO independiente.

## 8. Arranque habitual y seis comprobaciones en Chrome

Desde la raíz, Node22 ya instalado y **dos terminales**. No arrancar duplicados
si los servidores personales ya usan estos puertos; reiniciar la instancia
habitual con los cambios para disponer de las rutas nuevas.

```bash
npm --prefix backend start
```

```bash
VITE_ECG_API_URL=http://localhost:4000 VITE_ECG_WS_URL=ws://localhost:4000/ws/ecg npm --prefix frontend run dev -- --port 5173 --strictPort
```

Abrir `http://localhost:5173`. Estos comandos no crean un permiso de lectura.
Para revisar solo catálogo y ejemplos fabricados, el backend puede arrancarse
como `ECG_ISOLATED_TEST=true ECG_FCN_EXECUTOR_CONFIG= PORT=4000 npm --prefix backend start`.
En aislamiento, los originales siguen bloqueados por diseño. Tras un GO nuevo,
la revisión de lectura sin MQTT/capturas personales puede usar
`ECG_ISOLATED_TEST=false ECG_REPLAY_READ_REVIEW=true ECG_FCN_EXECUTOR_CONFIG= PORT=4000 npm --prefix backend start`:
este perfil existente sigue exigiendo la autoridad real. No hace falta otra app
ni modificar `.env`. No habilitar FCN para esta revisión.

1. **Catálogo:** Replay → MIT-BIH → Elegir registro (48). Ver 48 filas, buscar
   114 (V5/MLII, índice1), 102/104 (sin MLII) y causa de bloqueo. Hoy el botón
   de lectura estará deshabilitado; eso es correcto sin GO. Escape devuelve foco.
2. **Fuente:** sin GO, Probar con datos de ejemplo → Referencia artificial y
   comprobar su rótulo. Solo después del GO, elegir un registro de desarrollo
   permitido → canal → Abrir registro autorizado. Debe indicar fuente real,
   ID, canal, split y reloj original; nunca sustitución por ejemplo artificial.
3. **Navegación:** con datos permitidos, Reanudar/Pausar, velocidades, seek a
   0/1/15/30 min, 5/8/10/20 s y cola. La navegación global no carga 30 min en JS;
   fin del permiso y fin original deben distinguirse. Sin GO, hacer únicamente
   el recorrido disponible del ejemplo artificial, sin atribuirlo a MIT-BIH real.
4. **Semántica:** ver FC no evaluada para referencia, anotación y predicción
   separadas. Biblioteca: «Modelo no ejecutado» y «Sin predicción disponible».
   Sin permiso de anotaciones: referencia no disponible. Revisar el caso
   histórico 203/10–20 s en detalles, sin volver a ejecutar el modelo.
5. **Filtro y fuente:** RAW ↔ Filtrado visual, escala y canal; solo cambia el
   dibujo. Elegir 201→202 si ambos están autorizados: no mezclar relojes ni
   referencias. Pasar a Directo y volver: la selección obsoleta queda retirada.
6. **Accesibilidad:** ambos temas, selector/Información técnica/detalles con
   Tab, Shift+Tab y Escape. Chrome menú ⋮ → Zoom 200 %, revisar cabecera,
   controles, cierre y scroll; volver100 %. Registrar esta revisión humana
   nueva; no atribuirle las comprobaciones anteriores de #142/#143.

## 9. Propuesta completa de Pull Request

**Título:** `feat(replay): añadir catálogo MIT-BIH de 48 registros y visor paginado autorizado`

**Estado propuesto:** Draft, base `develop`; no se ha creado ni publicado.
La rama actual contiene previamente #143: antes de publicar debe decidirse
la separación de su entrega ya versionada. No se ha hecho rebase ni movimiento
de ramas. El cuerpo siguiente describe esta ampliación y remite a la base.

```markdown
## Objetivo

Añade a la aplicación existente un catálogo de los 48 registros originales de
MIT-BIH y navegación paginada para las fuentes que tengan permiso de lectura.
Conserva la interfaz compacta, FC y filtro visual de #143. El catálogo funciona
sin abrir amplitudes; el permiso histórico de #142 no se renueva.

## Implementación

- Catálogo técnico sellado, búsqueda por ID, split y canal real; 114 tiene MLII
  en canal1 y 102/104 carecen de MLII. 201/202 comparten grupo, no reloj.
- API Node/Python con contrato de lectura independiente y rechazo por defecto,
  vigencia/revocación, integridad, alcance, permisos y concurrencia.
- Lectura WFDB por rango, semántica #125 y contraste artificial exacto contra
  su adaptador. Páginas 3600, máximo7200, un lector y caché acotada.
- Seek, pausa, canal/fuente y cancelación de respuestas obsoletas. Referencia
  original y salida de modelo separadas; esta biblioteca no llama a FCN.
- RAW y filtro visual separados, sin transformar A0 en MLII ni alterar ciencia.

## Verificación local

319 pruebas frontend, 133 backend, 8 lector Python y 15 puentes: PASS.
Chrome: 21 comprobaciones con catálogo aislado y respuestas HTTP artificiales,
ambos temas y cinco tamaños. Lint sin warnings/errores; build PASS.
Grupos secuenciales limitados a2GiB, sin OOM. Informe con hashes, inventario,
recursos y procedencia en docs/architecture/mitbih_biblioteca_48_visor_seguro.md.
No se afirman checks remotos de CI.

## Límites y pendientes

No se han leído amplitudes/anotaciones reales, cargado pesos, ejecutado
inferencias ni abierto test. Falta GO de lectura ampliada y comprobación real
posterior; zoom nativo200% y aceptación visual del autor siguen pendientes.
Los hashes leen el archivo DAT del único registro; no es streaming exclusivo
de los bytes visibles. El rendimiento medido corresponde a fixtures.

El split real es28train+8validation+8test+4excluidos; los12 fuera de desarrollo
siguen bloqueados. C142 permanece4/4 equivalente,8/8 consumida, cuatro N y
AFIB→N en203/10–20s. D02 pendiente, #139 FREEZE_BLOCKED y #122
NOT_PERFORMED/BLOCKED. Ninguna promoción científica ni resultado clínico.
No se incluyen datos, modelos, autoridades, capturas ni evidencias privadas.

Refs #141, #142, #143
```

Sin commit, staging, push, PR remota, merge ni cierre. La aceptación de ingeniería,
el GO de lectura y el eventual cierre administrativo son decisiones distintas.
