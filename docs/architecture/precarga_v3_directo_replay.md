# E1: preparación de V3 en Directo y Replay

Entrega del 03/11/2026, rama `feat/precarga-v3-directo-replay`, desde
`develop` local `105c39b` (planificación posterior al merge `ef521a4`).
El [plan de tutoría](../sprint/plan_post_tutoria_2026-11-03.md) permanece como
referencia de las entregas siguientes.

## Alcance

La aplicación selecciona inicialmente el modelo operativo V3 y solicita su
preparación. Servicio disponible, modelo preparado, compatibilidad de la fuente
y sesión de análisis son estados distintos. El usuario conserva el inicio y
la parada explícitos del análisis.

La entrega conserva los tres miembros C1, los pesos, la preparación de señal,
el umbral, la media del ensemble, las ventanas de 10 s y su salto. No añade
calentamientos mediante forward ni modifica FC, eventos, resaltado o vistas.
Las precisiones posteriores para E3 (cadencia visual de 1 s/0,5 s) y E5
(Andreotti solo como comparador) están recogidas en el plan, pendientes.

## Preparación compartida

`GET /api/inference/capabilities` sigue siendo una consulta de lectura.
La aplicación prepara V3 mediante `POST /api/inference/model/load`, con
`model_id: own-nafib-c1-mean3-v3`. El endpoint conserva los controles de acceso
local. `/health` no acredita la preparación del modelo.

El ejecutor comparte la preparación por identidad del manifiesto verificado.
Las peticiones concurrentes esperan la misma carga. El residente solo se
declara preparado tras validar el ACK del trabajador: identidad lógica,
tres miembros cargados y cero forwards en esa operación de carga, además de
la comprobación de identidad del paquete antes y después. No se reinician
contadores históricos para conseguir un cero global.

La cancelación de una petición termina su espera, no la preparación compartida.
Si no quedan solicitantes, la carga continúa hasta confirmación o timeout y
el residente queda disponible para la aplicación. Un timeout, error o cierre
real invalida la generación afectada; una respuesta antigua no prepara la
generación siguiente. El reintento es explícito y no forma un bucle automático.

Preparar un residente ya cargado reutiliza sus pesos, incluso si está ocupado
clasificando. No reinicia la sesión ni borra resultados. Un cambio de paquete
incompatible con una sesión u operación activa se comunica como conflicto;
no se sustituye silenciosamente.

Las capacidades exponen `preparation_state` (`NOT_PREPARED`, `PREPARING`,
`READY`, `ERROR`) y `preparation_error`. Se conserva el estado operativo
anterior para distinguir sesión requerida, activa u operación ocupada.
Con V3 seleccionada y la página visible, la web consulta esas capacidades cada
5 s y al volver a la pestaña. Es una consulta de lectura: no recarga tras un
error. La detección visual de una caída depende de ese sondeo y de la respuesta
del servicio, no es instantánea. El backend invalida el residente al cerrarse.

## Presentación y ciclo de vida

- **Preparando V3…**: existe una preparación pendiente.
- **V3 preparada**: el servicio acredita el residente correcto.
- **Error / sin conexión**: se muestra una causa breve y una acción apropiada;
  nunca se cambia al simulador como recuperación silenciosa.
- Fuente incompatible o todavía no identificada: el modelo puede seguir
  preparado, pero la sesión no se habilita por ese hecho.
- Sin sesión iniciada: no se envían ventanas para clasificación. Cambiar
  Directo/Replay conserva el residente y respeta las reglas de invalidez de
  la fuente, pausa, STOP, EOF y seek.

La selección manual del usuario prevalece sobre respuestas tardías. Una nueva
consulta de capacidades tampoco confirma una parada remota que siga pendiente.
Los resultados históricos válidos permanecen vinculados a su sesión original.
Si se vuelve a V3 mientras su carga compartida sigue pendiente, se vuelve a
esperar esa misma preparación. Al confirmar la pérdida del residente o el cierre
de la sesión remota, la sesión local se detiene y conserva sus resultados.
Recuperar el modelo no reactiva esa sesión: se necesita otro inicio explícito.

