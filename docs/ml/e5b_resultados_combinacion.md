# E5-B · Resultados de la comparación de expertos N/AFIB

09/11/2026. **Evaluación exploratoria archivada; se conserva V3 operativo.**
Esta entrega ejecuta la fase sin RF del [protocolo E5-B](e5b_protocolo_propuesto.md).
No modifica retrospectivamente E5-A ni sus cifras. La comparación utiliza
predicciones históricas; no contiene inferencias nuevas de modelos base.

Base verificada: `bd2faf43b0a6fa094136bc1afe5bd5bacc7ec728`. Rama: `feat/comite-expertos-ritmo-e5b`.
Fuente local: `private/e5b-comite-expertos/revision-20261109-01/summary.json`.
SHA-256 de esa fuente: `0f60e0d993b4a00fc2992b11972d1a278bbc5e2b5c01657246543f24b04dc6cc`.
El manifiesto previo y el auditor independiente permanecen en esa misma revisión.

## Conclusión

**Ninguna de las doce combinaciones cumple los criterios prospectivos.**
V3 conserva Macro-F1 **92,241 %**, sensibilidad AFIB **91,852 %**, **28 FP y
11 FN**. La combinación con mayor Macro-F1 observada, A uniforme, obtiene
**81,477 %**, sensibilidad **61,481 %**, **30 FP y 52 FN**. Este ranking describe
el resultado; no autoriza seleccionar ni desplegar esa combinación.

La decisión es mantener V3 y permitir revisar los resultados archivados del
comité. No hay un nuevo clasificador operativo acreditado. Tampoco se demuestra
que cualquier ensemble heterogéneo sea inferior: el resultado corresponde a
estos checkpoints, calibración, conjuntos, soportes y procedimiento concretos.

## Población y procedimiento

Se conservan **1.154 soportes físicos de 10 s**, rejilla histórica 10/10,
MIT-BIH original 1.0.0, MLII/mV a 360 Hz: **1.019 N y 135 AFIB**, ocho
participantes de validación. Las correspondencias utilizan identidad exacta,
no el índice de fila ni una coincidencia aproximada de tiempo.

| Registro/participante | N | AFIB | Total |
| --- | --- | --- | --- |
| 108 | 179 | 0 | 179 |
| 116 | 179 | 0 | 179 |
| 118 | 179 | 0 | 179 |
| 203 | 0 | 126 | 126 |
| 209 | 161 | 0 | 161 |
| 212 | 179 | 0 | 179 |
| 217 | 0 | 9 | 9 |
| 233 | 142 | 0 | 142 |

P = 108, 118, 209, 203; Q = 116, 212, 233, 217. Una repetición ajusta en P y
evalúa en Q; la otra ajusta en Q y evalúa en P. Calibración, Macro-F1 para pesos
proporcionales y selección conjunta comparten el bloque de ajuste. Los
participantes nunca se reparten por ventanas entre ambos bloques.

La tabla agregada reúne las predicciones de **dos predictores distintos**,
cada uno aplicado a su bloque de evaluación. No es el rendimiento de un
artefacto final ajustado con todos los participantes. La selección previa de
arquitecturas y del umbral V3 ya reutilizó validación: no es test independiente
ni OOF de los modelos base. Solo 203 y 217 aportan AFIB; 217 aporta nueve
soportes. Todos los participantes son monoclase en esta intersección, por lo
que no se inventa Macro-F1 binaria por participante.

## Conjuntos y reglas

- A: V3 y C2/42, dos bloques y cuatro checkpoints distintos.
- B: V3, C2/42, FCN/42, TCN, TST, SVM-RBF y LightGBM; siete bloques y nueve checkpoints.
- C plano: C1×3, C2×3, FCN×3, TCN, TST, SVM-RBF y LightGBM; trece checkpoints.
- C jerárquico: las mismas trece hojas y calibradores de C plano, agrupados en siete familias mediante media interna uniforme.

V3 no se suma a sus tres C1 como cuarto voto. RF sigue condicionado; no se ha
consumido su extracción adicional. V1/V2 duplicados, BiLSTM FAILED, Andreotti,
clasificadores de latidos y controles con entrenamiento incompatible permanecen
excluidos. Véase la admisión completa del protocolo.

