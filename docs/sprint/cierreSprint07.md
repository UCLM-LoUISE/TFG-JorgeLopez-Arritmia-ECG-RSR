# Documentación cierre Sprint 07

**Periodo de referencia:** 28 de septiembre de 2026 - 4 de octubre de 2026.
**Fecha de revisión y cierre:** 5 de octubre de 2026.
**Milestone:** Sprint 07 - Protocolo de ritmos ECG y preparación experimental.
**Base revisada:** `develop`, commit `b1569ec8a877`.

## Objetivo del sprint

El Sprint 07 ha definido el protocolo de clasificación de ritmos y preparado los requisitos científicos y técnicos necesarios para construir el dataset del Sprint 08. Se han revisado la asignación por sujetos, las reglas de etiquetado, el contrato común de señal, los candidatos y el entorno experimental. También se han caracterizado las capturas existentes y actualizado la memoria hasta completar el Capítulo 4 en su estado actual.

La revisión no detecta bloqueos científicos esenciales para comenzar la construcción de los conjuntos de entrenamiento y validación. El entrenamiento comparativo queda condicionado a comprobar las ventanas, su cobertura y la preparación común durante el siguiente sprint. El cierre del Sprint 07 no sustituye esas comprobaciones.

Se mantienen separados los tres ámbitos del proyecto:

| Ámbito | Estado al cierre |
|---|---|
| Latidos N/S/V/F/Q, derivado de Kaggle | Experimento #85 congelado y preservado. No se ha vuelto a entrenar ni evaluar. |
| Ritmos N/AFIB, MIT-BIH original | Protocolo, asignación y candidatos definidos. Dataset de ventanas y experimentos pendientes. |
| Señal del dispositivo | Capturas caracterizadas, con pérdidas y ruido documentados. Sin anotaciones clínicas de referencia. |

## Issues realizadas y evidencias

| Issue | Resultado | Evidencias y trazabilidad |
|---|---|---|
| #92 · Definir y validar el protocolo experimental | Problema binario, canal, etiquetas, rejilla, grupos, métricas y reserva del test definidos | [Protocolo](../ml/issue_92_protocolo_ritmos_ecg.md), [asignación](../../ml/data/splits/mitbih_original/rhythm_protocol_v1.json), [auxiliar](../../ml/src/data/prepare_rhythm_protocol.py) y [tests](../../ml/tests/test_rhythm_protocol.py). PR #98, merge `2bd2e25`. |
| #93 · Caracterizar discontinuidades y ruido | Contraste reproducible de `session_016` y `session_017`, con observaciones, hipótesis y medidas futuras separadas | [Informe](../architecture/issue_93_caracterizacion_ruido_discontinuidades.md), [analizador](../../ml/src/data/characterize_ecg_captures.py) y [tests](../../ml/tests/test_characterize_ecg_captures.py). PR #99, merge `a5b4274`. |
| #94 · Especificar el contrato común | Identidades, unidades, tiempos, continuidad, procesamiento, ventanas e inferencia especificados | [Contrato y casos A01–A21](../architecture/issue_94_contrato_senal_procesamiento_inferencia.md). PR #100, merge `97932d0`. |
| #95 · Justificar candidatos y preparar el entorno | Comparación acotada, entradas compatibles, presupuesto finito y entornos separados | [Candidatos y entorno](../ml/issue_95_candidatos_entorno_ritmos.md), [snapshot base](../../ml/requirements-pre-issue95.lock.txt) y [snapshot de ritmos](../../ml/requirements-ritmos.lock.txt). PR #101, merge `b1569ec`. |
| #96 · Preparar correcciones y redacción de memoria | Correcciones conocidas y metodología de datos incorporadas a la copia local y al PDF actualizado | Proyecto local `TFG_JorgeLopezGomez`, Capítulo 4, registro `TFG-planificacion-local/issue_96_cambios_memoria.md` y PDF `TFG_JorgeLopezGomez.pdf`. Evidencias externas a este repositorio, detalladas más abajo. |
| #97 · Validar prerrequisitos y documentar el cierre | Revisión cruzada, comprobaciones pertinentes, límites y backlog revisado | Este documento, resultados de validación y lista de aceptación del cierre. |

