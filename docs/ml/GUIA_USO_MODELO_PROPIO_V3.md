# Uso local de la CNN 1D multiescala · ensemble v3

Actualizado el 05/11/2026: acceso a las demostraciones desde la biblioteca;
se conserva la preparación automática de E1 y el inicio de análisis explícito.
Integración académica local autorizada por el
prompt 05 y ajuste de presentación solicitado después por el autor.
La opción es **CNN 1D multiescala · ensemble v3**. Es aprendizaje profundo:
combina tres redes convolucionales residuales OwnRhythmNet C1 completas,
semillas 42/43/44 y épocas 6/5/13. Cada red tiene 54.634 parámetros; el conjunto,
163.902. No utiliza un Transformer. «v3» identifica la combinación y su política
de decisión, conservando los pesos originales. En **Configurar análisis → Qué
modelo se ejecuta** se puede consultar esta explicación durante la demostración.

## Arranque

Desde la raíz del proyecto, en dos terminales:

```bash
cd /home/jorgegmen/Documentos/GitHub/TFG-JorgeLopez-Arritmia-ECG-RSR
ECG_MQTT_DISABLED=true npm --prefix backend start
```

```bash
cd /home/jorgegmen/Documentos/GitHub/TFG-JorgeLopez-Arritmia-ECG-RSR
npm --prefix frontend run dev
```

Abre `http://localhost:5173`. El backend escucha por defecto en loopback:4000.
No arranques un segundo proceso en un puerto ocupado. El flag anterior impide
crear el puente MQTT y conserva el acceso a las capturas existentes. Es el modo
apropiado para demostrar Replay sin adquirir muestras nuevas. Omitirlo conserva
el arranque habitual MQTT del proyecto; su activación física corresponde al
usuario y a los requisitos de seguridad del prototipo.

El paquete operativo ya se ha creado localmente en
`ml/models/rhythm_v1/own_nafib_20261030_v3_local/`. Referencia los checkpoints
originales de `own_nafib_20261030_v1/C1_seed42`, `C1_seed43` y `C1_seed44`;
no hay que fabricar un único archivo de pesos. La exportación no carga modelos
ni clasifica. Para preparar un checkout local que todavía no tenga ese paquete,
con todos sus artefactos originales disponibles:

```bash
PYTHONPATH=ml/src .venv-ritmos/bin/python -B -m rhythm.own_export_v3 --root "$PWD"
```

Este comando es exclusivo: rechaza un destino existente; no borres el paquete ni
sus sesiones para volver a ejecutarlo. Los artefactos protegidos no se publican
como parte del código del repositorio.

## Preparación automática e inicio del análisis

1. Al abrir la aplicación, el modelo operativo inicial es
   **CNN 1D multiescala · ensemble v3**. La web solicita su preparación y
   muestra **Preparando V3…** hasta recibir confirmación del servicio.
2. **V3 preparada** significa que el residente ha cargado los tres miembros
   verificados en CPU/FP32, evaluación, batch 1 y cuatro hilos. La preparación
   no clasifica, inicia una sesión ni reproduce una captura. Puedes visualizar
   la señal mientras se prepara. Directo y Replay reutilizan el mismo residente.
3. En **Replay → MIT-BIH**, pulsa **Elegir registro (48)** y abre
   un registro de desarrollo permitido con canal MLII. Test y excluidos se
   rechazan. Para una captura, usa **Capturas / CSV** y la biblioteca de capturas
   o un archivo existente con tiempos e índices originales.
4. Con la fuente preparada, pulsa **Iniciar sesión** y después **Reproducir**.
   La primera salida espera un intervalo original completo de 10 s; no aparece
   al cargar el archivo ni se reconstruye desde predicciones guardadas.
5. Revisa la fuente, el intervalo y la versión de cada resultado. Puede aparecer
   N, AFIB o un motivo de indisponibilidad. Una ventana no válida no se sustituye
   por N. Los scores son una combinación experimental, no probabilidades clínicas.
6. Pulsa **Detener sesión** para parar la clasificación. Pausar Replay, cambiar
   fuente/modelo, hacer seek o cerrar la vista también invalida el contexto.

En **Directo**, espera a que haya una fuente identificada y compatible antes de
iniciar la sesión. La preparación no acredita la compatibilidad de un ADC o
CSV arbitrario. Si faltan pesos o el entorno, aparece un motivo de error y una
acción de reintento; el visor continúa disponible. No se selecciona el simulador
para ocultar el fallo. Una elección manual posterior de otro modelo prevalece
sobre respuestas tardías de la preparación de V3.

