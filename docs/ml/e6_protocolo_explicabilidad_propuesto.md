# E6 · Protocolo mínimo de explicabilidad propuesto

Fecha: 09/11/2026. Versión propuesta: `e6_v3_ig_occlusion/0.1.0`.
**NO EJECUTADO. No autoriza operaciones con modelos entrenados.**
El presupuesto consumido por E5-A para esta propuesta es cero.

## Objetivo y alcance

Comprobar si una atribución temporal de la salida de V3 puede ofrecer una
explicación computacional verificable en cuatro casos de desarrollo.
Se conserva V3 aun si E5-B no encuentra una combinación mejor. No se
busca demostrar eficacia clínica ni estimar una duración óptima.

Modelo: los tres C1 de V3, semillas 42/43/44, con los mismos checkpoints,
preparación a diez segundos y media uniforme. Umbral histórico intacto:
`0.21533401574318606`, comparación estricta `>` para AFIB.
Condición única propuesta: entrada de 10 s y rejilla de decisión de 5 s.
No se fusionan longitudes ni se explican ensembles hipotéticos.

## Selección y preregistro

1. Reutilizar las cuatro identidades de las fichas reales E5-A. La regla
   será el primer caso por `(record_id, start_tick, end_tick, job_id)` de
   cada categoría TN, TP, FP y FN en resultados completos de validación
   E4-C3, longitud 10 s, soporte N/AFIB puro. No usar apariencia del ECG,
   claridad del mapa ni desacuerdo para sustituir casos.
2. Congelar el listado, hashes de recibos, referencias y soportes antes
   de abrir señales autorizadas o cargar pesos para E6. Registrar los
   scores de miembros y sus desacuerdos; no exigir que discrepen.
3. Si falta una categoría o la verificación de una identidad falla,
   conservar su ausencia o fallo; no buscar otro caso para ocultarlo.
4. Una señal no valorable por el experto mantiene ese resultado y su
   lugar en la serie. La revisión admite también otros ritmos e
   indeterminación, aunque el clasificador tenga dos clases.

Las fichas reales generadas en E5-A fijan las siguientes identidades,
leídas de recibos archivados, sin abrir su señal:

| Categoría | Registro / canal / split | Tramo original, segundos | ID de recibo |
| --- | --- | --- | --- |
| N correcto (TN) | 108 / MLII / validation | 5–15 | `common:108:5400:10` |
| AFIB correcto (TP) | 203 / MLII / validation | 5–15 | `common:203:5400:10` |
| Falso positivo (FP) | 108 / MLII / validation | 1030–1040 | `common:108:374400:10` |
| Falso negativo (FN) | 203 / MLII / validation | 215–225 | `common:203:81000:10` |

Recibo de selección local:
`private/e5a-auditoria-ensemble/revision-20261109-01/trace/trace-cards.json`.
Ficha legible:
`artifacts/tfg/e5a_ensemble_explicabilidad/revision-20261109-01/fichas_trazabilidad.html`.
Estas cuatro fichas no contienen atribuciones ni dictámenes sanitarios.
Solo dos registros aparecen por la regla de selección; es una inspección
mínima de software, no cobertura representativa de todos los participantes.

Se trata de selección para inspección del desarrollo, no de evaluación
independiente. La validación conocida fue reutilizada y solo dos
participantes aportan AFIB. El test reservado queda fuera de selección,
comparación, baselines y revisión. El primer piloto propuesto usa solo
MIT-BIH MLII, mV, 360 Hz. ADC queda pendiente de un protocolo propio:
cuentas ADC sin calibrar no se presentan como mV y no se hereda una
conclusión clínica desde MIT-BIH.

## Función, tensor y preservación

Antes de autorizar el piloto se probará el adaptador solo con funciones y
redes artificiales: IG exacto de una función lineal, signo y completitud,
linealidad de la media de tres miembros, identidad del soporte, rechazo
de rutas sin gradiente y contabilidad que detecte forwards auxiliares o
reservas agotadas. Esas pruebas no cargarán checkpoints ni demostrarán
fidelidad del modelo real.