## Puesta en marcha y revisión

Utilizar el arranque habitual en dos terminales desde la raíz del repositorio.
Para comprobar Replay sin conectar MQTT:

```bash
ECG_MQTT_DISABLED=true npm --prefix backend start
```

```bash
npm --prefix frontend run dev
```

No arrancar un segundo servicio en un puerto ocupado. Abrir
`http://localhost:5173`, esperar la confirmación de preparación y comprobar
el mismo estado al cambiar entre Directo y Replay. Seleccionar una fuente
compatible y pulsar **Iniciar sesión** solo cuando se quiera clasificar;
**Detener sesión** termina ese análisis. Las reglas de adquisición de Directo
se mantienen independientes. La [guía de V3](../ml/GUIA_USO_MODELO_PROPIO_V3.md)
describe el paquete local y el resto del recorrido.

Un checkout sin el paquete de pesos sigue permitiendo visualizar señales.
Los recursos de presentación de `artifacts/` no son una dependencia del
frontend. E1 no descarga ni reconstruye pesos, permisos o sesiones ausentes.
Una instalación que necesite otro modelo inicial puede declarar
`VITE_ECG_MODEL_ID` en su configuración de Vite; si no está definida, se usa V3.
La elección manual en el selector prevalece durante la página actual. Tras
recargar la página se vuelve a resolver la configuración inicial.

## Verificación de esta entrega

**Aceptación técnica E1: comprobada localmente el 03/11/2026.** Entrega en la
rama `feat/precarga-v3-directo-replay`, con commit local de cierre autorizado e
integración pendiente. El commit documental previo `105c39b` está en `develop`.
En la comprobación inicial, la referencia local `origin/develop` también apuntaba a `105c39b` y
su reflog registra `update by push` a las 20:35:32 +0100. Esto es evidencia local;
no se ha vuelto a consultar el HEAD remoto. El autor indicó dejar pendientes
las subidas, por lo que no se realizan nuevos intentos ni se publica E1.

### Software: comprobación inicial, anterior al ajuste de recuperación

- Backend: **138/138** pruebas en `ownInference`, `ownV3Inference`, `research`
  y `technicalAuthorityParity`. Incluye 23 casos V3, 13 añadidos en E1.
- Frontend: **456/456**, 27 archivos. Tras el último ajuste de presentación del
  trabajador caído se volvió a ejecutar su suite: **40/40**. No se presenta esa
  última ejecución como otra pasada completa.
- Lint y compilación frontend finales correctos; `git diff --check` correcto.
- Los casos con dobles cubren cargas concurrentes, cancelación individual,
  ausencia de archivos, ACK/identidad incorrectos, timeout, generaciones viejas,
  reintento, StrictMode, cambio de selección, fuente incompatible y STOP no
  confirmado. Las regresiones conservan pausa, EOF, seek e historial.

Comandos desde la raíz, con las dependencias locales instaladas:

```bash
node --test --test-concurrency=1 backend/test/ownInference.test.js backend/test/ownV3Inference.test.js backend/test/research.test.js backend/test/technicalAuthorityParity.test.js
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
git diff --check
```

Las ejecuciones de Node se acotaron con `MemoryMax=1536M`,
`MemorySwapMax=0` y `NODE_OPTIONS=--max-old-space-size=1024`.

### Pesos y navegador reales: comprobación inicial, sin clasificación

Se ejecutó el router y ejecutor productivos en un backend aislado, puerto 4017,
frontend 5177 y Chrome con perfil separado. Sin MQTT ni nuevas adquisiciones;
el arnés bloqueó las rutas de sesión/inferencia y cualquier operación del
trabajador distinta de `load`. Los servicios habituales no se reiniciaron.

