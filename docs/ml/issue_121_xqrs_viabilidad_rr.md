# #121 — XQRS y viabilidad del bloque RR automático

## Lectura de continuidad — 29/10/2026

El dictamen científico sigue siendo **investigación completada, gate de calidad FAIL y G1 suspendido**. La aceptación posterior del diferimiento de RF-G1G2 en [#139 §20](issue_139_finalistas_estabilidad_freeze.md) no transforma este resultado ni responde a la pregunta sobre valor incremental de RR. D02 permanece pendiente de resolución académica, como se documenta en [#142 §20.2](../architecture/issue_142_inferencia_replay_dos_fuentes.md) y en [el estado de IA del 29/10](estado_ia_ritmos_2026-10-29.md).

Los eventos provisionales y la FC de la web sobre A0 pertenecen a otro dominio y no sustituyen esta evaluación MIT-BIH. Un F1 QRS agregado alto no acredita calidad suficiente de R-R en todos los estratos ni clasificación AFIB. Se conserva el cuerpo histórico completo; no se ejecuta XQRS, otro detector, un nuevo matching ni un experimento G1.

**15 de octubre de 2026. Ejecución `COMPLETED`. Integridad PASS. Gate científico FAIL por calidad. Investigación local completada con resultado negativo. G1/#122 suspendidos.**

La corrección autorizada se ejecutó una sola vez con la implementación compacta
identificada. Se recuperaron las **416 referencias** afectadas por el decoder
NUM/SUB, se conservaron literalmente las **4.903 evaluaciones reutilizables** y
se evaluaron las **5.319 ventanas**, sin NA finales. No se volvió a ejecutar
XQRS sobre ECG real, medir costes, reservar intentos o entrenar clasificadores.

Disponibilidad y soporte son PASS. La calidad incumple los criterios v3
aprobados en estratos obligatorios. El resultado permite completar la
investigación de #121 como resultado negativo defendible, pero **no habilita
G1 ni la ejecución de #122**. No demuestra que XQRS sea universalmente
inutilizable ni mide rendimiento de clasificación AFIB o validez clínica.

## Cronología y procedencia

La campaña original `issue121_xqrs_default_01` fue producida por la implementación
histórica v2. Queda intacta, con gate `NOT_EVALUABLE` y sus 416 NA del decoder.
La corrección compacta tiene identidad y destino propios. No sustituye el
resultado original ni constituye una réplica confirmatoria independiente.

La primera propuesta de reevaluación y su incidencia de importación se conservan
como antecedentes. La definición de `class GQRS` fue rechazada por el wrapper
anterior durante una importación. Esa incidencia no fue una nueva llamada ni
un fallo científico del detector.

La autorización expresa del operador para la implementación `c3bd…b9aaa`
permitió esta única corrección. Inicio persistido:
`2026-10-14T23:49:17.903784+00:00`, ya **15 de octubre en Europe/Madrid**.
El comando terminó con código **0** y publicó `COMPLETED.json`. El estado
`STARTED` de `operation.json` conserva el inicio, el marcador terminal acredita
la finalización. No hubo reintento automático.

| Registro | Grupo | Partición | Clase | Referencias corregidas | NA finales |
| --- | --- | --- | --- | ---: | ---: |
| 208 | 208 | train | N | 121 | 0 |
| 210 | 210 | train | AFIB | 169 | 0 |
| 203 | 203 | validation | AFIB | 126 | 0 |
| Total afectado | Tres grupos | Desarrollo | N/AFIB | 416 | 0 |

Las otras 4.903 ventanas conservaron sus objetos de evaluación originales.
El lector de la corrección admite únicamente esos tres `.atr`, verifica ruta,
partición y SHA-256 antes de decodificar. No abre señales, otras anotaciones,
modelos o test. Las anotaciones se usan para evaluar picos históricos, nunca
para features, inicialización o selección de ventanas favorables.

## Contrato científico conservado

Fuentes locales contrastadas:
[#92](issue_92_protocolo_ritmos_ecg.md),
[#95, §6](issue_95_candidatos_entorno_ritmos.md),
[#103](issue_103_dataset_desarrollo_ritmos.md),
[#104](issue_104_preparacion_perfiles_ecg.md),
[#105, §7](issue_105_metodos_publicados_comparacion_propia.md) y
[#120](issue_120_preregistro_evaluacion_reproducible.md), junto a v3 archivada.

Se mantienen MLII por nombre, mV, 360 Hz, ventanas cerradas de 10 s/3.600
muestras con dominio semiabierto, relojes por registro, split por sujeto/grupo
y preparación identidad. Los registros 201/202 permanecen agrupados. La
campaña original utilizó WFDB/XQRS 4.3.1 y un objeto nuevo por ventana, sin
contexto exterior, estado compartido o inicialización con anotaciones.
Se conserva stride L/rejilla 0. El filtrado interno puede usar toda la ventana,
por lo que no se presenta como causal muestra a muestra.

```text
hr_init=75, hr_max=200, hr_min=25, qrs_width=0.1
qrs_thr_init=0.13, qrs_thr_min=0, ref_period=0.2, t_inspect_period=0
sampfrom=0, sampto="end", learn=True, verbose=False
```


G1 conserva el schema `g1_rr_irregularity_v1/1.0.0`, `float64` y siete columnas:
media RR, mediana RR, desviación estándar RR con `ddof=0`, CV, IQR lineal,
media de `abs(diff(RR))` y RMSSD. RR se expresa en segundos mediante
`diff(picos)/360`. Solo CV es adimensional. El mínimo operativo son cuatro
picos y tres RR positivos finitos. No acredita validez fisiológica. No hay
imputación, eliminación de outliers o RR que crucen ventanas.

Con `r=diff(p)/360`, `d=diff(r)` y cuantiles lineales:

```text
rr_mean_s          = mean(r)
rr_median_s        = median(r)
rr_std_s           = std(r, ddof=0)
rr_cv              = std(r, ddof=0) / mean(r)
rr_iqr_s           = quantile(r, .75) - quantile(r, .25)
rr_mean_abs_diff_s = mean(abs(d))
rr_rmssd_s         = sqrt(mean(d*d))
```


El mapping de beats aprobado incluye ectópicos y beats no clasificables.
Excluye marcadores de ritmo, calidad, ondas no QRS, artefactos aislados y
límites de episodios. Se conserva la tabla completa y su justificación en v3,
identificada por `approved_design_ref` de la configuración activa.
El decoder trata NUM/SUB con la extensión de signo correcta, sin reinterpretar
estos modificadores como anotaciones independientes. No se elimina la primera
anotación por su posición ni se deduplican beats para forzar una evaluación.

El matching conserva cardinalidad máxima, orden, mínimo error absoluto y
desempate determinista. La tolerancia es estrictamente `abs(diff) < 36`
muestras, sin ampliarla tras los resultados. Se mantiene el límite DP de
1.000.000 celdas. El descriptor histórico `qrs_event_matching.match_events`
queda como procedencia del contrato y la ruta activa es
`qrs_metrics.match_events`.

## Criterios previos y dictamen

Son presupuestos de ingeniería fijados antes de la medición y aprobados
externamente mediante el hash de v3. No son umbrales clínicos ni valores
impuestos de forma única por la literatura. Los estados `PROPOSED` que
permanecen literalmente en snapshots históricos no revocan esa aprobación.
La adenda aprobada prevalece sobre la mención anterior al comparador WFDB de
#95/#105, sin reescribir esos documentos.

`E=FP+FN`, `Rref/Rauto` son los RR interiores originales de referencia y
automáticos, y `Dref/Dauto` sus diferencias consecutivas. `Q` cuenta pares RR
con extremos consecutivos emparejados en ambas secuencias. `H` exige triples
consecutivos emparejados en ambas. `z=abs(RRauto-RRref)/RRref` solo se define
sobre los `Q` pares comparables.

| ID | Predicado aprobado | Justificación del presupuesto |
| --- | --- | --- |
| C1 | `40*E <= Dref` | Unión conservadora de hasta cuatro términos ΔRR afectados por FP/FN y presupuesto de 1/10 |
| C2 | `20*Q >= 19*Rref` | Conservar al menos 19/20 de los RR de referencia |
| C3 | `20*Q >= 19*Rauto` | Aplicar el mismo presupuesto a RR automáticos adicionales |
| C4 | `10*H >= 9*Dref` | Correspondencia limpia de al menos 9/10 de diferencias de referencia |
| C5 | `10*H >= 9*Dauto` | Mismo presupuesto con denominador automático |
| C6 | `mean(z) <= 0.05` | Error relativo medio de representación de como máximo 1/20 |
| C7 | `quantile_linear(z,0.95) <= 0.10` | Presupuesto de cola relativo de 1/10 |

Cada estrato original presente de las cuatro dimensiones obligatorias debe
cumplir los siete predicados aplicables. Un NA obligatorio produce
`NOT_EVALUABLE`. Una disponibilidad alta no subsana un FAIL de calidad.
Estas condiciones no acotan por sí mismas la distorsión de RMSSD o desviación
estándar ni garantizan utilidad para un clasificador.

| Dimensión | PASS | FAIL | NA |
| --- | --- | --- | --- |
| split | 0 | 2 | 0 |
| split_group | 15 | 20 | 0 |
| split_group_rhythm_class | 16 | 21 | 0 |
| split_rhythm_class | 0 | 4 | 0 |

Hay **31 estratos PASS y 47 FAIL**, sin NA. Son **78 estratos anidados y
solapados de las mismas ventanas**, no 78 observaciones independientes.
Las 21 celdas split/grupo/clase fallidas incumplen C1. Algunas también
incumplen cobertura o p95 relativo. Por ejemplo, 208/N tiene p95 relativo
0,158257 y 108/N incumple las cuatro coberturas. En 203/AFIB,
`Q/Rref=1812/1910=0,948691` incumple C2 y `40*93 > 1784` incumple C1.
No se cambia ningún umbral para obtener PASS.

## Resultados QRS persistidos

TP/FP/FN y Se/PPV/F1 corresponden a **detección de eventos QRS**, no a
clasificación N/AFIB. Los errores temporales están condicionados a los pares
emparejados. Los falsos positivos y negativos se mantienen en sus contadores.
Las siguientes cifras se transcriben del resultado corregido, sin detectar,
emparejar o evaluar de nuevo. Se muestran seis decimales y el JSON conserva
la precisión original. La clase N/AFIB de una fila procede de la ventana.

| Ámbito | Ventanas | TP | FP | FN | Se | PPV | F1 | Error abs. medio s | p95 abs. s | Fallback |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Total | 5319 | 66019 | 423 | 1712 | 0.974724 | 0.993634 | 0.984088 | 0.002658 | 0.019444 | 2658 |
| train | 4165 | 50186 | 101 | 1250 | 0.975698 | 0.997992 | 0.986719 | 0.002175 | 0.005556 | 2005 |
| validation | 1154 | 15833 | 322 | 462 | 0.971648 | 0.980068 | 0.975840 | 0.004188 | 0.036111 | 653 |
| N | 4902 | 59833 | 395 | 1514 | 0.975321 | 0.993442 | 0.984298 | 0.002751 | 0.022222 | 2251 |
| AFIB | 417 | 6186 | 28 | 198 | 0.968985 | 0.995494 | 0.982061 | 0.001758 | 0.002778 | 407 |

Desglose por grupo/clase y partición. Cada grupo pertenece a una única partición.

| Ámbito | Ventanas | TP | FP | FN | Se | PPV | F1 | Error abs. medio s | p95 abs. s | Fallback |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train/100/N | 179 | 2226 | 0 | 26 | 0.988455 | 1.000000 | 0.994194 | 0.000509 | 0.002778 | 0 |
| train/103/N | 179 | 2048 | 1 | 19 | 0.990808 | 0.999512 | 0.995141 | 0.000184 | 0.002778 | 0 |
| train/106/N | 119 | 1225 | 1 | 62 | 0.951826 | 0.999184 | 0.974930 | 0.000730 | 0.002778 | 24 |
| train/109/N | 179 | 2452 | 14 | 56 | 0.977671 | 0.994323 | 0.985927 | 0.006515 | 0.047222 | 179 |
| train/112/N | 179 | 2462 | 2 | 55 | 0.978149 | 0.999188 | 0.988557 | 0.000901 | 0.002778 | 163 |
| train/113/N | 179 | 1758 | 1 | 22 | 0.987640 | 0.999431 | 0.993501 | 0.000117 | 0.000000 | 0 |
| train/115/N | 179 | 1913 | 0 | 23 | 0.988120 | 1.000000 | 0.994024 | 0.000530 | 0.002778 | 0 |
| train/117/N | 179 | 1492 | 3 | 29 | 0.980934 | 0.997993 | 0.989390 | 0.018095 | 0.030556 | 68 |
| train/119/N | 93 | 1003 | 1 | 23 | 0.977583 | 0.999004 | 0.988177 | 0.008505 | 0.072222 | 0 |
| train/121/N | 179 | 1814 | 2 | 32 | 0.982665 | 0.998899 | 0.990715 | 0.000583 | 0.002778 | 172 |
| train/122/N | 179 | 2399 | 6 | 54 | 0.977986 | 0.997505 | 0.987649 | 0.000300 | 0.002778 | 179 |
| train/123/N | 179 | 1486 | 0 | 19 | 0.987375 | 1.000000 | 0.993648 | 0.000753 | 0.002778 | 1 |
| train/124/N | 166 | 1445 | 4 | 36 | 0.975692 | 0.997239 | 0.986348 | 0.000452 | 0.002778 | 166 |
| train/200/N | 48 | 700 | 3 | 22 | 0.969529 | 0.995733 | 0.982456 | 0.002563 | 0.002778 | 47 |
| train/201_202/N | 179 | 1574 | 1 | 65 | 0.960342 | 0.999365 | 0.979465 | 0.000591 | 0.002778 | 175 |
| train/201_202/AFIB | 111 | 1673 | 0 | 47 | 0.972674 | 1.000000 | 0.986148 | 0.000380 | 0.002778 | 111 |
| train/205/N | 174 | 2508 | 3 | 33 | 0.987013 | 0.998805 | 0.992874 | 0.000462 | 0.002778 | 0 |
| train/207/N | 129 | 1390 | 10 | 40 | 0.972028 | 0.992857 | 0.982332 | 0.000620 | 0.002778 | 126 |
| train/208/N | 121 | 1714 | 5 | 274 | 0.862173 | 0.997091 | 0.924737 | 0.016182 | 0.083333 | 51 |
| train/210/AFIB | 169 | 2395 | 8 | 76 | 0.969243 | 0.996671 | 0.982766 | 0.001011 | 0.002778 | 168 |
| train/214/N | 162 | 1980 | 2 | 41 | 0.979713 | 0.998991 | 0.989258 | 0.000762 | 0.002778 | 162 |
| train/215/N | 176 | 3237 | 1 | 41 | 0.987492 | 0.999691 | 0.993554 | 0.001157 | 0.002778 | 1 |
| train/220/N | 173 | 1923 | 0 | 25 | 0.987166 | 1.000000 | 0.993542 | 0.000677 | 0.002778 | 0 |
| train/222/N | 70 | 847 | 0 | 11 | 0.987179 | 1.000000 | 0.993548 | 0.000210 | 0.002778 | 0 |
| train/222/AFIB | 2 | 34 | 0 | 0 | 1.000000 | 1.000000 | 1.000000 | 0.000327 | 0.002778 | 0 |
| train/223/N | 129 | 1789 | 0 | 46 | 0.974932 | 1.000000 | 0.987307 | 0.001149 | 0.002778 | 129 |
| train/228/N | 123 | 1373 | 32 | 28 | 0.980014 | 0.977224 | 0.978617 | 0.001685 | 0.002778 | 78 |
| train/230/N | 56 | 700 | 0 | 12 | 0.983146 | 1.000000 | 0.991501 | 0.001806 | 0.002778 | 3 |
| train/234/N | 175 | 2626 | 1 | 33 | 0.987589 | 0.999619 | 0.993568 | 0.000133 | 0.000000 | 2 |
| validation/108/N | 179 | 1604 | 280 | 142 | 0.918671 | 0.851380 | 0.883747 | 0.021171 | 0.038889 | 154 |
| validation/116/N | 179 | 2326 | 2 | 65 | 0.972815 | 0.999141 | 0.985802 | 0.001138 | 0.002778 | 44 |
| validation/118/N | 179 | 2215 | 11 | 44 | 0.980522 | 0.995058 | 0.987737 | 0.001783 | 0.002778 | 177 |
| validation/203/AFIB | 126 | 1963 | 20 | 73 | 0.964145 | 0.989914 | 0.976860 | 0.003669 | 0.036111 | 119 |
| validation/209/N | 161 | 2564 | 5 | 32 | 0.987673 | 0.998054 | 0.992836 | 0.000463 | 0.002778 | 0 |
| validation/212/N | 179 | 2686 | 2 | 39 | 0.985688 | 0.999256 | 0.992426 | 0.000134 | 0.000000 | 8 |
| validation/217/AFIB | 9 | 121 | 0 | 2 | 0.983740 | 1.000000 | 0.991803 | 0.005005 | 0.036111 | 9 |
| validation/233/N | 142 | 2354 | 2 | 65 | 0.973129 | 0.999151 | 0.985969 | 0.006966 | 0.038889 | 142 |

No hubo fallos automáticos, ventanas sin detecciones ni fallback desconocido.
El fallback histórico aparece en **2.658/5.319 ventanas** y conserva su
identidad y distribución. No se introduce otro fallback ni se seleccionan
ventanas a partir de la referencia.

## RR, ΔRR y contabilidad de intervalos

Estas tablas suman exclusivamente contadores y errores ya persistidos. No
repiten evaluación ni generan picos. Los p95 relativos de los estratos
obligatorios se copian del gate persistido. No se construye un p95 global
mediante medias de cuantiles ni se recalculan cuantiles ausentes.

La contabilidad distingue bloques split, merge y complex entre anclas
emparejadas. Un split puede contener más de un intervalo automático y un
merge más de un intervalo de referencia. Los extremos sin emparejar se
registran aparte, sin hacerlos desaparecer de los denominadores originales.

| Ámbito | Rref | Rauto | Q | Dref | Dauto | H | Split | Merge | Complex | MAE RR s | MAE ΔRR s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Total | 62412 | 61123 | 60179 | 57093 | 55804 | 54555 | 145 | 314 | 62 | 0.003065 | 0.005873 |
| train | 47271 | 46122 | 45682 | 43106 | 41957 | 41263 | 38 | 289 | 12 | 0.002621 | 0.005000 |
| validation | 15141 | 15001 | 14497 | 13987 | 13847 | 13292 | 107 | 25 | 50 | 0.004464 | 0.008583 |
| N | 56445 | 55326 | 54462 | 51543 | 50424 | 49297 | 140 | 274 | 55 | 0.003062 | 0.005860 |
| AFIB | 5967 | 5797 | 5717 | 5550 | 5380 | 5258 | 5 | 40 | 7 | 0.003087 | 0.005990 |

Desglose RR por grupo/clase y partición:

| Ámbito | Rref | Rauto | Q | Dref | Dauto | H | Split | Merge | Complex | MAE RR s | MAE ΔRR s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train/100/N | 2073 | 2047 | 2047 | 1894 | 1868 | 1868 | 0 | 0 | 0 | 0.000826 | 0.001651 |
| train/103/N | 1888 | 1870 | 1868 | 1709 | 1691 | 1688 | 0 | 1 | 0 | 0.000338 | 0.000660 |
| train/106/N | 1168 | 1107 | 1072 | 1049 | 988 | 923 | 0 | 34 | 0 | 0.001386 | 0.002898 |
| train/109/N | 2329 | 2287 | 2265 | 2150 | 2108 | 2081 | 2 | 2 | 4 | 0.003286 | 0.006093 |
| train/112/N | 2338 | 2285 | 2282 | 2159 | 2106 | 2103 | 1 | 0 | 0 | 0.001190 | 0.002322 |
| train/113/N | 1601 | 1580 | 1579 | 1422 | 1401 | 1400 | 0 | 0 | 0 | 0.000211 | 0.000407 |
| train/115/N | 1757 | 1734 | 1734 | 1578 | 1555 | 1555 | 0 | 0 | 0 | 0.000815 | 0.001610 |
| train/117/N | 1342 | 1316 | 1313 | 1163 | 1137 | 1134 | 0 | 0 | 0 | 0.010900 | 0.020525 |
| train/119/N | 933 | 911 | 909 | 840 | 818 | 816 | 0 | 1 | 0 | 0.017528 | 0.034589 |
| train/121/N | 1667 | 1637 | 1633 | 1488 | 1458 | 1452 | 1 | 1 | 0 | 0.000987 | 0.001913 |
| train/122/N | 2274 | 2226 | 2220 | 2095 | 2047 | 2041 | 0 | 0 | 0 | 0.000502 | 0.000969 |
| train/123/N | 1326 | 1307 | 1304 | 1147 | 1128 | 1122 | 0 | 3 | 0 | 0.001078 | 0.002114 |
| train/124/N | 1315 | 1283 | 1278 | 1149 | 1117 | 1112 | 0 | 1 | 0 | 0.000859 | 0.001721 |
| train/200/N | 674 | 655 | 650 | 626 | 607 | 600 | 0 | 1 | 1 | 0.004303 | 0.007968 |
| train/201_202/N | 1460 | 1396 | 1374 | 1281 | 1217 | 1181 | 0 | 21 | 0 | 0.001009 | 0.001872 |
| train/201_202/AFIB | 1609 | 1562 | 1557 | 1498 | 1451 | 1442 | 0 | 5 | 0 | 0.000687 | 0.001343 |
| train/205/N | 2367 | 2337 | 2332 | 2193 | 2163 | 2156 | 0 | 2 | 0 | 0.000808 | 0.001599 |
| train/207/N | 1301 | 1271 | 1253 | 1172 | 1142 | 1118 | 8 | 0 | 0 | 0.001075 | 0.002164 |
| train/208/N | 1867 | 1598 | 1396 | 1746 | 1477 | 1128 | 3 | 192 | 2 | 0.026723 | 0.055196 |
| train/210/AFIB | 2302 | 2234 | 2204 | 2133 | 2065 | 2017 | 2 | 19 | 1 | 0.002034 | 0.004108 |
| train/214/N | 1859 | 1820 | 1816 | 1697 | 1658 | 1652 | 0 | 1 | 1 | 0.001453 | 0.002894 |
| train/215/N | 3102 | 3062 | 3060 | 2926 | 2886 | 2883 | 0 | 1 | 0 | 0.001637 | 0.003245 |
| train/220/N | 1775 | 1750 | 1750 | 1602 | 1577 | 1577 | 0 | 0 | 0 | 0.000983 | 0.001964 |
| train/222/N | 788 | 777 | 777 | 718 | 707 | 707 | 0 | 0 | 0 | 0.000365 | 0.000723 |
| train/222/AFIB | 32 | 32 | 32 | 30 | 30 | 30 | 0 | 0 | 0 | 0.000694 | 0.001296 |
| train/223/N | 1706 | 1660 | 1659 | 1577 | 1531 | 1529 | 0 | 1 | 0 | 0.001736 | 0.003437 |
| train/228/N | 1278 | 1282 | 1225 | 1155 | 1159 | 1088 | 21 | 1 | 3 | 0.003168 | 0.006110 |
| train/230/N | 656 | 644 | 644 | 600 | 588 | 588 | 0 | 0 | 0 | 0.001894 | 0.003628 |
| train/234/N | 2484 | 2452 | 2449 | 2309 | 2277 | 2272 | 0 | 2 | 0 | 0.000250 | 0.000477 |
| validation/108/N | 1567 | 1705 | 1280 | 1388 | 1526 | 1079 | 100 | 2 | 43 | 0.010065 | 0.020116 |
| validation/116/N | 2212 | 2149 | 2145 | 2033 | 1970 | 1965 | 0 | 1 | 1 | 0.002020 | 0.003978 |
| validation/118/N | 2080 | 2047 | 2033 | 1901 | 1868 | 1852 | 3 | 0 | 0 | 0.001437 | 0.002847 |
| validation/203/AFIB | 1910 | 1857 | 1812 | 1784 | 1731 | 1666 | 3 | 16 | 6 | 0.006081 | 0.011626 |
| validation/209/N | 2435 | 2408 | 2402 | 2274 | 2247 | 2240 | 1 | 0 | 0 | 0.000759 | 0.001469 |
| validation/212/N | 2546 | 2509 | 2507 | 2367 | 2330 | 2328 | 0 | 0 | 0 | 0.000261 | 0.000519 |
| validation/217/AFIB | 114 | 112 | 112 | 105 | 103 | 103 | 0 | 0 | 0 | 0.009400 | 0.018096 |
| validation/233/N | 2277 | 2214 | 2206 | 2135 | 2072 | 2059 | 0 | 6 | 0 | 0.013609 | 0.026012 |

En total, 145 bloques split representan **145 intervalos de referencia frente
a 300 automáticos**. Los 314 bloques merge representan **650 frente a 314**.
Los 62 bloques complex representan **147 frente a 191**. Además quedan
1.291 intervalos de referencia y 139 automáticos con extremos sin emparejar.
Con los 60.179 comparables, se conservan los totales Rref=62.412 y Rauto=61.123.

Las coberturas globales descriptivas son Q/Rref=0,964222, Q/Rauto=0,984556,
H/Dref=0,955546 y H/Dauto=0,977618. El error absoluto medio RR es
0,003065 s sobre 60.179 pares y el de ΔRR es 0,005873 s sobre 54.555 triples.
Son errores **condicionados a correspondencia consecutiva**, no errores sobre
todos los intervalos. Estas cifras agregadas no sustituyen los vetos por grupo.

## Evidencia de los siete criterios por estrato

Se conservan denominadores y error relativo medio/p95 de cada estrato.
En «Fallan» se listan solo los predicados incumplidos. «—» significa que
los siete son PASS, no ausencia de medición. Todas las filas son evaluables.
Las expresiones `Q/Rref/Rauto` y `H/Dref/Dauto` muestran tres contadores,
no una división encadenada.

| Dimensión | Estrato | Ventanas | E | Q/Rref/Rauto | H/Dref/Dauto | Media z | p95 z | Fallan | Estado |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| split | train | 4165 | 1351 | 45682/47271/46122 | 41263/43106/41957 | 0.003688 | 0.007380 | C1 | FAIL |
| split | validation | 1154 | 784 | 14497/15141/15001 | 13292/13987/13847 | 0.007392 | 0.051673 | C1 | FAIL |
| split_group | train/100 | 179 | 26 | 2047/2073/2047 | 1868/1894/1868 | 0.001043 | 0.003650 | — | PASS |
| split_group | train/103 | 179 | 20 | 1868/1888/1870 | 1688/1709/1691 | 0.000392 | 0.003257 | — | PASS |
| split_group | train/106 | 119 | 63 | 1072/1168/1107 | 923/1049/988 | 0.001864 | 0.005291 | C1, C2, C4 | FAIL |
| split_group | train/109 | 179 | 70 | 2265/2329/2287 | 2081/2150/2108 | 0.004653 | 0.007943 | C1 | FAIL |
| split_group | train/112 | 179 | 57 | 2282/2338/2285 | 2103/2159/2106 | 0.001675 | 0.004049 | C1 | FAIL |
| split_group | train/113 | 179 | 23 | 1579/1601/1580 | 1400/1422/1401 | 0.000209 | 0.002625 | — | PASS |
| split_group | train/115 | 179 | 23 | 1734/1757/1734 | 1555/1578/1555 | 0.000899 | 0.003311 | — | PASS |
| split_group | train/117 | 179 | 32 | 1313/1342/1316 | 1134/1163/1137 | 0.009267 | 0.023256 | C1 | FAIL |
| split_group | train/119 | 93 | 24 | 909/933/911 | 816/840/818 | 0.023186 | 0.134294 | C1, C7 | FAIL |
| split_group | train/121 | 179 | 34 | 1633/1667/1637 | 1452/1488/1458 | 0.001045 | 0.003236 | — | PASS |
| split_group | train/122 | 179 | 60 | 2220/2274/2226 | 2041/2095/2047 | 0.000685 | 0.003922 | C1 | FAIL |
| split_group | train/123 | 179 | 19 | 1304/1326/1307 | 1122/1147/1128 | 0.000915 | 0.002687 | — | PASS |
| split_group | train/124 | 166 | 40 | 1278/1315/1283 | 1112/1149/1117 | 0.000842 | 0.002689 | C1 | FAIL |
| split_group | train/200 | 48 | 25 | 650/674/655 | 600/626/607 | 0.006534 | 0.051870 | C1 | FAIL |
| split_group | train/201_202 | 290 | 113 | 2931/3069/2958 | 2623/2779/2668 | 0.001130 | 0.004785 | C1 | FAIL |
| split_group | train/205 | 174 | 36 | 2332/2367/2337 | 2156/2193/2163 | 0.001206 | 0.004292 | — | PASS |
| split_group | train/207 | 129 | 50 | 1253/1301/1271 | 1118/1172/1142 | 0.001219 | 0.003597 | C1 | FAIL |
| split_group | train/208 | 121 | 279 | 1396/1867/1598 | 1128/1746/1477 | 0.043893 | 0.158257 | C1, C2, C3, C4, C5, C7 | FAIL |
| split_group | train/210 | 169 | 84 | 2204/2302/2234 | 2017/2133/2065 | 0.003736 | 0.007918 | C1 | FAIL |
| split_group | train/214 | 162 | 43 | 1816/1859/1820 | 1652/1697/1658 | 0.002067 | 0.006042 | C1 | FAIL |
| split_group | train/215 | 176 | 42 | 3060/3102/3062 | 2883/2926/2886 | 0.003097 | 0.005618 | — | PASS |
| split_group | train/220 | 173 | 25 | 1750/1775/1750 | 1577/1602/1577 | 0.001110 | 0.003289 | — | PASS |
| split_group | train/222 | 72 | 11 | 809/820/809 | 737/748/737 | 0.000484 | 0.003521 | — | PASS |
| split_group | train/223 | 129 | 46 | 1659/1706/1660 | 1529/1577/1531 | 0.002522 | 0.004255 | C1 | FAIL |
| split_group | train/228 | 123 | 60 | 1225/1278/1282 | 1088/1155/1159 | 0.004046 | 0.014837 | C1 | FAIL |
| split_group | train/230 | 56 | 12 | 644/656/644 | 588/600/588 | 0.002435 | 0.004046 | — | PASS |
| split_group | train/234 | 175 | 34 | 2449/2484/2452 | 2272/2309/2277 | 0.000380 | 0.004202 | — | PASS |
| split_group | validation/108 | 179 | 422 | 1280/1567/1705 | 1079/1388/1526 | 0.010158 | 0.042080 | C1, C2, C3, C4, C5 | FAIL |
| split_group | validation/116 | 179 | 67 | 2145/2212/2149 | 1965/2033/1970 | 0.002936 | 0.005495 | C1 | FAIL |
| split_group | validation/118 | 179 | 55 | 2033/2080/2047 | 1852/1901/1868 | 0.001856 | 0.004065 | C1 | FAIL |
| split_group | validation/203 | 126 | 93 | 1812/1910/1857 | 1666/1784/1731 | 0.012105 | 0.085885 | C1, C2 | FAIL |
| split_group | validation/209 | 161 | 37 | 2402/2435/2408 | 2240/2274/2247 | 0.001223 | 0.004695 | — | PASS |
| split_group | validation/212 | 179 | 41 | 2507/2546/2509 | 2328/2367/2330 | 0.000401 | 0.004219 | — | PASS |
| split_group | validation/217 | 9 | 2 | 112/114/112 | 103/105/103 | 0.012227 | 0.061731 | — | PASS |
| split_group | validation/233 | 142 | 67 | 2206/2277/2214 | 2059/2135/2072 | 0.025770 | 0.095890 | C1 | FAIL |
| split_group_rhythm_class | train/100/N | 179 | 26 | 2047/2073/2047 | 1868/1894/1868 | 0.001043 | 0.003650 | — | PASS |
| split_group_rhythm_class | train/103/N | 179 | 20 | 1868/1888/1870 | 1688/1709/1691 | 0.000392 | 0.003257 | — | PASS |
| split_group_rhythm_class | train/106/N | 119 | 63 | 1072/1168/1107 | 923/1049/988 | 0.001864 | 0.005291 | C1, C2, C4 | FAIL |
| split_group_rhythm_class | train/109/N | 179 | 70 | 2265/2329/2287 | 2081/2150/2108 | 0.004653 | 0.007943 | C1 | FAIL |
| split_group_rhythm_class | train/112/N | 179 | 57 | 2282/2338/2285 | 2103/2159/2106 | 0.001675 | 0.004049 | C1 | FAIL |
| split_group_rhythm_class | train/113/N | 179 | 23 | 1579/1601/1580 | 1400/1422/1401 | 0.000209 | 0.002625 | — | PASS |
| split_group_rhythm_class | train/115/N | 179 | 23 | 1734/1757/1734 | 1555/1578/1555 | 0.000899 | 0.003311 | — | PASS |
| split_group_rhythm_class | train/117/N | 179 | 32 | 1313/1342/1316 | 1134/1163/1137 | 0.009267 | 0.023256 | C1 | FAIL |
| split_group_rhythm_class | train/119/N | 93 | 24 | 909/933/911 | 816/840/818 | 0.023186 | 0.134294 | C1, C7 | FAIL |
| split_group_rhythm_class | train/121/N | 179 | 34 | 1633/1667/1637 | 1452/1488/1458 | 0.001045 | 0.003236 | — | PASS |
| split_group_rhythm_class | train/122/N | 179 | 60 | 2220/2274/2226 | 2041/2095/2047 | 0.000685 | 0.003922 | C1 | FAIL |
| split_group_rhythm_class | train/123/N | 179 | 19 | 1304/1326/1307 | 1122/1147/1128 | 0.000915 | 0.002687 | — | PASS |
| split_group_rhythm_class | train/124/N | 166 | 40 | 1278/1315/1283 | 1112/1149/1117 | 0.000842 | 0.002689 | C1 | FAIL |
| split_group_rhythm_class | train/200/N | 48 | 25 | 650/674/655 | 600/626/607 | 0.006534 | 0.051870 | C1 | FAIL |
| split_group_rhythm_class | train/201_202/N | 179 | 66 | 1374/1460/1396 | 1181/1281/1217 | 0.001119 | 0.003138 | C1, C2 | FAIL |
| split_group_rhythm_class | train/201_202/AFIB | 111 | 47 | 1557/1609/1562 | 1442/1498/1451 | 0.001140 | 0.005405 | C1 | FAIL |
| split_group_rhythm_class | train/205/N | 174 | 36 | 2332/2367/2337 | 2156/2193/2163 | 0.001206 | 0.004292 | — | PASS |
| split_group_rhythm_class | train/207/N | 129 | 50 | 1253/1301/1271 | 1118/1172/1142 | 0.001219 | 0.003597 | C1 | FAIL |
| split_group_rhythm_class | train/208/N | 121 | 279 | 1396/1867/1598 | 1128/1746/1477 | 0.043893 | 0.158257 | C1, C2, C3, C4, C5, C7 | FAIL |
| split_group_rhythm_class | train/210/AFIB | 169 | 84 | 2204/2302/2234 | 2017/2133/2065 | 0.003736 | 0.007918 | C1 | FAIL |
| split_group_rhythm_class | train/214/N | 162 | 43 | 1816/1859/1820 | 1652/1697/1658 | 0.002067 | 0.006042 | C1 | FAIL |
| split_group_rhythm_class | train/215/N | 176 | 42 | 3060/3102/3062 | 2883/2926/2886 | 0.003097 | 0.005618 | — | PASS |
| split_group_rhythm_class | train/220/N | 173 | 25 | 1750/1775/1750 | 1577/1602/1577 | 0.001110 | 0.003289 | — | PASS |
| split_group_rhythm_class | train/222/N | 70 | 11 | 777/788/777 | 707/718/707 | 0.000456 | 0.003509 | — | PASS |
| split_group_rhythm_class | train/222/AFIB | 2 | 0 | 32/32/32 | 30/30/30 | 0.001169 | 0.005227 | — | PASS |
| split_group_rhythm_class | train/223/N | 129 | 46 | 1659/1706/1660 | 1529/1577/1531 | 0.002522 | 0.004255 | C1 | FAIL |
| split_group_rhythm_class | train/228/N | 123 | 60 | 1225/1278/1282 | 1088/1155/1159 | 0.004046 | 0.014837 | C1 | FAIL |
| split_group_rhythm_class | train/230/N | 56 | 12 | 644/656/644 | 588/600/588 | 0.002435 | 0.004046 | — | PASS |
| split_group_rhythm_class | train/234/N | 175 | 34 | 2449/2484/2452 | 2272/2309/2277 | 0.000380 | 0.004202 | — | PASS |
| split_group_rhythm_class | validation/108/N | 179 | 422 | 1280/1567/1705 | 1079/1388/1526 | 0.010158 | 0.042080 | C1, C2, C3, C4, C5 | FAIL |
| split_group_rhythm_class | validation/116/N | 179 | 67 | 2145/2212/2149 | 1965/2033/1970 | 0.002936 | 0.005495 | C1 | FAIL |
| split_group_rhythm_class | validation/118/N | 179 | 55 | 2033/2080/2047 | 1852/1901/1868 | 0.001856 | 0.004065 | C1 | FAIL |
| split_group_rhythm_class | validation/203/AFIB | 126 | 93 | 1812/1910/1857 | 1666/1784/1731 | 0.012105 | 0.085885 | C1, C2 | FAIL |
| split_group_rhythm_class | validation/209/N | 161 | 37 | 2402/2435/2408 | 2240/2274/2247 | 0.001223 | 0.004695 | — | PASS |
| split_group_rhythm_class | validation/212/N | 179 | 41 | 2507/2546/2509 | 2328/2367/2330 | 0.000401 | 0.004219 | — | PASS |
| split_group_rhythm_class | validation/217/AFIB | 9 | 2 | 112/114/112 | 103/105/103 | 0.012227 | 0.061731 | — | PASS |
| split_group_rhythm_class | validation/233/N | 142 | 67 | 2206/2277/2214 | 2059/2135/2072 | 0.025770 | 0.095890 | C1 | FAIL |
| split_rhythm_class | train/N | 3883 | 1220 | 41889/43328/42294 | 37774/39445/38411 | 0.003782 | 0.007955 | C1 | FAIL |
| split_rhythm_class | train/AFIB | 282 | 131 | 3793/3943/3828 | 3489/3661/3546 | 0.002649 | 0.005747 | C1 | FAIL |
| split_rhythm_class | validation/N | 1019 | 689 | 12573/13117/13032 | 11523/12098/12013 | 0.006670 | 0.049470 | C1 | FAIL |
| split_rhythm_class | validation/AFIB | 135 | 95 | 1924/2024/1969 | 1769/1889/1834 | 0.012112 | 0.084784 | C1 | FAIL |

## Disponibilidad y soporte

La máscara depende únicamente de picos automáticos y validez técnica, fijada
antes de predicciones. No usa referencias, matching, clase, grupo o predicción
como selector. **Las 5.319 ventanas están disponibles**. No se eliminan
ventanas tras observar su calidad.

| Partición | N disponibles/originales | AFIB disponibles/originales | No disponibles | Disponibilidad | Soporte |
| --- | --- | --- | ---: | --- | --- |
| train | 3.883/3.883 | 282/282 | 0 | PASS | PASS |
| validation | 1.019/1.019 | 135/135 | 0 | PASS | PASS |

Se cumple `100*(U0*N1+U1*N0) <= N0*N1` en cada split, con U0=U1=0.
La pérdida observada del techo de balanced accuracy por indisponibilidad es 0,
dentro del máximo aprobado de 0,005. No es una estimación del rendimiento del
clasificador. Cada celda original grupo/clase conserva su
soporte completo, coincidente con las ventanas de la tabla QRS.

AFIB de train: **111 (201_202) + 169 (210) + 2 (222) = 282** en tres grupos.
AFIB de validation: **126 (203) + 9 (217) = 135** en dos grupos. Se mantienen
los mínimos aprobados y no se mueven sujetos ni se fabrican RR.

Las dos ventanas AFIB de 222 están disponibles y evaluadas. Suman TP=34,
FP=FN=0, Q=Rref=Rauto=32 y H=Dref=Dauto=30. Sus siete criterios son PASS,
media z=0,001169 y p95 z=0,005227. El valor observado Dref=30 no se sustituye
por un ejemplo hipotético de la adenda. Dos ventanas no sostienen por sí solas
una generalización clínica ni subsanan los demás estratos fallidos.

## Costes y presupuesto

Se reutilizan **literalmente los costes de la campaña original v2**, no se
atribuyen a una medición de la corrección o del software compacto. El registro
`rhythm_qrs_rr_cost/1.0.0` es de extracción QRS/RR y no de clasificación.

| Dato histórico | Valor persistido |
| --- | --- |
| Llamadas originales de calidad | 5.319 |
| Calentamientos originales | 10/10 |
| Observaciones originales de latencia | 100, batch 1 |
| Mediana del recorrido observado | 0,013823252520523965 s |
| p95 del recorrido observado | 0,014447450113948435 s |
| Mediana creación/detección XQRS | 0,013502349960617721 s |
| Mediana extracción G1 | 0,00020229053916409612 s |
| Pico RSS del proceso original | 1.687.363.584 bytes |
| Entorno identificado | Python 3.12.3, WFDB 4.3.1, NumPy 2.4.4, SciPy 1.17.1 |
| CPU declarada en el registro | AMD Ryzen 7 5800H |

El pico RSS corresponde al proceso y no a memoria incremental del extractor.
La metadata de hardware identifica lo declarado y no certifica el hardware.
Las 100 latencias no son 100 configuraciones ni una medida de toda la campaña.
No se volvieron a ejecutar los **5.429** recorridos originales
(5.319 + 10 + 100). CUDA, pesos, fit y latencia de clasificador no aplican.

**QRS 1/2. Ajustes científicos históricos 3/36.** El ledger conserva sus bytes,
reserva original y transiciones. La corrección consume **0 nuevas reservas,
0 configuraciones QRS, 0 fits y 0 smoke**. El segundo cupo queda sin usar.

## Organización e inventario

La entrega final aplica la reconstrucción autorizada del 15 de octubre.
Usa **12 archivos**, con cinco módulos de producción, tres suites, fixtures,
arnés, una configuración y este informe. No requiere ejecutar código archivado.
Reutiliza #120 para hashes, serialización, guardas, índices, ledger y costes.

| Responsabilidad | Archivo activo |
| --- | --- |
| XQRS por ventana y siete G1 | [xqrs_rr.py](../../ml/src/rhythm/xqrs_rr.py) |
| Referencias, NUM/SUB y bordes | [qrs_references.py](../../ml/src/rhythm/qrs_references.py) |
| Matching, métricas y validación escalar independiente | [qrs_metrics.py](../../ml/src/rhythm/qrs_metrics.py) |
| Salidas, máscaras, soporte y gate | [qrs_reporting.py](../../ml/src/rhythm/qrs_reporting.py) |
| Históricos, corrección, recuperación y CLI | [qrs_rr.py](../../ml/src/rhythm/qrs_rr.py) |
| Fixtures comunes fabricados | [qrs_rr_fixtures.py](../../ml/tests/qrs_rr_fixtures.py) |
| Detector, matching y métricas | [test_qrs_rr_core.py](../../ml/tests/test_qrs_rr_core.py) |
| Referencias y decoder | [test_qrs_rr_references.py](../../ml/tests/test_qrs_rr_references.py) |
| Gate, recorrido y recuperación | [test_qrs_rr_workflow.py](../../ml/tests/test_qrs_rr_workflow.py) |
| Arnés con barreras de E/S | [run_issue121_tests.py](../../ml/tests/run_issue121_tests.py) |
| Configuración activa | [xqrs_rr_actual_v1.json](../../ml/configs/rhythm_v1/xqrs_rr_actual_v1.json) |
| Informe principal | Este documento |

El evaluador NumPy y el comprobador escalar mantienen implementaciones
independientes dentro del módulo de métricas. Los prefijos privados evitan
colisiones al reunir los archivos. No se eliminan regresiones para reducir
el inventario ni se añaden paquetes, wrappers o dependencias de ejecución ocultas.

| Categoría | Histórico | Compactación anterior | Entrega final |
| --- | ---: | ---: | ---: |
| Producción | 17 | 10 | 5 |
| Pruebas, fixtures y arnés | 25 | 7 | 5 |
| Configuración activa | 6 | 1 | 1 |
| Documentación | 4 | 1 | 1 |
| Total | 52 | 19 | 12 |

Los 52 archivos históricos descartados por el operador siguen recuperables
mediante el archivo persistente. No se restauran como cambios pendientes.
El commit `49f5f983aae92919b85ac89d738db6c9d0a9f008` y su rama compacta se
conservan como antecedente. La carpeta activa es el repositorio habitual,
en `feat/issue-121-final-reconstruction`, sin depender de `/tmp` para trabajar.

Las referencias históricas de la configuración acreditan procedencia mediante
bytes y metadata. No importan módulos de otra versión. Los resultados y logs
usan exclusiones ya existentes. No se modifica `.gitignore`.

## Identidades de entradas, implementación y resultados

| Autoridad | SHA-256 |
| --- | --- |
| Diseño v3 aprobado, canónico | `65f1908688b151a66c98fde22235eda964a105029d8c5f21052024441270390f` |
| Implementación original v2, canónica | `1b324f8eeda66f1523efb2de57c43a507f729723aa20f0c341fa58330810ed6e` |
| Resultado original, canónico | `54be8f5c3c0ec89b2c6c332007fafbc8a8938b6f159b27fc873afd46837cffb6` |
| Informe original, canónico | `5c2f3ba7d779d416f2044226a5ebf38770318ef477c21adb8c94c7d074e7d943` |
| Decoder candidato histórico, archivo | `66e32dc9600989f840162daafd4beef81ed7b5690df967470df1c59d30078bf5` |
| Preparación previa de reevaluación, canónica | `6838b772ce6d437c622e360a144cf319d75ea4154b66164e705cdef4b46b1c04` |
| Inventario histórico de ventanas, archivo | `bd2c2f27988e3e0c9d0e7d41f2d2236031f19cb260ad093adb9f62e77ada7d4c` |
| Split, identidad histórica | `28459b8816b6fd50f7a2c4d0860001f6488f4273b93f7c99b9f814311807af6c` |
| Ledger original, archivo | `a6cd7c82c955ef8a5b861754cdc656eeb3fb7365151830361e29a6b8cdb266e5` |
| Configuración compacta, canónica | `1e824915dc81da1f9404bad2de3b0ad5541902fe2f78f2a2fc05b3ce063e692a` |
| Implementación compacta ejecutada, canónica | `c3bdcda371a39be60c51d944f68bd363506ea71abdad327ea07914a4154b9aaa` |
| Resultado corregido, canónico | `d2d50cf845689e8af6fc51a054f739dee34915b5732f9f1686062db0e99da114` |
| Archivo `result.json` corregido, bytes | `ef8ac261549c850c7314030d725c1a5089ae38166d5e9f63ca2db5bf4097de84` |
| Reporte corregido interno, canónico | `e9a41d4821b3d7a3a8acb523d204e6138595adc7100e018607a43ff79c136d85` |
| Configuración de entrega final, canónica | `e0a8840c8a76927ae6044636b07fed4ed0b19cfcefe1fa4389b151eeea661347` |
| Implementación de entrega final, canónica | `2ad9a21b0c838e407273c573410cd814d93f1e0886dfe1e554a64038aae6f774` |

Hashes de los únicos `.atr` autorizados, verificados antes del decoder:

| Anotación | SHA-256 de archivo |
| --- | --- |
| 203/validation | `2573f948e54a538983a44bf946e3e61cdda60e898b4c65ca8559b57c4877c706` |
| 208/train | `33878519ee34d00cb233fdb15b11c2b8da0b0aea2e643d31b07105cc3392edf4` |
| 210/train | `5a46bef3d185c903b1ce099a988898fc829cea7e6c5bc1984532efd694fa8db6` |

La identidad de la implementación compacta **realmente ejecutada** se conserva
con su receta de diez archivos de producción y cuatro de infraestructura #120.
La nueva entrega tiene una identidad distinta, obtenida con SHA-256 canónico
#120 de `schema_version=qrs_rr_delivery_identity/1.0.0`, hash canónico de
configuración y mapa de los **cinco módulos actuales y cuatro módulos #120**.
El campo `implementation_sha256` se añade después. Informe y tests no forman
parte de esa identidad ejecutable, pero sí del commit de entrega.

La reorganización no se atribuye retrospectivamente la campaña ni sus costes.
Se comprobó equivalencia AST de las 70 funciones/clases del núcleo tras
renombrados privados y cambios de imports. La recuperación añade comprobaciones
de cierre, procedencia, invariancia y contraste aritmético de resúmenes guardados.
Los hashes identifican bytes. No son firmas digitales ni un sandbox.

## Invariancia y preservación

La comprobación independiente de lectura verifica:

- 4.903 objetos reutilizados literalmente idénticos.
- 5.319 salidas automáticas y sus 5.319 evaluaciones históricas con hashes iguales.
- Máscaras, costes, digest automático y ledger intactos.
- Las 48 fuentes históricas identificadas y siete artefactos superiores intactos.
- Procedencia de las 416 correcciones, marcador y hashes canónicos coherentes.
- Cero picos nuevos, reservas, clasificador, test o modificación de #85.

La base local de `develop` utilizada es
`5428a2a26284e488aba1a7694237dbc4d162da83`, que integra #120 mediante PR #129.
Las cuatro fuentes #120 identificadas permanecen intactas. No se modifica
ningún archivo de la base ajeno a la entrega de #121.

El archivo persistente en planificación local,
`archivo_issue121_2026-10-15/`, conserva el snapshot histórico de 21.864 archivos
y los checkpoints de la corrección. SHA-256 del snapshot original:
`38af8244cc9a1448738865058ae54b61c00faf0a6555bc4eca1bb1f43c6660fe`.

La verificación de esta reconstrucción contrasta los **41 archivos y
164.146.067 bytes** del checkpoint
`compact_execution_2026-10-15/post_execution/`. Su snapshot SHA-256 es
`779bd7c5965f1c4e989d23976f27a829f8ca55eb01defb7399aaef06c1e61831`.
Los 19 archivos de su entrega coinciden con los blobs del commit compacto.
Los tres archivos de corrección se copian sin cambios a su ruta ignorada
homóloga del repositorio habitual, comprobando sus hashes.

El checkpoint inicial y el previo al cálculo se conservan sin sobrescritura.
La nueva entrega y sus comprobaciones se identifican por separado bajo
`final_reconstruction_2026-10-15/` del mismo archivo persistente. Estas copias
no incorporan ECG RAW, anotaciones reales, modelos, credenciales o entornos.
La restauración requiere una carpeta independiente y el contraste de cada
archivo con su snapshot, nunca una superposición destructiva sobre trabajo ajeno.

## Comandos y verificaciones realizadas

La entrega anterior ejecutó 231 pruebas en 13,744 s antes de la corrección.
Ese resultado se conserva como antecedente. La consolidación inicial volvió
a ejecutar los 231 métodos conservados con cero fallos, errores u omisiones.
La reconstrucción anterior pasó **247 pruebas en 16,743 s**,
con 0 fallos, 0 errores, 0 omisiones y salida 0. Son los 231 métodos conservados
más 16 regresiones de recuperación. El oráculo exhaustivo del matcher recorre
26.569 subcasos dentro de un método, no 26.569 tests adicionales.
Las tres pruebas de XQRS utilizan arrays fabricados con WFDB real. NUM/SUB
se prueba con bytes artificiales mediante las primitivas WFDB instaladas.
Los contadores de accesos y escrituras prohibidos terminan en 0/0.

La revisión posterior M1/M2 corrige la distinción entre pérdida observada y
máximo aprobado, y exige contadores de guardas a cero para que el arnés termine
con éxito. La nueva ejecución local pasa **248 pruebas en 16,438 s**, sin fallos,
errores ni omisiones, con salida 0 y contadores del arnés principal 0/0.
El método adicional tiene tres subcasos en procesos y raíces ficticias:
ejecución limpia, lectura denegada capturada y escritura denegada capturada.
Comprueba salidas 0/1/1 y los contadores esperados de cada proceso hijo.
Los dos últimos subcasos fallaban antes de corregir el arnés. Sus rutas no son
datos reales y no se consuma ninguna lectura o escritura denegada.

La revisión externa ejecutó una selección de 192 métodos con un sustituto de
importación de WFDB. No se suma a estas 248 pruebas ni sustituye su ejecución
local con WFDB real. Producción, configuración y resultados científicos no
cambian. No se repite la campaña ni la corrección o su recuperación completa.
Los logs de esta revisión se conservan en
`ml/reports/rhythm_v1/sprint09/issue121_review_M1_M2/`, ignorado.

Las regresiones nuevas comprueban cierres ausentes o contradictorios, integridad,
procedencia, conservación literal, resúmenes alterados, cambios concurrentes,
alias e identidad histórica frente a identidad actual. Importación, ayuda,
identidad y recorrido de recuperación con fixtures se prueban en procesos
limpios. Estos tiempos son de pruebas, no horas de dedicación o coste científico.

Desde la carpeta habitual y con el intérprete existente:

```bash
.venv-ritmos/bin/python -B ml/tests/run_issue121_tests.py
.venv-ritmos/bin/python -B ml/src/rhythm/qrs_rr.py --identity
```

La comprobación final usa **Ruta A**, exclusivamente lectura. `--historical-root`
apunta al `tree/` del archivo histórico inicial. Esa raíz aporta metadata,
contratos y resultados que conservan su identidad anterior a la corrección.
El archivo del resultado corregido está en la carpeta habitual:

```bash
.venv-ritmos/bin/python -B ml/src/rhythm/qrs_rr.py --verify-completed \
  --historical-root <archivo-persistente>/tree \
  --completed-root ml/reports/rhythm_v1/sprint09/issue121_compact_reference_correction_v1/issue121_xqrs_default_01 \
  --expected-implementation 2ad9a21b0c838e407273c573410cd814d93f1e0886dfe1e554a64038aae6f774
```

Se contrastan bytes, hashes canónicos, marcador COMPLETED, identidad ejecutada,
5.319 IDs, procedencia de las 416 correcciones y 4.903 evaluaciones reutilizadas.
El gate y sus resúmenes se verifican aritméticamente desde las evaluaciones
persistidas. No se llama al detector, matcher o decoder ni se abren anotaciones.
No es una réplica ni una nueva campaña. Un archivo íntegro sin cierre válido,
una fuente privada ausente o un estado contradictorio producen un error.
La configuración identifica la corrección completada y la CLI rechaza repetirla.

La operación histórica ya ejecutada permanece en el commit compacto y en
sus logs. **No se vuelve a ejecutar `--correct-references`.** Sus salidas,
`operation.json`, `result.json` y `COMPLETED.json`, permanecen intactas.

Las comprobaciones nuevas se guardan en
`ml/reports/rhythm_v1/sprint09/issue121_final_reconstruction/`, ignorado.
Los logs originales siguen archivados bajo `compact_execution_2026-10-15/`.
Las verificaciones locales no se presentan como CI remoto.

## Definition of Done y entrega

```text
EXECUTION_STATE    = COMPLETED
EVIDENCE_INTEGRITY = PASS
SCIENTIFIC_GATE   = FAIL
RESEARCH_DOD      = PASS
G1_ENABLED        = false
DELIVERY_STATE    = LOCAL_VALIDATED_REMOTE_ACCESS_BLOCKED
```

`--verify-completed` terminó con salida 0 en esta reconstrucción. Conservó
el resultado canónico `d2d50cf845689e8af6fc51a054f739dee34915b5732f9f1686062db0e99da114`
y el informe `e9a41d4821b3d7a3a8acb523d204e6138595adc7100e018607a43ff79c136d85`.
Confirmó 5.319 evaluadas, 4.903 reutilizadas, 416 corregidas y cero NA.
No produjo nuevas detecciones, reservas, fits o mediciones de costes.
El campo `new_reserved_attempts=1` dentro del resumen acumulado de #120 se
refiere a la única reserva histórica de su ledger, no a esta recuperación.

| Requisito de #121 | Estado | Evidencia y alcance |
| --- | --- | --- |
| Parámetros, mapping, bordes, población, criterios y G1 previos al gate | PASS | v3 aprobada con identidad y adenda conservadas |
| Presupuesto máximo de dos configuraciones y sin clasificación | PASS | QRS 1/2, cero fits de clasificador |
| Tablas por grupo/clase, errores, disponibilidad, fallback y soporte | PASS | Tablas anteriores y JSON con precisión completa |
| Matching estricto, RR comparables y contabilidad split/merge | PASS | Predicados intactos, denominadores conservados y fixtures |
| Ventanas semiabiertas, independencia y tratamiento de fallos | PASS | 248 pruebas PASS, incluido oráculo independiente |
| Corrección técnica sin ocultar NA o fallos | PASS | 416 corregidas, cero NA, operación COMPLETED |
| Dictamen explícito contra criterios previos | PASS | Gate científico FAIL por calidad, sin cambiar umbrales |
| Suspensión de G1 ante FAIL | PASS | `g1_enabled=false`, #122 no iniciada |
| Integridad, trazabilidad y protección de test e históricos | PASS | Hashes, 4.903 idénticas y archivo verificado |

**DoD de la investigación local: PASS, con resultado científico negativo.**
No queda evidencia científica obligatoria ausente en esta entrega. El FAIL
no es un error técnico del programa ni habilita a excluir grupos o gastar
la segunda configuración por iniciativa. Las ramas sin RR siguen siendo
independientes de esta suspensión.

El commit y la revisión de la PR son una entrega separada del dictamen.
La rama final se prepara contra `develop` con `Refs #121`, sin merge ni
cierre remoto autorizado. El conector devolvió HTTP 404 y `git ls-remote` terminó con salida 128
por falta de credenciales HTTPS utilizables. No se pudo consultar duplicados
ni contrastar un `develop` remoto más reciente. Se conserva el commit
local y se entrega título, cuerpo completo y comando de push manual.
No se instala ninguna aplicación ni se solicitan permisos institucionales.
No se afirma PR creada, CI remoto ejecutado o issue cerrada.

No se modifica la memoria, planificación, entornos o decisiones de otras
issues. No se entrena, accede al test, generan picos reales, cambian
features/máscaras/costes o consume el segundo cupo QRS.
