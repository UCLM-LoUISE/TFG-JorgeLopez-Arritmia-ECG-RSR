# E2 · Protocolo de selección de tres demostraciones N/AFIB

Fecha de congelación de la selección: **4 de noviembre de 2026**. Base: `develop`
`94575bc`, con E1 integrado mediante PR #160. Rama: `feat/demo-ritmos-n-afib-e2`.

## Propósito y límites

Preparar tres recorridos continuos de MIT-BIH Arrhythmia Database (`mitdb/1.0.0`)
para mostrar la referencia anotada y observar la respuesta real de V3. Esta
selección utiliza únicamente particiones, canal, reloj, anotaciones originales y
su procedencia. No utiliza amplitudes, scores ni aciertos nuevos o archivados.
Son datos de desarrollo utilizados en el proyecto; la selección sin consultar
predicciones no convierte la demostración en una evaluación independiente.

La palabra N designa el **ritmo anotado `(N`**, no el símbolo N de un latido ni
la ausencia de cualquier anomalía cardíaca. AFIB se obtiene de `+`/`aux_note`
`(AFIB`. NOD, AFL, VT, otros ritmos y cobertura desconocida se conservan como tales.
El recorte recupera el último cambio de ritmo anterior al inicio, conserva los
ticks originales y no concatena segmentos.

## Permisos y comprobación de las fuentes

Se leyeron primero `rhythm_protocol_v1.json` y `mitbihCatalog.json`: 28 registros
train y 8 validation, **36 registros / 35 grupos**. Solo después se abrieron sus
cabeceras HEA y anotaciones ATR. El test (101, 105, 111, 114, 213, 219, 221, 231)
y los excluidos (102, 104, 107, 232) no se abrieron para esta selección.

El manifiesto acredita que **201 y 202 son el mismo participante**:
`mitdb_subject_201_202`. Los demás grupos siguen la correspondencia documentada;
no son identificadores clínicos inferidos.

Las 36 parejas HEA/ATR coinciden con sus hashes del catálogo y del bundle de
desarrollo. Sus episodios regenerados desde ATR son idénticos a `intervals.jsonl`.
No se ha leído DAT en el inventario. Los hashes DAT de las tablas proceden de los
manifiestos; el servicio debe verificarlos al leer la señal para la demostración.

Todos los elegibles tienen MLII en canal 0, mV, 360 Hz y 650 000 muestras
(**1805,555556 s**). Son registros WFDB simples, con reloj de índices continuo.
El inventario rechaza cabeceras multisegmento y huecos/solapamientos entre episodios;
no extrapola una etiqueta a través de ellos. Esta comprobación no acredita la
calidad ni continuidad de amplitudes: el adaptador productivo comprueba las muestras
al reproducir. La cobertura anterior al primer cambio de ritmo permanece desconocida.

| Fuente | SHA-256 |
| --- | --- |
| `backend/src/research/mitbihCatalog.json` | `c1c4c9b1f7861db00f93c048188d542a4aa65e21e4b9f1d48852a8dc45d41a52` |
| `ml/data/manifests/mitbih_original.json` | `fe305b3f1d7dbb752e7f5b47afec7d667639ce53349cab0bfb418c9bea00b0e9` |
| `ml/data/manifests/rhythm_development_build_v1.json` | `22e5a08a7bcd01e95cb4ccd105bc4e886f749cab5c80f28a1a841f31e4841607` |
| `ml/data/processed/rhythm_v1/development_build_v1/intervals.jsonl` | `a3220b88fa732e11827e46f763f972d42fb9d5c97a02f7ed84684f3c6fd0f1b0` |
| `ml/data/splits/mitbih_original/rhythm_protocol_v1.json` | `28459b8816b6fd50f7a2c4d0860001f6488f4273b93f7c99b9f814311807af6c` |

## Regla fijada antes de inferir

Regla `e2_annotation_selection/1.0.0`, reproducible en
`scripts/inventory_e2_mitbih.py`:

1. **A:** menor ID entre registros cuya cobertura conocida sea exclusivamente N;
   primeros 40 s completos alineados después de la primera anotación N.
2. **C:** buscar en todo el desarrollo secuencias consecutivas N→AFIB→N con al menos
   una ventana pura de cada estado sobre origen cero y paso de 10 s. Si existiesen,
   elegir el recorrido mínimo que cubra los tres estados, desempatando por ID/tiempo.
   Si no existen, conservar el recorrido ya documentado 201 [450,550) s con NOD.
3. **B:** excluir los grupos utilizados en A/C; elegir el episodio AFIB continuo
   más largo, desempatar por ID/inicio y tomar sus primeros 40 s completos alineados.

