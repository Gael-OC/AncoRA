#!/usr/bin/env python3
"""Genera el PDF de marcas de suelo de AncoRA: una marca ArUco 4x4 por hoja carta (Letter).

Cada hoja lleva un cuadrado negro de LADO_MM mm con el patron ArUco (diccionario DICT_4X4_50), el numero de la marca en
grande, una flecha "arriba" y un punto que senala la esquina 0 (la que se mide con la huincha). Las marcas se detectan solas
en las fotos (cv2.aruco) y dan puntos 3D con identidad, sin hacer clic a mano.

Imprimir al 100 % ("tamano real", NO "ajustar a la pagina"), en papel mate. Comprobar con la huincha que la regla impresa
mida 10,0 cm y que el lado del cuadrado negro mida LADO_MM mm.

Uso:  python3 Tools/Marcas/generar_marcas.py [salida.pdf] [primer_id] [cantidad]
Requiere: opencv-python (o -headless), numpy, reportlab.
"""
import sys

import cv2
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

LADO_MM = 160.0          # lado del cuadrado negro (la hoja carta mide 215,9 x 279,4 mm)
DICCIONARIO = cv2.aruco.DICT_4X4_50
CELDAS = 6               # 4x4 de datos + 1 celda de borde por lado


def bits(marca_id):
    """Matriz CELDAS x CELDAS de 0/1 (1 = negro); la fila 0 es la de arriba."""
    d = cv2.aruco.getPredefinedDictionary(DICCIONARIO)
    img = cv2.aruco.generateImageMarker(d, marca_id, CELDAS, 1)
    return (img == 0).astype(int)


def pagina(c, marca_id):
    w, h = letter
    x0 = (w - LADO_MM * mm) / 2
    y_top = h - 40 * mm
    y0 = y_top - LADO_MM * mm
    celda = LADO_MM * mm / CELDAS
    m = bits(marca_id)
    # Black square first, then the white cells on top: no hairline seams between neighbouring black cells.
    c.setFillColorRGB(0, 0, 0)
    c.rect(x0, y0, LADO_MM * mm, LADO_MM * mm, stroke=0, fill=1)
    c.setFillColorRGB(1, 1, 1)
    for r in range(CELDAS):
        for k in range(CELDAS):
            if not m[r][k]:
                c.rect(x0 + k * celda, y_top - (r + 1) * celda, celda, celda, stroke=0, fill=1)
    # "ARRIBA" label far above the square (>= 1 cell of clean white around it, or the detector fails). Corner 0 is the
    # top-left corner of the black square when ARRIBA is on top.
    c.setFillColorRGB(0, 0, 0)
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(w / 2, y_top + 24 * mm, "ARRIBA  (esquina 0 = esquina superior izquierda del cuadrado negro)")
    p = c.beginPath()
    p.moveTo(w / 2, y_top + 36 * mm)
    p.lineTo(w / 2 - 3 * mm, y_top + 30 * mm)
    p.lineTo(w / 2 + 3 * mm, y_top + 30 * mm)
    p.close()
    c.drawPath(p, stroke=0, fill=1)
    # Big id, arrow and notes below the square.
    c.setFont("Helvetica-Bold", 64)
    c.drawCentredString(w / 2, y0 - 24 * mm, f"MARCA {marca_id:02d}")
    c.setFont("Helvetica", 9)
    c.drawCentredString(w / 2, y0 - 31 * mm,
                        f"AncoRA - ArUco 4x4 id {marca_id} - lado negro {LADO_MM:.0f} mm - imprimir al 100 %")
    c.drawCentredString(w / 2, y0 - 37 * mm, "Poner con ARRIBA hacia el mismo lado que las demas marcas. Pegar los 4 bordes.")
    # 10 cm check ruler.
    rx = (w - 100 * mm) / 2
    ry = y0 - 50 * mm
    c.setLineWidth(0.8)
    c.line(rx, ry, rx + 100 * mm, ry)
    for i in range(11):
        c.line(rx + i * 10 * mm, ry, rx + i * 10 * mm, ry + (3 if i % 5 else 5) * mm)
    c.setFont("Helvetica", 8)
    c.drawCentredString(w / 2, ry - 5 * mm, "Regla de comprobacion: esta linea debe medir 10,0 cm con la huincha")
    c.showPage()


def main():
    salida = sys.argv[1] if len(sys.argv) > 1 else "marcas-ancora.pdf"
    primero = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    cantidad = int(sys.argv[3]) if len(sys.argv) > 3 else 12
    c = canvas.Canvas(salida, pagesize=letter)
    c.setTitle("AncoRA - marcas de suelo")
    for i in range(primero, primero + cantidad):
        pagina(c, i)
    c.save()
    print(f"{salida}: {cantidad} hojas, ids {primero}-{primero + cantidad - 1}")


if __name__ == "__main__":
    main()
