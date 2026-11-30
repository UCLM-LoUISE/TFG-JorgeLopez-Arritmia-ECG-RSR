# Documentación Sprint 1

**Fecha Sprint 01**: 27 de abril de 2026 - 4 de mayo de 2026

## Objetivo del sprint

El objetivo del Sprint 1 ha sido preparar la primera fase experimental del TFG, centrada en trabajar con un dataset público de señales ECG y en entrenar una primera batería de modelos baseline de aprendizaje automático para la clasificación de latidos.

Durante este sprint no se ha buscado obtener el modelo definitivo del sistema, sino construir una base técnica inicial que permita:

- organizar el repositorio del TFG de forma coherente;
- descargar y preparar un dataset ECG público;
- realizar una exploración inicial de las señales y sus clases;
- transformar los datos a un formato adecuado para modelos de aprendizaje automático tradicional;
- entrenar varios modelos baseline;
- evaluar e interpretar los resultados iniciales;
- dejar documentadas las principales conclusiones y limitaciones para planificar el siguiente sprint.

Esta fase constituye el punto de partida experimental del TFG antes de abordar tareas más avanzadas como la optimización de hiperparámetros, el balanceo de clases, la comparación con modelos de aprendizaje profundo o la integración con una plataforma web.

## Alcance real del sprint

El sprint se ha centrado en la parte de experimentación con datos ECG y modelos de aprendizaje automático tradicional. En concreto, se ha trabajado sobre el subconjunto MIT-BIH del dataset público utilizado, disponible en formato CSV.

El alcance real del Sprint 1 ha incluido:

- estructura inicial del repositorio;
- organización de carpetas para datos, notebooks, modelos y resultados;
- descarga y colocación local del dataset ECG;
- análisis exploratorio del dataset;
- preparación de los datos para modelos clásicos;
- entrenamiento de modelos baseline;
- evaluación comparativa de resultados;
- documentación del estado alcanzado.

Quedan fuera del alcance de este sprint:

- desarrollo completo del backend;
- creación del servicio FastAPI de inferencia;
- configuración completa de Docker Compose;
- integración con MongoDB o InfluxDB;
- desarrollo de la interfaz web en React;
- integración con señales reales procedentes del dispositivo ECG;
- entrenamiento de modelos de aprendizaje profundo;
- optimización exhaustiva de hiperparámetros;
- aplicación avanzada de técnicas de balanceo de clases;
- despliegue o uso en producción.

## Issues realizadas

Durante el Sprint 1 se han completado las siguientes issues:

| Issue | Título | Estado | Resultado principal |
|---:|---|---|---|
| #13 | Crear estructura inicial del repositorio para experimentación ML con ECG | Completada | Se creó una estructura base para datos, notebooks, modelos, resultados y documentación. |
| #21 | Descargar y organizar dataset ECG de Kaggle | Completada | Se descargaron y colocaron localmente `mitbih_train.csv` y `mitbih_test.csv` en `ml/data/raw/`. |
| #22 | Crear notebook de exploración inicial del dataset ECG | Completada | Se creó y ejecutó el notebook `01_exploracion_dataset_ecg.ipynb`. |
| #16 | Preparar datos ECG para modelos clásicos de aprendizaje automático | Completada | Se creó y ejecutó el notebook `02_preparacion_datos_modelos_clasicos.ipynb`. |
| #17 | Entrenar modelos baseline para clasificación ECG | Completada | Se creó y ejecutó el notebook `03_entrenamiento_modelos_clasicos_baseline.ipynb`. |
| #18 | Evaluar y documentar resultados iniciales de los modelos baseline | Completada | Se creó y ejecutó el notebook `04_evaluacion_resultados_modelos_clasicos.ipynb`. |
| #19 | Documentar cierre y retrospectiva del Sprint 1 | Completada | Se documenta el cierre del sprint mediante este archivo. |

