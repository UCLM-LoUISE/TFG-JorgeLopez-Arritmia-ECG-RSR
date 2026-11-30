# Documentación cierre Sprint 06

**Fecha Sprint 06**: 31 de agosto de 2026 - 9 de septiembre de 2026

## Objetivo del sprint

El Sprint 06 ha consolidado la coherencia científica y técnica del TFG, completado la línea reproducible de modelos clásicos de latidos y preparado la base documental y de datos para la futura clasificación de ritmos.

La validación de cierre comprueba los componentes del sistema y la trazabilidad de sus resultados. Se conservan tres ámbitos diferenciados:

| Ámbito | Fuente y unidad de análisis | Estado al cierre |
|---|---|---|
| Clasificación de latidos | Kaggle, latidos segmentados de 187 valores, clases N/S/V/F/Q | Experimento clásico completado y decisión congelada |
| Clasificación de ritmos | MIT-BIH original, registros continuos con anotaciones temporales | Fuente registrada y auditada; ventanas, split y entrenamiento pendientes |
| Prototipo de adquisición | Capturas propias de un canal ADC A0 y derivación `unknown` | Adquisición, transmisión, captura y visualización verificadas con limitaciones |

Las métricas de latidos no representan rendimiento sobre ritmos ni sobre las capturas del dispositivo. Ninguno de estos resultados constituye diagnóstico o validación clínica.

## Alcance real e issues realizadas

