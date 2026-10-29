# Biblioteca MIT-BIH y demostración FCN local

> **Continuidad documental — 29/10/2026.** La entrega de §11 forma parte del merge local de #143/PR #154, `1b766aa01758b7a3685e2f912016f37d31e6d076`. Se conserva la política de lectura de 36 registros de desarrollo y la separación de referencia/predicción; test y excluidos permanecen protegidos. La decisión vigente del autor es **diferir nuevas inferencias**: `DEFERRED / NOT_PERFORMED; BLOCKED_WITHOUT_GO`. Los 60 forwards son un tope del mecanismo preparado, no un permiso concedido ni una campaña realizada; seleccionar FCN en la UI tampoco concede GO. No se modifica ni repite C142, terminada con 4/4 equivalencias, 8/8 consumos y el falso negativo documentado. El cuerpo inferior conserva sus cortes y pruebas; sus propuestas antiguas de ejecución no se reactivan. [Estado y pendientes de plataforma](estado_plataforma_ecg_2026-10-29.md). No se afirma consulta remota, cierre de issue ni nueva comprobación visual completa.

Fecha: 28/10/2026. **Entrega preparada para PR de #143, pendiente de revisión visual y aceptación final (§11).** El autor difiere nuevas inferencias reales; esa comprobación deja de ser condición de cierre. FCN permanece bloqueada sin GO. No se ha ejecutado FCN en esta intervención.

## 1. Procedencia y diagnóstico

Encargo del autor: «Corrección de biblioteca MIT-BIH e integración de la clasificación N/AFIB», adjunto en la conversación. La lectura ordinaria local de desarrollo está expresamente autorizada por ese encargo. Un GO de inferencia nuevo todavía no lo está.

Rama conservada: `feat/issue-143-filtro-visual-fc-perfiles`. HEAD conservado: `ba761608dee6442ecf685b91e1cc82057ebf7f5f`. Índice vacío. No se consultó ni modificó GitHub. Los 24 archivos pendientes iniciales coincidían byte a byte con el inventario de la entrega anterior; se respaldaron y verificaron antes de editar en `private/mitbih-demo/20261028/before/`, con `before-inventory.json` y `before.patch`. No se recuperó ninguna implementación descartada.

Diagnóstico presentado antes de editar:

- El catálogo estático incluye 48 registros, pero `readAuthority` exigía un archivo privado de lectura con máximo 24 h. Al faltar, ninguno era accesible.
- El controlador de biblioteca era `view_only`, sin cliente de clasificación. `LibraryRhythmPanel` declaraba «Modelo no ejecutado» porque no había llamada al predictor.
- El recorrido histórico de #142 emplea su permiso, adaptador, executor y campaña de cuatro ventanas; la biblioteca utiliza páginas WFDB. No era legítimo reutilizar sus ocho operaciones agotadas.
- `.app-dialog` podía desplazarse por sí mismo y `.dialog-body` también; el límite de `.dialog-surface` no coincidía con el tope de 820 px del diálogo. Se unifica la restricción y se deja el desplazamiento exclusivamente en el cuerpo.

