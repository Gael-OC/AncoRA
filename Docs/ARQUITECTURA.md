# Cómo funciona

La app hace tres cosas: averigua dónde está el teléfono, coloca los cuatro edificios en su lugar y dibuja la época elegida.
ARCore sigue el movimiento del teléfono, pero no sabe en qué parte del mundo está. Eso lo resuelve un localizador propio que
compara la cámara con un mapa del campus.

## De la cámara a la posición

```mermaid
flowchart TD
    A["Imagen de la cámara<br/>640 × 480 en gris"] --> B["XFeat busca hasta 1800 puntos<br/>y describe cada uno"]
    B --> C["Ordena los edificios<br/>por parecido, GPS y brújula"]
    C --> D["Empareja los puntos<br/>con los del mapa"]
    D --> E{"¿La geometría<br/>calza?"}
    E -- No --> F["Repite con otro encuadre<br/>o ajuste de luz"]
    F --> A
    E -- Sí --> G["Combina hasta 16 lecturas<br/>en una sola posición"]
    G --> H["Mueve AnclaCampus<br/>con los cuatro edificios"]
```

1. **Imagen.** `CampusCamera.cs` pide la imagen a ARCore junto con la óptica y la posición de la cámara en ese instante.
2. **Puntos.** `MobileLocalizer.java` ejecuta `xfeat.onnx` con ONNX Runtime. Los pesos se ajustaron con fotos del campus.
3. **Edificio probable.** Un resumen de la imagen se compara con las 2603 vistas de `indice.json`. El GPS, la brújula y la
   última posición solo cambian el orden en que se prueban los edificios. Nunca deciden por sí solos.
4. **Emparejamiento.** Cada edificio tiene 15 000 puntos 3D en un archivo `.bin`. Para cada punto de la foto se leen los 8 más
   parecidos y se compara el mejor con el primero que esté a más de 15 cm, porque un mismo detalle suele estar repetido.
5. **Comprobación.** OpenCV calcula la cámara que explica las parejas (PnP con RANSAC). Se rechaza si hay menos de 24 puntos
   de acuerdo, si están todos en una esquina o si dos edificios dan respuestas incompatibles.
6. **Reintentos.** Si no calza, el siguiente intento usa un recorte, corrige zonas muy claras, sube el contraste o amplía el centro.
   Teología tiene además un paquete para su costado (`TeologiaLateral.bin`).

Todo ocurre en el teléfono y fuera del hilo principal. El APK no pide permiso de internet.

### Una sola posición para todo el campus

`CampusAnchor.cs` recibe las lecturas aceptadas. En vez de saltar a la última, busca el giro y la traslación que mejor
explican la mayoría. Las constantes están al inicio de la clase:

- Guarda hasta 16 lecturas, con un máximo de 3 por punto de vista, y olvida las viejas a medida que se camina.
- La primera colocación pide una lectura fuerte o dos que coincidan.
- Un salto de más de 1 m o 6° necesita una segunda lectura.
- Si tres lecturas seguidas coinciden entre sí y no con lo dibujado, empieza de nuevo. Pasa cuando ARCore mueve su propio
  marco de referencia (se midió un salto de 4,4 m en un recorrido).

