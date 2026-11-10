# E5-A · Compatibilidad y complementariedad archivada

Fecha: 09/11/2026. Diagnóstico descriptivo ejecutado sobre predicciones de
desarrollo ya guardadas. Nuevas inferencias, cargas de modelos, entrenamientos,
pesos ajustados y acceso al test reservado: **cero**. E5-B y E6 siguen pendientes.

## Fuentes y reproducción

La evidencia final de esta auditoría está en
`private/e5a-auditoria-ensemble/revision-20261109-01/diagnostics-final2.json`.
Contiene 14 comparaciones, matrices con indisponibilidades, métricas por clase y
participante, errores conjuntos, cobertura y hashes de 68 entradas, incluido el
código que la generó. `diagnostics.json` y `diagnostics-final.json` se conservan
como revisiones anteriores. Los 14 resultados numéricos coinciden; el recibo
final corrige las descripciones de preparación FCN/TST/RF, acredita sus fuentes
y explicita las reglas históricas de decisión.
Los materiales privados no se incorporan a Git.

Reproducción, desde la raíz, con un destino **nuevo**:

```bash
.venv-ritmos/bin/python -B -m ml.scripts.e5a_compare_archives \
  --output private/e5a-auditoria-ensemble/MI_NUEVA_REVISION/diagnostics.json
.venv-ritmos/bin/python -B -m unittest ml.tests.test_e5a_archive -v
```

La herramienta usa exclusivamente la biblioteca estándar. Lee una lista fija de
JSON/JSONL/CSV de desarrollo y calcula SHA-256 sobre los checkpoints como bytes;
no los deserializa. No importa runners científicos ni librerías de modelos.

Las fuentes principales son:

- Referencia histórica: `ml/data/processed/rhythm_v1/development_build_v1/common_validation.jsonl`,
  validada contra el hash del manifiesto `ml/data/manifests/rhythm_development_build_v1.json`.
- Referencia V3: protocolo y resultados de `private/e4c3-mitbih-completo/`, solo
  la condición de 10 s y validación. La campaña original permanece intacta.
- RF-G2: filas de 10 s de `ml/reports/rhythm_v1/issue103_duration_v1/common_predictions.csv`.
- SVM-RBF y LightGBM: `predictions.json` de sus ejecuciones `issue127_*_fit_01`.
- FCN: `issue123_fcn_screening_01/reload_predictions.json`.
- BiLSTM, TCN y TST: `selected_predictions.json` de sus screening históricos.
- C1 y C2, semillas 42/43/44: `own_nafib_20261030_v1/*/predictions.json`,
  que contienen las identidades de ventana además de las salidas.
- V2: `private/modelo-propio-fp-v3-20261030/ensemble-analysis/paired-predictions.json`,
  con contraste de identidad y de su regla contra el recibo CPU de la semilla 42
  y la política histórica V2.

La asociación entre checkpoints y predicciones se verifica con los hashes de
los resultados finales disponibles: FCN, SVM, LightGBM, TCN y TST. En C1/C2 se
contrasta el hash de pesos con `result.json`; V3 contrasta todos los miembros con
su protocolo. BiLSTM no dispone de un cierre satisfactorio y conserva esa limitación.
El inventario detallado de entrenamiento, preparación y estados está en
[e5a_inventario_modelos_ritmo.md](e5a_inventario_modelos_ritmo.md).

## Identidad y cobertura

La tarea común es **ritmo N frente a AFIB**, con orden N/AFIB. N significa ritmo
N anotado, no ausencia de cualquier alteración. No se convierten clasificadores
de latidos N/S/V/F/Q ni AFIB frente a todos los demás ritmos.

Cada soporte exige dataset/version, registro, participante, partición, canal,
unidades, reloj, inicio/final enteros, base temporal, referencia pura y
elegibilidad. La unión usa esas identidades: nunca posición entre archivos,
instante próximo o repetición de una decisión 10/10 en la rejilla 10/5.
Dentro de un archivo de columnas paralelas, cada salida se asocia a su ID
declarado en ese mismo archivo; luego el ID recupera la referencia acreditada.

Todos los soportes comparados proceden de MIT-BIH original 1.0.0, MLII, mV y
360 Hz; cada ventana contiene 3.600 muestras originales. Los nombres históricos
de reloj `.../epoch_0` y `.../clock/source-index` se normalizan explícitamente a
la misma base de índices originales, origen cero, después de verificar registro,
versión y ticks. No se exige el mismo tensor interno a familias diferentes.

