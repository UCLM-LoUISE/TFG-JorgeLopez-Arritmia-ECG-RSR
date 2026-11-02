# Modelo propio N/AFIB v2: protocolo de mejora controlada

30/10/2026. Protocolo fijado antes de reevaluar en CPU o barrer los márgenes.
Autorización: prompt 02 del autor; conservación previa en commit
`d4c980451196aa7bc729458867520bd7857bd227`. Rama de trabajo conservada.
Este documento no constituye un resultado ni una aprobación clínica.

## Población y conservación

MIT-BIH original 1.0.0, MLII/mV/360 Hz, intervalos semiabiertos de 10 segundos,
origen cero por registro, sin solapamiento, pureza de ritmo del 100 %. Se mantienen
exclusiones, relojes, grupos, train (4.165 ventanas, 282 AFIB) y validation
(1.154, 135 AFIB). 201/202 comparten sujeto, nunca señal ni reloj. Validation
contiene 126 ventanas AFIB de 203 y nueve de 217; no son 135 personas.

No se lee test reservado ni se utiliza Andreotti. Se conserva la incidencia
documentada de metadatos de test de v1; no se repite esa consulta para investigarla.
Pesos, preparación, protocolo, worker, predicciones y presupuesto de v1 no se
sobrescriben. Una copia delimitada del código comprometido y de sus artefactos
permite ejecutar el worker exacto en raíz aislada; los nuevos diarios se escriben
en esa raíz de auditoría, nunca en la campaña original. El manifiesto privado
fija hashes y procedencia. El código científico v1 sigue disponible en sus rutas.

## Reproducción y metas

Se reconstruyen matrices y cobertura desde las predicciones persistidas, sin
inferir FP a partir de un macro-F1. Se reevalúa toda validation en CPU/FP32/batch1,
cuatro hilos, con preparación productiva y el checkpoint representante C1/42.
Se contrastan todos los tensores con la caché y todos los logits, scores y clases
con las predicciones GPU persistidas. Tolerancias numéricas: atol=rtol=1e-5;
se enumeran también discrepancias de clase aunque allclose pase. Se reevaluarán
las otras dos semillas en CPU para analizar estabilidad con la misma precisión.
No se elige retrospectivamente otra semilla. Un fallo de identidad o preparación
impide optimizar; una diferencia numérica se registra y se investiga.

Metas exploratorias conjuntas: macro-F1 >=0,80 (deseable 0,85), recall AFIB>=0,80,
TN/N_total>=0,95. No son criterios clínicos ni exigencias atribuidas al tutor.
Con cobertura completa se requieren TP>=108 y FP<=50. Matriz de 2 filas y 3 columnas
[N, AFIB, no disponible], cobertura y F1 operativo mantienen el denominador.
Abstenciones cuentan como omisiones de su clase. Se separa especificidad entre
N disponibles de TN/N_total. Se informa cada sujeto, incluyendo sensibilidad 0.

## Primera intervención: pesos congelados

La configuración reproducible es
[`own_nafib_20261030_v2.json`](../../ml/configs/rhythm_v1/own_nafib_20261030_v2.json).
Decisión común Python: convertir cada logit a binary64 antes de restar;
AFIB si margen>delta, empate N. Delta0 debe reproducir el argmax original.
Se enumeran todos los cortes entre márgenes únicos ordenados, puntos medios
comprobados a<=delta<b (si redondea a b, usar a), cero, máximo y nextafter
finito inferior al mínimo. Se deduplican y comprueba cobertura de particiones.
Se conserva el barrido completo, incluidos los candidatos no admisibles.

Entre los cortes que cumplen las tres metas: mayor macro-F1, después mayor
TN/N_total, menor abs(delta) y mayor delta. Se ajusta solo con seed 42; su corte
se aplica intacto a 43/44. Se publican distribución de márgenes por clase/sujeto,
precision-recall, AP (suma por incrementos de recall, no trapecios), métricas,
media, desviación muestral y rango. El corte no mejora la ordenación de scores.
Validation ya eligió épocas y arquitectura; ajustar el corte reutiliza desarrollo
y no proporciona una evaluación independiente en nuevos pacientes.

## Entrenamiento estrictamente condicional

Si el corte satisface las metas y la integración es correcta, no se entrena.
Si falla, se necesita una hipótesis observada y falsable antes de admitir R1.
La ponderación de clase ya existe en v1. Se estudiaría una contribución moderada
por grupo/clase calculada exclusivamente en train, sin dar peso extremo a dos
ventanas AFIB. Fórmula y pesos efectivos deben fijarse antes de los fits, sin
sumar silenciosamente sobremuestreo y pérdida ponderada. R2 solo se admite con
evidencia propia de una perturbación de adquisición físicamente razonable,
efectiva después de la preparación; si no existe, se omite.

Como máximo dos recetas C1 y semillas 42/43/44 (seis fits, fallos incluidos).
Antes del primero, un segundo preregistro inmutable fijará ambas recetas
admisibles, parámetros, IDs exactos, pérdidas y reglas de parada. Se mantienen
los parámetros v1 salvo la variable declarada. Checkpoint por primer máximo
estricto de macro-F1 con delta0, después estudio del corte. No se actualizan pesos
con validation. Una receta incompleta no genera una media con semillas omitidas.
Selección entre representantes admisibles: macro-F1 medio, menor dispersión,
menor complejidad. Siempre seed 42 como representante. Sin mejora, se conserva
el resultado negativo; no se amplía la búsqueda.

## Integración y presupuestos

Identidad por checkpoint, preparación, política canónica y revisión de servicio
`own-nafib-service/2.0.0`. La interfaz muestra la decisión Python y su procedencia;
no inventa otro umbral. Cambiar política invalida respuestas pendientes.
Se reproducen y corrigen fallos de salida, STOP durante carga, reloj y seek
cuando el caso esté soportado. Se distinguen los arreglos del servicio compartido
del código científico congelado. RAW, filtro visual, FC y eventos no se rediseñan.

Las reevaluaciones tienen presupuesto independiente y persistente de hasta 6.944
forwards: baseline CPU 3.462; reconstrucción GPU condicional 1.154; candidata offline 1.154;
validation por servicio 1.154; ADC archivado 12; Chrome 8. Cada reserva previa cuenta,
incluidos fallos; no se reinicia. No son obligaciones de consumo. Los forwards
internos de fits, si se admiten, se contabilizan dentro de sus seis intentos.
Procesos pesados secuenciales, cgroup y reserva de memoria; sin adquirir ECG nuevos.

Las pruebas de contrato usan fixtures artificiales. La comprobación real usa
validation completa y capturas archivadas 017/019, con sus referencias separadas
del payload. Para ADC no se calculan métricas clínicas sin etiquetas independientes.
Se declaran fronteras de tiempos con reloj monotónico, velocidad Replay y duración
del soporte; no se suman 10 s automáticamente ni se afirma latencia física ADC→pantalla.
Los resultados individuales, señales, pesos y diarios permanecen privados.

No se realiza commit final, push, PR, merge ni promoción clínica. D02 pendiente,
#139 FREEZE_BLOCKED y #122 NOT_PERFORMED/BLOCKED no se modifican con esta campaña.
