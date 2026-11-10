# Decisión E5-D: B · Criterio de expertos exclusivo de MIT-BIH

Cierre de alcance del 10/11/2026. La opción B está implementada: el comité se conserva operativo únicamente en MIT-BIH. La adaptación del dispositivo queda como investigación inactiva, sin bloquear el cierre de esta entrega. No se demuestra eficacia clínica ni se autoriza uso en emergencias.

## 1. Evidencia de hardware encontrada

ESP8266 configurado como D1 mini, módulo denominado ECG-SENSOR, electrodos R/L/F y una salida A0. Se conservan cuentas ADC, índices y marcas originales; tres electrodos no significan tres derivaciones. El ZIP auténtico `raw_ecg_device.zip`, SHA-256 `c6dd8281d5d205015e48685429345ffa9e68fd6d1defe3b505e2b423bc89f96f`, contiene 39 archivos idénticos a los archivados: 28 RAW, diez recibos y `.gitkeep`. Se revisaron 26.592 mensajes, sin JSON inválidos. No contiene una calibración adicional.

## 2. Evidencia física ausente

No se acredita fabricante/IC del sensor, revisión del circuito, transferencia ADC→mV, ganancia, offset, polaridad, respuesta analógica ni correspondencia de derivación. Los mensajes declaran A0 y `lead=unknown`. Las constantes `ecg_001/session_001` no identifican un arranque único; `local-ingestion-N` separa contextos locales, pero no certifica identidad física. Los seis ensayos históricos tienen asociación documental de firmware, no una caracterización eléctrica vinculada.

## 3. Preparaciones individuales

| Experto | Ejecución matemática y preparación | Lo necesario para admitir el dispositivo |
|---|---|---|
| V3, tres C1 | Ruta ADC experimental existente; filtro causal y z-score por ventana. Invariancia condicional a ganancia positiva y offset constantes | Polaridad, derivación, banda, calidad y tiempo compatibles; la invariancia no acredita transferencia de dominio |
| CNN C2/42 | Comparte preparación externa C1, pero tiene dilataciones, checkpoint y regla argmax propios | Las mismas condiciones físicas; no hereda una validación de V3 ni su umbral |
| FCN/42 | Normalizador global de entrenamiento fijo; ganancia y offset modifican el tensor | Amplitud física compatible con sus estadísticas; no recalcularlas con ADC |
| TCN/42 | Entrada float32 en mV, sin z-score externo | Escala, polaridad, derivación y respuesta física acreditadas; cuentas ADC no son mV |

