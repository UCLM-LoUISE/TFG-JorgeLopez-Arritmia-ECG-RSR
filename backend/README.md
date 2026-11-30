# Backend ECG

Backend del TFG encargado de recibir señal ECG desde MQTT, normalizar los mensajes, reenviarlos al frontend mediante WebSocket y gestionar capturas experimentales almacenadas localmente.

Este componente forma parte de la plataforma desarrollada para el TFG **Detección y clasificación de ritmos cardíacos en señales ECG mediante aprendizaje automático y desarrollo de una plataforma web interactiva**.

El sistema tiene carácter experimental y no diagnóstico.

## Objetivo

El backend actúa como puente entre el broker MQTT y la interfaz web React/Vite.

La cadena actualmente implementada es:

```text
Dispositivo ECG
    ↓
MQTT sobre TLS
    ↓
Mosquitto
    ↓
Backend Node.js
    ↓
WebSocket
    ↓
Frontend React/Vite
```

El navegador no se conecta directamente al broker MQTT y no necesita conocer las credenciales utilizadas por el dispositivo.

Además, el backend permite almacenar capturas experimentales bajo `ml/data/real/` para replay, análisis técnico y generación de evidencias.

Actualmente no realiza inferencia mediante modelos de Machine Learning.

## Dirección confirmada tras la tutoría del 06/10/2026

El estado actual es recepción de adquisición real, transporte y almacenamiento de capturas RAW; Replay CSV se ejecuta en el frontend. La arquitectura futura contempla **dos fuentes principales de Replay**: capturas propias y registros reales de MIT-BIH, con identidad, reloj, canal y unidades explícitos. El ECG sintético será un recurso de desarrollo, entrenamiento/augmentación y pruebas según justificación; su reproducción en Replay es opcional.

Se requiere filtro visual OFF/ON sin sobrescribir RAW ni alterar la receta del predictor. La web incorporará FC estimada y zonas visuales de 50–100 % de una FC máxima por justificar; HF > 200 lpm y LF < 25 lpm son extremos de FC independientes de las zonas. FN sigue pendiente. La ubicación del filtrado, cálculo de FC e inferencia no está decidida.

La IA con capturas propias requiere estudiar compatibilidad de dominio y un perfil de entrada documentado. Predicciones y futuros intervalos de alteración serán experimentales; la ausencia de ground truth impide atribuir normalidad o métricas clínicas supervisadas. Véanse las [decisiones post-tutoría](../docs/architecture/decisiones_post_tutoria_2026-10-06.md) y el [plan revisado de Sprint 08](../docs/sprint/planSprint08_post_tutoria.md).

## Papel dentro del TFG

Las capturas recibidas por este backend proceden de un dispositivo experimental formado por tres electrodos físicos y una única salida analógica adquirida mediante `A0`.

La señal se identifica como:

```text
source = A0
lead = unknown
```

La derivación concreta no está clínicamente confirmada.

Las capturas propias no disponen actualmente de ground truth clínico y no se utilizan para calcular métricas supervisadas como accuracy o F1 frente a un diagnóstico real.

Sus funciones actuales y la integración ya prevista incluyen:

- validar la comunicación extremo a extremo;
- almacenar y reproducir sesiones;
- visualizar señal experimental;
- estudiar continuidad, latencia y estabilidad;
- permitir posteriormente inferencia con modelos seleccionados.

## Estructura del backend

```text
backend/
├── .env.example
├── .gitignore
├── package.json
├── package-lock.json
├── README.md
└── src/
    ├── config/
    │   └── env.js
    ├── captures/
    │   └── captureStore.js
    ├── mqtt/
    │   └── mqttClient.js
    ├── utils/
    │   └── normalizeEcgMessage.js
    ├── websocket/
    │   └── websocketServer.js
    └── server.js
```

## Componentes principales

### `src/server.js`

Punto de entrada del backend.

Sus responsabilidades incluyen:

- iniciar el servidor HTTP con Express;
- crear el servidor WebSocket;
- inicializar el cliente MQTT;
- exponer endpoints de estado;
- exponer endpoints para gestionar capturas;
- coordinar el cierre ordenado del servicio.

