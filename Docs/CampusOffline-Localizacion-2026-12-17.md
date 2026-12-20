# Localización de Campus Offline · 17 de diciembre de 2026

## Alcance

La entrega se concentra en **AncoRA Campus Offline DEV** con el mapa propio SIFT incremental y ARCore. La rama `mejoras-campus-offline` partía de `4ecbe0e` con el árbol limpio. El generador de Campus Offline crea un proyecto Android aislado, toma la escena y los recursos visuales de Paseo y excluye el SDK, los componentes y los mapas `.bytes` de Immersal. El generador y el preprocesador de build exigen Android DEV para esta variante. NORMAL no tiene una compilación validada en esta entrega.

En el proyecto de origen queda la ruta histórica de Paseo. Allí la imagen CPU de AR Foundation entra en `PaseoLocalization / Core.LocalizeImage` con los `.bytes` registrados. `PaseoPoseProcessor` filtra la pose calculada por el SDK antes de mover el XR Space. La configuración de esa demo busca Teología y conserva los otros mapas configurados. Esa ruta es ajena a la prueba y al APK descritos aquí. La nube PLY aporta geometría para inspeccionar y registrar. El localizador propio necesita el índice visual, descriptores vinculados con puntos 3D, paquetes por fachada y el modelo XFeat que produce esos descriptores.

## Inventario y separación

| Conjunto | Uso | Datos comprobados |
| --- | --- | --- |
| SIFT incremental del 11 de noviembre y vuelos de apoyo | Construcción ya realizada | Catálogo de 2.954 entradas, 1.896 JPEG reducidos y modelo COLMAP binario recortado. La nube PLY tiene 2.782.300 vértices. El recorte conserva observaciones suficientes para exportar y medir controles, con tracks incompletos para rehacer SfM. |
| Fotos del Campus 1 | Comprobación visual y diagnóstico de encuadre | 65 JPEG horizontales del 14 de diciembre, con etiquetas previas por fachada y varias fachadas admitidas en tomas mixtas. 21 del Xiaomi 14, 9 del Galaxy S25 y 35 sin dispositivo identificado. |
| fotos del campus 2 | Diagnóstico de encuadre y luz | 145 JPEG, 90 verticales y 55 horizontales según geometría y EXIF. Hay tres del Xiaomi 15T; el resto carece de modelo EXIF. Incluye corredor, entradas, esquinas, contraluz y sol directo, roll del teléfono y series muy cercanas entre sí. |
| Recorridos del 15 de diciembre, 13:35 y 13:57 UTC | Evaluación por recorridos completos | Xiaomi 15T con Campus Offline 0.6.0. 22 y 21 consultas PGM de 640×480. Cada consulta tiene sello de sensor, intrínsecos, encuadre, pose óptica de ARCore y perfil de luminancia. Hay 41 resultados, dos consultas sin resultado final y 231 JPG de revisión con JSON de proyección, pose y cajas. |
| Controles negativos | Evaluación de rechazo | Árbol, pavimento, pasto y fachada ajena del banco previo. Los recorridos también incluyen tres vistas sin una fachada utilizable, entre ellas cielo y una persona en primer plano. |

Los JPEG muestran las cuatro fachadas, tomas frontales y oblicuas, planos cercanos y vistas más abiertas. El rango en metros carece de medida independiente. Solo 33 JPEG traen focal equivalente EXIF. En 177 se usó el supuesto explícito de 23 mm y centro de imagen. También se supone cámara ideal para los JPEG. Los PGM conservan los intrínsecos que acompañaron a la consulta móvil.

Los 210 JPEG tienen SHA-256 distintos y ninguno coincide con el catálogo original. La búsqueda de similitud por hash de gradientes de 64 bits detectó una pareja casi idéntica en la segunda carpeta con distancia 2, `1797269333056.jpg` y `1797269333080.jpg`, y ninguna coincidencia a distancia ≤3 con las referencias reducidas. El hash visual no descarta encuadres cercanos con distinto recorte o punto de vista. Se conservaron ambas carpetas y los dos recorridos como grupos completos. Las medidas por imagen incluyen fotogramas correlacionados. Las dos carpetas del día 14 ya se usaron en experimentos previos del repositorio. Los recorridos del día 15 se reservaron completos para evaluar el localizador, aunque algunos eventos ya habían motivado pruebas del filtro existente. No se incorporaron fotos nuevas al mapa ni se transfirieron archivos del servidor.

