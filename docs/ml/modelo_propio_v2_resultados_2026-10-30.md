# Modelo propio N/AFIB v2: mejora de sensibilidad con pesos congelados

30/10/2026. Campaña `own-nafib-20261030-v2`, rama
`feat/modelo-propio-nafib-dos-fuentes`, base v1 conservada en
`d4c980451196aa7bc729458867520bd7857bd227`. Autorización: prompt 02 del autor.
Este informe separa el resultado de desarrollo de la comprobación informática.

## Resultado científico delimitado

El representante C1, seed 42, época 6 alcanza las tres metas exploratorias con
**los mismos pesos y la misma preparación de v1**. Se cambia únicamente su regla
de decisión. Se estudiaron 1.156 cortes representados, cubriendo todas las
particiones posibles, mediante el procedimiento fijado antes del barrido.

Regla: convertir ambos logits a float64; AFIB si `logit_AFIB - logit_N > delta`,
empate N. Corte seleccionado: **`-2.372333511710167`**, sin redondeo de pantalla.
El artefacto incluye también su representación hexadecimal exacta. Delta cero
reproduce las clases originales. La política se decide en Python; el cliente
muestra el resultado y comprueba su identidad.

| Medida, 1.154 ventanas completas | v1, delta 0 | v2, corte seleccionado |
|---|---:|---:|
| N correctamente clasificados (TN) | 1.016 | 979 |
| Falsos positivos AFIB (FP) | 3 | 40 |
| AFIB omitidas (FN) | 65 | 13 |
| AFIB detectadas (TP) | 70 | 122 |
| No disponibles | 0 | 0 |
| Cobertura | 100 % | 100 % |
| Sensibilidad AFIB | 51,8519 % | 90,3704 % |
| Especificidad operativa TN/N_total | 99,7056 % | 96,0746 % |
| Precisión/VPP AFIB | 95,8904 % | 75,3086 % |
| F1 N | 0,967619 | 0,973645 |
| F1 AFIB | 0,673077 | 0,821549 |
| Macro-F1 | 0,820348 | 0,897597 |

Se recuperan 52 ventanas AFIB a cambio de 37 falsos positivos adicionales.
Macro-F1 >=0,80, sensibilidad >=0,80 y TN/N_total >=0,95 se cumplen conjuntamente
para el representante; también supera el macro-F1 deseable de 0,85. Son metas
de ingeniería del encargo, no criterios clínicos ni exigencias atribuidas al tutor.
AP del representante: 0,891399, calculada como suma de precisión ponderada por
incrementos de recall, no área trapezoidal. El corte no modifica la ordenación
ni mejora AP.

**No se entrenó v2: 0 de los 6 fits máximos.** El gate de entrenamiento condicional
no se abre porque el representante ya satisface las metas. R1 y R2 no se ejecutan;
no son resultados negativos de entrenamiento. La concentración observada de train
se documenta en la auditoría de fuentes, sin convertirla en una obligación de fit.

## Sujetos y estabilidad: resultado adverso conservado

La población permanece intacta: train 4.165 ventanas/282 AFIB; validation
1.154/135. MLII por nombre, mV, 360 Hz, 10 s, stride 10 s, pureza 100 %, mismos
sujetos, exclusiones y preparación. 201/202 comparten grupo, nunca reloj o señal.
La entrada neuronal es únicamente el tensor; etiquetas y sujetos son referencias
externas de evaluación, no características de clasificación.

| Sujeto de validation | N total | TN | FP | AFIB total | TP | FN |
|---|---:|---:|---:|---:|---:|---:|
| 108 | 179 | 165 | 14 | 0 | 0 | 0 |
| 116 | 179 | 179 | 0 | 0 | 0 | 0 |
| 118 | 179 | 178 | 1 | 0 | 0 | 0 |
| 203 | 0 | 0 | 0 | 126 | 114 | 12 |
| 209 | 161 | 160 | 1 | 0 | 0 | 0 |
| 212 | 179 | 179 | 0 | 0 | 0 | 0 |
| 217 | 0 | 0 | 0 | 9 | 8 | 1 |
| 233 | 142 | 118 | 24 | 0 | 0 | 0 |

