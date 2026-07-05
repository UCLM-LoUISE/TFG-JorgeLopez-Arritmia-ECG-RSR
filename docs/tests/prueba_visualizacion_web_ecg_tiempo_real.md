# Prueba de visualizacion web ECG en tiempo real

## Objetivo

Validar el visor web de senal ECG desarrollado en el issue `#62`, comprobando que la plataforma muestra muestras recibidas desde el backend mediante WebSocket y que la grafica mantiene una ventana temporal deslizante.

La prueba tiene finalidad tecnica y academica. No valida la senal como registro clinico ni permite realizar diagnostico medico.

## Flujo probado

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
Frontend React
```

## Configuracion esperada

- Broker Mosquitto local con TLS en el puerto `8883`.
- Backend conectado a Mosquitto mediante `MQTT_HOST=127.0.0.1`.
- ESP8266 configurado con la IP actual del portatil en `secrets.h`.
- Frontend conectado al backend mediante `ws://localhost:4000/ws/ecg`.
- Topic MQTT: `ecg/devices/ecg_001/samples`.

Si cambia la IP del hotspot movil, debe ejecutarse:

```bash
./scripts/mqtt/actualizar_tls_broker_ip_actual.sh
```

Despues se debe volver a subir el firmware al dispositivo.

## Procedimiento

1. Conectar el portatil y el dispositivo ECG a la misma red.
2. Comprobar o actualizar la configuracion TLS/MQTT con el script anterior.
3. Subir el firmware actualizado al ESP8266.
4. Iniciar Mosquitto.
5. Iniciar el backend:

```bash
cd backend
npm start
```

6. Iniciar o abrir el frontend:

```bash
cd frontend
npm run dev
```

7. Abrir la web en:

```text
http://localhost:5173/
```

## Resultado esperado

La interfaz debe mostrar:

- estado `DIRECTO`;
- WebSocket conectado;
- MQTT conectado;
- muestras recibidas en el buffer;
- trazado de la senal en la cuadricula ECG;
- ventana visible de 8 segundos;
- metadatos de dispositivo y sesion;
- fuente `A0`;
- derivacion `unknown`;
- frecuencia de adquisicion del firmware;
- aviso visible de uso experimental y no diagnostico.

## Criterios del issue #62

| Criterio | Estado |
| --- | --- |
| La web muestra senal ECG recibida desde el backend | Cumplido |
| La senal se actualiza de forma continua | Cumplido |
| La grafica utiliza una ventana temporal deslizante | Cumplido |
| Las muestras antiguas desaparecen al entrar nuevas muestras | Cumplido |
| La interfaz no afirma calibracion en mV | Cumplido |
| La interfaz muestra informacion del dispositivo y la sesion | Cumplido |
| Existe captura de evidencia del visor funcionando | Cumplido |
| La implementacion queda preparada para mejoras visuales posteriores | Cumplido |

## Limitaciones observadas

- La senal mostrada corresponde al valor digital devuelto por `analogRead(A0)`.
- La escala vertical no representa milivoltios.
- La derivacion clinica no esta confirmada.
- La publicacion MQTT actual envia aproximadamente 10 mensajes por segundo, aunque la adquisicion del firmware sea de 200 Hz.
- No se realiza filtrado digital avanzado.
- No se calcula intervalo R-R ni pulso en esta tarea.

## Evidencia

La captura de evidencia del visor en estado `DIRECTO` se ha guardado en:

```text
docs/tests/assets/visualizador_web_ecg_issue_62_directo.png
```

La captura muestra el trazado ECG, la ventana de 8 segundos, el estado WebSocket/MQTT, los metadatos de sesion y el aviso de uso experimental.

![Evidencia del visor ECG web en modo directo](assets/visualizador_web_ecg_issue_62_directo.png)
