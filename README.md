# TFG - Detección y clasificación de ritmos cardíacos en señales ECG mediante aprendizaje automático y desarrollo de una plataforma web interactiva

Este repositorio documenta el desarrollo del Trabajo Fin de Grado de Jorge López Gómez, estudiante del Grado en Ingeniería Informática de la Universidad de Castilla-La Mancha en Talavera de la Reina. El proyecto está tutorizado por Roberto Sánchez Reolid y cotutorizado por Carlos Blanco Martín, y se integra en el entorno académico e investigador del grupo LOUISE del I3A.

El trabajo se articula en dos líneas experimentales de análisis automático de señales ECG y una línea de integración tecnológica. La primera, completada y congelada, aborda la clasificación de latidos ECG individuales mediante el `ECG Heartbeat Categorization Dataset`, disponible en Kaggle y derivado de MIT-BIH, utilizando las clases `N`, `S`, `V`, `F` y `Q`. La segunda aborda la detección y clasificación de ritmos cardíacos a partir de registros ECG continuos de la `MIT-BIH Arrhythmia Database` original distribuida por PhysioNet, conservando el contexto temporal necesario para estudiar modelos clásicos, arquitecturas de aprendizaje profundo y modelos basados en Transformers. De forma complementaria, el proyecto desarrolla una cadena técnica de adquisición, transmisión, almacenamiento y visualización de señal ECG experimental mediante un dispositivo físico y una plataforma web interactiva.

## Resumen ejecutivo

El proyecto se encuentra en desarrollo activo y combina investigación, ingeniería de software y prototipado de sistema embebido. A día de hoy el repositorio incluye:

* una primera línea experimental de clasificación de latidos ECG `N/S/V/F/Q` con el dataset de Kaggle derivado de MIT-BIH y modelos clásicos de aprendizaje automático;
* un firmware funcional para ESP8266/Wemos D1 con lectura analógica, pantalla OLED y publicación MQTT sobre TLS;
* un backend Node.js que actúa como puente entre MQTT y WebSocket;
* un frontend React/Vite para visualización en directo y reproducción de capturas;
* documentación técnica de arquitectura, seguridad, pruebas y cierres de sprint;
* capturas reales organizadas de forma local para preservar trazabilidad y privacidad.

Todo el sistema se mantiene como prototipo experimental y no tiene finalidad diagnóstica.

**Continuidad al 03/11/2026:** el [plan tras la tutoría](docs/sprint/plan_post_tutoria_2026-11-03.md) organiza las nuevas peticiones en siete entregas: precarga, demostración con ambos ritmos, FC/leyenda, latencia, ensemble ponderado, explicación y tres vistas. [E1: preparación automática de V3](docs/architecture/precarga_v3_directo_replay.md) está implementada y comprobada localmente, con inicio explícito del análisis. Las demás entregas permanecen pendientes; los intervalos anotados de los registros 202 y 201 orientan la futura demostración.

La versión integrada dispone de [CNN 1D multiescala · ensemble v3](docs/ml/GUIA_USO_MODELO_PROPIO_V3.md) y de [resaltado de ventanas candidatas AFIB](docs/architecture/segmentos_arritmia_ecg.md), adaptado a vistas de 5/8/10/20 s. La [auditoría del detector](docs/ml/auditoria_detector_v3_2026-11-02.md) conserva métricas, errores y límites: la validación reutilizada y la integración técnica no acreditan eficacia clínica en el dispositivo.

**E5-B, 09/11/2026:** la [comparación de doce combinaciones de expertos](docs/ml/e5b_resultados_combinacion.md) conserva V3: ninguna cumple los criterios prospectivos. La aplicación incorpora una [revisión de decisiones archivadas](docs/architecture/comite_expertos_archivo.md), con scores, calibradores, pesos, votos y errores reales. No añade un clasificador operativo ni ejecuta inferencias al inspeccionar resultados. La [guía de cierre y demostración](docs/ml/e5_cierre_y_limitaciones.md) explica cómo activar el archivo local y encontrar las figuras para la memoria. Sin ese archivo, el visor informa de su indisponibilidad; V3 conserva su funcionamiento.

**Corte histórico al 29/10/2026:** el [cierre técnico de Sprint 10](docs/sprint/cierreSprint10.md), su [inventario para C7](docs/sprint/inventarioSprint10_C7.md) y el [estado de IA](docs/ml/estado_ia_ritmos_2026-10-29.md) reúnen resultados, integración y deudas de esa fecha. El cierre se preparó con alcance parcial para aceptación del autor. Las [decisiones de tutoría del 06/10](docs/architecture/decisiones_post_tutoria_2026-10-06.md) se conservan como autoridad histórica. La tabla siguiente corresponde a ese corte; la continuidad posterior está enlazada arriba.

| Área | Estado documentado al 29/10 | Dirección confirmada y pendiente en ese corte |
|---|---|---|
| Ritmos e IA | Ventanas de desarrollo N/AFIB y comparación de modelos ejecutadas; seeds y controles FCN completos | Generalización limitada; D02 pendiente, #139 FREEZE_BLOCKED y #122 NOT_PERFORMED/BLOCKED; test reservado |
| Fuentes principales de Replay | Capturas/CSV y biblioteca MIT-BIH; consumidor y servicio integrados | C142 verificó 4/4 parejas offline/web con 8/8 operaciones, conservando AFIB→N; nueva inferencia entrenada requiere GO |
| ECG sintético | McSharry técnico reducido elegido en #106; fixtures identificados | Implementación/validación #144 no acreditadas; no augmentación ni AFIB clínica implícitas |
| Procesamiento y FC | RAW/filtro visual separados, eventos e intervalos trazables, colores contextuales de reposo | R anatómica y exactitud de FC no acreditadas; candidato causal NOT_PROMOTED; zonas deportivas/FCmáx/FN pendientes |
| Predicción temporal | Ventanas e historial de resultados implementados; procedimiento de episodios diseñado | Detector/evaluación de inicio, final y duración de episodios NOT_IMPLEMENTED/NOT_PERFORMED |

