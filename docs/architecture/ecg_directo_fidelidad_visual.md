> **Continuidad documental — 29/10/2026.** La entrega acumulada de 20 archivos de §13.8 ya está en el commit local `6a00a9f7b229766ca30100e9a3176809d15b368e`, rama `fix/ecg-directo-trazado-y-ruido`, cuyo padre es el merge de #143 `1b766aa01758b7a3685e2f912016f37d31e6d076`. El árbol estaba limpio antes de esta actualización documental. Se corrige así el estado histórico «sin commit», sin reescribir el inventario ni las evidencias del 28/10. `develop` y `origin/develop` almacenado localmente aún señalan ese padre: la corrección posterior no está integrada en ellos. No se consultaron publicación, CI o mergeabilidad remotos. Las imágenes aportadas por el autor el 29/10 muestran eventos/corchetes y cifras aritméticamente compatibles; no acreditan identificación de R, exactitud fisiológica ni una batería manual completa. **Dictamen técnico conservado: PARTIAL; candidato NOT_PROMOTED.** Véase [estado de plataforma y pendientes](estado_plataforma_ecg_2026-10-29.md). Esta revisión es documental, sin nuevas pruebas, adquisición humana o inferencias.

> **Estado actual — continuación verificada, 28/10/2026 (§13).** Eventos, intervalos y soporte de FC trazables y comprobados en la aplicación. Detección **PARTIAL**, R anatómica y exactitud fisiológica **NO ACREDITADAS**. Candidato causal privado **NOT_PROMOTED** por el adverso de doble conteo y baja disponibilidad. No se alteró RAW ni se realizaron ensayos humanos nuevos.
>
> **Procedencia del historial:** §13 prevalece para esta continuación. Todo el texto anterior, incluidas sus cabeceras de estado y §12, se conserva íntegro a continuación como evidencia de intervenciones previas; sus resultados no se atribuyen automáticamente a esta ejecución.

> **Estado actual del reinicio controlado — 28/10/2026 (§12).** Integración software corregida y comprobada con entradas aisladas; exactitud QRS/R-R/FC real **PARTIAL / NO ACREDITADA**. El candidato nuevo **NO SE PROMOCIONA**: mantiene doble conteo y disponibilidad nula en las tres capturas. El estimador histórico ya estaba activo al comenzar; se conserva con límites explícitos, sin fallback silencioso. No se ha realizado adquisición humana nueva, flasheo, inferencia científica ni operación Git remota.
>
> **Lectura del historial:** el cuerpo siguiente hasta §11 se recupera literalmente del respaldo identificado en §12. Sus expresiones «ahora», «estado vigente», recuentos de pruebas, archivos y órdenes de arranque corresponden a aquellas intervenciones, no al estado actual. §12 prevalece. No se repiten sus órdenes ni se atribuyen sus resultados a esta ejecución.

# ECG Directo: fidelidad del trazado y diagnóstico acotado

Fecha: 28/10/2026. Base local: `1b766aa01758b7a3685e2f912016f37d31e6d076`, merge de PR #154 (#143). Rama de trabajo: `fix/ecg-directo-trazado-y-ruido`. La base y la referencia local `origin/develop` coinciden. La consulta remota de lectura falló por autenticación; no se atribuye una verificación remota nueva. Árbol e índice limpios al inicio.

**Estado vigente (§11): ingeniería local verificada —375 pruebas frontend, 13 backend, lint/build y 11 casos en Chromium—; resultado global PARTIAL.** Se conserva RAW y se corrigen causalidad, polaridad, procedencia y ausencia del estimador técnico. Sobre las tres capturas propias completas, la nueva FC no está disponible en ninguno de los puntos de consulta predefinidos: no se acredita mejora predictiva ni una FC útil sobre esa señal. Adquisición observada ahora: **190,335 muestras/s** durante 12 s; objetivo de 200 no alcanzado en los tramos medidos y conversiones ADC independientes NOT_VERIFIED. Sin aceptación final del autor, nueva evaluación clínica o publicación Git. Las secciones 1–9 conservan la primera intervención visual, §10 la ampliación de firmware y §11 el encargo posterior sobre eventos/R-R/FC. Sus estados, restricciones y propuestas corresponden a cada fase.

**Dictamen de la primera fase: corrección de ingeniería verificada; cierre global PARTIAL por revisión visual del autor y causa física pendiente. ORIGEN DE RUIDO NO RESUELTO EN ADQUISICIÓN.** La variación visible existe en los mensajes MQTT originales. No se ha demostrado que #143 introduzca ese ruido, ni que las dos capturas suministradas correspondan al instante exacto de la imagen. Tampoco hay una pareja física anterior/posterior comparable que permita afirmar una regresión de adquisición.

## 1. Alcance y procedencia

Se leyeron exclusivamente las dos capturas MQTT y el diario de recepción expresamente aportados para este encargo. Se denominan A y B para no publicar identificadores personales. Se conservan originales, hashes, mapa de procedencia y comparaciones en `private/ecg-directo-20261028/`, excluido de Git. No se recogen nuevas señales ni se abre MIT-BIH/test o pesos entrenados.

El único cambio productivo es [EcgMonitor.jsx](../../frontend/src/components/EcgMonitor.jsx). No cambia firmware, MQTT/HTTP/WS, ingestión, reloj original, filtro, FC/R-R, ventanas analíticas, X, biblioteca, inferencia, normalización o presupuesto. No hay nuevas funcionalidades ni modificaciones de diseño de la interfaz.

## 2. Recorrido auditado

1. `firmware/ecg-device/src/main.cpp`: `acquireIfDue()` toma `sample_index`/`time_ms` en adquisición y llama a `analogRead(A0)`. Serie de depuración, Serial Plotter y pantalla continua están desactivados. `schedule_recurrent_function_us` y llamadas cooperativas en `loop()` no garantizan conversión física independiente cada 5 ms.
2. `firmware/ecg-device/lib/EcgCore/src/EcgCore.h`: objetivo 200 Hz, FIFO 512, lotes de hasta 32, publicación nominal cada 100 ms. El índice avanza en lecturas reales, incluso rechazadas por FIFO llena. No hay catch-up de lecturas ficticias. `publishBatchWithObserver()` retira el lote solo tras aceptación local; QoS 0 no acredita ACK del receptor.
3. TX TLS de 4096 bytes y CPU declarada a 160 MHz: son configuración, no evidencia suficiente de 200 Hz efectivos. El `Schedule.h` del core local ejecuta recurrentes en `yield()`/`loop()` y prohíbe operaciones largas o cesiones dentro del callback. No se certifica que ese binario sea exactamente el flasheado.
4. `backend/src/mqtt/mqttClient.js` → `normalizeEcgMessage` → `broadcastJson`: conserva el payload numérico, añade tipo/contexto y tiempo de recepción. La prueba sobre ambas capturas verifica igualdad exacta de valor, índice y tiempo a través del normalizador y `createEcgIngestion`.
5. `useEcgWebSocket` → `ecgIngestion`: bifurcación analítica y observación antes de retención visual. El filtro recibe originales; FC consulta su buffer RAW independiente. React agrupa actualizaciones visuales sin convertir una entrega en una nueva muestra.
6. `signalObservation` conserva estado entre lotes, reinicia ante identidad/reloj distintos, hueco A0 >15 ms, índice no consecutivo, tiempo no creciente o valor inválido. El derivado entrega NaN durante 25 ms de calentamiento. La retención está acotada.
7. `EcgMonitor`: cursor visual con retraso objetivo de 150 ms, coordenadas del reloj de muestra, Canvas escalado por DPR, ruptura de tramos y autoscale por extremos. El retraso local no es latencia extremo a extremo. OFF dibuja RAW; ON dibuja el buffer derivado. Los marcadores RAW permanecen ocultos en ON.

## 3. Hallazgos causales

| Hipótesis | Prueba y evidencia | Hallazgo | Decisión |
|---|---|---|---|
| #143 cambió el suavizado o creó el ruido | Diff `4ae7442..1b766aa` y mismo input | #143 incorporó filtro independiente y ajustó geometría vertical; grosor 2,15 px, halo 7 y autoscale ya existían. Falta comparación física anterior equivalente. | No afirmar regresión física ni atribuirla al merge. |
| Pérdidas o irregularidad originales | `capture-metrics.json`, timestamps e índices de MQTT | A: huecos y pérdidas; B: tiempo irregular sin índices ausentes en el tramo observado. | Mantener huecos; no reparar cadencia. |
| Backend/ingesta cambian amplitud o reloj | `ab.mjs`, 33.450 + 5.266 muestras | Igualdad exacta valor/índice/tiempo en todas las muestras. | No modificar transporte/ingesta. No acredita pérdidas WS de una sesión en vivo que no se instrumentó. |
| El filtro depende del tamaño de lote | Misma secuencia, lotes 1/10/32/100 | Derivado exactamente igual en el intervalo fijado; estado y memoria acotados. | Conservar receta. |
| El halo exagera el dentado | Canvas Chrome, funciones antes/después, misma secuencia y escala | Misma geometría de muestras con trazo ópticamente más grueso en la versión anterior. | Línea de 1,25 px CSS, sin halo. Mejora de presentación, no reducción adicional de ruido. |
| Canvas inventa un tiempo ausente | Regresión artificial falla antes: 3 puntos dibujados donde solo 2 tienen tiempo | Fallback de 100 ms para un timestamp ausente. No aparece en las dos capturas, cuyos tiempos son finitos. | Omitir ese punto y romper continuidad; no usarlo para autoscale. El recorte del cursor debe continuar tras tiempos ausentes para no incluir valores futuros en la escala. Ambos defectos reproducidos y corregidos. |
| Autoscale provoca aparente mayor ruido | Código y rango del mismo intervalo | Amplía tanto señal como ruido; conserva extremos. No demuestra alteración de amplitud. | Conservar matemática; comparar con escala ADC completa 0–1023. Sin recorte por percentiles ni suavizado del eje. |
| Interferencia de red, movimiento, contacto, inversión o caché ADC | Inspección RAW, continuidad, documentación del core | Variación anterior al visor; mecanismo analógico específico no identificado. Valores repetidos no demuestran caché. No hay clipping exacto 0/1023. | No introducir notch, paso alto, inversión o nueva receta; diagnóstico físico separado. |

Una revisión inicial señaló el riesgo de recapturar el buffer al cambiar de representación durante congelación. La inspección completa encontró la guarda existente en `EcgToolbar`: toggle deshabilitado al congelar. No se presenta como fallo accesible ni se modifica esa política. RAW/ON del mismo instante se compara en Replay pausado.

## 4. Medidas originales

| Medida | Captura A | Captura B |
|---|---:|---:|
| Lotes / muestras | 1.700 / 33.450 | 275 / 5.266 |
| Duración del reloj original | 181,864 s | 27,765 s |
| Frecuencia observada de muestras retenidas | 183,923 Hz | 189,627 Hz |
| dt mediana / p95 / p99 | 5 / 7 / 10 ms | 5 / 7 / 10 ms |
| dt máximo | 4.167 ms | 12 ms |
| Huecos >15 ms | 8 | 0 |
| Índices ausentes / saltos de índice | 1.000 / 3 | 0 / 0 |
| Duplicados/regresiones de tiempo o índice | 0 | 0 |
| ADC mínimo / máximo | 37 / 608 | 186 / 627 |
| Valores exactamente 0 o 1023 | 0 | 0 |
| Pares consecutivos con igual valor | 2.155 | 470 |
| Incremento de `dropped_samples` en el registro | 1.000 | 0 |
| Máximo `last_publish_duration_ms` observado | 4.482 ms | 150 ms |

La coincidencia en A entre 1.000 índices ausentes e incremento de descartes del dispositivo respalda una pérdida registrada antes de Canvas. Cinco de los ocho huecos >15 ms conservan índices consecutivos: índice consecutivo no implica cadencia uniforme. En B, el contador inicial de 1.537 descartes y máximo acumulado de publicación de 4.380 ms corresponden a historia anterior; no se imputan como pérdidas ocurridas durante esos 27,765 s.

El diario B contiene 275 entradas, una por línea MQTT, en orden. Intervalos de llegada: mediana 100 ms, mínimo 50 ms, p99 215 ms, máximo 231 ms. Son tiempos de llegada del lote, **no** tiempos entre conversiones ADC. No hay dos relojes sincronizados que permitan medir latencia fisiológica extremo a extremo.

## 5. Comparación A/B y filtro conservado

Elección previa independiente de la apariencia: desde el primer timestamp de cada captura +10 s, duración 8 s. Ambos tramos contienen 1.518 muestras. Se comparan RAW, derivado anterior y el mismo derivado con representación corregida, en escala completa común y con el mismo eje X. No se propone derivado candidato porque no se justifica modificar DSP.

| Medida | A | B |
|---|---:|---:|
| Rango RAW ADC | 413–572 | 416–570 |
| Rango derivado ADC | 422,914–566,517 | 424,627–569,352 |
| RMS de diferencias consecutivas RAW | 9,505 | 8,931 |
| RMS de diferencias consecutivas derivado | 7,289 | 7,237 |
| Coordenadas Canvas del derivado previo/nuevo | Exactamente iguales | Exactamente iguales |

Estas diferencias cuantifican variación de la señal, no SNR ni calidad fisiológica: no existe señal limpia de referencia para estas capturas. En modo automático, el rango RAW B es aproximadamente 209,44 ADC: amplía casi 4,9 veces respecto a la escala completa, a igual altura. No se utiliza esa ampliación para probar una mejora.

Receta intacta: `visual_observed_exp/1.0.0`, tau 5 ms, calentamiento 25 ms, causal, sin muestras futuras. Para muestreo uniforme **teórico** de 200 Hz, ganancia estacionaria a 50 Hz ≈0,593 (≈−4,53 dB); no es un notch ni certifica rechazo de red sobre captura irregular. No se han aplicado paso alto, notch, filtros bidireccionales o interpolación.

El control matemático artificial incluye P/QRS/T gaussianos conocidos y perturbaciones independientes de 70 Hz, 50 Hz, deriva de 0,3 Hz, impulso y clipping. Tolerancias fijadas antes de ejecutar: pérdida del pico R limpio ≤10 %, desplazamiento ≤10 ms; acuerdo con recurrencia independiente ≤1e−10. El resultado se conserva en los logs. No equivale a fidelidad diagnóstica. Las capturas antes/después son privadas y no se publican como datos científicos nuevos.

## 6. Verificación efectivamente ejecutada

