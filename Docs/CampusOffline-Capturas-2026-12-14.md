# Prueba de campo de AncoRA Campus Offline del 14 de diciembre

Se revisaron 92 capturas de `~/Downloads/capturas`, tomadas entre las 13:07 y las 13:12. Las imágenes muestran las cajas y etiquetas de los cuatro edificios con el paseo en vivo. Hay vistas en vertical y con el teléfono girado a horizontal, aunque la interfaz conserva su orientación vertical. La etiqueta visible identifica el edificio en pantalla y puede corresponder a la alineación ya obtenida desde otra fachada.

## Tiempo hasta la primera pose

Se transcribieron 17 valores distintos del campo **Primera pose** en capturas con candidata e inliers. La mediana de estas lecturas fue **1,90 s** y 14 de 17 quedaron dentro de 5 s. Las tres restantes marcaron **5,025 s**, **6,758 s** y **9,923 s**. La selección de capturas no permite estimar una tasa de aciertos ni un tiempo por modelo de teléfono.

| Candidata visible en el panel | Lecturas de primera pose | Rango |
| --- | ---: | ---: |
| Teología | 7 | 0,602–9,923 s |
| EIC | 3 | 1,546–3,697 s |
| Ciencias Básicas | 3 | 0,929–6,758 s |
| X1 | 4 | 1,238–3,028 s |

El panel mantiene el tiempo de la primera pose desde que empezó o se reinició la búsqueda, y muestra la candidata y los tiempos del último intento. Ambos campos pueden venir de intentos distintos. Por ejemplo, a las 13:07:27 la pantalla todavía enseñaba la caja de Teología y una primera pose de 728 ms mientras el último intento de EIC mostraba 0 inliers y «Soporte geométrico insuficiente». Se excluyó esa lectura y se contó una sola vez cada grupo de capturas con el mismo tiempo y resultado. El búfer actual de Logcat no conservó eventos de la sesión para emparejar la primera pose con su fachada exacta.

| Hora de la captura | Candidata | Inliers | Primera pose | Último intento |
| --- | --- | ---: | ---: | ---: |
| 13:07:04 | Teología | 28/71 | 1.429 ms | 1.276 ms |
| 13:07:38 | X1 | 66/144 | 1.630 ms | 740 ms |
| 13:08:03.407 | EIC | 97/205 | 1.546 ms | 946 ms |
| 13:08:21.101 | EIC | 64/108 | 3.697 ms | 988 ms |
| 13:08:35 | Ciencias Básicas | 69/161 | 929 ms | 803 ms |
| 13:08:45.156 | Teología | 27/64 | 1.895 ms | 1.790 ms |
| 13:08:49 | Teología | 25/74 | 5.025 ms | 1.388 ms |
| 13:09:07 | X1 | 87/178 | 1.238 ms | 1.057 ms |
| 13:09:11.693 | Teología | 66/142 | 962 ms | 849 ms |
| 13:10:23.819 | Teología | 24/62 | 9.923 ms | 1.877 ms |
| 13:10:48.478 | Teología | 84/191 | 4.275 ms | 1.132 ms |
| 13:10:49 | Teología | 51/113 | 602 ms | 432 ms |
| 13:11:25.191 | Ciencias Básicas | 33/61 | 6.758 ms | 1.955 ms |
| 13:11:32 | EIC | 31/56 | 1.602 ms | 1.397 ms |
| 13:11:43.364 | Ciencias Básicas | 36/89 | 2.570 ms | 2.030 ms |
| 13:12:09.882 | X1 | 29/64 | 3.028 ms | 1.955 ms |
| 13:12:33.132 | X1 | 77/174 | 2.561 ms | 1.062 ms |

El emparejamiento fue la etapa más larga en los paneles de los tres casos que superaron los cinco segundos. En el caso de 9,923 s, el último intento duró 1,877 s, con 1,478 s de emparejamiento. El total entre el inicio y la primera pose incluye el tiempo entre intentos. La mayoría de las capturas de panel muestran 29–30 FPS y dos muestran 15 FPS. Son lecturas puntuales.

## Alineación de las cajas

| Edificio | Evidencia visual en **Actualidad** |
| --- | --- |
| Teología | A las 13:12:21.536 el canto superior de la caja queda por debajo del techo cerca de la esquina de la fachada. La esquina amarilla también se proyecta a un lado de la esquina real. A las 13:08:52.327 el contorno acompaña mejor el techo y la base, también en vertical. A las 13:10:27.857 parte del volumen se proyecta por delante de la fachada y sobre el jardín. |
| EIC | A las 13:08:25.955 y 13:09:17.551 el relleno naranja deja el remate alto y parte del ala lateral fuera del volumen. En la vista oblicua de las 13:11:33.834 la caja vuelve a cubrir solo parte del frente. Es el desajuste de cobertura más consistente del lote. |
| Ciencias Básicas | A las 13:11:28.051, 13:11:45.007 y 13:12:24.402 el parapeto queda claramente por encima del borde amarillo. Se reproduce en ambas orientaciones del teléfono. |
| X1 | A las 13:12:08.290 y 13:12:34.768 el volumen sigue razonablemente la forma de la esquina y el techo. Parte de la base amarilla se proyecta hacia el pavimento. |

Las capturas confirman el problema de Teología en vertical y muestran que el desfase varía entre tomas verticales. Algunas cajas siguen visibles mientras el último intento busca o se descarta, por lo que no se puede atribuir cada desfase a la pose que aparece en el panel de esa captura. El patrón de EIC y Ciencias Básicas en ambas orientaciones justifica comprobar primero las dimensiones y el marco de cada caja contra fachadas de control. Para Teología hace falta comparar la pose y el contorno desde el mismo punto en ambas orientaciones antes de corregir una altura. Las capturas permiten ubicar las diferencias en pantalla, con una incertidumbre que impide traducirlas a metros.

## Material de revisión

La carpeta local `Tools/LocalizacionOffline/salida/campus/revision-1307/` contiene el inventario de los 92 archivos, las hojas de contacto, los recortes de panel y las comparaciones de cajas. Los originales están en Descargas y las salidas de revisión se guardaron fuera de Git.
