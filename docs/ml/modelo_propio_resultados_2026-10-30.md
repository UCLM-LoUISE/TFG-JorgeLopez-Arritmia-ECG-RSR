# Modelo propio N/AFIB: resultados e integración

30/10/2026. Los once fits y la verificación de integración han finalizado.
Modelo propio implementado, entrenado e integrado. Objetivo mínimo 0,80 alcanzado
en desarrollo; la eficacia N/AFIB del dispositivo sigue sin referencia independiente.

## Alcance y procedencia

Autorización del autor: `PROMPT_CODEX_MODELO_PROPIO_N_AFIB_MITBIH_ECG_DEVICE_80_85_2026-10-30.txt`.
Base local `67a85c8654eb031c93eee2c3a546c17c1d117ea0`, árbol inicialmente limpio,
rama nueva `feat/modelo-propio-nafib-dos-fuentes`. No se atribuye una consulta
remota a esta auditoría. La entrega se conserva mediante commit local; no se
realiza push ni PR. Véase la nota de conservación al final de este informe.

El [protocolo prospectivo](modelo_propio_protocolo_2026-10-30.md) fija la campaña
independiente `own-nafib-20261030-v1`. SHA-256 del preregistro:
`4e5b8e90d2e9939669e7e99b3d66aa7717af677bcee9e2412fdb42ec426a5e74`.
No se reentrena FCN ni se utiliza Andreotti. C142, sus ocho operaciones consumidas
y su resultado adverso siguen siendo evidencia histórica independiente.

## Modelo y población

Composición propia de ramas Conv1D de tres escalas, proyección, nueve bloques
residuales, agregación temporal y dos logits. Las operaciones son estándar: la
aportación es su composición, contrato de dos fuentes y evaluación controlada.
La [auditoría de fuentes](modelo_propio_fuentes_2026-10-30.md) registra versiones,
licencias y por qué no se trasplantaron aquellas recetas.

Ambas variantes tienen 54.634 parámetros y 193.046.448 MAC Conv/Linear por
ventana. C1 tiene alcance teórico de 161 muestras; C2, 4.177. La ventana está
cerrada antes de inferir; el padding computacional no añade muestras RAW ni
contexto futuro externo. La ablación aísla las dilataciones, no demuestra por
separado el beneficio de cada rama multiescala.

Train: 4.165 ventanas (3.883 N / 282 AFIB), 28 registros y 27 grupos.
Validation: 1.154 ventanas (1.019 N / 135 AFIB), ocho registros y ocho grupos.
201/202 permanecen juntos por sujeto y separados por reloj. Se conservan splits,
origen, ventanas de 10 s y pureza del 100 %. Se usa anotación de ritmo, no etiqueta
de latido N. Mixto, desconocido y otros ritmos no se convierten en N. C3 se omitió
antes de observar resultados.

La auditoría contrastó las 5.319 ventanas con los intervalos materializados y
todas las posiciones candidatas; no volvió a decodificar `.atr`. Evidencia privada
SHA-256 `403f38d2d488694c09ebc61fb935c128ed7f4c350955e5169c517685d9f762a0`.
La auditoría de fuentes documenta una exposición incidental a soportes agregados
históricos de test al leer un JSON demasiado amplio. No se abrieron señales ni
anotaciones crudas de test, no se calcularon nuevas métricas de test y esos
agregados no se usaron para decidir preparación, arquitectura o selección.

## Resultado principal y controles

Se selecciona configuración por media de tres semillas y se conserva **seed42**
como representante; no se sustituye por la semilla con mayor cifra. Cada
checkpoint es el primer máximo estricto de macro-F1 sobre toda validation.
Los rechazos conservan el denominador y nunca se convierten en N.

| Run | Época elegida / ejecutadas | Macro-F1 | Precision AFIB | Recall AFIB | TN / FP / FN / TP |
|---|---:|---:|---:|---:|---|
| C1_seed42 | 6 / 14 | 0.820348 | 0.958904 | 0.518519 | 1016 / 3 / 65 / 70 |
| C1_seed43 | 5 / 13 | 0.926315 | 0.904000 | 0.837037 | 1007 / 12 / 22 / 113 |
| C1_seed44 | 13 / 21 | 0.891912 | 0.907407 | 0.725926 | 1009 / 10 / 37 / 98 |
| C2_seed42 | 12 / 20 | 0.916522 | 0.900826 | 0.807407 | 1007 / 12 / 26 / 109 |
| C2_seed43 | 2 / 10 | 0.756941 | 0.794521 | 0.429630 | 1004 / 15 / 77 / 58 |
| C2_seed44 | 2 / 10 | 0.839536 | 1.000000 | 0.548148 | 1019 / 0 / 61 / 74 |

