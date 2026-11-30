# Documentación Sprint 3

**Fecha Sprint 03**: 15 de junio de 2026 - 22 de junio de 2026

## Objetivo del sprint

El objetivo del Sprint 3 ha sido avanzar desde la adquisición y transmisión básica desarrollada en el Sprint 2 hacia la validación técnica de la visualización local de la señal ECG real, la mejora de la salida del firmware y la organización estructurada de las capturas reales obtenidas mediante el dispositivo físico.

Durante este sprint no se ha buscado realizar una validación clínica de la señal ECG ni desarrollar todavía la interfaz web de visualización. El trabajo se ha centrado en comprobar que el dispositivo permite observar una señal en tiempo real mediante herramientas locales, separar correctamente los logs de las muestras, capturar datos reales desde MQTT y almacenarlos en un formato adecuado para análisis posterior.

El objetivo principal ha sido construir un flujo técnico funcional que permita:

* visualizar la señal ECG real mediante Arduino Serial Plotter;
* mantener la salida serie limpia, sin mezclar logs con muestras;
* reducir la frecuencia de los mensajes de estado del firmware;
* mantener la adquisición aunque existan problemas de conexión MQTT;
* organizar capturas reales en una estructura diferenciada dentro del proyecto;
* generar un CSV estructurado a partir de mensajes MQTT;
* generar metadatos asociados a cada sesión de captura;
* diferenciar claramente los datos reales continuos del dataset público Kaggle/MIT-BIH;
* documentar las limitaciones técnicas observadas en la señal capturada.

Esta fase constituye un paso intermedio entre la integración inicial del dispositivo físico y futuras tareas de análisis de señal, visualización web en tiempo real, filtrado, segmentación o integración con modelos de aprendizaje automático.

## Alcance real del sprint

El Sprint 3 se ha centrado en la validación técnica del flujo de adquisición real y en la preparación de una base ordenada para capturas experimentales.

El alcance real del Sprint 3 ha incluido:

* adaptación del firmware para permitir una salida limpia hacia Arduino Serial Plotter;
* separación entre muestras ECG y logs de estado;
* reducción de mensajes de estado periódicos del firmware;
* comprobación de que la adquisición continúa aunque MQTT no esté disponible;
* prueba de visualización real con electrodos colocados;
* documentación de la prueba de visualización en Serial Plotter;
* creación de una estructura específica para capturas reales en `ml/data/real/`;
* organización de datos reales por sujeto anonimizado y sesión;
* generación automática de captura bruta, CSV estructurado y metadatos JSON;
* creación de scripts auxiliares para capturar y eliminar sesiones reales;
* validación de carga del CSV con `pandas`;
* documentación de las diferencias entre datos reales y dataset Kaggle/MIT-BIH;
* elaboración de un diagrama de apoyo del flujo del dispositivo ECG;
* documentación del cierre del sprint.

Quedan fuera del alcance de este sprint:

* validación clínica de la señal ECG;
* diagnóstico médico o interpretación clínica de los registros;
* clasificación automática de arritmias en tiempo real;
* integración con los modelos entrenados en el Sprint 1;
* detección automática de complejos QRS;
* segmentación de latidos;
* filtrado digital avanzado;
* visualización web en tiempo real;
* almacenamiento definitivo en InfluxDB;
* integración completa con backend;
* publicación eficiente por bloques de muestras;
* lectura simultánea de varias derivaciones;
* confirmación definitiva de `Lead I` o `Lead II`;
* uso de capturas reales para entrenamiento de modelos.

## Issues realizadas

Durante el Sprint 3 se han completado las siguientes issues:

| Issue | Título                                                                           | Estado               | Resultado principal                                                                                                            |
| ----: | -------------------------------------------------------------------------------- | -------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
|   #46 | Adaptar firmware para visualización limpia de la señal ECG en Serial Plotter     | Completada           | Se configuró la salida serie para mostrar únicamente valores numéricos de la señal ECG, evitando mezclar logs con la gráfica.  |
|   #47 | Reducir logs del firmware y separar estado de las muestras ECG                   | Completada           | Se redujeron los logs de estado y se separó la salida de depuración respecto a las muestras ECG utilizadas por Serial Plotter. |
|   #48 | Realizar prueba de visualización de señal ECG real con Arduino Serial Plotter    | Completada           | Se realizó una prueba real con electrodos colocados y se documentó la visualización obtenida.                                  |
|   #49 | Organizar almacenamiento de capturas reales ECG y generar CSV estructurado       | Completada           | Se creó una estructura en `ml/data/real/` y scripts para generar TXT, CSV y JSON por sujeto y sesión.                          |
|   #50 | Documentar diferencias entre datos ECG reales continuos y dataset Kaggle/MIT-BIH | Completada           | Se documentó por qué las capturas reales no son equivalentes al dataset público usado en el Sprint 1.                          |
|   #51 | Crear diagrama de funcionamiento del dispositivo ECG                             | Realizada como apoyo | Se elaboró un diagrama de apoyo para representar el flujo de adquisición, visualización, transmisión y almacenamiento.         |
|   #53 | Documentar cierre del Sprint 3                                                   | Completada           | Se documenta el cierre del sprint mediante este archivo.                                                                       |

La tarea #52, relacionada con la implementación de una visualización OLED básica de la señal ECG, se ha movido al Product Backlog. Esta decisión evita ampliar el alcance del Sprint 3 con nuevas modificaciones de firmware cuando la visualización principal ya se ha validado mediante Arduino Serial Plotter.

## Issues pendientes o fuera de alcance

Durante el sprint se han mantenido fuera del alcance algunas tareas que se consideran relevantes para fases posteriores:

* mejora de la visualización OLED de la señal ECG;
* desarrollo de una visualización web en tiempo real;
* integración de las capturas reales con un backend;
* almacenamiento de muestras en una base de datos temporal;
* publicación de bloques de muestras MQTT;
* filtrado digital de la señal;
* detección de complejos QRS;
* cálculo automático de intervalos R-R;
* segmentación de señal en ventanas o latidos;
* confirmación de la derivación clínica registrada;
* entrenamiento de modelos con datos reales.

Estas tareas no se consideran bloqueantes para el Sprint 3, ya que antes era necesario validar la visualización local, la captura mediante MQTT y la organización de los datos reales.

## Estado del repositorio al cierre del sprint

Al cierre del Sprint 3, el repositorio incorpora documentación, scripts y estructura específica para trabajar con capturas reales del dispositivo físico:

```text
.
├── backend
├── docs
│   ├── architecture
│   │   ├── comunicacion_dispositivo_ecg.md
│   │   ├── formato_muestras_ecg.md
│   │   └── mqtt_mosquitto_pruebas.md
│   ├── data
│   │   └── diferencias_datos_ecg_reales_kaggle_mitbih.md
│   ├── hardware
│   │   └── dispositivo_ecg.md
│   ├── security
│   │   └── mqtt_tls_seguridad.md
│   ├── sprint
│   │   ├── planificacionSprint01.md
│   │   ├── planificacionSprint02.md
│   │   └── planificacionSprint03.md
│   └── tests
│       ├── assets
│       │   ├── serial_plotter_con_electrodos_intervalo_40ms_001.png
│       │   └── serial_plotter_sin_electrodos_001.png
│       ├── primera_captura_ecg_real_holter.md
│       ├── prueba_integrada_dispositivo_ecg_mqtt_tls.md
│       └── prueba_visualizacion_serial_plotter_ecg_real.md
├── firmware
│   └── ecg-device
│       ├── docs
│       │   └── tests
│       │       └── assets
│       ├── include
│       │   ├── README
│       │   ├── secrets.example.h
│       │   └── secrets.h
│       ├── lib
│       │   └── README
│       ├── platformio.ini
│       ├── README.md
│       ├── src
│       │   └── main.cpp
│       └── test
│           └── README
├── LICENSE
├── ml
│   ├── configs
│   ├── data
│   │   ├── processed
│   │   │   ├── mitbih_preparation_metadata.json
│   │   │   ├── mitbih_prepared_classic_ml.npz
│   │   │   ├── X_test_classic.csv
│   │   │   ├── X_train_classic.csv
│   │   │   ├── y_test_classic.csv
│   │   │   └── y_train_classic.csv
│   │   ├── raw
│   │   │   ├── mitbih_test.csv
│   │   │   └── mitbih_train.csv
│   │   └── real
│   │       ├── metadata
│   │       │   └── subject_001
│   │       │       └── session_001.json
│   │       ├── processed
│   │       │   └── subject_001
│   │       │       └── session_001
│   │       │           └── samples.csv
│   │       ├── raw
│   │       │   └── subject_001
│   │       │       └── session_001
│   │       │           └── captura_mqtt_original.txt
│   │       └── README.md
│   ├── models
│   │   └── baseline_classic_models
│   ├── notebooks
│   │   ├── 01_exploracion_dataset_ecg.ipynb
│   │   ├── 02_preparacion_datos_modelos_clasicos.ipynb
│   │   ├── 03_entrenamiento_modelos_clasicos_baseline.ipynb
│   │   └── 04_evaluacion_resultados_modelos_clasicos.ipynb
│   ├── outputs
│   ├── reports
│   ├── scripts
│   └── src
│       └── data
│           └── capture_mqtt_session.py
├── README.md
├── requirements.txt
├── scripts
│   ├── data
│   │   ├── capturar_sesion_ecg_real.sh
│   │   └── eliminar_sesion_ecg_real.sh
│   └── mqtt
│       └── actualizar_tls_broker_ip_actual.sh
└── TFG_JorgeLópezGómez.excalidraw
```