La integración de #92–#95 se ha comprobado con el historial local de Git. No se ha consultado ni modificado el estado remoto de las issues o del milestone durante esta revisión. #96 tiene entregables locales de memoria, sin una PR en el repositorio técnico.

Los encabezados de propuesta o revisión de #92/#94 se conservan como parte de su contexto de elaboración. Este cierre los adopta como base documental de implementación tras su integración y revisión. Esa aceptación no implica que ya estén implementados los filtros, adaptadores, modelos o casos de aceptación descritos.

## Protocolo y asignación por sujetos

El protocolo `mitbih_rhythm_v1`, revisión 1.0.0, utiliza MIT-BIH Arrhythmia Database 1.0.0. Se selecciona MLII por nombre, con amplitud física en mV y frecuencia de referencia de 360 Hz. El canal del registro 114 se toma de su cabecera, sin suponer que MLII es siempre el primer canal.

La cohorte comprende 44 registros y 43 grupos operativos. Se excluyen 102/104 por ausencia de MLII y 107/232 por no aportar los ritmos objetivo. La asignación persistida tiene la siguiente distribución:

| Partición | Grupos | Registros | Grupos con N | Grupos con AFIB |
|---|---:|---:|---:|---:|
| Train | 27 | 28 | 26 | 3 |
| Validation | 8 | 8 | 6 | 2 |
| Test | 8 | 8 | 7 | 2 |

Los soportes se refieren a la metadata anotada, antes de aplicar calidad y preparación. Un mismo grupo puede aportar ambas clases. No representan el número definitivo de ventanas válidas ni garantizan potencia estadística.

Se han comprobado exhaustividad y exclusividad de grupos y registros, además de reproducir la asignación desde la metadata guardada y la semilla 42. Los registros 201/202 permanecen juntos en train, bajo un único grupo. Sus señales y relojes no se concatenan. Todos los canales y derivados heredan la partición de su sujeto.

Los cuatro hashes de procedencia del JSON coinciden con el manifiesto, el informe previo de #86 y los dos auxiliares identificados. No se ha reconstruido la asignación ni repetido la auditoría del corpus. El SHA-256 de la asignación revisada es:

```text
28459b8816b6fd50f7a2c4d0860001f6488f4273b93f7c99b9f814311807af6c
```

Las etiquetas proceden de los cambios de ritmo `+` y `aux_note` de las anotaciones. Se mantienen intervalos semiabiertos, origen de rejilla en la muestra 0 de cada registro y pureza del 100 % para el análisis principal. Las transiciones, los intervalos desconocidos y los ritmos ajenos se excluyen y contabilizan, sin convertirlos en N.

Las ventanas de 5 y 10 segundos son las alternativas principales. Las de 30 segundos quedan como análisis secundario de desarrollo por su menor diversidad AFIB. La referencia no tiene solapamiento. La única alternativa prevista de solapamiento se limita a train, después de fijar duración y preparación.

La comparación temporal y las reglas de decisión sobre desarrollo están documentadas en #92. La métrica principal es macro-F1, acompañada de balanced accuracy, métricas por clase, matriz de confusión y cobertura. Los ajustes aprendidos, el balanceo y la selección de características se realizan solo con el entrenamiento autorizado, también dentro de cada fold.

### Reserva del test

La auditoría exploratoria #86 se realizó sobre todo MIT-BIH antes de fijar las particiones. Se conocen estadísticas globales de soporte y distribución, por lo que no se presenta el test como completamente desconocido desde el inicio del proyecto.

Desde la asignación, el test queda reservado para la evaluación final. No se utiliza para elegir ventanas, preparación, características, arquitecturas, hiperparámetros, semillas o modelos. En este cierre solo se han comprobado pertenencia, integridad y metadata ya persistida. No se han inspeccionado señales ni obtenido predicciones del test de ritmos.

Las futuras comprobaciones técnicas del test aplicarán reglas congeladas sobre desarrollo. Una pérdida de soporte o una discrepancia de integridad no autoriza a cambiar silenciosamente la partición. El experimento de latidos #85 conserva su configuración y resultados anteriores, incluida su limitación de exposición histórica del test.

## Caracterización de las capturas y límites de adquisición

