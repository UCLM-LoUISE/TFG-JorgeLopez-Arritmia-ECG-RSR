# Protocolo experimental común para la clasificación de latidos ECG

**Trabajo Fin de Grado:** Detección y clasificación de ritmos cardíacos en señales ECG mediante aprendizaje automático y desarrollo de una plataforma web interactiva.   
**Autor del TFG:** Jorge López Gómez.  
**Documento:** Protocolo experimental reproducible (Issue #65).  
**Fecha:** 24 de julio de 2026.  
**Documento base:** [`auditoria_sprint_01.md`](auditoria_sprint_01.md).  

> Este protocolo se **define** aquí y se **implementa, no se redefine**, en los issues posteriores del Sprint 05 (#73–#77) y en los experimentos de los Sprints 06 (modelos clásicos) y 07 (1D-CNN, RNN, LSTM, BiLSTM, TCN, TST, PatchTST). Corrige las limitaciones detectadas en la auditoría del Sprint 01. Cualquier desviación deberá **justificarse y documentarse**.

---

## 1. Objetivo experimental exacto

Se distinguen **tres problemas diferentes** que **no** deben presentarse como equivalentes:

| # | Problema | Datos | Ámbito |
|:--:|---|---|---|
| A | **Clasificación de latidos segmentados** en 5 clases AAMI (N, S, V, F, Q) | *ECG Heartbeat Categorization Dataset* (MIT-BIH derivado), latidos ya segmentados | **Alcance actual** (Sprints 05–07) |
| B | Clasificación de **ritmos** sobre señal ECG **continua** | Señal continua etiquetada (no disponible aún) | Fuera de alcance |
| C | Experimentación con **registros reales** del dispositivo y **varias derivaciones** (Lead I / Lead II) | Capturas del Holter (`ml/data/real/`), sin etiquetas validadas | Trabajo futuro |

**El objetivo del protocolo es exclusivamente el problema A:** clasificación multiclase de **latidos segmentados**. Los resultados **no** se extrapolarán a B ni a C sin etiquetas validadas. Toda afirmación se referirá a «clasificación de latidos», nunca a «clasificación de ritmos» ni a «diagnóstico».

## 2. Gestión del dataset

- **Fuente y archivos:** `ml/data/raw/mitbih_train.csv` y `ml/data/raw/mitbih_test.csv` (subconjunto MIT-BIH del dataset público de Kaggle).
- **Inmutabilidad:** los archivos originales **no se modifican, mueven ni sobrescriben**. Todo derivado se escribe en `ml/data/processed/` (o el destino que fije #73).
- **Copia canónica e integridad:** se fija la copia canónica mediante un **manifiesto reproducible** con nombre, tamaño y **hash SHA-256** (issue #73). Valores de referencia verificados el 24/07/2026:

  | Archivo | Filas | Columnas | Bytes | SHA-256 |
  |---|---:|---:|---:|---|
  | `mitbih_train.csv` | 87 554 | 188 | 411 503 800 | `ae4c80504ad1d0be5c3f1b3c6ef02851e4d1b05d05805fce2a73374f083a700e` |
  | `mitbih_test.csv` | 21 892 | 188 | 102 892 400 | `f3fdb3fd318275e653fac082b617d8c1ef09fca619a0606dc22c863451c77333` |

- **Esquema esperado de los CSV:** sin cabecera; 188 columnas = 187 de señal (`float`, rango `[0,1]`) + 1 etiqueta (última columna, entera `{0,1,2,3,4}`).
- **Mapeo de clases:** `0→N`, `1→S`, `2→V`, `3→F`, `4→Q`.
- **Validaciones mínimas de integridad** (automatizables, issue #76): dimensiones exactas; ausencia de nulos y no finitos; señal en `[0,1]`; etiquetas en `{0..4}`; hash coincidente con el manifiesto. El pipeline debe **abortar** si alguna falla.
- **Separación de datos públicos y reales:** las capturas del dispositivo (`ml/data/real/`) se mantienen **separadas** y **no** se mezclan con el dataset público. No forman parte de los experimentos A.

## 3. División de datos (política anti-fuga)

- **`mitbih_train.csv` = conjunto de desarrollo.** Es el **único** conjunto del que se derivan entrenamiento y validación.
- **Validación derivada solo del desarrollo:** partición **estratificada** por clase, **reproducible**, con **semilla común `SEED = 42`**. Proporción de referencia **80 % entrenamiento / 20 % validación** (ajustable y documentable en #76).
- **Persistencia de la partición:** se guardan los **índices** (o un manifiesto de partición con la semilla, proporciones y hashes) para reproducir exactamente los subconjuntos. Se registran dimensiones y **distribución de clases** de cada subconjunto.
- **No solapamiento:** entrenamiento ∩ validación = ∅ (comprobación automática obligatoria).
- **`mitbih_test.csv` reservado:** **prohibido** usarlo para seleccionar arquitecturas, modelos, configuraciones, transformaciones o hiperparámetros. Se usa **una sola vez**, al final, para la evaluación de las configuraciones ya seleccionadas.
- **Prohibido balancear antes de separar:** cualquier remuestreo se aplica **después** de la separación y **solo** sobre entrenamiento.
- **Limitación por ausencia de identificadores de paciente:** la partición es **por latido**, no por paciente (no hay IDs). **No se afirmará** independencia por paciente. Debe documentarse como limitación (véase auditoría §4.9).
- **Sobre el test histórico:** el test **ya fue inspeccionado y usado para selección en el Sprint 01** (auditoría §12); por tanto **no es completamente ciego**. Esta circunstancia se documenta explícitamente y no se oculta.

## 4. Preprocesamiento (orden reproducible)

Orden obligatorio; las transformaciones que **aprenden parámetros** se **ajustan solo con entrenamiento** y se **aplican idénticas** a validación y test:

1. **Carga y validación de integridad** (§2): esquema, tipos, nulos, no finitos, rango, etiquetas, hash.
2. **Tratamiento de filas inválidas:** con el dataset público no se esperan filas inválidas (0 nulos/no finitos verificados); si aparecieran, se **descartan y se registra** cuántas y por qué. Nunca se imputa de forma silenciosa.
3. **Separación característica/etiqueta:** X = 187 columnas de señal; y = etiqueta. La etiqueta **nunca** entra como *feature*.
4. **Segmentación:** **no procede** — el dataset ya está segmentado por latido (longitud fija 187).
5. **Longitud de entrada:** 187 puntos. El *padding* de ceros es un **atajo potencial** (auditoría §4.8): en las arquitecturas del Sprint 07 que lo permitan se aplicará **enmascaramiento del *padding***; en los modelos clásicos se documentará el riesgo.
6. **División train/validación** (§3) — **antes** de cualquier ajuste de transformaciones o balanceo.
7. **Normalización:** la señal ya viene en `[0,1]`. Si se decide un escalado adicional (p. ej. estandarización para modelos sensibles a la escala), sus parámetros se **ajustan solo con entrenamiento** (`fit` en train; `transform` en train/val/test). Sin escalado ajustado con validación ni test.
8. **Balanceo de clases:** solo con entrenamiento y **después** de separar. Preferencia por `class_weight` frente a remuestreo sintético; si se usa SMOTE u *oversampling*, **solo en entrenamiento** y **nunca** se evalúa sobre datos remuestreados.
9. **Aplicación idéntica** de todas las transformaciones aprendidas a validación y test.

> Este protocolo **no se implementa aquí**; se implementa en #76 (pipeline) partiendo de estas reglas.

## 5. Comparación justa de modelos

Para que dos modelos sean comparables deben compartir:

- **Las mismas particiones** (mismos índices de train/val; mismo test reservado).
- **El mismo preprocesamiento** (mismas transformaciones, ajustadas solo con train).
- **Semillas controladas** (`SEED = 42` para las primeras comparaciones).
- **Criterios comunes de entrenamiento** (§7) y **registro de hiperparámetros** (§9).
- **Selección del mejor modelo/configuración únicamente mediante validación.** Nunca con el test.
- **Evaluación final única sobre test**, solo para las configuraciones ya seleccionadas.
- **Conservación del baseline clásico** (Sprint 06) como referencia, siempre que se obtenga bajo este protocolo. Los 12 modelos históricos del Sprint 01 se conservan como **referencia histórica**, no como baseline oficial (se obtuvieron con fuga de selección; auditoría §8).
- **Aplicabilidad:** el protocolo aplica por igual a los **modelos clásicos del Sprint 06** y a las arquitecturas **1D-CNN, RNN, LSTM, BiLSTM, TCN, TST y PatchTST** del Sprint 07.

## 6. Métricas

Justificación: dataset fuertemente desbalanceado (ratio ≈ 113), por lo que la *accuracy* es engañosa y se prioriza el rendimiento por clase.

| Métrica | Rol | Para qué sirve |
|---|---|---|
| **Macro-F1** | **Principal** | Da igual peso a las 5 clases; penaliza el mal rendimiento en minoritarias (S, F). |
| Matriz de confusión (absoluta y **normalizada por filas**) | Principal | Muestra qué clases se confunden (p. ej. S→N); la normalizada corrige el desbalanceo visual. |
| Precision, recall y F1 **por clase** | Principal | Diagnóstico fino por clase; imprescindible para las minoritarias. |
| **Balanced accuracy** | Secundaria | Media de sensibilidades; complementa a macro-F1. |
| **Weighted F1** | Complementaria | Resume ponderando por soporte; informativa, no decisiva. |
| **Accuracy** | Secundaria | Comparabilidad con la literatura; **nunca** como criterio único. |

- Se reportan **siempre** resultados **agregados y por clase**.
- El **criterio de selección** entre configuraciones es **macro-F1 en validación**; los empates se rompen con balanced accuracy y con el F1 de las clases minoritarias.

## 7. Presupuesto experimental común

**Modelos profundos (Sprint 07):**

- **Épocas (presupuesto inicial):** 100 (máximo), con **early stopping**.
- **Early stopping:** monitorizando **macro-F1 en validación**, **paciencia = 10** épocas, restaurando los pesos del mejor *checkpoint*.
- **Mejor *checkpoint*:** se guarda el de **mayor macro-F1 en validación**.
- **Tamaño de lote y optimizador:** documentados por experimento; punto de partida homogéneo (p. ej. Adam) salvo excepción justificada.
- **Excepciones por arquitectura:** cualquier desviación (p. ej. presupuesto de épocas distinto para *Transformers*) se **documenta y justifica**.

**Modelos clásicos (Sprint 06):**

- Sin épocas ni early stopping. Se registra una **medida equivalente de complejidad/tamaño** (p. ej. nº de árboles/estimadores, profundidad, nº de parámetros efectivos o tamaño del modelo serializado).

**Común a ambos:**

- Se registran **tiempo de entrenamiento** y **tiempo de inferencia** con una **metodología homogénea** (mismo hardware/lote de referencia; se anota el hardware).
- Para los modelos profundos, se registra el **número de parámetros entrenables** y las **curvas de entrenamiento/validación**.

## 8. Carácter de los experimentos de los Sprints 06 y 07

- Las **primeras ejecuciones** de los Sprints 06 y 07 tienen carácter de **baseline inicial**, con **semilla común** (`SEED = 42`).
- **No** se presentará una **única ejecución** como resultado definitivo.
- Los **modelos finalistas** se **repiten con varias semillas** (p. ej. 42, 43, 44, 45, 46) y se reportan **media ± desviación** del macro-F1; los experimentos con distintas semillas se **agregan**, no se cotejan como ejecuciones aisladas.
- `mitbih_test.csv` permanece **reservado** durante el Sprint 05 y **prohibido** para selección en los Sprints 06 y 07.
- El test se usa **una sola vez** para la **evaluación final** de las configuraciones ya seleccionadas.
- Se **diferencian** tres categorías de resultados: **exploratorios**, **baselines iniciales** y **evaluación final**. Nunca se comparan como equivalentes experimentos bajo protocolos incompatibles.

## 9. Reproducibilidad y trazabilidad

Cada ejecución registra, como mínimo:

- **Identificador de ejecución** (convención de nombres, §10) y **semilla(s)**.
- **Partición** utilizada (referencia/hash del manifiesto de partición).
- **Configuración** completa e **hiperparámetros**.
- **Versiones**: Python y dependencias (fichero de entorno *pinneado*, a resolver en #73), y **hardware** relevante.
- **Commit de Git** del código ejecutado.
- **Fecha y duración** (entrenamiento e inferencia).
- **Dataset** y hash del manifiesto de datos.
- **Métricas** (agregadas y por clase) y **artefacto de modelo** generado.
- **Gráficas y resultados** (curvas, matrices de confusión).

## 10. Formato de configuraciones, métricas y artefactos

Propuesta de convención (a materializar en #73):

- **Configuraciones:** archivos declarativos (p. ej. `YAML`/`JSON`) en `ml/configs/`, uno por experimento.
- **Métricas:** `JSON`/`CSV` con métricas agregadas y por clase, más matrices de confusión (`CSV` + `PNG`).
- **Tiempos:** registrados junto a las métricas (`fit_time`, `predict_time`, hardware).
- **Artefactos de modelo:** `*.joblib` (clásicos) o formato de pesos correspondiente (profundos), con metadatos asociados.
- **Convención de nombres de ejecución** (sugerida):
  `EXP-<sprint>-<familia>_<modelo>__seed<semilla>__<AAAAMMDD-HHMM>__<commit-corto>`
  (por ejemplo, `EXP-06-classic_lightgbm__seed42__20260901-1030__ab12cd3`).
- **Diferenciación por tipo de resultado:** subcarpetas o etiquetas que distingan `exploratorio` / `baseline` / `final`.

## 11. Criterios de aceptación de un experimento válido

Un experimento se considera **válido y comparable** si cumple **todos**:

1. Usa la **partición oficial** con `mitbih_train.csv` como desarrollo y `mitbih_test.csv` reservado.
2. La **validación** se deriva **solo** de entrenamiento, es **estratificada**, **reproducible** y **no se solapa** con entrenamiento.
3. Las **transformaciones aprendidas** se ajustan **solo con entrenamiento**.
4. El **test no interviene** en selección de modelos, arquitecturas, transformaciones ni hiperparámetros.
5. La **selección** se hace por **macro-F1 en validación**.
6. Se registran **macro-F1 (principal)**, métricas **por clase**, **balanced accuracy**, **weighted F1**, **accuracy** y **matrices de confusión** (absoluta y normalizada).
7. Se registran **semilla, partición, configuración, hiperparámetros, versiones, commit, tiempos y hardware** (§9).
8. Los **modelos finalistas** se repiten con **varias semillas** y se reporta la agregación.
9. La **evaluación final** sobre test se realiza **una sola vez** y se etiqueta como tal.
10. Cualquier **desviación** del protocolo queda **justificada y documentada**.

## 12. Limitaciones y advertencias permanentes

Deben mantenerse visibles en toda comunicación de resultados (memoria incluida):

- **Latidos, no ritmos**; **predicción ≠ diagnóstico**; **carácter experimental y no diagnóstico**.
- **Sin garantía de independencia por paciente** (no hay identificadores).
- **Atajo por *padding*** dependiente de la clase.
- **Dataset público ≠ dispositivo real**: unicanal, remuestreado y etiquetado frente a señal continua, ~100 Hz limitada por MQTT, `lead="unknown"` y sin etiquetas validadas. **No extrapolar** a capturas reales.
- **Resultados técnicos, no conclusiones clínicas.**
- **Test no completamente ciego** por su uso histórico en el Sprint 01.

## 13. Trazabilidad con los issues posteriores

| Issue | Qué implementa de este protocolo |
|:--:|---|
| **#73** | Estructura reproducible; **manifiesto de datos** con hashes (§2); entorno *pinneado* (§9); convención de configs/métricas/artefactos/nombres (§10). |
| **#74** | Documentación del directorio `ml/`, orden de ejecución y separación histórico/nuevo. |
| **#75** | Nuevo EDA con duplicados, *padding* por clase, desbalanceo y ausencia de metadatos de paciente. |
| **#76** | Pipeline de preprocesamiento y **particionado** (§3, §4): validación estratificada desde train, test reservado, transformaciones ajustadas solo con train, índices/manifiesto persistidos, comprobación de no solapamiento. |
| **#77** | Cierre del Sprint 05: incorpora auditoría y protocolo; documenta conservación de evidencia y limitaciones; prepara backlog del Sprint 06. |
| **Sprint 06** | Modelos clásicos bajo §5–§11. |
| **Sprint 07** | 1D-CNN, RNN, LSTM, BiLSTM, TCN, TST, PatchTST bajo §5–§11 (presupuesto de §7). |

---

*Documento de definición. La implementación corresponde a los issues indicados; este protocolo no debe redefinirse en ellos, solo aplicarse.*
