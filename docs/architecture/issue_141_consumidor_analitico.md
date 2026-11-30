# Issue #141 — Consumidor analítico independiente de la visualización

> **Continuidad documental — 29/10/2026.** La aceptación técnica de §16 se conserva. La historia Git local contiene su integración mediante PR #152, commit `bab68e1e1e11916d42d3d40f8aa97e5e9bfdb710`, ancestro de `develop` local. Por tanto, «integración pendiente» en el cuerpo inferior describe el corte del 26/10, no el estado local actual. No se ha consultado el estado remoto de la issue ni se certifica su cierre administrativo. La doble scrollbar se corrigió posteriormente; la evidencia de esa corrección y la evolución de FC/eventos están en [el estado de plataforma del 29/10](estado_plataforma_ecg_2026-10-29.md). #142 aportó la integración de inferencia, sin convertir al consumidor #141 en un detector R ni habilitar FCN sobre ADC. El cuerpo y sus pruebas históricas se conservan; no se reejecutan ahora.

**Fecha:** 25/10/2026. **Sprint:** 10. **Código local:** S10-07.
**Rama:** `feat/issue-141-consumidor-analitico`.
**Base local de develop:** `ef9762e1963c2c5634da432e8da8cd34b6d53829`.
**Estado vigente — 26/10/2026:** `ACCEPTED_BY_AUTHOR_ENGINEERING_SCOPE`, tras la aceptación expresa del autor y verificaciones finales de §16. `MANUAL_BROWSER_REVIEW: PASS_AUTHOR_ATTESTED` solo para sus escenarios declarados; `MANUAL_API_MOCK_REVIEW: NOT_PERFORMED_BY_AUTHOR`. Integración remota y cierre administrativo pendientes.
**Procedencia histórica:** los apartados 1–15 conservan las rondas 94/119/134 PASS y R7 con 133 frontend más seis históricos del puente. La propuesta de PR de §12 es histórica. Para aceptación y descripción vigente prevalece §16; la evidencia manual y de terceros conserva su procedencia y no amplía la validación científica.

## 1. Autoridad, base y alcance

El autor confirmó expresamente que `develop` estaba actualizado y que la PR #151 de #139 estaba fusionada, y autorizó continuar sin repetir el preflight remoto bloqueado. Codex comprobó localmente rama, HEAD, índice y árbol limpios; no atribuye a esta intervención una verificación remota. El commit base tiene los padres `3dd550d1829480d10da94eae419b273d9130718f` y `641a7793709c38e6071ac11cebb0be998fa36eb2`, y contiene el informe de #139 y la política temporal. No existía una rama local #141 que sobrescribir. La rama nueva se creó exactamente desde esa base.

Fuentes contrastadas:

