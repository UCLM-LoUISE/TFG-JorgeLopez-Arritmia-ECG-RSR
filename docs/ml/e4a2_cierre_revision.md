# Cierre y conservación de E4-A y E4-A2

Fecha: 04/11/2026. Esta nota cierra la revisión de los estudios existentes;
no modifica sus protocolos, resultados, código congelado ni política de la
aplicación. **La aplicación conserva contexto/salto 10/10.** No se inicia
integración de 10/5, E5, otra campaña ni entrenamiento.

## Lectura científica precisa

10/5 recibe **diez segundos de señal** y separa cinco segundos las decisiones.
Macro-F1 pasa de 0,9224070603609832 a 0,9228616772649747:
**+0,04546169 puntos porcentuales**, sin demostrar superioridad.

| Medida en validation | 10/10 | 10/5 |
| --- | --- | --- |
| Sensibilidad AFIB de ventanas puras | 91,85 % | 90,11 % |
| AFIB predicha durante N, puntos de 10605 | 314 | 275 |
| Rachas falsas sobre N | 26 | 40 |
| AFIB con N o sin salida, puntos de 1705 | 267 | 277 |
| Episodios con alguna respuesta AFIB dentro, de 45 | 30 | 32 |

«Reducir la duración de falsos positivos» se refiere aquí a reducir la carga
de **puntos muestreados con AFIB durante N**, no a una medida exacta de duración
continua de cada racha. No se ha demostrado que todas las rachas se acorten;
su número aumenta. La rejilla temporal común es de un segundo y no sustituye
una integración continua. Más ventanas solapadas no son más participantes.

El paso de 30/45 a 32/45 no representa dos omisiones clínicas resueltas.
La lectura de las filas existentes encuentra dos episodios añadidos y ninguno
perdido según «alguna respuesta válida con soporte solapado y disponible dentro»:

| Episodio original, ticks a 360 Hz | 10/10 | 10/5 | Interpretación |
| --- | --- | --- | --- |
| 217:326545:330618; 907,069–918,383 s | Sin positivo previo ni respuesta interna; 0/11 puntos AFIB y 11/11 N | Sin positivo previo; primera respuesta AFIB a los 8,185109 s; nueva activación; 3/11 puntos AFIB y 8/11 N | Añade una activación durante el episodio; conserva ocho puntos N |
| 217:392818:395481; 1091,161–1098,558 s | Positivo previo; sin nueva respuesta interna; 7/7 puntos AFIB | Positivo previo; respuesta interna a los 4,107934 s; sin nueva activación; 7/7 puntos AFIB | Actualiza un estado ya positivo, sin mejorar su cobertura |

La cohorte común de retrasos contiene **diez episodios del único participante
217**, sin positivo previo en ninguna de las seis políticas. Con 10/5 hay
tres respuestas y siete ausencias durante el episodio. Las tres respuestas
corresponden a 217:316518:321324 (1,062862 s), 217:326545:330618 (8,185109 s)
y 217:342271:345943 (4,501921 s). Los otros 35 episodios permanecen en el
inventario global y en sus métricas; no se eliminan al definir esta cohorte.

Las nuevas activaciones históricas, las respuestas internas y el estado
temporal mantenido son medidas diferentes. Ninguna se presenta como
sensibilidad clínica por episodio. Los detalles y todas las políticas están
en el [informe E4-A2](e4a2_cadencias_resultados.md).

Validation se reutilizó durante el desarrollo; AFIB se concentra en dos
participantes. Se fija fase cero, sin buscar fases favorables. Los scores
proceden de inferencias históricas E4-A; E4-A2 es posprocesado. Los costes de
servicio son medidas históricas reutilizadas; disponibilidad, cola y retrasos
son simulados. No se midieron ahora transporte ni pintado, ni se acreditó
eficacia sobre ecg-device o uso clínico. 10/5 queda como candidata para discutir
una futura integración experimental reversible, no autorizada en este cierre
ni superior en todas las medidas.

## Corrección visual separada

En la figura original 02, las etiquetas blancas largas, en particular
158.7*, 157.9*, 152.7* y 149.7*, desbordan el fondo coloreado. Parte del texto
blanco cae sobre blanco y puede hacer que 158.7 parezca 58.7. Los valores
almacenados son correctos; el defecto es de contraste y tamaño del fondo.

