# Ventanas candidatas AFIB sobre el ECG

Implementación del 02/11/2026, rama `feat/resaltado-segmentos-arritmia`, desde
`develop` **70d033fec3ec1d0ce287f8b83e8ea12cab1b9f9d** (incluye PR #158 de modo claro).

## Comportamiento

Una salida AFIB ya aceptada por `inferenceClient` produce un fondo tenue,
límites temporales y la etiqueta **Posible AFIB**. El botón asociado abre el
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
- El fondo se dibuja antes de la curva. La etiqueta tiene una banda propia
  para no tapar morfología ni marcadores. Los bordes abiertos y ‹/› indican
  continuación fuera de la señal visible; el detalle siempre conserva el
  intervalo completo. El selector existente de 10/20 s amplía solo la vista.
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
Resultado final: **lint sin avisos, build correcto, 417 pruebas pasadas en 26
archivos, cero fallos**. `git diff --check` también pasa.
La suite incluye regresiones de consumidor, biblioteca, cliente/sesiones,
STOP y descarte tardío, FC, eventos, buffers, filtrado y replay.

Pruebas nuevas deterministas: selector y proyección a 360/1000 ticks/s,
`[10,20)` recortado a `[14,20)` en un viewport `[14,22)`, bindings incorrectos,
deduplicación, independencia de referencia, huecos, relojes no acreditados,
congelación, limpieza, RAW MQTT normalizado, cambio de tema/DPR/tamaño y
historial con capacidades ausentes. Los estados fabricados de estas pruebas
no son evidencia de eficacia del clasificador.

Revisión aislada de navegador: **11 comprobaciones, 13 PNG, 0 forwards nuevos**.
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
Entrega local revisable, sin commit de esta intervención, push ni merge.

## Demostración en la aplicación

1. Abrir una grabación permitida en Replay o un registro de desarrollo en MIT-BIH.
2. En **Configurar análisis**, seleccionar **CNN 1D multiescala · ensemble v3**.
   Cargar el modelo con los permisos vigentes y pulsar **Iniciar sesión**.
3. Reproducir. Una ventana completa necesita señal suficiente y una respuesta
   aceptada; no se anticipa su clasificación. No todo registro produce AFIB.
4. Si llega AFIB, observar **Posible AFIB** sobre su ventana original. Pulsar
   su botón —también con Tab y Espacio— para consultar el detalle.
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
