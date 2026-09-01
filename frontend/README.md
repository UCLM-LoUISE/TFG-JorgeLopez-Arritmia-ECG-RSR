# ECG Research Monitor — frontend

Frontend React/Vite de la plataforma experimental de adquisición, visualización y reproducción de señal ECG del TFG.

La aplicación reutiliza el mismo visor `canvas` para dos fuentes:

```text
Directo:    dispositivo → MQTT/TLS → Mosquitto → backend → WebSocket → frontend
Replay CSV: archivo CSV → parser local → buffer de replay → frontend
```

La señal directa procede de un prototipo con **tres electrodos físicos y un único canal analógico adquirido mediante `A0`**. La derivación concreta no está clínicamente confirmada y se mantiene como:

```text
lead = unknown
```

La interfaz mantiene visible el carácter experimental mediante los chips `Uso experimental · no diagnóstico` y `ADC crudo · 0–1023 · sin calibrar`.

El frontend no confirma una derivación clínica, no determina el estado fisiológico de una persona, no valida clínicamente la señal y no sustituye a un dispositivo médico.

## Funciones implementadas

- modo `Directo` mediante WebSocket;
- reconexión automática;
- estado MQTT comunicado por el backend;
- compatibilidad con mensajes `ecg_sample` y `ecg_batch`;
- modo `Replay CSV`;
- carga CSV mediante selector o arrastrar y soltar;
- biblioteca de capturas locales servida por el backend;
- reproducción, pausa, reanudación y reinicio;
- saltos de ±5 s;
- velocidades `0.5×`, `1×` y `2×`;
- visor ECG en `canvas`;
- ventanas de 5, 8, 10 y 20 segundos;
- escala automática o rango ADC completo `0–1023`;
- cuadrícula visual opcional;
- marcadores experimentales `R?`;
- congelación del trazado exclusivamente en modo Directo;
- panel lateral con pulso experimental, R-R, ADC, análisis de picos y contexto;
- previsualización de metadatos de CSV;
- gestión local de capturas por sujeto pseudónimo y sesión;
- pantalla completa;
- temas oscuro y claro;
- diseño responsive;
- recuperación ante errores inesperados de React.

## Arquitectura del frontend

```text
src/
├── App.jsx                         # Orquestación de fuente, visor y presentación
├── components/
│   ├── AppDialog.jsx               # Diálogo modal reutilizable
│   ├── AppErrorBoundary.jsx        # Recuperación ante errores de React
│   ├── AppHeader.jsx               # Cabecera y estado global
│   ├── CaptureControls.jsx         # Gestión de capturas
│   ├── DataSourceControls.jsx      # Carga y transporte de replay
│   ├── EcgMonitor.jsx              # Renderizado del trazado
│   ├── EcgToolbar.jsx              # Controles del visor
│   ├── Icons.jsx                   # Iconos SVG locales
│   ├── LiveSourceBar.jsx           # Contexto de la fuente directa
│   ├── StatusPanel.jsx             # Métricas y contexto experimental
│   └── TechnicalPanel.jsx          # Conectividad y buffer
├── hooks/
│   ├── useEcgCapture.js
│   ├── useEcgReplay.js
│   └── useEcgWebSocket.js
├── lib/
│   ├── ecgCsv.js
│   ├── ecgPulse.js
│   ├── ecgStatus.js
│   ├── ecgUiPolicy.js
│   └── ecgStream.js
└── styles/
    ├── tokens.css
    └── app.css
```

`App.jsx` mantiene una única fuente activa y entrega al mismo `EcgMonitor` el buffer de directo o replay.

El buffer está limitado a:

```text
12000 muestras
```

Cuando se supera este límite se descartan las muestras más antiguas y el contador técnico registra el descarte.

## Arquitectura visual

La interfaz se organiza en tres niveles:

1. cabecera compacta con identidad, selector `Directo / Replay CSV`, estado y acciones globales;
2. área principal dominada por el visor ECG y sus controles;
3. panel lateral progresivo con métricas, contexto y detalles técnicos.

La interfaz evita repetir el mismo estado en varios lugares.

Los colores no son la única forma de comunicar información:

- verde: Directo con señal;
- azul: Replay;
- neutro: espera o ausencia de evidencia;
- ámbar: atención;
- rojo: error.

## Modo Directo

El WebSocket utiliza por defecto:

```text
ws://localhost:4000/ws/ecg
```

`useEcgWebSocket` acepta:

```text
ecg_sample
ecg_batch
```

y normaliza las muestras válidas.

La compatibilidad con `ecg_batch` permite que el frontend esté preparado para la evolución prevista en la Issue #84.

Sin embargo:

```text
compatibilidad con ecg_batch
≠
firmware actual enviando lotes
```