Se comparan ponderación uniforme, proporcional a Macro-F1 de ajuste y rejilla
conjunta finita. Las combinaciones y controles calibrados usan score > 0,5,
empate N. V3 conserva `math.fsum(scores_C1)/3 > 0.21533401574318606`.
Las diferencias frente a V3 incluyen calibración, corte, miembros y pesos;
no se atribuyen únicamente a ponderar.

## Evaluación principal completa

Todos los métodos conservan cobertura 100 %. PPV significa precisión positiva
AFIB; NE indica denominador no estimable. Porcentajes redondeados solo para
presentación; decisiones y auditoría utilizan la precisión archivada completa.

| Configuración | Macro-F1 | Sensibilidad AFIB | Especificidad | PPV AFIB | FP | FN | Cobertura |
| --- | --- | --- | --- | --- | --- | --- | --- |
| V3 original | 92,241 % | 91,852 % | 97,252 % | 81,579 % | 28 | 11 | 100,000 % |
| A · Uniforme | 81,477 % | 61,481 % | 97,056 % | 73,451 % | 30 | 52 | 100,000 % |
| A · Proporcional Macro-F1 | 78,763 % | 54,815 % | 97,056 % | 71,154 % | 30 | 61 | 100,000 % |
| A · Conjunta | 76,669 % | 49,630 % | 97,154 % | 69,792 % | 29 | 68 | 100,000 % |
| B · Uniforme | 46,869 % | 0,000 % | 99,902 % | 0,000 % | 1 | 135 | 100,000 % |
| B · Proporcional Macro-F1 | 51,572 % | 5,185 % | 99,313 % | 50,000 % | 7 | 128 | 100,000 % |
| B · Conjunta | 79,059 % | 49,630 % | 98,626 % | 82,716 % | 14 | 68 | 100,000 % |
| C plano · Uniforme | 47,472 % | 0,741 % | 99,411 % | 14,286 % | 6 | 134 | 100,000 % |
| C plano · Proporcional Macro-F1 | 53,938 % | 8,148 % | 99,019 % | 52,381 % | 10 | 124 | 100,000 % |
| C plano · Conjunta | 75,815 % | 47,407 % | 97,252 % | 69,565 % | 28 | 71 | 100,000 % |
| C jerárquico · Uniforme | 46,894 % | 0,000 % | 100,000 % | NE | 0 | 135 | 100,000 % |
| C jerárquico · Proporcional Macro-F1 | 47,561 % | 0,741 % | 99,706 % | 25,000 % | 3 | 134 | 100,000 % |
| C jerárquico · Conjunta | 72,081 % | 36,296 % | 98,430 % | 75,385 % | 16 | 86 | 100,000 % |

### Matrices y F1 por clase

La matriz original V3 es `[[991,28],[11,124]]`; la de A uniforme es
`[[989,30],[52,83]]`, con filas N/AFIB y columnas N/AFIB. Todas las matrices
archivadas incluyen una tercera columna de indisponibilidad, aquí cero.

| Configuración | TN | FP | FN | TP | F1-N | F1-AFIB |
| --- | --- | --- | --- | --- | --- | --- |
| V3 original | 991 | 28 | 11 | 124 | 98,070 % | 86,411 % |
| A · Uniforme | 989 | 30 | 52 | 83 | 96,019 % | 66,935 % |
| A · Proporcional Macro-F1 | 989 | 30 | 61 | 74 | 95,602 % | 61,925 % |
| A · Conjunta | 990 | 29 | 68 | 67 | 95,330 % | 58,009 % |
| B · Uniforme | 1018 | 1 | 135 | 0 | 93,738 % | 0,000 % |
| B · Proporcional Macro-F1 | 1012 | 7 | 128 | 7 | 93,747 % | 9,396 % |
| B · Conjunta | 1005 | 14 | 68 | 67 | 96,080 % | 62,037 % |
| C plano · Uniforme | 1013 | 6 | 134 | 1 | 93,536 % | 1,408 % |
| C plano · Proporcional Macro-F1 | 1009 | 10 | 124 | 11 | 93,773 % | 14,103 % |
| C plano · Conjunta | 991 | 28 | 71 | 64 | 95,243 % | 56,388 % |
| C jerárquico · Uniforme | 1019 | 0 | 135 | 0 | 93,787 % | 0,000 % |
| C jerárquico · Proporcional Macro-F1 | 1016 | 3 | 134 | 1 | 93,684 % | 1,439 % |
| C jerárquico · Conjunta | 1003 | 16 | 86 | 49 | 95,161 % | 49,000 % |