Las capturas reales generadas localmente en `ml/data/real/` no se suben al repositorio. Solo se versiona la estructura base, los scripts y la documentación. Esta decisión evita subir datos reales experimentales y mantiene separado el código de los datos capturados.

## Firmware y salida para Serial Plotter

Durante el Sprint 3 se adaptó el firmware para permitir una visualización más limpia de la señal en Arduino Serial Plotter.

El problema inicial era que la salida serie podía mezclar valores de señal con logs de WiFi, MQTT o mensajes de estado. Esto impedía utilizar correctamente Serial Plotter, ya que esta herramienta necesita recibir valores numéricos limpios para representar la gráfica.

La adaptación del firmware permitió:

* activar un modo específico para Serial Plotter;
* imprimir únicamente valores numéricos cuando se usa la visualización de señal;
* separar los logs de depuración respecto a la salida de muestras;
* reducir los mensajes de estado periódicos;
* mantener la adquisición aunque el broker MQTT no esté disponible;
* evitar que los reintentos de conexión bloqueen la lectura de la señal.

Esta mejora ha sido necesaria para validar la visualización local de la señal real antes de abordar una visualización web.

## Visualización de señal ECG real

La visualización principal del Sprint 3 se ha realizado mediante Arduino Serial Plotter.

El objetivo de esta prueba no ha sido obtener una señal clínicamente validada, sino comprobar si el dispositivo permite observar una señal ECG real en forma de gráfica y si se distinguen ciclos repetitivos o posibles intervalos R-R.

La prueba se realizó con el cable de tres electrodos `R`, `L` y `F` colocado sobre el torso. La colocación utilizada fue experimental:

| Electrodo | Colocación utilizada                                |
| --------- | --------------------------------------------------- |
| `R`       | Parte superior derecha del pecho                    |
| `L`       | Parte superior izquierda del pecho                  |
| `F`       | Abdomen inferior izquierdo / costado bajo izquierdo |

Durante las pruebas se intentó reducir el ruido manteniendo el cuerpo quieto, evitando tocar cables o la placa y observando la señal durante varios segundos.

La prueba permitió comprobar que:

* Serial Plotter recibe valores numéricos limpios;
* la señal cambia al colocar los electrodos;
* se observan patrones repetitivos parciales;
* la señal no presenta todavía una morfología ECG clara comparable a la de un equipo clínico;
* los posibles intervalos R-R no se distinguen con claridad suficiente.

La documentación de esta prueba se encuentra en:

```text
docs/tests/prueba_visualizacion_serial_plotter_ecg_real.md
```

Las capturas asociadas se almacenan en:

```text
docs/tests/assets/
```

## Captura y almacenamiento de datos reales

