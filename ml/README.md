# Área de Machine Learning

Esta carpeta reúne las líneas experimentales de Machine Learning del TFG y la evidencia histórica asociada al desarrollo realizado.

La primera línea experimental aborda la **clasificación de latidos ECG segmentados** en las clases `N`, `S`, `V`, `F` y `Q` mediante el `ECG Heartbeat Categorization Dataset` de Kaggle, derivado de MIT-BIH.

La segunda línea experimental abordará la **detección y clasificación de ritmos cardíacos** utilizando registros ECG continuos de la MIT-BIH Arrhythmia Database original distribuida por PhysioNet. Esta segunda línea contará con un protocolo experimental y un particionado independientes.

La guía metodológica y de reproducción completa se encuentra en [`docs/ml/README.md`](../docs/ml/README.md), y el protocolo vigente de clasificación de latidos en [`docs/ml/protocolo_experimental.md`](../docs/ml/protocolo_experimental.md).

El trabajo es experimental y no diagnóstico. Los resultados obtenidos con los datasets públicos no constituyen validación clínica y no deben extrapolarse directamente a las capturas propias del dispositivo.

## Estructura

```text
ml/
├── configs/       # Configuraciones declarativas de experimentos
├── data/
│   ├── manifests/ # Identidad, procedencia y esquema de datasets
│   ├── raw/       # Datos originales e inmutables
│   ├── processed/ # Datos transformados o derivados
│   ├── splits/    # Índices y metadatos de particiones reproducibles
│   └── real/      # Capturas experimentales del dispositivo
├── notebooks/
├── models/
├── reports/
├── src/
└── tests/
```

Los datos públicos originales, los derivados históricos, las capturas reales, los modelos y los informes se conservan localmente. Los manifiestos y las particiones reproducibles son artefactos pequeños y versionables cuando resultan necesarios para garantizar la trazabilidad experimental.

## Línea experimental 1: clasificación de latidos ECG

El flujo reproducible actual parte de:

```text
05_exploracion_dataset_ecg_v2.ipynb
              ↓
06_preparacion_particionado_ecg_v2.ipynb
              ↓
07_seleccion_modelos_clasicos_ecg_v2.ipynb
              ↓
08_evaluacion_final_modelo_clasico_ecg_v2.ipynb
```

Los notebooks `05` y `06` utilizan exclusivamente `mitbih_train.csv`.

`mitbih_test.csv` queda reservado dentro del nuevo protocolo para la evaluación final de configuraciones seleccionadas, aunque fue consultado y utilizado históricamente durante el Sprint 01. Por este motivo, no puede considerarse completamente ciego a escala global del proyecto.

Los modelos clásicos desarrollados para cerrar esta línea durante el Sprint 06 deben reutilizar los índices oficiales almacenados en:

```text
ml/data/splits/mitbih_kaggle/
```

y no deben generar nuevas divisiones arbitrarias.

La selección de modelos y configuraciones se realiza mediante validación, utilizando macro-F1 como métrica principal y complementándola con balanced accuracy, métricas por clase y matrices de confusión.

La línea de clásicos quedó completada en el [Issue #85](../docs/ml/issue_85_modelos_clasicos_ecg.md): LightGBM obtuvo macro-F1 final 0,921320 y balanced accuracy 0,902811. La reejecución de 07/08 con los artefactos locales existentes verifica y muestra la decisión congelada; no equivale a repetir todo el entrenamiento desde cero.

## Línea experimental 2: clasificación de ritmos cardíacos

La línea de ritmos utilizará la MIT-BIH Arrhythmia Database original y registros ECG continuos con contexto temporal.

El [Issue #86](../docs/ml/issue_86_auditoria_mitbih_original.md) ya registra y audita la fuente canónica `ml/data/raw/mitbih_original/1.0.0/`. La generación de ventanas y las particiones de ritmos siguen pendientes.

Esta línea dispondrá de un proceso independiente de:

- auditoría del dataset;
- selección de ritmos;
- selección de canal;
- generación de ventanas temporales;
- preprocesamiento;
- particionado por paciente o registro;
- entrenamiento;
- evaluación.

Los índices de `ml/data/splits/mitbih_kaggle/` **no se reutilizarán** para esta segunda línea experimental.

Sobre los registros continuos podrán estudiarse modelos clásicos de referencia y arquitecturas temporales o profundas como:

- 1D-CNN;
- RNN;
- LSTM;
- BiLSTM;
- TCN;
- TST;
- PatchTST.

## Capturas experimentales del dispositivo

Las capturas almacenadas en `ml/data/real/` constituyen una fuente separada de señal ECG experimental.

El dispositivo utiliza una configuración de tres electrodos conectados a un módulo ECG cuya salida se adquiere mediante un único canal analógico en `A0`. La derivación concreta no está clínicamente confirmada y se mantiene identificada como `unknown`.

Estas capturas no disponen de etiquetas clínicas de referencia, por lo que no se utilizan como conjunto principal de entrenamiento supervisado ni para calcular métricas clínicas como accuracy o F1 frente a ground truth.

Su finalidad es validar técnicamente la adquisición, transmisión, almacenamiento, inferencia e integración de los modelos seleccionados con la plataforma web.

## Entorno y validación

El entorno validado utiliza Python 3.12.3 y las versiones fijadas en `requirements.txt`.

```bash
.venv/bin/python -m pip check
.venv/bin/python -m unittest discover -s ml/tests -p "test_*.py"
```

Ejecución del flujo reproducible de clasificación de latidos desde kernel nuevo:

```bash
.venv/bin/python -m jupyter nbconvert --to notebook --execute --inplace \
  --ExecutePreprocessor.timeout=900 ml/notebooks/05_exploracion_dataset_ecg_v2.ipynb

.venv/bin/python -m jupyter nbconvert --to notebook --execute --inplace \
  --ExecutePreprocessor.timeout=900 ml/notebooks/06_preparacion_particionado_ecg_v2.ipynb
```

No se debe utilizar `--allow-errors`.

La documentación completa del protocolo reproducible se mantiene en `docs/ml/`.
