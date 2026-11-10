# E5-C · Cierre de integración y evidencias

E5-C añade un **Criterio de expertos** real, con una sola composición y una
decisión ponderada por segmento. Funciona como demostrador experimental en
Replay MIT-BIH MLII/mV/360 Hz, 10 s de contexto cada 10 s. No demuestra
superioridad sobre V3 ni cumple conjuntamente sus criterios exploratorios de
rendimiento. La implementación funcional y la aceptación científica son dos
conclusiones distintas.

## Base, composición y alcance

Rama `feat/criterio-expertos-unico-e5c`, creada desde E5-B
`5cc99df496717c561487315818f51dcd3e116f9a` con árbol y staging limpios.
E5-A/E5-B permanecen como antecedentes y dependencias; no se presupone que estén
fusionados en `develop`. No se publica ni fusiona ninguna PR en esta entrega.

El motor recarga seis checkpoints: las tres CNN C1 de V3, C2 seed42, FCN seed42
y TCN seed42. Son cuatro votos, con pesos 0,3414446023; 0,2877652277;
0,1372869937 y 0,2335031764. Se calcula `fiabilidad = macro-F1 × sensibilidad
AFIB` en P y se normaliza su suma. V3 conserva su media y umbral histórico;
los otros tres usan argmax de logits. No se calibra ni reajusta el corte global
0,5. Empate: no concluyente. Miembro ausente: no disponible, sin renormalizar.

Se excluyen duplicados C1/V1/V2, TST y los modelos G2 de baja sensibilidad
histórica; BiLSTM fallida, Andreotti y clasificadores de latidos no se convierten
en expertos de ritmo. C2 comparte diseño con C1: no son cuatro familias
estadísticamente independientes. El
[inventario E5-A](e5a_inventario_modelos_ritmo.md) conserva todos los candidatos,
incluidos los que no tienen una ruta de inferencia reproducible acreditada.

## Métricas y complementariedad

Descripción de las decisiones nativas sobre los mismos 1.154 soportes
históricos (1.019 N, 135 AFIB), sin nuevas inferencias:

| Bloque | Macro-F1 | Sensibilidad AFIB | FP | FN | Corrige errores V3 | Añade errores frente a V3 |
|---|---:|---:|---:|---:|---:|---:|
|V3|0,922407|0,918519|28|11|0|0|
|C2|0,916522|0,807407|12|26|22|21|
|FCN|0,695932|0,488889|82|69|25|137|
|TCN|0,612495|0,814815|296|25|12|294|

La complementariedad no garantiza una mejora: cada modelo puede corregir
errores y añadir otros. La descripción incluye datos usados para ajustar los
pesos, por lo que **no es la evaluación independiente del criterio**. No debe
compararse directamente esta macro-F1 de V3 con una cifra del comité calculada
solo en Q. El recibo derivado `report/native-models-descriptive.json` identifica
el mismo cohort congelado de E5-B y registra cero llamadas nuevas.

La comparación apropiada usa exactamente los mismos soportes en cada fila:

| Comparación | Criterio: macro-F1 / FP / FN | V3: macro-F1 / FP / FN |
|---|---|---|
|Principal: pesos de P, evaluar Q (509 ventanas)|0,720044 / 21 / 0|0,707741 / 23 / 0|
|Robustez: pesos de Q, evaluar P (645 ventanas)|0,930260 / 0 / 26|0,959817 / 5 / 11|

La aplicación usa exclusivamente los pesos de P. La segunda fila estudia la
robustez y no es otro modo de la interfaz. Q aporta solo nueve ventanas AFIB de
217; P aporta 126 de 203. La sensibilidad del criterio es 1,0 en la primera
comparación y 0,793651 en la segunda. Esta última aumenta los FN frente a V3.
Se mantienen ambos resultados y todos los errores por participante en los
[resultados científicos](e5c_resultados_criterio_expertos.md).

No se demuestra que el fallo histórico E5-B se debiese únicamente a los pesos:
cambian conjuntamente calibración, regla de decisión y distribución entre
participantes. Sus 25 calibradores con pendiente negativa y sus combinaciones
desfavorables se conservan. El estudio E5-C offline no repite las 2.080
evaluaciones históricas, no entrena y no consulta test reservado.

## Inferencia real, coste y límites

La paridad técnica recorrió siete soportes auténticos mediante el productor JS
y el residente Python: 28 comparaciones de votos/scores, todas concordantes;
diferencia absoluta máxima de score 1,1920929×10⁻⁷. Otra ruta invocó las clases y
preparaciones originales para dos soportes. Comparte esas implementaciones
científicas, pero no llama a `CommitteeResident`: es una comprobación de ruta,
no una segunda implementación independiente del algoritmo.

Se verificaron cinco ventanas reales desde la aplicación, conservando TN, TP,
FP, FN y desacuerdo; el primer TN y los cuatro siguientes tienen recibos
separados. Los problemas de arnés y la corrección de reinicio fraccionario de
Replay se conservan, sin repetir ventanas completadas. Las anotaciones no
entraron en ninguna predicción.

