"""
AncoRA - EIC 1950: Capitania / Aduana Portuaria y Escuela Maritima (Barrio Ingles, Coquimbo)
100% original 3-storey stepped twin-wing landmark aligned to calibrated EIC campus box:
  Envelope (with 0.4 m margin each side & top):
    W = 43.6 m (x in [-21.80, +21.80])
    H = 12.9 m (z in [0.0, 12.9], ground strictly z=0.0 -> Unity y=-0.5000)
    D = 22.3 m (y in [-11.15, +11.15], Front = -Y Blender -> +Z Unity, patio norte / NNO)
  Twin wings meeting cleanly at x = -8.50:
    Ala 1 (West, taller projecting pavilion): x in [-21.80, -8.50] (13.30 m), y in [-10.95, +10.70] (21.65 m), eaves 12.20 m
    Ala 2 (East, wide main maritime block):   x in [-8.50, +21.80] (30.30 m), y in [-8.05, +10.40] (18.45 m), eaves 12.20 m
  Front step at x = -8.50: Ala 1 projects 2.90 m forward of Ala 2 (y=-10.95 vs -8.05).
"""

import bpy
import math
import os
import sys
from mathutils import Vector

PREVIEW_DIR = os.path.dirname(os.path.abspath(__file__))
if PREVIEW_DIR not in sys.path:
    sys.path.insert(0, PREVIEW_DIR)

import ancora_1950_kit as k50
import ancora_2000_kit as k2000

BUILDING_ID = "EIC"
EPOCH_KEY = "1950"
TEX_OUT = os.path.join(k50.REPO, f"Assets/AncoRA/Paseo/_Materiales/Edificios/{BUILDING_ID}/{EPOCH_KEY}/Texturas")
os.makedirs(TEX_OUT, exist_ok=True)

# Normalized envelope dimensions (calibrated [42.8, 12.5, 21.5] + margenModelo 0.4 m per side/top)
W, D, H = 43.6, 22.3, 12.9

# Wing 1 (West / -X)
X1_0, X1_1 = -21.80, -8.50
Y1_0, Y1_1 = -10.95, 10.70
W1, D1 = X1_1 - X1_0, Y1_1 - Y1_0        # 13.30, 21.65
CX1, CY1 = (X1_0 + X1_1) * 0.5, (Y1_0 + Y1_1) * 0.5

# Wing 2 (East / +X)
X2_0, X2_1 = -8.50, 21.80
Y2_0, Y2_1 = -8.05, 10.40
W2, D2 = X2_1 - X2_0, Y2_1 - Y2_0        # 30.30, 18.45
CX2, CY2 = (X2_0 + X2_1) * 0.5, (Y2_0 + Y2_1) * 0.5

WALL_T = 0.30
Z_GROUND = 0.0
Z_PLINTH = 0.96
Z_F1_TOP = 4.32
Z_F2_TOP = 8.20
Z_F3_TOP = 11.88
Z_EAVES = 12.20

# Shared structural bay rhythm across 1950 / 1980 / 2000
BAY1_X = [-3.90, 0.0, 3.90]                     # 3 bays across Ala 1 (13.30 m)
BAY1_Y = [-7.70, -3.85, 0.0, 3.85, 7.70]        # 5 bays along Ala 1 west (21.65 m)
BAY2_X = [-11.55, -7.70, -3.85, 0.0, 3.85, 7.70, 11.55]  # 7 bays across Ala 2 (30.30 m)
BAY2_Y = [-5.85, -1.95, 1.95, 5.85]             # 4 bays along Ala 2 east (18.45 m)

