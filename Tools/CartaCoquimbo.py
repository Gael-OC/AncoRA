#!/usr/bin/env python3
"""The Coquimbo peninsula of the welcome as a simple nautical chart (Docs/DISENO-INTERFAZ.md, «Fondeo»): the coast, the
land filled softly, the two hilltops and three depth lines in the sea. Made from Tools/Marca/coquimbo-curvas.webp (the
team's level curves of Coquimbo): the height of each area between curves is the number of curves crossed from the sea;
that height map is smoothed and only a few clean lines are drawn from it, so the noisy curves of the original do not show.
Writes Marca/Vectores/carta-coquimbo-*.svg and Marca/carta-coquimbo-{vertical,horizontal}.png.
Needs numpy, scipy, scikit-image, Pillow and rsvg-convert. Called by Tools/GenerarFondeo.py."""
import os
import subprocess
from collections import deque

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from skimage import measure

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, 'Tools', 'Marca', 'coquimbo-curvas.webp')
MARCA = os.path.join(ROOT, 'Assets', 'AncoRA', 'Paseo', '_Ui', 'Marca')
VECT = os.path.join(MARCA, 'Vectores')

# Crops of the source (x, y, width, height) and the PNG size for each layout. Vertical: a band across the top of the
# welcome behind the anchor (390 x 350 points, drawn at 2x), faded at the top and the bottom so it never reaches the
# title. Horizontal: the left column (440 x 390 points) behind the anchor, faded towards the text.
LAYOUTS = {
    'vertical': ((700, 0, 1250, 1109), (780, 700), 'both'),
    'horizontal': ((700, 0, 1250, 1109), (880, 780), 'right'),
}


def heights(path):
    """Per pixel: how many curves lie between it and the sea (0 = sea)."""
    img = np.asarray(Image.open(path).convert('L')).astype(np.float32)
    lines = ndi.binary_dilation(img < 215, iterations=1)
    lab, n = ndi.label(~lines)
    # Regions on both sides of a thin line are neighbours: they meet within a 9-pixel window.
    mx = ndi.maximum_filter(lab, size=9)
    mn = ndi.minimum_filter(np.where(lab == 0, n + 1, lab), size=9)
    adj = {}
    for a, b in ((lab, mx), (lab, mn), (mx, mn)):
        m = (a != b) & (a > 0) & (b > 0) & (a <= n) & (b <= n)
        for x, y in np.unique(np.stack([a[m], b[m]], 1), axis=0):
            adj.setdefault(int(x), set()).add(int(y))
            adj.setdefault(int(y), set()).add(int(x))
    level = np.full(n + 1, -1)
    h, w = lab.shape
    for y, x in ((5, 5), (5, w - 5), (h - 5, 5)):  # the sea touches these corners
        if lab[y, x] > 0:
            level[lab[y, x]] = 0
    queue = deque(i for i in range(n + 1) if level[i] == 0)
    while queue:
        r = queue.popleft()
        for o in adj.get(r, ()):
            if level[o] < 0:
                level[o] = level[r] + 1
                queue.append(o)
    level[level < 0] = 0
    field = level[lab].astype(np.float32)
    idx = ndi.distance_transform_edt(lab == 0, return_distances=False, return_indices=True)
    return field[idx[0], idx[1]]


def chaikin(p, rounds=2):
    for _ in range(rounds):
        q = p[:-1] * 0.75 + p[1:] * 0.25
        r = p[:-1] * 0.25 + p[1:] * 0.75
        p = np.empty((len(q) * 2, 2))
        p[0::2] = q
        p[1::2] = r
    return p


def d_of(c, close):
    return 'M' + ' L'.join('%.1f %.1f' % (x, y) for y, x in c) + (' Z' if close else '')


def lines(field, level, min_length, tolerance):
    out = []
    for c in measure.find_contours(field, level):
        seg = np.diff(c, axis=0)
        if np.hypot(seg[:, 0], seg[:, 1]).sum() < min_length:
            continue
        c = measure.approximate_polygon(c, tolerance)
        if len(c) < 3:
            continue
        closed = np.allclose(c[0], c[-1], atol=3)
        out.append(d_of(chaikin(c), closed))
    return out