| Observación del 03/11 | Resultado |
| --- | --- |
| Primera preparación HTTP, proceso nuevo | 3382,55 ms |
| Carga comunicada por el propio trabajador | 3,29456 s |
| Reutilización caliente, cuatro solicitudes en dos pares concurrentes | 7,09–8,26 ms por petición en el servidor |
| ACK real de cada preparación | Identidad V3 correcta, 3 miembros, `forwards=0` |
| RSS observado del primer trabajador | 681824 KiB = 665,84 MiB, a las 19:45:23,404 UTC |
| Detección visible de la caída inducida del trabajador aislado | 4986 ms |
| Nuevas sesiones, operaciones de clasificación, forwards nuevos | 0 / 0 / 0 |
| Diarios de sesiones antes/después | Mismo número de archivos y mismo hash agregado |

Frío significa **proceso nuevo**; no se vaciaron las cachés del sistema operativo.
Los tiempos calientes son tiempos del servidor, no latencias de red ni de
clasificación. La memoria es una observación de `VmRSS` en `/proc/PID/status`,
no una medición de pico. `VmHWM` se conservó separado en el registro interno.

La carga inicial, recargas, cambios de modo y segunda pestaña usaron un único
trabajador y una sola operación `load`. Se terminó después **solo ese trabajador
aislado** para probar recuperación. Tras observar el error y esperar otro ciclo
sin recarga automática, el reintento manual creó un segundo trabajador: una
carga adicional, tres miembros y cero forwards. No es un residente duplicado.

Chrome comprobó Directo sin señal y ambos perfiles de Replay con ejemplos
**artificiales identificados**, en claro/oscuro: archivo con reloj válido,
archivo sin reloj original (inicio bloqueado), referencia MLII/mV, reproducción
y pausa sin análisis, selección manual, recarga y segunda pestaña. La
recuperación mostró `Preparando V3… → V3 preparada`, sin estado intermedio falso.
No se ha repetido una clasificación real MIT-BIH ni una adquisición física:
estas pruebas acreditan preparación e integración, no eficacia del detector.
Los procesos aislados de revisión se cerraron; los puertos habituales 4000 y
5173 conservaron sus procesos. Para ver E1 en el entorno habitual hay que
reiniciar su backend con el código actualizado y recargar la web cuando no
haya una sesión en uso.

Evidencias técnicas internas en `private/precarga-v3-20261103/`; capturas
opcionales en `artifacts/tfg/precarga_v3_2026-11-03/`, ambas fuera de Git.
El arnés local es exclusivamente de comprobación. Para reproducir la función
se usan los comandos habituales de arranque anteriores y los tests versionados.

### Ajuste de recuperación de sesión, 03/11/2026

La regresión reprodujo primero el defecto con HTTP simulado: sesión local
`ACTIVE` entre ventanas, caída del trabajador, sesión remota `STOPPED` y nueva
preparación del mismo paquete `READY`. El cliente seguía mostrando `ACTIVE`.
La ejecución previa a la corrección tuvo **30/37 pruebas correctas y 7 fallos**
en la suite del hook; se conservó también el recorrido completo de recuperación.

El cliente reconcilia ahora las capacidades frescas por identidad completa del
modelo, generación, estado e identificador de sesión. Una caída confirmada,
sesión remota ausente, reemplazada o terminada invalida el plan, la cola y las
operaciones locales, conservando resultados, historial y contadores. No envía
STOP a una sesión de otra pestaña. Los inicios que respondan tarde mantienen su
cierre compensatorio. La recuperación queda en **modelo `READY`, sesión local
`STOPPED`**; pulsar **Iniciar sesión** crea una identidad nueva.

Las capacidades y errores HTTP anteriores a una nueva sesión se descartan
completamente, incluso si `STARTING → ACTIVE` ocurre sin cambiar la generación.
Al cambiar de modelo, el cliente se configura antes de consultar su estado para
que el efecto posterior de React no descarte una respuesta legítima. `BUSY` y
las cargas calientes conservan una sesión sana. Una advertencia de STOP sin
confirmar permanece visible y sigue bloqueando el inicio.

