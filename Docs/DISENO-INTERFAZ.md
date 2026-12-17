# Diseño de la interfaz y logo (14-dic-2026)

Decisiones del usuario sobre cómo se ve la app. Rigen para toda pantalla nueva o cambio de interfaz. Los mockups
están en un lienzo privado de Claude Design del usuario («AncoRA Paseo — interfaz más recta» y «AncoRA — ideas de
logo»); lo que importa está escrito aquí.

## Rediseño v3 (aprobado por el usuario el 17-dic-2026; implementado en la rama `codex/rediseno-interfaz`, sin ver en el teléfono)

Reemplaza los radios y la disposición descritos más abajo (se conservan azul, Inter, letra ≥ 19 px, botones de 56–64 px, nada
técnico fuera de DEV, logo «5E»). Mockups en el lienzo privado de Claude Design «AncoRA Paseo — rediseño de la interfaz»
(https://claude.ai/artifact/4Wvmuv1vfZussKCufLi1CV); lo que importa está escrito aquí. Pantalla de bienvenida elegida: versión **D**
(blanco con curvas de nivel). Marca en `Assets/AncoRA/Paseo/_Ui/Marca/` (ver su `LEEME.md`).

### Forma y espacio

| Elemento | Radio |
|---|---|
| Paneles flotantes (panel inferior de la cámara, barra de años) | 20 px |
| Hojas (ficha del edificio, ayuda) | 24 px, en las cuatro esquinas |
| Botón principal («Comenzar», «Volver a la cámara», «Entendido») y botón de contorno | 14 px |
| Botones de año | 12 px |
| Etiquetas (nombre del edificio), «Ayuda», avisos, tarjetas de paso, cajas de consejo | 16 px |
| Cuadros de icono / número de paso | 12 px |
| Marcas de estado (cuadrado de 14 px junto al nombre) | 4 px |
| Esquinas del visor | 16 px |

- **Nada pegado:** los paneles flotan con 12 px a los lados y 20 px abajo en vertical; en horizontal, centrados, de 480 px de
  ancho máximo y 16 px abajo. «Ayuda» a 16 px de arriba y del borde derecho (más el área segura). Entre piezas, 8 px los años,
  10–16 px el resto. Todo dentro de `GuiSafeArea.Rect`.
- UI Toolkit no tiene sombras ni degradados: los paneles se separan de la cámara con el borde de 1 px `rgba(0,0,0,0.08)` y fondo
  blanco al 97 %.
- **Horizontal:** `PaseoUi` pone la clase `paseo--landscape` en la raíz cuando el ancho del panel supera el alto (y la quita si no).
  Los estilos horizontales cuelgan de esa clase. La app ya rota (`ProjectSettings`: ambas orientaciones permitidas).

### Cámara

- **Visor:** cuatro esquinas (46×46 px, borde de 5 px, radio exterior 16 px) sobre la cámara, sin interceptar toques. Color: blanco
  buscando (tarjeta de pista), ámbar `#FFB020` confirmando (edificio sin confirmar), verde `#35C46A` ubicado (confirmado); oculto sin
  tarjeta. Área: vertical, 12 px a los lados, 16 % arriba y 34 % abajo; horizontal, 22 % a los lados, 12 % arriba y 32 % abajo.
- **Panel inferior** (reemplaza tarjeta + selector de épocas; una sola pieza flotante):
  - *Pista* («Apunta a un edificio» / «Mueve el teléfono despacio.», o «Levanta el teléfono» / …): título 24/700, texto 19.
  - *Reconociendo* (edificio sin confirmar): marca ámbar + nombre 28/700 y el texto «Reconociendo el edificio. Mantén quieto el
    teléfono un momento.» No hay años ni botón de ficha.
  - *Ubicado* (confirmado), **compacto**: una fila con marca verde + nombre (26/700, ocupa el espacio libre) y, si hay
    descripción, el botón de contorno «Conocer ›» de 56 px de alto a la derecha; debajo, una fila de cuatro botones de año de
    60 px (hueco de 8 px). Alto total ≈ 150 px (antes ≈ 320). Se quita el texto «Toca un año para ver cómo era.». Los años
    solo se ven en este estado.
  - Año: borde de 2 px `#0062CC`, fondo blanco, texto azul 21/700; el activo, fondo azul y texto blanco.
- **Épocas pasadas:** el aviso «Recreación ilustrativa» queda fijo arriba a la izquierda (chip oscuro `rgba(20,20,22,0.82)`, texto
  blanco 19/600, 48 px de alto) mientras la época activa no sea «Hoy». El año grande de unos segundos se mantiene (72/700 en una placa
  oscura de 20 px de radio) pero ya sin la nota al pie.
- **«Ayuda»:** botón con texto «Ayuda» (20/600, azul) precedido de un «?» dentro de un círculo de 28 px; 56 px de alto.
- **Etiquetas de nombre** sobre los edificios: radio 16, padding 8/14, texto 20/600.

### Bienvenida (versión D)

- Fondo blanco. Imagen de curvas de nivel arriba (`topo-vertical.png`, 390×440 pt, borde superior; en horizontal `topo-horizontal.png`
  a la izquierda, 410×390 pt), sin interceptar toques.
- Contenido (vertical, 20 px a los lados): fila «logo 5E 56 px + AncoRA 40/700 con “RA” azul»; subtítulo «Paseo por la Escuela de
  Ingeniería» 22; dos pasos (tarjeta `#F2F2F5` de 16 px de radio, caja azul de 44 px con glifo, texto 20/600): «Apunta la cámara a un
  edificio.» y «Mira cómo era antes.»; espacio libre; «La app pedirá la cámara y la ubicación.» 19 centrado; botón «Comenzar» de 64 px
  y 14 px de radio; abajo, el logo `ucn-app.png` de 56 px + «**Universidad Católica del Norte**» / «Coquimbo» 19.
- Horizontal: dos columnas (imagen a la izquierda, contenido a la derecha con los pasos lado a lado).
- Mensajes de error de permisos (cámara denegada): el texto de la nota en rojo `#B3261E`, con la salida de siempre (volver a tocar
  Comenzar o abrir Ajustes), regla 6 de `AGENTS.md`.

### Ayuda

«?»/«Ayuda» abre una hoja propia (ya no la bienvenida): fondo oscuro `rgba(20,20,22,0.55)`, tarjeta blanca de 24 px de radio con 12 px
de margen, «Cómo usar AncoRA» 30/700, tres pasos numerados (cuadro azul de 44 px, 12 px de radio, texto 21): «Apunta la cámara a un
edificio del paseo.», «Espera a que aparezca su nombre y el cuadro se ponga verde.», «Toca un año para ver cómo era.»; caja de consejo
(`#F2F2F5`, 16 px): «**Consejo.** Funciona mejor desde la vereda, a unos 15–50 m del edificio, con el teléfono a la altura del
pecho.»; botón «Entendido» de 64 px. Horizontal: los tres pasos en fila.

### Ficha del edificio

Hoja flotante (12 px de margen, 24 px de radio): foto de 180 px con 16 px de radio, título 30/700 con marca verde, «Construido en …»,
descripción 20/1,45 y «Volver a la cámara» de 64 px. Horizontal: foto a la izquierda (260 px) y texto a la derecha. **Pendiente (no
hacer en esta entrega):** botones «Ver 1950/1980/2000» dentro de la ficha (necesitan saber qué épocas están listas por edificio).

### Ícono de la app

Ver «Logo» más abajo. Asignado por `PaseoIcon.Apply`.

## Público: personas mayores y adultos

La app la usan visitantes del campus, muchos mayores. En las pantallas del público (perfil NORMAL):

- **Un mensaje a la vez.** La tarjeta de abajo dice qué hacer. El aviso de estado de arriba se esconde mientras hay
  tarjeta, salvo que sea un error (los errores nunca se esconden, ver `AGENTS.md` regla 6). Con el perfil DEV el
  aviso se ve siempre.
- **Letra grande:** texto mínimo 19 px, títulos de tarjeta 24–26 px, título de bienvenida 44 px.
- **Botones grandes:** 56–64 px de alto; botones de año de 60 px; «?» de 56×56.
- **Nada técnico:** GPS, mapas, imágenes, resolución, confianza, «Parque» y demás herramientas solo en DEV.
- Textos cortos y directos. Bienvenida con dos pasos: «Apunta la cámara a un edificio.» y «Mira cómo era antes.».

## Estilo (valores del 14-dic; la v3 de arriba cambia los radios y la disposición)

Todo está en `Assets/AncoRA/Paseo/_Ui/Paseo.uss`.

| Elemento | Radio |
|---|---|
| Marcas pequeñas (chip, botón de época interior) | 2 px |
| Botones, avisos, etiquetas, secciones, selector de épocas | 4 px |
| Tarjeta inferior | 6 px |
| Hojas que suben desde abajo (Equipo, ficha del edificio), solo arriba | 8 px |
| Puntos de estado | cuadrados (0) |

- Color de acción: **`#0062CC`** (antes `#007AFF`, que no daba contraste suficiente con texto blanco). Activo `#004C9E`.
- Texto `#141416`, secundario `#3F3F46`–`#5E5E66`, fondos de hoja `#F2F2F5`.
- Estado: ubicado `#1E7F3C` (verde), buscando/confirmando `#C77700` (naranja), error rojo.
- Superficies claras sobre la cámara: blanco al 97 % con borde de 1 px `rgba(0,0,0,0.08)`. Sin sombras ni degradados.
- Tipografía: Inter (regular y semibold, `PaseoUiKit.ApplyFonts`).
- El estado de un edificio se muestra con un cuadrado de 12 px junto al nombre (verde ubicado, naranja confirmando),
  no con chips de texto.
- La época actual se llama **«Hoy»** en el selector (`PaseoEpochs.Label`); las claves y logs no cambian.

## Ficha del edificio

En la tarjeta de un edificio ubicado, «Conocer el edificio ›» abre una hoja (`PaseoBuildingInfoView`) con foto,
nombre, «Construido en …», descripción y «Volver a la cámara». Datos en `edificio.json`:

- `descripcion` (obligatoria para que aparezca el botón),
- `construido` (opcional, texto, p. ej. `"1958"`),
- `foto` (opcional, nombre de un archivo en la carpeta del edificio).

`Prepare` los pasa a `PaseoMapContent`. Sin `descripcion` no hay botón (regla 5 de `AGENTS.md`: nada vacío ni de
ejemplo en NORMAL). Al 14-dic ningún edificio tiene descripción: falta que el equipo escriba los textos.

## Logo: «5E», ancla en visor de cámara

Un ancla dentro de las cuatro esquinas de un visor: ancla (el nombre AncoRA) + encuadre de cámara (realidad
aumentada). Elegida por el usuario entre 12 propuestas.

Geometría en una caja de 100×100, y hacia abajo, solo trazo (sin relleno), grosor 6, puntas y uniones redondas:

- Esquinas: (12,26)→(12,12)→(26,12); (74,12)→(88,12)→(88,26); (88,74)→(88,88)→(74,88); (26,88)→(12,88)→(12,74).
- Anillo: círculo centro (50,28), radio 5.
- Caña: (50,33)→(50,74). Cepo: (39,42)→(61,42).
- Brazos: medio círculo inferior, centro (50,56), radio 19, de (69,56) a (31,56) pasando por (50,75).
- Puntas: (27,60)→(31,56)→(35,60) y (65,60)→(69,56)→(73,60).

SVG equivalente:

```svg
<svg viewBox="0 0 100 100" fill="none" stroke="#0062CC" stroke-width="6" stroke-linecap="round" stroke-linejoin="round">
  <path d="M12 26 V12 H26"/><path d="M74 12 H88 V26"/><path d="M88 74 V88 H74"/><path d="M26 88 H12 V74"/>
  <circle cx="50" cy="28" r="5"/><path d="M50 33 V74"/><path d="M39 42 H61"/>
  <path d="M31 56 A19 19 0 0 0 69 56"/><path d="M27 60 L31 56 L35 60"/><path d="M65 60 L69 56 L73 60"/>
</svg>
```

- En la app: `PaseoLogoShape` (geometría) y `PaseoLogo` (lo dibuja con `Painter2D`), arriba del título en la
  bienvenida. No usar imágenes del logo: dibujarlo desde `PaseoLogoShape` para que no pierda nitidez.
- Colores: azul `#0062CC` sobre fondo claro; blanco sobre fondo azul `#0062CC` o negro `#141416` (ícono de app).
- Nombre junto al logo: «AncoRA» en Inter 700, con «RA» en azul cuando el logo va al lado.
- **Ícono del lanzador de Android (17-dic):** el mismo logo en blanco sobre azul `#0062CC`, adaptivo (fondo + frente). Los PNG
  salen de `node Tools/GenerarIcono.js` (misma geometría que `PaseoLogoShape`) a `Assets/AncoRA/Paseo/_Icono/`;
  `AncorRA.Editor.PaseoIcon.Apply` (menú `AncoRA/Paseo/Aplicar ícono de la app`) los asigna en `ProjectSettings.asset`, y
  `BuildAndroidTo` lo llama antes de compilar. Ya asignado en el proyecto, **todavía sin compilar ni ver en un teléfono**. Para
  cambiarlo: editar `Tools/GenerarIcono.js` (colores, tamaño del logo), correrlo y `Apply` (o compilar).
