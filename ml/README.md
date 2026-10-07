# Área de Machine Learning

Esta carpeta reúne las líneas experimentales de Machine Learning del TFG y la evidencia histórica asociada al desarrollo realizado.

La primera línea experimental aborda la **clasificación de latidos ECG segmentados** en las clases `N`, `S`, `V`, `F` y `Q` mediante el `ECG Heartbeat Categorization Dataset` de Kaggle, derivado de MIT-BIH.

La segunda línea experimental aborda la **clasificación de ritmos cardíacos** sobre registros ECG continuos de la MIT-BIH Arrhythmia Database original. Dispone del [protocolo #92](../docs/ml/issue_92_protocolo_ritmos_ecg.md) y de una asignación por grupos independiente del particionado de latidos. El dataset definitivo de ventanas y la comparación de modelos permanecen pendientes.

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

El [protocolo #92](../docs/ml/issue_92_protocolo_ritmos_ecg.md) fija para su versión inicial N frente a AFIB, MLII seleccionado por nombre, amplitud en mV y frecuencia de origen de 360 Hz. La cohorte experimental tiene 44 registros y 43 grupos. La asignación con semilla 42 está guardada en `ml/data/splits/mitbih_original/rhythm_protocol_v1.json`: 27/8/8 grupos y 28/8/8 registros para train/validation/test. 201/202 comparten grupo, sin concatenar señales ni relojes.

**Tutoría del 6 de octubre de 2026:** AFIB es prioritaria y el binario es el punto de partida. Como máximo se estudiarán 1–2 ritmos adicionales mediante soporte real de sujetos, registros, duración, episodios y ventanas utilizables en train/validation, sin utilizar test ni soporte global que lo incluya para decidir clases. No hay clases adicionales aceptadas ni se regenera o sobrescribe el split. Las [decisiones técnicas vigentes](../docs/architecture/decisiones_post_tutoria_2026-10-06.md) y la [propuesta revisada de Sprint 08](../docs/sprint/planSprint08_post_tutoria.md) recogen las dependencias.

La [auditoría #86](../docs/ml/issue_86_auditoria_mitbih_original.md) identifica la fuente canónica `ml/data/raw/mitbih_original/1.0.0/` y exploró el corpus completo antes de fijar la asignación. El test no fue completamente desconocido desde el inicio. Desde la asignación se reserva para la evaluación final y no se utiliza en la selección experimental.

El Sprint 07 está completado, incluidas #92–#97, conforme al [cierre](../docs/sprint/cierreSprint07.md). El dataset definitivo de ventanas todavía no está materializado. Sprint 08 comenzará por train/validation y reutilizará la asignación existente. Se compararán 5/10 s sobre instantes y población comunes de desarrollo. Treinta segundos queda como análisis secundario. La rejilla parte de la muestra 0, exige ventanas completas con pureza del 100 % y usa stride L como referencia. Stride L/2 solo podrá estudiarse en train, después de fijar duración y preparación. La cobertura, las exclusiones y la preparación definitiva se verificarán antes del entrenamiento comparativo.

Los índices de `ml/data/splits/mitbih_kaggle/` **no se reutilizarán** para esta segunda línea experimental.

El [Issue #95](../docs/ml/issue_95_candidatos_entorno_ritmos.md) preparó siete candidatos principales: Random Forest, SVM RBF, LightGBM, FCN/1D-CNN, BiLSTM, TCN y TST-Zerveas. Dummy es el control y PatchTST-clasificación es opcional. G2 permite empezar sin QRS. G1/RR exige validar XQRS en desarrollo, sin utilizar beats anotados como entrada del predictor. El presupuesto permanece acotado y no se retoman los doce clásicos de latidos. La comparación completa DL/Transformers se propone para Sprint 09.

| Trabajo tras la tutoría | Estado y condición |
|---|---|
| ECG sintético generado en el proyecto | Generación requerida como recurso controlado de desarrollo; método, ritmos, parámetros, etiquetas, semillas y usos por justificar. Entrenamiento/augmentación/pruebas dependerán de evidencia; Replay sintético es opcional. Los fixtures existentes no sustituyen esta tarea ni los sintéticos sustituyen automáticamente MIT-BIH. |
| 1–2 métodos publicados frente a propuesta propia | Selección pendiente de revisión de literatura y reproducibilidad. La matriz de familias de #95 no cumple por sí sola este objetivo; se compararán con dataset, particiones, clases, ventanas y evaluación comunes, dentro de un presupuesto de ensayos revisado explícitamente. |
| Localización temporal de episodios | Contrato e intervalos existentes; detección estimada de inicio/final/duración por estudiar. Macro-F1 sobre ventanas puras no valida límites de episodios ni rendimiento en transiciones. |

## Capturas experimentales del dispositivo

Las capturas almacenadas en `ml/data/real/` constituyen una fuente separada de señal ECG experimental.

El dispositivo utiliza una configuración de tres electrodos conectados a un módulo ECG cuya salida se adquiere mediante un único canal analógico en `A0`. La derivación concreta no está clínicamente confirmada y se mantiene identificada como `unknown`.

Estas capturas no disponen de etiquetas clínicas de referencia, por lo que no se utilizan como conjunto principal de entrenamiento supervisado ni para calcular métricas clínicas como accuracy o F1 frente a ground truth.

Su finalidad actual es comprobar técnicamente la adquisición, transmisión, almacenamiento, visualización e integración de la cadena de datos. Tras la tutoría, su presencia en IA debe estudiarse explícitamente: inferencia, comparación de dominio, evaluación técnica o adaptación cuando pueda justificarse. Permanecen en cuentas ADC, sin conversión clínicamente validada a mV, con cadencia efectiva distinta de los 360 Hz de MIT-BIH; no se mezclan directamente ni reciben etiquetas clínicas inventadas. La inferencia exige un perfil de entrada compatible y justificado. En ausencia de ese perfil, `incompatible_input` o un estado equivalente es correcto. Este uso no constituye validación clínica.

Replay tendrá como fuentes principales capturas propias y MIT-BIH real anotado: este último permite contrastar predicción con referencia; las capturas sin ground truth solo permiten predicción experimental. El ECG sintético es un recurso adicional de desarrollo, con procedencia y aislamiento de particiones que deberán documentarse; su Replay es opcional.

El filtro visual RAW/FILTERED ON/OFF es un requisito funcional pendiente de implementación y no modifica la receta de preprocesamiento del modelo. HF/LF del tutor designan consignas extremas de FC (>200/<25 lpm), independientes de las zonas visuales y de las bandas espectrales; la FC máxima de referencia y `FN` siguen pendientes.

## Entorno y validación

El entorno histórico/base `.venv` y el entorno experimental `.venv-ritmos` están separados. Ambos utilizan Python 3.12.3. Sus versiones observadas se conservan en `ml/requirements-pre-issue95.lock.txt` y `ml/requirements-ritmos.lock.txt`, respectivamente, junto con los requisitos base de `requirements.txt`. PyTorch pertenece únicamente al entorno de ritmos. Los snapshots no se instalan conjuntamente ni garantizan reconstrucción idéntica en cualquier plataforma.

Los comandos para instalaciones nuevas y los límites de Linux x86_64, CUDA y Colab se documentan en [#95](../docs/ml/issue_95_candidatos_entorno_ritmos.md). La GPU está verificada mediante una operación tensorial, pero cada arquitectura requiere todavía su propia prueba de memoria y ejecución.

```bash
.venv/bin/python -m pip check
.venv-ritmos/bin/python -m pip check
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
