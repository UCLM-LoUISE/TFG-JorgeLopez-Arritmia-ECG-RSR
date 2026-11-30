# E5-D · Caracterización física del dispositivo y adaptación al comité

Fecha de revisión: 10/11/2026. Alcance: evidencia instrumental, procesamiento e integración experimental del Criterio de expertos. No se reentrena, no se seleccionan pesos, no se modifica FC/R-R y no se adquieren nuevas señales humanas.

**Resultado físico de la auditoría:** la documentación permite identificar la cadena de adquisición y revalidar tiempos de capturas archivadas, pero no contiene una transferencia medida desde cuentas ADC hasta mV de entrada ECG vinculada a una revisión del montaje. Las capturas disponibles permanecen **sin admisión física para el comité**. La infraestructura de adaptación no convierte una plantilla o una prueba artificial en una calibración real.

## 1. Qué hardware está acreditado

La descripción del [dispositivo](../hardware/dispositivo_ecg.md), el [firmware](../../firmware/ecg-device/README.md), `platformio.ini`, `main.cpp` y `EcgCore.h` documentan:

| Elemento | Evidencia del montaje | Lo que no acredita |
|---|---|---|
| Entrada | Módulo denominado `ECG-SENSOR`, una salida analógica hacia A0 | Fabricante, modelo, integrado o esquema analógico |
| Electrodos | Tres conexiones R/L/F | Tres canales, derivación MLII, polaridad o colocación concreta de cada captura |
| Microcontrolador | Destino PlatformIO `d1_mini`, ESP8266/Arduino, CPU configurada a 160 MHz | Revisión exacta de PCB, resistencias/divisor reales o identidad del binario instalado en cada sesión |
| ADC | `analogRead(A0)`; cuentas de 0 a 1023 | Voltios efectivos por cuenta, offset, linealidad o incertidumbre |
| Alimentación | USB en la descripción del montaje | Tensión medida en el módulo o aislamiento eléctrico certificado |
| Tiempo | Índice de lectura y marca original `time_ms`; objetivo de 5 ms | Conversión nueva en cada llamada, reloj metrológicamente calibrado o muestreo uniforme |
| Transporte | FIFO512, lotes de hasta 32, objetivo de publicación de 100 ms, MQTT/TLS | ACK remoto con QoS0 ni ausencia de lecturas no realizadas durante bloqueos |
| Estado de electrodos | No consta una señal lead-off acreditada para el montaje | Que una morfología plausible demuestre buen contacto |

No se identifica el módulo como AD8232. El inventario de imágenes del repositorio contiene capturas del visor y del Serial Plotter, no fotografías legibles del integrado o del divisor de la placa. La ausencia se refiere a lo localizado en el repositorio, no a todo material que pueda conservar el autor fuera de él.

### Especificación del fabricante frente a medición del prototipo

