# TFG - Detección y clasificación de ritmos cardíacos en señales ECG mediante aprendizaje automático y desarrollo de una plataforma web interactiva

Este repositorio contiene el desarrollo del Trabajo Fin de Grado orientado a la detección y clasificación de ritmos cardíacos en señales ECG mediante aprendizaje automático y desarrollo de una plataforma web interactiva.

En esta primera fase del proyecto se trabajará con datasets públicos de ECG, comenzando por datos procedentes de Kaggle, con el objetivo de realizar una exploración inicial, preparar los datos y entrenar modelos clásicos de aprendizaje automático que sirvan como línea base.

## Estructura del proyecto

```text
ml/
├── data/
│   ├── raw/          # Datasets originales sin modificar
│   └── processed/    # Datos procesados generados a partir de los originales
├── notebooks/        # Notebooks de exploración, preparación y entrenamiento
├── models/           # Modelos entrenados
└── reports/          # Métricas, gráficas y resultados

docs/                 # Documentación técnica y seguimiento del TFG
```

## Dataset inicial

Para la primera fase experimental del TFG se utilizará el dataset público [ECG Heartbeat Categorization Dataset](https://www.kaggle.com/datasets/shayanfazeli/heartbeat), disponible en Kaggle.

Este dataset contiene señales ECG segmentadas y preprocesadas, derivadas de bases de datos biomédicas de referencia. En este sprint se utilizarán inicialmente los archivos correspondientes al subconjunto MIT-BIH:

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

Estos archivos servirán como base para la exploración inicial, la preparación de datos y el entrenamiento de modelos clásicos de aprendizaje automático.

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

## Organización de datos

Los datos originales se almacenan en:

```text
ml/data/raw/
```

Los datos procesados generados a partir de los originales se almacenan en:

```text
ml/data/processed/
```

Los modelos entrenados se guardarán en:

```text
ml/models/
```

Los resultados, métricas y gráficas generadas se almacenarán en:

```text
ml/reports/
```

## Entorno de trabajo

Para ejecutar los notebooks del proyecto se recomienda crear un entorno virtual de Python desde la raíz del repositorio:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

El entorno virtual `.venv/` no se sube al repositorio.

## Nota sobre los datos

Los archivos CSV originales del dataset no se incluyen en el repositorio debido a su tamaño. Para reproducir los experimentos, será necesario descargar el dataset desde Kaggle y colocar los archivos correspondientes en `ml/data/raw/`.

Los archivos procesados generados en `ml/data/processed/` tampoco se suben al repositorio, ya que pueden regenerarse ejecutando los notebooks del proyecto.