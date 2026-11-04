# E4-A2 · Cadencias intermedias con predicciones existentes

**Análisis exploratorio posterior a E4-A; usa predicciones y validation ya conocidas.**
Se fija este plan antes de calcular los saltos nuevos. No es confirmatorio
ni modifica la conclusión histórica de E4-A.

## Estado heredado

Base 826bb7e2c7c71dad4bdacc7b03d9fa6517b8004b, merge PR #162.
E1 (974711e), E2 (5f1a64a) y E3 (1836cc8) son ancestrales.
Rama nueva: feat/cadencias-intermedias-e4a2, creada desde la rama E4-A
conservando su árbol de trabajo. **Los 13 archivos públicos de E4-A
todavía no tienen commit:** no están incorporados al HEAD de la rama.
Se inventariaron y copiaron antes del cambio en
private/e4a2-cadencias-intermedias/inherited-e4a/.
El inventario también fija hashes de los 59 archivos privados/visuales
históricos. No se modifica ninguno, incluido el acabado visual E4-A.
No se hace staging, commit, push, PR ni merge.

## Políticas y rejilla primaria

Contexto fijo 10 s; saltos en orden 10,8,7,5,2,1 s.
Inicio = k × salto × 360; fin = inicio + 3600, con k entero,
fase cero en el reloj original y soportes semiabiertos completos dentro
del rango autorizado. No se reinicia la fase en recortes ni transiciones.
Para 7 s los finales son 10,17,24… s y para 8 s, 10,18,26… s.
Para 10/2/1 se reproduce exactamente la rejilla histórica.

**No se ejecuta barrido de fases.** Se compara fase cero, sin buscar
el alineamiento favorable. La dependencia de fase limita la conclusión.
Contexto, salto, retraso, frecuencia de clasificaciones y número de
episodios son magnitudes distintas. No se prueban entradas de 5/7/8 s.

## Entradas, autorización y presupuesto cero

Solo se leen artefactos existentes de private/e4-cadencia-afib/:
freeze.json, continuation-freeze.json, run-completed.json,
closure-verification.json, predictions.jsonl, evaluation.json,
registros de revisión y ledger.sqlite3 en lectura inmutable.
Se comprueba repeats.jsonl, pero sus 48 operaciones no forman parte
de la evaluación de ventanas independientes.

| Evidencia | SHA-256 histórico |
| --- | --- |
| Freeze E4-A | b46926d0edbe7d1d2121b6f4c2878bb0d26cffcf4d868c6396dfd32b55f21550 |
| Enmienda | cc468bcdba1e86284a187e239ff0542f193843395c21e1faec3ec30a314ca5d1 |
| Predicciones | 3a91a3dacb22b6f52fd4eca7d2ba4452ff5283f3f4763bf2f605bb80ecc2a63f |
| Evaluación | 8c593e222e4a72627b9c93157896ad3079be28d65903a86285ad4329713029af |

El nuevo plan.json vincula fuentes, reglas, código y pruebas E4-A2.
Los hashes observados ahora de otros archivos se distinguen de los
previamente acreditados. No se atribuyen retrospectivamente al primer freeze.

Presupuesto: **0 checkpoints cargados, 0 instancias V3, 0 forwards,
0 entrenamientos y 0 cambios de umbral**. Se prohíben imports de
Torch/TensorFlow/WFDB y módulos de modelos, preparación y acceso a señales.
No se leen RAW, anotaciones nuevas ni test; tampoco MQTT.
Modelo, media de tres scores y comparación estricta AFIB >
0,21533401574318606 se comprueban desde identidades y salidas guardadas.
No se abren pesos. Servicios, sesiones, FC/R-R, mosaico, E2 y aplicación
10/10 permanecen intactos.

## Población fija y recuentos anteriores al análisis

Validation: 108,116,118,203,209,212,217,233; MLII, 360 ticks/s,
[0,650000) ticks por registro. Ocho participantes, AFIB en dos.
Se conservan los 45 episodios, incluidos cortos y censurados.
Train separado: 100 [10,50), 210 [1120,1160), 201 [450,550)
y 202 [1120,1175) s. 201/202 comparten participante.
Train no selecciona política; NOD y los otros ritmos no se convierten en N.

