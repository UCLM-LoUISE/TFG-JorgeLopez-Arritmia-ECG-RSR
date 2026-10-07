# Visualización web de señal ECG

**Evolución del alcance, 7 de octubre de 2026:** este documento conserva los requisitos iniciales de Sprint 04. La [adenda post-tutoría](decisiones_post_tutoria_2026-10-06.md) define el objetivo posterior: Directo físico, Replay principal de MIT-BIH y capturas, RAW/FILTERED, FC/zonas y futuras predicciones temporales. Los sintéticos son un recurso de desarrollo requerido y su Replay es opcional. Las funciones nuevas no se consideran implementadas por añadirse esta nota.

## Objetivo del documento

Este documento define los requisitos iniciales del visor web de señal ECG que se desarrollará durante el Sprint 04.

El objetivo principal de esta funcionalidad es pasar de la visualización local mediante Arduino Serial Plotter a una primera visualización web funcional, capaz de representar la señal ECG real de forma clara, continua y técnicamente coherente.

La primera versión del visor no pretende ser una plataforma clínica completa ni un sistema de diagnóstico médico. Su finalidad es experimental y académica, orientada a validar el flujo de adquisición, transmisión y visualización de la señal dentro del sistema de información del TFG.

## Contexto dentro del TFG

Durante los sprints anteriores se ha trabajado en la adquisición de señal ECG mediante un dispositivo físico basado en ESP8266 / WeMos D1 mini. El dispositivo permite leer valores analógicos desde la entrada `A0`, mostrar la señal localmente mediante Arduino Serial Plotter y publicar muestras mediante MQTT sobre TLS.

En el Sprint 03 se validó que la señal podía visualizarse localmente de forma limpia, separando los valores ECG de los logs de estado del firmware. También se preparó una estructura para almacenar capturas reales en formato bruto y CSV estructurado.

El Sprint 04 inicia la plataforma web de visualización, por lo que resulta necesario definir previamente los requisitos del visor ECG web y diferenciar claramente dos modos de funcionamiento:

- visualización en directo desde el dispositivo ECG;
- visualización de capturas ECG guardadas previamente.

## Fuentes de datos del visor

El visor ECG web deberá poder trabajar con dos fuentes de datos diferenciadas.

### Modo directo

El modo directo corresponde a la visualización de la señal ECG mientras el usuario lleva colocado el dispositivo.

En este modo, la señal seguirá el siguiente flujo:

```text
ecg-device → MQTT/TLS → Broker Mosquitto → Backend/API → WebSocket → Frontend React
```

El objetivo de este modo es que la señal ECG se refleje directamente en la web sin necesidad de guardarse previamente en un archivo.

Este flujo será la ruta principal de visualización del Sprint 04.

### Modo replay o carga de capturas

El modo replay corresponde a la visualización de señales ECG almacenadas previamente.

Este modo permitirá cargar o reproducir capturas guardadas para comprobar el funcionamiento del visor web sin depender siempre del dispositivo físico, la conexión WiFi, el broker MQTT o la transmisión en tiempo real.

El formato principal para esta fase será CSV, ya que es el formato más adecuado para análisis posterior y tareas de machine learning. No obstante, también podrá valorarse el uso de JSON o TXT estructurado cuando proceda de capturas MQTT guardadas.

El flujo general del modo replay será:

```text
Captura ECG guardada → Parser CSV en Frontend React → Buffer replay → Visor ECG web
```

Este modo será secundario respecto a la visualización en directo, pero resulta útil para pruebas, demostraciones y generación de evidencias.

La primera implementación del replay se realiza en el frontend mediante un parser CSV reutilizable. Puede cargar un CSV manual desde el navegador sin depender de backend activo, y también puede pedir al backend una captura previamente guardada en `ml/data/real/`. En ambos casos las capturas reales no se suben al repositorio. La separación del parser permite valorar más adelante JSON o TXT estructurado sin duplicar el visor.

## Comportamiento de la visualización

El visor no debe acumular indefinidamente todas las muestras recibidas en pantalla.

La representación deberá seguir el comportamiento de una ventana temporal deslizante. Esto significa que la gráfica mostrará únicamente un intervalo reciente de señal, por ejemplo 5 o 10 segundos. A medida que entren nuevas muestras, las muestras más antiguas deberán salir del rango visible.

De esta forma, la visualización se aproxima al comportamiento de un monitor ECG, donde la señal reciente se mantiene visible durante un intervalo limitado y el trazado se actualiza continuamente.

Ejemplo conceptual:

```text
Ventana inicial:     muestras 1 - 200
Nueva muestra:       muestras 2 - 201
Nueva muestra:       muestras 3 - 202
...
```

El tamaño exacto de la ventana podrá ajustarse durante la implementación, pero la primera versión deberá priorizar una visualización estable y comprensible.

## Información mostrada en la interfaz

La interfaz del visor ECG web deberá mostrar, como mínimo, la siguiente información:

* identificador del dispositivo;
* identificador de sesión;
* fuente de señal o derivación disponible;
* frecuencia de adquisición;
* estado de conexión;
* modo de visualización activo;
* valor o estado actual de la señal;
* aviso de uso experimental y no diagnóstico.

El modo de visualización deberá diferenciar claramente si la señal procede del dispositivo en directo o de una captura guardada.

## Representación de la señal

En esta fase, la señal se representará como el valor digital devuelto por `analogRead(A0)`, es decir, la conversión ADC cruda de la entrada analógica `A0`.

Por tanto, la interfaz no deberá indicar que la señal está calibrada en milivoltios ni presentar los valores como mediciones clínicas. La escala vertical corresponderá inicialmente a valores digitales en rango 0-1023 obtenidos desde `A0`.

La visualización podrá inspirarse en la estética de un monitor ECG, por ejemplo mediante una cuadrícula de fondo y una línea de señal claramente visible, pero siempre dejando claro que se trata de un prototipo experimental.

## Cuadrícula visual tipo ECG

La primera versión del visor deberá incorporar una cuadrícula visual básica que facilite la lectura temporal de la señal.

Esta cuadrícula no se considerará todavía una calibración clínica oficial, ya que la señal no está convertida a milivoltios ni se ha validado como registro diagnóstico. Su función será mejorar la interpretación visual del trazado dentro del prototipo web.

La cuadrícula deberá cumplir los siguientes criterios:

* no dificultar la visualización de la señal;
* mantener contraste suficiente con el trazado ECG;
* permitir apreciar la evolución temporal de la señal;
* poder ajustarse en futuras versiones si se calibra la señal.

## Requisitos funcionales iniciales

Los requisitos funcionales mínimos del visor ECG web son los siguientes:

* permitir visualizar señal ECG en tiempo real desde el dispositivo;
* permitir visualizar capturas ECG guardadas previamente;
* representar la señal mediante una ventana temporal deslizante;
* evitar la acumulación indefinida de muestras en pantalla;
* mostrar el estado de conexión;
* mostrar metadatos básicos del dispositivo y de la sesión;
* diferenciar entre modo directo y modo replay;
* indicar que la señal se muestra como lectura digital `analogRead(A0)` / ADC crudo;
* incluir aviso de finalidad experimental y no diagnóstica.

## Requisitos no funcionales iniciales

Los requisitos no funcionales iniciales son los siguientes:

* la visualización debe ser suficientemente fluida para observar la evolución de la señal;
* la interfaz debe ser sencilla y comprensible;
* el visor debe poder ejecutarse en local durante el desarrollo;
* la arquitectura debe permitir futuras mejoras sin rehacer el componente completo;
* el sistema no debe exponer credenciales MQTT en el frontend;
* el visor debe poder reutilizarse para señal en directo y para capturas guardadas.

## Limitaciones actuales

La señal capturada procede de un prototipo experimental y se obtiene mediante lectura analógica en `A0`.

En esta fase existen varias limitaciones:

* la señal se representa como lectura digital `analogRead(A0)` / ADC crudo;
* no existe calibración en milivoltios;
* la derivación clínica exacta no está confirmada de forma definitiva;
* no se realiza todavía filtrado digital avanzado;
* no se realiza detección automática robusta de complejos QRS;
* la estimación de intervalo R-R y pulso es experimental y no validada;
* no se integra todavía el modelo de machine learning en la web;
* el visor no tiene finalidad diagnóstica.

Estas limitaciones deberán documentarse también en las evidencias del sprint para evitar interpretar el prototipo como un dispositivo médico validado.

## Relación con la arquitectura del sistema

El visor ECG web forma parte de la plataforma interactiva prevista en el TFG.

La arquitectura prevista para el modo directo será:

```text
Electrodos
    ↓
ECG-SENSOR
    ↓
ESP8266 / WeMos D1 mini
    ↓
MQTT/TLS
    ↓
Broker Mosquitto
    ↓
Backend / API
    ↓
WebSocket
    ↓
Frontend React
    ↓
Visor ECG web
```

De forma paralela, el sistema podrá almacenar capturas reales para su análisis posterior:

```text
MQTT / Backend
    ↓
TXT / JSON / CSV / InfluxDB
    ↓
Replay o carga de capturas
    ↓
Visor ECG web
```

El almacenamiento no será obligatorio para visualizar la señal en directo. La ruta principal del Sprint 04 será la visualización en vivo desde el dispositivo hasta la web.

## Arquitectura MQTT, backend y frontend

La visualización web de señal ECG requiere una arquitectura que permita transportar las muestras desde el dispositivo físico hasta el navegador de forma ordenada, segura y ampliable.

El dispositivo ECG publica las muestras en un broker MQTT mediante MQTT sobre TLS. Sin embargo, el frontend web no se conectará directamente al broker MQTT. En su lugar, se utilizará un backend intermedio encargado de recibir los mensajes MQTT, normalizar el formato de datos y reenviar las muestras al frontend mediante WebSocket.

Esta separación evita exponer credenciales MQTT en el navegador y permite que el backend actúe como punto central para futuras funciones, como almacenamiento, filtrado, cálculo de intervalo R-R, estimación de pulso o inferencia mediante modelos de machine learning.

### Ruta principal de visualización en directo

La ruta principal del Sprint 04 corresponde a la visualización en directo de la señal ECG mientras el usuario lleva colocado el dispositivo.

El flujo previsto es el siguiente:

```text
Electrodos
    ↓
ECG-SENSOR
    ↓ señal analógica
ESP8266 / WeMos D1 mini
    ↓ MQTT/TLS
Broker Mosquitto
    ↓ cliente MQTT
Backend / API
    ↓ WebSocket
Frontend React
    ↓
Visor ECG web
```

En esta ruta, el almacenamiento no es obligatorio para poder visualizar la señal. El objetivo es que las muestras publicadas por el `ecg-device` lleguen al backend y se reenvíen al frontend para su representación en una ventana temporal deslizante.

### Ruta secundaria de replay o carga de capturas

Además de la visualización en directo, el sistema deberá permitir visualizar capturas ECG guardadas previamente.

Esta ruta será secundaria respecto al flujo en directo, pero resultará útil para pruebas, demostraciones y generación de evidencias cuando el dispositivo físico no esté conectado.

El flujo previsto para el modo replay será:

```text
Capturas ECG guardadas
    ↓
CSV / JSON / TXT estructurado
    ↓
Backend o módulo de carga
    ↓
Frontend React
    ↓
Visor ECG web
```

El formato principal para esta fase será CSV, ya que facilita el análisis posterior y la integración con procesos de machine learning. No obstante, también se podrá valorar el uso de JSON o TXT estructurado cuando proceda de capturas MQTT.

### Papel del backend

El backend actuará como puente entre la adquisición de datos y la interfaz web.

Sus responsabilidades iniciales serán:

- conectarse al broker Mosquitto como cliente MQTT;
- suscribirse al topic de muestras ECG;
- recibir los mensajes publicados por el dispositivo;
- validar o normalizar el formato mínimo de las muestras;
- reenviar las muestras al frontend mediante WebSocket;
- gestionar el estado de conexión;
- evitar que el frontend tenga acceso directo a credenciales MQTT.

En fases posteriores, el backend podrá ampliarse para incorporar almacenamiento, preprocesamiento, cálculo de características, integración con modelos de machine learning o consulta de sesiones anteriores.

### Papel del frontend

El frontend React será responsable de representar la señal ECG recibida desde el backend.

Sus responsabilidades iniciales serán:

- conectarse al backend mediante WebSocket;
- recibir muestras ECG en tiempo real;
- mantener un buffer temporal de muestras;
- representar la señal mediante una ventana temporal deslizante;
- mostrar el estado de conexión;
- mostrar metadatos básicos del dispositivo y de la sesión;
- diferenciar entre modo directo y modo replay;
- indicar que la señal corresponde a valores ADC crudos no calibrados en mV.

El componente de visualización deberá diseñarse de forma que pueda reutilizarse tanto para señal recibida en directo como para capturas cargadas previamente.

### Formato mínimo de mensaje hacia el frontend

El backend enviará al frontend mensajes con una estructura compatible con el payload MQTT actual.

Un ejemplo de mensaje individual será:

```json
{
  "mode": "live",
  "device_id": "ecg_001",
  "session_id": "session_001",
  "subject_id": "subject_001",
  "source": "A0",
  "lead": "unknown",
  "sample_index": 125,
  "time_ms": 12345,
  "acquisition_sampling_rate_hz": 200,
  "publish_interval_ms": 100,
  "value": 532
}
```

El campo `mode` permitirá diferenciar si la señal procede del modo directo o del modo replay.

