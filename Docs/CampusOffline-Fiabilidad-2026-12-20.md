# Fiabilidad de Campus Offline DEV · 20 de diciembre de 2026

En el Mac se reprodujo la línea base del 17 de diciembre y se identificó una caída de reconocimiento en una visita posterior. Se reparó el generador Android DEV para que funcione con el árbol actual y se adelantó la invalidación de poses cuando cambia la sesión nativa de ARCore. Las cotas actuales de las cajas, el registro métrico y los umbrales de pose se conservaron. La alineación física y el rendimiento del APK nuevo en terreno quedan pendientes de validación.

## 1. Punto de partida y material

Rama `mejoras-campus-offline`, HEAD `6ffe02b`, un commit local por delante de su referencia upstream. El árbol ya tenía 59 bajas preparadas y 41 archivos con modificaciones sin preparar, entre ellos la escena de Paseo y dos scripts de Campus Offline. Incluía la eliminación del parque y cambios de Fondeo. Las pruebas Unity utilizaron copias aisladas del árbol en uso. No se cambió de rama, no se movió el índice de Git ni se instaló software en un teléfono.

| Recurso local | Dimensión y procedencia |
| --- | --- |
| `~/Downloads/Comparacion mapas UCN/sift-incremental.ply` | 2.782.300 vértices, 41.734.681 B. PLY binario XYZ/RGB. Dispersa COLMAP del SIFT incremental métrico. Coinciden las cantidades con `LEEME.txt` y `comparacion-sift-densa.md`. |
| `densa-1000.ply` | 7.474.745, 201.818.350 B. XYZ, normales y RGB. Fusión a 1.000 px de una selección de 1.200 imágenes. |
| `densa-todas-1000.ply` | 21.183.264, 571.948.364 B. Mismo formato, fusión a 1.000 px con las 2.882 imágenes registradas según el antecedente de la reconstrucción. |
| `Escenas/Campus/Campus.ply` | 624.744, 21.198.224 B. PLY ASCII en ENU local de los vuelos de octubre y su propio proyecto RealityScan. Comparador útil entre reconstrucciones, con GPS de dron y error de cobertura y registro. |
| `~/Downloads/AncoRA-SIFT-prueba/datos` | Catálogo de 2.954 entradas. 1.896 vistas reducidas y registradas, cinco cámaras OpenCV de 4.000×3.000 a 4.096×3.072, incluida una de 4.096×2.304, y 1.781.431 puntos en el modelo binario recortado. Los `images.bin` y `points3D.bin` conservan correspondencias aprovechables para exportar. Los tracks recortados y la ausencia de la base original de características impiden repetir el SfM completo. |
| `~/Downloads/AncoRA-mapas-servidor-2026-12-17` | Exportación parcial DISK global con cinco cámaras y 2.889 imágenes en `images.bin`, sin `points3D.bin` en esa ruta. Hay PLY de DISK y SIFT sueltos en Descargas. Los directorios DISK incremental y SIFT incremental de ese traslado carecen de archivos propios en la búsqueda recursiva. |
| `salida/campus/{mapa-10000,mapa-v1,refuerzo/mapa-reforzado}` | Índices con 1.740 referencias, ONNX XFeat fijado y paquetes 3D más descriptores int8. El reforzado distribuye 476 vistas Teología, 470 EIC, 406 X1 y 388 Ciencias Básicas. El refuerzo lateral usa 12.000 puntos y comparte el registro. |
| `~/Downloads/Fotos del Campus 1` y `~/Downloads/fotos del campus 2` | 65 y 145 JPEG del día 14, 264 y 676 MB. El primer lote es horizontal y tiene etiquetas previas. El segundo contiene 90 verticales y 55 horizontales, con series, roll, sol, sombra dura y tomas mixtas. 33 de los 210 contienen focal equivalente EXIF. Ambos se usaron antes. |
| `~/Downloads/Fotos 17-12 para probar` | 872 archivos nombrados JPEG y tres MP4. Se decodificaron 871 JPEG, unos 2,50 GB. Una toma de la serie Xiaomi 15T es un archivo vacío. Lotes de 698 Xiaomi 15T, 143 Xiaomi 14 y 30 fotos de dispositivo sin EXIF. 691 contienen focal equivalente 23 mm. En el primer lote hay 150 versiones 1.920×1.080 sin focal EXIF y 548 de 4.096×2.304. El tercer lote es 4.000×3.000. |
| Videos del 17 | HEVC 1.920×1.080, dos videos de 60 fps de 95,33 y 89,65 s, y uno de 25 fps de 118,90 s. Suman 710.793.843 B. Se extrajeron 16, 15 y 20 fotogramas cada ~6 s con tiempo de origen por fotograma. Son recorridos, con sol, entradas, toldos, giros, personas y sombras. |
| `~/Downloads/grabaciones 15:12` | Dos recorridos Xiaomi 15T con Campus Offline 0.6.0. 43 PGM 640×480 sincronizados, 41 resultados, 231 JPG de pantalla más sus JSON y dos líneas de tiempo. Únicas consultas con intrínsecos ópticos, pose y tiempos contemporáneos del localizador en vivo en este banco. |
| Capturas y calibraciones anteriores | `~/Downloads/capturas` contiene 92 capturas de pantalla, y `salida/campus/revision-campo-2026-12-14/calibraciones` conserva vistas del ajuste anterior. Sirven para ver qué se mostró. El panel, la caja dibujada y el intento más reciente pueden corresponder a momentos o fachadas distintos. |

SHA-256 y rutas por consulta en `inventario-campo/inventario.json`, bajo el directorio de evidencias de la sección 10. Los hashes de las consultas decodificables no coincidieron con el catálogo ni entre sí. La comparación perceptual encontró 147 casos posteriores cercanos dentro de los grupos del 17 y uno en el segundo lote del 14, al usar distancia ≤3 de dHash de 64 bits contra el conjunto diverso en orden. No hubo coincidencias a ese umbral con las referencias reducidas. Este método pierde recortes, cambios de perspectiva e imágenes movidas.

