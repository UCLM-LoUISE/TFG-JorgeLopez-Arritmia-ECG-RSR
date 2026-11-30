# E5-D: adaptación física del dispositivo y preparación del comité

**Decisión final B: el Criterio de expertos se conserva exclusivamente para MIT-BIH.** La evidencia disponible no permite acreditar la compatibilidad del comité completo con Capturas/CSV o Directo. La infraestructura E5-D descrita a continuación se conserva como investigación y para regresiones artificiales; no se habilita en el producto. No se ha cargado ningún checkpoint real ni realizado ningún forward entrenado para E5-D; el presupuesto independiente consumido es 0 de 24 forwards. Los perfiles artificiales no autorizan capturas reales. La ruta experimental ADC de V3 conserva su alcance previo y no acredita al comité.

## Autoridad física y procedencia

`ml/src/rhythm/e5d_device.py` valida un registro privado fijado por el backend mediante `E5D_DEVICE_REGISTRY` (ruta relativa dentro de `private/`) y `E5D_DEVICE_REGISTRY_SHA256`. No existe un perfil real preaprobado por defecto. La ausencia de registro produce `e5d_uncalibrated`, antes de cargar pesos.

El registro `e5d_physical_registry/1` contiene referencias `profiles: [{id,path,sha256}]` y vínculos `bindings`. Cada vínculo autoriza exactamente `source_ref`, `signal_epoch_id`, `clock_id`, `channel_ref`, `source_type` (`capture_replay` o `live`), `device_id`, `device_session_id`, `firmware_build_id`, `capture_sha256`, `hardware_id`, `hardware_revision`, `profile_id`, `start_tick`, `end_tick` y `grid_origin_tick`. En Replay se exige el SHA-256 del archivo; en Directo ese campo es nulo. No se infiere permiso para otra sesión histórica por compartir un nombre de dispositivo.

Cada perfil `e5d_physical_profile/1` contiene identidad de hardware y revisiones, builds de firmware autorizados, colocación de electrodos y derivación documentadas, polaridad, transferencia medida, rangos válidos, respuesta instrumental, incertidumbre, fecha, instrumento, responsable y referencias de evidencia con SHA-256. La revisión de compatibilidad debe enumerar las cuatro preparaciones. Solo `state: research_admitted`, `fixture: false` y una revisión explícita de dominio permiten avanzar. Las plantillas incompletas o las fases anteriores no autorizan ejecución. Un hash acredita integridad respecto a un pin conocido; no constituye una firma independiente de autenticidad ni demuestra que una medición sea correcta.

Los lectores rechazan rutas inseguras, enlaces simbólicos, archivos no regulares, cambios durante la lectura y discrepancias de hash. Se verifica tanto el registro como el perfil y sus evidencias; el trabajador Python repite la verificación de autoridad. Los datos declarados por React no sustituyen estas comprobaciones.

## Conversión implementada

La versión `e5d-device-signal-adapter/1.0.0` admite una transferencia afín de extremo a extremo **solo si se ha acreditado mediante medidas**:

```text
V_modulo = (ADC − offset_ADC) × voltios_por_cuenta × relación_A0_a_modulo
ECG_mV = polaridad × 1000 × (V_modulo − offset_modulo) / ganancia_analógica
```

Todos los coeficientes proceden del perfil medido. No se fija 3,3 V, una ganancia típica ni un divisor supuesto. Si la respuesta real no admite esa representación dentro del rango y banda caracterizados, este adaptador no es suficiente y el perfil debe permanecer rechazado o pendiente. La incertidumbre y la respuesta en frecuencia se conservan como evidencia; no se anuncia una corrección espectral inversa que el programa no realiza.

## Soporte temporal, frecuencia y bordes

Las ventanas son de diez segundos y avanzan diez segundos. Se usan exclusivamente `time_ticks` originales en milisegundos, índices originales y la identidad del reloj/época. Los instantes de recepción y la velocidad de Replay no intervienen en el cálculo.

La grilla derivada contiene 3.600 posiciones `inicio + k × 1000/360`, con `k=0…3599`, en el intervalo semiabierto de diez segundos. Se interpola linealmente entre muestras originales consecutivas. La interpolación es determinista, no recupera información que el hardware no adquirió y no convierte la frecuencia derivada en frecuencia de adquisición.

