# Issue #102 — Auditoría de alcance de ritmos sobre desarrollo

**Fecha:** 7 de octubre de 2026. **Base:** `8be8d08`. **Rama:** `feature/issue-102-auditoria-alcance-ritmos`. **Estado:** auditoría preliminar, pendiente de #103.

**Revisión crítica:** sobre el commit `7fa1c37` de la primera ejecución. El auditor y el JSON pasan a revisión correctiva 1.0.1, sin cambiar los criterios predeclarados ni el protocolo v1.

## 1. Resultado y alcance

Se confirma N/AFIB como punto de partida por su soporte anotado de desarrollo. Ninguna clase adicional está aceptada y no cambia el mapping v1. Tres etiquetas superan el cribado de independencia: `(B`, `(T` y `(VT`. Las dos últimas se descartan antes de #103 para el protocolo principal vigente: sus episodios de validation no pueden contener ventanas puras completas de 5/10 s. `(B` solo presenta posibilidad temporal para 5 s y requiere comprobar cobertura efectiva y revisar explícitamente el procedimiento temporal antes de una eventual incorporación.

El límite sigue siendo como máximo una o dos clases adicionales, no tres. Pasar un cribado de grupos no implica proponer una ampliación. No se entrena ni se construyen o cuentan ventanas. #103 debe comenzar con la construcción mínima N/AFIB.

**#102 permanece abierta a la espera del gate de cobertura efectiva de #103.**

## 2. Fuentes y procedencia

Fuentes vigentes leídas completamente:

- [Plan Sprint 08](../sprint/planSprint08_post_tutoria.md).
- [Decisiones post-tutoría](../architecture/decisiones_post_tutoria_2026-10-06.md).

Antecedentes consultados en sus reglas pertinentes, sin usar sus tablas históricas globales para decidir clases:

- [Protocolo #92](issue_92_protocolo_ritmos_ecg.md), mínimos de independencia, reglas temporales, calidad y freeze.
- [#95](issue_95_candidatos_entorno_ritmos.md), gates de cobertura, población común y límites de experimentación. Esta auditoría consume cero ajustes y cero entrenamientos.
- [Contrato #94](../architecture/issue_94_contrato_senal_procesamiento_inferencia.md), identidad, canal/unidad, anotaciones separadas y calidad. No se implementa el contrato.
- [#93](../architecture/issue_93_caracterizacion_ruido_discontinuidades.md), frontera entre caracterización propia y referencia MIT-BIH. Sus capturas y cifras no justifican clases ni filtros del experimento.

Artefactos y código reutilizados:

- [Manifiesto MIT-BIH original](../../ml/data/manifests/mitbih_original.json).
- [Asignación v1](../../ml/data/splits/mitbih_original/rhythm_protocol_v1.json), exclusivamente identidad, pertenencia, grupos, exclusiones y procedencia.
- [Auditor #86](../../ml/src/data/audit_mitbih_original.py): funciones puras `group_records`, `rhythm_episodes`, `concentration`, `read_records` y `sha256_file`, y nombres documentados para etiquetas observadas.
- [Auxiliar #92](../../ml/src/data/prepare_rhythm_protocol.py): solo `canonical_json` para serialización determinista. No se ejecuta su auditoría ni su asignación.
- [Tests específicos](../../ml/tests/test_audit_rhythm_development.py): fixtures sintéticos, sin datos ECG reales.

No se utiliza `ml/reports/mitbih_original_audit.json`, ni `record_support`, `support_all_corpus`, `support_mlii_corpus` o el soporte por partición del JSON histórico. No se ejecutan notebooks globales ni el comando de reproducción de #92, que volvería a leer anotaciones de todo el corpus. El script nuevo evita esa vía.

## 3. Población autorizada y asignación

La población procede exclusivamente de las listas persistidas de train y validation: **36 registros / 35 grupos**. La asignación completa conserva **44 registros / 43 grupos**, distribuidos en **28/8/8 registros y 27/8/8 grupos**. El recuento de pertenencia de test se usa solo para verificar exclusión, no como soporte de ninguna clase.


### train

**28 registros / 27 grupos.**

Registros: `100`, `103`, `106`, `109`, `112`, `113`, `115`, `117`, `119`, `121`, `122`, `123`, `124`, `200`, `201`, `202`, `205`, `207`, `208`, `210`, `214`, `215`, `220`, `222`, `223`, `228`, `230`, `234`.

### validation

**8 registros / 8 grupos.**

Registros: `108`, `116`, `118`, `203`, `209`, `212`, `217`, `233`.

### Integridad y grupos

201/202 conservan `mitdb_subject_201_202` y permanecen en train. Son dos registros con relojes distintos, no dos sujetos ni un único episodio concatenado. Se verifica pertenencia exhaustiva respecto al manifiesto, exclusividad de registros/grupos entre splits, ausencia de duplicados y agrupación publicada.

Se conservan las exclusiones v1: 102/104 por ausencia de MLII y 107/232 por ausencia de N/AFIB en el diseño inicial. Son motivos persistidos, no inspecciones nuevas de esos registros. No se incorporan a desarrollo ni se asignan automáticamente a otro split.

Procedencia: MIT-BIH Arrhythmia Database 1.0.0, manifiesto fijado y referencia oficial de hashes. Se verifican `RECORDS`, `SHA256SUMS.txt` y las 36 parejas `.hea/.atr` de desarrollo. No se leen ni se recalculan hashes de las señales `.dat` o de las `.hea/.atr` de test. Esto verifica identidad de metadata autorizada, no calidad ECG ni la integridad completa del RAW en esta ejecución.

MLII se selecciona por nombre y su cabecera declara mV, ganancia positiva y baseline finito a 360 Hz. No se leen amplitudes ni se realiza una conversión nueva. La inversión de canales del 114 sigue siendo un hecho histórico. Como ese registro está reservado, no se abre ahora y el caso de orden invertido se comprueba con metadata sintética.

No se regeneró la asignación, no cambió la semilla 42 y no se alteraron exclusiones, grupos ni mapping `(N`→0 / `(AFIB`→1.

## 4. Criterios predeclarados antes de medir

La [configuración `criterios_predeclarados_v1`](../../ml/configs/rhythm_v1/criterios_predeclarados_v1.json), revisión 1.0.0, se escribió y se identificó por SHA-256 **antes de la primera lectura analítica de anotaciones de desarrollo**. Su hash se contrasta antes de ejecutar y después de finalizar. Una modificación silenciosa interrumpe el auditor. Una futura revisión deberá tener identidad distinta y justificar cualquier cambio después de observar resultados.

| Criterio | Regla congelada y límites |
|---|---|
| C1 · Identidad | Cohorte, asignación, exclusiones, semilla y mapping v1 inmutables. Test excluido. Un fallo de identidad/parsing aborta, sin eliminar un registro silenciosamente. |
| C2 · Independencia | Para adicionales, al menos dos grupos con duración positiva en train y dos en validation. Extensión uniforme explícita del mínimo operativo de #92, no cálculo de potencia. AFIB conserva tres grupos train y dos validation. |
| C3 · Soporte temporal | Duración total y por grupo/registro, episodios y distribución de su longitud. Sin mínimos nuevos de segundos o episodios. No se calculan cotas de ventanas ni se usa su número para simular independencia. |
| C4 · Concentración | Para cada split y desarrollo, proporción temporal dominante, top-3, número efectivo por duración y duración sin dominante, por registros y grupos. Sin umbral de aceptación. |
| C5 · Cobertura efectiva | Responsable #103. Pureza 100 % y reglas técnicas comunes de #92. Comprobar grupos que conservan ventanas válidas. El mínimo de dos ventanas por grupo está documentado solo para AFIB. Sin nuevo porcentaje de pérdida ni mínimo de ventanas por grupo adicional. |
| C6 · Estado provisional | Descarte por falta de C2 en adicionales, cribado favorable si supera C2 y significado documentado, o pendiente ante incertidumbre. Superar C2 no cierra C3/C4/C5 ni acepta una clase. Desconocido nunca se convierte en N. |

No se fijaron umbrales de concentración, minutos, episodios o porcentaje de calidad para favorecer un ritmo. Tampoco se selecciona automáticamente el primero o los dos primeros de un ranking. La compatibilidad temporal interpretada más adelante aplica las ventanas y pureza ya definidas por #92, sin crear nuevos umbrales después de medir.

## 5. Método y salvaguardas

El [auditor específico](../../ml/src/data/audit_rhythm_development.py) carga las listas autorizadas, comprueba su intersección vacía con test y falla ante cualquier ID de test, excluido, desconocido o duplicado antes de abrir sus archivos. Selecciona únicamente las `.hea/.atr` canónicas de desarrollo verificadas contra la referencia fijada. No llama a `audit`, `audit_record`, `verify_integrity`, `summarize_rhythms`, `assign_groups` o `build_evidence` de las utilidades históricas.

Los cambios RHYTHM `+` de `aux_note` se convierten en intervalos semiabiertos. Se eliminan NUL terminales, se fusionan repeticiones consecutivas de la misma etiqueta y se conserva el último estado hasta el final del registro. El prefijo sin anotación permanece desconocido. No se convierten beats N en ritmo N ni ritmos ajenos en normal.

Los candidatos se enumeran a partir de etiquetas observadas en desarrollo. N/AFIB se conservan además como clases base para detectar una ausencia, no para inventar soporte. La agrupación ocurre únicamente en los resúmenes de duración y episodios. Cada registro conserva sus límites y reloj.

Para una clase y población se calcula `p_i=duración_i/duración_total`, dominante `max(p_i)`, top-3 y `1/sum(p_i^2)`. Si hay menos de tres aportantes, top-3 utiliza los disponibles. El número efectivo describe concentración y no sustituye el recuento de sujetos. Para soporte ausente, los conteos son cero y los descriptores de concentración/duración de episodios no aplican.

Una guarda independiente de accesos RAW durante la primera ejecución permitió únicamente `RECORDS`, `SHA256SUMS.txt` y las parejas `.hea/.atr` de los IDs autorizados. Observó **74 archivos únicos autorizados**, cero archivos de test y cero `.dat`. Las pruebas también introducen IDs reservados y verifican que hashes y lectores WFDB ni siquiera se invocan.

## 6. Soporte de ritmos: train, validation y desarrollo

Registros, grupos y episodios son unidades distintas. Duraciones calculadas como muestras/360, redondeadas a seis decimales para mostrar. No son duración ECG válida ni soporte después de calidad. No existe una columna de soporte de test.

| Ritmo | Población | Registros | Grupos | Episodios | Duración (s) | Grupo dominante | % duración dominante |
|---|---|---:|---:|---:|---:|---|---:|
| `(AB` | train | 1 | 1 | 3 | 88.288889 | 222 | 100.000 |
| `(AB` | validation | 0 | 0 | 0 | 0.000000 | no aplica | no aplica |
| `(AB` | desarrollo | 1 | 1 | 3 | 88.288889 | 222 | 100.000 |
| `(AFIB` | train | 4 | 3 | 40 | 3065.730556 | 210 | 57.732 |
| `(AFIB` | validation | 2 | 2 | 45 | 1707.413889 | 203 | 85.215 |
| `(AFIB` | desarrollo | 6 | 5 | 85 | 4773.144444 | 210 | 37.081 |
| `(AFL` | train | 2 | 2 | 43 | 470.911111 | 222 | 89.826 |
| `(AFL` | validation | 1 | 1 | 2 | 314.269444 | 203 | 100.000 |
| `(AFL` | desarrollo | 3 | 3 | 45 | 785.180556 | 222 | 53.873 |
| `(B` | train | 7 | 7 | 162 | 2290.227778 | 200 | 36.314 |
| `(B` | validation | 2 | 2 | 37 | 149.413889 | 233 | 72.176 |
| `(B` | desarrollo | 9 | 9 | 199 | 2439.641667 | 200 | 34.090 |
| `(IVR` | train | 2 | 2 | 4 | 146.388889 | 207 | 74.636 |
| `(IVR` | validation | 0 | 0 | 0 | 0.000000 | no aplica | no aplica |
| `(IVR` | desarrollo | 2 | 2 | 4 | 146.388889 | 207 | 74.636 |
| `(N` | train | 27 | 26 | 414 | 41980.730556 | 201_202 | 4.640 |
| `(N` | validation | 6 | 6 | 51 | 10607.313889 | 118 | 17.021 |
| `(N` | desarrollo | 33 | 32 | 465 | 52588.044444 | 201_202 | 3.704 |
| `(NOD` | train | 3 | 3 | 36 | 279.075000 | 222 | 80.641 |
| `(NOD` | validation | 0 | 0 | 0 | 0.000000 | no aplica | no aplica |
| `(NOD` | desarrollo | 3 | 3 | 36 | 279.075000 | 222 | 80.641 |
| `(P` | train | 0 | 0 | 0 | 0.000000 | no aplica | no aplica |
| `(P` | validation | 1 | 1 | 33 | 1509.508333 | 217 | 100.000 |
| `(P` | desarrollo | 1 | 1 | 33 | 1509.508333 | 217 | 100.000 |
| `(PREX` | train | 1 | 1 | 103 | 740.605556 | 230 | 100.000 |
| `(PREX` | validation | 0 | 0 | 0 | 0.000000 | no aplica | no aplica |
| `(PREX` | desarrollo | 1 | 1 | 103 | 740.605556 | 230 | 100.000 |
| `(SVTA` | train | 5 | 5 | 15 | 103.311111 | 207 | 50.116 |
| `(SVTA` | validation | 1 | 1 | 10 | 102.338889 | 209 | 100.000 |
| `(SVTA` | desarrollo | 6 | 6 | 25 | 205.650000 | 209 | 49.764 |
| `(T` | train | 8 | 8 | 72 | 1081.375000 | 201_202 | 36.750 |
| `(T` | validation | 2 | 2 | 2 | 7.555556 | 233 | 50.257 |
| `(T` | desarrollo | 10 | 10 | 74 | 1088.930556 | 201_202 | 36.495 |
| `(VFL` | train | 1 | 1 | 6 | 143.863889 | 207 | 100.000 |
| `(VFL` | validation | 0 | 0 | 0 | 0.000000 | no aplica | no aplica |
| `(VFL` | desarrollo | 1 | 1 | 6 | 143.863889 | 207 | 100.000 |
| `(VT` | train | 8 | 8 | 29 | 161.472222 | 223 | 65.557 |
| `(VT` | validation | 3 | 3 | 28 | 45.136111 | 203 | 72.023 |
| `(VT` | desarrollo | 11 | 11 | 57 | 206.608333 | 223 | 51.235 |


El tiempo inicial sin etiqueta es **3.575000 s en train**, **1.494444 s en validation** y **5.069444 s en desarrollo**. Se mantiene como cobertura desconocida, fuera de los candidatos y de N. La suma de los intervalos etiquetados y desconocidos conserva **65 000 s** de los 36 registros, sin lectura de señal.

## 7. Distribución de episodios y concentración

La media, mediana y extremos son de episodios contiguos, no ventanas. Los límites se refieren al extracto anotado y no demuestran inicio/final clínico.

| Ritmo | Población | Mínimo (s) | Media (s) | Mediana (s) | Máximo (s) | Top-3 grupos (%) | Número efectivo por duración |
|---|---|---:|---:|---:|---:|---:|---:|
| `(AB` | train | 7.233333 | 29.429630 | 13.583333 | 67.472222 | 100.000 | 1.000000 |
| `(AB` | validation | no aplica | no aplica | no aplica | no aplica | no aplica | no aplica |
| `(AB` | desarrollo | 7.233333 | 29.429630 | 13.583333 | 67.472222 | 100.000 | 1.000000 |
| `(AFIB` | train | 0.861111 | 76.643264 | 4.534722 | 545.469444 | 100.000 | 2.059086 |
| `(AFIB` | validation | 0.594444 | 37.942531 | 15.122222 | 292.875000 | 100.000 | 1.336852 |
| `(AFIB` | desarrollo | 0.594444 | 56.154641 | 11.313889 | 545.469444 | 92.539 | 3.377650 |
| `(AFL` | train | 1.613889 | 10.951421 | 5.583333 | 142.938889 | 100.000 | 1.223661 |
| `(AFL` | validation | 22.422222 | 157.134722 | 157.134722 | 291.847222 | 100.000 | 1.000000 |
| `(AFL` | desarrollo | 1.613889 | 17.448457 | 5.800000 | 291.847222 | 100.000 | 2.201897 |
| `(B` | train | 3.133333 | 14.137209 | 6.162500 | 150.088889 | 70.507 | 4.560788 |
| `(B` | validation | 2.911111 | 4.038213 | 4.097222 | 5.958333 | 100.000 | 1.671237 |
| `(B` | desarrollo | 2.911111 | 12.259506 | 5.236111 | 150.088889 | 66.189 | 5.115868 |
| `(IVR` | train | 7.002778 | 36.597222 | 15.063889 | 109.258333 | 100.000 | 1.609313 |
| `(IVR` | validation | no aplica | no aplica | no aplica | no aplica | no aplica | no aplica |
| `(IVR` | desarrollo | 7.002778 | 36.597222 | 15.063889 | 109.258333 | 100.000 | 1.609313 |
| `(N` | train | 0.633333 | 101.402731 | 11.061111 | 1805.513889 | 13.241 | 25.224889 |
| `(N` | validation | 0.608333 | 207.986547 | 43.483333 | 1805.519444 | 51.061 | 5.994560 |
| `(N` | desarrollo | 0.608333 | 113.092569 | 11.858333 | 1805.519444 | 10.570 | 31.200558 |
| `(NOD` | train | 2.191667 | 7.752083 | 6.795833 | 24.102778 | 100.000 | 1.494003 |
| `(NOD` | validation | no aplica | no aplica | no aplica | no aplica | no aplica | no aplica |
| `(NOD` | desarrollo | 2.191667 | 7.752083 | 6.795833 | 24.102778 | 100.000 | 1.494003 |
| `(P` | train | no aplica | no aplica | no aplica | no aplica | no aplica | no aplica |
| `(P` | validation | 2.508333 | 45.742677 | 14.480556 | 402.105556 | 100.000 | 1.000000 |
| `(P` | desarrollo | 2.508333 | 45.742677 | 14.480556 | 402.105556 | 100.000 | 1.000000 |
| `(PREX` | train | 0.758333 | 7.190345 | 3.727778 | 102.119444 | 100.000 | 1.000000 |
| `(PREX` | validation | no aplica | no aplica | no aplica | no aplica | no aplica | no aplica |
| `(PREX` | desarrollo | 0.758333 | 7.190345 | 3.727778 | 102.119444 | 100.000 | 1.000000 |
| `(SVTA` | train | 1.486111 | 6.887407 | 2.041667 | 51.775000 | 90.495 | 2.906507 |
| `(SVTA` | validation | 1.702778 | 10.233889 | 6.745833 | 28.625000 | 100.000 | 1.000000 |
| `(SVTA` | desarrollo | 1.486111 | 8.226000 | 2.325000 | 51.775000 | 87.565 | 2.989797 |
| `(T` | train | 4.011111 | 15.019097 | 9.970833 | 101.261111 | 86.340 | 3.720784 |
| `(T` | validation | 3.758333 | 3.777778 | 3.777778 | 3.797222 | 100.000 | 1.999947 |
| `(T` | desarrollo | 3.758333 | 14.715278 | 9.708333 | 101.261111 | 85.741 | 3.772617 |
| `(VFL` | train | 4.372222 | 23.977315 | 10.890278 | 98.358333 | 100.000 | 1.000000 |
| `(VFL` | validation | no aplica | no aplica | no aplica | no aplica | no aplica | no aplica |
| `(VFL` | desarrollo | 4.372222 | 23.977315 | 10.890278 | 98.358333 | 100.000 | 1.000000 |
| `(VT` | train | 1.113889 | 5.568008 | 2.266667 | 55.072222 | 89.162 | 2.166936 |
| `(VT` | validation | 1.155556 | 1.612004 | 1.520833 | 3.936111 | 100.000 | 1.729388 |
| `(VT` | desarrollo | 1.113889 | 3.624708 | 1.786111 | 55.072222 | 78.041 | 3.231329 |

### Soporte por grupo

La lista siguiente incluye todos los grupos aportantes de desarrollo y sus registros, duración y episodios. No incluye sujetos ni soporte de test. El JSON local contiene además desglose por registro y concentración separada por registros.

| Ritmo | Split | Grupo | Registros aportantes | Episodios | Duración (s) |
|---|---|---|---|---:|---:|
| `(AB` | train | 222 | 222 | 3 | 88.288889 |
| `(AFIB` | train | 201_202 | 201, 202 | 7 | 1192.113889 |
| `(AFIB` | train | 210 | 210 | 9 | 1769.919444 |
| `(AFIB` | train | 222 | 222 | 24 | 103.697222 |
| `(AFIB` | validation | 203 | 203 | 21 | 1454.980556 |
| `(AFIB` | validation | 217 | 217 | 24 | 252.433333 |
| `(AFL` | train | 201_202 | 202 | 1 | 47.911111 |
| `(AFL` | train | 222 | 222 | 42 | 423.000000 |
| `(AFL` | validation | 203 | 203 | 2 | 314.269444 |
| `(B` | train | 106 | 106 | 18 | 434.769444 |
| `(B` | train | 119 | 119 | 37 | 235.325000 |
| `(B` | train | 200 | 200 | 71 | 831.677778 |
| `(B` | train | 207 | 207 | 4 | 157.875000 |
| `(B` | train | 210 | 210 | 5 | 23.072222 |
| `(B` | train | 223 | 223 | 7 | 259.191667 |
| `(B` | train | 228 | 228 | 20 | 348.316667 |
| `(B` | validation | 217 | 217 | 9 | 41.572222 |
| `(B` | validation | 233 | 233 | 28 | 107.841667 |
| `(IVR` | train | 124 | 124 | 3 | 37.130556 |
| `(IVR` | train | 207 | 207 | 1 | 109.258333 |
| `(N` | train | 100 | 100 | 1 | 1805.505556 |
| `(N` | train | 103 | 103 | 1 | 1805.497222 |
| `(N` | train | 106 | 106 | 21 | 1355.061111 |
| `(N` | train | 109 | 109 | 1 | 1805.505556 |
| `(N` | train | 112 | 112 | 1 | 1805.513889 |
| `(N` | train | 113 | 113 | 1 | 1805.494444 |
| `(N` | train | 115 | 115 | 1 | 1805.433333 |
| `(N` | train | 117 | 117 | 1 | 1805.355556 |
| `(N` | train | 119 | 119 | 49 | 1355.991667 |
| `(N` | train | 121 | 121 | 1 | 1805.455556 |
| `(N` | train | 122 | 122 | 1 | 1805.508333 |
| `(N` | train | 123 | 123 | 1 | 1805.486111 |
| `(N` | train | 124 | 124 | 6 | 1715.600000 |
| `(N` | train | 200 | 200 | 70 | 958.450000 |
| `(N` | train | 201_202 | 201, 202 | 19 | 1947.758333 |
| `(N` | train | 205 | 205 | 7 | 1782.638889 |
| `(N` | train | 207 | 207 | 10 | 1339.819444 |
| `(N` | train | 208 | 208 | 27 | 1483.416667 |
| `(N` | train | 214 | 214 | 13 | 1733.230556 |
| `(N` | train | 215 | 215 | 3 | 1803.172222 |
| `(N` | train | 220 | 220 | 9 | 1789.802778 |
| `(N` | train | 222 | 222 | 32 | 957.319444 |
| `(N` | train | 223 | 223 | 11 | 1402.236111 |
| `(N` | train | 228 | 228 | 21 | 1457.163889 |
| `(N` | train | 230 | 230 | 104 | 1064.866667 |
| `(N` | train | 234 | 234 | 2 | 1779.447222 |
| `(N` | validation | 108 | 108 | 1 | 1805.491667 |
| `(N` | validation | 116 | 116 | 1 | 1805.072222 |
| `(N` | validation | 118 | 118 | 1 | 1805.519444 |
| `(N` | validation | 209 | 209 | 11 | 1702.983333 |
| `(N` | validation | 212 | 212 | 1 | 1805.208333 |
| `(N` | validation | 233 | 233 | 36 | 1683.038889 |
| `(NOD` | train | 124 | 124 | 2 | 30.438889 |
| `(NOD` | train | 201_202 | 201 | 3 | 23.586111 |
| `(NOD` | train | 222 | 222 | 31 | 225.050000 |
| `(P` | validation | 217 | 217 | 33 | 1509.508333 |
| `(PREX` | train | 230 | 230 | 103 | 740.605556 |
| `(SVTA` | train | 201_202 | 201 | 1 | 1.666667 |
| `(SVTA` | train | 207 | 207 | 1 | 51.775000 |
| `(SVTA` | train | 220 | 220 | 8 | 15.752778 |
| `(SVTA` | train | 222 | 222 | 4 | 8.152778 |
| `(SVTA` | train | 234 | 234 | 1 | 25.963889 |
| `(SVTA` | validation | 209 | 209 | 10 | 102.338889 |
| `(T` | train | 106 | 106 | 1 | 13.075000 |
| `(T` | train | 119 | 119 | 17 | 214.150000 |
| `(T` | train | 124 | 124 | 2 | 22.108333 |
| `(T` | train | 201_202 | 201 | 12 | 397.400000 |
| `(T` | train | 208 | 208 | 26 | 322.113889 |
| `(T` | train | 210 | 210 | 1 | 6.800000 |
| `(T` | train | 214 | 214 | 10 | 67.722222 |
| `(T` | train | 223 | 223 | 3 | 38.005556 |
| `(T` | validation | 203 | 203 | 1 | 3.758333 |
| `(T` | validation | 233 | 233 | 1 | 3.797222 |
| `(VFL` | train | 207 | 207 | 6 | 143.863889 |
| `(VT` | train | 106 | 106 | 1 | 2.013889 |
| `(VT` | train | 200 | 200 | 7 | 15.241667 |
| `(VT` | train | 205 | 205 | 6 | 22.875000 |
| `(VT` | train | 207 | 207 | 2 | 2.938889 |
| `(VT` | train | 210 | 210 | 2 | 5.727778 |
| `(VT` | train | 214 | 214 | 2 | 4.550000 |
| `(VT` | train | 215 | 215 | 2 | 2.269444 |
| `(VT` | train | 223 | 223 | 7 | 105.855556 |
| `(VT` | validation | 203 | 203 | 21 | 32.508333 |
| `(VT` | validation | 217 | 217 | 1 | 1.758333 |
| `(VT` | validation | 233 | 233 | 6 | 10.869444 |

## 8. Interpretación temporal y limitaciones

- **AFIB:** 3 grupos train y 2 validation antes de calidad. El grupo 210 aporta el 57,732 % del tiempo AFIB de train y 203 el 85,215 % del de validation. Se reporta dependencia de estos grupos sin excluirlos para mejorar resultados. Los episodios breves y las pérdidas futuras pueden reducir soporte. Se mantiene la obligación de comprobar al menos dos ventanas elegibles por cada grupo AFIB de desarrollo.
- **N:** amplia presencia anotada, pero no se equipara cantidad de tiempo a independencia ni se certifica señal limpia. El desequilibrio se evaluará con la población efectiva.
- **`(B`:** 7 grupos train y 2 validation. El episodio más largo de validation dura 5,958333 s. No puede aportar ventanas puras de 10 s. A 5 s, tener episodios suficientemente largos no garantiza que la rejilla desde 0 produzca ventanas ni que ambos grupos superen calidad. Además, la comparación común 5/10 s de #92 requiere bloques puros de 10 s, por lo que una futura incorporación necesitaría revisión explícita de ese procedimiento. No se decide reducir la duración o cambiar alineación para rescatarla.
- **`(T`:** 8 grupos train y 2 validation, pero sus únicos dos episodios de validation duran 3,758333 y 3,797222 s. No pueden contener una ventana pura de 5 o 10 s. Esto se deduce de longitudes de intervalos y reglas existentes, sin construir ni contar ventanas.
- **`(VT`:** 8 grupos train y 3 validation, pero ningún episodio de validation supera 3,936111 s. Presenta la misma incompatibilidad necesaria con ventanas puras principales. Más episodios o grupos anotados no corrigen ese límite.
- **Resto de adicionales:** falla el mínimo de independencia en al menos un split. El descarte se limita a esta asignación, MLII y protocolo. No afirma que el ritmo no exista, que MIT-BIH no lo contenga o que no pueda estudiarse en otros diseños.

Bigeminismo y trigeminismo son etiquetas RHYTHM interpretadas según la nomenclatura ya documentada. Incorporarlos cambiaría el problema y exige justificar su significado y mapping. No se agrupan ritmos heterogéneos como «otras arritmias» ni se convierte `(SVTA` o `(VT` en una clase general «taquicardia» por intuición.

La auditoría no lee `.dat`, no mide ruido/saturación, no aplica criterios de calidad sobre amplitudes y no calcula pérdidas por pureza/calidad. Esas magnitudes permanecen sin medir, no se presentan como cero. Los grupos son operativos según relaciones publicadas, no identidades clínicas verificadas. Las estadísticas del corpus completo conocidas desde #86 no se reutilizan para decidir nuevas clases.

## 9. Cribado automático y dictamen provisional

El campo `independence_screen` del JSON conserva el cribado automático C2/C6 de independencia y significado documentado, calculado por `provisional_decision()` sin cambiar su regla. El campo `provisional` contiene ahora el dictamen integral, que añade mediante `principal_protocol_decision()` la condición temporal necesaria ya vigente en #92 §4.1–4.2. Ninguno constituye aceptación final.

En la primera ejecución, T/VT se dejaron pendientes de una confirmación documental de #103. La revisión detecta que esa dependencia no puede modificar la conclusión: una ventana pura completa de longitud L debe estar contenida en un episodio contiguo cuya duración sea al menos L. Si todos los episodios de validation son menores que 5 s, no puede existir una ventana pura de 5 s ni de 10 s, cualquiera que sea la rejilla. Calidad, filtrado y modelo no alargan el intervalo anotado. Esta condición necesaria no cuenta ventanas teóricas ni estima cobertura efectiva, y no introduce un umbral nuevo de soporte. No existe una excepción documentada para duraciones menores de 5 s dentro del protocolo principal.

Se confirma la nomenclatura del proyecto: `(T` significa trigeminismo ventricular y `(VT`, taquicardia ventricular. Sus máximos de validation son 1367/360 y 1417/360 s, respectivamente. Los episodios contiguos iguales ya están fusionados y no se concatenan registros. **El descarte se limita al protocolo temporal principal vigente y no implica que esos ritmos no puedan estudiarse bajo otro diseño temporal, otra duración de ventana o en otro estudio.** Los criterios `criterios_predeclarados_v1` y su hash permanecen intactos.

| Ritmo | Cribado automático C2/C6 | Dictamen provisional | Justificación | Necesita #103 |
|---|---|---|---|---|
| `(AB` | descartado antes de #103 | descartado antes de #103 | C2: grupos train/validation=1/0, mínimos=2/2. La cobertura posterior no puede crear grupos independientes ausentes. | No para este descarte estructural |
| `(AFIB` | candidato a validación con #103 | candidato a validación con #103 | Punto de partida v1 confirmado por soporte anotado. Falta cobertura efectiva y calidad. AFIB mantiene prioridad y sus mínimos específicos. | Sí, cobertura y dictamen |
| `(AFL` | descartado antes de #103 | descartado antes de #103 | C2: grupos train/validation=2/1, mínimos=2/2. La cobertura posterior no puede crear grupos independientes ausentes. | No para este descarte estructural |
| `(B` | candidato a validación con #103 | candidato a validación con #103 | Posibilidad temporal únicamente a 5 s, no aceptación. Validation no contiene episodios de 10 s. Rejilla, grupos válidos, calidad y una eventual revisión de la comparación temporal siguen pendientes. | Sí, cobertura y dictamen |
| `(IVR` | descartado antes de #103 | descartado antes de #103 | C2: grupos train/validation=2/0, mínimos=2/2. La cobertura posterior no puede crear grupos independientes ausentes. | No para este descarte estructural |
| `(N` | candidato a validación con #103 | candidato a validación con #103 | Punto de partida v1 confirmado por soporte anotado. Falta cobertura efectiva y calidad. AFIB mantiene prioridad y sus mínimos específicos. | Sí, cobertura y dictamen |
| `(NOD` | descartado antes de #103 | descartado antes de #103 | C2: grupos train/validation=3/0, mínimos=2/2. La cobertura posterior no puede crear grupos independientes ausentes. | No para este descarte estructural |
| `(P` | descartado antes de #103 | descartado antes de #103 | C2: grupos train/validation=0/1, mínimos=2/2. La cobertura posterior no puede crear grupos independientes ausentes. | No para este descarte estructural |
| `(PREX` | descartado antes de #103 | descartado antes de #103 | C2: grupos train/validation=1/0, mínimos=2/2. La cobertura posterior no puede crear grupos independientes ausentes. | No para este descarte estructural |
| `(SVTA` | descartado antes de #103 | descartado antes de #103 | C2: grupos train/validation=5/1, mínimos=2/2. La cobertura posterior no puede crear grupos independientes ausentes. | No para este descarte estructural |
| `(T` | candidato a validación con #103 | descartado antes de #103 | Supera C2, pero sus dos episodios de validation duran 3,758333 y 3,797222 s. Imposible una ventana pura completa de 5/10 s del protocolo principal vigente. | No para este descarte temporal |
| `(VFL` | descartado antes de #103 | descartado antes de #103 | C2: grupos train/validation=1/0, mínimos=2/2. La cobertura posterior no puede crear grupos independientes ausentes. | No para este descarte estructural |
| `(VT` | candidato a validación con #103 | descartado antes de #103 | Supera C2, pero el episodio máximo de validation dura 3,936111 s. Imposible una ventana pura completa de 5/10 s del protocolo principal vigente. | No para este descarte temporal |

No hay ninguna adicional aceptada. T/VT quedan descartadas para el protocolo principal vigente sin requerir confirmación de #103. B es la única adicional que llega con posibilidad temporal parcial al gate de 5 s: ambos grupos de validation contienen episodios superiores a 5 s (máximos 5,958333 s en 217 y 5,863889 s en 233), sin demostrar alineación en origen 0 ni calidad. No dispone de una comparación 5/10 vigente evaluable. Mantener N/AFIB es una salida válida y la construcción mínima autorizada.

## 10. Qué debe aportar #103

Toda la evidencia siguiente debe salir del flujo único de construcción de #103, no de un dataset paralelo creado en #102:

1. Identidad/hash de fuentes, asignación intacta, receta, duración, stride, origen 0 y reglas de pureza/validez usadas.
2. Número de ventanas válidas por clase, split, registro y grupo, con todos los derivados heredando grupo y split.
3. Distribución de ventanas y duración temporal efectivamente cubierta por grupo, sin contar solapamiento como tiempo nuevo ni ventanas como sujetos.
4. Pérdidas por pureza y motivo: transiciones, desconocidos y ritmos ajenos, conservando sus intervalos originales.
5. Rechazo técnico por motivo, incluidos datos incompletos/ausentes/no finitos, tiempo/índices, canal/unidades y constancia exacta. No atribuir automáticamente la pérdida a ruido sin medirlo.
6. Cobertura efectiva final de train/validation y concentración por clase/grupo, junto con duraciones originales y excluidas. Distinguir calidad técnica de fallos posteriores de una representación o clasificador.
7. Verificación de los mínimos AFIB: tres grupos train, dos validation y al menos dos ventanas elegibles por cada grupo AFIB de desarrollo, bajo el procedimiento principal.
8. Para cerrar la candidatura parcial de B, comprobar desde el mismo flujo la distribución efectiva y las exclusiones de sus intervalos retenidos, sin elegir test, otra rejilla o una duración ajena para compensarla. T/VT no necesitan confirmación para su descarte temporal. Sus intervalos se conservarán como ritmos ajenos para el futuro recorrido continuo, sin convertirlos en clases de entrenamiento ni eliminarlos del origen.

#103 empieza con N/AFIB. Retener intervalos ajenos no los convierte en clases del dataset de entrenamiento. Si el estudio justificara incorporar B u otra adicional, antes de adaptar el experimento se necesita una revisión distinta que documente mapping, reglas, alcance temporal y compatibilidad de la comparación. No se sobrescribe v1, no se asignan registros excluidos y no se mueve test.

## 11. Cierre futuro de #102

Después de recibir la evidencia de #103, contrastar C1–C6 y documentar para cada candidata `aceptada`, `descartada` o, si persiste un bloqueo real, `bloqueada / evidencia insuficiente`, con motivos. No aceptar por superar únicamente grupos ni por conteos teóricos.

Para adicionales, confirmar que permanecen al menos dos grupos aportantes con ventanas válidas por split como aplicación operativa de independencia. La distribución restante y concentración requieren juicio metodológico explícito, sin inventar después un corte favorable de segundos o porcentaje. Si faltase una regla imprescindible, registrar la incertidumbre y, si procede, una nueva revisión justificada antes de entrenar.

La propuesta final no superará dos adicionales y puede quedarse en ninguna. Confirmar también que el procedimiento temporal común continúa siendo evaluable. Un cambio de mapping o de reglas requiere identidad nueva preservando v1, y no una reinterpretación retrospectiva de la auditoría.

## 12. Test después del freeze

No se consultan ahora señales, anotaciones ni soporte de test. La exposición histórica de #86 permanece declarada y no autoriza nuevas decisiones sobre reservado.

Antes de utilizarlo se fijarán y revisarán: clases finales, mapping, versión del protocolo/dataset, asignación y hashes, canal/unidades, ventana/stride, pureza/validez, receta y estado/warm-up, frecuencia preparada, representación, normalización/balanceo, arquitectura/modelo, hiperparámetros, semillas, checkpoint, reglas de decisión y abstención, métricas, convenciones de ausencia y procedimiento de evaluación. Se habrá completado el control de robustez de finalistas en desarrollo de #92/#95. Si hay reajuste train+validation, se fijan antes su presupuesto y parada sin early stopping en test.

Solo después del freeze se construirá/evaluará test bajo esas reglas para la evaluación final de los representantes ya seleccionados. Su soporte, calidad y exclusiones se reportarán entonces, no para decidir clases. Las clases y ejes de confusión permanecen fijos, conservando fallos/no disponible cuando corresponda. Una clase ausente tiene evaluación limitada o no estimable, y los falsos positivos hacia ella no se eliminan. No se reemplaza ausencia de positivos por una sensibilidad inventada ni se afirma evaluación completa del alcance.

Las convenciones exactas de métricas agregadas y clases ausentes deben figurar en el freeze antes de consultar soporte. El resultado no permite elegir un nuevo ganador, cambiar clases, ventanas, receta o umbrales, compensar sujetos ni retocar el split. Cualquier desarrollo posterior requiere identificarse y replantear una evaluación independiente. No se utiliza test para elegir demostraciones.

## 13. Reproducción y artefactos locales

No requiere dependencias nuevas ni instalaciones. Utiliza el entorno `.venv` existente (Python 3.12.3, WFDB 4.3.1, NumPy 2.4.4), sin alterar #85 ni sus entornos/artefactos.

```bash
.venv/bin/python -B ml/src/data/audit_rhythm_development.py
.venv/bin/python -B -m unittest discover -s ml/tests -p 'test_audit_rhythm_development.py' -v
```

El informe se guarda exclusivamente en `ml/reports/rhythm_development_audit_v1.json`, ignorado por Git. Contiene metadata, intervalos autorizados, resúmenes por registro/grupo, procedencia, cribado de independencia y dictamen integral. Su revisión correctiva 1.0.1 identifica también la fuente y el hash del protocolo temporal y sus duraciones principales. No contiene amplitudes ECG ni estadísticas analíticas de test. La opción `--output` permite una reproducción JSON fuera del repositorio y no sobrescribir otros artefactos de datos/modelos/historia.


| Artefacto | SHA-256 |
|---|---|
| `Criterios predeclarados` | `95ed5cd93ee01a64018535f92c9c9922aa22b3858ae1d1563dead49bdf9f675a` |
| `ml/data/manifests/mitbih_original.json` | `fe305b3f1d7dbb752e7f5b47afec7d667639ce53349cab0bfb418c9bea00b0e9` |
| `ml/data/splits/mitbih_original/rhythm_protocol_v1.json` | `28459b8816b6fd50f7a2c4d0860001f6488f4273b93f7c99b9f814311807af6c` |
| `ml/src/data/audit_mitbih_original.py` | `7fb50c79249175b52495736aacfb81bdf2a39a4d31255d61304044be3f51a032` |
| `ml/src/data/prepare_rhythm_protocol.py` | `faafd318fb1884d0c9cfb1a8e6ea1338e1e0ed189921290ad27590617bde25e3` |
| `Auditor específico` | `a93fe135cfce54464d46a98e5ae3d7c9ed658b94519c7e2a80e335c9d6b13ab7` |
| `Informe local` | `5a8c80b7c6676f1f407ec33d6d8289df5f43b03498c2af1bcbca75e860b26110` |

## 14. Validación y privacidad

- **17 tests específicos superados**, con fixtures sintéticos y sin leer RAW real. A los 14 originales se añaden tres regresiones: imposibilidad temporal pese a superar C2, frontera estricta de 1799/1800 muestras y posibilidad parcial de B sin certificar rejilla o calidad. Se conservan las pruebas de pertenencia sin soporte histórico, disjunción, 201/202, criterios congelados, exclusión de test antes de lectores/hashes, MLII por nombre, desconocidos, unidades de soporte, concentración, ausencias, reproducibilidad y gates pendientes.
- Dos ejecuciones finales del auditor producen JSON idénticos byte a byte en el mismo entorno. Las estadísticas e intervalos conservan los valores de la primera ejecución de #102. El cribado C2/C6 no cambia, y únicamente T/VT cambian de dictamen integral.
- Constancia previa de criterios y guarda independiente de accesos RAW conservadas como evidencia local temporal. Cada ejecución accede únicamente a 74 archivos autorizados de metadata, sin lecturas de test ni `.dat`. El hash de criterios del informe coincide con la predeclaración.
- Respecto al commit `7fa1c37`, solo cambian este informe, el auditor y sus tests. Los 148 archivos versionados restantes mantienen su contenido, incluidos criterios predeclarados, manifiesto, asignación v1, #85, #92–#95, notebooks, backend, frontend y firmware. No se modifican señales, entornos ni memoria académica.
- `git diff --check` sin errores y revisión de enlaces. No se crean nuevos entregables Git en esta revisión. El JSON derivado sigue ignorado.
- Sin nuevas credenciales, capturas privadas, señales ECG, modelos, entornos o artefactos generados incluidos en los entregables Git. El informe JSON derivado permanece local e ignorado.
- El commit `7fa1c37` contiene la primera ejecución. Esta revisión no realiza un nuevo commit, push, PR, merge, modificación remota de GitHub, cierre de issue ni movimiento de Project.

## 15. Estado de los criterios de aceptación

| Criterio de #102 | Estado en esta ejecución |
|---|---|
| Tabla de desarrollo con procedencia, predeclaración y dictamen | Completo para la auditoría preliminar. |
| Alcance principal cerrado con soporte efectivo | Parcial. N/AFIB permanece como construcción mínima, sin ampliar. Falta gate de #103 para el dictamen definitivo. |
| Split/201/202 intactos, test no inspeccionado y desconocidos no N | Verificado. |
| Dictamen inconcluso explícito, sin habilitar multiclase provisional | Verificado. No hay adicionales aceptadas ni entrenamiento habilitado por este informe. |

La auditoría no registra horas reales de dedicación del autor ni las sustituye por estimaciones de planificación.

## 16. Siguiente paso

Realizar la construcción mínima autorizada de #103 y recuperar su evidencia de ventanas, exclusiones, calidad y cobertura de desarrollo. Después incorporar esa evidencia al cierre de #102, sin auditar test, iniciar entrenamiento en esta issue ni duplicar el pipeline.

**#102 permanece abierta a la espera del gate de cobertura efectiva de #103.**
