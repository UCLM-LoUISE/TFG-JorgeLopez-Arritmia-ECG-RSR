# #143 — Señal, FC y ritmo: implementación nueva

> **Continuidad documental — 29/10/2026.** La historia Git local acredita la integración de la rama mediante PR #154, commit `1b766aa01758b7a3685e2f912016f37d31e6d076`, HEAD de `develop` y de su referencia remota almacenada localmente en esta revisión. No se realizó fetch ni se consultó el estado actual de la issue. El autor aportó después una captura al 200 %: evidencia visual limitada a esa vista, sin atribuirle todos los recorridos de §13.3. Las frases inferiores «pendiente de PR/merge» pertenecen al corte anterior. La corrección posterior de Directo y trazabilidad de FC está en el commit local `6a00a9f7b229766ca30100e9a3176809d15b368e`, aún fuera de ese `develop` local. Su semántica vigente es **eventos provisionales e intervalos**, con R no identificada; el candidato causal sigue `NOT_PROMOTED`. Se conservan el filtro visual, colores contextuales, incompatibilidad ADC→FCN y episodios `DESIGNED / NOT_IMPLEMENTED / NOT_PERFORMED`. Véanse [estado actual](estado_plataforma_ecg_2026-10-29.md) e [informe posterior, §13](ecg_directo_fidelidad_visual.md#13-continuación-verificada-eventos-intervalos-y-soporte-de-fc-28102026). Esta adenda no constituye aprobación científica ni nuevas pruebas.

Fecha de trabajo inicial: 27/10/2026. Actualización de cierre: 28/10/2026 (§13). Estado: READY_FOR_PR_REVIEW; revisión visual y aceptación final del autor pendientes.
Base local limpia `4ae744260ff8bd811dfe79e14754401378d46506`, rama `feat/issue-143-filtro-visual-fc-perfiles`.
No se ha verificado sincronización remota. Se conservan #141/#142 y el diálogo con un único scroll. Los §§1–12 conservan las observaciones de la entrega inicial del 27/10, anteriores a su versionado; §13 actualiza alcance, Git y cierre.
Horas humanas reales: NO_REPORTADAS. La reserva de 3 h del 20–25/10 era histórica; no se amplía retrospectivamente.

## 1. Receta visual fijada antes de ensayar