El fabricante del ESP8266 describe un ADC de 10 bits y un rango de entrada **TOUT de 0–1,0 V**. Eso corresponde al integrado. No determina por sí solo el rango del conector A0 de una placa que pueda incorporar divisor. [Espressif, ESP8266EX, §4.9](https://documentation.espressif.com/0a-esp8266ex_datasheet_en.html).

La documentación de **LOLIN D1 mini V4** declara A0 con máximo de 3,2 V y publica su esquema. Es una referencia de esa placa concreta; `board=d1_mini` no demuestra que el prototipo tenga esa revisión ni esos componentes. Ninguno de esos valores se introduce como calibración del proyecto. [WEMOS, D1 mini](https://www.wemos.cc/en/latest/d1/d1_mini.html), [esquema oficial V4](https://www.wemos.cc/en/latest/_static/files/sch_d1_mini_v4.0.0.pdf).

El core Arduino ESP8266 advierte que, con WiFi, el resultado de `analogRead()` puede permanecer en caché al menos 5 ms. En el firmware, la marca se obtiene antes de la lectura. Por ello `(N−1)/T` mide la cadencia de **lecturas recibidas con marcas originales**, no una frecuencia de conversiones independientes acreditada mediante instrumento externo. [ESP8266 Arduino Core, Analog input](https://arduino-esp8266.readthedocs.io/en/latest/reference.html#analog-input).

## 2. Capturas existentes: inventario y evidencia reutilizada

La revalidación E5-D usa la lista exacta de **28 metadatos** de la auditoría E5-C. Sus 28 hashes permanecen iguales. Todos declaran `source=A0` y `lead=unknown`; 26 informan nominal 200 Hz, uno 100 Hz y uno no informa nominal. Ninguno contiene en `device` un perfil físico, revisión de hardware o identidad verificable de firmware.

Esto no significa que toda trazabilidad de firmware esté ausente: el manifiesto de la instrumentación #108 vincula **seis capturas** con sus builds CONTROL/INSTRUMENTED, hashes y configuración. Es una asociación documental histórica; los recibos de compilación iniciales mantienen sus estados originales y no se reescriben como si certificasen un readback de flash. Tampoco esa asociación documenta ganancia, polaridad ni revisión eléctrica.

La nueva auditoría coteja los hashes archivados de RAW, recibos, CSV y metadatos de esas seis capturas: **24/24 coincidencias**. Esta revalidación de las seis entradas no decodifica las señales ni repite la campaña; reutiliza las medidas del informe histórico identificado por hash. Después se realiza una comprobación software acotada del CSV candidato, descrita aparte. Las siguientes cifras conservan ese origen:

| Ensayo archivado | Lecturas | Duración entre marcas (s) | Cadencia recibida (Hz) | dt p95 / máximo (ms) | Huecos >15 ms | Índices omitidos |
|---|---:|---:|---:|---:|---:|---:|
| C1 | 34 004 | 180,008 | 188,897 | 7 / 17 | 2 | 0 |
| I1 | 32 710 | 180,631 | 181,082 | 8 / 17 | 6 | 0 |
| I2 | 32 950 | 180,009 | 183,041 | 8 / 16 | 2 | 0 |
| C2 | 34 089 | 179,977 | 189,402 | 7 / 13 | 0 | 0 |
| C3 | 34 071 | 179,954 | 189,326 | 8 / 14 | 0 | 0 |
| I3 | 32 887 | 180,034 | 182,665 | 8 / 15 | 0 | 0 |

`Hz` en esta tabla es `(N−1)/((t_última−t_primera)/1000)`. La cadencia de publicación y los tiempos de recepción son otras magnitudes. Una discontinuidad puede existir sin salto de índice: el firmware puede no haber realizado una lectura durante ese intervalo. Ninguna de las seis capturas presenta cuentas en los extremos digitales 0/1023 en el informe archivado; eso no descarta clipping analógico a otro nivel, artefactos o pérdida de contacto.

Los 28 ficheros incluyen pruebas de humo y repeticiones técnicas; **no son 28 participantes clínicos independientes**. No se calculan Macro-F1, sensibilidad ni especificidad de dispositivo a partir de esas capturas sin referencia independiente.

### Candidato técnico para una futura admisión

Se selecciona `issue108_C2` por una regla explícita sobre evidencia archivada: asociación de build, todos los hashes coincidentes, duración ≥20 s, cero índices ausentes, cero huecos >15 ms y cero extremos digitales; desempate por la primera captura cronológica. Esta selección no consulta predicciones ni busca una salida N.

El primer soporte propuesto es **[377703, 387703) ms del dispositivo**, diez segundos originales. Se trata de un candidato para verificar procesamiento; **no está autorizado para inferencia** porque falta el vínculo físico completo. La futura calibración no se aplicará retroactivamente a C2 salvo que se acredite que el hardware, su configuración, revisión, firmware pertinente y colocación/polaridad corresponden a esa captura. Si eso no puede probarse, se necesitará otra captura autorizada bajo el perfil caracterizado.

La comprobación nueva del único CSV candidato lee sus **34 089 filas**, conserva el hash original y evalúa los **17 soportes completos de diez segundos** anclados en la primera marca. Los 17 cumplen las comprobaciones software de índices consecutivos, tiempos crecientes, hueco ≤15 ms, cuentas finitas dentro de rango, ausencia de extremos digitales y señal no constante. El resto final es **9,977 s**, conservado como incompleto; no se rellena. La cobertura **física admitida es 0/17**, porque siguen faltando perfil, polaridad, respuesta y escala medidas. El jitter se describe, no se certifica mediante un límite inventado. Este resultado no mide aciertos N/AFIB ni excluye clipping analógico. El recibo independiente es `hardware/selected-capture-quality.json`, generado por `verify_selected_capture.py`, sin modelos ni nueva adquisición.

Los detalles privados, hashes y revalidación se guardan en `private/e5d-device-criterion/revision-20261110-01/hardware/capture-audit.json`. El script `audit_archived_evidence.py` permite repetir exclusivamente esta comprobación documental; no contiene modelos ni abre el test reservado. Sus salidas son nuevas y no sustituyen recibos históricos.

## 3. Cadena física que debe acreditarse

Se distinguen cuatro magnitudes:

1. `c`: cuenta ADC original, sin modificar.
2. `v_A0`: tensión en el conector A0, en voltios.
3. `v_out`: salida del módulo ECG, antes de cualquier adaptación externa.
4. `x_mV`: componente de señal diferencial de entrada representable en la banda caracterizada, en mV.

La versión afín implementable utiliza:

```text
v_A0 = (c − adc_offset_count) × adc_volts_per_count
v_out = v_A0 × a0_to_module_ratio
x_mV = polarity × 1000 × (v_out − module_offset_volts) / analog_gain_v_per_v
```

Los parámetros deben ser medidos o derivados de medidas trazables del montaje exacto. No se fijan `adc_offset_count=512`, rango de 3,3 V, ganancia típica ni signo positivo por conveniencia. El factor de placa debe referirse al punto exacto donde se ha medido `adc_volts_per_count`, para evitar aplicar dos veces el mismo divisor.

Un front-end con acoplamiento AC/filtros no permite reconstruir mediante una constante el componente DC eliminado ni recuperar frecuencias suprimidas. La fórmula expresa la escala dentro de una banda caracterizada, con respuesta y limitaciones registradas. Si el comportamiento no admite ese modelo afín en el dominio aceptado, el perfil se rechaza: no se ajusta el CSV para que parezca MIT-BIH. La equivalencia de unidades tampoco demuestra equivalencia de derivación o eficacia de clasificación.

## 4. Protocolo de medida pendiente

**Todas las señales de prueba se aplican con el cable de electrodos desconectado de personas.** La caracterización debe hacerse en banco con instrumentos aislados y configuración revisada por una persona competente en instrumentación. No se conectan masas de equipos de red a electrodos puestos sobre una persona. Este documento no autoriza un ensayo humano, reflasheo o modificación del montaje.

### Instrumentos y registro

- Multímetro calibrado con resolución e incertidumbre adecuadas al rango de tensión y a los componentes que se medirán.
- Fuente/calibrador de tensión aislado y limitado, para la entrada A0, una vez identificado su rango seguro y separado el módulo cuando proceda.
- Simulador ECG o generador diferencial aislado con amplitud y frecuencia trazables para el front-end; no una salida de generador de banco sin comprobar aislamiento y conexiones.
- Osciloscopio con entrada diferencial aislada o sistema equivalente adecuado a los puntos y referencias del circuito; generador/sondas con especificaciones archivadas.
- Fotografías legibles de ambas caras, identificación de integrados/PCB, esquema de conexión y lista de componentes relevantes; inventario de instrumentos, número de serie, fecha de calibración y condiciones del ensayo.

No se propone una amplitud eléctrica universal mientras se desconozcan el módulo y sus límites. Primero se identifican los rangos nominales seguros, después se fija por escrito la tabla de puntos y el rango de ensayo.

| Dato necesario | ¿Existe en el repositorio? | ¿Puede obtenerse por software? | ¿Requiere medición? | Cómo incorporarlo |
|---|---|---|---|---|
| Fabricante, modelo y revisión de ECG-SENSOR/placa | Solo nombres genéricos y destino de compilación | No, el destino no identifica la PCB | Inspección/fotos/esquema | `hardware_id`, revisión y evidencias de identificación |
| Integrado y cadena de filtros del módulo | No identificados | No | Inspección y respuesta en frecuencia | Referencia de esquema y curva medida |
| Firmware relevante por captura | Asociación documental en seis ensayos; ausente en `device` | Hash del binario/build actual y sus fuentes; no prueba retrospectiva de instalación | Confirmación de instalación/historial | Identidad de firmware y asociación explícita con captura |
| Tensión de alimentación y offset de salida | USB documentado; valores físicos ausentes | No con cuentas ADC solas | DMM/entrada aislada en alimentación y salida | Voltios, dispersión, condiciones e incertidumbre |
| Pendiente/offset ADC y rango A0 | No | Ajuste reproducible de pares medidos | Pares tensión A0–cuenta ADC | `adc_volts_per_count`, `adc_offset_count`, rango válido |
| Adaptación entre salida y A0 | No | No | Continuidad/componentes sin alimentación y relación de tensiones | `a0_to_module_ratio`, topología y evidencia |
| Ganancia diferencial/linealidad | No | Ajuste sobre señales de prueba medidas | Simulador diferencial, salida y ADC simultáneos | `analog_gain_v_per_v`, residuos y dominio válido |
| Respuesta en frecuencia/fase y rechazo fuera de banda | No | Análisis de adquisiciones de banco | Barrido aislado, entradas/salidas conocidas | Banda caracterizada, atenuación antes de Nyquist, límites de fase |
| Polaridad y señal diferencial representada | No | No a partir de apariencia del ECG | Excitación diferencial de signo conocido y trazado de cableado | Signo ±1 y canal/derivación documentados |
| Colocación física vinculada a una captura | No suficiente | No se deduce de `lead=unknown` | Registro del montaje correspondiente | Mapa de electrodos y reglas de aplicación; no equivalencia automática con MLII |
| Frecuencia recibida, jitter, huecos, reinicios | Sí: marcas/índices e informes archivados | Sí, en el reloj original | Conversión ADC real/reloj exacto requieren contraste externo | Límites de calidad del perfil y recibos por ventana |
| Saturación digital | Evaluada en seis ensayos, sin rails | Sí, detecta 0/1023 y constancia | Clipping analógico requiere barrido | Rangos ADC/mV válidos y curvas de saturación |
| Lead-off | No hay contrato acreditado | Solo si existe señal instrumental fiable | Identificación/prueba de esa salida | Campo verificado; de lo contrario “no disponible” |
| Incertidumbre y estabilidad | No | Propagación a partir de medidas y repeticiones | Repeticiones/instrumentos calibrados | Incertidumbre, cobertura, deriva y condiciones |
| Etiquetas independientes N/AFIB | No | No las crea el propio clasificador | Estudio posterior separado | Evaluación de generalización, nunca autorización por ausencia de síntomas |

### Secuencia reproducible de banco

1. **Congelar identidad.** Etiquetar hardware y revisión, fotografiar ambas caras y cableado, anotar componentes, alimentación, firmware y configuración. Registrar qué evidencia vincula cada captura antigua; la coincidencia de `device_id` no basta.
2. **Identificar puntos.** Diferenciar entrada diferencial del módulo, referencia/retorno, salida, conector A0 y pin ADC del integrado. No soldar ni sondear un pin desconocido basándose únicamente en la configuración PlatformIO.
3. **Caracterizar A0.** Con el módulo desacoplado si la topología lo exige, aplicar al menos cinco niveles interiores distribuidos en el rango seguro ya identificado. Medir el voltaje real en A0 y registrar las cuentas originales, no el valor nominal del generador. Repetir subida y bajada y al menos tres series. Ajustar pendiente/offset, conservar todos los residuos e identificar región lineal y saturación; no extrapolar más allá del rango medido.
4. **Caracterizar el módulo.** Con un simulador diferencial aislado, medir entrada y salida para varias amplitudes de ambos signos en su banda útil y bajo la alimentación prevista. Si hay acoplamiento AC, medir ganancia de señales alternas en régimen establecido y offset de salida por separado; una prueba DC no sustituye la respuesta ECG. Registrar forma, frecuencia, amplitud, referencia y factor pico/RMS utilizado.
5. **Medir banda y fase.** Barrer frecuencias por debajo, dentro y por encima de la banda prevista hasta cubrir la región de aliasing relevante, respetando límites del módulo. Registrar ganancia/fase y atenuación fuera de banda con incertidumbre. La atenuación debe justificar el contenido admitido frente a la cadencia mínima real; un filtro digital posterior no elimina aliasing ya introducido en el ADC.
6. **Verificar polaridad y canales.** Aplicar una diferencia conocida entre los terminales identificados, observar el signo de salida y documentar el papel del tercer electrodo. Registrar colocación prevista como parte del dominio, sin inferir MLII de las letras R/L/F.
7. **Repetir condiciones.** Al menos tres repeticiones independientes con reinicio y condiciones registradas; comprobar calentamiento, alimentación, dispersión y repetibilidad. Conservar ensayos rechazados. Si varía la configuración analógica, crear otra revisión de hardware.
8. **Cuantificar incertidumbre.** Incorporar exactitud/resolución de instrumentos, cuantización, residuos del ajuste, dispersión y deriva. Para la función de conversión usar su jacobiano y la matriz de covarianzas (`u²(x)=JΣJᵀ`), evitando tratar parámetros correlacionados como independientes. Separar desviación estándar y una incertidumbre expandida, declarando factor de cobertura y supuesto estadístico. La incertidumbre no sustituye la evaluación de dominio.
9. **Revisión y registro.** Fijar un rango válido, banda, cadencia/gaps/jitter y reglas de identidad justificadas por mediciones; adjuntar archivos originales, método, autor/revisor y hashes. Un hash aporta integridad, no autenticidad independiente. Registrar el perfil solo tras revisar evidencia suficiente; una plantilla incompleta permanece pendiente.
10. **Prueba de procesamiento antes del modelo.** Comprobar conversión, soporte temporal, ausencia de extrapolación, preparaciones por experto e igualdad CSV/Directo con los mismos datos. Una futura ejecución con pesos reales requiere protocolo congelado y contabilización del presupuesto E5-D independiente.

## 5. Adaptación temporal y preparaciones

El adaptador de dispositivo comparte una transformación entre CSV y Directo. Mantiene las cuentas originales y usa `time_ms`, índices, reloj y época: la velocidad de Replay y la llegada MQTT no definen el tiempo fisiológico.

Su política de diez segundos produce **3600 posiciones a 360 Hz**, con soporte original y muestras de borde acreditadas. La interpolación lineal requiere muestras reales a ambos lados; no extrapola, no prolonga la última muestra y no une huecos ni índices perdidos. Se valida el límite de discontinuidad del contrato (como máximo 15 ms) junto con los límites de frecuencia/jitter del perfil caracterizado. La versión rechaza entradas que exigirían reducción de frecuencia: no implementa un antialias digital ficticio. En subida de frecuencia, la interpolación no recupera información que el ADC no adquirió. La respuesta analógica y su atenuación frente a Nyquist siguen siendo requisitos físicos.

Los bordes de ventana y el filtrado causal deben considerarse al interpretar el resultado. No se cambia el filtro ni se introduce filtrado bidireccional para mejorar la apariencia. Las cuatro preparaciones conservan sus recetas:

| Experto | Entrada física común | Preparación y decisión conservadas |
|---|---|---|
| V3: C1 semillas 42/43/44 | Mismo soporte de diez segundos en mV | Butterworth causal original de orden 2 y corte 40 Hz; normalización por ventana; tensor `(1,3600,1)`; media de tres scores; umbral `0.21533401574318606` |
| CNN C2 semilla 42 | Mismo soporte en mV | Su filtro y normalización por ventana originales; arquitectura C2; argmax nativo, sin heredar el umbral de V3 |
| FCN-Wang | Mismo soporte en mV | Normalizador global de entrenamiento archivado: μ≈−0,4032406236, σ≈0,4438291238; no se vuelve a ajustar con la captura; regla nativa |
| TCN | Mismo soporte en mV | Amplitudes físicas conservadas, sin z-score externo arbitrario; forma/clases/regla nativa del checkpoint |

La normalización por ventana de C1/C2 puede reducir dependencia de escala/offset, pero no acredita polaridad, derivación ni transferencia de dominio. La antigua ruta ADC experimental de V3 y la nueva ruta físicamente caracterizada tienen contratos distintos; mantener V3 operativa no autoriza automáticamente FCN o TCN.

El comité conserva cuatro expertos y seis checkpoints. Sus pesos son `0.3414446023156539`, `0.2877652276579832`, `0.13728699366926667` y `0.23350317635709628`. Proceden de MIT-BIH, no de validación del dispositivo. Se ponderan **votos**, no probabilidades clínicas. Falta de experto o empate no produce N por defecto ni redistribución de pesos.

## 6. Alcance científico y trabajo pendiente

La admisión técnica experimental requiere identidad, física, tiempo, calidad y cuatro preparaciones verificables. La eficacia de N/AFIB requiere después etiquetas independientes y una evaluación separada. Ninguna convierte automáticamente el prototipo en sistema apto para emergencias.

En esta auditoría no existe perfil físico real admitido; por tanto, el presupuesto de E5-D es **0/24 forwards individuales**. El diario E5-C histórico no se reutiliza ni se reinicia. Los perfiles artificiales sirven para comprobar álgebra, validaciones y flujo software, nunca para atribuir rendimiento sobre una persona.

Para completar la parte física, el autor debe aportar: fotos legibles y referencia del módulo/placa, esquema y conexión R/L/F, identificación de la revisión, historial de firmware/capturas, medidas de pendiente/offset/rango A0, relación salida–A0, ganancia/offset/polaridad del módulo, barrido de respuesta/atenuación y sus incertidumbres. Cada conjunto debe incluir instrumentos, condiciones, datos originales y vínculo con el hardware. Si la evidencia no permite calibrar retrospectivamente una captura, esa captura conservará su estado original.

Las siete figuras de memoria se entregan como artefactos SVG en `artifacts/tfg/e5d_dispositivo_2026-11-10/figuras/`. Representan explícitamente la infraestructura y la caracterización pendiente; no son resultados de inferencias sobre dispositivo. Los artefactos privados y figuras no son dependencias de arranque de la aplicación.
