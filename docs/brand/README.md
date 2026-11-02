# Identidad visual — ECG Research Monitor

Marca original diseñada específicamente para este TFG. Todo el trazado SVG
está dibujado a mano (coordenadas propias), sin derivar de librerías de
iconos ni de recursos de terceros, por lo que no existe copyright ajeno
sobre la marca.

## Assets

| Fichero | Uso |
| --- | --- |
| `logo.svg` | Símbolo estático. Cuadrado, fondo oscuro propio. |
| [logo-light.svg](logo-light.svg) | Símbolo estático del modo claro, con fondo claro y trazado verde oscuro. Versión vectorial incluida en el repositorio para memoria y presentaciones. |
| `frontend/public/favicon.svg` | Icono de la pestaña del navegador. SVG estático con fondo oscuro; no cambia con el tema de la aplicación. |
| `logo-lockup.svg` | Versión horizontal con texto oscuro para fondos claros (memoria impresa, diapositivas claras). Conserva el símbolo sobre su fondo oscuro. |
| `logo-lockup-dark.svg` | Versión horizontal para fondos oscuros. En GitHub se seleccionan automáticamente con `<picture>` + `prefers-color-scheme` (ver README raíz). |
| `frontend/src/components/BrandMark.jsx` | SVG integrado en la página. La variante `tile` adapta su paleta al tema mediante `--brand-*`; la variante `plain` usa `currentColor` y `--monitor-peak`. |

**El logo visible en la aplicación es SVG, también en modo claro.** No se
carga como PNG. Los SVG escalan sin pérdida de calidad a cualquier tamaño.
Los ficheros de esta carpeta son independientes del componente y no cambian
automáticamente al seleccionar el tema.

La ruta del símbolo claro en el repositorio es
[`docs/brand/logo-light.svg`](logo-light.svg). El archivo contiene los colores
explícitos y se puede descargar y utilizar sin las hojas de estilo de la web.
La aplicación conserva su SVG integrado en `BrandMark.jsx`.

La copia PNG de 512 × 512 px permanece como exportación local en
`artifacts/tfg/modo_claro_proyeccion_2026-11-02/logo-claro.png`, excluida de Git.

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
núcleo del análisis de arritmias. Su color se relaciona con el de los
marcadores de la interfaz (`--monitor-peak`); el símbolo oscuro conserva un
punto más luminoso.

## Color

Paleta de la variante `tile` de la aplicación. El modo claro se define en
`.light-theme .brand-mark` (`frontend/src/styles/app.css`); el componente
conserva los colores oscuros como valores por defecto:

| Rol | Tema oscuro | Tema claro |
| --- | --- | --- |
| Trazado (señal) | `#54e6a5`, realce `#7defbd` | `#00533e` |
| Punto sobre R | `#f6d488`, halo `#f0bf5a` | `#744600` |
| Fondo del icono | degradado `#0e2028 → #050b0e` | degradado `#ffffff → #edf2f5` |

Los valores claros mantienen coherencia con la señal y los marcadores de
`frontend/src/styles/tokens.css`, pero las variables `--brand-*` son
independientes: cambiar un token general no actualiza por sí solo esta
paleta ni los SVG estáticos.

## Autoría

Diseño original de Jorge López Gómez para el TFG
*Arritmia-ECG-RSR* (UCLM). Los ficheros SVG de esta carpeta se publican
bajo la misma licencia que el resto del repositorio.