El representante v1 detectaba 68/126 AFIB en 203 y 2/9 en 217. El **control
separado histórico de 217 con 0/9** sigue conservado y no se confunde con ese
representante. No se ajusta un corte por paciente, fuente ni semilla.

| Semilla C1 | Macro-F1 delta 0 | Macro-F1 corte común | TP | FN | FP | Sensibilidad | TN/N_total | Tres metas |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| 42, representante | 0,820348 | 0,897597 | 122 | 13 | 40 | 0,903704 | 0,960746 | Sí |
| 43 | 0,926315 | 0,802196 | 132 | 3 | 126 | 0,977778 | 0,876349 | No: especificidad |
| 44 | 0,891912 | 0,877698 | 123 | 12 | 54 | 0,911111 | 0,947007 | No: especificidad |

Sensibilidad por sujeto AFIB, expresada como TP/soporte:

| Semilla | 203 v1 → corte común | 217 v1 → corte común |
|---|---|---|
| 42 | 68/126 → 114/126 | 2/9 → 8/9 |
| 43 | 105/126 → 123/126 | 8/9 → 9/9 |
| 44 | 95/126 → 116/126 | 3/9 → 7/9 |

Media macro-F1: **0,879525 → 0,859164**; desviación muestral: 0,054058 → 0,050328.
Rango macro-F1: 0,820348–0,926315 en v1 y 0,802196–0,897597 con el corte común.
La mejora del representante no demuestra una mejora general entre semillas.
El margen de distintos checkpoints no queda calibrado por compartir arquitectura.
No se sustituye seed 42 por la mejor semilla ni se construye un ensemble.

