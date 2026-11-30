# E4-C2 · Uso de los cuatro perfiles de análisis

V3 utiliza tres redes CNN 1D C1 con los mismos pesos entrenados con diez
segundos. Los soportes de cinco y siete segundos son transferencia
experimental de esos pesos. Esta entrega permite elegir una longitud por
sesión; no mezcla las tres escalas ni introduce nuevos entrenamientos.

## Configuración

En **Configurar análisis → Perfil de análisis** se elige un par completo:

| Opción | ECG que recibe cada red | Nueva decisión | Primer soporte con inicio/origen cero |
| --- | --- | --- | --- |
| Segmento 10 s · Cada 10 s · referencia | 3600 muestras derivadas | Cada 10 s | `[0,10)` |
| Segmento 10 s · Cada 5 s · experimental | 3600 muestras derivadas | Cada 5 s | `[0,10)` |
| Segmento 7 s · Cada 5 s · experimental | 2520 muestras derivadas | Cada 5 s | `[3,10)` |
| Segmento 5 s · Cada 5 s · experimental | 1800 muestras derivadas | Cada 5 s | `[0,5)` |

La aplicación comienza con **10/10**. Cambiar la opción no inicia análisis ni
reproducción. Para siete segundos se espera al primer final de la rejilla
original de cinco segundos que contenga todo el soporte: no se promete una
respuesta a los siete segundos. En Directo o después de un recorte, seek o
inicio de sesión, la espera depende además de la posición original.

El ancho de gráfica **5, 8, 10 o 20 s** solo cambia lo que se ve. El refresco
de FC a **1 s** solo cambia la lectura visual de FC. Ninguno sustituye a la
duración y cadencia que aparecen en la configuración, el panel y el historial.

## Replay MIT-BIH

1. Arranca los servicios locales habituales y espera a que aparezca **V3
   preparada**. La precarga no clasifica ni inicia una sesión.
2. Entra en **Replay → MIT-BIH → Elegir registro → Demostraciones**.
3. Selecciona uno de los tramos E2 y pulsa **Abrir tramo**. Se mantienen los
   intervalos canónicos: caso N, registro 100 `[10,50)` s; caso AFIB, registro
   210 `[1120,1160)` s; caso mixto, registro 201 `[450,550)` s.
4. Abre **Configurar análisis**, elige uno de los cuatro perfiles y cierra el
   diálogo. El canal debe ser MLII; una fuente no compatible muestra el motivo
   y no habilita el perfil por el mero hecho de existir en la lista.
5. Pulsa **Iniciar sesión** y después **Reproducir/Reanudar**. La primera
   decisión llega cuando se ha cerrado un soporte completo de la rejilla.
6. En **Historial**, comprueba el intervalo y la política de cada resultado.
   **Referencia anotada** pertenece al dataset; **Resultado del modelo** es la
   predicción. Una ventana con transición puede contener varias referencias.

Abrir un registro completo desde **Disponibles** o **Todos** conserva el flujo
normal, sin aplicar un recorte E2. Las tres vistas de biblioteca permanecen
mutuamente excluyentes. Con poca altura o zoom puede ser necesario desplazarse
hasta los controles de apertura y configuración.

## Replay ADC y Directo

En **Replay → Capturas/CSV**, abre una captura archivada compatible, espera la
precarga, elige perfil, inicia manualmente la sesión y reproduce. El CSV no se
extiende para completar una cola. Al terminar el archivo, las ventanas
completas pendientes se drenan; una cola incompleta se informa por separado.

En **Directo**, la fuente debe aportar el contrato ADC existente: cuentas RAW,
canal A0, índices contiguos y reloj original. Tras recibir una identidad de
fuente válida, elige perfil e inicia la sesión. La clasificación es
prospectiva; no recupera señales anteriores a una parada o cambio como si
acabaran de adquirirse. Los 360 Hz de la preparación son una rejilla derivada,
no una certificación del muestreo físico.

La verificación E4-C2 de Directo utiliza mensajes originales archivados
enviados por un WebSocket local al hook real. No prueba MQTT físico ni una
adquisición humana nueva. Una captura ADC sin referencia independiente muestra
esa ausencia; sus resultados no se utilizan como etiquetas verdaderas.

## Detener, cambiar y volver a la referencia

Pulsa **Detener sesión** y espera su confirmación. Durante el inicio, sesión
activa, drenaje EOF o parada remota pendiente, el selector permanece bloqueado.
Después puedes elegir otro perfil y pulsar **Iniciar sesión** de nuevo.
El historial conserva la política y soporte originales de cada resultado.

