# Documentación Sprint 2

**Fecha Sprint 02**: 3 de junio de 2026 - 8 de junio de 2026

## Objetivo del sprint

El objetivo del Sprint 2 ha sido avanzar desde la primera fase experimental con dataset público realizada en el Sprint 1 hacia la integración inicial del dispositivo físico ECG disponible para el TFG.

Durante este sprint se ha trabajado en la programación inicial del firmware del dispositivo, la lectura analógica desde el ECG-SENSOR, la conexión WiFi, la transmisión de muestras mediante MQTT y la mejora de la seguridad de la comunicación mediante MQTT sobre TLS.

El objetivo no ha sido validar clínicamente la señal ECG ni realizar clasificación automática de arritmias en tiempo real, sino construir una primera cadena técnica funcional que permita:

- organizar el firmware del dispositivo dentro del repositorio;
- leer valores analógicos desde el pin `A0`;
- mostrar información básica del estado del dispositivo en la pantalla OLED;
- conectar el ESP8266/Wemos D1 a una red WiFi;
- transmitir muestras ECG mediante MQTT;
- reforzar la comunicación mediante TLS;
- definir un formato inicial de mensaje para las muestras;
- realizar una prueba funcional integrada del sistema;
- realizar una primera captura técnica real con electrodos colocados;
- documentar las limitaciones y decisiones técnicas tomadas.

Esta fase constituye el primer paso de integración con el hardware real del TFG antes de abordar tareas posteriores como almacenamiento temporal, visualización web, filtrado de señal, análisis de calidad o integración con modelos de aprendizaje automático.

## Alcance real del sprint

El sprint se ha centrado en la programación inicial del dispositivo ECG y en la validación técnica de la cadena de adquisición y transmisión.

El alcance real del Sprint 2 ha incluido:

- creación y organización del proyecto PlatformIO del dispositivo;
- programación del firmware para ESP8266/Wemos D1;
- lectura analógica inicial desde `A0`;
- verificación de la pantalla OLED integrada;
- conexión del dispositivo a una red WiFi compartida desde el teléfono móvil;
- configuración de Mosquitto como broker MQTT local;
- publicación de muestras ECG en un topic MQTT;
- definición de un payload JSON para muestras ECG;
- inclusión de identificadores pseudónimos de sesión y sujeto;
- configuración de MQTT sobre TLS en el puerto `8883`;
- autenticación MQTT mediante usuario y contraseña;
- control básico de acceso mediante ACL;
- validación del broker mediante fingerprint;
- documentación de la arquitectura de comunicación;
- documentación de seguridad;
- prueba funcional integrada;
- primera captura técnica real con electrodos colocados;
- documentación del cierre del sprint.

Quedan fuera del alcance de este sprint:

- clasificación automática de arritmias en tiempo real;
- integración con los modelos entrenados en el Sprint 1;
- segmentación automática de latidos;
- validación clínica de la señal ECG capturada;
- confirmación definitiva de `Lead I` o `Lead II`;
- lectura simultánea de varias derivaciones;
- almacenamiento definitivo de muestras en base de datos;
- integración completa con InfluxDB;
- desarrollo completo de la interfaz web;
- visualización interactiva de la señal;
- filtrado digital avanzado;
- detección de complejos QRS;
- despliegue completo del sistema.

## Issues realizadas

Durante el Sprint 2 se han completado las siguientes issues:

| Issue | Título | Estado | Resultado principal |
|---:|---|---|---|
| #32 | Definir formato inicial de muestras ECG para transmisión | Completada | Se definió un formato JSON inicial para representar muestras ECG capturadas desde `A0`. |
| #33 | Preparar envío inicial de muestras ECG mediante MQTT | Completada | Se implementó la publicación de muestras en el topic `ecg/devices/ecg_001/samples`. |
| #34 | Documentar arquitectura de comunicación del dispositivo ECG | Completada | Se documentó el flujo desde el sensor ECG hasta el sistema de recepción. |
| #35 | Documentar cierre y retrospectiva del Sprint 2 | Completada | Se documenta el cierre del sprint mediante este archivo. |
| #40 | Documentar ejecución y configuración del firmware del dispositivo ECG | Completada | Se creó documentación sobre configuración, ejecución, credenciales y pruebas del firmware. |
| #41 | Realizar prueba funcional integrada del dispositivo ECG | Completada | Se validó la cadena completa de lectura, OLED, WiFi, MQTT TLS y recepción. |
| #42 | Realizar primera captura técnica de señal ECG real con el Holter | Completada | Se realizó una primera captura real con electrodos colocados y transmisión MQTT TLS. |
| #43 | Asegurar comunicación MQTT del dispositivo mediante TLS | Completada | Se configuró MQTT sobre TLS, autenticación, ACL y validación mediante fingerprint. |

