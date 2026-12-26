#!/usr/bin/env python3
"""Draws the images of the design «Enlozado» that the app uses: the two backgrounds of Coquimbo, the enamel plates, the
anchor, the icons and the launcher icon.

    python3 Tools/GenerarEnlozado.py [output folder]

Without a folder it rewrites Assets/AncoRA/Paseo/_Ui/Enlozado and Assets/AncoRA/Paseo/_Icono. Needs Pillow and Google
Chrome (another Chromium can be given in the CHROME variable). Everything is drawn here: no photos and no third-party
art.
"""
import math, os, random, shutil, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
TMP = Path(tempfile.mkdtemp(prefix='enlozado-'))
OUT = TMP / 'out'
OUT.mkdir()
CHROME = os.environ.get('CHROME', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
ICON_NAMES = ('icono-adaptivo-fondo.png', 'icono-adaptivo-frente.png')


# ---- drawing helpers
INK = '#1b2440'

def rect(x, y, w, h, fill, rx=0, op=None):
    o = f' opacity="{op}"' if op is not None else ''
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}"{o}/>'


def poly(pts, fill, op=None):
    o = f' opacity="{op}"' if op is not None else ''
    return f'<polygon points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}" fill="{fill}"{o}/>'


def path(d, fill='none', stroke=None, sw=1, op=None, cap='round'):
    s = f' stroke="{stroke}" stroke-width="{sw}" stroke-linecap="{cap}"' if stroke else ''
    o = f' opacity="{op}"' if op is not None else ''
    return f'<path d="{d}" fill="{fill}"{s}{o}/>'


def circle(x, y, r, fill, op=None):
    o = f' opacity="{op}"' if op is not None else ''
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{fill}"{o}/>'


def shade(x, y, w, h, op=0.2):
    return rect(x, y, w, h, INK, op=op)


def window(x, y, w, h, frame, mx=1, my=1, f=3, sill=True, glass='url(#glass)'):
    out = [shade(x - f + 3, y - f + 3, w + 2 * f, h + 2 * f, 0.16), rect(x - f, y - f, w + 2 * f, h + 2 * f, frame, 1), rect(x, y, w, h, glass)]
    out.append(poly([(x, y + h * 0.55), (x + w * 0.55, y), (x + w * 0.82, y), (x, y + h * 0.82)], '#ffffff', 0.13))
    out.append(shade(x, y, w, min(4, h * 0.12), 0.28))
    for i in range(1, mx + 1):
        out.append(rect(x + w * i / (mx + 1) - 0.9, y, 1.8, h, frame))
    for i in range(1, my + 1):
        out.append(rect(x, y + h * i / (my + 1) - 0.9, w, 1.8, frame))
    if sill:
        out.append(rect(x - f - 2, y + h + f, w + 2 * f + 4, 3.5, frame, 1))
        out.append(shade(x - f, y + h + f + 3.5, w + 2 * f, 3, 0.22))
    return ''.join(out)


def cloud(x, y, s, op=0.92):
    d = (f'M{x} {y}h{100*s}a{13*s} {13*s} 0 0 0 {-6*s} {-25*s}a{19*s} {19*s} 0 0 0 {-31*s} {-9*s}'
         f'a{24*s} {24*s} 0 0 0 {-43*s} {8*s}a{15*s} {15*s} 0 0 0 {-20*s} {26*s}Z')
    return path(d, '#ffffff', op=op) + path(f'M{x+4*s} {y}h{92*s}a{8*s} {8*s} 0 0 1 {-8*s} {4*s}h{-76*s}a{8*s} {8*s} 0 0 1 {-8*s} {-4*s}Z', '#dbe7f0', op=op)


