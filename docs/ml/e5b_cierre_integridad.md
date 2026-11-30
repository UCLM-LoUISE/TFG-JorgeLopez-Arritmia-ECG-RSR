# E5-B · integridad y cierre técnico del archivo

## Alcance y conservación

Este cierre parte de `f105fff93f367b1b8c71c3389b084473449841f9` en
`feat/comite-expertos-ritmo-e5b`. Conserva la campaña científica de
`f5b853ceac85ce69710d37f7750059c917790bab` y su conclusión: ninguna combinación
acredita el criterio prospectivo; **V3 continúa como clasificador operativo**.
Los pesos, calibradores, scores, métricas, umbrales y resultados originales no
se modifican. No hay nuevas inferencias, calibraciones, búsquedas de pesos,
entrenamientos, atribuciones, acceso al test reservado ni adquisición física.

Las evidencias nuevas se guardan separadas en:

```text
private/e5b-comite-expertos/revision-cierre-20261109/
```

El inventario previo registra el árbol inicialmente limpio y los hashes de
117 archivos originales, incluidas las copias del ZIP científico, además de
479 archivos versionados para revisar el alcance. Los intentos fallidos se
conservan junto a las verificaciones que los sustituyen; no se reescriben como
si hubiesen pasado. El ZIP original sigue en
`private/e5b-comite-expertos/E5B_evidencias_cientificas_2026-11-09.zip` y en el
Escritorio; no se reemplaza por un ZIP con código o recibos posteriores.

## Hallazgos y correcciones

1. Comprobar solo que el participante evaluado no estuviera en el ajuste era
   insuficiente. Ahora pesos y cada calibrador deben contener el conjunto
   autorizado exacto, sin participantes ausentes, adicionales o duplicados,
   incluidas las hojas jerárquicas. Se comprueba también el bloque de evaluación,
   la configuración, el identificador del calibrador y su procedencia.
2. El índice local podía ser modificado junto con sus hashes. El backend utiliza
   ahora un anclaje versionado independiente de los JSON servidos, contrastado
   con las copias originales. También coteja los campos de cada decisión con
   cohorte, manifiesto, calibradores y evaluaciones congelados.
3. La lectura y el análisis JSON síncronos bloqueaban el hilo HTTP. Se trasladan
   a un único worker con cola limitada y una configuración decodificada en caché,
   manteniendo las comprobaciones de integridad. Véase el
   [contrato técnico](../architecture/comite_expertos_archivo.md).
4. Contar modelos consultados como si todos influyesen en la suma confundía
   votos con pesos. El visor distingue inventario, predicciones disponibles,
   pesos positivos/cero, acuerdo descriptivo y decisión ponderada. Las familias
   y sus hojas tienen recuentos separados.
5. Pulsar otra vez el segmento seleccionado borraba el detalle sin volver a
   solicitarlo. La selección repetida conserva ahora el detalle y tiene una
   regresión específica.
6. La revisión del nuevo verificador Python detectó una sustitución de directorio
   entre comprobación y lectura. Se conserva su reproducción artificial y se
   endurece la apertura por descriptores de directorio; el hallazgo no implica
   que los archivos históricos hubieran sido alterados.

## Archivo científico comprobado

Se comprueban las **24 configuraciones completas y sus 13.848 decisiones**,
sin ejecutar modelos: doce configuraciones de `P_to_Q` con 509 decisiones cada
una y doce de `Q_to_P` con 645. Son doce estrategias sobre dos bloques, no
24 experimentos independientes ni 13.848 soportes independientes.

La población común sigue siendo 1.154 soportes de diez segundos: 1.019 N y
135 AFIB, ocho participantes, con AFIB en solo dos. El participante 203 aporta
126 soportes AFIB y el 217 aporta nueve. Se verifican identidad, canal, unidad,
reloj, ticks, referencia, disponibilidad, modelos y hashes declarados de trece
checkpoints, 112 calibradores históricos, scores nativos y transformados,
contribuciones, pesos, votos, resultado y métricas. No se abren checkpoints ni
se interpretan sus hashes como evidencia de una nueva ejecución.