El objetivo es `p_i(AFIB | x) = softmax(logits_i(x))[1]` y la media
`S(x) = suma(p_i)/3`. No se inventa un logit conjunto ni se deriva el
escalón de clasificación. El tensor preparado tiene forma `(1,3600,1)`.
La atribución tiene un valor firmado por muestra y miembro.

La ruta operativa y el adaptador multiescala tienen modos sin gradientes;
se crearía **una ruta experimental separada**, sin cambios en los workers.
Usaría el cálculo histórico a 10 s, `eval()`, parámetros congelados,
entrada con gradientes y ninguna llamada a optimizador. BatchNorm y
Dropout permanecen en evaluación. La media diferenciable se forma con
tensores; la decisión publicada se reconstruye siempre con `math.fsum`
según la política histórica.

Antes de explicar cada caso:

- Verificar fuente, reloj, canal, versión, split, `[inicio,fin)`, hash de
  preparación, tensor y checkpoint frente al recibo archivado.
- Comparar un pase de la ruta de referencia a diez segundos con el
  adaptador. Exigir identidad de preparación/tensor, clase idéntica y
  error absoluto de score de cada miembro y ensemble `≤ 1e-6`.
- Una diferencia de clase alrededor del umbral es fallo aunque el error
  de score cumpla la tolerancia. No retocar pesos, preparación o umbral.
- Registrar hashes de parámetros y buffers antes y después; solo las
  copias explícitas de controles se pueden aleatorizar. El modelo original
  no recibe actualizaciones y conserva sus buffers exactamente.

## Método principal: Integrated Gradients

Usar IG con multiplicador de entrada (`multiply_by_inputs=True`) y
cuadratura Gauss-Legendre. Para el baseline principal se calculan **32 y
64 nodos**, sin aumentar después por ensayo y error. Para el secundario,
solo 64. Los tres miembros usan idéntico soporte, referencia y nodos.
Se muestran mapas individuales y su media; no se suma su valor absoluto
antes de combinar porque se perdería el signo de las contribuciones.

Baselines congelados en el espacio del tensor, sin nueva preparación:

- **B0:** vector cero de la misma forma. Es referencia analítica del
  tensor normalizado; no se denomina ECG normal ni ausencia de enfermedad.
- **B1:** promedio móvil uniforme de 361 muestras del mismo tensor, con
  180 muestras de reflexión en cada extremo, sin acceder a señal exterior.
  No se vuelve a normalizar. Es una referencia suavizada analítica, no
  una señal real alternativa ni una actividad auricular conocida.

Explicar el RAW y volver a filtrar/normalizar queda fuera del piloto.
No se trasladan los valores a causalidad fisiológica; el filtro causal
introduce retardo y la normalización usa la ventana completa.

## Control complementario: oclusión temporal

Dividir los 10 s en **20 celdas contiguas de 0,5 s**, 180 muestras cada
una. Sustituir una celda cada vez por B0 en el tensor preparado. Registrar
`S(x) − S(x_ocluido)` y el cambio por miembro. Reutilizar el score base
ya calculado, sin pases ocultos. No renormalizar tras la sustitución.

Comparar con la suma firmada de IG en cada celda, incluyendo todas las
celdas, no solo las visualmente destacadas. Las de menor atribución
sirven de zonas de control; no generan ensayos adicionales. Las
interacciones, discontinuidades de oclusión y señales fuera de
distribución limitan la lectura; no se interpreta una caída del score
como una lesión fisiológica causada por esa zona.

## Controles, medidas y criterios técnicos propuestos

Todos los criterios siguientes son **propuestos**, no criterios de
Carlos ni estándares clínicos. Se congelarán antes de ejecutar.