La preparación compartida continúa si se cierra una pestaña mientras otra
espera; tampoco se interrumpe una sesión activa por una consulta de preparación.
Una carga confirmada no elimina avisos de parada remota pendiente. Para el
contrato, pruebas y limitaciones de E1, véase
[precarga de V3 en Directo y Replay](../architecture/precarga_v3_directo_replay.md).

Si se interrumpe el trabajador o el servidor confirma el cierre de la sesión,
los resultados anteriores se conservan. Recuperar **V3 preparada** no reanuda
esa sesión: pulsa **Iniciar sesión** para crear una nueva. Un aviso de parada
sin confirmar continúa bloqueando el inicio hasta resolver esa situación.

## Iniciar otra sesión

### Frecuencia de análisis

En **Configurar análisis**, V3 ofrece **Cada 10 s · referencia** como opción
inicial y **Cada 5 s · experimental** cuando el servicio y la fuente lo
admiten. Cada decisión utiliza diez segundos completos de ECG. La opción de
cinco segundos utiliza ventanas solapadas y no garantiza detectar un cambio
de ritmo en cinco segundos. Esta elección es independiente de la actualización
visual de FC a un segundo y de la anchura visible de la gráfica.

Elige antes de iniciar la sesión. Para cambiar durante el uso, detén la sesión,
espera la confirmación y crea una nueva. Una parada remota pendiente bloquea el
cambio. El panel identifica la cadencia confirmada por el servidor; los
resultados anteriores conservan su política y su intervalo exacto.

La rejilla de MIT-BIH mantiene el origen cero. En un recorte no alineado, la
primera salida necesita el primer intervalo completo elegible, que puede
terminar después de los diez primeros segundos del recorte. En ADC se mantiene
el reloj original y sus verificaciones de continuidad. Un aviso de fuente
incompatible explica por qué no puede elegirse la opción de cinco segundos.

Para el contrato, presupuesto y comprobaciones por fuente, consulta
[cadencia opcional de V3](../architecture/cadencia_v3_5_10_e4b.md).

El final del archivo puede contener menos de diez segundos para la siguiente
ventana. Ese tramo incompleto no debe clasificarse ni convertirse en N; los
intervalos completos ya enviados deben terminar de recibirse antes del cierre
normal. **Detener sesión** es una acción diferente: cancela inmediatamente la
sesión y rechaza sus respuestas tardías.

