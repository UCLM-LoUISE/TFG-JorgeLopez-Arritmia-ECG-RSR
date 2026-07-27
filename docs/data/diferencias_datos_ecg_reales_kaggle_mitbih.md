# Diferencias entre datos ECG reales y dataset Kaggle/MIT-BIH

## Objetivo

Este documento describe las diferencias principales entre los datos públicos utilizados durante el Sprint 01 y las capturas reales obtenidas con el dispositivo ECG físico del proyecto.

El objetivo es justificar por qué ambos tipos de datos se almacenan de forma separada dentro del repositorio y por qué no deben tratarse como si tuvieran la misma naturaleza durante las fases de análisis, preparación y modelado.

## Contexto

Durante el Sprint 01 se trabajó con el dataset público ECG Heartbeat Categorization Dataset, derivado de MIT-BIH, almacenado en:

```text
ml/data/raw/
ml/data/processed/
```

Estos datos se utilizaron para realizar la primera experimentación con modelos clásicos de aprendizaje automático, partiendo de muestras ya preparadas y asociadas a clases de latidos.

El nuevo flujo añade dos responsabilidades sin modificar los CSV originales:

```text
ml/data/manifests/  → identidad, procedencia y esquema del dataset
ml/data/splits/     → índices y metadatos de la partición reproducible
```

En cambio, durante los Sprints 02 y 03 se incorporó el dispositivo físico de adquisición ECG. Las capturas reales generadas por este dispositivo se almacenan en:

```text
ml/data/real/
```

Esta separación permite distinguir claramente los datos públicos utilizados para el entrenamiento inicial de los datos experimentales obtenidos mediante el hardware del proyecto.

## Dataset público Kaggle/MIT-BIH

El dataset utilizado en el Sprint 01 está formado por muestras ECG ya segmentadas y preparadas para clasificación. Cada fila representa un latido o segmento individual, no una señal continua capturada en tiempo real.

Estos datos presentan las siguientes características:

* proceden de un dataset público derivado de MIT-BIH;
* están organizados en ficheros CSV de entrenamiento y prueba;
* cada muestra tiene una longitud fija;
* las muestras están asociadas a una clase de latido;
* se utilizan directamente para entrenar y evaluar modelos de clasificación;
* no incluyen identificadores de paciente ni de registro;
* no conservan de forma clara la información original de canal o derivación;
* no permiten verificar inequívocamente frecuencia de muestreo, unidades físicas o el procedimiento original de preparación;
* contienen padding hasta una longitud fija, que puede actuar como atajo predictivo;
* no representan el flujo continuo capturado por un dispositivo físico.

Por tanto, este dataset es adecuado para una primera fase de modelado, pero no representa exactamente el escenario de adquisición real planteado para el sistema final del TFG.

En el Sprint 01 se utilizaron los CSV oficiales de entrenamiento y test. En el nuevo protocolo, `mitbih_train.csv` es el conjunto de desarrollo y `mitbih_test.csv` queda reservado para la evaluación final. El test no es completamente ciego a escala global porque fue consultado históricamente.

## Capturas reales del dispositivo ECG

Las capturas reales proceden del dispositivo físico desarrollado en el proyecto. El firmware adquiere la señal desde la entrada analógica A0 y publica las muestras mediante MQTT.

Estas capturas se organizan en:

```text
ml/data/real/
├── raw/
├── processed/
└── metadata/
```

A diferencia del dataset público, estos datos representan una señal continua en el tiempo. Cada fila del CSV generado corresponde a un mensaje MQTT recibido durante una sesión de captura.

Las capturas reales presentan las siguientes características:

* proceden del dispositivo físico del proyecto;
* se obtienen en tiempo real mediante MQTT;
* están organizadas por sujeto anonimizado y sesión;
* conservan una captura bruta de los mensajes recibidos;
* generan un CSV estructurado para análisis posterior;
* no están segmentadas por latidos;
* no contienen etiquetas clínicas;
* dependen de la colocación de electrodos, el contacto, el movimiento y el ruido;
* no se utilizan todavía para entrenar modelos en este sprint.

## Comparativa general

| Aspecto                     | Dataset Kaggle/MIT-BIH                        | Capturas reales                                                  |
| --------------------------- | --------------------------------------------- | ---------------------------------------------------------------- |
| Origen                      | Dataset público derivado de MIT-BIH           | Dispositivo ECG físico del proyecto                              |
| Ubicación en el repositorio | `raw/`, `manifests/`, `processed/` y `splits/` bajo `ml/data/` | `ml/data/real/`                                      |
| Tipo de señal               | Latidos o segmentos preparados                | Señal continua capturada en tiempo real                          |
| Unidad de análisis          | Una fila representa una muestra ya preparada  | Una fila representa una muestra publicada por MQTT               |
| Etiquetas                   | Incluye clases de latido                      | No incluye etiquetas clínicas                                    |
| Segmentación                | Ya segmentado                                 | No segmentado                                                    |
| Uso principal               | Entrenamiento y evaluación inicial de modelos | Captura, almacenamiento y análisis técnico                       |
| Calidad de señal            | Dataset preparado                             | Señal experimental dependiente del hardware y la colocación      |
| Canal/derivación            | No se conserva claramente en el CSV utilizado | Captura desde A0, con `lead` indicado actualmente como `unknown` |
| Uso en Sprint 03            | Referencia de trabajo previo                  | Captura real y generación de CSV estructurado                    |
| Entrenamiento de modelos    | Sí, en Sprint 01                              | No, en Sprint 03                                                 |

