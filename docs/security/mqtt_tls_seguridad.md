# Seguridad de la comunicación MQTT del dispositivo ECG

## Objetivo del documento

Este documento describe las medidas de seguridad aplicadas a la comunicación entre el dispositivo ECG físico y el broker MQTT utilizado durante el Sprint 2.

El objetivo es justificar por qué se ha reforzado la comunicación del dispositivo, qué riesgos existían en la configuración inicial, qué solución se ha implementado y qué limitaciones siguen existiendo en el contexto de un prototipo académico de TFG.

El sistema trabaja con señales ECG reales o potencialmente reales. Aunque en esta fase no se realiza diagnóstico médico ni validación clínica, las señales ECG pueden considerarse información sensible si se asocian a una persona identificada o identificable. Por este motivo, la transmisión de datos no debe tratarse como una comunicación genérica sin protección.

## Contexto inicial

Durante las primeras pruebas del Sprint 2 se validó la comunicación básica mediante MQTT utilizando Mosquitto como broker local.

La configuración inicial permitió comprobar que el dispositivo podía:

* conectarse a una red WiFi compartida desde el teléfono móvil;
* leer valores analógicos desde `A0`;
* construir mensajes JSON;
* publicar muestras en un topic MQTT;
* recibir dichas muestras desde el portátil mediante `mosquitto_sub`.

Esta primera configuración era suficiente para validar conectividad en un entorno local, pero presentaba limitaciones de seguridad:

* comunicación MQTT sin cifrado;
* uso del puerto `1883`;
* posibilidad de conexiones anónimas durante la prueba inicial;
* ausencia de autenticación del dispositivo;
* ausencia de validación del broker por parte del ESP8266.

Por tanto, esta configuración se considera únicamente una prueba técnica inicial, no adecuada para capturas reales de señal ECG.

## Riesgos identificados

| Riesgo                     | Descripción                                                                                                      |
| -------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| Interceptación de datos    | Si MQTT se usa sin cifrado, los mensajes podrían ser leídos por otros dispositivos en la misma red.              |
| Acceso no autorizado       | Si se permite acceso anónimo, cualquier cliente en la red podría intentar publicar o suscribirse.                |
| Suplantación del broker    | Sin validación del servidor, el dispositivo podría conectarse a un broker no esperado.                           |
| Exposición de credenciales | Si las contraseñas se suben al repositorio, quedarían accesibles para terceros.                                  |
| Exposición de datos ECG    | Si se almacenan o publican muestras reales sin control, podría comprometerse la confidencialidad de las pruebas. |

Estos riesgos son especialmente relevantes porque el sistema puede llegar a trabajar con señales biomédicas reales.

## Medidas de seguridad aplicadas

Para reforzar la comunicación se ha evolucionado la arquitectura hacia MQTT sobre TLS.

La solución aplicada en el Sprint 2 incluye:

* uso de MQTT sobre TLS;
* cambio del puerto `1883` al puerto seguro `8883`;
* configuración de Mosquitto con certificado TLS;
* creación de un usuario MQTT específico para el dispositivo;
* uso de contraseña MQTT fuera del repositorio;
* control básico de acceso al topic del dispositivo mediante ACL;
* validación del certificado del broker mediante fingerprint en el ESP8266;
* mantenimiento de `secrets.h` fuera de GitHub;
* uso de `secrets.example.h` como plantilla sin credenciales reales.

## Arquitectura segura implementada

La arquitectura segura de comunicación queda definida de la siguiente forma:

```text
Dispositivo ECG
    ↓
ESP8266/Wemos D1
    ↓
WiFi mediante hotspot móvil
    ↓
WiFiClientSecure
    ↓
MQTT sobre TLS
    ↓
Broker Mosquitto en puerto 8883
    ↓
Autenticación mediante usuario/contraseña
    ↓
Validación del broker mediante fingerprint
    ↓
Recepción de mensajes ECG en formato JSON
```

## Configuración segura del broker Mosquitto

Mosquitto se configura para aceptar conexiones TLS en el puerto `8883`.

La configuración utilizada en el prototipo incluye:

```text
listener 8883 0.0.0.0
cafile /etc/mosquitto/certs/tfg-ecg/ca.crt
certfile /etc/mosquitto/certs/tfg-ecg/server.crt
keyfile /etc/mosquitto/certs/tfg-ecg/server.key

allow_anonymous false
password_file /etc/mosquitto/passwd
acl_file /etc/mosquitto/acl
```

Con esta configuración:

* el broker acepta conexiones seguras mediante TLS;
* no se permiten conexiones anónimas;
* los clientes deben autenticarse;
* el acceso a topics se limita mediante ACL.

## Usuario MQTT y control de acceso

Se crea un usuario específico para el dispositivo ECG:

```text
ecg_device
```

Este usuario se utiliza desde el firmware para conectarse al broker MQTT.

Además, se define una ACL básica para limitar el acceso al topic del dispositivo:

```text
user ecg_device
topic write ecg/devices/ecg_001/samples
topic read ecg/devices/ecg_001/samples
```

El topic utilizado para las muestras ECG es:

```text
ecg/devices/ecg_001/samples
```

Esto evita que el dispositivo tenga permisos innecesarios sobre otros topics del sistema.

## Validación del broker mediante fingerprint

El firmware del ESP8266 valida el certificado del broker mediante la huella SHA1 del certificado TLS.