No encontré referencias a las carpetas, nombres o hashes del lote del 17 en los manifiestos históricos que pude cotejar. El índice disponible parte de las capturas de noviembre y el banco histórico reproducido usa el lote del 14 y los recorridos del 15. Las tomas y los videos del 17 muestran los mismos trayectos y sol parecido, incluso entre dispositivos. La separación de noviembre y diciembre permite examinar generalización a otra visita. Los fotogramas dentro de cada recorrido y los recorridos coetáneos no son observaciones independientes entre sí. No hay campaña topográfica reservada ni una colección de visitantes nuevos balanceada por hora y dispositivo.

## 2. Del sensor a la caja

1. `CampusCamera` toma luminancia, intrínsecos y pose física del mismo `ArFrame`. Verifica punteros, dimensiones y sellos. Gira luz, intrínsecos y ejes ópticos un múltiplo de 90° usando la vertical física, con 640×480 de salida. Conserva proporción en el encuadre completo. Los recortes modifican focal y punto principal en el mismo sistema de centros de píxel. El motor excluye bandas y bordes artificiales al repartir los cupos XFeat.
2. `MobileLocalizer.java` calcula descriptores y VLAD. Ordena sectores por las vistas que mejor se parecen, con pistas débiles de GPS y rumbo cuando se pueden verificar. Una vez anclado agrega pistas del campo de visión y la odometría. Empareja contra paquetes por edificio y refuerzo lateral de Teología. Usa razón entre vecinos, unicidad de punto 3D, RANSAC PnP, LM y comprobaciones sobre profundidad, error, soporte, cobertura, extensión de puntos, radio respecto del sector y poses rivales.
3. PnP produce `T_cv←enu`. El mapa usa este, norte, arriba. Para la escena se aplica una sola transformación de escala 1, con yaw **0,024587°**, reflexión por intercambio de norte/arriba y traslación Unity **(1,1335, 4,2028, −0,6254) m**. El determinante de la parte de ejes es −1 por ese intercambio. La Y óptica de OpenCV se refleja al componer y el resultado final es una rotación propia. La cámara ARCore viene en ejes OpenGL y se cambia el signo de Z en ambos marcos.
4. `T_sesión←campus = T_sesión←ópticaUnity · inv(T_campus←enu · inv(T_cv←enu) · diag(1,−1,1,1))`. `CampusPose` exige matrices rígidas y una vertical a ≤5° de ARCore. Nivela alrededor del centro óptico. Una pose fuerte puede presentar el campus enseguida. Las demás necesitan corroboración reciente. El anclaje común se suaviza y limita correcciones por desplazamiento en cámara, esquina visible y cambios de fachada. EIC tiene, además, una política DEV de visibilidad hasta 22 m del contorno de un ala y se habilita cuando la última fachada confirmada es EIC.
5. La cámara de render dibuja las cajas con esa raíz. La odometría sostiene el anclaje entre intentos. Se oculta contenido al perder seguimiento. Se comprueba la identidad de sesión antes de consumir una tarea en esta revisión. Se descartan poses de una generación invalidada por cambio de sesión, reinicio o interrupción. La reproducción de fotos de escritorio carece de los estados de Android y de la perspectiva de la cámara de pantalla.

JPEG sin calibrar y fotogramas de video usan focal equivalente EXIF cuando existe, o supuesto de 23 mm, centro de imagen y distorsión cero. EXIF rotado, estabilización, focal equivalente redondeada, escalado y recortes pueden cambiar el encuadre y el intrínseco efectivo. Para las vistas de construcción se usaron las cámaras COLMAP, incluyendo distorsión y remapeo de píxeles. Para los PGM se conservaron los intrínsecos de la consulta. El error de imagen y el movimiento relativo entre poses no permiten inferir error físico absoluto.

## 3. Nubes y registro

En cada dirección se tomaron 250.000 vértices con semilla 20261220. El destino se redujo a un representante por celda de 10 cm para el vecino más cercano. Los residuos dependen de ese muestreo y de la dirección. La cuadrícula de ocupación es ENU con origen 0 y paso de 1 m. En las dos densas, el ajuste local de similitud inicializado en identidad cambió la escala a 0,999925 y 0,999816, con giros de 0,011° y 0,005° y traslaciones de ~2 cm. La cola de distancias no disminuyó con el ajuste. Es consistente con ejes, unidades y origen compartidos en estas tres nubes. Se usó identidad entre las tres para los análisis y el registro calibrado existente solo al pasar al marco del dron/escena.

| Nube | Celdas con ≥1, ≥3 y ≥10 puntos | SIFT → nube p50 / p90 | Nube → SIFT p50 / p90 |
| --- | ---: | ---: | ---: |
| SIFT | 71.866 / 30.911 / 14.590 | — | — |
| Densa 1.200 | 31.353 / 23.258 / 15.127 | 0,053 / 0,229 m | 0,057 / 0,159 m |
| Densa 2.882 | 55.340 / 39.083 / 23.939 | 0,050 / 0,136 m | 0,063 / 0,186 m |

Entre densas, parcial → completa p50/p90 **0,041/0,066 m**, 99,7 % a ≤0,25 m. Completa → parcial **0,046/0,101 m**, 96,7 %. La completa comparte 34.273 celdas de al menos un punto con SIFT y la parcial 24.080. Hay más superficie sostenida por la densa completa, y más celdas periféricas de baja ocupación en SIFT. No se segmentaron vegetación, gente, toldos o suelo automáticamente. En las secciones se aprecian bandas exteriores además de planos continuos. Barandas, toldos, ventanas y árboles aportan o quitan cobertura según el punto de vista. En bases y traseras, una franja extendida o duplicada en proyección se trata como ambigua hasta aislar su superficie en una inspección multivista. La fusión usa poses e imágenes emparentadas con SIFT y puede reproducir sus sesgos.

