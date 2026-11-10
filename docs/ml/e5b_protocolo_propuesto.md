# E5-B · Protocolo propuesto de ensemble multifamilia

**09/11/2026 · versión documental 0.2 · NO EJECUTADO.**
Este documento amplía la propuesta inicial V3+C2/42; la conserva como nivel A.
Sustituye para el trabajo FUTURO el límite inicial de dos candidatos citado en
el inventario E5-A. No modifica ese inventario, las 14 comparaciones históricas,
las cuatro fichas ni los recibos originales. No se han calculado ensembles,
calibradores, pesos nuevos o atribuciones de modelos reales durante este cierre.
Los presupuestos y criterios siguientes son propuestas previas, no operaciones
realizadas ni acuerdos atribuidos a Roberto o Carlos. E5-B requiere autorización.

## 1. Pregunta y factores que se deben separar

¿Aporta la cooperación de expertos de distintas familias un equilibrio de errores,
cobertura y coste defendible frente a V3? Un modelo con peor resultado individual
puede aportar complementariedad; también puede empeorar el conjunto. No se exige
que la combinación más grande gane, ni que todo experto tenga peso positivo.

Se estudian por separado: **conjunto de miembros**, calibración, ponderación,
estructura plana/jerárquica y regla de decisión. Al comparar pesos se fijan todos
los demás factores, la población y el soporte. No atribuir a los pesos una mejora
que se deba a calibrar, cambiar el corte o añadir/eliminar miembros.

Condición única: ritmo N/AFIB, MIT-BIH original 1.0.0, MLII/mV, 360 Hz, segmentos
reales de **10 s**. Cada modelo conserva su preparación congelada. N significa
ritmo N anotado; no representa ausencia de cualquier alteración. No se combinan
longitudes, no se usa ADC y no se cambia la aplicación ni su cadencia.

La primera comparación utilizaría exclusivamente los **1.154 soportes físicos
comunes 10/10**: 1.019 N y 135 AFIB, de 108,116,118,203,209,212,217,233.
La clave física compartida incluye fuente, versión, canal, reloj, participante
y ticks `[inicio,fin)`. Cada modelo añade su propia preparación y artefacto como
procedencia: no se exige que los checkpoints o transformaciones de familias
distintas sean iguales. No aproximar tiempos ni rellenar scores.
La extensión 10/5 es otra autorización: 2.880 soportes completos, 2.316 puros
N/AFIB y 564 mixtos/otros/no elegibles para la matriz binaria. No convertir esos
564 en N ni deducir episodios de las 1.154 ventanas filtradas.

## 2. Admisión: inventariados, compatibles, evaluables y participantes

Los **30 registros de inventario / 27 artefactos entrenados distintos** no son
30 votos. Para admitir un experto hay que acreditar tarea y orden de clases,
preparación, checkpoint distinto, campaña finalizada/recarga, población base
sin sujetos de evaluación en su entrenamiento y salida interpretable sobre
exactamente los mismos soportes. Los fallos se conservan; no se encoge la
población según qué modelo acierte o disponga de respuesta.

