# Issue #85 · Modelos clásicos de latidos ECG

## Lectura de continuidad — 29/10/2026

El experimento de latidos de #85 permanece **completado y congelado**. No se reabre su selección, evaluación final ni acceso a datos para mejorar las métricas de ritmos. Las clases N/S/V/F/Q, los latidos segmentados y las condiciones de este estudio son distintas del problema N/AFIB sobre ECG continuo. Véase [el estado científico de ritmos del 29/10](estado_ia_ritmos_2026-10-29.md) para sus resultados posteriores y decisiones pendientes.

La frase inferior «listo para revisión/cierre, sin commit ni push» es el estado del checkpoint original, no una afirmación actual de ausencia de integración. Esta actualización documental no consulta ni certifica el cierre remoto de #85 y conserva íntegros sus resultados y advertencias históricos.

Estado: **experimento completado y verificado; listo para revisión/cierre de #85, sin commit ni push**.

El entregable principal es [07 · selección reproducible](../../ml/notebooks/07_seleccion_modelos_clasicos_ecg_v2.ipynb), seguido de [08 · evaluación final](../../ml/notebooks/08_evaluacion_final_modelo_clasico_ecg_v2.ipynb). Este informe recoge sus resultados; los notebooks históricos 01–06 permanecen intactos.

## Auditoría inicial

Se revisaron las fuentes completas de los seis notebooks, el manifiesto, los índices y metadatos oficiales, la auditoría del Sprint 01, el protocolo vigente, los README, dependencias, tests e inventario de modelos e informes. GitHub devolvió 404 al consultar #85; el alcance aplicado es el prompt del usuario y el protocolo local.

La rama inicial es `feat/85-modelos-clasicos-ecg`, HEAD `6828cbc`, con árbol limpio. Python 3.12.3 y las dependencias fijadas están disponibles; `pip check` y los siete tests preexistentes pasan. No se modifican RAW, históricos, LaTeX ni cierres de sprint; tampoco se accede al ZIP de MIT-BIH original.

El Sprint 01 entrenó doce familias: Dummy, regresión logística, GaussianNB, árbol, KNN, Random Forest, SVM lineal, Bagging, AdaBoost, Gradient Boosting, XGBoost y LightGBM. Dummy era el control negativo. No hubo CV ni holdout de desarrollo: el test se utilizó para comparar y seleccionar. Además, el notebook 02 consultó rangos de train y test para justificar no escalar. El notebook 04 describía incorrectamente ese uso como exclusivamente final. Estos hechos se documentan aquí, conservando la evidencia histórica intacta.

Los modelos y reportes históricos existen localmente y están ignorados. El NPZ histórico incluye el test y no se reutiliza. Del trabajo anterior se aprovechan el catálogo y sus configuraciones iniciales, el orden de clases, el patrón de métricas y la organización de artefactos; no sus resultados para escoger al ganador.

## Protocolo registrado antes de experimentar

- Problema: **clasificación de latidos segmentados N/S/V/F/Q**, no de ritmos continuos.
- Desarrollo: 87.554 filas, 187 características; SHA-256 `ae4c80504ad1d0be5c3f1b3c6ef02851e4d1b05d05805fce2a73374f083a700e`.
- Split: 70.043 train, 17.511 validation, 0 excluded; semilla 42. NPZ SHA-256 `05822b6fc6d89e46fde0251aa40c919ab8486269a2745b13e56e4911db9c77b2`. Se carga sin regenerarlo.
- Grupos: igualdad exacta float64 de las 187 posiciones, verificación de colisiones y ceros con signo conforme a 06. Copia actual: 87.554 grupos únicos.
- Métrica primaria: macro-F1; complementos: balanced accuracy, métricas por clase y matrices absolutas/normalizadas en orden N/S/V/F/Q.
- Baselines: doce configuraciones comparables a las históricas, esta vez sobre train/validation. `n_jobs` obsoleto de LogisticRegression se omite; el resto de ajustes predictivos iniciales se conserva.
- Finalistas: tres familias seleccionadas por validación nueva. Seis candidatos amplios con CV interna de tres folds y refinamiento de tres valores con cinco folds; SGKF con grupos y semilla 42. Validación oficial no entra en esa CV.
- Balanceo de finalistas: ninguna ponderación frente a `balanced`; si Random Forest resulta finalista, también se compara `balanced_subsample`. Pesos calculados dentro de cada fit; KNN no recibe pesos de clase. Escalado opcional para finalistas lineales o de distancias dentro del pipeline.
- Recursos: búsqueda secuencial, cuatro trabajadores del estimador y un hilo BLAS; evita paralelismo anidado con unos 4 GiB disponibles. Sin GPU, dependencias nuevas ni búsqueda exhaustiva sobre doce familias.
- Robustez: semillas 42, 123, 2026, 31415, 27182, fijadas antes de resultados. Selección por media, no por mejor semilla. Semilla definitiva 42.
- Desempate: tolerancia 0,001 en macro-F1 media, después balanced accuracy media, peor F1 de clase, menor dispersión y tiempo de ajuste.
- Padding-only: árbol de profundidad 3 y mínimo 30 por hoja, balanceado; solo longitud útil, sufijo e indicador. Es un control y no participa en la selección.
- Ablación: interpolar linealmente el segmento útil a 187 posiciones manteniendo modelo y semilla. La representación original se conserva como benchmark final por decisión previa: el control altera la escala temporal y no reconstruye la fuente.
- No PCA: no se ha establecido un cuello de botella dimensional que justifique otra búsqueda. No SMOTE ni undersampling: se comparan ponderaciones conservadoras sin crear formas ECG sintéticas ni eliminar N.

