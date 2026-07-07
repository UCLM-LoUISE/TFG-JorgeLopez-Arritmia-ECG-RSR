# Backend ECG

Backend del TFG para recibir muestras ECG desde MQTT, reenviarlas al frontend mediante WebSocket y gestionar capturas locales usadas por el dashboard web.

Este componente forma parte del Sprint 04 del proyecto **Detección y clasificación de ritmos cardíacos en señales ECG mediante aprendizaje automático y desarrollo de una plataforma web interactiva**.

## Objetivo

El objetivo de este backend es actuar como puente entre el broker MQTT y la interfaz web React.

El dispositivo ECG publica muestras en Mosquitto mediante MQTT sobre TLS. El backend se conecta como cliente MQTT, recibe las muestras publicadas por el dispositivo y las reenvía a los clientes WebSocket conectados.

De esta forma, la plataforma web podrá visualizar la señal ECG en directo sin conectarse directamente al broker MQTT ni exponer credenciales en el navegador.

## Flujo inicial

```text
ecg-device → MQTT/TLS → Broker Mosquitto → Backend Node.js → WebSocket → Frontend React
```

En esta fase el backend no realiza todavía filtrado ni inferencia mediante modelos de machine learning. Sí permite almacenar capturas locales experimentales en `ml/data/real/` para replay, evidencias y análisis posterior.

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

Sus responsabilidades principales son:

* iniciar el servidor HTTP con Express;
* crear el servidor WebSocket;
* inicializar el puente MQTT;
* exponer endpoints básicos de comprobación;
* exponer endpoints locales para capturas reales;
* gestionar el cierre ordenado del servidor.

### `src/config/env.js`

Carga y centraliza la configuración del backend desde variables de entorno.

Permite configurar:

* puerto HTTP;
* ruta WebSocket;
* host y puerto del broker MQTT;
* usuario y contraseña MQTT;
* topic MQTT;
* certificado CA para TLS;
* validación TLS.

### `src/mqtt/mqttClient.js`

Implementa el cliente MQTT del backend.

Sus responsabilidades son:

* conectarse al broker Mosquitto mediante MQTT sobre TLS;
* suscribirse al topic de muestras ECG;
* recibir mensajes publicados por el dispositivo;
* normalizar los mensajes recibidos;
* reenviar las muestras al servidor WebSocket;
* entregar las muestras normalizadas al módulo de capturas cuando hay un guardado activo.

### `src/captures/captureStore.js`

Gestiona las capturas locales iniciadas desde el dashboard.

Sus responsabilidades son:

* crear sesiones bajo `ml/data/real/`;
* guardar el mensaje MQTT bruto;
* generar `samples.csv` con cabecera estable;
* generar metadatos JSON de la sesión;
* listar, cargar y eliminar sesiones o sujetos anonimizados.

### `src/websocket/websocketServer.js`

Implementa el servidor WebSocket.

Sus responsabilidades son:

* aceptar conexiones de clientes WebSocket;
* enviar el estado inicial de conexión;
* reenviar mensajes ECG a todos los clientes conectados;
* gestionar conexiones y desconexiones.

### `src/utils/normalizeEcgMessage.js`

Normaliza los mensajes recibidos desde MQTT antes de enviarlos al frontend.

Añade metadatos como:

* tipo de mensaje;
* modo de funcionamiento;
* topic de origen;
* instante de recepción en el backend.

## Configuración

Crear un archivo `.env` a partir del archivo de ejemplo:

```bash
cp .env.example .env
```

Editar `.env` con los datos reales del broker MQTT:

```env
# Servidor backend
PORT=4000
WS_PATH=/ws/ecg

# MQTT broker
MQTT_PROTOCOL=mqtts
MQTT_HOST=127.0.0.1
MQTT_PORT=8883
MQTT_USERNAME=ecg_device
MQTT_PASSWORD=change_me
MQTT_TOPIC=ecg/devices/ecg_001/samples

# TLS
MQTT_CA_PATH=/home/jorgegmen/mqtt-certs/ca.crt
MQTT_REJECT_UNAUTHORIZED=true

# Capturas locales desde el dashboard web
ECG_CAPTURE_ROOT=../ml/data/real
```

El archivo `.env` contiene credenciales y configuración local, por lo que no debe subirse al repositorio.

## Variables de entorno