| Salto | Validation | Train | Oportunidades totales |
| --- | --- | --- | --- |
| 10 s | 1440 | 23 | 1463 |
| 8 s | 1800 | 25 | 1825 |
| 7 s | 2056 | 29 | 2085 |
| 5 s | 2880 | 43 | 2923 |
| 2 s | 7184 | 101 | 7285 |
| 1 s | 14368 | 199 | 14567 |

Son 30148 selecciones de los 14567 soportes ya existentes, no
operaciones nuevas. Las dos salidas UNAVAILABLE de 116 se conservan en
toda política que las seleccione. No se interpolan ni sustituyen scores.
Un soporte ausente es MISSING, nunca N; un hash alterado bloquea
la interpretación, sin abrir una campaña de sustitución.
El ADC queda fuera de A2: la preparación de 17 ventanas de E4-A es
evidencia previa y no se vuelve a ejecutar.

## Causalidad, simulación y paridad

No se editan módulos E4-A ni se sustituyen sus globals. El evaluador
nuevo parametriza rejilla y cola, reutilizando funciones puras de
etiquetado, confusión y agregación.
Las fronteras required_frontier_tick y observed_frontier_tick son
obligatorias, enteras, con observed ≥ required ≥ end. La campaña nativa
exige además ambas iguales a end; no hay fallback silencioso.
Esta igualdad no se extrapola al ADC.

Antes de interpretar 5/7/8, se reproduce 10/2/1 y se contrasta con
evaluation.json: matrices, soportes, coberturas, tiempo común, episodios,
registros, grupos, colas y costes. Enteros/etiquetas/soportes exactos;
flotantes con tolerancia absoluta 1e-9 y relativa 1e-12.
Una discrepancia detiene el análisis exploratorio y queda registrada.

Se mantienen un trabajador, ocho pendientes, cliente 8 s desde despacho
y RPC 30 s, STOP, pérdida de proceso, EOF, caducidad y respuestas tardías.
El servicio por soporte es el medido previamente en E4-A.
Disponibilidad y colas son simuladas a 1×; no hay medición nueva de CPU,
transporte o pintado. La pausa humana de reparación no se simula como
una sesión clínica continua.

## Métricas prefijadas

- Ventanas puras N/AFIB: matriz, macro-F1, sensibilidad/precisión AFIB,
  especificidad, soportes, estados y cobertura. Las mixtas/otros siguen
  separados. Sin ambas clases, macro-F1 binaria no evaluable en tablas;
  se conserva la convención histórica numérica en el JSON.
- Rejilla temporal común de segundos enteros: cobertura, carga positiva
  durante N, rachas por hora N, oscilaciones y AFIB con N/sin salida.
  No son alarmas audibles ni una integración exacta del tiempo.
- Todos los episodios: nueva activación histórica para paridad, sin
  denominarla sensibilidad por episodio; puede ser una reactivación
  tras falso N dentro del mismo episodio.
- Descriptivos adicionales: positivo previo, alguna respuesta AFIB válida
  con soporte solapado y disponible dentro, primera respuesta de ese tipo,
  cobertura AFIB/N/no disponible y periodos dentro del episodio.
  Separar inicios observados sin positivo previo. Nunca asignar retraso
  cero a un positivo anterior ni interpretarlo como anticipación correcta.
- Coste heredado: frecuencia/oportunidades, suma y p50/p95 de servicio,
  cola, descartes y timeouts simulados; no prueba de resistencia.

Todos se desglosan por participante. Más ventanas correlacionadas no
aumentan el número de sujetos ni hacen validation independiente.

## Compromisos y frontera descriptiva

Diferencias absolutas y relativas frente a 10/10; referencia cero/no
disponible deja el cambio relativo sin definir. Macro-F1 0,01 son
1 punto porcentual en escala 0–100, no un 1 % de episodios omitidos.

Dominancia sin suma ponderada ni márgenes clínicos: una opción no debe
empeorar ningún componente y debe mejorar al menos uno.
Maximizar macro-F1, sensibilidad AFIB y coberturas elegible/temporal.
Minimizar carga positiva N, rachas falsas/hora N, fracción temporal AFIB
con N/sin salida, episodios sin alguna AFIB válida y oportunidades.