| Configuración | Media | SD muestral (ddof=1) | Rango | Seed 42 | Todas ≥0,80 / ≥0,85 |
|---|---:|---:|---|---:|---|
| C1 | 0.879525 | 0.054058 | 0.820348–0.926315 | 0.820348 | Sí / No |
| C2 | 0.837667 | 0.079807 | 0.756941–0.916522 | 0.916522 | No / No |

| Run | AFIB en evaluación | AFIB detectadas | Recall AFIB | FP / soporte N | Macro-F1 binario del control |
|---|---:|---:|---:|---:|---:|
| control_201_202 | 111 | 104 | 0.936937 | 118 / 1182 | 0.784572 |
| control_203 | 126 | 93 | 0.738095 | 75 / 874 | 0.784674 |
| control_210 | 169 | 82 | 0.485207 | 9 / 817 | 0.787347 |
| control_217 | 9 | 0 | 0.000000 | 48 / 1013 | 0.485657 |
| control_222 | 2 | 1 | 0.500000 | 20 / 1016 | 0.538262 |

| Grupo validation del artefacto representativo | Soporte N | N→AFIB | Soporte AFIB | AFIB→N | Recall AFIB |
|---|---:|---:|---:|---:|---:|
| mitdb_subject_108 | 179 | 1 | 0 | 0 | No aplica |
| mitdb_subject_116 | 179 | 0 | 0 | 0 | No aplica |
| mitdb_subject_118 | 179 | 0 | 0 | 0 | No aplica |
| mitdb_subject_203 | 0 | 0 | 126 | 58 | 0.539683 |
| mitdb_subject_209 | 161 | 0 | 0 | 0 | No aplica |
| mitdb_subject_212 | 179 | 0 | 0 | 0 | No aplica |
| mitdb_subject_217 | 0 | 0 | 9 | 7 | 0.222222 |
| mitdb_subject_233 | 142 | 2 | 0 | 0 | No aplica |

Las tablas muestran filas de referencia [N, AFIB] y columnas de predicción
[N, AFIB]; TN/FP corresponden a la fila N y FN/TP a AFIB. Los JSON conservan
una tercera columna `unavailable`, igual a cero en los once runs. No hubo rechazos
de preparación: cobertura 100 %, denominadores íntegros. El [CSV público de métricas](modelo_propio_metricas_2026-10-30.csv) conserva precision/recall/F1 por clase,
especificidad, soportes, costes y hashes; los resultados por grupo completos
permanecen en cada result.json.

**C1 se selecciona por media 0,879525.** Cumple 0,80 tanto en media como en seed42
y en las tres semillas. La media supera 0,85, pero **seed42 no alcanza 0,85** y
tampoco lo hacen todas las semillas. Su dispersión 0,054058 sigue siendo relevante.
El representante omite 65/135 AFIB (recall 51,85 %), incluidas 7/9 de 217. El objetivo
macro no debe ocultar esos errores. En el control sin 217 falla 9/9; la dependencia
del sujeto sigue sin resolverse. El control 222 solo contiene dos AFIB: 1/2 no
constituye una estimación sólida. C2 no mejora la media y una semilla cae bajo 0,80.

No se abre otra ronda de ajustes. La evidencia no justifica afirmar que bastan
más épocas: persisten escasez de sujetos AFIB, dependencia del sujeto y cambio
de dominio. Antes de otra campaña conviene revisar representación y generalización
con un protocolo nuevo, conservando estos resultados.

![Macro-F1 por semilla y matriz del representante](figures/modelo_propio_20261030.svg)


Validation ya se ha utilizado para decisiones de desarrollo: no es test
independiente. La desviación entre semillas tampoco es incertidumbre entre
pacientes. Las 126 y nueve ventanas AFIB de 203 y 217 no representan 135 pacientes.

Los cinco controles retiran cada grupo AFIB y seis grupos normales; entrenan el
resto del desarrollo durante 14 épocas fijadas, seed42, sin selección por el
sujeto evaluado. Son análisis posteriores de dependencia del sujeto, **no CV
independiente**. No se utilizan para abrir una nueva búsqueda.

