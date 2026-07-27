# Documentación cierre Sprint 05

**Fecha Sprint 05**: 20 de julio de 2026 - 26 de julio de 2026

## Objetivo del sprint

El objetivo del Sprint 05 ha sido consolidar el trabajo realizado en la plataforma web y preparar una nueva base experimental de Machine Learning antes de continuar con el entrenamiento de modelos.

Durante este sprint se han desarrollado dos líneas principales de trabajo:

* integración y validación del rediseño completo del frontend ECG, conservando las funcionalidades implementadas durante el Sprint 04;
* auditoría del trabajo histórico de Machine Learning y preparación de una partición reproducible para los experimentos posteriores.

La intención inicial era avanzar directamente hacia modelos profundos y temporales. Sin embargo, al revisar los notebooks y resultados del Sprint 01 se detectaron varias limitaciones metodológicas, especialmente el uso del conjunto de test para comparar y seleccionar modelos.

Por este motivo, antes de entrenar nuevas arquitecturas se ha considerado necesario establecer un protocolo experimental más riguroso. Esta decisión no invalida el trabajo del Sprint 01, que se conserva como evidencia histórica, sino que permite que los resultados de los siguientes sprints sean reproducibles, comparables y defendibles académicamente.

## Alcance real del sprint

El alcance real del Sprint 05 ha incluido:

* integración del rediseño completo del frontend ECG;
* conservación de los modos `Directo` y `Replay CSV`;
* mantenimiento del visor ECG basado en `canvas`;
* mejora de la jerarquía visual, navegación, responsive y temas claro y oscuro;
* validación automatizada y visual del frontend;
* auditoría de los notebooks, datos, modelos y resultados del Sprint 01;
* identificación de las limitaciones del protocolo experimental anterior;
* definición de un protocolo común para los experimentos de Machine Learning;
* creación de un nuevo análisis exploratorio sobre el conjunto de desarrollo;
* creación de una partición reproducible de entrenamiento y validación;
* generación de índices, metadatos y un manifiesto de integridad del dataset;
* incorporación de pruebas para verificar los artefactos reproducibles;
* documentación del cierre del sprint.

Quedan fuera del alcance de este sprint:

* entrenamiento de nuevos modelos clásicos;
* entrenamiento de `1D-CNN`, `RNN`, `LSTM`, `BiLSTM`, `TCN`, `TST` o `PatchTST`;
* búsqueda de hiperparámetros;
* evaluación final sobre `mitbih_test.csv`;
* selección de un modelo definitivo;
* integración de un clasificador en la plataforma web;
* entrenamiento con capturas reales del dispositivo;
* clasificación de ritmos sobre señal ECG continua;
* validación clínica o diagnóstico médico;
* confirmación de Lead I o Lead II.

Las issues `#73` y `#74`, relacionadas con la reorganización completa del directorio `ml/` y su documentación, no se han realizado durante este sprint y se mantienen pendientes.

## Issues realizadas y pendientes

Durante el Sprint 05 se han completado o mantenido pendientes las siguientes issues:

| Issue | Título                                                             | Estado                   | Resultado principal                                                                                                                                |
| ----: | ------------------------------------------------------------------ | ------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------- |
|   #65 | Auditar los notebooks, datos y resultados históricos del Sprint 01 | Completada               | Se revisó el trabajo histórico, se identificaron sus limitaciones y se documentó por qué sus resultados no deben utilizarse como baseline oficial. |
|   #72 | Integrar y validar el rediseño completo del frontend ECG           | Completada               | Se integró el nuevo diseño conservando las funciones del Sprint 04 y se documentaron las pruebas realizadas.                                       |
|   #73 | Organizar `ml/` y establecer una base experimental reproducible    | Pendiente / no realizada | La tarea no se ha desarrollado durante el Sprint 05.                                                                                               |
|   #74 | Documentar el directorio `ml/` y el orden de ejecución             | Pendiente / no realizada | La tarea no se ha desarrollado durante el Sprint 05.                                                                                               |
|   #75 | Realizar un nuevo análisis exploratorio del dataset ECG            | Completada               | Se creó el notebook `05_exploracion_dataset_ecg_v2.ipynb` utilizando únicamente el conjunto de desarrollo.                                         |
|   #76 | Preparar y particionar el dataset de forma reproducible            | Completada               | Se creó el notebook `06_preparacion_particionado_ecg_v2.ipynb` y se generaron los índices, metadatos y pruebas de reproducibilidad.                |
|   #77 | Documentar el cierre del Sprint 05                                 | Completada               | Se documenta el cierre del sprint mediante este archivo.                                                                                           |