Familia 1 de [#104, §F](../ml/issue_104_preparacion_perfiles_ecg.md): primer orden causal con dt original.
Identificador `visual_observed_exp/1.0.0`. Ingeniería visual; ninguna preparación científica.

`alpha = 1 - exp(-dt_ms / 5)`; `y[i] = y[i-1] + alpha * (x[i] - y[i-1])`.
Primer punto del segmento: estado y=x, sin emitir derivado utilizable hasta 25 ms de soporte continuo.
La constante 5 ms se fija por un criterio de asentamiento de ingeniería: cinco constantes (25 ms), residuo <1 %; no se ajusta con ECG real.
ADC A0/ADC_count, nominal 200 Hz con reloj original observado: dt positivo ≤15 ms; MLII/mV/360 Hz: periodo original 1 tick a 360 ticks/s.
No altera calibración, amplitud RAW, índices ni ticks. Mantiene retardo causal; no desplaza máximos ni timestamps para compensarlo.
Reset por identidad/fuente/época/reloj, gap, índice discontinuo, tiempo no finito/repetido/regresivo o amplitud inválida.
Calentamiento y puntos inválidos permanecen como separadores no dibujables, sin unir lados del hueco.
Estado O(1), retención visual ≤12000 puntos y ≤20 s; FC original independiente ≤4096 puntos y 10 s.
Limpiar vista retira retención visual, nunca estado de filtro/FC ni consumidor. Seek/reinicio reconstruyen prefijo.
OFF muestra RAW exacto; ON representa exclusivamente derivado acreditado. Sin perfil/reloj compatible se informa indisponibilidad.

Criterios fijados antes de pruebas: recurrencia independiente con error absoluto ≤1e-10 en fixtures acotados; igualdad entre lotes 1/10/32/grande ≤1e-10; ninguna dependencia futura; escalón tras 25 ms con error relativo ≤1 %; oscilación 50 Hz a 200 Hz con razón RMS <0,7 después de warmup. Medir, sin optimizar parámetros, deformación de impulso/pico gaussiano y desplazamiento del máximo: reportar cifras aun adversas. No se presupone preservación morfológica, rechazo de red clínica ni calidad diagnóstica.

## 2. Separación de responsabilidades

Entrada original → consumidor #141 y servicio #142; en paralelo contexto RAW de FC y derivado visual.
El detector histórico `ecgPulse.js` queda intacto: horizonte 10 s, tres R-R aceptados, 300–2200 ms (rango matemático aproximado 27,27–200 lpm). Los colores <25/>200 no extienden su capacidad. FC y último R-R pueden diferir porque el estimador agrega intervalos.
D02 sigue pendiente; #139 FREEZE_BLOCKED; #122 NOT_PERFORMED/BLOCKED. C142 no se repite: cuatro N, incluyendo AFIB→N en 203/10–20 s.

## 3. Evidencia de base y recursos

Capturas nuevas de la base aprobada: evidencia privada de esta ejecución, sin recuperar la versión descartada.
Grupo systemd separado del editor, MemoryMax=2 GiB, MemorySwapMax=0; Node22 old space1024 MiB. El pico de cgroup mide todos los descendientes, no un RSS individual. No se ejecutan baterías simultáneas.
Primer arranque falló antes de abrir Chrome por PATH de systemd con Node18; se seleccionó el Node22 instalado. Un segundo intento se detuvo por límite de tareas insuficiente para Chrome; corregido a512, sin elevar memoria. Ninguna prueba fallida se cuenta como PASS.

## 4. Jerarquía y semántica de observación

La FC estimada ocupa la primera tarjeta y el resumen de ritmo la segunda. R-R/ADC quedan después; picos, recuentos, receta, calidad y restricciones se consultan en el único acceso general Información técnica. Configurar análisis e Historial abren el diálogo aprobado; no expanden las tarjetas ni ejecutan el predictor. Nombre completo del análisis y permiso son campos distintos. La cola incompleta conserva visible el último resultado y su soporte original, sin extenderlo a la cola.

Filtro visual OFF entrega al monitor el buffer RAW original. ON selecciona otra referencia de buffer. El consumidor #141 y las solicitudes #142 conservan su entrada original. La FC usa un contexto acotado de diez segundos anterior a los descartes del canvas. Ventana visible, escala, tema, filtro y limpiar vista no cambian ese contexto. Congelar trazado afecta al dibujo; FC, R-R y resultado continúan actuales. Desconexión WS/MQTT o antigüedad retiran la FC vigente. Replay pausado/EOF conserva una lectura histórica explícitamente identificada; seek/reinicio reconstruyen el prefijo.

Se conserva el detector histórico sin cambiar umbrales, filtro interno ni decisiones QRS. El derivado visual no alimenta sus picos. Los marcadores R? están deshabilitados sobre el derivado para no sugerir correspondencia morfológica validada. El sucesor auxiliar de #142 sirve únicamente al consumidor analítico, no a dibujo, filtro o FC.

### Colores contextuales

**Actualización de interfaz, 02/11/2026:** por petición del autor, toda FC disponible usa automáticamente los colores de una referencia fija de adulto en reposo, en Directo y Replay. Se eliminan «Ajustar FC», la confirmación por fuente y la opción de desactivar los colores. «Qué significan los colores» despliega una leyenda con los cinco colores, sus intervalos y su significado; es informativa y accesible mediante teclado, sin modificar la FC ni iniciar análisis. La tarjeta identifica esa referencia visual; no confirma edad, reposo ni un perfil clínico de la persona. Se conservan el cálculo, los umbrales y todas las guardas de disponibilidad. La ausencia, la calidad insuficiente, el reloj no verificable y la caducidad/desconexión de Directo siguen mostrando — en neutro. Pausar Replay conserva el color de la estimación histórica válida. Las evidencias anteriores sobre confirmación por fuente describen la interfaz histórica, sustituida por este comportamiento.

Verificación de esta actualización: 52 pruebas dirigidas (`signalHierarchy`, `signalObservation` y `eventPresentation`), lint y build pasan. Chrome aislado verifica los colores automáticos sin controles de configuración en ambos temas, y el estado neutro por indisponibilidad; usa únicamente valores artificiales de interfaz. El primer intento de navegador falló por una importación duplicada de React en el montaje de prueba; corregido ese montaje, la comprobación pasa. El recorrido histórico `checkIssue143Browser.mjs` se adapta al control retirado y se valida sintácticamente; no se repite íntegramente en esta revisión. No hay nueva adquisición ni inferencia.

Comprobación posterior de la leyenda: 39 pruebas de presentación pasan, junto con lint y build. Chrome aislado confirma apertura por teclado y clic, rangos visibles, cinco colores distintos en ambos temas, reflow a 360 px y conservación de la FC al abrir/cerrar la ayuda. La primera prueba de teclado no abrió el desplegable por el foco del navegador aislado; se repitió con foco explícito y pasó. No se presenta esta comprobación de interfaz como validación fisiológica.

Revisión de tonos claros (02/11/2026): la FC utiliza colores propios, con variantes más vivas para cifras grandes/bordes y texto más oscuro de la misma familia para etiquetas y unidades. Los indicadores de la leyenda pasan de 12 a 18 px solo en modo claro. Contraste medido en Chrome sobre blanco: mínimo 4,79:1 para texto pequeño y 3,40:1 para cifras de 40 px e indicadores; bordes ≥3:1 también frente al panel exterior. La comparación antes/después confirma que se conservan los valores, los colores del modo oscuro y los tokens del trazado/controles. Lint, build y revisión visual a 1920 y 360 px pasan con valores artificiales de interfaz. Estas medidas de contraste concretas no acreditan conformidad integral ni una prueba con proyector físico.

| Valor válido y disponible | Presentación textual/color |
|---|---|
| <25 lpm | Consigna baja, rojo |
| 25 a <60 | Por debajo de referencia, cian |
| 60 a 100, inclusivos | Dentro de referencia, verde |
| >100 a 200 | Por encima de referencia, naranja |
| >200 | Consigna alta, rojo |
| Ausente, inválido, antiguo, desconectado o calidad insuficiente | —, neutro y motivo; nunca cero ni verde residual |

Son cinco colores, contando neutro. Los extremos 25/200 son consignas del proyecto, no rangos de emergencia validados. El detector no estima todo ese dominio: la demostración aislada permite verificar los colores que sus guardas no producen. No usa señal, no cambia la FC y no genera solicitudes. Verde puede coexistir con una etiqueta AFIB fabricada en una prueba de composición: frecuencia y clasificación son magnitudes distintas. FN y FC máxima permanecen pendientes de definición; no se implementa `220−edad` ni zonas deportivas por porcentaje.

## 5. Estudio documental del perfil propio — A2

Estudio nuevo de documentos aprobados; no se abrieron amplitudes, pesos, capturas ni dataset real. VERIFIED en esta tabla significa evidencia documental localizada, no nueva medición física ni compatibilidad clínica. Las fuentes son [#93](issue_93_caracterizacion_ruido_discontinuidades.md), [#94](issue_94_contrato_senal_procesamiento_inferencia.md), [#104](../ml/issue_104_preparacion_perfiles_ecg.md), [#107](issue_107_replay_fc_localizacion_temporal.md), [#108](issue_108_instrumentacion_diagnostico_adquisicion.md) y la [tutoría del 06/10](decisiones_post_tutoria_2026-10-06.md).

| Dimensión / fuente | Evidencia existente | Requisito para FCN congelada | Dictamen documental y consecuencia / pendiente |
|---|---|---|---|
| Procedencia/dispositivo — #93, #108 §11 | Adquisición propia en A0, hardware/firmware y builds registrados; ejemplos de esta entrega artificiales | Perfil de origen trazable y validado para uso del modelo | VERIFIED procedencia histórica; NOT_VERIFIED transferencia. Verificar cada captura antes de otro estudio. |
| Identidad/sesión/época — #94, #107 §§5–8 | Dispositivo, sesión, captura, época y reloj son identidades distintas; un nombre CSV no las acredita | Registro/split y soportes originales, sin mezclar sujetos | VERIFIED contrato; NOT_VERIFIED integridad de cualquier captura no inspeccionada. Conservar campos ausentes como desconocidos. |
| Derivación — #104 B/D, #107 §12 | Tres electrodos y A0 no acreditan MLII; lead desconocida | MLII | INCOMPATIBLE con el perfil admitido. Acreditar derivación y estudiar transferencia antes de habilitar. |
| Unidades/calibración — #104, #107 §§5/12 | ADC_count, calibración clínica mV ausente | mV de fuente, preparación FCN congelada | INCOMPATIBLE. Normalizar ADC no lo convierte en mV ni sustituye calibración. |
| Reloj/resolución — #93, #107 §§6–7 | Tiempo relativo observado en ms, resolución 1 ms; no tiempo absoluto sincronizado | Reloj original de registro, 360 ticks/s uniformes | INCOMPATIBLE para entrada directa. VERIFIED contrato del reloj propio; no reparar timestamps para simularlo. |
| Cadencia — #93, #108 §11.4 | 200 Hz nominales; seis capturas históricas entre 181,082 y 189,402 muestras/s recibidas; p95 de dt 7/8 ms | 360 Hz y 3.600 muestras por ventana de 10 s | INCOMPATIBLE. Cadencia recibida no mide exactamente ADC ni demuestra uniformidad. Diez segundos propios no garantizan 2.000 muestras. |
| Continuidad — #93, #94, #108 §§11.4–11.6 | Discontinuidades e índices observados; Δdescartes=0 en un periodo no demuestra ausencia universal de pérdida | Soporte completo verificable; unavailable ante defecto | VERIFIED problema/contrato; NOT_VERIFIED para nuevas capturas. Cortar en gaps, reinicios, épocas y tiempo inválido. |
| Ruido/calidad — #93, #108 §11.8 | Componentes/discontinuidades documentadas; causas y SNR clínico no acreditados | Calidad del perfil de entrenamiento o adaptación evaluada | NOT_VERIFIED equivalencia. Atenuar visualmente una oscilación artificial no demuestra limpieza diagnóstica. |
| Preparación/shape — #104, #107 §12, integración #142 | RAW propio variable, ADC; preparación aprendida del modelo conservada | MLII/mV/360 Hz, (B,3600,1), preparación FCN desde train | INCOMPATIBLE. No remuestrear/normalizar ad hoc ni alimentar con el filtro visual. |
| Referencia clínica independiente — #104, #107 §§10/12 | Capturas propias sin ground truth clínico | Referencia independiente para medir sensibilidad/especificidad | NOT_VERIFIED; `expected=null`. Clasificación acierta/falla NOT_APPLICABLE a capturas sin referencia, no permiso para inventarla. |

Dictámenes por uso: **RAW visualizable** con procedencia y límites visibles; **filtro visual habilitado condicionalmente** para perfil/reloj originales admitidos, con warmup y discontinuidades; **FC experimental condicionada** a soporte, reloj, continuidad y guardas del detector, sin validación clínica; **FCN sobre A0 INCOMPATIBLE / NO HABILITADA**. La conclusión negativa es resultado del estudio, no un fallo que deba ocultarse habilitando IA por conveniencia. No modifica la decisión académica D02.

## 6. Episodios — propuesta previa a medición

Estado: **DESIGNED / NOT_IMPLEMENTED / NOT_PERFORMED**. La interfaz muestra intervalos, no episodios validados. Procedimiento propuesto para revisión futura:

1. Identidad: fuente, sujeto/grupo, registro/captura, época original y reloj; además modelo/hash, preparación, política temporal y ejecución para predicciones. Guardar IDs de ventanas que originan cada episodio. Soportes semiabiertos `[inicio, fin)`; reloj/escala explícitos.
2. Agrupar solo ventanas adyacentes, disponibles y de igual clase con identidad completa idéntica. Cortar ante cambio de clase, gap, unknown/unavailable, fuente, registro, época, modelo o política. No fusionar 201/202 por compartir grupo. Una respuesta tardía pertenece a su soporte original, no al instante de recepción.
3. Inicio=primer start, fin=último end, duración=fin−inicio. Cola parcial no extiende el episodio ni se rellena como N. Episodios junto a hueco/EOF se marcan censurados a izquierda/derecha cuando corresponda; separar duración observada de duración completa desconocida. Resolución de predicción 10 s; no atribuir precisión por latido.
4. Agrupar referencias y predicciones por separado antes de comparar; no utilizar referencia para suavizar o completar predicciones. Evaluar únicamente dominio temporal común conocido. Declarar tiempo total, tiempo con referencia, tiempo predicho disponible y tiempo excluido. Unknown nunca es N.
5. Propuesta de asociación, pendiente de aceptación antes de medir: grafo bipartito con aristas por intersección temporal positiva de la misma clase y fuente; sin umbral optimizado con resultados. Referencia sin aristas=omitida; predicción sin aristas=falsa alarma; referencia con varias predicciones=fragmentación; predicción con varias referencias=fusión. No convertir varias aristas en varios aciertos independientes. Informar número de referencias y predicciones y componentes 1:1/1:m/m:1/m:n. Sensibilidad de detección = referencias con al menos una arista / referencias evaluables; proporción de falsas alarmas = predicciones sin aristas / predicciones evaluables, y tasa por hora de soporte evaluable. NA cuando denominador cero.
6. Errores de inicio/fin y duración para parejas 1:1 no censuradas, con signo, mediana y distribución; separar ambigüedad de ventanas y censura. Para fragmentaciones/fusiones informar cobertura temporal por unión/intersección, no fabricar una frontera única. Cobertura de señal disponible y cobertura de eventos se informan por separado.

No se ha medido ninguna de estas tasas. Destino: registrar deuda/propuesta en S10-13/#145 y revisar priorización de S11 con el autor; este documento no modifica #145 ni asigna fechas, capacidad, GO o cierre. Aclarar FN/FC máxima y aceptar protocolo de asociación antes de implementar/medir.

## 7. Riesgos de uso y mitigación comprobable

| Riesgo | Mitigación visible / evidencia |
|---|---|
| Replay confundido con Directo | Selector, cabecera de fuente y contexto FC; F03/I01. |
| Simulación confundida con medición | Datos artificiales, Simulador de integración y Resultado de prueba; U01/C03. |
| Verde interpretado como ausencia AFIB | Texto de referencia en reposo; clasificación independiente; U06. |
| Señal perdida interpretada como 0 | —, Señal interrumpida/Lectura no reciente; F02/C02. |
| Referencia confundida con salida | Columnas separadas y soporte original; U03/I01. |
| Resultado antiguo tratado como actual | Último recibido con intervalo; cola incompleta distinta; U03. |
| Derivado tomado por RAW | Toggle y pie identifican RAW/Filtrado visual; V02/V04. |
| Perfil de otro sujeto | Asociación a identidad, retirada por cambio, borrador guardado; C04. |
| Modelo listado tratado como autorizado | Nombre separado del estado; no fallback a simulador ni carga automática; I01. |
| Deformación tomada como mejor calidad clínica | Receta y pérdidas medidas en §8; advertencia experimental y ausencia de validación clínica. |

## 8. Verificaciones de esta implementación y límites

Evidencia nueva y privada: `private/issue143/restart-20261027T220741/`. No se usó la entrega descartada. Los ficheros `*-resources.json` conservan comando, exit code, duración, pico agregado y eventos del cgroup; los `*-run.log` conservan la salida completa. No se suman rondas fallidas ni repeticiones para aumentar el número de pruebas.

| Grupo final | Resultado | Alcance / archivo de evidencia |
|---|---|---|
| Frontend, 19 archivos secuenciales | 308 PASS, 0 fallos, 0 omitidas | `regression-final3-run.log`; runner productivo con procesos separados |
| Backend, seis archivos secuenciales | 127 PASS, 0 fallos, 0 omitidas | `final-checks-run.log`; captura temporal, autorización, coordinador, HTTP, servicio artificial, paridad de autoridad |
| Puente #125 → #141 | 6 PASS | Mismo log; `test_analytical_consumer_bridge.py`, guardas I/O, red y frameworks |
| Puente web #142 | 9 PASS | Mismo log; `test_web_replay_bridge.py`, fixtures temporales |
| Lint/build | PASS, 0 warnings y 0 errors de lint | `build-delivery3-run.log`; Node 22.23.4, Vite 8.1.3 |
| Navegador productivo aislado | 83 escenarios geométricos, controles y diálogos | `browser-delivery3-checks.json`; Chrome 156.0.8078.47, 14 solicitudes artificiales de ventanas, 0 operaciones reales |
| Zoom nativo 200 % | MANUAL_PENDING | Ctrl+ no cambió `innerWidth` ni DPR en Chrome headless; reflow no sustituye esta prueba |

No se ejecutó la suite científica completa ni el test de executor con pesos; no es necesario para estos cambios. Las 127 pruebas de backend usan bytes/autorizaciones fabricados y componentes simulados cuando necesitan resultados del executor. El servicio E2E real de Node sí se ejecutó con el puente/consumidor y predictor artificial aprobados. `ECG_ISOLATED_TEST=true` evita `.env`, sustituye el almacén de capturas, no conecta MQTT y bloquea modelos reales; capacidades verificadas como `isolated=true`. Una latencia de red artificial se utilizó únicamente para observar carga y foco. Los puertos de prueba fueron 4143/5193/CDP9493, no otra aplicación. No se invocó la comparación real C142.

### Geometría y comparación con la base

Medidas CSS efectivas, caja completa FC/ritmo y recorte por viewport/ancestros; en fullscreen el elemento de la capa superior delimita el recorte. No se empleó `scrollIntoView` para hacer pasar visibilidad. El área útil del trazado es altura de canvas menos 40 px del dibujo actual.

| Viewport de escritorio, ambos temas | Menor altura útil observada | Mayor borde inferior del resumen de ritmo |
|---|---:|---:|
| 1649×928 | 560 px | 562,21 px |
| 1366×768 | 412 px | 562,21 px |
| 1366×660 | 304 px | 562,21 px |
| 1280×720 | 312 px | 614,21 px |

FC de referencia compacta ~120 px; FC ADC entre ~170 y 193 px. No hay alturas máximas que corten contenido. El resumen puede superar el objetivo orientativo de 240 px al mostrar resultado/cola, pero permanece completo sobre el pliegue. También se ensayaron 1024×768, 390×844 y 320×568 en ambos temas con scroll vertical permitido, sin scroll horizontal ni controles superpuestos. Fullscreen y sus diálogos funcionaron. Carga se prueba con diálogo visible; el criterio de simultaneidad sin overlays se aplica al estado de observación.

Comparación válida antes/después, `adc-clean`, Replay pausado en 0, tema oscuro: capturas `browser-before3-{1649x928,1366x660}.png` frente a `browser-delivery3-base-comparable-*.png`. A 1366×660 el ritmo de la base terminaba en y=855,41 (fuera de viewport); ahora en y=460,57. El canvas de base tenía 202 px de caja y ~144 px útiles con sus antiguos márgenes; ahora 344/304. A 1649×928, base 519/~461 y entrega 612/572. Estas capturas son de la base aprobada, no de la entrega rechazada. Las capturas estáticas no se presentan como pruebas dinámicas del autor.

Contraste medido con estilos calculados y composición alfa, una vez transcurrida la transición de color: mínimos de texto normal/etiquetas 5,8229:1 claro y 7,4817:1 oscuro; paleta FC 6,1953:1 claro y 7,3387:1 oscuro; bordes de controles habilitados 3,6138:1 claro y 3,9903:1 oscuro. No se redondean ratios insuficientes. Texto grande y etiquetas se examinan con su umbral correspondiente. Los controles medidos tienen objetivo 44×44; no se afirma auditoría universal WCAG de todos los elementos históricos. Color lleva texto; Tab/Shift+Tab, Escape, retorno de foco, un modal abierto y una scrollbar se comprobaron. El foco del botón que inicia una carga permanece dentro del diálogo mediante `aria-disabled` y una guarda real de operación pendiente, sin permitir doble carga.

### Resultados numéricos y recursos

La referencia matemática independiente, fixtures constantes/escalón/impulso/seno/picos, tiempos irregulares, gaps, duplicados, invalidaciones, lotes y causalidad cumplen las tolerancias de §1. La oscilación artificial de 50 Hz tiene RMS derivado/RAW **0,5932501381**. Impulso: máximo 1 → **0,6321205588**, atenuación 36,79 %. Pico gaussiano sobre base 500: 700 → **688,0961982**; amplitud sobre base 200 →188,0962, pérdida **5,95 %**. Desplazamiento del máximo en estos dos fixtures muestreados: **0 ms**. Esto no demuestra retardo cero general ni preservación morfológica; el filtro es causal y deforma la amplitud. No es una mejora diagnóstica acreditada.

Un streaming fabricado de 120.000 muestras en diez minutos, entregado por lotes de 100, mantuvo como máximo 2.001 muestras de FC y 4.001 visuales a 200 Hz. La FC final fue 75 lpm. Son límites de retención comprobados, no un perfil de heap de larga duración del navegador. El límite agregado de cgroup cubre todo el árbol de procesos; `--max-old-space-size=1024` por sí solo no lo haría. Antes de grupos pesados hubo aproximadamente 6,8–7,0 GiB MemAvailable, presupuesto reducido a 2 GiB, más de 4 GiB de margen previo y swap cero. No se cambió configuración del sistema ni se cerraron procesos personales.

Picos finales de cgroup: frontend 238.018.560 bytes/22,71 s; backend+puentes+primer lint/build 463.589.376 bytes/19,40 s; lint/build de entrega 269.922.304 bytes/0,67 s. El último navegador consumió un pico agregado de 625.025.024 bytes en 25,09 s, conservado en `browser-delivery3-resources.json`; no confundir el resumen residual de systemd de 256K al finalizar con `memory.peak` medido dentro del grupo. Todos los grupos finales terminaron con exit code 0 y sin OOM.

Fallos conservados de desarrollo: Node18 en PATH inicial; límite de tareas insuficiente para Chrome; áreas de trazado 290/293/252 px en estados concretos; comparación de contraste durante una transición; comprobación de recorte que no contemplaba la capa fullscreen; errores del guion al serializar nodos o alternar tema; foco perdido al deshabilitar el botón durante carga; expectativa antigua de cinco ejemplos tras añadir el sexto; selector textual del test de aviso tras introducir su nombre accesible; ancho mínimo móvil que no descontaba la scrollbar y estado de cabecera superpuesto a 320 px. La comprobación final también mide los controles frente al ancho útil y al indicador de estado, sin ese solapamiento. Se corrigieron sus causas y se volvió a comprobar el alcance afectado. No se contaron esos intentos como PASS ni se eliminaron aserciones científicas para obtenerlo. El warning inicial de lint del guion también quedó corregido.

## 9. Matriz de aceptación de #143

| ID | Evidencia nueva / resultado | Límite |
|---|---|---|
| U01 | 83 escenarios del navegador; FC/ritmo completos en cuatro tamaños desktop y ambos temas | Carga bajo modal; revisión humana pendiente |
| U02 | Modal FC/análisis; foco y altura/scroll antes/después iguales; CPU App conserva estado | No prueba de usuarios clínicos |
| U03 | Referencia artificial, resultado y EOF parcial visibles; historial bajo demanda; regresión `inferencePresentation` | No episodios medidos |
| U04 | Contrastes calculados, teclado, foco y scrollbar única | Criterios delimitados, no certificación WCAG |
| U05 | Reflow a 320 px y fullscreen PASS | Zoom nativo 200 % MANUAL_PENDING |
| U06 | `signalHierarchy`: FC 72 verde + AFIB fabricada simultáneas | Prueba de composición, no inferencia |
| C01 | `signalObservation`: las trece fronteras requeridas PASS | La paleta no amplía el detector |
| C02 | Núcleo/presentación: inválidos, falta de perfil/reloj/calidad, desconexión y antigüedad PASS | Calidad clínica NOT_VERIFIED |
| C03 | Demostración en diálogo: seis valores; FC productiva y solicitudes no cambian | Valores directamente fabricados |
| C04 | Borrador de otra fuente rechazado; cambio de fuente retira perfil; seek lo conserva | No se infiere identidad clínica |
| F01 | `issue142Mode` App/hook: 5/8/10/20, escala, tema y filtro; FC=75/RR=800 constantes. Resize en navegador conserva lectura | HTTP/scheduler controlados en CPU, navegador separado |
| F02 | App productivo: congelación sigue mostrando FC75→60/RR1000; WS/MQTT y antigüedad retiran vigencia | Dispositivo simulado |
| F03 | Pausa, 0,5/1/2, seek, reinicio/EOF con reloj original; CPU y navegador | No captura real |
| F04 | Núcleo lotes1/10/32/grande, épocas/relojes y discontinuidades; regresiones #141 conservadas | Sin reparar amplitudes ni tiempos |
| V01 | Recurrencia independiente, warmup, causalidad y deformación cuantificada en §8 | No calidad morfológica clínica |
| V02 | OFF devuelve misma referencia RAW; ON no cambia FC/RR/estado/requests; ventanas y X conservados por regresiones | Nunca se ejecutó modelo real |
| V03 | Limpiar conserva FC/consumidor; seek/reset reconstruyen prefijo | Filtro inicia warmup por segmento |
| V04 | Tiempo/perfil inválido abstiene; discontinuidades separan trazado; sucesor auxiliar excluido | Guardia propia, no autorización FCN |
| I01 | 308 frontend +127 backend +15 puente, sin fallos | No repetir ciencia de #142 |
| R01 | Retención larga acotada, cgroup y cierre de procesos | No prueba de uso continuo clínico |
| D01 | Diez dimensiones documentales en §5; usos separados y FCN A0 incompatible | Amplitudes reales no inspeccionadas |
| D02 | Procedimiento y deuda de episodios en §6 | DESIGNED/NOT_IMPLEMENTED/NOT_PERFORMED; FN/FC máxima pendientes |

Dictamen: **READY_FOR_AUTHOR_REVIEW**. A1 operativo; A2 documental con conclusión negativa de compatibilidad directa; B diseñado y pendiente de implementación/medición. La excepción admitida por este encargo para documentar procedimientos no ejecutados no equivale a validación clínica ni a aprobación del cierre por el autor. Falta revisión manual de los elementos modificados y aceptación final. Ninguna transición administrativa realizada.

## 10. Inventario y control de versiones

Veinte archivos rastreados modificados y seis nuevos, todos de esta entrega. Índice vacío; HEAD y rama permanecen los de la cabecera. No staging ni operaciones remotas.

| Grupo | Rutas |
|---|---|
| App y entrada | `frontend/src/App.jsx`; `frontend/src/hooks/useEcgReplay.js`; `frontend/src/hooks/useEcgWebSocket.js`; `frontend/src/lib/ecgIngestion.js`; `frontend/src/lib/referenceReplay.js` |
| Presentación | `frontend/src/components/DataSourceControls.jsx`; `EcgMonitor.jsx`; `EcgToolbar.jsx`; `InferencePanel.jsx`; `ReplaySourceControls.jsx`; `StatusPanel.jsx`; `TechnicalPanel.jsx` (todos en el mismo directorio); `frontend/src/styles/app.css` |
| Ejemplo de señal artificial | `backend/src/research/researchService.js`; `backend/test/research.test.js` |
| Regresiones adaptadas | `frontend/src/lib/inferencePresentation.test.js`; `issue142Mode.test.js`; `replaySourceControls.test.js`; `signalHierarchy.test.js`; `runTests.js` (todos en `frontend/src/lib`) |
| Nuevos | Este informe; `frontend/src/lib/heartRatePresentation.js`; `frontend/src/lib/signalObservation.js`; `frontend/src/lib/signalObservation.test.js`; `frontend/src/lib/ecgCore.test.js`; `frontend/scripts/checkIssue143Browser.mjs` |

`ecgCore.test.js` contiene las diez pruebas originales que antes estaban al final del runner monolítico; se ejecutan sin retirar cobertura. `runTests.js` conserva los archivos anteriores y añade el núcleo nuevo, uno por proceso. Los tests de estructura se ajustan a diálogos/historial y nombres accesibles conservando sus comprobaciones de identidad, soporte, llegada, permisos y callbacks. La expectativa del catálogo ahora enumera los seis IDs exactos; no acepta cualquier longitud.

`integrity.json` en la evidencia privada verifica igualdad byte a byte con HEAD de detector, consumidor analítico, cliente de inferencia, executor FCN, coordinador C142 y contratos #94/#104/#107. No hay diff en `ml` ni firmware. Integridad recalculada por SHA-256, coincidente con la referencia histórica aprobada:

- Ledger: `567184660bd6aefe02699ab07ab116a2ddc301a7c3428e93a0978fd697d592ae`.
- Estado consumido C142: `15ebbe7f7cfac42415d9ff2955011ba4f8b486b1682805ad6af945fca9cb2e3f`.

No se abrieron pesos ni amplitudes para recalcular integridad; los resultados científicos y presupuesto se conservan. La ubicación de evidencia está ignorada por Git; capturas, logs, perfil de Chrome y manifiestos privados no están propuestos para publicación. `delivery-inventory.json` contiene rutas y SHA-256 de los archivos de esta entrega, y `delivery.diff` el diff completo, incluyendo los nuevos, fuera del índice. `git diff --check` y validación de enlaces relativos del informe pasan. La comprobación de procesos/puertos de prueba queda en `cleanup.txt`; no se terminaron procesos personales.

## 11. Arranque y revisión manual del autor

**El frontend ha cambiado; requiere revisión manual del autor.** Estas pruebas pendientes no se atribuyen a comprobaciones anteriores de #141/#142 ni al autor. Desde la raíz, terminales separadas y Node22 instalado (`nvm use 22` si corresponde):

```bash
npm --prefix backend start
```

```bash
npm --prefix frontend run dev
```

URL predeterminada `http://localhost:5173`, API/WS `localhost:4000`. Vite indica la URL efectiva si hay un puerto ocupado; no arranques duplicados de servidores personales. Reinicia el backend actualizado para disponer del nuevo ejemplo de picos. Para una revisión solo con datos fabricados, se recomienda sustituir el primer comando por la variante aislada de la misma aplicación y fijar explícitamente puertos/orígenes:

```bash
ECG_ISOLATED_TEST=true ECG_FCN_EXECUTOR_CONFIG= PORT=4000 npm --prefix backend start
```

```bash
VITE_ECG_API_URL=http://localhost:4000 VITE_ECG_WS_URL=ws://localhost:4000/ws/ecg npm --prefix frontend run dev -- --port 5173 --strictPort
```

No se cambia `.env`. En aislamiento no habrá Directo físico ni biblioteca privada. Los ejemplos se eligen desde la web. Esta entrega no autoriza usar Registros reales de desarrollo, cargar FCN ni repetir C142.

| Recorrido (máximo seis) | Pulsaciones / resultado esperado / evidencia humana pendiente |
|---|---|
| 1. Observación | Arrancar, abrir la URL, comprobar FC arriba y Análisis de ritmo inmediatamente debajo; en espera hay — y motivo. Un solo acceso Información técnica. Verificar legibilidad en la ventana habitual. |
| 2. Señal y FC | Replay → Capturas/CSV → Probar con datos de ejemplo → Captura artificial · picos periódicos → Cargar ejemplo. Reproducir hasta >5 s o llevar cursor al 60 %. Esperar ~75 lpm, R-R800 ms. Alternar Filtro OFF/ON, ventana5/8/10/20 y pausa/seek. Cambia dibujo, no la FC de un mismo soporte. Limpiar no borra analítica; Reiniciar sí reconstruye desde el principio. |
| 3. Paleta automática | La FC válida de 75 lpm aparece verde sin pasos de configuración. No hay selector ni opción de desactivar los colores; la ausencia de FC se mantiene neutra. En Datos de ejemplo abrir Prueba de colores y pulsar los seis valores: solo cambia esa previsualización. Cerrar conserva señal y FC. |
| 4. Ritmo de referencia | Replay → MIT-BIH → Datos de ejemplo → Referencia artificial B. Configurar análisis → Simulador de integración si no está seleccionado. Reproducir/seek: FC no aplicable, resultado artificial y referencia separados con intervalo. EOF muestra cola incompleta; Historial permite revisar los intervalos anteriores. Ninguna salida es clínica. |
| 5. Indisponibilidad | Ejemplo de hueco: cursor ~40,8 %, FC —. Ejemplo sin reloj: filtro no disponible y FC Tiempo no verificable; aviso abre detalle de importación. Opcionalmente pasar a Directo y detener únicamente tu backend de revisión: mostrar desconexión y ninguna FC vigente; volver a iniciarlo. |
| 6. Accesibilidad modificada | Ambos temas, fullscreen, Configurar/Historial/Información técnica con Tab, Shift+Tab y Escape. En Chrome real, menú ⋮ → Zoom200 %: comprobar cabecera, controles, cierre de diálogos y scroll vertical sin recorte. Volver100 %. Este zoom nativo sigue pendiente aunque reflow automatizado haya pasado. |

Después: revisión/aceptación del autor, decisión sobre deuda documentada de episodios y FN/FC máxima, revisión del diff y autorización independiente de commit/PR. No se asignan horas reales ni se cierra #143 automáticamente.

## 12. Referencias de criterio, consulta del 27/10/2026

- [AHA — All About Heart Rate](https://www.heart.org/en/health-topics/high-blood-pressure/the-facts-about-high-blood-pressure/all-about-heart-rate-pulse): orientación de reposo 60–100 y variabilidad individual; no define nuestras consignas 25/200.
- [FDA — Human Factors Considerations](https://www.fda.gov/medical-devices/human-factors-and-medical-devices/human-factors-considerations): usuarios, contexto e interfaz como fuentes de errores de uso; no aprobación de esta aplicación.
- W3C/WAI WCAG2.2: [color](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html), [contraste de texto](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html), [contraste no textual](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html), [ampliación](https://www.w3.org/WAI/WCAG22/Understanding/resize-text.html), [reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html), [tamaño mínimo](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html), [foco no oculto](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html) y [patrón modal](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/). Umbrales concretos, no declaración de conformidad integral; objetivo44 distinto del mínimo24 y sus excepciones.
- [cgroup v2, kernel](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html) y [gestión de grupos, systemd](https://systemd.io/CONTROL_GROUP_INTERFACE/), junto a `systemd.resource-control(5)` local y valores efectivos del grupo. [CLI Node22](https://nodejs.org/docs/latest-v22.x/api/cli.html) no pudo consultarse mediante la herramienta web; versión/ejecución y límite V8 verificados localmente. No se confunde old space con memoria total.


## 13. Cierre controlado de rama y alcance — 28/10/2026

Decisión expresa del autor en la conversación: finalizar esta rama y preparar su PR hacia `develop` sin nuevas inferencias reales, entrenamientos ni mejoras de precisión. La biblioteca local y el recorrido FCN experimental pueden integrarse con pruebas y bloqueo efectivo sin GO. La comprobación real propuesta anteriormente se difiere y deja de ser una condición de cierre de #143. No se solicita otro GO ni se implementa persistencia adicional de historial.

### 13.1. Procedencia de la DoD y contraste final

La consulta del cuerpo remoto de #143 mediante el conector GitHub devuelve 404; no se afirma haberlo verificado en vivo. Se contrasta el alcance original conservado en los prompts aportados por el autor —«Issue143_Completo_Filtro_FC_5_Colores», §10, y su sustituto «Issue143_Reinicio_UX_Senal_FC_Ritmo», §§1.1, 13 y 17— con las evidencias de este informe y la decisión actual. Son fuentes de encargo del autor; la matriz siguiente es un desglose operativo, no una transcripción literal del cuerpo remoto.

| Obligación de #143 | Evidencia vigente | Estado técnico y límite |
| --- | --- | --- |
| Filtro visual realmente operativo y aislado | Receta §1; `signalObservation`, conexión App/ingestión y regresiones OFF/ON/RAW en §§8–9 | PASS de ingeniería; FC, X y detector histórico conservados. No afirma limpieza diagnóstica |
| FC independiente del canvas y cinco colores | Contexto RAW previo a descartes, estados de vigencia, perfil explícito, fronteras y demostración artificial (§§2/4/8) | PASS de ingeniería. Rango del detector ~27,27–200 lpm; rojo extremo no acredita detección fuera del rango |
| Dictamen de compatibilidad de señal propia | Diez dimensiones documentales contrastadas en §5 | PASS del estudio; A0/ADC incompatible con FCN MLII/mV/360 Hz, clasificación propia no habilitada |
| Procedimiento y estado de episodios | Agrupación, identidad, censura, métricas y asociación propuestas en §6 | Procedimiento documentado; DESIGNED / NOT_IMPLEMENTED / NOT_PERFORMED. No se presenta como evaluador o campaña realizados |
| Funciones investigadas y diferidas | FC máxima/FN y zonas deportivas, transferencia a señal propia, QRS/R-R y episodios identificados | No implementadas o no verificadas según §§4–6; continuarán mediante futuras decisiones e issues independientes, sin asignar fechas o GO |
| Interfaz, pruebas y fuentes | §§8–12; biblioteca y revisión de seguridad enlazadas abajo | Automatización verificada. Revisión visual del autor y zoom nativo 200 % pendientes |
| Aceptación y cierre | Solicitud actual autoriza preparar commit/publicación/PR, conserva revisión previa al merge | Aceptación final y cierre administrativo pendientes; no se marca Done |

La lectura local de los 36 registros train/validation queda acreditada por las 39 comprobaciones originales y por la conservación de lector, catálogo y split. Los ocho registros test y cuatro excluidos continúan bloqueados; no se usa test como ejemplo ni se cambia su split. Véase [biblioteca y demostración local](mitbih_demostracion_fcn_local.md), §§2–5 y 10–11. Las evidencias de apertura originales se reutilizan con su procedencia; la batería de cierre no vuelve a leer amplitudes reales.

RAW y filtro siguen en buffers distintos; FC consume RAW acotado y las solicitudes de análisis no reciben el derivado. La FCN nueva requiere un GO privado válido y activación expresa; sin ese archivo no carga pesos ni crea una campaña. La revisión anterior corrigió la dependencia de referencia y dos defectos del diario, con pruebas artificiales. No se crea GO en este cierre. El historial existente de la nueva FCN sigue acotado a la sesión; no se añade historial persistente.

La eliminación de la doble scrollbar se conserva: diálogo con overflow oculto, superficie limitada a su caja y un único `dialog-body` desplazable. Evidencia Chrome de biblioteca y §8; los archivos de geometría/CSS se conservan. Una sola scrollbar no sustituye la comprobación humana del zoom nativo.

D02 sigue PENDING_ACADEMIC_SCOPE_RESOLUTION, #139 FREEZE_BLOCKED y #122 NOT_PERFORMED/BLOCKED. Son pendientes científicos independientes de esta DoD; no se consideran resueltos ni nuevos bloqueos de #143. C142 mantiene 4/4 parejas equivalentes, 8/8 operaciones consumidas y cuatro salidas N, incluido AFIB→N de 203/10–20 s. No se modifican ni reejecutan checkpoint, normalizador, split, ledger o resultados.

### 13.2. Verificaciones finales efectivamente ejecutadas

Batería secuencial final: **508 tests PASS**, sin fallos ni omisiones: 325 frontend en 21 archivos separados, 139 backend seleccionados, 21 del diario/GO de demostración, ocho del lector con fixtures, seis del puente #125/#141 y nueve del puente web #142. Lint sin errores/advertencias y build PASS. No se ejecuta el executor real, ninguna campaña, carga de pesos o forward.

Chrome sobre la aplicación actual y backend aislado: **83 escenarios de #143 PASS** más **27 de biblioteca PASS**, ejecutados en grupos sucesivos con respuestas artificiales. Ambos temas, escritorio/reflow, filtro/FC, configuración e historial, teclado/foco, fullscreen y scrollbar única. La biblioteca intercepta sus páginas con fixtures identificados; no se presentan como lecturas reales ni inferencias. Zoom nativo 200 % continúa MANUAL_PENDING.

Cada grupo incluye sus descendientes bajo MemoryMax=1.536 MiB, MemorySwapMax=0 y TasksMax=512. Antes de las pruebas había más de 6,35 GB de MemAvailable, dejando más de 4 GiB fuera del presupuesto. Picos agregados: batería CPU 1.023.909.888 bytes; Chrome #143 737.533.952 bytes; Chrome biblioteca 576.913.408 bytes. Todos terminaron con exit code 0, sin OOM; no se finalizaron procesos del autor.

`metadata-safety.json` acredita sin abrir DAT/ATR: 36 fuentes train/validation permitidas con archivos locales legibles; ocho test y cuatro excluidas rechazadas por el contrato. Lector/catálogo/split se conservan frente a las evidencias originales. Autorización FCN y directorio de campaña nuevos ausentes. `integrity-final.json` conserva los nueve objetos históricos protegidos ajenos a los dos informes actualizados. El hash runtime Node/Python sigue `cbe2db1f6109d6022a9d99cf4b5af53b180a8a4f39eae73385b13c9861792c21`.

Evidencias privadas nuevas: `checks-summary.json`, `test-counts.json`, `final-run.log`, `browser-143-final-checks.json`, `browser-library-final-checks.json`, capturas artificiales y archivos `*-resources.json` en el directorio de cierre. Se diferencian de las pruebas históricas de §§8–9 y no se suman repeticiones como cobertura nueva. `git diff --check`, enlaces relativos e inventario apto para publicación revisados; los 54 archivos de rama se limitan a código, pruebas, metadatos de catálogo y documentación.

### 13.3. Git, publicación y revisión pendiente

Rama verificada `feat/issue-143-filtro-visual-fc-perfiles`; HEAD inicial de este cierre `fff9bf5f1f78422c77707e037d8d5059f13a5029`. Se conservan los commits previos `ba761608dee6442ecf685b91e1cc82057ebf7f5f` y `fff9bf5f1f78422c77707e037d8d5059f13a5029`. Al iniciar había exactamente ocho archivos de la revisión focalizada modificados, coincidentes con su inventario; el índice estaba vacío. Este cierre añade únicamente documentación a ese alcance. No se recupera trabajo descartado ni se reescribe historia.

`origin/develop` almacenado localmente: `4ae744260ff8bd811dfe79e14754401378d46506`, ancestro de la rama; sobre esa referencia el diff completo contiene 54 archivos de código, pruebas y documentación. No existen conflictos con esa referencia almacenada. `git fetch origin develop` falla por autenticación HTTPS («could not read Username»), por lo que no se acredita sincronización ni mergeabilidad con el remoto vigente. El conector de GitHub también devuelve 404. No se requiere ni se ejecuta rebase/merge/force-push para preparar el commit local.

Los datos, modelos, autorizaciones, diarios, capturas, logs, resultados privados y temporales quedan fuera del conjunto versionable y se conservan localmente. Evidencia de cierre: `private/issue143/closure-20261028/`, ignorada por Git, con inventario, diff íntegro y verificaciones. Las observaciones anteriores describen el estado previo al commit/publicación; el SHA final y el resultado de esas operaciones se entregan por separado.

Revisión humana mínima antes de merge: comprobar en la app habitual filtro OFF/ON con el ejemplo artificial de picos, FC y paleta contextual; abrir Información técnica/biblioteca con una sola scrollbar y cierre accesible; en Chrome al 200 % nativo comprobar cabecera, controles y diálogos sin solapamiento ni pérdida de acceso. Los recorridos automatizados previos se conservan; no se atribuye al autor esta revisión pendiente. No hace falta ejecutar FCN para completarla.

**Dictamen de alcance: READY_FOR_PR_REVIEW.** Las obligaciones de estudio e ingeniería son verificables; la aceptación final queda pendiente de revisión visual del autor. Publicación/PR y estado remoto se comunicarán según su resultado real. Sin merge ni cierre automático. Este registro ayuda al cierre técnico posterior de Sprint 10, pero no declara completada #145 ni ninguna aceptación académica pendiente.
