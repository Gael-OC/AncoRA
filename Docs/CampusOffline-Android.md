# AncoRA Campus Offline

Para trabajar con los mapas propios, usa el proyecto aislado y el APK DEV de Campus Offline. El [informe del 17 de diciembre](CampusOffline-Localizacion-2026-12-17.md) contiene las pruebas de localización, seguimiento y alineación de la versión 0.6.4.

La prueba Android usa el marco de seguimiento de AR Foundation y ARCore. Tras confirmar la ubicación, la raíz común `AnclaCampus` coloca las cuatro cajas del paseo y la visibilidad se decide por edificio. Los modelos históricos existentes de Teología, Ciencias Básicas y X1 se instancian cuando su edificio se acerca o entra en vista. EIC conserva su caja. La bienvenida, las tarjetas, el parque y el selector de épocas reutilizan componentes del paseo.

**Prueba** abre el panel con fachada candidata, inliers, confianza, motivo de descarte, memoria de Unity, FPS y tiempos. **Volver a localizar** inicia un intento nuevo y vuelve a medir la primera pose. **Reproducir siguiente pose** recorre poses calculadas previamente y un rechazo de control. La reproducción usa una cámara virtual en el punto estimado y se identifica en pantalla. **Procesar foto de prueba**, disponible al copiar una consulta por ADB, ejecuta el mismo XFeat y PnP del APK con luminancia grabada y se identifica como reproducción.

## Exportar el mapa

