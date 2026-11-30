# Modelo propio N/AFIB: diagnóstico de errores y combinación fija v3

30/10/2026. Informe único de la intervención autorizada por el prompt 03.

**Intervención completada; objetivo de reducción de FP no alcanzado.** La única
combinación autorizada reduce FP de 40 a 28 y FN de 13 a 11, pero exige FP ≤20.
Se conserva el resultado `FP_TARGET_NOT_MET`: no se exporta política operativa,
manifiesto ni worker v3; no se integra en la web y no se habilita una demo.
Se han ejecutado **cero entrenamientos y cero forwards nuevos**. El test reservado
permanece excluido. Esta conclusión termina el experimento acotado; no queda una
inferencia adicional pendiente para declarar su resultado negativo.

## 1. Conservación y auditoría de v2

Rama conservada: `feat/modelo-propio-nafib-dos-fuentes`. Commit local autorizado
de conservación v2: `376c2ff4b90547ecaa522594dced3d8592a9fd0e`, padre
`d4c980451196aa7bc729458867520bd7857bd227`, árbol
`5e813ca2e9c1ea22cbb26146c3fc3131351eb52d`.
Mensaje: `feat(ml): conservar política experimental N/AFIB v2 y verificación acotada`.
Incluye 34 rutas públicas revisadas individualmente; ninguna señal, peso,
autorización privada o predicción individual. No hay commit final v3 ni operación remota.

Antes del commit se copiaron y verificaron **240 archivos, 36.233.594 bytes**, en
`private/modelo-propio-fp-v3-20261030/preserved-v2/`. El índice
`v2-preservation.json` conserva rutas, tamaño y SHA-256. Son copias reales en el
**mismo sistema de archivos/disco**, no un respaldo externo ante avería del disco.
Se preservan manifiesto, política, preregistro, sellos, scripts, predicciones,
barrido, ledger y pruebas de v2; los grandes payloads de señal quedan referenciados
por hash, sin duplicar datasets o entornos. Los originales permanecen intactos.

La auditoría aritmética independiente `v2-audit.json` volvió a contrastar las tres
poblaciones CPU, orden, sujetos, referencias, soportes y tensores; procedencia
GPU/CPU; 1.156 cortes originales y 37 elegibles; selección exacta del corte
`-2.372333511710167` (`-0x1.2fa89fe000000p+1`); política/manifiesto; y los 4.630
consumos históricos, todos completados. No volvió a ejecutar esos modelos.

Las 1.154 respuestas HTTP y cinco parejas ADC archivadas se recompararon con sus
resultados persistidos. No hay identidades/operaciones repetidas en esa evaluación
HTTP. Las cuatro respuestas Chrome históricas se vincularon a sus operaciones:
tres tienen contraparte offline/HTTP previa exacta; 203 [0,10) s era una referencia
mixta fuera de la validación pura. No se le inventa una pareja independiente.
Las últimas 61 regresiones focalizadas se solapan con las baterías principales;
**la última corrección del saldo visual no volvió a probarse en Chrome**.

La revisión de JS confirmó las guardas de FAILED/malformed, STOP durante carga y
respuesta, BUSY, saldo, reloj, seek y generaciones obsoletas. No apareció un
defecto nuevo reproducible que requiriese modificar la integración histórica.
El incidente de edición concurrente del analizador v2 quedó resuelto mediante
restauración byte a byte al SHA ejecutado; la propuesta no ejecutada se conserva.
El arranque fallido por `_NamespacePath` ocurrió antes de cargar pesos/consumir
forwards y se corrigió en la invocación. Ninguno se presenta como fallo pendiente.

## 2. Diagnóstico completo de 40 FP y 13 FN

Se unieron las **1.154 ventanas elegibles únicas** a su referencia y salida CPU.
Población fija: 1.019 N y 135 AFIB; MLII/mV/360 Hz, 3.600 muestras, 10 s,
sin solapamiento, pureza de ritmo 100 %. Se comprobaron los hashes del RAW de
desarrollo y del tensor realmente usado, en los ocho registros autorizados.
No se añadieron filtros ni se reconstruyeron ondas para este diagnóstico.

