# Guía de reproducibilidad de Machine Learning

**Continuidad al 04/11/2026.** Comenzar por la [guía operativa de la CNN 1D multiescala · ensemble v3](GUIA_USO_MODELO_PROPIO_V3.md), la [auditoría de resultados y límites del detector](auditoria_detector_v3_2026-11-02.md) y el [plan por entregas tras la tutoría](../sprint/plan_post_tutoria_2026-11-03.md). [E1: preparación automática y recuperación de sesiones](../architecture/precarga_v3_directo_replay.md) está integrado. E2 dispone del [protocolo de selección por anotaciones](demo_n_afib_e2_protocolo.md) y la [guía de tres demostraciones N/AFIB](demo_n_afib_e2_guia.md), verificadas en Chrome y servicio productivo con pesos reales: 18 ventanas de los recorridos completos, más 3 de una primera pasada interrumpida por el auditor, 21 operaciones/63 forwards contabilizados. Se conservan las transiciones NOD y la incidencia técnica. Los casos son de entrenamiento y no constituyen una evaluación independiente. Las entregas posteriores siguen pendientes.

**Corte histórico del 29/10/2026:** [estado de IA y consulta para la tutoría](estado_ia_ritmos_2026-10-29.md) y [estado de la plataforma ECG](../architecture/estado_plataforma_ecg_2026-10-29.md). El [índice de actualización documental](actualizacion_documental_2026-10-29.md) identifica los informes históricos que se conservan íntegros por sus hashes. Esta actualización de lectura no ejecuta experimentos ni modifica el protocolo, los artefactos o las autorizaciones.

**Consolidación posterior para #145:** [cierre técnico de Sprint 10](../sprint/cierreSprint10.md) e [inventario de evidencia para C7](../sprint/inventarioSprint10_C7.md). Registran la integración de PR #155 en `develop` local y el alcance parcial del cierre, con aceptación final del autor pendiente.

## Alcance

La primera línea experimental de Machine Learning, completada y congelada en #85, estudia la **clasificación multiclase de latidos ECG ya segmentados** en las clases `N`, `S`, `V`, `F` y `Q` mediante el `ECG Heartbeat Categorization Dataset` disponible en Kaggle y derivado de la MIT-BIH Arrhythmia Database.

Los CSV públicos contienen latidos previamente segmentados y preprocesados, representados mediante 187 valores de señal y una etiqueta de clase. Por tanto, no corresponden a registros ECG continuos ni a capturas directas obtenidas con el dispositivo desarrollado en el TFG.

Esta línea experimental debe distinguirse de la **detección y clasificación de ritmos cardíacos**, cuyo dataset principal es MIT-BIH Arrhythmia Database original distribuida por PhysioNet. Esta segunda línea dispone del protocolo independiente #92, partición por grupos, dataset de desarrollo #103 y comparaciones de modelos ya ejecutadas. Sus resultados y fallos se consolidan en [el estado científico del 29/10](estado_ia_ritmos_2026-10-29.md); la integración técnica no resuelve la suficiencia académica pendiente ni el freeze científico global.

Los resultados son experimentales. No constituyen una validación clínica, no permiten diagnosticar y no deben extrapolarse directamente a ritmos continuos ni a las capturas reales del dispositivo, obtenidas mediante una configuración de tres electrodos y un único canal analógico cuya derivación no está clínicamente confirmada.

**Actualización tras la tutoría del 6 de octubre de 2026:** las [decisiones técnicas vigentes](../architecture/decisiones_post_tutoria_2026-10-06.md) y la [propuesta revisada de Sprint 08](../sprint/planSprint08_post_tutoria.md) preparan AFIB prioritaria, una auditoría acotada de clases adicionales, ECG sintético como recurso controlado de desarrollo, presencia experimental de las capturas propias en IA y localización temporal. Replay tendrá dos fuentes principales: MIT-BIH real anotado y capturas reales; reproducir sintéticos será opcional. Se conservan los informes fechados y los artefactos científicos anteriores.

## Flujos experimentales

El repositorio conserva dos etapas correspondientes a la clasificación de latidos ECG, con responsabilidades distintas:

