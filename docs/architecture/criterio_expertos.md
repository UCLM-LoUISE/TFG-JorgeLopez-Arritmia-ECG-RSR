# Criterio de expertos · E5-C

El botón **Criterio de expertos** solicita inferencia real sobre el ECG activo.
Su única política combina cuatro bloques: V3, CNN C2, FCN y TCN. V3 aporta un
voto, calculado con sus tres CNN C1 y su umbral original. Los seis checkpoints
se cargan una vez por residente; cargar no ejecuta una predicción.

La política es un demostrador de investigación: no cumple conjuntamente los
criterios científicos de E5-C ni acredita superioridad frente a V3. Véanse el
[protocolo](../ml/e5c_protocolo_criterio_expertos.md) y los
[resultados](../ml/e5c_resultados_criterio_expertos.md).

## Recorrido de una ventana

1. `App` identifica la fuente MIT-BIH y la época de señal. El botón comprueba
   elegibilidad, prepara el residente y crea una sesión explícita.
2. `useMitbihLibrary` produce ventanas del criterio de 10 s, cada 10 s, mediante
   un productor separado de los perfiles V3 existentes. No modifica la vista
   de 5/8/10/20 s ni la longitud/cadencia elegida para V3.
3. `expertRequestWindow` proyecta el contrato mínimo sin referencia anotada.
   Registro, canal, reloj, época, ticks y amplitudes identifican el soporte.
4. El servicio Node valida sesión, generación, fuente, forma y duplicados.
   `expertCriterionExecutor` usa un proceso Python residente, sin bloquear el
   hilo HTTP/WebSocket ni aceptar pesos o umbrales del navegador.
5. Python verifica política, checkpoints, preparaciones y autoridad de lectura;
   reconstruye el soporte desde los `.hea/.dat` autorizados y comprueba las
   muestras recibidas. No abre `.atr`. Cada experto recibe su preparación
   original de las mismas 3.600 muestras MLII en mV a 360 Hz.
6. Los cuatro votos nativos se agregan con los pesos congelados. Se guardan
   scores, logits, pesos, contribuciones, identidades, hashes y tiempos reales.
   Node comprueba el resultado antes de entregarlo al panel.

Los expertos analizan conceptualmente el mismo segmento en ramas distintas;
la ejecución CPU actual recorre los checkpoints secuencialmente. No se afirma
paralelismo físico ni independencia estadística de las cuatro opiniones.

## Sesiones y finalización

Una operación activa y una cola acotada impiden crecimiento indefinido. Las
peticiones repetidas se identifican; no generan predicciones adicionales.
Cambiar fuente, buscar otro tiempo o detener invalida la generación anterior.
STOP cancela pendientes y el residente comprueba cancelación entre miembros;
un resultado tardío no se atribuye al nuevo ECG. Una parada cuya confirmación
falla queda visible como tal, con posibilidad de reintentar.

EOF normal termina de consumir ventanas completas pendientes. El remanente
incompleto no se rellena. Una parada explícita conserva la cancelación, sin
confundirse con EOF. El historial conserva intervalo y sesión; una decisión
antigua se presenta como histórica y consultarla no ejecuta modelos.

Un error o miembro ausente produce **No disponible**, sin sustituirlo por N ni
renormalizar pesos. Un empate exacto produce **No concluyente**. La referencia
anotada se conserva aparte para comparar, nunca para decidir.

## Disponibilidad y alcance

La fuente inicial compatible es Replay MIT-BIH MLII/mV/360 Hz con segmento y
salto de 10 s. Directo ADC y Replay ADC muestran incompatibilidad y no ejecutan
este criterio. La adquisición física no se ensaya en E5-C. La ruta V3 y la FC,
R-R, eventos estimados, mosaico, biblioteca y demostraciones E2 se conservan.

El servicio requiere los seis checkpoints y sus preparaciones locales, además
de la política verificada en
`private/e5c-criterio-expertos/revision-20261110-01/offline/policy.json`.
No se incluyen pesos ni evidencias privadas en Git. Si faltan, el frontend
sigue disponible y el criterio informa de la indisponibilidad; un clon de Git
por sí solo no incorpora los modelos. No se reconstruye una política distinta
silenciosamente. Las rutas y hashes están en `e5c_worker.py` y en los recibos.

El criterio no consume respuestas V3 de otra sesión: no existe un contrato de
caché común que acredite todos sus vínculos. Se reutilizan arquitectura,
preparación y reglas originales, pero se computan sus tres miembros dentro del
residente autenticado del criterio. El coste es seis forwards por ventana.

## Explicación e interfaz

El panel lateral deja visible el ECG y el control **Detener criterio**. Muestra
la decisión, el intervalo y los cuatro votos. El detalle explica pesos,
fiabilidad de ajuste, reglas nativas, score y aportaciones a ambas clases; no
ofrece selección de variantes ni edición de pesos. Los hashes y tiempos están
en un nivel técnico secundario.

Las masas de voto no son probabilidades clínicas. Las atribuciones del piloto
no superaron todos sus controles; no se muestran mapas en ventanas nuevas.
La [explicabilidad](../ml/e5c_explicabilidad_y_demo.md) documenta el resultado
negativo y mantiene pendiente la revisión experta.

El visor histórico E5-B se conserva en **Información técnica**, separado de la
inferencia recién ejecutada. Sus resultados y artefactos no se reescriben.

## Verificación limitada y reproducción

La campaña técnica usa `E5C_VERIFICATION_PROTOCOL` y
`E5C_VERIFICATION_LEDGER` conjuntamente. Un diario SQLite compartido reserva
las llamadas antes de cada forward; fallos y cancelaciones no devuelven cupo.
El máximo de esta entrega es 300, incluyendo controles de atribución. No se
deben lanzar de nuevo los scripts técnicos para consultar los resultados.

El estudio de métricas reutiliza predicciones históricas; la campaña técnica
compara salidas reales concretas con esas predicciones. Los fixtures prueban
errores, cola y estados de interfaz, pero no constituyen eficacia del modelo.
Los recibos finales distinguen cada nivel y las correcciones posteriores de
código, sin atribuir el código nuevo a ejecuciones antiguas.