El verificador `ml/scripts/e5b_verify_archive.py` utiliza la reconstrucción
aritmética independiente de `e5b_audit.py`, no importa el runner, el exportador
ni sus funciones de selección. Reproduce con los parámetros ya archivados; no
vuelve a estimarlos. Conserva tolerancias de `1e-10` en scores y `1e-12` en
métricas. La auditoría histórica de 126 evaluaciones y 72.702 decisiones
permanece como evidencia anterior; no se contabiliza como una campaña nueva.

## Qué acredita la cadena de integridad

| Evidencia | Comprobación |
| --- | --- |
| Protocolo y siete archivos científicos | Bytes contrastados con blobs del commit histórico `f5b853ce…` y hashes del manifiesto |
| Manifiesto y cohorte | Hash canónico Python y hash de bytes diferenciados; correspondencia con congelación y auditoría |
| Calibradores, candidatos, evaluaciones, resumen, diario y auditorías | Hashes completos y relaciones de identidad/procedencia |
| Índice y 24 archivos de decisiones | Inventario exacto, hashes de bytes completos, cada decisión y hoja |
| ZIP original preservado | 35 entradas relevantes contrastadas byte a byte, con hash del ZIP fijado antes de la revisión |

Hash canónico del manifiesto:
`b4ddf3827b8ac3a5f6fa8253c3ab45c592c3d04aefa4d43ccd7901871fc0be80`.
Hash de sus bytes:
`b3d5dbaba556f2c9a4956396296d26ec3399edf982c0a8626f206890d3d4d384`.
Hash del ZIP original:
`bc956ed8d5c7c6392083d5426841f0b97f370da65d4b640880686dae4f5e8fad`.

Esto acredita correspondencia reproducible con copias locales preservadas y
código histórico. El manifiesto no estaba guardado en Git. No existe firma
digital ni autoridad independiente que autentique estos datos; quien pudiera
alterar también el código de confianza y todas las copias excedería esa defensa.
El backend no acepta reemplazar su anclaje por parámetros HTTP o de entorno.

## Claridad del visor y límites visuales

El archivo contiene unanimidad N (10.791 decisiones), unanimidad AFIB (237),
mayoría N (2.586), mayoría AFIB (21) y empate (213). Estos recuentos incluyen
repeticiones entre configuraciones y no representan prevalencias de pacientes.
Se inspeccionan también discrepancias entre mayoría y decisión, varios pesos
positivos y los dos casos con concentración de pesos señalados en la revisión:

- `Q_to_P/C_flat/joint`: trece modelos evaluados, solo C2/44 con peso positivo.
- `Q_to_P/C_hier/joint`: siete bloques, solo la familia C2 con peso positivo;
  sus tres hojas conservan la media interna.

Los votos de peso cero se mantienen como información descriptiva. Los pesos
no son probabilidades de que cada modelo tenga razón. Valores no nulos muy
pequeños se muestran en notación científica y el panel técnico conserva las
cifras completas. El menor peso positivo del archivo real es aproximadamente
0,035714; no contiene expertos ausentes. Por ello los estados ausentes y pesos
de `1e-12` se verifican con fixtures artificiales expresamente identificados.

El navegador utiliza los componentes y el router productivos con archivos
históricos reales, sin residente V3 ni adquisición. Las comprobaciones de la
sesión operativa usan estados artificiales y regresiones de App: abrir/cerrar
no inicia modelos ni altera fuente, Replay, petición pendiente o historial.
Escape cierra y devuelve foco; STOP está disponible después de cerrar el modal.
No se afirma que un control situado detrás del modal sea pulsable mientras está
abierto. La cancelación y respuestas tardías no deben reabrirlo.