El mapa de Descargas y `salida/campus/mapa-v1` coinciden archivo por archivo. El build usa `salida/campus/refuerzo/mapa-reforzado`, con el mismo registro y 1.740 vistas indexadas. Teología aporta 476 vistas, EIC 470, X1 406 y Ciencias Básicas 388. Cada sector tiene 15.000 puntos. El refuerzo lateral de Teología contiene 12.000 puntos de 308 referencias existentes. SHA-256 del índice reforzado `345e41a5161b0185d19a78fc7fca815590e3ce06b2a40524192bc68029aa590c`.

El APK de Descargas es el experimental 0.1.0 (1), ARM64, con depuración activa. Empaqueta `mapa-v1`. Usa el mismo identificador y certificado Android de la 0.6.4, por lo que la instalación es una actualización de ese paquete. No se hizo una instalación ni se tocaron datos de un dispositivo.

## Del sensor a la colocación

- **Cobertura y reconocimiento.** `CampusCamera` toma luminancia, intrínsecos y pose física del mismo ArFrame. Corrige la orientación óptica y normaliza el encuadre. XFeat selecciona descriptores en 640×480, VLAD ordena las fachadas y el motor verifica correspondencias con PnP/RANSAC y refinamiento LM. Los recorridos confirman que el emparejamiento consume la mayor parte del tiempo. Las vistas ladeadas, los planos de muro liso y las consultas con poca fachada visible son sensibles al encuadre. XFeat ahora excluye las bandas artificiales y su borde antes de asignar los cupos de puntos de interés.
- **Recuperación.** Al agotarse los reintentos previos se prueba un recorte central de 4/3× cuando aporta otro campo de visión. El muestreo Android parte de la luminancia del sensor y compone el mismo cambio con los intrínsecos. Hacen falta los mismos mínimos de correspondencias, reproyección, cobertura y geometría. Cualquier pose obtenida con este recorte pide corroboración. Para corroborar una pose débil del encuadre completo se programa el siguiente intento tras 0,10 s en vez de 0,75 s. Es una reducción de 650 ms en la espera del temporizador cuando ya se obtuvo una pose que pide confirmación.
- **Marcos y seguimiento.** PnP entrega cámara OpenCV desde el mapa ENU. El registro lo lleva a campus y la pose óptica sincronizada de ARCore determina la raíz que coloca las cajas. Se conserva el control de vertical de 5° y el giro nivelado alrededor del centro de cámara. Se invalida el trabajo pendiente al perder ARCore, incluso si se recupera entre cuadros, o al cambiar la sesión nativa. El visitante recibe indicaciones breves de búsqueda y recuperación; las causas técnicas quedan en el panel DEV.
- **Protección del anclaje.** El límite anterior cubría las otras cajas visibles y podía dejar pasar un giro alrededor de la cámara que desplazara la propia fachada que produjo la pose. Ahora se evalúan todas las cajas visibles y se conserva el anclaje si alguna esquina se desplazaría más de 1,6 m. Una corrección débil requiere acuerdo reciente. Una regresión automatizada aplica una propuesta de 3° alrededor de la cámara, que movería 2,09 m una esquina de una fachada a 40 m. La raíz se conserva incluso cuando se repite esa propuesta.
- **Alineación física.** El registro existente tiene medianas de distancia entre nubes de 0,34 m en Teología, 0,34 m en Ciencias Básicas, 0,27 m en X1 y 0,67 m en EIC. En EIC el p90 llega a 2,47 m, lo que hace prioritario contrastar el marco y las dos alas en sitio. Se reprodujeron los controles de parapeto con dos y tres fotos registradas. La reproyección máxima fue 0,95 px en Teología y 1,60 px en Ciencias Básicas. Esos controles se derivan del propio modelo y cubren un vértice por edificio. Se conservaron el registro, las cajas medidas, los tamaños y las posiciones de contenido.

## Comparación sobre las mismas imágenes

Reproducción Python/OpenCV en Mac, mapa reforzado fijo y orden de entrada idéntico. El banco aplica a los PGM el perfil de luminancia registrado. Carece de las pistas GPS y del estado del anclaje que intervienen en Android. El recorte se evalúa sobre la misma imagen rechazada. En PGM parte de la imagen exportada, que ya está reducida, y no reproduce el siguiente fotograma crudo que capturaría el APK. Cada aceptación corresponde a una pose geométrica candidata. La aparición de contenido para las poses recuperadas depende además de la confirmación temporal.

