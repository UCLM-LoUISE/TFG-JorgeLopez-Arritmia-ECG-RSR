# Prueba visual del rediseño del frontend ECG

## Objetivo

Definir un protocolo reproducible para revisar el frontend `ECG Research Monitor` después del rediseño, cubriendo:

- jerarquía visual y predominio del canvas;
- modos Directo y Replay CSV;
- estados vacíos, de conexión y de reproducción;
- controles del visor y del transporte;
- pantalla completa orientada a presentación;
- responsive;
- navegación por teclado y reducción de movimiento;
- permanencia de las limitaciones académicas y no diagnósticas.

Esta prueba es técnica y de interacción. No valida la señal como ECG clínico, no certifica la estimación R-R/pulso y no autoriza uso diagnóstico.

Es una capa adicional de regresión visual e interactiva. No sustituye las evidencias previas del [visor en Directo](prueba_visualizacion_web_ecg_tiempo_real.md), el [Replay CSV](prueba_replay_csv_visor_ecg.md) ni la [estimación R-R/pulso](prueba_estimacion_rr_pulso_experimental.md).

## Alcance de la evidencia de esta sesión

Fecha de referencia: **15 de julio de 2026**.

En esta sesión se ejecutó validación automatizada sin hardware real:

```text
npm test         → 11 pruebas correctas
npm run lint     → correcto
npm run build    → correcto; 36 módulos transformados
```

`npm ci` instaló 27 paquetes desde el lockfile y `npm run dev` dejó Vite operativo en `http://127.0.0.1:5174/`; el puerto predeterminado `5173` ya estaba ocupado durante esta sesión.

También se cargó y reprodujo de forma interactiva en Chrome headless:

```text
docs/tests/fixtures/ecg_replay_sample.csv
```

Resultado:

| Comprobación | Resultado |
| --- | ---: |
| Filas totales | 36 |
| Muestras válidas | 36 |
| Filas ignoradas | 0 |
| Duración normalizada | 3500 ms |
| Frecuencia temporal detectada | 10 Hz |
| Campos reconocidos | 13 |
| Advertencias | 0 |

La regresión actual de Chrome headless completó **44/44 comprobaciones**. Verificó el botón único `Reproducir / Pausar / Reanudar`, la invariancia de tiempo, contador y descripción del canvas durante 850 ms de pausa, la reanudación posterior, la ausencia de congelación en todos los estados Replay, los estados vacíos progresivos, la previsualización de metadatos antes de reproducir, los chips compactos, ambos temas, presentación y la matriz responsive. No registró excepciones ni errores de consola de la aplicación.

Una segunda integración con un WebSocket simulado y datos anónimos completó **7/7 comprobaciones** de Directo. Al congelar, canvas, pulso, R-R, ADC, picos y contexto permanecieron invariantes mientras `LiveSourceBar` avanzó de 21 a 38 muestras; al reanudar, el visor recuperó el buffer actual. Cambiar después a Replay eliminó botón, badge y snapshot congelado. Esta simulación valida la coordinación del frontend, no una conexión WebSocket/MQTT/TLS real.

Se conserva también la trazabilidad de la pasada anterior: un CSV sintético irregular de 1 s confirmó que el scrub al 50 % seleccionaba 500 ms y 2 de 3 muestras. Las capturas temporales de auditoría permanecieron en `/tmp` y no se añadieron al repositorio.

No se conectó un ESP8266, un sensor ECG ni una persona. Tampoco se valida aquí una sesión MQTT/TLS real. El fixture es sintético y solo demuestra el flujo de parseo y replay.

La auditoría responsive actual cubrió `1920×1080`, `1440×900`, `1366×768`, `1080×800`, `820×800`, `620×800`, `390×844` y `360×800` sin detectar desbordamiento horizontal. En todos esos tamaños mantuvo visibles la limitación de uso y la semántica exclusiva de Replay. Sigue siendo recomendable repetir el recorrido con navegador gráfico, teclado y lector de pantalla antes de la defensa.

