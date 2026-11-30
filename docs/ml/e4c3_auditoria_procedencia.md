# E4-C3 · Auditoría previa de particiones, procedencia y selección

Auditoría del 09/11/2026, anterior al primer forward de E4-C3. Base:
`13f985903ed7378aa4e5237aa24f8dd2b0c87c3e`, rama
`experiment/contextos-multiescala-e4c`. Resultado: **apto para continuar la
verificación técnica, con limitaciones declaradas**. No se ha encontrado una
fuga confirmada que bloquee la evaluación de desarrollo autorizada. Esto no
acredita ausencia universal de fuga ni convierte validación en test independiente.

La campaña debe denominarse **«Evaluación ampliada de los registros de desarrollo
de MIT-BIH, con entrenamiento y validación analizados por separado»**. Esta
auditoría no contiene resultados nuevos del modelo ni sustituye el protocolo,
la paridad numérica o el diario de ejecución de E4-C3.

## Particiones y alcance verificados

El [manifiesto original de particiones](../../ml/data/splits/mitbih_original/rhythm_protocol_v1.json),
el [contrato de entrenamiento](../../ml/configs/rhythm_v1/evaluacion_preregistro_v1.json),
el manifiesto de materialización `ml/data/manifests/rhythm_development_build_v1.json`
y el [catálogo](../../backend/src/research/mitbihCatalog.json) coinciden.

| Población | Registros | Participantes | Participantes con `(N` | Participantes con `(AFIB` |
|---|---:|---:|---:|---:|
| Validación, evaluación principal | 8 | 8 | 6 | 2 |
| Entrenamiento, diagnóstico separado | 28 | 27 | 26 | 3 |

- Validación: `108, 116, 118, 203, 209, 212, 217, 233`.
- Entrenamiento: `100, 103, 106, 109, 112, 113, 115, 117, 119, 121, 122, 123,
  124, 200, 201, 202, 205, 207, 208, 210, 214, 215, 220, 222, 223, 228, 230, 234`.
- `201` y `202` pertenecen a `mitdb_subject_201_202`. Sus señales, relojes e
  intervalos se mantienen separados.
- Las identidades de participante son disjuntas entre entrenamiento, validación
  y test en los metadatos conservados.
- Los registros reservados `101, 105, 111, 114, 213, 219, 221, 231` aparecen solo
  como metadatos. No se han abierto sus señales, anotaciones o predicciones.
- Se conservan las exclusiones originales: `102/104`, sin MLII; `107/232`, sin
  referencia N/AFIB según el manifiesto. Tampoco se han abierto sus archivos fuente.

Los participantes AFIB de validación son `203` y `217`; no contienen referencia
`(N`. Los otros seis participantes de validación contienen N y no AFIB. Por tanto,
esta partición no permite comparar ambos ritmos binarios dentro de un mismo
participante de validación. Esto limita separar la información de ritmo de otras
características asociadas al participante, aunque la identidad no sea una entrada
del modelo. Los participantes AFIB de entrenamiento son `201_202`, `210` y `222`.

## Señales, permisos y referencia

Se validó el alcance completo de lectura local antes de abrir los archivos de los
36 registros autorizados. La autorización de inferencia de E4-C3 procede del
encargo actual; el permiso de visualización de la biblioteca por sí solo no la
concede. No se modificó ningún permiso operativo.

Las 36 cabeceras coinciden: 650.000 muestras, 360 Hz, dos canales, MLII en mV.
MLII se seleccionó **por su nombre en cada cabecera**, no por suponer un índice.
En estos 36 registros corresponde al índice 0; esta observación no se generaliza
al catálogo completo. Se verificaron los hashes SHA-256 de cada `.hea`, `.dat` y
`.atr` frente al catálogo y al manifiesto de materialización. Los `.dat` se leyeron
solo como bytes para verificar su hash, sin decodificar amplitudes.

La versión es MIT-BIH Arrhythmia Database original `1.0.0`, fijada además por su
lista de hashes. La lista `SHA256SUMS.txt` mantiene el hash
`b61158a96d5f2ca80edfb354a9a66a6324836c390a84e1966dcee2b907d6be43`; `RECORDS`,
`fcdca7ead9fc93f612f7e025029241cb6429ba2fcd05327b661bdc6b26fbcb57`.

Las anotaciones de los registros autorizados se reconstruyeron mediante la función
histórica `rhythm_episodes`, usando únicamente eventos `+` y `aux_note` de ritmo.
Los latidos `N` no se usan como referencia de ritmo. Se conservan los huecos iniciales
sin anotación, las transiciones, las etiquetas distintas de `(N`/`(AFIB` y los límites
semiabiertos. No hay relleno con N ni conversión de ritmo estimulado u otras
arritmias en N. La referencia anotada se conserva como dato para evaluar, no como
entrada predictiva ni criterio para decidir qué trabajos planificar.