| Issue | Resultado del Sprint 06 | Evidencia de integración |
|---|---|---|
| [#83](https://github.com/UCLM-LoUISE/TFG-JorgeLopez-Arritmia-ECG-RSR/issues/83) · Alinear el alcance científico, documentación y memoria | Se distinguen latidos, ritmos y validación técnica; se explicitan limitaciones del dataset y del dispositivo | PR #88, merge `173b14c` |
| [#84](https://github.com/UCLM-LoUISE/TFG-JorgeLopez-Arritmia-ECG-RSR/issues/84) · Corregir pérdida entre adquisición y MQTT | FIFO512, publicación agrupada, telemetría de overflow/latencia y validación física final `session_016` | PR #89, merge `5d9e3aa`, más cambios posteriores presentes en el HEAD auditado |
| [#85](https://github.com/UCLM-LoUISE/TFG-JorgeLopez-Arritmia-ECG-RSR/issues/85) · Modelos clásicos de latidos reproducibles | Doce baselines, selección y controles sobre desarrollo, configuración congelada y evaluación final | PR #90, merge `d6650b1` |
| [#86](https://github.com/UCLM-LoUISE/TFG-JorgeLopez-Arritmia-ECG-RSR/issues/86) · Auditar MIT-BIH original | Integridad, grupos de sujetos, ritmos, duración, diversidad y viabilidad preliminar | PR #91, merge `9438761` |
| Validación global y cierre del Sprint 06 | Pruebas, revisión de coherencia, limitaciones, deuda y resumen de tutoría | Este documento y las correcciones documentales que lo acompañan |

Las cuatro issues #83–#86 figuran como cerradas en el milestone 9 y sus PR están integradas en el repositorio. Para este cierre se ha comprobado la integración mediante el historial local de Git. La consulta automática a GitHub no estuvo disponible, por lo que queda pendiente contrastar el estado completo del backlog antes de planificar el siguiente sprint.

Quedan fuera de este cierre el entrenamiento de ritmos, la construcción de sus ventanas o particiones, la integración de un clasificador en producción y cualquier nueva optimización del firmware. No se repiten ni sobrescriben los experimentos cerrados del #85.

## Estado de los artefactos

```text
docs/
├── architecture/
│   ├── formato_muestras_ecg.md
│   └── issue_84_tolerancia_latencia.md
├── ml/
│   ├── protocolo_experimental.md
│   ├── issue_85_modelos_clasicos_ecg.md
│   └── issue_86_auditoria_mitbih_original.md
└── sprint/
    └── cierreSprint06.md

ml/
├── configs/classic_heartbeat_final_v2.json
├── data/
│   ├── manifests/{mitbih_kaggle,mitbih_original}.json
│   ├── splits/mitbih_kaggle/
│   ├── raw/mitbih_original/1.0.0/           # local e ignorado
│   └── real/                              # capturas locales
├── notebooks/                             # históricos 01–04; flujo 05–08
├── src/
│   ├── classic_heartbeat.py
│   ├── classic_experiment.py
│   └── data/audit_mitbih_original.py
├── models/classic_heartbeat_v2/            # local e ignorado
├── reports/                               # informes locales e ignorados
└── tests/
```

Los módulos Python son necesarios para el funcionamiento de 07/08: centralizan el pipeline, las comprobaciones y la separación entre desarrollo y test. Sus hashes forman parte de la configuración congelada; una edición posterior, incluso de comentarios, debe tratarse conscientemente para no invalidar esa identidad.

## Adquisición, transmisión y visualización: #84

El flujo del prototipo es:

```text
A0 → adquisición cooperativa → FIFO512 → lotes MQTT/TLS
   → backend Node.js → WebSocket → visor React/canvas y captura RAW/CSV
```

La FIFO sustituye la sobrescritura silenciosa de muestras entre publicaciones. Cada lectura conserva índice, tiempo y valor; se retira de la cola tras aceptación local del envío. Los lotes contienen hasta 32 muestras y diagnósticos de ocupación, overflow, heap y antigüedad.

La configuración final conserva CPU a 160 MHz y FIFO512. El objetivo programado es 200 Hz y la cadencia objetivo de publicación es 100 ms. QoS 0 no proporciona confirmación de entrega del broker; tampoco se reconstruyen lecturas que no llegaron a adquirirse mientras el procesador estaba ocupado.

Se ha tomado `session_016` como **validación física final del #84**, con los siguientes resultados:

| Medida | Resultado |
|---|---:|
| Muestras / lotes | 15.613 / 735 |
| Duración observada | 83,451 s |
| Frecuencia global recibida | 187,080 muestras/s |
| Saltos de índice / lecturas ausentes | 2 / 61 |
| Incremento de `dropped_samples` | 61 |
| Proporción ausente del rango de índices | 0,389 % |
| Mayor intervalo entre muestras | 256 ms |
| Mayor segmento continuo según el visor | 42,977 s |
| Publicación máxima | 2.606 ms |
| Heap libre observado | 3.768–5.112 bytes |

RAW y CSV coinciden según la validación del #84. La revisión de cierre conserva esa evidencia física; **no se ha realizado otra captura ni se ha vuelto a cargar firmware en el dispositivo**. El contraste con `session_015`, donde los bloqueos fueron mayores y acumulados, impide generalizar este resultado como garantía de ausencia de pérdidas.

El visor conserva los huecos y evita construir intervalos R-R que los atraviesen. La estimación de pulso sigue siendo experimental y puede confundirse con ruido u otras ondas. Un trazado visualmente continuo o un número de bpm plausible no validan un detector QRS.

Evidencias: [contrato de muestras y lotes](../architecture/formato_muestras_ecg.md), [resultado físico y trabajo futuro](../architecture/issue_84_tolerancia_latencia.md#validación-física-final-session_016) y [README del firmware](../../firmware/ecg-device/README.md).

## Clasificación reproducible de latidos: #85

Se reutilizó la partición oficial del Sprint 05: 70.043 ejemplos de entrenamiento y 17.511 de validación, sin regenerar índices. Los doce modelos de referencia fueron Dummy, Logistic Regression, GaussianNB, Decision Tree, KNN, Random Forest, Linear SVM, Bagging, AdaBoost, Gradient Boosting, XGBoost y LightGBM.

El notebook 07 seleccionó mediante macro-F1 de validación. Los finalistas LightGBM, KNN y Bagging se estudiaron con búsqueda interna, balanceo, escalado, estabilidad y controles de padding. Se congeló la configuración antes de abrir el test. El notebook 08 ajustó el ganador con las 87.554 filas de desarrollo y evaluó 21.892 filas reservadas.

| Resultado final de LightGBM | Valor |
|---|---:|
| Macro-F1 | 0,921320 |
| Balanced accuracy | 0,902811 |
| Accuracy, descriptiva | 0,984698 |
| Weighted F1, descriptivo | 0,984346 |
| Tiempo de ajuste final registrado | 45,835888 s |
| Tiempo de predicción registrado | 0,958486 s |
| Llamadas a predict sobre test registradas | 1 |

| Clase | F1 final | Soporte del test |
|---|---:|---:|
| N | 0,992136 | 18.118 |
| S | 0,833496 | 556 |
| V | 0,958666 | 1.448 |
| F | 0,835443 | 162 |
| Q | 0,986859 | 1.608 |

Los tiempos corresponden al ajuste final del #85, no a todo el desarrollo ni a la revisión de cierre. Las métricas esenciales y el análisis de errores se conservan en [el informe del #85](../ml/issue_85_modelos_clasicos_ecg.md).

### Qué se ha reproducido en el cierre

Se ejecutaron las entradas `select_development()` y `evaluate_final()` utilizadas por 07/08, comprobando previamente que existían los artefactos completos. Ambas tomaron su ruta de relectura: verificaron la decisión, el informe de desarrollo y la identidad del modelo. Se comprobó que informes, predicciones y registro de acceso conservaron sus hashes antes y después.

Además, se recalcularon las cuatro métricas agregadas y la matriz de confusión a partir de `final_predictions.npz`: coincidencia con `final_summary.json`, con tolerancia absoluta de 1e-12 para las métricas. El registro de acceso sigue en `completed`, con una llamada a predict. No se abrió de nuevo el CSV reservado ni se generaron nuevas predicciones.

Esta evidencia demuestra la consistencia y reproducción de los resultados persistidos. **No se ha repetido aquí todo el entrenamiento desde cero ni se han ejecutado nuevamente todas las celdas de los notebooks.** Un clon solo con Git carece de los modelos e informes ignorados; en particular, la relectura de 07 necesita su informe local de desarrollo. Deben conservarse los artefactos locales o seguir el procedimiento de reconstrucción descrito en #85, sin sobrescribir una decisión congelada tras conocer test.

El test fue utilizado históricamente durante Sprint 01 y no es completamente ciego a escala global. Los CSV carecen de identificadores de paciente; los grupos de igualdad exacta no garantizan independencia interpaciente. El padding y la reutilización de validación durante selección siguen siendo limitaciones explícitas.

## MIT-BIH original y nueva línea de ritmos: #86

La fuente PhysioNet 1.0.0 queda diferenciada de Kaggle mediante su manifiesto y la ruta `ml/data/raw/mitbih_original/1.0.0/`. La migración verificó los 705 archivos antes y después sin cambiar sus bytes.

La auditoría completa repetida para este cierre produce un JSON **idéntico byte a byte** al informe del #86:

- 704 archivos de la lista oficial verificados, más la propia lista fijada por hash; cero faltantes, extras inesperados o hashes incorrectos.
- 48 registros de dos canales a 360 Hz, 24,074074 horas y 47 grupos de sujetos.
- 201/202 pertenecen al mismo grupo; nunca deben distribuirse entre splits distintos.
- 15 etiquetas de ritmo y 1.291 episodios etiquetados; 6,858333 segundos iniciales sin etiqueta permanecen desconocidos.
- `(N` y `(AFIB` tienen el mejor soporte bajo los criterios preliminares documentados. `(AFIB` procede de siete sujetos; las clases escasas o concentradas requieren reservas.
- `(VT` aparece en trece sujetos, pero solo dos conservan episodios puros de al menos 5 s. Una duración acumulada o muchas ventanas no sustituyen diversidad de pacientes.

No se han creado ventanas, features, splits ni modelos de ritmos. El [informe del #86](../ml/issue_86_auditoria_mitbih_original.md) contiene la tabla completa de viabilidad y la justificación de los criterios; este cierre resume sus conclusiones sin reemplazar esa evidencia.

## Validación global ejecutada

| Componente | Comprobación | Resultado |
|---|---|---|
| ML | `unittest discover` | 30 tests correctos, cero fallos |
| Entorno ML | `pip check` | Sin dependencias rotas |
| Latidos #85 | Relectura verificada de 07/08, hashes y recálculo de métricas persistidas | Correcto; sin reapertura del CSV de test |
| MIT-BIH #86 | Auditoría completa y comparación binaria del informe | Correcto e idéntico |
| Frontend | `npm test` | 21 tests correctos |
| Frontend | `npm run lint` | Correcto |
| Frontend | Build Vite con limpieza de salida | Correcto |
| Backend | Ejecución directa de `backend/test/ecgCapture.test.js` | 5 tests correctos |
| Backend | `node --check` en fuentes y tests | Correcto |
| Núcleo del firmware | C++11, warnings como errores, AddressSanitizer y UndefinedBehaviorSanitizer | Correcto |
| Firmware ESP8266 | Limpieza y compilación `d1_mini` a 160 MHz | Correcto |
| Git | Rutas sensibles, reglas de exclusión y patrones de secretos | Sin hallazgos en el alcance descrito abajo |
| Documentación | Diferencias, enlaces relativos y whitespace | Revisados; `git diff --check` correcto |

La compilación del firmware obtiene **38.976/81.920 bytes de RAM estática (47,6 %) y 397.539/1.044.464 bytes de flash (38,1 %)**. Esto no mide el mínimo de heap durante WiFi/TLS. Se mantiene FIFO512; no se ha ampliado ni modificado el comportamiento del dispositivo.

Backend no define scripts propios de lint o build en `package.json`: su JavaScript se ejecuta directamente. Se validaron sintaxis y cinco casos de normalización/captura. No se presenta esa cobertura como una nueva prueba integral de endpoints HTTP, WebSocket o MQTT/TLS físico. No se hicieron nuevas pruebas visuales o de hardware; se conservan las evidencias anteriores y se distingue su fecha de esta batería automatizada.

### Comandos de validación

Desde la raíz del repositorio, con las dependencias locales disponibles:

```bash
.venv/bin/python -m unittest discover -s ml/tests -p 'test_*.py' -v
.venv/bin/python -m pip check
.venv/bin/python ml/src/data/audit_mitbih_original.py --output /tmp/sprint06_mitbih_original_audit.json
cmp ml/reports/mitbih_original_audit.json /tmp/sprint06_mitbih_original_audit.json

npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build -- --emptyOutDir
node backend/test/ecgCapture.test.js
for file in backend/src/*.js backend/src/*/*.js backend/test/*.js; do
  node --check "$file" || exit
done

g++ -std=c++11 -Wall -Wextra -Werror -pedantic \
  -fsanitize=address,undefined -fno-omit-frame-pointer \
  -I firmware/ecg-device/lib/EcgCore/src \
  firmware/ecg-device/test/test_ecg_core.cpp -o /tmp/sprint06_test_ecg_core
/tmp/sprint06_test_ecg_core

pio run -d firmware/ecg-device -e d1_mini -t clean
pio run -d firmware/ecg-device -e d1_mini
git diff --check
git status --short
git diff --stat
git ls-files ml/data/raw/ ml/data/real/ ml/models/ ml/reports/
```

Las pruebas se realizaron con Node 22.23.1, Python 3.12.3 y Vite 8.1.3. Para el firmware se utilizó la plataforma ESP8266 4.2.1 y el core Arduino 3.1.2. El comando `pio` se ejecutó desde la instalación local de PlatformIO, ya que no estaba disponible en PATH. La compilación limpia se realizó eliminando los productos de compilación anteriores, sin reinstalar todas las dependencias.

### Incidencias de entorno y advertencias

- El primer intento de compilación con PlatformIO encontró restricciones de escritura en su caché. Al ejecutarlo con los permisos necesarios, la compilación limpia terminó correctamente.
- LeakSanitizer no pudo ejecutarse bajo `ptrace` en el entorno restringido. La prueba se repitió fuera de ese entorno y el mismo binario pasó las comprobaciones de ASan/UBSan, manteniéndolas activadas.
- PubSubClient emitió una advertencia de comparación entre enteros con distinto signo. `elf2bin.py` emitió avisos por secuencias de escape de Python. Proceden de dependencias; no impidieron compilar.
- pip y Matplotlib avisaron de directorios de caché no escribibles; Matplotlib utilizó una carpeta temporal. Las pruebas ML finalizaron correctamente.
- La consulta automática a GitHub no permitió comprobar el estado completo del backlog. La memoria se mantiene fuera de esta copia del repositorio y su revisión queda pendiente.

## Seguridad y archivos privados

Se revisaron los 132 archivos rastreados al inicio, las rutas sensibles y las reglas de exclusión. No están rastreados `.env`, `secrets.h`, `node_modules`, `.pio`, `dist`, señales RAW, modelos ni informes derivados. Bajo `ml/data/real/` solo figuran su README y marcadores `.gitkeep`; no las capturas ni sus metadatos.

`git check-ignore -v` confirma la exclusión de credenciales locales, firmware compilado, build del frontend, `session_016.json` e informes ML. Los manifiestos y los índices oficiales sí se conservan en Git porque son artefactos de trazabilidad sin señales ECG.

La búsqueda de patrones de claves privadas, tokens GitHub y claves de acceso AWS en los textos versionados no produjo coincidencias. Esta comprobación se limita a los archivos actuales: no cubre todos los posibles tipos de credenciales ni todo el historial de Git. Las capturas gráficas históricas se conservan como evidencia visual y no se utilizan como dataset supervisado.

## Coherencia de README, documentación y memoria

Se revisaron los cierres anteriores, los README, el protocolo, los informes #84–#86 y la organización del proyecto. La documentación se contrastó con el código y con los cambios registrados en Git, prestando especial atención al formato de las muestras y al recorrido de la señal.

La revisión corrigió dos desajustes del estado actual:

1. El documento de diferencias entre fuentes seguía presentando la corrección #84 como futura. Ahora refleja FIFO512, lotes, `session_016` y pérdida residual medible.
2. Los índices y guías generales aún resumían el flujo ML como 05/06 o modelos futuros. Se explicitan 07/08, el resultado del #85, la auditoría ya completada del #86 y el enlace a este cierre. El resumen del Sprint 05 evita atribuir la finalización de #73/#74 a la mera existencia de manifiestos y particiones.

Los cierres Sprint 01–05 se conservan porque reflejan el estado del proyecto al terminar cada etapa. Sus planes y resultados deben leerse en ese contexto. En particular, los resultados iniciales del Sprint 01 se mantienen diferenciados de la evaluación reproducible del #85.

La memoria no está incluida entre los archivos versionados, por lo que su contenido no se ha contrastado directamente en esta revisión. Antes de la siguiente tutoría queda pendiente comprobar que refleja correctamente estos puntos:

- Separar objetivo programado de 200 Hz y frecuencia recibida medida; citar los 61 descartes de `session_016`.
- Presentar el F1 0,921320 como clasificación de latidos Kaggle bajo el protocolo del #85, conservando sus límites sobre test histórico y ausencia de identificadores de paciente.
- Presentar ritmos como línea auditada y pendiente de dataset/modelos, sin atribuir resultados de latidos a ECG continuo.
- Mantener derivación `unknown`, ADC sin calibración clínica y ausencia de ground truth en capturas propias.
- Distinguir revisión de resultados persistidos, reconstrucción de un modelo y repetición completa del experimento.

Tras estas correcciones, no se han identificado contradicciones críticas en los documentos revisados. Queda pendiente trasladar esta comprobación a la memoria.

## Backlog, limitaciones y deuda técnica

| Trabajo restante | Situación y criterio de seguimiento |
|---|---|
| #73: organización general de `ml/` | Pendiente según cierre Sprint 05; confirmar estado remoto antes de reasignar. Los avances parciales posteriores no acreditan por sí solos su cierre |
| #74: documentación general y orden de ejecución | Misma cautela administrativa; las guías actuales se han actualizado, pero no se cambia el estado de la issue |
| Bloqueos acumulados WiFi/TLS | Deuda documentada del #84: caudal sostenido, latencia, margen de memoria y recuperación. Mantener FIFO512 y medir antes de nuevas decisiones |
| Pulso y calidad de señal | Detector experimental, sin validación QRS clínica ni etiquetas propias; no usar bpm como ground truth |
| Backend y plataforma | Ampliar cobertura de endpoints, WebSocket e integración; entorno de prototipo local, sin despliegue de producción validado |
| Reproducibilidad desde un clon nuevo | Depende de disponer de RAW y artefactos locales del #85. Preservar resultados y documentar reconstrucciones sin alterar la decisión congelada |
| Generalización del modelo de latidos | CSV sin pacientes, padding, test históricamente inspeccionado y clases minoritarias; no extrapolar a señales continuas |
| Dataset de ritmos | Decidir clases, canal, calidad, ventanas, transiciones y split por grupos; las clases con soporte insuficiente requieren otro diseño o más datos |
| Modelos de ritmos e integración | Clásicos, DL y Transformers pendientes; inferencia del modelo en la plataforma también pendiente |
| Memoria y gestión remota | Contrastar memoria externa con este cierre y confirmar backlog/milestone con los tutores y GitHub |

Estas tareas se mantienen como trabajo pendiente para los siguientes sprints. El cierre recoge los avances conseguidos y también las limitaciones que habrá que tener en cuenta al continuar el desarrollo.

## Propuesta para Sprint 07

El siguiente sprint debe fijar el protocolo del dataset de ritmos antes de ampliar el entrenamiento:

1. Revisar `(N`/`(AFIB` como punto de partida y condicionar otras clases a diversidad por sujeto después de aplicar restricciones de canal y calidad.
2. Estudiar 5, 10 y 30 s con sus costes, contexto y pérdida de episodios breves. Definir tratamiento de transiciones y pureza sin consultar métricas del test.
3. Mantener cada grupo íntegro en train, validation o test, incluyendo 201/202. El solapamiento no incrementa independencia. Documentar que la auditoría previa ya inspeccionó la distribución del corpus completo.
4. Congelar ventanas, etiquetas y split comunes para comparar pipelines. Los clásicos podrán recibir características y los modelos profundos secuencias, con las diferencias de representación explícitas.
5. Entrenar desde cero las doce referencias clásicas y seleccionar Top 3 por macro-F1 de validación; después estudiar 1D-CNN, RNN, LSTM, BiLSTM, TCN, TST y PatchTST con presupuesto y justificación.
6. Acompañar macro-F1 con balanced accuracy, precision/recall/F1 por clase y matriz de confusión; resultados por sujeto e incertidumbre que respete grupos cuando se evalúen modelos.

El reducido número de sujetos con AFIB limita la generalización de los resultados. Por ello, la comparación de modelos deberá incluir un análisis de errores y una valoración de la incertidumbre, sin dar por hecho que una arquitectura más compleja vaya a obtener mejores resultados.

## Resumen técnico para la siguiente tutoría

**Mensaje principal:** el Sprint 06 completa la línea clásica de latidos y deja cuantificada la adquisición del prototipo, además de registrar una fuente independiente para estudiar ritmos.

En la siguiente tutoría se propone revisar los siguientes puntos:

1. Mostrar la separación de las tres líneas y su relación con los objetivos del TFG.
2. Presentar `session_016`: mejora del transporte con pérdidas residuales contabilizadas y límites ante WiFi/TLS prolongado.
3. Mostrar el resultado de LightGBM y explicar cómo se congeló la selección antes de evaluar test; incluir las clases S/F y las limitaciones históricas.
4. Mostrar la auditoría MIT-BIH: 48 registros, 47 grupos y reducción de soporte al exigir ventanas largas.
5. Acordar alcance del Sprint 07, prioridades de deuda y revisión de la memoria externa.

Como material de apoyo quedan preparados este cierre, el [informe #84](../architecture/issue_84_tolerancia_latencia.md), el [informe y las figuras seleccionadas del #85](../ml/issue_85_modelos_clasicos_ecg.md#figuras-seleccionadas-para-la-memoria), los notebooks 07/08 y la [auditoría #86](../ml/issue_86_auditoria_mitbih_original.md). Las capturas y los resultados locales podrán mostrarse durante la tutoría sin incorporarlos a Git.

## Definition of Done y conclusión

- [x] Ejecutar pruebas ML, frontend, backend y firmware; registrar resultados e incidencias.
- [x] Ejecutar lint/build aplicables y justificar los no definidos en backend.
- [x] Verificar consistencia de resultados de latidos y repetibilidad de la auditoría original.
- [x] Revisar exclusión de datos, credenciales y artefactos dentro del alcance indicado.
- [x] Corregir incoherencias actuales revisables y preservar la documentación histórica.
- [x] Registrar el backlog conocido, sus límites de consulta y la deuda restante.
- [x] Crear el cierre formal y preparar el resumen técnico de tutoría.
- [x] Delimitar la revisión pendiente de memoria externa y la validación física no repetida.

El Sprint 06 cumple su objetivo principal: completar la línea reproducible de modelos clásicos de latidos, mejorar y cuantificar la transmisión de la señal ECG y dejar preparada la base de datos para estudiar ritmos. Las pruebas ejecutadas han finalizado correctamente y se han corregido las incoherencias detectadas en la documentación.

El prototipo mantiene pérdidas puntuales ante bloqueos prolongados de red y las limitaciones científicas del dataset de latidos siguen vigentes. La clasificación de ritmos será el siguiente bloque de trabajo, con un protocolo independiente. Antes de iniciar esa etapa, queda pendiente revisar la memoria y concretar el backlog con los tutores.
