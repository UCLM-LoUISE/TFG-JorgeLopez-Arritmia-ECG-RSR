# E4-A2 · Cadencias intermedias con contexto de 10 segundos

**Análisis exploratorio posterior a E4-A; usa predicciones y validation ya conocidas.** Se comparan saltos 10/8/7/5/2/1 s con el mismo contexto de 10 s, los mismos pesos, preparación y umbral. No se ejecutan nuevas inferencias, ni se modifica la conclusión histórica de E4-A. La aplicación conserva 10/10. Este estudio no alimenta V3 con 5, 7 u 8 segundos de señal.

## Qué se compara y con qué evidencia

Contexto es la duración de entrada; salto es la separación de inicios/finales consecutivos. Retraso es la diferencia entre inicio anotado y disponibilidad de una respuesta relevante. La frecuencia de clasificaciones no cuenta episodios distintos. La fase primaria es cero sobre el reloj original: `inicio = k × salto × ticks/s`, `fin = inicio + 10 × ticks/s`; solo se aceptan soportes completos dentro del alcance. Para 7/8 s, el primer final desde cero es 10 s, seguido de 17/18 s, respectivamente. No se reinicia el reloj en recortes ni episodios.

Validation contiene 8 registros y 8 participantes, con 45 episodios AFIB en 2 participantes. Train diagnóstico permanece separado; 201/202 son un único participante. No se abren test reservado, señales RAW, nuevas anotaciones, MQTT ni checkpoints. Las 48 repeticiones técnicas históricas no son nuevas ventanas de evaluación.

Los scores son salidas reales de la campaña E4-A, seleccionadas del archivo denso. Los costes por soporte también se heredan; no se han vuelto a medir. La cola y la disponibilidad son simulaciones a 1× con un trabajador, ocho pendientes y timeouts históricos de 8/30 s. Transporte, navegador y una sesión productiva densa no están medidos. Los dos fallos originales se mantienen como no disponibles donde su soporte pertenece a una política; un soporte faltante es MISSING, nunca N.

### Paridad histórica acreditada

```json
{
  "status": "PASS",
  "checked_scalar_values": 4224723,
  "atol": 1e-09,
  "rtol": 1e-12,
  "historical_strides": [
    10,
    2,
    1
  ],
  "new_model_forwards": 0
}
```

## Ventanas puras y cobertura

| Salto | Previstas | Puras elegibles | Puntuadas | No disponibles | MISSING | Cobertura elegible | [[TN,FP],[FN,TP]] |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 10 s | 1440 | 1154 | 1154 | 0 | 0 | 100,00 % | [[991, 28], [11, 124]] |
| 8 s | 1800 | 1447 | 1447 | 0 | 0 | 100,00 % | [[1238, 37], [16, 156]] |
| 7 s | 2056 | 1645 | 1645 | 0 | 0 | 100,00 % | [[1419, 35], [22, 169]] |
| 5 s | 2880 | 2316 | 2316 | 0 | 0 | 100,00 % | [[1993, 50], [27, 246]] |
| 2 s | 7184 | 5773 | 5772 | 1 | 0 | 99,98 % | [[4957, 141], [72, 602]] |
| 1 s | 14368 | 11552 | 11550 | 2 | 0 | 99,98 % | [[9915, 287], [147, 1201]] |

| Salto | Macro-F1 | Sensibilidad AFIB | Precisión AFIB | Especificidad N | Exactitud | Soportes de referencia |
| --- | --- | --- | --- | --- | --- | --- |
| 10 s | 0,9224 | 91,85 % | 81,58 % | 97,25 % | 96,62 % | AFIB: 135; AFL: 30; MIXED: 127; N: 1019; P: 125; SVTA: 4 |
| 8 s | 0,9169 | 90,70 % | 80,83 % | 97,10 % | 96,34 % | AFIB: 172; AFL: 38; MIXED: 155; N: 1275; P: 155; SVTA: 5 |
| 7 s | 0,9180 | 88,48 % | 82,84 % | 97,59 % | 96,53 % | AFIB: 191; AFL: 43; MIXED: 183; N: 1454; P: 179; SVTA: 6 |
| 5 s | 0,9229 | 90,11 % | 83,11 % | 97,55 % | 96,68 % | AFIB: 273; AFL: 59; MIXED: 247; N: 2043; P: 251; SVTA: 7 |
| 2 s | 0,9143 | 89,32 % | 81,02 % | 97,23 % | 96,31 % | AFIB: 674; AFL: 147; MIXED: 619; N: 5099; P: 626; SVTA: 19 |
| 1 s | 0,9128 | 89,09 % | 80,71 % | 97,19 % | 96,24 % | AFIB: 1348; AFL: 293; MIXED: 1235; N: 10204; P: 1251; SVTA: 37 |

Solo puntúan ventanas íntegramente N o AFIB. Mixtas, NOD, AFL, VT, P y desconocidas no se convierten en N. El salto cambia cantidad y composición de ventanas; los errores absolutos no se comparan sin soportes. Una disminución de macro-F1 de 0,01 equivale a un punto porcentual en escala 0–100, no a un 1 % más de episodios omitidos ni a una pérdida clínicamente trivial.

## Tiempo común y rachas falsas

| Salto | Puntos comunes | Cobertura | Puntos N | AFIB durante N | Carga N | Rachas / hora N | Oscilaciones N↔AFIB |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 10 s | 14448 | 99,39 % | 10605 | 314 | 2,96 % | 8,826 | 158 |
| 8 s | 14448 | 99,39 % | 10605 | 329 | 3,10 % | 11,202 | 187 |
| 7 s | 14448 | 99,39 % | 10605 | 280 | 2,64 % | 11,202 | 199 |
| 5 s | 14448 | 99,39 % | 10605 | 275 | 2,59 % | 13,579 | 224 |
| 2 s | 14448 | 99,38 % | 10605 | 312 | 2,94 % | 23,083 | 464 |
| 1 s | 14448 | 99,38 % | 10605 | 313 | 2,95 % | 35,983 | 644 |

| Salto | Puntos AFIB | AFIB con N | AFIB sin salida | AFIB con N o sin salida | Sin salida, todas referencias |
| --- | --- | --- | --- | --- | --- |
| 10 s | 1705 | 257 | 10 | 267 | 88 |
| 8 s | 1705 | 283 | 10 | 293 | 88 |
| 7 s | 1705 | 281 | 10 | 291 | 88 |
| 5 s | 1705 | 267 | 10 | 277 | 88 |
| 2 s | 1705 | 272 | 10 | 282 | 90 |
| 1 s | 1705 | 274 | 10 | 284 | 90 |

Son puntos enteros del reloj original sobre una rejilla común de 1 s, no integración temporal exacta. Una racha falsa agrupa puntos consecutivos con referencia N y estado AFIB; no es una alarma audible real. Calentamiento, EOF, fallos y ausencia de respuesta conservan su efecto sobre cobertura.

## Episodios completos, activaciones y cobertura

La métrica histórica cuenta nuevas activaciones y puede incluir una reactivación tras un falso N dentro de un episodio ya positivo. **No es sensibilidad por episodio.** Los positivos anteriores al inicio no reciben retraso cero ni se consideran detección anticipada correcta. Se separan: activación histórica, alguna respuesta AFIB válida con soporte solapado y disponible dentro del episodio, y cobertura temporal AFIB.

| Salto | Episodios | Nueva activación | Sin nueva | Positivo previo | Alguna respuesta AFIB válida | Tardíos | Censura final |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 10 s | 45 | 14 | 31 | 31 | 30 | 2 | 1 |
| 8 s | 45 | 19 | 26 | 26 | 31 | 4 | 1 |
| 7 s | 45 | 20 | 25 | 27 | 31 | 6 | 1 |
| 5 s | 45 | 18 | 27 | 27 | 32 | 6 | 1 |
| 2 s | 45 | 21 | 24 | 25 | 34 | 6 | 1 |
| 1 s | 45 | 22 | 23 | 23 | 35 | 10 | 1 |

| Salto | Inicios observados sin positivo previo | Con respuesta oportuna | Sin respuesta oportuna | Retrasos n | p50 simulado (s) | p95 simulado (s) | Máximo (s) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 10 s | 13 | 3 | 10 | 3 | 9,527 | 11,917 | 12,183 |
| 8 s | 18 | 9 | 9 | 9 | 5,521 | 13,681 | 15,438 |
| 7 s | 17 | 7 | 10 | 7 | 4,108 | 12,573 | 13,587 |
| 5 s | 17 | 7 | 10 | 7 | 5,111 | 7,890 | 8,185 |
| 2 s | 19 | 10 | 9 | 10 | 6,184 | 11,172 | 12,588 |
| 1 s | 21 | 12 | 9 | 12 | 4,336 | 10,857 | 12,588 |

