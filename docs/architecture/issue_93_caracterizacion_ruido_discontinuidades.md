# Issue #93 — Caracterización de discontinuidades y ruido ECG

Fecha de revisión: 29/09/2026. Base: `develop`, commit `2bd2e25686fac0380ee265eae9137973ee83584a`.

`session_016` sigue siendo la referencia principal de [#84](issue_84_tolerancia_latencia.md). `session_017` es un contraste contemporáneo: se analiza por separado, sin sustituir ni concatenar la referencia. Ambas contienen pérdidas observables y una componente próxima a 50 Hz. Esta caracterización no identifica por sí sola la causa física ni modifica el sistema.

## Entradas y reproducción

El [analizador offline](../../ml/src/data/characterize_ecg_captures.py) lee, para cada sesión:

- `ml/data/real/raw/subject_001/session_0XX/captura_mqtt_original.txt`: JSON por lote MQTT.
- `ml/data/real/processed/subject_001/session_0XX/samples.csv`: muestras normalizadas.
- `ml/data/real/metadata/subject_001/session_0XX.json`: identidad y límites de captura.

Las copias locales aportadas como `session016.txt` y `session017.txt` coinciden byte a byte con sus RAW respectivos. No se copian ni versionan. Se comprueba la igualdad RAW/CSV muestra a muestra y la correspondencia con los contadores y rangos de metadata. `valid_messages` cuenta muestras normalizadas, mientras `total_lines_received` cuenta lotes. No hay líneas inválidas en estas entradas.

| Identificación | session_016, principal | session_017, contraste |
|---|---|---|
| Inicio UTC, metadata | 2026-09-07 12:29:26.782 | 2026-09-29 09:26:06.805 |
| Fin UTC, metadata | 2026-09-07 12:30:50.194 | 2026-09-29 09:29:08.685 |
| SHA-256 del RAW | `fb4a27371e0af9fb5e70986329912410fad37b4a696322c08a2958c9331c7728` | `8d2fa9008da08559df7bcb19c046736b8de4a802683fc4756eda1229a7d6bcfe` |
| Índices recibidos, extremos inclusivos | 4502–20175 | 11002–45451 |

El payload conserva `session_id=session_001`; el backend asigna la identidad de captura 016/017 a metadata y CSV. La correspondencia se establece por archivos, rangos, fechas y hashes, no por ese identificador fijo. Esta ambigüedad se trasladará al contrato común de señal del Issue #94, donde deberán diferenciarse explícitamente la identidad de captura y la identidad de sesión proporcionada por el dispositivo. No se registra un identificador de compilación del firmware: compartir configuración nominal no demuestra compartir exactamente el mismo binario.

Desde la raíz, con el entorno de ML del repositorio disponible:

```bash
.venv/bin/python -B ml/src/data/characterize_ecg_captures.py
.venv/bin/python -B -m unittest discover -s ml/tests -p 'test_*.py'
git diff --check
git status --short
```

Entorno utilizado: Python 3.12.3, NumPy 2.4.4, SciPy 1.17.1 y Matplotlib 3.10.9. El JSON registra estas versiones y hashes del script, RAW, CSV y metadata. Para reproducir con exactitud se necesitan las entradas privadas identificadas arriba; no se descargan ni se generan sustitutos.

Resultados regenerables en `ml/reports/issue_93/`, ignorados por Git:

- `metrics.json`: métricas completas de cada sesión, histogramas, segmentos y diagnósticos.
- `session_0XX_overview.png`: RAW, dt, ocupación y duración del intento previo en el reloj del dispositivo.
- `session_0XX_segments.png`: tres tramos RAW y sus periodogramas por sesión.
- `session_0XX_gaps.png`: entorno de todos los huecos, sin unir sus extremos.

Son seis figuras privadas; no se incluyen en el repositorio. El script restringe sus salidas a una subcarpeta de `ml/reports/` y no escribe sobre las entradas.

## Método y significado de las magnitudes

Se han revisado [EcgCore](../../firmware/ecg-device/lib/EcgCore/src/EcgCore.h), la [publicación del firmware](../../firmware/ecg-device/src/main.cpp) y la [captura del backend](../../backend/src/captures/captureStore.js) únicamente para interpretar los campos:

1. `time_ms` es la marca `millis()` tomada antes de la lectura ADC. No es una medida independiente del instante interno de conversión. `sample_index` avanza por lectura registrada, incluso cuando se descarta por cola llena. Una oportunidad de muestreo que no llega a ejecutarse no genera índice: contar índices omitidos no mide todas las muestras que habrían existido a 200 Hz.
2. Una discontinuidad separa índices no consecutivos o `dt > 15 ms`, siguiendo el umbral de tres periodos nominales del [visor](../../frontend/src/lib/ecgStream.js). «Continuo» significa satisfacer este criterio; no significa muestreo uniforme ni ausencia de oportunidades perdidas. El analizador rechaza desorden, duplicados o reinicios en vez de ordenar o reparar la serie.
3. Duración: `(t_última − t_primera)/1000`. Cadencia recibida: `(N−1)/duración`, coherente con #84 y con los N−1 intervalos. También se conserva `N/duración`. Ninguna de las dos demuestra la frecuencia exacta de adquisición del ADC.
4. Percentiles `lower`: elemento `floor((N−1)·p)` de la muestra ordenada, como en #84. Desviaciones poblacionales, sin corrección de grados de libertad. Todas las amplitudes son niveles ADC sin calibrar.
5. FIFO 512 y lotes de hasta 32 son valores observados. La política actual descarta muestras nuevas cuando la cola está llena. `queue_depth` y heap son fotografías previas al envío, no sus máximos/mínimos transitorios. El máximo histórico de cola es 512 desde el primer mensaje de ambas sesiones: no fecha un evento dentro de la captura.
6. `last_publish_duration_ms` describe el intento **anterior**, incluyendo serialización y llamada a publicación. El coste del lote actual solo podrá aparecer después. El primer valor puede corresponder a un intento anterior a la captura y el último intento actual puede quedar sin diagnóstico. Los máximos `max_*` son acumulados desde arranque, no máximos calculados solo sobre estas muestras recibidas.
7. `primera_muestra_del_lote.time_ms + oldest_sample_age_ms` aproxima el inicio de serialización en el reloj del dispositivo. No es hora de recepción del backend. Faltan identificadores/resultados de todos los intentos y tiempos de recepción por mensaje; la asociación entre snapshots consecutivos y un intento previo es condicionada, no una traza completa de red. La aceptación local de una publicación QoS 0 tampoco certifica recepción remota.

## Temporización: resultados separados y comparación

| Métrica | session_016 | session_017 |
|---|---:|---:|
| Muestras / lotes | 15 613 / 735 | 33 450 / 1 700 |
| Primera–última marca del dispositivo (ms) | 27 744–111 195 | 61 958–243 822 |
| Duración entre muestras (s) | 83,451 | 181,864 |
| Cadencia recibida `(N−1)/T` (muestras/s) | 187,080 | 183,923 |
| `N/T`, para explicitar la convención (muestras/s) | 187,092 | 183,929 |
| dt mínimo / mediana / p95 / p99 / máximo (ms) | 5 / 5 / 8 / 10 / 256 | 5 / 5 / 7 / 10 / 4 167 |
| dt media / desviación (ms) | 5,345 / 2,340 | 5,437 / 23,398 |
| Índices omitidos / saltos de índice | 61 / 2 | 1 000 / 3 |
| Omitidos sobre rango inclusivo de índices | 0,389 % | 2,903 % |
| Discontinuidades / segmentos continuos | 2 / 3 | 8 / 9 |
| Tramo continuo más largo (s) | 42,977 | 113,004 |
| Descartes inicial → final; incremento | 1 125 → 1 186; **61** | 391 → 1 391; **1 000** |
| Tamaño de lote mínimo / mediana / máximo | 17 / 19 / 32 | 17 / 19 / 32 |
| FIFO ocupación mínima / mediana / p95 / máxima | 17 / 19 / 276 / 495 | 17 / 19 / 29 / 480 |
| Edad de muestra más antigua, mediana / máxima (ms) | 92 / 2 798 | 92 / 7 668 |
| Intento previo, mínimo / mediana / p95 / máximo (ms) | 15 / 23 / 102 / 2 606 | 14 / 19 / 47 / 4 482 |
| Heap observado mínimo–máximo (bytes) | 3 768–5 112 | 4 440–5 112 |
| Máximo histórico de gap de adquisición (ms) | 885, constante | 887, constante |

**Contraste con #84:** se reproducen las cifras de `session_016`, incluidos 61 índices, 77/256 ms, 42,977 s, FIFO512, lote máximo32, heap y máximo de publicación. La duración de metadata es 83,412 s (017: 181,880 s): mide el intervalo de captura del backend, con otro reloj y otros bordes. No sustituye los 83,451 s (017: 181,864 s) de las marcas de las muestras. La pequeña diferencia entre `N/T` y `(N−1)/T` es de definición, no una mejora de adquisición.

Los máximos históricos de gap 885/887 ms no contradicen los huecos recibidos: incluyen lecturas descartadas y momentos anteriores a la captura. Un hueco recibido de 4 167 ms puede contener muchas lecturas cuyos índices no llegaron. No se afirma adquisición sin pérdidas ni 200 Hz efectivos.

### Todos los huecos observados

Las duraciones son distancias entre marcas de muestras recibidas, no duración exacta del bloqueo causante. El salto ADC compara extremos separados; no reconstruye lo sucedido dentro.

| Sesión | Índice anterior → siguiente | Marcas (ms) | dt (ms) | Índices omitidos | Salto entre extremos (ADC) |
|---|---|---|---:|---:|---:|
| 016 | 11426 → 11440 | 64358 → 64435 | 77 | 13 | +49 |
| 016 | 12097 → 12146 | 67962 → 68218 | 256 | 48 | −9 |
| 017 | 32438 → 32629 | 174962 → 175948 | 986 | 190 | +307 |
| 017 | 32692 → 32695 | 176272 → 176294 | 22 | 2 | −1 |
| 017 | 32790 → 33599 | 176801 → 180968 | 4 167 | 808 | +104 |
| 017 | 38155 → 38156 | 205100 → 205116 | 16 | 0 | +8 |
| 017 | 38172 → 38173 | 205200 → 205216 | 16 | 0 | −13 |
| 017 | 38189 → 38190 | 205299 → 205315 | 16 | 0 | +7 |
| 017 | 38206 → 38207 | 205399 → 205415 | 16 | 0 | +10 |
| 017 | 38940 → 38941 | 209299 → 209316 | 17 | 0 | +10 |

Los cinco últimos huecos de 017 muestran lecturas espaciadas sin índices omitidos. Los dos saltos ADC grandes de 017 son observaciones entre extremos de huecos; no prueban una discontinuidad eléctrica equivalente. En las figuras se conservan estos espacios sin interpolar.

### Descartes, acumulación y publicación

| Sesión / lote (desde 1) | Snapshots previo → actual (ms) | Aumento de descartes | FIFO previa → actual | Duración del intento previo reportada (ms) | Edad actual (ms) |
|---|---|---:|---|---:|---:|
| 016 / 326 | 61829 → 64435 | 13 | 18 → 495 | 2 606 | 2 598 |
| 016 / 347 | 66675 → 68215 | 48 | 263 → 480 | 1 539 | 2 798 |
| 017 / 1098 | 173673 → 175944 | 190 | 264 → 480 | 2 271 | 3 483 |
| 017 / 1100 | 176044 → 176282 | 2 | 467 → 480 | 238 | 3 489 |
| 017 / 1103 | 176482 → 180965 | 808 | 452 → 480 | 4 482 | 7 668 |

**OBSERVADO:** las sumas de incrementos de descartes coinciden exactamente con los índices omitidos entre los extremos recibidos (61 y 1 000). Los aumentos se notifican junto con acumulación en cola y costes elevados del intento previo; el de 238 ms sucede con una cola ya próxima a su capacidad. El heap es 5 112 bytes en los cinco snapshots de aumento de descartes.

**HIPÓTESIS:** la acumulación durante servicio prolongado de publicación y su vaciado posterior es compatible con estos datos y con la política de descarte del código. La fase WiFi/TLS concreta, los reintentos, el coste del asignador y el instante exacto en que se llena la cola no quedan aislados. Una fotografía de heap normal tampoco excluye presión transitoria o fragmentación. No se deduce que aumentar FIFO, añadir threads o cambiar RTOS sea la solución.

Las últimas fotografías aún tienen 18/19 muestras en cola. Las capturas no abarcan todo el arranque ni certifican el vaciado final. La igualdad de contadores e índices dentro del intervalo no demuestra entrega extremo a extremo sin pérdidas fuera de él.

## Tramos y análisis de amplitud/espectro

La regla se fija antes de interpretar amplitud o espectro: tres objetivos a 20 %, 50 % y 80 % del intervalo observado, con ventanas de 12 s. Para cada objetivo se elige la ventana continua no solapada cuyo centro quede más cerca; se ajusta al borde de un segmento si es necesario y se desempata por inicio más temprano. No se seleccionan por apariencia. La duración efectiva queda ligeramente por debajo de 12 s por las marcas discretas.

| Sesión / objetivo | Índices inclusivos | Marcas inicial–final (ms) | N | Duración (s) | `(N−1)/T` (muestras/s) | dt p95 / máximo (ms) |
|---|---|---|---:|---:|---:|---:|
| 016 / 20 % | 6531–8803 | 38436–50434 | 2 273 | 11,998 | 189,365 | 7 / 12 |
| 016 / 50 % | 12146–14386 | 68218–80217 | 2 241 | 11,999 | 186,682 | 7 / 14 |
| 016 / 80 % | 15932–18170 | 88507–100501 | 2 239 | 11,994 | 186,593 | 8 / 14 |
| 017 / 20 % | 16772–19048 | 92331–104326 | 2 277 | 11,995 | 189,746 | 7 / 11 |
| 017 / 50 % | 27131–29389 | 146894–158887 | 2 259 | 11,993 | 188,276 | 9 / 13 |
| 017 / 80 % | 38941–41208 | 209316–221315 | 2 268 | 11,999 | 188,932 | 8 / 14 |

Los seis tramos cumplen el criterio de continuidad. 016/50 % se desplaza tras el hueco de 256 ms y 017/80 % tras el de 17 ms; este ajuste resulta del algoritmo, no de inspeccionar el espectro. No se unen segmentos ni se inventan muestras.

### Amplitud, variabilidad lenta y límites ADC

| Sesión / objetivo | Rango ADC | Media / mediana ADC | Desviación ADC | Rango de medianas de bloques de 1 s (ADC) | Pendiente RAW (ADC/s) |
|---|---|---:|---:|---:|---:|
| 016 / 20 % | 391–601 | 515,87 / 512 | 27,81 | 9,5 | −0,024 |
| 016 / 50 % | 354–613 | 515,64 / 513 | 32,28 | 7 | −0,033 |
| 016 / 80 % | 99–590 | 515,20 / 512 | 32,13 | 4 | +0,206 |
| 017 / 20 % | 393–565 | 514,42 / 511 | 20,02 | 13 | −0,294 |
| 017 / 50 % | 386–574 | 514,95 / 511 | 22,57 | 15,5 | −0,072 |
| 017 / 80 % | 406–569 | 514,96 / 510 | 21,81 | 7 | +0,059 |

Globalmente, 016 abarca 46–627 ADC, media 515,62, mediana 512, desviación 31,02; 017 abarca 37–608 ADC, media 513,45, mediana 511, desviación 30,52. Los rangos p01–p99 son 422–581 y 430–565 ADC. Las medianas de bloques disjuntos de 1 s abarcan 505–521 y 496–521 ADC (rangos 16 y 25). Los bloques se reinician después de cada hueco y se admiten bloques finales parciales con al menos 30 muestras: es un indicador descriptivo de nivel lento, no una estimación clínica de línea base.

No hay muestras iguales a 0/1023 ni fuera del rango ADC. La repetición idéntica máxima en continuidad es de 4/5 muestras. No se observa clipping en los límites digitales; esto no excluye saturación del circuito analógico en otro nivel, artefactos o contacto deficiente. El p99 de diferencias absolutas entre muestras continuas es 46/39 ADC y el máximo 321/297 ADC: cambios rápidos que pueden contener morfología ECG y artefactos, sin poder separarlos aquí.

Las pendientes y medianas muestran variabilidad lenta, pero no aíslan deriva instrumental de respiración, contacto o variación fisiológica. La desviación de RAW tampoco es RMS de ruido: incluye el ECG. Una desviación menor en los tres tramos de 017 no demuestra mejor calidad de adquisición.

### Componente próxima a 50 Hz

Se aplica [Lomb–Scargle de SciPy](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.lombscargle.html) a los tiempos originales de cada tramo, expresados en segundos. Se resta una tendencia lineal solo para el cálculo espectral; la señal RAW se conserva. Parámetros: `normalize=True`, `floating_mean=True`, frecuencias 0,5–80 Hz en pasos de 0,05 Hz, pasadas a frecuencia angular con `2πf`. No se impone una frecuencia uniforme de 200 Hz ni se interpola.

El resultado es un **periodograma normalizado adimensional**, no una PSD en ADC²/Hz. La resolución orientativa por duración es `1/T ≈ 0,083 Hz`; un paso de rejilla de 0,05 Hz no da esa precisión física. Hay además cuantización temporal a milisegundos y posibles efectos del muestreo/aliasing que estas capturas no resuelven.

Se busca el máximo entre 48 y 52 Hz. Su prominencia local se define como `10·log10(pico / mediana del periodograma en [45,48) y (52,55] Hz)`. Es un contraste descriptivo frente a bandas vecinas, no SNR, potencia absoluta ni prueba de significación.

| Sesión / objetivo | Pico local (Hz) | Valor normalizado | Prominencia local (dB) |
|---|---:|---:|---:|
| 016 / 20 % | 50,00 | 0,01673 | 26,06 |
| 016 / 50 % | 50,00 | 0,01400 | 23,90 |
| 016 / 80 % | 50,00 | 0,02595 | 26,62 |
| 017 / 20 % | 50,05 | 0,02564 | 30,54 |
| 017 / 50 % | 50,05 | 0,01147 | 26,62 |
| 017 / 80 % | 50,00 | 0,02066 | 28,11 |

**OBSERVADO:** el pico se reproduce en los tres tramos de cada sesión, con prominencias 23,90–26,62 y 26,62–30,54 dB. La diferencia 50,00/50,05 no demuestra un cambio físico de frecuencia. **HIPÓTESIS:** es compatible con interferencia de red eléctrica. **NO OBSERVABLE:** su origen aislado, vía de acoplamiento y contribución al error de detección. No se selecciona un filtro ni un corte definitivo.

## Qué permite concluir la comparación

| Nivel | Conclusión defendible | Límite |
|---|---|---|
| OBSERVADO | Ambas tienen mediana dt=5 ms, pérdidas concordantes con descartes, acumulación, intentos largos y componente próxima a 50 Hz. | La cadencia global recibida es 187,080/183,923; no 200 Hz efectivos. |
| OBSERVADO | 017 contiene más índices omitidos, huecos recibidos más largos y cinco pausas adicionales sin pérdida de índice. | Es más larga (181,864 frente a 83,451 s); no es un ensayo controlado de rendimiento. |
| HIPÓTESIS | El servicio prolongado de publicación y el vaciado de cola pueden contribuir a las discontinuidades; la componente espectral puede corresponder a interferencia eléctrica. | No están aislados WiFi/TLS, memoria, planificación, alimentación ni electrodos. |
| NO OBSERVABLE | Frecuencia exacta de conversión ADC, pérdidas de oportunidades nunca leídas, latencia extremo a extremo, estados transitorios de heap y causa física del ruido. | Faltan instrumentación temporal completa y condiciones experimentales registradas. |

No hay registro comparable de postura, contacto, entorno, alimentación o estado de red. Por tanto, no se presenta 017 como mejora, regresión demostrada ni validación de una solución. La señal propia carece de ground truth clínico; estos cálculos no confirman ritmos o arritmias y no evalúan clínicamente los marcadores del visor.

## Próximas medidas para Sprint 8, por prioridad

Estas cuatro acciones son propuestas acotadas; no se implementan en #93. Antes de comparar cambios, registrar compilación/configuración, duración, postura/contacto, alimentación y condiciones de red. Utilizar al menos tres repeticiones de igual duración por condición; separar las pruebas técnicas con señal de referencia de las observaciones del ECG propio.

| Prioridad | Evidencia e hipótesis | Medición/cambio propuesto | Métrica y comparación | Criterio de aceptación para continuar |
|---|---|---|---|---|
| 1. Localizar las esperas | Los cinco aumentos de descartes coinciden con acumulación e intentos previos de 238–4 482 ms. Hipótesis: el servicio de publicación interfiere con la adquisición/vaciado. | Instrumentación mínima de intentos: ID, inicio/fin, resultado, lecturas y descartes, cola, heap mínimo y mayor bloque libre; tiempos de recepción correlacionables. Separar serialización de llamada de red. Mantener FIFO512 y algoritmo actual. | Actual frente a instrumentado, con igual entrada y patrón de red; dt p95/p99, índices, descartes, edad, duración por fase y memoria. | Cada pérdida inducida queda localizada en una fase o explícitamente indeterminada. Concuerdan índices/contadores. No se acepta instrumentación que eleve p95 de dt más de 1 ms o aumente descartes en las repeticiones de control. La tolerancia de 1 ms se adopta como criterio técnico conservador ligado a la resolución temporal de `millis()` empleada en la instrumentación; no constituye un umbral clínico ni fisiológico. |
| 2. Ensayar una mejora limitada, condicionada a 1 | En ambas sesiones hay cola acumulada y edad máxima de 2,798/7,668 s. Hipótesis: parte de la acumulación puede evitarse cambiando un coste o política concretos identificados en 1. | Elegir **una** modificación mínima después de medir la fase responsable; considerar el vaciado o trabajo por iteración solo si la evidencia lo respalda. No presuponer mayor FIFO, threads o RTOS. | Baseline instrumentado frente a una variante, misma carga y secuencia de esperas reproducida; fracción de índices omitidos, p99 dt, edad máxima, heap mínimo y reinicios. | Continuar si reduce descartes y edad máxima en las tres repeticiones emparejadas, sin empeorar p99 dt ni provocar reinicios o agotamiento de memoria. Si no, documentar el resultado y conservar baseline. No exigir ni proclamar pérdida cero. |
| 3. Aislar la componente próxima a 50 Hz | Hay un pico en 6/6 tramos. Hipótesis: acoplamiento del entorno/alimentación/contacto. | Variar una sola condición registrada por vez, con duración y posición comparables; repetir exactamente la selección temporal y el periodograma. Conservar siempre RAW. | Control frente a condición alternativa; prominencia y valor normalizado próximos a 50 Hz, rango ADC, clipping, dt y pérdidas. | Considerar la condición explicativa si la reducción de prominencia excede la variabilidad entre repeticiones del control y se repite en las tres parejas, sin nuevas pérdidas/clipping. Un resultado nulo no descarta el origen eléctrico; no habilita por sí solo un notch definitivo. |
| 4. Evaluar si un procesamiento aporta utilidad | Variabilidad lenta de 16/25 ADC y cambios rápidos mezclan ECG y artefactos. Hipótesis: procesar puede mejorar legibilidad, pero también deformar información útil. | Estudio offline RAW frente a candidato justificado tras 3; preservar huecos y probar causalidad/retardo adecuados al futuro directo. Emplear referencias anotadas del conjunto de desarrollo para medir distorsión y, cuando exista el baseline de ritmos, efecto en clasificación. | Mismos registros/ventanas/split: legibilidad documentada, retardo, eventos anotados conservados, errores y macro-F1 de desarrollo cuando esté disponible. ECG propio solo como contraste cualitativo. | Antes de elegir filtro, fijar tolerancias con referencias de desarrollo y exigir mejora de la componente objetivo sin perder eventos anotados ni empeorar la métrica primaria del baseline. Si falta evidencia, mantener RAW y aplazar la decisión. No usar test para decidir parámetros. |

La instrumentación de 1 precede a 2; 3 puede hacerse en paralelo. La parte de clasificación de 4 depende del dataset y baseline de desarrollo de Sprint 8. El presente informe no añade procesamiento al dispositivo ni al visor y mantiene intactos #85 y el protocolo de #92.

## Validación y cierre local

Las pruebas sintéticas del analizador cubren distinción entre huecos y pérdidas de índice, reinicios/duplicados, cuantiles, selección determinista sin solapamiento, duración insuficiente, recuperación de frecuencia conocida con tiempos irregulares, señal constante, coste del intento previo y discrepancias RAW/CSV/metadata. No incorporan muestras privadas.

Resultados de cierre: **53 pruebas ML correctas**, incluidas las nueve nuevas; una segunda ejecución produce `metrics.json` y los seis PNG **idénticos byte a byte**. Se verifican **198 archivos previos sin cambios**, incluidos archivos versionados, capturas, artefactos de #85 y documentos personales de contexto. La comprobación de espacios de Git incluye los tres archivos nuevos mediante `--no-index`, porque `git diff --check` por sí solo no inspecciona archivos sin seguimiento. No hay errores de formato ni credenciales detectadas en los entregables.

Solo se proponen para Git este informe, el analizador y sus pruebas. Los RAW, CSV, metadata y siete resultados privados permanecen ignorados. No se realizan commit, push, PR ni cierre remoto.
