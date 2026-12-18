#!/usr/bin/env python3
"""Draws the Fondeo pieces of the interface (Docs/DISENO-INTERFAZ.md, «Fondeo»): the brass anchor (the 5E logo anchor),
one chain link and (Tools/CartaCoquimbo.py) the Coquimbo chart of the welcome. Writes the SVG sources to
Assets/AncoRA/Paseo/_Ui/Marca/Vectores and the PNGs the app uses to Assets/AncoRA/Paseo/_Ui/Marca.
Needs rsvg-convert (librsvg) and ImageMagick (magick). Run from the repository root: python3 Tools/GenerarFondeo.py"""
import os
import subprocess

import CartaCoquimbo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARCA = os.path.join(ROOT, 'Assets', 'AncoRA', 'Paseo', '_Ui', 'Marca')
VECT = os.path.join(MARCA, 'Vectores')


def stops(*s):
    return ''.join('<stop offset="%s" stop-color="%s"/>' % x for x in s)


def grad(gid, x1, y1, x2, y2, s, extra=''):
    return '<linearGradient id="%s" gradientUnits="userSpaceOnUse" x1="%s" y1="%s" x2="%s" y2="%s"%s>%s</linearGradient>' % (gid, x1, y1, x2, y2, extra, s)


BRASS_X = stops(('0', '#3A2A08'), ('.22', '#9A7426'), ('.42', '#F1DE9C'), ('.58', '#C79A3A'), ('1', '#4A3510'))
BRASS_Y = stops(('0', '#F1DE9C'), ('.4', '#C79A3A'), ('1', '#4A3510'))
BRASS_D = stops(('0', '#4A3510'), ('.3', '#B38A32'), ('.5', '#F1DE9C'), ('.7', '#B38A32'), ('1', '#3A2A08'))

# The 5E logo anchor (Docs/DISENO-INTERFAZ.md, «Logo»), scaled 2.4x and drawn in brass. The box leaves room for the
# baked shadow (UI Toolkit draws no shadows). Ring top at y = 11 of 166; stock at y = 57.
ANCHOR = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="-12 -6 144 166" width="%d" height="%d"><defs>
%s%s%s%s
<filter id="sh" x="-30%%" y="-30%%" width="160%%" height="160%%"><feDropShadow dx="0" dy="3" stdDeviation="3" flood-color="#000" flood-opacity=".5"/></filter>
</defs><g filter="url(#sh)">
<g fill="none" stroke="#24190A" stroke-linecap="round" stroke-linejoin="round" stroke-width="17">
<circle cx="60" cy="23" r="12" stroke-width="12"/><path d="M60 36 V134"/><path d="M34 57 H86"/>
<path d="M14.4 90.4 A45.6 45.6 0 0 0 105.6 90.4"/><path d="M4.8 100 L14.4 90.4 L24 100"/><path d="M96 100 L105.6 90.4 L115.2 100"/></g>
<circle cx="60" cy="23" r="12" fill="none" stroke="url(#r)" stroke-width="8"/>
<path d="M60 36 V134" stroke="url(#x)" stroke-width="13" stroke-linecap="round"/>
<path d="M57.4 41 V128" stroke="#FFF4CC" stroke-width="1.6" stroke-linecap="round" opacity=".8"/><path d="M62.8 41 V128" stroke="#1A1206" stroke-width="1.2" opacity=".45"/>
<path d="M34 57 H86" stroke="url(#y)" stroke-width="13" stroke-linecap="round"/>
<path d="M14.4 90.4 A45.6 45.6 0 0 0 105.6 90.4" fill="none" stroke="url(#d)" stroke-width="13" stroke-linecap="round"/>
<g fill="none" stroke="url(#d)" stroke-width="13" stroke-linecap="round" stroke-linejoin="round"><path d="M4.8 100 L14.4 90.4 L24 100"/><path d="M96 100 L105.6 90.4 L115.2 100"/></g>
<circle cx="60" cy="57" r="5" fill="#24190A" opacity=".35"/>
<path d="M38 60.6 H82" stroke="#1A1206" stroke-width="1.2" stroke-linecap="round" opacity=".45"/>
<g fill="none" stroke="#FFF4CC" stroke-linecap="round" opacity=".8"><path d="M38 53.6 H82" stroke-width="1.4"/><path d="M51 15 Q55 12 61 12.5" stroke-width="1.6"/><path d="M19 99 A41 41 0 0 0 40 125" stroke-width="1.4"/></g>
</g></svg>
'''

# One link of the chain, seen face on, with the next link edge on under it: repeat it downwards every 44 units.
LINK = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 44" width="%d" height="%d"><defs>
%s%s
</defs>
<rect x="7.2" y="21" width="5.6" height="24" rx="2.8" fill="#0B1116"/><rect x="8" y="22" width="4" height="22" rx="2" fill="url(#ss)"/>
<rect x="3.5" y="1.5" width="13" height="22" rx="6.5" fill="none" stroke="#0B1116" stroke-width="5.2"/>
<rect x="3.5" y="1.5" width="13" height="22" rx="6.5" fill="none" stroke="url(#st)" stroke-width="3.2"/>
<path d="M6 8 Q6 3.5 10 3.5" fill="none" stroke="#fff" stroke-width="1" opacity=".7" stroke-linecap="round"/>
</svg>
'''


def write(name, text):
    path = os.path.join(VECT, name)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)
    return path


def png(svg, out, width):
    subprocess.run(['rsvg-convert', '-w', str(width), svg, '-o', os.path.join(MARCA, out)], check=True)


def main():
    a = ANCHOR % (144, 166, grad('x', 52, 0, 68, 0, BRASS_X), grad('y', 0, 50, 0, 64, BRASS_Y),
                  grad('d', 0, 60, 30, 130, BRASS_D, ' spreadMethod="reflect"'), grad('r', 46, 8, 74, 36, BRASS_D))
    png(write('ancla-bronce.svg', a), 'ancla-bronce.png', 576)
    st = grad('st', 3, 0, 17, 0, stops(('0', '#141C22'), ('.3', '#6F8594'), ('.48', '#DCE5EA'), ('.66', '#62798A'), ('1', '#10181E')))
    ss = grad('ss', 7, 0, 13, 0, stops(('0', '#141C22'), ('.45', '#B9C7D0'), ('1', '#141C22')))
    png(write('eslabon.svg', LINK % (20, 44, st, ss)), 'eslabon.png', 80)
    # The Coquimbo peninsula of the welcome, as a simple nautical chart.
    CartaCoquimbo.main()
    print('Listo: ancla-bronce.png, eslabon.png')


if __name__ == '__main__':
    main()