Para **localizar**, conservar COLMAP SIFT más el índice XFeat y sus correspondencias. Para **medir/diagnosticar superficies**, preferir la densa completa por sus retornos, fondo y continuidad, revisando secciones junto a SIFT para detectar pérdida de periferia. La parcial sirve como control de cobertura del subconjunto y para una vista liviana de las superficies comunes. Para **registro**, comparar SIFT como referencia ENU con el vuelo de octubre y usar las densas como inspección del mismo modelo, no como otra medición. SIFT → vuelo dio p50/p90 global 0,248/0,785 m en el muestreo de esta sesión, mientras que la mediana sectorial y el p90 dependen de la región y de la densidad de destino. No se promedió ni se fusionó la geometría para introducirla en el APK. Un PLY carece de intrínsecos, descriptores y asociación 2D–3D de la consulta.

## 4. Cajas y evidencias por edificio

`edificio.json` en cada directorio de `Assets/AncoRA/Paseo` y `PaseoSetup.Prepare` generan la base. El generador aislado copia la escena, retira Immersal, verifica que todas las cajas estén colocadas bajo la raíz métrica y aplica `Android/cajas-calibradas.json` en `CampusOfflineBuild.Prepare`. La tabla usa los valores de ese preset aplicado, con centro este/arriba/norte, ancho/alto/fondo y giro Unity. La calibración en el dispositivo permite ajustes DEV ligados a firma de mapa y cajas. No se importó ninguna corrección de campo al preset.

| Edificio | Caja DEV | Apoyo y límites |
| --- | --- | --- |
| Teología | (7,035, 3,215, −6,329) m · 23,24 × 8,39 × 10,92 m · 303,16° | Buena continuidad de frente y extremo +X. En celdas de 0,5 m dentro de ±0,35 m del plano DEV, la densa completa ocupa frente/extremo +X/fondo **98/100/91 %**, y la parcial **96/100/44 %**. La trasera y el extremo −X tienen retrocesos visibles y el techo observado queda a menudo bajo el parapeto del prisma. El control del parapeto de la rampa dio ≤0,95 px en dos vistas y 28,4° de paralaje. `ref-Teologia-0-17.jpg` y `ref-Teologia-1-20.jpg` muestran su cercanía; `ref-Teologia-2-22.jpg` muestra lateral, suelo y cantos traseros. |
| Ciencias Básicas | (22,17, 3,725, 17,40) m · 19,90 × 8,65 × 9,15 m · 213,43° | El frente y los laterales recogen los muros largos. La densa completa ocupa **87/89/83 %** del frente/−X/+X. El entrante y los pilares de la entrada quedan dentro del prisma exterior. Vistas cortas del pórtico no muestran el techo completo. Tres vistas del parapeto dieron ≤1,60 px y 34,6° de paralaje. `ref-CienciasBasicas-0-03.jpg`, `ref-CienciasBasicas-1-06.jpg` y `ref-CienciasBasicas-2-07.jpg` muestran ejemplos. |
| X1 | (−14,045, 3,565, 2,676) m · 27,16 × 4,41 × 9,10 m · 123,25° | El pórtico y el toldo UCN tapan parte del edificio. El frente y extremo −X de la densa completa ocupan **98/95 %** en la banda de 35 cm de la caja. El fondo pasa de 21 % en la parcial a 80 % en la completa. Su techo presenta bandas y su base varía con pavimento y desnivel. `ref-X1-0-24.jpg` muestra oclusión. `ref-X1-2-27.jpg` y `ref-X1-2-28.jpg` muestran techo/lateral y base desde el otro lado. |
| EIC | (−17,02, 4,47, −39,73) m · 42,8 × 12,5 × 21,5 m · 334,39°. Dos alas de 12,9 × 11,8 × 20,85 m y 29,85 × 11,6 × 17,65 m | La envolvente sola incluiría aire entre los quiebres. La densa completa ocupa **96/85 %** en el frente de las dos alas y solo **8/17 %** cerca de sus planos de techo y **7/9 %** cerca de sus fondos. El frente del ala 2 tiene un residuo firmado mediano de −0,22 m en la franja ±1,5 m, que también contiene retranqueos y ventanas. SIFT → dron por ala dio p50/p90 de **0,536/1,797 m** y **0,273/0,806 m** con esta selección. La nube del vuelo tiene muy pocos puntos en el ala 1. Las vistas `ref-EIC-0-10.jpg`, `ref-EIC-1-11.jpg` y `ref-EIC-2-14.jpg` permiten ver el escalón, pero no muestran a la vez bases y remates de ambas alas. |

Las comparaciones por cara cuentan celdas con cualquier punto cerca del plano; no identifican una fachada por semántica ni prueban sus límites. Un desplazamiento firmado hacia adentro puede medir techo bajo el parapeto, base tapada o ventanas hundidas. Entre SIFT → densa parcial/completa, los p90 por sector son Teología **0,135/0,095 m**, Ciencias Básicas **0,143/0,094 m**, X1 **0,092/0,077 m**, EIC ala 1 **0,101/0,077 m** y EIC ala 2 **0,152/0,102 m**. Las proyecciones de 29 referencias de construcción separan la caja y el registro de una pose que podría calcular mal el localizador. Sus alambres atraviesan objetos o superficies por detrás de la fachada cuando la ilustración no dispone de profundidad. Las vistas cortadas, de costado muy oblicuo o con toldos solo informan de los bordes visibles. Los dos controles de parapeto vienen del modelo y demuestran consistencia interna bajo observaciones manuales, no un cierre topográfico.

