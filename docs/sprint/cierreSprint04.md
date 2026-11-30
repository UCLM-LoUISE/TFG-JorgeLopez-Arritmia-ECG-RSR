# Documentación cierre Sprint 04

**Fecha Sprint 04**: 29 de junio de 2026 - 7 de julio de 2026

## Objetivo del sprint

El objetivo del Sprint 04 ha sido avanzar desde la visualización local y la captura técnica del dispositivo ECG hacia una primera plataforma web funcional para observar la señal en tiempo real y reproducir capturas guardadas.

Durante este sprint se ha trabajado en la integración entre el dispositivo físico, el broker MQTT, un backend Node.js y un frontend React/Vite. La finalidad principal no ha sido obtener una medición clínica ni validar un algoritmo diagnóstico, sino construir una base técnica trazable que permita:

- recibir muestras ECG publicadas por el dispositivo mediante MQTT/TLS;
- reenviar las muestras al navegador mediante WebSocket;
- visualizar la señal en un `canvas` con ventana temporal deslizante;
- diferenciar claramente el modo directo y el modo replay;
- cargar capturas CSV para validar el visor sin tener el dispositivo conectado;
- preparar una primera estimación experimental de picos R, intervalo R-R y pulso aproximado;
- mantener visible el aviso de uso experimental y no diagnóstico;
- dejar documentadas las evidencias, limitaciones y decisiones técnicas del sprint.

Esta fase constituye el primer paso de la plataforma web interactiva del TFG y deja preparada la evolución hacia filtrado, análisis temporal, integración con modelos y validaciones más completas en sprints posteriores.

## Alcance real del sprint

El Sprint 04 se ha centrado en la plataforma web ECG y en una primera preparación de procesamiento sobre la señal.

El alcance real del sprint ha incluido:

- implementación de un backend Node.js como puente entre MQTT/TLS y WebSocket;
- implementación de un frontend React/Vite para visualizar la señal ECG;
- representación de la señal mediante `canvas` y cuadrícula tipo ECG;
- uso de una ventana temporal deslizante de 8 segundos;
- panel de estado con información de WebSocket, MQTT, dispositivo, sesión, fuente, derivación y frecuencia;
- modo `Directo` para visualizar muestras recibidas desde el backend;
- modo `Replay CSV` para reproducir capturas guardadas;
- parser CSV reutilizable en el frontend;
- fixture CSV sintético versionable para pruebas;
- guardado, listado, carga y borrado local de capturas desde el dashboard mediante backend;
- primera lógica experimental de detección de picos, cálculo R-R y estimación aproximada de pulso;
- documentación técnica de la arquitectura y de las pruebas realizadas;
- documentación de cierre del Sprint 04.

Quedan fuera del alcance de este sprint:

- validación clínica de la señal ECG;
- diagnóstico médico o interpretación clínica de la señal;
- calibración de la señal en milivoltios;
- confirmación definitiva de la derivación clínica;
- filtrado digital avanzado;
- detección robusta de complejos QRS;
- integración con modelos de aprendizaje automático en tiempo real;
- modelado avanzado dependiente del tiempo;
- despliegue de la plataforma en producción;
- uso de capturas reales privadas como archivos versionados.

El issue `#65`, relativo a la revisión de modelos clásicos y planificación de modelado avanzado dependiente del tiempo, no entra finalmente en el tiempo disponible del Sprint 04. Se mantiene aplazado y pendiente para Sprint 05.

## Issues realizadas y pendientes

Durante el Sprint 04 se han cerrado o planificado las siguientes issues:

| Issue | Título | Estado | Resultado principal |
|---:|---|---|---|
| #62 | Implementar visor ECG web en tiempo real | Completada | Se implementó un frontend React/Vite con `canvas`, conexión WebSocket al backend, señal ECG visible, panel de estado y aviso de uso experimental no diagnóstico. |
| #63 | Implementar modo replay/carga de capturas CSV | Completada | Se implementó el modo `Replay CSV`, carga de capturas guardadas o locales, reutilización del visor, controles de reproducción e integración con capturas. |
| #64 | Preparar cálculo experimental de intervalo R-R y pulso | Completada | Se documentó e integró una primera lógica experimental para detección simple de picos, cálculo R-R y estimación de bpm en el visor web, siempre no diagnóstica. |
| #65 | Revisar modelos clásicos y planificar modelado avanzado dependiente del tiempo | Aplazada / pendiente para Sprint 05 | No entra finalmente en el tiempo disponible del Sprint 04. No se considera completada. |
| #66 | Documentar cierre del Sprint 04 | Completada | Se documenta el cierre del sprint mediante este archivo. |