| Control | Procedimiento fijo | Criterio y tratamiento |
| --- | --- | --- |
| Identidad y paridad | Tabla anterior, por caso y miembro | Cualquier identidad distinta o clase diferente bloquea la atribución |
| Finitud | Scores, gradientes y mapas completos | NaN/Inf, forma incorrecta o miembro ausente: fallo; nunca mapa cero de sustitución |
| Completitud | `abs(suma(IG) − (p(x) − p(b)))`, por miembro y en la media | Exigir `≤ 0,001 + 0,01 × abs(p(x) − p(b))` a 64 nodos |
| Convergencia | Diferencia L1 entre mapas B0 de 32/64 nodos dividida por `max(norm_L1(IG64),1e-12)` | Exigir `≤ 0,10`; si ambos mapas son nulos, declarar resultado no informativo, no explicación satisfactoria |
| Repetibilidad | Repetir B0/64 solo en el primer caso por identidad | Diferencia máxima por muestra `≤ 1e-6`, mismos parámetros/buffers |
| Baseline | Mostrar B0/64 y B1/64, completitud y correlación de rangos firmados | Reportar sensibilidad; correlación no estimable o `< 0,5`: evidencia dependiente de referencia, sin elegir a posteriori el mapa más atractivo |
| Perturbación pequeña | Para cada caso `x' = x + 0,01 sin(2π·5·k/360)`, fase cero, sin renormalizar; IG B0/64 | Si cambia clase, `abs(ΔS)>0,02` o correlación de rangos `<0,8`, marcar inestable ante este control. Es perturbación sintética en unidades normalizadas, no adquisición nueva |
| Dependencia de parámetros | Dos copias por miembro: (a) clasificador aleatorizado; (b) todas las capas Conv/Linear y BatchNorm reinicializadas con su receta. Semilla fija `20261109` antes de crear cada condición, registrada por miembro | IG B0/64; informar correlación firmada y absoluta. Mapas idénticos o correlación absoluta `≥0,95` son señal de control no superado. Un resultado menor no prueba fidelidad clínica |
| Oclusión y zonas de control | Veinte celdas por caso y miembro | Informar correlación entre IG agregado y caída de score. Si no se estima o es `≤0`, señalar evidencia insuficiente; conservar todas las celdas |
| Fuera de distribución | Guardar scores de B0/B1, rangos del tensor y notas de perturbación | Baselines/oclusiones son referencias analíticas; no afirmar que representan ECG fisiológicamente plausible |

La correlación usa Spearman, rangos con promedio en empates; entradas
constantes producen **no estimable**, nunca cero fabricado. Un fallo
no modifica la clasificación original: la ficha pasa a «fallo de
verificación», «evidencia insuficiente» o «no disponible», según proceda.
No se amplía el número de pasos, semillas o perturbaciones hasta lograr
un mapa favorable. Los resultados se revisan todos, incluidos errores.

## Presupuesto propuesto, no consumido

Una unidad forward significa evaluar **una entrada en un miembro**;
una backward significa derivar una salida de un miembro respecto a una
entrada. Un batch cuenta tantos elementos como contenga. Las operaciones
auxiliares de completitud también cuentan. La referencia original y el
adaptador se contabilizan por separado. No hay pasos de entrenamiento.

| Operación | Cálculo | Forwards de miembro | Backwards de entrada |
| --- | --- | ---: | ---: |
| Paridad, ruta de referencia | 4 casos × 3 miembros | 12 | 0 |
| Adaptador: extremos `x`, B0 y B1, cacheados | 4 × 3 × 3 | 36 | 0 |
| IG B0, 32 y 64 nodos | 4 × 3 × (32 + 64) | 1.152 | 1.152 |
| IG B1, 64 nodos | 4 × 3 × 64 | 768 | 768 |
| Perturbación: extremo `x'` | 4 × 3 | 12 | 0 |
| Perturbación: IG B0/64 | 4 × 3 × 64 | 768 | 768 |
| Oclusiones B0, 20 celdas | 4 × 3 × 20 | 240 | 0 |
| Repetibilidad B0/64, un caso | 1 × 3 × 64 | 192 | 192 |
| **Subtotal pesos originales** | | **3.180** | **2.880** |
| Copias aleatorizadas: extremos `x`, B0 | 4 × 3 × 2 condiciones × 2 extremos | 48 | 0 |
| Copias aleatorizadas: IG B0/64 | 4 × 3 × 2 × 64 | 1.536 | 1.536 |
| **Techo total con controles** | | **4.764** | **4.416** |