En el tema claro actual, el texto secundario `#465f68` alcanza `6.78:1` sobre tarjeta blanca y el borde fuerte `#7b929b` alcanza `3.12:1` sobre la superficie `#f8fafb`. Superan respectivamente WCAG AA para texto normal (`4.5:1`) y el contraste no textual de componentes (`3:1`). Los controles activos visibles conservaron una altura mínima de 44 px.

## Preparación

Instalar y arrancar el frontend:

```bash
cd frontend
npm ci
npm run dev
```

Abrir:

```text
http://localhost:5173/
```

Para Replay CSV, usar el fixture sintético anterior. Para Directo sin backend, comprobar `Conectando` y `Backend no disponible`; `Reconectando` corresponde a la interrupción de una conexión que antes llegó a abrirse. Para comprobar MQTT y recepción real se necesita el backend y una fuente MQTT de prueba; documentar expresamente si la fuente es sintética o hardware real.

No utilizar ni subir capturas privadas de `ml/data/real/` como evidencia visual.

Antes de versionar resultados, confirmar que siguen ignorados `.env`, `backend/.env`, `frontend/.env`, `node_modules/`, `frontend/dist/`, `firmware/ecg-device/include/secrets.h`, `firmware/ecg-device/.pio/` y todo `ml/data/real/*`.

## Matriz de resoluciones

Cada viewport debe revisarse con zoom del navegador al 100 %, en tema oscuro y, al menos una vez por grupo, en tema claro.

| Resolución | Perfil esperado | Puntos principales | Estado de esta sesión |
| --- | --- | --- | --- |
| `1920×1080` | Escritorio / proyector | Canvas dominante, panel lateral visible y presentación con todos los controles. | Sin overflow horizontal; presentación revisada |
| `1440×900` | Portátil ancho | Controles sin solapamiento y panel lateral utilizable. | Sin overflow horizontal |
| `1366×768` | Portátil | Altura útil del canvas, replay compacto y sin recortes críticos. | Sin overflow horizontal |
| `1080×800` | Portátil estrecho | Presentación, panel lateral y transporte sin solapamientos. | Sin overflow horizontal |
| `820×800` | Tablet horizontal | Visor y métricas apilados con scroll natural. | Sin overflow horizontal |
| `620×800` | Tablet estrecha | Controles envolventes y lectura en una columna. | Sin overflow horizontal |
| `390×844` | Móvil | Acciones en fila propia, canvas a ancho completo y una columna de métricas. | Sin overflow horizontal |
| `360×800` | Móvil estrecho | Sin desbordamiento horizontal; transporte y toolbar siguen siendo operables. | Sin overflow horizontal; acciones y contexto visibles |

Para cada resolución:

1. comprobar que no existe scroll horizontal;
2. comprobar que ningún texto esencial queda cortado sin alternativa accesible;
3. confirmar que los chips de uso experimental y ADC sin calibrar siguen visibles;
4. confirmar que el canvas conserva una altura útil;
5. abrir y cerrar los diálogos de capturas e información técnica;
6. verificar Directo, Replay CSV y `Pantalla completa` cuando el tamaño lo permita.

## Checklist general

- [ ] La cabecera muestra `ECG Research Monitor` y el subtítulo de adquisición y visualización ECG.
- [ ] El selector `Directo / Replay CSV` identifica claramente la fuente activa.
- [ ] El estado global incluye texto, no depende solo del color.
- [ ] El estado detallado tiene un único propietario visual y no se repite en cabecera, canvas, lateral y barra inferior.
- [ ] Directo con señal usa verde, Replay azul, la espera tonos neutros, la atención accionable ámbar y los errores rojo.
- [ ] No existe una segunda copia redundante del estado operativo en la cabecera.
- [ ] El chip `Uso experimental · no diagnóstico` es visible junto al contexto de la señal.
- [ ] El chip `ADC crudo · 0–1023 · sin calibrar` comunica la escala sin presentarla como mV.
- [ ] Los chips siguen visibles en tablet, móvil y pantalla completa sin ocupar una banda horizontal independiente.
- [ ] `Información técnica` conserva las limitaciones ampliadas sobre clasificación, detección QRS, derivación y latencia.
- [ ] El canvas es el elemento visual dominante.
- [ ] No se muestran mV, `25 mm/s`, `10 mm/mV` ni otra calibración no implementada.
- [ ] La derivación desconocida se presenta como `Derivación no confirmada`.
- [ ] El tema claro reforzado diferencia fondo, superficies, bordes, texto secundario, controles deshabilitados y cuadrícula; el tema oscuro conserva la misma jerarquía semántica.
- [ ] No hay mensajes que afirmen diagnóstico, paciente estable, ritmo normal o arritmia detectada.
- [ ] Una excepción de render controlada muestra el estado `El visor no ha podido continuar`, la limitación no diagnóstica y una acción para recargar, en vez de una pantalla vacía.