La selección y el inventario quedan en `private/demo-n-afib-e2/`, fuera de Git.
El generador rechaza sobrescribir evidencia congelada que tenga contenido diferente.
No se sustituirá ningún caso después de conocer su resultado.

| Evidencia técnica | SHA-256 |
| --- | --- |
| `annotation-inventory.json` | `b9aeef0d4f4c0c7053e8f0ef52685534cdb22ab1126674bdf0ff95861fe4d660` |
| `annotation-selection.json` | `f84a6c073c60e1e73a514dd495c5a53d8f49fdfa0e60e35e0fbe8d0754b4b071` |

## Casos seleccionados

| Caso | Registro / grupo | Split | Intervalo original | Ticks [inicio,fin) | Referencia | Ventanas |
| --- | --- | --- | --- | --- | --- | ---: |
| A · Caso N | 100 / mitdb_subject_100 | train | 00:10–00:50 · 40 s | [3600,18000) | N | 4 |
| B · Caso AFIB | 210 / mitdb_subject_210 | train | 18:40–19:20 · 40 s | [403200,417600) | AFIB | 4 |
| C · Caso mixto | 201 / mitdb_subject_201_202 | train | 07:30–09:10 · 100 s | [162000,198000) | N→AFIB→NOD→N | 10 |

Los tres casos son de participantes distintos. A tiene cobertura conocida N en
[18,650000) ticks, con 18 ticks iniciales desconocidos. B está contenido en el
episodio AFIB [400544,596913) ticks, 1112,622222–1658,091667 s, de 545,469444 s.
**210 no es un registro íntegramente AFIB:** también contiene B, T y VT; la etiqueta
AFIB corresponde al recorte seleccionado. C incluye estas referencias exactas:

| Referencia C | Ticks originales del episodio | Segundos originales |
| --- | --- | --- |
| N | [138552,171815) | 384,866667–477,263889 |
| AFIB | [171815,185068) | 477,263889–514,077778 |
| NOD | [185068,188387) | 514,077778–523,297222 |
| N | [188387,199610) | 523,297222–554,472222 |

El recorte C conserva la parte de estos episodios que solapa [450,550) s. Es una
vuelta a N **con ritmo nodal intermedio**, que debe permanecer visible.

### Ventanas previstas y presupuesto técnico

Se mantienen contexto 10 s, salto 10 s, origen 0, 3600 ticks por ventana. La vista
5/8/10/20 s no modifica estas entradas. Los recortes elegidos no tienen cola
incompleta: no se rellena ninguna entrada ni se necesita señal posterior al final.

| Caso | Ventanas originales, segundos | Referencia prevista |
| --- | --- | --- |
| A | 10–20; 20–30; 30–40; 40–50 | N; N; N; N |
| B | 1120–1130; 1130–1140; 1140–1150; 1150–1160 | AFIB; AFIB; AFIB; AFIB |
| C | 450–460; 460–470; 470–480; 480–490; 490–500 | N; N; mixta N/AFIB; AFIB; AFIB |
| C | 500–510; 510–520; 520–530; 530–540; 540–550 | AFIB; mixta AFIB/NOD; mixta NOD/N; N; N |

Una pasada a 1×: **18 operaciones completas del ensemble / 54 forwards de miembros**
y 180 s de señal en total. Son 15 ventanas puras binarias (8 N, 7 AFIB) y 3 mixtas.
Las mixtas conservan su secuencia de etiquetas y no reciben un FP/FN binario.
Este presupuesto corresponde a la comprobación de E2; no cambia las restricciones
existentes del uso manual del modelo. Fallos, operaciones parciales, cancelaciones
y reutilizaciones se registrarán aparte, sin confundir solicitudes con forwards.

### Alternativas consideradas

- **115:** permitido, cobertura conocida solo N. Cumple A, pero 100 gana el desempate
  por ID; no se inspeccionó el resultado del modelo para elegir.
- **202, primer N→AFIB→N:** AFIB [411338,416822) dura 15,233333 s, sin una ventana
  pura en rejilla 10 s/origen 0. El recorrido [1130,1175) s da N, mixta, mixta, N
  y cola de 5 s; no se fabrica la ventana [1145,1155).
- **202, segundo N→AFIB→N:** N [416822,423479), AFIB [423479,464994), N
  [464994,468678). Hay 1/11/0 ventanas puras por estado: no cumple la vuelta N
  pura, aunque el episodio AFIB sea largo. El siguiente episodio comienza después.
