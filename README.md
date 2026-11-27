<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/logo-lockup-dark.svg">
  <img src="docs/brand/logo-lockup.svg" alt="ECG Research Monitor" width="420">
</picture>

# ECG Research Monitor

**Adquisición, visualización y clasificación experimental de ritmos cardíacos en una plataforma web.**

Trabajo Fin de Grado: **Detección y clasificación de ritmos cardíacos en señales ECG mediante aprendizaje automático y desarrollo de una plataforma web interactiva**.

| Datos académicos | |
|---|---|
| Autor | **Jorge López Gómez** |
| Tutor | Roberto Sánchez Reolid |
| Cotutor | Carlos Blanco Martín |
| Titulación | Grado en Ingeniería Informática, mención en Sistemas de Información |
| Centro | Facultad de Ciencias Sociales y Tecnologías de la Información, Talavera de la Reina |
| Universidad | Universidad de Castilla-La Mancha |

Desarrollado en el entorno académico e investigador del grupo LOUISE del I3A.

La plataforma permite observar el ECG de un dispositivo propio, reproducir capturas y comparar las predicciones de ritmo con las anotaciones de MIT-BIH cuando están disponibles. Cada resultado se asocia con la fuente y el intervalo de señal que lo produjo. El repositorio incluye además los experimentos de clasificación de latidos.

> **Uso experimental.** El prototipo carece de validación clínica. Las predicciones y los avisos de frecuencia cardíaca se utilizan para investigación y demostración.

