# Prueba de estimación experimental R-R y pulso

## Objetivo

Validar de forma técnica la primera integración de la estimación experimental de picos R, intervalo R-R y pulso aproximado en el visor ECG web.

La prueba pertenece al issue `#64` y no constituye validación clínica. El objetivo es comprobar que la interfaz calcula y muestra la estimación sin romper el modo Directo ni el modo Replay CSV.

## Contexto

La señal del sistema se representa como valor digital de `A0`, en rango 0-1023. No está calibrada en mV, no tiene derivación clínica confirmada y no aplica todavía filtrado avanzado.

Por ese motivo, los valores mostrados por la web deben interpretarse únicamente como:

```text
Estimación experimental no diagnóstica
```

## Flujo probado

```text
CSV de replay
    ↓
Parser CSV
    ↓
Buffer compartido del visor
    ↓
Detección experimental de picos
    ↓
Intervalos R-R
    ↓
Pulso aproximado
    ↓
Panel lateral del visor web
```

## Procedimiento con Replay CSV

1. Iniciar el frontend:

```bash
cd frontend
npm run dev
```

2. Abrir la web:

```text
http://localhost:5173/
```

3. Seleccionar `Replay CSV`.
4. Cargar una captura CSV con columnas `value` y `time_ms`.
5. Si no se quiere usar una captura real privada, cargar una captura de prueba no sensible del repositorio:

```text
docs/tests/fixtures/ecg_replay_sample.csv
```

6. Pulsar `Reproducir`.
7. Observar el panel lateral, tarjeta `Pulso cardíaco estimado`.
8. Comprobar que se muestran:

- picos R detectados;
- último R-R aproximado;
- pulso aproximado en bpm.

9. Si no hay suficientes datos o no hay intervalos aceptables, comprobar que se muestra `--`.
10. Probar `Pausa`, `Reproducir` y `Reiniciar` para confirmar que la estimación se actualiza con el mismo buffer del visor.

## Procedimiento en modo Directo

1. Iniciar broker, backend y dispositivo ECG según la documentación de integración.
2. Abrir el frontend.
3. Mantener el modo `Directo`.
4. Verificar que el visor sigue mostrando la señal.
5. Confirmar que la tarjeta `Pulso cardíaco estimado` no bloquea ni altera la visualización principal.

Si el dispositivo no publica muestras o la señal no contiene picos claros, la tarjeta puede mostrar `--`. Ese resultado es aceptable y no debe interpretarse como fallo del visor.

## Resultado esperado

La interfaz debe:

- mantener el trazado ECG funcionando en Directo y Replay CSV;
- mostrar una tarjeta llamada `Pulso cardíaco estimado`;
- indicar explícitamente que no es diagnóstica;
- calcular picos solo si hay muestras con `value` y `time_ms`;
- mostrar `--` cuando no haya datos suficientes;
- evitar presentar el pulso como medición médica validada.

## Limitaciones de la prueba

- La captura de prueba del repositorio sirve para comprobar el flujo técnico, no para validar fisiología.
- Las capturas reales de `ml/data/real/` no deben subirse al repositorio.
- La detección usa máximos locales y umbral adaptativo simple.
- No hay filtrado de ruido ni eliminación robusta de línea base.
- La frecuencia de publicación puede no coincidir con la frecuencia real de adquisición.
- La polaridad de la señal puede cambiar según electrodos y montaje.
- La estimación puede fallar con saturación, ruido o contacto inestable.

## Evidencia recomendada

Para evidenciar el issue `#64`, guardar una captura del visor mostrando:

- modo `Replay CSV` o `Directo`;
- trazado visible;
- tarjeta `Pulso cardíaco estimado`;
- picos detectados o `--` si no hay datos suficientes;
- aviso de uso experimental/no diagnóstico.

No incluir en el repositorio CSV reales con información sensible ni capturas privadas de sujetos.