Los valores existentes son una base razonable para **comparar en campo**. La confianza en las caras visibles es mayor en los prismas de X1 y Teología que en el fondo, base y altura de cada ala de EIC. En el frente de Ciencias Básicas el parapeto ya tiene controles internos y el pórtico requiere interpretar la forma, no desplazar toda la caja. Ninguna de las diferencias observadas justifica mover la escena para compensar una pose que falló.

## 5. Banco y clasificación

Se fijaron como unidades de análisis el lote original, dispositivo y recorrido. Para el día 17, el muestreo utilizó hasta 24 imágenes por grupo, quitando duplicados perceptuales dentro del grupo y reteniendo una imagen por ráfaga con el mismo sello cuando estaba disponible. Se conservaron 51 fotogramas repartidos por los tres videos y 72 fotos de los tres lotes. G01–G02 son videos de la misma carpeta, G03 y G04 son fotos y video de otra carpeta, G05 es el tercer lote y G06 el Xiaomi 14. Se revisaron las hojas antes de contar resultados y se anotaron una fachada principal, otras fachadas admisibles y condición. Los ángulos se clasificaron por lo visible en la imagen. Las distancias reales al edificio durante esta visita no se registraron. G06 se mantiene separado como comprobación por dispositivo y recorrido afín. La misma visita incluye las mismas transiciones, y ninguno de esos grupos sirve como réplica estadística independiente de campo.

Un acierto corresponde a una fachada permitida y geometría aceptada. Un falso corresponde a una fachada fuera de las permitidas o a cualquier candidata en un control negativo. Un rechazo incluye negativos correctos y vistas positivas sin pose. La segunda carpeta del 14 carece de etiquetas exhaustivas; sus candidatas se cuentan como indeterminadas en las tasas de confusión. La etiqueta visual confirma identidad y visibilidad; puede haber una pose geométricamente incoherente sobre el edificio correcto. La toma vacía, una vista sin fachada identificable y las capturas con interfaz sobrepuesta se excluyen según su caso de la evaluación por fachada. Los negativos dedicados incluyen árbol, pavimento, pasto y fachada ajena; el material de recorridos añade cielo/persona y las visiones insuficientes del día 17 incluyen un acercamiento a un toldo y una vista dominada por suelo y paisaje. Las tomas mixtas y los muros repetitivos se miraron por separado. Las etiquetas están en [etiquetas-campo-2026-12-17.json](../Tools/LocalizacionOffline/etiquetas-campo-2026-12-17.json).

## 6. Reconocimiento y variantes

Python/OpenCV sobre las mismas consultas e intrínsecos dentro de cada comparación. El modelo Python reproduce las etapas principales de Java, pero está compilado con otra versión de OpenCV y no usa el estado, rumbo ni GPS de sesión del APK. Cada rescate es una nueva oportunidad sobre la misma imagen. En PGM se recorta una exportación ya reescalada. Las oportunidades de la app se calculan sobre fotogramas distintos y pueden requerir confirmación. Los conteos no son tasas de campo.

| Banco histórico | Casos | 10.000 pts/sector sin refuerzo | 15.000 sin refuerzo | 15.000 con refuerzo, base | Base + zoom 4/3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Campus 1, etiquetas | 65 | 53 | 57 | 57 | 59 |
| Campus 2, identidades sin etiqueta exhaustiva | 145 | 41 | 42 | 43 | 67 |
| Recorridos 15-dic | 43 | 22 | 22 | 23 | 24 |
| Negativos dedicados, candidatas | 4 | 0 | 0 | 0 | 0 |
| Candidatas totales / rechazos | 257 | 116 / 141 | 121 / 136 | **123 / 134** | **150 / 107** |

Sobre las 105 vistas de fachada con etiqueta del banco histórico los aciertos base fueron Teología 33/39, Ciencias Básicas 10/16, X1 21/28 y EIC 16/22. Los siete negativos etiquetados se rechazaron, incluidos tres de recorridos. Se reprodujeron exactamente los 123/257 del informe anterior y los 27 rescates del zoom; son resultados del mismo material reutilizado. Con 10.000 se perdieron cinco aciertos netos etiquetados, en especial tres de X1. Sin el refuerzo se pierde un acierto etiquetado de Teología y una candidata en el lote sin etiqueta exhaustiva. La diferencia no permite concluir que 15.000 es un óptimo universal.

La regeneración con **24.000 puntos por sector** y sin refuerzo mantuvo 1.740 vistas, pero regeneró las firmas VLAD y cambió los centros sectoriales. Dio **127/257** candidatas históricas y **11/123** aciertos en el día 17, frente a **123/257** y **15/123** con los 15.000 reforzados. En histórico, Teología bajó a 31/39, Ciencias Básicas subió a 12/16, X1 a 23/28 y EIC a 17/22. En fotos del 17 obtuvo Teología 3/44, Ciencias Básicas 0/18, X1 2/23 y EIC 6/35. No devolvió falsas candidatas en los controles etiquetados. El Xiaomi 14 del 17 cayó de 2/24 a 0/24. El aumento de tamaño y el cambio de firmas no justifican sustituir el mapa desplegado.

Para separar ambos efectos se retuvieron los descriptores originales de 15.000 puntos, centros, refuerzo y firmas, y se añadieron 9.000 coordenadas distintas por sector del nuevo exportado. Este mapa de **13.569.852 B** más registro elevó los aciertos de **23 a 27/43** entre los PGM del día 15, y los redujo de **15 a 12/123** en el día 17. Los cuatro negativos dedicados se rechazaron en ambos. Con 24.000 y el índice fijo, EIC bajó de 9 a 7/35 y Teología de 4 a 3/44 en la visita posterior. La aparente mejora global de 38 a 39/170 oculta esa regresión. Se conservó el mapa reforzado de 15.000 puntos.

