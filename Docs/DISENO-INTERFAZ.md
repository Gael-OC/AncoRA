# Diseño de la interfaz y logo: «Enlozado» (21-dic-2026)

Decisiones del usuario sobre cómo se ve la app. Rigen para toda pantalla nueva o cambio de interfaz. Reemplaza a
«Fondeo», al rediseño v3 y al logo «5E» (quedan en Git, commit `502c663`). Los mockups están en un lienzo privado
del usuario («AncoRA: rediseño de la interfaz», diseño D); lo que importa está escrito aquí.

**Idea:** el letrero enlozado de calle de un puerto. Lo que la app dice va en placas azules con filete crema y
tornillos; los años son flechas pintadas en un poste; el ancla es el sello.

## Público: personas mayores y adultos

La app la usan visitantes del campus, muchos mayores. En las pantallas del público (perfil NORMAL):

- **Un mensaje a la vez.** La placa de abajo dice qué pasa o qué hacer. No hay otras barras.
- **La cámara es la pantalla.** Encima solo van la placa de abajo, «Ayuda» y, mientras busca, las cuatro esquinas.
- **Los textos nunca se tapan** con el dibujo, el cerro ni otra pieza de la interfaz.
- **Botones grandes:** 56–64 px de alto.
- **Letra:** títulos 29–34 px, placas y hojas 19–30 px. Las notas secundarias (permisos, avisos al pie) van en
  16–18 px: el usuario pidió no agrandar todo si la pantalla se entiende y fluye.
- **Nada técnico:** GPS, coincidencias, tiempos y demás herramientas solo en DEV.
- Textos cortos y con palabras comunes.

## Estilo

Todo está en `Assets/AncoRA/Paseo/_Ui/Paseo.uss`.

| Uso | Color |
|---|---|
| Azul enlozado (placas, botones) | `#15447C` |
| Crema (texto sobre azul, hojas, botón principal) | `#F6F1E4` |
| Tinta (texto sobre crema) | `#14263D` |
| Amarillo (lo reconocido, pista) | `#F2B705` |
| Tinta translúcida (lo que flota sobre la cámara) | `#08182A` al 78 % |
| Equipo (DEV): fondo y activo | `#141A22`, `#FF9D4D` |

- Tipografía (OFL): **Barlow Condensed** en letreros y botones, **Barlow** para leer, **Inter** solo en el equipo.
- El fondo de las pantallas sin cámara es un dibujo plano: el cerro de Coquimbo con la cruz, casas del puerto y la
  bahía. Sin fotos.
- Las imágenes (`_Ui/Enlozado/`: fondos, placas, ancla, íconos) se dibujan con `python3 Tools/GenerarEnlozado.py`.
  Para cambiarlas se edita ese script y se vuelve a correr, no se retocan los PNG.

## Pantallas

| Momento | Qué se ve |
|---|---|
| Inicio | Placa «COQUIMBO · como era antes», «Comenzar», logo UCN |
| Permisos | Una carta: cámara y ubicación (opcional), «Continuar». Solo la primera vez |
| Sin cámara, falta instalar ARCore, teléfono no compatible, no pudo empezar | Explicación y una salida clara |
| Buscando | Esquinas y placa «Apunta a un edificio»; a los 30 s, «¿No aparece?» y «Ver dónde mirar» |
| Ayudas | «Levanta el teléfono», «Casi listo», «Búscalo otra vez» (a los 8 s vuelve a buscar normalmente) |
| Edificio ubicado | Placa con su nombre; al tocarla sube el poste con «Hoy», 2000, 1980 y 1950. Al lado, un letrero crema con un libro: «Historia» |
| Muy cerca | La misma placa, con «Aléjate para verlo completo»: los años y la historia siguen a mano |
| Se mira a otro lado | Solo una etiqueta chica con el nombre y hacia dónde está. Al tocarla se eligen los años |
| Viaje | El ancla baja por su cadena y el año cuenta hasta el destino |
| Varios edificios | La placa nombra uno; sobre los demás, su nombre en una etiqueta chica que se puede tocar |
| Hojas | Ayuda, dónde mirar (plano), historia del edificio, salir |

Cuál placa toca se decide en `PaseoGuide.Decide`, y `PaseoGuideSteady` espera antes de cambiarla (1 a 1,5 s para mirar
a otro lado, estar muy cerca o perder la ubicación; las buenas noticias salen al tiro). Así un vistazo no mueve nada.
«¡Lo reconocimos!» sale la primera vez y tras una búsqueda de más de 10 s, no en cada recuperación. La pantalla no se
apaga sola durante el paseo. Si la cámara no entrega imagen en 20 s, aparece «No pudimos empezar». La época actual se llama **«Hoy»**.

## Tamaños de pantalla

`PaseoScreen.Scale` mide la interfaz en dp según el lado corto: bajo 380 escala 0,9; hasta 600, 1; hasta 720, 1,15;
más, 1,3. En horizontal la placa va abajo a la izquierda, el poste a la derecha y las hojas al costado; en tabletas
las hojas van centradas. Un teléfono acostado o corto usa versiones compactas.

**Márgenes.** La app va a pantalla completa y Android a veces no informa ningún margen en un borde, así que cada lado
tiene un mínimo propio (`PaseoScreen.EdgeLeft/Right/Top/Bottom`): 18 dp a los lados y arriba, 24 dp abajo, más lo que
pida el recorte de la cámara. Toda pieza nueva se coloca contra esos valores, no contra el borde. La placa de abajo no
puede tapar más del 40 % de la pantalla (hay una prueba que lo fija).

