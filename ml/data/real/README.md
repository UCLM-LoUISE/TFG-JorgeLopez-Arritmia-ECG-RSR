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

Si se repite la captura para el mismo sujeto, se generará la siguiente sesión disponible:

```text
subject_001/session_002
```

Para capturar datos de otro sujeto:

```bash
./scripts/data/capturar_sesion_ecg_real.sh subject_002 30
```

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

## Eliminar una sesión

Si una sesión se ha generado por error o la captura no es válida, puede eliminarse con:

```bash
./scripts/data/eliminar_sesion_ecg_real.sh subject_001 session_001
```

El script muestra las rutas afectadas y solicita confirmación antes de borrar.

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