- **201:** no tiene N→AFIB→N directo; el caso documentado conserva NOD y sí contiene
  ventanas completas de ambos estados N/AFIB y de N posterior. Se elige como alternativa.
- **222:** sus episodios AFIB aparecen entre otros ritmos; no hay triple directo
  N→AFIB→N. El episodio AFIB más largo dura 25,597222 s, insuficiente para B de 40 s.
- **203 y 217:** contienen AFIB, pero no N anotado. Son alternativas de B más cortas
  que el episodio elegido de 210; no sirven para el contraste C.
- **221:** es test según la partición vigente y no se ha abierto. Su descripción
  pública no autoriza utilizarlo en esta entrega.

No existe entre los 36 registros permitidos un N→AFIB→N directo que cumpla una
ventana pura de cada estado bajo la política vigente. Este resultado se obtiene
de anotaciones, no de predicciones.

## Inventario resumido completo

Canal, unidad, frecuencia y duración comunes se indican arriba. `Desconocido` es
cobertura inicial sin ritmo acreditado. Las columnas máximas son duración del
mayor episodio continuo de cada ritmo, no duración acumulada. El JSON técnico
conserva todos los episodios con límites exactos, incluida la cobertura de otros ritmos.

| Registro | Split | Grupo | Ritmos conocidos | Desconocido, s | N máximo, s | AFIB máximo, s |
| --- | --- | --- | --- | ---: | ---: | ---: |
| 100 | train | mitdb_subject_100 | N | 0.050000 | 1805.506 | 0.000 |
| 103 | train | mitdb_subject_103 | N | 0.058333 | 1805.497 | 0.000 |
| 106 | train | mitdb_subject_106 | B, N, T, VT | 0.636111 | 536.511 | 0.000 |
| 108 | validation | mitdb_subject_108 | N | 0.063889 | 1805.492 | 0.000 |
| 109 | train | mitdb_subject_109 | N | 0.050000 | 1805.506 | 0.000 |
| 112 | train | mitdb_subject_112 | N | 0.041667 | 1805.514 | 0.000 |
| 113 | train | mitdb_subject_113 | N | 0.061111 | 1805.494 | 0.000 |
| 115 | train | mitdb_subject_115 | N | 0.122222 | 1805.433 | 0.000 |
| 116 | validation | mitdb_subject_116 | N | 0.483333 | 1805.072 | 0.000 |
| 117 | train | mitdb_subject_117 | N | 0.200000 | 1805.356 | 0.000 |
| 118 | validation | mitdb_subject_118 | N | 0.036111 | 1805.519 | 0.000 |
| 119 | train | mitdb_subject_119 | B, N, T | 0.088889 | 155.717 | 0.000 |
| 121 | train | mitdb_subject_121 | N | 0.100000 | 1805.456 | 0.000 |
| 122 | train | mitdb_subject_122 | N | 0.047222 | 1805.508 | 0.000 |
| 123 | train | mitdb_subject_123 | N | 0.069444 | 1805.486 | 0.000 |
| 124 | train | mitdb_subject_124 | IVR, N, NOD, T | 0.277778 | 405.414 | 0.000 |
| 200 | train | mitdb_subject_200 | B, N, VT | 0.186111 | 121.939 | 0.000 |
| 201 | train | mitdb_subject_201_202 | AFIB, N, NOD, SVTA, T | 0.166667 | 216.328 | 378.239 |
| 202 | train | mitdb_subject_201_202 | AFIB, AFL, N | 0.508333 | 1142.097 | 230.442 |
| 203 | validation | mitdb_subject_203 | AFIB, AFL, T, VT | 0.038889 | 0.000 | 292.875 |
| 205 | train | mitdb_subject_205 | N, VT | 0.041667 | 620.783 | 0.000 |
| 207 | train | mitdb_subject_207 | B, IVR, N, SVTA, VFL, VT | 0.025000 | 1251.708 | 0.000 |
| 208 | train | mitdb_subject_208 | N, T | 0.025000 | 524.336 | 0.000 |
| 209 | validation | mitdb_subject_209 | N, SVTA | 0.233333 | 660.944 | 0.000 |
| 210 | train | mitdb_subject_210 | AFIB, B, T, VT | 0.036111 | 0.000 | 545.469 |
| 212 | validation | mitdb_subject_212 | N | 0.347222 | 1805.208 | 0.000 |
| 214 | train | mitdb_subject_214 | N, T, VT | 0.052778 | 300.483 | 0.000 |
| 215 | train | mitdb_subject_215 | N, VT | 0.113889 | 1050.675 | 0.000 |
| 217 | validation | mitdb_subject_217 | AFIB, B, P, VT | 0.283333 | 0.000 | 49.689 |
| 220 | train | mitdb_subject_220 | N, SVTA | 0.000000 | 583.839 | 0.000 |
| 222 | train | mitdb_subject_222 | AB, AFIB, AFL, N, NOD, SVTA | 0.047222 | 543.789 | 25.597 |
| 223 | train | mitdb_subject_223 | B, N, T, VT | 0.266667 | 440.692 | 0.000 |
| 228 | train | mitdb_subject_228 | B, N | 0.075000 | 257.286 | 0.000 |
| 230 | train | mitdb_subject_230 | N, PREX | 0.083333 | 212.278 | 0.000 |
| 233 | validation | mitdb_subject_233 | B, N, T, VT | 0.008333 | 270.047 | 0.000 |
| 234 | train | mitdb_subject_234 | N, SVTA | 0.144444 | 933.967 | 0.000 |