MAT_SPECS = {
    "stone_plinth":    dict(name="Stone_Plinth_EIC50",    color=[1, 1, 1, 1],          albedo="stone_plinth_albedo.png",      normal="stone_plinth_normal.png",      metallic=0.0,  roughness=0.88, normalScale=1.20, isGlass=False, emissive=[0, 0, 0]),
    "stucco_warm":     dict(name="Stucco_Limestone50",    color=[1, 1, 1, 1],          albedo="stucco_limestone_albedo.png",  normal="stucco_limestone_normal.png",  metallic=0.0,  roughness=0.85, normalScale=0.88, isGlass=False, emissive=[0, 0, 0]),
    "stucco_cream":    dict(name="Stucco_Ivory50",        color=[1, 1, 1, 1],          albedo="stucco_ivory_albedo.png",      normal="stucco_ivory_normal.png",      metallic=0.0,  roughness=0.84, normalScale=0.82, isGlass=False, emissive=[0, 0, 0]),
    "clapboard_sage":  dict(name="Clapboard_OliveSage50", color=[1, 1, 1, 1],          albedo="clapboard_sage_albedo.png",    normal="clapboard_sage_normal.png",    metallic=0.0,  roughness=0.70, normalScale=1.25, isGlass=False, emissive=[0, 0, 0]),
    "zinc_roof":       dict(name="Zinc_SlateRoof50",      color=[1, 1, 1, 1],          albedo="zinc_slate_albedo.png",        normal="zinc_slate_normal.png",        metallic=0.66, roughness=0.52, normalScale=1.25, isGlass=False, emissive=[0, 0, 0]),
    "brick_chimney":   dict(name="Brick_Chimney50",       color=[1, 1, 1, 1],          albedo="brick_chimney_albedo.png",     normal="brick_chimney_normal.png",     metallic=0.0,  roughness=0.88, normalScale=1.15, isGlass=False, emissive=[0, 0, 0]),
    "shutter_louver":  dict(name="Shutter_Burgundy50",    color=[1, 1, 1, 1],          albedo="shutter_burgundy_albedo.png",  normal="shutter_burgundy_normal.png",  metallic=0.0,  roughness=0.66, normalScale=1.25, isGlass=False, emissive=[0, 0, 0]),
    "wood_door":       dict(name="Wood_PanelDoor50",      color=[1, 1, 1, 1],          albedo="wood_door_albedo.png",         normal="wood_door_normal.png",         metallic=0.0,  roughness=0.52, normalScale=0.95, isGlass=False, emissive=[0, 0, 0]),
    "deck_wood":       dict(name="Deck_OregonPine50",     color=[1, 1, 1, 1],          albedo="deck_wood_albedo.png",         normal="deck_wood_normal.png",         metallic=0.0,  roughness=0.72, normalScale=1.05, isGlass=False, emissive=[0, 0, 0]),
    "trim_cream":      dict(name="Trim_Cream50",          color=[0.91, 0.87, 0.79, 1], albedo="",                             normal="",                             metallic=0.0,  roughness=0.70, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "wood_sash":       dict(name="Wood_Sash50",           color=[0.30, 0.19, 0.12, 1], albedo="",                             normal="",                             metallic=0.0,  roughness=0.54, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "iron":            dict(name="Iron_Wrought50",        color=[0.16, 0.18, 0.19, 1], albedo="",                             normal="",                             metallic=0.72, roughness=0.44, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "brass":           dict(name="Brass_Maritime50",      color=[0.72, 0.54, 0.26, 1], albedo="",                             normal="",                             metallic=0.84, roughness=0.30, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "glass":           dict(name="Glass_Maritime50",      color=[0.10, 0.17, 0.20, 1], albedo="",                             normal="",                             metallic=0.18, roughness=0.06, normalScale=1.0,  isGlass=True,  emissive=[0, 0, 0]),
    "lantern_glow":    dict(name="Lantern_Warm50",        color=[1.0, 0.86, 0.58, 1],  albedo="",                             normal="",                             metallic=0.0,  roughness=0.22, normalScale=1.0,  isGlass=False, emissive=[1.25, 0.90, 0.45]),
}

UV_SCALES = {
    "stone_plinth": 0.56,
    "stucco_warm": 0.36,
    "stucco_cream": 0.38,
    "clapboard_sage": 0.58,
    "zinc_roof": 0.46,
    "brick_chimney": 0.78,
    "shutter_louver": 0.95,
    "wood_door": 0.85,
    "deck_wood": 0.70,
}


def gen_textures():
    k50.tex_stone_plinth(TEX_OUT, res=512, seed=5101)
    k50.tex_stucco(TEX_OUT, "stucco_limestone", (0.37, 0.30, 0.21), (0.50, 0.42, 0.31), res=512, seed=5111)
    k50.tex_stucco(TEX_OUT, "stucco_ivory", (0.48, 0.44, 0.35), (0.61, 0.56, 0.46), res=512, seed=5121)
    k50.tex_clapboard(TEX_OUT, "clapboard_sage", (0.115, 0.165, 0.132), (0.195, 0.262, 0.215), boards=9.0, res=512, seed=5131)
    k50.tex_corrugated_zinc(TEX_OUT, "zinc_slate", (0.095, 0.110, 0.125), (0.165, 0.185, 0.205),
                            rust_col=(0.24, 0.095, 0.042), rust_thresh=0.66, waves=9.0, vertical=True, res=512, seed=5141)
    k50.tex_brick(TEX_OUT, "brick_chimney", (0.22, 0.085, 0.050), (0.36, 0.145, 0.082), rows=12, cols=4, res=512, seed=5151)
    k50.tex_shutter(TEX_OUT, "shutter_burgundy", (0.145, 0.040, 0.036), (0.235, 0.068, 0.060), slats=20.0, res=512, seed=5161)
    k50.tex_wood(TEX_OUT, "wood_door", (0.105, 0.052, 0.025), (0.210, 0.108, 0.052), horizontal=False, res=512, seed=5171)
    k50.tex_deck_wood(TEX_OUT, "deck_wood", (0.105, 0.064, 0.036), (0.185, 0.118, 0.068), planks=8, res=512, seed=5181)


def wall_band(b, origin, axis_u, axis_n, u_lo, u_hi, mat_key, z_lo, z_hi, d_in, d_out, holes):
    us = {u_lo, u_hi}
    rel = [h for h in holes if h["z1"] > z_lo + 1e-4 and h["z0"] < z_hi - 1e-4]
    for h in rel:
        us.add(max(u_lo, h["u0"]))
        us.add(min(u_hi, h["u1"]))
    us = sorted(us)
    for ua, ub in zip(us[:-1], us[1:]):
        if ub - ua < 1e-4:
            continue
        mid = (ua + ub) * 0.5
        cuts = sorted([(max(z_lo, h["z0"]), min(z_hi, h["z1"]))
                       for h in rel if h["u0"] <= mid <= h["u1"]])
        cur = z_lo
        for c0, c1 in cuts:
            if c0 > cur + 1e-4:
                b.bf(mat_key, ua, ub, cur, c0, d_in, d_out, origin, axis_u, axis_n, skip_back=True)
            cur = max(cur, c1)
        if cur < z_hi - 1e-4:
            b.bf(mat_key, ua, ub, cur, z_hi, d_in, d_out, origin, axis_u, axis_n, skip_back=True)


def add_sash_window(b, origin, axis_u, axis_n, u, z0, z1, width, shutters=False, tall_door=False):
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    bo = Vector(origin)
    u0, u1 = u - width * 0.5, u + width * 0.5
    # Crisp heritage trim surround + drip lintel hood
    b.bf("trim_cream", u0 - 0.13, u1 + 0.13, z1, z1 + 0.16, -0.02, 0.10, origin, axis_u, axis_n, skip_back=True)
    b.bf("trim_cream", u0 - 0.18, u1 + 0.18, z1 + 0.16, z1 + 0.24, -0.02, 0.17, origin, axis_u, axis_n, skip_back=True)
    b.bf("trim_cream", u0 - 0.11, u0, z0, z1, -0.02, 0.075, origin, axis_u, axis_n, skip_back=True)
    b.bf("trim_cream", u1, u1 + 0.11, z0, z1, -0.02, 0.075, origin, axis_u, axis_n, skip_back=True)
    if not tall_door:
        b.bf("trim_cream", u0 - 0.15, u1 + 0.15, z0 - 0.11, z0 + 0.01, -0.26, 0.15, origin, axis_u, axis_n, skip_back=True)

    # Outer sash frame + single central meeting rail + vertical mullion (lean for mobile budget)
    fw = 0.055
    b.bf("wood_sash", u0, u1, z0, z0 + fw, -0.20, -0.09, origin, axis_u, axis_n, skip_back=True)
    b.bf("wood_sash", u0, u1, z1 - fw, z1, -0.20, -0.09, origin, axis_u, axis_n, skip_back=True)
    b.bf("wood_sash", u0, u0 + fw, z0, z1, -0.20, -0.09, origin, axis_u, axis_n, skip_back=True)
    b.bf("wood_sash", u1 - fw, u1, z0, z1, -0.20, -0.09, origin, axis_u, axis_n, skip_back=True)
    zm = (z0 + z1) * 0.5 + (0.18 if tall_door else 0.06)
    b.bf("wood_sash", u0 + fw, u1 - fw, zm - 0.028, zm + 0.028, -0.19, -0.10, origin, axis_u, axis_n, skip_back=True)
    b.bf("wood_sash", u - 0.024, u + 0.024, z0 + fw, z1 - fw, -0.19, -0.10, origin, axis_u, axis_n, skip_back=True)

    # Single open glass quad facing strictly along +axis_n
    b.quad("glass",
           bo + au * (u0 + fw) + az * (z0 + fw) + an * -0.155,
           bo + au * (u1 - fw) + az * (z0 + fw) + an * -0.155,
           bo + au * (u1 - fw) + az * (z1 - fw) + an * -0.155,
           bo + au * (u0 + fw) + az * (z1 - fw) + an * -0.155,
           uvs=[(0, 0), (1, 0), (1, 1.5), (0, 1.5)])

    if shutters:
        sw = width * 0.34
        for su0, su1 in ((u0 - 0.12 - sw, u0 - 0.12), (u1 + 0.12, u1 + 0.12 + sw)):
            b.quad("shutter_louver",
                   bo + au * su0 + az * z0 + an * 0.055,
                   bo + au * su1 + az * z0 + an * 0.055,
                   bo + au * su1 + az * z1 + an * 0.055,
                   bo + au * su0 + az * z1 + an * 0.055,
                   uvs=[(0, 0), (1, 0), (1, 1.5), (0, 1.5)])
            b.bf("trim_cream", su0 - 0.025, su1 + 0.025, z0 - 0.02, z0 + 0.03, 0.01, 0.065, origin, axis_u, axis_n, skip_back=True)
            b.bf("trim_cream", su0 - 0.025, su1 + 0.025, z1 - 0.03, z1 + 0.02, 0.01, 0.065, origin, axis_u, axis_n, skip_back=True)


def add_juliette_rail(b, origin, axis_u, axis_n, u, z0, width, proj=0.28):
    u0, u1 = u - width * 0.5 - 0.10, u + width * 0.5 + 0.10
    b.bf("trim_cream", u0 - 0.05, u1 + 0.05, z0 - 0.14, z0 + 0.02, 0.0, proj + 0.05, origin, axis_u, axis_n)
    b.bf("iron", u0, u1, z0 + 0.88, z0 + 0.94, proj - 0.03, proj + 0.02, origin, axis_u, axis_n)
    b.bf("iron", u0, u1, z0 + 0.08, z0 + 0.13, proj - 0.03, proj + 0.02, origin, axis_u, axis_n)
    for k in range(5):
        uk = u0 + (u1 - u0) * k / 4.0
        b.bf("iron", uk - 0.018, uk + 0.018, z0 + 0.02, z0 + 0.90, proj - 0.025, proj + 0.015, origin, axis_u, axis_n)
    for us in (u0, u1):
        b.bf("iron", us - 0.02, us + 0.02, z0 + 0.88, z0 + 0.94, 0.0, proj, origin, axis_u, axis_n)


def build_wing_wall(b, origin, axis_u, axis_n, u_lo, u_hi, bay_us,
                    f1_shutters=True, f3_juliette=False, front_door_bay=None, balcony_f2=False):
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    bo = Vector(origin)
    holes_f1, holes_f2, holes_f3 = [], [], []
    win_specs = []
    for i, bu in enumerate(bay_us):
        if front_door_bay is not None and i == front_door_bay:
            holes_f1.append(dict(u0=bu - 1.25, u1=bu + 1.25, z0=0.08, z1=3.68))
            win_specs.append(("door", bu, 0.08, 3.68, 2.50, False, True))
        else:
            holes_f1.append(dict(u0=bu - 0.78, u1=bu + 0.78, z0=1.22, z1=3.44))
            win_specs.append(("win", bu, 1.22, 3.44, 1.56, f1_shutters, False))
        # F2: tall doors opening onto verandah if balcony_f2
        if balcony_f2:
            holes_f2.append(dict(u0=bu - 0.76, u1=bu + 0.76, z0=4.48, z1=7.38))
            win_specs.append(("win", bu, 4.48, 7.38, 1.52, False, True))
        else:
            holes_f2.append(dict(u0=bu - 0.76, u1=bu + 0.76, z0=5.06, z1=7.34))
            win_specs.append(("win", bu, 5.06, 7.34, 1.52, f1_shutters and (i % 2 == 0), False))
        # F3: slightly more intimate clapboard-storey windows / Juliette balcony doors
        if f3_juliette:
            holes_f3.append(dict(u0=bu - 0.70, u1=bu + 0.70, z0=8.38, z1=11.02))
            win_specs.append(("win", bu, 8.38, 11.02, 1.40, False, True))
            add_juliette_rail(b, origin, axis_u, axis_n, bu, 8.36, 1.40)
        else:
            holes_f3.append(dict(u0=bu - 0.70, u1=bu + 0.70, z0=8.92, z1=11.02))
            win_specs.append(("win", bu, 8.92, 11.02, 1.40, False, False))

    # Ground plinth + cap
    wall_band(b, origin, axis_u, axis_n, u_lo, u_hi, "stone_plinth", Z_GROUND, Z_PLINTH, -WALL_T, 0.055, holes_f1)
    wall_band(b, origin, axis_u, axis_n, u_lo, u_hi, "trim_cream", Z_PLINTH, Z_PLINTH + 0.11, -0.04, 0.10, holes_f1)
    # 3 distinct heritage cladding tiers
    wall_band(b, origin, axis_u, axis_n, u_lo, u_hi, "stucco_warm", Z_PLINTH + 0.11, Z_F1_TOP, -WALL_T, 0.0, holes_f1)
    wall_band(b, origin, axis_u, axis_n, u_lo, u_hi, "stucco_cream", Z_F1_TOP, Z_F2_TOP, -WALL_T, 0.0, holes_f2)
    wall_band(b, origin, axis_u, axis_n, u_lo, u_hi, "clapboard_sage", Z_F2_TOP, Z_F3_TOP, -WALL_T, 0.0, holes_f3)
    # Upper frieze + projecting cornice
    b.bf("trim_cream", u_lo - 0.06, u_hi + 0.06, Z_F3_TOP, Z_EAVES - 0.14, -0.10, 0.12, origin, axis_u, axis_n, skip_back=True)
    b.bf("trim_cream", u_lo - 0.16, u_hi + 0.16, Z_EAVES - 0.14, Z_EAVES, -0.12, 0.28, origin, axis_u, axis_n)

    # Inter-story belt courses
    for zb in (Z_F1_TOP, Z_F2_TOP):
        b.bf("trim_cream", u_lo - 0.06, u_hi + 0.06, zb - 0.12, zb + 0.10, -0.06, 0.13, origin, axis_u, axis_n, skip_back=True)

    # Corner quoined pilasters
    for cu in (u_lo + 0.24, u_hi - 0.24):
        b.bf("trim_cream", cu - 0.26, cu + 0.26, Z_PLINTH + 0.11, Z_F3_TOP, -0.04, 0.075, origin, axis_u, axis_n, skip_back=True)

    # Basement cast-iron vent grilles under alternate bays
    for i, bu in enumerate(bay_us):
        if front_door_bay is not None and i == front_door_bay:
            continue
        if i % 2 == 0:
            b.bf("iron", bu - 0.24, bu + 0.24, 0.34, 0.62, 0.03, 0.085, origin, axis_u, axis_n, skip_back=True)

    # Open dentil brackets spaced cleanly under eaves
    n_mod = max(4, int((u_hi - u_lo) / 1.45))
    for k in range(n_mod):
        mu = u_lo + 0.45 + (u_hi - u_lo - 0.90) * k / max(1, n_mod - 1)
        b.bf("trim_cream", mu - 0.07, mu + 0.07, Z_F3_TOP + 0.02, Z_EAVES - 0.14, 0.08, 0.24, origin, axis_u, axis_n, skip_back=True)

    for kind, bu, z0, z1, ww, sh, tall in win_specs:
        if kind == "win":
            add_sash_window(b, origin, axis_u, axis_n, bu, z0, z1, ww, shutters=sh, tall_door=tall)
        else:
            # Grand panelled maritime entrance door + sidelights + granite steps + wall lanterns
            u0, u1 = bu - ww * 0.5, bu + ww * 0.5
            b.bf("stone_plinth", u0 - 0.65, u1 + 0.65, Z_GROUND, 0.20, -0.10, 1.55, origin, axis_u, axis_n, skip_back=True)
            b.bf("stone_plinth", u0 - 0.45, u1 + 0.45, 0.20, 0.38, -0.10, 1.08, origin, axis_u, axis_n, skip_back=True)
            b.bf("trim_cream", u0 - 0.20, u0 + 0.02, z0, z1 + 0.18, -0.26, 0.18, origin, axis_u, axis_n, skip_back=True)
            b.bf("trim_cream", u1 - 0.02, u1 + 0.20, z0, z1 + 0.18, -0.26, 0.18, origin, axis_u, axis_n, skip_back=True)
            b.bf("trim_cream", u0 - 0.26, u1 + 0.26, z1, z1 + 0.26, -0.26, 0.24, origin, axis_u, axis_n)
            # Transom glass
            zt = 2.86
            b.quad("glass",
                   bo + au * (u0 + 0.02) + az * zt + an * -0.18,
                   bo + au * (u1 - 0.02) + az * zt + an * -0.18,
                   bo + au * (u1 - 0.02) + az * (z1 - 0.02) + an * -0.18,
                   bo + au * (u0 + 0.02) + az * (z1 - 0.02) + an * -0.18,
                   uvs=[(0, 0), (1.8, 0), (1.8, 0.6), (0, 0.6)])
            b.bf("wood_sash", u0, u1, zt - 0.06, zt + 0.04, -0.26, -0.06, origin, axis_u, axis_n)
            # Double timber panelled leaves + sidelights
            d0, d1 = bu - 0.80, bu + 0.80
            for sx0, sx1 in ((u0 + 0.04, d0 - 0.04), (d1 + 0.04, u1 - 0.04)):
                b.quad("glass",
                       bo + au * sx0 + az * 1.10 + an * -0.18,
                       bo + au * sx1 + az * 1.10 + an * -0.18,
                       bo + au * sx1 + az * (zt - 0.06) + an * -0.18,
                       bo + au * sx0 + az * (zt - 0.06) + an * -0.18,
                       uvs=[(0, 0), (0.6, 0), (0.6, 1.4), (0, 1.4)])
                b.bf("wood_door", sx0 - 0.03, sx1 + 0.03, z0, 1.10, -0.22, -0.08, origin, axis_u, axis_n, skip_back=True)
            b.bf("wood_door", d0, bu - 0.02, z0, zt - 0.06, -0.22, -0.09, origin, axis_u, axis_n, skip_back=True)
            b.bf("wood_door", bu + 0.02, d1, z0, zt - 0.06, -0.22, -0.09, origin, axis_u, axis_n, skip_back=True)
            # Brass kickplates & handles
            b.bf("brass", d0 + 0.06, bu - 0.06, z0 + 0.08, z0 + 0.30, -0.09, -0.06, origin, axis_u, axis_n, skip_back=True)
            b.bf("brass", bu + 0.06, d1 - 0.06, z0 + 0.08, z0 + 0.30, -0.09, -0.06, origin, axis_u, axis_n, skip_back=True)
            b.bf("brass", bu - 0.14, bu - 0.09, 1.24, 1.56, -0.09, -0.04, origin, axis_u, axis_n, skip_back=True)
            b.bf("brass", bu + 0.09, bu + 0.14, 1.24, 1.56, -0.09, -0.04, origin, axis_u, axis_n, skip_back=True)
            # Classic maritime bronze wall lanterns flanking the portal
            for lu in (u0 - 0.44, u1 + 0.44):
                k50.add_lantern(b, origin, axis_u, axis_n, lu, 2.55, d_wall=0.01)


def add_verandah_and_portico(b):
    """Iconic Barrio Ingles 2nd-floor timber verandah spanning Ala 2 front + central portico canopy."""
    vy0 = Y2_0 - 1.38   # projects 1.38 m forward of Ala 2 (stays well behind Ala 1 front -10.95!)
    vy1 = Y2_0 + 0.02
    vx0, vx1 = X2_0 + 0.02, X2_1 - 0.15
    # Deck slab + underside skirt
    b.box("deck_wood", ((vx0 + vx1) * 0.5, (vy0 + vy1) * 0.5, Z_F1_TOP + 0.12), (vx1 - vx0, vy1 - vy0, 0.18))
    b.box("trim_cream", ((vx0 + vx1) * 0.5, vy0 + 0.06, Z_F1_TOP + 0.06), (vx1 - vx0 + 0.08, 0.12, 0.28))
    # Keep tidy subset of 8 strong columns (central portico pair at +-2.30 m cleanly clears the granite entry stairs)
    col_xs = [X2_0 + 0.55, X2_0 + 4.35, X2_0 + 8.15, CX2 - 2.30, CX2 + 2.30, X2_1 - 8.15, X2_1 - 4.35, X2_1 - 0.45]
    for cx in col_xs:
        # Stone base plinth + lower & upper verandah posts
        b.box("stone_plinth", (cx, vy0 + 0.16, 0.34), (0.36, 0.36, 0.68))
        b.box("trim_cream", (cx, vy0 + 0.16, 2.50), (0.20, 0.20, 3.66))
        # Upper railing post
        b.box("trim_cream", (cx, vy0 + 0.16, 4.92), (0.16, 0.16, 1.08))
    # Continuous front verandah balustrade (top rail, bottom rail, rhythmic balusters)
    b.box("trim_cream", ((vx0 + vx1) * 0.5, vy0 + 0.12, 5.44), (vx1 - vx0, 0.10, 0.09))
    b.box("trim_cream", ((vx0 + vx1) * 0.5, vy0 + 0.12, 4.50), (vx1 - vx0, 0.09, 0.07))
    n_bal = 34
    for i in range(n_bal):
        bx = vx0 + 0.4 + (vx1 - vx0 - 0.8) * i / (n_bal - 1)
        b.box("trim_cream", (bx, vy0 + 0.12, 4.97), (0.045, 0.045, 0.88))
    # East return railing
    b.box("trim_cream", (vx1 - 0.08, (vy0 + vy1) * 0.5, 5.44), (0.09, vy1 - vy0, 0.09))
    # Verandah central canopy over the entrance bays (3 bays wide, sloped zinc roof + tall posts)
    pc0, pc1 = CX2 - 5.95, CX2 + 5.95
    for px in (pc0 + 0.15, CX2 - 2.30, CX2 + 2.30, pc1 - 0.15):
        b.box("trim_cream", (px, vy0 + 0.16, 6.72), (0.15, 0.15, 2.58))
        # Diagonal knee braces
        b.cyl("trim_cream", (px, vy0 + 0.16, 7.22), (px - 0.42, vy0 + 0.16, 7.66), 0.045, segs=4)
        b.cyl("trim_cream", (px, vy0 + 0.16, 7.22), (px + 0.42, vy0 + 0.16, 7.66), 0.045, segs=4)
    b.box("trim_cream", (CX2, vy0 + 0.12, 7.82), (pc1 - pc0 + 0.24, 0.14, 0.18))
    b.sloped_quad("zinc_roof",
                  (pc0 - 0.12, vy0 - 0.12, 7.82),
                  (pc1 + 0.12, vy0 - 0.12, 7.82),
                  (pc1 + 0.12, vy1 + 0.06, 8.26),
                  (pc0 - 0.12, vy1 + 0.06, 8.26),
                  u_dir=(1, 0, 0))


def build_hipped_roof(b, x0, x1, y0, y1, z_eave, z_ridge, overhang=0.65, axis="y"):
    ew0, ew1 = x0 - overhang, x1 + overhang
    ed0, ed1 = y0 - overhang, y1 + overhang
    cx, cy = (ew0 + ew1) * 0.5, (ed0 + ed1) * 0.5
    # Closed soffit underside & outer fascia rim
    b.box("trim_cream", (cx, cy, z_eave + 0.05), (ew1 - ew0, ed1 - ed0, 0.12))
    if axis == "x":
        span = (ed1 - ed0) * 0.5
        rx0, rx1 = ew0 + span, ew1 - span
        b.sloped_quad("zinc_roof", (ew0, ed0, z_eave + 0.10), (ew1, ed0, z_eave + 0.10), (rx1, cy, z_ridge), (rx0, cy, z_ridge), u_dir=(1, 0, 0))
        b.sloped_quad("zinc_roof", (ew1, ed1, z_eave + 0.10), (ew0, ed1, z_eave + 0.10), (rx0, cy, z_ridge), (rx1, cy, z_ridge), u_dir=(1, 0, 0))
        b.face("zinc_roof", (Vector((ew1, ed0, z_eave + 0.10)), Vector((ew1, ed1, z_eave + 0.10)), Vector((rx1, cy, z_ridge))))
        b.face("zinc_roof", (Vector((ew0, ed1, z_eave + 0.10)), Vector((ew0, ed0, z_eave + 0.10)), Vector((rx0, cy, z_ridge))))
        b.cyl("iron", (rx0, cy, z_ridge + 0.03), (rx1, cy, z_ridge + 0.03), 0.08, segs=5)
    else:
        span = (ew1 - ew0) * 0.5
        ry0, ry1 = ed0 + span, ed1 - span
        b.sloped_quad("zinc_roof", (ew0, ed1, z_eave + 0.10), (ew0, ed0, z_eave + 0.10), (cx, ry0, z_ridge), (cx, ry1, z_ridge), u_dir=(0, 1, 0))
        b.sloped_quad("zinc_roof", (ew1, ed0, z_eave + 0.10), (ew1, ed1, z_eave + 0.10), (cx, ry1, z_ridge), (cx, ry0, z_ridge), u_dir=(0, 1, 0))
        b.face("zinc_roof", (Vector((ew0, ed0, z_eave + 0.10)), Vector((ew1, ed0, z_eave + 0.10)), Vector((cx, ry0, z_ridge))))
        b.face("zinc_roof", (Vector((ew1, ed1, z_eave + 0.10)), Vector((ew0, ed1, z_eave + 0.10)), Vector((cx, ry1, z_ridge))))
        b.cyl("iron", (cx, ry0, z_ridge + 0.03), (cx, ry1, z_ridge + 0.03), 0.08, segs=5)


def add_maritime_watchtower(b):
    """Signature 1950 Coquimbo harbour watchtower / mirador centered over Ala 1's front ridge."""
    tx, ty = CX1, Y1_0 + 6.40
    hw = 2.05
    z0 = Z_EAVES + 0.35
    z1 = Z_EAVES + 3.05
    z2 = z1 + 1.85
    z_pk = z2 + 1.65
    # Clapboard base drum deeply seated into Ala 1 roof slope
    b.box("clapboard_sage", (tx, ty, (z0 + z1) * 0.5), (hw * 2, hw * 2, z1 - z0))
    b.box("trim_cream", (tx, ty, z1 + 0.06), (hw * 2 + 0.36, hw * 2 + 0.36, 0.16))
    # Louvered observation corner pilasters + glazed lantern gallery
    gw = hw - 0.16
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box("trim_cream", (tx + sx * gw, ty + sy * gw, (z1 + z2) * 0.5), (0.28, 0.28, z2 - z1))
    b.quad("glass", (tx - gw, ty - gw, z1 + 0.14), (tx + gw, ty - gw, z1 + 0.14), (tx + gw, ty - gw, z2), (tx - gw, ty - gw, z2), uvs=[(0, 0), (2, 0), (2, 1), (0, 1)])
    b.quad("glass", (tx + gw, ty + gw, z1 + 0.14), (tx - gw, ty + gw, z1 + 0.14), (tx - gw, ty + gw, z2), (tx + gw, ty + gw, z2), uvs=[(0, 0), (2, 0), (2, 1), (0, 1)])
    b.quad("glass", (tx + gw, ty - gw, z1 + 0.14), (tx + gw, ty + gw, z1 + 0.14), (tx + gw, ty + gw, z2), (tx + gw, ty - gw, z2), uvs=[(0, 0), (2, 0), (2, 1), (0, 1)])
    b.quad("glass", (tx - gw, ty + gw, z1 + 0.14), (tx - gw, ty - gw, z1 + 0.14), (tx - gw, ty - gw, z2), (tx - gw, ty + gw, z2), uvs=[(0, 0), (2, 0), (2, 1), (0, 1)])
    # Center mullions + iron rail wrap
    for m in (-0.85, 0.0, 0.85):
        b.box("wood_sash", (tx + m, ty - gw, (z1 + z2) * 0.5), (0.07, 0.09, z2 - z1))
        b.box("wood_sash", (tx + m, ty + gw, (z1 + z2) * 0.5), (0.07, 0.09, z2 - z1))
        b.box("wood_sash", (tx + gw, ty + m, (z1 + z2) * 0.5), (0.09, 0.07, z2 - z1))
        b.box("wood_sash", (tx - gw, ty + m, (z1 + z2) * 0.5), (0.09, 0.07, z2 - z1))
    # Cornice + steep zinc pyramidal lantern roof + brass weathervane mast
    b.box("trim_cream", (tx, ty, z2 + 0.08), (hw * 2 + 0.48, hw * 2 + 0.48, 0.18))
    rw = hw + 0.36
    b.face("zinc_roof", (Vector((tx - rw, ty - rw, z2 + 0.17)), Vector((tx + rw, ty - rw, z2 + 0.17)), Vector((tx, ty, z_pk))))
    b.face("zinc_roof", (Vector((tx + rw, ty - rw, z2 + 0.17)), Vector((tx + rw, ty + rw, z2 + 0.17)), Vector((tx, ty, z_pk))))
    b.face("zinc_roof", (Vector((tx + rw, ty + rw, z2 + 0.17)), Vector((tx - rw, ty + rw, z2 + 0.17)), Vector((tx, ty, z_pk))))
    b.face("zinc_roof", (Vector((tx - rw, ty + rw, z2 + 0.17)), Vector((tx - rw, ty - rw, z2 + 0.17)), Vector((tx, ty, z_pk))))
    b.cyl("brass", (tx, ty, z_pk - 0.05), (tx, ty, z_pk + 1.15), 0.04, 0.016, segs=6)
    b.cyl("brass", (tx, ty, z_pk + 0.40), (tx, ty, z_pk + 0.56), 0.14, 0.14, segs=8, cap=True)
    b.box("brass", (tx + 0.36, ty, z_pk + 0.88), (0.72, 0.025, 0.14))


def add_chimney(b, cx, cy, z_base, z_top):
    b.box("brick_chimney", (cx, cy, (z_base + z_top) * 0.5), (0.98, 0.98, z_top - z_base))
    b.box("trim_cream", (cx, cy, z_top + 0.06), (1.16, 1.16, 0.16))
    for ox in (-0.24, 0.24):
        b.cyl("brick_chimney", (cx + ox, cy, z_top + 0.14), (cx + ox, cy, z_top + 0.58), 0.12, 0.10, segs=6, cap=True)


def build_eic_1950():
    gen_textures()
    mats = k2000.make_preview_mats(MAT_SPECS, TEX_OUT)
    b = k50.OptBuilder(mats, uv_scales=UV_SCALES)

    # ---- Ala 1 (West / -X projecting wing) ----
    # Front (-Y, 3 bays, shutters, Juliette on F3)
    build_wing_wall(b, (CX1, Y1_0, 0), (1, 0, 0), (0, -1, 0), -W1 * 0.5, W1 * 0.5, BAY1_X,
                    f1_shutters=True, f3_juliette=True)
    # Rear (+Y, 3 bays)
    build_wing_wall(b, (CX1, Y1_1, 0), (-1, 0, 0), (0, 1, 0), -W1 * 0.5, W1 * 0.5, BAY1_X,
                    f1_shutters=False, f3_juliette=False)
    # West (-X, 5 bays, shutters on F1)
    build_wing_wall(b, (X1_0, CY1, 0), (0, -1, 0), (-1, 0, 0), -D1 * 0.5, D1 * 0.5, BAY1_Y,
                    f1_shutters=True, f3_juliette=False)
    # Inner East step return (+X, y in [-10.95, -8.05]) -> 1 clean tall window bay
    build_wing_wall(b, (X1_1, (Y1_0 + Y2_0) * 0.5, 0), (0, 1, 0), (1, 0, 0), -(Y2_0 - Y1_0) * 0.5, (Y2_0 - Y1_0) * 0.5, [0.0],
                    f1_shutters=False, f3_juliette=False)

    # ---- Ala 2 (East / +X wide main wing) ----
    # Front (-Y, 7 bays, grand doorway in bay 3, 2nd-floor timber verandah!)
    build_wing_wall(b, (CX2, Y2_0, 0), (1, 0, 0), (0, -1, 0), -W2 * 0.5, W2 * 0.5, BAY2_X,
                    f1_shutters=True, f3_juliette=True, front_door_bay=3, balcony_f2=True)
    # Rear (+Y, 7 bays, service door in bay 3)
    build_wing_wall(b, (CX2, Y2_1, 0), (-1, 0, 0), (0, 1, 0), -W2 * 0.5, W2 * 0.5, BAY2_X,
                    f1_shutters=False, f3_juliette=False, front_door_bay=3, balcony_f2=False)
    # East (+X, 4 bays, shutters on F1)
    build_wing_wall(b, (X2_1, CY2, 0), (0, 1, 0), (1, 0, 0), -D2 * 0.5, D2 * 0.5, BAY2_Y,
                    f1_shutters=True, f3_juliette=False)

    # Inner rear mini-step return between Y2_1 (10.40) and Y1_1 (10.70)
    b.box("stucco_warm", (X1_1 + 0.02, (Y2_1 + Y1_1) * 0.5, Z_F1_TOP * 0.5), (0.30, Y1_1 - Y2_1, Z_F1_TOP))
    b.box("stucco_cream", (X1_1 + 0.02, (Y2_1 + Y1_1) * 0.5, (Z_F1_TOP + Z_F2_TOP) * 0.5), (0.30, Y1_1 - Y2_1, Z_F2_TOP - Z_F1_TOP))
    b.box("clapboard_sage", (X1_1 + 0.02, (Y2_1 + Y1_1) * 0.5, (Z_F2_TOP + Z_EAVES) * 0.5), (0.30, Y1_1 - Y2_1, Z_EAVES - Z_F2_TOP))

    # Iconic Barrio Ingles verandah + central entrance canopy along Ala 2 front
    add_verandah_and_portico(b)

    # Hipped roofs over both wings + maritime watchtower + brick chimneys + corner downspouts
    build_hipped_roof(b, X1_0, X1_1 + 0.40, Y1_0, Y1_1, Z_EAVES, Z_EAVES + 3.15, overhang=0.62, axis="y")
    build_hipped_roof(b, X2_0 - 0.80, X2_1, Y2_0, Y2_1, Z_EAVES, Z_EAVES + 3.25, overhang=0.62, axis="x")
    add_maritime_watchtower(b)
    add_chimney(b, X1_0 + 3.6, Y1_1 - 3.6, Z_EAVES + 1.0, Z_EAVES + 4.05)
    add_chimney(b, X2_1 - 5.2, Y2_1 - 3.8, Z_EAVES + 1.0, Z_EAVES + 4.15)
    add_chimney(b, X2_0 + 5.6, Y2_1 - 3.8, Z_EAVES + 1.0, Z_EAVES + 4.05)

    for (dx, dy) in ((X1_0 - 0.08, Y1_0 - 0.08), (X1_0 - 0.08, Y1_1 + 0.08),
                     (X1_1 + 0.08, Y1_0 - 0.08), (X2_1 + 0.08, Y2_0 - 0.08), (X2_1 + 0.08, Y2_1 + 0.08)):
        b.cyl("iron", (dx, dy, 0.06), (dx, dy, Z_EAVES - 0.04), 0.055, segs=6)

    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    mesh = k50.finalize_and_export(
        b, MAT_SPECS, BUILDING_ID, EPOCH_KEY, W, H, D,
        "eic_1950_capitania.blend",
        open_mat_keys=("glass", "shutter_louver", "zinc_roof")
    )
    obj = bpy.data.objects.new("EIC_1950_Preview", mesh)
    bpy.context.scene.collection.objects.link(obj)

    cam = k50.setup_coquimbo_render((-40.0, -45.0, 10.5), (0.0, 0.0, 7.6), lens=35, samples=28)
    bpy.context.scene.render.resolution_x = 1280
    bpy.context.scene.render.resolution_y = 720
    bpy.context.scene.render.filepath = os.path.join(PREVIEW_DIR, "eic_1950_hero.png")
    bpy.ops.render.render(write_still=True)

    cam.location = Vector((36.0, 38.0, 10.5))
    cam.rotation_euler = (Vector((0.0, 0.0, 6.2)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.render.resolution_x = 960
    bpy.context.scene.render.resolution_y = 600
    bpy.context.scene.render.filepath = os.path.join(PREVIEW_DIR, "eic_1950_trasera.png")
    bpy.ops.render.render(write_still=True)

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(PREVIEW_DIR, "eic_1950_capitania.blend"))
    print("EIC_1950_DONE")


if __name__ == "__main__":
    build_eic_1950()