La revisión final conserva 30 comprobaciones y 29 capturas con archivo real,
más 16 comprobaciones y 13 capturas artificiales. Se revisan temas claro y
oscuro, 1366×768, 1920×1080, 390×844, teclado, foco y zoom nativo de Chrome
al 200 %. Las tablas anchas requieren desplazamiento horizontal local y el
diálogo desplazamiento vertical; no se afirma que todo quepa simultáneamente
en móvil. Los recibos y SHA están en `ui/summary.json` dentro de la revisión
derivada. Lint y build frontend pasan.

La interfaz conserva «Atribución a la señal no calculada», «Revisión sanitaria
pendiente» y «Resultado experimental archivado, no validado clínicamente».
E6 y E7 no se han iniciado.

## Rendimiento medido antes y después

El mismo arnés ejecutó tres procesos nuevos del servidor productivo por versión,
con MQTT desactivado y `ECG_ISOLATED_TEST=true`, sobre el mismo índice y los
archivos reales `P_to_Q/A/uniform` (5.017.554 bytes, 509 filas) y
`Q_to_P/C_flat/joint` (26.710.642 bytes, 645 filas). Cada proceso atendió
catálogo, listas, detalles y cuatro solicitudes simultáneas, mientras un sondeo
independiente solicitaba `/health`. Node 22.23.4, 16 CPU lógicas, 16.066.899.968
bytes de RAM. Los recibos conservan entradas, comandos, código y tiempos.

| Medida | Antes | Después |
| --- | ---: | ---: |
| Catálogo inicial, mediana de 3 | 2,81 ms | 403,68 ms |
| Primera lista pequeña, mediana de 3 | 42,48 ms | 47,84 ms |
| Primera lista grande, mediana de 3 | 186,36 ms | 215,74 ms |
| Lista grande con caché, mediana de 9 | 150,27 ms | 38,90 ms |
| Detalle con caché, mediana de 9 | 134,45 ms | 30,85 ms |
| Cuatro consultas simultáneas, rango de tiempo total en 3 repeticiones | 450,07–481,21 ms | 274,41–288,51 ms |
| `/health`, mediana observada | 133,22 ms | 1,25 ms |
| `/health`, máximo observado | 352,06 ms | 2,84 ms |
| Retraso máximo del event loop por proceso, rango | 422,31–451,41 ms | 10,72–11,03 ms |
| Pico RSS muestreado por proceso, rango | 292,27–346,46 MiB | 295,52–296,48 MiB |

El catálogo inicial es más lento: ahora comprueba los recibos y construye la
trazabilidad completa. La mejora principal consiste en evitar que ese trabajo
síncrono se ejecute en el hilo que atiende HTTP/WebSocket. Se conserva también
el coste del primer análisis de cada configuración; no se presenta como una
aceleración uniforme de todos los endpoints.

Microbenchmark de lectura/hash/JSON/contrato de filas, en ms (rangos de tres
lecturas; la validación adicional de procedencia sí está incluida en los
endpoints de la tabla anterior):

| Archivo / operación | Antes | Después |
| --- | ---: | ---: |
| Pequeño: lectura | 3,73–3,87 | 3,82–5,87 |
| Pequeño: SHA-256 | 2,55–2,58 | 2,54–2,60 |
| Pequeño: JSON.parse | 19,74–24,54 | 19,42–25,53 |
| Pequeño: contrato de filas | 4,73–4,97 | 6,11–6,54 |
| Grande: lectura | 20,19–20,40 | 20,57–21,05 |
| Grande: SHA-256 | 13,54–13,58 | 13,41–13,67 |
| Grande: JSON.parse | 103,08–139,92 | 102,73–141,10 |
| Grande: contrato de filas | 9,68–12,42 | 12,19–16,14 |

El RSS incluye el worker y es un máximo muestreado, no una cota garantizada.
El heap observado por la sonda pertenece al hilo principal. No se vació la
caché de disco del sistema ni se controló toda la carga externa del ordenador.
El muestreo de event loop tiene resolución de 10 ms. El sondeo de salud evita
solaparse consigo mismo: pudo tomar 30 muestras antes y 168 después; no son
dos muestras clínicas ni igual número de observaciones independientes.
Estas mediciones no acreditan adquisición física, carga conjunta con V3 ni
ausencia de contención CPU/memoria bajo cualquier carga. No se midió de nuevo
la latencia de modelos base.

