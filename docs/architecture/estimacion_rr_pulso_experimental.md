# Estimación experimental de intervalo R-R y pulso

> **Continuidad documental — 29/10/2026.** El cuerpo inferior documenta el estimador inicial; sus nombres R-R/pulso no acreditan identificación anatómica de R ni pulso mecánico. La versión posterior conserva el algoritmo histórico, pero entrega **eventos provisionales E1…, intervalos enlazados y FC estimada con soporte auditable**, independiente del canvas y del filtro visual. La FC agregada es `60000 / media(tres intervalos aceptados)`, diferenciada de la instantánea del último intervalo. El candidato causal privado no se promociona por doble conteo y baja disponibilidad; la exactitud fisiológica sigue no acreditada. Véanse [informe de Directo, §13](ecg_directo_fidelidad_visual.md#13-continuación-verificada-eventos-intervalos-y-soporte-de-fc-28102026) y [estado actual](estado_plataforma_ecg_2026-10-29.md). Se conservan las guardas técnicas de 300–2200 ms: los colores no amplían el rango del detector. Esta actualización no cambia código, filtros ni pruebas históricas.

## Evolución post-tutoría del 6 de octubre de 2026

La [adenda técnica](decisiones_post_tutoria_2026-10-06.md) incorpora niveles visuales de FC y las consignas HF > 200 lpm y LF < 25 lpm. HF/LF no son aquí bandas espectrales de HRV. La obtención de FC máxima y FN siguen pendientes de aclaración o justificación.

El [estimador implementado](../../frontend/src/lib/ecgPulse.js) acepta R-R entre 300 y 2200 ms, con separación mínima de picos de 300 ms. Estas guardas impiden cubrir los extremos solicitados. Se necesita estudiar detección, contexto, calidad y cobertura antes de modificarlo. No se ha cambiado el algoritmo y una estimación ausente no debe interpretarse como cero o LF.

Esta nota se añade el 7 de octubre. Las secciones siguientes conservan el alcance y la evidencia de la primera versión.

## Objetivo

Este documento define una primera base técnica para estimar, de forma experimental, intervalos R-R y una frecuencia de pulso aproximada a partir de la señal ECG adquirida por el prototipo.

La estimación se plantea como una ayuda técnica para el desarrollo del TFG, no como una medición médica validada. Su finalidad es estudiar si la señal cruda recibida desde `A0` contiene picos compatibles con complejos R y preparar una integración progresiva con el visor web.

## Alcance de la primera versión

La primera versión se limita a:

- trabajar sobre muestras normalizadas con `value` y `time_ms`;
- analizar la señal como valor digital crudo de `A0`, en rango 0-1023;
- detectar máximos locales mediante un umbral adaptativo básico;
- estimar intervalos R-R entre picos consecutivos aceptados;
- convertir el intervalo R-R a una frecuencia aproximada:

```text
bpm = 60000 / intervalo_rr_ms
```

El cálculo se integra inicialmente en la plataforma web porque el visor ya dispone del buffer temporal para modo directo y replay CSV. La visualización en pantalla OLED queda fuera de esta tarea y se deja para una fase posterior.

## ADC crudo frente a señal ECG clínica

La señal actual no está calibrada en milivoltios. El valor mostrado corresponde al resultado digital de la lectura analógica:

```text
analogRead(A0) -> valor ADC 0-1023
```

Esto implica varias diferencias respecto a un ECG clínico:

- no existe escala vertical en mV;
- la derivación clínica no está confirmada;
- la amplitud depende del montaje, contacto de electrodos, sensor y acondicionamiento;
- pueden aparecer saturaciones, desplazamientos de línea base y ruido;
- el sistema no aplica todavía filtrado clínico ni detección QRS robusta.

Por tanto, cualquier valor de R-R o bpm debe mostrarse siempre como estimación experimental no diagnóstica.

## Estrategia inicial de detección de picos

La estrategia propuesta para la primera versión es deliberadamente simple:

1. Tomar una ventana reciente de muestras del buffer visible.
2. Ignorar muestras sin `value` o sin `time_ms` válido.
3. Calcular `min`, `max` y rango de señal en la ventana.
4. Exigir un rango mínimo para evitar detectar picos en señal casi plana.
5. Calcular un umbral adaptativo:

```text
umbral = min + (max - min) * factor_umbral
```

6. Buscar máximos locales por encima del umbral.
7. Exigir una distancia mínima entre picos, inicialmente 300 ms.
8. Si aparecen dos candidatos demasiado próximos, conservar el de mayor amplitud.

Esta lógica está implementada en:

```text
frontend/src/lib/ecgPulse.js
```

Funciones principales:

- `detectExperimentalPeaks(samples, options)`;
- `estimateRrIntervals(peaks, options)`;
- `estimatePulseFromRr(rrIntervals, options)`;
- `estimateExperimentalPulse(samples, options)`.

## Intervalo R-R

El intervalo R-R se define como el tiempo transcurrido entre dos picos R consecutivos.

En esta implementación experimental:

```text
intervalo_rr_ms = pico_actual.time_ms - pico_anterior.time_ms
```

Para evitar artefactos evidentes se aceptan inicialmente intervalos entre 300 ms y 2200 ms. Este rango no valida clínicamente el resultado; solo evita convertir detecciones claramente incorrectas en un valor de pulso.

## Estimación de pulso

La frecuencia aproximada se obtiene con:

```text
bpm = 60000 / intervalo_rr_ms
```

Para reducir pequeñas oscilaciones, la utilidad calcula el pulso usando la media de los últimos intervalos R-R aceptados. En la primera versión se usa una ventana corta de tres intervalos.

La interfaz muestra, en la tarjeta `Pulso cardíaco estimado`:

- número de picos detectados;
- último intervalo R-R aproximado;
- pulso aproximado en bpm.

Si no hay suficientes picos o intervalos aceptados, se muestra `--`.

## Requisitos mínimos para aceptar un pico

Un candidato a pico debe cumplir:

- disponer de `value` numérico;
- disponer de `time_ms` numérico;
- ser máximo local respecto a sus vecinos;
- superar el umbral adaptativo de la ventana;
- respetar una distancia mínima respecto al pico anterior;
- pertenecer a una ventana con rango de señal suficiente.

La detección se etiqueta internamente como `experimental` y con confianza baja (`low`) porque todavía no hay filtrado ni validación clínica.

## Decisión de visualización

La primera visualización se realiza en la web.

Motivos:

- el visor web ya dispone del buffer de muestras en Directo y Replay CSV;
- permite comprobar la lógica con capturas guardadas sin conectar el dispositivo;
- facilita generar evidencias del sprint;
- evita aumentar la complejidad del firmware en esta fase.

La pantalla OLED del dispositivo queda planificada como mejora posterior, cuando el algoritmo sea más estable y se decida si conviene calcular el pulso en firmware, backend o frontend.

## Limitaciones

La estimación actual tiene limitaciones importantes:

- trabaja sobre ADC crudo, no sobre señal calibrada en mV;
- no hay filtrado paso banda ni eliminación robusta de ruido;
- no hay detección QRS validada;
- la frecuencia de publicación puede ser inferior a la frecuencia real de adquisición;
- el umbral adaptativo puede fallar si hay saturación, ruido o línea base cambiante;
- los máximos locales pueden no corresponder a picos R reales;
- la polaridad de la señal puede variar según el montaje;
- una ventana corta puede no contener suficientes latidos;
- una captura muy ruidosa puede producir falsos positivos o falsos negativos.

La interfaz debe evitar expresiones como "frecuencia cardiaca medida" o "pulso clínico". La formulación correcta es "pulso aproximado" o "estimación experimental".

## Mejoras futuras

La siguiente evolución debería abordar:

- filtrado y suavizado previo de la señal;
- normalización de línea base;
- umbral adaptativo más robusto;
- detección de picos positivos y negativos según polaridad;
- distancia mínima dinámica entre picos;
- análisis de pendiente y anchura del complejo;
- validación con capturas más largas;
- comparación frente a anotaciones manuales o datasets de referencia;
- cálculo en backend si se requiere trazabilidad centralizada;
- visualización en OLED cuando el algoritmo sea estable.

## Relación con próximos sprints

Esta tarea conecta el visor ECG con futuras fases de procesamiento:

```text
ADC crudo
  ↓
Filtrado / suavizado
  ↓
Detección robusta de picos
  ↓
Intervalos R-R
  ↓
Pulso aproximado
  ↓
Análisis de arritmias / ML
```

El resultado del issue `#64` debe considerarse una base experimental sobre la que iterar, no una funcionalidad clínica cerrada.
