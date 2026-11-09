# E5-B · cierre científico, visor archivado y demostración

## Decisión de esta entrega

**E5 investigada y demostración archivada disponible; integración operativa del
nuevo ensemble no acreditada.** Se conserva V3. Ninguna de las doce combinaciones
cumple el criterio prospectivo. La mejor Macro-F1 observada entre ellas es
0,814774507 (A uniforme), frente a 0,922407060 de V3, con 52 FN frente a 11.
No se ajustaron las reglas después de observar este resultado.

La comparación comprende A (V3 + C2/42), B (siete familias), C plano (trece
checkpoints) y C jerárquico (las mismas trece hojas agrupadas en siete familias).
Cada estructura compara pesos uniformes, proporcionales a Macro-F1 y elegidos
mediante rejilla finita. V3 es un bloque atómico en A/B; C utiliza sus tres C1
como hojas y no añade V3 como un cuarto voto.

Los [resultados completos](e5b_resultados_combinacion.md) conservan matrices,
Macro-F1, sensibilidad, especificidad, precisión AFIB, cobertura, errores y
resultados de los ocho participantes. La [comparación de ponderaciones](e5b_comparacion_ponderaciones.md)
expone pesos y sensibilidad. El [contrato del visor](../architecture/comite_expertos_archivo.md)
describe identidad, API, conservación de sesiones y estados de indisponibilidad.

El [cierre de integridad posterior](e5b_cierre_integridad.md) añade separación
exacta de participantes, anclaje del archivo, lectura en worker, auditoría de
todas las decisiones y distinción entre votos descriptivos y pesos efectivos.
Sus recibos y pruebas están separados de la campaña original; no sustituyen
sus resultados ni repiten el estudio científico.

## Qué se ha ejecutado

Una única campaña con scores históricos de 1.154 soportes MIT-BIH MLII de diez
segundos, rejilla histórica 10/10: 1.019 N y 135 AFIB. Dos repeticiones separan
participantes de ajuste y evaluación. Seis exclusiones de participantes N del
ajuste completan la sensibilidad; las dos exclusiones del único participante
AFIB quedan no estimables, sin ajustes. Otras ocho exclusiones de evaluación
se calculan sobre las decisiones ya guardadas, sin nuevos ajustes.

El protocolo se congeló después de pruebas artificiales. El diario SQLite
reserva cada trabajo antes de ejecutarlo. Se consumieron exactamente **112
calibradores, 32 vectores proporcionales y 2.080 evaluaciones de candidatos**.
Los 2.224 trabajos terminaron. Se reutilizan los calibradores entre estructuras.
No se ejecutó ninguna inferencia de modelos base, entrenamiento de redes,
extracción RF, campaña 10/5, atribución ni adquisición física.

El auditor independiente reconstruyó **72.702 decisiones de evaluación** en
126 evaluaciones principales, controles y sensibilidades; también comprobó
cada candidato de ajuste, 47 fuentes y los enlaces con el diario. No importa
las funciones matemáticas del runner ni vuelve a ajustar calibradores.

Los tiempos medidos suman 0,400481 s para las operaciones de calibración y
17,272899 s para las operaciones de ponderación. Son tiempos por trabajo con
`perf_counter`, no latencia del ECG ni tiempo total de carga, persistencia y
servicio. La latencia de inferencia base no se midió en E5-B. El límite prospectivo
fue CPU, cuatro hilos, 30 minutos y 2 GiB RSS, comprobado antes de nuevos trabajos.
No se conserva una medida de pico RSS del proceso para presentarla como resultado.

## Fuentes y capacidades

| Elemento | Estado |
| --- | --- |
| V3 operativo, Directo y Replay | Conservado; mismas rutas, pesos, umbral y perfiles |
| Nuevo comité para clasificar ECG en directo | No habilitado: rechazo científico |
| Revisión archivada del comité | Implementada; 24 configuraciones/repeticiones y 13.848 decisiones guardadas |
| Soportes del archivo | MIT-BIH MLII/mV, validación histórica, 10/10 |
| ADC, 10/5, 7/5 y 5/5 en el nuevo comité | No acreditados; el visor no ejecuta estos perfiles |
| RF-G2 | Condicionado: etiquetas históricas sin scores acreditados; no incorporado |
| BiLSTM, Andreotti, clasificadores N/S/V/F/Q | Excluidos según inventario E5-A; no se convierten en expertos N/AFIB |
| Atribución al ECG / revisión de Carlos | No calculada / pendiente; E6 no ejecutada |

