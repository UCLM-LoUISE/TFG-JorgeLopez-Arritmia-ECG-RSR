# Diferencias entre las fuentes de datos ECG del TFG

## Objetivo

Este documento distingue cuatro orígenes o recursos de datos del TFG; esta lista no equivale a cuatro fuentes de Replay:

1. el `ECG Heartbeat Categorization Dataset` de Kaggle, derivado de MIT-BIH y utilizado para el experimento de latidos individuales congelado en #85;
2. la MIT-BIH Arrhythmia Database original distribuida por PhysioNet, destinada a la futura detección y clasificación de ritmos cardíacos sobre registros continuos;
3. las capturas experimentales obtenidas con el dispositivo ECG desarrollado en el proyecto;
4. las señales ECG sintéticas que se generarán específicamente para el proyecto con un método reproducible todavía por seleccionar.

El objetivo es evitar que estas fuentes se presenten como equivalentes y justificar por qué requieren protocolos de preparación, particionado, entrenamiento y evaluación diferentes.

Ninguna de estas fuentes se utiliza con finalidad diagnóstica dentro del TFG. La ampliación procede de la tutoría del **06/10/2026**, documentada en las [decisiones post-tutoría](../architecture/decisiones_post_tutoria_2026-10-06.md) y el [plan revisado de Sprint 08](../sprint/planSprint08_post_tutoria.md).

Replay tendrá **dos fuentes principales: MIT-BIH original y capturas propias**. El ECG sintético será un recurso de desarrollo, entrenamiento/augmentación y pruebas según justificación, con Replay opcional. MIT-BIH contiene registros ECG reales de referencia; no se denomina sintético.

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