Se compararon `completo → recorte → luces → contraste → zoom` y `completo → recorte → zoom → luces → contraste` cuando el perfil era diferente. En ambos se recuperaron 44 de los 134 rechazos históricos en la simulación, con cero falsos entre los controles etiquetados. Adelantar el zoom concentró los rescates entre los intentos 2–4, frente a cinco rescates que llegaban en el quinto intento con el orden actual. En el lote del 17 se obtuvieron los mismos tres rescates y un caso pasó del segundo al tercer intento. Se conservó el orden vigente.

| Grupo del día 17 | Casos | Aciertos, completo | Con reintentos actuales | Con redimensión independiente de X/Y antes del tono |
| --- | ---: | ---: | ---: | ---: |
| G01, video inicial | 16 | 0 | 0 | 0 |
| G02, segundo video | 15 | 1 | 1 | 1 |
| G03, fotos Xiaomi 15T | 24 | 5 | 5 | 6 |
| G04, otro video | 20 | 2 | 2 | 2 |
| G05, fotos 4:3 sin EXIF de cámara | 24 | 5 | 7 | 7 |
| G06, fotos Xiaomi 14 | 24 | 2 | 3 | 3 |
| Total aciertos / rechazos / falsos | 123 | **15 / 108 / 0** | **18 / 105 / 0** | **19 / 104 / 0** |

| Fachada principal del lote del 17 | Casos usables | Completo | Con reintentos actuales | Con redimensión |
| --- | ---: | ---: | ---: | ---: |
| Teología | 44 | 4 | 4 | 4 |
| Ciencias Básicas | 18 | 0 | 0 | 0 |
| X1 | 23 | 2 | 3 | 3 |
| EIC | 35 | 9 | 11 | 12 |

Hubo dos negativos y un indeterminado, todos rechazados. En **96 de los 105 rechazos de tomas inicialmente utilizables** el primer sector recuperado estaba entre los edificios visibles permitidos. La pérdida dominante está después de recuperar la fachada, en correspondencias o verificación geométrica. Las imágenes mezclan acceso, esquinas, tomas del corredor, fachadas repetitivas, zoom y roll. Las 51 imágenes de video dieron tres aciertos en total. El mejor resultado de la redimensión (G03-334, EIC) fue un caso aislado sin ganancia en G06. El zoom 2× probó 89 rechazos panorámicos y no recuperó ninguno. Los perfiles de curva de altas luces y CLAHE produjeron dos candidatas cada uno sobre 108 rechazos, con superposición.

| Condición visual del día 17 | Casos | Aciertos completos / con reintentos actuales |
| --- | ---: | ---: |
| Entrada | 18 | 4 / 4 |
| Frente | 11 | 4 / 5 |
| Esquina | 25 | 4 / 5 |
| Lateral | 26 | 0 / 0 |
| Mixta y corredor | 25 | 3 / 4 |
| Toldo, soportal y roll | 16 | 0 / 0 |
| Suelo o muro de visibilidad insuficiente | 2 | 0 / 0 |

Variar un supuesto de focal ±13–14 % en las 89 tomas de formato amplio produjo una y cinco candidatas respectivamente. En G03-040, una entrada de EIC, ambos supuestos alcanzaron 24 inliers, pero los centros estimados difirieron **2,68 m y 3,47°**. En G03-334 la redimensión y la focal aumentada se separaron **1,64 m y 1,84°** pese a coincidir en fachada. Es sensibilidad de la pose a la óptica aproximada. No corresponde cambiar el intrínseco sincronizado de ARCore para obtener más candidatas. `casos-localizacion-17.jpg` muestra estas discrepancias, un rescate de X1 y rechazos de EIC y Ciencias Básicas. El conjunto del 17 justifica ampliar cobertura real de captura y medir con sensores calibrados antes de ampliar tolerancias.

El control interno con **155 fotos excluidas del índice cada 12 referencias dentro de sus sesiones de construcción**, con K y distorsión COLMAP, acertó **147/155**, con ocho rechazos y cero candidatas de otros edificios. Teología 41/43, Ciencias Básicas 33/35, EIC 40/42 y X1 33/35. La diferencia p50/p90 de centro frente a la pose COLMAP fue 0,028/0,087 m, 0,028/0,070 m, 0,039/0,104 m y 0,020/0,044 m, respectivamente. Por distancia horizontal al centro de la caja en el mapa, dio **26/30** hasta 15 m, **99/102** a 15–25 m, **22/22** a 25–35 m y **0/1** a 35–45 m. No hubo referencias más allá de 45 m en ese subconjunto. Es consistencia de PnP con imágenes y sesiones cercanas a las de construcción. Tanto las poses de referencia como los puntos 3D vienen de la misma reconstrucción. El contraste entre 147/155 y la visita del 17 no permite atribuir toda la diferencia a intrínsecos, luz o cobertura por separado.

## 7. Tamaño, coste y estabilidad

El mapa reforzado suma 10.834.840 B para ONNX, índice y cinco paquetes, más 1.214 B de registro en los datos de trabajo. El paquete por sector general pesa 1.140.000 B, el refuerzo 912.000 B, el índice 2.708.329 B y el ONNX 2.654.511 B. Sin el refuerzo son 9.922.712 B más registro. Con 10.000 por sector son 8.402.712 B más registro. La compresión y selección de paquetes del mapa se evaluaron como ahorro potencial. El archivo del APK histórico almacena en bruto índice, ONNX y paquetes. Comprimir esos recursos implica descompresión y comprobación de integridad en la carga y no aumenta el número de puntos reconocibles.

La medición de referencia sobre **Apple M2, 24 GiB de RAM**, tiene mediana total **332 ms**, p90 **452 ms** y pico RSS **231,2 MiB** sobre 257 consultas. Las diferencias de las corridas completas de otros mapas están confundidas con análisis y compilación concurrentes. El recorte agrega otra inferencia y otro PnP. Python y los picos RSS de este Mac no predicen PSS o latencia de Android.

