# Refuerzo del costado de Teología y luz dura

El lado de Teología hacia Ciencias Básicas aparece en las tomas difíciles con muro liso, cielo, barandas y ventanas juntas en el extremo del encuadre. El mapa general conserva sus 15.000 puntos por sector. La versión 0.5.0 añade un paquete independiente de **12.000 puntos asociados a descriptores XFeat**, extraído de **308 referencias registradas en COLMAP** desde el costado y sus esquinas. Pesa 912.000 bytes y se abre bajo demanda cuando falla la geometría general y Teología está entre las primeras dos candidatas.

El emparejamiento intenta primero el filtro habitual. Si falla, un filtro de descriptores más permisivo permite probar correspondencias adicionales con el mismo RANSAC y los mismos mínimos de geometría, cobertura y proporción de inliers. Una primera pose recuperada por ese filtro, el paquete lateral o un preprocesamiento de luminancia requiere otra observación concordante de ARCore.

Tras un rechazo en el encuadre completo se reintenta con recorte central cuando cambia el campo de visión. También se prueba una curva de luminancia para escenas claras y, en otra captura, contraste local. El recorte lleva intrínsecos correspondientes y el contraste se aplica solo dentro del área de cámara. El panel **Prueba** muestra el encuadre utilizado y el método que produjo la pose.

## Comparación sobre las mismas capturas

| Imágenes | Mapa general y recorte | Refuerzo y reintentos |
| --- | ---: | ---: |
| Fotos Campus 1 | 54 / 65 | 60 / 65 |
| Fotos Campus 2 | 47 / 145 | 74 / 145 |
| Total JPG | **101 / 210** | **134 / 210** |
| Capturas ARCore del ajuste manual | 3 / 17 | 6 / 17 |
| Árbol, pasto, pavimento y fachada ajena | 0 / 4 | 0 / 4 |

Se conservan todas las aceptaciones del control previo. Las 33 poses recuperadas en los JPG corresponden a fachadas que se ven en las imágenes. Once necesitaron uno de los perfiles de luminancia de la nueva secuencia, ocho con la curva para escenas claras y tres con contraste local. Las tres recuperaciones sobre imágenes ARCore usaron el paquete lateral de Teología. En las tres fotos anotadas con Teología y Ciencias Básicas se pasó de una a dos poses. La toma en la que domina la esquina lisa de Teología siguió sin soporte geométrico.

En otras 32 referencias excluidas del mapa, se simuló sobre las imágenes una sombra dura a un lado y un aumento de exposición al otro. Ambos métodos resolvieron 29 de 32. Este control mantiene fija la geometría y no reproduce el reflejo del sol en la lente. Las mejoras observadas en JPG son resultados de localización en el Mac. En el teléfono faltan medir la segunda observación de ARCore, el tiempo hasta la primera caja correcta y el comportamiento emparejando tomas del mismo sitio con y sin sol directo.

## Reproducir el mapa y el ensayo

```sh
T=Tools/LocalizacionOffline
OUT="$T/salida/campus"
DATOS="$OUT/datos"
MAPA="$OUT/refuerzo/mapa-reforzado"

python "$T/campus_offline.py" reforzar-teologia --map "$OUT/mapa-v1" \
  --model "$DATOS/modelo" --catalog "$DATOS/catalogo.csv" --photos "$DATOS/fotos" \
  --holdout-step 12 --output "$MAPA"

python "$T/campus_offline.py" inventariar-jpeg --photos "$FOTOS_DE_PRUEBA" \
  --catalog "$DATOS/catalogo.csv" --assume-focal-mm 23 --output "$OUT/consultas-refuerzo.json"
python "$T/campus_offline.py" localizar --map "$MAPA" --queries "$OUT/consultas-refuerzo.json" \
  --framing completo --recover --output "$OUT/poses-refuerzo.json"
```

Para probar los perfiles alternativos, usa `--framing recorte`, `--framing recorte --tone altas-luces` o `--framing completo --tone contraste`. Para el control previo, usa el mapa original y omite `--recover` y `--tone`. Se verificó que ninguno de los 210 JPG de campo comparte hash con el catálogo de referencias. Una parte de esas fotos carece de intrínsecos exactos y se evalúa con 23 mm equivalentes estimados.

El mismo generador de proyecto Android acepta `--map "$MAPA"` y comprueba la suma del paquete lateral al preparar el proyecto y al auditar el APK. [Compilación Android](CampusOffline-Android.md)
