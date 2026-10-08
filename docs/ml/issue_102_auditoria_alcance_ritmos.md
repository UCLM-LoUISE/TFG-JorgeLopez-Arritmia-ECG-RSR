# Issue #102 — Auditoría de alcance de ritmos sobre desarrollo

**Cierre metodológico:** 8 de octubre de 2026. **Base integrada:** `253f53a`, merge del PR #111 con la Fase A de #103. **Rama:** `docs/issue-102-cierre-alcance-post-103`. **Estado:** dictamen final de alcance, preparado para cierre de #102 mediante revisión y merge.

**Antecedente:** auditoría del 7 de octubre sobre `8be8d08`, en `feature/issue-102-auditoria-alcance-ritmos`. Los apartados 3–7 conservan sus estadísticas de anotaciones de desarrollo. El cierre incorpora la cobertura efectiva de #103, sin volver a auditar RAW ni modificar resultados históricos.

**Revisión crítica anterior:** sobre el commit `7fa1c37` de la primera ejecución. El auditor y el JSON pasan a revisión correctiva 1.0.1, sin cambiar los criterios predeclarados ni el protocolo v1.

## 1. Resultado y alcance

El alcance principal de la revisión vigente queda cerrado como clasificación binaria N/AFIB: `(N`→0 y `(AFIB`→1, con AFIB como clase positiva. La cobertura efectiva de la Fase A de #103 satisface los mínimos AFIB para 5 y 10 s. No se incorpora ninguna clase adicional ni cambia el mapping v1.

B conserva 314 ventanas puras y técnicamente válidas de 5 s en siete grupos de train y dos en dos grupos de validation, una por grupo. Esta escasez es una limitación descriptiva, no un nuevo umbral de descarte. El motivo decisivo para dejar B fuera del benchmark principal actual es la ausencia de ventanas puras de 10 s en validation. No puede participar en la comparación común 5/10 vigente sin revisar previamente alcance, mapping, procedimiento temporal e identidad experimental.

T/VT permanecen descartados para el protocolo principal 5/10 por la incompatibilidad temporal ya demostrada. El resto de adicionales observadas incumple el mínimo predeclarado de grupos en al menos una partición. Estos dictámenes son experimentales para este diseño, no juicios de invalidez clínica ni de imposibilidad de estudiar esos ritmos bajo otro protocolo.

**El gate de alcance de #102 queda resuelto. #102 está preparada para cierre mediante merge, sin cierre manual en esta ejecución.** El siguiente experimento puede mantener N/AFIB, pero #103 sigue incompleta: antes de los RF aún se necesitan la referencia mínima de preparación de #104 y la definición exacta congelada de G2. No se ejecuta entrenamiento ni se elige aquí entre 5 y 10 s.

## 2. Fuentes y procedencia

Fuentes vigentes leídas completamente:

- [Plan Sprint 08](../sprint/planSprint08_post_tutoria.md).
- [Decisiones post-tutoría](../architecture/decisiones_post_tutoria_2026-10-06.md).

Antecedentes consultados en sus reglas pertinentes, sin usar sus tablas históricas globales para decidir clases:

- [Protocolo #92](issue_92_protocolo_ritmos_ecg.md), mínimos de independencia, reglas temporales, calidad y freeze.
- [#95](issue_95_candidatos_entorno_ritmos.md), gates de cobertura, población común y límites de experimentación. Esta auditoría consume cero ajustes y cero entrenamientos.
- [Contrato #94](../architecture/issue_94_contrato_senal_procesamiento_inferencia.md), identidad, canal/unidad, anotaciones separadas y calidad. No se implementa el contrato.
- [#93](../architecture/issue_93_caracterizacion_ruido_discontinuidades.md), frontera entre caracterización propia y referencia MIT-BIH. Sus capturas y cifras no justifican clases ni filtros del experimento.

Evidencia nueva incorporada desde la Fase A versionada de #103:

- [Informe de construcción y cobertura](issue_103_dataset_desarrollo_ritmos.md), apartados F–H y K–M.
- [Cobertura por duración, split, grupo y clase](issue_103_cobertura_desarrollo.csv), incluidos grupos con aportación cero.
- [Manifiesto de construcción](../../ml/data/manifests/rhythm_development_build_v1.json) y [configuración histórica de Fase A](../../ml/configs/rhythm_v1/construccion_desarrollo_v1.json).
- [Notebook 09](../../ml/notebooks/09_construccion_dataset_desarrollo_ritmos.ipynb), [constructor](../../ml/src/data/build_rhythm_development.py) y [tests de construcción](../../ml/tests/test_build_rhythm_development.py), conservados sin cambios.

`develop` en `253f53a` contiene `c9a3e68` por el merge del PR #111. Los siete archivos de Fase A coinciden byte a byte con ese commit. La comprobación de integración es local: `fetch` y `pull --ff-only` no pudieron autenticarse, aunque las referencias locales `develop` y `origin/develop` coinciden en el merge. La consulta remota de #102 tampoco estuvo disponible. Los criterios originales se contrastan con S8-01 del plan versionado y con la lista de requisitos solicitada para este cierre.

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

- **AFIB:** conserva 3 grupos train y 2 validation después de pureza y calidad técnica a 5/10 s, con al menos dos ventanas elegibles por grupo. La concentración anotada previa permanece documentada: 210 aporta el 57,732 % del tiempo AFIB de train y 203 el 85,215 % del de validation. En la población común, 203 aporta 126 de las 135 ventanas AFIB. No se excluyen grupos para mejorar resultados. El grupo 222 conserva exactamente dos ventanas de 10 s, por lo que una receta futura deberá volver a verificar el soporte sin mover grupos ni consultar test.
- **N:** conserva ventanas puras y técnicamente válidas en 26 grupos train y 6 validation a ambas duraciones. La cantidad de ventanas no equivale a sujetos ni certifica señal clínicamente limpia. El desequilibrio efectivo N/AFIB figura en el apartado 10.
- **`(B`:** conserva 7 grupos train y 2 validation con ventanas puras y técnicamente válidas de 5 s. Cumple la condición necesaria de grupos C2/C5. En validation queda una ventana por grupo, sin aplicar retrospectivamente el mínimo de dos ventanas que corresponde solo a AFIB. No hay ventanas puras de 10 s en validation, lo que impide su participación en la comparación común vigente. No se reduce la duración ni cambia la alineación para rescatarla.
- **`(T`:** 8 grupos train y 2 validation, pero sus únicos dos episodios de validation duran 3,758333 y 3,797222 s. No pueden contener una ventana pura de 5 o 10 s. Esto se deduce de longitudes de intervalos y reglas existentes, sin construir ni contar ventanas.
- **`(VT`:** 8 grupos train y 3 validation, pero ningún episodio de validation supera 3,936111 s. Presenta la misma incompatibilidad necesaria con ventanas puras principales. Más episodios o grupos anotados no corrigen ese límite.
- **Resto de adicionales:** falla el mínimo de independencia en al menos un split. El descarte se limita a esta asignación, MLII y protocolo. No afirma que el ritmo no exista, que MIT-BIH no lo contenga o que no pueda estudiarse en otros diseños.

Bigeminismo y trigeminismo son etiquetas RHYTHM interpretadas según la nomenclatura ya documentada. Incorporarlos cambiaría el problema y exige justificar su significado y mapping. No se agrupan ritmos heterogéneos como «otras arritmias» ni se convierte `(SVTA` o `(VT` en una clase general «taquicardia» por intuición.

La auditoría inicial de anotaciones no leyó `.dat` ni midió calidad de amplitudes. Esa limitación se completa ahora con las pérdidas por pureza y calidad técnica calculadas en la Fase A de #103. No se añaden mediciones de ruido o saturación ni se equipara validez técnica con calidad clínica. Los grupos son operativos según relaciones publicadas, no identidades clínicas verificadas. Las estadísticas del corpus completo conocidas desde #86 no se reutilizan para decidir nuevas clases.

## 9. Cribado histórico y dictamen final por clase

El JSON local del auditor de #102 conserva los campos históricos `independence_screen` y `provisional`, con la revisión correctiva 1.0.1. No se reescribe para aparentar que el auditor inicial produjo la cobertura posterior. La aceptación final de N/AFIB y la exclusión de B del benchmark vigente se documentan aquí a partir de la Fase A integrada de #103.

El descarte temporal previo de T/VT permanece válido: una ventana pura completa de longitud L debe estar contenida en un episodio contiguo de duración al menos L. Sus máximos de validation son 1367/360 y 1417/360 s, respectivamente, inferiores a 5 s. `(T` significa trigeminismo ventricular y `(VT`, taquicardia ventricular. No se reabren como una clase genérica de taquicardia.

La tabla cubre las trece etiquetas RHYTHM observadas en el desarrollo autorizado. No incorpora candidatas procedentes de tablas globales históricas con test.

| Ritmo | Cribado histórico C2/C6 | Dictamen final #102 | Motivo |
|---|---|---|---|
| `(AB` | Descartado | Descartada para esta revisión | C2: grupos train/validation=1/0, por debajo de 2/2. |
| `(AFIB` | Candidato a validación con #103 | Aceptada | Clase positiva prioritaria. Gates efectivos de 3 grupos train y 2 validation, con al menos dos ventanas por grupo a 5/10 s. |
| `(AFL` | Descartado | Descartada para esta revisión | C2: grupos train/validation=2/1, por debajo de 2/2. |
| `(B` | Candidato a validación con #103 | Fuera del benchmark principal actual | Validation no conserva ventanas puras de 10 s. A 5 s conserva dos ventanas en dos grupos, escasez registrada sin introducir un mínimo retrospectivo. |
| `(IVR` | Descartado | Descartada para esta revisión | C2: grupos train/validation=2/0, por debajo de 2/2. |
| `(N` | Candidato a validación con #103 | Aceptada | Clase base con cobertura pura y técnicamente válida a 5/10 s en 26 grupos train y 6 validation. |
| `(NOD` | Descartado | Descartada para esta revisión | C2: grupos train/validation=3/0, por debajo de 2/2. |
| `(P` | Descartado | Descartada para esta revisión | C2: grupos train/validation=0/1, por debajo de 2/2. |
| `(PREX` | Descartado | Descartada para esta revisión | C2: grupos train/validation=1/0, por debajo de 2/2. |
| `(SVTA` | Descartado | Descartada para esta revisión | C2: grupos train/validation=5/1, por debajo de 2/2. |
| `(T` | Candidato a validación con #103 | Descartada para el protocolo principal 5/10 | Sus dos episodios de validation duran 3,758333 y 3,797222 s, incompatibles con ventanas puras completas de 5/10 s. |
| `(VFL` | Descartado | Descartada para esta revisión | C2: grupos train/validation=1/0, por debajo de 2/2. |
| `(VT` | Candidato a validación con #103 | Descartada para el protocolo principal 5/10 | El episodio máximo de validation dura 3,936111 s, incompatible con ventanas puras completas de 5/10 s. |

No se acepta ninguna adicional. Los ritmos ajenos y los intervalos desconocidos se conservan fuera del mapping principal, sin convertirlos en N. Su exclusión de este benchmark no impide estudiarlos mediante otro diseño justificado.

## 10. Cobertura efectiva incorporada desde #103

La evidencia procede del flujo único de construcción de #103, integrado en `develop` por el PR #111. No se construye un dataset paralelo ni se vuelven a leer señales o anotaciones RAW en este cierre.

**Identidad científica de Fase A:** `345a1bc1730f6f1f847fae8e99fa1d51778b04358f295a49a608f7a84aed39cd`.

| Artefacto de evidencia versionado | SHA-256 |
|---|---|
| `ml/data/manifests/rhythm_development_build_v1.json` | `22e5a08a7bcd01e95cb4ccd105bc4e886f749cab5c80f28a1a841f31e4841607` |
| `docs/ml/issue_103_cobertura_desarrollo.csv` | `68e5878b4c22fa6edbfbe38918332d082368c2b03c21331f9e9e153fd504bbcf` |

Se comprueban los 42 hashes de artefactos derivados y la concordancia del manifiesto y el CSV versionados con sus equivalentes locales. Los índices mantienen registro, grupo, split, límites y reloj. 201/202 comparten grupo en train, pero no concatenan señales ni intervalos. Las rejillas tienen origen 0, L=S, pureza 100 %, MLII seleccionado por nombre, 360 Hz y mV. La referencia de Fase A no añade filtrado, remuestreo ni normalización. `preparation_ref=null` conserva la identificación mínima de #104 pendiente para Fase B.

### Ventanas puras y técnicamente válidas

| Duración (s) | Split | N | Grupos N | AFIB | Grupos AFIB | B | Grupos B |
|---|---|---:|---:|---:|---:|---:|---:|
| 5 | train | 8042 | 26 | 584 | 3 | 314 | 7 |
| 5 | validation | 2079 | 6 | 303 | 2 | 2 | 2 |
| 10 | train | 3883 | 26 | 282 | 3 | 126 | 6 |
| 10 | validation | 1019 | 6 | 135 | 2 | 0 | 0 |

B figura exclusivamente como evidencia para decidir alcance, fuera del mapping y del índice principal. Los recuentos de ventanas no se interpretan como sujetos independientes.

| Grupo AFIB | Split | Elegibles 5 s | Elegibles 10 s | Mínimo predeclarado por duración |
|---|---|---:|---:|---:|
| mitdb_subject_201_202 | train | 230 | 111 | 2 |
| mitdb_subject_210 | train | 346 | 169 | 2 |
| mitdb_subject_222 | train | 8 | 2 | 2 |
| mitdb_subject_203 | validation | 274 | 126 | 2 |
| mitdb_subject_217 | validation | 29 | 9 | 2 |

Los cuatro gates AFIB pasan. La población común de validation conserva 1.154 pares de vistas 5/10 con el mismo instante y etiqueta: 1.019 N y 135 AFIB, en ocho grupos. Se exige pureza del bloque completo de 10 s y validez técnica de ambas vistas, sin observar predicciones. Este diseño está fijado en #92 §6.2 y #95 §9.1. No se decide aquí una duración ganadora ni se interpreta la comparación como aislamiento causal de la duración.

### Pérdidas y límites de calidad

Para B a 5 s, las candidatas que intersectan sus intervalos son 607 en train y 64 en validation. Se conservan 314 y 2 puras, respectivamente, y quedan fuera por mezcla 293 y 62. Las dos ventanas puras de validation pertenecen a `mitdb_subject_217` y `mitdb_subject_233`, una por grupo. A 10 s, las 43 candidatas de validation que intersectan B son impuras y no queda ninguna pura. Este resultado confirma su incompatibilidad con la comparación común 5/10 vigente.

No hay pérdidas técnicas entre las ventanas puras de N/AFIB/B bajo la política inicial. Este cero no significa ausencia de ruido ni certificación clínica. Los flags y motivos de transiciones, desconocidos, ritmos ajenos, ausencias, gaps y colas permanecen en `windows.jsonl`, con sus intervalos originales en `intervals.jsonl`. Cada rejilla conserva 36 colas incompletas, sin rellenarlas ni concatenarlas. Los denominadores de candidatas y los flags globales del CSV se repiten por etiqueta y no se suman entre clases como pérdidas independientes.

El índice principal contiene 16.327 entradas N/AFIB a 5/10 s. Los 30 s permanecen como cobertura secundaria, fuera del ranking y del índice principal. No se ejecuta L/2 ni ningún RF. El manifiesto conserva `test_records_opened=[]`, `split_regenerated=false`, `mapping_changed=false` y `adjustments_consumed_duration=0`.

## 11. Cierre del alcance y conservación de identidades

Se contrastan C1–C6 sin cambiar sus umbrales ni sus hashes. N/AFIB conserva el mapping v1. B supera la condición necesaria de dos grupos con ventanas válidas a 5 s en cada split. La cifra de una ventana por grupo de validation se registra como limitación, sin aplicar el mínimo de dos ventanas reservado a AFIB. La razón para mantener B fuera de la revisión vigente es que la comparación común necesita bloques puros de 10 s y B no los aporta en validation.

Incorporar B requeriría una revisión explícita de alcance, mapping, compatibilidad temporal e identidad experimental antes de adaptar el experimento. No se cambian alineación, duración, pureza ni grupos para rescatarla. La revisión actual queda binaria, sin multiclase provisional ni un nuevo grupo «otras arritmias».

El informe y el JSON históricos de #102, y los siete artefactos versionados de Fase A, mantienen su procedencia. El cambio de este documento altera su hash actual, pero no se actualiza el hash histórico dentro de `construccion_desarrollo_v1.json` o `rhythm_development_build_v1.json`. Para reproducir Fase A se usan las versiones originales de sus fuentes conservadas en `c9a3e68` y en el merge `253f53a`. El dictamen actual es posterior y no se presenta como una decisión ya conocida al construir Fase A.

La futura Fase B de #103 deberá referenciar la identidad de Fase A, este dictamen final, la preparación mínima de #104 y la definición exacta de G2. El cierre de #102 resuelve únicamente el gate de alcance. #103 no está terminada y los dos ajustes RF permanecen sin ejecutar.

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

### Validación histórica del 7 de octubre

- **17 tests específicos superados**, con fixtures sintéticos y sin leer RAW real. A los 14 originales se añaden tres regresiones: imposibilidad temporal pese a superar C2, frontera estricta de 1799/1800 muestras y posibilidad parcial de B sin certificar rejilla o calidad. Se conservan las pruebas de pertenencia sin soporte histórico, disjunción, 201/202, criterios congelados, exclusión de test antes de lectores/hashes, MLII por nombre, desconocidos, unidades de soporte, concentración, ausencias, reproducibilidad y gates pendientes.
- Dos ejecuciones finales del auditor producen JSON idénticos byte a byte en el mismo entorno. Las estadísticas e intervalos conservan los valores de la primera ejecución de #102. El cribado C2/C6 no cambia, y únicamente T/VT cambian de dictamen integral.
- Constancia previa de criterios y guarda independiente de accesos RAW conservadas como evidencia local temporal. Cada ejecución accede únicamente a 74 archivos autorizados de metadata, sin lecturas de test ni `.dat`. El hash de criterios del informe coincide con la predeclaración.
- Respecto al commit `7fa1c37`, solo cambian este informe, el auditor y sus tests. Los 148 archivos versionados restantes mantienen su contenido, incluidos criterios predeclarados, manifiesto, asignación v1, #85, #92–#95, notebooks, backend, frontend y firmware. No se modifican señales, entornos ni memoria académica.
- `git diff --check` sin errores y revisión de enlaces. No se crean nuevos entregables Git en esta revisión. El JSON derivado sigue ignorado.
- Sin nuevas credenciales, capturas privadas, señales ECG, modelos, entornos o artefactos generados incluidos en los entregables Git. El informe JSON derivado permanece local e ignorado.
- El commit `7fa1c37` contiene la primera ejecución. Esta revisión no realiza un nuevo commit, push, PR, merge, modificación remota de GitHub, cierre de issue ni movimiento de Project.

### Validación del cierre del 8 de octubre

- 17 tests de `test_audit_rhythm_development.py` y 40 de `test_build_rhythm_development.py` superados con `.venv-ritmos`: **57/57**. No se modifica código ni tests.
- Comprobación independiente del CSV, manifiesto e índices JSONL derivados, con 42 hashes coherentes. No se reconstruye el dataset ni se recalculan resultados de modelos.
- Snapshot de 158 archivos versionados sobre `253f53a`: únicamente cambia este documento. Fase A de #103, #85, criterios predeclarados, manifiesto original y split mantienen su contenido.
- Sin nuevas lecturas RAW de test o desarrollo, sin consultas de soporte histórico con test, sin entrenamientos y sin instalaciones.
- `git diff --check` y comprobación de enlaces locales sin errores. No se incorporan señales, capturas privadas, artefactos pesados ni credenciales.

Comandos de tests usados en el cierre:

```bash
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_audit_rhythm_development.py' -v
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_build_rhythm_development.py' -v
git diff --check
git status --short
```

## 15. Estado de los criterios de aceptación

La DoD original de S8-01, conservada en el plan del Sprint 08, queda cubierta:

| Criterio original de #102 | Estado | Evidencia |
|---|---|---|
| Tabla de desarrollo con procedencia, predeclaración y dictamen trazable | Cumplido | Apartados 2–7, 9–10, criterios v1 y manifiesto de Fase A. |
| Alcance principal cerrado con soporte efectivo | Cumplido | N/AFIB final, gates AFIB 5/10 superados y B fuera del benchmark común por ausencia de ventanas puras de 10 s en validation. |
| Split/201/202 intactos, test no inspeccionado y etiquetas ajenas no convertidas en N | Cumplido | Apartados 3, 5, 10, 12 y comprobación de integridad del cierre. |
| Dictamen inconcluso explícito si existe bloqueo, sin multiclase provisional | Cumplido | No hay bloqueo de alcance pendiente. Se mantiene un dictamen binario final. Los gates restantes de #103 se distinguen en el apartado 11. |

Lista ampliada de comprobación para este cierre:

| Requisito | Estado | Evidencia |
|---|---|---|
| Manifiesto/asignación v1 verificados | Cumplido | Apartado 3, hashes del apartado 13 y snapshot del cierre. |
| Criterios predeclarados | Cumplido | C1–C6 del apartado 4, configuración y hash sin cambios. |
| Auditoría solo train/validation | Cumplido | Población autorizada, guarda inicial y evidencia Fase A. El cierre consulta solo derivados. |
| Registros, grupos, duración y episodios documentados | Cumplido | Apartados 3, 6 y 7. |
| Cobertura efectiva incorporada desde #103 | Cumplido | Apartado 10, CSV y manifiesto versionados en PR #111. |
| Pérdidas y calidad incorporadas | Cumplido | Apartado 10, pureza, mezcla, pérdidas técnicas y exclusiones conservadas. |
| Ninguna selección usando test | Cumplido | Política del apartado 12 y cero aperturas de test en el manifiesto. |
| Ventanas/sintéticos no contados como sujetos | Cumplido | Recuentos separados por registros/grupos/ventanas. No se usan sintéticos para soporte. |
| Clases aceptadas/descartadas con motivo | Cumplido | Trece etiquetas de desarrollo con dictamen final en el apartado 9. |
| N/AFIB mantenido si no hay evidencia defendible para ampliar | Cumplido | Mapping principal binario y justificación temporal de B. |
| Split intacto | Cumplido | Hash de asignación y snapshot sin cambios. No se regenera. |
| 201/202 intactos | Cumplido | Mismo grupo train, relojes y señales independientes. |
| Ritmos ajenos no convertidos en N | Cumplido | Intervalos retenidos y mapping exclusivamente `(N`/`(AFIB`. |
| Protocolo futuro de test definido | Cumplido para #102 | Apartado 12: freeze previo, evaluación final y reporte fijo de ausencia/limitaciones sin selección. |
| Ningún multiclase provisional habilitado | Cumplido | B fuera del mapping. No hay adicionales aceptadas. |
| Alcance principal final cerrado | Cumplido | Apartados 1, 9 y 11. Preparado para cierre de #102 mediante merge. |

La auditoría no registra horas reales de dedicación del autor ni las sustituye por estimaciones de planificación.

## 16. Siguiente paso

Revisar y fusionar el cierre documental de #102. Después, la continuación de #103 podrá verificar su preparación mínima de #104 y congelar la definición exacta de G2 antes de autorizar los dos ajustes RF. No se inicia #104 ni se ejecutan modelos en este cierre.

**#102 preparada para cierre mediante merge. #103 sigue incompleta, con RF-G2 en 0/2.**
