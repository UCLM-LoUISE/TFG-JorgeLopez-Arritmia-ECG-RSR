# Primera captura técnica de señal ECG real con el Holter

## Objetivo de la prueba

El objetivo de esta prueba es realizar una primera captura técnica de señal ECG real utilizando el dispositivo físico desarrollado durante el Sprint 2.

La prueba busca comprobar que el sistema es capaz de:

- leer valores analógicos desde el ECG-SENSOR mediante `A0`;
- transmitir muestras mediante MQTT sobre TLS;
- recibir las muestras desde el broker Mosquitto;
- guardar una captura local para análisis técnico posterior;
- comprobar que la señal recibida no se encuentra saturada;
- dejar documentada una primera evidencia técnica de adquisición con el Holter.

Esta prueba no tiene finalidad médica, diagnóstica ni clínica. Su objetivo es únicamente validar el funcionamiento técnico del prototipo en el contexto académico del TFG.

## Contexto dentro del Sprint 2

Antes de esta prueba se habían validado los siguientes elementos:

- lectura analógica desde `A0`;
- funcionamiento de la pantalla OLED integrada;
- conexión WiFi mediante hotspot del teléfono móvil;
- publicación MQTT;
- configuración de Mosquitto como broker local;
- comunicación MQTT sobre TLS en el puerto `8883`;
- autenticación mediante usuario y contraseña MQTT;
- validación del broker mediante fingerprint;
- recepción de mensajes con `mosquitto_sub`.

Además, antes de la captura final se ajustó el firmware para incluir identificadores de sesión y sujeto, así como metadatos sobre la adquisición y publicación.

## Hardware utilizado

| Elemento | Descripción |
|---|---|
| Dispositivo ECG | Prototipo físico utilizado en el TFG. |
| ECG-SENSOR | Módulo encargado de entregar la señal analógica. |
| ESP8266/Wemos D1 | Microcontrolador encargado de ejecutar el firmware. |
| Pantalla OLED | Visualización local del estado del dispositivo. |
| Cable de electrodos | Cable con electrodos `R`, `L` y `F`. |
| Portátil | Ejecuta Mosquitto y recibe los mensajes MQTT. |
| Teléfono móvil | Proporciona la red WiFi mediante hotspot. |

## Software utilizado

| Componente | Uso |
|---|---|
| PlatformIO | Compilación, subida y monitorización del firmware. |
| Mosquitto | Broker MQTT de pruebas. |
| `mosquitto_sub` | Recepción y guardado de mensajes publicados por el dispositivo. |
| MQTT sobre TLS | Comunicación segura entre dispositivo y broker. |
| Monitor serie | Verificación de estado y depuración. |

## Arquitectura de la prueba

La arquitectura utilizada es:

```text
Electrodos R/L/F
      ↓
ECG-SENSOR
      ↓
Lectura analógica desde A0
      ↓
ESP8266/Wemos D1
      ↓
Pantalla OLED
      ↓
WiFi mediante hotspot móvil
      ↓
MQTT sobre TLS
      ↓
Broker Mosquitto
      ↓
mosquitto_sub
      ↓
Archivo local de captura
````

## Configuración de la captura

La captura se realizó usando los siguientes identificadores pseudónimos:

| Campo        | Valor         |
| ------------ | ------------- |
| `device_id`  | `ecg_001`     |
| `session_id` | `session_001` |
| `subject_id` | `subject_001` |
| `source`     | `A0`          |
| `lead`       | `unknown`     |
| `protocol`   | `mqtt_tls`    |

El campo `subject_id` no identifica directamente a una persona. Se utiliza como identificador técnico pseudónimo para la prueba.

La captura se realizó sobre el autor del TFG como prueba técnica controlada, sin incluir datos personales ni información clínica identificativa en los mensajes MQTT.

## Formato del mensaje MQTT

El payload utilizado en la captura fue:

```json
{
  "device_id": "ecg_001",
  "session_id": "session_001",
  "subject_id": "subject_001",
  "protocol": "mqtt_tls",
  "source": "A0",
  "lead": "unknown",
  "sample_index": 1,
  "time_ms": 11529,
  "acquisition_sampling_rate_hz": 100,
  "publish_interval_ms": 100,
  "value": 514
}
```

El campo `acquisition_sampling_rate_hz` indica la frecuencia objetivo de adquisición configurada en el firmware.

El campo `publish_interval_ms` indica el intervalo de publicación MQTT configurado. En esta prueba se publica una muestra aproximadamente cada 100 ms.

## Comando utilizado para la captura

La captura se guardó localmente mediante:

```bash
mosquitto_sub \
  -h 10.59.233.5 \
  -p 8883 \
  --cafile ~/mqtt-certs/ca.crt \
  -u ecg_device \
  -P "<PASSWORD_MQTT>" \
  -t "ecg/devices/ecg_001/samples" \
  -v > ~/ecg-captures/captura_con_electrodos_001.txt