FCN histórica conserva macro-F1 0,695932 / 0,721224 / 0,642639 y la omisión de las
nueve AFIB de 217. La comparación es entre sistemas completos con preparación
distinta; no se reentrena FCN. C142 conserva 4/4 parejas equivalentes, ocho
operaciones, cuatro predicciones N y AFIB→N en 203 entre 10 y 20 s.

## Integración y límites del dispositivo

```mermaid
flowchart LR
  A[MIT-BIH MLII / mV / 360 Hz] --> C[Ventana original de 10 s]
  B[A0 / ADC / reloj observado] --> C
  C --> D[Preparación propia versionada]
  D --> E[Modelo propio seed42 en CPU]
  E --> F[Resultado con fuente, época e intervalo]
  C --> G[RAW, filtro visual, FC y eventos existentes]
  H[Anotación de referencia] --> I[Comparación separada]
  F --> I
```

MIT-BIH conserva 3.600 observaciones nativas. ADC utiliza una rejilla **derivada**
de 360 Hz; no certifica esa frecuencia de adquisición. Solo se interpolan
observaciones contiguas con huecos de hasta 15 ms. El borde izquierdo necesita
observación exacta o antecedente original acreditado; el derecho permite retención
de hasta 15 ms declarada. No se usa amplitud del sucesor exterior. Se rechazan
huecos no soportados, índices contradictorios, saturación, no finitos y constantes.

La receta aplica Butterworth causal orden 2 / 40 Hz, reiniciado por ventana, y zscore
por ventana en float64 antes de float32. No calibra ADC en mV ni transforma una
derivación desconocida en MLII. BatchNorm pertenece a la red, se aprende solo
en entrenamiento y se congela para inferencia.

La aplicación reutiliza consumidor previo a descartes del canvas, cliente y
servicio existentes. Biblioteca local y modelo propio no usan C142. Las etiquetas
de referencia se excluyen del predictor y no deciden elegibilidad técnica.
Modelo: `own-nafib-multiscale-v1`, versión `20261030-v1`, carga explícita y hashes
de protocolo, checkpoint y código. No hay N automática por indisponibilidad.
Softmax no representa probabilidad clínica calibrada; N no excluye otras alteraciones.

La pausa de la biblioteca conserva las predicciones de ventanas ya cerradas,
pero descarta su acumulador parcial y las páginas pendientes. Al reanudar puede
omitirse el intervalo parcialmente reproducido: no se promete continuidad de
análisis a través de esa pausa ni se desplazan las ventanas posteriores. La
regresión reproduce cierres en 0, 10 y 30 s, con omisión del intervalo 20–30 s
si se pausa dentro de él. El historial siempre conserva el soporte de cada salida.

Las capturas archivadas carecen de etiquetas temporales independientes N/AFIB:
**eficacia del dispositivo NO EVALUABLE**, `expected=null`. No se etiqueta por
reposo, FC o predicción. Para evaluar eficacia harían falta registros de ambas
clases con referencia temporal independiente, condiciones documentadas y separación
de participantes o sesiones respecto al ajuste. No se hacen nuevas adquisiciones
humanas ni se valida aislamiento eléctrico o uso médico en esta entrega.

## Evidencias y cuestiones pendientes

Resultados, predicciones, curvas, índices y ledger:
`ml/reports/rhythm_v1/own_nafib_20261030_v1/`.
Checkpoints y manifiesto:
`ml/models/rhythm_v1/own_nafib_20261030_v1/`.
Evidencia privada de ejecución y navegador:
`private/modelo-propio-20261030/`.
Estos directorios quedan ignorados; no se publican señales, pesos, autorizaciones,
diarios ni capturas del navegador.

Presupuesto independiente, sin repetir IDs, reembolsar fallos o borrar el ledger.
Ejecución secuencial con cgroup RAM máxima 2.560 MiB, swap 0 y CPU 400 %; RTX 3060
6 GiB, FP32 sin AMP/TF32. Se distinguirán pruebas artificiales de comprobaciones
con señales archivadas y navegador real.

D02 continúa `PENDING_ACADEMIC_SCOPE_RESOLUTION`, #139 `FREEZE_BLOCKED` y #122
`NOT_PERFORMED/BLOCKED`. La investigación R-R, la localización clínica de R y los
episodios no quedan resueltos por este clasificador. El permiso de desarrollo no
sustituye una aprobación académica ni una validación clínica.

