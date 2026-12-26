# Fachadas por época en Campus Guayacán

Son interpretaciones. Desde la 0.7.4 (24-dic-2026) van también en NORMAL, por decisión de Gael. Las referencias guían materiales y proporciones de vanos. No documentan el aspecto exacto de estos tres edificios en esas fechas. Las fotos no se incluyen en la aplicación.

| Época | Decisiones de diseño | Referencias visuales |
| --- | --- | --- |
| 1950 | Ciencias Básicas toma del Palace el balcón central, los frontones y las rejas. Teología combina estuco rojizo, pilastras y contraventanas. X1 es un pabellón bajo con cornisas y antepecho de cubierta trabajado. | Fotografías de Aldunate y el Palace aportadas al proyecto, [calle Aldunate, Surdoc 30-717](https://fotografia.surdoc.cl/registro/30-717/pdf#page=2) y [Memoria Chilena](https://www.memoriachilena.gob.cl/602/w3-article-70341.html) |
| 1980 | Ciencias Básicas y X1 combinan pilares anchos, antepechos de ladrillo y ventanas divididas. Teología lleva estuco claro, carpintería rojiza y corredor con tornapuntas. | [Municipalidad de La Serena en 1980](https://www.enterreno.com/moments/municipalidad-de-la-serena-1980-8429?page=1) y [campus San Joaquín, Archivo UC](https://archivouc.uc.cl/handle/123456789/14464) |
| 2000 | Accesos con marquesinas suspendidas, aluminio, vidrio de mayor superficie en el acceso, antepechos opacos en las salas y parasoles. Teología combina ladrillo y celosías verticales de madera. | [Escuela de Medicina UC](https://www.archilovers.com/projects/172939/uc-medical-school.html) y [detalle de fachada de ladrillo](https://www.architectmagazine.com/project-gallery/universidad-catolica-de-chile-medical-school_o). La [biblioteca de Guayacán](https://www.ucn.cl/comunicaciones-ucn/noticias/biblioteca-del-campus-guayacan-ucn-habilita-servicio-de-prestamo-y-devolucion-de-libros/) aporta una referencia local posterior. |

## Materiales y luz

El shader `AncoRA/Paseo/Fachadas` usa cuatro juegos de texturas de Poly Haven con [licencia CC0](https://polyhaven.com/license). Los archivos originales están en `Assets/AncoRA/Paseo/_Materiales/Fachadas`. La escala de las superficies, el tinte, el desgaste y el mobiliario virtual son decisiones artísticas.

| Material | Fuente | Uso en la fachada |
| --- | --- | --- |
| Estuco | [Worn Plaster Wall](https://polyhaven.com/a/worn_plaster_wall) | Pintura gastada, con menos marcas en 2000 |
| Hormigón | [Concrete Wall 005](https://polyhaven.com/a/concrete_wall_005) | Pilares y zócalos. Aporta variación fina al metal |
| Ladrillo | [Red Brick](https://polyhaven.com/a/red_brick) | Mampostería con juntas y relieve |
| Madera | [Wood Table 001](https://polyhaven.com/a/wood_table_001) | Veta de puertas, vigas y celosías |

Cada juego incluye color sRGB, normales OpenGL y canales lineales de oclusión ambiental y rugosidad. La respuesta metálica se controla por tipo de pieza. Se comparten los 12 mapas entre edificios, con mipmaps y un máximo de 1024 px para color y normales y de 512 px para los mapas ARM. Al alejarse, se desvanece el relieve y se simplifica el interior. Los reflejos del cielo y de las fachadas son simulados. Detrás del vidrio, las cortinas, las mesas y la pared del fondo ocupan planos distintos. El fondo se muestrea en una de cuatro zonas de `Interiores.jpg`, compartida por los tres edificios. Para regenerarla, ejecutar `blender --background --factory-startup --python Tools/InterioresBlender.py` con Blender 4.3. El script usa una escena nueva y la iluminación de Cycles.

`PaseoFacadeShadow` proyecta la malla opaca de cada modelo activo sobre una textura RHalf de 1024 × 1024 (2 MiB). Comprueba la dirección local del sol hasta cinco veces por segundo y solo repite la proyección si cambia más de unos 1,5° o se pierde la textura. Al ocultar el modelo libera la textura. En equipos sin soporte de mezcla RHalf se mantienen las sombras aproximadas de los vanos. La franja translúcida al pie de la fachada se desvanece hasta 1,35 m del muro y no escribe profundidad. En X1 usa el desnivel configurado para su única sección. No se detectan pendientes nuevas ni se reconstruyen las sombras de otros edificios reales.

`PaseoFacadeBuild` vincula el shader, las texturas y `PaseoFacadeLight` a la copia de escena de Play o del APK (DEV y NORMAL). Si el dispositivo no admite el shader se conserva el acabado anterior. [AR Foundation 6.5](https://docs.unity3d.com/Packages/com.unity.xr.arfoundation@6.5/api/UnityEngine.XR.ARFoundation.ARLightEstimationData.html) aporta dirección, intensidad y color según la disponibilidad del dispositivo. Cuando llegan armónicos esféricos ambientales se evalúan hacia arriba y hacia abajo para teñir el reflejo del cielo y el rebote desde el piso. Si faltan muestras durante más de 1,5 s, la luz vuelve gradualmente al valor de respaldo. Al deshabilitar el componente se libera la suscripción y se restaura la configuración de cámara si sigue siendo la solicitada por el componente.

En EditMode ejecutar también `FacadeMaterialUsesColourTexturesAndLinearSurfaceData` y `ContactFollowsTheMeasuredGradeAndLeavesWindowsAndRoofInPlace`. En Android DEV revisar cambios de sol a sombra, reflejos en movimiento, legibilidad del estuco con el filtro de 1950, transiciones entre épocas y recuperación tras pérdida de seguimiento. Medir tiempo de GPU y memoria también en NORMAL (pendiente).

## Geometría de 1950

X1 conserva su volumen calibrado. La [historia de la sede](https://www.noticias.ucn.cl/destacado/sede-coquimbo-celebro-por-primera-vez-su-aniversario/) sitúa el comienzo de la actividad académica en marzo de 1968. La fachada de 1950 es una interpretación del patrimonio urbano de Coquimbo. Se desconoce qué ocupaba entonces la huella de X1.

Los tres modelos usan ventanas altas y estrechas, vidrios retranqueados, carpinterías divididas y rejas de planta baja. La versión de 1980 recupera paños horizontales bajo corredores. En 2000 el centro de la fachada tiene más vidrio que las salas laterales.

Los perfiles del frontón, la cornisa y el vierteaguas se generan con la API de Blender 4.3. Para modificarlos, editar `Tools/RelievesBlender.py` y ejecutar `blender --background --factory-startup --python Tools/RelievesBlender.py` desde la raíz, o usar Python 3.11 con `bpy==4.3.0` y NumPy 1.26.4. El resultado es `PaseoPeriodBuilding.Relief.cs`. El generador ajusta las piezas al ancho de cada vano y recalcula sus normales. El dispositivo usa los datos ya exportados.

## Alcance y validación

- En Play y en los dos APK, `PaseoMapContent` genera cada fachada al mostrar por primera vez el modelo de esa época. Cada una conserva su malla y material para las transiciones. La escala incluye el margen de la caja. En Ciencias Básicas, Teología y X1, las cubiertas y los remates suben otros 25 cm en las tres épocas para cubrir mejor el borde superior del edificio real. Este ajuste visual deja el suelo, los vanos y las cajas en su sitio. La cifra es provisional hasta comprobarla en terreno. Las galerías y marquesinas sobresalen hasta 1,53 m del muro. No se modifican los mapas, la pose ni el tamaño calibrado.
- «Hoy» muestra la cámara. EIC sigue oculto y sin modelo asignado en `edificio.json`. Solo la captura dedicada excluye este reemplazo.
- Para comprobar la geometría, ejecutar `PaseoTrainPassTests.StreetFrontsFitTheCalibratedHeightsAndUse16BitIndices` en EditMode. En Play y después en Android DEV, recorrer 1950 → 1980 → 2000 → Hoy y volver en sentido inverso. Revisar la base, las esquinas, la continuidad del revelado, el paso del tren, la separación del peatón y la legibilidad de los parasoles a distancia. Repetir tras recuperar la localización.
- Pendientes de validación en Unity y en terreno la iluminación, las transiciones, el rendimiento y el ajuste de los salientes al paseo. Ya van en NORMAL sin esa validación, rotuladas en pantalla como «recreación ilustrativa»; falta que la UCN revise el contenido histórico.
