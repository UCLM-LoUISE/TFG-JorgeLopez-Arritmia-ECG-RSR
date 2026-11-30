# E5-C · Auditoría de adquisición y admisión del criterio de expertos

Este documento conserva la auditoría y el flujo de admisión anteriores a la
[decisión E5-D B](e5d_decision_final.md). Las menciones a requisitos en la tarjeta
describen aquella interfaz: actualmente la tarjeta operativa solo aparece en
MIT-BIH. Los resultados, metadatos y recibos históricos siguientes se conservan.

Fecha: 10/11/2026. Revisión local de código, contratos, metadatos y recibos existentes. No se ha conectado MQTT físico, adquirido una señal nueva, abierto el test reservado, cargado checkpoints ni ejecutado modelos entrenados.

El criterio conserva cuatro bloques —V3, C2, FCN y TCN— y seis checkpoints. **La fuente actualmente acreditada para ejecutar el criterio completo sigue siendo MIT-BIH original, MLII/mV, 360 Hz y ventanas completas de 10 s cada 10 s.** Las capturas A0/ADC y Directo permiten comprobar adquisición y continuidad, pero sus metadatos actuales no justifican la conversión física necesaria para los cuatro expertos. No se sustituye esta carencia por una predicción N, una normalización arbitraria ni una reducción del comité.

## Evidencia de adquisición

| Elemento | Comprobación local | Consecuencia |
|---|---|---|
| Hardware y electrodos | El montaje documenta tres electrodos R/L/F, un módulo ECG-SENSOR, una salida y entrada A0 en ESP8266/Wemos D1; la derivación permanece `unknown` | Tres electrodos no acreditan tres canales ni equivalencia con MLII |
| Valores ADC | `analogRead(A0)` devuelve cuentas; el contrato admite 0–1023 | Se conserva el rango digital nominal de 10 bits; no se ha medido resolución efectiva/ENOB |
| Referencia, ganancia y offset | No hay un certificado de calibración, referencia ADC medida, transferencia de la placa/módulo, ganancia analógica ni offset físico asociados a las capturas auditadas | No puede establecerse una conversión verificada ADC→mV. No se asumen 3,3 V, 1 V, una ganancia típica ni offset 512 |
| Polaridad y derivación | El firmware transmite `lead: unknown`; no existe una correspondencia de polaridad/derivación acreditada por captura | No se invierte automáticamente el ECG ni se renombra A0 como MLII |
| Frecuencia nominal | El firmware fija 5 ms como objetivo, 200 Hz, y permite una lectura por vencimiento sin recuperar oportunidades pasadas | El nominal no demuestra uniformidad ni 200 conversiones independientes/s |
| Marcas e índices | `millis()` se obtiene antes de `analogRead`; `sample_index` aumenta por lectura registrada, también si la FIFO rechaza esa lectura | Tiempo de lectura observado y tiempo interno de conversión son conceptos distintos; no sustituirlos por llegada WebSocket o frames |
| Transporte | FIFO 512, lotes hasta 32, descarte de nuevas lecturas al llenarse; payload con cuentas, índices, tiempos y diagnósticos | Deben conservarse gaps, reinicios y descartes; la entrega no garantiza una señal continua |
| CSV | Guarda identidad, source/lead, índice, time_ms/time_s, nominal, intervalo de publicación y value | El CSV no añade por sí mismo calibración, polaridad ni etiquetas clínicas |

Evidencias de código:

- [Montaje documentado](../../firmware/ecg-device/README.md#configuración-física), líneas 51–73; [adquisición](../../firmware/ecg-device/README.md#adquisición-analógica), líneas 177–194.
- [Lectura y reloj del firmware](../../firmware/ecg-device/src/main.cpp), líneas 560–575.
- [Temporización, FIFO y JSON](../../firmware/ecg-device/lib/EcgCore/src/EcgCore.h), líneas 15–29, 71–100 y 148–182.
- [Persistencia CSV y metadatos](../../backend/src/captures/captureStore.js), líneas 4–18, 136–150 y 203–216.

Se inspeccionaron **28 archivos de metadatos de captura**, sin abrir sus señales: todos declaran A0 y `lead: unknown`; 26 declaran nominal 200 Hz, uno 100 Hz y uno no informa nominal. Ninguno incluye campos de calibración física en su objeto `device`. Los hashes, rutas y campos exactos quedan en el recibo privado `capture-metadata-audit.json`; este inventario técnico incluye capturas y pruebas de humo, no representa 28 participantes ni 28 ECG clínicos.

La [evaluación física archivada de instrumentación](../architecture/issue_108_instrumentacion_diagnostico_adquisicion.md#114-capturas-y-gate-físico), líneas 473–494, informa cadencias de marcas de **181,082 a 189,402 muestras/s** en seis capturas. Son resultados históricos, no mediciones repetidas en esta entrega ni frecuencia exacta de conversión. El gate de esa evaluación se refiere a p95/descartes predeclarados, no a igualdad de frecuencias.

La [caracterización archivada de ruido](../architecture/issue_93_caracterizacion_ruido_discontinuidades.md), líneas 50–53, 89–102 y 135–178, conserva huecos y saltos de índice. No observar 0/1023 en aquellas capturas no excluye saturación analógica a otro nivel. La componente espectral próxima a 50 Hz y cambios rápidos no separan automáticamente fisiología de artefactos. Ninguna de estas observaciones acredita una etiqueta N por ventana.

## Contrato de cada experto

Todos los bloques del criterio reciben la misma ventana física original MLII/mV: 3.600 muestras consecutivas, soporte semiabierto de 10 s, rejilla original 360 Hz y salida binaria ordenada **N=0, AFIB=1**. Cada uno conserva su preparación y regla nativa. El worker valida los hashes de política, metadatos y checkpoints antes de usarlos; la auditoría actual no deserializa pesos.

| Bloque | Modelo/checkpoints | Preparación de entrada y parámetros | Regla nativa |
|---|---|---|---|
| V3 | Tres OwnRhythmNet C1, semillas 42/43/44; 54.634 parámetros por red | Butterworth de orden 2, paso bajo 40 Hz, causal, estado inicial por ventana; media/desviación poblacional de esa ventana en float64; tensor float32 `(1,3600,1)`; BatchNorm aprendida en evaluación | Media mediante `math.fsum` de los tres scores AFIB; AFIB si es estrictamente mayor que `0.21533401574318606`; empate N |
| C2 | OwnRhythmNet C2, semilla 42; 54.634 parámetros; convoluciones dilatadas | Misma preparación explícita por ventana que C1, pero checkpoint y arquitectura C2 propios; BatchNorm aprendida en evaluación | Argmax de logits; empate N. No hereda el umbral V3 |
| FCN | FCN semilla 42, checkpoint de época 14; 264.962 parámetros | Z-score **global aprendido exclusivamente en train**, con los dos escalares archivados; no se reajustan a cada captura/ventana; salida float32 `(1,3600,1)` | Argmax de logits; empate N; sin calibrador añadido |
| TCN | TCN archivada, 10 bloques, 32 canales, kernel 3, dilataciones causales | **Identidad en mV**, conversión float32 `(1,3600,1)`; no tiene normalización externa de amplitud ni BatchNorm | Argmax de logits; empate N; promedio temporal al cerrar la ventana |

Referencias: [worker E5-C](../../ml/src/rhythm/e5c_worker.py), líneas 96–162, 209–285 y 302–324; [preparación Own](../../ml/src/rhythm/own_preparation.py), líneas 48–73, 109–167; [arquitectura C1/C2](../../ml/src/rhythm/own_model.py), líneas 14–45 y 80–114; [normalizador FCN](../../ml/src/rhythm/fcn_model.py), líneas 94–158; [TCN](../../ml/src/rhythm/sequence_models.py), líneas 106–167.

La FCN conserva `mu = -0.40324062358276647`, `sigma = 0.4438291238219716`, calculados originalmente con 4.165 ventanas de entrenamiento. Introducir cuentas centradas aproximadamente en 512 en esa fórmula cambiaría radicalmente el dominio numérico. La TCN recibe mV directamente: tampoco admite que se reemplace su entrada por un z-score que no usó en entrenamiento.

El z-score por ventana de C1/C2 atenúa transformaciones afines de escala positiva y offset; **no resuelve una derivación diferente, inversión, clipping, ruido o un reloj incorrecto**. Invertir la señal invierte el tensor preparado y no garantiza la misma decisión de una CNN. No existe una prueba de invariancia de los cuatro modelos entrenados ante esas transformaciones en esta auditoría.

Se hicieron siete comprobaciones deterministas con una mezcla sinusoidal artificial, sin modelos: preparación Own para referencia/ADC, conservación RAW, efecto de escala/offset e inversión y formas. Se ejecutaron las funciones de preparación Own; para FCN/TCN se inspeccionaron sus ecuaciones. El primer intento de importar el módulo FCN falló por ausencia de `torch` en `.venv`; se conservó el fallo y no se instaló nada ni se presentó el cálculo de su ecuación como ejecución de producción. El recibo `preparation-math-audit.json` distingue esos niveles. Son controles matemáticos auxiliares, no una campaña de eficacia ni casos adicionales de las suites frontend/backend.

La preparación ADC existente de V3 interpola entre observaciones realmente consecutivas hacia una rejilla derivada de 360 Hz, rechaza discontinuidades mayores de 15 ms, índices omitidos, saturación digital suficiente y extremos no sustentados. Conserva `raw_unit: ADC_count`, `raw_lead: unknown` y su cadencia observada. Esa ruta experimental de V3 **no produce mV ni valida FCN/TCN**. Véase [prepare_adc](../../ml/src/rhythm/own_preparation.py), líneas 170–270.

## Cadena original y fronteras de confianza

[ecgIngestion](../../frontend/src/lib/ecgIngestion.js), líneas 75–172, distingue tiempo original, identidad de fuente/captura/dispositivo, reloj y época, canal y unidad; conserva representación RAW. La época local observada no acredita un reinicio físico. El parser puede reconstruir una línea temporal para visualizar un CSV incompleto, pero el adaptador analítico retiene la falta de tiempo original; los tiempos generados/ajustados no adquieren validez científica por hacer reproducible el dibujo.

El [worker E5-C](../../ml/src/rhythm/e5c_worker.py), líneas 124–162, consulta la autoridad de lectura, comprueba registro/grupo/split y hashes, decodifica copias verificadas de `.hea/.dat` con `physical=True` y compara exactamente las amplitudes recibidas con el original. No lee `.atr` ni etiquetas para predecir. Cambiar `unit` a `mV`, `lead` a `MLII` o copiar un identificador en un CSV no satisface esa autoridad.

Los cuatro expertos son obligatorios. [combine_votes](../../ml/src/rhythm/e5c_committee.py), líneas 74–92, conserva los pesos y devuelve una decisión no concluyente si falta alguno; no redistribuye su peso. Los pesos operativos permanecen V3 `0.3414446023156539`, C2 `0.2877652276579832`, FCN `0.13728699366926667`, TCN `0.23350317635709628`. La política MIT-BIH no acredita un dominio nuevo por reutilizar el mismo nombre visible «Criterio de expertos».

## Matriz de compatibilidad comprobada

| Fuente | Entrada física acreditada | Adaptación y admisión | Inferencia real en esta revisión | Limitación |
|---|---|---|---|---|
| MIT-BIH original autorizado, MLII/mV/360 Hz | Cabecera, canal y amplitudes originales contrastados por la ruta existente | Ruta original 10/10; controles de identidad, autoridad, continuidad y ventana | Ninguna nueva. Se conservan los recibos reales anteriores | Desarrollo autorizado; no test independiente ni validación clínica |
| Capturas/CSV A0 existentes | Cuentas ADC y marcas/índices según cada archivo; derivación/calibración no acreditadas | Admisión condicionada; no convertir cuentas en mV ni ejecutar el comité completo | No | Falta transferencia ADC→mV verificada, derivación/polaridad y política de preparación/admisión específica para los cuatro expertos |
| Directo A0 | Contrato de transmisión documentado; hardware no ensayado en esta revisión | Recepción y productor analítico independientes de la disponibilidad del criterio; admisión condicionada | No | Mismas carencias físicas y científicas; sin muestras tampoco se acredita ventana completa |
| CSV que solo declara MLII/mV/360 Hz | No acreditada por la declaración del archivo | Debe rechazarse mientras no haya procedencia y política autorizada verificables | No | Los metadatos autoafirmados no equivalen a una fuente MIT-BIH canónica ni autorizan otro dominio |

Una ruta condicionada permite identificar la fuente, comprobar requisitos y devolver razones concretas de bloqueo. **No constituye un conversor ADC→mV operativo ni una inferencia ADC del comité**. Los contratos científicos anteriores no se relajan.

## Adaptador condicionado implementado

[expertSourceAdmission.js](../../backend/src/research/expertSourceAdmission.js) incorpora `expert-source-admission/1.0.0`, con dos operaciones de inspección:

- `POST /api/research/expert-criterion/source-readiness`, cuerpo `{source}`: verifica un descriptor acotado y campos permitidos. En MIT-BIH reutiliza la autoridad y `normalizeScope` originales; no abre señal ni prepara el worker. En CSV/Directo informa por separado de identidad/reloj, calibración ADC→mV, derivación, polaridad, cadencia observada y política de dominio pendientes. Un `calibration_ref` aportado por el cliente no levanta el bloqueo.
- `POST /api/research/expert-criterion/source-window-inspection`, cuerpo `{source, window}`: inspecciona un soporte RAW A0/ADC completo de 10 s y paso 10 s, identidad de fuente/época/reloj/canal/ejecución, coincidencia de valores X con muestras, índices consecutivos, marcas originales, continuidad, bordes, cuentas enteras 0–1023, presencia de raíles y señal constante. Devuelve la cadencia observada; no la confunde con la frecuencia física de conversión.

La inspección técnica reutiliza el límite de discontinuidad **>20 ms** del consumidor `device_observed_200_v1`. La preparación particular de V3 conserva su límite **>15 ms**: superar la inspección no implica superar la preparación V3 ni admisión de FCN/TCN. La inspección no transforma, no interpola, no remuestrea y devuelve `model_input: null`, `inference_executed: false`. Un soporte coherente queda `consistent_unvalidated`; una entrada defectuosa queda `rejected`, nunca N. La evaluación de ruido está expresamente `not_assessed`: no se promete una medida de calidad fisiológica que no existe.

La interfaz obtiene los metadatos de unidad, canal y reloj de una envolvente
analítica original válida, no del buffer visual. Conserva únicamente ese
snapshot mínimo y lo usa si fuente, época, reloj, canal y ejecución coinciden
con el productor actual; tras reset no reutiliza una envolvente antigua. La
consulta de disponibilidad transmite el descriptor acotado, sin valores RAW.
Las regresiones importan `createEcgIngestion` y el parser CSV reales con datos
artificiales; el navegador contrasta el mismo recorrido para CSV y WebSocket
local. Esta corrección evita diagnósticos falsos de unidad/reloj ausentes sin
levantar ninguno de los cinco bloqueos físicos/de política del dispositivo.

Esta ruta no crea sesiones del modelo, no reescribe recibos científicos y no consume presupuesto. Una futura ruta de inferencia de dispositivo seguirá requiriendo la calibración, procedencia, política y evaluación descritas abajo. La interfaz conserva un único concepto «Criterio de expertos» y muestra los requisitos pendientes según la fuente.

## Requisitos para una habilitación futura

1. Acreditar la versión de hardware/firmware y una transferencia de cuentas a amplitud física: referencia efectiva, escala de entrada de placa/módulo, ganancia, offset, incertidumbre y rango útil. Vincular esa evidencia a la captura/dispositivo mediante identificador y hash verificables. No aceptar una etiqueta de calibración aportada libremente por el cliente como prueba suficiente.
2. Documentar colocación de electrodos, señal diferencial obtenida y polaridad. Justificar su relación con la derivación del entrenamiento; si es otro dominio, conservar ese hecho y evaluarlo expresamente.
3. Congelar reglas de tiempo y calidad para ventanas completas de 10 s cada 10 s: índices/marcas reales, jitter, huecos, reinicios, cambio de frecuencia, clipping/constancia, muestras ausentes y límites de remuestreo. No rellenar huecos ni convertir frecuencia nominal en observada.
4. Versionar y autorizar cada preparación, demostrar su paridad matemática cuando corresponda y verificar orden de clases, checkpoints y resultado nativo para V3, C2, FCN y TCN. No cambiar pesos ni omitir expertos para conseguir una salida.
5. Prerregistrar cualquier ejecución con pesos entrenados: datos autorizados, presupuesto independiente, criterios de aceptación y recibos. Esta auditoría no consume automáticamente las 75 invocaciones restantes de E5-C.
6. Evaluar generalización con referencia independiente del dispositivo, incluidas ventanas AFIB y errores/no disponibilidad. Capturas sin AFIB conocida no permiten estimar sensibilidad AFIB ni asignar N a cada ventana. Compatibilidad técnica y paridad matemática no equivalen a eficacia o validación clínica.

## Conservación y alcance verificable

El recibo privado `private/e5c-ux-criterio-expertos/refinement-20261110-03/science/acquisition-audit-preservation.json` verificó el inventario científico previo de 1.038 archivos. En el instante auditado, 1.036 hashes coincidían; las dos diferencias eran `expertCriterionRouter.js` y `expertCriterionService.js`, editados para la admisión autorizada en esta entrega. No se afirma que todo el código permanezca idéntico: los cambios permitidos del servicio deben revisarse con el diff final. Los checkpoints, preparación científica, política, resultados y ledger del inventario permanecían intactos.

Ledger leído en modo de solo lectura: **225 invocaciones reservadas, 225 realizadas, techo 300; 22 operaciones COMPLETED y ninguna pendiente**. SHA-256 antes/después: `693760f5dda490f2d5ad45644f732cb6fd8d8327ccc01401945e7bc153cb3792`. Inferencias entrenadas nuevas: **0**. La comprobación de hashes no carga modelos ni inspecciona señales del test reservado.

Se mantienen FC/R-R y eventos estimados; los colores de FC no se utilizan como clasificador de ritmo. Los votos, pesos y contribuciones explican la decisión matemática. No se habilitan mapas clínicos ni atribuciones de señal: el piloto previo de Integrated Gradients no superó sus controles y la revisión experta clínica continúa pendiente.
