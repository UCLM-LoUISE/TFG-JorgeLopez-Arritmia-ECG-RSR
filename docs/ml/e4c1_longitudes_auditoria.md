# E4-C1 · Auditoría de compatibilidad de longitudes

Fecha: 05/11/2026. Base E4-B: `1f13488b1c78d4a25aa4728831827fb34dd92798`. La ruta experimental es independiente y no amplía el contrato operativo de V3.

## Tres conceptos diferentes

«Multiescala» en `own_model.py` describe tres ramas con kernels **17, 45 y 89** muestras. C1 usa dilatación 1 en sus nueve bloques; su campo receptivo teórico máximo es 161 muestras. Las tres ramas no son tres ventanas físicas ni tres modelos entrenados por separado.

V3 es un **ensemble de tres redes C1** de igual arquitectura, entrenadas con semillas 42/43/44, checkpoints de épocas 6/5/13. Combina sus scores AFIB mediante media aritmética estable. No es una red entrenada para cada longitud ni una fusión temporal.

E4-C1 introduce **soportes físicos completos de 5/7/10 s** con finales comunes y salto de 5 s. Los pesos siguen siendo los entrenados con 10 s. El nombre histórico «CNN 1D multiescala» no acredita una evaluación anterior con estas longitudes.

## Dependencias verificadas en código y configuración

| Ruta y símbolo | Dependencia y conclusión |
| --- | --- |
| `ml/src/rhythm/own_model.py`: `OwnRhythmNet.forward`, `WINDOW_SAMPLES`, `architecture_spec` | Guarda explícita `(B,3600,1)` y especificación fija de operaciones/feature tensor a 3600. El cuerpo transpose → ramas Conv1D/BN/ReLU → concatenación → proyección 1×1 → nueve bloques residuales → media temporal → Linear(24,2) no tiene flatten dependiente del tiempo ni posición aprendida. La media temporal permite un adaptador de longitud; la guarda histórica no se relaja. |
| `own_model.py`: `_conv_norm_relu`, `_ResidualBlock` | Stride 1 y padding simétrico interno preservan longitud; kernels 17/45/89, 8 canales por rama, proyección a 24 y dos Conv1D kernel 5 por bloque. BN eval utiliza buffers aprendidos por canal, no por posición. Dropout 0,1 está desactivado en eval. No hay máscara de padding ni atención ni FC/R-R como entrada. Cambiar soporte altera bordes internos y media, aun con idénticos pesos. |
| `ml/src/rhythm/own_preparation.py`: `_finish`, `prepare_mitbih`, `prepare_adc`, `preparation_spec` | Constantes 10 s/3600, guarda de forma, metadatos/tensor hash y alineación histórica. Filtro causal Butterworth orden 2, corte 40 Hz, `sosfilt_zi*primer_valor`, reseteado por ventana; después z-score float64 por ventana, salida float32. Soportes más cortos cambian estado inicial y estadísticas: identidad experimental nueva, sin recortar un tensor de 10 s. |
| `own_preparation.py`: `prepare_adc` | Interpolación en reloj original de 1000 ticks/s, hueco máximo 15 ms, índices consecutivos, misma identidad, antecedente real contiguo para el borde izquierdo; último valor interior retenido como máximo 15 ms a la derecha, sin usar sucesor futuro. Saturación ≥1 % en 0/1023, amplitudes fuera de rango, constante o no finita se rechazan. La rejilla derivada de 360 Hz no certifica frecuencia física de adquisición. |
| `ml/src/rhythm/own_preparation_v2.py`: `validate_window_policy`, `prepare_window` | Contrato operativo histórico: duración y salto 10 s, reloj/origen y hashes vinculados; delega preparación inmutable. No es un validador genérico de duraciones. |
| `ml/src/rhythm/own_temporal_v3.py`: `validate_window_policy`, `prepare_window` | E4-B admite salto 10/5 s manteniendo 10 s completos. En MLII desplazado conserva `_finish` numérico; en ADC adapta solo la guarda de alineación y restaura origen. Sus contratos no autorizan 5/7 s de entrada. |
| `ml/src/rhythm/own_worker_v3.py`: `OwnResidentV3.__init__`, `predict`; `own_worker_e4b.py` | Checkpoints y políticas fijados por SHA; `load_state_dict(strict=True)`, CPU/FP32, `eval`, sin gradientes, snapshots de state_dict y guarda de tensor `(3600,1)`. Metadatos/identidades, reservas y presupuestos operativos no se reutilizan como autorización del experimento. |
| `ml/src/rhythm/own_ensemble_v3.py`: `combine_scores`, `decide`; artefacto `decision-policy.json` | Tres miembros ordenados 42/43/44, media con `math.fsum`, umbral exacto `0.21533401574318606`, AFIB solo si score `>tau`, empate N. Falta de miembro es indisponibilidad sin renormalización. La política se lee y verifica, no se reajusta por longitud. |
| `ml/configs/rhythm_v1/own_nafib_20261030_v1.json`; `own_campaign.py`: `_prepared` | Entrenamiento original con 3600 muestras, 10 s: 4165 ventanas train y 1154 validation, ventanas puras, partición por participante vigente, 201/202 agrupados. Caché y tensores de entrenamiento fijan `(n,3600,1)`. Semillas 42/43/44, Adam 0,001, batch 16, máximo 60 épocas, paciencia 8 y selección por primer máximo estricto de macro-F1 de validación. No se reentrena ni se reutiliza esa caché para otra longitud. |
| `ml/configs/rhythm_v1/own_nafib_c1_mean3_fp_v3_20261030.json`; `selected.json` | V3 conserva tres checkpoints de C1 de la campaña v1; su población histórica era validación pura de 10 s. De 135 AFIB, 126 pertenecen al registro 203 y nueve al 217: dos participantes, no 135 personas. El artefacto mantiene limitaciones científicas y ausencia de evaluación independiente del dispositivo. |