La definición de padding es la de 05: sufijo contiguo de ceros exactos sobre float64; longitud útil igual al índice del último valor no cero más uno. Los ceros interiores no cuentan. Sin sufijo: 187; señal nula: 0. La tolerancia 1e-6 del EDA era un análisis de sensibilidad separado y no se usa como definición principal.

## Separación física y congelación

07 contiene un bloqueo de apertura del CSV reservado durante desarrollo. Guarda un JSON pequeño con la configuración final, identidad de datos/split, referencias verificables a los vectores, métricas, semillas, versiones y checksum. No sobrescribe una decisión congelada.

08 exige ese JSON antes de cargar datos; ajusta train + validation y solo después verifica y abre el test, llama una vez a predict y guarda los resultados. No contiene lógica de búsqueda. Una ejecución completada se puede volver a mostrar sin abrir test ni repetir predict; si se interrumpe después del primer acceso, se detiene para documentar el incidente.

Los ajustes de desarrollo se pueden retomar desde resultados locales vinculados por hash a datos, código, parámetros, plan y versiones. No son datos históricos reutilizados ni un mecanismo para cambiar la selección tras test.

## Baselines limpios

| Modelo | Macro-F1 | Balanced accuracy | Accuracy descriptiva | Weighted-F1 | Fit (s) | Predict (s) |
|---|---|---|---|---|---|---|
| lightgbm | 0.877642 | 0.900297 | 0.970590 | 0.971496 | 14.840355 | 0.334016 |
| knn | 0.877454 | 0.836981 | 0.974587 | 0.973650 | 0.050476 | 12.603918 |
| bagging | 0.873924 | 0.817111 | 0.974131 | 0.972775 | 268.934512 | 0.338809 |
| random_forest | 0.872199 | 0.807517 | 0.975330 | 0.973720 | 15.067847 | 0.079546 |
| xgboost | 0.869581 | 0.809618 | 0.970590 | 0.969010 | 51.069975 | 0.092656 |
| gradient_boosting | 0.832374 | 0.773603 | 0.965165 | 0.963166 | 1289.762663 | 0.345160 |
| decision_tree | 0.799664 | 0.798281 | 0.954543 | 0.954373 | 14.426237 | 0.006600 |
| linear_svm | 0.649493 | 0.711766 | 0.883388 | 0.890004 | 21.172753 | 0.011696 |
| logistic | 0.480445 | 0.768425 | 0.673177 | 0.736301 | 11.277660 | 0.011718 |
| adaboost | 0.365082 | 0.332256 | 0.858717 | 0.828507 | 51.496198 | 0.069632 |
| dummy | 0.181147 | 0.200000 | 0.827708 | 0.749683 | 0.097660 | 0.003431 |
| gaussian_nb | 0.174361 | 0.451101 | 0.191194 | 0.203347 | 0.178315 | 0.031925 |

Los doce se ajustaron con training oficial y se evaluaron con validation. Las advertencias se conservan en los JSON y notebooks; no se usaron resultados históricos para ordenar esta tabla.

## Finalistas y presupuesto

