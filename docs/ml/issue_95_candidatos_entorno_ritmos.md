# Issue #95 · Candidatos y entorno experimental de ritmos ECG

**Fecha:** 1 de octubre de 2026. **Estado:** preparación experimental para revisión; ninguna arquitectura implementada ni comparativa entrenada en esta issue.

**Base:** `develop`, commit `97932d0872079f4b3b5ca96fbeaa8d1c26912a9e`; rama `docs/issue-95-candidatos-entorno-ritmos`. El árbol estaba limpio y contenía #92, #93 y #94 integrados. #85 está integrado mediante `d6650b1`.

## 1. Alcance y dependencias

El objetivo es justificar una comparación pequeña y preparar su ejecución futura. La selección de candidatos representa hipótesis, no resultados ni un ganador anticipado.

Fuentes internas revisadas:

- [#92 · Protocolo de ritmos](issue_92_protocolo_ritmos_ecg.md), `mitbih_rhythm_v1`, revisión 1.0.0.
- [#93 · Caracterización de las capturas](../architecture/issue_93_caracterizacion_ruido_discontinuidades.md): discontinuidades y ruido observados, sin recalcularlos.
- [#94 · Contrato común](../architecture/issue_94_contrato_senal_procesamiento_inferencia.md), `ecg_signal_inference/1.0.0`.
- [#85 · Experimento de latidos congelado](issue_85_modelos_clasicos_ecg.md), [guía ML](README.md), [estructura de ML](../../ml/README.md), configuraciones, dependencias y organización existentes.

Se mantienen N frente a AFIB, MLII seleccionado por nombre, amplitud física en mV y fuente a 360 Hz. Los 44 registros pertenecen a 43 grupos; 201/202 comparten split, pero no reloj ni ventanas. No se modifican la [asignación existente](../../ml/data/splits/mitbih_original/rhythm_protocol_v1.json), etiquetas o reglas de pureza de #92. Cinco y diez segundos son candidatos principales; treinta segundos sigue siendo un análisis secundario de desarrollo.

La exploración de #86 abarcó el corpus completo antes del particionado. Esa exposición previa se declara; desde la asignación, el test permanece reservado y no interviene en ventanas, calidad, preparación, QRS, características, arquitecturas, hiperparámetros, semillas o selección. En #95 no se cargan señales ni se ejecutan métricas sobre test.

**Separación de entornos:** `.venv` conserva el entorno histórico/base anterior a #95, restaurado sin PyTorch mediante su snapshot. `.venv-ritmos` es un entorno independiente, creado en su ruta definitiva, para PyTorch/CUDA y los futuros experimentos de ritmos. [requirements.txt](../../requirements.txt) coincide exactamente con `develop`; las dependencias específicas se fijan en el snapshot de ritmos. El entorno previo y los experimentos, notebooks, modelos, splits y resultados congelados de #85 permanecen intactos (§8 y §14).

## 2. Búsqueda y alcance de la bibliografía

Consulta realizada el 1 de octubre de 2026. Se contrastaron artículos originales, actas/editoriales, manuscritos de los autores, repositorios oficiales y documentación de las bibliotecas. Se buscaron clasificación temporal, AFIB con RR cortos, detección QRS, TST y PatchTST. Las referencias se identifican en §13; no se utilizan blogs como evidencia científica.

Los trabajos generales justifican diferencias entre familias, pero no demuestran su rendimiento en este benchmark. Se distingue expresamente evidencia de método, evidencia sobre ECG y adaptación propia. Los repositorios consultados en `main` sirven para inspección conceptual; antes de reutilizar código se deberá fijar release/commit, licencia y cambios, sin depender de una rama mutable.

## 3. Matriz y selección inicial

**F**: vector pequeño de características de señal y, cuando proceda, RR automático (§6). **E**: secuencia de una ventana ECG preparada con la receta temporal común (§4). Los costes son expectativas cualitativas, no mediciones.

| Familia | Candidato | Implementación prevista | Referencia principal | Justificación N/AFIB | Entrada | Dependencias/preparación | Coste esperado | Prioridad | Riesgos |
|---|---|---|---|---|---|---|---|---|---|
| Control | Dummy | `sklearn.dummy.DummyClassifier(strategy="most_frequent")` | [B01](https://scikit-learn.org/stable/modules/generated/sklearn.dummy.DummyClassifier.html) | Comprobar el efecto de la clase mayoritaria | F; ignora sus valores | Prior aprendido solo en train; misma población | Muy bajo | BASELINE | Accuracy alta puede ocultar ausencia de detección AFIB |
| Clásico | Random Forest | `sklearn.ensemble.RandomForestClassifier` | [B02](https://doi.org/10.1023/A:1010933404324) | Interacciones no lineales entre irregularidad y señal | F | Características reproducibles; sin escalado obligatorio | Bajo/medio, CPU | PRINCIPAL | Sobreajuste a pocos sujetos; importancia no implica causalidad |
| Clásico | SVM RBF | `Pipeline(StandardScaler, SVC(kernel="rbf", probability=False))` | [B03](https://doi.org/10.1007/BF00994018) | Contrastar separación por margen en un vector compacto | F | Escalador ajustado en train; margen como score | Medio; puede crecer mucho con N | PRINCIPAL | Sensible a C/gamma/escala; coste del kernel; margen no es probabilidad |
| Clásico | LightGBM | `lightgbm.LGBMClassifier`, CPU | [B04](https://papers.nips.cc/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html) | Contrastar boosting con RF y SVM | F | Igual extracción; pesos aprendidos solo en train | Bajo/medio, CPU | PRINCIPAL | Pocos sujetos; hojas pequeñas pueden memorizar; resultado de #85 no se transfiere |
| CNN | FCN 1D inspirada en Wang | PyTorch: bloques Conv1D/BatchNorm/ReLU, promedio global, cabeza binaria | [B05](https://doi.org/10.1109/IJCNN.2017.7966039) | Aprender descriptores locales sin QRS anotados | E | Normalización autorizada; kernels/canales declarados antes de ejecutar | Medio, GPU | PRINCIPAL | Campo receptivo local y promedio pueden perder orden RR; kernels se deben justificar en segundos |
| Recurrente | BiLSTM | `torch.nn.LSTM(bidirectional=True)` y cabeza de ventana | [B06](https://doi.org/10.1016/j.neunet.2005.06.042) | Contrastar modelado secuencial con ambas direcciones interiores | E | Estado nuevo por ventana; ninguna muestra posterior al cierre | Medio/alto, secuencial | PRINCIPAL | Coste con 1.800/3.600 pasos; sobreajuste; no predice antes del cierre |
| Temporal | TCN | PyTorch, bloques residuales de Conv1D causal dilatada | [B07](https://arxiv.org/abs/1803.01271) | Contexto temporal amplio y cómputo paralelo | E | Padding/recorte causal interno; campo receptivo declarado; cabeza binaria | Medio, GPU | PRINCIPAL | Campo receptivo insuficiente o padding incorrecto; referencia general, no ensayo AFIB |
| Transformer | TST-Zerveas supervisado | Adaptación PyTorch mínima, sin dependencia `tsai`/`fastai` | [B08](https://doi.org/10.1145/3447548.3467401) | Atención sobre el contexto completo autorizado | E | Posiciones y normalización explícitas; sin preentrenamiento inicial | Alto con tokens por muestra | PRINCIPAL | Atención cuadrática; escasos sujetos; coste del head; adaptación monocanal |
| Transformer | PatchTST-clasificación | Adaptación PyTorch del encoder por patches y head binario | [B09](https://arxiv.org/abs/2211.14730) | Contrastar agrupación de muestras y reducción de tokens | E → patches | Tamaño/stride de patch versionados; sin rellenar pérdidas | Medio/alto; depende de patches | OPCIONAL | Puede perder detalle temporal; publicación original de forecasting |
| Recurrente | LSTM unidireccional adicional | `torch.nn.LSTM(bidirectional=False)` | [B10](https://doi.org/10.1162/neco.1997.9.8.1735) | Alternativa cuando se necesite estado incremental | E | Otro experimento y estado propio | Medio/alto | DESCARTADO POR AHORA | Duplicaría el representante recurrente sin una pregunta adicional fijada |

Se seleccionan **tres clásicos, una CNN, una BiLSTM, una TCN y un TST**: siete candidatos principales. Dummy no cuenta como clásico. PatchTST ocupa un único cupo opcional, sin expansión automática de la búsqueda. CNN y FCN son aquí el mismo representante, no dos modelos.

BiLSTM se conserva porque la unidad de decisión es una ventana completa. Usar información posterior a un punto interior, pero anterior a t, no equivale a usar futuro exterior a `[inicio,t)`. No se conserva una segunda LSTM por cantidad. No se incluyen nuevamente los doce clásicos históricos, XGBoost u otras familias: el conjunto actual ya contrasta árboles embolsados, boosting y margen. No se eligen por el ranking de latidos de #85.

La CNN se inspira en la FCN publicada; no se atribuye a esa publicación una validación de N/AFIB. Su configuración definitiva, incluidos kernels expresados también en tiempo físico, se fijará en Sprint 8 dentro del presupuesto, sin diseñar aquí toda la red. En TCN, se registrarán dilataciones y campo receptivo: con b bloques de dos convoluciones, kernel k, stride 1 y dilataciones `1,2,4,…,2^(b−1)`, una configuración estándar tiene `R=1+2(k−1)(2^b−1)` muestras. Es un cálculo de arquitectura, no una duración clínica mínima.

## 4. Entrada común y contrato

Las redes reciben amplitudes, no IDs, anotaciones o pureza. Forma conceptual externa `(batch, longitud, 1)`; CNN/TCN pueden permutar internamente a `(batch, 1, longitud)`. Sin remuestreo, 5/10 s corresponden a 1.800/3.600 muestras. No se decide filtro, frecuencia preparada, arquitectura completa ni normalización final en #95: esa selección se realiza en desarrollo, conforme a #92.

Todos los candidatos comparten duración elegida, población objetivo, soporte temporal autorizado y preparación temporal. Diferir entre secuencia y características no permite usar más pasado o una preparación incompatible. Normalizadores, imputación aprendida, selección de características y pesos de clase se ajustan solo en el training autorizado, incluido cada fold. Ningún preentrenamiento usa validation/test; no se contempla preentrenamiento en la primera ronda.

Se conserva RAW; el producto preparado referencia receta, configuración y correspondencia temporal. El manifiesto de modelo identifica perfil MLII/mV, mapping 0=N/1=AFIB, preparación, representación, `temporal_policy_ref`, calidad, artefacto/hash y entorno. `WindowPolicy` materializa la política común para cada reloj/época; el modelo no queda ligado al reloj de un registro.

Todo soporte termina antes de t. Replay y Directo deberán producir las mismas ventanas/resultados semánticos con la misma receta; lotes, velocidad, zoom y OFF/ON del visor no cambian el predictor. El detector RR se calcula sobre señal recortada (§6), nunca sobre todo el registro antes de cortar picos.

Un modelo validado con MLII/mV no admite automáticamente A0/ADC_count. Las capturas propias siguen sin ground truth clínico; su perfil experimental y posible transferencia de dominio requieren justificación posterior. No se añaden lógica FN/HF/LF/200/25 ni requisitos derivados de esa nota pendiente.

## 5. Definición de TST y adaptación de PatchTST

### 5.1 TST-Zerveas

Aquí **TST** designa el encoder supervisado de series temporales basado en Zerveas et al. (KDD 2021), adaptado a un canal y dos clases. Proyección lineal de valores continuos, posición aprendible, bloques de atención/transformación con normalización y representación temporal concatenada para una cabeza lineal de clasificación. No es un modelo de lenguaje ni un predictor de valores futuros. La referencia original y [el repositorio de sus autores](https://github.com/gzerveas/mvts_transformer) separan clasificación del preentrenamiento por reconstrucción enmascarada.

Implementación prevista: módulo propio mínimo en PyTorch, identificado `tst_zerveas_supervised_v1`, con BatchNorm, posiciones aprendibles y flatten de las representaciones temporales seguido de cabeza lineal binaria. Capas, dimensión y máscara se registrarán en su configuración antes de ejecutar; cualquier simplificación respecto al original será una adaptación declarada. El repositorio original tiene licencia MIT; si se reutiliza código se conservarán atribuciones y versión. No se implementa ahora.

[`tsai.models.TST`](https://github.com/timeseriesAI/tsai/blob/main/tsai/models/TST.py) es una implementación concreta con sus propios defaults y posibilidad de reducir tokens; no se usa ese nombre como garantía de equivalencia. Se evita añadir `tsai`/`fastai` para un solo encoder. No se fijan de forma implícita sus defaults ni una compresión que cambie la representación común. La atención completa a 3.600 pasos tiene riesgo de memoria; se medirá en el smoke futuro antes de entrenar.

### 5.2 PatchTST-clasificación

Nie et al. (ICLR 2023) estudian **forecasting** mediante patches y procesamiento independiente de canales. La hipótesis trasladada al TFG es reducir tokens manteniendo información temporal útil; no se afirma que el artículo resolviera N/AFIB.

Adaptación prevista: `ventana ECG → patches → proyección/posición → encoder → agregación temporal → cabeza lineal de dos clases`. Con un solo canal no hay combinación entre derivaciones. La partición y el encoder proceden de la referencia; la tarea, agregación y salida N/AFIB pertenecen a esta adaptación. La primera versión supervisada usará promedio de tokens y head binario, sin preentrenamiento ni desnormalizar una predicción de señal. Los patches solo usan muestras interiores; padding de arquitectura, si existe, queda explícito y nunca oculta gaps RAW.

El repositorio oficial, con [licencia Apache 2.0](https://github.com/yuqinie98/PatchTST/blob/204c21efe0b39603ad6e2ca640ef5896646ab1a9/LICENSE), incluye `ClassificationHead` en el subdirectorio autosupervisado: [`PatchTST_self_supervised/src/models/patchTST.py`, commit `204c21e`, líneas 94–110](https://github.com/yuqinie98/PatchTST/blob/204c21efe0b39603ad6e2ca640ef5896646ab1a9/PatchTST_self_supervised/src/models/patchTST.py#L94-L110). Sobre el tensor `[batch, canales, dimensión, patches]`, `x[:,:,:,-1]` selecciona la representación codificada del último patch por canal, seguida de aplanado, dropout y capa lineal de clasificación. El promedio de tokens propuesto aquí es una adaptación propia; la ubicación del código no exige por sí misma preentrenamiento. Su existencia no aporta resultados publicados para este benchmark. [`tsai.models.PatchTST`](https://github.com/timeseriesAI/tsai/blob/main/tsai/models/PatchTST.py) conserva una salida de forecasting: `c_out=2` no basta para convertirla en clasificador.

Permanece **opcional**: se activa solo tras verificar recursos y presupuesto, o como alternativa documentada si TST completo no cabe. Su tamaño y stride de patch se fijarán antes de ejecutar; no abren una búsqueda de nuevas ventanas o filtros. El resultado puede ser peor que el de una CNN y seguir siendo informativo.

## 6. Características clásicas y QRS/RR

### 6.1 Grupos pequeños

| Grupo | Candidatas iniciales | Límites y decisiones pendientes |
|---|---|---|
| G1: RR e irregularidad | Media/mediana RR, desviación RR, CV, IQR/MAD, media de `abs(ΔRR)` y RMSSD | Picos automáticos internos, RR en segundos. Mínimo operativo propuesto: tres RR positivos finitos para el bloque completo, que da dos diferencias sucesivas. No es un umbral fisiológico ni garantía de estabilidad. Registrar número de picos/intervalos y fallos. |
| G2: señal/estadística | Desviación, mediana, IQR, RMS, rango robusto y media de `abs(diff(ECG))` | Calcular sobre el mismo ECG preparado; no pretender delineación P/QRS/T validada. Amplitud/ruido pueden ser atajos de sujeto o adquisición. |
| G3: frecuencia/complejidad | Potencia y entropía espectral del ECG con Welch; entropía de permutación de orden bajo como opción | Bandas, resolución, orden/retardo y estimación se justificarán en desarrollo. Máximo un bloque adicional; no una lista extensa ni selección con test. |

La configuración inicial futura utilizará G1+G2; G3 queda para una única variante acotada, no como obligación. G1 se apoya en [Langley et al.](https://pubmed.ncbi.nlm.nih.gov/22398415/), que estudiaron irregularidad en segmentos breves. Eso no hace estable cualquier estimador con tres intervalos ni valida nuestro QRS. CV usa desviación RR/media RR; no se divide por la media de ΔRR. Se especificarán ddof, fórmulas y unidades antes de implementar.

No se denomina SDNN/NN al RR si no se ha demostrado que los intervalos son sinusales normales. COSEn tiene una construcción específica y evidencia con doce latidos [B12]; SampEn predeterminada, DFA, histogramas complejos y estimación espectral RR no entran en el bloque inicial de 5/10 s. Treinta segundos tampoco garantiza una evaluación HRV clínica. La entropía espectral o de permutación del ECG describe la señal, no actividad autonómica aislada.

Se excluyen **LF, HF y LF/HF de HRV** del conjunto principal. La [Task Force ESC/NASPE](https://doi.org/10.1093/oxfordjournals.eurheartj.a014868) utiliza duraciones muy superiores y recomienda estandarizar análisis breves a cinco minutos. Cinco o diez segundos no permiten interpretar esas bandas de RR como HRV clínica. Esta decisión no interpreta las notas pendientes del tutor.

### 6.2 Detector inicial y temporalidad

Se prevé **WFDB XQRS 4.3.1**, disponible en el entorno, por documentación, configuración e integración mantenible. Se contrastó GQRS: su port Python se declara no desarrollado/soportado en la [documentación oficial](https://wfdb.readthedocs.io/en/latest/processing.html#qrs-detectors); no se añaden dos detectores a la primera búsqueda. No se atribuye a XQRS superioridad demostrada para estas ventanas.

XQRS incorpora banda 5–20 Hz e integración interna; no son el filtro global del visor ni una preparación temporal nueva para todas las familias. Su [código oficial](https://github.com/MIT-LCP/wfdb-python/blob/main/wfdb/processing/qrs.py), contrastado con el instalado, usa `filtfilt`: **no es causal muestra a muestra**. Se crea un detector nuevo con únicamente el array de `[t−L,t)`. Así ninguna consulta usa muestras con tiempo >=t; es procesamiento de una ventana completa compatible con la decisión al cierre de #94. Pasar el registro entero con `sampto=t` no ofrece la misma garantía.

El aprendizaje inicial intenta encontrar ocho latidos y puede volver a parámetros por defecto en 5 s. Sprint 8 comprobará bordes y ese fallback, antes de confiar en los RR; no se alimenta con anotaciones ideales para inicializarlo. La propuesta inicial no utiliza pasado externo ni estado entre ventanas. Si se necesitase contexto adicional, requerirá una receta común declarada y repetición de los candidatos afectados, nunca una ventaja oculta para los clásicos.

### 6.3 Evaluación futura del detector

Antes de entrenar seriamente G1, evaluar XQRS en train/validation, con la misma duración/preparación y picos exclusivamente interiores. Seleccionar de `.atr` los símbolos de beats según la tabla oficial WFDB, incluyendo ectópicos; excluir cambios de ritmo y marcas que no sean beats. Congelar ese mapping antes de medir, sin borrar referencias difíciles por error del detector.

Se utilizará `wfdb.processing.compare_annotations` con `window_width=int(0.1*fs)`, siguiendo el [ejemplo y benchmark oficiales](https://github.com/MIT-LCP/wfdb-python/blob/main/wfdb/processing/evaluate.py). A 360 Hz son 36 muestras y el comparador aplica `abs(diferencia)<36`: tolerancia simétrica estricta menor de 100 ms. No es un valor por defecto ni un umbral clínico; se registrarán unidad y convención exactas si cambia la frecuencia preparada. Emparejamiento uno a uno; no desplazar picos utilizando referencia.

Contar TP, FP y FN; `Se=TP/(TP+FN)`, `PPV=TP/(TP+FP)`, `F1=2TP/(2TP+FP+FN)`. Informar también error temporal de pares, fallback, RR disponibles y cobertura por registro/sujeto, clase y duración. Con cero referencias, Se es no aplicable; con cero detecciones, PPV es no aplicable; F1 es cero si hay errores y no aplicable si no existe ningún beat ni detección. Los conteos agregados se conservan, sin promediar valores no aplicables como ceros. Validation no solapada permite no duplicar beats en el agregado.

No se fija aquí un porcentaje de aceptación inventado. El informe de desarrollo decidirá si los errores/bordes hacen viable G1 y documentará su relación con los fallos de clasificación; sin esa evidencia, no se declara listo el bloque RR para despliegue. Parámetros y regla de aceptación se prefijarán antes de ampliar el entrenamiento de familias.

### 6.4 Pipeline realista y control ideal

**Principal realista:** ECG → XQRS automático → RR → G1/G2 → clasificador. Referencias de ritmo y beat permanecen fuera del predictor. Si faltan RR exigidos, devuelve `unavailable` con motivo, clase y scores nulos; no inventa latidos ni rellena un gap.

**Control ideal separado:** beats anotados → RR de referencia → las mismas fórmulas G1/G2 y la misma familia/configuración. Solo train/validation, con ajustes aprendidos en su training. Se rotula como control de techo condicionado a las anotaciones, no como rendimiento desplegable ni cota superior garantizada. Como mucho una familia finalista clásica, sin ajuste independiente de hiperparámetros. Se publica soporte y diferencia respecto al automático; nunca se mezcla en su ranking principal.

Para evitar seleccionar sobre una extracción favorable, se predeclara una convención del evaluador: la población son todas las ventanas objetivo con calidad técnica común; el fallo RR no la reduce. Cada abstención agrega FN para su clase real, sin FP de otra clase. Macro-F1 mantiene clases fijas 0/1; `sensibilidad_AFIB_completa=aciertos_AFIB/n_AFIB`, `especificidad_N_completa=aciertos_N/n_N` y BA es su media, incluyendo fallos en ambos denominadores. La salida null no es una tercera clase del modelo. Se conserva confusión 2×3 con columna «no disponible», además de matriz 2×2 y métricas condicionales identificadas como complementarias. No se mezclan especificidad condicional y BA completa. Esta precisión operativa de #92 deberá quedar implementada y verificada antes de ejecutar, no se calcula ahora.

La cobertura completa y por sujeto/clase se publica siempre. La convención evita borrar fallos, pero **no elimina toda ventaja posible de abstenerse en macro-F1**, porque también puede evitar un FP; no se afirma que iguale poblaciones disponibles. No se acepta rechazo basado en etiquetas o aciertos, ni elegir una intersección de ventanas a posteriori. Si las diferencias de cobertura impiden una conclusión defendible, se limita la conclusión o se revisa explícitamente el protocolo en desarrollo antes del freeze, sin mover test.

## 7. Referencia ECG para adaptación metodológica

Se elige **Hannun et al., Nature Medicine (2019)** [B15] como referencia ECG para adaptación parcial, junto a Wang para el representante CNN. [La publicación](https://www.nature.com/articles/s41591-018-0268-3) utiliza 91.232 registros de 53.549 pacientes: Zio monocanal, derivación II modificada, 200 Hz, 30 s. Clasifica doce categorías; su clase AF incluye fibrilación y flutter. Reserva pacientes de desarrollo y un test independiente de 328 pacientes, con consenso de tres cardiólogos por registro.

El [manuscrito de los autores](https://escholarship.org/uc/item/6xk3m1jm) describe una CNN residual de 33 convoluciones y salida lineal, con una decisión por 256 muestras (1,28 s), y particiones sin pacientes compartidos; aproximadamente 10% de pacientes se reserva para desarrollo. Sus métricas incluyen AUC ponderada y F1 ponderado por registro, diferentes del macro-F1 binario de #92. Las cifras del resumen de algunas versiones previas difieren; se toma la publicación final como identidad de referencia, no se mezclan versiones.

| Aspecto | Qué se reproduce o adapta | Diferencia respecto a #92 / límite |
|---|---|---|
| Separación de pacientes | Reproducir el principio, no su asignación | MIT-BIH tiene muchos menos sujetos; 201/202 se agrupan |
| Normalización | Adaptar media/desviación ajustadas solo en train, documentadas en [código de los autores](https://github.com/awni/ecg/blob/master/ecg/load.py) | No se normaliza con todo el corpus; receta final se decide en desarrollo |
| Representación | Adaptar señal continua monocanal y salida supervisada | MLII/mV a 360 Hz, 5/10 s y pureza 100%; no Zio a 200 Hz |
| Arquitectura | Contrastar extracción Conv1D; posibles ideas residuales futuras | El primer representante es FCN pequeño, no reproducción de sus 33 convoluciones; kernels en muestras no conservan duración al cambiar fs |
| Objetivo/salida | Adaptar a una etiqueta por ventana N/AFIB | Doce categorías/decisiones temporales originales; AF original agrega flutter, aquí AFL queda fuera |
| Métricas | Reportar las de #92 | No comparar directamente nuestro macro-F1 con F1/AUC ponderados de la publicación |

No se promete reproducir exactamente resultados: el entrenamiento original es privado, protocolos y etiquetas difieren, y el [repositorio oficial](https://github.com/awni/ecg) usa dependencias históricas Keras/TensorFlow y licencia GPL-3.0. No se importa ese stack ni sus pesos. Se reproducen principios comprobables y se identifican adaptaciones; no se proclama equivalencia clínica ni superioridad sobre cardiólogos.

## 8. Entornos independientes y comprobaciones reales

Se conserva el [snapshot previo](../../ml/requirements-pre-issue95.lock.txt) de 124 paquetes para reconstruir y verificar `.venv`: reproduce exactamente el estado registrado al comenzar #95, sin afirmar que identifica todos los entornos históricos de #85. El entorno de ritmos utiliza su [snapshot independiente](../../ml/requirements-ritmos.lock.txt), de 146 paquetes, y PyTorch 2.10.0+cu128 desde [el índice y las instrucciones oficiales](https://pytorch.org/get-started/previous-versions/). No se añaden `tsai`, `fastai` ni bibliotecas externas de arquitecturas; tampoco se modifica el Python del sistema.

NCCL permanece en **2.30.4 en `.venv`**. La build de PyTorch requiere **2.27.5 exclusivamente en `.venv-ritmos`**; XGBoost 3.2.0 funciona en ambos entornos. Los dos snapshots no se instalan conjuntamente, ya que fijan versiones incompatibles de NCCL. SciPy 1.17.1 está presente en ambos snapshots; su declaración directa en los requisitos base se deja como deuda separada, sin modificar `requirements.txt` en #95.

### 8.1 Reproducción de los entornos

Desde la raíz del repositorio, en Linux x86_64 con Python 3.12.3, para una instalación nueva del entorno histórico/base:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install --no-cache-dir -r requirements.txt -r ml/requirements-pre-issue95.lock.txt
.venv/bin/python -m pip check
.venv/bin/python --version
```

Para una instalación nueva e independiente de ritmos:

```bash
python3.12 -m venv .venv-ritmos
.venv-ritmos/bin/python -m pip install --no-cache-dir -r requirements.txt -r ml/requirements-ritmos.lock.txt --extra-index-url https://download.pytorch.org/whl/cu128
.venv-ritmos/bin/python -m pip check
.venv-ritmos/bin/python --version
```

Los comandos corresponden a instalaciones nuevas; no ordenan borrar entornos existentes. Cada `venv` se crea en su ruta definitiva, sin mover ni renombrar otro entorno. Ambos tienen `include-system-site-packages=false`. Los snapshots fijan versiones directas y transitivas realmente observadas, incluidos pip y setuptools; `pip freeze --all` permite incluir también pip en el contraste. La comparación final normaliza nombre y versión de todas las distribuciones instaladas.

Son snapshots específicos de Linux x86_64/Python 3.12.3, no locks multiplataforma ni archivos con hashes de wheels. El de ritmos conserva la build CUDA 12.8 y NCCL; cada ejecución posterior debe guardar además código, semilla y hardware. Otra plataforma o Colab necesita un perfil explícito y comprobado. El driver NVIDIA es externo al entorno Python y no se instala ni cambia aquí; la wheel CUDA no equivale a instalar el toolkit del sistema. `--no-cache-dir` evita aumentar la caché existente y no la borra. `.venv/` ya estaba ignorado; se añade únicamente `.venv-ritmos/` a `.gitignore`.

### 8.2 Registro de verificación

Comprobaciones realizadas el 1 de octubre de 2026, sin señales ECG ni arquitecturas:

| Comprobación | Resultado observado |
|---|---|
| Python | 3.12.3 en ambos entornos |
| Imports NumPy / pandas / SciPy | OK en ambos; 2.4.4 / 3.0.2 / 1.17.1 |
| Imports scikit-learn / WFDB | OK en ambos; 1.8.0 / 4.3.1 |
| Imports LightGBM / XGBoost | OK en ambos; 4.6.0 / 3.2.0 |
| Imports matplotlib / joblib / ipykernel | OK en ambos; 3.10.9 / 1.5.3 / 7.2.0 |
| Entorno histórico `.venv` | 124 paquetes; 0 añadidos, 0 ausentes, 0 versiones distintas frente al snapshot previo; PyTorch ausente; NCCL 2.30.4 |
| Entorno `.venv-ritmos` | 146 paquetes; 0 añadidos, 0 ausentes, 0 versiones distintas frente a su snapshot; PyTorch 2.10.0+cu128; NCCL 2.27.5 |
| Dependencias | `pip check` sin conflictos en cada entorno |
| CPU | AMD Ryzen 7 5800H, 8 núcleos / 16 hilos |
| RAM física | 16.066.940.928 bytes, aproximadamente 14,96 GiB; disponibilidad variable |
| GPU visible por sistema | NVIDIA GeForce RTX 3060 Laptop GPU; 6.144 MiB; driver 595.91.07 |
| GPU utilizable por `.venv-ritmos` | `torch.cuda.is_available()=True`; `torch.version.cuda=12.8`; capacidad 8.6 |
| Memoria CUDA consultada | Libre 5.930.745.856 bytes / total 6.088.359.936 bytes tras inicializar CUDA; distinta de la memoria física informada por NVML |
| Operación real GPU | `x=[0,1,2,3]`, suma de cuadrados =14; backward devuelve `[0,2,4,6]`, coincide exactamente con lo esperado |
| Espacio al finalizar | `df -h`: 14 GiB libres; `.venv` 1,4 GiB, `.venv-ritmos` 7,8 GiB y caché pip 7,4 GiB; medidas de ocupación variables |

La consulta de sistema y la operación real de PyTorch se ejecutaron con acceso al controlador fuera del sandbox, que no lo exponía correctamente. El tensor y su gradiente verifican el framework, no el entrenamiento de una arquitectura ni su reproducibilidad numérica general.

Antes de rectificar se registraron **16.566.640.640 bytes libres**, `.venv` ampliado de 7,8 GiB y caché pip de 7,4 GiB. Se comprobaron los snapshots y sus hashes fuera del entorno. Se creó `.venv-ritmos` limpio y se validaron sus imports, dependencias, 146 versiones y operación GPU. Solo entonces se restauró `requirements.txt` al contenido exacto de `develop`, se eliminó únicamente el `.venv` ampliado y se reconstruyó con el snapshot previo. No se borraron datos, modelos, informes ni caché pip.

Evidencia SHA-256 de los snapshots:

| Snapshot | Antes de rectificar | Al finalizar |
|---|---|---|
| Previo de 124 paquetes | `17b7ee0d8b96c6ff729c2ba68129cc664f2329b4543143f6c87d9e53881a92f2` | Mismo hash; archivo intacto |
| Ritmos de 146 paquetes | `46324345db83f382a2994ddfc1dfc96c8298ac72ae18ce5a4809c080db13bb1c` | `f19c222afa03b19f4665934e50af3524fdf00af0af100921c29c7691164630dd` |

En el snapshot de ritmos solo se corrigieron los comentarios del encabezado para identificar `.venv-ritmos` y el índice CUDA explícito; no cambió ninguna versión.

Prueba mínima reproducible del framework; no entrena un modelo:

```bash
.venv-ritmos/bin/python -B - <<'PY'
import torch
print(torch.__version__, torch.version.cuda, torch.cuda.is_available())
assert torch.cuda.is_available()
x = torch.arange(4, device="cuda", dtype=torch.float32, requires_grad=True)
y = (x * x).sum()
y.backward()
torch.cuda.synchronize()
assert y.item() == 14
assert x.grad.cpu().tolist() == [0., 2., 4., 6.]
print(torch.cuda.get_device_name(0), torch.cuda.mem_get_info())
PY
```

No se deduce que TST a 3.600 tokens quepa con cualquier batch en 6 GB: el smoke de cada arquitectura sigue pendiente. En `.venv-ritmos`, CPU local será el primer recurso para los clásicos y GPU local es utilizable para los smoke posteriores; Colab sigue siendo contingencia sin verificación realizada aquí.

## 9. Presupuesto FUTURO, finito y por etapas

No se ejecuta en #95. Todas las configuraciones y variantes consumen cupo, incluso fallos/reintentos. La unidad «ajuste» es un entrenamiento/configuración/semilla; los miniensayos técnicos de etapa 0 se cuentan aparte. No se hace un producto cartesiano de ventanas × filtros × arquitecturas × hiperparámetros.

### 9.1 Antes de ampliar familias

Referencia ligera predeclarada: **RF sobre G2**, sin RR, 200 árboles, `min_samples_leaf=5`, `max_features="sqrt"`, pesos balanced calculados con train, semilla 42 y cuatro hilos. Esta referencia evita que la comparación temporal dependa de distintos fallos QRS. No será automáticamente el ganador clásico: la comparación final utiliza la representación declarada para cada ensayo.

Orden de #92: construir train/validation; comparar 5/10 s con preparación inicial sin filtrado adicional y mismo G2; decidir duración sobre instantes comunes cada 10 s (`[t−5,t)` frente a `[t−10,t)`), bloques puros de 10 s y validez común independiente de aciertos. Informar también cobertura de rejillas nativas. Después estudiar como máximo tres preparaciones totales, incluida ausencia de filtrado adicional; finalmente, una alternativa stride L/2 solo en train. Congelar la receta común antes de ampliar familias.

Se reservan **seis ajustes**: dos para duración, hasta tres para preparación y uno para stride; el cupo de preparación es una cota conservadora aunque se pueda reutilizar una ejecución. Filtros y remuestreo concretos siguen pendientes de evidencia de Sprint 8. Evaluación QRS: como máximo dos variantes de configuración en desarrollo, sin cambiar una tolerancia de matching después de ver resultados. Si requieren revisar la preparación común, hacerlo antes del cribado de familias.

### 9.2 Etapas y cotas

| Etapa | Ejecución futura | Cota |
|---|---|---|
| 0: smoke | Una configuración por cada siete principales, Dummy y PatchTST si se activa. Redes: shapes, hasta dos minibatches con forward/loss/backward; clásicos/Dummy: fit mínimo y predict. Todos: finitud, memoria y serialización/recarga | Hasta 9 miniensayos iniciales y 2 reintentos técnicos globales: 11 invocaciones, seed 42. Datos sintéticos y, después, lote pequeño de train; nunca selección por su resultado |
| 1: cribado | Una configuración por los siete principales, un Dummy, una PatchTST opcional; duración/preparación ya comunes | Hasta 9 ajustes, seed 42 |
| 2: refinamiento | Como máximo tres familias promocionadas; dos configuraciones adicionales por familia | Hasta 6 ajustes, seed 42; variantes de representación, balanceo o arquitectura incluidas, no cupos adicionales |
| 3: finalistas | Máximo dos configuraciones; repetir 43 y 44, reutilizar 42 | Hasta 4 ajustes adicionales. SVM determinista no necesita simular tres repeticiones idénticas |
| Control por sujetos | Cinco ajustes por finalista según #92 §6.1.1 | Hasta 10 ajustes, seed 42; hiperparámetros fijos, sin early stopping en sujetos evaluados |
| Control RR ideal | Una familia clásica finalista y misma configuración; descriptivo, fuera del ranking | Hasta 1 ajuste, seed 42 |

**Cota anterior al freeze:** `6+9+6+4+10+1 = 36 ajustes`, hasta once invocaciones smoke y dos configuraciones QRS. No se consume todo el cupo por obligación. Treinta segundos puede tener un único análisis descriptivo de representación/cobertura en desarrollo, sin entrenamiento adicional ni ranking. Cualquier ampliación requiere revisión explícita antes de ejecutarse.

Redes: máximo **60 épocas**, patience **8**, un checkpoint por configuración elegido por macro-F1 de validation; empates conservan la primera época. Para tres repeticiones se reporta media de métricas globales por seed y dispersión; no se escoge la mejor seed ni se fusionan predicciones como ensemble sin declararlo. Los desempates de #92 se aplican sobre esos agregados.

RF: máximo 500 árboles. LightGBM: máximo 500 iteraciones, posible early stopping con 30 rondas sobre validation, misma métrica primaria mediante evaluación explícita. SVM: máximo 20.000 iteraciones; aviso de no convergencia impide promocionar esa configuración como entrenamiento validado. La configuración inicial de cada familia se registra antes de ejecutar; no se reutilizan los hiperparámetros seleccionados con el test de latidos.

Para redes/LightGBM en el control de cinco sujetos, fijar antes del control el número de épocas/iteraciones, por ejemplo la mediana de los presupuestos elegidos en las repeticiones de desarrollo, dentro de las cotas anteriores. Entrenar exactamente ese presupuesto en cada fold: nunca early stopping ni elección de checkpoint con el sujeto reservado. Reajustar escalado y balanceo únicamente en los 28 grupos de training del fold. Los cinco grupos AFIB se reservan en el orden `201_202`, `203`, `210`, `217`, `222`, junto con los seis grupos N asignados por #92. Son controles de sensibilidad posteriores a selección, no CV anidada ni estimación independiente.

Después del freeze y su revisión, como máximo un reajuste train+validation por finalista (dos) con seed 42 y presupuesto ya fijado, sin parada sobre test. Solo esos artefactos/configuraciones congelados podrán evaluarse una vez en test conforme a #92. Esa fase queda fuera del trabajo de #95 y no selecciona un nuevo ganador con test.

### 9.3 Reasignación documental para #105

El 10 de octubre de 2026, [#105](issue_105_metodos_publicados_comparacion_propia.md) reasigna el único cribado y el único smoke opcionales de PatchTST a la adaptación ResNet de Andreotti. PatchTST queda inactivo y no se reactiva automáticamente como alternativa de recursos. Se conservan los siete principales, incluido TST, y Dummy. No cambian las cotas: 36 ajustes científicos previos al freeze, hasta once invocaciones smoke, dos configuraciones QRS y dos reajustes finales posteriores. Andreotti utiliza un fit base, sin refinamientos por defecto, y solo si es finalista las seeds y controles de los cupos compartidos. El RF-G2_common condicional de #105 consume como máximo un refinamiento RF si esa familia promociona conforme a §10, dentro de sus dos variantes y de las seis globales. No se añade otra bolsa de ajustes ni se reabren duración, preparación o resultados congelados de #103/#104.

## 10. Promoción, parada y medición de coste

Promocionar solo configuraciones que superen los controles técnicos, sean compatibles con #92/#94, no usen datos privilegiados/futuro, tengan evaluación válida sobre ambas clases y publiquen población, fallos y cobertura. Debe mantenerse el soporte de desarrollo exigido en #92: tres sujetos AFIB en train y dos en validation, al menos dos ventanas elegibles por sujeto AFIB. No se compensa falta de soporte moviendo test.

Para refinamiento, ordenar por macro-F1 de validation y reglas de #92; como máximo tres familias, con coste y cobertura explícitos. Para finalistas, como máximo dos configuraciones técnicamente válidas; resultados por sujeto obligatorios. Que una Transformer pierda no invalida el estudio; si no supera Dummy, se informa y no se amplía la búsqueda para conseguir una victoria.

Desempate exacto: conservar macro-F1 a no más de **0,005 del máximo**; dentro de ese conjunto, balanced accuracy a no más de **0,005 del máximo del subconjunto**; luego menor latencia mediana completa en el mismo equipo/condiciones, menor tamaño serializado e ID lexicográfico. Margen operativo, no significación estadística. Reportar PR/F1 por clase, sensibilidad AFIB, especificidad N, confusión y cobertura, distinguiendo métricas completas/condicionales (§6.4).

Parar una configuración por pérdida no finita, error de integridad/compatibilidad, leakage, falta de convergencia o recursos insuficientes. GPU: un proceso de entrenamiento a la vez; batch inicial pequeño y máximo dos reducciones técnicas prefijadas en todo el smoke, que consumen sus dos reintentos globales. No resolver OOM cambiando solo para esa familia la frecuencia, población o ventana. Como guardas de programación, máximo dos horas de pared por ajuste inicial/refinado y RAM del proceso limitada operativamente a 10 GiB; si se exceden se registra ejecución censurada, no se proclama convergencia ni un tiempo medido esperado. Colab o una revisión de presupuesto requieren el mismo protocolo y registro de entorno.

La dispersión entre 42/43/44 y el control de sujetos no se convierten en un umbral nuevo elegido tras observar datos. Se informan dependencia de 203, cambios de orden, métricas/soporte de cada fold y resultados descriptivos con/sin 203, sin elegir el subconjunto favorable. Si un fold pierde una clase, se declara no evaluable y se revisa viabilidad antes del freeze. El control no cambia automáticamente ganador, regla principal o test.

Medición futura en el mismo hardware: `perf_counter` para pared; GPU sincronizada antes/después, separar carga, preparación, ajuste, selección de checkpoint e inferencia. Inferencia completa incluye receta, QRS/características cuando existan, transferencias y modelo; comparar batch=1 con la misma población/política, diez calentamientos y hasta cien ventanas de desarrollo preseleccionadas sin aciertos. Reportar mediana/p95, número disponible/fallido y throughput aparte, sin confundir latencia con batch throughput. La selección usa la mediana completa; la de solo forward es complementaria.

Guardar RSS máximo/medición muestreada, memoria CUDA asignada y reservada máximas, número de parámetros entrenables/totales, tamaño de artefacto y elementos de preparación, versiones/driver/dispositivo, semillas, threads/batch y determinismo. Los diez calentamientos y las ventanas de coste no abren nuevos ejemplos de test. El tamaño serializado debe incluir transformadores necesarios para inferencia. No se inventan tiempos de entrenamiento o ganancias de rendimiento en esta issue.

## 11. Organización futura y primera ejecución

Se sigue la estructura actual; estas rutas son propuestas, no carpetas vacías creadas:

| Contenido | Ruta prevista | Git |
|---|---|---|
| Notebooks posteriores a 09/auditoría | `ml/notebooks/10_...ritmos.ipynb` y siguientes, tras comprobar numeración libre | Código/análisis legible; sin señales ni outputs pesados |
| Lógica reutilizable | `ml/src/rhythm/` y generación en `ml/src/data/` | Código probado; no lógica esencial solo en notebook |
| Configuraciones de ensayo | `ml/configs/rhythm_v1/` | Pequeñas, declarativas; IDs/hashes y presupuesto |
| Manifest/split/ventanas | `ml/data/manifests/`, `ml/data/splits/mitbih_original/` | Identidad/listas pequeñas sin ECG; partición principal no se sobrescribe |
| Datos preparados | `ml/data/processed/rhythm_v1/` | Local, ignorado; sin duplicar originales |
| Checkpoints y manifiestos de modelo | `ml/models/rhythm_v1/<run_id>/` | Local, ignorado; configuración/hash pequeños se referencian desde configs |
| Métricas, resultados, figuras y logs | `ml/reports/rhythm_v1/<run_id>/` | Derivados locales ignorados; evidencia seleccionada en `docs/ml/` |
| Temporales | Subdirectorio `tmp/` del run bajo `ml/reports/rhythm_v1/` | Local, ignorado; limpieza específica, sin tocar #85 |
| Entornos y trazabilidad | `.venv/` histórico, `.venv-ritmos/` para ritmos; `requirements.txt`, `ml/requirements-pre-issue95.lock.txt` y `ml/requirements-ritmos.lock.txt` | Ambos entornos ignorados; requisitos base y snapshots sí versionables |

Primer experimento en Sprint 8: construir y verificar **solo train/validation**, verificar la receta/población común con pruebas de datos sintéticos, y ejecutar los dos ajustes RF-G2 para comparar 5/10 s en CPU local usando `.venv-ritmos`. Después se ajusta Dummy una sola vez con la duración/receta elegidas, consumiendo su cupo de cribado. A continuación, evaluación QRS/preparación y congelación temporal; después smoke de redes en la GPU local. No se interpreta la prueba tensorial de #95 como aprobación de memoria/tiempo de las arquitecturas.

Colab queda como contingencia, no entorno ya validado: registrar máquina/GPU/dependencias, mismas configuraciones y semillas, sin publicar capturas propias ni duplicar datasets innecesariamente. Las características y redes se ajustarán desde cero sobre el training de ritmos; #85 no aporta pesos, índices ni métricas de selección.

## 12. Riesgos y decisiones aplazadas

Pocos sujetos AFIB, fuerte influencia posible de 203, etiquetas puras frente a transiciones reales, sesgo de selección de MIT-BIH y dominio distinto del dispositivo limitan las conclusiones. No se presentan miles de ventanas como miles de pacientes ni una prueba técnica de GPU como validación científica.

Sprint 8 resolverá, con desarrollo y dentro de las cotas: duración 5/10, preparación/normalización/remuestreo si se justifica, bordes XQRS, aceptación del bloque RR, parámetros de G3 si se activa y configuración exacta de redes. La instrumentación/adquisición y OFF/ON visual pertenecen a sus issues correspondientes. No se aumenta FIFO, modifica firmware, integra inferencia web o evalúa clínicamente la señal propia en #95.

## 13. Referencias identificadas y papel en el TFG

| ID | Autores, título, año y publicación | Identificador/fuente primaria | Papel |
|---|---|---|---|
| B01 | Scikit-learn, *DummyClassifier*, documentación de API | [API oficial](https://scikit-learn.org/stable/modules/generated/sklearn.dummy.DummyClassifier.html) | Baseline mayoritario |
| B02 | Breiman, L. *Random Forests*. 2001, Machine Learning 45:5–32 | [DOI 10.1023/A:1010933404324](https://doi.org/10.1023/A:1010933404324) | Árboles embolsados |
| B03 | Cortes, C.; Vapnik, V. *Support-vector networks*. 1995, Machine Learning 20:273–297 | [DOI 10.1007/BF00994018](https://doi.org/10.1007/BF00994018) | Clasificador de margen/kernel |
| B04 | Ke, G.; Meng, Q.; Finley, T.; Wang, T.; Chen, W.; Ma, W.; Ye, Q.; Liu, T.-Y. *LightGBM: A Highly Efficient Gradient Boosting Decision Tree*. 2017, NeurIPS 30 | [Actas originales](https://papers.nips.cc/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html) | Boosting y eficiencia; sin DOI inventado |
| B05 | Wang, Z.; Yan, W.; Oates, T. *Time Series Classification from Scratch with Deep Neural Networks: A Strong Baseline*. 2017, IJCNN | [DOI 10.1109/IJCNN.2017.7966039](https://doi.org/10.1109/IJCNN.2017.7966039), [manuscrito](https://arxiv.org/abs/1611.06455) | FCN de clasificación temporal, no benchmark AFIB |
| B06 | Graves, A.; Schmidhuber, J. *Framewise Phoneme Classification with Bidirectional LSTM and Other Neural Network Architectures*. 2005, Neural Networks 18:602–610 | [DOI 10.1016/j.neunet.2005.06.042](https://doi.org/10.1016/j.neunet.2005.06.042) | Bidireccionalidad; evidencia de método, no ECG |
| B07 | Bai, S.; Kolter, J. Z.; Koltun, V. *An Empirical Evaluation of Generic Convolutional and Recurrent Networks for Sequence Modeling*. 2018, preprint | [arXiv 1803.01271](https://arxiv.org/abs/1803.01271), [repo MIT](https://github.com/locuslab/TCN) | TCN; no se atribuye una conferencia revisada |
| B08 | Zerveas, G.; Jayaraman, S.; Patel, D.; Bhamidipaty, A.; Eickhoff, C. *A Transformer-based Framework for Multivariate Time Series Representation Learning*. 2021, KDD:2114–2124 | [DOI 10.1145/3447548.3467401](https://doi.org/10.1145/3447548.3467401), [repo MIT](https://github.com/gzerveas/mvts_transformer) | Definición de TST y límites de adaptación |
| B09 | Nie, Y.; Nguyen, N. H.; Sinthong, P.; Kalagnanam, J. *A Time Series is Worth 64 Words: Long-term Forecasting with Transformers*. 2023, ICLR | [arXiv 2211.14730](https://arxiv.org/abs/2211.14730), [repo Apache-2.0](https://github.com/yuqinie98/PatchTST) | Patches; adaptación de clasificación explícita |
| B10 | Hochreiter, S.; Schmidhuber, J. *Long Short-Term Memory*. 1997, Neural Computation 9:1735–1780 | [DOI 10.1162/neco.1997.9.8.1735](https://doi.org/10.1162/neco.1997.9.8.1735) | Familia recurrente; la LSTM moderna no reproduce literalmente el diseño original |
| B11 | Langley, P.; Dewhurst, M.; Di Marco, L. Y.; Adams, P.; Dewhurst, F.; Mwita, J. C.; Walker, R.; Murray, A. *Accuracy of algorithms for detection of atrial fibrillation from short duration beat interval recordings*. 2012, Medical Engineering & Physics 34:1441–1447 | [DOI 10.1016/j.medengphy.2012.02.002 / PubMed](https://pubmed.ncbi.nlm.nih.gov/22398415/) | Irregularidad RR en ventanas cortas; no valida nuestro QRS/split |
| B12 | Lake, D. E.; Moorman, J. R. *Accurate estimation of entropy in very short physiological time series: the problem of atrial fibrillation detection in implanted ventricular devices*. 2011, AJP Heart 300:H319–H325 | [DOI 10.1152/ajpheart.00561.2010 / PubMed](https://pubmed.ncbi.nlm.nih.gov/21037227/) | COSEn con construcción específica; motivo para no asumir SampEn estándar |
| B13 | Task Force ESC/NASPE. *Heart rate variability: Standards of measurement, physiological interpretation, and clinical use*. 1996, European Heart Journal 17:354–381 | [DOI 10.1093/oxfordjournals.eurheartj.a014868](https://doi.org/10.1093/oxfordjournals.eurheartj.a014868) | Duración/estacionariedad HRV; excluir LF/HF en 5/10 s |
| B14 | Bandt, C.; Pompe, B. *Permutation Entropy: A Natural Complexity Measure for Time Series*. 2002, Physical Review Letters 88:174102 | [DOI 10.1103/PhysRevLett.88.174102](https://doi.org/10.1103/PhysRevLett.88.174102), [Welch en SciPy](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.welch.html) | Complejidad opcional del ECG y cálculo espectral; sin interpretación clínica |
| B15 | Hannun, A. Y.; Rajpurkar, P.; Haghpanahi, M.; Tison, G. H.; Bourn, C.; Turakhia, M. P.; Ng, A. Y. *Cardiologist-level arrhythmia detection and classification in ambulatory electrocardiograms using a deep neural network*. 2019, Nature Medicine 25:65–69 | [DOI 10.1038/s41591-018-0268-3](https://www.nature.com/articles/s41591-018-0268-3) | Referencia ECG para adaptación, no reproducción exacta |
| B16 | MIT-LCP, WFDB Python 4.3.1, documentación y código; PhysioNet, GQRS | [WFDB](https://wfdb.readthedocs.io/en/latest/processing.html), [GQRS original](https://physionet.org/physiotools/wag/gqrs-1.htm) | Detector, evaluación y tolerancia temporal explícita |
| B17 | PyTorch, instrucciones de instalación y API CUDA | [Versiones oficiales](https://pytorch.org/get-started/previous-versions/), [semántica CUDA](https://docs.pytorch.org/docs/stable/notes/cuda) | Build verificada y operación real, no solo nvidia-smi |

## 14. Validación y Definition of Done

Validaciones ejecutadas tras separar los entornos:

- Imports de §8.2 correctos; `pip check` sin conflictos en **cada entorno**. `.venv` contiene las **124 versiones** del snapshot previo y `.venv-ritmos` las **146 versiones** del snapshot de ritmos: en ambos contrastes hay **0 paquetes añadidos, 0 ausentes y 0 versiones distintas**. PyTorch está ausente del histórico; la operación GPU y backward funcionan en el entorno independiente.
- `.venv/bin/python -B -m unittest discover -s ml/tests -p 'test_*.py'`: **53 tests correctos**, 1,190 s.
- `.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_*.py'`: **53 tests correctos**, 0,893 s.
- Se usa la batería existente con sus fixtures, sin tests nuevos ni reejecución de los notebooks/experimentos congelados. El workflow final que ejercitan los tests no evalúa el test real de ritmos ni vuelve a predecir el test real de #85; los tiempos registrados son de tests, no de entrenamiento.
- Comparación SHA-256 antes/después: **72 archivos científicos protegidos sin cambios**, incluidos modelos/informes locales de #85, notebooks, split/configuración/módulos de latidos y entregables de #92/#93/#94. No se cargaron los modelos para volver a predecir ni se recalcularon sus resultados.
- `requirements.txt` es idéntico, byte a byte, al de `develop` anterior a #95. El snapshot previo conserva su hash; el de ritmos solo cambia en dos comentarios, sin cambios de paquetes. NCCL 2.30.4 permanece en `.venv` y 2.27.5 se instala exclusivamente en `.venv-ritmos`.
- No se crean arquitecturas, notebooks, datasets, checkpoints o scripts de versiones. Los únicos entregables nuevos son este documento y dos snapshots pequeños; la modificación de `.gitignore` añade únicamente `.venv-ritmos/`. Ningún archivo interno de los entornos se incluye en Git.

Comprobaciones Git del cierre, sin commit/push/PR/merge:

```bash
git diff --check
git diff --cached --check
git diff --no-index --check /dev/null docs/ml/issue_95_candidatos_entorno_ritmos.md
git diff --no-index --check /dev/null ml/requirements-ritmos.lock.txt
git diff --no-index --check /dev/null ml/requirements-pre-issue95.lock.txt
git status --short
git diff --stat
```

Las comprobaciones de diff finalizan sin errores de whitespace. Los enlaces internos resuelven a archivos existentes; los entregables no contienen patrones de credenciales, rutas personales absolutas, señales ni artefactos pesados. La bibliografía y las decisiones científicas se conservan; la frase concreta de PatchTST se precisó contra su implementación oficial (§5.2). `git diff --stat` muestra solo una línea añadida en `.gitignore`, ya que los tres entregables nuevos no están añadidos al índice. El status comprobado es:

```text
 M .gitignore
?? docs/ml/issue_95_candidatos_entorno_ritmos.md
?? ml/requirements-pre-issue95.lock.txt
?? ml/requirements-ritmos.lock.txt
```

El criterio de aislamiento e inmutabilidad vuelve a cumplirse literalmente: entorno histórico restaurado, requisitos base intactos y entorno de ritmos independiente y funcional, además de la integridad científica de #85.

| Nº | Definition of Done | Estado / evidencia |
|---|---|---|
| 1 | Matriz con clásicos, CNN/recurrente/TCN y Transformers | CUMPLIDO · §3 |
| 2 | Principales, opcionales y baseline distinguidos | CUMPLIDO · §3; incluye descartado por ahora |
| 3 | Justificación y referencia por candidato | CUMPLIDO · §3 y §13 |
| 4 | TST e implementación prevista inequívocos | CUMPLIDO · §5.1 |
| 5 | Adaptación de clasificación PatchTST explícita | CUMPLIDO · §5.2 |
| 6 | Entradas compatibles con #92/#94 | CUMPLIDO · §1 y §4; perfil ADC no equiparado |
| 7 | RR automático e ideal separados | CUMPLIDO · §6.4 |
| 8 | Procedimiento para evaluar QRS | CUMPLIDO · §6.2–§6.3; ejecución futura |
| 9 | Referencia publicada y diferencias de adaptación | CUMPLIDO · §7 |
| 10 | Entorno aislado sin alterar dependencias ni artefactos congelados de #85 | CUMPLIDO · `.venv` reproduce las 124 versiones previas, `.venv-ritmos` independiente y funcional, requisitos base idénticos a `develop`; §8 y hashes |
| 11 | Versiones/imports reales registrados | CUMPLIDO · §8.2 y snapshots |
| 12 | GPU visible frente a utilizable | CUMPLIDO · §8.2; tensor y backward en GPU |
| 13 | Primera ejecución y ubicación conocidas | CUMPLIDO · CPU local en `.venv-ritmos`, RF-G2 5/10 s, §11 |
| 14 | Límites de recursos documentados | CUMPLIDO · §8.2, §10 y §12 |
| 15 | Presupuesto experimental finito | CUMPLIDO · 36 ajustes, hasta 11 smoke y dos configuraciones QRS, §9 |
| 16 | Criterios de promoción/parada | CUMPLIDO · §10 |
| 17 | Procedimiento para medir coste | CUMPLIDO · §10; valores futuros no inventados |
| 18 | Organización de notebooks/configs/módulos/artefactos | CUMPLIDO · §11; no directorios vacíos |
| 19 | Arquitecturas completas no implementadas | CUMPLIDO · solo especificación y entorno |
| 20 | Comparativa no entrenada | CUMPLIDO · prueba tensorial sin modelo/datos ECG |
| 21 | Test no usado | CUMPLIDO · §1; ningún acceso de selección/evaluación |
| 22 | #85 permanece intacto | CUMPLIDO · hashes de datos de partición, notebooks, código, modelos e informes sin cambios; entorno previo restaurado exactamente y sin nuevos paquetes de ritmos |

La preparación de #95 permite implementar los experimentos posteriores; no acredita que los smoke de arquitecturas, detección QRS o casos de integración de #94 ya estén superados. No se ha hecho commit, push, PR o merge.
