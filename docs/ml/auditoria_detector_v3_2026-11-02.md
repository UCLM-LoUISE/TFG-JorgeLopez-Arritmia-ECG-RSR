# Auditoría del detector N/AFIB y siguiente mejora medible

Revisión del 02/11/2026 motivada por la petición de mejorar la fiabilidad del
detector y liberar espacio en el visor. El cambio de interfaz no modifica
pesos, preparación, umbral ni decisiones de clasificación. Esta revisión no
entrena, ejecuta inferencias ni abre el test reservado.

## Qué detector se está ejecutando

V3 combina la media de los scores AFIB de tres CNN 1D multiescala residuales
C1, semillas 42/43/44 y épocas seleccionadas 6/5/13. Cada miembro tiene 54.634
parámetros; el ensemble suma 163.902. Recibe una ventana de 10 s representada
por 3600 muestras. Se conserva la comparación estricta con el umbral operativo
`0.21533401574318606`; la igualdad produce N. No se cambia por argmax, 0,5 ni
una votación visual.

Entrenamiento e inferencia comparten filtro causal de 40 Hz y normalización
z-score por ventana. Las comprobaciones temporales de la preparación v2 no
cambian esos valores. El backend retira anotaciones y etiquetas antes de
entregar la solicitud al predictor; el entrenamiento comprueba separación
de sujetos entre entrenamiento y validación. No se ha acreditado un fallo de
normalización, frecuencia, orden de clases o umbral que explique los errores
actuales y pueda corregirse como una regresión de software.

Fuentes de código: [arquitectura](../../ml/src/rhythm/own_model.py),
[entrenamiento](../../ml/src/rhythm/own_campaign.py),
[preparación](../../ml/src/rhythm/own_preparation.py),
[comprobaciones temporales](../../ml/src/rhythm/own_preparation_v2.py),
[worker v3](../../ml/src/rhythm/own_worker_v3.py) y
[servicio](../../backend/src/research/researchService.js).

## Resultado histórico comprobado

Se han cotejado las cuentas con las 1154 predicciones archivadas de validación:
1019 ventanas N y 135 AFIB. Es **validación reutilizada durante desarrollo y
selección**, no un test independiente ni una evaluación sobre el dispositivo.

| Métrica | V3 |
| --- | ---: |
| Macro-F1 | 0,922407 |
| F1 AFIB | 0,864111 |
| Sensibilidad AFIB | 91,85 % |
| Especificidad | 97,25 % |
| Precisión AFIB | 81,58 % |
| Accuracy | 96,62 % |
| TN / FP / FN / TP | 991 / 28 / 11 / 124 |
| Ventanas con decisión | 1154 de 1154 |

Los falsos positivos se concentran en los registros 233 (17), 116 (6) y 108
(5). Los 11 falsos negativos están en 203. De las 135 ventanas AFIB, 126
proceden de 203 y 9 de 217: muchas ventanas no equivalen a muchos sujetos
independientes. V3 corrige 28 decisiones de v2 y empeora otras 14; la mejora
agregada no es una mejora en cada registro. La meta histórica FP≤20 no se
alcanzó.

El summary histórico tiene SHA-256
`be3da6cb4b6dc689861b7be88d168106cfc4f30c19e2e90c8e28c2661c768425`,
coincidente con el manifest operativo. La matriz se ha recomputado por
aritmética sobre las predicciones persistidas, sin ejecutar el modelo.

Referencias versionadas: [guía operativa v3](GUIA_USO_MODELO_PROPIO_V3.md) y
[resultados históricos completos](modelo_propio_fp_v3_resultados_2026-10-30.md).
Entradas locales conservadas:
`private/modelo-propio-fp-v3-20261030/ensemble-analysis/summary.json` y
`paired-predictions.json`. El informe local de errores y sus SVG se guardan en
`artifacts/tfg/auditoria_detector_2026-11-02/`; su generador está en
`private/auditoria_detector_20261102/`. Son material de investigación local,
no dependencias del frontend ni recursos necesarios para arrancarlo desde Git.

## Límites que deben orientar el siguiente experimento

1. **Calidad de señal:** las guardas comprueban continuidad, finitud, saturación
   y señal prácticamente constante. No acreditan que toda entrada restante
   sea un ECG interpretable. No se ha demostrado que los 39 errores sean ruido.
2. **Contexto temporal:** C1 tiene un campo receptivo local de 161 muestras
   (aproximadamente 447 ms a 360 Hz) y después promedio temporal global.
   Agrega características de la ventana completa, pero no incorpora un
   módulo explícito para secuencias R-R. Esto no demuestra por sí solo que
   otra arquitectura sea mejor.
3. **Transferencia de dominio:** remuestrear y normalizar ADC de derivación
   desconocida no lo convierte en MLII calibrada. La eficacia en ecg-device
   sigue sin ser evaluable sin referencia independiente.
4. **Evaluación:** la validación ya observada permite describir errores y
   formular hipótesis; no permite presentar la siguiente selección como
   una evaluación independiente.

## Propuesta concreta, aún no ejecutada

Conservar v3 como referencia reproducible. La siguiente campaña debe fijar
antes de entrenar particiones por sujeto, presupuesto, candidatos, métricas y
reglas de selección. El test reservado debe permanecer cerrado hasta congelar
la decisión experimental. No ajustar repetidamente sobre estas 1154 ventanas.

Una primera comparación acotada puede evaluar robustez a deriva de línea base
y ruido bajo transformaciones justificadas, seleccionando solo dentro de
entrenamiento. En una comparación separada se puede estudiar contexto temporal
amplio o características de intervalos entre eventos; estas últimas requieren
validar el detector de eventos, sin asumir que cada máximo es una onda R.
Cambiar ambas cosas a la vez impediría atribuir una posible mejora.

Si se propone abstención por mala calidad o desacuerdo entre miembros, hay que
evaluar conjuntamente cobertura, falsos negativos, falsos positivos y errores
por registro. Abstenerse no equivale a acertar ni a devolver N. El desacuerdo
es un descriptor técnico; su ausencia no acredita una predicción correcta.

Registrar macro-F1, sensibilidad, precisión AFIB, especificidad, matriz de
confusión, cobertura y resultados por sujeto/registro, además de incertidumbre
que respete la agrupación por sujeto. Cualquier regla de persistencia debe
medir también el retraso de detección y los casos omitidos; no basta con exigir
dos ventanas seguidas para reducir avisos visuales. No se activan estas
políticas en la aplicación como parte del cambio de presentación.

La separación entre selección y evaluación y la representatividad de los
datos son principios de buena práctica para ML médico; este prototipo no
adquiere validación clínica por cumplir comprobaciones de software. Véanse
los [principios GMLP de FDA/IMDRF](https://www.fda.gov/medical-devices/artificial-intelligence-enabled-medical-devices/good-machine-learning-practice-medical-device-development-guiding-principles).
