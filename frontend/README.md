# Frontend ECG Monitor

Frontend React/Vite para visualizar en tiempo real la senal ECG recibida desde el backend mediante WebSocket.

Esta primera version corresponde al visor web del Sprint 04 y al issue `#62`: ventana temporal deslizante, estado de conexion, metadatos basicos de sesion y representacion visual de la lectura de `A0`.

## Alcance actual

- Visualizacion en directo desde el backend WebSocket.
- Buffer en memoria con limite de muestras.
- Ventana temporal deslizante de 8 segundos.
- Renderizado en `canvas` con cuadricula tipo ECG.
- Panel de telemetria con estado WebSocket/MQTT, dispositivo, sesion, fuente, derivacion y frecuencia de adquisicion.
- Aviso visible de prototipo experimental sin finalidad diagnostica.

La interfaz muestra el valor digital devuelto por `analogRead(A0)` en escala 0-1023. No se presenta como mV ni como medicion clinica calibrada.

## Configuracion

Crear un archivo `.env` a partir de `.env.example` si se necesita cambiar la URL del WebSocket:

```bash
VITE_ECG_WS_URL=ws://localhost:4000/ws/ecg
```

## Ejecucion local

```bash
npm install
npm run dev
```

Por defecto, Vite expone la web en:

```text
http://localhost:5173/
```

Para validar el flujo completo en directo debe estar levantado el backend y el dispositivo debe publicar muestras MQTT hacia el broker configurado.

## Evidencia recomendada para el issue #62

Para cerrar la tarea, guardar una captura de pantalla con:

- estado `DIRECTO` visible;
- trazado ECG moviendose en la ventana de 8 segundos;
- panel lateral con `device_id`, `session_id`, `source`, `lead` y frecuencia de adquisicion;
- aviso de uso experimental visible.

La captura debe documentarse como evidencia tecnica del visor funcionando, sin interpretacion diagnostica.

## Comprobaciones

```bash
npm run lint
npm run build
```