Para evitar extrapolación, cada posición debe quedar entre observaciones reales. Si hace falta una muestra anterior al inicio o posterior al límite derecho, se transmite como `left_context` o `right_context`, con tiempo, índice, valor e identidad originales. Estos guardas se declaran separadamente y no cuentan como muestras interiores. Se rechaza una ventana sin el guarda necesario, incluso al final de un archivo. Una muestra posterior solo sirve como soporte de interpolación y añade, como máximo, el hueco admitido de espera; no se presenta como una predicción anterior a su adquisición.

No se mantienen artificialmente los valores del borde, no se estiran señales, no se reparan índices perdidos y no se rellenan huecos superiores al perfil. El límite global máximo de interpolación es 15 ms, heredado como techo del contrato de adquisición, que el perfil puede restringir. La cadencia observada, jitter, constancia, saturación digital, rango analógico y amplitud física deben estar dentro de la caracterización. Se rechazan discontinuidades y lead-off explícito. No se detecta por software una desconexión de electrodos no instrumentada ni se declara ausencia de artefactos fisiológicos.

Se soporta únicamente frecuencia observada no superior a 360 Hz. El descenso de frecuencia queda rechazado en esta versión: no se introduce una reducción sin antialias. Para las fuentes de frecuencia menor se exige evidencia de la respuesta analógica y su atenuación en el Nyquist mínimo caracterizado. La interpolación lineal actúa como aproximación de primer orden, con pérdida dependiente de la frecuencia; no se añade filtrado de corrección ni compensación de fase. La validación de la respuesta no equivale a evaluar generalización del clasificador.

## Preparación de cada experto

| Experto | Entrada y preparación conservadas | Regla conservada |
|---|---|---|
| V3 | Tres C1, semillas 42/43/44. Grilla física → Butterworth causal de orden 2 y corte 40 Hz → z-score por ventana → float32 `(1,3600,1)` | Media de tres scores AFIB; AFIB si supera `0.21533401574318606` |
| C2 | CNN C2, semilla 42; el mismo filtro y normalización por ventana de su entrenamiento | Argmax de logits; empate N |
| FCN | Grilla en mV → normalizador global de entrenamiento, sin recalcularlo con la captura | Argmax de logits; empate N |
| TCN | Grilla en mV → conversión float32; sin z-score externo | Argmax de logits; empate N |

El filtro C1/C2 conserva las condiciones iniciales `sosfilt_zi × primer valor`, reiniciadas en cada ventana, sin filtrado de fase cero ni compensación del retardo causal. Se reutiliza la función numérica original, sin modificar `own_preparation.py`. Los hashes del tensor separan la procedencia física de la preparación de cada modelo.

Normalizador FCN verificado mediante lectura y hash, sin cargar modelos:

- Ruta: `ml/models/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/transform.json`.
- SHA-256: `57fb8b4f120fe290ddb1f3198dd875ed2960c7d9862780c2d8cb2c2b710fb4d4`.
- μ = `-0.40324062358276647`; σ = `0.4438291238219716`.
- 4.165 ventanas de entrenamiento, 14.994.000 amplitudes; epsilon `1e-8`.

La ruta ADC previa de V3 continúa intacta. Aquella interpola cuentas ADC y permite mantener el último valor interior durante un borde corto. E5-D convierte primero la amplitud física y exige observaciones que encierren la grilla, sin ese mantenimiento. El z-score puede cancelar escala y offset afines positivos, pero no acredita polaridad/derivación ni garantiza igualdad cuando cambian los bordes. Las regresiones conservan esta diferencia explícita.

## Auditoría matemática de la decisión final

La decisión B no se basa en exigir indiscriminadamente una conversión exacta a mV para todas las redes. Se ha revisado la preparación real de cada experto:

| Transformación de entrada | V3 y C2: filtro + z-score por ventana | FCN: normalizador global fijo | TCN: identidad en mV |
|---|---|---|---|
| Ganancia constante positiva y offset constante | Invariancia condicional del tensor | No invariantes | No invariantes |
| Inversión de polaridad | Invierte el tensor; no es invariancia | No invariante | Invierte el tensor |
| Cambio de filtros o deriva temporal | No se cancela en general | No se cancela | No se cancela |
| Cambio de derivación | No se cancela salvo equivalencia afín previamente demostrada | No se cancela en general | No se cancela en general |
| Remuestreo/interpolación | Puede cambiar el tensor; no recupera información perdida | Puede cambiar el tensor | Puede cambiar el tensor |

