# E4-C1 · Protocolo de comparación de longitudes reales

Fecha: 05/11/2026. Base local: `1f13488b1c78d4a25aa4728831827fb34dd92798` (E4-B conservada; publicación pendiente). Rama: `experiment/contextos-multiescala-e4c`.

Este documento fija las definiciones de análisis **antes del primer forward entrenado**. El contrato ejecutable fechado, manifiesto exacto de soportes, hashes, presupuesto consumible y hardware quedan en `private/e4c1-longitudes/`; su hash se conserva en los recibos. Los resultados no modifican este protocolo. La auditoría y el informe del piloto son documentos distintos.

## Pregunta y controles

Se compara la transferencia de los mismos pesos C1 de V3, entrenados con 10 s, a entradas reales de **5, 7 y 10 s**, con **salto común de 5 s**. No se estudian nuevamente saltos con entrada fija, no se entrena y no se combinan escalas. La app conserva su entrada de 10 s y opciones 10/5 s de E4-B.

En un final común `t`, se preparan independientemente `[t−5,t)`, `[t−7,t)` y `[t−10,t)`. En MIT-BIH son 1800, 2520 y 3600 muestras físicas MLII/mV a 360 Hz. Los finales están en la rejilla original de 5 s de origen cero. Se comienza únicamente cuando cabe el soporte mayor; esta espera de 10 s es una condición de la comparación pareada, no la disponibilidad inicial de un sistema independiente de 5 s. No hay relleno, repetición, estiramiento, frecuencia ficticia ni normalización seguida de recorte de una ventana mayor.

CPU/FP32, evaluación sin gradientes, cuatro hilos; carga estricta de los tres checkpoints C1 originales (semillas 42/43/44). La preparación experimental mantiene filtro causal Butterworth de orden 2 a 40 Hz, inicialización por el primer valor de cada soporte y z-score por soporte; su identidad es nueva. No se adquieren señales ni se usa MQTT. El antecedente ADC, si es necesario, debe ser real, contiguo y de la misma identidad; ninguna amplitud posterior a `t` entra en el tensor.

Media `math.fsum([s42,s43,s44])/3` y umbral original `tau=0.21533401574318606`, comparación estricta `>`; empate N. Un miembro ausente invalida el ensemble, sin renormalización. Softmax es un score, no una probabilidad clínica. No se cambia el umbral por longitud.

## Selección, poblaciones y referencias

Solo desarrollo autorizado según el manifiesto vigente: ocho registros de validación, diez instantes por registro y **ochenta en total (240 soportes)**. La selección determinista toma hasta cuatro N, cuatro AFIB y dos mixtos mediante cuantiles de punto medio en cada categoría; si faltan categorías, completa hasta diez sobre la rejilla restante con la misma regla. Usa anotaciones y dispersión temporal, sin consultar scores o aciertos. Se conserva la lista y la razón de cada elección antes de inferir. Es una muestra enriquecida, sin prevalencia poblacional ni interpretación de uso continuo.

Cada soporte recibe su propia referencia original. Se distinguen `pure_binary` (N o AFIB), `mixed`, `nonbinary` y `uncovered`. Otras etiquetas —NOD, AFL, ruido, desconocido— nunca se convierten en N. Las anotaciones no entran en el predictor. Los registros 201/202 forman un participante, sin concatenar relojes. Las demostraciones de entrenamiento no forman esta evaluación de validación; ADC archivado solo aporta comprobación técnica sin etiquetas independientes.

Se fijan dos cohortes de métricas, cuya pertenencia depende exclusivamente de las referencias y del soporte completo, **nunca de la predicción ni de su éxito técnico**:

1. **Pareada común:** instantes cuyos tres soportes son puros y tienen la misma referencia N o AFIB. En las tres longitudes se conserva exactamente la misma lista y composición de clases.
2. **Pura por longitud:** todos los soportes puros N/AFIB de cada longitud. Su composición puede diferir; sus métricas no son una comparación pareada con composición idéntica.

Las transiciones, otras etiquetas y referencias no cubiertas se listan por separado, con sus predicciones o indisponibilidades. No se les calcula una matriz binaria forzando etiquetas. Un soporte de 10 s mixto y una cola de 5 s pura conservan ambas descripciones.

El dry-run del manifiesto, sin predicciones, fija **62 instantes comunes puros: 51 N y 11 AFIB**. Los puros por longitud son 69 (58 N/11 AFIB) a 5 s, 67 (56 N/11 AFIB) a 7 s y 62 (51 N/11 AFIB) a 10 s. Estas pertenencias permanecen aunque falle la preparación o el modelo. El inventario confirma que la referencia AFIB de validación pertenece solo a los participantes 203 y 217.

## Métricas y tratamiento de fallos fijados previamente

Clases fijas y orden: `[N, AFIB]`. Matrices: referencia en filas, predicción en columnas **N, AFIB, no disponible**. Se muestran recuentos y porcentajes por fila con el total original de la clase como denominador. Las columnas de indisponibilidad incluyen preparaciones rechazadas, fallos y resultados pendientes/ausentes; no se excluyen del denominador. El detalle conserva sus motivos.

Se informa soporte original, respuestas disponibles, cobertura `respuestas/soportes`, precisión y sensibilidad AFIB, especificidad y macro-F1. Para evitar ocultar fallos se presentan dos resúmenes inequívocos:

- **Operativo con indisponibilidades:** para cada clase `c`, `TPc` es respuesta correcta; `FPc`, respuesta de esa clase ante la otra referencia; `FNc`, toda fila de referencia `c` sin respuesta correcta, incluidas las indisponibles. `F1c=2TPc/(2TPc+FPc+FNc)`; macro-F1 es la media con las dos clases fijas. Sensibilidad AFIB=`TP_AFIB/soportes_AFIB`. La especificidad operativa es `N_correctos/soportes_N`: una indisponibilidad no cuenta como verdadero negativo ni como acierto. Es una métrica del sistema que incluye cobertura, no una matriz binaria cerrada convencional.
- **Condicionado a respuesta:** mismas métricas restringidas a respuestas disponibles, mostrando explícitamente su denominador y cobertura. La especificidad en ese subconjunto es la convencional `TN/(TN+FP)`.

La precisión AFIB divide los AFIB correctos por todas las predicciones AFIB; la indisponibilidad no fabrica una predicción. Razones con denominador cero se guardan como `null` y se muestran «—». F1 con denominador cero vale 0 (`zero_division=0`), y se conserva la media de las dos clases fijas; se advierte cuando falta una clase. No se promedian macro-F1 de registros con composiciones diferentes como si equivalieran a la matriz agrupada. Se conserva además el desglose por registro y grupo; el número de ventanas y tres miembros nunca se presentan como participantes independientes.

Se guardan todos los scores por semilla, media, decisión, referencia, ticks, longitud, hash de tensor, preparación, inferencia y tiempo total. El coste muestra mediana, percentil 95 y total de los tiempos medidos, denominador de mediciones y fallos. Se distingue coste teórico Conv1D/Linear de latencia medida y del tiempo de adquisición/contexto; no hay estimación de transporte ni actualización visual. No se restan relojes incompatibles.

Se conservan todos los desacuerdos entre longitudes y todos los errores en soportes puros. Los ejemplos de presentación son selecciones deterministas de esos listados, no una sustitución del inventario completo. No se calculan episodios/hora, rachas, retrasos de todos los episodios ni cobertura continua a partir de instantes dispersos.

## Puertas de ejecución y presupuesto

Primero: inventario/dry-run, pruebas artificiales y negativas, preparación independiente por soporte, RAW intacto, futuros excluidos y carga estricta inmutable. Después se congela el protocolo ejecutable con identidades completas y el número exacto de operaciones.

Se exige equivalencia real a 10 s con la ruta original/E4-B, incluidos soportes desplazados válidos con salto de 5 s. Tensor y clase deben ser idénticos. Se registran diferencias exactas de logits/scores; tolerancias de scores prefijadas `atol=1e-7`, `rtol=1e-6`. Una discrepancia no explicada detiene el piloto, sin ampliar tolerancias. Las paridades consumen presupuesto.

Techo autorizado nuevo independiente: **300 ensembles / 900 miembros**, incluidos fallos y repeticiones técnicas. El plan exacto limita esta ejecución a **254 ensembles / 762 miembros**: ocho ensembles de paridad (ruta original/E4-B y experimental en dos alineaciones de cada perfil), 240 soportes MIT-BIH del piloto y seis soportes ADC archivados (dos finales por tres longitudes) de comprobación técnica sin referencia clínica. No se reserva el techo restante como repetición automática. Reserva durable antes de cada intento, fallo no reembolsable y resultado completo por ID. Reanudar no repite completados ni recicla presupuesto. No se tocan los ledgers anteriores ni se ejecuta trabajo fuera de esta sesión. No se reutilizan scores de 10 s para fabricar salidas de 5/7 s.

## Figuras, interpretación y siguiente fase

SVG/PNG reproducibles en `artifacts/tfg/multiescala_longitudes_e4c1/`, fuera de Git: matrices pareadas, métricas/cobertura, costes y soportes del mismo final, incluidos desacuerdos. Todas llevan «Longitud de entrada: 5/7/10 s · salto común: 5 s» y «Piloto exploratorio · pesos entrenados con 10 s». Los JSON técnicos van en `private/`, separados de la presentación.

El piloto reutiliza validación de desarrollo y pesos entrenados con 10 s; 5/7 s son transferencia fuera de la longitud de entrenamiento, con filtro y estadísticas por soporte distintos. No selecciona una longitud óptima, no acredita mejora clínica ni extrapola el macro-F1 histórico. La concentración de AFIB en dos participantes de validación, si el inventario la confirma, se informa expresamente.

La siguiente fase requerirá entrenamiento/evaluación concordantes por longitud: mismas particiones por participante, arquitectura, semillas 42/43/44, optimizador, reglas de selección y presupuesto equivalente por longitud; tres longitudes por tres semillas implicarían **nueve fits**, no autorizados aquí. El coste no se puede inferir multiplicando únicamente la latencia: se deberá presupuestar duración/épocas y recursos tras un benchmark de entrenamiento autorizado. Una evaluación continua posterior usará los mismos finales y tiempo común, cobertura N/AFIB/indisponible, primera respuesta, positivos previos, nuevos avisos, episodios sin respuesta, retraso hasta disponibilidad y falsas salidas; no unirá huecos del presente muestreo. El test reservado permanece cerrado y la elección/ajuste deberá completarse antes de una evaluación independiente.