No quedan issues parcialmente completadas dentro del alcance definido para el Sprint 2.

Las tareas relacionadas con backend, almacenamiento temporal, InfluxDB, visualización web y análisis avanzado de señal se mantienen en el backlog para sprints posteriores.

## Issues pendientes o fuera de alcance

Durante el sprint se mantuvieron fuera del alcance algunas tareas relacionadas con la arquitectura completa del sistema, como:

- creación de un receptor MQTT en backend;
- almacenamiento de muestras en InfluxDB;
- visualización de la señal ECG en frontend;
- integración con modelos de aprendizaje automático;
- filtrado digital de señal;
- detección de picos o complejos QRS;
- segmentación de latidos;
- comparación directa con el dataset público utilizado en el Sprint 1.

Estas tareas no se han considerado bloqueantes para el Sprint 2, ya que antes era necesario validar que el dispositivo físico podía adquirir valores, conectarse a la red y transmitir muestras de forma segura.

Su incorporación se plantea para el Sprint 3 o fases posteriores.

## Estado del repositorio al cierre del sprint

Al cierre del Sprint 2, el repositorio cuenta con una estructura inicial para firmware y documentación técnica del dispositivo:

```text
.
├── backend
├── docs
│   ├── architecture
│   │   └── comunicacion_dispositivo_ecg.md
│   ├── security
│   │   └── mqtt_tls_seguridad.md
│   ├── sprints
│   │   └── planificacionSprint02.md
│   └── tests
│       ├── prueba_integrada_dispositivo_ecg_mqtt_tls.md
│       └── primera_captura_ecg_real_holter.md
├── firmware
│   └── ecg-device
│       ├── include
│       │   ├── secrets.example.h
│       │   └── secrets.h
│       ├── lib
│       ├── src
│       │   └── main.cpp
│       ├── test
│       ├── platformio.ini
│       └── README.md
├── ml
├── README.md
└── requirements.txt
````

El archivo `secrets.h` contiene credenciales reales de WiFi y MQTT, por lo que no debe subirse al repositorio. En su lugar, se mantiene `secrets.example.h` como plantilla segura.

Los archivos de captura real generados localmente tampoco deben subirse al repositorio, ya que contienen datos reales de señal ECG.

## Hardware utilizado

Durante el Sprint 2 se ha utilizado el siguiente hardware:

| Elemento            | Descripción                                                           |
| ------------------- | --------------------------------------------------------------------- |
| Dispositivo ECG     | Prototipo físico disponible para el TFG.                              |
| ECG-SENSOR          | Módulo encargado de entregar una señal analógica al microcontrolador. |
| ESP8266/Wemos D1    | Placa utilizada para ejecutar el firmware.                            |
| Pantalla OLED       | Pantalla integrada conectada mediante I2C.                            |
| Cable de electrodos | Cable con tres electrodos identificados como `R`, `L` y `F`.          |
| Portátil            | Equipo utilizado para programar el dispositivo y ejecutar Mosquitto.  |
| Teléfono móvil      | Proporciona la red WiFi mediante hotspot.                             |

La señal del sensor se ha leído inicialmente desde el pin:

```text
A0
```

En esta fase se mantiene la identificación:

```text
source = A0
lead = unknown
```

No se confirma todavía que la señal capturada corresponda clínicamente a una derivación concreta.

## Firmware desarrollado

El firmware se ha desarrollado en:

```text
firmware/ecg-device/
```

utilizando PlatformIO y el framework Arduino para ESP8266.

La configuración principal del proyecto es:

```ini
platform = espressif8266
board = d1_mini
framework = arduino
monitor_speed = 115200
upload_speed = 115200
```

Las principales funcionalidades implementadas han sido:

* inicialización del dispositivo;
* conexión WiFi;
* sincronización horaria mediante NTP;
* lectura analógica desde `A0`;
* control de pantalla OLED;
* conexión MQTT sobre TLS;
* validación del broker mediante fingerprint;
* publicación de mensajes JSON;
* visualización del estado de WiFi, TLS, MQTT, A0 y publicación.

## Lectura analógica desde A0

La lectura de señal se realiza mediante:

```cpp
analogRead(A0)
```

El firmware está configurado con una frecuencia objetivo de adquisición de:

```text
100 Hz
```

equivalente a una lectura cada `10 ms`.

Sin embargo, durante el Sprint 2 no se publican todas las muestras leídas. Para reducir la carga del prototipo, se publica una muestra aproximadamente cada:

```text
100 ms
```

Por este motivo, el payload final distingue entre:

```json
"acquisition_sampling_rate_hz": 100,
"publish_interval_ms": 100
```

Esta distinción evita confundir la frecuencia objetivo de adquisición con la frecuencia efectiva de publicación MQTT.

## Pantalla OLED

Durante el sprint se verificó el funcionamiento de la pantalla OLED integrada.

La pantalla permite comprobar el estado del dispositivo sin depender exclusivamente del monitor serie.

La información mostrada incluye:

```text
ECG DEVICE
WiFi:OK   TLS:OK
MQTT:OK
A0:520    PUB:OK
IP:10.59.233.101
```

Los campos más relevantes son:

| Campo  | Significado                                                     |
| ------ | --------------------------------------------------------------- |
| `WiFi` | Estado de conexión a la red WiFi.                               |
| `TLS`  | Estado asociado a la sincronización horaria necesaria para TLS. |
| `MQTT` | Estado de conexión con el broker MQTT.                          |
| `A0`   | Último valor analógico leído.                                   |
| `PUB`  | Estado de la última publicación MQTT.                           |
| `IP`   | Dirección IP asignada al dispositivo.                           |

La OLED ha sido especialmente útil para detectar problemas de publicación, como el caso en el que el dispositivo mostraba `PUB:--`.

## Comunicación MQTT

La comunicación MQTT se realiza mediante el topic:

```text
ecg/devices/ecg_001/samples
```

El payload final definido durante el sprint es:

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

Los campos `session_id` y `subject_id` permiten diferenciar capturas sin incluir información personal identificativa.

El campo `lead` se mantiene como `unknown` porque todavía no se ha validado la derivación clínica real de la señal.

## Seguridad de la comunicación

Durante el sprint se identificó que una comunicación MQTT sin cifrado no era adecuada para un sistema que puede trabajar con señales ECG reales o potencialmente sensibles.

Por este motivo, se evolucionó hacia MQTT sobre TLS.

Las medidas aplicadas han sido:

* uso del puerto seguro `8883`;
* configuración de Mosquitto con certificado TLS;
* autenticación mediante usuario y contraseña MQTT;
* desactivación de conexiones anónimas;
* control de acceso mediante ACL;
* validación del broker mediante fingerprint;
* exclusión de credenciales reales del repositorio;
* uso de `secrets.example.h` como plantilla sin credenciales.

La configuración del broker Mosquitto se basa en:

```text
listener 8883 0.0.0.0
cafile /etc/mosquitto/certs/tfg-ecg/ca.crt
certfile /etc/mosquitto/certs/tfg-ecg/server.crt
keyfile /etc/mosquitto/certs/tfg-ecg/server.key