### `src/config/env.js`

Centraliza la configuración cargada mediante variables de entorno.

Permite definir:

- puerto HTTP;
- ruta WebSocket;
- protocolo, host y puerto MQTT;
- usuario y contraseña MQTT;
- topic MQTT;
- certificado CA;
- validación TLS;
- directorio de capturas.

### `src/mqtt/mqttClient.js`

Implementa el cliente MQTT.

Sus responsabilidades incluyen:

- conectarse a Mosquitto mediante MQTT sobre TLS;
- suscribirse al topic configurado;
- recibir mensajes procedentes del dispositivo;
- normalizar los mensajes;
- reenviar las muestras al servidor WebSocket;
- entregar las muestras al módulo de capturas cuando existe una captura activa.

### `src/captures/captureStore.js`

Gestiona las capturas locales.

Permite:

- crear sesiones bajo `ml/data/real/`;
- conservar el mensaje MQTT bruto;
- generar `samples.csv`;
- generar metadatos JSON;
- listar sesiones;
- cargar capturas;
- eliminar sesiones;
- eliminar sujetos pseudónimos.

### `src/websocket/websocketServer.js`

Implementa el servidor WebSocket.

Sus responsabilidades incluyen:

- aceptar conexiones del frontend;
- enviar el estado inicial;
- retransmitir señal ECG;
- gestionar conexiones y desconexiones.

### `src/utils/normalizeEcgMessage.js`

Normaliza el contrato procedente de MQTT antes de enviarlo a otros componentes.

El backend mantiene una representación común para que el frontend pueda trabajar con señal recibida en directo y con capturas reproducidas.

## Configuración

Crear el archivo local de configuración a partir de la plantilla:

```bash
cp .env.example .env
```

Ejemplo:

```env
# Servidor backend
PORT=4000
WS_PATH=/ws/ecg

# MQTT
MQTT_PROTOCOL=mqtts
MQTT_HOST=127.0.0.1
MQTT_PORT=8883
MQTT_USERNAME=ecg_device
MQTT_PASSWORD=change_me
MQTT_TOPIC=ecg/devices/ecg_001/samples

# TLS
MQTT_CA_PATH=../mqtt-certs/ca.crt
MQTT_REJECT_UNAUTHORIZED=true

# Capturas
ECG_CAPTURE_ROOT=../ml/data/real
```

Las rutas concretas dependen del entorno local y deben ajustarse si los certificados o el repositorio se encuentran en otra ubicación.

El archivo `.env` contiene configuración sensible y no debe versionarse.

## Variables de entorno

| Variable | Descripción |
|---|---|
| `PORT` | Puerto HTTP del backend |
| `WS_PATH` | Ruta del WebSocket |
| `MQTT_PROTOCOL` | Protocolo MQTT; para TLS se utiliza `mqtts` |
| `MQTT_HOST` | Host o IP del broker |
| `MQTT_PORT` | Puerto MQTT; normalmente `8883` con TLS |
| `MQTT_USERNAME` | Usuario MQTT |
| `MQTT_PASSWORD` | Contraseña MQTT |
| `MQTT_TOPIC` | Topic de muestras ECG |
| `MQTT_CA_PATH` | Ruta local al certificado CA |
| `MQTT_REJECT_UNAUTHORIZED` | Control de validación del certificado TLS |
| `ECG_CAPTURE_ROOT` | Directorio donde se almacenan las capturas |

Durante las pruebas normales:

```text
MQTT_REJECT_UNAUTHORIZED=true
```

## Instalación

Desde `backend/`:

```bash
npm install
```

Si ya existe `package-lock.json` y se desea una instalación reproducible:

```bash
npm ci
```

## Ejecución

Modo normal:

```bash
npm start
```

Modo desarrollo:

```bash
npm run dev
```

Salida esperada:

```text
[backend] Backend ECG iniciado.
[backend] HTTP: http://localhost:4000
[backend] WebSocket: ws://localhost:4000/ws/ecg
[mqtt] Broker: mqtts://<BROKER>:8883
[mqtt] Topic: ecg/devices/ecg_001/samples
```

Cuando la conexión MQTT está disponible:

```text
[mqtt] Conectado al broker MQTT.
[mqtt] Suscrito al topic: ecg/devices/ecg_001/samples
```

## Relación con el hotspot móvil

Durante las pruebas, la IP del portátil puede cambiar al reconectar el hotspot.

El ESP8266 necesita utilizar una dirección accesible desde la red WiFi.

El backend, cuando Mosquitto se ejecuta en el mismo portátil, puede conectarse localmente mediante:

```text
127.0.0.1:8883
```

El repositorio incluye el script:

```text
scripts/mqtt/actualizar_tls_broker_ip_actual.sh
```

que facilita la actualización de la configuración TLS cuando cambia la IP utilizada por el broker.

Después de modificar certificados o fingerprint puede ser necesario recompilar y volver a cargar el firmware.

## Endpoints disponibles

### Comprobación general

```text
GET http://localhost:4000/
```

Ejemplo:

```json
{
  "service": "ecg-backend",
  "status": "ok",
  "websocket_path": "/ws/ecg",
  "mqtt_topic": "ecg/devices/ecg_001/samples"
}
```

### Estado del backend

```text
GET http://localhost:4000/health
```

Este endpoint permite consultar:

- estado del backend;
- estado MQTT;
- último mensaje recibido;
- errores MQTT;
- clientes WebSocket conectados;
- estado de las capturas.

Ejemplo conceptual:

```json
{
  "status": "ok",
  "mqtt": {
    "connected": true,
    "host": "127.0.0.1",
    "port": 8883,
    "topic": "ecg/devices/ecg_001/samples",
    "last_message_at": "2026-06-30T10:00:00.000Z",
    "last_error": null
  },
  "websocket": {
    "path": "/ws/ecg",
    "clients": 1
  },
  "captures": {
    "output_root": "/ruta/al/repositorio/ml/data/real",
    "active_capture": null
  }
}
```

## Capturas experimentales

El backend puede almacenar la señal recibida en:

```text
ml/data/real/
├── raw/<subject_id>/<session_id>/captura_mqtt_original.txt
├── processed/<subject_id>/<session_id>/samples.csv
└── metadata/<subject_id>/<session_id>.json
```

El navegador no escribe directamente en disco.

Cuando existe una captura activa, el backend:

1. recibe la muestra mediante MQTT;
2. conserva el mensaje bruto;
3. normaliza el contenido;
4. genera el CSV estructurado;
5. actualiza los metadatos de sesión.

### Iniciar una captura

```bash
curl -X POST http://localhost:4000/api/captures/start \
  -H "Content-Type: application/json" \
  -d '{"subject_id":"subject_001"}'
```

Si no se especifica `session_id`, el backend puede generar la siguiente sesión disponible.

### Detener la captura

```bash
curl -X POST http://localhost:4000/api/captures/stop
```

### Listar capturas

```bash
curl http://localhost:4000/api/captures
```

### Eliminar una sesión

```bash
curl -X DELETE \
  http://localhost:4000/api/captures/subjects/subject_001/sessions/session_001 \
  -H "Content-Type: application/json" \
  -d '{"confirm":"ELIMINAR"}'
```

### Eliminar un sujeto pseudónimo

```bash
curl -X DELETE \
  http://localhost:4000/api/captures/subjects/subject_001 \
  -H "Content-Type: application/json" \
  -d '{"confirm":"ELIMINAR"}'
```

Los identificadores deben ser pseudónimos.

No deben utilizarse nombres, DNI, números de historia clínica ni otros identificadores personales.

## WebSocket

El WebSocket está disponible en:

```text
ws://localhost:4000/ws/ecg
```

Al conectarse, un cliente puede recibir un mensaje inicial similar a:

```json
{
  "type": "connection_status",
  "websocket_connected": true,
  "mqtt_connected": true,
  "mqtt_topic": "ecg/devices/ecg_001/samples",
  "last_mqtt_message_at": null,
  "last_mqtt_error": null,
  "timestamp": "2026-06-30T10:00:00.000Z"
}
```

## Formato enviado al frontend

Ejemplo de muestra individual normalizada:

```json
{
  "type": "ecg_sample",
  "mode": "live",
  "topic": "ecg/devices/ecg_001/samples",
  "received_at": "2026-06-30T10:00:00.000Z",
  "device_id": "ecg_001",
  "session_id": "session_001",
  "subject_id": "subject_001",
  "protocol": "mqtt_tls",
  "source": "A0",
  "lead": "unknown",
  "sample_index": 125,
  "time_ms": 12345,
  "acquisition_sampling_rate_hz": 200,
  "publish_interval_ms": 100,
  "value": 532
}
```

`acquisition_sampling_rate_hz` representa la frecuencia **objetivo configurada en el firmware**, no una medición directa de la frecuencia efectiva alcanzada durante la sesión.

El modo `live` identifica muestras recibidas en tiempo real.

Las capturas reproducidas por el frontend utilizan el mismo contrato lógico con:

```json
{
  "mode": "replay"
}
```

## Frecuencia y conservación de muestras

El backend debe interpretar correctamente la diferencia entre:

```text
frecuencia objetivo de adquisición
frecuencia efectiva de adquisición
frecuencia de transmisión/retención
```

El firmware está configurado actualmente con:

```text
SAMPLE_INTERVAL_MS = 5 ms
→ 200 Hz objetivo

PUBLISH_INTERVAL_MS = 100 ms
→ ~10 publicaciones/s
```

Antes de la Issue #84, el firmware publicaba únicamente la muestra más reciente disponible en cada intervalo MQTT.

El contrato de #84 transmite las lecturas conservadas en lotes. El backend conserva sus índices, tiempos y valores ADC sin filtrarlos. Una FIFO evita la sobrescritura silenciosa de lecturas pendientes mientras tenga capacidad; no recupera periodos en los que no se ejecutó `analogRead()` ni garantiza la entrega extremo a extremo con QoS 0.

Las pérdidas anteriores al backend no pueden reconstruirse a partir de las muestras recibidas. La frecuencia efectiva debe calcularse con `time_ms` y la continuidad con `sample_index`; `dropped_samples` se conserva en el TXT RAW, incluso si ya era distinto de cero al iniciar la captura.

## Compatibilidad con lotes de muestras

El backend acepta tanto la muestra individual histórica como `ecg_batch` con `samples` como lista de objetos `{sample_index, time_ms, value}`. Los campos comunes del lote se heredan en cada fila; un campo explícito de la muestra tiene prioridad. El orden y el ADC se conservan.

Durante una captura se realiza una escritura RAW por mensaje MQTT y una única escritura CSV con todas sus filas válidas. El formato CSV histórico permanece igual. Las escrituras siguen siendo síncronas: agruparlas reduce las operaciones, pero no elimina la latencia del disco. `valid_messages` mantiene su significado histórico de **muestras CSV**, mientras `total_lines_received` cuenta mensajes MQTT.

El contrato completo está documentado en:

```text
docs/architecture/formato_muestras_ecg.md
```

El capturador CLI `ml/src/data/capture_mqtt_session.py` también expande estos lotes. Los TXT históricos con `sample_format=tuple_v1` no forman parte de este contrato de objetos; sus CSV existentes siguen disponibles para Replay.

Pruebas del contrato y de la escritura agrupada, desde `backend/`:

```bash
node --test
```

## Prueba del endpoint de estado

Con el backend en ejecución:

```bash
curl http://localhost:4000/health
```

## Prueba del WebSocket sin frontend

Desde `backend/`:

```bash
node -e "const WebSocket=require('ws');const ws=new WebSocket('ws://localhost:4000/ws/ecg');ws.on('message',m=>console.log(m.toString()));"
```

Debe recibirse al menos un mensaje:

```text
connection_status
```

Si MQTT está conectado y recibe señal, también deberán llegar muestras ECG.

## Prueba manual MQTT

Ejemplo:

```bash
mosquitto_pub \
  -h <IP_BROKER> \
  -p 8883 \
  --cafile <RUTA_CA_CRT> \
  -u <USUARIO_MQTT> \
  -P "<PASSWORD_MQTT>" \
  -t "ecg/devices/ecg_001/samples" \
  -m '{"device_id":"ecg_001","session_id":"session_001","subject_id":"subject_001","protocol":"mqtt_tls","source":"A0","lead":"unknown","sample_index":1,"time_ms":1000,"acquisition_sampling_rate_hz":200,"publish_interval_ms":100,"value":532}' \
  -V mqttv311
```

