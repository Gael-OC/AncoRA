# Reglas para agentes

AncoRA es una app Android de realidad aumentada hecha en Unity. Lee [README.md](README.md) y, según la tarea,
[ARQUITECTURA](Docs/ARQUITECTURA.md), [MAPAS](Docs/MAPAS.md), [DESARROLLO](Docs/DESARROLLO.md) o [PENDIENTES](Docs/PENDIENTES.md).
Ante una diferencia, manda el código: corrige el documento.

- **Idioma:** textos de pantalla, registros y documentos en español. Comentarios del código en inglés y solo si hacen falta.
- **DEV y NORMAL:** toda herramienta técnica o función a medias queda en DEV, con `PaseoDebug.Enabled`.
- **Interfaz:** respeta las [reglas](Docs/DESARROLLO.md#interfaz). El público es mayor.
- **Escena:** sale de `edificio.json` y de las cajas. No la corrijas a mano; cambia los datos o `PaseoSetup`.
- **Cajas:** `cajas-calibradas.json` y `cajas.json` deben quedar iguales. No cambies mapas ni posiciones medidas para arreglar algo visual.
- **Unity:** una sola instancia, con el Editor cerrado. Mueve y borra cada archivo de `Assets/` junto con su `.meta`.
- **Pruebas:** sin filtro y con gráficos ([comando](Docs/DESARROLLO.md#antes-de-entregar-un-cambio)). Revisa `git diff` después de compilar.
- **No digas que algo está alineado o funciona en terreno sin haberlo medido.** Distingue computador, teléfono y sin probar.
- **Repositorio público:** nada de claves, datos de acceso, correos ni fotos con personas.
- **Teléfono:** no instales, desinstales ni borres datos sin permiso.
- **Git:** no reescribas el historial. No hagas push ni borres releases o tags sin permiso.
