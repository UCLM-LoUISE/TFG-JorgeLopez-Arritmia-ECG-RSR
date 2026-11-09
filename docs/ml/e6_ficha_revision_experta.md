# E6 · Ficha propuesta para revisión experta

Fecha de la plantilla: 09/11/2026. Versión: `e6_revision_experta/0.1.0`.
Estado: **PENDIENTE DE REVISIÓN. Plantilla sin respuestas del experto.**
Persona prevista: Carlos; responsable y alcance reales se rellenarán al
efectuarse la revisión. No existe aprobación implícita de esta rúbrica.

## Identidad inmutable de la ficha

| Campo | Valor que debe completarse desde evidencia |
| --- | --- |
| ID de ficha / versión / fecha | Pendiente |
| Procedencia | Resultado real archivado o ejemplo artificial; no mezclarlos |
| Dataset y versión / fuente | Pendiente |
| Registro / participante / split | Pendiente; test reservado prohibido |
| Canal / derivación / unidades / frecuencia o reloj | Pendiente |
| Inicio y final originales `[inicio,fin)` / duración / cadencia | Pendiente |
| Hash del recibo / modelo / checkpoints / tensor | Pendiente |
| Preparación y su hash / regla de decisión y hash | Pendiente |
| Referencia anotada y fuente | Pendiente; ocultar en primera pasada |
| Resultado archivado y scores por miembro | Pendiente; ocultar en primera pasada |
| Método explicativo / versión / objetivo / baseline | **No calculado** en las fichas E5-A |
| Controles técnicos / informe / estado | **No calculados** en las fichas E5-A |
| Disponibilidad de mediciones fisiológicas | **No disponible**, salvo evidencia vinculada explícita |
| Estado de revisión experta | **Pendiente** |

El enlace a una explicación exige la misma fuente, soporte, preparación y
modelo de la predicción. Un mapa de otra ventana o checkpoint es fallo de
verificación. No se rellenan campos ausentes con una explicación plausible.

## Registro de criterios antes de revisar

Una fila por criterio. Estados posibles: **propuesto**, **documentado**,
**revisado**, **validado dentro de un alcance concreto**. El último exige
evidencia, fecha, responsable y alcance; no se deduce de una conversación
general o de la apariencia de una curva.

| Campo | Contenido pendiente |
| --- | --- |
| Nombre y descripción del criterio | Por acordar con el experto |
| Fuente o autor, documento y versión | Identificar; no atribuirlo a Carlos antes de recibirlo |
| Estado del criterio | Propuesto |
| Evidencia observable necesaria | Por completar |
| Derivación, unidades y contexto requerido | Por completar |
| Calidad mínima y casos no valorables | Por completar |
| Método de medición o inspección | Por completar |
| Extractor disponible y evaluación del extractor | No disponible salvo evidencia concreta |
| Tipo de evidencia A/B/C/D | Elegir y justificar |
| Limitaciones | Por completar |
| Fecha, versión y responsable de revisión | Pendientes |

Tipos que nunca se sustituyen entre sí:

- **A:** característica realmente consumida por el modelo, acreditada
  mediante su pipeline y el valor de la ventana.
- **B:** medición auxiliar independiente, con extractor y límites propios.
- **C:** observación manual del sanitario sobre el material presentado.
- **D:** hipótesis pendiente de comprobación.

Cuestiones propuestas para acordar, todas pendientes: calidad y
valorabilidad; regularidad de intervalos cuando haya identificación
suficiente; actividad auricular visible; morfología; contexto necesario
para interpretar el tramo. No se fijan reglas diagnósticas ni umbrales
automáticos. G2 utiliza estadísticas de amplitud, no R-R ni onda P;
una CNN sobre señal tampoco acredita haber utilizado esos conceptos.

## Paso 1 · Valoración previa del segmento

Mostrar el segmento autorizado con escala, reloj, unidades y procedencia
necesarios. Ocultar decisión, scores, contribuciones, mapas y referencia
anotada. El evaluador puede marcar que falta contexto. No ampliar el
soporte ni revelar datos nuevos silenciosamente: todo material adicional
se registra. No afirmar cegamiento si vio anteriormente esas respuestas.