Las distribuciones de retraso condicionan a respuestas oportunas; las ausencias y el denominador aparecen al lado. La cohorte sin positivo previo puede cambiar entre políticas: no equivale a una comparación emparejada. No se excluyen episodios cortos, transiciones con otros ritmos, iniciales o censurados del inventario global; las cohortes de retraso aplican sus condiciones explícitas.

«Alguna respuesta AFIB válida» tampoco es sensibilidad clínica por episodio: admite respuestas persistentes y solo exige soporte solapado y disponibilidad dentro del episodio. No implica cobertura completa. Por ejemplo, en 217:342271:345943, 10/10 entrega AFIB a los 9,527 s, después del último punto entero pero antes de finalizar el episodio: hay respuesta y 0/10 puntos temporales positivos. En 217:316518:321324, 10/1 entrega AFIB a los 1,063 s, pero la nueva activación histórica ocurre a los 8,042 s tras volver a N; son medidas distintas.

### Inventario de todos los episodios de validation

| Episodio | Condición | 10 s | 8 s | 7 s | 5 s | 2 s | 1 s |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 203 · 0.0–46.4 s | inicio no observado/desconocido | 10,200 s; previo=no; salida=sí; AFIB=36/46; N=0; s/s=10 | 10,200 s; previo=no; salida=sí; AFIB=36/46; N=0; s/s=10 | 10,200 s; previo=no; salida=sí; AFIB=36/46; N=0; s/s=10 | 10,200 s; previo=no; salida=sí; AFIB=36/46; N=0; s/s=10 | 10,200 s; previo=no; salida=sí; AFIB=36/46; N=0; s/s=10 | 10,200 s; previo=no; salida=sí; AFIB=36/46; N=0; s/s=10 |
| 203 · 47.7–91.8 s | inicio observado | sin nueva; previo=sí; salida=sí; AFIB=44/44; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=44/44; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=44/44; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=44/44; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=44/44; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=44/44; N=0; s/s=0 |
| 203 · 93.3–105.1 s | inicio observado | sin nueva; previo=sí; salida=sí; AFIB=12/12; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=12/12; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=12/12; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=12/12; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=12/12; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=12/12; N=0; s/s=0 |
| 203 · 106.4–268.9 s | inicio observado | sin nueva; previo=sí; salida=sí; AFIB=162/162; N=0; s/s=0 | 15,871 s; previo=sí; salida=sí; AFIB=146/162; N=16; s/s=0 | 15,871 s; previo=sí; salida=sí; AFIB=155/162; N=7; s/s=0 | 13,872 s; previo=sí; salida=sí; AFIB=152/162; N=10; s/s=0 | 9,870 s; previo=sí; salida=sí; AFIB=156/162; N=6; s/s=0 | 9,870 s; previo=sí; salida=sí; AFIB=156/162; N=6; s/s=0 |
| 203 · 270.3–301.5 s | inicio observado | sin nueva; previo=sí; salida=sí; AFIB=31/31; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=31/31; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=31/31; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=31/31; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=31/31; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=31/31; N=0; s/s=0 |
| 203 · 303.0–303.6 s | inicio observado | sin nueva; previo=sí; salida=no; AFIB=1/1; N=0; s/s=0 | sin nueva; previo=sí; salida=no; AFIB=1/1; N=0; s/s=0 | sin nueva; previo=sí; salida=no; AFIB=1/1; N=0; s/s=0 | sin nueva; previo=sí; salida=no; AFIB=1/1; N=0; s/s=0 | sin nueva; previo=sí; salida=no; AFIB=1/1; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=1/1; N=0; s/s=0 |
| 203 · 307.5–510.8 s | inicio observado | sin nueva; previo=sí; salida=sí; AFIB=203/203; N=0; s/s=0 | 158,705 s; previo=sí; salida=sí; AFIB=195/203; N=8; s/s=0 | 157,859 s; previo=sí; salida=sí; AFIB=196/203; N=7; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=203/203; N=0; s/s=0 | 152,708 s; previo=sí; salida=sí; AFIB=199/203; N=4; s/s=0 | 149,708 s; previo=sí; salida=sí; AFIB=201/203; N=2; s/s=0 |
| 203 · 512.1–641.2 s | inicio observado | 18,142 s; previo=sí; salida=sí; AFIB=79/129; N=50; s/s=0 | 10,143 s; previo=sí; salida=sí; AFIB=97/129; N=32; s/s=0 | 16,140 s; previo=sí; salida=sí; AFIB=94/129; N=35; s/s=0 | 13,141 s; previo=sí; salida=sí; AFIB=79/129; N=50; s/s=0 | 10,143 s; previo=sí; salida=sí; AFIB=87/129; N=42; s/s=0 | 10,143 s; previo=sí; salida=sí; AFIB=84/129; N=45; s/s=0 |
| 203 · 642.8–667.4 s | inicio observado | 17,447 s; previo=sí; salida=sí; AFIB=15/25; N=10; s/s=0 | 15,438 s; previo=no; salida=sí; AFIB=9/25; N=16; s/s=0 | 11,439 s; previo=sí; salida=sí; AFIB=18/25; N=7; s/s=0 | 12,439 s; previo=sí; salida=sí; AFIB=15/25; N=10; s/s=0 | 9,441 s; previo=no; salida=sí; AFIB=15/25; N=10; s/s=0 | 9,441 s; previo=no; salida=sí; AFIB=15/25; N=10; s/s=0 |
| 203 · 671.1–710.0 s | inicio observado | 29,100 s; previo=sí; salida=sí; AFIB=29/39; N=10; s/s=0 | 27,098 s; previo=sí; salida=sí; AFIB=23/39; N=16; s/s=0 | 25,098 s; previo=sí; salida=sí; AFIB=25/39; N=14; s/s=0 | 24,097 s; previo=sí; salida=sí; AFIB=29/39; N=10; s/s=0 | 9,098 s; previo=sí; salida=sí; AFIB=27/39; N=12; s/s=0 | 9,098 s; previo=sí; salida=sí; AFIB=26/39; N=13; s/s=0 |
| 203 · 711.2–741.3 s | inicio observado | 19,066 s; previo=sí; salida=sí; AFIB=20/30; N=10; s/s=0 | 19,066 s; previo=sí; salida=sí; AFIB=22/30; N=8; s/s=0 | 20,061 s; previo=sí; salida=sí; AFIB=23/30; N=7; s/s=0 | 14,062 s; previo=sí; salida=sí; AFIB=25/30; N=5; s/s=0 | 15,062 s; previo=sí; salida=sí; AFIB=24/30; N=6; s/s=0 | 10,063 s; previo=sí; salida=sí; AFIB=26/30; N=4; s/s=0 |
| 203 · 742.8–758.0 s | inicio observado | sin nueva; previo=sí; salida=sí; AFIB=15/15; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=15/15; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=15/15; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=15/15; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=15/15; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=15/15; N=0; s/s=0 |
| 203 · 1076.1–1125.9 s | inicio observado | sin nueva; previo=sí; salida=sí; AFIB=49/49; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=49/49; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=49/49; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=49/49; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=49/49; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=49/49; N=0; s/s=0 |
| 203 · 1127.0–1148.1 s | inicio observado | sin nueva; previo=sí; salida=sí; AFIB=21/21; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=21/21; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=21/21; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=21/21; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=21/21; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=21/21; N=0; s/s=0 |
| 203 · 1149.5–1152.8 s | inicio observado | sin nueva; previo=sí; salida=sí; AFIB=3/3; N=0; s/s=0 | sin nueva; previo=sí; salida=no; AFIB=3/3; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=3/3; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=3/3; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=3/3; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=3/3; N=0; s/s=0 |
| 203 · 1154.5–1202.6 s | inicio observado | sin nueva; previo=sí; salida=sí; AFIB=48/48; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=48/48; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=48/48; N=0; s/s=0 | 5,728 s; previo=sí; salida=sí; AFIB=43/48; N=5; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=48/48; N=0; s/s=0 | 1,728 s; previo=sí; salida=sí; AFIB=47/48; N=1; s/s=0 |
| 203 · 1204.0–1496.8 s | inicio observado | sin nueva; previo=sí; salida=sí; AFIB=293/293; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=293/293; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=291/293; N=2; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=292/293; N=1; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=291/293; N=2; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=290/293; N=3; s/s=0 |
| 203 · 1498.0–1605.4 s | inicio observado | 12,203 s; previo=sí; salida=sí; AFIB=87/107; N=20; s/s=0 | 8,203 s; previo=sí; salida=sí; AFIB=83/107; N=24; s/s=0 | 10,207 s; previo=no; salida=sí; AFIB=83/107; N=24; s/s=0 | 7,201 s; previo=no; salida=sí; AFIB=90/107; N=17; s/s=0 | 6,200 s; previo=no; salida=sí; AFIB=91/107; N=16; s/s=0 | 6,200 s; previo=no; salida=sí; AFIB=89/107; N=18; s/s=0 |
| 203 · 1607.8–1638.2 s | inicio observado | 22,434 s; previo=sí; salida=sí; AFIB=21/31; N=10; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=31/31; N=0; s/s=0 | 19,431 s; previo=sí; salida=sí; AFIB=24/31; N=7; s/s=0 | 17,435 s; previo=sí; salida=sí; AFIB=18/31; N=13; s/s=0 | 2,434 s; previo=sí; salida=sí; AFIB=21/31; N=10; s/s=0 | 2,434 s; previo=no; salida=sí; AFIB=20/31; N=11; s/s=0 |
| 203 · 1639.6–1696.1 s | inicio observado | 50,615 s; previo=sí; salida=sí; AFIB=47/57; N=10; s/s=0 | 10,612 s; previo=sí; salida=sí; AFIB=33/57; N=24; s/s=0 | 50,615 s; previo=sí; salida=sí; AFIB=43/57; N=14; s/s=0 | 0,618 s; previo=no; salida=sí; AFIB=41/57; N=16; s/s=0 | 4,625 s; previo=sí; salida=sí; AFIB=39/57; N=18; s/s=0 | 3,623 s; previo=sí; salida=sí; AFIB=39/57; N=18; s/s=0 |
| 203 · 1697.6–1805.6 s | inicio observado; censura final | 12,588 s; previo=sí; salida=sí; AFIB=68/108; N=40; s/s=0 | 16,591 s; previo=sí; salida=sí; AFIB=76/108; N=32; s/s=0 | 13,587 s; previo=no; salida=sí; AFIB=59/108; N=49; s/s=0 | 12,588 s; previo=sí; salida=sí; AFIB=73/108; N=35; s/s=0 | 12,588 s; previo=no; salida=sí; AFIB=59/108; N=49; s/s=0 | 12,588 s; previo=no; salida=sí; AFIB=62/108; N=46; s/s=0 |
| 217 · 186.7–188.8 s | inicio observado | sin nueva; previo=no; salida=no; AFIB=0/2; N=2; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/2; N=2; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/2; N=2; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/2; N=2; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/2; N=2; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/2; N=2; s/s=0 |
| 217 · 262.1–266.6 s | inicio observado | sin nueva; previo=no; salida=no; AFIB=0/4; N=4; s/s=0 | sin nueva; previo=sí; salida=no; AFIB=4/4; N=0; s/s=0 | sin nueva; previo=sí; salida=no; AFIB=0/4; N=4; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/4; N=4; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/4; N=4; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/4; N=4; s/s=0 |
| 217 · 437.7–440.9 s | inicio observado | sin nueva; previo=sí; salida=no; AFIB=3/3; N=0; s/s=0 | sin nueva; previo=sí; salida=no; AFIB=3/3; N=0; s/s=0 | sin nueva; previo=sí; salida=no; AFIB=3/3; N=0; s/s=0 | sin nueva; previo=sí; salida=no; AFIB=3/3; N=0; s/s=0 | sin nueva; previo=sí; salida=no; AFIB=1/3; N=2; s/s=0 | sin nueva; previo=sí; salida=no; AFIB=1/3; N=2; s/s=0 |
| 217 · 460.1–464.0 s | inicio observado | sin nueva; previo=no; salida=no; AFIB=0/4; N=4; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/4; N=4; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/4; N=4; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/4; N=4; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/4; N=4; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/4; N=4; s/s=0 |
| 217 · 476.4–478.9 s | inicio observado | sin nueva; previo=no; salida=no; AFIB=0/2; N=2; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/2; N=2; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/2; N=2; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/2; N=2; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/2; N=2; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/2; N=2; s/s=0 |
| 217 · 790.7–804.0 s | inicio observado | sin nueva; previo=sí; salida=sí; AFIB=13/13; N=0; s/s=0 | 11,562 s; previo=sí; salida=sí; AFIB=5/13; N=8; s/s=0 | 10,562 s; previo=sí; salida=sí; AFIB=6/13; N=7; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=13/13; N=0; s/s=0 | 5,589 s; previo=sí; salida=sí; AFIB=11/13; N=2; s/s=0 | 4,573 s; previo=sí; salida=sí; AFIB=11/13; N=2; s/s=0 |
| 217 · 807.3–820.3 s | inicio observado | sin nueva; previo=sí; salida=sí; AFIB=13/13; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=13/13; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=13/13; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=13/13; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=13/13; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=13/13; N=0; s/s=0 |
| 217 · 829.9–834.9 s | inicio observado | sin nueva; previo=sí; salida=no; AFIB=1/5; N=4; s/s=0 | 4,380 s; previo=no; salida=sí; AFIB=0/5; N=5; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/5; N=5; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/5; N=5; s/s=0 | 2,377 s; previo=no; salida=sí; AFIB=2/5; N=3; s/s=0 | 1,377 s; previo=no; salida=sí; AFIB=3/5; N=2; s/s=0 |
| 217 · 838.8–849.0 s | inicio observado | sin nueva; previo=no; salida=no; AFIB=0/10; N=10; s/s=0 | sin nueva; previo=sí; salida=no; AFIB=4/10; N=6; s/s=0 | sin nueva; previo=sí; salida=no; AFIB=5/10; N=5; s/s=0 | sin nueva; previo=sí; salida=no; AFIB=2/10; N=8; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/10; N=10; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/10; N=10; s/s=0 |
| 217 · 853.6–859.3 s | inicio observado | sin nueva; previo=no; salida=no; AFIB=0/6; N=6; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/6; N=6; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/6; N=6; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/6; N=6; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/6; N=6; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/6; N=6; s/s=0 |
| 217 · 879.2–892.6 s | inicio observado | 1,063 s; previo=no; salida=sí; AFIB=12/13; N=1; s/s=0 | 11,044 s; previo=no; salida=sí; AFIB=2/13; N=11; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/13; N=13; s/s=0 | 1,063 s; previo=no; salida=sí; AFIB=7/13; N=6; s/s=0 | 1,063 s; previo=no; salida=sí; AFIB=6/13; N=7; s/s=0 | 8,042 s; previo=no; salida=sí; AFIB=7/13; N=6; s/s=0 |
| 217 · 907.1–918.4 s | inicio observado | sin nueva; previo=no; salida=no; AFIB=0/11; N=11; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/11; N=11; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/11; N=11; s/s=0 | 8,185 s; previo=no; salida=sí; AFIB=3/11; N=8; s/s=0 | 9,179 s; previo=no; salida=sí; AFIB=2/11; N=9; s/s=0 | 8,185 s; previo=no; salida=sí; AFIB=3/11; N=8; s/s=0 |
| 217 · 924.7–948.2 s | inicio observado | sin nueva; previo=sí; salida=sí; AFIB=24/24; N=0; s/s=0 | 5,521 s; previo=no; salida=sí; AFIB=16/24; N=8; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=24/24; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=21/24; N=3; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=22/24; N=2; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=21/24; N=3; s/s=0 |
| 217 · 950.8–961.0 s | inicio observado | 9,527 s; previo=no; salida=sí; AFIB=0/10; N=10; s/s=0 | 3,501 s; previo=no; salida=sí; AFIB=6/10; N=4; s/s=0 | 4,502 s; previo=no; salida=sí; AFIB=5/10; N=5; s/s=0 | 4,502 s; previo=no; salida=sí; AFIB=5/10; N=5; s/s=0 | 3,501 s; previo=no; salida=sí; AFIB=4/10; N=6; s/s=0 | 3,501 s; previo=no; salida=sí; AFIB=5/10; N=5; s/s=0 |
| 217 · 965.5–972.1 s | inicio observado | sin nueva; previo=sí; salida=sí; AFIB=7/7; N=0; s/s=0 | 4,786 s; previo=no; salida=sí; AFIB=2/7; N=5; s/s=0 | 3,788 s; previo=no; salida=sí; AFIB=3/7; N=4; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=7/7; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=7/7; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=7/7; N=0; s/s=0 |
| 217 · 974.6–1024.3 s | inicio observado | sin nueva; previo=sí; salida=sí; AFIB=50/50; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=50/50; N=0; s/s=0 | 15,614 s; previo=sí; salida=sí; AFIB=43/50; N=7; s/s=0 | 35,647 s; previo=sí; salida=sí; AFIB=45/50; N=5; s/s=0 | 9,626 s; previo=sí; salida=sí; AFIB=48/50; N=2; s/s=0 | 9,626 s; previo=sí; salida=sí; AFIB=44/50; N=6; s/s=0 |
| 217 · 1030.2–1047.1 s | inicio observado | 10,111 s; previo=sí; salida=sí; AFIB=7/17; N=10; s/s=0 | 4,109 s; previo=no; salida=sí; AFIB=13/17; N=4; s/s=0 | 2,105 s; previo=no; salida=sí; AFIB=14/17; N=3; s/s=0 | 5,111 s; previo=no; salida=sí; AFIB=10/17; N=7; s/s=0 | 2,105 s; previo=sí; salida=sí; AFIB=8/17; N=9; s/s=0 | 2,105 s; previo=no; salida=sí; AFIB=8/17; N=9; s/s=0 |
| 217 · 1050.3–1054.0 s | inicio observado | sin nueva; previo=no; salida=no; AFIB=0/4; N=4; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/4; N=4; s/s=0 | 2,941 s; previo=no; salida=sí; AFIB=1/4; N=3; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/4; N=4; s/s=0 | 1,937 s; previo=no; salida=sí; AFIB=2/4; N=2; s/s=0 | 1,937 s; previo=no; salida=sí; AFIB=2/4; N=2; s/s=0 |
| 217 · 1058.1–1074.1 s | inicio observado | 12,183 s; previo=no; salida=sí; AFIB=4/16; N=12; s/s=0 | 8,166 s; previo=no; salida=sí; AFIB=8/16; N=8; s/s=0 | 9,174 s; previo=sí; salida=sí; AFIB=9/16; N=7; s/s=0 | 7,177 s; previo=no; salida=sí; AFIB=9/16; N=7; s/s=0 | 6,168 s; previo=no; salida=sí; AFIB=8/16; N=8; s/s=0 | 5,172 s; previo=no; salida=sí; AFIB=8/16; N=8; s/s=0 |
| 217 · 1086.3–1088.6 s | inicio observado | sin nueva; previo=sí; salida=no; AFIB=2/2; N=0; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/2; N=2; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/2; N=2; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/2; N=2; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/2; N=2; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/2; N=2; s/s=0 |
| 217 · 1091.2–1098.6 s | inicio observado | sin nueva; previo=sí; salida=no; AFIB=7/7; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=7/7; N=0; s/s=0 | 4,108 s; previo=no; salida=sí; AFIB=3/7; N=4; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=7/7; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=7/7; N=0; s/s=0 | sin nueva; previo=sí; salida=sí; AFIB=7/7; N=0; s/s=0 |
| 217 · 1199.8–1203.0 s | inicio observado | sin nueva; previo=no; salida=no; AFIB=0/4; N=4; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/4; N=4; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/4; N=4; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/4; N=4; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/4; N=4; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/4; N=4; s/s=0 |
| 217 · 1272.0–1275.9 s | inicio observado | sin nueva; previo=no; salida=no; AFIB=0/3; N=3; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/3; N=3; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/3; N=3; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/3; N=3; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/3; N=3; s/s=0 | sin nueva; previo=no; salida=no; AFIB=0/3; N=3; s/s=0 |
| 217 · 1344.4–1365.3 s | inicio observado | 15,860 s; previo=sí; salida=sí; AFIB=11/21; N=10; s/s=0 | 9,833 s; previo=no; salida=sí; AFIB=11/21; N=10; s/s=0 | 9,833 s; previo=sí; salida=sí; AFIB=14/21; N=7; s/s=0 | 10,833 s; previo=sí; salida=sí; AFIB=11/21; N=10; s/s=0 | 7,831 s; previo=no; salida=sí; AFIB=13/21; N=8; s/s=0 | 6,835 s; previo=no; salida=sí; AFIB=14/21; N=7; s/s=0 |