El [protocolo #92](../ml/issue_92_protocolo_ritmos_ecg.md), aceptado en el [cierre del Sprint 07](../sprint/cierreSprint07.md), es independiente del de latidos. Fija el punto de partida N frente a AFIB sobre MLII seleccionado por nombre y amplitud física en mV. La cohorte contiene 44 registros y 43 grupos. La [asignación persistida](../../ml/data/splits/mitbih_original/rhythm_protocol_v1.json), con semilla 42, distribuye 27/8/8 grupos y 28/8/8 registros en train/validation/test. 201/202 comparten grupo, sin concatenar sus señales ni relojes.

Tras la tutoría, AFIB permanece como arritmia prioritaria y N/AFIB como alcance inicial. Se estudiarán como máximo una o dos clases adicionales mediante auditoría de registros, grupos, duración, episodios y ventanas utilizables de desarrollo. No se afirma su viabilidad ni se amplían clases por el catálogo de etiquetas. El soporte futuro de test se reportará únicamente bajo un protocolo ya congelado; no se abrirán señales/anotaciones de test para decidir clases. Cualquier ampliación exige una revisión explícita del protocolo, manteniendo la asignación persistida salvo razón documentada.

La exploración de #86 cubrió el corpus completo antes del particionado. El test no fue completamente desconocido desde el inicio. Desde la asignación permanece reservado y no dirige la selección de ventanas, preparación, características o modelos.

El dataset definitivo de ventanas todavía no está materializado. Sprint 08 comienza por train/validation, reutilizando la asignación. Las alternativas principales de 5/10 s se compararán sobre instantes y población comunes de desarrollo. Treinta segundos queda como análisis secundario. Se conserva el origen de rejilla en la muestra 0 y la referencia de ventanas completas, puras y sin solapamiento. Stride L/2 solo podrá estudiarse en train después de fijar duración y preparación. Transiciones, desconocidos y ritmos ajenos al mapping vigente se excluyen de la métrica principal y contabilizan, sin convertirlos en N. Los intervalos originales deben conservarse para estudiar localización temporal, sin confundir una predicción de ventana con límites exactos de un episodio.

El [Issue #95](../ml/issue_95_candidatos_entorno_ritmos.md) delimita Random Forest, SVM RBF, LightGBM, FCN/1D-CNN, BiLSTM, TCN y TST-Zerveas como siete candidatos principales. Dummy es el control y PatchTST-clasificación es opcional. Dataset, preparación, cobertura y detector QRS cuando se utilice RR deben verificarse antes de ampliar la comparación.

El particionado de Kaggle almacenado en `ml/data/splits/mitbih_kaggle/` no se reutilizará en esta línea.

MIT-BIH también se contempla en Replay para demostrar experimentalmente predicciones temporales y compararlas con anotaciones conocidas. Esto permite mostrar ritmos alterados sin depender de capturarlos físicamente con el dispositivo. Señal, referencia y predicción serán entidades separadas; las anotaciones no entran en el predictor y el test no se utiliza para demostraciones de desarrollo.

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

Su uso técnico e integración ya previstos incluyen:

- validar la adquisición de señal;
- comprobar la transmisión MQTT;
- comprobar el almacenamiento;
- visualizar la señal en la plataforma;
- aplicar posteriormente inferencia con modelos seleccionados;
- estudiar latencia, estabilidad e integración extremo a extremo.

No se utilizarán para calcular métricas supervisadas como accuracy o F1 frente a un diagnóstico real mientras no exista ground truth clínico válido.

Tras la tutoría, su papel en IA debe estudiarse expresamente: comparación de dominio, evaluación técnica, inferencia y, solo con justificación metodológica, adaptación o entrenamiento. La señal propia permanece en cuentas ADC sin conversión clínicamente validada a mV; su cadencia observada, canal y derivación no son equivalentes a MIT-BIH. No se concatenan directamente las fuentes ni se inventan etiquetas supervisadas.

## 4. ECG sintético generado en el proyecto

La generación reproducible es un nuevo requisito confirmado como recurso de desarrollo, experimentación, pruebas y escenarios controlados. El método, ritmos, parámetros y papel en entrenamiento/augmentación permanecen pendientes de investigación. No se selecciona un generador por anticipado ni se afirma que mejorará el modelo. Replay sintético es opcional, no una tercera fuente funcional obligatoria.

Cada ejecución deberá documentar método y versión, configuración, semilla, parámetros controlados, frecuencia y unidades, origen de cualquier señal o plantilla utilizada, identidad/hashes y etiquetas o intervalos derivados de la generación. Las etiquetas de generación no son verdad clínica; conocer un parámetro no demuestra realismo fisiológico ni rendimiento sobre ECG real.

Si se justifican entrenamiento o augmentación, los sintéticos se incorporarán únicamente a train y los parámetros aprendidos se ajustarán en el training autorizado, también dentro de cada fold. Las variantes relacionadas por señal/plantilla de origen o familia de generación no podrán repartirse entre splits; disponer de semillas distintas no garantiza independencia. Se preservan validation/test reales y la asignación por sujetos/grupos. El test de ritmos no informa el método, parámetros ni selección de escenarios.

Los fixtures sintéticos existentes del visor y las simulaciones de adquisición siguen siendo pruebas técnicas; no constituyen todavía este recurso de ECG con ritmos/episodios documentados.

## 5. Comparativa general

| Aspecto | Kaggle derivado de MIT-BIH | MIT-BIH original | Capturas propias | ECG sintético del proyecto |
|---|---|---|---|---|
| Finalidad principal | Clasificación de latidos congelada en #85 | Clasificación de ritmos y Replay de referencia | Adquisición, integración y papel de IA por justificar | Desarrollo, pruebas y entrenamiento/augmentación si se justifican |
| Tipo de señal | Latidos segmentados | ECG real continuo | ECG real continuo experimental | Señal generada reproduciblemente |
| Unidad de análisis | Latido individual | Ventana o segmento temporal | Muestra/secuencia adquirida | Secuencia/episodio según método |
| Etiquetas | Clases `N/S/V/F/Q` | Anotaciones temporales de ritmo y otras anotaciones | Sin etiquetas clínicas | Etiquetas de generación; no validación clínica |
| Contexto temporal | No se conserva de forma útil entre filas | Sí | Sí | Se documentará |
| Identificadores de paciente/registro | No disponibles en los CSV | Registros y grupos operativos | Sujetos pseudónimos y sesiones | Ejecución, semilla y origen/familia |
| Canal/derivación | No inequívoco en el CSV | Canales documentados; MLII por nombre en #92 | Un canal A0, `lead=unknown`, cuentas ADC | Canal/unidades declarados por método |
| Frecuencia | No asumir desde el CSV sin procedencia | 360 Hz | Objetivo 200 Hz; cadencia observada y publicación distintas; conversión ADC no certificada | Parámetro explícito del generador |
| Uso para entrenamiento supervisado | Experimento congelado | Sí, en la línea de ritmos | No sin etiquetas válidas y protocolo específico | Pendiente; solo train si se justifica |
| Particionado | Índices de `mitbih_kaggle/` | Asignación por grupos de `rhythm_protocol_v1.json`; ventanas pendientes | Sin partición supervisada actual | Separación por origen/familia; sin contaminar splits reales |
| Papel en Replay | No es fuente del problema de ritmos | Fuente principal | Fuente principal | Opcional |

## 6. Diferencia en la unidad de análisis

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

### ECG sintético

La unidad de análisis y los intervalos etiquetados procederán del método de generación documentado. No se heredan características temporales, unidades o clases de otra fuente por compartir el formato de archivo.

## 7. Frecuencia de adquisición y transmisión del dispositivo

En el firmware actual, la frecuencia **objetivo o programada** de adquisición está configurada en aproximadamente **200 Hz**.

Esta cifra no debe confundirse con:

- la cadencia de lecturas registradas o de muestras finalmente retenidas/recibidas;
- la frecuencia física de conversión ADC, no certificada por estas capturas;
- la frecuencia de publicación MQTT;

Las capturas experimentales realizadas han mostrado una cadencia de muestras recibidas inferior a la frecuencia objetivo.

Además, el intervalo de publicación MQTT está configurado aproximadamente cada 100 ms, es decir, alrededor de 10 publicaciones por segundo.

La Issue #84 sustituyó la publicación de la última muestra por una FIFO estática de 512 lecturas y lotes de hasta 32 muestras. Se conservan índices y tiempos, y el contador `dropped_samples` hace visibles los descartes por desbordamiento. La aceptación local de un envío QoS 0 no constituye confirmación de entrega del broker.

Por tanto, deben distinguirse siempre cuatro conceptos:

1. **frecuencia objetivo de adquisición** configurada en firmware;
2. **cadencia de lecturas registradas o de muestras recibidas**, indicando el flujo medido;
3. **frecuencia de publicación MQTT**, que cuenta lotes, no muestras;
4. **frecuencia física de conversión ADC**, no certificada por los índices y marcas temporales de las capturas.

La validación física final es `session_016`: 15.613 muestras recibidas en 83,451 s, 187,080 muestras/s y 61 descartes nuevos, equivalentes al 0,389 % del rango de índices. No demuestra adquisición sin pérdidas ni 200 Hz efectivos. Los bloqueos prolongados o acumulados WiFi/TLS pueden agotar la cola y quedan documentados como trabajo futuro en [el informe del #84](../architecture/issue_84_tolerancia_latencia.md#validación-física-final-session_016).

## 8. Implicaciones para el procesamiento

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

El protocolo inicial #92 ya fija la cohorte y los registros, la agrupación por sujetos, MLII, las clases N/AFIB, la interpretación de las anotaciones y el tratamiento de transiciones, desconocidos y otros ritmos, así como la asignación train/validation/test. Una posible ampliación de clases exige la auditoría y revisión documentadas en la sección 2.

En Sprint 08 queda pendiente materializar el dataset de ventanas, medir las exclusiones y la cobertura efectiva, comparar 5/10 s y fijar la preparación definitiva. El remuestreo, el filtrado y la normalización solo se incorporarán si se justifican sobre desarrollo.

### Capturas propias

Antes de cualquier análisis fisiológico avanzado será necesario considerar:

- calidad de señal;
- ruido y artefactos;
- línea base;
- posibles complejos QRS;
- cadencia de muestras recibidas;
- pérdidas o discontinuidades;
- derivación no confirmada;
- ausencia de ground truth clínico.

Su preparación para IA exige estudiar compatibilidad de dominio, continuidad y perfiles admisibles; no basta con normalizar amplitud para demostrar equivalencia con MIT-BIH. La inferencia propia seguirá siendo experimental y no diagnóstica.

### Filtro visual y preparación científica

La web debe ofrecer OFF/ON: señal RAW original frente a señal filtrada, sin destruir RAW. El filtro concreto y sus parámetros se elegirán mediante estudios de desarrollo. Este requisito visual es independiente del preprocesamiento de IA, que puede justificar una receta con o sin filtrado y debe mantenerse fijada por el modelo. El toggle visual nunca modifica esa receta.

## 9. Organización en el repositorio

La organización conceptual queda definida de la siguiente forma:

```text
ml/data/raw/        → datasets públicos originales e inmutables
ml/data/manifests/  → identidad, procedencia y esquema
ml/data/processed/  → datos públicos transformados o derivados
ml/data/splits/     → particiones reproducibles específicas de cada línea experimental
ml/data/real/       → capturas obtenidas con el dispositivo físico
```

Las distintas fuentes no deben mezclarse sin una transformación, justificación y protocolo experimental explícitos.

La ubicación y manifiestos de los futuros sintéticos se definirán con su protocolo; esta actualización no crea datos ni nuevas particiones.

## 10. Limitaciones actuales de las capturas propias

Las capturas reales presentan actualmente varias limitaciones:

- no tienen calidad clínica validada;
- la derivación se mantiene como `unknown`;
- proceden de un único canal analógico;
- dependen de la colocación de los electrodos;
- no contienen latidos segmentados de referencia;
- no contienen etiquetas clínicas;
- la cadencia de muestras recibidas puede diferir de la frecuencia objetivo;
- persisten descartes explícitos cuando los bloqueos acumulados WiFi/TLS desbordan la FIFO, y esta no recupera lecturas que nunca llegaron a adquirirse;
- no existe un pipeline clínicamente validado de filtrado, segmentación y anotación.

Estas limitaciones no invalidan la utilidad técnica de las capturas, pero delimitan claramente qué conclusiones pueden extraerse de ellas.

## Conclusión

Los cuatro orígenes o recursos de datos cumplen funciones diferentes y requieren trazabilidad independiente.

El experimento Kaggle de **clasificación de latidos ECG** permanece congelado en #85.

La MIT-BIH Arrhythmia Database original sustenta la línea de **clasificación de ritmos cardíacos**. Su protocolo y asignación por grupos quedaron fijados en Sprint 07. La construcción del dataset definitivo de ventanas y la experimentación comienzan en Sprint 08.

Las capturas propias se utilizan para **adquisición, validación técnica e integración**, y tendrán un papel investigado de IA con perfiles de entrada compatibles y justificados. No constituyen un conjunto de validación clínica supervisada.

El ECG sintético será un recurso reproducible de desarrollo, experimentación y entrenamiento/augmentación si se justifican, con etiquetas de generación y Replay opcional. Replay tendrá como fuentes principales registros reales de MIT-BIH y capturas propias; Directo representa adquisición real del dispositivo.

Mantener estas fuentes separadas permite conservar la trazabilidad del proyecto, evitar fugas metodológicas y presentar de forma correcta el alcance científico y técnico del TFG.