| Conjunto | Base 0.6.3 | Mismo primer encuadre 0.6.4 | Con oportunidad de recorte |
| --- | ---: | ---: | ---: |
| Fotos del Campus 1, etiquetas completas | 57/65 | 57/65 | 59/65 |
| fotos del campus 2, aceptación geométrica | 43/145 | 43/145 | 67/145 |
| Recorrido 13:35, fachadas anotadas | 13/22 | 13/22 | 13/22 |
| Recorrido 13:57, fachadas anotadas | 10/21 | 10/21 | 11/21 |
| Negativos dedicados, poses aceptadas | 0/4 | 0/4 | 0/4 |
| Total de poses candidatas | **123/257 (47,9 %)** | **123/257 (47,9 %)** | **150/257 (58,4 %)** |

Los rechazos bajaron de 134/257 a 107/257 en este banco con recorte. Cero falsos positivos en los cuatro controles dedicados y en las tres vistas negativas anotadas de los recorridos. Todas las poses de las 65 fotos etiquetadas y de los recorridos apuntaron a fachadas visibles dentro de las etiquetas admitidas. Las 24 recuperaciones de la segunda carpeta se revisaron comparando la fachada devuelta con las hojas de contacto. Esta carpeta no tiene etiquetas exhaustivas para estimar la tasa de confusión de sus 145 imágenes.

| Fachada principal en las 65 fotos etiquetadas | Base | Con oportunidad de recorte |
| --- | ---: | ---: |
| Teología | 25/27 | 26/27 |
| Ciencias Básicas | 8/9 | 8/9 |
| EIC | 10/13 | 10/13 |
| X1 | 14/16 | 15/16 |

Entre las 24 poses recuperadas en la segunda carpeta hubo 9 de Teología, 7 de EIC, 5 de X1 y 3 de Ciencias Básicas. El recorte añadió una pose de Ciencias Básicas en el segundo recorrido. No se bajaron los umbrales de pose para conseguir estos resultados.

### Latencia, consistencia y terreno

- **Android observado con la versión 0.6.0:** 41 intentos completos, 22 poses geométricas y 15 aplicaciones incluyendo correcciones. En el primer recorrido la primera candidata llegó a 1,45 s de la primera consulta y el contenido apareció a 5,18 s. En el segundo ambos hitos llegaron a 3,35 s de la primera consulta. Son tiempos dentro de la grabación. En los 41 intentos las medianas fueron 179 ms para XFeat, 12 ms para búsqueda, 96 ms para carga, 1.297 ms para emparejamiento, 268 ms para pose y 1.812 ms en total. El p90 total fue 2.517 ms.
- **Tiempo de procesamiento antes y después en Mac:** se alternó el orden de los dos motores en 47 consultas pareadas (43 PGM y cuatro negativos), con dos hilos y calentamiento previo. Las medianas base → actual fueron 31,6 → 31,0 ms de extracción, 1,5 → 1,5 ms de búsqueda, 6,3 → 6,4 ms de carga, 145,7 → 149,3 ms de emparejamiento y 161,7 → 153,6 ms de pose. El total mediano fue 342 → 326 ms y el p90, 440 → 446 ms. La mediana de la diferencia por consulta fue −3 ms. El recorte añadió 543 ms de procesamiento mediano en las 134 consultas rechazadas del banco. Estos resultados no muestran una aceleración consistente del motor ni se trasladan al teléfono.
- **Consistencia del localizador:** la mediana de reproyección de las 123 poses compartidas fue aproximadamente 1,56 px. Con los 43 PGM, al componer el resultado con las poses ARCore registradas, las medianas de discrepancia en el punto de observación fueron 0,25 m y 0,41 m entre poses sucesivas, por recorrido. Para los cinco pares sucesivos con la misma fachada fueron 0,33 m y 0,16 m respectivamente. Los pares y las medianas se conservaron en el primer encuadre. Estos residuos combinan pose visual, registro y odometría. No son error físico absoluto ni movimiento observado de los modelos.
- **Correcciones en campo:** la grabación de las 13:57 contiene una corrección hacia EIC de 1,44 m en el punto de cámara, aplicada tras cambiar desde X1 en la versión 0.6.0. La protección frente a ese cambio de fachada ya estaba en la base 0.6.3. La 0.6.4 añade protección para la fachada localizada, que cubre la regresión de la esquina a 40 m.
- **Pérdida de seguimiento:** a los 82,96 s del segundo recorrido se perdió el seguimiento y el estado ARCore volvió a `SessionTracking` a los 83,00 s. Quedaron menos de 0,74 s de grabación y ningún resultado de relocalización. Este tramo demuestra una transición de seguimiento, con tiempo insuficiente para comparar la primera pose posterior.
- **Memoria:** el proceso de reproducción individual en Mac registró picos de 246,6 MiB en la base, 246,3 MiB en el primer encuadre actual y 247,7 MiB al ensayar los recortes. La sesión histórica en Xiaomi 15T midió picos de aproximadamente 774–787 MiB de PSS. RSS de Mac y PSS de Android corresponden a procesos distintos. Quedan pendientes PSS, FPS, coste del reintento y latencia hasta la primera pose aceptada en Android 0.6.4.

