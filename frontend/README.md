# ECG Research Monitor — frontend

Frontend React/Vite de la plataforma experimental de adquisición y visualización ECG del TFG. La aplicación reutiliza el mismo visor `canvas` para dos fuentes:

```text
Directo:    dispositivo → MQTT/TLS → backend → WebSocket → frontend
Replay CSV: archivo CSV → parser local → buffer de replay → frontend
```

La interfaz mantiene la limitación de uso junto al contexto de la señal mediante los chips compactos `Uso experimental · no diagnóstico` y `ADC crudo · 0–1023 · sin calibrar`. La explicación completa se conserva en `Información técnica`: el frontend no confirma una derivación clínica, no determina el estado fisiológico de una persona y no sustituye a un dispositivo médico.

## Funciones implementadas

- modo `Directo` con conexión WebSocket, reconexión automática y estado MQTT comunicado por el backend;
- modo `Replay CSV` independiente del dispositivo y del broker para archivos cargados manualmente;
- carga CSV mediante selector o arrastrar y soltar;
- biblioteca de capturas locales servida por el backend;
- transporte de replay con un único botón dinámico `Reproducir / Pausar / Reanudar`, reinicio, saltos de ±5 s, barra de progreso y velocidades `0.5×`, `1×` y `2×`;
- visor ECG en `canvas` con ventanas de 5, 8, 10 y 20 segundos;
- escala visual automática o rango ADC completo `0–1023`;
- cuadrícula visual opcional, sin calibración clínica;
- `Marcadores R?` opcionales para señalar candidatos experimentales;
- `Congelar trazado / Reanudar trazado` exclusivamente en Directo y a partir de dos muestras; congela el canvas y su análisis asociado mientras la adquisición continúa;
- panel lateral progresivo con pulso experimental, R-R/ADC, análisis de picos, contexto disponible y detalles técnicos contraídos;
- previsualización de los metadatos reconocidos de un CSV antes de iniciar su reproducción;
- estimación experimental de intervalo R-R y pulso aproximado;
- gestión local de capturas por sujeto anonimizado y sesión;
- `Pantalla completa` con Fullscreen API y adaptación visual si el navegador rechaza el fullscreen, sin retirar controles ni datos;
- temas oscuro y claro con la misma semántica; la paleta clara refuerza fondos, bordes, texto secundario, controles y cuadrícula;
- diseño responsive desde escritorio de presentación hasta móvil;
- estado de recuperación con recarga ante un error inesperado de React.

## Arquitectura del frontend

```text
src/
├── App.jsx                         # Orquestación de fuente, visor, diálogos y presentación
├── components/
│   ├── AppDialog.jsx               # Diálogo modal nativo reutilizable
│   ├── AppErrorBoundary.jsx         # Estado recuperable ante errores inesperados de React
│   ├── AppHeader.jsx               # Identidad, fuente, estado y acciones globales
│   ├── CaptureControls.jsx         # Inicio, fin, carga y borrado de capturas
│   ├── DataSourceControls.jsx      # Dropzone, metadatos y transporte de replay
│   ├── EcgMonitor.jsx              # Renderizado del trazado en canvas
│   ├── EcgToolbar.jsx              # Ventana, escala y opciones del visor
│   ├── Icons.jsx                   # Iconos SVG locales y accesibles desde sus botones
│   ├── LiveSourceBar.jsx           # Flujo y explicación de la fuente directa
│   ├── StatusPanel.jsx             # Estado, métricas y contexto experimental
│   └── TechnicalPanel.jsx          # Inspección secundaria de conexiones y buffer
├── hooks/
│   ├── useEcgCapture.js            # API HTTP de capturas locales
│   ├── useEcgReplay.js             # Estado y motor temporal del replay
│   └── useEcgWebSocket.js          # WebSocket, reconexión y buffer directo
├── lib/
│   ├── ecgCsv.js                   # Parseo, normalización y advertencias CSV
│   ├── ecgPulse.js                 # Estimación experimental R-R/pulso
│   ├── ecgStatus.js                # Estado operativo derivado sin inferencias médicas
│   ├── ecgUiPolicy.js              # Política de congelación y estados vacíos progresivos
│   └── ecgStream.js                # Normalización, límite y estadísticas del buffer
└── styles/
    ├── tokens.css                  # Colores, espaciado, radios y temas
    └── app.css                     # Layout, componentes, responsive y movimiento
```

`App.jsx` mantiene una única fuente activa y entrega al mismo `EcgMonitor` el buffer de directo o el de replay. La lógica de transporte, normalización, estado y estimación permanece fuera del componente de dibujo.

