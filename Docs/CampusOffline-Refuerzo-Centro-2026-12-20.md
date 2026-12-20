# Refuerzo y calibración del cruce central · Campus Offline DEV

El tramo prioritario es el paso entre **Ciencias Básicas, Teología y X1**, donde se puede girar de una fachada a otra desde la misma vereda. Se corrigieron dos bordes de cajas DEV y se exportó un mapa candidato específico para el cruce. EIC sigue disponible con sus dos alas. El APK existente queda como referencia y esta ronda no generó otro.

## El punto del cruce

Se construyó un sector de análisis con el triángulo entre los centros de los tres edificios, un margen de 2 m para cubrir la vereda, exclusión de la huella de los edificios y selección de cámaras a pie. El plano identifica una estación **dentro** del triángulo, junto a la baranda donde se mira hacia el letrero de X1, hacia el paño largo de Teología y hacia Ciencias Básicas al otro lado del paso. Sus coordenadas de reconstrucción son este **0,99 m**, norte **8,73 m**, altura de cámara **2,46 m** en la escena. Las tres tomas elegidas quedaron a **0,71 m o menos en horizontal** de esa estación según COLMAP. Se tomaron en momentos distintos y comparten el marco métrico.

La lámina `centro/giro-en-el-centro.jpg` proyecta las aristas exteriores de cada caja con las cámaras reconstruidas de esa estación. La parte que queda recortada o detrás del pórtico no se utiliza como control. En la vista de Ciencias Básicas se distinguen el parapeto, el retorno visible y la base frente a la rampa. El plano `centro/plano-centro.png` permite encontrar el cruce sin traducir esas coordenadas locales a GPS.

## Ajustes de cajas

Para medir geometría se fijaron las poses e intrínsecos COLMAP, incluida la distorsión, y se proyectó cada opción con las **mismas** cámaras. Las marcas blancas señalan cantos físicos visibles. El error es la distancia perpendicular en imagen desde cada marca al canto 3D proyectado. Se inspeccionaron dos nubes densas relacionadas con el SIFT y se usaron por separado la envolvente, la fachada dominante y las partes ocluidas. Las medidas verifican coherencia con el modelo visual, con incertidumbre en la identificación de algunos cantos y sin control topográfico en el sitio.

| Edificio | Resultado de la revisión |
| --- | --- |
| **Teología** | La cara local −X estaba adelantada. La banda de muro dominante de las dos densas quedó a unos **0,67 m hacia adentro**. Se retrajo la cara renderizada **0,60 m**. La mediana sobre doce marcas de seis vistas pasó de **9,74 a 2,51 px** y mejoró la mediana de cada vista. Se conservan el otro extremo, techo y base. |
| **X1** | El extremo del letrero ya coincidía cerca de la base. En el extremo del toldo, las intersecciones con el plano del muro frontal situaron cuatro marcas entre **0,51 y 0,66 m por debajo** de la base anterior, en dos vistas. Se bajó la base **0,58 m solo en ese extremo** y se interpoló el borde de la caja entre los extremos. La mediana sobre ocho marcas en cuatro vistas bajó de **16,41 a 2,80 px**. El techo queda horizontal. La interpolación es una aproximación entre los controles, con la base central y trasera pendientes de verificación física. |
| **Ciencias Básicas** | En las vistas del cruce, el canto superior acompaña el parapeto y el rectángulo incluye el pórtico. Reducir el lateral y el fondo produjo **9,76 px** frente a **6,33 px** en el canto que se pudo medir. El fondo no tuvo una vista suficientemente útil para validar ese recorte. Se conservó el preset anterior. El pórtico y las barandas explican parte de las aparentes diferencias entre el rectángulo y el contorno visible. |
| **EIC** | La banda dominante del paño del ala 2 aparecía unos 0,23 m hacia adentro en ambas densas, pero el ensayo de moverla 0,20 m aumentó el error mediano del canto exterior de **3,28 a 3,96 px**. La banda y el límite exterior pueden corresponder a planos distintos. Se conservan sus dos alas y cotas actuales. |

La forma de Teología y X1 vive en `Android/cajas-calibradas.json` y se aplica al generar Campus Offline DEV. Teología usa un recorte de la sección visible. X1 define `desnivelBaseX` en metros, en orden −X/+X, con valores `[0, -0.58]`. La malla de la sección interpola altura solo hacia la base. Los centros, giros, dimensiones nominales de las envolventes, escala de modelos y raíz común permanecen en el mismo registro. Las secciones existentes se leen con desnivel cero por defecto. Los ajustes de campo anteriores y las grabaciones conservan sus archivos y su ruta; la aplicación devuelve las poses y dimensiones de la envolvente en una exportación de calibración. El preset DEV sigue siendo la fuente de forma de las secciones.

## Refuerzo del localizador