| Registro | N / AFIB | v1 FP / TN | v2 FP / TN | Combinación FP / TN | v1 TP / FN | v2 TP / FN | Combinación TP / FN |
|---|---:|---:|---:|---:|---:|---:|---:|
| 108 | 179 / 0 | 1 / 178 | 14 / 165 | 5 / 174 | — | — | — |
| 116 | 179 / 0 | 0 / 179 | 0 / 179 | 6 / 173 | — | — | — |
| 118 | 179 / 0 | 0 / 179 | 1 / 178 | 0 / 179 | — | — | — |
| 203 | 0 / 126 | — | — | — | 68 / 58 | 114 / 12 | 115 / 11 |
| 209 | 161 / 0 | 0 / 161 | 1 / 160 | 0 / 161 | — | — | — |
| 212 | 179 / 0 | 0 / 179 | 0 / 179 | 0 / 179 | — | — | — |
| 217 | 0 / 9 | — | — | — | 2 / 7 | 8 / 1 | 9 / 0 |
| 233 | 142 / 0 | 2 / 140 | 24 / 118 | 17 / 125 | — | — | — |

V1/v2 en esta tabla son el representante C1/42, no medias entre semillas.
El control histórico 217=0/9 es otro resultado; no sustituye v1=2/9 ni v2=8/9.
La combinación corresponde al corte descriptivo seleccionado bajo B/C/D, rechazado por A.

**38/40 FP v2 están en 108 y 233.** Hay 25 rachas de FP y 11 de FN sobre soportes
originales estrictamente consecutivos. La mayor contiene seis ventanas de 233:
60 s de soporte erróneo. No equivalen a seis pacientes, seis alarmas independientes
ni una tasa de falsas alarmas por hora. No se agruparon/ocultaron decisiones para
cambiar la matriz del clasificador.

Observaciones corroboradas, separadas de sus posibles causas:

- Solo 2/40 FP y 3/13 FN están a ≤10 s de un cambio de ritmo anotado. Ninguna
  ventana elegible contiene una transición interna. La proximidad no explica
  por sí sola la mayoría de errores.
- En 233 el símbolo de latido `V` aparece en 24/24 FP **y** 118/118 TN; en 108,
  en 0/14 FP y 17/165 TN. Una referencia de ritmo N no implica morfología normal
  ni ausencia de ectopia. Tampoco esos símbolos explican por sí solos los FP.
- El símbolo `~` aparece en 3/14 FP y 27/165 TN de 108, y en 4/12 FN y 17/114 TP
  de 203. Son anotaciones existentes, sin reclasificación clínica. Estas categorías
  pueden solaparse y no deben sumarse como ventanas independientes.
- Mediana de desviación estándar RAW: 108 FP 0,321 mV frente a TN 0,212; 233 FP
  0,549 frente a TN 0,520. Fracción de potencia >40 Hz: 108 FP 0,00533/TN 0,00567;
  233 FP 0,000978/TN 0,000478. No existe un patrón universal de alta frecuencia.
- Los 1.154 RAW/tensores son finitos. Se conserva la preparación original y su
  reinicio por ventana; esto no demuestra que sea óptima ni que cause los errores.
  Las variaciones de línea base/morfología observadas ya están en el RAW.

Se generaron 53 páginas RAW/tensor con unidades verticales separadas y tiempos
originales; se inspeccionaron visualmente los seis PNG elegidos como primer error
cronológico de cada registro/tipo, **no las 53 páginas individualmente**.
Inventario completo, QC de todos los denominadores, rachas y gráficos:
`private/modelo-propio-fp-v3-20261030/diagnosis/`.
`diagnosis-review.json` documenta la revisión y sus hashes. No se ha demostrado
causalidad del ruido, filtro, morfología ni un error de anotación; no procede
cambiar etiquetas o preparación con estas observaciones.

## 3. Frontera del C1/42 actual: reducir FP tiene un coste

Se consultó el barrido v2 persistido, sin nuevos cortes ni sustitución de política.
Restricciones evaluadas con recuentos enteros; cifras redondeadas solo para mostrar.
Todas las filas tienen cobertura 1.154/1.154.