Para probar la web basta con la [demostración sin dispositivo](#inicio-rápido-sin-dispositivo). Los [resultados y límites científicos](#resultados-y-límites-científicos) explican con qué datos se evaluó cada modelo.

## Índice

- [Qué aporta el proyecto](#qué-aporta-el-proyecto)
- [Inicio rápido sin dispositivo](#inicio-rápido-sin-dispositivo)
- [Arquitectura](#arquitectura)
- [Guía de uso y demostración](#guía-de-uso-y-demostración)
- [Cómo interpretar el análisis](#cómo-interpretar-el-análisis)
- [Preparación de IA y adquisición en Directo](#preparación-de-ia-y-adquisición-en-directo)
- [Resultados y límites científicos](#resultados-y-límites-científicos)
- [Verificación y resolución de problemas](#verificación-y-resolución-de-problemas)
- [Estructura y documentación](#estructura-y-documentación)
- [Privacidad, licencia y glosario](#privacidad-licencia-y-glosario)

## Qué aporta el proyecto

El **ensemble de tres CNN con umbral ajustado** clasifica cada ventana de ECG como N o AFIB. En la interfaz aparece como **Ensemble de 3 CNN 1D multiescala**. El **Criterio de expertos** combina el voto de este ensemble con los de otros tres modelos. La fuente seleccionada determina qué análisis se puede ejecutar.

| Fuente | Señal que se puede consultar | Ensemble de 3 CNN | Criterio de expertos |
|---|---|---|---|
| Directo | Muestras del dispositivo recibidas por MQTT y distribuidas al navegador por WebSocket | Experimental, con señal compatible | No disponible |
| Replay · Capturas / CSV | Archivo seleccionado en el navegador o captura guardada por el servidor | Experimental, con muestras originales compatibles y su reloj acreditado | No disponible |
| Replay · MIT-BIH | Canales disponibles del registro o tramo autorizado. Anotaciones según permiso | MLII en mV a 360 Hz, con autorización de análisis | Misma fuente compatible, ventanas de 10 s cada 10 s |

Las etiquetas de un CSV, por sí solas, no acreditan la derivación, las unidades ni la procedencia MIT-BIH. Un archivo puede reproducirse aunque falte información para clasificarlo.

## Inicio rápido sin dispositivo

La demostración genera una captura artificial de 25 s con picos periódicos. Funciona sin placa, broker MQTT, registros externos ni pesos entrenados. El lanzador utiliza Linux con Bash, Node.js compatible con Vite (`^20.19.0 || >=22.12.0`), npm, Python 3, `curl`, `setsid` y `flock`. Los puertos predeterminados son 4000 para el backend y 5173 para la web.

Desde la raíz del repositorio, instala las dependencias y arranca los dos servicios.

```bash
npm --prefix backend ci
npm --prefix frontend ci
ECG_MQTT_DISABLED=true ./scripts/iniciar_ecg.sh --sin-tls --sin-firmware
```

1. Abre **http://127.0.0.1:5173** y selecciona **Replay → Capturas / CSV**.
2. Pulsa **Probar con datos de ejemplo**, elige **Captura artificial · picos periódicos** y pulsa **Cargar ejemplo**.
3. Pulsa **Reproducir**. Observa los eventos sobre el trazado y la lectura de **FC estimada**. Desde la cabecera puedes alternar entre **Monitor**, **Panorámica** y **Revisión**.

Este recorrido permite probar la visualización. Para obtener predicciones sobre un ECG real, consulta [cómo preparar los modelos y los registros](#habilitar-los-modelos-y-los-registros-reales).

Mantén abierta la terminal. **Ctrl+C** detiene los procesos web iniciados por el lanzador. Los registros de ejecución quedan en `private/arranque/`. Puedes comprobar requisitos y puertos mediante `./scripts/iniciar_ecg.sh --sin-tls --check`.

## Arquitectura

```mermaid
flowchart LR
    Device["Dispositivo ECG · AD8232 y ESP8266"] -->|"Lotes MQTT sobre TLS"| Broker["Mosquitto"]
    Broker -->|"MQTT sobre TLS"| Backend["Backend · Node.js y Express"]
    Backend -->|"WebSocket · muestras en directo"| Web["Navegador · React"]
    CSV["CSV del usuario"] -->|"Importación local"| Web
    Web -->|"HTTP · consultas, sesiones y ventanas"| Backend
    Backend -->|"HTTP · datos, anotaciones y resultados"| Web
    Backend -->|"Escritura durante el guardado"| Captures["Archivos de capturas"]
    Captures -->|"Lectura para Replay"| Backend
    MIT["Registros MIT-BIH y anotaciones"] -->|"Lectura autorizada con WFDB"| Backend
    Backend -->|"Solicitud por entrada estándar"| Models["Procesos de inferencia · Python y PyTorch"]
    Models -->|"Resultado por salida estándar"| Backend
```

- **Dispositivo.** El módulo Gravity SEN0213 (AD8232) acondiciona la señal de tres electrodos. El ESP8266 lee un único canal analógico en A0, con una frecuencia nominal de 200 Hz. Conserva índice, tiempo y valor de cada lectura en una cola de hasta 4096 muestras y publica lotes de hasta 32. Con la cola llena, contabiliza como descarte la lectura nueva. MQTT utiliza QoS 0, por lo que la aceptación local del envío no confirma la entrega al servidor. [Firmware y pruebas de adquisición](firmware/ecg-device/README.md#publicación-mqtt)
- **Servidor.** El backend interpreta los lotes y distribuye las muestras a los navegadores conectados. Si el usuario inicia el guardado, conserva mensajes, recibos, CSV y metadatos en archivos locales. También comprueba permisos y compatibilidad, gestiona las sesiones y coordina los procesos de inferencia mediante mensajes JSON por líneas. [Backend](backend/README.md)
- **Navegador.** React, con Vite para desarrollo y compilación, gestiona la fuente, el trazado, la reproducción y las ventanas de análisis. El filtro visual actúa sobre el trazado. La inferencia utiliza la señal original del intervalo y devuelve una predicción asociada a este. Las anotaciones MIT-BIH llegan por el backend para comparar el resultado. [Frontend](frontend/README.md)

El [mapa editable del proyecto](TFG_JorgeLópezGómez.excalidraw) amplía estos flujos con láminas sobre adquisición, modelos y reproducibilidad. El último marco conserva el diseño inicial.

## Guía de uso y demostración

### Tres vistas, una misma señal

El selector de la cabecera, junto a **Directo/Replay**, cambia la distribución y conserva la fuente y el estado del trabajo.

| Vista | Uso y distribución |
|---|---|
| **Monitor** | Observación continua: ECG principal y resultados actuales en la columna derecha. |
| **Panorámica** | Trazado amplio: controles a la izquierda e indicadores debajo del ECG. |
| **Revisión** | Consulta: historial a la izquierda, ECG central, resultados actuales a la derecha y detalle histórico debajo. |

En las tres vistas, **Información técnica** identifica la fuente activa y el estado de la señal. En Directo muestra la última recepción y en Replay identifica el archivo o el registro. La continuidad se refiere al tramo reciente que ha podido evaluarse. **Diagnóstico técnico** despliega los detalles de adquisición y análisis.

Si pasan varios segundos sin muestras en Directo, el visor indica **Sin muestras recientes**. Cuando llegan lotes atrasados, muestra **Recuperando el directo** y mantiene el último trazado visible hasta ponerse al día. La adquisición conserva los tiempos originales. Durante la recuperación se suspende el aviso sonoro de FC y cualquier estimación disponible de ese lote se identifica como atrasada. [Pruebas de recuperación con la placa](firmware/ecg-device/README.md#publicación-mqtt)

En Revisión, el historial de intervalos corresponde a la fuente y sesión actuales. En la biblioteca MIT-BIH puedes alternar entre **Ensemble de 3 CNN** y **Criterio de expertos**. Seleccionar un intervalo recupera el resultado conservado y deja el trazado en su posición. **Volver al último** recupera la decisión más reciente del comité.

Los controles **5/8/10/20 s** cambian el tiempo visible de ECG. La longitud enviada al clasificador se elige aparte, en **Perfil temporal**. Las tres vistas están disponibles en los temas claro y oscuro.

### Guardar y reproducir una captura

En **Directo → Capturas**, introduce el identificador seudónimo del sujeto y pulsa **Iniciar guardado**. Pulsa **Finalizar** para cerrar la captura. Para revisarla, selecciona **Replay → Capturas / CSV**, abre **Capturas**, elige la sesión en **Sesión para replay** y pulsa **Cargar en replay**.

Si ya tienes el archivo, usa **Seleccionar CSV**. El navegador lo importa y controla la reproducción. Si se habilita la inferencia para esa fuente, las ventanas admitidas se envían al backend. Puedes pausar, avanzar o retroceder 5 s, mover el cursor y cambiar la velocidad mientras conservas las marcas temporales de la captura.

### Biblioteca MIT-BIH

En **Replay → MIT-BIH → Elegir registro**, **Disponibles** muestra los registros accesibles en la instalación y **Todos** incluye los metadatos de los registros excluidos y del conjunto de prueba reservado. **Abrir registro** permite recorrer por tramos los canales autorizados. En **Demostraciones**, **Abrir tramo** carga un fragmento delimitado, inicialmente en pausa y con el reloj original del registro.

| Demostración | Registro / canal | Tramo original | Referencia anotada |
|---|---|---|---|
| Caso N | 100 / MLII | 10–50 s · 00:10–00:50 | N |
| Caso AFIB | 210 / MLII | 1120–1160 s · 18:40–19:20 | AFIB |
| Caso mixto | 201 / MLII | 450–550 s · 07:30–09:10 | N → AFIB → nodal → N |

El extremo final de cada tramo queda excluido. Las tres demostraciones proceden de registros de entrenamiento. El caso mixto permite observar cómo se presenta una referencia de ritmo nodal o de transición en un clasificador binario. [Guía y resultados de las demostraciones](docs/ml/demo_n_afib_e2_guia.md)

### Sesiones de análisis

1. En **Análisis de ritmo → Configurar → Perfil temporal**, elige entre los perfiles disponibles antes de iniciar la sesión. **Modelo preparado** indica que se han cargado los artefactos.
2. En Directo, el análisis automático necesita una fuente autorizada que reciba señal. En Replay, pulsa **Reproducir**. Cada resultado requiere una ventana completa y compatible.
3. **Detener análisis** suspende el análisis elegido hasta que pulses **Reanudar análisis**. La suspensión se conserva al cambiar de fuente o vista. Al finalizar Replay se procesan las ventanas completas pendientes. El fragmento final incompleto queda sin clasificar. [Coordinación de las sesiones](docs/ml/e5c_monitorizacion_automatica.md)

## Cómo interpretar el análisis

### Ensemble de tres CNN con umbral ajustado

Tres **CNN 1D residuales multiescala**, entrenadas con distintas semillas, puntúan la misma ventana. El ensemble calcula la media aritmética de sus puntuaciones AFIB. Predice AFIB si esa media supera el umbral ajustado en validación (aproximadamente 0,215334). En los demás casos predice N. Cuando la fuente y la instalación los admiten, se ofrecen estos perfiles, uno por sesión.

| Entrada | Análisis cada | Uso |
|---:|---:|---|
| 10 s | 10 s | Perfil inicial, ventanas consecutivas |
| 10 s | 5 s | Ventanas solapadas |
| 7 s | 5 s | Entrada corta con los pesos entrenados para 10 s |
| 5 s | 5 s | Entrada corta con los mismos pesos |

La red recibe 3600, 2520 o 1800 muestras según la duración, en una rejilla de 360 Hz. La primera decisión depende de que haya un intervalo completo alineado con la rejilla temporal del análisis. [Perfiles y reglas de alineación](docs/architecture/longitudes_v3_e4c2.md)

### Criterio de expertos mediante votación ponderada

Cada uno de los cuatro modelos emite un voto N o AFIB. El peso del voto procede de un estudio previo con cuatro participantes de validación. Para cada modelo se multiplicó su macro-F1 por su sensibilidad a AFIB y se dividió el producto por la suma de los cuatro productos. La aplicación utiliza esos pesos fijos. [Estudio de ponderación y evaluación del comité](docs/ml/e5c_resultados_criterio_expertos.md)

| Modelo | Nombre corto en la interfaz | Peso del voto |
|---|---|---:|
| Ensemble de 3 CNN 1D multiescala | Ensemble de 3 CNN | 34,14 % |
| CNN 1D multiescala dilatada | CNN dilatada | 28,78 % |
| FCN 1D de Wang | FCN | 13,73 % |
| TCN causal | TCN | 23,35 % |

Las tres redes del ensemble aportan **un solo voto**. El **apoyo ponderado** es la suma de los pesos que votaron por cada clase. Por ejemplo, si solo la FCN vota AFIB, la pantalla muestra **N 86,27 % y AFIB 13,73 %**. Estos porcentajes expresan el reparto de los votos. Carecen de interpretación como probabilidad clínica. Un empate da un resultado no concluyente. Si falta un modelo, el comité se abstiene de emitir la clasificación global.

En **¿Por qué esta decisión?** puedes consultar los votos, las puntuaciones y la justificación de los pesos. El comité está habilitado para MIT-BIH original autorizado, canal MLII en mV a 360 Hz, con ventanas de 10 s cada 10 s. [Compatibilidad de las fuentes](docs/ml/e5d_decision_final.md)

### Referencia, predicción y frecuencia cardíaca

- **Referencia anotada.** Etiqueta de MIT-BIH para el intervalo original, consultada con independencia de los modelos. Una transición, una referencia ausente o un ritmo fuera de las clases estudiadas pueden impedir la comparación.
- **Predicción de ritmo.** Resultado N o AFIB de una ventana. El resaltado en la gráfica marca el intervalo analizado. Sus límites no determinan por sí solos el inicio o el fin fisiológico de un episodio.
- **FC estimada.** Frecuencia cardíaca calculada a partir de eventos provisionales del detector. El color y el sonido dependen de la frecuencia estimada y del rango seleccionado. La etiqueta N/AFIB procede de otro análisis.

En Directo y en Replay de capturas, **FC estimada → Ajustar rango** permite cambiar la referencia inicial de **60–100 lpm**. Para recuperar ese intervalo, pulsa **Restablecer valores por defecto** y **Guardar**. Cambiar de vista o de tema conserva el ajuste. Una nueva sesión de Directo, la carga de otra captura o la recarga de la página restablecen la referencia y desactivan el sonido.

**Activar sonido** habilita dos pitidos breves si al menos tres estimaciones válidas, con eventos distintos, permanecen al mismo lado del rango durante un mínimo de 5 s de señal. Si persiste la condición, una nueva estimación puede generar un recordatorio tras al menos 15 s reales. Tres estimaciones consecutivas dentro del rango confirman la recuperación. La pausa de Replay, la pérdida de señal válida y la recuperación de lotes atrasados suspenden el aviso. [Comportamiento y prueba con una captura](frontend/README.md#arquitectura-visual)

## Preparación de IA y adquisición en Directo

### Habilitar los modelos y los registros reales

Para **visualizar MIT-BIH** se necesitan los registros WFDB locales, acceso autorizado y el entorno Python del lector. La instalación habitual sitúa los registros bajo `ml/data/raw/mitbih_original/1.0.0/` y el intérprete en `.venv-ritmos/bin/python`. Abrir el catálogo permite consultar la disponibilidad de cada registro.

Para **clasificar ventanas** hacen falta además los pesos y manifiestos del método elegido. El ensemble utiliza tres checkpoints y el comité, seis en total. El arranque utiliza los recursos instalados, sin descargar registros ni entrenar redes. La guía del ensemble especifica las rutas técnicas originales de los artefactos. [Entorno Python de ritmos](docs/ml/issue_95_candidatos_entorno_ritmos.md) · [Instalación del ensemble](docs/ml/GUIA_USO_MODELO_PROPIO_V3.md#arranque) · [Integración del comité](docs/ml/e5c_cierre_integracion.md)

### Configurar Directo y TLS

Además del entorno web, se necesitan Mosquitto configurado con TLS, usuario y permisos por tema, además de las herramientas del sistema para gestionar los certificados y el servicio. La carga por USB utiliza PlatformIO. Desde la raíz, crea los archivos de configuración local a partir de las plantillas.

```bash
[ -f backend/.env ] || cp backend/.env.example backend/.env
[ -f frontend/.env ] || cp frontend/.env.example frontend/.env
[ -f firmware/ecg-device/include/secrets.h ] || cp firmware/ecg-device/include/secrets.example.h firmware/ecg-device/include/secrets.h
```

Configura las credenciales MQTT y la CA en `backend/.env`, y la red Wi-Fi y el broker en `secrets.h`. El arranque con TLS requiere una CA y una clave de servidor ya creadas en `~/mqtt-certs/`. [Configuración de Mosquitto, certificados y permisos](docs/security/mqtt_tls_seguridad.md)

Para preparar el dispositivo y arrancar la web con la red actual, ejecuta

```bash
./scripts/iniciar_ecg.sh
```

El lanzador comprueba los puertos y sincroniza la IP y la huella del certificado con la configuración del dispositivo. Conserva el certificado del broker si sigue siendo válido, lo renueva si es necesario y reinicia Mosquitto. Cuando el portátil aloja el broker, el backend accede por la interfaz local y el ESP8266 utiliza la IP del portátil en la red Wi-Fi. [Actualización de TLS e IP](scripts/mqtt/actualizar_tls_broker_ip_actual.sh)

Con una placa USB detectada, el lanzador solicita confirmar que el dispositivo y los electrodos están desconectados del cuerpo y que los electrodos están desconectados de la placa antes de cargar el firmware. La configuración nueva entra en vigor en la placa al completar la carga. Si se omite la carga o falla, la web sigue disponible para Replay. [Configuración y carga del firmware](firmware/ecg-device/README.md#comandos-básicos)

| Opción | Cuándo usarla |
|---|---|
| `--check` | Comprobar requisitos y puertos antes de arrancar. Añade `--sin-tls` para comprobar solo los del arranque web. |
| `--sin-tls` | Conservar la configuración MQTT y los certificados actuales. |
| `--sin-firmware` | Arrancar los servicios con la placa ya preparada. |
| `--puerto /dev/ttyUSB0` | Seleccionar la placa si se detectan varios puertos USB. |
| `--sin-ajuste-wifi` | Conservar el ahorro energético de la interfaz Wi-Fi del portátil. |

Con MQTT habilitado, el lanzador intenta desactivar temporalmente el ahorro energético Wi-Fi si está activo. Si hay retrasos tras reconectar, puedes repetir esta comprobación con los servicios en marcha.

```bash
sudo -v
bash scripts/mqtt/preparar_wifi_directo.sh
```

Abre **http://127.0.0.1:5173** o **http://localhost:5173**. El frontend usa el mismo nombre de host de la pestaña para la API local. El backend escucha por defecto en el puerto 4000 y ofrece el WebSocket en `/ws/ecg`. Comprueba la llegada de muestras en **Directo → Información técnica**. Ctrl+C detiene los servicios web del lanzador y Mosquitto continúa como servicio del sistema.

### Arranque manual

En dos terminales, desde la raíz:

```bash
# Terminal 1: omite ECG_MQTT_DISABLED=true para conectar a MQTT
ECG_MQTT_DISABLED=true npm --prefix backend start
```

```bash
# Terminal 2
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

En este modo, adapta `VITE_ECG_API_URL` y `VITE_ECG_WS_URL` en `frontend/.env` si cambias puerto o ruta del backend.

## Resultados y límites científicos

**Clasificación de latidos.** En los segmentos N/S/V/F/Q del conjunto público de Kaggle derivado de MIT-BIH, LightGBM obtuvo un macro-F1 de **0,9213** y una exactitud equilibrada de **0,9028** en el conjunto de prueba. Este conjunto ya se había consultado en la primera comparación de modelos. La ausencia de identificadores de paciente impide verificar una separación por sujeto. La web integra los clasificadores de *ritmo*. [Protocolo y resultados de latidos](docs/ml/issue_85_modelos_clasicos_ecg.md)

**Clasificación de ritmos.** En 1154 ventanas de validación de 10 s, el ensemble con umbral ajustado redujo los falsos positivos de 40 a 28 y los falsos negativos de 13 a 11 frente a la CNN individual con umbral ajustado. La meta fijada era un máximo de 20 falsos positivos. Para la comparación con la referencia, se cuenta como falso positivo una ventana N predicha AFIB y como falso negativo una ventana AFIB predicha N. [Evaluación del ensemble](docs/ml/modelo_propio_fp_v3_resultados_2026-10-30.md)

**Duración y cadencia.** En otro estudio se mantuvieron fijos los pesos y el salto de 5 s para comparar entradas de distinta duración. Los tres perfiles compartieron **2316 instantes evaluables** con la misma referencia en los ocho participantes de validación (2043 N y 273 AFIB).

| Entrada | Macro-F1 | Falsos positivos | Falsos negativos | Sensibilidad AFIB |
|---|---:|---:|---:|---:|
| 5 s | 0,89758 | 73 | 32 | 88,28 % |
| 7 s | 0,91439 | 61 | 26 | 90,48 % |
| 10 s | 0,92286 | 50 | 27 | 90,11 % |

El macro-F1 da el mismo peso a cada clase. La entrada de 10 s obtuvo el mayor macro-F1 de esta comparación. Acortarla a 7 s evitó un falso negativo neto a costa de once falsos positivos adicionales. Solo dos participantes aportaron ventanas AFIB y 255 de las 273 corresponden al registro 203. El solapamiento entre ventanas y la reutilización de la validación durante el desarrollo limitan la generalización. El conjunto de prueba reservado de ritmos quedó fuera de estas comparaciones. [Estudio de duraciones](docs/ml/e4c3_evaluacion_completa.md) · [Estudio de cadencias y resultados por episodio](docs/ml/e4a2_cadencias_resultados.md)

**Comité y capturas propias.** El comité redujo los falsos positivos en los dos sentidos de la comparación entre grupos de participantes, aunque en uno aumentó los falsos negativos de 11 a 26. Se mantiene como análisis complementario. En el dispositivo se conservan cuentas ADC, con derivación sin confirmar y amplitud sin calibrar en mV. Las capturas propias permiten verificar la adquisición y el recorrido del dato. Evaluar la precisión de las predicciones sobre ellas requiere una referencia independiente. [Resultados del comité](docs/ml/e5c_resultados_criterio_expertos.md) · [Caracterización del dispositivo](docs/ml/e5d_caracterizacion_dispositivo.md)

## Verificación y resolución de problemas

### Comprobaciones de software

Desde la raíz:

```bash
python3 -m unittest discover -s scripts/tests -p 'test_*.py' -v
npm --prefix frontend test
npm --prefix frontend run lint -- --deny-warnings
npm --prefix frontend run build
node --test backend/test/*.test.js
```

Las pruebas del lanzador simulan TLS y los servicios para verificar el arranque, la cancelación y el bloqueo de instancias duplicadas. Las de interfaz comprueban, entre otros comportamientos, cómo se muestran y conservan las predicciones. La evaluación de la precisión con pesos entrenados se documenta en los estudios de clasificación.

El firmware dispone además de [pruebas de conservación de muestras sin hardware](firmware/ecg-device/README.md#pruebas-de-conservación-sin-hardware). Cada informe de verificación indica qué revisión, entorno y conjunto de pruebas se comprobaron. Las [verificaciones de interfaz](docs/verification/e7_vistas_operativas.md) detallan sus tamaños, temas, casos simulados y límites visuales.

### Problemas frecuentes

| Síntoma | Qué comprobar |
|---|---|
| Puerto 4000 o 5173 ocupado | Identifica qué proceso ocupa el puerto. Si es una instancia anterior que iniciaste, detenla con Ctrl+C. |
| Error de versión Node o dependencia ausente | Comprueba `node --version` y repite `npm ci` en el componente indicado, usando la versión compatible. |
| TLS solicita archivos inexistentes | Configura Mosquitto y su CA para Directo. Para Replay, usa el inicio rápido sin dispositivo. |
| Web disponible, pero Directo sin señal | Comprueba la recepción de muestras, la red Wi-Fi y la conexión MQTT. Si cambiaron la IP del broker o la huella de su certificado, actualiza el firmware de la placa. |
| Modelos no preparados o registro no disponible | Consulta el motivo que muestra la web y comprueba el intérprete Python, los artefactos locales y los permisos del registro. |
| No aparece el Criterio en CSV/Directo | Selecciona un registro MIT-BIH autorizado con MLII en mV a 360 Hz. El comité usa ventanas de 10 s cada 10 s. |
| Historial vacío o resultado no comparable | El historial necesita una ventana completa analizada en la sesión activa. Comprueba si la referencia anotada falta o contiene una transición. |
| Faltan controles con zoom o poca altura | Desplázate por la página o el diálogo hasta las acciones inferiores. |

Para distinguir el estado del servidor de la recepción de señal, consulta `curl http://127.0.0.1:4000/health` con el puerto predeterminado. El campo `status` indica que la API responde. En Directo, revisa también `mqtt.connected` y `mqtt.last_message_at`. Si un servicio termina, consulta `backend.log` y `frontend.log` en la carpeta de esa ejecución dentro de `private/arranque/`.

## Estructura y documentación

```text
backend/       API HTTP, MQTT/WebSocket, capturas, biblioteca y servicios analíticos
frontend/      React/Vite, trazado ECG, reproducción, tres vistas e historiales
firmware/      PlatformIO y firmware del dispositivo ESP8266
ml/            Preparación, modelos, particiones, estudios y pruebas científicas
docs/          Arquitectura, metodología, verificaciones, seguridad e historia
shared/        Perfiles temporales compartidos por el navegador y el backend
scripts/       Arranque local, configuración TLS y herramientas auxiliares
private/       Evidencias y logs locales, excluidos de Git
artifacts/tfg/ Figuras y paquetes locales de revisión, excluidos de Git
```

| Para profundizar en… | Documentación |
|---|---|
| El sistema completo | [Mapa editable Excalidraw](TFG_JorgeLópezGómez.excalidraw) |
| Señal y separación entre datos, visualización e inferencia | [Especificación de origen](docs/architecture/issue_94_contrato_senal_procesamiento_inferencia.md) · [contrato temporal implementado](docs/architecture/longitudes_v3_e4c2.md) |
| Duración, evaluación y procedencia | [Perfiles temporales](docs/architecture/longitudes_v3_e4c2.md) · [evaluación pareada](docs/ml/e4c3_evaluacion_completa.md) · [auditoría](docs/ml/e4c3_auditoria_procedencia.md) |
| Modelos y comportamiento actual | [Coordinación automática](docs/ml/e5c_monitorizacion_automatica.md) · [compatibilidad por fuente](docs/ml/e5d_decision_final.md) |
| Las tres vistas | [Diseño de las tres vistas](docs/architecture/e7_vistas_operativas.md) · [verificación de las vistas](docs/verification/e7_vistas_operativas.md) |
| Investigación de latidos | [Protocolo experimental](docs/ml/protocolo_experimental.md) · [selección en validación](ml/notebooks/07_seleccion_modelos_clasicos_ecg_v2.ipynb) · [evaluación final por clase](ml/notebooks/08_evaluacion_final_modelo_clasico_ecg_v2.ipynb) |
| Hardware y comunicaciones | [Dispositivo](docs/hardware/dispositivo_ecg.md) · [MQTT/TLS](docs/security/mqtt_tls_seguridad.md) |
| Evolución del trabajo | [Cierre Sprint 06](docs/sprint/cierreSprint06.md) · [07](docs/sprint/cierreSprint07.md) · [08](docs/sprint/cierreSprint08.md) · [09](docs/sprint/cierreSprint09.md) · [10](docs/sprint/cierreSprint10.md) · [plan tras la tutoría](docs/sprint/plan_post_tutoria_2026-11-03.md) |

Los informes históricos conservan decisiones, pruebas y pendientes de su fecha. Para el funcionamiento vigente, usa los contratos temporales, la coordinación automática, la decisión de alcance del Criterio y las vistas descritas aquí.

## Privacidad, licencia y glosario

El repositorio conserva código, plantillas, protocolos, manifiestos, particiones y pruebas. Se mantienen fuera de Git las credenciales `.env` y `secrets.h`, claves privadas, señales RAW, capturas propias, checkpoints y evidencias privadas. Un identificador pseudónimo no convierte una señal en dato público. Un clon nuevo necesita los recursos autorizados para reproducir las funciones que dependen de ellos.

El software se distribuye bajo [licencia MIT](LICENSE). Los conjuntos de datos, modelos de terceros y recursos externos conservan sus propias condiciones de uso y atribución.

La fuente de referencia para ritmos es **Moody, G. y Mark, R. (2005), [MIT-BIH Arrhythmia Database, versión 1.0.0](https://physionet.org/content/mitdb/1.0.0/), PhysioNet**, DOI: `10.13026/C2F305`. Su ficha incluye las condiciones de uso, anotaciones y referencias originales. Las adaptaciones, particiones y resultados de este TFG se documentan en los informes de este repositorio.

| Término | Significado en este proyecto |
|---|---|
| ECG / FC | Electrocardiograma / frecuencia cardíaca estimada. |
| N / AFIB | Clases del experimento: ritmo normal anotado / fibrilación auricular. |
| ADC / mV | El dispositivo entrega cuentas del conversor analógico-digital. MIT-BIH expresa amplitudes físicas en milivoltios. |
| MLII | Derivación modificada II de los registros MIT-BIH utilizados. |
| CNN / FCN / TCN | Red neuronal convolucional / red totalmente convolucional / red convolucional temporal. |
| Segmento / cadencia | Duración de señal de cada entrada / separación temporal entre análisis. |
| Ensemble / comité | El ensemble promedia las puntuaciones de tres redes. El comité suma los pesos de cuatro votos. |
| FP / FN | Falso positivo / falso negativo frente a una referencia comparable. |
| RAW / Replay | Datos originales conservados / reproducción de una señal registrada. |
