# Estado de la plataforma ECG y pendientes — 29/10/2026

> **Continuidad posterior al merge #155, cierre #145 — 29/10/2026.** La base local `develop`, `4bfbc2bef9d86bea2218de37257194490d1bd716`, ya integra `6a00a9f` y `71e8883`. Las referencias inferiores a corrección «fuera de develop» o integración pendiente describen el corte anterior al merge y quedan superadas por este hecho Git, sin certificar checks o cierres remotos. El [cierre técnico de Sprint 10](../sprint/cierreSprint10.md) y el [inventario C7](../sprint/inventarioSprint10_C7.md) consolidan las deudas con alcance parcial para revisión del autor. No se declara otra campaña, revisión visual o aprobación científica.

Este documento consolida evidencia local para la tutoría anunciada por el autor para el 29/10, aproximadamente a las 16:00 (Europe/Madrid). La reunión no se declara celebrada y no se atribuye ninguna aprobación al tutor. La revisión es documental: no se ejecutaron modelos, nuevas pruebas, lecturas de amplitudes o ensayos humanos. Los informes fechados se conservan como fuentes históricas; esta síntesis distingue lo integrado de lo pendiente y no modifica el protocolo experimental.

## 1. Estado verificable y procedencia Git

La plataforma permite Directo experimental, Replay de capturas y biblioteca de referencia, ventanas analíticas independientes del dibujo, filtro visual separado y consulta de resultados con su soporte original. La integración informática está más avanzada que la validación fisiológica y predictiva. No existe base para presentar el conjunto como monitor clínico ni para afirmar que FCN clasifica correctamente las capturas propias.

| Entrega | Evidencia local de integración | Límite de la afirmación |
|---|---|---|
| #141, consumidor analítico | Merge PR #152, `bab68e1e1e11916d42d3d40f8aa97e5e9bfdb710` | Se conserva aceptación técnica del autor; estado remoto de la issue no consultado |
| #142, inferencia y Replay | Merge PR #153, `4ae744260ff8bd811dfe79e14754401378d46506` | Equivalencia C real aceptada como integración, no eficacia clínica |
| #143, filtro/FC y biblioteca | Merge PR #154, `1b766aa01758b7a3685e2f912016f37d31e6d076` | Integración no resuelve episodios, dominio ADC ni aprobación científica global |
| Correcciones posteriores de Directo/eventos/FC | Commit `6a00a9f7b229766ca30100e9a3176809d15b368e`, padre `1b766aa…`, rama `fix/ecg-directo-trazado-y-ruido` | Está fuera del `develop` local; publicación, PR, checks y merge remotos no verificados |

Al comenzar la revisión, HEAD era `6a00a9f…` y el árbol estaba limpio. `develop` y `origin/develop` almacenado localmente señalaban `1b766aa…`. No hubo fetch. Un intento de consulta de issues mediante el conector GitHub devolvió HTTP 422: repositorio inexistente o no accesible para la cuenta conectada; no se obtuvo su estado. Por tanto, las expresiones antiguas «sin commit» de la corrección y «integración pendiente» de #141–#143 ya no describen correctamente el estado local. No se infiere que las issues estén cerradas o que una nueva PR exista.

## 2. Qué hace cada parte y qué no demuestra

