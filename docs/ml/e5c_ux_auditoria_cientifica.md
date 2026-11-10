# E5-C UX · Conservación y auditoría científica

Fecha: 10/11/2026. Refinamiento de presentación posterior a E5-C. Se mantienen
**V3, C2, FCN y TCN**, sus decisiones nativas y la política fija existente.
No se añade un quinto experto ni se presenta el comité como superior o validado
clínicamente. Esta revisión utiliza archivos históricos; **cero nuevas cargas
de modelos, inferencias, atribuciones, entrenamientos, calibraciones o búsquedas
de pesos**.

## 1. Base, alcance y trazabilidad

Base local verificada: `2c98a3d3d7c889cc8669ac0ebedd5ffe20555dd6`.
Sus dependencias E5-B `5cc99df496717c561487315818f51dcd3e116f9a` y E5-A
`bd2faf43b0a6fa094136bc1afe5bd5bacc7ec728` son antecesoras de HEAD. Esto no
acredita su integración remota en `develop`. Rama de refinamiento:
`feat/e5c-ux-criterio-expertos-final`. La instrucción de aquella revisión exigía
entregar sin staging, commit, push, PR ni merge. Es un registro histórico;
la autorización posterior de cierre permite commits selectivos tras verificarlos.

La primera carpeta privada, preservada como evidencia histórica, es
`private/e5c-ux-criterio-expertos/revision-20261110-01/science/`:

| Archivo nuevo | Función |
|---|---|
| `protection-before.json` | 1.038 SHA-256 de evidencias anteriores, código científico, configuraciones, políticas y bytes de artefactos; valida también las 261 evidencias protegidas del cierre E5-C. |
| `reuse-protocol.json` | Protocolo previo de auditoría archivada y verificación visual sin forwards. |
| `audit.py` | Reproductor con biblioteca estándar: inventario, unión por identidad de soporte, recuentos y conservación. No importa runners, PyTorch ni deserializadores. |
| `audit-receipt.json` | Cifras históricas preservadas, recuentos descriptivos por pares y hashes de entradas. |
| `candidate-contracts-receipt.json` | Revalidación por bytes de seis artefactos/configuraciones y lectura de tres recibos históricos de recarga. |
| `preservation-after.json` | Verificación posterior del manifiesto y del diario original, sin reescritura de evidencias. |

El manifiesto excluye archivos de adquisición `.dat`, `.atr` y `.hea`, capturas
personales y señales RAW. No se leen cargas del test reservado. Sí se verifican
los bytes de checkpoints ya inventariados, sin deserializarlos. Los archivos
originales permanecen en sus carpetas y conservan sus autores, versiones y
recibos; los derivados nuevos no se atribuyen retroactivamente al código antiguo.

La auditoría reproduce una lectura descriptiva, no otra campaña científica:

```bash
python3 private/e5c-ux-criterio-expertos/revision-20261110-01/science/audit.py verify --receipt preservation-final.json
```

El destino debe ser nuevo: todas las salidas del reproductor se crean de forma
exclusiva. La fase `freeze` ya se ejecutó; no se debe repetir para sustituir la
línea base. La fase `audit` deriva solo recuentos de etiquetas existentes.

## 2. Presupuesto real conservado

Se consultó `technical/ledger.sqlite` de E5-C con SQLite en modo de solo lectura.
El SHA del archivo se comprobó antes y después de leerlo. Resultado:

- Techo histórico: **300 invocaciones individuales** de checkpoints.
- Reservadas: **225**; invocadas: **225**.
- Operaciones: **22 COMPLETED**; ninguna pendiente ni reserva sin invocar.
- Remanente: **75**; consumo nuevo de este refinamiento: **0**.

El protocolo de reutilización asigna **cero forwards nuevos**. Las comprobaciones
visuales pueden presentar decisiones auténticas archivadas en un entorno de
transporte simulado. Son reutilización de evidencia, no una nueva ejecución
integral del modelo. Los estados de interfaz artificiales se identifican aparte.
Abrir detalles, historial o cambiar de tema no justifica nuevos forwards.

Este diario corresponde a una campaña técnica explícita. No contabiliza como
parte de esa campaña toda utilización cotidiana que el usuario haga de la
aplicación. Tampoco autoriza a reiniciar el contador, reembolsar intentos ni
consumir automáticamente las 75 invocaciones restantes.

## 3. Población comparable

