# E4-C2 · Integración de longitudes reales en V3

Base de esta entrega: `ebc4c7d5dc11b60582cc8a1a52ea9e75232d964e`, en
`experiment/contextos-multiescala-e4c`. Extiende la integración E4-B; el piloto
E4-C1 y sus 17 archivos permanecen conservados. Esta integración transfiere los
mismos pesos entrenados con diez segundos a soportes de cinco y siete segundos.
No constituye entrenamiento por longitud ni comparación nueva de eficacia.

## Auditoría previa de dependencias

| Componente | Restricción observada en la base | Cambio de integración | Comprobación necesaria |
| --- | --- | --- | --- |
| Contrato compartido y capacidades | Dos políticas de diez segundos; identidades históricas | Contrato E4-C2 con cuatro pares exactos, preparación y representación por longitud; conservar referencias E4-B | Rechazo de pares arbitrarios, metadatos parciales y capacidades incompatibles |
| Productor MIT-BIH | Ventanas y primera posición calculadas con contexto de diez segundos | Materializar soporte real; alinear el final a la rejilla original | Recortes E2, índices nativos, 2520 muestras para siete segundos y extremos exactos |
| Consumidor ADC | Rejilla original y retención de antecedente, duración inicialmente fija | Duración variable dentro de los cuatro perfiles, sin cambiar reloj, valores o continuidad | Primera ventana 5/5; antecedente real; ausencia de amplitudes futuras; huecos y saturación |
| Cliente de inferencia | Sesión y certificado ligados a política de diez segundos | Vincular perfil completo en solicitud, sesión, respuesta e historial | Ninguna reutilización entre longitudes, bloqueo durante parada pendiente, inicio manual |
| Backend | Presupuesto y guardas construidos con diez segundos | Calcular número finito de soportes; confirmar perfil y validar antes del trabajador | Manipulación por API, origen, canal, unidad, presupuesto exacto y permisos locales |
| Trabajador Python | Guarda de forma 3600 y modelo original de diez segundos | Adaptador operativo E4-C2 y formas `[1,1800,1]`, `[1,2520,1]`, `[1,3600,1]` | Paridad, carga estricta, tres miembros inmutables, media y umbral exactos |
| Preparación E4-C1 | Guarda inicial de diez segundos por comparación pareada | Nueva guarda operativa que admite cinco segundos iniciales completos | No heredar espera de diez segundos en 5/5; igualdad numérica en soportes comunes |
| EOF, historial y resaltado | EOF drena ventanas completas; STOP invalida pendientes | Conservar ciclo de vida y mostrar duración real del soporte | EOF exacto/incompleto, penúltima respuesta retenida, última en cola, STOP y respuestas tardías |

## Contrato de soporte y preparación

Solo se admiten 10/10, 10/5, 7/5 y 5/5, expresados como duración/salto en
segundos. El perfil inicial continúa siendo 10/10. Un perfil ocupa una sesión;
las tres redes C1 reciben el mismo soporte de esa sesión y no tres longitudes.

Para alcance `[a,b)`, origen `o`, frecuencia del reloj `f`, duración `D=L·f`
y salto `H=S·f`, el primer final es
`e0 = o + ceil((a + D - o)/H)·H`. Los soportes son `[e-D,e)` para
`e=e0+k·H <= b`. El presupuesto es
`max(0,floor((b-e0)/H)+1)`. Con longitud diez segundos, la duración es múltiplo
de ambos saltos históricos y esta fórmula conserva su rejilla original.

Con inicio/origen cero, 7/5 produce `[3,10)`, `[8,15)`, `[13,20)`, y 5/5
produce `[0,5)`, `[5,10)`, `[10,15)`. La espera inicial depende de la fase
original, el inicio prospectivo y el cierre completo; no es una promesa de
latencia de detección. La escala visual 5/8/10/20 s y el refresco de FC a un
segundo son controles distintos.