Durante el Sprint 3 se creó una estructura específica para almacenar capturas reales del dispositivo físico:

```text
ml/data/real/
├── raw/
├── processed/
└── metadata/
```

Esta estructura permite separar claramente los datos reales continuos del dispositivo respecto a los datos públicos ya preparados del dataset Kaggle/MIT-BIH.

La organización se realiza por sujeto anonimizado y sesión:

```text
ml/data/real/
├── raw/
│   └── subject_001/
│       └── session_001/
│           └── captura_mqtt_original.txt
├── processed/
│   └── subject_001/
│       └── session_001/
│           └── samples.csv
└── metadata/
    └── subject_001/
        └── session_001.json
```

Cada captura genera tres elementos principales:

| Archivo                     | Descripción                                                               |
| --------------------------- | ------------------------------------------------------------------------- |
| `captura_mqtt_original.txt` | Captura bruta de los mensajes MQTT recibidos durante la sesión.           |
| `samples.csv`               | CSV estructurado con las muestras publicadas y sus metadatos principales. |
| `session_XXX.json`          | Metadatos de la sesión de captura.                                        |

La captura se realiza mediante el script:

```text
ml/src/data/capture_mqtt_session.py
```

Para facilitar su uso se añadió un lanzador:

```bash
./scripts/data/capturar_sesion_ecg_real.sh subject_001 30
```

Este comando crea automáticamente una nueva sesión para el sujeto indicado. Si se ejecuta varias veces para `subject_001`, no se sobrescriben las sesiones anteriores, sino que se generan carpetas incrementales:

```text
subject_001/session_001
subject_001/session_002
subject_001/session_003
```

También se añadió un script para eliminar sesiones o sujetos completos en caso de error o necesidad de limpieza:

```bash
./scripts/data/eliminar_sesion_ecg_real.sh subject_001 session_001
./scripts/data/eliminar_sesion_ecg_real.sh subject_001 --all
```

Esta organización facilita trabajar con varias pruebas o varios sujetos anonimizados sin mezclar capturas ni sobrescribir datos previos.

## Validación de captura MQTT y CSV

Se realizó una prueba real de captura de 30 segundos con el dispositivo ECG publicando muestras mediante MQTT sobre TLS.

El resultado obtenido fue:

| Métrica               |       Resultado |
| --------------------- | --------------: |
| Duración solicitada   |            30 s |
| Líneas recibidas      |             298 |
| Mensajes válidos      |             298 |
| Líneas ignoradas      |               0 |
| Validación con pandas |        Correcta |
| Formatos generados    | TXT, CSV y JSON |

El CSV generado contiene las columnas previstas:

```text
device_id
session_id
subject_id
protocol
source
lead
sample_index
time_ms
time_s
acquisition_sampling_rate_hz
publish_interval_ms
value
topic
```

El resultado es coherente con la configuración actual del firmware, donde la adquisición interna se configura en torno a 100 Hz, pero la publicación MQTT se realiza con un intervalo mayor. Por tanto, el CSV recoge las muestras publicadas mediante MQTT, no necesariamente todas las lecturas internas de `A0`.

La prueba confirma que el flujo:

```text
MQTT → captura bruta → CSV estructurado → metadatos JSON
```

funciona correctamente.

## Diferencias entre datos reales y Kaggle/MIT-BIH

Durante el Sprint 3 se documentó la diferencia entre los datos públicos utilizados en el Sprint 1 y las capturas reales obtenidas mediante el dispositivo físico.

El dataset Kaggle/MIT-BIH utilizado en el Sprint 1 contiene latidos ECG ya segmentados, normalizados y asociados a una clase. En cambio, las capturas reales del dispositivo físico son señales continuas, experimentales, no segmentadas y sin etiquetas clínicas.

La separación de datos queda definida de la siguiente forma:

```text
ml/data/raw/        → datos públicos originales de Kaggle/MIT-BIH
ml/data/processed/  → datos públicos preparados para modelos clásicos
ml/data/real/       → capturas reales obtenidas con el dispositivo físico
```

La documentación se encuentra en:

```text
docs/data/diferencias_datos_ecg_reales_kaggle_mitbih.md
```

