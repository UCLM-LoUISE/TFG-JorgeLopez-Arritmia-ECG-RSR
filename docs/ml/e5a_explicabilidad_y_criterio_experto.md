# E5-A · Explicabilidad del ensemble y criterio experto

Fecha: 09/11/2026. Estado: **auditoría documental y de código**. Nuevas
inferencias, cargas de modelos y atribuciones con pesos entrenados: **cero**.
La propuesta de E6 está [separada y no ejecutada](e6_protocolo_explicabilidad_propuesto.md).

## Cuatro niveles que requieren evidencias diferentes

| Nivel | Evidencia posible | Alcance actual |
| --- | --- | --- |
| Justificación global | Compatibilidad, cobertura, errores, coste y procedimiento de selección de candidatos/pesos | Inventario y diagnóstico E5-A; pesos nuevos pendientes de E5-B |
| Trazabilidad local | Identidad del soporte, scores por miembro, pesos, media, umbral y decisión | Reconstruible desde recibos archivados completos de V3 |
| Atribución al ECG | Influencia de variables o muestras sobre una salida, con método, referencia y controles explícitos | No calculada; propuesta E6 |
| Interpretación sanitaria | Observaciones y revisión documentada por un experto dentro de su alcance | Pendiente de revisión; no hay dictamen de Carlos en esta entrega |

La trazabilidad puede explicar cómo se obtiene una decisión. No identifica por
sí misma una onda, un mecanismo fisiológico ni una causa de AFIB. El acuerdo
entre los tres miembros tampoco es confianza clínica calibrada.

## Qué permiten realmente los candidatos

La elegibilidad y el estado de cada ejecución se conservan en el
[inventario](e5a_inventario_modelos_ritmo.md). La viabilidad matemática de un
explicador no convierte un artefacto parcial en un candidato autorizado.

| Familia | Entrada acreditada en código | Vía local que se podría estudiar | Límite principal |
| --- | --- | --- | --- |
| RF-G2 | Seis estadísticas de amplitud de la ventana en mV | TreeSHAP sobre las seis variables y la salida exacta del estimador | Importancia global de entrenamiento no equivale a contribución local ni a localización temporal |
| LightGBM-G2 | Las mismas seis estadísticas G2 | TreeSHAP con espacio de salida y tratamiento de dependencias explícitos | No confundir score transformado con calibración; distinguir contribuciones en margen y en score |
| SVM-RBF-G2 | G2 y `StandardScaler` ajustado en train; `SVC(probability=False)` | Atribución aditiva sobre el margen del pipeline completo, mediante una propuesta posterior de SHAP con enmascaramiento por grupos | Margen no es probabilidad; sustituciones independientes pueden crear combinaciones imposibles |
| FCN | Tensor de amplitudes; normalizador congelado aprendido en train | IG del score AFIB; oclusión como control | Mantener su preparación propia; no aplicar automáticamente el z-score por ventana de V3 |
| BiLSTM / TCN | Tensor temporal de amplitudes con sus contratos propios | IG u oclusión si la ejecución y la recarga son elegibles | BiLSTM histórico FAILED sigue FAILED; capacidad de calcular gradientes no resuelve su estado |
| TST | Amplitudes proyectadas y posiciones; atención dentro de la ventana | IG del score o perturbación temporal, previa comprobación técnica | Atención no acredita por sí sola explicación; el código usa `need_weights=False` |
| Variantes propias C1/C2; miembros C1 de V3 | Señal filtrada y normalizada dentro del soporte | IG del score AFIB sobre el tensor preparado | Las variantes que comparten checkpoint no son expertos independientes |
| V3 | Tres C1, mismo tensor, media uniforme de scores AFIB | Promedio de atribuciones solo si comparten salida, soporte, baseline y representación | No existen logits conjuntos que puedan inventarse para explicar la decisión final |

Andreotti permanece excluido del ensemble propio y del piloto explicativo.
Las tres longitudes de entrada no son tres familias independientes.

### Variables G2 y sus unidades

En [g2_features.py](../../ml/src/rhythm/g2_features.py), el orden congelado es:

| Variable | Cálculo | Unidad |
| --- | --- | --- |
| `std` | Desviación estándar, `ddof=0` | mV |
| `median` | Mediana | mV |
| `iqr` | Q75 − Q25 | mV |
| `rms` | Raíz de la media del cuadrado | mV |
| `robust_range` | Q95 − Q05 | mV |
| `mean_abs_diff` | Media del valor absoluto de diferencias consecutivas | mV |

No contienen R-R, detección de QRS, onda P ni etiquetas. Desviación, IQR,
RMS y rango robusto pueden depender entre sí; sustituir una variable aislada
no constituye una intervención fisiológica. El escalado del SVM es parte
del pipeline que habría que explicar.