Se añade cada retraso individual de una cohorte COMÚN a las seis:
inicio observado y sin positivo previo en ninguna política. La regla
se fija ahora; la composición dependerá de las predicciones conocidas
y se publicarán identificadores excluidos y motivos. Los excluidos siguen
en todos los descriptivos y métricas temporales de episodios.
Una respuesta no resuelta ordena después de cualquier demora finita,
sin atribuirle segundos ficticios ni incluir infinito en medias.
Las distribuciones condicionadas muestran denominador y no resueltos.
Si la cohorte común está vacía, la frontera de los restantes indicadores
es parcial y la comparación de demora no es identificable.

No dominancia no implica superioridad ni elección automática. Pueden
quedar todas las opciones. La frontera depende de estas métricas y no
define aceptabilidad clínica. Los pares históricos ganados/perdidos se
informan aparte. E4-A conserva su conclusión y producción sigue en 10/10.

## Contextos de 5/7/8 s: solo factibilidad documental

A 360 Hz contienen 1800/2520/2880 muestras. El contrato actual de
OwnRhythmNet.forward y _finish exige float32(B,3600,1) y 3600 muestras
respectivamente: hoy rechaza otras longitudes. Aunque la media temporal
global facilite arquitecturas de longitud variable, no demuestra que
estos pesos funcionen con contextos distintos.
Se necesitarían nuevos contratos, preparación y evaluación con protocolo,
particiones, semillas y presupuesto propios. No estirar el tiempo ni
rellenar con ECG inventado/futuro. Para aislar contexto, mantener un
salto común: 5/5 frente a 10/10 cambia dos factores. No se ejecuta.

## Reproducción y cierre

CLI nuevo con rutas explícitas, salidas exclusivas e imports restringidos.
plan.json se congela antes de calcular 5/7/8 y vincula código y pruebas.
Solo se ejecutan fixtures E4-A2: rejilla, recortes, no futuro, fronteras,
duplicados, MISSING, fallos, paridad, positivos previos/continuos,
reactivación, episodio corto, cola/STOP/timeouts y dominancia sin ocultar
omisiones. No se ejecutan suites que importen redes.

Datos técnicos: private/e4a2-cadencias-intermedias/.
Figuras SVG/PNG y guía: artifacts/tfg/cadencias_intermedias_e4a2/,
sin CSV/JSON. El código de reproducción es versionable y no necesita
auxiliares privados adicionales a los datos/evidencias originales.
Al cerrar se verifican los hashes y contadores históricos y cero
operaciones nuevas. No se modifica ni activa otra política.

### Comandos reproducibles

Desde la raíz del repositorio, con los 13 archivos E4-A preservados y
sus evidencias originales disponibles. El entorno necesita Python y
Matplotlib para las figuras; el cálculo no necesita cargar redes.
Usar una carpeta de salida nueva; no repetir inventory/freeze sobre
una ejecución existente. En esta ejecución ya se hizo el inventario
antes de crear la rama.

```bash
PYTHONDONTWRITEBYTECODE=1 .venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p 'test_e4a2_*.py'
PYTHONDONTWRITEBYTECODE=1 .venv-ritmos/bin/python -B scripts/e4a2_cadencias.py inventory --source private/e4-cadencia-afib --output private/e4a2-reproduccion
PYTHONDONTWRITEBYTECODE=1 .venv-ritmos/bin/python -B scripts/e4a2_cadencias.py freeze --source private/e4-cadencia-afib --output private/e4a2-reproduccion
PYTHONDONTWRITEBYTECODE=1 .venv-ritmos/bin/python -B scripts/e4a2_cadencias.py evaluate --source private/e4-cadencia-afib --output private/e4a2-reproduccion
PYTHONDONTWRITEBYTECODE=1 MPLCONFIGDIR=/tmp/e4a2-mpl .venv-ritmos/bin/python -B scripts/e4a2_cadencias.py render --source private/e4-cadencia-afib --output private/e4a2-reproduccion --figures artifacts/tfg/e4a2-reproduccion --report docs/ml/e4a2_reproduccion_resultados.md
PYTHONDONTWRITEBYTECODE=1 .venv-ritmos/bin/python -B scripts/e4a2_cadencias.py verify --source private/e4-cadencia-afib --output private/e4a2-reproduccion
```

plan-receipt.json fija el SHA del plan. Se exige antes y después de
calcular, y debe coincidir con el de analysis-completed.json al generar
figuras o verificar. Los destinos no pueden escribir dentro de las
evidencias E4-A ni mezclar las carpetas técnicas y visuales. Una ejecución
fallida conserva sus archivos y requiere revisión; no se reinicia ni se
sobrescribe automáticamente.