Los trece checkpoints admitidos son C1/42–44, C2/42–44, FCN/42–44, TCN, TST,
SVM-RBF y LightGBM. Se verificaron procedencia, identidad, preparación y scores
archivados; esto no certifica su recarga conjunta ni una nueva inferencia en vivo.
La extracción RF (techo 1.162 llamadas) y la extensión completa 10/5 (20.252)
continúan fuera de la autorización consumida.

## Abrir la demostración en la aplicación

El archivo local verificado está en:

```text
private/e5b-comite-expertos/revision-20261109-01/web/index.json
```

Desde la raíz del repositorio, inicia el backend con esa variable. Si ya tienes
un backend en el mismo puerto, detenlo en su terminal antes de reiniciarlo:

```bash
ECG_E5B_ARCHIVE_INDEX=private/e5b-comite-expertos/revision-20261109-01/web/index.json ECG_MQTT_DISABLED=true npm --prefix backend start
```

En otra terminal:

```bash
npm --prefix frontend run dev
```

La opción `ECG_MQTT_DISABLED=true` permite revisar el archivo sin conectar MQTT.
El visor no necesita cargar pesos. Un clon sin esta carpeta abre la aplicación
y muestra «Revisión archivada no disponible» al consultar el comité, sin
sustituir resultados por un simulador. Las dependencias/artefactos habituales de
V3 siguen siendo necesarios para su propio análisis, como antes de esta entrega.

1. Abre la aplicación y **Análisis de ritmo → Comité de expertos · archivo**.
2. Selecciona conjunto y ponderación; elige la repetición en **Configuración y
   repetición**. No se inicia análisis ni se abre un registro por esta acción.
3. Usa **Registro**, **Caso**, **Desde** y **Hasta** para localizar un soporte.
4. Pulsa su fila para consultar decisión, referencia separada, votos, masas de
   pesos, scores, contribuciones y procedencia del ajuste.
5. En C jerárquico, abre **3 miembros** para distinguir hojas de familias.
6. Abre **Valores completos y trazabilidad** para ver cifras sin redondear,
   hashes, parámetros y reglas. Escape cierra el diálogo y devuelve el foco.
   Con poca altura o zoom, desplázate dentro del diálogo; las tablas se pueden
   desplazar horizontalmente con teclado.

Casos reales reproducibles del archivo (no son promesas de una ejecución nueva):

| Configuración | Registro / intervalo (s) | Referencia → resultado | Qué ilustra |
| --- | --- | --- | --- |
| A · uniforme · P_to_Q | 116 / 10–20 | N → N | Acierto con unanimidad N |
| A · uniforme · P_to_Q | 217 / 810–820 | AFIB → AFIB | Acierto con unanimidad AFIB |
| A · uniforme · P_to_Q | 116 / 50–60 | N → AFIB | Falso positivo; empate de votos, score 0,5065013293 |
| A · uniforme · Q_to_P | 203 / 110–120 | AFIB → N | Falso negativo con unanimidad N; el acuerdo no asegura acierto |
| C jerárquico · conjunta · P_to_Q | 116 / 530–540 | N → AFIB | Mayoría de familias N, decisión AFIB; score 0,5307579955 |
| C jerárquico · conjunta · P_to_Q | 217 / 1060–1070 | AFIB → N | Falso negativo del comité jerárquico |

Para inspeccionar V3, cierra el archivo y utiliza su recorrido habitual:
**Replay → MIT-BIH → Elegir registro → Demostraciones**, abre un tramo y comienza
manualmente el análisis cuando V3 esté preparada. E5-B no ha repetido inferencias
entrenadas de ese recorrido: su conservación se comprobó mediante revisión del
diff y regresiones artificiales de identidad, perfiles, sesiones y EOF. No
confundas la señal abierta detrás del diálogo con el soporte archivado: el visor
identifica este último por registro, reloj e intervalo, y no dibuja un ECG ajeno.

## Material para memoria y presentación

```text
artifacts/tfg/e5b_comite_expertos/revision-20261109-01/informe_e5b.html
artifacts/tfg/e5b_comite_expertos/revision-20261109-01/01_macro_f1.svg
artifacts/tfg/e5b_comite_expertos/revision-20261109-01/01_macro_f1.png
artifacts/tfg/e5b_comite_expertos/revision-20261109-01/02_matrices_confusion.svg
artifacts/tfg/e5b_comite_expertos/revision-20261109-01/02_matrices_confusion.png
```

Son once figuras en ambos formatos: Macro-F1, matrices, FP/FN, sensibilidad/
especificidad/PPV, controles individuales, complementariedad, pesos, errores
por participante, plano frente a jerárquico, estabilidad y coste offline.
El informe HTML incluye enlaces locales y recibo de hashes. Ninguna figura,
captura, archivo de scores o checkpoint se incorpora a Git.