El buffer está limitado a `12000` muestras. Cuando se supera ese límite se descartan las más antiguas y el contador técnico registra el descarte.

### Arquitectura visual

La interfaz se organiza en tres niveles de prioridad:

1. una cabecera compacta con identidad, selector `Directo / Replay CSV`, un único estado operativo y acciones globales;
2. un workspace principal dominado por el canvas, su toolbar y el control contextual de la fuente activa;
3. un panel lateral progresivo con pulso experimental, R-R/ADC, disponibilidad del análisis de picos, contexto de adquisición y detalles técnicos contraídos.

Cada estado tiene un propietario visual principal para evitar mensajes repetidos: la cabecera ofrece una única etiqueta operativa breve, el estado vacío del canvas explica por qué no hay señal y qué acción realizar, la barra inferior de Directo describe exclusivamente la ruta técnica, y el lateral revela medidas y contexto solo cuando hay evidencia para mostrarlos. La banda académica extensa se ha sustituido por dos chips compactos junto a la señal; las limitaciones ampliadas permanecen consultables en `Información técnica`.

En tablet el panel lateral pasa debajo del visor. En presentación se conserva junto al canvas y se mantienen el selector de fuente, las acciones globales, el workbench de Directo o Replay, el contexto, el análisis y el acceso a conectividad; el layout los reorganiza para la exposición, pero no elimina información funcional.

La semántica cromática también es estable entre temas: verde para Directo con señal, azul para Replay, tonos neutros para espera o ausencia de evidencia, ámbar para una atención accionable y rojo para error. El texto y los iconos siguen comunicando el estado, por lo que el color nunca es la única señal.

## Modo Directo

El frontend usa por defecto:

```text
ws://localhost:4000/ws/ecg
```

`useEcgWebSocket` acepta mensajes `ecg_sample` y `ecg_batch`, normaliza las muestras válidas y reintenta la conexión cada tres segundos después de un cierre inesperado. Al cambiar a replay, la conexión directa se desactiva y se limpian correctamente socket y temporizadores.

La interfaz distingue los estados observables siguientes:

- conectando con el backend;
- reconectando;
- backend no disponible;
- WebSocket disponible pero MQTT no disponible;
- WebSocket y MQTT disponibles, esperando la primera muestra;
- recibiendo muestras;
- comunicaciones disponibles, pero sin muestras recientes.

Estos estados no equivalen a “dispositivo conectado”. El backend no aporta un heartbeat específico del dispositivo, calidad de contacto, batería ni estado WiFi. Tampoco se muestra latencia extremo a extremo: `time_ms` es tiempo relativo desde el arranque del dispositivo, no una marca temporal absoluta sincronizada.

La barra inferior muestra exclusivamente la ruta técnica `Dispositivo → MQTT/TLS → Backend · WS → Visor`, sin repetir el estado operativo detallado. El panel técnico secundario contiene URL WebSocket, API, topic, fase y reintentos WS, última actividad comunicada, contadores del buffer y frecuencia/intervalo declarados cuando existen.

En Directo, `Congelar trazado` solo se habilita cuando existen al menos dos muestras. Al activarlo fija el canvas, los marcadores y el análisis lateral asociado a ese instante; no detiene la recepción, el buffer real ni la actualización de `LiveSourceBar`. `Reanudar trazado` recupera el estado actual de la adquisición. Esta función no está disponible en Replay.

## Modo Replay CSV

El replay manual se ejecuta por completo en el navegador y no necesita dispositivo, MQTT, WebSocket ni backend. La biblioteca de sesiones locales sí necesita el backend para listar y servir los CSV guardados.

### Carga y metadatos

El panel acepta un `.csv` mediante:

- arrastrar y soltar sobre la zona de carga;
- botón `Seleccionar CSV`;
- botón `Cargar en replay` de una sesión de la biblioteca local.

Después del parseo se muestran, cuando están disponibles:

- nombre y tamaño del archivo;
- filas totales, válidas e ignoradas;
- duración normalizada;
- tiempo actual y progreso reproducido;
- frecuencia temporal detectada a partir de la mediana de los intervalos positivos;
- campos reconocidos;
- advertencias de parseo.

La primera muestra validada se conserva como previsualización de contexto. Si el CSV incluye campos como sesión, dispositivo, sujeto, protocolo o frecuencias declaradas, el panel lateral puede mostrarlos antes de pulsar `Reproducir`; los campos no incluidos no se inventan ni se convierten en una cuadrícula de valores repetidos.

La columna mínima obligatoria es `value`. Los campos reconocidos son:

```text
device_id, session_id, subject_id, protocol, source, lead, sample_index,
time_ms, time_s, acquisition_sampling_rate_hz, publish_interval_ms, value, topic
```

Reglas principales:

- se detecta delimitador coma o punto y coma;
- se admiten campos entre comillas y comillas dobles escapadas;
- las filas cuyo `value` no sea numérico se ignoran;
- se prioriza `time_ms`; si falta se usa `time_s` convertido a milisegundos;
- si no existe tiempo válido, se genera una línea temporal usando `publish_interval_ms`, la frecuencia declarada o un intervalo de 100 ms;
- los saltos temporales no positivos se sustituyen por un intervalo seguro;
- `sample_index` se genera si falta;
- `source`, `lead` y `protocol` usan `A0`, `unknown` y `replay_csv` como valores por defecto;
- los valores fuera de `0–1023` se conservan sin alterarlos, pero producen una advertencia.

El parser también avisa sobre cabeceras duplicadas, número de columnas irregular, tiempos generados y comillas sin cierre. No implementa carga JSON ni TXT.

### Transporte

El motor de replay usa `requestAnimationFrame` y la línea temporal normalizada. Incluye:

- un único control principal que cambia entre `Reproducir`, `Pausar` y `Reanudar` según el estado, más `Reiniciar`;
- saltos de cinco segundos hacia atrás o adelante;
- scrub mediante un control `range` con tiempo actual y duración;
- velocidades `0.5×`, `1×` y `2×`;
- estados `idle`, `loading`, `ready`, `playing`, `paused`, `finished` y `error`;
- reconstrucción del buffer al desplazar la posición, respetando el límite de muestras.

Replay no ofrece `Congelar trazado`: su única autoridad temporal es el transporte. Pausar conserva posición y buffer; reanudar continúa desde esa misma posición.

El fixture sintético recomendado es:

```text
docs/tests/fixtures/ecg_replay_sample.csv
```

## Visor y controles del canvas

La barra del visor ofrece:

| Control | Comportamiento |
| --- | --- |
| Ventana `5 / 8 / 10 / 20 s` | Cambia el intervalo temporal visible. |
| Escala `Automática` | Ajusta el rango visual a las muestras recientes con una amplitud mínima. |
| Escala `ADC completa 0–1023` | Fija el eje vertical al rango esperado de `analogRead(A0)`. |
| `Cuadrícula` | Muestra u oculta una referencia visual no calibrada. |
| `Marcadores R?` | Muestra u oculta marcadores experimentales; no son detecciones clínicas confirmadas. |
| `Congelar / Reanudar trazado` | Solo en Directo y con al menos dos muestras. Fija canvas y análisis; la adquisición y `LiveSourceBar` continúan. |
| `Vaciar señal` | Vacía el buffer visible de la fuente activa sin desconectar el transporte. |

`EcgMonitor` adapta el canvas a su contenedor y a `devicePixelRatio`, recorta el trazado dentro del área útil y agenda el dibujo con `requestAnimationFrame`. Un `ResizeObserver` y el evento de resize actualizan sus dimensiones; ambos se liberan al desmontar el componente.

El eje horizontal usa el tiempo de las muestras y la ventana elegida. Si falta `time_ms`, el dibujo aplica un paso visual de respaldo. La cuadrícula no representa `25 mm/s`, `10 mm/mV` ni otra calibración clínica.

## Métricas y estimación experimental

El panel lateral aplica divulgación progresiva y prioriza:

- pulso aproximado identificado como estimación experimental;
- último intervalo R-R aceptado por el algoritmo y valor ADC crudo actual;
- análisis de picos con estado `Estimación disponible`, `Sin intervalo válido`, `Analizando señal` o `Sin datos`;
- candidatos de pico, intervalos aceptados por el algoritmo y rango ADC reciente;
- contexto de adquisición solo con los metadatos realmente disponibles, o una explicación única cuando todavía no existen;
- previsualización del contexto reconocido de un CSV preparado, aunque el replay aún no haya comenzado;
- `Estado técnico` o `Detalles del replay` contraídos por defecto, con conexiones y contadores del buffer bajo demanda.

La estimación trabaja en el frontend sobre muestras con `value` y `time_ms`. Busca máximos locales sobre un umbral adaptativo, exige al menos 300 ms entre candidatos y solo acepta intervalos R-R entre 300 y 2200 ms. El pulso aproximado usa la media de hasta tres intervalos aceptados.

El rango ADC reciente es una descripción numérica del buffer, no una medida de calidad de señal, contacto de electrodos, estabilidad fisiológica ni diagnóstico. La interfaz declara de forma permanente que los marcadores son orientativos sobre ADC crudo y que no equivalen a una detección QRS clínica.