allow_anonymous false
password_file /etc/mosquitto/passwd
acl_file /etc/mosquitto/acl
```

La validación del broker desde el ESP8266 se realiza mediante la huella del certificado TLS.

Esta solución se considera adecuada para el prototipo académico del TFG, aunque en un entorno productivo sería necesario un sistema más completo de gestión de certificados, rotación de credenciales, auditoría y políticas de tratamiento de datos.

## Gestión de credenciales

El archivo real de credenciales se mantiene fuera del repositorio:

```text
firmware/ecg-device/include/secrets.h
```

Este archivo contiene:

* SSID de la red WiFi;
* contraseña WiFi;
* dirección del broker MQTT;
* puerto MQTT;
* usuario MQTT;
* contraseña MQTT.

En el repositorio se conserva únicamente:

```text
firmware/ecg-device/include/secrets.example.h
```

Este archivo sirve como plantilla para configurar el entorno local sin exponer información sensible.

## Prueba funcional integrada

Se realizó una prueba funcional integrada para validar la cadena:

```text
ECG-SENSOR
→ ESP8266/Wemos D1
→ Lectura A0
→ Pantalla OLED
→ WiFi
→ MQTT sobre TLS
→ Mosquitto
→ mosquitto_sub
```

La prueba permitió comprobar que:

* el firmware se ejecuta correctamente;
* el ESP8266 se conecta al hotspot móvil;
* la hora se sincroniza mediante NTP;
* el broker Mosquitto escucha en el puerto `8883`;
* el dispositivo conecta mediante MQTT sobre TLS;
* la OLED muestra el estado del sistema;
* las muestras publicadas se reciben correctamente desde el portátil.

## Primera captura técnica real con el Holter

Se realizó una primera captura técnica real con electrodos colocados.

La captura se hizo con identificadores pseudónimos:

```text
device_id = ecg_001
session_id = session_001
subject_id = subject_001
```

La prueba confirmó que el dispositivo puede adquirir valores desde `A0` y transmitirlos mediante MQTT sobre TLS.

El archivo de captura se guardó localmente mediante `mosquitto_sub`, pero no se sube al repositorio por contener datos reales de señal.

El comando utilizado fue:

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

Los resultados resumidos de la captura fueron:

| Métrica                            | Resultado aproximado |
| ---------------------------------- | -------------------: |
| Mensajes recibidos                 |                  650 |
| Duración aproximada                |               73,1 s |
| Frecuencia efectiva de publicación |      8,88 mensajes/s |
| Valor mínimo observado             |                  185 |
| Valor máximo observado             |                  715 |
| Media aproximada                   |               518,16 |
| Mediana aproximada                 |                  511 |
| Desviación típica aproximada       |                 36,6 |
| Saturación a 0                     |         No observada |
| Saturación cerca de 1023           |         No observada |
| Muestras entre 400 y 650           |              ~99,1 % |
| Muestras entre 450 y 600           |              ~97,2 % |

La captura se considera válida como primera adquisición técnica real, pero no se interpreta clínicamente ni permite realizar diagnóstico médico.

## Problemas o limitaciones detectadas

Durante el Sprint 2 se han identificado las siguientes limitaciones:

1. **La señal real no está clínicamente validada.**
   La captura demuestra adquisición técnica, pero no valida la calidad clínica del ECG.

2. **La derivación se mantiene como `unknown`.**
   Aunque el cable dispone de electrodos `R`, `L` y `F`, no se ha confirmado todavía la correspondencia exacta con `Lead I`, `Lead II` u otra derivación.

3. **No se publican todas las muestras adquiridas.**
   El firmware lee con una frecuencia objetivo de 100 Hz, pero publica una muestra aproximadamente cada 100 ms.

4. **No existe todavía almacenamiento temporal.**
   Las capturas se guardan localmente con `mosquitto_sub`, pero no se almacenan todavía en InfluxDB ni en backend.

5. **No existe visualización web.**
   La señal no se muestra todavía en una interfaz React o MERN.

6. **No se aplica filtrado digital.**
   Los valores enviados son lecturas analógicas directas desde `A0`.

7. **No se realiza detección de picos ni segmentación de latidos.**
   La prueba se limita a validar adquisición y transmisión.

8. **El dispositivo no es un equipo médico certificado.**
   El sistema es un prototipo académico y no debe utilizarse para diagnóstico.

9. **La seguridad implementada es adecuada para prototipo, no para producción.**
   MQTT sobre TLS, usuario, contraseña, ACL y fingerprint mejoran la seguridad, pero un entorno real requeriría una gestión más formal.

10. **El archivo de captura no debe subirse al repositorio.**
    Las capturas reales deben tratarse de forma confidencial.

## Problemas técnicos encontrados

Durante el sprint se produjeron varios problemas técnicos relevantes:

### Configuración de MQTT TLS

La configuración de Mosquitto con TLS requirió generar certificados, configurar el listener `8883`, ajustar permisos de archivos y comprobar que el servicio arrancaba correctamente.

También fue necesario verificar que el broker escuchaba en:

```text
0.0.0.0:8883
```

### IP del hotspot móvil

El sistema depende de que el portátil y el ESP8266 estén conectados al mismo hotspot móvil.

La IP del portátil puede cambiar, por lo que se debe verificar con:

```bash
hostname -I
```

Durante las pruebas se utilizó:

```text
10.59.233.5
```

### Validación mediante fingerprint

El ESP8266 valida el certificado del broker mediante fingerprint.

Si se regenera el certificado, la fingerprint debe actualizarse en el firmware.

### Fallo de publicación por tamaño del payload

Al ampliar el payload JSON, MQTT conectaba correctamente pero `publish()` devolvía `false`.

El monitor serie mostraba:

```text
mqtt_connected=true
mqtt_state=0
published=false
```

La causa probable fue que el payload superaba el tamaño de buffer por defecto de `PubSubClient`.

Se corrigió añadiendo:

```cpp
mqttClient.setBufferSize(512);
```

Tras esta modificación, la publicación funcionó correctamente y la OLED mostró `PUB:OK`.

## Decisiones técnicas tomadas

Durante el sprint se han tomado las siguientes decisiones:

| Decisión                         | Justificación                                                     |
| -------------------------------- | ----------------------------------------------------------------- |
| Usar PlatformIO                  | Facilita la gestión del firmware y dependencias.                  |
| Usar ESP8266/Wemos D1            | Es la placa disponible en el dispositivo físico.                  |
| Leer desde `A0`                  | Es la entrada analógica disponible para la salida del ECG-SENSOR. |
| Mantener `lead = unknown`        | No se ha validado todavía la derivación clínica concreta.         |
| Usar MQTT                        | Es adecuado para comunicación ligera en sistemas IoT.             |
| Usar MQTT sobre TLS              | Mejora la confidencialidad de señales potencialmente sensibles.   |
| Usar usuario y contraseña MQTT   | Evita conexiones anónimas al broker.                              |
| Usar ACL                         | Limita permisos sobre el topic del dispositivo.                   |
| Usar fingerprint                 | Permite validar el broker esperado desde el ESP8266.              |
| Usar `session_id` y `subject_id` | Permite diferenciar capturas sin datos personales.                |
| No subir `secrets.h`             | Evita exponer credenciales reales.                                |
| No subir capturas reales         | Protege datos de señal potencialmente sensibles.                  |
| Publicar cada 100 ms             | Reduce carga en el prototipo durante las pruebas iniciales.       |
| Documentar limitaciones          | Evita presentar la prueba como validación clínica.                |

## Documentación generada

Durante el Sprint 2 se han generado o actualizado los siguientes documentos:

| Documento                                                 | Finalidad                                                      |
| --------------------------------------------------------- | -------------------------------------------------------------- |
| `docs/architecture/comunicacion_dispositivo_ecg.md`       | Describe la arquitectura de comunicación del dispositivo.      |
| `docs/security/mqtt_tls_seguridad.md`                     | Justifica las medidas de seguridad aplicadas a MQTT sobre TLS. |
| `firmware/ecg-device/README.md`                           | Explica configuración, ejecución y pruebas del firmware.       |
| `docs/tests/prueba_integrada_dispositivo_ecg_mqtt_tls.md` | Documenta la prueba funcional integrada.                       |
| `docs/tests/primera_captura_ecg_real_holter.md`           | Documenta la primera captura técnica real con el Holter.       |
| `docs/sprints/planificacionSprint02.md`                   | Documenta el cierre y resultados del Sprint 2.                 |

## Criterios de aceptación

Los criterios de aceptación del Sprint 2 se consideran cumplidos:

| Criterio                                                      | Estado   |
| ------------------------------------------------------------- | -------- |
| Existe una estructura `firmware/` organizada                  | Cumplido |
| El proyecto PlatformIO compila correctamente                  | Cumplido |
| El firmware puede cargarse en el dispositivo                  | Cumplido |
| Se verifica lectura desde `A0`                                | Cumplido |
| Se documenta el rango inicial de valores observado            | Cumplido |
| Se documentan los componentes principales del dispositivo ECG | Cumplido |
| Se documenta la función de los electrodos `R`, `L` y `F`      | Cumplido |
| El dispositivo se conecta a una red WiFi                      | Cumplido |
| Se define un formato inicial de mensaje ECG                   | Cumplido |
| Se envían muestras mediante MQTT                              | Cumplido |
| Se asegura la comunicación mediante MQTT sobre TLS            | Cumplido |
| Se realiza una prueba funcional integrada                     | Cumplido |
| Se realiza una primera captura técnica real                   | Cumplido |
| Se documenta el cierre del sprint                             | Cumplido |

## Retrospectiva

### Qué ha ido bien

* Se ha conseguido avanzar desde el dataset público hacia el dispositivo físico real.
* El firmware compila y se carga correctamente.
* La pantalla OLED facilita la depuración del estado del dispositivo.
* La comunicación MQTT funciona correctamente.
* La comunicación se ha reforzado mediante TLS.
* Se han incluido identificadores pseudónimos en el payload.
* Se ha realizado una primera captura técnica real con electrodos colocados.
* Se han evitado datos personales y credenciales en el repositorio.
* Se ha documentado el sistema de forma detallada.

### Qué ha costado más

* Configurar Mosquitto con TLS.
* Ajustar permisos de certificados y archivos de configuración.
* Entender la relación entre IP, certificado y fingerprint.
* Depurar errores de conexión MQTT TLS.
* Detectar que el fallo final de publicación se debía al tamaño del payload.
* Diferenciar frecuencia de adquisición y frecuencia efectiva de publicación.
* Interpretar los datos capturados sin considerarlos todavía señal clínica validada.

### Qué se puede mejorar

* Reducir los logs por monitor serie durante capturas reales.
* Publicar muestras por lotes en lugar de una única muestra cada 100 ms.
* Crear scripts locales para analizar capturas sin subir datos reales.
* Guardar capturas en un formato más cómodo para análisis posterior.
* Mejorar la estabilidad de contacto de electrodos.
* Estudiar filtrado básico de señal.
* Integrar recepción MQTT con un backend.
* Estudiar almacenamiento temporal en InfluxDB.
* Preparar visualización gráfica de la señal.

## Propuesta para el Sprint 3

Para el Sprint 3 se propone avanzar desde la adquisición y transmisión básica hacia la recepción, almacenamiento y visualización inicial de la señal.

Posibles tareas:

1. Crear un receptor MQTT en backend o servicio Python.
2. Parsear mensajes ECG recibidos desde MQTT.
3. Guardar muestras en una estructura temporal controlada.
4. Estudiar integración con InfluxDB para series temporales.
5. Crear scripts locales de análisis de capturas.
6. Visualizar la señal capturada en una gráfica.
7. Estudiar filtrado básico de señal.
8. Analizar calidad de señal y detección preliminar de picos.
9. Mejorar el formato de publicación mediante paquetes de muestras.
10. Comparar la señal real capturada con las señales del dataset público del Sprint 1.

## Conclusiones del sprint

El Sprint 2 ha permitido construir una primera versión funcional del dispositivo ECG dentro del TFG.

Se ha validado la lectura analógica desde `A0`, la visualización local mediante pantalla OLED, la conexión WiFi, la transmisión de muestras mediante MQTT y la comunicación segura mediante MQTT sobre TLS.

Además, se ha realizado una primera captura técnica real con electrodos colocados. Esta captura no tiene validez clínica ni permite realizar diagnóstico médico, pero demuestra que el prototipo es capaz de adquirir valores reales y transmitirlos de forma segura hacia un broker Mosquitto.

El sprint también ha permitido detectar y resolver problemas técnicos relevantes, como la configuración de TLS, la validación mediante fingerprint y el tamaño del payload MQTT.

En conjunto, el Sprint 2 cumple su objetivo principal: pasar de una fase basada únicamente en datos públicos a una primera integración funcional con el dispositivo físico real, dejando preparada la base para los siguientes sprints centrados en recepción, almacenamiento, visualización y análisis de señal ECG.