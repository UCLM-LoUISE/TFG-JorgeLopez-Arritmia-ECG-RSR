# Issue #84: tolerancia a esperas prolongadas de red

Estado: **`session_016` aceptada como validación física final de #84; FIFO512 fijada y limitación abierta ante bloqueos acumulados**. Revisión del 2026-09-07. No se requieren nuevas optimizaciones para este cierre. Este documento registra el trabajo que puede aplazarse. No se ha creado ni cerrado una issue de GitHub desde este ensayo.

## Problema medido

`session_014`, con CPU a 160 MHz y FIFO de 256 lecturas, conserva 13932 muestras en 75,747 s de señal (183,915 recibidas/s). Los pares de índices consecutivos tienen intervalos de 5–13 ms y el mayor segmento continuo dura 37,987 s. La adquisición cooperativa elimina los cortes periódicos cortos observados antes.

Persisten siete saltos que omiten 295 índices. Coinciden exactamente con el incremento de `dropped_samples` de 1998 a 2293. Seis intentos de publicación duran más de un segundo y el máximo es 1488 ms. Una FIFO inicialmente vacía de 256 cubre sólo 1,28 s a 200 Hz; además, el lote en vuelo ocupa entradas hasta que `publish()` retorna. No hay evidencia de pérdidas adicionales al overflow contabilizado dentro de esta captura.

## Ensayo acotado

