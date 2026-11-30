# E5-A · Inventario acreditado de modelos de ritmo

Fecha: 09/11/2026. Estado: auditoría de artefactos y documentación de desarrollo; **cero cargas de checkpoints y cero inferencias nuevas**. Este inventario prepara E5-B, no lo ejecuta. Las referencias a permisos y recargas son históricas: no autorizan ejecuciones en E5-A.

Se han identificado **30 entradas de inventario y 27 identidades SHA-256 distintas de artefactos entrenados**, incluyendo variantes de duración, semillas, diez controles por sujeto y tres nombres de exportación. No son 30 expertos independientes. V1 y V2 apuntan al mismo checkpoint C1/42; V3 contiene ese checkpoint y C1/43 y C1/44. Las entradas de 5, 7 y 10 segundos de E4 conservan los mismos pesos de V3.

El inventario verificable con los 18 campos por entrada y los SHA completos está en `private/e5a-auditoria-ensemble/revision-20261109-01/inventory.json`. Se obtuvieron hashes leyendo bytes, sin `torch.load`, pickle, joblib, runners ni señales. La comparación exacta de predicciones y sus denominadores pertenece a [compatibilidad y complementariedad](e5a_compatibilidad_y_complementariedad.md).

## 1. Contrato compartido y procedencia

Salvo las diferencias indicadas en cada ficha, las familias de ritmo comparten:

| Campos del inventario | Evidencia y significado |
|---|---|
| 1–2. Tarea, clases y orden | Ritmo de ventana **N/AFIB**, `N=0`, `AFIB=1`. N significa ritmo normal anotado en ese soporte. No significa persona sana, cualquier ritmo no AFIB ni clase supraventricular de latido. |
| 3. Datos, versión, canal, unidades, frecuencia | MIT-BIH Arrhythmia Database original `1.0.0`, MLII por nombre, mV físicos y 360 Hz. |
| 4. Duración, alineación y contexto | Comparadores principales históricos: 10 s, 3.600 muestras, intervalos semiabiertos, origen 0 y salto de 10 s sobre el reloj original de cada registro. RF-G2 5 s es una variante diferente y queda fuera de la primera propuesta de 10 s. V3 dispone además del archivo E4-C3 con salto 5 s. |
| 5–6. Preparación y contexto adicional | La preparación es específica por familia; se detalla abajo. Los modelos necesitan el segmento completo. No se les concede señal posterior a su extremo final. La bidireccionalidad, el padding interno o la atención dentro del segmento no autorizan utilizar muestras de fuera. |
| 7. Participantes de ajuste | Familias principales entrenadas con 4.165 ventanas: 3.883 N y 282 AFIB, 28 registros y 27 sujetos. La validación histórica contiene 1.154 ventanas: 1.019 N y 135 AFIB, ocho sujetos. Los controles por sujeto tienen otros conjuntos de ajuste y se identifican por separado. |
| 8. Uso de validación | Se usó para duración histórica, checkpoints y selección posterior según familia. Su reutilización no desaparece al cambiar de ensemble. No es test final independiente. |
| 9–10. Ejecución y artefactos | Estado científico, semilla, checkpoint, existencia y SHA registrados individualmente. Un archivo presente no convierte un intento FAILED en COMPLETED. |
| 11. Predicciones | Se conservan identificadores de ventanas o metadatos de soporte físico, etiquetas y, cuando existe, score. La alineación entre archivos requiere identidad física exacta; no posición de fila. |
| 12–13. Salida y decisión | Se distingue etiqueta, margen SVM, logits y softmax sin calibrar. La regla histórica de cada familia se conserva. No se calcula ni ajusta ninguna calibración nueva. |
| 14. Dependencias, permiso y recarga | Las recargas acreditadas son las de los recibos históricos. No se han repetido. Toda nueva ejecución con pesos entrenados está fuera del presupuesto de esta entrega. |
| 15. Coste | Solo se citan mediciones históricas con su frontera y entorno. La ejecución conjunta de expertos y su paralelismo siguen NO MEDIDOS. |
| 16. MIT-BIH / ADC | Una evaluación MLII/mV/360 Hz no acredita compatibilidad o eficacia en ADC. La familia propia dispone de integración técnica ADC; carece de etiquetas independientes de eficacia. |
| 17. Explicabilidad | La arquitectura, variables y scores permiten preparar métodos; no hay atribuciones ECG nuevas ni revisión sanitaria realizada. |
| 18. Riesgos y elegibilidad | Se separan candidatura técnica, diagnóstico archivado, aprobación de ejecución y utilidad predictiva. Una candidatura no es una selección definitiva. |

