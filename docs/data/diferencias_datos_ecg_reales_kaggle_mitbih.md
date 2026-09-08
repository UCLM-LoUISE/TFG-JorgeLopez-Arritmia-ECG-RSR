# Diferencias entre las fuentes de datos ECG del TFG

## Objetivo

Este documento describe y diferencia las tres fuentes de señal ECG utilizadas o previstas dentro del TFG:

1. el `ECG Heartbeat Categorization Dataset` de Kaggle, derivado de MIT-BIH y utilizado para clasificación de latidos individuales;
2. la MIT-BIH Arrhythmia Database original distribuida por PhysioNet, destinada a la futura detección y clasificación de ritmos cardíacos sobre registros continuos;
3. las capturas experimentales obtenidas con el dispositivo ECG desarrollado en el proyecto.

El objetivo es evitar que estas fuentes se presenten como equivalentes y justificar por qué requieren protocolos de preparación, particionado, entrenamiento y evaluación diferentes.

Ninguna de las tres fuentes se utiliza con finalidad diagnóstica dentro del TFG.

## 1. Dataset Kaggle derivado de MIT-BIH: clasificación de latidos

Durante el Sprint 01 se trabajó con el dataset público `ECG Heartbeat Categorization Dataset`, disponible en Kaggle y derivado de la MIT-BIH Arrhythmia Database.

Los archivos utilizados son:

```text
ml/data/raw/
├── mitbih_train.csv
└── mitbih_test.csv
```

Cada fila representa un **latido ECG previamente segmentado y preprocesado**, compuesto por 187 valores de señal y una etiqueta de clase.

Las clases utilizadas son:

- `N`: latido normal;
- `S`: latido supraventricular;
- `V`: latido ventricular;
- `F`: latido de fusión;
- `Q`: latido desconocido o no clasificable.

Este dataset presenta las siguientes características:

- contiene latidos individuales, no registros ECG continuos;
- las muestras ya están segmentadas y preprocesadas;
- utiliza una longitud fija de 187 valores;
- contiene padding de ceros en gran parte de las muestras;
- no incluye identificadores de paciente ni de registro;
- no conserva de forma inequívoca la derivación original;
- no permite reconstruir directamente el contexto temporal entre latidos;
- presenta un fuerte desbalanceo entre clases.

Por tanto, esta fuente se utiliza exclusivamente para la línea experimental de **clasificación de latidos ECG**.

### Organización reproducible

El nuevo flujo añade:

```text
ml/data/manifests/  → identidad, procedencia y esquema del dataset
ml/data/splits/     → índices y metadatos de la partición reproducible
```

`mitbih_train.csv` se utiliza como conjunto de desarrollo del que se obtienen entrenamiento y validación.

`mitbih_test.csv` queda reservado en el protocolo vigente para la evaluación final de configuraciones ya seleccionadas. Sin embargo, este conjunto fue inspeccionado y utilizado históricamente durante el Sprint 01, por lo que no puede considerarse completamente ciego a escala global del proyecto.

Los índices almacenados en:

```text
ml/data/splits/mitbih_kaggle/
```

pertenecen exclusivamente a esta línea experimental y no deben reutilizarse para la clasificación de ritmos.

## 2. MIT-BIH Arrhythmia Database original: clasificación de ritmos

La segunda línea experimental utilizará la versión original de la MIT-BIH Arrhythmia Database distribuida por PhysioNet.

A diferencia del dataset de Kaggle, esta fuente conserva **registros ECG continuos** y anotaciones temporales, lo que permite estudiar fenómenos que dependen de la evolución de la señal a lo largo del tiempo.

La base original contiene registros ambulatorios de aproximadamente 30 minutos, dos canales ECG y una frecuencia de muestreo de 360 Hz.

Esta fuente se utilizará para estudiar la **detección y clasificación de ritmos cardíacos**.

Su protocolo será independiente del utilizado para los latidos de Kaggle e incluirá, entre otras decisiones:

- auditoría de registros y sujetos;
- selección del canal o canales utilizados;
- selección y justificación de las clases de ritmo;
- tratamiento de las anotaciones y transiciones;
- generación de ventanas temporales;
- preprocesamiento;
- particionado por paciente o registro;
- entrenamiento de modelos clásicos de referencia;
- entrenamiento posterior de arquitecturas temporales y de aprendizaje profundo;
- evaluación reproducible.

Arquitecturas como 1D-CNN, RNN, LSTM, BiLSTM, TCN, TST y PatchTST se estudiarán principalmente sobre esta representación temporal continua.