- Aumentar FIFO de 256 a 512 lecturas: 6144 bytes para sus entradas, incremento de 3072 bytes.
- Mantener lotes de hasta 32 y cadencia de 100 ms desde inicio del envío para limitar el trabajo por publicación. Los diagnósticos amplían en 150 bytes la cota de cabecera; habrá que comprobar también su efecto sobre los intervalos de adquisición. Se conserva adquisición cooperativa y CPU de 160 MHz.
- Añadir `queue_capacity`, `queue_depth`, `queue_high_watermark`, `free_heap_bytes` y `oldest_sample_age_ms` al RAW MQTT. El [contrato](formato_muestras_ecg.md#memoria-y-tamaño-máximo) detalla las cotas; la tabla anterior a esa sección define los diagnósticos.
- Mantener descarte explícito de lecturas nuevas cuando se llena la cola y retirada únicamente tras aceptación local de PubSubClient. No se cambia QoS 0 ni su garantía de entrega.

La cobertura nominal desde vacío pasa a 2,56 s. Con un lote de 32 ya pendiente quedan 480 espacios, unos 2,4 s a 200 Hz. Para ocupación `q`, el margen aproximado es `(512-q)/200` segundos. Ninguna capacidad finita resuelve un enlace cuyo caudal sostenido sea inferior a la adquisición.

Una cola mayor puede conservar más muestras a costa de mayor retraso durante la recuperación. `oldest_sample_age_ms` permite observarlo: debe disminuir cuando la red se recupera. El visor conserva sus tiempos y sus reglas de discontinuidad.

## Memoria y pruebas

La compilación `d1_mini` resulta correcta: RAM estática 38976/81920 (47,6 %), frente a 35636 antes; incremento total de 3340 bytes contando diagnósticos y buffers. Flash 397539/1044464. MQTT reserva 2560 bytes y el payload C 2506; TLS conserva RX 16384 y TX 4096. No se reduce la recepción TLS ni se altera la validación del certificado.

La memoria dinámica libre **no puede deducirse del porcentaje de compilación**. `ESP.getFreeHeap()` se consulta antes de serializar, fuera de adquisición. El core 3.1.2 usa su consulta ligera de bloques libres; no se introduce una reserva por lectura. Véanse la [API oficial](https://arduino-esp8266.readthedocs.io/en/3.1.2/reference.html#esp-specific-apis) y la [implementación del core](https://github.com/esp8266/Arduino/blob/3.1.2/cores/esp8266/umm_malloc/umm_local.c). No mide el mínimo transitorio de memoria ni el mayor bloque contiguo.

| Verificación | Resultado |
|---|---|
| Host C++ con ASan/UBSan: bloqueo de 1500 ms, seis envíos de 100 ms y bloqueo de 1050 ms | Sin descartes; máximo de 438 entradas; drenaje posterior hasta 20 |
| Fallo local durante 1500 ms y posteriores reintentos | Conserva todas las lecturas, en orden, y drena la cola |
| Bloqueo de 3000 ms empezando con 20 pendientes | 108 descartes explícitos; demuestra el límite restante |
| Rollover, reentrada, truncado y payload máximo con diagnósticos | Correctos |
| Backend: preservación RAW, normalización y CSV histórico | 5 tests correctos |
| Frontend: lotes con nuevos campos, continuidad, guardas de pulso y Replay | 21 tests, lint y build correctos tras la revisión de `session_015` |
| Python con `.venv`: capturas y reproducibilidad | 7 tests correctos |

Las esperas de las pruebas son simuladas, con oportunidades de adquisición cada 5 ms. No reconstruyen muestras perdidas del RAW ni garantizan la temporización física. Los datos de `session_014` y `session_015` permanecen intactos.

## Resultado físico: session_015

La captura confirma `queue_capacity = 512` en los 589 mensajes. No hay JSON inválidos; las 13001 filas de CSV coinciden exactamente en índice, tiempo y ADC con las muestras del TXT. La revisión de firmware no identifica una retirada incorrecta de pendientes ni una sobrescritura silenciosa.

| Medida sobre la captura | Resultado |
|---|---:|
| Duración entre primera y última muestra | 79,345 s |
| Frecuencia global recibida | 163,841 Hz |
| dt mediano / p95 / p99 | 5 / 8 / 11 ms |
| Intervalos >15 / >20 / >50 / >100 ms | 12 / 10 / 9 / 7 |
| Mayor hueco temporal | 3287 ms |
| Mayor segmento continuo según el visor | 39,716 s |
| Saltos de índice | 10 |
| Índices ausentes / incremento de descartes | 1871 / 1871 |
| `dropped_samples` inicial → final | 1258 → 3129 |
| Profundidad de cola mediana / máxima antes de serializar | 19 / 481 |
| Máxima ocupación desde arranque | 512 |
| Heap libre observado mínimo / mediano / máximo | 3768 / 5112 / 5112 bytes |
| Edad de la muestra más antigua mediana / máxima | 92 / 10743 ms |
| Duración de publicación mediana / máxima | 40 / 3597 ms |

Los percentiles usan los valores ordenados en posición `floor((N-1)*p)`. La frecuencia es `(N-1)*1000/(t_final-t_inicial)`. Hay 14872 índices en el rango adquirido observado y 13001 recibidos: falta un **12,581 %** del rango. Dos cortes de 16 ms no omiten índices; los otros diez saltos explican los 1871 descartes. Índices y tiempos no muestran reinicio dentro del registro.

La ampliación sí absorbe bloqueos aislados: tras envíos de 1645, 1299, 1512 y 2157 ms, las profundidades observadas siguientes son 356, 251, 292 y 419, sin incremento inmediato de descartes. Varias exceden la capacidad anterior de 256. Pero un segundo bloqueo de 2154 ms empezando con 419 pendientes desborda la cola; más adelante un envío de 3597 ms comienza con 452 pendientes y la situación vuelve a empeorar. Al final se recupera a 26 pendientes, edad 134 ms y heap 5112 bytes.

Para relacionar eventos, el inicio aproximado de serialización se reconstruye como `samples[0].time_ms + oldest_sample_age_ms` en el reloj del dispositivo. La duración de ese envío aparece en `last_publish_duration_ms` del siguiente lote. Cuando existe backlog, el hueco entre muestras entregadas no representa la duración del envío del mismo mensaje.

**No se puede atribuir la mayor pérdida frente a `session_014` a ampliar la FIFO**: los bloqueos observados son distintos, más largos y encadenados. Tampoco se demuestra que la falta de heap sea su causa. El heap observado no tiene tendencia descendente sostenida, pero deja poco margen y no mide mínimos transitorios del handshake ni fragmentación.

Decisión: mantener 512 y su telemetría como mejora parcial verificada; no ampliar más ni declarar conservación sin pérdidas. El trabajo futuro sigue abierto para latencia acumulada, margen de memoria y actualidad de datos. Si se aplaza, el cierre de #84 debe indicar explícitamente estas limitaciones; una captura fluida de pantalla no sustituye la integridad de la sesión completa.

## Validación física final: session_016

La misma configuración de FIFO512 conserva 15613 muestras en 735 lotes durante 83,451 s de señal: **187,080 Hz recibidos**. RAW y CSV coinciden exactamente. dt mediano/p95/p99 = 5/8/10 ms. El mayor tramo continuo dura **42,977 s**.

Hay dos saltos de índice: 13 lecturas ausentes con intervalo de 77 ms y 48 con intervalo de 256 ms. Suman **61 descartes**, idénticos al incremento de `dropped_samples` de 1125 a 1186: un **0,389 %** de los 15674 índices del rango. Los conteos de intervalos >15/20/50/100 ms son 2/2/2/1.

La publicación mediana dura 23 ms y la máxima 2606 ms. La ocupación antes de serializar alcanza 495 entradas; la edad máxima de la primera lectura pendiente es 2798 ms. Al final quedan 18 pendientes y 92 ms de edad. Heap observado 3768–5112 bytes, igual rango que en `session_015`. No aparece evidencia de pérdida adicional a los descartes contabilizados ni reinicio dentro del registro.

Esta captura confirma recepción, representación temporal y recuperación de cola para el alcance del prototipo. No contradice `session_015`: con la misma configuración, las esperas de red distintas producen pérdidas distintas. La comparación no certifica ausencia de pérdidas futuras ni justifica seguir ampliando la RAM.

Las dos imágenes usan escalas distintas: ADC completa dibuja 0–1023 y automática adapta el rango vertical. La escala no modifica las muestras ni participa en `estimateExperimentalPulse`; ambas presentaciones son correctas como representación del ADC crudo. Que el trazo sea pequeño con escala completa no implica falta de señal ni un error de adquisición.

La batería final pasa: compilación `d1_mini`, pruebas C++ con `-std=c++11 -pedantic -Werror` y ASan/UBSan, 21 pruebas frontend, lint y build, comprobaciones de sintaxis y 5 pruebas backend, 7 pruebas Python dentro de `.venv`, y `git diff --check`. El modo C++11 estricto detectó un argumento por defecto en una lambda del test, permitido desde C++14: se sustituyó por argumentos explícitos en el test. No se cambió el comportamiento del firmware durante esta última revisión.

## Revisión del visor y criterio de cierre

Se corrigieron dos fallos reproducibles del pulso experimental durante la revisión final: ruido intenso en el último segundo que quedaba diluido por la ventana más larga, y recepción de lotes antiguos que permitía presentar un pulso como actual. La variación se comprueba ahora también en el último segundo; en Directo un `oldest_sample_age_ms > 2200` suspende la estimación hasta recibir un lote fresco. Se conserva Replay y la compatibilidad con formatos sin ese diagnóstico. Los parámetros de selección de candidatos no se han ajustado a `session_015`.

La cifra de 141 bpm de la imagen sigue siendo reproducible aritméticamente, pero los candidatos no tienen una referencia anotada que valide que sean ondas R. La [documentación del detector](../../frontend/README.md) registra la reproducción y las limitaciones. Corregir estas guardas no valida exactitud fisiológica ni acondiciona el ECG RAW.

Los criterios originales de #84 permiten entregar con limitaciones documentadas. Para ese cierre: se ha eliminado la sobrescritura silenciosa, el orden y RAW están preservados, el overflow es medible, la cadencia real está cuantificada, los huecos se representan y las pruebas pasan. No afirmar que se conservan todas las lecturas bajo cualquier latencia, que se alcanzan 200 Hz estables ni que el detector de pulso está validado. Si el objetivo de cierre fuera específicamente cero pérdidas durante los bloqueos de `session_015`, ese objetivo **no está conseguido**.

## Protocolo para futuras comparaciones

1. En `firmware/ecg-device`, ejecutar `platformio run -e d1_mini -t upload`; esperar `SUCCESS` y conexión estable.
2. Vaciar el visor e iniciar una captura de 2–3 minutos. Mantener el montaje y la red habituales para comparar con `session_014`.
3. Comprobar en el TXT `queue_capacity: 512`, que identifica la configuración del ensayo. Los campos nuevos no aparecen en el CSV.
4. Analizar delta de `dropped_samples`, saltos de índice, intervalos >15/20/50/100 ms, frecuencia global, duración continua, máximos de cola y antigüedad y rango de heap libre. Un `queue_high_watermark` de 512 desde arranque puede reflejar conexión inicial; evaluar profundidad y descartes del tramo estable.
5. Comparar las pérdidas con la duración de los envíos y observar recuperación del backlog. Si no ocurre ningún envío lento, la captura valida funcionamiento normal, pero no demuestra tolerancia a ese bloqueo.

El ensayo mejora el problema si, ante esperas comparables de aproximadamente 1–1,5 s, no aumentan los descartes ni aparecen saltos, la cola drena y la conexión se mantiene estable. No extrapolar esto a desconexiones indefinidas. Registrar siempre un resultado desfavorable, incluidos reinicios o empeoramiento de los intervalos de adquisición.

## Si no basta: trabajo que queda documentado

No aumentar la cola sucesivamente sin medir memoria y retraso. `session_015` ya demuestra que la ampliación no elimina todos los descartes. Guardar futuras capturas junto al identificador de firmware/configuración y añadir aquí sus resultados, manteniendo el estado como limitación abierta hasta validar el siguiente cambio.

Orden sugerido para retomarlo:

1. Caracterizar por separado espera TCP, retransmisiones, señal WiFi, reconexión y cifrado. `last_publish_duration_ms` por sí solo no identifica la causa de red.
2. Medir heap mínimo y fragmentación durante conexión, envío y reconexión antes de añadir más almacenamiento. El diagnóstico actual sólo observa memoria libre antes de cada lote.
3. Si se acumulan bloqueos antes de drenar, evaluar una cadencia de recuperación acotada y medir su coste de CPU. Si domina el propio envío, valorar transporte asíncrono compatible con TLS o un dispositivo con más recursos.
4. Si se exige conservar adquisición durante desconexiones largas, estudiar almacenamiento local con política explícita de reenvío, duplicados, confirmaciones y límites de capacidad; la FIFO RAM y QoS 0 no ofrecen esa garantía.

Para comparar o volver al presupuesto anterior, cambiar únicamente `FIFO_CAPACITY` a `256` en `lib/EcgCore/src/EcgCore.h`, compilar y cargar. Mantener los diagnósticos para medir la comparación. Las pruebas de tolerancia de 512 fallarán deliberadamente con 256; no eliminar esa evidencia. Si se decide abandonar definitivamente el ensayo, adaptar las expectativas documentando la menor cobertura, sin ocultar descartes ni unir huecos del ECG.
