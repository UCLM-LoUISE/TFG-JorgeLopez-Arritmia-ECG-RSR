# Issue #104 — Preparación por perfiles y estudio del filtro visual

**Base:** `develop`, `5b129b4`, con el cierre de #102 y la Fase A de #103 integrados. **Rama:** `feature/issue-104-preparacion-perfiles-ecg`. **Estado:** trabajo local para revisión final, sin commit ni acciones remotas.

## A. Objetivo y alcance

Se identifica la preparación científica inicial del predictor como **identidad sobre MIT-BIH físico MLII/mV/360 Hz**, sin filtrado adicional, remuestreo ni normalización. El perfil de las capturas propias conserva A0/ADC y su reloj observado. La selección visual queda separada de la receta científica.

No se construye otro dataset ni se duplican señales. No se implementan filtros, el botón del frontend, inferencia o adaptadores completos de Replay/Directo. El estudio visual se cierra con investigación pendiente justificada. No se ejecutan modelos ni se decide entre 5 y 10 s. La definición operacional exacta de G2 sigue fuera de #104.

Fuentes revisadas:

- [Plan Sprint 08](../sprint/planSprint08_post_tutoria.md), S8-02/S8-03 y orden de ejecución.
- [Adenda post-tutoría](../architecture/decisiones_post_tutoria_2026-10-06.md), especialmente E.2/E.4 y reglas vigentes.
- [Protocolo #92](issue_92_protocolo_ritmos_ecg.md), soporte, particiones, preparación y reserva de test.
- [Caracterización #93](../architecture/issue_93_caracterizacion_ruido_discontinuidades.md), temporización, ruido y próximas medidas.
- [Contrato #94](../architecture/issue_94_contrato_senal_procesamiento_inferencia.md), §§4–7 y §§9–11.
- [Candidatos y presupuesto #95](issue_95_candidatos_entorno_ritmos.md), §§4/6/9/11.
- [Cierre de alcance #102](issue_102_auditoria_alcance_ritmos.md), alcance principal N/AFIB y gates restantes.
- [Fase A #103](issue_103_dataset_desarrollo_ritmos.md), [configuración histórica](../../ml/configs/rhythm_v1/construccion_desarrollo_v1.json), [manifiesto](../../ml/data/manifests/rhythm_development_build_v1.json), constructor y tests.
- Código/tests de captura y caracterización, y `.gitignore`.

Los documentos históricos y sus resultados permanecen intactos. Las cifras de #93 citadas aquí son evidencia existente, sin recalcular espectros ni métricas. No se utiliza soporte global histórico que incluya test para elegir esta receta.

## B. Perfil MIT-BIH

| Propiedad | Receta inicial |
|---|---|
| Fuente | MIT-BIH Arrhythmia Database, versión 1.0.0, colección WFDB `mitdb` |
| Canal | MLII, seleccionado por nombre por el constructor de #103 |
| Unidades de entrada/salida | mV, ya obtenidos mediante DAC WFDB |
| Frecuencia | 360 Hz |
| Tiempo | `time_ticks=source_indices`, `ticks_per_second=360`, `t(i)=i/360` s |
| Rejilla | Origen 0 por registro, periodo 1 tick, sin desplazarlo entre lotes |
| Operaciones adicionales | Ninguna, `operations=[]` |
| Filtro / remuestreo / normalización | `null` / `null` / `null` |
| Correspondencia | Identidad de valores, índices y marcas, misma longitud |
| Estado | `stateful=false`, sin estado entre llamadas, fuentes o registros |
| Contexto / warm-up | Pasado 0, futuro 0, `warmup_samples=0` |
| Parámetros aprendidos | Ninguno, `fit_artifact_ref=null` |
| Gaps y anomalías | Se conserva la incidencia, sin interpolación ni reparación |
| RAW | Conservado, `representation=raw`, `processing_ref=null` |

La conversión física sigue siendo exactamente la ya validada en `read_signal` de [#103](../../ml/src/data/build_rhythm_development.py): selección por nombre, ganancia/baseline de cabecera y `Record.dac(inplace=False, return_res=64)`, equivalente a `(digital-baseline)/adc_gain`. La ausencia digital -2048 de formato 212 mantiene su máscara y NaN físico. **#104 consume esos valores físicos, no vuelve a convertirlos.**

El operador `prepare_fragment` acepta una fuente RAW ya adaptada y devuelve una envoltura con la referencia de preparación. Devuelve el mismo fragmento y los mismos arrays, sin copia, escritura, cambio de dtype ni acceso a ficheros ECG. El llamador conserva el RAW inmutable. Las identidades son trazabilidad, no características del predictor.

Se comprueba compatibilidad de canal, unidad, frecuencia, procedencia, calibración y reloj, además de la estructura de arrays. Esto no sustituye al adaptador completo de #94 ni certifica la aptitud de una ventana. La calidad sigue evaluándose sobre su soporte completo mediante la política existente de #103/#94, nunca por constancia de un lote aislado.

## C. Identidad científica

Artefacto resoluble: [preparacion_perfiles_v1.json](../../ml/configs/rhythm_v1/preparacion_perfiles_v1.json), `profiles.mitbih_predictor`.

| Campo | Valor |
|---|---|
| `processing_id` | `mitbih_mlii_identity_v1` |
| `version` | `1.0.0` |
| `config_hash` | `46785b2f414c9c9403fd3bddf559a496b80d4aeeb5ad1e3e61957780232cda5e` |
| Fase A compatible | `rhythm_development_build_v1` |
| Identidad científica de Fase A | `345a1bc1730f6f1f847fae8e99fa1d51778b04358f295a49a608f7a84aed39cd` |
| Cierre de alcance | #102, commit `2d72a9b`, N/AFIB |

```text
model_preprocessing_ref = mitbih_mlii_identity_v1/1.0.0/sha256:46785b2f414c9c9403fd3bddf559a496b80d4aeeb5ad1e3e61957780232cda5e
```

El hash se calcula sobre el perfil completo, excluyendo únicamente su campo `config_hash`: JSON UTF-8, claves ordenadas, sin espacios de separación y sin valores JSON no finitos. Incluye el hash de implementación, la semántica, la identidad de Fase A, hashes de sus fuentes y el cierre de alcance. El orden de claves no cambia la identidad. No incluye fechas de ejecución ni rutas personales. `load_profiles` y `prepare_fragment` comprueban perfil e implementación antes de utilizarlos.

No se altera `preparation_ref=null` en la configuración, manifiesto ni índices históricos de Fase A. La futura Fase B deberá tener una configuración propia que enlace esa identidad, el cierre #102, esta referencia #104 y G2 congelado. La referencia no inserta retroactivamente una preparación en el experimento anterior.

## D. Perfil ADC propio

`profiles.device_adc`, ID `device_a0_adc_identity_v1`, revisión 1.0.0, hash `eac2c0eb396a0b25d2e1d7c9c457d349c6e3b2b4f29a8c8d03dde41220757527`.

- Tres electrodos físicos, un canal analógico A0 y `lead=unknown`.
- Entrada y salida en `ADC_count`. `calibration_ref=null`, sin conversión a mV ni ground truth clínico.
- Se conservan índices originales y `time_ticks=time_ms`, a 1000 ticks/s y resolución de 1 ms. Son marcas observadas anteriores a `analogRead`, no una adquisición uniformizada.
- Los 200 Hz representan el objetivo programado del perfil histórico. Se conserva la frecuencia nominal declarada o `null` si falta, sin inventarla. Una frecuencia declarada distinta de 200 no se admite junto a `device_observed_200_v1`.
- Las cadencias recibidas de #93, 187,080 y 183,923 muestras/s, describen capturas diferentes. No son una frecuencia uniforme de preparación. Un cálculo futuro necesita intervalo y denominador identificados, independientes del batch.
- El origen de la época, tiempos irregulares, ausencias y eventos se conservan. No se usa `i/200`, no se renumeran muestras después de pérdidas y no se prolonga artificialmente el final de una captura.
- `capture_id` y `device_session_id` tienen significados distintos según #94. No se copia una identidad para rellenar la otra.

Este perfil es de preservación y estudio propio, no una receta de predictor de ritmos validada. Su `model_preprocessing_ref` es `null`. La receta MLII/mV rechaza A0/ADC como entrada incompatible. La futura participación de la señal propia en IA sigue requerida y exige el estudio de compatibilidad previsto, sin etiquetas inventadas ni equivalencia clínica entre dominios.

## E. RAW, FILTERED_VISUAL y predictor

| Concepto | Referencia y comportamiento local |
|---|---|
| RAW | Fuente original, `raw_ref`, `representation=raw`, `processing_ref=null` |
| Preparación científica | `model_preprocessing_ref` del perfil MIT-BIH, independiente de la vista |
| FILTERED_VISUAL | Derivado visual futuro, con receta, RAW y correspondencia temporal propios |
| Selección visual | `viewer_mode=raw|processed` y `viewer_processing_ref`, según #94 |

El helper `select_view` implementa únicamente la separación comprobable de estas referencias. RAW está disponible. La solicitud `processed` devuelve **indisponibilidad**, sin señal, representación ni receta visual ejecutable, y conserva `model_preprocessing_ref`. No rotula RAW como filtrado. No construye predicciones.

El descriptor `visual_filter_study_v1/1.0.0` tiene `status=investigation_pending`, `implemented=false` y `executable_processing_ref=null`. Su hash identifica el estudio, **no un filtro ejecutable**. La integración del botón y la producción de un derivado real quedan para S9. El filtro visual sigue siendo requisito confirmado.

## F. Estudio acotado del filtro visual

### Evidencia y decisión

#93 identifica variabilidad lenta y una componente próxima a 50 Hz en capturas propias. Es compatible con interferencia de red, pero no demuestra su causa física ni permite separar totalmente ECG, ruido y artefactos. El periodograma normalizado descrito en #93 no es PSD ni SNR.

No se elige automáticamente un notch ni se traslada este hallazgo al filtro de MIT-BIH. No se han abierto capturas ni ejecutado nuevos análisis espectrales. **Filtro visual concreto: investigación pendiente.** Se acotan dos familias causales, sin implementación, parámetros escogidos ni beneficio medido.

| Familia candidata | Objetivo e incertidumbre | Causalidad y contexto | Retardo, estado y warm-up | Bordes, gaps y reset |
|---|---|---|---|---|
| Suavizado causal de primer orden dependiente de dt observado | Explorar variaciones rápidas. Puede atenuar también morfología ECG. No garantiza reducir la componente de 50 Hz. | Muestra actual y estado pasado por fuente/época/canal, sin futuro ni remuestreo. Constante temporal pendiente. | Un valor filtrado previo. Sin espera de futuro, pero con retardo de fase y deformación dependientes de señal/dt/parámetros. Inicialización y tolerancia del transitorio pendientes. | Inicialización explícita por tramo, sin padding futuro. Reinicio ante gap, anomalía temporal, cambio de fuente/época y reconstrucción tras seek. Rama indisponible durante warm-up requerido. |
| Sustracción de una estimación causal lenta del nivel de fondo | Explorar variabilidad lenta. No separa por sí sola deriva instrumental y variación fisiológica. Puede alterar componentes lentas relevantes. | Estimación de fondo obtenida del pasado y muestra actual, sin futuro ni corrección de tiempos. Constante temporal pendiente. | Un estado de fondo por fuente/época/canal. Sin retardo fijo prometido ni preservación morfológica demostrada. Estado inicial/transitorio/warm-up pendientes. Salida en cuentas ADC centradas, nunca mV. | Sin unión de registros ni prolongación de estado a través de huecos. Reinicio por los mismos eventos. Incidencias conservadas e indisponibilidad durante inicialización. |

Estas familias se documentan para el perfil propio. No son alternativas de preparación científica ya evaluadas. No se combinan sus parámetros en una búsqueda. Tampoco se presenta un filtro no causal como equivalente al camino en Directo.

### Criterios para continuar en S9

1. Fijar antes de medir perturbación objetivo, parámetros, inicialización, warm-up, tolerancias y población de desarrollo. Como máximo dos alternativas además de RAW, sin grid search ni selección por métricas de clasificación.
2. Usar tiempos e índices originales. `dt>15 ms` pertenece únicamente al perfil histórico `device_observed_200_v1`, junto con índices no consecutivos. No se aplica como umbral universal a MIT-BIH.
3. Probar longitud/unidad/correspondencia temporal, equivalencia entre fragmentaciones, ausencia de futuro, estado por fuente y comportamiento en bordes/gaps/seek.
4. Medir con fixtures controlados la reducción de la perturbación declarada, deformación de eventos conocidos, retardo y transitorios. Las capturas propias permiten contraste visual y técnico, no aciertos clínicos.
5. Si se utilizan referencias anotadas, solo desarrollo autorizado, manteniendo MLII/mV y A0/ADC separados. Anotaciones y ground truth quedan fuera de las entradas del predictor.
6. Elegir una alternativa solo si cumple las tolerancias predeclaradas. Si no, conservar RAW y documentar investigación pendiente. No reconstruir pérdidas ni desplazar ventanas para ocultarlas.

## G. Gaps, estado y fragmentación

La receta identidad conserva todos los eventos y los arrays tal como llegan. Las ausencias/no finitos no se imputan. Su preservación no significa disponibilidad: el evaluador de ventana de #103/#94 rechaza el soporte afectado con los flags y motivos existentes.

Para un gap abierto `(left_tick,right_tick)` y soporte `[start_tick,end_tick)`, se aplica la regla ya existente: `left_tick < end_tick` y `right_tick > start_tick`. No hay contexto externo en esta referencia. Un gap terminado exactamente al inicio no invalida por sí mismo la ventana posterior completa. Si cruza la frontera, puede afectar a ambas adyacentes. El gap, su identidad y evidencia siguen conservados aunque no afecten a una ventana concreta.

El preparador no tiene estado que reiniciar. Un cambio de fuente nunca combina arrays o relojes, incluso cuando 201/202 comparten grupo. Los lotes no desplazan el origen ni se consideran gaps. Su tamaño no cambia valores, unidades, referencias o correspondencia temporal. Una entrega de una muestra no se rechaza como ventana constante.

El soporte científico acaba en el extremo exclusivo de la ventana. Cambiar valores con tiempo >=t no cambia su prefijo preparado ni la calidad de la ventana anterior. No se aplican estadísticas ni filtros al registro completo. La completitud y la disponibilidad de cada ventana siguen siendo obligaciones del constructor/consumidor, no del helper de selección visual.

## H. Tests y validaciones

| Suite | Pruebas | Resultado |
|---|---:|---|
| `test_signal_preparation.py`, nueva #104 | 26 | Correctas |
| `test_characterize_ecg_captures.py`, #93 | 9 | Correctas |
| `test_capture_mqtt_session.py`, capturas usadas por #93/#94 | 3 | Correctas |
| `test_build_rhythm_development.py`, Fase A #103 | 40 | Correctas |
| `test_audit_rhythm_development.py`, alcance #102 | 17 | Correctas |
| Total | **95** | **95/95 correctas** |

Las 26 pruebas nuevas usan fixtures sintéticos. Cubren compatibilidad y hashes, ausencia de operaciones/parámetros aprendidos, preservación sin copias, lotes 1/10/32/1799/3600, fuentes independientes, no finitos, tiempos inválidos, gaps abiertos/fronteras/colas, ausencia de futuro, ADC irregular y selección visual independiente. La aptitud se contrasta con el constructor existente, sin otro motor de ventanas o política de calidad.

Las cinco suites se ejecutaron con `.venv-ritmos/bin/python -B`, bajo una guarda de auditoría que deniega aperturas en los árboles reales `ml/data/raw/`, `ml/data/processed/` y `ml/data/real/`. Resultado: **cero intentos de apertura de ECG real**. No se ha regenerado Fase A en el HEAD actual, cuyo documento #102 ya contiene un cierre posterior al hash histórico protegido por su construcción.

Comandos de reproducción de las suites, sin instalar dependencias:

```bash
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_signal_preparation.py'
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_characterize_ecg_captures.py'
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_capture_mqtt_session.py'
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_build_rhythm_development.py'
.venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_audit_rhythm_development.py'
git diff --check
git status --short
```

La guarda adicional de esta ejecución es un script temporal de verificación, no un nuevo componente del repositorio. Los tests versionables no requieren ECG real ni modelos.

La comprobación final conserva **158/158 archivos previamente versionados y 42/42 artefactos del bundle local de Fase A** con sus hashes iniciales. AST Python, JSON, identidades, enlaces locales, whitespace y revisión de secretos/rutas son correctos. `git diff --check` no detecta errores. Los cuatro archivos nuevos se revisaron también por separado, pues todavía no están versionados ni preparados en el índice de Git.

## I. Presupuesto y entregables

| Concepto | Consumo de #104 |
|---|---|
| Preparaciones científicas identificadas y verificadas | 1, referencia identidad MIT-BIH, dentro del máximo de 3 de #95 |
| Alternativas científicas evaluadas sobre ECG | 0 |
| Perfil ADC | Preservación de otro dominio, no ensayo adicional del benchmark |
| Candidatos visuales documentados | 2 familias, sin implementar, ajustar ni medir |
| Parámetros aprendidos | 0 |
| Modelos entrenados / clasificación | 0 |
| Ajustes RF de duración #103 | **0/2** |

No se consume un entrenamiento ni se abre un cupo nuevo. Los futuros estudios que alteren la preparación científica tendrán que respetar el máximo total y el presupuesto compartido de #95. Esta issue no fija ddof, cuantiles, percentiles ni fórmulas operacionales G2.

Se crean solo cuatro archivos pequeños:

| Archivo | Función |
|---|---|
| [preparacion_perfiles_v1.json](../../ml/configs/rhythm_v1/preparacion_perfiles_v1.json) | Perfiles, identidades, procedencia y descriptor visual pendiente |
| [signal_preparation.py](../../ml/src/rhythm/signal_preparation.py) | Preparación identidad y separación mínima de selección visual |
| [test_signal_preparation.py](../../ml/tests/test_signal_preparation.py) | 26 pruebas sintéticas y de integración con la calidad existente |
| [issue_104_preparacion_perfiles_ecg.md](issue_104_preparacion_perfiles_ecg.md) | Informe de esta issue |

No se añaden notebook, señales, modelos, instalaciones ni copias de datos. No se modifican frontend, backend, firmware, memoria académica, documentos históricos, resultados ni artefactos de #85/#102/#103.

## J. Gate para #103 y Definition of Done

```text
¿Existe un model_preprocessing_ref reproducible para Fase B de #103?
sí

model_preprocessing_ref = mitbih_mlii_identity_v1/1.0.0/sha256:46785b2f414c9c9403fd3bddf559a496b80d4aeeb5ad1e3e61957780232cda5e
```

**Preparación científica lista para Fase B de #103.** Se resuelve el gate de preparación. Esto no autoriza todavía ejecutar los dos RF: sigue pendiente la definición G2 exacta congelada, fuera del alcance de #104. #103 permanece abierta y conserva RF=0/2. La integración visual y su filtro elegido tampoco se declaran terminados.

| Criterio #104 | Estado | Evidencia / límite |
|---|---|---|
| Referencia MIT-BIH sin filtrado identificada | Cumplido | B/C y perfil con hash |
| Receta inicial reproducible | Cumplido | Configuración, verificación de implementación y tests |
| `model_preprocessing_ref` existente | Cumplido | C/J |
| RAW intacto | Cumplido | Identidad sin escrituras ni copias, guarda e integridad |
| MLII/mV separado de ADC | Cumplido | B/D y rechazo cruzado |
| Frecuencia y soporte temporal documentados | Cumplido | B/D/G |
| Estado/warm-up/reset documentados | Cumplido | Identidad sin estado, G y candidatos F |
| Gaps preservados | Cumplido | G, metadata original y calidad por soporte |
| Tests de fragmentación/gaps | Cumplido | H, lotes y fronteras sintéticas |
| RAW/FILTERED visual separado del predictor | Cumplido | E y tests `select_view` |
| No se asumió notch automáticamente | Cumplido | F, evidencia no causal |
| Informe visual acotado | Cumplido | Dos familias sin búsqueda |
| Filtro elegido o investigación pendiente justificada | Cumplido | Investigación pendiente, candidatos y criterios S9 |
| No se declaró OFF/ON implementado | Cumplido | Helper de política, integración de UI pendiente |
| Gate científico de preparación previo a ampliar modelos resuelto | Cumplido para #104 | C/J. G2 sigue pendiente y no habilita ampliación todavía |
| Test intacto | Cumplido | Cero aperturas de ECG real y asignación sin cambios |
| RF #103 sigue 0/2 | Cumplido | Sin entrenamiento |
| Fase A #103 intacta | Cumplido | Hashes históricos y `preparation_ref=null` conservados |

**#104 lista para revisión final.** No se han realizado commit, push, PR, merge, cierres remotos ni cambios del Project.
