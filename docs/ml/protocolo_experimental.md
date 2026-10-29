# Protocolo experimental reproducible para la clasificación de latidos ECG

## Lectura de continuidad — 29/10/2026

El alcance de este protocolo sigue limitado a **latidos segmentados N/S/V/F/Q**, cuya ejecución posterior quedó congelada en [#85](issue_85_modelos_clasicos_ecg.md). Las menciones inferiores a la «futura línea de ritmos» describen la cronología de su redacción: esa línea ya cuenta con [#92](issue_92_protocolo_ritmos_ecg.md), ventanas de desarrollo, cribados, controles FCN e integración offline/web. Su situación y pendientes científicos figuran en [estado_ia_ritmos_2026-10-29.md](estado_ia_ritmos_2026-10-29.md).

No se modifica mediante esta adenda ninguna regla experimental, partición, resultado o permiso de test de la línea de latidos. El texto original permanece íntegro a continuación y no se reutiliza como autorización para nuevos experimentos de ritmos.

**Trabajo Fin de Grado:** Detección y clasificación de ritmos cardíacos en señales ECG mediante aprendizaje automático y desarrollo de una plataforma web interactiva.  
**Autor del TFG:** Jorge López Gómez.  
**Documento:** Protocolo experimental reproducible para la línea de clasificación de latidos ECG.  
**Definición inicial:** Issue #65, 24 de julio de 2026.  
**Actualización de alcance:** Issue #83, 31 de agosto de 2026.  
**Documento base:** [`auditoria_sprint_01.md`](auditoria_sprint_01.md).  

> Este protocolo define la metodología reproducible de la **línea experimental de clasificación de latidos ECG** basada en el dataset de Kaggle derivado de MIT-BIH. Los notebooks `05` y `06`, el manifiesto canónico y la partición versionable materializan su base reproducible. Durante el Sprint 06, los modelos clásicos deben **aplicar este protocolo sin redefinirlo**. La futura línea de detección y clasificación de ritmos cardíacos utilizará la MIT-BIH Arrhythmia Database original y contará con un protocolo experimental independiente. Cualquier desviación deberá **justificarse y documentarse**.

---

## 1. Objetivo experimental exacto

Se distinguen **tres problemas diferentes** que no deben presentarse como equivalentes:

| # | Problema | Datos | Papel dentro del TFG |
|:--:|---|---|---|
| A | **Clasificación de latidos ECG segmentados** en cinco clases `N`, `S`, `V`, `F`, `Q` | *ECG Heartbeat Categorization Dataset* de Kaggle, derivado de MIT-BIH y compuesto por latidos ya segmentados | **Objeto de este protocolo y línea que se cierra en el Sprint 06** |
| B | **Detección y clasificación de ritmos cardíacos** sobre señal ECG continua | MIT-BIH Arrhythmia Database original distribuida por PhysioNet | **Segunda línea experimental del TFG**, con protocolo independiente y particionado por paciente o registro |
| C | Experimentación con **capturas reales del dispositivo** | Señal experimental propia en `ml/data/real/`, sin etiquetas clínicas de referencia | **Validación técnica e integración extremo a extremo**, no conjunto principal de entrenamiento supervisado |

**El objetivo de este protocolo es exclusivamente el problema A:** clasificación multiclase de **latidos ECG ya segmentados**.

Los resultados obtenidos bajo este protocolo:

- se describirán como resultados de **clasificación de latidos**;
- no se presentarán como resultados de clasificación de ritmos;
- no se interpretarán como diagnóstico;
- no se extrapolarán directamente a las capturas reales del dispositivo;
- no sustituirán el protocolo específico que se definirá para la línea de ritmos.

Las capturas propias proceden de una configuración física de **tres electrodos** cuya salida se adquiere mediante **un único canal analógico** en `A0`. La derivación concreta no está clínicamente confirmada y se mantiene identificada como `unknown`.

## 2. Gestión del dataset

- **Fuente y archivos:** `ml/data/raw/mitbih_train.csv` y `ml/data/raw/mitbih_test.csv`, pertenecientes al subconjunto MIT-BIH del dataset público de Kaggle.
- **Manifiesto canónico:** `ml/data/manifests/mitbih_kaggle.json` registra identidad, procedencia, esquema, tamaño y SHA-256 sin depender de rutas absolutas.
- **Inmutabilidad:** los archivos originales no se modifican, mueven ni sobrescriben.
- **Responsabilidades de directorio:**
  - `raw/`: datos originales;
  - `processed/`: matrices o datos transformados;
  - `splits/`: índices y metadatos de partición;
  - `real/`: capturas experimentales del dispositivo, separadas del dataset público.
- **Copia canónica e integridad:** el manifiesto fija nombre, tamaño y hash SHA-256. Valores de referencia verificados:

| Archivo | Filas | Columnas | Bytes | SHA-256 |
|---|---:|---:|---:|---|
| `mitbih_train.csv` | 87 554 | 188 | 411 503 800 | `ae4c80504ad1d0be5c3f1b3c6ef02851e4d1b05d05805fce2a73374f083a700e` |
| `mitbih_test.csv` | 21 892 | 188 | 102 892 400 | `f3fdb3fd318275e653fac082b617d8c1ef09fca619a0606dc22c863451c77333` |

- **Esquema esperado:** CSV sin cabecera; 188 columnas = 187 valores de señal + 1 etiqueta.
- **Rango esperado de señal:** valores en `[0,1]`.
- **Etiquetas esperadas:** `{0,1,2,3,4}`.
- **Mapeo de clases:** `0→N`, `1→S`, `2→V`, `3→F`, `4→Q`.
- **Validaciones mínimas:** dimensiones exactas, ausencia de nulos y no finitos, señal en `[0,1]`, etiquetas válidas, tamaño y hash coincidentes con el manifiesto.
- Los notebooks reproducibles deben **abortar** si falla una validación de integridad.
- Las capturas del dispositivo almacenadas en `ml/data/real/` permanecen separadas y no forman parte de los experimentos supervisados definidos por este protocolo.

## 3. División de datos y política anti-fuga

- **`mitbih_train.csv` = conjunto de desarrollo.** Es el único conjunto del que se derivan entrenamiento y validación.
- La validación se obtiene exclusivamente desde desarrollo mediante una partición **estratificada**, **reproducible** y compatible con grupos de señales exactamente iguales.
- Se utiliza una semilla común `SEED = 42` para la definición de la partición.
- La partición oficial aproxima un reparto **80 % entrenamiento / 20 % validación** mediante candidatos de `StratifiedGroupKFold`.
- Las señales con los mismos 187 valores se tratan como un grupo indivisible:
  - repeticiones homogéneas: permanecen juntas;
  - grupos con etiquetas contradictorias: se excluyen completos y se registran.
- La partición oficial se persiste en:

```text
ml/data/splits/mitbih_kaggle/
├── ecg_v2_split_indices.npz
└── ecg_v2_split_metadata.json
```

- Se registran semilla, estrategia, proporciones, hashes, dimensiones y distribución de clases.
- Debe cumplirse:
  - entrenamiento ∩ validación = ∅;
  - ningún grupo exacto aparece simultáneamente en entrenamiento y validación.
- **`mitbih_test.csv` queda reservado** para la evaluación final de configuraciones seleccionadas.
- Está prohibido utilizar el test para:
  - seleccionar modelos;
  - seleccionar hiperparámetros;
  - decidir transformaciones;
  - decidir técnicas de balanceo;
  - comparar configuraciones durante el desarrollo.
- Cualquier remuestreo o balanceo se realiza **después** de separar y únicamente sobre entrenamiento.
- El dataset no aporta identificadores de paciente ni de registro. Por ello, la partición es por muestra/grupo exacto y **no puede afirmarse independencia por paciente**.
- El test fue inspeccionado y utilizado históricamente durante el Sprint 01. Por tanto, **no es completamente ciego a escala global del proyecto**. Esta limitación debe documentarse explícitamente.

## 4. Preprocesamiento reproducible

Orden obligatorio:

1. **Carga y validación de integridad** según §2.
2. **Tratamiento de filas inválidas:** si aparecieran nulos, no finitos u otras inconsistencias, se descartan de forma explícita y se registra cuántas y por qué. No se imputan silenciosamente.
3. **Separación de características y etiqueta:** `X` = 187 valores de señal; `y` = etiqueta. La etiqueta nunca entra como característica.
4. **Segmentación:** no procede, porque el dataset ya contiene latidos segmentados.
5. **Longitud de entrada:** 187 valores por muestra.
6. **Partición entrenamiento/validación** según §3, antes de cualquier transformación aprendida o balanceo.
7. **Normalización:** los datos ya se encuentran en `[0,1]`. Si un modelo requiere un escalado adicional, sus parámetros se ajustan únicamente con entrenamiento y se aplican sin reajuste a validación y test.
8. **Balanceo:** solo sobre entrenamiento. Se priorizarán estrategias como `class_weight` cuando sean adecuadas. Si se usa oversampling o una técnica sintética, nunca se aplicará a validación ni test.
9. **Aplicación idéntica** de todas las transformaciones aprendidas a validación y test.

> El notebook `06` implementa la partición reproducible y no aplica transformaciones específicas de modelo. Los entrenamientos posteriores implementarán únicamente las etapas que correspondan a cada configuración.

## 5. Comparación justa de modelos

Dos modelos son comparables bajo este protocolo si comparten:

- la misma copia canónica de datos;
- los mismos índices oficiales de entrenamiento y validación;
- el mismo conjunto de test reservado;
- transformaciones ajustadas únicamente con entrenamiento;
- criterios comunes de evaluación;
- registro completo de hiperparámetros y semillas;
- selección basada exclusivamente en validación;
- evaluación final sobre test únicamente después de seleccionar la configuración.

Los 12 modelos del Sprint 01 se conservan como **evidencia histórica**. No constituyen el baseline definitivo del protocolo actual porque en aquella fase el test se utilizó durante la comparación de modelos.

El baseline oficial de la línea de latidos se obtiene durante el **Sprint 06** bajo este protocolo.

Este documento **no regula** los futuros modelos de ritmos sobre MIT-BIH original. Arquitecturas como 1D-CNN, RNN, LSTM, BiLSTM, TCN, TST y PatchTST se estudiarán principalmente sobre la línea temporal de ritmos, utilizando su propio particionado y protocolo experimental.

## 6. Métricas

El dataset presenta un fuerte desbalanceo entre clases. Por ello, la accuracy no puede utilizarse como único criterio de selección.

| Métrica | Rol | Finalidad |
|---|---|---|
| **Macro-F1** | **Principal** | Da el mismo peso a las cinco clases y penaliza el bajo rendimiento en clases minoritarias |
| Matriz de confusión absoluta y **normalizada por filas** | Principal | Permite identificar confusiones entre clases |
| Precision, recall y F1 **por clase** | Principal | Permite estudiar específicamente las clases minoritarias |
| **Balanced accuracy** | Secundaria | Complementa macro-F1 mediante la media de sensibilidades |
| **Weighted F1** | Complementaria | Resume el rendimiento ponderando por soporte |
| **Accuracy** | Secundaria | Facilita comparación general, pero nunca decide por sí sola |

Reglas:

- se reportan resultados agregados y por clase;
- el criterio principal de selección es **macro-F1 en validación**;
- en caso de empate, se utilizarán balanced accuracy y el comportamiento de las clases minoritarias como criterios auxiliares.

## 7. Estrategia experimental del Sprint 06

El Sprint 06 cierra la línea de clasificación de latidos mediante modelos clásicos reproducibles.

### 7.1 Modelos de referencia y candidatos

Se conservará un modelo mínimo de referencia y se priorizarán familias razonables para la comparación final, por ejemplo:

- `DummyClassifier`;
- Regresión Logística;
- SVM;
- KNN;
- Random Forest;
- XGBoost;
- LightGBM.

No es obligatorio volver a optimizar exhaustivamente los 12 modelos históricos del Sprint 01.

La selección de candidatos debe justificarse mediante los resultados históricos y el coste experimental.

### 7.2 Ajuste de hiperparámetros

- La búsqueda de hiperparámetros utiliza exclusivamente entrenamiento y validación.
- El conjunto de test no participa en ninguna decisión.
- El espacio de búsqueda debe quedar registrado.
- Se evitarán búsquedas innecesariamente grandes sin justificación.
- Las configuraciones finalistas deben quedar persistidas en archivos declarativos o metadatos reproducibles.

### 7.3 Desbalanceo

Se estudiarán estrategias adecuadas al modelo:

- `class_weight`;
- ponderación de clases;
- remuestreo únicamente cuando esté justificado.

Cualquier técnica de balanceo se aplica exclusivamente al conjunto de entrenamiento.

### 7.4 Control del posible atajo por padding

La auditoría del dataset detectó que la longitud efectiva y el padding de ceros pueden estar correlacionados con la clase.

Por ello, el Sprint 06 debe incluir al menos un control destinado a comprobar si esta información actúa como atajo predictivo.

Como mínimo se documentará:

- la distribución de longitud efectiva o cantidad de padding por clase;
- el rendimiento de un baseline que utilice únicamente información relacionada con longitud/padding, o un control equivalente;
- una comparación razonada con el rendimiento de los modelos que utilizan la señal completa;
- la interpretación de esta limitación en los resultados finales.

Cualquier modificación de la representación original destinada a neutralizar o reducir este efecto deberá tratarse como un experimento controlado y quedar documentada.

### 7.5 Repetición y estabilidad

- Las primeras comparaciones pueden utilizar `SEED = 42`.
- Una única ejecución no se presentará como resultado definitivo.
- Los modelos finalistas se repetirán con varias semillas cuando el algoritmo presente aleatoriedad.
- Se reportará media y dispersión de las métricas cuando proceda.
- Las ejecuciones con distintas semillas se agregan como repetición de una misma configuración.

### 7.6 Evaluación final

Una vez seleccionadas las configuraciones finales mediante validación:

- se realiza la evaluación sobre `mitbih_test.csv`;
- el resultado se etiqueta explícitamente como **evaluación final**;
- se recuerda que el test fue inspeccionado históricamente en el Sprint 01 y, por tanto, no es globalmente ciego.

## 8. Reproducibilidad y trazabilidad

Cada ejecución registra, como mínimo:

- identificador de ejecución;
- semilla o semillas;
- partición utilizada;
- configuración completa;
- hiperparámetros;
- versión de Python y dependencias relevantes;
- hardware utilizado;
- commit de Git del código ejecutado;
- fecha;
- duración de entrenamiento;
- duración de inferencia;
- dataset y referencia al manifiesto;
- métricas agregadas y por clase;
- matrices de confusión;
- artefacto de modelo generado.

## 9. Formato de configuraciones, métricas y artefactos

Convenciones recomendadas:

- **Configuraciones:** `YAML` o `JSON` en `ml/configs/`.
- **Métricas:** `JSON` o `CSV` con métricas agregadas y por clase.
- **Matrices de confusión:** `CSV` y representación gráfica.
- **Tiempos:** `fit_time`, `predict_time` y hardware asociado.
- **Modelos clásicos:** artefactos serializados, por ejemplo `*.joblib`.
- **Datos originales:** `ml/data/raw/`.
- **Identidad de datasets:** `ml/data/manifests/`.
- **Datos derivados:** `ml/data/processed/`.
- **Particiones:** `ml/data/splits/`.
- **Capturas propias:** `ml/data/real/`.

Convención sugerida para identificadores:

```text
EXP-<sprint>-<familia>_<modelo>__seed<semilla>__<AAAAMMDD-HHMM>__<commit-corto>
```

Ejemplo:

```text
EXP-06-classic_lightgbm__seed42__20260901-1030__ab12cd3
```

Los resultados deben distinguir claramente entre:

- `exploratorio`;
- `baseline`;
- `final`.

## 10. Criterios de aceptación de un experimento válido

Un experimento de clasificación de latidos se considera válido y comparable si cumple todos los siguientes requisitos:

1. Utiliza la copia canónica definida por el manifiesto.
2. Utiliza la partición oficial de `ml/data/splits/mitbih_kaggle/`.
3. La validación procede exclusivamente de `mitbih_train.csv`.
4. Entrenamiento y validación no se solapan.
5. Las transformaciones aprendidas se ajustan exclusivamente con entrenamiento.
6. El balanceo, si existe, se aplica solo a entrenamiento.
7. El test no interviene en selección de modelos, transformaciones o hiperparámetros.
8. La selección principal se realiza mediante macro-F1 en validación.
9. Se registran macro-F1, métricas por clase, balanced accuracy, weighted F1, accuracy y matrices de confusión.
10. Se registran semilla, configuración, versiones, commit, tiempos y hardware.
11. Los modelos finalistas se repiten con varias semillas cuando proceda.
12. La evaluación final sobre test se realiza únicamente después de seleccionar las configuraciones.
13. El posible atajo por padding se analiza y documenta.
14. Cualquier desviación del protocolo queda justificada y registrada.

## 11. Limitaciones y advertencias permanentes

Deben permanecer visibles al comunicar resultados:

- El problema resuelto por este protocolo es **clasificación de latidos, no clasificación de ritmos**.
- Predicción no equivale a diagnóstico.
- Los resultados tienen carácter experimental y no diagnóstico.
- No existen identificadores de paciente o registro en los CSV, por lo que no puede garantizarse independencia interpaciente.
- El padding y la longitud efectiva pueden actuar como atajos predictivos.
- La agrupación actual detecta únicamente señales exactamente iguales.
- Evitar duplicados exactos reduce una fuente de fuga, pero no identifica muestras distintas procedentes de una misma persona.
- El dataset está fuertemente desbalanceado.
- El test fue consultado históricamente en el Sprint 01.
- El dataset de Kaggle está compuesto por latidos ya segmentados y no equivale a registros ECG continuos.
- La futura clasificación de ritmos utilizará la MIT-BIH Arrhythmia Database original y un protocolo independiente.
- Las capturas propias proceden de tres electrodos y un único canal analógico, tienen `lead="unknown"` y no disponen de etiquetas clínicas de referencia.
- Las capturas propias se utilizarán para validación técnica, inferencia e integración, no para calcular métricas clínicas supervisadas sin ground truth.

## 12. Relación con la línea de ritmos

La segunda línea experimental del TFG utilizará la **MIT-BIH Arrhythmia Database original** distribuida por PhysioNet.

Esta línea deberá definir de forma independiente:

- registros incluidos;
- pacientes/sujetos;
- canal o canales utilizados;
- anotaciones de ritmo;
- clases finales;
- tratamiento de transiciones;
- longitud y solapamiento de ventanas;
- preprocesamiento;
- partición por paciente o registro;
- métricas;
- modelos clásicos de referencia;
- modelos de aprendizaje profundo;
- modelos basados en Transformers.

Los índices de `ml/data/splits/mitbih_kaggle/` **no se reutilizarán** en la línea de ritmos.

Arquitecturas como:

- 1D-CNN;
- RNN;
- LSTM;
- BiLSTM;
- TCN;
- TST;
- PatchTST

se evaluarán principalmente sobre esta representación temporal continua, donde el contexto entre muestras y ventanas tiene significado experimental.

## 13. Trazabilidad con el desarrollo del proyecto

La definición inicial del protocolo surgió de la auditoría del Sprint 01 y de los issues de reproducibilidad desarrollados durante el Sprint 05.

| Elemento | Papel |
|---|---|
| **Issue #65** | Definición inicial del protocolo experimental |
| **Issues #73–#77** | Consolidación histórica de estructura, manifiesto, EDA, particionado y cierre reproducible del Sprint 05 |
| **Issue #83** | Actualización del alcance científico: separación explícita entre clasificación de latidos, clasificación de ritmos y validación con señal propia |
| **Sprint 06 / Issue #85** | Aplicación de este protocolo para cerrar los modelos clásicos de clasificación de latidos |
| **Issue #86** | Registro y auditoría de la MIT-BIH Arrhythmia Database original para la futura línea de ritmos |
| **Sprint 07 y posteriores** | Desarrollo de la línea de ritmos bajo un protocolo independiente |

Los documentos históricos de sprints anteriores se conservan como evidencia del estado y las decisiones existentes en cada momento. Este documento representa el **protocolo vigente** de la línea de clasificación de latidos.

---

*Documento de definición vigente para la línea de clasificación de latidos ECG. Los experimentos del Sprint 06 deben aplicarlo y cualquier desviación debe quedar justificada y documentada.*