| Candidato acreditado | Estado de admisión futura | Salida / condición y representación |
| --- | --- | --- |
| V3 = C1/42,43,44 | Referencia; bloque admitido en A/B | Media original de tres scores. Tres checkpoints, un bloque; no añadir a la vez sus miembros. |
| C1/42,43,44 | Admitidos en C como alternativa a representar V3 | Tres checkpoints distintos con scores/logits; C1/42 no se cuenta otra vez como V1 o V2. |
| C2/42,43,44 | Admitidos | Tres checkpoints distintos y scores/logits; A/B usan 42, C incluye 42/43/44. |
| FCN/42,43,44 | Admitidos | Tres checkpoints COMPLETED, normalizador de train, scores y recarga. B usa 42; C las tres. |
| TCN/42 | Admitido | Campaña completada, score AFIB y preparación propia. |
| TST/42 | Admitido | Campaña completada, score AFIB y preparación propia; atención no es explicación acreditada. |
| SVM-RBF-G2 | Admitido para calibración desde margen | `decision_function` archivado, clases verificadas y scaler de train; `probability=False`. No es una probabilidad. |
| LightGBM-G2 | Admitido para calibración desde score | Score continuo archivado. Su clasificación histórica todo-N no justifica descartarlo a posteriori. |
| RF-G2, 10 s | **Condicionado** | Solo etiquetas en el archivo comparativo. Requiere extraer `predict_proba` del MISMO artefacto/pipeline, verificar clases y recarga; no inventar probabilidades a partir de etiquetas. |
| V1 y V2 | Excluidos como votos adicionales | Exportación/política sobre C1/42 compartido; conservarlos como controles históricos, no expertos independientes. |
| RF-G2, 5 s | Excluido de este diseño | Soporte y preparación de 5 s; no rellenar, estirar o repetir para convertirlo en 10 s. |
| Dummy mayoritario | Control descriptivo, excluido del ensemble | No aporta un experto aprendido de señal; no se confunde con los árboles entrenados de bajo rendimiento. |
| Diez controles históricos por sujeto, FCN/propios | Excluidos para esta población | Modelos entrenados con particiones distintas que incluyen sujetos de la evaluación actual. No son OOF del checkpoint final. |
| BiLSTM/42 | Excluido, **FAILED** | Predicciones parciales o un checkpoint no sustituyen un cierre satisfactorio. No consta campaña posterior válida. |
| RF-G1G2 | Excluido, NOT_PERFORMED/BLOCKED | Entrenamiento no realizado por la calidad histórica de R-R; no hay experto acreditado que añadir. |
| Configuración propia C3 | Excluida, OMITTED_BEFORE_RESULTS | Configuración omitida antes de producir resultados; no es la tercera red C1 del ensemble V3. |
| Andreotti | Excluido | Decisión vigente del proyecto; no se reabre ni incorpora. |
| Clasificadores de latidos N/S/V/F/Q | Incompatibles | No se convierten en clasificadores de ritmo N/AFIB mediante renombrado de clases. |

Fuentes: [inventario y recibos](e5a_inventario_modelos_ritmo.md),
[compatibilidad y diagnóstico](e5a_compatibilidad_y_complementariedad.md).
FCN/43 y /44 conservan 1.154 IDs coincidentes con FCN/42 y scores finitos en
sus `selected_predictions.json`, acreditados en el inventario. No forman parte
de las 14 filas diagnósticas calculadas en E5-A: admitirlas prospectivamente
no añade métricas retrospectivas inexistentes a esa tabla.

El techo técnico amplio es **14 checkpoints distintos de ocho familias**:
C1×3, C2×3, FCN×3, TCN, TST, SVM, LightGBM y RF10. De ellos, **13 tienen salidas
numéricas archivadas** para la cohorte común; RF está condicionado. Son
candidatos evaluables para un estudio de calibración, no 13 expertos ya
calibrados o aprobados para uso clínico. V3 representa tres de esos 14; no es
un artefacto adicional. Ni «admitido» demuestra independencia estadística ni
«evaluable» garantiza que una calibración concreta converja.

Antes de cada ejecución se sella un manifiesto con los conjuntos A/B/C,
checkpoints, fuentes/hash de scores, mapeo de clases, participantes, soportes y
motivos de exclusión. La admisión se resuelve ANTES de ajustar o comparar pesos.
Un fallo posterior no permite retirar un experto y recalcular silenciosamente
el ganador. Se informa el método no estimable y se propone, si procede, otro
experimento. Ningún modelo nuevo entra por una búsqueda posterior de resultados.

## 3. Tres niveles y controles de estructura