Recibos definitivos: `performance/before.json`,
`performance/final-same-harness/after.json`, `performance/comparison-final.json`
y el mismo `performance/benchmark.cjs` (copia byte a byte en la subcarpeta final).
La primera medición posterior, `performance/after.json`, permanece conservada:
se repitió tras cerrar la recuperación de cola si falla el constructor del worker.
El servidor habitual no se modifica ni reinicia.

## Pruebas y reproducción

Las suites del cierre suman **1.478 pruebas distintas**: 258 Python (las 230
existentes de E5-A/E5-B y 28 del nuevo verificador), 746 frontend en 36 archivos
y 474 backend (131 del comité más 343 generales). Los subconjuntos, reintentos,
lecturas de archivo, capturas y mediciones HTTP no se suman de nuevo. Todas
estas pruebas automatizadas usan fixtures artificiales; la auditoría del
archivo y el navegador histórico se contabilizan separadamente. Se ejecutaron
en este cierre, sin reutilizar resultados de suites de la entrega anterior.

Las regresiones cubren los dos sentidos P/Q, poblaciones exactas y ordenadas de
forma distinta, duplicados, ausencias, extras, cruces en hojas, coherencia de
configuración, procedencia, rutas/symlinks, cambios durante lectura, caché,
cola y cierre del worker. Las regresiones frontend conservan filtros,
cancelación, respuestas tardías, familias, pesos cero/diminutos y sesión/STOP.

Para ejecutar las pruebas de contrato sin leer datos reales:

```bash
node backend/test/committeeArchive.test.js
node frontend/src/lib/committeeArchive.test.js
.venv-ritmos/bin/python -B -m unittest ml.tests.test_e5b_verify_archive -q
```

Para reproducir la verificación del archivo local, usando una salida nueva:

```bash
.venv-ritmos/bin/python -B -m ml.scripts.e5b_verify_archive \
  --campaign private/e5b-comite-expertos/revision-20261109-01 \
  --repo-root . \
  --original-zip private/e5b-comite-expertos/E5B_evidencias_cientificas_2026-11-09.zip \
  --expected-zip-sha256 bc956ed8d5c7c6392083d5426841f0b97f370da65d4b640880686dae4f5e8fad \
  --expected-manifest-sha256 b4ddf3827b8ac3a5f6fa8253c3ab45c592c3d04aefa4d43ccd7901871fc0be80 \
  --expected-index-sha256 705fc4b6054e0642725d18d9257bc66edbba3f39fa157e919f42ba71359c9167 \
  --historical-commit f5b853ceac85ce69710d37f7750059c917790bab \
  --output private/e5b-comite-expertos/revision-cierre-20261109/audit/reproduccion-nueva.json
```

El comando rechaza sobrescribir un recibo existente. El verificador produce
una nueva comprobación con hash de su código, sin atribuir ese código a recibos
históricos. Un clon sin evidencias privadas no puede reproducir la auditoría
real; las pruebas artificiales sí son autocontenidas y el visor informa de
indisponibilidad sin impedir el uso habitual de la aplicación.

## Integración pendiente

Se prepara un único commit local de este cierre sobre los dos commits de E5-B
ya conservados. La PR futura debe incluir la evaluación científica y el visor,
además de este endurecimiento; no debe anunciar un comité operativo nuevo.
E5-A (`bd2faf43b0a6fa094136bc1afe5bd5bacc7ec728`) sigue siendo dependencia
según las referencias locales consultadas: `develop` y `origin/develop` apuntan
a `715c0a0781f67caaf4ad614fe5709dc511dec96a`. La consulta remota de este cierre
falló por falta de autenticación, por lo que ese estado no se presenta como
estado actual de GitHub. Antes de publicar, verificar la dependencia y el diff
real hacia `develop`; no se hace push, PR ni merge durante este cierre.
