# Issue #138 · Adaptación ResNet de Andreotti para ritmos N/AFIB

**Fecha: 22/10/2026. Fase A de ingeniería.** Dictamen vigente: **READY_FOR_ENGINEERING_APPROVAL** tras la revisión focalizada de §16; **196 pruebas únicas PASS** con fixtures artificiales en CPU. La entrega inicial de ingeniería se conserva como antecedente. Smoke y screening **NOT_PERFORMED**; no existe GO científico concedido por este documento. DoD integral **PARTIAL**. Se conserva el corte de Sprint 10 del 25/10 y la reserva de C5/C6 paralela; 7 h de #138 son planificación, no horas reales registradas.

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