El particionado de Kaggle almacenado en `ml/data/splits/mitbih_kaggle/` no se reutilizará en esta línea.

## 3. Capturas experimentales del dispositivo ECG

Las capturas propias proceden del dispositivo físico desarrollado en el proyecto y se almacenan de forma separada en:

```text
ml/data/real/
```

El prototipo utiliza una configuración física de **tres electrodos** conectados a un módulo de adquisición ECG.

La salida del módulo se adquiere mediante **un único canal analógico** conectado a `A0` del ESP8266/Wemos D1.

Por tanto:

- tres electrodos no implican tres derivaciones;
- el sistema no adquiere simultáneamente tres canales ECG;
- la derivación concreta no está clínicamente confirmada;
- el campo `lead` se mantiene como `unknown`.

Las capturas propias:

- representan señal continua experimental;
- se organizan por sujeto pseudónimo y sesión;
- no están segmentadas previamente en latidos;
- no contienen etiquetas clínicas de referencia;
- dependen de la colocación de electrodos, contacto, movimiento y ruido;
- no constituyen un dataset clínicamente validado.

Su finalidad dentro del TFG es principalmente técnica:

- validar la adquisición de señal;
- comprobar la transmisión MQTT;
- comprobar el almacenamiento;
- visualizar la señal en la plataforma;
- aplicar posteriormente inferencia con modelos seleccionados;
- estudiar latencia, estabilidad e integración extremo a extremo.

No se utilizarán para calcular métricas supervisadas como accuracy o F1 frente a un diagnóstico real mientras no exista ground truth clínico válido.

## 4. Comparativa general

| Aspecto | Kaggle derivado de MIT-BIH | MIT-BIH original | Capturas propias |
|---|---|---|---|
| Finalidad principal | Clasificación de latidos | Clasificación de ritmos | Validación técnica e integración |
| Tipo de señal | Latidos segmentados | ECG continuo | ECG continuo experimental |
| Unidad de análisis | Latido individual | Ventana o segmento temporal | Muestra/secuencia adquirida |
| Etiquetas | Clases `N/S/V/F/Q` | Anotaciones temporales de ritmo y otras anotaciones | Sin etiquetas clínicas |
| Contexto temporal | No se conserva de forma útil entre filas | Sí | Sí |
| Identificadores de paciente/registro | No disponibles en los CSV | Sí, a nivel de registros/sujetos | Identificadores pseudónimos propios |
| Canal/derivación | No inequívoco en el CSV | Canales documentados por registro | Un canal analógico, `lead=unknown` |
| Frecuencia | No debe asumirse desde el CSV sin documentación de procedencia | 360 Hz | Objetivo de firmware 200 Hz; frecuencia efectiva y de transmisión medidas por separado |
| Uso para entrenamiento supervisado | Sí | Sí, en la línea de ritmos | No como fuente principal sin ground truth |
| Particionado | Índices reproducibles de `mitbih_kaggle/` | Protocolo independiente por paciente o registro | No aplica actualmente como dataset supervisado |

## 5. Diferencia en la unidad de análisis

La diferencia fundamental entre las fuentes está en la unidad de análisis.

### Kaggle

Una fila equivale a un latido ya preparado:

```text
187 valores de señal + etiqueta
```

La partición de `ml/data/splits/mitbih_kaggle/` únicamente determina qué filas pertenecen a entrenamiento, validación o exclusión.

No reconstruye registros continuos ni añade contexto temporal.

### MIT-BIH original

La señal conserva continuidad temporal.

Para entrenar modelos será necesario generar una representación adecuada, por ejemplo mediante ventanas temporales asociadas a anotaciones de ritmo.

Las decisiones de longitud de ventana, solapamiento, canal, transiciones y clases forman parte de un protocolo específico y no deben heredarse del flujo de Kaggle.

### Dispositivo propio

Cada captura corresponde a una secuencia temporal adquirida por el hardware.

Las muestras recibidas no equivalen directamente a los latidos presegmentados de Kaggle ni a las ventanas etiquetadas que se construirán a partir de MIT-BIH original.

## 6. Frecuencia de adquisición y transmisión del dispositivo

En el firmware actual, la frecuencia **objetivo o programada** de adquisición está configurada en aproximadamente **200 Hz**.

Esta cifra no debe confundirse con:

- la frecuencia efectiva realmente alcanzada durante la adquisición;
- la frecuencia de publicación MQTT;
- la frecuencia de muestras que finalmente quedan retenidas en el flujo transmitido.

