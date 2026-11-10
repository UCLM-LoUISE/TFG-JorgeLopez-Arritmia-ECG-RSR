# E5-C · Resultados del criterio de expertos

El comité fijo conserva los cuatro bloques V3, C2 seed42, FCN seed42 y TCN
seed42, y usa sus decisiones nativas. **No cumple los criterios exploratorios
congelados en ambas direcciones**; se conserva como comparación y demostración
experimental, sin afirmar superioridad frente a V3 ni validación clínica.

## Procedencia y significado de las cifras

El cálculo se ejecutó sobre predicciones archivadas y verificadas E5-B:
1154 soportes de diez segundos, de ocho participantes de validación MIT-BIH.
No se ejecutó ningún checkpoint, entrenamiento, calibración ni búsqueda de
pesos para producir estas tablas. El protocolo se guardó antes de calcular las
dos direcciones y permanece intacto. La nueva verificación del motor real tiene
recibos y presupuesto separados; no se suma a esta evaluación como nuevos casos.

Las predicciones nativas archivadas de C2, FCN y TCN coinciden con su score AFIB
mayor que0,5 en los1154 casos (cero discrepancias observadas). Esto no sustituye
su regla original: el motor usa **argmax de logits**, porque el redondeo de
softmax puede empatar dos logits diferentes. V3 conserva su media de tres
scores y el umbral estricto original0,21533401574318606.

## Única política utilizada por la aplicación

La fiabilidad es `macro-F1 × sensibilidad_AFIB`, calculada solo en P. Cada
fiabilidad se divide por su suma. No se ajustaron pesos después de conocer Q.
Los porcentajes siguientes se redondean solo para exponerlos:

| Bloque | Peso operativo | Checkpoints |
|---|---:|---:|
| V3: ensemble de tres CNN C1 |34,1445%|3|
| CNN C2 dilatada, seed42 |28,7765%|1|
| FCN, seed42 |13,7287%|1|
| TCN, seed42 |23,3503%|1|

V3 cuenta como un voto; sus tres miembros no reciben votos adicionales. La
masa AFIB es la suma de pesos cuyos votos son AFIB. No es una probabilidad
clínica. Masa mayor que0,5: AFIB; menor: N; igualdad: no concluyente. La ausencia
de cualquier bloque impide emitir una clasificación global y no renormaliza
los restantes. La referencia anotada queda fuera del motor de inferencia.

## Comparación primaria: ajustar en P, evaluar en Q

P:108,118,209,203;645 ventanas,519 N y126 AFIB. Q:116,212,233,217;509 ventanas,
500 N y9 AFIB. Los dos bloques, P y Q, contienen cuatro participantes cada uno
y son disjuntos entre ajuste y evaluación, aunque toda la validación se había reutilizado durante
el desarrollo histórico.

| Sistema | Macro-F1 | Sensibilidad AFIB | FP | FN |
|---|---:|---:|---:|---:|
| Comité, pesos ajustados en P |0,720044|1,000000|21|0|
| V3 original |0,707741|1,000000|23|0|
| C2 seed42 |0,793927|1,000000|12|0|
| FCN seed42 |0,495040|0,000000|1|9|
| TCN seed42 |0,413594|0,000000|141|9|

Matriz del comité: filas N/AFIB, columnas N/AFIB:
`[[479,21],[0,9]]`. Cobertura100%, precisión AFIB0,300000, especificidad0,958000,
accuracy0,958743. Los falsos positivos corresponden a116 (3) y233 (18);212
aporta179 N acertados y217 aporta9 AFIB acertados. La ausencia de FN en solo
nueve ventanas de un participante no demuestra seguridad ni generalización.
La macro-F1 queda por debajo del mínimo0,80 congelado.

## Robustez: ajustar en Q, evaluar en P

Esta dirección **no cambia la política operativa** y no se eligió entre ambas
por el resultado. La fórmula predefinida asigna pesos0 a FCN y TCN porque ambos
tienen sensibilidad AFIB0 en Q; V3 obtiene0,47130336964897834 y C2 obtiene
0,5286966303510217. No es una selección posterior de modelos: es una consecuencia
de la fórmula y de la fragilidad de Q. En esta dirección C2 puede determinar el
voto global; se informa esta concentración, sin describirla como consenso fuerte.

| Sistema | Macro-F1 | Sensibilidad AFIB | FP | FN |
|---|---:|---:|---:|---:|
| Comité, pesos ajustados en Q |0,930260|0,793651|0|26|
| V3 original |0,959817|0,912698|5|11|
| C2 seed42 |0,930260|0,793651|0|26|
| FCN seed42 |0,672437|0,523810|81|60|
| TCN seed42 |0,686224|0,873016|155|16|

Matriz del comité: `[[519,0],[26,100]]`. Cobertura100%, precisión AFIB1,000000,
especificidad1,000000, accuracy0,959690. Los26 FN pertenecen a203. No cumple la
sensibilidad mínima0,80 ni la exigencia de no aumentar FN respecto a V3.
La diferencia entre203 y217 indica heterogeneidad de esta muestra, sin
identificar por sí sola una causa fisiológica o un fallo de calibración.

No se combina esta dirección con la primaria para simular una única política
validada: sus pesos son diferentes. Tampoco se presenta la aplicación de pesos
P a los1154 casos como resultado independiente, porque incluye645 casos de
ajuste. La macro-F1 por participante no es estimable aquí: cada uno aporta una
sola clase en esta cohorte común.

## Diagnóstico histórico y límites

E5-B conservó25 ajustes con pendiente negativa y usó puntuaciones calibradas
con decisión a0,5; E5-C utiliza votos nativos sin calibración. Orientación,
prevalencia, participantes y regla de decisión pueden afectar al resultado;
esta comparación no aísla causalmente cada factor. Mantener todos los modelos
disponibles tampoco asegura una mejora: la capacidad de corregir errores de
otro modelo coexiste con errores nuevos.

Los pesos base siguen entrenados con segmentos de10 s. No se demuestra una
duración óptima, eficacia en ADC/Directo ni adquisición física en esta entrega.
Los resultados de la verificación técnica posterior acreditan funcionamiento
de software y paridad sobre casos concretos, no amplían la población científica.
La atribución de señal, si se entrega, tendrá su protocolo y recibos propios;
no equivale a una explicación clínica. La revisión experta por Carlos sigue
pendiente.

## Archivos conservados

Dentro de `private/e5c-criterio-expertos/revision-20261110-01/offline/`:

- `protocol.json`: congelación previa, SHA-256
  `ba156aa25b5e854f9a4159aa0f935c27cf6b80f1286878501fbe2e1a6351e20c`.
- `policy.json`: única política P, SHA-256 de bytes
  `fac5e49f361323417e23952e4e898dfa6ddcf46ab19439f786fdc4055024f487`.
- `results.json`: decisiones por soporte, tablas, individuos y criterios.
- `receipt.json`: hashes de entradas, implementación y salidas originales.

Código: `ml/scripts/e5c_study.py` y `ml/src/rhythm/e5c_committee.py`.
Las fases `freeze` y `evaluate` rechazan sobrescribir sus salidas; el resultado
original no se regenera sobre la carpeta existente. Los archivos de evidencia,
señales y checkpoints no se añaden a Git.
