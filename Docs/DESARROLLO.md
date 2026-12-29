# Desarrollo

## Entorno

- Unity **6000.6.0f1** con Android Build Support, OpenJDK y Android SDK & NDK Tools. No uses otra versión: Unity convierte el
  proyecto y no se puede volver atrás.
- Los paquetes de Unity se descargan solos. OpenCV 4.12.0 y ONNX Runtime 1.22.0 los baja la primera compilación desde Maven
  Central (menú **AncoRA → Paseo → Descargar librerías de Android**). OpenCV no está en Git porque supera el límite de GitHub.
- No dejes el proyecto en OneDrive ni iCloud. Duplicaron archivos de configuración de realidad aumentada y la cámara quedó negra.

En los ejemplos, `UNITY` es el programa instalado por Unity Hub. En macOS:

```bash
export UNITY=/Applications/Unity/Hub/Editor/6000.6.0f1/Unity.app/Contents/MacOS/Unity
```

En Windows usa `Tools\UnityBatch.ps1`. Busca Unity en `C:\Program Files\Unity\Hub\Editor\6000.6.0f1`; si está en otro lugar, cambia
la ruta al inicio del script. Los registros quedan en `Logs\batch`. Para las pruebas:

```powershell
powershell -ExecutionPolicy Bypass -File Tools\UnityBatch.ps1 -Mode tests
```

Para cualquier otro comando de esta guía, pasa el nombre que va después de `-executeMethod`:

```powershell
powershell -ExecutionPolicy Bypass -File Tools\UnityBatch.ps1 -Mode method -Method AncorRA.Editor.CampusOfflineBuild.BuildDevAndroid
```

**Cierra el Editor antes de usar la terminal.** Unity no abre dos veces el mismo proyecto.

## Antes de entregar un cambio

1. **Preparar la escena**, solo si cambiaron datos, cajas o modelos. Son dos comandos, en este orden:

   ```bash
   "$UNITY" -batchmode -quit -projectPath "$PWD" -buildTarget Android -executeMethod AncorRA.Editor.PaseoSetup.Prepare -logFile Logs/preparar.log
   ```

   ```bash
   "$UNITY" -batchmode -quit -projectPath "$PWD" -buildTarget Android -executeMethod AncorRA.Editor.CampusOfflineBuild.Prepare -logFile Logs/preparar-app.log
   ```

   El primero hornea los modelos y arma la escena; es el mismo del menú **AncoRA → Paseo → Preparar escena del paseo**. El segundo
   aplica las secciones de las cajas y quita las caras ocultas. Sin él falla una prueba. Compilar también lo ejecuta.

2. **Pruebas.** Unos 4 a 7 minutos; deben pasar las 137. En el Editor: **Window → General → Test Runner → EditMode**.

   ```bash
   "$UNITY" -batchmode -projectPath "$PWD" -buildTarget Android -runTests -testPlatform EditMode -testResults Logs/pruebas.xml -logFile Logs/pruebas.log
   ```

   Sin `-quit` y sin `-nographics`: con el primero Unity se cierra antes de probar y con el segundo se saltan las que dibujan.
   No filtres por `AncorRA.Tests`: deja fuera parte de las pruebas.

3. **Compilar.** DEV para el equipo y NORMAL para el público:

   ```bash
   "$UNITY" -batchmode -quit -projectPath "$PWD" -buildTarget Android -executeMethod AncorRA.Editor.CampusOfflineBuild.BuildDevAndroid -logFile Logs/dev.log
   ```

   ```bash
   "$UNITY" -batchmode -quit -projectPath "$PWD" -buildTarget Android -executeMethod AncorRA.Editor.CampusOfflineBuild.BuildNormalAndroid -logFile Logs/normal.log
   ```

4. **Revisar el APK:** mapa íntegro, librerías presentes y sin permiso de internet. Usa Python 3.11 o posterior.

   ```bash
   python3 Tools/LocalizacionOffline/Android/preparar.py auditar Builds/Android/Release/AncoRA-Paseo.apk
   ```

5. **Probar en el campus.** Que compile no demuestra que los edificios calcen.

