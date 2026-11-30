# Capturas reales ECG

Este directorio organiza las capturas reales de señal ECG obtenidas con el dispositivo físico del proyecto.

Los datos reales se mantienen separados de los datos públicos utilizados en el Sprint 01 (`ml/data/raw/` y `ml/data/processed/`), ya que tienen una naturaleza diferente: proceden del dispositivo ECG, son señales continuas capturadas mediante MQTT y no están segmentadas ni preparadas como el dataset de Kaggle/MIT-BIH.

## Estructura

Las capturas reales se organizan por sujeto anonimizado y sesión:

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

Cada sujeto se identifica mediante un código anónimo, por ejemplo:

```text
subject_001
subject_002
subject_003
```

Cada sesión se numera de forma incremental dentro de cada sujeto:

```text
session_001
session_002
session_003
```

Esta organización permite almacenar varias capturas de un mismo sujeto y facilita la eliminación completa de los datos asociados a un sujeto concreto si fuera necesario.

## Archivos generados por sesión

Cada captura genera tres elementos principales:

| Archivo                     | Descripción                                                                                                                 |
| --------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| `captura_mqtt_original.txt` | Captura bruta de los mensajes MQTT recibidos durante la sesión.                                                             |
| `samples.csv`               | CSV estructurado con las muestras y metadatos principales de cada mensaje.                                                  |
| `session_XXX.json`          | Metadatos de la sesión: sujeto, sesión, topic, duración, número de mensajes recibidos, rango de muestras y rutas generadas. |

La captura bruta se conserva como evidencia técnica de los mensajes recibidos. El CSV se utiliza como formato estructurado para análisis posterior.

## Columnas del CSV

El archivo `samples.csv` contiene las siguientes columnas:

| Columna                        | Descripción                                              |
| ------------------------------ | -------------------------------------------------------- |
| `device_id`                    | Identificador del dispositivo.                           |
| `session_id`                   | Identificador de la sesión.                              |
| `subject_id`                   | Identificador anonimizado del sujeto.                    |
| `protocol`                     | Protocolo de comunicación utilizado.                     |
| `source`                       | Fuente de adquisición de la señal.                       |
| `lead`                         | Derivación indicada por el firmware.                     |
| `sample_index`                 | Índice incremental de muestra.                           |
| `time_ms`                      | Tiempo de la muestra en milisegundos.                    |
| `time_s`                       | Tiempo de la muestra en segundos.                        |
| `acquisition_sampling_rate_hz` | Frecuencia de adquisición configurada en el dispositivo. |
| `publish_interval_ms`          | Intervalo de publicación MQTT configurado.               |
| `value`                        | Valor analógico leído en A0.                             |
| `topic`                        | Topic MQTT desde el que se recibió la muestra.           |

Cada fila del CSV representa un mensaje MQTT recibido. En la configuración actual, el dispositivo adquiere internamente la señal a una frecuencia aproximada de 100 Hz, pero publica muestras por MQTT con el intervalo configurado en el firmware. Por tanto, el número de filas del CSV depende del intervalo de publicación MQTT, no únicamente de la frecuencia interna de adquisición.

## Capturar una sesión

La captura de sesiones reales se realiza mediante el script:

```text
ml/src/data/capture_mqtt_session.py
```

También se proporciona un lanzador para simplificar su uso:

```text
scripts/data/capturar_sesion_ecg_real.sh
```

Ejemplo de captura de 30 segundos para `subject_001`:

```bash
./scripts/data/capturar_sesion_ecg_real.sh subject_001 30
```

Si es la primera captura de ese sujeto, se generará automáticamente:

```text
ml/data/real/raw/subject_001/session_001/captura_mqtt_original.txt
ml/data/real/processed/subject_001/session_001/samples.csv
ml/data/real/metadata/subject_001/session_001.json
```

## Capturar desde el dashboard web

El visor web tambien puede iniciar y finalizar una captura local desde el panel `Guardado local`.

En este flujo:

1. El dispositivo publica muestras MQTT.
2. El backend recibe las muestras.
3. El frontend muestra la señal por WebSocket.
4. Si hay una captura activa, el backend guarda simultáneamente `raw`, `samples.csv` y `metadata`.

El navegador no escribe directamente en disco. La escritura se realiza en el backend mediante endpoints locales:

```text
POST   /api/captures/start
POST   /api/captures/stop
GET    /api/captures
DELETE /api/captures/subjects/<subject_id>/sessions/<session_id>
DELETE /api/captures/subjects/<subject_id>
```

