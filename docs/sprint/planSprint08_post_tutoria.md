# Sprint 08 — Preparación experimental de ritmos tras la tutoría

**Propuesta revisada:** 7 de octubre de 2026. **Contexto:** tutoría del 6 de octubre y [adenda técnica](../architecture/decisiones_post_tutoria_2026-10-06.md). Sprint 07 permanece cerrado.

## Milestone propuesto

**Título:** Sprint 08 - Dataset de ritmos, preparación y diseño experimental post-tutoría.

**Periodo nominal:** 5–11 de octubre de 2026. La revisión comienza el día 7. Las fechas son objetivos, no una semana completa todavía disponible ni un compromiso de todos los entregables.

**Objetivo:** construir un dataset de desarrollo verificable, resolver el alcance con AFIB prioritaria y preparar procesamiento, referencias publicadas, generación sintética y arquitectura de Replay de MIT-BIH/capturas. Obtener primeras referencias clásicas solo después de validar sus entradas. Conservar test reservado y #85 congelado.

**Fuera de alcance:** comparación completa de DL/Transformers, integración completa de IA/Replay/zonas, evaluación final de test, augmentación no justificada, generador complejo, rediseño de adquisición y cualquier modificación de la memoria en esta fase.

**Cierre:** hay evidencias de dataset/cobertura/receta, decisión documentada sobre clases, diseños y tareas posteriores identificados. Si falla un gate esencial, se registra un cierre parcial y no se habilita entrenamiento extensivo. Un diseño no se presenta como funcionalidad implementada.

## Capacidad y orden de ejecución

Las estimaciones de las ocho issues suman **28–38 horas**, más **3–4 horas de margen**, sin incluir redacción académica. Son estimaciones de alcance para una semana con dedicación alta, no horas reales ni capacidad confirmada. No se promete completar 31–42 horas entre el 7 y el 11. Al iniciar, registrar disponibilidad y comprometer primero S8-01/S8-02/S8-03/S8-08. Si no cabe el resto, pasar estudios o prototipos pendientes a S9 de forma explícita, sin dar sus objetivos por logrados ni comprimir todas las novedades.

1. Verificar identidad y asignación. S8-01 fija criterios de auditoría y revisa anotaciones de desarrollo.
2. S8-02 construye el mínimo v1 N/AFIB sin esperar una eventual ampliación. S8-03 aporta la preparación inicial sin filtrado adicional.
3. Con el mínimo y su calidad, cerrar S8-01: mantener N/AFIB o documentar una revisión justificada. No consultar test para elegir.
4. Aplicar la revisión elegida, resolver 5/10 s con los dos RF-G2 acotados y fijar receta antes de ampliar familias.
5. S8-08 obtiene Dummy y la primera referencia clásica válida y documenta el cierre.

S8-04 y S8-05 pueden investigar literatura en paralelo. S8-06 puede diseñar adaptadores y casos con fixtures. S8-07 es independiente del dataset MIT-BIH. No hay dependencia circular: S8-01 aporta criterios al mínimo de S8-02 y cierra su dictamen después de comprobar cobertura, no bloquea la primera construcción v1.

Los códigos siguientes son propuestas locales, no números de GitHub. Antes de crear elementos, comprobar manualmente los que ya existan y adaptar sus títulos y dependencias para no duplicarlos. Esta revisión no crea ni modifica elementos remotos.

## S8-01 — Auditar el alcance de ritmos sobre desarrollo y documentar el protocolo

**Objetivo:** confirmar AFIB como prioridad y decidir si hasta dos clases adicionales son defendibles.

**Tareas**

- [ ] Verificar manifiesto y asignación v1 sin regenerarlos. Fijar y justificar criterios de soporte antes de medir alternativas.
- [ ] Auditar únicamente anotaciones y señales autorizadas de train/validation: registros, grupos, duración, episodios, ventanas y pérdida por calidad. No usar tablas globales históricas con test para seleccionar clases.
- [ ] Utilizar la construcción mínima de S8-02 para cerrar el soporte efectivo. No contar ventanas o sintéticos como sujetos independientes.
- [ ] Documentar clases aceptadas/descartadas y motivos. Mantener N/AFIB si no hay evidencia suficiente para ampliar.
- [ ] Si se amplía, identificar nueva revisión, mapping y reglas sin sobrescribir v1 o asignar automáticamente registros excluidos. Definir cómo se reportará test después del freeze, sin usar su soporte para seleccionar.