Las etiquetas nativas de TST, SVM-RBF G2, LightGBM G2 y los cuatro bloques
actuales están disponibles sobre los mismos **1.154 soportes**: 1.019 N y
135 AFIB, ocho participantes, solamente dos con AFIB. Son ventanas puras de
10 s, MLII, mV, 360 Hz, reloj original, de la validación histórica reutilizada
durante el desarrollo. No representan todos los registros ni todos los ritmos
de MIT-BIH, y no son una evaluación independiente de test.

La unión usa el identificador físico de cada soporte, con comprobaciones de
fuente, canal, unidad, frecuencia, longitud y población. Nunca usa la posición
de fila entre archivos. Los nuevos recuentos frente a V3 coinciden con los
recuentos ya archivados en E5-A; no se modifica ninguna predicción.

## 4. Auditoría de los tres candidatos

| Candidato | Macro-F1 histórica | Sensibilidad AFIB | FP | FN | Cobertura |
|---|---:|---:|---:|---:|---:|
| TST-Zerveas | 0,572298 | 0,148148 | 32 | 115 | 100 % |
| SVM-RBF G2 | 0,443434 | 0,037037 | 163 | 130 | 100 % |
| LightGBM G2 | 0,468937 | 0,000000 | 0 | 135 | 100 % |
| V3, referencia del mismo conjunto | 0,922407 | 0,918519 | 28 | 11 | 100 % |

Son cifras del conjunto común de 1.154 soportes. No se comparan directamente
con la macro-F1 0,720044 del comité sobre Q, cuyo denominador es diferente.

### TST-Zerveas

Es un **Transformer de aprendizaje profundo**, no un modelo clásico. El intento
`issue137_tst_screening_01` está completado y su checkpoint conserva el hash
inventariado. Tiene dos capas, dimensión 64, cuatro cabezas y posiciones
aprendidas/cabeza flatten fijadas a 3.600 muestras. Recibe mV float32 con
preparación identidad y clasifica N/AFIB mediante argmax de dos logits; empate N.
El soporte es de 10 s adquiridos completos, sin contexto exterior; no hay
compatibilidad acreditada con ADC ni con 5/7 s.

La recarga histórica acredita clases idénticas y diferencia máxima de score 0.
No se ha ejecutado el checkpoint en el residente actual. La latencia histórica
mediana/p95 es 15,3179/15,7875 ms en CUDA, batch 1, diez calentamientos y cien
soportes; no es una medición actual CPU ni una comparación de velocidad
controlada contra el comité. El checkpoint fue seleccionado con validación;
hay saturación de scores documentada. La atención interna no constituye por sí
misma explicación fiel de la señal.

### SVM-RBF G2

El artefacto de `issue127_svm_fit_01` conserva el hash inventariado. Emplea las
seis variables G2, en orden: `std`, `median`, `iqr`, `rms`, `robust_range`,
`mean_abs_diff`. Se calculan en float64 sobre mV del soporte completo, sin RR,
QRS, etiquetas ni muestras exteriores. `StandardScaler` se ajustó solo con train;
SVC usa C=1, gamma=scale y balance de clases. La decisión procede de `predict`;
`decision_function` es un margen, no una probabilidad.

Su soporte histórico es 10 s/3600 muestras MLII. La sustitución de mV por cuentas
ADC no está acreditada. Recarga histórica exacta; no se acredita un ejecutor
actual por la mera presencia del archivo joblib. Mediana/p95 histórica
1,8866/2,0241 ms, CPU4 y batch 1, preparación+G2+scaler+predictor, excluida carga.
Las variables permiten plantear atribución local de características, pero no
hay una realizada ni equivalencia automática entre importancia y causalidad.

### LightGBM G2

`issue127_lightgbm_fit_01` conserva artefacto y configuración. Usa las mismas
seis G2 físicas, sin scaler, 15 hojas y balance derivado de train. El checkpoint
de la primera ronda fue seleccionado por macro-F1 de validación, de 31 rondas
observadas. Su regla nativa es score AFIB >0,5; empate N. No se altera el corte.

Predice N en los 1.154 soportes, de modo que su sensibilidad AFIB es cero. La
recarga histórica es exacta, pero no se ha integrado ni medido un ejecutor nuevo.
Mediana/p95 histórica 2,3521/2,5469 ms CPU4; no se extrapola a ADC. Una futura
descomposición local de las seis características explicaría una salida del
árbol, sin demostrar detección de mecanismos fisiológicos.

### Complementariedad: errores corregidos y errores introducidos

Cada celda muestra **corregidos / introducidos** al comparar el candidato con
el bloque indicado sobre los mismos soportes. No es una simulación de añadir
el candidato al voto conjunto. Se conserva el desglose por clase:

| Candidato y clase real | Frente a V3 | Frente a C2 | Frente a FCN | Frente a TCN |
|---|---:|---:|---:|---:|
| TST · N | 21 / 25 | 8 / 28 | 82 / 32 | 289 / 25 |
| TST · AFIB | 3 / 107 | 6 / 95 | 17 / 63 | 3 / 93 |
| SVM · N | 25 / 160 | 12 / 163 | 21 / 102 | 187 / 54 |
| SVM · AFIB | 0 / 119 | 0 / 104 | 2 / 63 | 0 / 105 |
| LightGBM · N | 28 / 0 | 12 / 0 | 82 / 0 | 296 / 0 |
| LightGBM · AFIB | 0 / 124 | 0 / 109 | 0 / 66 | 0 / 110 |

Algunos candidatos corrigen falsos positivos y otros errores, pero eso coexiste
con numerosos AFIB que ellos omiten. TST corrige tres FN de V3 e introduce 107
FN donde V3 acertaba. SVM no corrige ninguno de los FN de V3 y añade 119; LightGBM
añade 124. Esta observación no prueba que cualquier ponderación sea peor, pero
no acredita incorporar un quinto experto de manera prudente sin otro estudio.

No hay un peso adicional defendible y validado independientemente en estas
evidencias. No se prueba una batería de pesos hasta obtener una mejora, no se
recalibran scores ni se modifica E5-C. Se conservan los cuatro bloques por
continuidad de la política previamente evaluada y trazabilidad; **no porque se
haya demostrado que cuatro sea el número óptimo**. C2 y V3 siguen siendo variantes
convolucionales relacionadas, no cuatro familias independientes en conjunto.

## 5. Política y métricas congeladas

Política original de bytes SHA-256:
`fac5e49f361323417e23952e4e898dfa6ddcf46ab19439f786fdc4055024f487`.

| Experto | Peso exacto conservado |
|---|---:|
| V3 | 0,3414446023156539 |
| C2 | 0,2877652276579832 |
| FCN | 0,13728699366926667 |
| TCN | 0,23350317635709628 |

Proceden de normalizar macro-F1 × sensibilidad AFIB en P. V3 sigue contando como
un bloque con media de sus tres scores y corte estricto
0,21533401574318606; los demás conservan argmax de logits. El voto global
acumula pesos, no probabilidades clínicas: empate exacto no concluyente;
miembro ausente no disponible, sin renormalización ni sustitución por N.

| Comparación histórica | Comité macro-F1 | V3 macro-F1 | FP/FN comité | FN V3 |
|---|---:|---:|---:|---:|
| P → Q, política operativa; Q=509, 500 N/9 AFIB | 0,720044 | 0,707741 | 21 / 0 | 0 |
| Q → P, otros pesos; P=645, 519 N/126 AFIB | 0,930260 | 0,959817 | 0 / 26 | 11 |

La segunda fila es una comprobación de fragilidad con **otros pesos**, no el
rendimiento independiente de la política desplegada. Cero FN sobre nueve
ventanas de un participante no acredita seguridad. El comité no superó todos
los criterios exploratorios en ambas direcciones. El rediseño no cambia esas
cifras ni demuestra menor tiempo de respuesta sanitaria.

## 6. Explicación acreditada y propuesta no ejecutada

La interfaz puede explicar exactamente los votos, reglas nativas, pesos y masa
ponderada. Puede mostrar que mayoría simple y ponderada discrepan. Esa es una
explicación de la agregación y del cálculo del voto, no de una causa fisiológica.

El piloto C2 de Integrated Gradients conserva su resultado negativo:
Pearson de aleatorización **0,7272875864841646**, por encima del máximo previo
0,5. Mapas aptos: **0**. Mejorar la completitud numérica del TP con más pasos
no compensa que falle otro control. No se muestran mapas, no se copian a otras
redes y no se afirma detección de ausencia de onda P o irregularidad RR.
La revisión sanitaria permanece pendiente.

Se conserva únicamente una propuesta **`e5c-ux-attribution-proposal/1`**, no
ejecutada ni integrada:

1. Precisar antes de experimentar el objetivo: score AFIB o margen/logit, tensor
   preparado o señal física con nueva preparación. No intercambiar sus causas.
2. Separar un problema de integración numérica de la dependencia real de los
   parámetros. Usar controles aleatorizados por capas, estabilidad y completitud,
   con criterios fijados antes de nuevos resultados; no relajar el corte 0,5
   para aceptar retrospectivamente el piloto.
