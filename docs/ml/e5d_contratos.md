# E5-D: contratos de admisión, transporte y ejecución

El cierre E5-D adopta la **decisión B: Criterio de expertos operativo exclusivamente para MIT-BIH**. Las capturas disponibles no acreditan actualmente la cadena física necesaria para ejecutar los cuatro expertos sobre el dispositivo. La política MIT-BIH, sus cuatro expertos, seis checkpoints, ponderaciones y preparaciones se conservan.

La infraestructura experimental de dispositivo permanece en el repositorio, inactiva en la aplicación. Ni configurar un registro físico o presupuesto mediante variables de entorno ni enviar identificadores de perfil desde HTTP permite habilitarla. Servicio y ejecutor requieren, de forma independiente, `researchDeviceEnabled === true` por inyección programática explícita; esta opción se utiliza en los bancos de pruebas artificiales y no se expone como control del producto. Su activación futura sobre señales reales requiere una nueva entrega autorizada y evidencia suficiente.

El servicio anuncia `operational_scope: mitbih_only` y `device_admission: research_inactive`. Las fuentes `capture_replay` y `live` reciben `expert_mitbih_only` antes de consultar el registro, cargar pesos o crear sesiones. La inspección diagnóstica de muestras originales continúa disponible sin inferencia. ECG, V3 experimental, FC/R-R, eventos, capturas y transporte mantienen sus rutas existentes.

## Autoridad local y perfil físico

En un banco de investigación habilitado explícitamente, el registro obtiene la autoridad de `E5D_DEVICE_REGISTRY` (ruta relativa dentro de `private/`) y `E5D_DEVICE_REGISTRY_SHA256` (SHA-256 de sus bytes). Estas variables describen la autoridad del experimento; **no habilitan la ruta operativa**. No existe un endpoint para aprobar perfiles desde React. El hash verifica integridad respecto a la decisión del operador local; no es una firma externa de autenticidad.

El documento `e5d_physical_registry/1` contiene:

- `profiles`: identificador, ruta privada y hash de cada perfil.
- `bindings`: `source_type`, `source_ref`, `signal_epoch_id`, `clock_id`, `channel_ref`, `device_id`, `device_session_id`, `firmware_build_id`, `capture_sha256`, `hardware_id`, `hardware_revision`, `profile_id`, `start_tick`, `end_tick` y `grid_origin_tick`.

Cada fuente debe coincidir con una sola vinculación. El hash de captura es obligatorio para `capture_replay` y nulo para `live`. Los límites autorizados no pueden ampliarse desde la interfaz. Un cambio de circuito, firmware, captura, reloj o época requiere la correspondiente evidencia y vinculación; una calibración nueva no se atribuye a capturas antiguas por semejanza visual.

Cada perfil `e5d_physical_profile/1` identifica hardware, revisión y firmware; conexión de electrodos y derivación documentadas; conversión afín medida, polaridad, rangos válidos; límites de continuidad, frecuencia y jitter; respuesta instrumental caracterizada; instrumento, fecha, incertidumbre y evidencias privadas con hash. La revisión de dominio debe incluir las cuatro preparaciones: `C1-original`, `C2-original`, `FCN-training-global` y `TCN-original-mV`.

Dentro de ese banco, `research_admitted` es necesario para admitir la fuente; por sí solo no habilita la aplicación. Los estados previos (`uncalibrated`, `calibration_pending`, `physically_characterized`, `technically_compatible`) tampoco autorizan una sesión. Una plantilla incompleta, perfil alterado, evidencia ausente o `fixture: true` se rechaza en producción. Las pruebas permiten perfiles artificiales mediante otra inyección explícita en su proceso; no existe una variable de entorno que convierta esos perfiles en calibración real.

Node y Python vuelven a verificar registro, perfil y evidencias. Los lectores limitan tamaño y rechazan enlaces simbólicos, rutas fuera del espacio privado y cambios de archivo durante la lectura. La autoridad se comprueba al preparar, iniciar, enviar, ejecutar y publicar, para impedir que una revocación tardía conserve una decisión visible.