## Diferencia en la unidad de análisis

La diferencia más importante entre ambos tipos de datos es la unidad de análisis.

En el dataset Kaggle/MIT-BIH, una fila representa una muestra ya preparada para clasificación. Es decir, el dato ya está en un formato compatible con modelos de aprendizaje automático.

La partición versionada de `ml/data/splits/` solo fija la pertenencia de esas filas a entrenamiento, validación o exclusión. No contiene señales ni convierte los segmentos en registros continuos.

En las capturas reales, una fila representa una muestra publicada por el dispositivo mediante MQTT. Por tanto, el CSV real no equivale directamente a una muestra de entrenamiento como las del dataset público. Antes de poder utilizarlo para modelado, sería necesario aplicar pasos adicionales de preparación.

## Implicaciones para el procesamiento

Las capturas reales requieren un flujo de procesamiento diferente al del dataset público.

Antes de poder utilizar los datos reales en modelos de aprendizaje automático sería necesario estudiar, al menos, las siguientes etapas:

* revisión de la calidad de la señal;
* filtrado o reducción de ruido;
* estabilización de la línea base;
* detección de posibles complejos QRS;
* segmentación de la señal en ventanas o latidos;
* normalización de las muestras;
* definición clara de la derivación utilizada;
* generación de etiquetas, si se pretendiera realizar entrenamiento supervisado.

Por este motivo, los datos reales capturados en el Sprint 03 no se utilizan todavía para entrenar modelos. Su finalidad es comprobar que el dispositivo puede adquirir señal, publicarla mediante MQTT y almacenarla de forma estructurada.

## Relación con la frecuencia de adquisición y publicación

En la configuración actual, el firmware del dispositivo adquiere internamente la señal con una frecuencia aproximada de 100 Hz. Sin embargo, el CSV generado a partir de MQTT contiene las muestras publicadas por el dispositivo, no necesariamente todas las lecturas internas de A0.

Por tanto, el número de filas del CSV depende del intervalo de publicación configurado en el firmware. Esta diferencia debe tenerse en cuenta al analizar las capturas reales, especialmente si en fases posteriores se desea visualizar la señal en tiempo real o detectar intervalos R-R.

## Organización en el repositorio

La separación de carpetas queda definida de la siguiente forma:

```text
ml/data/raw/        → datos públicos originales e inmutables
ml/data/manifests/  → identidad, procedencia y esquema
ml/data/processed/  → matrices o datos públicos transformados
ml/data/splits/     → índices y metadatos de particiones reproducibles
ml/data/real/       → capturas reales obtenidas con el dispositivo físico
```

Esta organización evita mezclar datos de distinta naturaleza y permite mantener una trazabilidad clara entre:

* datos públicos utilizados para modelado inicial;
* identidad de la copia canónica;
* particiones reutilizadas por todos los modelos;
* capturas reales experimentales;
* scripts de captura;
* CSV estructurados;
* metadatos de sesión.

## Limitaciones actuales de las capturas reales

Las capturas reales obtenidas en esta fase presentan varias limitaciones:

* la señal no tiene todavía calidad clínica;
* los posibles intervalos R-R no siempre se distinguen con claridad;
* la derivación se registra como `unknown`;
* la captura depende de la colocación de los electrodos;
* el CSV no contiene latidos segmentados;
* no existen etiquetas de clase asociadas;
* no se ha aplicado todavía un pipeline completo de filtrado, segmentación y validación.

Estas limitaciones no invalidan la captura, pero sí delimitan su uso dentro del Sprint 03. En esta fase, el objetivo es técnico: adquirir, visualizar, transmitir y almacenar la señal de forma controlada.

## Conclusión

Los datos públicos Kaggle/MIT-BIH y las capturas reales del dispositivo ECG no son equivalentes.

El dataset público se utiliza como base inicial para entrenar y evaluar modelos de clasificación sobre muestras ya preparadas. En cambio, las capturas reales representan una señal continua, experimental y no segmentada, obtenida mediante el dispositivo físico del proyecto.

Por tanto, ambos tipos de datos deben mantenerse separados y documentados. Esta separación permite continuar el desarrollo del TFG de forma ordenada, evitando asumir que una captura real continua puede utilizarse directamente como entrada equivalente a los latidos ya preparados del dataset público. Ninguno de estos flujos tiene finalidad diagnóstica ni permite extraer por sí solo conclusiones clínicas.