Esta diferenciación es importante porque evita asumir que una captura continua real puede utilizarse directamente como entrada equivalente a los latidos ya preparados del dataset público.

## Diagrama de funcionamiento del dispositivo

Durante el sprint se elaboró un diagrama de funcionamiento del dispositivo ECG y del flujo de datos, representando las fases de adquisición, visualización, comunicación y almacenamiento.

El diagrama resume el flujo:

```text
Electrodos
→ Sensor ECG
→ Entrada A0
→ ESP8266
→ Visualización local / MQTT
→ Broker Mosquitto
→ Captura TXT, CSV y JSON
```

Este recurso se ha planteado como apoyo para la memoria y la presentación del TFG. No se considera un elemento obligatorio del repositorio si se mantiene como material auxiliar externo, aunque podría incorporarse posteriormente en `docs/architecture/assets/` si se decide versionarlo.

## Gestión de credenciales y datos reales

Se mantiene la decisión de no subir al repositorio credenciales reales ni capturas reales generadas localmente.

El archivo real de credenciales del firmware continúa fuera del control de versiones:

```text
firmware/ecg-device/include/secrets.h
```

En el repositorio se conserva únicamente la plantilla:

```text
firmware/ecg-device/include/secrets.example.h
```

Las capturas reales generadas en:

```text
ml/data/real/raw/
ml/data/real/processed/
ml/data/real/metadata/
```

también se mantienen fuera del control de versiones, ya que pueden contener datos experimentales de señal ECG.

## Problemas o limitaciones detectadas

Durante el Sprint 3 se han identificado las siguientes limitaciones:

1. **La señal visualizada no tiene calidad clínica.**
   La señal obtenida permite validar adquisición y visualización técnica, pero no presenta una morfología ECG limpia comparable a la de un equipo clínico.

2. **Los intervalos R-R no se distinguen con total claridad.**
   Se observan ciertos patrones repetitivos, pero no se puede afirmar que los intervalos R-R estén identificados de forma fiable.

3. **La calidad de la señal depende de la colocación de electrodos.**
   Pequeños cambios en la posición o contacto de los electrodos modifican la gráfica observada.

4. **La derivación continúa como `unknown`.**
   Aunque se trabaja con un cable de tres electrodos `R`, `L` y `F`, no se ha validado todavía una correspondencia clínica definitiva con `Lead I`, `Lead II` u otra derivación concreta.

5. **Las capturas reales no están segmentadas.**
   El CSV generado contiene muestras publicadas por MQTT, no latidos segmentados.

6. **No existen etiquetas clínicas asociadas.**
   Las capturas reales no se pueden usar directamente para entrenamiento supervisado.

7. **No se aplica filtrado digital avanzado.**
   La señal visualizada corresponde a valores procedentes de la lectura analógica, sin un pipeline completo de limpieza y segmentación.

8. **Arduino Serial Plotter tiene capacidad limitada de análisis.**
   Es útil para observar la señal de forma rápida, pero no sustituye a una herramienta de análisis específica.

9. **La publicación MQTT no representa necesariamente todas las lecturas internas.**
   El firmware distingue entre frecuencia de adquisición e intervalo de publicación, por lo que el CSV contiene muestras publicadas.

10. **No se desarrolla todavía visualización web.**
    La visualización web se mantiene para fases posteriores del TFG.

## Problemas técnicos encontrados

Durante el Sprint 3 se detectaron y gestionaron varios problemas técnicos relevantes.

### Mezcla de logs y muestras

La salida serie inicial no era adecuada para Serial Plotter si se mezclaban valores de señal con mensajes de depuración. Para corregirlo, se separó el modo de visualización de señal respecto a los logs de estado.

### Comportamiento ante caída de MQTT

Se revisó el comportamiento del firmware para evitar que la ausencia del broker MQTT bloqueara la adquisición o la salida por Serial Plotter. La adquisición debe continuar aunque la conexión MQTT no esté disponible.

### Cambio de IP del broker

El uso de un hotspot móvil implica que la IP del broker puede cambiar. Esto afecta tanto a la configuración del dispositivo como a los certificados TLS y a la validación mediante fingerprint.