Para C1/C2, sean `F` el filtro causal conservado y `Z` su z-score. Con la misma grilla, el mismo soporte, condiciones iniciales escaladas con la primera muestra, ganancia `a > 0` y offset constante `b`, se cumple matemáticamente `F(a·x+b)=a·F(x)+b` y `Z(F(a·x+b))=Z(F(x))`. Esto requiere varianza suficiente, valores finitos y ausencia de cambios por clipping, cuantización, calidad o bordes. No es una garantía de igualdad binaria para cualquier precisión o magnitud numérica. Con `a < 0` aparece un cambio de signo; las arquitecturas no imponen invariancia a ese signo.

V3 aplica esta preparación a sus tres C1, entrenadas con semillas 42/43/44, y conserva su media y umbral. C2 comparte la preparación externa, pero es una red distinta: dilataciones `1,2,4,…,256` frente a las nueve dilataciones unitarias de cada C1, otro checkpoint y decisión nativa por argmax. Compartir preparación no demuestra igualdad de predicciones ni independencia de errores. La BatchNorm interna usa sus estadísticas entrenadas en evaluación; no estima una calibración física nueva.

En FCN, con `G(x)=(x−μ)/σ` y estadísticas de entrenamiento fijas, `G(a·x+b)=a·G(x)+(b+(a−1)·μ)/σ`. El offset y la ganancia siguen afectando al tensor. TCN conserva directamente la amplitud en mV como float32. Cambiar esas preparaciones, alimentar cuentas ADC como mV o recalcular μ/σ con la captura cambiaría el contrato científico. Quitar FCN/TCN y redistribuir sus pesos tampoco sería el mismo comité.

Una interpolación lineal sobre los mismos instantes conmuta con una transformación afín, pero no demuestra equivalencia entre dispositivos: la banda adquirida, aliasing, jitter, cuantización, fase, derivación y polaridad siguen importando. El campo positivo de atenuación antialias exigido por el perfil es una comprobación de forma, no un criterio suficiente de respuesta instrumental. La suficiencia debe justificarse con mediciones de banda, atenuación e incertidumbre; no se ha inventado un umbral universal en dB. Ninguna medida disponible satisface esa revisión para el montaje actual.

Se ejecutaron **17 comprobaciones numéricas nuevas**, usando exclusivamente señales artificiales y funciones de preparación. Se bloquearon constructores `nn.Module`, su llamada de ejecución y `torch.load`. Para tres transformaciones afines positivas ensayadas, el tensor C1/C2 coincidió exactamente en float32. La inversión de polaridad cambió el tensor, con RMSE 2; una respuesta adicional de paso bajo a 8 Hz produjo RMSE 0,585 y remuestrear un ejemplo de 185 a 360 Hz produjo RMSE 0,0194 frente a la grilla original. Son contraejemplos matemáticos, no medidas de error del clasificador ni del hardware. Con la misma grilla física artificial, las preparaciones MIT-BIH y E5-D del trabajador dieron hashes idénticos para los tres tensores. Recibos derivados: `private/e5d-decision-final/revision-20261110-01/python/invariance-audit-01.{py,json,log}`.

Los estudios E4 de saltos y longitudes no resuelven este cambio de dominio; compararon soportes temporales con los mismos pesos entrenados con diez segundos. E5-A/B/C utilizaron evidencia MIT-BIH para comparar expertos y combinaciones. Ni sus métricas, ni los 17 soportes ADC técnicamente continuos de E5-D, acreditan amplitud física, polaridad o derivación. Con los recursos actuales, la invariancia parcial de C1/C2 no permite admitir los cuatro expertos. Una ampliación futura exige caracterización instrumental trazable y un protocolo nuevo; no constituye trabajo pendiente de esta entrega cerrada con B.

## Política, motor y presupuesto

`e5d-device-native-vote-v1` tiene un identificador y hash derivados independientes de la política MIT-BIH. El hash enlaza la política E5-C original, registro, perfil y versión del adaptador. Se conservan los seis checkpoints, cuatro expertos, pesos originales, reglas nativas y la agregación: falta de experto o empate no produce una N de sustitución ni redistribuye pesos. La selección de E5-C para MIT-BIH sigue utilizando su contrato original. El hash del RAW incluye las identidades de los guardas: puede diferir entre CSV y Directo aunque coincidan los valores y tiempos. La paridad matemática se acredita con el hash de la grilla física y de los tensores, no exigiendo igualdad de procedencias diferentes.