Sujetos principales de entrenamiento: 100, 103, 106, 109, 112, 113, 115, 117, 119, 121, 122, 123, 124, 200, **201/202 juntos**, 205, 207, 208, 210, 214, 215, 220, 222, 223, 228, 230 y 234. Los registros 201 y 202 mantienen relojes separados. Validación: **108, 116, 118, 203, 209, 212, 217 y 233**. Solo 203 y 217 aportan AFIB en esa validación.

Fuentes de contrato: [construcción del desarrollo](issue_103_dataset_desarrollo_ritmos.md), [preparaciones](issue_104_preparacion_perfiles_ecg.md), [evaluación preregistrada](issue_120_preregistro_evaluacion_reproducible.md), configuraciones ejecutadas y metadatos archivados de E4-C3. No se han abierto señales, anotaciones detalladas ni resultados del test reservado.

## 2. Familias clásicas

Las seis variables G2 reales, en este orden, son `std`, `median`, `iqr`, `rms`, `robust_range` y `mean_abs_diff`. Se calculan en float64 y mV sobre la ventana completa; no contienen RR, QRS, etiquetas ni muestras exteriores. La definición congelada está en [g2_features_v1.json](../../ml/configs/rhythm_v1/g2_features_v1.json). La importancia global de una variable no es su contribución local a una decisión.

| Entrada / estado | Preparación y ajuste | Salida y regla documentadas | Recarga, cobertura y candidatura |
|---|---|---|---|
| RF-G2 10 s, seed 42, histórico completado | Seis G2 sin scaler; RandomForest 200 árboles, `max_features=sqrt`, `min_samples_leaf=5`, balance aprendido solo con train. Duración comparada previamente en validación. | Etiquetas archivadas y `predict`; el informe normalizado no contiene probabilidades. No se inventa un corte de scores. | Igualdad de predicciones al recargar en recibo original. 1.154 ventanas comunes. Diagnóstico posible; para fusión de scores faltan scores acreditados/calibración y autorización posterior. |
| RF-G2 5 s, seed 42, histórico completado | Misma familia y G2; entrenamiento específico con 8.626 ventanas nativas de 5 s (8.042 N y 584 AFIB), documentado en #103. | Etiquetas y regla RF histórica. | Artefacto distinto presente; evaluación histórica en 1.154 pares comunes 5/10 s. Se excluye de la propuesta inicial de 10 s por soporte diferente; no se repiten sus resultados para cubrir ventanas mayores. |
| SVM-RBF G2, `issue127_svm_fit_01`, COMPLETED | StandardScaler aprendido con las 4.165 filas train; SVC `C=1`, `gamma=scale`, `class_weight=balanced`, `probability=False`; 1.066 iteraciones, convergencia acreditada. | Etiqueta `predict` y **margen** `decision_function`. No es probabilidad calibrada. No hubo ajuste de umbral con validation. | Recarga con clases idénticas y diferencia máxima de score 0. 1.154 ventanas. Candidato técnico condicionado a un plan explícito de calibración/fusión; resultados adversos conservados. |
| LightGBM G2, `issue127_lightgbm_fit_01`, COMPLETED | Sin scaler, ratio train `3883/282`, 15 hojas, máximo 500 rondas; 31 observadas, checkpoint de primera ronda elegido por macro-F1 validation. | Score `predict_proba` sin calibrar; AFIB si `p>0,5`, empate N. | Recarga exacta y 1.154 ventanas. Predice todo N históricamente. Es diagnóstico disponible, sin evidencia actual para priorizar su incorporación. |
| Dummy mayoría, histórico completado | Aprende la clase mayoritaria solo con train. | Siempre N. | Artefacto presente y comparación histórica disponible. Control trivial; no se propone como experto clínico ni como miembro útil por tener un número positivo de macro-F1. |