### Errores por participante

Cada celda conserva **FP/FN**, sin promediar ni ponderar según el tamaño del
participante. Las seis columnas N solo pueden aportar FP en esta cohorte;
203 y 217 solo pueden aportar FN. En particular, A uniforme pasa de los
FN originales de V3 a 52 FN en 203 y cero en 217.

| Configuración | 108 FP/FN | 116 FP/FN | 118 FP/FN | 203 FP/FN | 209 FP/FN | 212 FP/FN | 217 FP/FN | 233 FP/FN |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V3 original | 5/0 | 6/0 | 0/0 | 0/11 | 0/0 | 0/0 | 0/0 | 17/0 |
| A · Uniforme | 0/0 | 13/0 | 0/0 | 0/52 | 0/0 | 0/0 | 0/0 | 17/0 |
| A · Proporcional Macro-F1 | 0/0 | 13/0 | 0/0 | 0/61 | 0/0 | 0/0 | 0/0 | 17/0 |
| A · Conjunta | 0/0 | 12/0 | 0/0 | 0/68 | 0/0 | 0/0 | 0/0 | 17/0 |
| B · Uniforme | 0/0 | 0/0 | 0/0 | 0/126 | 0/0 | 0/0 | 0/9 | 1/0 |
| B · Proporcional Macro-F1 | 0/0 | 1/0 | 0/0 | 0/126 | 0/0 | 0/0 | 0/2 | 6/0 |
| B · Conjunta | 0/0 | 3/0 | 0/0 | 0/68 | 0/0 | 0/0 | 0/0 | 11/0 |
| C plano · Uniforme | 0/0 | 0/0 | 0/0 | 0/126 | 0/0 | 0/0 | 0/8 | 6/0 |
| C plano · Proporcional Macro-F1 | 0/0 | 1/0 | 0/0 | 0/121 | 0/0 | 0/0 | 0/3 | 9/0 |
| C plano · Conjunta | 0/0 | 19/0 | 0/0 | 0/71 | 0/0 | 0/0 | 0/0 | 9/0 |
| C jerárquico · Uniforme | 0/0 | 0/0 | 0/0 | 0/126 | 0/0 | 0/0 | 0/9 | 0/0 |
| C jerárquico · Proporcional Macro-F1 | 0/0 | 0/0 | 0/0 | 0/126 | 0/0 | 0/0 | 0/8 | 3/0 |
| C jerárquico · Conjunta | 0/0 | 2/0 | 0/0 | 0/85 | 0/0 | 0/0 | 0/1 | 14/0 |

### Complementariedad sin ocultar el deterioro

| Configuración | Errores V3 corregidos | Aciertos V3 perdidos | Errores compartidos |
| --- | --- | --- | --- |
| A · Uniforme | 12 | 55 | 27 |
| A · Proporcional Macro-F1 | 12 | 64 | 27 |
| A · Conjunta | 12 | 70 | 27 |
| B · Uniforme | 27 | 124 | 12 |
| B · Proporcional Macro-F1 | 21 | 117 | 18 |
| B · Conjunta | 14 | 57 | 25 |
| C plano · Uniforme | 23 | 124 | 16 |
| C plano · Proporcional Macro-F1 | 20 | 115 | 19 |
| C plano · Conjunta | 15 | 75 | 24 |
| C jerárquico · Uniforme | 28 | 124 | 11 |
| C jerárquico · Proporcional Macro-F1 | 25 | 123 | 14 |
| C jerárquico · Conjunta | 13 | 76 | 26 |