La duración disponible es 1.805,555556 s por registro: 14.444,444444 s en validación
y 50.555,555556 s en entrenamiento. Antes de ejecutar, la duración **analizada** es
pendiente, no equivalente a la duración disponible.

| Partición | Finales comunes previstos | Soportes 5/7/10 s | Iniciales adicionales `[0,5)` |
|---|---:|---:|---:|
| Validación | 2.880 | 8.640 | 8 |
| Entrenamiento | 10.080 | 30.240 | 28 |
| Total técnico; sin métrica conjunta | 12.960 | 38.880 | 36 |

Por registro, los finales comunes son 10, 15, …, 1.805 s: 360 instantes.
Quedan 0,555556 s después del último final completo. El primer resultado común
requiere diez segundos; 5/5 añade por separado su cierre en 5 s. El presupuesto
base es 38.916 ensembles / 116.748 invocaciones de miembros, antes de las
comprobaciones técnicas que se congelen en el protocolo. El techo autorizado es
40.000 / 120.000, contando fallos. Estos recuentos describen planificación; no
acreditan que se hayan ejecutado esos trabajos.

## Procedencia de los tres miembros finales

Se contrastaron la [configuración V1](../../ml/configs/rhythm_v1/own_nafib_20261030_v1.json),
su prerregistro y registro de preparación, las filas de desarrollo, los IDs de
`execution.json`, las curvas y los resultados de cada miembro, y la
[configuración del ensemble V3](../../ml/configs/rhythm_v1/own_nafib_c1_mean3_fp_v3_20261030.json).
Los bytes de los checkpoints se verificaron mediante hash; no se cargaron modelos.

| Miembro final | Semilla | Época conservada | Épocas ejecutadas | SHA-256 del checkpoint |
|---|---:|---:|---:|---|
| C1 | 42 | 6 | 14 | `a5e55fad1c6b50434151ea4959238b41848073fac2238652b148ca263f3eb182` |
| C1 | 43 | 5 | 13 | `67dd1104bb1bbbc58e1e0f090baaa98f7b3d00262b1f08dadff3f763ff9e80f5` |
| C1 | 44 | 13 | 21 | `c73eff41262ed98fd81bffb06e51cb2b24dd75b3654fd4f0dfe3d68a3af96ea8` |

Los tres miembros emplearon los mismos 4.165 soportes de entrenamiento
(3.883 N / 282 AFIB) y 1.154 de validación (1.019 N / 135 AFIB), de diez segundos,
rejilla de diez segundos y referencia pura. Sus listas de IDs coinciden exactamente
con las filas fijadas por el prerregistro. No hay IDs compartidos entre particiones,
ni participantes cruzados, ni tensores preparados idénticos entre train y validation.
Los hashes de los `.dat` del catálogo tampoco revelan copias exactas de registros
train dentro de validation/test/excluidos; esta comprobación utilizó solo metadatos
para los archivos no autorizados.

El código de entrenamiento conserva los hashes del prerregistro. Inicializa
`OwnRhythmNet(configuration)` desde cero; la carga posterior de `state_dict`
corresponde a verificar y restaurar el checkpoint de la misma ejecución. La
aleatorización ordena los minibatches de entrenamiento, **no reparte ventanas
aleatoriamente entre train y validation**. Los pesos de clase se calculan solo con
entrenamiento. El historial de ejecución no incluye otras bases de datos.

Kaggle se utilizó en una línea histórica distinta de clasificación de latidos;
la [auditoría histórica](auditoria_sprint_01.md) mantiene sus limitaciones y usos
previos de test. No se leyeron sus CSV ni se reutilizaron esos modelos para V3.
La procedencia disponible acredita la cadena de los tres C1 desde MIT-BIH original;
no permite descartar copias semánticas no declaradas fuera de esa cadena. La
comparación de hashes exactos no detecta derivados modificados. No se presenta la
separación de carpetas como demostración de ausencia de fuga.

Los cinco modelos `control_*` de la campaña original tienen particiones de
desarrollo alternativas para un diagnóstico posterior a la selección. Son otros
checkpoints; **ninguno es miembro del ensemble final**. No se mezclan sus
entrenamientos con el alcance de los tres C1 ni sus resultados con la evaluación
principal de E4-C3.

## Decisiones que ya utilizaron validación

1. Cada checkpoint se seleccionó por el primer máximo estricto de Macro-F1 en
   validación y parada tras ocho épocas sin mejora. Las curvas conservadas
   confirman las épocas 6, 5 y 13.
