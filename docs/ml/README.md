# Guía de reproducibilidad de Machine Learning

## Alcance

El flujo actual de Machine Learning estudia la **clasificación multiclase de latidos ECG ya segmentados** en las clases AAMI N, S, V, F y Q. Los CSV públicos contienen segmentos preprocesados y rellenados hasta 187 valores; no son registros MIT-BIH continuos ni capturas directas del dispositivo del TFG.

Los resultados son experimentales. No constituyen una validación clínica, no permiten diagnosticar y no deben extrapolarse directamente a ritmos continuos ni a las señales reales de tres derivaciones del dispositivo.

## Flujos experimentales

El repositorio conserva dos etapas con responsabilidades distintas:

| Etapa | Notebooks | Finalidad |
|---|---|---|
| Histórica, Sprint 01 | `01`–`04` | Exploración, preparación, entrenamiento y evaluación inicial de modelos clásicos. Se conserva como evidencia del trabajo realizado. |
| Reproducible | `05`–`06` | Caracterización del conjunto de desarrollo y creación de una partición fija de entrenamiento/validación para los Sprints 06 y 07. |

Los notebooks históricos no se reescriben. En ellos se consultó y se utilizó el conjunto de test para comparar y seleccionar modelos; por ello sus resultados son una referencia histórica, no el baseline oficial del nuevo protocolo.

El flujo reproducible se ejecuta en este orden:

1. `ml/notebooks/05_exploracion_dataset_ecg_v2.ipynb`
2. `ml/notebooks/06_preparacion_particionado_ecg_v2.ipynb`

El notebook `05` caracteriza exclusivamente el conjunto de desarrollo. El notebook `06` reutiliza la misma copia, detecta grupos de señales exactamente iguales y genera una única división reproducible. Ninguno entrena modelos.

## Organización

```text
ml/
├── README.md
├── configs/                         # Configuraciones declarativas de futuros experimentos
├── data/
│   ├── manifests/                   # Identidad, procedencia y esquema de datasets
│   │   └── mitbih_kaggle.json
│   ├── raw/                         # CSV originales e inmutables; solo locales
│   ├── processed/                   # Matrices o datasets derivados; solo locales
│   ├── splits/                      # Índices y metadatos de particiones reproducibles
│   │   └── mitbih_kaggle/
│   └── real/                        # Capturas del dispositivo, separadas del dataset público
├── notebooks/
├── models/                          # Modelos entrenados; generados localmente
├── reports/                         # Métricas, tablas y figuras; generadas localmente
├── src/
└── tests/
```

Responsabilidades:

- `raw/`: copias originales que no se modifican, mueven ni sobrescriben.
- `manifests/`: identidad canónica, procedencia, esquema, tamaño y SHA-256.
- `processed/`: datos transformados o matrices derivadas; no contiene la definición oficial del split.
- `splits/`: pertenencia reproducible a entrenamiento, validación y exclusión mediante índices.
- `real/`: capturas experimentales del dispositivo, sin mezclar con el dataset público.
- `configs/`: configuraciones de futuros entrenamientos; puede permanecer vacío hasta que exista una configuración real.

El manifiesto y los artefactos de `splits/` son pequeños, auditables y versionables. Los CSV originales, los seis derivados históricos de `processed/`, las capturas reales, los modelos y los informes se mantienen localmente y están excluidos de Git.

## Dataset y política de test

La fuente canónica de identidad es:

```text
ml/data/manifests/mitbih_kaggle.json
```

El manifiesto distingue:

- `mitbih_train.csv`: conjunto de **desarrollo** del que se derivan entrenamiento y validación;
- `mitbih_test.csv`: conjunto reservado en el nuevo flujo para la evaluación final de configuraciones ya seleccionadas.

Los notebooks `05` y `06` resuelven y verifican únicamente la entrada de desarrollo. La presencia de la identidad del test en el manifiesto no autoriza a abrirlo, calcular estadísticas ni utilizarlo en decisiones experimentales.

El test fue inspeccionado y utilizado en el Sprint 01, por lo que no es completamente ciego a escala global del proyecto. A partir del nuevo protocolo queda fuera del desarrollo y no puede intervenir en selección de modelos, transformaciones o hiperparámetros.

## Partición oficial

El notebook `06` persiste:

```text
ml/data/splits/mitbih_kaggle/
├── ecg_v2_split_indices.npz
└── ecg_v2_split_metadata.json
```

El NPZ contiene exclusivamente:

- `train_indices`
- `validation_indices`
- `excluded_indices`

Los metadatos enlazan la copia canónica, el manifiesto, el NPZ y las huellas independientes de cada vector. Los notebooks posteriores deben cargar estos índices y no crear divisiones nuevas.

La prueba independiente se ejecuta sin necesitar los CSV:

```bash
.venv/bin/python -m unittest discover -s ml/tests -p "test_*.py"
```

Si `mitbih_train.csv` está disponible localmente, la prueba también puede verificar su tamaño y SHA-256. El test reservado no se abre.

## Entorno reproducible

El entorno validado utiliza Python 3.12.3. Las dependencias directas están fijadas con versiones exactas en `requirements.txt`.

Desde la raíz:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
```

Los comandos del proyecto usan explícitamente `.venv/bin/python`; no dependen de que exista un alias global `python`.

Ejecución limpia de los notebooks:

```bash
.venv/bin/python -m jupyter nbconvert \
  --to notebook \
  --execute \
  --inplace \
  --ExecutePreprocessor.timeout=900 \
  ml/notebooks/05_exploracion_dataset_ecg_v2.ipynb

.venv/bin/python -m jupyter nbconvert \
  --to notebook \
  --execute \
  --inplace \
  --ExecutePreprocessor.timeout=900 \
  ml/notebooks/06_preparacion_particionado_ecg_v2.ipynb
```

No se debe utilizar `--allow-errors`.

## Reutilización en los Sprints 06 y 07

Todos los modelos clásicos, temporales y Transformers deben:

- cargar la misma copia canónica de desarrollo;
- reutilizar los índices oficiales;
- mantener validación separada de entrenamiento;
- omitir las muestras excluidas;
- ajustar cualquier transformación aprendida solo con entrenamiento;
- reservar el test hasta la evaluación final.

Las formas previstas son `(muestras, 187)` para modelos clásicos y `(muestras, 187, 1)` para modelos temporales. Añadir una dimensión de canal no cambia la pertenencia de las muestras.

## Limitaciones permanentes

- No existen identificadores de paciente ni de registro.
- No puede garantizarse independencia por sujeto entre entrenamiento y validación.
- La derivación, frecuencia de muestreo y unidades físicas no son inequívocas en los CSV.
- Los latidos ya están segmentados y preprocesados.
- El padding y la longitud útil pueden actuar como atajos predictivos.
- La agrupación solo detecta igualdad exacta de los 187 valores.
- Evitar duplicados exactos reduce una fuente concreta de fuga, pero no detecta segmentos distintos de una misma persona.
- El fuerte desbalanceo exige métricas por clase y macro-F1.
- El test fue consultado históricamente.
- El dataset público no equivale a las capturas continuas, sin etiquetas y de varias derivaciones del dispositivo.

## Documentación relacionada

- [Protocolo experimental](protocolo_experimental.md)
- [Auditoría del Sprint 01](auditoria_sprint_01.md)
- [Diferencias entre datos públicos y capturas reales](../data/diferencias_datos_ecg_reales_kaggle_mitbih.md)
