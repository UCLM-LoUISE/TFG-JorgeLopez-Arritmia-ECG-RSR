# E4-C1 · Piloto real de longitudes de entrada

El piloto completó la comparación de entradas físicas de 5, 7 y 10 segundos con salto común de 5 segundos. La ruta experimental demostró compatibilidad numérica exacta a 10 s en cuatro pares reales antes de abrir la comparación corta. Los pesos siguen siendo los entrenados con 10 s; no se ha entrenado un modelo por longitud ni integrado las duraciones nuevas en la aplicación.

**Resultado principal:** en los 62 instantes comunes con la misma referencia pura, macro-F1 fue **0,9404 / 0,9713 / 0,9404** para 5/7/10 s. La entrada de 7 s tuvo un falso negativo frente a dos con las otras longitudes, dentro de solo once soportes AFIB de dos participantes. **Esto no establece una longitud óptima ni demuestra superioridad clínica.** Todas las longitudes conservaron falsos negativos.

## Base y congelación previa

- Base local E4-B: `1f13488b1c78d4a25aa4728831827fb34dd92798`. Rama experimental: `experiment/contextos-multiescala-e4c`; publicación de E4-B pendiente según la instrucción vigente.
- Protocolo congelado: `d820d5defaa316baf23db2e30d2e661704d2b76ef9164b8a775810b1f90a752d`, fechado `2026-11-05T17:40:41.483943+00:00`, antes del primer forward entrenado. Recibo posterior de congelación a `17:40:42.658287+00:00`.
- [Definiciones previas](e4c1_longitudes_protocolo.md) y [auditoría](e4c1_longitudes_auditoria.md). El protocolo, nueve archivos de código/pruebas y fuentes/pesos tienen hashes verificables en el recibo privado. El documento de resultados y las figuras son derivados posteriores; no cambian el protocolo.
- 89 casos nuevos de pruebas pasaron antes del piloto: 23 de modelo/preparación, 30 de inventario/ledger, 21 de métricas y 15 de runtime. Solo señales artificiales y redes/checkpoints de prueba en esas pruebas; no son inferencias del ensemble entrenado.

Presupuesto nuevo exacto **254 ensembles / 762 miembros**: ocho ensembles de paridad, 240 soportes MIT-BIH y seis ADC técnicos. Se completaron los 254/762, con **cero fallidos, reusados o pendientes y cero warm-ups entrenados**. No se usaron los 46 ensembles restantes del techo autorizado de 300 ni se reiniciaron ledgers históricos. Los 67 ensembles/201 miembros anteriores de E4-B no forman este recuento.

## Compatibilidad real a diez segundos

| Perfil y final original | Alineación de la ruta original | Tensor | Logits / scores de tres miembros | Clase |
| --- | --- | --- | --- | --- |
| MIT-BIH 108 · t=10 s | 10/10 | Exacto | Exactos | Exacta |
| MIT-BIH 108 · t=15 s | E4-B 10/5 desplazada | Exacto | Exactos | Exacta |
| ADC archivado · tick 422058 | 10/10, origen 402058 | Exacto | Exactos | Exacta |
| ADC archivado · tick 427058 | E4-B 10/5 desplazada | Exacto | Exactos | Exacta |

Los ocho ensembles de estos cuatro pares se reservaron y ejecutaron primero. Diferencia máxima de scores por miembro: **0**. No fue necesario consumir las tolerancias prefijadas (`atol=1e-7`, `rtol=1e-6`) ni ampliarlas. Se conservaron la carga estricta, parámetros y buffers de BatchNorm, CPU/FP32 y modo eval/sin gradientes. A 5/7 s la preparación tiene una identidad nueva por soporte: filtro y z-score propios, sin preparar 10 s y recortar después, sin relleno ni estiramiento.

## Muestra elegida antes de inferir

Los registros de validación autorizados son **108, 116, 118, 203, 209, 212, 217 y 233**: ocho registros/ocho participantes. Se eligieron diez finales por registro, ochenta en total, con la regla determinista de estratos anotados y cuantiles del protocolo, sin seleccionar por scores o aciertos. Son instantes separados y una muestra enriquecida, no una ejecución continua ni una estimación de prevalencia.

