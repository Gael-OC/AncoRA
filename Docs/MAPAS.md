# Hacer un mapa y agregar un edificio

El mapa permite que la app sepa dónde está. Se hace en un computador a partir de fotos y se copia al proyecto. El que viene
en el repositorio cubre los cuatro edificios actuales; solo hay que rehacerlo para sumar lugares o fotos nuevas.

```mermaid
flowchart TD
    A["Fotos del lugar<br/>y marcas de escala"] --> B["COLMAP en un servidor con GPU<br/>modelo 3D en metros"]
    B --> C["registrar_campus.py<br/>lo lleva al marco del campus"]
    C --> D["campus_offline.py<br/>arma los archivos de la app"]
    D --> E["refuerzo/ (opcional)<br/>suma fotos de otras horas"]
    E --> F["preparar.py instalar<br/>copia el mapa al proyecto"]
    D --> F
    F --> G["Cajas, modelos y prueba<br/>en el lugar"]
```

## Qué está fuera de Git

Pesa demasiado para GitHub. Está en el [Drive de AncoRA](https://drive.google.com/drive/folders/1BlTjZur2jH3MXftMJ2tinPnhvz9ERbY7),
carpeta `Entrega final`; su `LEEME.txt` explica cada parte. Sin estas fotos no se puede rehacer el mapa actual ni sumarle un
edificio. Pueden aparecer personas y patentes: no las vuelvas a publicar.

| Qué | Tamaño | Para qué |
|---|---|---|
| Fotos del 28 de octubre y 11 de noviembre (2 954), con `catalogo.csv` | 14 GB | Rehacer el modelo 3D |
| `sift-incremental/modelo-metrico` | hasta 6 GB | Exportar el mapa sin reconstruir de nuevo |
| Nube densa y mapas de profundidad | 65 GB | `verdad.py` y `afinar.py`. No está en el Drive; se puede volver a calcular |
| Fotos, videos y recorridos de diciembre, `verdad.json`, `mejor.pt` y `xfeat-mejor.onnx` | unos 12 GB | Reforzar el mapa y medir |

Los programas son COLMAP 4.2.1 con CUDA (lo instala el paquete del servidor), Python 3.12 y, para modelos, Blender 4.3 o
posterior. RealityScan 2.2 se usó una vez para la nube del dron.

## Preparar el computador

Los comandos son para macOS o Linux. En Windows cambia la segunda línea por `.venv\Scripts\activate`.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r Tools/LocalizacionOffline/requirements.txt
```

`exportar_onnx.py` necesita además el código original de XFeat:

```bash
git clone https://github.com/verlab/accelerated_features.git Tools/LocalizacionOffline/.deps/XFeat
```

```bash
git -C Tools/LocalizacionOffline/.deps/XFeat checkout --detach e92685f57f8318b18725c5c8c0bd28c7fe188d9a
```

Los ejemplos dejan sus resultados en `salida/`, que Git ignora. Créala con `mkdir salida`.

## 1. Sacar las fotos

- **Caminando.** Girar en un mismo punto no sirve: sin desplazamiento no hay profundidad. Paso lento y una foto cada 2 s.
- Teléfono horizontal, lente principal, sin zoom, sin HDR, siempre la misma resolución 4:3 (unos 12 MP).
- En cada fachada, **tres distancias**: cerca (8–12 m), media (15–20 m) y lo más lejos posible. Suma una pasada mirando un
  poco hacia arriba, otra en diagonal y un arco en cada esquina. Salen unas 350 a 500 fotos por edificio y teléfono.
- Camina también de un edificio al siguiente, mirando hacia el que viene. Esas fotos unen todo en un solo modelo.
- **Varias horas del día.** Es lo que más pesa: con un mapa hecho solo a mediodía, la app reconocía 7 % de las imágenes de
  las 16:30.
- Evita personas y patentes. Las fotos no van a Git.

**Marcas de escala.** Imprime [marcas-ancora-id00-11.pdf](marcas/marcas-ancora-id00-11.pdf) al 100 %. El cuadrado negro debe
medir 160 mm. Pega dos marcas por edificio a 3,000 m entre centros, planas y de frente a donde se camina, por ejemplo en una
baranda. Pon otras cuatro en línea, cada 9,000 m. Sirven para dar escala y para medir el error. Las distancias se anotan en
`Tools/Servidor/mapa-campus/control/marcas.json`. En el suelo solo se reconocen a menos de 4 m. Para más marcas,
`Tools/Marcas/generar_marcas.py`.

## 2. Reconstruir el campus en 3D

Se calcula en un computador Linux con GPU NVIDIA (30 GB de memoria de video libres y 150 GB de disco):

1. Haz una carpeta con `fotos/<cámara>/*.jpg` y un `catalogo.csv` con una fila por foto. Las columnas están en
   [DISENO.md](../Tools/Servidor/mapa-campus/DISENO.md#datos-de-entrada-todo-junto). El comando `catalogo construir` lo hizo para
   nuestras cámaras y fechas, que están escritas al inicio de `codigo/ancora_mapa/catalogo.py`: con otras hay que cambiarlas.
2. Crea el zip con `Tools/Servidor/mapa-campus/armar_paquete.sh CARPETA`.
3. En el servidor, `bash correr.sh`. Si se corta, el mismo comando retoma. [LEEME.txt](../Tools/Servidor/mapa-campus/LEEME.txt)
   trae los requisitos y [DISENO.md](../Tools/Servidor/mapa-campus/DISENO.md) explica cada paso.
4. Revisa el informe: cuántas fotos quedaron en un solo modelo y el error contra las marcas que no se usaron para la escala.

El mapa actual sale de la corrida `sift-incremental`. En las pruebas hechas con la app reconoció más fotos de Teología que
la de DISK (23 contra 18 de 27).

## 3. Llevar el modelo al marco del campus

```bash
python Tools/LocalizacionOffline/registrar_campus.py --source MODELO/puntos.ply --target Escenas/Campus/Campus.ply --up 0.0109 -0.03685 0.99926 --output salida/registro.json
```

`MODELO` es la carpeta `modelo-metrico`. El script gira y mueve el mapa sobre la nube del dron, sin cambiar la escala.

**`--up` es la vertical real y hay que medirla en cada modelo nuevo.** El actual está inclinado 2,2°. Sin corregirlo, las
cajas se corren unos 4 cm por cada metro de distancia. Se obtuvo de dos maneras que coincidieron: la dirección de los muros en
la nube densa y la gravedad que ARCore guarda en los recorridos (la posición de la cámara, `camara_world` en `eventos.jsonl`, tiene el eje Y vertical). No hay un script que lo haga.

`Campus.ply` se hizo con 234 fotos de dron, `Tools/AlinearDron.ps1` (Windows, RealityScan) y
`Tools/RegistroDron/georef_dron.js`. Para otro lugar hay que crear una nueva y cambiar el origen en `Campus-georef.json`.

## 4. Armar los archivos de la app

`PAQUETE` es la carpeta del paso 2 y `MODELO`, la misma del paso anterior. La carpeta de `--output` no debe existir.

```bash
python Tools/LocalizacionOffline/campus_offline.py exportar --model MODELO --catalog PAQUETE/catalogo.csv --photos PAQUETE/fotos --onnx Assets/StreamingAssets/CampusOffline/xfeat.onnx --alignment salida/registro.json --output salida/mapa --points 15000 --holdout-step 12
```

```bash
python Tools/LocalizacionOffline/campus_offline.py reforzar-teologia --map salida/mapa --model MODELO --catalog PAQUETE/catalogo.csv --photos PAQUETE/fotos --holdout-step 12 --output salida/mapa-teologia
```

El primero crea `indice.json`, `xfeat.onnx` y un `.bin` por edificio. El segundo agrega el paquete del costado de Teología.
`--holdout-step` aparta fotos para medir después y debe ser igual en los dos. Las fotos del dron no entran en este paso.

El `xfeat.onnx` del proyecto está ajustado con fotos del campus. **Para otro lugar, exporta el original** con
`exportar_onnx.py --width 640 --height 480 --output salida/xfeat.onnx` y úsalo en `--onnx`. El mapa y el modelo van siempre juntos: cambiar uno obliga a rehacer el otro.

Para probar con fotos propias antes de ir al teléfono:

```bash
python Tools/LocalizacionOffline/campus_offline.py inventariar-jpeg --photos FOTOS --assume-focal-mm 23 --output salida/consultas.json
```

```bash
python Tools/LocalizacionOffline/campus_offline.py localizar --map salida/mapa --queries salida/consultas.json --framing completo --recover --output salida/poses.json
```

Este comando usa una regla de emparejamiento más antigua que la app (dos vecinos en vez de ocho), así que acierta algo menos.

## 5. Sumar fotos de otras horas

Los scripts de `Tools/LocalizacionOffline/refuerzo/` agregan fotos nuevas a los mismos puntos 3D. Así se hizo el mapa actual.
Corren en el servidor con GPU y esperan las carpetas que define `comun.py` al inicio, además de un `entorno.sh` que está en
la carpeta de trabajo entregada aparte. No están pensados para correr en otro lugar sin cambiar esas rutas.

1. Inventa un nombre de grupo, por ejemplo `manana`, y agrégalo a `NEW` en `comun.py`. Así se mide antes de usarlo.
2. `medir-nuevas.sh manana CARPETA` ubica las fotos, calcula su posición de referencia y compara los mapas. Para cuadros de
   video, `medir-videos.sh`.
3. `sumar-fotos.sh NOMBRE` rearma los paquetes con todas las fotos y repite la medición. El resultado queda en `mapas/NOMBRE`.

`afinar.py` vuelve a entrenar XFeat con las fotos del campus. Solo hace falta si cambia mucho el lugar.
`cadena.sh`, `tercero.sh`, `puntos-y-final.sh`, `comparar.sh` y `alternativas.py` son las comparaciones que llevaron a la configuración
actual.

**Mide siempre con fotos que no entraron al mapa.** Con las mismas fotos el resultado sale inflado.

## 6. Instalar el mapa

```bash
python Tools/LocalizacionOffline/Android/preparar.py instalar salida/mapa-teologia --registro salida/registro.json
```

Comprueba las sumas, copia los archivos y actualiza `Assets/CampusData/registro.json`. Omite `--registro` si solo se sumaron
fotos. Después hay que [preparar la escena, correr las pruebas y compilar](DESARROLLO.md).

## 7. Ajustar las cajas

Cada edificio tiene una caja con centro, giro y tamaño. Los modelos se estiran a esa caja. Están en dos archivos que
**deben ser idénticos**: `Tools/LocalizacionOffline/Android/cajas-calibradas.json`, que lee la preparación de la escena, y
`Assets/CampusData/cajas.json`, que lee la compilación. Si cambias uno solo, la caja se mueve entre la escena y el APK.

```json
{"id": "X1", "posicion": [-14.045, 3.24, 2.676], "giro": 123.25, "tamano": [27.16, 4.55, 9.1]}
```

`posicion` es el centro de la caja en metros: este, altura y norte. `giro` son grados alrededor de la vertical. `tamano` es
ancho, alto y fondo. `secciones` es opcional y divide la caja en partes, medidas desde su centro; `desnivelBaseX` sube o baja
la base de una sección en sus dos extremos cuando el suelo está inclinado.

- **Desde fotos:** marca la misma esquina en dos o más fotos registradas y `medir_cajas.py` calcula su posición en metros.
  `controles-cajas.json` sirve de ejemplo. Rechaza esquinas con poco ángulo entre vistas o más de 4 px de error.
  Entrega esquinas, no cajas: el centro, el giro y el tamaño se calculan a mano a partir de ellas.

  ```bash
  python Tools/LocalizacionOffline/medir_cajas.py --model MODELO --controls Tools/LocalizacionOffline/controles-cajas.json --registration salida/registro.json --output salida/esquinas.json
  ```

- **En el lugar:** en la app DEV, abre el panel del equipo con cinco toques en «DEV», elige **Calibrar**, mueve la caja, guarda la
  vista y exporta. El archivo compartido trae los valores para copiar en los dos JSON.

Antes de culpar a la caja, descarta la posición: vuelve a localizar desde otra fachada. Si el error cambia, el problema no es la caja.

## Agregar un edificio

Los nombres de los edificios están escritos en varias partes del código. Además hacen falta las fotos originales, que están
[fuera de Git](#qué-está-fuera-de-git), porque el edificio nuevo debe quedar en el mismo modelo del campus. Ejemplo con `Biblioteca`:

1. **Anota el nombre.** Va antes que el mapa: si falta en `SECTORS`, sus fotos se descartan sin aviso.

   | Archivo | Qué cambiar |
   |---|---|
   | `Tools/LocalizacionOffline/colmap_campus.py` | `SECTORS`, con el código del catálogo, por ejemplo `BIB` |
   | `Tools/LocalizacionOffline/Android/preparar.py` | `SECTORS` |
   | `Tools/LocalizacionOffline/refuerzo/comun.py` | `SECTORS` |
   | `Assets/Plugins/Android/MobileLocalizer.java` | La expresión con los nombres permitidos, en `initialize` |
   | `Assets/AncoRA/Editor/CampusOffline/CampusOfflineBuild.cs` | `Expected`, en orden alfabético |
   | `Assets/AncoRA/Editor/Tests/` | `PaseoHiddenSidesTests`, `PaseoScreensTests`, `PaseoEpochTests` y `PaseoTrainPassTests` |
   | `Assets/AncoRA/Editor/CampusOffline/vistas-paseo.json` | Puntos del paseo alrededor del edificio, para la prueba de caras ocultas |

2. **Crea su ficha,** `Assets/AncoRA/Paseo/Biblioteca/edificio.json`, copiando la de Teología:

   | Campo | Qué es |
   |---|---|
   | `nombre`, `descripcion` | Lo que lee el público. Las pruebas piden una descripción de 150 a 620 caracteres |
   | `construido`, `foto` | Opcionales: año y archivo de imagen en la misma carpeta |
   | `tamano` | Ancho, alto y fondo en metros. Lo reemplaza la caja medida del paso 5 |
   | `campus` | `posicion` y `giro` aproximados, igual que en las cajas. Lo usa `registrar_campus.py` |
   | `modelo` | `academico`, `pabellon` o `clasico`. Cualquiera sirve; vacío deja el edificio sin modelos |
   | `carasOcultas` | Caras que nadie ve desde el paseo. Déjala en `[]`: la de Teología no corresponde |
   | `margenModelo` | Metros que el modelo sobresale de la caja. Si falta, 0,4 |

3. **Haz el mapa** con los pasos 1 a 4, más el 5 si quieres conservar el refuerzo.
4. **Instálalo** con el paso 6. `preparar.py` lo rechaza si sus edificios no son los de `SECTORS`.
5. **Agrega su caja** a los dos archivos del paso 7.
6. **Dale modelos.** Los tres `modelo.json` son obligatorios:
   - Copia un script de `Tools/ModelosBlender/`, por ejemplo `build_x1_1950.py`. Cambia el nombre y las medidas `W`, `D` y `H`,
     que son las de la caja más 0,4 m por lado. Ejecútalo desde la raíz con
     `blender --background --factory-startup --python Tools/ModelosBlender/build_biblioteca_1950.py`. Repite para 1980 y 2000.
   - Quedan en `Assets/AncoRA/Paseo/_FuentesModelos/Biblioteca/<época>/`, con sus texturas en `_Materiales/Edificios/Biblioteca/`.
   - Opcional: para que encima se dibuje una fachada generada, como en los demás, agrega el nombre en `PaseoPeriodBuilding.cs`,
     `PaseoPeriodBuilding.Campus.cs` y `PaseoFacadeBuild.cs`.
7. [Prepara, prueba y compila](DESARROLLO.md#antes-de-entregar-un-cambio), y revisa en el lugar.

Si el edificio queda cerca de la vía del tren, revisa también `PaseoTrainPath`.

Si **reemplazas** uno de los actuales, hay reglas con su nombre: EIC en `CampusOfflineTour`, Ciencias Básicas y Teología en
`PaseoTrainEvent`, X1 en `PaseoMapContent`, y el costado de Teología en `MobileLocalizer.java` y `campus_offline.py`.