| Área | Implementado o demostrado | Pendiente o límite |
|---|---|---|
| Adquisición propia | Un canal A0/ADC, transmisión MQTT/TLS, backend/WS y Replay de archivos; trazabilidad documentada | Derivación y calibración clínica no acreditadas; aislamiento no acreditado; cadencia observada ≈189,5–190,3 muestras/s en tres tramos, no prueba de 200 conversiones físicas/s |
| Fidelidad de datos | 5.266/5.266 muestras archivadas conservadas en amplitud, índice y tiempo en cotejo MQTT→CSV→ingestión/observación reconstruidas | No había archivo WS de esa sesión para certificar su entrega histórica completa al navegador; no es una garantía sobre toda captura futura |
| Consumidor #141 | Ventanas de 10 s anteriores a descartes del canvas, identidades, gaps, resets y soporte temporal | No detecta ondas R ni clasifica por sí solo; ADC variable no se convierte en MLII/mV/360 Hz |
| Filtro visual #143 | OFF=RAW; ON=derivado causal con receta fija `visual_observed_exp/1.0.0`; entrada del modelo y FC permanecen separadas | Atenuación/deformación y retardo documentados; no acredita recuperación morfológica, supresión del origen físico del ruido o limpieza diagnóstica |
| Eventos e intervalos | E1… provisionales, extremos RAW, IDs/revisión, corchetes en ms y soporte exacto de la FC | Son máximos técnicos del detector histórico, no R anatómicas identificadas. Candidato causal nuevo `NOT_PROMOTED` |
| FC y colores | Media de tres intervalos aceptados, vigencia/indisponibilidad explícitas; desde el 02/11, colores automáticos permanentes con referencia visual de adulto en reposo (sin confirmación de perfil clínico) | Exactitud fisiológica no validada. Cinco colores contextuales implementados; no equivalen a las zonas deportivas 50–100 % de FC máxima |
| Biblioteca MIT-BIH | Catálogo de 48; lectura local ordinaria de 28 train y ocho validation, paginada y en reloj/unidades originales | Ocho test y cuatro excluidos permanecen bloqueados; 201/202 comparten grupo pero no se concatenan; no relectura de amplitudes en esta actualización |
| FCN experimental | Servicio integrado; comparación offline/web C142 real terminada | Nueva demostración de biblioteca `DEFERRED / NOT_PERFORMED; BLOCKED_WITHOUT_GO`; seleccionar el nombre del modelo no autoriza ejecutarlo |
| Señal propia e IA | Estudio documental de compatibilidad de #143 A2 terminado con dictamen negativo para entrada directa | A0/ADC, derivación desconocida y cadencia variable no satisfacen FCN MLII/mV/360 Hz; falta una propuesta defendible para su papel científico |
| Episodios | Procedimiento de agrupación, límites, censura, asociación y métricas propuesto | `DESIGNED / NOT_IMPLEMENTED / NOT_PERFORMED`; intervalos del visor e historial no equivalen a episodios validados |
| Sintético | Fixtures artificiales identificados útiles para pruebas de ingeniería | No acreditan por sí solos el generador McSharry protocolizado en #106/#144, ni AFIB sintética válida o augmentación científica |