HF significa High Frequency y LF Low Frequency en las consignas de frecuencia cardíaca: `HF > 200 lpm` y `LF < 25 lpm`. Son distintas de las cinco zonas visuales orientativas 50–60 %, 60–70 %, 70–80 %, 80–90 % y 90–100 % de una FC máxima de referencia cuya obtención sigue pendiente de justificación. No designan bandas espectrales. `FN` sigue pendiente de aclaración.

Las capturas propias deben tener presencia en la parte de IA mediante un papel experimental justificado. Siguen en cuentas ADC, con derivación no confirmada y sin ground truth clínico independiente: requieren un perfil compatible antes de inferir, adaptar o relacionarlas con MLII/mV de MIT-BIH, sin inventar etiquetas ni mezclarlas directamente. El ECG sintético tampoco sustituye automáticamente MIT-BIH ni aporta una verdad clínica; su método, etiquetas, procedencia y papel en el pipeline se justificarán antes de usarlo.

## Contexto institucional

Este TFG se enmarca en la Universidad de Castilla-La Mancha, en el campus de Talavera de la Reina, y se apoya en la actividad investigadora del grupo LOUISE.

* Autor: Jorge López Gómez.
* Tutor: Roberto Sánchez Reolid.
* Cotutor: Carlos Blanco Martín.
* Titulación: Grado en Ingeniería Informática.
* Ámbito del proyecto: análisis de señal ECG, aprendizaje automático y plataforma web interactiva.

## Estado del repositorio

El repositorio no está cerrado; sigue evolucionando de forma iterativa hasta la memoria final del TFG. La documentación, las pruebas y los componentes de software se actualizan conforme avanza el desarrollo, por lo que este README debe entenderse como una guía viva del estado actual del proyecto.

## Estructura del proyecto

```text
backend/              # Servidor Node.js para MQTT, WebSocket y capturas
docs/                 # Documentación técnica, de sprints, pruebas y seguridad
├── architecture/     # Arquitectura del sistema y comunicación del dispositivo
├── data/             # Análisis de datos y diferencias entre fuentes
├── hardware/         # Documentación del dispositivo ECG
├── ml/               # Protocolo y guía reproducible de Machine Learning
├── security/         # Documentación de seguridad
├── sprint/           # Planificación y cierre de sprints
└── tests/            # Pruebas técnicas documentadas

firmware/
└── ecg-device/       # Firmware PlatformIO del dispositivo ECG
    ├── include/      # Plantillas de configuración y credenciales locales
    ├── src/          # Código fuente del firmware
    └── test/         # Carpeta reservada para pruebas del firmware

frontend/             # Visor web React/Vite para señal en directo y replay

ml/
├── README.md          # Entrada rápida al área de Machine Learning
├── configs/           # Configuraciones declarativas y decisión congelada del #85
├── data/
│   ├── raw/          # Datasets originales sin modificar
│   ├── manifests/    # Identidad, procedencia y esquema de los datasets
│   ├── processed/    # Datos transformados o derivados
│   ├── splits/       # Índices y metadatos de particiones reproducibles
│   └── real/         # Capturas reales organizadas por sujeto y sesión
├── notebooks/        # Notebooks de exploración, preparación, entrenamiento y evaluación
├── models/           # Modelos entrenados generados localmente
├── reports/          # Métricas, gráficas y resultados generados localmente
├── src/              # Utilidades con una responsabilidad estable
└── tests/            # Validaciones independientes de artefactos reproducibles

scripts/              # Utilidades auxiliares del proyecto
```

Los CSV de `ml/data/raw/`, los derivados históricos de `ml/data/processed/`, las capturas de `ml/data/real/`, los modelos y los informes se mantienen localmente. El manifiesto de `ml/data/manifests/` y los índices de `ml/data/splits/` son artefactos pequeños y auditables que sí pueden versionarse. La organización y los comandos de reproducción se describen en [`docs/ml/README.md`](docs/ml/README.md).

El archivo `firmware/ecg-device/include/secrets.h` y las capturas reales de señal ECG se mantienen fuera del repositorio. En su lugar, se proporciona `secrets.example.h` como plantilla de configuración sin credenciales reales.

## Línea experimental 1: clasificación de latidos ECG

