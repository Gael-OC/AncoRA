# Diseño de la interfaz y logo (14-dic-2026)

Decisiones del usuario sobre cómo se ve la app. Rigen para toda pantalla nueva o cambio de interfaz. Los mockups
están en un lienzo privado de Claude Design del usuario («AncoRA Paseo — interfaz más recta» y «AncoRA — ideas de
logo»); lo que importa está escrito aquí.

## Público: personas mayores y adultos

La app la usan visitantes del campus, muchos mayores. En las pantallas del público (perfil NORMAL):

- **Un mensaje a la vez.** La tarjeta de abajo dice qué hacer. El aviso de estado de arriba se esconde mientras hay
  tarjeta, salvo que sea un error (los errores nunca se esconden, ver `AGENTS.md` regla 6). Con el perfil DEV el
  aviso se ve siempre.
- **Letra grande:** texto mínimo 19 px, títulos de tarjeta 24–26 px, título de bienvenida 44 px.
- **Botones grandes:** 56–64 px de alto; botones de año de 60 px; «?» de 56×56.
- **Nada técnico:** GPS, mapas, imágenes, resolución, confianza, «Parque» y demás herramientas solo en DEV.
- Textos cortos y directos. Bienvenida con dos pasos: «Apunta la cámara a un edificio.» y «Mira cómo era antes.».

## Estilo: menos redondeado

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
- **Pendiente:** el ícono del lanzador de Android sigue siendo el de antes.