3. Comparar oclusión temporal solo bajo un protocolo futuro explícito. La
   sustitución por cero en un tensor normalizado no representa un ECG sano;
   la oclusión puede introducir datos ajenos a distribución y no delimita un
   episodio AFIB. Conservar efectos adversos y todas las regiones examinadas.
4. En clásicos, cualquier explicación de características debe usar las seis
   variables G2 reales, un fondo train-only y su dependencia estadística. No
   añadir un clasificador ineficaz solo para obtener una visualización atractiva.
5. Congelar casos, presupuesto y criterios de aceptación en una revisión futura
   antes de ejecutar. La propuesta actual tiene **presupuesto de ejecución 0**;
   no inicia E6 ni consume el remanente técnico E5-C.

La presentación secundaria «Explicación de regiones ECG: pendiente de validación»
resume esa limitación sin repetirla por experto. La explicación matemática
permanece disponible y separada de las anotaciones de referencia.

## 7. Fuentes internas y límites de la revisión

- [Inventario E5-A](e5a_inventario_modelos_ritmo.md): artefactos, transformaciones,
  unidades, dependencias históricas, recargas y costes.
- [Complementariedad E5-A](e5a_compatibilidad_y_complementariedad.md): comparación
  archivada con identidad exacta de soporte.
- [Resultados E5-C](e5c_resultados_criterio_expertos.md): pesos y métricas intactos.
- [Explicabilidad E5-C](e5c_explicabilidad_y_demo.md): piloto, controles negativos
  y separación entre cálculo y explicación clínica.
- [Contrato G2](../../ml/configs/rhythm_v1/g2_features_v1.json): definición numérica
  original de las seis variables.

Los hashes actuales confirman identidad de bytes; los recibos antiguos confirman
lo ensayado entonces. No equivalen a una nueva paridad de TST/SVM/LightGBM con
el residente actual. No se han probado nuevas adquisiciones físicas, MQTT,
eficacia en ADC, población clínica adicional ni duración óptima. Los resultados
visuales del refinamiento se documentan en su entrega de interfaz y no amplían
esta evaluación científica.


## 8. Auditoría vigente: refinement-20261110-03

