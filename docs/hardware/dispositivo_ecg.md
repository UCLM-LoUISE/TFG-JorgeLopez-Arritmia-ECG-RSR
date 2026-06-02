# Dispositivo ECG

## Objetivo del documento

Este documento describe el hardware disponible para la captura experimental de señales ECG dentro del TFG.

El objetivo es dejar constancia de los componentes principales del dispositivo físico, su relación con el firmware desarrollado en el Sprint 2 y las limitaciones iniciales que deben tenerse en cuenta antes de integrar la señal real con el sistema de información y con los modelos de aprendizaje automático.

Esta documentación forma parte del Sprint 2, centrado en la programación inicial del dispositivo ECG y en la adquisición básica de señal real.

## Contexto dentro del TFG

Durante el Sprint 1 se trabajó con un dataset público de señales ECG procedente de Kaggle, concretamente con archivos derivados de MIT-BIH ya segmentados y preprocesados. Esa fase permitió validar el pipeline inicial de exploración, preparación, entrenamiento y evaluación de modelos clásicos de aprendizaje automático.

En el Sprint 2 se comienza a trabajar con el dispositivo físico de adquisición ECG. El objetivo no es todavía realizar clasificación automática en tiempo real, sino avanzar en la captura de señal real desde el hardware, preparar la estructura de firmware y dejar lista la base para futuras fases de comunicación, almacenamiento y visualización.

## Descripción general del dispositivo

El dispositivo disponible es un sistema portátil de adquisición ECG compuesto por:

* un ECG-SENSOR;
* un microcontrolador compatible con ESP8266/Wemos D1;
* una pantalla integrada;
* alimentación mediante USB-C;
* un cable de tres electrodos identificado como `R`, `L` y `F`;
* firmware desarrollado mediante PlatformIO y framework Arduino.

La arquitectura física inicial puede resumirse así:

```text
Electrodos R / L / F
        ↓
ECG-SENSOR
        ↓
Salida analógica del sensor
        ↓
Pin A0 del ESP8266/Wemos D1
        ↓
Firmware del dispositivo
```

En esta primera fase, la señal procedente del ECG-SENSOR se lee mediante el pin analógico `A0`.

## Componentes principales

### ECG-SENSOR

El ECG-SENSOR es el módulo encargado de recibir la señal procedente de los electrodos y entregar una salida analógica que puede ser leída por el microcontrolador.

En la versión actual del firmware, esta salida se adquiere mediante el pin `A0`.

Por el momento, el sensor se tratará como una fuente analógica de señal ECG. No se asume todavía de forma definitiva que la salida corresponda clínicamente a una derivación concreta como `Lead I` o `Lead II`, ya que esa interpretación depende de la configuración interna del ECG-SENSOR y de la disposición real de los electrodos.

### Microcontrolador ESP8266/Wemos D1

El dispositivo utiliza una placa compatible con ESP8266/Wemos D1.

Para el desarrollo del firmware se ha creado un proyecto PlatformIO en:

```text
firmware/ecg-device/
```

La configuración inicial del proyecto es:

```ini
platform = espressif8266
board = d1_mini
framework = arduino
```

La placa se ha configurado en PlatformIO como `WeMos D1 R2 and mini`.

El ESP8266 permite la programación del firmware y la futura conexión WiFi del dispositivo. En este sprint se ha verificado inicialmente la lectura analógica desde `A0`.

### Pantalla integrada

El dispositivo dispone de una pantalla integrada.

En esta fase todavía no se utiliza como parte principal de la prueba, ya que el objetivo inicial es validar la lectura analógica por monitor serie. En fases posteriores podrá utilizarse para mostrar información básica del estado del dispositivo, como conexión WiFi, lectura instantánea de señal o estado de envío de datos.

### Alimentación

El dispositivo se alimenta mediante cable USB-C.

Durante las pruebas iniciales, el USB-C se utiliza tanto para alimentar el dispositivo como para cargar el firmware y abrir el monitor serie desde el ordenador.

### Cable de electrodos R/L/F

El dispositivo dispone de un cable de tres electrodos identificados como:

```text
R
L
F
```

Estos identificadores se interpretan como electrodos físicos y no como clases de clasificación del modelo.

Una interpretación habitual en sistemas de derivaciones de miembros es:

```text
R = Right / brazo derecho
L = Left / brazo izquierdo
F = Foot / pierna izquierda
```

Con estos electrodos pueden definirse derivaciones de miembros como:

```text
Lead I   = L - R
Lead II  = F - R
Lead III = F - L
```

Esta relación es importante porque permite conectar el dispositivo físico con las derivaciones ECG que se podrán analizar en fases posteriores del TFG.

## Diferencia entre electrodos, derivaciones y clases

Es importante diferenciar tres conceptos:

| Concepto         | Significado                                        | Ejemplo                         |
| ---------------- | -------------------------------------------------- | ------------------------------- |
| Electrodo        | Punto físico de contacto con el cuerpo             | `R`, `L`, `F`                   |
| Derivación       | Diferencia de potencial calculada entre electrodos | `Lead I`, `Lead II`, `Lead III` |
| Clase del modelo | Categoría que predice el clasificador              | `N`, `S`, `V`, `F`, `Q`         |

Las clases `N`, `S`, `V`, `F` y `Q` utilizadas en el Sprint 1 no son canales ni derivaciones. Son etiquetas de clasificación de latidos ECG.