## Checklist de modo Directo

### Sin backend

- [ ] Al abrir la aplicación se muestra primero un estado de conexión comprensible.
- [ ] Si el backend no responde, aparece `Backend no disponible` o reconexión, no un genérico ambiguo.
- [ ] El estado explica que la reconexión es automática.
- [ ] El estado vacío del canvas indica qué ocurre y qué revisar.
- [ ] `Información técnica` muestra fase y reintentos WebSocket sin afirmar nada sobre el dispositivo.

### Con backend y MQTT de prueba

- [ ] WebSocket conectado y MQTT no disponible se distinguen visualmente.
- [ ] WebSocket y MQTT conectados, pero sin muestras, muestra `Esperando muestras`.
- [ ] Al recibir muestras, el estado cambia a `Recibiendo muestras`.
- [ ] Si dejan de llegar muestras durante el umbral de actividad, aparece `Sin muestras recientes`.
- [ ] La interfaz no atribuye automáticamente la ausencia de datos al dispositivo.
- [ ] El canvas actualiza trazado y valor ADC.
- [ ] Los metadatos solo aparecen cuando existen en la muestra; sin ellos se muestra una única explicación contextual.
- [ ] `Congelar trazado` está deshabilitado mientras haya menos de dos muestras y explica el requisito.
- [ ] Con dos o más muestras, `Congelar trazado` fija canvas, marcadores y análisis lateral asociado al instante.
- [ ] Mientras el trazado está congelado, la adquisición y el buffer real continúan y `LiveSourceBar` sigue actualizándose.
- [ ] `Reanudar trazado` recupera el buffer y el análisis actuales.
- [ ] Cambiar a Replay elimina cualquier snapshot congelado de Directo.
- [ ] `Vaciar señal` vacía el buffer sin cerrar WebSocket.
- [ ] Tras un cierre WebSocket se observa reconexión automática.
- [ ] Un payload MQTT malformado informa el error sin presentar MQTT como desconectado si la conexión sigue activa.

No marcar estos puntos como validados con hardware si únicamente se publicaron payloads sintéticos.

## Checklist de capturas locales

- [ ] El diálogo se abre, anuncia su título y recupera el foco al cerrarse.
- [ ] Una captura solo puede iniciarse en Directo y exige un identificador de sujeto válido.
- [ ] Iniciar captura muestra sujeto, sesión y estado de guardado activos.
- [ ] Mientras se guarda, el selector Replay queda bloqueado y explica el motivo.
- [ ] Finalizar captura devuelve una confirmación visible y actualiza la biblioteca.
- [ ] `Actualizar` vuelve a consultar las sesiones sin perder un error de API real.
- [ ] Una sesión guardada puede cargarse en el mismo flujo Replay.
- [ ] El borrado de sesión exige un `alertdialog`, comienza con foco en `Cancelar` y solo borra después de confirmar.
- [ ] El borrado de sujeto exige una confirmación diferenciada y explícita.
- [ ] Un error de listar, iniciar, finalizar, cargar o borrar se muestra dentro del diálogo y no se comunica solo mediante color.
- [ ] Tras cerrar el diálogo, una operación completada conserva una notificación breve sin exponer datos privados.

## Checklist de Replay CSV

### Carga

