# E4-C1 · Cierre de recuperación y paquete de revisión

Fecha: 05/11/2026. Rama `experiment/contextos-multiescala-e4c`, base E4-B `1f13488b1c78d4a25aa4728831827fb34dd92798`. Este cierre no repite el piloto ni cambia la aplicación. La publicación de E4-B permanece pendiente. Sin staging, commit ni operaciones remotas.

## Revisiones y fuentes preservadas

Los doce archivos de la entrega original permanecen idénticos. El inventario previo del cierre, con rutas relativas, bytes y SHA-256, está en `private/e4c1-cierre-revision/preservation/original-inventory.json`. Conserva 53 fuentes/evidencias originales, snapshots de los doce archivos y una copia exacta del SQLite cerrado. Los nueve módulos/tests que generaron el piloto conservan las identidades del protocolo; ningún auxiliar posterior se presenta como código ejecutado en aquella campaña.

- Protocolo ejecutable: `private/e4c1-longitudes/protocol.json`, SHA-256 `d820d5defaa316baf23db2e30d2e661704d2b76ef9164b8a775810b1f90a752d`.
- SQLite original: `private/e4c1-longitudes/ledger.sqlite3`, SHA-256 `e6d9c33454a35c4ad65ae522ebd9c2e7ee1db0cf0de7e81e2736388dd2b0c805`.
- Summary original: `private/e4c1-longitudes/analysis/summary.json`, SHA-256 `00f3d6cbbc5bdc5034ec5aaf2cae1261dc2fad32adbd6f118b8dabfde0471513`.

Los nuevos archivos públicos son `e4c1_recovery.py`, `e4c1_presentation.py`, sus dos archivos de pruebas y esta nota. Los auxiliares no importan pesos ni son dependencias de la aplicación operativa.

## Fallo reproducido y recuperación posterior

El código original confirma el defecto: `execute_prepared` guarda el resultado durable con `reused=False`; una reserva ya completa devuelve una copia con `reused=True`; el runner puede publicarla en JSONL y el siguiente `validate_cached_rows` la rechaza con `e4c1_cached_result_changed`.

La reproducción ordenada usa un SQLite temporal, tres callbacks artificiales con scores/logits coherentes y ninguna red entrenada. Simula ausencia de publicación tras el commit, recupera sin nuevos callbacks, publica la copia histórica y reproduce el rechazo. Dos exportaciones posteriores pasan el **validador original**, tienen los mismos bytes y mantienen una operación/tres miembros, sin nuevas reservas ni llamadas. Script y recibo: `private/e4c1-cierre-revision/recovery/reproduce_artificial.py` y `artificial-reproduction.json`.

`rhythm.e4c1_recovery`, revisión `e4c1_readonly_recovery/1.0.0`, es una ruta posterior de **reconciliación/exportación de operaciones ya COMPLETED**. Exige hashes preservados de protocolo y SQLite cerrado, consulta en solo lectura y verifica soportes, identidades, checkpoints, preparación, miembros, logits/scores, media, umbral y clase. Exporta los campos científicos durables exactos con `reused=False`; la procedencia de caché va en otro recibo. Solo normaliza el bit histórico conocido de una fila que coincide íntegramente con el resto del resultado durable; no relaja las otras comparaciones.

Los tiempos de inferencia/operación durables se conservan. Los tiempos exteriores no durables que no sobrevivieron quedan `null`, con listado de ausentes. Los ya publicados se conservan bajo la huella del JSONL de entrada, sin atribuirles autenticación por SQLite. El tiempo de recuperación se registra aparte. Se rechazan manipulación, duplicados, protocolo distinto, exceso de presupuesto, RESERVED y FAILED. Una línea JSONL truncada o inválida provoca rechazo; no se descarta silenciosamente. Trabajo nunca intentado se lista y no se ejecuta.

El runner histórico sigue preservado con su defecto; **no es el comando de recuperación corregida**. Este auxiliar no continúa trabajos ausentes ni carga miembros. Ejemplo portable desde la raíz, usando un destino que todavía no exista:

```bash
PYTHONPATH=ml/src python -m rhythm.e4c1_recovery \
  --protocol private/e4c1-longitudes/protocol.json \
  --freeze-receipt private/e4c1-longitudes/freeze-receipt.json \
  --ledger private/e4c1-longitudes/ledger.sqlite3 \
  --results private/e4c1-longitudes/results.jsonl \
  --expected-protocol-sha256 d820d5defaa316baf23db2e30d2e661704d2b76ef9164b8a775810b1f90a752d \
  --expected-ledger-sha256 e6d9c33454a35c4ad65ae522ebd9c2e7ee1db0cf0de7e81e2736388dd2b0c805 \
  --output-directory recovery-replica
```

La ejecución nueva sobre los archivos reales, en `recovery-real-readonly/`, exportó las 254 filas con contenido estructural idéntico, sin normalizaciones ni publicaciones ausentes, cero reservas y cero forwards. Log y comando exacto: `recovery-real-readonly.log` y `recovery-real-verification.json`, dentro del directorio privado del cierre.

## Contraste nuevo de la campaña terminada

La auditoría independiente usa solo la biblioteca estándar y los JSON/JSONL/SQLite existentes. Reconstruye referencias desde los episodios guardados en el protocolo y matrices desde las filas, sin leer el Markdown ni reabrir RAW/ATR/CSV. Comprueba:

- 254 operaciones = 8 paridades + 240 MIT-BIH + 6 ADC, 762 miembros y 1270 eventos. Todo COMPLETED, cero fallos, pendientes, repeticiones o reutilizaciones.
- Cuatro pares de paridad exacta en operaciones 1–8, antes del primer soporte corto, operación 9: procedencia RAW guardada, soporte, tensor SHA, miembros, logits, scores y clase.
- Semillas 42/43/44, checkpoints, preparación por longitud, `tau=0.21533401574318606`, `math.fsum/3` y decisión estricta `>`.
- Coherencia de filas y miembros entre SQLite, JSONL, manifiesto y summary; 80 instantes/240 soportes; cohorte común 62 = 51 N + 11 AFIB y cohortes puras 69/67/62, por anotaciones.
- Siete instantes discordantes, cinco decisiones FN en tres instantes AFIB distintos y 42 soportes excluidos del binario entre las tres longitudes, con listas completas.

**El defecto de recuperación no afectó a esta campaña según sus recibos disponibles:** no hay eventos `result_reused`, todas las filas originales mantienen `reused=False` y sus campos científicos coinciden con el SQLite durable.

Comando exacto de auditoría local ejecutado:

```bash
python3 private/e4c1-cierre-revision/audit/audit_saved_campaign.py \
  --root . --output private/e4c1-cierre-revision/audit/saved-campaign-verified \
  --verify-local-bytes
```

Esa comprobación contrastó los 342 archivos protegidos y los tres checkpoints contra sus hashes locales. No incorpora sus bytes privados al paquete. Para contrastar únicamente evidencias guardadas en el ZIP, omitir `--verify-local-bytes` y elegir otra salida nueva: el recibo marcará explícitamente que no comprobó los pesos ni todos los archivos protegidos ausentes.

Los sellos temporales y secuencias SQLite son coherentes, pero provienen de reloj/archivos locales; no hay acreditación temporal externa. Un hash no prueba cuándo se ejecutó algo. La paridad de este cierre contrasta identidades RAW y resultados persistidos; no vuelve a generar tensores desde amplitudes ECG.

## Análisis y acabado público reproducibles

Se volvió a ejecutar el analizador congelado sobre el manifiesto y los resultados ya guardados, en `private/e4c1-cierre-revision/recalculated/`. El summary nuevo es **idéntico byte a byte** al original. Comando exacto, salida y hashes: `recalculated/recalculation-receipt.json`. No se cambian decisiones, cohortes, exclusiones ni orden de ejemplos.

```bash
MPLCONFIGDIR=/tmp/e4c1-cierre-mplconfig PYTHONPATH=ml/src .venv/bin/python \
  -m rhythm.e4c1_analysis \
  --manifest private/e4c1-longitudes/analysis/pilot-manifest.json \
  --results private/e4c1-longitudes/analysis/pilot-results.jsonl \
  --output private/e4c1-cierre-revision/recalculated/analysis \
  --figures private/e4c1-cierre-revision/recalculated/figures
```