Para mitigar este problema se dispone de un script auxiliar:

```text
scripts/mqtt/actualizar_tls_broker_ip_actual.sh
```

que ayuda a actualizar la configuración TLS asociada a la IP actual del broker.

### Diferencia entre adquisición y publicación

Se comprobó que es necesario distinguir entre la frecuencia interna de adquisición y la frecuencia efectiva de publicación MQTT. Esta diferencia se documenta mediante los campos:

```json
"acquisition_sampling_rate_hz": 100,
"publish_interval_ms": 100
```

### Gestión de sesiones vacías

Durante las pruebas del script de captura se generaron sesiones sin mensajes válidos al ejecutar la captura sin el dispositivo encendido. Para resolverlo, se incorporó un script de eliminación de sesiones y sujetos anonimizados.

## Decisiones técnicas tomadas

Durante el sprint se han tomado las siguientes decisiones:

| Decisión                                                             | Justificación                                                          |
| -------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| Usar Arduino Serial Plotter como visualización principal del sprint  | Permite validar la señal sin desarrollar todavía una web.              |
| Mantener la OLED como elemento auxiliar                              | Evita ampliar el alcance con una visualización redundante en firmware. |
| Separar logs y muestras en la salida serie                           | Serial Plotter necesita valores numéricos limpios.                     |
| Reducir logs de estado                                               | Mejora la legibilidad y evita interferencias durante pruebas.          |
| Mantener MQTT sobre TLS                                              | Conserva la seguridad incorporada en el Sprint 2.                      |
| Organizar capturas reales en `ml/data/real/`                         | Evita mezclar datos reales continuos con datos públicos preparados.    |
| Usar `subject_id` y `session_id`                                     | Permite organizar capturas sin usar datos personales.                  |
| Generar TXT, CSV y JSON por sesión                                   | Conserva la captura bruta, estructura los datos y registra metadatos.  |
| No versionar capturas reales                                         | Evita subir datos experimentales de señal ECG.                         |
| Documentar que los datos reales no son equivalentes a Kaggle/MIT-BIH | Evita interpretaciones incorrectas en fases posteriores.               |
| Posponer #52 al Product Backlog                                      | Controla el alcance del sprint y evita modificar más firmware.         |
| No utilizar datos reales para entrenamiento en este sprint           | Las capturas aún no están filtradas, segmentadas ni etiquetadas.       |

## Documentación generada

Durante el Sprint 3 se han generado o actualizado los siguientes documentos y recursos:

| Documento o recurso                                                      | Finalidad                                                              |
| ------------------------------------------------------------------------ | ---------------------------------------------------------------------- |
| `docs/tests/prueba_visualizacion_serial_plotter_ecg_real.md`             | Documenta la prueba de visualización de señal real con Serial Plotter. |
| `docs/tests/assets/serial_plotter_sin_electrodos_001.png`                | Evidencia de visualización sin electrodos colocados.                   |
| `docs/tests/assets/serial_plotter_con_electrodos_intervalo_40ms_001.png` | Evidencia de visualización con electrodos colocados.                   |
| `ml/data/real/README.md`                                                 | Explica la estructura y uso de las capturas reales.                    |
| `ml/src/data/capture_mqtt_session.py`                                    | Script para capturar sesiones MQTT y generar TXT, CSV y JSON.          |
| `scripts/data/capturar_sesion_ecg_real.sh`                               | Lanzador para capturar sesiones de forma sencilla.                     |
| `scripts/data/eliminar_sesion_ecg_real.sh`                               | Script para eliminar sesiones o sujetos anonimizados.                  |
| `docs/data/diferencias_datos_ecg_reales_kaggle_mitbih.md`                | Documenta las diferencias entre datos reales y dataset público.        |
| `docs/sprint/planificacionSprint03.md`                                   | Documenta el cierre y resultados del Sprint 3.                         |

## Criterios de aceptación

Los criterios de aceptación del Sprint 3 se consideran cumplidos para las tareas incluidas en su alcance:

| Criterio                                                               | Estado   |
| ---------------------------------------------------------------------- | -------- |
| La salida serie puede mostrar únicamente valores numéricos de la señal | Cumplido |
| Serial Plotter permite visualizar la señal del dispositivo             | Cumplido |
| Se realiza una prueba real con electrodos colocados                    | Cumplido |
| Se guardan capturas de pantalla como evidencia                         | Cumplido |
| Se documenta la prueba de visualización                                | Cumplido |
| Se separan logs de estado y muestras ECG                               | Cumplido |
| La adquisición no queda bloqueada por problemas MQTT                   | Cumplido |
| Existe una estructura `ml/data/real/` para capturas reales             | Cumplido |
| Las capturas reales se organizan por sujeto y sesión                   | Cumplido |
| Se genera captura bruta en TXT                                         | Cumplido |
| Se genera CSV estructurado                                             | Cumplido |
| Se genera JSON de metadatos                                            | Cumplido |
| El CSV se puede cargar con `pandas`                                    | Cumplido |
| Se documenta la diferencia entre datos reales y Kaggle/MIT-BIH         | Cumplido |
| No se entrenan modelos con capturas reales en este sprint              | Cumplido |
| No se desarrolla todavía una visualización web                         | Cumplido |
| La mejora OLED queda fuera del sprint y se mantiene en Product Backlog | Cumplido |

## Retrospectiva

### Qué ha ido bien

* Se ha conseguido visualizar la señal real del dispositivo en Arduino Serial Plotter.
* La salida serie se ha mantenido limpia, sin logs mezclados con las muestras.
* Se ha validado una captura real mediante MQTT con 298 mensajes válidos.
* Se ha automatizado la generación de TXT, CSV y JSON de metadatos.
* La estructura `ml/data/real/` permite separar correctamente los datos reales del dataset público.
* Se han añadido scripts para capturar y eliminar sesiones de forma controlada.
* Se ha documentado la diferencia entre señales reales continuas y latidos segmentados.
* Se ha mantenido el alcance del sprint sin introducir todavía la visualización web.
* Se han identificado claramente las limitaciones actuales de la señal capturada.

### Qué ha costado más

* Obtener una señal visualmente clara en Serial Plotter.
* Interpretar si los patrones observados podían corresponder a ciclos ECG reales.
* Ajustar la colocación de electrodos para mejorar la señal.
* Diferenciar entre validación técnica y validación clínica.
* Evitar que la salida serie del firmware mezclase valores de señal y logs.
* Gestionar sesiones de captura sin depender de comandos largos o manuales.
* Mantener separados los datos reales del dispositivo y el dataset público.
* Gestionar el impacto de cambios de IP en la comunicación MQTT/TLS.

### Qué se puede mejorar

* Mejorar la estabilidad de la señal capturada.
* Estudiar con mayor detalle la colocación de electrodos.
* Confirmar la derivación o canal real registrado.
* Capturar sesiones más largas y compararlas.
* Incorporar filtrado básico de señal.
* Analizar posibles complejos QRS e intervalos R-R.
* Evaluar publicación MQTT por bloques de muestras.
* Preparar una visualización web en tiempo real.
* Retomar la visualización OLED básica si aporta valor en un sprint posterior.

## Conclusiones del sprint

El Sprint 3 ha permitido consolidar un flujo técnico funcional para trabajar con señal ECG real obtenida mediante el dispositivo físico del TFG.

Se ha validado la visualización local mediante Arduino Serial Plotter, se ha separado correctamente la salida de muestras respecto a los logs del firmware, se ha mantenido la transmisión mediante MQTT sobre TLS y se ha creado una estructura organizada para almacenar capturas reales como TXT, CSV y metadatos JSON.

Aunque la señal capturada todavía presenta limitaciones y no puede considerarse clínicamente validada, el sprint cumple su objetivo principal: demostrar que el sistema puede adquirir, visualizar, transmitir y almacenar señal ECG real de forma controlada.

Además, el sprint deja documentadas las diferencias entre los datos públicos Kaggle/MIT-BIH y las capturas reales continuas del dispositivo. Esta separación será fundamental para las fases posteriores del TFG, en las que será necesario estudiar filtrado, segmentación, detección de patrones y visualización web en tiempo real.