Los manifiestos, índices y metadatos necesarios para la partición se han generado dentro del trabajo de la issue `#76`. Su existencia no implica que las issues `#73` y `#74` se hayan completado.

## Estado del repositorio al cierre del sprint

Al cierre del Sprint 05, el repositorio mantiene los notebooks históricos del Sprint 01 e incorpora un nuevo flujo experimental basado en los notebooks `05` y `06`.

Los principales archivos añadidos o utilizados durante el sprint son:

```text
docs/
├── ml/
│   ├── auditoria_sprint_01.md
│   ├── protocolo_experimental.md
│   └── README.md
├── tests/
│   └── prueba_redisenio_frontend_ecg.md
└── sprint/
    └── cierreSprint05.md

ml/
├── data/
│   ├── manifests/
│   │   └── mitbih_kaggle.json
│   └── splits/
│       └── mitbih_kaggle/
│           ├── ecg_v2_split_indices.npz
│           └── ecg_v2_split_metadata.json
├── notebooks/
│   ├── 01_exploracion_dataset_ecg.ipynb
│   ├── 02_preparacion_datos_modelos_clasicos.ipynb
│   ├── 03_entrenamiento_modelos_clasicos_baseline.ipynb
│   ├── 04_evaluacion_resultados_modelos_clasicos.ipynb
│   ├── 05_exploracion_dataset_ecg_v2.ipynb
│   └── 06_preparacion_particionado_ecg_v2.ipynb
└── tests/
    └── test_reproducibility_artifacts.py
```

Los notebooks `01`–`04` se conservan sin sobrescribir como evidencia histórica. El nuevo flujo reproducible comienza con los notebooks `05` y `06`.

## Integración y validación del rediseño del frontend

Durante el sprint se ha integrado el rediseño completo del frontend desarrollado en una rama independiente.

El objetivo del rediseño ha sido mejorar la presentación y la facilidad de uso de la plataforma sin eliminar las funcionalidades construidas durante el Sprint 04.

Se han conservado:

* el modo `Directo`;
* el modo `Replay CSV`;
* el visor ECG basado en `canvas`;
* la ventana temporal de la señal;
* la gestión local de capturas;
* la estimación experimental de picos, intervalo R-R y pulso aproximado;
* los estados de conexión y reproducción;
* el aviso de uso experimental y no diagnóstico.

El nuevo diseño prioriza la visualización de la señal ECG y mejora:

* la jerarquía visual;
* la organización de los controles;
* la adaptación a diferentes resoluciones;
* los temas claro y oscuro;
* la navegación mediante teclado;
* los estados vacíos, de espera y de error;
* la comunicación de los estados sin depender únicamente del color.

Las validaciones documentadas incluyen:

| Validación           |                    Resultado |
| -------------------- | ---------------------------: |
| Pruebas del frontend |                 11 correctas |
| Lint                 |                     Correcto |
| Build                |                     Correcto |
| Fixture sintético    |             36 filas válidas |
| Revisión responsive  | Desde 1920 hasta 360 píxeles |

Las pruebas del modo directo se han realizado con datos sintéticos. Durante el rediseño no se ha validado el hardware ECG real, la conexión MQTT/TLS real, la calidad clínica de la señal ni el uso por parte de profesionales médicos.

El sistema continúa siendo un prototipo académico y no una herramienta médica o diagnóstica.

La documentación principal se encuentra en:

* [frontend/README.md](../../frontend/README.md)
* [docs/tests/prueba_redisenio_frontend_ecg.md](../tests/prueba_redisenio_frontend_ecg.md)

## Auditoría del trabajo histórico de Machine Learning

La auditoría del Sprint 01 ha revisado los notebooks `01`–`04`, los doce modelos entrenados y los resultados históricos obtenidos.

El Sprint 01 sigue siendo una primera exploración útil para mostrar la evolución del TFG. Sin embargo, sus resultados no se utilizarán como baseline oficial para comparar los modelos futuros.

Las principales limitaciones detectadas han sido:

* `mitbih_test.csv` se utilizó para comparar y seleccionar modelos;
* el conjunto de test fue consultado repetidamente;
* no existía una partición independiente de validación;
* no puede garantizarse independencia por paciente porque los CSV no contienen identificadores;
* existe un posible atajo predictivo relacionado con el relleno final de ceros;
* las clases están fuertemente desbalanceadas;
* el entorno histórico no estaba completamente fijado;
* parte de los modelos y resultados se conserva únicamente de forma local.

La principal limitación metodológica es una fuga de selección. El conjunto de test no se mezcló directamente con el entrenamiento, pero sí influyó en la elección de los modelos.

Por tanto, los resultados históricos de LightGBM, KNN y el resto de modelos se conservan como referencia, pero no se consideran equivalentes a los resultados que se obtengan bajo el nuevo protocolo.

La auditoría completa se encuentra en:

* [docs/ml/auditoria_sprint_01.md](../ml/auditoria_sprint_01.md)

## Protocolo experimental común

El nuevo protocolo experimental establece el siguiente alcance:

```text
Alcance actual:
clasificación de latidos ECG previamente segmentados
en cinco clases AAMI.

Fuera del alcance actual:
clasificación de ritmos sobre señal ECG continua;
diagnóstico médico;
entrenamiento con capturas reales;
entrenamiento multiderivación Lead I/Lead II.
```

Las principales reglas definidas son:

* `mitbih_train.csv` se utiliza como conjunto de desarrollo;
* entrenamiento y validación se obtienen únicamente desde el conjunto de desarrollo;
* `mitbih_test.csv` queda reservado para una única evaluación final;
* la selección de modelos se realizará mediante validación;
* la métrica principal será macro-F1;
* se registrarán métricas agregadas y por clase;
* se generarán matrices de confusión;
* las transformaciones se ajustarán únicamente con entrenamiento;
* cualquier balanceo se aplicará después de dividir y solo sobre entrenamiento;
* los modelos finalistas se repetirán con varias semillas;
* cualquier desviación del protocolo deberá justificarse.

El protocolo se encuentra documentado en:

* [docs/ml/protocolo_experimental.md](../ml/protocolo_experimental.md)

## Nuevo análisis exploratorio ECG v2

El notebook:

```text
ml/notebooks/05_exploracion_dataset_ecg_v2.ipynb
```

ha reconstruido el análisis exploratorio utilizando exclusivamente `mitbih_train.csv`.

La distribución del conjunto de desarrollo es:

|   Clase   |   Muestras |
| :-------: | ---------: |
|     N     |     72.471 |
|     S     |      2.223 |
|     V     |      5.788 |
|     F     |        641 |
|     Q     |      6.431 |
| **Total** | **87.554** |

Las principales comprobaciones realizadas han sido:

| Comprobación                       | Resultado |
| ---------------------------------- | --------: |
| Señales con sufijo exacto de ceros |    86.769 |
| Señales sin sufijo de ceros        |       785 |
| Señales completamente nulas        |         0 |
| Señales únicas                     |    87.554 |
| Grupos duplicados exactos          |         0 |
| Conflictos de etiqueta             |         0 |

El análisis confirma un fuerte desbalanceo entre clases. La clase N representa la mayoría de las muestras, mientras que la clase F es especialmente minoritaria.

No se han detectado duplicados exactos, aunque esto no permite descartar señales aproximadamente iguales o muestras pertenecientes al mismo paciente.

También se ha observado una relación entre la longitud útil de las señales y la clase. Esta dependencia puede permitir que un modelo utilice el punto de inicio del `padding` como atajo predictivo.

Los CSV no incluyen información suficiente para identificar el paciente, el registro, la derivación, la unidad eléctrica o la frecuencia de muestreo.

`mitbih_test.csv` no se ha cargado ni ha intervenido en este análisis.

## Preparación y particionado reproducible

El notebook:

```text
ml/notebooks/06_preparacion_particionado_ecg_v2.ipynb
```

ha generado una partición oficial a partir de las 87.554 muestras del conjunto de desarrollo.

Los principales datos de la partición son:

| Parámetro              |              Resultado |
| ---------------------- | ---------------------: |
| Total                  |                 87.554 |
| Entrenamiento          |                 70.043 |
| Validación             |                 17.511 |
| Excluidas              |                      0 |
| Semilla                |                     42 |
| Estrategia             | `StratifiedGroupKFold` |
| Candidatos evaluados   |                      5 |
| Candidato seleccionado |                      2 |

