# Modelo propio N/AFIB v2: fuentes y auditoría documental

Revisión del 30/10/2026 para `PROMPT_02_CODEX_MEJORA_AFIB_V2_2026-10-30.txt`.
La base conservada es el commit `d4c980451196aa7bc729458867520bd7857bd227`.
Este documento registra lectura bibliográfica, metadatos de desarrollo y revisión
estática; no acredita fits, inferencias, pruebas de integración ni eficacia clínica.
Sus resultados se documentan por separado en el protocolo e informe v2.

## Procedencia de la revisión

Se consultaron las páginas oficiales enumeradas abajo y se volvió a extraer el
PDF local mediante `pdftotext`. Los tres commits externos fijados proceden de la
[auditoría v1 conservada](modelo_propio_fuentes_2026-10-30.md); las páginas actuales
se pudieron consultar, pero los intentos de recuperar sus blobs fijados devolvieron
errores de acceso/caché. Por tanto, esta revisión no afirma haber vuelto a verificar
remotamente esos árboles completos ni que sus ramas actuales coincidan con ellos.
No se instalaron paquetes, ejecutaron notebooks ni copiaron implementaciones.

El grafo de revisión no contenía repositorios ni nodos indexados; se pasó a lecturas
dirigidas de documentación y de los componentes relevantes. No se encontró
`AUDITORIA_MODELO_PROPIO_N_AFIB_2026-10-30.txt` al buscar los archivos del Escritorio.
Su ausencia no sustituye ni impide la revisión del checkout por los otros apartados
de la intervención. La evidencia local de esta auditoría queda en
`private/modelo-propio-v2-20261030/sources-audit.json`, excluida de Git.

## Fuente → idea → adaptación → archivo o evidencia

Los destinos de código indicados son la correspondencia de la intervención, no una
declaración de que sus verificaciones ya hayan terminado. La arquitectura C1 y la
receta científica se conservan; ninguna fuente se utiliza para recuperar o elegir
otro candidato histórico excluido.

