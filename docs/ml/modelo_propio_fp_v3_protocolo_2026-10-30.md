# Falsos positivos N/AFIB: protocolo de una combinación fija C1

30/10/2026. Autorización: prompt 03 del autor. Desarrollo exploratorio posterior
a observar v1/v2; no evaluación independiente ni preregistro retrospectivo.
V2 queda conservada en el commit local `376c2ff4b90547ecaa522594dced3d8592a9fd0e`,
padre `d4c980451196aa7bc729458867520bd7857bd227`. Sin operaciones remotas.

## Única candidata y entradas

Identidad `own-nafib-c1-mean3-fp-v3`. Exactamente C1 seeds 42, 43 y 44,
épocas originales 6, 5 y 13; hashes y procedencia en
[`own_nafib_c1_mean3_fp_v3_20261030.json`](../../ml/configs/rhythm_v1/own_nafib_c1_mean3_fp_v3_20261030.json).
Mismos tensores y preparación que v1/v2. Cero fits, fine-tuning o pesos nuevos.
No C2, otra arquitectura, subconjunto, calibración ni regla temporal adicional.

Se usan exclusivamente los scores CPU persistidos de las tres semillas.
Antes de combinarlos se verifica SHA, procedencia, orden de filas, identidad,
referencia, soporte, grupo y tensor. Los checkpoints se identifican mediante
sus metadatos sellados; no se cargan para este análisis. Test y Andreotti excluidos.

Para cada ventana, en orden [42,43,44]:

```python
s = math.fsum([float(s42), float(s43), float(s44)]) / 3.0
predicted = "AFIB" if s > tau else "N"
```

Cada miembro aporta su score AFIB original, no su logit. Cálculo binary64;
empate N. Si falta una salida no se promedian dos: no disponible y denominador
intacto. No se fabrican logits del conjunto. La referencia es externa al modelo.
La puntuación del conjunto no es una probabilidad clínica calibrada.

## Metas y selección fijadas antes del cálculo

Población: 1.154 ventanas, 1.019 N, 135 AFIB; 126 AFIB de 203 y nueve de 217.
Mismos sujetos, MLII/mV/360 Hz, ventanas de 10 s, sin solapamiento, pureza 100 %,
exclusiones y relojes. Ninguna supresión de ejemplos o cambio de etiquetas.

- A: FP <=20.
- B: FN <=13 y TP >=122.
- C: TP203 >=114 y TP217 >=8, con sus soportes fijos.
- D: cobertura completa y macro-F1 >=17/20.

Barrido único: scores distintos ordenados, puntos medios representables
`a <= tau < b`, fallback a si el redondeo produce b, corte finito inferior al
mínimo, máximo y 0,5. Deduplicación y comprobación de todas las particiones.
Se guarda el valor exacto y hexadecimal de cada corte.

Entre cortes que cumplen B/C/D: menor FP, mayor TP, mayor macro-F1 exacto,
menor distancia a 0,5 y mayor tau, en ese orden. Las comparaciones de métricas
para selección usan fracciones racionales de los recuentos. Éxito solo si el
seleccionado cumple también A. Sin B/C/D no hay candidata admisible; si A falla
se conserva el compromiso sin exportarlo como modelo habilitado.

El script, configuración, este protocolo y entradas se sellan con SHA-256 en un
preregistro privado antes de calcular scores combinados o el barrido. No se
reescribe el sello después de observar el resultado. Las tres semillas no son
tres repeticiones independientes del conjunto.

## Diagnóstico paralelo sin ejecutar modelos

Se reconstruyen los 40 FP y 13 FN v2 y todos sus denominadores. Se comparan RAW
y tensor realmente usado, referencias de ritmo y de latidos por separado,
transiciones y descriptores técnicos sin alterar señal ni anotaciones. Las
observaciones visuales/descriptivas no constituyen diagnóstico ni causalidad.
Rachas solo sobre soportes consecutivos del mismo registro, sin cruzar huecos.
Duplicados de transporte, errores de ventanas únicas y rachas son fenómenos
distintos. No se calculan falsas alarmas/hora ni se añaden filtros de avisos.

Se reutiliza el barrido v2 para las seis consultas descriptivas solicitadas:
mejor recall bajo especificidades 95/98/99 % y mínimo FP bajo recalls 80/85/90 %.
No sustituyen la política v2. Se calcula también su mínimo FP con FN <=13.

## Verificación real condicionada

Solo con A–D e integridad: exportación nueva con tres checkpoints y esquema
propio; política común Python y revisión `own-nafib-mean3-service/3.0.0`.
Fixtures primero: orden, media exacta, miembro ausente, empate, fallo, STOP,
identidad y separación de fuentes. V1/v2 y sus guardas siguen intactas.

Presupuesto independiente: máximo 48 forwards de miembro, fallos incluidos.
Reserva durable antes de cada miembro; STOP entre miembros impide publicar un
compuesto parcial. No consumir C142/v1/v2 ni reiniciar sus contadores.

Seis ventanas MIT-BIH únicas se seleccionan según el orden fijo de la configuración:
primer FP v2 de 108 y 233; primera AFIB de 203 y 217; score más próximo a cada
lado del corte excluyendo ya elegidas. Desempates y relleno por registro, inicio
e identidad. Referencia offline: scores/logits CPU existentes; HTTP: 18 forwards.
Dos ADC archivadas, primera ventana lista de 017 y 019: offline/HTTP, 12 forwards.
Total normal 30; las otras 18 operaciones solo resuelven discrepancias concretas
con fallo y corrección conservados, nunca otra búsqueda o benchmark rutinario.

CPU/FP32, batch 1 y cuatro hilos. Tensor e identidades exactos; logits/scores
`atol=rtol=1e-5`, diferencias máximas registradas; clase exactamente igual.
Una discrepancia de decisión bloquea aceptación aunque allclose pase. No
cambiar el modelo o corte para resolver una discrepancia de integración.

Ejecución secuencial con cgroups, límites de memoria y reserva de 768 MiB.
Se registran preparación, cada forward, combinación y petición; 10 s es el
soporte de señal, no una cantidad añadida automáticamente al benchmark.
Sin relación acreditada entre relojes no se mide latencia física ADC→pantalla.

## Cierre y límites

El resultado, positivo o negativo, termina esta investigación acotada. No se
habilita una demo permanente, alarma ni uso sanitario. Sin etiquetas clínicas
independientes del dispositivo no se estima su sensibilidad o VPP.
Fuentes/atribuciones: se reutiliza la auditoría v1/v2; no se reivindica inventar
la combinación de modelos. Se conserva D02 pendiente, #139 FREEZE_BLOCKED,
#122 NOT_PERFORMED/BLOCKED y el resultado adverso C142.

Un solo informe final y paquete privado local con índice y SHA, sin señales,
pesos, credenciales o autorizaciones sensibles. No commit final v3 ni publicación.