Cada celda conserva retraso histórico simulado, estado previo, alguna salida válida y puntos de la rejilla AFIB/N/sin salida. Si el episodio carece de puntos de rejilla, la proporción temporal es indefinida, no cero.

## Coste heredado y simulación operativa

| Salto | Frecuencia lógica | Servicio n | p50 heredado (ms) | p95 heredado (ms) | Suma reutilizada (s) | Máx. pendientes | Espera p95 simulada (s) | Estados simulados |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 10 s | 6/min | 1440 | 240,302 | 265,921 | 350,204 | 0 | 0,000 | DELIVERED: 1440 |
| 8 s | 7,5/min | 1800 | 239,270 | 266,813 | 436,883 | 0 | 0,000 | DELIVERED: 1800 |
| 7 s | 8,571/min | 2056 | 239,381 | 267,110 | 499,504 | 0 | 0,000 | DELIVERED: 2056 |
| 5 s | 12/min | 2880 | 239,799 | 264,730 | 698,833 | 0 | 0,000 | DELIVERED: 2880 |
| 2 s | 30/min | 7184 | 239,432 | 265,835 | 1742,371 | 0 | 0,000 | DELIVERED: 7183; UNAVAILABLE: 1 |
| 1 s | 60/min | 14368 | 239,374 | 265,803 | 3483,037 | 0 | 0,000 | DELIVERED: 14366; UNAVAILABLE: 2 |