- Regresión negativa previa: timestamp ausente dibujado, **FAIL esperado** (3 frente a 2 puntos). Corrección posterior PASS.
- Otra regresión negativa del cursor: tiempo ausente entre muestras futuras afectaba el autoscale antes de que esas muestras fueran visibles. FAIL reproducido, corregido con una condición adicional de recorte; incorporado a la batería final.
- 22 pruebas focalizadas de hooks/Canvas/observación PASS; posteriormente batería frontend completa **332 PASS**, cero fallos, omisiones o cancelaciones. No se suman como 354 pruebas independientes.
- Se ejercitan valores inválidos, gaps, índice discontinuo, tiempo duplicado/regresivo, cambio de época/reloj, calentamiento, muestras futuras auxiliares, lotes, retención prolongada, extremos 0/1023 y ausencia de pulso fabricado. Los controles de 5/8/10/20 s y RAW/derivado conservan originales, ventanas, estado analítico y buffer de FC. Funciones FC/R-R sin cambios.
- `npm run lint` y `npm run build`: PASS. Sin dependencias nuevas.
- Chrome headless real: 8 casos registrados; Directo artificial en 1649×928 y 1366×768, ambos temas, pantalla completa, congelación mientras llegan muestras, un solo scroll de Información técnica, dos comparaciones A/B físicas privadas. FC y análisis de ritmo visibles. Cero solapamientos y overflow horizontal en las vistas comprobadas. HTTP de análisis bloqueado por el arnés; ningún modelo o servicio científico activo.
- Un primer recorrido Chrome se detuvo por serialización CDP de `document.fullscreenElement`; se corrigió el arnés para devolver booleano y se completó. No fue fallo de la aplicación. Logs de ambos recorridos conservados.
- Prueba nativa al 200 % en esta intervención: **NO REALIZADA**. Se conserva la aceptación previa de la cabecera aportada por el autor; el hotfix no modifica cabecera, CSS ni diálogos. La valoración perceptiva del nuevo trazo queda pendiente del autor.

Ejecución de un solo agente, secuencial. Cgroup v2 de cada grupo verificado desde el proceso: `memory.max=1610612736`, `memory.swap.max=0`, `MemoryHigh=1300M`, sin OOM. Vite/Chrome solo convivieron en el grupo de navegador, sin backend, pruebas masivas ni modelo. No se detuvieron servidores del autor.

| Ejecución | Tiempo pared | CPU del cgroup | Pico agregado |
|---|---:|---:|---:|
| Auditoría de capturas | 0.114 s | 0.134 s | 31,260,672 bytes |
| Regresión negativa de tiempo ausente | 0.214 s | 0.227 s | 48,545,792 bytes |
| Comparación normalizador/ingesta/filtro | 1.717 s | 2.124 s | 159,043,584 bytes |
| Pruebas focalizadas | 3.972 s | 5.444 s | 116,117,504 bytes |
| Frontend + lint/build inicial | 26.164 s | 34.908 s | 306,012,160 bytes |
| Chrome: fallo del arnés | 5.026 s | 6.319 s | 524,021,760 bytes |
| Chrome antes de guarda del cursor | 5.478 s | 6.794 s | 522,903,552 bytes |
| Regresión negativa de cursor | 0.265 s | 0.286 s | 64,790,528 bytes |
| Frontend + lint/build definitivo | 28.871 s | 38.225 s | 283,316,224 bytes |
| Chrome definitivo | 5.124 s | 5.867 s | 491,790,336 bytes |

Fuente de consumo: `memory.peak`/`cpu.stat` del cgroup completo, no el resumen tardío de `systemd-run`. Se comprobaron 228 hashes iniciales de fuentes protegidas, capturas y estados históricos; la única diferencia es la prueba `signalObservation.test.js` ampliada expresamente. Los otros 227 objetos siguen idénticos. Ledger histórico y estado consumido C142 intactos; no nuevas autorizaciones, reservas, pesos ni forwards.

## 7. Cambio y reproducción

Archivos: componente `EcgMonitor.jsx`, regresiones `ecgHooksIntegration.test.js` y `signalObservation.test.js`, y este informe. Se mantiene la ecuación del autoscale, salvo excluir del cálculo el punto sin timestamp que tampoco puede representarse. Los extremos válidos se conservan; escala ADC completa accesible. No se añade estado de escala, decimación ni filtro adicional.

Desde la raíz, en las terminales habituales:

```bash
# Terminal backend, si no está ya arrancado
cd backend
npm start
```

```bash
# Otra terminal desde la raíz del repositorio
cd frontend
npm run dev
```

Revisión manual mínima:

1. Abrir Chrome y recargar. Mantener ventana 8 s y escala **ADC completa 0–1023** para comparar sin cambios de ganancia.
2. En Replay, cargar una de las capturas propias ya existentes mediante los controles habituales. No usar otra fuente como sustituto de esa comparación.
3. Pausar en un punto, con varios segundos previos disponibles. Guardar mentalmente/mediante captura el cursor y los límites; poner OFF: debe indicar RAW.
4. Poner ON sin mover cursor: debe indicar derivado, con menor halo, mismos tiempos y mismo soporte. FC/R-R y resultados no deben cambiar por ese toggle.
5. Volver OFF y comprobar el mismo tramo. Activar escala automática solo después: amplía tanto señal como ruido; no es otra adquisición. Comparar temas y pantalla completa.
6. En Directo ya disponible, congelar: el trazo queda fijo y los indicadores conservan su semántica actual; el filtro continúa deshabilitado mientras está congelado. Reanudar sin descartar datos originales. Revisar legibilidad al zoom habitual; el 200 % nativo del nuevo trazo no se acredita por las pruebas automatizadas.

La aplicación no incluye una certificación automática nueva de calidad analógica. Sin una referencia física fiable no se impone una etiqueta de mala calidad a toda la captura ni se fuerza un ECG aparentemente perfecto.

## 8. Parada y posible trabajo posterior

Se detiene aquí el ajuste del filtro. La variación previa al visor y las pérdidas de A no se arreglan engrosando, interpolando o alisando más. Para una intervención física posterior autorizada: revisar contacto/colocación según fabricante, estado del cableado y alimentación prevista del dispositivo; comparar una captura controlada manteniendo la misma configuración y registrar simultáneamente contadores/tiempos. No conectar instrumentos con masa de red a electrodos sobre una persona ni improvisar conexiones. No se ha modificado/flasheado firmware ni se ha solicitado una captura nueva durante este hotfix.

Puede mostrarse en tutoría la separación RAW/derivado, la trazabilidad de discontinuidades y la comparación del mismo input. No se afirma señal clínicamente limpia, diagnóstico, detección QRS validada o corrección física del ruido. El objeto de una futura revisión será adquisición/calidad, con autorización separada, no una mejora silenciosa de FCN.

Propuesta de PR: **`fix(web): preservar el reloj y mejorar la legibilidad del trazado ECG`**.

Descripción propuesta: Corrige el fallback temporal del Canvas, que dibujaba puntos sin timestamp original en una malla inventada de 100 ms, y excluye esos puntos del autoscale. Reduce el trazo de 2,15 a 1,25 px y retira el halo, conservando muestras, filtro causal, FC/R-R, analítica e inferencia. Verificado con 332 tests frontend, lint/build, Chrome aislado y comparación privada de las mismas capturas. Las irregularidades de adquisición permanecen documentadas; no se reclama resolución del ruido físico. Pendiente aceptación visual del autor. Sin commit ni publicación en este encargo.

## 9. Referencias técnicas y límites