lightgbm, knn, bagging. Son las tres primeras familias por macro-F1 de validación, excluyendo Dummy. No se optimizaron exhaustivamente las otras nueve familias.

| Modelo | Macro-F1 | Balanced accuracy | Accuracy descriptiva | Weighted-F1 | Fit (s) | Predict (s) |
|---|---|---|---|---|---|---|
| lightgbm | 0.915807 | 0.887772 | 0.983839 | 0.983432 | 32.017880 | 0.709202 |
| knn | 0.877454 | 0.836981 | 0.974587 | 0.973650 | 0.050476 | 12.603918 |
| bagging | 0.879349 | 0.819975 | 0.975844 | 0.974500 | 320.376541 | 0.479150 |

## Optimización interna

### lightgbm · broad

| Folds | Candidatos | Mejor macro-F1 CV | Duración (s) |
|---|---|---|---|
| 3 | 6 | 0.917775 | 424.955537 |

Espacio:

```json
{
  "classifier__estimator__n_estimators": [
    200,
    400
  ],
  "classifier__estimator__learning_rate": {
    "distribution": "loguniform",
    "args": [
      0.03,
      0.12
    ]
  },
  "classifier__estimator__num_leaves": [
    15,
    31,
    63
  ],
  "classifier__estimator__min_child_samples": [
    10,
    20,
    40
  ],
  "classifier__estimator__reg_lambda": [
    0.0,
    1.0
  ]
}
```

Mejores parámetros:

```json
{
  "classifier__estimator__learning_rate": 0.11871132092677002,
  "classifier__estimator__min_child_samples": 10,
  "classifier__estimator__n_estimators": 400,
  "classifier__estimator__num_leaves": 31,
  "classifier__estimator__reg_lambda": 1.0
}
```

### lightgbm · refinement

| Folds | Candidatos | Mejor macro-F1 CV | Duración (s) |
|---|---|---|---|
| 5 | 3 | 0.921426 | 375.639654 |

Espacio:

```json
{
  "classifier__estimator__learning_rate": [
    0.08903349069507752,
    0.11871132092677002,
    0.14838915115846252
  ]
}
```

Mejores parámetros:

```json
{
  "classifier__estimator__learning_rate": 0.14838915115846252
}
```

### knn · broad

| Folds | Candidatos | Mejor macro-F1 CV | Duración (s) |
|---|---|---|---|
| 3 | 6 | 0.878708 | 1920.885242 |

Espacio:

```json
{
  "classifier__estimator__n_neighbors": [
    3,
    5,
    9,
    15
  ],
  "classifier__estimator__weights": [
    "uniform",
    "distance"
  ],
  "classifier__estimator__p": [
    1,
    2
  ]
}
```

Mejores parámetros:

```json
{
  "classifier__estimator__weights": "distance",
  "classifier__estimator__p": 1,
  "classifier__estimator__n_neighbors": 3
}
```

### knn · refinement

| Folds | Candidatos | Mejor macro-F1 CV | Duración (s) |
|---|---|---|---|
| 5 | 3 | 0.885582 | 1598.424568 |

Espacio:

```json
{
  "classifier__estimator__n_neighbors": [
    1,
    3,
    5
  ]
}
```

Mejores parámetros:

```json
{
  "classifier__estimator__n_neighbors": 1
}
```

### bagging · broad

| Folds | Candidatos | Mejor macro-F1 CV | Duración (s) |
|---|---|---|---|
| 3 | 6 | 0.862493 | 2283.287319 |

Espacio:

```json
{
  "classifier__estimator__n_estimators": [
    25,
    50,
    75
  ],
  "classifier__estimator__max_samples": [
    0.7,
    1.0
  ],
  "classifier__estimator__max_features": [
    0.7,
    1.0
  ]
}
```

Mejores parámetros:

```json
{
  "classifier__estimator__n_estimators": 75,
  "classifier__estimator__max_samples": 1.0,
  "classifier__estimator__max_features": 0.7
}
```

### bagging · refinement

| Folds | Candidatos | Mejor macro-F1 CV | Duración (s) |
|---|---|---|---|
| 5 | 3 | 0.872153 | 2889.223954 |

Espacio:

```json
{
  "classifier__estimator__n_estimators": [
    56,
    75,
    93
  ]
}
```

Mejores parámetros:

```json
{
  "classifier__estimator__n_estimators": 93
}
```

