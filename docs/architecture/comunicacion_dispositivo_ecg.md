# Arquitectura de comunicación del dispositivo ECG

## Objetivo del documento

Este documento describe la arquitectura de comunicación entre el dispositivo ECG físico y el sistema de información desarrollado en el TFG.

El objetivo es explicar cómo se conectan los distintos componentes del sistema: adquisición de señal desde el ECG-SENSOR, lectura analógica mediante el ESP8266/Wemos D1, visualización local en pantalla OLED, conexión WiFi mediante hotspot del teléfono móvil, transmisión mediante MQTT y futura integración con backend, almacenamiento, visualización web y modelos de aprendizaje automático.

Esta documentación forma parte del Sprint 2, centrado en la programación inicial del dispositivo ECG y en la transmisión de muestras reales mediante MQTT.

## Relación con otros documentos

Este documento no sustituye a la documentación específica del hardware, del formato de mensajes ni del firmware. Su objetivo es ofrecer una visión global de la arquitectura de comunicación.

La documentación detallada del hardware se encuentra en:

```text
docs/hardware/dispositivo_ecg.md
```

En ese documento se describen los componentes físicos del dispositivo, el ECG-SENSOR, la placa ESP8266/Wemos D1, la pantalla integrada, la alimentación USB-C, los electrodos `R`, `L` y `F`, la lectura inicial desde `A0` y la relación teórica con `Lead I` y `Lead II`.

La definición del formato de mensajes ECG se encuentra en:

```text
docs/architecture/formato_muestras_ecg.md
```

En ese documento se define el formato JSON utilizado para representar las muestras ECG, el topic MQTT propuesto y los campos principales de cada mensaje.

La documentación específica del firmware se encuentra en:

```text
firmware/ecg-device/README.md
```

En ese documento se describe la estructura del proyecto PlatformIO, la placa utilizada, los comandos de compilación, subida al dispositivo y apertura del monitor serie.

## Contexto dentro del TFG

Durante el Sprint 1 se trabajó con un dataset público de señales ECG procedente de Kaggle, derivado de MIT-BIH. Ese dataset contenía latidos ya segmentados, preprocesados y etiquetados, por lo que permitió validar una primera fase experimental con modelos clásicos de aprendizaje automático.

En el Sprint 2 se cambia el foco hacia el dispositivo físico. El objetivo principal ya no es entrenar modelos, sino comenzar la integración real del sistema de adquisición ECG.

En esta fase se trabaja con un dispositivo basado en:

* ECG-SENSOR;
* placa compatible con ESP8266/Wemos D1;
* entrada analógica `A0`;
* pantalla OLED integrada;
* cable de tres electrodos `R`, `L` y `F`;
* conexión WiFi mediante hotspot del teléfono móvil;
* transmisión de muestras mediante MQTT.

## Arquitectura general

La arquitectura inicial de comunicación se plantea de la siguiente forma:

```text
Electrodos R/L/F
      ↓
ECG-SENSOR
      ↓
Salida analógica
      ↓
ESP8266/Wemos D1
      ↓
Lectura desde A0
      ↓
Firmware del dispositivo
      ↓
Pantalla OLED de estado
      ↓
WiFi mediante hotspot móvil
      ↓
MQTT
      ↓
Broker Mosquitto de pruebas
      ↓
Backend futuro
      ↓
Almacenamiento futuro
      ↓
Visualización web futura
      ↓
Integración posterior con modelos ML
```

Esta arquitectura permite separar claramente la adquisición física de la señal, la comunicación del dispositivo y el procesamiento posterior dentro del sistema de información.

## Flujo de adquisición y transmisión

El flujo funcional del Sprint 2 es el siguiente:

1. Los electrodos `R`, `L` y `F` capturan la señal eléctrica procedente del cuerpo.
2. El ECG-SENSOR recibe la señal procedente de los electrodos.
3. La salida analógica del ECG-SENSOR se lee desde el pin `A0` del ESP8266/Wemos D1.
4. El firmware obtiene muestras periódicas mediante `analogRead(A0)`.
5. El dispositivo muestra información básica de estado en la pantalla OLED.
6. El ESP8266 se conecta a una red WiFi compartida desde el teléfono móvil.
7. El firmware construye mensajes JSON con las muestras capturadas.
8. El dispositivo publica las muestras en un topic MQTT.
9. Un broker Mosquitto ejecutado en el portátil recibe los mensajes.
10. En fases posteriores, el backend podrá procesar, almacenar y visualizar la señal recibida.

## Componentes de la arquitectura

### Dispositivo ECG

El dispositivo ECG es el elemento físico encargado de capturar la señal y enviarla al sistema.

Está formado por el ECG-SENSOR, la placa ESP8266/Wemos D1, la pantalla OLED, la alimentación USB-C y el cable de electrodos `R`, `L` y `F`.