Verificación nueva, posterior al ajuste, con los comandos de software anteriores:

- Backend: **139/139**, incluidas **24/24** del ejecutor V3. La nueva regresión
  conserva la sesión detenida, sus contadores y el fichero STOP tras recargar.
- Frontend: **478/478**, 27 archivos; incluye **43/43** del hook, **12/12** del
  cliente V3 y **41/41** de presentación. Cubre recuperación observada y desde
  otra pestaña, reinicio explícito, historial, cancelación/cola, respuestas
  tardías, selección V1/V2/V3, residente ocupado y STOP sin confirmar.
- Lint, build y `git diff --check` correctos. Mismos límites de memoria.

Estas pruebas usan procesos y respuestas fabricados y renderizado estático de
React: no se repitieron Chrome, carga real de pesos, forwards reales, MQTT ni
adquisiciones. No se reiniciaron los servicios habituales ni se cambiaron pesos,
umbral, preparación científica o intervalos de 10 s. No se evalúa eficacia clínica.
El campo histórico `captureStartDisabled=false` corresponde a `adc-clean`;
`adc-no-clock` ya tenía su aserción de inicio bloqueado. Sus evidencias no se
reescribieron. En este corte de recuperación E1 aún no tenía commit; el cierre
local posterior se recoge a continuación. E2 no se ha iniciado.

### Cierre y preparación de integración, 03/11/2026

La revisión final aportada por el autor es favorable a la corrección de
recuperación. Se contrastaron sus conclusiones con este checkout: los SHA-256
de `inferenceClient.js` y `useInferenceService.js` coinciden con los del informe.
La revisión completa de los cambios de backend, frontend, pruebas, configuración
y documentación de E1 no identificó fallos bloqueantes.

Antes del commit se repitieron sobre el repositorio completo **478/478** pruebas
frontend (27 archivos), **139/139** backend de los cuatro archivos indicados
arriba, lint y build, todos correctos. Son nuevas ejecuciones de comprobación,
no pruebas adicionales que sumar a las cifras anteriores. El montaje externo
ejecutó 42 de las 43 pruebas del hook porque carecía de una dependencia de
ingestión; aquí las 43 están incluidas y pasan. No se repitieron cargas reales,
Chrome, adquisiciones ni evaluaciones científicas para este cierre.

El commit local incluye toda E1, también los nuevos `inferencePreparation.js`
y este documento. Se excluyen pesos, señales, datos privados y evidencias
locales. No se cambian FC/R-R, umbrales ni preparación científica. La rama
local `develop` conserva la base `105c39b`; la entrega queda lista para integrar
sobre esa base después de la autorización del autor. No se ha realizado push
ni merge ni se ha actualizado el estado remoto. La comprobación final de
ascendencia se hace sobre las referencias locales; antes de integrar deberá
contrastarse con el destino remoto actualizado.

La puesta en marcha de la preparación requiere el entorno y el paquete de
pesos locales. La detección pasiva de pérdida del trabajador conserva el sondeo
de 5 s con la pestaña visible. Las métricas N/AFIB siguen siendo las históricas;
E2–E7 permanecen pendientes.

## Deshacer E1

El commit `105c39b` conserva la planificación antes de E1. El commit de cierre
de esta rama conserva la entrega completa. Para comparar con la versión
anterior, abrir una copia separada sin descartar el trabajo actual. Si E1 se
integra más adelante, revertir únicamente su commit, conservando la
planificación y cualquier trabajo posterior.

Para revisar la versión anterior sin tocar los cambios actuales:

```bash
git worktree add --detach /tmp/ecg-antes-e1-20261103 105c39b
```

Este comando crea otra copia del código; no copia pesos, dependencias ni
artefactos ignorados. Para deshacer una integración futura, una vez identificado
su commit exclusivo de E1, usar `git revert <commit-de-E1>` en la rama de destino.
No revertir `105c39b`, que contiene la planificación, ni el merge anterior.