Si el puente funciona correctamente, los clientes WebSocket conectados recibirán la muestra normalizada.

## Almacenamiento

El almacenamiento persistente utilizado actualmente se basa en archivos locales bajo:

```text
ml/data/real/
```

No se utiliza actualmente InfluxDB como componente operativo de la arquitectura.

Su incorporación solo deberá documentarse como parte del sistema actual si se implementa y valida posteriormente.

## Relación con Machine Learning

El backend no ejecuta actualmente modelos de Machine Learning.

Debe distinguirse entre:

### Clasificación de latidos

Los modelos basados en el dataset de Kaggle trabajan con latidos previamente segmentados.

La señal continua recibida por MQTT necesita un procesamiento compatible antes de poder utilizar esos modelos.

### Clasificación de ritmos

La segunda línea experimental utilizará la MIT-BIH Arrhythmia Database original y registros ECG continuos.

Los modelos seleccionados en esa línea podrán integrarse posteriormente con la plataforma.

### Capturas propias

El papel técnico y de integración previsto incluye:

- inferencia experimental;
- validación técnica;
- medición de latencia;
- estabilidad;
- visualización;
- integración extremo a extremo.

Sin ground truth clínico no deberán utilizarse para afirmar rendimiento clínico supervisado.

## Seguridad y privacidad

El frontend no se conecta directamente a MQTT.

Las credenciales se mantienen en variables de entorno locales del backend.

No deben versionarse:

- `.env`;
- `node_modules/`;
- certificados o claves privadas;
- contraseñas;
- credenciales de red;
- archivos con secretos locales.

`.env.example` puede versionarse siempre que contenga únicamente valores de ejemplo y rutas portables o claramente identificadas como locales.

## Auditoría de dependencias

Para revisar vulnerabilidades conocidas:

```bash
npm audit
```

Las incidencias detectadas deben revisarse antes de considerar estable una versión de despliegue.

## Limitaciones actuales

El backend presenta actualmente estas limitaciones:

- almacenamiento local mediante archivos en lugar de base de datos;
- no realiza filtrado o preprocesamiento avanzado;
- no calcula actualmente intervalos R-R ni pulso en backend;
- no ejecuta modelos de Machine Learning;
- no implementa autenticación de usuarios;
- el replay se ejecuta principalmente en el frontend;
- las muestras perdidas por el firmware antes de MQTT no pueden recuperarse en backend;
- las capturas propias carecen de ground truth clínico.

Estas limitaciones son compatibles con el carácter experimental de la plataforma.

## Trabajo posterior

Las siguientes ampliaciones previstas incluyen:

- ampliar la caracterización física de recepción de lotes, latencia y pérdidas bajo condiciones registradas;
- comprobar continuidad mediante índices y tiempos;
- medir frecuencia efectiva de las sesiones;
- integrar modelos seleccionados;
- medir latencia extremo a extremo;
- mejorar trazabilidad y pruebas automatizadas;
- mantener las limitaciones clínicas explícitas.

## Conclusión

El backend constituye el puente actual entre MQTT/TLS y la plataforma web.

Permite recibir, normalizar, almacenar y reenviar señal ECG experimental sin exponer las credenciales MQTT al navegador.

Actualmente admite muestras individuales históricas y lotes de objetos, con una fila CSV por muestra y conservación del mensaje MQTT original. La frecuencia objetivo de adquisición es de 200 Hz; el intervalo de publicación de 100 ms es un objetivo distinto.

La validación física histórica parcial de #84 quedó aceptada con `session_016`: 15.613 muestras recibidas en 83,451 s, 187,080 muestras/s y 61 descartes nuevos. No garantiza 200 Hz efectivos ni ausencia de pérdidas. Los ensayos futuros deben medir la configuración y las condiciones de red utilizadas, conservando esta evidencia de cierre.

La integración de modelos de Machine Learning se realizará posteriormente y tendrá carácter experimental y no diagnóstico.
