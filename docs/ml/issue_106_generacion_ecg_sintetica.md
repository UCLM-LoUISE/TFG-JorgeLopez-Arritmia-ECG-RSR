# Issue #106 · Selección y protocolo de ECG sintético

## Lectura de continuidad — 29/10/2026

Se conserva la selección documental `mcsharry_constant_rr_technical_v1` para pruebas técnicas. El plan posterior de [#135](../sprint/issue_135_alcance_recursos_sprint10.md) dejó el generador #144 en backlog, sin reserva humana inicial; la previsión inferior de implementarlo en Sprint 9 no acredita que se ejecutase entonces ni que esté cerrado. Esta actualización no aporta un resultado de ejecución de #144.

Los ejemplos artificiales de la aplicación y los fixtures de ingeniería no se presentan como ECG humano, una validación de este generador o una autorización de entrenamiento/augmentación. Tampoco acreditan AFIB sintética fisiológicamente válida. El alcance científico vigente y las decisiones para el tutor se resumen en [estado_ia_ritmos_2026-10-29.md](estado_ia_ritmos_2026-10-29.md). El protocolo y las fuentes históricas inferiores se mantienen; no se genera señal ni se reabre el experimento.

**Fecha:** 10 de octubre de 2026. **Estado:** selección documental para revisión. Generador, pruebas de señal e integración todavía no implementados.

**Base local:** `6e6b6a9034fefa6590b6b183970df4bfe494ae1a`, integración de #105 mediante PR #115. Rama local: `docs/issue-106-ecg-sintetico-reproducible`.

## 1. Decisión y alcance

Se selecciona una **adaptación matemática reducida del modelo de McSharry et al. (2003)**, con RR constante, para `TECHNICAL_TESTS`. Sprint 9 escribirá una implementación propia desde las ecuaciones y parámetros publicados. No se selecciona una traducción del código ECGSYN, una dependencia NeuroKit2 ni una reproducción completa del simulador original.

El identificador previsto es `mcsharry_constant_rr_technical_v1`. Su especificación se recoge en [synthetic_ecg_protocol_v1.json](../../ml/configs/rhythm_v1/synthetic_ecg_protocol_v1.json). Seleccionar el método no significa que su implementación esté validada. No se ejecuta la prueba pequeña opcional de #106 porque la decisión puede cerrarse documentalmente.

Se conserva N=0/AFIB=1, ventana principal de 10 s, MLII/mV/360 Hz, preparación identidad de #104, grupos y splits existentes, reserva del test y congelación de #85. Los dos RF de #103 no se repiten. El sintético no cambia G2 ni la comparación de #105.

Replay mantiene dos fuentes principales: MIT-BIH real anotado y capturas propias reales. El sintético es un recurso separado, con Replay opcional. A0/ADC no se convierte en MLII/mV y las capturas propias siguen sin ground truth clínico. El filtro visual continúa separado de la preparación científica del predictor. Esta issue no modifica adquisición, FIFO/concurrencia, web o memoria académica.

## 2. Búsqueda y nivel de evidencia

Consulta del 10 de octubre de 2026 en artículos originales, páginas oficiales de PhysioNet, repositorios de autores y documentación de bibliotecas. Se buscaron `ECGSYN McSharry 2003`, `ecg_simulate ECGSYN license`, simulación de episodios AF con plantillas y generación ECG mediante GAN/difusión. No es una revisión sistemática ni una búsqueda de todas las implementaciones existentes.

Se distinguen **P**: artículo primario, **R**: recurso/código/documentación oficial y **D**: decisión o adaptación del TFG. El coste indicado es una estimación cualitativa, no una medición. No se descargan ni abren señales, plantillas, pesos o datasets. La lectura web de cabeceras de código sirve para auditar procedencia, sin copiarlo al proyecto.

## 3. Matriz de candidatos

Referencias P1–P3 y R1–R8 en §12. `REJECTED` se refiere al alcance inicial, no a inferioridad general del método.

| Método | Familia | Paper primario | Código oficial | Licencia | Single-lead | Ritmos defendibles | AFIB defendible | Parámetros | Usa datos reales | Coste | Riesgo leakage | Reproducibilidad | Decisión |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Adaptación propia McSharry con RR constante | Matemática | P1, ecuaciones 1/4 y tabla I | Implementación propia pendiente, R1 solo como referencia | MIT prevista para expresión original, sin port | Un canal abstracto, no MLII | Escenario técnico PQRST periódico | No validada | RR, morfología, fase, paso numérico, ruido separado | Ninguno en el TFG | Bajo, CPU, sin fit | Sin origen real individual | Configuración/entorno/semilla, pendiente ejecutar S9 | **SELECTED** |
| ECGSYN oficial C 1.0.0 | Matemática | P1 | R1/R2 | GPL-2.0-or-later en cabecera, GPLv3 en ficha, dependencias NR aparte | Una señal escalar | PQRST y variabilidad temporal del modelo | No acreditada por P1 | HR, HRV, espectro RR, sampling, ruido | No necesita plantillas del TFG | Compilación no autosuficiente | Bajo si no se calibra con datos reales | Seed disponible, dependencias restringidas | **REJECTED** |
| ECGSYN oficial MATLAB/Octave 1.0.0 | Matemática | P1 | R1/R3 | GPL-2.0-or-later, distribución PhysioNet GPLv3 | Una señal escalar | PQRST y HRV modeladas | No acreditada por P1 | HR/HRV, ángulos/pesos/anchos, ruido, sampling | No necesita plantillas del TFG | Otro runtime y gestión GPL | Bajo sin ajuste real | Fijar runtime/RNG/archivos | **RESERVE** |
| NeuroKit2 `ecg_simulate` | Matemática y aproximación por wavelet | P1 para rama ECGSYN | R4, release v0.2.12 localizado, documentación de desarrollo consultada | Proyecto MIT, procedencia del port ECGSYN requiere revisión | Sí, `multileads` genera 12 canales | Rama ECGSYN, sin evidencia AF específica | No acreditada | HR/HRV, duración, sampling, RNG/ruido y morfología | No por defecto | Bajo/medio, dependencias Python adicionales | Bajo sin ajuste real | Versionar librería, métodos y RNG, no instalada | **CONDITIONAL** |
| Petrėnas/Sološenko, simulador ECG/PPG 1.3.1 | Híbrida: modelo y plantillas reales | P2 | R5 | GPLv3, derechos de assets deben revisarse por origen | Permite elegir canales, no equivalencia automática con MLII | Sinusal, episodios AF y latidos auriculares prematuros en ECG | Evidencia primaria específica, adaptación pendiente | RR, actividad atrial/ventricular, episodios, ruido | Sí en opciones de plantillas reales | MATLAB, assets grandes y adaptación | Alto si el origen individual no es trazable | Versionar assets/RNG/opciones/entorno | **RESERVE** |
| Adib et al., WGAN-GP | Generativa aprendida | P3 | R6 enlazado por P3 | Licencia del proyecto/pesos no verificada | Beats escalares, no continuidad 10 s demostrada | Latidos normales en el estudio | No para AF de ritmos | Arquitectura, entrenamiento y ruido latente | Sí, entrenamiento real | Fits y validación adicionales | Memorización, split/procedencia del entrenamiento | Código disponible, reproducción propia no ejecutada | **REJECTED** |
| Adib et al., Improved DDPM | Generativa aprendida | P3 | R6 y dependencia R7 | R7 MIT, no resuelve licencia de R6/pesos/datos | Beat 1D mediante representación 2D | Latidos normales en el estudio | No para AF de ritmos | Embedding, difusión, entrenamiento, de-embedding | Sí, entrenamiento real | El artículo usa dos V100 para difusión | Memorización y transformaciones de datos | Entorno y pesos sin reproducir | **REJECTED** |

### 3.1 Refutaciones relevantes

**P1/R1–R3:** ECGSYN ofrece control matemático, pero eso no prueba todas las patologías. El README C exige `dfour1.c` y `ran1.c` de Numerical Recipes y declara que no se incluyen por restricciones de redistribución. No se elige un binario antiguo para eludir esta dependencia. MATLAB/Octave conserva la licencia de su código, aunque se use externamente.

**R4:** la licencia global de NeuroKit2 es MIT. La función ECGSYN consultada se describe como traducción del script MATLAB de McSharry/Clifford. Esto justifica `LICENSE_REVIEW_REQUIRED`, no una acusación de incumplimiento ni afirmar que toda la biblioteca es GPL. Se localizó v0.2.12, pero el código detallado consultado corresponde a documentación de desarrollo `0.2.13.dev214` y a `master`. No se certifica identidad entre esos snapshots. `random_state` no garantiza por sí solo igualdad entre versiones. `multileads` tampoco justifica MLII.

**P2/R5:** sí existe evidencia de un simulador AF específico. Modela actividad atrial y ventricular, cambios de ritmo y ruido separado, en vez de convertir jitter en AF. El recurso incluye opciones con plantillas reales y tasas ECG de 250/500/1000 Hz, por lo que no entra directamente a 360 Hz. La trazabilidad de assets, MATLAB y la adaptación no se resuelven dentro de #106. La bradicardia extrema y taquicardia ventricular anunciadas en ese recurso corresponden a PPG, no a sus señales ECG.

**P3/R6–R7:** el estudio aprende latidos normales, no ventanas continuas AFIB. La publicación enlaza su repositorio, pero no se localizó licencia explícita del proyecto en la página raíz revisada. La MIT de la dependencia de difusión no concede derechos sobre todo el pipeline o sus pesos. No se afirma imposibilidad de ejecutar una versión reducida en 6 GB, ni que sintético garantice privacidad. Se descartan por tarea, validación, procedencia y presupuesto, sin ejecutar entrenamiento.

### 3.2 Alternativa basada en train propio

Componer o transformar segmentos de train sería **augmentación**, no generación fisiológica independiente. No se selecciona inicialmente. Un futuro derivado mantendría registro, grupo, intervalo, split de origen y hash. Mezclar varios orígenes requeriría registrar todos, sin inventar un nuevo sujeto. Concatenar beats no restituye automáticamente la dinámica de un ritmo ni legitima una etiqueta AFIB. Las plantillas no se extraerían de validation/test ni de las capturas propias sin ground truth. Ruido real externo también cuenta como un asset con procedencia y licencia, no como ruido paramétrico libre de origen.

## 4. Método seleccionado y criterios de elección

**P1:** McSharry, Clifford, Tarassenko y Smith. *A dynamical model for generating synthetic electrocardiogram signals*. IEEE TBME 50(3), 289–294, 2003. DOI [10.1109/TBME.2003.808805](https://doi.org/10.1109/TBME.2003.808805). El modelo emplea tres ODE y un ciclo límite con eventos PQRST. HR/HRV, espectro RR y morfología son elementos del método original. La implementación oficial escala amplitudes y añade ruido uniforme. LF/HF en este contexto describe el proceso RR del modelo, no las consignas de FC de la tutoría.

**D:** se conserva solo el núcleo periódico. `RR=60/HR`, constante durante cada artefacto. Se desactivan HRV, proceso LF/HF, deformación automática QT, ruido respiratorio y cambios de ritmo. Esto es una adaptación técnica, no reproducción fiel ni un nuevo simulador fisiológico validado.

| Criterio | Decisión razonada |
|---|---|
| 1. Validez para la finalidad | Modelo publicado y controles conocidos para longitud, reloj, fragmentación y parámetros. Fidelidad clínica no requerida ni acreditada |
| 2. Parámetros | RR, eventos PQRST, fase, integración y ruido explicitados. Sin defaults ocultos |
| 3. Seed/config | Igualdad de bytes exigida en entorno fijado, sin prometer igualdad universal |
| 4. Single-lead | Una serie abstracta `SYNTH_MODEL_Z`, sin atribuir derivación física |
| 5. 360 Hz | Se evalúa el modelo en rejilla de 360 Hz. No se remuestrea MIT-BIH. Error numérico pendiente de comprobar |
| 6. 10 s | Exactamente 3.600 muestras tras warm-up, intervalo semiabierto |
| 7. Episodios | Solo escenario constante por artefacto. Transiciones deshabilitadas |
| 8. Procedencia | Parámetros publicados y decisiones del TFG, sin plantillas ni ajuste local |
| 9. Licencia | Expresión propia desde el artículo, MIT prevista. Copia/port de código excluidos |
| 10. Implementación | ODE reducida, RNG y exportación pequeños. Sin GPU, MATLAB o fit generativo |
| 11. Leakage | Ninguna señal real utilizada. Seed y artefacto no representan un paciente |
| 12. Validación | Periodo, convergencia, ruido y metadatos tienen comprobaciones separadas |
| 13. S9 | `S9_FEASIBLE` para este mínimo, estimación pendiente de ejecución, sin habilitar AF/augmentación |
| 14. Valor para el TFG | Permite investigar fallos técnicos con entrada conocida y trazable, sin confundirlos con errores clínicos |

## 5. Especificación reducida para Sprint 9

El JSON es una especificación declarativa, no un ejecutable. Los valores siguientes son decisiones de ingeniería previas a observar señales sintéticas.

- Ecuaciones de P1: `dx/dt=alpha*x-omega*y`, `dy/dt=alpha*y+omega*x`, `dz/dt=-sum(a_i*d_i*exp(-d_i^2/(2*b_i^2)))-(z-z0)`. `alpha=1-sqrt(x^2+y^2)`, `omega=2*pi/RR`, `z0=0`. La diferencia angular se define firmada en `[-pi,pi)` para evitar ambigüedad de módulo.
- Tabla I de P1, orden P/Q/R/S/T: ángulos `[-60,-15,0,15,90]` grados, pesos `[1.2,-5,30,-7.5,0.75]`, anchos `[0.25,0.1,0.1,0.1,0.4]` radianes. Los pesos son coeficientes de la ODE, no amplitudes de picos medidas en mV. No se sustituyen por los ángulos distintos de defaults posteriores del software.
- Base de 60 lpm, fase inicial `pi`, estado inicial `(-1,0,0)`. RK4 propio, paso interno `1/1440` s, precisión float64. Warm-up de 20 s, con estado continuo. Guardar el estado y fase al terminar el warm-up y origen de tiempo reiniciado para el producto.
- Emitir las muestras en instantes `20 + i/360` s del modelo, `i=0..3599`, manteniendo continuidad de estado. El artefacto exportado tiene `time_ticks=i`, `ticks_per_second=360`, duración de soporte `[0,3600)` ticks y fin declarado 3600. La última muestra está en `3599/360`, no en 10 s.
- Un único canal, `lead=unknown`, `unit=model_z_unit`, calibración null. Conservar directamente z, sin escalado por mínimo/máximo, filtro o normalización. La escala matemática no se presenta como mV/ADC. La entrada del predictor MLII/mV sigue siendo incompatible. Un eventual adaptador requiere declarar este dominio, sin cambiar silenciosamente el enum de #94 ni tratar la fuente como MIT-BIH.
- Tres controles técnicos separados: base a 60 lpm, misma construcción a 90 lpm y base con ruido aditivo uniforme de semiamplitud 0,01 unidades del modelo. El segundo no se etiqueta como taquicardia clínica. El tercero conserva señal limpia y ruido por separado, sin representar ruido real medido ni cambiar el ritmo.
- Seed base `20261010`. El núcleo con RR fijo es determinista y no consume RNG. Para ruido se prevé NumPy `Generator(PCG64(seed))` en una instancia local, sin estado global ni dependencia del orden de lotes. Dos seeds pueden producir el mismo ECG limpio y eso no es un fallo. NumPy efectivo, Python y plataforma se registrarán en S9, sin instalación ahora.

La lectura de código para la auditoría no convierte esta ruta en una implementación de sala limpia certificada. S9 deberá escribir expresión original desde P1, documentar las diferencias anteriores y revisar el diff para evitar traducciones de los archivos consultados.

## 6. AFIB, etiquetas y escenarios

Estado: **`ECGSYN_AFIB_NOT_VALIDATED` / `AFIB_SYNTHETIC_BLOCKED` para la estrategia seleccionada**. No se afirma que toda simulación AF sea imposible. P2 permanece como alternativa específica en reserva.

| Propiedad | Adaptación seleccionada | Alternativa P2/R5 |
|---|---|---|
| Actividad atrial / P | Eventos PQRST fijos, sin supresión P ni f-waves | Actividad atrial separada y modelado específico AF |
| RR ventricular | Constante | RR sinusal/AF y transiciones modeladas |
| QRS | Componente morfológico del modelo, no QRS clínicamente validado | Actividad ventricular y variaciones descritas |
| Dinámica/intraepisodio | No habilitada | Episodios y variación según modelo |
| Sampling | 360 Hz previsto, por verificar numéricamente | Tasas documentadas distintas, adaptación pendiente |
| Ruido | Control separado, no etiología de AF | Ruido y artefactos independientes del ritmo |

Única etiqueta permitida en v1: `technical_periodic_pqrst`, con `label_origin=simulation/construction` y `model_class_id=null`. Describe exclusivamente un escenario técnico periódico P-Q-R-S-T generado por construcción mediante la adaptación reducida del modelo de McSharry. No significa N=0, ritmo sinusal normal clínicamente validado, paciente sano, ausencia de patología, ground truth clínico, MLII, mV calibrados ni AFIB negativa. `synthetic_afib_like`, `AFIB_simulated` y `automatic_N0_AFIB1_mapping` están prohibidos en este protocolo.

Cada artefacto registra un solo escenario `[0,3600)` con `episode_start_sample=0`, `episode_end_sample=3600`, `episode_type=technical_periodic_pqrst`, `construction_source=protocol/run_config`. Es un intervalo técnico conocido por construcción, no un episodio clínico. No se habilitan transiciones AF. Si se necesitan cambios técnicos futuros, deberán conservar estado, fronteras y semántica explícita en una revisión, sin concatenar señales independientes ni llamarlos AF.

## 7. Procedencia y aislamiento

Origen `fully_parametric`, `source_group=null` (ninguno), `source_records=[]`, `source_groups=[]`, `source_split=not_applicable`, `template_provenance=[]`. Se registran P1, versión del protocolo, versión del generador, seed y hash de configuración. Parámetros de una publicación no implican acceder a sus señales originales ni aportan validación clínica de esta adaptación.

No se ajustan parámetros a train/validation/test en v1. Los sintéticos se almacenarán separados del dataset real y no se incorporan a sus manifiestos, splits o soporte por sujeto/clase. Ninguna seed aumenta el número de pacientes.

Si una revisión futura utiliza plantillas o aprendizaje, todo ajuste se limita al train autorizado, incluido el train de cada fold. Cada derivado hereda todos sus orígenes/grupos y `source_split=train`, con hashes e intervalos. Un generador global identifica el conjunto de grupos de entrenamiento, sin asignar falsamente un único donante. Sin procedencia individual recuperable, esos assets no se habilitan para el experimento. Validation/test no sirven para elegir plantillas, calibrar o entrenar el generador. Las métricas históricas globales de #86 no se reutilizan para diseñarlo.

## 8. Manifiesto y hashes

La configuración mantiene `schema_version`, versiones semánticas, refs relativas y SHA-256, siguiendo las convenciones de los manifiestos existentes. Contiene un contrato de manifiesto con campos obligatorios y tipos. **No es todavía un JSON Schema ejecutado ni un manifiesto de señal generada.** `generator_version`, versiones de software y `artifact_hash` permanecen null hasta S9.

El manifiesto por artefacto exigirá método/paper/código de referencia/licencia, política de implementación, canal/unidad/fs/duración/N, seed, parámetros resueltos, escenario/intervalos/etiqueta y su semántica, procedencia, ruido, postprocesado, formato, entorno, hashes, límites y usos. También distinguirá `origin_type`, `source_group`, `label_origin`, `model_class_id`, `signal_epoch_id`, `clock_id`, `protocol_ref` y `run_config`.

Dos identidades diferentes:

1. **Protocolo:** `config_hash = sha256:` seguido del SHA-256 del JSON UTF-8 canónico, claves ordenadas, `ensure_ascii=False`, separadores `(',', ':')`, sin NaN y excluyendo únicamente el campo superior `config_hash`. Incluye la plantilla declarativa, con hashes de artefactos null. Ese documento no se rellena con resultados de generación.
2. **Ejecución S9:** cada manifiesto guarda `protocol_ref` con versión/hash del protocolo. Su `config_hash` identifica el objeto `run_config` resuelto y canónico, que incluye generador/versiones efectivas, señal, parámetros, seed, escenario, ruido, postprocesado, formato y procedencia. `run_config` no contiene hashes de resultados. La misma receta canónica se aplica a ese objeto completo. Variar seed/parámetro produce otra identidad sin reescribir el protocolo.

`artifact_hash` será un mapa de ruta relativa a SHA-256 de bytes de señal limpia, señal de salida, ruido y anotaciones si existen, sin incluir el propio manifiesto para evitar ciclos. Formato previsto: `.npy` sin pickle para arrays float64, JSON para manifiesto/intervalos. No se incluyen esos archivos ahora. Hash válido no equivale a plausibilidad fisiológica. El manifiesto incompleto o sin versión/hash real no es aceptable como evidencia de generación.

## 9. Implementación y validación S9

Responsable: Jorge, con asistencia técnica y revisión del diff. La aceptación se registra antes de utilizar los artefactos, sin acceder a señal real para ajustar el generador.

1. Escribir el núcleo reducido desde P1, revisión de atribución/licencia y tests de parámetros inválidos. Usar entorno de ritmos existente sin dependencia nueva por defecto.
2. Fijar versión/commit del generador, Python/NumPy/plataforma y las configuraciones resueltas. Los null documentales se sustituyen en el manifiesto de ejecución, no en este protocolo.
3. Generar solamente los tres controles de §5 en CPU, conservando RAW sintético, componente limpia y ruido. Cronometrar y registrar memoria efectiva, sin fingir mediciones previas.
4. Verificar reloj, longitud, finitud, formatos, configuración/hashes, repetibilidad y estado continuo entre fragmentaciones.
5. Validar periodo y convergencia numérica, y observar/explicar componentes morfológicos y efecto de parámetros. Informar fallos, sin declararlo validación clínica.
6. Verificar etiquetas por construcción, fronteras `[inicio,fin)`, origen y rechazo de AFIB/MLII. Confirmar separación del dataset real y ausencia de fit.
7. Si se decide Replay sintético opcional, especificar primero el adaptador/dominio y probar lotes/seek/reset. Esa integración no es condición de cierre del generador mínimo ni se implementa en #106.
8. Guardar informe pequeño y manifiestos/refs de artefactos locales. Si falla una condición, bloquear el uso afectado y revisar versión/receta, sin tocar test o desplazar experimentos principales.

| Nivel | Comprobación prevista | Condición objetiva |
|---|---|---|
| Técnico | Forma/reloj | 3.600 float64 finitos, un canal, ticks 0..3599, fs=360, fin=3600 y ninguna muestra duplicada/faltante |
| Técnico | Repetibilidad | Mismos bytes/hashes con mismo run_config y entorno fijado, incluso después de otra generación y de fragmentar la lectura |
| Técnico | Continuidad | Integración única antes del corte, sin reinicios en lotes, estado/fase del warm-up registrados. Continuidad no significa que toda diferencia entre muestras sea pequeña |
| Técnico | Integración | RK4 a 1440 frente a 2880 Hz sobre los mismos instantes. Error máximo, relativo al rango de z de la referencia, <=1e-4. Es tolerancia numérica elegida, no médica. Fallo exige revisión de receta |
| Construcción | Periodo | Vueltas del ciclo corresponden a RR objetivo. RR entre R interiores medidos con regla técnica fijada, error <=2/360 s, excluyendo solo extremos truncados y declarando conteos |
| Construcción | Ruido | Salida menos limpia coincide con ruido guardado, acotado a 0,01 unidades con tolerancia de redondeo 1e-12. Mismo núcleo limpio, seed y proceso separados |
| Plausibilidad limitada | PQRST/escala | Orden, signos y morfología observados respecto a los parámetros publicados. Si no aparecen como se declara, no aceptar `technical_periodic_pqrst`. Sin rangos clínicos inventados, conversión mV o métricas de privacidad/fidelidad no medidas |
| Etiqueta/escenario | AF y fronteras | Solo etiqueta permitida, `model_class_id=null`, intervalo técnico completo y ausencia de transiciones AF |

No se estima LF/HF clínico en 10 s, ni se añade una comparación de clasificadores para validar estos controles. Los tests sintéticos preexistentes de #103/#104 son fixtures de unidades, **no implementación ni evidencia de cumplimiento de este generador**.

## 10. Entrenamiento, Replay y calendario

**Entrenamiento/augmentación: `DISABLED`.** Una futura propuesta necesita pregunta científica, revisión de método/dominio/etiqueta y `BUDGET_REVIEW_REQUIRED_BEFORE_AUGMENTATION`. Esta adaptación con escala abstracta y sin AF no queda habilitada mediante un simple cambio de flag.

Si alguna revisión justificase augmentación, preregistrar `REAL_ONLY` frente a `REAL_PLUS_SYNTHETIC` con igual validation real, split, población, modelo/configuración, semillas, preparación, métricas y selección, cambiando solo datos de entrenamiento. Documentar cuota/mezcla sintética, origen, fallos/cobertura, costes y fits antes de ejecutar. Si hay varios volúmenes o métodos, todos consumen presupuesto. Test sigue cerrado hasta freeze y evaluación final. No se promete mejora ni se sustituyen pacientes reales.

Se conserva el presupuesto vigente de #95/#105: 36 fits de desarrollo antes de freeze, 11 smoke, hasta 2 configuraciones QRS y 2 refits finales después de freeze. Los dos RF de #103 ya están consumidos. Generar controles técnicos sin clasificador no consume fits, pero sí tiempo de ingeniería. No se crea un cupo generativo ni se reactiva PatchTST.

**Replay sintético: `OPTIONAL`.** Puede comprobar transporte/representación/tiempo, sin comparación clínica y sin fingir un predictor compatible. MIT-BIH real conserva la comparación anotación/predicción. Capturas propias conservan predicción experimental sin confirmar patología. Raw y procesamiento visual permanecen separados de la receta del modelo.

**Calendario: `S9_FEASIBLE` como estimación del mínimo.** #106 cierra investigación/protocolo en S8. S9 implementa y comprueba tres controles ligeros, sin GPU ni datos externos. S10 no incluye augmentación automáticamente. Si implementar/validar ese mínimo compromete dataset, QRS o comparación principal, se registra el ajuste de capacidad y se pospone integración opcional. No se altera aquí el backlog aprobado ni se convierten horas estimadas en tiempo real.

## 11. Licencias y riesgos

| Recurso | Licencia verificada / límite | Uso previsto / acción |
|---|---|---|
| Repositorio del TFG | MIT, [LICENSE](../../LICENSE) | Estos documentos y futura expresión propia. Conservar atribución de P1 |
| P1, algoritmo publicado | La publicación no concede MIT al texto/código ajeno | Citar y expresar el método con código original. No copiar texto extenso ni traducir fuente GPL |
| ECGSYN oficial | Cabeceras GPL-2.0-or-later y ficha GPLv3 | Referencia bibliográfica, sin import/copias/binarios. Uso, modificación o distribución futura requieren mantener obligaciones de su licencia |
| Numerical Recipes | README C declara restricciones y archivos ausentes | Excluido, no obtenerlos ni sustituirlos copiando implementaciones |
| NeuroKit2 | MIT global y procedencia declarada del port | `LICENSE_REVIEW_REQUIRED` para ruta ECGSYN antes de reutilizar. No instalado ni incorporado |
| Simulador P2/R5 | GPLv3 del recurso, licencias/procedencia de assets aparte | Reserva, sin descargar. Revisar cada plantilla, identificador y derecho antes de eventual uso |
| MIT-BIH/NSTDB | ODC Attribution 1.0 en fichas oficiales | Sin uso para esta generación. Futuras plantillas/ruido requieren atribución y trazabilidad, no relicenciar automáticamente MIT |
| R6/pesos | Licencia específica no verificada en raíz consultada | No copiar/portar/cargar pesos. `LICENSE_REVIEW_REQUIRED` |
| R7 Improved Diffusion | MIT del componente | No utilizado. Esa licencia no cubre automáticamente R6/datos/pesos |
| NumPy | BSD de tres cláusulas, [licencia oficial](https://numpy.org/doc/stable/license.html) | Dependencia existente prevista para RNG/arrays. No copiar implementación ni retirar sus avisos al distribuir dependencias |

La ruta original desde ecuaciones se apoya en la distinción entre ideas/principios y expresión del código recogida en el artículo 1.2 de la [Directiva 2009/24/CE](https://eur-lex.europa.eu/legal-content/ES/TXT/?uri=CELEX:32009L0024). Esto no certifica legalidad absoluta ni permite llamar reimplementación a una traducción del código. Añadir código/ports/plantillas/pesos exige revisar por separado sus términos, atribución y forma de distribución. Usar dependencia tampoco significa copiarla o relicenciarla MIT.

| Nivel | Riesgo / tratamiento |
|---|---|
| BLOCKER para AF o entrenamiento | AF no validada, escala sin equivalencia MLII y sin pregunta de augmentación. Usos deshabilitados |
| IMPORTANT_NON_BLOCKER para #106 | Generador/convergencia/morfología/tiempo aún no medidos. Gates S9 antes de usar controles |
| IMPORTANT_NON_BLOCKER | Copiar o portar código consultado invalidaría política MIT prevista. Revisión de procedencia del diff en S9 |
| IMPORTANT_NON_BLOCKER | NeuroKit2 y assets de alternativas sin aclaración suficiente. No utilizados |
| MINOR | Compatibilidad Replay futura y reproducibilidad entre plataformas no acreditadas. No son requisitos de esta selección |
| MINOR | Fetch remoto no disponible por autenticación, descrito en §13. No se afirma sincronía remota recién comprobada |

No existe bloqueo de selección para la finalidad técnica limitada. Los bloqueos de usos distintos no se ocultan declarando el generador implementado.

## 12. Fuentes primarias y oficiales

- **P1:** [McSharry et al., 2003, PubMed/DOI](https://pubmed.ncbi.nlm.nih.gov/12669985/) y [texto original, modelo y tabla I en PhysioNet](https://physionet.org/files/ecgsyn/1.0.0/paper/node4.html). DOI `10.1109/TBME.2003.808805`. La sección del modelo se leyó para la especificación matemática.
- **R1:** [ECGSYN 1.0.0](https://physionet.org/content/ecgsyn/1.0.0/), versiones, límites y licencia del recurso.
- **R2:** [README oficial C](https://physionet.org/content/ecgsyn/1.0.0/C/src/00README) y [cabecera/parametrización C](https://physionet.org/content/ecgsyn/1.0.0/C/src/ecgsyn.c), restricciones NR, RNG, sampling y escalado. No se copió el código.
- **R3:** [ECGSYN MATLAB oficial](https://physionet.org/content/ecgsyn/1.0.0/Matlab/ecgsyn.m), cabecera GPL, unidades y parámetros. No se copió el código.
- **R4:** [NeuroKit2, release v0.2.12](https://github.com/neuropsychology/NeuroKit/releases/tag/v0.2.12), [MIT en esa release](https://raw.githubusercontent.com/neuropsychology/NeuroKit/v0.2.12/LICENSE) y [documentación de desarrollo de ecg_simulate](https://neuropsychology.github.io/NeuroKit/_modules/neurokit2/ecg/ecg_simulate.html). Release localizada y documentación inspeccionada se distinguen en §3.1.
- **P2:** [Petrėnas et al., 2017, publicación/abstract original](https://pubmed.ncbi.nlm.nih.gov/28980979/), *Electrocardiogram modeling during paroxysmal atrial fibrillation: application to the detection of brief episodes*. DOI `10.1088/1361-6579/aa9153`. Se verificó el abstract, no se afirma haber leído íntegro el artículo.
- **R5:** [Simulador oficial 1.3.1, documentación y archivos](https://physionet.org/content/ecg-ppg-simulator-arrhythmia/1.3.1/ECG_PPG_model/), DOI `10.13026/s32e-sv15`. Se consultó la documentación, no los assets.
- **P3:** [Adib et al., 2023, manuscrito v4 completo](https://arxiv.org/html/2303.02475v4), *Synthetic ECG Signal Generation using Probabilistic Diffusion Models*. Identidad DOI del manuscrito `10.48550/arXiv.2303.02475`. Tarea, repo y recursos se verificaron en §§2/3, sin reproducir resultados.
- **R6:** [Repositorio enlazado por P3](https://github.com/mah533/Synthetic-ECG-Signal-Generation-using-Probabilistic-Diffusion-Models). Licencia del proyecto/pesos no verificada, no descargados.
- **R7:** [Dependencia Improved Diffusion y MIT](https://github.com/openai/improved-diffusion/blob/main/LICENSE). No se usa en el proyecto.
- **R8:** [MIT-BIH 1.0.0](https://physionet.org/content/mitdb/1.0.0/) y [NSTDB 1.0.0](https://physionet.org/content/nstdb/1.0.0/). Solo fichas/licencias, no archivos de señal.

## 13. Validación de esta entrega documental

Estado inicial local: `develop`, HEAD y referencia local `origin/develop` iguales a la base, ahead/behind 0/0, árbol limpio, diff y staged vacíos. `git fetch --prune origin` no pudo completarse por autenticación HTTPS (`could not read Username`). No se hizo pull/merge/reset/rebase. La rama local autorizada se creó desde la base comprobada.

Se comprueba sintaxis JSON, hash canónico del protocolo, tipos/consistencia declarativa, enlaces locales y ausencia de rutas personales/credenciales/binarios. Se revisa whitespace de los dos archivos nuevos por separado porque `git diff --check` no cubre untracked. Se contrasta un snapshot SHA-256 de doce archivos protegidos, incluyendo #85, #95, #102–#105, G2, preparaciones, split y LICENSE. No se ejecutan tests científicos o de generador inexistente, ni se presenta la suite anterior como validación de este protocolo.

Únicos entregables nuevos: este documento y la configuración enlazada. Sin código de generación, nuevas dependencias, resultados, signals/arrays, cambios de memoria o acciones remotas. Registro exacto de comandos/resultados en la respuesta de revisión de #106.

## 14. Definition of Done documental de #106

- [x] Búsqueda de métodos suficiente, tres familias (§2–3).
- [x] Fuentes primarias verificadas, con nivel de lectura explícito (§12).
- [x] Licencia verificada para la ruta seleccionada, incertidumbres de alternativas registradas (§11).
- [x] Estrategia seleccionada y adaptación explícita (§1/4–5).
- [x] Ritmos representables y límites explícitos (§6).
- [x] AFIB no inferida arbitrariamente (§6).
- [x] Finalidad inicial acotada a pruebas técnicas (§1).
- [x] Entrenamiento/augmentación no habilitados sin protocolo (§10).
- [x] Procedencia definida (§7).
- [x] Train-only si en futuro usa plantillas/aprendizaje (§7).
- [x] Derivados heredan origen/grupo en ese supuesto (§7).
- [x] Seeds no cuentan como pacientes (§5/7).
- [x] Manifiesto definido, distinto de artefacto generado (§8/JSON).
- [x] Etiquetas por construcción diferenciadas de clínica (§6).
- [x] Protocolo S9 verificable (§9).
- [x] Validación técnica definida, no ejecutada (§9).
- [x] Replay sintético opcional (§10).
- [x] MIT-BIH real no sustituido (§1/10).
- [x] Test cerrado (§1/7/10/13).
- [x] Memoria intacta (§13).

**Veredicto:** #106 lista documentalmente para revisión y posterior commit/PR. Implementación y validación de señal pendientes de Sprint 9. No se cierra la issue ni se realizan acciones Git de publicación en esta entrega.
