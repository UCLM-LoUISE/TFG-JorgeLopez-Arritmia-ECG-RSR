# Issue #86 · Registro y auditoría de MIT-BIH original

## Lectura de continuidad — 29/10/2026

Esta auditoría fue la base de identificación de MIT-BIH original. Sus propuestas y recuentos globales históricos deben leerse junto a la posterior reserva de test en [#92](issue_92_protocolo_ritmos_ecg.md), el alcance binario cerrado en [#102](issue_102_auditoria_alcance_ritmos.md) y la construcción de desarrollo en [#103](issue_103_dataset_desarrollo_ritmos.md). Ya existen cribados y controles, pero su generalización es limitada; [el informe del 29/10](estado_ia_ritmos_2026-10-29.md) consolida resultados y pendientes sin reutilizar el test para escoger mejoras.

La biblioteca web posterior ofrece desarrollo bajo sus guardas; mostrar una biblioteca de 48 entradas no habilita los registros reservados. Esta adenda no reaudita señales/anotaciones, no cambia la evidencia original y no acredita un estado administrativo remoto.

## Alcance y procedencia

Esta auditoría inicia la línea de **clasificación de ritmos sobre ECG continuo**.
Conserva intacta la línea cerrada de latidos Kaggle del #85: sus RAW, manifiesto,
particiones, notebooks 05–08, configuración congelada, código y resultados.
Las clases de latidos `N/S/V/F/Q` no son las etiquetas de este trabajo.
En particular, el ritmo `(N` y el símbolo de latido `N` tienen significados diferentes.

La fuente es [MIT-BIH Arrhythmia Database, versión 1.0.0, PhysioNet](https://physionet.org/content/mitdb/1.0.0/),
DOI [10.13026/C2F305](https://doi.org/10.13026/C2F305).
Contiene información de esa base, disponible bajo
[Open Data Commons Attribution License v1.0](https://physionet.org/content/mitdb/view-license/1.0.0/).
Se conserva la atribución y el enlace a la licencia; la auditoría no redistribuye señales.
La cita recomendada es Moody GB, Mark RG, *The impact of the MIT-BIH Arrhythmia Database*,
IEEE Engineering in Medicine and Biology 20(3):45–50, 2001, junto con la referencia de PhysioNet
indicada en la página del dataset.

La selección original combina 23 extractos aleatorios y 25 elegidos por fenómenos
menos frecuentes. Su distribución **no estima prevalencia poblacional**.
Los resultados describen este corpus histórico; no constituyen validación clínica,
diagnóstico ni evidencia de rendimiento del dispositivo del TFG.

## Organización y migración verificada

La rama parte del cierre integrado de #85 (`d6650b1`). Se revisaron estructura de
datos, manifiesto Kaggle, protocolo, documentación de fuentes, scripts, tests,
dependencias y artefactos del experimento anterior antes de modificar archivos.

La extracción inicialmente llamada `ml/data/raw/mit-bih-arrhythmia-database-1.0.0/`
se **movió**, sin copiar ni transformar archivos, a la ubicación canónica:

```text
ml/data/
├── raw/
│   ├── mitbih_train.csv                 # Kaggle: ruta histórica conservada
│   ├── mitbih_test.csv                  # Kaggle: ruta histórica conservada
│   └── mitbih_original/1.0.0/           # Única extracción original activa
├── manifests/
│   ├── mitbih_kaggle.json
│   └── mitbih_original.json
├── processed/                          # Solo los artefactos anteriores
├── splits/mitbih_kaggle/                # Solo la partición anterior
└── real/                               # Capturas del dispositivo, independientes
```

Se verificaron los hashes oficiales antes y después del movimiento. También se
comparó el inventario SHA-256 completo de los **705 archivos** antes y después:
mismos nombres relativos y mismos bytes. No queda la ruta antigua activa. La búsqueda
de referencias previas no encontró código que utilizase esa ruta; aquí se conserva
solo como trazabilidad de la migración.

No se encontró ZIP/TAR de MIT-BIH en el repositorio, incluyendo archivos ignorados.
No se crea respaldo adicional. Si se conserva un ZIP fuera del repositorio, queda
como descarga local opcional: no es una segunda fuente experimental activa.

Kaggle mantiene sus nombres por reproducibilidad histórica, aunque el árbol no sea
simétrico. `processed/mitbih_original/` y `splits/mitbih_original/` se crearán cuando
existan productos reales de los siguientes issues, no como directorios vacíos.

## Integridad e identidad reproducible

El manifiesto `ml/data/manifests/mitbih_original.json` registra identidad, versión,
DOI, licencia, ruta, los registros de `RECORDS`, expectativas de cabecera y agrupación.
La cadena de verificación es:

1. La lista local `SHA256SUMS.txt` se contrastó byte a byte con la
   [lista oficial descargada por HTTPS](https://physionet.org/files/mitdb/1.0.0/SHA256SUMS.txt)
   el 2026-09-08. Su SHA-256 fijado es
   `b61158a96d5f2ca80edfb354a9a66a6324836c390a84e1966dcee2b907d6be43`.
2. Cada ejecución valida ese anclaje antes de confiar en la lista. Cambiar los datos
   y recalcular una lista local no autoriza una extracción diferente.
3. Se verifican todos los archivos referenciados, incluidos auxiliares, y se detectan
   ausencias, adiciones y diferencias. `SHA256SUMS.txt` se valida por el manifiesto:
   no puede incluir su propio hash en su contenido.
4. `RECORDS` raíz define la cohorte y se compara con su hash y lista versionados.
   Solo se analizan los 48 tríos oficiales `.dat/.hea/.atr` (144 archivos).
5. Se leen las cabeceras y las señales digitales completas mediante WFDB: frecuencia,
   canales, longitud, formato 212, tamaño de `.dat`, muestra inicial y checksum por canal.
   Se validan orden y límites de todas las anotaciones.

Los 560 archivos restantes de la lista son de control, documentación o auxiliares.
`102-0.atr`, las nueve variantes `.at_/.at-`, `.xws`, `mitdbdir/` y `x_mitdb/` se
conservan y verifican, pero no añaden registros ni anotadores al análisis.
La edición histórica de anotaciones, incluida `102.atr`, hace necesario fijar hashes
además de la versión nominal. El script no descarga, repara ni sobrescribe RAW.

## Señales, canales y sujetos

Todos los registros tienen **650.000 muestras por canal, dos canales y 360 Hz**:
1.805,555556 segundos por registro. Los valores se almacenan en formato WFDB 212;
el almacenamiento de 12 bits no cambia la resolución ADC de 11 bits indicada en cabecera.
Ganancia, baseline y unidades se conservan por canal en el informe, sin normalizar
ni exportar señal transformada.

La auditoría encuentra seis configuraciones ordenadas: MLII/V1 (40 registros),
MLII/V5 (2), V5/V2 (2), MLII/V2 (2), V5/MLII (1) y MLII/V4 (1).
Según el [directorio oficial](https://physionet.org/physiobank/database/html/mitdbdir/intro.htm),
114 invierte el orden habitual y 102/104 carecen de MLII. Se debe seleccionar por
nombre de canal, no asumir que índice 0 equivale a MLII. Excluir 102/104 afectaría
al soporte de `(P`; esa decisión exige recalcular la auditoría del futuro subconjunto.
No se elige canal en #86. La fuente documenta artefactos analógicos y desfase entre
canales: disponer de dos señales no garantiza alineación fisiológica perfecta.

**48 registros corresponden a 47 sujetos publicados.** El directorio identifica
201/202 como extractos de un mismo varón. Esa relación explica la diferencia entre
los recuentos; no se ha encontrado otra relación compartida en la documentación
oficial consultada. `group_id=mitdb_subject_201_202` une ambos; los restantes usan
`mitdb_subject_<registro>`. Son identificadores operativos basados en la fuente,
no identidades clínicas reidentificadas ni verificadas independientemente.
No se agrupa por edad, sexo, medicación, grabador ni semejanza del ECG.

## Anotaciones y definición de episodio

Se leen exclusivamente las anotaciones `.atr` canónicas mediante `wfdb.rdann`.
El código **RHYTHM (`+`)** introduce el nuevo ritmo en `aux_note`, conforme a
[WFDB: estructuras de anotaciones](https://physionet.org/physiotools/wpg/wpg_30.htm)
y la [API oficial de WFDB Python](https://wfdb.readthedocs.io/en/latest/io.html).
Los significados españoles del informe traducen la tabla del directorio oficial;
se mantienen etiquetas como `(AFIB`, `(AFL`, `(BII`, `(PREX` o `(VT`, sin convertirlas
a clases AAMI ni agregar un paréntesis de cierre inexistente.

- Se elimina únicamente el relleno NUL terminal de `aux_note`; no se mezclan las
  variantes con y sin relleno como si fuesen clases diferentes.
- Un cambio en la muestra `a` y el siguiente en `b` delimitan `[a, b)`: `b` pertenece
  al nuevo ritmo. Repeticiones contiguas de la misma etiqueta se fusionan.
- Antes del primer RHYTHM se conserva `label=null`. En el resumen aparece
  `UNANNOTATED`, que **no es una clase de ritmo** ni se supone normal.
- El último estado continúa hasta `sig_len`, aunque la última anotación de latido
  sea anterior. Se comprueba la conservación exacta de muestras por registro.
- Un registro sin cambios RHYTHM quedaría completamente sin etiqueta. Una etiqueta
  no documentada se conserva y queda pendiente; cambios incompatibles simultáneos,
  códigos incoherentes o tiempos inválidos interrumpen la auditoría.
- Los episodios están recortados por los límites del extracto: no se afirma que
  sean episodios clínicos completos. No se descuentan intervalos ruidosos por el
  mero hecho de disponer de una etiqueta; calidad y ritmo son dimensiones distintas.

Las cuentas de símbolos de calidad `~`, comentarios y artefactos quedan por registro.
Los marcadores `[`, `!`, `]` relacionados con flutter/fibrilación ventricular no se
reinterpretan como nuevos estados del esquema RHYTHM. Este issue no introduce
un segundo esquema ni una máscara de calidad; su eventual uso exige protocolo.

## Resultados calculados

**Bloque generado** desde `ml/reports/mitbih_original_audit.json` mediante
`--update-doc`. No editar cifras a mano. El JSON contiene además los episodios por
registro, significados, duraciones por registro/grupo, concentración de los tres
mayores aportantes, diversidad efectiva por duración y fracción temporal en
episodios demasiado cortos. No se mantienen CSV paralelos.

<!-- BEGIN MITBIH AUDIT: GENERATED -->

Verificados **704 archivos** de la lista oficial; **705** en la extracción incluyendo SHA256SUMS.txt. Faltantes: 0; adicionales inesperados: 0; hashes incorrectos: 0.

**48 registros / 47 grupos**, 31,200,000 muestras por canal en total, 86666.666667 s (24.074074 h). 15 ritmos; 1291 eventos RHYTHM; 1291 episodios etiquetados. Tiempo sin etiqueta: **6.858333 s**.

| Ritmo | Duración (s) | Episodios | Media / mediana (s) | Registros / grupos | % tiempo | Máx. registro / sujeto (%) | Viabilidad preliminar |
|---|---:|---:|---:|---:|---:|---:|---|
| `(AB` | 88.289 | 3 | 29.430 / 13.583 | 1 / 1 | 0.1019 | 100.00 / 100.00 | insuficiente |
| `(AFIB` | 7956.419 | 107 | 74.359 / 15.233 | 8 / 7 | 9.1805 | 22.25 / 22.25 | candidato fuerte |
| `(AFL` | 785.181 | 45 | 17.448 / 5.800 | 3 / 3 | 0.9060 | 53.87 / 53.87 | candidato con reservas |
| `(B` | 2510.931 | 221 | 11.362 / 4.750 | 12 / 12 | 2.8972 | 33.12 / 33.12 | candidato con reservas |
| `(BII` | 699.803 | 5 | 139.961 / 135.103 | 1 / 1 | 0.8075 | 100.00 / 100.00 | insuficiente |
| `(IVR` | 146.389 | 4 | 36.597 / 15.064 | 2 / 2 | 0.1689 | 74.64 / 74.64 | insuficiente |
| `(N` | 63326.719 | 530 | 119.484 / 12.322 | 42 / 41 | 73.0693 | 2.85 / 3.08 | candidato fuerte |
| `(NOD` | 279.075 | 36 | 7.752 / 6.796 | 3 / 3 | 0.3220 | 80.64 / 80.64 | candidato con reservas |
| `(P` | 6611.828 | 60 | 110.197 / 16.918 | 4 / 4 | 7.6290 | 27.31 / 27.31 | candidato con reservas |
| `(PREX` | 740.606 | 103 | 7.190 / 3.728 | 1 / 1 | 0.8545 | 100.00 / 100.00 | insuficiente |
| `(SBR` | 1805.344 | 1 | 1805.344 / 1805.344 | 1 / 1 | 2.0831 | 100.00 / 100.00 | insuficiente |
| `(SVTA` | 210.514 | 26 | 8.097 / 2.354 | 7 / 7 | 0.2429 | 48.61 / 48.61 | candidato con reservas |
| `(T` | 1140.797 | 83 | 13.745 / 8.528 | 12 / 12 | 1.3163 | 34.84 / 34.84 | candidato con reservas |
| `(VFL` | 143.864 | 6 | 23.977 / 10.890 | 1 / 1 | 0.1660 | 100.00 / 100.00 | insuficiente |
| `(VT` | 214.050 | 61 | 3.509 / 1.781 | 13 / 13 | 0.2470 | 49.45 / 49.45 | insuficiente |
| `UNANNOTATED` | 6.858 | 47 | 0.146 / 0.086 | 47 / 46 | 0.0079 | 9.28 / 9.84 | pendiente de análisis |

Capacidad temporal ideal: **grupos con episodios suficientemente largos / máximo de ventanas puras sin solapamiento**. No se han generado ventanas.

| Ritmo | 5 s | 10 s | 30 s |
|---|---:|---:|---:|
| `(AB` | 1 / 16 | 1 / 7 | 1 / 2 |
| `(AFIB` | 7 / 1543 | 7 / 752 | 6 / 226 |
| `(AFL` | 3 / 139 | 3 / 60 | 3 / 14 |
| `(B` | 10 / 368 | 6 / 144 | 5 / 31 |
| `(BII` | 1 / 138 | 1 / 68 | 1 / 21 |
| `(IVR` | 2 / 27 | 2 / 12 | 1 / 3 |
| `(N` | 41 / 12415 | 41 / 6106 | 41 / 1938 |
| `(NOD` | 3 / 36 | 2 / 7 | 0 / 0 |
| `(P` | 4 / 1290 | 4 / 631 | 4 / 197 |
| `(PREX` | 1 / 97 | 1 / 36 | 1 / 6 |
| `(SBR` | 1 / 361 | 1 / 180 | 1 / 60 |
| `(SVTA` | 3 / 31 | 3 / 12 | 1 / 1 |
| `(T` | 10 / 185 | 7 / 72 | 3 / 12 |
| `(VFL` | 1 / 26 | 1 / 12 | 1 / 3 |
| `(VT` | 2 / 19 | 1 / 8 | 1 / 2 |

<!-- END MITBIH AUDIT: GENERATED -->

## Interpretación de viabilidad y limitaciones

La viabilidad es **preliminar**, respecto de tres particiones disjuntas por sujeto
y ventanas puras candidatas. No constituye una selección final de clases.

El requisito de tres sujetos tiene una razón estructural: con menos no puede
haber presencia independiente de clase en train, validation y test. El cribado
«fuerte» exige al menos seis sujetos con episodios de 30 s —posibilidad individual
de repartir dos por partición— y que ninguno aporte más de la mitad del tiempo.
Seis y 50 % son criterios operativos explícitos de diversidad y mayoría, **no
umbrales clínicos, cálculos de potencia ni garantías de precisión estadística**.
Conservar esta información permite discutir alternativas sin presentar la etiqueta
de viabilidad como una verdad universal. La factibilidad simultánea de todas las
clases sigue sin resolverse: cada paciente puede contribuir varios ritmos.

- `(N` y `(AFIB` son los candidatos más sólidos dentro del corpus bajo ese cribado.
  `(AFIB` aparece en ocho registros pero siete grupos; seis mantienen episodios de
  30 s. Siete pacientes siguen siendo pocos para generalización interpaciente.
- `(B` y `(T` tienen doce sujetos cada uno, pero las ventanas largas reducen su
  diversidad. `(AFL` y `(NOD` tienen solo tres y dependen especialmente de 222.
  `(NOD` pierde la posibilidad de tres particiones con ventanas puras de 10 s.
- `(P` cuenta con cuatro sujetos y exige estudiar el efecto de marcapasos y canal.
  No se debe confundir un atajo de adquisición con discriminación del ritmo.
- `(SVTA` tiene siete sujetos anotados, pero solo tres conservan episodios de 5 o
  10 s; a 30 s queda uno. `(VT` tiene trece sujetos anotados, pero a 5 s quedan
  únicamente 205 y 223. Su insuficiencia se refiere a estas ventanas y este split:
  no niega su utilidad para un estudio posterior de eventos breves con otro protocolo.
- `(AB`, `(BII`, `(PREX`, `(SBR` y `(VFL` proceden cada uno de un sujeto; `(IVR`, de dos.
  Miles de ventanas mediante solapamiento no resolverían esa falta de independencia.
  No se agrupan artificialmente como «otras arritmias» para ocultarla.

Las etiquetas combinan ritmo, patrones de ectopia, conducción y estimulación; no
forman por sí solas una taxonomía diagnóstica exhaustiva. Suprimir algunas clases
no convierte el resto de intervalos en negativos normales. No existe aquí prueba
de rendimiento ni transferencia válida automática a Kaggle o a la señal del dispositivo.

## Leakage y propuesta para Sprint 7

La unidad de independencia será **el grupo de sujeto**, establecido antes de
segmentar. Todas las ventanas, canales, episodios y transformaciones de un registro,
y todos los registros del mismo grupo, pertenecerán al mismo split. En particular,
201/202 nunca podrán separarse. No utilizar división aleatoria por ventana, índices
Kaggle ni un split por registro que olvide sujetos compartidos.

La auditoría ha inspeccionado metadata y distribución de ritmos de **todo el corpus**
antes de asignar el test. Debe declararse esa exposición: el test futuro no será
globalmente ciego respecto de esta exploración. Después de fijar el protocolo,
no se consultarán sus predicciones o métricas para tomar decisiones iterativas.

Propuesta de trabajo, todavía sin ejecutar:

1. **Clases y canal.** Revisar primero `(N`/`(AFIB` y estudiar las clases con reservas
   según el objetivo científico. Recalcular soporte después de cualquier restricción
   de canal, calidad o registros. Conservar explícitamente los intervalos excluidos
   y sus motivos; no convertir todos los ritmos restantes en una clase negativa.
2. **Ventanas.** Comparar conceptualmente 5 s (1.800 muestras/canal), 10 s (3.600) y
   30 s (10.800). Las cortas conservan más transiciones y episodios breves pero dan
   menos contexto; las largas aumentan contexto/coste y pueden eliminar clases o
   sujetos. El informe calcula solo cotas aritméticas por episodio: no extrae señal,
   no fija origen temporal y no garantiza esos tamaños en una rejilla global.
3. **Transiciones y pureza.** Considerar como referencia ventanas de un único ritmo
   anotado, excluyendo prefijos desconocidos y transiciones. Comparar después una
   etiqueta dominante con pureza preespecificada, calculada como tiempo del ritmo
   dominante / tiempo total de ventana. Una regla del 90 o 95 % sería una hipótesis
   a justificar en desarrollo, no una decisión de #86; podría absorber eventos breves.
   Contar lo descartado por clase/sujeto y contemplar incertidumbre en los límites.
4. **Solapamiento.** Empezar estudiando ausencia de solapamiento; añadirlo solo por
   una razón de desarrollo explícita. Aumenta correlación y tamaño, no pacientes.
   Validation/test necesitarán una política fija que evite inflar la evidencia con
   ventanas casi idénticas; no filtrar concatenando registros o atravesando splits.
5. **Partición.** Estudiar conjuntamente las restricciones de presencia de clase y
   sujetos. No prometer porcentajes fijos ni estratificación perfecta con clases
   de tres pacientes. Reservar test por grupos, usar train para ajuste y validation
   para selección/tuning; documentar semilla, listas de grupos y exclusiones. Evaluar
   si hace falta validación cruzada por grupos dentro de desarrollo ante soporte
   escaso. Congelar configuración antes de evaluar test una sola vez.
6. **Preprocesamiento y comparación.** Los parámetros aprendidos de imputación,
   escalado, balanceo y selección de características se ajustarán solo en train.
   Los clásicos usarán características de las ventanas; DL/Transformers, secuencias.
   Se compararán **pipelines completos**, manteniendo ventanas, etiquetas, grupos,
   split y protocolo comunes; las diferencias de representación quedarán explícitas.
7. **Modelos y métricas.** Reentrenar desde cero las doce referencias: Dummy,
   Logistic Regression, GaussianNB, Decision Tree, KNN, Random Forest, Linear SVM,
   Bagging, AdaBoost, Gradient Boosting, XGBoost y LightGBM. Ranking por macro-F1,
   Top 3 y tuning posterior; LightGBM no hereda la victoria del #85. Después,
   1D-CNN, RNN, LSTM, BiLSTM, TCN, TST y PatchTST bajo el mismo protocolo.
   Complementar macro-F1 con balanced accuracy, precision/recall/F1 por clase y
   matriz de confusión; accuracy y weighted F1 serán descriptivas. La incertidumbre
   debe respetar grupos, no tratar ventanas correlacionadas como sujetos nuevos.

## Ejecución, tests y trazabilidad

Se añade únicamente `wfdb==4.3.1` a las dependencias directas: evita un parser binario
propio y permite verificar `.dat/.hea/.atr` con la biblioteca del proyecto WFDB.
La instalación restringida por `requirements.txt` no cambió ninguna distribución
preexistente, incluidas las versiones científicas del #85. El informe registra
Python, WFDB, NumPy y pandas, más SHA-256 del script y del manifiesto.

Desde la raíz del repositorio, con la extracción oficial disponible:

```bash
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python ml/src/data/audit_mitbih_original.py --update-doc
.venv/bin/python -m pip check
.venv/bin/python -m unittest discover -s ml/tests -p 'test_*.py' -v
git diff --check
git status --short
git diff --stat
git check-ignore -v ml/data/raw/mitbih_original/1.0.0/100.dat \
  ml/data/raw/mitbih_original/1.0.0/100.hea \
  ml/data/raw/mitbih_original/1.0.0/100.atr \
  ml/reports/mitbih_original_audit.json
git ls-files ml/data/raw/
```

El script no necesita red durante la auditoría. Para un clon nuevo, descargar la
distribución completa enlazada en PhysioNet y extraer su contenido en la ruta del
manifiesto. No regenerar hashes para admitir archivos distintos. Un cambio legítimo
de distribución requiere revisar conscientemente la identidad fijada.

El JSON no incorpora hora de ejecución, rutas personales ni duraciones de cómputo;
con los mismos datos, código y entorno se reproduce byte a byte:

```bash
.venv/bin/python ml/src/data/audit_mitbih_original.py --output /tmp/mitbih-audit-repeat.json
cmp ml/reports/mitbih_original_audit.json /tmp/mitbih-audit-repeat.json
```

Se añaden nueve tests sintéticos al archivo existente
`ml/tests/test_reproducibility_artifacts.py`: cohorte canónica, integridad completa,
anclaje contra hashes sustituidos, 201/202, semántica RHYTHM/NUL/límites, ausencia
de etiquetas, anotaciones ambiguas, etiquetas desconocidas y capacidad temporal
sin cruzar episodios ni inflar sujetos. No requieren la descarga MIT-BIH.
La auditoría completa constituye además la comprobación de integración local.

Verificación ejecutada el 2026-09-08: **30 tests correctos** (21 anteriores y nueve
nuevos), `pip check` sin dependencias rotas, segunda auditoría idéntica byte a byte
mediante `cmp`, tabla documental idéntica al resultado del script y
`git diff --check` sin errores. Se verificaron otra vez los 705 hashes del inventario
anterior al movimiento, los dos hashes de código congelado del #85 y la ausencia de
cambios en sus notebooks, configuración, manifiesto y particiones. Las 114
distribuciones preexistentes conservan sus versiones.

El entorno restringido emitió avisos sobre la caché de pip y la carpeta de
configuración de Matplotlib no escribibles; Matplotlib utilizó una caché temporal
en `/tmp`. No fueron fallos de auditoría ni de tests. No se ocultaron warnings.
El grafo de revisión no tenía cobertura de estas funciones, por lo que se revisaron
directamente código, diferencias e invariantes; su resultado vacío no se toma como
prueba de corrección.

Las reglas actuales de `.gitignore` ya cubren RAW y `ml/reports/`; no se añaden reglas
globales de extensiones. Solo `.gitkeep` está versionado bajo RAW. La revisión del
#85 comprueba hashes del código congelado y ausencia de cambios en sus artefactos;
no reabre el test ni repite experimentos de entrenamiento.

## Responsabilidades y simplificación

Se crean tres archivos versionables: script (cálculo), manifiesto (identidad) y este
documento (método, interpretación y tabla generada). El cuarto producto es un único
informe JSON **local e ignorado**, con todos los resultados derivados. Se amplía el
archivo de tests existente, se fija WFDB en requirements y se añade un enlace al
índice documental existente.

No se crean notebook 09, CSV por estadística, módulos auxiliares, READMEs adicionales,
figuras decorativas, backups RAW, carpetas processed/splits vacías ni configuraciones
de modelos. No se han generado ventanas, features, particiones, predicciones ni
entrenamientos experimentales. La tabla de este documento es una vista generada del
JSON; su interpretación cualitativa requiere revisión si cambian los datos o el método.
El trabajo queda para revisión manual sin commit, push, merge ni cierre del issue.