V3 E4-C3 ofrece 2.316 ventanas puras de validación con entrada de 10 s y paso de
5 s. Los archivos históricos comparables ofrecen 1.154 ventanas con paso de
10 s. Su **intersección exacta es 1.154**: 1.019 N y 135 AFIB. Los 14 comparadores
tienen respuesta en los 1.154 soportes; hay cero resultados ausentes o inválidos
en esta intersección. Las 1.162 ventanas restantes de V3 quedan fuera porque los
candidatos no archivaron ese soporte exacto, no por acierto o error.

| Registro/participante de validación | N comunes | AFIB comunes | Ventanas V3 sin equivalente histórico |
|---|---:|---:|---:|
| 108 | 179 | 0 | 180 |
| 116 | 179 | 0 | 180 |
| 118 | 179 | 0 | 180 |
| 203 | 0 | 126 | 129 |
| 209 | 161 | 0 | 162 |
| 212 | 179 | 0 | 180 |
| 217 | 0 | 9 | 9 |
| 233 | 142 | 0 | 142 |
| **Total** | **1.019** | **135** | **1.162** |

Ninguno de los ocho participantes desaparece en la intersección, pero AFIB solo
procede de 203 y 217. Los dos no aportan N en este conjunto. Por eso la Macro-F1
binaria por participante se registra como **no estimable** cuando falta una
clase verdadera: no se promedian ficticias discriminaciones de sujetos monoclase.
Los registros de entrenamiento 201/202 se mantienen como un solo participante.

El recorrido completo de validación 10/5 contiene 2.880 soportes: 2.316 puros
N/AFIB y 564 de otros estados, transiciones o referencia no elegible para la
matriz binaria. Estos últimos no se reclasifican como N. Completarlo para cada
candidato exigiría **1.726 predicciones adicionales**, frente a **1.162** si se
limitase al conjunto puro. Es un presupuesto futuro; ninguna se ejecuta en E5-A.
No se calculan métricas de episodios desde la intersección incompleta.

## Resultados descriptivos en la misma intersección

Las etiquetas siguen la regla histórica de cada candidato. No se ha aplicado
el umbral V3 a las demás salidas ni fijado un corte común artificial.

FCN emplea el z-score global ajustado solo con entrenamiento y conservado en
`transform.json`; TST, TCN y BiLSTM usan identidad externa float32. Los G2
parten de identidad MLII y seis características; SVM añade su StandardScaler
ajustado en entrenamiento. Las CNN propias conservan el filtro causal de 40 Hz
y z-score por ventana. Estas representaciones diferentes son compatibles con
el mismo soporte físico y se registran con sus referencias/hash.

Las redes mantienen argmax de logits N/AFIB y empate a N. LightGBM conserva
`score_AFIB > 0,5`, contrastado históricamente con `predict`; SVM y RF conservan
sus etiquetas nativas `predict`. El margen SVM se archiva por separado, sin
convertirlo a probabilidad. V2 conserva su corte sobre diferencia de logits y
V3 su media de tres scores y umbral original.

«Corrige» cuenta errores V3 que el candidato acierta; «introduce» cuenta aciertos
V3 que el candidato falla; «ambos» cuenta errores de los dos. No son resultados
de una nueva combinación. Las indisponibilidades tienen una categoría separada
y mantienen su denominador en las métricas operativas.

| Candidato | Macro-F1 | Sensibilidad AFIB | FP | FN | Corrige | Introduce | Ambos |
|---|---:|---:|---:|---:|---:|---:|---:|
| **V3 original** | **92,241 %** | **91,852 %** | **28** | **11** | — | — | — |
| RF-G2, 10 s | 46,345 % | 0,741 % | 45 | 134 | 28 | 168 | 11 |
| SVM-RBF-G2 | 44,343 % | 3,704 % | 163 | 130 | 25 | 279 | 14 |
| LightGBM-G2 | 46,894 % | 0,000 % | 0 | 135 | 28 | 124 | 11 |
| FCN-Wang | 69,593 % | 48,889 % | 82 | 69 | 25 | 137 | 14 |
| BiLSTM, archivo parcial **FAILED** | 62,125 % | 31,111 % | 80 | 93 | 25 | 159 | 14 |
| TCN | 61,250 % | 81,481 % | 296 | 25 | 12 | 294 | 27 |
| TST-Zerveas | 57,230 % | 14,815 % | 32 | 115 | 24 | 132 | 15 |
| C1, semilla 42 / V1 | 82,035 % | 51,852 % | 3 | 65 | 25 | 54 | 14 |
| C1, semilla 43 | 92,631 % | 83,704 % | 12 | 22 | 19 | 14 | 20 |
| C1, semilla 44 | 89,191 % | 72,593 % | 10 | 37 | 18 | 26 | 21 |
| **C2, semilla 42** | **91,652 %** | **80,741 %** | **12** | **26** | **22** | **21** | **17** |
| C2, semilla 43 | 75,694 % | 42,963 % | 15 | 77 | 22 | 75 | 17 |
| C2, semilla 44 | 83,954 % | 54,815 % | 0 | 61 | 28 | 50 | 11 |
| V2, C1 semilla 42 y corte histórico | 89,760 % | 90,370 % | 40 | 13 | 14 | 28 | 25 |

