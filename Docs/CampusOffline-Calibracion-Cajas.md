# Calibrar la colocación de las cajas del campus

La prueba de campo mostró cajas mal alineadas aun cuando la app confirmó una pose. Hay dos variables independientes. Cada caja tiene un centro, tres dimensiones y un giro en el mapa. La localización calcula cómo orientar y trasladar ese mapa completo a la sesión ARCore. El APK aplica una misma raíz a los cuatro edificios.

## Diagnóstico con las poses del mapa

Se proyectaron las cajas anteriores en fotos con intrínsecos, distorsión y poses registrados por COLMAP de SIFT incremental. Esto permite inspeccionar la geometría de la caja sin pasar por el localizador del teléfono.

- **Teología.** Una esquina del parapeto medida desde dos vistas quedó en la escena en `[8,85; 7,41; 6,16]` m. El vértice correspondiente de la caja estaba en `[8,60; 7,32; 6,15]` m, a unos **0,26 m** del control y **0,09 m** por debajo. Es un solo vértice. No explica por sí solo el desfase grande que se vio al usar el teléfono en terreno.
- **Ciencias Básicas.** Tres vistas sitúan la esquina del parapeto a **8,05 m** de altura en el marco de la escena, frente a **6,80 m** en la caja anterior. El ajuste elevó el techo **1,25 m** y mantuvo la base. El residuo de reproyección de las marcas manuales fue de hasta **1,6 px** en las imágenes de trabajo de 640 px de ancho. Es consistencia entre las vistas registradas, sin una medida topográfica independiente.
- **EIC.** La caja deja parte de la fachada fuera incluso al proyectarla con la cámara COLMAP conocida. Se necesitan los extremos de ambas alas y cotas de base y techo para definir qué volumen debe ocupar. El prisma actual cubre cerca de una sola ala en varias vistas.
- **X1.** El contorno estimado acompaña los bordes del techo en varias fotos registradas. Queda por medir la base en ambos extremos porque hay desnivel.

El APK de calibración comprueba la vertical de la pose contra ARCore antes de colocar el campus, rechaza discrepancias mayores de 5° y aplica un ajuste de giro alrededor de la vertical conservando el centro de cámara. Una coincidencia geométrica fuerte coloca las cuatro cajas desde una imagen. Las adquisiciones iniciales con soporte débil requieren una segunda observación concordante. El panel identifica la fachada con la que se consiguió la primera pose y la inclinación de la pose del último intento. Los umbrales quedan pendientes de validación en terreno, junto con el efecto en latencia.

## Corrección del 22 de diciembre

Las alturas anteriores se midieron a través de un registro del mapa inclinado 2,2° (ver `--up` en [CampusOffline-Android](CampusOffline-Android.md#exportar-el-mapa)). Con el mapa nivelado se comprobaron las cuatro cajas sobre la nube densa y sobre fotos registradas. Las plantas y los giros coincidían. Cambiaron las alturas:

| Caja | Centro Y | Alto |
|---|---|---|
| Ciencias Básicas | 3,725 → 3,575 | 8,65 → 7,8 m |
| X1 (sin desnivel de base) | 3,565 → 3,24 | 4,41 → 4,55 m |
| EIC | 4,47 → 5,5 | 12,5 → 10,6 m |
| Teología | sin cambio | sin cambio |

La EIC tiene un piso más bajo en el extremo +x que la caja no cubre. Falta verlo en terreno.

## Medir el resto del volumen y comprobarlo

- Marcar esquinas físicas del techo y de la base desde al menos dos vistas registradas con perspectivas distintas. Reservar una tercera vista, cuando esté disponible, para comprobar el resultado. En EIC medir ambas alas. En X1 cubrir los extremos y sus niveles de suelo.
- Ajustar centro, dimensiones y giro con esos controles en el SIFT métrico. Las correcciones se guardan en un archivo independiente del localizador y se aplican al preparar la escena Android. Proyectar los bordes ajustados sobre las vistas reservadas antes de compilar.
- En terreno, establecer la alineación desde cada fachada por separado. Tras cada reinicio, revisar la caja que generó la pose y girar hacia los otros edificios sin volver a localizar. Repetir desde entradas, laterales y el corredor donde se ven varias cajas. Tomar una pareja desde el mismo punto en vertical y horizontal con el panel **Prueba** y la época **Actualidad**.
- Anotar por separado tiempo de primera pose y error visible de las esquinas. Las capturas permiten comparar el error en pantalla. Para informar el error en centímetros o metros hacen falta controles medidos con una referencia física.

```sh
T=Tools/LocalizacionOffline
OUT="$T/salida/campus"
python "$T/medir_cajas.py" --model "$OUT/datos/modelo" \
  --controls "$T/controles-cajas-2026-12-14.json" --registration "$OUT/registro.json" \
  --output "$OUT/calibracion-cajas/medidas.json"
```

El generador de proyecto Android aplica `Android/cajas-calibradas.json` y permite especificar otro archivo de cajas con `--boxes`. Cada entrada usa el identificador del edificio, centro en coordenadas de escena (este, arriba, norte), giro Unity y ancho, alto y fondo en metros. El APK 0.4.0 incorpora la envolvente revisada del EIC y conserva el techo medido de Ciencias Básicas. [Revisión de las fotos y calibraciones del 14 de diciembre](CampusOffline-Campo-2026-12-14.md)