En este sprint, el dispositivo se utiliza como prototipo inicial de adquisición y transmisión. La señal leída se considera una señal analógica procedente del sensor, sin asumir todavía una derivación clínica concreta.

### ECG-SENSOR y lectura desde A0

El ECG-SENSOR entrega una salida analógica que se lee desde el pin `A0`.

La lectura se realiza mediante:

```cpp
analogRead(A0)
```

Durante el Sprint 2 se ha verificado que el dispositivo puede leer valores analógicos variables desde `A0`, por lo que este pin se toma como entrada inicial de adquisición.

La señal se documenta inicialmente como:

```text
source = A0
lead = unknown
```

Esto evita asumir que la señal corresponde de forma definitiva a `Lead I`, `Lead II` u otra derivación clínica sin una validación experimental posterior.

### Electrodos R, L y F

El cable disponible incluye tres electrodos identificados como:

```text
R
L
F
```

Estos elementos son electrodos físicos, no clases de clasificación ni canales del dataset.

La relación teórica con derivaciones de miembros es:

```text
Lead I   = L - R
Lead II  = F - R
Lead III = F - L
```

Esta relación será relevante en fases posteriores, especialmente cuando se estudie la correspondencia entre la señal real capturada y las derivaciones que interesan para el Holter.

### ESP8266/Wemos D1

El ESP8266/Wemos D1 actúa como unidad de adquisición y comunicación.

Sus responsabilidades dentro de la arquitectura son:

* leer la señal analógica desde `A0`;
* gestionar la conexión WiFi;
* construir mensajes JSON;
* publicar muestras mediante MQTT;
* actualizar la pantalla OLED con información de estado.

El firmware se desarrolla con PlatformIO y framework Arduino dentro del directorio:

```text
firmware/ecg-device/
```

### Pantalla OLED

La pantalla OLED integrada se utiliza como visualización local del estado del dispositivo.

Durante el Sprint 2 se ha verificado que la pantalla responde mediante I2C en la dirección:

```text
0x3C
```

La pantalla permite mostrar información básica sin depender únicamente del monitor serie:

* estado de WiFi;
* estado de MQTT;
* valor leído desde `A0`;
* estado de publicación;
* información resumida de red.

Esta pantalla no sustituye a la visualización web futura, pero resulta útil para comprobar el funcionamiento del prototipo físico durante las pruebas.

### WiFi mediante hotspot móvil

La conexión WiFi se realiza mediante la red compartida desde el teléfono móvil.

Esta decisión permite probar el dispositivo en un escenario portable, coherente con la idea de un sistema ECG conectado sin depender exclusivamente de una red fija.

Durante las pruebas, tanto el ESP8266/Wemos D1 como el portátil donde se ejecuta Mosquitto se conectan a la misma red WiFi creada por el teléfono móvil.

El flujo de red utilizado es:

```text
Teléfono móvil
      ↓
Hotspot WiFi
      ↓
ESP8266/Wemos D1
      ↓
Broker Mosquitto en portátil
```

### MQTT

MQTT es el protocolo elegido para la transmisión inicial de muestras ECG.

Se utiliza porque es ligero, está orientado a sistemas IoT y permite un modelo publicador/suscriptor adecuado para el dispositivo.

En esta arquitectura:

* el dispositivo ECG actúa como publicador;
* Mosquitto actúa como broker de pruebas;
* el sistema receptor se suscribe al topic de muestras.

El topic utilizado para muestras individuales es:

```text
ecg/devices/ecg_001/samples
```

La estructura del topic permite identificar el dominio funcional, el dispositivo y el tipo de mensaje enviado.

### Broker Mosquitto de pruebas

Durante el Sprint 2 se utiliza Mosquitto como broker MQTT local.

Mosquitto se ejecuta en el portátil conectado al mismo hotspot móvil que el dispositivo ECG.

La recepción de mensajes se comprueba mediante:

```bash
mosquitto_sub -h <IP_DEL_PORTATIL> -t "ecg/devices/ecg_001/samples" -v
```

Esta configuración permite validar que el dispositivo publica correctamente mensajes MQTT antes de integrar un backend definitivo.

Mosquitto se utiliza en este sprint como herramienta de pruebas, no como solución final de despliegue.

## Formato de mensaje

Las muestras ECG se transmiten como mensajes JSON.

Un ejemplo de payload es:

```json
{
  "device_id": "ecg_001",
  "protocol": "mqtt",
  "source": "A0",
  "lead": "unknown",
  "sample_index": 6215,
  "time_ms": 82976,
  "sampling_rate_hz": 100,
  "value": 518
}
```

Los campos principales permiten identificar el dispositivo, la fuente de señal, la derivación pendiente de confirmar, el índice de muestra, el tiempo relativo, la frecuencia de muestreo y el valor analógico leído.

La definición completa del formato se encuentra en:

```text
docs/architecture/formato_muestras_ecg.md
```