```

El archivo generado se mantiene fuera del repositorio y no se sube a GitHub.

## Resultados obtenidos

La captura final presentó los siguientes resultados aproximados:

| Métrica                            |       Resultado |
| ---------------------------------- | --------------: |
| Mensajes recibidos                 |             650 |
| Duración aproximada                |          73,1 s |
| Frecuencia efectiva de publicación | 8,88 mensajes/s |
| Valor mínimo observado             |             185 |
| Valor máximo observado             |             715 |
| Media aproximada                   |          518,16 |
| Mediana aproximada                 |             511 |
| Desviación típica aproximada       |            36,6 |
| Saturación a 0                     |    No observada |
| Saturación cerca de 1023           |    No observada |
| Muestras entre 400 y 650           |         ~99,1 % |
| Muestras entre 450 y 600           |         ~97,2 % |

## Interpretación técnica

La captura se considera válida como primera adquisición técnica real con el Holter, ya que:

* se recibieron mensajes MQTT durante la prueba;
* los mensajes se transmitieron mediante MQTT sobre TLS;
* el payload incluyó identificadores pseudónimos;
* el archivo local se generó correctamente;
* la señal no quedó saturada en `0`;
* la señal no quedó saturada cerca de `1023`;
* los valores se concentraron mayoritariamente en torno a un rango central razonable.

No obstante, la señal no debe considerarse todavía una señal ECG clínicamente validada. La prueba valida la cadena técnica de adquisición y transmisión, no la calidad clínica de la señal.

## Observaciones de la señal

Durante la captura se observaron valores mayoritariamente alrededor de la zona media del rango analógico.

También aparecieron algunos valores puntuales más bajos o más altos, por ejemplo valores en torno a `185`, `300`, `315` o `715`. Estos valores aislados pueden deberse a:

* movimiento durante la prueba;
* variaciones de contacto de los electrodos;
* ruido eléctrico;
* limitaciones del sensor;
* interferencias del cableado;
* ausencia de filtrado digital en esta fase.

La mayor parte de las muestras permaneció en un rango no saturado, por lo que la captura se considera suficiente para el objetivo técnico del Sprint 2.

## Problema detectado y corrección aplicada

Durante la preparación de la captura se detectó que, tras ampliar el payload JSON, el dispositivo conectaba correctamente al broker MQTT pero la publicación fallaba.

El monitor serie mostraba que MQTT estaba conectado, pero `publish()` devolvía `false`.

La causa probable fue que el payload superaba el tamaño de buffer por defecto de la librería `PubSubClient`.

Para corregirlo se aumentó el tamaño del buffer MQTT en el firmware:

```cpp
mqttClient.setBufferSize(512);
```

Tras esta modificación, la publicación volvió a funcionar correctamente y la OLED mostró el estado `PUB:OK`.

## Validación de la prueba

La prueba se considera superada porque:

* el ESP8266 se conectó correctamente al WiFi;
* la sincronización NTP funcionó;
* el dispositivo conectó con el broker Mosquitto mediante MQTT sobre TLS;
* la validación TLS mediante fingerprint funcionó;
* el dispositivo publicó mensajes MQTT correctamente;
* los mensajes fueron recibidos por `mosquitto_sub`;
* se generó un archivo local de captura;
* se usaron identificadores pseudónimos;
* la señal no presentó saturación completa;
* se documentaron las limitaciones de la captura.

## Limitaciones

Esta prueba presenta las siguientes limitaciones:

* no valida clínicamente la señal ECG;
* no permite diagnosticar arritmias;
* no confirma todavía `Lead I` o `Lead II`;
* la derivación se mantiene como `unknown`;
* no almacena datos en InfluxDB;
* no integra todavía backend definitivo;
* no visualiza la señal en una plataforma web;
* no aplica filtrado digital;
* no detecta complejos QRS;
* no segmenta latidos;
* no integra modelos de aprendizaje automático;
* el dispositivo no es un equipo médico certificado.

Además, aunque el firmware realiza lecturas con una frecuencia objetivo de 100 Hz, en esta fase no se publican todas las muestras individualmente por MQTT. Se publica una muestra aproximadamente cada 100 ms. Para fases posteriores será recomendable estudiar publicación por lotes o almacenamiento temporal más eficiente.

## Tratamiento de datos

El archivo de captura real no se sube al repositorio.

Si se conserva para análisis posterior, debe mantenerse en local y tratarse de forma confidencial.

No se incluyen nombres, apellidos, DNI, correo electrónico, edad, información clínica ni otros datos personales identificativos en los mensajes MQTT ni en la documentación del repositorio.

## Conclusión

La prueba confirma que el prototipo físico del dispositivo ECG es capaz de realizar una primera captura técnica real con electrodos colocados y transmitir las muestras mediante MQTT sobre TLS.

La captura obtenida no se interpreta clínicamente, pero sí valida la cadena técnica principal del Sprint 2:

```text
ECG-SENSOR → ESP8266 → A0 → MQTT TLS → Mosquitto → captura local
```

Este resultado deja preparada la base para fases posteriores de almacenamiento, visualización, filtrado, análisis de calidad de señal e integración con modelos de aprendizaje automático.