- [ ] Al entrar en Replay no se muestran errores de WebSocket o MQTT.
- [ ] El estado inicial explica que se debe cargar una captura.
- [ ] El selector de archivos acepta el fixture sintético.
- [ ] Arrastrar y soltar el fixture produce el mismo resultado.
- [ ] Durante la lectura se expone estado de carga mediante `aria-busy`.
- [ ] Tras la carga aparecen nombre, tamaño y 36 muestras válidas.
- [ ] Se muestran 36 filas, 0 ignoradas y frecuencia temporal de 10 Hz.
- [ ] Los 13 campos reconocidos son visibles o consultables.
- [ ] Antes de reproducir, el panel contextual previsualiza únicamente los metadatos realmente reconocidos en el CSV.
- [ ] Si el CSV no incluye contexto, aparece una explicación única y no una cuadrícula repetitiva de `No informado`.
- [ ] El fixture no produce advertencias.
- [ ] Un CSV sin columna `value` produce un error claro y accionable.
- [ ] Un CSV parcialmente válido informa filas ignoradas y mantiene las válidas.
- [ ] Valores fuera de `0–1023` generan advertencia y no se presentan como calibrados.

### Transporte

- [ ] El control principal muestra `Reproducir` cuando la captura está preparada.
- [ ] Durante la reproducción, ese mismo control cambia a `Pausar` y conserva un único punto de decisión temporal.
- [ ] Al pausarlo, el mismo control cambia a `Reanudar` y posición y buffer permanecen estables.
- [ ] `Reanudar` continúa desde la posición pausada.
- [ ] Replay no muestra `Congelar trazado` ni mantiene un snapshot visual independiente del transporte.
- [ ] `Reiniciar` vuelve a tiempo cero y deja la captura preparada.
- [ ] El salto `−5 s` respeta el inicio.
- [ ] El salto `+5 s` respeta el final.
- [ ] El scrub permite desplazarse al inicio, mitad y final.
- [ ] El texto accesible del slider anuncia tiempo actual y duración.
- [ ] Las velocidades `0.5×`, `1×` y `2×` modifican el avance sin duplicar muestras.
- [ ] Al llegar al final aparece `Finalizado`.
- [ ] Reproducir después del final reinicia la captura.
- [ ] Cambiar a Directo pausa el replay.
- [ ] El mismo canvas, escala, cuadrícula y panel de métricas se reutilizan en ambos modos.

El fixture dura 3.5 s; por ello, los saltos de 5 s alcanzan directamente los límites. Para comprobar saltos intermedios debe utilizarse otro fixture sintético más largo, nunca una captura privada versionada.

## Checklist del canvas

- [ ] Las ventanas `5`, `8`, `10` y `20 s` actualizan las etiquetas del eje X.
- [ ] La escala automática evita una línea visualmente plana cuando existe poca amplitud.
- [ ] La escala ADC completa fija el rango `0–1023`.
- [ ] La cuadrícula puede ocultarse y recuperarse.
- [ ] El texto `Cuadrícula visual sin calibración clínica` es visible cuando corresponde.
- [ ] El control se etiqueta `Marcadores R?` y los puntos se muestran como `R?`, no como picos clínicos confirmados.
- [ ] Ocultar `Marcadores R?` elimina los marcadores sin alterar la estimación del panel.
- [ ] El trazado permanece dentro del área de dibujo.
- [ ] Al redimensionar no se aprecia estiramiento incorrecto ni pérdida de nitidez notable.
- [ ] Los estados sin muestras, carga, error y finalización son explicativos.

## Checklist de R-R y pulso experimental