La evidencia E4-B original separa 51 operaciones MIT-BIH mediante Chrome de 16
ADC dirigidas desde módulos; estas últimas no acreditan el EOF por la interfaz
ni una adquisición física. Las comprobaciones de EOF con respuestas controladas
son pruebas de integración del programa, sin ejecutar las redes. Ni estas ni
el WebSocket local comprobado con mensajes archivados acreditan eficacia clínica
o MQTT físico. Se ha comprobado por separado que ese transporte local de
Directo recibe las muestras y respeta STOP en ambas cadencias, con respuestas
de inferencia simuladas. La [nota de trazabilidad](../architecture/cadencia_v3_5_10_e4b.md#fe-de-erratas-identidad-del-protocolo-y-límites-de-la-evidencia)
explica los dos hashes del protocolo y el alcance de los recibos históricos.

Pulsa **Iniciar sesión** de nuevo y aporta nuevas ventanas mediante
**Reproducir**. No necesitas borrar archivos ni reiniciar presupuestos.
Si la fuente terminó, ese inicio reinicia el Replay antes de prepararlo.
Después de una pausa hay que iniciar explícitamente otra sesión para volver a
clasificar; reanudar el trazado por sí solo no reactiva la anterior.

El **Historial de intervalos** muestra los últimos 30 resultados recibidos de la
sesión de análisis actual. La cabecera identifica el registro MIT-BIH, la captura
de Replay o la sesión del dispositivo en Directo. Al detener el análisis o llegar
al final de la grabación, sus resultados siguen disponibles para consulta. Al
cambiar de fuente o iniciar otro análisis, el historial comienza vacío.
El registro técnico de las sesiones se conserva en
`private/own-nafib-v3-local/sessions/`. Cada miembro iniciado se registra antes
de ejecutarse, también si falla; las reservas interrumpidas permanecen visibles.
No se reutilizan campañas v1/v2/C142 ni el cupo condicional del prompt 03.
Cada archivo o registro tiene un alcance finito; Directo se delimita a 30 minutos
y requiere una nueva acción explícita para otra sesión. GET, carga y recarga de
página no inician clasificaciones automáticamente.

## Biblioteca MIT-BIH

Abre **Replay → MIT-BIH → Elegir registro (48)**. El diálogo empieza en
**Disponibles**; el mismo grupo permite cambiar a **Todos** o **Demostraciones**.
Solo se muestra el listado de la vista elegida. Busca por número de registro
dentro de esa vista; **Demostraciones** también admite nombre, canal, referencia
o intervalo. Para visualizar un registro completo, selecciónalo en
**Disponibles** o **Todos**, elige su canal y pulsa
**Abrir registro**. Esto también abre completos los registros 100, 210 y 201;
sus filas normales no aplican el recorte de una demostración.

Para un recorrido de E2, entra en **Demostraciones**, selecciona una fila de
**Tramos de demostración · Referencia anotada** y confirma con **Abrir tramo**.
El pie del diálogo permite
comprobar el registro, el canal MLII y el intervalo antes de abrirlo:

| Referencia del tramo | Registro | Intervalo original, final excluido |
|---|---|---|
| Ritmo N | 100 | 00:10–00:50 · [10, 50) s |
| AFIB | 210 | 18:40–19:20 · [1120, 1160) s |
| Mixto: N → AFIB → nodal → N | 201 | 07:30–09:10 · [450, 550) s |

Son referencias anotadas de entrenamiento; no garantizan la salida del modelo
ni describen todo el registro. Seleccionar una fila es provisional: cerrar con
**Cancelar**, la cruz o **Escape** sin confirmar conserva la fuente y la sesión.
Cambiar de vista, modificar la búsqueda o reabrir el diálogo exige seleccionar
otra vez una fila visible: no se abre una selección oculta de la vista anterior.
La apertura carga el tramo en pausa, con su reloj original, y lo identifica en
el monitor. Pulsa **Iniciar sesión** y **Reanudar** por separado para analizarlo
y reproducirlo. El recorrido termina en el límite del tramo.

**Disponibles (36)** limita el listado a los registros que pueden abrirse
localmente. **Todos (48)** permite consultar también los metadatos del test
reservado y de los excluidos: sus controles de apertura siguen deshabilitados.
El filtro no carga amplitudes ni concede permiso de inferencia. Se conserva para
facilitar una demostración sin mezclar los registros utilizables con los
reservados y para hacer visible la separación experimental ante el tribunal.

La base tiene 48 registros de 47 participantes: registro y participante no son
sinónimos. Esa información aparece como metadato discreto. La búsqueda, el
refresco y las tres vistas se agrupan. Con poca altura o zoom elevado, desplaza
el contenido hasta la selección y la acción de apertura; el pie no tapa las filas.

## Qué se conserva y qué se ha comprobado

La preparación científica original se aplica una vez; el mismo tensor llega a
los tres miembros. Se calcula exactamente
`math.fsum([float(s42), float(s43), float(s44)]) / 3.0`, con softmax AFIB CPU.
Se devuelve AFIB si el score es **mayor** que `0.21533401574318606`; la igualdad
corresponde a N. Un miembro ausente/fallido, STOP o una entrada inválida impiden
publicar una media parcial. El frontend no aplica otro umbral.

Verificación real fijada antes de cargar pesos: diez ventanas MIT-BIH de los
ocho registros de validación, dos capturas archivadas (017/019) por rutas offline
y HTTP y una ventana019 mediante el manejador Directo y WebSocket local.
**45 forwards de miembro completados en las rutas offline/HTTP**, con identidades y tensores exactos,
logits/scores contrastados con tolerancias absolutas/relativas de 1e-5 y clase
idéntica. La media usa exactamente los scores realmente obtenidos. No se han
calculado métricas clínicas nuevas ni reejecutado las 1.154 ventanas.

En la reproducción de019 se usaron sus recibos originales: 99 mensajes,
9,93 s de reproducción hasta el primer intervalo completo, con muestras,
tiempos e índices idénticos. No hubo suscripción MQTT ni adquisición humana.
El recorrido físico Directo no se ha ensayado en esta intervención.

Sobre 13 peticiones web fijadas: mediana de preparación **1,65 ms**, de los tres
forwards juntos **23,52 ms**, de combinación **0,073 ms** y HTTP **122,65 ms**;
máximo HTTP **132,97 ms**. La carga en frío fue de unos **3,3–3,4 s** en este
entorno. Son tiempos locales observados, no latencia física ADC→pantalla ni
una garantía universal. Acumular 10 s de señal es distinto del cálculo.

**Chrome real: PASS**, con React y el router productivos, servicios aislados en
loopback y los tres checkpoints originales. Los cuatro casos prefijados fueron
212 [10,20) s → N, 217 [810,820) s → AFIB y el primer intervalo original de la
captura archivada 017 en dos sesiones explícitas diferentes. Ambas ejecuciones
de 017 devolvieron AFIB; la captura no tiene anotación clínica y ese resultado
no demuestra que el sujeto tenga AFIB. Se comprobaron carga sin inferencia,
pausa, STOP explícito, cambio de fuente/modelo/modo, historial, nueva sesión y
ausencia de clasificación adicional al alternar el filtro visual.

Son **12 forwards adicionales de miembro en Chrome; 57 en total para esta
verificación**, 19 operaciones completas de tres redes. Las sesiones manuales
externas del autor se mantienen separadas. Los intentos anteriores de navegador
se conservan con sus fallos de automatización; no llegaron a enviar ventanas ni
consumieron forwards. El intento 05 completó el recorrido. No hubo OOM.

En los cuatro casos de Chrome, petición→actualización del DOM fue
127,8–278,1 ms (mediana 221,6 ms); HTTP 122,2–220,4 ms. Son medidas con
`performance.now()` dentro de la misma página y observación de su resultado,
acompañadas de capturas reales. A 2× cada intervalo de señal requiere 5 s de
reproducción; las cuatro respuestas llegaron antes del siguiente intervalo.
Los controles y el trazado siguieron utilizables. Esta comprobación breve no
mide FPS ni acredita estabilidad durante una grabación completa o una latencia
física ADC→pantalla.

La biblioteca pasó búsqueda, refresco, filtros 36/48, bloqueo de los 12 registros
no disponibles y ausencia de lectura de amplitudes al filtrar. Se inspeccionaron
capturas en tema claro y oscuro a 1440×1000 y en ventana compacta 720×500:
sin desbordamiento horizontal, pie visible y un único contenedor desplazable.
El tamaño compacto no se presenta como una prueba de zoom nativo al 200 %.

El RAW, la adquisición, el firmware, el dibujo del ECG, el filtro visual y el
cálculo de FC/eventos/R-R se conservan. Las regresiones verifican continuidad del
software; no acreditan exactitud fisiológica del estimador o los marcadores.

## Límite científico que sigue vigente

V3 obtuvo TN=991, FP=28, FN=11 y TP=124, macro-F1=0,9224070604 en 1.154 ventanas
de desarrollo reutilizado. **No cumplió FP≤20**. El análisis histórico permanece
`FP_TARGET_NOT_MET` y `selected_policy=null`. El paquete operativo nuevo existe
por la autorización técnica posterior; no convierte ese resultado en favorable.
No hay validación asistencial, de emergencias o de eficacia N/AFIB del dispositivo.
Una salida N no descarta otras alteraciones.

No se reentrenó, cambió el corte, abrió test ni utilizó Andreotti. Permanecen
D02 pendiente, #139 `FREEZE_BLOCKED`, #122 `NOT_PERFORMED/BLOCKED` y la investigación
R-R pendiente. Se conserva el resultado adverso C142 de AFIB clasificada como N.
Las evidencias internas de esta fase están en
`private/modelo-propio-v3-integracion-20261030/`; la carpeta de figuras para la
memoria no se ha vuelto a llenar con CSV/JSON/PDF/PNG.

## Estado histórico de integración, anterior a E1

Esta tabla conserva las comprobaciones de integración del 01/11. No son nuevas
inferencias ejecutadas para E1. La preparación del 03/11 tiene su propia
[verificación y medidas](../architecture/precarga_v3_directo_replay.md).

| Requisito | Evidencia y estado |
| --- | --- |
| Paquete, identidad, tres pesos y regla exacta | PASS: manifiesto propio, integridad y ejecuciones reales |
| Equivalencia de los casos fijados | PASS: 45 forwards offline/HTTP + 12 en Chrome |
| API, web, parada, nuevas sesiones e historial | PASS: fixtures y cuatro sesiones de navegador |
| Fuentes permitidas, test reservado, integridad | PASS: guardas artificiales, filtros reales de metadatos y hashes conservados |
| ECG, RAW, FC y eventos | Núcleo intacto; regresiones software PASS, exactitud fisiológica no certificada |
| Frontend final | 384 pruebas PASS; lint y build PASS (01/11/2026) |
| Backend / Python | Batería backend 305 PASS; contrato v3 final 10 PASS; Python v3 19 PASS |
| Directo físico nuevo | No realizado en esta fase; contrato verificado con grabación y cadencia original |

En aquel cierre, la carga y el inicio eran explícitos. Desde E1 la preparación
es automática y el inicio sigue siendo explícito. Ninguna de las comprobaciones
de preparación de E1 crea sesiones de análisis ni ejecuta clasificaciones.

Las métricas históricas, figuras SVG, tablas LaTeX y guion de defensa se conservan
como material local en `artifacts/tfg/defensa_n_afib_2026-11-01/README.md`.
Los paquetes de `artifacts/tfg/` están excluidos de Git por decisión del autor;
no son necesarios para ejecutar la aplicación. El repositorio conserva el código,
las pruebas, esta guía y los informes científicos ya versionados.
Las comparaciones identifican su población y no presentan v3 como el mejor
resultado absoluto de todos los ensayos ni como una evaluación de test.