Los edificios son hijos de un mismo objeto, `AnclaCampus`. Reconocer uno coloca los cuatro. Solo se corrige el giro horizontal:
la vertical viene de la gravedad que mide ARCore. Por eso un mapa mal nivelado corre todo de lugar
(ver [MAPAS.md](MAPAS.md#3-llevar-el-modelo-al-marco-del-campus)).

### Coordenadas

El mapa usa este, norte y arriba, en metros. Unity usa este, arriba y norte. `registro.json` lleva de uno a otro con un giro
horizontal y una traslación, sin cambiar la escala. `CampusPose.cs` hace las conversiones y tiene pruebas.

## Partes de la app

```mermaid
flowchart LR
    ARCore --> Tour["CampusOfflineTour<br/>controla el recorrido"]
    Tour <--> Loc["MobileLocalizer<br/>(Java)"]
    Tour --> Anchor["CampusAnchor<br/>posición del campus"]
    Tour --> Content["PaseoMapContent<br/>uno por edificio"]
    Tour --> Train["PaseoTrainEvent<br/>tren de 1950"]
    Content --> Facade["PaseoPeriodBuilding<br/>fachadas de época"]
    Tour <--> UI["CampusOfflineUi<br/>pantallas"]
```

| Tema | Archivos en `Assets/AncoRA/Scripts/` |
|---|---|
| Recorrido, permisos de ARCore y ritmo de los intentos | `CampusOffline/CampusOfflineTour.cs` |
| Posición del campus | `CampusOffline/CampusAnchor.cs`, `CampusPose.cs`, `CampusCamera.cs` |
| Edificio: caja, modelos y cambio de época | `Paseo/PaseoMapContent.cs`, `EdificioFacadeFrame.cs` |
| Fachadas generadas | `Paseo/PaseoPeriod*.cs`, `PaseoFacadeLight.cs`, `PaseoFacadeShadow.cs` |
| Color de cada época | `Paseo/PaseoEpoch.cs`, `PaseoEpochFilter.cs` |
| Tren, vía, humo y sonido | `Paseo/PaseoTrain*.cs`, `PaseoSteamMesh.cs`, `PaseoStreetTrack.cs` |
| Qué mensaje mostrar | `Paseo/PaseoGuide.cs` |
| Pantallas | `CampusOffline/CampusOfflineUi.cs`, `Paseo/Ui/` |
| Herramientas del equipo (solo DEV) | `CampusOffline/CampusCalibration*.cs`, `CampusWalkRecording.cs`, `CampusPerfLab.cs`, `CampusOfflineTour.{Lab,Recording}.cs`, `Paseo/Ui/PaseoTeamView.cs` |

La escena se genera desde los datos. `PaseoSetup.Prepare` lee cada `edificio.json` y `cajas-calibradas.json`, hornea los
modelos en `Assets/Resources/CampusModelos/` y arma la escena. Lo que se cambie a mano en esos objetos se pierde al
volver a preparar.

## Edificios y épocas

- **«Hoy»** no dibuja nada: se ve la cámara.
- **Ciencias Básicas, Teología y X1**, en las tres épocas, y **EIC en 1950** usan fachadas que el código genera en el teléfono
  a la medida de la caja. Están en `PaseoPeriodBuilding`. La de EIC es más simple: no lleva el material con sombras y contacto.
  La fachada reemplaza la malla de un modelo ya horneado, así que ese modelo de Blender tiene que existir.
- **EIC en 1980 y 2000** usa modelos hechos en Blender.
- Los modelos sobresalen de la caja 0,4 m por lado (`margenModelo`) para tapar el edificio real si la posición se corre un
  poco. Los techos de los tres edificios con fachada generada suben otros 25 cm.
- `carasOcultas` quita de los modelos las caras que nadie ve desde el paseo. **Si el recorrido cambia y pasa por detrás de un
  edificio, hay que sacar esa cara de la lista y volver a compilar.**
- EIC solo aparece si fue el último edificio reconocido y la cámara está a 22 m o menos.

Las fachadas son interpretaciones. Estas fotos guiaron materiales y proporciones; no muestran esos edificios:

| Época | Referencias |
|---|---|
| 1950 | [Calle Aldunate, Surdoc](https://fotografia.surdoc.cl/registro/30-717/pdf#page=2) y [Memoria Chilena](https://www.memoriachilena.gob.cl/602/w3-article-70341.html) |
| 1980 | [Municipalidad de La Serena](https://www.enterreno.com/moments/municipalidad-de-la-serena-1980-8429?page=1) y [campus San Joaquín](https://archivouc.uc.cl/handle/123456789/14464) |
| 2000 | [Escuela de Medicina UC](https://www.archilovers.com/projects/172939/uc-medical-school.html) y [biblioteca de Guayacán](https://www.ucn.cl/comunicaciones-ucn/noticias/biblioteca-del-campus-guayacan-ucn-habilita-servicio-de-prestamo-y-devolucion-de-libros/) |

Los textos de «Historia» hablan de la sede y del puerto, porque no se encontró la historia propia de cada edificio. Salen de
[UCN, aniversario de la sede Coquimbo](https://www.noticias.ucn.cl/destacado/sede-coquimbo-celebro-por-primera-vez-su-aniversario/)
y de la página de Memoria Chilena sobre calle Aldunate.

## El tren de 1950

Es un evento del recorrido, no un dato histórico del campus: el trazado y la locomotora son ilustrativos.

- La vía mide 64 m. Baja desde el patio, dobla y sigue entre X1 y Teología. Está fija en `PaseoTrainPath`; si se mueven las
  cajas hay que revisarla.
- La primera vez se llama apuntando dos segundos a un círculo. Si nadie apunta, pasa solo a los 20 s. Después espera 25 s entre una pasada y la siguiente.
- Se desvanece si la cámara queda a menos de 1,65 m de la vía o si se pierde la posición.
- El sonido lo sintetiza la app. No hay grabaciones.

Los tiempos y distancias están en `PaseoTrainPass.cs`.

## Decisiones que conviene conocer

| Decisión | Motivo |
|---|---|
| Localizador propio, sin servicios externos | Funciona sin internet y sin pagar licencias por uso. Una versión anterior usaba un SDK comercial; ya no queda nada de él |
| Un marco para todo el campus | Reconocer un edificio sirve para ver los vecinos |
| Oclusión apagada | El borde se veía pixelado y gastaba cerca de 0,5 W. Personas y árboles no tapan los modelos. Se puede encender en DEV |
| 30 cuadros por segundo al mirar, 60 al tocar o con el tren cerca | La cámara entrega 30; dibujar más solo calienta el teléfono |
| Emparejar con ONNX Runtime | Da el mismo resultado que OpenCV y baja de 1,2–1,7 s a 0,4–0,55 s |
| Consultas cada 12 s con el teléfono quieto | La misma imagen da la misma respuesta |