En 25 consultas pareadas del banco histórico, con fotogramas ya preparados, dos hilos OpenCV/ONNX, calentamiento y orden rotado, las medianas/p90 del motor fueron **632/859 ms** para 10.000, **752/924 ms** para 15.000 sin refuerzo, **820/1.209 ms** para 15.000 con refuerzo y **959/1.052 ms** para 24.000 sin refuerzo. Las diferencias medianas por consulta frente al reforzado fueron −188, −78 y +129 ms, respectivamente. Estas corridas coinciden con trabajo en segundo plano y la rotación del orden reduce el sesgo temporal, sin aislar el coste de CPU. El mapa de 24.000 ocupa **12.658.750 B** más registro. En la prueba de compresión lossless, zlib nivel 6 redujo el mapa reforzado de **10.834.840 a 8.486.802 B**. El índice pasó de 2.708.329 a 1.416.948 B. Cada recurso recuperó exactamente sus bytes, así que la compresión es transparente al reconocimiento después de abrirlo. Las medianas de descompresión individuales fueron de 5,4 a 12,6 ms en ese Mac. Quedan por medir el arranque, uso de memoria temporal y posible ahorro real de APK en Android antes de implantarlo.

En el **Xiaomi 15T con APK 0.6.0**, la primera candidata desde la primera consulta llegó a **1,45 s y 3,35 s** en los dos recorridos. La primera pose aplicada llegó a **5,18 s y 3,35 s**. Entre ambos hubo **22 candidatas y 15 aplicaciones** sobre 41 intentos completos. Se habían medido 1.812 ms medianos de motor y p90 2.517 ms; el emparejamiento fue la etapa dominante, con 1.297 ms medianos. Las lecturas previas de PSS fueron 774–787 MiB y las de FPS alrededor de 30 en el tramo observado. Se trata de capturas históricas, no una medición nueva en Android.

En las dos secuencias PGM, la discrepancia mediana de raíz entre candidatas sucesivas evaluada en el punto óptico fue **0,261/0,407 m**. Para pares de la misma fachada fue **0,334/0,161 m**. Los residuos mezclan error de pose, registro y odometría. El segundo recorrido pasa por una corrección de EIC de 1,44 m aplicada en 0.6.0 tras X1; la política vigente restringe esa transición. A **82,965 s** se perdió el seguimiento y volvió a **82,998 s**. No hay una pose posterior registrada. La prueba histórica no cubre una recuperación después de sustituir el identificador de sesión nativa.

La caché actual retiene dos paquetes. La traza de sectores probados por Python sobre los 43 PGM exige, en simulación, **157/129/61/10 cargas** para cachés de **2/3/4/5** paquetes en 180 accesos. Los descriptores normalizados más XYZ retenidos alcanzarían **8,04/12,06/16,08/19,30 MB**, sin temporales o memoria del motor. Se conservó el límite de dos hasta medir los picos PSS y el ahorro efectivo en Android.

## 8. Implementación y comprobaciones

- `Android/preparar.py` reprodujo un `FileNotFoundError` por `PaseoBlockMotion.cs` en el árbol inicial. Se actualizó la lista de scripts compartidos para la interfaz Fondeo y se retiraron sus referencias a archivos del parque eliminados por el trabajo anterior. La preparación aislada volvió a generar un proyecto compilable, con recursos y ajustes de escena tomados de los generadores vigentes.
- `CampusCamera` reutiliza la identificación del `ArSession` nativo al leer la cámara. `CampusOfflineTour` comprueba esa identidad mientras AR Foundation informa seguimiento y antes de usar una respuesta en curso, incluso si todavía no puede empezar otra consulta. El cambio o la desaparición del identificador reinicia la búsqueda, oculta las cajas e invalida la generación. Los cambios se registran como `sesion_nativa_cambio`. Antes, la comprobación estaba en el camino de una nueva captura, al cual la tarea pendiente impedía entrar. Una respuesta antigua podía ser aplicada en esa ventana. La reproducción y los reinicios manuales conservan sus recorridos.
- Unity 6000.6.0f1 aprobó **26/26** pruebas iniciales y **27/27** tras el cambio en el proyecto aislado. La regresión fija identificación inicial, cambio, desaparición y nueva adquisición; verifica que se oculten las cajas que dependían de la sesión previa. `CampusOfflineBuild.Prepare` generó las cuatro cajas y validó la escena. El preprocesador sigue rechazando Android sin Development y otros destinos.
- Python aprobó **44/44**, incluidas cuatro pruebas nuevas del cálculo de rayos, uso de K sincronizada, giro de alas y contabilización de falsos en reintentos. La primera vuelta omitió dos pruebas de exportación por dependencias ausentes. Se restauró el destino temporal de XFeat al commit fijado, se instaló ONNX Script en el entorno de prueba y se repitió el módulo con **3/3**. Los experimentos y el APK usan el ONNX existente verificado por checksum. Los cinco scripts nuevos también se comprobaron con `py_compile` y ejecuciones con los datos locales. Graphify se actualizó por la ruta de código.
- El runbook de Paseo en una segunda copia aislada aprobó **599/599 EditMode** con gráficos y completó `Prepare`, `Validate` y `CheckNativeMapsInEditor`, con diez mapas cargados por el plugin del Editor. Las pruebas Unity se ejecutaron de forma secuencial con una sola instancia.
- `AncoRA-Campus-Offline-Fiabilidad-DEV.apk` pesa **75.186.341 B** (71,70 MiB). Android lo identifica como **AncoRA Campus Offline DEV**, paquete `cl.ancora.campusoffline`, **0.6.6 (13)**, ARM64, API mínima 26 y objetivo 36. Firma v2 verificada. SHA-256 `5adc224763fc7000563d342e6daa762ec808f704895b1d7c829cf01ee594c26d`. La auditoría verificó los cuatro paquetes más refuerzo, XFeat, OpenCV, ONNX Runtime y ARCore. No detectó nubes PLY, PGM de consulta, videos, archivos Immersal `.bytes` ni permiso de Internet. ADB no mostró teléfonos conectados antes ni después del build. El APK conserva el identificador de Campus Offline DEV y no se instaló.