La figura final anterior, sus dos renders originales y el script/recibo privados se conservan. El auxiliar público nuevo `rhythm.e4c1_presentation` reproduce el acabado final de la matriz en una carpeta nueva: nota de cohorte en y=0,075, sin modificar el generador científico congelado ni ajustes globales de Matplotlib. Fija por SHA el summary de entrada y conserva recuentos, porcentajes, textos, referencias y huellas/orden de soportes y ejemplos.

```bash
PYTHONPATH=ml/src MPLCONFIGDIR=/tmp/e4c1-cierre-mpl python \
  -m rhythm.e4c1_presentation \
  --summary private/e4c1-longitudes/analysis/summary.json \
  --expected-summary-sha256 00f3d6cbbc5bdc5034ec5aaf2cae1261dc2fad32adbd6f118b8dabfde0471513 \
  --output presentation-replica
```

El derivado real de este cierre está en `private/e4c1-cierre-revision/presentation/`. Sus 71 textos SVG coinciden en orden con la matriz final anterior; el PNG coincide por SHA en este entorno y se inspeccionó visualmente sin solapamientos. No se promete igualdad binaria entre versiones, fuentes o identificadores internos de SVG. No se distribuyen archivos de tipografía.

## Pruebas, condiciones e inventario

**127 pruebas distintas correctas:** las 89 originales, 28 nuevas de recuperación y 10 nuevas de presentación, sin sumar las específicas otra vez. Ejecución conjunta nueva, 5,272 s; log `private/e4c1-cierre-revision/final-tests.log`, condiciones/hashes en `final-tests-receipt.json`.

```bash
PYTHONPATH=ml/src:ml/tests OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 \
OPENBLAS_NUM_THREADS=1 MPLCONFIGDIR=/tmp/e4c1-cierre-final-tests-mpl \
.venv-ritmos/bin/python -m unittest discover -s ml/tests -p 'test_e4c1_*.py' -v
```

Python 3.12.3, NumPy 2.4.4, SciPy 1.17.1, WFDB 4.3.1, Torch 2.10.0+cu128 en CPU y Matplotlib 3.10.9; cuatro hilos intraoperación, uno interop en las pruebas de redes y fixtures temporales. Las pruebas usan señales artificiales, callbacks o redes recién inicializadas/checkpoints temporales; **cero forwards con pesos entrenados**. Los entornos/paquetes instalados no se incluyen.

Además, las 89 originales pasaron en una copia aislada con 31 dependencias reales —30 Python y el contrato JSON—, sin adaptadores. Se conserva el intento inicial fallido que omitió `shared/v3TemporalPolicies.json`; no se presenta como prueba correcta. El manifiesto transitivo incluye `mitbih_library.py`, `data.audit_mitbih_original` y los helpers reales de `test_own_temporal_e4b.py`, `test_own_worker_v2.py` y `test_own_decision_v2.py`. También se probó la auditoría portable sin pesos ni ECG. El ZIP conserva logs, condiciones e inventarios con rutas originales, bytes y SHA-256.

El paquete único `e4c1-review.zip` se prepara fuera del árbol Git. Su inventario y SHA-256 externo identifican la entrega completa; el inventario interno cubre sus contenidos sin autorreferencia imposible del propio checksum. Excluye pesos, ECG RAW/DAT/CSV, credenciales, `.env`, permisos nominativos, entornos, paquetes instalados y fuentes tipográficas. El código histórico incluido se limita al cierre de dependencias de las pruebas. Las evidencias privadas se entregan para revisión local, no como nuevas fuentes públicas.

## Conclusión y límites conservados

En los 62 instantes pareados, 7 s acertó 10/11 AFIB y 5/10 s acertaron 9/11, con macro-F1 0,9713 frente a 0,9404. Todas las longitudes conservan falsos negativos. Son pesos entrenados con 10 s, una muestra seleccionada de validación reutilizada y AFIB en solo dos participantes. **No establece duración óptima, detección más temprana, eficacia clínica ni funcionamiento independiente del dispositivo.** Los tiempos de cómputo medidos se mantienen separados de la latencia de detección, que este muestreo disperso no mide.

Los nueve entrenamientos por longitud siguen únicamente propuestos. No se abre test ni Andreotti; no se cambia IA operativa, pesos, media, umbral, FC/R-R, biblioteca, demos E2 o cadencia. Este cierre deja únicamente código auxiliar, pruebas, documentación y un paquete de evidencias existentes para revisión.
