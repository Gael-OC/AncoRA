Optimiza AncoRA lo máximo posible. El celular (Xiaomi 15T) se vuelve un horno y la app se pone lenta.

**Antes de empezar**
- Lee `AGENTS.md`, `CLAUDE.md`, `Docs/CampusOffline-Android.md` y `Docs/DISENO-INTERFAZ.md`.
- Trabaja sobre la rama `codex/anclaje-y-nivelado` sin perder los cambios que tenga sin commit. Trae antes lo nuevo de `main`.
- Avísame cómo vas. No instales ni abras la app sin permiso. No hagas commit si no te lo pido.

**Primero mide**
No adivines qué calienta. Con el teléfono conectado, mide temperatura, estado térmico, CPU, memoria y cuadros por segundo (`adb shell dumpsys battery`, `dumpsys thermalservice`, `top -H`), partiendo frío y en las mismas condiciones. Compara apagando una cosa a la vez: modelos 3D, sol y sombras, oclusión, localización, animaciones de la interfaz y grabación de recorrido. Dame una tabla de cuánto cuesta cada una.

**Sospechas para revisar (sin confirmar)**
- `PaseoFacadeLight` pide a ARCore la estimación de luz completa y `PaseoFacadeShadow` dibuja un mapa de sombras de 1024. Los dos son solo de DEV.
- La oclusión «Cercana» viene encendida por defecto y filtra la profundidad en CPU.
- Los shaders de fachadas y edificios usan `Cull Off` (dibujan las dos caras) y el de fachadas es largo por píxel.
- La localización (XFeat y emparejamiento) corre una y otra vez, también con las cajas ya puestas. En las pruebas del 22-dic cada intento llegó a pasar de 2 a 7 segundos o más.
- El tren, el humo, el agua y las animaciones de la interfaz.
- La grabación de recorridos guarda una captura por segundo.

**Modelos 3D: solo se miran desde el paseo**
Las caras de atrás de Ciencias Básicas, EIC, X1 y Teología nunca se ven, así que no deben crearse ni dibujarse.
- Saca las posiciones del paseo de los recorridos grabados (`eventos.jsonl`: `camara_world` y `campus_world`; por ejemplo en `~/Downloads/Ancora 22-12`) y calcula qué caras de cada edificio se ven desde ahí, en todas las épocas.
- Antes de quitar nada, muéstrame un plano desde arriba con el paseo y las caras que vas a eliminar, y espera mi confirmación.
- Que sea reversible: no borres los modelos fuente. Aplica `Cull Back` solo después de comprobar que ninguna cara visible desaparezca.

**Objetivo**
Que se pueda usar 10 minutos al sol sin que el teléfono baje el rendimiento, sin que se note peor y sin reconocer peor. Propón primero los cambios ordenados por ahorro esperado; aplícalos y vuelve a medir cada uno. Si algo exige perder calidad visible (sombras, resolución, cuadros), pregúntame. Termina con pruebas → Prepare → Validate → APK DEV y la tabla antes y después.