Por ejemplo, A uniforme corrige doce errores originales, pero convierte
55 aciertos de V3 en errores. B uniforme y C jerárquico uniforme producen
135 FN: reducir sus FP no compensa dejar sin detectar todos los soportes
AFIB de esta población.

## Calibración, sensibilidad y estabilidad

Se completaron **112 ajustes de calibradores**, sin fallo de convergencia.
Son 14 entradas —trece hojas y V3 como bloque— por dos ajustes principales y
seis sensibilidades estimables. Las dos exclusiones del único AFIB del bloque
se registran como no estimables antes de ajustar, sin tomar sujetos de evaluación.

**25 de los 112 calibradores tienen pendiente negativa**. La transformación
invierte el orden de su score original; se registra expresamente y no se
presenta como una mejora genérica de confianza.

| Experto | Pendientes negativas / 8 ajustes |
| --- | --- |
| C2_43 | 1 |
| FCN_43 | 3 |
| FCN_44 | 1 |
| LGBM | 7 |
| SVM | 8 |
| TCN | 1 |
| TST | 4 |

Los scores acotados usan logit tras clipping a `[1e-6,1−1e-6]`; SVM conserva
su margen orientado sin logit. La regresión logística usa intercepto, L2,
C=1, sin pesos de clase, lbfgs, máximo 100 iteraciones y tolerancia 1e-6.
La muestra de ajuste AFIB es especialmente reducida en Q. Estas transformaciones
no constituyen calibración clínica validada. La [comparación de ponderaciones](e5b_comparacion_ponderaciones.md)
conserva candidatos seleccionados, pesos, diferencias entre repeticiones y
sensibilidades por participante.

## Presupuesto y revisión independiente

Consumo: **112 calibradores, 32 vectores proporcionales y 2.080 candidatos de
ponderación evaluados; cero inferencias de modelos base**. El diario contiene
2.224 trabajos completados. No se cargaron checkpoints, no se ejecutó RF,
recorrido completo 10/5, entrenamiento ni E6.

El auditor independiente reconstruyó **72.702 decisiones de 126 evaluaciones**,
los calibradores, pesos, métricas, candidatos y su enlace con el diario; verificó
47 fuentes y los trece checkpoints distintos. Resultado: `passed`.
Estas decisiones son reconstrucciones aritméticas archivadas, no 72.702
inferencias nuevas. Tolerancias congeladas: 1e-10 para scores y 1e-12 para métricas.

Tiempo medido por trabajos offline: calibración **0.400481 s** y evaluación
de candidatos **17.272899 s**. Son tiempos parciales de procesamiento
archivado medidos con `time.perf_counter`; no incluyen todo el recorrido de la
aplicación ni miden latencia de los modelos base. El coste integral y la
adquisición física no se han ensayado en esta campaña.

## Material local y reproducción

- Informe: `artifacts/tfg/e5b_comite_expertos/revision-20261109-01/informe_e5b.html`.
- Once figuras, cada una en SVG y PNG, en esa misma carpeta.
- Fuentes, calibradores, diario, errores y auditoría: `private/e5b-comite-expertos/revision-20261109-01/`.
- Generador: `ml/scripts/e5b_report.py`; consume recibos y exige un destino nuevo.

```bash
MPLCONFIGDIR=/tmp/e5b-mpl .venv-ritmos/bin/python -B ml/scripts/e5b_report.py \
  --run private/e5b-comite-expertos/revision-20261109-01 \
  --output artifacts/tfg/e5b_comite_expertos/otra_revision_nueva
```

La reproducción del informe no ajusta calibradores ni ejecuta modelos.
Los artefactos privados y las figuras no forman parte de Git. Un clon sin ellos
no dispone de la revisión archivada; no debe sustituirla por resultados simulados.

La conclusión para la memoria es: se estudiaron expertos heterogéneos y sus
errores complementarios, pero las combinaciones evaluadas no justificaron
sustituir el baseline. Se conservan los resultados negativos y se facilita su
inspección reproducible. No hay atribución fisiológica acreditada ni revisión
de Carlos realizada en esta entrega.