Los cuatro pueden aceptar tensores numéricos; eso no acredita la señal. El adaptador conservaría checkpoints si existiese evidencia física suficiente. Actualmente no existe. Véase la [auditoría matemática](e5d_procesamiento.md#auditoría-matemática-de-la-decisión-final), con fórmulas y contraejemplos comprobados sin modelos.

## 4. Alternativas evaluadas

Se estudió la invariancia afín C1/C2, la interpolación sobre instantes originales y la conversión condicionada a medidas. Se descartan invertir polaridad por apariencia, usar un offset 512 supuesto, asignar especificaciones de otra placa, reinterpretar ADC como mV, recalcular el normalizador FCN o eliminar expertos y redistribuir pesos. Ninguna conserva justificadamente el comité completo en el dominio actual.

## 5. Qué resuelve el software

La infraestructura conservada verifica identidades, integridad, continuidad, guardas de interpolación, soportes originales, preparaciones separadas, presupuesto y sesiones. La captura C2 conserva 34.089 lecturas, unos 189,402 Hz observados y 17 soportes completos técnicamente continuos. Es evidencia de procesamiento; la admisión física sigue siendo **0/17**. El resto de 9,977 s no se rellena.

## 6. Qué requiere instrumentación

Identificar sensor/placa/revisión; medir transferencia, ganancia, offset, linealidad, polaridad, banda y rechazo antialias con incertidumbres; documentar electrodos, reloj y vínculo de captura/firmware. Una atenuación declarada mayor que cero no demuestra que sea suficiente. La interpolación no recupera información perdida por aliasing. El [protocolo instrumental](e5d_caracterizacion_dispositivo.md) exige medidas sin personas conectadas al banco. No se aplicará una calibración posterior a archivos antiguos sin acreditar su correspondencia.

## 7. Puerta de viabilidad

**B — No viable con las evidencias actualmente disponibles; recuperable mediante caracterización física.** La entrada requerida por FCN/TCN y las condiciones de polaridad/derivación no están acreditadas. No se consume presupuesto para producir resultados cuya entrada física no puede defenderse.

## 8. Justificación científica y texto para la memoria

> El Criterio de expertos se desarrolló y evaluó sobre señales MIT-BIH con derivación MLII y amplitudes en mV. Se implementó y estudió una ruta experimental de adaptación del dispositivo, verificando aspectos software del procesamiento, los contratos y el ciclo de sesiones. La ausencia de una caracterización física completa impidió acreditar la entrada de todos los expertos: la invariancia parcial de las CNN con normalización por ventana no elimina las dependencias del normalizador global de FCN ni de la amplitud física de TCN. Se decidió limitar la ejecución del comité a MIT-BIH para preservar la validez y trazabilidad del prototipo. El dispositivo mantiene adquisición, visualización, FC estimada y análisis experimental V3 donde su contrato lo permite. Una ampliación futura requerirá caracterización instrumental y un protocolo independiente.

Las ponderaciones proceden de MIT-BIH, no son probabilidades clínicas. Se conservan resultados negativos, falsos positivos/falsos negativos y límites de E5-A/B/C. La decisión de alcance no modifica ni vuelve a seleccionar sus métricas, cohortes o modelos.

## 9. Código modificado

App restringe fuente, productor, precarga, autoarranque y tarjeta del criterio a la biblioteca. Los hooks CSV/WebSocket no construyen el productor experimental sin callback explícito. Información técnica explica el alcance sin mostrar decisiones antiguas. Servicio y ejecutor rechazan por defecto las fuentes de dispositivo antes de cargar modelos o crear sesiones; ninguna opción HTTP ni variable de entorno levanta ese cierre.

La inyección interna `researchDeviceEnabled: true` conserva exclusivamente la infraestructura y pruebas aisladas de investigación. No equivale a admisión física ni autorización para ejecutar pesos. No se modifica la preparación numérica, el firmware, MQTT, FC/R-R, eventos, mosaico, biblioteca, E2 ni perfiles temporales E4. Inventario completo y diff derivado: paquete de revisión indicado en la sección 15.

## 10. MIT-BIH

Conserva V3, C2, FCN y TCN, sus seis checkpoints, pesos y decisiones nativas, comité único, 10/10, precarga, inicio al avanzar, STOP manual persistente, historial, explicación aritmética y referencia separada de la inferencia. Los permisos y restricciones de fuentes permanecen. No se ejecuta de nuevo el motor entrenado en este cierre; sus recibos auténticos anteriores se conservan y las regresiones actuales comprueban software con dobles explícitos.

## 11. Capturas/CSV

No hay tarjeta ni diálogos operativos del comité, espacio reservado, productor de ventanas ni peticiones de precarga/inicio. Se conservan ECG, FC/R-R, eventos, V3 experimental autorizado, capturas y Replay. El cambio desde MIT-BIH retira resultados inmediatamente y mantiene internamente la identidad exacta de STOP hasta confirmar su cancelación.

## 12. Directo

Misma delimitación que CSV; adquisición y visualización siguen funcionando. No se conecta MQTT físico ni se adquiere señal humana nueva. Las pruebas de WebSocket local no se presentan como adquisición física. Volver a MIT-BIH permite una sesión nueva solo al avanzar el productor y si no existe suspensión manual o STOP pendiente. Respuestas tardías no restauran votos ni diálogos de la fuente anterior.

## 13. Comprobaciones

Ejecutadas sobre el árbol de este cierre: **970 pruebas frontend**, **667 backend** y **187 Python**: **1.824 pruebas distintas**, sin sumar de nuevo sus subconjuntos. Además, **17 comprobaciones matemáticas** artificiales, con constructores/ejecución de modelos y carga de checkpoints bloqueados. Lint, build y revisión de diff favorables. Build mantiene un aviso de tamaño del bundle principal (566,42 kB), sin fallo de compilación.

Se cubren precarga, START pendiente, STOP confirmado/no confirmado, reanudación, EOF, seek, reinicio, cambios de fuente, rechazo de respuestas tardías, errores, aislamiento de permisos y ausencia de comité en CSV/Directo. Las regresiones de adquisición, FC/R-R, eventos y mosaico forman parte de las suites; no equivalen a ensayar hardware. Los resultados y límites de navegador se conservan por separado en el informe y recibo visual del paquete, con capturas claro/oscuro, escritorio, portátil, móvil y zoom. No se suman capturas a la cuenta de pruebas.

El cierre visual reúne **54 comprobaciones únicas y 28 capturas**, con señales y respuestas artificiales identificadas: 36 comprobaciones visuales reutilizadas del intento que se detuvo posteriormente por una aserción del arnés, más 18 del recorrido final de sesiones aprobado. El recibo agregado conserva los estados originales y acredita que sus 147 archivos de código no cambiaron. El intento incompleto no se reclasifica como aprobado. Se revisan 1920×1080 y 1366×768 al 100 %, ambos temas, móvil de 390 px y zoom al 200 %. En poca altura y en los diálogos móviles se requiere desplazamiento vertical; no se acredita una pantalla sin desplazamiento en esos tamaños. Las capturas de diálogos que ocultan la banda artificial del arnés se identifican expresamente en sus pies de galería. No son resultados nuevos de los modelos.

## 14. Límites

Ninguna inferencia entrenada nueva: **E5-D 0/24**; E5-C conserva su diario **225/300**. No se abre test reservado, no se entrena, no se recalibran pesos y no se amplían campañas. Se mantienen pesos entrenados con diez segundos, validación reutilizada, muestra AFIB reducida y ausencia de duración óptima demostrada. No hay eficacia ni generalización acreditada en el dispositivo. La explicación sigue siendo matemática; atribución de señal no habilitada y revisión experta pendiente.

## 15. Reproducibilidad y conservación

Revisión nueva: `private/e5d-decision-final/revision-20261110-01/`. Incluye snapshot de los 67 archivos previos, recibos con hashes, auditoría del ZIP, análisis matemático, logs, comprobación de conservación y diff de este cierre. La carpeta `artifacts/tfg/e5d_decision_final_2026-11-10/` proporciona el informe, inventario y galería de revisión.

El ZIP E5-D anterior conserva SHA-256 `89d53056870e0b9a3658156c92f7c4cd0936ac2ad3f76fd423158f87ea729d8b`; no se sobrescribe. El nuevo paquete excluye RAW, checkpoints y credenciales. Los recibos anteriores no se atribuyen al código nuevo. Las pruebas usan `node` sobre los archivos del runner frontend y `backend/test/*.test.js`; los recibos listan cada archivo y sus casos reales. El recibo Python conserva su comando exacto y las funciones científicas verificadas.

## 16. Git y veredicto

Rama `feat/e5c-ux-criterio-expertos-final`; HEAD `2c98a3d3d7c889cc8669ac0ebedd5ffe20555dd6`. Los 67 archivos pendientes iniciales se conservan, y se añade este informe de decisión. El inventario final distingue el trabajo anterior y los ajustes de este cierre. Sin staging, commit, push, PR, merge, reset, clean, stash ni rebase.

**E5-D queda cerrado con B para la versión actual.** La eventual caracterización del dispositivo es una ampliación futura delimitada, no una condición pendiente para cerrar este trabajo.