La revisión visual previa comunicó un PASS que **no detectó este defecto**.
Ese registro se conserva como evidencia histórica; esta revisión lo corrige
explícitamente, sin reescribirlo ni cambiar sus hashes.

El auxiliar [presentacion_e4a2_figura02_legible.py](../../scripts/presentacion_e4a2_figura02_legible.py)
es independiente y no pertenece al código vinculado por plan.json.
La derivada amplía el fondo de las etiquetas y conserva cifras, redondeo,
signos, asteriscos, estados, orden y posiciones del texto. No altera métricas.
Las ocho figuras originales y presentation.json permanecen intactos.

Versión para memoria/presentación:
[SVG legible](../../artifacts/tfg/cadencias_intermedias_e4a2_memoria/02_activaciones_episodios_legible.svg)
y [PNG legible](../../artifacts/tfg/cadencias_intermedias_e4a2_memoria/02_activaciones_episodios_legible.png).
La [guía local](../../artifacts/tfg/cadencias_intermedias_e4a2_memoria/README.md)
incluye la receta. Son artefactos locales de presentación; no se incorporan
a Git ni son dependencias del frontend.

Receta versionada (Python estándar y Chrome/Chromium local; destinos nuevos
en cada reproducción, sin sustituir los ya existentes):

```bash
python3 scripts/presentacion_e4a2_figura02_legible.py \
  --source-svg artifacts/tfg/cadencias_intermedias_e4a2/02_activaciones_episodios.svg \
  --source-png artifacts/tfg/cadencias_intermedias_e4a2/02_activaciones_episodios.png \
  --plan private/e4a2-cadencias-intermedias/plan.json \
  --receipt private/e4a2-cadencias-intermedias/presentation.json \
  --output-dir artifacts/tfg/cadencias_intermedias_e4a2_memoria \
  --manifest private/e4a2-cierre-conservacion/figura02-manifest.json
```

El navegador usa un perfil efímero separado; la receta no necesita arrancar
los servicios de la aplicación. La comparación registra textos y atributos
antes/después, fondos modificados, dimensiones del PNG y hashes. La prueba
artificial está en [test_presentacion_e4a2_figura02.py](../../ml/tests/test_presentacion_e4a2_figura02.py).

## Comprobaciones nuevas y evidencia reutilizada

Se inventariaron los 24 archivos pendientes y se copiaron con verificación
SHA-256 antes de los commits: 13 E4-A y 11 E4-A2. Se comprobaron además
106 archivos de evidencias y figuras existentes. La copia y el inventario
están en private/e4a2-cierre-conservacion/.

En este cierre se ejecutaron de nuevo las **55 pruebas artificiales originales
E4-A2**, sin cambiar expectativas y en intérprete limpio:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_e4a2_*.py' -v
```

Pasaron también **cuatro pruebas artificiales de acabado**: espacio suficiente
para los cuatro valores largos sin cambiar texto/atributos, conservación de
los estados y rechazo de fondos ambiguos, ausencia de etiquetas numéricas o
reaplicación sobre una derivada. No ejecutan el modelo ni el navegador:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_presentacion_e4a2_figura02.py' -v
```

No se ejecutaron suites históricas que importan redes ni se cargaron
checkpoints. No hay forwards, nuevas señales, etiquetas, test reservado,
MQTT ni intervención sobre los servicios habituales.

La paridad de **4.224.723 valores serializados** se ejecutó durante E4-A2.
En este cierre se reutiliza esa auditoría para los mismos bytes: se contrasta
su cadena de hashes, el plan y su recibo, la evaluación, el cierre del análisis
y historical-parity.json. No se vuelve a ejecutar el análisis congelado.
La revisión externa había ejecutado las 55 pruebas y revisado aritmética;
no había repetido esa paridad por no disponer de los artefactos completos.
Los millones de valores comparados no son millones de ejemplos, pacientes
ni ensayos independientes.

