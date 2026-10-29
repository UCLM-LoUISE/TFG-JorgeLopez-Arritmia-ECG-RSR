# Auditoría del trabajo de *machine learning* del Sprint 01

## Lectura de continuidad — 29/10/2026

Este documento mantiene su carácter de auditoría histórica: los usos de test y las limitaciones del Sprint 01 que describe no desaparecen con los experimentos posteriores. La línea de latidos tuvo después su ejecución reproducible y congelación en [#85](issue_85_modelos_clasicos_ecg.md). La clasificación de ritmos N/AFIB pertenece a otro protocolo y ya dispone de resultados de desarrollo, controles e integración experimental, consolidados en [el estado de IA del 29/10](estado_ia_ritmos_2026-10-29.md). No se extrapolan resultados de latidos a ritmos ni al dispositivo propio.

Esta nota actualiza la orientación de lectura, sin reejecutar análisis ni modificar el cuerpo histórico inferior. Las fechas, estados de Git, pruebas y decisiones que siguen corresponden a la auditoría original; no certifican el estado remoto actual.

**Trabajo Fin de Grado:** Detección y clasificación de ritmos cardíacos en señales ECG mediante aprendizaje automático y desarrollo de una plataforma web interactiva.  
**Autor del TFG:** Jorge López Gómez.  
**Documento:** Auditoría histórica del Sprint 01 (Issue #65).  
**Fecha de la auditoría:** 24 de julio de 2026.  
**Rama:** `docs/65-auditoria-ml-sprint-01`.  
**Documento complementario:** [`protocolo_experimental.md`](protocolo_experimental.md).


> Este documento tiene carácter de **auditoría y evidencia histórica**. No modifica, reejecuta ni sobrescribe los notebooks, datos, modelos ni resultados del Sprint 01. Todas las cifras, rutas y afirmaciones proceden de evidencias verificadas directamente sobre el repositorio en la fecha indicada. Cuando un dato no ha podido comprobarse, se marca de forma expresa como **no documentado** o **no verificable con los artefactos disponibles**.

---

## 1. Objetivo

Reconstruir, de forma trazable y basada en evidencias, el trabajo de *machine learning* realizado durante el Sprint 01 del TFG, con el fin de:

1. Documentar exactamente qué datos, transformaciones, particiones, modelos, hiperparámetros, métricas y criterios de evaluación se emplearon.
2. Identificar limitaciones metodológicas, posibles fugas de información y decisiones no documentadas.
3. Conservar los notebooks, modelos, métricas y resultados anteriores como evidencia histórica, sin alterarlos.
4. Servir de base al **protocolo experimental común** definido en [`protocolo_experimental.md`](protocolo_experimental.md), que aplicarán los issues posteriores del Sprint 05 (#73–#77) y los experimentos de los Sprints 06 y 07.

Esta auditoría **no** reconstruye el análisis exploratorio, **no** implementa el nuevo preprocesamiento y **no** entrena modelos nuevos. Esas tareas quedan reservadas para issues posteriores.

## 2. Alcance y exclusiones

### 2.1. Dentro del alcance

- Auditoría del *ECG Heartbeat Categorization Dataset* (subconjunto MIT-BIH): `mitbih_train.csv` y `mitbih_test.csv`.
- Auditoría de los cuatro notebooks históricos (`01`–`04`).
- Auditoría de los doce modelos clásicos entrenados y sus resultados.
- Verificación de integridad, distribución de clases, duplicados, *padding* y separación de conjuntos.
- Identificación de riesgos metodológicos y usos históricos del conjunto de test.
- Inventario de artefactos y tabla de decisiones.

### 2.2. Fuera del alcance (según el issue #65)

Entrenar modelos nuevos (clásicos, profundos o *Transformers*); ejecutar búsquedas de hiperparámetros; aplicar PCA o *clustering*; implementar el nuevo EDA o el nuevo pipeline; generar las particiones definitivas; realizar la evaluación final sobre `mitbih_test.csv`; modificar los archivos originales; eliminar, modificar o sobrescribir notebooks, modelos o resultados históricos; seleccionar un modelo definitivo; integrar modelos en la web; extraer conclusiones clínicas.

## 3. Metodología de la auditoría y entorno de verificación

Las comprobaciones cuantitativas se realizaron con scripts de solo lectura ejecutados fuera del árbol del repositorio (en un directorio temporal), sin escribir en `ml/data/`, `ml/models/` ni `ml/reports/`. Los archivos originales no se han modificado.

Entorno de verificación (entorno **actual**, 24/07/2026; véase el aviso de §6.3 sobre su diferencia con el entorno del Sprint 01):

| Componente | Versión (entorno actual, no necesariamente la del Sprint 01) |
|---|---|
| Python | 3.12.3 |
| NumPy | 2.4.4 |
| pandas | 3.0.2 |
| scikit-learn | 1.8.0 |
| XGBoost | 3.2.0 |
| LightGBM | 4.6.0 |
| joblib | 1.5.3 |

Ubicación temporal del sprint según Git: los commits del trabajo de ML del Sprint 01 abarcan del **28 de abril de 2026** al **2 de mayo de 2026** (véase §7.1). El cierre del sprint sitúa el período completo entre el 27 de abril y el 4 de mayo de 2026 (`docs/sprint/cierreSprint01.md`).

---

## 4. Descripción verificable del dataset

### 4.1. Origen y naturaleza

- **Dataset:** *ECG Heartbeat Categorization Dataset* (Kaggle, `shayanfazeli/heartbeat`), subconjunto **MIT-BIH**, derivado de la *MIT-BIH Arrhythmia Database* (PhysioNet).
- **Publicación de referencia:** Kachuee, M., Fazeli, S. y Sarrafzadeh, M. (2018). *ECG Heartbeat Classification: A Deep Transferable Representation* (citada en el notebook `01`).
- **Naturaleza:** cada fila representa **un latido ya segmentado y preprocesado**, no una señal ECG continua. Es, por tanto, un problema de **clasificación de latidos segmentados**, distinto de la clasificación de ritmos sobre señal continua (véase §13 y `docs/data/diferencias_datos_ecg_reales_kaggle_mitbih.md`).

> **Distinción MIT-BIH original vs. dataset derivado.** La *MIT-BIH Arrhythmia Database* original contiene registros ECG continuos de dos canales con anotaciones por latido y por paciente. El dataset utilizado en el TFG es una **derivación de terceros**: latidos extraídos, remuestreados, recortados/rellenados a longitud fija y normalizados, distribuidos como CSV sin cabecera y **sin identificadores de paciente, registro, canal ni derivación**. Ambos no son intercambiables.

### 4.2. Identificación de los archivos originales (manifiesto de integridad)

Valores verificados sobre la copia local en `ml/data/raw/` el 24/07/2026:

| Archivo | Filas | Columnas | Tamaño (bytes) | SHA-256 |
|---|---:|---:|---:|---|
| `mitbih_train.csv` | 87 554 | 188 | 411 503 800 | `ae4c80504ad1d0be5c3f1b3c6ef02851e4d1b05d05805fce2a73374f083a700e` |
| `mitbih_test.csv` | 21 892 | 188 | 102 892 400 | `f3fdb3fd318275e653fac082b617d8c1ef09fca619a0606dc22c863451c77333` |

- Los archivos **no tienen cabecera** (`header=None`); cada valor se almacena en notación científica de doble precisión.
- **Estos archivos no están versionados en Git** (excluidos por `.gitignore`, §5.2). El hash anterior identifica la copia local y debe incorporarse a un manifiesto reproducible en el issue #73 para fijar la copia canónica.

### 4.3. Estructura, columnas y longitud de señal

- **188 columnas** = **187 columnas de señal** (puntos temporales del latido) + **1 columna de etiqueta** (la última, índice 187).
- Longitud de señal: **187 puntos** por latido, longitud fija.
- **Frecuencia de muestreo:** la publicación de referencia (Kachuee et al., 2018) indica un remuestreo a **125 Hz** (187 muestras ≈ 1,496 s). **No verificable** a partir de los CSV: los archivos no contienen metadatos de frecuencia, unidades ni amplitud, y los notebooks del Sprint 01 **no la documentan**. Debe tratarse como valor externo, no como hecho comprobado en el repositorio.

### 4.4. Tipos de datos e integridad

Verificado sobre ambos archivos crudos:

| Comprobación | `mitbih_train.csv` | `mitbih_test.csv` |
|---|---|---|
| Tipo de todas las columnas (crudo) | `float64` | `float64` |
| Etiqueta (última columna) | `float64`, valores íntegros `{0,1,2,3,4}` | `float64`, valores íntegros `{0,1,2,3,4}` |
| Valores nulos (NaN) | 0 | 0 |
| Valores no finitos (±inf) | 0 | 0 |
| Rango de las características | `[0.0, 1.0]` | `[0.0, 1.0]` |
| Características fuera de `[0,1]` | ninguna | ninguna |

- La señal viene **normalizada al rango `[0,1]`** (normalización *min-max* por latido; el pico R queda en 1,0: la media de la primera columna es ≈0,89). Esta normalización **la aplica la fuente del dataset**, no el alumno.

### 4.5. Duplicados

Verificado con comparación exacta a doble precisión:

| Comprobación | Train | Test |
|---|---:|---:|
| Filas duplicadas exactas (características + etiqueta) | 0 | 0 |
| Filas duplicadas exactas (solo características) | 0 | 0 |
| Filas de test presentes también en train (coincidencia exacta, redondeo 6 decimales) | — | 0 |

- **No se detectan duplicados exactos** a precisión completa en ninguno de los dos archivos, ni solapamiento train↔test. Esta comprobación **no** se realizó en los notebooks del Sprint 01 (la exploración solo verificó nulos y rango); es un análisis añadido por esta auditoría. Debe repetirse formalmente en el nuevo EDA (#75). *Nota:* la ausencia de duplicados exactos no descarta duplicados aproximados o casi-idénticos, que requieren un análisis específico en #75.

### 4.6. Etiqueta y correspondencia con las clases AAMI

- **Columna de etiqueta:** última columna (índice 187). Verificado que **no** se emplea como característica de entrada: en la preparación (`02`) se separan `X = columnas 0..186` e `y = columna 187`; los archivos derivados `X_train_classic.csv` / `X_test_classic.csv` contienen 187 columnas (`t_000`…`t_186`) y la etiqueta se guarda aparte en `y_train_classic.csv` / `y_test_classic.csv` (columna `label`).
- **Mapeo de clases** (según el dataset, categorías AAMI):

| Código | Clase AAMI | Descripción |
|---:|:--:|---|
| 0 | **N** | Latido normal |
| 1 | **S** | Latido supraventricular ectópico |
| 2 | **V** | Latido ventricular ectópico |
| 3 | **F** | Latido de fusión |
| 4 | **Q** | Latido desconocido / no clasificable |

> La correspondencia código↔clase se toma de la documentación del dataset; **no es verificable internamente** desde los CSV (no contienen nombres de clase). Es la convención estándar de esta derivación y coincide con la usada de forma consistente en los cuatro notebooks.

### 4.7. Distribución de clases (absoluta y relativa)

| Código | Clase | Train (n) | Train (%) | Test (n) | Test (%) |
|---:|:--:|---:|---:|---:|---:|
| 0 | N | 72 471 | 82,77 % | 18 118 | 82,76 % |
| 1 | S | 2 223 | 2,54 % | 556 | 2,54 % |
| 2 | V | 5 788 | 6,61 % | 1 448 | 6,61 % |
| 3 | F | 641 | 0,73 % | 162 | 0,74 % |
| 4 | Q | 6 431 | 7,35 % | 1 608 | 7,35 % |
| — | **Total** | **87 554** | 100 % | **21 892** | 100 % |

- **Ratio de desbalanceo** (clase mayoritaria N / clase minoritaria F): **113,06** en train y **111,84** en test.
- Las proporciones por clase son **prácticamente idénticas** en train y test, lo que indica que la partición oficial mantiene la distribución (estratificación de facto). Esto no implica separación por paciente (§4.9).

### 4.8. *Padding* y posibles atajos predictivos

Los latidos tienen longitud variable y se rellenan con ceros al final hasta alcanzar 187 puntos. Verificado (train):

- **99,10 %** de las filas de train (99,14 % de test) contienen *padding* de ceros al final.
- Longitud efectiva (antes del relleno) por clase:

| Clase | n | Media | Desv. típica | Mediana | Mín | Máx |
|:--:|---:|---:|---:|---:|---:|---:|
| N | 72 471 | 110,81 | 27,18 | 106 | 17 | 187 |
| S | 2 223 | 113,91 | 39,23 | 107 | 22 | 187 |
| V | 5 788 | 118,17 | 34,91 | 114 | 27 | 187 |
| F | 641 | 78,83 | 13,91 | 78 | 29 | 187 |
| Q | 6 431 | 118,28 | 9,74 | 120 | 31 | 183 |

> **Hallazgo (atajo por *padding*).** La longitud efectiva del latido **depende de la clase**: la clase **F** presenta latidos claramente más cortos (mediana 78 frente a 106–120 del resto) y la clase **Q** una longitud muy homogénea (desv. típica 9,74). Por tanto, la **cantidad de relleno codifica información parcial de clase**, y un modelo podría apoyarse en el punto donde termina la señal en lugar de en su morfología. Es un **atajo predictivo verificado** que debe controlarse y documentarse en el EDA (#75) y en el diseño de las arquitecturas del Sprint 07 (p. ej. mediante enmascaramiento del *padding*).

### 4.9. Metadatos de paciente y separación independiente por paciente

- El dataset derivado **no conserva** identificadores de paciente, de registro, de canal ni de derivación. Verificado: las únicas columnas son 187 valores de señal + 1 etiqueta.
- **No es posible garantizar una separación independiente por paciente.** Al no existir identificadores, **no puede comprobarse** si latidos del mismo paciente aparecen simultáneamente en train y en test. El paradigma *inter-patient* (de Chazal) empleado como referencia en la literatura MIT-BIH **no es verificable** aquí.
- En consecuencia, esta auditoría **no afirma** que exista separación por paciente. Debe documentarse como limitación permanente (§13) y no debe reivindicarse independencia por paciente en la memoria del TFG.

### 4.10. Transformaciones aplicadas en el Sprint 01

Resumen de las transformaciones realmente aplicadas sobre los datos (detalle en §8):

| Transformación | ¿Aplicada? | Dónde | Observación |
|---|:--:|---|---|
| Separación características/etiqueta | Sí | `01`, `02` | Correcta; etiqueta no usada como *feature* |
| Conversión de tipos (`float32` / `int64`) | Sí | `02` | Reduce memoria; sin pérdida relevante |
| Normalización adicional (*scaler*) | **No** | `02` | Se decide no aplicar por estar ya en `[0,1]` |
| Balanceo por remuestreo (SMOTE, *over/under*) | **No** | — | No se aplica remuestreo |
| Ponderación de clases (`class_weight`) | **Sí (parcial)** | `03` | Usada en varios modelos; véase la inconsistencia documental de §9 |
| Segmentación de latidos | **No** (ya viene hecha) | — | El dataset ya está segmentado |
| Partición de validación | **No** | — | No se crea validación; se evalúa en test (§9) |

---

## 5. Inventario de artefactos históricos

### 5.1. Artefactos existentes

**Notebooks** (`ml/notebooks/`, versionados en Git):

| Notebook | Issue | Rol |
|---|:--:|---|
| `01_exploracion_dataset_ecg.ipynb` | #22 | Exploración inicial |
| `02_preparacion_datos_modelos_clasicos.ipynb` | #16 | Preparación de datos |
| `03_entrenamiento_modelos_clasicos_baseline.ipynb` | #17 | Entrenamiento de 12 modelos |
| `04_evaluacion_resultados_modelos_clasicos.ipynb` | #18 | Evaluación e interpretación |

**Datos** (`ml/data/`, **no versionados**):

| Artefacto | Descripción |
|---|---|
| `raw/mitbih_train.csv`, `raw/mitbih_test.csv` | Originales (§4.2) |
| `processed/mitbih_prepared_classic_ml.npz` | Arrays preparados (X/y train/test) |
| `processed/X_train_classic.csv`, `y_train_classic.csv`, `X_test_classic.csv`, `y_test_classic.csv` | Copia tabular de los datos preparados |
| `processed/mitbih_preparation_metadata.json` | Metadatos de preparación (contiene rutas absolutas, §9) |

**Modelos** (`ml/models/baseline_classic_models/`, **no versionados**): 12 archivos `*.joblib` (uno por modelo).

**Resultados** (`ml/reports/baseline_classic_models/`, **no versionados**): resumen (`summary/`), informes por clase (`classification_reports/`), matrices de confusión (`confusion_matrices/csv` y `/png`), figuras (`figures/`), metadatos (`metadata/`) y una subcarpeta `evaluation/` con las salidas del notebook `04` (figuras, análisis por clase, matrices normalizadas e informe Markdown).

**Datos reales** (`ml/data/real/`, **no versionados**, posteriores al Sprint 01): capturas MQTT del dispositivo físico (Sprint 03, junio de 2026). Se incluyen solo como contexto de la limitación «dataset público vs. dispositivo real» (§13); **no forman parte del Sprint 01**.

### 5.2. Estado de versionado (hallazgo crítico)

`.gitignore` excluye `ml/data/*`, `ml/models/*` y `ml/reports/*`, conservando únicamente los `.gitkeep`. Verificado con `git ls-files`:

| Directorio | Archivos versionados en Git |
|---|:--:|
| `ml/notebooks/` | 5 (los 4 notebooks + `.gitkeep`) |
| `ml/data/raw/` | 1 (solo `.gitkeep`) |
| `ml/data/processed/` | 1 (solo `.gitkeep`) |
| `ml/models/` | 1 (solo `.gitkeep`) |
| `ml/reports/` | 1 (solo `.gitkeep`) |

> **Riesgo:** los datos originales, los datos preparados, los **12 modelos** y **todas las métricas y figuras** existen **solo en la copia local** de este equipo. La «evidencia histórica» que el issue exige conservar **no está respaldada en el repositorio**. Si se pierde el equipo, se pierden. Esta auditoría preserva parte de esa evidencia transcribiéndola en tablas verificadas (§8). La política de versionado/archivado de la evidencia histórica debe resolverse en #73 (base reproducible) y #77 (cierre del sprint).

---

## 6. Reconstrucción del pipeline del Sprint 01

### 6.1. Flujo real y orden de ejecución

```text
mitbih_train.csv, mitbih_test.csv (ml/data/raw/, no versionados)
        │
        ▼
[01] Exploración  ──► (solo lectura; figuras en memoria, sin artefactos persistentes)
        │
        ▼
[02] Preparación  ──► ml/data/processed/{npz, X_*.csv, y_*.csv, metadata.json}
        │
        ▼
[03] Entrenamiento ─► ml/models/baseline_classic_models/*.joblib
        │             ml/reports/baseline_classic_models/{summary, classification_reports,
        │                                                 confusion_matrices, figures, metadata}
        ▼
[04] Evaluación   ──► ml/reports/baseline_classic_models/evaluation/{...}
```

Orden obligatorio: **01 → 02 → 03 → 04**. Dependencias: `03` requiere el `.npz` de `02` (con *fallback* a los CSV); `04` requiere el `summary`, los `classification_reports` y las `confusion_matrices` de `03`. Cada notebook localiza la raíz del proyecto con una función `find_project_root()` propia (sin rutas absolutas incrustadas en el código; §6.2).

### 6.2. Localización de rutas y dependencias del equipo

- Los notebooks `01` y `02` incluyen un *fallback* a `/mnt/data` (indicio de que su primera versión se preparó en un entorno tipo *code interpreter*). El *fallback* solo se activa si no se encuentra la raíz del repositorio, por lo que **no rompe** la ejecución local, pero es una dependencia de entorno que conviene retirar en la reorganización (#73/#74).
- **No hay rutas absolutas incrustadas en el código** de los notebooks. Sí existe una **ruta absoluta en un artefacto generado**: `ml/data/processed/mitbih_preparation_metadata.json` almacena `raw_files.train`/`raw_files.test` como rutas absolutas del equipo del autor (`/home/jorgegmen/...`). Es un metadato dependiente de la máquina (§9).

### 6.3. Reproducibilidad del entorno

- Semilla común `RANDOM_STATE = 42` fijada en los cuatro notebooks.
- `requirements.txt` **no fija versiones** (lista paquetes sin *pin*). No se registró un *lock* de versiones ni el hardware en el momento del experimento.
- Los `kernelspec` de los notebooks indican Python 3.12.3, pero **las versiones exactas de las librerías del Sprint 01 no están registradas**. El entorno de §3 es el actual y **puede diferir** del original; por tanto, las cifras históricas (§8) deben tratarse como resultado de **una única ejecución no reproducible bit a bit**.

---

## 7. Auditoría de los notebooks históricos

### 7.1. Cronología (Git)

| Fecha | Commit | Notebook / acción |
|---|---|---|
| 2026-04-28 | `bae0ffb` | Estructura inicial de experimentación ML |
| 2026-04-29 | `53d2bc6` | `01` Exploración |
| 2026-04-30 | `5484c2d` | `02` Preparación |
| 2026-05-01 | `bc8261e` | `03` Entrenamiento |
| 2026-05-01 | `13c9268` | `04` Evaluación |
| 2026-05-01/02 | `58d6e17`, `5505411`, `5d3e6bc` | Correcciones y limpieza de notebooks |

### 7.2. Ficha por notebook

#### `01_exploracion_dataset_ecg.ipynb` — Exploración (Issue #22)
- **Objetivo:** comprender la estructura del dataset (dimensiones, clases, distribución, rango, ejemplos de señal).
- **Entradas:** `mitbih_train.csv`, `mitbih_test.csv`.
- **Salidas:** ninguna persistente (figuras en memoria). No modifica datos.
- **Semilla:** `RANDOM_STATE = 42` (muestreo de amplitudes).
- **Correcto:** separación X/y correcta; identificación de clases y desbalanceo; verificación de nulos y rango; no altera originales.
- **Riesgos / carencias:** no comprueba duplicados; no documenta frecuencia de muestreo, unidades ni *padding*; asume la correspondencia de clases sin fuente interna.
- **Estado de ejecución:** contadores de celda 1–20 (kernel limpio).

#### `02_preparacion_datos_modelos_clasicos.ipynb` — Preparación (Issue #16)
- **Objetivo:** preparar `X/y` para modelos clásicos y persistir datos derivados.
- **Entradas:** `mitbih_train.csv`, `mitbih_test.csv`.
- **Salidas:** `mitbih_prepared_classic_ml.npz`, `X_/y_*_classic.csv`, `mitbih_preparation_metadata.json`.
- **Semilla:** `RANDOM_STATE = 42`.
- **Particiones:** **conserva la partición oficial train/test** del dataset; **no crea validación**.
- **Normalización / balanceo:** ninguna adicional; se documenta el desbalanceo pero no se corrige.
- **Correcto:** conversión de tipos con aserciones de integridad (formas, finitud, clases); no modifica originales.
- **Riesgos / carencias:** genera un metadato con **rutas absolutas**; el propio notebook afirma que los derivados «no deben subirse al repositorio», lo que es coherente con `.gitignore` pero deja la evidencia sin versionar (§5.2).
- **Estado de ejecución:** contadores 1–20 (kernel limpio).

#### `03_entrenamiento_modelos_clasicos_baseline.ipynb` — Entrenamiento (Issue #17)
- **Objetivo:** entrenar 12 modelos clásicos como línea base y guardar modelos, métricas y matrices de confusión.
- **Entradas:** `mitbih_prepared_classic_ml.npz` (o CSV como *fallback*).
- **Salidas:** 12 `*.joblib`; `summary/resultados_...csv`; 12 `classification_report_*.csv`; 12 matrices de confusión (CSV+PNG); figuras; `metadata_entrenamiento_...json`.
- **Semilla:** `RANDOM_STATE = 42` en todos los modelos que la admiten.
- **Partición de entrenamiento:** conjunto completo de train (87 554). Opción `USE_SAMPLE_FOR_EXPENSIVE_MODELS = False` (no se submuestrea).
- **Evaluación:** **sobre `mitbih_test.csv`** (21 892). **No existe partición de validación.**
- **Selección del «mejor modelo»:** se elige por **F1 macro calculado sobre el conjunto de test** (celda de selección). ➜ **fuga de selección** (§9).
- **Balanceo:** `class_weight="balanced"` (o `balanced_subsample`) en Regresión Logística, Árbol de Decisión, Random Forest, SVM lineal y LightGBM; sin remuestreo.
- **Estado de ejecución:** contadores 1–20 (kernel limpio).

#### `04_evaluacion_resultados_modelos_clasicos.ipynb` — Evaluación (Issue #18)
- **Objetivo:** interpretar los resultados de `03` sin reentrenar.
- **Entradas:** `summary`, `classification_reports`, `confusion_matrices/csv` de `03`.
- **Salidas:** `evaluation/{summary, figures, per_class_analysis, confusion_matrices, markdown, metadata}`; informe `informe_evaluacion_modelos_clasicos_baseline.md`; `metadata` con `generated_at = 2026-05-01T20:54:05`.
- **Correcto:** no reentrena (no introduce fuga adicional); prioriza F1 macro y matrices normalizadas; análisis por clase y de confusiones.
- **Riesgos / carencias:** hereda la fuga de selección de `03` (todo el análisis se apoya en el test); **estado de kernel no limpio** — sus celdas tienen contadores de ejecución **60–80**, lo que evidencia que la versión guardada **no se ejecutó desde un reinicio limpio** («Restart & Run All»), sino sobre un kernel con 59 ejecuciones previas. Es un riesgo de reproducibilidad (posible dependencia de estado previo).

---

## 8. Auditoría de los doce modelos clásicos

Todos los modelos comparten: entrenamiento sobre el train completo (87 554), evaluación sobre el test completo (21 892), `random_state = 42` y **el mismo (mal) protocolo**: métricas medidas sobre el conjunto de test, sin validación. Las cifras se transcriben verbatim de `ml/reports/baseline_classic_models/summary/resultados_modelos_clasicos_baseline.csv` y de los `classification_report_*.csv` (verificadas por esta auditoría; el macro-F1 recomputado a partir de los informes por clase coincide con el resumen).

### 8.1. Hiperparámetros históricos (del notebook `03`)

| Modelo | Configuración registrada |
|---|---|
| DummyClassifier | `strategy="most_frequent"` |
| Regresión Logística | `max_iter=1000`, `class_weight="balanced"` |
| Gaussian Naive Bayes | por defecto |
| Árbol de Decisión | `class_weight="balanced"` |
| KNN | `n_neighbors=5`, `weights="distance"`, `metric="minkowski"` |
| Random Forest | `n_estimators=100`, `max_features="sqrt"`, `class_weight="balanced_subsample"` |
| SVM lineal | `LinearSVC`, `class_weight="balanced"`, `max_iter=5000` |
| Bagging | `n_estimators=50` |
| AdaBoost | `n_estimators=50`, `learning_rate=1.0` |
| Gradient Boosting | `n_estimators=100`, `learning_rate=0.1`, `max_depth=3` |
| XGBoost | `n_estimators=100`, `lr=0.1`, `max_depth=4`, `subsample=0.8`, `colsample_bytree=0.8`, `hist` |
| LightGBM | `n_estimators=200`, `lr=0.05`, `num_leaves=31`, `class_weight="balanced"` |

### 8.2. Tabla comparativa (resultados históricos sobre el conjunto de test)

Ordenada por **F1 macro** (criterio principal declarado). Tiempos medidos en el equipo del autor durante el Sprint 01 (no comparables entre máquinas).

| Modelo | Accuracy | Bal. acc.* | Precision macro | Recall macro | **F1 macro** | F1 weighted | Fit (s) | Predict (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| LightGBM | 0,9697 | 0,9154 | 0,8475 | 0,9154 | **0,8781** | 0,9709 | 20,30 | 0,1739 |
| KNN | 0,9747 | 0,8328 | 0,9121 | 0,8328 | **0,8680** | 0,9737 | 0,03 | 3,7101 |
| Bagging | 0,9723 | 0,8065 | 0,9459 | 0,8065 | **0,8637** | 0,9706 | 167,26 | 0,3703 |
| Random Forest | 0,9725 | 0,7985 | 0,9498 | 0,7985 | **0,8602** | 0,9707 | 9,11 | 0,0796 |
| XGBoost | 0,9683 | 0,7942 | 0,9370 | 0,7942 | **0,8533** | 0,9664 | 13,30 | 0,0172 |
| Gradient Boosting | 0,9644 | 0,7617 | 0,9116 | 0,7617 | **0,8227** | 0,9621 | 1439,55 | 0,1762 |
| Árbol de Decisión | 0,9552 | 0,8054 | 0,8143 | 0,8054 | **0,8098** | 0,9551 | 19,42 | 0,0040 |
| SVM lineal | 0,8795 | 0,6983 | 0,6080 | 0,6983 | **0,6308** | 0,8872 | 30,63 | 0,0112 |
| Regresión Logística | 0,6748 | 0,7657 | 0,4456 | 0,7657 | **0,4801** | 0,7383 | 54,91 | 0,0207 |
| AdaBoost | 0,8626 | 0,3343 | 0,4657 | 0,3343 | **0,3715** | 0,8304 | 60,88 | 0,0827 |
| Gaussian Naive Bayes | 0,1916 | 0,4537 | 0,3622 | 0,4537 | **0,1821** | 0,2039 | 0,12 | 0,0385 |
| **DummyClassifier** *(control)* | 0,8276 | 0,2000 | 0,1655 | 0,2000 | **0,1811** | 0,7495 | 0,00 | 0,0003 |

\* *Balanced accuracy* = *recall macro* (media de sensibilidades por clase); no figura como columna propia en el CSV histórico, pero es igual al `recall_macro` registrado y se incluye aquí por transparencia.

### 8.3. Métricas por clase (F1-score) de los doce modelos

| Modelo | N | S | V | F | Q |
|---|---:|---:|---:|---:|---:|
| LightGBM | 0,9830 | 0,7116 | 0,9298 | 0,7863 | 0,9795 |
| KNN | 0,9868 | 0,7578 | 0,9245 | 0,6977 | 0,9731 |
| Bagging | 0,9849 | 0,7337 | 0,9200 | 0,7168 | 0,9633 |
| Random Forest | 0,9846 | 0,7374 | 0,9208 | 0,6906 | 0,9674 |
| XGBoost | 0,9823 | 0,7124 | 0,8993 | 0,7117 | 0,9606 |
| Gradient Boosting | 0,9803 | 0,7154 | 0,8820 | 0,5830 | 0,9528 |
| Árbol de Decisión | 0,9758 | 0,6697 | 0,8602 | 0,6019 | 0,9414 |
| SVM lineal | 0,9345 | 0,5014 | 0,4942 | 0,3260 | 0,8981 |
| Regresión Logística | 0,7778 | 0,2386 | 0,4197 | 0,1516 | 0,8131 |
| AdaBoost | 0,9235 | 0,0000 | 0,3454 | 0,0000 | 0,5886 |
| Gaussian Naive Bayes | 0,2067 | 0,2225 | 0,1927 | 0,1029 | 0,1856 |
| DummyClassifier | 0,9057 | 0,0000 | 0,0000 | 0,0000 | 0,0000 |

### 8.4. Comportamiento en clases minoritarias y control negativo

- **DummyClassifier (control negativo):** predice siempre N; su matriz de confusión histórica confirma F1 = 0 en S, V, F y Q, con accuracy 0,8276 (= proporción de la clase N). Cualquier modelo cuyo **F1 macro** no supere claramente **0,1811** no aporta valor. AdaBoost (0,3715) y Gaussian NB (0,1821) apenas superan (o igualan) al control y deben considerarse **no válidos** como candidatos.
- **Clase más difícil:** la **S** (supraventricular) es la de peor F1 en el mejor modelo (LightGBM, F1_S = 0,7116). La confusión histórica dominante es **S→N** (95 de 556 casos, 17,09 % de la clase S en LightGBM), coherente con la matriz de confusión guardada.
- **F** (fusión) es la clase con menor soporte (162 en test) y F1 volátil entre modelos (0,00–0,79); su comportamiento debe interpretarse con cautela por el bajo soporte y por el atajo de *padding* (§4.8).

### 8.5. Diferenciación por rol experimental

| Rol | Modelos |
|---|---|
| **Control negativo** | DummyClassifier |
| **No válidos** (≈ o por debajo del control) | Gaussian Naive Bayes, AdaBoost |
| **Referencias históricas / candidatos** (superan ampliamente el control) | LightGBM, KNN, Bagging, Random Forest, XGBoost, Gradient Boosting, Árbol de Decisión |
| **Intermedios** (mejoran el control pero con F1 macro bajo) | SVM lineal, Regresión Logística |

> **Advertencia de comparabilidad.** Todas las cifras de §8 se obtuvieron **midiendo sobre el conjunto de test y seleccionando el mejor modelo sobre ese mismo conjunto** (§9). Son **resultados históricos exploratorios**, **no** una evaluación limpia. No deben compararse directamente con los resultados que se obtengan bajo el nuevo protocolo (validación a partir de train; test reservado para una única evaluación final). Se conservan como referencia de evolución, no como línea base oficial.

---

## 9. Hallazgos de la auditoría

Clasificados por severidad.

### 9.1. Alta

1. **Fuga por selección sobre el conjunto de test.** En `03`, los 12 modelos se **evalúan sobre `mitbih_test.csv`** y el «mejor modelo» (LightGBM) se **selecciona por F1 macro sobre ese mismo test**. No existe partición de validación. En consecuencia, el test **se inspeccionó y se usó para seleccionar**, y **no puede considerarse ciego** para fases posteriores. *Evidencia:* celdas de entrenamiento/selección de `03`; informe de `04`.
2. **Evidencia histórica no versionada.** Datos originales, datos preparados, 12 modelos y todas las métricas están **fuera de Git** (`.gitignore`), solo en local (§5.2). Riesgo de pérdida irreversible de la evidencia que el issue exige conservar.
3. **Imposibilidad de separación por paciente.** Sin identificadores, **no puede garantizarse** independencia por paciente entre train y test (§4.9). Posible optimismo de las métricas si hubiera latidos del mismo paciente en ambos conjuntos.

### 9.2. Media

4. **Ausencia de validación y de validación cruzada.** La estabilidad de los resultados no se estimó; una sola ejecución por modelo, sin intervalos ni repeticiones con varias semillas.
5. **Atajo por *padding* dependiente de la clase** (§4.8): riesgo de que los modelos exploten la longitud de relleno en lugar de la morfología.
6. **Inconsistencia documental sobre el balanceo.** El cierre del Sprint 01 (`docs/sprint/cierreSprint01.md`, limitación 4) afirma que «no se han probado técnicas como `class_weight`», pero el notebook `03` **sí** aplica `class_weight="balanced"`/`balanced_subsample` en cinco modelos. La documentación histórica contradice al código.
7. **Entorno no fijado.** `requirements.txt` sin versiones; sin *lock* ni registro de hardware; versiones exactas del Sprint 01 no recuperables. Los resultados de §8 son de **una única ejecución no reproducible con exactitud**.
8. **Estado de kernel no limpio en `04`** (contadores 60–80): la versión guardada no procede de un «Restart & Run All».

### 9.3. Baja

9. **Ruta absoluta en un artefacto generado** (`mitbih_preparation_metadata.json`): dependiente de la máquina; debe regenerarse con rutas relativas en #73.
10. ***Fallback* a `/mnt/data`** en `01` y `02`: dependencia de un entorno externo, inocua en local pero eliminable.
11. **Frecuencia de muestreo, unidades y amplitud no documentadas** en los notebooks (§4.3): supuesto (125 Hz) tomado de fuente externa, no verificable internamente.
12. **Duplicados no comprobados en el Sprint 01** (esta auditoría verifica que no hay duplicados exactos, §4.5).

---

## 10. Riesgos metodológicos (verificación explícita)

| Riesgo potencial | Veredicto en el Sprint 01 | Evidencia |
|---|---|---|
| Confundir clasificación de **latidos** con clasificación de **ritmos** | **Riesgo latente.** El dataset es de latidos segmentados; la memoria no debe hablar de «clasificación de ritmos». Los notebooks lo tratan correctamente como latidos. | §4.1 |
| Uso de latidos segmentados frente a señal continua | **Confirmado (por diseño del dataset).** Son latidos ya segmentados; no equivale a la señal continua del dispositivo real. | §4.1, §13 |
| Falta de metadatos de paciente/registro/canal/derivación | **Confirmado.** No existen. | §4.9 |
| Imposibilidad de comprobar separación por paciente | **Confirmado.** | §4.9 |
| Fuga de información entre train y evaluación | **Confirmada, en forma de fuga de *selección*** (el test guía la elección del mejor modelo), no de contaminación directa de features. | §9.1 |
| División aleatoria tras combinar train y test | **No ocurre.** Se conserva la partición oficial; no se mezclan ni se reparten aleatoriamente. | §4.10, §7.2 |
| Normalización calculada usando validación/test | **No ocurre.** No se ajusta ningún *scaler*; la normalización `[0,1]` viene de origen. | §4.4, §4.10 |
| Balanceo antes de separar los conjuntos | **No ocurre.** No hay remuestreo; solo `class_weight` en el ajuste. | §4.10 |
| Evaluación sobre datos sobremuestreados | **No ocurre.** El test se evalúa con su distribución real. | §4.10 |
| Uso exclusivo de *accuracy* en dataset desbalanceado | **Evitado.** Se prioriza F1 macro y métricas por clase. | §8, `04` |
| Falta de semillas o de versiones del entorno | **Parcial.** Semilla sí (42); versiones del entorno **no**. | §6.3 |
| Incompatibilidad Kaggle ↔ Holter real | **Confirmada** como limitación estructural (señal continua, ~100 Hz de adquisición limitada por publicación MQTT, `lead="unknown"`, sin etiquetas). | §13, doc. de diferencias |
| Unicanal (Kaggle) vs. objetivo Lead I / Lead II | **Confirmada.** El dataset es de un solo canal sin derivación identificada; el objetivo futuro con dos derivaciones no es directamente comparable. | §4.1, §4.9 |
| Resultados guardados sin trazabilidad | **Parcial.** Los resultados se guardan con metadatos y estructura, pero **sin versionar** y con una ruta absoluta. | §5.2, §9 |
| Supuestos de frecuencia/unidades/amplitud no documentados | **Confirmado.** No documentados en los notebooks. | §4.3 |

---

## 11. Tabla de decisión de artefactos

Leyenda: **Conservar** (mantener como evidencia histórica, sin cambios) · **Adaptar** (reutilizar la idea/patrón en el nuevo protocolo) · **Sustituir** (rehacer bajo el nuevo protocolo) · **Retirar** (dejar de usar). Ningún artefacto histórico se elimina.

| Artefacto | Aspectos correctos | Problemas | Decisión | Issue |
|---|---|---|---|:--:|
| `mitbih_train.csv` / `mitbih_test.csv` | Íntegros, sin nulos, distribución conocida | No versionados; sin metadatos internos | **Conservar** (inmutables) + fijar copia canónica con hash | #73 |
| `01_exploracion...ipynb` | Exploración correcta y clara | Sin duplicados/padding/frecuencia | **Conservar** como histórico; **Sustituir** por nuevo EDA | #75 |
| `02_preparacion...ipynb` | Conserva split; tipos correctos; aserciones | Sin validación; ruta absoluta en metadato; *fallback* `/mnt/data` | **Conservar** como histórico; **Sustituir** por nuevo pipeline | #76 |
| `03_entrenamiento...ipynb` | 12 modelos; F1 macro; control Dummy; metadatos | **Selección sobre test**; sin validación; sin multi-semilla | **Conservar** como histórico; **Adaptar** (batería de modelos y registro) bajo nuevo protocolo | #73, Sprint 06 |
| `04_evaluacion...ipynb` | Interpretación por clase; matrices normalizadas | Hereda la fuga; kernel no limpio | **Conservar** como histórico; **Adaptar** (esquema de informes) | #73, Sprint 06 |
| `mitbih_preparation_metadata.json` | Documenta decisiones | Rutas absolutas | **Conservar**; **Sustituir** por manifiesto reproducible | #73 |
| 12 modelos `*.joblib` | Reproducen las métricas históricas | No versionados; protocolo con fuga | **Conservar** como referencia histórica; **no** usar como baseline oficial | #77 |
| `reports/.../*` (métricas, figuras, informe) | Trazabilidad interna buena | Basadas en test; no versionadas | **Conservar** (transcritas en §8); **Sustituir** por resultados bajo nuevo protocolo | #75, #76, Sprint 06 |
| `requirements.txt` | Lista dependencias | Sin versiones | **Adaptar** (fijar versiones/entorno) | #73 |
| `ml/data/real/*` | Separación correcta de datos reales | Fuera del Sprint 01; sin etiquetas; `lead=unknown` | **Conservar**; tratar en su propio flujo | fuera de #65 |

---

## 12. Usos históricos del conjunto de test (`mitbih_test.csv`)

| Momento | Uso del test | ¿Comprometido? |
|---|---|:--:|
| `01` Exploración | Se cargan sus dimensiones y distribución de clases | Inspección (bajo) |
| `02` Preparación | Se prepara y persiste `X_test`/`y_test` | Inspección |
| `03` Entrenamiento | **Se evalúan los 12 modelos y se selecciona el mejor por F1 macro sobre el test** | **Sí (selección)** |
| `04` Evaluación | Se analizan por clase, matrices y confusiones sobre el test | Sí (derivado de `03`) |

> **Conclusión:** el conjunto de test del Sprint 01 **intervino en la selección de modelos** y fue inspeccionado repetidamente. **No puede considerarse completamente ciego.** El nuevo protocolo (issue #76 y siguientes) debe **reservarlo íntegramente** y usarlo **una sola vez** para la evaluación final de las configuraciones ya seleccionadas mediante validación.

---

## 13. Limitaciones conocidas

1. **Latidos, no ritmos.** Los resultados corresponden a la clasificación de **latidos previamente segmentados**, no a la detección/clasificación de **ritmos** sobre ECG continuo.
2. **Predicción ≠ diagnóstico.** Una predicción de clase de latido **no es un diagnóstico clínico**. El sistema tiene carácter **experimental y no diagnóstico**.
3. **Sin garantía de independencia por paciente** (§4.9): posible optimismo de las métricas.
4. **Desbalanceo extremo** (ratio ≈ 113): la *accuracy* es engañosa; las clases minoritarias (S, F) son intrínsecamente más difíciles.
5. **Atajo por *padding*** (§4.8): las métricas podrían estar infladas por señales de longitud correlacionada con la clase.
6. **Dataset ≠ dispositivo real.** El dataset público (unicanal, remuestreado, normalizado, etiquetado) **no representa** las capturas del Holter del proyecto (señal continua, ~100 Hz limitada por MQTT, `lead="unknown"`, sin etiquetas validadas; véase `docs/data/diferencias_datos_ecg_reales_kaggle_mitbih.md`). **No deben extrapolarse** los resultados a capturas reales sin etiquetas validadas.
7. **Objetivo futuro con dos derivaciones (Lead I / Lead II):** no comparable con el unicanal de Kaggle.
8. **Resultados técnicos, no clínicos:** toda métrica es un resultado de ingeniería, no una conclusión médica.
9. **Reproducibilidad parcial:** semilla fijada pero entorno no versionado; los resultados históricos son de una única ejecución.

---

## 14. Relación con los issues posteriores

| Issue | Qué debe aplicar de esta auditoría |
|:--:|---|
| **#73** — Base experimental reproducible | Fijar la **copia canónica** de los CSV con el hash de §4.2 en un **manifiesto reproducible**; resolver el **versionado/archivado de la evidencia histórica** (§5.2); estructurar `configs/`, `src/`, `notebooks/`, `reports/`; **fijar versiones** del entorno (§6.3); retirar rutas absolutas y *fallback* `/mnt/data`. |
| **#74** — Documentar `ml/` y orden de ejecución | Partir del **inventario** (§5) y del **flujo 01→02→03→04** (§6); documentar la separación entre notebooks históricos y nuevos. |
| **#75** — Reconstruir EDA | Rehacer el EDA incorporando **duplicados** (§4.5), **padding por clase** (§4.8), **desbalanceo** (§4.7) y la ausencia de metadatos de paciente (§4.9); generar figuras/tablas reproducibles para la memoria. |
| **#76** — Pipeline de preprocesamiento y particionado | Implementar el protocolo de [`protocolo_experimental.md`](protocolo_experimental.md): `mitbih_train.csv` como **conjunto de desarrollo**, **validación estratificada** derivada solo de train, **test reservado**, transformaciones ajustadas **solo con train**, índices/manifiesto de partición persistidos. |
| **#77** — Cierre del Sprint 05 | Incorporar esta auditoría; documentar la **conservación de la evidencia histórica** y las limitaciones; preparar el backlog del Sprint 06. |

---

## 15. Conclusiones

El Sprint 01 dejó una primera aproximación **ordenada y bien documentada** a la clasificación de latidos ECG segmentados: exploración, preparación, entrenamiento de doce modelos clásicos y evaluación con F1 macro y métricas por clase, con un control negativo (DummyClassifier) correctamente identificado. Como referencia histórica, LightGBM obtuvo el mejor F1 macro (0,8781) y KNN la mayor *accuracy* (0,9747), y el análisis por clase reveló la dificultad de las clases minoritarias (especialmente S).

Sin embargo, la auditoría identifica **limitaciones metodológicas** que impiden tomar esos resultados como una línea base limpia: (i) el **conjunto de test se usó para seleccionar el mejor modelo**, por lo que no puede considerarse ciego; (ii) **no hubo partición de validación** ni estimación de estabilidad; (iii) **no puede garantizarse separación por paciente**; (iv) existe un **atajo por *padding*** dependiente de la clase; (v) la **evidencia histórica no está versionada**; y (vi) el **entorno no quedó fijado**. Además, se detecta una **inconsistencia documental** entre el cierre del Sprint 01 y el código respecto al uso de `class_weight`.

Ninguno de estos hallazgos invalida el trabajo como **primera exploración**, pero todos justifican el **protocolo experimental común** definido en [`protocolo_experimental.md`](protocolo_experimental.md), que los issues #73–#77 deberán **implementar, no redefinir**. La evidencia histórica se conserva sin sobrescritura y esta auditoría la preserva adicionalmente transcribiendo sus cifras verificadas.