| Consulta descriptiva | TN | FP | FN | TP | VPP AFIB | Sensibilidad | Especificidad | F1 N | F1 AFIB | Macro-F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Mejor sensibilidad con especificidad ≥95 % | 979 | 40 | 13 | 122 | 0,753086 | 0,903704 | 0,960746 | 0,973645 | 0,821549 | 0,897597 |
| Mejor sensibilidad con especificidad ≥98 % | 1000 | 19 | 35 | 100 | 0,840336 | 0,740741 | 0,981354 | 0,973710 | 0,787402 | 0,880556 |
| Mejor sensibilidad con especificidad ≥99 % | 1009 | 10 | 50 | 85 | 0,894737 | 0,629630 | 0,990186 | 0,971126 | 0,739130 | 0,855128 |
| Mínimo FP con sensibilidad ≥80 % | 991 | 28 | 26 | 109 | 0,795620 | 0,807407 | 0,972522 | 0,973477 | 0,801471 | 0,887474 |
| Mínimo FP con sensibilidad ≥85 % | 986 | 33 | 19 | 116 | 0,778523 | 0,859259 | 0,967615 | 0,974308 | 0,816901 | 0,895605 |
| Mínimo FP con sensibilidad ≥90 % | 979 | 40 | 13 | 122 | 0,753086 | 0,903704 | 0,960746 | 0,973645 | 0,821549 | 0,897597 |

**Con FN ≤13, el mínimo posible del barrido C1/42 es 40 FP.** Subir el umbral
no cumple el objetivo de reducir FP sin aumentar las omisiones. Estos cortes son
descriptivos; no umbrales clínicos aceptados. El CSV conserva delta y hexadecimal.

## 4. Única combinación autorizada y registro prospectivo

Protocolo: [combinación fija C1](modelo_propio_fp_v3_protocolo_2026-10-30.md).
Configuración: [campaña v3](../../ml/configs/rhythm_v1/own_nafib_c1_mean3_fp_v3_20261030.json).
Identidad `own-nafib-c1-mean3-fp-v3`; C1 seeds 42/43/44, épocas 6/5/13:

| Seed | SHA-256 del checkpoint original |
|---|---|
| 42 | `a5e55fad1c6b50434151ea4959238b41848073fac2238652b148ca263f3eb182` |
| 43 | `67dd1104bb1bbbc58e1e0f090baaa98f7b3d00262b1f08dadff3f763ff9e80f5` |
| 44 | `c73eff41262ed98fd81bffb06e51cb2b24dd75b3654fd4f0dfe3d68a3af96ea8` |

Preparación original SHA `058efc1de53b4a617f12548f9dd80be4f2aab70a7047f121834e3bb00d5d9138`.
Preregistro nuevo SHA `eec33282418d96b94d5c2c09f75af8f18067ed3cdca94fbea56afbf0823500b0`.
Analizador ejecutado SHA `6a0fb9b0f62439ff461bba7274689ba216615c032c046b9b223eb7a29bb25fc0`.
Tests sellados SHA `17cd6bd21031062881094ec1f30929249a645caa5bb808636964488717477323`.
Las 15 entradas, configuración, protocolo y código están vinculados por hashes
antes del primer cálculo combinado. Los sellos usan tiempo local UTC; no un
servicio externo de certificación temporal. Todos se revalidaron al terminar.

Fórmula exacta: `math.fsum([float(s42), float(s43), float(s44)]) / 3.0`, con
scores AFIB CPU originales, orden [42,43,44], binary64. AFIB si `s > tau`; empate N.
Miembro ausente implica no disponible, sin renormalización ni retirar la fila.
No se promedian logits ni métricas. No se cambiaron pesos, normalización,
referencias, población, soporte, exclusiones o criterios después del resultado.

Se verificaron las particiones de **1.156 cortes**, con extremos, puntos medios
representables y referencia 0,5. **72 cumplen B/C/D**; su mínimo FP es **28**.
El desempate registrado elige `tau=0.21533401574318606`, hexadecimal
`0x1.b9010a5aaaaaap-3`. No hay una política operativa ni hash de manifiesto v3:
no se exportan porque A falla. `summary.json` y el barrido conservan el corte
descriptivo y su procedencia.