No quedan issues parcialmente completadas dentro del alcance experimental del Sprint 1. Las tareas relacionadas con backend, Docker, servicios de inferencia y plataforma web se mantienen en el backlog para sprints posteriores.

## Issues pendientes o fuera de alcance

Durante el sprint se mantuvieron fuera del alcance algunas tareas relacionadas con la arquitectura completa del sistema, como:

- configuración inicial de Docker Compose;
- creación de un backend mínimo para la gestión del sistema ECG;
- integración de servicios;
- desarrollo de la plataforma web;
- integración con el dispositivo ECG real.

Estas tareas no se han considerado bloqueantes para el Sprint 1, ya que antes era necesario disponer de una base experimental sobre datos y modelos. Su incorporación se plantea para fases posteriores, una vez consolidado el flujo de datos y evaluación inicial.

## Estado del repositorio al cierre del sprint

Al cierre del Sprint 1, el repositorio cuenta con la siguiente estructura principal:

```text
.
├── backend
├── docs
├── LICENSE
├── ml
│   ├── configs
│   ├── data
│   │   ├── processed
│   │   └── raw
│   ├── models
│   ├── notebooks
│   │   ├── 01_exploracion_dataset_ecg.ipynb
│   │   ├── 02_preparacion_datos_modelos_clasicos.ipynb
│   │   ├── 03_entrenamiento_modelos_clasicos_baseline.ipynb
│   │   └── 04_evaluacion_resultados_modelos_clasicos.ipynb
│   ├── outputs
│   └── reports
├── README.md
└── requirements.txt
```

Las carpetas `ml/data/`, `ml/models/` y `ml/reports/` contienen archivos generados localmente. Estos archivos no deben subirse al repositorio porque son datos, modelos o resultados derivados de la ejecución experimental. Se pueden regenerar ejecutando los notebooks en el orden indicado.

## Dataset utilizado