## Auditoría inicial, recursos y reproducibilidad

La revisión comenzó con inventario del checkout, instrucciones locales, grafo
de código y flujos de firmware, MQTT, normalización, ingestión, consumidor,
Replay, servicio y entrenamiento. La referencia anterior pasó 357 pruebas de
frontend y 60 pruebas seleccionadas de backend. No certificaba el detector de
ondas ni la precisión de la FC: conserva sus eventos provisionales y la R aún
no identificada. El nuevo modelo recibe señal, sin utilizar esos eventos como
entradas ni como etiquetas.

Los once fits terminaron sin reintentos: 1.665,45 s para la campaña completa,
RAM máxima observada del grupo 2.000.289.792 bytes, límite 2.560 MiB, swap cero
y ningún OOM. GPU RTX 3060 Laptop de 6 GiB; batch 16, FP32, AMP y TF32
desactivados. El pico de asignación CUDA registrado por run fue aproximadamente
305 MiB; no equivale al consumo total del proceso o del controlador. La ejecución
residentemente en la web utiliza CPU, FP32, batch 1 y cuatro hilos.

Entorno empleado: Python 3.12.3, PyTorch 2.10.0+cu128, NumPy 2.4.4,
SciPy 1.17.1, scikit-learn 1.8.0, WFDB 4.3.1 y Node 22.23.4. Se reutiliza
`ml/requirements-ritmos.lock.txt` y los lockfiles de los dos paquetes web;
no se instalaron las bibliotecas externas propuestas como fuentes.

Secuencia ejecutada por el orquestador privado, bajo el límite global anterior:

```bash
.venv-ritmos/bin/python -B ml/src/rhythm/own_campaign.py preregister
# Para C1 y C2, en orden; semillas 42, 43 y 44:
.venv-ritmos/bin/python -B ml/src/rhythm/own_campaign.py train --run-id C1_seed42
# ... restantes cinco IDs registrados, una sola vez cada uno.
.venv-ritmos/bin/python -B ml/src/rhythm/own_campaign.py select
# Después: control_201_202, control_203, control_210, control_217 y control_222.
.venv-ritmos/bin/python -B ml/src/rhythm/own_campaign.py train --run-id control_201_202
```

El listado completo de once IDs y comandos está en `attempts.json`, en los
metadatos de cada run y en `private/modelo-propio-20261030/run_campaign.py`.
**Esta secuencia documenta la ejecución ya consumida; no debe relanzarse en la
campaña existente.** El ledger rechaza volver a reservar sus IDs. Reproducir
otro entrenamiento requiere una campaña nueva explícita, sin borrar este ledger.
Inspeccionar las métricas, curvas e índices persistidos no consume fits.

El manifiesto de despliegue selecciona C1/seed 42/época 6 y vincula código,
preparación, configuración y pesos. Hashes SHA-256:

| Objeto | SHA-256 |
|---|---|
| `selected.json` | `670a5eb8ccfb4cf76509409f4d975e8fb3efffc0724125dd975c61ef5c84bf23` |
| `C1_seed42/checkpoint.pt` | `a5e55fad1c6b50434151ea4959238b41848073fac2238652b148ca263f3eb182` |
| Especificación de preparación | `058efc1de53b4a617f12548f9dd80be4f2aab70a7047f121834e3bb00d5d9138` |

El exportador revalida los seis resultados de selección y el representante, y
comprueba que no haya intentos en ejecución. La auditoría contrastó aparte los
once resultados. No carga pesos para elegir otra semilla ni sustituye un
manifiesto ya existente. Una modificación
posterior del código vinculado impide cargar el artefacto hasta una nueva revisión
explícita de su integridad. No se sobrescribe el checkpoint para corregir la UI.

## Arranque y comprobación del autor

En esta máquina los artefactos locales ya están preparados. Un clon que contenga
solo Git necesitará también el checkpoint y manifiesto anteriores, el entorno
`.venv-ritmos` y los datos de desarrollo autorizados en sus rutas originales;
el repositorio no los descarga ni fabrica automáticamente.

Backend, en una terminal:

```bash
cd /home/jorgegmen/Documentos/GitHub/TFG-JorgeLopez-Arritmia-ECG-RSR/backend
npm start
```