## Contratos HTTP

Se reutilizan `/api/research/expert-criterion/source-readiness`, `/prepare`, `/sessions`, `/sessions/:id/windows`, `/sessions/:id/eof`, `/sessions/:id/history` y `DELETE /sessions/:id`. Se conservan la restricción local, defensa frente a llamadas entre sitios, tamaño máximo y proyección de campos. No hay selección de pesos ni rutas de checkpoints en los cuerpos HTTP.

La fuente de dispositivo declara los identificadores originales, canal `A0` en `ADC_count`, reloj observado de 1.000 ticks/s y `device_identity` con `device_id`, `device_session_id`, `firmware_build_id` y `capture_sha256`. La frecuencia nominal de 200 Hz no se convierte en una afirmación de uniformidad. Una identidad ausente no se rellena con un valor inventado.

`source-readiness` no carga redes, no realiza inferencias ni crea sesiones. En la aplicación devuelve para CSV y Directo `source_compatible: false`, `admission_state: research_inactive` y el motivo `expert_mitbih_only`, incluso si existe un registro físico configurado. Únicamente en el banco de investigación habilitado, si la autoridad permite esa fuente, devuelve `device_admission` con los hashes y hardware resueltos por el servidor, estado `research_admitted` y la identidad de la política adicional. Esta admisión documental no certifica la calidad de cada ventana ni el origen de amplitudes recibidas: esas comprobaciones siguen siendo obligatorias antes de cada forward.

El cliente del banco puede devolver los identificadores del perfil para asegurar que continúa usando el contexto esperado. El servidor los contrasta de nuevo; su mera presencia no concede permisos. En la aplicación normal, `prepare` y `sessions` rechazan esas fuentes con HTTP 422 antes de realizar efectos. Un cuerpo HTTP no puede activar `researchDeviceEnabled`. Cambiar el tipo declarado a `annotated_reference` tampoco convierte una identidad CSV/Directo en un registro MIT-BIH autorizado: se conserva la validación canónica de fuente, reloj, canal y permisos.

## Ventanas originales y separación del render

La infraestructura de investigación conserva para CSV y Directo el mismo contrato: soporte de 10.000 ms, salto de 10.000 ms, índices consecutivos y marcas `time_ms` originales estrictamente crecientes. Cada ventana contiene `samples.values`, `samples.time_ticks`, `samples.source_indices` y una copia RAW coincidente en `X`. No se aceptan tensores normalizados, valores del canvas, filtros visuales, datos incompletos ni eventos de discontinuidad omitidos.

El identificador compacto es el SHA-256 canónico de fuente, época, reloj, canal, inicio, final y política temporal. Es independiente del ancho visible de 5/8/10/20 segundos. El intervalo de un resultado del dispositivo conserva 1.000 ticks/s; el MIT-BIH original conserva sus 360 ticks/s.

`data_complete_until_tick` debe acreditar mediante el productor original el cierre del intervalo. Cuando sea necesario, `left_context` y `right_context` aportan **una muestra original contigua**, cada una con valor, índice, tick, fuente, época y reloj. Son soportes de interpolación explícitos, no ampliaciones ocultas del segmento de diez segundos. La última posición de salida corresponde a `end_tick - 1000/360`; sin muestras que la acoten se rechaza la ventana, incluso en EOF. No se mantiene artificialmente el último valor.

La adaptación física y las cuatro preparaciones se ejecutan en Python. Node no convierte ADC a mV. Los campos de anotación y datos personales se excluyen antes de enviar la ventana al worker. La referencia anotada no participa en admisión, normalización, votos ni decisión.

## Política y presupuesto separados de E5-C

`e5d-device-native-vote-v1` deriva su identidad de un documento canónico que enlaza la política congelada E5-C, el registro físico, el perfil y `e5d-device-signal-adapter/1.0.0`. Conserva la agregación nativa: media de tres C1 y umbral V3; argmax propio para C2, FCN y TCN; voto ponderado, empate no concluyente y miembro ausente sin renormalización. Los pesos proceden de MIT-BIH y no se presentan como optimizados para el dispositivo.