Los scores anteriores son de CV interna del training. Las configuraciones optimizadas se compararon después con validation; el baseline se conserva como alternativa si tuning no mejora el resultado.

## Desbalanceo y escalado

### lightgbm

| Balance | Escalado | Macro-F1 | Balanced accuracy | F1 S | F1 F |
|---|---|---|---|---|---|
| none | none | 0.912375 | 0.871383 | 0.822930 | 0.810573 |
| balanced | none | 0.915807 | 0.887772 | 0.852977 | 0.798283 |
| balanced | none | 0.877642 | 0.900297 | 0.730000 | 0.770428 |

### knn

| Balance | Escalado | Macro-F1 | Balanced accuracy | F1 S | F1 F |
|---|---|---|---|---|---|
| none | none | 0.875740 | 0.859545 | 0.790323 | 0.686695 |
| none | standard | 0.875362 | 0.858431 | 0.787879 | 0.689362 |
| none | none | 0.877454 | 0.836981 | 0.787179 | 0.722467 |

### bagging

| Balance | Escalado | Macro-F1 | Balanced accuracy | F1 S | F1 F |
|---|---|---|---|---|---|
| none | none | 0.879349 | 0.819975 | 0.777480 | 0.729858 |
| balanced | none | 0.875303 | 0.867191 | 0.784870 | 0.704000 |
| none | none | 0.873924 | 0.817111 | 0.768617 | 0.723005 |

La decisión se basa en macro-F1 y clases minoritarias, no en accuracy. Ponderación por distancia en KNN no equivale a pesos de clase. Ningún peso utiliza etiquetas de validation o test durante fit.

La última fila de cada tabla es el baseline de control; las anteriores usan los parámetros ajustados por CV. En LightGBM, balancear mejora F1 de S de 0,822930 a 0,852977, pero reduce F1 de F de 0,810573 a 0,798283. Macro-F1 aumenta 0,003432 y decide la elección. La mejora respecto al baseline tampoco implica mejora de todas las métricas: balanced accuracy baja de 0,900297 a 0,887772. Bagging conserva ausencia de pesos porque balancear reduce macro-F1 y F1 de F, aunque mejore balanced accuracy. KNN conserva cinco vecinos del baseline: ni el candidato ajustado ni StandardScaler lo superan en la validación oficial.

## Estabilidad

| Familia | Semillas | Media macro-F1 | Desv. poblacional | Mínimo | Máximo | Media BA |
|---|---|---|---|---|---|---|
| lightgbm | [42, 123, 2026, 31415, 27182] | 0.915807 | 0.000000 | 0.915807 | 0.915807 | 0.887772 |
| knn | [42] | 0.877454 | 0.000000 | 0.877454 | 0.877454 | 0.836981 |
| bagging | [42, 123, 2026, 31415, 27182] | 0.884547 | 0.002806 | 0.879349 | 0.887456 | 0.825800 |

| Familia | Semilla | Macro-F1 | Balanced accuracy |
|---|---|---|---|
| lightgbm | 42 | 0.915807 | 0.887772 |
| lightgbm | 123 | 0.915807 | 0.887772 |
| lightgbm | 2026 | 0.915807 | 0.887772 |
| lightgbm | 31415 | 0.915807 | 0.887772 |
| lightgbm | 27182 | 0.915807 | 0.887772 |
| knn | 42 | 0.877454 | 0.836981 |
| bagging | 42 | 0.879349 | 0.819975 |
| bagging | 123 | 0.884954 | 0.827449 |
| bagging | 2026 | 0.886480 | 0.827619 |
| bagging | 31415 | 0.884499 | 0.825326 |
| bagging | 27182 | 0.887456 | 0.828630 |

La dispersión refleja la aleatoriedad del algoritmo sobre el mismo holdout. No mide variación entre pacientes. Se mantiene semilla 42 para el modelo definitivo.

La ventaja media de LightGBM sobre Bagging es 0,031259 de macro-F1, frente a una desviación observada de Bagging de 0,002806. LightGBM produce métricas idénticas en las cinco semillas de esta configuración; eso no demuestra estabilidad frente a otras poblaciones. Estas cifras se conservan en tabla y no justifican otro gráfico independiente de estabilidad.

## Padding: predictor exclusivo y ablación

| Representación | Macro-F1 | Balanced accuracy |
|---|---|---|
| Solo padding | 0.234858 | 0.562934 |
| Original | 0.915807 | 0.887772 |
| Segmento útil remuestreado | 0.916973 | 0.890660 |

