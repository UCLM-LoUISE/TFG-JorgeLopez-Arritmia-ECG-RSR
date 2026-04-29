# TFG - Detección y clasificación de ritmos cardíacos en señales ECG mediante aprendizaje automático y desarrollo de una plataforma web interactiva

Este repositorio contiene el desarrollo del Trabajo Fin de Grado orientado a la detección y clasificación de ritmos cardíacos en señales ECG mediante aprendizaje automático y desarrollo de una plataforma web interactiva.

En esta primera fase del proyecto se trabajará con datasets públicos de ECG, comenzando por datos procedentes de Kaggle, con el objetivo de realizar una exploración inicial, preparar los datos y entrenar modelos clásicos de aprendizaje automático que sirvan como línea base.

## Estructura inicial

```text
ml/
├── data/
│   ├── raw/          # Datasets originales sin modificar
│   └── processed/    # Datos procesados
├── notebooks/        # Notebooks de exploración y entrenamiento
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

## Organización de datos

Los datos originales se almacenan en:

```text
ml/data/raw/
```

Los datos procesados que se generen posteriormente se almacenarán en:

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

Los archivos CSV del dataset no se incluyen en el repositorio debido a su tamaño. Para reproducir los experimentos, será necesario descargar el dataset desde Kaggle y colocar los archivos correspondientes en `ml/data/raw/`.