Frontend, en otra:

```bash
cd /home/jorgegmen/Documentos/GitHub/TFG-JorgeLopez-Arritmia-ECG-RSR/frontend
npm run dev
```

Reiniciar el backend antiguo es necesario para cargar el código nuevo; Vite
actualiza el frontend, pero conviene recargar Chrome en `http://localhost:5173`.
No hace falta arrancar otra aplicación de inferencia: el backend crea el worker
local al pulsar **Cargar modelo propio**.

1. Abrir **Configurar análisis**, seleccionar **Modelo propio N/AFIB ·
   experimental** y pulsar **Cargar modelo propio**. Elegir o cargar el modelo
   no ejecuta una predicción. Si se interrumpe una petición y el worker se cierra,
   **Actualizar estado** permite comprobarlo y volver a cargar explícitamente.
2. En **Replay → MIT-BIH → Elegir registro (48)**, seleccionar un registro de
   desarrollo compatible, por ejemplo 203/MLII, abrirlo y reproducir. Hay 36
   registros de desarrollo accesibles; el nombre histórico del botón no autoriza
   los registros de test. Las predicciones corresponden a ventanas cerradas de
   diez segundos. Consultar **Historial** para ventanas ya superadas por el cursor.
3. En **Capturas / CSV**, cargar una captura existente. La salida usa sus tiempos
   originales y se presenta como experimental, sin referencia N/AFIB. Una ventana
   con hueco o soporte insuficiente sigue siendo no disponible.
4. Pausar, alternar filtro visual y revisar los intervalos del historial. El filtro
   afecta al trazado; no modifica las predicciones ya calculadas. Al cambiar fuente,
   reiniciar o hacer seek se invalida el contexto anterior.
5. Revisar personalmente la presentación, temas y zoom nativo al 200 %. La nueva
   comprobación automatizada no sustituye esa aceptación visual del autor.

La ruta Directo está conectada al mismo consumidor y servicio. Esta entrega se
verifica con MQTT **archivado**, sin conectar personas, sin nuevas capturas y sin
afirmar una prueba física en vivo o una validación del aislamiento del dispositivo.
No se solicita realizar una adquisición humana para revisar el software.

## Regresiones artificiales ejecutadas

Se ejecutaron secuencialmente con límites de RAM agregados para cada grupo de
procesos, CPU 400 %, swap cero y ningún OOM. Las cifras siguientes corresponden
a la última ejecución aplicable, no a la suma de repeticiones.

| Batería | Resultado | Tiempo del grupo | Pico RAM |
|---|---|---:|---:|
| Frontend completo, tras correcciones Chrome | 367 PASS, 0 omitidos | 28,67 s | 235,94 MiB |
| Backend completo | 284 PASS, 0 omitidos | 13,44 s | 442,14 MiB |
| Python nuevo: campaña, preparación, worker y exportador | 38 PASS | 4,43 s | 394,75 MiB |
| Puente #125 | 34 PASS | 0,47 s | 52,45 MiB |
| Puente #142 | 9 PASS | 0,31 s | 28,16 MiB |
| Puente #141 | 6 PASS | 10,74 s | 225,70 MiB |
| Lint frontend | PASS | 0,21 s | 47,12 MiB |
| Build frontend | PASS | 0,47 s | 252,70 MiB |

Total de casos automáticos de estas baterías: **738**. Son pruebas artificiales,
no 738 validaciones clínicas. Además se ejecutó antes del ajuste real un ensayo
artificial de entrenamiento C1/C2 y recarga, con memoria acotada.

Riesgos cubiertos: sujeto/partición y exclusión de test, clases y forma de tensor,
origen/tiempos/bordes, gaps/duplicados/saturación, amplitud del sucesor exterior,
invariancia de lotes, separación de referencia y predictor, pesos y metadatos
contradictorios, STOP, concurrencia, presupuesto, cancelación y reemplazo de
worker, respuestas tardías, carga explícita, pausa, restauración de Replay,
seek/reinicio y continuidad de las funciones existentes del ECG.

Los logs iniciales fallidos se conservan: importación de fixture Python corregida;
backend 283 PASS / 1 FAIL antes de ordenar la verificación de hash del protocolo
antes de su parseo; primeras pruebas Chrome descritas en su apartado. No se
borraron pruebas, no se debilitaron expectativas ni se modificó el entrenamiento
para resolverlos.