Si cambiaste las herramientas del mapa, corre también sus pruebas, con el [entorno de Python](MAPAS.md#preparar-el-computador) activado:

```bash
python -m unittest discover -s Tools/LocalizacionOffline
```

Compilar modifica la escena, los modelos recortados y `ProjectSettings`. Revisa `git diff` y guarda solo lo que querías cambiar.

### Instalar

Activa la depuración USB en el teléfono, conéctalo y ejecuta:

```bash
adb install -r Builds/Android/Dev/AncoRA-Paseo-Dev.apk
```

Los APK se firman con la clave de depuración de cada computador. Si Android responde `INSTALL_FAILED_UPDATE_INCOMPATIBLE`,
el teléfono tiene uno firmado en otro. Hay que desinstalarlo, y se pierden los recorridos y ajustes guardados.

El número de versión se cambia en `CampusOfflineBuild.BuildProfile`.

## DEV y NORMAL

| | DEV | NORMAL |
|---|---|---|
| Para quién | Equipo | Visitantes |
| Identificador | `com.ancora.ucnar.paseo.dev` | `com.ancora.ucnar.paseo` |
| Archivo | `Builds/Android/Dev/AncoRA-Paseo-Dev.apk` | `Builds/Android/Release/AncoRA-Paseo.apk` |
| Herramientas del equipo | Sí | No se crean |

Se pueden instalar las dos en el mismo teléfono. Reglas:

- Toda herramienta técnica o función a medias queda solo en DEV. La condición es `PaseoDebug.Enabled`; no inventes otra.
  Los archivos que solo sirven al equipo van además dentro de `#if UNITY_EDITOR || DEVELOPMENT_BUILD`, para que no entren en NORMAL.
- NORMAL no muestra botones sin acción, secciones vacías, «próximamente» ni datos de ejemplo. Si algo no está listo, no aparece.
- Un botón invisible o un gesto secreto no es una separación: en NORMAL el código no debe crear la herramienta.
- Los errores reales (sin cámara, sin ubicación, teléfono no compatible) sí se muestran, con una salida clara.
- No presentes un modelo como reconstrucción histórica verificada.

### Herramientas de DEV

Toca cinco veces la marca «DEV», arriba a la izquierda. El panel permite volver a localizar, ver diagnóstico, calibrar cajas,
encender la oclusión, reproducir posiciones guardadas y **grabar un recorrido**.

La grabación guarda capturas, las imágenes que recibe el localizador y un `eventos.jsonl` con la posición y el resultado de cada
intento. Se detiene al salir, a los 20 minutos o a unos 240 MB, y se comparte como ZIP. Es la mejor forma de investigar un
problema de terreno, porque después se puede repetir en el computador.

`Tools/MedirRendimiento.py` mide consumo, cuadros por segundo y tiempos en un teléfono con la app DEV. El inicio del archivo
explica los cuatro pasos. La foto que usa por defecto es de un recorrido nuestro: con otro, indica una con `--foto`. Mide sin cable y con la batería bajo 34 °C: entre corridas iguales hay ±0,4 W de diferencia.

## Interfaz

La usan visitantes, muchos de ellos mayores. El diseño imita los letreros enlozados de un puerto.

- **Un mensaje a la vez**, en la placa de abajo. Se decide en `PaseoGuide.Decide`.
- La cámara es la pantalla. Encima van solo la placa, «Ayuda» y las esquinas mientras busca.
- Los textos nunca se tapan entre sí ni con dibujos. Son cortos y con palabras comunes.
- Botones de 56 a 64 puntos de alto; enlaces y cerrar, 48. Títulos de 29 a 34, textos de 17 a 30 y notas de 16 a 18.
- Nada técnico fuera de DEV.
- Nada aparece ni desaparece de golpe: usa `PaseoUiKit.SetHidden`.
- Coloca todo contra los márgenes de `PaseoScreen` (`EdgeLeft`, `EdgeRight`, `EdgeTop`, `EdgeBottom`), que cuentan la cámara
  frontal y las esquinas redondeadas. La placa no puede cubrir más del 40 % de la pantalla.
- Debe funcionar en vertical, horizontal, teléfonos chicos y tabletas.

| Uso | Color |
|---|---|
| Placas y botones | azul `#15447C` |
| Texto sobre azul, hojas | crema `#F6F1E4` |
| Texto sobre crema | tinta `#14263D` |
| Lo reconocido y las pistas | amarillo `#F2B705` |

Letras: Barlow Condensed en letreros y botones, Barlow para leer, Inter en el panel del equipo. Los estilos están en
`Assets/AncoRA/Paseo/_Ui/Paseo.uss`.

**Ver las pantallas sin teléfono:** menú **AncoRA → Paseo → Vista previa de la interfaz (PNG)**. Deja todas en `Logs/ui-preview/`.
Si pones ahí `fondo-vertical.jpg` y `fondo-horizontal.jpg`, las usa como imagen de cámara.

Los fondos, placas, íconos y el ancla se dibujan con `python3 Tools/GenerarEnlozado.py` (necesita Pillow y Google Chrome; fuera de macOS, indica su ruta en la variable `CHROME`). Cambia el
script, no los PNG.

## Textos y fachadas

- **Historia de un edificio:** `descripcion` en su `edificio.json`. También acepta `construido` y `foto` (un archivo en la misma
  carpeta). Sin descripción no aparece el botón. Después, prepara la escena.
- **Fachadas generadas:** `PaseoPeriodBuilding*.cs`. `PaseoPeriodBuilding.Relief.cs` lo escribe `Tools/RelievesBlender.py`;
  `Interiores.jpg`, lo que se ve tras las ventanas, `Tools/InterioresBlender.py`. Se ejecutan desde la raíz con
  `blender --background --factory-startup --python <script>`.
- **Modelos de Blender:** `Tools/ModelosBlender/`. Están las fuentes `.blend` y los scripts que las crean y exportan.
  Teología 1950 se exporta aparte, con `export_teologia_1950_unity.py`. **Si vuelves a exportar un modelo que ya existe,** borra antes
  sus mallas en `Assets/AncoRA/Paseo/_Modelos/` (`<Edificio>-<época>.asset` y su `.meta`): `Prepare` reutiliza las que encuentra.

## Problemas ya resueltos

| Síntoma | Causa |
|---|---|
| Cámara negra | `Assets/XR/XRGeneralSettings.asset` con objetos duplicados. Android debe tener un solo `ARCoreLoader` |
| Un cambio en la escena desaparece | `Prepare` la rearma desde los datos. Cámbialo en `edificio.json`, en las cajas o en `PaseoSetup` |
| Un campo nuevo de un componente queda vacío | La escena guardó el valor viejo. Asígnalo en `Prepare` |
| Las cajas se mueven más mientras más lejos | El mapa está inclinado: ver `--up` en [MAPAS.md](MAPAS.md#3-llevar-el-modelo-al-marco-del-campus) |
| La posición sale girada 90° | La imagen de la cámara viene en la orientación del sensor. `CampusCamera` la gira y ajusta la óptica |
| Faltan registros en `adb logcat` en Xiaomi | El sistema recorta los mensajes. Usa la grabación de recorridos |
| La memoria crece al cambiar de época | Hay que destruir en `OnDestroy` las mallas y materiales creados en ejecución |