`load_device` valida perfil y presupuesto antes de cargar redes, sin calentamientos. `predict_device` comparte el bucle de los seis checkpoints con la ruta original y conserva las preparaciones diferenciadas. El servicio HTTP no puede reemplazar una política MIT-BIH por una política de dispositivo sin nueva admisión y sesión.

Una futura verificación real autorizada requeriría además `E5D_VERIFICATION_LEDGER`, `E5D_VERIFICATION_PROTOCOL` y `E5D_VERIFICATION_PROTOCOL_SHA256`; configurarlas no evita el cierre operativo actual. El protocolo `e5d-technical-protocol/1` debe estar congelado antes de ejecutar, declarar admisión física comprobada, fijar los seis checkpoints, hasta cuatro soportes originales y un máximo de **24 forwards individuales**. Cada soporte queda unido a fuente, reloj, época, canal, intervalo, perfil, política y hash de muestras originales y guardas, con evidencia de origen y partición `private_development`.

Esta lista congelada evita que declarar una identidad autorizada desde el navegador permita introducir otras amplitudes. El diario reserva seis llamadas antes de cada ventana y contabiliza las realmente iniciadas, incluidos fallos. No se reutiliza el saldo E5-C ni se ofrecen inferencias ilimitadas en Directo. La adquisición continua queda separada de este piloto autorizado; ampliar su presupuesto requeriría un encargo posterior. En ausencia de fuentes reales admisibles, el consumo E5-D debe permanecer en cero.

## Ciclo de vida y recibos

Se conserva una única sesión de criterio activa, una operación en ejecución y como máximo otra pendiente. La preparación de redes ocurre en un worker separado del monitor. STOP persiste su marca, cancela la cola y evita publicar resultados tardíos; un fallo al persistir la parada conserva el estado sin confirmar. Una sesión desconocida o de otra fuente no puede detenerse ni reutilizarse por aproximación de su identificador.

EOF normal drena las ventanas completas ya admitidas. Una parada explícita conserva su cancelación. Los cambios de origen y las revocaciones se verifican antes y después de la ejecución. La reutilización exige la misma sesión, política, identidad de ventana y hash de **valores, tiempos, índices y guardas**; no basta con que el vector ADC sea parecido.

Además de validar los cuatro votos y su aritmética, Node verifica que el recibo contiene la adaptación correspondiente: perfil, registro, hardware, intervalo original, hash RAW, hash de la rejilla física, 3.600 posiciones, unidad mV y protocolo independiente de presupuesto. La publicación conserva `generalization: not_evaluated` y `independent_reference: not_available`. Ni una respuesta simulada ni una ventana rechazada deben presentarse como evaluación de precisión sobre un paciente.

## Verificación y límites

Las regresiones del backend comprueban el cierre MIT-BIH por defecto, el rechazo previo a cualquier carga aunque se suministre autoridad física, la imposibilidad de activación por cuerpo HTTP y la protección independiente del ejecutor. También verifican que los intentos de uso de dispositivo no sustituyen la sesión MIT-BIH, su historial ni la identidad de STOP. Las pruebas de infraestructura, con habilitación explícita y datos artificiales, se conservan: integridad, identidades, proyección RAW, guardas, soporte, reutilización, revocación, STOP, EOF, recibos y despacho simulado al worker. Esos resultados solo verifican código e integración, no ejecución física ni precisión sobre el dispositivo. Las regresiones Python comprueban la matemática y la separación de preparaciones sin ejecutar pesos entrenados.

La defensa frente a MQTT retenido ya existe en `mqttClient.js`: se comprueba `packet.retain` antes de normalizar, difundir o registrar la muestra. E5-D no modifica MQTT TLS, firmware, FC/R-R, eventos estimados ni la ruta analítica V3 operativa. Un WebSocket de prueba verifica transporte y ciclo de vida, no adquisición física ni eficacia clínica.