## Backend futuro

En fases posteriores, el sistema podrá incorporar un backend encargado de recibir, validar y procesar las muestras ECG.

Este backend podrá asumir funciones como:

* recibir mensajes procedentes de MQTT;
* validar el formato JSON;
* asociar muestras a una sesión de captura;
* almacenar datos temporalmente;
* enviar datos a la plataforma web;
* preparar la señal para análisis posterior.

La implementación completa del backend queda fuera del alcance de este sprint.

## Almacenamiento futuro

Para almacenar señales ECG continuas se plantea el uso futuro de una base de datos temporal, como InfluxDB.

Una posible organización sería:

| Elemento    | Valor                                           |
| ----------- | ----------------------------------------------- |
| Measurement | `ecg_samples`                                   |
| Tags        | `device_id`, `source`, `lead`                   |
| Fields      | `value`, `sample_index`, `sampling_rate_hz`     |
| Timestamp   | generado por el backend o derivado de `time_ms` |

Esto permitiría consultar la evolución temporal de la señal y preparar su posterior visualización.

La integración completa con InfluxDB queda fuera del Sprint 2.

## Visualización web futura

La plataforma web futura permitirá representar la señal ECG recibida.

Una primera visualización podría mostrar:

* eje X: tiempo o índice de muestra;
* eje Y: valor analógico;
* identificador del dispositivo;
* estado de conexión;
* frecuencia de muestreo;
* derivación asociada, cuando esté confirmada.

Esta visualización se integrará en fases posteriores dentro de la arquitectura web prevista para el sistema.

## Integración futura con modelos de aprendizaje automático

Los modelos entrenados en el Sprint 1 trabajan con latidos segmentados y preprocesados procedentes del dataset público.

La señal capturada por el dispositivo físico es diferente, ya que se obtiene como una secuencia temporal continua.

Por tanto, antes de aplicar los modelos sobre señal real será necesario abordar tareas adicionales:

* almacenamiento de señal continua;
* filtrado y limpieza de ruido;
* detección de complejos QRS;
* segmentación de latidos;
* normalización;
* adaptación del formato de entrada;
* evaluación de la calidad de señal;
* estudio de la correspondencia con derivaciones como `Lead I` y `Lead II`.

La integración con los modelos de aprendizaje automático queda fuera del alcance de este sprint.

## Decisiones técnicas adoptadas

Durante el Sprint 2 se adoptan las siguientes decisiones técnicas:

* utilizar `A0` como entrada inicial de adquisición;
* mantener `lead = unknown` hasta confirmar la derivación real;
* utilizar una frecuencia inicial de lectura aproximada de 100 Hz;
* utilizar MQTT como protocolo de transmisión inicial;
* utilizar Mosquitto como broker de pruebas;
* usar JSON como formato inicial de mensaje;
* emplear el hotspot del teléfono móvil como red WiFi de pruebas;
* utilizar la pantalla OLED como visualización local de estado.

Estas decisiones permiten validar una primera cadena funcional sin sobredimensionar el alcance del sprint.

## Limitaciones actuales

La arquitectura actual presenta varias limitaciones:

* la señal leída desde `A0` todavía no ha sido validada clínicamente;
* no se ha confirmado la correspondencia exacta con `Lead I` o `Lead II`;
* la frecuencia de muestreo se mantiene como configuración inicial de prueba;
* Mosquitto se utiliza como broker local de pruebas;
* todavía no existe backend definitivo;
* todavía no se almacena la señal en InfluxDB;
* todavía no hay visualización web;
* todavía no se aplican filtros ni segmentación de latidos;
* todavía no se integran modelos de aprendizaje automático;
* la prueba actual no tiene finalidad diagnóstica.

Estas limitaciones son coherentes con el objetivo del Sprint 2, que se centra en validar adquisición, conectividad y transmisión inicial.

## Trabajo futuro

A partir de esta arquitectura, los siguientes sprints podrán abordar:

* documentación completa de pruebas MQTT;
* prueba funcional integrada del dispositivo;
* primera captura técnica real con el Holter;
* recepción de mensajes desde un backend;
* almacenamiento en InfluxDB;
* visualización básica de la señal en la plataforma web;
* análisis de calidad de señal;
* ajuste de frecuencia de muestreo;
* filtrado básico;
* detección de QRS;
* segmentación de latidos;
* integración progresiva con modelos de aprendizaje automático.

## Conclusión

La arquitectura de comunicación del dispositivo ECG queda definida como una cadena inicial de adquisición y transmisión basada en `A0`, ESP8266/Wemos D1, pantalla OLED, WiFi mediante hotspot móvil, MQTT y broker Mosquitto de pruebas.

Esta arquitectura permite validar el funcionamiento básico del dispositivo físico y deja preparada la base para integrar posteriormente backend, almacenamiento temporal, visualización web y modelos de aprendizaje automático.