- [ESP8266 Arduino Core 3.0.0, Analog input](https://arduino-esp8266.readthedocs.io/en/3.0.0/reference.html#analog-input): documenta caché potencial de `analogRead` de al menos 5 ms con Wi-Fi; posibilidad, no causa demostrada en estas capturas.
- [W3C, uso del color](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html): los estados siguen acompañados de texto; no se alteran los colores contextuales.
- Referencia aportada AHA/ACCF/HRS, DOI `10.1016/j.jacc.2007.01.024`: la consulta del editor devolvió 403. No se atribuyen límites de filtrado ni cumplimiento de normas a un texto no consultado. No se necesita cambiar DSP para esta corrección.

## 10. Ampliación autorizada: adquisición real y preparación de firmware (28/10/2026)

### 10.1 Autoridad y condiciones

El autor solicita primero contrastar el objetivo de 200 Hz y mejorar el ECG real en Directo. Autoriza lectura del flujo MQTT existente, investigación y agentes auxiliares. Se conserva el trabajo visual anterior; no se cambian la receta visual, FC/R-R, amplitudes originales, timestamps, protocolos, modelos, datos históricos ni presupuestos científicos. No se realiza commit ni publicación.

El documento de hardware aportado identifica `ECG-SENSOR` → A0 del ESP8266, una salida analógica y tres electrodos, pero no el integrado ni los componentes de filtrado del módulo. ADC identifica al conversor, no confirma AD8232. Derivación y calibración permanecen desconocidas. El autor confirma USB del sensor al portátil, sin cargador conectado al portátil. Esto describe la alimentación declarada, no una certificación de aislamiento del prototipo. La programación requiere desconectar del módulo el cable de electrodos; no es necesario despegar los adhesivos. No se manipula hardware desde Codex.

### 10.2 Medición pasiva anterior al ajuste

Captura privada del WebSocket del backend ya activo, entre **16:47:59.929Z y 16:48:59.946Z**. Ningún reinicio del backend, publicación MQTT ni lectura de modelos. El mensaje de estado confirma MQTT/WS disponibles. Se conservan los lotes originales recibidos y un reloj adicional de recepción separado. No se acredita identidad binaria del firmware instalado antes del ensayo.

| Magnitud | Resultado observado |
|---|---:|
| Lotes / muestras | 588 / 11.376 |
| Duración entre primera y última muestra | 60,026 s |
| Cadencia `(N−1)×1000/(túltima−tprimera)` | **189,501216 muestras/s** |
| Intervalos 5 / 6 / 7 / 8 ms | 10.078 / 607 / 142 / 169 |
| Intervalos 9 / 10 / 11 / 12 ms | 195 / 143 / 29 / 12 |
| dt mediana / p95 / p99 / máximo | 5 / 7 / 10 / 12 ms |
| Índices ausentes, duplicados o regresivos | 0 |
| Huecos de muestra >15 ms | 0 |
| ADC mínimo / máximo; valores exactamente 0 o 1023 | 202 / 615; 0 |
| Pares consecutivos con igual valor | 618 |
| Incremento de `dropped_samples` | 0 (5.335 antes y después) |
| Llegada entre lotes: mediana / p99 / máximo | 100 / 205 / 1.181 ms |
| Máximo `last_publish_duration_ms` del tramo | 1.116 ms |
| Máximo de profundidad / edad de la muestra más antigua | 216 / 1.108 ms |
| Heap libre declarado | 5.112 bytes |

Identidad, sesión y perfil constantes en los 588 lotes, sin reinicio de reloj ni índice. `max_sample_gap_ms=885` y `max_publish_duration_ms=4527` permanecen constantes: son máximos históricos, no pausas nuevas de ese tamaño durante el minuto. Tampoco se atribuyen a este tramo los 5.335 descartes acumulados anteriores.

La pausa de transporte puede afectar a fluidez y actualidad del visor, aunque los índices y tiempos de adquisición se conserven. No representa 1,18 s sin adquirir ni una latencia fisiológica extremo a extremo medida. Los 618 valores repetidos no demuestran caché ADC: cuantización y señal real también pueden producirlos.

### 10.3 Ruido y decisión sobre filtrado

Se estudian seis intervalos prefijados de 10 s, con mínimos cuadrados de intercepto, tendencia lineal y seno/coseno sobre **timestamps originales irregulares**. Frecuencias de 0,25 a 90 Hz, paso 0,25 Hz; sin interpolación ni FFT con frecuencia nominal supuesta. La sinusoide a 50 Hz tiene amplitud ajustada de 2,90–3,27 ADC y reduce el residuo frente a la tendencia lineal en 0,44–0,63 %. Es una componente pequeña y consistente, no prueba causal de interferencia eléctrica dominante.

Estas fracciones no son PSD aditiva, SNR ni porcentaje de todo el ruido; no se suman entre frecuencias. La rejilla puede omitir un máximo estrecho; la resolución de 1 ms de los timestamps y la caché potencial limitan la interpretación. Los máximos en 1,5/2,75 Hz no son una medida automática de FC.

Se conserva `visual_observed_exp/1.0.0` y la separación RAW/FC/derivado. No se introduce notch, inversión, banda clínica supuesta ni suavizado adicional para cambiar la apariencia. La figura privada compara el intervalo fijo +10 a +18 s del mismo registro, con tiempos, índices y escala comunes; el derivado se calcula mediante `createSignalObservation` productivo. No constituye validación clínica ni mejora predictiva.

### 10.4 Defecto de planificación y corrección mínima

El temporizador recurrente del core conserva una fase periódica, mientras `SampleQueue` exige 5 ms desde la última lectura real. Si el loop lee a 16 ms, el recurrente a 20 ms es rechazado porque solo han pasado 4 ms. Aunque exista un `yield` a 21 ms, la configuración anterior puede esperar a 25 ms. Es una demora evitable demostrada por simulación; no demuestra que explique toda la diferencia física de 189,5 a 200 Hz.

- `EcgCore.h`: expone `isAcquisitionDue(timeMs)`, sin efectos laterales; `acquireIfDue` comparte esa guardia y la protección contra reentrada.
- `main.cpp`: añade la alarma prevista por `schedule_recurrent_function_us`. Consulta el vencimiento real en cada oportunidad cooperativa, conservando periodo 5.000 µs, una lectura por oportunidad y timestamp original.
- `test_ecg_core.cpp`: añade tres grupos de escenarios para desfase, todas las fases 0–4 ms, consultas repetidas, rollover de tiempo/índice, pausas sin catch-up, reentrada y publicación satisfactoria/fallida con payload inmutable.

No se incrementan FIFO512, batch32, CPU160 MHz ni TX TLS4096; ya estaban configurados. No se elimina TLS ni se usa ADC en interrupción. El modelo de scheduler en los tests está declarado como simulación CPU de las reglas del core 3.1.2; no reproduce WiFi ni conversiones físicas. El callback sigue siendo cooperativo y depende de oportunidades reales de ejecución.

### 10.5 Verificaciones de esta ampliación

- Dos ejecutables nativos (`test_ecg_core`, `test_acquisition_diagnostics`) pasan con `-Wall -Wextra -Werror -pedantic`, AddressSanitizer y UndefinedBehaviorSanitizer, tanto CONTROL como INSTRUMENTED. Las siete situaciones de diagnóstico pasan en ambos modos; no se convierten las aserciones C++ en un recuento ficticio de pruebas.
- Los **38 tests Python de diagnóstico** pasan en `.venv-ritmos`. Un primer intento con Python del sistema no pudo cargar matplotlib y terminó con errores de dependencia; se conserva ese log. No se atribuye ese fallo a firmware ni se oculta como PASS.
- Compilación PlatformIO `d1_mini`, un job, core ESP8266 3.1.2: **SUCCESS**. RAM estática 38.976/81.920 bytes, flash 397.635/1.044.464 bytes. Es tamaño de compilación, no heap disponible medido durante la ejecución nueva.
- Binario preparado SHA-256: `eb7a9fccafc5412aa67398717d6b3302e0d412aa312ac19312dfdad9204dc6d5`. No se publica: puede contener configuración privada. Se respaldaron y verificaron los artefactos de compilación anteriores, sin atribuirles la identidad del firmware instalado.
- No se repiten los 332 tests frontend, lint/build ni Chrome ya vigentes: ninguno de sus archivos ha cambiado desde aquellas verificaciones. El nuevo contraste privado conserva RAW e iguala exactamente tiempos/índices de RAW y derivado.
- Respecto a los 228 hashes protegidos de la primera fase, las únicas diferencias son los tres archivos de firmware expresamente ampliados y `signalObservation.test.js`, ya modificado en la fase visual. Los restantes 224, incluidas capturas históricas, ledger y C142, permanecen idénticos. No hay pesos cargados, inferencias, reservas ni cambios del presupuesto.

Ejecuciones secuenciales, swap deshabilitado, CPU limitada y cgroup verificado. Los agentes auxiliares revisaron código/fuentes; solo el proceso principal abrió el observador pasivo. No se cerraron los procesos del autor.

| Ejecución nueva | Límite global | Pico agregado | Resultado |
|---|---:|---:|---|
| Captura pasiva 60 s | 128 MiB | 16.556.032 bytes | Finalizada |
| Análisis de timestamps y ajustes sinusoidales | 256 MiB | 42.123.264 bytes | PASS técnico |
| CONTROL nativo + primer Python | 384 MiB | 142.938.112 bytes | Nativo PASS; Python sin dependencia |
| INSTRUMENTED nativo + Python del proyecto | 384 MiB | 174.161.920 bytes | PASS |
| Compilación firmware | 768 MiB | 175.714.304 bytes | PASS |
| Comparación visual privada | 256 MiB | 148.721.664 bytes | PASS técnico |

Todos los grupos registran cero OOM y cero `oom_kill`. Evidencias y scripts en `private/ecg-live-20261028/`, ignorados por Git. SHA-256 de los lotes capturados: `75c33fd6245279761e37f39cd60e4e658090987bc722cd12849d5d1726addf20`.

### 10.6 Protocolo de verificación física y criterio de resultado

**El autor confirma Upload SUCCESS, electrodos reconectados y reposo.** Codex no ha cargado firmware ni abierto un puerto serie; fuentes y binario locales permanecen idénticos a los verificados. No se hace readback de la flash: la procedencia de la instalación es la declaración del autor. Se espera 20 s y se ejecuta el observador pasivo durante los 60 s fijados, con la misma alimentación declarada. El análisis conserva las mismas definiciones, sin escoger un tramo por su apariencia; resultados en §10.7.

Se comparan cadencia, distribución dt, índices, incremento de descartes, cola y pausas de transporte. No se usarán muestras sintetizadas, tiempos reconstruidos, lecturas retrospectivas ni cambios del nominal. Una cadencia superior al valor anterior será una observación posterior, no prueba aislada de causalidad: condiciones de WiFi, ejecución y contacto pueden variar. No se afirmará 200 Hz físicos a partir de 200 llamadas/s: la documentación del core permite caché ADC de al menos 5 ms con WiFi. Si aparecen reinicios, pérdida de índices o degradación, se conservarán y comunicarán antes de considerar otro ajuste.

Pendientes físicos: identificar el integrado y esquema/filtrado del ECG-SENSOR, confirmar las condiciones de contacto previstas por su fabricante y, si se plantea otra intervención, medir específicamente las secciones que retrasan la adquisición. No se prescribe colocación clínica, se interpreta el trazado como diagnóstico ni se valida la FC experimental a partir de una cifra plausible. El equipo sigue siendo un prototipo de investigación de un canal no calibrado.

Fuentes primarias para esta ampliación:

- [ESP8266, entrada analógica y limitaciones de interrupciones](https://arduino-esp8266.readthedocs.io/en/latest/reference.html#analog-input).
- [API Schedule del core 3.1.2](https://github.com/esp8266/Arduino/blob/3.1.2/cores/esp8266/Schedule.h), contrastada con las fuentes instaladas `Schedule.cpp` y `PolledTimeout.h`. No se incorpora código externo a producción.
- [Analog Devices, precauciones de conexión de sujetos](https://wiki.analog.com/resources/eval/ad8232-evaluation-guide/a03321a): referencia de aislamiento; no identifica el módulo del usuario como AD8232.

Propuesta de título actualizada para la entrega conjunta, todavía sin commit ni publicación: **`fix(ecg): preservar el trazado y evitar demoras de adquisición cooperativa`**. La PR deberá separar verificación de software, mediciones físicas efectivas y resultados todavía pendientes.

### 10.7 Resultado posterior al Upload informado por el autor

Captura fija posterior: **17:14:42.323Z–17:15:42.339Z**, precedida de 20 s de espera. MQTT y WS disponibles; identidad y perfil constantes, sin regresión de tiempo/índice. Los relojes del dispositivo son posteriores a un reinicio respecto a la primera captura. No se restan contadores entre arranques: se verifica el incremento dentro de cada captura. El autor aclara que mantuvo `npm start` y `npm run dev` activos; esto es compatible con el cambio de firmware, pues el backend continúa recibiendo nuevos mensajes y no se modificó su código. La medición procede del nuevo flujo, no del estado guardado en el navegador.

| Magnitud | Antes | Después |
|---|---:|---:|
| Lotes / muestras | 588 / 11.376 | 585 / 11.403 |
| Duración entre primera y última muestra | 60,026 s | 59,971 s |
| Cadencia observada | 189,501216 muestras/s | **190,125227 muestras/s** |
| Intervalos exactamente 5 ms | 88,598 % | 91,054 % |
| dt mediana / p95 / p99 / máximo | 5 / 7 / 10 / 12 ms | 5 / 7 / 10 / 14 ms |
| Índices ausentes/duplicados/regresivos | 0 | 0 |
| Incremento del contador de descartes en el tramo | 0 | 0 |
| Llegada entre lotes: p99 / máximo | 205 / 1.181 ms | 215 / 1.278 ms |
| Máximo `last_publish_duration_ms` | 1.116 ms | 1.196 ms |
| Máximo de cola / edad de muestra más antigua | 216 / 1.108 ms | 231 / 1.189 ms |
| Heap libre declarado | 5.112 bytes | 5.112 bytes |
| ADC mínimo / máximo | 202 / 615 | 1 / 638 |

**Dictamen:** la diferencia es +0,624011 muestras/s (+0,329 %). Es pequeña y no acredita eficacia causal aislada de la corrección ni cumplimiento de 200 muestras/s. No hay mejora uniforme de todas las magnitudes: aumentan el dt máximo y la espera máxima de entrega. Se conserva la corrección lógica demostrada y se registra el resultado limitado, sin cambiar nominales o repetir hasta obtener una cifra favorable.

El tramo posterior contiene dos valores ADC ≤2, sin valores exactamente 0 o 1023. Se conservan íntegros. La ausencia de clipping exacto no permite declarar ausencia de artefactos ni calidad clínica; tampoco se conoce una causa específica de esos valores cercanos al límite. La componente sinusoidal a 50 Hz es inferior en este tramo (0,22–1,50 ADC), pero es otra captura tras manipular/reconectar el cable: no se atribuye al firmware ni se usa para demostrar una mejora del ruido.

Contraste adicional sobre los mismos mensajes, sin nueva captura: 491 de 506 intervalos ≥9 ms posteriores cruzan la frontera entre lotes. El exceso total sobre 5 ms es 2.961 ms: 2.372 ms en fronteras y 589 dentro de lotes. Esto localiza una asociación con la publicación, pero no distingue serialización, cifrado, planificación o WiFi. En la captura anterior fueron 355 de 379 intervalos ≥9 ms en fronteras.

Se consultaron las evidencias ya existentes de [#108](issue_108_instrumentacion_diagnostico_adquisicion.md) y el core instalado antes de considerar otro ajuste. La serialización de #108 tuvo medianas de aproximadamente 3,75–3,86 ms en modo **INSTRUMENTED**, que incluye el JSON adicional de diagnóstico; no mide directamente el CONTROL actual. El bucle de serialización y las llamadas de cifrado siguen siendo candidatos, no causas aisladas demostradas. La duración de publicación de 1,196 s no equivale a 1,196 s sin lecturas, porque el dt máximo observado es 14 ms. No se introduce otra modificación ni se solicita otro flasheo por tanteo.

Recursos posteriores: observador completo, incluido proceso de espera, límite 128 MiB y pico 21.561.344 bytes; análisis limitado a 256 MiB, pico 29.691.904 bytes. Cero OOM/`oom_kill`; sin modelos, benchmark científico, reservas, cambios del ledger o datos históricos. SHA-256 del flujo posterior: `c0d2ff006d7ec5003d5f66cb0771eeb08bda685b5e7347cd97728b14d4bdac7a`. Comparación y procedencia en `private/ecg-live-20261028/before-after.json` y `post-upload-author-confirmation.json`, excluidos de Git.

La siguiente mejora de adquisición, si se aborda, debe medir qué sección introduce los intervalos largos. Para decidir sobre filtrado analógico/digital hace falta identificar el módulo y su configuración, conservando RAW y sin convertir una apariencia más suave en evidencia diagnóstica. **Directo conserva señal real y trazable; el objetivo de cadencia y la calidad física permanecen parcialmente resueltos.**


## 11. Ampliación autorizada: eventos técnicos, R-R y FC (28/10/2026)

### 11.1 Alcance y criterios fijados antes de las regresiones nuevas

El encargo vigente autoriza ingeniería del detector técnico del monitor y análisis privado de capturas propias; no autoriza una campaña QRS/G1, anotaciones MIT-BIH nuevas, test ni forwards. Se conserva la rama de corrección independiente del cierre #143. Al comenzar esta ampliación existían siete archivos pendientes de fases anteriores: se copiaron y hashearon en `private/ecg-qrs-20261028/before/`, junto al parche previo, antes de modificar. No se restaura trabajo descartado.

Hipótesis verificadas: umbral retrospectivo y máximos solo positivos del detector histórico; omisión del indicador MQTT retained en la frontera del backend. Criterios: mismos eventos confirmados para inversión de polaridad y lotes 1/10/32/grande; ningún futuro puede modificar eventos emitidos; marcas referidas a muestras RAW y disponibilidad causal separada; RR de eventos consecutivos del mismo segmento, con razones de rechazo; reinicio por discontinuidad y abstención por calidad/frescura; memoria acotada e independencia de canvas/filtro/modelo. Las pruebas artificiales no se consideran ECG adquirido ni validación clínica.

Se prepara una heurística técnica propia: mediana causal del último segundo observado, suavizado interno EMA con tau 8 ms, excursiones de ambas polaridades, umbral mínimo 18 cuentas ADC más guarda adaptativa de residuo, calentamiento 1 s y anchura técnica 20–180 ms. El fiducial corresponde al extremo absoluto RAW respecto a la base fijada al iniciar el candidato; la confirmación posterior no desplaza esa marca. Parámetros fijados por ingeniería antes de comparar capturas, sin búsqueda de rendimiento clínico. Refractario técnico 180 ms; publicación de FC conserva el intervalo admisible 300–2200 ms. Este rango no acredita las consignas <25/>200 lpm. La receta final, sus pruebas y limitaciones se registran a continuación.

**Estado final: ingeniería verificada dentro de las pruebas descritas en §11.6; aceptación del autor pendiente.** La utilidad de la FC sobre la señal propia sigue sin demostrarse (§11.5); este resultado no se oculta ni se sustituye por una cifra sintética.

### 11.2 Adquisición, estado efectivo y procedencia

Se recalcularon los JSONL históricos: los 11.376/11.403 puntos y 189,501216/190,125227 muestras/s de §10 coinciden con sus hashes. No se reinterpreta esa comparación como un ensayo nuevo o una mejora causal global. No se modifica nuevamente el firmware. La serialización sin cesión y el trabajo síncrono de red siguen siendo hipótesis; #108 localiza la frontera `publish_call` pero no aísla su mecanismo interno. Un próximo cambio físico requeriría instrumentar esas fases y coordinar otro Upload, no eliminar TLS ni fabricar lecturas de compensación.

El autor confirmó en esta conversación backend/frontend arrancados, electrodos conectados, reposo y portátil sin cargador. Es una declaración de condiciones, no una certificación de aislamiento. La observación pasiva actual del WS existente entre **18:55:38.129 y 18:55:50.145 UTC** recibió 2.309 muestras en 121 lotes. Una identidad constante, 2.309 pares sesión/índice únicos, marcas crecientes; cero índices ausentes, tiempos regresivos/repetidos, huecos >15 ms y nuevos descartes **en ese tramo**. `(2309−1)/12,126 = 190,334818 muestras/s`; mediana dt 5 ms, p95 7, p99 10 y máximo 10 ms. Los 12,126 s pertenecen a las marcas del dispositivo; los 12,016 s de recepción corresponden a otro reloj y al empaquetado. No se confunden ni se calcula latencia E2E sin sincronización. Esta observación acotada acredita progreso, no estabilidad prolongada ni conversión ADC independiente.

SHA-256 del JSONL actual: `487aebadb27ba9369c4440e0fd71f002f9acc1f54ac1d00ccb4c82a716c9478c`. Se conserva con condiciones, resumen y análisis en `private/ecg-qrs-20261028/`; ninguna amplitud ni identidad personal se publica. Memoria máxima agregada 128 MiB, pico 15.286.272 bytes y cero OOM. El objetivo físico de 200 Hz continúa **NOT_VERIFIED/NO ALCANZADO en las cadencias observadas**.

El log nuevo aportado por el autor tiene SHA-256 `d0b6b2f0eaec10ea951905f9f141e0cdaef1fcfc17d07948e62722604758092e`: dos Upload `SUCCESS` y verificación del hash de transferencia. Plataforma 4.2.1, core 3.1.2, ESP8266 a 160 MHz, PubSubClient 2.8.0, GFX 1.12.6 y SSD1306 2.5.17. El binario local actual tiene SHA-256 `4cb8ce27285330b8690049153bbebde732632c6e14261d48daea3842147aa4ed`, distinto del preparado históricamente `eb7a9fcc…`, aunque las fuentes siguen idénticas. No se ha determinado la causa ni leído el flash: el log no incluye SHA-256 del fichero y no permite atribuir uno de esos hashes al dispositivo con certeza. Binarios y log completo permanecen privados por contener configuración e identificadores. No se ha ejecutado otro Build/Upload en esta ampliación.

Después de terminar las mediciones, el autor comunica que ha conectado el cargador del portátil por batería baja. No se conoce el instante físico exacto de ese cambio ni se extiende a partir de entonces la declaración anterior de alimentación. Se le indica desconectar el cable de electrodos del módulo; no consta todavía confirmación de esa desconexión. No se toma otra captura ni se solicita mantener al autor conectado. Las comprobaciones restantes utilizan archivos guardados y fixtures. La ausencia previa de cargador tampoco constituye una certificación de aislamiento del sensor.

### 11.3 Cuatro contratos y receta técnica final

1. **RAW:** amplitud ADC, marca original, índice, fuente/época/reloj conservados. No se corrigen tiempos, se interpolan huecos ni se modifica captura/almacenamiento histórico.
2. **Vista:** `visual_observed_exp/1.0.0`, tau 5 ms, warm-up 25 ms, íntegra respecto a §10. Su deformación y límites ya medidos siguen vigentes. No se añade notch ni se asegura fidelidad diagnóstica.
3. **Detector:** `technical_adc_excursion/1.0.0`, implementado sin dependencias externas ni código copiado. Consumidor causal propio dentro de `signalObservation`, antes del descarte gráfico; el detector histórico `ecgPulse.js` se conserva para trazabilidad y comparación, pero App no lo recalcula sobre ventanas móviles.
4. **Modelo:** contratos científicos, consumidores #141/#142, X, checkpoint y normalización permanecen separados. FC sobre MIT-BIH sigue desactivada; no se abre una evaluación QRS anotada.

Receta de detección: mediana de valores de las muestras originales del último segundo (media de los dos centrales si hay número par), EMA `s += (1−exp(−dt/8))·(x−s)`, residuo `n += (1−exp(−dt/250))·(|x−s|−n)`. Umbral al iniciar excursión `max(18,3n)` ADC y liberación a la mitad; base y umbral del candidato quedan fijados. No son bandas frecuenciales certificadas ni coeficientes ajustados a ECG real. La mediana por muestras, no ponderada por tiempo, puede responder de manera distinta bajo jitter. Calentamiento de preparación 1 s, soporte mínimo para publicación 2 s, amplitud reciente mínima 35 ADC. Ruido: ventana 250 ms con al menos 20 muestras y 100 ms, variación media >0,35 del rango; límites ADC ≤2 o ≥1021 provocan abstención. Guardas técnicas, no SQI clínico.

El evento confirmado localiza la muestra RAW de mayor excursión absoluta respecto a la base inicial. `time_ms`, `sample_index` y `value` corresponden a esa muestra; `available_time_ms` identifica cuándo el cierre causal permitió emitirlo. No se desplaza el timestamp para compensar el filtro. No se afirma que sea R en lugar de S; tampoco duración QRS, PR, QT, HRV, NN ni diagnóstico AFIB. Los eventos emitidos son inmutables. El estado conserva hasta 128 eventos, 128 intervalos y 64 incidencias, con hasta 512 muestras para preparación; no es un historial clínico persistente.

La anchura técnica admisible 20–180 ms es la del candidato, **no una duración QRS medida**. Excursiones demasiado estrechas, largas o candidatos separados dentro del refractario de 180 ms dejan incidencias y rompen la cadena R-R por ambigüedad, sin inventar el latido omitido. Un complejo bifásico puede conservar un único marcador y, aun así, no justificar una FC: no se presupone que dos excursiones pertenecen al mismo latido. Cualquier hueco >15 ms, salto de índice, reloj no creciente/identidad distinta, saturación o dato inválido reinicia el contexto pertinente. Una entrega tardía con muestras continuas conserva eventos, pero retira la FC vigente si su edad declarada excede 2200 ms. Esa edad se toma antes de publicar en firmware y no mide latencia E2E.

R-R = diferencia entre fiduciales consecutivos del mismo segmento; rechazados quedan con razón. Rango de publicación **300–2200 ms inclusivos**. Rechazo rompe la serie del promedio. FC instantánea =60000/RR reciente; FC de la tarjeta =60000/media de los últimos tres intervalos consecutivos aceptados. Sin soporte, fuera de rango, ambigüedad, desconexión o caducidad se muestra ausencia, nunca cero. No se garantiza cobertura de <25 o >200 lpm ni se inventa FC máxima o fórmula por edad. Pausa/EOF en Replay conserva lectura histórica; seek reconstruye desde origen y no completa candidatos sin soporte futuro.

**Resultado adverso conservado:** una T estrecha con forma indistinguible de los candidatos aceptados puede duplicar la FC. El fixture con complejos previstos cada 800 ms y otra excursión semejante a mitad de ciclo produce 150 lpm en lugar de 75. Es un límite del método, no se contabiliza como éxito predictivo aunque la regresión confirme su reproducción. Por tanto, no se declara «QRS validado», exactitud R-R, ausencia de omisiones ni eficacia clínica. La mejora demostrable es causalidad, trazabilidad, simetría de signo y abstención ante incidencias explícitas.

### 11.4 Frontera MQTT y alcance del despliegue

El callback MQTT antes omitía `packet.retain`; podía convertir una entrega histórica retenida del broker en Directo con recepción nueva. El firmware actual publica retain=false, pero eso no elimina retained históricos. Ahora se rechazan antes de normalizar, emitir ECG, actualizar frescura o alimentar una captura nueva; se comunica `MQTT_RETAINED_IGNORED`. La autoridad es el indicador del transporte, no una propiedad del payload. No se cambian mensajes originales ni archivos pasados. La siguiente entrega normal recupera el aviso; TLS, autenticación y QoS se conservan. No se afirma que este defecto haya ocurrido en las capturas observadas.

El frontend conserva ese aviso y consume el detector sobre datos originales. Los marcadores se identifican Q? y siguen ocultos sobre el derivado visual para no atribuirle una localización validada. Información técnica separa receta, estado, FC instantánea y agregada. Se mantiene el diseño, la paleta y el diálogo con scroll único. No se ha reiniciado el backend que tenía el autor abierto: el nuevo guard MQTT requiere reiniciar ese proceso. El frontend de desarrollo puede actualizar por HMR; una recarga confirma el módulo vigente. No se ha habilitado el servicio de inferencia entrenada ni se identifica su ausencia con una avería de adquisición.

La revisión independiente identificó además entradas procesadas/índices malformados que podían alcanzar el estimador y marcadores históricos superpuestos tras retroceder el reloj dentro de la misma época. Ahora la observación exige representación RAW, origen temporal acreditado, reloj no vacío y estructura coherente; la invalidez retira el resultado. `timeline_id` separa los marcadores visibles de cronologías anteriores, conservando el historial técnico acotado. Huecos monótonos no eliminan los eventos aún alineados. Son correcciones de ingeniería con regresiones, sin reclasificar el protocolo científico.

### 11.5 Comparación del mismo RAW y resultados adversos

Antes del cambio se reprodujeron dos fallos con señal **artificial**: excursiones positivas a 75 lpm daban diez marcadores y 75 lpm; su inversión exacta no daba ninguno. Añadir una excursión posterior grande hacía desaparecer los diez eventos del prefijo previamente calculado. La nueva implementación conserva tiempos, intervalos y FC con ambas polaridades en esos fixtures, y no modifica eventos ya emitidos al incorporar futuro. Esto demuestra invariantes de software, no sensibilidad QRS en personas.

Se fijó la receta antes de recorrer las tres capturas propias completas, sin anotaciones, selección de segmentos favorables ni ajuste posterior. Para cada una se alimenta exactamente el mismo valor/tiempo/índice: detector anterior con su contexto móvil original de 10 s y detector nuevo con su estado causal. Se consulta una vez al cruzar cada segundo de tiempo fuente desde el primer segundo. La tabla mide **disponibilidad en esos puntos de consulta**, no fracción temporal continua ni exactitud. Se usa modo de análisis histórico para no mezclar la caducidad de Directo con la secuencia registrada.

| Captura propia completa | Muestras / duración fuente | Consultas | FC anterior disponible | FC nueva disponible | Eventos nuevos retenidos | Demora de confirmación mín./mediana/máx. |
|---|---:|---:|---:|---:|---:|---:|
| Antes del Upload histórico | 11.376 / 60,026 s | 60 | 48/60 | **0/60** | 95 | 15 / 57 / 112 ms |
| Después del Upload comunicado | 11.403 / 59,971 s | 59 | 24/59 | **0/59** | 85 | 11 / 59 / 86 ms |
| Comprobación actual de frescura | 2.309 / 12,126 s | 12 | 6/12 | **0/12** | 20 | 15 / 30 / 70 ms |

Los 200 eventos retenidos entre los tres archivos corresponden exactamente a muestras originales por índice, valor y tiempo. **No se los denomina 200 latidos verdaderos.** La demora es `available_time_ms − time_ms` dentro del reloj de la señal; no incluye transporte/render ni mide error de localización contra referencia. Los historiales conservan respectivamente 3, 7 y 2 intervalos, de los que 0, 1 y 0 cumplen las guardas de aceptación; no se alcanza una serie sostenida de tres intervalos aceptados para publicar FC en las consultas. Las incidencias incluyen excursiones estrechas, anchas, proximidad refractaria y saturación. La lista de incidencias está acotada a las últimas 64: sus recuentos no son totales de toda la captura.

**Conclusión adversa:** el nuevo estimador no ofrece por ahora una FC útil sobre estos registros propios. Publicar menos números ante incidencias es una mejora de transparencia, pero no prueba mayor precisión, calidad de adquisición ni superioridad predictiva. No se relajan los criterios después de observar este resultado. Tampoco se sabe cuántas cifras anteriores eran correctas, porque no hay referencia independiente. Sensibilidad, PPV, F1, MAE de R-R, exactitud de FC y delineación: **NOT_MEASURED**. El fallo artificial T estrecha → doble frecuencia de §11.3 impide interpretar incluso un estado READY como certificación clínica.

El bloqueo para afirmar detección fiable es concreto: sensor/filtrado analógico no identificado completamente, señal propia sin referencia independiente y detector técnico con cobertura insuficiente y confusiones demostradas. Una futura evaluación QRS requiere protocolo propio y referencia, separada de esta entrega; no se ejecuta bajo el nombre de prueba visual. El monitor conserva la señal original aunque se abstenga de estimar FC.

### 11.6 Verificaciones efectivamente realizadas

Entorno: Node **22.23.4**, Python **3.12.3**, Chrome **156.0.8078.47**, Vite **8.1.3**. No se añaden dependencias ni se copia código de terceros. La revisión paralela fue estática; las ejecuciones de pruebas las coordinó secuencialmente el proceso principal.

| Comprobación final de esta ampliación | Resultado y alcance |
|---|---|
| `node src/lib/runTests.js`, desde `frontend/` | **375 PASS**, 22 archivos, cero fallos/omisiones; incluye 39 casos del detector nuevo. Fixtures CPU y contratos; no 375 experimentos físicos. |
| `npm run lint`, `npm run build`, desde `frontend/` | Ambos PASS, lint sin errores ni avisos. Build no implica despliegue del backend. |
| `node --test --test-concurrency=1 backend/test/mqttFreshness.test.js backend/test/ecgCapture.test.js` | **13 PASS**, incluidos seis casos del nuevo guard retained, sin broker ni credenciales reales. |
| Chromium aislado, frontend productivo en 5194 | **11 casos PASS**, señal matemática en WebSocket artificial y HTTP científico interceptado. Temas claro/oscuro; 1649×928 y 1366×768; geometría sin solapamiento/horizontal; FC 75 y RR 800 ms invariantes al alternar filtro/ventana; Q? negativos dibujados; congelación; diálogo de scroll único; pantalla completa; aviso retained/recuperación; caducidad y desconexión sin cero. |
| Mismo RAW propio | Tres archivos completos, algoritmo fijado; trazabilidad exacta de los eventos retenidos. Resultado adverso de FC conservado en §11.5. |
| Revisión independiente de entradas y conexión UI | Corrigidos RAW/reloj/índices y cronología visible; segunda revisión estática sin otro defecto material demostrado. No se atribuye ejecución de tests al revisor. |

La batería final cubre también lotes 1/10/32/grande con comparación semántica, prefijos causales, fronteras, saltos/regresiones, identidad, agotamiento de historia acotada, polaridad, ruido/flat/saturación, candidatos bifásicos/trifásicos, rango 300–2200 ms y extremos rechazados, retraso de entrega, reset y reconstrucción. Las pruebas existentes de hooks cubren Replay a distintas velocidades, pausa, seek, EOF y separación analítica/visual. Son regresiones artificiales; no se atribuye una validación clínica, una campaña científica ni una nueva aprobación manual del autor. El zoom **nativo al 200 % no se ha repetido**; se conserva su procedencia histórica, sin confundirlo con modificar el tamaño de viewport.

El primer guion Chromium falló porque intentaba pulsar marcadores RAW mientras el propio guion había dejado ON el filtro; la guarda productiva los deshabilita correctamente. Se corrigió el orden del guion, no esa guarda. El segundo pase validó diez casos; el último añadió comprobación explícita de `fillText('Q?')` delegando al Canvas real, porque la captura anterior había alternado los marcadores a OFF. Los logs de los tres intentos se conservan; no se suman sus casos como pruebas distintas ni se oculta el fallo del guion.

Ejecución agrupada bajo `systemd-run --user --wait --pipe --collect`, CPU 100 %, swap 0, `TasksMax` acotado y timeout. `guard.py` comprueba el cgroup y RAM disponible antes de lanzar; el pico corresponde al grupo completo, no al proceso coordinador. `final-checks.py` ejecuta secuencialmente los comandos de la tabla. Node usa heap máximo 256 MiB; no se usa CUDA. Los procesos aislados de Vite/Chrome se cierran al terminar sin cerrar los del autor.

| Evidencia de ejecución final | Límite agregado | Pico agregado medido | Tiempo de ejecución | OOM |
|---|---:|---:|---:|---:|
| `final-checks2` — frontend, lint/build, backend | 512 MiB | 240.463.872 bytes | 70,135 s | 0 |
| `browser-final3` — Vite + Chrome + guion | 1.536 MiB | 511.479.808 bytes | 11,633 s | 0 |
| `same-raw-final` — comparación técnica guardada | 256 MiB | 34.086.912 bytes | 0,667 s | 0 |

Son costes de verificación software, no benchmarks clínicos ni medidas de latencia de inferencia. Ejemplo exacto del grupo final ejecutado desde la raíz:

```sh
systemd-run --user --wait --pipe --collect --unit=ecg-qrs-browser-final3 \
  -p MemoryMax=1536M -p MemoryHigh=1280M -p MemorySwapMax=0 \
  -p TasksMax=512 -p CPUQuota=100% -p RuntimeMaxSec=480 \
  -p WorkingDirectory=/home/jorgegmen/Documentos/GitHub/TFG-JorgeLopez-Arritmia-ECG-RSR \
  /usr/bin/python3 -B private/ecg-qrs-20261028/guard.py browser-final3 1536 \
  /usr/bin/python3 -B private/ecg-qrs-20261028/browser_group.py
```

Los tags no deben reutilizarse para sobrescribir logs. No es necesario repetir estas comprobaciones para revisar la entrega. Scripts, datos, screenshots y resultados detallados permanecen en `private/ecg-qrs-20261028/`, ignorado por Git. El manifest final de esa carpeta identifica archivos y hashes sin publicar amplitudes.

| Evidencia | SHA-256 |
|---|---|
| Detector final `technicalBeatDetector.js` | `803ec16292019f1f384783602506c57bf9ba40e83aa5982d9cd885e6d4016dad` |
| Objeto de receta, bytes `JSON.stringify(TECHNICAL_BEAT_RECIPE)` | `594c7e8aeedc95a739587f168b8f9ab4da1501a1333265c0b518ed48ff98d27c` |
| Regresiones previas `baseline-regressions.json` | `0685f6f4bb6e79443bce62e0297292f9d92ade241ef99c5f8e75ed9c06933f51` |
| Comparación `same-raw-detector-comparison.json` | `d5951f9ee29043003acbe756ce6dc31939460afa1defb153cdcb24b3ae6b0c7a` |
| Log final `final-checks2.log` | `36879ad318acb64e03fe8b864838fc7fa5fbad0b477afbf10bfcc0cd2645eb79` |
| Casos finales `browser-results.json` | `88daee385ad25e3ad421535eb804c7d7c3f72c881a9c9a39f8553b8107fa5673` |
| Comparación protegida `protected-final.json` | `28d541d3ad41db8757f606735edd13619f821de9962c30669f1cb2d4fa4dab7e` |

Sobre el inventario de 228 archivos de inicio de esta ampliación, **225 mantienen hash**. Las únicas tres diferencias son `mqttClient.js`, `signalObservation.js` y su test, autorizadas aquí. Incluye igualdad del firmware pendiente previo, capturas históricas autorizadas, código/contratos científicos, ledger y estado C142. No incluye una nueva carga o validación de pesos. Ledger SHA-256 `567184660bd6aefe02699ab07ab116a2ddc301a7c3428e93a0978fd697d592ae`; estado C142 `15ebbe7f7cfac42415d9ff2955011ba4f8b486b1682805ad6af945fca9cb2e3f`. Ninguna operación/forward nuevo, ningún acceso al test reservado ni cambio de presupuestos. #121 FAIL, G1/#122 bloqueados, D02 pendiente y #139 FREEZE_BLOCKED permanecen como antecedentes científicos independientes.

### 11.7 Matriz de cierre y pendientes reales

| Requisito | Implementación y evidencia | Estado | Límite / pendiente |
|---|---|---|---|
| Adquisición y objetivo 200 Hz | Firmware previo preservado; dos tramos históricos de 60 s + 12 s actuales | Medido, **PARTIAL** | 190,335 muestras/s actuales; ADC independiente y causalidad de pausas no acreditados. |
| Continuidad/transporte | Identidad, índices, dt y descartes; guard retained probado | Ingeniería PASS | Cero incidencias contadas solo en los tramos descritos; QoS0 no prueba conservación universal. Guard nuevo pendiente de reinicio backend. |
| RAW y procedencia | Igualdad original; representación/reloj/índices exigidos; hashes | PASS acotado | No calibración a mV ni derivación identificada. |
| Filtro y dibujo | Receta visual intacta; trazo corregido previo; controles independientes | PASS ingeniería | Filtrado deforma; no se resuelve el ruido físico ni se garantiza morfología clínica. |
| Localización/eventos QRS | Detector causal simétrico; fiducial original + disponibilidad; pruebas y comparación | PASS de invariantes, **QRS NOT_VALIDATED** | T estrecha confunde; candidatos no equivalen a latidos; no delineación. |
| R-R | Pares consecutivos por segmento, rechazo trazable y cronologías separadas | PASS ingeniería | Exactitud y ausencia de omisiones NOT_MEASURED. |
| FC/calidad/ausencia | Media de tres intervalos, límites, caducidad y abstención | PASS software, **utilidad real NO DEMOSTRADA** | 0/60, 0/59 y 0/12 consultas propias disponibles. No cubre <25/>200 lpm. |
| UI y equivalencia visual | 11 casos Chrome y hooks; scroll único, controles y congelación | PASS automatizado | Revisión visual actual del autor pendiente; zoom nativo no repetido. |
| Aislamiento científico | Inventario protegido, rutas sin modelo, ningún forward | PASS del alcance | No rehabilita G1 ni resuelve D02/#122; test sigue reservado. |

**Dictamen:** mejora concreta y revisable de fidelidad y causalidad; entrega global **PARTIAL** respecto al objetivo de una estimación real fiable y 200 Hz. Se puede revisar la ingeniería sin convertir sus pruebas en aceptación científica. El siguiente paso mínimo de software es reiniciar el backend para aplicar el guard, recargar Chrome y revisar el recorrido; el siguiente paso físico/científico necesita identificar el módulo y planificar una validación independiente, no relajar umbrales ni flashear por tanteo.

### 11.8 Inventario, reversibilidad y demostración

Cambios de esta ampliación, conservando las modificaciones anteriores:

| Archivos | Motivo y efecto |
|---|---|
| `frontend/src/lib/technicalBeatDetector.js` y `technicalBeatDetector.test.js` (nuevos) | Estado causal y regresiones; sin dependencias científicas. |
| `frontend/src/lib/signalObservation.js`, `signalObservation.test.js` | Consumir cada muestra original, contratos de entrada y snapshot independiente. |
| `frontend/src/App.jsx`, `components/EcgMonitor.jsx` | Conectar estimación y marcadores de la cronología vigente. Mantener el hotfix visual anterior. |
| `frontend/src/components/EcgToolbar.jsx`, `StatusPanel.jsx`, `TechnicalPanel.jsx` | Semántica Q?, intervalo experimental y explicación del estado/receta; sin rediseño. |
| `frontend/src/hooks/useEcgWebSocket.js`, `lib/ecgHooksIntegration.test.js` | Conservar avisos retained y comprobar recuperación sin muestras ficticias. |
| `frontend/src/lib/runTests.js` | Incorporar regresiones a la batería secuencial. |
| `backend/src/mqtt/mqttClient.js`, `backend/test/mqttFreshness.test.js` (test nuevo) | Retained no acredita nuevo Directo ni nueva captura. |
| Este informe | Antecedentes preservados y nueva evidencia con límites. |

No se vuelve a modificar en esta ampliación ninguno de los tres archivos firmware ya pendientes: `EcgCore.h`, `main.cpp`, `test_ecg_core.cpp`. El estado conjunto contiene **18 rutas pendientes: 14 modificadas y 4 nuevas**, con índice vacío, mismo HEAD y sin operaciones remotas. Los cuatro nuevos son el informe, detector, test del detector y test MQTT. Los archivos privados no están versionados.

Reversibilidad: `before/` conserva los archivos al inicio de §11 y `existing-work.patch` el diff previo. `delivery-delta.patch` conserva exclusivamente la diferencia de esta ampliación, incluidos nuevos archivos de código. Para revertir se debe revisar ese delta y contrastar los hashes finales antes de aplicar su inverso; si hay trabajo posterior, se separan sus hunks. No usar `git reset --hard`, `git clean` ni restaurar toda la rama, porque borrarían también trabajo previo. No se ejecuta ahora ninguna reversión.

Arranque habitual, en dos terminales. Si ya están ejecutándose, detener únicamente el proceso de esa terminal con Ctrl+C antes de relanzarlo; no duplicar servidores. El cambio de backend sí requiere reinicio, a diferencia del Upload previo que no lo modificó:

```sh
cd /home/jorgegmen/Documentos/GitHub/TFG-JorgeLopez-Arritmia-ECG-RSR/backend
npm start
```

```sh
cd /home/jorgegmen/Documentos/GitHub/TFG-JorgeLopez-Arritmia-ECG-RSR/frontend
npm run dev
```

Abrir `http://localhost:5173` y recargar. No requiere otro Build/Upload del ESP8266, entrenamientos ni habilitar FCN. Para la revisión actual con el cargador conectado, mantener el cuerpo desconectado del circuito y utilizar **Replay de una captura propia ya guardada**. La nueva medición de Directo físico queda fuera de esta comprobación hasta resolver condiciones seguras del montaje; no se certifica aislamiento por quitar simplemente el cargador.

Guion de tutoría/revisión, con procedencia explícita:

1. En Replay, elegir una captura propia registrada, comprobar nombre/perfil ADC y tiempo original en Información técnica. No elegir ejemplo artificial y llamarlo captura física.
2. Pausar, fijar 8 s y escala ADC completa 0–1023. Alternar OFF→ON→OFF en el mismo cursor; los datos y tiempos son los mismos, ON es un derivado declarado. La escala automática puede amplificar también el ruido.
3. En RAW, activar Q?: el marcador señala un fiducial técnico, no R anatómico certificado. Abrir Información técnica para ver receta y razón de abstención. **Con estas capturas es esperable FC ausente**; no es cero ni un ritmo inferido.
4. Cambiar ventana, tamaño de pantalla y tema; la preparación analítica no debe cambiar. Pausa conserva el valor histórico; seek reconstruye desde el origen correspondiente. No comparar FC de instantes distintos como si fuese el mismo intervalo.
5. Para demostrar falta de datos sin alterar cableado, parar el backend desde su terminal: Directo debe mostrar desconexión/ausencia, no conservar una FC vigente indefinidamente. Los escenarios de 75 lpm y RR 800 ms del navegador automatizado son fixtures matemáticos separados y **no sustituyen tu ECG real**.

En una demostración física futura con condiciones autorizadas, verificar avance de índices/tiempo y MQTT/WS antes de llamarlo Directo. Una sesión conectada, un retained o el color de la tarjeta no bastan. El servicio de clasificación puede permanecer desactivado: su estado es independiente de dibujar RAW y de esta estimación técnica.

### 11.9 Texto reutilizable para memoria/defensa y fuentes

> La contribución de ingeniería consiste en conservar procedencia y tiempo de las lecturas a través de firmware, transporte, almacenamiento, observación y pantalla, y separar el dato original de sus transformaciones. El objetivo programado fue 200 muestras por segundo; las ventanas instrumentadas mostraron aproximadamente 190 lecturas recibidas por segundo, sin que ello certifique conversiones ADC independientes. Se corrigieron defectos de representación y un estimador retrospectivo sensible al signo, sustituyéndolo por eventos causales trazables y estados explícitos de indisponibilidad. La comparación sobre el mismo RAW mostró cobertura insuficiente de FC en las capturas propias y se conservó ese resultado. Las pruebas de software demuestran invariantes de la implementación; no demuestran exactitud clínica de QRS, R-R o FC. La clasificación N/AFIB y sus recetas experimentales permanecen separadas.

La redacción inicial sobre **tres derivaciones** está reproducida en el registro local `issue_96_cambios_memoria.md` (§revisión de objetivos, líneas 79–95 en la versión consultada). No se afirma haber consultado una propuesta administrativa original firmada. El [documento de hardware](../hardware/dispositivo_ecg.md) y el código acreditan **tres electrodos y una única salida analógica A0**, con derivación desconocida. Se explicita la discrepancia sin modificar retrospectivamente la propuesta ni deducir tres señales de una lectura. La limitación no elimina la aportación de integración, pero delimita sus conclusiones y la futura compatibilidad con modelos.

Fuentes primarias consultadas; se utiliza conocimiento documental, no código externo incorporado:

- [Core ESP8266 3.1.2, referencia](https://arduino-esp8266.readthedocs.io/en/3.1.2/reference.html): caché de entrada analógica con WiFi y restricciones de interrupciones. Se contrastó también con las fuentes locales; no se infiere imposibilidad absoluta de 200 Hz.
- [PubSubClient 2.8, implementación](https://github.com/knolleary/pubsubclient/blob/v2.8/src/PubSubClient.cpp) y [MQTT.js, evento message](https://github.com/mqttjs/MQTT.js#event-message): publicación local y metadatos del paquete; no se atribuye ACK de QoS0.
- [WFDB, semántica de anotaciones](https://physionet.org/physiotools/wpg/wpg_30.htm) y [bxb](https://physionet.org/physiotools/wag/bxb-1.htm): una marca genérica del monitor no acredita el punto anotado; los defaults de comparación tampoco validan R-R. No se ejecutó evaluación anotada.
- [SciPy, filtfilt](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.filtfilt.html): operación hacia delante/atrás, inapropiada como supuesto filtro causal instantáneo; no se incorpora al Directo.
- [Analog Devices, seguridad de conexión de sujetos](https://wiki.analog.com/resources/eval/ad8232-evaluation-guide/a03321a): exige aislamiento de la red al conectar personas. Es una referencia de seguridad, **no** una identificación del ECG-SENSOR como AD8232 ni una certificación del montaje actual.

Se mantienen pendientes la identificación analógica precisa, el alcance académico D02 y la investigación científica QRS/R-R. No se cierran por una imagen legible, una compilación correcta o una FC plausible. Esta entrega termina con los cambios locales revisables, evidencias privadas conservadas y ninguna aceptación, integración o nueva campaña inferida.


## 12. Reinicio controlado: integración verificada, detector candidato no aceptable

### 12.1 Estado, auditoría previa y alcance comprobable

Al comenzar este encargo, `fix/ecg-directo-trazado-y-ruido` estaba en `1b766aa01758b7a3685e2f912016f37d31e6d076`, con índice y árbol limpios. El autor había descartado los cambios previos: ni `technicalBeatDetector.js` ni este informe estaban presentes. No se recuperaron los 18 archivos descartados en bloque. La base contiene las integraciones #141–#143 y el estimador histórico `ecgPulse.js`; no se lo considera referencia fisiológica.

Antes de editar se guardó `private/ecg-reinicio-20261028/audit-before.md` (SHA-256 `079c5ba9aa67dc0556e04a6dda5a7782d5ac1ebf5a5eb2cad8e8813819769887`), junto con auditorías de frontend, firmware/backend y detector, matriz de productores/consumidores, 384 rutas inventariadas, 252 hashes de fuentes/configuración y estructura de 133 archivos Python propios. La auditoría profunda siguió adquisición, MQTT, persistencia, ingestión, observación, FC, componentes reales, Replay y conexiones científicas; el resto científico se revisó por estructura/contrato, sin ejecutar modelos. No se afirma lectura exhaustiva de cada entrenamiento, dependencias descargadas, notebooks ejecutados, secretos, datasets o test reservado.

`acceptance-before.json` (SHA-256 `26924a70b85f531ad64cfe9e2bf21a079d09226acb4d89b8dd22b1b323fee3e5`) fijó entradas, tolerancias, denominadores y veto de promoción antes de modificar. `baseline/` conserva copia de fuentes propias sin secretos; `initial-state.json`, `versions.json`, `impact-addendum.md` y `protected-before.json` completan la procedencia. El resumen de auditoría se comunicó antes de editar código productivo. `/proc` de este entorno no acredita qué servidores del escritorio estaban activos; no se terminaron los del autor.

Versiones usadas: Node 22.23.4, React 19.2.7, Vite 8.1.3, oxlint 1.72.0, Chrome 156.0.8078.47, Python 3.12.3. Sin nuevas dependencias, código de terceros copiado o cambios de licencias.

### 12.2 Qué falló y qué se corrigió

1. **Dibujo:** `EcgMonitor` inventaba intervalos de 100 ms cuando faltaba tiempo, y un punto sin reloj podía incorporar valores futuros al autoscale. Tres regresiones fallaron antes. Ahora se omite ese punto, se rompe el tramo y se excluye del escalado. Se recupera el trazo de 1,25 px sin halo desde `private/ecg-qrs-20261028/before/`, conservando coordenadas originales; esto es presentación, no eliminación del ruido físico.
2. **Observación:** se aceptaban relojes no acreditados; una observación ausente/incompatible terminaba convertida en un array vacío y aparentaba falta de señal. `signalObservation` exige reloj observado A0 o rejilla original de referencia, estructura compatible y schema; `App` comunica un error de integración distinto de tiempo inválido, ausencia o calentamiento. No se exige índice ADC inicial cero ni se sustituye el reloj por llegada/frames. Las entregas auxiliares excluidas no alteran el estado.
3. **MQTT retenido:** `mqttClient` ignoraba el indicador de transporte `retain`. Tres regresiones fallaron antes. Ahora se descarta antes de captura, muestras WS o frescura; el hook conserva el aviso y lo retira tras recepción normal. No cambia TLS ni QoS.
4. **HMR:** en una copia privada de la aplicación real se indujo incompatibilidad cambiando únicamente el schema. Fast Refresh conservó el documento y la instancia; llegaron 400 muestras adicionales y el canvas siguió dibujando, mientras FC/RR mostraron error explícito. Recargar creó una instancia compatible y recuperó 75/800. Es una reproducción controlada del mecanismo, **no una demostración de que causó el incidente histórico**.
5. **Detector fallido:** sus políticas de rechazo interrumpen repetidamente la cadena de intervalos; la comparación vuelve a producir 0/60, 0/59 y 0/12 consultas con FC. Se diferencia del error de integración. El nuevo candidato aislado agrupa fases, pero tampoco cumple el gate (§12.4).

El texto visible es ahora **«Marcadores QRS?»**, en respuesta a la ambigüedad planteada por el autor. Significa candidato técnico, no onda Q, clase Q ni identificación certificada de R. Para FC/R-R interesa localizar eventos ventriculares y, cuando está acreditado, su pico R. Detectar un máximo positivo no basta. La etiqueta «R-R reciente» conserva la convención histórica de la UI; en esta implementación el dato es un intervalo entre candidatos, no R anatómicas validadas. Su fórmula agregada usa los tres últimos intervalos consecutivos aceptados de 300–2200 ms; el último intervalo no tiene por qué ser el recíproco de la media presentada. No se amplía ese rango para justificar colores extremos.

### 12.3 Fidelidad, filtro y adquisición

El cotejo offline de la captura propia archivada `session_019` verifica **5.266/5.266 muestras**, 275 mensajes y 275 recibos: igualdad exacta de valor, índice y tiempo entre MQTT original, CSV, normalizador e ingestión/observación productivas reconstruidas como Directo y Replay. Cero filas descartadas. `provenance-result.json` registra hashes antes/después y el digest común `cba6b0a953f35c5adaa8e28008e437f298cd3cd964b4938b6e27d07c6f48eae2`. La sesión de captura CSV no se confunde con la sesión del dispositivo. No hay un archivo WS de esa sesión que pruebe su entrega histórica completa al navegador. La igualdad acredita conservación software, no calibración ni precisión médica del sensor.

La aplicación habitual compilada también recibió una captura archivada por su recorrido Directo, con transporte simulado y recepción actual artificial, sin conexión al dispositivo: mostró FC 64,6 y último intervalo 1766 ms al final. **Es una prueba de integración, no una FC real medida ahora ni exactitud fisiológica**. Las pruebas artificiales se identifican separadamente y nunca se incorporan a capturas propias.

El filtro permanece `visual_observed_exp/1.0.0`, tau 5 ms, calentamiento 25 ms, causal e independiente de FC y ML. Su recurrencia sigue contrastada contra referencia matemática independiente en `signalObservation.test.js` (constante, escalón, impulso, seno y gaussiana). Se conserva la deformación de amplitud documentada; no se promete eliminar ruido sin cambiar morfología. No se añadió notch, inversión, interpolación, remuestreo ni otro filtro. El origen físico de ruido/artefactos sigue **NO RESUELTO**.

Las tres capturas fijadas se analizaron completas, sin nuevas conexiones humanas. Cadencia = `(n−1)·1000/(t_final−t_inicial)`, con el reloj original en ms; no mide conversiones ADC independientes:

| Captura histórica | Muestras | Duración original | Cadencia recibida | dt mediana / p95 / p99 / máximo |
|---|---:|---:|---:|---|
| Pre-Upload | 11376 | 60.026 s | 189.501 muestras/s | 5 / 7 / 10 / 12 ms |
| Post-Upload | 11403 | 59.971 s | 190.125 muestras/s | 5 / 7 / 10 / 14 ms |
| Archivo de frescura | 2309 | 12.126 s | 190.335 muestras/s | 5 / 7 / 10 / 10 ms |

No faltan índices, duplicados ni regresiones en esos tres tramos. Esto **no** elimina las pausas de adquisición ni demuestra 200 Hz físicos. Se conserva lo medido previamente; no se modificó ni recompiló/flasheó firmware en este reinicio. La fuente local no acredita identidad del binario flasheado. El core ESP8266 documenta caché de `analogRead` con WiFi; los timestamps previos a lectura tampoco acreditan conversiones independientes.

### 12.4 Comparación completa de disponibilidad y veto del candidato

Consultas predefinidas cada segundo original desde el primero, incluyendo calentamiento; 60/59/12 previstas y ejecutadas, sin seleccionar tramos favorables. Porcentaje = consultas con FC finita / consultas previstas. El tiempo con cifra es una aproximación por retención de la consulta hasta la siguiente, no seguimiento continuo ni precisión fisiológica.

| Captura | Histórico y recorrido activo | Fallido anterior | Candidato aislado | Primera FC histórica | Mayor racha sin cifra histórica | Tiempo con cifra / señal |
|---|---:|---:|---:|---:|---:|---:|
| Pre-Upload | 48/60 (80.00 %) | 0/60 | 0/60 | 3.004 s | 10.002 s | 47.020/60.026 s |
| Post-Upload | 24/59 (40.68 %) | 0/59 | 0/59 | 3.003 s | 13.997 s | 23.965/59.971 s |
| Archivo de frescura | 6/12 (50.00 %) | 0/12 | 0/12 | 7.000 s | 7.000 s | 5.126/12.126 s |

El instrumento afirma igualdad exacta de FC entre el histórico copiado y el activo sobre cada consulta completa. **No es una mejora de exactitud del histórico**. Sus máximos pueden omitir complejos invertidos, confundir ondas adicionales y cambiar al reevaluar el horizonte de diez segundos; no es un flujo de eventos finales inmutables. Información técnica declara esas limitaciones. No se incorpora un fallback del candidato.

Distribución de intervalos reconstruidos únicos del histórico (incluye rechazados, y posibles pares alternativos de ventanas solapadas; no equivale a número de latidos):

| Captura | Intervalos / aceptados por rango | Mínimo / mediana / p95 / p99 / máximo |
|---|---:|---|
| Pre-Upload | 175 / 169 | 313 / 686 / 1775 / 5101 / 9136 ms |
| Post-Upload | 118 / 115 | 306 / 659 / 1364 / 6003 / 9833 ms |
| Archivo de frescura | 21 / 18 | 366 / 675 / 2575 / 2575 / 2994 ms |

El candidato `private_adc_phase_grouping/0.1.0` permanece en `private/ecg-reinicio-20261028/candidate/`, sin imports productivos. Módulo SHA-256 `be50e9dc417813540cc4a4da810990d6ffae60d1ffd319d58d3ec7f2838f20c0`; receta SHA-256 `2edd626dd68e73989bac1145e78e349ac8776cacfcade2a188bd2004ed110b64`. Agrupa fases, usa un extremo RAW identificable, distingue tiempo del evento/disponibilidad y limita historiales. Sus 25 aserciones artificiales pasan, incluyendo polaridad, amplitud, irregularidad, fases múltiples, lotes, discontinuidades y memoria. **Una de esas aserciones conserva deliberadamente el fallo conocido de 150 frente a 75; no acredita que esté corregido.**

En las tres capturas produce 0/0/1 eventos y ningún intervalo. Su política de recuperación tras ambigüedad exige 180 ms continuos dentro de media amplitud de umbral; no se ha demostrado adecuada para estas señales. El estado AMBIGUOUS puede persistir incluso después de rearmar, por lo que no se atribuye cada consulta a un bloqueo activo sin instrumentación adicional. `comparison.json` conserva contadores completos y estados; las incidencias antiguas son solo las retenidas por el detector anterior, no contadores históricos completos.

La onda adicional del fixture mantiene su referencia independiente de 75 lpm; el histórico, el fallido y el candidato producen 150. Dos interpretaciones con ondas idénticas pueden compartir exactamente la misma entrada, de modo que ese caso no admite una garantía anatómica mediante cambios de umbral. No se cambia su etiqueta, no se fuerza una frecuencia normal ni se ajusta el algoritmo sobre las capturas. **Gates de doble conteo y utilidad real FAIL; candidato NOT_PROMOTED.**

### 12.5 Verificación actual y matriz de protección

- Estado intacto copiado: 16 pruebas de observación/hooks y build PASS; Chrome real confirmó positivo 75/800 y adverso invertido sin cifra.
- Regresiones antes de corregir: 3 FAIL de dibujo, 3 de MQTT retenido, 5 de contrato de observación; extensión de diagnóstico 2 FAIL y aviso UI retenido 1 FAIL. No se borraron expectativas para ocultarlos.
- Fuente final: **338 pruebas frontend y 13 backend PASS**, cero fallos/omisiones/cancelaciones; lint sin advertencias/errores y build PASS. El cambio posterior Q?→QRS? es editorial y quedó incluido en el build y Chrome finales.
- **19 comprobaciones registradas en Chrome real sobre build productivo**: Directo artificial 75/800, marcador, filtro/ventana/escala/tema, congelación con FC actualizada a 100/600, limpiar conservando FC, aviso retenido, scroll único, caducidad/desconexión, adversos, archivo real por Directo y Replay seek/pausa/EOF/reinicio. Se seleccionaron 0,5×/1×/2× y las regresiones de hooks recorren esas velocidades. Los casos adversos son evidencia del fallo, no éxitos de precisión.
- HMR: tres fases en Vite dev real, resultado `REPRODUCED_AND_GUARDED`, cero excepciones; incompatibilidad inducida privada, no atribución retrospectiva.
- Backend real arrancado en modo aislado: `/health` y capturas vacías correctos, MQTT desconectado, sin persistencia activa ni petición científica.
- Los primeros recorridos de Chrome se detuvieron por tres defectos del arnés (escape de cadena, toggle que desactivaba marcadores ya activos y nombre Iniciar en vez de Reanudar tras seek). Se conservan logs/resultados parciales; no se modificó el producto para acomodarlos.
- Revisión independiente final estática de productores/consumidores y diff: no detectó defecto material introducido. No sustituye las pruebas ni garantiza ausencia de fallos.

| Requisito | Inicial | Final / evidencia | Límite |
|---|---|---|---|
| Directo RAW→FC/RR→tarjeta | 75/800 positivo; negativo sin FC | 75/800 en app compilada, archivo propio por Directo; `final-browser.json` | No adquisición actual ni exactitud clínica |
| Objeto ausente/incompatible | Se ocultaba como espera | Error explícito, O01–O06 y HMR real | Causa del incidente antiguo no demostrada |
| Tiempo inválido / perfil | Reloj no acreditado aceptado | Rechazo y recuperación positivos/negativos | No inventa cadencia ni rejilla ADC |
| RAW y preparación científica | Rutas independientes | Valores originales exactos; hooks/invariancias PASS | Sin nueva inferencia o acceso a test |
| Filtro / controles / freeze / limpiar | Contratos #143 | Receta igual, FC independiente; 100/600 durante freeze | No prueba preservación clínica P/T |
| Canvas y huecos | 3 regresiones | PASS, no timestamps ficticios ni extremos futuros | Representación derivada sigue deformando amplitud |
| Retained / caducidad / desconexión | Retained aceptado | 6 regresiones backend y UI; null cuando no actual | No prueba entrega física QoS0 completa |
| Replay pausa / seek / EOF / respuestas tardías | Base identificada | Suite de hooks y Chrome final PASS | Revisión nativa 200 % no repetida |
| Candidato QRS, polaridad e intervalos | Intento fallido pierde toda FC | Fixtures protegidos; no adoptado | Doble conteo y disponibilidad real siguen FAIL |
| Continuidad y denominadores reales | Tres capturas predefinidas | 60/59/12 consultas, sin exclusiones | No referencia independiente de cada R |
| #141–#143 y ciencia histórica | Integradas en HEAD | Contratos frontend/registros protegidos conservados | No se reabren campañas científicas |
| Seguridad / aptitud clínica | Aislamiento y calibración no acreditados | Sin ensayos humanos nuevos | NO ACREDITADA |

Recursos de las ejecuciones válidas, secuenciales, CPUQuota 100 %, swap 0, sin OOM:

| Ejecución | Límite agregado | Pico | Tiempo |
|---|---:|---:|---:|
| Suites + lint/build | 512 MiB | 237.17 MiB | 49.088 s |
| Candidato artificial | 512 MiB | 50.52 MiB | 0.916 s |
| Tres capturas archivadas | 512 MiB | 50.81 MiB | 3.183 s |
| Chrome productivo final | 1536 MiB | 361.62 MiB | 17.569 s |
| Chrome + Vite HMR | 1536 MiB | 554.54 MiB | 6.367 s |
| Procedencia + backend aislado | 512 MiB | 54.85 MiB | 1.633 s |

Corrección de procedencia respecto del historial: `NODE_OPTIONS` fija heap por defecto de 256 MiB, pero `runTests.js` usa 1024 MiB por hijo. El límite global real de esta ejecución es el cgroup de 512 MiB; no se atribuyen 256 MiB a todos los procesos.

### 12.6 Inventario, conservación y reversión

Archivos productivos modificados: `backend/src/mqtt/mqttClient.js`; `frontend/src/App.jsx`; componentes `EcgMonitor.jsx`, `EcgToolbar.jsx`, `StatusPanel.jsx`, `TechnicalPanel.jsx`; `frontend/src/hooks/useEcgWebSocket.js`; `frontend/src/lib/signalObservation.js`. Pruebas modificadas: `ecgHooksIntegration.test.js`, `signalObservation.test.js`, `mitbihLibrary.test.js` (fixture declara el origen temporal que ya proporciona el lector real). Prueba nueva: `backend/test/mqttFreshness.test.js`. Este informe se recupera y amplía. **13 archivos entregables: 11 modificados y 2 nuevos.**

Se conservan `ecgPulse.js`, recetas, firmware, backend científico, checkpoints, normalizadores, configuraciones, splits y resultados. El candidato y sus fixtures quedan privados e inactivos. El historial de este informe proviene literalmente de `private/ecg-fc-revision-20261028/before/docs/architecture/ecg_directo_fidelidad_visual.md`, SHA-256 `b143f920e7fc632fa10e83f24f0370f2a51907ff5e0b7db8d5180fec0afcbdec`; no se reejecutan sus órdenes ni se modifican sus resultados.

`private/ecg-reinicio-20261028/delivery-manifest.json` registra hashes finales, evidencia, HEAD, estado y comprobación de integridad. `delivery.patch` conserva el diff tracked; `final-files/` preserva también los dos archivos nuevos. Reversión selectiva: comprobar primero que cada archivo sigue teniendo el hash final del manifiesto; si coincide, recuperar únicamente su correspondiente copia `baseline/`. Para los dos nuevos, conservar `final-files/` y retirar solo esos paths si se decide revertir. Si hay cambios posteriores, comparar y revertir fragmentos, sin sobrescribirlos. No usar reset/clean ni restaurar todos los archivos descartados.

### 12.7 Arranque y recorrido de revisión sin conectar personas

El backend `npm start` no recarga automáticamente módulos: el cambio de MQTT requiere reiniciarlo. Vite suele aplicar HMR, pero se necesita una recarga completa del navegador para crear la observación con el nuevo contrato. Esto no necesita nuevo Upload. La revisión actual se hace con capturas archivadas y ejemplos, sin pedir volver a conectar electrodos.

Para revisar en la misma aplicación aislando MQTT, detener primero **solo las terminales backend/frontend propias** mediante Ctrl+C y ejecutar, desde la raíz, en terminales distintas:

```bash
cd backend
ECG_REVIEW_DIR="$(mktemp -d /tmp/ecg-fc-review.XXXXXX)"
env -u ECG_FCN_EXECUTOR_CONFIG ECG_ISOLATED_TEST=true ECG_FCN_ARTIFICIAL_DIRECTORY="$ECG_REVIEW_DIR" npm start
```

```bash
cd frontend
npm run dev
```

No se crean autorizaciones ni operaciones al iniciar esta revisión. Abrir la URL de Vite y recargar completamente. En Replay, seleccionar captura propia archivada mediante CSV local, o el ejemplo identificado «Captura artificial · picos periódicos» ya existente. El ejemplo sirve para verificar 75/800; **no es ECG humano**. El modo aislado no lista la biblioteca privada de capturas; el archivo local sí puede elegirse. No pulsar activación/carga de modelos científicos.

Recorrido mínimo: esperar varios segundos originales; comprobar FC/RR y la explicación técnica; en RAW observar marcadores como candidatos. Pausar y alternar OFF/ON sin desplazar el instante; el derivado no habilita marcadores RAW. Cambiar 5/8/10/20 s, escala y tema; verificar FC independiente. Seek/reinicio deben reconstruir soporte y no conservar valores de otra época. EOF y pausa mantienen lectura histórica identificada; fuente ausente o tiempo inválido no deben fingir cifra. Congelar solo el dibujo en Directo se ha comprobado automáticamente con el fixture aislado; no se pide una prueba humana nueva. Zoom nativo 200 % no se repitió; la aceptación histórica no se atribuye a esta intervención. La valoración visual actual del autor sigue pendiente.

### 12.8 Dictamen separado y pendientes concretos

| Dimensión | Estado |
|---|---|
| Integración del recorrido activo | **Corregida y verificada** en los casos de software y app descritos |
| Disponibilidad del histórico | **PARCIAL**: 80 %, 40,68 %, 50 % en consultas archivadas |
| Detector nuevo | **NOT_PROMOTED**: doble conteo y 0 % de FC en capturas |
| Exactitud temporal QRS/R-R real | **NO ACREDITADA**, sin referencia independiente |
| Morfología visual | RAW conservado; derivado conocido; fidelidad diagnóstica **NO ACREDITADA** |
| Adquisición | Archivo ~189,5–190,3 muestras/s; 200 Hz físicos y conversiones independientes **NO VERIFICADOS** |
| Aptitud para pacientes/emergencias | **NO ACREDITADA** |

No se declara terminada una mejora de FC/QRS real. El impedimento material es un detector histórico con omisiones/doble conteo y un candidato que sigue sin utilidad en las capturas, sumado a falta de referencia independiente. Cambiar QRS? por R? o mostrar cifras plausibles no resuelve ese impedimento. El trabajo independiente de integración, procedencia, aislamiento y verificación queda completado.

Pendientes para avanzar: identificar el módulo analógico y su respuesta/ganancia/derivación; revisión competente del aislamiento del conjunto (el último estado comunicado incluye cargador conectado; batería tampoco certifica seguridad); plan de referencia temporal sincronizada y anotación adecuada antes de evaluar exactitud; decisión de método/perfil técnico con validación separada, sin reutilizar test ni autorizaciones consumidas. La futura finalidad sanitaria requiere además revisión con tutor, ingeniería biomédica y profesionales clínicos sobre población, funcionamiento/fallos, usabilidad, datos y marco regulatorio. No se implementan alarmas asistenciales ni se inventa certificación.

Se mantienen #136 BiLSTM FAILED/TCN COMPLETED, #137 COMPLETED, #138 INTERRUPTED, #139 FREEZE_BLOCKED/NO_REFIT, #122/G1 y D02 pendientes. C142 conserva 4/4 equivalencias y 8/8 operaciones consumidas, incluido AFIB→N. Ledger y C142 se cotejan por SHA antes/después; no se modifica presupuesto, autorización o evidencia histórica. Sin staging, commit, push, PR, merge o cierre de issues.

Texto para memoria: «Se separó la fidelidad de transporte y representación de la exactitud de detección. Se corrigieron errores reproducibles de reloj, integración y mensajes retenidos, y se verificó el recorrido completo con fixtures independientes y capturas archivadas. La conservación exacta del RAW y el funcionamiento de la interfaz no demostraron exactitud fisiológica: el candidato QRS quedó rechazado por doble conteo y falta de disponibilidad. Se conservaron resultados adversos y límites de adquisición sin fabricar muestras ni atribuir validez clínica».

Fuentes primarias contrastadas, sin incorporar código ni nuevas dependencias: [ESP8266 Core 3.1.2](https://arduino-esp8266.readthedocs.io/en/3.1.2/reference.html), [PhysioNet sobre RR y fiduciales](https://archive.physionet.org/tutorials/hrv/), [Philips PIC iX, calidad ECG y detección](https://www.documents.philips.com/assets/Instruction%20for%20Use/20250321/d80393498eb1407e8912b2a7015f378e.pdf?feed=ifu_docs_feed), [SciPy filtfilt](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.filtfilt.html), [AEMPS investigaciones clínicas](https://www.aemps.gob.es/productos-sanitarios/investigacionclinica-productossanitarios/). Se distingue frecuencia eléctrica estimada de pulso/perfusión y no se deduce diagnóstico de una cifra ausente.

## 13. Continuación verificada: eventos, intervalos y soporte de FC (28/10/2026)

### 13.1 Continuidad y alcance ejecutado

Se contrastó el estado local con `private/ecg-reinicio-20261028/delivery-manifest.json` antes de editar: coincidieron los 13 entregables, las 104 evidencias y los cinco hashes protegidos. HEAD `1b766aa01758b7a3685e2f912016f37d31e6d076`, rama `fix/ecg-directo-trazado-y-ruido`; índice vacío, 11 archivos modificados y dos nuevos al inicio. No se atribuye consulta remota. `initial-state.json`, `initial.patch` y `before/` conservan el estado local, incluidas modificaciones sin commit. La adenda previa al cambio `audit-before.md` tiene SHA-256 `4df04c26a0a8394233a718a77c873addf007a8f0c1caefeeb119987d8691459e`.

La consulta del grafo no encontró los módulos solicitados; se revisaron directamente productores y consumidores de la cadena: firmware y contrato de lotes, normalizador MQTT/capturas, WebSocket, ingestión, observación, `ecgPulse`, App, tarjeta, canvas, Replay y consumidor analítico. Se reutilizó la auditoría anterior en las partes cuyos hashes seguían vigentes. El registro privado identifica versiones: Node 22.23.4, React 19.2.7, Vite 8.1.3, oxlint 1.72.0, Python 3.12.3 y Chrome 156.0.8078.47.

Trabajo exclusivamente offline y con transporte artificial aislado. No hubo adquisición humana nueva, conexión al MQTT real, Upload, entrenamiento, inferencia científica, apertura de test reservado ni operación Git de publicación. El autor comunicó durante esta intervención que había conectado el cargador: se indicó desconectar los electrodos; no se presume que lo hiciera ni que batería equivalga a aislamiento acreditado. Esa comunicación no convierte ninguna prueba de software en ensayo humano.

El esquema de Roberto sí aparece en el historial visual suministrado: representa referencias consecutivas y la distancia temporal entre ellas. Se reproduce esa relación mediante corchetes, sin afirmar identidad anatómica de R ni reproducción gráfica exacta del dibujo.

### 13.2 Diagnóstico comprobado y cambios productivos

`ecgPulse.js` permanece idéntico: detecta máximos positivos, resuelve proximidad seleccionando un máximo y vuelve a calcular guardas sobre el horizonte retenido. Un artefacto futuro puede retirar detecciones anteriores. El caso artificial de ondas idénticas cada 400 ms conserva el doble conteo frente a una referencia declarada de 800 ms; cambiar QRS? por R? no lo corrige. Las imágenes del salto aproximado 100→49 lpm carecen de correspondencia acreditada con un tramo y reloj archivados: **incidente exacto NOT_IDENTIFIED**, sin atribuirlo a la fisiología, MQTT o una onda concreta.

Se añade `pulseEvidence.js`: encapsula la salida histórica con procedencia y revisiones explícitas; no cambia sus cifras sobre las 131 consultas completas predefinidas. `signalObservation/2.0.0` exige el trazador compatible. Una instancia anterior de HMR, un trazador ausente o una revisión obsoleta producen error explícito, no una espera ficticia. Se conserva la recuperación por recarga completa.

La observación ignora retransmisiones exactamente idénticas dentro de una fuente/época acreditada, sin refrescar antigüedad ni ingerirlas de nuevo. Un mismo índice/tiempo con amplitud contradictoria invalida el segmento; la recuperación no enlaza a través del conflicto. Sin época original acreditada, una regresión temporal sigue siendo ambigua y conserva el reinicio previsto por la ingestión. No se inventa un identificador de arranque físico. Retención de deduplicación: 4096 claves.

Se corrige la representación de indisponibilidad cuando sigue llegando señal pero el último evento ya no es reciente. Se distinguen error de integración, calidad, evento caducado, intervalo fuera de alcance y acumulación de intervalos; conexión, frescura y reloj mantienen prioridad. Las correcciones previas de retained, reloj y separación del dibujo permanecen.

### 13.3 Contrato y presentación comprobable

El evento conserva `event_id`, identidad de fuente/sesión/época/canal, índice RAW, `t_event`, `available_time_ms`, tipo, motivo, estado, versión y revisión. En el recorrido histórico el estado significa **aceptado por el algoritmo, provisional**; `available_time_ms` es la primera publicación observada de esa decisión, no una latencia clínica ni un horizonte de confirmación acreditado. No hay mutación silenciosa de un snapshot ya publicado. Se registran retiradas y expiraciones, con un máximo de 32 eventos retirados y 16 revisiones. El diagnóstico declara que no instrumenta todos los máximos internos rechazados por el algoritmo histórico.

Cada intervalo enlaza ambos IDs, tiempos originales, duración, segmento, revisión, continuidad y estado. El soporte agregado identifica exactamente tres intervalos consecutivos aceptados y sus cuatro eventos. Se comprueba:

`intervalo_ms = t_final − t_inicial`; `FC instantánea = 60000 / intervalo_ms`; `FC agregada = 60000 / media(tres intervalos)`.

Ejemplo artificial independiente: 600, 800 y 1000 ms producen FC agregada 75 lpm y última instantánea 60 lpm. No se confunden ambas operaciones. Se conserva el rango técnico 300–2200 ms, sin presentarlo como validez fisiológica universal. Un soporte incoherente no autoriza mostrar una FC calculada sin evidencia.

La app muestra **E1… y corchetes con milisegundos**, consumiendo la misma serie que la tarjeta. E1… son etiquetas visuales de la revisión actual; el ID completo se conserva en la consulta «Cómo se calcula la FC». Los intervalos fuera de alcance se distinguen con línea discontinua y texto. La tarjeta declara «Eventos provisionales · R no identificada» y «Último intervalo», evitando atribuir R-R anatómico a máximos no validados. Esto no elimina FC: hace explícito qué está midiendo el estimador disponible.

Congelar copia curva, eventos, intervalos y revisión; la leyenda identifica el trazado histórico mientras la tarjeta Directo sigue actualizándose. En Replay, pausa/EOF conservan tiempos históricos y seek/reinicio reconstruyen soporte. La vista filtrada mantiene los marcadores deshabilitados porque no se acredita su alineación con la forma derivada. El filtro visual no se usa para detectar eventos.

### 13.4 Candidato causal aislado y única iteración de corrección

Se estudiaron [Pan–Tompkins, texto original](https://people.ece.cornell.edu/land/courses/ece5030/labs/s2013/Pan_Tompkins.pdf) y [WFDB, documentación oficial](https://wfdb.readthedocs.io/en/latest/processing.html). El original usa preparación y aprendizaje específicos sobre una rejilla uniforme; las utilidades offline no prueban por sí mismas causalidad sobre tiempos ADC irregulares. No se copió código ni se añadieron dependencias. La variante privada no hereda prestaciones publicadas ni constituye una nueva ejecución de #121/G1.

`private_causal_activity_energy/0.1.0` procesa tiempos originales con constantes en ms: eliminación causal de componente lenta (80 ms), suavizado (8 ms), energía de pendiente (20 ms), umbral adaptativo y agrupación con horizonte de 160 ms. Mantiene un extremo RAW localizable, nunca automáticamente una R, y separa disponibilidad de tiempo del evento. Tiene calentamiento de 1000 ms, estados y motivos explícitos, deduplicación y límites de memoria (512 muestras, 256 eventos, 256 intervalos, 128 diagnósticos). No remuestrea, interpola ni usa filtrado bidireccional.

La v1 emitió 34/47/5 eventos en las tres capturas, pero solo 3/6/0 intervalos aceptados, sin completar ninguna cadena de tres. Rechazó por retorno RAW incompleto 105/101/27 grupos y rompió sus cadenas. Causa del código: trataba una muestra anterior como línea base y exigía volver a menos del 30 % de su excursión. No hay respaldo para que esa muestra sea isoeléctrica. Esto explica decisiones del algoritmo, no demuestra que todos los grupos rechazados fueran latidos.

Se autorizó dentro de este encargo una sola v2 privada, con receta y casos fijados antes de ejecutarla. Sustituye esa exigencia por una referencia local mediana y una guarda de actividad energética incompleta/solapada. Mantiene las expectativas anteriores y añade dos fixtures con centros conocidos y deriva lenta matemática en ambas polaridades. Parámetros nuevos de desarrollo: separación de actividad 120 ms y energía terminal creciente superior a la mitad del máximo. No son límites clínicos. Los archivos y resultados de v1 permanecen intactos.

V1: 29 + 7 aserciones artificiales PASS; v2: las mismas 36 y dos nuevas, **38 PASS**. Esas baterías incluyen una aserción que conserva el resultado adverso: su PASS significa reproducción del fallo. La evaluación separada de exactitud mantiene **FAIL / NOT_PROMOTED** en ambas versiones.

En seis familias artificiales (positivo, negativo, multifásico, alternancia, irregular y artefacto estrecho), el matching uno a uno no encontró FP/FN; error temporal y de intervalos evaluables cero en esos fixtures. En la interpretación adversa de 75 lpm: TP=8, FP=8, FN=0, sensibilidad=1, PPV=0,5, F1=2/3 y cobertura de pares consecutivos **0/7**; se siguen mostrando 150 lpm. El mismo RAW admite la referencia alternativa explícita de 150, que sí coincide. No se cambia ni elimina la referencia adversa. Error temporal cero en los TP no resuelve los intervalos separados por una falsa detección.

El evaluador adicional usa tolerancia inclusiva de 10 ms, registrada antes de ejecutarlo; no sustituye las aserciones de igualdad exacta de los fixtures periódicos. Se incluyen soporte completo, matching determinista, MAE, sesgo, percentiles y cobertura de pares en los JSON. El primer evento periódico se publica 135 ms después de su punto RAW; no se transforma ese retardo artificial en precisión clínica.

### 13.5 Comparación completa, disponibilidad y fidelidad

Se mantuvieron las tres capturas y consultas de §12: 60/59/12, con calentamiento incluido, sin exclusiones basadas en rechazos del candidato. Son datos de **desarrollo**, previamente examinados; no una evaluación independiente. Ninguna detección se usa como etiqueta verdadera.

| Captura | Duración | Histórico activo, consultas con FC | V1 | V2 | Tiempo V2 con FC / duración | Primera FC V2 | Mayor ausencia V2 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Pre-Upload | 60,026 s | 48/60 | 0/60 | 6/60 | 4,746 s / 60,026 s (7,91 %) | 35,627 s | 35,627 s |
| Post-Upload | 59,971 s | 24/59 | 0/59 | 3/59 | 3,924 s / 59,971 s (6,54 %) | 8,350 s | 30,561 s |
| Archivo de frescura | 12,126 s | 6/12 | 0/12 | 1/12 | 0,820 s / 12,126 s (6,76 %) | 5,970 s | 5,970 s |

Tiempo disponible calculado reteniendo el estado de cada muestra hasta la siguiente marca original; se publica además denominador posterior al calentamiento. Las primeras FC de esta columna se calculan por muestra, no solo por consultas de un segundo. V2 emite 103/119/25 eventos e identifica 21/34/8 intervalos fuera del rango técnico. Aumentar eventos o disponibilidad no demuestra que sean correctos. Siguen disponibilidad muy baja y el adverso conocido: **v2 permanece privada e inactiva, sin fallback automático**. No se abre una búsqueda adicional de recetas. La revisión final detectó que una cadena JSON no vacía no acreditaba por sí sola identidad. Se corrigió únicamente esa guarda: dispositivo, sesión, época y reloj deben estar identificados; una etiqueta `source_key` no sustituye esos campos. Doce regresiones adicionales elevan la batería final a **50 PASS**. La comparación posterior conserva exactamente eventos, intervalos y cifras de v2; el gate adverso continúa FAIL. La versión previa a esta guarda y sus resultados quedan respaldados.

`comparison.json`, `comparison-v2.json` y `comparison-v2-final.json` contienen distribución de intervalos, retardos, estados, resets, motivos y diagnósticos completos reconstruidos desde las emisiones acotadas. La v2 conserva 370/390/60 entradas diagnósticas. El evaluador identifica separadamente las capturas mediante época/reloj de reconstrucción: no son metadatos físicos acreditados por firmware; dispositivo/sesión originales y muestras se conservan. SHA de la comparación final: `c6c3da176581af70cf3f92e15eaef07ea860159ebd567490a010d3ea2daf74e0`. El histórico trazado produce las mismas cifras que antes en las 131 consultas, con identidad y fórmula verificadas. Las versiones fallidas previas siguen dando 0/60, 0/59 y 0/12.

Se volvió a ejecutar el cotejo de procedencia con el código final: **5.266/5.266 muestras, 275 mensajes y 275 recibos**, igualdad de amplitud/índice/tiempo MQTT→CSV→ingestión/observación Directo y Replay reconstruidas. Digest común `cba6b0a953f35c5adaa8e28008e437f298cd3cd964b4938b6e27d07c6f48eae2`. No existe archivo WS de esa sesión para certificar su entrega histórica completa al navegador. No se fabrica señal para corregir capturas.

Las cadencias originales siguen en 189,501/190,125/190,335 muestras/s, sin alcanzar una demostración de 200 conversiones físicas/s. No se cambian firmware ni timestamps. RAW y receta `visual_observed_exp/1.0.0` permanecen: tau 5 ms, calentamiento 25 ms, deformación de amplitud documentada. Las referencias matemáticas de constante/escalón/impulso/seno/gaussiana vuelven a pasar con las pruebas de observación; no se afirma conservación diagnóstica de P/T ni eliminación del origen físico del ruido.

### 13.6 Aplicación real, recursos y evidencia reproducible

Chrome real ejecutó el build productivo actual en puertos aislados, con WebSocket simulado y peticiones API bloqueadas. **16 comprobaciones registradas, cero excepciones**: tarjeta75/800, tres IDs enlazados a los extremos del canvas, corchetes y etiquetas, freeze con tarjeta100/600, controles de filtro/ventana/escala/tema, limpiar, aviso retained, caducidad, desconexión, scroll único, adversos conservados, captura archivada y Replay pausa/seek/EOF/reinicio. No se publicó ninguna muestra artificial en MQTT.

La captura archivada pasó por Directo con sus `received_at` y tiempos originales intactos; se inyectó un reloj de prueba para reproducir su recepción, sin rejuvenecer datos. Su cifra final 64,6 lpm/1766 ms es salida del histórico sobre ese archivo, **no una medición humana nueva ni exactitud verificada**. El negativo sin cifra y el adverso150/75 se registran como fallos de detección reproducidos. Se comprobó cambio de tamaño del viewport; no se atribuye revisión manual ni zoom nativo al 200 % a esta intervención.

`browser-source-provenance.json` identifica 51 fuentes/bundle; `browser-results.json` y cinco PNG privados conservan resultados. SHA del resultado Chrome `d88f410e22f49cb662d5148854bd317e6f34b0bd6420c2546a6236dd01cf86a0`. El paquete de revisión independiente contiene las tres señales completas, los primeros 12 s fijados de cada una con escala temporal, procedencia y una plantilla de anotación vacía. El visor inicial no muestra detecciones. No se envió a terceros ni se atribuyeron anotaciones al tutor.

Pruebas efectivamente ejecutadas: **357 frontend + 13 backend PASS**, cero fallos/omisiones/cancelaciones, lint sin errores/advertencias y build PASS. Una revisión posterior encontró metadata `availability` incoherente en el caso de soporte inválido, aunque la UI ya ocultaba la cifra. Se corrigió y repitieron las **32 regresiones afectadas**, lint/build y Chrome sobre el código final; no se atribuye una segunda ejecución completa a esos 32 casos. Las 50 pruebas del candidato son privadas y adicionales, no forman parte de los 357 tests de producto.

Se conservaron fallos previos de arnés JSX (fragmentos y extensión `.js.js`) y el caso de identidad de retransmisión. Se corrigieron el cargador de pruebas y la guarda real pertinente, manteniendo expectativas. El fixture sin época original conserva una regresión independiente que exige reinicio ambiguo. No se borraron pruebas ni resultados negativos de detección.

| Ejecución | Límite global | Pico | Duración |
|---|---:|---:|---:|
| 357 frontend + 13 backend, lint/build | 512 MiB | 232,83 MiB | 39,421 s |
| 32 regresiones finales, lint/build | 512 MiB | 206,60 MiB | 3,472 s |
| 50 regresiones del candidato final | 512 MiB | 56,97 MiB | 2,323 s |
| Tres capturas, candidato final | 512 MiB | 87,46 MiB | 12,195 s |
| Chrome final y build productivo | 1024 MiB | 431,39 MiB | 11,855 s |
| Procedencia 5266 muestras | 512 MiB | 43,64 MiB | 0,916 s |

Código causal final SHA-256 `e96f47604fd669733ff8a242aab33e1473afb9a110cde92643d2730c18e05a0b`; receta v2 `c6de8a22f735bcb15ad3e46681b2849f585bf45c7a0b61e818d440831f6c6cf4`; evaluación posterior a la guarda `9c60340817e3a3cfec3bdf52a10a7a8078399571bf23944aff0fa0d2026cc65e`. Estos hashes no implican aprobación del candidato.

Las ejecuciones fueron secuenciales, CPU limitada al equivalente de un núcleo, swap 0 y sin OOM. CPU: límite global 512 MiB; Chrome: 1024 MiB. Se intentó inicialmente Chrome con 1536 MiB, pero la guarda de memoria disponible impidió arrancarlo; se redujo el límite, sin relajar el margen de seguridad. El heap individual no sustituye al cgroup global. Se conservan comandos, duración, pico y eventos de memoria en cada `*-resources.json`.

### 13.7 Matriz de entrega y límites

| Obligación | Resultado de esta continuación | Estado |
|---|---|---|
| Continuidad de cambios sin commit y auditoría previa | 13 + 104 hashes concordantes; respaldo previo y mapa de consumidores | PASS |
| RAW y tiempo original | Cotejo 5266/5266; filtro y preparación científica separados | PASS limitado al tramo/recorridos |
| Eventos→intervalos→FC→canvas | IDs, revisión, soporte y fórmula; pruebas unitarias y Chrome productivo | PASS de ingeniería |
| Duplicados, conflicto, fuente/época, discontinuidad | Ingestión única cuando la identidad es acreditable; no unión ambigua | PASS en regresiones |
| Causalidad del candidato | Horizonte acotado, prefijos, artefacto futuro, lotes y memoria | PASS en fixtures |
| Provisionalidad del histórico | Retiradas explícitas y snapshots sin mutación; no instrumenta cada candidato interno | PARTIAL |
| Corrección de doble conteo y utilidad en archivo | Adverso150/75 continúa; disponibilidad V2 6,54–7,91 % | FAIL; NOT_PROMOTED |
| R anatómica y error temporal humano | Sin referencia competente en las capturas; extremo técnico no acredita R | NO ACREDITADO |
| Revisión independiente | Paquete privado fijo, sin etiquetas fabricadas ni envío | PREPARADO; anotación pendiente |
| Congelación/Replay/controles | Contratos e invariancias verificadas en los casos descritos | PASS de ingeniería |
| Aspecto final del autor / 200 % nativo | No solicitado de nuevo como prueba humana; no confirmado para estos cambios | PENDIENTE |
| Fuente real de ruido / calibración / aislamiento | No deducidos de pruebas software | NO RESUELTO / NO ACREDITADO |
| Ciencia histórica | Campañas y artefactos protegidos conservados | INTACTA |

La fidelidad software y la representación quedan verificadas dentro de sus soportes; la integración Directo se prueba con transporte artificial. La detección sigue **PARTIAL**, la localización anatómica de R no está acreditada y la aritmética de intervalos/FC no equivale a exactitud fisiológica. La morfología filtrada conserva las limitaciones ya documentadas. **Aptitud clínica NO ACREDITADA.** La actividad eléctrica no certifica pulso mecánico ni perfusión; este límite concuerda con la distinción de la [AHA 2025](https://cpr.heart.org/en/resuscitation-science/cpr-and-ecc-guidelines/adult-advanced-life-support/) entre actividad eléctrica y circulación. No se añaden alarmas asistenciales.

### 13.8 Inventario, revisión mínima y reversión

Esta continuación modifica 15 archivos respecto del respaldo local: `frontend/src/App.jsx`; componentes `EcgMonitor.jsx`, `EcgToolbar.jsx`, `StatusPanel.jsx`, `TechnicalPanel.jsx`; `frontend/src/lib/signalObservation.js`, `signalObservation.test.js`, `runTests.js`, `signalHierarchy.test.js`; `frontend/src/styles/app.css`; cuatro nuevos `pulseEvidence.js`, `pulseEvidence.test.js`, `eventPresentation.js`, `eventPresentation.test.js`; y este informe. El cambio de `signalHierarchy.test.js` se limita a preservar la extensión `.js` al cargar un import, sin cambiar expectativas.

El estado Git acumulado conserva **20 entregables: 14 modificados y 6 nuevos**, incluidos los cambios de intervenciones anteriores. MQTT, hook WebSocket, sus regresiones y el fixture MIT-BIH corregido previamente se conservan sin nuevas ediciones en esta continuación. `ecgPulse.js`, firmware, datos originales, pesos y recetas científicas no cambian. Candidatos, capturas, diagnósticos, screenshots y el paquete de anotación permanecen en `private/`, ignorado y sin archivos versionados. Índice vacío; `git diff --check` PASS. No se borran archivos locales.

Recargar completamente la aplicación para crear la observación schema2; HMR con una instancia anterior debe indicar incompatibilidad hasta recarga. No se requiere Upload. Se conserva el arranque aislado de §12.7, con frontend `npm run dev` y backend en `ECG_ISOLATED_TEST=true`; no iniciar duplicados si las terminales correspondientes ya están activas.

Revisión mínima del autor, sin conectar personas: abrir el ejemplo artificial identificado o una captura archivada mediante CSV local; activar «Eventos estimados» en RAW; contrastar E1… y corchetes con «Cómo se calcula la FC». Comprobar lectura y legibilidad de esos elementos en su Chrome habitual, incluido 200 % nativo si se desea aceptar ese tamaño. El filtro ON conserva la restricción de marcadores y no modifica la FC. Pausa/EOF son históricos. No pulsar activación de modelos científicos.

`delivery-manifest.json`, `delivery.patch`, `continuation.patch` y `final-files/` en `private/ecg-eventos-20261028/` identifican versión y evidencia. `continuation.patch` compara contra el respaldo local de esta intervención, no contra HEAD, preservando las correcciones previas. Reversión selectiva: comprobar hash final antes de recuperar exclusivamente el archivo correspondiente de `before/`; para archivos nuevos de esta continuación, conservar copia final antes de retirarlos individualmente. Si existen ediciones posteriores, revertir fragmentos revisados. No usar reset/clean ni restauraciones globales.

Requisitos posteriores concretos: anotación competente de eventos e incertidumbre en el paquete fijado; identificación documental del módulo, ganancia, respuesta y derivación; revisión del aislamiento y del protocolo antes de cualquier nuevo ensayo humano; referencia temporal sincronizada para evaluar intervalos. No hay una aceptación clínica pendiente que pueda suplirse renombrando marcas o cambiando un umbral.

Se mantienen #139 FREEZE_BLOCKED/NO_REFIT_THIS_VERSION, #122/G1 y D02 pendientes, C142 4/4 equivalencias y 8/8 operaciones consumidas con AFIB→N adverso. No se reabre #121 ni se modifica ledger, normalizador, checkpoint, split o resultados. Sin staging, commit, push, PR, merge ni cierre de issue.

Texto para memoria: «Se instrumentó una cadena trazable de muestras, eventos, intervalos y frecuencia estimada, y se verificó su representación en la aplicación productiva con transporte aislado. La comparación de un candidato causal sobre capturas completas permitió localizar un rechazo sistemático y corregir su causa, pero mantuvo baja disponibilidad y un caso adverso de doble conteo. El candidato no se incorporó al producto. La igualdad exacta de las muestras y la corrección aritmética no se presentaron como validación fisiológica».

Otras fuentes consultadas: [WFDB bxb](https://physionet.org/physiotools/wag/bxb-1.htm), para necesidad de referencia y reglas explícitas de matching; [documentación MIT-BIH](https://physionet.org/content/mitdb/1.0.0/mitdbdir/src/intro.tr), para no confundir anotación de latido con delineación de R en A0; [SciPy filtfilt](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.filtfilt.html), por su uso de ambos sentidos temporales. Consulta documental no autoriza una campaña ni acredita resultados de esta variante.