| Nivel | Conjunto fijado por reglas previas | Finalidad |
| --- | --- | --- |
| **A · mínimo** | V3 + C2/42: K=2 bloques, cuatro checkpoints | Verificar el método de combinación; V3 y C2/42 individuales conservan sus controles históricos. |
| **B · multifamilia seleccionado** | V3, C2/42, FCN/42, TCN/42, TST/42, SVM, LightGBM; RF10 si supera admisión: K=7 u 8, nueve o diez checkpoints | Una representación por arquitectura/familia acreditada. Semilla 42 fijada por el protocolo histórico, no elegida por ranking posterior. |
| **C · amplio plano** | C1×3, C2×3, FCN×3, TCN, TST, SVM, LightGBM; RF10 si admitido: K=13 o 14 checkpoints | Todos los expertos admisibles, sin añadir V3, V1 o V2 como votos repetidos. V3 sigue siendo baseline externo. |
| **C · jerárquico** | Exactamente los mismos checkpoints que C plano; G=7 u 8 bloques C1, C2, FCN, TCN, TST, SVM, LightGBM y eventualmente RF | Comparar si la multiplicidad de semillas cambia la influencia de una familia. |

B selecciona diversidad arquitectónica y compatibilidad, sin excluir por una
Macro-F1 baja ya conocida. C2/42 corrige 22 errores V3 e introduce 21 en E5-A;
FCN/42 corrige 25 e introduce 137. Son razones para medir el balance completo,
no pruebas de que esos expertos mejorarán el ensemble. Las semillas adicionales
de C son variantes entrenadas distintas, no evidencia de independencia clínica.

**Estructura C:** calibrar una vez cada checkpoint con el procedimiento común;
en la jerarquía, promediar UNIFORMEMENTE sus salidas calibradas dentro de cada
familia, sin ajuste interno de pesos. Aplicar los tres métodos de pesos a los
bloques de familias. El peso efectivo de una hoja será `w_familia / n_familia`.
En C plano, los mismos métodos actúan sobre las hojas. La jerarquía reduce el
peso nominal que una familia obtendría solo por tener tres semillas; puede
perder complementariedad interna y también tiene que evaluarse.

La media de C1 calibrados **no es V3 original ni el V3 calibrado como bloque**.
Se incluye el control «C1 calibrados, media uniforme» junto a «V3 original» y
«V3 calibrado como bloque» para mostrar esa diferencia. No comparar B contra C
atribuyendo todo cambio a ponderación: cambian conjunto y representación de C1.
El único contraste de estructura limpio es C plano frente a C jerárquico con
idénticas hojas/calibradores/soportes/corte. No se ajusta una jerarquía adicional.

## 4. Salidas y regla de decisión prospectiva

| Tipo de salida | Tratamiento fijado antes de ajustar |
| --- | --- |
| Score AFIB softmax o score acotado de árbol | Entrada al calibrador `logit(clip(score,1e-6,1-1e-6))`. No se declara ya calibrado. |
| Logits N/AFIB | Conservarlos como evidencia, pero usar el score AFIB histórico acreditado; no mezclar logits con scores ni inventar un logit de V3. |
| Margen SVM | Entrada al calibrador: margen real con orientación AFIB verificada, sin aplicar logit ni llamarlo probabilidad. |
| Probabilidad ya calibrada | Ningún candidato consta validado así para esta cohorte; no reutilizar un calibrador de procedencia desconocida. |
| Etiqueta dura RF | Solo control histórico hasta obtener scores reales; no convertir N/AFIB en 0/1 como si fuesen probabilidades. |
| Salida ausente/no finita/incompatible | Indisponibilidad explícita; conservar soporte y denominador. |

Calibrador por experto: regresión logística sigmoide, intercepto, penalización
L2 `C=1`, `class_weight=None`, `lbfgs`, máximo 100 iteraciones y tolerancia 1e-6.
Fijar versión de biblioteca y entorno antes de ejecutar. Registrar coeficiente,
intercepto, clipping y posible inversión de orden si la pendiente es negativa;
no ocultar ese cambio como mero aumento de confianza. No buscar otro clip,
regularización, isotónica o calibrador si pierde. Ausencia de ambas clases,
no convergencia o salida no finita: repetición no estimable sin fallback.