Limitaciones esenciales:

- señal A0 cruda, no calibrada en mV;
- derivación clínica no confirmada;
- el clasificador de ritmos mediante aprendizaje automático todavía no está integrado: pulso y marcadores R? no son una predicción de ritmo;
- sin filtrado digital robusto ni detección QRS validada;
- la publicación MQTT puede transportar muchos menos puntos que la adquisición interna;
- ruido, saturación, deriva o movimiento pueden alterar la estimación;
- sin validación clínica ni finalidad diagnóstica.

Estas limitaciones no se repiten como una banda extensa sobre todo el dashboard. Los chips compactos mantienen visible el alcance básico y `Información técnica` amplía, entre otros puntos, la ausencia de clasificador integrado, detección QRS validada, derivación confirmada y latencia extremo a extremo sincronizada.

## Capturas locales

El diálogo `Capturas experimentales` utiliza `VITE_ECG_API_URL` y permite:

- iniciar una captura en directo con `subject_id` anonimizado;
- indicar opcionalmente `session_id` o dejar que el backend genere el siguiente;
- finalizar la captura activa;
- actualizar y seleccionar la biblioteca local;
- cargar una sesión guardada en replay;
- eliminar una sesión o todas las sesiones de un sujeto mediante confirmación explícita.

Los identificadores admiten letras, números, guion y guion bajo. Mientras existe una captura activa no se puede cambiar a replay.

El backend guarda bajo:

```text
ml/data/real/raw/<subject_id>/<session_id>/captura_mqtt_original.txt
ml/data/real/processed/<subject_id>/<session_id>/samples.csv
ml/data/real/metadata/<subject_id>/<session_id>.json
```

No se deben introducir nombres, DNI, historia clínica ni otros datos personales. Las capturas reales están excluidas del control de versiones.

## Pantalla completa y temas

`Pantalla completa` usa la Fullscreen API cuando está disponible. También activa un layout interno orientado a presentación que:

- amplía la prioridad del canvas sin crear una versión funcionalmente distinta del dashboard;
- conserva selector `Directo / Replay CSV`, estado, acciones globales, toolbar y workbench de la fuente activa;
- mantiene pulso, R-R, ADC, análisis de picos, contexto de adquisición y los detalles técnicos contraídos de la fuente activa;
- conserva los chips de uso experimental/ADC sin calibrar, el acceso a las limitaciones técnicas y la acción para salir;
- reorganiza los elementos en lugar de ocultarlos;
- permite salir con `Escape` o al abandonar fullscreen.

Si el navegador rechaza `requestFullscreen`, el layout de pantalla completa sigue activo dentro de la pestaña. La aplicación dispone además de temas oscuro y claro basados en los mismos tokens semánticos: verde para Directo, azul para Replay, neutral para espera, ámbar para atención y rojo para error. En el tema claro se han reforzado el fondo general, las superficies elevadas, los bordes, el texto secundario, los estados deshabilitados y la cuadrícula del canvas para evitar la pérdida de jerarquía que producía la paleta anterior.

## Accesibilidad

La implementación incluye:

- estructura semántica con `header`, `main`, `section` y `aside`, además de grupos de controles identificados;
- botones con texto o nombre accesible y estados `aria-pressed`;
- estado global anunciado mediante `aria-live="polite"`;
- etiquetas asociadas a inputs, selectores y slider de replay;
- diálogos nativos, cierre con `Escape` y botones de cierre etiquetados;
- foco `:focus-visible` de alto contraste;
- estados comunicados con texto e icono, no únicamente por color;
- objetivos táctiles principales de al menos 44 px;
- resumen textual del canvas mediante `role="img"` y `aria-label`;
- adaptación a `prefers-reduced-motion`.

El canvas no ofrece todavía una tabla accesible de todas las muestras. La navegación completa debe verificarse manualmente con teclado y, antes de considerar el prototipo validado, con al menos un lector de pantalla.

## Responsive

Los estilos usan breakpoints en `1600`, `1280`, `1080`, `820`, `620` y `390` px:

- escritorio: canvas dominante y panel lateral;
- hasta 1080 px: visor y métricas apilados, con métricas en dos columnas;
- tablet: cabecera, herramientas y replay reorganizados;
- móvil: canvas a ancho completo, métricas en una columna y controles táctiles con objetivos de 44 px;
- 390 px o menos: acciones de cabecera en una fila propia.