Los modelos RF están en `ml/models/rhythm_v1/issue103_duration_v1/rf_g2_{10,5}s.joblib`; el Dummy en `ml/models/rhythm_v1/issue109_initial_baselines_v1/dummy_most_frequent_10s.joblib`. SVM y LightGBM están en `ml/reports/rhythm_v1/issue127_classical_v1/issue127_{svm,lightgbm}_fit_01/model.joblib`, con sus `predictions.json`, `reload.json` e `integral_costs_v1.json` contiguos. Se ha verificado existencia y hash, no carga.

Dependencias históricas acreditadas de #127: Python 3.12.3, NumPy 2.4.4, scikit-learn 1.8.0, LightGBM 4.6.0 y joblib 1.5.3. Para RF/Dummy no se da por acreditada una recarga actual con ese mismo entorno por el mero hecho de disponer de `.joblib`. Las familias G2 no tienen equivalencia ADC acreditada: sustituir mV por cuentas ADC cambiaría sus variables.

Fuentes: [RF y duración](issue_103_dataset_desarrollo_ritmos.md), [referencias iniciales](issue_109_referencias_iniciales_cierre.md), [SVM/LightGBM, §16](issue_127_svm_rbf_lightgbm_g2.md).

## 3. Redes históricas sobre señal

Estas redes producen dos logits en orden N/AFIB; la decisión histórica es `argmax`, empate N. Sus scores softmax AFIB archivados no están calibrados. No reciben etiquetas ni identificadores como entrada. La normalización y el entrenamiento conservan sus variantes propias.

| Entrada / estado | Preparación, arquitectura y contexto | Selección y recarga histórica | Limitación para E5-B |
|---|---|---|---|
| FCN-Wang seed 42, `issue123_fcn_screening_01`, COMPLETED | Z-score global de amplitudes aprendido exclusivamente en train; Conv1D de canales 128/256/128, kernels 8/5/3, BatchNorm/ReLU y media temporal. Necesita el segmento completo de 10 s. | 22 épocas, checkpoint 14 por primer máximo de macro-F1 validation. `reload_state=PASS`; 1.154 predicciones disponibles. | Candidato real y distinto de V3; serving histórico incompatible con ADC. Las métricas históricas y los costes no autorizan carga actual. |
| FCN seeds 43 y 44, `issue139_fcn_seed{43,44}_01`, COMPLETED | Misma receta FCN y transformaciones train-only, checkpoints distintos. | Seed 43: 30 épocas, checkpoint 22; seed 44: 18 épocas, checkpoint 10. Recargas: clases exactas y máxima diferencia de score 0. Cada una tiene 1.154 predicciones. | Son repeticiones de la misma familia; elegir retrospectivamente la mejor semilla añade selección sobre validation. No son expertos independientes por cambiar la semilla. |
| BiLSTM seed 42, `issue136_bilstm_screening_01`, **FAILED** | mV identidad float32, una capa bidireccional hidden32. Ambas direcciones observan la ventana completa, sin muestras exteriores. | Nueve épocas, checkpoint 1; selección, predicciones y recarga completas antes del fallo de metadatos de costes. Recarga archivada: clases exactas y score idéntico. | Se conserva FAILED. No aparece otro intento científico posterior válido en las raíces/documentos revisados. Costes faltantes NO MEDIDOS; runtime original anterior al hotfix. Diagnóstico archivado admisible, incorporación bloqueada hasta revisar esas carencias. |
| TCN seed 42, `issue136_tcn_screening_01`, COMPLETED | Identidad float32, diez bloques residuales de 32 canales, kernel3, dilataciones 1…512, media temporal. La pila es causal, pero la cabeza necesita los 10 s adquiridos. | 22 épocas, checkpoint 14 por validation. Recarga histórica exacta, costes medidos y 1.154 predicciones. | Candidato distinto; sensibilidad alta con muchos falsos positivos. La complementariedad debe valorar errores nuevos además de corregidos. ADC no acreditado. |
| TST-Zerveas seed 42, `issue137_tst_screening_01`, COMPLETED | Identidad float32, dos capas, dimensión64, cuatro cabezas, atención no causal dentro de la ventana; posiciones aprendidas y flatten **fijados a 3.600 muestras**. | 23 épocas, checkpoint 15 por validation; recarga/costes/predicciones completas. No confundir el smoke técnico anterior #126 con este entrenamiento. | Candidato técnico de 10 s; saturación de scores documentada. No se extrapola a 5/7 s ni ADC. Atención (`need_weights=false`) no constituye explicación fiel automática. |