- [ ] Sin muestras, pulso y R-R muestran `Pendiente` sin raya ni unidad huérfana y explican qué dato falta.
- [ ] Con un único candidato `R?` no se calcula un intervalo ni pulso.
- [ ] Con dos candidatos separados por un intervalo aceptable se muestra el último R-R aproximado.
- [ ] Con varios candidatos se usan como máximo los intervalos documentados y el cálculo se actualiza al avanzar el buffer.
- [ ] Intervalos menores de 300 ms o mayores de 2200 ms no se presentan como aceptados.
- [ ] Sin evidencia suficiente, el análisis distingue `Sin datos`, `Analizando señal` o `Sin intervalo válido`, y el pulso permanece en `Pendiente`.
- [ ] Si existen varios picos pero ningún intervalo aceptado, el análisis muestra `Sin intervalo válido`.
- [ ] Cuando existe estimación, el análisis muestra `Estimación disponible` y comunica cuántos intervalos aceptados por el algoritmo se utilizaron.
- [ ] El panel presenta candidatos de pico, intervalos aceptados y rango ADC reciente, sin convertir el rango en una medida de calidad clínica.
- [ ] El caveat `Marcadores orientativos sobre ADC crudo; no equivalen a una detección QRS clínica` permanece visible.
- [ ] No aparecen etiquetas de confianza clínica ni una clasificación diagnóstica derivada de este algoritmo.
- [ ] `Marcadores R?` oculta o muestra los marcadores sin modificar el cálculo del panel.
- [ ] En Directo, `Congelar trazado` fija también pulso, R-R, ADC, picos y contexto para que no contradigan al canvas; `LiveSourceBar` continúa reflejando la adquisición.
- [ ] En Replay, el transporte controla conjuntamente avance del canvas y actualización del análisis.
- [ ] Tras alcanzar el límite de 12000 muestras, la estimación sigue recalculándose con cada lote nuevo.

## Checklist de pantalla completa para presentación

- [ ] El botón `Pantalla completa` activa el layout de presentación mediante una acción del usuario.
- [ ] Si Fullscreen API está disponible, el contenedor ocupa la pantalla.
- [ ] Si fullscreen es rechazado, el layout de pantalla completa sigue activo en la pestaña.
- [ ] Canvas, estado, pulso aproximado, R-R y ADC permanecen visibles.
- [ ] Los chips `Uso experimental · no diagnóstico` y `ADC crudo · 0–1023 · sin calibrar` permanecen visibles.
- [ ] El selector `Directo / Replay CSV` permanece visible y permite reconocer la fuente activa.
- [ ] Las acciones globales permanecen visibles, incluida la salida de pantalla completa.
- [ ] El workbench de Directo permanece visible al presentar la adquisición en vivo.
- [ ] El workbench de Replay permanece visible al presentar una captura y conserva carga y transporte.
- [ ] El análisis de picos y el contexto de adquisición permanecen visibles en el lateral.
- [ ] `Estado técnico` o `Detalles del replay` permanece visible y contraído hasta que el usuario decide abrirlo.
- [ ] Los elementos se reorganizan para aprovechar la pantalla, sin eliminar controles ni datos respecto al modo normal.
- [ ] El botón `Salir de pantalla completa` permanece accesible.
- [ ] `Escape` sale de fullscreen o del layout de pantalla completa.
- [ ] El modo funciona en tema oscuro y claro.

## Checklist de teclado y accesibilidad

- [ ] El recorrido con `Tab` sigue un orden coherente desde cabecera hasta controles.
- [ ] Todos los elementos interactivos muestran foco visible.
- [ ] `Enter` y `Espacio` activan selector de fuente, toolbar, transporte y acciones globales.
- [ ] Los estados activos de fuente, ventana, opciones y velocidad exponen `aria-pressed`.
- [ ] El input de archivo puede abrirse sin ratón.
- [ ] Las flechas modifican el slider de progreso.
- [ ] Los diálogos anuncian su título y mantienen el foco dentro mediante el comportamiento nativo del navegador.
- [ ] `Escape` cierra los diálogos.
- [ ] Los borrados muestran un `alertdialog`, foco inicial en `Cancelar` y confirmación explícita.
- [ ] WebSocket/replay anuncian cambios importantes sin mensajes continuos molestos.
- [ ] El canvas ofrece un resumen textual mediante `aria-label`.
- [ ] La información no depende únicamente de verde, ámbar o rojo.
- [ ] Con `prefers-reduced-motion: reduce` no hay pulsos ni transiciones persistentes.
- [ ] Los controles táctiles principales conservan objetivos de al menos 44 px.

