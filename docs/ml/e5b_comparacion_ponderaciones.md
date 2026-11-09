# E5-B · Comparación de ponderaciones y estabilidad

09/11/2026. Derivado de la campaña sellada
`private/e5b-comite-expertos/revision-20261109-01/`, sin nuevos ajustes ni
inferencias durante la elaboración del documento. Las métricas principales,
población y limitaciones están en [resultados E5-B](e5b_resultados_combinacion.md).

## Qué se ha comparado

Para cada conjunto se fijaron candidatos, soportes, calibradores y corte.
Uniforme U: `w_i=1/K`. Proporcional P: Macro-F1 individual calibrada en el mismo
bloque de ajuste dividida por la suma de esas métricas. Conjunta J: selección
entre vectores prospectivos evaluados únicamente en ajuste.

A conserva once vectores. B, C plano y C jerárquico conservan U, P, vértices,
mezclas de U/P con cada vértice para λ=0,25/0,5/0,75 y cada vector U/P con una
componente anulada y normalización restante explícita. Máximo `9K+2` por ajuste.
La campaña real no produjo duplicados ni candidatos inválidos: 2.080 evaluados.

La selección J maximiza Macro-F1 racional calculada desde conteos enteros;
los empates se resuelven por menos FN, menos FP, menos componentes positivas
y orden lexicográfico descendente según el manifiesto. No se revisó la rejilla
tras ver evaluación. Los pesos cero no permiten ignorar una respuesta ausente:
el contrato sigue exigiendo todos los expertos declarados.

Los controles históricos no cambian su regla nativa. Calibrados y ensembles
nuevos usan `score>0,5`, empate N; V3 conserva su umbral 0,21533401574318606.
Por tanto, la comparación frente a V3 no aísla solo el efecto de los pesos.

## Configuraciones seleccionadas por la búsqueda conjunta

Estos son ganadores de **ajuste**, no modelos aprobados por su evaluación.
La ponderación publicada conserva la precisión completa en `evaluations.json`;
esta tabla redondea a seis decimales para lectura.

| Nivel | Repetición | ID del candidato seleccionado en ajuste | Pesos no nulos (resto cero) |
| --- | --- | --- | --- |
| A | P_to_Q | A:06 | V3=0.400000, C2_42=0.600000 |
| B | P_to_Q | blend:P:1/4:0 | V3=0.404431, C2_42=0.152087, FCN_42=0.099786, TCN=0.077948, TST=0.095259, SVM=0.098236, LGBM=0.072253 |
| C_flat | P_to_Q | blend:U:2/4:1 | C1_42=0.038462, C1_43=0.538462, C1_44=0.038462, C2_42=0.038462, C2_43=0.038462, C2_44=0.038462, FCN_42=0.038462, FCN_43=0.038462, FCN_44=0.038462, TCN=0.038462, TST=0.038462, SVM=0.038462, LGBM=0.038462 |
| C_hier | P_to_Q | blend:U:3/4:0 | C1=0.785714, C2=0.035714, FCN=0.035714, TCN=0.035714, TST=0.035714, SVM=0.035714, LGBM=0.035714 |
| A | Q_to_P | A:10 | C2_42=1.000000 |
| B | Q_to_P | vertex:1 | C2_42=1.000000 |
| C_flat | Q_to_P | vertex:5 | C2_44=1.000000 |
| C_hier | Q_to_P | vertex:1 | C2=1.000000 |

En Q→P, la selección A/B se concentra en C2/42 y C plano en C2/44.
C jerárquico se concentra en la familia C2, cuya media interna sigue uniforme.
Por tanto, peso 1 en una familia no significa peso 1 en una sola red; cada una
de sus tres hojas recibe 1/3. La interfaz debe distinguir estas representaciones.

No se promedian los pesos de P→Q y Q→P para crear un predictor final al que
atribuir las métricas acumuladas. Tampoco se confunde la contribución `w_i p_i`
con importancia causal ni con confianza clínica.

## Estabilidad de los pesos y dependencia del agregado

L1 mide la distancia entre los dos vectores principales y está entre 0 y 2.
Cero en U expresa una regla uniforme fija, no prueba de generalización. La
última columna recalcula únicamente el resumen de las predicciones ya guardadas
al omitir cada participante de evaluación: no reajusta calibradores ni pesos.

| Configuración | L1 entre ajustes | Pesos >0 P→Q | Pesos >0 Q→P | Macro-F1 al omitir un sujeto de evaluación |
| --- | --- | --- | --- | --- |
| A · Uniforme | 0.000000 | 2 | 2 | 68,003 %–84,118 % |
| A · Proporcional Macro-F1 | 0.117417 | 2 | 2 | 68,003 %–81,280 % |
| A · Conjunta | 0.800000 | 2 | 1 | 68,427 %–79,098 % |
| B · Uniforme | 0.000000 | 7 | 7 | 46,251 %–49,756 % |
| B · Proporcional Macro-F1 | 0.108699 | 7 | 7 | 46,917 %–80,213 % |
| B · Conjunta | 1.695827 | 7 | 1 | 77,333 %–80,731 % |
| C plano · Uniforme | 0.000000 | 13 | 13 | 46,833 %–55,907 % |
| C plano · Proporcional Macro-F1 | 0.178014 | 13 | 13 | 50,498 %–73,680 % |
| C plano · Conjunta | 1.923077 | 13 | 1 | 68,869 %–78,473 % |
| C jerárquico · Uniforme | 0.000000 | 7 | 7 | 46,281 %–49,780 % |
| C jerárquico · Proporcional Macro-F1 | 0.146679 | 7 | 7 | 46,937 %–57,423 % |
| C jerárquico · Conjunta | 1.928571 | 7 | 1 | 70,008 %–73,950 % |