No quedan issues parcialmente completadas dentro del alcance real asumido para el Sprint 04. La tarea `#65` se conserva como trabajo pendiente y debe retomarse al inicio del Sprint 05.

## Estado del repositorio al cierre del sprint

Al cierre del Sprint 04, el repositorio incorpora la primera versión funcional de la plataforma web ECG:

```text
.
├── backend
│   ├── README.md
│   ├── package.json
│   └── src
│       ├── captures
│       │   └── captureStore.js
│       ├── config
│       │   └── env.js
│       ├── mqtt
│       │   └── mqttClient.js
│       ├── utils
│       │   └── normalizeEcgMessage.js
│       ├── websocket
│       │   └── websocketServer.js
│       └── server.js
├── docs
│   ├── architecture
│   │   ├── comunicacion_dispositivo_ecg.md
│   │   ├── estimacion_rr_pulso_experimental.md
│   │   ├── formato_muestras_ecg.md
│   │   ├── mqtt_mosquitto_pruebas.md
│   │   └── visualizacion_web_ecg.md
│   ├── sprint
│   │   ├── planificacionSprint01.md
│   │   ├── planificacionSprint02.md
│   │   ├── planificacionSprint03.md
│   │   └── cierreSprint04.md
│   └── tests
│       ├── assets
│       │   └── visualizador_web_ecg_issue_62_directo.png
│       ├── fixtures
│       │   └── ecg_replay_sample.csv
│       ├── prueba_estimacion_rr_pulso_experimental.md
│       ├── prueba_replay_csv_visor_ecg.md
│       └── prueba_visualizacion_web_ecg_tiempo_real.md
├── firmware
│   └── ecg-device
├── frontend
│   ├── README.md
│   ├── package.json
│   └── src
│       ├── App.jsx
│       ├── components
│       ├── hooks
│       ├── lib
│       │   ├── ecgCsv.js
│       │   ├── ecgPulse.js
│       │   └── ecgStream.js
│       └── styles
└── ml
    └── data
        └── real
```

El backend actúa como puente entre MQTT y WebSocket. El frontend concentra la visualización de la señal, el modo replay, los controles de capturas y la estimación experimental de R-R/pulso.

La estructura `ml/data/real/` se mantiene como espacio local de trabajo para capturas reales, pero sus archivos brutos, procesados y metadatos no deben subirse al repositorio.

## Evidencias del visor web funcionando

La documentación principal del visor web está en:

- [docs/architecture/visualizacion_web_ecg.md](../architecture/visualizacion_web_ecg.md)
- [frontend/README.md](../../frontend/README.md)
- [backend/README.md](../../backend/README.md)

Estas evidencias documentan que la primera versión del visor permite:

- ejecutar el frontend con React/Vite;
- conectarse al backend mediante WebSocket;
- mostrar una señal ECG en un `canvas`;
- utilizar una cuadrícula visual tipo ECG;
- mantener una ventana temporal deslizante;
- mostrar metadatos del dispositivo y de la sesión;
- diferenciar modo directo y modo replay;
- mostrar un aviso visible de uso experimental y no diagnóstico.

La evidencia gráfica versionada del visor funcionando en modo directo se encuentra en:

- [docs/tests/assets/visualizador_web_ecg_issue_62_directo.png](../tests/assets/visualizador_web_ecg_issue_62_directo.png)

Esta captura se asocia al cierre del issue `#62` y muestra el trazado en la web junto con el estado de conexión, metadatos de sesión y aviso no diagnóstico.

## Evidencias del modo directo

El flujo validado para el modo directo es:

```text
Dispositivo ECG → MQTT/TLS → Backend Node.js → WebSocket → Frontend React/Vite → Canvas ECG
```

En términos de componentes del sistema, la ruta funcional queda representada como:

```text
ECG-SENSOR
    ↓
ESP8266 / A0
    ↓
MQTT/TLS
    ↓
Mosquitto
    ↓
Backend Node.js
    ↓
WebSocket
    ↓
Frontend React/Vite
    ↓
Canvas ECG
```

La prueba documentada del modo directo está en:

- [docs/tests/prueba_visualizacion_web_ecg_tiempo_real.md](../tests/prueba_visualizacion_web_ecg_tiempo_real.md)

Durante esta prueba se valida que:

- la web muestra señal ECG recibida desde el backend;
- la señal se actualiza de forma continua;
- la gráfica usa una ventana temporal deslizante;
- las muestras antiguas desaparecen al entrar nuevas muestras;
- la interfaz no presenta la señal como calibrada en mV;
- el panel muestra información de dispositivo, sesión, fuente, derivación y frecuencia;
- el aviso de uso experimental y no diagnóstico permanece visible.

