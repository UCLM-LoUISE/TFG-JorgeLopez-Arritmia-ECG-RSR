# Prueba de visualización de señal ECG real con Arduino Serial Plotter

## Objetivo

El objetivo de esta prueba es comprobar si el dispositivo ECG permite visualizar una señal adquirida con electrodos en forma de gráfica utilizando Arduino Serial Plotter, sin desarrollar todavía una interfaz web de visualización.

La prueba tiene carácter técnico y experimental. Su finalidad es verificar la visualización local de la señal durante el desarrollo del TFG, no realizar diagnóstico médico ni validar clínicamente la señal capturada.

## Configuración utilizada

| Elemento                             | Configuración                         |
| ------------------------------------ | ------------------------------------- |
| Placa                                | WeMos D1 mini / ESP8266               |
| Entrada analógica                    | A0                                    |
| Visualización                        | Arduino Serial Plotter                |
| Puerto serie                         | `/dev/ttyUSB0`                        |
| Baud rate                            | 115200                                |
| Modo de salida serie                 | Solo valores numéricos                |
| Frecuencia de adquisición            | 100 Hz aproximados                    |
| Intervalo de lectura                 | 10 ms                                 |
| Intervalo de salida a Serial Plotter | 40 ms                                 |
| Publicación MQTT                     | Activada si el broker está disponible |
| Valor publicado por MQTT             | Valor crudo de A0                     |
| Filtrado en firmware                 | No aplicado                           |
| Electrodos                           | Cable de tres electrodos R, L y F     |

En el firmware se mantiene la adquisición del valor analógico de A0 cada 10 ms. Para facilitar la visualización de una ventana temporal mayor en Arduino Serial Plotter, la impresión por puerto serie se realiza cada 40 ms.

Esta modificación no altera el valor leído de A0 ni aplica filtrado sobre la señal. El objetivo es únicamente mostrar más tiempo de señal en pantalla y facilitar la observación visual de posibles ciclos repetitivos.

## Colocación de electrodos

La prueba con electrodos se realizó utilizando una colocación experimental en torso:

* **R**: parte superior derecha del pecho.
* **L**: parte superior izquierda del pecho.
* **F**: abdomen inferior izquierdo / costado bajo izquierdo.

Durante la prueba se intentó reducir el ruido manteniendo el cuerpo quieto, evitando tocar los cables o la placa y utilizando el portátil sin elementos externos innecesarios.

## Procedimiento

1. Se cargó en el dispositivo el firmware con el modo Serial Plotter activado.
2. Se abrió Arduino Serial Plotter en el puerto `/dev/ttyUSB0` a `115200 baud`.
3. Se comprobó que la salida serie contenía únicamente valores numéricos.
4. Se realizó una primera prueba sin electrodos colocados.
5. Se realizó una segunda prueba con los electrodos R, L y F colocados.
6. Se observó la señal capturada en tiempo real.
7. Se guardaron capturas de pantalla como evidencia de la prueba.

## Evidencias

### Señal visualizada sin electrodos

![Señal visualizada en Arduino Serial Plotter sin electrodos](assets/serial_plotter_sin_electrodos_001.png)

En esta primera captura se muestra la salida de Arduino Serial Plotter sin los electrodos colocados. La señal observada no representa una adquisición ECG útil, ya que la entrada analógica no dispone de un contacto corporal adecuado. Esta imagen se utiliza como referencia comparativa frente a la prueba con electrodos.

### Señal visualizada con electrodos colocados

![Señal visualizada en Arduino Serial Plotter con electrodos](assets/serial_plotter_con_electrodos_intervalo_40ms_001.png)

En esta segunda captura se muestra la señal obtenida con los electrodos R, L y F colocados. A diferencia de la prueba sin electrodos, se observa una señal más estructurada y con ciertos patrones repetitivos.

Para esta prueba se mantuvo la adquisición de A0 cada 10 ms y se redujo la frecuencia de impresión hacia Serial Plotter a 40 ms, con el objetivo de visualizar una ventana temporal mayor. La señal mostrada corresponde al valor crudo de A0, sin filtrado ni transformación en el firmware.

Aunque se aprecian posibles ciclos repetitivos, los intervalos R-R no se distinguen de forma completamente clara. Por ello, esta evidencia se interpreta como una comprobación técnica parcial de la visualización local de la señal, no como una validación médica ni diagnóstica.

## Resultado de la prueba

| Aspecto evaluado                        | Resultado                                |
| --------------------------------------- | ---------------------------------------- |
| Visualización en Arduino Serial Plotter | Correcta                                 |
| Salida serie sin logs mezclados         | Correcta                                 |
| Prueba real con electrodos              | Realizada                                |
| Capturas guardadas                      | Realizadas                               |
| Ciclos repetitivos                      | Se observan parcialmente                 |
| Intervalos R-R                          | No se distinguen con claridad suficiente |
| Validación clínica                      | No aplica                                |

## Limitaciones observadas

Durante la prueba se identificaron las siguientes limitaciones:

* La señal visualizada no presenta una morfología ECG suficientemente limpia como para interpretar sus componentes de forma fiable.
* Los posibles intervalos R-R solo se aprecian de forma parcial.
* La calidad de la señal puede verse afectada por la colocación de los electrodos.
* El contacto de los electrodos y el movimiento corporal pueden introducir variaciones en la señal.
* Arduino Serial Plotter permite una visualización rápida, pero ofrece una capacidad limitada para analizar señales largas.
* La reducción de la frecuencia de impresión hacia Serial Plotter aumenta la ventana temporal visible, pero reduce el nivel de detalle mostrado en la gráfica.

## Conclusión

La prueba permite comprobar que el dispositivo puede visualizar una señal adquirida con electrodos mediante Arduino Serial Plotter y que la salida serie se mantiene limpia, mostrando únicamente valores numéricos.

Al colocar los electrodos se observa una señal con comportamiento diferente a la prueba sin electrodos y con ciertos patrones repetitivos. Sin embargo, los intervalos R-R no se distinguen con claridad suficiente como para considerarlos identificados de forma fiable.

Por tanto, el resultado de esta prueba se considera una **comprobación técnica parcial de la visualización local de la señal ECG real**. La prueba cumple el objetivo de verificar la visualización inicial antes de desarrollar una página web, pero deja como limitación la necesidad de capturar y analizar tramos más largos de señal en fases posteriores del proyecto.
