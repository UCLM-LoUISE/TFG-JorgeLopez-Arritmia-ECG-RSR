# Firmware del dispositivo ECG

Este directorio contiene el firmware inicial del dispositivo ECG utilizado en el TFG.

El objetivo de esta primera versión es preparar la estructura de desarrollo del firmware, comprobar que el proyecto compila correctamente con PlatformIO y validar una primera lectura analógica desde el ECG-SENSOR mediante el pin `A0`.

## Placa utilizada

El proyecto está configurado con PlatformIO para una placa compatible con ESP8266/Wemos D1.

Configuración principal:

```ini
platform = espressif8266
board = d1_mini
framework = arduino
```

La placa utilizada se ha configurado en PlatformIO como `WeMos D1 R2 and mini`.

## Estructura del proyecto

```text
firmware/
└── ecg-device/
    ├── include/
    ├── lib/
    ├── src/
    │   └── main.cpp
    ├── test/
    ├── platformio.ini
    └── README.md
```

## Lectura analógica inicial

La primera prueba de adquisición lee la señal procedente del ECG-SENSOR mediante el pin analógico `A0`.

El firmware muestra por monitor serie la siguiente información:

* índice de muestra;
* tiempo en milisegundos;
* valor leído desde `A0`.

La frecuencia de muestreo inicial configurada es aproximadamente de 100 Hz, equivalente a una lectura cada 10 ms.

## Resultado inicial observado

Durante la prueba inicial se verificó que el firmware podía leer valores analógicos desde `A0`.

Se observaron valores variables aproximadamente en el rango:

```text
A0 ≈ 512 - 542
```

Este resultado permite confirmar que el firmware está leyendo correctamente desde la entrada analógica, aunque no supone todavía una validación clínica de la señal ECG.

## Comandos básicos

Los siguientes comandos deben ejecutarse desde el directorio:

```text
firmware/ecg-device/
```

Compilar el firmware:

```bash
pio run
```

Subir el firmware al dispositivo:

```bash
pio run --target upload
```

Abrir el monitor serie:

```bash
pio device monitor
```

## Nota sobre la señal ECG

Esta primera prueba valida únicamente la adquisición analógica básica desde `A0`.

En esta fase todavía no se confirma que la señal capturada corresponda de forma definitiva a una derivación concreta como `Lead I` o `Lead II`. Esa interpretación dependerá de la configuración real del ECG-SENSOR y deberá analizarse en fases posteriores del proyecto.

## Trabajo posterior

Las siguientes fases del firmware podrán incluir:

* conexión WiFi mediante hotspot del teléfono móvil;
* definición del formato de muestras ECG;
* envío de muestras mediante MQTT o API;
* integración con el backend del sistema;
* almacenamiento de muestras en una base de datos temporal;
* visualización de la señal en la plataforma web;
* integración posterior con los modelos de aprendizaje automático.