El modelo principal es `resultados-a5000/corridas/sift-incremental/modelo-metrico` del paquete `~/ancora-mapa-campus-2026-11-13` en `servidor-ucn`. Las cinco cámaras son `OPENCV`. Sus imágenes calibradas van de 4000×3000 a 4096×3072, incluida una cámara 4096×2304. Las focales ajustadas van de 2665,9 a 2772,7 px. Los intervalos de distorsión son k1 0,0253–0,0793 y k2 −0,0620 a −0,0228. El exportador usa los cuatro términos de distorsión de cada cámara para proyectar sobre la referencia tal como fue capturada. Convierte los centros de píxel de COLMAP al convenio de OpenCV y ajusta ambos ejes al reducir a 640×480. En las referencias procesadas, las medianas por cámara del error de reproyección a ese tamaño quedaron entre 0,19 y 0,22 px. [Modelos de cámara de COLMAP](https://colmap.github.io/cameras.html)

El índice contiene 1.740 vistas a pie, firmas VLAD cuantizadas y sus centros y ejes ópticos. Cada paquete aporta 15.000 puntos elegidos por consenso de descriptor en dos o más referencias, error de reproyección y reparto en celdas de 45 cm. Ocupa 1,14 MB por sector en disco. Cada registro tiene tres coordenadas `float32` ENU en metros y 64 componentes XFeat `int8`. Los cuatro paquetes, índice y ONNX suman unos 9,9 MB. Se usan las poses y observaciones COLMAP para asociar el descriptor XFeat al punto 3D. Las clases de vuelo se excluyen del índice de localización.

Desde la raíz, con Python 3.12, OpenCV, NumPy, SciPy, Pillow, PyTorch, ONNX y ONNX Runtime en el entorno. El repositorio de XFeat se prepara una vez con `offline.py preparar --methods xfeat-lighterglue` o clonando el commit fijado por el exportador. El modelo 640×480 se verificó en Mac contra PyTorch con error máximo de 3,8×10⁻⁶.

```sh
T=Tools/LocalizacionOffline
OUT="$T/salida/campus"
MODELO=/ruta/paquete/resultados-a5000/corridas/sift-incremental/modelo-metrico
PAQUETE=/ruta/paquete

mkdir -p "$OUT"
python "$T/exportar_onnx.py" --width 640 --height 480 --output "$OUT/xfeat-640x480.onnx"
python "$T/registrar_campus.py" --source "$MODELO/puntos.ply" \
  --target Escenas/Campus/Campus.ply --output "$OUT/registro.json"
python "$T/campus_offline.py" exportar --model "$MODELO" --catalog "$PAQUETE/catalogo.csv" \
  --photos "$PAQUETE/fotos" --onnx "$OUT/xfeat-640x480.onnx" --alignment "$OUT/registro.json" \
  --output "$OUT/mapa" --points 15000 --holdout-step 12
```

Para transferir menos datos, `colmap_campus.py --model … --catalog … --photos … --output …` copia solo observaciones y puntos de las referencias a pie y reduce las fotos conservando el encuadre. El recorte escribe un subconjunto para este exportador, sin tracks completos para un mapper. Usa `recorte/modelo`, `recorte/catalogo.csv` y `recorte/fotos` en el comando de exportación. `--sectors Teologia` limita la primera iteración. `--exclude-session` reserva pasadas completas y `--holdout-step` reserva observaciones del catálogo con exclusión de hashes. Los JPEG nuevos se verifican por SHA-256 contra ese catálogo.

## Ejes y seguimiento

COLMAP entrega `T_cv←enu`, con la cámara óptica en derecha, abajo y delante. El campus visual está en este, arriba y norte. El registro estima un giro alrededor de la vertical y una traslación, con escala 1. Se aplica una sola vez al campus completo.

```text
T_campus←ópticaUnity = T_campus←enu · inverse(T_cv←enu) · diag(1,-1,1,1)
T_sesión←campus = T_sesión←ópticaUnity · inverse(T_campus←ópticaUnity)
```

La reflexión ENU a campus y la reflexión local de la Y óptica producen una rotación propia de Unity. Para la pose física de ARCore se refleja Z en ambos marcos de OpenGL. Se leen el eje físico y el sello temporal del `ArFrame` asociado a la imagen, y se descartan capturas cuyo sello o dimensiones no concuerden. Se gira la luminancia en cuartos de vuelta según la vertical física. La misma rotación se aplica a los intrínsecos y a los ejes locales de la pose al reducir la imagen con bandas laterales cuando corresponde. Así el giro de pantalla queda fuera del cálculo óptico. Las pruebas de Unity cubren el centro, el eje óptico, la escala de las cuatro cajas y el rechazo de matrices no rígidas. [Pose física de cámara en ARCore](https://developers.google.com/ar/reference/c/group/ar-camera)

El índice visual ordena las vistas de todo el campus en una sola inferencia. El GPS aporta una penalización acotada de proximidad. La orientación magnética de Android solo aporta una pista si el sensor ofrece precisión y tiempo válidos, se puede aplicar la declinación y la lectura cambia al girar. Tras alinear, la posición y los ejes de la cámara óptica se pasan a ENU para puntuar fachadas dentro del campo de visión calculado con los intrínsecos.

La verificación usa vecinos con prueba de razón y puntos 3D únicos, PnP/RANSAC, refinamiento LM, profundidad positiva, 24 inliers como mínimo, cobertura de imagen y extensión 3D. Resultados geométricos fuertes y discrepantes se rechazan. El motor examina los primeros candidatos y amplía la búsqueda cuando falta soporte. Solo un trabajo pesado puede estar en curso y los resultados de una sesión anterior se descartan. ARCore sostiene el campus tras el primer anclaje. Las correcciones pequeñas se suavizan y las medianas necesitan una segunda pose concordante. Al perder seguimiento se ocultan las cajas y al recuperar se localiza otra vez.

Registro aproximado frente a la nube visual previa. Las medianas de vecino cercano fueron 0,34 m en Teología, 0,34 m en Ciencias Básicas, 0,27 m en X1 y 0,67 m en EIC. El p90 de EIC fue 2,47 m. Estas distancias caracterizan el registro entre nubes y la colocación absoluta de cada caja sigue pendiente de control en terreno.

## Ensayo con las fotos del 14 de diciembre

```sh
FOTOS=/ruta/drive-download-20261214T153032Z-1-001
python "$T/campus_offline.py" inventariar-jpeg --photos "$FOTOS" \
  --labels "$T/consultas-2026-12-14.json" --catalog "$PAQUETE/catalogo.csv" \
  --assume-focal-mm 23 --output "$OUT/nuevas-consultas.json"
python "$T/campus_offline.py" localizar --map "$OUT/mapa" \
  --queries "$OUT/nuevas-consultas.json" --output "$OUT/nuevas-poses.json"
```

Se revisaron las imágenes antes de evaluar y se anotaron varias fachadas admitidas en 17 tomas mixtas. Las 30 fotos Xiaomi 14 y Galaxy S25 tienen focal equivalente de 23 mm en EXIF. Las otras 35 carecen de focal y se ensayaron con el supuesto explícito de 23 mm y centro de imagen. Son intrínsecos aproximados para JPEGs. Los resultados no certifican error métrico absoluto de estas poses.

| Fachada principal | Poses aceptadas | Fotos |
| --- | ---: | ---: |
| Teología | 25 | 27 |
| EIC | 10 | 13 |
| Ciencias Básicas | 8 | 9 |
| X1 | 14 | 16 |
| Total | 57 | 65 |

Todas las poses aceptadas devolvieron una fachada anotada. Ocho fotos quedaron sin pose. Con 10.000 puntos por sector se aceptaron 52 de 65 y con 15.000, 57 de 65. El ensayo paralelo a la compilación en el Mac dio medianas de 343 ms y 478 ms respectivamente, desde la lectura del JPEG hasta la pose. Se conservaron 15.000 para esta prueba. Seis fotos de Teología volvieron a aceptarse dando al ranking una posición GPS artificial junto a X1. Se rechazaron cuatro negativos, tres recortes de pavimento, árbol y pasto/muro sin fachada suficiente, y una foto de fachada ajena del Panteón de París, de Jean-Christophe BENOIST, CC BY 3.0, utilizada solo en el banco local. [Foto de control](https://commons.wikimedia.org/wiki/File:Paris-Pantheon-Facade.jpg)

Comparación de Teología con las mismas fotos e intrínsecos, 15.000 puntos y descriptores XFeat en ambas reconstrucciones. SIFT incremental aceptó 23 de 27 fotos de Teología como fachada principal y DISK global, 18 de 27. Ninguno aceptó una pose de Teología en las 35 vistas en que no se anotó Teología. Esta comparación mide la superficie geométrica que sostiene el mismo localizador y usa paquetes de Teología únicamente. El mapa completo del APK usa SIFT incremental.

## Compilar y auditar

Unity 6000.6.0f1 con soporte Android, SDK/NDK y JDK del editor. El generador prepara una copia separada y conserva las referencias de AR Foundation y del paseo. Omite el SDK de Immersal, sus objetos de escena y todos los `.bytes`. Verifica las sumas de las dependencias y conserva una sola biblioteca C++ de la NDK para OpenCV. El proyecto generado incluye los textos de licencia de [XFeat](https://github.com/verlab/accelerated_features/tree/e92685f57f8318b18725c5c8c0bd28c7fe188d9a), [OpenCV](https://github.com/opencv/opencv/tree/4.12.0), [ONNX Runtime](https://github.com/microsoft/onnxruntime/tree/v1.22.0) e Inter. Las fotos, nubes, ONNX, paquetes de puntos y builds quedan en la carpeta local ignorada.

```sh
DEPS="$OUT/deps-android"
UNITY=/Applications/Unity/Hub/Editor/6000.6.0f1/Unity.app/Contents/MacOS/Unity
PROYECTO="$PWD/$OUT/proyecto-android"
APK="$PWD/$OUT/AncoRA-Campus-Offline.apk"

sh "$T/Android/obtener-deps.sh" "$DEPS"
python "$T/Android/preparar.py" proyecto --project "$PROYECTO" --deps "$DEPS" \
  --map "$OUT/mapa" --replay "$OUT/nuevas-poses.json"
ANCORA_OFFLINE_APK="$APK" "$UNITY" -batchmode -nographics -quit -projectPath "$PROYECTO" \
  -buildTarget Android -executeMethod AncorRA.Editor.CampusOfflineBuild.Android -logFile "$OUT/unity-android.log"
python "$T/Android/preparar.py" auditar "$APK"
```

El APK ARM64 usa el identificador `cl.ancora.campusoffline`. ARCore debe estar instalado en el teléfono. La foto de consulta se puede procesar directamente en Android sin copiarla al APK.

El APK 0.5.0 de prueba admite el paquete lateral de Teología y dos reintentos de luminancia. El mapa reforzado se genera a partir del mismo COLMAP métrico y el APK valida el paquete opcional al cargarlo. [Refuerzo del costado de Teología y luz dura](CampusOffline-Refuerzo-Teologia.md)

Desde la versión 0.5.1, las cajas offline respetan el búfer de profundidad y los píxeles fiables de profundidad cercana de ARCore. En vivo, EIC aparece después de confirmar una pose de EIC en el ciclo de búsqueda actual y a un máximo de 22 m horizontales del perímetro de su caja. La reproducción sigue mostrando los cuatro edificios para inspeccionar el registro.

La versión 0.6.1 usa bordes amarillos finos sin relleno para las cajas de diagnóstico. EIC se dibuja como dos alas y se muestra en vivo mientras EIC sea la última fachada confirmada y la cámara esté a 22 m o menos del contorno de un ala. X1 ajusta el límite delantero y la base, Teología el ancho y el plano de fachada y Ciencias Básicas el giro y la profundidad. Los ajustes salen de la nube métrica SIFT y se contrastaron con proyecciones en fotos registradas. La colocación física se comprueba en terreno.

La versión 0.6.5 DEV incorpora el [tren de 1950 actualizado](Tren1950.md), con vía en subida, sonido por vagón y fachadas de época. Tras localizar el campus en vivo, selecciona 1950 y apunta durante dos segundos al círculo entre Ciencias Básicas y Teología desde la zona de observación. Durante la reproducción de poses, la calibración y la pausa de la cámara, el tren queda desactivado.

La versión 0.6.6 DEV incorpora el [rediseño de interfaz](DISENO-INTERFAZ.md) con bienvenida UCN, ayuda dedicada, visor por estado, tarjeta compacta e ícono adaptativo. El APK admite uso vertical y horizontal. El panel de Prueba conserva los controles de localización y grabación y puede desplazarse en pantallas bajas.

La versión 0.6.3 incorpora la [ficha del edificio](DISENO-INTERFAZ.md#ficha-del-edificio) del Paseo. El botón «Conocer el edificio» aparece si el `edificio.json` tiene una descripción. La foto y el año se muestran cuando están disponibles.

Desde la versión 0.6.4, la corrección comprueba las esquinas de todas las cajas visibles, incluida la de la fachada localizada. Si alguna esquina se desplazaría más de 1,6 m, mantiene el anclaje. Una corrección débil o con desplazamiento visible superior a 0,75 m pide otra observación concordante de la misma fachada. Al cambiar de fachada también se conserva el anclaje si la propuesta mueve más de 1 m el punto de la cámara o gira más de 6°. **Volver a localizar** permite reiniciar el anclaje. El ZIP registra el desplazamiento máximo de las cajas visibles en `max_desplazamiento_cajas_visibles_m`.

## Grabar un recorrido para revisar las cajas

En cámara en vivo, abre **Prueba → Grabar recorrido** antes de apuntar a EIC. Si ya hay un anclaje activo, usa **Volver a localizar** con la grabación activa. Detente unos segundos frente a cada edificio para que la app pueda intentar localizarlo. Sigue por X1, Teología y Ciencias Básicas en el mismo recorrido. Para comparar con una pose directa de una fachada, usa **Volver a localizar** y apunta a ella desde el mismo sitio. El reinicio queda registrado.

El botón **Detener** lleva el conteo de fotos. Al terminar, usa **Compartir último ZIP** en **Prueba**. La grabación se detiene al salir de la app o al llegar a 20 minutos o unos 240 MiB. El último recorrido se puede compartir después de reabrir la app.

- `fotos/` guarda la pantalla con las cajas normalmente cada segundo, con una ráfaga breve al aplicar una pose. Cada foto incluye la cámara y su proyección, la raíz del campus que se dibujó, el objetivo de la corrección y las dimensiones, posición y visibilidad de cada caja.
- `consultas/` guarda las imágenes de luminancia entregadas al localizador. `eventos.jsonl` enlaza cada consulta con sus intrínsecos, encuadre, pose de cámara, resultado y decisión de aplicar o descartar la corrección. Incluye los reinicios y los cambios de seguimiento.

La hora relativa empieza al tocar **Grabar recorrido**. Las poses y proyecciones se guardan como matrices de 4×4 por filas. El sello de una captura de pantalla es el del último frame de cámara notificado. Solo las consultas del localizador tienen imagen e intrínsecos sincronizados por sello. El ZIP se crea localmente y se comparte desde el selector de Android.

```sh
python "$T/campus_offline.py" consulta-android --queries "$OUT/nuevas-consultas.json" \
  --index 38 --output "$OUT/campus-query.bin"
adb push "$OUT/campus-query.bin" /sdcard/Android/data/cl.ancora.campusoffline/files/campus-query.bin
```

Abre **Prueba → Procesar foto de prueba** y revisa `adb logcat -s Unity`. Para probar en vivo, mantén cámara y seguimiento activos, apunta a una fachada y usa **Volver a localizar** como marca de inicio. Repite entradas, laterales, transiciones, negativos y recuperación de seguimiento con los mismos dispositivos en modo avión. Muestrea PSS del proceso con `adb shell dumpsys meminfo cl.ancora.campusoffline`, y usa los FPS periódicos y tiempos del panel para registrar la sesión.

## Resultados en el Xiaomi 15T

La versión corregida se instaló y ejecutó por USB con Android 16. El APK auditado contiene cuatro paquetes, el ONNX y los puentes nativos de ARCore, OpenCV y ONNX Runtime. El manifiesto final se verificó con `aapt` y no solicita Internet. El APK está firmado con el esquema v2 de Android. SHA-256 `315c3cc03b79836e85879f9f14cd3ba0e09cc40b3676bc3ddb75493532952b06`.

| Prueba | Primera pose desde el inicio de la búsqueda | Geometría |
| --- | ---: | --- |
| Teología en vivo, vertical | 3,86 s | 27 inliers tras un primer rechazo |
| EIC en vivo | 1,80 s | 72 inliers |
| Teología en vivo, recuperación de seguimiento | 3,16 s | 41 inliers |
| Otro arranque de Teología en vivo | 5,59 s | 27 inliers |
| Teología, foto nueva procesada por el motor Android | 0,58 s desde el botón | 92 inliers, modo Reproducción |

En la primera pose vertical de Teología se midieron 11 ms de captura, 140 ms de extracción, 11 ms de búsqueda, 101 ms de carga de datos, 1.212 ms de emparejamiento y 41 ms de pose en el intento aceptado. Su modelo quedó listo unos 66 ms después de aceptar la pose. El primer resultado válido de la versión anterior en horizontal tardó 0,90 s de inferencia y verificación. Los primeros intentos verticales de esa versión se descartaron porque la luminancia cruda se interpretaba con el eje de imagen girado.

La sesión con el APK corregido mantuvo alrededor de 30 FPS. Los muestreos de PSS del proceso alcanzaron unos 774 MiB durante el tramo en vivo y 787 MiB en reproducción. El contador de Unity alcanzó 88 MiB. La pantalla mostró la caja y el modelo de Teología sobre la fachada. Se observaron los estados buscando, pose confirmada, coincidencia insuficiente y seguimiento perdido, además de la recuperación. La sesión instrumentada inicial cubrió Teología y EIC. En las [capturas de campo posteriores](CampusOffline-Capturas-2026-12-14.md) se ven los cuatro edificios ubicados. La revisión confirma desajustes de contorno en Teología, EIC y Ciencias Básicas. Falta medir con registros asociados por intento en el Galaxy A50 y el POCO X3, y comprobar en terreno el ajuste absoluto de las cuatro cajas.

## Pruebas automatizadas

Ejecuta cada módulo Python en un proceso nuevo para evitar la colisión de OpenMP entre PyTorch y pycolmap en macOS.

```sh
for test in test_campus_offline.py test_offline.py test_exportar_onnx.py test_auditar_recorridos.py test_identidad_teologia.py test_sfm_aprendido.py; do
  python -m unittest discover -s "$T" -p "$test" || exit 1
done
"$UNITY" -batchmode -nographics -projectPath "$PROYECTO" -runTests -testPlatform EditMode \
  -testFilter AncorRA.Editor.CampusOfflineTests -testResults "$PWD/$OUT/pruebas-unity.xml"
```

Se aprobaron 38 pruebas Python en procesos separados y las ocho pruebas EditMode del APK corregido.

## Arquitectura integrada sin Immersal (20-dic-2026, rama `feat/sin-immersal`)

El proyecto principal (`Assets/Scenes/PaseoIngenieria.unity`) arranca ahora directamente con `CampusOfflineTour` y `CampusOfflineUi` bajo `AnclaCampus` (sin `com.immersal.core`, sin `.bytes` y sin modelos heredados `building.max` / `Rv_Building_3.obj`). Los plugins Java (`MobileLocalizer.java`, `CampusCalibrationFileProvider.java`), `CampusOfflineBuild.cs` y `CampusOfflineTests.cs` viven en `Assets/`; los binarios locales (`opencv.aar`, `onnxruntime-android.aar`, `Assets/StreamingAssets/CampusOffline/`, `Assets/CampusData/`) permanecen ignorados en Git. `Tools/LocalizacionOffline/Android/preparar.py` se conserva como auditor (`auditar`) y utilidad opcional.

Compilación ARM64 DEV del proyecto integrado (20–21 dic 2026, mapa `refuerzo/mapa-reforzado` con `TeologiaLateral.bin` + `nuevas-poses-sift.json`):
- **EditMode:** `148/148` aprobadas (`0` fallos, `0` omitidas).
- **APK DEV:** `Builds/Android/Dev/AncoRA-Campus-Offline-SinImmersal-DEV.apk` (`80 MB`, SHA-256 `2241a35d54456fe8d545bf99714ebb121644fb4002d915db12b91b82c4cf9ceb`).
- **Auditoría:** `preparar.py auditar` OK (4 sectores + `TeologiaLateral.bin`, XFeat, ONNX Runtime, OpenCV, ARCore, **0 firmas de Immersal**, **0 `.bytes`**); `aapt` confirma `arm64-v8a`, `minSdk 26`, `targetSdk 36`, **sin `INTERNET` ni `ACCESS_NETWORK_STATE`**.
- **Contenido PBR verificado en el build report:** `CampusModelos/{CienciasBasicas,EIC,Teologia,X1}.prefab` y **164 texturas PBR** (incluidas las **46** de `EIC`).
- **Nota:** sigue siendo un APK **DEV** (`cl.ancora.campusoffline`), no un release NORMAL.

## Pruebas visuales en emulador Android (20–21 dic 2026)

Probado en `Medium_Phone_API_37.0` (`arm64-v8a`, Android 17, SwiftShader GLES 3.1). Capturas locales (fuera de Git) en `Logs/emu-ui/` (detección inicial), `Logs/emu-ui-fix/` (verificación tras corrección) y `Logs/ui-preview/` (`PaseoUiPreview.RenderAll`). **Límite obligatorio:** el emulador **no** prueba localización real, cámara ARCore ni rendimiento/alineación física en terreno.

| Perfil | Resolución / DPI | Vertical | Horizontal |
| --- | --- | --- | --- |
| Compacto (Galaxy A50) | `720×1600` / `320 dpi` | Bienvenida limpia | Inicialmente recortaba «Coquimbo»/UCN; corregido con botón compacto «Reproducir pose» en fila |
| Estándar alto (Xiaomi 15T) | `1080×2400` / `440 dpi` | Bienvenida, Ayuda y cajón del ancla OK. Corregidos `Prueba` vs `? Ayuda`, píldora `Reproducción` vs `┌`/año grande y `1980` vs `┘` | Corregidos bienvenida, píldora centrada y fila de grabación en `Prueba` |
| QHD+ (Galaxy S25) | `1440×3120` / `560 dpi` | Bienvenida limpia (`390×390 Expand`) | Mismo ajuste de bienvenida horizontal |
| 16:9 bajo (peor caso) | `1080×1920` / `420 dpi` | Inicialmente UCN sobre botones; corregido con `paseo-welcome--short` | Inicialmente UCN recortado; corregido con fila horizontal + «Reproducir pose» |

Hallazgos corregidos y verificados (20–21 dic 2026, `Paseo.uss`, `PaseoWelcomeView.cs`, `CampusOfflineUi.cs`):
1. **`Prueba` vs `? Ayuda`:** en vertical, `Prueba` pasa a `top: 68px; left: 12px` y `campus-dev-panel` a `top: 108px`, sin solapar `? Ayuda`.
2. **Bienvenida en 16:9 vertical y todos los horizontales:** clase `paseo-welcome--short` para pantallas bajas (`< 760 pt`) y acción DEV compacta **«Reproducir pose»** (en fila junto a «Comenzar» en horizontal vía `.campus-welcome-actions`); el bloque UCN cabe completo en `1080×1920`, `1600×720`, `1920×1080`, `2400×1080` y `3120×1440`.
3. **Permiso de cámara denegado:** `CampusOfflineUi` usa ahora `PaseoPermissionFlow`; espera la caída del ancla y, si `CAMERA` se deniega, mantiene la bienvenida visible con aviso rojo y salida para reintentar o abrir Ajustes (verificado en emulador con `pm revoke`).
4. **Píldora de estado y visor:** `.paseo-camera--team .paseo-top` se ubica en la barra superior (`left: 140px; right: 12px; top: 8px; align-items: flex-end` en vertical; centrado en horizontal) y `.paseo-camera--drawer .paseo-finder { opacity: 0; }` oculta las esquinas del visor al abrir el cajón del ancla. Verificado con `PaseoUiPreview.RenderAll` (`1080×2400` / `2400×1080`, 28 PNG en `Logs/ui-preview/`).
5. **Fila de grabación en `Prueba`:** `campus-dev-recording-row` con `flex-wrap: wrap` y `flex-basis: 160px` para repartir ancho entre `Grabar recorrido` y `Compartir último ZIP`.

Pendiente en teléfonos físicos:
- En Android 17 emulador, `dumpsys activity activities` reportó `overrideOrientation=SCREEN_ORIENTATION_PORTRAIT` / `requestedOrientation=SCREEN_ORIENTATION_PORTRAIT` pese a `android:screenOrientation=0xd` (`FULL_USER`) en el manifiesto (se usó `wm set-ignore-orientation-request true` para las capturas horizontales). Revalidar rotación automática en teléfonos físicos Android 16/17.
- Sin excepciones C# ni errores de shader `EdificioPBR`; `android.permission.INTERNET not available?` confirmó modo offline; memoria Unity pico `81,6–82 MiB` en reproducción (`1–3 FPS` esperables por renderizado CPU SwiftShader en emulador).