Comandos de las baterías, ejecutados dentro del supervisor privado de recursos:

```bash
node frontend/src/lib/runTests.js
node --test --test-concurrency=1 backend/test/*.test.js
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_own_*.py' -v
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p test_mitbih_replay.py -v
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p test_web_replay_bridge.py -v
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p test_analytical_consumer_bridge.py -v
npm --prefix frontend run lint
npm --prefix frontend run build
```

Los valores de RAM proceden de `memory.peak` del cgroup; no del resumen de
`systemd-run`, que mostró cifras menores incompatibles con el grupo real.

## Verificación con señales reales archivadas y Chrome

Esta sección utiliza señales reales existentes y el checkpoint entrenado nuevo;
no fixtures ni predicciones fabricadas. El frontend y backend productivos se
arrancaron en puertos de revisión 5178/4200, con Chrome real automatizado por CDP,
sin conectar MQTT ni adquirir nuevas señales de personas. El modo de revisión
deshabilita el API de capturas y usa un CSV local verificado del archivo existente.

Las proyecciones de `session_017` (33.450 filas) y `session_019` (5.266) conservan
exactamente valor, tick e índice. Se verificaron salidas semánticas con lotes
1/10/32/todo, Replay y buffer visual limitado a siete muestras. Se conservan los
dos huecos de 017, su cola incompleta y la cola incompleta de 019. No se concatenan
ni reparan los periodos ausentes. En 017 se obtienen 16 ventanas listas, dos con
gap y una cola incompleta; en 019, dos listas y una cola incompleta.

El primer intervalo listo de 017 se recorrió además desde sus mensajes originales
mediante `normalizeEcgMessage → ingestMessage(sourceType=live) → researchService
→ own_worker`. Su soporte, muestras y antecedente son iguales a los de Replay,
con identidades de procedencia distintas. La predicción individual permanece en
la evidencia privada; no existe referencia que permita evaluar su acierto.
La cadencia observada de esa
ventana fue 190,019 lecturas/s, no una certificación física de 200 Hz.

Chrome final, 1.649×1.000 píxeles: **PASS**. Verificó carga explícita sin forward,
catálogo de 36 registros de desarrollo, reproducción, dos fuentes, historial,
pausa, OFF→ON→OFF, cambio de modo y reinicio. La cuarta respuesta HTTP real se
retuvo sin modificarla y se liberó después del cambio a Directo: fue descartada.
No hubo peticiones adicionales, errores de consola, overflow horizontal ni
doble scroll en los diálogos inspeccionados. Zoom nativo 200 %: no ejecutado.

El recorrido final completó cuatro operaciones: dos sobre MIT-BIH de desarrollo
y dos sobre captura archivada. Los intervalos, referencias y predicciones
individuales se conservan en las evidencias privadas. El tiempo de preparación
y forward CPU estuvo entre 9,37 y 12,72 ms.

Las latencias son cuatro mediciones de preparación y forward residente; no son
percentiles de producción ni incluyen diez segundos de adquisición, cierre,
carga inicial de pesos, cola, red o renderizado. La ruta Directo archivada tardó
35,31 ms en el servicio, incluidos sus controles, con 1,83 ms de preparación y
15,07 ms de forward. RAM del grupo Chrome/backend/frontend: 1.126,11 MiB;
del servicio Directo aislado: 662,38 MiB. Todos sin OOM.

Las cuatro solicitudes exactas de Chrome se ejecutaron después en una referencia
offline independiente, CPU/FP32/batch 1/cuatro hilos: **4/4 equivalentes**, hashes
de tensor, logits, scores y clase idénticos, `atol=0`, `rtol=0`. No se modificaron
pesos ni RAW. La primera ventana ADC también coincide exactamente entre la ruta
Directo archivada y Replay. Esto prueba integración numérica, no eficacia clínica.

Se preservan todos los intentos de navegador:

- Primer intento: límite de procesos insuficiente para Chrome; cero forwards.
- Segundo: selector de la prueba apuntaba a un botón de un diálogo oculto;
  cero forwards. Se corrigió el selector, sin cambiar la aplicación.
- Tercero: reveló que pausar la biblioteca borraba el historial del modelo propio;
  dos forwards completados. Se separó pausa de cambio de fuente/seek y se añadió
  una regresión.