# ---- the bay, the hill with its cross and the port houses
PAL = {
    'dia': dict(sky=('#3f86cc', '#8fc0e6', '#e4eee6'), range='#a9bfcd', hill='#d9b98a', hill2='#c59a6c', sea=('#2f84ab', '#155376'), foam='#bfe3ee',
                walls=['#f6f0e2', '#d9603f', '#3f8f94', '#ecb53e', '#b5463c', '#f6f0e2', '#649a63', '#7fa9c9', '#e98f62'],
                roofs=['#8c4535', '#57636d', '#9b948a'], win='#2f4a5c', cross='#fbf8f0', haze=None, lit=0),
    'tarde': dict(sky=('#35386f', '#c65f78', '#ffc46c'), range='#9a5f7c', hill='#8a4f63', hill2='#6c3b56', sea=('#b45a6c', '#2b2455'), foam='#ffd48a',
                  walls=['#f3cfa8', '#d0604a', '#5d6f8d', '#e9a94c', '#9c3d4a', '#f0c4a0', '#7a7a6b', '#8d86a8', '#e58362'],
                  roofs=['#5c2c3c', '#453f5c', '#7c5a5e'], win='#3b2a45', cross='#ffe9c9', haze='#ff9a5c', lit=0.22),
    'noche': dict(sky=('#070f28', '#122450', '#2d4f86'), range='#1b2f5c', hill='#1a2a4e', hill2='#142142', sea=('#152c56', '#050b1d'), foam='#8fb4e8',
                  walls=['#3a4a75', '#48385e', '#27506a', '#5a4d55', '#492c48', '#38486f', '#2e5357', '#33528a', '#5c3f52'],
                  roofs=['#1d2440', '#222c48', '#2a2f4a'], win='#162142', cross='#fff6d8', haze=None, lit=0.55),
}


def little_house(x, y, w, h, c, roof, p, rng, detail):
    out = [rect(x, y - h, w, h, c), rect(x + w * 0.74, y - h, w * 0.26, h, INK, op=0.14)]
    if rng.random() < 0.7:
        out.append(poly([(x - 1.5, y - h), (x + w / 2, y - h - w * 0.32), (x + w + 1.5, y - h)], roof))
    else:
        out.append(rect(x - 1, y - h - 2.5, w + 2, 3.5, roof))
    n = 2 if w < 19 else 3
    for i in range(n):
        wx = x + w * (i + 0.5) / n - detail / 2
        lit = rng.random() < p['lit']
        out.append(rect(wx, y - h * 0.72, detail, detail * 1.35, '#ffd66b' if lit else p['win']))
    return ''.join(out)


def interp(pts, x):
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1:
            t = (x - x0) / (x1 - x0)
            t = t * t * (3 - 2 * t) * 0.35 + t * 0.65
            return y0 + (y1 - y0) * t
    return None


def smooth(pts, base):
    d = f'M{pts[0][0]} {pts[0][1]}'
    for i in range(1, len(pts)):
        x = pts[i - 1][0]
        steps = 14
        for s in range(1, steps + 1):
            px = x + (pts[i][0] - x) * s / steps
            d += f'L{px:.1f} {interp(pts, px):.1f}'
    return d + f'V{base}H{pts[0][0]}Z'


def cross(x, y, h, color, night):
    a = h * 0.085
    out = []
    if night:
        out.append(f'<circle cx="{x}" cy="{y - h * 0.68:.1f}" r="{h * 0.62:.1f}" fill="url(#glow)"/>')
    out += [poly([(x - a * 2.3, y), (x - a * 0.8, y - h * 0.2), (x + a * 0.8, y - h * 0.2), (x + a * 2.3, y)], color),
            rect(x - a / 2, y - h, a, h * 0.85, color, 1), rect(x - h * 0.29, y - h * 0.76, h * 0.58, a, color, 1),
            rect(x, y - h, a / 2, h * 0.85, INK, op=0.13)]
    return ''.join(out)