La cohorte pareada tiene **62 instantes: 51 N y 11 AFIB**. Los AFIB corresponden a siete instantes de 203 y cuatro de 217: dos participantes. Las otras seis personas aportan N en esta cohorte. El historial de desarrollo ya reutilizó estos participantes para selección; no es test independiente. Se mantiene 201/202 como un solo participante a efectos de contrato, aunque no pertenecen a esta selección de validación.

| Longitud | Soportes planificados | Pura N | Pura AFIB | Mixtos | Otra etiqueta pura | Referencia binaria evaluable |
| --- | --- | --- | --- | --- | --- | --- |
| 5 s | 80 | 58 | 11 | 7 | 4 | 69/80 = 86,25 % |
| 7 s | 80 | 56 | 11 | 9 | 4 | 67/80 = 83,75 % |
| 10 s | 80 | 51 | 11 | 14 | 4 | 62/80 = 77,50 % |

Los cuatro soportes no binarios por longitud conservan la anotación original `(P`; nunca se recodifican como N. Los mixtos conservan su distribución y todos sus tramos anotados en el JSON técnico. Esta cobertura de **referencia binaria pura** es distinta de la cobertura técnica de respuesta, que fue 100 % en las tres longitudes. Que el soporte corto cruce menos transiciones no convierte las cohortes por longitud en una comparación de composición idéntica.

## Tablas reproducibles de métricas y coste

Longitud de entrada: 5/7/10 s · salto común: 5 s

Piloto exploratorio · pesos entrenados con 10 s

Planificados: 80 instantes, 240 soportes. Estados: `{"COMPLETED": 240}`.

Los participantes se agrupan por su identidad original; las ventanas y los tres miembros no son personas independientes.

## Cohorte pareada común: misma referencia pura

Métricas operativas: indisponibles permanecen en el denominador y no cuentan como aciertos.

| Entrada | n (N / AFIB) | Cobertura | Macro-F1 | Sensibilidad AFIB | Precisión AFIB | Especificidad |
| --- | --- | --- | --- | --- | --- | --- |
| 5 s | 62 (51 / 11) | 100.0 % | 0.9404 | 81.8 % | 100.0 % | 100.0 % |
| 7 s | 62 (51 / 11) | 100.0 % | 0.9713 | 90.9 % | 100.0 % | 100.0 % |
| 10 s | 62 (51 / 11) | 100.0 % | 0.9404 | 81.8 % | 100.0 % | 100.0 % |

Condicionado a respuesta —solo subconjunto disponible—:

| Entrada | Respuestas / soportes | Macro-F1 | Sensibilidad AFIB | Precisión AFIB | Especificidad |
| --- | --- | --- | --- | --- | --- |
| 5 s | 62 / 62 | 0.9404 | 81.8 % | 100.0 % | 100.0 % |
| 7 s | 62 / 62 | 0.9713 | 90.9 % | 100.0 % | 100.0 % |
| 10 s | 62 / 62 | 0.9404 | 81.8 % | 100.0 % | 100.0 % |

## Cohorte pura por longitud: composición potencialmente distinta

Métricas operativas: indisponibles permanecen en el denominador y no cuentan como aciertos.

| Entrada | n (N / AFIB) | Cobertura | Macro-F1 | Sensibilidad AFIB | Precisión AFIB | Especificidad |
| --- | --- | --- | --- | --- | --- | --- |
| 5 s | 69 (58 / 11) | 100.0 % | 0.9415 | 81.8 % | 100.0 % | 100.0 % |
| 7 s | 67 (56 / 11) | 100.0 % | 0.9718 | 90.9 % | 100.0 % | 100.0 % |
| 10 s | 62 (51 / 11) | 100.0 % | 0.9404 | 81.8 % | 100.0 % | 100.0 % |

Condicionado a respuesta —solo subconjunto disponible—:

