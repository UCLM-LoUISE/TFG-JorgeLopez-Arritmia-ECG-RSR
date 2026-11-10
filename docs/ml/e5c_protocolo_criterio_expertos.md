# E5-C · Protocolo del criterio de expertos

Congelación prospectiva para esta entrega: **2026-11-10**, antes de calcular
sus combinaciones. Es una comparación exploratoria sobre validación reutilizada,
no una evaluación independiente de test. La elección se apoya en la auditoría
histórica E5-A/E5-B; no constituye una selección ciega de arquitecturas.

## Composición única y reglas

Cuatro bloques: V3 (sus tres CNN C1 forman **un solo voto**), C2 seed42,
FCN seed42 y TCN seed42. No se añaden C1/V1/V2 como votos independientes.
C2 comparte el diseño multiescala de C1, con dilataciones distintas: diversidad
arquitectónica parcial, no independencia estadística. FCN y TCN aportan otras
topologías. Seed42 era el representante histórico; no se seleccionan semillas
de nuevo. Son seis checkpoints distintos por segmento, sin paralelismo físico
garantizado ni comparación de costes mezclando medidas CPU/GPU históricas.

G2/SVM/LGBM no se incorporan: sensibilidad AFIB histórica escasa y distinta
preparación, sin que disponer de un artefacto obligue a darle influencia. TST
no se incorpora por sensibilidad y coste históricos. BiLSTM fallida y Andreotti
permanecen excluidos. No se calibra, entrena ni busca una parrilla de pesos.

Para cada bloque, sobre la partición de ajuste:

`fiabilidad = macro-F1 × sensibilidad_AFIB`;
`peso = fiabilidad / suma(fiabilidades)`.

Ambas métricas proceden de las mismas ventanas y reglas nativas. Si falta una
clase, una predicción o la suma es cero, el ajuste no es estimable. Un bloque con
fiabilidad cero conserva su presencia y trazabilidad, con peso cero. No se
redondean los pesos para decidir.

V3 conserva `math.fsum(scores_AFIB_de_3_miembros)/3 > 0.21533401574318606`;
la igualdad da N. C2/FCN/TCN conservan argmax de los dos logits, empate N.
La masa AFIB es la suma de pesos cuyos votos nativos son AFIB: mayor que 0,5
da AFIB, menor da N; igualdad exacta da resultado no concluyente. Un miembro
ausente invalida el resultado global sin renormalización ni sustitución por N.
La masa es apoyo ponderado, **no probabilidad clínica calibrada**.

## Población y comparación congeladas

Se reutiliza exclusivamente la cohorte sellada E5-B: 1154 ventanas originales
MLII/mV/360 Hz, 10 s con salto10 s, 1019 N y135 AFIB; ocho participantes.
P =108,118,209,203 (645 ventanas,519 N/126 AFIB).
Q =116,212,233,217 (509 ventanas,500 N/9 AFIB).

La única política operativa ajusta pesos en **P**. La comparación primaria es
P→Q; Q→P es una comprobación de robustez, nunca una alternativa que elegir por
su resultado. Se conservan ambos resultados. No se produce una tercera política
ajustada con todo el conjunto, ni se consultan registros de test.

Comparadores: cada bloque con su regla nativa y V3 original en exactamente los
mismos soportes. Se informan matrices N/AFIB/no disponible, macro-F1, F1 por
clase, sensibilidad, especificidad, precisión AFIB, accuracy, FP, FN, cobertura,
desacuerdo y métricas por participante. Macro-F1 por participante se declara no
estimable cuando falta una clase. No se mezclan estos resultados con la campaña
de longitudes ni con una evaluación clínica. Las etiquetas se usan únicamente
en este cálculo offline de fiabilidad/evaluación y nunca son entrada del motor.

Criterios exploratorios fijados: macro-F1≥0,80, sensibilidad AFIB≥0,80,
cobertura100% y FN no mayores que V3 en cada dirección. La valoración conjunta
requiere cumplirlos en ambas direcciones; no alcanzar criterios conserva la
entrega como demostración experimental sin alegar mejora de V3. Se publican
203 y217 por separado; la fragilidad de solo9 AFIB en Q impide conclusiones
robustas de generalización o superioridad.

## Preparación, integridad y presupuesto

Cada bloque recibe el mismo soporte físico [inicio,fin) de3600 muestras,
manteniendo su preparación original: V3/C2 Butterworth causal40Hz y z-score
por ventana; FCN normalizador global de train archivado; TCN identidad mV a
float32. No se usa el filtro visual ni se mezclan señales o longitudes.

Los hashes de cohorte, manifiesto y artefactos se fijan en el recibo de
congelación previo al cálculo. El estudio offline usa etiquetas ya archivadas:
**cero llamadas de modelos, calibraciones o entrenamientos**. Se escribe en una
carpeta nueva y no sobrescribe E5-A/E5-B.

La comprobación técnica posterior comparte techo total de300 invocaciones de
checkpoint con toda E5-C (incluidas carga con warm-up, paridad y atribuciones).
La carga aquí prevista no hace forwards. Cada ventana completa cuesta6; el
protocolo técnico de soportes, presupuesto, diario persistente y cancelación
debe estar congelado antes de ejecutar pesos. Cada invocación se reserva antes
de ejecutarse, y los fallos no devuelven presupuesto. No se autoriza ampliar el
techo mediante otro proceso o al recargar la página.

El motor verifica los hashes .hea/.dat y compara las amplitudes con el soporte
real autorizado, sin abrir .atr ni recibir etiquetas de referencia. DirectoADC
y ReplayADC quedan fuera de este comité, conservando la ruta existente V3.
No se modifican FC/R-R, umbral, modelos, E2, preparación operativa ni estudios.

La explicación inicial separa votos, pesos y aportaciones de la referencia
anotada. Una eventual atribución describe sensibilidad del modelo a su entrada,
no prueba causal ni identificación anatómica. Si no se calcula, se dice
«atribución no calculada»; revisión por Carlos: «revisión experta pendiente».
