# Inventario de evidencias de Sprint 10 para C7

**Consolidación:** 29/10/2026, Europe/Madrid. **Base:** `develop`, `4bfbc2bef9d86bea2218de37257194490d1bd716`, con PR #155 integrada. Complementa el [cierre técnico #145](cierreSprint10.md); no redacta C7/C8 ni ejecuta análisis nuevos.

Las cifras se consultan en los informes versionados. Los artefactos locales se identifican por su nombre o familia de salida y campaña, sin incorporarlos a Git, cargar pesos o abrir test. DOCUMENTADO significa que el informe fuente acredita su existencia/resultados; no que #145 haya reabierto cada archivo. No se inventa una figura para rellenar el inventario ni se cuenta un screenshot como validación fisiológica.

## 1. Tablas, matrices y resultados

| ID | Material existente y fuente | Uso previsto en C7 | Límite obligatorio |
|---|---|---|---|
| C7-01 | Soporte/clases y cobertura de [#103](../ml/issue_103_dataset_desarrollo_ritmos.md), [CSV congelado](../ml/issue_103_cobertura_desarrollo.csv) | Tabla train/validation: 4.165/1.154; distribución N/AFIB y exclusiones | Desarrollo por grupos, no sujetos independientes por ventana; CSV intacto |
| C7-02 | Comparación común de [#139 §18](../ml/issue_139_finalistas_estabilidad_freeze.md), [síntesis IA §2](../ml/estado_ia_ritmos_2026-10-29.md) | Macro-F1, BA, sensibilidad AFIB y matrices de los nueve representantes | Misma población validation, preparaciones específicas distintas; distinguir PARTIAL/FAILED/INTERRUPTED de COMPLETED |
| C7-03 | Matrices y salidas Dummy/RF-G2 de [#109](../ml/issue_109_referencias_iniciales_cierre.md) y SVM/LightGBM de [#127 §16](../ml/issue_127_svm_rbf_lightgbm_g2.md) | Contexto de referencias y fallos de G2 | Son referencias históricas S8/S9 reutilizadas, no cuatro ajustes nuevos S10 |
| C7-04 | Predicciones/recarga FCN42 de [#123](../ml/issue_123_fcn_inicial_ritmos.md) | Representante seleccionado para integrar y distribución de errores | AFIB 66/135, 0/9 en 217, 82 FP; selección con validation |
| C7-05 | Matrices, predicciones y resultados BiLSTM/TCN [#136 §§17–19](../ml/issue_136_bilstm_tcn_ritmos.md) | Contrastar sensibilidad/precisión y estado de campaña | BiLSTM FAILED, costes NOT_MEASURED; TCN 296 FP y 0/9 en 217; no ocultar fallos tras media |
| C7-06 | Resultados/curvas y análisis de puntuaciones TST [#137 §§11–17](../ml/issue_137_tst_zerveas_ritmos.md) | Campaña completa, selección de época y saturación documentada | Checkpoint 15, macro-F1 0,572298, 20/135 AFIB; no cambiar criterio por conocer época alternativa |
| C7-07 | Métricas parciales y curva persistida Andreotti [#138 §§17–19](../ml/issue_138_andreotti_resnet_ritmos.md) | Explicar interrupción y resultado parcial | 14 épocas persistidas, checkpoint 11; macro-F1 parcial 0,813359; recarga final NOT_VERIFIED; no ganador completo |
| C7-08 | Seeds FCN43/44 y tabla estabilidad [#139 §16](../ml/issue_139_finalistas_estabilidad_freeze.md) | Variabilidad entre tres ejecuciones, incluida seed42 | Media 0,6865981536/SD muestral 0,0401150661; no elegir mejor seed post hoc; diferencias históricas de entorno limitan causalidad |
| C7-09 | Cinco controles por grupos y matrices [#139 §17](../ml/issue_139_finalistas_estabilidad_freeze.md) | Tabla de errores/soporte por grupo AFIB y grupos N asociados | 111/111, 46/126, 168/169, 0/9, 0/2; modelos distintos, no prestaciones del checkpoint web |
| C7-10 | Concatenación reservada de controles [#139 §§17–18](../ml/issue_139_finalistas_estabilidad_freeze.md) | Comparar sensibilidad ponderada y media entre grupos, precisión y FP | 325/417 AFIB, 1.242 FP, PPV 20,74 %; sensibilidad 77,94 % por ventanas frente a 47,18 % por grupos; no test independiente |
| C7-11 | Dictamen y correspondencia QRS/R-R [#121](../ml/issue_121_xqrs_viabilidad_rr.md) | Estudio negativo y razón operacional para suspender G1 | 47/78 estratos FAIL pese a F1 QRS global 0,984088; #122 no ejecutada; no concluir RR inútil |
| C7-12 | Matriz objetivo/evidencia/pendiente y deuda del [cierre §3 y §9](cierreSprint10.md) | Alcance realmente conseguido y limitaciones del proyecto | Aceptación técnica y suficiencia académica son decisiones diferentes |

## 2. Costes, presupuesto y disponibilidad

| ID | Evidencia y procedencia | Material para C7 | Restricción de interpretación |
|---|---|---|---|
| C7-13 | Ledger canónico `ml/reports/rhythm_v1/sprint09/attempts.json`; [cierre §5](cierreSprint10.md) | Tabla de consumo 17/36 fits, siete smokes, QRS 1/2; FAILED/INTERRUPTED incluidos | 66 eventos y 22 intentos no son 22 fits; hay tres fits históricos en snapshot; no publicar ledger ni usar saldo como GO |
| C7-14 | Medidas integrales y de fit [#123](../ml/issue_123_fcn_inicial_ritmos.md), [#136](../ml/issue_136_bilstm_tcn_ritmos.md), [#137](../ml/issue_137_tst_zerveas_ritmos.md), [#139 §19](../ml/issue_139_finalistas_estabilidad_freeze.md) | Tabla fit/mediana/p95 y costes de seeds/controles | Residentes batch1 con frontera declarada; no latencia E2E ni speedup entre fronteras distintas; BiLSTM/Andreotti NOT_MEASURED |
| C7-15 | Cobertura común de nueve representantes [#139 §18](../ml/issue_139_finalistas_estabilidad_freeze.md) | 1.154/1.154 predicciones en esa población, unavailable=0 | No disponibilidad universal ni compatibilidad ADC; métricas indefinidas no convertir en cero |
| C7-16 | Presupuesto/seguimiento humano [#135 §§7 y 11.5](issue_135_alcance_recursos_sprint10.md) y [cierre §8](cierreSprint10.md) | 60 h planificadas, separación 57+3, horas reales NO_REPORTADAS | No usar tiempos GPU, commits o sesiones como horas humanas; esfuerzo restante NO_DETERMINADO |

## 3. Integración, señal y resultados adversos

| ID | Evidencia existente | Uso y procedencia | Límite |
|---|---|---|---|
| C7-17 | Matriz de continuidad/ventanas [#141 §16](../architecture/issue_141_consumidor_analitico.md) | Demostrar consumidor anterior al descarte del canvas; gaps, lotes, resets, seek | Pruebas artificiales de ingeniería, no predicción o nueva adquisición |
| C7-18 | Comparación real C142 [#142 §§22–23](../architecture/issue_142_inferencia_replay_dos_fuentes.md) | Cuatro parejas offline/web, ocho operaciones, tolerancias cero | Cuatro N; AFIB→N en 203/10–20 s; equivalencia informática, sin test y sin reinicio de campaña |
| C7-19 | Biblioteca de [MIT-BIH](../architecture/mitbih_biblioteca_48_visor_seguro.md) y [demostración FCN](../architecture/mitbih_demostracion_fcn_local.md) | Catálogo 48, acceso histórico comprobado a 36 registros de desarrollo; guardas y presupuesto | Ocho test/cuatro excluidos bloqueados; nueva FCN DEFERRED/BLOCKED_WITHOUT_GO; catálogo no concede permiso |
| C7-20 | RAW/filtro y compatibilidad [#143](../architecture/issue_143_filtro_visual_fc_perfiles.md) | Separación de ramas, perfil ADC, cinco colores contextuales y estudio de episodios | ADC incompatible con FCN, episodios no implementados; zonas deportivas no satisfechas por colores de reposo |
| C7-21 | Procedencia del tramo archivado [Directo §13.5](../architecture/ecg_directo_fidelidad_visual.md) | 5.266 muestras y 275 mensajes/recibos con igualdad valor/índice/tiempo en recorridos reconstruidos | Sin archivo WS que selle entrega histórica completa al navegador; sin exactitud clínica inferida |
| C7-22 | Comparaciones v1/v2 y disponibilidad [Directo §§13.4–13.5](../architecture/ecg_directo_fidelidad_visual.md) | Caso adverso de doble conteo y abstención; disponibilidad V2 6,54–7,91 % | Desarrollo conocido, no referencia humana independiente; candidato privado NOT_PROMOTED; no incorporarlo a la web por una cifra aparente |
| C7-23 | Presentación E1…/intervalos/soporte de FC [Directo §§13.2–13.3](../architecture/ecg_directo_fidelidad_visual.md) | Trazabilidad de cálculo, revisiones y estados; media de tres intervalos | No identificación de R; FC instantánea y agregada distintas; suma aritmética correcta no valida fisiología |
| C7-24 | Cadencias archivadas [Directo §13.5](../architecture/ecg_directo_fidelidad_visual.md) | 189,501/190,125/190,335 muestras/s observadas; discontinuidades conservadas | No afirmar 200 conversiones físicas/s ni corregir timestamps para obtenerlas |

## 4. Datos para figuras y evidencias visuales existentes

| ID | Material documentado | Estado para la memoria |
|---|---|---|
| FIG-01 | Datos/tablas de curvas de entrenamiento/validation y matrices documentados en #123/#136/#137/#138/#139, con salidas como `curve.json` según la campaña | Datos y tablas DOCUMENTADOS; figura exportada de cada campaña NO_VERIFICADA, por preparar si procede. Localizar campaña/versión al exportar; curvas parciales de Andreotti deben rotularse como tales. #145 no genera ni reabre imágenes científicas |
| FIG-02 | Tablas de seeds, controles y errores por grupo en #139 y síntesis IA | Tablas versionadas disponibles para referencia/redacción; cualquier gráfico nuevo sería un derivado futuro con fuente/denominador explícitos, no una figura existente ya verificada |
| FIG-03 | Cinco PNG del Chrome final, `browser-results.json` y `browser-source-provenance.json` documentados en Directo §13.6 | Privados: no se copian a Git ni a memoria sin revisión de privacidad y procedencia. Navegador productivo con transporte simulado y archivo; no ensayo humano nuevo |
| FIG-04 | Comparaciones visuales RAW/filtro y controles del visor en #143/Directo | Evidencia histórica con receta/escala y fecha. No usar como demostración de conservación diagnóstica o acierto clínico |
| FIG-05 | Imágenes del autor al 200 % y dibujo de R-R del tutor aportados en la conversación | Procedencia humana declarada, alcance visual limitado. No constituyen anotación de las capturas ni una aprobación del detector; no se inventa una ruta de archivo versionado |
| FIG-06 | Paquete privado de anotación independiente y visor sin detecciones, Directo §13.6 | PREPARADO, referencia competente PENDIENTE; no presentar plantilla vacía como etiquetas o evaluación realizada |

Antes de incorporar una figura a C7, registrar campaña, versión, ejes/unidades, población, procedencia y permiso aplicable; eliminar datos personales de capturas de interfaz. No se solicita ni publica señal de sujetos como parte de este inventario.

## 5. Pruebas y límites editoriales

El [cierre §7](cierreSprint10.md) conserva números y alcance de cada batería histórica, incluida la diferencia entre pruebas CPU y navegador, entre producto y candidato privado, y entre suite completa y regresiones afectadas posteriores. No se suman ejecuciones repetidas como cobertura nueva. Las pruebas propias de #145 son únicamente documentales.

Para la discusión: resultados adversos, concentración AFIB por sujeto, selección repetida sobre validation, precisión/sensibilidad, métricas parciales y costes ausentes. Para las conclusiones: distinguir equivalencia informática, calidad de eventos y clasificación de ritmo. Para trabajo futuro: D02, RR incremental, transferencia ADC, episodios, sintético y evaluación final condicionada; no prometer mejoras por reentrenar.

Este inventario queda **PREPARADO PARA REVISIÓN** junto al cierre. La aceptación del autor del mapa de deudas y las respuestas reales de tutoría siguen pendientes. La presencia de evidencia suficiente para redactar no significa que C7/C8 ya estén escritos o aprobados.