**Aceptación / Definition of Done**

- Tabla de desarrollo identificada por procedencia, criterios predeclarados y dictamen trazable.
- Alcance principal cerrado para construir el dataset de comparación. No se afirma una clase viable por sus cifras globales o por aparecer en MIT-BIH.
- Split y 201/202 intactos. No hay inspección nueva de test, ni etiquetas ajenas convertidas en N.
- Un dictamen inconcluso declara el bloqueo y no habilita un multiclase provisional como resultado final.

**Dependencias:** #92 y construcción mínima/cobertura de S8-02 para cerrar el dictamen. **Evidencia:** informe y revisión del protocolo cuando proceda. **Tipo:** Task. **Etiqueta:** documentation. **Prioridad:** P0. **Esfuerzo:** 4–5 h.

## S8-02 — Construir el dataset de desarrollo y conservar ventanas e intervalos

**Objetivo:** materializar train/validation con trazabilidad y soporte temporal, sin tocar test.

**Tareas**

- [ ] Construir primero el mínimo v1 N/AFIB con MLII por nombre, mV, 360 Hz, anotaciones RHYTHM e intervalos semiabiertos. Todos los derivados heredan grupo y split.
- [ ] Mantener registros/relojes separados, origen de rejilla 0, ventanas completas y pureza 100 %. Guardar transiciones, desconocidos y ritmos ajenos para el futuro recorrido continuo, fuera de la métrica pura.
- [ ] Registrar intervalos de referencia y por ventana: registro, grupo, tiempo, clase, calidad, preparación y motivo de exclusión. Identificar artefactos locales con hashes.
- [ ] Cerrar alcance con S8-01 y adaptar solo lo que justifique la revisión documentada. Antes de comparar, comprobar los mínimos AFIB de desarrollo de #92/#95 y criterios adicionales si los hubiera.
- [ ] Comparar 5/10 s sobre instantes y validez comunes con dos RF-G2 ligeros y preparación inicial, contabilizados en el cupo de #95. Si cambia el problema, documentar la adaptación experimental antes del ajuste.
- [ ] Mantener 30 s como estudio secundario sin nuevo ranking. No convertir el estudio de duración en búsqueda exhaustiva ni ejecutar solapamiento opcional sin receta fijada y cupo.

**Aceptación / Definition of Done**

- Notebook explicado en español, construcción reproducible y datos locales identificados. Tests pertinentes de grupos, etiquetas, límites, reloj y exclusiones correctos.
- Cobertura efectiva por sujeto/clase y decisión 5/10 justificadas. Intervalos y exclusiones conservados, sin concatenar fuentes.
- Test intacto y dataset principal coherente con el dictamen de S8-01. Si falta soporte, no se amplía entrenamiento ni se mueven sujetos.

**Dependencias:** #92, criterios iniciales de S8-01 y preparación inicial de S8-03. **Evidencia:** notebook, manifiestos/índices, informe temporal y tests. **Tipo:** Task. **Etiqueta:** enhancement. **Prioridad:** P0. **Esfuerzo:** 6–8 h.

## S8-03 — Preparar perfiles y estudiar el filtro visual sin alterar la receta del modelo

**Objetivo:** obtener una preparación científica inicial comprobable y acotar la reducción de ruido visible.

**Tareas**

- [ ] Proporcionar al dataset mínimo una referencia MIT-BIH sin filtrado adicional. Si se estudian alternativas, mantener hasta tres preparaciones totales y el cupo compartido de #95.
- [ ] Separar perfil MLII/mV y estudio ADC propio. Elegir filtros/parámetros con evidencia de desarrollo, sin asumir un notch por la componente observada en #93.
- [ ] Conservar RAW y documentar frecuencia, soporte temporal, correspondencia, estado, warm-up y reinicio ante gaps. Ajustes aprendidos solo en train autorizado.
- [ ] Definir y probar la separación RAW/FILTERED visual frente a `model_preprocessing_ref`. No usar futuro exterior a la ventana ni rellenar pérdidas.
- [ ] Fijar receta de la comparación o declarar bloqueo concreto. Dejar integración completa del botón y evaluación avanzada del filtro para S9 si exceden la capacidad.

