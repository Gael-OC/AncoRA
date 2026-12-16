# Ajustar y exportar cajas desde Android

1. Localiza el campus en vivo y abre **Prueba → Calibrar cajas**. Elige el edificio. La app muestra el contorno en **Actualidad** y pausa las correcciones de localización mientras ajustas. ARCore sigue tu movimiento.
2. Usa **Mover**, **Tamaño** o **Giro**. Los controles de movimiento siguen la dirección desde la que estás mirando. El ancho, alto y fondo corresponden a los ejes de la caja. Los pasos de movimiento y tamaño son 5 cm, 25 cm o 1 m. El giro se ajusta de 1° o 5°. **Ver caja** recoge el panel para que revises el borde superior y la base.
3. Escribe **Desde dónde**, por ejemplo «rampa norte de Teología, mirando la esquina exterior». Pulsa **Guardar vista con fotos**. La caja guardada queda aplicada en este teléfono. **Deshacer cambios** recupera el último ajuste guardado, y **Usar caja original** prepara un cambio al volumen de fábrica que se puede guardar como otra muestra. Al cerrar el panel se descarta el borrador que aún no se guardó.
4. Camina a otra posición, revisa la misma caja y guarda una segunda vista con otra nota. Puedes conservar muestras con ajustes diferentes. Se usa la última caja guardada de ese edificio en el paseo y se conservan todas sus vistas para la revisión.
5. Cierra el ajuste y pulsa **Prueba → Exportar calibración**. Android abre el menú para compartir un solo ZIP. El envío se hace desde la app que tú elijas. [Compartir archivos mediante FileProvider](https://developer.android.com/reference/androidx/core/content/FileProvider)

Cada vista contiene la caja inicial, la anterior y la ajustada, la nota del lugar, la foto monocroma de cámara sincronizada con los intrínsecos y la pose, y una captura de pantalla con la caja. También quedan la pose usada para renderizar y la matriz del campus. **Guardar vista** requiere seguimiento en vivo. El ZIP incluye además `cajas.json` con los últimos ajustes. Para comparar distintas propuestas, usa las muestras individuales y revisa su foto y su nota.

## Revisar las muestras en el Mac

```sh
python Tools/LocalizacionOffline/comparar_ajustes.py /ruta/AncoRA-Calibracion.zip \
  --output Tools/LocalizacionOffline/salida/revision-ajustes --reference original
```

La herramienta reproyecta la caja anterior y la ajustada sobre la misma foto de cámara. `--reference anterior` compara contra el último ajuste que existía cuando se guardó cada muestra. Los resultados incluyen el cambio de posición, dimensiones y giro. La captura de pantalla sirve como referencia visual de lo que vio el usuario. Una vez revisado el archivo `cajas.json`, se puede usar con `preparar.py proyecto --boxes` para incorporar los valores seleccionados a otro APK.

Las notas y fotos quedan en el teléfono hasta que se comparte el ZIP. Los ajustes se asocian al registro y a las cajas base de esa compilación para evitar aplicar automáticamente medidas de una geometría diferente.
