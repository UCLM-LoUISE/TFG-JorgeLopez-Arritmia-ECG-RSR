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

## Dirección confirmada tras la tutoría del 06/10/2026

El estado implementado es Directo del dispositivo y Replay CSV de capturas, con señal RAW y pulso experimental. El objetivo futuro es Directo de adquisición real y Replay con **dos fuentes principales**: capturas propias y registros ECG reales anotados de MIT-BIH. El visor deberá declarar canal, unidades y procedencia de cada fuente; la indicación ADC actual corresponde al dispositivo.

La evolución incluye filtro visual OFF/ON (RAW/FILTERED, conservando RAW), FC estimada y cinco zonas visuales de aproximadamente 50–60, 60–70, 70–80, 80–90 y 90–100 % de una FC máxima de referencia todavía por justificar. HF significa High Frequency, FC > 200 lpm, y LF Low Frequency, FC < 25 lpm; son consignas distintas de las zonas, no bandas espectrales. El estimador actual no cubre esos extremos y requiere estudio. FN permanece pendiente de aclaración.

La predicción de ritmo y localización temporal de episodios, junto con inferencia experimental sobre capturas propias compatibles, permanecen pendientes. El botón visual no cambiará la receta científica del modelo. El ECG sintético es un recurso requerido de desarrollo y pruebas, con entrenamiento/augmentación por justificar; su reproducción en Replay es opcional. Véanse las [decisiones post-tutoría](../docs/architecture/decisiones_post_tutoria_2026-10-06.md) y el [plan revisado de Sprint 08](../docs/sprint/planSprint08_post_tutoria.md).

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

Cuando se supera este límite se retiran las muestras más antiguas del visor. El contador `Retiradas del visor` describe este límite de memoria, separado de `Overflow acumulado dispositivo`, que procede de `dropped_samples` del firmware. Retirar puntos del visor no elimina las capturas del backend.

## Arquitectura visual

En las vistas Monitor, Panorámica y Revisión, **FC estimada → Ajustar rango** permite elegir los límites de color y del aviso sonoro opcional. El intervalo inicial es de 60–100 lpm e incluye ambos extremos. **Restablecer valores por defecto** recupera ese intervalo en el formulario. **Guardar** aplica el cambio a la sesión de Directo o a la captura de Replay y **Cancelar** descarta la edición.