Para la primera línea experimental del TFG se utiliza el dataset público [ECG Heartbeat Categorization Dataset](https://www.kaggle.com/datasets/shayanfazeli/heartbeat), disponible en Kaggle y derivado de la MIT-BIH Arrhythmia Database.

Esta línea corresponde específicamente a una tarea de **clasificación de latidos ECG individuales**, y no a una clasificación de ritmos cardíacos. El subconjunto utilizado contiene latidos previamente segmentados y preprocesados, representados mediante 187 valores de señal y una etiqueta de clase. Para esta experimentación se utilizan los siguientes archivos:

```text
ml/data/raw/
├── mitbih_train.csv
└── mitbih_test.csv
```

Cada fila representa un latido ECG segmentado. Las primeras columnas contienen los valores de la señal y la última columna contiene la etiqueta de clase.

Los archivos originales se mantienen localmente en `ml/data/raw/` y no se suben al repositorio debido a su tamaño.

## Flujo histórico del Sprint 1

* `mitbih_train.csv`: conjunto de entrenamiento.
* `mitbih_test.csv`: conjunto de prueba.

Estos archivos sirvieron como base para la exploración inicial, la preparación de datos, el entrenamiento de modelos baseline y la evaluación comparativa realizada durante el Sprint 1.

Esta descripción corresponde al flujo histórico del Sprint 01. En esa etapa el test fue inspeccionado y se utilizó para comparar modelos, por lo que no es completamente ciego a escala global. El nuevo flujo experimental utiliza `mitbih_train.csv` como desarrollo y reserva `mitbih_test.csv` para la evaluación final de configuraciones ya seleccionadas.

## Clases de latidos del dataset

En esta línea experimental se trabaja con cinco clases de latidos ECG:

| Etiqueta | Clase | Descripción |
|---:|---|---|
| 0 | N | Latido normal |
| 1 | S | Latido supraventricular |
| 2 | V | Latido ventricular |
| 3 | F | Latido de fusión |
| 4 | Q | Latido desconocido o no clasificable |

El dataset presenta un desbalanceo importante entre clases, con una presencia mayoritaria de la clase `N`. Por este motivo, la evaluación no se basa únicamente en la accuracy, sino también en métricas como F1 macro, F1 weighted, métricas por clase y matrices de confusión.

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
* conclusiones iniciales sobre la adecuación del dataset para modelos de aprendizaje automático tradicional.

## Notebook de preparación de datos

El segundo notebook del proyecto se encuentra en:

```text
ml/notebooks/02_preparacion_datos_modelos_clasicos.ipynb
```

Este notebook prepara los datos ECG para su uso posterior con modelos de aprendizaje automático tradicional. Las operaciones realizadas son:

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

## Notebook de entrenamiento de modelos baseline

El tercer notebook del proyecto se encuentra en:

```text
ml/notebooks/03_entrenamiento_modelos_clasicos_baseline.ipynb
```

Este notebook entrena una primera batería de modelos baseline de aprendizaje automático tradicional para la clasificación de latidos ECG. El objetivo de esta fase no es obtener todavía el modelo definitivo ni realizar una optimización exhaustiva de hiperparámetros, sino establecer una línea base comparativa entre distintas familias de modelos.

Los modelos incluidos son:

* `DummyClassifier`, como modelo de referencia mínimo.
* Regresión Logística.
* Gaussian Naive Bayes.
* Árbol de Decisión.
* KNN.
* Random Forest.
* SVM lineal.
* Bagging.
* AdaBoost.
* Gradient Boosting.
* XGBoost.
* LightGBM.

Para cada modelo se calculan métricas iniciales de clasificación sobre el conjunto de test:

* accuracy.
* precision macro y weighted.
* recall macro y weighted.
* F1-score macro y weighted.
* matriz de confusión.
* tiempo de entrenamiento.
* tiempo de predicción.

Debido al desbalanceo entre clases, la comparación no debe basarse únicamente en la accuracy. Se presta especial atención a las métricas macro, ya que permiten valorar mejor el comportamiento del modelo en clases minoritarias.

## Resultados y modelos generados

Al ejecutar el notebook de entrenamiento se generan localmente los modelos entrenados en:

```text
ml/models/baseline_classic_models/
├── dummyclassifier_baseline.joblib
├── regresion_logistica_baseline.joblib
├── gaussian_naive_bayes_baseline.joblib
├── arbol_de_decision_baseline.joblib
├── knn_baseline.joblib
├── random_forest_baseline.joblib
├── svm_lineal_baseline.joblib
├── bagging_baseline.joblib
├── adaboost_baseline.joblib
├── gradient_boosting_baseline.joblib
├── xgboost_baseline.joblib
└── lightgbm_baseline.joblib
```

También se genera una estructura organizada de resultados en:

```text
ml/reports/baseline_classic_models/
├── summary/
│   └── resultados_modelos_clasicos_baseline.csv
├── classification_reports/
│   └── classification_report_<modelo>.csv
├── confusion_matrices/
│   ├── csv/
│   │   └── confusion_matrix_<modelo>.csv
│   └── png/
│       └── confusion_matrix_<modelo>.png
├── figures/
│   ├── comparacion_f1_macro_modelos_baseline.png
│   └── comparacion_tiempos_entrenamiento_modelos_baseline.png
└── metadata/
    └── metadata_entrenamiento_modelos_clasicos_baseline.json
```

Estos archivos no se suben al repositorio porque son resultados derivados y pueden regenerarse ejecutando los notebooks correspondientes.

## Resumen de la ejecución inicial de modelos

En la ejecución inicial del notebook de entrenamiento se entrenaron los modelos sobre el conjunto completo de entrenamiento, con 87.554 muestras, y se evaluaron sobre el conjunto de test, con 21.892 muestras.

Los mejores resultados iniciales según F1-score macro fueron:

| Modelo | Accuracy | F1 macro | F1 weighted | Tiempo entrenamiento |
|---|---:|---:|---:|---:|
| LightGBM | 0.9697 | 0.8781 | 0.9709 | 42.95 s |
| KNN | 0.9747 | 0.8680 | 0.9737 | 0.02 s |
| Bagging | 0.9723 | 0.8637 | 0.9706 | 155.96 s |
| Random Forest | 0.9725 | 0.8602 | 0.9707 | 8.03 s |
| XGBoost | 0.9683 | 0.8533 | 0.9664 | 15.38 s |

Aunque KNN obtiene la mayor accuracy, LightGBM obtiene el mejor F1-score macro en esta ejecución inicial. Esto resulta relevante porque el dataset presenta un desbalanceo importante entre clases y las métricas macro permiten observar mejor el rendimiento sobre clases minoritarias.

Estos resultados deben interpretarse como una línea base inicial. La optimización de hiperparámetros, las técnicas avanzadas de balanceo de clases y la selección de características se plantean como fases posteriores del trabajo.

## Notebook de evaluación de resultados

El cuarto notebook del proyecto se encuentra en:

```text
ml/notebooks/04_evaluacion_resultados_modelos_clasicos.ipynb
```

Este notebook evalúa e interpreta de forma comparativa los resultados obtenidos por los modelos baseline entrenados en el notebook anterior. A diferencia del notebook de entrenamiento, esta fase no vuelve a entrenar modelos, sino que carga los resultados generados previamente y los analiza desde una perspectiva comparativa.

El objetivo principal es documentar de forma clara qué modelos ofrecen mejores resultados iniciales, cómo se comportan ante el desbalanceo de clases y qué limitaciones aparecen en esta primera aproximación experimental.

Las operaciones realizadas en este notebook son:

* carga de la tabla resumen de métricas generada por el notebook de entrenamiento;
* comparación de los modelos mediante accuracy, precision, recall, F1 macro y F1 weighted;
* identificación del mejor modelo según F1 macro;
* identificación del mejor modelo según accuracy;
* comparación entre el modelo con mejor F1 macro y el modelo con mejor accuracy;
* análisis de tiempos de entrenamiento y predicción;
* carga y análisis de informes de clasificación por clase;
* análisis de clases mejor y peor clasificadas;
* revisión del efecto del desbalanceo entre clases;
* carga de matrices de confusión de los modelos principales;
* generación de matrices de confusión normalizadas;
* identificación de las confusiones más frecuentes entre clases;
* generación de gráficas comparativas;
* generación de un informe Markdown con conclusiones iniciales.

Debido al fuerte desbalanceo entre clases, este notebook presta especial atención al F1-score macro y a las métricas por clase. Aunque algunos modelos alcanzan valores elevados de accuracy, esta métrica no debe interpretarse de forma aislada, ya que puede estar influida por el predominio de la clase mayoritaria.

En esta evaluación inicial, LightGBM obtiene el mejor F1-score macro, mientras que KNN obtiene la mayor accuracy. Esta diferencia refuerza la necesidad de analizar varias métricas y no seleccionar el modelo únicamente a partir de la accuracy.

Una accuracy elevada sobre el conjunto de test no implica necesariamente que el modelo sea definitivo ni permite descartar por completo el sobreajuste. Para estudiar con más profundidad el posible sobreajuste sería necesario comparar métricas de entrenamiento y test, aplicar validación cruzada o evaluar los modelos sobre un conjunto externo. Estas comprobaciones se plantean como trabajo posterior.

## Resultados generados por la evaluación

Al ejecutar el notebook de evaluación se genera la siguiente estructura:

```text
ml/reports/baseline_classic_models/evaluation/
├── summary/
│   └── comparativa_modelos_baseline.csv
├── figures/
│   ├── accuracy_vs_f1_macro_modelos_baseline.png
│   ├── f1_macro_vs_tiempo_prediccion_modelos_baseline.png
│   ├── comparacion_metricas_modelos_principales.png
│   ├── metricas_por_clase_<modelo>.png
│   ├── comparacion_f1_por_clase_modelos_principales.png
│   └── desbalanceo_vs_f1_<modelo>.png
├── per_class_analysis/
│   ├── analisis_por_clase_<modelo>.csv
│   ├── comparacion_por_clase_modelos_principales.csv
│   └── analisis_desbalanceo_<modelo>.csv
├── confusion_matrices/
│   ├── confusion_matrix_<modelo>_raw.png
│   ├── confusion_matrix_<modelo>_normalized.png
│   └── confusiones_principales_<modelo>.csv
├── markdown/
│   └── informe_evaluacion_modelos_clasicos_baseline.md
└── metadata/
    └── metadata_evaluacion_modelos_clasicos_baseline.json
```

Estos archivos también son resultados derivados y no se suben al repositorio. Pueden regenerarse ejecutando el notebook de evaluación.

## Flujo reproducible de Machine Learning

Los notebooks históricos `01`–`04` se conservan como evidencia del Sprint 01. La experimentación reproducible para cerrar la línea de clasificación de latidos ECG durante el Sprint 06 parte de:

```text
ml/notebooks/05_exploracion_dataset_ecg_v2.ipynb
ml/notebooks/06_preparacion_particionado_ecg_v2.ipynb
ml/notebooks/07_seleccion_modelos_clasicos_ecg_v2.ipynb
ml/notebooks/08_evaluacion_final_modelo_clasico_ecg_v2.ipynb
```

El notebook `05` caracteriza exclusivamente el conjunto de desarrollo y verifica su identidad mediante el manifiesto canónico. El notebook `06` genera una única partición estratificada y compatible con grupos de señales exactamente iguales. La definición persistida se encuentra en:

```text
ml/data/splits/mitbih_kaggle/
├── ecg_v2_split_indices.npz
└── ecg_v2_split_metadata.json
```

Todos los modelos clásicos evaluados dentro de esta línea de clasificación de latidos deben reutilizar estos índices y no deben crear nuevas divisiones ni utilizar el conjunto de test para seleccionar modelos, transformaciones o hiperparámetros. El conjunto `mitbih_test.csv` queda reservado para la evaluación final de las configuraciones seleccionadas.

Los modelos temporales y basados en Transformers se estudiaron sobre MIT-BIH original, con [protocolo #92](docs/ml/issue_92_protocolo_ritmos_ecg.md), partición por grupos independiente de latidos y [dataset de desarrollo #103](docs/ml/issue_103_dataset_desarrollo_ritmos.md). La [síntesis de IA](docs/ml/estado_ia_ritmos_2026-10-29.md) conserva resultados, fallos y límites de la comparación; no constituye evaluación final de test.

El #85 completó la selección en 07 y la evaluación final en 08: LightGBM obtuvo macro-F1 0,921320 y balanced accuracy 0,902811 sobre latidos segmentados. Con los artefactos locales existentes, la reejecución verifica y muestra la decisión congelada sin repetir la selección ni abrir de nuevo el test. Las limitaciones y evidencias están en [el informe del #85](docs/ml/issue_85_modelos_clasicos_ecg.md).

La guía completa del flujo reproducible se encuentra en [`docs/ml/README.md`](docs/ml/README.md).

## Línea experimental 2: detección y clasificación de ritmos cardíacos

La segunda línea experimental utiliza como dataset principal la versión original de la [MIT-BIH Arrhythmia Database](https://physionet.org/content/mitdb/1.0.0/), distribuida por PhysioNet. A diferencia del dataset de Kaggle empleado para clasificación de latidos individuales, esta base de datos conserva registros ECG continuos y anotaciones temporales, lo que permite estudiar patrones que dependen de la evolución de la señal a lo largo del tiempo.

El [protocolo #92](docs/ml/issue_92_protocolo_ritmos_ecg.md), aceptado en el [cierre del Sprint 07](docs/sprint/cierreSprint07.md), define el problema inicial N frente a AFIB sobre MLII seleccionado por nombre, amplitud física en mV y frecuencia de origen de 360 Hz. La cohorte experimental contiene 44 registros y 43 grupos. La [asignación persistida](ml/data/splits/mitbih_original/rhythm_protocol_v1.json), con semilla 42, fija 27/8/8 grupos y 28/8/8 registros para train/validation/test. 201/202 permanecen en un único grupo, con señales y relojes separados.

Tras la tutoría, el binario es el punto de partida, no un alcance definitivamente cerrado. La incorporación de hasta dos ritmos adicionales requiere auditar sujetos, registros, duración, episodios y ventanas utilizables únicamente en train/validation. El soporte de test, incluidas las tablas globales históricas, no decide las clases; se registrará al evaluar el protocolo congelado, limitando conclusiones si no permite evaluarlas. No hay clases adicionales aceptadas ni se sobrescribe o regenera la asignación existente.

La [auditoría del #86](docs/ml/issue_86_auditoria_mitbih_original.md) cubrió el corpus completo: 48 registros, 47 grupos y 15 etiquetas de ritmo. Esa exploración precedió a la asignación, por lo que el test no fue completamente desconocido desde el inicio. Desde la asignación permanece reservado y no se utiliza para elegir ventanas, preparación, características, arquitecturas, hiperparámetros o modelos.

La fuente canónica está en `ml/data/raw/mitbih_original/1.0.0/`. [#103](docs/ml/issue_103_dataset_desarrollo_ritmos.md) construyó train/validation y seleccionó 10 s mediante la regla predeclarada: 4.165 ventanas train y 1.154 validation, completas y puras, sin solapamiento y con rejilla desde la muestra 0. La comparación histórica de duración no se reabre ni se regenera la partición.

Los candidatos de [#95](docs/ml/issue_95_candidatos_entorno_ritmos.md) y la adaptación publicada de [#105](docs/ml/issue_105_metodos_publicados_comparacion_propia.md) dieron lugar a Dummy/RF-G2, SVM, LightGBM, FCN, BiLSTM, TCN, TST y Andreotti. BiLSTM conserva FAILED con métricas/recarga y costes ausentes; Andreotti, INTERRUPTED con resultado parcial; TCN/TST y el escenario FCN completaron sus ejecuciones. El gate QRS de #121 falló y G1/#122 siguen suspendidos. La suficiencia de la aportación propia permanece pendiente de decisión académica D02; la integración técnica no la resuelve.

## Firmware del dispositivo ECG

A partir del Sprint 2 se incorpora el desarrollo del firmware del dispositivo ECG físico en:

```text
firmware/ecg-device/
```

El firmware está desarrollado con PlatformIO y el framework Arduino para ESP8266/Wemos D1. Su objetivo inicial es validar la cadena técnica de adquisición y transmisión de muestras desde el dispositivo físico.

El prototipo utiliza una configuración física de tres electrodos conectados a un módulo de adquisición ECG, cuya salida se captura mediante un único canal analógico en la entrada `A0` del ESP8266/Wemos D1. Por tanto, la presencia de tres electrodos no implica la adquisición simultánea de tres derivaciones ECG. La derivación concreta correspondiente a la señal obtenida no se considera clínicamente confirmada y se mantiene identificada como `unknown`.

Las funcionalidades principales implementadas son:

* lectura analógica desde el pin `A0`;
* conexión WiFi mediante red compartida desde el teléfono móvil;
* sincronización horaria mediante NTP;
* comunicación MQTT sobre TLS con Mosquitto;
* validación del broker mediante fingerprint del certificado TLS;
* autenticación MQTT mediante usuario y contraseña;
* conservación de lecturas en FIFO y publicación de lotes JSON `ecg_batch`;
* visualización de estado en pantalla OLED;
* uso de identificadores pseudónimos de sesión y sujeto.

La pantalla OLED conserva los avisos de arranque y conexión. Su actualización periódica está desactivada por defecto para reducir pausas de adquisición; al activar el diagnóstico puede mostrar:

```text
ECG DEVICE
WiFi:OK   TLS:OK
MQTT:OK
A0:520    PUB:OK
IP:10.59.233.101
```

Esta visualización de diagnóstico permite comprobar la conexión y el resultado local de publicación; no confirma que el broker o el backend hayan recibido las muestras.

## Formato de muestras ECG reales

Las muestras publicadas por el dispositivo se envían al topic MQTT:

```text
ecg/devices/ecg_001/samples
```

El firmware de #84 publica `ecg_batch`, con metadatos comunes y objetos `{sample_index, time_ms, value}` dentro de `samples`. El [contrato completo](docs/architecture/formato_muestras_ecg.md) define tamaños y contadores. El siguiente formato individual histórico continúa siendo compatible con backend y frontend:

```json
{
  "device_id": "ecg_001",
  "session_id": "session_001",
  "subject_id": "subject_001",
  "protocol": "mqtt_tls",
  "source": "A0",
  "lead": "unknown",
  "sample_index": 1,
  "time_ms": 11529,
  "acquisition_sampling_rate_hz": 200,
  "publish_interval_ms": 100,
  "value": 514
}
```

El campo `source` se mantiene como `A0`, ya que la adquisición se realiza desde la entrada analógica del dispositivo.

El campo `lead` se mantiene como `unknown`, porque todavía no se ha validado clínicamente la correspondencia exacta de la señal capturada con una derivación concreta como `Lead I` o `Lead II`.

Los campos `session_id` y `subject_id` se utilizan como identificadores pseudónimos para diferenciar capturas sin incluir datos personales identificativos.

El campo `acquisition_sampling_rate_hz` indica la frecuencia objetivo de adquisición configurada en firmware, actualmente establecida en 200 Hz. Esta frecuencia objetivo debe distinguirse de la cadencia de lecturas registradas, de muestras recibidas y de publicación MQTT. Las capturas no certifican la frecuencia física exacta de conversión ADC.

El campo `publish_interval_ms` conserva el objetivo de 100 ms entre publicaciones. Una FIFO estática de 512 lecturas envía hasta 32 muestras por lote y cuenta el overflow en `dropped_samples`. Solo retira lecturas cuando PubSubClient acepta localmente el envío QoS 0; esto no es un ACK del broker. La FIFO no reconstruye lecturas omitidas mientras WiFi/TLS ocupa el bucle. Las capturas físicas verifican la mejora de continuidad, con pérdidas explícitas ante bloqueos acumulados. `session_015` mide 163,841 muestras recibidas/s y 1871 descartes nuevos; véase el [resultado y trabajo pendiente](docs/architecture/issue_84_tolerancia_latencia.md#resultado-físico-session_015).

La validación física final de #84 es `session_016`: 15613 muestras en 83,451 s, 187,080 muestras recibidas/s y 61 descartes nuevos (0,389 % del rango de índices), todos contabilizados. No se afirma adquisición sin pérdidas ni 200 Hz efectivos. Los bloqueos prolongados WiFi/TLS quedan documentados como trabajo futuro en el [informe final](docs/architecture/issue_84_tolerancia_latencia.md#validación-física-final-session_016).

## Plataforma web ECG

Durante el Sprint 04 se incorporó la primera plataforma web funcional del proyecto. Esta capa conecta el dispositivo físico con una interfaz visual accesible desde navegador y permite trabajar tanto con señal en directo como con capturas guardadas.

La arquitectura actual queda organizada de la siguiente forma:

```text
ecg-device -> MQTT/TLS -> backend Node.js -> WebSocket -> frontend React/Vite
```

El backend recibe las muestras publicadas por el dispositivo mediante MQTT sobre TLS, las normaliza y las reenvía al navegador mediante WebSocket. Además, gestiona la creación, listado, carga y borrado de capturas reales almacenadas en `ml/data/real/` para poder reproducir sesiones y conservar evidencias experimentales.

El frontend ofrece dos modos principales de trabajo:

* `Directo`, para visualizar la adquisición real de una persona conectada al `ecg-device`, recibida en tiempo real desde el backend.
* `Replay CSV`, para reproducir capturas locales o sesiones ya guardadas.

Replay ya integra capturas propias y biblioteca MIT-BIH, con anotación de referencia separada de las entradas del predictor. A0/ADC mantiene el dictamen de incompatibilidad con FCN MLII/mV/360 Hz. El filtro implementado conserva `OFF → RAW` y `ON → derivado visual`, sin cambiar la receta científica ni acreditar precisión diagnóstica. Los eventos provisionales, intervalos y soporte de la FC se describen en el [informe de Directo](docs/architecture/ecg_directo_fidelidad_visual.md).

La interfaz también incorpora un panel de telemetría, una rejilla tipo ECG en `canvas`, una ventana temporal deslizante y guardado local de capturas. El estimador muestra eventos provisionales, intervalos entre ellos y FC con soporte trazable; no se acredita identificación anatómica de ondas R ni exactitud fisiológica de la frecuencia.

Todo este bloque se mantiene explícitamente como funcionalidad experimental y no diagnóstica.

## Comunicación MQTT sobre TLS

Durante el Sprint 2 se reforzó la comunicación del dispositivo mediante MQTT sobre TLS. La comunicación MQTT sin cifrado se considera únicamente una prueba preliminar local, pero la versión final del sprint utiliza el puerto seguro `8883`.

Las medidas aplicadas son:

* uso de MQTT sobre TLS;
* configuración de Mosquitto con certificado de servidor;
* autenticación mediante usuario y contraseña MQTT;
* desactivación de conexiones anónimas;
* control de acceso básico mediante ACL;
* validación del broker mediante fingerprint en el ESP8266;
* exclusión de credenciales reales del repositorio.

La configuración sensible, como credenciales WiFi, usuario MQTT, contraseña MQTT y dirección del broker, se guarda localmente en:

```text
firmware/ecg-device/include/secrets.h
```

Este archivo no debe subirse al repositorio. La plantilla disponible es:

```text
firmware/ecg-device/include/secrets.example.h
```

## Ejecución del firmware

Para compilar y cargar el firmware se debe acceder al directorio:

```bash
cd firmware/ecg-device
```

Compilar el proyecto:

```bash
pio run
```

Subir el firmware al dispositivo:

```bash
pio run --target upload
```

Abrir el monitor serie:

```bash
pio device monitor
```

Antes de ejecutar el firmware, debe existir un archivo `secrets.h` local basado en `secrets.example.h`, con los valores reales de WiFi y MQTT del entorno de pruebas.

## Ejecución del backend y del frontend

Para levantar la plataforma web del proyecto en desarrollo local se recomienda iniciar primero el backend y después el frontend.

Backend:

```bash
cd backend
npm install
npm run dev
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

Si se prefiere una ejecución sin recarga automática en el backend, también puede utilizarse `npm start`.

## Pruebas realizadas con el dispositivo

Durante el Sprint 2 se realizaron dos pruebas principales del dispositivo físico:

### Prueba funcional integrada

Se validó la cadena completa:

```text
ECG-SENSOR
→ ESP8266/Wemos D1
→ Lectura A0
→ Pantalla OLED
→ WiFi
→ MQTT sobre TLS
→ Mosquitto
→ mosquitto_sub
```

Esta prueba confirmó que el dispositivo podía leer valores desde `A0`, conectarse a la red WiFi, establecer una conexión MQTT segura y publicar mensajes recibidos desde el portátil.

### Primera captura técnica real con el dispositivo ECG

Se realizó una primera captura técnica real con el dispositivo ECG y los electrodos colocados. La captura se realizó con identificadores pseudónimos:

```text
device_id = ecg_001
session_id = session_001
subject_id = subject_001
```

Los resultados resumidos fueron:

| Métrica | Resultado aproximado |
|---|---:|
| Mensajes recibidos | 650 |
| Duración aproximada | 73,1 s |
| Frecuencia efectiva de publicación | 8,88 mensajes/s |
| Valor mínimo observado | 185 |
| Valor máximo observado | 715 |
| Media aproximada | 518,16 |
| Mediana aproximada | 511 |
| Saturación a 0 | No observada |
| Saturación cerca de 1023 | No observada |

La captura valida técnicamente la cadena de adquisición y transmisión, pero no debe interpretarse como una señal ECG clínicamente validada ni permite realizar diagnóstico médico.

El archivo completo de captura real se conserva únicamente en local y no se sube al repositorio.


## Organización de datos

Los datos originales se almacenan en:

```text
ml/data/raw/
```

La identidad, procedencia y esquema de los datasets se registran en:

```text
ml/data/manifests/
```

Los datos transformados o derivados se almacenan en:

```text
ml/data/processed/
```

Los índices y metadatos de particiones reproducibles se almacenan en:

```text
ml/data/splits/
```

Las capturas del dispositivo permanecen separadas en:

```text
ml/data/real/
```

Los modelos entrenados se guardan localmente en:

```text
ml/models/
```

Los resultados, métricas y gráficas generadas se almacenan localmente en:

```text
ml/reports/
```

## Entorno de trabajo

El entorno validado para los notebooks reproducibles utiliza Python 3.12.3. Las dependencias directas están fijadas con versiones exactas en `requirements.txt`.

Para crear el entorno desde la raíz:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
```

Opcionalmente, se puede registrar el entorno como kernel de Jupyter:

```bash
.venv/bin/python -m ipykernel install --user --name tfg-ecg --display-name "Python (TFG ECG)"
```

El entorno virtual `.venv/` no se sube al repositorio. Los comandos documentados usan explícitamente `.venv/bin/python` para no depender de un alias global `python`.

## Ejecución recomendada

El nuevo flujo reproducible se ejecuta desde kernel nuevo y en este orden:

```text
1. ml/notebooks/05_exploracion_dataset_ecg_v2.ipynb
2. ml/notebooks/06_preparacion_particionado_ecg_v2.ipynb
```

Ambos utilizan exclusivamente `mitbih_train.csv`. El segundo depende de la identidad y las decisiones metodológicas documentadas por el primero, y fija los índices que reutilizarán los modelos clásicos de clasificación de latidos durante el Sprint 06.

Para reproducir específicamente la evidencia histórica del Sprint 01, el orden original es:

```text
1. ml/notebooks/01_exploracion_dataset_ecg.ipynb
2. ml/notebooks/02_preparacion_datos_modelos_clasicos.ipynb
3. ml/notebooks/03_entrenamiento_modelos_clasicos_baseline.ipynb
4. ml/notebooks/04_evaluacion_resultados_modelos_clasicos.ipynb
```

`mitbih_train.csv` debe estar disponible en `ml/data/raw/` para el nuevo flujo. El test solo es necesario para reproducir los notebooks históricos que lo utilizaron; los notebooks `05` y `06` no lo abren. El notebook histórico de evaluación depende de los resultados generados por el notebook de entrenamiento, por lo que debe ejecutarse después de `03_entrenamiento_modelos_clasicos_baseline.ipynb`.

## Nota sobre los datos, credenciales y resultados generados

Los archivos CSV originales del dataset no se incluyen en el repositorio debido a su tamaño. Para reproducir los experimentos, será necesario descargar el dataset desde Kaggle y colocar los archivos correspondientes en `ml/data/raw/`.

Los archivos procesados generados en `ml/data/processed/` tampoco se suben al repositorio, ya que pueden regenerarse ejecutando los notebooks del proyecto. Esta política no se aplica al manifiesto canónico ni a la partición oficial de `ml/data/splits/`, que son pequeños, verificables y necesarios para reproducir exactamente los experimentos.

Los modelos entrenados y los resultados generados en `ml/models/` y `ml/reports/` tampoco se suben al repositorio, ya que son artefactos derivados de la ejecución experimental.

El archivo `firmware/ecg-device/include/secrets.h` no se sube al repositorio porque contiene credenciales reales de WiFi y MQTT. Para documentar los campos necesarios se utiliza `secrets.example.h`.

Las capturas reales obtenidas con el dispositivo ECG tampoco se suben al repositorio. Aunque se utilicen identificadores pseudónimos, se consideran datos reales de señal y deben tratarse de forma confidencial. En el repositorio solo se documentan resultados resumidos, procedimientos de prueba y limitaciones técnicas.

## Estado actual del proyecto

### Sprint 1

En el Sprint 1 se completaron las siguientes tareas:

* organización inicial del repositorio;
* descarga y organización del dataset ECG;
* exploración inicial del dataset;
* preparación de datos para modelos de aprendizaje automático tradicional;
* entrenamiento de modelos baseline;
* evaluación comparativa e interpretación de resultados iniciales.

### Sprint 2

En el Sprint 2 se completaron las siguientes tareas:

* creación del proyecto de firmware para el dispositivo ECG;
* lectura analógica desde `A0`;
* conexión WiFi del ESP8266/Wemos D1;
* visualización de estado en pantalla OLED;
* publicación de muestras mediante MQTT;
* evolución de la comunicación a MQTT sobre TLS;
* autenticación MQTT y control básico mediante ACL;
* inclusión de identificadores pseudónimos `session_id` y `subject_id`;
* documentación de la arquitectura de comunicación;
* documentación de seguridad;
* prueba funcional integrada del dispositivo;
* primera captura técnica real con electrodos colocados.

### Sprint 3

En el Sprint 3 se consolidó la validación técnica de la señal real y la organización de las capturas experimentales:

* visualización limpia de la señal ECG real mediante Arduino Serial Plotter;
* separación entre muestras ECG y logs de estado del firmware;
* reducción de mensajes de depuración periódicos;
* mantenimiento de la adquisición aunque MQTT no esté disponible;
* creación de una estructura específica para capturas reales en `ml/data/real/`;
* generación de ficheros brutos, CSV estructurados y metadatos JSON por sujeto y sesión;
* documentación de las diferencias entre datos reales continuos y el dataset público Kaggle/MIT-BIH;
* documentación de pruebas y del cierre del sprint.

### Sprint 4

En el Sprint 4 se construyó la primera plataforma web funcional del TFG:

* implementación de un backend Node.js como puente entre MQTT/TLS y WebSocket;
* implementación de un frontend React/Vite para visualizar la señal ECG;
* visualización en directo con modo `Directo`;
* reproducción de capturas con modo `Replay CSV`;
* guardado, listado y borrado local de capturas desde el dashboard;
* panel de estado con información de conexión, sesión, fuente y frecuencia;
* primera lógica experimental de picos R, intervalo R-R y estimación aproximada de pulso;
* documentación de la arquitectura web y de las pruebas realizadas.

### Sprint 5

En el Sprint 5 se consolidó la reproducibilidad del flujo experimental de Machine Learning y se refinó la plataforma web:

* rediseño y reorganización de componentes del frontend;
* validación del frontend mediante pruebas automatizadas;
* creación del manifiesto canónico del dataset de Kaggle;
* generación de particiones reproducibles para la clasificación de latidos;
* separación del conjunto de desarrollo respecto al test;
* definición de F1 macro como métrica principal para la selección de modelos;
* revisión y documentación del protocolo experimental;
* incorporación de los manifiestos y particiones necesarios, sin dar por completadas las tareas generales #73 y #74;
* preparación de la base metodológica para cerrar la clasificación de latidos en el Sprint 6.

### Sprint 6

El Sprint 6 ha alineado el alcance científico (#83), corregido la transmisión mediante FIFO y lotes con `session_016` como validación física final (#84), completado los modelos clásicos de latidos (#85) y auditado MIT-BIH original para ritmos (#86).

Las validaciones globales, resultados, limitaciones, estado conocido del backlog y resumen para tutoría se recogen en [el cierre del Sprint 06](docs/sprint/cierreSprint06.md).

### Sprint 7

El Sprint 7 está completado y las issues #92–#97 están cerradas. Se han fijado el protocolo inicial de ritmos y la asignación por grupos, caracterizado `session_016` y `session_017`, especificado el contrato común de señal e inferencia, acotado los candidatos y verificado los entornos separados `.venv` y `.venv-ritmos`. El Capítulo 4 de la memoria local quedó completo para el estado documentado al cierre de Sprint 07; su adaptación a las nuevas decisiones se hará posteriormente con evidencia técnica.

El [cierre del Sprint 07](docs/sprint/cierreSprint07.md) recoge el estado histórico: contrato #94 como especificación y desarrollo todavía pendiente. Esa descripción corresponde a aquel corte; las entregas posteriores se registran por separado.

### Sprints 8 y 9

Los [cierres de Sprint 08](docs/sprint/cierreSprint08.md) y [Sprint 09](docs/sprint/cierreSprint09.md) documentan construcción/selección de ventanas, referencias, infraestructura experimental, estudio negativo QRS, FCN inicial y adaptador MIT-BIH. Sus pendientes se interpretan en su fecha, sin reescribir las evidencias ni dar por ejecutado RF-G1G2.

### Sprint 10 y continuación hasta el 29/10

El [cierre técnico de Sprint 10](docs/sprint/cierreSprint10.md) y el [inventario C7](docs/sprint/inventarioSprint10_C7.md) consolidan campañas, costes, pruebas, integración y deudas con alcance parcial. El periodo nominal fue 20–25/10; la integración web y correcciones posteriores del 26–29 se identifican expresamente. La base local incluye merges #152/#141, #153/#142, #154/#143 y #155/Directo-documentación. Esto no certifica cierre administrativo de issues o milestone ni aprobación académica de las cuestiones pendientes. Horas humanas reales: NO_REPORTADAS.