**Aceptación / Definition of Done**

- Receta inicial identificada y pruebas pertinentes de estado/fragmentación/gaps. RAW permanece intacto.
- Informe acotado de filtro visual, candidato o decisión de investigación pendiente, con criterios para continuar. No declarar OFF/ON implementado si solo se especificó.
- El gate de preparación científica se resuelve antes de ampliar modelos. La función visual sigue requerida aunque el filtro concreto no esté elegido.

**Dependencias:** #93/#94/#95 y mínimo válido de S8-02 para decisiones de desarrollo. Puede comenzar con la referencia sin filtro. **Evidencia:** configuración, módulos mínimos, tests e informe. **Tipo:** Task. **Etiqueta:** enhancement. **Prioridad:** P0. **Esfuerzo:** 4–6 h.

## S8-04 — Seleccionar uno o dos métodos publicados y definir la comparación propia

**Objetivo:** disponer de referencias reproducibles pertinentes al problema, distintas de una mera lista de arquitecturas.

**Tareas**

- [ ] Revisar fuentes primarias y disponibilidad de código: tarea, clases, datos, entradas, anotaciones necesarias, licencia, recursos y reproducción.
- [ ] Seleccionar y justificar uno o dos métodos existentes. Distinguir reproducción fiel de adaptación a MIT-BIH y del uso de una arquitectura como candidato.
- [ ] Definir qué aporta la propuesta propia y la comparación o ablación que lo comprobará. No exigir superioridad.
- [ ] Fijar condiciones comparables, cobertura, coste y ajustes. Si exige RR, incluir gate de QRS automático antes de usarlo.
- [ ] Reasignar explícitamente cupos dentro de #95 o proponer revisión antes de entrenar. No ejecutar ahora una reproducción extensa.

**Aceptación / Definition of Done**

- Fichas de uno o dos métodos seleccionados con fuentes, límites, dependencias y procedimiento de reproducción/adaptación.
- Diseño de comparación propio, presupuesto y condiciones comunes documentados. Si no hay método reproducible, registrar el bloqueo en vez de dar por seleccionado uno por su nombre.

**Dependencias:** #95 y alcance confirmado por S8-01 para cerrar la selección. Investigación paralela. **Evidencia:** revisión breve y plan experimental. **Tipo:** Task. **Etiqueta:** documentation. **Prioridad:** P1. **Esfuerzo:** 3–4 h.

## S8-05 — Investigar la generación ECG sintética y fijar su uso y reproducibilidad

**Objetivo:** preparar una tarea de generación defendible y separada del Replay principal.

**Tareas**

- [ ] Revisar métodos y seleccionar una estrategia inicial con límites explícitos, ritmos representables y parámetros controlables. No etiquetar como AFIB una variación arbitraria de frecuencia.
- [ ] Definir manifiesto: método/versión, unidad, frecuencia, duración, semillas, parámetros, episodios, etiquetas por construcción y origen de plantillas.
- [ ] Elegir un uso inicial acotado, por ejemplo pruebas o experimentación. Entrenamiento/augmentación exigen protocolo y comparación con referencia sin sintéticos.
- [ ] Establecer aislamiento por origen: ajuste/plantillas solo train, derivados heredan grupo, sin aprendizaje de validation/test. Semillas distintas no crean pacientes independientes.
- [ ] Preparar una prueba pequeña solo si el método ya está justificado y cabe en capacidad. La implementación reproducible del generador queda como compromiso S9.

**Aceptación / Definition of Done**

- Estrategia, finalidad inicial, esquema de procedencia y reglas de separación documentados, o bloqueo de selección justificado.
- Plan verificable de generación y validación para S9. Un fixture técnico existente no se presenta como cumplimiento del generador solicitado.
- Replay sintético explícitamente opcional. No se afirma mejora del modelo ni se sustituye MIT-BIH real.