| Fuente identificada | Idea aplicable | Adaptación o decisión para v2 | Archivo o evidencia del proyecto |
|---|---|---|---|
| [DeepECG-Kit en PyPI](https://pypi.org/project/deepecgkit/) y [repositorio oficial](https://github.com/stevenah/deepecg-kit). Revisión histórica: paquete 0.3.0, commit `89c1b683a19fc67f6b509e983d0d0df54db5072a`; Apache-2.0. | Asociar artefactos a clases, preparación y configuración. Su CLI documenta descarga de datos, selección por pérdida de validation y métricas de test automáticas. | Conservar manifiestos propios verificables. No instalar ni ejecutar su catálogo/CLI; auditar cualquier incorporación futura antes de usarla. | `own_worker_v2.py` y manifiesto de ejecución v2; [hallazgos estáticos v1](modelo_propio_fuentes_2026-10-30.md#2-hallazgos-concretos-del-código-externo). |
| [ywan3223/ECG-Heartbeat-Classification](https://github.com/ywan3223/ECG-Heartbeat-Classification), commit histórico `b074322be41d704cc709bc35607655f8a308742f`; licencia global no acreditada. | Distinguir clasificación de latidos N/S/V/F/Q de clasificación de ritmo N/AFIB. | No trasladar accuracy, partición por filas, SMOTE, pesos ni código a esta campaña. Solo lectura y referencia crítica. | Contrato de datos v2 y auditoría v1 del notebook; no nuevo módulo importado. |
| Merdjanovska y Rashkovska, [*A framework for comparative study of databases and computational methods for arrhythmia detection from single-lead ECG*](https://pmc.ncbi.nlm.nih.gov/articles/PMC10356811/), Scientific Reports 13, 11682 (2023), DOI `10.1038/s41598-023-38532-9`; CC BY 4.0. | Diferenciar tareas morfológicas/de ritmo y procedimientos de evaluación; importancia de la separación por sujetos. | Mantener grupos, ventanas y población; no convertir métricas de otra segmentación o base en una referencia equivalente ni seleccionar nuevas arquitecturas. | Protocolo v2; métricas operativas en `own_decision_v2.py` y análisis por sujeto en `own_analysis_v2.py`. |
| [ECGDL](https://github.com/elenamer/ecg_classification_DL), commit histórico `099fdd07e8ebf0220d5e2ade8942122fe39ca68d`; licencia global no acreditada. | El repositorio distingue forma de latido y ritmo. La licencia del artículo no acredita por sí sola la del código. | No copiar modelos ni particiones. El hallazgo v1 de 201 en train y 202 en test impide adoptar ese split: aquí siguen siendo un sujeto y dos relojes. | Auditoría v1 de `datasets/mitbihardataset.py`; metadatos de desarrollo recontados abajo. No se abrieron modelos de ese repositorio en esta revisión. |
| Colmenárez, Álvarez, Rivas, Moleiro y Rodríguez, [*Reconocimiento de Patrones Arrítmicos en Registros de Electrocardiografía Dinámica (Holter 24 Horas)*](https://svc.net.ve/ReVeCom/Vol04-No01/ReVeCom-vol04-no01-p034-046.pdf), ReVeCom 4(1), 34–46 (2017); licencia de reutilización no acreditada. | Antecedente de reglas temporales y ejemplo de evaluación desequilibrada. | Citar, sin copiar código, figuras ni tablas completas. No incorporar reglas de R-R/P como etiquetas ni equiparar sus unidades de evaluación a ventanas de 10 s. | Comprobación aritmética y hash del PDF abajo; métricas completas v2. |
| [MIT-BIH Arrhythmia Database 1.0.0](https://www.physionet.org/content/mitdb/1.0.0/), DOI `10.13026/C2F305`; Open Data Commons Attribution 1.0. | 48 registros de 47 sujetos, dos canales y 360 Hz; documentación de la procedencia. | Atribuir a la base y sus autores. Consumir únicamente el desarrollo autorizado; acceso público no equivale a autorización para abrir el test reservado. | `development_build_v1/main_index.jsonl`; contrato y manifiestos locales conservados. |
| [scikit-learn 1.8: ajuste del umbral](https://scikit-learn.org/1.8/modules/classification_threshold.html); documentación oficial con licencia BSD. La versión 1.8.0 figura en el lock local. | Separar aprendizaje de scores y regla de decisión; ajustar el corte no mejora la ordenación y puede sobreajustar a la población usada. | Barrido prospectivo de márgenes, misma regla para evaluación/servicio y mismo corte entre semillas. No usar la búsqueda CV por defecto ni regenerar particiones. | `ml/src/rhythm/own_decision_v2.py`; protocolo y artefacto `decision_policy` v2. |
| [scikit-learn 1.8: StratifiedGroupKFold](https://scikit-learn.org/1.8/modules/generated/sklearn.model_selection.StratifiedGroupKFold.html). | Grupos no solapados; pocos grupos grandes pueden impedir un equilibrio de clases satisfactorio. | Conservar 201/202 agrupados y explicar la escasez de sujetos AFIB. No ejecutar una nueva partición ni declarar independientes 203/217 después de observarlos. | Recuento de grupos abajo; contrato congelado de desarrollo. |
| [scikit-learn 1.8: average_precision_score](https://scikit-learn.org/1.8/modules/generated/sklearn.metrics.average_precision_score.html). | AP pondera precisiones por incrementos de recall; no es el área trapezoidal de la curva PR. | Informar AP con AFIB positiva y el score identificado, diferenciada del macro-F1 operativo y de una probabilidad clínica calibrada. | `own_decision_v2.py` (`precision_recall_summary`) y `own_analysis_v2.py`, curvas y tablas de desarrollo v2. |

### Límites específicos de DeepECG-Kit

La auditoría v1 del commit fijado documentó un registro de pesos vacío en
`deepecgkit/utils/weights.py:11–15`, mapeo de desconocidos a cero y agrupación
no-AFIB en `datasets/preprocessing.py:240–283`, y ejecución de test al final del
entrenamiento en `cli/commands/train.py:340–355`. Se mantiene esa procedencia
histórica; no se presenta como comprobación nueva de sus blobs. No se presuponen
pesos disponibles ni compatibilidad con las etiquetas puras y exclusiones locales.

### PDF: accuracy y sensibilidad no son intercambiables

La copia local conserva SHA-256
`c58da74c609139ceec8275878ddb627fbfd4d20dfeaf850fcb10c37355e30ee4`.
El enlace editorial no fue recuperable mediante la herramienta web. En la tabla II
de la página editorial 43, las cifras agregadas permiten calcular sensibilidad
`9/12 = 75 %`, valor predictivo positivo `9/67 = 13,43 %` y accuracy
`54933/54994 = 99,889 %`. Es una comprobación aritmética sobre el artículo, no un
experimento del proyecto: muestra cómo muchos negativos pueden dominar la
accuracy. Las unidades y población de ese trabajo no se han homologado con la
campaña de ventanas de 10 s y no se comparan directamente sus porcentajes.

## Metadatos de desarrollo y concentración de train

Se volvieron a contar exclusivamente las filas elegibles de 10 s del índice de
desarrollo, sin abrir amplitudes. Se comprobó que todas las filas del archivo
pertenecían a train/validation. Su SHA-256 sigue siendo
`9b3163298bca54c3d5c2479ea002604cdc99ebb64e045d1e2203083815a1c3d5`.

| Población | Registros | Grupos | N | AFIB | Total |
|---|---:|---:|---:|---:|---:|
| Train | 28 | 27 | 3.883 | 282 | 4.165 |
| Validation | 8 | 8 | 1.019 | 135 | 1.154 |

| Grupo AFIB train | Ventanas | Fracción de AFIB train |
|---|---:|---:|
| 201/202, un sujeto | 111 | 39,3617 % |
| 210 | 169 | 59,9291 % |
| 222 | 2 | 0,7092 % |

Validation concentra 126/135 AFIB en 203 y 9/135 en 217. Estas ventanas no son
135 sujetos independientes. El recuento coincide con la
[cobertura histórica de desarrollo](issue_103_cobertura_desarrollo.csv).

La configuración v1 ya pondera clases con `n_train/(2*n_class)` y no aplica
sobremuestreo. Por ello, dentro de AFIB, 201/202 y 210 reúnen el 99,2908 % de la
suma de pesos nominales por época; esto describe contribución nominal a la
pérdida, no magnitud real de gradientes ni causalidad demostrada de los errores.
Si el ajuste del umbral fracasa, es una base para estudiar R1 moderada desde
train. No justifica por sí sola ejecutarla ni asignar a dos ventanas el mismo
peso total que a 169; la fórmula y los límites deben fijarse antes de cualquier fit.
No se calcularon aquí pesos nuevos ni se seleccionaron parámetros por resultados.

## Incidencia histórica de metadatos del test

La [auditoría v1](modelo_propio_fuentes_2026-10-30.md#5-población-local-contrastada-sin-cargar-amplitudes)
registra una impresión inicial demasiado amplia de un manifiesto histórico que
mostró soportes agregados de etiquetas de test. La fecha documental es 30/10/2026;
no consta en esa nota una hora exacta que permita precisarla más.

Ese registro declara que no se abrieron señales/anotaciones del test, no se
calcularon métricas nuevas y los agregados no se usaron para selección o
preparación. Esta revisión acredita la existencia y conservación de esa
declaración, no demuestra retrospectivamente una ausencia absoluta de influencia.
No se volvió a abrir el manifiesto del test para investigar el incidente. Los
controles de exclusión permanecen necesarios; el test no se utiliza para confirmar
el nuevo umbral y validation sigue siendo desarrollo reiteradamente observado.

## Adquisición, reloj, RAW, filtro y FC: revisión de la base

Se contrastaron con v1 siete archivos: firmware `main.cpp`, `ecgIngestion.js`,
`analyticalConsumer.js`, `signalObservation.js`, `ecgPulse.js`, `pulseEvidence.js`
y `EcgMonitor.jsx`. Eran idénticos byte a byte al commit conservado en el momento
de esta revisión; sus hashes están en la evidencia privada. No se ejecutó ninguna
captura humana ni se modificó firmware.

- `main.cpp:560–587` registra el tiempo antes de `analogRead` y realiza como máximo
  una lectura por comprobación. No crea lecturas pasadas para rellenar pausas.
- `ecgIngestion.js:176–220` entrega los originales al consumidor y observador antes
  del buffer visual. Los anclajes de época no se reconstruyen desde una frecuencia
  nominal ni desde el momento de recepción.
- `signalObservation.js:92–120` separa buffer RAW para FC y derivado visual;
  reinicia continuidad ante huecos/índices incoherentes. La receta visual conserva
  `tau=5 ms` y calentamiento de 25 ms. La rejilla del modelo tiene otra finalidad.
- `pulseEvidence.js:33–54` enlaza intervalos con sus eventos y verifica su soporte;
  la FC agregada procede de tres intervalos aceptados. La interfaz declara eventos
  provisionales, sin atribuir identificación anatómica de R.

El [informe de Directo](../architecture/ecg_directo_fidelidad_visual.md) conserva
cadencias históricas de 189,501/190,125/190,335 muestras recibidas por segundo.
No demuestran 200 conversiones físicas independientes/s, y no se han medido de
nuevo en esta auditoría. El [contrato de muestras](../architecture/formato_muestras_ecg.md)
distingue objetivo nominal, flujo recibido, caché ADC y pérdidas. La mejora del
clasificador no valida clínicamente FC, QRS/R, R-R, morfología filtrada ni hardware.
La comprobación de regresiones v2 debe registrarse aparte de esta lectura estática.

## Reutilización y atribución

Esta revisión utiliza referencias y paráfrasis, sin importar código externo.
Apache-2.0 exige conservar las obligaciones de licencia/avisos aplicables si en
el futuro se redistribuye código; no se usa la licencia del artículo para atribuir
una licencia al repositorio ECGDL. Ante una licencia global no acreditada se limita
el uso a lectura y cita, sin copiar implementaciones ni material gráfico.

Las CNN, conexiones residuales, convoluciones multiescala, normalización y
optimización son operaciones con antecedentes publicados, ya citados en la
[auditoría v1](modelo_propio_fuentes_2026-10-30.md#4-referencias-para-implementar-y-evaluar).
La aportación del proyecto se delimita en su implementación, contrato, evaluación
y adaptación verificable; no reivindica inventar esas operaciones. No se han
consultado artefactos, resultados ni implementaciones de Andreotti para orientar v2.
