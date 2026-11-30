# E4-A · Continuación técnica conservando la campaña original

Fecha: 04/11/2026. Esta enmienda se escribe después de una interrupción técnica
y **antes de ejecutar los soportes pendientes**. No reemplaza el
[protocolo previo](e4_cadencia_protocolo.md), su selección, métricas ni criterios.

El manifiesto original permanece intacto, SHA-256
`b46926d0edbe7d1d2121b6f4c2878bb0d26cffcf4d868c6396dfd32b55f21550`.
Se conserva una copia íntegra de su diario, salidas, repeticiones y logs en
`private/e4-cadencia-afib/attempt-01-preserved/`, con inventario SHA-256.

## Incidencia y alcance conocido

La primera ejecución terminó con 3339 ventanas únicas intentadas: 3337 completas
y dos no disponibles; además, 12 repeticiones técnicas completas. Se reservaron
3351 operaciones y 10049 invocaciones de miembros: 3350 de la semilla 42, 3350 de
43 y 3349 de 44, todas esas invocaciones registradas completas.

Las ventanas no disponibles pertenecen al registro 116:

- `[1087,1097)` s: dos miembros completos; el tercero no se reservó. Sin resultado de ensemble.
- `[1542,1552)` s: operación reservada, cero miembros; falló también la escritura del estado terminal.

El conector SQLite original usaba `timeout=0`. Una consulta de supervisión en
lectura puede retener un bloqueo durante el COMMIT del escritor y provocar
`SQLITE_BUSY`. El mecanismo se reproduce con un fixture artificial, sin modelos.
Es compatible con los fallos conservados; **no se puede acreditar la excepción
original exacta**, porque el ejecutor la normalizó a `e4_operation_failed`.
La segunda incidencia produjo la parada segura prevista al no poder cerrar el
diario. No hay indicios de cambio de pesos, selección o preparación.

## Continuación explícita y presupuesto acumulado

`scripts/e4_reanudar.py freeze` fija un segundo manifiesto con hashes de esta
enmienda, el coordinador y sus pruebas, ligado al manifiesto original y a la
evidencia preservada. No hay nuevos forwards entre la interrupción y esa firma.

El coordinador adicional adapta únicamente el conector SQLite del módulo
experimental para esperar hasta 5 s por bloqueos. Reutiliza las transacciones,
guardas de fuente/STOP, paridad y contabilidad originales. No modifica los
timeouts de cliente (8 s), RPC (30 s), la cola ni código productivo. La supervisión
del proceso activo utiliza logs de texto; no consulta su SQLite en marcha.

Tras verificar que el proceso anterior terminó, los hashes originales y los
contadores, se finaliza **solo** la operación huérfana documentada de cero miembros
como fallida, añadiendo un evento de auditoría. Se preserva su fila previa en la
copia íntegra del diario. No se borran reservas, resultados o contadores.

Se omiten los 3339 soportes ya intentados, incluidos ambos fallos. Quedan 11228
ventanas únicas y 36 repeticiones del calendario original: 11264 operaciones.
No se reintenta ninguna ventana fallida. Si todas las pendientes terminan, los
totales serán 14615 operaciones reservadas y 43841 miembros, cuatro menos que el
plan sin fallos. Los techos siguen siendo 18000/54000 y 300 repeticiones.

Los fallos se mantienen como **no disponible**, nunca N. Afectan a la cobertura
de la política de 1 s y, en `[1542,1552)`, también de 2 s. Se contabilizan en la
evaluación, sin crear tolerancias posteriores para favorecer esas políticas.

## Interpretación de tiempos y recursos

Se conservan los tiempos instrumentados de cada operación, incluidas las
fallidas, y su fase de ejecución. Las dos cargas del residente se presentan por
separado. La simulación usa los costes correspondientes a cada ventana y las
salidas no disponibles conservadas; no reproduce una sesión web continua real.

El tiempo activo acumulado suma las duraciones medidas de ambos procesos;
la pausa de diagnóstico y reparación se informa aparte. No se registraron el
CPU global ni el pico RSS del primer proceso antes de terminar: no se reconstruyen
como si se hubieran medido. Se conserva una observación de RSS de 739136 KiB,
que **no es un pico**. CPU y pico RSS mediante `getrusage` del segundo proceso
se etiquetan como propios de la continuación, también en las figuras.

La interrupción y la corrección de infraestructura limitan la comparación
estricta de costes entre fases. No afectan a los pesos ni permiten eliminar los
fallos. El informe final distinguirá resultados científicos, cobertura y esta
incidencia de ejecución. Una recomendación favorable sigue exigiendo la regla
conservadora congelada originalmente.

## Comandos de continuación

```bash
PYTHONDONTWRITEBYTECODE=1 .venv-ritmos/bin/python -B -m unittest discover -s ml/tests -p test_e4_recovery.py -v
.venv-ritmos/bin/python -B scripts/e4_reanudar.py freeze
.venv-ritmos/bin/python -B scripts/e4_reanudar.py run
# Tras comprobar independientemente hashes, salidas y diario:
.venv-ritmos/bin/python -B scripts/e4_reanudar.py report
```

La continuación rechaza una segunda ejecución. Ninguno de estos comandos
reinicia la campaña ni autoriza otra selección. No hay cambios en la aplicación,
FC/R-R, demostraciones E2, pesos, umbral o política 10/10.