def boat(x, y, w, hull, stripe, mast, p):
    k = w / 80
    out = [path(f'M{x} {y}h{w}q{-7*k} {17*k} {-20*k} {18*k}h{-w+42*k}q{-13*k} {-3*k} {-22*k} {-18*k}Z', hull),
           path(f'M{x+1} {y+4*k}h{w-3*k}', stroke=stripe, sw=3.2 * k, cap='butt'),
           rect(x + w * 0.48, y - 19 * k, 26 * k, 19 * k, '#f4efe2' if p['lit'] < 0.5 else '#7a86ab', 2),
           rect(x + w * 0.46, y - 23 * k, 30 * k, 5 * k, stripe, 1),
           rect(x + w * 0.48 + 4 * k, y - 14 * k, 7 * k, 7 * k, '#ffd66b' if p['lit'] > 0.5 else p['win']),
           rect(x + w * 0.48 + 15 * k, y - 14 * k, 7 * k, 7 * k, p['win']),
           path(f'M{x+w*0.26} {y}v{-mast*k}M{x+w*0.26} {y-mast*k+3}L{x+4*k} {y}M{x+w*0.26} {y-mast*k+3}L{x+w*0.48} {y-21*k}', stroke='#3c332e', sw=1.3 * k)]
    for i in range(4):  # reflection
        out.append(rect(x + w * 0.1 + i * 3 * k, y + (22 + i * 7) * k, w * (0.72 - i * 0.14), 2.4 * k, hull, 1, 0.45 - i * 0.08))
    return ''.join(out)


def gull(x, y, s, color):
    return path(f'M{x-11*s} {y}q{6*s} {-7*s} {11*s} 0q{5*s} {-7*s} {11*s} 0', stroke=color, sw=2.2 * s)


