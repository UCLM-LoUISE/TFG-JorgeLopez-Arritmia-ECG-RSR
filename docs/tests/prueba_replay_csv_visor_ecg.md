# Prueba de replay CSV del visor ECG web

## Objetivo

Validar el modo `Replay CSV` del visor ECG web desarrollado en el issue `#63`.

La prueba comprueba que la interfaz puede cargar una captura ECG guardada en formato CSV, normalizar sus muestras y reproducirlas en el mismo componente visual usado por el modo directo.

La carga manual de un CSV no requiere dispositivo fisico, Mosquitto, backend ni WebSocket. La carga desde la biblioteca local de `ml/data/real/` requiere el backend para listar y servir el CSV, pero no requiere dispositivo fisico ni broker MQTT activos.

La prueba tiene finalidad técnica y académica. No valida la señal como registro clínico ni permite realizar diagnóstico médico.

## Flujo probado

```text
samples.csv local
    ↓
Parser CSV del frontend
    ↓
Buffer de muestras replay
    ↓
Visor ECG web
```

## Formato CSV esperado

El formato principal es CSV con cabecera.

La columna minima obligatoria es:

```text
value
```

Columnas reconocidas:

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

Reglas de normalizacion:

- `value` debe ser numerico; las filas sin `value` numerico se ignoran.
- `time_ms` se utiliza como tiempo principal si existe.
- `time_s` se convierte a milisegundos si no existe `time_ms`.
- `sample_index` se genera de forma incremental si no existe.
- `source` toma el valor por defecto `A0` si no existe.
- `lead` toma el valor por defecto `unknown` si no existe.
- `protocol` toma el valor por defecto `replay_csv` si no existe.
- Las muestras se envian al visor con `mode: "replay"`.

## CSV sintetico de prueba

Para pruebas sin datos reales privados se incluye un fixture pequeno:

```text
docs/tests/fixtures/ecg_replay_sample.csv
```

Los datos reales ubicados en `ml/data/real/raw/`, `ml/data/real/processed/` y `ml/data/real/metadata/` no deben versionarse.

## Procedimiento

1. Iniciar el frontend:

```bash
cd frontend
npm run dev
```

2. Abrir la web:

```text
http://localhost:5173/
```

3. Seleccionar el modo `Replay CSV`.
4. Cargar el archivo:

```text
docs/tests/fixtures/ecg_replay_sample.csv
```

5. Pulsar `Reproducir`.
6. Comprobar que el trazado aparece en el mismo canvas del visor ECG.
7. Probar `Pausa`.
8. Pulsar `Reproducir` de nuevo y comprobar que la reproduccion continua.
9. Probar `Reiniciar` y comprobar que el buffer vuelve al inicio.
10. Probar velocidades `0.5x`, `1x` y `2x`.

Como variante, si el backend está activo y existen capturas locales no versionadas en `ml/data/real/`, seleccionar una sesión en `Biblioteca local` y pulsar `Cargar en replay`.

## Resultado esperado

La interfaz debe mostrar:

- modo `Replay CSV` o `REPLAY`;
- nombre del archivo cargado;
- numero de muestras validas;
- numero de muestras reproducidas;
- velocidad de reproduccion;
- trazado ECG en la cuadricula;
- ventana temporal visible de 8 segundos;
- metadatos disponibles de dispositivo, sesión, sujeto, fuente y derivación;
- aviso visible de uso experimental y no diagnóstico.

En modo replay no debe mostrarse error `SIN WS` ni error de backend desconectado, ya que el replay no requiere WebSocket.

## Criterios del issue #63

| Criterio | Estado |
| --- | --- |
| El visor puede visualizar una captura ECG guardada previamente | Cumplido |
| El modo replay no requiere tener el dispositivo ECG conectado | Cumplido |
| El formato principal de carga queda definido, priorizando CSV | Cumplido |
| El sistema queda preparado para admitir JSON o TXT estructurado si se considera necesario | Cumplido parcialmente; el parser actual implementa CSV y la arquitectura separa la carga |
| El formato enviado al frontend es compatible con el modo en directo | Cumplido |
| El mismo visor web puede utilizarse para señal en directo y para señal guardada | Cumplido |
| La interfaz permite distinguir entre modo directo y modo replay | Cumplido |
| La ventana temporal deslizante funciona correctamente durante la reproduccion | Cumplido |
| El procedimiento de prueba queda documentado | Cumplido |
| La funcionalidad permite generar evidencias aunque no haya adquisicion real activa | Cumplido |

## Limitaciones observadas

- La señal se representa como valor digital de `A0`, no como milivoltios.
- La derivación clínica puede no estar confirmada en capturas experimentales.
- El replay reproduce muestras segun `time_ms`, `time_s` o un intervalo generado si el CSV no aporta tiempo.
- El fixture incluido es sintetico y no sustituye a una captura real del dispositivo.
- La estimación R-R/pulso pertenece al issue `#64` y debe interpretarse como experimental no diagnóstica.
- No se realiza filtrado digital avanzado en el frontend.

## Evidencia

Para evidenciar el issue `#63`, guardar una captura o grabacion corta del visor en modo `Replay CSV` mostrando:

- archivo CSV cargado;
- reproduccion activa;
- trazado en el canvas;
- contador de muestras reproducidas;
- aviso de uso experimental.

No subir capturas reales privadas ni CSV reales de `ml/data/real/` al repositorio.
