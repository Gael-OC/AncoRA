# Fachadas por época en Campus Guayacán

Son interpretaciones para DEV. Las referencias guían materiales y proporciones de vanos. No documentan el aspecto exacto de estos tres edificios en esas fechas. Las fotos no se incluyen en la aplicación.

| Época | Decisiones de diseño | Referencias visuales |
| --- | --- | --- |
| 1950 | Se conservan los balcones, toldos y molduras de las fachadas anteriores. Se añaden persianas a distintas alturas. | [Calle Aldunate en Coquimbo, Memoria Chilena](https://www.memoriachilena.gob.cl/602/w3-article-70341.html) |
| 1980 | Ciencias Básicas y X1 combinan pilares, antepechos de ladrillo y ventanas divididas. Teología lleva estuco claro, carpintería rojiza y corredor con tornapuntas. | [Municipalidad de La Serena en 1980](https://www.enterreno.com/moments/municipalidad-de-la-serena-1980-8429?page=1) y [campus San Joaquín, Archivo UC](https://archivouc.uc.cl/handle/123456789/14464) |
| 2000 | Accesos con marquesinas suspendidas, aluminio, paños de vidrio y parasoles. Teología combina ladrillo y celosías verticales de madera. | [Escuela de Medicina UC](https://www.archilovers.com/projects/172939/uc-medical-school.html) y [detalle de fachada de ladrillo](https://www.architectmagazine.com/project-gallery/universidad-catolica-de-chile-medical-school_o). La [biblioteca de Guayacán](https://www.ucn.cl/comunicaciones-ucn/noticias/biblioteca-del-campus-guayacan-ucn-habilita-servicio-de-prestamo-y-devolucion-de-libros/) aporta una referencia local posterior. |

## Alcance y validación

- En Play o DEV, `PaseoMapContent` genera cada fachada al mostrar por primera vez el modelo de esa época. Cada una conserva su malla y material para las transiciones. La escala incluye el margen de la caja. Las galerías y marquesinas sobresalen hasta 1,53 m del muro. No se modifican los mapas, la pose ni el tamaño calibrado.
- «Hoy» muestra la cámara. EIC sigue oculto y sin modelo asignado en `edificio.json`. La captura dedicada y NORMAL excluyen este reemplazo.
- Para comprobar la geometría, ejecutar `PaseoTrainPassTests.StreetFrontsFitTheCalibratedHeightsAndUse16BitIndices` en EditMode. En Play y después en Android DEV, recorrer 1950 → 1980 → 2000 → Hoy y volver en sentido inverso. Revisar la base, las esquinas, la continuidad del revelado, el paso del tren, la separación del peatón y la legibilidad de los parasoles a distancia. Repetir tras recuperar la localización.
- Pendientes de validación en Unity y en terreno la iluminación, las transiciones, el rendimiento y el ajuste de los salientes al paseo. La incorporación a NORMAL requiere además verificar el contenido histórico.