**Dependencias:** alcance de S8-01 para ritmos objetivo. Investigación paralela. **Evidencia:** ficha de método, protocolo de generación y, solo si procede, prueba pequeña. **Tipo:** Task. **Etiqueta:** documentation. **Prioridad:** P1. **Esfuerzo:** 2–3 h.

## S8-06 — Diseñar Replay de referencia y capturas, FC y localización temporal

**Objetivo:** cerrar interfaces y casos de aceptación de la aplicación futura sin implementar toda la web.

**Tareas**

- [ ] Especificar adaptadores para las dos fuentes principales de Replay y Directo físico, con identidad, unidades, reloj y continuidad originales. No rotular MIT-BIH como ADC.
- [ ] Separar anotaciones de X y alinear esperado/predicho por fuente e intervalo. El Replay de desarrollo no carga test reservado.
- [ ] Definir consumidores independientes del canvas y casos de pausa, seek, velocidad, lote, cambio de fuente y gaps. Avanzar con fixtures identificados.
- [ ] Definir el estudio de compatibilidad propia e IA y su aceptación futura. No finalizarlo con una gráfica o con `incompatible_input` sin estudiar el perfil.
- [ ] Especificar inicio/final/duración/clase de episodios estimados y las decisiones pendientes de agrupación y evaluación. Mantener transiciones para estudiar el recorrido continuo.
- [ ] Registrar requisitos de FC y zonas: HF > 200, LF < 25 lpm, FC máxima pendiente y FN no aclarado. Auditar las guardas actuales del estimador antes de asumir que cubre extremos. No elegir fórmula, colores o diseño final por intuición.

**Aceptación / Definition of Done**

- Matriz de interfaces y casos comprobables con procedencia y estados, vinculada a #94 y la adenda. Se distinguen especificaciones y casos realmente probados.
- RAW/FILTERED visual y receta IA separados. Dos fuentes Replay principales, sintéticos de desarrollo separados.
- Pendientes de FC máxima, evaluación del estimador, perfil propio y episodios tienen procedimiento y tarea posterior, sin promesas clínicas.

**Dependencias:** #94 y perfiles de S8-03. Puede diseñarse con fixtures en paralelo. **Evidencia:** contrato/adaptadores diseñados y casos de aceptación. **Tipo:** Task. **Etiqueta:** documentation. **Prioridad:** P1. **Esfuerzo:** 2–3 h.

## S8-07 — Instrumentar y diagnosticar las esperas de adquisición

**Objetivo:** localizar discontinuidades antes de elegir una intervención.

**Tareas**

- [ ] Instrumentar las fases de espera, cola, descartes, antigüedad, publicación y memoria siguiendo #93. Registrar compilación y condiciones.
- [ ] Comparar control e instrumentado con repeticiones equivalentes. Conservar FIFO512 y comprobar el efecto instrumental.
- [ ] Distinguir lo localizado de lo indeterminado y proponer una intervención acotada si hay evidencia.
- [ ] No aumentar FIFO ni cambiar concurrencia, frecuencia, RTOS, hardware o publicación por iniciativa. La mejora y comparación física antes/después se programan después del diagnóstico.

**Aceptación / Definition of Done**

- Informe con registros privados identificados, condiciones, fases observadas y limitaciones, sin recalificar `session_016` como ensayo nuevo.
- Temporización y contadores coherentes o discrepancia explícita. Instrumentación validada con pruebas/compilación y control físico pertinentes.
- Un diagnóstico inconcluso se registra como resultado limitado y mantiene pendiente la localización, sin declarar solucionada la adquisición. No se promete pérdida cero o 200 Hz efectivos.

**Dependencias:** #93. Independiente de MIT-BIH. **Evidencia:** instrumentación, pruebas e informe físico. **Tipo:** Task. **Etiqueta:** enhancement. **Prioridad:** P1. **Esfuerzo:** 3–4 h.

## S8-08 — Obtener primeras referencias clásicas y cerrar técnicamente el sprint

**Objetivo:** comprobar el recorrido experimental y consolidar gates y backlog con evidencia real.

**Tareas**