## Compatibilidad y límites

La compatibilidad matemática permite investigar el cuerpo convolucional con longitudes distintas sin añadir parámetros. La compatibilidad de implementación requiere una clase y preparación **experimentales**, con las mismas capas, parámetros, buffers, orden de operaciones y carga estricta; los módulos operativos mantienen sus guardas. La compatibilidad numérica a 10 s se exige primero en pruebas artificiales y después en la paridad real presupuestada. La compatibilidad de entrenamiento/eficacia a 5/7 s **no está demostrada por esta arquitectura**: se mide transferencia exploratoria y se conserva cualquier error.

MACs Conv1D/Linear, según la convención histórica, son `C*n+48`, donde `C=8*(17+45+89)+24*24+18*24*24*5=53624`, con `n=1800/2520/3600`; FLOPs bajo esa convención son dos veces MACs. Excluyen BN, activación, dropout y medias, y no sustituyen tiempos medidos. Parámetros: 54634 por red, invariantes respecto a longitud; mayor tensor de características `24*n*4` bytes por muestra FP32, que no es memoria máxima del proceso.

El protocolo congela métricas, soportes autorizados, nuevo ledger e identidades antes de forwards entrenados. El inventario solo abre señales/anotaciones de desarrollo autorizado; referencias quedan fuera del predictor. La caché experimental debe incluir identidad de fuente/bytes, soporte, preparación, checkpoint/miembro, condiciones numéricas y regla; un hit no transforma scores de 10 s en salidas cortas.

Las comprobaciones y resultados reales se registran en `e4c1_longitudes_piloto.md` y en los recibos privados de E4-C1; este documento no atribuye equivalencia real a la mera lectura del código. No hay cambio de frontend, backend, firmware, políticas compartidas, permisos, FC/R-R ni app operativa.

## Antecedente metodológico

Merdjanovska y Rashkovska (2023), [«A framework for comparative study of databases and computational methods for arrhythmia detection from single-lead ECG»](https://pmc.ncbi.nlm.nih.gov/articles/PMC10356811/), DOI 10.1038/s41598-023-38532-9, motiva comparar segmentación/duración y mantener separación por participante. Su tarea y sus bases no equivalen al presente N/AFIB: aquí no se importan sus métricas, etiquetas por votación, particiones ni reglas de selección. Las longitudes 5/7/10 s y el salto común 5 s son decisiones de este protocolo, no duraciones prescritas por el tutor.