La distribución por clase es:

| Clase     | Entrenamiento | Validación |
| --------- | ------------: | ---------: |
| N         |        57.977 |     14.494 |
| S         |         1.778 |        445 |
| V         |         4.630 |      1.158 |
| F         |           513 |        128 |
| Q         |         5.145 |      1.286 |
| **Total** |    **70.043** | **17.511** |

Las señales exactamente iguales se han tratado como grupos indivisibles. De esta forma, un mismo grupo no puede aparecer simultáneamente en entrenamiento y validación.

Las comprobaciones han confirmado que:

* no existen solapamientos entre entrenamiento y validación;
* los índices cubren las 87.554 muestras;
* los índices son únicos y están ordenados;
* las cinco clases están presentes en ambos subconjuntos;
* la partición puede reproducirse a partir de los artefactos guardados;
* `mitbih_test.csv` no interviene en la división.

Los artefactos generados son:

```text
ml/data/manifests/mitbih_kaggle.json
ml/data/splits/mitbih_kaggle/ecg_v2_split_indices.npz
ml/data/splits/mitbih_kaggle/ecg_v2_split_metadata.json
```

El archivo `.npz` contiene únicamente los índices de entrenamiento, validación y exclusión. No contiene señales ECG, etiquetas, identificadores de paciente ni datos personales.

También se han incorporado cuatro pruebas en:

```text
ml/tests/test_reproducibility_artifacts.py
```

Estas pruebas verifican la integridad del manifiesto, los índices y los metadatos de la partición.

## Problemas o limitaciones detectadas

Durante el Sprint 05 se han identificado o mantenido las siguientes limitaciones:

1. Los experimentos actuales clasifican latidos segmentados, no ritmos continuos.
2. Una predicción de clase no equivale a un diagnóstico médico.
3. El dataset público no es equivalente a las capturas reales del dispositivo.
4. Los CSV no conservan identificadores de paciente o registro.
5. No puede garantizarse independencia por paciente.
6. El `padding` puede actuar como atajo predictivo.
7. Las clases están fuertemente desbalanceadas.
8. El conjunto de test fue consultado históricamente durante el Sprint 01.
9. La derivación, las unidades y la frecuencia de muestreo no pueden verificarse directamente desde los CSV.
10. Las capturas reales no están segmentadas ni disponen de etiquetas clínicas.
11. Los resultados no pueden extrapolarse a Lead I o Lead II.
12. Las issues `#73` y `#74` continúan pendientes.

Estas limitaciones no impiden continuar el TFG, pero deben mantenerse visibles al interpretar los resultados.

## Decisiones técnicas tomadas

Durante el sprint se han tomado las siguientes decisiones:

| Decisión                                                  | Justificación                                                            |
| --------------------------------------------------------- | ------------------------------------------------------------------------ |
| Integrar el rediseño sin eliminar funciones del Sprint 04 | Evita regresiones y mejora la presentación de la plataforma.             |
| Mantener el aviso experimental y no diagnóstico           | Evita atribuir validez clínica al prototipo.                             |
| Auditar el Sprint 01 antes de entrenar nuevos modelos     | Permite identificar limitaciones y establecer un nuevo punto de partida. |
| Conservar los notebooks `01`–`04`                         | Mantiene la trazabilidad histórica del proyecto.                         |
| Reservar `mitbih_test.csv`                                | Evita que vuelva a influir en la selección de modelos.                   |
| Utilizar macro-F1 como métrica principal                  | Permite valorar mejor las clases minoritarias.                           |
| Ajustar transformaciones solo con entrenamiento           | Reduce el riesgo de fuga de información.                                 |
| Persistir índices en lugar de copiar señales              | Genera artefactos pequeños y auditables.                                 |
| Separar datos públicos y capturas reales                  | Evita tratarlos como fuentes equivalentes.                               |
| Aplazar los modelos profundos y temporales                | Permite construir primero un baseline clásico oficial.                   |
| Mantener pendientes `#73` y `#74`                         | No se ha realizado el trabajo previsto en estas issues.                  |

## Seguridad y archivos sensibles

Se mantiene la política de no versionar credenciales, dependencias generadas, modelos, resultados locales ni capturas reales.

No deben subirse al repositorio:

```text
.env
backend/.env
frontend/.env
node_modules/
frontend/dist/
firmware/ecg-device/include/secrets.h
firmware/ecg-device/.pio/
ml/data/raw/
ml/data/processed/
ml/data/real/
ml/models/
ml/reports/
```