Control padding-only por clase:

| Clase | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| N | 0.937312 | 0.257900 | 0.404502 | 14494 |
| S | 0.077280 | 0.449438 | 0.131883 | 445 |
| V | 0.092502 | 0.310017 | 0.142489 | 1158 |
| F | 0.041774 | 0.890625 | 0.079804 | 128 |
| Q | 0.269595 | 0.906687 | 0.415612 | 1286 |

| Clase | F1 original | F1 control temporal | Diferencia |
|---|---|---|---|
| N | 0.991546 | 0.990548 | -0.000998 |
| S | 0.852977 | 0.849940 | -0.003037 |
| V | 0.955729 | 0.949241 | -0.006488 |
| F | 0.798283 | 0.811966 | 0.013683 |
| Q | 0.980499 | 0.983170 | 0.002671 |

Cambio macro-F1 control − original: **+0.001166**. El predictor de padding cuantifica información sin observar morfología. La ablación reduce el marcador explícito del sufijo y modifica simultáneamente la escala temporal: su diferencia no identifica causalmente una dependencia exclusiva del padding. Esta información puede ser un shortcut del derivado, pero no es fuga de test. La decisión previa conserva los 187 valores originales para cerrar este benchmark; transferir a señal propia o MIT-BIH original exige otro protocolo de preparación y evaluación.

El padding-only supera la balanced accuracy de Dummy (0,562934 frente a 0,200000), pero obtiene macro-F1 modesto. Para F alcanza recall 0,890625 con precision 0,041774: la sensibilidad procede de muchos falsos positivos. La ablación no produce una caída del rendimiento agregado; no demuestra una ventaja clara de conservar el sufijo en este experimento ni permite descartar otras correlaciones indirectas. F mejora 0,013683 y V empeora 0,006488 de F1 con el control temporal.

## Decisión congelada PRE-TEST

Modelo: **lightgbm**. Fecha de freeze: `2026-09-08T12:26:45.217493+00:00`. ID: `issue85-2026-09-08T12:26:45.204552+00:00`. Checksum: `8504c7e9d2f5fd418075bc15bb80ab20447285bb281cb4a355f48ae33bc3f9fe`. El test no intervino en esta decisión.

Configuración exacta del pipeline:

```json
{
  "family": "lightgbm",
  "params": {
    "boosting_type": "gbdt",
    "colsample_bytree": 1.0,
    "importance_type": "split",
    "learning_rate": 0.14838915115846252,
    "max_depth": -1,
    "min_child_samples": 10,
    "min_child_weight": 0.001,
    "min_split_gain": 0.0,
    "n_estimators": 400,
    "num_leaves": 31,
    "objective": "multiclass",
    "reg_alpha": 0.0,
    "reg_lambda": 1.0,
    "subsample": 1.0,
    "subsample_for_bin": 200000,
    "subsample_freq": 0,
    "verbose": -1
  },
  "representation": "original",
  "scaling": "none",
  "balance": "balanced",
  "random_state": 42
}
```

El JSON versionable conserva además las versiones, todas las identidades de datos, referencia a cada vector oficial, métricas pre-test, hashes del código y evidencia de selección. La representación se decidió antes de abrir test y se conserva con independencia de las cifras finales.

## Validación del ganador

| Clase | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| N | 0.987812 | 0.995308 | 0.991546 | 14494 |
| S | 0.928571 | 0.788764 | 0.852977 | 445 |
| V | 0.960733 | 0.950777 | 0.955729 | 1158 |
| F | 0.885714 | 0.726562 | 0.798283 | 128 |
| Q | 0.983568 | 0.977449 | 0.980499 | 1286 |

Matriz absoluta:

| Real / predicha | N | S | V | F | Q |
|---|---|---|---|---|---|
| N | 14426 | 24 | 25 | 8 | 11 |
| S | 87 | 351 | 5 | 0 | 2 |
| V | 44 | 1 | 1101 | 4 | 8 |
| F | 24 | 0 | 11 | 93 | 0 |
| Q | 23 | 2 | 4 | 0 | 1257 |

Matriz normalizada por fila:

