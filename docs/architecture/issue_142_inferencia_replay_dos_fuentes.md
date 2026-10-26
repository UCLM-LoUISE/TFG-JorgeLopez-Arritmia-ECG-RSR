# Issue #142 — Servicio integrado y Replay de las dos fuentes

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