Las fotos de construcción y sus poses proporcionan coordenadas para los paquetes. Para sumar apariencia de capturas recientes sin mover los puntos se ensayó un registro de fotos con SIFT. Primero se recuperaron referencias con el VLAD existente, después se estimó la pose con correspondencias SIFT a puntos COLMAP y se exigió acuerdo entre referencias de posiciones u orientaciones distintas. Se registraron **51 de las 65 fotos del Campus 1 del 14-dic**, incluidas 50 que superaron además el filtro de fachada permitida, cobertura y reproyección para enriquecer. De 40 JPEG originales panorámicos del Xiaomi 15T del 17-dic solo tres tuvieron esa corroboración y se mantuvieron fuera del entrenamiento de mapas.

El enriquecimiento conservador del día 14 añadió **48 firmas VLAD, 82 puntos y 88 descriptores actualizados**. Cada actualización o nueva aparición exigió observaciones concordantes del mismo punto desde distintos encuadres o posiciones. Se compararon firmas solas, paquetes nuevos, ambos combinados y paquetes con preferencia por superficies de fachada más reserva de contexto. El paquete **prioritario** usa este refuerzo para Ciencias Básicas, Teología y X1, con el paquete y las referencias del EIC original.

El **mapa-centro** se generó por separado con **418 referencias de construcción en el cruce**, distribuidas en 106 de Ciencias Básicas, 176 de Teología y 136 de X1. Se excluyeron de la selección las fotos de control del índice, incluidas colisiones de hash. Cada paquete prioritario conserva 10.000 puntos corroborados por varias referencias de esa zona. El paquete de EIC, su índice por vista, el refuerzo lateral de Teología, el ONNX y el registro se conservaron en sus formatos y contenidos originales. El resultado pesa aproximadamente **9,69 MB** antes del registro y las licencias, frente a 10,83 MB del mapa general. Está listo como candidato DEV separado.

### Prueba específicamente en el cruce

Las 41 fotos de control se excluyeron del índice y del refuerzo específico. Sus cámaras y los puntos 3D todavía pertenecen al mismo SfM de noviembre. Se mantuvieron K, distorsión, encuadre y solver entre los mapas. La mediana de inliers se mide solo en poses correctas de la fachada, con las diferencias que introduce cada selección.

| Fachada en el cruce | Mapa general, aciertos / mediana de inliers | Mapa prioritario | Mapa-centro |
| --- | ---: | ---: | ---: |
| Ciencias Básicas | 11/12 · 100 | 11/12 · 94 | **12/12 · 144** |
| Teología | 16/16 · 82 | 15/16 · 77 | **16/16 · 105** |
| X1 | 13/13 · 93 | 13/13 · 79 | **13/13 · 131** |
| Total | **40/41** | **39/41** | **41/41** |

La diferencia p50/p90 de centro con la pose COLMAP, general → centro, fue **0,028/0,048 → 0,037/0,065 m** en Ciencias Básicas, **0,031/0,218 → 0,017/0,041 m** en Teología y **0,026/0,037 → 0,018/0,070 m** en X1. La evidencia principal del refuerzo es el aumento de soporte geométrico en las tres direcciones. La comparación de poses sigue dentro de la reconstrucción y no garantiza precisión en metros en ARCore.

### Capturas de otras visitas

| Variante | Candidatas correctas 17-dic, 123 casos | PGM del 15-dic, 43 casos | Candidatas del lote 2 del 14-dic, 145 sin etiqueta exhaustiva |
| --- | ---: | ---: | ---: |
| General | 15 | 23 | 43 |
| Firmas nuevas solas | 15 | 23 | 43 |
| Paquetes observados solos o combinados con las firmas | 12 | 25 | 42 |
| Preferencia por fachada, 30 % de contexto | 16 | 25 | 44 |
| Fachadas y observaciones recientes, 30 % de contexto | 18 | 25 | 45 |
| Fachadas y observaciones recientes, sin contexto | 17 | 22 | — |
| Fachadas y observaciones recientes, 65 % de contexto | 18 | 25 | — |
| Prioritario, EIC de base | 17 | 25 | 43 |
| **Centro, EIC de base** | **16** | **23** | — |

Todos rechazaron los cuatro negativos dedicados. Las variantes sobre etiquetas conocidas no mostraron candidatas de fachadas fuera de las permitidas en este muestreo. Los videos son series correlacionadas. La segunda carpeta del 14 informa cantidad de candidatas y no precisión de identidad. El lote del 17 y ambos recorridos se conservaron fuera de la actualización de descriptores.