La publicación MQTT puede tener una frecuencia efectiva inferior a la frecuencia real de adquisición del firmware. Por ello, el cierre del sprint mantiene separadas la frecuencia de adquisición y la frecuencia de publicación.

## Evidencias del modo replay/carga de capturas

El modo replay permite validar el visor web sin tener conectado el dispositivo físico. Para ello, el frontend puede cargar capturas CSV y reproducirlas sobre el mismo componente visual utilizado por el modo directo.

El flujo validado es:

```text
Captura CSV guardada → Parser CSV en Frontend React/Vite → Buffer replay → Canvas ECG
```

La prueba documentada se encuentra en:

- [docs/tests/prueba_replay_csv_visor_ecg.md](../tests/prueba_replay_csv_visor_ecg.md)

El fixture CSV versionable para pruebas se encuentra en:

- [docs/tests/fixtures/ecg_replay_sample.csv](../tests/fixtures/ecg_replay_sample.csv)

El modo replay aporta una ventaja importante para el desarrollo: permite comprobar la interfaz, el parser, el buffer, los controles de reproducción y la ventana temporal aunque no estén activos el dispositivo, Mosquitto o la transmisión MQTT en tiempo real.

La carga manual desde navegador no requiere backend. La carga desde biblioteca local de `ml/data/real/` sí requiere backend, pero no requiere dispositivo ni broker MQTT activos.

## Evidencias del cálculo experimental R-R/pulso

El Sprint 04 incorpora una primera lógica experimental para estimar picos compatibles con complejos R, intervalos R-R y pulso aproximado.

La documentación técnica está en:

- [docs/architecture/estimacion_rr_pulso_experimental.md](../architecture/estimacion_rr_pulso_experimental.md)

La prueba documentada se encuentra en:

- [docs/tests/prueba_estimacion_rr_pulso_experimental.md](../tests/prueba_estimacion_rr_pulso_experimental.md)

La lógica inicial se integra en el frontend, principalmente en:

```text
frontend/src/lib/ecgPulse.js
```

La estimación es deliberadamente limitada y se interpreta como base técnica para próximos sprints. En esta fase:

- trabaja sobre ADC crudo `A0`, en rango 0-1023;
- no utiliza señal calibrada en mV;
- no confirma una derivación clínica;
- no aplica filtrado robusto;
- no realiza detección QRS validada;
- no dispone de validación clínica;
- no debe presentarse como medición médica;
- se usa como apoyo experimental para estudiar la evolución futura del sistema.

La interfaz debe mantener formulaciones como `pulso aproximado` o `estimación experimental`, evitando expresiones que sugieran diagnóstico o medición clínica validada.

## Problemas encontrados

Durante el Sprint 04 se han identificado varios problemas o puntos de atención:

- la señal disponible sigue siendo una lectura ADC cruda desde `A0`;
- el flujo web depende de que el backend, Mosquitto y el dispositivo estén correctamente configurados en modo directo;
- la IP del entorno de pruebas puede cambiar cuando se usa hotspot móvil, lo que obliga a revisar la configuración del broker para el firmware;
- la frecuencia de publicación MQTT puede no representar toda la frecuencia real de adquisición;
- la señal puede contener ruido, saturación, desplazamientos de línea base o contacto inestable de electrodos;
- el modo directo no siempre es reproducible si el dispositivo físico no está conectado, por lo que el modo replay resulta necesario para pruebas;
- la detección simple de picos puede producir falsos positivos o falsos negativos;
- una ventana corta puede no contener suficientes latidos para estimar R-R o pulso;
- las capturas reales pueden contener datos sensibles y no deben versionarse.

Estos problemas no bloquean el cierre del Sprint 04, pero condicionan la planificación del Sprint 05.

## Decisiones técnicas adoptadas

Durante el sprint se han adoptado las siguientes decisiones técnicas:

- utilizar un backend Node.js como intermediario entre MQTT/TLS y WebSocket;
- evitar que el frontend se conecte directamente al broker MQTT;
- mantener las credenciales MQTT fuera del navegador;
- usar React/Vite para construir el visor web;
- representar la señal en `canvas` para tener control directo sobre la gráfica;
- utilizar una ventana temporal deslizante en lugar de acumular todas las muestras;
- conservar una estructura común de muestra para modo directo y modo replay;
- priorizar CSV como formato principal de carga de capturas;
- incluir un fixture CSV sintético versionable para pruebas;
- mantener las capturas reales fuera de Git;
- calcular la primera estimación R-R/pulso en el frontend porque ya dispone del buffer visible;
- documentar explícitamente que la estimación de pulso no es diagnóstica;
- aplazar el modelado avanzado temporal del issue `#65` para Sprint 05.

