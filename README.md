# AncoRA

App de realidad aumentada para Android. Apuntas el teléfono a un edificio del campus Coquimbo de la Universidad Católica
del Norte y lo ves como pudo ser en 1950, 1980 o 2000. En 1950 además pasa un tren de vapor entre los edificios.

La app reconoce los edificios sola, sin internet y sin marcas en el lugar: compara lo que ve la cámara con un mapa 3D del
campus que va dentro del APK. El campus es la primera versión. La idea es llevarla después a sectores históricos de Coquimbo.

![Inicio, búsqueda, elección del año e historia del edificio](Docs/imagenes/pantallas.jpg)

![Ciencias Básicas en 1950, 1980 y 2000, y Teología en 1950](Docs/imagenes/fachadas.jpg)

*Imágenes hechas en el Editor: Ciencias Básicas en 1950, 1980 y 2000, y Teología en 1950. Son recreaciones ilustrativas,
no reconstrucciones históricas.*

## Probar la app

1. En el teléfono, descarga `AncoRA-Paseo-0.7.5.apk` desde la
   [última versión publicada](https://github.com/AncoRA-UCN/AncoRA/releases/latest) e instálalo.
2. Ábrela en el campus, en la vereda frente a uno de estos edificios: Teología, Ciencias Básicas, X1 o EIC.
3. Acepta la cámara. La ubicación es opcional y ayuda a encontrar el edificio más rápido.
4. Apunta a la fachada desde unos 8 m o más y mueve el teléfono despacio. Cuando salga el nombre, tócalo y elige un año.

Necesita Android 8 o posterior y un teléfono [compatible con ARCore](https://developers.google.com/ar/devices). Fuera del
campus la app abre, pero no reconoce nada.

## Compilar desde cero

Hace falta [Git](https://git-scm.com), Unity Hub y unos 15 GB libres.

1. En Unity Hub instala **Unity 6000.6.0f1** con **Android Build Support**, incluidos **OpenJDK** y **Android SDK & NDK Tools**.
2. Clona el repositorio:

   ```bash
   git clone https://github.com/AncoRA-UCN/AncoRA.git
   ```

3. Abre la carpeta desde Unity Hub y elige Android como plataforma. La primera vez tarda varios minutos.
4. En el menú, elige **AncoRA → Paseo → Compilar APK DEV**. La primera vez descarga dos librerías (OpenCV y ONNX Runtime) y
   comprueba que sean las correctas.
5. El APK queda en `Builds/Android/Dev/AncoRA-Paseo-Dev.apk`. [Cómo instalarlo](Docs/DESARROLLO.md#instalar).

Todo lo demás viene en el repositorio, incluidos el mapa del campus y los modelos. Para hacerlo sin abrir el Editor, correr
las pruebas o compilar la versión para el público, sigue [Docs/DESARROLLO.md](Docs/DESARROLLO.md).

## Dónde está cada cosa

| Carpeta | Contenido |
|---|---|
| `Assets/Scenes/PaseoIngenieria.unity` | La única escena de la app |
| `Assets/AncoRA/Scripts/` | Código de la app: ubicación (`CampusOffline/`), épocas, tren e interfaz (`Paseo/`) |
| `Assets/AncoRA/Editor/` | Preparación de la escena, compilación y pruebas automáticas |
| `Assets/AncoRA/Paseo/` | Datos de cada edificio, modelos, materiales, imágenes y fuentes |
| `Assets/Plugins/Android/` | El localizador, en Java |
| `Assets/StreamingAssets/CampusOffline/` | El mapa del campus y el modelo que reconoce puntos en la imagen |
| `Assets/CampusData/` | Posición del mapa y de las cajas de los edificios |
| `Tools/` | Herramientas en Python y Blender para hacer mapas y modelos, y medir rendimiento |
| `Escenas/Campus/` | Nube de puntos del campus hecha con el dron: fija el norte y la posición de todo |
| `Docs/` | Documentación |

## Documentación

- [Cómo funciona la app](Docs/ARQUITECTURA.md)
- [Hacer un mapa y agregar un edificio](Docs/MAPAS.md)
- [Compilar, probar y cambiar la interfaz](Docs/DESARROLLO.md)
- [Límites conocidos y lo que falta](Docs/PENDIENTES.md)

## Estado

Versión 0.7.5, diciembre de 2026. Se probó en el campus el 28 de diciembre: reconoce los edificios y
muestra las épocas, el tren y la historia. Sigue siendo un prototipo. Lo principal por resolver es la revisión histórica de
textos y fachadas, la precisión medida en terreno y las pruebas en más teléfonos. El detalle está en
[Docs/PENDIENTES.md](Docs/PENDIENTES.md).

## Licencia

El código y los modelos propios usan [Apache 2.0](LICENSE). El logo de la UCN es una marca de la universidad, se usa con su
permiso y no queda cubierto por esa licencia. Los componentes de terceros están en
[TERCEROS.txt](Assets/StreamingAssets/CampusOffline/TERCEROS.txt).