En el código se incluye una huella similar a:

```cpp
static const uint8_t MQTT_SERVER_FINGERPRINT[20] = {
  0x54, 0x0C, 0xFB, 0x3A, 0x54,
  0xFC, 0x39, 0xC0, 0xE1, 0xFB,
  0x27, 0x4E, 0x74, 0x76, 0x28,
  0x85, 0x55, 0x8C, 0x6D, 0x23
};
```

Esta huella no es una contraseña ni una clave privada. Se utiliza para comprobar que el certificado presentado por el broker coincide con el certificado esperado.

Si se regenera el certificado del broker, esta huella debe actualizarse en el firmware.

Esta decisión se considera adecuada para el prototipo académico del TFG, ya que evita aceptar certificados arbitrarios y mejora la seguridad respecto a una conexión TLS sin validación.

## Gestión de credenciales

Las credenciales reales no se suben al repositorio.

El archivo local:

```text
firmware/ecg-device/include/secrets.h
```

contiene datos sensibles como:

* SSID de la red WiFi;
* contraseña WiFi;
* dirección del broker MQTT;
* puerto MQTT;
* usuario MQTT;
* contraseña MQTT.

Este archivo queda excluido del repositorio mediante `.gitignore`.

En su lugar, se mantiene una plantilla segura:

```text
firmware/ecg-device/include/secrets.example.h
```

Esta plantilla documenta los campos necesarios sin incluir valores reales.

## Payload MQTT

El dispositivo publica mensajes JSON con el siguiente formato:

```json
{
  "device_id": "ecg_001",
  "protocol": "mqtt_tls",
  "source": "A0",
  "lead": "unknown",
  "sample_index": 125,
  "time_ms": 12345,
  "sampling_rate_hz": 100,
  "value": 532
}
```

El campo:

```text
protocol = mqtt_tls
```

permite diferenciar las muestras transmitidas mediante MQTT seguro frente a pruebas anteriores sin TLS.

## Protección de datos personales

En esta fase del TFG no se deben incluir datos personales o identificativos dentro del payload MQTT.

No se deben enviar por MQTT campos como:

* nombre;
* apellidos;
* DNI;
* correo electrónico;
* teléfono;
* dirección;
* identificadores reales de participantes;
* información clínica identificativa.

Si en fases posteriores se realizan pruebas con varias personas, deberán usarse identificadores pseudónimos o genéricos, por ejemplo:

```text
subject_001
session_001
```

Las posibles capturas reales deberán tratarse de forma confidencial y no deberán subirse al repositorio.

## Validación realizada

Durante el Sprint 2 se ha validado la comunicación segura con los siguientes resultados:

* el ESP8266 se conecta correctamente al hotspot del teléfono móvil;
* el dispositivo sincroniza la hora mediante NTP;
* el broker Mosquitto escucha en el puerto seguro `8883`;
* el firmware conecta al broker mediante MQTT sobre TLS;
* el dispositivo se autentica mediante usuario y contraseña;
* el firmware valida el broker mediante fingerprint;
* se publican mensajes JSON con `protocol: mqtt_tls`;
* los mensajes se reciben correctamente mediante `mosquitto_sub`;
* la pantalla OLED muestra el estado de WiFi, TLS, MQTT, A0 y publicación.

Ejemplo de salida esperada en el monitor serie:

```text
Conexion MQTT TLS establecida correctamente.
sample=0, time_ms=11655, A0=519, wifi_status=connected, mqtt_tls_status=connected
mqtt_topic=ecg/devices/ecg_001/samples, published=true, payload={...}
```

## Limitaciones actuales

Aunque la comunicación se ha reforzado, la solución sigue siendo un prototipo académico y presenta limitaciones:

* el certificado TLS es local y no emitido por una autoridad certificadora pública;
* la validación se realiza mediante fingerprint, por lo que debe actualizarse si cambia el certificado;
* no existe todavía una infraestructura completa de gestión y rotación de certificados;
* no existe auditoría de accesos;
* no existe todavía backend definitivo;
* no se almacena la señal en una base de datos segura;
* no se ha definido todavía una política formal de retención de datos;
* no se ha realizado validación clínica de la señal ECG;
* la solución no debe considerarse un despliegue médico o productivo.

Estas limitaciones son aceptables en el contexto del Sprint 2, cuyo objetivo es disponer de un prototipo funcional y razonablemente seguro.

## Trabajo futuro

En fases posteriores se podrán abordar mejoras como:

* uso de certificados gestionados de forma más formal;
* rotación de credenciales;
* separación de usuarios MQTT por dispositivo;
* ACL más estrictas por tipo de operación;
* almacenamiento seguro de muestras;
* integración con backend;
* cifrado en reposo de los datos almacenados;
* gestión de sesiones de captura;
* anonimización o pseudonimización más formal;
* consentimiento informado si se realizan pruebas con participantes;
* auditoría de accesos;
* despliegue del broker en un entorno controlado.

## Conclusión

La comunicación MQTT del dispositivo ECG se ha reforzado mediante TLS, autenticación, control básico de acceso y validación del broker mediante fingerprint.

Esta solución mejora significativamente la configuración inicial sin cifrado y resulta adecuada como solución segura de prototipo para el contexto académico del TFG.

No obstante, en un entorno clínico o productivo sería necesario ampliar estas medidas con una gestión formal de certificados, usuarios, permisos, auditoría y tratamiento de datos personales.