Checkpoints: `ml/models/rhythm_v1/<familia>/<intento>/checkpoint.pt`, con familias `issue123_fcn_v1`, `issue139_fcn_stability_v1`, `issue136_bilstm_v1`, `issue136_tcn_v1` e `issue137_tst_zerveas_v1`. Configuraciones ejecutadas: `executed_config.json`; FCN conserva además `transform.json`. Predicciones seleccionadas y de recarga: `ml/reports/rhythm_v1/<familia>/<intento>/`, salvo las seleccionadas de FCN42, que están junto a su checkpoint. Todos esos archivos están inventariados por ruta y SHA.

El entorno neuronal histórico registra PyTorch 2.10.0+cu128, NumPy 2.4.4, Python 3.12.3 y cuatro hilos CPU; las mediciones FCN/TCN/TST indicadas abajo fueron CUDA. La auditoría de metadata no acredita recarga actual ni equivalencia entre una identidad de código histórica y otra corregida. En particular, no se atribuye a BiLSTM el hotfix posterior como si lo hubiera usado durante su intento.

Fuentes: [FCN](issue_123_fcn_inicial_ritmos.md), [repeticiones y controles FCN](issue_139_finalistas_estabilidad_freeze.md), [BiLSTM/TCN, §§17–19](issue_136_bilstm_tcn_ritmos.md), [TST](issue_137_tst_zerveas_ritmos.md).

## 4. Familia propia, miembros y exportaciones

La preparación propia conserva rejilla derivada 360 Hz, Butterworth causal de orden 2 a 40 Hz reiniciado en cada ventana, media/desviación poblacional por ventana en float64 y salida float32. No usa un escalador aprendido de validation. La normalización utiliza el segmento completo adquirido; explicar un tensor preparado no equivale a perturbar RAW y volver a prepararlo.

En MIT-BIH usa MLII/mV. En ADC usa tiempos originales e interpolación entre observaciones contiguas, límites de hueco y saturación y reglas de bordes acreditadas por sus protocolos. La integración técnica con capturas archivadas no demuestra eficacia sobre pacientes ni convierte la rejilla derivada en frecuencia de adquisición medida.

Las arquitecturas C1 y C2 comparten tres ramas iniciales de kernels 17/45/89, proyección y nueve bloques residuales. C1 mantiene dilatación 1; C2 usa 1/2/4/8/16/32/64/128/256. Son configuraciones diferentes y checkpoints realmente distintos. La configuración llamada C3 fue **omitida antes de resultados**; no es la tercera red de V3.

| Miembro | Estado / época elegida | Épocas ejecutadas | Regla histórica | Elegibilidad como experto adicional a V3 |
|---|---|---:|---|---|
| C1 seed 42 | COMPLETED / 6 | 14 | argmax, empate N | Ya está dentro de V3; V1 y V2 lo reutilizan. |
| C1 seed 43 | COMPLETED / 5 | 13 | argmax, empate N | Ya está dentro de V3. |
| C1 seed 44 | COMPLETED / 13 | 21 | argmax, empate N | Ya está dentro de V3. |
| C2 seed 42 | COMPLETED / 12 | 20 | argmax, empate N | Checkpoint distinto; candidato técnico para diagnóstico. Semilla representante fijada históricamente. |
| C2 seed 43 | COMPLETED / 2 | 10 | argmax, empate N | Distinto, pero misma familia; incluirlo exigiría declarar selección de miembros como factor aparte. |
| C2 seed 44 | COMPLETED / 2 | 10 | argmax, empate N | Mismo límite que C2/43. |

Los seis entrenamientos usan la población train principal; cada checkpoint se eligió por el primer máximo de macro-F1 validation, y C1 se eligió por la media de sus tres semillas frente a C2. La semilla representante 42 se fijó por protocolo. Cada ejecución conserva `reload_equal=true`, `cpu_gpu_equivalent=true`, logits, scores, etiquetas y metadatos de las 1.154 ventanas. Sus pesos están en `ml/models/rhythm_v1/own_nafib_20261030_v1/<C1_o_C2>_seed<semilla>/checkpoint.pt` y sus recibos en la ruta paralela `ml/reports/rhythm_v1/own_nafib_20261030_v1/`.