| Variable                   | Descripción                                                                                                |
| -------------------------- | ---------------------------------------------------------------------------------------------------------- |
| `PORT`                     | Puerto HTTP donde se ejecuta el backend.                                                                   |
| `WS_PATH`                  | Ruta del WebSocket utilizado para enviar muestras ECG al frontend.                                         |
| `MQTT_PROTOCOL`            | Protocolo MQTT. Para TLS se utiliza `mqtts`.                                                               |
| `MQTT_HOST`                | Dirección IP o nombre del broker Mosquitto.                                                                |
| `MQTT_PORT`                | Puerto del broker MQTT. En TLS se utiliza normalmente `8883`.                                              |
| `MQTT_USERNAME`            | Usuario MQTT configurado en Mosquitto.                                                                     |
| `MQTT_PASSWORD`            | Contraseña MQTT. No debe versionarse.                                                                      |
| `MQTT_TOPIC`               | Topic desde el que se reciben las muestras ECG.                                                            |
| `MQTT_CA_PATH`             | Ruta local al certificado CA usado para validar TLS.                                                       |
| `MQTT_REJECT_UNAUTHORIZED` | Indica si se rechazan certificados TLS no válidos. Debe mantenerse en `true` durante las pruebas normales. |
| `ECG_CAPTURE_ROOT`         | Directorio local donde el dashboard guarda capturas reales. Por defecto apunta a `ml/data/real`.           |

## Instalación

Desde la carpeta `backend/`:

```bash
npm install
```

Si se parte de un repositorio ya clonado con `package-lock.json`, puede utilizarse:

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

El backend debería mostrar una salida similar a:

```text
[backend] Backend ECG iniciado.
[backend] HTTP: http://localhost:4000
[backend] WebSocket: ws://localhost:4000/ws/ecg
[mqtt] Broker: mqtts://<IP_BROKER>:8883
[mqtt] Topic: ecg/devices/ecg_001/samples
```

Si la conexión MQTT funciona correctamente, también aparecerá:

```text
[mqtt] Conectado al broker MQTT.
[mqtt] Suscrito al topic: ecg/devices/ecg_001/samples
```

## IP dinámica del hotspot móvil

Durante las pruebas con datos móviles, la IP local del portátil puede cambiar al reconectar el hotspot o cambiar de red. Esa IP dinámica afecta al ESP8266, porque el dispositivo necesita alcanzar el broker Mosquitto desde la red WiFi.

El backend, en cambio, se ejecuta en el mismo portátil que Mosquitto. Por tanto, no necesita usar la IP dinámica del hotspot: puede conectarse siempre al broker mediante `127.0.0.1:8883`.

Para automatizarlo, ejecutar desde la raíz del repositorio:

```bash
./scripts/mqtt/actualizar_tls_broker_ip_actual.sh
```

El script detecta la IP local actual, regenera el certificado TLS del broker, reinicia Mosquitto y actualiza:

```text
MQTT_SERVER en secrets.h con la IP dinámica actual
MQTT_SERVER_FINGERPRINT en secrets.h
MQTT_HOST=127.0.0.1 en backend/.env
MQTT_PROTOCOL / MQTT_PORT / MQTT_CA_PATH en backend/.env
```

Después de ejecutar el script hay que volver a subir el firmware al dispositivo para que el ESP8266 use la nueva IP y el nuevo fingerprint. El backend queda configurado contra `127.0.0.1`, por lo que no depende de futuros cambios de IP del hotspot.

## Endpoints disponibles

### Comprobación general

```text
GET http://localhost:4000/
```

Respuesta esperada:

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

Este endpoint permite comprobar el estado del backend, la conexión MQTT y los clientes WebSocket conectados.

Ejemplo de respuesta:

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

### Capturas reales desde la web

El backend permite que el dashboard web guarde la señal recibida por MQTT en la estructura local:

```text
ml/data/real/
├── raw/<subject_id>/<session_id>/captura_mqtt_original.txt
├── processed/<subject_id>/<session_id>/samples.csv
└── metadata/<subject_id>/<session_id>.json
```

El navegador no escribe directamente en disco ni conoce las credenciales MQTT. El backend recibe las muestras, las reenvía por WebSocket y, si hay una captura activa, también las persiste localmente.

Iniciar una captura:

```bash
curl -X POST http://localhost:4000/api/captures/start \
  -H "Content-Type: application/json" \
  -d '{"subject_id":"subject_001"}'
```

Si no se indica `session_id`, el backend genera la siguiente sesión disponible para ese sujeto (`session_001`, `session_002`, etc.).

Finalizar la captura activa:

```bash
curl -X POST http://localhost:4000/api/captures/stop
```

Listar capturas locales:

```bash
curl http://localhost:4000/api/captures
```