| Entrada | Respuestas / soportes | Macro-F1 | Sensibilidad AFIB | Precisión AFIB | Especificidad |
| --- | --- | --- | --- | --- | --- |
| 5 s | 69 / 69 | 0.9415 | 81.8 % | 100.0 % | 100.0 % |
| 7 s | 67 / 67 | 0.9718 | 90.9 % | 100.0 % | 100.0 % |
| 10 s | 62 / 62 | 0.9404 | 81.8 % | 100.0 % | 100.0 % |

## Referencias mixtas, otras e indisponibilidades

Exclusiones de matriz binaria por longitud: `{"10": 18, "5": 11, "7": 13}`. Las referencias y resultados completos permanecen en el JSON técnico, sin convertir NOD/AFL/mixto en N.

Instantes con decisiones discordantes: 7. Errores con referencia pura: 5. Resultados no disponibles: 0.

## Coste medido

| Entrada | n preparación / inferencia | Preparación mediana (ms) | Inferencia mediana (ms) | Inferencia p95 (ms) | Inferencia total (s) |
| --- | --- | --- | --- | --- | --- |
| 5 s | 80 / 80 | 1.90 | 15.87 | 17.32 | 1.283 |
| 7 s | 80 / 80 | 1.92 | 18.81 | 20.39 | 1.518 |
| 10 s | 80 / 80 | 1.99 | 22.45 | 24.34 | 1.813 |

Tiempos de reloj monotónico del proceso: no incluyen adquisición, transporte ni actualización visual; no son retrasos clínicos. Métricas de instantes dispersos no permiten medir episodios por hora, rachas ni retrasos continuos.

No hay entrenamiento por longitud ni selección de umbral. La reutilización de validación y la concentración de AFIB limitan la generalización. Este piloto no establece una longitud óptima ni eficacia clínica.

## Errores y desacuerdos conservados

Hubo **siete instantes con decisiones distintas entre longitudes**. Tres tienen referencia AFIB pura común y explican los cinco falsos negativos acumulados entre longitudes; son cinco decisiones, no cinco participantes ni cinco eventos independientes. Los cuatro instantes restantes son mixtos o de otra etiqueta: se describen sin contarlos como errores de una matriz N/AFIB fabricada.