**DEV.** Generación de proyecto Campus Offline reparada. Se invalida antes el anclaje de una sesión ARCore sustituida. Se añaden herramientas y etiquetas reproducibles fuera de Assets. Se conservaron el índice, las coordenadas y las cajas aplicadas en el APK. **NORMAL.** No se añadieron funciones, cajas, herramientas ni recursos a un perfil de público. El proyecto aislado de Campus Offline exige DEV y se mantiene aparte del Paseo histórico. No se entregó APK NORMAL.

## 9. Visita de validación

En modo avión, con dos teléfonos ARCore de diferente gama y la misma versión DEV, grabar recorridos desde **Prueba → Grabar recorrido**, con cortes sin interfaz superpuesta para las fotos de inspección. Marcar reinicio, primer fotograma evaluable, primera candidata, primera pose aplicada, cambio de fachada, pérdida y recuperación. Registrar en cada estación la distancia a una esquina o al plano con telémetro, altura del teléfono, dispositivo/lente, luz, oclusión, orientación y dirección desde la que se apunta. Usar estaciones marcadas que otro operador pueda repetir. Medir PSS y FPS en frío y después de al menos diez minutos. Separar las sesiones en ajuste y verificación antes de elegir parámetros.

| Estación | Controles físicos y casos de cámara |
| --- | --- |
| Teología | Rampa y esquina del parapeto, extremo opuesto y fondo por el jardín. Dos extremos del frente y correspondencia de una esquina común frente/lateral. Confirmar base donde cambie la cota. |
| Ciencias Básicas | Vereda y rampa del frente, encuentro del paño lateral y fachada larga, entrada bajo pórtico y costado con vanos verticales. Medir las dos esquinas del parapeto, el retranqueo del pórtico, fachada y pavimento al pie. |
| X1 | Entrada del toldo PACE, extremo de la puerta baja y vereda del costado. Medir cada extremo del techo y de la base y registrar pendiente, toldo y barandas como oclusores. |
| EIC | Escalera/rampa de acceso, retorno del extremo con palmera y extremos de ambas alas vistos desde el corredor. Medir al menos dos puntos de cota de techo y base por ala, ambos planos delanteros, profundidad de los retornos y el quiebre donde cambian los planos. Medir el fondo solo desde acceso seguro. Probar justo dentro y fuera de 22 m y localizar EIC directamente y tras pasar desde X1 y Teología. |
| Controles de rechazo | Cielo, suelo y vegetación; muro repetitivo fuera de cobertura, toldo sin edificio y persona en primer plano durante un giro. Correr los ensayos también después de perder y recuperar ARCore. |

Para cada edificio, usar frente recto, oblicuos izquierdo y derecho de ~30–45°, lateral y esquina cercana, de pie en lugares transitables. Cubrir 5–10 m en entradas, 15–25 m en veredas y 35–50 m desde donde la fachada sea visible. Repetir vertical/horizontal en un punto fijo, con sol directo y sombra/contraluz en otra pasada. Incluir transición con dos fachadas, ocultar brevemente la cámara y volver a la misma fachada y a otra. Tras confirmar, girar hacia otra caja sin iniciar búsqueda manual para comprobar el registro común. Si se pierde seguimiento, dejar al menos 10 s de grabación posterior para observar recalibración y tiempo hasta la primera pose validada.

Para una precisión absoluta, medir en un marco común con estación total o referencias de precisión conocida, ligadas al pavimento y a la fachada, con al menos tres controles distribuidos por edificio y controles adicionales para EIC. Usar puntos independientes de las vistas elegidas para calcular el ajuste. La discrepancia de cada esquina debe poder atribuirse a la caja, registro o pose mediante proyecciones con estación conocida, poses directas repetidas y observación cruzada. La evidencia angular, lateral y métrica en el sitio es todavía insuficiente para fijar tolerancias físicas de entrega.

## 10. Reproducción local

Evidencias ignoradas por Git bajo `Tools/LocalizacionOffline/salida/campus/evaluacion-2026-12-20/`. Mantener fotos y nubes originales fuera de Assets. Los scripts no escriben sobre sus rutas de origen.

- `inventario-campo/inventario.json`, `G01-01.jpg` a `G09-01.jpg` y `videos/` conservan selección, tamaños, cámaras, hashes y tiempos de origen.
- `nubes/geometria.json` y `nube-*.png` conservan resultados globales, pares, sectores, alas y cortes ortogonales. `controles-reproyeccion.json` repite los dos controles anteriores.
- `proyecciones/` contiene las vistas COLMAP, los ejemplos anotados y consultas reproducidas. `proyecciones-campo17/` contiene proyecciones o motivos de rechazo sobre la muestra de la visita.
- `*.jsonl` y `resumen.json` conservan comparación por consulta, método, edificio y condición, más los datos Android históricos extraídos sin escribir en las grabaciones.
- `stage-base.log`, `stage.log`, `campus-editmode-*.{log,xml}`, `campus-prepare.log`, `campus-build-final.log`, `python-base.log` y `graphify.log` contienen las verificaciones de programa y proyecto.
- `AncoRA-Campus-Offline-Fiabilidad-DEV.apk`, `auditoria-apk-final.txt` y `apk-final-*.txt` contienen el paquete de pruebas y la auditoría de recursos, permisos, metadatos y firma.

Con Python 3.12, NumPy 2.5.5, SciPy 1.18.1, OpenCV de escritorio 5.1.0.95, ONNX Runtime 1.32.0, Pillow 13.0.0, Matplotlib 3.11.2 y ffmpeg/ffprobe en PATH. Las grabaciones y rutas de manifiestos vienen del [informe anterior](CampusOffline-Localizacion-2026-12-17.md).