Fuentes: [#141 §16](issue_141_consumidor_analitico.md), [#142 §§22–23](issue_142_inferencia_replay_dos_fuentes.md), [#143 §§1–6 y 13](issue_143_filtro_visual_fc_perfiles.md), [biblioteca y demostración §§2–5 y 10–11](mitbih_demostracion_fcn_local.md), [Directo §13](ecg_directo_fidelidad_visual.md#13-continuación-verificada-eventos-intervalos-y-soporte-de-fc-28102026), [generación #106](../ml/issue_106_generacion_ecg_sintetica.md).

## 3. Evidencia que debe conservarse, incluso si es adversa

**C142:** cuatro parejas offline/web exactamente equivalentes, tolerancias cero y ocho operaciones consumidas. Las cuatro salidas fueron N; la ventana del registro 203 entre 10 y 20 s tiene referencia AFIB y fue clasificada como N. Esta campaña demuestra que ambas rutas implementan la misma operación para esas entradas; no prueba generalización, sensibilidad clínica ni evaluación final independiente. No se puede reusar su presupuesto.

**Eventos/FC:** el detector histórico conserva sus cifras, ahora trazables. La v2 causal privada tuvo FC disponible solo durante 7,91 %, 6,54 % y 6,76 % de las tres capturas completas de desarrollo. Conserva el caso artificial adverso de 150 lpm frente a una referencia declarada de 75: TP=8, FP=8, FN=0 y cobertura de pares consecutivos 0/7. El candidato no está activo ni debe presentarse como solución validada. Las 50 regresiones de ingeniería PASS incluyen aserciones que conservan ese fallo; su evaluación de exactitud sigue FAIL.

**Capturas del autor del 29/10:** permiten observar marcas, corchetes y aritmética compatible con las cifras visibles: 795/631/695 ms producen 84,9 lpm y 614/605/656 ms producen 96 lpm. Esa observación no identifica R, no etiqueta cada latido y no sustituye una comparación con referencia competente. El salto histórico aproximado 100→49 lpm sigue sin correspondencia exacta acreditada con un tramo archivado.

**Ciencia pendiente:** D02 `PENDING_ACADEMIC_SCOPE_RESOLUTION`; #139 `FREEZE_BLOCKED / NO_REFIT_THIS_VERSION`; #122 `NOT_PERFORMED/BLOCKED`; valor incremental R-R pendiente. El autor separó formalmente estos asuntos de la comprobación técnica C142. La separación no aprueba el freeze global ni acredita suficiencia académica del TFG.

## 4. Pruebas históricas reutilizadas y revisión humana

| Corte de evidencia | Resultado registrado | Interpretación |
|---|---|---|
| Cierre #141 | 133 frontend + seis puente PASS; lint/build | Ingeniería artificial CPU, aceptación del autor con escenarios manuales delimitados |
| Cierre #143/biblioteca | 508 tests PASS; 83 + 27 escenarios Chrome artificiales; lint/build | Baterías de esa versión; no sumar rondas repetidas como cobertura nueva |
| Lectura de biblioteca | Una página de cada uno de los 36 registros y tres comprobaciones adicionales | Evidencia real histórica de lectura, no ejecución FCN ni nueva lectura en esta revisión |
| Corrección eventos/FC | 357 frontend + 13 backend PASS; después 32 regresiones afectadas, lint/build y 16 controles Chrome finales | El ajuste final no repitió la batería completa; evidencia CPU y navegador distinguida |
| Procedencia señal archivada | 5.266 muestras, 275 mensajes y 275 recibos cotejados | Igualdad limitada a los recorridos/archivos declarados |

Las versiones, comandos, hashes, picos de memoria y fallos de arnés conservados se consultan en los informes fuente. No se ha ejecutado ninguna de esas baterías el 29/10 por esta actualización documental. El paquete privado de revisión independiente tiene segmentos predefinidos y plantilla vacía; no se ha recibido una anotación competente ni enviado las capturas al tutor.

La revisión de cabecera al 200 % de #142 fue comunicada por el autor. Para #143 hay imagen posterior del autor al 200 % y observación limitada a esa vista. Los eventos añadidos después no heredan automáticamente una revisión completa de diálogos, controles y zoom; se deben registrar los escenarios efectivamente comprobados antes de aceptar ese alcance. No se exige repetir pruebas ya comunicadas ni hacer nuevas adquisiciones con personas.

## 5. Trabajo restante y decisión necesaria para el cierre

La correspondencia #140/S10-06, #144/S10-10 y #145/S10-13 procede del historial del autor y los títulos de las fichas locales; estas fichas del 20/10 conservan su estado histórico `PENDIENTE_ID_REAL`. No se afirma haber comprobado la asignación o el tablero remoto hoy.

| Trabajo | Estado documentado al corte | Próxima acción mínima |
|---|---|---|
| Integrar corrección Directo/eventos | Commit local disponible; fuera de develop local | Revisar diff de entrega, privacidad, revisión visual de alcance pendiente, PR/checks/merge con autorización; no necesita entrenar un detector nuevo |
| #140 evaluación final | No acreditada; condicionada a freeze y autorización específica de test | Resolver primero alcance científico y lista exacta; mantener test reservado. Preparar checklist no equivale a evaluación realizada |
| #144 generador técnico | Protocolo #106; implementación/validación no acreditadas por los documentos revisados | Decidir si se implementa el mínimo McSharry con su protocolo o se difiere formalmente con impacto; no confundirlo con fixtures manuales |
| #145 cierre técnico Sprint 10 | Consolidación en preparación; no se ha localizado `docs/sprint/cierreSprint10.md` al iniciar esta revisión | Inventario para C7, matriz objetivo/evidencia/pendiente, horas declaradas, destinos y aceptación; comprobar estado remoto antes del cierre administrativo |
| D02 / #122 / contribución propia | Decisión académica pendiente; no existe decisión posterior suficiente comunicada por el autor | Presentar al tutor comparación realmente realizada y estudio negativo; acordar suficiencia o un experimento nuevo acotado |
| FC, eventos y R-R | Trazabilidad implementada; exactitud y referencia competentes pendientes | Decidir alcance de validación del TFG y posible anotación independiente del paquete fijo; evitar cambiar etiquetas para simular validación |
| Zonas deportivas / FN | FC máxima de referencia y FN no definidos | Aclarar si se requieren además de los colores contextuales actuales y bajo qué definición |
| Episodios y señal propia en IA | Propuesta/estudio, sin evaluación de episodios ni clasificación ADC habilitada | Acordar el mínimo académico exigible y sus criterios de aceptación, sin autorización implícita de ejecución |
| C5/C6, C7/C8 y entrega académica | Seguimiento paralelo, no DoD satisfecha por esta documentación | Revisar avance real del autor y reserva; C5/C6 no son gates de #145, pero sí obligaciones académicas que permanecen |

Las reservas históricas de #140 y #144 eran 0 h iniciales. La ficha operativa #145 reservaba 2 h para consolidación, no para investigación. El plan del 20–25/10 no se extiende retroactivamente al 29; horas humanas reales siguen `NO_REPORTADAS` salvo declaraciones explícitas que se registren aparte. Tiempo de Codex, duración de pruebas y marcas de commits no son horas humanas.

## 6. Preguntas concretas de plataforma para la tutoría

1. **Aportación propia:** ¿resulta suficiente la comparación reproducible de los métodos realmente ejecutados y el estudio negativo de QRS, manteniendo R-R como hipótesis pendiente, o exige el TFG una nueva comparación propia? La respuesta debe resolver D02 expresamente; no se presupone aprobación.
2. **Papel de señal propia:** dado el dictamen de incompatibilidad A0/ADC→FCN y la ausencia de etiquetas, ¿qué estudio técnico/científico se acepta para cumplir su presencia en IA sin inventar diagnósticos ni equivalencias de dominio?
3. **FC y localización:** ¿qué referencia y anotación competente pueden usarse para evaluar eventos e intervalos? Mientras no existan, el producto muestra E1… y FC experimental, sin llamar R a los máximos.
4. **Alcance final:** ¿son exigibles en esta entrega el generador reducido, episodios y zonas deportivas de FC máxima, o se acepta un diferimiento justificado con procedimiento y límites? Un acuerdo debe indicar alcance, evidencia y fecha, no solo «mejorarlo».

Las opciones científicas sobre repetir entrenamiento, nueva hipótesis o mantener los resultados negativos se detallan en el estado de IA preparado para la tutoría. Ninguna pregunta ni esta documentación autoriza entrenamientos, nuevas inferencias, acceso a test, flasheo o ensayo humano. El aislamiento eléctrico sigue sin acreditarse; las pruebas de software pueden continuar con datos archivados y fixtures sin conectar personas.

## 7. Registro de esta actualización

Se añaden avisos fechados a los informes #141, #142, #143, Directo, biblioteca, demostración FCN y estimación inicial R-R para corregir únicamente su lectura actual, conservando las secciones históricas y sus hashes como referencias de aquellos cortes. Los originales se respaldan en el inventario privado de documentación del 29/10. La [decisión post-tutoría del 06/10](decisiones_post_tutoria_2026-10-06.md) se conserva byte a byte porque su SHA-256 `50408840561f2fa74b6faa1086a953d4d415bc4a13a1619e9993261e024c3351` está fijado en la construcción del dataset: sus frases de implementación pendiente pertenecen a esa fecha y la evolución se documenta aquí, sin alterar la autoridad congelada. No se alteran campañas, código, datos, autorizaciones, checkpoints, normalizadores, splits, ledger o resultados. Los enlaces y el diff documental se revisan localmente. No hay staging, commit, publicación ni envío al tutor en esta intervención.
