# Marca de la interfaz (17-dic-2026)

- `Vectores/` — fuentes SVG: `topo-claro.svg` / `topo-oscuro.svg` (curvas de nivel vectorizadas de una imagen del equipo) y
  `ucn-app.svg` / `ucn-blanco.svg` / `ucn-color.svg` (logo de la UCN vectorizado desde el PNG oficial que entregó el usuario).
  Unity no importa SVG sin el paquete Vector Graphics: la app usa los PNG.
- `topo-vertical.png` (780×880) y `topo-horizontal.png` (820×780) — fondo de la bienvenida, líneas azules `#0062CC` con
  opacidad que baja hacia afuera de la cumbre y desvanecido en el borde que toca el contenido (abajo / a la derecha).
- `ucn-app.png` (azul de la app), `ucn-blanco.png` (para fondos azules), `ucn-color.png` (colores oficiales) — 256×256 con alfa.
- **Pendiente:** confirmar con la UCN que se puede usar el logo recoloreado (azul/blanco). Si no, usar `ucn-color.png`.
- Los PNG salen de los SVG/trazados con un script local (no está en el repo); si hay que rehacerlos, pedirlos a quien los generó
  o redibujar desde los SVG.

## Fondeo (18-dic-2026)

`ancla-bronce.png` (ancla del logo en bronce, sombra incluida), `eslabon.png` (un eslabón que se repite hacia abajo) y
`carta-coquimbo-vertical.png` / `carta-coquimbo-horizontal.png` (la península de Coquimbo como carta náutica simple: costa,
dos cumbres y líneas de profundidad, sacadas de `Tools/Marca/coquimbo-curvas.webp`) salen de `python3 Tools/GenerarFondeo.py`
(necesita numpy, scipy, scikit-image y Pillow); sus SVG fuente quedan en `Vectores/`. No editar los PNG a mano: cambiar el script y volver a correrlo.