```sh
T=Tools/LocalizacionOffline
C="$T/salida/campus"
O="$C/evaluacion-2026-12-20"
D="$HOME/Downloads/AncoRA-SIFT-prueba/datos"
WALKS="$HOME/Downloads/grabaciones 15:12"
MAP="$C/refuerzo/mapa-reforzado"
LABELS="$T/etiquetas-campo-2026-12-17.json"
mkdir -p "$O"

python "$T/inventariar_campo.py" --root "$HOME/Downloads/Fotos 17-12 para probar" \
  --root "$HOME/Downloads/Fotos del Campus 1" --root "$HOME/Downloads/fotos del campus 2" \
  --root "$HOME/Downloads/capturas" --catalog "$D/catalogo.csv" --references "$D/fotos" \
  --output "$O/inventario-campo" --max-per-group 24 --video-step 6 --labels "$LABELS"

python "$T/comparar_nubes_campus.py" \
  --clouds "$HOME/Downloads/Comparacion mapas UCN/sift-incremental.ply" \
           "$HOME/Downloads/Comparacion mapas UCN/densa-1000.ply" \
           "$HOME/Downloads/Comparacion mapas UCN/densa-todas-1000.ply" \
  --drone Escenas/Campus/Campus.ply --registration "$C/registro.json" \
  --boxes "$T/Android/cajas-calibradas.json" --output "$O/nubes"

evalua_historico() {
  local map_path="$1" result_path="$2"
  shift 2
  python "$T/evaluar_campus.py" --map "$map_path" --recordings "$WALKS" \
    --queries "$C/evaluacion-2026-12-17/fotos-1.json" "$C/evaluacion-2026-12-17/fotos-2.json" \
              "$C/negativas-consultas.json" --output "$result_path" "$@"
}
evalua_historico "$MAP" "$O/base.jsonl"
evalua_historico "$MAP" "$O/base-zoom.jsonl" --retry-zoom-from "$O/base.jsonl"
evalua_historico "$C/mapa-v1" "$O/mapa-v1.jsonl"
evalua_historico "$C/mapa-10000" "$O/mapa-10000.jsonl"
python "$T/evaluar_campus.py" --map "$MAP" --recordings "$O/sin-recorridos" \
  --queries "$O/inventario-campo/consultas-G0"{1,2,3,4,5,6}.json --output "$O/campo17-base.jsonl"
python "$T/ensayar_encuadres.py" --map "$MAP" --baseline "$O/base.jsonl" --output "$O/encuadres.jsonl"
python "$T/ensayar_encuadres.py" --map "$MAP" --baseline "$O/campo17-base.jsonl" --output "$O/campo17-encuadres.jsonl"
python "$T/ensayar_encuadres.py" --map "$MAP" --baseline "$O/campo17-base.jsonl" --only-optical --output "$O/campo17-optica.jsonl"
python "$T/resumir_fiabilidad.py" --evidence "$O" --labels "$LABELS" --recordings "$WALKS" --registration "$C/registro.json"
python "$T/campus_offline.py" localizar --map "$MAP" --queries "$C/mapa-v1-consultas.json" \
  --framing completo --recover --output "$O/controles-colmap.json"

python "$T/campus_offline.py" exportar --model "$D/modelo" --photos "$D/fotos" \
  --catalog "$D/catalogo.csv" --onnx "$MAP/xfeat.onnx" --alignment "$C/registro.json" \
  --output "$O/mapa-24000" --points 24000 --holdout-step 12
python "$T/evaluar_campus.py" --map "$O/mapa-24000" --recordings "$WALKS" \
  --queries "$C/evaluacion-2026-12-17/fotos-1.json" "$C/evaluacion-2026-12-17/fotos-2.json" \
            "$C/negativas-consultas.json" "$O/inventario-campo/consultas-G0"{1,2,3,4,5,6}.json \
  --output "$O/mapa-24000.jsonl"
python "$O/derivar-paquetes-fijos.py" --base "$MAP" --expanded "$O/mapa-24000" --output "$O/mapa-24000-indice-fijo"
python "$T/evaluar_campus.py" --map "$O/mapa-24000-indice-fijo" --recordings "$WALKS" \
  --queries "$C/negativas-consultas.json" "$O/inventario-campo/consultas-G0"{1,2,3,4,5,6}.json \
  --output "$O/mapa-24000-indice-fijo.jsonl"
python "$T/medir_latencia_campus.py" --maps "$C/mapa-10000" "$C/mapa-v1" "$MAP" "$O/mapa-24000" \
  --baseline "$O/base.jsonl" --output "$O/latencia-pareada.jsonl"

python "$T/medir_cajas.py" --model "$D/modelo" --controls "$T/controles-cajas-2026-12-14.json" \
  --registration "$C/registro.json" --output "$O/controles-reproyeccion.json"
python "$T/proyectar_cajas_campus.py" --model "$D/modelo" --catalog "$D/catalogo.csv" --photos "$D/fotos" \
  --controls "$T/controles-cajas-2026-12-14.json" --boxes "$T/Android/cajas-calibradas.json" \
  --registration "$C/registro.json" --results "$O/base.jsonl" "$O/base-zoom.jsonl" --output "$O/proyecciones"
python "$T/proyectar_cajas_campus.py" --boxes "$T/Android/cajas-calibradas.json" --registration "$C/registro.json" \
  --results "$O/campo17-base.jsonl" --output "$O/proyecciones-campo17"
```

Para preparar y ejecutar Unity, seguir [Campus Offline Android](CampusOffline-Android.md) con el mapa reforzado. La comprobación nativa de `.bytes` de Immersal corresponde al Paseo histórico. Para Campus Offline se valida escena, carga del ONNX durante el banco, hashes de paquetes y contenido del APK aislado.