Eliminar una sesión:

```bash
curl -X DELETE http://localhost:4000/api/captures/subjects/subject_001/sessions/session_001 \
  -H "Content-Type: application/json" \
  -d '{"confirm":"ELIMINAR"}'
```

Eliminar todas las sesiones de un sujeto anonimizado:

```bash
curl -X DELETE http://localhost:4000/api/captures/subjects/subject_001 \
  -H "Content-Type: application/json" \
  -d '{"confirm":"ELIMINAR"}'
```

Usar siempre identificadores anonimizados. No introducir nombres, DNI, números de historia clínica ni ningún dato personal en `subject_id` o `session_id`.

## WebSocket

El WebSocket queda disponible en:

```text
ws://localhost:4000/ws/ecg
```

Cuando un cliente se conecta, recibe un mensaje inicial con el estado de conexión:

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

Ejemplo de mensaje individual enviado al frontend:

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

El campo `mode` se establece como `live` en mensajes procedentes de MQTT.

El modo replay del frontend normaliza los CSV cargados con el mismo contrato lógico y usa:

```json
{
  "mode": "replay"
}
```

para diferenciar capturas guardadas de señal recibida en tiempo real.

## Prueba del endpoint de estado

Con el backend en ejecución:

```bash
curl http://localhost:4000/health
```

## Prueba del WebSocket sin frontend

En otra terminal, desde la carpeta `backend/`:

```bash
node -e "const WebSocket=require('ws');const ws=new WebSocket('ws://localhost:4000/ws/ecg');ws.on('message',m=>console.log(m.toString()));"
```

Debe recibirse al menos un mensaje de tipo `connection_status`.

Si el broker MQTT está conectado y recibe muestras, también deberán llegar mensajes de tipo `ecg_sample`.

## Prueba manual con MQTT

Si el dispositivo físico no está publicando o se quiere validar el puente manualmente, puede enviarse un mensaje de prueba al broker:

```bash
mosquitto_pub \
  -h <IP_BROKER> \
  -p 8883 \
  --cafile ~/mqtt-certs/ca.crt \
  -u ecg_device \
  -P "<PASSWORD_MQTT>" \
  -t "ecg/devices/ecg_001/samples" \
  -m '{"device_id":"ecg_001","session_id":"session_001","subject_id":"subject_001","protocol":"mqtt_tls","source":"A0","lead":"unknown","sample_index":1,"time_ms":1000,"acquisition_sampling_rate_hz":200,"publish_interval_ms":100,"value":532}' \
  -V mqttv311
```

Si el puente funciona correctamente, el backend deberá mostrar una salida similar a:

```text
[mqtt] sample_index=1, time_ms=1000, value=532
```

Y cualquier cliente WebSocket conectado deberá recibir el mensaje normalizado.

## Seguridad

El frontend no se conecta directamente al broker MQTT.

Las credenciales MQTT se gestionan en el backend mediante variables de entorno locales. Esto evita exponer usuario, contraseña o configuración sensible en el navegador.

No deben subirse al repositorio:

* `.env`
* `node_modules/`
* certificados privados;
* claves privadas;
* contraseñas MQTT;
* credenciales de red;
* archivos con secretos locales.

El archivo `.env.example` sí puede versionarse porque no contiene credenciales reales.

## Auditoría de dependencias

Para revisar vulnerabilidades conocidas en las dependencias:

```bash
npm audit
```

En caso de que se detecten vulnerabilidades, se deberán revisar antes de continuar con la integración del backend.

## Limitaciones actuales

Esta primera versión del backend presenta varias limitaciones:

* almacena capturas locales en CSV/JSON, pero no en base de datos;
* no realiza filtrado ni suavizado de la señal;
* no calcula intervalo R-R ni pulso en backend;
* no ejecuta modelos de machine learning;
* no implementa autenticación de usuarios;
* el replay de CSV se ejecuta en el frontend; el backend solo lista, guarda, sirve y elimina capturas locales.

Estas limitaciones son aceptables para el objetivo del Sprint 04, ya que el foco es validar la visualización en directo y la reutilización de capturas guardadas.

## Relación con siguientes issues

Este backend será utilizado por las siguientes tareas del Sprint 04:

* Issue #62: implementar visor ECG web con ventana temporal deslizante.
* Issue #63: añadir modo replay y carga de capturas ECG guardadas.

En sprints posteriores, este componente podrá ampliarse para incorporar almacenamiento, procesamiento de señal, cálculo de características e integración con modelos predictivos.