## Reproducir el inventario y sus pruebas

```bash
.venv/bin/python scripts/inventory_e2_mitbih.py
python3 -m unittest discover -s scripts -p test_inventory_e2_mitbih.py -v
```

Inventario ejecutado con WFDB 4.3.1: 36/36 parejas HEA/ATR y episodios verificados.
Pruebas sintéticas: **7/7**; cubren estado previo al recorte, inicio desconocido,
rejilla original, cola incompleta, NOD/ventanas mixtas, huecos/solapamientos y
selección determinista. No ejecutan modelos ni abren el dataset.

## Congelación de la ejecución

Antes del primer forward de E2 se han comprobado los metadatos de
`ml/models/rhythm_v1/own_nafib_20261030_v3_local/selected.json` y
`decision-policy.json`, sin leer resultados archivados ni cargar checkpoints.
La carga productiva debe acreditar las huellas de los pesos antes de inferir.

| Elemento | Identidad congelada |
| --- | --- |
| Modelo | `own-nafib-c1-mean3-v3` · `20261030-v3-local` |
| Servicio | `own-nafib-service/3.0.0` |
| Manifiesto (bytes del archivo) | `81646069249c26cef651758791aaceddda439f25f44b021f07f434363d6b9276` |
| Ensemble | `d892fdde6af90747b5ae8fe13ed942b9d9fae98b699032f0b7b5ec2f96da01b0` |
| Preparación | `own_nafib_grid360_lowpass40_window_zscore/1.0.0` |
| Huella preparación | `058efc1de53b4a617f12548f9dd80be4f2aab70a7047f121834e3bb00d5d9138` |
| Política | `own-nafib-c1-mean3-v3/local-academic/20261030` |
| Huella semántica política | `cfa878fe989e21c377e912cecac08c6aa6b2851720a9b74ac21785cac6ed41d4` |
| Política (bytes del archivo) | `351f5d5055a79707e5bf92f8e06d46658a48b051c880b727dc35e31809e692b1` |

Tres miembros CNN C1, mismos pesos residentes que en V3:

| Semilla | Época | SHA-256 del checkpoint esperado |
| ---: | ---: | --- |
| 42 | 6 | `a5e55fad1c6b50434151ea4959238b41848073fac2238652b148ca263f3eb182` |
| 43 | 5 | `67dd1104bb1bbbc58e1e0f090baaa98f7b3d00262b1f08dadff3f763ff9e80f5` |
| 44 | 13 | `c73eff41262ed98fd81bffb06e51cb2b24dd75b3654fd4f0dfe3d68a3af96ea8` |

La puntuación combinada es `math.fsum([float(s42), float(s43), float(s44)]) / 3.0`.
Se declara AFIB solo si supera estrictamente `0.21533401574318606`; igualdad
produce N. No se cambia preparación, normalización, política temporal ni umbral.

La congelación ejecutable consta en `private/demo-n-afib-e2/execution-freeze.json`
(SHA-256 `387c52291de45bf914a20c8d326dd0859823a81d3f49862b43baa844943cc047`), que vincula selección, inventario, script, modelo,
miembros y presupuesto. En el momento de escribirla: **0 operaciones E2**.

La pasada autorizada conserva 1×, 18 operaciones/54 forwards previstos y STOP
manual prioritario. Cualquier fallo técnico se documentará antes de justificar
una repetición idéntica. No se repite ni sustituye un caso por desacuerdo del modelo.
Los resultados, disponibilidad y FP/FN observados se añadirán a la guía de
comprobación, separados de este protocolo previo; las 3 ventanas mixtas no reciben
una etiqueta binaria de acierto/fallo.
