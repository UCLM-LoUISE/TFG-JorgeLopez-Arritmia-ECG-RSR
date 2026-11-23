# Arquitectura de comunicación del dispositivo ECG

## Objetivo del documento

Este documento describe la arquitectura de comunicación actualmente utilizada entre el dispositivo ECG físico y la plataforma software desarrollada en el TFG.

El objetivo es documentar de forma coherente la cadena completa de adquisición, transmisión y visualización de señal experimental:

```text
Electrodos
    ↓
ECG-SENSOR
    ↓
Salida analógica única
    ↓
A0 del ESP8266/Wemos D1
    ↓
Firmware
    ↓
WiFi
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

La arquitectura tiene carácter experimental y no diagnóstico.

## Relación con otros documentos

La descripción detallada del hardware se encuentra en:

```text
docs/hardware/dispositivo_ecg.md
```

La definición del formato de las muestras se encuentra en:

```text
docs/architecture/formato_muestras_ecg.md
```

La documentación específica del firmware se encuentra en:

```text
firmware/ecg-device/README.md
```

La organización de las capturas reales y su diferencia respecto a los datasets públicos se documenta en:

```text
docs/data/diferencias_datos_ecg_reales_kaggle_mitbih.md
```

## Contexto dentro del TFG

El dispositivo ECG pertenece a la línea de integración tecnológica del proyecto.

Su función no es sustituir los datasets públicos utilizados para entrenamiento supervisado, sino proporcionar una fuente propia de señal experimental que permita validar:

- adquisición;
- conectividad;
- transmisión;
- almacenamiento;
- visualización;
- inferencia posterior con modelos seleccionados;
- funcionamiento extremo a extremo de la plataforma.

Las capturas propias no disponen actualmente de etiquetas clínicas de referencia y no se utilizan para calcular rendimiento clínico supervisado.

## Arquitectura física de adquisición

El dispositivo utiliza:

- tres electrodos físicos identificados como `R`, `L` y `F`;
- un módulo de adquisición `ECG-SENSOR`;
- una única salida analógica del módulo;
- un ESP8266/Wemos D1;
- la entrada analógica `A0`;
- una pantalla OLED integrada.

La cadena física es:

```text
Electrodos R / L / F
        ↓
ECG-SENSOR
        ↓
Salida analógica única
        ↓
A0
        ↓
ESP8266/Wemos D1
```

La presencia de tres electrodos **no implica la adquisición simultánea de tres derivaciones ECG**.

El microcontrolador adquiere un único canal analógico.

Por tanto, la señal se identifica actualmente como:

```text
source = A0
lead = unknown
```

La derivación concreta no está clínicamente confirmada.

## Flujo actual de adquisición y transmisión

El flujo funcional actualmente implementado es:

1. Los electrodos físicos se conectan al módulo `ECG-SENSOR`.
2. El módulo entrega una única salida analógica.
3. El ESP8266/Wemos D1 lee dicha salida mediante `analogRead(A0)`.
4. El firmware mantiene índice de muestra y tiempo relativo de adquisición.
5. La pantalla OLED muestra avisos de arranque y conexión; el refresco periódico está desactivado por defecto.
6. El ESP8266 se conecta a una red WiFi.
7. El dispositivo sincroniza la hora mediante NTP.
8. El firmware establece una conexión MQTT sobre TLS con Mosquitto.
9. Las lecturas conservadas en FIFO se publican como lotes JSON `ecg_batch`.
10. El backend Node.js recibe los mensajes MQTT.
11. El backend normaliza y reenvía la señal al navegador mediante WebSocket.
12. El frontend React/Vite representa la señal y permite trabajar con capturas almacenadas.

## ESP8266/Wemos D1

El ESP8266/Wemos D1 actúa como unidad de adquisición y comunicación.

Sus responsabilidades actuales son:

- lectura de la señal mediante `A0`;
- control temporal de la adquisición;
- conexión WiFi;
- sincronización NTP;
- comunicación MQTT sobre TLS;
- construcción del payload;
- publicación de muestras;
- actualización de la pantalla OLED.

El firmware se encuentra en:

```text
firmware/ecg-device/
```

y utiliza PlatformIO con framework Arduino.

## Pantalla OLED

La pantalla OLED se utiliza como interfaz local de estado. En #84 se mantienen los avisos de arranque y conexión, pero el refresco periódico se desactiva por defecto para reducir pausas de adquisición.

Al habilitar el refresco de diagnóstico permite comprobar información como:

- WiFi conectado;
- estado TLS;
- estado MQTT;
- valor actual de `A0`;
- estado de publicación;
- dirección IP.

La pantalla cumple una función técnica de supervisión y no presenta información diagnóstica.

## Conectividad WiFi

Durante las pruebas, el dispositivo puede conectarse mediante una red WiFi compartida desde un teléfono móvil.

El portátil que ejecuta los componentes software puede conectarse a la misma red.

El esquema de pruebas es:

```text
Teléfono móvil
      ↓