| Etapa | Notebooks | Finalidad |
|---|---|---|
| Histórica, Sprint 01 | `01`–`04` | Exploración, preparación, entrenamiento y evaluación inicial de modelos clásicos. Se conserva como evidencia del trabajo realizado. |
| Reproducible | `05`–`06` | Caracterización del conjunto de desarrollo y creación de una partición fija de entrenamiento/validación utilizada para cerrar de forma reproducible la clasificación de latidos durante el Sprint 06. |

Los notebooks históricos no se reescriben. En ellos se consultó y utilizó el conjunto de test para comparar modelos, por lo que sus resultados constituyen una referencia histórica y no el resultado definitivo del nuevo protocolo experimental.

La aplicación del protocolo en **Issue #85** se documenta en [el informe de modelos clásicos](issue_85_modelos_clasicos_ecg.md) y en dos notebooks separados:

- `07_seleccion_modelos_clasicos_ecg_v2.ipynb`: baselines, CV interna, balanceo, padding, estabilidad y decisión congelada; no abre el test.
- `08_evaluacion_final_modelo_clasico_ecg_v2.ipynb`: reconstruye la decisión congelada, ajusta con train + validation y realiza la evaluación final sin volver a seleccionar.

Ambos muestran tablas, figuras y conclusiones. La configuración pequeña se conserva en `ml/configs/classic_heartbeat_final_v2.json`; el modelo y los resultados derivados permanecen locales en `ml/models/classic_heartbeat_v2/` y `ml/reports/classic_heartbeat_v2/`. El informe indica el estado real de ejecución y los comandos de reproducción. Una decisión congelada no se sobrescribe al reejecutar; se muestran sus resultados verificados.

El flujo reproducible se ejecuta en este orden:

1. `ml/notebooks/05_exploracion_dataset_ecg_v2.ipynb`
2. `ml/notebooks/06_preparacion_particionado_ecg_v2.ipynb`
3. `ml/notebooks/07_seleccion_modelos_clasicos_ecg_v2.ipynb`
4. `ml/notebooks/08_evaluacion_final_modelo_clasico_ecg_v2.ipynb`

El notebook `05` caracteriza exclusivamente el conjunto de desarrollo y verifica su identidad mediante el manifiesto canónico.

El notebook `06` reutiliza la misma copia, detecta grupos de señales exactamente iguales y genera una única división reproducible de entrenamiento y validación. Ninguno de estos dos notebooks entrena modelos.