| Método | TN | FP | FN | TP | Sensibilidad AFIB | Especificidad | VPP AFIB | Macro-F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| v1 representante | 1016 | 3 | 65 | 70 | 0,518519 | 0,997056 | 0,958904 | 0,820348 |
| v2 representante | 979 | 40 | 13 | 122 | 0,903704 | 0,960746 | 0,753086 | 0,897597 |
| Combinación, corte B/C/D | 991 | 28 | 11 | 124 | 0,918519 | 0,972522 | 0,815789 | 0,922407 |
| Referencia del ensemble, tau=0,5 | 1016 | 3 | 40 | 95 | 0,703704 | 0,997056 | 0,969388 | 0,897364 |

Cobertura completa en las cuatro filas. F1 N/AFIB de la candidata:
0,9807026225/0,8641114983; macro-F1 exacto `535021/580027`.
El corte 0,5 falla B/C y no constituye una alternativa aceptada.

| Meta prospectiva | Resultado | Dictamen |
|---|---|---|
| A: FP ≤20 | 28 FP; reducción del 30 %, exigida al menos 50 % | **NO CUMPLE** |
| B: FN ≤13 y TP ≥122 | FN 11; TP 124 | CUMPLE |
| C: TP203 ≥114/126 y TP217 ≥8/9 | 115/126 y 9/9 | CUMPLE |
| D: cobertura completa; macro-F1 ≥0,85 | 1154/1154; 0,922407 | CUMPLE |

Frente a v2, corrige **28** ventanas y empeora **14**: corrige 21 FP y siete FN;
introduce nueve FP y cinco FN. Los nueve FP nuevos son seis en 116 y tres en 233;
los cinco FN nuevos son de 203. Que el total mejore no implica que todos los
ejemplos o todos los sujetos mejoren. Frente a v1: 54 corregidas y 25 empeoradas.
Todas las identidades pareadas están en `paired-predictions.json`.

Se conserva el resultado adverso histórico del corte v2 aplicado a seeds43/44:
sus especificidades empeoraron; la media macro-F1 de los tres miembros pasó de
0,879525 a 0,859164. La combinación no reescribe esa selección ni convierte tres
miembros correlacionados en tres repeticiones independientes de estabilidad.
Estas métricas provienen de validation reutilizada para desarrollo y elección del
corte; no son una evaluación independiente ni una probabilidad clínica calibrada.

## 5. Verificaciones, presupuesto y estado operativo

Ejecuciones nuevas secuenciales, swap deshabilitado y reserva de 768 MiB antes
de cada proceso acotado:

| Comprobación nueva | Resultado | Límite global | Pico observado |
|---|---|---:|---:|
| Fixtures de diagnóstico | 7/7 PASS | 512 MiB | 20.140.032 bytes |
| Fixtures finales de combinación/procedencia | 22/22 PASS | 512 MiB | 46.686.208 bytes |
| Diagnóstico RAW/tensor/referencias | 1154 ventanas; 53 gráficos; completo | 768 MiB | 316.936.192 bytes |
| Validación y sello prospectivo | PASS, sin combinar scores todavía | 512 MiB | 41.320.448 bytes |
| Único barrido combinado | Completo; meta A negativa | 512 MiB | 100.171.776 bytes |
| Auditoría independiente del resultado | Scores, 1156 cortes, selección, pares y hashes exactos | 512 MiB de espacio de direcciones | Auditoría stdlib |

No hubo OOM. El diagnóstico duró 12,64 s y el análisis combinado 1,67 s; son
tiempos de esos procesos, **no tiempos de inferencia ni latencia ADC→pantalla**.
La primera ejecución de fixtures del ensemble tuvo 21 PASS y un fallo: en esta
versión de Python `sum` también compensa redondeos. Se corrigió el contraste
artificial a una suma ingenua explícita, conservando la fórmula `fsum`, el log
del fallo y las expectativas sustantivas. La batería final pasa completa.
El primer chequeo auxiliar de Git interpretó el código 1 de `diff --no-index`
como un fallo pese a no emitir advertencias de whitespace. Se corrigió esa
interpretación en el verificador privado y se conserva el intento inicial;
no se modificó ningún artefacto científico para superar la comprobación.

Se reutilizan pruebas v2 ligadas a los bytes preservados: frontend 376, backend
295, Python propio 102, puentes 49, lint/build y Chrome histórico descrito en §1.
No se reejecutaron esas baterías sin cambios en sus componentes. Las 61 focalizadas
no se suman otra vez. La revisión estática independiente tampoco se cuenta como
una ejecución de tests o navegador.

