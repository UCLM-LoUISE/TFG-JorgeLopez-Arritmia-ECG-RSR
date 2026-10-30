# Modelo propio N/AFIB: protocolo prospectivo de desarrollo

Campaña `own-nafib-20261030-v1`, autorizada por el autor el 30/10/2026.
Base local `67a85c8654eb031c93eee2c3a546c17c1d117ea0`, rama
`feat/modelo-propio-nafib-dos-fuentes`. Árbol e índice inicialmente limpios.
La sincronización remota no se ha comprobado. No se hace commit ni publicación.

## Hipótesis y atribución

La composición propia integra tres escalas morfológicas y compara el alcance
temporal en un problema delimitado N/AFIB. Conv1D, BatchNorm, conexiones
residuales y dilatación son componentes estándar; no se presentan como inventos.
La [auditoría de fuentes](modelo_propio_fuentes_2026-10-30.md) identifica versiones,
licencias y diferencias de tareas. No se copia código externo sin licencia.

La [configuración ejecutable](../../ml/configs/rhythm_v1/own_nafib_20261030_v1.json)
fija C1/C2, semillas 42/43/44, Adam, balance de pérdida solo con train, batch16,
máximo60 épocas y paciencia8. Son 54.634 parámetros, RF161 frente a4177 muestras;
193.046.448 MAC por ventana según el recuento Conv/Linear. C1/C2 aíslan dilatación,
no el beneficio de multiescala. C3 se omite **antes de observar resultados** porque
no se dispone de una distribución cuantificada independiente de perturbaciones
de adquisición. No se transforma esta decisión en búsqueda posterior.

## Población y evaluación

Se conservan 4.165 ventanas train (3.883N/282AFIB) y1.154 validation
(1.019N/135AFIB). Son28/8 registros y27/8 grupos;201/202 comparten grupo, relojes
separados. Las ventanas son10s nativas, MLII/mV/360Hz, origen0 y ritmo puro100%.
No se fusionan otros ritmos con N. Los lectores existentes comprueban manifiestos,
hashes, pertenencia y orden antes de abrir únicamente los arrays de desarrollo.
Los índices autorizados se registran por run. Test queda excluido del runner.

La selección es primer máximo estricto de macro-F1 sobre toda validation,
labels[0,1], zero_division0, argmax y empateN. Se conserva cada curva, pérdida,
matriz con indisponibles y soporte por grupo. Los rechazos no reducen el
denominador principal ni se convierten en N. Se requiere completar las tres
semillas; se elige configuración por media (empate1e-12 favorece C1), siempre
artefacto representativo seed42. Se informan separadamente media, seed42 y todas
las semillas frente a0,80/0,85, además de desviación muestral ddof1 y rango.
Validation ha sido reutilizada: son resultados de desarrollo, no test independiente.

Cinco controles posteriores excluyen cada grupo AFIB y seis grupos normales
asignados por SHA256(`42|group_id`), ordenados y distribuidos módulo5. Entrenan
con el resto del desarrollo,14 épocas fijadas prospectivamente, seed42, sin usar
el sujeto evaluado para selección ni transformaciones aprendidas. Son análisis
de dependencia del sujeto tras seleccionar arquitectura, no CV independiente.

## Dos adaptadores y una preparación

RAW→observación validada→rejilla derivada360Hz→Butterworth causal orden2/40Hz→
zscore por ventana→float32(3600,1)→modelo→resultado identificado→interfaz.
El modelo se ejecuta en el servicio, no en el ESP8266.

MIT-BIH conserva sus3.600 muestras MLII/mV. ADC conserva valores ADC_count,
derivación desconocida, época, reloj, índices y número variable de observaciones.
Se interpola exclusivamente entre observaciones contiguas, huecos≤15ms. El
primer punto exige muestra exacta o antecedente original continuo acreditado.
El último permite retención≤15ms registrada explícitamente. Ninguna amplitud
del sucesor exterior entra en el tensor. La rejilla derivada no certifica200Hz
ni360Hz físicos y no añade información adquirida.

El filtro reinicia por ventana en el estado estacionario de su primer valor,
sin contexto posterior. Su demora depende de frecuencia y no se compensa.
Normalización estadística sobre la ventana cerrada: float64, ddof0, std>1e-8;
es idéntica en entrenamiento y servicio. ADC rechaza fuera de0..1023 o≥1% de
observaciones interiores en extremos. Se registran soportes, bordes y hashes.
No sustituye la preparación ni el normalizador de FCN histórica.

La salida llega tras completar10s y preparar/inferir; no se promete predicción
instantánea al inicio del intervalo. Cada ventana conserva su anclaje aunque
sea no analizable. RAW/filtro visual/FC/eventos no se modifican para ajustar IA.

## Presupuesto, protección y evidencia

Máximo11 fits nuevos:6principales+5controles, todos los fallos cuentan. Ledger
propio persistido atómicamente bajo bloqueo exclusivo; reserva fsync antes del
primer entrenamiento. Sin reinicios, reintentos ni devolución de presupuesto.
Marcador STOP y verificación de integridad antes de cada run. C142 agotada y el
ledger histórico siguen intactos. Preregistro/configuración/implementaciones
quedan vinculados por SHA256 antes del primer fit. Una interrupción conserva el
intento consumido y requiere auditar su estado, nunca reiniciar silenciosamente.

Pruebas y fits se ejecutan secuencialmente bajo cgroup, swap0, límites de memoria
y CPU, con registros privados de comandos, tiempos, picos y eventos OOM. El
ensayo técnico artificial de batch16 se ejecutó antes de datos reales: C1/C2
son viables en RTX3060 6GiB, picoCUDA reservado385.875.968bytes y picoRAM del
grupo1.248.960.512bytes; no son métricas fisiológicas ni un fit con ECG real.

Resultados generados y checkpoints permanecen ignorados en
`ml/reports/rhythm_v1/own_nafib_20261030_v1/` y
`ml/models/rhythm_v1/own_nafib_20261030_v1/`. Autorización y logs permanecen en
`private/modelo-propio-20261030/`. El informe final registrará resultados reales,
regresiones, limitaciones y comandos; este documento no anticipa su éxito.

## Límites de interpretación

Dispositivo: funcionamiento técnico y eficacia son evidencias distintas.
Sin anotación temporal independiente N/AFIB, la eficacia es **NO EVALUABLE**.
No se etiqueta N por reposo, FC o apariencia saludable. Softmax no se presenta
como probabilidad clínica. N no descarta otros trastornos. No se realizan nuevas
adquisiciones humanas, no se cambia firmware y no se usan datos de test.
Andreotti queda fuera de esta campaña. D02 sigue pendiente y #139 FREEZE_BLOCKED;
esta autorización de desarrollo no los transforma en aprobaciones.