La Macro-F1 V3 aquí es 92,241 %, sobre 1.154 ventanas. El 92,286 % de E4-C3
corresponde a 2.316 ventanas; no se intercambian esos denominadores. Las clases
V3 de octubre y las clases E4-C3 coinciden en los 1.154 soportes intersectados.

C1 semilla 43 supera ligeramente la Macro-F1 de V3 en este subconjunto, pero
tiene **22 FN frente a 11**. Además ya es uno de los tres miembros V3. Sumarlos
como si fuesen expertos nuevos duplicaría la influencia del checkpoint.
V1 y V2 reutilizan C1 semilla 42. Las longitudes 5/7/10 tampoco constituyen
familias diferentes: la fusión entre escalas no forma parte de esta entrega.

C2 semilla 42 es un candidato realmente distinto por checkpoint y arquitectura.
Sus 22 correcciones se desglosan en **18 N y 4 AFIB**, y sus 21 errores nuevos
en **2 N y 19 AFIB**. El balance total no basta para declararlo mejor: conserva
un compromiso importante en sensibilidad. FCN corrige **24 N y 1 AFIB**, e
introduce **78 N y 59 AFIB**. Su diversidad estructural puede justificar un
contrincante exploratorio, sin atribuirle una mejora todavía inexistente.

LightGBM devuelve N para las 1.154 ventanas y RF apenas detecta una AFIB.
Conservar sus errores hace visible por qué el ranking Macro-F1 por sí solo no
resuelve la selección de expertos. BiLSTM conserva la campaña FAILED; la
existencia de salidas y recarga parciales no la transforma en completada.
Andreotti permanece excluido por alcance y no se usa para pesos ni diagnóstico
de complementariedad con V3.

## Scores, condiciones y límites

SVM aporta un margen de `decision_function`, RF aquí solo etiquetas, y los
otros archivos aportan scores AFIB sin calibración clínica. No se suman esas
salidas ni se convierte Macro-F1 en probabilidad de que un candidato acierte.
La correlación de Pearson se calcula solo entre scores AFIB de interpretación
matemática compatible, como asociación descriptiva: C2 semilla 42/V3 = 0,8814;
FCN/V3 = 0,5012. No prueba independencia ni utilidad de un ensemble. Para
márgenes SVM y etiquetas RF consta `not_comparable`.

Los C1/C2 propios aportan la evaluación GPU archivada y recibos históricos de
equivalencia CPU/GPU; V3 E4-C3 aporta evaluación CPU. E5-A no repite esa paridad.
La propuesta posterior debe fijar dispositivo, precisión y representación de
scores y presupuestar las comprobaciones necesarias antes de fijar pesos.

El campo técnico `independent_additional_expert` del validador significa que la
tarea y procedencia mínima son compatibles, la campaña está completada y no
comparte un checkpoint V3. **No acredita independencia estadística**, nueva
autorización operativa ni evaluación independiente. Las preparaciones propias
se conservan; RF con características no recibe artificialmente el tensor CNN.

Toda esta validación se reutilizó durante el desarrollo y la elección de
arquitecturas, checkpoints, semillas o umbrales. Las predicciones de estos
modelos finales no son OOF. La separación histórica de entrenamiento y
validación no elimina la selección posterior sobre validación. No se calculan
significaciones ni intervalos de confianza tratando ventanas correlacionadas
como participantes independientes. Los controles LOPO históricos no se mezclan
con este conjunto ni se convierten en predicciones OOF completas.

La propuesta inicial conserva V3 como bloque y estudia C2 semilla 42; FCN puede
entrar como segundo contrincante si el protocolo fija de antemano ese conjunto.
La comparación de pesos iguales, proporcionales a Macro-F1 y seleccionados por
rendimiento conjunto queda en [e5b_protocolo_propuesto.md](e5b_protocolo_propuesto.md),
**NO EJECUTADA**. Ningún peso nuevo se ha calculado con estos resultados.