La caracterización de #93 conserva `session_016` como validación física final del #84 y utiliza `session_017` como contraste. En el cierre se han verificado los siete hashes del informe persistido: el analizador y los archivos RAW, CSV y metadata de ambas capturas. No se han recalculado métricas, espectros ni segmentos.

| Medida persistida | session_016 | session_017 |
|---|---:|---:|
| Muestras recibidas | 15.613 | 33.450 |
| Duración observada | 83,451 s | 181,864 s |
| Frecuencia global recibida, `(N−1)/T` | 187,080 muestras/s | 183,923 muestras/s |
| Índices omitidos entre extremos recibidos | 61 | 1.000 |

El objetivo de adquisición sigue siendo 200 Hz. Las cifras observadas no demuestran 200 Hz efectivos ni adquisición sin pérdidas. Los índices permiten contabilizar lecturas descartadas, pero no oportunidades de muestreo que nunca llegaron a ejecutarse. Las marcas de `millis()` preceden a la lectura y no identifican el instante interno exacto de conversión ADC.

Los descartes y la acumulación de cola son compatibles con esperas prolongadas durante publicación. La instrumentación disponible no aísla todavía la fase WiFi/TLS responsable, el efecto transitorio sobre memoria o todos los reintentos. QoS 0 tampoco confirma recepción remota. La solución no se presupone como un aumento de FIFO o la incorporación de threads.

La componente próxima a 50 Hz es compatible con interferencia de red, sin demostrar su origen. El análisis irregular no establece una SNR clínica ni valida un filtro concreto. No se afirma que un trazado o una estimación de pulso plausible validen un detector QRS.

El plan de Sprint 08 prioriza localizar esperas e identificar ruido antes de elegir una modificación. Se conserva FIFO512 como referencia. La tolerancia instrumental de 1 ms se vincula a la resolución de `millis()` y no es un umbral médico ni fisiológico. Los ensayos deberán mantener condiciones comparables y registrar efectos favorables, desfavorables y límites residuales.

## Contrato, candidatos y entorno

El contrato #94 diferencia la identidad de captura asignada por la aplicación y la identidad de sesión enviada por el dispositivo. Esto recoge la ambigüedad observada en #93, donde el payload conserva `session_001` aunque los archivos se identifiquen como `session_016` o `session_017`. La nueva separación está especificada, todavía no implementada en firmware o backend.

El contrato conserva RAW, tiempos observados, unidades, continuidad y procedencia. Define reinicios de estado ante huecos o cambios de fuente y separa la preparación del modelo del control visual OFF/ON. Replay y Directo deberán recorrer el mismo procesamiento y producir ventanas equivalentes, independientemente del buffer del canvas, la velocidad o el zoom.

Los casos A01–A21 son criterios de aceptación para la implementación posterior. No se registran como tests ejecutados. La compatibilidad actual es documental: características clásicas y secuencias neuronales comparten población, duración, preparación temporal y soporte disponible al cerrar la ventana. IDs, anotaciones y pureza no entran al predictor.

Los candidatos principales son Random Forest, SVM RBF, LightGBM, FCN/CNN, BiLSTM, TCN y TST-Zerveas. Dummy es el control y PatchTST-clasificación queda como opción acotada. No se retoma automáticamente la comparación de los doce clásicos de latidos. #95 limita la primera comparación a 36 ajustes, hasta 11 pruebas pequeñas de arquitectura y dos configuraciones del detector QRS.

Las características RR se obtendrán con detección automática, separadas de un eventual control con picos ideales. XQRS requiere evaluar errores, bordes, intervalos disponibles y cobertura en desarrollo antes de utilizar seriamente ese bloque. Las ventanas completas de BiLSTM y XQRS respetan la decisión al cierre siempre que no reciban señal posterior a ese instante.

El entorno histórico `.venv` mantiene sus 124 versiones y no contiene PyTorch. `.venv-ritmos` contiene las 146 versiones del snapshot de ritmos. Ambos contrastes presentan cero paquetes añadidos, ausentes o con versión distinta. `pip check` finaliza correctamente en los dos entornos y los snapshots coinciden con los integrados en #95.

Se han comprobado también los imports de las bibliotecas científicas y de notebooks en ambos entornos. Los snapshots corresponden a Linux x86_64 y Python 3.12.3. No incluyen hashes de wheels ni garantizan reconstrucción idéntica en cualquier plataforma. La declaración directa de SciPy en las dependencias sigue como deuda separada, aunque su versión actual consta en los snapshots.