## Reproducir

Desde la raíz, con las dependencias Python del [runbook de Campus Offline](CampusOffline-Android.md). Usar sesiones completas y el mismo mapa para ambos lados de la comparación.

```sh
T=Tools/LocalizacionOffline
OUT="$PWD/$T/salida/campus/evaluacion-2026-12-17"
MAP="$PWD/$T/salida/campus/refuerzo/mapa-reforzado"
CAT="$HOME/Downloads/AncoRA-SIFT-prueba/datos/catalogo.csv"
WALKS="$HOME/Downloads/grabaciones 15:12"
mkdir -p "$OUT"
python "$T/campus_offline.py" inventariar-jpeg --photos "$HOME/Downloads/Fotos del Campus 1" \
  --labels "$T/consultas-2026-12-14.json" --catalog "$CAT" --assume-focal-mm 23 --output "$OUT/fotos-1.json"
python "$T/campus_offline.py" inventariar-jpeg --photos "$HOME/Downloads/fotos del campus 2" \
  --catalog "$CAT" --assume-focal-mm 23 --output "$OUT/fotos-2.json"
git show "4ecbe0e:$T/campus_offline.py" > "$OUT/campus_offline_base.py"
evaluar() {
  python "$T/evaluar_campus.py" --map "$MAP" --recordings "$WALKS" \
    --queries "$OUT/fotos-1.json" "$OUT/fotos-2.json" "$T/salida/campus/negativas-consultas.json" "$@"
}
evaluar --baseline-module "$OUT/campus_offline_base.py" --output "$OUT/base.jsonl"
evaluar --output "$OUT/final-verificado.jsonl"
evaluar --retry-zoom-from "$OUT/final-verificado.jsonl" --output "$OUT/recorte-verificado.jsonl"
```

Las salidas locales ignoradas por Git incluyen `inventario.json`, las hojas de contacto, `controles-reproyeccion.json`, resultados por consulta, pruebas, registro de compilación y auditoría del APK bajo `Tools/LocalizacionOffline/salida/campus/evaluacion-2026-12-17/`. Los archivos originales permanecen en Descargas.

Para compilar, seguir los pasos de preparación aislada y auditoría de [Campus Offline Android](CampusOffline-Android.md), con `--map "$MAP"` y destino `AncoRA-Campus-Offline-0.6.4-DEV.apk`.

## Validación de entrega

- Unity 6000.6.0f1 aprobó **26 pruebas EditMode** del proyecto aislado y validó la escena métrica con las cuatro cajas. El resultado está en `campus-editmode-final.xml`. La salida de Unity y Gradle está en `campus-build-final.log`.
- Python ejecutó 40 pruebas, con **38 aprobadas y 2 omitidas** porque faltaban el código y los pesos fijados para repetir la exportación de XFeat. El ONNX existente se cargó en las 257 consultas y su SHA-256 se verificó al preparar y auditar el APK.
- El APK se compiló y pasó la auditoría de cuatro sectores, refuerzo lateral, XFeat, puente Java, OpenCV, ONNX Runtime y ARCore. Android verifica la firma v2. El paquete es `cl.ancora.campusoffline`, versión **0.6.4 (11)**, ARM64, API mínima 26, nombre instalado **AncoRA Campus Offline DEV**. Pesa 78.421.372 bytes. El manifiesto no solicita Internet. La auditoría excluye firmas del SDK de Immersal y archivos `.bytes`.
- SHA-256 del APK `8cf2d0de2824a87e0d6ce5e624a128fcae627d1f2738efde60e968f4d50a9f80`. Evidencia en `auditoria-apk.txt`, `apk-metadatos.txt`, `apk-permisos.txt` y `apk-firma.txt`.
- ADB se comprobó antes y después de compilar. No había un Android conectado. La validación pendiente en terreno abarca inicio, permisos, seguimiento y recuperación, encuadres cercanos y lejanos, rotación, luz, falsas localizaciones y control físico de techo, base y esquinas en los cuatro edificios, con especial atención a ambas alas de EIC.
