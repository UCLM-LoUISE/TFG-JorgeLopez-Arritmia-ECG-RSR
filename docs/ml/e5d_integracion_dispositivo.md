# E5-D · Integración del dispositivo en Criterio de expertos

## Decisión final: B · Criterio operativo exclusivo de MIT-BIH

El cierre del 10/11/2026 limita el Criterio de expertos de la aplicación a **MIT-BIH original, MLII/mV, 360 Hz y política 10/10**. La auditoría del ZIP auténtico y de las capturas no acredita la entrada física que requieren los cuatro expertos. La normalización por ventana de C1/C2 no elimina la dependencia de FCN de su normalizador global ni la de TCN de amplitudes físicas.

Capturas/CSV y Directo conservan adquisición, visualización, FC/R-R, eventos, mosaico, captura, reproducción y V3 experimental cuando su contrato lo permite. **No montan tarjeta, diálogos de decisión ni productor de ventanas del comité; tampoco solicitan su precarga o inicio.** La restricción se explica en Información técnica. No se reserva un espacio vacío.

La investigación E5-D se conserva con sus pruebas y evidencias, inactiva en la aplicación. Configurar un registro físico mediante variables de entorno no levanta el cierre operativo del servicio ni del ejecutor. La inyección interna `researchDeviceEnabled: true` pertenece a las pruebas aisladas de investigación y no es un control de producto ni una autorización para nuevas inferencias.

Consumo E5-D: **0/24 forwards individuales**. E5-C conserva **225/300** y su diario original. No se repite ninguna campaña ni se evalúa adquisición física. La justificación individual de expertos y el cierre se desarrollan en [la decisión final](e5d_decision_final.md).

| Modo | Comportamiento de la versión actual |
|---|---|
| MIT-BIH original | Comité con los cuatro expertos y sus reglas originales; precarga, autoarranque al avanzar, STOP persistente, historial, explicación y referencia separada |
| Capturas/CSV | Sin comité operativo; monitor, FC/R-R y V3 experimental conservados |
| Directo | Sin comité operativo; adquisición y demás funciones del dispositivo conservadas |
| Adaptación física E5-D | Infraestructura de investigación archivada y comprobada con perfiles artificiales; no habilitada por la web |

## Separación de fuentes y sesiones

`useExpertCriterion` sigue montado a nivel de aplicación para conservar la identidad de las operaciones pendientes. Ocultar la tarjeta no abandona la sesión remota. Los cambios de fuente invocan `resetSource()`, retiran votos, historial visible y política inmediatamente, y conservan internamente el identificador necesario para confirmar STOP. Las respuestas tardías no reponen resultados. Al volver a MIT-BIH, el productor debe avanzar para iniciar una nueva sesión; una suspensión manual continúa hasta pulsar Reanudar.

Las referencias y resultados del comité tampoco se pasan a la tarjeta V3 ni a su sección de trazabilidad fuera de la biblioteca. Los archivos históricos científicos permanecen disponibles como archivo explícito de investigación, separado de la señal activa.

## Recorrido experimental conservado (inactivo en la aplicación)

1. `ecgIngestion` conserva el ingreso original de CSV y WebSocket. Un consumidor independiente genera ventanas RAW de diez segundos cada diez segundos para el comité. No toma muestras del canvas ni hereda la duración seleccionada para V3.
2. `expertDeviceProducer` conserva valores, índices, reloj, época, identidad de firmware y hash de captura cuando procede. Declara los soportes originales necesarios en el borde y usa identificadores compactos derivados del soporte. Los mensajes retenidos no establecen una adquisición nueva.
3. La comprobación `source-readiness` consulta un registro físico local fijado por hash. El navegador no autoriza calibraciones, no escoge pesos y no convierte amplitudes.
4. `expertDeviceCriterion` prepara el alcance prospectivo usando el reloj original en milisegundos. Reutiliza la máquina de estados de sesiones, sus identidades y sus reglas de STOP. Un cambio de fuente, reloj, época, firmware o perfil invalida resultados antiguos.
5. Node comprueba la identidad, el alcance, las muestras RAW y las guardas, y proyecta un contrato sin etiquetas. Python vuelve a comprobar registro, evidencias y calidad antes de transformar la señal.
6. `e5d_device.py` aplica exclusivamente parámetros físicos acreditados, obtiene una rejilla derivada de 3.600 posiciones dentro del soporte original y rechaza extrapolaciones, pérdidas de índice, huecos, saturación y constancia interior. La interpolación no acredita una adquisición a 360 Hz.
7. El motor común conserva la preparación y regla de cada experto: tres C1 para V3, C2, FCN y TCN. La política adicional identifica el dominio de dispositivo y conserva los pesos nativos; no se optimiza con estas capturas.
8. El presupuesto independiente exige un protocolo previo, un máximo de cuatro soportes congelados y 24 invocaciones de checkpoint. Se reservan seis por ventana; los fallos no devuelven capacidad. Sin perfil ni protocolo, no se cargan modelos para E5-D.
9. La tarjeta única conserva votos, pesos, contribuciones, explicación aritmética e historial. El resultado lleva su intervalo original a 1.000 ticks/s, no el reloj de MIT-BIH. Para ADC no se muestra una referencia N inventada.