Los manifiestos, índices y metadatos de la partición sí pueden versionarse porque no contienen señales ECG ni datos personales.

Las capturas reales del dispositivo deben mantenerse separadas del dataset público y fuera del control de versiones.

## Retrospectiva

### Qué ha ido bien

* Se ha integrado el rediseño del frontend sin perder las funcionalidades del Sprint 04.
* Se han mantenido los modos Directo y Replay CSV.
* Se han documentado pruebas automatizadas y visuales del frontend.
* Se ha reconstruido el trabajo histórico del Sprint 01.
* Se ha detectado y documentado la fuga de selección.
* Se ha conservado la evidencia histórica sin sobrescribir notebooks.
* Se ha definido un protocolo experimental común.
* Se ha creado un nuevo análisis exploratorio.
* Se ha generado una partición oficial reproducible.
* Se han incorporado artefactos y pruebas de integridad.

### Qué ha costado más

* Reconstruir el flujo experimental del Sprint 01.
* Diferenciar la evidencia histórica del nuevo baseline oficial.
* Detectar y explicar la fuga de selección.
* Analizar el posible efecto del `padding`.
* Crear una división reproducible sin identificadores de paciente.
* Mantener el alcance del sprint sin adelantar el entrenamiento de modelos.

### Qué se puede mejorar

* Completar las issues `#73` y `#74` en un sprint posterior.
* Automatizar la ejecución y el registro de experimentos.
* Registrar versiones, hardware, tiempos y commit de cada entrenamiento.
* Aumentar la cobertura de pruebas del pipeline.
* Repetir los modelos finalistas con varias semillas.
* Preparar una evaluación final controlada sobre el conjunto de test.
* Estudiar métodos para reducir el efecto del `padding`.

## Próximos pasos para Sprint 06

El Sprint 06 deberá centrarse en reconstruir un baseline oficial de modelos clásicos utilizando el nuevo protocolo.

Todos los experimentos deberán partir de:

```text
ml/data/manifests/mitbih_kaggle.json
ml/data/splits/mitbih_kaggle/ecg_v2_split_indices.npz
ml/data/splits/mitbih_kaggle/ecg_v2_split_metadata.json
```

Las tareas principales serán:

1. utilizar exactamente la partición oficial de entrenamiento y validación;
2. entrenar varios modelos clásicos bajo el mismo protocolo;
3. ajustar las transformaciones únicamente con entrenamiento;
4. aplicar balanceo solo sobre entrenamiento;
5. seleccionar configuraciones mediante macro-F1 de validación;
6. registrar métricas agregadas y por clase;
7. generar matrices de confusión;
8. registrar tiempos, versiones, hardware, semillas y commit;
9. mantener `mitbih_test.csv` reservado;
10. repetir los modelos finalistas con varias semillas;
11. comparar con el Sprint 01 únicamente como referencia histórica.

Los modelos profundos y temporales se mantendrán para el Sprint 07, una vez construido el nuevo baseline clásico.

## Conclusiones del sprint

El Sprint 05 ha permitido consolidar el rediseño de la plataforma web ECG y preparar una nueva base experimental para continuar el bloque de Machine Learning.

El frontend conserva las funcionalidades implementadas durante el Sprint 04 y mejora la jerarquía visual, el responsive, los temas y la comunicación de estados. No obstante, sigue siendo un prototipo académico y no una herramienta médica o diagnóstica.

La auditoría del Sprint 01 ha permitido reconocer el valor del trabajo histórico y detectar las limitaciones que impedían utilizar sus resultados como baseline oficial. La fuga de selección, la ausencia de validación independiente, el fuerte desbalanceo y el posible efecto del `padding` justifican la adopción de un protocolo más riguroso.

El nuevo análisis exploratorio, el manifiesto del dataset y la partición reproducible dejan preparada la base necesaria para reconstruir los modelos clásicos durante el Sprint 06.

No se han entrenado nuevos modelos ni se ha evaluado `mitbih_test.csv` durante este sprint. Las issues `#73` y `#74` no se han realizado y permanecen pendientes.

La reorientación del sprint no supone una pérdida de trabajo, sino una decisión metodológica necesaria para que los próximos resultados sean reproducibles, comparables y defendibles dentro de la memoria del TFG.