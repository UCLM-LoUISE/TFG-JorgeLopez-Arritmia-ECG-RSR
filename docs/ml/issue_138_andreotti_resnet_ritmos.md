# Issue #138 · Adaptación ResNet de Andreotti para ritmos N/AFIB

## Lectura de continuidad — 29/10/2026

Se conserva la aceptación de la tarea por la vía original de **fallo documentado (§19)**. El screening continúa **INTERRUPTED / KeyboardInterrupt**, con 14 épocas persistidas y checkpoint parcial 11; su macro-F1 0,8133592107 no acredita finalización normal, recarga final o costes integrales. No existe evidencia para afirmar cómo habría terminado ni para atribuir la interrupción a OOM u otra causa específica. Aceptar la tarea no convierte el intento en COMPLETED.

La comparación de [#139](issue_139_finalistas_estabilidad_freeze.md) mantuvo estas carencias al aplicar elegibilidad. [El estado de IA del 29/10](estado_ia_ritmos_2026-10-29.md) prepara la discusión con Roberto sobre si hace falta resolver esa ejecución incompleta; no concede una continuación, un retry ni un nuevo presupuesto. El cuerpo inferior y sus resultados se preservan; no se entrenan modelos ni se certifica el estado remoto de PR #148.

**Estado vigente — 22/10/2026. DoD original aceptada mediante fallo documentado; véase §19.** La aceptación es expresa del autor, aportada en su instrucción y atribuida a la conversación de PR #148; su presencia remota no se ha verificado independientemente. Ingeniería **PASS**, con 196 pruebas históricas PASS, no repetidas aquí. B1 **COMPLETED** y B2 **INTERRUPTED** por `KeyboardInterrupt`, con métricas parciales verificadas del checkpoint de época 11. Recarga final B2 **NOT_VERIFIED** y costes completos **NOT_MEASURED**; la campaña científica no está completada. Fase C documental realizada. La tarea queda aceptada por la alternativa original, con publicación de esta actualización, revisión, integración y cierre administrativo pendientes. Las secciones 1–18, incluidos sus estados **PARTIAL**, se conservan literalmente como antecedentes anteriores a esta aceptación. No se autorizan nuevos intentos, recuperación o test. Se mantienen el corte de Sprint 10 del 25/10 y C5/C6 paralelos; **7 h planificadas**, horas reales **NO_REPORTADAS**.

## 1. Alcance y base verificadas

Base `develop`: `5cbb5a3152f24f5cabe9d0db6d358048d58069f2`, igual a la referencia local `origin/develop` al iniciar; árbol e índice limpios. Contiene PR #147 de #136 (`2ba25163372f59b2fcf61636bc30d193c2c97adb`) y PR #146 de #135. Rama nueva: `feat/issue-138-andreotti-resnet-ritmos`. No se presupone una consulta autenticada de GitHub.

Se implementa la adaptación congelada en [#105](issue_105_metodos_publicados_comparacion_propia.md), conservando [#92](issue_92_protocolo_ritmos_ecg.md), [#95](issue_95_candidatos_entorno_ritmos.md), [#120](issue_120_preregistro_evaluacion_reproducible.md) y el [checkpoint #135](../sprint/issue_135_alcance_recursos_sprint10.md). La ingeniería no incorpora una nueva familia ni reactiva PatchTST. No selecciona finalistas, no resuelve #122 y no cambia su DoD.

## 2. Referencia primaria, variante y atribución

Andreotti, Carr, Pimentel, Mahdi y De Vos (2017), *Comparing Feature-Based Classifiers and Convolutional Neural Networks to Detect Arrhythmia from Short Segments of ECG*, DOI [10.22489/CinC.2017.360-239](https://doi.org/10.22489/CinC.2017.360-239). [Artículo](https://physionet.org/files/challenge-2017/1.0.0/papers/360-239.pdf) y [repositorio oficial](https://github.com/fernandoandreotti/cinc-challenge2017/tree/db7a0c08a5a7196febf698cd98839768416704fb).

La referencia concreta es `Andreotti_official_release_30s_34lay_16CF`, snapshot `db7a0c08a5a7196febf698cd98839768416704fb`. Se releyeron las fuentes públicas de ese snapshot; no se utilizó `master`. Su script histórico de entrenamiento conserva el SHA-256 registrado en #105: `1ce599ae6a6c16820757e9eb934b472672584629c7c07ea02569287ca328f5d8`. El cambio posterior a 64 filtros/inicialización He no forma parte de esta adaptación.

Identidades de la comprobación documental del 22/10:

| Fuente | SHA-256 de bytes |
|---|---|
| Artículo PDF | `b9da54c5fe68875334bc127641606ce6a332f24d52e0fab03cdfb1fe845e036e` |
| README histórico | `b89561f042a484ef8d96d7909e2d41ce4438d8b35c67a0e68e251f287357c5fc` |
| LICENSE histórica | `589ed823e9a84c56feb95ac58e7cf384626b9cbf4fda2a907bc36e103de1bad2` |
| Converter histórico | `b542889f63f065a4cba3d1f1f221c9fd4acb328ef93e514eb04263289330b036` |
| Inferencia histórica | `f1f29a1259d59a50048c3557148b32225d544bd24bb7ec2511adaf52b2cfeda2` |
| Plan congelado #105 JSON | `a52a838f4b67967fcc4e71da84edd89e4aabd6c0741bc01eaaa5a9a673a3d166` |

La [licencia histórica](https://github.com/fernandoandreotti/cinc-challenge2017/blob/db7a0c08a5a7196febf698cd98839768416704fb/LICENSE) es GPLv3; sus cabeceras permiten GPLv3 o posterior. El repositorio del TFG conserva su [licencia MIT](../../LICENSE). La estrategia es `reimplementation_from_method_description`: código nuevo desde la especificación de operaciones de #105 y fórmulas, con las fuentes originales usadas para comprobar detalles. No se incorpora ni traduce un bloque del código GPL, no se incluyen pesos y no se afirma clean room o equivalencia jurídica garantizada. La arquitectura pertenece a la referencia; la implementación PyTorch, las adaptaciones y la infraestructura experimental son trabajo del TFG. Si una revisión identifica reutilización de expresión protegida, deberá resolverse antes de distribuir, sin atribuir automáticamente licencia MIT al código ajeno.

No se instaló el stack Keras/TensorFlow histórico ni se descargaron pesos o datasets. Tampoco se demuestra que este release corresponda a una fila concreta de resultados del artículo.

## 3. Matriz de adaptación

P = artículo; R = snapshot oficial; D = decisión congelada #105; E = evidencia del TFG. La adaptación no es una reproducción literal ni permite trasladar resultados publicados.

| Característica | Original P/R | Adaptación D/E | Implementación efectiva | Justificación | Evidencia | Límite de comparación |
|---|---|---|---|---|---|---|
| Dataset | CinC 2017, registro corto monocanal | MIT-BIH original | Lector protegido de desarrollo | Problema del TFG | #105 §§1–5; #103 | Otra población y adquisición |
| Clases | A/N/O/ruido | N=0, AFIB=1 | Dos logits, argmax y empate N | Etiquetado RHYTHM congelado | #92; #105 | No reproduce cuatro clases |
| Frecuencia | 300 Hz | 360 Hz nativos | 3.600 muestras/ventana | No remuestreo adicional | #104; #105 | Kernel 16 cambia de duración física |
| Duración | Release 30 s/9.000 muestras | 10 s/3.600 | Topología con ocho reducciones | Receta temporal del TFG | #103; #105 | Menor contexto real |
| Canal/unidades | ECG monocanal original | MLII en mV | Solo amplitudes en X | Contrato de entrada | #92/#104 | No equivalencia de hardware/derivación |
| Normalización | Converter usa registro; predict usa recorte | Z-score por ventana actual | Estadísticas float64, ddof=0, salida float32 | Unificar train/inferencia sin contexto exterior | #105 §5; converter/predict | Diferencia deliberada de dominio estadístico |
| Tronco | Residual 1D, 16 filtros iniciales | Misma topología histórica | 33 Conv principales + 3 proyecciones, 16 bloques | Identidad del método seleccionado | #105 §4 y script anclado | No equivalencia numérica Keras/PyTorch |
| Cabeza | Flatten 2.240→4 | Flatten 896→2 | Orden temporal y después canal | Nueva duración/tarea | #105 §4 | Cambian parámetros de salida |
| Pérdida/balance | Multiclase original | CE ponderada con train efectivo | `n/(2*n_clase)`, reducción mean | Desequilibrio N/AFIB | #105 §5 | No aislar efecto de arquitectura |
| Optimización | Adam histórico | Receta #105/#95 | Adam .001, betas .9/.999, eps 1e-8, decay 0 | Comparación preregistrada | #105 §5 | Sin búsqueda retrospectiva |
| Selección | Script usa val_loss | Primer máximo macro-F1 validation | Patience 8, máximo 60 épocas | Protocolo común | #95/#105 | Validation participa en selección |
| Evaluación | Resultados del problema publicado | Completa, por clase y grupo | Evaluador #120, 2×3 con unavailable | Conservar denominadores | #120 | No evaluación independiente/ clínica |
| Costes | No transferidos al TFG | Frontera #120 | Diez calentamientos y cien IDs prefijados, futuros | Comparar métodos completos | #120 | CPU/GPU y fronteras diferentes no prueban speedup |

## 4. Arquitectura implementada

Entrada `float32 (B,3600,1)`; internamente Conv1d `(B,C,L)`. El stem es Conv16→ReLU→BN. Primer residual: Conv→ReLU→BN→Dropout→Conv, con pooling de ambas ramas. Los restantes son preactivación BN→ReLU→Dropout→Conv→BN→ReLU→Dropout→Conv, suma sin activación añadida. Proyecciones kernel 1 solo en los bloques 6, 10 y 14 (numeración desde 1).

Canales de los 16 bloques: **16×5, 32×4, 48×4, 64×3**. No se sustituye por cuatro bloques de cada anchura. Reducción en bloques 1/3/5/7/9/11/13/15, MaxPool válido kernel/stride 2. Longitudes **1800/900/450/225/112/56/28/14**. Todas las Conv principales usan kernel 16, stride 1, bias y padding SAME asimétrico 7/8. Cierre BN→ReLU→Flatten temporal-canal→Dense2; no promedio global.

Inicialización Glorot uniforme y bias cero; BN gamma 1/beta 0, media móvil 0 y varianza móvil 1. Dropout .5. Hay 33 normalizaciones y 31 dropout. Parámetros verificados por las pruebas: **830.016 convoluciones/proyecciones + 2.400 afines BN + 1.794 cabeza = 834.210**. El campo receptivo máximo convolucional estático es 23.221 muestras, salto 256: incluye padding interno y no datos exteriores.

**Semántica BN preservada.** Keras 2.0.2/TF usa momentos poblacionales para normalización y varianza móvil. PyTorch BatchNorm1d incorpora una corrección en la varianza móvil. Se implementa la fórmula poblacional explícita, epsilon .001 y peso de actualización .01, para conservar el mecanismo histórico. Las estadísticas BN se aprenden durante train; evaluación usa exclusivamente las persistidas. Esto es distinto del z-score independiente por ventana. Fuentes: [BN Keras 2.0.2](https://github.com/keras-team/keras/blob/2.0.2/keras/layers/normalization.py) y [backend TensorFlow histórico](https://github.com/keras-team/keras/blob/2.0.2/keras/backend/tensorflow_backend.py).

## 5. Preparación, disponibilidad y soporte

[Desarrollo #103](issue_103_dataset_desarrollo_ritmos.md) y [perfil #104](issue_104_preparacion_perfiles_ecg.md) permanecen intactos: train 4.165 (3.883 N/282 AFIB), validation 1.154 (1.019 N/135 AFIB), ocho grupos de validation. 201/202 comparten sujeto/partición y conservan señales/relojes separados. Los índices, grupos, etiquetas y anotaciones nunca entran como características.

Sobre cada ventana completa y finita, media y `sqrt(mean((x-mu)^2))` se calculan en float64, ddof=0; `(x-mu)/sigma` se convierte a float32. No se aprenden estadísticas poblacionales de normalización ni se utiliza contexto vecino. Input no finito, longitud errónea, sigma cero/no finita o salida no finita tienen motivos específicos. No se imputa, fuerza N, sustituye una muestra ni modifica RAW.

**Política de train antes de ciencia:** registrar IDs, máscara y motivos originales; excluir solo las ventanas indisponibles para este método y calcular los pesos con el train efectivo. Bloquear antes del ajuste si desaparece una clase o el soporte mínimo #92/#105: tres grupos AFIB de train, dos de validation y al menos dos ventanas AFIB por grupo. No mover sujetos. Validation conserva todos los IDs y denominadores, con unavailable/score nulo/motivo. La pérdida de soporte bloquea el experimento; no se oculta mediante evaluación sobre un subconjunto favorable.

El lector común rechaza corrupción/incompletitud/no finitud de una ventana materializada antes de devolverla; ese fallo de integridad no se disfraza como una exclusión normal. El smoke futuro verifica los primeros 16 IDs de train, sin sustituir inválidos; su balance técnico usa la metadata de train completo y no se reutilizan sus pesos como inicialización del screening.

## 6. Receta propuesta e identidades

[JSON de #138](../../ml/configs/rhythm_v1/andreotti_resnet_v1.json), estado `PROPOSED_PENDING_OPERATOR`: seed 42, batch 16, Adam .001/betas .9/.999/epsilon 1e-8/weight decay 0, weighted CE mean, pesos exclusivos de train efectivo, máximo 60 épocas, patience 8 y primer máximo macro-F1 validation. Argmax con empate N; softmax no calibrado. Sin scheduler, augmentación, tuning de umbral, otra semilla, pretrained ni refinamientos por defecto.

La secuencia histórica 16→8→4 es una posibilidad condicionada de #105, **no implementada como fallback automático**. El runner acepta exclusivamente la candidata batch16. Cualquier reducción requiere decisión, identidad y autorización independientes y disponibilidad legal de retry compatible bajo #120.

IDs futuros únicos: `issue138_andreotti_smoke_01` y `issue138_andreotti_screening_01`. Ninguno reservado. Autoridad externa individual y distinta por intento, con identidad de receta/runtime/ledger, responsable, acceso solo a desarrollo y permiso explícito de costes para screening. No se crea una autorización operativa en Fase A.

- Hash canónico propuesta: `87fe88218a528f694e5d15dbd4bf04bbd08a7132dfa88938c761b6215b394e3c`.
- SHA-256 de bytes del JSON: `7662206c35c3b2e4bb4f997aa58802b316ad4d46a862112938d629f4c53d5a4d`.
- Hash runtime (21 archivos): `129586c39296b8db06824f7ca2fdf7959056fab4e6a1710617c8a1087a6aca6e`.
- Contrato #120: `87f5f14668a167211754f4be03ec0173afcca6598b47de5dc2d59840840e6e4c`.
- Split: `28459b8816b6fd50f7a2c4d0860001f6488f4273b93f7c99b9f814311807af6c`.

La identidad runtime incluye nuevos módulos y dependencias Python locales transitivas, además de configuraciones identificadas. El informe y tests no se incluyen en la identidad productora. `--describe` solo calcula una descripción estática, no afirma contadores de ejecuciones ni concede GO.

## 7. Infraestructura y límites de orquestación

Se reutilizan sin modificar ledger/evaluador/costes #120, lector de desarrollo, pérdida/Adam, early stopping, controles de finitud y supervisor `spawn`. El mutex cooperativo es el común **`ml/reports/rhythm_v1/sprint09/.campaign.lock`**, no uno aislado de #138. Otros runners deben respetarlo; no se afirma exclusión frente a procesos externos no cooperantes.

Autorización, snapshot, identidad y preregistro preceden a amplitudes; los gates se repiten bajo mutex antes de reservar y en el worker. El screening exige smoke COMPLETED de la misma receta, runtime y población, con inventario y vínculo al ledger. Cualquier evento previo del ID y los directorios con artefactos de ejecución bloquean una nueva ejecución. Solo puede continuarse el preflight inequívocamente anterior a reserva descrito en §16, conservando su sello y evidencias; esto no permite repetir un intento. No hay resume de entrenamiento, refit, retry ni recuperación automática de un FAILED.

Se reutiliza el inventario padre NVML. El UUID observado se vincula al sello del intento, se contrasta de nuevo antes de reservar y se exige al worker; un cambio de GPU no se acepta por compartir el mismo nombre de modelo. Límites: RAM disponible ≥4 GiB, VRAM libre ≥4 GiB, cuatro hilos CPU, RSS ≤10 GiB y 7.200 s, sin fallback CPU formal. **Fase A no inicializa CUDA ni verifica disponibilidad o viabilidad futura de batch16.** El sondeo histórico no acredita la memoria de esta ResNet.

El fixture de orquestación usa ledger temporal y worker ficticio; nunca el ledger canónico. Las guardas Python y el mutex son controles operativos, no un sandbox de SO ni una firma contra un operador que reescriba deliberadamente las autoridades.

## 8. Persistencia y costes futuros

El ajuste futuro guarda preparación/IDs/exclusiones, curva, checkpoint y predicciones completas. Al terminar el bucle se escribe `fit_telemetry.json` de forma duradera, con tiempo medido, fases, recursos y hashes **antes de recarga y benchmark**. Un fallo posterior conserva este fichero; no se reconstruye el fit wall a partir del supervisor.

Frontera de fit: bucle de épocas con entrenamiento, validation y selección/persistencia de checkpoint. Carga, preparación inicial, construcción del modelo, recarga y benchmark separados. Antes de medir costes se persisten `reload_predictions.json` y `prebenchmark_summary.json`; no se escribe dentro del predictor cronometrado.

El predictor de coste incluye preparación por ventana, transferencia, red y sincronización; excluye adquisición de 10 s, carga inicial de modelo/datos y plataforma/red/UI. El protocolo conserva diez calentamientos y cien IDs prefijados, batch1. El helper de costes conserva unavailable y fallos; un coste incompleto queda parcial, no se cambia #120 para forzar MEASURED. Los artefactos de resultado se verifican por hashes y reconstrucción aritmética del coste desde observaciones persistidas, sin nuevas predicciones. La aceptación también contrasta las poblaciones y máscaras, pesos derivados de train efectivo, soporte, curva, primer máximo, parada, tiempos e identidad de la telemetría; recalcular un hash no legitima metadatos contradictorios.

Los checkpoints contienen arquitectura, receta, implementación, poblaciones original/efectiva, preparación, pesos train, época y flag de fixture. Recarga `weights_only=True`, estado estricto, dtypes/shapes/finitud y máscaras de unavailable; comparación numérica solo de scores disponibles. No se selecciona un checkpoint por otro criterio ni se inicia desde uno técnico. Las métricas científicas canónicas corresponden a las predicciones del checkpoint seleccionado; los scores obtenidos tras recarga, su deriva tolerada y su evaluación de integridad se conservan separadamente, sin sustituir el informe original.

## 9. Pruebas realmente ejecutadas

Entrega inicial del 22/10/2026, código de salida 0: **188 pruebas únicas PASS**, cero fallos, errores o skips, 12,398 s de pared de la batería (tiempo de ingeniería; no coste científico).

```bash
./.venv-ritmos/bin/python -B ml/tests/run_issue138_safe_tests.py
```

| Suite | Pruebas PASS |
|---|---:|
| Modelo Andreotti: topología, preparación, BN, backward y recarga CPU | 17 |
| Entrenamiento/checkpoints/soporte con fixtures | 22 |
| Configuración, autorización y preregistro | 11 |
| Runner, artefactos, recursos simulados, mutex y spawn | 33 |
| Evaluación operacional histórica, fixtures | 29 |
| Ledger histórico, fixtures temporales | 45 |
| Protocolo de costes histórico, fixtures | 31 |
| **Total único** | **188** |

El arnés registra 16 forwards Andreotti artificiales CPU, dos workers ficticios mediante spawn protegido, **cero** forwards de producción, intentos CUDA, aperturas científicas o violaciones. CUDA permanece sin inicializar. Solo se permiten minibatches de hasta dos ventanas fabricadas; las restricciones de los arneses históricos no se desactivan. Los ledgers y autorizaciones ficticios viven exclusivamente en el temporal del arnés y no consumen cuotas reales.

**Fallos encontrados y corregidos antes de la entrega:**

- Cinco regresiones RED (diez subcasos fallidos) demostraron que faltaba vincular el UUID sellado a las comprobaciones previas a reserva/worker y que metadatos rehashados incoherentes de preparación, pesos, soporte, telemetría y selección podían aceptarse. Las mismas cinco pruebas pasan tras las correcciones locales de #138.
- Una regresión RED adicional demostró que una deriva de scores admitida en recarga podía cambiar el resumen y provocar un fallo tardío. GREEN al conservar las métricas seleccionadas y validar/persistir la recarga por separado; no se relajan tolerancias ni el validador.
- La primera batería (182 casos) tuvo dos errores de fixtures: versión Python ficticia incompatible con el ledger y confusión entre SHA canónico y SHA de bytes de preparación. Una ejecución intermedia de 187 casos señaló un tercer fixture sin UUID. Se corrigieron los fixtures, sin debilitar los contratos; la batería final de aquella entrega es la de 188 PASS indicada arriba. La revisión posterior de §16 conserva esa historia y añade ocho pruebas.
- La revisión estática corrigió el uso del retorno separado de observaciones del helper de costes y la conservación del manifiesto al fallar soporte. Los fixtures verifican el roundtrip de costes y la persistencia previa al fallo; no se afirma que fueran fallos de una campaña real.

Los runs focalizados y repeticiones no aumentan el recuento de pruebas únicas. No se reutilizan las 203 pruebas históricas de #136 como evidencia de ejecución actual. Tampoco se ha ensayado la campaña formal sobre CUDA ni datos MIT-BIH.

## 10. Resultados científicos y comparaciones

Smoke **NOT_PERFORMED**. Screening **NOT_PERFORMED**. Métricas N/AFIB, checkpoint científico, curvas científicas y costes **NOT_MEASURED/NOT_PERFORMED**, según corresponda. Los resultados artificiales de ingeniería no son evidencia de discriminación de ritmos ni de viabilidad CUDA.

La futura comparación leerá resultados históricos persistidos de Dummy, RF-G2, FCN y referencias compatibles, sin repetir sus entrenamientos. Queda pendiente junto con la campaña y la autorización correspondiente; el runner declara `NOT_PERFORMED_BY_RUNNER`. BiLSTM conserva FAILED/costes NOT_MEASURED según [#136](issue_136_bilstm_tcn_ritmos.md), excluida de comparaciones que requieran los costes ausentes. TCN conserva COMPLETED. No se elige ganador aquí.

## 11. Integridad y presupuesto

Ledger canónico comprobado en lectura: **36 eventos**, 12 intentos terminales (11 COMPLETED y screening BiLSTM FAILED), cero activos y ningún intento Andreotti/recovery. SHA-256 `2a2d44ed5a7dd2cc7dae302c173c9760729a497f826dddaaf6c2cda25ccc2c26`.

| Categoría | Antes / después de ingeniería | Hipótesis con pareja Andreotti autorizada |
|---|---:|---:|
| Fits prefreeze | 8/36 | 9/36 |
| Screenings | 6/9 | 7/9 |
| Smokes | 6/11 | 7/11 |
| Retries técnicos | 0/2 | 0/2 |
| QRS | 1/2 | 1/2 |

Son cupos no fungibles. Andreotti ocupa el slot reasignado de PatchTST en #105, no un slot extra. Una reserva consumiría presupuesto aunque fallara. No se modifica el ledger ni se activa recuperación BiLSTM.

Las comprobaciones inicial y final confirman las 21 fuentes congeladas y el runtime BiLSTM/TCN `6018e46e28047485c83d7e77041a484e58fd6c972a5b5f3781aed28c4ad9d577`. Los 266 archivos previamente versionados y el ledger conservan sus hashes respecto al inventario inicial; no hay cambios de productores históricos.

## 12. Gates y criterios de parada

1. Revisión y aprobación de receta/ingeniería e identidad final; versionado posterior con autorización propia.
2. GO individual para el único smoke, enlazado a configuración, runtime y hash vigente del ledger. Verificar población, integridad, cupos, ausencia de activos y destinos nuevos o un preflight previo a reserva reconocido e intacto según §16.
3. Repetir recursos y exclusión antes de reserva. El smoke debe comprobar ambos minibatches, pérdida/gradientes/actualización/finitud/recarga; un fallo conserva evidencia y consumo.
4. Screening requiere ese smoke válido y un segundo GO individual con costes. No se extrapola tiempo/memoria de fixtures al fit completo.
5. STOP ante identidad alterada, autorización ausente/incompatible, soporte insuficiente, ocupación, recursos insuficientes, destino existente o cupo incompatible. Tras reserva, fallos/interrupciones/censuras quedan terminales sin devolución ni retry automático.
6. Cualquier defecto material que exija cambiar arquitectura o receta vuelve a revisión; no se reduce batch ni simplifica red para rescatar una métrica.

## 13. Riesgos y límites científicos

La equivalencia numérica entre Keras y PyTorch no está demostrada. Cambiar 300→360 Hz y 30→10 s modifica la duración de kernels y contexto. El campo receptivo teórico excede la ventana, sin aportar muestras reales exteriores. La normalización por ventana no valida la calidad clínica de una señal.

Validation participa en selección y parada; no constituye test independiente. Solo dos grupos aportan AFIB, 126/135 ventanas de 203; las dos ventanas train de 222 hacen sensible el gate de soporte. No se mueven sujetos, se entrenan alternativas ni se escoge una seed para corregir esos límites. No hay transferencia evaluada a A0/ADC propio ni evidencia clínica.

#122 continúa bloqueada, G1 suspendido y RF-G1G2 NOT_PERFORMED: #138 no sustituye la pregunta sobre el valor incremental de RR ni demuestra superioridad de G2. El test sigue reservado. No se amplía Sprint 10 ni se deriva trabajo a Sprint 11 automáticamente.

## 14. Matriz parcial de DoD

| Requisito #138 | Evidencia prevista / disponible | Estado Fase A | Pendiente |
|---|---|---|---|
| Adaptación trazada a #105/fuente primaria | §§2–4, snapshot y hashes | PASS documental | Revisión del autor |
| Autoría/licencia antes de incorporar código | §2, implementación propia | PASS para candidata local | Revisión antes de distribución |
| Arquitectura/cabeza exactas | Modelo, conteo y 17 pruebas | PASS ingeniería | Operación CUDA formal pendiente |
| Z-score stateless y tratamiento de inválidos | Fixtures de preparación, máscaras y motivos | PASS ingeniería | Preflight científico futuro |
| Balance y soporte solo train efectivo | Trainer, manifiesto y fixtures de gates | PASS ingeniería | Comprobar datos reales bajo GO |
| Receta congelada antes de medir | JSON propuesto y validación exacta | PASS documental | Aprobación individual |
| Checkpoint/finitud/recarga | Trainer, recarga CPU y regresiones | PASS ingeniería | Smoke y screening reales pendientes |
| Reutilización #120 e integridad histórica | 21 fuentes y 266 archivos previos intactos | PASS | Ningún cambio histórico necesario |
| Autorización, mutex, presupuesto y spawn | Runner y regresiones, workers ficticios protegidos | PASS ingeniería | Revisión y GO, futura operación real |
| Fit/costes resistentes a fallo tardío | Persistencia anticipada, fallo simulado y roundtrip de costes | PASS ingeniería | Medición real futura |
| Un smoke formal seed42 | Ningún intento reservado | NOT_PERFORMED | GO específico y ejecución |
| Un screening con métricas completas/grupo | Ningún intento reservado | NOT_PERFORMED | Smoke válido, segundo GO y ejecución |
| Costes integrales #120 | Contrato preparado | NOT_MEASURED | Medición autorizada |
| Comparación con G2/FCN persistidos | Alcance y límites definidos | NOT_PERFORMED | Campaña y contraste posterior |
| Resultados negativos y límites | §13 y conservación de históricos | PASS documental | Informar desenlace real futuro |
| Aceptación de DoD integral | Fases científicas pendientes | PARTIAL | Revisión, ciencia e integración posteriores |

## 15. Entrega local

Fuentes nuevas: `andreotti_model.py`, `andreotti_preregistration.py`, `andreotti_training.py`, `andreotti_experiment.py`; una configuración, cuatro suites y arnés propio. Solo este informe se añade a documentación. Ningún módulo histórico, planificación personal, memoria académica o fuente congelada requiere edición. Sin stage, commit, push, PR, cambios remotos o cierre de issue.


| Archivo nuevo | Finalidad |
|---|---|
| `docs/ml/issue_138_andreotti_resnet_ritmos.md` | Procedencia, adaptación, evidencias y DoD parcial |
| `ml/configs/rhythm_v1/andreotti_resnet_v1.json` | Candidata científica exacta, pendiente de aprobación |
| `ml/src/rhythm/andreotti_model.py` | Topología, BN poblacional y z-score por ventana |
| `ml/src/rhythm/andreotti_preregistration.py` | Identidades, receta y autorización individual |
| `ml/src/rhythm/andreotti_training.py` | Preparación efectiva, entrenamiento futuro, checkpoint y telemetría |
| `ml/src/rhythm/andreotti_experiment.py` | Runner futuro, gates, costes y validación de persistidos |
| `ml/tests/run_issue138_safe_tests.py` | Arnés exclusivo artificial CPU con protecciones heredadas |
| `ml/tests/test_andreotti_model.py` | Pruebas numéricas y de topología |
| `ml/tests/test_andreotti_preregistration.py` | Receta, identidades y presupuesto ficticio |
| `ml/tests/test_andreotti_training.py` | Soporte, checkpoint y telemetría artificial |
| `ml/tests/test_andreotti_experiment.py` | Orquestación, regresiones y fallos simulados |

Verificación editorial final: JSON y AST válidos, UTF-8, enlaces relativos y whitespace comprobados; `git diff --check` correcto. Los archivos nuevos también se comprueban individualmente porque aún no están rastreados. La revisión/aceptación del autor, el versionado y cualquier GO siguen pendientes.


## 16. Revisión focalizada previa al primer smoke — 22/10/2026

**Dictamen: READY_FOR_ENGINEERING_APPROVAL.** La arquitectura de 834.210 parámetros, la matriz de adaptación, el z-score, el batch16, seed42 y toda la receta científica permanecen idénticos. Solo se modifican el runner nuevo, sus pruebas y este informe. No se crea autorización operativa ni se reserva o ejecuta un intento Andreotti.

### 16.1. Riesgo A: preflight persistido antes de la reserva

**Defecto reproducido con fixture (RED):** el primer sondeo pasa; se crean los directorios y `attempt_seal.json`; el UUID cambia en la comprobación bajo mutex y se bloquea antes de reservar. El ledger temporal permanece idéntico. Al restablecer las mismas autoridades, la siguiente llamada era rechazada por la mera existencia de los directorios. No había experimento reservado ni permiso para inventar otro ID.

**Corrección mínima local:** se reconoce únicamente un preflight sin evento alguno de su ID. Deben existir ambos directorios reales, sin alias; `models` debe estar vacío y `reports` solo puede contener el sello y las observaciones `resource_precheck` del supervisor histórico. Cualquier modelo, resultado, archivo ajeno, temporal, subdirectorio, enlace o destino incompleto produce STOP con conservación de los archivos.

Se exige igualdad exacta de schema, familia, kind, ID, configuración, runtime, autorización y SHA de sus bytes, preregistro, entorno estable y UUID. El sello anterior se conserva **byte a byte**. RAM/VRAM y demás observaciones dinámicas del sello se mantienen como historia: no se sustituyen por las del sondeo nuevo ni se exige que sus valores momentáneos sean idénticos. Los gates actuales se repiten y deben pasar. Se fotografía el inventario de nombres/tipos/hashes y se vuelve a comprobar bajo el mismo mutex común antes de reservar.

Las observaciones anteriores se conservan; el supervisor histórico valida su schema, secuencia y cadena SHA antes de añadir una observación y reservar. No se modifica ese mecanismo. Una cadena manipulada bloquea sin sobrescribirla. Un corte que deje una evidencia parcial no reconocida requiere revisión manual, sin limpieza automática.

**Segundo defecto reproducido (RED):** un evento del mismo ID aparecido entre la consulta exterior y la entrada al supervisor podía llevar a `reconcile` antes del callback `prerequisite`. Se añade una guardia local ligada a una sola llamada e ID: antes de su propia reserva satisfactoria, una lectura que observe cualquier evento de ese ID produce STOP. La reserva y las transiciones se delegan íntegramente al ledger histórico; la guardia no incorpora persistencia, cuotas, esquema, mutex ni reconciliación. Tampoco permite una segunda llamada de reserva. Así se evita una recuperación administrativa implícita sin modificar `run_attempt` ni anidar locks no reentrantes.

Los dos escenarios RED pasan tras la corrección. No se reutiliza ningún estado DRAFT/RESERVED/STARTED/FAILED/COMPLETED/CENSORED/INTERRUPTED ni se habilita una reejecución científica.

### 16.2. Riesgo B: soporte efectivo y frontera de consumo

**Riesgo confirmado de consumo; no defecto demostrado del gate de soporte.**

| Frontera | Comprobación disponible | Límite |
|---|---|---|
| Antes de reservar, sin amplitudes | Identidad de índices, IDs y orden, sujetos/particiones, clases, elegibilidad histórica y cobertura basal congelada; los metadatos documentan tres grupos AFIB en train y dos en validation, con al menos dos ventanas por grupo | No certifica sigma, finitud del z-score ni máscara efectiva del método |
| Después de RESERVED/STARTED, en worker | Lectura autorizada y preparación real float64/ddof=0→float32; disponibilidad y soporte efectivo | Puede fallar después de consumir el cupo |
| Antes del primer `optimizer.step` | Ambas clases y soporte mínimo; pesos de train efectivo | Un fallo bloquea el ajuste, conserva evidencia y no devuelve el cupo |

El lector y el contrato validan las autoridades de desarrollo mediante `fcn_data.load_metadata` y `evaluation_guards`; el preregistro comprueba disjunción de IDs/grupos y ambas clases de train. La máscara efectiva requiere necesariamente amplitudes y `prepare_windows`. El worker exige su reserva única STARTED antes de esa lectura; `train_epochs` conserva el manifiesto al fallar el soporte antes del primer paso de optimización. Referencias: #95 §10, #105 §5 y política de ledger/acceso de #120; módulos históricos sin modificaciones.

Si la transformación reduce el soporte, `preparation.json` y `preparation_failure.json` conservan IDs, máscara y motivos y registran **BLOCKED_BEFORE_FIT**. El intento global queda **FAILED**, sin entrenamiento válido ni costes inventados, y mantiene el consumo de la reserva. El smoke solo verifica sus 16 IDs prefijados de train; no acredita el soporte efectivo de todo el desarrollo. Una ventana indisponible del minibatch técnico también puede hacer fallar un smoke ya reservado.

#103 ya descartó constantes exactas, no finitos y longitudes inválidas durante la construcción (informe #103, comprobaciones de elegibilidad); no se identifica una omisión demostrada del constructor. Eso tampoco sustituye la comprobación numérica de la transformación específica de #105 sobre las amplitudes autorizadas. El fixture de sigma cero es una prueba deliberadamente adversa, no un hallazgo sobre MIT-BIH.

No se ha identificado una prohibición universal en #120 de toda comprobación de desarrollo autorizada anterior a reserva. Sin embargo, adelantar esta preparación modificaría la frontera vigente del runner, del permiso de acceso y de consumo: requiere una decisión y autorización específicas. **No se introduce ese preflight científico ni se modifica el flujo por iniciativa propia.** El futuro GO debe reconocer la posibilidad de consumo sin llegar a optimizar; el gate de soporte no se relaja.

### 16.3. Pruebas y contratos conservados

Batería protegida completa del 22/10/2026: **196 pruebas únicas PASS**, cero fallos, errores o skips, 15,064 s. Conserva las 188 existentes y añade ocho regresiones a `test_andreotti_experiment` (41 pruebas en esa suite). Las demás suites conservan sus recuentos de §9. Los runs RED/GREEN focalizados no se suman como pruebas únicas adicionales.

Las regresiones nuevas verifican:

1. Fallo transitorio previo a reserva y continuación sin reescribir el sello; se admiten recursos momentáneos distintos que vuelven a superar los gates.
2. Aparición concurrente del mismo ID: STOP antes de reconciliar.
3. Rechazo de cambios de autoridad estable o bytes del archivo de autorización.
4. Rechazo y conservación de artefactos, archivos ajenos, temporales, alias y directorios incompletos.
5. Revalidación del inventario bajo el mutex.
6. Conservación de observaciones de recursos válidas y rechazo de una cadena manipulada.
7. Rechazo de cualquier estado previo y de una segunda reserva; una reserva fallida no habilita transiciones.
8. Worker ficticio con soporte basal suficiente que pierde un grupo por sigma cero tras RESERVED/STARTED: supervisor FAILED, manifiesto conservado y screening/fit temporal consumidos. No crea modelo ni optimizador; las pruebas previas de entrenamiento ya verifican cero actualizaciones ante este fallo.

Las guardas registran 16 forwards artificiales CPU de las pruebas existentes, tres workers ficticios protegidos, cero forwards de producción, aperturas científicas, intentos CUDA o violaciones. CUDA permanece sin inicializar. Todos los ledgers de estas pruebas están en temporales exclusivos.

Se preservan un único smoke initial y screening Andreotti, receta/runtime coincidentes entre ambos, GO independiente por intento, identidad #105, denominadores completos de validation, train efectivo y balance exclusivo, protocolo #120 y persistencia anticipada de fit. No hay reintento automático, cambio histórico ni consumo canónico.

### 16.4. Identidad y estado de aprobación

- Runtime de la entrega inicial de Fase A: `89a5323da6b0ea4b2bb9ed7f1032203ad33de47894591a8a81f5d181950973b3` (antecedente; no válido para autorizar la fuente corregida).
- Runtime vigente corregido: `129586c39296b8db06824f7ca2fdf7959056fab4e6a1710617c8a1087a6aca6e`.
- Configuración canónica, intacta: `87fe88218a528f694e5d15dbd4bf04bbd08a7132dfa88938c761b6215b394e3c`.
- SHA de bytes del JSON, intacto: `7662206c35c3b2e4bb4f997aa58802b316ad4d46a862112938d629f4c53d5a4d`.

El ledger sigue con 36 eventos, cero activos/Andreotti y SHA `2a2d44ed5a7dd2cc7dae302c173c9760729a497f826dddaaf6c2cda25ccc2c26`; presupuesto 8/36 fits, 6/9 screenings, 6/11 smokes, 0/2 retries y QRS1/2. Las 21 fuentes congeladas y los productores históricos permanecen intactos. Smoke y screening Andreotti siguen NOT_PERFORMED; DoD integral PARTIAL. Quedan revisión/aprobación de ingeniería, versionado autorizado y GO individuales posteriores. No existe un bloqueo material pendiente de ingeniería en estos dos riesgos; la viabilidad CUDA y el soporte real siguen sin verificarse.

## 17. Screening interrumpido y auditoría posterior — 22/10/2026

### 17.1. Autoridades, estados y presupuesto

Auditoría de evidencias ya persistidas, sin entrenamientos, inferencias, benchmarks, CUDA, QRS, lectura de amplitudes o test ni reconciliación administrativa. Fase C modifica exclusivamente este informe; no altera autoridades o resultados. La rama es `feat/issue-138-andreotti-resnet-ritmos`, HEAD `1b22982b21e212a0392b8ba52cf6d092e15d7271`. El árbol estaba limpio antes de esta actualización. PR #148 Draft es el estado comunicado por el autor; no se modifica ni se acredita mediante consulta remota en esta intervención.

| Autoridad | Identidad SHA-256 verificada |
|---|---|
| Configuración canónica | `87fe88218a528f694e5d15dbd4bf04bbd08a7132dfa88938c761b6215b394e3c` |
| Bytes de `andreotti_resnet_v1.json` | `7662206c35c3b2e4bb4f997aa58802b316ad4d46a862112938d629f4c53d5a4d` |
| Runtime, 21 archivos | `129586c39296b8db06824f7ca2fdf7959056fab4e6a1710617c8a1087a6aca6e` |
| Población de desarrollo del preregistro | `a6995d9d938558f3aaea04eb589f42acbcf98a67cd3d946bd51966133d1d2dab` |
| Ledger, 42 eventos | `c7600f312639566030800427150c977e19a32dcebd8718735759e8b06bfa4cfd` |

El ledger es `ml/reports/rhythm_v1/sprint09/attempts.json`. Su cadena es válida: 14 intentos terminales, 12 COMPLETED, uno FAILED y uno INTERRUPTED; cero activos. Sus 39 eventos anteriores conservan el SHA `287b5090a5b24bae74079fabdb78abbcdf09e34ff7d33e4a0e5f4b92a2c2e183`. B1, `issue138_andreotti_smoke_01`, mantiene 37 RESERVED → 38 STARTED → 39 COMPLETED, los dos minibatches técnicos y sus checkpoints intactos. El screening no reutilizó sus pesos.

| Evento B2 | Estado de `issue138_andreotti_screening_01` | Fecha del 22/10/2026, UTC |
|---|---|---|
| 40 | RESERVED | 18:33:49.139718 |
| 41 | STARTED | 18:33:49.150538 |
| 42 | INTERRUPTED | 18:40:34.821153 |

El motivo exacto es `KeyboardInterrupt: ` y el evento terminal conserva `result: null`. El supervisor histórico registra INTERRUPTED cuando captura esa excepción. No hay evidencia suficiente para atribuir una causa más específica: OOM, timeout, falta de soporte o un actor concreto no quedan demostrados. El PID histórico del worker ya no existía durante la auditoría. El intervalo entre eventos no reconstruye la duración del fit según #120.

| Cupo no fungible | Consumo vigente |
|---|---:|
| Fits prefreeze | 9/36 |
| Screenings | 7/9 |
| Smokes | 7/11 |
| Retries técnicos | 0/2 |
| QRS | 1/2 |

La reserva consumió su cupo aunque el intento terminara interrumpido. No se devuelve presupuesto, recicla el ID ni autoriza reanudación o repetición. Los cupos restantes no conceden permisos ni alteran la planificación de #137/#139.

### 17.2. Inventario e integridad de las evidencias

Los nombres de los seis informes B2 siguientes son relativos a `ml/reports/rhythm_v1/issue138_andreotti_v1/issue138_andreotti_screening_01/`. Checkpoint y autorización se identifican con sus rutas completas relativas al repositorio. El informe contiene referencias y hashes, no contenidos privados, predicciones individuales, señales, pesos o autorizaciones.

| Evidencia B2 | SHA-256 de bytes |
|---|---|
| `attempt_seal.json` | `7c1c13fe719752449789bf740b3518c3a10377c36ef7aa6a3ee9e19c42a70319` |
| `resource_precheck.json` | `7c0a536405136f0668ce20199bc3c2f9494dcd7636856c03724f181130e8eb7c` |
| `worker_started.json` | `506cee3d17edaa0f34d67f1e96d5b8c689c951b9e6ba29e2eecb12c921fb0204` |
| `preparation.json` | `80be0d2605e31b51a27d2e8f957fe798c98e23e096a22f2d7bb863026be9b595` |
| `curve.json` | `c69a968f67c810941feae46b60421ed904e4cffcb6ee874d36190710dccc3b9c` |
| `selected_predictions.json` | `01b3109cfe68bad8138f91926b5b06b3d68495ff06349d8c8495b486e31753e0` |
| `ml/models/rhythm_v1/issue138_andreotti_v1/issue138_andreotti_screening_01/checkpoint.pt` | `a46001cc9c645496e630c790c3f676a517228d73a56b95bb199ff8383c50065b` |
| `ml/reports/rhythm_v1/issue138_campaign_v1/authorizations/issue138_andreotti_screening_01.json` | `4a4eae627e695b0123d134e8f534fbdc44b4ba549f64f1a7244a19ad02e777da` |

Sello, autorización y preregistro coinciden con la reserva, configuración, runtime, UUID y población. La autorización B2 referencia el ledger previo de 39 eventos. Los hashes anteriores identifican la fotografía auditada de artefactos parciales; no sustituyen un manifiesto final COMPLETED, que no existe para B2.

B1 conserva la cadena ledger → resultado → worker/supervisor → artefactos. Su `result.json`, en el directorio de informes homólogo `issue138_andreotti_smoke_01/`, mantiene `0e40112b23313402dd950fcafe9516b6fc39f6260c9659b6c17e691c4b47b3d7`; `smoke.json`, `261d325f2c6b69a05b7f50bafc5da466501c78a7164140e887e00a61fe5257e3`. Los checkpoints técnicos `smoke_artificial.pt` y `smoke_train.pt` conservan respectivamente `409be663fded49dbb9fb3eb7e741dc62c633a8f9c7ba41da9ec3e1ef72525943` y `18095ce7198e891d9416317251719ee637cb020462a0ed3b45103fcba6116930`.

### 17.3. Preparación y soporte efectivos

El manifiesto B2 coincide con los índices autorizados en IDs, orden, clases, grupos, máscaras, motivos y hashes; no hay exclusiones ni solapamiento de sujetos entre train y validation.

| Partición | Originales | Efectivas | N | AFIB | Excluidas |
|---|---:|---:|---:|---:|---:|
| Train | 4.165 | 4.165 | 3.883 | 282 | 0 |
| Validation | 1.154 | 1.154 | 1.019 | 135 | 0 |

El soporte AFIB efectivo conserva train `201_202=111`, `210=169`, `222=2`, y validation `203=126`, `217=9`: gate PASS. Los pesos guardados, derivados exclusivamente de train efectivo, son N `0.5363121032714844` y AFIB `7.384751796722412`. Se conserva MLII/mV/360 Hz/3.600 muestras, identidad común y z-score específico por ventana de #105. Los registros 201 y 202 comparten sujeto/partición, con señales y relojes separados.

Esta auditoría comprueba coherencia y trazabilidad de la preparación persistida; no recalcula z-score desde amplitudes. Cero exclusiones no equivale a validación clínica o ausencia de ruido. Las dos ventanas AFIB de 222 siguen siendo un soporte frágil.

### 17.4. Curva persistida y checkpoint

`curve.json` conserva 14 épocas completas, con pérdida de train, matriz de validation, macro-F1, mejora y paciencia coherentes. La siguiente tabla resume la selección sin presentar una curva truncada como ajuste completado.

| Época | Macro-F1 validation | Nuevo máximo estricto | Paciencia |
|---|---:|---|---:|
| 1 | 0.1117620286 | Sí | 0 |
| 2 | 0.4618368413 | Sí | 0 |
| 3 | 0.4689369535 | Sí | 0 |
| 4 | 0.7427057047 | Sí | 0 |
| 5 | 0.5267749827 | No | 1 |
| 6 | 0.5199146258 | No | 2 |
| 7 | 0.6891802814 | No | 3 |
| 8 | 0.4750202097 | No | 4 |
| 9 | 0.8027860660 | Sí | 0 |
| 10 | 0.7353881802 | No | 1 |
| **11** | **0.8133592107** | **Sí** | **0** |
| 12 | 0.6911148457 | No | 1 |
| 13 | 0.7183542620 | No | 2 |
| 14 | 0.4765057957 | No | 3 |

El primer máximo entre las épocas observadas es la **11**, macro-F1 exacto `0.8133592107391234`. La última época persistida tiene paciencia **3/8**: no acredita parada normal por paciencia ni llegada al máximo de 60. Puede haberse iniciado trabajo posterior a la última entrada; no se infiere el minibatch o punto exacto de interrupción.

El checkpoint tiene **3.411.939 bytes**. Se verificaron su hash y metadatos literales del contenedor ZIP mediante análisis estático de opcodes, detenido antes de `state_dict`: época 11, `fixture=false`, arquitectura, receta, runtime, pesos de clase y hashes de train original/efectivo/preparación coincidentes. No se deserializaron pesos, leyeron storages, construyó un modelo o ejecutó inferencia. Esa identificación no acredita recarga funcional, finitud de todos los tensores ni equivalencia de scores tras recarga final B2.

### 17.5. Métricas parciales y errores por grupo

La reconstrucción aritmética desde `selected_predictions.json` y referencias autorizadas coincide exactamente con las métricas persistidas. Incluye los 1.154 IDs, con orden y denominadores completos. Matriz operacional: filas N/AFIB; columnas N/AFIB/unavailable.

```text
[[1001, 18, 0],
 [  59, 76, 0]]
```

| Métrica parcial de validation | Valor |
|---|---:|
| Macro-F1 | 0.8133592107 |
| Balanced accuracy | 0.7726492931 |
| Sensibilidad AFIB | 76/135 = 0.5629629630 |
| Especificidad para AFIB, N correctamente clasificadas | 1001/1019 = 0.9823356232 |
| Precision AFIB | 76/94 = 0.8085106383 |
| Cobertura | 100 % |
| Unavailable | 0 |

| Grupo | N correctas / N reales | AFIB detectadas / AFIB reales | FP | FN |
|---|---:|---:|---:|---:|
| 108 | 179/179 | — | 0 | 0 |
| 116 | 179/179 | — | 0 | 0 |
| 118 | 178/179 | — | 1 | 0 |
| 203 | — | 76/126 | 0 | 50 |
| 209 | 161/161 | — | 0 | 0 |
| 212 | 179/179 | — | 0 | 0 |
| 217 | — | 0/9 | 0 | 9 |
| 233 | 125/142 | — | 17 | 0 |
| Total | 1001/1019 | 76/135 | 18 | 59 |

Cada grupo es monoclase: macro-F1 y balanced accuracy binarios por grupo son **NA**, al igual que recall/F1 de una clase ausente; no se rellenan con ceros. Las 76 detecciones AFIB proceden de 203; no se detecta ninguna de las nueve de 217. El grupo 233 concentra 17/18 FP. Son observaciones, sin una causa clínica, instrumental o de ruido demostrada.

### 17.6. Finalización, recarga y costes ausentes

No existen B2 `fit_telemetry.json`, `reload_predictions.json`, `prebenchmark_summary.json`, `costs.json`, `cost_observations.json`, `summary.json`, `executed_config.json`, `worker_result.json`, `supervisor.json` o `result.json`. El código persiste la telemetría integral al salir normalmente del bucle, antes de recarga y benchmark; las épocas completas intermedias no sustituyen ese cierre.

| Requisito | Evidencia actual |
|---|---|
| Épocas completas y predicciones seleccionadas | 14 entradas y métricas parciales verificadas |
| Finalización según paciencia/máximo de épocas | No acreditada |
| Recarga final y equivalencia de scores | NOT_VERIFIED |
| Tiempo integral de fit y fases | NOT_MEASURED |
| Picos RSS y CUDA de B2 | NOT_MEASURED |
| Diez calentamientos y cien observaciones de costes #120 | Sin evidencia persistida; NOT_MEASURED |
| Resultado final y manifiesto de cierre | Ausentes; ledger INTERRUPTED |

El precheck conserva RAM disponible de 6.615.601.152 bytes y los límites de cuatro hilos, RSS 10 GiB y 7.200 s; no mide picos o tiempos del ajuste. No se reconstruyen desde timestamps, preflight o duración del smoke. No se convierten ausencia de registro, indisponibilidad y NOT_APPLICABLE en ceros medidos.

### 17.7. Alcance científico y límites

Se ejecutó entrenamiento real, pero **no se completó el screening**. Las métricas corresponden al primer máximo observado hasta la interrupción, no al desenlace del procedimiento de parada previsto. Su persistencia y coherencia no equivalen a validación de la recarga o finalización de la campaña.

Validation participó en selección de época y en decisiones históricas de desarrollo. Solo dos sujetos aportan AFIB, con 126/135 ventanas de 203; las ventanas correlacionadas no son sujetos independientes. No se demuestra generalización clínica, transferencia a A0/ADC propio ni superioridad estadística. No se seleccionan ganadores o finalistas ni se utiliza el test. Tampoco se modifican umbrales ni se eligen otras semillas. G1 sigue suspendido y #122 NOT_PERFORMED/BLOCKED; Andreotti no sustituye su pregunta sobre la aportación de RR.

### 17.8. Matriz vigente de Definition of Done

Se contrasta el cuerpo de #138 facilitado por el autor y su ficha S10-04, además de §§1–16 y los protocolos enlazados. La lectura remota de #138 devolvió 404; no se atribuye esa respuesta a inexistencia de la issue ni se certifica su contenido remoto actual. La DoD original admite «una campaña ejecutada o fallo documentado»: conservar el desenlace satisface ese criterio documental, pero no elimina los requisitos separados de costes, recarga y aceptación. No se impone retrospectivamente la obligación de obtener un resultado favorable o dos estados COMPLETED.

| Requisito original | Evidencia real | Estado vigente / límite |
|---|---|---|
| Adaptación trazable y diferencias con #105/fuente primaria | §§2–4, snapshot, configuración y runtime | PASS documental |
| Atribución/licencia antes de incorporar código | §2, implementación desde especificación, sin pesos ajenos | PASS documental; límites de licencia explícitos |
| MLII/mV/360 Hz/3.600, split y 201/202 | #103/#104, contrato y preparación | PASS trazabilidad |
| Z-score stateless float64/ddof0→float32 e inválidos | Ingeniería y manifiesto efectivo | PASS; no recalculado desde amplitudes aquí |
| Balance y parámetros aprendidos solo de train efectivo | 4.165 train, pesos y soporte de §17.3 | PASS |
| Fixtures/checkpoint y reutilización de #120 | 196 pruebas históricas y fuentes intactas | PASS ingeniería; batería no repetida |
| Preregistro, GO propios, mutex, spawn y límites | Autorizaciones/sellos B1/B2, precheck y ledger | PASS trazabilidad; sin telemetría final B2 |
| Un smoke formal seed42 | Eventos 37–39, dos casos técnicos y recarga | COMPLETED |
| Un fit screening base con GO | Eventos 40–42, curva y checkpoint | Ejecutado; INTERRUPTED |
| Seed42/batch16/Adam/60/patience8/primer máximo | Receta intacta, 14 épocas, checkpoint11 | Identidad PASS; parada prevista no completada |
| Evaluación operacional 2×3, clase/grupo, cobertura y NA | §17.5, reconstrucción desde persistidos | Métricas parciales verificadas |
| Modelo/curva/fallos conservados | Inventario, metadatos y ledger | PASS inventario; 14 épocas persistidas |
| Recarga final del screening | Artefactos finales ausentes | NOT_VERIFIED |
| Fit integral y costes #120, 10+100/batch1 | Telemetría y costes ausentes | NOT_MEASURED |
| Comparación con G2/FCN y otras referencias sin nuevos fits | §18, mismas ventanas y fuentes verificadas | PASS documental; comparación parcial, no ranking final |
| Desenlace adverso, resultados negativos y límites | INTERRUPTED/KeyboardInterrupt, ausencias y §§17–18 | PASS documental; sin causa adicional inventada |
| Cupo 1 smoke+1 screening; sin refinamiento/retry/test | Ledger y límites de esta intervención | PASS; consumo conservado |
| Relación con aportación propia sin fingir G1 habilitado | §18; #121/#122 sin cambios | PASS documental; comparación G2/G1+G2 no demostrada |
| Privacidad, evidencias y versiones | Artefactos privados intactos; solo agregados/rutas/hashes | PASS ámbito documental |
| Revisión/aceptación integral antes de Done | Faltan costes y recarga B2; no hay excepción aceptada | **PARTIAL; #138 no cerrada por esta entrega** |

## 18. Comparación con referencias históricas — 22/10/2026

### 18.1. Fuentes, población y criterio de comparabilidad

Se consultaron los informes [#109](issue_109_referencias_iniciales_cierre.md), [#127 §16](issue_127_svm_rbf_lightgbm_g2.md), [#123](issue_123_fcn_inicial_ritmos.md), [#136 §§17–19](issue_136_bilstm_tcn_ritmos.md), [#92](issue_92_protocolo_ritmos_ecg.md), [#95](issue_95_candidatos_entorno_ritmos.md), [#105](issue_105_metodos_publicados_comparacion_propia.md) y [#120](issue_120_preregistro_evaluacion_reproducible.md). Las cifras se contrastaron con los artefactos originales siguientes, no solo con tablas copiadas de informes. Todas las rutas son relativas al repositorio; las fuentes privadas se mantienen ignoradas y no se incorporan a Git.

| Fuente privada consultada | SHA-256 de bytes |
|---|---|
| `ml/reports/rhythm_v1/issue109_initial_baselines_v1/fit_ledger.json` | `97faf44163000f2535ea43ef65328d97cd8f7a851bc22ebbc8bfb869ea7648a5` |
| `ml/reports/rhythm_v1/issue109_initial_baselines_v1/initial_baselines_result.json` | `5d410b7e7438405abef3268d0b560be8f9a92dffa518f2621591b21c27513aeb` |
| `ml/reports/rhythm_v1/issue109_initial_baselines_v1/validation_predictions.csv` | `c9737a12cb33fee8197225a925d3eedaee3b4a92677b40552109784d346f461d` |
| `ml/reports/rhythm_v1/issue109_initial_baselines_v1/full_selected_latencies.csv` | `9358393d3d7cea68426bda1ce5e99fb163af7008db2ea46871f387fd6d8384be` |
| `ml/reports/rhythm_v1/issue103_duration_v1/fit_ledger.json` | `6d9d3f6bdbb68d63980d74663c390a38dbd026e0272da78d93143ee61ce9ba11` |
| `ml/reports/rhythm_v1/issue103_duration_v1/rf_g2_10s_result.json` | `00d62640f90d78d85c624a7daeac19dd1d62b93b884cf47c2de907fee371244a` |
| `ml/reports/rhythm_v1/issue103_duration_v1/common_predictions.csv` | `780f5d3989c266d60a13bc715cf54ee0514e7a539530d963cce991a76c10842b` |
| `ml/reports/rhythm_v1/issue103_duration_v1/full_selected_latencies.csv` | `58d04c5bdd22dc03657292bb753ab90c85cdd454ae8bc41365d2b58efd61b0b4` |
| `ml/reports/rhythm_v1/issue127_classical_v1/issue127_svm_fit_01/result.json` | `f2ea2cbedce285a2fe1326dccdcc527a6369bbe88b23457b09d8193119e1caf8` |
| `ml/reports/rhythm_v1/issue127_classical_v1/issue127_svm_fit_01/metrics.json` | `073b8557561ef4bf75812888325ada2dde1e1522b6692b542a88d97c83fa4c12` |
| `ml/reports/rhythm_v1/issue127_classical_v1/issue127_svm_fit_01/predictions.json` | `2eba0fca57314aa7c379f5e6a06e554c9a51dd880456503ae20fe5739988f2d8` |
| `ml/reports/rhythm_v1/issue127_classical_v1/issue127_svm_fit_01/integral_costs_v1.json` | `8cf3c3d3b429d7c5b4bf007121998379ea218c1cff137575e9da749100201af9` |
| `ml/reports/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/result.json` | `30a7eee8092804243df5b4fab1c67fb4c6facb3d4fef3cd4fb5f0fec32fb3dd2` |
| `ml/models/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/selected_predictions.json` | `2206789907fd0bec78fc653059b1110002503acf2dbb0fa9e50ed75cdc7d5847` |
| `ml/reports/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/costs.json` | `316c9849aad2f0f75d9b8a82197a587374124041e117eb8d8967e65637348240` |
| `ml/reports/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/cost_observations.json` | `2e1ae697dc75fcc2dd9b09dc6398ee3c4cc734abe4a33d7e8b9506f7e5e6846e` |
| `ml/reports/rhythm_v1/issue136_bilstm_v1/issue136_bilstm_screening_01/result.json` | `bac31d3d6280e69001908f5133670f1764e760641492fe221fe8f64d8626e034` |
| `ml/reports/rhythm_v1/issue136_bilstm_v1/issue136_bilstm_screening_01/selected_predictions.json` | `98585c838b5f3a88fd2e2c56ef0eb17cc16a6aa298b106d968f26e6c6aa2501f` |
| `ml/reports/rhythm_v1/issue136_tcn_v1/issue136_tcn_screening_01/result.json` | `a33216f34b841f60ba15230252fb5cf9aa464c909612a1a758f23c05ae4a465a` |
| `ml/reports/rhythm_v1/issue136_tcn_v1/issue136_tcn_screening_01/selected_predictions.json` | `6aace4a026035f228fd3e891f593e6a86281a557b02348837d85c2f9f21cb8b5` |
| `ml/reports/rhythm_v1/issue136_tcn_v1/issue136_tcn_screening_01/costs.json` | `a2d28072d42204fcecef8bd1eaf64efb7d6ff940097cbc5359cbc8beb2fd091a` |
| `ml/reports/rhythm_v1/issue136_tcn_v1/issue136_tcn_screening_01/cost_observations.json` | `0687c1bb43d89fb6063ddfd97ce61acd0f1c468e032290c1cf7149cc332ba17c` |

Se verificaron las conexiones resultado/worker/artefactos cuando existen y los estados del ledger. Dummy figura COMPLETED en el snapshot histórico como `initial_baselines:dummy_most_frequent_10s`. RF-G2 corresponde a `phase_b_duration:rf_g2_10s`, COMPLETED en #103 y reutilizado sin nuevo fit en #109. Los ledgers históricos físicos confirman su finalización. En el ledger canónico, SVM conserva 16/17/18 → COMPLETED, FCN 7/8/9 → COMPLETED, BiLSTM 28/29/30 → FAILED y TCN 34/35/36 → COMPLETED. El fallo BiLSTM fue posterior al entrenamiento y recarga, durante la integración de metadatos de costes; su excepción documental aceptada en #136 no modifica su FAILED ni se extiende a #138.

Las identidades de implementación históricas también se distinguen: FCN `2a79c58d66af0b3f0f8cd1f71b112a24ad7434e67cd4ce57b19ce0d99c69a051`; BiLSTM `8571840f055aa9d894fd2e8731788dcd67f1c81eeef444e8973aff4806012be2`; TCN `6018e46e28047485c83d7e77041a484e58fd6c972a5b5f3781aed28c4ad9d577`. BiLSTM utilizó el runtime anterior al hotfix de costes, no el corregido empleado por TCN. El JSON FCN conserva SHA de bytes `e52b2db1ac22d59203ba50a2ea3da7287870d2f0a80c668a4c2550dc0325d241` y coincide con su diseño preregistrado; no se inventa un campo canónico que su esquema histórico no contiene.

Las siete filas comparten exactamente **los 1.154 IDs de validation, en el mismo orden**, sus referencias N/AFIB y ocho grupos. SHA-256 de la lista ordenada de IDs: `bf110fcc7728f1fd068e60e257415dc73e1c722cb3c00739975de15ba764aa6f`; filas de referencia de evaluación: `ea6f2bf3c45fa108bdd89156aea65580cf20a6b3b6a0ff7cfc61ee3ac4dcbc01`. No se confunden con el hash de la población conjunta de desarrollo del preregistro. Split común: `28459b8816b6fd50f7a2c4d0860001f6488f4273b93f7c99b9f814311807af6c`.

Se reconstruyeron métricas desde predicciones ya guardadas, sin ejecutar ningún modelo. Dummy/RF conservan matrices históricas 2×2; su extensión operacional a 2×3 se sustenta en las 1.154 predicciones disponibles, no en suponer una tercera columna ausente. No tienen scores históricos normalizados: no se inventan probabilidades ni comparaciones de calibración.

La población de entrenamiento de referencia es 4.165 = 3.883 N + 282 AFIB. Dummy/RF/SVM usan las seis G2 congeladas; SVM añade StandardScaler ajustado solo con train y márgenes no calibrados. FCN utiliza normalización global de amplitudes aprendida solo de train; BiLSTM/TCN conservan amplitudes identidad; Andreotti aplica z-score independiente por ventana. Estadísticas BN o balance aprendidos proceden de train. Las representaciones diferentes son parte de cada receta: no permiten atribuir causalmente las diferencias únicamente a la arquitectura.

### 18.2. Comparación de métricas de desarrollo

Todos los resultados siguientes son sobre validation, no test. Las filas FAILED/INTERRUPTED conservan explícitamente su alcance parcial. Los estados de costes describen el contrato de cada evidencia, sin equiparar registros históricos con #120 completo.

| Método | Estado científico | Macro-F1 | Balanced accuracy | Recall AFIB | Cobertura | Costes | Limitaciones principales |
|---|---|---:|---:|---:|---:|---|---|
| Dummy/G2 | COMPLETED histórico | 0.4689369535 | 0.5000000000 | 0.0000000000 | 100 % | Medidas históricas; sin registro completo #120 | No predice AFIB; referencia mayoritaria |
| RF-G2 | COMPLETED histórico | 0.4634468177 | 0.4816232327 | 0.0074074074 | 100 % | Medidas históricas; sin registro completo #120 | Solo 1/135 AFIB; duración seleccionada en desarrollo |
| SVM-G2 | COMPLETED | 0.4434343185 | 0.4385381456 | 0.0370370370 | 100 % | MEASURED, integral #120 | Solo 5/135 AFIB; 163 FP |
| FCN | COMPLETED | 0.6959315971 | 0.7042089194 | 0.4888888889 | 100 % | MEASURED #120 | 22 épocas, checkpoint14; 0/9 en 217 |
| BiLSTM | FAILED; métricas conservadas | 0.6212495755 | 0.6163013848 | 0.3111111111 | 100 % | NOT_MEASURED, integrales | 9 épocas, checkpoint1; fallo posterior de costes |
| TCN | COMPLETED | 0.6124952534 | 0.7621669756 | 0.8148148148 | 100 % | MEASURED #120 | 22 épocas, checkpoint14; 296 FP y 0/9 en 217 |
| Andreotti | **INTERRUPTED; métricas parciales** | **0.8133592107** | **0.7726492931** | **0.5629629630** | **100 %** | **NOT_MEASURED, completos** | 14 épocas persistidas, checkpoint11; parada/recarga no verificadas |

Matrices operacionales comprobadas, filas N/AFIB y columnas N/AFIB/unavailable:

| Método | Matriz 2×3 |
|---|---|
| Dummy/G2 | `[[1019,0,0],[135,0,0]]` |
| RF-G2 | `[[974,45,0],[134,1,0]]` |
| SVM-G2 | `[[856,163,0],[130,5,0]]` |
| FCN | `[[937,82,0],[69,66,0]]` |
| BiLSTM | `[[939,80,0],[93,42,0]]` |
| TCN | `[[723,296,0],[25,110,0]]` |
| Andreotti, parcial | `[[1001,18,0],[59,76,0]]` |

El macro-F1 parcial observado de Andreotti supera numéricamente las referencias de esta tabla; eso no demuestra superioridad del procedimiento completo o generalización. Frente a TCN conserva menos FP (18 frente a 296), pero también menos AFIB detectadas (76 frente a 110). La diferencia de balanced accuracy es menor que la de macro-F1: las métricas reflejan intercambios distintos, no una victoria universal. La interrupción impide conocer el desenlace de su parada prevista. No se completa retrospectivamente la campaña eligiendo su mejor punto disponible.

### 18.3. Comparación por grupo y concentración de errores

| Método | AFIB detectadas en 203, de 126 | AFIB detectadas en 217, de 9 | FP totales | Distribución de FP entre grupos N |
|---|---:|---:|---:|---|
| Dummy/G2 | 0 | 0 | 0 | Ninguno |
| RF-G2 | 1 | 0 | 45 | 108:38; 209:1; 212:6 |
| SVM-G2 | 5 | 0 | 163 | 108:117; 209:9; 212:37 |
| FCN | 66 | 0 | 82 | 108:81; 233:1 |
| BiLSTM | 39 | 3 | 80 | 108:4; 116:2; 209:17; 212:5; 233:52 |
| TCN | 110 | 0 | 296 | 108:155; 233:141 |
| Andreotti, parcial | 76 | 0 | 18 | 118:1; 233:17 |

Los restantes grupos N tienen cero FP en cada fila. El soporte AFIB está concentrado en 203 (126/135 = 93,33 %); sus detecciones dominan el recall agregado. BiLSTM es la única fila con detecciones en 217 (3/9), pero su soporte es pequeño, su recall global menor y la campaña sigue FAILED. Ese dato no acredita generalización clínica o selecciona un finalista. La heterogeneidad de errores N entre 108, 233 y otros grupos tampoco demuestra por sí misma una causa de ruido, anatomía o adquisición.

No se calculan macro-F1 o balanced accuracy binarios por grupo monoclase como si ambas clases estuvieran presentes. No se añaden intervalos que traten las ventanas correlacionadas como pacientes independientes.

### 18.4. Costes medidos, fronteras y ausencias

Las siguientes cifras se verificaron desde registros y observaciones ya persistidos, incluidos los cuantiles lineales; son descripción de sus propias campañas. La latencia es residente por ventana, batch1, sin adquisición, carga inicial del modelo o E/S, y no latencia E2E de la aplicación.

| Método | Dispositivo | Pared fit registrada (s) | Latencia residente integral, mediana (ms) | p95 (ms) | Estado de evidencia |
|---|---|---:|---:|---:|---|
| Dummy/G2 | CPU, 4 hilos | 0.001536 | 0.849943 | 0.923551 | Medidas históricas, no registro íntegro #120 |
| RF-G2 | CPU, 4 hilos | 0.261509 | 23.756488 | 24.264494 | Medidas históricas #103; ningún nuevo fit #109 |
| SVM-G2 | CPU, 4 hilos | 0.934382 | 1.886637 | 2.024134 | `integral_costs_v1.json`: MEASURED |
| FCN | CUDA RTX 3060 Laptop | 235.036626 | 1.066891 | 1.125165 | MEASURED #120 |
| BiLSTM | CUDA RTX 3060 Laptop | NOT_MEASURED | NOT_MEASURED | NOT_MEASURED | Costes integrales ausentes; FAILED |
| TCN | CUDA RTX 3060 Laptop | 349.690333 | 2.503867 | 2.725448 | MEASURED #120 |
| Andreotti | CUDA declarada en preregistro | NOT_MEASURED | NOT_MEASURED | NOT_MEASURED | Telemetría y costes ausentes; INTERRUPTED |

Los cien IDs prefijados de costes coinciden en orden en las referencias con mediciones. Su hash histórico común es `d74e71e847a920c00fda7e9d1b6985829d465414474dcf871721865aa422da3a`; SVM/FCN/TCN conservan la política #120, diez calentamientos y cien observaciones batch1. Andreotti no tiene observaciones con las que acreditar ese estudio.

Dummy/RF conservan preparación→G2→predictor, 10+100 y sus latencias originales, pero no todos los campos exigidos posteriormente para un registro MEASURED de #120; el RSS RF no está registrado. SVM integral incluye identidad→G2→scaler/predictor, con acceso/decodificación por separado. Su `costs.json` secundario model-only es PARTIALLY_MEASURED y no sustituye al `integral_costs_v1.json` MEASURED utilizado aquí. CUDA en CPU es NOT_APPLICABLE, no cero observado.

FCN/TCN incluyen preparación específica, transferencia y predictor con sincronización CUDA; las subfases no se suman para inventar otra latencia integral. Usaron PyTorch 2.10.0+cu128/CUDA12.8 y RTX 3060 Laptop, pero FCN registra driver 595.91.07 y TCN 595.99.02, en campañas distintas. Compartir IDs y frontera funcional nominal permite contraste descriptivo, no un speedup controlado ni inferir rendimiento E2E web.

Las fronteras de fit **no son iguales**: FCN incluye carga/hash de desarrollo, estimación del normalizador y ajuste/validation/selección; TCN registra el bucle de épocas después de cargar los datos y construir el modelo. Los tiempos CPU históricos y SVM tienen sus propias fases. Tampoco coinciden las fronteras de máximos de memoria: FCN toma el máximo entre fit y finalización; TCN captura desde el reset previo al fit hasta antes del benchmark. No se calculan ratios causales de entrenamiento o memoria entre esas medidas.

Ni la pared supervisada BiLSTM ni los timestamps del ledger Andreotti reconstruyen los costes faltantes. Ambas filas quedan excluidas de comparaciones que necesiten esos costes. No se rellenan valores por extrapolación, no se ejecutan benchmarks complementarios y no se traslada la excepción de #136 a #138.

### 18.5. Interpretación, verificación y continuidad

La comparación documental está realizada sobre población idéntica y evidencias conservadas, con sus estados originales visibles. Los resultados de los baselines clásicos no demuestran detección generalizable de AFIB; los neuronales muestran intercambios entre sensibilidad y FP, con errores muy dependientes de los sujetos. La observación parcial de Andreotti merece conservarse, sin ocultar su interrupción, la recarga no verificada o los costes no medidos. No hay prueba estadística de superioridad ni un ganador seleccionado.

Validation se reutilizó en decisiones históricas, incluida duración y selección de épocas, y no es un test independiente. No se ejecutan controles nuevos ni se accede al test; tampoco se modifica la configuración ni se elige otra semilla. G1 permanece suspendido y #122 NOT_PERFORMED/BLOCKED: comparar G2 con estas redes no resuelve la pregunta G2 frente a G1+G2. No se atribuye rendimiento a capturas propias A0/ADC, integración de inferencia web o validez clínica.

La verificación documental conserva las secciones 1–16 byte a byte respecto a HEAD; solo cambia la cabecera y se añaden §§17–18. Se comprueban Markdown, enlaces locales, tablas, cifras, hashes de las fuentes citadas y `git diff --check`. Las 196 pruebas de ingeniería son evidencia histórica, no una batería nueva de Fase C. Configuración, runtime, fuentes congeladas, ledger y artefactos privados permanecen intactos. No se publican esos artefactos ni se hace stage, commit, push, merge o cambio remoto.

**Dictamen: PHASE_C_DOCUMENTED_DOD_PARTIAL.** Registrar #138 en la continuidad de Sprint 10 como B1 COMPLETED/B2 INTERRUPTED, métricas parciales verificadas, recarga NOT_VERIFIED y costes completos NOT_MEASURED. La comparación documental no convierte el screening en COMPLETED ni satisface la DoD integral. No se cierra #138 o Sprint 10 ni se declaran celebrados nuevos checkpoints de #135/#145. No se activa otra ejecución, sustituye el ID o traslada trabajo automáticamente a Sprint 11. Cualquier revisión posterior de alcance exige una decisión explícita independiente; aquí no se concede una excepción.

## 19. Aceptación formal de la Definition of Done mediante fallo documentado — 22/10/2026

### 19.1. Decisión expresa, procedencia y alcance

El responsable del TFG acepta expresamente la DoD original de #138 por la alternativa de fallo documentado. La fuente de esta decisión es su instrucción del 22/10/2026, que reproduce el comentario «Aceptación de la Definition of Done — #138» y declara haberlo publicado en la **conversación de [PR #148](https://github.com/UCLM-LoUISE/TFG-JorgeLopez-Arritmia-ECG-RSR/pull/148)**, no en los comentarios de la issue. No es una inferencia del asistente ni exige duplicar la aceptación en la issue.

El texto aportado por el autor establece:

> Tras revisar las evidencias científicas y de ingeniería, acepto la DoD original de #138 mediante su alternativa de fallo documentado.
>
> Se acepta la finalización de la tarea por la vía de fallo documentado prevista originalmente, sin declarar completada la campaña científica ni autorizar nuevos experimentos.
>
> Se autoriza preparar la actualización documental y la PR #148 para su integración. El merge y el cierre administrativo de #138 se realizarán posteriormente y por separado.

La consulta autenticada disponible de PR #148 y de su conversación devolvió 404. Se registra por tanto una **decisión expresa aportada por el autor**, sin afirmar que se haya comprobado independientemente su presencia, autoría o contenido remotos. La fecha registrada corresponde a la aceptación comunicada en esta instrucción; no se inventa una hora o identificador de comentario.

### 19.2. Fundamentación en la DoD original y conservación de la historia

La DoD original contempla «una campaña ejecutada o fallo documentado, resultados negativos conservados y limitaciones precisas». Se implementó la adaptación trazada a #105, se completó B1 y se inició B2 con autorización propia. Su interrupción terminal quedó conservada con motivo, consumo, checkpoint, curva, predicciones y límites; §18 contrasta las referencias históricas sin nuevos entrenamientos. El autor ha revisado y aceptado ese desenlace conforme a la alternativa ya prevista.

Esta aceptación **no modifica la DoD ni constituye una excepción nueva de alcance**. Cambia la valoración de aceptación de la tarea, no las evidencias o el estado del experimento. En particular, los costes estaban autorizados, pero no llegaron a medirse: siguen NOT_MEASURED, no NOT_APPLICABLE. El validador de una campaña COMPLETED no puede aceptar B2 sin su finalización, recarga y costes; esta decisión no lo elude ni reescribe el ledger.

Los estados PARTIAL y las conclusiones de §§1–18 describen los momentos anteriores a esta decisión y permanecen intactos. La matriz de §17.8 no se reescribe retrospectivamente: su pendiente de aceptación se resuelve mediante la decisión posterior de §19, mientras las ausencias científicas continúan visibles. Aceptar la tarea por fallo documentado no acredita una evaluación integral satisfactoria de la red.

### 19.3. Evidencia aceptada y resultados que siguen sin acreditarse

| Dimensión | Evidencia y estado conservados | Alcance de la aceptación |
|---|---|---|
| Adaptación e ingeniería | §§2–9 y §16; 196 pruebas PASS históricas | Ingeniería aceptada; no se ejecutó otra batería |
| Preparación y soporte | §17.3: 4.165 train y 1.154 validation, cero exclusiones, soporte PASS | Trazabilidad aceptada; sin nueva lectura de amplitudes |
| Smoke B1 | Eventos 37–39, dos minibatches y recarga técnica; COMPLETED | Requisito de smoke satisfecho |
| Screening B2 | Eventos 40–42; INTERRUPTED, razón `KeyboardInterrupt: ` | Desenlace interrumpido aceptado como fallo documentado, sin causa más específica demostrada |
| Curva y checkpoint | 14 épocas persistidas; primer máximo observado y checkpoint de época 11; paciencia final 3/8 | Conservación aceptada; no acredita parada normal |
| Métricas de validation | §17.5, matriz 2×3, cobertura 100 %, métricas parciales y resultados por grupo | Observaciones parciales verificadas, no resultados finales o de test |
| Comparación Fase C | §18, Dummy/G2, RF-G2, SVM-G2, FCN, BiLSTM y TCN | Comparación documental realizada, sin ganador seleccionado |
| Finalización científica de B2 | No acreditada según el protocolo de parada | No se declara campaña COMPLETED |
| Recarga final B2 | NOT_VERIFIED | Ausencia reconocida; no se certifica equivalencia de scores tras recarga |
| Telemetría integral y costes B2 | NOT_MEASURED | Ausencias reconocidas; sin reconstrucción retrospectiva ni comparación basada en esos costes |
| DoD original de la tarea | Aceptación expresa del autor por fallo documentado | **ACEPTADA**, sin alterar los estados científicos anteriores |
| Integración y cierre administrativo | Pendientes; PR Draft e issue abierta según la última información del autor | No ejecutados ni certificados remotamente en esta intervención |

Permanecen las métricas parciales: macro-F1 `0.8133592107`, balanced accuracy `0.7726492931`, recall AFIB `76/135 = 0.5629629630` y cobertura 100 %. Las detecciones AFIB siguen siendo `76/126` en 203 y `0/9` en 217; los FP son uno en 118 y 17 en 233. No se recalculan mediante inferencia ni se alteran sus artefactos. Validation participó en selección y no es test independiente; no se acredita generalización clínica o transferencia a A0/ADC propio. #122 sigue NOT_PERFORMED/BLOCKED y G1 suspendido.

### 19.4. Identidades y presupuesto preservados

La base documental de esta intervención es HEAD `575185599f129a0750d22c14b883a86ca3f612f4`; esta actualización todavía requiere versionado y publicación autorizados por separado. El informe anterior conserva SHA `e96e88e789e76faf7831049efc326bad152d036dc03ee38e5194e21db4da8520` como antecedente.

| Autoridad inalterada | SHA-256 |
|---|---|
| Configuración canónica | `87fe88218a528f694e5d15dbd4bf04bbd08a7132dfa88938c761b6215b394e3c` |
| Bytes del JSON de configuración | `7662206c35c3b2e4bb4f997aa58802b316ad4d46a862112938d629f4c53d5a4d` |
| Runtime, 21 archivos | `129586c39296b8db06824f7ca2fdf7959056fab4e6a1710617c8a1087a6aca6e` |
| Ledger, 42 eventos y cero activos | `c7600f312639566030800427150c977e19a32dcebd8718735759e8b06bfa4cfd` |

El presupuesto permanece **9/36 fits, 7/9 screenings, 7/11 smokes, 0/2 retries y QRS 1/2**. La aceptación no devuelve cupos ni crea reservas, autorizaciones, categorías o intentos. Se conservan las fuentes congeladas y los artefactos privados. Las **7 horas de S10-04** siguen siendo esfuerzo planificado; no se inventan horas reales, tiempos de entrenamiento o ahorro atribuible a la asistencia.

### 19.5. Integración y cierre pendientes

La tarea está aceptada por su alternativa original de fallo documentado. La última información facilitada por el autor sitúa PR #148 abierta y Draft, con base develop y sin conflictos; esa situación remota no se ha confirmado independientemente. Cero checks mostrados según el autor no acredita CI satisfactoria. Las comprobaciones remotas de ramas, revisiones, conflictos y protecciones deberán resolverse antes de integrar; no se afirma que hayan pasado.

Quedan la revisión de este diff, el versionado y push de la actualización documental que requieren autorización posterior, la incorporación del título y descripción preparados, la revisión de PR #148 y, posteriormente, la decisión de merge. El cierre administrativo de #138 se realizará después y por separado; no se incluye una cláusula de cierre automático en los textos preparados. Esta intervención no hace stage, commit, push, merge, cambios de Draft, edición remota o cierre.

No se autorizan entrenamientos, smokes, inferencias, benchmarks, mediciones complementarias, reanudación, sustitución de IDs, reintentos, cambios de receta o acceso a test. Tampoco se eligen finalistas ni se resuelve #122; no se cierra Sprint 10 ni se traslada trabajo automáticamente a Sprint 11. No se declaran realizados nuevos checkpoints de #135/#145. La aceptación se limita al desenlace documentado de #138 y deja intacta la incompletitud científica de B2.