El mismo `CommitteeResident` prepara los tres tensores y ejecuta un único bucle de seis miembros. La rama E5-D sustituye solamente la admisión/lectura de la fuente y añade el presupuesto propio. `load_device` verifica admisión y presupuesto antes de cargar; no ejecuta calentamientos. `predict_device` vuelve a verificar el perfil y el soporte, reserva seis llamadas y comprueba la autoridad antes de publicar. Se conservan STOP, los fallos parciales, los recibos exclusivos y los estados «atribución no calculada» y «revisión experta pendiente».

El presupuesto `e5d-technical-protocol/1` requiere un protocolo previo fijado por hash, con un máximo de cuatro soportes y 24 forwards. Cada soporte debe declarar fuente, época, reloj, canal, intervalo, hash de muestras originales y guardas, perfil, política y origen de desarrollo privado. Los seis hashes de checkpoint están ordenados y fijados. Variables del backend:

```text
E5D_VERIFICATION_LEDGER=private/e5d-…/ledger.sqlite
E5D_VERIFICATION_PROTOCOL=private/e5d-…/protocol.json
E5D_VERIFICATION_PROTOCOL_SHA256=<SHA-256 aprobado>
```

No se hereda el saldo histórico E5-C. Las reservas SQLite son persistentes y no se reembolsan por fallos. Cada forward se marca antes de ejecutarlo; una operación no puede ejecutarse de nuevo con el mismo identificador. La sustitución del RAW o del perfil frente al protocolo se rechaza antes del primer miembro. La admisión de metadatos no demuestra por sí sola que el navegador haya enviado la señal correcta: la comprobación posterior del hash de soporte congelado es obligatoria.

Este límite convierte E5-D en un piloto técnico acotado, no en autorización de monitorización física indefinida. Una campaña posterior o nuevas épocas requerirían su autorización y protocolo; no se abren automáticamente.

## Evidencia y límites

Las regresiones incluyen conversión afín y polaridad artificiales, continuidad, bordes, EOF incompleto, rangos, corrupción de perfiles/evidencias, paridad matemática CSV/Directo, tensores diferenciados, presupuesto persistente y el bucle completo con seis modelos artificiales. Ninguna de esas comprobaciones mide sensibilidad, especificidad o Macro-F1 del dispositivo.

No se ha adquirido señal humana nueva ni conectado MQTT físico. No se han cambiado FC/R-R, eventos, mosaico, firmware, checkpoints, umbral ni política E5-C. No hay referencia clínica independiente implícita para ADC. El estado final es **B: Criterio de expertos exclusivo de MIT-BIH**; la infraestructura física permanece conservada e inactiva. Una autorización instrumental futura requerirá otra entrega y no se obtiene activando una variable de entorno de la aplicación.

## Medición de coste del procesamiento, sin modelos

Se ejecutó una medición local con señal artificial de 185 Hz, 1.850 muestras interiores y un guarda, repitiendo 500 veces por transporte la adaptación y la preparación de los tres tensores. No se construyeron modelos, cargaron checkpoints ni ejecutaron forwards. Los hashes de los tensores coincidieron entre CSV y Directo en todas las repeticiones.

| Ruta artificial | Total p50 | Total p95 | Máximo observado |
|---|---:|---:|---:|
| CSV | 2,970 ms | 3,123 ms | 3,954 ms |
| Directo | 2,963 ms | 3,085 ms | 3,449 ms |

La primera llamada del proceso tardó 1.141 ms, incluyendo importaciones diferidas de bibliotecas; las repeticiones no incluyen ese coste. El pico RSS del proceso fue 577.516 KiB e incluye Python, NumPy, SciPy y PyTorch importado por el módulo FCN; no es memoria de seis checkpoints cargados. Los arrays explícitos de grilla y tres tensores ocupaban 72.000 bytes. La preparación se ejecuta en el proceso Python residente, separado de la adquisición Node.

El recibo privado `python/benchmark-preparation-02.json` conserva hashes, distribución de tiempos, entorno, RSS y limitaciones; su script está junto al recibo. Esta medición se reutiliza tras retirar un espacio final del adaptador; `python/benchmark-reuse-03.json` acredita los hashes anterior y posterior y que la diferencia es únicamente de espacio en blanco. Las 187 pruebas se han vuelto a ejecutar sobre el código final en `python/tests-03.json`. Esta medida excluye lectura y validación de evidencias, SQLite, inferencia, navegador y carga concurrente. No prueba latencia integral ni garantías de tiempo real, y no justifica extrapolar tiempos de modelos a una adquisición física no ensayada.