El protocolo de revisión visual está en [`docs/tests/prueba_redisenio_frontend_ecg.md`](../docs/tests/prueba_redisenio_frontend_ecg.md).

## Configuración

Copiar `.env.example` a `.env` únicamente si hay que modificar las URLs:

```env
VITE_ECG_WS_URL=ws://localhost:4000/ws/ecg
VITE_ECG_API_URL=http://localhost:4000
```

`VITE_ECG_WS_URL` controla el canal en directo. `VITE_ECG_API_URL` se usa para listar, guardar, servir y eliminar capturas. El replay manual funciona aunque la API no esté disponible.

## Instalación y ejecución

Desde `frontend/`:

```bash
npm ci
npm run dev
```

Vite expone por defecto:

```text
http://localhost:5173/
```

Para el flujo directo completo deben estar activos Mosquitto, el backend y una fuente MQTT válida. Para probar solo la interfaz puede utilizarse replay con el fixture sintético.

Validación estática y build:

```bash
npm test
npm run lint
npm run build
npm run preview
```

Durante la sesión de rediseño del 15 de julio de 2026 se obtuvo:

- `npm ci`: correcto, 27 paquetes instalados desde el lockfile;
- `npm run dev`: servidor Vite operativo en `http://127.0.0.1:5174/`; el puerto predeterminado `5173` ya estaba ocupado en esta máquina;
- `npm test`: 11 pruebas correctas — cinco del parser CSV, tres de estados operativos y tres de políticas de interfaz;
- `npm run lint`: correcto;
- `npm run build`: correcto, 36 módulos transformados;
- prueba interactiva headless del fixture sintético: 36 filas válidas, 0 ignoradas, 3.5 s de duración, frecuencia temporal detectada de 10 Hz, 13 campos reconocidos y 0 advertencias;
- regresión actual de Chrome headless: 44/44 comprobaciones correctas, incluyendo botón único Replay, pausa real sin avance tras 850 ms, reanudación, ausencia de congelación en Replay, previsualización de metadatos, estados progresivos, ambos temas, presentación y controles visibles de al menos 44 px;
- integración adicional de Directo con WebSocket simulado: 7/7 comprobaciones; canvas y análisis permanecieron congelados mientras `LiveSourceBar` avanzó, reanudar recuperó el buffer y cambiar a Replay eliminó el snapshot;
- auditoría responsive en `1920×1080`, `1440×900`, `1366×768`, `1080×800`, `820×800`, `620×800`, `390×844` y `360×800` sin desbordamiento horizontal;
- tema claro actual: texto secundario con contraste `6.78:1` sobre tarjeta blanca y borde fuerte con `3.12:1` sobre superficie clara;
- ninguna excepción ni error de consola de la aplicación en las dos integraciones actuales.

La validación con Directo utilizó muestras sintéticas anónimas y no demuestra conexión con hardware real, MQTT/TLS real, contacto de electrodos ni comportamiento fisiológico. Tampoco sustituye el recorrido manual con teclado, lector de pantalla y usuarios representativos.

## Seguridad y artefactos no versionados

No deben incorporarse al repositorio credenciales, dependencias generadas, builds ni datos reales. En particular, mantener fuera de Git:

- `.env`, `backend/.env` y `frontend/.env`;
- `node_modules/` y `frontend/dist/`;
- `firmware/ecg-device/include/secrets.h` y `firmware/ecg-device/.pio/`;
- cualquier contenido de `ml/data/real/*`.

Las capturas, CSV y screenshots usados como evidencia deben ser sintéticos o estar anonimizados y revisados antes de versionarlos.

## Trazabilidad y evidencias previas

Este rediseño conserva la funcionalidad y la evidencia histórica de los issues `#62`, `#63` y `#64`:

- [Arquitectura del visor en directo — issue #62](../docs/architecture/visualizacion_web_ecg.md)
- [Prueba del visor en tiempo real](../docs/tests/prueba_visualizacion_web_ecg_tiempo_real.md) y [captura de evidencia previa](../docs/tests/assets/visualizador_web_ecg_issue_62_directo.png)
- [Prueba del replay CSV — issue #63](../docs/tests/prueba_replay_csv_visor_ecg.md) y [fixture sintético](../docs/tests/fixtures/ecg_replay_sample.csv)
- [Arquitectura de la estimación R-R/pulso — issue #64](../docs/architecture/estimacion_rr_pulso_experimental.md)
- [Prueba de la estimación experimental](../docs/tests/prueba_estimacion_rr_pulso_experimental.md)

El protocolo nuevo amplía la regresión visual e interactiva; no sustituye estas evidencias de Directo, Replay ni estimación experimental.