Hotspot WiFi
      ├────────────→ ESP8266/Wemos D1
      └────────────→ Portátil
```

El uso del hotspot facilita las pruebas en un entorno portable, pero no constituye un requisito arquitectónico exclusivo del sistema.

## MQTT sobre TLS

MQTT es el protocolo utilizado para transmitir las muestras desde el dispositivo.

La comunicación actual utiliza MQTT sobre TLS.

Las medidas implementadas incluyen:

- conexión segura mediante TLS;
- broker Mosquitto;
- puerto seguro `8883`;
- autenticación mediante usuario y contraseña;
- conexiones anónimas deshabilitadas;
- control de acceso básico mediante ACL;
- validación del broker desde el ESP8266 mediante fingerprint del certificado;
- credenciales reales excluidas del repositorio.

El dispositivo actúa como publicador y el backend como consumidor de los mensajes.

El topic utilizado para las muestras es:

```text
ecg/devices/ecg_001/samples
```

## Mosquitto

Mosquitto actúa como broker MQTT de la arquitectura actual.

Recibe las publicaciones del dispositivo y las pone a disposición del backend suscrito al topic correspondiente.

La recepción puede comprobarse también mediante herramientas de línea de comandos durante las pruebas, por ejemplo:

```bash
mosquitto_sub \
  -h <IP_DEL_BROKER> \
  -p 8883 \
  -t "ecg/devices/ecg_001/samples" \
  -v
```

Los parámetros concretos de autenticación y certificados dependen del entorno local de pruebas.

## Formato actual de las muestras

El firmware publica JSON `ecg_batch`, con metadatos comunes y una lista `samples` de objetos `{sample_index, time_ms, value}`. Backend y frontend mantienen la compatibilidad con muestras individuales históricas.

Un ejemplo del formato individual histórico compatible es:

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
  "acquisition_sampling_rate_hz": 200,
  "publish_interval_ms": 100,
  "value": 514
}
```

Los campos permiten conservar:

- identidad pseudónima del dispositivo;
- sesión;
- sujeto;
- protocolo utilizado;
- origen de la señal;
- derivación no confirmada;
- índice temporal;
- tiempo relativo;
- frecuencia objetivo de adquisición;
- intervalo de publicación;
- valor analógico.

La definición detallada se mantiene en:

```text
docs/architecture/formato_muestras_ecg.md
```

## Frecuencia de adquisición y publicación

Durante las primeras pruebas del Sprint 2 se utilizó una frecuencia objetivo aproximada de 100 Hz.

La configuración actual del firmware utiliza como frecuencia objetivo:

```text
200 Hz
```

correspondiente a un intervalo nominal de adquisición de aproximadamente:

```text
5 ms
```

Esta cifra representa la **frecuencia objetivo o programada**, no una frecuencia efectiva garantizada.

La cadencia de lecturas registradas puede ser inferior al objetivo debido a la carga introducida por:

- WiFi;
- TLS;
- MQTT;
- pantalla OLED cuando se habilita el refresco de diagnóstico;
- otras operaciones del bucle principal.

El intervalo nominal de publicación MQTT se encuentra aproximadamente en:

```text
100 ms
```

equivalente a un objetivo de unas 10 publicaciones por segundo; las operaciones síncronas pueden alargar ese intervalo.

Por ello deben distinguirse tres conceptos:

1. **frecuencia objetivo de adquisición**;
2. **cadencia de lecturas registradas o de muestras recibidas**, indicando el flujo medido;
3. **frecuencia de publicación MQTT**, que cuenta lotes.