**Cero fits, cero forwards de miembro/ensemble, cero intentos de inferencia fallidos
nuevos.** Los 48 forwards condicionales no se habilitaron ni se consumieron porque
A falla; no se creó ledger operativo, no se usaron saldos C142/v1/v2 y no se
ejecutó la comprobación real HTTP/ADC de la candidata. No procede informar tiempos
de sus tres miembros, equivalencia de servicio ni PASS de integración v3.
La política científica histórica, pesos y normalizadores quedan intactos.

Estado observado de la aplicación: GET de capacidades local a las
**16:36:46 UTC del 30/10/2026** devuelve v1 `LOADED`, disponible, sin anunciar v2.
Es el proceso que el autor tenía abierto, distinto del código v2 conservado en
disco y de la comprobación histórica de v2 `OWN_V2_BUDGET_EXHAUSTED`.
No se reinició ni se cambió su selección; el GET no solicitó inferencia. El
primer GET fue rechazado por aislamiento de red del sandbox y el segundo,
solo lectura en localhost, obtuvo esa respuesta. No se afirma que la web abierta
esté ejecutando v2 o v3. No hay ninguna demo nueva habilitada por esta intervención.

Se mantienen D02 pendiente, #139 `FREEZE_BLOCKED`, #122 `NOT_PERFORMED/BLOCKED`,
el estudio incremental R-R pendiente y C142 agotada 8/8 con sus cuatro parejas
equivalentes y el resultado adverso 203/AFIB→N. RAW, filtro visual, adquisición,
FC estimada y eventos no se han modificado; esta evaluación no valida su exactitud
fisiológica. No se adquirieron señales humanas ni se abrió una suscripción MQTT.

## 6. Entrega, revisión y siguiente hipótesis

Siete archivos nuevos, sin staging/commit final: este informe, protocolo,
configuración, `own_ensemble_v3.py`, `own_error_diagnosis_v3.py` y sus dos suites.
No se modifican los archivos públicos del commit v2. El índice Git queda vacío;
las rutas privadas y modelos siguen excluidos. La comprobación final se conserva
en `final-integrity.json`, junto al árbol, hashes, presupuestos y diff revisado.
Reversión operativa: no es necesaria porque v3 nunca se habilitó; v1/v2 y sus
políticas permanecen disponibles en sus identidades históricas, sujetas a sus
guardas. No se ofrece un reinicio de cupos como reversión.

Paquete único local: `private/modelo-propio-fp-v3-20261030/revision-modelo-propio-fp-v3-20261030.tar.gz`.
Incluye `REVIEW/LEEME.txt`, índice SHA, código público/diffs/tests, configuración,
protocolo, este informe, predicciones necesarias, barridos, métricas, diagnósticos
tabulares y resúmenes de integridad/HTTP. No incluye señales ni imágenes de ondas,
pesos, credenciales, permisos operativos o payloads brutos de navegador. Los
gráficos RAW/tensor permanecen exclusivamente en el diagnóstico privado local.
`review-package-receipt.json` registra el SHA del paquete y la verificación de
todos sus miembros. No se ha enviado o publicado.

**Único siguiente estudio propuesto, no ejecutado:** comprobar si una preparación
con invariancia explícita a deriva de línea base mejora la generalización entre
sujetos sin destruir morfología útil. Es una hipótesis motivada por variaciones
preservadas y concentración por registro, no una causa demostrada. Habría que
fijar una única variante y compararla con la preparación actual usando particiones
por sujeto dentro de train, criterios FP/FN y desempeño individual definidos
antes de observar resultados. La validation ya reutilizada solo serviría como
desarrollo exploratorio; la evaluación independiente exigiría el protocolo final
congelado y autorización específica, sin usar test para ajustar decisiones.
El ecg-device seguiría sin métricas de eficacia hasta disponer de referencia válida.

Se reutiliza la auditoría bibliográfica v1/v2 de DeepECG-Kit, ywan3223,
PMC10356811 y ReVeCom, sin instalar herramientas ni recuperar modelos excluidos.
La media de scores es una implementación experimental de una operación conocida,
no una invención de ensemble. No se añaden afirmaciones bibliográficas nuevas.
No se autoriza otra búsqueda, entrenamiento o mejora por el resultado actual.
