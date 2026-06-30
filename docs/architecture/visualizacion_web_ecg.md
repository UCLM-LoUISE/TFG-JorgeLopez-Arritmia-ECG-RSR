# Visualización web de señal ECG

## Objetivo

Definir los requisitos iniciales del visor ECG web del Sprint 04.

## Fuentes de datos

El visor deberá poder trabajar con dos fuentes de datos:

- Modo directo: señal recibida en vivo desde el dispositivo ECG mediante MQTT, backend y WebSocket.
- Modo replay: señal cargada o reproducida desde capturas ECG guardadas previamente.

## Modo directo

La señal se recibirá desde el `ecg-device` a través del flujo:

`ecg-device` → MQTT/TLS → Mosquitto → backend/API → WebSocket → frontend React.

Este modo permitirá visualizar la señal ECG mientras el usuario lleva colocado el dispositivo.

## Modo replay

El visor también deberá poder reproducir capturas ECG guardadas previamente, usando inicialmente CSV como formato principal. Se podrá valorar el uso de JSON o TXT estructurado si procede de capturas MQTT.

## Ventana temporal deslizante

La señal no se acumulará indefinidamente en pantalla. El visor mostrará únicamente una ventana temporal reciente, por ejemplo de 5 o 10 segundos. Al entrar nuevas muestras, las muestras más antiguas saldrán del rango visible.

## Metadatos mínimos

La interfaz deberá mostrar, al menos:

- Identificador del dispositivo.
- Identificador de sesión.
- Fuente o derivación disponible.
- Frecuencia de adquisición.
- Estado de conexión.
- Modo de visualización: directo o replay.

## Limitaciones

La señal se mostrará inicialmente como valor ADC crudo procedente de la entrada A0. No se considerará una señal calibrada en mV.

El visor tendrá finalidad experimental y no diagnóstica.

## Criterios mínimos de funcionamiento

- La web muestra señal ECG en una ventana temporal deslizante.
- La señal no se acumula indefinidamente.
- Se distingue entre modo directo y modo replay.
- Se indica que la señal está en ADC crudo.
- Se muestra el estado de conexión.