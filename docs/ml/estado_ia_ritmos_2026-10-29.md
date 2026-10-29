# Estado de la IA de ritmos y decisiones para la tutoría del 29/10/2026

**Fecha de corte:** 29/10/2026, Europe/Madrid. **Finalidad:** preparar la reunión con Roberto prevista por el autor hacia las 16:00 y actualizar la interpretación de los resultados ya documentados. **Naturaleza:** consolidación documental; no es aprobación de experimentos, freeze, test, presupuesto ni revisión académica del tutor.

La ingeniería permite ejecutar y comparar sistemas reproducibles e integrar un artefacto experimental en la plataforma. Los resultados existentes **no acreditan un detector fiable de AFIB entre sujetos ni eficacia clínica**. La prioridad propuesta para la tutoría es acordar qué aportación y qué evidencia faltan para terminar el TFG, antes de elegir otra ejecución. No es necesario que un resultado sea favorable para que el estudio sea defendible; sí debe responder a una pregunta delimitada y conservar sus limitaciones.

Esta lectura se apoya en los informes locales enlazados. Sus resultados numéricos se transcriben, sin recalcular predicciones ni abrir amplitudes, pesos o test. Los estados administrativos de GitHub no se verifican mediante este documento. Las decisiones limitadas posteriores se distinguen de las versiones históricas de los informes.

## 1. Qué se ha estudiado y qué no debe mezclarse