| Real / predicha | N | S | V | F | Q |
|---|---|---|---|---|---|
| N | 0.995308 | 0.001656 | 0.001725 | 0.000552 | 0.000759 |
| S | 0.195506 | 0.788764 | 0.011236 | 0.000000 | 0.004494 |
| V | 0.037997 | 0.000864 | 0.950777 | 0.003454 | 0.006908 |
| F | 0.187500 | 0.000000 | 0.085938 | 0.726562 | 0.000000 |
| Q | 0.017885 | 0.001555 | 0.003110 | 0.000000 | 0.977449 |

## Evaluación final del test

| Macro-F1 | Balanced accuracy | Accuracy descriptiva | Weighted-F1 | Fit (s) | Predict (s) |
|---|---|---|---|---|---|
| 0.921320 | 0.902811 | 0.984698 | 0.984346 | 45.835888 | 0.958486 |

Ajuste final: 87554 filas; evaluación: 21892 filas; llamadas a predict sobre test: 1. Fecha: `2026-09-08T14:34:36.291013+00:00`.

| Clase | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| N | 0.988601 | 0.995695 | 0.992136 | 18118 |
| S | 0.908705 | 0.769784 | 0.833496 | 556 |
| V | 0.964361 | 0.953039 | 0.958666 | 1448 |
| F | 0.857143 | 0.814815 | 0.835443 | 162 |
| Q | 0.993073 | 0.980721 | 0.986859 | 1608 |

Matriz absoluta:

| Real / predicha | N | S | V | F | Q |
|---|---|---|---|---|---|
| N | 18040 | 39 | 27 | 7 | 5 |
| S | 119 | 428 | 7 | 0 | 2 |
| V | 47 | 2 | 1380 | 15 | 4 |
| F | 18 | 0 | 12 | 132 | 0 |
| Q | 24 | 2 | 5 | 0 | 1577 |

Matriz normalizada por fila:

| Real / predicha | N | S | V | F | Q |
|---|---|---|---|---|---|
| N | 0.995695 | 0.002153 | 0.001490 | 0.000386 | 0.000276 |
| S | 0.214029 | 0.769784 | 0.012590 | 0.000000 | 0.003597 |
| V | 0.032459 | 0.001381 | 0.953039 | 0.010359 | 0.002762 |
| F | 0.111111 | 0.000000 | 0.074074 | 0.814815 | 0.000000 |
| Q | 0.014925 | 0.001244 | 0.003109 | 0.000000 | 0.980721 |

## Intervalos de confianza

| Métrica | Percentil 2,5 % | Percentil 97,5 % |
|---|---|---|
| f1_macro | 0.910580 | 0.931392 |
| balanced_accuracy | 0.888062 | 0.916139 |

Bootstrap estratificado de los mismos conteos de predicción: 2000 réplicas, semilla 42. No se entrenan modelos ni se repite predict. Condiciona al soporte observado por clase y a la colección de latidos; sin identificadores no se puede remuestrear por paciente. Puede subestimar incertidumbre por dependencia y no constituye evidencia clínica.

## Validation frente a test

| Métrica | Validation seed 42 | Test final | Test − validation |
|---|---|---|---|
| f1_macro | 0.915807 | 0.921320 | 0.005513 |
| balanced_accuracy | 0.887772 | 0.902811 | 0.015038 |
| accuracy | 0.983839 | 0.984698 | 0.000859 |
| f1_weighted | 0.983432 | 0.984346 | 0.000914 |

Macro-F1 cambia +0.005513. Se reporta sin cambiar la elección. El modelo final dispone de más entrenamiento al incorporar validation; la selección previa sobre el holdout también puede generar optimismo. La comparación no atribuye causalmente la diferencia a una única causa. El test tuvo uso histórico, por lo que no se presenta como globalmente ciego.

La mejora agregada oculta diferencias por clase: F pasa de F1 0,798283 a 0,835443, mientras S pasa de 0,852977 a 0,833496. S es la clase más difícil en test: 119 de sus 556 latidos se confunden con N (21,40 %). F tiene solo 162 ejemplos en test; unos pocos errores pueden modificar apreciablemente su estimación.

## Modelo final y artefactos

| Campo | Valor |
|---|---|
| path | ml/models/classic_heartbeat_v2/final_model.joblib |
| size_bytes | 3229640 |
| sha256 | 42219934ea662d8987a499ff9dd84326c5a587f9f1085021cb31a173e5f3425e |
| estimator_class | LGBMClassifier |
| hyperparameters | {'boosting_type': 'gbdt', 'colsample_bytree': 1.0, 'importance_type': 'split', 'learning_rate': 0.14838915115846252, 'max_depth': -1, 'min_child_samples': 10, 'min_child_weight': 0.001, 'min_split_gain': 0.0, 'n_estimators': 400, 'num_leaves': 31, 'objective': 'multiclass', 'reg_alpha': 0.0, 'reg_lambda': 1.0, 'subsample': 1.0, 'subsample_for_bin': 200000, 'subsample_freq': 0, 'verbose': -1} |
| random_state | 42 |

