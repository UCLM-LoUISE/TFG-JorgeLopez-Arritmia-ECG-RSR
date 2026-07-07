# Frontend ECG Monitor

Frontend React/Vite para visualizar señal ECG experimental recibida desde el backend mediante WebSocket o reproducida desde capturas CSV.

La primera versión corresponde al visor web del issue `#62`. El issue `#63` añade el modo `Replay CSV`, la carga de capturas guardadas y el guardado local desde el dashboard.

## Alcance actual

- Visualización en directo desde el backend WebSocket.
- Replay de capturas CSV locales desde el navegador.
- Replay directo desde capturas guardadas en `ml/data/real/` mediante el backend.
- Buffer en memoria con limite de muestras.
- Ventana temporal deslizante de 8 segundos.
- Renderizado en `canvas` con cuadricula tipo ECG.
- Panel de telemetría con estado WebSocket/MQTT, dispositivo, sesión, fuente, derivación y frecuencia de adquisición.
- Panel de replay con archivo cargado, muestras validas, muestras reproducidas y velocidad.
- Guardado local de capturas reales desde el dashboard mediante el backend.
- Listado y borrado local de sesiones o sujetos anonimizados.
- Aviso visible de prototipo experimental sin finalidad diagnóstica.

La interfaz muestra el valor digital devuelto por `analogRead(A0)` en escala 0-1023. No se presenta como mV ni como medición clínica calibrada.

## Configuración

Crear un archivo `.env` a partir de `.env.example` si se necesita cambiar la URL del WebSocket:

```bash
VITE_ECG_WS_URL=ws://localhost:4000/ws/ecg
VITE_ECG_API_URL=http://localhost:4000
```

## Ejecución local

```bash
npm install
npm run dev
```

Por defecto, Vite expone la web en:

```text
http://localhost:5173/
```

Para validar el flujo completo en directo debe estar levantado el backend y el dispositivo debe publicar muestras MQTT hacia el broker configurado.

## Modos de uso

### Directo

Usar `Directo` cuando el dispositivo ECG, Mosquitto y el backend están activos.

Flujo:

```text
ecg-device -> MQTT/TLS -> Backend WebSocket -> Frontend
```

En este modo la interfaz muestra `DIRECTO` cuando WebSocket y MQTT están conectados.

### Guardado local de capturas

El panel `Guardado local` aparece en modo `Directo` y permite iniciar y finalizar una captura real sin usar el comando de terminal.

Uso recomendado:

1. Mantener el modo `Directo`.
2. Introducir un `Sujeto anonimizado`, por ejemplo `subject_001`.
3. Dejar `Sesión opcional` vacío para que el backend cree la siguiente sesión disponible.
4. Pulsar `Iniciar guardado`.
5. Esperar mientras llegan muestras MQTT.
6. Pulsar `Finalizar`.

El backend guarda la captura en:

```text
ml/data/real/raw/<subject_id>/<session_id>/captura_mqtt_original.txt
ml/data/real/processed/<subject_id>/<session_id>/samples.csv
ml/data/real/metadata/<subject_id>/<session_id>.json
```

Desde el mismo panel se puede seleccionar una captura guardada y eliminar una sesión concreta o todas las sesiones de un sujeto anonimizado. El borrado requiere confirmación en el navegador y el backend exige `confirm: "ELIMINAR"`.

No introducir datos personales reales en el formulario. Usar siempre codigos anonimos como `subject_001`, `subject_002` o equivalentes.

### Replay CSV

Usar `Replay CSV` para reproducir una captura guardada sin depender del dispositivo ECG.

Hay dos formas de cargar datos:

- `Cargar CSV`: selecciona manualmente un archivo CSV local desde el navegador. Este flujo no requiere backend activo.
- `Biblioteca local`: carga una sesión ya guardada en `ml/data/real/`. Este flujo requiere el backend para listar y servir el CSV.

Procedimiento:

1. Abrir la web.
2. Seleccionar `Replay CSV`.
3. Cargar un archivo `samples.csv` o seleccionar una captura de la biblioteca local y pulsar `Cargar en replay`.
4. Pulsar `Reproducir`.
5. Probar `Pausa`, `Reproducir` y `Reiniciar`.
6. Cambiar la velocidad entre `0.5x`, `1x` y `2x` si se quiere acelerar o ralentizar la reproduccion.

El formato principal es CSV con cabecera. La columna mínima obligatoria es:

```text
value
```

Columnas reconocidas:

```text
device_id, session_id, subject_id, protocol, source, lead, sample_index,
time_ms, time_s, acquisition_sampling_rate_hz, publish_interval_ms, value, topic
```

El visor usa `time_ms` si existe. Si no existe, usa `time_s` convertido a milisegundos. Si tampoco existe, genera tiempos con un intervalo razonable para poder reproducir la captura.

Existe un CSV sintético versionable para pruebas en:

```text
docs/tests/fixtures/ecg_replay_sample.csv
```

## Evidencia recomendada para el issue #62

Para cerrar la tarea, guardar una captura de pantalla con:

- estado `DIRECTO` visible;
- trazado ECG moviéndose en la ventana de 8 segundos;
- panel lateral con `device_id`, `session_id`, `source`, `lead` y frecuencia de adquisición;
- aviso de uso experimental visible.

La captura debe documentarse como evidencia técnica del visor funcionando, sin interpretación diagnóstica.

## Comprobaciones

```bash
npm run lint
npm run build
```