Las búsquedas conjuntas amplias presentan variaciones próximas al máximo:
B 1.695827, C plano 1.923077 y C jerárquico 1.928571.
Son observaciones descriptivas de dos poblaciones pequeñas, no intervalos de
confianza ni una prueba estadística de inestabilidad poblacional.

## Sensibilidad a excluir participantes del ajuste

Se repite el procedimiento excluyendo cada participante N del bloque de ajuste,
manteniendo el bloque de evaluación correspondiente. Cada rango contiene tres
exclusiones N; son los seis ajustes de sensibilidad adicionales, no seis nuevas
muestras independientes. Eliminar el único AFIB —203 de P o 217 de Q— deja
una clase ausente: ambos casos quedan **no estimables**, sin sustituir pacientes
ni aprender de evaluación.

| Configuración | Excluir N de ajuste P (evalúa Q) | Excluir N de ajuste Q (evalúa P) |
| --- | --- | --- |
| A · Uniforme | 51,451 %–67,204 % | 84,615 %–90,925 % |
| A · Proporcional Macro-F1 | 51,451 %–67,204 % | 81,256 %–90,616 % |
| A · Conjunta | 46,635 %–66,768 % | 78,448 %–85,677 % |
| B · Uniforme | 57,247 %–67,098 % | 44,588 %–80,075 % |
| B · Proporcional Macro-F1 | 55,382 %–78,374 % | 44,588 %–84,972 % |
| B · Conjunta | 54,142 %–73,356 % | 78,448 %–84,254 % |
| C plano · Uniforme | 53,425 %–76,771 % | 44,588 %–78,860 % |
| C plano · Proporcional Macro-F1 | 52,224 %–76,929 % | 49,364 %–84,972 % |
| C plano · Conjunta | 46,635 %–74,850 % | 77,186 %–92,954 % |
| C jerárquico · Uniforme | 50,659 %–57,145 % | 44,588 %–50,121 % |
| C jerárquico · Proporcional Macro-F1 | 49,821 %–75,534 % | 44,588 %–72,696 % |
| C jerárquico · Conjunta | 39,973 %–71,891 % | 70,766 %–92,541 % |

Estos rangos no se utilizan para volver a seleccionar miembros, pesos o cortes.
Las diferencias P→Q y Q→P tienen denominadores distintos: Q evalúa nueve AFIB,
P evalúa 126. No se comparan como folds equilibrados.

## Calibradores con pendiente negativa

Se registran **25 inversiones entre 112 calibradores**, incluidas sensibilidades:
SVM 8, LightGBM 7, TST 4, FCN/43 3, FCN/44 1, TCN 1 y C2/43 1.
Los casos principales son:

| Ajuste principal | Experto | Coeficiente | Intercepto |
| --- | --- | --- | --- |
| P_to_Q | LGBM | -1.230277191 | -4.563000998 |
| P_to_Q | SVM | -0.886858493 | -2.877695120 |
| Q_to_P | FCN_43 | -0.032448343 | -4.370253331 |
| Q_to_P | LGBM | -0.326887572 | -4.877533116 |
| Q_to_P | SVM | -1.349939822 | -7.726622770 |
| Q_to_P | TST | -0.173746675 | -6.354758241 |

Una pendiente negativa invierte el orden del score nativo. Es compatible con
lo que el ajuste encontró en su bloque, pero no demuestra que ese experto haya
adquirido significado médico ni que la transformación sea estable fuera de él.
Se conserva el signo; no se cambia la orientación a posteriori para mejorar
resultados. La calibración desde el bloque Q depende de un único participante
AFIB con nueve ventanas.

## C plano frente a C jerárquico

Ambos usan exactamente las mismas trece hojas, calibradores, soportes y regla
final. En plano los pesos actúan sobre checkpoints; en jerárquico actúan sobre
siete medias familiares y el peso efectivo de una hoja es `w_familia/n_familia`.
Esto evita confundir tres semillas con tres familias. Ninguna variante supera
los criterios prospectivos; más miembros no ha producido una mejora defendible.

B contiene V3 calibrado como bloque, mientras C usa tres C1 calibrados antes de
la agregación. Estas operaciones no son equivalentes; el control «C1 calibrados,
media uniforme» y los individuales calibrados se conservan en `summary.json`.

## Material y conclusión

Figuras locales `07_pesos_por_repeticion`, `09_plano_frente_jerarquico` y
`10_estabilidad_pesos`, en SVG/PNG:
`artifacts/tfg/e5b_comite_expertos/revision-20261109-01/`.
Los candidatos completos de ajuste, incluidos los perdedores, están en
`candidates.json`; las evaluaciones y sensibilidades en `evaluations.json`;
los calibradores y sus sujetos de ajuste en `calibrators.json`. Ningún artefacto
privado necesita incorporarse al repositorio.

No se selecciona un comité operativo. Se conserva V3 y se muestran decisiones
experimentales archivadas con sus errores, pesos, opiniones y desacuerdos.
La atribución a ECG sigue sin calcular y la revisión de Carlos sigue pendiente.