| Línea | Datos y objetivo | Estado y límite |
| --- | --- | --- |
| Latidos, [#85](issue_85_modelos_clasicos_ecg.md) | Kaggle derivado de MIT-BIH, latidos ya segmentados de 187 valores; clases N/S/V/F/Q | Experimento cerrado y congelado. Sus métricas no miden clasificación de ritmo continuo N/AFIB ni transferencia al dispositivo. El protocolo de esta línea es [protocolo_experimental.md](protocolo_experimental.md). |
| Ritmos, [#92](issue_92_protocolo_ritmos_ecg.md), [#102](issue_102_auditoria_alcance_ritmos.md), [#103](issue_103_dataset_desarrollo_ritmos.md) | MIT-BIH original, canal MLII, mV, 360 Hz; ventanas puras N/AFIB de 10 s, 3.600 muestras y sin solapamiento | Benchmark exploratorio por sujetos. N es ritmo anotado normal en esa ventana; no significa paciente sano. No se incorporaron otras clases al problema principal. |
| Eventos QRS/R-R, [#121](issue_121_xqrs_viabilidad_rr.md) | Detección de eventos y calidad de los intervalos necesarios para G1 | Estudio terminado con gate de calidad FAIL. Detectar eventos no es clasificar AFIB. El buen F1 QRS agregado no sustituyó los criterios específicos de R-R por estratos. |
| Señal propia A0, [#143](../architecture/issue_143_filtro_visual_fc_perfiles.md) | Un canal ADC, derivación no confirmada, tiempos observados y ausencia de referencia clínica | RAW y rama visual, estimación experimental de frecuencia y estudio de compatibilidad. No equivale a MLII/mV/360 Hz ni tiene etiquetas para medir acierto clínico. FCN sobre este perfil permanece incompatible/no habilitada. |
| Integración, [#142](../architecture/issue_142_inferencia_replay_dos_fuentes.md) | Dos recorridos Replay y equivalencia offline/web del mismo artefacto FCN | Equivalencia informática real completada en cuatro ventanas. No es un nuevo benchmark ni evaluación final de test. |
| Sintético, [#106](issue_106_generacion_ecg_sintetica.md) | Recurso técnico separado, con método, procedencia y finalidad explícitos | La selección documental de un generador no acredita su ejecución ni autoriza augmentación, entrenamiento o etiquetas AFIB fisiológicamente válidas. Sus pruebas no son ECG de personas. |

El desarrollo de ritmos contiene **4.165 ventanas de train** (3.883 N y 282 AFIB, 27 grupos) y **1.154 de validation** (1.019 N y 135 AFIB, ocho grupos). Son 36 registros y 35 grupos en total; 201/202 comparten grupo, no reloj. Las AFIB de train proceden de tres grupos: **201/202, con 111 ventanas; 210, con 169; y 222, con dos**. En validation, **126/135 AFIB pertenecen al grupo 203 y nueve al 217**. Las ventanas de un sujeto no representan sujetos independientes. [Fuentes: #103](issue_103_dataset_desarrollo_ritmos.md), [#139 §§15–18](issue_139_finalistas_estabilidad_freeze.md).

Se mantienen la partición por sujetos, la preparación identificada y el test reservado. La elección previa de duración, checkpoints y algunas rondas utilizó validation; por eso sus cifras son evidencia de desarrollo, no una estimación independiente final. La documentación histórica de auditoría general de MIT-BIH no equivale a abrir ahora el test para seleccionar mejoras.

## 2. Resultados comunes de validation: comparación descriptiva

Denominador común: **1.154 ventanas**, mismas clases, IDs y población descrita arriba; cobertura de predicciones 100 % y cero indisponibles en estas observaciones históricas. Se muestran seis decimales, sin sustituir la precisión completa de los informes. BA significa balanced accuracy. La última columna conserva el número de AFIB detectadas, para evitar ocultar la clase minoritaria tras la media.

| Sistema y fuente | Estado científico del intento | Macro-F1 | BA | Sensibilidad AFIB | AFIB detectadas 203 / 217 |
| --- | --- | ---: | ---: | ---: | ---: |
| Dummy, [#109](issue_109_referencias_iniciales_cierre.md) | Histórico completado | 0,468937 | 0,500000 | 0/135 = 0 % | 0 / 0 |
| RF-G2, [#103](issue_103_dataset_desarrollo_ritmos.md), [#109](issue_109_referencias_iniciales_cierre.md) | Histórico completado, reutilizado | 0,463447 | 0,481623 | 1/135 = 0,74 % | 1 / 0 |
| SVM-RBF G2, [#127 §16](issue_127_svm_rbf_lightgbm_g2.md) | COMPLETED | 0,443434 | 0,438538 | 5/135 = 3,70 % | 5 / 0 |
| LightGBM G2, [#127 §16](issue_127_svm_rbf_lightgbm_g2.md) | COMPLETED | 0,468937 | 0,500000 | 0/135 = 0 % | 0 / 0 |
| FCN-Wang seed 42, [#123](issue_123_fcn_inicial_ritmos.md) | COMPLETED; 22 épocas, checkpoint 14 | 0,695932 | 0,704209 | 66/135 = 48,89 % | 66 / 0 |
| BiLSTM, [#136 §§17–19](issue_136_bilstm_tcn_ritmos.md) | FAILED; nueve épocas, checkpoint 1, predicciones y recarga conservadas | 0,621250 | 0,616301 | 42/135 = 31,11 % | 39 / 3 |
| TCN, [#136 §18](issue_136_bilstm_tcn_ritmos.md) | COMPLETED; 22 épocas, checkpoint 14 | 0,612495 | 0,762167 | 110/135 = 81,48 % | 110 / 0 |
| TST-Zerveas, [#137 §§11–17](issue_137_tst_zerveas_ritmos.md) | COMPLETED; 23 épocas, checkpoint 15 | 0,572298 | 0,558372 | 20/135 = 14,81 % | 20 / 0 |
| ResNet-Andreotti, [#138 §§17–19](issue_138_andreotti_resnet_ritmos.md) | INTERRUPTED; 14 épocas persistidas, checkpoint parcial 11 | 0,813359 | 0,772649 | 76/135 = 56,30 % | 76 / 0 |
| RF-G1G2, #122 | NOT_PERFORMED/BLOCKED; diferimiento aceptado en [#139 §20](issue_139_finalistas_estabilidad_freeze.md) | NA | NA | NA | NA |

La comparación consolidada y los inventarios de procedencia están en [#139 §18](issue_139_finalistas_estabilidad_freeze.md) y [#137 §§14–16](issue_137_tst_zerveas_ritmos.md). Son sistemas con preparaciones específicas diferentes: G2 y escalado train-only donde corresponde; normalizador global train-only en FCN; identidad externa en BiLSTM/TCN/TST; z-score por ventana en Andreotti. También difieren sus optimizadores, batch y reducciones de la pérdida. La tabla no aísla el efecto causal de cambiar solamente la arquitectura.

Los resultados relevantes para decidir son:

- **FCN tiene sensibilidad AFIB inferior al 50 %** en su representante seed 42 y ninguna detección en 217. Sus 82 falsos positivos se concentran en 108 (81) y 233 (uno). No basta con citar macro-F1 0,696.
- **TCN detecta más AFIB, pero genera 296 falsos positivos N→AFIB**: precisión AFIB 0,2709359606, con cero detecciones de 217. No es automáticamente una alternativa superior por tener mayor sensibilidad.
- **TST sí completó su campaña.** Su resultado bajo no se explica documentalmente por una interrupción. La selección preregistrada eligió época 15, pese a detectar menos AFIB que la época 4; no se cambia retrospectivamente el criterio. Conserva la saturación documentada de numerosas puntuaciones.
- **Andreotti quedó interrumpido por `KeyboardInterrupt`.** No se acreditó una causa más específica ni recarga final o costes completos. Su macro-F1 parcial más alta no predice qué habría ocurrido al continuar ni permite declararlo ganador o campaña COMPLETED.
- **BiLSTM completó entrenamiento, selección y recarga antes del fallo posterior de metadatos de costes.** Su estado FAILED se conserva, con costes ausentes NOT_MEASURED y excepción de alcance aceptada. Volver a entrenar no es una reparación necesaria de esos metadatos.
- LightGBM reproduce la decisión todo N; SVM y RF-G2 detectan muy pocas AFIB. El experimento correcto puede dar un resultado predictivo desfavorable.

El cierre administrativo de una issue o la aceptación de un fallo documentado no transforma estos estados científicos ni completa mediciones ausentes.

## 3. Ya se comprobó variabilidad: no falta simplemente repetir FCN

Las seeds 43 y 44 y los cinco controles por sujetos de [#139 §§15–17](issue_139_finalistas_estabilidad_freeze.md) están **COMPLETED**, con recargas y costes acreditados en sus informes. No quedan esas siete ejecuciones pendientes.

| Seed FCN | Épocas / checkpoint | Macro-F1 validation | AFIB detectadas |
| --- | ---: | ---: | ---: |
| 42, histórica #123 | 22 / 14 | 0,6959315971 | 66/135 |
| 43, #139 | 30 / 22 | 0,7212237168 | 48/135 |
| 44, #139 | 18 / 10 | 0,6426391469 | 48/135 |

La media macro-F1 es **0,6865981536**, desviación muestral **0,0401150661**; la sensibilidad media AFIB es **40 %**. Todas conservan **0/9** en 217. La seed 43 tiene más macro-F1 que 42 y menos sensibilidad AFIB; elegirla después porque mejora una cifra ocultaría esa compensación. No hay ensemble ni sustitución del representante. Las diferencias de entorno/orquestación históricas impiden atribuir toda variación exclusivamente a la semilla.

Los controles se entrenaron a **14 épocas fijas**, con grupos reservados completos, normalización/balance/BatchNorm aprendidos solo en cada entrenamiento y sin selección por resultados del grupo reservado:

| Grupo AFIB reservado | AFIB detectadas / reales | Macro-F1 del control completo, incluidos sus grupos N |
| --- | ---: | ---: |
| 201/202 | 111/111 | 0,4747600382 |
| 203 | 46/126 | 0,5083041958 |
| 210 | 168/169 | 0,7216265523 |
| 217 | 0/9 | 0,4478660184 |
| 222 | 0/2 | 0,4970355731 |

Al concatenar las predicciones reservadas de **cinco modelos distintos**, hay 325/417 AFIB detectadas, **1.242 falsos positivos** sobre 4.902 N, precisión AFIB **0,2074026803** y macro-F1 **0,5867362985**. La sensibilidad ponderada por ventanas es **77,94 %**, mientras la media con igual peso para cada uno de los cinco grupos AFIB es **47,18 %**. Ambas describen ponderaciones distintas; ninguna permite ocultar los fallos completos en 217 y 222. No son métricas del checkpoint que sirve la web, ni test independiente o validación cruzada anidada. El presupuesto de épocas dependió de la selección previa en validation.

## 4. Qué acreditan la web, los eventos y la frecuencia

La decisión experimental conserva **FCN-Wang `issue123_fcn_screening_01`, seed 42, checkpoint original de época 14**, normalizador y configuración originales, con **NO_REFIT_THIS_VERSION**. La elección para integración no lo convierte en modelo definitivo del TFG. [Fuente: #139 §21](issue_139_finalistas_estabilidad_freeze.md).

La campaña **C142** acreditó **4/4 parejas offline/web equivalentes**, con **8/8 operaciones consumidas**, CPU/FP32/batch 1/cuatro hilos y tolerancias exactamente cero. Las cuatro predicciones fueron **N**; en **203, 10–20 s**, la referencia **AFIB fue clasificada como N**. Se conserva ese resultado adverso. C142 no se reinicia, no se reutiliza para otra campaña ni autoriza otra inferencia. [Fuente: #142 §§22–23](../architecture/issue_142_inferencia_replay_dos_fuentes.md).

La biblioteca MIT-BIH y el recorrido experimental posterior no equivalen a un permiso permanente de inferencia. Su ingeniería, disponibilidad local de desarrollo y mecanismos de autorización se distinguen del consumo científico. El test sigue reservado; la nueva ejecución FCN requiere su GO delimitado. [Biblioteca](../architecture/mitbih_biblioteca_48_visor_seguro.md), [demostración FCN local](../architecture/mitbih_demostracion_fcn_local.md).

En el ECG propio, marcar **eventos provisionales** y calcular intervalos a partir de sus tiempos hace trazable el cálculo de FC; no demuestra que sean ondas R correctamente identificadas. La última entrega registra **PARTIAL**: fidelidad software, intervalos y fórmula comprobados en los casos ensayados; identificación fisiológica y detector fiable pendientes. El candidato causal conserva el fallo adverso de doble conteo y **NOT_PROMOTED**. Su resultado no modifica #121 ni concede permiso a G1. RAW y filtro visual permanecen separados. [Fuente: informe de fidelidad, §13](../architecture/ecg_directo_fidelidad_visual.md).

Los episodios conservan un procedimiento estudiado, **DESIGNED / NOT_IMPLEMENTED / NOT_PERFORMED**; intervalos de 10 s e historial de resultados no equivalen a un detector validado de inicio y final de episodios. [Fuente: #143 §6](../architecture/issue_143_filtro_visual_fc_perfiles.md).

## 5. D02: la decisión académica que hace falta

La [tutoría del 06/10, §E.7](../architecture/decisiones_post_tutoria_2026-10-06.md) plantea comparar uno o dos algoritmos existentes con una aportación propia bajo el mismo dataset, partición y métricas. **No exige superar las referencias ni inventar una arquitectura.** La aportación puede estar en preparación, calidad, representación o decisión temporal.

[#105 §7](issue_105_metodos_publicados_comparacion_propia.md) concretó después la pregunta propia como **valor incremental de RR automático/G1 frente a G2**. Su propio protocolo preveía suspender G1 si fallaba la calidad QRS. En [#121](issue_121_xqrs_viabilidad_rr.md) hubo disponibilidad y soporte, pero **47 de 78 estratos obligatorios anidados FAIL**, sin NA finales. F1 QRS global **0,984088** no subsanó los errores de correspondencia y cobertura R-R. Esto no demuestra que todo detector QRS o toda característica RR sean inútiles; demuestra que esa configuración no cumplió el gate aprobado.

El autor aceptó diferir RF-G1G2, pero no consta aprobación académica de que G2 más el estudio negativo satisfagan por sí solos el compromiso de aportación propia. El autor confirmó: **«No existe; deja preparada la consulta de alcance»**. La separación de autoridad posterior permitió terminar únicamente la equivalencia informática de #142. [Fuente: #142 §§20.2–21](../architecture/issue_142_inferencia_replay_dos_fuentes.md).

| Cuestión | Estado conservado al preparar esta reunión |
| --- | --- |
| D01: objetos exactos de manifiesto/política para integración #142 | Aceptación limitada ya concedida; no se solicita de nuevo |
| D02: suficiencia de la aportación propia respecto al compromiso académico | **PENDING_ACADEMIC_SCOPE_RESOLUTION**; consulta preparada, no enviada ni aceptada por el tutor |
| Freeze científico global #139 | **FREEZE_BLOCKED**; la vía técnica no falsea `freeze_decision=APPROVED` |
| #122 RF-G1G2 | **NOT_PERFORMED/BLOCKED**; diferimiento del autor documentado, pregunta incremental sin respuesta |
| Refit de esta versión | **NO_REFIT_THIS_VERSION**; no es una autorización pendiente implícita para reentrenar |
| Test de ritmos | Reservado; sin aprobación nueva de acceso |

## 6. Opciones concretas para decidir con Roberto

Son propuestas para discusión, **no decisiones adoptadas ni instrucciones de ejecución**.

| Opción | Pregunta que resuelve | Condición y coste de alcance |
| --- | --- | --- |
| A. Cerrar la contribución con la evidencia existente | ¿Bastan el pipeline G2, la comparación reproducible, el estudio negativo QRS y la integración con límites como aportación de esta versión? | Requiere decisión académica explícita sobre D02. Mantiene RR incremental como investigación futura, sin presentarlo como contestado. Después se determinan los requisitos reales del freeze y de la evaluación final. |
| B. Una mejora acotada y preregistrada | ¿Una modificación concreta, justificada por una hipótesis, mejora una propiedad definida sin deterioros inaceptables por sujeto? | Elegir como máximo un objetivo y un pequeño conjunto de variantes, referencias, presupuesto total y regla de parada antes de ejecutarlas. Conservar particiones y resultados originales; usar solo desarrollo, con test reservado. Revisar protocolo si cambia la pregunta. No exige que la variante gane. |
| C. Retomar primero la calidad QRS/R-R | ¿Puede obtenerse una representación automática suficientemente fiel para estudiar G1? | Es un estudio de detector y correspondencia temporal anterior al clasificador G1G2; necesita referencia, errores FP/FN, cobertura de intervalos y criterios por grupos. El detector de la web A0 y el experimento MIT-BIH #121 son dominios y contratos distintos. No se activa RF-G1G2 mientras no se cumpla o revise explícitamente su gate. |
| D. Resolver exclusivamente el intento Andreotti incompleto | ¿Se necesita una ejecución completa para comparar de forma admisible esa referencia? | Revisar primero la política de intentos y si el alcance admite continuación o una ejecución nueva. El `KeyboardInterrupt` no prueba que el entrenamiento fuera a mejorar. Mantener INTERRUPTED y resultados parciales; no reutilizar su identidad ni presupuesto como si no hubiese consumido. Requiere decisión y GO específicos. |

**Recomendación de planificación:** resolver A primero; si Roberto considera insuficiente la contribución, escoger una sola de las vías B/C/D con una pregunta verificable, un presupuesto y una condición de cierre. No abrir simultáneamente más familias, mejoras del directo, episodios y nuevas campañas para buscar un número favorable.

Reentrenar la misma receta hasta obtener una seed mejor no responde por sí solo a una hipótesis y aumenta el riesgo de seleccionar azar favorable en la misma validation. Las tres seeds FCN ya muestran dispersión. Si la pregunta fuese reproducibilidad exacta, una réplica tendría otra finalidad y no debería presentarse como optimización; si fuese una corrección de defecto real, habría que documentar el defecto y la nueva versión, preservando las salidas originales. La validación reiteradamente utilizada no se convierte en conjunto independiente por cambiar de seed.

Si se elige B, el documento previo debería fijar: objetivo primario y métricas secundarias (incluida sensibilidad y precisión AFIB por grupo), cambio único o ablación interpretable, modelos de referencia, población/splits sin movimiento de sujetos, normalización aprendida solo sobre train, número total de intentos y seeds, criterio de selección/parada, costes y conservación de fallos. Una mejora de umbral o balance tendría que proponerse con ese mismo rigor; no se añade retrospectivamente porque ya conocemos los errores. Los saldos contables antiguos no son autorizaciones ni capacidad humana disponible.

## 7. Consulta lista para plantear en la reunión

> Roberto, hemos comparado el pipeline propio G2 con FCN y otras referencias sobre las mismas ventanas y particiones. La FCN elegida para integrar detecta 66 de 135 AFIB en validation y ninguna de las nueve del grupo 217. Las otras dos seeds y los cinco controles confirman una dependencia importante del sujeto. Andreotti tiene un resultado parcial superior en macro-F1, pero su ejecución quedó interrumpida; no lo presentamos como ganador. La equivalencia offline/web está comprobada y también conserva un caso real AFIB clasificado como N.
>
> La parte RR/G1 se suspendió por el gate de calidad QRS previsto en el protocolo. ¿Consideramos suficiente para esta versión del TFG la aportación G2, las comparaciones controladas, el estudio negativo de calidad y la integración, dejando explícitamente pendiente el valor incremental de RR? Si no basta, ¿qué única pregunta debe resolver un experimento adicional y qué evidencia mínima permitiría cerrarla? Mi propuesta es fijarlo antes de repetir modelos, manteniendo el test reservado y todos los resultados adversos.

Decisiones que conviene registrar al terminar, con texto, autor y fecha:

1. Suficiencia o insuficiencia académica de la contribución actual y resolución expresa de D02.
2. Si procede trabajo adicional: vía seleccionada, hipótesis, alcance y condición de cierre; qué se difiere.
3. Qué papel concreto se exige a la señal propia en IA, dadas sus unidades, derivación desconocida y ausencia de referencia clínica.
4. Si los episodios y la mejora fiable de eventos/FC forman parte del cierre actual o de una evolución posterior.
5. Requisitos pendientes para freeze y eventual evaluación final; no confundir la decisión académica con un permiso operativo automático.
6. Capacidad humana restante declarada por el autor y calendario revisado. Las horas de sesiones o de máquina no prueban horas humanas, y la reunión prevista no acredita que ya haya ocurrido.

## 8. Trazabilidad de esta actualización

Se revisaron los informes históricos de auditoría/latidos y de ritmos #86, #92, #95, #102, #103, #104, #105, #106, #109, #120, #121, #123, #125, #126, #127, #136, #137, #138 y #139, además de la adenda de tutoría y las consolidaciones #142/#143. La evidencia científica principal para las tablas es la consolidación de [#139 §§16–18](issue_139_finalistas_estabilidad_freeze.md), contrastada con los informes individuales. [#126](issue_126_tst_zerveas_topologia_recursos.md) acredita solo el smoke técnico histórico; el fit TST real se acredita en #137. [#125](issue_125_replay_mitbih_anotaciones.md) describe el adaptador inicial; las funciones posteriores se atribuyen a sus entregas correspondientes.

Las expresiones antiguas «pendiente», «sin commit», «modelo no ejecutado» o «G1 sin diferimiento aceptado» se interpretan en su fecha y fase; no desplazan las decisiones posteriores identificadas aquí. En particular, el inicio de #127 precede a sus dos fits completados, y el borrador de #139 conserva su estado histórico pese a la aceptación limitada D01. No se reescriben números, hashes científicos, configuraciones o fuentes históricas para simular un estado anterior diferente.

**Lectura vigente sin romper identidades:** los documentos #92, #95, #102, #103, #104, #105 y #109 están referenciados por hashes en configuraciones congeladas; #139 contiene los objetos vinculados a D01. Se conserva íntegro su contenido y se actualiza su interpretación mediante este informe y los índices de lectura, sin sustituir los archivos ni renovar sus hashes en las configuraciones. Incluso la errata del título de #105 (`Issue rgb(111, 101, 148)`) se registra aquí: su identidad documental es #105, pero no se corrige dentro de la fuente congelada por una modificación editorial silenciosa.

Esta actualización ejecuta cero pruebas científicas, cero entrenamientos, cero inferencias y cero accesos a test. No concede aceptación del tutor, no envía la consulta, no modifica el ledger y no presenta una propuesta como autorización. Las cuestiones de publicación y merge se comprueban por separado del resultado científico.
