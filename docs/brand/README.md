# Identidad visual — ECG Research Monitor

Marca original diseñada específicamente para este TFG. Todo el trazado SVG
está dibujado a mano (coordenadas propias), sin derivar de librerías de
iconos ni de recursos de terceros, por lo que no existe copyright ajeno
sobre la marca.

## Assets

| Fichero | Uso |
| --- | --- |
| `logo.svg` | Icono de aplicación / favicon. Cuadrado, fondo oscuro propio. |
| `logo-lockup.svg` | Versión horizontal con nombre, para fondos claros (memoria impresa, diapositivas claras). |
| `logo-lockup-dark.svg` | Versión horizontal para fondos oscuros. En GitHub se seleccionan automáticamente con `<picture>` + `prefers-color-scheme` (ver README raíz). |
| `frontend/src/components/BrandMark.jsx` | Versión viva del símbolo en la aplicación. Hereda `currentColor` y los tokens CSS, por lo que se re-tematiza automáticamente en modo claro/oscuro y en futuros rediseños. |

Al ser SVG, todos los assets escalan sin pérdida de calidad a cualquier
tamaño (impresión de la memoria, diapositivas, favicon…).

## Concepto de diseño

El símbolo **no es un zigzag genérico de "actividad"**: es un complejo
**PQRST** fisiológicamente reconocible, la unidad básica de la señal que
este proyecto adquiere y analiza:

- **Onda P** — curva suave y pequeña (despolarización auricular).
- **Complejo QRS** — deflexiones rectas y afiladas, con el pico R dominante
  (despolarización ventricular).
- **Onda T** — curva más ancha (repolarización ventricular).

El contraste entre curvas suaves (P, T) y ángulos afilados (QRS) es lo que
hace la silueta reconocible como un ECG real y distingue la marca de los
iconos comerciales de "heartbeat".

El **punto dorado sobre el pico R** es la firma de la marca y resume el
proyecto: la detección de picos R y la medición de intervalos **R-R** es el
núcleo del análisis de arritmias. Usa el mismo color con el que la interfaz
marca los picos detectados (`--monitor-peak`), de modo que logo y aplicación
cuentan la misma historia.

## Color

La marca usa exclusivamente los tokens del sistema de diseño
(`frontend/src/styles/tokens.css`):

| Rol | Tema oscuro | Tema claro |
| --- | --- | --- |
| Trazado (señal) | `#54e6a5` (`--color-signal`) | `#006f50` (`--color-signal`) |
| Pico R | `#f0bf5a` (`--monitor-peak`) | `#744600` (`--monitor-peak`) |
| Fondo del icono | degradado `#0e2028 → #050b0e` | — |

En la aplicación el símbolo se pinta con `currentColor` + variables CSS:
si en un rediseño futuro cambian los tokens, la marca se actualiza sola
sin tocar el SVG.

## Autoría

Diseño original de Jorge López Gómez para el TFG
*Arritmia-ECG-RSR* (UCLM). Los ficheros SVG de esta carpeta se publican
bajo la misma licencia que el resto del repositorio.