Para volver a la referencia inicial, selecciona **Segmento 10 s · Cada 10 s ·
referencia** tras confirmar la parada. No es necesario borrar el historial.
La parada explícita cancela lo pendiente según el contrato vigente; el fin
normal de un archivo permite terminar sus ventanas completas antes del cierre.

## Evidencia y límites

La verificación con pesos originales completó **20 recorridos de interfaz** y
155 ensembles: tres casos MIT-BIH en cada perfil, Replay ADC en cada perfil y
Directo mediante WebSocket archivado en cada perfil. Las seis parejas de
paridad añadieron 12 ensembles. El total fue **167 ensembles / 501 invocaciones
de miembros**, dentro del techo 200/600, sin fallos de inferencia ni sesiones
abiertas al terminar esos recorridos.

| Fuente y recorrido real | 10/10 | 10/5 | 7/5 | 5/5 |
| --- | ---: | ---: | ---: | ---: |
| MIT-BIH, suma de los tres casos E2 | 18 | 33 | 33 | 36 |
| Replay ADC archivado | 3 | 5 | 5 | 6 |
| Directo por WebSocket local archivado | 2 | 4 | 5 | 5 |

Cada cifra es un número de ventanas ejecutadas y aceptadas por la web, no una
métrica de acierto. Los recibos confirman soporte, forma y hash de tensor,
preparación, tres miembros, sesión y perfil. El número menor de Directo se debe
al inicio prospectivo después del primer paquete y a la rejilla original.
La duración corta no se fabrica recortando después un tensor de diez segundos.

Las suites automatizadas superaron **1393 pruebas únicas**: 720 frontend, 343
backend y 330 Python. Las 81 regresiones añadidas están incluidas en esos
totales. Lint y build también pasaron. Los dobles HTTP y las redes artificiales
de las pruebas se distinguen de los 167 ensembles con checkpoints originales.

La revisión visual pasó ocho combinaciones de tema claro/oscuro, tamaños
1366×768 y 1920×1080, y zoom 100/200 %, además de teclado/foco y una comprobación
de pantalla completa. Al 100 % se emuló el viewport CSS; al 200 % se utilizó
zoom nativo de Chrome. Puede ser necesario desplazarse por el diálogo cuando
falta altura. Los veinte recorridos con inferencia real se probaron en oscuro
a 1366×768; la matriz visual adicional no repitió inferencias por tema/tamaño.
No hubo comprobación con proyector físico.

Un suplemento al 200 % comprobó en los dos temas y tamaños el acceso a
**Detener sesión**, **Configurar** e **Historial**, el bloqueo del selector
con una sesión preparada y su desbloqueo tras detenerla. Utilizó Replay
pausado, sin iniciar sesiones remotas ni ejecutar nuevas inferencias. Los
incidentes de automatización visual y sus correcciones quedan conservados
junto a los recibos; no requirieron modificar la aplicación.

Los recibos de esta entrega se conservan fuera de Git en
`artifacts/tfg/e4c2_web/`. Incluyen la matriz de fuentes y perfiles, contabilidad
real, paridades, logs, capturas y paquete de revisión. Los scripts de
verificación bloquean soportes no congelados y no repiten automáticamente una
operación fallida. El paquete excluye señales crudas y checkpoints.

La tabla de configuración describe el comportamiento implementado. El informe
final de verificación, con sus recibos, distingue pruebas artificiales, dobles
HTTP, ejecuciones reales, recorridos DOM y revisión visual. Los tiempos de
inferencia y transporte no equivalen a tiempo de detección clínica. No se
presenta el piloto E4-C1 ni las demostraciones de entrenamiento como eficacia
independiente de esta aplicación o del dispositivo.

La comparación con modelos entrenados específicamente para 5/7/10 s sigue
siendo otra entrega. El modelo conserva umbral, media, checkpoints y alcance
binario N/AFIB; una salida N no descarta otras alteraciones.

El cierre del 9 de noviembre de 2026 corrige la ayuda de resaltado y unifica
el nombre visible y accesible del selector como **Perfil de análisis**.
Se ejecutaron de nuevo las 724 pruebas frontend, incluidas cuatro regresiones
de presentación nuevas, lint y build. Se reutilizan las 343 pruebas backend
y 330 Python tras contrastar fuentes, configuración, dependencias declaradas
y versiones del entorno: el total es 1397 pruebas únicas, sin sumar otra vez
subconjuntos ni comprobaciones externas. La revisión del navegador utiliza
respuestas controladas y no ejecuta pesos entrenados. El ZIP y los recibos de
la verificación inicial se conservan intactos; el delta y las evidencias de
este cierre están en `artifacts/tfg/e4c2_web/closure_2026-11-09/`.