Validation ya seleccionó épocas, arquitectura y decisiones anteriores; el corte
v2 añade ajuste sobre esos mismos datos. Sus 135 AFIB proceden de solo dos sujetos
y están correlacionadas. No son 135 pacientes ni una evaluación independiente,
externa o clínica. No se ha abierto test para confirmar la mejora. Se conserva
la [incidencia histórica de metadatos](modelo_propio_v2_fuentes_2026-10-30.md#incidencia-histórica-de-metadatos-del-test);
no se afirma ausencia absoluta de exposición histórica.

## Reproducción CPU y comparación GPU

Se reconstruyeron las matrices desde las predicciones reales persistidas de las
tres semillas. Todas las filas, etiquetas, orden, checkpoints y logits/scores
seleccionados coinciden con sus artefactos de procedencia. Se prepararon de nuevo
las 1.154 ventanas originales: **1.154/1.154 hashes de tensor idénticos** a los
usados en entrenamiento. Se ejecutaron 3.462 forwards CPU, FP32, batch 1, cuatro
hilos, sin modificar ningún estado del modelo.

Para seed 42 se ejecutó el worker v1 exacto en una raíz aislada con código y
artefactos byte a byte; su diario de auditoría no escribe en la campaña original.
Para 43/44 se utilizó el mismo modelo/preparación congelados y sus checkpoints
originales, manteniendo seed 42 como representante. **Cero discrepancias de clase
y cero fallos allclose** en las 3.462 comparaciones CPU/GPU completas,
`atol=rtol=1e-5`. No se infiere equivalencia total a partir de una sola ventana.

| Semilla | Máxima diferencia absoluta de logits | Máxima diferencia absoluta de scores |
|---|---:|---:|
| 42 | 3,814697265625e-6 | 4,76837158203125e-7 |
| 43 | 3,814697265625e-6 | 7,152557373046875e-7 |
| 44 | 3,337860107421875e-6 | 5,960464477539062e-7 |

Los informes individuales contienen logits, scores, tensor, sujeto, soporte y
referencia fuera del payload. Permanecen en `private/modelo-propio-v2-20261030/`.
No se publican amplitudes, predicciones individuales ni pesos.

## Cambios de ingeniería y su evidencia

- `own_decision_v2.py`: política canónica, SHA, margen binario64, empate, metas,
  abstenciones y selección determinista; artefacto separado del checkpoint.
- `own_preparation_v2.py`: comprueba hash y concordancia policy/timebase, época,
  origen, duración y decisión. Envuelve la preparación científica v1 intacta.
- `own_worker_v2.py`: autoridad propia, origen del checkpoint, preparación y
  política vinculados; mismo cálculo para ambas fuentes, STOP antes/después de
  carga y cálculo, salida no disponible explícita.
- `own_budget_v2.py`: reserva persistente antes de ejecutar, escritura atómica,
  fsync, exclusión mutua, fallos consumidos, intento RUNNING tras caída bloqueante,
  lista exacta de fits y máximo seis. No inicializa ni reinicia C142/v1.
- Backend compartido: reproducidos FAILED/null/malformed y STOP tras ACK;
  ahora validan estado COMPLETED, identidad, forma, finitud y decisión antes de
  publicar una predicción disponible. Los fallos previos están guardados.
- Cliente: política/preparación/revisión forman parte de petición, respuesta,
  caché e historial. Un cambio invalida respuestas antiguas. La UI no recalcula
  un umbral científico.
- Seek: alcance con inicio no cero usa `start + p*(end-start)`; transporte,
  tiempo visible y progreso conservan el reloj original. El caso se reproduce
  con alcance artificial admitido, sin atribuirlo a una captura histórica.

Los tests ejercitan el consumidor incremental y hooks reales: lotes
1/10/32/grandes, pausa, reconstrucción, gap, reset, cambio de fuente y respuestas
tardías. No se sustituye esa prueba por concatenar arrays. RAW, firmware, filtro
visual, FC y eventos originales se mantienen; v2 no valida clínicamente R/R-R.

## Verificación final de integración

**Validation por HTTP: 1.154/1.154 parejas exactas**, sin abstenciones,
discrepancias, reintentos ni cambio del denominador. El router productivo, el
worker entrenado y el validador real del cliente comprobaron logits, scores,
clase, tensor, política, preparación y soporte. Tolerancias offline/HTTP:
`atol=rtol=0`. La comparación CPU/GPU anterior tiene sus tolerancias propias.

**ADC archivado: 5/5 parejas Python/HTTP exactas**, correspondientes a cuatro
soportes distintos de las capturas 017/019 y un recorrido `live` reconstruido
desde una captura original existente. Este último no fue una adquisición humana
nueva ni una conexión MQTT actual. Sus índices, tiempos y amplitudes se
contrastaron con las proyecciones originales. Se ejecutaron cinco forwards
offline y cinco HTTP. Sus salidas experimentales se conservan, sin etiquetas
inventadas ni métricas clínicas del dispositivo.

**Chrome real automatizado: cuatro forwards**, dos intervalos del registro 203
`[0,10)`/`[10,20)` s y dos soportes ADC archivados. La carga explícita no ejecutó
ningún forward. Se comprobó pausa, historial con tiempo original, seek pausado,
cambio de fuente, reinicio, filtro OFF/ON sin alterar predicciones y descarte de
la cuarta respuesta real retenida artificialmente hasta cambiar a Directo.
El contenido de esa respuesta no se modificó. La biblioteca mostró 36 registros
de desarrollo; no se abrió test. Los diálogos inspeccionados tuvieron como máximo
una región de scroll vertical; no hubo errores JavaScript ni desbordamiento
horizontal a 1649 × 1000. No se atribuye a este ensayo zoom nativo al 200 % ni
una aprobación visual nueva del autor.

Tres resultados de Chrome coinciden exactamente con las evidencias
offline/HTTP anteriores. El cuarto, 203 `[0,10)`, tiene referencia de transición:
la UI mantiene esa referencia separada de la salida AFIB del modelo. No pertenece
a la evaluación de ventanas puras y no se añade a sus métricas; tampoco se declara
una comparación offline v2 independiente para ese intervalo. Las dos peticiones
ADC del navegador conservaron exactamente `X`, tiempos e índices de la proyección.

La inspección de las capturas detectó un saldo visual sin refrescar, aunque el
presupuesto real sí se respetaba. Se corrigió después del ensayo: cada respuesta
v2 válida actualiza las capacidades y la UI identifica el «Último saldo confirmado».
También se cubre el estado BUSY observado durante una operación. **Esta última
corrección se verifica con fixtures de cliente/hooks y build; no se repitió Chrome
ni se consumieron forwards para actualizar sus capturas históricas.**

### Tiempos y límites de la medición

Soporte original: 10 s por ventana. En la reproducción Chrome a **2×**, reloj
monotónico común `performance.now` de la página:

| Tramo observado | Tiempo |
|---|---:|
| Clic de reproducción MIT-BIH → primera petición cerrada | 5.466,3 ms |
| Primera petición → respuesta JSON recibida | 746,9 ms |
| Primera respuesta → texto del resultado observado en DOM | 37,6 ms |
| Clic inicial → segundo resultado MIT-BIH observado | 11.599,9 ms |
| Clic de reproducción ADC → primera petición cerrada | 5.055,0 ms |
| Primera petición ADC → respuesta JSON recibida | 711,3 ms |
| Primera respuesta ADC → texto del resultado observado | 36,9 ms |
| Clic inicial ADC → primer resultado observado | 5.803,2 ms |

El instante DOM se observó con `MutationObserver`; no certifica el instante de
iluminación del píxel. La espera incluye programación del Replay, obtención de
páginas y cierre causal. El cuarto resultado se retuvo para el caso adverso y no
tiene tiempo de presentación aceptada. El proceso completo del navegador duró
33,638 s incluyendo arranque y controles; no se suman 10 s a ningún benchmark.

| Ejecución | Preparación p50 / p95 | Modelo residente + softmax p50 / p95 | Petición HTTP → JSON p50 / p95 |
|---|---:|---:|---:|
| Validation, 1.154 ventanas | 1,721 / 1,926 ms | 7,515 / 8,570 ms | 463,982 / 565,468 ms |
| ADC archivado, cinco casos | 1,693 / 12,436 ms | 7,911 / 32,562 ms | 641,696 / 679,567 ms |

Preparación/modelo usan `perf_counter` dentro del mismo worker; HTTP usa un reloj
monotónico del cliente. Son duraciones delimitadas, no timestamps sincronizados
entre procesos. El HTTP incluye serialización, transporte, comprobaciones de
integridad y presupuesto durable, no solo la red neuronal. La pasada HTTP completa
duró 531,410 s. Cinco casos ADC no caracterizan una distribución poblacional.
No existe aquí una medida física ADC→pantalla ni garantía de tiempo real clínico.

### Pruebas y recursos

Las regresiones artificiales usan fixtures CPU, sin usar pesos entrenados para
simular un PASS de las comprobaciones reales anteriores.

| Batería ejecutada | Resultado y alcance |
|---|---|
| Frontend completo | 376 PASS, cero fallos/omisiones; antes del último refresco de saldo |
| Backend completo final | 295 PASS, cero fallos/omisiones |
| Python `test_own_*.py`, v1 y v2 | 102 PASS |
| Puentes #125 / #142 / #141 | 49 PASS |
| Regresiones posteriores de cliente, presentación y hooks | 61 PASS, cero fallos/omisiones; incluye el refresco final, se solapa con la batería completa y no se suma como 61 casos nuevos |
| Lint y build finales | PASS, `lint-delivery.log` / `build-delivery.log` y respectivos `*-resources.json` |

Los resultados intermedios se conservan: tres fallos iniciales de integración y
otro caso FAILED reproducido antes de corregirlos. Un arranque de tests backend
con la carpeta como argumento falló sin ejecutar la batería; la invocación con
`backend/test/*.test.js` dio los 295 PASS. La preparación ADC inicial rechazó un
esquema de proyección antes de cargar/reservar; se corrigió el arnés, no los datos
ni el contrato, y se conservó ese registro. No hubo forwards fallidos ni reintentos
de operaciones consumidas.

Ejecuciones pesadas secuenciales con cgroups, swap prohibido y reserva previa
de 768 MiB. Límite agregado de 512 MiB en regresiones/lint/build y 1.280 MiB en
las verificaciones HTTP/Chrome. La pasada HTTP alcanzó 836 MiB; Chrome y backend
tocaron sus límites y hubo reclamación de memoria, pero **cero OOM y cero procesos
matados por OOM**. Los límites y presión observada se conservan, sin confundir un
límite del heap de Node con el límite global.

### Presupuesto al terminar

| Etapa | Consumido | Límite |
|---|---:|---:|
| Baseline CPU, tres semillas | 3.462 | 3.462 |
| Reconstrucción GPU condicional | 0 | 1.154 |
| Candidata offline adicional | 0 | 1.154 |
| Validation por servicio | 1.154 | 1.154 |
| ADC archivado offline/HTTP | 10 | 12 |
| Chrome | 4 | 8 |
| Total | **4.630** | **6.944** |

Las 4.630 reservas están COMPLETED. **Fits: 0/6**, sin abrir una campaña de
entrenamiento que no cumple el gate condicional. Los cupos condicionales no se
redistribuyen; no constituyen permiso para inferencia ilimitada. C142 y v1 no se
reinician ni reciben operaciones de v2.

La aplicación normal utiliza la etapa `validation_service`, **ya agotada**.
Por eso v2 se integra y se verifica aquí, pero al terminar queda bloqueada para
nuevos forwards normales, con el motivo y saldo visibles; no se elimina la guarda
para dejar una demostración abierta. Los saldos específicos del arnés ADC/Chrome
no se habilitan como un atajo en la aplicación habitual. Una campaña posterior
requiere identidad, alcance y presupuesto propios.
La consulta final de capacidades, sin lanzar worker ni forward, confirmó
`OWN_V2_BUDGET_EXHAUSTED`, `loaded=false`, `available=false`, `load_allowed=false`
y saldo cero de esa etapa. No se comunica una habilitación permanente inexistente.

## Artefactos, identidades y reproducción

- Protocolo: [procedimiento prospectivo](modelo_propio_v2_protocolo_2026-10-30.md)
  y `ml/configs/rhythm_v1/own_nafib_20261030_v2.json`.
- Fuentes/licencias: [auditoría de fuentes](modelo_propio_v2_fuentes_2026-10-30.md).
- Preregistro privado SHA256:
  `d024190b9c935f58af1c3604f7be5237c260384e49be998924ca01ff28880a5e`.
- Checkpoint original, sin copiar como un entrenamiento nuevo:
  `a5e55fad1c6b50434151ea4959238b41848073fac2238652b148ca263f3eb182`.
- Preparación original:
  `058efc1de53b4a617f12548f9dd80be4f2aab70a7047f121834e3bb00d5d9138`.
- Política v2, hash lógico:
  `ca589d5797085a1a57b417a000f3a9da4a176e67f93975d3fac723d5cf726616`.
- Manifiesto v2 `ml/models/rhythm_v1/own_nafib_20261030_v2/selected.json`:
  `fb30bcdcdf48773e2551ac2762c042ed472c74a931d7cd6671f2d7f92460eb62`.
- Revisión de servicio: `own-nafib-service/2.0.0`.
- Evidencias privadas: `baseline-cpu-seed{42,43,44}.json`, filas JSONL durables,
  `decision-analysis/` con barrido completo CSV/JSON, AP/PR, distribuciones,
  resúmenes por sujeto/semilla, figuras PNG/SVG e inventario SHA; presupuesto en
  `evaluation-budget/state.json`. No se reemplazan los resultados de v1.

Los comandos consumidos figuran literalmente en `*-resources.json`. Para la
reevaluación v1 se utilizó `PYTHONPATH=ml/src` y el intérprete `.venv-ritmos`, con
un adaptador de arranque de namespace:

```sh
PYTHONPATH=ml/src .venv-ritmos/bin/python -B -c 'import rhythm,runpy; rhythm.__path__=list(rhythm.__path__); runpy.run_module("rhythm.own_evaluation_v2",run_name="__main__")' baseline --seed 42
```

Este comando ilustra lo ejecutado, **no autoriza repetir intentos consumidos**.
El primer arranque falló antes de cargar pesos/reservar porque `_NamespacePath`
no tiene `insert`; se corrigió solo la invocación, sin cambiar el código sellado.
El presupuesto seguía en cero. Se conserva el fallo. El barrido/exports son
exclusivos: un destino existente impide sobrescribirlos o reseleccionar.

Se registró también una edición concurrente del orquestador de análisis después
de su ejecución: se restauró exactamente el SHA ejecutado `413677c6…`, se conservó
la variante propuesta sin ejecutar y se verificaron sus guardas adicionales en
una auditoría independiente. No se cambió la política, el preregistro o el resultado
ni se repitió el barrido. Véanse los incidentes privados con hashes completos.

Para volver a v1 basta seleccionar **Modelo propio N/AFIB v1** y cargarlo
explícitamente: su worker, preparación, exportación y pesos originales conservan
sus rutas y hashes. Las reparaciones compartidas de transporte no alteran su
argmax. La copia aislada `frozen-v1/` permite repetir su código exacto en otra
campaña autorizada, sin escribir en sus diarios históricos. No sustituir archivos
v1, borrar el ledger ni renombrar v2 para simular esa reversión.

## Límites que permanecen

El resultado permite una integración experimental local del representante.
No acredita eficacia clínica ni sensibilidad/precisión del ecg-device: sus capturas
no disponen de referencia clínica independiente. ADC_count no se convierte en mV
ni se declara MLII; la rejilla derivada a 360 Hz no es la frecuencia física del ADC.
N es la clase del problema binario y no excluye cualquier enfermedad. Los scores
no son probabilidades clínicas calibradas de padecer AFIB.
No se han recogido ECG humanos nuevos ni modificado firmware. Se preservan C142
(8/8 consumidos y resultado adverso), experimentos, checkpoint, normalizador,
splits y ledger históricos. D02 sigue `PENDING_ACADEMIC_SCOPE_RESOLUTION`, #139
`FREEZE_BLOCKED` y #122 `NOT_PERFORMED/BLOCKED`.

Faltaría evaluación prospectiva independiente por sujetos y dominio, referencias
clínicas válidas y un protocolo distinto para sostener afirmaciones clínicas.
No se abre el test reservado ni se reentrena para completar esa carencia aquí.
No se ha realizado commit final, staging, push, PR, merge ni operación remota.

## Inventario de cambios y estado de entrega

34 archivos de código, pruebas, configuración y documentación: 16 modificados
y 18 nuevos. Las señales, pesos, políticas exportadas, autorizaciones, diarios,
figuras/capturas privadas y resultados por ventana quedan fuera de Git. No se
eliminan sus copias locales. La evidencia privada final incorpora el inventario
con SHA-256 y el diff, sin convertirlo en un commit.

| Grupo | Archivos relativos al repositorio |
|---|---|
| Transporte/validación backend | `backend/src/research/ownModelExecutor.js`, `ownInferenceValidation.js`, `ownModelV2Executor.js`, `researchRouter.js`, `researchService.js` |
| Regresión backend | `backend/test/ownInference.test.js` |
| Conexión de la aplicación | `frontend/src/App.jsx`; `frontend/src/components/DataSourceControls.jsx`, `InferencePanel.jsx`; `frontend/src/hooks/useInferenceService.js`, `useMitbihLibrary.js` |
| Cliente y proyección frontend | `frontend/src/lib/inferenceClient.js`, `inferencePresentation.js`, `mitbihLibrary.js` |
| Regresiones frontend | `frontend/src/lib/ecgHooksIntegration.test.js`, `inferencePresentation.test.js`, `mitbihLibrary.test.js`, `ownInference.test.js` |
| Configuración v2 | `ml/configs/rhythm_v1/own_nafib_20261030_v2.json` |
| Implementación Python v2 | `ml/src/rhythm/own_analysis_v2.py`, `own_budget_v2.py`, `own_decision_v2.py`, `own_evaluation_v2.py`, `own_export_v2.py`, `own_preparation_v2.py`, `own_worker_v2.py` |
| Regresiones Python v2 | `ml/tests/test_own_analysis_v2.py`, `test_own_budget_v2.py`, `test_own_decision_v2.py`, `test_own_export_v2.py`, `test_own_worker_v2.py` |
| Documentación | Este informe; `docs/ml/modelo_propio_v2_protocolo_2026-10-30.md` y `modelo_propio_v2_fuentes_2026-10-30.md` |

La interfaz conserva su diseño. Añade la selección explícita de v2, su identidad
y los motivos/saldo de bloqueo; corrige la posición del seek en alcances con
origen no cero. No modifica el trazado, filtro, estimador de FC ni eventos.

Desde la raíz del proyecto, los comandos habituales siguen siendo:

```sh
# Terminal del backend (reiniciarlo permite cargar las rutas revisadas)
npm --prefix backend start
```

```sh
# Otra terminal
npm --prefix frontend run dev
```

Estos comandos no reabren el presupuesto. En Configurar análisis, v1 y v2
conservan identidades distintas; el estado actual de v2 informa cupo agotado.
Las evidencias de su ejecución real están en la carpeta privada de esta campaña,
especialmente `validation-http/`, `archived-http/`,
`browser-real-1793371085741073838/` y `final-observation.json`. Las curvas están en
`decision-analysis/threshold-metrics.png`, `precision-recall.png`,
`precision-recall.svg` y `margin-distributions-by-record.png`.
No se indica al autor que repita forwards, borre un ledger o fuerce la etapa de
un arnés para revisar la entrega.

| Requisito del encargo | Estado final |
|---|---|
| Conservar/reproducir v1, CPU/GPU completo | Cumplido; 157 artefactos históricos verificados sin diferencias |
| Mejorar sensibilidad con FP controlados, población intacta | Cumplido en el representante de desarrollo; 122 TP, 13 FN, 40 FP |
| Examinar sujetos y estabilidad sin elegir otra semilla | Cumplido; deterioro de especificidad en 43/44 conservado |
| Entrenamiento condicionado | No procede: el corte cumple las metas; 0/6 fits |
| Integración real en ambas fuentes | Cumplida en los casos delimitados; HTTP completo, ADC archivado y Chrome |
| Integridad, STOP, identidad, reloj, seek, presupuestos | Regresiones artificiales y controles reales ejecutados; sin reinicio histórico |
| RAW, filtro, FC, eventos | Conservados; regresiones de ingeniería, sin acreditar exactitud clínica |
| Nuevos test/Andreotti/adquisiciones humanas/firmware | Excluidos de esta intervención |
| Funcionamiento continuo posterior sin límite | No forma parte de la comprobación acotada; servicio normal v2 agotado y bloqueado |
| Aceptación visual manual del autor y uso clínico | No se inventa una aceptación nueva; eficacia clínica y del dispositivo no evaluadas |
| Commit/publicación | No realizados, conforme al encargo |

Dictamen: **mejora experimental del punto de decisión e integración verificadas**,
con estabilidad entre semillas insuficiente para generalizarla. La aceptación de
estos cambios por el autor sigue pendiente; no hace falta abrir test ni iniciar
otro entrenamiento para revisar esta entrega.