Por tanto, no debe confundirse:

```text
Clase 1 = S
Clase 2 = V
```

con:

```text
Canal 1
Canal 2
Lead I
Lead II
```

## Lectura analógica inicial desde A0

La primera prueba funcional del dispositivo se ha centrado en verificar que el firmware puede leer valores analógicos desde el pin `A0`.

El firmware utilizado se encuentra en:

```text
firmware/ecg-device/src/main.cpp
```

La lectura se realiza mediante:

```cpp
analogRead(A0)
```

El firmware muestra por monitor serie:

* índice de muestra;
* tiempo transcurrido en milisegundos;
* valor leído desde `A0`.

La frecuencia de muestreo inicial se configuró aproximadamente a 100 Hz, realizando una lectura cada 10 ms.

## Resultado inicial observado

Durante la prueba inicial se observaron valores variables en el monitor serie.

Ejemplo de salida:

```text
sample=6076, time_ms=61834, A0=538
sample=6077, time_ms=61844, A0=516
sample=6078, time_ms=61854, A0=538
sample=6079, time_ms=61864, A0=516
```

El rango aproximado observado fue:

```text
A0 ≈ 512 - 542
```

Los valores no permanecieron saturados en `0` ni en `1023`, por lo que se considera verificada la lectura analógica básica desde `A0`.

## Interpretación de la prueba

La prueba realizada permite confirmar que:

* el firmware puede cargarse correctamente en el dispositivo;
* el proyecto PlatformIO compila y permite subir el firmware;
* el monitor serie recibe datos de forma continua;
* el pin `A0` devuelve valores analógicos variables;
* la frecuencia de muestreo inicial es aproximadamente de 100 Hz;
* el dispositivo está preparado para avanzar hacia pruebas de conectividad y transmisión de datos.

Sin embargo, esta prueba no permite afirmar todavía que:

* la señal capturada tenga calidad clínica suficiente;
* la forma de onda sea una señal ECG limpia;
* la señal corresponda de forma definitiva a `Lead I` o `Lead II`;
* el dispositivo esté preparado para clasificar arritmias en tiempo real.

## Relación con Lead I y Lead II

El cable de tres electrodos permite estudiar la relación teórica con derivaciones de miembros, especialmente:

```text
Lead I  = L - R
Lead II = F - R
```

Estas derivaciones son relevantes para el trabajo posterior con señales reales, especialmente si el sistema final debe trabajar con un Holter o dispositivo de varias derivaciones.

No obstante, en el estado actual del Sprint 2, la salida analógica leída por `A0` se documenta como:

```text
Señal analógica procedente del ECG-SENSOR
```

y no como una derivación clínica confirmada.

La confirmación de la derivación concreta dependerá de:

* la documentación interna del ECG-SENSOR;
* la configuración real del circuito;
* la colocación de los electrodos;
* pruebas posteriores de visualización de la señal;
* comparación de la forma de onda capturada con señales ECG conocidas.

## Ubicación del firmware

El firmware inicial del dispositivo se encuentra en:

```text
firmware/ecg-device/
```

La documentación específica del firmware se encuentra en:

```text
firmware/ecg-device/README.md
```

En ese documento se describen la estructura del proyecto PlatformIO, los comandos básicos de compilación, subida al dispositivo y apertura del monitor serie.

## Limitaciones actuales

Las principales limitaciones identificadas en esta fase son:

* solo se ha verificado la lectura analógica básica desde `A0`;
* todavía no se ha validado la calidad de la señal ECG capturada;
* no se ha confirmado clínicamente la derivación concreta de la señal;
* todavía no se ha implementado la conexión WiFi;
* todavía no se ha implementado el envío mediante MQTT o API;
* todavía no se almacena la señal en una base de datos temporal;
* todavía no se integra la señal real con los modelos entrenados en el Sprint 1;
* todavía no se visualiza la señal en la plataforma web.

Estas limitaciones son coherentes con el estado actual del Sprint 2, cuyo objetivo inicial es validar la adquisición básica y preparar el camino para la comunicación del dispositivo con el sistema.

## Trabajo posterior

Las siguientes tareas del Sprint 2 y de sprints posteriores podrán centrarse en:

* conexión WiFi mediante hotspot del teléfono móvil;
* definición de un formato de muestras ECG;
* envío de muestras mediante MQTT o API;
* recepción de datos desde el backend;
* almacenamiento de muestras en InfluxDB u otra base de datos temporal;
* visualización básica de la señal;
* análisis de calidad de la señal capturada;
* estudio de la correspondencia con derivaciones como `Lead I` y `Lead II`;
* integración futura con modelos de aprendizaje automático;
* segmentación de latidos sobre señal real;
* clasificación automática de ritmos cardíacos en fases posteriores.

## Conclusión

El dispositivo ECG queda documentado como una primera plataforma física de adquisición de señal real para el TFG.

En esta fase se ha identificado el hardware principal, se ha documentado el cable de electrodos `R`, `L` y `F`, se ha explicado su relación teórica con derivaciones de miembros y se ha verificado la lectura analógica inicial desde `A0`.

Este avance permite continuar el Sprint 2 con las tareas de conectividad WiFi, formato de muestras y transmisión inicial de datos hacia el sistema de información.