| Exportación | Pesos efectivos | Política real | Qué cambia y qué no cuenta como experto nuevo |
|---|---|---|---|
| V1 `own-nafib-multiscale-v1` | C1/42, época6 | argmax de logits, empate N | Un único checkpoint seleccionado. |
| V2 `own-nafib-multiscale-v2` | **El mismo C1/42** | Margen `float64(logit_AFIB)-float64(logit_N) > -2.372333511710167`, empate N | Cambia la política, seleccionada en validation; **cero nuevos fits**. No es otra red. |
| V3 `own-nafib-c1-mean3-v3` | C1/42 + C1/43 + C1/44 | `math.fsum([s42,s43,s44])/3.0 > 0.21533401574318606`, empate N | Media de tres scores softmax AFIB sin calibrar. Miembro ausente implica no disponible, sin renormalización. Bloque de referencia inalterado. |

SHA-256 de los tres checkpoints compartidos, comprobados leyendo bytes y contrastados con los manifiestos:

| Miembro | SHA-256 | Identidades que lo reutilizan |
|---|---|---|
| C1/42 | `a5e55fad1c6b50434151ea4959238b41848073fac2238652b148ca263f3eb182` | C1/42, V1, V2 y V3 |
| C1/43 | `67dd1104bb1bbbc58e1e0f090baaa98f7b3d00262b1f08dadff3f763ff9e80f5` | C1/43 y V3 |
| C1/44 | `c73eff41262ed98fd81bffb06e51cb2b24dd75b3654fd4f0dfe3d68a3af96ea8` | C1/44 y V3 |

El hash del ensemble histórico es `d892fdde6af90747b5ae8fe13ed942b9d9fae98b699032f0b7b5ec2f96da01b0`. La preparación histórica es `058efc1de53b4a617f12548f9dd80be4f2aab70a7047f121834e3bb00d5d9138`. Las exportaciones y políticas se conservaron en `ml/models/rhythm_v1/own_nafib_20261030_v{1,2}/` y `own_nafib_20261030_v3_local/`; no se vuelven a exportar.

El criterio histórico FP≤20 no se alcanzó y su estado permanece `FP_TARGET_NOT_MET`. La exportación local académica posterior no cambia esa conclusión científica. Los tres miembros no son tres familias ni tres especialistas sanitarios independientes. Añadir V1/V2 o miembros C1 a V3 duplicaría su influencia.

Fuentes: [campaña propia](modelo_propio_resultados_2026-10-30.md), [V2](modelo_propio_v2_resultados_2026-10-30.md), [V3](modelo_propio_fp_v3_resultados_2026-10-30.md), [E4-C3](e4c3_evaluacion_completa.md) y los tres `selected.json` y sus políticas presentes. Las duraciones E4 de 5/7/10 s son perfiles de entrada con pesos entrenados a 10 s, no tres entrenamientos nuevos.

## 5. Controles por sujeto y exclusiones

Existen **diez checkpoints de controles por sujeto**, cinco FCN y cinco C1 propios, para los grupos AFIB 201/202, 203, 210, 217 y 222. Cada control reserva ese grupo AFIB y seis grupos N. Se entrena 14 épocas sobre los otros 28 grupos de desarrollo; por tanto, ve gran parte de los participantes que figuran como validation en la partición principal. La lista concreta de grupos entrenados/evaluados de cada control consta en el inventario privado, reconstruida desde configuraciones ejecutadas y metadatos de predicciones.

Los diez están documentados como COMPLETED y conservan recarga y costes históricos. Sus artefactos están en `ml/models/rhythm_v1/issue139_fcn_stability_v1/issue139_fcn_subject_<grupo>_01/` y `ml/models/rhythm_v1/own_nafib_20261030_v1/control_<grupo>/`. Los grupos 201/202 se mantienen unidos. El presupuesto de 14 épocas procede de decisiones históricas de desarrollo: estos controles no son evaluación anidada independiente.

No se añaden como expertos en el ensemble principal. Sus resultados reservados son diagnósticos de dependencia del sujeto obtenidos con modelos distintos; no son predicciones out-of-fold del checkpoint final, ni pueden completarse con resultados del modelo final que vio esos participantes.