El dataset utilizado durante este sprint ha sido el subconjunto MIT-BIH incluido en el dataset público [ECG Heartbeat Categorization Dataset](https://www.kaggle.com/datasets/shayanfazeli/heartbeat), disponible en Kaggle.

Los archivos utilizados han sido:

```text
ml/data/raw/
├── mitbih_train.csv
└── mitbih_test.csv
```

Cada fila representa un latido ECG segmentado. Las primeras 187 columnas contienen los valores de la señal y la última columna contiene la etiqueta de clase.

La estructura de los datos es la siguiente:

| Conjunto | Muestras | Columnas totales | Puntos de señal | Columna de etiqueta |
|---|---:|---:|---:|---:|
| Entrenamiento | 87.554 | 188 | 187 | 1 |
| Test | 21.892 | 188 | 187 | 1 |

Las clases presentes en el dataset son:

| Etiqueta | Clase | Descripción |
|---:|---|---|
| 0 | N | Latido normal |
| 1 | S | Latido supraventricular |
| 2 | V | Latido ventricular |
| 3 | F | Latido de fusión |
| 4 | Q | Latido desconocido o no clasificable |

## Análisis exploratorio

El análisis exploratorio se ha realizado en el notebook:

```text
ml/notebooks/01_exploracion_dataset_ecg.ipynb
```

Las comprobaciones principales realizadas han sido:

- carga correcta de `mitbih_train.csv` y `mitbih_test.csv`;
- verificación de dimensiones del conjunto de entrenamiento y test;
- separación entre variables predictoras y etiqueta;
- identificación de la columna objetivo;
- identificación de las cinco clases disponibles;
- análisis de la distribución de clases;
- comprobación de valores nulos;
- comprobación del rango de valores de las señales;
- visualización de ejemplos de señales ECG por clase.

La distribución de clases detectada ha sido:

| Clase | Descripción | Train | Test | Train (%) | Test (%) |
|---:|---|---:|---:|---:|---:|
| 0 | N - Latido normal | 72.471 | 18.118 | 82,77 % | 82,76 % |
| 1 | S - Latido supraventricular | 2.223 | 556 | 2,54 % | 2,54 % |
| 2 | V - Latido ventricular | 5.788 | 1.448 | 6,61 % | 6,61 % |
| 3 | F - Latido de fusión | 641 | 162 | 0,73 % | 0,74 % |
| 4 | Q - Latido desconocido/no clasificable | 6.431 | 1.608 | 7,35 % | 7,35 % |

La clase mayoritaria es la clase `0`, correspondiente a latidos normales. La clase minoritaria es la clase `3`, correspondiente a latidos de fusión. En el conjunto de entrenamiento, el ratio entre la clase mayoritaria y la minoritaria es aproximadamente `113,06`.

También se comprobó que los valores de las señales se encuentran en el rango `[0, 1]`, lo que indica que el dataset ya contiene señales en un rango compatible con una normalización previa.

## Preparación de datos

La preparación de datos se ha realizado en el notebook:

```text
ml/notebooks/02_preparacion_datos_modelos_clasicos.ipynb
```

Las operaciones realizadas han sido:

- carga de los archivos originales desde `ml/data/raw/`;
- separación de variables predictoras (`X`) y variable objetivo (`y`);
- creación de `X_train`, `y_train`, `X_test` e `y_test`;
- conversión de características a `float32`;
- conversión de etiquetas a enteros;
- comprobación de valores nulos;
- comprobación de valores no finitos;
- comprobación del rango de valores de las señales;
- documentación del desbalanceo de clases;
- guardado de los datos preparados en formato `.npz`, `.csv` y `.json`.

Los datos preparados tienen la siguiente forma:

| Array | Dimensiones | Tipo |
|---|---:|---|
| `X_train_final` | `(87554, 187)` | `float32` |
| `y_train_final` | `(87554,)` | `int64` |
| `X_test_final` | `(21892, 187)` | `float32` |
| `y_test_final` | `(21892,)` | `int64` |

Los archivos generados localmente son:

```text
ml/data/processed/
├── mitbih_prepared_classic_ml.npz
├── mitbih_preparation_metadata.json
├── X_train_classic.csv
├── y_train_classic.csv
├── X_test_classic.csv
└── y_test_classic.csv
```

No se ha aplicado una normalización adicional mediante `MinMaxScaler` ni `StandardScaler`, ya que las señales se encuentran previamente en el rango `[0, 1]`. Esta decisión permite mantener una preparación sencilla y evitar transformaciones innecesarias en una primera línea base.

## Modelos entrenados

El entrenamiento de modelos se ha realizado en el notebook:

```text
ml/notebooks/03_entrenamiento_modelos_clasicos_baseline.ipynb
```

El objetivo de este notebook ha sido obtener una primera comparación entre varias familias de modelos de aprendizaje automático tradicional. No se ha realizado una optimización exhaustiva de hiperparámetros, ya que el propósito era construir una línea base inicial.

Los modelos entrenados han sido:

| Familia | Modelos |
|---|---|
| Modelo de referencia | DummyClassifier |
| Modelos lineales | Regresión Logística, SVM lineal |
| Modelos bayesianos | Gaussian Naive Bayes |
| Modelos basados en vecinos | KNN |
| Árboles | Árbol de Decisión |
| Ensembles clásicos | Random Forest, Bagging, AdaBoost, Gradient Boosting |
| Ensembles avanzados | XGBoost, LightGBM |

Todos los modelos se entrenaron sobre el conjunto completo de entrenamiento, con `87.554` muestras, y se evaluaron sobre el conjunto de test, con `21.892` muestras.

Los modelos entrenados se guardaron localmente en:

```text
ml/models/baseline_classic_models/
├── dummyclassifier_baseline.joblib
├── regresion_logistica_baseline.joblib
├── gaussian_naive_bayes_baseline.joblib
├── arbol_de_decision_baseline.joblib
├── knn_baseline.joblib
├── random_forest_baseline.joblib
├── svm_lineal_baseline.joblib
├── bagging_baseline.joblib
├── adaboost_baseline.joblib
├── gradient_boosting_baseline.joblib
├── xgboost_baseline.joblib
└── lightgbm_baseline.joblib
```

Además, se generaron resultados locales en:

```text
ml/reports/baseline_classic_models/
├── summary/
├── classification_reports/
├── confusion_matrices/
├── figures/
└── metadata/
```

## Evaluación de resultados

La evaluación comparativa de resultados se ha realizado en el notebook:

```text
ml/notebooks/04_evaluacion_resultados_modelos_clasicos.ipynb
```

Este notebook no vuelve a entrenar modelos. Su objetivo es cargar los resultados generados durante el entrenamiento, compararlos de forma homogénea e interpretar el comportamiento de los modelos.

Las principales tareas realizadas han sido:

- carga de la tabla resumen de resultados;
- comparación global de modelos;
- ordenación de modelos por F1 macro;
- identificación del mejor modelo por F1 macro;
- identificación del mejor modelo por accuracy;
- comparación entre ambos criterios;
- análisis del coste computacional;
- análisis de métricas por clase;
- comparación entre LightGBM y KNN;
- análisis del efecto del desbalanceo;
- generación de matrices de confusión normalizadas;
- identificación de confusiones principales;
- generación de informe Markdown con conclusiones iniciales.

Los resultados de evaluación se guardaron localmente en:

```text
ml/reports/baseline_classic_models/evaluation/
├── summary/
├── figures/
├── per_class_analysis/
├── confusion_matrices/
├── markdown/
└── metadata/
```

## Resultados iniciales más relevantes

La comparación global de modelos, ordenada por F1 macro, fue la siguiente:

| Modelo | Accuracy | Precision macro | Recall macro | F1 macro | F1 weighted | Entrenamiento (s) | Predicción (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| LightGBM | 0,9697 | 0,8475 | 0,9154 | 0,8781 | 0,9709 | 20,30 | 0,1739 |
| KNN | 0,9747 | 0,9121 | 0,8328 | 0,8680 | 0,9737 | 0,03 | 3,7101 |
| Bagging | 0,9723 | 0,9459 | 0,8065 | 0,8637 | 0,9706 | 167,26 | 0,3703 |
| Random Forest | 0,9725 | 0,9498 | 0,7985 | 0,8602 | 0,9707 | 9,11 | 0,0796 |
| XGBoost | 0,9683 | 0,9370 | 0,7942 | 0,8533 | 0,9664 | 13,30 | 0,0172 |
| Gradient Boosting | 0,9644 | 0,9116 | 0,7617 | 0,8227 | 0,9621 | 1439,55 | 0,1762 |
| Árbol de Decisión | 0,9552 | 0,8143 | 0,8054 | 0,8098 | 0,9551 | 19,42 | 0,0040 |
| SVM lineal | 0,8795 | 0,6080 | 0,6983 | 0,6308 | 0,8872 | 30,63 | 0,0112 |
| Regresión Logística | 0,6748 | 0,4456 | 0,7657 | 0,4801 | 0,7383 | 54,91 | 0,0207 |
| AdaBoost | 0,8626 | 0,4657 | 0,3343 | 0,3715 | 0,8304 | 60,88 | 0,0827 |
| Gaussian Naive Bayes | 0,1916 | 0,3622 | 0,4537 | 0,1821 | 0,2039 | 0,12 | 0,0385 |
| DummyClassifier | 0,8276 | 0,1655 | 0,2000 | 0,1811 | 0,7495 | 0,00 | 0,0003 |

El mejor modelo según F1 macro fue **LightGBM**, con un valor de `0,8781`. El mejor modelo según accuracy fue **KNN**, con un valor de `0,9747`.

Esta diferencia es importante porque el dataset está fuertemente desbalanceado. La accuracy puede verse muy influida por la clase mayoritaria, mientras que el F1 macro permite valorar de forma más equilibrada el rendimiento en todas las clases.

El `DummyClassifier` obtuvo una accuracy de `0,8276`, a pesar de ser un modelo de referencia muy simple. Esto confirma que la accuracy no es suficiente para evaluar el rendimiento en este problema, ya que un modelo que favorezca la clase mayoritaria puede alcanzar un valor alto sin clasificar bien las clases minoritarias.

## Análisis por clase del mejor modelo

Para el modelo LightGBM, las métricas por clase fueron:

| Clase | Descripción | Precision | Recall | F1-score | Soporte |
|---:|---|---:|---:|---:|---:|
| 0 | N - Latido normal | 0,9903 | 0,9758 | 0,9830 | 18.118 |
| 1 | S - Latido supraventricular | 0,6306 | 0,8165 | 0,7116 | 556 |
| 2 | V - Latido ventricular | 0,9090 | 0,9517 | 0,9298 | 1.448 |
| 3 | F - Latido de fusión | 0,7302 | 0,8519 | 0,7863 | 162 |
| 4 | Q - Latido desconocido/no clasificable | 0,9777 | 0,9813 | 0,9795 | 1.608 |

La clase con mejor F1-score fue la clase `0`, correspondiente a latidos normales. La clase con peor F1-score fue la clase `1`, correspondiente a latidos supraventriculares.

Esto indica que, aunque LightGBM obtiene buenos resultados globales, existen diferencias relevantes entre clases. Las clases minoritarias siguen siendo más difíciles de clasificar, especialmente la clase `S`.

## Comparación entre LightGBM y KNN

La evaluación comparativa muestra que LightGBM y KNN se comportan de forma diferente:

- KNN obtiene la mayor accuracy global.
- LightGBM obtiene el mejor F1 macro.
- KNN alcanza un F1-score superior en la clase `S`.
- LightGBM mejora el recall en varias clases minoritarias.
- KNN presenta un tiempo de predicción mayor que LightGBM.
- LightGBM ofrece un comportamiento inicial más equilibrado si se prioriza el F1 macro.

Por este motivo, LightGBM se considera el mejor candidato inicial según el criterio principal de evaluación, aunque KNN también queda identificado como un modelo competitivo.

## Confusiones principales

En la matriz de confusión normalizada de LightGBM se observó que las confusiones más relevantes fueron:

| Clase real | Clase predicha | Casos | Porcentaje dentro de la clase real |
|---|---|---:|---:|
| S - Latido supraventricular | N - Latido normal | 95 | 17,09 % |
| F - Latido de fusión | N - Latido normal | 15 | 9,26 % |
| F - Latido de fusión | V - Latido ventricular | 9 | 5,56 % |
| V - Latido ventricular | N - Latido normal | 45 | 3,11 % |
| N - Latido normal | S - Latido supraventricular | 257 | 1,42 % |

La confusión más importante se produce entre la clase `S` y la clase `N`, ya que una parte de los latidos supraventriculares son clasificados como latidos normales. Este resultado es relevante para futuras fases del TFG, porque sugiere que las clases minoritarias requieren un análisis más detallado y posiblemente técnicas de mejora específicas.

## Problemas o limitaciones detectadas

Durante el Sprint 1 se han identificado las siguientes limitaciones:

1. **Desbalanceo fuerte entre clases.**  
   La clase normal representa más del 82 % de las muestras, mientras que la clase de fusión representa menos del 1 %. Esto condiciona la interpretación de la accuracy y obliga a considerar métricas macro y análisis por clase.

2. **La accuracy no es suficiente como métrica principal.**  
   El `DummyClassifier` obtiene una accuracy elevada por el peso de la clase mayoritaria. Por tanto, la comparación entre modelos debe apoyarse también en F1 macro, recall macro, informes por clase y matrices de confusión.

3. **Resultados todavía iniciales.**  
   Los modelos se han entrenado con configuraciones baseline. Todavía no se ha realizado una optimización exhaustiva de hiperparámetros ni una búsqueda sistemática de configuraciones óptimas.

4. **No se han aplicado técnicas avanzadas de balanceo.**  
   En esta fase no se han probado técnicas como `class_weight`, sobremuestreo, submuestreo o SMOTE. Estas técnicas podrían mejorar el comportamiento sobre clases minoritarias.

5. **No se ha realizado validación cruzada.**  
   La evaluación se ha realizado sobre el conjunto de test proporcionado por el dataset. Para estudiar mejor la estabilidad de los resultados sería recomendable incorporar validación cruzada o una partición de validación en fases posteriores.

6. **No se puede descartar completamente el sobreajuste.**  
   Una accuracy elevada en test no implica necesariamente que el modelo esté sobreentrenado, pero tampoco permite descartar completamente el sobreajuste. Para estudiarlo con más rigor sería necesario comparar métricas de entrenamiento y test, aplicar validación cruzada o evaluar con un conjunto externo.

7. **Coste computacional desigual entre modelos.**  
   Algunos modelos, como Gradient Boosting y Bagging, presentan tiempos de entrenamiento elevados en comparación con alternativas como Random Forest, XGBoost o LightGBM.

8. **El dataset ya está preprocesado.**  
   Aunque esto facilita la experimentación inicial, todavía queda pendiente trabajar con señales menos preparadas o procedentes de un dispositivo real para validar el comportamiento del sistema en condiciones más próximas al uso final.

9. **No se ha abordado todavía la integración con la plataforma web.**  
   La parte de backend, servicios de inferencia, almacenamiento temporal y visualización interactiva queda pendiente para sprints posteriores.

## Decisiones técnicas tomadas

Durante el sprint se han tomado las siguientes decisiones:

- Mantener los archivos originales en `ml/data/raw/` sin modificarlos.
- Guardar los datos preparados en `ml/data/processed/`.
- No aplicar normalización adicional al comprobar que los valores ya están en el rango `[0, 1]`.
- Mantener la división original train/test proporcionada por el dataset.
- Usar modelos baseline con configuraciones iniciales razonables.
- No realizar todavía una búsqueda exhaustiva de hiperparámetros.
- Incluir `DummyClassifier` como referencia mínima.
- Incluir modelos de varias familias para obtener una comparación inicial amplia.
- Añadir XGBoost y LightGBM como ensembles avanzados de aprendizaje automático tradicional.
- Guardar modelos y resultados localmente, pero mantenerlos fuera del control de versiones.
- Usar F1 macro como métrica principal de comparación por el desbalanceo entre clases.
- Documentar los resultados en notebooks y en archivos derivados dentro de `ml/reports/`.

## Conclusiones del sprint

El Sprint 1 ha permitido construir una base experimental sólida para el TFG. Se ha organizado el repositorio, se ha descargado y analizado un dataset ECG público, se han preparado los datos para modelos de aprendizaje automático tradicional, se han entrenado varios modelos baseline y se han evaluado sus resultados iniciales.

Los resultados muestran que los modelos ensemble ofrecen un comportamiento inicial competitivo. En particular, LightGBM obtiene el mejor F1 macro, mientras que KNN obtiene la mayor accuracy. Esta diferencia confirma que la selección del modelo no debe basarse únicamente en accuracy, especialmente en un problema con fuerte desbalanceo entre clases.

El análisis por clase muestra que las clases minoritarias siguen siendo más difíciles de clasificar. La clase `S`, correspondiente a latidos supraventriculares, presenta el peor F1-score en el modelo LightGBM. Además, una de las confusiones más relevantes consiste en clasificar latidos supraventriculares como latidos normales.

Por tanto, los resultados obtenidos deben entenderse como una línea base inicial. Son útiles para orientar el trabajo posterior, pero todavía no permiten considerar cerrado el problema de clasificación. Las siguientes fases deberán centrarse en mejorar la robustez del modelo, analizar el efecto del desbalanceo y preparar la integración progresiva con el sistema software del TFG.