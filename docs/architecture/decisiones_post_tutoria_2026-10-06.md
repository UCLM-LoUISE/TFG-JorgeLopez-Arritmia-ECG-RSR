# Decisiones técnicas tras la tutoría del 6 de octubre de 2026

**Revisión documental:** 7 de octubre de 2026. **Base revisada:** `develop`, `161f492d0de28efe0ab11077d4ee414a0bead0d9`, con árbol limpio.

Esta adenda viva recoge las aclaraciones de Roberto Sánchez Reolid comunicadas en el prompt post-tutoría corregido. Sustituye las interpretaciones anteriores en la planificación futura, sin reescribir los cierres, los resultados ni las especificaciones fechadas de Sprint 07. Describe requisitos y estudios pendientes, no funcionalidades ya implementadas. La memoria académica queda exclusivamente auditada, sin cambios.

## A. Qué cambia tras la tutoría

| Tema | Decisión comunicada | Pendiente de evidencia |
|---|---|---|
| Ritmos | AFIB es la alteración prioritaria. N/AFIB sigue como punto de partida. Estudiar como máximo uno o dos ritmos adicionales. | Soporte efectivo y viabilidad en desarrollo. No hay nuevas clases seleccionadas. |
| Directo | Adquisición física desde persona, electrodos y `ecg-device`. | Mejoras de continuidad y futura inferencia compatible. |
| Replay | Dos fuentes funcionales principales: capturas del dispositivo y registros reales anotados de MIT-BIH. | Adaptador de referencia, procesamiento y clasificación integrados. |
| ECG sintético | Generación requerida como recurso controlado de desarrollo, experimentación y pruebas. Entrenamiento o augmentación deben justificarse. | Método, parámetros, etiquetas, finalidad y efecto medido. Su uso en Replay es opcional. |
| Señal propia e IA | Debe tener un papel explícito en la investigación y el sistema, además del trazado. | Compatibilidad, comparación de dominio e inferencia o adaptación defendible. No se inventan etiquetas. |
| Referencias | Seleccionar uno o dos métodos existentes y compararlos con la propuesta propia. | Revisión de literatura, reproducibilidad, adaptación y presupuesto. |
| Episodios | Estudiar dónde aparece una alteración, conservando inicio, final y duración estimados. | Política temporal, transiciones, retardo y evaluación de episodios. |
| Filtrado web | OFF muestra RAW. ON muestra una rama filtrada de reducción de ruido. | Filtro y parámetros justificados. El control no cambia la receta científica del modelo. |
| Frecuencia cardíaca | HF significa High Frequency y FC > 200 lpm. LF significa Low Frequency y FC < 25 lpm. | Estimador y estados válidos en esos rangos. No son bandas espectrales de HRV. |
| Zonas | Referencia visual aproximada de cinco niveles: 50–60, 60–70, 70–80, 80–90 y 90–100 %. | Obtención de la FC máxima de referencia, límites exactos y presentación. |

FN no se define en la aclaración recibida y permanece pendiente si se pretende utilizar. No se deduce su significado a partir de HF/LF. Tampoco se decide una fórmula de FC máxima.

## B. Auditoría y archivos revisados

Se recorrió el inventario del repositorio y se buscaron referencias a fuentes, clases, sintéticos, filtrado, FC, consignas, episodios y métodos de referencia. El grafo consultado no contiene nodos ni archivos, por lo que se utilizaron búsquedas y lectura de los archivos pertinentes. La revisión de código solo comprobó capacidades y límites existentes. No se ejecutaron notebooks, entrenamientos ni nuevas caracterizaciones de señal.