Antes de cerrar la validación de accesibilidad debe repetirse el recorrido con un lector de pantalla. Este documento no afirma que esa prueba se haya ejecutado en la sesión actual.

## Capturas recomendadas

Guardar evidencias sin datos personales y nombrarlas de forma descriptiva, por ejemplo:

1. `frontend_directo_backend_no_disponible_1440x900.png` — estado vacío y explicación técnica.
2. `frontend_directo_muestras_sinteticas_1920x1080.png` — solo si se etiqueta claramente que la fuente MQTT es sintética.
3. `frontend_replay_fixture_preparado_1440x900.png` — dropzone, previsualización de metadatos y chips de limitación.
4. `frontend_replay_fixture_reproduciendo_1366x768.png` — canvas, progreso y métricas experimentales.
5. `frontend_presentacion_replay_1920x1080.png` — layout de tribunal sin datos privados.
6. `frontend_informacion_tecnica_1024x768.png` — estado, buffer y caveat de latencia.
7. `frontend_replay_movil_390x844.png` — transporte táctil y canvas.
8. `frontend_directo_movil_360x800.png` — estado vacío sin desbordamiento horizontal.
9. `frontend_tema_claro_768x1024.png` — contraste y reorganización tablet.

No subir CSV reales, nombres de personas, rutas con información privada ni capturas que permitan identificar a un sujeto. Si se usa una sesión real solo para revisión local, anonimizar también la captura de pantalla antes de incorporarla a documentación.

## Limitaciones conocidas

- La evidencia automatizada cubre tests, lint, build, replay sintético, Directo simulado y geometría de los viewports auditados entre 1920 y 360 px; no es una comparación visual de píxeles ni sustituye una revisión humana completa.
- Las once pruebas unitarias cubren cinco casos del parser CSV, tres de estados operativos y tres de políticas de interfaz. El motor de Replay, canvas, congelación integrada, límite del buffer y estimación R-R/pulso conservan comprobaciones de integración o checklist, pero no una suite unitaria dedicada.
- Las integraciones headless validan el botón único de Replay, la congelación exclusiva de Directo, el panel progresivo, la previsualización de metadatos y la paleta clara; queda pendiente una sesión equivalente con navegador gráfico y usuarios representativos.
- No se verificó hardware real, contacto de electrodos, MQTT/TLS real ni reconexión física del dispositivo.
- El frontend no puede confirmar si el dispositivo está conectado; solo observa WebSocket, estado MQTT comunicado y llegada de muestras.
- No existe timestamp absoluto sincronizado en el dispositivo, por lo que no se muestra latencia extremo a extremo.
- La señal es ADC cruda, no está calibrada en mV y la derivación no está confirmada.
- La estimación R-R/pulso usa máximos locales y umbral simple, sin filtrado ni validación clínica.
- El rango ADC reciente del panel no equivale a calidad de señal ni estado fisiológico.
- El parser procesa el CSV en el hilo principal; no se ha medido la experiencia con archivos muy grandes.
- El buffer conserva como máximo 12000 muestras.
- La carga manual funciona sin backend; la biblioteca y la gestión de capturas no.
- Fullscreen depende del soporte y las políticas del navegador.
- El canvas ofrece descripción textual, pero no una tabla accesible de todas las muestras.
- La prueba con lector de pantalla, la revisión clínica con usuarios y la revisión manual completa de todas las resoluciones permanecen pendientes.

## Criterio de cierre de la prueba visual

El rediseño puede considerarse visualmente validado cuando:

1. todas las resoluciones de la matriz estén revisadas y documentadas;
2. no exista desbordamiento horizontal ni pérdida de controles esenciales;
3. Directo y Replay comuniquen estados distintos y accionables;
4. la pantalla completa mantenga canvas, selector, acciones, workbench, análisis, contexto, detalles técnicos y chips de limitación;
5. el recorrido por teclado y la reducción de movimiento sean correctos;
6. cualquier evidencia con señal indique si es sintética o real;
7. las limitaciones esenciales permanezcan visibles mediante los chips y ampliadas en `Información técnica`.