- Cuarto: cuatro forwards completados; al volver a Replay pausado, reconstruir
  el prefijo intentaba reenviarlo al modelo. El quinto intento fue bloqueado antes
  de HTTP. Se añadió contexto de reconstrucción al hook y se omitió únicamente
  el envío al modelo propio durante esa reconstrucción. El consumidor #141 y las
  ventanas originales siguen reconstruyéndose; play explícito envía las nuevas.
- Quinto: recorrido completo PASS con cuatro forwards. Las verificaciones
  separadas añadieron cuatro forwards offline y uno de Directo archivado. El journal nuevo conserva **15 RESERVED y
  15 COMPLETED** en total, incluidos los de intentos UI fallidos. Ninguno pertenece
  a C142. No se borró ni devolvió consumo.

Evidencia local, bajo `private/modelo-propio-20261030/`:

| Evidencia | SHA-256 |
|---|---|
| `browser-real-1793359745614691832/checks.json` | `2b1e0dafcb2ac7adbb3a85a030b0ee8ccb94efaa5de3d608105d962d8c61f84a` |
| `browser-offline-equivalence.json` | `4355e88bb89ed3b160e261214c4f5ab69f99396988b47de595798468c820d741` |
| `archived-live-service.json` | `30c7024741992916a0c33629253952f95e07faeddc9e61d8a46b51fba76ef1aa` |

## Dictamen y aceptación pendiente

| Aspecto | Estado exacto |
|---|---|
| Modelo propio | IMPLEMENTADO, entrenado e integrado; once fits terminados |
| Objetivo MIT-BIH en desarrollo | 0,80 ALCANZADO: media C1 0,879525, seed 42 0,820348, rango 0,820348–0,926315. 0,85 solo en media y dos semillas; persisten variabilidad y falsos negativos |
| ecg-device, funcionamiento técnico | VERIFICADO con capturas existentes en Replay y ruta Directo archivada; no nueva adquisición ni prueba física en vivo |
| ecg-device, eficacia N/AFIB | NO EVALUABLE sin etiquetas temporales independientes |
| ECG, FC y R-R | Regresiones automáticas PASS; RAW/filtro/FC/eventos preservados. Localización clínica de R, exactitud de FC y valor incremental de R-R siguen abiertos |
| Test reservado | NO EJECUTADO; sin señales ni nuevas métricas. Incidencia de metadatos agregados documentada en auditoría |
| Andreotti | NO UTILIZADO en esta campaña |
| Uso clínico | NO VALIDADO POR ESTA CAMPAÑA |

Pendiente del autor: revisión visual de los recorridos descritos, incluido zoom
nativo 200 %, y aceptación del alcance experimental con sus resultados adversos.
No hace falta otro fit para completar esta entrega. Una futura mejora predictiva
necesita otra hipótesis y campaña; no se modifica esta selección tras los controles.
D02, #139 y #122 conservan sus estados pendientes y bloqueados indicados arriba.

## Git y reversión

Se comprobaron otra vez los 86 hashes protegidos de la referencia inicial: ninguno
cambió, incluidos firmware, estimador de pulso, configuraciones científicas y
ledger histórico. El estado C142 conserva SHA-256
`15ebbe7f7cfac42415d9ff2955011ba4f8b486b1682805ad6af945fca9cb2e3f`.
No se modificaron splits, normalizador FCN ni pesos históricos. Esta comprobación
no afirma un hash inicial de todos los binarios históricos: se delimita al
inventario protegido, a C142 y a los cambios efectivamente realizados.

Al terminar las verificaciones originales, la rama seguía en la base indicada,
con el índice vacío y sin commit. `git diff --check` no detectó errores. La
conservación posterior se documenta abajo. No se consultó ni modificó el remoto.
Código y documentación públicos se separan de datos, pesos,
autorizaciones, diarios, logs y capturas privadas, que permanecen ignorados.

Para desactivar la nueva inferencia sin borrar evidencia, seleccionar otro motor
y reiniciar el backend. Para retirar el código posteriormente, guardar primero
el diff y los archivos nuevos y revisar esta lista de cambios; no usar
`reset --hard` ni `clean`, ni borrar los artefactos locales. Un checkout separado
de la base permite comparar sin sobrescribir esta entrega. No se aplica reversión
automática ni se sustituyen resultados adversos.

### Inventario público de la entrega