| Archivo o grupo revisado | Naturaleza | Clasificación | Tratamiento |
|---|---|---|---|
| [README principal](../../README.md), [ML](../../ml/README.md), [guía ML](../ml/README.md) | Vivos | Desactualizado y ambiguo | Actualizar estado y orientación futura. Latidos #85 congelados, ritmos como línea actual en preparación. |
| [Diferencias entre fuentes](../data/diferencias_datos_ecg_reales_kaggle_mitbih.md) | Vivo | Falta documentación | Añadir sintéticos como recurso distinto y separar procedencia de modo Replay. |
| [Dispositivo](../hardware/dispositivo_ecg.md) y [firmware](../../firmware/ecg-device/README.md) | Guías vivas con evidencia histórica | Correcto e incompleto | Mantener hardware, ADC y límites. Precisar el papel futuro de IA sin cambiar adquisición. |
| [Frontend](../../frontend/README.md) | Vivo con ensayos anteriores | Correcto e incompleto | Conservar estado real y ensayos. Añadir requisitos confirmados y limitaciones del estimador. |
| [Backend](../../backend/README.md) | Vivo | Desactualizado en su conclusión | Reconocer la validación física histórica de `session_016` sin convertirla en recepción garantizada o cadencia de 200 Hz. |
| [Contrato #94](issue_94_contrato_senal_procesamiento_inferencia.md) | Especificación fechada | Correcto e incompleto | Mantener revisión 1.0.0 y casos A01–A21. Añadir enlace fechado a esta adenda. |
| [Estimación R-R](estimacion_rr_pulso_experimental.md) | Base técnica fechada | Falta documentación | Añadir evolución de FC y las guardas que impiden cubrir los extremos requeridos. |
| [Visualización](visualizacion_web_ecg.md) | Requisitos iniciales de Sprint 04 | Correcto históricamente | Conservar origen del visor y enlazar alcance posterior, sin redefinir retrospectivamente Sprint 04. |
| [Comunicación](comunicacion_dispositivo_ecg.md), [formato MQTT](formato_muestras_ecg.md) | Vivos | Correcto, falta vínculo al nuevo alcance | Mantener transporte y payload implementados. Enlazar evolución de aplicación sin introducir campos nuevos en firmware. |
| [#92](../ml/issue_92_protocolo_ritmos_ecg.md), [#95](../ml/issue_95_candidatos_entorno_ritmos.md) | Entregables fechados de Sprint 07 | Correcto para la versión inicial | Preservar reglas, candidatos y presupuesto. La orientación posterior se recoge aquí y en el plan nuevo. |
| [#84](issue_84_tolerancia_latencia.md), [#93](issue_93_caracterizacion_ruido_discontinuidades.md), pruebas y cierres S1–S7 | Evidencias históricas | Correcto y mantener | No editar resultados, sesiones, métricas ni el pasado de las consignas. |
| [#85](../ml/issue_85_modelos_clasicos_ecg.md), protocolo de latidos, notebooks 01–08, configuraciones y particiones | Experimento congelado e historia | Correcto y mantener | Sin cambios. Sus clases N/S/V/F/Q no son clases de ritmo. |
| Manifiestos, partición `rhythm_protocol_v1.json`, auxiliares y tests científicos | Artefactos identificados | Correcto y mantener | No sobrescribir ni regenerar. No abrir nuevas señales o anotaciones de test. |
| `frontend/src/App.jsx`, `ecgCsv.js`, `ecgPulse.js`, `ecgStream.js`, `useEcgReplay.js`, backend y núcleo de adquisición | Implementación | Correcto como estado actual | Solo lectura. No hay clasificador de ritmos, adaptador WFDB o generador ECG de producción integrado. |
| Planificación y contexto post-S7 locales | Vivos, fuera de Git | Desactualizado | Actualizar futuro con el prompt corregido. No incorporar copias locales a Git. |
| Contextos locales anteriores, registro #96 y estructura C4/C5 de 1 de octubre | Históricos | Correcto para sus fechas | Conservarlos. Las declaraciones antiguas de redacción pendiente no son el estado actual. |
| Fuentes académicas de la memoria | Solo auditoría | Correcto en límites y parcialmente pendiente de evolución | Inventario de cambios futuros en H. No editar ni compilar. |

### Estado verificable de la aplicación

El frontend selecciona Directo o Replay CSV y calcula una estimación experimental de pulso. El backend recibe MQTT, guarda capturas y distribuye WebSocket. Ninguno ejecuta actualmente el clasificador de ritmos. El contrato #94 sigue siendo especificación, no una API ya implementada.

El parser actual conserva capturas, pero puede generar o ajustar tiempos para presentación y utiliza convenciones ADC/A0. El visor rotula la señal como ADC sin calibrar. Dibujar un CSV convertido desde MIT-BIH no acredita soporte correcto de MLII/mV, anotaciones y reloj a 360 Hz. Se necesita un adaptador explícito.

Las pruebas sintéticas existentes son fixtures técnicos. No satisfacen por sí solas la nueva tarea de generar ECG reproducible con parámetros, ritmos y procedencia documentados.

## C. Cambios documentales y trazabilidad

| Documento vivo | Cambio de esta revisión | Motivo post-tutoría |
|---|---|---|
| `README.md` | Estado y resumen fechado de objetivos nuevos, con enlaces a esta adenda y al plan S8. | Delimitar aplicación, fuentes, clases y trabajo pendiente. |
| `ml/README.md` | Binario v1 como punto de partida, auditoría de desarrollo y recursos sintéticos separados. | AFIB prioritaria, adicionales condicionados y presencia de propias en IA. |
| `docs/ml/README.md` | Latidos congelados frente a ritmos en preparación. Referencias publicadas y sintéticos pendientes de estudio. | Evitar confundir candidatos #95 con métodos publicados ya reproducidos. |
| `docs/data/diferencias_datos_ecg_reales_kaggle_mitbih.md` | Añadir origen sintético y distinguirlo de las dos fuentes principales de Replay. | Corrección expresa del papel de los sintéticos. |
| `docs/hardware/dispositivo_ecg.md` | Papel futuro de IA y compatibilización, conservando límites físicos. | Propias no quedan como gráfica aislada. |
| `frontend/README.md` | Requisitos futuros de Replay, filtro visual, FC, zonas y episodios, separados de funciones actuales. | Aclaraciones funcionales del tutor. |
| `backend/README.md` | Actualizar evidencia de captura física y describir integración futura sin elegir lugar de cómputo. | Coherencia de estado y futura IA. |
| `firmware/ecg-device/README.md` | Enlace fechado al nuevo alcance sin cambios de firmware. | La tutoría no justifica aumentar FIFO ni cambiar frecuencia. |
| Contrato #94, estimación R-R y visualización | Notas posteriores claramente fechadas, con enlace a la evolución documentada. | Preservar versiones originales y señalar obligaciones futuras. |
| Comunicación y formato de muestras | Enlace a evolución de aplicación, manteniendo payload real. | Separar transporte físico de fuentes de referencia y procesamiento. |
| [Plan Sprint 08](../sprint/planSprint08_post_tutoria.md) | Nueva propuesta acotada, dependencias, aceptación, esfuerzo y backlog. | Incorporar novedades sin comprometer todo el TFG en una semana. |
| `planificacionFinalTFG.md` y `contexto_post_sprint07_2026-10-05.md` locales | Actualización fechada y enlaces al plan y las decisiones. | Conservar una copia de trabajo coherente fuera del repositorio. |

Las actualizaciones no equivalen a haber implementado o validado esas funciones. La historia cerrada de #92–#97 continúa en [cierreSprint07.md](../sprint/cierreSprint07.md).

## D. Reglas que permanecen vigentes

- #85, modelos, métricas, configuración, notebooks y partición de latidos permanecen congelados.
- MIT-BIH Arrhythmia Database 1.0.0 es la fuente principal de ritmos. MLII se selecciona por nombre, con mV y reloj nominal de 360 Hz.
- La versión inicial N/AFIB conserva 44 registros y 43 grupos, semilla 42, 27/8/8 grupos y 28/8/8 registros. 201/202 permanecen juntos, sin concatenar señales ni relojes.
- La exposición exploratoria global de #86 se declara. Desde la asignación, el test permanece reservado y no se utiliza durante el desarrollo para seleccionar clases, ejemplos de demostración, ventanas, preparación, características, arquitecturas, hiperparámetros o modelos.
- Se mantienen ventanas puras, intervalos semiabiertos, desconocidos separados y exclusiones contabilizadas. Cinco y diez segundos son candidatas principales de desarrollo, treinta segundos secundaria.
- Los tres electrodos del dispositivo proporcionan un canal analógico A0, no tres derivaciones. Las capturas están en cuentas ADC, sin conversión clínicamente validada a mV y con derivación desconocida.
- Las capturas no tienen ground truth clínico independiente. Ausencia de anotación no significa ritmo normal. Una predicción propia sigue siendo experimental.
- Los 200 Hz son el objetivo programado. Las cadencias recibidas y las pérdidas documentadas no cambian. `session_016` sigue siendo la validación física histórica final de #84.
- FIFO512 sigue siendo referencia. Medir, localizar, justificar y comparar precede a una intervención de adquisición.
- Se conservan `.venv`, `.venv-ritmos`, snapshots y dependencias. Los límites de cómputo se medirán por arquitectura.

## E. Estudios y extensión técnica pendientes

### 1. Clases adicionales y reserva de test

N/AFIB es una salida válida del estudio. No se obliga a añadir clases sin soporte. Antes de la auditoría se fijarán criterios operativos de viabilidad por sujeto, registro, duración, episodios, ventanas y pérdida por calidad. Los mínimos no equivalen a potencia estadística.

La auditoría nueva solo utilizará registros de train/validation de la asignación persistida. Las tablas globales históricas que incluyen test no se reutilizan para aceptar o rechazar clases. `record_support` de v1 contiene N/AFIB y no resuelve por sí mismo el soporte de ritmos adicionales. Los registros excluidos 107/232 no se incorporan ni reciben una partición automáticamente.

Primero se decide con desarrollo. Si se justifica ampliar, se documentan mapping y revisión distinta del protocolo, manteniendo v1 y sin regenerar silenciosamente la asignación. El soporte de test se reportará durante la evaluación final con reglas congeladas, sin usarlo para seleccionar clases o compensar sujetos. Una clase sin soporte reservado tendrá evaluación limitada o no estimable, sin rediseño posterior basado en test.

### 2. Replay, Directo y dominios

```mermaid
flowchart TD
    A[MIT-BIH real anotado] --> B[Adaptador de referencia para Replay]
    C[Captura guardada del dispositivo] --> D[Adaptador de captura para Replay]
    E[Persona y ecg-device en Directo] --> F[Adaptador de adquisición]
    B --> G[RAW, identidad, tiempo, unidades y continuidad]
    D --> G
    F --> G
    G --> H[Preparación del modelo y ventanas]
    H --> I[Modelo compatible y predicción temporal]
    G --> J[Vista RAW o filtro visual]
    I --> K[Resultados y futuros episodios estimados]
    A -. Anotaciones fuera del predictor .-> L[Comparación esperado y predicho]
    I --> L
    S[ECG sintético: generación reproducible] --> T[Pruebas y experimento de entrenamiento o augmentación justificado]
```

Replay sintético se podrá añadir si aporta utilidad, sin convertirse en criterio obligatorio para cerrar el Replay principal. El esquema de desarrollo con MIT-BIH y sintéticos no ordena concatenarlos directamente ni autoriza usar etiquetas como entradas del predictor.

La adaptación de fuente conserva canal, unidades, reloj, origen, índices y estado de continuidad. Debe partir de tiempos originales, no de tiempos corregidos para dibujo. El consumidor analítico es independiente del canvas, zoom, velocidad y tamaño de lote.

El contrato v1 ya contempla `annotated_reference`, `capture_replay` y `live`, además de anotaciones y resultados por intervalos. Esa base sirve para las dos fuentes principales. Si los sintéticos necesitan posteriormente recorrer el mismo contrato, se versionará su procedencia de forma explícita, sin fingir que proceden de A0 o de un registro clínico MIT-BIH.

La señal propia deberá participar mediante un estudio explícito de compatibilidad y comparación de dominio y, cuando sea justificable, inferencia o adaptación. Un modelo MLII/mV no acepta ADC por compartir nombres de campos. `incompatible_input` es un estado transitorio correcto, no el cumplimiento final de la tarea de estudiar señal propia e IA. La adaptación supervisada requeriría etiquetas defendibles, actualmente ausentes.

### 3. Generación sintética

La tarea específica de S8 revisará métodos y fijará una finalidad inicial. No se elige aquí generador, ritmo sintético o proporción de augmentación. El manifiesto futuro deberá identificar método y versión, parámetros, semillas, unidad, frecuencia, duración, episodios simulados, etiquetas y origen de plantillas o datos de ajuste.

Las etiquetas por construcción describen el escenario simulado, no una verdad clínica. Se comprobará que el método permite representar el fenómeno declarado. Una variación arbitraria de frecuencia no se etiquetará automáticamente como AFIB.

Si se usan datos o plantillas reales, el generador se ajustará únicamente con train autorizado y todos los derivados heredarán el grupo de origen. Un generador no accede a validation/test para aprender ruido, forma o distribución. Semillas diferentes no garantizan independencia si comparten plantilla o fuente. No se cuentan sujetos sintéticos como nuevos sujetos clínicos independientes.

El uso de sintéticos en entrenamiento se comparará con una referencia sin sintéticos sobre la misma validación real, dentro del presupuesto y después de fijar la receta. No se sustituye test real por test sintético ni se afirma mejora antes de medirla.

### 4. Filtrado y preparación del predictor

El filtro visual de reducción de ruido es requisito confirmado. La elección de método y parámetros sigue pendiente. OFF muestra RAW sin sobrescribirlo. ON muestra el producto filtrado y su receta identificada, conservando tiempo y correspondencia con el original. Si todavía no existe un producto válido, debe mostrarse indisponibilidad, no RAW rotulado como filtrado.

La rama visual y el preprocesamiento del modelo pueden compartir operaciones justificadas, pero tienen referencias separadas. El botón cambia la vista, no los parámetros, el entrenamiento ni las entradas científicas del predictor. Los huecos no se corrigen mediante filtrado. La componente cercana a 50 Hz de #93 tampoco elige automáticamente un filtro para MIT-BIH.

### 5. FC, zonas y consignas extremas

HF > 200 y LF < 25 son consignas sobre frecuencia cardíaca en lpm comunicadas por el tutor. No son bandas LF/HF de HRV ni criterios clínicos universales. La igualdad a 200 o 25 no satisface esas desigualdades estrictas.

El [estimador actual](../../frontend/src/lib/ecgPulse.js) exige R-R aceptados entre 300 y 2200 ms y separación mínima de picos de 300 ms. Esas guardas impiden emitir estimaciones de más de 200 lpm o menos de 25 lpm. La implementación futura debe estudiar detección, duración de contexto, calidad, antigüedad y cobertura. No basta cambiar constantes o colorear un valor que el estimador nunca puede producir. Una estimación ausente no se convierte en cero ni dispara LF.

Los cinco niveles visuales porcentuales se distinguen de los dos extremos absolutos. La obtención de FC máxima, fronteras compartidas y comportamiento fuera de las zonas siguen pendientes. Mientras falte la referencia, no se inventa fórmula o porcentaje. Se probarán estados de referencia ausente, estimación no disponible y datos antiguos antes de presentar niveles.

### 6. Predicción por ventanas y episodios

El contrato conserva intervalos de anotación, soporte de ventanas e intervalos de predicción. Esto permite alineación temporal, pero no implementa todavía un detector de episodios ni demuestra precisión de inicio/final.

El estudio futuro definirá cadencia de decisión, agregación, persistencia, cierre, incertidumbre temporal y tratamiento de transiciones, gaps y abstenciones. Cada episodio estimado deberá conservar clase, inicio, final, duración y referencia a las ventanas que lo sustentan. No se unirá una alteración a través de pérdidas o cambios de fuente.

La evaluación de ventanas puras se conserva. El estudio de episodios añade un recorrido continuo que mantiene transiciones y ritmos ajenos. Macro-F1 del benchmark puro no demuestra localización. Antes de evaluar episodios se fijarán reglas y métricas temporales en desarrollo, incluyendo errores de límites, retardo, falsas alarmas y cobertura según el diseño justificado. No se decide aquí la visualización final.

### 7. Métodos existentes, propuesta propia y presupuesto

Las referencias parciales de #95 y sus siete candidatos son antecedentes. No equivalen a haber elegido y reproducido los uno o dos métodos publicados solicitados. S8 revisará fuentes primarias, tarea, datos, entradas, código, licencia, requisitos y posibilidad de reproducción. Se distinguirá reproducción de adaptación cuando el método no pueda trasladarse literalmente.

La comparación compartirá clases, sujetos, ventanas objetivo, información disponible y métricas cuando proceda. Se documentarán diferencias necesarias, cobertura y coste de preparación. Un método con QRS automático requiere validarlo antes de utilizar RR. Los picos anotados no son entradas privilegiadas del predictor.

La aportación propia puede residir en preparación, calidad, representación, modelo o decisión temporal y deberá identificarse mediante comparaciones controladas. No se exige superioridad ni inventar una arquitectura nueva.

Los límites de #95 siguen como presupuesto global: 36 ajustes pre-freeze, 11 smoke y dos configuraciones QRS. Métodos publicados y experimentos con sintéticos deben caber por reasignación explícita o exigir una revisión previa del presupuesto. No hay cupos adicionales automáticos por la tutoría o por sprint.

## F. Sprint 08 y trabajo posterior

La [propuesta revisada](../sprint/planSprint08_post_tutoria.md) divide el trabajo en ocho issues acotadas, con gates, tareas, aceptación y esfuerzo. Son códigos locales propuestos, no issues creadas en GitHub.

Sprint 08 prioriza datos de desarrollo y diseños verificables. La comparación completa de clásicos, Deep Learning y Transformers pasa a S9. También pasan a S9 la implementación del generador elegido y la integración principal de Replay y filtro visual. La evaluación de uso sintético, adaptación de dominio y episodios se acota con evidencia en S9–S10. Freeze y test siguen en S10, condicionados a los gates.

El periodo nominal S8 sigue siendo 5–11 de octubre. Esta actualización se realiza el día 7 y no supone que queden siete días completos. El esfuerzo estimado requiere revisar capacidad antes de comprometer todos los entregables. No se cambia automáticamente el calendario, no se inicia programación y no se crean elementos remotos.

## G. Riesgos metodológicos

- Elegir clases o demostraciones con test reservado contaminaría la evaluación, incluso si #86 ya exploró el corpus.
- Ampliar clases sin distinguir revisión del protocolo o mover sujetos para obtener soporte ocultaría cambios del experimento.
- Usar datos de test para generar sintéticos, separar derivados por fila o contar semillas como pacientes introduciría fuga o falsa independencia.
- Tratar anotaciones, pureza, identificadores o picos ideales como entradas del modelo introduciría información no disponible en uso real.
- Convertir ADC a mV sin calibración o asumir transferencia por compartir pipeline ocultaría incompatibilidad de dominio.
- Inferir normalidad de una captura sin etiquetas, llamar diagnóstico a una predicción o interpretar etiquetas sintéticas como ground truth clínico sería una sobreafirmación.
- Cambiar la receta del predictor con el botón de filtrado invalidaría la comparación entre entrenamiento y aplicación.
- Presentar precisión temporal de episodios o alertas extremas sin evaluar el recorrido correspondiente excedería la evidencia actual.
- Añadir métodos, generadores y modelos sin cupos ni costes haría inviable el calendario. Los requisitos finales se distribuyen, no se declaran completados con un estudio documental.

## H. Cambios futuros sugeridos para la memoria

**Solo informe.** Base local: `/home/jorgegmen/Documentos/TFG_JorgeLopezGomez`. Las secciones actuales describen hechos previos a la tutoría y no se actualizan ahora. Las fuentes académicas no presentan siempre el binario como inamovible ni las capturas exclusivamente como una gráfica: ya contemplan inferencia futura y límites correctos.

| Archivo y sección | Idea actual afectada | Motivo y prioridad | Evidencia necesaria antes de editar |
|---|---|---|---|
| `chapters/02-estado-del-arte.tex`, 2.2.2 | Uso propio limitado al estudio técnico, junto a futura aplicación de modelos. | Matizar presencia científica e integración IA. Alta. | Papel de comparación, compatibilización o adaptación definido y resultados técnicos. |
| `chapters/04-datos-preprocesamiento.tex`, 4.1 | Kaggle, MIT-BIH y capturas como fuentes descritas. | Añadir origen sintético sin convertirlo en fuente Replay obligatoria. Alta. | Generador reproducible y finalidad, etiquetas y procedencia verificadas. |
| Mismo archivo, 4.1 y 4.3.1–4.3.2 | N/AFIB, cohorte 44/43 y exclusiones de v1. | Explicar eventual revisión de alcance. Alta. | Auditoría solo en desarrollo, decisión y protocolo versionado con cifras verificadas. |
| Mismo archivo, 4.4.1 | Benchmark puro que no mide detección de transiciones. | Conservar benchmark y añadir evaluación temporal distinta. Alta. | Recorrido continuo, política de episodios y evaluación temporal definidos y medidos. |
| Mismo archivo, 4.4.2 | Receta científica de preparación todavía pendiente. | Separarla del filtro visual obligatorio. Alta. | Recetas y OFF/ON implementados, parámetros justificados y RAW íntegro. |
| Mismo archivo, 4.1 y 4.5.2 | Capturas sin etiquetas para entrenamiento/métricas, con futura inferencia. | Correcto y mantener. Actualizar solo el papel realmente implementado. Alta. | Perfil propio justificado y pruebas. Etiquetas independientes si se planteara entrenamiento supervisado. |
| `misc/resumen.tex`, Resumen y Abstract | Fuentes y plataforma descritas antes de las novedades. | Incorporar generación y Replay de referencia/capturas cuando existan. Media. | Implementación y demostración reproducible. Actualización conjunta en ambos idiomas. |
| `tables/01-tabla_objetivos_tfg.tex`, OE2 | Objetivo técnico de datos propios. | Precisar contribución de IA sin prometer validación clínica. Media. | Diseño defendible y evidencia de realización. |
| `chapters/05-modelado-entrenamiento.tex` | Archivo provisional con contenido de conclusiones y `blindtext`. | Redactar métodos existentes, propuesta y experimentos reales. Alta. | Selección bibliográfica, configuraciones y ejecuciones verificadas. |
| Futuros capítulos 6–7, sin contenido desarrollado equivalente | Aplicación, FC/zonas, Replay y episodios. | Documentar implementación y resultados cuando existan. Media. | Adaptadores, referencia FC máxima, evaluación del estimador, episodios y costes. |
| `chapters/03-metodologia.tex` y `tables/03-tabla_planificacion_tfg.tex` | Plan inicial y tableros históricos. | Relatar ajuste post-tutoría conservando la historia. Baja. | Sprint 08 ejecutado y cierre con esfuerzo y desviaciones reales. |

Se mantienen como correctas: ausencia de IDs fiables en Kaggle, exposición histórica del test, reserva de ritmos desde la asignación, agrupación 201/202, diferencia entre N de latido y N de ritmo, desconocidos no normales, tres electrodos/un A0, ADC sin calibración, derivación desconocida, falta de ground truth y pérdidas residuales. Ninguna se elimina por el nuevo objetivo funcional.

## I. Validación y alcance de esta revisión

Los cambios se limitan a documentos técnicos vivos, notas posteriores y planificación. Se han comprobado los siguientes puntos:

| Comprobación | Resultado |
|---|---|
| Alcance del repositorio | 13 documentos existentes modificados y dos Markdown nuevos. Ningún cambio preparado en el índice de Git. |
| Integridad de los archivos restantes | Los 132 archivos versionados restantes mantienen sus hashes anteriores, incluidos código, tests, notebooks, particiones y evidencias cerradas. |
| Memoria académica | Los 43 archivos del inventario local conservan sus hashes. Sin edición ni compilación. |
| Planificación local | Dos documentos vivos actualizados fuera de Git. La sección histórica de Sprint 07 permanece idéntica y los cuatro documentos locales históricos revisados no cambian. |
| Contrato de septiembre | El cuerpo original 1.0.0 permanece idéntico, precedido únicamente por una nota posterior. |
| Enlaces y Markdown | 44 enlaces locales nuevos del repositorio y 29 de las copias de planificación comprobados, sin destinos ausentes. Bloques de código cerrados y UTF-8 conservado. |
| Whitespace | `git diff --check` correcto, también revisados por separado los dos archivos nuevos. |
| Privacidad y artefactos | Solo cambios de texto documental. Sin nuevos datos de señal, modelos, entornos, binarios ni credenciales detectadas en las adiciones revisadas. |

No se ejecutan nuevos entrenamientos, métricas ni tests de componentes sin cambios. Las cifras y pruebas anteriores se citan como evidencia histórica, no como ejecuciones de esta revisión. Las dos copias vivas de planificación permanecen fuera de Git.

No se realizan commit, push, PR, instalaciones, modificaciones remotas, compilación de memoria ni programación del Sprint 08 en esta ejecución.