- [ ] Verificar alcance, dataset, cobertura y receta de S8-01/S8-02/S8-03. Ejecutar Dummy una vez con la configuración fijada y una referencia RF-G2 válida.
- [ ] Reutilizar el RF del estudio temporal solo si datos, población, receta, representación y configuración coinciden. Cualquier ajuste distinto consume su cupo, sin duplicaciones ocultas.
- [ ] Reportar macro-F1, balanced accuracy, métricas por clase, confusión, cobertura, fallos y coste. No usar test ni entrenar redes en esta issue.
- [ ] Registrar horas reales, cupos, evidencias de las demás issues, bloqueos y tareas trasladadas a S9/S10. No marcar estudios como implementación terminada.
- [ ] Revisar secretos/datos/artefactos, pruebas de componentes modificados, instrucciones y whitespace. Preparar `cierreSprint08.md` y resumen de tutoría.
- [ ] Registrar cambios futuros de memoria sin editar LaTeX, bibliografía, resumen, anexos u Overleaf.

**Aceptación / Definition of Done**

- Referencias iniciales y coste reproducibles o gate bloqueado expresamente. La configuración y artefactos locales tienen identidad.
- Cierre técnico con enlaces, horas reales, presupuesto y desviaciones. Test y #85 intactos.
- Si no se supera cobertura/receta, el cierre no habilita ampliación de arquitecturas. Las demás funcionalidades conservan sus tareas pendientes.

**Dependencias:** gates de S8-01/S8-02/S8-03 y evidencias del resto para el cierre. **Evidencia:** notebook, configuraciones, métricas de desarrollo y cierre. **Tipo:** Task. **Etiqueta:** enhancement. **Prioridad:** P0. **Esfuerzo:** 4–5 h.

## Reubicación de las seis propuestas anteriores

| Propuesta anterior | Propuesta revisada |
|---|---|
| S8-01 dataset | S8-01 alcance + S8-02 dataset. Separación de aceptación, sin duplicar trabajo. |
| S8-02 procesamiento | S8-03, manteniendo referencia inicial y estudio acotado. |
| S8-03 adquisición | S8-07 diagnóstico. Intervención posterior solo con evidencia. |
| S8-04 clásicos/QRS/red compacta | S8-04 literatura + S8-08 Dummy/RF. Ampliación clásica, QRS condicionado y DL pasan a S9. |
| S8-05 Replay completo | S8-06 diseño e interfaces. Integración completa pasa a S9. S8-05 sintéticos es una tarea propia de investigación. |
| S8-06 memoria/cierre | S8-08 cierre técnico. Memoria solo inventario futuro en esta fase. |

## Backlog de Sprint 09 y Sprint 10

| Línea | Sprint 09 | Sprint 10 |
|---|---|---|
| Modelos | Ampliar clásicos, validar QRS si se usan RR y comparar DL/Transformers dentro del presupuesto. Reproducir/adaptar referencias seleccionadas. | Refinar finalistas y comparar aportación propia. Freeze y evaluación final de hasta dos configuraciones, sin nueva selección por test. |
| Sintéticos | Implementar generador y validar representaciones/episodios. Pruebas controladas identificadas. | Evaluar entrenamiento/augmentación si justificado, con ablación sobre validación real antes del freeze. No obligar a integrarlos en Replay. |
| Aplicación | Implementar Replay MIT-BIH/capturas, filtro visual y primera inferencia en perfil compatible. Revisar estimador FC y referencia de zonas. | Integrar candidato seleccionado, niveles y consignas técnicamente justificadas. Estudiar/medir episodios cuando el recorrido temporal esté validado. |
| Señal propia | Comparar dominios y justificar perfil/adaptación, sin inventar ground truth. | Demostrar inferencia experimental compatible y límites medidos. No confundir funcionamiento técnico con validación clínica. |
| Adquisición | Ensayar una intervención acotada después del diagnóstico y medir antes/después. | Consolidar resultados y límites, conservando RAW y ensayos históricos. |
| Memoria | Actualización posterior y controlada cuando existan hechos comprobados y se abra esa tarea. | Método, resultados e integración respaldados por evidencia. Sin edición académica en esta revisión. |

Sprint 11 conserva validación global y cierre técnico como objetivo. La meta 26 de octubre–1 de noviembre se mantiene revisable: las novedades consumen capacidad y no se asegura llegar por utilizar IA. No se desplazan fechas ni se abren milestones automáticamente.
