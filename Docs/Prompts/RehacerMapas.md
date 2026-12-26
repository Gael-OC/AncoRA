Refuerza los mapas de localización de AncoRA con las fotos nuevas. Ya hay GPU en el servidor.

**No rehagas el mapa desde cero.** Usa como base el modelo SIFT de noviembre, registra las fotos nuevas encima y regenera solo los paquetes de la app. No repitas el emparejado completo ni la nube densa.

**Antes de empezar**
- Lee `AGENTS.md`, `CLAUDE.md` y `Docs/CampusOffline-Android.md` (sobre todo «Reconocimiento y refuerzo» y «Prueba con sol de tarde»).
- Trabaja sobre la rama `codex/anclaje-y-nivelado`. Puede tener cambios sin commit: no los pierdas ni los reviertas.
- Avísame cómo vas durante el trabajo y dime al principio cuánto crees que tardará.

**El problema**
El mapa de la app sale solo de fotos del 11 de noviembre entre las 12:10 y las 13:06. A otra hora casi no reconoce: el 22 de diciembre a las 16:30 reconoció el 7 % de las fotos. También cuesta Ciencias Básicas, y la EIC es el edificio peor cubierto en las fotos nuevas. Quiero que reconozca bien a cualquier hora, sin más ubicaciones equivocadas.

**Fotos**
- `~/Downloads/Ancora 22-12` (tarde, con dos recorridos de la app).
- `~/Downloads/fotos probar ancora`.
- Las nuevas de la mañana: `[CARPETA DE LAS FOTOS NUEVAS]`.
- Usa los originales, no las copias reducidas.

**Servidor (`servidor-ucn`)**
- `~/ancora-mapa-campus-2026-11-13`: paquete original. No lo modifiques.
- `~/ancora-refuerzo-2026-12-22`: 1076 fotos anteriores ya registradas, modelo SIFT y scripts en `codigo/` (`registrar.py`, `triangular.py`, `reforzar.py`, `evaluar.py`) y `dia22/diag22.py`.
- Máximo 16 núcleos (`registrar.py` tiene 48/56 hilos fijos: cámbialo). No intentes saltarte el límite.
- Revisa `nvidia-smi` y usa solo la GPU que me asignaron. Antes hubo problemas de dependencias: crea un entorno aparte, no toques el existente, y comprueba que de verdad esté usando la GPU.

**Qué hacer**
1. Registra todas las fotos nuevas en el mismo marco de coordenadas del mapa actual, para que las cajas sigan valiendo. Regenera los pares de imágenes.
2. Construye los paquetes con fotos de todas las horas (puntos nuevos, descriptores y también el índice de vistas). Puedes probar otras formas (mapa denso, otro emparejador) si la GPU lo permite.
3. Mide antes y después, separando fotos de prueba que no hayan entrado al mapa: bien ubicadas (≤ 1 m) y mal ubicadas (> 1 m), por edificio y por hora. Reproduce también los recorridos grabados.
4. Mide cuánto pesan los paquetes y cuánto tarda cada intento. El teléfono ya se calienta: un mapa mejor no puede costar mucho más.
5. Ponlo en la app solo si mejora claramente y no aumentan las ubicaciones malas. Si no mejora, dime por qué.
6. Si lo incorporas: nivela con la vertical real, revisa las cajas sobre fotos de cada edificio, corre pruebas → Prepare → Validate → compila el APK DEV. Pídeme permiso antes de instalarlo. No hagas commit si no te lo pido.