TreeSHAP requiere explicitar cómo representa esa dependencia, su referencia
de fondo y el espacio de salida. La documentación distingue el modo basado
en caminos del árbol y el modo con datos de fondo; la elección puede cambiar
la interpretación. No se calculará en E5-A ni se elegirá el fondo mirando
test. La propuesta inicial, si llegara a autorizarse, usaría un pequeño
fondo de desarrollo identificado por participante y conservaría las
variables correlacionadas como grupos en el análisis de sensibilidad.
El algoritmo para árboles se apoya en [Lundberg et al.](https://arxiv.org/abs/1905.04610)
y en la [API oficial de TreeExplainer](https://shap.readthedocs.io/en/latest/generated/shap.TreeExplainer.html).

Para SVM, explicar el margen con un método genérico exige presupuestar todas
las evaluaciones de coaliciones y ejemplos de fondo. No se traslada sin
medición el presupuesto de las CNN. El marco aditivo está descrito por
[Lundberg y Lee](https://arxiv.org/abs/1705.07874). La importancia por
permutación serviría como diagnóstico global de rendimiento; no explica
un único ECG y debe considerar la
[dependencia entre variables](https://scikit-learn.org/stable/modules/permutation_importance.html).

## Auditoría concreta de V3 y gradientes

Fuentes leídas: [own_model.py](../../ml/src/rhythm/own_model.py),
[own_worker_v3.py](../../ml/src/rhythm/own_worker_v3.py),
[own_worker_e4c2.py](../../ml/src/rhythm/own_worker_e4c2.py),
[e4c1_model.py](../../ml/src/rhythm/e4c1_model.py) y
[own_preparation.py](../../ml/src/rhythm/own_preparation.py).

- La ruta operativa evalúa en `torch.inference_mode()` y transforma salidas
  a listas de Python antes de aplicar la política. No conserva el grafo.
- El adaptador multiescala tiene además `@torch.no_grad()` en `forward`.
- `requires_grad_(False)` en los parámetros protege los pesos; por sí solo
  no impide derivar respecto a la entrada en una ruta separada que construya
  el grafo. No se debe activar el entrenamiento ni BatchNorm.
- La media histórica usa scores AFIB tras softmax y `math.fsum`.
  Convertir scores a `float`, `.tolist()` o utilizar esa suma de Python
  cortaría la ruta diferenciable. No se modifican esos componentes.
- El modelo histórico admite 3.600 muestras. Su cálculo Conv1D/BatchNorm
  en evaluación/ReLU/promedio temporal/capa lineal puede reutilizarse en
  un adaptador explicativo separado a diez segundos, sujeto a paridad.

La opción mínima propuesta es **Integrated Gradients (IG) del score AFIB**
de cada C1, con posterior media uniforme de mapas. IG integra derivadas
entre una referencia y la entrada; su propiedad de completitud permite
comprobar la suma de atribuciones frente al cambio de salida. Se utilizaría
la misma referencia y cuadratura para los tres miembros. Por linealidad,
el promedio representa la atribución de la media de esos scores, sujeto al
error numérico documentado; no se suman mapas de otras representaciones.
Fundamento: [Sundararajan, Taly y Yan, ICML 2017](https://proceedings.mlr.press/v70/sundararajan17a.html)
y [Captum, Integrated Gradients](https://captum.ai/api/integrated_gradients.html).

**Salida explicada:** `S(x) = (p42_AFIB(x) + p43_AFIB(x) + p44_AFIB(x)) / 3`.
El signo positivo favorece ese score respecto al baseline; el negativo lo
reduce. No mide responsabilidad clínica ni probabilidad de acertar.
La clasificación sigue siendo `S > 0.21533401574318606`; igualdad produce N.
El escalón de decisión y el umbral no son el objetivo diferenciable.

Como único control complementario se propone **oclusión temporal** de
celdas fijas de medio segundo, calculando el cambio del mismo score.
[Captum, Occlusion](https://captum.ai/api/occlusion.html) define la sustitución
por una referencia; [Zeiler y Fergus](https://arxiv.org/abs/1311.2901)
estudiaron perturbaciones de regiones en imágenes. Adaptarlo a ECG es una
propuesta que debe verificarse, no un resultado clínico heredado.

## Preparación, soporte y significado del mapa

El primer estudio explicaría el **tensor ya preparado**: filtro causal
Butterworth de orden 2 a 40 Hz, inicializado dentro de cada ventana,
seguido de z-score por ventana, float32. La referencia cero en ese espacio
es analítica, no un ECG normal. El segundo baseline y los controles se
fijan en el protocolo E6 antes de ejecutar.

Perturbar el RAW y volver a filtrar/normalizar sería otro experimento:
cambiar una muestra puede alterar la media y desviación de toda la ventana.
El filtro también tiene retardo dependiente de frecuencia. Superponer el
mapa en el reloj original no permite localizar exactamente una onda o el
inicio clínico de un episodio. No se confunde la cuadrícula del tensor con
la calibración del ADC.

Los controles deben comprobar identidad, paridad, completitud,
convergencia, repetibilidad, sensibilidad a baseline/perturbación y
dependencia de parámetros en copias aisladas. La inspección visual sola
no basta; los ensayos de aleatorización de
[Adebayo et al., NeurIPS 2018](https://arxiv.org/abs/1810.03292)
motivan estos controles. Pasarlos tampoco valida la explicación sanitaria.
Las observaciones de [Jain y Wallace](https://aclanthology.org/N19-1357/)
sobre atención proceden de NLP y justifican exigir evidencia propia antes
de presentar atención de TST como una explicación del ECG.

## Qué está documentado sobre Carlos

Se revisaron el [plan posterior a la tutoría](../sprint/plan_post_tutoria_2026-11-03.md),
la [documentación del estimador de eventos/FC](../architecture/issue_107_replay_fc_localizacion_temporal.md),
el [cierre de cadencias](e4a2_cadencias_resultados.md) y la planificación
local `planificacionFinalTFG.md` y `contexto_maestro_tfg_sprint08_2026-10-11.md`.
Estos documentos prevén que Carlos revise señales, predicciones, errores y
límites. **No se ha encontrado en las fuentes revisadas una rúbrica clínica
aportada por Carlos, una revisión de estos casos ni una aprobación del
modelo.** Esto describe el alcance de la búsqueda, no conversaciones que
no consten en esas fuentes.

| Elemento | Procedencia y estado |
| --- | --- |
| Comparar modelos y buscar explicabilidad | Requisito comunicado por el usuario/tutor |
| Revisión experta de señales, errores y límites | Revisión prevista en la planificación |
| Calidad, regularidad, actividad auricular y morfología | Cuestiones propuestas para el experto; sin umbrales diagnósticos nuevos |
| Rúbrica y dictámenes de Carlos sobre las fichas E5-A | Pendientes |
| Validación clínica del modelo o del mapa | No acreditada |

La [ficha propuesta](e6_ficha_revision_experta.md) distingue característica
realmente consumida por el modelo, medición auxiliar, observación manual e
hipótesis. Una revisión de Carlos se describiría como la de un experto,
sin convertirla en consenso, ground truth automático del ADC ni voto del
ensemble. Si conduce a ajustar el modelo o el explicador, los casos usados
forman parte del desarrollo.

## Entrega actual y siguiente decisión

Las fichas reales E5-A se reconstruyen exclusivamente de recibos archivados
de desarrollo: N correcto, AFIB correcto, falso positivo y falso negativo,
con selección determinista y trazabilidad de los tres miembros. Los campos
de atribución dicen **no calculada**; medición fisiológica, **no disponible**;
revisión sanitaria, **pendiente**. Los ejemplos artificiales de nuevas
ponderaciones se mantienen identificados aparte.

E6 puede estudiar la explicación de V3 aunque E5-B no justifique otro
ensemble. Primero debe aprobarse y congelarse su protocolo, implementar
el adaptador aislado con pruebas artificiales y verificar paridad. E5-A
no instala explicadores, no calcula mapas ni modifica la aplicación.

## Continuidad multifamilia · 09/11/2026

La ampliación del [protocolo E5-B](e5b_protocolo_propuesto.md) mantiene tres
niveles futuros de explicación: expertos/aritmética, atribución al ECG y
revisión sanitaria. Los dos primeros renglones de la tabla inicial —justificación
global y trazabilidad local— forman el nivel de expertos; no se confunden con
atribución temporal. Cada explicación futura debe vincularse al conjunto que
efectivamente supere la admisión, con sus scores nativos y transformados,
calibradores, pesos efectivos, aportes y ausencias. No se explica una combinación
hipotética como si ya se hubiese ejecutado.

La representación plana de C1 y el bloque V3 son alternativas, nunca votos
simultáneos. En una jerarquía se registran hojas y familias sin doble contabilidad.
Los mapas G2, temporales y de salidas calibradas requieren espacios/objetivos
explícitos; no se suman automáticamente. La viabilidad propuesta por familia
en este documento no amplía el piloto E6 ni su presupuesto, que siguen limitados
a V3. Un estudio multifamilia de atribuciones necesitaría su propio protocolo
previo, controles y coste. Las cuatro fichas actuales y los estados
**atribución no calculada** y **revisión experta pendiente** permanecen intactos.
