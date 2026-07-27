# Área de Machine Learning

Esta carpeta reúne el flujo experimental para clasificar latidos ECG segmentados y la evidencia histórica del Sprint 01. La guía metodológica y de reproducción completa está en [`docs/ml/README.md`](../docs/ml/README.md).

El trabajo es experimental y no diagnóstico. Los resultados obtenidos con el dataset público no validan directamente las señales continuas del dispositivo.

## Estructura

```text
ml/
├── configs/       # Configuraciones declarativas de futuros experimentos
├── data/
│   ├── manifests/ # Identidad, procedencia y esquema
│   ├── raw/       # Datos originales e inmutables
│   ├── processed/ # Datos transformados o derivados
│   ├── splits/    # Índices y metadatos de particiones
│   └── real/      # Capturas experimentales del dispositivo
├── notebooks/
├── models/
├── reports/
├── src/
└── tests/
```

Los datos públicos originales, derivados históricos, capturas reales, modelos e informes se conservan localmente. El manifiesto canónico y la partición oficial son artefactos pequeños y versionables.

## Flujo reproducible

Desde la raíz del repositorio:

```text
05_exploracion_dataset_ecg_v2.ipynb
              ↓
06_preparacion_particionado_ecg_v2.ipynb
              ↓
modelos clásicos, temporales y Transformers
```

El flujo `05`–`06` utiliza solo `mitbih_train.csv`. `mitbih_test.csv` queda reservado a partir del nuevo protocolo, aunque fue consultado históricamente en el Sprint 01.

## Entorno y validación

El entorno validado utiliza Python 3.12.3 y las versiones fijadas en `requirements.txt`.

```bash
.venv/bin/python -m pip check
.venv/bin/python -m unittest discover -s ml/tests -p "test_*.py"
```

Ejecución desde kernel nuevo:

```bash
.venv/bin/python -m jupyter nbconvert --to notebook --execute --inplace \
  --ExecutePreprocessor.timeout=900 ml/notebooks/05_exploracion_dataset_ecg_v2.ipynb

.venv/bin/python -m jupyter nbconvert --to notebook --execute --inplace \
  --ExecutePreprocessor.timeout=900 ml/notebooks/06_preparacion_particionado_ecg_v2.ipynb
```

No se debe usar `--allow-errors`. Los modelos posteriores deben reutilizar los índices de `ml/data/splits/mitbih_kaggle/` y no generar nuevas divisiones.