**Esquinas redondeadas.** En Android 12 o posterior la app lee el radio de la pantalla (`PaseoScreen.DeviceCornerPixels`;
el Xiaomi 15T del equipo: 156 px = 48 dp). Ningún botón, placa ni texto debe quedar dentro de la curva: las placas
respetan los márgenes de arriba (hay una prueba) y la hoja de abajo redondea sus esquinas siguiendo el vidrio.

**Orden.** Los textos cortos se cortan en dos líneas parejas (`\n` en el texto), sin una palabra suelta; en horizontal
las opciones equivalentes van en columnas iguales y centradas.

**Movimiento.** Nada aparece ni desaparece de golpe: lo que entra sube un poco mientras se funde (0,24 s), lo que sale se
funde más rápido (0,16 s), los carteles de años llegan uno tras otro y los botones se hunden al tocarlos. Se hace con
`PaseoUiKit.SetHidden` en los elementos marcados con `PaseoUiKit.Fades` (clases «fx» de `Paseo.uss`). La vista previa y
las pruebas no animan. Si algo vuelve a mostrarse mientras se está yendo, su salida se cancela.

**Fluidez.** La app pide 30 FPS al observar y hasta 60 al tocar, cambiar de época o seguir el tren de cerca.
`PaseoFrameRate` vuelve a 30 si Android avisa de calor o ahorro de batería, o si el teléfono no sostiene el ritmo.
Las animaciones de interfaz avisan con `PaseoUiKit.Moved()`. Las de `SetHidden` y `Enter` ya lo hacen.

**Cajas.** Las cajas amarillas son una herramienta del equipo (vista «Equipo», en DEV). El visitante no las ve nunca, ni
siquiera mientras carga el modelo de un edificio: en «Hoy» no se dibuja nada sobre el edificio real.

**Guía del tren (solo 1950).** Dentro de la zona de observación, si el punto queda fuera de la imagen,
se muestra una flecha amarilla fina, sin fondo, que se mece 3 px. Al entrar el punto en la imagen, aparece un círculo
delgado con «Apunta aquí para llamar al tren» y luego «Mantén así…». Es solo para el primer paso: después el tren
vuelve solo y, si viene fuera de cuadro, la misma flecha avisa por dónde los primeros 7 s. Las etiquetas de edificios
se ocultan mientras la guía está activa o el tren pasa.

**Nombres que flotan.** En el plano de «Dónde mirar» ningún nombre puede caer sobre un edificio ni sobre otro nombre
(`PaseoPlan.Arrange`), y los nombres sobre la cámara se apartan entre sí (`PaseoCameraView.Separate`); hay pruebas.

Para verlo sin teléfono: menú `AncoRA/Paseo/Vista previa de la interfaz (PNG)` (`PaseoUiPreview.RenderAll`), que
escribe las pantallas en `Logs/ui-preview/` para un teléfono (con sus esquinas pintadas en negro), uno chico y una
tableta, en vertical y horizontal.

## Modo equipo (solo DEV)

Una marca «DEV» arriba a la izquierda. **Cinco toques seguidos** abren el panel: estado, vista Visitante/Equipo,
volver a localizar, grabar y compartir, calibrar cajas, oclusión, pruebas sin salir y diagnóstico. En NORMAL no se
crea nada de esto. Las cajas de los edificios solo se dibujan en DEV.

## Ficha del edificio

Con un edificio ubicado, «Historia» (letrero crema junto a la placa azul, 82 px de ancho) abre una hoja (`PaseoSheetView`) con foto,
nombre, «Construido en …», descripción y «Volver a la cámara». Datos en `edificio.json`:

- `descripcion` (obligatoria para que aparezca el botón),
- `construido` (opcional, texto, p. ej. `"1958"`),
- `foto` (opcional, nombre de un archivo en la carpeta del edificio).

`Prepare` los pasa a `PaseoMapContent`. Sin `descripcion` no hay botón (regla 5 de `AGENTS.md`: nada vacío ni de
ejemplo en NORMAL).

**Textos del 24-dic.** Los cuatro edificios tienen descripción, solo texto: no hay fotos. No se encontró historia propia
de cada edificio ni su año de construcción, así que los textos cuentan la historia de la sede y del puerto, sin
atribuírsela al edificio. **Pendiente:** que el equipo o la UCN los revise. Fuentes:

- [UCN, aniversario de la sede Coquimbo (21-mar-2019)](https://www.noticias.ucn.cl/destacado/sede-coquimbo-celebro-por-primera-vez-su-aniversario/):
  1968, 1972, 1975, 1976, 1981, 1984, 1986 y 1990 (Ciencias Básicas, Teología y EIC).
- [Memoria Chilena, calle Aldunate hacia 1950](https://www.memoriachilena.gob.cl/602/w3-article-70341.html): la vía férrea (X1).

## Logo e ícono

El ancla en crema (la forma está en `anchor_shapes` de `Tools/GenerarEnlozado.py`), dentro de un filete redondo,
sobre azul enlozado. El ícono de Android es adaptativo (fondo y frente en `Assets/AncoRA/Paseo/_Icono/`);
`PaseoIcon.Apply` los asigna y la compilación lo llama sola. En la app se usa `_Ui/Enlozado/ancla.png`, que se tiñe
del color que toque.

El logo de la UCN aparece en el inicio. **Pendiente:** confirmar con la universidad su uso.