Las capturas experimentales realizadas han mostrado que la frecuencia efectiva de adquisición puede ser inferior a la frecuencia objetivo.

Además, el intervalo de publicación MQTT está configurado aproximadamente cada 100 ms, es decir, alrededor de 10 publicaciones por segundo.

La Issue #84 sustituyó la publicación de la última muestra por una FIFO estática de 512 lecturas y lotes de hasta 32 muestras. Se conservan índices y tiempos, y el contador `dropped_samples` hace visibles los descartes por desbordamiento. La aceptación local de un envío QoS 0 no constituye confirmación de entrega del broker.

Por tanto, deben distinguirse siempre tres conceptos:

1. **frecuencia objetivo de adquisición** configurada en firmware;
2. **frecuencia efectiva de adquisición** realmente medida;
3. **frecuencia de transmisión o retención** de muestras a través de MQTT.

La validación física final es `session_016`: 15.613 muestras recibidas en 83,451 s, 187,080 muestras/s y 61 descartes nuevos, equivalentes al 0,389 % del rango de índices. No demuestra adquisición sin pérdidas ni 200 Hz efectivos. Los bloqueos prolongados o acumulados WiFi/TLS pueden agotar la cola y quedan documentados como trabajo futuro en [el informe del #84](../architecture/issue_84_tolerancia_latencia.md#validación-física-final-session_016).

## 7. Implicaciones para el procesamiento

Cada fuente requiere un flujo diferente.

### Kaggle

El procesamiento parte de latidos ya segmentados y se centra en:

- validación de integridad;
- particionado reproducible;
- control de duplicados exactos;
- estudio del padding;
- tratamiento del desbalanceo;
- entrenamiento y evaluación de clasificadores.

### MIT-BIH original

Será necesario definir:

- selección de registros;
- selección de sujetos;
- selección de canal;
- anotaciones de ritmo;
- clases finales;
- tratamiento de transiciones;
- ventanas temporales;
- preprocesamiento;
- partición por paciente o registro.

### Capturas propias

Antes de cualquier análisis fisiológico avanzado será necesario considerar:

- calidad de señal;
- ruido y artefactos;
- línea base;
- posibles complejos QRS;
- frecuencia efectiva;
- pérdidas o discontinuidades;
- derivación no confirmada;
- ausencia de ground truth clínico.

La finalidad principal de estas capturas sigue siendo técnica y de integración.

## 8. Organización en el repositorio

La organización conceptual queda definida de la siguiente forma:

```text
ml/data/raw/        → datasets públicos originales e inmutables
ml/data/manifests/  → identidad, procedencia y esquema
ml/data/processed/  → datos públicos transformados o derivados
ml/data/splits/     → particiones reproducibles específicas de cada línea experimental
ml/data/real/       → capturas obtenidas con el dispositivo físico
```

Las distintas fuentes no deben mezclarse sin una transformación, justificación y protocolo experimental explícitos.

## 9. Limitaciones actuales de las capturas propias

Las capturas reales presentan actualmente varias limitaciones:

- no tienen calidad clínica validada;
- la derivación se mantiene como `unknown`;
- proceden de un único canal analógico;
- dependen de la colocación de los electrodos;
- no contienen latidos segmentados de referencia;
- no contienen etiquetas clínicas;
- la frecuencia efectiva puede diferir de la frecuencia objetivo;
- persisten descartes explícitos cuando los bloqueos acumulados WiFi/TLS desbordan la FIFO, y esta no recupera lecturas que nunca llegaron a adquirirse;
- no existe un pipeline clínicamente validado de filtrado, segmentación y anotación.

Estas limitaciones no invalidan la utilidad técnica de las capturas, pero delimitan claramente qué conclusiones pueden extraerse de ellas.

## Conclusión

Las tres fuentes de señal ECG del TFG cumplen funciones diferentes y no deben tratarse como equivalentes.

El dataset de Kaggle se utiliza para cerrar una primera línea reproducible de **clasificación de latidos ECG**.

La MIT-BIH Arrhythmia Database original se utilizará posteriormente para desarrollar la línea de **detección y clasificación de ritmos cardíacos** sobre registros continuos y con un protocolo independiente.

Las capturas propias se utilizan como fuente de **validación técnica, inferencia e integración**, pero no constituyen actualmente un conjunto de validación clínica supervisada.

Mantener estas fuentes separadas permite conservar la trazabilidad del proyecto, evitar fugas metodológicas y presentar de forma correcta el alcance científico y técnico del TFG.