Las evidencias científicas originales están en
`private/e5b-comite-expertos/revision-20261109-01/`: manifiesto, cohorte,
calibradores, rejilla, evaluaciones, resumen, diario, auditoría y sellos.
Los logs de intentos fallidos se conservan junto a las comprobaciones finales;
no se reescriben para convertir un intento en éxito.

## Límites de interpretación

La arquitectura y el umbral de los modelos base ya utilizaron validación durante
su desarrollo. La separación P/Q de E5-B evita mezclar participantes dentro del
ajuste nuevo, pero no convierte esa validación histórica en test independiente.
Solo hay dos participantes AFIB: 203 aporta 126 soportes y 217 aporta nueve.
Cambian mucho la composición de clases y la dificultad entre bloques. No cabe
atribuir todo el deterioro exclusivamente a los pesos: también cambian la
transformación, el corte y la población de ajuste. Se conservan 25 calibradores
con pendiente negativa, sin ocultar las inversiones de orientación.

No hay prueba de superioridad poblacional, duración óptima, rendimiento clínico
ni seguridad en emergencias. Los soportes filtrados tampoco permiten medir
latencias clínicas o episodios completos. Un peso no es la probabilidad de que
un modelo tenga razón; una contribución aritmética no es atribución fisiológica.
La referencia solo se utiliza para ajuste/evaluación autorizados y para revisar
aciertos/errores, nunca en la función que combina los scores de una decisión.

E5-A, E4 y sus evidencias permanecen conservados. La rama depende del commit
E5-A `bd2faf43b0a6fa094136bc1afe5bd5bacc7ec728`; `develop` local apunta a
`715c0a0781f67caaf4ad614fe5709dc511dec96a`. No pudo comprobarse el remoto por
falta de autenticación. La integración debe comprobar esa dependencia antes de
publicar. No se ha hecho push, PR, merge, amend ni rebase.

## Comprobaciones de la entrega original

La verificación original ejecutó **1.360 pruebas distintas**: 230 Python
(96 de E5-A y 134 de E5-B), 739 frontend en sus 36 archivos y 391 backend.
El recuento utiliza los casos reales de cada archivo; no añade de nuevo los
subconjuntos del comité ni los reintentos. Lint y build frontend pasan.

El primer intento global encontró restricciones del sandbox para puertos y
subprocesos de pruebas backend; los mismos casos pasaron al ejecutarlos fuera
de esa restricción. La incorporación de `lazy`/`Suspense` requirió adaptar dos
arneses artificiales de App. Se añadió una regresión que verifica que abrir y
cerrar el comité conserva Replay, la fuente, la petición pendiente y la sesión.
Las comprobaciones finales citadas corresponden al código ya corregido.
Tras ampliar la fila de miembros de las familias, se repitieron las 14 pruebas
del visor, lint, build y la revisión visual; los demás resultados se reutilizan
de esta misma entrega con los archivos sin cambios. Esas 14 pruebas ya forman
parte de las 739 y no se suman de nuevo.

El navegador comprobó el componente y el router productivos aislados con el
archivo real, en temas claro/oscuro, 1366×768, 1920×1080 y 390×844, además de
zoom nativo 200 %, navegación por teclado, foco y Escape. Se conservaron casos
FP/FN, jerarquía y discrepancias entre votos y decisión. No es una ejecución
completa del residente V3 ni una adquisición física. Las regresiones de App
complementan esa comprobación visual con estados artificiales del sistema.
También se comprobó el servidor habitual con configuración aislada y el archivo
real: cuatro lecturas HTTP (salud, catálogo, lista y detalle) correctas, sin
llamar a endpoints de modelos ni conectar MQTT. Este smoke no se añade al total
de pruebas unitarias. La última revisión visual conserva 16 comprobaciones y
15 capturas; las tablas de miembros aprovechan todo el ancho del diálogo.

El informe estático también se revisó en escritorio y móvil, con sus enlaces
locales. Las capturas del informe se guardan en
`private/e5b-comite-expertos/revision-20261109-01/static-browser-review2/` y las
del diálogo en `private/e5b-comite-expertos/ui-verification-20261109/`.
Los recibos de esas carpetas distinguen cada intento, sus dimensiones y el
archivo utilizado. Los SHA del cierre permiten reutilizar resultados de pruebas
solo mientras los archivos implicados permanezcan idénticos.

El recuento y las mediciones vigentes del cierre posterior se documentan en
[Integridad y cierre técnico](e5b_cierre_integridad.md), junto a los límites de
confianza de los hashes, las incidencias conservadas y las nuevas regresiones.
Las 1.360 pruebas anteriores son un registro histórico, no se suman otra vez
a las suites del cierre.