No se atribuyen estas sumas a CPU nueva medida ni a seis campañas ejecutadas. El servicio heredado incluye la sobrecarga de guardas y diario de E4-A; su continuación técnica modificó la espera SQLite y mantuvo dos fallos. La pausa de reparación no se simula como funcionamiento clínico continuo. Descartes, timeout, sesiones terminadas y respuestas tardías permanecen en los datos, sin ampliar límites para favorecer una política.

## Resultados por participante

| Grupo | Registros | Salto | Puntuadas | [[TN,FP],[FN,TP]] | Macro-F1 binaria | Cobertura | AFIB/N | Rachas/h N | N o sin salida/AFIB |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| mitdb_subject_108 | 108 | 10 s | 179 | [[174, 5], [0, 0]] | — (una clase o ninguna) | 99,39 % | 50/1805 | 7,978 | 0/0 |
| mitdb_subject_108 | 108 | 8 s | 224 | [[219, 5], [0, 0]] | — (una clase o ninguna) | 99,39 % | 40/1805 | 9,972 | 0/0 |
| mitdb_subject_108 | 108 | 7 s | 256 | [[252, 4], [0, 0]] | — (una clase o ninguna) | 99,39 % | 28/1805 | 7,978 | 0/0 |
| mitdb_subject_108 | 108 | 5 s | 359 | [[353, 6], [0, 0]] | — (una clase o ninguna) | 99,39 % | 30/1805 | 11,967 | 0/0 |
| mitdb_subject_108 | 108 | 2 s | 897 | [[880, 17], [0, 0]] | — (una clase o ninguna) | 99,39 % | 33/1805 | 19,945 | 0/0 |
| mitdb_subject_108 | 108 | 1 s | 1795 | [[1758, 37], [0, 0]] | — (una clase o ninguna) | 99,39 % | 37/1805 | 33,906 | 0/0 |
| mitdb_subject_116 | 116 | 10 s | 179 | [[173, 6], [0, 0]] | — (una clase o ninguna) | 99,39 % | 60/1805 | 9,972 | 0/0 |
| mitdb_subject_116 | 116 | 8 s | 224 | [[212, 12], [0, 0]] | — (una clase o ninguna) | 99,39 % | 96/1805 | 17,950 | 0/0 |
| mitdb_subject_116 | 116 | 7 s | 256 | [[248, 8], [0, 0]] | — (una clase o ninguna) | 99,39 % | 56/1805 | 11,967 | 0/0 |
| mitdb_subject_116 | 116 | 5 s | 359 | [[346, 13], [0, 0]] | — (una clase o ninguna) | 99,39 % | 65/1805 | 17,950 | 0/0 |
| mitdb_subject_116 | 116 | 2 s | 896 | [[854, 42], [0, 0]] | — (una clase o ninguna) | 99,28 % | 84/1805 | 37,895 | 0/0 |
| mitdb_subject_116 | 116 | 1 s | 1793 | [[1709, 84], [0, 0]] | — (una clase o ninguna) | 99,28 % | 84/1805 | 73,795 | 0/0 |
| mitdb_subject_118 | 118 | 10 s | 179 | [[179, 0], [0, 0]] | — (una clase o ninguna) | 99,39 % | 0/1805 | 0,000 | 0/0 |
| mitdb_subject_118 | 118 | 8 s | 224 | [[223, 1], [0, 0]] | — (una clase o ninguna) | 99,39 % | 8/1805 | 1,994 | 0/0 |
| mitdb_subject_118 | 118 | 7 s | 256 | [[255, 1], [0, 0]] | — (una clase o ninguna) | 99,39 % | 7/1805 | 1,994 | 0/0 |
| mitdb_subject_118 | 118 | 5 s | 359 | [[358, 1], [0, 0]] | — (una clase o ninguna) | 99,39 % | 5/1805 | 1,994 | 0/0 |
| mitdb_subject_118 | 118 | 2 s | 897 | [[894, 3], [0, 0]] | — (una clase o ninguna) | 99,39 % | 6/1805 | 1,994 | 0/0 |
| mitdb_subject_118 | 118 | 1 s | 1795 | [[1790, 5], [0, 0]] | — (una clase o ninguna) | 99,39 % | 5/1805 | 1,994 | 0/0 |
| mitdb_subject_203 | 203 | 10 s | 126 | [[0, 0], [11, 115]] | — (una clase o ninguna) | 99,39 % | 0/0 | — | 170/1454 |
| mitdb_subject_203 | 203 | 8 s | 159 | [[0, 0], [14, 145]] | — (una clase o ninguna) | 99,39 % | 0/0 | — | 186/1454 |
| mitdb_subject_203 | 203 | 7 s | 179 | [[0, 0], [18, 161]] | — (una clase o ninguna) | 99,39 % | 0/0 | — | 183/1454 |
| mitdb_subject_203 | 203 | 5 s | 255 | [[0, 0], [24, 231]] | — (una clase o ninguna) | 99,39 % | 0/0 | — | 182/1454 |
| mitdb_subject_203 | 203 | 2 s | 630 | [[0, 0], [65, 565]] | — (una clase o ninguna) | 99,39 % | 0/0 | — | 185/1454 |
| mitdb_subject_203 | 203 | 1 s | 1260 | [[0, 0], [128, 1132]] | — (una clase o ninguna) | 99,39 % | 0/0 | — | 187/1454 |
| mitdb_subject_209 | 209 | 10 s | 161 | [[161, 0], [0, 0]] | — (una clase o ninguna) | 99,39 % | 29/1704 | 6,338 | 0/0 |
| mitdb_subject_209 | 209 | 8 s | 201 | [[200, 1], [0, 0]] | — (una clase o ninguna) | 99,39 % | 40/1704 | 14,789 | 0/0 |
| mitdb_subject_209 | 209 | 7 s | 227 | [[224, 3], [0, 0]] | — (una clase o ninguna) | 99,39 % | 56/1704 | 16,901 | 0/0 |
| mitdb_subject_209 | 209 | 5 s | 323 | [[322, 1], [0, 0]] | — (una clase o ninguna) | 99,39 % | 30/1704 | 12,676 | 0/0 |
| mitdb_subject_209 | 209 | 2 s | 800 | [[795, 5], [0, 0]] | — (una clase o ninguna) | 99,39 % | 36/1704 | 16,901 | 0/0 |
| mitdb_subject_209 | 209 | 1 s | 1603 | [[1589, 14], [0, 0]] | — (una clase o ninguna) | 99,39 % | 34/1704 | 21,127 | 0/0 |
| mitdb_subject_212 | 212 | 10 s | 179 | [[179, 0], [0, 0]] | — (una clase o ninguna) | 99,39 % | 0/1805 | 0,000 | 0/0 |
| mitdb_subject_212 | 212 | 8 s | 224 | [[224, 0], [0, 0]] | — (una clase o ninguna) | 99,39 % | 0/1805 | 0,000 | 0/0 |
| mitdb_subject_212 | 212 | 7 s | 256 | [[256, 0], [0, 0]] | — (una clase o ninguna) | 99,39 % | 0/1805 | 0,000 | 0/0 |
| mitdb_subject_212 | 212 | 5 s | 359 | [[359, 0], [0, 0]] | — (una clase o ninguna) | 99,39 % | 0/1805 | 0,000 | 0/0 |
| mitdb_subject_212 | 212 | 2 s | 897 | [[897, 0], [0, 0]] | — (una clase o ninguna) | 99,39 % | 0/1805 | 0,000 | 0/0 |
| mitdb_subject_212 | 212 | 1 s | 1795 | [[1795, 0], [0, 0]] | — (una clase o ninguna) | 99,39 % | 0/1805 | 0,000 | 0/0 |
| mitdb_subject_217 | 217 | 10 s | 9 | [[0, 0], [0, 9]] | — (una clase o ninguna) | 99,39 % | 0/0 | — | 97/251 |
| mitdb_subject_217 | 217 | 8 s | 13 | [[0, 0], [2, 11]] | — (una clase o ninguna) | 99,39 % | 0/0 | — | 107/251 |
| mitdb_subject_217 | 217 | 7 s | 12 | [[0, 0], [4, 8]] | — (una clase o ninguna) | 99,39 % | 0/0 | — | 108/251 |
| mitdb_subject_217 | 217 | 5 s | 18 | [[0, 0], [3, 15]] | — (una clase o ninguna) | 99,39 % | 0/0 | — | 95/251 |
| mitdb_subject_217 | 217 | 2 s | 44 | [[0, 0], [7, 37]] | — (una clase o ninguna) | 99,39 % | 0/0 | — | 97/251 |
| mitdb_subject_217 | 217 | 1 s | 88 | [[0, 0], [19, 69]] | — (una clase o ninguna) | 99,39 % | 0/0 | — | 97/251 |
| mitdb_subject_233 | 233 | 10 s | 142 | [[125, 17], [0, 0]] | — (una clase o ninguna) | 99,39 % | 175/1681 | 29,982 | 0/0 |
| mitdb_subject_233 | 233 | 8 s | 178 | [[160, 18], [0, 0]] | — (una clase o ninguna) | 99,39 % | 145/1681 | 23,557 | 0/0 |
| mitdb_subject_233 | 233 | 7 s | 203 | [[184, 19], [0, 0]] | — (una clase o ninguna) | 99,39 % | 133/1681 | 29,982 | 0/0 |
| mitdb_subject_233 | 233 | 5 s | 284 | [[255, 29], [0, 0]] | — (una clase o ninguna) | 99,39 % | 145/1681 | 38,548 | 0/0 |
| mitdb_subject_233 | 233 | 2 s | 711 | [[637, 74], [0, 0]] | — (una clase o ninguna) | 99,39 % | 153/1681 | 64,247 | 0/0 |
| mitdb_subject_233 | 233 | 1 s | 1421 | [[1274, 147], [0, 0]] | — (una clase o ninguna) | 99,39 % | 153/1681 | 87,805 | 0/0 |