Entorno:

| Dependencia | Versión |
|---|---|
| python | 3.12.3 |
| numpy | 2.4.4 |
| pandas | 3.0.2 |
| scipy | 1.17.1 |
| scikit-learn | 1.8.0 |
| joblib | 1.5.3 |
| xgboost | 3.2.0 |
| lightgbm | 4.6.0 |
| matplotlib | 3.10.9 |
| nbconvert | 7.17.1 |
| ipykernel | 7.2.0 |

Los PNG locales incluyen baselines, finalistas, padding, matriz validation y matriz test en versión absoluta/normalizada. Las cifras esenciales están en este informe y en los notebooks; los archivos derivados se regeneran localmente.

## Advertencias de ejecución

- UserWarning: X does not have valid feature names, but LGBMClassifier was fitted with feature names

## Conclusión

El modelo clásico seleccionado es **lightgbm**, con macro-F1 final **0.921320** y balanced accuracy **0.902811**. La decisión procede de train/validation v2 y quedó congelada antes del test. Las clases minoritarias y el control de padding se reportan sin ocultar sus limitaciones. Este resultado corresponde exclusivamente a latidos segmentados y no a una clasificación definitiva de ritmos ni a una validación clínica.

## Reproducción y artefactos

Los cálculos originales de 07 se completaron sin reiniciar los baselines válidos. Las ejecuciones posteriores desde kernel limpio verifican y muestran esa misma decisión. 08 ajustó el modelo definitivo y realizó una única llamada a predict sobre test; su reejecución para verificar la presentación reutilizó las predicciones y el modelo guardados, sin reabrir test. Los módulos de entrenamiento y la configuración congelada mantuvieron sus hashes durante la edición de figuras y Markdown.

Desde la raíz, con el entorno existente:

```bash
.venv/bin/python -m pip check
.venv/bin/python -m unittest discover -s ml/tests -p 'test_*.py' -v
.venv/bin/python -m jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=14400 ml/notebooks/07_seleccion_modelos_clasicos_ecg_v2.ipynb
.venv/bin/python -m jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=14400 ml/notebooks/08_evaluacion_final_modelo_clasico_ecg_v2.ipynb
git diff --check
```

No se utiliza `--allow-errors`. Jupyter necesita puertos locales para iniciar el kernel; la primera tentativa en el entorno aislado falló antes de ejecutar celdas y se reintentó con permiso para arrancar el kernel local.

Configuración versionable: `ml/configs/classic_heartbeat_final_v2.json`. Modelo local: `ml/models/classic_heartbeat_v2/final_model.joblib`. Tablas, matrices, figuras, predicciones y registro de acceso al test: `ml/reports/classic_heartbeat_v2/`, ignorado por Git. No se versionan CSV públicos, binarios ni informes derivados ignorados.

El campo `model_spec.balance` es la política efectiva aplicada durante fit. `resolved_estimator_parameters` describe el estimador antes de aplicar esa política mediante el adaptador; su `class_weight: null` no anula el balanceo explícito.

La relectura de 07 con una decisión ya congelada necesita el informe local `development_summary.json`, verificado por hash; un clon que solo contenga Git no incluye ese archivo ignorado. Deben conservarse los resultados locales para reproducir esa relectura. El modelo final se reconstruye desde la configuración y los datos oficiales mediante 08; no se describe la relectura de caché como un nuevo entrenamiento completo de desarrollo.

## Figuras seleccionadas para la memoria

Siete figuras finales, en `ml/reports/classic_heartbeat_v2/figures/`, con fondo blanco, PNG a 300 dpi y recorte ajustado. Las matrices utilizan Blues y contraste automático de las anotaciones. Los valores completos permanecen en tablas. Se revisaron visualmente etiquetas, leyendas, escalas y ausencia de recortes.