| Registro | Final común (s) | Referencia por longitud | 5 s: score → clase | 7 s: score → clase | 10 s: score → clase |
| --- | --- | --- | --- | --- | --- |
| 203 | 560 | AFIB | 0.656238 → AFIB | 0.147646 → N | 0.102946 → N |
| 203 | 685 | AFIB | 0.070461 → N | 0.225455 → AFIB | 0.175555 → N |
| 203 | 1630 | AFIB | 0.030823 → N | 0.403603 → AFIB | 0.383398 → AFIB |
| 217 | 675 | (P | 0.247400 → AFIB | 0.250979 → AFIB | 0.196841 → N |
| 217 | 1050 | mixta (AFIB,(P | 0.264542 → AFIB | 0.177702 → N | 0.121607 → N |
| 217 | 1585 | (P | 0.086742 → N | 0.229101 → AFIB | 0.157844 → N |
| 217 | 230 | (P | 0.253402 → AFIB | 0.194605 → N | 0.252927 → AFIB |

Ejemplos concretos: a 560 s de 203, 5 s acertó AFIB y 7/10 s respondieron N; a 685 s, 7 s acertó y 5/10 s respondieron N; a 1630 s, 5 s falló y 7/10 s acertaron. Así, 5 y 10 s tienen el mismo macro-F1 agregado y **diferentes errores**. La diferencia favorable a 7 s en esta muestra equivale a un solo AFIB adicional correctamente respondido frente a cada alternativa; no demuestra estabilidad poblacional. Los scores no son probabilidades clínicas.

Todos los scores por semilla, logits, media, clase, soporte original, referencias, hashes de tensor y tiempos permanecen en `private/e4c1-longitudes/results.jsonl` y `analysis/summary.json`; no se guarda solo la figura favorable. Los listados `discordant`, `errors`, `excluded_binary` y `failures` conservan también las exclusiones y cualquier ausencia prevista por el diseño.

## Coste medido y alcance de los tiempos

CPU **AMD Ryzen 7 5800H**, cuatro hilos intraoperación y uno interop, batch 1, FP32 y algoritmos deterministas. Python 3.12.3; Torch 2.10.0+cu128 ejecutado en CPU, NumPy 2.4.4, SciPy 1.17.1 y WFDB 4.3.1. No se ejecutó en CUDA.

La preparación mediana fue 1,897 / 1,922 / 1,986 ms, e inferencia mediana de los tres miembros **15,874 / 18,814 / 22,446 ms** para 5/7/10 s. El p95 de inferencia fue 17,318 / 20,387 / 24,336 ms. Cada resumen incluye los ochenta soportes de su longitud, incluidas referencias mixtas/no binarias para coste técnico. Inferencia mide forward y softmax; no incluye lector, preparación ni SQLite. El orden de trabajos fue fijo y sin warm-up entrenado: estos tiempos no son un benchmark aleatorizado de hardware ni pruebas de eficacia.

La mediana local completa por trabajo fue 84,846 / 89,800 / 95,977 ms; incluye verificación del sello, lectura, preparación y operación, pero excluye el último fsync de publicación JSONL. El bucle completo de 254 ensembles tardó 25,073 s, separado de 0,886 s de carga de modelos, y el RSS máximo fue 753983488 bytes (aproximadamente 719,1 MiB). Los tiempos se midieron con reloj monotónico compatible dentro del proceso. **No incluyen diez segundos de adquisición, espera fisiológica, transporte o actualización visual**, y no son tiempos de detección de episodios.

## ADC archivado: comprobación técnica separada

Dos finales originales: 422058 y 427058 ticks de milisegundos, origen 402058. El CSV archivado mantiene 5544 observaciones, primera 402058 y última 432062, sin extenderlo. Para cada final se ensayaron 5/7/10 s completos con sus amplitudes originales, continuidad y antecedente permitido. Las seis preparaciones y ensembles terminaron sin fallo; estado y buffers permanecieron inmutables. **No hay etiquetas clínicas independientes: no se calculan sensibilidad, macro-F1 ni aciertos del dispositivo.**

| Final original | Entrada | Score AFIB medio | Salida técnica |
| --- | --- | --- | --- |
| 422058 | 5 s | 0.004208956 | N |
| 422058 | 7 s | 0.003425064 | N |
| 422058 | 10 s | 0.001510335 | N |
| 427058 | 5 s | 0.013593874 | N |
| 427058 | 7 s | 0.009822012 | N |
| 427058 | 10 s | 0.004687346 | N |

Que estas seis salidas sean N no acredita ritmo normal real ni transferencia eficaz a un dispositivo. No hubo adquisición física, personas conectadas, MQTT ni modificación de servicios operativos.

## Figuras, evidencias y reproducción sin inferir

[Carpeta local de presentación](../../artifacts/tfg/multiescala_longitudes_e4c1/README.md): cuatro SVG y sus cuatro PNG, con matriz pareada, métricas/cobertura, coste por longitud y cuatro primeros desacuerdos por ID estable. Todas llevan «Longitud de entrada: 5/7/10 s · salto común: 5 s» y «Piloto exploratorio · pesos entrenados con 10 s». `nonbinary` en el ejemplo de 217 significa referencia de otra etiqueta, aquí `(P`, y no equivale a N. Las figuras son esquemas y medidas del piloto, no una validación clínica. No contienen señales RAW inventadas.

Se inspeccionaron los cuatro PNG completos. La primera matriz tenía una nota de cohorte solapada con los títulos del eje X. Se preservaron esos dos archivos originales en `private/e4c1-longitudes/original-renders/` y se regeneró **solo la presentación de esa matriz con Matplotlib**, moviendo la nota de y=0,11 a y=0,075. El módulo científico/de análisis congelado, protocolo, datos, métricas y pruebas no se modificaron. El script privado reproducible `presentation_layout.py`, SHA-256 `00046ccf05dcf08b6f7c1d9dd2df6d7458d23e75cbbcf8e6d315dab37b7a9432`, y `presentation-layout-receipt.json` conservan hashes antes/después. Esta corrección y toda generación de figuras consumieron **cero forwards**.

Los JSON técnicos se guardan en `private/`, no en la carpeta de presentación. Para regenerar análisis y figuras a partir de los resultados ya obtenidos, desde la raíz y con los archivos privados locales conservados:

```bash
MPLCONFIGDIR=/tmp/e4c1-mplconfig PYTHONPATH=ml/src .venv/bin/python -m rhythm.e4c1_analysis --manifest private/e4c1-longitudes/analysis/pilot-manifest.json --results private/e4c1-longitudes/analysis/pilot-results.jsonl --output private/e4c1-longitudes/analysis --figures artifacts/tfg/multiescala_longitudes_e4c1
MPLCONFIGDIR=/tmp/e4c1-mplconfig .venv/bin/python private/e4c1-longitudes/presentation_layout.py
```

El manifiesto y los 240 resultados de esas rutas son copias derivadas de `protocol.json[mitbih_pilot]` y de las filas `pilot_mitbih` del ledger/resultados de esta ejecución. Esas órdenes reproducen estadísticas y diseño de figuras; no vuelven a ejecutar el modelo. Matplotlib puede variar identificadores internos de SVG entre exportaciones; los datos, etiquetas y PNG son reproducibles bajo las mismas versiones.

## Límites y siguiente comparación autorizable

El resultado demuestra que la arquitectura y preparación permiten estudiar soportes reales distintos con los mismos pesos y que la ruta experimental a 10 s reproduce los casos reales comprobados. **No compara entrenamiento específico para cada longitud.** Los pesos, selección y umbral se desarrollaron con 10 s; una caída o mejora corta puede reflejar ese desajuste, bordes del filtro o normalización del soporte, además del ECG observado. No se reajustó `tau=0.21533401574318606` ni se seleccionaron instantes por resultado.

Ocho participantes y, sobre todo, dos con AFIB y once finales AFIB puros comunes son insuficientes para elegir una longitud óptima. El muestreo se enriqueció por anotaciones, reutiliza validación y no aporta un intervalo de confianza independiente por participante. Hay correlación entre soportes y entre miembros, y se han conservado falsos negativos y referencias fuera del binario. El 100 % de cobertura técnica no demuestra ausencia de episodios omitidos en señal continua. No se calcularon rachas/hora, episodios sin respuesta ni retraso de todos los episodios a partir de los huecos.

Siguiente diseño propuesto, **sin ejecutarlo**: nueve fits (tres longitudes × semillas 42/43/44), con arquitectura, partición por participante, optimizador, reglas de selección, hardware y presupuesto comparables. Fijar previamente finales, cohortes de entrenamiento y validación, pureza de referencia y z-score/filtro por soporte; comparar por separado un conjunto de composición común y las cohortes propias de cada duración. Hasta 60 épocas por fit implicarían un techo teórico de 540 épocas entre los nueve fits; todavía debe presupuestarse tiempo/memoria mediante un benchmark autorizado, sin confundir MACs de inferencia con coste de entrenamiento. Mantener el test reservado cerrado durante desarrollo y elección.

Una evaluación continua posterior deberá cubrir registros completos autorizados, con finales y tiempo comunes, N/AFIB/no disponible, primera respuesta, positivos previos, nuevos avisos, episodios sin respuesta, retraso hasta disponibilidad y carga de falsas salidas. Separará duración de soporte, espera inicial, preparación, inferencia, transporte y refresco. No concatenará los relojes 201/202 ni unirá los instantes dispersos de este piloto como si se hubieran analizado los huecos.

El frontend/backend/firmware y el contrato compartido siguen operando con contexto de 10 s y cadencias 10/5 s. No se abre test, no se entrena, no se toca FC/R-R ni se inicia E5, ponderación o explicabilidad. Esta entrega queda sin commit, push, PR ni merge para revisión.
