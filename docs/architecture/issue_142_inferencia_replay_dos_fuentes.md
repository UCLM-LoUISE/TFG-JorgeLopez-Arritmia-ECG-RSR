# Issue #142 — Servicio integrado y Replay de las dos fuentes

> **Continuidad documental — 29/10/2026.** La historia Git local contiene la integración mediante PR #153, commit `4ae744260ff8bd811dfe79e14754401378d46506`, ancestro de `develop` local. Las indicaciones inferiores de publicación pendiente pertenecen a la propuesta del 27/10; no se atribuye una consulta remota ni cierre de la issue. Se mantienen C real **4/4 parejas equivalentes, 8/8 operaciones consumidas**, aceptación del autor como integración informática y el falso negativo **AFIB→N en 203/10–20 s**. No se repite C ni se reutiliza su cupo. La biblioteca posterior permite lectura local de 36 registros de desarrollo; la nueva demostración FCN es una vía distinta, diferida y bloqueada sin GO. D02 sigue `PENDING_ACADEMIC_SCOPE_RESOLUTION`, #139 `FREEZE_BLOCKED` y #122 `NOT_PERFORMED/BLOCKED`. Véase [estado y pendientes de plataforma](estado_plataforma_ecg_2026-10-29.md); no hay nuevas pruebas ni inferencias en esta actualización.

**Estado vigente — 27/10/2026, cierre propuesto §23:** requisitos técnicos de la DoD original contrastados y acreditados; C real COMPLETED/PASS de equivalencia informática (4/4 parejas, 8/8 consumos), aceptada por el autor con sus limitaciones. Cabecera al 200 %: revisión manual comunicada por el autor, sin ampliar su alcance. Preparada para revisión final y PR normal hacia develop, todavía sin publicación, integración o cierre administrativo. D02 PENDING_ACADEMIC_SCOPE_RESOLUTION, #139 FREEZE_BLOCKED, #122 NOT_PERFORMED/BLOCKED y valor incremental RR pendiente, independientes de esta integración. Las secciones 1–22 son antecedentes cronológicos conservados; no se declara eficacia clínica ni FCN definitiva.

Estado de esta entrega, **26/10/2026**: A, B1 y B2 implementadas y comprobadas con fixtures CPU y navegador real. C: `NOT_PERFORMED / PENDING_SPECIFIC_GO`. **DoD global: PARTIAL**, pendiente de revisión del autor e integración científica real. No se declara la issue terminada ni se concede autorización científica.

## 1. Procedencia, base y alcance

Encargo vigente: `Prompt_Codex_Issue142_Reimplementacion_UI_Arranque.md`, facilitado por el autor el 26/10/2026. Sustituye al intento anterior de #142. El problema de arranque de aquel intento —aplicación habitual sin servicio y demostración en otros puertos— procede de la descripción y capturas del autor; no se ha reconstruido ni auditado su código descartado para atribuirle una causa adicional.

Base local: `9679a6a3fd82bfe1e117fe2b4078b09147d19140`. Rama: `feat/issue-142-inferencia-replay-dos-fuentes`. El árbol y el índice estaban limpios al comenzar. Se verificó la ascendencia de #141 (`09d7329579ab38f4ab8525fb60925094d3c13694`) y la corrección de scrollbar incluida en la base. No quedaban cambios anteriores que retirar o respaldar; no se recuperó la implementación descartada. No se certifica sincronización remota.

Se preservan el consumidor e ingestión de #141, los contratos, las recetas y las fuentes científicas históricas. Los hooks existentes reciben conexiones mínimas para entregar ventanas/reset al cliente nuevo; la visualización sigue siendo una rama paralela, nunca productora de X. No se cambia el contenido RAW ni se introduce filtrado de la señal ADC.