No se presenta macro-F1 como comparación binaria si solo existe una clase puntuada. Los soportes y matrices se conservan. AFIB se concentra en dos participantes; aumentar el número de ventanas no aumenta el número de personas ni permite una inferencia clínica independiente.

## Train diagnóstico: 201/202 y controles

| Registro | Grupo | Salto | Previstas | Referencias | [[TN,FP],[FN,TP]] | Nuevas activaciones | Episodios |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 100 | mitdb_subject_100 | 10 s | 4 | N: 4 | [[4, 0], [0, 0]] | 0 | 0 |
| 210 | mitdb_subject_210 | 10 s | 4 | AFIB: 4 | [[0, 0], [0, 4]] | 1 | 1 |
| 201 | mitdb_subject_201_202 | 10 s | 10 | AFIB: 3; MIXED: 3; N: 4 | [[4, 0], [0, 3]] | 1 | 1 |
| 202 | mitdb_subject_201_202 | 10 s | 5 | MIXED: 2; N: 3 | [[1, 2], [0, 0]] | 0 | 1 |
| 100 | mitdb_subject_100 | 8 s | 4 | N: 4 | [[4, 0], [0, 0]] | 0 | 0 |
| 210 | mitdb_subject_210 | 8 s | 4 | AFIB: 4 | [[0, 0], [0, 4]] | 1 | 1 |
| 201 | mitdb_subject_201_202 | 8 s | 11 | AFIB: 4; MIXED: 3; N: 4 | [[4, 0], [0, 4]] | 1 | 1 |
| 202 | mitdb_subject_201_202 | 8 s | 6 | AFIB: 1; MIXED: 2; N: 3 | [[2, 1], [0, 1]] | 1 | 1 |
| 100 | mitdb_subject_100 | 7 s | 4 | N: 4 | [[4, 0], [0, 0]] | 0 | 0 |
| 210 | mitdb_subject_210 | 7 s | 5 | AFIB: 5 | [[0, 0], [0, 5]] | 1 | 1 |
| 201 | mitdb_subject_201_202 | 7 s | 13 | AFIB: 4; MIXED: 4; N: 5 | [[5, 0], [0, 4]] | 1 | 1 |
| 202 | mitdb_subject_201_202 | 7 s | 7 | MIXED: 4; N: 3 | [[2, 1], [0, 0]] | 1 | 1 |
| 100 | mitdb_subject_100 | 5 s | 7 | N: 7 | [[7, 0], [0, 0]] | 0 | 0 |
| 210 | mitdb_subject_210 | 5 s | 7 | AFIB: 7 | [[0, 0], [0, 7]] | 1 | 1 |
| 201 | mitdb_subject_201_202 | 5 s | 19 | AFIB: 5; MIXED: 6; N: 8 | [[8, 0], [0, 5]] | 1 | 1 |
| 202 | mitdb_subject_201_202 | 5 s | 10 | AFIB: 1; MIXED: 4; N: 5 | [[2, 3], [0, 1]] | 0 | 1 |
| 100 | mitdb_subject_100 | 2 s | 16 | N: 16 | [[16, 0], [0, 0]] | 0 | 0 |
| 210 | mitdb_subject_210 | 2 s | 16 | AFIB: 16 | [[0, 0], [0, 16]] | 1 | 1 |
| 201 | mitdb_subject_201_202 | 2 s | 46 | AFIB: 14; MIXED: 14; N: 18 | [[18, 0], [0, 14]] | 1 | 1 |
| 202 | mitdb_subject_201_202 | 2 s | 23 | AFIB: 2; MIXED: 10; N: 11 | [[5, 6], [0, 2]] | 0 | 1 |
| 100 | mitdb_subject_100 | 1 s | 31 | N: 31 | [[31, 0], [0, 0]] | 0 | 0 |
| 210 | mitdb_subject_210 | 1 s | 31 | AFIB: 31 | [[0, 0], [0, 31]] | 1 | 1 |
| 201 | mitdb_subject_201_202 | 1 s | 91 | AFIB: 27; MIXED: 29; N: 35 | [[35, 0], [0, 27]] | 1 | 1 |
| 202 | mitdb_subject_201_202 | 1 s | 46 | AFIB: 5; MIXED: 20; N: 21 | [[9, 12], [0, 5]] | 0 | 1 |

