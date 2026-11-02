# Ventanas candidatas AFIB sobre el ECG

Implementación del 02/11/2026, rama `feat/resaltado-segmentos-arritmia`, desde
`develop` **70d033fec3ec1d0ce287f8b83e8ea12cab1b9f9d** (incluye PR #158 de modo claro).

## Comportamiento

Una salida AFIB ya aceptada por `inferenceClient` produce un fondo tenue y
límites temporales. La etiqueta **Posible AFIB** y el intervalo aparecen en
**Análisis de ritmo → En la gráfica**, en el panel lateral. Ese botón abre el
intervalo en el historial existente y lleva el foco a su tarjeta. Conserva
inicio/fin originales, duración, canal, fuente, modelo, versión, política y
score AFIB cuando su orden de clases está disponible. El score no se presenta
como probabilidad clínica.

El recuadro representa la ventana analítica semiaabierta `[inicio, fin)`, no
un episodio clínico ni sus límites temporales clínicos. Cada ventana permanece separada.
N, falta de resultado, señal incompatible y salidas artificiales no crean un
recuadro de arritmia. La leyenda aclara que ausencia de color no implica
normalidad ni análisis realizado. Las anotaciones de referencia mantienen su
presentación independiente y no deciden el color.

No se cambian pesos, preparación, umbral, FC, eventos, R-R, valores RAW ni
filtro visual. En particular, se conserva la clase que devuelve Python para
v3, incluso AFIB con score 0,30 y complemento N 0,70. No se aplica argmax ni
un umbral visual.

## Recorrido y correspondencia temporal

- `App.jsx` entrega solo `state.results`, el modelo seleccionado y contexto
  original de la fuente. No concatena `previousResults`. La selección se
  memoriza por resultados e identidades, no por cada contador de muestras.
- `analyticalConsumer.js` expone canal, escala de ticks y políticas que ya
  conoce. `mitbihLibrary.js` expone el mismo contexto desde la ventana original
  que entrega al cliente; lo conserva al pausar y lo retira al buscar/cambiar fuente.
- `arrhythmiaOverlay.js` proyecta la evidencia aceptada, sin sustituir los
  validadores HTTP. Exige correspondencia de fuente, época, reloj, canal,
  ejecución, ventana, modelo/versión/hash, políticas y sesión cuando existe.
  La falta de metadatos deja el resultado y un motivo en el historial.
- `EcgMonitor.jsx` usa el mismo viewport y transformación horizontal que la
  curva. Convierte ticks a milisegundos con la escala original, no con los
  360 Hz derivados del tensor. Recorta a muestras visibles y divide en los
  mismos huecos que el trazado. Si una vista tiene desplazamiento temporal,
  exige evidencia original concordante y desplazamiento constante por tramo;
  no utiliza tiempos generados o ajustados como anclas.
- El fondo se dibuja antes de la curva. No hay texto encima de la señal ni una
  banda reservada para etiquetas o botones debajo de la gráfica. Los bordes
  abiertos y **vista parcial** en el panel indican continuación fuera de la
  señal visible; el detalle conserva el intervalo completo. El selector
  existente de 10/20 s amplía solo la vista.
- El monitor comunica solo las claves visibles y parcialmente visibles, junto
  al contexto, cuando cambian. El panel las cruza con la selección y resultados
  actuales. Una proyección obsoleta, un buffer vacío o un resultado retirado no
  reintroducen un botón. No se crea otra colección de resultados.
- `InferencePanel.jsx` reutiliza su historial acotado. Una pérdida de
  capacidades del servicio no borra la clase aceptada de la tarjeta; sin
  identidad suficiente no se permite dibujar una posición aproximada.

Un resultado tardío conserva su tiempo original. Si salió de pantalla,
permanece solo en el historial: no mueve el directo ni colorea el presente.
STOP, pausa y EOF conservan evidencia ya aceptada sobre la misma señal; las
guardas existentes siguen rechazando respuestas canceladas. Una sesión nueva
no hereda marcas. La congelación usa muestras, contexto y viewport congelados,
incluidos resultados tardíos de ese mismo contexto. Borrar la señal elimina
el resaltado aunque la generación de inferencia no cambie. Seek no solicita
inferencias para reconstruir marcas. No se añade almacenamiento de señal.

## Verificación y evidencia

Comandos desde `frontend/`: `npm run lint`, `npm run build`, `npm test`.
Resultado tras la adaptación de vistas: **lint sin avisos, build correcto, 442 pruebas pasadas en 27
archivos, cero fallos**. `git diff --check` también pasa.
La suite incluye regresiones de consumidor, biblioteca, cliente/sesiones,
STOP y descarte tardío, FC, eventos, buffers, filtrado y replay.

Pruebas nuevas deterministas: selector y proyección a 360/1000 ticks/s,
`[10,20)` recortado a `[14,20)` en un viewport `[14,22)`, bindings incorrectos,
deduplicación, independencia de referencia, huecos, relojes no acreditados,
congelación, limpieza, RAW MQTT normalizado, cambio de tema/DPR/tamaño y
historial con capacidades ausentes. Los estados fabricados de estas pruebas
no son evidencia de eficacia del clasificador.

Revisión inicial aislada de navegador: **11 comprobaciones, 13 PNG, 0 forwards nuevos**.
Se ejecutan los componentes de producción `EcgMonitor` e `InferencePanel`
con pares de señal original/respuesta **reales archivados**, revalidados por
`validateInferenceResponse`; no se simula una inferencia recién ejecutada.

| Evidencia archivada | Intervalo original | Salida conservada |
| --- | --- | --- |
| MIT-BIH 217, MLII | 810–820 s, 360 ticks/s | AFIB; score 0,3020842373371124 |
| MIT-BIH 212, MLII | 10–20 s, 360 ticks/s | N; sin recuadro |
| Captura local 017, A0 | 61,958–71,958 s, 1000 ticks/s | AFIB; sin referencia clínica independiente |

Archivo de origen local: `private/modelo-propio-v3-integracion-20261030/browser-05/checks.json`.
SHA-256: `6147aedbb5b9961529a2e8c7db399e965a16176e0f9f3196d9503537f3b756c0`.
No se abrió el test reservado ni se inició adquisición humana o entrenamiento.

Se comprobaron claro/oscuro, 1366 y 1920 px, zoom nativo 100/200 %, teclado,
detalle, recorte, pausa, EOF y limpieza. Contrastes medidos contra fondos
compuestos reales: texto del botón 7,31:1 claro / 7,24:1 oscuro; contorno
7,55:1 claro / 7,18:1 oscuro. Cancelación/STOP reales se verifican en las
pruebas del cliente; la revisión del navegador no abre una sesión de backend.
Los procesos aislados de Chrome/Vite y el payload temporal se retiran al terminar.

Informe técnico local: `private/segmentos-arritmia-20261102/`.
Capturas y guía: `artifacts/tfg/segmentos_arritmia_2026-11-02/` (excluido de Git).
El frontend funciona sin esas carpetas; los recursos de ejecución están en Git.
La implementación inicial consta en `896e666`. El ajuste posterior del panel
lateral se deja revisable sin nuevo commit, push ni merge.

### Ajuste de espacio del 02/11/2026

Se retiran el botón inferior, la banda superior de 28 px y la leyenda inferior.
La explicación queda en **Análisis de ritmo → Sobre el resaltado**. El acceso
al detalle está debajo del nombre del modelo, admite teclado y conserva el
foco en el intervalo seleccionado del historial.

En la revisión aislada de los componentes de producción a 1366×900, tanto en
claro como en oscuro, el canvas pasa de 589 a 667 px de alto y el área útil de
señal de 521 a 627 px: **106 px recuperados**. La altura permanece constante
al pasar de un resultado AFIB a N; la clasificación ya no cambia la escala
vertical mediante una reserva de espacio para texto. Son medidas de esa
revisión aislada, no de todas las disposiciones de la aplicación.

Evidencia nueva: `private/segmentos-arritmia-20261102/browser-evidence-sidebar.json`
y `artifacts/tfg/segmentos_arritmia_2026-11-02/ajuste_panel_lateral/`.
La nueva pasada consta de **13 comprobaciones, 13 PNG y 0 forwards**; verifica
clic, teclado, foco en el resultado y zoom 200 % sin desbordamiento. Contraste
del texto del botón lateral: **7,31:1 claro / 6,37:1 oscuro**. Las pruebas añaden
visibilidad deduplicada, descarte de contexto obsoleto o resultados retirados y
apertura del intervalo original conservado. Registro de la suite completa:
`private/segmentos-arritmia-20261102/sidebar-tests.log`.
Se conserva la evidencia anterior para comparar. La revisión del detector y
sus límites se documenta en [auditoría del modelo](../ml/auditoria_detector_v3_2026-11-02.md).

### Adaptación a vistas de 5, 8, 10 y 20 s

El panel distingue **Análisis: 10 s** del tamaño actual de **Vista**. La
duración seleccionada en el visor no altera la entrada ni la decisión de la
CNN. Cada tarjeta lateral conserva el intervalo analizado completo e incorpora
una barra que representa su extensión original; las partes coloreadas son
exclusivamente los fragmentos que están dibujados sobre señal visible. El
texto **Visible: ≈6 de 10 s** describe esa cobertura, no un score o probabilidad.

Ejemplo con resultado `[10,20)` y extremo derecho del visor en 22 s:

| Vista | Rango del visor | Parte visible del resultado |
| --- | --- | --- |
| 5 s | 17–22 s | 17–20 s: 3 s |
| 8 s | 14–22 s | 14–20 s: 6 s |
| 10 s | 12–22 s | 12–20 s: 8 s |
| 20 s | 2–22 s | 10–20 s: 10 s |

Por tanto, seleccionar 10 s no garantiza ver completo un intervalo de 10 s:
también deben coincidir sus posiciones temporales y estar disponible su señal.
Una vista de 20 s puede cruzar tres ventanas analíticas, y una de 5 s puede
cruzar dos. Se muestran todas las candidatas visibles en orden temporal,
conservando cada resultado como tarjeta independiente y sin unir episodios.

`arrhythmiaVisibility.js` resume la proyección existente, une solo fragmentos
solapados o contiguos de la misma identidad y conserva los huecos. Los tiempos
siguen siendo los del reloj original. La firma de publicación agrupa pequeños
avances en intervalos de 100 ms, sin redondear las coordenadas del canvas ni los
datos del resultado. Cambiar fuente, tamaño de vista, claves o contacto con los
bordes actualiza la información; no se acumula un historial nuevo. Los textos
redondeados no se utilizan para decidir si una ventana está completa.

La barra es decorativa para lectores de pantalla; su descripción textual se
asocia al botón de detalle. La explicación permanece en **Sobre el resaltado**.
No se añade ninguna fila al área del ECG, no se adelanta la predicción al
presente ni se ejecutan inferencias por cambiar entre 5/8/10/20 s.

Verificación: 16 pruebas del resumen de cobertura y regresiones del canvas y
panel para las cuatro vistas, varios intervalos, huecos, orden, deduplicación,
contexto y foco. La suite completa suma 442 pruebas en 27 archivos, sin fallos.
Registro local: `private/segmentos-arritmia-20261102/adaptive-tests.log`.
La revisión de navegador suma **12 comprobaciones y 15 PNG**, con 0 forwards;
reutiliza señal y resultados reales archivados, no una inferencia nueva.
En las ocho combinaciones de tema y duración a 1366×900 el canvas conserva
667 px de alto (627 px de área útil). Se comprueban además 1920 px, zoom
200 %, N y pendiente sin candidato y detalle con los 10 s originales.

La evidencia real de 217 contiene solo 810–819,997222 s de señal: al elegir
20 s no se inventan muestras para llenar la vista. La cobertura real máxima
es 9,997222 s, aunque el texto redondeado muestre ≈10; se conserva **vista
parcial**. Los casos con tres resultados y huecos se verifican por separado
con geometría fabricada para pruebas, sin presentarla como eficacia del modelo.
Evidencia: `private/segmentos-arritmia-20261102/browser-evidence-adaptive.json`.
Imágenes: `artifacts/tfg/segmentos_arritmia_2026-11-02/vistas_adaptativas/`.

## Demostración en la aplicación

1. Abrir una grabación permitida en Replay o un registro de desarrollo en MIT-BIH.
2. En **Configurar análisis**, seleccionar **CNN 1D multiescala · ensemble v3**.
   Cargar el modelo con los permisos vigentes y pulsar **Iniciar sesión**.
3. Reproducir. Una ventana completa necesita señal suficiente y una respuesta
   aceptada; no se anticipa su clasificación. No todo registro produce AFIB.
4. Si llega AFIB, observar el recuadro sobre su ventana original. En el panel
   **Análisis de ritmo → En la gráfica**, pulsar **Posible AFIB** —también con
   Tab y Espacio— para consultar el detalle.
5. Pausar o detener la sesión. Los resultados aceptados se pueden inspeccionar
   sobre la señal que aún permanece visible. Ampliar a 10/20 s ayuda a verlos.
   Una ventana fuera del buffer conserva detalle textual, no una curva inventada.

Las capturas archivadas sirven para explicar la función sin consumir inferencias.
Esta intervención no mide macro-F1 ni demuestra exactitud clínica, detección
de todas las arritmias o localización exacta de episodios.

Referencias de contexto: [MIT-BIH](https://physionet.org/content/mitdb/1.0.0/),
[anotaciones PhysioNet](https://archive.physionet.org/physiobank/annotations.shtml),
[calibración de redes](https://proceedings.mlr.press/v70/guo17a.html) y
[WCAG: uso del color](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html).