Antes de resolver la Issue #84, el dispositivo publica una única muestra por mensaje MQTT y descarta las muestras intermedias adquiridas entre publicaciones.

La interfaz distingue:

- conectando con backend;
- reconectando;
- backend no disponible;
- WebSocket disponible pero MQTT no disponible;
- WebSocket y MQTT disponibles esperando primera muestra;
- recibiendo muestras;
- comunicaciones disponibles sin muestras recientes.

Estos estados no equivalen a afirmar que el dispositivo físico está correctamente conectado al cuerpo.

Actualmente el backend no aporta:

- heartbeat específico del dispositivo;
- calidad de contacto;
- batería;
- validación de electrodos;
- estado fisiológico.

Tampoco se calcula latencia extremo a extremo sincronizada, porque `time_ms` representa tiempo relativo del dispositivo y no una marca temporal absoluta común.

La ruta técnica mostrada en la interfaz es:

```text
Dispositivo → MQTT/TLS → Backend · WS → Visor
```

## Frecuencias en modo Directo

El frontend puede recibir campos como:

```text
acquisition_sampling_rate_hz
publish_interval_ms
```

pero deben interpretarse correctamente.

La configuración actual del firmware es:

```text
SAMPLE_INTERVAL_MS = 5 ms
→ 200 Hz objetivo de adquisición

PUBLISH_INTERVAL_MS = 100 ms
→ ~10 publicaciones MQTT/s
```

`acquisition_sampling_rate_hz = 200` representa la **frecuencia objetivo configurada en firmware**.

No representa automáticamente:

- frecuencia efectiva medida;
- frecuencia de publicación;
- frecuencia de muestras que llegan al frontend.

Por tanto:

```text
frecuencia objetivo
≠
frecuencia efectiva
≠
frecuencia recibida por WebSocket
```

Antes de la Issue #84, el firmware conserva para publicación únicamente la muestra más reciente disponible.

Por ello, el frontend recibe muchos menos puntos que los adquiridos internamente.

Cuando la Issue #84 implemente y valide el envío agrupado, este README deberá actualizarse con el contrato definitivo.

## Congelación del trazado

En modo Directo, `Congelar trazado` solo se habilita cuando existen al menos dos muestras.

Al congelar:

- el canvas queda fijado;
- los marcadores quedan fijados;
- el análisis lateral asociado queda fijado;
- la adquisición continúa;
- el buffer real continúa actualizándose;
- `LiveSourceBar` continúa reflejando actividad.

`Reanudar trazado` recupera el estado actual.

Esta función no está disponible en Replay.

## Modo Replay CSV

El replay manual funciona completamente en el navegador.

No necesita:

- dispositivo;
- MQTT;
- WebSocket;
- backend.

La biblioteca local de sesiones sí necesita el backend para listar y servir archivos.

### Carga

Se admite:

- arrastrar y soltar `.csv`;
- `Seleccionar CSV`;
- cargar una captura almacenada mediante backend.

Después del parseo pueden mostrarse:

- nombre;
- tamaño;
- filas totales;
- filas válidas;
- filas ignoradas;
- duración;
- progreso;
- frecuencia temporal detectada;
- campos reconocidos;
- advertencias.

La columna mínima obligatoria es:

```text
value
```

Campos reconocidos:

```text
device_id
session_id
subject_id
protocol
source
lead
sample_index
time_ms
time_s
acquisition_sampling_rate_hz
publish_interval_ms
value
topic
```

Reglas principales:

- delimitador coma o punto y coma;
- soporte de campos entre comillas;
- filas con `value` no numérico se ignoran;
- se prioriza `time_ms`;
- si falta, se utiliza `time_s`;
- si no existe tiempo válido, se genera una línea temporal de respaldo;
- `sample_index` se genera si falta;
- valores por defecto:
  - `source = A0`;
  - `lead = unknown`;
  - `protocol = replay_csv`;
- valores fuera de `0–1023` se conservan y generan advertencia.

El parser no implementa carga JSON ni TXT.

## Transporte de Replay

El motor utiliza `requestAnimationFrame`.

Incluye:

- `Reproducir`;
- `Pausar`;
- `Reanudar`;
- `Reiniciar`;
- saltos ±5 s;
- barra de progreso;
- velocidades `0.5×`, `1×`, `2×`;
- estados:
  - `idle`;
  - `loading`;
  - `ready`;
  - `playing`;
  - `paused`;
  - `finished`;
  - `error`.

Replay no dispone de `Congelar trazado`.

La pausa del propio replay es la autoridad temporal.

Fixture recomendado:

```text
docs/tests/fixtures/ecg_replay_sample.csv
```

## Visor ECG

Controles disponibles:

| Control | Comportamiento |
|---|---|
| `5 / 8 / 10 / 20 s` | Ventana temporal visible |
| `Automática` | Escala vertical adaptativa |
| `ADC completa 0–1023` | Rango completo esperado de `analogRead(A0)` |
| `Cuadrícula` | Referencia visual no calibrada |
| `Marcadores R?` | Candidatos experimentales |
| `Congelar / Reanudar` | Solo Directo |
| `Vaciar señal` | Vacía el buffer visible |

`EcgMonitor` adapta el canvas a:

- tamaño del contenedor;
- `devicePixelRatio`;
- cambios de ventana;
- redimensionamiento.

La cuadrícula no representa una calibración clínica como:

```text
25 mm/s
10 mm/mV
```

## Estimación experimental R-R y pulso

La estimación se ejecuta en frontend sobre:

```text
value
time_ms
```

La lógica:

- busca máximos locales;
- utiliza umbral adaptativo;
- exige al menos 300 ms entre candidatos;
- acepta intervalos entre 300 y 2200 ms;
- calcula pulso aproximado mediante hasta tres intervalos aceptados.

Estos resultados son experimentales.

No equivalen a:

- detección QRS clínicamente validada;
- medición médica;
- clasificación de ritmo;
- diagnóstico.

El rango ADC reciente es únicamente una descripción numérica del buffer.

No mide:

- calidad clínica;
- contacto de electrodos;
- estabilidad fisiológica;
- calidad diagnóstica.

## Limitaciones esenciales

- señal ADC cruda;
- rango esperado `0–1023`;
- sin calibración en mV;
- tres electrodos físicos pero un único canal analógico;
- `lead = unknown`;
- sin filtrado digital robusto;
- sin detección QRS validada;
- sin clasificador de ritmos integrado;
- frecuencia objetivo de 200 Hz distinta de frecuencia efectiva;
- pérdida de muestras antes de la Issue #84;
- ruido, saturación, movimiento y deriva pueden afectar al análisis;
- sin validación clínica;
- sin finalidad diagnóstica.

## Relación con Machine Learning

El frontend debe mantener separadas las tres fuentes experimentales del TFG.

### Kaggle derivado de MIT-BIH

Se utiliza para clasificación de latidos presegmentados:

```text
N / S / V / F / Q
```

Los modelos entrenados con esta fuente no reciben directamente señal continua del dispositivo sin un procesamiento compatible.

### MIT-BIH original

Se utilizará para la línea de clasificación de ritmos sobre ECG continuo.

Esta línea contará con protocolo y particionado propios.

### Capturas propias

Se utilizan para:

- integración;
- inferencia experimental;
- latencia;
- estabilidad;
- visualización;
- validación técnica extremo a extremo.

No disponen actualmente de ground truth clínico.

Por tanto, el frontend no debe mostrar accuracy, F1 u otras métricas clínicas supervisadas sobre estas capturas como si existiera una referencia diagnóstica válida.

## Capturas locales

El diálogo `Capturas experimentales` utiliza:

```text
VITE_ECG_API_URL
```

Permite:

- iniciar captura;
- indicar `subject_id` pseudónimo;
- indicar opcionalmente `session_id`;
- detener captura;
- listar biblioteca;
- cargar una sesión;
- eliminar una sesión;
- eliminar sesiones de un sujeto.

Mientras existe una captura activa no puede cambiarse a Replay.

El backend almacena:

```text
ml/data/real/raw/<subject_id>/<session_id>/captura_mqtt_original.txt
ml/data/real/processed/<subject_id>/<session_id>/samples.csv
ml/data/real/metadata/<subject_id>/<session_id>.json
```

No deben utilizarse:

- nombres;
- DNI;
- historia clínica;
- datos personales identificativos.

Las capturas reales permanecen fuera del control de versiones.

## Pantalla completa y temas

La Fullscreen API se utiliza cuando está disponible.

El modo presentación:

- prioriza el canvas;
- conserva controles;
- conserva selector Directo/Replay;
- conserva métricas;
- conserva contexto;
- conserva limitaciones técnicas;
- reorganiza en lugar de ocultar funcionalidad.

La aplicación dispone de temas claro y oscuro con la misma semántica visual.

## Accesibilidad

La implementación incluye:

- estructura semántica;
- botones accesibles;
- `aria-pressed`;
- `aria-live`;
- etiquetas asociadas;
- diálogos con cierre mediante `Escape`;
- foco `:focus-visible`;
- estados con texto e iconos;
- objetivos táctiles principales de al menos 44 px;
- resumen textual del canvas;
- soporte para `prefers-reduced-motion`.

El canvas no ofrece actualmente una tabla accesible con todas las muestras.