EOF normal drena las ventanas completas ya pendientes. El resto incompleto no se rellena. STOP explícito cancela y conserva su identidad mientras no se confirma; una respuesta tardía no publica una clase antigua. Una parada manual requiere reanudación explícita.

## Condiciones para reconsiderar el alcance en otra entrega

La decisión B queda cerrada para esta versión. Una eventual ampliación requeriría, en un encargo independiente:

1. Identificar montaje, revisión, integrado, conexiones y firmware, y medir su transferencia, polaridad y respuesta con incertidumbres. Seguir el [protocolo instrumental](e5d_caracterizacion_dispositivo.md), sin personas conectadas a los equipos de banco.
2. Vincular el perfil a una captura y a una identidad de arranque estable. Los nombres locales `local-ingestion-N` y las constantes históricas de dispositivo/sesión no acreditan por sí solos una identidad física reutilizable.
3. Revisar compatibilidad con las cuatro preparaciones, la atenuación antialias medida y las guardas de interpolación. Un valor positivo de atenuación en un JSON no demuestra que sea suficiente.
4. Autorizar por separado una prueba acotada, con protocolo previo y presupuesto persistente. El presupuesto de 24 forwards no habilita monitorización continua.
5. Revisar entonces el cierre operativo de aplicación, servicio y ejecutor. No basta con configurar las variables E5-D existentes.

No se atribuirá una calibración nueva retroactivamente a capturas antiguas sin prueba de correspondencia. Las figuras, capturas y ZIP en `artifacts/` no son dependencias de arranque del frontend.

## Verificación reproducible y evidencia

Las pruebas nuevas residen en `frontend/src/lib/expertDevice*.test.js`, `backend/test/expertDevice*.test.js` y `ml/tests/test_e5d_*.py`. Comprueban paridad CSV/Directo, productores y alcance del cliente contra el servicio real, reloj original, guardas, presupuesto, revocación, ausencia de miembros, STOP/EOF y la separación de dominio. Los dobles de modelos y respuestas se identifican como artificiales; no evalúan precisión clínica.

La ejecución Python se reproduce con `PYTHONPATH=ml/src:ml/tests .venv-ritmos/bin/python -m unittest discover -s ml/tests -p 'test_e5d_*.py'`. Frontend dispone de `npm test`, `npm run lint` y `npm run build`; en backend se ejecutan los módulos `backend/test/*.test.js` con Node. Los recibos privados cuentan los casos TAP reales por archivo: los subconjuntos E5-D ya incluidos no se suman otra vez.

La evidencia de implementación anterior está en `private/e5d-device-criterion/revision-20261110-01/`, separada de E5-C. Contiene inventario inicial y copia de sus 44 archivos pendientes, pruebas con hashes, auditoría de la captura seleccionada, mediciones de preparación sin modelos, capturas de navegador y comprobación de conservación. Los intentos fallidos de verificación se conservan con su causa y no sustituyen los recibos favorables posteriores.

El informe, inventario y siete figuras SVG se entregan en `artifacts/tfg/e5d_dispositivo_2026-11-10/`. El paquete de revisión excluye señales RAW, checkpoints y credenciales. El diario y ZIP históricos E5-C se mantienen byte a byte.

Las comprobaciones visuales de la implementación anterior usan Chrome local aislado con datos, admisión y votos artificiales claramente rotulados. Cubren temas claro/oscuro, escritorio, portátil, móvil y zoom del 200 %. En poca altura, el panel lateral necesita desplazamiento para llegar al criterio y sus acciones; se comprueba que STOP puede alcanzarse con teclado. Esto no demuestra que todos los controles quepan simultáneamente, ni sustituye una evaluación de usabilidad sanitaria.

## Límites que se conservan

No se modifica FC/R-R, eventos, mosaico, biblioteca, demostraciones E2, perfiles E4, pesos ni umbral. La amplitud física, polaridad y respuesta del hardware real siguen sin caracterizar. La muestra archivada permite comprobar tiempo y continuidad, no sensibilidad, especificidad o Macro-F1. Los pesos del comité proceden de MIT-BIH y su generalización al dispositivo no se ha evaluado.

La explicación disponible es la contribución matemática de los votos. Se conservan «atribución no calculada» y «revisión experta pendiente»: no se atribuyen ondas ni mecanismos fisiológicos a una salida del comité. El coste medido del adaptador no incluye la carga ni ejecución de los seis checkpoints reales; véase [procesamiento y rendimiento](e5d_procesamiento.md).

## Evidencia del cierre de alcance

La revisión derivada se conserva en `private/e5d-decision-final/revision-20261110-01/`, con snapshot de los 67 archivos previos, comprobaciones nuevas y comparación de hashes. El informe y las capturas de la versión MIT-BIH exclusiva están en `artifacts/tfg/e5d_decision_final_2026-11-10/`. No se sobrescriben el ZIP, los recibos ni las imágenes de la implementación anterior. Los resultados actuales de pruebas se enumeran en el informe final; los recuentos históricos conservan su fecha y alcance.