def land_fill(land):
    h, w = land.shape
    pad = ndi.gaussian_filter(np.pad(land.astype(float), 1), 2)
    out = []
    for c in measure.find_contours(pad, 0.5):
        if len(c) < 40:
            continue
        c = chaikin(measure.approximate_polygon(c, 1.4)) - 1
        c[:, 0] = np.clip(c[:, 0], 0, h)
        c[:, 1] = np.clip(c[:, 1], 0, w)
        # A shape cut by the right and bottom edges closes through that corner, not across the land.
        a, b = c[-1], c[0]
        if (a[1] > w - 4 and b[0] > h - 4) or (b[1] > w - 4 and a[0] > h - 4):
            c = np.vstack([c, [[h, w]]])
        out.append(d_of(c, True))
    return out


def chart():
    field = ndi.gaussian_filter(heights(SOURCE), 9)
    land = ndi.binary_opening(field > 0.5, iterations=3)
    sea = ndi.gaussian_filter(ndi.distance_transform_edt(~land), 4)
    return {
        'fill': land_fill(land),
        'coast': lines(field, 0.5, 150, 1.6),
        'hills': lines(field, 4.5, 220, 1.8),
        'depths': [lines(sea, d, 400, 2.0) for d in (28, 64, 112)],
        'size': field.shape,
    }


def svg(c, crop, size, fade):
    x, y, w, h = crop
    paths = lambda ds, attrs: ''.join('<path d="%s" %s/>' % (d, attrs) for d in ds)
    # The edge of the picture that falls inside the screen fades out, so the lines do not stop on a hard edge.
    g = ('x1="0" y1="0" x2="0" y2="1"' if fade in ('top', 'both') else 'x1="1" y1="0" x2="0" y2="0"')
    stops = ('<stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".22" stop-color="#fff" stop-opacity="1"/>'
             '<stop offset=".62" stop-color="#fff" stop-opacity="1"/><stop offset="1" stop-color="#fff" stop-opacity="0"/>'
             if fade == 'both' else
             '<stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".28" stop-color="#fff" stop-opacity="1"/>')
    # The app blends in linear colour: a pale colour at low opacity comes out much lighter and greyer than in the PNG. So the
    # land is a lighter blue (not white) and the lines stay faint.
    line = 'fill="none" stroke="#CFE2EF" stroke-width="%s" stroke-opacity="%s"'
    body = (
        '<path d="%s" fill="#1A5680" fill-opacity="0.55"/>' % ' '.join(c['fill'])
        + paths(c['depths'][2], line % (2.2, 0.06) + ' stroke-dasharray="3 10" stroke-linecap="round"')
        + paths(c['depths'][1], line % (2.2, 0.09) + ' stroke-dasharray="12 9"')
        + paths(c['depths'][0], line % (2.2, 0.13))
        + paths(c['hills'], line % (2.2, 0.12))
        + paths(c['coast'], line % (3.2, 0.32) + ' stroke-linejoin="round"'))
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="%d %d %d %d" width="%d" height="%d">'
            '<defs><linearGradient id="f" gradientUnits="objectBoundingBox" %s>%s'
            '</linearGradient><mask id="m" maskContentUnits="userSpaceOnUse"><rect x="%d" y="%d" width="%d" height="%d" fill="url(#f)"/></mask></defs>'
            '<g mask="url(#m)">%s</g></svg>') % (x, y, w, h, size[0], size[1], g, stops, x, y, w, h, body)


def main():
    c = chart()
    os.makedirs(VECT, exist_ok=True)
    for side, (crop, size, fade) in LAYOUTS.items():
        source = os.path.join(VECT, 'carta-coquimbo-%s.svg' % side)
        with open(source, 'w', encoding='utf-8') as f:
            f.write(svg(c, crop, size, fade))
        subprocess.run(['rsvg-convert', '-w', str(size[0]), '-h', str(size[1]), source, '-o',
                        os.path.join(MARCA, 'carta-coquimbo-%s.png' % side)], check=True)
    print('Listo: carta-coquimbo-vertical.png, carta-coquimbo-horizontal.png')


if __name__ == '__main__':
    main()