Se ha comprobado PyTorch 2.10.0+cu128, CUDA 12.8 y una operación tensorial con gradientes sobre la RTX 3060 Laptop de 6 GB. Esto confirma la disponibilidad del entorno GPU, sin entrenar modelos ni medir todavía su coste real. La atención de TST con 3.600 pasos necesita su propia prueba de memoria. Colab sigue como contingencia, no como entorno validado en este cierre.

Un modelo MLII/mV no admite automáticamente A0/ADC sin calibración y con derivación desconocida. La compatibilización del dominio propio sigue pendiente. Las capturas carecen de ground truth clínico y no se usan para entrenamiento ni métricas supervisadas de ritmos.

## Estado de la memoria y entregables locales

La copia local contiene el Capítulo 4 completo, secciones 4.1–4.6, cerrado el 4 de octubre para el estado actual del proyecto. El PDF actualizado tiene 88 páginas y fecha de creación del 4 de octubre de 2026 a las 22:57:26 CEST. La página física 72, numerada 42, incorpora los seis párrafos definitivos de trazabilidad y reproducibilidad.

Se han revisado las distinciones entre latidos, ritmos y capturas, la exposición previa de test y el estado pendiente de construcción y experimentación. El capítulo no atribuye al proyecto resultados de ritmos aún inexistentes.

| Evidencia local, fuera del repositorio técnico | SHA-256 al cierre |
|---|---|
| `TFG_JorgeLopezGomez/chapters/04-datos-preprocesamiento.tex` | `51d641dfdfa249dff29e0305ff3390e6f6c46ee53741cb9744e2e2c601e5a668` |
| `TFG_JorgeLopezGomez.pdf`, copia del Escritorio | `27829b9dc9159380f64985897ae907a9169cb4a595752c4a1d1039c1a1d80737` |

El registro local `TFG-planificacion-local/issue_96_cambios_memoria.md` conserva el inventario inicial del 1 de octubre. Sus hashes y el fallo inicial de compilación describen aquella revisión, no la versión posterior del 4 de octubre. La compilación posterior superó ese bloqueo y el PDF contiene los cambios aprobados. No se ha comprobado automáticamente la sincronización remota con Overleaf.

El cierre de #96 no significa que toda la memoria esté terminada. El archivo previsto para el Capítulo 5 mantiene contenido provisional y falta redactar modelado, resultados e integración conforme existan las evidencias correspondientes. Los apartados de ventanas, preparación y trazabilidad del Capítulo 4 se actualizarán cuando se construya el dataset definitivo.

## Validaciones ejecutadas en el cierre

| Comprobación | Resultado |
|---|---|
| Tests de #92 | 14 correctos, sin fallos ni omisiones |
| Tests de #93 | 9 correctos, sin fallos ni omisiones |
| Asignación por sujetos | Exhaustiva, sin grupos compartidos y reproducida desde la metadata guardada |
| Procedencia del JSON de ritmos | 4/4 hashes coincidentes |
| Procedencia de la caracterización | 7/7 hashes coincidentes, sin regenerar resultados |
| Versiones de los entornos | 124/124 y 146/146 coincidentes con sus snapshots |
| Dependencias | `pip check` correcto en ambos entornos |
| PyTorch | Operación tensorial y gradientes correctos en CPU y GPU |
| Memoria local | Capítulo 4 y PDF actualizado comprobados, con límites de redacción pendientes |
| Integridad durante esta revisión | Los 203 archivos protegidos al inicio conservan sus hashes |
| Git y documento nuevo | Comprobaciones de whitespace y enlaces relativos correctas |

Los tests ejercitan los dos componentes Python incorporados en Sprint 07. Los de caracterización utilizan capturas sintéticas. La regresión de anotaciones oficiales del registro 203 utiliza su cabecera y anotaciones locales, pertenece a validation y no abre su señal `.dat`. No genera predicciones ni se utiliza para tomar nuevas decisiones experimentales.