Estas decisiones mantienen separadas la adquisición, la presentación, el almacenamiento local de capturas y el procesamiento experimental.

## Limitaciones actuales

Al cierre del Sprint 04, el sistema mantiene las siguientes limitaciones:

- la señal sigue siendo ADC cruda de `A0`;
- la escala vertical no está calibrada en milivoltios;
- la derivación clínica no está confirmada;
- no hay filtrado digital avanzado;
- la detección de picos R es simple y experimental;
- el pulso mostrado no es diagnóstico;
- no hay validación clínica de R-R ni bpm;
- las capturas reales no deben versionarse;
- la frecuencia de publicación MQTT puede no representar toda la frecuencia real de adquisición;
- el backend y el frontend están orientados a desarrollo local y prototipo;
- la plataforma aún no está preparada para uso en producción;
- no existe integración con modelos de machine learning en tiempo real;
- el modelado avanzado temporal queda para Sprint 05 porque el issue `#65` se aplaza.

Estas limitaciones deben mantenerse visibles en la documentación y en la interfaz para evitar una interpretación clínica incorrecta del prototipo.

## Seguridad y archivos sensibles

El cierre del Sprint 04 conserva la misma política de seguridad aplicada en los sprints anteriores: no deben subirse al repositorio credenciales, dependencias generadas, builds ni datos reales sensibles.

En particular, no deben versionarse:

- `.env`
- `backend/.env`
- `frontend/.env`
- `node_modules/`
- `frontend/dist/`
- `firmware/ecg-device/include/secrets.h`
- `firmware/ecg-device/.pio/`
- `ml/data/real/raw/`
- `ml/data/real/processed/`
- `ml/data/real/metadata/`

El archivo `firmware/ecg-device/include/secrets.h` puede contener credenciales WiFi, configuración del broker, usuario MQTT, contraseña o fingerprint/certificados. Debe mantenerse local y sustituirse por plantillas seguras cuando sea necesario documentar la configuración.

Las carpetas `ml/data/real/raw/`, `ml/data/real/processed/` y `ml/data/real/metadata/` pueden contener capturas reales del dispositivo ECG y metadatos de sesiones experimentales. Aunque se usen sujetos anonimizados, no deben subirse al repositorio.

Tampoco deben eliminarse evidencias previas, notebooks, modelos ni documentación anterior. El cierre del sprint debe conservar la trazabilidad del proyecto.

## Próximos pasos para Sprint 05

Para el Sprint 05 se proponen los siguientes pasos:

- retomar el issue `#65`;
- revisar las métricas de los modelos clásicos entrenados en los primeros sprints;
- planificar una `1D-CNN` como primer baseline profundo sobre señales ECG;
- estudiar arquitecturas temporales como `LSTM`, `BiLSTM`, `TCN` y `Transformers`;
- mejorar el filtrado y suavizado de la señal;
- mejorar la detección de picos R;
- evaluar si el cálculo R-R/pulso debe mantenerse en frontend o pasar a backend, firmware u OLED;
- mejorar la validación con capturas más largas;
- mantener la trazabilidad entre el dataset público MIT-BIH/Kaggle y las capturas reales del dispositivo;
- diferenciar claramente datos públicos segmentados y datos reales continuos;
- estudiar cómo transformar capturas continuas en ventanas o segmentos útiles para modelos;
- reforzar la documentación de limitaciones y seguridad antes de cualquier integración más avanzada.

El Sprint 05 debe conectar el trabajo web del Sprint 04 con el bloque de modelado avanzado, manteniendo la cautela necesaria por la falta de calibración y validación clínica de la señal real.

## Conclusión del sprint

El Sprint 04 cumple su objetivo principal: disponer de una primera plataforma web ECG funcional, capaz de visualizar señal en modo directo, reproducir capturas CSV y mostrar una primera estimación experimental de R-R/pulso.

El resultado no constituye una herramienta diagnóstica ni una medición clínica. La señal continúa siendo ADC cruda de `A0`, sin calibración en mV, sin derivación confirmada y sin filtrado robusto. Aun así, el sprint representa un avance importante en la trazabilidad técnica del TFG, porque conecta el dispositivo físico con una interfaz web reutilizable y deja preparadas las bases para el procesamiento temporal de la señal.

El issue `#65` queda expresamente aplazado y pendiente para Sprint 05. Esta decisión evita presentar como completado un bloque de modelado avanzado que todavía no se ha abordado y permite cerrar el Sprint 04 con un alcance realista, centrado en visualización web, replay y procesamiento experimental inicial.