def scene(o, mood):
    p = PAL[mood]
    rng = random.Random(1950)
    v = o == 'v'
    if v:
        W, H, shore = 390, 844, 668
        hill = [(-30, 686), (30, 652), (92, 594), (160, 510), (238, 464), (300, 454), (348, 476), (424, 510)]
        front = [(-30, 672), (40, 640), (104, 662), (180, 610), (262, 632), (330, 584), (424, 602)]
        rng_line = [(-30, 578), (60, 514), (118, 540), (190, 492), (250, 528), (330, 480), (424, 510)]
        cx, ch = 290, 100
    else:
        W, H, shore = 844, 390, 314
        hill = [(190, 330), (300, 298), (400, 244), (500, 178), (590, 134), (668, 124), (760, 160), (870, 188)]
        front = [(-30, 318), (80, 288), (190, 310), (300, 302), (420, 272), (540, 290), (660, 236), (760, 262), (870, 236)]
        rng_line = [(-30, 252), (90, 196), (190, 232), (300, 190), (400, 222), (520, 180), (640, 214), (760, 172), (870, 200)]
        cx, ch = 652, 96
    out = [f'<defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{p["sky"][0]}"/><stop offset="0.6" stop-color="{p["sky"][1]}"/><stop offset="1" stop-color="{p["sky"][2]}"/></linearGradient>'
           f'<linearGradient id="sea" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{p["sea"][0]}"/><stop offset="1" stop-color="{p["sea"][1]}"/></linearGradient>'
           '<radialGradient id="glow"><stop offset="0" stop-color="#ffeeb0" stop-opacity="0.55"/><stop offset="1" stop-color="#ffeeb0" stop-opacity="0"/></radialGradient></defs>',
           rect(0, 0, W, shore, 'url(#sky)')]
    if mood == 'dia':
        if v:
            out += [cloud(-18, 414, 1.15), cloud(84, 362, 0.62, 0.85), gull(100, 452, 1, '#ffffff'), gull(134, 470, 0.7, '#ffffff')]
        else:
            out += [circle(786, 54, 24, '#fff4d6'), cloud(64, 92, 0.9), cloud(388, 66, 0.6, 0.85), gull(300, 112, 1, '#ffffff'), gull(336, 128, 0.7, '#ffffff')]
    elif mood == 'tarde':
        sx, sy, r = (78, 522, 56) if v else (150, 224, 52)
        out += [circle(sx, sy, r * 1.7, '#ffd27a', 0.18), circle(sx, sy, r * 1.3, '#ffd27a', 0.25), circle(sx, sy, r, '#ffdf8f')]
        for yy, ww, xx in ([(496, 150, -20), (534, 96, 80), (356, 130, -40), (382, 84, 40)] if v else [(204, 170, 40), (240, 110, 150), (80, 160, 420), (104, 100, 500)]):
            out.append(rect(xx, yy, ww, 7, p['sky'][1], 3.5, 0.9))
        out += [gull(96 if v else 330, 420 if v else 120, 1, '#3b2444'), gull(128 if v else 362, 438 if v else 136, 0.72, '#3b2444')]
    else:
        for _ in range(90):
            out.append(circle(rng.uniform(0, W), rng.uniform(0, H * 0.45), rng.choice([0.7, 0.9, 1.3]), '#ffffff', rng.uniform(0.3, 0.9)))
        mx, my = (66, 392) if v else (772, 62)
        out += [circle(mx, my, 40, '#cfe0ff', 0.08), circle(mx, my, 22, '#f4f1dc'), circle(mx + 9, my - 7, 19, p['sky'][1] if v else p['sky'][0])]
    out.append(path(smooth(rng_line, shore), p['range']))
    out.append(path(smooth(hill, shore), p['hill']))
    top = min(y for _, y in hill)
    out.append(cross(cx, interp(hill, cx) + 4, ch, p['cross'], mood == 'noche'))
    detail = 3.2
    y = top + 16
    while y < shore:
        x = -10 + rng.uniform(0, 12)
        while x < W + 10:
            r = interp(hill, x + 8)
            w = rng.uniform(13, 21)
            near_cross = abs(x + w / 2 - cx) < 24 and y < interp(hill, cx) + 34
            if r is not None and y > r + 12 and rng.random() < 0.8 and not near_cross:
                out.append(little_house(x, y + rng.uniform(-4, 4), w, rng.uniform(10, 16), rng.choice(p['walls']), rng.choice(p['roofs']), p, rng, detail))
            x += w + rng.uniform(1, 9)
        y += 17
    out.append(path(smooth(front, shore), p['hill2']))
    y = min(y for _, y in front) + 24
    while y < shore + 2:
        x = -8 + rng.uniform(0, 14)
        while x < W + 10:
            r = interp(front, x + 10)
            w = rng.uniform(19, 31)
            if r is not None and y > r + 16 and rng.random() < 0.72:
                out.append(little_house(x, y + rng.uniform(-3, 3), w, rng.uniform(15, 25), rng.choice(p['walls']), rng.choice(p['roofs']), p, rng, 4.2))
            x += w + rng.uniform(3, 14)
        y += 25
    # seafront: port houses with balconies
    x = -12
    i = 0
    while x < W:
        w = rng.uniform(46, 74)
        h = rng.uniform(34, 56)
        c = p['walls'][(i * 3 + 1) % len(p['walls'])]
        roof = p['roofs'][i % 3]
        out += [rect(x, shore - h, w, h, c), rect(x + w * 0.8, shore - h, w * 0.2, h, INK, op=0.13),
                poly([(x - 3, shore - h), (x + w * 0.16, shore - h - 11), (x + w * 0.84, shore - h - 11), (x + w + 3, shore - h)], roof)]
        n = int(w // 15)
        for row in range(2):
            wy = shore - h + 7 + row * (h - 8) / 2
            for k in range(n):
                wx = x + w * (k + 0.5) / n - 3.5
                lit = rng.random() < p['lit']
                out += [rect(wx - 1.5, wy - 1.5, 10, (h - 8) / 2 - 7, p['cross'], op=0.85), rect(wx, wy, 7, (h - 8) / 2 - 10, '#ffd66b' if lit else p['win'])]
        if i % 2 == 0:
            out.append(rect(x - 2, shore - h / 2 - 1, w + 4, 3, p['cross'], 1))
        x += w + rng.uniform(2, 10)
        i += 1
    out.append(rect(0, shore, W, 7, p['hill2']) + rect(0, shore + 6, W, 3, INK, op=0.35))
    sea_top = shore + 9
    out.append(rect(0, sea_top, W, H - sea_top, 'url(#sea)'))
    if mood == 'tarde':
        sx = 78 if v else 150
        y, wdt = sea_top + 8, 92
        while y < H - 4:
            out.append(rect(sx - wdt / 2 + rng.uniform(-14, 14), y, wdt, 3, p['foam'], 1.5, 0.75))
            y += 11
            wdt = max(26, wdt * 0.93)
    for _ in range(46 if v else 60):
        x, y = rng.uniform(-10, W), rng.uniform(sea_top + 6, H - 8)
        out.append(rect(x, y, rng.uniform(10, 34), 1.8, p['foam'], 1, rng.uniform(0.18, 0.5)))
    if mood == 'noche':
        for _ in range(34):
            x = rng.uniform(10, W - 10)
            for k in range(rng.randint(3, 7)):
                out.append(rect(x - 3 + rng.uniform(-2, 2), sea_top + 5 + k * 8, 7 - k * 0.6, 2.4, '#ffd66b', 1, 0.55 - k * 0.07))
    hulls = [('#f1c232', '#1f5f8b'), ('#d2493a', '#f4efe2'), ('#2c7a8c', '#f1c232')]
    if mood == 'noche':
        hulls = [('#6d6340', '#23406a'), ('#6a3040', '#8a90ad'), ('#245063', '#6d6340')]
    if v:
        out += [boat(236, 692, 68, *hulls[0], 52, p), boat(40, 700, 52, *hulls[1], 44, p), boat(150, 682, 36, *hulls[2], 40, p)]
    else:
        out += [boat(596, 338, 76, *hulls[0], 56, p), boat(442, 328, 46, *hulls[2], 48, p), boat(730, 356, 58, *hulls[1], 50, p)]
    return W, H, ''.join(out)


# ---- anchor and line icons
CREAM = '#f6f1e4'

def anchor_shapes():
    return ('<circle cx="50" cy="13" r="9.5" fill="none" stroke="currentColor" stroke-width="6.5"/>'
            '<rect x="41" y="23" width="18" height="6" rx="2"/>'
            '<rect x="23" y="36" width="54" height="7" rx="3.5"/><circle cx="23" cy="39.5" r="6"/><circle cx="77" cy="39.5" r="6"/>'
            '<path d="M45.5 28 H54.5 L56.5 106 H43.5 Z"/>'
            '<path d="M14 75 C15 102 33 114 50 117 C67 114 85 102 86 75 L76 79 C73 94 63 102 50 104 C37 102 27 94 24 79 Z"/>'
            '<path d="M15 56 C18 67 25 76 34 82 L23 82 L15 80 L5 86 C6 75 10 65 15 56 Z"/>'
            '<path d="M85 56 C82 67 75 76 66 82 L77 82 L85 80 L95 86 C94 75 90 65 85 56 Z"/>'
            '<path d="M42 113 L50 125 L58 113 Z"/>')

ICONS = {
    'up': 'M5 15l7-7 7 7', 'down': 'M5 9l7 7 7-7', 'left': 'M15 5l-7 7 7 7', 'right': 'M9 5l7 7-7 7',
    'close': 'M6 6l12 12M18 6L6 18', 'check': 'M4 12.5l5 5L20 6.5', 'arrow-up': 'M12 20V5M5 11l7-7 7 7',
    'camera': 'M3 8h4l2-3h6l2 3h4v11H3zM12 9.5a3.8 3.8 0 1 0 0 7.6a3.8 3.8 0 1 0 0-7.6',
    'pin': 'M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11zM12 7.6a2.4 2.4 0 1 0 0 4.8a2.4 2.4 0 1 0 0-4.8',
    'book': 'M12 6.6C10 5.1 7 4.5 3 4.5V18c4 0 7 .6 9 2.1C14 18.6 17 18 21 18V4.5c-4 0-7 .6-9 2.1zM12 6.6V20',
    'back': 'M20 12H5M11 5l-7 7 7 7', 'share': 'M12 15V4M7 9l5-5 5 5M5 14v6h14v-6', 'sun': 'M12 8a4 4 0 1 0 0 8a4 4 0 1 0 0-8M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M19 5l-1.5 1.5M6.5 17.5L5 19',
}


# ---- rendering
def shot(name, w, h, body, scale=1, transparent=True):
    src, png = TMP / f'{name}.html', TMP / f'{name}.png'
    src.write_text(f'<!doctype html><meta charset="utf-8"><body style="margin:0;overflow:hidden">{body}</body>')
    args = [CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars', f'--user-data-dir={TMP}/profile',
            f'--force-device-scale-factor={scale}', f'--window-size={max(w, 500)},{max(h, 500)}', f'--screenshot={png}']
    if transparent:
        args.append('--default-background-color=00000000')
    subprocess.run(args + [f'file://{src}'], capture_output=True, check=True, timeout=120)
    return Image.open(png).convert('RGBA').crop((0, 0, w * scale, h * scale))


def svg(w, h, inner, viewbox=None):
    return f'<svg width="{w}" height="{h}" viewBox="{viewbox or f"0 0 {w} {h}"}" style="display:block">{inner}</svg>'


def backgrounds():
    for o, name in (('v', 'fondo-vertical'), ('h', 'fondo-horizontal')):
        w, h, body = scene(o, 'dia')
        im = shot(name, w, h, svg(w, h, body), scale=3, transparent=False).convert('RGB')
        grain = Image.effect_noise(im.size, 6).convert('RGB')
        ImageChops.add(im, grain, 1, -128).save(OUT / f'{name}.jpg', quality=92)


def anchor():
    im = shot('ancla', 300, 378, svg(300, 378, f'<g fill="#ffffff" color="#ffffff">{anchor_shapes()}</g>', '0 0 100 126'))
    im.save(OUT / 'ancla.png')
    return im


def plate(name, colors, size, radius, pad, rule, line=None):
    """A 9-slice enamel plate at 3 px per point: gradient body and the cream inner rule."""
    top, mid, bottom = colors
    inner = radius - 12
    body = (f'<defs><linearGradient id="g" x1="0" y1="0" x2="0.08" y2="1"><stop offset="0" stop-color="{top}"/>'
            f'<stop offset="0.4" stop-color="{mid}"/><stop offset="1" stop-color="{bottom}"/></linearGradient></defs>'
            f'<rect width="{size}" height="{size}" rx="{radius}" fill="url(#g)"/>'
            f'<rect x="1.5" y="1.5" width="{size - 3}" height="{size - 3}" rx="{radius - 1.5}" fill="none" stroke="#ffffff" stroke-opacity="0.22" stroke-width="3"/>'
            f'<rect x="{pad + rule / 2}" y="{pad + rule / 2}" width="{size - 2 * pad - rule}" height="{size - 2 * pad - rule}" rx="{inner - rule / 2}" fill="none" stroke="{line or CREAM}" stroke-width="{rule}"/>')
    shot(name, size, size, svg(size, size, body)).save(OUT / f'{name}.png')


def screw():
    body = ('<defs><radialGradient id="g" cx="0.35" cy="0.3" r="0.75"><stop offset="0" stop-color="#ffffff"/><stop offset="0.45" stop-color="#b9bec4"/>'
            '<stop offset="1" stop-color="#5d656e"/></radialGradient></defs><circle cx="15" cy="17" r="13" fill="#000000" opacity="0.35"/><circle cx="15" cy="14" r="13.5" fill="url(#g)"/>')
    shot('tornillo', 30, 30, svg(30, 30, body)).save(OUT / 'tornillo.png')


def shadow():
    """Soft shadow of a rounded rectangle, 9-slice: 20 pt of blur around a 12 pt radius."""
    pad, size, radius = 60, 240, 36
    im = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle((pad, pad, size - pad, size - pad), radius, fill=(0, 0, 0, 120))
    im.filter(ImageFilter.GaussianBlur(20)).save(OUT / 'sombra.png')


def enamel_strip():
    for name, (a, b, c) in {'esmalte-azul': ('#1e5596', '#15447c', '#0f355f')}.items():
        im = Image.new('RGB', (8, 128))
        rgb = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
        for y in range(128):
            t = y / 127
            lo, hi, k = (rgb(a), rgb(b), t / 0.4) if t < 0.4 else (rgb(b), rgb(c), (t - 0.4) / 0.6)
            for x in range(8):
                im.putpixel((x, y), tuple(round(lo[i] + (hi[i] - lo[i]) * k) for i in range(3)))
        im.save(OUT / f'{name}.png')


def scrim():
    """Vertical fade from clear to the night blue, reaching full strength at 70 % of the height."""
    im = Image.new('RGBA', (4, 256))
    for y in range(256):
        a = min(1, y / 255 / 0.7)
        for x in range(4):
            im.putpixel((x, y), (6, 19, 31, round(255 * a)))
    im.save(OUT / 'degradado.png')


def icons():
    names = {'up': 'arriba', 'down': 'abajo', 'left': 'izquierda', 'right': 'derecha', 'close': 'cerrar', 'check': 'listo',
             'arrow-up': 'flecha-arriba', 'camera': 'camara', 'pin': 'ubicacion', 'sun': 'sol', 'book': 'libro'}
    for key, name in names.items():
        width = 3.4 if key in ('check', 'right', 'arrow-up') else (2.0 if key in ('camera', 'pin', 'sun', 'book') else 2.8)
        body = f'<path d="{ICONS[key]}" fill="none" stroke="#ffffff" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"/>'
        shot(f'icono-{name}', 96, 96, svg(96, 96, body, '0 0 24 24')).save(OUT / f'icono-{name}.png')


def launcher():
    size = 432
    back = ('<defs><linearGradient id="g" x1="0" y1="0" x2="0.1" y2="1"><stop offset="0" stop-color="#2562a8"/><stop offset="0.45" stop-color="#15447c"/>'
            f'<stop offset="1" stop-color="#0d2f55"/></linearGradient></defs><rect width="{size}" height="{size}" fill="url(#g)"/>')
    shot('icono-fondo', size, size, svg(size, size, back), transparent=False).convert('RGB').save(OUT / 'icono-adaptivo-fondo.png')
    # Everything inside the 66 dp safe circle (264 of 432 px): a cream enamel rule and the anchor.
    h = 180
    w = h * 100 / 126
    front = (f'<circle cx="216" cy="216" r="125" fill="none" stroke="{CREAM}" stroke-width="9"/>'
             f'<g transform="translate({216 - w / 2} {216 - h / 2 + 2}) scale({w / 100})" fill="{CREAM}" color="{CREAM}">{anchor_shapes()}</g>')
    shot('icono-frente', size, size, svg(size, size, front)).save(OUT / 'icono-adaptivo-frente.png')


def main():
    backgrounds()
    anchor()
    plate('placa-azul', ('#1e5596', '#15447c', '#0f355f'), 192, 36, 15, 6)
    plate('placa-crema', ('#fffaf0', '#f6f1e4', '#e9e1cd'), 192, 36, 15, 6, line='#15447c')
    plate('placa-roja', ('#a63d31', '#8a2f28', '#65201b'), 192, 36, 15, 6)
    plate('placa-grande', ('#1e5596', '#15447c', '#0f355f'), 240, 54, 21, 6)
    screw()
    shadow()
    enamel_strip()
    scrim()
    icons()
    launcher()
    given = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    for f in sorted(OUT.iterdir()):
        folder = given or ROOT / 'Assets/AncoRA/Paseo' / ('_Icono' if f.name in ICON_NAMES else '_Ui/Enlozado')
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, folder / f.name)
        print(folder / f.name, Image.open(f).size)
    shutil.rmtree(TMP, ignore_errors=True)


if __name__ == '__main__':
    main()
