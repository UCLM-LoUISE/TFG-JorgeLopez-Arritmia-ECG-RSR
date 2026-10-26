# Issue #142 — Servicio integrado y Replay de las dos fuentes

**Estado vigente — 26/10/2026, adenda §16:** Replay original delimitado de 100/train y 203/validation comprobado; ejecutor FCN implementado y probado con fixtures. C real `NOT_PERFORMED / BLOCKED`, cero forwards reales y DoD `PARTIAL`. Las secciones 1–15 y el párrafo siguiente conservan el estado cronológico de sus respectivas entregas.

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