Si se inicia una captura sin indicar `session_id`, el backend genera automáticamente la siguiente sesión disponible para el sujeto indicado.

También es posible usar el mismo identificador de sesión para varios sujetos, siempre que cada sujeto tenga su propio directorio:

```text
subject_001/session_prueba_01
subject_002/session_prueba_01
subject_003/session_prueba_01
```

Esto puede ser util si varias capturas pertenecen a una misma jornada o protocolo de prueba.

No introducir nombres, DNI, números de historia clínica ni ningún dato personal. Usar siempre identificadores anonimizados.

## Comportamiento al repetir una captura

Si se ejecuta varias veces el comando de captura para el mismo sujeto, no se sobrescriben las sesiones anteriores. El script busca la siguiente sesión disponible y crea una nueva carpeta de sesión.

Por ejemplo, la primera ejecución para `subject_001` crea:

```text
subject_001/session_001
```

Una segunda ejecución para el mismo sujeto crea:

```text
subject_001/session_002
```

Y una tercera ejecución crea:

```text
subject_001/session_003
```

De esta forma, cada captura queda almacenada de forma independiente y se evita sobrescribir datos previos por error.

Ejemplo:

```bash
./scripts/data/capturar_sesion_ecg_real.sh subject_001 30
./scripts/data/capturar_sesion_ecg_real.sh subject_001 30
```

Resultado esperado:

```text
ml/data/real/raw/subject_001/session_001/
ml/data/real/raw/subject_001/session_002/

ml/data/real/processed/subject_001/session_001/
ml/data/real/processed/subject_001/session_002/

ml/data/real/metadata/subject_001/session_001.json
ml/data/real/metadata/subject_001/session_002.json
```

Para capturar datos de otro sujeto:

```bash
./scripts/data/capturar_sesion_ecg_real.sh subject_002 30
```

En ese caso, se generará la primera sesión disponible para `subject_002`, empezando por `session_001`.

## Flujo recomendado de captura

1. Encender el broker MQTT.
2. Encender el dispositivo ECG.
3. Comprobar que el dispositivo publica muestras en el topic configurado.
4. Abrir Arduino Serial Plotter para observar la señal en tiempo real.
5. Ejecutar el script de captura en otra terminal.
6. Revisar los archivos generados en `ml/data/real/`.

Este flujo permite visualizar la señal localmente y almacenar simultáneamente la captura real para análisis posterior.

## Comprobar una captura

Para revisar la estructura generada:

```bash
tree ml/data/real
```

Para comprobar que el CSV puede cargarse correctamente:

```bash
python - <<'PY'
import pandas as pd

df = pd.read_csv("ml/data/real/processed/subject_001/session_001/samples.csv")
print(df.head())
print(df.info())
PY
```

También puede revisarse un resumen básico de la captura con:

```bash
python - <<'PY'
import pandas as pd

df = pd.read_csv("ml/data/real/processed/subject_001/session_001/samples.csv")

print("Filas:", len(df))
print("Columnas:", list(df.columns))
print(df[["sample_index", "time_ms", "time_s", "value"]].describe())
PY
```

## Eliminar una sesión

Si una sesión se ha generado por error o la captura no es válida, puede eliminarse con:

```bash
./scripts/data/eliminar_sesion_ecg_real.sh subject_001 session_001
```

El script muestra las rutas afectadas y solicita confirmación antes de borrar.

La misma operación puede hacerse desde el dashboard web seleccionando la captura y pulsando `Eliminar sesión`.

## Eliminar un sujeto completo

Para eliminar todas las sesiones asociadas a un sujeto anonimizado:

```bash
./scripts/data/eliminar_sesion_ecg_real.sh subject_001 --all
```

Esto elimina los datos del sujeto en:

```text
ml/data/real/raw/subject_001/
ml/data/real/processed/subject_001/
ml/data/real/metadata/subject_001/
```

La misma operación puede hacerse desde el dashboard web seleccionando cualquier sesión del sujeto y pulsando `Eliminar sujeto`.

## Relación con el análisis posterior

Las capturas reales almacenadas en este directorio no se utilizan todavía para entrenar modelos en este sprint.

Su objetivo principal es:

* comprobar la recepción de muestras reales mediante MQTT;
* conservar la captura bruta recibida;
* generar un CSV estructurado;
* separar datos reales y datos públicos;
* preparar el proyecto para análisis, segmentación, visualización web y clasificación experimental en fases posteriores.

## Nota sobre los datos

Las capturas reales tienen carácter experimental y técnico. No deben interpretarse como registros clínicos ni utilizarse con finalidad diagnóstica.