201 contiene N→AFIB→NOD→N; 202 contiene N→AFIB→N. Comparten participante y no seleccionan la política. Los controles 100/210 y los alcances E2 permanecen intactos. Las figuras muestran errores y ausencia de salida; no convierten NOD en recuperación N ni el caso AFIB inicialmente presente en un inicio observado.

## Diferencias y frontera de compromisos

El bloque siguiente procede del cálculo descriptivo congelado para A2, sin sumar métricas con pesos. Una opción no dominada no es un ganador clínico ni una recomendación de activación.

### Diferencias absolutas frente a 10/10

| Medida / unidad de diferencia | Referencia 10 s | Δ 8 s | Δ 7 s | Δ 5 s | Δ 2 s | Δ 1 s |
| --- | --- | --- | --- | --- | --- | --- |
| Macro-F1 (pp) | 92,241 | -0,549 | -0,440 | +0,045 | -0,808 | -0,963 |
| Sensibilidad AFIB (pp) | 91,852 | -1,154 | -3,370 | -1,742 | -2,534 | -2,757 |
| Precisión AFIB (pp) | 81,579 | -0,750 | +1,264 | +1,529 | -0,556 | -0,867 |
| Especificidad (pp) | 97,252 | -0,154 | +0,341 | +0,300 | -0,018 | -0,065 |
| Cobertura elegible (pp) | 100,000 | +0,000 | +0,000 | +0,000 | -0,017 | -0,017 |
| Cobertura temporal (pp) | 99,391 | +0,000 | +0,000 | +0,000 | -0,014 | -0,014 |
| Carga AFIB sobre N (pp) | 2,961 | +0,141 | -0,321 | -0,368 | -0,019 | -0,009 |
| Rachas falsas / hora N (rachas/h) | 8,826 | +2,376 | +2,376 | +4,752 | +14,257 | +27,157 |
| AFIB con N o sin salida (pp) | 15,660 | +1,525 | +1,408 | +0,587 | +0,880 | +0,997 |
| Oportunidades lógicas (ventanas) | 1440 | +360,000 | +616,000 | +1440,000 | +5744,000 | +12928,000 |
| Suma de servicio heredado (s) | 350,204 | +86,679 | +149,300 | +348,629 | +1392,167 | +3132,833 |
| Servicio P95 heredado (ms) | 265,921 | +0,892 | +1,190 | -1,190 | -0,086 | -0,118 |
| Episodios sin respuesta AFIB válida (episodios) | 15 | -1,000 | -1,000 | -2,000 | -4,000 | -5,000 |
| Episodios con positivo previo (episodios) | 31 | -5,000 | -4,000 | -4,000 | -6,000 | -8,000 |
| Oscilaciones N↔AFIB (cambios) | 158 | +29,000 | +41,000 | +66,000 | +306,000 | +486,000 |

En medidas fraccionales, la referencia se expresa en escala 0–100 y las diferencias en puntos porcentuales (pp). El signo indica cambio, no beneficio: menos retraso o falsas rachas puede ser mejor, mientras que menos sensibilidad o cobertura puede ser peor.

### Diferencias relativas frente a 10/10

| Medida | 8 s | 7 s | 5 s | 2 s | 1 s |
| --- | --- | --- | --- | --- | --- |
| Macro-F1 | -0,59 % | -0,48 % | +0,05 % | -0,88 % | -1,04 % |
| Sensibilidad AFIB | -1,26 % | -3,67 % | -1,90 % | -2,76 % | -3,00 % |
| Precisión AFIB | -0,92 % | +1,55 % | +1,87 % | -0,68 % | -1,06 % |
| Especificidad | -0,16 % | +0,35 % | +0,31 % | -0,02 % | -0,07 % |
| Cobertura elegible | +0,00 % | +0,00 % | +0,00 % | -0,02 % | -0,02 % |
| Cobertura temporal | +0,00 % | +0,00 % | +0,00 % | -0,01 % | -0,01 % |
| Carga AFIB sobre N | +4,78 % | -10,83 % | -12,42 % | -0,64 % | -0,32 % |
| Rachas falsas / hora N | +26,92 % | +26,92 % | +53,85 % | +161,54 % | +307,69 % |
| AFIB con N o sin salida | +9,74 % | +8,99 % | +3,75 % | +5,62 % | +6,37 % |
| Oportunidades lógicas | +25,00 % | +42,78 % | +100,00 % | +398,89 % | +897,78 % |
| Suma de servicio heredado | +24,75 % | +42,63 % | +99,55 % | +397,53 % | +894,57 % |
| Servicio P95 heredado | +0,34 % | +0,45 % | -0,45 % | -0,03 % | -0,04 % |
| Episodios sin respuesta AFIB válida | -6,67 % | -6,67 % | -13,33 % | -26,67 % | -33,33 % |
| Episodios con positivo previo | -16,13 % | -12,90 % | -12,90 % | -19,35 % | -25,81 % |
| Oscilaciones N↔AFIB | +18,35 % | +25,95 % | +41,77 % | +193,67 % | +307,59 % |

Una diferencia relativa sin denominador válido se mantiene como «—»; no se sustituye por cero. Los porcentajes relativos no son puntos porcentuales ni cambios en episodios clínicos.

### Activaciones históricas emparejadas frente a 10/10

| Salto | Pares resueltos | Reducción p50 (s) | Reducción p95 (s) | Activaciones ganadas | Activaciones perdidas |
| --- | --- | --- | --- | --- | --- |
| 10 s | 13 | 0,000 | 0,000 | ninguna | ninguna |
| 8 s | 12 | 4,008 | 22,401 | 203:110710:183892, 203:38291:96818, 217:284647:289435, 217:298753:300578, 217:332903:341368, 217:347566:349947 | 203:578810:589753 |
| 7 s | 12 | 3,006 | 6,917 | 203:110710:183892, 203:38291:96818, 217:284647:289435, 217:347566:349947, 217:350868:368756, 217:378125:379457, 217:392818:395481 | 217:316518:321324 |
| 5 s | 13 | 5,003 | 23,015 | 203:38291:96818, 203:415623:432952, 217:326545:330618, 217:350868:368756 | ninguna |
| 2 s | 13 | 7,999 | 30,397 | 203:110710:183892, 203:38291:96818, 217:284647:289435, 217:298753:300578, 217:326545:330618, 217:350868:368756, 217:378125:379457 | ninguna |
| 1 s | 13 | 8,006 | 30,798 | 203:110710:183892, 203:38291:96818, 203:415623:432952, 217:284647:289435, 217:298753:300578, 217:326545:330618, 217:350868:368756, 217:378125:379457 | ninguna |

Reducción = retraso de 10/10 menos retraso de la candidata; un signo negativo indica más retraso. Esta comparación conserva la definición histórica de nueva activación y sus reactivaciones; no se renombra como sensibilidad ni sustituye la cohorte común sin positivo previo.

**Opciones no dominadas según las dimensiones prefijadas:** 10/10, 10/8, 10/7, 10/5, 10/2, 10/1. Las seis opciones permanecen en la frontera: este análisis no selecciona una única cadencia.

| Salto | Dominado por |
| --- | --- |
| 10 s | ninguna |
| 8 s | ninguna |
| 7 s | ninguna |
| 5 s | ninguna |
| 2 s | ninguna |
| 1 s | ninguna |

Regla aplicada: Unweighted componentwise order over fixed scalar metrics and every delay in the same observed-onset/no-prior-positive cohort across all six policies. Unresolved response orders after any finite delay; no fabricated delay value. Other episodes remain in all-episode descriptors and temporal metrics.

| Dimensión | Dirección preferida |
| --- | --- |
| macro_f1 | max |
| afib_recall | max |
| effective_eligible_coverage | max |
| temporal_coverage | max |
| positive_burden_n | min |
| false_alert_runs_per_hour_n | min |
| afib_negative_or_unavailable_fraction | min |
| episodes_without_any_valid_afib | min |
| logical_opportunities | min |

