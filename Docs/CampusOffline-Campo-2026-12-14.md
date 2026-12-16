# Ajuste de cajas con las capturas del campus del 14 de diciembre

Se revisaron 19 muestras exportadas desde AncoRA 0.3.0. Dos estaban repetidas entre exportaciones y quedaron **17 vistas distintas** del Xiaomi 15T. Se procesaron los **210 JPG** de las dos carpetas con SIFT incremental y XFeat, y se reproyectó cada candidato aceptado con el mismo modelo de cámara usado para calcular su pose. Se usó la focal del EXIF cuando estaba disponible. En 177 JPG se estimó a partir de 23 mm equivalentes. Las poses de los JPG sirven para comparar visualmente varias perspectivas. Las cotas en metros provienen del mapa.

## Cajas

| Edificio | Comparación con las muestras manuales y el mapa | Valores de la versión 0.4.0 |
| --- | --- | --- |
| EIC | Las dos muestras manuales apuntaron hacia el tramo que faltaba. Extendían el ancho de 15,1 a 56,6 y 60,1 m y elevaban el techo. En la nube métrica, la fachada abarcaba unos 43 m y sus extremos se veían en fotos nuevas de ambos lados. | Centro `[-17,02; 4,47; -39,73]` m, dimensiones `[42,8; 12,5; 21,5]` m, giro 334,39°. El prisma envuelve las alas y sus diferentes alturas. |
| Teología | Las nueve vistas estaban ancladas desde EIC. Las correcciones hacia el sur variaban de 0,29 a 2,96 m. En varias fotos nuevas con pose propia, aplicar el último ajuste sobresalía por el costado o se separaba del parapeto. En una muestra se pudo repetir la pose de Teología sobre la misma imagen y difirió **0,87 m y 4,6°** de la pose guardada. | Dimensiones y centro de fábrica. El control anterior del parapeto difiere 0,26 m del vértice de fábrica. Hay que verificar la caja desde un anclaje directo antes de repetir el recorrido desde EIC. |
| Ciencias Básicas | Las tres muestras incluían desplazamientos y una ampliación de hasta 2,25 m. La cota de techo medida previamente con tres referencias registradas en COLMAP coincide visualmente con los JPG desde varios ángulos. | Se conserva el techo **+1,25 m** y la base medida. |
| X1 | Las tres muestras cambiaron la altura del centro entre −0,75 y +0,50 m. Las fotos de ambos extremos corroboran el techo de fábrica. La diferencia entre pose guardada y recalculada fue de 0,20–0,43 m y 2,0–3,4° en las dos vistas que se pudieron repetir. | Se conserva el volumen de fábrica. La base tiene desnivel y requiere una cota por extremo si se quiere seguir el pavimento. |

Para la caja del EIC se usaron los ejes de la caja anterior en la nube SIFT métrica, con los límites relativos `x = [−35,3; 7,5]`, `y = [−5,8; 6,7]`, `z = [−9,35; 12,15]` m. Los límites se leyeron sobre el frente, los retornos de los extremos y las franjas de techo y base de la nube. La fachada tiene un escalón en planta. Una sola caja deja aire alrededor de ese escalón. La profundidad trasera está peor observada que el frente. La reproyección de las cajas original, manual y nueva usa exactamente la misma pose dentro de cada una de las tres fotos comparadas.

Solo **3 de 17** PGM de calibración vuelven a alcanzar una pose por sí mismos. Las otras 14 vistas siguen sirviendo para ver lo que mostraba el teléfono. Varias encuadran el suelo, o capturan paredes de cerca y la geometría útil se concentra en una parte de la imagen. Las muestras se tomaron después de alinear el campus y su pose de sesión podía venir de una fachada distinta.

## Sol, contraste y encuadre

Las imágenes muestran sol directo, sombras duras y superficies claras con poca textura visible en varios encuadres. En ambos lotes la mediana del área con luminancia JPEG ≥245 está por debajo de **0,1 %**. La saturación generalizada de los JPG tiene poco respaldo en esta muestra. La cámara de foto y la de ARCore pueden exponer distinto. Los PGM exportados corresponden a poses ya confirmadas, así que falta una captura de un intento fallido y su log para aislar el efecto del sol sobre la adquisición en Android.

| Fotos | Pose a partir del encuadre completo | Con un reintento de recorte central |
| --- | ---: | ---: |
| Campus 1 | 54/65 | 54/65 |
| Campus 2 | 29/145 | 47/145 |
| Campus 2, fotos verticales | 2/90 | 20/90 |
| Total | **83/210** | **101/210** |

Los 18 rescates corresponden a fachadas visibles en las fotos y se revisaron visualmente. En Campus 1, las 54 aceptadas también coincidieron con la fachada anotada. Son resultados de PnP en el Mac. La app exige además concordancia con ARCore y una segunda observación para la primera pose débil. El recorte rechazó los cuatro controles de árbol, pasto, pavimento y fachada ajena. La ecualización local CLAHE, ensayada aparte y en el mismo encuadre deformado, pasó de 86 a 69 aceptaciones y se descartó.

En Android el primer intento usa la imagen completa. Si la geometría es insuficiente y las proporciones permiten otro encuadre, la siguiente imagen se recorta al centro con los intrínsecos correspondientes. Los umbrales de pose y el filtro de saltos siguen aplicándose. La caja de diagnóstico usa doce bordes amarillos sobre una silueta oscura. En terreno, una caja presente pero tenue se comprueba mirando el contorno. Para un fallo de adquisición se revisan el estado y los inliers en **Prueba**, se repite desde el mismo punto a la sombra y al sol, y se registra el resultado en vertical y horizontal.

Las fotos, las exportaciones privadas, las láminas, el inventario CSV y el APK viven fuera de Git. El preset actualizado está en [cajas-calibradas.json](../Tools/LocalizacionOffline/Android/cajas-calibradas.json).