MIT-BIH conserva MLII/mV, índices y reloj nativo de 360 Hz. ADC conserva
cuentas, índices y reloj en milisegundos. La rejilla derivada a 360 Hz genera
1800, 2520 o 3600 muestras; no certifica la frecuencia física ADC. Se filtra y
normaliza cada soporte por separado. No hay relleno, estiramiento ni recorte
posterior de un tensor ya preparado a diez segundos. El antecedente ADC debe
ser real, contiguo y de la misma identidad; las tolerancias de interpolación y
retención del borde permanecen sin ampliar.

`own_preparation_e4c2.py` reutiliza únicamente funciones numéricas puras del
módulo congelado `e4c1_preparation.py`; `own_worker_e4c2.py` utiliza el adaptador
de forma de `e4c1_model.py`, también inmutable. Estas dependencias se fijan por
hash en la identidad operativa. Ninguna importación productiva ejecuta el
piloto, consulta sus anotaciones seleccionadas o lee su protocolo/ledger.
Los resultados distinguen el paquete histórico, la preparación por longitud,
la representación, el adaptador y la política temporal.

Se mantienen CPU/FP32, evaluación sin gradientes y tres checkpoints originales
C1 (semillas 42/43/44). La combinación continúa siendo
`math.fsum(scores_AFIB)/3`, con `tau=0.21533401574318606`, comparación estricta
`>` y empate N. No se sustituye un miembro ausente por una media de dos redes.
La precarga no ejecuta forwards. La indisponibilidad no produce una clase N.

## Sesiones, referencias y cierre

La elección del perfil no inicia una sesión. Durante el inicio, actividad,
drenaje EOF o parada todavía no confirmada, no se puede cambiar de perfil.
La respuesta debe coincidir con fuente, reloj, canal, ejecución, sesión,
soporte y preparación que se confirmaron al iniciar. El backend calcula el
presupuesto y vuelve a comprobar la identidad antes de ejecutar miembros.

EOF conserva las ventanas completas pendientes y guarda su última respuesta
antes del cierre normal. La cola incompleta se informa aparte. Una parada
explícita, seek, cambio de fuente o desconexión mantiene su invalidación; no
se trata como EOF. Los registros anteriores conservan sus metadatos aunque
cambie la configuración posterior.

Las anotaciones son una referencia externa alineada sobre el soporte exacto;
se excluyen de la entrada del predictor. NOD y las demás etiquetas siguen
siendo referencias originales. Un soporte mixto no se convierte en una clase
adicional de la IA. El resaltado muestra la ventana realmente analizada y su
unión visual evita intensificar el relleno en solapamientos; sus bordes no
delimitan episodios clínicos.

## Verificación técnica y trazabilidad

El directorio local `artifacts/tfg/e4c2_web/`, ignorado por Git, conserva el
inventario inicial, protocolo, dry-run, recibos, logs y capturas. El inventario
comprueba los 17 archivos E4-C1, archivos científicos congelados, checkpoints y
evidencias anteriores contra sus identidades previas; no las redefine.

Solo se utilizan los recortes E2 100 MLII `[10,50)`, 210 MLII `[1120,1160)` y
201 MLII `[450,550)`, y la captura ADC original archivada de E4-B/C1. Los casos
E2 pertenecen a entrenamiento. ADC no tiene referencia independiente. El
test reservado, MQTT físico y adquisiciones humanas nuevas quedan fuera de
esta verificación.

El techo global es 200 ensembles / 600 invocaciones de miembros, incluidas
paridades e incidencias. La reserva durable se realiza antes de ejecutar y no
se devuelve por fallo. Las revisiones conservan la misma autoridad del diario;
no reinician el consumo. Se fija de antemano SHA exacto de tensor, igualdad de
clase y `atol=1e-7`, `rtol=1e-6` para logits/scores; una discrepancia detiene
esa comprobación. Los dobles HTTP y las redes artificiales se registran aparte
de las inferencias entrenadas.

Los resultados finales y límites de la revisión se documentan en la
[guía operativa](../ml/e4c2_guia_operativa.md). Los recibos, no esta descripción
de contratos, acreditan las rutas efectivamente ejecutadas. La espera de
contexto, el cómputo Python, el transporte y la disponibilidad DOM son medidas
distintas; no se restan relojes de procesos incompatibles.