No se han repetido los notebooks, los entrenamientos de #85, la auditoría completa de #86 o la caracterización privada. Frontend, backend y firmware no han cambiado en Sprint 07, por lo que no se ha repetido su batería de build, lint o validación física. Los resultados del Sprint 06 siguen siendo evidencia histórica, no ejecuciones nuevas de este cierre.

Comandos de las comprobaciones automatizadas principales, desde la raíz:

```bash
.venv/bin/python -B -m unittest discover -s ml/tests -p 'test_rhythm_protocol.py' -v
.venv/bin/python -B -m unittest discover -s ml/tests -p 'test_characterize_ecg_captures.py' -v
.venv/bin/python -B -m pip check
.venv-ritmos/bin/python -B -m pip check
.venv/bin/python -B -c 'import numpy,pandas,scipy,sklearn,wfdb,lightgbm,xgboost,matplotlib,joblib,ipykernel'
.venv-ritmos/bin/python -B -c 'import numpy,pandas,scipy,sklearn,wfdb,lightgbm,xgboost,matplotlib,joblib,ipykernel,torch'
git diff --check
git diff --cached --check
git diff --no-index --check /dev/null docs/sprint/cierreSprint07.md
git status --short
git diff --stat
git diff --no-index --stat /dev/null docs/sprint/cierreSprint07.md
```

Matplotlib no pudo escribir en su caché habitual y utilizó una carpeta temporal, sin afectar a los nueve tests. La primera comprobación GPU encontró una restricción de acceso al driver dentro del sandbox. La comprobación con acceso al dispositivo confirmó CUDA y los gradientes, sin instalar paquetes ni cambiar los entornos.

## Seguridad y revisión de archivos no versionados

La revisión de los cambios integrados de #92–#95 comprende doce archivos: documentación, metadata agregada de la partición, dos auxiliares, sus tests, dos snapshots y una regla de exclusión. No se incluyen muestras ECG, capturas propias, modelos, informes generados, credenciales o contenidos de los entornos. El JSON de asignación contiene metadata pública del experimento, no las señales.

Se han comprobado patrones de credenciales y las reglas de exclusión de datos privados, secretos y artefactos dentro de ese alcance. No se presenta esta comprobación como un escaneo exhaustivo de todos los commits históricos. Los datos reales, informes, modelos y ambos entornos siguen excluidos mediante `.gitignore`.

Los entregables no versionados se han revisado por separado: entradas y resultados de #93 mediante sus hashes, y memoria/PDF mediante sus contenidos e identidades. La documentación guarda referencias, no los datos privados. Su reproducción requiere conservar localmente los archivos correspondientes. Un clon solo con Git no contiene todos los artefactos científicos.

La revisión ha comenzado con el árbol de trabajo limpio. El único archivo creado para #97 es `docs/sprint/cierreSprint07.md`, todavía sin añadir al índice. Por ello `git diff --stat` no contabiliza este documento nuevo, que se comprueba también mediante `git diff --no-index`. No se han realizado commit, push, PR ni cambios remotos.

## Esfuerzo, bloqueos y retrospectiva

La planificación inicial estimaba 27–34 horas para las seis issues y 3–4 horas de margen. Estas cifras son estimaciones, no horas reales registradas. No hay un registro horario verificable en los entregables revisados y no se deduce tiempo de trabajo de las fechas de commits o de ejecución de tests. Las horas reales deberán completarse en Projects a partir del registro personal.

La preparación del entorno requirió resolver falta de espacio y rectificar el aislamiento de dependencias para preservar #85. Al cierre, los entornos están separados y coinciden con sus snapshots. La revisión progresiva de memoria se amplió hasta completar el Capítulo 4, con la redacción restante identificada como trabajo posterior. La revisión formal se ha completado el 5 de octubre, después del periodo de referencia semanal.

La principal mejora de este sprint ha sido convertir decisiones generales en reglas verificables, sin ampliar todavía la comparación experimental. La deuda que permanece afecta a la implementación y a la evidencia que deberá producir Sprint 08, no a una decisión científica básica sin procedimiento de resolución. Conviene mantener ese orden y evitar abrir simultáneamente todas las variantes de modelos.

Consignas, niveles y FN/HF/LF/200/25 siguen pendientes de aclaración con el tutor. No se ha diseñado ninguna lógica a partir de esas notas y su incertidumbre no bloquea el resto del proyecto.