| Elemento | Estado y motivo de exclusión |
|---|---|
| Andreotti | Comparador **EXCLUIDO** del ensemble propio por encargo. La documentación conserva INTERRUPTED; no se ha cargado, completado, utilizado para pesos ni leído su predicción durante esta auditoría. |
| Clasificadores de latidos N/S/V/F/Q | Otra tarea y dataset derivado. Una clase supraventricular no se convierte en AFIB. No se trasladan métricas ni etiquetas al problema de ritmo. |
| RF-G1G2 | NOT_PERFORMED/BLOCKED por calidad de RR histórica. No se inventa un modelo entrenado ni se incorpora un voto de eventos provisionales. |
| Smokes técnicos | Los checkpoints artificiales o de minibatches son pruebas técnicas, no candidatos científicos. TST #126 no reemplaza TST #137. |
| Configuración propia C3 | OMITTED_BEFORE_RESULTS. No hay un tercer tipo de arquitectura propia acreditado. |
| RF-G2 5 s | Existe, pero tiene soporte diferente del protocolo inicial de 10 s. Se conserva en inventario sin fusionarlo. |
| V1/V2 y C1 individuales junto a V3 | Mismos checkpoints ya incluidos; duplicación de influencia si se presentasen como expertos distintos. |

## 6. Costes históricos y alcance de recarga

| Sistema | Mediana / p95 de latencia | Condiciones acreditadas |
|---|---:|---|
| RF-G2 10 s | 23,7565 / 24,2645 ms | CPU, cuatro hilos, batch1, diez calentamientos y cien soportes; preparación identidad + G2 + predictor. |
| SVM-RBF G2 | 1,8866 / 2,0241 ms | CPU4, batch1, 10+100; preparación + G2 + scaler + predictor. |
| LightGBM G2 | 2,3521 / 2,5469 ms | CPU4, batch1, 10+100; preparación + G2 + predictor. |
| FCN seed42 | 1,0669 / 1,1252 ms | CUDA, batch1, 10+100 soportes; frontera integral histórica con transferencias/sincronización. |
| TCN | 2,5039 / 2,7254 ms | CUDA, batch1, 10+100; costes históricos propios. |
| TST | 15,3179 / 15,7875 ms | CUDA, batch1, 10+100; costes históricos propios. |
| BiLSTM | **NO MEDIDO** | Falta el coste comparable del intento FAILED; la pared del supervisor no lo sustituye. |
| C1 seed42 | 8,7315 / 9,7643 ms | CPU4 FP32 batch1, model-only, preparación excluida. |
| C2 seed42 | 13,8629 / 15,9390 ms | CPU4 FP32 batch1, model-only, preparación excluida. |
| V3 / combinación futura | V3: recibos E4 con fases; nueva combinación: **NO MEDIDO** | No se suma CPU a CUDA ni se promete un speedup paralelo. El coste depende de preparación, residente, hardware y frontera medidos. |

Las cifras no son una comparación controlada de velocidad entre familias. El inventario conserva rutas a los costes de semillas y controles; no sustituye el entorno histórico por el actual. Los hashes demuestran identidad de bytes; las recargas históricas demuestran lo registrado en su entorno. **No se ha demostrado recarga actual de todos los artefactos y no se les concede ejecución operativa por estar presentes.**

## 7. Resultado de elegibilidad para la siguiente propuesta

V3 queda como referencia intacta. FCN, TCN, TST, SVM, LightGBM y C2 tienen artefactos de ritmo y salidas archivadas reales; la compatibilidad de score, población, preparación y soporte decide qué comparación es posible. RF ofrece etiquetas suficientes para un diagnóstico, pero no scores guardados en su informe normalizado. BiLSTM conserva predicciones útiles para auditoría, con intento FAILED y carencias de coste/runtime que impiden presentarlo como incorporación lista.

La selección de hasta dos candidatos para E5-B debe justificar complemento de errores, coste y estabilidad, sin convertir el ranking de macro-F1 histórico en una aprobación. Los pesos reales permanecen pendientes. El inventario de todas las semillas y controles evita confundir cantidad de nombres con diversidad efectiva.

Para reproducir la revisión basta inspeccionar los documentos y archivos JSON citados y verificar sus hashes; no se requiere cargar modelos. Los campos faltantes quedan como NO VERIFICADO / NO MEDIDO en el inventario, nunca como cero ni como ausencia fisiológica. La revisión de Carlos y las atribuciones ECG permanecen pendientes.
