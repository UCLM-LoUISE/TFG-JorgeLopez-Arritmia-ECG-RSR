# Modelo propio N/AFIB: auditoría de fuentes y población de desarrollo

Fecha: **30/10/2026**. Alcance: lectura de fuentes primarias, código externo fijado y metadatos locales; sin ejecutar esos paquetes, descargar datasets, cargar pesos ni consumir fits o forwards. El encargo del autor autoriza una campaña nueva; este documento no cambia las decisiones históricas ni sus presupuestos.

## 1. Decisiones sobre las fuentes aportadas

| Fuente y versión comprobada | Evidencia útil | Decisión para esta campaña |
|---|---|---|
| [MIT-BIH Arrhythmia Database 1.0.0](https://physionet.org/content/mitdb/1.0.0/) | Base original: 48 registros de 47 sujetos, dos canales, 360 Hz; licencia ODC Attribution 1.0 declarada en PhysioNet. | Reutilizar únicamente la población de desarrollo ya fijada, MLII por nombre y anotaciones de ritmo. Citar recurso y publicación de Moody y Mark. No ampliar la población ni abrir test. |
| [DeepECG-Kit en PyPI](https://pypi.org/project/deepecgkit/) y commit [`89c1b683a19fc67f6b509e983d0d0df54db5072a`](https://github.com/stevenah/deepecg-kit/tree/89c1b683a19fc67f6b509e983d0d0df54db5072a), `pyproject.toml` versión 0.3.0 | Referencia de metadatos de preparación y entrenamiento. La [licencia del commit](https://github.com/stevenah/deepecg-kit/blob/89c1b683a19fc67f6b509e983d0d0df54db5072a/LICENSE) es Apache-2.0. | No instalar ni ejecutar CLI/barridos. No incorporar código o pesos. La utilidad es metodológica, con las incompatibilidades verificadas debajo. |
| [ywan3223/ECG-Heartbeat-Classification](https://github.com/ywan3223/ECG-Heartbeat-Classification/tree/b074322be41d704cc709bc35607655f8a308742f), commit `b074322be41d704cc709bc35607655f8a308742f` | Notebook de latidos N/S/V/F/Q y PTB normal/anormal; no es clasificación continua N/AFIB. | No trasladar modelo, métricas, código ni datasets. El árbol fijado no contiene licencia global; una mención Apache en el bloque `LRFinder` no acredita licencia del notebook completo. |
| Merdjanovska y Rashkovska, [Scientific Reports 13, 11682 (2023)](https://pmc.ncbi.nlm.nih.gov/articles/PMC10356811/), DOI 10.1038/s41598-023-38532-9 | Distingue forma del latido y ritmo; analiza segmentación y evaluación por sujetos. Artículo CC BY 4.0. | Citar la metodología. No copiar figuras ni implementar una arquitectura ajena con nombre propio. La ventana fija no depende de localizar R y evita usar las fronteras de anotación como entrada. |
| [ECGDL](https://github.com/elenamer/ecg_classification_DL/tree/099fdd07e8ebf0220d5e2ade8942122fe39ca68d), commit `099fdd07e8ebf0220d5e2ade8942122fe39ca68d` | Se revisaron README, envoltorio binario y partición MIT-BIH. | No reutilizar código: sin licencia global explícita en el árbol/README inspeccionados y con incompatibilidades concretas abajo. La licencia del artículo no se extiende automáticamente al repositorio. |
| Colmenárez, Álvarez, Rivas, Moleiro y Rodríguez (2017), *Reconocimiento de Patrones Arrítmicos en Registros de Electrocardiografía Dinámica (Holter 24 Horas)*, ReVeCom 4(1), 34–46; [enlace editorial](https://svc.net.ve/ReVeCom/Vol04-No01/ReVeCom-vol04-no01-p034-046.pdf) | Antecedente de reglas temporales R-R/P y de evaluación muy desequilibrada. PDF local leído mediante `pdftotext -layout`; enlace editorial no accesible mediante el navegador de herramientas. | Citar y analizar, sin copiar código, figuras o tablas completas. No se ha acreditado licencia de reutilización del PDF. No convertir reglas de ausencia de P en verdad terreno ni requisito de esta red. |

La propuesta implementará operaciones estándar mediante las dependencias del proyecto. No se incorpora código de los tres repositorios externos revisados. La aportación propia debe atribuirse a la hipótesis, combinación concreta, adaptadores y ablación reproducible; convoluciones, dilataciones, conexiones residuales y normalización son técnicas previas.

## 2. Hallazgos concretos del código externo

### DeepECG-Kit

- [`deepecgkit/utils/weights.py:11–15`](https://github.com/stevenah/deepecg-kit/blob/89c1b683a19fc67f6b509e983d0d0df54db5072a/deepecgkit/utils/weights.py#L11-L15): `WEIGHTS_REGISTRY` está vacío. No hay pesos publicados acreditados por ese registro.
- [`datasets/preprocessing.py:240–283`](https://github.com/stevenah/deepecg-kit/blob/89c1b683a19fc67f6b509e983d0d0df54db5072a/deepecgkit/datasets/preprocessing.py#L240-L283): códigos no reconocidos pasan a 0; binario reduce todo lo distinto de AFIB a no-AF; segmenta por mayoría. Esto contradice nuestras ventanas puras N/AFIB con desconocido/otros excluidos explícitamente.
- [`datasets/preprocessing.py:51–65`](https://github.com/stevenah/deepecg-kit/blob/89c1b683a19fc67f6b509e983d0d0df54db5072a/deepecgkit/datasets/preprocessing.py#L51-L65) y [`datasets/io.py:234–265`](https://github.com/stevenah/deepecg-kit/blob/89c1b683a19fc67f6b509e983d0d0df54db5072a/deepecgkit/datasets/io.py#L234-L265): remuestreo FFT desde frecuencia declarada, segmentación y normalización; no acredita los ticks irregulares ni los huecos del ADC.
- [`cli/commands/train.py:340–355`](https://github.com/stevenah/deepecg-kit/blob/89c1b683a19fc67f6b509e983d0d0df54db5072a/deepecgkit/cli/commands/train.py#L340-L355): después del ajuste ejecuta validación para calibración y test si existe. Su CLI no cumple el cierre del test de esta campaña. PyPI también documenta selección por pérdida de validación, distinta del primer máximo estricto de macro-F1 exigido aquí.

### Notebook de latidos

[`ECG_refact.ipynb`](https://github.com/ywan3223/ECG-Heartbeat-Classification/blob/b074322be41d704cc709bc35607655f8a308742f/ECG_refact.ipynb) lee `mitbih_train.csv`, `mitbih_test.csv` y PTB; realiza `train_test_split` sobre filas sin agrupación explícita por paciente. La matriz MIT-BIH utiliza N/S/V/F/Q. No se ha acreditado separación entre sujetos para ese recorrido. Su accuracy no demuestra macro-F1 N/AFIB sobre ventanas de diez segundos ni transferencia a ECG-SENSOR.

### ECGDL: artículo y código no son el mismo objeto

En [`models/model.py:14–15`](https://github.com/elenamer/ecg_classification_DL/blob/099fdd07e8ebf0220d5e2ade8942122fe39ca68d/models/model.py#L14-L15), `n_classes=2` selecciona softmax pero crea una única neurona: esa combinación da salida constante. Es un hallazgo estático; no se ejecutó TensorFlow ni se atribuye a todos los experimentos del artículo. La nueva red usa dos logits `[N, AFIB]` y pérdida compatible.

En [`datasets/mitbihardataset.py:28–31`](https://github.com/elenamer/ecg_classification_DL/blob/099fdd07e8ebf0220d5e2ade8942122fe39ca68d/datasets/mitbihardataset.py#L28-L31), 201 aparece en train y 202 en test. Esa partición no respeta nuestro grupo común `mitdb_subject_201_202`. No se importa. La evidencia metodológica del artículo no sustituye la comprobación de un código concreto.

## 3. Qué demuestra y qué no demuestra el PDF

Archivo local aportado, SHA-256:
`c58da74c609139ceec8275878ddb627fbfd4d20dfeaf850fcb10c37355e30ee4`.

La tabla II (página 10 del PDF, página editorial 43) informa VP=9, VN=54.924, FN=3 y FP=58. El recálculo aritmético de esos cuatro conteos da sensibilidad 75 %, exactitud 99,8891 %, **VPP 13,4328 %** y F1 positivo 0,227848. Esta última cifra es un cálculo de la auditoría, no una métrica publicada ni comparable directamente con nuestro macro-F1 de ventanas.

El texto combina definición de métricas por pacientes con detección sobre ventanas móviles y sucesos; la unidad y la dependencia temporal requieren aclaración antes de comparar. Una exactitud dominada por negativos no demuestra buena precisión positiva. Tampoco se identifica ausencia fisiológica de P por el mero fallo de un detector. El artículo orienta preguntas temporales; no ofrece un modelo entrenado instalable ni justifica cambiar etiquetas del nuevo experimento.

## 4. Referencias para implementar y evaluar

- [Bai, Kolter y Koltun, arXiv:1803.01271v2 (2018)](https://arxiv.org/abs/1803.01271v2): antecedente de convoluciones temporales dilatadas y memoria de secuencia. Se cita la idea general; no se copia código ni se atribuye eficacia ECG a sus resultados en otras tareas.
- [scikit-learn, `f1_score`](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.f1_score.html): `average='macro'` promedia F1 sin ponderar por soporte. Para esta campaña, clases explícitas `[0,1]` y `zero_division=0`; no sustituir por accuracy ni F1 binario por defecto. La versión del entorno ejecutado se registra por separado de la documentación web.
- [SciPy, `resample_poly`](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.resample_poly.html): usa filtro FIR y declara supuestos de extensión de bordes. No resuelve por sí mismo tiempos irregulares, pérdidas de índices o soporte causal. No aplicar remuestreo por longitud a una captura ADC ni introducir contexto futuro oculto.
- [ESP8266 Arduino Core, entrada analógica](https://arduino-esp8266.readthedocs.io/en/latest/reference.html#analog-input): un canal ADC y posible caché de `analogRead` de al menos 5 ms con WiFi. La frecuencia objetivo no certifica conversiones físicas independientes. Esta campaña no modifica firmware ni realiza adquisiciones humanas.

## 5. Población local contrastada sin cargar amplitudes

Se contaron directamente las filas de `main_index.jsonl` con `duration_s=10` y `eligible=true`, bajo `ml/data/processed/rhythm_v1/development_build_v1/`. Se comprobaron canal MLII, unidad mV, 360 Hz, etiqueta pura, duración 3.600 muestras, inicio múltiplo de 3.600 y correspondencia `(N→0`, `(AFIB→1`.

| Partición | Registros | Grupos | N | AFIB | Total |
|---|---:|---:|---:|---:|---:|
| Train | 28 | 27 | 3.883 | 282 | 4.165 |
| Validation | 8 | 8 | 1.019 | 135 | 1.154 |

AFIB train: `201_202=111`, `210=169`, `222=2`; validation: `203=126`, `217=9`. 201 y 202 tienen el mismo grupo y train, manteniendo registros/relojes independientes. Las intersecciones de grupos entre particiones están vacías. Los identificadores de diez segundos de `common_validation.jsonl` coinciden exactamente con los 1.154 elegibles de validation. No se ha regenerado el split.

| Objeto de metadatos | SHA-256 comprobado |
|---|---|
| `development_build_v1/build_manifest.json` | `22e5a08a7bcd01e95cb4ccd105bc4e886f749cab5c80f28a1a841f31e4841607` |
| `development_build_v1/main_index.jsonl` | `9b3163298bca54c3d5c2479ea002604cdc99ebb64e045d1e2203083815a1c3d5` |
| `development_build_v1/windows.jsonl` | `677f301569ad9ef3ba849153e5096ea5ff888e532dc4f63eb74f4bcb33c13e3f` |
| `development_build_v1/common_validation.jsonl` | `8f59e82d40d94d75bcbfc4f867901debb194ba80002412b926d7501202c3b88c` |
| `ml/data/splits/mitbih_original/rhythm_protocol_v1.json` | `28459b8816b6fd50f7a2c4d0860001f6488f4273b93f7c99b9f814311807af6c` |
| Ledger histórico `ml/reports/rhythm_v1/sprint09/attempts.json` | `567184660bd6aefe02699ab07ab116a2ddc301a7c3428e93a0978fd697d592ae` |
| Estado canónico C142 `issue142_private/fcn-operations-b075ad85ae18b7676a75b77f973f990f2c083f78537f5dd0f9fc6ff07174d40a/state.json` | `15ebbe7f7cfac42415d9ff2955011ba4f8b486b1682805ad6af945fca9cb2e3f` |

C142 conserva ocho operaciones `COMPLETED`, cuatro parejas y estado de equivalencia `COMPLETED`; su presupuesto está agotado. La nueva campaña debe usar otra identidad y ledger. No se repite ni reutiliza C142 y se conserva el resultado adverso histórico AFIB→N en 203/10–20 s.

**Incidencia de alcance de la auditoría:** una impresión demasiado amplia del manifiesto histórico `rhythm_protocol_v1.json` mostró también soportes agregados de etiquetas de test ya contenidos en ese archivo. No se abrieron señales ni anotaciones del test ni se calcularon métricas nuevas; esos agregados no se utilizan para decisiones, selección o preparación. Las lecturas posteriores se restringieron a identificadores/grupos para exclusión. No se afirma que únicamente se visualizaron identificadores en aquella primera impresión. El loader de campaña debe proyectar los campos autorizados y bloquear las rutas de test antes de cargar señales. No se han consultado artefactos de Andreotti para esta revisión.

## 6. Implicaciones para la ejecución nueva

1. Mantener el denominador de desarrollo, las ventanas y los cinco grupos AFIB; registrar rechazos técnicos sin convertirlos en N ni eliminarlos silenciosamente del marcador principal.
2. Entrenar desde inicialización nueva; comparar C1/C2 con la misma preparación y capacidad, sin usar el detector R-R como entrada. El alcance temporal teórico es una propiedad del diseño, no prueba de que aprenda fisiología.
3. El adaptador ADC debe usar tiempo original y continuidad. Normalizar offset/ganancia y crear 3.600 puntos derivados no confirma MLII, mV ni equivalencia de dominio.
4. El resultado en validation será de desarrollo reiteradamente observado. El rendimiento N/AFIB del dispositivo exige etiquetas temporales independientes; una predicción o una señal técnicamente válida no las proporciona.
5. Las fuentes no garantizan el objetivo 0,80–0,85. La campaña debe conservar semillas incompletas, resultados adversos, costes y los controles de dependencia del sujeto, sin convertir una licencia o un catálogo de redes en evidencia de eficacia.