38 archivos: 20 nuevos y 18 modificados.
`M` = modificado respecto a la base; `A` = añadido en esta entrega.

```text
M backend/src/research/researchRouter.js
M backend/src/research/researchService.js
M docs/ml/README.md
M frontend/src/App.jsx
M frontend/src/components/InferencePanel.jsx
M frontend/src/components/LibraryRhythmPanel.jsx
M frontend/src/hooks/useEcgReplay.js
M frontend/src/hooks/useInferenceService.js
M frontend/src/hooks/useMitbihLibrary.js
M frontend/src/lib/analyticalConsumer.js
M frontend/src/lib/ecgHooksIntegration.test.js
M frontend/src/lib/inferenceClient.js
M frontend/src/lib/inferencePresentation.js
M frontend/src/lib/inferenceServiceStatus.test.js
M frontend/src/lib/mitbihDemo.js
M frontend/src/lib/mitbihLibrary.js
M frontend/src/lib/mitbihLibrary.test.js
M frontend/src/lib/runTests.js
A backend/src/research/ownModelExecutor.js
A backend/test/ownInference.test.js
A docs/ml/figures/modelo_propio_20261030.svg
A docs/ml/modelo_propio_fuentes_2026-10-30.md
A docs/ml/modelo_propio_metricas_2026-10-30.csv
A docs/ml/modelo_propio_protocolo_2026-10-30.md
A docs/ml/modelo_propio_resultados_2026-10-30.md
A frontend/src/lib/ownInference.test.js
A frontend/src/lib/ownModelWindow.js
A ml/configs/rhythm_v1/own_nafib_20261030_v1.json
A ml/src/rhythm/own_campaign.py
A ml/src/rhythm/own_export.py
A ml/src/rhythm/own_model.py
A ml/src/rhythm/own_preparation.py
A ml/src/rhythm/own_worker.py
A ml/tests/run_own_training_fixture.py
A ml/tests/test_own_campaign.py
A ml/tests/test_own_export.py
A ml/tests/test_own_model_preparation.py
A ml/tests/test_own_worker.py
```

### Conservación local v1 — 30/10/2026

El encargo de conservación posterior mantiene el comportamiento de esta entrega
y autoriza únicamente su commit local, sin publicación. Se contrastaron los
resultados agregados y logs persistidos: once fits, C1/seed 42/época 6, macro-F1
0,820348 frente a media C1 0,879525; 70/135 AFIB detectadas por el representante
(65 omitidas, sensibilidad 51,85 %) y 0/9 en el control separado de 217.
Las 738 pruebas, lint, build y Chrome son evidencias de la ejecución anterior,
no pruebas repetidas durante la conservación. Los hashes de los 37 archivos
públicos restantes coinciden con el inventario final probado; solo se ajustó este
informe para conservar el estado y retirar del documento público las predicciones
individuales de la nueva integración. Su detalle sigue en la evidencia privada.

Se copiaron y verificaron por SHA-256 **270 archivos (61.947.764 bytes)**:
los once checkpoints, `selected.json`, configuración, prerregistro, ledger,
metadatos de ventanas, predicciones, resultados y evidencias de ejecución,
incluidos intentos fallidos. Otros **46 archivos (275.510.383 bytes)** quedan
inventariados en su ubicación original: las 36 señales materializadas de
desarrollo, dos cachés, dos capturas archivadas y seis proyecciones derivadas.
El manifiesto privado distingue las copias de los inventarios, vincula sus hashes
y documenta la reconstrucción y sus límites:
`private/modelo-propio-preservacion-v1-20261030T124013Z/manifest.json`.
No faltan archivos esenciales de la lista delimitada de conservación.

La copia está en el mismo disco: no sustituye una copia externa ni garantiza
recuperación frente a pérdida del almacén original. No se deserializaron pesos,
ejecutaron forwards, entrenamientos o nuevas adquisiciones, ni se abrieron señales
del test reservado. Se verificaron de nuevo los 86 hashes protegidos y el estado
C142. La revisión visual del autor, incluido zoom nativo al 200 %, sigue pendiente;
este commit no equivale a su aceptación ni cambia D02, #139 o #122. La mejora de
AFIB y Andreotti quedan fuera de esta intervención. El SHA definitivo, contenido
del commit y comprobaciones de cierre se registran después en `commit-receipt.json`
dentro de la misma carpeta privada, evitando una referencia circular en el commit.