Los controles aleatorizados se incluyen en el techo aun cuando algunos
parámetros ya no sean entrenados. Como equivalencia contable, son 1.588
grupos de tres forwards y 1.472 grupos de tres backwards; **no** son
1.588 inferencias clínicas independientes ni mediciones de tiempo.

El cálculo de completitud reutiliza los extremos cacheados identificados
por modelo, tensor y baseline. Si la biblioteca realiza internamente
otros forwards, deben interceptarse/reservarse en el ledger; esta tabla
no permite ocultarlos como «explicador». Implementar el cálculo de delta
externo desde ese caché evita llamadas duplicadas. Toda reserva ocurre
antes de ejecutar y los fallos consumen presupuesto; no se reintentan
automáticamente. Si la implementación requiere más, el protocolo se
revisa antes de ejecutar, sin aumentar el techo sobre la marcha.

Propuesta de recursos: CPU, float32, cuatro hilos, miembros secuenciales,
microbatch máximo de cuatro nodos por miembro, máximo 2 GiB de RSS del
proceso y 60 minutos de ejecución. Son **límites**, no costes medidos.
Tiempo y memoria actuales de E6: **no medidos**. Se reservan antes del
primer forward y se registran fases, pasos, extremos, copias, fallos y
tiempos reales en un ledger persistente. No iniciar un nodo adicional
si no cabe en el presupuesto. No descargar pesos, reiniciar servicios,
usar MQTT ni adquirir señales humanas.

## Material para revisión de Carlos

Preparar cuatro fichas enlazadas por identidad, con el formulario de
[revisión experta](e6_ficha_revision_experta.md). Primera pasada: segmento
sin decisión, scores, mapa ni referencia anotada mostrados; registrar lo
que realmente pudo ver, no declarar cegamiento si se rompe. Segunda:
mostrar salida, mapas con su estado técnico y después referencia
anotada, conservando la primera valoración. Registrar fechas y orden.

Interpretación del ritmo, plausibilidad de la explicación, fidelidad
computacional y claridad visual tienen campos separados. No asignar
respuestas ni aprobación de antemano, ni enviar materiales sin solicitud.
Si la revisión modifica el explicador o el modelo, esos casos son de
desarrollo. Una revisión individual no constituye consenso sanitario.

## Integración visual futura y estados

El rectángulo de clasificación seguirá representando el soporte de una
decisión. Un futuro mapa firmado de atribución tendrá una escala y leyenda
distintas, evitando cubrir la curva, y permitirá ver baseline y método.
El color del mapa no sustituirá la referencia anotada ni el estado de
calidad. No se diseña o modifica la web en E5-A.

Estados: **disponible**, **no calculado**, **no compatible**, **evidencia
insuficiente**, **pendiente de revisión experta**, **fallo de verificación**.
«Disponible» exige controles técnicos conservados; no equivale a
validación clínica. Un error o ausencia produce un campo explícito,
nunca texto clínico generado para rellenarlo.

Las fichas, informes de controles y hashes deben quedar en una revisión
nueva, sin sobrescribir E4 o E5-A. Un paquete compartible incluiría
figuras autorizadas, metadatos y límites, sin RAW, checkpoints ni
credenciales. La ejecución futura necesita autorización explícita,
prerregistro completo y pruebas artificiales favorables.

## Fuentes del diseño

- [Sundararajan, Taly y Yan, 2017](https://proceedings.mlr.press/v70/sundararajan17a.html): fundamento de IG.
- [Captum IG](https://captum.ai/api/integrated_gradients.html): cuadratura, baselines y delta de completitud.
- [Captum Occlusion](https://captum.ai/api/occlusion.html): perturbación de regiones.
- [Adebayo et al., 2018](https://arxiv.org/abs/1810.03292): comprobaciones de dependencia de parámetros; sus resultados en otros dominios no validan este ECG.

Los tamaños, baselines, tolerancias, casos y presupuesto de este documento
son una propuesta técnica específica del proyecto, no valores clínicos
derivados de esas publicaciones. No se ha ejecutado E6.
