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

El proyecto conecta un dispositivo ECG experimental con una aplicación que permite observar señales, reproducir registros y comparar predicciones de aprendizaje automático con anotaciones de referencia. Integra ingeniería de adquisición y comunicaciones, desarrollo de interfaz y evaluación reproducible de modelos, conservando la procedencia de cada resultado.

> **Alcance:** prototipo académico sin validación clínica. No está destinado a diagnosticar ni a dirigir actuaciones en emergencias. Las demostraciones de interfaz y los resultados de investigación se identifican por separado.

**Para empezar:** la [demostración sin dispositivo](#inicio-rápido-sin-dispositivo) permite probar la interfaz sin pesos entrenados. Para evaluar el trabajo, consulta [arquitectura](#arquitectura), [resultados y límites](#resultados-y-límites-científicos) y el [mapa editable del proyecto](TFG_JorgeLópezGómez.excalidraw).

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

| Área | Funcionalidad implementada |
|---|---|
| Adquisición | ESP8266, muestras A0, comunicación MQTT sobre TLS y conservación de tiempos e índices originales. |
| Visualización | ECG en Directo o Replay, tres vistas de trabajo, temas claro/oscuro, escala y ventana visible configurables. |
| Reproducción | Capturas CSV, biblioteca MIT-BIH con control de acceso y tramos de demostración reproducibles. |
| Análisis | Ensemble V3, entradas reales de 5, 7 y 10 s y selección de cadencia; Criterio de expertos sobre MIT-BIH. |
| Consulta | FC estimada, eventos provisionales, intervalos históricos, comparación con referencia y desglose de votos. |
| Investigación | Protocolos, particiones por participante, pruebas, estudios de duración/cadencia y conservación de errores y resultados negativos. |

La plataforma distingue tres fuentes con capacidades diferentes:

| Fuente | Visualización | V3 | Criterio de expertos |
|---|---|---|---|
| **MIT-BIH original autorizado** | ECG MLII en mV, 360 Hz y anotaciones disponibles | Cuatro perfiles temporales | MIT-BIH MLII, 10 s de entrada cada 10 s |
| **Capturas/CSV del dispositivo** | Cuentas ADC y reloj de la captura | Experimental, si satisface el contrato de señal | No disponible |
| **Directo** | Muestras recibidas por MQTT/WebSocket | Experimental, si satisface el contrato de señal | No disponible |

Un CSV que declara «MLII» o «mV» no acredita por sí solo la procedencia ni las condiciones exigidas por el comité. Los ejemplos artificiales sirven para probar el software; no son registros de pacientes ni evidencia de precisión diagnóstica.

## Inicio rápido sin dispositivo

Este recorrido prueba la interfaz con una señal artificial incluida. **No requiere ESP8266, Mosquitto, datasets privados, entorno Python de aprendizaje automático ni checkpoints.** Sí necesita Python 3 como utilidad del lanzador.

El arranque documentado utiliza **Linux y Bash**. Requisitos:

- Node.js compatible con Vite: `^20.19.0 || >=22.12.0`, y npm.
- Python 3, `curl`, `setsid` y `flock`; los dos últimos pertenecen a `util-linux`.
- Puertos locales libres: `4000` para el backend, salvo configuración distinta, y `5173` para la web.

Desde la raíz de tu copia del repositorio:

```bash
npm --prefix backend ci
npm --prefix frontend ci
ECG_MQTT_DISABLED=true ./scripts/iniciar_ecg.sh --sin-tls --sin-firmware
```

Abre **http://127.0.0.1:5173** y sigue este recorrido:

1. Selecciona **Replay → Capturas/CSV**.
2. Pulsa **Probar con datos de ejemplo**.
3. Elige **Captura artificial · picos periódicos** y pulsa **Cargar ejemplo**.
4. Pulsa **Reproducir** y prueba Monitor, Panorámica y Revisión.

Podrás observar el trazado y los controles aunque los modelos no estén disponibles. El historial de clasificación necesita resultados previos: cargar este ejemplo no garantiza una predicción ni una referencia clínica.

El lanzador espera primero la respuesta HTTP del backend y después la de Vite. Mantén su terminal abierta; **Ctrl+C** detiene los procesos que ha creado. Los logs quedan en una carpeta nueva bajo `private/arranque/`. No cierra servicios que ya estuvieran ejecutándose.

Para comprobar requisitos y puertos sin arrancar nada:

```bash
./scripts/iniciar_ecg.sh --sin-tls --check
```

`--sin-tls` solo omite la actualización TLS. `--sin-firmware` omite la detección y carga USB. **`ECG_MQTT_DISABLED=true` es lo que evita conectar el backend a MQTT** y también omite la carga del firmware. Una respuesta correcta de `/health` acredita HTTP disponible; no acredita dispositivo conectado ni modelos preparados.

## Arquitectura

```mermaid
flowchart LR
    Device["Dispositivo ESP8266 · A0"] -->|"MQTT sobre TLS"| Broker["Mosquitto"]
    Broker --> Backend["Backend Node.js / Express"]
    Backend -->|"WebSocket · señal en Directo"| Web["Frontend React / Vite"]
    CSV["Captura CSV local"] -->|"Replay en navegador"| Web
    Library["MIT-BIH y capturas almacenadas"] -->|"Lectura autorizada"| Backend
    Web -->|"HTTP · datos y sesiones"| Backend
    Backend -->|"Ventanas de señal admisibles"| Models["Trabajadores Python / PyTorch"]
    Models -->|"Resultados e identidad de intervalo"| Backend
    Backend -->|"HTTP · datos y resultados"| Web
    Annotations["Anotaciones MIT-BIH autorizadas"] -.->|"Referencia independiente"| Comparison["Comparación en interfaz"]
    Web --> Comparison
```

El navegador no recibe credenciales MQTT. El backend controla los recursos locales y las sesiones analíticas; los trabajadores ejecutan la preparación y los modelos. La referencia anotada se consulta para comparar resultados y **no entra como etiqueta en la inferencia**. La preparación de modelos no detiene la recepción ni el trazado del ECG.

El [mapa completo en Excalidraw](TFG_JorgeLópezGómez.excalidraw) comienza con **una vista integral conectada del sistema**, desde los electrodos hasta la aplicación, los modelos y la investigación. Ábrelo con **Abrir** en un editor compatible con Excalidraw o con su extensión local; no hace falta publicar ni compartir el dibujo. El marco **00** reúne adquisición, MQTT/TLS, backend, capturas, Replay, navegador, sesiones, trabajadores y artefactos científicos. Amplía el zoom para seguir cada conexión; los componentes enlazan con sus fuentes del repositorio.

Debajo se conservan **ocho láminas de detalle**: **01** aportaciones → **02** adquisición → **03** vistas y sesiones → **04** inferencia V3 → **05** investigación de latidos y ritmos → **06** comparación multiescala → **07** comité de modelos → **08** reproducibilidad y límites. Cada marco puede consultarse o exportarse por separado. El marco **09** conserva la idea inicial; sus opciones tecnológicas no describen la implementación actual.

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

En Revisión, **V3** y **Criterio de expertos** seleccionan historiales distintos, aunque sus tiempos y clases puedan coincidir. Pulsa un intervalo para consultar su resultado conservado: la acción no desplaza el ECG ni vuelve a ejecutar el modelo. **Volver al último** devuelve la tarjeta del Criterio al resultado más reciente.

Los controles **5/8/10/20 s** cambian solo la duración visible de la gráfica. El filtro visual actúa sobre el trazado y conserva los datos RAW. Ni la ventana visible ni el refresco visual de FC cambian la longitud que recibe el clasificador.

Los temas claro/oscuro conservan los mismos controles. Con poca altura, pantalla estrecha o zoom puede ser necesario desplazarse, también hasta la acción de apertura de un diálogo. La redistribución evita ocultar funciones; no promete que todo quepa a la vez en cualquier pantalla.

### Biblioteca MIT-BIH

En **Replay → MIT-BIH → Elegir registro** hay tres vistas mutuamente excluyentes:

- **Disponibles:** vista inicial, con registros accesibles en la instalación.
- **Todos:** catálogo completo, conservando las restricciones de acceso y disponibilidad.
- **Demostraciones:** tres tramos canónicos con registro, canal, intervalo y referencia anotada.

**Abrir registro** carga el registro completo. **Abrir tramo** aplica los límites de una demostración y conserva su reloj original. Cambiar la vista del diálogo no carga señales ni inicia un análisis.

| Demostración | Registro / canal | Tramo original | Referencia anotada |
|---|---|---|---|
| Caso N | 100 / MLII | 10–50 s · 00:10–00:50 | N |
| Caso AFIB | 210 / MLII | 1120–1160 s · 18:40–19:20 | AFIB |
| Caso mixto | 201 / MLII | 450–550 s · 07:30–09:10 | N → AFIB → nodal → N |

El extremo final de cada tramo está excluido. Son registros de **entrenamiento** elegidos para mostrar el funcionamiento; acertarlos no constituye una evaluación independiente. El caso mixto contiene ritmo nodal, que no se transforma artificialmente en N o AFIB. La [guía de demostraciones](docs/ml/demo_n_afib_e2_guia.md) conserva las predicciones observadas y las transiciones.

### Sesiones de análisis

Con los artefactos de IA preparados y una fuente admisible:

1. Carga una referencia o captura; las demostraciones se abren pausadas.
2. Elige el perfil V3 en **Configurar → Perfil de análisis**, antes de una sesión activa.
3. **Preparada** significa que los artefactos están cargados; no que exista una predicción.
4. Pulsa **Reproducir/Reanudar**. Al avanzar la fuente, la coordinación automática admite las ventanas completas y prepara/inicia los análisis autorizados.
5. Consulta los resultados junto a sus intervalos originales. **Detener análisis** suspende ese análisis; **Reanudar análisis** levanta la suspensión. Cambiar de fuente o de vista no anula una parada manual.

La [coordinación automática](docs/ml/e5c_monitorizacion_automatica.md) describe el funcionamiento vigente. Las guías históricas que indican inicio manual conservan el comportamiento de su fecha.

## Cómo interpretar el análisis

### V3 y las duraciones

**CNN 1D multiescala · ensemble V3** combina la media de scores de tres redes C1, conservando pesos y umbral originales. Solo hay un perfil por sesión:

| Perfil | Segmento que recibe cada red | Análisis cada | Alcance |
|---|---:|---:|---|
| **10/10** | 10 s | 10 s | Opción inicial de referencia |
| **10/5** | 10 s | 5 s | Experimental, ventanas solapadas |
| **7/5** | 7 s | 5 s | Transferencia experimental de pesos entrenados con 10 s |
| **5/5** | 5 s | 5 s | Transferencia experimental de pesos entrenados con 10 s |

Son entradas reales de 3600, 2520 o 1800 muestras en la rejilla de 360 Hz. No se rellenan ni estiran señales para aparentar otra duración. La primera decisión depende del soporte completo y de la rejilla original: 7/5 no garantiza una respuesta a los siete segundos. El final normal de Replay drena ventanas completas pendientes; la cola incompleta no se clasifica. Los [contratos temporales](docs/architecture/longitudes_v3_e4c2.md) detallan estas reglas.

### Qué significa «Criterio de expertos»

Es un **comité de cuatro bloques de modelos**, no una valoración realizada por cuatro sanitarios: **V3, CNN C2, FCN y TCN**. V3 cuenta como un bloque, aunque contenga tres redes. El comité suma los pesos de sus decisiones nativas y muestra votos, contribuciones y desacuerdos. La falta de un experto impide emitir una decisión global completa.

Su alcance operativo es **MIT-BIH original autorizado, MLII, mV y 360 Hz, con 10 s de entrada cada 10 s**. No se ofrece en Directo ni en Capturas/CSV porque no están acreditadas las condiciones físicas de entrada de todos sus miembros. La [decisión de alcance](docs/ml/e5d_decision_final.md) explica esta delimitación.

La masa de voto no es una probabilidad clínica. La explicación disponible es aritmética —pesos, votos y contribuciones—; no atribuye la decisión a ondas concretas del ECG. La atribución de señal no está habilitada y la revisión experta sigue pendiente.

### Referencia, predicción y FC son cosas diferentes

- **Referencia anotada:** etiqueta procedente de MIT-BIH para el intervalo original. Se mantiene separada de la entrada de los predictores.
- **Predicción V3 / Criterio:** decisiones calculadas a partir de la señal. Pueden coincidir o discrepar con la referencia.
- **FC estimada:** lectura derivada de eventos provisionales, con actualización visual principal cada segundo. Su mosaico de colores no clasifica N/AFIB.

En **FC estimada → Ajustar rango** puedes cambiar la referencia inicial de **60–100 lpm** para la sesión de Directo o la captura de Replay. El rango elegido determina el color y la descripción de la lectura y, si activas el sonido, los límites del aviso. El ajuste se conserva al cambiar de vista o tema. Una sesión nueva, otra carga de captura o una recarga de la página comienzan con el rango inicial y el sonido desactivado.

**Activar sonido** habilita un aviso experimental por FC fuera de rango. Dos pitidos breves indican que al menos tres estimaciones válidas con eventos distintos han permanecido por encima del máximo o por debajo del mínimo durante cinco segundos de señal o más. Si la FC sigue al mismo lado del rango, una nueva estimación puede generar un recordatorio tras al menos 15 segundos reales desde el último aviso. El monitor confirma la recuperación con tres estimaciones nuevas consecutivas dentro del rango, incluidos ambos límites. Pausar Replay, perder la señal válida o pulsar **Desactivar sonido** interrumpe el aviso. La demostración con capturas reales se describe en el [README del frontend](frontend/README.md#arquitectura-visual).

Una AFIB de referencia predicha N es un **falso negativo**; una N predicha AFIB es un **falso positivo**, cuando la ventana tiene referencia binaria comparable. «Transición», «no comparable» y «sin resultado» no equivalen a N. N es la clase de este experimento y no descarta otras alteraciones. El resaltado AFIB identifica el soporte de una predicción, no delimita por sí mismo un episodio fisiológico.

La independencia durante la inferencia no hace inéditos los datos: las demostraciones de entrenamiento ya pertenecen al desarrollo del modelo. Las métricas deben interpretarse con su partición y población.

## Preparación de IA y adquisición en Directo

### Habilitar los modelos y los registros reales

La demostración artificial anterior no necesita estos recursos. Para utilizar IA y MIT-BIH hacen falta el entorno **`.venv-ritmos`**, los artefactos originales y los permisos de las fuentes. El [entorno de ritmos](docs/ml/issue_95_candidatos_entorno_ritmos.md) documenta Python 3.12.3 y sus dependencias fijadas; el entorno histórico `.venv` de latidos se mantiene separado.

El arranque **no descarga datos ni entrena modelos**. Entre los recursos locales necesarios están:

- MIT-BIH original autorizado: `ml/data/raw/mitbih_original/1.0.0/`.
- Paquete V3: `ml/models/rhythm_v1/own_nafib_20261030_v3_local/`.
- Checkpoints y manifiestos referenciados por los servicios; el Criterio utiliza seis checkpoints para cuatro bloques.

La [guía del modelo V3](docs/ml/GUIA_USO_MODELO_PROPIO_V3.md#arranque) y el [cierre de integración del Criterio](docs/ml/e5c_cierre_integracion.md) detallan el paquete correspondiente. Si faltan recursos o autorización, la aplicación conserva un motivo de indisponibilidad; abrir el catálogo no concede acceso al test reservado.

### Configurar Directo y TLS

Además del entorno web, se necesitan Mosquitto configurado con TLS, usuario y ACL, `openssl`, `ip`, `ss`, `systemctl`, acceso a `sudo` y PlatformIO para cargar firmware. Crea los archivos locales **solo si todavía no existen**:

```bash
[ -f backend/.env ] || cp backend/.env.example backend/.env
[ -f frontend/.env ] || cp frontend/.env.example frontend/.env
[ -f firmware/ecg-device/include/secrets.h ] || cp firmware/ecg-device/include/secrets.example.h firmware/ecg-device/include/secrets.h
```

Configura las credenciales MQTT y la CA en `backend/.env`, y la WiFi/broker en `secrets.h`. Las plantillas no sustituyen la configuración de Mosquitto. Sigue la [guía MQTT/TLS](docs/security/mqtt_tls_seguridad.md).

Para comprobar TLS con la IP actual, preparar el dispositivo y arrancar ambos servicios:

```bash
./scripts/iniciar_ecg.sh
```

El lanzador comprueba requisitos y puertos y ejecuta [la actualización TLS/IP](scripts/mqtt/actualizar_tls_broker_ip_actual.sh). Conserva el certificado si sigue siendo válido para la IP y los nombres locales y corresponde a la CA y la clave configuradas. Si necesita renovarlo, cambia también su huella. En ambos casos sincroniza el host/fingerprint de `secrets.h` y la configuración MQTT del backend, despliega los certificados y reinicia Mosquitto. Requiere `~/mqtt-certs/ca.crt`, `ca.key` y `server.key`: **no crea la infraestructura TLS inicial**.

Después busca PlatformIO en `PATH` o en `~/.platformio/penv/bin` y detecta los puertos USB compatibles con la placa. Si encuentra un único candidato, muestra el puerto y solicita confirmar que el prototipo está desconectado del sujeto y los electrodos están desconectados del sistema, según el [procedimiento de carga](docs/architecture/issue_108_instrumentacion_diagnostico_adquisicion.md#7-operativa-posterior-para-jorge--no-ejecutada-en-fase-1). Tras la confirmación, **compila y carga el firmware con la configuración actual**, espera a que termine y arranca backend y frontend. La salida de PlatformIO queda en `private/arranque/<ejecución>/firmware.log`.

Antes de preparar el firmware, el lanzador comprueba el ahorro energético de la interfaz Wi-Fi de la ruta de salida y, si está activado, intenta desactivarlo temporalmente con `iw` o `iwconfig`. Utiliza la autorización `sudo` disponible tras el paso TLS. Si faltan herramientas o permisos, avisa y continúa con la web. El ajuste evita una fuente de retrasos observada al usar el portátil como broker mediante un punto de acceso móvil. No modifica el perfil de red y puede perderse al reconectar o reiniciar. `--sin-ajuste-wifi` conserva la configuración existente y `ECG_MQTT_DISABLED=true` omite esta comprobación.

Si Directo se retrasa después de reconectar la red, puede repetirse únicamente esta comprobación, sin reiniciar los servicios ni cargar firmware:

```bash
sudo -v
bash scripts/mqtt/preparar_wifi_directo.sh
```

Si no hay dispositivo, falta PlatformIO, se rechaza la confirmación o falla la carga, muestra el motivo y continúa con la web para poder usar Replay. Con varios puertos candidatos no elige uno al azar. Para seleccionar el del ESP8266:

```bash
./scripts/iniciar_ecg.sh --puerto /dev/ttyUSB0
```

**Modificar `secrets.h` no actualiza la placa hasta completar la carga.** Si el dispositivo está conectado solo por Wi-Fi, se necesita conectarlo por USB para cargar el firmware cuando cambien la IP o la huella. El lanzador no cambia las credenciales Wi-Fi. Directo requiere que el dispositivo pueda acceder al broker desde su red. El éxito de la carga no demuestra por sí solo recepción de muestras, que debe comprobarse en la aplicación.

| Opción | Efecto |
|---|---|
| Sin opciones | Comprueba/actualiza TLS/IP, ofrece compilar y cargar la placa USB y arranca la web. |
| `--sin-tls` | Conserva certificados y configuración MQTT. Mantiene la preparación USB. |
| `--sin-firmware` | Omite detección y carga USB, manteniendo la actualización TLS y el arranque web. |
| `--sin-ajuste-wifi` | Omite el ajuste temporal del ahorro energético Wi-Fi. |
| `--puerto /dev/ttyUSB0` | Selecciona explícitamente el puerto del dispositivo. Requiere la misma confirmación física. |
| `--check` | Comprueba requisitos y puertos; no renueva ni arranca. |
| `--sin-tls --check` | Comprueba solo los requisitos del arranque sin renovación. |

El backend usa su puerto configurado (`4000` por defecto) y ruta WebSocket (`/ws/ecg`). El lanzador comunica esas direcciones al frontend y fija Vite en `127.0.0.1:5173`. Si un puerto está ocupado, se detiene sin cerrar el servicio previo. **Ctrl+C** cierra sus procesos web; Mosquitto permanece como servicio del sistema.

Abre `http://127.0.0.1:5173` o `http://localhost:5173`. Para estas dos direcciones HTTP locales, el cliente usa el mismo nombre de host de la pestaña al llamar a una API local, conservando su puerto y ruta. Así se evita mezclar `localhost` con `127.0.0.1`, combinación que el navegador considera `cross-site` y que la protección local rechaza. No se cambian destinos remotos ni se desactiva esa protección. La IP WiFi del broker es independiente de estas direcciones web.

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

Hay dos líneas de investigación distintas: **latidos N/S/V/F/Q**, con el dataset segmentado de Kaggle derivado de MIT-BIH, y **ritmos N/AFIB**, con registros continuos MIT-BIH originales. Sus particiones, objetivos y métricas no son intercambiables. La línea clásica de latidos está cerrada en su [informe de resultados](docs/ml/issue_85_modelos_clasicos_ecg.md).

La [evaluación ampliada de ritmos](docs/ml/e4c3_evaluacion_completa.md) comparó segmentos reales de 5, 7 y 10 s con **cadencia común de 5 s**. La validación pareada utiliza **2316 instantes comunes: 2043 N y 273 AFIB, de ocho participantes**. Exige referencia pura e igual para las tres longitudes; la selección no depende del acierto del modelo.

| Entrada | Macro-F1 | Falsos positivos | Falsos negativos | Sensibilidad AFIB |
|---|---:|---:|---:|---:|
| 5 s | 0,89758 | 73 | 32 | 88,28 % |
| 7 s | 0,91439 | 61 | 26 | 90,48 % |
| 10 s | 0,92286 | 50 | 27 | 90,11 % |

Macro-F1 es la media de los F1 de N y AFIB; no es el porcentaje total de aciertos. En esta cohorte, 10 s obtiene la mayor Macro-F1 y menos falsos positivos. 7 s reduce un falso negativo neto, con once falsos positivos más. Las matrices y análisis por participante están en el informe enlazado.

Para interpretar estos resultados:

- Son datos de **desarrollo reutilizado**, no todo MIT-BIH ni un test independiente. Los 28 registros de entrenamiento —27 participantes— se analizaron aparte.
- AFIB procede de solo **dos participantes**; 255 de sus 273 soportes pertenecen al registro 203. Las ventanas solapadas no son observaciones independientes.
- Se conservaron los mismos pesos entrenados con 10 s. Esto estudia transferencia entre longitudes; **no demuestra una duración óptima** ni compara entrenamientos específicos para cada longitud.
- El [estudio del Criterio](docs/ml/e5c_resultados_criterio_expertos.md) conserva resultados negativos: no satisface los criterios exploratorios congelados en ambas direcciones. Estar integrado en la web no demuestra superioridad frente a V3.

El test reservado de ritmos no se utiliza en estas entregas para seleccionar configuraciones. La auditoría inicial de MIT-BIH precedió al particionado: no se afirma desconocimiento absoluto desde el origen. La línea de latidos también declara su uso histórico del test durante Sprint 1.

El dispositivo conserva cuentas ADC, con derivación no confirmada; no son amplitudes mV calibradas. Tres electrodos no equivalen a tres derivaciones. Su frecuencia objetivo es 200 Hz, pero pueden existir huecos y una frecuencia efectiva menor. No se acredita identificación anatómica de ondas R, exactitud fisiológica de FC ni generalización del modelo al dispositivo. Las capturas propias carecen de referencia clínica independiente. Véanse [adquisición y continuidad](docs/architecture/issue_84_tolerancia_latencia.md) y [alcance físico del comité](docs/ml/e5d_decision_final.md).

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

Las regresiones del lanzador simulan TLS y servicios; ejercitan procesos, señales, cancelación y bloqueo de duplicados sin renovar certificados reales. Las pruebas de interfaz con predicciones simuladas comprueban comportamiento, no precisión de los modelos. Las campañas científicas y las verificaciones con pesos entrenados tienen protocolos y recibos propios; no forman parte de estos comandos de arranque.

Los informes de cada entrega vinculan sus recuentos y evidencias al código comprobado. No se suman subconjuntos de una suite ni se atribuyen verificaciones antiguas a cambios posteriores. La compilación conserva un aviso conocido sobre el tamaño del paquete JavaScript principal; no es un fallo de compilación. Las [verificaciones de interfaz](docs/verification/e7_vistas_operativas.md) detallan sus tamaños, temas, casos simulados y límites visuales.

### Problemas frecuentes

| Síntoma | Qué comprobar |
|---|---|
| Puerto 4000 o 5173 ocupado | Cierra con Ctrl+C la instancia anterior que hayas iniciado; el lanzador no elimina procesos ajenos. |
| Error de versión Node o dependencia ausente | Comprueba `node --version` y repite `npm ci` en el componente indicado, usando la versión compatible. |
| TLS solicita archivos inexistentes | Completa primero la configuración inicial de Mosquitto/CA; para Replay usa el arranque sin MQTT ni renovación. |
| Web disponible, pero Directo sin señal | Comprueba estado MQTT, WiFi, host y fingerprint del firmware; vuelve a flashear tras renovar TLS. |
| Modelos no preparados o registro no disponible | Comprueba el motivo mostrado, el entorno Python, los artefactos locales y la autorización. No cambies etiquetas o permisos para ocultarlo. |
| No aparece el Criterio en CSV/Directo | Es el alcance previsto: solo opera sobre MIT-BIH autorizado, con su contrato 10/10. |
| Historial vacío o resultado no comparable | Debe existir una ventana analizada; una transición o referencia ausente no se convierte en N. |
| Faltan controles con zoom o poca altura | Desplázate por la página o el diálogo hasta las acciones inferiores. |

Si un servicio termina, consulta `backend.log` y `frontend.log` dentro de la carpeta de ese arranque en `private/arranque/`.

## Estructura y documentación

```text
backend/       API HTTP, MQTT/WebSocket, capturas, biblioteca y servicios analíticos
frontend/      React/Vite, trazado ECG, reproducción, tres vistas e historiales
firmware/      PlatformIO y firmware del dispositivo ESP8266
ml/            Preparación, modelos, particiones, estudios y pruebas científicas
docs/          Arquitectura, metodología, verificaciones, seguridad e historia
scripts/       Arranque local, configuración TLS y herramientas auxiliares
private/       Evidencias y logs locales, excluidos de Git
artifacts/tfg/ Figuras y paquetes locales de revisión, excluidos de Git
```

| Para profundizar en… | Documentación |
|---|---|
| El sistema completo | [Mapa editable Excalidraw](TFG_JorgeLópezGómez.excalidraw) |
| Señal y separación entre datos, visualización e inferencia | [Especificación de origen](docs/architecture/issue_94_contrato_senal_procesamiento_inferencia.md) · [contrato temporal implementado](docs/architecture/longitudes_v3_e4c2.md) |
| Duración, evaluación y procedencia | [Integración temporal E4-C2](docs/architecture/longitudes_v3_e4c2.md) · [evaluación E4-C3](docs/ml/e4c3_evaluacion_completa.md) · [auditoría](docs/ml/e4c3_auditoria_procedencia.md) |
| Modelos y comportamiento actual | [Coordinación automática](docs/ml/e5c_monitorizacion_automatica.md) · [decisión E5-D](docs/ml/e5d_decision_final.md) |
| Las tres vistas | [Arquitectura E7](docs/architecture/e7_vistas_operativas.md) · [verificación E7](docs/verification/e7_vistas_operativas.md) |
| Investigación de latidos | [Protocolo experimental](docs/ml/protocolo_experimental.md) · [resultados congelados](docs/ml/issue_85_modelos_clasicos_ecg.md) |
| Hardware y comunicaciones | [Dispositivo](docs/hardware/dispositivo_ecg.md) · [MQTT/TLS](docs/security/mqtt_tls_seguridad.md) |
| Evolución del trabajo | [Cierre Sprint 06](docs/sprint/cierreSprint06.md) · [07](docs/sprint/cierreSprint07.md) · [08](docs/sprint/cierreSprint08.md) · [09](docs/sprint/cierreSprint09.md) · [10](docs/sprint/cierreSprint10.md) · [plan tras la tutoría](docs/sprint/plan_post_tutoria_2026-11-03.md) |

Los informes históricos conservan decisiones, pruebas y pendientes de su fecha. Para el funcionamiento vigente, usa los contratos temporales, la coordinación automática, la decisión de alcance del Criterio y las vistas descritas aquí.

## Privacidad, licencia y glosario

El repositorio conserva código, plantillas, protocolos, manifiestos, particiones y pruebas. Se mantienen fuera de Git las credenciales `.env` y `secrets.h`, claves privadas, señales RAW, capturas propias, checkpoints y evidencias privadas. Un identificador pseudónimo no convierte una señal en dato público. Un clon nuevo necesita los recursos autorizados para reproducir las funciones que dependen de ellos.

El software se distribuye bajo [licencia MIT](LICENSE). Los datasets, modelos de terceros y recursos externos conservan sus propios términos y requisitos de atribución; la licencia del repositorio no los sustituye. Los pesos y datos locales no se incluyen por el hecho de documentar sus rutas.

La fuente de referencia para ritmos es **Moody, G. y Mark, R. (2005), [MIT-BIH Arrhythmia Database, versión 1.0.0](https://physionet.org/content/mitdb/1.0.0/), PhysioNet**, DOI: `10.13026/C2F305`. Su ficha incluye las condiciones de uso, anotaciones y referencias originales. Las adaptaciones, particiones y resultados de este TFG se documentan en los informes enlazados; no se atribuyen a los autores del dataset.

| Término | Significado en este proyecto |
|---|---|
| ECG / FC | Electrocardiograma / frecuencia cardíaca estimada. |
| N / AFIB | Clases del experimento: ritmo normal anotado / fibrilación auricular. |
| ADC / mV | Cuentas del conversor analógico-digital / milivoltios; no son unidades intercambiables. |
| MLII | Derivación modificada II de los registros MIT-BIH utilizados. |
| Segmento / cadencia | Duración de señal de cada entrada / separación temporal entre análisis. |
| Ensemble / comité | Combinación de modelos; V3 reúne tres C1 y el Criterio combina cuatro bloques. |
| FP / FN | Falso positivo / falso negativo frente a una referencia comparable. |
| RAW / Replay | Datos originales conservados / reproducción de una señal registrada. |