La comparación de retraso usa una cohorte común de 10 episodios con inicio observado y sin AFIB previa en ninguna política. Cada episodio es una dimensión independiente: una omisión se ordena como peor que una detección, sin fabricar un retraso numérico. No se escogen solo pares favorables.

**Los diez episodios pertenecen al mismo participante, registro 217.** No son diez personas ni una muestra representativa de los dos participantes con AFIB. Esta restricción impide generalizar sus retrasos; los 45 episodios permanecen en el análisis global.

Incluidos: `217:165653:167043`, `217:171505:172421`, `217:307295:309352`, `217:316518:321324`, `217:326545:330618`, `217:342271:345943`, `217:378125:379457`, `217:431944:433088`, `217:457931:459335`, `217:67227:67966`.

Fuera de esta cohorte de retraso: `203:109079:109293`, `203:110710:183892`, `203:14:16689`, `203:17156:33033`, `203:184354:230832`, `203:231406:240257`, `203:241610:255603`, `203:256022:266869`, `203:267422:272866`, `203:33602:37837`, `203:38291:96818`, `203:387405:405315`, `203:405731:413310`, `203:413805:415016`, `203:415623:432952`, `203:433425:538860`, `203:539292:577952`, `203:578810:589753`, `203:590265:610599`, `203:611153:650000`, `203:97315:108537`, `217:157556:158717`, `217:284647:289435`, `217:290618:295298`, `217:298753:300578`, `217:301963:305637`, `217:332903:341368`, `217:347566:349947`, `217:350868:368756`, `217:370854:376958`, `217:380915:386673`, `217:391074:391906`, `217:392818:395481`, `217:483993:491498`, `217:94358:95977`. Todos siguen presentes en los inventarios de episodios y cobertura anteriores.

### Motivo de exclusión de la cohorte común de retraso

| Episodio | Inicio no observado: políticas | AFIB previa: políticas |
| --- | --- | --- |
| 203:109079:109293 | ninguna | 10 s, 8 s, 7 s, 5 s, 2 s, 1 s |
| 203:110710:183892 | ninguna | 10 s, 8 s, 7 s, 5 s, 2 s, 1 s |
| 203:14:16689 | 10 s, 8 s, 7 s, 5 s, 2 s, 1 s | ninguna |
| 203:17156:33033 | ninguna | 10 s, 8 s, 7 s, 5 s, 2 s, 1 s |
| 203:184354:230832 | ninguna | 10 s, 8 s, 7 s, 5 s, 2 s, 1 s |
| 203:231406:240257 | ninguna | 10 s, 7 s, 5 s |
| 203:241610:255603 | ninguna | 10 s, 8 s, 7 s, 5 s, 2 s, 1 s |
| 203:256022:266869 | ninguna | 10 s, 8 s, 7 s, 5 s, 2 s, 1 s |
| 203:267422:272866 | ninguna | 10 s, 8 s, 7 s, 5 s, 2 s, 1 s |
| 203:33602:37837 | ninguna | 10 s, 8 s, 7 s, 5 s, 2 s, 1 s |
| 203:38291:96818 | ninguna | 10 s, 8 s, 7 s, 5 s, 2 s, 1 s |
| 203:387405:405315 | ninguna | 10 s, 8 s, 7 s, 5 s, 2 s, 1 s |
| 203:405731:413310 | ninguna | 10 s, 8 s, 7 s, 5 s, 2 s, 1 s |
| 203:413805:415016 | ninguna | 10 s, 8 s, 7 s, 5 s, 2 s, 1 s |
| 203:415623:432952 | ninguna | 10 s, 8 s, 7 s, 5 s, 2 s, 1 s |
| 203:433425:538860 | ninguna | 10 s, 8 s, 7 s, 5 s, 2 s, 1 s |
| 203:539292:577952 | ninguna | 10 s, 8 s |
| 203:578810:589753 | ninguna | 10 s, 8 s, 7 s, 5 s, 2 s |
| 203:590265:610599 | ninguna | 10 s, 8 s, 7 s, 2 s, 1 s |
| 203:611153:650000 | ninguna | 10 s, 8 s, 5 s |
| 203:97315:108537 | ninguna | 10 s, 8 s, 7 s, 5 s, 2 s, 1 s |
| 217:157556:158717 | ninguna | 10 s, 8 s, 7 s, 5 s, 2 s, 1 s |
| 217:284647:289435 | ninguna | 10 s, 8 s, 7 s, 5 s, 2 s, 1 s |
| 217:290618:295298 | ninguna | 10 s, 8 s, 7 s, 5 s, 2 s, 1 s |
| 217:298753:300578 | ninguna | 10 s |
| 217:301963:305637 | ninguna | 8 s, 7 s, 5 s |
| 217:332903:341368 | ninguna | 10 s, 7 s, 5 s, 2 s, 1 s |
| 217:347566:349947 | ninguna | 10 s, 5 s, 2 s, 1 s |
| 217:350868:368756 | ninguna | 10 s, 8 s, 7 s, 5 s, 2 s, 1 s |
| 217:370854:376958 | ninguna | 10 s, 2 s |
| 217:380915:386673 | ninguna | 7 s |
| 217:391074:391906 | ninguna | 10 s |
| 217:392818:395481 | ninguna | 10 s, 8 s, 5 s, 2 s, 1 s |
| 217:483993:491498 | ninguna | 10 s, 7 s, 5 s |
| 217:94358:95977 | ninguna | 8 s, 7 s |

La exclusión solo afecta a la comparación emparejada del retraso desde un inicio observado sin positivo previo en las seis políticas. No elimina el episodio de los resultados, de su cobertura temporal ni de la tabla completa; tampoco convierte una activación previa en acierto.

### Retrasos de cada episodio de la cohorte común

| Episodio | 10 s | 8 s | 7 s | 5 s | 2 s | 1 s |
| --- | --- | --- | --- | --- | --- | --- |
| 217:165653:167043 | sin respuesta oportuna | sin respuesta oportuna | sin respuesta oportuna | sin respuesta oportuna | sin respuesta oportuna | sin respuesta oportuna |
| 217:171505:172421 | sin respuesta oportuna | sin respuesta oportuna | sin respuesta oportuna | sin respuesta oportuna | sin respuesta oportuna | sin respuesta oportuna |
| 217:307295:309352 | sin respuesta oportuna | sin respuesta oportuna | sin respuesta oportuna | sin respuesta oportuna | sin respuesta oportuna | sin respuesta oportuna |
| 217:316518:321324 | 1,063 s | 11,044 s | sin respuesta oportuna | 1,063 s | 1,063 s | 1,063 s |
| 217:326545:330618 | sin respuesta oportuna | sin respuesta oportuna | sin respuesta oportuna | 8,185 s | 9,179 s | 8,185 s |
| 217:342271:345943 | 9,527 s | 3,501 s | 4,502 s | 4,502 s | 3,501 s | 3,501 s |
| 217:378125:379457 | sin respuesta oportuna | sin respuesta oportuna | 2,941 s | sin respuesta oportuna | 1,937 s | 1,937 s |
| 217:431944:433088 | sin respuesta oportuna | sin respuesta oportuna | sin respuesta oportuna | sin respuesta oportuna | sin respuesta oportuna | sin respuesta oportuna |
| 217:457931:459335 | sin respuesta oportuna | sin respuesta oportuna | sin respuesta oportuna | sin respuesta oportuna | sin respuesta oportuna | sin respuesta oportuna |
| 217:67227:67966 | sin respuesta oportuna | sin respuesta oportuna | sin respuesta oportuna | sin respuesta oportuna | sin respuesta oportuna | sin respuesta oportuna |

La regla conservadora histórica de E4-A no se cambia retrospectivamente. A2 pregunta qué ganancias y pérdidas conviene discutir con Roberto y Carlos; no impone márgenes clínicos, pesos arbitrarios ni deriva una pérdida aceptable de un objetivo académico de macro-F1. Validation reutilizada no acredita equivalencia, no inferioridad clínica, generalización a personas nuevas ni reducción de mortalidad.

## Compromisos concretos para discutir en tutoría

Lectura posterior de los resultados, sin alterar el plan ni seleccionar automáticamente una política:

- **10/5 es una candidata para discusión.** Frente a 10/10, macro-F1 pasa de 0,9224 a 0,9229 (+0,045 puntos porcentuales); precisión AFIB, de 81,58 % a 83,11 %. La carga positiva sobre N baja de 314 a 275 puntos de 10605 (−12,42 % relativo), y los episodios sin respuesta AFIB durante su duración bajan de 15 a 13 de 45. A cambio, sensibilidad de ventanas pasa de 91,85 % a 90,11 % (−1,742 pp); AFIB con N o sin salida sube de 267 a 277 puntos de 1705; las rachas falsas suben de 26 a 40 (+53,85 %, 8,826→13,579 por hora N). Duplica oportunidades lógicas y casi duplica la suma de servicio heredado. La pequeña subida de macro-F1 no demuestra mejora significativa ni aceptabilidad clínica.
- **10/7 reduce parte de la carga falsa con menor carga lógica que 10/5.** Respecto a 10/10, carga positiva sobre N baja 314→280, con +42,78 % de oportunidades. Sin embargo, sensibilidad baja a 88,48 %, AFIB con N/sin salida aumenta a 291 puntos y pierde la respuesta durante el episodio 217:316518:321324, que 10/10 sí tiene. Gana una respuesta en 217:378125:379457. No es una mejora uniforme.
- **10/8 añade menos oportunidades (+25 %), pero empeora varios indicadores.** Macro-F1 0,9169, sensibilidad 90,70 %, carga positiva sobre N 329 puntos y AFIB con N/sin salida 293 puntos. En 217:316518:321324 aumenta la demora de 1,063 a 11,044 s, aunque en 217:342271:345943 la reduce de 9,527 a 3,501 s. No debe suponerse que reducir el salto siempre reduce el retraso de cada episodio.
- **10/2 y 10/1 mantienen su papel de referencias densas.** Producen alguna respuesta AFIB en 34/45 y 35/45 episodios, pero las rachas falsas alcanzan 23,083 y 35,983 por hora N, frente a 8,826. Mantienen sensibilidad de ventanas inferior a 10/10. Más respuestas no equivalen a más episodios distintos ni a mejor cobertura temporal global.

En la cohorte común de diez episodios de 217, 10/5 conserva la demora de 1,063 s de 217:316518:321324, reduce 9,527→4,502 s en 217:342271:345943 y añade respuesta a los 8,185 s en 217:326545:330618. **Siete de los diez siguen sin respuesta durante el episodio** (ocho con 10/10). Las medianas calculadas solo sobre dos o tres respuestas no resumen a los diez.

La mejora temporal de 10/5 tampoco es uniforme entre participantes: los puntos AFIB con N/sin salida de 217 bajan 97→95 de 251, pero los de 203 suben 170→182 de 1454. Las seis opciones quedan no dominadas con los criterios fijados; la frontera sirve para exponer decisiones, no para demostrar equivalencia. No se cambia la conclusión conservadora de E4-A ni la aplicación 10/10.

## Un futuro contexto de 5/7/8 s sería otro experimento

La inspección estática de [OwnRhythmNet.forward](../../ml/src/rhythm/own_model.py) confirma que el contrato actual exige tensores finitos `float32` de forma `(B, 3600, 1)`, con `B ≥ 1`. En [own_preparation._finish](../../ml/src/rhythm/own_preparation.py), la rejilla debe tener exactamente 3600 muestras finitas y la salida normalizada es `(3600, 1)` en `float32`. Contextos de 5/7/8 s a 360 Hz tendrían 1800/2520/2880 muestras: son rechazados por el contrato actual. Esta conclusión procede de leer las guardas; no se cargaron pesos ni se ejecutaron nuevos forwards para comprobarla.

Probar duraciones menores requeriría un cambio explícito de arquitectura, preparación y contrato, sin estirar el reloj ni rellenar con señal inventada o futura. Aceptar una longitud distinta no garantiza rendimiento de pesos entrenados con 10 s. Transferencia, ajuste o reentrenamiento exigirían protocolo independiente, particiones, semillas y presupuesto. Para aislar contexto se mantendría un salto común: 5/5 frente a 10/10 cambiaría ambos factores. No se ejecutó ese estudio aquí.

## Figuras, reproducción y límites

| Figura local | Vectorial | Imagen |
| --- | --- | --- |
| Métricas de ventanas puras y denominadores | [SVG](../../artifacts/tfg/cadencias_intermedias_e4a2/01_metricas_ventana.svg) | [PNG](../../artifacts/tfg/cadencias_intermedias_e4a2/01_metricas_ventana.png) |
| Todos los episodios: nuevas activaciones, positivos previos y ausencias | [SVG](../../artifacts/tfg/cadencias_intermedias_e4a2/02_activaciones_episodios.svg) | [PNG](../../artifacts/tfg/cadencias_intermedias_e4a2/02_activaciones_episodios.png) |
| Cobertura AFIB de cada episodio sobre la rejilla común | [SVG](../../artifacts/tfg/cadencias_intermedias_e4a2/03_cobertura_episodios.svg) | [PNG](../../artifacts/tfg/cadencias_intermedias_e4a2/03_cobertura_episodios.png) |
| Carga falsa, cobertura y omisión temporal | [SVG](../../artifacts/tfg/cadencias_intermedias_e4a2/04_tiempo_comun.svg) | [PNG](../../artifacts/tfg/cadencias_intermedias_e4a2/04_tiempo_comun.png) |
| Servicio heredado, oportunidades y cola simulada | [SVG](../../artifacts/tfg/cadencias_intermedias_e4a2/05_coste_heredado_cola.svg) | [PNG](../../artifacts/tfg/cadencias_intermedias_e4a2/05_coste_heredado_cola.png) |
| Matrices N/AFIB con soportes distintos | [SVG](../../artifacts/tfg/cadencias_intermedias_e4a2/06_matrices_confusion.svg) | [PNG](../../artifacts/tfg/cadencias_intermedias_e4a2/06_matrices_confusion.png) |
| Caso train 201: N→AFIB→NOD→N | [SVG](../../artifacts/tfg/cadencias_intermedias_e4a2/07_recorrido_201.svg) | [PNG](../../artifacts/tfg/cadencias_intermedias_e4a2/07_recorrido_201.png) |
| Caso train 202: N→AFIB→N y errores conservados | [SVG](../../artifacts/tfg/cadencias_intermedias_e4a2/08_recorrido_202.svg) | [PNG](../../artifacts/tfg/cadencias_intermedias_e4a2/08_recorrido_202.png) |

La carpeta visual contiene SVG, PNG y guía; los manifiestos y datos técnicos permanecen en la carpeta privada A2. Los enlaces son locales: un clon sin artefactos debe regenerarlos desde sus entradas autorizadas. El generador versionable no depende de auxiliares privados no entregados y rechaza sobrescribir resultados.

```bash
.venv-ritmos/bin/python -B scripts/e4a2_presentacion.py \
  --evaluation /ruta/explicita/evaluation.json \
  --plan /ruta/explicita/plan.json \
  --output-dir /ruta/nueva/figuras \
  --report-path /ruta/nueva/resultados.md
```

Estos comandos solo presentan una evaluación ya calculada; no sustituyen la auditoría, congelación ni verificación de paridad que realiza el ejecutor A2. La reproducción no requiere ejecutar freeze/run/report de E4-A ni reabrir la campaña de inferencia.

Este documento no altera pesos, umbral, preparación, FC/R-R, mosaico, E1/E2/E3 ni frontend/backend. No activa una cadencia, ni crea commit, push, PR o merge. Los tiempos de episodio y cola son simulados; las ventanas correlacionadas y la reutilización de validation limitan la interpretación. El análisis primario usa fase cero; no se ejecutó un barrido secundario de fases.

## Verificación y procedencia de esta entrega

El [protocolo E4-A2](e4a2_cadencias_protocolo.md#comandos-reproducibles) contiene la secuencia completa de inventario, congelación, análisis, presentación y verificación. Pasaron **55 pruebas artificiales E4-A2**, sin importar redes; además se comprobó la paridad real de 4.224.723 valores históricos. Se inspeccionaron los ocho pares SVG/PNG y los 34 enlaces del informe generado y de la guía. Los 13 archivos públicos heredados y los 59 archivos privados/visuales inventariados de E4-A mantienen sus hashes. Se conservan los dos fallos y las 48 repeticiones fuera del conjunto de evaluación. Este posprocesado añade cero forwards y cero cargas de checkpoints.

Plan congelado SHA-256: `6dea423e4e855c4480b537b8032ef8372d316b5300c1131f1094ec0291b7e664`.
Evaluación A2 SHA-256: `3e6f248b06f7316e440b0867099928432ad3dcb2a8767328c2e47099a4210acf`.

Las tablas y figuras proceden del generador congelado. Después se revisó editorialmente este documento: separador decimal de frecuencia, aclaraciones sobre episodios/cohortes y esta interpretación para tutoría. La versión generada original se conserva en `private/e4a2-cadencias-intermedias/resultados-generados-sin-revision.md`, con el hash de `presentation.json`; la revisión final fija por separado el hash de este documento. No se modificaron plan, código congelado, evaluación ni figuras.

Estado de entrega: rama `feat/cadencias-intermedias-e4a2`, base `826bb7e`, con 13 archivos E4-A heredados y 11 nuevos E4-A2. Todos permanecen sin staging ni commit; sin push, PR ni merge. Los artefactos visuales y técnicos siguen fuera de Git. La integración deberá conservar ambas entregas, pues los archivos E4-A todavía no forman parte del commit base.