Antes de una validación completa deben realizarse pruebas manuales con teclado y lector de pantalla.

## Responsive

Breakpoints principales:

```text
1600
1280
1080
820
620
390 px
```

Comportamiento:

- escritorio: visor dominante y lateral;
- ≤1080 px: visor y métricas apilados;
- tablet: controles reorganizados;
- móvil: una columna;
- ≤390 px: acciones de cabecera en fila propia.

Protocolo de revisión:

```text
docs/tests/prueba_redisenio_frontend_ecg.md
```

## Configuración

Crear `.env` únicamente si es necesario modificar las URLs:

```env
VITE_ECG_WS_URL=ws://localhost:4000/ws/ecg
VITE_ECG_API_URL=http://localhost:4000
```

`VITE_ECG_WS_URL` controla el modo Directo.

`VITE_ECG_API_URL` permite gestionar la biblioteca de capturas.

El replay manual funciona aunque el backend no esté disponible.

## Instalación y ejecución

Desde `frontend/`:

```bash
npm ci
npm run dev
```

Vite utiliza normalmente:

```text
http://localhost:5173/
```

Para el flujo Directo completo deben estar activos:

- Mosquitto;
- backend;
- una fuente MQTT válida.

Para validar únicamente el frontend puede utilizarse Replay con un fixture sintético.

## Validación

Comandos:

```bash
npm test
npm run lint
npm run build
npm run preview
```

La evidencia registrada durante el rediseño incluye:

- `npm ci`: correcto;
- `npm test`: 11 pruebas correctas;
- `npm run lint`: correcto;
- `npm run build`: correcto;
- 36 módulos transformados;
- fixture sintético: 36 filas válidas, 0 ignoradas, 3.5 s, 10 Hz detectados, 13 campos, 0 advertencias;
- regresión Chrome headless: 44/44 comprobaciones;
- integración Directo con WebSocket simulado: 7/7 comprobaciones;
- auditoría responsive sin desbordamiento horizontal en las resoluciones documentadas;
- contraste reforzado en tema claro;
- sin excepciones ni errores de consola en las integraciones documentadas.

La validación de Directo utilizó muestras sintéticas anónimas.

Por tanto, no demuestra:

- conexión con hardware real;
- MQTT/TLS real en esa prueba concreta;
- contacto de electrodos;
- calidad fisiológica;
- validación clínica.

## Seguridad y artefactos no versionados

Mantener fuera de Git:

```text
.env
backend/.env
frontend/.env
node_modules/
frontend/dist/
firmware/ecg-device/include/secrets.h
firmware/ecg-device/.pio/
ml/data/real/*
```

Las capturas, CSV y screenshots utilizados como evidencia deben ser sintéticos o estar correctamente anonimizados y revisados.

## Trazabilidad

El frontend conserva la evidencia de:

- Issue #62: visor ECG web en directo;
- Issue #63: replay CSV;
- Issue #64: estimación experimental R-R/pulso;
- rediseño y regresión visual posterior.

Documentación relacionada:

- [`docs/architecture/visualizacion_web_ecg.md`](../docs/architecture/visualizacion_web_ecg.md)
- [`docs/tests/prueba_visualizacion_web_ecg_tiempo_real.md`](../docs/tests/prueba_visualizacion_web_ecg_tiempo_real.md)
- [`docs/tests/prueba_replay_csv_visor_ecg.md`](../docs/tests/prueba_replay_csv_visor_ecg.md)
- [`docs/architecture/estimacion_rr_pulso_experimental.md`](../docs/architecture/estimacion_rr_pulso_experimental.md)
- [`docs/tests/prueba_estimacion_rr_pulso_experimental.md`](../docs/tests/prueba_estimacion_rr_pulso_experimental.md)
- [`docs/tests/prueba_redisenio_frontend_ecg.md`](../docs/tests/prueba_redisenio_frontend_ecg.md)

La Issue #84 modificará el comportamiento del flujo directo cuando se implemente y valide la conservación y transmisión agrupada de muestras.

En ese momento deberán actualizarse este README y las pruebas afectadas para comprobar que `ecg_batch` conserva:

- orden;
- índices;
- tiempos;
- continuidad;
- compatibilidad con el visor.

## Conclusión

El frontend permite visualizar señal ECG experimental tanto en directo como mediante replay de capturas.

Actualmente está preparado para recibir mensajes individuales y lotes normalizados, pero el firmware todavía publica muestras individuales y pierde muestras intermedias antes de la Issue #84.

La plataforma mantiene explícitamente la diferencia entre señal experimental y validación clínica.

La futura integración de modelos de Machine Learning deberá respetar la separación entre clasificación de latidos, clasificación de ritmos y uso técnico de las capturas propias.