En modo replay, el mensaje podrá mantener la misma estructura, cambiando únicamente el valor de `mode`:

```json
{
  "mode": "replay",
  "device_id": "ecg_001",
  "session_id": "session_001",
  "subject_id": "subject_001",
  "source": "A0",
  "lead": "unknown",
  "sample_index": 125,
  "time_ms": 12345,
  "acquisition_sampling_rate_hz": 200,
  "publish_interval_ms": 100,
  "value": 532
}
```

Mantener una estructura común permitirá que el visor web no dependa de si la señal procede del dispositivo en directo o de una captura guardada.

### Topics MQTT iniciales

El topic principal utilizado para muestras individuales será:

```text
ecg/devices/ecg_001/samples
```

Este topic representa las muestras ECG publicadas por el dispositivo `ecg_001`.

Como mejora futura, si se implementa publicación por lotes de muestras, se podrá utilizar un topic específico:

```text
ecg/devices/ecg_001/batches
```

Durante el Sprint 04, la arquitectura se centrará en el topic de muestras individuales, dejando el soporte por lotes como ampliación posterior.

### Separación entre visualización y almacenamiento

El almacenamiento de datos será una rama opcional y paralela dentro del sistema.

La visualización en directo no deberá depender de que los datos se guarden previamente en TXT, JSON, CSV o InfluxDB. Esta decisión es importante para que el visor web pueda mostrar la señal en tiempo real cuando el usuario lleve colocado el dispositivo ECG.

El almacenamiento se utilizará para:

- conservar capturas experimentales;
- generar evidencias;
- analizar sesiones posteriormente;
- preparar datos reales para machine learning;
- permitir el modo replay o carga de capturas.

Por tanto, se diferencian dos rutas:

```text
Ruta directa:
ecg-device → MQTT/TLS → Backend/API → WebSocket → Frontend React

Ruta de almacenamiento/replay:
MQTT/Backend → TXT/JSON/CSV/InfluxDB → Replay/Carga → Frontend React
```

### Relación con machine learning

La integración con modelos de machine learning no forma parte del núcleo de esta issue.

No obstante, la arquitectura se plantea de forma que en sprints posteriores pueda incorporarse un servicio de inferencia conectado al backend. Este servicio podrá recibir fragmentos de señal, aplicar preprocesamiento y devolver una predicción o resultado al frontend.

La ruta futura podría ser:

```text
Backend/API → Servicio ML → Predicción → Frontend React
```

Durante el Sprint 04, esta parte queda documentada como fase futura para no bloquear la visualización web inicial.

### Decisión de arquitectura adoptada

Para el Sprint 04 se adopta la siguiente decisión técnica:

```text
El frontend no se conectará directamente al broker MQTT.
```

En su lugar, se utilizará un backend intermedio que actuará como cliente MQTT y servidor WebSocket.

Esta decisión permite:

- proteger credenciales MQTT;
- separar adquisición y presentación;
- centralizar la normalización de mensajes;
- facilitar el modo replay;
- preparar futuras fases de almacenamiento, procesamiento e inferencia;
- mantener un visor web reutilizable para señal en directo y capturas guardadas.

## Criterios mínimos de funcionamiento

La primera versión del visor ECG web se considerará válida si cumple los siguientes criterios:

* la web muestra una señal ECG recibida desde el backend;
* la señal se actualiza de forma continua;
* la gráfica utiliza una ventana temporal deslizante;
* las muestras antiguas desaparecen del rango visible al entrar nuevas muestras;
* la interfaz diferencia entre modo directo y modo replay;
* se muestra información básica del dispositivo y de la sesión;
* se indica que la señal corresponde a valores ADC crudos;
* se incluye un aviso de prototipo experimental y no diagnóstico;
* la visualización puede probarse con señal en directo o con una captura guardada.

## Relación con sprints posteriores

Este documento define la base del visor ECG web, pero no agota el desarrollo de la plataforma.

En sprints posteriores se podrán incorporar mejoras como:

* publicación por lotes de muestras MQTT;
* filtrado o suavizado de la señal;
* mejora de la estimación experimental de intervalo R-R;
* mejora de la estimación de pulso aproximado;
* almacenamiento temporal en InfluxDB;
* carga avanzada de sesiones;
* integración con modelos de machine learning;
* visualización de predicciones;
* mejora estética de la interfaz;
* comparación entre señal cruda y señal procesada.

Por tanto, el Sprint 04 se centra en obtener una primera visualización web funcional y trazable, dejando preparada la evolución hacia análisis avanzado e integración con modelos predictivos.