**Activar sonido** prepara el audio en el navegador mediante un gesto del usuario. El control utiliza la última estimación válida de FC y los tres intervalos que el detector aceptó para calcularla. Exige al menos tres estimaciones con eventos finales distintos al mismo lado del rango y al menos cinco segundos entre la primera y la última. Si el máximo de un pico provisional cambia a medida que se reciben muestras, sus revisiones cuentan como un único evento. Para aceptar otro deben haber pasado al menos los 300 ms de separación del detector y haber cambiado el evento que inicia el último intervalo. Estos criterios son decisiones de diseño del prototipo. La elección de límites clínicos requiere conocer la población y el contexto asistencial. [The Joint Commission, seguridad de los sistemas de alarma](https://www.jointcommission.org/-/media/tjc/documents/standards/national-patient-safety-goals/2025/hap-npsg-chapter-2025.pdf)

Al confirmarse el episodio, Web Audio sintetiza dos notas en medio segundo y la tarjeta identifica el límite cruzado. Si la desviación persiste, el primer evento nuevo que la respalde transcurridos al menos 15 segundos reales desde la última emisión da lugar a un recordatorio. Cada emisión inicia de nuevo ese plazo, también al reproducir a 0,5× o 2×. Las lecturas dentro del rango suspenden los recordatorios. Tres estimaciones nuevas consecutivas dentro de los límites confirman la recuperación.

Perder la disponibilidad, cambiar los límites, pausar Replay o saltar en la grabación interrumpe el seguimiento anterior. El aviso también permanece en silencio cuando falta una estimación válida. Para interpretar esos tramos, consulta la última estimación y el estado de la señal en la tarjeta **FC estimada**. Una pestaña que vuelve a recibir muestras después de más de 2,2 segundos reales sin observar su avance requiere una confirmación nueva. El sonido se activa para cada sesión o captura y se conserva al cambiar de vista y tema. La lectura de FC procede del estimador experimental de la aplicación.

Para demostrar el aviso con las cuatro capturas originales disponibles en el entorno local, ejecuta `node frontend/scripts/prepareRealFcCaptures.mjs` desde la raíz. El script lee los cuatro `captura_mqtt_original.txt` de `ml/data/real/raw/subject_001/session_019` a `session_022`, crea los CSV en `private/avisos-fc-reales` y comprueba muestra por muestra los índices, los tiempos y los valores ADC importados en Replay. Si están disponibles los CSV archivados, los recibos o los metadatos, también los contrasta con el RAW. El manifiesto registra las huellas de los archivos. Para el ensayo manual carga **private/avisos-fc-reales/session_020.csv** en **Replay → Capturas / CSV**. Comienza cada pasada desde 0 s a 1×, elige el intervalo y pulsa **Activar sonido** antes de reproducir. Con 45–125 lpm puedes mostrar el silencio dentro del rango. Los límites de ensayo 30–50 lpm y 120–145 lpm permiten demostrar respectivamente el aviso superior y el inferior sobre los mismos datos. Las capturas carecen de una FC de referencia independiente. Para ejecutar las comprobaciones de interfaz en Chromium utiliza `E7_BROWSER_PHASE=fc-sound node frontend/scripts/checkE7OperationalViewsBrowser.mjs`. La prueba registra la programación de las notas en Web Audio. La audibilidad física depende también de la salida de audio utilizada.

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

y normaliza las muestras válidas. Cada lote se expande en orden, conservando `sample_index`, `time_ms`, `value` y los metadatos heredados. Un tiempo ausente permanece ausente; no se interpreta `null` como cero.

La implementación de #84 incorpora FIFO y publicación `ecg_batch` en firmware. El visor conserva la compatibilidad con mensajes individuales y capturas históricas; la frecuencia efectiva y el overflow deben comprobarse con hardware.

La interfaz distingue:

- conectando con backend;
- reconectando;
- backend no disponible;
- WebSocket disponible pero MQTT no disponible;
- WebSocket y MQTT disponibles esperando primera muestra;
- recibiendo muestras;
- recuperando el directo mientras llegan muestras atrasadas;
- comunicaciones disponibles sin muestras recientes.

En las tres vistas, la cabecera muestra **RECUPERANDO** si la antigüedad de la primera muestra del lote supera 500 ms y dos periodos de publicación. Cuando falta esa antigüedad, el visor la estima con la profundidad actual de la FIFO y la frecuencia nominal, si están disponibles. El visor también compara el tiempo entre entregas con el tiempo de adquisición entre los finales de dos lotes consecutivos de la misma sesión. Conserva la demora de un envío bloqueado mientras llegan los lotes que ya estaban en tránsito. Un cambio de serie o un salto de índice restablece esa referencia. Si la FIFO y la cadencia de entrega se mantienen normales durante dos veces el umbral, el visor vuelve a tomar la referencia para absorber cambios de reloj. Si cesa la recepción, **Sin muestras recientes** tiene prioridad.

Durante la recuperación, la cifra principal de FC queda en blanco y se suspenden los avisos sonoros. Una estimación válida del lote atrasado aparece en la cifra secundaria con su tiempo de señal. Cuando el visor vuelve a **DIRECTO**, la FC puede mostrarse de nuevo y el aviso vuelve a exigir evidencia posterior a la recuperación.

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

El panel muestra la frecuencia recibida reciente como `(N − 1) · 1000 / (último time_ms − primer time_ms)` sobre hasta 800 muestras de la cronología actual. Es una medida de las muestras recibidas respecto al tiempo del dispositivo; no mide por sí sola todas las conversiones A0 ni la velocidad de llegada WebSocket. Los tiempos generados o ajustados de Replay no se usan como evidencia de frecuencia medida.

También muestra discontinuidades y mayor `dt` de esa ventana, además de los contadores acumulados del dispositivo cuando existen: `dropped_samples`, `max_sample_gap_ms` y `max_publish_duration_ms`. Un reinicio de tiempo o cambio de dispositivo/sesión inicia una cronología visual nueva sin borrar RAW del buffer.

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

`source_time_ms` conserva el tiempo original válido del CSV y `time_source` distingue `recorded`, `generated` y `adjusted`. La cronología segura de Replay no rellena muestras: sigue habiendo una muestra por fila válida. Un tiempo reajustado corta la continuidad del trazado y del análisis; un tiempo generado permite reproducción, pero no justifica estimar pulso.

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

El eje X utiliza `time_ms` cuando existe. El intervalo esperado es el menor entre `1000 / acquisition_sampling_rate_hz` y la mediana de los `dt` positivos recientes; si falta la frecuencia nominal, se utiliza la mediana. Un `dt` mayor que tres intervalos esperados inicia otro segmento con `moveTo()`. El margen de tres intervalos tolera jitter pequeño sin convertir los 100 ms históricos entre puntos en una señal continua nominal de 200 Hz. También se corta ante índices no consecutivos, tiempos ausentes/no crecientes, reajustes y cambios de dispositivo/sesión. Los puntos aislados permanecen visibles y no se interpola a través del hueco.

En Directo, un reloj de presentación sobre el mismo buffer RAW desacopla la llegada de lotes y el refresco `requestAnimationFrame`. Su retraso local objetivo es **150 ms**: un periodo nominal de publicación de 100 ms y 50 ms de margen. Se muestran únicamente muestras ya recibidas cuyo tiempo ha alcanzado el cursor; no se generan valores, no se añade otra cola y el almacenamiento sigue limitado a 12000 muestras. El cursor se detiene al alcanzar la última muestra y se reancla ante backlog/reinicio. Este retraso no es una medida de latencia extremo a extremo ni garantiza fluidez si TLS bloquea durante más tiempo; `session_016` es la validación física final de la cadena y su representación. No se han medido FPS ni latencia extremo a extremo.

Congelar conserva también el cursor visual. Replay utiliza exclusivamente su propio reloj y sus controles. La estimación de pulso se recalcula al cambiar las muestras o la ventana de análisis, no en cada frame del reloj visual.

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

El trazado y el detector utilizan el mismo `value` RAW recibido. No se aplica paso alto, notch, paso bajo ni Wavelet en producción. Escalar el canvas no filtra ni modifica ADC. Los filtros requieren primero capturas suficientemente continuas y una evaluación reproducible; los huecos no se corrigen filtrando.

La auditoría de las diez capturas locales encontró tramos con `0 < dt ≤ 10 ms` de como máximo 144 ms. No permiten aplicar una FFT/PSD uniforme a 200 Hz ni identificar de forma fiable interferencia de 50 Hz o comparar filtros ECG sobre señal propia continua. Algunas capturas proceden de versiones de firmware no presentes en el checkout inicial; no son validación del nuevo firmware.

Se realizó una comparación **offline exploratoria**, sin incorporar código de filtrado a producción: [MIT-BIH 100, MLII](https://physionet.org/content/mitdb/1.0.0/), segundos 60–180, `resample_poly(5,9)` de 360 a 200 Hz con antialias y ADC sintético `round(512 + señal centrada)`. Se añadieron deriva de 0,2 Hz/amplitud 24 cuentas, 50 Hz/amplitud 12 y ruido gaussiano σ=6; semillas 84–88, sin clipping. Se evaluaron 110 s centrales y 137 latidos anotados. La fase cero de este ensayo no representa un filtro causal en directo.

Todos los candidatos compartieron Butterworth paso alto de orden 2 a 0,5 Hz y notch 50 Hz, Q=30 (justificado por el ruido añadido conocido). La cadena clásica añadió Butterworth paso bajo de orden 4 a 40 Hz. SWT Coif5 usó dos o tres niveles, aproximación conservada y soft-threshold universal `MAD(D1)/0.67448975 × sqrt(2 ln N)`, sin ajustar contra la referencia. Se verificó reconstrucción sin umbral con error máximo `2.665e-15`.

| Candidato offline | RMSE, cuentas | PRD centrado | Correlación | SNR centrada | Sesgo mediano de amplitud R |
|---|---:|---:|---:|---:|---:|
| Entrada con ruido | 19,904 | 56,929 % | 0,869124 | 4,893 dB | +1,78 % |
| Clásico | 8,885 | 25,414 % | 0,967171 | 11,899 dB | −5,52 % |
| Común + SWT, 2 niveles | 8,876 | 25,387 % | 0,967670 | 11,908 dB | −8,89 % |
| Común + SWT, 3 niveles | 9,583 | 27,410 % | 0,965916 | 11,242 dB | −14,71 % |

Son medias de cinco semillas, retirando únicamente DC constante para RMSE/PRD/SNR. El desplazamiento de máximos próximos a las anotaciones tuvo mediana 0 ms y p95 5 ms; no mide precisión de un detector QRS. Incluso sin ruido añadido el filtro clásico tuvo RMSE 8,109 cuentas frente a la referencia, evidenciando alteración de la señal original.

La ganancia de SWT de dos niveles fue sólo 0,009 dB sobre la cadena clásica, con mayor atenuación de amplitud R en el ensayo ruidoso; no justifica su complejidad en #84. Este ensayo utiliza un único registro y un umbral universal: **no reproduce** el umbral estadístico adaptativo del [artículo TECNIA sobre SWT](https://revistas.uni.edu.pe/index.php/tecnia/article/download/2322/3414), que trabaja principalmente con 1000 Hz, 60 Hz y otra resolución. No valida ST/P/T, otros pacientes ni las capturas propias. Queda pendiente la comparación con una captura propia suficientemente continua.

La lógica conserva únicamente el tramo continuo más reciente y aplica guardas experimentales:

- tiempo registrado, intervalo esperado no superior a 20 ms y al menos 2 s continuos;
- ausencia de valores próximos a saturación (`≤2` o `≥1021`);
- amplitud mínima de 35 cuentas ADC, también en el último segundo;
- rango entre percentiles 5 y 95 de al menos 35 cuentas en el tramo analizado; variación absoluta media no superior al 25 % del rango robusto, comprobada tanto en el tramo como en el último segundo, para rechazar ruido/impulsos dominantes recientes;
- en Directo, si el lote informa `oldest_sample_age_ms > 2200`, se suspende la estimación actual hasta recibir datos frescos; es una guarda conservadora basada en la primera lectura del lote al prepararlo, no una medida de latencia total. El campo es opcional para formatos históricos y no limita Replay;
- máximos locales sobre `mínimo + 0.65 · rango`, separados al menos 300 ms y con anchura sobre el umbral entre 20 y 180 ms;
- tres intervalos R-R consecutivos aceptados entre 300 y 2200 ms, cuyo promedio produce el pulso aproximado.

Los valores anteriores son guardas conservadoras del prototipo, no límites diagnósticos ni un SQI validado. Una discontinuidad descarta los R-R anteriores; un intervalo rechazado interrumpe la serie y una señal reciente plana, saturada o insuficiente muestra `Sin estimación`. En Directo también se ocultan pulso/R-R tras más de 2200 ms sin recepción, coherente con el máximo R-R admitido; congelar mantiene el instante de análisis y Replay conserva su propia autoridad temporal. Superar las guardas no demuestra que los candidatos sean QRS reales. El detector puede rechazar señal aprovechable o aceptar artefactos que imiten picos.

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
- sin filtrado digital en el trazado ni el detector;
- sin detección QRS validada;
- sin clasificador de ritmos integrado;
- frecuencia objetivo de 200 Hz distinta de frecuencia efectiva;
- capturas históricas con pérdida de muestras; FIFO/batching no reconstruye lecturas ausentes;
- ruido, saturación, movimiento y deriva pueden afectar al análisis;
- sin validación clínica;
- sin finalidad diagnóstica.

## Relación con Machine Learning

El frontend debe distinguir la línea congelada de latidos, las dos fuentes principales de Replay y el recurso sintético de desarrollo.

### Kaggle derivado de MIT-BIH

Se utiliza para clasificación de latidos presegmentados:

```text
N / S / V / F / Q
```

Los modelos entrenados con esta fuente no reciben directamente señal continua del dispositivo sin un procesamiento compatible.

### MIT-BIH original

Se utilizará para la línea de clasificación de ritmos sobre ECG continuo.

Esta línea dispone del protocolo inicial N/AFIB de #92 y de una asignación por grupos persistida, independiente de Kaggle. La auditoría de hasta una o dos clases adicionales y la materialización de ventanas quedan pendientes, sin regenerar particiones ni utilizar test para decidir.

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

### ECG sintético generado en el proyecto

Se generará de forma reproducible para experimentar, probar escenarios y estudiar entrenamiento/augmentación, con procedencia, parámetros y etiquetas de generación documentados. Método y usos concretos deben justificarse; no se afirma que mejorará el modelo. Replay sintético es opcional. MIT-BIH contiene ECG real de referencia y no se denomina sintético.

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

La validación automática de #84 incluye `npm test` (21 pruebas correctas), `npm run lint` y `npm run build` (37 módulos). El runner existente incorpora diez pruebas de batch/RAW, continuidad y reinicios, métricas, reloj visual, pulso, señal insuficiente, ruido reciente, datos atrasados y Replay, sin nuevos archivos de tests. La simulación temporal de lotes de 100 ms produce 60 posiciones de cursor en 60 frames, frente a 10 cambios del último tiempo recibido; esto comprueba el reloj, no FPS reales de navegador ni rendimiento físico.

La revisión de `session_015` detectó dos fallos de guardas: 1–1,5 s de ruido sintético intenso podían quedar diluidos por el historial y conservar 75 bpm anteriores; recibir un lote con muestras antiguas renovaba la recepción sin garantizar actualidad. Ambas regresiones están cubiertas. Reproduciendo los 589 lotes, la protección de antigüedad retira 25 estimaciones que antes se mostraban y quedan 444 lotes con BPM.

Los 141 bpm de la imagen se reproducen como `60000 / media(474, 465, 335) = 141,287`; no hay error aritmético. Los candidatos dependen de umbral y anchura sobre RAW: un máximo de 528 ADC y 25 ms se acepta, mientras otro próximo de 586 ADC queda fuera por anchura de 185 ms. Sin referencia anotada esto no identifica cuál corresponde a una onda R ni valida los 141 bpm. Las nuevas guardas no ajustan parámetros a esta captura ni convierten el algoritmo en detector QRS validado.

La evidencia histórica registrada durante el rediseño incluye:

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

La Issue #84 conserva orden, índices, tiempos y valores de los lotes y representa explícitamente las discontinuidades. La compilación y las regresiones sintéticas no sustituyen la validación física de conservación, cadencia y fluidez.

## Conclusión

El frontend permite visualizar señal ECG experimental tanto en directo como mediante replay de capturas.

Recibe mensajes individuales y lotes normalizados del firmware actualizado, conservando compatibilidad con las capturas históricas. La FIFO hace observables los descartes por overflow; el frontend muestra los huecos que existan en las muestras recibidas.

La plataforma mantiene explícitamente la diferencia entre señal experimental y validación clínica.

La futura integración de modelos de Machine Learning deberá respetar la separación entre clasificación de latidos, clasificación de ritmos y uso técnico de las capturas propias.