El total de la campaña es **225 forwards**, por debajo de 300: 42 de paridad,
12 de la ruta original, 30 en navegador y 141 del piloto de atribución. Este
último incluye 17 sobre una red aleatorizada, contados conservadoramente.
No hubo calentamientos. Cargar pesos ejecutó cero forwards. Los 135 backwards
de atribución no actualizaron parámetros.

En los siete casos de paridad, CPU con dos hilos de PyTorch: carga 3,154 s;
inferencia de los seis checkpoints 0,062–0,133 s por ventana; total residente,
incluidas verificaciones, 0,389–0,492 s. No se incluyen adquirir los diez
segundos de ECG ni transporte y renderizado. Una observación posterior del
residente aislado midió RSS 751.040 KiB y pico 758.880 KiB; los seis checkpoints
ocupan 2.371.913 bytes. No son un benchmark exhaustivo ni una garantía de
latencia. Los cinco hilos totales del proceso no equivalen a los dos hilos de
cómputo configurados en PyTorch.

Directo ADC y Replay ADC no ejecutan el nuevo criterio. La adquisición física
no se ensayó. V3, sus perfiles, FC/R-R, eventos, mosaico, biblioteca y E2
conservan su comportamiento. La cola es acotada; STOP, cambios de fuente y
respuestas tardías no generan una clasificación N de respaldo. EOF normal
drena las ventanas completas pendientes y descarta el remanente incompleto.

## Explicabilidad y UX

La explicación matemática muestra opiniones, pesos, fiabilidad, scores y
contribuciones reales. El piloto IG de C2 falló el control de aleatorización
(Pearson 0,727288 frente al límite absoluto 0,5). Ningún mapa se habilita online.
Se documenta el fallo, el refinamiento y las oclusiones en
[explicabilidad y demostración](e5c_explicabilidad_y_demo.md). Carlos no ha
revisado estos resultados; su valoración permanece pendiente.

El panel ofrece un único acceso **Criterio de expertos**, sin variantes ni
pesos editables. Sus detalles se despliegan sin modal sobre el ECG. La decisión
histórica conserva su intervalo y se identifica como anterior. El archivo E5-B
sigue disponible en Información técnica. Las capturas distinguen datos reales
de estados artificiales de error y espera.

## Rutas de entrega

Comprobaciones finales: **1.855 pruebas únicas**: 521 Python (26 módulos),
556 backend (15 archivos) y 778 frontend (38 archivos). Todas pasan sin
omisiones. No se suman las regresiones nuevas otra vez ni los reintentos.
Las suites usan fixtures artificiales; las 225 ejecuciones de la campaña real
se contabilizan aparte. Lint, build y `git diff --check` pasan. Build advierte
del paquete principal superior a 500 kB; no es un error de compilación.

Los inventarios antes/después de cada suite final coinciden. El verificador de
rutas originales se añadió después de la suite Python; tiene su propio recibo
técnico y revisión, y no se atribuye falsamente al inventario de esa suite.
Se revisaron los contratos de identidad, STOP y EOF ante fallo de escritura,
alias de peticiones y final de Replay durante la preparación. Los intentos
anteriores fallidos y las correcciones permanecen en los recibos.

Navegador: 1920×1080, 1366×768 y 390×844, temas claro/oscuro, zoom nativo 200 %,
teclado, foco y acceso a STOP. Se comprobó la aplicación real con cinco
segmentos y, por separado, estados artificiales de fallo/espera/EOF. Las
capturas reales preceden el último ajuste de alineación y la corrección EOF;
esas correcciones se revisaron después con la aplicación y respuestas
artificiales, sin repetir inferencias. En móvil o con zoom es necesario
desplazarse; esto no equivale a una certificación WCAG o validación sanitaria.

Los 261 archivos de evidencia histórica inventariados antes de E5-C conservan
su SHA-256. Los recibos de paridad y atribución originales mantienen el código
efectivamente ejecutado; las correcciones de metadatos de baseline y validación
de integridad se acreditan mediante recibos derivados. La comprobación de
hilos confirmó dos hilos PyTorch en los snapshots originales; el entorno de
arranque Node también se alineó a dos antes del navegador real.

- Evidencias y recibos: `private/e5c-criterio-expertos/revision-20261110-01/`.
- Figuras científicas SVG/PNG:
  `artifacts/tfg/e5c_criterio_expertos/revision-20261110-final/`.
- Figuras de votos, control negativo y tiempos:
  `artifacts/tfg/e5c_criterio_expertos/tecnica-20261110-final-v2/`.
- Capturas reales finales de la campaña:
  `private/e5c-criterio-expertos/revision-20261110-01/ui/real-1794268815991/`.
- Arquitectura y límites del servicio:
  [criterio_expertos.md](../architecture/criterio_expertos.md).

Estas carpetas de evidencia no se añaden a Git. Las figuras se obtienen de
recibos y predicciones conservados, sin ejecutar modelos de nuevo. La política
privada y los checkpoints son necesarios para activar la inferencia en otra
instalación; faltar un artefacto debe producir indisponibilidad explícita.

La utilidad académica está en el contrato reproducible, la comparación
exploratoria honesta, la explicación de desacuerdos y el control de resultados
incorrectos. No se afirma duración óptima, independencia del test, equivalencia
clínica ni superioridad por el mero hecho de usar más modelos.