## Backlog revisado para Sprint 08

Se conserva la planificación aprobada. Las siguientes precisiones delimitan el orden y las condiciones de aceptación:

| Trabajo | Prioridad y condición |
|---|---|
| S8-01 · Construir el dataset y sus particiones | Comenzar por train/validation, implementar reglas de #92, registrar ventanas, exclusiones y cobertura por sujeto/clase. Resolver 5/10 s en desarrollo y conservar 30 s como estudio secundario. No compensar pérdidas de soporte modificando test. |
| S8-02 · Procesamiento reutilizable | Fijar receta, unidades, frecuencia y tratamiento temporal mediante desarrollo. Probar fragmentación, huecos, reinicios y soporte al cierre. Conservar RAW y separar OFF/ON visual de la preparación del modelo. |
| S8-03 · Mejora acotada de adquisición | Instrumentar primero las esperas conforme a #93. Mantener FIFO512 de referencia y medir una modificación solo si la evidencia la justifica. No bloquea el dataset MIT-BIH. |
| S8-04 · Primeras referencias | Iniciar RF con G2 y Dummy conforme a #95. Evaluar QRS antes de incorporar G1, extender a los clásicos principales y comprobar una red compacta cuando dataset y receta sean válidos. Sin búsqueda exhaustiva ni test. |
| S8-05 · Replay anotado y original/procesado | Implementar adaptadores y los casos aplicables de #94 con tiempos, unidades y anotaciones separadas del predictor. Puede avanzar con fixtures mientras se prepara el dataset. |
| S8-06 · Documentación y cierre | Actualizar la memoria con evidencia real, registrar costes y limitaciones y revisar viabilidad antes de ampliar arquitecturas en Sprint 09. |

La implementación de S8-01/S8-02 precede al entrenamiento comparativo. La evaluación QRS precede al uso del bloque RR. La caracterización adicional del dispositivo y los adaptadores pueden avanzar parcialmente en paralelo. TST y PatchTST requieren las pruebas de recursos previstas, sin asumir que el éxito de un tensor CUDA garantiza que una arquitectura completa quepa en memoria.

## Resumen técnico para tutoría

- El problema inicial es N frente a AFIB sobre MLII/mV de MIT-BIH, con 43 grupos y separación de sujetos. El soporte AFIB sigue siendo reducido y se reportará cobertura, no solo métricas.
- La exploración previa de todo el corpus se declara expresamente. El test permanece reservado desde la asignación y no dirige la selección.
- El contrato permite preparar Replay y Directo con una canalización común, pero la compatibilidad con la señal ADC propia necesita evidencia adicional.
- Las capturas muestran pérdidas residuales y una componente próxima a 50 Hz. La siguiente mejora empieza por medir, sin presuponer más FIFO, threads o un filtro concreto.
- Los candidatos y el presupuesto están acotados, el entorno local CPU/GPU funciona y el Capítulo 4 está actualizado. Dataset, entrenamiento e integración todavía no están completados.

## Definition of Done y conclusión

- [x] Revisar S7-01 a S7-05 y vincular los criterios de aceptación con evidencias localizables.
- [x] Comprobar asignación, soporte previo a calidad, etiquetas y reserva del test.
- [x] Revisar compatibilidad entre protocolo, contrato, candidatos y entorno.
- [x] Ejecutar las pruebas pertinentes de los componentes incorporados y justificar las no repetidas.
- [x] Revisar archivos sensibles, artefactos locales, coherencia documental y whitespace.
- [x] Registrar los límites de adquisición y el estado real de la memoria.
- [x] Preservar #85 y evitar selección o evaluación nueva sobre test.
- [x] Documentar estudios pendientes y su resolución sobre desarrollo en Sprint 08.
- [x] Mantener pendientes de aclaración las consignas y FN/HF/LF/200/25.
- [x] Preparar el cierre y un resumen para tutoría, sin bloqueos científicos esenciales para construir el dataset.

El Sprint 07 cumple su objetivo de preparación experimental. Se puede cerrar #97 y comenzar Sprint 08 por la construcción y validación del dataset. El entrenamiento extensivo se habilitará cuando estén comprobadas la cobertura, las entradas y la preparación común, conservando el test reservado hasta la congelación final.