- [#94: contrato ecg_signal_inference/1.0.0](issue_94_contrato_senal_procesamiento_inferencia.md).
- [#104: perfiles de preparación](../ml/issue_104_preparacion_perfiles_ecg.md).
- [#107: Replay y localización temporal](issue_107_replay_fc_localizacion_temporal.md).
- [#125: adaptador MIT-BIH y anotaciones](../ml/issue_125_replay_mitbih_anotaciones.md).
- [#139: decisiones y freeze](../ml/issue_139_finalistas_estabilidad_freeze.md).
- [Política temporal común propuesta](temporal_policy_10s_nonoverlap_v1.md).
- Apartados pertinentes de [#92](../ml/issue_92_protocolo_ritmos_ecg.md), [#108](issue_108_instrumentacion_diagnostico_adquisicion.md) y [#120](../ml/issue_120_preregistro_evaluacion_reproducible.md), sin reabrir sus experimentos.

La evidencia de este informe procede de código y pruebas fabricadas; no usa las capturas 016/017 ni amplitudes MIT-BIH reales. No incorpora un predictor, un filtro visual, nuevas zonas de FC, episodios, calibración A0/mV o un generador clínico. Esas funciones conservan sus dependencias y decisiones propias.

## 2. Flujo anterior y conexión operativa

Antes, `useEcgWebSocket` llamaba directamente a `samplesFromMessage` y `appendSamples`: los valores inválidos podían descartarse antes de cualquier consumidor analítico. Replay cargaba las muestras válidas de `parseEcgCsv`, podía utilizar una cronología corregida/generada y, tanto en RAF como en seek, retenía solamente el sufijo visual de hasta 12.000 muestras. No había un consumidor de ventanas independiente.

Ahora el recorrido es:

```mermaid
flowchart LR
    W[Mensaje WS original] --> I[ecgIngestion]
    C[CSV: filas originales y offsets] --> I
    M[Adaptador MIT-BIH #125] --> A[analyticalConsumer]
    I --> A
    A --> O[Ventanas RAW y estados identificados]
    O --> F[Futura integración #142]
    I --> V[Normalización y retención visual]
    V --> G[Buffer y canvas]
```

Puntos concretos de inserción:

| Recorrido | Punto operativo | Orden y evidencia |
|---|---|---|
| Directo | [`useEcgWebSocket`](../../frontend/src/hooks/useEcgWebSocket.js), callback `ws.onmessage` → `ingestMessage` | `ingestRows` adapta cada fila original y llama al consumidor antes de `samplesFromMessage` y `appendVisual`. Las guardas del socket rechazan callbacks de conexiones antiguas. |
| CSV/captura | [`ecgCsv`](../../frontend/src/lib/ecgCsv.js), `parseEcgCsv` → `analyticalRows`/`analyticalEndOffsets` | Conserva también filas inválidas para análisis, sin usar índices o tiempos reparados para el dibujo. La salida visual anterior se mantiene. |
| Replay | [`useEcgReplay`](../../frontend/src/hooks/useEcgReplay.js), `loadParsedText`, RAF, `rebuildBufferAt` → `createEcgIngestion` | `deliverReplayThrough` entrega todo el prefijo original avanzado antes de recortar o decorar el sufijo visual. Seek reconstruye desde el origen original, no desde el buffer del canvas. |
| Captura guardada | [`useEcgCapture`](../../frontend/src/hooks/useEcgCapture.js), `loadSessionCsv`, y [`App`](../../frontend/src/App.jsx), `handleLoadSavedCapture` | Transmiten el identificador cualificado de captura a Replay. No confunden la sesión backend con la sesión del dispositivo. |
| MIT-BIH | [`MitBihReplayAdapter`](../../ml/src/rhythm/mitbih_replay.py) → `ingest({signal,reader_state})` | El puente ejecutado usa el adaptador real #125 y el consumidor real con un bundle temporal artificial. La base no tiene un endpoint o selector web MIT-BIH: no se declara integrado ese recorrido web; corresponde a #142. |

El consumidor no lee el buffer del canvas. Los hooks exponen `analyticalIngestionRef` y `analyticalState` para conectar posteriormente el servicio. No se añade una cola histórica de ventanas ni se persisten predicciones ficticias.

## 3. API y ciclo de vida

[`createAnalyticalConsumer`](../../frontend/src/lib/analyticalConsumer.js) es ESM puro, síncrono y CPU. No importa React, Torch, modelos, red o canvas.

| Operación | Semántica |
|---|---|
| `ingest({signal,reader_state}, {executionId,annotations})` | Recibe el contrato original #94/#125; devuelve ventanas emitidas y estado. `annotations` queda fuera de X. |
| `ingestFragment(signal,readerState,options)` | Forma equivalente para entregas contractuales. |
| `beginExecution({reason,reconstruction})` / `reset` | Invalida soporte pendiente, incrementa la ejecución y declara `reset` o `source_changed`; reconstrucción desde origen o no acreditada. |
| `finish(readerState,{executionId})` | Cierra sin extender artificialmente la frontera; emite la cola incompleta una sola vez. Un EOF antiguo no cierra una ejecución nueva. |
| `getState()` / `getSnapshot()` | Estado técnico, frontera y conteos, retención, última ventana resumida y política. `availability` describe el soporte pendiente, no sustituye al estado de las ventanas ya emitidas. |
| `dispose()` | Vacía soporte y eventos e impide nueva ingestión útil o reinicio. |

`createEcgIngestion` es el punto común utilizado por los hooks y por las pruebas integradas. Acepta mensajes single/batch, filas originales o entregas contractuales. Sus operaciones de Replay son `loadReplay`, `deliverReplayThrough`, `rebuildReplay` y `finishReplay`. El token de ejecución se valida antes de adaptar una entrega obsoleta o tocar el buffer visual.

Una recarga de CSV verifica además su identificador de solicitud antes de publicar el resultado del parseado/hash. La reconstrucción cambia `execution_id`, pero conserva el identificador semántico de una ventana cuando fuente, época, reloj, política y soporte coinciden.

Deshabilitar Replay cancela su RAF y evita que siga entregando una fuente inactiva. Al hacer seek hasta EOF, o reactivar una carga situada al final, se finaliza también el consumidor; no se depende de que vuelva a ejecutarse el RAF de reproducción.

## 4. Identidad y política temporal

La política común `rhythm_nonoverlap_10s`, revisión `1.0.0`, conserva SHA-256 canónico `00180f34060389cfcbe3243b803bf1de63f49a80626803687960c61deaf4d731`. Continúa siendo **SPECIFIED_PENDING_AUTHOR_REVIEW**: implementar su propuesta en #141 no constituye aprobación normativa ni altera campañas históricas.

Cada contexto materializa un `WindowPolicy` recuperable: identificador/revisión, referencia común, fuente a través de la identidad asociada, reloj, época, escala, duración, stride, origen, primera decisión, propósito `application`, política de calidad, `context_before_ticks=0`, `context_after_ticks=0` y `warmup_ticks=0`. La referencia incorpora un SHA-256 auténtico del JSON canónico, calculado por [`analyticalIdentity`](../../frontend/src/lib/analyticalIdentity.js) y contrastado con una implementación independiente de Node en fixtures. Un hash identifica contenido; no acredita autorización.

| Fuente | Rejilla y soporte | Procedencia y límite |
|---|---|---|
| Referencia | MLII/mV, 360 ticks/s, periodo 1, origen 0, `[0,3600)`, `[3600,7200)`; 3.600 muestras exactas | Registro y calibración identificados. Índice original = tick. 201 y 202 comparten grupo, conservando fuentes, épocas y relojes distintos. |
| ADC observado | A0/ADC_count, reloj millis identificado de 1.000 ticks/s, periodo uniforme `null`, duración/stride 10.000 ticks | Se usa un anclaje original explícito o el primer tick del prefijo original recuperable, registrado como decisión del adaptador. Se conserva entre lotes y seek. El conteo es observado, sin imponer 2.000 muestras. |

El perfil observado exige la política identificada `device_observed_200_v1`; rechaza una frecuencia declarada contradictoria. La frecuencia nominal no se convierte en frecuencia efectiva ni en una rejilla uniforme. Si faltan canal, reloj, anclaje o política acreditables, la vista puede continuar y el análisis queda no disponible.

Una regresión de reloj sin época original abre un segmento observado local nuevo. Ese identificador **no certifica un reinicio físico**. Los campos `device_session_id` y `firmware_build_id` no se inventan. En CSV, `session_id` de captura no se reutiliza como sesión del dispositivo.

La identidad de texto CSV se calcula con WebCrypto cuando está disponible; es un hash de los bytes UTF-8 del texto recibido, no del archivo RAW físico. Sin WebCrypto se usa una identidad local nueva por carga y no se inventa un hash. Dos cargas sin esa identidad de contenido no prometen equivalencia entre sí. El Replay dentro de una carga sí conserva su fuente al reconstruir.

## 5. Completitud, calidad y transiciones

- La frontera original `data_complete_until_tick` acredita entrega, no ausencia de pérdidas. El sucesor puede cerrar una ventana anterior, pero su valor queda fuera de X en `[start,end)`.
- Un frontier futuro, regresivo o no acreditado se rechaza. Al EOF observado no se añade un periodo nominal al último tick. Una cola incompleta tiene `decision_time=null` y `insufficient_data`.
- Se verifican orden, duplicados, índices, valores finitos y gaps tanto dentro de una entrega como entre entregas. No se interpola, rellena, replica ni normaliza la señal.
- Los gaps abiertos que cruzan una frontera invalidan ambos soportes afectados; un gap que termina exactamente al inicio no invalida por sí solo la ventana posterior completa. La rejilla no se desplaza para ocultar el hueco.
- Para ADC, la política identificada detecta separación observada superior a 15 ms; para referencia, se exige el periodo 1. Los saltos de índice se conservan independientemente del tiempo.
- Los eventos emitidos son recuperables: `event_id`, tipo #94, muestras/ticks laterales, número de pérdidas conocido o `null`, regla y evidencia. `technical_quality.event_refs` resuelve contra `continuity_events`.
- Datos no finitos se representan como inválidos explícitos (`null`) y X se anula; no se sustituyen por cero. Una ventana constante falla la guarda técnica conservadora de #94. Estas guardas no son validación clínica ni estimación de sensibilidad.
- Cambios de fuente, registro, canal, unidad, reloj, época o procedencia crean contextos separados. Entregas de una ejecución antigua no completan el soporte nuevo.
- Un rechazo inicial conserva el ámbito de fuente/época identificable. No bloquea otra fuente válida, pero tampoco se rescata silenciosamente la misma época rechazada; si no se conoce el ámbito, se exige reset explícito. EOF conserva los errores previos incluso sin un contexto válido inicial.
- El seek reconstruye el prefijo original hasta el cursor, con ejecución nueva. Sin origen recuperable, se declara `invalid_data` y `reconstruction_not_verified`; no se construyen ventanas artificiales desde un sufijo visual.

Se conservan los enums #94: ventanas `ready|not_ready`, calidad `pass|fail`, motivos `warming_up`, `insufficient_data`, `gap`, `invalid_data`, `incompatible_input`, `source_changed`, `reset`. No se emite `InferenceResult`: `inference_error` y la predicción pertenecen a #142.

## 6. Separación de datos y memoria

X contiene exclusivamente amplitudes originales finitas del soporte válido. Índices, ticks, identidad, política, procedencia, eventos y anotaciones permanecen en campos independientes. `expected=null` en las ventanas del consumidor; las referencias se conservan aparte para el alineador posterior. La etiqueta no decide elegibilidad analítica.

La retención analítica está acotada por defecto a 12.000 muestras y 12.000 incidencias; no se alimenta del límite visual, aunque ambos defaults coincidan. Un exceso causa indisponibilidad explícita, sin aparentar soporte completo. El núcleo limita además a 256 ventanas una entrega con salto temporal patológico. Conserva una última ventana **resumida**, sin almacenar un historial de X. Los callbacks y el receptor son responsables de cualquier persistencia posterior.

El buffer visual tiene su límite propio y puede perder todas las muestras de una ventana ya procesada sin cambiarla. Un prefijo grande se analiza antes de retener su sufijo; se evita el desbordamiento de argumentos `push(...array)` al recibir un bloque visual grande.

Replay conserva el CSV parseado completo y su canal de filas originales para reconstruir. **La memoria total de una carga crece con el tamaño del archivo**; no se afirma que el lector CSV sea streaming ni de memoria constante. Los buffers pendientes del consumidor sí están acotados. Reconstruir desde origen tiene coste lineal y puede bloquear brevemente el hilo en archivos grandes. Un Web Worker/lector por bloques requeriría una tarea posterior justificada, sin reemplazar ahora soporte por datos del canvas.

## 7. Inventario de implementación

| Archivo | Cambio |
|---|---|
| `frontend/src/lib/analyticalConsumer.js` | Núcleo de ventanas, estados, identidad, continuidad y ciclo de vida. |
| `frontend/src/lib/analyticalIdentity.js` | JSON canónico y SHA-256 síncrono de metadata. |
| `frontend/src/lib/ecgIngestion.js` | Bifurcación operativa antes de filtros/retención, adaptación original y reconstrucción. |
| `frontend/src/lib/ecgCsv.js` | Filas originales y offsets independientes de la salida visual. |
| `frontend/src/hooks/useEcgReplay.js` | Ingestión, reconstrucción, EOF y exposición del consumidor. |
| `frontend/src/hooks/useEcgWebSocket.js` | Ingestión anterior a normalización/retención y guardas de conexión/ejecución. |
| `frontend/src/hooks/useEcgCapture.js` | Descriptor cualificado de captura guardada. |
| `frontend/src/App.jsx` | Activación de Replay y transmisión del descriptor. |
| `frontend/src/components/TechnicalPanel.jsx` | Diagnóstico de estado de construcción y última ventana, sin predicción ni promesa de compatibilidad. |
| `frontend/src/lib/analyticalConsumer.test.js` | Fixtures de límites, calidad, clocks, reconstrucción, identidad y memoria. |
| `frontend/src/lib/analyticalIdentity.test.js` | Hashes contrastados y entradas canónicas inválidas. |
| `frontend/src/lib/ecgIngestion.test.js` | Parser y mensajes reales → consumidor; retención, seek y procedencia. |
| `frontend/src/lib/ecgAnalyticalPipeline.test.js` | Normalizador backend real → ingestión frontend real → ventanas. |
| `frontend/src/lib/ecgHooksIntegration.test.js` | Hooks productivos con ciclo de React/plataforma artificial y canvas simulado, sin servidor ni navegador real. |
| `frontend/src/lib/runTests.js` | Registro de las pruebas nuevas junto a las regresiones anteriores. |
| `ml/tests/test_analytical_consumer_bridge.py` | Adaptador real #125 → consumidor JavaScript real, con bundle temporal fabricado y guardas. |
| `docs/architecture/issue_141_consumidor_analitico.md` | Este informe. |

No se modifica backend productor, firmware, infraestructuras científicas, recetas, fuentes congeladas, ledger o memoria académica. El nuevo test Python utiliza la fixture artificial ya existente de #125, sin modificarla ni abrir amplitudes reales.

## 8. Pruebas técnicas y procedencia

Las pruebas de esta entrega son técnicas, con números y metadatos fabricados; no son entrenamientos, smokes científicos, simulaciones clínicas AFIB o estimaciones sobre ECG real. Node `v22.23.4`, npm `10.9.9`. No se instalan dependencias ni se arrancan servidores.

Comandos finales realmente ejecutados sobre las mismas fuentes, con sus SHA-256 comprobados antes y después:

```bash
# Desde frontend/
npm test
npm run lint
npm run build

# Desde la raíz del repositorio
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_analytical_consumer_bridge.py' -v
git diff --check
```

| Verificación final | Resultado y alcance |
|---|---|
| `npm test` | **88 PASS**, 0 FAIL, 0 CANCELLED, 0 SKIPPED, 0 TODO; 10,739 s de tiempo máquina. |
| Desglose frontend | 21 casos preexistentes + **67 nuevos**: identidad 3, núcleo 37, ingestión 17, normalizador backend → ingestión 4, hooks/dibujo 6. |
| Puente Python → JavaScript | **6 PASS**, 0 fallos, errores u omisiones; 10,674 s de tiempo máquina. |
| Total único | **94 casos PASS**: 21 preexistentes y 73 nuevos. Nuevos: 40 unitarios y 33 de integración técnica, con límites indicados abajo. |
| `npm run lint` | PASS, sin advertencias. |
| `npm run build` | PASS; Vite 8.1.3, 40 módulos, 157 ms. No arranca servidor. |
| Tipos | No hay script TypeScript/typecheck en este frontend JavaScript; no se inventa una comprobación adicional. |
| Whitespace | `git diff --check` PASS; comprobación adicional de archivos nuevos sin trailing whitespace. |

No se suman repeticiones del mismo test como evidencia adicional ni se cuenta el fichero agregado de `node --test` como otra prueba. Las duraciones dependen del entorno y no son benchmarks científicos ni horas humanas.

El arnés de `ecgHooksIntegration.test.js` carga los cuerpos productivos de `useEcgReplay`, `useEcgWebSocket` y `EcgMonitor`. Solo sustituye los imports de React y la plataforma por un scheduler, RAF, WebSocket y canvas artificiales; compila JSX con Rolldown ya instalado. **No reimplementa la lógica del consumidor ni del dibujo**. Comprueba:

- Replay a velocidades 0,5/1/4/8 y agrupaciones RAF de 17/100/333/5.000 ms; dos ventanas completas y una cola, sin omisión al descartar la vista.
- Pausa sin avance analítico, seek hasta EOF, reconstrucción hacia atrás, restart, desactivación/reactivación, carga antigua rechazada y cancelación al desmontar.
- Callback WebSocket real con mensajes fabricados, descarte de buffer, reconexión, modo inactivo y callbacks obsoletos.
- Dibujo productivo con anchos 280/640/1.300, altos 210/320/700, DPR 1/2/3, ventanas visibles 2/8/30 s y redraw 17/250/1.000 ms, además de escala/rejilla/color. Se ejecutan llamadas reales de dibujo sobre el canvas artificial y se contrasta la igualdad de ventanas/X con Replay sin ese dibujo.

Es cobertura de lógica de hooks y dibujo con plataforma simulada, **no React DOM, navegador real o transporte físico**. La invariancia no se basa en cambiar variables desconectadas del recorrido de ingestión.

Logs locales de la ejecución final (no se versionan):

| Log | SHA-256 |
|---|---|
| `/tmp/issue141_frontend_full_tests_final.log` | `34d67187eb94feac11e79c8cdfcf51939741043dcdb5f7e3da518de786542148` |
| `/tmp/issue141_frontend_lint_final.log` | `a158119ae505ca8b2400122fd9341710f7cf751fe0d558c8cb5049990f44ffce` |
| `/tmp/issue141_frontend_build_final.log` | `d3e021cfb14cd41e272bceed8e7387f7e2963a22b375d2392d5f963bfb81727b` |
| `/tmp/issue141_adapter_consumer_bridge_final_20261025.log` | `fb0ec316378cc1328743eb907cf414bb735f70c26bc6255e40af51f3a0bcb003` |

Identidad final del núcleo probado: SHA-256 `ecda3eeb739b40ab9da1ae79da15d12dbbdf40ec53ee58e7ec6c1c6da625d064`. Inventario temporal de las 16 fuentes/pruebas efectivamente verificadas: `/tmp/issue141_sources_verified_final_20261025.json`; el informe se añade después de esas pruebas sin modificar las fuentes.

El puente utiliza `ReplayFixture` de #125: bundle temporal de 7.205 valores artificiales por registro, autoridad temporal de fixture y las funciones productivas del adaptador. Verifica lotes 1/10/32, dos ventanas completas más cola, referencias fuera de X, 201/202 separados, seek sin prefijo y reconstrucción determinista. Sus guardas de E/S, imports, red y procesos detectan accesos prohibidos en ese recorrido; no se presentan como un sandbox del sistema operativo.

La revisión y las regresiones detectaron defectos materiales antes de la entrega: EOF que ocultaba un motivo terminal previo, espacios que se convertían en cero, mensajes obsoletos que podían modificar el origen del adaptador, procedencia de anclaje inestable entre filas, expansión de un bloque visual grande mediante spread, ausencia de cierre analítico al hacer seek a EOF, RAF de una fuente deshabilitada y bloqueo inicial que contaminaba otra fuente. Se corrigieron y se conservan pruebas de regresión. Los resultados iniciales fallidos no se presentan como PASS históricos.

## 9. Matriz de trazabilidad a #107

`SPECIFIED` significa que #107 define el caso. `IMPLEMENTED` y `TESTED` se asignan a las piezas de #141 expresamente indicadas, no a toda la plataforma. Todos los fixtures de esta entrega son nuevos/artificiales: no son las capturas ni los ejemplos científicos I107-F-N/F-AF reales.

| Caso #107 | SPECIFIED | IMPLEMENTED en #141 | TESTED y límite |
|---|---|---|---|
| AC01 Replay MIT-BIH | Sí | Contrato #125 → consumidor | Puente artificial ejecutado, soporte exacto y referencias separadas. Endpoint/selector web y resultado predictivo pendientes #142. |
| AC02 test reservado | Sí | No se altera la guarda #125 | Puente protegido solo sobre autoridad temporal fabricada; cero accesos prohibidos observados. No se ejecuta aquí el caso específico de solicitud `split=test`; no se declara TESTED su denegación previa ni una auditoría global de sus guardas. |
| AC03 captura/identidad | Sí | Parser original, descriptor, sesión device separada | Tests de captura/CSV fabricados; no se recupera RAW clínico ni se declara equivalencia Directo/captura física. |
| AC04 Directo/épocas | Sí | Ingestión antes del recorte y segmentos observados | Lotes, reinicio, identidad y stale con fixtures. No captura física. |
| AC05 reloj CSV | Sí | Canal original separado del tiempo visual | Reloj original, ausente, ajustado/generado, filas inválidas y anclaje. |
| AC06 expected/predicted | Sí | Solo la frontera de ventana y separación de referencia | Alineación/resultado del predictor pendiente #142. No se declara probado el caso integral. |
| AC07 transiciones/ajenos | Sí | Anotaciones fuera de X; sin expected propio | Independencia de X y elegibilidad técnica probadas; `EvaluationTarget` y presentación pendientes #142. |
| AC08 pausa | Sí | Replay conserva soporte al no avanzar; Directo separado de vista | Hook real: pausa sin avance y descarte visual sin reiniciar analítica. Sin modelos/asíncronía predictiva. |
| AC09 lotes/velocidad | Sí | Mismo prefijo original antes del dibujo | Lotes 1/10/32/irregulares y entregas Replay pequeñas/grandes; igualdad de X/IDs/estados. Predicciones fuera de alcance. |
| AC10 seek/restart | Sí | Nueva ejecución y reconstrucción desde origen | Seek atrás/adelante, reinicio, reconstrucción exacta y rechazo de prefijo no acreditado. |
| AC11 cambio/asincronía | Sí | Identidad, ejecución, socket y solicitud de carga | Stale, canales/unidades/relojes/épocas y fuentes probados por componentes. Modelo/receta/respuesta de inferencia pendiente #142. |
| AC12 gaps/bordes | Sí | Eventos y rejilla conservados | Gap interno/entre lotes/cruce de frontera/final exacto de gap, sin reparación. |
| AC13 EOF | Sí | Frontera original y cola explícita | Referencia y ADC; cierre idempotente, incomplete sin decisión ficticia. |
| AC14 vista/filtro | Sí | Bifurcación anterior al recorte y decoración visual | Invariancia probada en ingestión y dibujo productivos con canvas artificial, dimensiones/DPR/zoom/RAF variables (§8). Filtro/predictor/FC propia fuera de #141. |
| AC15 FC disponible | Sí | No se implementa en #141 | Regresión anterior de helpers, sin nueva validación científica. Seguimiento #143. |
| AC16 FC/gaps/stale | Sí | No se sustituye el estimador en #141 | El consumidor protege sus soportes; no acredita el caso integral de FC. #143. |
| AC17 HF/LF | Sí | Fuera de #141 | No ejecutado; #143 conserva su estudio. |
| AC18 FC máxima/zonas | Sí | Fuera de #141 | No ejecutado; requiere método y decisiones de #143. |
| AC19 episodios/agrupación | Sí | Fuera de #141 | No ejecutado; no se convierte una ventana en episodio clínico. |
| AC20 episodios/discontinuidad/EOF | Sí | Solo la separación de soporte y EOF de ventana | Abstenciones, reglas de cierre y duración de episodios pendientes. |
| AC21 episodios/ejecuciones distintas | Sí | Solo invalidación del contexto de ventanas | Agrupador, respuestas predictivas y aceptación de episodios pendientes. |

No se afirma `21 TESTED` ni se altera la matriz histórica de #107.

## 10. Definition of Done de #141

Fuente: texto original facilitado por el autor, sin atribuirle verificación remota en esta intervención:

> «Consumidor operativo con pruebas de los casos declarados, metadata original preservada y entradas analíticas equivalentes por soporte/estado».
>
> «Solo contrato o fixtures sin componente operativo = PARTIAL».

Los controles siguientes son un desglose operativo de esa DoD y del prompt, no requisitos numerados literales de GitHub.

| Control | Evidencia | Estado / límite |
|---|---|---|
| Componente operativo anterior al descarte | Hooks → `ecgIngestion` → núcleo antes de normalización/retención | IMPLEMENTED; recorridos de parser/normalizador reales con fixtures. |
| Metadata, reloj, época y valores originales | Ventanas, `WindowPolicy`, procedencia, eventos y sidecar original | IMPLEMENTED / TESTED por componentes; no certifica hardware o calibración. |
| Ventanas MIT-BIH y separación 201/202 | Núcleo y puente #125 | TESTED artificial; sin endpoint MIT-BIH web en la base. |
| Lotes 1/10/32 e irregulares | Núcleo, ingestión y puente | TESTED; mismos soportes/IDs/X/estados. |
| ADC irregular sin conteo nominal inventado | Núcleo e ingestión | TESTED; compatibilidad FCN no establecida. |
| EOF, gaps y límites exactos | Núcleo, ingestión y puente | TESTED con frontera original. |
| Reset/cambio de fuente y stale | Ejecución, segmentación, guardas de hook | TESTED con hooks reales y plataforma artificial (§8); sin respuesta de predictor. |
| Seek/reconstrucción o rechazo honesto | Replay y adaptador contractual | TESTED; prefijo original completo o unavailable. |
| Invariancia frente a presentación | Fork de ingestión, hooks y dibujo productivo (§8) | TESTED CPU artificial; dimensiones/DPR/zoom/velocidad/RAF/retención no alteran soportes/X. |
| Memoria y limpieza | Retención analítica/visual independientes y `dispose` | TESTED límites técnicos; lector CSV completo no es de memoria constante. |
| Pruebas/lint/build e informe | §8 y matriz §9 | PASS; 94 casos únicos, lint y build, fuentes intactas durante la ejecución final. |
| Revisión y aceptación del autor | Entrega sin staging/commit ni cambios remotos | PENDIENTE; Codex no acepta la DoD en nombre del autor. |

## 11. Frontera de #142 y pendientes reales

#142 debe conectar el servicio y el modelo identificado, validar preparación/compatibilidad, serializar las ventanas necesarias, gestionar respuestas por ejecución y presentar N/AFIB/no disponible. Debe integrar también la ruta web MIT-BIH y el alineamiento de referencia cuando corresponda. La existencia de una ventana ADC técnicamente `ready` **no habilita** a introducirla en FCN MLII/mV/360 Hz.

La prueba CPU no acredita latencia de producción, escala de archivos arbitrarios, continuidad del hardware físico, navegador real o eficacia clínica. No hay inferencias nuevas, comparación de finalistas, acceso al test, generación AFIB sintética o revisión del freeze. #140 y #144 conservan sus restricciones. La política temporal propuesta sigue pendiente de revisión del autor.

La reserva de #141 es **9 h humanas previstas** dentro del 20–25/10/2026. Dedicación real **NO_REPORTADAS**; las duraciones de comandos son tiempo máquina y no se convierten en horas humanas. Consumo científico adicional: **0 fits, 0 screenings, 0 smokes, 0 QRS, 0 accesos a test, 0 reservas**. No se asigna `Estimate` numérico sin escala verificada.

El ledger leído al comenzar y al verificar conserva sus **66 eventos** y SHA-256 `567184660bd6aefe02699ab07ab116a2ddc301a7c3428e93a0978fd697d592ae`. No se reabre el presupuesto de #139. El corte del 25/10 no se amplía; cualquier deuda de integración se propone expresamente para #142 o para decisión del autor, sin traslado automático a Sprint 11.

## 12. Git, dictamen y PR futura

La entrega se mantiene sin staging, commit, push, PR, merge o cierre de #141. `develop` no se modifica directamente. Rama y HEAD siguen en la base indicada en §1; el índice coincide byte a byte con el inventario `git ls-files -s` inicial. Solo hay los **17 archivos** de §7: siete modificados y diez nuevos. No hay archivos científicos privados ni artefactos de pruebas en el staging.

`git diff --check` PASS. `git diff --stat` de los siete archivos ya rastreados: **133 inserciones, 49 eliminaciones**; por definición no incluye los diez archivos nuevos sin rastrear. El inventario §7 los incluye todos. Se conserva un patch de revisión completo, incluidos los nuevos, en `/tmp/issue141_revision_20261025.patch` sin hacer staging.

**Dictamen final:** `READY_FOR_AUTHOR_REVIEW` para el alcance técnico de #141. Consumidor implementado y conectado, con pruebas ejecutadas de los casos exigidos. La aceptación final de la DoD por el autor y la integración Git siguen pendientes. Los límites globales de §9/11 no se convierten en funcionalidades terminadas. No se declara `Done`, no se cierra #141 ni se inicia #142.

Título sugerido, sin crear PR:

```text
feat(ecg): integrar consumidor analítico independiente del canvas (#141)
```

Descripción propuesta:

```markdown
## Objetivo

Construye ventanas analíticas desde las muestras y tiempos originales antes de los filtros y descartes visuales. Conecta Directo y Replay CSV, conserva procedencia y separa X, anotaciones y presentación.

## Alcance y verificación

Consumidor contractual #94 con ventanas semiabiertas, política materializada, continuidad, EOF, ejecución y reconstrucción tras seek. 94 pruebas PASS (21 anteriores y 73 nuevas), lint sin avisos y build PASS; fixtures CPU de núcleo, ingestión real, hooks/dibujo con plataforma artificial y puente del adaptador #125.

## Límites

No incorpora inferencia ni demuestra compatibilidad A0→MLII. El endpoint web MIT-BIH y el alineamiento predictivo corresponden a #142. No modifica experimentos, ledger o test. La política temporal común continúa como propuesta pendiente de revisión.

Aceptación final del autor y condiciones administrativas pendientes; esta propuesta no solicita cierre automático.

Refs #141
```

## 13. Correcciones de revisión independiente — 25/10/2026

### 13.1. Autoridad, conservación y procedencia

El autor autorizó correcciones focalizadas mediante `Prompt_Correcciones_Issue_141.md`, manteniendo la rama y los cambios actuales. Al comenzar se verificaron HEAD `ef9762e1963c2c5634da432e8da8cd34b6d53829`, siete archivos modificados, diez nuevos e índice sin cambios. No se exigió un árbol limpio ni se repitió la autenticación remota. Copia verificada de los 17 archivos y su inventario SHA-256: `/tmp/issue141_independent_review_before_20261025/`. No se descartó la entrega inicial.

La revisión independiente aportada por el autor reprodujo **3 pruebas de identidad y 37 del núcleo, 40 PASS**, sobre SHA `ecda3eeb739b40ab9da1ae79da15d12dbbdf40ec53ee58e7ec6c1c6da625d064`. No reejecutó las 94 pruebas, lint, build o navegador. Las 94 PASS y sus logs de §8 conservan su procedencia de Codex; no se atribuyen al auditor independiente. Los logs nuevos usan rutas diferentes y no sustituyen esos antecedentes.

### 13.2. R1 — Finalización y gap sobre la frontera

**Reproducido y corregido.** Con ticks 0…7199 excepto 3600, los lotes 1/10 emitían `[0,3600)` ready; lotes 32/grande emitían gap en ambas ventanas. Causa: al finalizar una entrega se tomaba `último_tick+1` como permiso inmediato de emisión, antes de conocer el borde siguiente. En una entrega grande el sucesor 3601 ya permitía registrar `(3599,3601)` antes de cerrar la primera ventana.

No se cambia el contrato. [#94](issue_94_contrato_senal_procesamiento_inferencia.md), líneas 121–125 y 141–148, separa frontera entregada y continuidad, define el gap abierto y exige comprobar los bordes; su línea 196 admite retrasar emisión sin extender soporte. [#107](issue_107_replay_fc_localizacion_temporal.md), líneas 148–150 y 207–209, conserva esas distinciones; [#125](../ml/issue_125_replay_mitbih_anotaciones.md), líneas 90–98, define el prefijo entregado y la reconstrucción. No hay obligación de emitir antes de poder verificar el borde.

**Solución:** conservar la frontera comunicada, separándola de la finalización. Sin EOF se espera conocer la marca sucesora de la frontera. Su valor queda fuera de X. EOF permite cerrar hasta la frontera original demostrada, sin prolongarla ni inventar un gap posterior. `decision_time` sigue siendo el final lógico, no la hora de emisión. Un gap fuera del soporte no invalida ventanas sanas.

**Regresiones:** comparación completa de semántica de ventanas y eventos para lotes 1/10/32/grandes, huecos 3599/3600/3601, flujo sano, EOF y causalidad. Para el hueco 3600, ambas ventanas son gap en todos los lotes; para 3599, la segunda puede ser sana; para 3601, la primera permanece sana. Se contrastan valores distintos y no finitos del sucesor sin introducirlos en X anterior.

Dos fixtures anteriores de los casos de reconstrucción/stale pasan de 3.600 a 3.601 muestras para aportar un sucesor explícito sin EOF; conservan sus aserciones. Se añade una prueba que exige no emitir antes del sucesor. No se borra el control ni se debilita la disponibilidad esperada para ocultar R1.

### 13.3. R2 — Origen de referencia

**Reproducido y corregido.** La referencia con origen 100 y ticks 100…3699 emitía ready `[100,3700)`. El perfil `annotated_reference` exige ahora origen exactamente 0; devuelve `incompatible_input` y flag `reference_grid_origin_must_be_zero` si se contradice. No se reparan marcas ni se desplazan muestras.

El requisito procede de #94:121 y del reloj por registro de #125. No se traslada al perfil ADC: la regresión de dispositivo con origen 27.000 sigue produciendo su ventana válida desde ese anclaje.

### 13.4. R3 — Reconexión, época y anclaje

**Reproducido y corregido.** Tras observar origen 0 y reiniciar ejecución, la misma época original reaparecía en 5005 y se reanclaba a ese tick, emitiendo ready `[5005,15005)`. La variante de dispositivo con origen 12.345 también se reanclaba indebidamente. Un reset de transporte no acredita un origen científico nuevo: #94:114,121,246 y #107:148.

**Solución:** separar el estado de ejecución del registro acotado de anclajes originales. La clave del anclaje es **fuente, reloj efectivo y época original**, independiente de canal, derivación o unidad; esos metadatos siguen separando el contexto de ventanas. La revisión cruzada detectó y cerró un bypass adicional en la primera corrección: cambiar `lead=unknown` a `I` permitía perder el anclaje si se usaba la clave completa de contexto. Las unidades contradictorias continúan rechazadas, sin perder el origen recordado al restaurar ADC.

La misma época explícita conserva origen 0/12.345. Sin el prefijo original, el consumidor declara `invalid_data/reconstruction_not_verified`; no produce una ventana ready reanclada. Hay un máximo de **32 anclajes**. Si se pierde el historial de una época, no se reconstruye su origen desde un paquete reanudado; hace falta un anclaje original acreditado o reconstrucción. El límite no aumenta la retención de amplitudes.

Las tres reproducciones previas de R3 se observaron en salida de `exec_command` (incluidos los ready `[5005,15005)` y `[17350,27350)`); no se guardó un log independiente de ellas. Los archivos `/tmp/issue141_r3_*_regressions.log` contienen pruebas **posteriores**, no se presentan como logs del fallo original.

Sin época original, cada reconexión incierta recibe otro identificador monotónico de segmento observado. No se reutiliza `observed-segment:1` con otro origen ni se afirma un boot físico. La carga/reconstrucción de CSV desde su prefijo original sí reconstruye determinísticamente esos identificadores. Se verifican retorno A→B→A, caché agotada, orígenes no cero, época explícita, reloj y callbacks obsoletos del hook WebSocket real con plataforma artificial.

Un caso anterior del pipeline comparaba historiales distintos: el control no había recibido el segmento previo a la reconexión. Se le aporta ahora ese mismo prefijo; se mantiene la igualdad semántica completa contra el recorrido sin entrega obsoleta y se añade la obligación de que la época nueva difiera de la antigua. No se elimina la comprobación de igualdad ni se aceptan IDs reutilizados.

### 13.5. R4 — Selección asíncrona de capturas guardadas

**Reproducido y corregido; defecto preexistente.** `git show HEAD` confirma que App y `useEcgCapture` ya esperaban la respuesta API sin vincularla a la selección vigente. El diff inicial de #141 añadió descriptor/hash, pero no originó la carrera. `CaptureControls` deshabilita selector y botón mientras `loading`; limita A/B mediante la UI normal. El callback admite concurrencia, y cerrar el diálogo y cambiar modo o CSV local mientras sigue pendiente sí deja el tramo vulnerable.

**Solución:** token de selección desde antes del fetch hasta después de parseado/hash y antes del cambio de modo. Una captura nueva, CSV local, cambio de modo o desmontaje invalidan las solicitudes anteriores. El hook API comprueba requestId y montaje antes de publicar éxito/error. `invalidatePendingLoad()` enlaza esa selección con las guardas existentes de `file.text()` y hash del Replay. Las respuestas obsoletas se ignoran; no se afirma que el HTTP enviado se aborte.

El cleanup usa alias de callbacks estables y sus dependencias exactas. No incluye objetos de hook que cambian en cada render, lo que invalidaría una selección aún vigente. No se suprime el lint. Gestión start/stop/delete, diseño de la biblioteca y aspecto de la interfaz quedan fuera de esta corrección.

[`ecgCaptureSelection.test.js`](../../frontend/src/lib/ecgCaptureSelection.test.js) ejecuta los cuerpos productivos de App, `useEcgCapture` y Replay con API fabricada: A lenta/B rápida, cambio de modo, sustitución por CSV local, errores/loading obsoletos, desmontaje, hash pendiente y casos vigentes positivos. Los componentes hijos y la plataforma son dobles: no se afirma React DOM ni E2E de navegador.

### 13.6. Verificaciones efectivas y fallos intermedios

Se mantienen las 21 regresiones anteriores; el cuerpo de `runTests.js` desde sus imports originales coincide con HEAD. No se suman repeticiones como casos nuevos. En el núcleo se conservan los 37 casos previos, con la corrección de fixtures causal explicada arriba.

| Fase | Resultado observado y procedencia |
|---|---|
| R1/R2 antes de corregir | Nuevo conjunto: 40 PASS / 4 FAIL; reproducción del empaquetado y origen desplazado guardada en `/tmp/issue141_R1_R2_before_20261025.log`. |
| R1 intermedio | 42 PASS / 2 FAIL por las fixtures previas sin sucesor; se documenta por qué requerían el mismo borde causal que el código. |
| R4 antes de corregir | Seis escenarios fallidos, incluidos sustitución, modo, CSV local, error/loading obsoleto, nueve setters tardíos y hash; `/tmp/issue141_r4_before_20261025.log`. |
| Primera batería conjunta | 112 PASS / 1 FAIL; el control de reconexión tenía distinto historial. Un aviso lint de dependencias App. Se conservan logs `*_initial_20261025.log`; no se presenta esta fase como PASS. |
| Batería frontend final | **113 PASS, 0 FAIL/CANCELLED/SKIPPED/TODO**, 12,311 s de tiempo máquina. |
| Puente #125 final | **6 PASS**, 0 fallos/errores/omisiones, 10,296 s; mismo núcleo y test antes/después. |
| Lint final | PASS, **sin avisos**. |
| Build final | PASS, Vite 8.1.3, 40 módulos, 151 ms. |
| Whitespace, integridad y enlaces | `git diff --check` PASS; inventario de fuentes y comprobaciones finales descritos abajo. |
| Navegador real | **MANUAL_BROWSER_REVIEW_PENDING**. No hay herramienta de navegador conectada y no se inicia un servidor para leer datos reales. |

**Total único vigente: 119 PASS**, no 94+119. Son 21 casos anteriores y 98 nuevos de #141; esta ronda añade **25 casos** a los 94 anteriores. Desglose frontend: identidad 3, núcleo 44, ingestión 24, pipeline 4, hooks/dibujo 9, selección API/App 8, regresiones anteriores 21; además seis del puente Python/JavaScript.

Comandos ejecutados:

```bash
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_analytical_consumer_bridge.py' -v
git diff --check
```

Se ejecutaron los tres primeros desde `frontend/` con sus formas `npm test` / `npm run lint` / `npm run build`, equivalentes a las rutas explícitas anteriores. Node 22.23.4, npm 10.9.9, Python 3.12.3, NumPy 2.4.4. Sin instalación/actualización de dependencias, TypeScript inexistente ni servidores iniciados.

| Evidencia final | SHA-256 |
|---|---|
| `/tmp/issue141_revision_frontend_tests_20261025.log` | `4f2eff8f8af8f73eb7fd0de955410e7c5f3486817cf2d657a68c3ed45ae7983b` |
| `/tmp/issue141_revision_frontend_lint_20261025.log` | `a158119ae505ca8b2400122fd9341710f7cf751fe0d558c8cb5049990f44ffce` |
| `/tmp/issue141_revision_frontend_build_20261025.log` | `864a7bd7eb7863cfb1d149f26e16ed62e7770dce552afdd40c6be08d1fac80ea` |
| `/tmp/issue141_revision_bridge_20261025.log` | `36f6102a734c846e01095b40ab04f7bec835aa842ea0bbaababab6871d63ab61` |
| Núcleo final | `363b5ab120fd00c10d030c77818bd218c6f96738a3ac836340a5b5048e538801` |

Los SHA de las 17 fuentes/pruebas se guardan en `/tmp/issue141_revision_sources_20261025.json` y coinciden antes/después de la verificación conjunta. La revisión cruzada de R3/R4 no detectó otros defectos materiales demostrados tras cerrar el bypass de anclaje.

### 13.7. Frontend visible, arranque y revisión manual

**Lo visible:** la entrega inicial añadió el bloque «Ventanas analíticas» al panel técnico: intervalos emitidos, retención, estado y última ventana. App transmite el estado activo. Esta ronda evita que una captura antigua sustituya una selección posterior; no añade botones, opciones de velocidad, colores o predicciones. Ventana ADC ready significa soporte técnico apto para el siguiente componente, **no** compatibilidad FCN ni N/AFIB predicho.

**Lo interno:** CSV mantiene un canal original separado de los tiempos visuales, Replay reconstruye el prefijo y Directo analiza antes de la retención. La emisión comprueba ahora el borde; la reconexión conserva o delimita correctamente origen/época; App y carga API comparten invalidación de selección.

Scripts leídos de ambos `package.json`, desde la raíz del repositorio:

```bash
# Frontend: script dev = vite
npm --prefix frontend run dev

# Backend: script dev = node --watch src/server.js
npm --prefix backend run dev

# Alternativa backend: script start = node src/server.js
npm --prefix backend start
```

Frontend no tiene script `start`. Ambos servicios tienen `dev`. Los comandos son instrucciones para el autor; **no se han iniciado servicios**. El backend normal conecta al broker configurado: no hace falta arrancarlo para revisar CSV artificiales. Para esta revisión manual usar solo frontend, sin dispositivo/backend de datos reales; el mock API opcional responde localmente a `fetch` sin consultar capturas.

Fixtures preparados fuera del repositorio en `/tmp/issue141_revision_independiente_20261025/fixtures/`:

| Archivo | Datos y resultado esperado |
|---|---|
| `141_sana.csv` | 4.010 filas numéricas, ticks 0…20.045 ms; dos ventanas completas y cola de diez muestras incomplete en EOF. Ninguna predicción. |
| `141_hueco_frontera.csv` | Omite índices 2000…2009, sin reindexar ni reparar tiempos; el gap abierto cruza 10 s e invalida ambos soportes afectados. |
| `141_sin_reloj_original.csv` | Valores/índices y nominal, sin tiempo original; el gráfico puede usar su cronología de presentación, pero el análisis sigue no disponible. |

CSV de prueba no son ECG clínicos ni el generador de #144. Su manifest incluye SHA-256. Lista manual, **pendiente de ejecución por el autor**:

1. Abrir CSV sano en Replay; reproducir/pausar/reanudar. Cambiar 0,5x/1x/2x, zoom y tamaño de ventana/navegador. Sin excepciones; las ventanas se basan en datos originales. **La UI actual solo ofrece 0,5/1/2; 4/8 se ejercitan en el harness del hook, no se afirma que existan esos botones ni se amplía la interfaz.** Revisión visual a 4/8 queda pendiente si no se dispone de una herramienta de desarrollo que invoque el callback vigente.
2. Seek atrás/adelante, restart y seek al 100 %. La última cola queda `insufficient_data`, no se inventa soporte. Cambiar Directo/Replay sin hardware; no debe seguir avanzando una fuente deshabilitada.
3. En el CSV con hueco, pausar alrededor de 10,1 s y revisar última ventana `not_ready/gap`; al EOF la **última cola** puede mostrar `insufficient_data`, distinta del gap anterior. En CSV sin reloj original, verificar gráfica posible y análisis no disponible.
4. Abrir panel técnico: texto legible, estado distinto de predicción, sin errores en consola. La falta de conexión backend/MQTT no es por sí sola un fallo del consumidor CSV ni una cola incompleta.
5. API artificial opcional: instalar el contenido de `manual_api_fixture.js` en DevTools del frontend local, actualizar biblioteca y usar `fixture_141/A_lenta`. Cerrar biblioteca y elegir otro modo o CSV antes de 3,5 s: la respuesta no debe reactivar Replay ni publicar éxito de esa selección cancelada. El mock solo ofrece datos fabricados y rechaza mutaciones. Restaurar con `window.__restoreIssue141ApiFixture()` o recargar la página. A/B directo tiene cobertura CPU; no se fuerza desde botones que la UI deshabilita durante la carga.

**HTML y favicon:** el fuente `frontend/index.html` apunta a `/src/main.jsx`, sin diff frente a HEAD; `frontend/dist/index.html` generado por Vite referencia `/assets/index-*.js` y CSS y está ignorado por Git. El patrón de la copia remitida al auditor es compatible con una salida compilada; sin sus bytes originales no se certifica identidad de esa copia. No se sustituye el HTML fuente ni se incorpora `dist`. `frontend/public/favicon.svg` y ambos `package.json`/locks siguen sin diff: no se atribuyen cambios de favicon a #141.

### 13.8. DoD actual, paquete y Git

| Obligación | Evidencia vigente | Estado |
|---|---|---|
| Consumidor operativo antes de descartes | Hooks/ingestión productivos y suites técnicas | IMPLEMENTED / TESTED CPU artificial. |
| Equivalencia de lotes, soporte y eventos | R1 incluye las fronteras omitidas por la entrega anterior | PASS técnico, sin resultados clínicos. |
| Metadata, reloj, origen y época | R2/R3, reconexión real de hook con fixtures y bypass corregido | PASS técnico; sin certificación física. |
| Selección vigente, EOF, reset, seek, asincronía | R4 y regresiones anteriores conservadas | PASS técnico/plataforma artificial. |
| Invariancia visual | Dibujo y hooks productivos sobre canvas/plataforma artificial | PASS técnico; navegador real pendiente. |
| Fuentes, inventario y procedencia | Matrices §9/13, logs antiguos separados de nuevos, paquete fuente | Disponible para revisión; no se promocionan casos integrales de #107 no ejecutados. |
| Revisión visual del autor y aceptación final | Esta entrega y fixtures manuales | **MANUAL_BROWSER_REVIEW_PENDING / aceptación DoD PENDIENTE**. |

El inventario completo pasa a **18 archivos: siete modificados y once nuevos respecto a HEAD**. Se conservan los 17 de §7 y se añade solo `frontend/src/lib/ecgCaptureSelection.test.js`. De esos 18, TechnicalPanel, parser CSV, WebSocket, identidad y puente mantienen el contenido de la primera entrega; se suministran igualmente para reproducirla. No hay rediseño ni ampliación de #142.

Diff focalizado frente a la entrega anterior: `/tmp/issue141_correcciones_revision_20261025.patch`. Paquete para compartir/reproducir: `/tmp/issue141_paquete_revision_20261025.zip`, con fuentes, dependencias fuente de los tests, `TechnicalPanel.jsx`, `frontend/package.json`, `backend/package.json`, locks pertinentes, normas, informe, fixtures manuales y manifest. No incluye node_modules, dist, .env, claves, capturas, arrays reales, checkpoints o ledger. Las configuraciones estáticas necesarias de #104 se copian sin cambiar el original.

Rama/HEAD siguen siendo los de §1; índice intacto, sin staging/commit/push/PR/merge ni cambios remotos. Ledger: **66 eventos**, SHA-256 `567184660bd6aefe02699ab07ab116a2ddc301a7c3428e93a0978fd697d592ae`, sin cambios. Configuraciones científicas, modelos, datos, test y presupuesto siguen intactos. No se ejecutaron ciencia, Torch, CUDA, QRS ni inferencias reales. Se conserva 9 h previstas y horas humanas reales NO_REPORTADAS; el tiempo de tests no acredita dedicación humana.

**Dictamen de esta ronda:** R1–R4 corregidos con evidencia técnica; entrega preparada para revisión manual del autor. No se acepta la DoD, no se afirma navegador PASS ni integración completa de plataforma, no se cierra #141 y no se inicia #142. La política temporal de #139 continúa propuesta pendiente de aprobación normativa.

## 14. Última revisión focalizada R5/R6 — 26/10/2026

### 14.1. Alcance y evidencias anteriores

El autor autorizó aclarar R5 y corregir R6 mediante `Prompt_Codex_Issue141_Ultimos_Casos_y_Cierre_Tecnico.md`. Se verificó la misma rama/HEAD, siete archivos modificados y once nuevos; el índice estaba vacío y las fuentes coincidían con el inventario de la ronda anterior. Respaldo verificado de los **18 archivos**: `/tmp/issue141_r5r6_before_20261026/`, con SHA-256, índice inicial y hash del ledger. No hubo descartes, autenticación remota ni cambio de rama.

Según la evidencia **comunicada por el autor**, una revisión independiente reprodujo 47 pruebas originales (44 núcleo y tres de identidad), siete comprobaciones adicionales de fronteras/origen/reconexión y recorridos en Chromium automatizado sobre la copia compilada anterior: CSV continuo, reloj ausente, gap próximo a 10,4 s y captura obsoleta tras cambiar a Directo, sin errores JavaScript observados. También reprodujo R6 sobre `index-C1-SuhBi.js`. Codex no ejecutó ni verificó los logs de ese Chromium: se registra su procedencia externa, sin añadir sus casos al conteo propio ni equipararlo al navegador local del autor.

Los 119 PASS de §13 permanecen como antecedente. No se repiten entrenamientos, inferencias, capturas ni estudios científicos. La doble scrollbar del diálogo sigue **aplazada por decisión expresa del autor**; no se toca CSS, dimensiones o estructura del diálogo.

### 14.2. R5 — Dictamen normativo y corrección

**Dictamen: defecto de atribución de anclaje corregido, sin decisión contractual pendiente.** El índice ADC 1001 y el tick 5005 no son errores por sí mismos. Lo incorrecto era conservar una época original explícita, atribuirle como origen el primer lote recibido y afirmar reconstrucción verificada sin acreditar ese origen/prefijo.

Fundamentos precisos:

- [#94](issue_94_contrato_senal_procesamiento_inferencia.md): líneas 84 y 114 identifican época y anclaje persistido, independiente del primer lote; línea 121 permite una captura iniciada a mitad del flujo si registra el origen realmente reproducible; líneas 244–251 exigen reconstrucción equivalente para la misma época archivada.
- [#104](../ml/issue_104_preparacion_perfiles_ecg.md): líneas 77–80 no fijan un origen ADC global ni permiten inventarlo al materializar la fuente.
- [#107](issue_107_replay_fc_localizacion_temporal.md): líneas 101/122/138 exigen procedencia recuperable, línea 148 conserva anclaje por época y línea 199 admite una nueva época conservadora cuando no se demuestra continuidad.
- [#125](../ml/issue_125_replay_mitbih_anotaciones.md): líneas 90–96 acreditan el prefijo desde cero en MIT-BIH. Esa regla específica no impone índice cero a ADC.
- La [política temporal propuesta](temporal_policy_10s_nonoverlap_v1.md), líneas 56–69, materializa el anclaje de `timebase`; **no acredita su procedencia** ni autoriza un origen nuevo. Su aprobación normativa sigue pendiente como antes.

Reproducción artificial persistida sobre el helper anterior:

```text
original_epoch=original-epoch, clock=clock, first_index=1001,
first_tick=5005, grid_origin_tick original ausente
ANTES: grid=5005, reconstruction_verified=true,
       ready [5005,15005) bajo la época original
DESPUÉS: grid=null, reconstruction_verified=false,
         not_ready / invalid_data / flag reconstruction_not_verified,
         windows=[]
```

Logs: `/tmp/issue141_r5_before_20261026.log` y `/tmp/issue141_r5_after_20261026.log`. Se conserva la identidad original y el RAW; no se fabrica origen, `WindowPolicy`, muestra o prefijo. El registro de anclajes no almacena ese `null` como un origen conocido. El núcleo distingue ahora el anclaje no acreditado mediante el flag específico `reconstruction_not_verified`, conservando `reason_code=invalid_data`.

Se mantienen dos ámbitos distintos:

| Caso | Resultado técnico |
|---|---|
| Época original explícita, sin anclaje declarado o recuperable | No disponible, incluso si el índice recibido es cero. Un ID de época o reloj no acredita por sí solo el origen. |
| Anclaje original declarado 0, pero solo se recibe sufijo desde 5005 | No disponible: falta el prefijo requerido. |
| Anclaje original declarado 5005, soporte original desde allí, índice inicial 1001 o sin índices adquiridos | Permitido; conserva esos índices/ticks sin renumerar. No exige arranque físico desde cero. |
| Captura/observación desde su inicio identificado, sin época original declarada | Segmento observado local con identidad y procedencia propias; puede empezar con índices no cero. Reconstrucción referida a ese segmento, sin certificar boot ni equivalencia con una época física anterior. |
| CSV que declara época original y omite su anclaje | No se transforma silenciosamente en otra época para habilitar ready. Queda no disponible hasta evidencia y nueva reconstrucción válidas. |
| Reconexión y retorno a época original conocida | Conserva el anclaje por fuente/reloj/época de R3; no reancla a otro paquete o derivación. |

Las ocho nuevas pruebas de ingestión cubren esos positivos y negativos, CSV con/sin anclaje y recuperación mediante nueva ejecución. El nuevo caso del núcleo comprueba null/ausente/NaN/Infinity, ausencia de política/verified, input intacto y el positivo ADC con origen 5005 e índices 1001. Una fixture de reconexión R3 declara ahora expresamente el anclaje auténtico de su escenario; no se utiliza índice cero como evidencia implícita. El caso de tiempos generados conserva su rechazo y cambia únicamente el flag genérico por el específico de reconstrucción.

### 14.3. R6 — Descarga frente a carga efectiva

**Dictamen: defecto corregido.** Antes, HTTP 200 con cuerpo `bad_not_csv` publicaba «Captura cargada correctamente», cambiaba a Replay y coexistía con el error de columna `value`. Se reprodujo con los cuerpos productivos y API fabricada: ocho casos R4 PASS y dos negativos R6 FAIL, log `/tmp/issue141_r6_before_20261026.log`. También se publicaba éxito mientras el hash aún estaba pendiente. El comportamiento preexistente no se atribuye como originado por #141.

Cambios mínimos del recorrido:

1. `useEcgCapture.loadSessionCsv` solo descarga texto y conserva la operación pendiente; no confirma éxito HTTP como carga válida.
2. `useEcgReplay` devuelve un resultado interno **loaded/error/stale** después de parser y hash, con las guardas de carga vigentes. No son enums nuevos de #94 ni estados científicos.
3. `completeSessionLoad` comprueba requestId, montaje y operación pendiente. Confirma éxito exclusivamente con `loaded`; ante error conserva su mensaje y no publica éxito; ante stale no confirma una carga.
4. App comprueba la selección antes/después de la validación y exige confirmación antes de activar Replay o cerrar la biblioteca. Se conservan invalidación por otra captura, CSV local, modo y desmontaje.
5. `CaptureControls` muestra el error real también estando ya en Replay. Su reemplazo anterior «Biblioteca local no disponible» ocultaba un error de CSV con HTTP satisfactorio. Solo cambia esa expresión de texto; clases, estructura y CSS permanecen intactos.

Después del mismo HTTP 200 inválido: modo anterior conservado, `loading=false`, sin mensaje de éxito, error concreto «El CSV debe incluir al menos la columna obligatoria value.» y estado de Replay `error`. No se suprime el error ni se fabrica ready. Con CSV válido, el éxito y cambio de modo ocurren solo tras finalizar la validación vigente. Una carga CSV válida no garantiza aptitud analítica o compatibilidad con un modelo.

La suite de selección conserva los ocho casos R4 y añade seis R6: CSV HTTP inválido, confirmación después del hash válido, fallo de hash actual, error obsoleto sustituido por CSV local, desmontaje durante hash y texto JSX real de `CaptureControls` en ambos modos. El caso anterior que esperaba éxito tras descarga se refuerza: exige pending/sin éxito hasta la confirmación de validación. Los hijos de App y la plataforma siguen simulados; el nuevo test de mensaje sí ejecuta el cuerpo JSX productivo de `CaptureControls`. No se afirma navegador real.

### 14.4. Baterías efectivamente ejecutadas

| Verificación | Resultado de esta ronda |
|---|---|
| Frontend completo | **128 PASS**, 0 FAIL/CANCELLED/SKIPPED/TODO; 13,261 s de tiempo máquina. |
| Desglose | Identidad 3, núcleo 45, ingestión 32, pipeline 4, hooks/dibujo 9, selección API/App/mensaje 14, regresiones anteriores 21. |
| Puente artificial #125 → consumidor | **6 PASS**, 0 fallos/errores/omisiones; 10,995 s. Usa el adaptador real y bundle temporal fabricado, sin ECG real. |
| Total único | **134 PASS**, incluidos los 21 casos anteriores. Quince casos nuevos respecto a los 119 de §13; no sumar 119+134 ni añadir las pruebas externas. |
| Lint | PASS, sin advertencias. |
| Build | PASS; Vite 8.1.3, 40 módulos, 159 ms. |
| Git/integridad | Índice intacto, rama/HEAD conservados y `git diff --check` PASS; fuentes probadas idénticas antes/después. |
| Navegador local del autor | **MANUAL_BROWSER_REVIEW_PENDING**. Chromium externo anterior comunicado por el autor se conserva como evidencia distinta (§14.1). |

Comandos: `npm test`, `npm run lint` y `npm run build` desde `frontend/`; desde la raíz, `.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_analytical_consumer_bridge.py' -v`. No se ejecuta descubrimiento ML general, inferencia, QRS o experimentos. Node 22.23.4, npm 10.9.9, Python 3.12.3, NumPy 2.4.4; sin instalar ni actualizar dependencias.

Resultados intermedios conservados: núcleo R5 44 PASS/1 FAIL antes de precisar el flag; ingestión 28 PASS/3 FAIL antes de corregir el origen (dos negativas nuevas y el flag genérico anterior); R6 inicial ocho PASS/dos FAIL; comprobación del mensaje Replay 13 PASS/un FAIL antes de mostrar el error real. No se convierten retrospectivamente en PASS.

| Log final | SHA-256 |
|---|---|
| `/tmp/issue141_r5r6_frontend_tests_20261026.log` | `4130168ee7a7e4d2b82a0262f4d5f743546ddca585f79fe4f852c0a2ce2823be` |
| `/tmp/issue141_r5r6_frontend_lint_20261026.log` | `a158119ae505ca8b2400122fd9341710f7cf751fe0d558c8cb5049990f44ffce` |
| `/tmp/issue141_r5r6_frontend_build_20261026.log` | `9b913ce18734fe767e52e7f81f5319f907b25d601c2f7b73ed25b09026134a06` |
| `/tmp/issue141_r5r6_bridge_20261026.log` | `d300ff446bc06c75ff4d796a12a2fc11a88e856db3cfa68c6821527cd5876b3f` |

La revisión cruzada en lectura de los cambios R5/R6 no identificó otro defecto material demostrado. No sustituye la aceptación del autor ni acredita interfaces de #142.

### 14.5. Inventario y SHA-256 de fuentes modificadas en esta ronda

| Fuente | SHA-256 final |
|---|---|
| `frontend/src/App.jsx` | `56f217b2a7891c33e93b11b426d91e7194e9f3bb2d2f1b7d5a5d6ed3d7232ad5` |
| `frontend/src/components/CaptureControls.jsx` | `cbf74741ed00bf281d4642a8f33a458a5d0a06c2319bc7447b6363c8b5a21829` |
| `frontend/src/hooks/useEcgCapture.js` | `31b021b6aac25076032db08419fa0048914d0a9cfc1cf7d6f68a35a71f9c1380` |
| `frontend/src/hooks/useEcgReplay.js` | `aaea01fa69e4d903b9663e7e64a63b7784400f48aef6f360e842e295971566ee` |
| `frontend/src/lib/analyticalConsumer.js` | `67898d6ed3f6dda36b843d4aec7bfa524aa4a3fbf0ea983d3cbba5381f7d4b38` |
| `frontend/src/lib/analyticalConsumer.test.js` | `bdff5e860a9758634f1335526abc9aa218cafa47d94aa64bc1264fcc20de1062` |
| `frontend/src/lib/ecgCaptureSelection.test.js` | `13ff44af48bb8852b70b0fa926a75cd6740aa661e6b6a5be7f183cb2729c5760` |
| `frontend/src/lib/ecgHooksIntegration.test.js` | `3e3de52c10db4980575bb48daef960fc68e27d19c0d26908901d8b3a70fdfe29` |
| `frontend/src/lib/ecgIngestion.js` | `30740ddea6b147ce49ab0878ee2ec8e937d398223e9ea10e7a2df19b869edad4` |
| `frontend/src/lib/ecgIngestion.test.js` | `12cc2bf57f23512fc2ad14ca82d686fa5c9c57660bef9de7ac679da33ac95e57` |

Se actualiza además únicamente este informe. El inventario completo respecto a HEAD contiene **19 archivos: ocho modificados y once nuevos**. Son los 18 anteriores más `frontend/src/components/CaptureControls.jsx`; no se añade otro archivo fuente/test en esta ronda. `runTests.js`, el puente Python, TechnicalPanel, parser CSV, WebSocket, identidad, CSS, HTML, favicon y paquetes/locks conservan su contenido anterior a R5/R6.

Inventario de las 18 fuentes/pruebas efectivamente verificadas: `/tmp/issue141_r5r6_sources_20261026.json`. El hash del informe y el inventario completo se entregan fuera de su propio contenido para evitar un hash autorreferente. Diff focalizado: `/tmp/issue141_r5r6_correcciones_20261026.patch`. El paquete actualizado de revisión se conserva en `/tmp/issue141_paquete_revision_20261026.zip`, sin sustituir el paquete histórico del 25/10 ni incorporar dist, node_modules, .env, datos o artefactos privados.

### 14.6. DoD y revisión mínima del autor

| Control | Estado vigente |
|---|---|
| R1–R4 | Conservados en las baterías completas; no se reabren experimentos. |
| R5 anclaje/prefijo | Corregido y probado con negativos y positivos sin imponer índice cero global; sin decisión normativa nueva pendiente. |
| R6 validación efectiva/éxito | Corregido y probado; error visible en ambos modos y guardas de selección conservadas. |
| Consumidor anterior a descartes visuales, X/metadatos separados | Conservados y probados con fixtures; no se añade inferencia N/AFIB ni compatibilidad ADC→MLII. |
| Navegador local y aceptación final | **MANUAL_BROWSER_REVIEW_PENDING / DoD PENDIENTE DE ACEPTACIÓN DEL AUTOR**. |
| Doble scrollbar | APLAZADA por decisión expresa del autor; no corregida ni presentada como resuelta. |

Revisión manual mínima en el frontend del autor, con las fixtures artificiales del paquete y sin backend/dispositivo real:

1. CSV sano: carga, pausa/reanudación, velocidad disponible, seek/restart/EOF y cambios de tamaño/zoom; dos ventanas completas y cola incompleta, sin predicción.
2. CSV con gap y CSV sin reloj: gráfica posible, estado analítico honesto; no confundir gap anterior con la cola `insufficient_data` de EOF.
3. API artificial con `bad_not_csv` y HTTP 200, tanto desde Directo como estando ya en Replay: conservar modo anterior, mostrar error de `value`, no mostrar «Captura cargada correctamente» ni cerrar la biblioteca como éxito.
4. API artificial con CSV válido: confirmar éxito y pasar a Replay solo después de la validación; durante esta conserva pendiente y los selectores de carga protegidos.
5. Carga lenta seguida de otra selección, CSV local o cambio de modo: la respuesta antigua no sustituye ni reactiva el contexto nuevo; revisar consola. No evaluar scrollbar en esta ronda.

La comprobación R5 de época original sin anclaje y su positivo con anclaje explícito está automatizada; el paquete incluye fixtures adicionales opcionales para inspeccionar ambos estados en el panel técnico sin datos reales. Las velocidades 4/8 conservan la prueba técnica del hook; no se añaden opciones a la UI actual.

Rama y HEAD permanecen en `feat/issue-141-consumidor-analitico` / `ef9762e1963c2c5634da432e8da8cd34b6d53829`; `develop` no se modifica. Índice sin cambios. Ledger intacto, **66 eventos**, SHA-256 `567184660bd6aefe02699ab07ab116a2ddc301a7c3428e93a0978fd697d592ae`. Cero nuevos fits/smokes/QRS, reservas o accesos a test; modelos, datos, presupuesto, backend científico, firmware y FIFO intactos. La corrección autorizada del 26/10 no cambia retroactivamente el calendario de Sprint 10; las nueve horas previstas y horas reales NO_REPORTADAS se conservan sin imputar tiempo máquina como dedicación humana.

**Dictamen final de esta intervención:** R5 y R6 corregidos, no regresión técnica R1–R4 y entrega preparada para aceptación del autor. No se acepta la DoD en su nombre. No hay staging, commit, push, PR, merge, cierre o inicio de #142. La revisión manual local y la decisión sobre la scrollbar permanecen diferenciadas.

## 15. R7 — Etiqueta del contexto de adquisición — 26/10/2026

**Dictamen: R7 CORREGIDO dentro de #141.** Cambio exclusivamente de presentación del estado de la tarjeta; no afecta a X, ventanas, preparación científica o inferencia. La aceptación final del autor sigue pendiente.

### 15.1. Causa y corrección mínima

El autor comunica que la revisión independiente verificó diez hashes, reprodujo 48 pruebas CPU y controles R5, y ejecutó el bundle R5/R6 en Chromium con API ficticia: el éxito falso de R6 ya no aparecía, pero persistía la etiqueta contradictoria de R7. Esta evidencia procede del autor/tercero, no de un Chromium ejecutado por Codex.

La causa se localizó en **dos puntos**, sin presuponer el componente:

- Antes, `deriveEmptyContextDisplay` en `frontend/src/lib/ecgUiPolicy.js:33–40` devolvía «Captura preparada» para cualquier `fileName`, independientemente de validación.
- `frontend/src/components/StatusPanel.jsx:108–111` solo transmitía el nombre y el modo, sin `replayState.status`. Por ello un nombre de archivo rechazado, conservado legítimamente como diagnóstico, se interpretaba como preparado.

Ahora StatusPanel transmite el estado real al mismo helper (`:108–112`). El helper (`ecgUiPolicy.js:33–77`) distingue:

| Estado Replay con nombre | Etiqueta de la tarjeta |
|---|---|
| `error` | «Captura no disponible»; explica que no hay metadatos validados. Conserva el nombre del archivo rechazado, sin inventar contexto. |
| `loading` | «Validando captura»; no confirma preparación. |
| `idle`, ausente o desconocido | «Captura no preparada». |
| `ready`, `playing`, `paused`, `finished` | Mantiene exactamente las etiquetas anteriores del CSV validado. |

La condición ampliada está fundada en el productor `useEcgReplay`: `ready` se asigna tras parser/hash satisfactorios; reproducir, pausar o finalizar son estados posteriores de un soporte cargado. No se cambia ese productor ni sus guardas. Sin archivo y en Directo se conservan los mensajes anteriores. No se modifica layout, CSS, scrollbar ni la representación de metadatos existentes.

### 15.2. Regresiones y comprobaciones efectivas

Se añadieron **cinco casos**, sin eliminar los anteriores: cuatro del estado derivado y uno del recorrido API artificial. El positivo anterior especifica ahora `replayStatus=ready`, manteniendo su misma expectativa; el nombre solo ya no se usa como prueba de validación.

| Prueba | Evidencia |
|---|---|
| CSV validado | Igualdad exacta de título, etiqueta y detalle para ready/playing/paused/finished. |
| Archivo rechazado | Nombre conservado como diagnóstico y «Captura no disponible». |
| Pendiente/no acreditado | loading/idle/estado ausente/desconocido nunca muestran «preparada». |
| Archivo no cargado y cambio de modo | Mensajes vacíos existentes conservados; Directo no reutiliza el contexto del CSV. |
| HTTP 200 + `bad_not_csv` desde Replay | Se ejecutan App, API y Replay productivos con dobles CPU, y su estado real alimenta el helper productivo: error, cero muestras, sin preview ni éxito y tarjeta no disponible. El cuerpo de StatusPanel se revisó para verificar la conexión; esta prueba no es React DOM ni navegador. |

Antes del cambio productivo, los nuevos controles fallaron con la etiqueta «Captura preparada»: helper **5 PASS / 2 FAIL**, API **14 PASS / 1 FAIL**. Logs conservados en `/tmp/issue141_r7_ui_before_20261026.log` y `/tmp/issue141_r7_api_before_20261026.log`. Después: helper **7/7 PASS**, API **15/15 PASS**. No se ocultan los resultados iniciales.

Verificación conjunta final, desde `frontend/`:

```bash
npm test
npm run lint
npm run build
```

Resultado: **133 pruebas frontend PASS**, 0 FAIL/CANCELLED/SKIPPED/TODO, 12,774 s de tiempo máquina; lint sin avisos; build Vite 8.1.3 PASS, 40 módulos, 181 ms. Las fuentes son idénticas antes y después de esa ejecución. Son cinco casos adicionales respecto al frontend de §14, no 128+133 pruebas diferentes.

**Puente #125: 6/6 PASS HISTÓRICOS CONSERVADOS, NO REEJECUTADO.** Su log de §14 conserva SHA-256 `d300ff446bc06c75ff4d796a12a2fc11a88e856db3cfa68c6821527cd5876b3f`. Se contrastaron hashes del núcleo (`67898d6e…`), identidad y test puente con el inventario R5/R6; además, fixture Python, adaptador, `evaluation_guards`, `signal_preparation`, perfiles y contratos permanecen intactos. El ajuste de etiqueta no cambia ese recorrido. No se presenta como una ejecución nueva del puente ni como CI remoto.

| Log de R7 | SHA-256 |
|---|---|
| `/tmp/issue141_r7_frontend_tests_20261026.log` | `f892430f13d57556b5912a06a0db33451e4c879255d2ba528316c16fa223d596` |
| `/tmp/issue141_r7_frontend_lint_20261026.log` | `a158119ae505ca8b2400122fd9341710f7cf751fe0d558c8cb5049990f44ffce` |
| `/tmp/issue141_r7_frontend_build_20261026.log` | `b07a6524d1ce03937cce6002daaf65e2f4a967098044ca6edb98d318bb641e1a` |

### 15.3. Alcance, inventario y revisión manual

Esta ronda modifica exactamente **cinco archivos**:

1. `frontend/src/components/StatusPanel.jsx`: transmite el estado a la tarjeta.
2. `frontend/src/lib/ecgUiPolicy.js`: corrige exclusivamente el estado derivado de ese contexto.
3. `frontend/src/lib/ecgUiPolicy.test.js`: conserva los tres casos previos y añade cuatro.
4. `frontend/src/lib/ecgCaptureSelection.test.js`: conserva los catorce casos previos y añade uno.
5. `docs/architecture/issue_141_consumidor_analitico.md`: cabecera vigente y esta adenda; apartados 1–14 conservados literalmente.

El estado acumulado de #141 pasa a **22 rutas: once modificadas y once nuevas** respecto a HEAD, porque las tres primeras rutas estaban limpias antes de R7. No se crean archivos fuente. Se conservan rama `feat/issue-141-consumidor-analitico`, HEAD/develop `ef9762e1963c2c5634da432e8da8cd34b6d53829` e índice sin modificaciones. Respaldo previo verificado: `/tmp/issue141_r7_before_20261026/`.

`git diff --check` PASS. El ledger conserva SHA-256 `567184660bd6aefe02699ab07ab116a2ddc301a7c3428e93a0978fd697d592ae` y, por identidad de bytes, sus 66 eventos históricos. No se abren amplitudes ni se realizan reservas, experimentos, inferencias, QRS, CUDA o acceso al test. Guardas R4/R6, núcleo, ingesta, modelos, datos, contratos y política temporal permanecen intactos. La consulta inicial al grafo de revisión agotó su plazo automático; se usaron lecturas locales autorizadas, sin atribuirle una revisión completada ni repetir autenticación remota.

Diff mínimo de R7: `/tmp/issue141_r7_correcciones_20261026.patch`; inventario y hashes: `/tmp/issue141_r7_inventario_20261026.json`. El paquete de §14 sigue siendo un archivo histórico de R5/R6; para revisar R7 se deben usar las fuentes actuales y su diff, no esa compilación anterior.

En Chrome del autor, recargar el frontend con el código actualizado:

- Desde Replay, cargar por API artificial HTTP 200 con `bad_not_csv`: la tarjeta debe mostrar «Captura no disponible», sin «Captura preparada», conservando el error de `value` y ausencia de éxito de R6.
- Cargar un CSV válido: contexto/metadatos y etiquetas válidas anteriores conservados; comprobar pausa/reproducción y que no aparecen errores nuevos.
- Durante una carga lenta o cancelada, no mostrar «preparada»; al cambiar a Directo, recuperar el contexto de Directo sin nombre del CSV ni metadatos inventados. Revisar consola.

**DoD: PENDIENTE DE ACEPTACIÓN DEL AUTOR / MANUAL_BROWSER_REVIEW_PENDING.** R7 no excede #141 y no requiere diferimiento. La doble scrollbar continúa aplazada; no se presenta como corregida. Sin staging, commit, push, PR, merge, cierre ni inicio de #142.

## 16. Aceptación técnica y revisión manual del autor — 26/10/2026

### 16.1. Decisión expresa y alcance

El autor acepta expresamente la DoD técnica de ingeniería de #141, condicionada a que el preflight y la batería final no revelen regresiones. La decisión procede del texto de aceptación aportado en la conversación y de `Prompt_Codex_Cierre_Tecnico_Issue_141.md`. La aceptación queda registrada como **`ACCEPTED_BY_AUTHOR_ENGINEERING_SCOPE`** una vez comprobado el PASS final de esta entrega; no es una aceptación inventada por Codex.

La entrega cubre el consumidor operativo, sus recorridos de ingestión pertinentes, ventanas y estados identificados, pruebas y trazabilidad. No declara completado todo #107, Replay web MIT-BIH o la plataforma. Tampoco autoriza test, inferencia ni tareas de #142. Por instrucción del autor, #141 debe permanecer **Open / In progress** hasta revisión e integración de la PR y decisión administrativa. No se realiza consulta o cambio remoto para acreditarlo.

### 16.2. Chrome local — evidencia comunicada por el autor

**`MANUAL_BROWSER_REVIEW: PASS_AUTHOR_ATTESTED`**, limitada a los casos siguientes, comunicados por el autor tras utilizar `npm --prefix frontend run dev` en Chrome local. Procedencia: declaración y observación visual aportadas por el autor, no una ejecución de navegador realizada por Codex. No se inventan rutas o hashes de capturas, imágenes recibidas, cronometrajes o campañas E2E.

| Escenario declarado | Observación comunicada | Límite de la evidencia |
|---|---|---|
| `sana.csv`, EOF | 4.010 muestras válidas; tres intervalos emitidos: dos ventanas completas y cola de diez muestras `not_ready/insufficient_data`; `end_of_source` y cero muestras analíticas pendientes al finalizar. | Observación del archivo y del panel, sin adjudicarle un hash o referencia clínica. |
| `sin_reloj.csv` | Gráfica visible, cero intervalos analíticos, `invalid_data` y `reconstruction_not_verified`. | La cronología visual no acredita tiempo científico. |
| `hueco.csv` | Durante la reproducción: `gap`, ventana `not_ready`, `index_gap` y `time_gap`. Al EOF la cola posterior mantiene su propio `insufficient_data/end_of_source`. | La cola final no demuestra reparación del hueco anterior. |
| Velocidad 1x y 2x | Mismo resultado final; selección de 2x comprobada visualmente. | No se midió con cronómetro que la duración fuese exactamente la mitad. |
| Pausa alrededor de 12,7 s | `paused`, 2.536 muestras reproducidas, un intervalo emitido y 536 muestras analíticas pendientes. | Snapshot observado; no se atribuye un seguimiento cronometrado prolongado de contadores. |
| Seek atrás a aproximadamente 5 s | `paused`, 995 muestras reconstruidas, cero intervalos, `warming_up` y ventana pendiente. La ventana anterior ya no pertenece a la nueva ejecución. | Se conserva el conteo aportado, sin sustituirlo por un cálculo nominal ni afirmar igualdad numérica de X mediante imágenes. |
| Reiniciar | `ready`, `00:00.0`, cero muestras reproducidas, cero intervalos, cero muestras retenidas y estado analítico `reset`. | Comprobación de ese reinicio, no de hardware. |
| Replay → Directo → Replay | Salida a aproximadamente 6,5 s y 1.291 muestras; Directo esperando señal; regreso alrededor de 6,5 s, `paused`, 1.291 muestras y cero intervalos. Tras reanudar: EOF, 4.010 muestras y tres intervalos con cola incompleta. | No hubo avance oculto observable en ese cambio; no acredita transporte físico ni una campaña exhaustiva de asincronía. |

**`MANUAL_API_MOCK_REVIEW: NOT_PERFORMED_BY_AUTHOR`** para la batería completa R6/R7 en este navegador después de la última modificación. R4/R6/R7 conservan pruebas CPU/plataforma artificial y evidencia externa anterior identificada en §§14–15. No se convierten en PASS manuales del autor. Zoom, dimensiones/DPR/canvas e igualdad exacta de X se respaldan por pruebas técnicas, no por atribuciones nuevas a sus capturas de pantalla.

### 16.3. Verificación técnica final, posterior al ajuste documental

Comandos autorizados desde la raíz:

```bash
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_analytical_consumer_bridge.py' -v
git diff --check
```

| Comprobación | Resultado y procedencia |
|---|---|
| Frontend completo | **133 PASS**, cero fallos/cancelaciones/omisiones/TODO; `PASS_CPU_FIXTURE`. |
| Puente artificial #125 | **6 PASS**, cero fallos/errores/omisiones; **REEJECUTADO en este cierre**, `PASS_CPU_FIXTURE`. |
| Total técnico único actual | **139**, sin sumar rondas anteriores, repeticiones ni casos manuales. |
| Lint / build | PASS sin avisos / PASS. No son resultados de CI remoto. |
| Whitespace e inventario | `git diff --check` y control staged PASS; exactamente las rutas autorizadas, incluidos archivos antes no rastreados. |
| Navegador del autor | `PASS_AUTHOR_MANUAL_BROWSER` solo para la tabla de §16.2, codificado como `PASS_AUTHOR_ATTESTED`. |
| API manual posterior a R7 | `NOT_PERFORMED_BY_AUTHOR`; su prueba CPU sí está ejecutada. |

Las comprobaciones se reiteran después de este único ajuste documental y antes del commit. Sus salidas finales están en `/tmp/issue141_commit_frontend_tests_20261026.log`, `/tmp/issue141_commit_frontend_lint_20261026.log`, `/tmp/issue141_commit_frontend_build_20261026.log` y `/tmp/issue141_commit_bridge_20261026.log`; los hashes se entregan en el inventario de cierre sin introducir un hash autorreferente en el informe.

Entorno observado: Node 22.23.4, npm 10.9.9, Vite 8.1.3, Python 3.12.3 y NumPy 2.4.4. Exclusivamente fixtures CPU fabricadas, incluyendo hooks/dibujo/API con plataforma simulada y el adaptador real sobre bundle temporal artificial. No se ejecuta la suite ML general ni se instala software, inicializa CUDA, arranca backend/MQTT/dispositivo o accede a ECG real/test.

Las rondas 94, 119 y 134 de los apartados históricos conservan sus resultados y procedencias. R7 ejecutó 133 frontend, lint y build y **no** repitió el puente: conservó seis históricos. La reejecución presente se identifica expresamente y no reescribe ese antecedente. El código de la entrega aceptada R7 permanece intacto; esta fase solo actualiza el informe.

### 16.4. Matriz de DoD aceptada en el alcance de ingeniería

Fuente de aceptación: DoD original aportada por el autor, «Consumidor operativo con pruebas de los casos declarados, metadata original preservada y entradas analíticas equivalentes por soporte/estado». No se atribuye una nueva verificación remota de su cuerpo. Cada fila delimita qué evidencia satisface esa obligación.

| Requisito | Evidencia ejecutada / procedencia | Resultado | Límite y aceptación |
|---|---|---|---|
| Componente operativo antes de descartes canvas/buffer | Normalizador/parser/ingestión, hooks y consumidor productivos con fixtures CPU. | IMPLEMENTED / TESTED, `PASS_CPU_FIXTURE`. | Aceptado en ingeniería; no se presenta como prueba del transporte físico. |
| Metadata, X, anotaciones, unidades, canal, reloj, época y origen | Núcleo, ingestión y regresiones R2/R3/R5; separación y snapshots. | TESTED CPU. | No acredita calibración ADC/mV ni ground truth propio. |
| Ventanas semiabiertas de 10 s | Núcleo y puente #125; referencia 3.600 muestras, origen cero y 201/202 separados; ADC observado sin conteo nominal inventado. | TESTED CPU. | No existe todavía integración web MIT-BIH completa; sigue en #142. |
| Lotes 1/10/32 e irregulares | Comparaciones de soporte/valores/IDs/eventos y regresión R1 en bordes. | TESTED CPU. | La igualdad de X procede de estas pruebas, no de imágenes del autor. |
| Continuidad, gaps y EOF | Núcleo/ingestión/puente; `hueco.csv`, `sana.csv`, `sin_reloj.csv` declarados. | TESTED CPU + PASS_AUTHOR_ATTESTED acotado. | No se rellenan huecos ni se confunden gaps con cola incompleta. |
| Reset, fuente/época y stale | Núcleo, hooks, R3/R4/R5; reinicio y cambio de modo manuales descritos. | TESTED CPU + evidencia manual limitada. | No certifica boot físico ni continuidad de hardware. |
| Seek y reconstrucción | Núcleo, CSV y #125 con fixtures; seek manual de §16.2. | TESTED CPU + PASS_AUTHOR_ATTESTED. | Sin prefijo acreditado se conserva indisponibilidad. |
| Velocidad, zoom, tamaño de canvas, render y retención independientes | Hooks/dibujo productivos sobre plataforma artificial; resultados manuales finales a 1x/2x. | TESTED CPU; manual solo en los casos declarados. | No se atribuye a las imágenes invariancia numérica ni medición cronometrada. |
| API, validación y contexto R6/R7 | App/hooks/estado derivado/mensaje con API fabricada. | TESTED CPU; manual API NOT_PERFORMED_BY_AUTHOR. | Este límite queda explícito en la aceptación técnica del autor; sin falsos PASS manuales. |
| Revisión y aceptación final | Decisión expresa del autor, condicionada a controles finales satisfactorios. | **ACCEPTED_BY_AUTHOR_ENGINEERING_SCOPE**. | No es cierre de GitHub, integración en develop ni aceptación de otras issues. |

El freeze de #139 permanece **FREEZE_BLOCKED** y la política común conserva **SPECIFIED_PENDING_AUTHOR_REVIEW**; esta aceptación no los autoriza ni los modifica. #140 mantiene el test reservado. #142 conserva la inferencia, perfiles/respuestas, alineación y ruta web pendientes. No hay evidencia de eficacia clínica ni compatibilidad A0/ADC con FCN entrenada sobre MLII/mV/360 Hz.

### 16.5. Deudas independientes y planificación

- **Doble scrollbar** del modal «Información técnica»: aplazada expresamente por el autor. No se corrige CSS ni se presenta como resuelta.
- **«Publicación declarada: 5 ms»** en Replay artificial: posible imprecisión cuando el valor derive del intervalo entre muestras. Pendiente de revisión de interfaz/metadata; no se diagnostica aquí como error científico ni se modifica su cálculo o etiqueta.

Son deudas no bloqueantes para la DoD de ingeniería aceptada. No se crea otra issue ni se cambia backlog por esta entrega. Se conservan **9 h humanas previstas**, horas efectivas **NO_REPORTADAS**, sin Estimate numérico inventado ni modificación retrospectiva del Sprint 10 del 20–25/10/2026.

### 16.6. Integridad y versionado local autorizado

Observaciones de preparación del 26/10, **anteriores al commit local**: rama correcta, HEAD/base `ef9762e1963c2c5634da432e8da8cd34b6d53829`, once archivos modificados y once nuevos, índice inicialmente vacío. Las 22 rutas coincidían con el inventario R7; se conserva respaldo verificado en `/tmp/issue141_commit_before_20261026/`. La única actualización de esta fase frente a ese respaldo es documental.

Inventario completo autorizado para el commit:

```text
docs/architecture/issue_141_consumidor_analitico.md
frontend/src/App.jsx
frontend/src/components/CaptureControls.jsx
frontend/src/components/StatusPanel.jsx
frontend/src/components/TechnicalPanel.jsx
frontend/src/hooks/useEcgCapture.js
frontend/src/hooks/useEcgReplay.js
frontend/src/hooks/useEcgWebSocket.js
frontend/src/lib/analyticalConsumer.js
frontend/src/lib/analyticalConsumer.test.js
frontend/src/lib/analyticalIdentity.js
frontend/src/lib/analyticalIdentity.test.js
frontend/src/lib/ecgAnalyticalPipeline.test.js
frontend/src/lib/ecgCaptureSelection.test.js
frontend/src/lib/ecgCsv.js
frontend/src/lib/ecgHooksIntegration.test.js
frontend/src/lib/ecgIngestion.js
frontend/src/lib/ecgIngestion.test.js
frontend/src/lib/ecgUiPolicy.js
frontend/src/lib/ecgUiPolicy.test.js
frontend/src/lib/runTests.js
ml/tests/test_analytical_consumer_bridge.py
```

Ledger antes/después: **66 eventos**, SHA-256 `567184660bd6aefe02699ab07ab116a2ddc301a7c3428e93a0978fd697d592ae`. Sin modificación de datos, modelos, checkpoint FCN, splits, preparación científica, configuraciones, resultados, documentación #139, contratos, política temporal, backend, firmware o FIFO. Cero reservas, fits, smokes científicos, QRS, inferencias o acceso al test. No se incluyen dist, node_modules, .env, claves, CSV temporales, imágenes o artefactos privados.

El autor autoriza un único commit local con rutas explícitas, inspección de staged y comprobación expresa del contenido final. El hash del commit contenedor se entrega con la salida de Git, sin insertarlo autorreferentemente en el mismo archivo. Publicación de rama, PR remota, merge, cierre/Done y cambios de Projects/milestone continúan sin autorización. `develop` no se modifica directamente. No se intenta autenticación remota ni se inicia #142.

### 16.7. Propuesta vigente de PR — sin publicación

La propuesta de §12 se conserva como antecedente de 94 PASS y queda sustituida, para copia y publicación futura, por esta versión de cierre. Base futura: `develop`; compare: `feat/issue-141-consumidor-analitico`.

Título: `feat(ecg): integrar consumidor analítico independiente del canvas (#141)`.

Descripción Markdown vigente:

````markdown
## Objetivo y alcance

Integra el consumidor analítico de #141 antes de los filtros y descartes del buffer/canvas. Directo y Replay CSV entregan las muestras originales al consumidor; la visualización mantiene su recorrido independiente. El puente con el adaptador MIT-BIH #125 está probado con datos artificiales; su endpoint/selector web completo corresponde a #142.

## Implementación

- Ventanas semiabiertas de 10 s: MLII/mV/360 Hz conserva 3.600 muestras y origen cero por registro; ADC conserva ticks, índices, cadencia observada y su anclaje, sin imponer 2.000 muestras ni interpolar.
- Identidad, reloj, época, origen, continuidad y procedencia separados de X y de las anotaciones. Los registros 201/202 conservan relojes separados.
- EOF incompleto, gaps, resets, fuentes, seek y reconstrucción verificable; exclusión de entregas obsoletas y retención analítica independiente del visor.
- Regresiones R1–R7: fronteras invariantes por lote, origen de referencia, anclajes/reconexiones, selección API vigente, prefijo acreditado, éxito solo tras validación y contexto visual coherente.

## Verificación local final — 26/10/2026

```bash
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_analytical_consumer_bridge.py' -v
git diff --check
```

133 pruebas frontend PASS y 6 pruebas del puente PASS, efectivamente reejecutadas para este cierre; total único 139, sin fallos ni omisiones. Lint sin avisos y build PASS. Fixtures exclusivamente artificiales CPU; hooks/dibujo y API utilizan plataforma simulada. Los resultados locales no acreditan CI remoto ni una campaña E2E completa.

El informe conserva como antecedentes los 94/119/134 PASS y la ronda R7 de 133 frontend + 6 históricos del puente, que no se repitió entonces. No se suman rondas o repeticiones. Las pruebas externas de Chromium mantienen su procedencia independiente.

## Revisión manual y aceptación del autor

`MANUAL_BROWSER_REVIEW: PASS_AUTHOR_ATTESTED`, limitada a los casos comunicados por el autor en Chrome local: sana.csv con 4.010 muestras, dos ventanas completas y cola de diez muestras; sin_reloj.csv con cero ventanas analíticas; hueco.csv con gap y cola EOF diferenciados; resultados finales a 1x/2x, pausa, seek atrás, reinicio y Replay → Directo → Replay. No se midió con cronómetro la velocidad ni se acredita invariancia numérica de X mediante imágenes.

`MANUAL_API_MOCK_REVIEW: NOT_PERFORMED_BY_AUTHOR` para una batería completa R6/R7 posterior al último cambio. Su evidencia es CPU/plataforma fabricada y la evidencia externa previa identificada en el informe.

El autor acepta la DoD como `ACCEPTED_BY_AUTHOR_ENGINEERING_SCOPE`. Esta aceptación no es cierre administrativo ni integración en develop. Evidencias y matriz detalladas en `docs/architecture/issue_141_consumidor_analitico.md`, §16.

## Límites y deudas conocidas

- Sin predictor N/AFIB ni compatibilidad ADC → FCN MLII/mV/360 Hz demostrada; inferencia, perfiles, alineamiento y respuestas integradas corresponden a #142. Sin eficacia clínica ni integración MIT-BIH web completa.
- #139 mantiene su freeze bloqueado y la política temporal `SPECIFIED_PENDING_AUTHOR_REVIEW`. #141 no aprueba ninguno. El test reservado #140 permanece excluido.
- Doble scrollbar de «Información técnica» aplazada por el autor. Posible imprecisión de «Publicación declarada: 5 ms» cuando proceda de un intervalo derivado de muestras: pendiente de revisión de interfaz/metadata, sin corrección en esta entrega.
- Replay conserva el CSV completo para reconstruir; memoria total proporcional al archivo, con retención analítica y visual acotadas por separado.

## Integridad y estado administrativo

Ledger intacto: 66 eventos, SHA-256 `567184660bd6aefe02699ab07ab116a2ddc301a7c3428e93a0978fd697d592ae`. Sin nuevas reservas, entrenamientos, inferencias científicas, QRS, CUDA o acceso al test. Sin cambios en datos, modelos, checkpoints, splits, preparación científica, documentación #139, firmware o FIFO. Sin artefactos privados, dist, node_modules o credenciales incluidos.

Se conservan 9 h humanas previstas y horas reales `NO_REPORTADAS`, sin Estimate inventado ni cambio retrospectivo de calendario. #141 debe permanecer Open/In progress hasta la revisión e integración autorizadas. No se solicita cierre automático.

Refs #141
````