En las doce fotos o fotogramas del 17 identificados visualmente como tomas mixtas o de corredor con al menos dos de los tres edificios prioritarios, el general y el prioritario rechazaron las doce. El mapa-centro recuperó una, `G03-523`, con **29 inliers** y pose candidata de Ciencias Básicas. La fachada y el pórtico visibles concuerdan con la proyección; el encuadre corta parte de su contorno y la foto usa focal aproximada. Por soporte, esa candidata requeriría otra observación concordante para mover una raíz en vivo. La lámina está en `centro/fotos-ejemplo/`. En los PGM completos del día 15, el mapa-centro ganó tres poses, incluidas dos de Ciencias Básicas, y perdió tres de X1. Esa regresión impide sustituir el mapa general. El centro queda como variante de prueba localizada.

## Verificación y próximo recorrido

- Unity 6000.6.0f1 aprobó **28 pruebas Campus Offline EditMode** e hizo `Prepare` sobre la copia aislada. El YAML generado contiene la sección recortada de Teología y el extremo de X1 con `baseOffsetFraction.y = -0.13151927`, equivalente a −0,58 m con la altura nominal. Se comprobó en la malla que las dos cotas de techo y la huella siguen iguales.
- Paseo aprobó **599 pruebas EditMode** en otra copia aislada. `Prepare`, `Validate` y la carga nativa de los diez mapas del Paseo en el Editor finalizaron correctamente.
- Pasaron **17 pruebas Python** pertinentes, seis de ellas nuevas para refuerzo, selección del cruce y reproyección. Graphify se actualizó después de los cambios.
- El generador verificó los hashes y creó una copia aislada con el mapa-centro y el preset actualizado. No se compiló ni se instaló un APK. **DEV** recibe las dos correcciones de forma y los bancos de ensayo. **NORMAL** no recibe ese preset ni los mapas experimentales.

En la próxima visita, situarse junto a la baranda del plano y hacer tres arranques directos por fachada desde el mismo lugar, en vertical y horizontal. Después hacer un solo giro continuo X1 → Teología → Ciencias Básicas → X1 manteniendo el anclaje y grabar una pérdida y recuperación de ARCore. Comprobar el canto del lateral de Teología, el encuentro del muro y la base junto al toldo de X1 y el parapeto y arranque de la rampa de Ciencias Básicas. Repetir unos pasos hacia la intersección de las veredas para comprobar que un cambio de ángulo no desplace las otras cajas. Medir con referencia física la diferencia de base de X1 y los dos cantos corregidos antes de certificar alineación.

## Evidencias y reproducción

Datos y resultados locales ignorados por Git en `Tools/LocalizacionOffline/salida/campus/refuerzo-visual-2026-12-20/`. Los subdirectorios `cajas-validadas`, `cajas-prioritarias` y `eic-candidato` contienen imágenes anotadas y `vistas.json` con coordenadas, observaciones y errores. Las comparaciones de mapas están en `prueba-*.jsonl`, `mapas/` y `centro/poses-*.json`. Los controles de canto tienen nombres de referencia y píxeles en `Tools/LocalizacionOffline/controles-cantos-2026-12-20.json`. El método y entorno base están en [Fiabilidad de Campus Offline del 20 de diciembre](CampusOffline-Fiabilidad-2026-12-20.md).

```sh
T=Tools/LocalizacionOffline
C="$T/salida/campus"
D="$HOME/Downloads/AncoRA-SIFT-prueba/datos"
O="$C/refuerzo-visual-2026-12-20"
MAP="$C/refuerzo/mapa-reforzado"
BOXES="$T/Android/cajas-calibradas.json"
python "$T/refuerzo_centro_campus.py" --map "$MAP" --model "$D/modelo" \
  --photos "$D/fotos" --catalog "$D/catalogo.csv" --boxes "$BOXES" \
  --holdout "$C/mapa-v1-consultas.json" --output "$O/centro"
python "$T/campus_offline.py" localizar --map "$O/centro/mapa-centro" \
  --queries "$O/centro/consultas-centro.json" --framing completo --recover --output "$O/centro/poses-centro.json"
python "$T/revisar_caras_campus.py" --model "$D/modelo" --catalog "$D/catalogo.csv" --photos "$D/fotos" \
  --registration "$C/registro.json" --boxes "$O/cajas-base.json" --candidate "$BOXES" \
  --controls "$T/controles-cantos-2026-12-20.json" --face 'Teologia-1:-x' \
  --face 'CienciasBasicas-1:+z' --face 'CienciasBasicas-1:-x' --face 'X1-1:+z' \
  --face 'EIC-1:+z' --face 'EIC-2:+z' --output "$O/cajas-validadas"
```

Las variantes recientes se regeneran con `registrar_fotos_refuerzo.py --queries "$C/evaluacion-2026-12-17/fotos-1.json"`, `exportar_refuerzo_observado.py`, `exportar_paquetes_fachada.py --context 0.30` o `0.65`, y `combinar_paquetes_prioritarios.py --priority CienciasBasicas Teologia X1`. Las entradas son las mismas fotos, modelo COLMAP y mapa general documentados en esta página. Los archivos derivados se guardan fuera de Assets.