La ampliación autorizada añade inspección de admisión y mejora la interfaz;
no amplía la campaña científica ni ejecuta pesos entrenados. La auditoría de
adquisición y de cada experto se documenta en
[e5c_fuentes_admision.md](e5c_fuentes_admision.md). La entrega de interfaz,
medidas, capturas, inventario y 21 puntos del encargo están en
[e5c_ux_criterio_expertos.md](e5c_ux_criterio_expertos.md#refinamiento-vigente-y-entrega-20261110-03).

### Resultado de la compatibilidad física

Los metadatos de 28 capturas existentes declaran A0 y derivación desconocida;
26 indican objetivo nominal 200 Hz, una 100 Hz y otra carece de ese campo.
No se encontró referencia, ganancia, offset ni calibración acreditada que permita
obtener mV del circuito. El contrato MQTT transmite cuentas originales 0–1023
y marcas previas a `analogRead`; el objetivo 200 Hz no demuestra conversiones
físicas independientes a esa frecuencia. Esta revisión no conectó el hardware.

V3/C2 aplican preparación por ventana; FCN depende de media y desviación
aprendidas en entrenamiento; TCN recibe mV float32 sin esa normalización.
Por tanto, la ruta ADC experimental de V3 no acredita las otras tres entradas.
Ni normalizar arbitrariamente, ni invertir sin evidencia, ni renombrar A0 como
MLII o ADC como mV resuelve esa incompatibilidad.

| Fuente | Ruta actual | Clasificación del criterio en esta entrega |
|---|---|---|
| MIT-BIH autorizado MLII/mV/360 Hz | Contrato, autoridad y verificación original 10/10 conservados | Sin ejecuciones nuevas; evidencia archivada reutilizada |
| Capturas/CSV A0 | Descriptor e inspector condicionado | Bloqueada: calibración, derivación/polaridad, cadencia física y política de los cuatro expertos pendientes |
| Directo A0 | Igual admisión, independiente de adquisición | Bloqueada por las mismas condiciones; transporte comprobado con fixtures locales, no hardware |

`expert-source-admission/1.0.0` inspecciona identidades y soportes completos,
valores originales, ticks/índices, unidad/canal, continuidad, raíles y constancia.
No remuestrea ni convierte; `model_input` es nulo y `inference_executed` falso.
`consistent_unvalidated` expresa consistencia técnica, no admisión científica.
El ruido fisiológico queda sin evaluar. El umbral de huecos >20 ms pertenece al
consumidor existente y no sustituye el >15 ms de la preparación V3, que permanece
intacta. Los endpoints no cargan checkpoints, guardan muestras ni crean sesiones.

### Conservación efectiva, sin atribuir identidad a código modificado

`science/acquisition-audit-preservation.json` bajo
`private/e5c-ux-criterio-expertos/refinement-20261110-03/` comparó los 1.038
archivos del manifiesto histórico: **1.036 iguales**, con dos diferencias
permitidas en `backend/src/research/expertCriterionRouter.js` y
`backend/src/research/expertCriterionService.js`. Ambos cambios incorporan
inspecciones y errores explícitos; no se afirma que el servicio completo tenga
los mismos bytes. La ruta original de MIT-BIH y sus contratos científicos,
checkpoints, preparaciones, umbrales, pesos, métricas, recibos y diario se conservan.

El diario leído sin escritura mantiene **225/300**, 22 operaciones completas y
ninguna pendiente; SHA-256 antes/después
`693760f5dda490f2d5ad45644f732cb6fd8d8327ccc01401945e7bc153cb3792`.
Consumo entrenado adicional: **0**. No hay acceso al test reservado,
entrenamiento, calibración, selección de pesos ni atribuciones nuevas.

### Verificaciones y alcance

Las suites finales acreditan **872 casos frontend + 598 backend = 1.470**;
no se añaden otra vez las pruebas específicas del adaptador. Las 40 pruebas
`expertSourceAdmission` incluyen el productor analítico real y el parser CSV
con valores artificiales, ventanas completas pendientes de consumo y cola EOF
incompleta. Los 75 casos del criterio existente conservan las regresiones de
colas, drenaje, cancelación, permisos y reglas nativas; los HTTP emplean
ejecutores artificiales. Las siete comprobaciones matemáticas auxiliares
recogidas en la auditoría de fuentes se informan aparte y no son nuevos casos
clínicos ni inferencias.

El frontend se acredita mediante `verification/frontend-final03/receipt.json`;
el backend reutiliza `backend-final01` tras comprobar hashes idénticos de sus
fuentes y dependencias. `static-final02` acredita lint, build y diff; la advertencia
de chunk Vite de 547,20 kB permanece como limitación de tamaño.

La revisión visual definitiva usa `visual-1794313490244`,
`configuration-1794313461834`, `lifecycle-1794313458506`,
`stress-overlap-1794313459777`, `dialog-matrix-1794313459723` y
`sources-1794313491161`: 77 capturas en seis baterías, con aplicación productiva,
recibo del criterio archivado y respuestas V3/transportes artificiales. El
lateral vigente mide **380/360 px**, frente a **440/420 px** de la corrección
anterior; el ECG gana 60 px de ancho sin perder altura. Es una mejora de espacio
medida, no de sensibilidad, macro-F1 ni tiempo de respuesta sanitaria.

Se mantienen los cuatro expertos y reglas de la sección 5, el resultado negativo
de Integrated Gradients y la revisión experta pendiente. Tener capturas de
personas sin AFIB conocida no permite asignar N ni medir sensibilidad AFIB en
ese dominio. La admisión técnica, la paridad matemática, la robustez de señal,
la generalización y la validación clínica siguen siendo niveles diferentes.

La corrección final de diagnóstico conserva un snapshot mínimo de los metadatos
de la envolvente original válida, comprobando identidad y ejecución antes de
utilizarlo para la admisión. Evita inferir unidades o reloj a partir del buffer
visual; no cambia amplitudes, ticks, ventanas, preparación ni clasificación.
Seis regresiones adicionales y la batería de fuentes prueban el productor real
con CSV/JSON artificiales y consulta al inspector del servicio, sin enviar RAW
ni eliminar los cinco bloqueos físicos y de política. Los fallos intermedios del
harness y sus correcciones se mantienen en los recibos, sin atribuirlos a modelos.

El conjunto pendiente consta de **31 archivos**, incluidos los cambios previos;
permanece sin staging, commit, push, PR ni merge en la rama y HEAD indicados.
El [ZIP local de revisión](../../artifacts/tfg/e5c_ux_fuentes_refinamiento_2026-11-10.zip)
y su [galería](../../artifacts/tfg/e5c_ux_fuentes_refinamiento_2026-11-10/index.html)
no forman parte de los archivos de ejecución del frontend ni se incorporan a Git.