## Comprobaciones

Las 31 pruebas artificiales de `ml/tests/test_e5a_archive.py` comprueban tareas
y clases incompatibles, duplicación de checkpoints, campañas fallidas, rechazo
del test, agrupación 201/202, soporte exacto, referencias contradictorias,
orden de filas independiente, ausencias, fallos, scores inválidos, matrices y
complementariedad manuales, ausencia de umbrales inventados y destinos exclusivos
sin escape. Las pruebas verifican software; no acreditan eficacia clínica.

La ejecución real del diagnóstico leyó las predicciones archivadas y completó
los 14 comparadores. FC/R-R, pesos, umbrales, aplicación y campañas congeladas
permanecen fuera de esta herramienta.

## Paquete de revisión E5-A

El punto de entrada legible es
`artifacts/tfg/e5a_ensemble_explicabilidad/revision-20261109-01/informe_e5a.html`;
en la misma carpeta, `fichas_trazabilidad.html` muestra TN, TP, FP y FN reales.
No incluye RAW, checkpoints ni credenciales. La atribución al ECG está marcada
como no calculada; la revisión de Carlos, pendiente. El ejemplo de fórmula
proporcional incluido en el JSON de fichas es **artificial**, identificado por
su procedencia y separado de los cuatro resultados reales.

Material de revisión versionable, completo:

- Los seis documentos `e5a_*`, `e5b_protocolo_propuesto.md`,
  `e6_protocolo_explicabilidad_propuesto.md` y `e6_ficha_revision_experta.md`
  listados en el informe, más la nota de continuidad del plan de tutoría.
- `ml/src/rhythm/e5a_archive.py` y `ml/src/rhythm/e5a_trace.py`.
- `ml/scripts/e5a_compare_archives.py` y `ml/scripts/e5a_report.py`.
- `ml/tests/test_e5a_archive.py`, `ml/tests/test_e5a_trace.py`,
  `ml/tests/test_e5a_report.py` y `ml/tests/test_e5a_report_receipts.py`.

Evidencias locales necesarias para contrastar la ejecución, bajo
`private/e5a-auditoria-ensemble/revision-20261109-01/`:

- `base-and-preservation.json`: base Git, limitación remota y hashes anteriores.
- `inventory.json` e `inventory-verification.json`: inventario y sus fuentes.
- `diagnostics-final2.json`: comparaciones y entradas selladas; conservar
  también las revisiones anteriores.
- `trace/trace-cards.json` y `trace/receipt.json`: cuatro fichas y recibo de su
  generación original; `report-final-receipt.json` acredita su revalidación
  con el validador final y el informe de conjunto.
- `tests-final.log` y `closure-verification.json`: comprobaciones finales,
  preservación de E4 e inventario de entrega con hashes.

Las cuatro suites E5-A se ejecutan juntas, sin contar subconjuntos dos veces:

```bash
.venv-ritmos/bin/python -B -m unittest \
  ml.tests.test_e5a_archive ml.tests.test_e5a_trace \
  ml.tests.test_e5a_report ml.tests.test_e5a_report_receipts -v
```

Reproducción de fichas/informe con las mismas fuentes archivadas, creando otra
revisión sin sobrescribir las evidencias actuales (requiere los archivos
locales originales; el clon del código por sí solo no los contiene):

```bash
mkdir private/e5a-auditoria-ensemble/MI_NUEVA_REVISION
cp private/e5a-auditoria-ensemble/revision-20261109-01/base-and-preservation.json \
  private/e5a-auditoria-ensemble/MI_NUEVA_REVISION/base-and-preservation.json
.venv-ritmos/bin/python -B -m ml.scripts.e5a_report \
  --revision MI_NUEVA_REVISION \
  --diagnostics private/e5a-auditoria-ensemble/revision-20261109-01/diagnostics-final2.json
```

La generación original de las fichas precede al refuerzo final del validador.
Se conserva su recibo original y se revalidan las mismas fichas; no se sobrescribe
el recibo para fingir que aquel código era el definitivo. Los tests artificiales
no acreditan eficacia clínica; la revisión visual cubre estos informes estáticos,
no una nueva prueba de la aplicación ni de adquisición física.

### Ajuste del generador · revisión derivada 09/11/2026

Revisión vigente del informe:
`artifacts/tfg/e5a_ensemble_explicabilidad/revision-20261109-02/informe_e5a.html`.
Las fichas están en `fichas_trazabilidad.html`, en la misma carpeta. La revisión
`revision-20261109-01` se conserva íntegra, incluidos sus HTML y recibos.