**Baseline original V3:** `math.fsum(scores_C1)/3`, AFIB si
`score > 0.21533401574318606`; empate N. Media, preparación, pesos y corte intactos.
Los controles individuales históricos conservan sus reglas propias. Además se
informa cada individual calibrado para aislar el efecto de la transformación.

**Todos los ensembles nuevos y controles individuales calibrados:** salida
combinada `>0,5`; empate N, **cero búsqueda de umbrales**. Se comparan igual,
proporcional y conjunto usando exactamente los mismos calibradores y corte.
No trasplantar el umbral V3 ni afirmar que la ganancia frente a V3 se debe solo
al peso. Los valores calibrados aquí siguen siendo una estimación exploratoria,
no confianza clínica validada.

Un experto requerido ausente produce **ensemble no disponible**, incluso si su
peso elegido fuese cero: se mantiene el contrato del conjunto evaluado. No se
renormaliza ante ausencias. Una futura versión que elimine expertos de peso cero
sería otra configuración, identificada y verificada antes de integrar.

La [documentación oficial de calibración](https://scikit-learn.org/stable/modules/calibration.html)
distingue scores y probabilidades y la necesidad de separar ajuste y evaluación.
[VotingClassifier](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.VotingClassifier.html)
recomienda soft voting para clasificadores bien calibrados. Estas fuentes no
validan nuestra muestra ni los parámetros propuestos. Véase también
[Guo et al., 2017](https://proceedings.mlr.press/v70/guo17a.html).

## 5. Ponderaciones y búsqueda finita

En C jerárquico, «experto» en esta sección significa bloque de familia; en C
plano significa checkpoint. Todos los métodos comparten el conjunto del manifiesto.

1. **Uniforme U:** `w_i=1/K`.
2. **Proporcional P:** `w_i = MacroF1_i / suma(MacroF1_j)`. Cada Macro-F1 es la
   del experto CALIBRADO —o media familiar ya definida— con corte 0,5, en los
   mismos sujetos/soportes de AJUSTE de esa repetición. No mezclar métricas
   históricas ni poblaciones distintas. Informar también el rendimiento
   histórico, sin usarlo como otro peso oculto. Métrica no estimable o suma 0:
   P no estimable, sin reemplazarlo por uniforme. El peso no es probabilidad
   de acertar; esta fórmula es una heurística que debe compararse.
3. **Rendimiento conjunto J:** elegir entre candidatos finitos en AJUSTE,
   permitiendo pesos cero; no exigir que el orden siga la Macro-F1 individual.

A conserva su rejilla de **11** pesos: `w_C2=0,0.1,...,1`, `w_V3=1-w_C2`.
Para B, C plano y C jerárquico, se fija esta lista antes de observar resultados:

- U y P: dos candidatos.
- Cada vértice `e_i`: K candidatos (un experto con peso 1).
- `(1−λ)U+λe_i` y `(1−λ)P+λe_i`, con `λ∈{0.25,0.5,0.75}`: 6K candidatos.
- U y P con un componente anulado y los restantes divididos por su suma:
  2K configuraciones offline declaradas. Si la masa restante es 0, configuración
  inválida; no hay sustitución. Esto NO es renormalización por ausencia operativa.

Cota **9K+2** vectores por ajuste, antes de deduplicar. Registrar ID, fórmula,
vector exacto, duplicados, inválidos, conteos y métricas de TODOS los candidatos
en ajuste. Si P no es estimable, declarar ese método y las configuraciones que
lo usan no estimables. No reemplazarlas por búsquedas nuevas.

Selección J: máxima Macro-F1; empate exacto, menos FN, menos FP, menos pesos
positivos y, finalmente, orden lexicográfico de pesos descendente según orden
fijo del manifiesto (V3/C1, C2, FCN, TCN, TST, SVM, LightGBM, RF; semillas 42/43/44).
En A esto conserva la preferencia por V3. Calcular comparaciones desde conteos
enteros/racionales, sin epsilon adaptable. No refinar alrededor del ganador.
U/P que ya estén en J reutilizan resultados; no se atribuyen a más experimentos.

Cero pesos son opciones de J, no una búsqueda adicional de subconjuntos. La
selección del conjunto inicial A/B/C es otro factor; todos sus métodos tienen
los mismos candidatos, incluidos los que resulten perjudiciales. El ganador de
ajuste se aplica una vez al bloque de evaluación. No escogerlo por ese resultado.

## 6. Participantes, reutilización y estabilidad

| Bloque fijado por ID | Repetición 1 | Repetición 2 |
| --- | --- | --- |
| P: 108,118,209,203 | Ajuste | Evaluación descriptiva |
| Q: 116,212,233,217 | Evaluación descriptiva | Ajuste |

Mapa de usos: los checkpoints y sus preparaciones se entrenaron en train
histórico; su selección y el umbral V3 ya usaron validación. La selección de
familias para este protocolo usa la compatibilidad E5-A conocida. Dentro de
cada repetición, calibración, cálculo de Macro-F1 para P y selección J comparten
el bloque de ajuste, por falta de sujetos AFIB para separarlos. El otro bloque
solo evalúa reglas congeladas. No hay división aleatoria por ventanas, ni acceso
al test, ni nuevas etiquetas fisiológicas. **La comparación es exploratoria.**

Solo 203 y 217 aportan AFIB; 217 tiene nueve ventanas AFIB comunes. Además,
ninguno de esos dos aporta N en esta cohorte. El diseño no separa rigurosamente
selección de bases, selección de miembros, calibración y pesos: se declara esa
reutilización, no se presenta como test independiente u OOF de los modelos base.
Los dos predictores ajustados son distintos: no promediar después sus pesos y
atribuir a ese nuevo predictor la evaluación acumulada de los anteriores.

Análisis predefinidos, sin usarlos para buscar un ganador:

- Resultados por cada participante, calibradores, pesos y rango/L1 de variación
  entre repeticiones; tasas y denominadores, no solo una media global.
- Excluir cada participante del AJUSTE y repetir el procedimiento manteniendo
  idéntica evaluación: seis exclusiones de sujetos N potencialmente estimables,
  y dos exclusiones del único AFIB que se marcan **no estimables**. Junto a las
  dos repeticiones principales son como máximo **ocho ajustes válidos** por
  experto/conjunto. No reemplazar al AFIB ausente ni tomarlo de evaluación.
- Ocho resúmenes excluyendo uno de los sujetos de las predicciones de evaluación
  ya congeladas: cero reajustes. Permiten ver cuánto domina cada sujeto, no
  estimar independencia de ventanas ni seleccionar pesos a posteriori.

Si un ajuste que conserva ambas clases falla, se mantiene el fallo. No ejecutar
más semillas, reintentos o búsquedas hasta vencer a V3. Las sensibilidades no
aportan nuevos participantes; con dos AFIB no prueban generalización definitiva.
Un diseño con bases reentrenadas y roles de entrenamiento/calibración/selección/
evaluación separados por sujetos necesitaría OTRO protocolo y presupuesto por
familia. La alternativa histórica de 20 fits CNN no cubre este sistema amplio;
no se autoriza ni se presupuesta entrenamiento base en E5-B aquí.

## 7. Presupuestos prospectivos y contabilidad

**Consumo de este cierre E5-A: cero** inferencias, calibraciones, selección de
pesos, entrenamientos y atribuciones. Los números de esta sección son techos
para solicitar autorización, no resultados. Cada invocación significa un
soporte evaluado por un checkpoint/estimador; V3 cuenta tres miembros. Batches,
calentamientos, paridad y fallos cuentan antes de ejecutarse. Se usa un diario
persistente con reservas, caché por identidad/hash y prohibición de reintentos
fuera de presupuesto. Nunca sumar tiempos históricos de CPU/GPU como medición.

### 7.1 Primera fase: solo scores archivados 10/10, sin RF

A tiene K2; B K7; C plano K13; C jerárquico G7. Los calibradores de hojas se
comparten entre métodos y niveles solo cuando experto, soportes, ajuste,
transformación y parámetros coinciden exactamente. V3 como bloque requiere un
calibrador distinto de sus hojas C1. La jerarquía usa medias internas fijas,
sin otro calibrador de familia.

| Nivel | Nuevas evaluaciones de modelos base | Calibradores, cota si se ejecuta solo | Pesos P | Evaluaciones de candidatos J en ajuste |
| --- | ---: | ---: | ---: | ---: |
| A | 0 | 2×8 = **16** | 8 | 11×8 = **88** |
| B sin RF | 0 | 7×8 = **56** | 8 | (9×7+2)×8 = **520** |
| C plano sin RF | 0 | 13×8 = **104** | 8 | (9×13+2)×8 = **952** |
| C jerárquico sin RF | 0 | **0 adicionales** sobre C plano | 8 | (9×7+2)×8 = **520** |

Para A+B+C, techo conjunto con reutilización: **112 calibradores** (13 hojas +
V3, por ocho ajustes), **32 vectores P**, **2.080 evaluaciones J**. Los totales
de calibradores individuales NO se suman. Dos ajustes son principales; seis
son sensibilidad. No se prueban ocho folds AFIB independientes. U, individuales
y control C1 se evalúan desde las salidas ya calibradas, sin forwards base.

Límite propuesto de esta fase: CPU, cuatro hilos, 30 min y 2 GiB RSS; detener y
conservar si se agota. Son límites, no mediciones. No hay latencia de inferencia
ni coste integral nuevo medido si solo se procesan archivos.

### 7.2 Extensión condicionada: admitir RF en la misma cohorte

Necesita autorización separada para **1.154** salidas `predict_proba` de RF10
más **8** controles de paridad, uno por participante: techo **1.162 invocaciones
RF**. Comprobar preparación, clases y etiquetas nativas contra el archivo;
si falta recarga/pipeline o falla paridad, RF sigue fuera. No reentrenarlo.
No recalcular los otros modelos; reutilizar scores sellados. Tiempo/RSS
propuestos: CPU, cuatro hilos, máximo 2 h y 4 GiB, aún no medidos.

Entonces B K8, C plano K14 y C jerárquico G8. Sus cotas independientes son:
B **64** calibradores / **592** candidatos J; C plano **112** / **1.024**;
jerárquico **0 adicionales** / **592**. Cada uno tiene ocho vectores P.
Con A, un estudio único de estos conjuntos amplios tiene techo **120**
calibradores compartidos y **2.296** candidatos J, con 32 vectores P.

Si primero se ejecutó 7.1, NO contarlo de nuevo: esta extensión añade como
máximo **8** calibradores RF, **24** vectores P y **2.208** candidatos J para
los tres conjuntos que cambian; A permanece. Techo acumulado 7.1+7.2:
**120 fits, 56 vectores P, 4.288 candidatos J y 1.162 invocaciones RF**.
Son comparaciones de dos conjuntos distintos —con/sin RF— identificadas aparte.

### 7.3 Extensión alternativa: recorrido completo 10/5

No es necesaria para cerrar E5-A ni se inicia automáticamente tras 7.1. Requiere
congelar una autorización propia. V3 y los scores C1 de su recibo completo se
reutilizan cuando su identidad/versión lo acrediten; no se repite E4-C3.
Cada experto externo con 1.154 scores necesita **1.726** soportes adicionales
para llegar a 2.880; RF sin scores necesita **2.880**. La alternativa solo pura
requeriría 1.162 externos /2.316 RF y NO permite métricas temporales completas.
No sumar las variantes pura y completa ni rellenar la falta de scores.

| Nivel completo, con RF si admisible | Predicciones faltantes | Controles incluidos (8 por checkpoint) | Techo de invocaciones de modelos base |
| --- | ---: | ---: | ---: |
| A | 1.726 C2 | 32 (8 C2 +24 C1) | **1.758** |
| B | 6×1.726 +2.880 RF =13.236 | 80 (10 checkpoints) | **13.316** |
| C plano y jerárquico, mismo caché | 10×1.726 +2.880 RF =20.140 | 112 (14 checkpoints) | **20.252** |

Los seis externos de B son C2/42, FCN/42, TCN, TST, SVM, LightGBM; los diez de
C incluyen C2×3 y FCN×3. C1/V3 se recuperan de E4-C3, sin nuevas predicciones
masivas. Los controles V3 reutilizan los tres C1 correspondientes; no se suma
otra ejecución del ensemble. Si faltan esos recibos o no acreditan paridad,
se detiene: este techo no autoriza reinferirlos. Sin RF restar 2.880+8 a B/C.
Los niveles están anidados: A+B+C completos usan como máximo **20.252**, no la
suma de las filas. Si RF ya tiene 1.154 salidas acreditadas en 7.2, descontarlas;
no evaluar otra vez un soporte válido. Registrar todos los controles consumidos.

En esta extensión, calibración, P/J y matriz binaria usan exclusivamente los
**2.316 soportes puros N/AFIB**. Los otros **564** se conservan para cobertura y
recorrido, sin convertirlos en etiquetas binarias ni utilizarlos en el ajuste.
Sobre esta cohorte diferente, el techo de calibración/ponderación es el de un
estudio amplio: **120 fits y 2.296 candidatos J**, separados de 7.1/7.2; no sumar
resultados de diferentes rejillas. Límite propuesto de extracción: CPUfloat 32
para redes, cuatro hilos, predictores secuenciales, máximo 6 h y 4 GiB RSS. Si un
estimador exige su precisión histórica distinta, conservarla y declararla.
No presentar estos techos como coste medido ni como permiso vigente.

Registrar tiempo medido de preparación y predictor, total por soporte, p 50,
p 95, máximo y RSS máximo/incremental. Los ocho controles por modelo dan una
medición técnica escasa: distinguir arranque frío, muestra y alcance; no son
un benchmark robusto. En una extensión completa las nuevas evaluaciones amplían
la muestra de coste, conservando tamaño y fases. Una medición integral del
ensemble exige pipeline real equivalente; no inferirla sumando p 95 aislados.
El paralelismo real de residentes, adquisición física y latencia clínica quedan
pendientes. Faltando medición comparable, la integración permanece pendiente.

## 8. Métricas, aceptación y cierre

Por nivel, estructura, método, repetición y participante: matriz con **TP, TN,
FP, FN**, F1-N, F1-AFIB, Macro-F1, sensibilidad AFIB, PPV AFIB, especificidad,
cobertura, indisponibilidades y errores corregidos/nuevos frente a V3. F1 por
clase conserva indisponibilidades como fallos de su clase verdadera; Macro-F1
requiere ambas clases verdaderas. En sujetos monoclase, informar los conteos y
métricas estimables sin inventar discriminación binaria. Conservar todos los
empeoramientos, particularmente reducciones de FP acompañadas de más FN.

Añadir calibradores, pesos efectivos y su estabilidad, Brier/curvas de
calibración descriptivos con denominadores (Brier no mide solo calibración),
cómputo, memoria y tiempos realmente medidos o «no medido». Métricas temporales
solo con recorrido completo compatible y reglas de episodios previamente
congeladas; los mixtos/otros permanecen separados de la matriz binaria.

Criterios propuestos para considerar una validación posterior de integración:
mejora absoluta de Macro-F1≥0,01 frente a V3 en la misma población; FN totales
y por cada participante AFIB no superiores; FP no superiores; cobertura completa
sin renormalización y sin fallos de identidad. En CADA bloque principal de
evaluación: Macro-F1 no inferior a V3, FN y FP no mayores. No ocultar deterioro
en 217 mediante el tamaño de 203. La sensibilidad y variación de pesos se reportan
sin crear después un corte de estabilidad conveniente. Estos criterios no son
umbrales clínicos ni garantizan generalización; el FP≤20 histórico conserva su
estado de no alcanzado y no equivale a una aprobación sanitaria.

Para integrar se propone además cómputo integral p 95≤1,5× V3 y RSS máximo≤1,5× V3,
medidos en el mismo equipo y condiciones. Si no hay medición suficiente, no se
acredita ese criterio. Igual/proporcional/J, arquitecturas y exclusiones implican
múltiples comparaciones exploratorias; no declarar un ganador validado por haber
mirado todos esos resultados. Si varias hipótesis cumplen, informar todas y
priorizar para una evaluación posterior menor coste medido, después menos
checkpoints y orden fijo del manifiesto. Ninguna se activa automáticamente.

Si ningún método aporta una ventaja defendible, **se conserva V3**. No ampliar
búsqueda, semillas, cohortes, umbrales o campañas para obtener una cifra mejor.

## 9. Explicabilidad vinculada a los expertos realmente admitidos

**Nivel 1 · expertos y aritmética.** Por decisión conservar soporte/tensor,
arquitectura, versión y checkpoints; score nativo y tipo, calibrador y recibo
de ajuste, score transformado, peso nominal/efectivo, aporte `w_i×p_i`, suma,
corte/regla, desacuerdos e indisponibilidades. En jerarquía mostrar hojas y
familias sin contarlas dos veces. El motivo de mayor peso se enlaza a U, fórmula
Macro-F1 o búsqueda J y sus resultados de ajuste, no a confianza clínica. La
justificación de selección de familias es distinta de explicar una decisión.

**Nivel 2 · ECG.** La [auditoría de explicabilidad](e5a_explicabilidad_y_criterio_experto.md)
vincula familias a métodos candidatos: IG/oclusión para redes compatibles;
atribuciones de características G2 para árboles y SVM con pipeline, salida y
baseline explícitos. Exigir fidelidad, estabilidad, perturbaciones, referencias,
paridad y controles de parámetros. No sumar mapas de seis características con
mapas temporales ni explicar solo V3 y atribuirlo a todo el ensemble. Si hay
calibradores, explicitar si la salida explicada es nativa, calibrada o agregada;
no omitir esa transformación. Una zona destacada no es causa médica de AFIB.

**Nivel 3 · revisión sanitaria.** La [ficha E6](e6_ficha_revision_experta.md)
separa cálculo, atribución, medición fisiológica disponible y valoración real
de Carlos, todavía pendiente. No se inventan reglas, aprobaciones ni un voto
humano. Mostrar material por etapas y conservar qué vio realmente el experto.

No se ejecuta ni modifica el método del [piloto E6 de V3](e6_protocolo_explicabilidad_propuesto.md).
Su presupuesto es solo V3, no estas 14 hojas. Una atribución multifamilia exige
futuro protocolo/techo por familia antes de calcular mapas. Las cuatro fichas
actuales conservan «atribución no calculada» y «revisión experta pendiente».

## 10. Siguiente autorización concreta

Primero autorizar **nivel A sobre los 1.154 soportes archivados**, con manifiesto
sellado, dos repeticiones principales y sensibilidades descritas: máximo 16
calibradores, ocho vectores P y 88 evaluaciones J; **cero inferencias base y cero
búsqueda de umbral**. Validar el procedimiento, incluidos fallos y trazabilidad,
sin condicionar el paso a B/C a que A gane. No enviar a la web un peso final.

Después, autorización explícita del alcance B/C archivado y, por separado, RF
o recorrido 10/5 si interesan sus costes. No hace falta que A supere V3 para
estudiar diversidad. E6 puede explicar V3 aunque ningún ensemble resulte mejor.
Este cierre conserva código y evidencia E5-A; E5-B y E6 siguen **NO EJECUTADOS**.
