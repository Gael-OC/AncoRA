# Límites y pendientes

Estado de la versión 0.7.5 al 29 de diciembre de 2026.

## Qué está comprobado

### Medido en el computador

Acierto al primer intento, con error de 1 m o menos frente a una posición de referencia:

| Prueba | Versión anterior | 0.7.5 |
|---|---|---|
| 184 cuadros de dos videos del 17 de diciembre | 26 % | 90 % |
| 167 fotos del 22 de diciembre, 17:38–17:45, antes de sumarlas al mapa | 14 % | 87 % |

Los videos no son una prueba del todo independiente: 62 cuadros anteriores de los mismos se usaron para reforzar el mapa. En
las fotos, 1,2 % de los primeros intentos quedó mal ubicado. La referencia también es calculada, no medida con topografía.

### Medido en un teléfono (Xiaomi 15T, 22 y 23 de diciembre)

| | Antes de optimizar | Después |
|---|---|---|
| Consumo quieto | 5,4–6,2 W | unos 4,3 W |
| Emparejar una imagen | 1,2–1,7 s | 0,37–0,55 s |
| 1950 con tren | 25 cuadros por segundo | 25 cuadros por segundo |

Son de versiones anteriores a la 0.7.5, con una o dos corridas y ±0,4 W entre corridas iguales.

### Probado en el campus

El 28 de diciembre la 0.7.5 reconoció los edificios y mostró las épocas, el tren y la historia. Fue una revisión a simple vista:
no hay tiempos ni error en metros de ese día.

### Sin comprobar

- Error real de las cajas en terreno, medido con huincha u otra referencia.
- Tiempo hasta reconocer un edificio, consumo y calor con la 0.7.5, y más de 13 minutos seguidos de uso al sol.
- Otros teléfonos, sobre todo de gama media, y tabletas. La interfaz para ellos solo se vio en imágenes del Editor.
- El sonido del tren y el ritmo de los avisos al caminar, revisados con calma.

## Límites conocidos

- **X1 muy de cerca, bajo los toldos,** es lo más débil: 74 % en los videos. Los toldos no estaban al hacer el mapa.
- **No hay fotos de la mañana.** Ciencias Básicas con sol de tarde tenía pocas fotos y mejoró, con una muestra chica (17).
- **EIC** conserva modelos anteriores en 1980 y 2000. Su extremo más bajo queda fuera de la caja, y solo se ve hasta 22 m.
- Personas y árboles no tapan los modelos, porque la oclusión viene apagada.
- A menos de 6 m la app pide alejarse.
- El mapa reconoce el campus como estaba entre octubre y diciembre de 2026. Obras o pintura obligan a sumar fotos.
- Solo Android con ARCore.

## Por hacer, en orden

1. **Contenido.** La UCN debe revisar los textos de «Historia» y las fachadas. Falta el año de construcción y la historia propia
   de cada edificio, y no hay fotos antiguas.
2. **Medir en terreno.** Desde varios puntos por edificio y a distintas horas: tiempo hasta reconocer y error de las esquinas.
   Grabar cada recorrido con la app DEV.
3. **Fotos de la mañana, de X1 bajo los toldos y de EIC**, y [sumarlas al mapa](MAPAS.md#5-sumar-fotos-de-otras-horas).
4. **Probar en más teléfonos** y con personas mayores que no conozcan la app.
5. **Fachadas de EIC** para 1980 y 2000 con el mismo sistema que las demás.
6. **Rendimiento del tren**, que no pasa de 25 cuadros por segundo. Quitar el humo no cambió nada; el costo está en otra parte.
7. **Firma propia** para publicar. Hoy NORMAL usa la clave de depuración, que Google Play no acepta.
8. **Llevarla a otro lugar.** Requiere fotos, mapa y nube de referencia nuevos, y sacar del código los nombres de los edificios.

## Deuda en el código

Funciona, pero conviene saberlo antes de cambiarlo:

- Los cuatro edificios están escritos en varios archivos ([lista](MAPAS.md#agregar-un-edificio)). EIC tiene además reglas propias en
  `CampusOfflineTour`.
- Las cajas están en dos archivos iguales y ninguna prueba avisa si se separan.
- Hay dos `Prepare`. `PaseoSetup.Prepare` hornea los modelos completos y `CampusOfflineBuild.Prepare`, que corre al compilar,
  les quita las caras ocultas. Las pruebas de caras ocultas esperan el resultado del segundo.
- La versión y el código de Android están escritos en `CampusOfflineBuild.cs`.
- El APK lleva los modelos de Blender de Ciencias Básicas, Teología y X1 aunque se vean las fachadas generadas. Solo sirven de
  respaldo si el teléfono no admite el material.
- En `edificio.json`, `buscar`, `oculta`, `gps` y `campus.nube` no cambian nada en la app. La posición de la caja sale de los
  archivos de cajas; `campus.posicion` solo la usa `registrar_campus.py` como centro aproximado.
- Quedan comprobaciones contra un SDK de localización anterior (`XR Space Campus`, archivos `.bytes`) y el símbolo
  `ANCORA_CAPTURE`, que ninguna compilación activa.
- `PaseoBuildingModelBuilder.CreateMesh` y los valores `Scratches` y `Flicker` de las épocas solo los usan las pruebas.
- `CampusOfflineUi` interpreta algunos estados por su texto en español. Si cambias un mensaje, busca dónde se compara.