| Campo | Respuesta |
| --- | --- |
| Evaluador y cualificación/alcance declarado | Pendiente |
| Fecha y hora / orden de presentación | Pendiente |
| Material efectivamente mostrado (IDs/hashes) | Pendiente |
| ¿Había visto la decisión, mapa o referencia anteriormente? | Pendiente: sí / no / desconocido; detalles |
| Señal interpretable | Pendiente: sí / parcialmente / no; motivo |
| Valoración de ritmo | Pendiente: N / AFIB / otro ritmo / indeterminado / señal no valorable |
| Observaciones y segmentos que respaldan la valoración | Pendiente; conservar texto del experto |
| Información o derivaciones adicionales necesarias | Pendiente |
| Criterios aplicados y tipo A/B/C/D | Pendiente |

Guardar y fechar esta respuesta antes de revelar la salida del modelo.
No corregirla retrospectivamente para hacerla coincidir con la referencia.

## Paso 2 · Revisión posterior de la explicación

Mostrar la decisión archivada, su cálculo y el estado de los controles.
Cuando haya mapas autorizados y verificados, mostrarlos junto con método,
salida objetivo, baseline y escala firmada. Mostrar la referencia anotada
en un momento registrado después de guardar el paso 1. Si no hay mapa,
la valoración de atribución permanece **no calculada**.

| Dimensión | Preguntas y campo de respuesta pendiente |
| --- | --- |
| Interpretación del ritmo | ¿Mantiene o cambia su valoración inicial? ¿Qué información nueva la afecta? Conservar ambas respuestas |
| Plausibilidad clínica | ¿La explicación parece compatible, incompatible o indeterminada respecto a sus observaciones? ¿Qué parte puede o no valorarse? |
| Fidelidad computacional | Informe técnico asociado: paridad, completitud, convergencia, baseline, estabilidad, aleatorización y oclusión; pendiente de ejecución, no sustituible por opinión clínica |
| Claridad | ¿Se entiende qué significa cada color, el soporte, el score y la diferencia entre referencia y predicción? Registrar confusiones |
| Límites | ¿Qué afirmaciones excederían lo que permite esta señal? |
| Material revelado y orden | IDs, fecha/hora de decisión, mapa y referencia; registrar cualquier ruptura del procedimiento |
| Revisión final | Pendiente: observaciones, correcciones propuestas, alcance y firma/identificación del revisor |

No exigir acuerdo binario con la IA ni con la referencia. Un resultado
«otro ritmo» o «no valorable» debe poder conservarse sin forzarlo a N/AFIB.
Si el experto aporta correcciones, registrar su fuente y justificación
sin sobrescribir anotaciones históricas.

## Reglas de interpretación y conservación

- «No medido» o «no disponible» no significa ausencia fisiológica.
- No escribir «ausencia de P», «R-R irregular» o «ritmo normal confirmado»
  sin la medición o revisión que lo respalde. Los eventos del estimador
  siguen denominándose **eventos estimados**.
- Un score AFIB bajo acredita la decisión N de la política, no normalidad
  clínica. FC alta no demuestra AFIB. Aporte numérico de un miembro no
  es causalidad clínica.
- MIT-BIH: conservar canal MLII, mV y reloj acreditados. ADC: mantener
  cuentas sin calibrar y derivación desconocida cuando corresponda;
  no copiar resultados de validación ni criterios de disponibilidad.
- Registrar «Carlos coincide» solo tras una respuesta real fechada, con
  el objeto exacto del acuerdo. Una opinión individual es revisión de un
  experto, no consenso ni validación clínica general del sistema.
- Cualquier modificación del modelo, las reglas o el explicador motivada
  por la revisión convierte estos casos en desarrollo. No usarlos después
  como evaluación independiente del cambio.
- No convertir el criterio del experto en un nuevo voto del ensemble.
  Un sistema de reglas médicas sería otra entrega.
- Conservar revisiones anteriores, identidad del material y respuestas
  originales; publicar solo material autorizado, sin datos personales
  de capturas, RAW, checkpoints ni credenciales.

Estados de entrega: **disponible**, **no calculado**, **no compatible**,
**evidencia insuficiente**, **pendiente de revisión experta**, **fallo de
verificación**. No se simulan respuestas. Esta plantilla no acredita que
se haya celebrado una revisión ni autoriza enviar material al experto.