Fuentes locales: [entrega inicial de biblioteca](mitbih_biblioteca_48_visor_seguro.md), [#139](../ml/issue_139_finalistas_estabilidad_freeze.md), [#141](issue_141_consumidor_analitico.md), [#142](issue_142_inferencia_replay_dos_fuentes.md), [#143](issue_143_filtro_visual_fc_perfiles.md), [política temporal](temporal_policy_10s_nonoverlap_v1.md) y código citado abajo. Sus resultados científicos y textos históricos permanecen intactos. Este informe sustituye el diagnóstico operativo de la primera biblioteca; no reinterpreta sus pruebas históricas como acceso real.

## 2. Lectura local, red y originales

Política operativa identificada: `mitbih_local_development_view/1.0.0`, implementada de forma explícita en Node y Python. Deriva exclusivamente del catálogo y del split fijados por hashes. No requiere grant privado ni renovación diaria. Solo permite lectura de los 28 registros train y ocho validation, ambos canales originales, amplitudes y anotaciones; test y excluidos se rechazan antes de abrir DAT/ATR. No autoriza ningún modelo.

El catálogo muestra metadatos de los 48, con filtro inicial de disponibles. Las ocho fuentes test y las cuatro excluidas siguen visibles al retirar el filtro, sin botón operativo de apertura. MLII de 114 sigue identificada en canal 2, pero no se abre al pertenecer a test. 102/104 no se renombran a MLII. 201/202 conservan el grupo compartido y relojes separados.

Las rutas nuevas exigen binding, socket local/remoto y Host de loopback, Origin HTTP local cuando existe, ausencia de cabeceras de proxy/cross-site y JSON para POST. Se mantienen los orígenes CORS configurados del servidor. Un backend enlazado a `0.0.0.0` no habilita estas rutas. No hay parámetro para suministrar una ruta física. Validaciones exactas de claves, allowlist, rangos y canales; traversal, symlinks, cambios de catálogo/split o fuente fallan explícitamente. No existe fallback a señal artificial.

WFDB mantiene fmt212, calibración original mV, reloj e índices originales. Páginas habituales de 3600 y máximo 7200 muestras; caché de dos páginas como máximo y retención visual de 7200 muestras. Un seek lee hasta dos ventanas cercanas, nunca el prefijo de treinta minutos. Mutex de lector entre procesos en `/tmp/mitbih-reader-<uid>-<root-hash>.lock`, con inode persistente, permisos 0600, sin symlinks; se libera al salir o cancelar el proceso. Un proceso por lectura, timeout de 10 s y respuesta limitada a 2 MiB.

Se mantienen hashes completos de HEA/DAT/ATR antes y después de la lectura; solo se decodifica el rango solicitado. No se ha añadido una caché de integridad que pueda ocultar modificaciones. Se midió el coste y no justificó debilitar ese control. `read_costs` identifica tiempo total del lector, tiempo de integridad y bytes hasheados; no son costes del modelo.

## 3. Demostración FCN separada

[Política de demostración](../../backend/src/research/mitbihDemoPolicy.json), [servicio Node](../../backend/src/research/mitbihDemo.js), [worker Python](../../ml/src/rhythm/mitbih_demo.py), [ventanas y cliente](../../frontend/src/lib/mitbihDemo.js).

Secuencia preparada: Replay original → ensamblado acotado de ventanas MLII → petición X y metadatos mínimos → relectura canónica y controles → reserva persistente de una operación → normalizador congelado → FCN real en CPU → resultado identificado → historial. La señal filtrada visual nunca entra en este recorrido. No se cambia el consumidor histórico de #141: el ensamblador específico de referencia paginada mantiene origen cero y descarta el soporte parcial tras seek, sin afirmar reconstrucción del prefijo no leído.

Se utiliza la clase FCN, `normalize_windows` y `predict_from_logits` históricos, sin reentrenamiento ni normalizador nuevo. Validación de hashes, normalizador/checkpoint/época, recarga estricta, FP32, eval, inferencia sin gradientes y estado BatchNorm inmutable. El constructor real también exige el GO antes de leer/deserializar los artefactos. No se ha invocado ese constructor con un GO válido en esta entrega.

La petición contiene únicamente `record_id`, `channel`, `start_tick`, `end_tick`, `generation`, `execution_id` y `X`. Se rechazan claves adicionales. El servidor verifica X contra la señal original, continuidad y ventana alineada, sin solicitar anotaciones en la relectura de inferencia; el modelo recibe solo el tensor normalizado. La elegibilidad técnica no depende de la referencia. La referencia solo determina si procede una comparación binaria posterior; véase la corrección de §10. No se emplean símbolos de latido N como etiquetas de ritmo. Desconocidos, otros ritmos y transiciones internas conservan su referencia y admiten predicción cuando X es técnicamente válida, mostrando «Sin comparación binaria». Las colas incompletas no forman una ventana técnica. Ninguno de esos estados se convierte en una referencia N.

El worker es único por campaña mediante `flock`. Node conserva una sola RPC en curso; la cola del cliente admite dos ventanas y muestra saturación explícita. Resultados de otra generación se descartan. Seek, pausa/cambio de modo y fuente desactivan clasificación; reactivación es un botón, no otra autorización ni otro cupo. Al avanzar normalmente se proponen las ventanas técnicamente completas; el servidor exige además su inclusión exacta en el GO vigente antes de releer amplitudes o reservar. El historial visible está acotado a 60 entradas, distingue referencia/predicción/discrepancia y conserva el intervalo de resultados anteriores. No representa episodios clínicos.

El consumo nuevo vive exclusivamente en `private/mitbih-demo/campaign-v1/`: log append+fsync con cadena SHA-256, ancla sustituida atómicamente y claves irrepetibles registro/canal/inicio. Log y ancla no constituyen una transacción atómica conjunta: una escritura interrumpida bloquea si no conserva un estado íntegro; §10 detalla los ensayos y límites. RESERVED cuenta antes del forward, incluso si falla. No se puede repetir una ventana, exceder 60, cambiar grant para reiniciar, continuar tras STOP o recuperar silenciosamente una reserva huérfana. Log truncado/ancla ausente o incoherente bloquean. Un testigo persistido en el inode del bloqueo impide reinicializar al perder simultáneamente log y ancla. Un diario cerrado o con error de escritura no admite operaciones nuevas. No se crean estos archivos hasta una activación con GO válido. Un dueño de la cuenta que borre deliberadamente todo el respaldo y estado queda fuera de la garantía; no es un almacén antifraude remoto.

Cualquier cancelación durante una operación puede dejarla consumida e interrumpida; se conserva para revisión, sin retry automático. Los límites de 30 s por operación y 1 GiB RSS de worker son límites técnicos propuestos, no rendimiento medido del checkpoint. El supervisor observa RSS cada 100 ms; el cgroup aporta el límite agregado duro.

## 4. Matriz de aceptación

| Área | Estado | Evidencia / límite |
| --- | --- | --- |
| Catálogo y scope | PASS | 48 metadatos; 36 de desarrollo accesibles; test/excluidos bloqueados; canales y grupos conservados |
| Replay original | PASS | Apertura de una página de cada uno de los 36; seek 15 min, cola EOF y recorrido HTTP/Chrome del 203 |
| Anotaciones | PASS | WFDB original, etiquetas de ritmo; fixtures de N/AFIB/desconocido/otros/mixto/incompleto; separación respecto a X |
| Inferencia artificial | PASS | Proyección X, fallos, resultado adverso, cambios N→AFIB→N, límites, no duplicación, STOP y cancelación |
| Inferencia FCN entrenada nueva | PENDING_GO / NOT_PERFORMED | Código preparado; cero cargas de pesos, cero forwards y cero reservas nuevas. Hashes de artefactos comprobados mediante bytes, sin deserializar |
| Secuencia temporal | PASS en fixtures | Ventanas fijas, lotes 1/10/32/3600/7200, seek sin prefijo ficticio, historial y respuestas obsoletas |
| Interfaz y accesibilidad | PASS automatizado / revisión humana pendiente | Un cuerpo desplazable, foco/Escape, filtros, temas y tamaños; zoom Chrome nativo 200 % no acreditado |
| Memoria y CPU | PASS para pruebas y lector | Cgroups globales de 2 GiB, sin OOM. Costes y viabilidad de FCN nueva pendientes del GO |
| Integridad histórica | PASS | Ledger, C142, grant histórico, checkpoint, transformación, receta y #143 conservan hashes |

**Dictamen vigente: READY_FOR_PR_REVIEW, con revisión visual y aceptación pendientes (§11).** La inferencia real se difiere por decisión del autor y no bloquea la ingeniería de #143.

## 5. Pruebas efectivamente ejecutadas

Evidencia histórica de la entrega anterior, posteriormente integrada en `fff9bf5f1f78422c77707e037d8d5059f13a5029`: 493 pruebas CPU de su verificación final: 324 frontend, 137 backend seleccionadas, nueve del control de demostración Python, ocho del lector y 15 de puentes históricos. Sin fallos, omisiones ni nuevas pruebas científicas. No se ejecutó una batería global de entrenamientos ni toda la carpeta ML. Lint final: cero errores y advertencias; build Vite PASS.

Chrome: 27 escenarios con fixtures HTTP explícitamente artificiales; aparte, recorrido real de lectura local del registro 203 sin interceptar sus páginas, sin MQTT/capturas personales y sin activar ningún modelo. Geometrías 1649×928, 1366×768, 1280×720, 1024×768, 824×464 y 320×568, temas claro/oscuro; 48 filas, filtro de un registro, búsqueda vacía de resultados, restauración de foco, Tab/Shift+Tab y Escape. Una sola región desplazable comprobada por estilos computados y geometría. La geometría reducida no se presenta como zoom nativo.

Evidencias privadas bajo `private/mitbih-demo/20261028/`:

- `final-01-run.log`, `final-checks-summary.json`, `final-01-resources.json`: pruebas finales, build y lecturas visuales.
- `quality-01-run.log`: lint final sin advertencias tras quitar un helper de prueba no usado.
- `browser-02-checks.json`, capturas `browser-02-*.png`: 27 escenarios de navegador con datos fabricados identificados.
- `browser-real-02-checks.json`, capturas `browser-real-02-*.png`: backend real, lectura 203 y clasificación bloqueada por GO pendiente.
- `real-read-results.json`: 39 comprobaciones de la última pasada (36 registros y tres rangos adicionales); hashes de respuestas, sin almacenar amplitudes en el informe.
- `http-read-metrics.json`: tres peticiones reales y rechazos HTTP de Origin/Host externos y test antes de lectura.
- `integrity-checks.json`, `identities.json`, `delivery-inventory.json`: integridad e inventario final.

Se conservan también los intentos de prueba fallidos y sus correcciones: permisos iniciales del directorio nuevo, generación prematura de UUID detectada en fixtures de captura, tarjeta demasiado alta a 1280×720, selector CSS inválido del script y una prueba de Host realizada inicialmente con fetch que no transmitía ese encabezado. Se corrigieron sin cambiar expectativas para ocultar fallos; Host se contrastó después con HTTP directo. Ninguno consumió operaciones de modelo.

Mediciones, no estimaciones: pasada final 46,413 s de pared y 57,954 s CPU de procesos esperados; pico del cgroup 461.029.376 bytes. Mayor pico observado en las regresiones de esta intervención: 1.053.970.432 bytes; cero OOM/OOM-kill. Chrome con fixtures: 571.183.104 bytes; Chrome con lectura real: 515.805.184 bytes. Lecturas en un proceso Python: mediana de 26,28 ms por página y 4,33 ms de verificación completa; máximo 378,00 ms incluyendo primera importación. En esa pasada se hashearon 152.532.310 bytes. No se extrapolan estos valores a FCN.

HTTP real, incluido spawn/importación del lector: 407,0 ms para 3600 muestras iniciales, 410,4 ms para seek a 15 min con 7200 muestras y 387,1 ms para las 2000 muestras finales. Verificación de integridad de esas peticiones: 5,57–5,64 ms; 3.915.034 bytes hasheados por petición. Grupo HTTP: 1,701 s CPU agregado y 123.375.616 bytes de pico. Son sondeos locales con cachés del sistema, no un benchmark general ni un speedup científico.

## 6. Antecedente: propuesta de GO diferida, sin activación

**PROPUESTA HISTÓRICA DIFERIDA POR EL AUTOR EN ESTE CIERRE. No se solicita GO ni se prepara una ejecución.** Se conserva para trazabilidad la delimitación anterior de cuatro forwards; no existe autorización operativa ni estado de campaña. La decisión vigente está en §11.

| Campo | Propuesta exacta |
| --- | --- |
| Campaña | `mitbih-demo-fcn42-epoch14-v1` |
| Finalidad | Demostración informática local; sin promoción científica/clinical ni freeze académico |
| Política | `mitbih_fcn_demo/1.0.0` |
| SHA-256 política | `2056a5f05a273bde748ed54063fcd05ad3c1b3d69561e761b916ed3262d567b2` |
| SHA-256 runtime Node/Python | `cbe2db1f6109d6022a9d99cf4b5af53b180a8a4f39eae73385b13c9861792c21` |
| Catálogo | `c1c4c9b1f7861db00f93c048188d542a4aa65e21e4b9f1d48852a8dc45d41a52` |
| Modelo | FCN-Wang `issue123_fcn_screening_01`, seed 42, época 14 |
| Checkpoint | `ec14c35675bf5ebd5200d21bdc93820a1e3b1f28b2a557a86f867bdd431cfff5` |
| Normalizador | `57fb8b4f120fe290ddb1f3198dd875ed2960c7d9862780c2d8cb2c2b710fb4d4` |
| Configuración ejecutada | `860668abf62374acaf857366ee8658decdb2193c390f9841cdb7e61a0de91ef2` |
| Política temporal | `rhythm_nonoverlap_10s/1.0.0`, SHA `00180f34060389cfcbe3243b803bf1de63f49a80626803687960c61deaf4d731` |
| Registros de este GO | Solo 100 (train) y 203 (validation); canal 0 MLII/mV/360 Hz |
| Ventanas exactas | 100 `[0,3600)`, 100 `[3600,7200)`, 203 `[0,3600)`, 203 `[3600,7200)`: 0–10 y 10–20 s por registro, predeterminadas sin consultar nuevos resultados |
| Cupo inicial | **4 forwards como máximo**, uno por ventana. Tope global de campaña 60; después de cuatro reservas: 4/60, 56 restantes sin autorización. Sin calentamientos, duplicaciones, ejecución offline adicional ni retries |
| Recursos | Un worker CPU, FP32, batch 1, cuatro hilos, RSS ≤1 GiB, 30 s por operación; backend/frontend bajo presupuesto agregado de 2 GiB |
| Vigencia propuesta | 2 h desde materialización tras aprobación expresa; fechas UTC exactas pendientes de ese momento (validador admite como máximo 24 h) |
| Activación | Tras aprobación, revalidar identidades/recursos/estado y materializar el GO privado. En la aplicación habitual, clasificar las dos ventanas de 100 y después las dos de 203. Cualquier ventana adicional se rechaza antes de la reserva |
| Consumo | Reserva irreversible antes del forward; persistencia en `private/mitbih-demo/campaign-v1/`, independiente de C142/ledger científico |

Si se aprueba, materializar únicamente `private/mitbih-demo/authorization.json` (0600, padres privados 0700), con schema `mitbih_fcn_demo_go/1.1.0`, campaign_id, purpose `local_software_demonstration_only`, approved, revoked, author, issued_at, expires_at, policy_sha256, runtime_sha256, `max_forwards: 4` y `windows` con los cuatro objetos exactos `{record_id, channel: 0, start_tick, end_tick}` de la tabla. Node y Python rechazan el GO antiguo sin esta delimitación. Esta propuesta es exclusivamente técnica; D02 permanece pendiente, #139 FREEZE_BLOCKED y #122 NOT_PERFORMED/BLOCKED. No se ha creado ahora ese archivo.

PASS de una operación futura: entrada canónica válida, autoridad vigente, resultado FCN finito, normalizador y estado conservados, binding exacto y evidencia COMPLETED persistida. N ante AFIB es una discrepancia del modelo que debe verse y conservarse, no un fallo de equivalencia ni una razón para repetir. FAIL/STOP: integridad/identidad/recursos, autoridad caducada/revocada, resultado inválido, fallo del worker o interrupción tras reserva. Cupo agotado y ventanas repetidas se rechazan. No retries, reinicio de presupuesto ni recuperación automática. Una entrada técnicamente inválida o fuera del GO se rechaza sin consumir un forward. La referencia desconocida, mixta o de otro ritmo no impide clasificar X válida ni se convierte en N.

El grant queda vinculado por hash al mismo diario. Cambiar vigencia, cupo o ventanas no renueva ni reinicia automáticamente la campaña: cualquier ampliación futura requerirá otra decisión y preservar el consumo existente; no está implementada una migración automática de grants. Los 56 forwards restantes no quedan habilitados por esta ficha. No se reutilizan el ID, estado ni operaciones de C142, aunque dos registros/intervalos coincidan con comprobaciones históricas.

La aprobación solicitada permite comprobar esas cuatro operaciones; no garantiza de antemano que la nueva carga o un forward vayan a pasar. La ejecución real queda pendiente de esa prueba autorizada.

## 7. Arranque y revisión del autor

Con Node 22 ya instalado y las dependencias existentes, parar los servidores anteriores desde sus terminales antes de reutilizar 4000/5173. No se han detenido servidores personales durante estas pruebas.

Terminal backend:

```bash
cd /home/jorgegmen/Documentos/GitHub/TFG-JorgeLopez-Arritmia-ECG-RSR
export PATH=/home/jorgegmen/.nvm/versions/node/v22.23.4/bin:$PATH
systemd-run --user --scope -p MemoryMax=1536M -p MemorySwapMax=0 \
  env HOST=127.0.0.1 PORT=4000 NODE_OPTIONS=--max-old-space-size=256 npm --prefix backend start
```

Terminal frontend:

```bash
cd /home/jorgegmen/Documentos/GitHub/TFG-JorgeLopez-Arritmia-ECG-RSR
export PATH=/home/jorgegmen/.nvm/versions/node/v22.23.4/bin:$PATH
systemd-run --user --scope -p MemoryMax=512M -p MemorySwapMax=0 \
  env NODE_OPTIONS=--max-old-space-size=256 VITE_ECG_API_URL=http://127.0.0.1:4000 \
  VITE_ECG_WS_URL=ws://127.0.0.1:4000/ws/ecg npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

El backend normal conserva su configuración MQTT/capturas. Para revisar únicamente esta biblioteca sin abrir capturas personales ni conectar MQTT, añadir `ECG_REPLAY_READ_REVIEW=true` al `env` del backend. No usar `ECG_ISOLATED_TEST=true` para ver originales: ese modo los bloquea deliberadamente. La inferencia no se habilita por seleccionar el perfil de revisión.

En Chrome, `http://127.0.0.1:5173`: Replay → MIT-BIH → Elegir registro (48). Deben aparecer 36 disponibles. Elegir 203, MLII, Abrir registro, Reanudar. Buscar 114 con el filtro desmarcado: metadatos V5/MLII, sin apertura. Comprobar búsqueda vacía, lista larga con una sola barra, Escape y foco de retorno. Probar pausa, seek y filtro OFF/ON: la referencia debe seguir su intervalo y no aparecer una predicción nueva mientras falte GO.

Pendiente manual: zoom **nativo** de Chrome al 200 %, alcanzar búsqueda, canal, Abrir y Cerrar, sin solapamientos ni scroll horizontal. La verificación previa de cabecera de #142 no acredita este diálogo nuevo. Tras un futuro GO, activar clasificación, reproducir ventanas completas, revisar intervalo/referencia/predicción y las discrepancias en Historial. Si falla la carga/ejecución, conservar la evidencia y detener; no borrar el estado ni repetir.

## 8. Propuesta de PR

Tipo recomendado: **Draft mientras falte la revisión visual del autor**, incluido zoom nativo 200 %. La inferencia real diferida no es motivo para mantener Draft. La PR se prepara hacia `develop`; no se solicita cierre automático ni merge.

Título propuesto: `feat(web): filtro visual, FC contextual y biblioteca MIT-BIH para #143`

La descripción final de publicación debe incluir filtro aislado de RAW/FC/IA, cinco colores contextuales, estudio negativo de compatibilidad A0, procedimiento de episodios sin implementación, biblioteca de 36 registros de desarrollo y FCN experimental bloqueada sin GO; pruebas actuales e históricas con procedencia, test reservado, C142 y resultados adversos conservados, y revisión visual pendiente. Los pendientes científicos de D02/#139/#122 continúan separados. No se presenta la predicción real como requisito de cierre ni se pide otro GO.

## 9. Inventario versionable y cierre de esta intervención

Los archivos siguientes incluyen la biblioteca anterior conservada y esta corrección; no todos se crearon ahora. Ningún archivo científico privado forma parte de esta lista. El inventario privado añade SHA-256 por archivo y distingue el respaldo inicial del estado final.

```text
backend/src/research/researchRouter.js
frontend/src/App.jsx
frontend/src/components/AppDialog.jsx
frontend/src/components/ReplaySourceControls.jsx
frontend/src/components/TechnicalPanel.jsx
frontend/src/lib/apiConfig.js
frontend/src/lib/ecgCaptureSelection.test.js
frontend/src/lib/issue142Mode.test.js
frontend/src/lib/replaySourceControls.test.js
frontend/src/lib/runTests.js
frontend/src/lib/signalObservation.js
frontend/src/styles/app.css
backend/src/research/libraryAuthority.js
backend/src/research/localDevelopment.js
backend/src/research/mitbihCatalog.json
backend/src/research/mitbihDemo.js
backend/src/research/mitbihDemoPolicy.json
backend/src/research/mitbihLibrary.js
backend/test/mitbihDemo.test.js
backend/test/mitbihLibrary.test.js
docs/architecture/mitbih_biblioteca_48_visor_seguro.md
frontend/scripts/checkMitbihDemoBrowser.mjs
frontend/scripts/checkMitbihDemoRealBrowser.mjs
frontend/scripts/checkMitbihLibraryBrowser.mjs
frontend/src/components/LibraryRhythmPanel.jsx
frontend/src/components/MitbihLibrarySelector.jsx
frontend/src/hooks/useMitbihLibrary.js
frontend/src/lib/mitbihDemo.js
frontend/src/lib/mitbihDemo.test.js
frontend/src/lib/mitbihLibrary.js
frontend/src/lib/mitbihLibrary.test.js
ml/src/rhythm/mitbih_demo.py
ml/src/rhythm/mitbih_library.py
ml/tests/test_mitbih_demo.py
ml/tests/test_mitbih_library.py
docs/architecture/mitbih_demostracion_fcn_local.md
```

Git diff --check PASS; no staging, commit, push, PR, merge o cierre. Informes originales de #139/#141/#142/#143, fuentes congeladas y C142 conservados. La solicitud anterior de GO queda diferida por la decisión de cierre de §11. Solo queda la revisión visual y aceptación de la entrega; no se inventa ninguna aprobación.


## 10. Revisión focalizada de independencia y presupuesto — 28/10/2026

Base local comprobada: `fff9bf5f1f78422c77707e037d8d5059f13a5029`, rama `feat/issue-143-filtro-visual-fc-perfiles`, índice y árbol inicialmente limpios. Se conservó la entrega existente. Sin comprobación ni operación remota.

Defectos demostrados antes de corregir, mediante fuentes y reproducciones artificiales:

1. `createDemoWindows` subordinaba `eligible` a `reference.eligible`; `Session.predict` exigía también una referencia binaria pura. No había etiquetas dentro del tensor, pero sí selección de las ventanas ejecutadas a partir de la verdad de referencia. Se retiran ambos filtros. X, preparación, modelo y criterios técnicos no cambian.
2. `Journal.reserve` podía escribir después de `close`, sin poseer el bloqueo. Se rechazan todas las escrituras sobre un diario cerrado o invalidado por un error de persistencia.
3. Perder simultáneamente `events.jsonl` y `anchor.json` reinicializaba el cupo aunque subsistiese `worker.lock`. Se persiste un testigo de inicialización en ese inode y se rechaza el estado incompleto. No se borra, migra ni repara ninguna evidencia real.

El comportamiento corregido se prueba sustituyendo únicamente las referencias N, AFIB, ausente, desconocida, mixta y AFL sobre el mismo X: las peticiones y predicciones artificiales son iguales; solo cambia la comparación posterior. Se mantiene la discrepancia N frente a AFIB. Los fixtures que emulan respuestas del protocolo web no constituyen salidas FCN reales.

| Mecanismo auditado | Dictamen y evidencia |
| --- | --- |
| Consumo anterior al predictor | PASS en fixtures: al entrar en el predictor artificial, RESERVED y el ancla ya están persistidos y concordantes |
| Reinicio ordinario | PASS: cuatro operaciones de un GO acotado se conservan entre dos instancias; duplicado y quinta operación rechazados |
| Tope global | PASS en fixtures: 60 reservas/completados persistidos; tras reapertura, reserva 61 rechazada |
| Exclusión entre procesos | PASS: un segundo proceso Python no obtiene flock; no crea una reserva |
| Supervisor Node | PASS con ejecutable artificial: una RPC, segunda rechazada, cancelación y espera de terminación; sin activación explícita no hay nueva llamada |
| Interrupción después de reservar | PASS en proceso artificial terminado con os._exit: RESERVED persiste; reapertura bloqueada |
| Error de predictor o cambio de autoridad posterior | PASS: STOP, consumo conservado y ninguna repetición |
| Fallo de persistencia | PASS en inyección de errores en fsync del log, fsync del temporal, replace y fsync del directorio, tanto en reserva como en finalización. Una reserva no confirmada no llama al predictor; una finalización fallida no vuelve a ejecutar la ventana |
| Permisos del estado | PASS en fixtures Python: directorio no privado y symlink de bloqueo rechazados; no se modifican permisos históricos |
| Escrituras parciales | PASS para los casos simulados: cola JSON truncada, ancla ausente, temporal residual y ancla incoherente bloquean; no hay reconciliación automática |
| GO y C142 | PASS en fixtures Node/Python: caducidad, revocación, identidad, cupo, ventanas duplicadas/fuera del scope y rechazo explícito de campaign_id C142. Estado C142 intacto por SHA-256 |
| Corte eléctrico o fallo físico del almacenamiento | NOT_VERIFIED. fsync y sustitución atómica del ancla no equivalen a una transacción atómica de dos archivos ni a una prueba de hardware |
| FCN real y revisión visual del autor | NOT_VERIFIED / PENDING_GO. Cero cargas de pesos, forwards, reservas o nuevas lecturas de amplitudes reales en esta revisión |

La memoria del diario solo avanza después de confirmar la escritura completa. Ante un error queda invalidado dentro del proceso y no se añade un segundo estado terminal que aparente reparar una finalización parcial. Si falla el fsync del directorio después de reemplazar el ancla de COMPLETED, una reapertura puede encontrar ese COMPLETED íntegro: su reserva sigue consumida y el duplicado se rechaza. Se debe detener operativamente y revisar cualquier fallo; no se promete que un error de disco consiga persistir siempre un STOP. Un dueño local que borre todos los archivos —incluido el testigo— o restaure conjuntamente un respaldo antiguo queda fuera de la garantía: se presupone integridad de la cuenta y del almacenamiento. No existe endpoint de reset, renovación o rollback. Los formatos anteriores sin testigo se bloquean, sin migración; antes de esta corrección no existía ningún diario real de demostración.

Verificación final focalizada: **44 tests distintos PASS**: 17 frontend (ensamblador/controlador y Replay), seis backend y 21 Python. Ejecución secuencial, sin suites científicas ni navegador nuevo. Los subcasos de fallos no se suman como tests adicionales. Lint: cero errores/advertencias; build PASS. Pico agregado máximo de las pasadas de revisión: 293.216.256 bytes bajo cgroup de 2 GiB, cero OOM. Las 493 pruebas y comprobaciones Chrome de §5 son históricas y no se afirman repetidas ahora.

Evidencias privadas: `private/mitbih-demo/review-20261028/`. `before-run.log` reproduce los defectos iniciales; `fixtures-run.log` acredita frontend y primera pasada de presupuesto; `budget-final-run.log` contiene la última batería backend/Python, lint/build; sus archivos `*-resources.json` acreditan límites y consumo de pruebas. `verified-identities.json` compara hashes Node/Python y los diez objetos históricos protegidos; `protected-before.json` fija la referencia anterior. Ni autorización operativa ni directorio real de campaña han sido creados.

Identidad runtime nueva: `cbe2db1f6109d6022a9d99cf4b5af53b180a8a4f39eae73385b13c9861792c21`, idéntica en Node y Python. La identidad anterior `dd7977dddbb2500a47aa2acf2489d581ccb146b5439bf7be6b5da8d506635efe` queda como antecedente, no sirve para autorizar esta revisión. Política, checkpoint, normalizador, receta, ledger, estado/grant C142 y fuentes históricas no cambiaron.

Ocho archivos versionables de esta revisión: `frontend/src/lib/mitbihDemo.js`, su test, `frontend/src/components/LibraryRhythmPanel.jsx`, `backend/src/research/mitbihDemo.js`, su test, `ml/src/rhythm/mitbih_demo.py`, su test y este informe. Sin cambios de CSS, diseño, preparación científica o nuevas funcionalidades. La ampliación de campos del GO sirve exclusivamente para imponer el límite inicial solicitado, sin habilitar operaciones.

**Dictamen: ENGINEERING_READY_FOR_SMALL_DEMO_GO; DoD global PARTIAL.** Pendientes: aprobación de la ficha de §6, revalidación inmediatamente previa, ejecución real única delimitada, revisión visual del autor y aceptación final. No hay mejoras predictivas ni resolución de D02 en este alcance. Sin staging, commit, push ni operaciones remotas.


## 11. Decisión vigente para integrar #143 — 28/10/2026

El autor decide finalizar `feat/issue-143-filtro-visual-fc-perfiles` sin nuevas inferencias reales FCN, entrenamientos ni mejoras predictivas. Acepta preparar la integración de la biblioteca y del recorrido FCN experimental siempre que esté probado y desactivado sin GO. La ficha de §6 y el dictamen de preparación de ejecución de §10 se conservan como antecedentes, pero no solicitan otra autorización ni condicionan ahora el cierre de #143.

Se verifica el alcance con [el informe principal de #143, §13](issue_143_filtro_visual_fc_perfiles.md#13-cierre-controlado-de-rama-y-alcance--28102026): filtro operativo y aislado, FC/colores, dictamen de compatibilidad y estado/procedimiento de episodios. QRS/R-R, transferencia predictiva, episodios implementados y mejoras de AFIB se difieren a futuras issues independientes. No se asignan fechas, nuevas cuotas o aprobaciones científicas.

Estado de la nueva inferencia entrenada: **DEFERRED / NOT_PERFORMED; BLOCKED_WITHOUT_GO**. Ausencia de autorización y de campaña real comprobada. Se conserva el código y la seguridad del diario ya probado; no se añade historial persistente. Checkpoint, normalizador, split, ledger y C142 permanecen intactos. Los 60 forwards no se activan ni consumen. D02/#139/#122 y el falso negativo histórico de 203/10–20 s permanecen explícitos.

La revisión artificial anterior de §10 conserva sus hashes y 44 pruebas. El cierre acredita 508 tests PASS, lint/build PASS y 83+27 escenarios Chrome artificiales PASS, ejecutados secuencialmente bajo límite agregado de 1.536 MiB, con inventario/diff y exclusión de todos los archivos privados. La evidencia de esta versión está en el informe principal §13.2; no se suman a las 493 pruebas históricas como si fuesen casos distintos. Las evidencias originales de lectura de los 36 registros se reutilizan porque lector/catálogo/split no cambiaron; no se reejecutan lecturas de amplitudes para este cierre. No se interpreta el dictamen de ingeniería como medición de eficacia clínica.

**READY_FOR_PR_REVIEW**, pendiente de revisión visual del autor, incluido zoom nativo 200 %, y aceptación final antes del merge. La consulta remota falla por autenticación/404; cualquier URL de PR y estado de checks/mergeabilidad se entregarán solo si se pueden verificar. No se realiza merge ni se cierra #143 en esta intervención.