La línea de ritmos no reutiliza este particionado. Dispone del [protocolo #92](issue_92_protocolo_ritmos_ecg.md), una asignación persistida por grupos sobre MIT-BIH original y el [dataset de desarrollo #103](issue_103_dataset_desarrollo_ritmos.md): 4.165 ventanas de train y 1.154 de validation, de 10 s. El test de ritmos sigue reservado.

## Organización

```text
ml/
├── README.md
├── configs/                         # Configuraciones declarativas de experimentos
├── data/
│   ├── manifests/                   # Identidad, procedencia y esquema de datasets
│   │   ├── mitbih_kaggle.json
│   │   └── mitbih_original.json
│   ├── raw/                         # Datos originales e inmutables; solo locales
│   ├── processed/                   # Matrices o datasets derivados; solo locales
│   ├── splits/                      # Índices y metadatos de particiones reproducibles
│   │   └── mitbih_kaggle/
│   └── real/                        # Capturas experimentales del dispositivo
├── notebooks/
├── models/                          # Modelos entrenados; generados localmente
├── reports/                         # Métricas, tablas y figuras; generadas localmente
├── src/
└── tests/
```

Responsabilidades:

- `raw/`: copias originales de datasets que no se modifican, mueven ni sobrescriben.
- `manifests/`: identidad canónica, procedencia, esquema, tamaño y SHA-256 de los datasets.
- `processed/`: datos transformados o matrices derivadas; no contiene la definición oficial del split.
- `splits/`: pertenencia reproducible a entrenamiento, validación y exclusión mediante índices.
- `real/`: capturas experimentales obtenidas con el dispositivo físico, mantenidas separadas de los datasets públicos.
- `configs/`: configuraciones declarativas utilizadas para definir experimentos reproducibles.

El manifiesto y los artefactos de `splits/` son pequeños, auditables y versionables. Los CSV originales, los derivados históricos de `processed/`, las capturas reales, los modelos y los informes se mantienen localmente y están excluidos de Git.

## Dataset de clasificación de latidos y política de test

La fuente canónica de identidad de esta primera línea experimental es:

```text
ml/data/manifests/mitbih_kaggle.json
```

El manifiesto identifica los archivos:

- `mitbih_train.csv`: conjunto de **desarrollo**, del que se derivan entrenamiento y validación;
- `mitbih_test.csv`: conjunto reservado en el nuevo protocolo para la evaluación final de configuraciones ya seleccionadas.

Los notebooks `05` y `06` resuelven y verifican únicamente la entrada de desarrollo.

La presencia de la identidad del test en el manifiesto no autoriza a abrirlo, calcular estadísticas sobre él ni utilizarlo para tomar decisiones experimentales.

El conjunto de test fue inspeccionado y utilizado durante el Sprint 01, por lo que no puede considerarse completamente ciego a escala global del proyecto. A partir del nuevo protocolo queda fuera del proceso de desarrollo y no puede intervenir en:

- selección de modelos;
- selección de hiperparámetros;
- selección de transformaciones;
- selección de técnicas de balanceo;
- decisiones de representación;
- comparación durante el desarrollo.

Su utilización queda reservada para la evaluación final de las configuraciones seleccionadas.

## Partición oficial de desarrollo

El notebook `06` persiste la definición reproducible del conjunto de desarrollo en:

```text
ml/data/splits/mitbih_kaggle/
├── ecg_v2_split_indices.npz
└── ecg_v2_split_metadata.json
```

El archivo NPZ contiene exclusivamente:

- `train_indices`;
- `validation_indices`;
- `excluded_indices`.

Los metadatos enlazan la copia canónica del dataset, el manifiesto, el archivo NPZ y las huellas independientes de cada vector de índices.

Los experimentos posteriores de clasificación de latidos desarrollados bajo este protocolo deben cargar estos índices y no crear nuevas divisiones arbitrarias.

La agrupación utilizada evita que señales exactamente iguales aparezcan simultáneamente en entrenamiento y validación. Sin embargo, el dataset no proporciona identificadores de paciente o registro, por lo que no puede garantizarse una separación interpaciente real.

La prueba independiente se ejecuta sin necesitar los CSV:

```bash
.venv/bin/python -m unittest discover -s ml/tests -p "test_*.py"
```

Si `mitbih_train.csv` está disponible localmente, la prueba también puede verificar su tamaño y SHA-256.

El conjunto de test reservado no se abre durante estas comprobaciones.

## Entorno reproducible

El entorno histórico/base `.venv` y el de ritmos `.venv-ritmos` están separados y utilizan Python 3.12.3. Las dependencias base se fijan en `requirements.txt`. Los snapshots `ml/requirements-pre-issue95.lock.txt` y `ml/requirements-ritmos.lock.txt` conservan, respectivamente, las versiones observadas en cada entorno. PyTorch pertenece al de ritmos. Los snapshots no se instalan conjuntamente y no son locks multiplataforma con hashes de wheels.

Para una instalación nueva del entorno base, desde la raíz del repositorio:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install --no-cache-dir -r requirements.txt -r ml/requirements-pre-issue95.lock.txt
.venv/bin/python -m pip check
```

La reproducción independiente de `.venv-ritmos`, el índice CUDA y las comprobaciones reales se describen en [#95](issue_95_candidatos_entorno_ritmos.md). Es un perfil Linux x86_64/Python 3.12.3. La operación GPU verificada no garantiza que todas las arquitecturas quepan en memoria. Colab sigue como contingencia. Los comandos siguientes de latidos utilizan explícitamente `.venv/bin/python`.

La ejecución limpia de los notebooks reproducibles se realiza mediante:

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

No debe utilizarse `--allow-errors`.

## Reutilización durante el Sprint 06

Los modelos clásicos evaluados dentro de la línea de clasificación de latidos deben:

- utilizar la misma copia canónica de `mitbih_train.csv`;
- reutilizar los índices oficiales de entrenamiento y validación;
- mantener validación separada de entrenamiento;
- omitir las muestras marcadas como excluidas;
- ajustar cualquier transformación aprendida únicamente con entrenamiento;
- aplicar cualquier técnica de balanceo únicamente sobre entrenamiento;
- utilizar macro-F1 como métrica principal de selección;
- complementar la evaluación con balanced accuracy, métricas por clase y matrices de confusión;
- reservar `mitbih_test.csv` hasta la evaluación final;
- registrar configuraciones, semillas y resultados necesarios para permitir la reproducción de los experimentos.

La representación principal utilizada por los modelos clásicos es:

```text
(muestras, 187)
```

El padding presente en los latidos segmentados y la longitud efectiva de las señales pueden contener información correlacionada con la clase. Por este motivo, los experimentos del Sprint 06 deben incluir controles específicos destinados a estudiar si los modelos están aprovechando este patrón como atajo predictivo.

Este protocolo pertenece exclusivamente a la línea experimental de **clasificación de latidos ECG**.

## Línea de clasificación de ritmos cardíacos

La [auditoría #86](issue_86_auditoria_mitbih_original.md) registra la procedencia e integridad de MIT-BIH original. El [protocolo #92](issue_92_protocolo_ritmos_ecg.md), aceptado en el [cierre del Sprint 07](../sprint/cierreSprint07.md), fija para su versión inicial N frente a AFIB sobre MLII seleccionado por nombre, amplitud física en mV y frecuencia de origen de 360 Hz. La cohorte tiene 44 registros y 43 grupos.

El binario sigue siendo el punto de partida. Tras la tutoría, se estudiará como máximo la incorporación de 1–2 ritmos adicionales, con AFIB como clase alterada prioritaria. La decisión exige contar registros, sujetos/grupos, duración, episodios y ventanas utilizables exclusivamente en train/validation. No se decide mediante test ni tablas globales históricas que lo incluyen, no se convierten ritmos ajenos/desconocidos en normal y no se afirma viabilidad antes de medir soporte de desarrollo. Si hay ampliación, se documentará una revisión explícita del protocolo sin sobrescribir su evidencia v1 ni mover sujetos de test.

La [asignación persistida](../../ml/data/splits/mitbih_original/rhythm_protocol_v1.json), con semilla 42, fija 27/8/8 grupos y 28/8/8 registros para train/validation/test. 201/202 permanecen juntos en un grupo, con registros y relojes separados. No debe regenerarse la asignación ni reutilizarse la de Kaggle.

#86 exploró el corpus completo antes de fijar las particiones. El test no fue completamente desconocido desde el inicio, pero desde la asignación permanece reservado y no se utiliza para elegir ventanas, preparación, características, arquitecturas, hiperparámetros o modelos.

La construcción de train/validation y la comparación predeclarada de duraciones se completaron en [#103](issue_103_dataset_desarrollo_ritmos.md). Se seleccionaron **10 s**, ventanas completas de 3.600 muestras, pureza del 100 %, rejilla desde la muestra 0 y stride L. Las ventanas de 5 s pertenecen a la comparación histórica; no son una elección pendiente actual. No se regenera la partición ni se añaden solapamientos al actualizar la documentación.

El [contrato #94](../architecture/issue_94_contrato_senal_procesamiento_inferencia.md) define unidades, tiempos, continuidad y ventanas independientes del canvas, separando anotaciones y entradas del predictor. Su recorrido operativo se materializó en el adaptador [#125](issue_125_replay_mitbih_anotaciones.md), el consumidor [#141](../architecture/issue_141_consumidor_analitico.md) y la integración [#142](../architecture/issue_142_inferencia_replay_dos_fuentes.md). No equipara MLII/mV con A0/ADC.

Los candidatos de [#95](issue_95_candidatos_entorno_ritmos.md) dieron lugar a referencias Dummy/RF-G2, SVM y LightGBM [#127](issue_127_svm_rbf_lightgbm_g2.md), FCN [#123](issue_123_fcn_inicial_ritmos.md), BiLSTM/TCN [#136](issue_136_bilstm_tcn_ritmos.md), TST [#137](issue_137_tst_zerveas_ritmos.md) y adaptación ResNet-Andreotti [#138](issue_138_andreotti_resnet_ritmos.md). Se conservan los estados diferentes: BiLSTM FAILED con métricas y recarga preservadas; Andreotti INTERRUPTED con resultados parciales; TST COMPLETED. Las comparaciones, tres seeds FCN y cinco controles por sujetos ya realizados no acreditan generalización fiable de AFIB. G1/RR sigue suspendido tras el gate de calidad FAIL de [#121](issue_121_xqrs_viabilidad_rr.md); #122 permanece NOT_PERFORMED/BLOCKED.

La selección documental y adaptación de métodos publicados se desarrolló en [#105](issue_105_metodos_publicados_comparacion_propia.md) y las entregas posteriores. El compromiso de tutoría exige comparación con una aportación propia bajo condiciones comunes, sin exigir superioridad. La pregunta específica sobre el valor incremental de RR/G1 frente a G2 no se ejecutó. **D02 sigue PENDING_ACADEMIC_SCOPE_RESOLUTION**: debe consultarse si la comparación G2 y el estudio negativo QRS bastan para esta versión. El diferimiento de #122 y la equivalencia técnica de #142 no responden esa cuestión académica.

[#106](issue_106_generacion_ecg_sintetica.md) seleccionó una adaptación matemática reducida de McSharry con RR constante para TECHNICAL_TESTS. La tarea #144 de implementar y validar ese recurso no se declara completada por la existencia de fixtures o ejemplos artificiales de la web. No está autorizado usarlo automáticamente para entrenamiento/augmentación ni presentarlo como AFIB clínica o sustituto de MIT-BIH.

La política temporal identificada y la visualización de intervalos existen; la integración #142 acreditó cuatro parejas offline/web idénticas con ocho operaciones totales consumidas. Las cuatro predicciones fueron N, incluida la AFIB anotada de 203 entre 10 y 20 s. Este resultado verifica software y conserva un error predictivo; no es una evaluación final. La localización automática de episodios (inicio/final/duración) permanece **DESIGNED / NOT_IMPLEMENTED / NOT_PERFORMED** en [#143](../architecture/issue_143_filtro_visual_fc_perfiles.md). Historial de ventanas y anotaciones de referencia no equivalen a episodios predichos validados.

Se mantienen **#139 FREEZE_BLOCKED**, **NO_REFIT_THIS_VERSION**, el test reservado y las limitaciones del checkpoint FCN seed 42, época 14. La aceptación D01 se limitó a objetos exactos para integración #142; no fue una aprobación científica global. C142 no se reinicia ni reutiliza como presupuesto para otras inferencias.

Los índices almacenados en `ml/data/splits/mitbih_kaggle/` no deben utilizarse para esta segunda línea experimental.

### Campaña propia autorizada el 30/10/2026

La campaña independiente `own-nafib-20261030-v1` estudia una composición propia
multiescala y la ablación del alcance temporal C1/C2, con tres semillas y cinco
controles posteriores por sujeto. Conserva la población train/validation y no
abre test ni reutiliza Andreotti o el presupuesto C142. Su autorización no cambia
el freeze de los modelos históricos ni resuelve D02.

- [Protocolo prospectivo y preparación de ambas fuentes](modelo_propio_protocolo_2026-10-30.md).
- [Auditoría de artículos, implementaciones y licencias](modelo_propio_fuentes_2026-10-30.md).
- [Resultados, integración y límites de la entrega](modelo_propio_resultados_2026-10-30.md).

La preparación ADC de este modelo es una hipótesis de transferencia distinta de
la receta histórica de FCN. La normalización no acredita una derivación clínica
ni eficacia sobre el dispositivo sin referencias temporales independientes.

## Capturas reales del dispositivo

Las capturas obtenidas mediante el dispositivo desarrollado en el TFG constituyen una fuente de señal experimental, independiente de los datasets públicos utilizados para entrenamiento supervisado.

El dispositivo utiliza una configuración física de tres electrodos conectados a un módulo de adquisición ECG cuya salida se captura mediante un único canal analógico en `A0`.

La presencia de tres electrodos no implica la adquisición simultánea de tres derivaciones ECG. La derivación concreta correspondiente a las señales capturadas no está clínicamente confirmada y se mantiene identificada como `unknown`.

Estas capturas no disponen actualmente de anotaciones clínicas de referencia, por lo que no pueden utilizarse para calcular de forma válida métricas supervisadas como accuracy o F1 frente a un diagnóstico real.

Su papel técnico actual dentro del TFG incluye:

- validar técnicamente la adquisición de señal;
- comprobar la transmisión y almacenamiento;
- verificar la integración extremo a extremo;
- aplicar posteriormente modelos seleccionados sobre señal propia;
- analizar latencia, estabilidad y comportamiento de la plataforma;
- visualizar los resultados obtenidos en la interfaz web.

Tras la tutoría, las capturas deben tener presencia explícita en IA mediante inferencia, comparación de dominio, evaluación técnica o adaptación científicamente justificada. Siguen en cuentas ADC y no tienen conversión clínicamente validada a mV ni cadencia efectiva equivalente a 360 Hz. La falta de ground truth impide inventar etiquetas supervisadas; tampoco se concatenan directamente con MIT-BIH. El perfil de compatibilidad y el papel exacto deben verificarse antes de usar un modelo sobre ellas.

El filtro de visualización ON/OFF y los perfiles visuales de FC se implementaron en [#143](../architecture/issue_143_filtro_visual_fc_perfiles.md): OFF conserva RAW y ON muestra una rama derivada, independiente de la preparación científica del predictor. El [informe de fidelidad del directo](../architecture/ecg_directo_fidelidad_visual.md) conserva las mediciones y la limitación del detector: eventos provisionales e intervalos trazables no certifican ondas R ni una FC clínicamente exacta. Las zonas de ejercicio requieren una FC máxima de referencia explícita; su color no valida la estimación. El significado pendiente de `FN` no se inventa.

No constituyen un conjunto de validación clínica.

## Limitaciones de la clasificación de latidos

- No existen identificadores de paciente ni de registro en los CSV de Kaggle.
- No puede garantizarse independencia por sujeto entre entrenamiento y validación.
- La derivación, frecuencia de muestreo y unidades físicas no son inequívocas en los CSV.
- Los latidos ya se encuentran segmentados y preprocesados.
- El padding y la longitud útil pueden actuar como atajos predictivos.
- La agrupación actual solo detecta igualdad exacta entre los 187 valores de señal.
- Evitar duplicados exactos reduce una fuente concreta de fuga de información, pero no permite detectar segmentos diferentes procedentes de una misma persona.
- El fuerte desbalanceo entre clases exige utilizar métricas macro y métricas por clase.
- El conjunto de test fue consultado históricamente durante el Sprint 01.
- La clasificación de latidos individuales no equivale a la clasificación de ritmos cardíacos.
- El dataset público de Kaggle no equivale a las capturas continuas obtenidas con el dispositivo físico.
- Las capturas propias proceden de un único canal analógico y no disponen de etiquetas clínicas de referencia.

## Documentación relacionada

- [Protocolo experimental](protocolo_experimental.md)
- [Auditoría del Sprint 01](auditoria_sprint_01.md)
- [Diferencias entre datos públicos y capturas reales](../data/diferencias_datos_ecg_reales_kaggle_mitbih.md)
- [Protocolo vigente de ritmos #92](issue_92_protocolo_ritmos_ecg.md)
- [Caracterización de capturas #93](../architecture/issue_93_caracterizacion_ruido_discontinuidades.md)
- [Contrato común #94](../architecture/issue_94_contrato_senal_procesamiento_inferencia.md)
- [Candidatos y entornos #95](issue_95_candidatos_entorno_ritmos.md)
- [Cierre del Sprint 07](../sprint/cierreSprint07.md)