La auditoría local del cierre registra 28 comprobaciones correctas, sin
bloqueos de integridad, en quality-chain.json; verify-current.json confirma
la contabilidad y el cierre del diario. Ambos están en la carpeta privada
de cierre. Las comprobaciones históricas de 256 hashes relacionados con
modelo/datos y 1511 tensores se conservan como evidencia previa: no se vuelven
a leer pesos/RAW ni se ejecuta su preparación en este cierre.

| Evidencia conservada | SHA-256 |
| --- | --- |
| Freeze E4-A | b46926d0edbe7d1d2121b6f4c2878bb0d26cffcf4d868c6396dfd32b55f21550 |
| Continuación E4-A | cc468bcdba1e86284a187e239ff0542f193843395c21e1faec3ec30a314ca5d1 |
| Predicciones densas E4-A | 3a91a3dacb22b6f52fd4eca7d2ba4452ff5283f3f4763bf2f605bb80ecc2a63f |
| Evaluación E4-A | 8c593e222e4a72627b9c93157896ad3079be28d65903a86285ad4329713029af |
| Plan E4-A2 | 6dea423e4e855c4480b537b8032ef8372d316b5300c1131f1094ec0291b7e664 |
| Evaluación E4-A2 | 3e6f248b06f7316e440b0867099928432ad3dcb2a8767328c2e47099a4210acf |

Se conservan 14567 soportes únicos (14565 completos y dos UNAVAILABLE),
48 repeticiones técnicas fuera de las ventanas independientes y el diario
histórico de 14615 operaciones y 43841 forwards de miembros. Esos forwards
son históricos, no ejecutados por E4-A2 ni por este cierre. Los dos fallos
no se reintentan ni convierten en N. La continuación histórica de E4-A y sus
limitaciones se conservan en su [nota técnica](e4_cadencia_continuacion_tecnica.md).

## Conservación en Git y siguiente tarea

Se preparan dos commits locales selectivos: primero los 13 archivos E4-A
preservados, después los 11 E4-A2 y los auxiliares mínimos de este cierre.
La entrega final identifica sus SHA y contenidos. Las menciones históricas
«sin commit» describen el estado anterior; no se reescriben documentos
congelados para actualizarlo. Las figuras, pesos, señales, diarios y datos
técnicos privados se conservan localmente fuera de Git.

Inventario completo del commit E4-A (13 archivos originales, bytes preservados):

```text
docs/ml/e4_cadencia_continuacion_tecnica.md
docs/ml/e4_cadencia_protocolo.md
docs/ml/e4_cadencia_resultados.md
ml/src/rhythm/e4_evaluation.py
ml/src/rhythm/e4_runtime.py
ml/src/rhythm/e4_sources.py
ml/tests/test_e4_evaluation.py
ml/tests/test_e4_recovery.py
ml/tests/test_e4_runtime.py
ml/tests/test_e4_sources.py
scripts/e4_cadencia.py
scripts/e4_figuras.py
scripts/e4_reanudar.py
```

Inventario completo del commit E4-A2 (11 archivos previos y 3 auxiliares de cierre):

```text
docs/ml/e4a2_cadencias_protocolo.md
docs/ml/e4a2_cadencias_resultados.md
ml/src/rhythm/e4a2_evaluation.py
ml/src/rhythm/e4a2_inputs.py
ml/src/rhythm/e4a2_tradeoffs.py
ml/tests/test_e4a2_cli.py
ml/tests/test_e4a2_evaluation.py
ml/tests/test_e4a2_inputs.py
ml/tests/test_e4a2_tradeoffs.py
scripts/e4a2_cadencias.py
scripts/e4a2_presentacion.py
docs/ml/e4a2_cierre_revision.md
scripts/presentacion_e4a2_figura02_legible.py
ml/tests/test_presentacion_e4a2_figura02.py
```

Una tarea posterior, en rama separada y con autorización propia, podrá
evaluar una integración opcional 10/5 manteniendo 10/10 como referencia.
Debe auditar generación de ventanas, contratos, permisos, presupuesto,
colas, cancelación, paridad y semántica del resaltado. No se trasladará
automáticamente el contrato MIT-BIH a ADC: cada fuente necesita comprobación
técnica propia y el dispositivo sigue sin referencia independiente.
No se implementa esa integración en este cierre.