El generador obtiene base Git y estado remoto del recibo de base; cuenta entradas
y SHA distintos de artefactos entrenados en el inventario sellado; obtiene
población, clases y cobertura del diagnóstico. Antes de renderizar exige
coherencia entre totales, matrices, participantes y composición por participante
de todos los comparadores. Rechaza datos obligatorios ausentes, tipos incorrectos
y poblaciones incompatibles. Una métrica archivada no estimable se muestra como
«No estimable»; no se fabrica un valor. Los soportes comunes y ampliados conservan
sus denominadores distintos y cada fila muestra su disponibilidad.

Esta derivación lee únicamente JSON/HTML de E5-A. No reabre la campaña E4,
recalcula predicciones ni cambia criterios científicos. Reproduce las mismas
14 filas de resultados y conserva byte a byte el JSON de las cuatro fichas
reales. Sigue mostrando atribución no calculada y revisión experta pendiente.
Las tablas de fichas permiten desplazamiento horizontal en móvil sin desbordar
el documento.

Evidencias nuevas en
`private/e5a-auditoria-ensemble/revision-20261109-02/`:

- `derivation-receipt.json`: entradas/salidas con SHA, metadatos validados y
  enlaces a los recibos anteriores. Identifica por separado código de generación
  original, código de revalidación anterior y código actual.
- `trace-cards.json`: copia idéntica de las fichas originales.
- `tests-final.log`: **96 pruebas únicas aprobadas**: 31 de archivo, 26 de
  trazabilidad, 33 del contrato del informe y 6 de recibos/derivación.
- `static-browser-review/`: comprobaciones y capturas de los informes estáticos.
- `closure-verification.json`: conservación, correspondencia de cifras,
  inventario completo de los 15 archivos versionables y estado de Git.

Para reproducir únicamente esta derivación, elegir un nombre que no exista en
ninguna de las dos carpetas de evidencias; no crear previamente el destino:

```bash
.venv-ritmos/bin/python -B -m ml.scripts.e5a_report \
  --derive-from revision-20261109-01 --revision MI_REVISION_DERIVADA_NUEVA
```

Los recibos originales mantienen los hashes del código que realmente los
generó. Los nuevos hashes se registran exclusivamente en el recibo derivado.
E5-B y E6 no se han iniciado; la aplicación y sus resultados permanecen intactos.

## Cierre y ampliación prospectiva multifamilia · 09/11/2026

El [protocolo E5-B vigente](e5b_protocolo_propuesto.md) amplía la propuesta
inicial de dos candidatos, que queda como control **A: V3+C2/42**. El nivel
**B** fija representantes por familia; **C** contempla todos los checkpoints
admisibles y contrasta combinación plana y jerárquica con las mismas hojas.
El límite inicial citado en el inventario describe aquella propuesta, no un
límite del nuevo protocolo. Se conserva el inventario como evidencia histórica.

Hay hasta 14 checkpoints candidatos de ocho familias; 13 tienen scores/márgenes
archivados sobre los soportes comunes y RF10 queda condicionado a extracción
autorizada de scores reales. C1 individuales sustituyen la representación de
V3 en C: nunca se añaden como votos duplicados a V3. FCN/43 y /44 son candidatos
prospectivos acreditados, pero no se añaden cifras nuevas a los 14 comparadores
históricos. Los modelos de bajo rendimiento no se descartan solo por su ranking;
pesos cero, fallos y resultados peores que V3 deben conservarse.

Por conjunto se compararán pesos iguales, proporcionales a Macro-F1 y selección
finita por rendimiento conjunto, con calibración común y criterios de decisión
prospectivos. La selección de miembros, la estructura y los pesos son factores
distintos. Las particiones respetan sujetos y la reutilización de validación se
declara: dos participantes AFIB no bastan para una evaluación independiente.
Los presupuestos incluyen calibradores, sensibilidades y predicciones faltantes;
son propuestas, no trabajo ejecutado. La explicabilidad se vincula a expertos
admisibles y mantiene E6 y la revisión de Carlos pendientes.

Este cierre cambia únicamente documentación respecto a la revisión02 aceptada.
La evidencia de conservación y las comprobaciones de cierre quedan en
`private/e5a-auditoria-ensemble/revision-20261109-03/`, fuera de Git. No se
regeneran los HTML ni se reescriben los recibos01/02. Las cifras y las cuatro
fichas conservan su procedencia original, incluidas las revalidaciones posteriores.