| Figura | Notebook | Qué demuestra | Candidata para memoria |
|---|---|---|---|
| `baseline_macro_f1.png` | 07 | Ranking de los doce baselines nuevos, Dummy y corte de finalistas | Sí |
| `finalists_validation.png` | 07 | Macro-F1 y balanced accuracy medias de los candidatos ajustados | Sí |
| `tiempos_finalistas.png` | 07 | Costes medidos de fit y predict; escala logarítmica para comparar KNN y ensembles | Sí |
| `padding_control.png` | 07 | Control de longitudes frente a original y remuestreada; estimadores identificados | Sí |
| `confusion_validacion_final.png` | 07 | Errores absolutos y normalizados del ganador pre-test | Sí |
| `confusion_test_final.png` | 08 | Errores finales absolutos y normalizados de N/S/V/F/Q | Sí |
| `f1_por_clase_test.png` | 08 | Dificultad final de cada clase con eje 0–1 | Sí |

La comparación validation/test y la estabilidad quedan en tablas: no se exportan figuras redundantes. Se omite importancia de posiciones porque no existe alineación fisiológica demostrada y las importancias pueden mezclar morfología y padding. No se generan ROC, SHAP ni matrices de todos los modelos.

Cuatro PNG intermedios de matrices separadas se conservan en `figures/intermedias_no_seleccionadas/` para respetar la conservación de artefactos previos. No se muestran en los notebooks ni forman parte de las siete figuras seleccionadas; las composiciones finales reúnen su información.

## Verificación final de cierre

| Comprobación | Resultado |
|---|---|
| `python --version` del entorno | Python 3.12.3 |
| `pip check` | Sin dependencias incompatibles |
| `unittest discover -s ml/tests -p 'test_*.py' -v` | 21 tests correctos |
| Notebook 07, nbconvert desde kernel limpio y sin `--allow-errors` | 12 celdas de código ejecutadas, 5 figuras, sin errores |
| Notebook 08, nbconvert desde kernel limpio y sin `--allow-errors` | 8 celdas de código ejecutadas, 2 figuras, sin errores |
| Hashes de desarrollo, split, fuentes, decisión y modelo | Verificados; freeze anterior a evaluación final |
| Registro de test y predicciones | Estado completado; una única llamada a predict |
| Notebooks 01–06 | Idénticos a HEAD, comparación de bytes |
| `git diff --check` y espacios finales de archivos nuevos | Correctos |
| Archivos candidatos a versionado | 8; sin CSV, modelos binarios, caches ni datos del dispositivo |
| `git ls-files ml/data/raw ml/models ml/reports` | Solo los tres `.gitkeep` |
| Revisión visual y metadatos de figuras finales | 7 PNG seleccionados, fondo blanco y 300 dpi |

Se comprobaron los archivos nuevos y modificados y no se encontraron secretos ni credenciales. Las advertencias de caché de pip/Matplotlib proceden del entorno aislado sin escritura en sus carpetas de usuario; no provocaron fallos y se utilizó caché temporal. No se modificaron dependencias.

Definition of Done: split oficial reutilizado; catálogo histórico auditado; doce baselines nuevos; finalistas y búsquedas justificadas; balanceo, escalado, padding y semillas comprobados; selección por macro-F1 sin test; decisión congelada; evaluación final única; modelo y predicciones locales persistidos; configuración, métricas por clase, matrices, versiones e informe disponibles; notebooks ejecutados; tests y revisión Git correctos. La línea de latidos segmentados queda lista para revisión/cierre, manteniendo las limitaciones siguientes.

## Limitaciones permanentes

El test se consultó durante Sprint 01 y no es completamente ciego a escala global. La validación oficial se usa repetidamente durante selección y puede producir optimismo. No hay identificadores de paciente ni metadatos fiables de registro/canal; agrupar iguales no garantiza independencia interpaciente. El dataset ya está segmentado y preprocesado. El padding puede aportar información de clase: eso es un posible shortcut, no necesariamente fuga de test. La ablación temporal no aísla exclusivamente padding porque altera la morfología temporal.

Las métricas no constituyen validación clínica. Clasificación de latidos no equivale a clasificación de ritmos. Las capturas del dispositivo no son el conjunto de test de este experimento.

Referencias técnicas: [pipelines y prevención de leakage](https://scikit-learn.org/1.8/common_pitfalls.html), [StratifiedGroupKFold](https://scikit-learn.org/1.8/modules/generated/sklearn.model_selection.StratifiedGroupKFold.html). Las versiones efectivamente ejecutadas son las fijadas en el repositorio.
