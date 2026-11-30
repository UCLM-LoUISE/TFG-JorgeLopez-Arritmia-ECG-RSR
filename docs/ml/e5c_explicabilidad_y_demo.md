# E5-C · Explicación verificable y demostración

## Cómo probar la aplicación

Con backend, frontend y artefactos locales disponibles:

1. Abre **Replay → MIT-BIH → Elegir registro**. En **Disponibles**, selecciona
   el registro completo 108 o 203, canal MLII. La biblioteca y sus tres vistas
   funcionan como antes; las demostraciones E2 no se han recortado ni cambiado.
2. La fuente compatible permite la preparación automática. Preparar los miembros
   no inicia una sesión ni calcula una predicción. No debes elegir modelos ni pesos.
3. Pulsa **Reproducir** si el ECG está pausado. Al avanzar la fuente se solicita
   el análisis automáticamente, salvo suspensión manual previa. El criterio espera
   diez segundos completos posteriores a la frontera de su sesión; el tiempo de
   cómputo se añade a ese contexto necesario.
4. Consulta la decisión y **¿Por qué esta decisión?**: votos, pesos,
   scores nativos, métricas de ajuste y contribuciones. La referencia anotada
   está en otro apartado y no entra en el modelo.
5. **Historial** permite consultar ventanas ya calculadas. **Detener análisis**
   en la tarjeta del Criterio suspende ese análisis sin detener el ECG ni V3.
   La suspensión persiste al cambiar de fuente y se levanta con **Reanudar análisis**.
   Consultar el historial no reinicia la sesión. Un seek o cambio de fuente invalida
   la asociación anterior; si no hay suspensión, el avance permite el rearme.

En Directo y Capturas/CSV no se ofrece la tarjeta operativa del Criterio, conforme
a la [decisión E5-D B](e5d_decision_final.md). Se conservan señal, FC, eventos y V3
según sus contratos. El alcance se explica en **Información técnica**.

Los siguientes ejemplos se eligieron **antes** de la comprobación real, desde
las salidas archivadas. Contienen aciertos y errores. Los ticks son los
originales a 360 Hz, intervalo semiabierto; iniciar una sesión en otra posición
puede producir otra alineación y no equivale a reproducir estos soportes.
La sesión automática toma su frontera del cursor vigente al iniciarse: cargar
un registro en el inicio de un caso no garantiza por sí solo reproducir sus ticks
exactos. Para verificar estos resultados, consulta los recibos y capturas
originales. Una nueva ejecución de los soportes exactos requiere el protocolo
y presupuesto correspondientes; esta guía no amplía su autorización.

| Registro | Tramo (s) | Ticks | Referencia | Criterio real | Observación |
|---|---|---|---|---|---|
|108|10–20|3600–7200|N|N|Cuatro votos N|
|108|50–60|18000–21600|N|N|TCN vota AFIB; apoyo AFIB 0,233503|
|108|1030–1040|370800–374400|N|AFIB|Falso positivo; C2 vota N|
|116|10–20|3600–7200|N|N|Comprobación en Q|
|203|10–20|3600–7200|AFIB|AFIB|FCN vota N; apoyo AFIB 0,862713|
|203|550–560|198000–201600|AFIB|N|Falso negativo compartido por los cuatro|
|217|810–820|291600–295200|AFIB|AFIB|Comprobación en Q; FCN y TCN votan N|

Los siete casos tienen paridad real Python/puente JS. La comprobación del
navegador es un subconjunto identificado en sus recibos; no se atribuye a todos
ellos una prueba visual real. 108 y 203 pertenecen al bloque usado para ajustar
pesos: sus ejemplos no son evaluación independiente. Un acuerdo unánime puede
equivocarse, como muestra el FN de 203.

## Dos niveles de explicación

La explicación matemática está completa: para cada experto se conserva el
score original, la regla que lo convierte en voto y la contribución
`peso × indicador(voto)`. La suma AFIB se compara con 0,5. No se interpreta la
masa resultante como una probabilidad clínica ni se cambia el resultado para
hacerlo coincidir con la mayoría de votos.

La atribución de señal es distinta: intenta medir la sensibilidad del modelo
a componentes de su entrada. No explica causalidad fisiológica. Se ensayó
Integrated Gradients en **C2**, sobre el tensor preparado de 3.600 muestras,
objetivo softmax AFIB y baseline cero en ese espacio. Ese cero no representa
un ECG sano. Las categorías TN/TP/FP/FN designan el resultado del criterio,
no necesariamente el de C2 por separado.

El protocolo fijó 16 intervalos de integración (17 forwards/backwards por
caso), refinamiento a 32 en TP, una inicialización aleatoria completa con
semilla 20261110 y cinco oclusiones de dos segundos en TP. No se entrenó ni se
repitió la selección para obtener mapas más atractivos.

| Caso | Error de completitud, con signo | Control de completitud |
|---|---:|---|
|TN|0,01561836|Cumple|
|TP|0,05147517|No cumple con 16 intervalos|
|FP|−0,00137088|Cumple|
|FN|0,00703227|Cumple|
|Desacuerdo|0,00170899|Cumple|

La tolerancia previa es `abs(error) ≤ 0,01 + 0,05 × abs(score_entrada −
score_baseline)`. El refinamiento TP reduce el error a 0,00164852 y conserva
similitud coseno 0,99943158. Sin embargo, al inicializar aleatoriamente toda la
red, la correlación de Pearson sigue siendo **0,72728759**, superior al máximo
absoluto 0,5 fijado. No supera el control de dependencia del modelo.

**Ningún mapa queda habilitado para la aplicación.** Se preservan los cinco
resultados, el refinamiento, el control fallido y las oclusiones. No se ofrece
una zona coloreada como explicación fiable ni se infiere ausencia de ondas P,
irregularidad clínica u otro motivo fisiológico a partir de estos números.
La oclusión mide respuesta a una intervención artificial y tampoco identifica
por sí sola una causa anatómica. Cada ventana nueva indica que la explicación
de la señal no está disponible para ese modelo.

El piloto consumió 141 forwards contados en el presupuesto compartido: 124
sobre el checkpoint entrenado y 17 sobre la red aleatorizada, contados de forma
conservadora. Hubo 135 backwards de atribución, sin optimización ni actualización
de pesos. El estudio offline de ponderación consumió cero forwards.

La implementación y los recibos originales se conservan en
`private/e5c-criterio-expertos/revision-20261110-01/technical/attribution-01/`.
Las correcciones posteriores de metadatos o guardas se registran por separado.
No se atribuyen retroactivamente a la ejecución original.

## Revisión experta futura

Estado: **revisión experta pendiente**. Carlos no ha aprobado estos resultados.
Una ficha futura debe conservar registro/canal/ticks, versión y recibo, ECG,
referencia aparte, votos, decisión, errores y preguntas del revisor. No se
rellena con una interpretación ficticia ni se ejecuta E6 completo en E5-C.

Este resultado negativo tiene utilidad académica: evita confundir un mapa
visualmente plausible con una explicación dependiente de los pesos aprendidos.
Referencias metodológicas: [Integrated Gradients](https://captum.ai/api/integrated_gradients.html)
y [Sanity Checks for Saliency Maps](https://proceedings.neurips.cc/paper/2018/hash/294a8ed24b1ad22ec2e7efea049b8737-Abstract.html).
