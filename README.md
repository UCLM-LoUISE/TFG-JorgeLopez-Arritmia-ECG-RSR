# TFG - Detección y clasificación de ritmos cardíacos en señales ECG mediante aprendizaje automático y desarrollo de una plataforma web interactiva

Este repositorio contiene el desarrollo del Trabajo Fin de Grado orientado a la detección y clasificación de ritmos cardíacos en señales ECG mediante aprendizaje automático y al desarrollo posterior de una plataforma web interactiva.

En esta primera fase del proyecto se trabaja con datasets públicos de ECG, comenzando por datos procedentes de Kaggle. El objetivo inicial es realizar una exploración del dataset, preparar los datos y entrenar una primera batería de modelos de aprendizaje automático tradicional que sirvan como línea base para futuras mejoras.

## Estructura del proyecto

```text
ml/
├── data/
│   ├── raw/          # Datasets originales sin modificar
│   └── processed/    # Datos procesados generados a partir de los originales
├── notebooks/        # Notebooks de exploración, preparación y entrenamiento
├── models/           # Modelos entrenados generados localmente
└── reports/          # Métricas, gráficas y resultados generados localmente

docs/                 # Documentación técnica y seguimiento del TFG
```

## Dataset inicial

Para la primera fase experimental del TFG se utiliza el dataset público [ECG Heartbeat Categorization Dataset](https://www.kaggle.com/datasets/shayanfazeli/heartbeat), disponible en Kaggle.

Este dataset contiene señales ECG segmentadas y preprocesadas, derivadas de bases de datos biomédicas de referencia. En este sprint se utilizan inicialmente los archivos correspondientes al subconjunto MIT-BIH:

```text
ml/data/raw/
├── mitbih_train.csv
└── mitbih_test.csv
```

Cada fila representa un latido ECG segmentado. Las primeras columnas contienen los valores de la señal y la última columna contiene la etiqueta de clase.

Los archivos originales se mantienen localmente en `ml/data/raw/` y no se suben al repositorio debido a su tamaño.

## Archivos utilizados en el Sprint 1

* `mitbih_train.csv`: conjunto de entrenamiento.
* `mitbih_test.csv`: conjunto de prueba.

Estos archivos sirven como base para la exploración inicial, la preparación de datos y el entrenamiento de modelos de aprendizaje automático tradicional.

## Notebook de exploración inicial

El primer notebook del proyecto se encuentra en:

```text
ml/notebooks/01_exploracion_dataset_ecg.ipynb
```

Este notebook permite analizar la estructura inicial del dataset ECG, incluyendo:

* carga de los archivos `mitbih_train.csv` y `mitbih_test.csv`;
* dimensiones de los conjuntos de datos;
* separación entre características de entrada y etiquetas;
* identificación de la variable objetivo;
* número de clases disponibles;
* distribución de muestras por clase;
* análisis inicial del desbalanceo;
* comprobación del rango de valores de las señales;
* visualización de ejemplos de señales ECG;
* conclusiones iniciales sobre la adecuación del dataset para modelos clásicos.

## Notebook de preparación de datos

El segundo notebook del proyecto se encuentra en:

```text
ml/notebooks/02_preparacion_datos_modelos_clasicos.ipynb
```

Este notebook prepara los datos ECG para su uso posterior con modelos clásicos de aprendizaje automático. Las operaciones realizadas son:

* carga de los archivos originales desde `ml/data/raw/`;
* separación explícita de variables predictoras (`X`) y variable objetivo (`y`);
* creación de los conjuntos `X_train`, `y_train`, `X_test` e `y_test`;
* conversión de las características a `float32`;
* conversión de las etiquetas a valores enteros;
* comprobación de valores nulos;
* comprobación de valores no finitos;
* verificación del rango de valores de las señales;
* comprobación de que los valores de las señales se encuentran en un rango compatible con una normalización previa;
* documentación del desbalanceo entre clases;
* guardado de los datos preparados en formato `.npz`, `.csv` y `.json`.

En esta fase no se aplica normalización adicional mediante `MinMaxScaler` ni `StandardScaler`, ya que el dataset utilizado contiene señales previamente segmentadas, preprocesadas y con valores en un rango compatible con normalización previa.

## Datos procesados generados

Al ejecutar el notebook de preparación se generan localmente los siguientes archivos:

```text
ml/data/processed/
├── mitbih_prepared_classic_ml.npz
├── mitbih_preparation_metadata.json
├── X_train_classic.csv
├── y_train_classic.csv
├── X_test_classic.csv
└── y_test_classic.csv
```

El archivo `.npz` permite cargar los arrays de forma eficiente desde Python. Los archivos `.csv` facilitan la inspección manual y la trazabilidad del proceso. El archivo `.json` almacena metadatos sobre la preparación realizada.

Estos archivos no se suben al repositorio porque son datos derivados y pueden regenerarse ejecutando el notebook correspondiente.

## Notebook de entrenamiento de modelos baseline

El tercer notebook del proyecto se encuentra en:

```text
ml/notebooks/03_entrenamiento_modelos_clasicos_baseline.ipynb
```

Este notebook entrena una primera batería de modelos de aprendizaje automático tradicional para la clasificación de latidos ECG. El objetivo de esta fase no es obtener todavía el modelo definitivo ni realizar una optimización exhaustiva de hiperparámetros, sino establecer una línea base comparativa entre distintas familias de modelos.

Los modelos incluidos son:

* `DummyClassifier`, como modelo de referencia mínimo;
* Regresión Logística;
* Gaussian Naive Bayes;
* Árbol de Decisión;
* KNN;
* Random Forest;
* SVM lineal;
* Bagging;
* AdaBoost;
* Gradient Boosting;
* XGBoost;
* LightGBM.

Para cada modelo se calculan métricas iniciales de clasificación sobre el conjunto de test:

* accuracy;
* precision macro y weighted;
* recall macro y weighted;
* F1-score macro y weighted;
* matriz de confusión;
* tiempo de entrenamiento;
* tiempo de predicción.

Debido al desbalanceo entre clases, la comparación no debe basarse únicamente en la accuracy. Se presta especial atención a las métricas macro, ya que permiten valorar mejor el comportamiento del modelo en clases minoritarias.

## Resultados y modelos generados

Al ejecutar el notebook de entrenamiento se generan localmente los modelos entrenados en:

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

También se genera una estructura organizada de resultados en:

```text
ml/reports/baseline_classic_models/
├── summary/
│   └── resultados_modelos_clasicos_baseline.csv
├── classification_reports/
│   └── classification_report_<modelo>.csv
├── confusion_matrices/
│   ├── csv/
│   │   └── confusion_matrix_<modelo>.csv
│   └── png/
│       └── confusion_matrix_<modelo>.png
├── figures/
│   ├── comparacion_f1_macro_modelos_baseline.png
│   └── comparacion_tiempos_entrenamiento_modelos_baseline.png
└── metadata/
    └── metadata_entrenamiento_modelos_clasicos_baseline.json
```

Estos archivos no se suben al repositorio porque son resultados derivados y pueden regenerarse ejecutando los notebooks correspondientes.

## Resumen de la ejecución inicial de modelos

En la ejecución inicial del notebook de entrenamiento se entrenaron los modelos sobre el conjunto completo de entrenamiento, con 87.554 muestras, y se evaluaron sobre el conjunto de test, con 21.892 muestras.

Los mejores resultados iniciales según F1-score macro fueron:

| Modelo | Accuracy | F1 macro | F1 weighted | Tiempo entrenamiento |
|---|---:|---:|---:|---:|
| LightGBM | 0.9697 | 0.8781 | 0.9709 | 42.95 s |
| KNN | 0.9747 | 0.8680 | 0.9737 | 0.02 s |
| Bagging | 0.9723 | 0.8637 | 0.9706 | 155.96 s |
| Random Forest | 0.9725 | 0.8602 | 0.9707 | 8.03 s |
| XGBoost | 0.9683 | 0.8533 | 0.9664 | 15.38 s |

Aunque KNN obtiene la mayor accuracy, LightGBM obtiene el mejor F1-score macro en esta ejecución inicial. Esto resulta relevante porque el dataset presenta un desbalanceo importante entre clases y las métricas macro permiten observar mejor el rendimiento sobre clases minoritarias.

Estos resultados deben interpretarse como una línea base inicial. La optimización de hiperparámetros, las técnicas avanzadas de balanceo de clases y la selección de características se plantean como fases posteriores del trabajo.

## Organización de datos

Los datos originales se almacenan en:

```text
ml/data/raw/
```

Los datos procesados generados a partir de los originales se almacenan en:

```text
ml/data/processed/
```

Los modelos entrenados se guardan localmente en:

```text
ml/models/
```

Los resultados, métricas y gráficas generadas se almacenan localmente en:

```text
ml/reports/
```

## Entorno de trabajo

Para ejecutar los notebooks del proyecto se recomienda crear un entorno virtual de Python desde la raíz del repositorio:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

El archivo `requirements.txt` incluye las dependencias necesarias para la fase actual del proyecto:

```text
numpy
pandas
matplotlib
scikit-learn
joblib
xgboost
lightgbm
jupyter
notebook
ipykernel
```

Opcionalmente, se puede registrar el entorno como kernel de Jupyter:

```bash
python -m ipykernel install --user --name tfg-ecg --display-name "Python (TFG ECG)"
```

El entorno virtual `.venv/` no se sube al repositorio.

## Ejecución recomendada

Para reproducir esta primera fase experimental se recomienda ejecutar los notebooks en el siguiente orden:

```text
1. ml/notebooks/01_exploracion_dataset_ecg.ipynb
2. ml/notebooks/02_preparacion_datos_modelos_clasicos.ipynb
3. ml/notebooks/03_entrenamiento_modelos_clasicos_baseline.ipynb
```

Antes de ejecutar los notebooks, los archivos `mitbih_train.csv` y `mitbih_test.csv` deben estar disponibles en `ml/data/raw/`.

## Nota sobre los datos y resultados generados

Los archivos CSV originales del dataset no se incluyen en el repositorio debido a su tamaño. Para reproducir los experimentos, será necesario descargar el dataset desde Kaggle y colocar los archivos correspondientes en `ml/data/raw/`.

Los archivos procesados generados en `ml/data/processed/` tampoco se suben al repositorio, ya que pueden regenerarse ejecutando los notebooks del proyecto.

Los modelos entrenados y los resultados generados en `ml/models/` y `ml/reports/` tampoco se suben al repositorio, ya que son artefactos derivados de la ejecución experimental.