2. La arquitectura C1 se eligió frente a C2 por la media de Macro-F1 de las tres
   semillas en validación: 0,879525 frente a 0,837667. Son métricas históricas de
   miembros individuales con argmax, no resultados nuevos ni métricas del ensemble.
3. Las semillas 42, 43 y 44 estaban fijadas en el protocolo; no representan tres
   participantes independientes. El uso posterior del ensemble y de su decisión
   se desarrolló observando esta misma validación.
4. El umbral V3 `0.21533401574318606` procede de una selección sobre las 1.154
   ventanas históricas de validación, con criterios de FP/FN y cobertura. El informe
   conservado registra `FP_TARGET_NOT_MET`, no el logro de todos los objetivos.
   E4-C3 conserva ese umbral, la media exacta de los tres miembros y el empate N.
5. El piloto E4-C1 seleccionó instantes mediante anotaciones y sus resultados ya
   se observaron antes de esta ampliación. La comparación de 5/7/10 s tiene ahora
   un protocolo prospectivo para recorrer registros completos; no borra esas
   decisiones previas ni convierte validación reutilizada en test independiente.

No se importaron anotaciones, nombres de registro o IDs como características de
la red: el código usa únicamente tensores de amplitud. La preparación es causal
por soporte y normaliza con su media/desviación, sin estadísticas poblacionales
ajustadas sobre validation/test ni filtrado del registro completo con futuro.
El adaptador y la paridad numérica de E4-C3 requieren sus comprobaciones propias
antes del primer forward de campaña; esta auditoría no las sustituye.

## Curvas históricas y diagnóstico que sí permiten

Se conservaron las curvas originales; no se entrenó nada para dibujarlas.
Los valores siguientes son pérdidas ponderadas y Macro-F1 individuales con argmax.
No deben confundirse con la evaluación del ensemble al umbral V3.

| Semilla | Pérdida train en época seleccionada → final | Pérdida val seleccionada → final | Macro-F1 val seleccionada → final |
|---|---|---|---|
| 42 | 0,01984 → 0,00435 | 0,70206 → 1,32598 | 0,82035 → 0,75801 |
| 43 | 0,06785 → 0,01295 | 0,23534 → 1,56651 | 0,92631 → 0,71547 |
| 44 | 0,02892 → 0,00380 | 0,47243 → 2,04099 | 0,89191 → 0,69218 |

El descenso de pérdida de entrenamiento mientras empeora validación al continuar
las épocas es compatible con sobreajuste o inestabilidad tardía. Es un indicio
descriptivo; no diagnostica por sí solo la causa ni cuantifica generalización.
La evaluación ampliada comparará train y validation con el mismo protocolo y
composición visible, sin sumar ambas poblaciones en una cifra principal.

Evaluar un registro de entrenamiento completo no implica que todos sus soportes
exactos se hayan usado durante el ajuste. Los 4.165 ejemplos originales de diez
segundos pueden identificarse por registro/inicio/final en el índice conservado.
Las ventanas de 5/7 s y los finales intercalados nuevos de 10/5 no son esos mismos
ejemplos exactos, aunque provengan de los mismos participantes.

## Evidencias y límites de esta auditoría

Recibos nuevos, fuera de Git:

- `private/e4c3-mitbih-completo/inventory.json`: cabeceras, fuentes autorizadas,
  hashes, intervalos de ritmo y planificación aritmética por registro.
- `private/e4c3-mitbih-completo/provenance-audit.json`: 339 comprobaciones,
  correspondencia de ejecuciones/checkpoints/curvas e identidades históricas.
- `private/e4c3-mitbih-completo/audit_provenance.py`: generador de la auditoría;
  no importa predictor ni Torch. Rechaza sobrescribir sus recibos existentes.
- `private/e4c3-mitbih-completo/provenance-supplement.json`: comprobación de la lista
  oficial de hashes, recuentos de ritmo y precisiones documentales posteriores al
  recibo, todavía sin inferencias.

Comando de reproducción, usando una carpeta nueva para los recibos:

```bash
.venv-ritmos/bin/python -B private/e4c3-mitbih-completo/audit_provenance.py \
  --output private/e4c3-mitbih-completo/audit-reproduction
```

No se ha comprobado ausencia de derivados semánticamente similares fuera de las
fuentes trazables, ni identidades clínicas compartidas no documentadas por la base.
No se abrió test reservado, no se decodificó ECG, no se cargaron checkpoints,
no se hicieron inferencias y no se modificó ninguna fuente histórica. La auditoría
acredita integridad y procedencia disponibles para una **evaluación de desarrollo**;
no acredita eficacia clínica, evaluación externa o ausencia de sobreajuste.