Fuentes consultadas: [#94](issue_94_contrato_senal_procesamiento_inferencia.md), [#104](../ml/issue_104_preparacion_perfiles_ecg.md), [#107](issue_107_replay_fc_localizacion_temporal.md), [#125](../ml/issue_125_replay_mitbih_anotaciones.md), [#139](../ml/issue_139_finalistas_estabilidad_freeze.md), [#141](issue_141_consumidor_analitico.md), [política temporal](temporal_policy_10s_nonoverlap_v1.md), requisitos aplicables de #92/#95/#120 y planificación S10-09. La DoD utilizada es la transcripción del encargo, no una comprobación remota de GitHub.

## 2. Recorridos operativos y reutilización

| Recorrido | Implementación y evidencia |
| --- | --- |
| Referencia artificial | `ReplaySourceControls` → router del backend habitual → `web_replay_bridge` → adaptador auténtico `mitbih_replay` de #125 → fragmentos → `referenceReplay` → consumidor #141 → `inferenceClient` → servicio HTTP → motor fixture → `InferencePanel`. Tests backend, integración frontend, puente Python y Chrome recorren estas piezas. |
| Captura artificial | El mismo catálogo entrega un CSV generado → parser y `useEcgReplay` existentes → ingestión y consumidor #141 → cliente/servicio → abstención de perfil. Chrome comprueba reproducción, expected ausente, gaps y falta de reloj. |
| CSV local/biblioteca | Se conservan los controles y hooks existentes. El CSV local funciona también cuando el servicio no responde. La biblioteca se probó únicamente vacía/aislada; no se abrió la biblioteca personal. |
| MIT-BIH de desarrollo | Catálogo y POST delimitado, autorización del servidor y adaptador auténtico preparados. El selector solo se habilita con permisos válidos. La vía no se ejecutó con amplitudes reales. |
| Modelo FCN real | Registro e inspección de artefactos preparados; no se cargan pesos, no hay forward real ni fallback al fixture. Activación y equivalencia quedan para C. |

El servidor existente monta el router en `/api`; no existe un segundo servidor HTTP de demostración ni una aplicación distinta. El puente Python se invoca bajo demanda, administrado por Node, sin una tercera terminal. Utiliza `.venv-ritmos/bin/python`, NumPy y #125; no importa PyTorch para estos fixtures.

Endpoints implementados:

- `GET /api/inference/capabilities`: transporte, motores, entorno del adaptador, límites y gates separados.
- `GET /api/replay/examples` y `GET /api/replay/examples/:id`: catálogo y datos artificiales.
- `GET /api/replay/development/catalog`: permiso, registros/intervalos permitidos o bloqueos explícitos.
- `POST /api/replay/development/:recordId`: lectura delimitada mediante #125, después de validar la autorización.
- `POST /api/inference/windows`: validación de ventana y resultado técnico/abstención vinculado a su identidad.

## 3. Arranque habitual y pruebas aisladas

Desde la raíz del repositorio, en dos terminales:

```bash
# Terminal 1
cd backend
npm start
```

```bash
# Terminal 2
cd frontend
npm run dev
```

Abrir `http://localhost:5173`. API habitual `http://localhost:4000`. `backend/npm run dev` mantiene su modo watch. Si ya había un backend arrancado con la versión anterior, debe reiniciarse desde su terminal para registrar las rutas nuevas. Recargar Chrome tras actualizar el código. No se necesitan ficheros de ejemplo descargados manualmente ni rutas temporales.

Requisitos existentes: dependencias npm instaladas y `.venv-ritmos` con NumPy para el ejemplo de referencia. No se añadieron dependencias ni cambiaron los scripts o lockfiles. Capacidades informa de la existencia del entorno Python; su presencia no acredita por sí sola todas sus dependencias, cuyos fallos se notifican al cargar la referencia.

`VITE_ECG_API_URL` centraliza capturas, catálogo e inferencia; por defecto es `http://localhost:4000`. Se conserva la configuración WebSocket existente. Backend escucha por defecto en loopback; CORS admite `http://localhost:5173` y `http://127.0.0.1:5173`. Una URL alternativa explícita puede declararse mediante `ECG_FRONTEND_ORIGIN`; no se habilita CORS universal ni se modifica el `.env` privado.

Para probar sin broker ni biblioteca personal, el mismo backend admite:

```bash
cd backend
ECG_ISOLATED_TEST=true npm start
```

Ese perfil evita leer `.env`, conectar MQTT e instanciar el almacén de capturas. La biblioteca responde vacía y las operaciones de captura quedan bloqueadas. Mantiene el mismo router, servicio, adaptadores y frontend.

Los puertos 4000/5173 estaban ocupados por procesos del autor y no se detuvieron. La comprobación automatizada usó los mismos scripts con puertos temporales explícitos:

```bash
# Desde backend/
ECG_ISOLATED_TEST=true ECG_FRONTEND_ORIGIN=http://127.0.0.1:5179 PORT=4109 npm start
# Desde frontend/, en otra terminal
VITE_ECG_API_URL=http://127.0.0.1:4109 VITE_ECG_WS_URL=ws://127.0.0.1:4109/ws/ecg npm run dev -- --host 127.0.0.1 --port 5179 --strictPort
```

Esto verifica el arranque y rutas productivos en aislamiento; no acredita una prueba de MQTT/dispositivo ni una sesión del autor en 4000/5173. Las pruebas HTTP incluyen los orígenes locales permitidos y el rechazo de orígenes ajenos.

## 4. Ejemplos accesibles y procedencia

En **Replay**, elegir **Capturas / CSV** o **MIT-BIH**, pulsar **Probar con datos de ejemplo**, seleccionar y **Cargar ejemplo**. Después, usar **Reproducir** y el transporte habitual. El panel conserva el aviso «Datos artificiales · prueba de integración · sin inferencia clínica». Los ejemplos no se guardan en la biblioteca personal.

| ID | Generación reproducible y resultado esperado |
| --- | --- |
| `reference-201` | 9.000 valores, 25 s, perfil MLII/mV/360 Hz. `value=(i%64)/64-0.5+(floor(i/3600)%2 ? -0.25 : 0.25)`. `[0,10)` → FIXTURE_A; `[10,20)` → FIXTURE_B; `[20,30)` → unavailable por cola incompleta. |
| `reference-202` | Misma fórmula, identidad/época/reloj independientes. Se muestra «Referencia artificial B», no un paciente real. |
| `adc-clean` | 5.000 cuentas ADC, `value=512+(i%80)-40`, reloj original `i*5 ms`. Reproduce sin alterar amplitudes; clasificación no habilitada para ADC y expected ausente. |
| `adc-gap` | Igual, omitiendo índices 2000–2009; conserva el hueco de 50 ms. Ventanas afectadas no aptas; no interpola. |
| `adc-no-clock` | CSV con índice pero sin marcas originales. Visualización posible; reconstrucción analítica no acreditada. |

Los manifiestos se generan desde código versionable y contienen versión, identificación artificial, `clinical_data=false`, receta, cantidad y hashes. Los bundles temporales del puente se crean y eliminan automáticamente: no constituyen una dependencia manual de `/tmp`.

El esquema histórico de #125 exige internamente `dataset_id=mitbih_original` y registros 201/202. El bundle se construye enteramente con números artificiales; el namespace de fuente/época/reloj es `issue142-artificial-reference-v1`, y el manifiesto externo y la UI explicitan su procedencia. No contiene señales de los registros clínicos originales.

Las anotaciones ficticias son un sidecar: N en `[0,3600)`, AFIB en `[3600,7200)` y una transición N/VT en la cola. El consumidor y el alineador existentes conservan expected ausente cuando no corresponde una referencia única elegible. No se usa el sidecar como salida del motor ni como feature. Modificarlo conservando X deja el resultado técnico igual, comprobado por regresión.

Se localizó por nombre el ZIP original disponible en el equipo del autor. No se abrió, extrajo ni inspeccionaron sus amplitudes. `ECG_MITBIH_ZIP_PATH` identifica su ubicación configurada, pero no es permiso ni se transforma en una extracción automática. La ruta real preparada reutiliza el bundle verificado de desarrollo de #125.

## 5. Contrato, artefacto y permisos

Se reutiliza `ecg_signal_inference/1.0.0`. La solicitud vincula generación, request, ejecución, ventana, fuente, época, reloj, canal, soporte y política temporal; identifica además el motor solicitado. El servicio valida hash/consistencia de política, perfil, ticks, continuidad, cantidad, valores finitos y soporte. X se proyecta explícitamente desde amplitudes. El predictor recibe solamente una copia de ese vector, nunca expected, anotaciones, grupos ni identidades de registro.

El fixture está registrado como `fixture-v1/1.0.0`, regla `mean(X)>=0 ? FIXTURE_A : FIXTURE_B`, sin scores ni confianza clínica. El servidor coteja la fuente, procedencia, muestras y soporte con su bundle artificial reconocido. Un booleano `isFixture` del cliente no autoriza datos reales. FCN bloqueada no se sustituye por el fixture.

Se conservan `available/unavailable` y los reason codes de #94. Red, timeout, saturación o permiso añaden detalle específico; la indisponibilidad nunca se convierte en N. Las referencias artificiales y salidas técnicas aparecen en campos diferentes del panel.

Registro FCN, transcrito de las evidencias documentales de #139, sin abrir sus pesos:

| Campo | Identidad |
| --- | --- |
| Artefacto | `issue123_fcn_screening_01`, FCN-Wang seed 42, checkpoint época 14; `NO_REFIT_THIS_VERSION` |
| Checkpoint SHA-256 | `ec14c35675bf5ebd5200d21bdc93820a1e3b1f28b2a557a86f867bdd431cfff5` |
| Transform SHA-256 | `57fb8b4f120fe290ddb1f3198dd875ed2960c7d9862780c2d8cb2c2b710fb4d4` |
| Executed config SHA-256 | `860668abf62374acaf857366ee8658decdb2193c390f9841cdb7e61a0de91ef2` |
| Política referenciada | `rhythm_nonoverlap_10s/1.0.0/sha256:00180f34060389cfcbe3243b803bf1de63f49a80626803687960c61deaf4d731` |

`validateArtifact` prepara la frontera de carga: permiso para cargar, manifiesto aprobado y hash propio, versión, hashes separados de checkpoint/configuración/transformación, MLII/mV/360 Hz, shape `(1,3600,1)`, clases `[N,AFIB]` y política temporal. Para artefactos reales coteja también la identidad seleccionada. Se probó con buffers artificiales seguros. No deserializa tensores ni habilita todavía un worker de inferencia real.

La lectura real requiere `ECG_REPLAY_AUTHORIZATION`, fichero local del operador, nunca ruta enviada por el navegador. Debe declarar `approved`, operación `replay_development`, autor, ID, caducidad, hash de build y registros con split/start/end. El servicio valida pertenencia a train/validation, límites enteros, intervalo autorizado y máximo 9.000 muestras por carga; #125 vuelve a comprobar las guardas. Identidades de test, rutas arbitrarias y cambios de autorización se deniegan sin leer el test.

El Replay web actual exige un prefijo autorizado desde origen cero para acreditar reconstrucción; un permiso que comience más tarde recibe `reference_prefix_required`, no una reconstrucción inventada. El permiso de lectura no autoriza inferencia. Revocación/caducidad se comprueba antes y después de la lectura, y no se conservan amplitudes privadas en la caché de ejemplos.

## 6. I/O, asincronía y límites

El puente llama a `read_chunk` de #125 en páginas acotadas (tres para la referencia artificial de 9.000 muestras). No vuelve a abrir/verificar el registro por cada frame o lote 1/10/32 del navegador. Las pruebas con contadores verifican reutilización y expiración, no rendimiento clínico ni benchmarks.

Caché exclusiva de referencias artificiales: máximo dos entradas, TTL 60 s, hasta 4 MiB serializados por respuesta (hasta 8 MiB de payload cacheado; no es una cota del RSS de Node). Su clave incluye ID y hashes del código/adaptador/perfil. Se vuelve a cotejar el registro y la identidad del productor en cada acceso lógico. Una sola operación de puente simultánea; 20 s de timeout, stdout acotado y proceso terminado al exceder límites. La lectura de desarrollo no usa esta caché.

Cliente: una petición en vuelo, hasta ocho pendientes, timeout HTTP de 8 s, historial máximo 30 resultados y deduplicación acotada. La saturación queda visible; no usa señal decimada ni reintenta automáticamente. Un fallo de transporte vacía las pendientes con indisponibilidad explícita; la recuperación se solicita con **Reconectar**.

La respuesta debe coincidir en generación/request, motor/version/hash y todos los campos de ventana/fuente/época/reloj/soporte. Cambio de fuente, registro, modelo, seek, reinicio o desmontaje invalida la ejecución anterior. Una respuesta tardía no puede sobrescribir la nueva selección. Los callbacks de hooks inactivos tampoco reinician la cola activa.

Pausa detiene la creación de ventanas; una respuesta ya en vuelo puede completar el intervalo si sigue vigente. Volver de Directo a Replay conserva el cursor sin avance oculto y reconstruye el prefijo artificial con límites de cola/historial. La política de reconstrucción no autoriza recalcular inferencias reales históricas en C. El EOF se conserva y `source_start` se entrega una vez, no en cada fragmento de reproducción. Zoom, escala y cuadrícula no alteran soporte ni resultados.

## 7. Cambios visibles y revisión de Chrome

- Se conserva el encabezado; «Replay CSV» pasa a **Replay**. La selección secundaria **Capturas / CSV — MIT-BIH** y el acceso a ejemplos quedan dentro de Replay.
- El panel lateral muestra intervalos de 10 s, referencia, salida técnica o motivo de indisponibilidad. Detalles de identidad y cola están bajo expansión/Información técnica. Servicio disponible y modelo real pendiente son estados distintos.
- Referencia utiliza mV y reloj del registro; ADC conserva cuentas crudas. La ventana visual 5/8/10/20 s sigue siendo independiente de los intervalos analíticos. Pulso y marcadores R? se muestran no aplicables para MLII.
- Se conservan temas, captura, biblioteca, pantalla completa y diálogos. En anchuras intermedias el transporte ocupa una fila propia para evitar solapamiento con el cursor/velocidad. El ajuste no elimina controles.
- La corrección de scrollbar única permanece. No se declara una certificación de accesibilidad; se comprobaron foco dentro del diálogo, Escape, etiquetas y controles visibles.

Guion manual pendiente del autor, en su Chrome y aplicación habitual:

1. Reiniciar backend actualizado y frontend; abrir `http://localhost:5173`. Debe aparecer «Servicio disponible · modelo real pendiente de autorización».
2. **Replay → MIT-BIH → Probar con datos de ejemplo → Referencia artificial A → Cargar ejemplo → Reproducir**. Puede usar 2×. Ver N ficticia frente a FIXTURE_A en `[0,10)` y AFIB ficticia frente a FIXTURE_B en `[10,20)`; son conceptos separados.
3. Ir al final: la cola `[20,30)` muestra ventana incompleta y conserva los dos resultados anteriores. Pausar, retroceder, reiniciar y cambiar a referencia B; no deben aparecer resultados del reloj anterior.
4. **Capturas / CSV → Probar con datos de ejemplo → Captura artificial · ADC**. Ver cuentas ADC y clasificación no habilitada para ese perfil, con referencia ausente. Probar también hueco temporal y reloj ausente.
5. Seleccionar FCN real: ver autorización pendiente, sin una predicción sustitutiva. Comprobar temas, tamaños, Información técnica y Capturas; una sola zona de scroll por diálogo.
6. Si se desea comprobar red, detener únicamente el backend propio desde su terminal: Replay local debe seguir disponible y la UI debe ofrecer diagnóstico/Reconectar. Reiniciarlo y pulsar **Reconectar**.

## 8. Pruebas actuales y procedencia

Entorno observado: Node `v22.23.4`, npm `10.9.9`, Python `3.12.3`, Chrome headless `156.0.8078.47`, en Linux. Sin nuevas dependencias. Todas las pruebas de datos utilizaron fixtures artificiales CPU; ningún modelo científico, CUDA, amplitud protegida ni test reservado.

| Suite/comprobación | Resultado de esta versión |
| --- | --- |
| `npm --prefix frontend test` | **152 PASS**, sin fallos/omisiones: 133 regresiones existentes y 19 nuevas. Incluye hooks productivos y recorrido #125→Replay fragmentado→#141→servicio. |
| `node --test backend/test/*.test.js` | **37 PASS**: siete de capturas y 30 de investigación. La última corrección del cargador reejecutó las 30 afectadas; no se suma otra vez ese resultado. |
| `.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p test_web_replay_bridge.py -v` | **6 PASS**, puente nuevo con adaptador real y bundle artificial. |
| `PYTHONDONTWRITEBYTECODE=1 .venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p test_analytical_consumer_bridge.py -v` | **6 PASS**, regresiones #125/#141 reejecutadas. |
| `npm --prefix frontend run lint` | PASS, sin advertencias tras la limpieza final del script CDP. |
| `npm --prefix frontend run build` | PASS. |
| `git diff --check` | PASS; índice sin cambios staged. |
| Chrome, `frontend/scripts/checkIssue142Browser.mjs` | **14 escenarios PASS**, cero excepciones JavaScript registradas. Routers y servicio HTTP reales, motor artificial. |

Escenarios de Chrome: capacidades/aislamiento; referencia desde controles visibles hasta resultado HTTP; pausa/velocidades; seek/EOF/reinicio; reloj independiente y modelo bloqueado; ADC/expected ausente; cambios entre fuentes y Directo; gap/reloj ausente; CSV inválido y recuperación; fallo de transporte/Reconectar; respuesta HTTP tardía descartada; carga CSV cancelada; invariancia ante controles visuales; temas/responsive/diálogos.

En escenarios negativos se bloqueó transporte por CDP o se retuvo la respuesta HTTP real para retrasarla. No se devolvieron predicciones enlatadas para simular el recorrido exitoso. Se verificó ausencia de solapamiento de controles/overflow horizontal en **1649×928, 1440×900, 1366×768, 820×720 y 390×844**, en claro y oscuro. Revisión visual final realizada sobre capturas reales; revisión del autor todavía pendiente.

Durante el desarrollo se corrigieron defectos reproducidos de referencia, estado de carga, correlación y layout, incluidos repetición de `source_start`, invalidación por hooks inactivos, reemplazo cancelado, reconocimiento de rutas HTTP antiguas y solapamiento del transporte. Los resultados de esta tabla corresponden a la versión corregida. No se importan los conteos del intento descartado ni se suman reejecuciones.

Reproducción del E2E: arrancar los dos servidores aislados anteriores y Chrome con un perfil temporal separado y puerto CDP 9448; no apuntar el script al backend del dispositivo.

```bash
google-chrome --headless=new --disable-gpu --no-first-run --no-default-browser-check --disable-background-networking --user-data-dir=/tmp/issue142-review-chrome --remote-debugging-port=9448 about:blank
# Desde la raíz, con los servidores de prueba ya arrancados:
node frontend/scripts/checkIssue142Browser.mjs --ui=http://127.0.0.1:5179 --api=http://127.0.0.1:4109 --cdp=http://127.0.0.1:9448 --output=/tmp/issue142-review-evidence
```

Evidencia local de esta entrega: `/tmp/issue142-fresh-evidence/browser-results.json`, capturas `reference-{dark,light}-{1649,1440,1366,820,390}.png`, `adc-dark-1649.png`, logs frontend/puente histórico e inventarios de integridad. Las capturas baseline son antecedentes diferenciados. Las salidas de las herramientas registran las ejecuciones backend/puente nuevo; no se afirma que exista un log separado de esas suites. El parche completo y el inventario final se entregan en esa carpeta sin staging. Los artefactos de revisión son temporales, no necesarios para usar los ejemplos, cuya receta permanece en código.

## 9. Inventario de implementación

Modificados (15):

```text
backend/src/config/env.js
backend/src/server.js
frontend/src/App.jsx
frontend/src/components/AppHeader.jsx
frontend/src/components/DataSourceControls.jsx
frontend/src/components/EcgMonitor.jsx
frontend/src/components/EcgToolbar.jsx
frontend/src/components/StatusPanel.jsx
frontend/src/components/TechnicalPanel.jsx
frontend/src/hooks/useEcgCapture.js
frontend/src/hooks/useEcgReplay.js
frontend/src/hooks/useEcgWebSocket.js
frontend/src/lib/ecgCaptureSelection.test.js
frontend/src/lib/runTests.js
frontend/src/styles/app.css
```

Nuevos (16):

```text
backend/src/research/artifactRegistry.js
backend/src/research/researchRouter.js
backend/src/research/researchService.js
backend/test/research.test.js
docs/architecture/issue_142_inferencia_replay_dos_fuentes.md
frontend/scripts/checkIssue142Browser.mjs
frontend/src/components/InferencePanel.jsx
frontend/src/components/ReplaySourceControls.jsx
frontend/src/hooks/useInferenceService.js
frontend/src/hooks/useReferenceReplay.js
frontend/src/lib/apiConfig.js
frontend/src/lib/inferenceClient.js
frontend/src/lib/inferenceClient.test.js
frontend/src/lib/referenceReplay.js
ml/src/rhythm/web_replay_bridge.py
ml/tests/test_web_replay_bridge.py
```

Total: **31 archivos**, incluidos los no rastreados. La cuenta final se verifica mediante inventario de Git. No hay archivos borrados ni paquetes/lockfiles alterados.

## 10. Integridad y presupuesto

Se compararon 94 archivos contra el inventario previo: fuentes/configuraciones científicas rastreadas, firmware, siete documentos contractuales y ledger. **94/94 idénticos**. Se preservan los núcleos `analyticalConsumer` y `ecgIngestion`. Esta comprobación no equivale a abrir/verificar todos los datos o checkpoints privados, que permanecieron fuera del alcance.

Ledger: `ml/reports/rhythm_v1/sprint09/attempts.json`, **66 eventos, cero activos**; SHA-256 `567184660bd6aefe02699ab07ab116a2ddc301a7c3428e93a0978fd697d592ae`. Lectura e integridad estructural, sin nuevas reservas ni recarga de artefactos experimentales históricos.

Presupuesto intacto: fits 17/36, screenings 8/9, smokes 7/11, retries 0/2, QRS 1/2, repeticiones de finalistas 2/4, controles por sujetos 5/10, refits 0/2. **Consumo nuevo: cero.** No se modificaron autorizaciones, recetas, resultados o memoria académica.

## 11. DoD y decisiones pendientes

| Fase/obligación | Estado y evidencia | Límite pendiente |
| --- | --- | --- |
| A: servicio integrado | `IMPLEMENTED / TESTED_CPU_FIXTURE / TESTED_BROWSER_FIXTURE`; router habitual, validación, motor reemplazable y registro real bloqueado. | Carga y ejecución real no realizadas. |
| B1: Replay de referencia | `IMPLEMENTED / TESTED_CPU_FIXTURE / TESTED_BROWSER_FIXTURE`; selección visible, #125→#141→HTTP, anotaciones/tiempos y estados. | Desarrollo real requiere permiso y fuentes delimitadas. |
| B2: Capturas/CSV | `IMPLEMENTED / TESTED_CPU_FIXTURE / TESTED_BROWSER_FIXTURE`; parser y controles existentes, expected ausente y abstenciones. | No acredita compatibilidad clínica ADC ni prueba de la biblioteca privada. |
| C: equivalencia offline/web real | `NOT_PERFORMED / PENDING_SPECIFIC_GO`. | Gates científicos, activación controlada del motor y comparación real. |
| Servicio y dos Replay integrados | Comprobados en aplicación productiva con fixtures; no una UI separada. | Integración real completa pendiente. |
| Matriz E2E/equivalencia | Matriz técnica ejecutada; igualdad de identidades/soportes/resultados artificiales. | No sustituye tolerancias/equivalencia del artefacto FCN real. |
| Anotaciones separadas y errores | PASS técnico; sin fuga de expected, sin N por ausencia, errores diferenciados. | No implica acierto diagnóstico. |
| Aceptación final | Entrega revisable, sin staging ni publicaciones. | Revisión visual/técnica del autor y C antes de DoD integral. |

Gates concretos para C, por resolver separadamente antes de ejecutar:

1. Resolver la aprobación aplicable del manifiesto/artefacto de #139 y de la política temporal. Las fuentes actuales conservan `FREEZE_BLOCKED` y `SPECIFIED_PENDING_AUTHOR_REVIEW`; la decisión de alcance de #122 ya está documentada y no se presenta como ausente.
2. Identificar registros/IDs e intervalos de desarrollo y autorizar su lectura/Replay. Test excluido también del catálogo. El ZIP existente no concede permiso.
3. GO específico para carga y ejecución del artefacto elegido, con código, dispositivo, preparación, ventanas y presupuesto/registro de inferencias. Implementar/activar el cargador y worker reales tras esa decisión; no basta cambiar un booleano del frontend.
4. Fijar antes de observar resultados las tolerancias numéricas y el protocolo de equivalencia offline/web: mismas X, preparación, soporte, clases/scores/abstenciones. Separar carga, I/O, preparación, residente y E2E, sin speedups entre fronteras diferentes.
5. Para ADC: estudio S10-09 **A2** y permiso específico; A1 y la abstención actual no habilitan su inferencia. Esto no bloquea las pruebas artificiales ni exige abrir #140/test.

El resultado global sigue siendo **PARTIAL**. No se cambia la selección científica ni se autorizan refinamientos, refits o campañas.

## 12. Planificación y parada

Reserva original #142: 10 h humanas del Sprint 10 (20–25/10/2026); antecedente integral 8–12 h, no sumable como reserva nueva. Trabajo de esta intervención fechado **26/10/2026**. Horas humanas reales: **NO_REPORTADAS**. Duración de procesos y sesiones no se convierte en dedicación humana.

No se amplía retrospectivamente Sprint 10, no se traslada trabajo automáticamente a Sprint 11 y no se cambia Estimate. La inferencia real y la aceptación integral quedan pendientes de decisiones explícitas. Esta entrega se detiene después de implementación, pruebas y documentación, sin staging, commit, push, PR, merge o cierre.

## 13. Adenda — correcciones focalizadas de seek y modo (26/10/2026)

Autoridad: `Prompt_Codex_Issue142_Correcciones_Seek_Modo.md`, facilitado por el autor. Los apartados anteriores conservan los antecedentes de la primera entrega; sus 152 pruebas frontend y 14 escenarios de navegador no cubrían seek durante reproducción ni la idempotencia del botón del modo activo. No constituían aceptación integral de A/B. Los dos defectos se reprodujeron en la versión local antes de corregirlos; se conserva **DoD global PARTIAL**, C `NOT_PERFORMED / PENDING_SPECIFIC_GO`, pendiente de revisión del autor.

### 13.1 Base e identidades de procedencia

La rama y HEAD siguen siendo `feat/issue-142-inferencia-replay-dos-fuentes` y `9679a6a3fd82bfe1e117fe2b4078b09147d19140`. Los 31 archivos de la entrega sin commit se inventariaron y copiaron con SHA-256 a `/tmp/issue142-seek-mode-review/before` antes de modificar nada. No se descartó trabajo ni se consultó el remoto.

Los cuatro hashes comunicados por la revisión independiente coincidían exactamente con los fuentes locales:

| Fuente | SHA-256 anterior | SHA-256 posterior |
| --- | --- | --- |
| `frontend/src/App.jsx` | `7fab9103fda70c0a092c4c5253de7f5ce9f1f87b7f2059e1506d9028bdd8e461` | `ce50dcb52e45604828e0a8766a76ec0286805ee7ac34ac979b16495b60247f15` |
| `frontend/src/hooks/useReferenceReplay.js` | `9d03fab924cc99cbfa9df0d1b6d262f39caf703d9b73d3270482cb1e113737a8` | `d680fd4747fda42af6d3dc460ae7389b510c1dbf6dc31cddc6a5cb105fab49d8` |
| `frontend/src/styles/app.css` | `e8b10c040fbb69675a6b5b1d391aff294f4529c8f07c4061176c86a83d7d0849` | Sin cambios respecto a ese hash. |
| `frontend/src/lib/inferenceClient.js` | `9cdb78f9709b52dcc4a760a88c3d055ed6044892db6038b82118dafe3ec6a6d1` | Sin cambios respecto a ese hash. |

### 13.2 H142-01 — reanclaje al desplazar una referencia en marcha

**Causa demostrada:** el callback RAF capturaba `start` y `anchor` al entrar en `playing`. Seek cambiaba el controlador y cursor, pero, si status/speed/enabled no cambiaban, el efecto conservaba el origen anterior. Las regresiones ejecutaron el hook, el controlador, el consumidor y el cliente productivos con scheduler/RAF y HTTP artificiales; el bundle se generó mediante el adaptador auténtico #125. No se confunden esas pruebas con React DOM.

**Corrección mínima:** una referencia mutable conserva el reloj de reproducción. Seek actualiza inmediatamente su posición y anclaje monotónico; el siguiente RAF lee ese anclaje actualizado. Cleanup e identidad del reloj descartan callbacks de efectos anteriores. No se añade `currentTimeMs` a las dependencias ni se reinicia el efecto por frame. Se conserva la llamada original a `controller.seek`, que reconstruye el consumidor e invalida primero la generación de inferencia.

| Acción desde 12 s a 1× | Antes: siguiente frame a +16 ms | Después: siguiente frame a +16 ms |
| --- | --- | --- |
| Seek a 5 s | 12.016 ms | 5.016 ms |
| Seek a 18 s | 12.016 ms | 18.016 ms |
| Retroceder 5 s | 12.016 ms | 7.016 ms |

La batería nueva de nueve casos falló antes del parche y pasa después. Incluye seeks hacia atrás/adelante a 0,5×/1×/2×, ±5 s, varios seeks consecutivos, pausa, cambio de velocidad/callback antiguo, reinicio y EOF. El caso con cliente real retiene una respuesta de la generación anterior, reconstruye, confirma su descarte y comprueba ausencia de ventanas/resultados duplicados en el siguiente frame.

### 13.3 H142-02 — seleccionar de nuevo el modo activo

**Causa demostrada:** `handleDataSourceModeChange` invalidaba cargas y ejecutaba reset aunque `nextMode` coincidiese con `dataSourceMode`. AppHeader permite legítimamente pulsar ese botón.

**Corrección mínima:** guardia inicial `if (nextMode === dataSourceMode) return;`, antes de invalidar selección, transporte o inferencia. Los cambios reales conservan las guardas de captura activa y sus efectos anteriores. Reiniciar continúa siendo la acción destructiva explícita. No se ocultaron botones ni se cambió su presentación.

La reproducción inicial con App y AppHeader productivos, hooks y cliente real dio seis fallos en siete casos; el control positivo de cambio real ya pasaba. Tras la corrección, la batería final ampliada da nueve PASS: reproducción, pausa, EOF, resultados/generación, inferencia pendiente, carga de ejemplo pendiente, carga de captura/CSV pendiente, Directo ya activo, cambio real con respuesta tardía y Reiniciar explícito. Algunos casos agrupan obligaciones relacionadas; no se suman las reejecuciones.

### 13.4 Verificación de la versión corregida

| Comprobación ejecutada nuevamente | Resultado |
| --- | --- |
| `npm --prefix frontend test` | **170 PASS**, sin fallos, cancelaciones u omisiones: 152 anteriores más nueve del reloj y nueve de App/modo. |
| `ECG_ISOLATED_TEST=true node --test backend/test/*.test.js` | **37 PASS**. |
| Puente `test_web_replay_bridge.py`, comando de §8 | **6 PASS**. |
| Puente `test_analytical_consumer_bridge.py`, comando de §8 | **6 PASS**. |
| Lint / build | PASS, sin errores ni advertencias de lint en la versión final. |
| Script Chrome productivo, mismo comando de §8 y nueva carpeta de salida | **17 escenarios PASS**: 14 regresiones anteriores y tres nuevos escenarios agrupados; cero excepciones JavaScript registradas. |
| `git diff --check` y comprobación de archivos nuevos | PASS; índice vacío. |

Chrome verificó seek durante reproducción aproximadamente de 12 s a 5/18 s, ±5 s, pausa/reanudación y EOF; Replay activo en reproducción, pausa y EOF; Replay activo con respuesta HTTP real retenida; Directo activo y cambios reales entre modos. Los resultados y la generación se conservaron en la selección repetida y se invalidaron ante cambios reales. El transporte exitoso no se sustituyó por resultados enlatados. Las tolerancias de cursor en navegador contemplan el tiempo real transcurrido entre acciones; la prueba CPU verifica exactamente el siguiente frame de 16 ms.

Se reejecutaron claro/oscuro, cinco tamaños, foco/Escape y scrollbar única. **CSS intacto** respecto a la entrega revisada. Entorno de esta intervención: Node `v22.23.4`, Chrome `156.0.8078.47`. El Node `v22.16.0` del hallazgo original pertenece al auditor externo y no se atribuye a esta ejecución.

Se usaron otra vez `npm start` y `npm run dev` productivos en aislamiento, API 4109/UI 5179, para no detener los servidores del autor en 4000/5173. No se conectó MQTT ni biblioteca privada. El arranque manual habitual de §3 conserva 4000/5173. Evidencias de esta intervención: `/tmp/issue142-seek-mode-review/`, incluidos logs antes/después, suites, `browser/browser-results.json`, capturas reales y diff incremental.

### 13.5 Inventario incremental, integridad y revisión pendiente

Esta intervención cambia exclusivamente siete rutas respecto a la entrega recibida:

```text
frontend/src/App.jsx
frontend/src/hooks/useReferenceReplay.js
frontend/src/lib/referenceReplayClock.test.js                 (nuevo)
frontend/src/lib/issue142Mode.test.js                         (nuevo)
frontend/src/lib/runTests.js
frontend/scripts/checkIssue142Browser.mjs
docs/architecture/issue_142_inferencia_replay_dos_fuentes.md
```

Se conservan los demás archivos de la entrega. El total frente a HEAD pasa de 31 a 33 archivos por los dos tests nuevos; ese total no representa 33 cambios nuevos de esta corrección. El inventario y parche incrementales incluyen los archivos sin seguimiento, sin usar staging.

Se verificaron nuevamente los 94 archivos del alcance protegido: 86 fuentes/configuraciones científicas y archivos de firmware más siete contratos versionados, cotejados con HEAD, y el ledger cotejado con su hash comunicado. El ledger conserva 66 eventos, cero activos y SHA-256 `567184660bd6aefe02699ab07ab116a2ddc301a7c3428e93a0978fd697d592ae`. Consumo adicional cero. No se cambiaron contratos, política temporal, muestras, stride, datos, modelos, permisos, firmware o la scrollbar. Sin inferencia real, CUDA o acceso a test.

Dictamen: **H142-01/H142-02 corregidos y comprobados técnicamente; entrega preparada para revisión del autor**. Los PASS A/B se limitan a fixtures y navegador técnico. No se acepta la DoD en nombre del autor, no se activa C y #142 sigue `PARTIAL`.

Comprobación manual mínima, sin repetir #141:

1. En la aplicación habitual, recargar Chrome. **Replay → MIT-BIH → Probar con datos de ejemplo → Referencia artificial A → Cargar ejemplo**. Reproducir a 1× hasta unos 12 s y desplazar a 5 s y después a 18 s sin pausar. Debe continuar desde cada posición elegida.
2. Usar ±5 s mientras reproduce; pausar/reanudar y llegar al final. Pulsar **Replay** mientras reproduce, en pausa y al final: no debe borrar resultados, cambiar cursor ni reiniciar.
3. Cambiar realmente a **Directo** y volver a **Replay**: se invalida el contexto anterior y el Replay conserva el comportamiento de restauración previsto. **Reiniciar** sigue limpiando explícitamente los resultados.

No hubo staging, commit, push, PR, merge ni cambios remotos. Esta corrección no amplía Sprint 10 ni atribuye horas humanas nuevas; `NO_REPORTADAS` se conserva.

## 14. Adenda de interfaz y preparación de cierre — 26/10/2026

### 14.1 Encargo, base e inventario

Se ejecuta el encargo `Prompt_Codex_Issue142_UX_Profesional_y_Plan_Cierre.md` aportado por el autor. Es una mejora incremental de presentación e interacción con ejemplos artificiales. No constituye aceptación de la DoD ni permiso para la fase C.

La inspección inicial encontró la rama `feat/issue-142-inferencia-replay-dos-fuentes`, **HEAD `9e2e537eefdb73605baba893be0a6b3df1891c8f`**, árbol e índice limpios. El commit ya existente incluye las 33 rutas de la entrega anterior y desciende de `9679a6a3fd82bfe1e117fe2b4078b09147d19140`; esta intervención no lo creó ni verificó su publicación remota. Se tomó inventario SHA-256 y copia de esas 33 rutas antes de editar. Se preservan #141, la corrección de scrollbar y H142-01/H142-02; los núcleos analíticos, cliente de inferencia y reloj de Replay no cambian.

Evidencias auxiliares de esta intervención: `/tmp/issue142-ux-review/`. Incluye `before-inventory.json`, copias `before/`, capturas `before-screens/`, logs, capturas finales, inventario y diff incremental. Los PNG y logs no son dependencias de ejecución ni se incorporan al producto. El inventario final externo identifica también el informe sin insertar su propio hash circularmente.

La reserva histórica de #142 fue de 10 h previstas dentro del 20–25/10/2026; el antecedente 8–12 h no se suma. Esta revisión se fecha el 26/10/2026. Horas humanas efectivas: **NO_REPORTADAS**. No se amplía automáticamente Sprint 10 ni se traslada trabajo a Sprint 11.

### 14.2 Hallazgos, cambios y límites

| Hallazgo | Cambio implementado | Evidencia | Límite |
| --- | --- | --- | --- |
| JSON y ventana canónica en el lateral; JSON de permisos en ejemplos | Proyección de presentación y ficha estructurada dentro de Información técnica; catálogo humano | Tests de proyección/SSR y Chrome, sin `<pre>` en lateral/catálogo | Las identidades originales siguen internas; no se acortan para correlación |
| Fuente artificial confundida con salida artificial y permiso del modelo | Servicio, fuente, análisis y resultado se derivan separadamente | Estados artificial+simulador, artificial+FCN bloqueada, ADC, servicio caído | Transporte disponible no acredita un modelo cargado |
| Actualización de lista borra selección y mezcla errores de los catálogos | Consultas independientes, selección estable, ausencia comunicada, validación HTTP/formato y cancelación | 20 pruebas CPU del componente y recorrido de Chrome | El catálogo contiene metadata; cargar datos exige otra acción |
| Texto pequeño y palabras partidas | Tipografía de resultados 15 px y secundaria 14 px, fichas apiladas, palabras corrientes sin ruptura arbitraria | Medidas de viewport y capturas en ambos temas | No equivale a estudio de usabilidad con población representativa |
| Ambigüedad de controles visuales | «Ventana visible» y «Limpiar vista», ayudas explícitas | Regresión App conserva numéricamente solicitudes, estado analítico y resultados | Limpiar solo vacía el buffer gráfico; no elimina datos ni resultados |
| Desbordamiento observado a 320 px | Distribución flexible de metadata del transporte y margen nativo del range corregido | Chrome verifica anchura y solapamientos | El gráfico bidimensional se evalúa aparte del texto y los controles |
| Escape de foco al ciclar Tab en un diálogo | Ciclo Tab/Shift+Tab en los extremos y retorno al botón de apertura | Chrome reproduce antes y verifica después | No se cambia Replay ni el control de permisos |
| Trazabilidad extensa | Huellas SHA-256 abreviadas visualmente, completas en ficha copiable acotada | Tests de privacidad, copia y no mutación | La ficha no exporta X, señales, rutas, objetos anidados ni IDs personales en claro |

La ficha copia un esquema explícito de metadata, de máximo 4.096 caracteres, con modelo/versión/hash, soporte, códigos, huellas de fuente/época/reloj/ejecución/ventana/políticas y contadores. No serializa objetos arbitrarios. El valor completo de cada huella queda accesible en la ficha; los IDs originales se conservan internamente. Abrirla o copiarla no altera el motor ni dispara inferencias.

El reconocimiento de ejemplos en la proyección reutiliza una caché débil por objeto para evitar recalcular el hash del mismo CSV en cada refresco visual. Cambios de CSV, procedencia o identidad invalidan esa caché. No es una autoridad ni reemplaza las validaciones del cliente o del servidor.

### 14.3 Estados y vocabulario de la vista de trabajo

| Situación | Presentación |
| --- | --- |
| Consulta de capacidades pendiente | Comprobando disponibilidad; todavía no confirma permisos |
| Servicio disponible | Servicio de análisis disponible, independiente de modelo/perfil |
| Error de conexión | No se puede conectar; Reintentar conexión; CSV local sigue disponible |
| Directo vacío | Esperando señal del dispositivo |
| Replay vacío | Selecciona una captura o referencia; controles concretos CSV, Capturas o ejemplos |
| Referencia artificial + simulador | Prueba de integración; Resultado de prueba A/B; referencia ficticia en campo separado |
| Referencia artificial + FCN bloqueada | Datos de ejemplo · modelo real no habilitado; sin salida sustitutiva del simulador |
| Captura ADC | Clasificación no habilitada para estas capturas; sin anotación de referencia |
| Gap / reloj no acreditado | Intervalo no clasificable por falta de datos / tiempo original no verificable |
| Cola EOF incompleta | Conserva 20,00–30,00 s; final a 25,00 s solo cuando lo acredita el estado original coincidente |
| Anotaciones ausentes, incompletas o no únicas | Motivos distintos; ninguna ausencia se interpreta como N |
| Timeout / cola llena / identidad discordante | Indisponibilidad explícita; respuestas obsoletas no se reasignan |

«N» y «AFIB» son clases de ritmo, no clases AAMI de latidos. Las anotaciones reales se describen como ritmo normal anotado o fibrilación auricular; N no demuestra ausencia de otras alteraciones. En ejemplos toda etiqueta de referencia se identifica como ficticia. FIXTURE_A/B siguen siendo códigos técnicos, sin sensibilidad, precisión ni confianza clínica inventadas.

Se muestran los tres últimos resultados **por llegada**, conservando el tiempo original de cada uno; el historial mantiene su límite de 30 entradas y una expansión acotada. Las tarjetas no reciben foco automático. Los tiempos requieren ticks enteros y frecuencia temporal válida; no existe fallback inventado a 1.000 ticks/s. La explicación de EOF coteja fuente, época, reloj, ejecución, escala y frontera original; nunca usa cantidad/frecuencia nominal ADC.

**Actualizar lista** consulta únicamente metadata de ejemplos y, en referencia, disponibilidad de registros autorizados. Conserva la selección si existe; si desaparece pide elegir de nuevo y no carga otro ejemplo. **Reintentar** se ofrece tras un error de consulta. Ninguno reinicia Replay, carga amplitudes, selecciona el simulador ni otorga permisos. Un fallo exclusivo de desarrollo deja utilizable el catálogo artificial verificado. Cerrar el diálogo cancela consultas/cargas pendientes; cambiar de fuente o desmontar invalida respuestas antiguas. La carga de un ejemplo conserva el análisis seleccionado. «Usar simulador con este ejemplo» requiere una elección explícita y una referencia artificial reconocida.

### 14.4 Verificación actual y matriz A/B/C

Las cifras de §13 son antecedentes. Esta ronda ejecuta las suites del producto con fixtures artificiales CPU y servicios locales aislados. Los éxitos HTTP de Chrome utilizan el router, adaptador, consumidor y motor artificial productivos. Los fallos inyectados se identifican como pruebas negativas; no se fabrican respuestas positivas para acreditar integración.

| Capa | Resultado de esta ronda | Procedencia |
| --- | --- | --- |
| Frontend | 210 PASS, cero fallos/omisiones | `npm --prefix frontend test`: incluye 19 proyecciones/SSR, 20 catálogo, nueva regresión numérica App y las anteriores |
| Backend | 37 PASS | `ECG_ISOLATED_TEST=true node --test backend/test/*.test.js` |
| Puente web | 6 PASS | Python unittest `test_web_replay_bridge.py`, artificial CPU |
| Puente #125/#141 | 6 PASS | Python unittest `test_analytical_consumer_bridge.py`, artificial CPU |
| Regresiones Chrome | 17 PASS | `checkIssue142Browser.mjs`; conserva H142-01/H142-02 y verifica 201/202 contra binding HTTP |
| UX Chrome y accesibilidad medida | 12 PASS; límites y mediciones en §14.7 | `checkIssue142UxBrowser.mjs`; mediciones y capturas auxiliares |
| Lint / build / whitespace | PASS | Sin nuevas dependencias ni cambios de lockfiles |
| Revisión de esta UI por el autor | PENDING_AUTHOR_REVIEW | No se atribuye PASS_AUTHOR_ATTESTED |

Comandos Python: `PYTHONDONTWRITEBYTECODE=1 .venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p test_web_replay_bridge.py -v` y el mismo comando con `test_analytical_consumer_bridge.py`. Lint/build: `npm --prefix frontend run lint` y `npm --prefix frontend run build`. Whitespace: `git diff --check`, incluyendo comprobación de archivos nuevos. Los dos scripts Chrome aceptan `--ui=http://127.0.0.1:5179 --api=http://127.0.0.1:4109 --cdp=http://127.0.0.1:9448 --output=...` y exigen backend aislado. Estos puertos son de prueba, no un tercer producto ni un requisito de arranque del autor.

| Alcance | Implementación | Verificación y pendiente |
| --- | --- | --- |
| A: servicio/contratos y vista de resultados | IMPLEMENTED para integración artificial | TESTED_CPU / TESTED_BROWSER; loader real todavía pendiente |
| B1: Replay de referencia | IMPLEMENTED, ejemplo #125 → #141 → HTTP → UI | TESTED_CPU / TESTED_BROWSER; lectura real no ejecutada |
| B2: Replay ADC | IMPLEMENTED, visualización y abstención | TESTED_CPU / TESTED_BROWSER; no equivalencia con MLII |
| UX actual | IMPLEMENTED | Pruebas automatizadas registradas; revisión del autor pendiente |
| C: equivalencia real offline/web | NOT_PERFORMED / PENDING_SPECIFIC_GO | Requiere las decisiones e ingeniería de §14.5 |
| DoD integral #142 | **PARTIAL** | No se concede aceptación ni cierre por pasar fixtures |

### 14.5 Preparación concreta de C — borrador no aprobado

| Requisito | Evidencia local | Decisión mínima pendiente |
| --- | --- | --- |
| Selección de artefacto | [#139 §§21–25](../ml/issue_139_finalistas_estabilidad_freeze.md): FCN seed 42, checkpoint original 14, NO_REFIT_THIS_VERSION | Mantener la selección existente; no elegir otra seed por equivalencia |
| Manifiesto y política | #139 conserva approved=false y FREEZE_BLOCKED; [política](temporal_policy_10s_nonoverlap_v1.md) SPECIFIED_PENDING_AUTHOR_REVIEW | Revisar y aceptar el manifiesto concreto junto con la política identificada |
| #122 y revisión académica | Diferimiento ya registrado; APPLICABILITY_NOT_VERIFIED para el compromiso académico | Aclarar si afecta a la tutoría y obtener revisión si procede; no inventar aprobación ni exigirla incondicionalmente |
| Lectura real | Catálogo/grant preparados; prefijo desde cero; máximo 9.000 muestras por carga | Autorizar registros/particiones/soporte/build/caducidad y distinguir E/S física de soporte transportado |
| Carga e inferencia | `validateArtifact` verifica buffers; no deserializa tensores; único predictor ejecutable actual es fixture | Implementar worker/loader con pruebas artificiales y, después, GO específico de ejecución |
| Perfil ADC | [#104](../ml/issue_104_preparacion_perfiles_ecg.md), S10-09 A2 | Estudiar compatibilidad y decisión propia; A1 o el rechazo no habilitan ADC. Un dictamen negativo conserva Replay visual |
| Equivalencia | [#94 §11](issue_94_contrato_senal_procesamiento_inferencia.md), fixtures de #142 | Fijar entradas/entorno/tolerancias/población antes de ejecutar; sin test |

Los cuerpos locales `08_S10-08.md` y `09_S10-09.md` del paquete de planificación del autor están marcados propuesta NO_PUBLICADA. Se consultan como planificación local, sin certificar el estado remoto de GitHub. La DoD tampoco se verifica remotamente en esta intervención.

**Artefacto conservado:** `issue123_fcn_screening_01`, checkpoint `ec14c35675bf5ebd5200d21bdc93820a1e3b1f28b2a557a86f867bdd431cfff5`, transformación `57fb8b4f120fe290ddb1f3198dd875ed2960c7d9862780c2d8cb2c2b710fb4d4`, configuración ejecutada `860668abf62374acaf857366ee8658decdb2193c390f9841cdb7e61a0de91ef2`. Runtime histórico #123 `2a79c58d66af0b3f0f8cd1f71b112a24ad7434e67cd4ce57b19ce0d99c69a051`; el futuro worker tendrá su identidad separada, todavía inexistente. Política `rhythm_nonoverlap_10s/1.0.0/sha256:00180f34060389cfcbe3243b803bf1de63f49a80626803687960c61deaf4d731`. Build de desarrollo documentado `22e5a08a7bcd01e95cb4ccd105bc4e886f749cab5c80f28a1a841f31e4841607`; su vigencia se comprobará antes del GO futuro sin abrir ahora sus señales.

**Propuesta mínima:** registros 100/train y 203/validation, prefijos `[0,7200)` (20 s) por fuente. Son casos ya documentados en [#107 §14](issue_107_replay_fc_localizacion_temporal.md); no se escogen por salida del modelo. No se afirma que representen el rendimiento general.

| Caso propuesto de integración | Registro / partición | Ticks originales |
| --- | --- | --- |
| C142-100-000000-003600-v1 | 100 / train | [0,3600) |
| C142-100-003600-007200-v1 | 100 / train | [3600,7200) |
| C142-203-000000-003600-v1 | 203 / validation | [0,3600) |
| C142-203-003600-007200-v1 | 203 / validation | [3600,7200) |

Los nombres de caso no sustituyen `window_id`. Antes de un GO deben fijarse todos los mapeos contractuales desde metadata. La primera ventana de 100 tiene anotación inicial desconocida según #107; eso no es un fallo técnico ni una razón para abstenerse usando la etiqueta. Propuesta de consumo: **ocho forwards como máximo**, cuatro ventanas × offline/web, batch 1; cero calentamientos adicionales, retries, refits o entrenamiento. Ventana no apta: conservar abstención, sin sustituirla por otra. Seek, velocidades y estrés se prueban con fixtures; no habilitan repeticiones reales libres.

Propuesta de entorno: ambas vías CPU FP32 determinista, cuatro hilos, mismas versiones e implementación. Igualdad byte a byte de amplitudes float64, índices, ticks y soporte antes de preparar; igualdad del tensor float32 normalizado con el transformador original, sin reajustarlo. `eval`, carga estricta, sin gradientes; anotaciones fuera de X. Para este mismo entorno determinista se propone igualdad exacta de scores (`atol=0`, `rtol=0`), clases y abstenciones conforme a #94. No es una garantía medida. Otra plataforma requiere tolerancia justificada y aceptada previamente; las tolerancias históricas de recarga FCN no se trasladan automáticamente. Nunca relajar una tolerancia tras observar el fallo.

Falta un loader local con rutas permitidas, hashes/autoridad y carga segura del estado, y un worker administrado por el backend habitual con preparación original, perfil, batch 1 y salida N/AFIB/scores identificada. Debe implementar autorización por operación/artefacto/ID/soporte y límite persistente para impedir un segundo forward por seek, reload o generación nueva. Probar esto con fixtures antes de tocar pesos reales. El manifiesto académico de #139 y el esquema operativo de `validateArtifact` son objetos distintos: se requiere mapeo explícito revisado, no copiar un hash incompatible ni cambiar un booleano `authorized`.

**Frontera de lectura que debe autorizarse con precisión:** actualmente `mitbih_replay.read_chunk` verifica/deserializa el array completo del registro; `read_annotations` verifica el JSONL de desarrollo y devuelve la pista del registro. `web_replay_bridge.collect` limita muestras transportadas, no toda esa lectura física. El GO futuro debe reconocer esas lecturas de archivos de desarrollo, diferenciándolas de los 20 s expuestos y los intervalos inferidos. Si solo se autoriza lectura física de un prefijo, falta ingeniería antes del GO. No se amplía el acceso ahora. Un prefijo de 20/25 s no es EOF del registro ni navegación integral; no incluye automáticamente los casos tardíos de transición/EOF real.

Mediciones propuestas: carga/verificación, I/O, preparación, inferencia residente y HTTP/UI por separado, con fronteras/relojes identificados. Ocho operaciones proporcionan observaciones de integración, no un benchmark #120 de 100 IDs/diez calentamientos ni un speedup frente a costes GPU históricos. Persistir plan aprobado, entorno, hashes, mapeos, hashes de X/tensores, respuestas/scores/clases, discrepancias y tiempos. Pesos, señales y autorizaciones permanecen privados. Parar ante discrepancia de identidad, preparación, soporte, salida, permiso o presupuesto; conservar el fallo, sin cambiar receta, población ni tolerancias.

**Próxima decisión concreta:** el autor revisa la propuesta y resuelve la aceptación aplicable del manifiesto/política y la aclaración académica. A continuación puede autorizar la ingeniería del worker y sus fixtures. El GO delimitado de lectura/carga/ocho operaciones es posterior, con hashes y condiciones finales. No requiere #140 ni test. La prueba mínima MLII no acredita ADC; el cierre integral requiere revisar también el dictamen aplicable de S10-09 A2 y la matriz completa.

### 14.6 Arranque y revisión del autor

Se conserva el arranque habitual en dos terminales desde la raíz: `cd backend && npm start` y `cd frontend && npm run dev`. Abrir `http://localhost:5173`. Esta adenda no cambia backend: si ya ejecuta la versión de §13, basta recargar frontend; si era anterior a #142, reiniciar backend como indica §3. No editar `.env` ni descargar ejemplos desde `/tmp`.

Revisión visual pendiente del autor: elegir Replay → MIT-BIH → Probar con datos de ejemplo → Cargar ejemplo; seleccionar explícitamente simulador o FCN bloqueada y comprobar que se entiende la distinción entre referencia ficticia y resultado. En Capturas/CSV cargar el ejemplo ADC sano/gap/sin reloj, sin usar una captura personal. Revisar comodidad de textos/colores, seek en marcha, modo repetido, Actualizar lista, Información técnica y teclado. Las verificaciones automatizadas no sustituyen esa valoración de comprensión ni una revisión con usuarios representativos.

### 14.7 Mediciones, capturas e integridad final

Entorno de la verificación: Node `v22.23.4`, Python `3.12.3`, Vite `8.1.3`, Chrome `156.0.8078.47` en Linux. No se instalaron dependencias. Tras la corrección de foco se volvieron a comprobar los 210 tests frontend, los 17 escenarios de regresión Chrome, lint y build. Los 12 escenarios UX también incluyen esa corrección. Las rondas no se suman para inflar los totales. Backend y puentes no cambiaron después de sus verificaciones de esta intervención.

Revisión visual posterior del autor, 26/10/2026: señaló que «Información técnica» en cabecera y «Ver información técnica» en el lateral abrían el mismo diálogo. Se retira el acceso redundante del lateral, su prop y estilo; se conserva únicamente el botón de cabecera. Tras este ajuste se verifican nuevamente frontend, lint y build. Los escenarios Chrome anteriores preceden esta retirada y no se presentan como repetidos después; sus selectores ya utilizan el acceso de cabecera. Esta observación no equivale a aceptación integral de la UI o la DoD.

| Comprobación UX | Medición observada | Alcance y limitación |
| --- | --- | --- |
| Contraste de textos | 410 muestras; mínimo oscuro 6,895:1 y claro 5,304:1 | CSS computado y fondos compuestos de las vistas muestreadas; no todos los estados imaginables |
| Foco visible del selector | Contorno sólido de 2 px; mínimo medido 5,648:1 respecto a los fondos adyacentes | Selector de ejemplos en ambos temas; no se certifican todos los controles de la aplicación |
| Tamaño del selector muestreado | Altura 44 px | Comodidad de diseño; no se presenta como mínimo AA universal |
| Reflow y desplazamiento | 49 observaciones sin overflow horizontal detectado; como máximo una zona de scroll por diálogo | Siete tamaños en claro/oscuro, más fullscreen y ampliación aproximada; gráfico medido separadamente |
| Teclado | Tab / Shift+Tab / Escape y retorno al abridor PASS | Diálogos de ejemplos e información técnica; sin medición de lector de pantalla |
| Copia de ficha | 1.034 caracteres y 20 campos permitidos en el caso observado | Clipboard real, límite 4.096; sin X, señales o objetos arbitrarios; no reinicia ni solicita inferencia |
| Catálogo | Refresh conserva selección, cursor y resultados; solo GET de metadata | Fallo exclusivo de desarrollo inyectado como prueba negativa; catálogo artificial productivo continúa operativo |
| Pantalla completa | Entrada/salida conservan resultados | Recorrido real de Fullscreen API en Chrome automatizado |
| Ampliación 200 % | PASS de distribución con `CSS zoom=2` | **Aproximación**; zoom nativo del menú de Chrome al 200 % **NOT_PERFORMED**, pendiente de revisión manual |

Tamaños comprobados: 1920×1080, 1649×928, 1440×900, 1366×768, 820×720, 390×844 y 320×844 CSS px. Los logs de Chrome no registraron excepciones JavaScript. No se midieron los desplegables nativos fuera del DOM ni la locución de un lector de pantalla. Estas mediciones parciales no certifican WCAG ni sustituyen evaluación con usuarios. Referencias: [contraste mínimo](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html), [reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html), [tamaño mínimo de objetivos](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html), [mensajes de estado](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html) y [patrón de diálogo modal](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/).

Las capturas anteriores se tomaron antes de editar, con las fuentes de HEAD y servicios artificiales aislados; las posteriores corresponden a la versión final. Directorios bajo `/tmp/issue142-ux-review/`:

| Estado | Captura anterior, ambos temas | Captura posterior, ambos temas |
| --- | --- | --- |
| Directo vacío | `before-screens/before-direct-{dark,light}.png` | `ux-browser/after-live-{dark,light}.png` |
| Referencia y simulador | `before-screens/before-simulator-{dark,light}.png` | `ux-browser/after-simulator-{dark,light}.png` |
| FCN bloqueada | `before-screens/before-fcn-{dark,light}.png` | `ux-browser/after-fcn-{dark,light}.png` |
| ADC artificial | `before-screens/before-adc-{dark,light}.png` | `ux-browser/after-adc-{dark,light}.png` |
| Ejemplos | `before-screens/before-catalog-{dark,light}.png` | `ux-browser/after-catalog-{dark,light}.png` |
| Información técnica | `before-screens/before-technical-{dark,light}.png` | `ux-browser/after-technical-{dark,light}.png` |

Resultados estructurados: `browser/browser-results.json` y `ux-browser/ux-browser-results.json`. Hay capturas adicionales de reflow, pantalla completa y ampliación aproximada. Son evidencia auxiliar local, no datos científicos ni archivos necesarios para iniciar la aplicación.

**Inventario incremental: 16 rutas**, once modificadas y cinco nuevas, respecto al HEAD recibido:

```text
M docs/architecture/issue_142_inferencia_replay_dos_fuentes.md
M frontend/scripts/checkIssue142Browser.mjs
A frontend/scripts/checkIssue142UxBrowser.mjs
M frontend/src/App.jsx
M frontend/src/components/AppDialog.jsx
M frontend/src/components/EcgToolbar.jsx
M frontend/src/components/InferencePanel.jsx
A frontend/src/components/InferenceTechnicalDetails.jsx
M frontend/src/components/ReplaySourceControls.jsx
M frontend/src/components/TechnicalPanel.jsx
A frontend/src/lib/inferencePresentation.js
A frontend/src/lib/inferencePresentation.test.js
M frontend/src/lib/issue142Mode.test.js
A frontend/src/lib/replaySourceControls.test.js
M frontend/src/lib/runTests.js
M frontend/src/styles/app.css
```

`A` identifica aquí un archivo nuevo sin seguimiento, no un archivo staged. El acumulado respecto a `9679a6a3fd82bfe1e117fe2b4078b09147d19140` es **39 rutas**: las 33 anteriores, cinco nuevas y `AppDialog.jsx`. `final-inventory.json` conserva inventario incremental y acumulado, tamaños y SHA-256 completos de fuentes, pruebas, documentación y evidencia auxiliar. `incremental.patch` incluye también los cinco archivos nuevos; `git-status.txt` registra el índice vacío y los cambios locales. El hash del informe se guarda externamente para evitar autorreferencia.

Se compararon los **95 hashes protegidos** con el inventario inicial: 87 archivos científicos/configuraciones/firmware, siete contratos y el ledger, todos intactos. La cifra anterior de 94 pertenece a §13; el puente web ya versionado en el HEAD recibido explica la diferencia. El ledger conserva **66 eventos, cero intentos activos** y SHA-256 `567184660bd6aefe02699ab07ab116a2ddc301a7c3428e93a0978fd697d592ae`; consumo nuevo cero. También se conserva byte a byte el contenido histórico del informe (§§1–13), el reloj H142-01 y los núcleos de #141. H142-02 mantiene su guarda y sus regresiones. No se alteraron señal RAW, escala analítica, perfiles, modelos, contratos, autorizaciones, firmware, datos o test.

Dictamen de esta adenda: **A/B IMPLEMENTED y TESTED_CPU / TESTED_BROWSER; revisión de UI por el autor pendiente; C NOT_PERFORMED / PENDING_SPECIFIC_GO; DoD integral PARTIAL**. No se acepta la DoD en nombre del autor. No hubo staging, commit, push, PR, merge ni cambios remotos. La siguiente decisión corresponde a la propuesta concreta de §14.5, sin ejecutar inferencia real durante esta entrega.


## 15. Adenda de jerarquía visual: señal y pulso primero — 26/10/2026

### 15.1 Base real y alcance de la intervención

El encargo del autor `Prompt_Codex_Issue142_Jerarquia_Visual_Senal_y_Pulso.md` fija el orden de lectura y el alcance de presentación. Base local recibida: rama `feat/issue-142-inferencia-replay-dos-fuentes`, HEAD `3433d21559c6b012482744877923f8e0191e6ad6`, índice y árbol inicialmente limpios. Su padre es `9e2e537eefdb73605baba893be0a6b3df1891c8f`; no se impuso la base histórica ni se verificó sincronización remota. Se conservan literalmente las secciones 1–14.

Antes de editar se copiaron 56 fuentes, scripts, manifiestos e informe a `/tmp/issue142-hierarchy-review/before/`, con inventario de tamaños y SHA-256 en `before-inventory.json`. No había archivos nuevos pendientes. Se verificó la igualdad de las copias; el respaldo excluye secretos, señales y pesos. Otros 125 hashes protegen backend, fuentes/configuraciones científicas, firmware, hooks/productores frontend, contratos y ledger. No se recuperó la implementación descartada ni se modificaron sus autoridades.

La jerarquía es una decisión de diseño del autor pendiente de evaluación de uso. No acredita aptitud clínica, alarmas ni uso en emergencias. La advertencia experimental sigue visible. La evolución de FC/perfil aparece en [el acta de #135](../sprint/issue_135_alcance_recursos_sprint10.md), dentro de #143; esta entrega no implementa sus algoritmos, zonas ni decisiones de compatibilidad.

### 15.2 Antes → después y ubicación de la información

| Antes | Después | Destino de la información | Prueba |
| --- | --- | --- | --- |
| Inferencia antes del pulso en ADC/Directo | Pulso → R-R/ADC → picos compactos → inferencia, en DOM y pantalla | Pulso y caducidad visibles; recuentos en desplegable cerrado | SSR `signalHierarchy`, Chrome jerarquía y Directo artificial reciente/caducado |
| Tarjetas ADC inaplicables en referencia | Análisis prioritario y una explicación breve | MLII/mV y procedencia artificial siguen visibles | Perfil MLII sin lectura ADC; regresiones App |
| Estadísticas permanentes del parser y gran pie | Archivo identificable, transporte y estado compactos | Información técnica → Archivo e importación; nombre completo desplegable mediante teclado | Metadata SSR; CSV preparado/pausado/EOF, inválido y advertencias en Chrome |
| Modo, escala y 150 ms sobre la rejilla | Rejilla despejada; modo y escala en controles; reloj en pie del gráfico | Retardo en Visualización; advertencia de cuadrícula y congelación fuera del trazado | Canvas productivo, escala completa, regresiones de playout y congelación |
| Contexto y diagrama de transporte extensos | Fuente breve junto al título y estado de Directo compacto | Secciones de fuente, continuidad y transporte del diálogo existente | Metadata conservada y diferenciada de mediciones; reloj no cero |
| Selector largo y varios resultados expandidos | Nombre corto, permiso separado, último recibido e historial cerrado | Configurar análisis e historial retenido; ficha técnica existente | Permisos sin truncar, FCN sin fallback, correlación/EOF e invariancia |
| `ready` interpretado como acumulación | Preparada / reproduciendo / pausada / finalizada según Replay | Proyección pura; el motor conserva su estado | Ocho nuevas regresiones de presentación y recorridos Chrome |
| Compresión de los botones del toolbar | Los grupos se redistribuyen sin recortar «20 s» | Controles existentes, con segunda fila cuando hace falta | Revisión de captura y rectángulos de controles frente a ancestros recortadores |

Se conserva un único acceso general a Información técnica, en cabecera. «Ver advertencias» aparece solo ante avisos de importación y abre ese mismo diálogo en la sección pertinente, con foco y retorno al abridor. Los avisos siguen visibles en Replay; no se presentan CSV inválidos como cargas satisfactorias.

Los seis apartados del diálogo agrupan fuente/perfil, importación, adquisición/continuidad, transporte, visualización y análisis/trazabilidad. La frecuencia detectada del archivo, la cadencia del buffer según marcas de muestra y la adquisición nominal declarada tienen procedencias distintas. Se corrige una imprecisión heredada: el intervalo de publicación en Replay puede derivarse del parser. La presencia de una columna no garantiza que cada celda estuviera cumplimentada; se conserva esa limitación explícita sin modificar el parser ni inventar una medición de transporte.

El historial mantiene las entradas originales y el límite del cliente: el contador representa anteriores retenidas, no un total histórico desconocido. Solo el último resultado por llegada queda abierto; no se asocia al cursor como «ritmo actual». Los motivos y la cola incompleta conservan sus identidades. El historial memorizado no se reconstruye por cada frame del cursor ni crea scroll interno; abrirlo no solicita inferencia ni mueve el foco.

### 15.3 Señal, reloj e invariancia

No se alteraron muestras RAW, filtros, amplitudes, umbrales de pulso, criterios R-R, caducidad, `advanceLivePlayout` ni su constante de 150 ms. La escala ADC completa 0–1023 permanece disponible. El cambio geométrico del área de dibujo es de píxeles; X, índices, ticks, ventanas y bindings permanecen iguales.

`ISSUE142_BASELINE_REF=3433d21559c6b012482744877923f8e0191e6ad6 node frontend/src/lib/issue142Mode.test.js` compara App anterior y actual en memoria, con diez productores byte a byte idénticos, HTTP/scheduler artificiales y reloj controlado. Las siete peticiones de tres ejecuciones legítimas (reproducción/EOF/seek), X, ticks, índices, IDs, disponibilidad, resultados y estados son exactamente iguales. SHA-256 de ambas trazas: `d750b3672e6658be3cb4279f6cdff3b38479d70331d38865039293141c3eacc1`. Evidencia: `numerical-before-after.json`; no es inferencia real ni igualdad visual de PNG.

Otro fixture entrega 4.201 muestras ADC con origen 27.000 ms: congelar conserva la instantánea de pulso/trazado mientras la entrada y las dos ventanas analíticas progresan, sin peticiones de modelo. El CSV de reloj original 60.000–71.995 ms conserva sus marcas: Chrome muestra tiempo transcurrido `00:12.0` y eje original 64/68/72 s, con el redondeo visual existente. Relojes generados o ajustados se identifican expresamente y no se llaman originales. El fixture de Directo con recepción controlada pasa de 60 bpm a estimación caducada al cesar las entradas; no se publica en MQTT.

### 15.4 Pruebas efectivamente ejecutadas

| Comprobación | Resultado de esta intervención | Comando / evidencia |
| --- | --- | --- |
| Frontend final | 240 PASS; cero fallos, omisiones o cancelaciones | `npm --prefix frontend test`; `frontend-tests.log` |
| Comparación numérica con base | PASS adicional; 13 tests en la ejecución opcional, doce ya incluidos en la suite | Comando de §15.3; no sumar rondas ni duplicar esos doce |
| Backend aislado | 37 PASS | `ECG_ISOLATED_TEST=true node --test backend/test/*.test.js` |
| Puente web | 6 PASS, CPU artificial | `PYTHONDONTWRITEBYTECODE=1 .venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p test_web_replay_bridge.py -v` |
| Puente #125/#141 | 6 PASS, CPU artificial | Mismo comando con `test_analytical_consumer_bridge.py` |
| Interacción Chrome | 17 PASS | `checkIssue142Browser.mjs`; `regression-main/browser-results.json` |
| UX Chrome final | 12 PASS | `checkIssue142UxBrowser.mjs`; `regression-ux-final/ux-browser-results.json` |
| Jerarquía Chrome final | 10 PASS | `checkIssue142HierarchyBrowser.mjs`; `after-final/hierarchy-browser-results.json` |
| Lint / build / whitespace | PASS | `npm --prefix frontend run lint`, `npm --prefix frontend run build`, `git diff --check` y archivos nuevos |

Los 240 incluyen 18 controles de composición/metadata, dos de reloj, ocho regresiones nuevas de presentación y dos de App, además de los 210 antecedentes. Los 17 escenarios de interacción se ejecutaron antes del último ajuste de distribución del toolbar y del texto de procedencia; la pasada final de jerarquía/UX sí incorpora ambos. Esos ajustes no modifican hooks, callbacks ni productor de datos. Backend y puentes permanecen idénticos desde su comprobación. No se suman las pasadas intermedias de 237 o de 240.

Entorno: Node v22.23.4, Python 3.12.3, Vite 8.1.3 y Chrome 156.0.8078.47 en Linux. Sin instalar dependencias. Servidores productivos aislados en 4109/5179 y perfil Chrome privado en 9448, sin `.env`, MQTT, capturas personales, pesos, CUDA o test. Los scripts aceptan `--ui=http://127.0.0.1:5179 --api=http://127.0.0.1:4109 --cdp=http://127.0.0.1:9448 --output=<directorio>`; no son otro producto ni requisito para usar los ejemplos normales.

Fallos observados durante la preparación: la revisión de captura encontró el recorte parcial de «20 s», no detectado por la comprobación inicial de desbordamiento de página; se corrigió CSS y se reforzaron las aserciones de rectángulos y solapamientos. La revisión focalizada encontró la etiqueta de publicación derivada descrita en §15.2 y añadió tres regresiones con parser productivo (columna ausente, valor declarado y celda vacía). Los diagnósticos previos del nuevo script correspondían al socket antiguo de StrictMode, selectores trasladados y expectativas de redondeo; se conservaron y no se presentan como pruebas del producto superadas. Un fixture sin `received_at` se completó para comprobar recepción reciente seguida de caducidad. Las pasadas finales no registran excepciones JavaScript no capturadas.

### 15.5 Superficie, accesibilidad y capturas

Lateral de 350 px en escritorio y fullscreen, frente a 400 px en la base equivalente. No se redujo zoom, escala científica ni letra para alcanzar las medidas. Área de trazado en píxeles CSS, misma geometría en claro y oscuro:

| Estado | Viewport | Antes (ancho×alto) | Después (ancho×alto) | Ganancia de altura |
| --- | --- | --- | --- | --- |
| Directo vacío | 1649×928 | 1146×525 | 1196×584 | +59 px |
| ADC preparado | 1649×928 | 1146×380 | 1196×461 | +81 px |
| ADC reproduciendo | 1649×928 | 1146×375 | 1196×461 | +86 px |
| Referencia artificial + simulador | 1649×928 | 1146×414 | 1196×456 | +42 px |
| Referencia artificial + FCN bloqueada | 1649×928 | 1146×414 | 1196×456 | +42 px |
| Directo vacío | 1366×768 | 863×365 | 913×369 | +4 px |
| ADC preparado | 1366×768 | 863×142 | 913×249 | +107 px |
| ADC reproduciendo | 1366×768 | 863×142 | 913×249 | +107 px |
| Referencia artificial + simulador | 1366×768 | 863×198 | 913×244 | +46 px |
| Referencia artificial + FCN bloqueada | 1366×768 | 863×198 | 913×244 | +46 px |

El pie ADC pasa de 144 a 79 px a 1649×928 y de 217 a 132 px a 1366×768. El plot ADC reproduciendo se mide observando `rect/clip` del canvas productivo; los estados sin una nueva observación de recorte utilizan el rectángulo medido del canvas y los márgenes reales de `drawMonitor`, con su procedencia indicada. No se confunde superficie exterior con área trazable ni se exige igualdad de píxeles después del redimensionamiento. La segunda fila de herramientas en Directo preserva controles íntegros; no se sacrifica su acceso para maximizar la cifra.

Tamaños comprobados en ambos temas: 1920×1080, 1649×928, 1440×900, 1366×768, 820×720, 390×844 y 320×844 CSS px. 84 observaciones de layout en la pasada final de jerarquía; se verifican los controles ante ancestros que recortan, además del overflow de página. Un único scroll por diálogo, foco Tab/Shift+Tab/Escape y retorno, expansión sin scroll interno del historial y fullscreen comprobados. En pantallas estrechas se admite desplazamiento vertical de página.

Contraste textual computado en las vistas muestreadas: 388 muestras, mínimo oscuro 5,603:1 y claro 4,823:1. El indicador de foco del selector conserva 2 px sólidos y ratios oscuros 13,077/11,815:1 y claros 5,649/6,897:1 respecto a sus fondos; altura muestreada 44 px. El alcance de componentes medido es ese indicador de foco; no se certifican todos los bordes/iconos, menús nativos o lectores de pantalla. Se distinguen los umbrales aplicables de [texto](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) y [componentes](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html); 44 px es una elección de comodidad, no el mínimo universal de [2.5.8](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html). No constituye certificación WCAG ni validación clínica.

**Zoom nativo de Chrome al 200 %: NOT_PERFORMED.** La comprobación de `CSS zoom=2` de la suite UX es una aproximación de distribución y no lo sustituye. Revisión manual del autor y evaluación con usuarios: pendientes.

Hay 20 capturas previas y 20 finales comparables: cinco estados (`live-empty`, `adc-ready`, `adc-playing`, `reference-simulator`, `fcn-blocked`) × dos temas (`dark`, `light`) × dos viewports (`1649x928`, `1366x768`). Bajo `/tmp/issue142-hierarchy-review/`: `before/before-{estado}-{tema}-{viewport}.png` y `after-final/after-{estado}-{tema}-{viewport}.png`. Se conservan capturas adicionales estrechas y de diálogos/UX. `after/` contiene la pasada anterior al arreglo del recorte y no es la evidencia visual definitiva; los diagnósticos de desarrollo quedan identificados por separado. Estos archivos auxiliares no son necesarios para arrancar la aplicación.

### 15.6 Inventario e integridad final

Inventario incremental respecto a `3433d21559c6b012482744877923f8e0191e6ad6`: **19 rutas, quince modificadas y cuatro nuevas**. `A` significa nuevo sin seguimiento; el índice permanece vacío.

```text
M docs/architecture/issue_142_inferencia_replay_dos_fuentes.md
M frontend/scripts/checkIssue142Browser.mjs
A frontend/scripts/checkIssue142HierarchyBrowser.mjs
M frontend/scripts/checkIssue142UxBrowser.mjs
M frontend/src/App.jsx
M frontend/src/components/DataSourceControls.jsx
M frontend/src/components/EcgMonitor.jsx
M frontend/src/components/InferencePanel.jsx
M frontend/src/components/LiveSourceBar.jsx
M frontend/src/components/StatusPanel.jsx
M frontend/src/components/TechnicalPanel.jsx
M frontend/src/lib/inferencePresentation.js
M frontend/src/lib/inferencePresentation.test.js
M frontend/src/lib/issue142Mode.test.js
A frontend/src/lib/monitorPresentation.js
A frontend/src/lib/monitorPresentation.test.js
M frontend/src/lib/runTests.js
A frontend/src/lib/signalHierarchy.test.js
M frontend/src/styles/app.css
```

El acumulado respecto a `9679a6a3fd82bfe1e117fe2b4078b09147d19140` es de 44 rutas. `final-inventory.json` registra las rutas incrementales/acumuladas, tamaños y SHA-256 de la entrega y evidencia auxiliar; `incremental.patch` incluye los cuatro archivos nuevos, sin staging. El hash final del informe se conserva externamente para evitar autorreferencia.

Los 125 hashes protegidos coinciden con el inventario inicial. Ledger intacto: 66 eventos, cero intentos activos, SHA-256 `567184660bd6aefe02699ab07ab116a2ddc301a7c3428e93a0978fd697d592ae`; consumo nuevo cero. Hooks, #141, H142-01/H142-02, R4/R6/R7, productores/algoritmos y autoridades permanecen intactos. El informe anterior es prefijo literal de esta entrega. HEAD y rama se mantienen; no se incorporan artefactos privados ni se realiza staging, commit, push, PR, merge o cambio remoto.

### 15.7 Revisión manual y pendiente de C

Arranque habitual, dos terminales desde la raíz del repositorio:

```bash
cd backend && npm start
```

```bash
cd frontend && npm run dev
```

Abrir `http://localhost:5173` (o la dirección anunciada por Vite). Backend no cambia en esta intervención; si ya está arrancado en la versión actual basta recargar frontend. Los ejemplos están en los controles web; no requieren descargar un CSV de `/tmp` ni otra aplicación.

1. Directo: pulso primero, R-R/ADC y picos debajo; sin señal no aparece 0 bpm. Comprobar «20 s» completo y que la escala ADC completa sigue disponible.
2. Replay → Capturas/CSV → Probar con datos de ejemplo: cargar ADC sano. Antes de reproducir debe indicar preparada; después verificar pausa/reanudar, ±5 s y velocidades. El pie contiene archivo/transporte, no estadísticas del parser.
3. Probar los ejemplos con hueco y sin reloj: aviso persistente; «Ver advertencias» abre el detalle. Información técnica debe conservar muestras, columnas, procedencias y objetivo visual de 150 ms, con una sola scrollbar.
4. Replay → MIT-BIH → ejemplo artificial: configurar explícitamente simulador y abrir historial. Referencia ficticia y resultado A/B permanecen separados. FCN conserva su bloqueo; no hay sustitución automática ni pulso ADC en MLII.
5. Cambiar tema/fullscreen, desplegar detalles y revisar a 1366×768. Desde el menú real de Chrome poner Zoom 200 %, recorrer controles y diálogos con Tab/Shift+Tab/Escape, comprobar que no se recortan y volver a 100 %. Esta comprobación sigue pendiente del autor.

**UI: READY_FOR_AUTHOR_REVIEW. DoD integral de #142: PARTIAL. C: NOT_PERFORMED / PENDING_SPECIFIC_GO.** Se conserva íntegro el plan de §14.5: aceptar las autoridades aplicables de manifiesto/política, implementar y probar loader/worker con fixtures, y obtener después GO delimitado de lectura/carga/equivalencia. No se ejecutaron las cuatro ventanas/ocho forwards propuestas ni se habilitó ADC; su dictamen de compatibilidad sigue siendo independiente. No se concede aceptación de DoD ni se traslada trabajo automáticamente a otro sprint. Horas humanas reales de esta intervención: NO_REPORTADAS.

## 16. Adenda — Replay original autorizado y ejecutor FCN, 26/10/2026

### 16.1 Estado vigente, procedencia y base conservada

Encargo: `Prompt_Codex_Issue142_Replay_Real_y_Cierre_Controlado.md`, enviado por el autor para su ejecución. Esta adenda actualiza los estados de las secciones anteriores, conservadas como antecedentes. **Replay real delimitado: PASS. Ejecutor FCN: ingeniería comprobada con fixtures. C real: NOT_PERFORMED / BLOCKED. DoD integral: PARTIAL.** No se acepta la DoD en nombre del autor.

Base efectiva `992b056f688bae9dbb96dca52b907a441b193e00`, rama `feat/issue-142-inferencia-replay-dos-fuentes`, árbol e índice inicialmente limpios. La mejora visual y #141 ya estaban integradas localmente; no se restauró ni recuperó trabajo descartado. Antes de editar se respaldaron 189 fuentes con tamaño y SHA-256 en `/tmp/issue142-real-20261026/before/` y `before-inventory.json`, verificando las copias y excluyendo señales, pesos y secretos.

La matriz siguiente contrasta el encargo vigente y la planificación local `sprint10_github_ready_2026-10-20/08_S10-08.md`, cuyo encabezado sigue marcado `NO_PUBLICADA`. No se presenta esa copia como descripción remota de GitHub verificada. Se conservan los contratos [#94](issue_94_contrato_senal_procesamiento_inferencia.md), [#107](issue_107_replay_fc_localizacion_temporal.md), [#125](../ml/issue_125_replay_mitbih_anotaciones.md), [#141](issue_141_consumidor_analitico.md), [#139](../ml/issue_139_finalistas_estabilidad_freeze.md) y la [política temporal](temporal_policy_10s_nonoverlap_v1.md).

### 16.2 Permiso local de lectura y datos acreditados

La autorización expresa del nuevo encargo permite los registros **100/train y 203/validation**, MLII/mV/360 Hz, primeros veinte segundos. Se verificó su pertenencia antes de abrir amplitudes. El manifiesto de desarrollo conserva SHA-256 `22e5a08a7bcd01e95cb4ccd105bc4e886f749cab5c80f28a1a841f31e4841607`; el split, `28459b8816b6fd50f7a2c4d0860001f6488f4273b93f7c99b9f814311807af6c`. El JSONL de anotaciones, `a3220b88fa732e11827e46f763f972d42fb9d5c97a02f7ed84684f3c6fd0f1b0`, contiene exactamente los 36 registros de desarrollo. No se abrieron amplitudes de otros registros ni test.

Ambos originales tienen 650.000 muestras, canal MLII índice 0, gain 200 y baseline 1024. El adaptador reutiliza los arrays físicos de #125; verifica sus hashes y los de los `.hea/.dat/.atr` canónicos del registro solicitado. No descarga datos, no usa `x_mitdb`, no reconstruye el build y no modifica su pin. Los arrays conservan SHA-256 `a1148868e265a934f4a0f9d46a6f8f7611044de47907b8e715d3f50ed8173630` (100) y `8bae8f3be121f2d4061aa455e4ecd1e3036fdbd4947bc9c87f08927126315507` (203).

| Frontera | Alcance efectivo |
| --- | --- |
| Lectura física | Originales y array preparado completos únicamente del registro 100 o 203 solicitado; manifiestos, split y anotaciones compartidas de desarrollo para integridad |
| Transporte | 7.201 muestras originales: `[0,7200)` visible y tick 7200 identificado como `auxiliary_scope`, propósito `causal_boundary` |
| Dibujo | Exactamente 7.200 muestras `[0,7200)`; valores originales sin normalización, interpolación ni remuestreo que sustituyan la entrada analítica |
| X | Dos ventanas de 3.600 muestras: `[0,3600)` y `[3600,7200)`; sucesor excluido de ambas |
| EOF | `source_end_tick=650000`, `end_of_source=false`; fin del fragmento autorizado a los 20 s, no fin del registro |
| Referencias | Pista original separada; se transportan intervalos que intersectan el fragmento, conservando sus extremos originales y procedencia |

Permiso privado: `private/issue142/replay_development_authorization.json`, directorios 0700 y archivo 0600, ignorado por Git. Primera materialización **26/10/2026 18:54:06 UTC**, caducidad **27/10/2026 18:54:06 UTC (19:54:06 Europe/Madrid)**. Identidad única e historial en `private/issue142/read_authorization_history.json`; ninguna renovación automática. El backend usa por defecto esa ruta persistente; `ECG_REPLAY_AUTHORIZATION` permite una ubicación explícita dentro de la raíz privada validada. No se editó `.env` ni se añadió configuración ficticia de ZIP.

El servidor comprueba fecha, revocación, ámbito exacto, permisos, identidad y ruta antes de leer y vuelve a comprobar el permiso tras el subproceso. Python valida independientemente el ámbito y la caducidad. No hay caché de amplitudes privadas en el servicio. El navegador invalida la señal cargada al caducar, incluso en pausa, y las respuestas antiguas quedan descartadas. Para desactivar nuevas lecturas, el autor puede establecer `revoked: true` en ese archivo privado y recargar Chrome para retirar también el contenido ya entregado. Se conserva el archivo y su historial. Una nueva vigencia requiere autorización expresa; reiniciar la aplicación no la amplía.

### 16.3 Recorrido y referencias realmente observadas

Arranque habitual desde dos terminales situadas inicialmente en la raíz:

```bash
cd backend && npm start
```

```bash
cd frontend && npm run dev
```

Reiniciar el backend que estuviera ejecutando el código anterior y recargar `http://localhost:5173`. Python lo administra Node con `.venv-ritmos/bin/python`; no hay tercera terminal, servidor alternativo obligatorio ni dependencia de `/tmp` para utilizar la función.

Recorrido principal: **Replay → MIT-BIH → Registros reales de desarrollo → 100 o 203 → Cargar registro → Reproducir**. La ficha identifica MIT-BIH original, registro, partición, perfil y «Fragmento autorizado: 0–20 s». «Probar con datos de ejemplo» sigue siendo una acción secundaria separada. Cargar una fuente no cambia el motor seleccionado.

Los intervalos anotados realmente leídos empiezan así:

- Registro 100: referencia desconocida `[0,18)`; `(N` desde el tick 18. En `[10,20)` la referencia es N. El primer intervalo de diez segundos conserva su porción desconocida, sin convertirla en N.
- Registro 203: referencia desconocida `[0,14)`; `(AFIB` desde el tick 14 hasta el 16689. En `[10,20)` la referencia es AFIB. Tampoco se ocultan los catorce ticks inicialmente desconocidos.

Esas etiquetas son referencias originales, no predicciones de FCN. La tarjeta muestra «Pendiente de habilitación» / «Análisis no realizado» para el modelo real. Con el simulador seleccionado, informa de que solo admite ejemplos artificiales registrados. Las fuentes reales generan **cero peticiones de inferencia** al reproducir, buscar, cambiar de registro o cambiar de motor. El servidor también rechaza su uso como fixture; la protección no depende exclusivamente de la interfaz.

Se conservan señal/pulso, transporte compacto, historial plegado, temas, teclado y scrollbar única. MLII conserva la advertencia de que el estimador ADC no se aplica a ese perfil. Solo se ajustó el texto vacío para ofrecer el acceso real, sin rediseñar la distribución. Reloj/época se leen de los campos productivos correctos. EOF exacto a 10/20 s ya no anuncia una cola inexistente; una fuente terminada realmente a 25 s conserva su cola incompleta.

### 16.4 Ejecutor FCN y revisión de ingeniería

Nuevos módulos [executor Node](../../backend/src/research/fcnExecutor.js) y [worker Python](../../ml/src/rhythm/web_fcn_worker.py), conectados al servicio existente. `capabilities()` distingue implementación, verificación efectuada por el loader, autorización, carga y disponibilidad. La carga explícita está separada mediante `POST /api/inference/model/load`; ni catálogo, salud, arranque ni Replay la invocan. El cliente no puede proporcionar rutas o modelos propios.

Se conserva FCN-Wang `issue123_fcn_screening_01`, seed 42, época 14, `NO_REFIT_THIS_VERSION`. Los tres artefactos históricos se verificaron por bytes, sin deserializar el checkpoint:

| Artefacto | SHA-256 |
| --- | --- |
| checkpoint.pt | `ec14c35675bf5ebd5200d21bdc93820a1e3b1f28b2a557a86f867bdd431cfff5` |
| transform.json | `57fb8b4f120fe290ddb1f3198dd875ed2960c7d9862780c2d8cb2c2b710fb4d4` |
| executed_config.json | `860668abf62374acaf857366ee8658decdb2193c390f9841cdb7e61a0de91ef2` |

El worker reutiliza `FCN` y `normalize_windows` originales: normalización congelada en float64, tensor `(1,3600,1)` float32, transposición interna original, CPU y cuatro hilos. Eval, sin gradientes, sin fit y con estado/BatchNorm inmutable. El predictor recibe únicamente amplitudes. Las pruebas usan pesos ficticios no entrenados; la verificación de hashes históricos es distinta de una carga validada por el loader, que no se ha realizado con pesos reales.

El manifiesto operativo es un objeto nuevo separado del académico. Sus validadores enlazan el documento y objeto concreto de #139 con checkpoint, transformador, configuración, receta, runtime, política y decisión académica documentada. Un booleano aislado no resuelve esa dependencia. No se creó una configuración, autorización de inferencia ni aceptación científica real.

La infraestructura contempla cuatro ventanas × dos vías, claves estables, ocho consumos compartidos, bloqueo y reservas atómicas, claims irrepetibles, errores durables y parada. Reinicio o recarga no restablecen el cupo. Las dos vías de fixture ejecutan forwards independientes; la reutilización posterior está marcada «Resultado conservado de la comprobación». No se confunde esa reutilización con una comparación nueva. Una reserva huérfana bloquea sin recuperación automática.

La revisión independiente demostró y corrigió: aprobaciones insuficientemente vinculadas, falta de parada tras ciertos errores de identidad, scores incompatibles con logits, cancelación HTTP no propagada y validaciones causales omitidas en el recorrido real. Se añadieron regresiones. Un segundo cliente que recibe `busy` no detiene la operación legítima del primero. Las cancelaciones y fallos consumidos no generan retries.

### 16.5 Gates de C y decisiones pendientes

| Requisito previo a cargar pesos reales | Evidencia vigente | Dictamen |
| --- | --- | --- |
| Manifiesto académico exacto aprobado | #139 §§20–22/25 conserva borrador `approved=false`, `FREEZE_BLOCKED`; no se cambia esa historia | BLOCKED |
| Política temporal aprobada | `temporal_policy_10s_nonoverlap_v1.md` conserva `SPECIFIED_PENDING_AUTHOR_REVIEW` | BLOCKED |
| Dependencia académica aplicable | Diferimiento de #122 ya aceptado; su aplicabilidad académica continúa `APPLICABILITY_NOT_VERIFIED`. No falta repetir la decisión de diferimiento del autor | NOT_VERIFIED |
| Checkpoint, transformador y configuración | Tres hashes históricos coincidentes por bytes | PASS, sin carga |
| Datos/soportes e identidades de lectura | Membresía y cuatro X originales verificadas | PASS para lectura |
| Worker, idempotencia y presupuesto | Fixtures CPU, RPC, proceso nuevo, concurrencia, timeout y errores | PASS de ingeniería |
| Mapeo operativo aprobado y preregistro concreto de C | Validador preparado; falta materializar los objetos aprobados, window_id, hashes de X/tensor y sus vínculos tras las decisiones anteriores | PENDING |

**No se cargó FCN real, no se ejecutó C y se consumieron cero forwards reales.** Los ocho forwards máximos del encargo siguen condicionados, no reservados. Las tolerancias futuras permanecen `atol=0`, `rtol=0`, sin calentamientos, sustituciones ni retries. Los cuatro casos C142 definidos por el autor no se transforman en inferencia continua. La comparación de entradas de Replay ya realizada no es equivalencia de predicciones ni un benchmark #120. Tampoco permite comparar costes CPU actuales con GPU histórica.

### 16.6 Verificaciones efectivamente realizadas

| Batería | Resultado | Evidencia y alcance |
| --- | --- | --- |
| Frontend completo | 259 PASS, cero fail/skip | `npm test`; incluye fronteras/lotes, EOF, permisos, expiración, estado App, respuestas obsoletas y presentación |
| Servicio backend | 35 PASS | `ECG_ISOLATED_TEST=true node backend/test/research.test.js`; contratos HTTP, permisos, causalidad, cancelación y reutilización con fixtures |
| Capturas backend | 7 PASS | `ECG_ISOLATED_TEST=true node backend/test/ecgCapture.test.js`; datos artificiales |
| Autorización de lectura | 12 PASS | `node backend/test/replayAuthorization.test.js`; permisos privados, duplicados, scope, fechas y rutas con fixtures |
| Ejecutor Node | 26 PASS | `node backend/test/fcnExecutor.test.js`; incluye RPC con pesos fabricados, timeout y proceso nuevo |
| Worker Python | 19 PASS | `python -B -m unittest discover -s ml/tests -p test_web_fcn_worker.py -v`, usando `.venv-ritmos/bin/python`; pesos ficticios CPU |
| Adaptador #125 | 34 PASS | `test_mitbih_replay.py`; fixtures protegidos |
| Puente web #142 | 9 PASS | `test_web_replay_bridge.py`; fixtures y rechazo antes de E/S |
| Puente #125 → #141 | 6 PASS | `test_analytical_consumer_bridge.py`; exclusivamente fixtures protegidos |
| Chrome artificial | 17 + 12 + 10 escenarios PASS | Recorridos, UX y jerarquía; perfiles aislados sin MQTT, biblioteca personal ni ECG real |
| Lectura real numérica | PASS: 2 registros, 4 ventanas y 5 denegaciones HTTP | Comparación independiente #125 → HTTP → consumidor; float64 LE X, int64 LE índices/ticks y metadata exacta |
| Chrome real delimitado | 7 escenarios PASS, 16 capturas privadas | Respuestas positivas originales, observación del consumidor real de App, dos ventanas por registro, cambios/seek/errores y cero POST de inferencia |
| Lint y build frontend | PASS | `npm run lint`, `npm run build`; sin dependencias nuevas |
| Zoom nativo 200 % / revisión del autor | NOT_PERFORMED / PENDING | La aproximación CSS de la batería UX no los acredita |

Node 22.23.4, Python 3.12.3, Vite 8.1.3, Chrome 156.0.8078.47. Las pruebas de navegador real usaron 4110/5180 y perfil `ECG_REPLAY_READ_REVIEW=true`: el backend productivo comprueba el permiso real y desactiva MQTT y capturas personales. Las artificiales usaron 4111/5181, `ECG_ISOLATED_TEST=true`, que sigue prohibiendo lectura real. No se alteraron los servicios del autor. La revisión manual sobre 4000/5173 sigue pendiente.

Una revisión automática rechazó inicialmente la prueba Chrome real por aplicar la prohibición antigua de ECG real. Tras aportar la autorización literal de §2.1 del encargo nuevo, se aprobó. Los diagnósticos intermedios de los scripts —selectores/observador, OPTIONS y CORS de respuestas negativas fabricadas— se conservan separados de las pasadas finales; no se modificaron datos positivos para hacerlas pasar.

Evidencia numérica final: `private/issue142/review/read-proof-2074d9f2-79bf-4956-94af-6bc36f099775.json`. Chrome real final: `private/issue142/review-browser/real-20261026-07/development-browser.json`, SHA-256 `158b91dd8a1d6e55e15838de6cdc61cb824d4f9fd8512e4c907573e4b7a2860f`; incluye hashes de las 16 capturas. Scripts reproducibles en `frontend/scripts/checkIssue142DevelopmentRead.mjs` y `checkIssue142DevelopmentBrowser.mjs`. Esas lecturas no forman parte de `npm test` ni se lanzan sin permiso vigente.

Logs técnicos y Chrome artificial en `/tmp/issue142-real-20261026/`; logs del executor/worker en `/tmp/issue142-fcn-executor-tests.log` y `/tmp/issue142-fcn-worker-tests.log`. El inventario privado final registra sus hashes y los de todos los archivos de entrega, incluidos los nuevos. Nada de esa evidencia con señales, autorizaciones o pesos se publica como recurso estático ni se incorpora a Git.

### 16.7 Matriz de DoD y revisión pendiente

| Requisito | Implementación / prueba | Fuente | Estado y límite |
| --- | --- | --- | --- |
| Frontera mínima y carga de preparación/modelo identificados | Node/Python, artefactos fijados y carga explícita; tests executor/worker | §16.4 y tests | PASS ingeniería; carga real pendiente |
| X separada de referencias, grupos y rutas | Tensor único; comparación exacta en Node y Chrome; annotations sidecar | Pruebas de lectura y fixtures | PASS |
| Dos Replay conectados con controles y resultados alineados | Capturas/CSV artificiales y referencias artificiales; MIT-BIH original delimitado añadido | Chrome artificial/real y App tests | PASS A/B en alcance acreditado; no captura personal ensayada |
| Pausa, seek, velocidades, lotes, modelos, fuentes y errores | Regresiones y navegador, invalidación por generación/fuente | 259 frontend y suites Chrome | PASS técnico |
| Equivalencia offline/web real autorizada | Worker preparado; C bloqueada por decisiones concretas | §16.5 | NOT_PERFORMED; impide DoD completa |
| Revisión de I/O #125 y límites | Lectura completa por integridad, transporte acotado, sin lectura por cada frame | Puente y pruebas numéricas | PASS; sin navegación integral del registro |
| Disponibilidad, gaps, calidad y referencias | Estados explícitos; unknown/transición/fuera de clases/ausencia separados | Fixtures, anotaciones reales y presentación | PASS en casos ensayados |
| Captura propia expected=null / compatibilidad ADC | Replay visual conservado; sin conversión ADC→MLII ni habilitación del clasificador | Baterías artificiales y #143 pendiente | A2 pendiente si se pretende habilitar inferencia ADC; `incompatible_input` no completa su estudio |
| Resultados, costes y límites identificados | Lecturas y pruebas separadas; cero resultados científicos nuevos | §16.4–16.6 | C y sus tiempos/costes NOT_MEASURED |
| Versiones, pruebas, artefactos y matriz | Informe, scripts, logs e inventario local con SHA-256 | §16.6/16.8 | PASS documental de esta entrega, revisión del autor pendiente |
| Exclusión de test y datos privados | Allowlist, permisos y negativos HTTP; archivos privados ignorados | Guards, pruebas e inventario | PASS en el alcance ejecutado |
| Aceptación final y cierre | No se ha solicitado ni concedido aceptación por el autor | Estado de esta adenda | PARTIAL; sin commit, PR, merge ni cierre |

Revisión manual mínima: arrancar en 4000/5173, cargar 100, reproducir/pausar/seek, llegar a 20 s, cambiar a 203, abrir historial y comprobar anotación de `[10,20)`, consultar reloj/época en Información técnica, verificar barra única y modelo pendiente, probar tema/teclado y zoom nativo 200 %. No activar inferencia ni ampliar el fragmento para esta revisión.

Para C quedan la aceptación del objeto exacto de #139 y de la política temporal, la resolución documentada de la dependencia académica cuando corresponda y el mapeo operativo/preregistro concreto. Después habrá que revalidar los gates y revisar la aplicabilidad del GO condicionado antes de cualquier carga. El presente cierre técnico no los concede. Cualquier navegación posterior a 20 s o lectura de capturas personales requiere su alcance autorizado propio.

### 16.8 Integridad, inventario y planificación

Ledger histórico intacto: **66 eventos, cero intentos activos**, SHA-256 `567184660bd6aefe02699ab07ab116a2ddc301a7c3428e93a0978fd697d592ae`. No hay nuevas reservas, fits, smokes, QRS, retries ni forwards reales. Datos, modelos, split, recetas, resultados y aceptaciones históricas conservados; la infraestructura nueva de inferencia no modifica el ledger de entrenamiento.

`private/issue142/review/final-inventory.json` registra base, estado Git, rutas cambiadas/nuevas, tamaños, SHA-256 y comprobación de fuentes protegidas y evidencias. El diff completo, incluidos archivos nuevos sin staging, se conserva en `/tmp/issue142-real-20261026/delivery.patch`. El hash del informe se registra externamente para evitar autorreferencia. Los archivos privados quedan ignorados, el índice vacío y HEAD sin cambio. No se hizo commit, push, PR, merge ni modificación remota.

Se mantienen **10 h previstas** como antecedente, horas humanas reales **NO_REPORTADAS** y tiempo máquina separado. Esta intervención está fechada el 26/10, después del corte del 25/10; no se amplía ese corte ni se simula entrega puntual. No se asigna Estimate ni se cierra Sprint 10 mediante esta adenda.

## 17. Corrección integral y cierre verificable de ingeniería — 26/10/2026

### 17.1 Autoridad, base y alcance efectivamente ejecutado

Encargo: `Prompt_Codex_Issue142_Correccion_Integral_y_Cierre_Verificable.md`, facilitado por el autor. Base real `c6f875767cdbcd0db8b0f0c98677fed3b93b9506`, rama `feat/issue-142-inferencia-replay-dos-fuentes`, árbol e índice inicialmente limpios. Se conservó ese commit y toda su entrega; no se retiraron ni recuperaron cambios. El inventario previo está en `/tmp/issue142-integral-20261026-223539/before-inventory.json`. No se verificó sincronización remota. El ZIP de auditoría citado no se encontró por su nombre exacto en Escritorio/Descargas: no se atribuye su lectura ni ejecución; los defectos se contrastaron con fuentes y reproducciones locales.

Esta ronda usa exclusivamente señales, anotaciones y pesos fabricados para ingeniería CPU. Se verifican por bytes las identidades científicas históricas, sin deserializar sus checkpoints. No se leen nuevas amplitudes reales, capturas personales o test, ni se ejecutan CUDA, entrenamientos, inferencias científicas o reservas. La lectura original 100/203 acreditada en §16 es evidencia histórica; no se presenta como repetida en esta ronda.

### 17.2 Hallazgos, correcciones y rutas

| Bloque | Reproducción y corrección | Regresión y evidencia |
| --- | --- | --- |
| A: caducidad de una referencia retenida | Se reprodujo la invalidación del contexto de otra fuente. `useReferenceReplay` purga su contenido caducado; solo la fuente activa publica cambios en el contexto compartido. App conserva solicitudes y resultados de captura/Directo. | App: activa reproduciendo/pausada, inactiva con captura y petición pendiente, Directo, carga concurrente, regreso y desmontaje. Logs antes/después `frontend-app-*`; regresiones del reloj y suite completa. |
| B: procedencia visible | Se reprodujo metadata MIT-BIH en Directo. App entrega al panel técnico el estado de la fuente vigente; `TechnicalPanel` condiciona soporte visible, contexto causal y EOF a la referencia activa. No se destruye una referencia aún válida por cambiar de modo. | App y render del panel; transiciones, cancelación, errores y regreso. Logs `frontend-technical-*`; recorrido de navegador. |
| C: estado persistido | Se reprodujeron capacidad disponible tras pérdida del estado y aceptación de salidas discrepantes. Capacidades, carga y ejecución comparten comprobación de ancla, esquema, autorización, estados, claims, resultados, locks y STOP. Estado no acreditado implica contador `null`, bloqueo y consulta sin escritura. | Executor: inicial, corrupción/pérdida, identidad ajena, lock activo/huérfano, reserva huérfana, STOP, reinicio, caché y ocho operaciones máximas. Reproducción inicial `executor-before.log`; 50 pruebas finales. |
| D: UI y validación FCN | Se conecta la activación explícita, carga de modelo, ruta offline y casos web desde los controles de la aplicación. El cliente solo transmite las ventanas de la campaña autorizada; comprueba hash X y valida clase, orden, scores, logits, identidad, estado, nulos y reutilización. No hay fallback ni predicción ADC. | Fixtures negativos y positivos del cliente, App, HTTP y Chrome. Respuesta inválida queda visible como unavailable y solicita STOP. Se corrigió además `comparison_busy` mal clasificado: un cliente ocupado no detiene al primero. Chrome detectó la prioridad incorrecta de `source_not_authorized` para FCN bloqueada; se reprodujo con regresión y se corrigió a `model_not_authorized`, conservando las expectativas originales. |
| E: comparación completa | El coordinador obtiene entradas offline del adaptador original en un proceso independiente; la vía web procede de Replay → #141 → cliente → HTTP. Verifica X, ticks, índices, forma, dtype original/tensor y hashes antes del forward; persiste cuatro parejas y sus ocho rutas separadas. | Integración HTTP con Python FCN fabricado y recorrido Chrome. Dos rutas por pareja, diferencias cero, mitades incompletas, discordancia, reinicio, revocación y STOP. La equivalencia artificial no acredita equivalencia real. |

No se modifican `analyticalConsumer`, los contratos históricos, el algoritmo de pulso, sus marcadores, las amplitudes, sus unidades o relojes. Se conserva la jerarquía señal/pulso y una scrollbar en el diálogo técnico. No se introduce JSON en la vista principal.

### 17.3 Coordinador y contrato operativo

`equivalenceCoordinator.js` organiza la activación y la ruta offline. `web_fcn_inputs.py` vuelve a abrir el bundle original autorizado; no reutiliza X enviado por el navegador ni `sources.json`. Su modo offline no importa Torch ni construye un modelo. Conserva amplitudes `float64`, ticks/índices exactos, entrada `(1,3600,1)` y tensor `float32` con el normalizador congelado; su aritmética se contrasta con la preparación FCN original usando fixtures.

La preparación artificial crea una vez, mediante acción explícita, un bundle de namespace `issue142-artificial-equivalence-v1`, pesos fabricados y constantes de normalización identificadas como artificiales. No hay entrenamiento. Registro 100/train y 203/validation son **identificadores del fixture**, no lecturas MIT-BIH en esta modalidad. Una preparación parcial, caducada o detenida no se sobrescribe ni reinicia automáticamente. Los paquetes y consumos están bajo `private/issue142/`, excluidos de Git. El entorno de prueba puede seleccionar otro directorio artificial identificado; el navegador no acepta rutas ni crea una autorización real.

La carga de pesos es una acción distinta de preparar, cargar una fuente o reproducir. GET de estado/capacidades no reserva ni carga modelos. El acceso web exige campaña activada, identidad de modelo y cuatro ventanas exactas; todo contexto ajeno queda unavailable. Las anotaciones permanecen fuera de X. Las rutas offline/web reservan claves distintas dentro del registro privado, separado del ledger de entrenamiento.

El contrato de comparación exige igualdad de identidad, orden de clases, clase, scores y logits, con `atol=rtol=0`; el manifiesto artificial declara estos campos expresamente. Una sola ruta no constituye una pareja completa. Solo cuatro parejas PASS y ocho rutas completas acreditan COMPLETED de **esa comparación**. Ante discrepancia, se conservan las dos salidas y una parada durable; no se devuelve posteriormente una caché como equivalencia aprobada. Seek, reproducción y reinicio consultan resultados conservados sin abrir otro cupo. Una segunda petición ocupada se rechaza sin invalidar al cliente legítimo.

El cliente admite un error aritmético máximo de `1e-6` al comprobar la suma de probabilidades y su consistencia con softmax de logits. Esa comprobación de formato/coherencia es distinta de la equivalencia entre vías, que permanece exactamente cero. La clase sigue el argmax del modelo con empate hacia la primera clase; no se introduce un umbral diagnóstico.

Las fuentes protegidas por la identidad runtime real incluyen `fcn_model.py`, `web_fcn_worker.py`, `web_fcn_inputs.py`, `web_replay_bridge.py`, `fcnExecutor.js`, `artifactRegistry.js`, `researchService.js` y `equivalenceCoordinator.js`. Cualquier autorización real futura debe referirse al árbol final e inventario efectivo; no se reutiliza una identidad anterior a estos cambios.

### 17.4 Pruebas finales y límites de medición

| Batería final | Resultado | Alcance |
| --- | --- | --- |
| Frontend | 279 PASS | CPU artificial: núcleo, hooks, App, render, validación, caducidad, modo, errores y acciones explícitas. |
| Backend | 116 PASS | 7 capturas + 11 coordinador + 1 E2E HTTP/worker + 50 executor + 12 permisos + 35 servicio. |
| Python | 83 PASS | 34 adaptador #125 + 6 puente #141 + 9 Replay web + 22 worker + 12 entradas offline. |
| Lint y build frontend | PASS | Árbol corregido; sin dependencias nuevas. |

Los conteos son pruebas distintas de la última ronda, no sumas de ejecuciones repetidas: las 407 pruebas de §16 pasan a 478, con 20 casos frontend, 36 backend y 15 Python adicionales. Las pruebas anteriores se conservan dentro de las baterías finales. La batería Python se ejecuta por módulo en procesos separados: el puente #141 exige ausencia de importación Torch. Una primera invocación que mezcló sus módulos con tests del worker en el mismo proceso falló por esa contaminación del propio runner; se conserva el log y no se relajó la guarda. Los ajustes de configuración CORS y selectores del guion Chrome también quedan separados de las evidencias finales, sin falsificar respuestas positivas.

Comandos de CPU: `npm --prefix frontend test`, `npm --prefix frontend run lint`, `npm --prefix frontend run build`; cada `backend/test/*.test.js` mediante `node` en proceso propio; cada uno de `test_mitbih_replay`, `test_analytical_consumer_bridge`, `test_web_replay_bridge`, `test_web_fcn_worker` y `test_web_fcn_inputs` mediante `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=ml/src:ml/tests .venv-ritmos/bin/python -B -m unittest <módulo> -v`.

El worker distingue `io_seconds`, `load_seconds`, `preparation_seconds` y `resident_inference_seconds`. El lector offline identifica autorización/E/S y lectura/preparación. En las cuatro respuestas web artificiales persistidas en la última comprobación de equivalencia, preparación: **0,120–0,280 ms** y forward residente: **13,532–15,869 ms**. Son observaciones individuales CPU, sin calentamientos ni valor estadístico de benchmark. I/O/carga y trayecto HTTP no tienen una serie persistida validada en ese recuento y no se les atribuye una cifra. El tiempo HTTP incluiría transporte y validación y no equivale al model-only; tampoco se mezcla con los veinte segundos reproducidos. No se deduce speedup frente a GPU. Costes reales de C: `NOT_MEASURED`.

`checkIssue142EquivalenceBrowser.mjs` completó **8 escenarios PASS** en Chrome: carga explícita, cuatro operaciones offline, dos fuentes vía App/consumidor/HTTP, cuatro parejas con diferencias cero, reutilización, transición Directo y respuesta negativa fabricada con scores inválidos. La campaña artificial alcanzó COMPLETED antes de esa última inyección; después quedó deliberadamente **STOPPED con 8/8**, sin nueva reserva. El resultado adverso no se presenta como una campaña aprobada. Evidencia: `browser-equivalence-verified/equivalence-browser.json` y capturas bajo el directorio de revisión. Las respuestas positivas proceden del worker real con pesos fabricados; solo la prueba negativa altera explícitamente la respuesta HTTP.

Sobre las fuentes finales se repitieron también los 17 escenarios de recorrido, 12 de UX y 10 de jerarquía: **47 escenarios Chrome PASS en total**, incluidos los ocho nuevos. Log `browser-all-final.log`; evidencias `browser-main-verified`, `browser-ux-verified` y `browser-hierarchy-verified`. Se usaron los servidores productivos aislados en 4112/5182, `ECG_ISOLATED_TEST=true`, y Chrome con perfil temporal; no se modificaron los servicios del autor en 4000/5173. Entorno: Node 22.23.4, Python 3.12.3, Vite 8.1.3 y Chrome 156.0.8078.47. Zoom nativo 200 % y revisión manual del autor continúan pendientes.

### 17.5 Decisiones exactas que siguen bloqueando C real

| Gate real | Evidencia de lectura | Estado vigente |
| --- | --- | --- |
| FCN seed42/época14, transformación y receta ejecutada | Checkpoint SHA-256 `ec14c35675bf5ebd5200d21bdc93820a1e3b1f28b2a557a86f867bdd431cfff5`; transform `57fb8b4f120fe290ddb1f3198dd875ed2960c7d9862780c2d8cb2c2b710fb4d4`; executed_config `860668abf62374acaf857366ee8658decdb2193c390f9841cdb7e61a0de91ef2`. Comparación por bytes con inventario previo, sin cargar pesos. | PASS de integridad; selección previa conservada, no habilita ejecución. |
| Manifiesto #139 y política temporal | Objetos y hashes del punto 1 inferior; `approved=false / FREEZE_BLOCKED` y `SPECIFIED_PENDING_AUTHOR_REVIEW`. | BLOCKED: falta aceptación vinculada a esos contenidos. |
| Dependencia académica #122 | #139 §§20/25.2; diferimiento aceptado y aplicabilidad `APPLICABILITY_NOT_VERIFIED`. | Falta resolver aplicabilidad y acreditar revisión cuando proceda; no se presume consentimiento. |
| Preregistro de cuatro casos reales | No existe configuración operativa real materializada que ligue cuatro IDs/X/tensores y runtime final con los permisos. | NOT_MATERIALIZED; preparar tras resolver los gates anteriores. |
| Lectura delimitada | Permiso aprobado, no revocado, emitido `2026-10-26T18:54:06Z`, caduca `2026-10-27T18:54:06Z`; hash inferior. | Vigente en el sondeo, sin ampliación ni nueva lectura real en esta ronda. |
| Carga/ejecución y consumo | GO previo condicionado a los gates; §16 registra cero forwards reales y esta ronda añade cero. No se ha activado campaña real ni existe su registro operativo final. | BLOCKED_BEFORE_EXECUTION. No se inventa un contador operativo inicial a partir del ledger de entrenamiento; deberá acreditarse al materializar el preregistro. |

1. Aceptar el objeto preparado de [#139 §22](../ml/issue_139_finalistas_estabilidad_freeze.md) junto con la [política temporal](temporal_policy_10s_nonoverlap_v1.md). El objeto continúa `approved=false / FREEZE_BLOCKED`; la política, `SPECIFIED_PENDING_AUTHOR_REVIEW`. SHA-256 del bloque JSON literal: `2176728a4501ae192c393558e4a37c6968a522299d7317879881ef03935f8322`; identidad canónica de política: `00180f34060389cfcbe3243b803bf1de63f49a80626803687960c61deaf4d731`. La selección seed42/época14 y NO_REFIT ya existe: no se vuelve a decidir.
2. Resolver `APPLICABILITY_NOT_VERIFIED` de la revisión académica del diferimiento #122 en #139 §§20/25.2. **El diferimiento ya está aceptado**; falta establecer si requiere revisión académica y documentarla cuando proceda. No se presume aprobación del tutor ni se inventa una obligación incondicional.
3. Materializar el preregistro operativo exacto y comprobar la aplicabilidad del **GO condicionado ya existente**: cuatro casos 100/203 × `[0,3600)`/`[3600,7200)`, dos rutas, ocho forwards como máximo, CPU FP32/cuatro hilos y tolerancias cero. Debe vincular identidades de ventanas/X/tensor, modelo, preparación, runtime final, autoridad, vigencia y registro persistido. No se pide un consentimiento genérico duplicado ni se amplía el cupo. No se ha materializado una aprobación real en esta ronda.

El permiso de lectura existente conserva SHA-256 `f88f18287dc7b3e59e65f4dc559e32105144f61b8fd77368bd13458d19ad23ea` y vencimiento **27/10/2026 18:54:06Z**. No fue renovado. Su vigencia no habilita cargar ni inferir FCN; después de vencer requeriría una decisión expresa nueva para leer. #143 A2 solo condiciona habilitar clasificación ADC, no la lectura Replay visual ni la comparación mínima MLII. Tras C aún procede revisión final del autor y autorización administrativa por separado.

### 17.6 DoD contrastada sin inventar requisitos literales

Fuente: cuerpo local `08_S10-08.md`, del paquete Sprint 10 marcado NO_PUBLICADA, y encargo vigente del autor; no se afirma verificación remota de GitHub. Las citas son obligaciones de esa prosa; las filas son un desglose de comprobación, no una numeración original.

| Obligación textual | Implementado | Ejecutado | Verificado | Pendiente |
| --- | --- | --- | --- | --- |
| «Servicio y dos Replay realmente integrados» | App/servicio y ambos recorridos, FCN solo para perfil compatible | Fixtures CPU/HTTP/Chrome; lectura real histórica §16 | Ingeniería en alcance ensayado | C con FCN real; revisión del autor |
| «matriz E2E y equivalencia documentada» | Dos lectores/rutas y cuatro parejas persistidas | Comparación artificial independiente | Igualdad exacta y STOP adverso | Cuatro parejas reales NOT_PERFORMED |
| «anotaciones separadas y estados de error comprobados» | Sidecar, procedencia, nulidad y errores | Regresiones y negativos | PASS técnico | Validación real circunscrita a C |
| «Capturas sin referencia clínica no acreditan acierto diagnóstico» | expected ausente y abstención ADC | Capturas artificiales | PASS como límite | No se atribuye eficacia clínica |
| «Solo API/fixtures = PARTIAL, no integración real completa» | Estado explícito | Sin C real | PARTIAL conservado | No cerrar por la sola ingeniería |
| «Evidencias: fuentes/tests, contrato, versión, registros de equivalencia, demo técnica y límites de disponibilidad» | Fuentes, registros, scripts e inventario | Pruebas de esta adenda | Hashes y alcance identificados | Evidencias reales de C |
| «Contrastar cada requisito anterior con su evidencia real; distinguir ingeniería, ejecución y validación» | Esta matriz | Comparación documental | Procedencia separada | Aceptación final |
| «Revisar y aceptar la DoD final antes de marcar Done; registrar PARTIAL/BLOCKED/NOT_PERFORMED cuando falten requisitos» | Estado PARTIAL/C BLOCKED | No se acepta en nombre del autor | Sin cierre ni Done | Decisión expresa posterior |
| «Identificar fuentes, pruebas efectivamente ejecutadas, versiones, límites y pendientes; sin datos privados o artefactos pesados publicados» | Informe e inventario/diff | Verificación local | Privados excluidos, índice vacío | Publicación solo con autorización |

### 17.7 Arranque, revisión del autor y entrega

Se usa la aplicación habitual. Desde la raíz, en dos terminales independientes:

```bash
cd backend && npm start
```

```bash
cd frontend && npm run dev
```

Abrir `http://localhost:5173`. Reiniciar el backend propio si estaba ejecutando la versión anterior; durante esta revisión Codex solo detuvo sus servidores aislados. No hace falta otra aplicación ni descargar ejemplos a mano.

1. En **Replay → MIT-BIH → Configurar análisis**, preparar comparación artificial. Debe indicar datos/pesos fabricados y consumo 0/8; no carga el modelo automáticamente.
2. Pulsar **Cargar modelo de comparación** y después **Ejecutar vía offline**. Debe quedar 4/8, sin parejas completas.
3. Cargar los casos 100 y 203 mediante los botones de comparación y reproducir cada uno hasta 20 s. Ver referencia ficticia separada de salida fabricada, tiempos de cada intervalo y cuatro parejas coincidentes al alcanzar 8/8. Pausa/seek/reinicio conservan soporte; una consulta repetida indica resultado conservado y no aumenta el consumo.
4. Volver a Directo y abrir Información técnica: no debe mostrar fragmento o contexto causal de la referencia retenida. Volver a una referencia vigente debe conservar el estado adecuado. La prueba de caducidad con captura activa está automatizada con reloj/permiso artificial: no hay que renovar el permiso real para probarla.
5. Capturas/CSV siguen disponibles mediante ejemplos artificiales, con abstención ADC. Revisar una scrollbar, temas y teclado. Zoom **nativo** de Chrome al 200 % sigue pendiente del autor; CSS zoom no se presenta como equivalente.

La propuesta de PR es documentalmente parcial/Draft, con `Refs #142`; no solicita merge ni cierre. Inventario, hashes y diff incremental sin staging: `/tmp/issue142-integral-20261026-223539/`. Los paquetes artificiales, resultados y permisos quedan privados e ignorados. Ledger histórico: 66 eventos, cero activos, SHA-256 `567184660bd6aefe02699ab07ab116a2ddc301a7c3428e93a0978fd697d592ae`. Presupuesto científico y artefactos originales intactos; cero forwards reales nuevos.

**Dictamen: ingeniería A–E preparada para revisión; C real BLOCKED/NOT_PERFORMED y DoD #142 PARTIAL.** No hay staging, commit, push, PR, merge, cierre ni cambios remotos. Se conservan 10 h previstas como antecedente, horas reales NO_REPORTADAS y corte 25/10 sin ampliación; la corrección está fechada el 26/10.

### 17.8 Propuesta de PR, sin publicación

Título: `fix(web): corregir contexto de Replay y verificar equivalencia artificial (#142)`.

Descripción propuesta:

> Corrige la caducidad de referencias inactivas y la metadata retenida al cambiar de fuente. Hace coherentes capacidades y consumo con el estado persistido y conecta una comparación explícita offline/web desde la aplicación, con validación estricta de respuestas y parada durable ante discrepancias.
>
> Verificación: 279 pruebas frontend, 116 backend y 83 Python PASS; 47 escenarios Chrome PASS; lint, build e integridad local. Cuatro parejas artificiales coinciden exactamente mediante adaptador offline independiente y Replay → consumidor #141 → HTTP → worker. Los pesos y señales de esta comprobación son fabricados; se conserva el resultado adverso de STOP probado después de completarlas.
>
> C real permanece BLOCKED/NOT_PERFORMED y la DoD integral PARTIAL. Pendientes la aceptación del manifiesto/política, resolver la aplicabilidad de revisión académica de #122 y materializar el preregistro final bajo el GO condicionado existente; después, ejecutar C cuando sea aplicable y obtener revisión final del autor. No se habilita clasificación ADC ni acceso al test. Ledger, modelos y datos originales intactos; evidencias privadas excluidas de Git.
>
> Preparar como Draft. Esta entrega no solicita merge ni cierre.
>
> Refs #142

## 18. H142-ESTADO-TARDIO y paquete actualizado de revisión — 26/10/2026

### 18.1 Base, causa y reparación focalizada

Autoridad: `Prompt_Codex_Issue142_Estado_Tardio_y_Paquete_Final.md`, facilitado por el autor. Se comprobó la rama `feat/issue-142-inferencia-replay-dos-fuentes` y HEAD `c6f875767cdbcd0db8b0f0c98677fed3b93b9506`, con índice vacío y 25 archivos pendientes deliberados de la entrega anterior. Se conservaron y copiaron, con inventario de hashes, a `/tmp/issue142-late-status-20261026-234005/before/`. No se consultó el remoto ni se descartó trabajo. Las secciones 1–17 permanecen intactas respecto a esa copia; solo se actualiza la cabecera y se añade esta adenda.

El hook aceptaba cualquier snapshot mientras estuviera montado: una respuesta COMPLETED retenida podía sustituir a STOPPED ya recibido. La reproducción es técnica y no demuestra reactivación del servidor ni nuevos forwards. Se conservaron expectativas correctas que fallan antes del cambio: la primera ronda estable de 15 regresiones tuvo 10 FAIL y 5 PASS; la ampliación final contiene 16 casos.

`useInferenceService` comprueba ahora **secuencia de consulta y generación de contexto** tanto en éxito como en error. Preparar, cargar, ejecutar la ruta offline, detener y limpiar el efecto invalidan observaciones anteriores; aceptar una respuesta de acción invalida también los GET iniciados durante su espera. Las continuaciones de capacidades y de acciones antiguas quedan descartadas. La parada aborta la petición local anterior, pero la validación al resolver sigue siendo necesaria aunque el transporte ignore la cancelación. No se añade polling ni inferencia implícita.

Las fuentes solo se conservan si coinciden autorización **y manifiesto** de la campaña vigente. El cliente utiliza esa misma pareja para cambiar de contexto; una identidad nueva legítima puede reemplazar un estado STOPPED, sin bloqueo permanente local. Un refresco ordinario de la misma campaña conserva fuentes, selección e historial.

Cambios incrementales de esta intervención: `useInferenceService.js`, `inferenceClient.js`, el registro de `runTests.js`, una fixture de `issue142Mode.test.js`, este informe y los nuevos `inferenceServiceStatus.test.js` y `checkIssue142StatusRaceBrowser.mjs`. La fixture anterior no declaraba manifiesto; se añadió únicamente su hash artificial, conservando las aserciones originales. Backend, productor Python, recetas, #139, señal/pulso y estilos no cambian en esta intervención.

### 18.2 Pruebas efectivamente realizadas y procedencia

| Comprobación final | Resultado y alcance |
| --- | --- |
| `npm --prefix frontend test` | **295 PASS**, cero fallos/omisiones: 279 anteriores y 16 nuevas. Hook, cliente y API productivos con planificador CPU y promesas HTTP controladas; no equivale a React DOM. |
| Test nuevo independiente | **16 PASS**, también ejecutado desde la copia del paquete mediante `node --test frontend/src/lib/inferenceServiceStatus.test.js`. Registrado en `runTests.js`. |
| Chrome: respuesta atrasada | **3 PASS**, App productiva con snapshots HTTP negativos explícitamente fabricados y retrasados: COMPLETED→STOPPED, PENDING→COMPLETED y NOT_PREPARED tras preparación. Cero solicitudes de carga/forward; estado real del backend intacto. Los contadores inyectados no son consumos medidos ni una campaña científica. |
| Chrome: regresiones afectadas | **47 PASS** adicionales: 8 de equivalencia artificial, 17 de recorrido, 12 UX y 10 jerarquía, todos sobre el frontend final. Las respuestas positivas de equivalencia proceden del worker con pesos fabricados; el caso adverso posterior conserva STOP. No se acredita C real. |
| Python incluido en el paquete | **34 PASS**: 12 de `test_web_fcn_inputs` y 22 de `test_web_fcn_worker`, ejecutados desde la copia aislada con fixtures CPU. Productor y pruebas coinciden por bytes con la entrega anterior. |
| Lint / build / whitespace | PASS sobre el árbol final. |
| Backend y otros puentes | Los 116 PASS backend y 83 PASS Python de §17 son históricos; de esos 83 se reejecutan los 34 anteriores. No se suman rondas ni se presentan los 49 restantes o backend como reejecutados ahora. |

Las 16 regresiones cubren ambos órdenes de resolución, errores obsoletos, preparación/parada intercaladas, desmontaje y nueva sesión, cleanup→setup de StrictMode, fuentes/selección/historial, cambio independiente de autorización o manifiesto, acción supersedida y capacidades antiguas. Los refrescos por sí mismos no cargan ni infieren. Una revisión estática independiente focalizada no encontró otro defecto material; no constituye ejecución de tests por el revisor.

Se conservan los diagnósticos iniciales. Una primera versión del guion de regresión esperaba una continuación obsoleta y agotó su espera; se sustituyó esa espera por una aserción determinista, sin cambiar el comportamiento exigido. La batería completa detectó la fixture sin manifiesto indicada en §18.1. Al verificar la copia del paquete faltaban primero módulos de apoyo y después la configuración pública `preparacion_perfiles_v1.json`; ambos fallos de empaquetado se conservaron, se incluyeron sus dependencias originales sin modificarlas y la ronda final pasó. No se ocultaron fallos relajando guardas.

Entorno: Node 22.23.4, npm 10.9.9, Python 3.12.3, NumPy 2.4.4, PyTorch 2.10.0+cu128 utilizado exclusivamente en CPU, Vite 8.1.3 y Chrome 156.0.8078.47. Navegador aislado en 4114/5184 con `ECG_ISOLATED_TEST=true` y perfil temporal; se detuvieron solo los procesos de esta revisión. No se afectaron los servicios del autor en 4000/5173. Zoom nativo 200 % continúa NOT_PERFORMED; las aproximaciones CSS siguen identificadas como tales.

### 18.3 Paquete y comprobación manual mínima

Paquete: `/tmp/issue142-late-status-20261026-234005/Issue142_Estado_Tardio_Revision.zip`. Su `INVENTARIO.json` identifica rutas, SHA-256 y bytes de los fuentes y evidencias incluidos; `RESULTADOS.json` y `README.txt` registran comandos, resultados, entorno y límites. `diff-incremental.patch` representa solo esta intervención respecto a la copia previa, incluidos archivos nuevos; no confunde todo el diff contra HEAD con el cambio focalizado. El inventario es identificación de contenido, no firma ni aprobación.

Se incluyen las rutas solicitadas del worker, entradas offline, sus dos tests, runner/hook/pruebas frontend, escenario Chrome nuevo, cuatro módulos backend e informe final. Se añaden las dependencias fuente indispensables y la configuración pública de perfiles, identificadas como apoyo sin modificación. El test nuevo del hook y los dos tests Python pueden ejecutarse desde esa copia; `npm test` completo y las comprobaciones de navegador requieren el repositorio completo y sus dependencias, no se finge que el ZIP parcial es una aplicación desplegable. No contiene permisos operativos, pesos, amplitudes, `.env`, credenciales, datos clínicos, node_modules, dist ni estado de campañas. Los registros y capturas de equivalencia anteriores con payloads se conservan fuera del ZIP; se aportan logs técnicos y los tres casos negativos de estado sin amplitudes.

**Se ha modificado el frontend**, sin añadir botones ni cambiar su distribución. Para revisión manual basta reiniciar Vite o recargar la pestaña servida por la versión actual, abrir Replay → MIT-BIH → Configurar análisis y comprobar la conservación de fuente/selección al actualizar y cambiar de modo. La carrera exacta está cubierta por el script negativo, que demora HTTP de forma controlada; no requiere que el autor consuma una campaña para reproducirla. No hay que repetir #141. Arranque habitual de §17.7 conservado: `cd backend && npm start` y, en otra terminal, `cd frontend && npm run dev`.

### 18.4 Integridad y dictamen vigente

Se conservan por bytes ledger científico, datos, recetas, modelos, autorizaciones existentes, #139 y política temporal. Ledger: 66 eventos, cero activos, SHA-256 `567184660bd6aefe02699ab07ab116a2ddc301a7c3428e93a0978fd697d592ae`. Esta intervención no lee amplitudes reales ni ejecuta FCN entrenada, test, CUDA, entrenamientos, QRS o nuevas reservas científicas. Las operaciones de navegador de equivalencia usan otra campaña artificial de prueba, sin reiniciar ninguna campaña consumida.

Los gates reales de §17.5 siguen vigentes: aceptación vinculada al manifiesto #139 y política temporal; resolver aplicabilidad de revisión académica del diferimiento #122 ya decidido; materializar el preregistro final de cuatro casos bajo el GO condicionado existente y acreditar su consumo/permisos antes de ejecutar. No se concede aprobación del tutor ni se renueva el permiso de lectura, que vence el 27/10/2026 18:54:06Z. Replay de originales autorizado, equivalencia artificial y C real siguen siendo tres niveles de evidencia distintos.

**Dictamen: H142-ESTADO-TARDIO corregido y paquete verificable preparado para revisión; C real BLOCKED/NOT_PERFORMED, DoD #142 PARTIAL.** Índice vacío y HEAD conservado; sin staging, commit, publicación, PR, merge, cierre ni cambios remotos. Horas reales NO_REPORTADAS; no se modifica el corte del sprint ni se acepta la DoD en nombre del autor.

## 19. Cabecera, preparación real y cierre funcional condicionado — 27/10/2026

### 19.1 Autoridad y comprobaciones del autor

Encargo: `Prompt_Codex_Issue142_Cierre_Funcional_Zoom_y_Fase_C.md` y mensaje expreso del autor del 27/10/2026. Rama comprobada `feat/issue-142-inferencia-replay-dos-fuentes`, HEAD `c6f875767cdbcd0db8b0f0c98677fed3b93b9506`, índice vacío y 28 archivos pendientes al comenzar. Se conservaron en `private/issue142/closure-20261026T234502Z/before/`, con inventario previo. El nombre del directorio usa UTC; la intervención corresponde al 27/10 en Europe/Madrid. Sin verificación remota ni descartes. Las secciones 1–18 se conservan; solo cambia la cabecera y se añade esta adenda.

| Comprobación comunicada | Estado y procedencia |
| --- | --- |
| Actualizar lista | `PASS_AUTHOR_ATTESTED`: conserva Referencia artificial B y selección. No acredita invariancia numérica de X por una imagen. |
| Replay → Directo → Replay | `PASS_AUTHOR_ATTESTED`: funciona y recupera la referencia. No se pide repetirla. |
| Información técnica en Directo | Evidencia del autor: Directo/A0, ADC sin calibrar, cero muestras, analítica reset y sin reloj/época/fragmento MIT-BIH retenidos. |
| Información técnica al regresar | Evidencia del autor: Referencia artificial B, MLII/mV, 9.000 muestras, 360 Hz, 25 s y reloj/época propios. |
| Zoom nativo 200 %, antes de la corrección | `FAIL_AUTHOR_OBSERVED_LAYOUT`: solapamiento superior efectivamente observado. Ya no es una prueba no realizada. |

La fecha acreditada de comunicación/documentación es 27/10; la hora y fecha exactas del ensayo, versión de Chrome y hash del árbol probado por el autor no están acreditados. Estas observaciones no son pruebas ejecutadas por Codex ni aceptación de la DoD integral. La cola incompleta `[20,30)` del ejemplo de 25 s conserva su aviso correcto; no se modificó ni se inventaron muestras.

### 19.2 H142-ZOOM-200-CABECERA: causa, cambio y límites

La cabecera es un grid dentro de `.research-monitor`, contenedor flex vertical. Al ocupar varias filas en pantalla completa, su `flex-shrink:1` permitía comprimir la caja hasta el mínimo de 68 px, manteniendo controles fuera de ella; el contenido comenzaba antes de terminar esos controles. Caso reproducido: viewport CSS 825×464, cabecera hasta y=68, botones hasta y=108 y workspace desde y=68. La geometría y la captura muestran el solapamiento; no se atribuye el aviso nativo de Chrome a la aplicación.

Cambio mínimo: **una regla `flex-shrink: 0` en `.app-header` de `frontend/src/styles/app.css`**. La altura real de sus filas queda reservada antes del contenido. No cambia tipografía, escala, z-index, controles, offsets, curvas, reloj, retardo, pulso o permisos. Las ocho combinaciones al 100 % mantienen la disposición: variación máxima de altura de 0,046875 px CSS por eliminación del encogimiento subpíxel; no se declara igualdad de píxeles absoluta.

`checkIssue142HeaderLayoutBrowser.mjs` mide caja de cabecera, botones, inicio del contenido/lateral, desbordamiento horizontal y diálogo productivo abierto/cerrado con teclado, con máximo un contenedor de scroll. Matriz: ambos temas, normal/pantalla completa, referencias 1649×928 y 1366×768 al 100 % y con viewport CSS reducido a 825×464 y 683×384, más dos casos de estrés 960×480. **Antes: 6 FAIL / 12 PASS; después: 18 PASS.** Evidencia persistente `header-before/`, `header-after/` y `layout-comparison.json`.

La reducción de viewport mediante CDP es una **aproximación del espacio disponible**, no zoom nativo. Ctrl+Plus en Chrome headless no modificó `innerWidth`, DPR ni escala visual; no hay teclado de escritorio virtual disponible. No se usaron CSS zoom, transform ni pageScaleFactor para declarar zoom nativo. Estado posterior: `CORRECTED_GEOMETRY / NATIVE_AUTHOR_RECHECK_PENDING`. La única comprobación manual nueva es recargar el frontend corregido, activar pantalla completa y zoom nativo 200 %, en ambos temas, y verificar que los botones quedan encima del contenido sin solapamiento. No se repiten selección/lista ni modos ya acreditados.

### 19.3 Preparación real independiente, sin ejecución de FCN

Se revalidó con los componentes productivos el permiso de lectura existente antes y después de preparar los casos. SHA-256 `f88f18287dc7b3e59e65f4dc559e32105144f61b8fd77368bd13458d19ad23ea`, vigente hasta **27/10/2026 18:54:06Z, 19:54:06 Europe/Madrid**. No se renovó. Cubre solo 100/train y 203/validation, visible `[0,7200)`, sucesor causal 7200 fuera de X/dibujo y lectura física de los originales/arrays completos de esos dos registros requerida por #125 para integridad, además de sus metadatos/anotaciones de desarrollo. No se abrieron otros registros, test ni capturas personales.

Se prepararon por dos recorridos independientes las cuatro entradas: adaptador offline y puente → Replay → consumidor #141. Coinciden exactamente X float64, ticks e índices int64, y sus hashes concuerdan con la evidencia histórica. Se calculó también el hash esperado del tensor float32 mediante la preparación congelada y el normalizador original, sin importar Torch, deserializar pesos o construir el modelo. Esto no acredita todavía el tensor efectivamente utilizado por una inferencia.

| Caso fijo | Registro/split | Intervalo ticks | SHA-256 de X float64 | SHA-256 esperado del tensor float32 |
| --- | --- | --- | --- | --- |
| C142-100-000000-003600-v1 | 100/train | `[0,3600)` | `23bfeaa0b84e587592b9df29471343d99737605a25bc31dbd6d7c6c25435f570` | `611b6b21255898d6aea4dad6b77dc0d6767ac6acb7a65e7497dc3c76a37d1a54` |
| C142-100-003600-007200-v1 | 100/train | `[3600,7200)` | `8f09e5e0c0c219863c8738dd922b1f78580b287f10c60116d9ba1fa12648bd17` | `151f15efe671ed2026d2a0d3c0bde2ff4e5a18135e119bd93837140d1362d359` |
| C142-203-000000-003600-v1 | 203/validation | `[0,3600)` | `5737f80efdd2b2d6f56e5b32f623daf330f491dbf2c650018ad1a264f97779a7` | `a1a612d67ec02a513cf9f55d36785d2280b67468ad526479afef78302c954f8f` |
| C142-203-003600-007200-v1 | 203/validation | `[3600,7200)` | `9e42cf1358996479527fd3eed8873672ab5933b5ac6913fbdde66949b61c8a01` | `e7e3c4f3d75ac476073acca432b68c19ede2e2850d94c8ae0cb6e90b0013b23f` |

Preregistro propuesto `private/issue142/closure-20261026T234502Z/preregistration-proposed.json`, SHA-256 `d4d5c33054b60c2cac73a4cfa2d326992d3239e8e47d98da7b9f015c2771a5c7`, estado `PREPARED_NOT_APPROVED`, `approved=false`. Contiene las cuatro identidades window_id productivas completas, modelo/normalizador/configuración/receta fijados, mapas runtime y objetos de aprobación. No es un fichero de autorización ejecutable. Preparación efectiva: 27/10/2026 00:50:16 Madrid; resultados en `authority-preparation-result.json`. Solo se conservaron metadatos y hashes, no amplitudes/payloads.

La identidad del mapa runtime de ocho fuentes permanece `e554f7d61765a08110121ab98e8b194a4f1f5c8cfca0e10c3b36d3183bea9b2a`. FCN sigue siendo seed42/época14 original y NO_REFIT_THIS_VERSION; no se vuelve a elegir. Dispositivo previsto CPU, FP32, batch1 y cuatro hilos, clases N/AFIB, offline+web, tolerancias cero y máximo **ocho forwards totales de la campaña**, sin warmups ni retries. La comprobación de entrada no consume ese cupo. C real sigue **NOT_PERFORMED: cero cargas y cero forwards nuevos**. No se han medido costes reales de carga/modelo/trayecto web; siguen NOT_MEASURED. Los tiempos de pruebas artificiales no los sustituyen.

### 19.4 Ficha única y decisiones que faltan

La ficha vigente completa está en `private/issue142/closure-20261026T234502Z/authority-pending-decisions.md`, SHA-256 `f72f34f6a70d62570c4885822971695db4ca86b237f5dfad0236dad31bbd7744`; se incluye como propuesta no emitida en el paquete de revisión. Actualiza §17.5 con objetos, algoritmos de hash, fuentes, resultados adversos y textos de aceptación. No contiene aprobaciones concedidas.

| ID estable | Clasificación y decisión concreta | Objeto y efecto |
| --- | --- | --- |
| H142-D01-MANIFEST-POLICY | **Falta decisión del autor.** Aceptar ambos contenidos identificados, con sus resultados adversos y límites. | [#139 §22](../ml/issue_139_finalistas_estabilidad_freeze.md): documento `e8f4a91b2fe8561a80587d1a8f41d57bdd9540c89da9d4f6501b2a0a23f57700`, bloque JSON literal `2176728a4501ae192c393558e4a37c6968a522299d7317879881ef03935f8322`; [política](temporal_policy_10s_nonoverlap_v1.md): documento `bc201207cdeb38db8d7b6edd03cda34a34a475f097d8a0cb689871132ae9bd5c`, objeto canónico `00180f34060389cfcbe3243b803bf1de63f49a80626803687960c61deaf4d731`. Siguen approved=false/FREEZE_BLOCKED y SPECIFIED_PENDING_AUTHOR_REVIEW; no se halló aceptación posterior válida. |
| H142-D02-122-APPLICABILITY | **Falta aclaración/evidencia académica aplicable.** Aportar hechos que permitan documentar NOT_APPLICABLE, o revisión pertinente que acredite REQUIREMENT_SATISFIED; si resulta necesaria y no existe, REQUIRED_PENDING_TUTOR_REVIEW. | #139 §§20/25.2, decisiones de tutoría y alcance contrastados en la ficha. El diferimiento ya está aceptado: no se pregunta de nuevo. No se inventa aprobación de Roberto, necesidad incondicional de correo ni una dispensa. |
| H142-P03-PREREG-GO | **Preparación terminada; activación condicionada.** No requiere otro GO genérico duplicado. | GO anterior condicionado comprobado, cuatro casos fijados y campaña propuesta estable `issue142-real-c142-fcn42-epoch14-v1`. Al acreditar D01/D02 se materializan sus constancias y el preregistro operativo antes del forward, bajo esa misma identidad y máximo ocho total; vigencia no superior a 24h ni al permiso de lectura utilizado. |
| H142-D04-READ-RENEWAL | **No pendiente en este sondeo.** Solo pasa a ser decisión si vence el permiso antes de C. | Vencimiento 27/10 19:54:06 Madrid; renovación delimitada propuesta en la misma ficha, no emitida. No cambia identidad/histórico ni reinicia consumos. |

No existe configuración/estado operativo real localizado ni variable de activación aplicable. Por tanto, consumo operativo observado **null / NOT_MATERIALIZED**; el antecedente documental es cero y esta preparación añade cero. No se fabrica un contador persistido cero. Inmediatamente antes de cualquier ejecución se revalidarán permisos, estados/aliases, cupo, hashes, recursos y exclusión real; no se crea un ID alternativo para recuperar un consumo. El sondeo CPU dispone de 16 hilos lógicos; RAM disponible pasó de 3,587 GiB durante las pruebas a 4,952 GiB tras detener solo sus procesos. Es una observación, no disponibilidad futura. No se inicializó CUDA ni se modificó el ledger.

**Solo D01 y D02 faltan como decisiones/evidencias humanas actuales.** C no se ejecuta porque no están acreditadas, aunque las entradas ya estén preparadas y exista el GO condicionado. #143 A2 se mantiene como requisito de habilitar clasificación ADC, sin impedir la comparación mínima MLII ni el Replay visual con expected=null. La aceptación final de #142 continúa pendiente y no se deduce de las dos comprobaciones manuales.

### 19.5 Verificaciones finales y niveles de evidencia

| Batería sobre el árbol final | Resultado efectivo |
| --- | --- |
| Frontend completo | **295 PASS**, cero fail/skip; incluye caducidad, fuentes, modos/seek y respuestas tardías. |
| Backend artificial | **116 PASS**: 7 capturas, 11 coordinador, 1 HTTP, 50 executor, 12 permisos y 35 servicio; presupuesto/STOP incluidos. |
| Python artificial, módulos separados | **83 PASS**: 34 adaptador, 6 puente #141, 9 puente web, 22 worker y 12 entradas. |
| Chrome, geometría nueva | **18 PASS**, con mediciones antes/después; viewport aproximado, no zoom nativo. |
| Chrome, regresiones afectadas | **50 PASS**: 3 snapshots negativos tardíos, 8 equivalencia con pesos fabricados, 17 recorrido, 12 UX y 10 jerarquía. |
| Lint, build, whitespace | PASS; sin dependencias nuevas. |
| Lectura real delimitada | Cuatro parejas de entradas exactas y cuatro tensores esperados fijados, sin modelo. No se presenta como equivalencia de predicciones. |
| FCN entrenada / aceptación final | **NOT_PERFORMED / PENDING**, respectivamente. |

Son 494 tests CPU distintos y 68 escenarios de navegador de esta ronda, no acumulaciones de rondas previas. Se separan: planificadores/fixtures CPU; snapshots negativos de HTTP; aplicación/servidor/worker productivos con datos y pesos fabricados; lectura real sin FCN; C entrenada no ejecutada; y observaciones manuales del autor. La equivalencia artificial conservó cuatro parejas y ocho rutas, seguida de STOP deliberado por su prueba adversa; no acredita la campaña real.

Comandos: `npm --prefix frontend test`, `npm --prefix frontend run lint`, `npm --prefix frontend run build`; cada `backend/test/*.test.js` mediante `node --test` en proceso aislado; los cinco módulos Python anteriores mediante `.venv-ritmos/bin/python -m unittest discover -s ml/tests -p '<archivo>.py' -v` en procesos separados y solo fixtures. Se conservaron el fallo inicial del intérprete del sistema sin NumPy y el primer evento Enter incompleto del guion Chrome; se corrigieron el intérprete y el guion, sin relajar expectativas del producto. La comparación al 100 % detectó la diferencia subpíxel declarada, no se ocultó como igualdad exacta.

Entorno: Node22.23.4, npm10.9.9, Python3.12.3, NumPy2.4.4, Torch2.10.0+cu128 utilizado solo CPU, Vite8.1.3 y Chrome156.0.8078.47. Chrome usó servidores productivos aislados 4116/5186 y perfil temporal, sin biblioteca personal ni MQTT; solo sus procesos se detuvieron. No se presenta esa prueba como sesión manual del autor en los puertos habituales.

### 19.6 Matriz final de DoD y entrega propuesta

Fuente de contraste: prosa original de #142 facilitada en el contexto y copia local `08_S10-08.md` marcada NO_PUBLICADA, junto con el encargo vigente. No se afirma una verificación remota de GitHub. Los controles siguientes son un desglose de obligaciones, no una nueva enumeración literal.

| Obligación | Implementado / ejecutado / verificado | Pendiente |
| --- | --- | --- |
| Frontera mínima y preparación/modelo con versión/hash | Servicio integrado al backend; carga explícita y artefacto original fijado. Fixtures y worker artificial comprobados. | Activación/carga de FCN real bajo gates. |
| Dos Replay adaptador → consumidor → servicio → interfaz | Referencia y Capturas/CSV operativos con fixtures, parser, identidades, errores y controles E2E. Lectura real 100/203 circunscrita al permiso. | No se atribuye clasificación ADC; #143 A2 sigue independiente. |
| X sin etiquetas/grupo/rutas como features | Proyección y preparación verificadas; anotaciones sidecar, expected=null sin referencia. | No se afirma acierto diagnóstico de capturas. |
| Pausa, seek, velocidades, lotes, fuentes/modelos, respuestas tardías, cola/errores | Regresiones CPU/Chrome vigentes; observaciones del autor sobre lista y modos registradas por separado. | Solo revisión nativa focalizada del layout corregido. |
| Cabecera accesible sin solapamiento observado | Regla mínima y 18 casos de geometría, teclado y scrollbar única. | Zoom nativo posterior a la corrección: verificación del autor, sin repetir #141. |
| Fase C: mismas entradas, tolerancias predeclaradas y equivalencia offline/web | Cuatro entradas y tensores esperados preparados; comparación artificial probada. | D01/D02; materialización bajo GO condicionado y cuatro parejas de predicciones FCN reales. No es PASS científico. |
| Revisar I/O #125 y autorización/identidad/integridad | Lectura física adicional acreditada por permiso específico vigente; no EOF ficticio ni tick7200 en X. | Revalidar vigencia antes de ejecutar; renovar solo si caduca. |
| Evidencias, demo técnica, costes y límites de disponibilidad | Fuentes/tests/hashes, logs persistentes, ficha y paquete; costes artificiales separados. | Costes reales C NOT_MEASURED y evidencia de ejecución. |
| Contrastar requisitos y distinguir ingeniería, ejecución y validación | Esta matriz y procedencias separadas. | Revisión/aceptación final expresa del autor. |
| Identificar fuentes/versiones/límites, excluir datos privados y no marcar Done sin DoD | Inventarios/diff/paquete saneado; ledger/modelos/datos intactos. | Publicación e integración posteriores autorizadas. |

Estado global: **PARTIAL / BLOCKED_PENDING_AUTHOR_DECISIONS**. No queda una corrección de implementación demostrada pendiente; sí C real, dos decisiones acreditables, revisión nativa del layout y aceptación final. No se declara READY_FOR_AUTHOR_ACCEPTANCE integral ni cierre de #142.

Cambios incrementales de esta intervención: `frontend/src/styles/app.css`, el nuevo `frontend/scripts/checkIssue142HeaderLayoutBrowser.mjs` y este informe. La entrega anterior permanece conservada. Ledger: 66 eventos, cero activos, SHA-256 `567184660bd6aefe02699ab07ab116a2ddc301a7c3428e93a0978fd697d592ae`; modelos, datos, recetas, split, autorizaciones, #139 y fuentes runtime sin cambios. Sin staging, commit, push, PR, merge, cierre o actualización de Projects.

Resumen/inventario, diff incremental, comandos/logs, ficha única, preregistro propuesto y paquete de revisión quedan persistentemente en `private/issue142/closure-20261026T234502Z/`, comprobado como ignorado. Paquete saneado `Issue142_Cierre_Funcional_Revision.zip`: fuentes finales y evidencia técnica, sin ECG, pesos, permisos operativos, estados de campaña, credenciales ni otros archivos pesados. No depende de conservar `/tmp`.

Arranque habitual desde la raíz, en terminales separadas: `cd backend && npm start` y `cd frontend && npm run dev`; web `http://localhost:5173`, API4000. Recargar el frontend para ensayar la cabecera corregida; lista y modos ya están acreditados y no se solicitan otra vez.

Se conservan **10 h previstas** y horas reales **NO_REPORTADAS**. No se modifica Estimate ni el corte del Sprint10 del 25/10. Tras decisiones y recursos disponibles, la activación/C/revisión documental podría requerir aproximadamente 1–2 h humanas si no aparece un defecto nuevo; es estimación de trabajo pendiente, no horas realizadas ni duración medida del modelo. La espera académica no tiene una estimación acreditada y queda fuera.

Propuesta de commit: `feat(web): integrar Replay y preparar equivalencia FCN (#142)`.

Propuesta de PR **Draft**, destino **develop**. Título: `feat(web): integrar Replay y preparar equivalencia FCN (#142)`.

> Integra los dos Replay con el consumidor #141 y el servicio existente, con resultados alineados, referencias separadas y abstención ADC. Corrige contexto/caducidad, respuestas de comparación obsoletas y el solapamiento de cabecera al ocupar varias filas; conserva la distribución señal/pulso y los controles actuales.
>
> Verificación: 295 tests frontend, 116 backend y 83 Python PASS; 68 escenarios Chrome PASS, con datos/pesos fabricados y geometría por viewport. Las observaciones manuales del autor de lista y modos se registran por separado. El fallo previo de zoom nativo al 200 % queda documentado; la corrección pasa geometría automatizada y requiere revisión nativa posterior focalizada.
>
> Se preparan cuatro casos reales 100/train y203/validation bajo permiso de lectura, con IDs/hashes y normalizador original, sin cargar FCN ni ejecutar forwards reales. C sigue NOT_PERFORMED y la DoD PARTIAL/BLOCKED_PENDING_AUTHOR_DECISIONS: falta aceptar manifiesto/política y acreditar aplicabilidad académica de #122, antes de activar el GO condicionado existente. No se altera el diferimiento ya decidido ni se amplía el cupo de ocho forwards totales.
>
> Ledger/modelos/datos originales intactos. Evidencias sensibles excluidas; test reservado cerrado. Preparada como Draft, sin solicitar merge ni cierre.
>
> Refs #142

## 20. Aceptación delimitada D01 y resolución documental D02 — 27/10/2026

### 20.1 Procedencia y resultado de D01

Fuente: mensaje expreso del autor en la conversación activa del 27/10/2026. Acepta los objetos exactos de la ficha de §19 exclusivamente para la integración experimental de #142, reconoce adversos y limitaciones y no declara FCN modelo definitivo del TFG ni impide otras versiones. La hora del mensaje no está acreditada; la constancia y el sondeo se registraron a las **10:48:49 Europe/Madrid**. No se atribuye esta decisión a Roberto ni a una consulta remota de GitHub.

Los cuatro hashes se recalcularon mediante los mismos algoritmos de §19.4 y coinciden; se contrastaron también selección, receta, preparación y geometría temporal:

| Objeto aceptado | SHA-256 verificado |
| --- | --- |
| Documento #139, incluido §22 | `e8f4a91b2fe8561a80587d1a8f41d57bdd9540c89da9d4f6501b2a0a23f57700` |
| JSON literal de #139 §22, UTF-8 entre fences sin salto final | `2176728a4501ae192c393558e4a37c6968a522299d7317879881ef03935f8322` |
| Documento de política temporal | `bc201207cdeb38db8d7b6edd03cda34a34a475f097d8a0cb689871132ae9bd5c` |
| Objeto canónico `rhythm_nonoverlap_10s/1.0.0` | `00180f34060389cfcbe3243b803bf1de63f49a80626803687960c61deaf4d731` |

**H142-D01-MANIFEST-POLICY: PASS.** Constancia documental externa privada `private/issue142/decision-20261027T094229Z/d01-author-record.json`, SHA-256 `70311b6d6ab68665ba6fe37cb07ac0cd4882628e6b75ad55bc8c7bbe8b83844b`. Registra el texto y su alcance; no es un manifiesto operativo aprobado ni permite omitir D02. No se cambian los `approved=false`, FREEZE_BLOCKED y estados históricos de los objetos aceptados. La ficha anterior se conserva como antecedente; D01 ya no se solicita de nuevo.

Se conserva FCN seed42/época14, NO_REFIT_THIS_VERSION, preparación original y política de 10 s no solapados. Los resultados adversos de §19.4 siguen vigentes, incluyendo 0/9 AFIB en 217 y 0/2 en 222 en los controles correspondientes. Esta aceptación no habilita A0/ADC ni demuestra eficacia clínica.

### 20.2 D02: compromiso de tutoría, afectación y resolución propuesta

La fuente de la tutoría es la [adenda post-tutoría del 06/10](decisiones_post_tutoria_2026-10-06.md), transmitida por el autor, contrastada con su aclaración actual; no una nueva aprobación académica firmada o una transcripción remota verificada. Su §E.7, líneas 159–163, exige comparar uno o dos métodos existentes con una aportación propia bajo condiciones controladas. **No exige superar los baselines ni inventar una arquitectura.** La aportación puede residir en preparación, calidad, representación, modelo o decisión temporal.

La documentación permite separar cuatro hechos:

1. [#105 §7](../ml/issue_105_metodos_publicados_comparacion_propia.md), línea 150, y `own_pipeline` de [la configuración congelada](../../ml/configs/rhythm_v1/comparacion_publicada_v1.json), líneas 395–412, concretaron la pregunta propia en el valor incremental de RR automático/G1 frente a G2. No es una exigencia literal de Roberto de utilizar RF-G1G2, sino la concreción posterior elegida para ese compromiso.
2. #105, línea 160, prevé suspender G1 y continuar sin RR si falla el gate. [#121](../ml/issue_121_xqrs_viabilidad_rr.md) aporta ese resultado negativo de calidad. El diferimiento ya aceptado en [#139 §20](../ml/issue_139_finalistas_estabilidad_freeze.md) es defendible, sin repetir QRS o un fit y sin demostrar inutilidad general de RR ni superioridad de G2.
3. Existe comparación RF-G2/FCN y otras redes sobre los mismos 1.154 IDs de validation, split y métricas: [#138 §18.2](../ml/issue_138_andreotti_resnet_ritmos.md), líneas 492–510. Los resultados adversos no la invalidan. G2 forma parte del pipeline documentado; no se afirma que carezca de aportación de ingeniería. Esa comparación **no aísla el efecto incremental G1**, como precisa el mismo informe en la línea 570.
4. No se localiza una decisión posterior que establezca que G2, el estudio negativo QRS y las comparaciones existentes bastan como aportación propia para el compromiso general. [#135 §5](../sprint/issue_135_alcance_recursos_sprint10.md), líneas 106/111, prevé revisión con Roberto cuando se afecten objetivos o compromisos; no impone aprobación del tutor para cualquier integración. Aceptar la DoD de una issue mediante fallo documentado no equivale a esa resolución académica.

**Dictamen: D02_PENDING_ACADEMIC_SCOPE_RESOLUTION.** El diferimiento afecta a la realización de la comparación propia planificada en #105, aunque no incumple una condición de superioridad inexistente. No se acredita `NOT_APPLICABLE` ni `REQUIREMENT_SATISFIED`; tampoco se inventa una obligación universal de obtener otro correo. La aclaración del autor sobre la ausencia de superioridad exigida se incorpora, pero no se convierte en aceptación de una contribución sustitutiva.

**Resolución mínima propuesta, todavía no aprobada:** conservar #122 NOT_PERFORMED/BLOCKED y su pregunta incremental sin responder; presentar como evidencia efectivamente obtenida el estudio negativo de calidad/QRS y la comparación del pipeline G2 con FCN/TCN en condiciones comunes. Determinar expresamente si esa aportación existente satisface el compromiso general. Si supone revisar la concreción acordada, obtener y conservar la revisión académica pertinente. Es una resolución de alcance/afirmaciones, no una propuesta de entrenar de nuevo, cambiar recetas o seleccionar resultados favorables. Si no se acepta esa suficiencia, el objetivo permanece pendiente; no se declara satisfecho para habilitar C.

Texto de consulta preparado, **no enviado**:

> El compromiso era comparar una o dos referencias con la aportación propia en el mismo dataset, partición y métricas, sin exigir superioridad. Están documentadas las comparaciones RF-G2/FCN/TCN y el estudio negativo del gate QRS; G1 quedó suspendido conforme al protocolo y RF-G1G2 no se ejecutó. La pregunta sobre el valor incremental RR sigue sin respuesta. ¿Es suficiente como aportación propia para esta versión el pipeline G2 con esas comparaciones y el estudio de calidad, o debe mantenerse pendiente ese compromiso? No se propone repetir experimentos ni ocultar el diferimiento.

El análisis independiente y sus ocho fuentes con líneas/hashes están en `private/issue142/decision-20261027T094229Z/d02-independent.md` y `.json`, complementados por `d02-complement.md`. Ante la pregunta sobre una decisión posterior que reconociese la suficiencia de la contribución existente, el autor respondió expresamente en esta intervención: **«No existe; deja preparada la consulta de alcance»**. Se conserva esa confirmación y la consulta lista para copiar en `consulta-alcance.md`, sin enviarla ni atribuir una aprobación académica. La única decisión documental no acreditada es ahora D02; no se repiten la aceptación D01 ni el diferimiento de #122.

### 20.3 Estado operativo y resultado de C

Revalidación de solo lectura mediante los validadores productivos: ledger **66 eventos, cero intentos activos**, cadena/protocolo/presupuesto PASS, SHA-256 `567184660bd6aefe02699ab07ab116a2ddc301a7c3428e93a0978fd697d592ae`. Saldo usado: 17/36 ajustes pre-freeze, 8/9 screenings, 7/11 smokes y 1/2 configuraciones QRS; sin consumo adicional. No se confunde ese ledger con el contador propio de C.

Los 18 archivos protegidos del inventario previo siguen idénticos por hash: manifiestos/política, split, entradas 100/203, checkpoint/transform/configuración, ledger y permiso. Las ocho fuentes runtime conservan el mapa canónico `e554f7d61765a08110121ab98e8b194a4f1f5c8cfca0e10c3b36d3183bea9b2a`. No se interpretaron amplitudes, cargaron modelos ni ejecutaron inferencias en esta intervención.

El permiso de lectura pasó el validador productivo a las 10:48:49 Madrid, SHA-256 `f88f18287dc7b3e59e65f4dc559e32105144f61b8fd77368bd13458d19ad23ea`, aprobado/no revocado, vigente hasta **27/10/2026 18:54:06Z = 19:54:06 Madrid**. No está caducado en ese sondeo y no se renovó. Si caduca antes de la futura ejecución, se solicitará renovación delimitada y no se creará automáticamente.

RAM disponible observada: **4,112 GiB**; 16 CPU lógicas detectadas para el plan de cuatro hilos. Sondeo temporal, no garantía futura. C está diseñada CPU/FP32/batch1 y no requiere inicializar CUDA. La exclusión efectiva y los recursos se deberán comprobar inmediatamente antes de activar, no se declaran adquiridos mediante este informe.

Se mantiene el preregistro propuesto de §19.3, SHA-256 `d4d5c33054b60c2cac73a4cfa2d326992d3239e8e47d98da7b9f015c2771a5c7`, sin modificarlo ni aprobarlo retrospectivamente. La secuencia operativa completa y formatos de validación están preparados en `private/issue142/decision-20261027T094229Z/operational-review.md`. No se crea aún manifiesto/autorización operativa: el GO anterior sigue condicionado a D02 y gates.

**Resultado C: NOT_PERFORMED / BLOCKED_PENDING_D02_RESOLUTION**, cero cargas y cero forwards nuevos. No es FAILED ni una discrepancia de equivalencia observada: no hubo campaña. El estado real canónico sigue sin materializar, contador observado `null / NOT_MATERIALIZED`; no se inventa un cero persistido. Identidad estable `issue142-real-c142-fcn42-epoch14-v1`, cuatro ventanas ya fijadas y máximo ocho forwards totales, sin warmups, retries o cambio de ID. No se ha consumido su cupo ni creado una reserva.

Una vez acreditada D02 y los gates, la secuencia autorizada es preparación explícita → carga original → cuatro forwards offline independientes → reproducción productiva en App de 100 y 203, dos forwards por registro. Se exigen cuatro parejas PASS, entradas/tensores/identidades coincidentes y diferencias de logits/puntuaciones exactamente cero (`atol=rtol=0`). Primer fallo o consumo incierto: STOP y conservar todas las evidencias, sin repetir. No se ejecuta el guion artificial contra esta campaña: contiene un STOP adverso deliberado. Ningún resultado de estas cuatro ventanas se presentará como test o estimación de rendimiento general.

### 20.4 DoD y pasos para la aceptación final

| Obligación / gate | Estado acreditado | Pendiente concreto |
| --- | --- | --- |
| Servicio, consumidor y dos Replay en la aplicación habitual | PASS de ingeniería y fixtures/Chrome históricos, con las procedencias de §19.5; no cambia código ni web | La compatibilidad ADC sigue separada en #143; no se atribuye clasificación real a capturas |
| Artefacto y política exactos aceptados para #142 (D01) | **PASS**, decisión expresa y cuatro hashes idénticos | Ninguna repetición de esta aceptación |
| Relación con el compromiso de aportación propia (D02) | **BLOCKED**, afectación documentada; no es un problema de superar baselines | Determinación de suficiencia académica de la contribución existente y su evidencia pertinente |
| Preregistro, cuatro ventanas, tolerancias y cupo | PREPARED, entradas fijadas antes de salidas | Materialización operativa solo al satisfacer D02 y gates; mismo ID y máximo ocho total |
| Lectura delimitada e integridad | PASS en el sondeo; ledger, artefactos y runtime intactos | Revalidación inmediata; renovación únicamente si vence el permiso |
| Equivalencia con FCN entrenada offline/web | **NOT_PERFORMED** | Ejecutar y conservar C; cuatro parejas PASS o registrar fallo/STOP |
| Costes observados del trayecto real de C | **NOT_MEASURED** | Persistir los tiempos efectivamente expuestos por ese recorrido; sin sustituirlos por benchmarks históricos |
| Cabecera corregida al 200 % | PASS geométrico histórico; revisión nativa posterior pendiente | Única comprobación manual visual focalizada del autor, ambos temas; no repetir lista o modos ya acreditados |
| DoD integral y entrega | **PARTIAL** | Revisar las evidencias finales y aceptación expresa del autor; publicación/integración posteriores por separado |

Pasos exactos: **(1)** resolver documentalmente la única cuestión D02 anterior con procedencia verificable, conservando el diferimiento y la pregunta sin responder; **(2)** revalidar vigencia/recursos/concurrencia e identidades, materializar el GO condicionado existente y ejecutar C dentro del cupo; **(3)** registrar la revisión nativa del layout corregido que falta; **(4)** contrastar la matriz y aceptar expresamente la entrega final y sus limitaciones. No se solicita otro GO genérico ni se concede aceptación por el autor. La publicación, PR y cierre administrativo requerirán su encargo posterior.

Solo se actualizan la cabecera y esta adenda del informe versionable; las secciones 1–19 se conservan literalmente. Se reutilizan las pruebas históricas de §19.5 porque sus fuentes no cambiaron; no se ejecutan pruebas, modelos, entrenamiento, CUDA, benchmark ni test. Se conserva el diseño de la web, el alcance experimental, todos los adversos, permisos y ledger. Rama/HEAD e índice permanecen sin cambios; sin staging, commit, push, PR, merge ni cierre. Evidencia y ficha actualizada: `private/issue142/decision-20261027T094229Z/`; el paquete de revisión de §19 conserva su identidad anterior y no se presenta como paquete actualizado de esta adenda.

## 21. Separación de autoridad aprobada e ingeniería verificada — 27/10/2026

### 21.1 Decisión y límites

El autor aprueba expresamente la opción B del dictamen privado de separación D02/C y autoriza implementar y verificar la ingeniería con fixtures. La decisión es prospectiva y exclusiva de la equivalencia informática delimitada; no aprueba el freeze global ni acepta cumplido el compromiso académico. **No autoriza todavía nuevas amplitudes, carga de pesos entrenados o inferencias reales.**

Constancia privada `private/issue142/real-c142-v1/technical-scope-decision.json`, SHA-256 `5ba4358ed4f20dfbee094b71e87bb46b3f7418cc90b9798712f222c509455bf6`, permisos 0600. Su aprobación corresponde al alcance de ingeniería: `execution_authorized=false`, `allows_scientific_promotion=false`. Mantiene D02 PENDING_ACADEMIC_SCOPE_RESOLUTION, #139 FREEZE_BLOCKED, #122 NOT_PERFORMED/BLOCKED e investigación incremental RR pendiente. La consulta académica permanece preparada y no enviada. D01 y sus objetos exactos se reutilizan; no se vuelve a aceptar ni se representa como freeze_decision=APPROVED.

### 21.2 Implementación mínima

Se añade `authority_profile=engineering_equivalence/1.0.0` junto a la vía histórica `scientific_freeze/1.0.0`, que conserva sus exigencias. La ausencia del discriminador sigue la vía histórica; un perfil desconocido o una mezcla de autoridades se rechaza. No existe un fallback que omita D02 para conseguir autorización. La vía técnica exige constancia de alcance, D01 y documentos/objetos exactos, selección original, propuesta de entradas y un permiso operativo independiente vigente, vinculado a la campaña única. Sin ese permiso, la constancia sola no habilita el modelo.

Cambios productivos limitados a `backend/src/research/fcnExecutor.js` y `ml/src/rhythm/web_fcn_worker.py`: separación de finalidad y comprobaciones comunes de identidad conservadas, con validación anterior a pesos/Torch. Se comprueban permisos privados, hashes, cuatro bindings, tipos, fechas UTC y caducidad, estado académico pendiente explícito y prohibición de promoción. Los snapshots Node identifican la finalidad admitida y distinguen `scientific_promotion=false` de aprobación científica. Se conservan exclusión, claims, máximo ocho, caché verificada y STOP. No se modifican modelo, transformador, receta, datos, split, tiempos ECG, frontend o estilos.

### 21.3 Pruebas efectivamente ejecutadas

| Módulo / recorrido artificial | Resultado final |
| --- | --- |
| Executor Node, históricos y nuevos controles | 131 PASS |
| Worker Python, pesos fabricados CPU | 49 PASS |
| Paridad de permisos Node/Python, sin Torch/pesos/datos | 61 PASS reportados: 60 casos compartidos y su contenedor |
| Coordinador | 11 PASS |
| HTTP de equivalencia, fixtures/pesos fabricados | 1 PASS |
| Servicio y restricciones de fuentes | 35 PASS |
| Entradas offline/adapter con fixtures | 12 PASS |

Son **300 tests reportados PASS**, cero fallos/omisiones en las ejecuciones finales. No se suman rondas repetidas ni se presenta como nueva la batería previa de frontend/Chrome. Las pruebas cubren las dos vías de autoridad, rechazo de promoción y dispensas, permisos, identidad, integridad, duplicados JSON, caducidad y fechas inválidas, concurrencia, STOP y cupo sin novena operación. El corpus de paridad usa los mismos archivos de metadatos fabricados en ambas implementaciones y comprueba que no se importa Torch; no constituye prueba exhaustiva de todo JSON posible. La ejecución inicial Node encontró una restricción EPERM del sandbox al crear el subproceso de tests; la repetición autorizada pasó. Logs y primera salida conservados en la evidencia privada.

Los ficheros de control se generarán con enteros explícitos para ticks, dimensiones y contadores, como las entradas ya fijadas. Python distingue tipos numéricos JSON que JavaScript normaliza al parsear; se revalidarán los controles operativos en ambos lenguajes antes de cargar/reservar. No se extrapola la paridad de estos 60 casos a cualquier codificación no prevista. La revisión independiente estática final no encontró un defecto material para el alcance aprobado.

### 21.4 Identidades y preparación del GO

Nuevo mapa runtime de ocho fuentes: `9d82ae7bf5db591c4677e258e684bc0a36c9e7ec4f14d9761b3f6823e62ce55b`. El anterior `e554f7d6…` y el preregistro propuesto científico `d4d5c330…` se conservan como antecedentes. Solo cambia la ingeniería de autoridad; no se presenta el runtime nuevo como identidad histórica del entrenamiento #123.

Revisión privada propuesta `private/issue142/technical-authority-20261027T103803Z/preregistration-next-proposed.json`, SHA-256 `6e62ad7ea9337fa0cf93be9a6e690a4844a579435e7fc4fa4753ad0b7f8d86b8`, PREPARED_NOT_APPROVED / approved=false. Conserva las cuatro ventanas, window_id, hashes X/tensor, modelo, receta y tolerancias, e incorpora el runtime y la decisión prospectivos. La constancia técnica sigue enlazada a la propuesta original para fijar las entradas; no la convierte en permiso. No se crean manifiesto, GO o configuración operativa real ni directorio de consumo.

Ficha concreta de autorización pendiente y secuencia oficial: `private/issue142/technical-authority-20261027T103803Z/GO_C_REAL_PROPUESTO.md`. Conserva ID `issue142-real-c142-fcn42-epoch14-v1`, cuatro ventanas de 100/train y 203/validation, offline+App, máximo ocho total, CPU/FP32/batch1/cuatro hilos, atol=rtol=0, sin calentamientos/retries/refit. Prevé revalidar identidades, lectura, recursos y consumo, cargar explícitamente, ejecutar cuatro offline y cuatro web, y detener ante la primera discrepancia sin repetir. No es un GO concedido. El permiso de lectura existente vence 27/10/2026 a las 19:54:06 Madrid; no se renovó ni se utilizó para nuevas amplitudes en esta intervención. Si vence antes del futuro GO/ejecución, solicitar renovación delimitada; no crearla automáticamente.

### 21.5 DoD y conservación

| Control | Estado actual |
| --- | --- |
| D01 y admisión técnica de alcance | Aceptadas y fijadas por hashes; no aprobación global |
| Separación mínima y fixtures | PASS de ingeniería; revisión independiente sin defecto material encontrado |
| GO operativo, carga y equivalencia FCN real | PENDING / NOT_PERFORMED; cero cargas/forwards reales nuevos |
| Costes reales de C | NOT_MEASURED |
| D02, freeze #139 y pregunta #122 | Pendientes expresamente; ya no se declaran resueltos para admitir ingeniería técnica |
| DoD integral #142 | PARTIAL, pendiente de C, evidencias y revisión/aceptación final del autor |

La cabecera corregida sin solapamiento en la vista mostrada se registra como observación del autor aportada en el encargo de separación, no como prueba nueva de Codex ni acreditación de zoom nativo 200 % en ambos temas. No se solicita repetir lista/modos ni se reabre UI. La posibilidad de investigar una versión futura mejor se conserva: esta admisión solo fija el artefacto de esta comprobación.

Ledger histórico intacto: 66 eventos/cero activos, SHA-256 `567184660bd6aefe02699ab07ab116a2ddc301a7c3428e93a0978fd697d592ae`. El estado real de C permanece ausente: contador null/NOT_MATERIALIZED; cero operaciones añadidas no equivale a un contador persistido cero. No se leyeron pesos entrenados/amplitudes ni se modificaron autorizaciones históricas, modelos, experimentos o adversos. Solo se registra una constancia nueva de alcance no ejecutable.

Esta intervención conserva íntegramente las secciones 1–20; cambia cabecera y añade esta sección. Cambios versionables incrementales: dos fuentes, sus dos módulos de pruebas, un módulo nuevo de paridad y este informe. Evidencia, diffs e inventario en `private/issue142/technical-authority-20261027T103803Z/`, ignorados. Sin staging, commit, push, PR, merge ni cierre; no se modifica el calendario o atribuyen horas reales.

## 22. GO operativo y equivalencia real delimitada — 27/10/2026
### 22.1 Autoridad, gates y ejecución única

El autor concede el GO expreso condicionado mediante `Prompt_Codex_Issue142_GO_Operativo_Final_Fase_C.md`, conservado privadamente con SHA-256 `75f9053f717e55ac3f1e3853b56a76fadc11d788e8fcb4b5cceb321d03e4d91f`. Se aplica exclusivamente a `issue142-real-c142-fcn42-epoch14-v1`, perfil `engineering_equivalence/1.0.0`. No sustituye D02, no acepta el freeze global y no cambia los objetos D01 ni su alcance.

Antes de materializar se contrastaron los 31 archivos de trabajo, rama `feat/issue-142-inferencia-replay-dos-fuentes`, HEAD `c6f875767cdbcd0db8b0f0c98677fed3b93b9506`, índice vacío, ocho fuentes runtime, documentos/objetos D01, recibo técnico, propuestas y artefactos originales. Todos los hashes coincidieron. Node y Python validaron después los controles operativos reales antes de importar Torch o cargar pesos. Se reutilizaron las 300 pruebas de ingeniería PASS de §21, sin repetirlas ni modificar sus fuentes.

El permiso de lectura existente, SHA-256 `f88f18287dc7b3e59e65f4dc559e32105144f61b8fd77368bd13458d19ad23ea`, pasó el validador productivo para 100/train y 203/validation; permanecía vigente hasta **27/10/2026 18:54:06Z = 19:54:06 Madrid**. No se renovó. Solo se abrió el alcance de desarrollo aprobado: originales/arrays de esos dos registros y metadatos/anotaciones de desarrollo permitidos, sin test ni capturas personales. La preparación transporta 7.201 muestras por registro, de las que 7.200 son visibles/clasificables; tick 7200 es exclusivamente contexto causal, fuera de X y del trazado.

No existían directorio/estado canónicos ni alias de consumo real antes de esta materialización; no se interpretó esa ausencia como un contador previamente persistido. Se verificaron cero intentos científicos activos y ausencia de campañas/worker FCN competidores. Se adquirió `flock(LOCK_EX|LOCK_NB)` sobre el mutex compartido `ml/reports/rhythm_v1/sprint09/.campaign.lock`, abierto existente sin truncar/escribir; se mantuvo durante toda la ejecución y se liberó al terminar. Es exclusión cooperativa con los runners que usan ese mutex, no un bloqueo de cualquier proceso externo arbitrario.

Se utilizaron los mismos backend/frontend productivos y Chrome automatizado con perfil temporal, en puertos 4116/5186/CDP9456, manteniendo intactos los servicios habituales del autor. Backend con `ECG_REPLAY_READ_REVIEW=true`, sin MQTT/biblioteca personal y sin modo artificial `ECG_ISOLATED_TEST`. Desde la App se pulsó preparar comparación real → cargar explícitamente → cuatro operaciones offline → cargar/reproducir caso100 → cargar/reproducir caso203. La vía web recorrió App → Replay → ingestión/consumidor #141 → cliente HTTP → servicio → worker FCN. No se sustituyó por peticiones etiquetadas como web ni se inyectaron respuestas.

El driver se ejecutó una sola vez: **12:02:39.526–12:03:05.316Z (13:02:39–13:03:05 Madrid)**. Preparar y cargar produjeron cero forwards; los cuatro siguientes fueron offline y los cuatro últimos web, cada uno con reserva/claim irreversible. Los seis controles positivos del recorrido real terminaron PASS; no son una nueva batería unitaria ni ocho entrenamientos. Sin reintentos, calentamientos, reinicio, reanudación, cambio de ID, segunda carga explícita o selección por resultados. Los servicios temporales y el worker se cerraron después del estado terminal conservado; no se altera el estado al cerrar procesos.

### 22.2 Identidades operativas y entradas

FCN `fcn-wang-seed42` / `issue123_fcn_screening_01`, seed42, checkpoint original época14, normalizador original, `NO_REFIT_THIS_VERSION`; CPU/FP32/batch1, cuatro hilos intraoperación, interop1, evaluación con BN inmutable y sin gradientes. No se entrenó ni cambió la receta.

| Objeto | SHA-256 verificado |
| --- | --- |
| Runtime canónico de ocho fuentes | `9d82ae7bf5db591c4677e258e684bc0a36c9e7ec4f14d9761b3f6823e62ce55b` |
| Constancia técnica de alcance | `5ba4358ed4f20dfbee094b71e87bb46b3f7418cc90b9798712f222c509455bf6` |
| Propuesta previa aceptada por este GO | `6e62ad7ea9337fa0cf93be9a6e690a4844a579435e7fc4fa4753ad0b7f8d86b8` |
| Checkpoint original | `ec14c35675bf5ebd5200d21bdc93820a1e3b1f28b2a557a86f867bdd431cfff5` |
| Transformador original | `57fb8b4f120fe290ddb1f3198dd875ed2960c7d9862780c2d8cb2c2b710fb4d4` |
| Configuración ejecutada original | `860668abf62374acaf857366ee8658decdb2193c390f9841cdb7e61a0de91ef2` |
| Receta científica FCN | `e52b2db1ac22d59203ba50a2ea3da7287870d2f0a80c668a4c2550dc0325d241` |
| Manifiesto operativo privado | `9b96504ca2e4a628e4c7647fc42ab0cd907598914ae39930723f63b528c480b6` |
| GO operativo privado | `dcf421dc0cae90725f5c7a77c3131a7d298c172356f322859c48c00da835fa57` |
| Configuración privada del ejecutor | `52f459ad5809ee9c4991190794d98b3863c7ae5b6f4dacf6d4e21faa6b3a7840` |
| Preregistro operativo privado | `5326f6772a917e624b64dc4079382621d2bc07a30668fd678a73cced86afb978` |

Los objetos operativos se crearon prospectivamente a las 12:00:57.450873Z, en `private/issue142/real-c142-v1/`, con archivos0600 y directorio0700; vencimiento igual al permiso de lectura. Las propuestas históricas permanecen literalmente `approved=false`; el recibo de alcance sigue `execution_authorized=false`, porque es el permiso operativo independiente el que autoriza la ejecución. No hay `freeze_decision=APPROVED` en la vía técnica.

Las identidades de entrada completas, window_id, reloj, época original y procedencia constan en el preregistro y en los cuatro requests web privados. Soporte semiabierto, MLII/mV/360Hz, preparación original global aprendida en train; Xfloat64 LE `(1,3600,1)` y tensorfloat32 de la misma forma:

| Registro/split e intervalo | SHA-256 X original | SHA-256 tensor preparado |
| --- | --- | --- |
| 100/train `[0,3600)` | `23bfeaa0b84e587592b9df29471343d99737605a25bc31dbd6d7c6c25435f570` | `611b6b21255898d6aea4dad6b77dc0d6767ac6acb7a65e7497dc3c76a37d1a54` |
| 100/train `[3600,7200)` | `8f09e5e0c0c219863c8738dd922b1f78580b287f10c60116d9ba1fa12648bd17` | `151f15efe671ed2026d2a0d3c0bde2ff4e5a18135e119bd93837140d1362d359` |
| 203/validation `[0,3600)` | `5737f80efdd2b2d6f56e5b32f623daf330f491dbf2c650018ad1a264f97779a7` | `a1a612d67ec02a513cf9f55d36785d2280b67468ad526479afef78302c954f8f` |
| 203/validation `[3600,7200)` | `9e42cf1358996479527fd3eed8873672ab5933b5ac6913fbdde66949b61c8a01` | `e7e3c4f3d75ac476073acca432b68c19ede2e2850d94c8ae0cb6e90b0013b23f` |

Ticks e índices originales son 0..3599 para el primer intervalo, SHA-256 `98f285ccf8da3cb7ba1acc3d5d03444e5cea23ece218b836656dbbfc84f3fa39`, y3600..7199 para el segundo, SHA-256 `195b2076b83bbdc3b67899df3b4a336c76a18e40347a88d1f46be4b90024ad64`, enteros64LE. La paridad incluye soporte, IDs, reloj/época, procedencia, política temporal, modelo, preparación, X y tensor. No se cambian timestamps, etiquetas o amplitudes para forzar igualdad.

### 22.3 Resultados reales y adversos conservados

**Resultado terminal: COMPLETED/PASS de equivalencia técnica**, ocho consumos persistidos, cuatro offline + cuatro web, cuatro parejas PASS, `atol=rtol=0`. Los valores siguientes son los mismos en ambas vías; orden `[N,AFIB]`, sin redondeo usado para aceptar la igualdad:

| Registro e intervalo | Clase offline/web | Scores `[N,AFIB]` | Logits `[N,AFIB]` | Diferencias máximas scores/logits | Pareja |
| --- | --- | --- | --- | --- | --- |
| 100 `[0,3600)` | N / N | `[0.9996358156204224, 0.00036417285446077585]` | `[4.101988792419434, -3.8155288696289062]` | 0 / 0 | PASS |
| 100 `[3600,7200)` | N / N | `[0.9992703795433044, 0.0007295852992683649]` | `[3.7483272552490234, -3.4739770889282227]` | 0 / 0 | PASS |
| 203 `[0,3600)` | N / N | `[0.907964825630188, 0.09203517436981201]` | `[1.7093586921691895, -0.5796762704849243]` | 0 / 0 | PASS |
| 203 `[3600,7200)` | N / N | `[0.8297872543334961, 0.1702127903699875]` | `[1.2000716924667358, -0.38404834270477295]` | 0 / 0 | PASS |

**El PASS no significa cuatro clasificaciones correctas.** El modelo produjo N en los cuatro casos. La App mantiene como referencia anotada AFIB en203/10–20s, frente a predicción N: esa discordancia adversa permanece visible. Los intervalos0–10s aparecen como transición de ritmo en la referencia, sin forzar una etiqueta única desde C. La anotación es sidecar, fuera de X. No se calcula una macro-F1 nueva ni se presenta esta selección mínima como test independiente, eficacia clínica o criterio de selección definitiva. Tampoco se demuestra generalización ni calidad de probabilidades/confianza clínica.

Se verificaron cuatro peticiones web auténticas HTTP200, `result_kind=model`, `reused=false`, con X/soportes y hashes de requests recalculados; ningún resultado prefabricado. Todos los outputs son finitos, clase coherente con logits, mismo orden de clases, BN/estado del modelo inmutable. No hubo errores de navegador/HTTP, pares incompletos, discrepancia entre rutas, STOP u operaciones huérfanas. Las situaciones de indisponibilidad, caducidad, fallo, ADC, concurrencia y STOP conservan la evidencia artificial de ingeniería; no se consumieron forwards adicionales para reproducir negativas con pesos reales.

### 22.4 Costes efectivamente observados y recursos

| Ventana | Preparación offline (ms) | Residente offline (ms) | Preparación web (ms) | Residente web (ms) | HTTP web pared (ms) |
| --- | --- | --- | --- | --- | --- |
| 100 `[0,3600)` | 0.174739 | 15.091562 | 0.120087 | 14.435395 | 87.398000 |
| 100 `[3600,7200)` | 0.110539 | 12.064689 | 0.110057 | 12.333047 | 88.714000 |
| 203 `[0,3600)` | 0.123604 | 11.334943 | 0.121068 | 16.653091 | 94.170000 |
| 203 `[3600,7200)` | 0.107462 | 11.752781 | 0.113975 | 11.412541 | 115.742000 |

HTTP de preparación 553.586000ms, carga explícita 1897.401000ms y petición conjunta offline 427.051000ms. Son fronteras observadas diferentes: preparación residente y forward del worker por operación; HTTP pared desde petición a fin de descarga en Chrome, incluyendo su transporte/validaciones. La carga HTTP agrega importación/validación/carga y no se desglosa como tiempo puro de deserialización. Tiempos I/O y deserialización separados, extremo a extremo dispositivo→pantalla y benchmark completo#120: **NOT_MEASURED por C**. Los datos exactos sin redondeo están en el estado/red privados. No hay calentamientos, cien IDs ni speedups con fronteras distintas.

Cinco comprobaciones inmediatamente previas a preparar, cargar, offline y cada reproducción acreditaron RAM disponible≥4GiB; mínimo observado **4425904128bytes = 4.121944GiB**. Son observaciones en instantes, no un mínimo continuo prometido. Worker observado después: RSS640.044KiB, HWM645.232KiB (según `/proc`), muy inferior a10GiB. PyTorch intraop4/interop1, OMP/BLAS/MKL4 y CUDA_VISIBLE_DEVICES vacío; diez hilos del sistema incluyen pools del runtime, no se afirma que el proceso tenga solo cuatro hilos del kernel. Se trabajó en CPU y no se invocó cómputo CUDA; la distribución PyTorch enlazada con CUDA mapea sus librerías al importar. Esa presencia no se oculta ni se interpreta como cálculo GPU; no había descriptores `/dev/nvidia` o `/dev/dri` abiertos en el sondeo. No se inicializó CUDA mediante una sonda para verificarlo.

### 22.5 Persistencia, presupuesto e integridad

Raíz canónica conservada: `ml/reports/rhythm_v1/issue142_private/fcn-operations-b075ad85ae18b7676a75b77f973f990f2c083f78537f5dd0f9fc6ff07174d40a/`. Su `state.json`, SHA-256 `15ebbe7f7cfac42415d9ff2955011ba4f8b486b1682805ad6af945fca9cb2e3f`, contiene ocho operaciones COMPLETED y cuatro parejas PASS. Se conservan el ancla `initialized` y ocho claims distintos. No se borra, reinicia, migra o cambia la identidad. **Cupo8/8 agotado, sin autorización para una novena operación**; mostrar resultados conservados no es una nueva ejecución ni permite eludir la caducidad.

Los hashes de resultados incluyen ruta, binding y tiempos; por ello deben diferir entre offline/web aunque los valores del modelo coincidan:

| Caso | SHA-256 resultado offline | SHA-256 resultado web |
| --- | --- | --- |
| 100 `[0,3600)` | `29be4e5695c2f3cd51359e04aead6cf13e2e4110e14e4e13361e69aa2aaf9998` | `bffd886f6c81273f63939aaf18d91118f151c3042e37b8334d541869f53a445f` |
| 100 `[3600,7200)` | `ddd229d6a2cfb9ded4fe6f2c6dafd2c45a25683fd47832a98ace73fe2555237b` | `1b24b88235a722e12eeb5a64432eed894888d5ee064fd964dd31596938c0b6d8` |
| 203 `[0,3600)` | `690f2d617578870c2c7f1c2db86f376273900758d3129948d4e54eb09fdaaeb9` | `25bcaf7a6d190b74c9987398f46d9caeb158d79555a9102a39afb2b895cc3bf2` |
| 203 `[3600,7200)` | `e323744726146a03fa47952ca24701a59a675f36a01061a385fcb0aeaf6c9785` | `04704f91f906540cdb98f7fed8888980ff4545d8a6fe0e04cf4aae765f5ffe5c` |

Evidencias privadas: `private/issue142/c-real-execution-20261027T115700Z/`. Incluye GO del autor, inventario/copia previa, validaciones, recursos, driver positivo, red real con cuatro requests, salidas, UI/screenshots, observación del proceso y copia verificada del estado terminal. La revisión independiente posterior recalculó claims/tokens/claves de operación, hashes de resultados y requests/X, igualdad exacta y ausencia de reservas activas; no ejecutó ningún modelo.

| Evidencia | SHA-256 |
| --- | --- |
| `run-result.json` | `288300e308d621e14b78f4561d94f85161d2cdc8e2aeddf6e221d5d965f5d55b` |
| `network-evidence.json` | `6a302280449cb77556a9ffd4d5b7552a60cc32ff23d88948a19e219697e2fd65` |
| Resumen completo privado de equivalencia | `3224acc7b4bfcd5b40166d5d850f6f9a76a3e6bfd1a7ea75f72751ccdc341a01` |

El ledger científico histórico permanece **66eventos/cero activos**, SHA-256 `567184660bd6aefe02699ab07ab116a2ddc301a7c3428e93a0978fd697d592ae`: fits17/36, screenings8/9, smokes7/11, QRS1/2. C usa su cupo operativo propio y no añade entrenamientos, screenings, smokes, retries o eventos a ese ledger. Todos los experimentos, modelos, checkpoint/normalizador/receta, fuentes D01 y resultados adversos históricos permanecen intactos. No hubo acceso al test, capturas personales, entrenamiento o nueva selección científica.

### 22.6 Matriz final de DoD y aceptación pendiente

| Obligación | Implementado | Ejecutado/verificado | Pendiente |
| --- | --- | --- | --- |
| Servicio y dos Replay en App habitual | Sí, backend/frontend existentes | Fixtures CPU/Chrome históricos; referencia real delimitada en esta C | Capturas ADC no adquieren compatibilidad FCN por esta entrega |
| Entrada independiente del canvas y continuidad#141 | Sí | Regresiones históricas; cuatro X reales coinciden con offline | Sin cambio de contrato o filtrado RAW |
| D01 y autoridad técnica separada | Sí | Objetos exactos, permiso operativo y validaciones Node/Python PASS | No promociona freeze ni resuelve D02 |
| Preregistro/identidades/límites | Sí | Cuatro ventanas previas, mismo modelo y8/8consumos, sin retries | Ningún GO adicional concedido |
| C real FCN offline/web | Sí | COMPLETED/PASS, cuatro parejas exactas | No demuestra eficacia predictiva |
| Costes del recorrido real | Sí | Preparación/residente y HTTP medidos, ámbitos diferenciados | Desgloses/E2E/benchmark#120 no medidos por C |
| Indisponibilidad/fallos/STOP/integridad | Sí | Evidencia artificial de §21; C real sin fallos y estado terminal íntegro | No se fabrican casos adversos reales adicionales |
| Navegación/lista/modos y estética | Sí | Procedencias históricas y comprobaciones del autor conservadas; sin cambios UI ahora | Solo queda acreditar revisión nativa200% en ambos temas, si no se ha realizado |
| Evidencias privadas y Git | Sí | Inventarios/hashes/copias, sin pesos/ECG/permisos en índice | Revisión del paquete final antes de publicar |
| DoD y cierre#142 | Entrega técnica preparada | C real completada, dictamen de ingeniería PASS | **Aceptación final expresa del autor; publicación/PR/integración y cierre administrativo separados** |
| D02, #139 y #122 | Separación aprobada para C | PENDING_ACADEMIC_SCOPE_RESOLUTION / FREEZE_BLOCKED / NOT_PERFORMED-BLOCKED conservados | Consulta/decisión académica y valor incrementalRR, fuera de esta equivalencia |

**Dictamen: C_REAL_COMPLETED_TECHNICAL_EQUIVALENCE_PASS; DOD_PENDING_AUTHOR_FINAL_ACCEPTANCE.** No se acepta la DoD en nombre del autor. Para la aceptación final: revisar las cuatro parejas y la discordancia203/AFIB→N; acreditar la comprobación visual nativa200% en ambos temas que falta, conservando sin repetir lista/modos ya confirmados; aceptar expresamente el alcance técnico y sus limitaciones. La consulta académica D02 sigue preparada y no enviada. Una autorización posterior e independiente deberá ordenar la publicación/PR; no se presupone por haber ejecutado C.

En esta intervención solo cambia la cabecera y se añade §22 al informe versionable; se conservan literalmente las secciones1–21. El código productivo, los tests y el diseño no cambian. Árbol con los mismos31paths pendientes e índice vacío; no se hace staging, commit, push, PR, merge ni cierre de issue. Los artefactos operativos y científicos sensibles permanecen ignorados/fuera de Git. No se atribuyen horas humanas a la duración del driver ni se modifica el calendario.

## 23. Contraste final de DoD y propuesta de entrega — 27/10/2026

### 23.1 Fuente original y aceptación delimitada del autor

Fuente de contraste: DoD original transcrita en §13 de `Prompt_Codex_Issue142_Reimplementacion_UI_Arranque.md`, aportado por el autor; se coteja también el cuerpo de `08_S10-08.md` del paquete local de planificación, marcado expresamente **NO_PUBLICADA**. No se presenta esa copia como verificación de la issue remota ni se consulta GitHub en esta revisión. Ambos textos coinciden materialmente en la DoD; el paquete añade fuentes/tests, contrato, versión, registros de equivalencia, demo y límites de disponibilidad, además de revisión final y exclusión de privados.

> Servicio y dos Replay realmente integrados, matriz E2E y equivalencia documentada; anotaciones separadas y estados de error comprobados. Capturas sin referencia clínica no acreditan acierto diagnóstico. Solo API/fixtures = PARTIAL, no integración real completa.

El autor acepta ahora el resultado real de C como evidencia de integración informática, **no como demostración de eficacia clínica**, y solicita preparar el cierre para revisar la propuesta antes de publicar. Esta decisión no se extiende a la aceptación académica D02, el freeze global o la elección definitiva del modelo. La revisión final de la entrega/DoD y el cierre administrativo no se deducen automáticamente de aceptar la equivalencia.

La revisión de la **cabecera al 200 % se registra PASS_AUTHOR_ATTESTED**, conforme al mensaje actual del autor que confirma que ya fue comunicada. No es una nueva prueba de Codex; no se añaden temas, navegadores, dispositivos, resoluciones o condiciones que el autor no haya confirmado. También se conservan sus comprobaciones de Actualizar lista y Replay→Directo→Replay. La petición anterior de repetir la revisión al 200 % queda superada por esta constancia; no se convierte comprobar ambos temas nuevamente en un bloqueo añadido de la DoD.

### 23.2 Evidencias persistidas, resultados y límites

Revisión exclusivamente de lectura de C: inventario privado final de 71/71 archivos íntegros, estado canónico de 10/10 archivos y copia terminal idénticos; ocho claims y operaciones COMPLETED (4 offline/4 web), cuatro parejas PASS. Recálculo de bindings, hashes, tokens y resultados sin cargar pesos, importar Torch o ejecutar inferencias/pruebas. El estado conserva SHA-256 `15ebbe7f7cfac42415d9ff2955011ba4f8b486b1682805ad6af945fca9cb2e3f`; inventario privado `ec9f33d0c045d86c976f037932f34899b2e1e868d99b2e3fcfcc9bb988bce4bc`. El detalle de entradas, clases/scores/logits, fronteras de tiempo y artefactos exactos permanece en §22 y la evidencia privada identificada allí.

| Registro y tiempo original | Clase offline | Clase web | Diferencias máximas scores/logits | Equivalencia |
| --- | --- | --- | --- | --- |
| 100, 0–10 s | N | N | 0/0 | PASS |
| 100, 10–20 s | N | N | 0/0 | PASS |
| 203, 0–10 s | N | N | 0/0 | PASS |
| 203, 10–20 s | N | N | 0/0 | PASS |

**Resultado adverso conservado: las cuatro predicciones fueron N; en 203/10–20 s la anotación es AFIB y la FCN predice N.** La UI no cambia esa referencia ni la usa como feature o salida de sustitución. Las primeras ventanas con transición permanecen identificadas como tales. La igualdad exacta de rutas, con `atol=rtol=0`, acredita integración informática para estas cuatro entradas; no equivale a acierto, test independiente, generalización, calibración de scores o eficacia clínica.

FCN original `issue123_fcn_screening_01`, seed 42, checkpoint de época 14 y preparación original, sin refit. Ventanas de 3.600 muestras MLII/mV/360 Hz, CPU/FP32/batch 1/cuatro hilos intraop, mismas identidades, X, tensores, clases, scores y logits. Vía web real App→Replay→consumidor #141→HTTP→worker. Tick 7200 causal fuera de X/trazado. Cupo 8/8 agotado: esta preparación de cierre añade **cero** forwards y no autoriza repetir C. Los permisos se verificaron durante la ejecución; una comprobación ya terminada no concede disponibilidad operativa futura ni renovación.

Ledger histórico íntegro: 66 eventos, cadena SHA verificada, cero intentos activos; SHA-256 `567184660bd6aefe02699ab07ab116a2ddc301a7c3428e93a0978fd697d592ae`. Fits 17/36, screenings 8/9, smokes 7/11 y QRS 1/2 sin cambio. La campaña C mantiene su registro operativo independiente y no modifica experimentos históricos.

Se conservan los tiempos realmente persistidos de preparación, forward residente y HTTP (§22.4). No se presenta esta campaña mínima como nuevo benchmark completo #120 ni latencia dispositivo→pantalla. La clasificación ADC sigue sin habilitar: Replay de capturas/CSV funciona con referencia ausente y abstención de perfil. El estudio #143 A2 y cualquier permiso para ADC son independientes y no se dan por satisfechos al integrar MIT-BIH. No se lee test ni se reabre ciencia para cerrar #142.

### 23.3 Matriz de la DoD original y pendientes reales

Los controles siguientes desglosan la prosa original; no son requisitos nuevos ni una enumeración literal de GitHub.

| Obligación original / fase | Evidencia real | Dictamen y pendiente |
| --- | --- | --- |
| A: frontera compatible con backend y modelo/preparación con versión/hash | Router productivo, registro, cargador explícito, checkpoint/normalizador originales; contratos y validadores Node/Python, C real | ACREDITADO; sin exigir servidor o UI alternativos |
| B: dos Replay, adaptador→consumidor→servicio→interfaz | MIT-BIH #125 → #141→servicio→UI y capturas/CSV con parser/consumidor/abstención; matrices CPU/Chrome y controles visibles | ACREDITADO dentro del alcance; no clasificación ADC ni diagnóstico de capturas |
| Matriz E2E y control temporal/asíncrono | Pausa, seek, velocidades, lotes, fuente/modelo, respuestas tardías, EOF, colas/backpressure y revisión de UI, con procedencias de §§19/21/22 | ACREDITADO; no repetir comprobaciones manuales ya comunicadas |
| C: equivalencia documentada con mismas entradas y tolerancias previas | 4/4 parejas reales PASS, 8/8 consumos, identidades/tensores/outputs iguales y tolerancias 0 | ACREDITADO; resultado aceptado expresamente como integración informática |
| Anotaciones separadas, X sin fuga, estados de error/indisponibilidad | Sidecar y expected=null en capturas; fixtures negativos de gap/reloj/perfil/caducidad/STOP/errores y evidencia adversa real conservada | ACREDITADO; sin presentar N como ausencia implícita de resultado |
| I/O/caché conserva permisos, identidad e integridad | Regresiones de E/S/caché/denegaciones y revalidaciones; exclusión y estado irreversible verificados | ACREDITADO; no ampliar permisos o cupo por cierre/publicación |
| Fuentes/tests, contrato, versiones, registros, demo y límites | Informe histórico, inventarios/hashes, logs CPU/Chrome, evidencia real C y controles accesibles en la App | ACREDITADO con límites expresos; sin test, eficacia clínica o benchmark nuevo |
| Revisión de cabecera al 200 % | Comunicación actual del autor | PASS_AUTHOR_ATTESTED; no se atribuyen condiciones adicionales ni nueva prueba a Codex |
| Publicación sin datos privados/artefactos pesados | Inventario completo de 62 paths de software/pruebas/documento; permisos/estado/pesos/ECG privados ignorados | PREPARADA y verificada localmente; revisión del contenido final antes del commit |
| Revisión/aceptación final antes de Done | El autor acepta C y solicita revisar esta propuesta de cierre | **PENDIENTE revisión final de la entrega/DoD**; no se acepta ni cierra en su nombre |

**Dictamen: READY_FOR_AUTHOR_FINAL_REVIEW.** No se identifica un requisito técnico material de la DoD original sin evidencia. No procede conservar PARTIAL por una fase C ausente o por una revisión al 200 % que el autor ya ha comunicado. Esta preparación tampoco declara administrativamente cerrada #142 o integrada su PR. Pendientes exactos: revisión/aceptación final de la entrega y, con encargo posterior, commit/publicación/PR, revisión e integración/cierre administrativos. No se crean gates por recomendaciones opcionales.

Las cuestiones científicas quedan separadas, sin reinterpretación: **D02 PENDING_ACADEMIC_SCOPE_RESOLUTION; #139 FREEZE_BLOCKED; #122 NOT_PERFORMED/BLOCKED; hipótesis incremental R-R pendiente.** No se afirma aceptación del tutor, suficiencia de la aportación propia, resolución de RF-G1G2 ni FCN definitiva. Estas investigaciones no se reabren ni se convierten de nuevo en bloqueos de la equivalencia técnica ya autorizada y aceptada.

### 23.4 Pruebas reutilizadas y revisión del diff

No se ejecutan pruebas, navegador, modelos, inferencias, benchmarks o CUDA en esta intervención. Se verifican archivos/logs e identidades existentes, conservando la procedencia histórica:

| Evidencia sobre fuentes conservadas | Resultado histórico, no nueva ejecución |
| --- | --- |
| Frontend completo; lint/build | 295 PASS; lint/build PASS de §19, fuentes actuales coincidentes por SHA |
| Verificación final de ingeniería Node/Python de autoridad/ejecutor/entradas | 300 PASS reportados de §21: 131 executor Node, 49 worker Python, 61 paridad, 11 coordinador, 1 HTTP, 35 servicio y 12 entradas |
| Adaptador/puentes y demás regresiones | Resultados históricos identificados en §19; no se suman a rondas anteriores como nuevos tests |
| Chrome con fixtures | 68 escenarios históricos de §19: 50 recorridos/regresiones y 18 geometría aproximada; no son prueba nativa al 200 % de Codex |
| Chrome real de C | 6 controles positivos de §22, 4 peticiones web reales; 8 forwards totales ya consumidos |
| Revisión manual 200 % / lista / modos | Atestiguada por el autor; no se presenta como automatización nueva |

El diff completo se revisa contra `develop` local `9679a6a3fd82bfe1e117fe2b4078b09147d19140`, incluyendo cuatro commits ya existentes y cambios pendientes/sin rastrear; HEAD conserva `c6f875767cdbcd0db8b0f0c98677fed3b93b9506`. No hay fetch, consulta remota, certificación de sincronización ni comprobación de conflictos/CI remoto. Se mantienen #141 y la corrección de scrollbar; no difieren de develop los núcleos ecgIngestion/analyticalConsumer/analyticalIdentity ni se rediseña la interfaz ahora.

**Inventario de la propuesta completa: 62 rutas —14 backend, 41 frontend, 6 ML y este informe—; 52 diferencias rastreadas respecto a develop y 10 archivos nuevos.** No debe confundirse con `git status`, que mantiene 31 paths pendientes respecto a HEAD: 21 modificados y 10 nuevos. Los cuatro commits anteriores de #142 ya forman parte de la futura comparación; los cambios pendientes todavía no están confirmados. Índice vacío, sin staging.

Inventario exacto de software/pruebas/documentación propuesto para la futura PR:

```text
backend/src/config/env.js
backend/src/research/artifactRegistry.js
backend/src/research/equivalenceCoordinator.js
backend/src/research/fcnExecutor.js
backend/src/research/replayAuthorization.js
backend/src/research/researchRouter.js
backend/src/research/researchService.js
backend/src/server.js
backend/test/equivalenceCoordinator.test.js
backend/test/equivalenceHttp.test.js
backend/test/fcnExecutor.test.js
backend/test/replayAuthorization.test.js
backend/test/research.test.js
backend/test/technicalAuthorityParity.test.js
docs/architecture/issue_142_inferencia_replay_dos_fuentes.md
frontend/scripts/checkIssue142Browser.mjs
frontend/scripts/checkIssue142DevelopmentBrowser.mjs
frontend/scripts/checkIssue142DevelopmentRead.mjs
frontend/scripts/checkIssue142EquivalenceBrowser.mjs
frontend/scripts/checkIssue142HeaderLayoutBrowser.mjs
frontend/scripts/checkIssue142HierarchyBrowser.mjs
frontend/scripts/checkIssue142StatusRaceBrowser.mjs
frontend/scripts/checkIssue142UxBrowser.mjs
frontend/src/App.jsx
frontend/src/components/AppDialog.jsx
frontend/src/components/AppHeader.jsx
frontend/src/components/DataSourceControls.jsx
frontend/src/components/EcgMonitor.jsx
frontend/src/components/EcgToolbar.jsx
frontend/src/components/InferencePanel.jsx
frontend/src/components/InferenceTechnicalDetails.jsx
frontend/src/components/LiveSourceBar.jsx
frontend/src/components/ReplaySourceControls.jsx
frontend/src/components/StatusPanel.jsx
frontend/src/components/TechnicalPanel.jsx
frontend/src/hooks/useEcgCapture.js
frontend/src/hooks/useEcgReplay.js
frontend/src/hooks/useEcgWebSocket.js
frontend/src/hooks/useInferenceService.js
frontend/src/hooks/useReferenceReplay.js
frontend/src/lib/apiConfig.js
frontend/src/lib/ecgCaptureSelection.test.js
frontend/src/lib/inferenceClient.js
frontend/src/lib/inferenceClient.test.js
frontend/src/lib/inferencePresentation.js
frontend/src/lib/inferencePresentation.test.js
frontend/src/lib/inferenceServiceStatus.test.js
frontend/src/lib/issue142Mode.test.js
frontend/src/lib/monitorPresentation.js
frontend/src/lib/monitorPresentation.test.js
frontend/src/lib/referenceReplay.js
frontend/src/lib/referenceReplayClock.test.js
frontend/src/lib/replaySourceControls.test.js
frontend/src/lib/runTests.js
frontend/src/lib/signalHierarchy.test.js
frontend/src/styles/app.css
ml/src/rhythm/web_fcn_inputs.py
ml/src/rhythm/web_fcn_worker.py
ml/src/rhythm/web_replay_bridge.py
ml/tests/test_web_fcn_inputs.py
ml/tests/test_web_fcn_worker.py
ml/tests/test_web_replay_bridge.py
```

No se proponen archivos de `private/`, `ml/data/`, `ml/models/`, `ml/reports/`, `.env`, credenciales, pesos, arrays, capturas o artefactos operativos. Los 62 archivos son texto UTF-8; se revisan diff, archivos nuevos y patrones habituales de secretos, sin candidatos detectados. Esto no se presenta como garantía absoluta de ausencia de secretos. El modelo/receta/dataset/ledger y los permisos históricos no cambian. Ningún dato, peso, autorización o evidencia sensible ha sido añadido al índice ni publicado por esta intervención.

La configuración de desarrollo y los guiones versionados solo contienen referencias a ubicaciones privadas, no sus contenidos. La cadena histórica `capabilities.phase_c` es metadata estática; el resultado real de la campaña se consulta en `campaign`. Se conserva esa diferencia documentada, sin alterar el runtime congelado durante el cierre ni repetir C.

### 23.5 Propuesta de PR y operaciones pendientes

Recomendada **PR normal / Ready for review** hacia `develop`, compare `feat/issue-142-inferencia-replay-dos-fuentes`. La justificación se limita a la DoD: no queda una fase técnica ausente, una corrección material demostrada ni una comprobación manual requerida sin acreditar; queda la revisión final de la entrega y el proceso administrativo propio de una PR. Estas actuaciones no exigen por sí mismas Draft. Si la revisión descubre un incumplimiento material de la DoD, se deberá reflejar antes de publicar; no se inventa ese incumplimiento ahora.

Título propuesto: **`feat(web): integrar inferencia y Replay con equivalencia FCN verificada (#142)`**. Descripción completa preparada para revisión, con implementación, procedencias de pruebas, C real, resultado adverso, límites y cuestiones científicas separadas. Referencia `Refs #142`, sin cierre automático mientras no se ordene el cierre. La PR no existe por esta preparación y no se declaran checks ni ausencia de conflictos remotos.

Solo se actualiza la cabecera y se añade esta sección 23; las secciones 1–22 se conservan literalmente como cronología. Se preservan todos los cambios anteriores y las evidencias reales. Inventario, diff incremental y propuesta completa privados: `private/issue142/closure-proposal-20261027/`, ignorados. Sin staging, commit, push, PR remota, merge, cierre o cambios en Projects. Horas previstas 10 h y reales NO_REPORTADAS; sin ampliación retroactiva de Sprint 10 ni traslado automático de carga.