Estas cadencias no certifican la frecuencia física exacta de conversión ADC. Las marcas preceden a `analogRead(A0)` y el core puede devolver un valor cacheado aproximadamente durante 5 ms, como explica el [contrato de muestras](formato_muestras_ecg.md#cadencia-de-muestras-recibidas-u-observadas).

## Conservación y límites de las muestras

Antes de #84 se transmitía únicamente la muestra más reciente disponible en cada publicación, sobrescribiendo lecturas intermedias ya adquiridas (pérdida A).

La implementación de #84 utilizaba una FIFO de 512 lecturas. La versión compacta admite hasta 4096 con el mismo almacenamiento para muestras. Envía lotes de hasta 32 lecturas cada 100 ms en condiciones ordinarias. Para recuperar el directo puede acortar el intervalo a 50 ms con al menos dos lotes pendientes y un envío anterior aceptado. Si falta espacio para una nueva lectura, se incrementa `dropped_samples` y se conservan las pendientes en orden.

Solo se retira el lote cuando `PubSubClient::publish()` devuelve éxito local. MQTT QoS 0 no proporciona ACK del broker ni confirmación extremo a extremo.

La FIFO no reconstruye intervalos en los que `analogRead()` no se ejecutó por ocupación del bucle (pérdida B). `sample_index` y `time_ms` permiten estudiar ambas limitaciones. La cadencia de muestras recibidas y la continuidad están medidas en capturas físicas; persisten descartes ante bloqueos acumulados, documentados en [session_015](issue_84_tolerancia_latencia.md#resultado-físico-session_015). Véase también el [contrato y sus contadores](formato_muestras_ecg.md).

## Backend Node.js

El backend ya está implementado y forma parte de la arquitectura actual.

Sus funciones incluyen:

- conexión con Mosquitto;
- recepción de mensajes ECG;
- normalización de las muestras;
- reenvío al frontend mediante WebSocket;
- gestión de capturas experimentales;
- soporte para listado, carga, guardado y borrado de sesiones almacenadas localmente.

La arquitectura actual no depende de InfluxDB para funcionar.

## Almacenamiento actual

Las capturas experimentales se mantienen en:

```text
ml/data/real/
```

Este almacenamiento local permite conservar sesiones para:

- reproducción;
- análisis posterior;
- validación técnica;
- generación de evidencias experimentales.

InfluxDB fue considerada como posible tecnología de almacenamiento temporal, pero no forma parte de la arquitectura implementada actualmente.

Por tanto, no debe presentarse como componente operativo del sistema mientras no se integre y valide.

## Comunicación Backend–Frontend

El backend transmite las muestras al navegador mediante WebSocket.

La cadena actual es:

```text
MQTT/TLS
    ↓
Backend Node.js
    ↓
WebSocket
    ↓
Frontend React/Vite
```

Esta separación permite desacoplar la comunicación IoT del dispositivo de la interfaz web.

## Frontend React/Vite

**Alcance posterior a la tutoría del 6 de octubre:** la [adenda técnica](decisiones_post_tutoria_2026-10-06.md) diferencia el estado implementado que se describe aquí del objetivo futuro de Replay para MIT-BIH y capturas, filtrado visual e IA experimental compatible. La generación sintética es un recurso de desarrollo, con Replay opcional. No se cambia la comunicación física ni se asigna todavía el cómputo de modelos a un componente concreto.

La plataforma web ya permite trabajar con dos modos principales:

- `Directo`: visualización de la señal recibida en tiempo real;
- `Replay CSV`: reproducción de capturas previamente almacenadas.

La interfaz incorpora además:

- representación gráfica de señal ECG;
- panel de telemetría;
- información de conexión;
- información de sesión;
- información de fuente;
- estimaciones experimentales relacionadas con picos compatibles con complejos R, intervalos R-R y pulso.

Estas estimaciones tienen carácter experimental y no diagnóstico.

## Relación con Machine Learning

La arquitectura de comunicación está preparada para permitir posteriormente la integración de modelos seleccionados.

Debe distinguirse entre:

### Clasificación de latidos

Los modelos entrenados con el dataset de Kaggle trabajan con latidos presegmentados de longitud fija.

La señal propia es continua y no puede introducirse directamente en esos modelos sin un flujo previo compatible de preparación.

### Clasificación de ritmos

La línea de ritmos utilizará la MIT-BIH Arrhythmia Database original y registros continuos con anotaciones temporales.

Los modelos temporales que se seleccionen en esa línea podrán integrarse posteriormente con la plataforma.

### Señal propia

Las capturas del dispositivo se utilizarán principalmente para:

- inferencia experimental;
- validación técnica de integración;
- medición de latencia;
- comprobación de estabilidad;
- visualización de resultados.

Sin ground truth clínico no deben utilizarse para afirmar accuracy, F1 u otras métricas clínicas supervisadas.

## Relación teórica con derivaciones ECG

Con los electrodos `R`, `L` y `F` pueden definirse teóricamente derivaciones de miembros como:

```text
Lead I   = L - R
Lead II  = F - R
Lead III = F - L
```

Sin embargo, el dispositivo no adquiere directamente tres señales independientes.

La salida del `ECG-SENSOR` es única y se lee mediante `A0`.

Por ello:

```text
Electrodos físicos: 3
Canales analógicos adquiridos: 1
Derivación clínica confirmada: no
lead: unknown
```

No debe establecerse equivalencia entre esta salida y una derivación concreta sin evidencia técnica suficiente.

## Decisiones técnicas vigentes

Las principales decisiones actuales de la arquitectura son:

- adquisición analógica mediante `A0`;
- tres electrodos físicos y un único canal de adquisición;
- `lead = unknown`;
- frecuencia objetivo de adquisición de 200 Hz;
- intervalo nominal de publicación de aproximadamente 100 ms;
- MQTT sobre TLS como canal dispositivo–broker;
- Mosquitto como broker;
- autenticación MQTT;
- backend Node.js;
- WebSocket entre backend y frontend;
- frontend React/Vite;
- almacenamiento local de capturas en `ml/data/real/`;
- carácter experimental y no diagnóstico.

## Limitaciones actuales

La arquitectura presenta actualmente las siguientes limitaciones:

- derivación ECG no confirmada;
- un único canal analógico;
- señal sin validación clínica;
- ausencia de ground truth clínico en las capturas propias;
- cadencia de muestras recibidas inferior o variable respecto al objetivo;
- posibles huecos de adquisición, overflow de FIFO y pérdidas de entrega QoS 0; tolerancia a bloqueos prolongados y reconexiones pendiente de ampliar;
- almacenamiento persistente basado actualmente en ficheros locales;
- modelos ML todavía no integrados en el flujo en tiempo real;
- estimaciones de pulso y picos con carácter experimental.

## Trabajo posterior

Las siguientes tareas relacionadas con esta arquitectura incluyen:

- caracterizar la conservación de lecturas ante bloqueos acumulados y reconexiones;
- medir cadencia de lecturas registradas y de muestras recibidas por separado, y continuidad temporal;
- integrar los modelos seleccionados;
- aplicar inferencia sobre señal propia;
- medir latencia extremo a extremo;
- evaluar estabilidad de la plataforma;
- mantener explícitas las limitaciones clínicas del prototipo.

## Conclusión

La arquitectura de comunicación actual conecta el dispositivo físico con la plataforma web mediante una cadena funcional:

```text
Electrodos
→ ECG-SENSOR
→ A0
→ ESP8266/Wemos D1
→ WiFi
→ MQTT/TLS
→ Mosquitto
→ Backend Node.js
→ WebSocket
→ Frontend React/Vite
```

El sistema utiliza tres electrodos físicos, pero adquiere un único canal analógico y mantiene la derivación como `unknown`.

La frecuencia objetivo actual es de 200 Hz, aunque debe distinguirse de la cadencia de lecturas registradas, la de muestras recibidas y la frecuencia de publicación MQTT.

La arquitectura permite adquirir, transmitir, recibir, almacenar y visualizar señal ECG experimental. La FIFO y los lotes de #84 están medidos físicamente, con `session_016` como validación final; quedan como trabajo futuro la tolerancia a bloqueos acumulados, la estabilidad tras reconexiones y la integración de modelos.
