"""
AncoRA - EIC 1980: Sede de Ingenieria / Edificio Tecnico y Administrativo Costero (Coquimbo anos 80)
100% original 3-storey stepped twin-wing Chilean 1980s exposed-concrete rationalist/brutalist building
sharing the exact calibrated footprint & bay rhythm of EIC 1950:
  Envelope (with 0.4 m margin each side & top):
    W = 43.6 m (x in [-21.80, +21.80])
    H = 12.9 m (z in [0.0, 12.9], ground strictly z=0.0 -> Unity y=-0.5000)
    D = 22.3 m (y in [-11.15, +11.15], Front = -Y Blender -> +Z Unity, patio norte / NNO)
  Ala 1 (West): x in [-21.80, -8.50], y in [-10.95, +10.70]
  Ala 2 (East): x in [-8.50, +21.80], y in [-8.05, +10.40]
  Front step at x = -8.50 (2.90 m projection of Ala 1).
"""

import bpy
import math
import os
import sys
from mathutils import Vector

PREVIEW_DIR = os.path.dirname(os.path.abspath(__file__))
if PREVIEW_DIR not in sys.path:
    sys.path.insert(0, PREVIEW_DIR)

import ancora_1980_kit as k80
import ancora_2000_kit as k2000

BUILDING_ID = "EIC"
EPOCH_KEY = "1980"
TEX_OUT = os.path.join(k80.REPO, f"Assets/AncoRA/Paseo/_Materiales/Edificios/{BUILDING_ID}/{EPOCH_KEY}/Texturas")
os.makedirs(TEX_OUT, exist_ok=True)

W, D, H = 43.6, 22.3, 12.9

X1_0, X1_1 = -21.80, -8.50
Y1_0, Y1_1 = -10.95, 10.70
W1, D1 = X1_1 - X1_0, Y1_1 - Y1_0
CX1, CY1 = (X1_0 + X1_1) * 0.5, (Y1_0 + Y1_1) * 0.5

X2_0, X2_1 = -8.50, 21.80
Y2_0, Y2_1 = -8.05, 10.40
W2, D2 = X2_1 - X2_0, Y2_1 - Y2_0
CX2, CY2 = (X2_0 + X2_1) * 0.5, (Y2_0 + Y2_1) * 0.5

WALL_T = 0.30
Z_GROUND = 0.0
Z_PLINTH = 0.85
Z_F1_TOP = 4.32
Z_F2_TOP = 8.20
Z_F3_TOP = 11.90
Z_PARAPET = 12.60

BAY1_X = [-3.90, 0.0, 3.90]
BAY1_Y = [-7.70, -3.85, 0.0, 3.85, 7.70]
BAY2_X = [-11.55, -7.70, -3.85, 0.0, 3.85, 7.70, 11.55]
BAY2_Y = [-5.85, -1.95, 1.95, 5.85]

MAT_SPECS = {
    "concrete":        dict(name="Concrete_EIC80",     color=[1, 1, 1, 1],            albedo="concrete_board_albedo.png",  normal="concrete_board_normal.png",  metallic=0.0,  roughness=0.86, normalScale=1.18, isGlass=False, emissive=[0, 0, 0]),
    "concrete_dark":   dict(name="Concrete_DarkEIC80", color=[1, 1, 1, 1],            albedo="concrete_slab_albedo.png",   normal="concrete_slab_normal.png",   metallic=0.0,  roughness=0.88, normalScale=1.12, isGlass=False, emissive=[0, 0, 0]),
    "brick_princesa":  dict(name="Brick_Princesa80",   color=[1, 1, 1, 1],            albedo="brick_princesa_albedo.png",  normal="brick_princesa_normal.png",  metallic=0.0,  roughness=0.85, normalScale=1.20, isGlass=False, emissive=[0, 0, 0]),
    "tile_slate":      dict(name="Tile_Slate80",       color=[1, 1, 1, 1],            albedo="tile_slate80_albedo.png",    normal="tile_slate80_normal.png",    metallic=0.08, roughness=0.36, normalScale=1.18, isGlass=False, emissive=[0, 0, 0]),
    "stucco_grey":     dict(name="Stucco_Grey80",      color=[1, 1, 1, 1],            albedo="stucco_grey80_albedo.png",   normal="stucco_grey80_normal.png",   metallic=0.0,  roughness=0.86, normalScale=0.92, isGlass=False, emissive=[0, 0, 0]),
    "terrazzo":        dict(name="Terrazzo_EIC80",     color=[1, 1, 1, 1],            albedo="terrazzo_plinth_albedo.png", normal="terrazzo_plinth_normal.png", metallic=0.0,  roughness=0.66, normalScale=1.05, isGlass=False, emissive=[0, 0, 0]),
    "zinc_roof":       dict(name="Zinc_Roof_EIC80",    color=[1, 1, 1, 1],            albedo="zinc_roof_80_albedo.png",    normal="zinc_roof_80_normal.png",    metallic=0.66, roughness=0.50, normalScale=1.20, isGlass=False, emissive=[0, 0, 0]),
    "alum_bronze":     dict(name="Alum_Bronze80",      color=[0.28, 0.23, 0.19, 1],   albedo="",                           normal="",                           metallic=0.58, roughness=0.38, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "alum_silver":     dict(name="Alum_Silver80",      color=[0.66, 0.67, 0.65, 1],   albedo="",                           normal="",                           metallic=0.62, roughness=0.36, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "flashing":        dict(name="Zinc_Coping80",      color=[0.54, 0.52, 0.49, 1],   albedo="",                           normal="",                           metallic=0.48, roughness=0.48, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "fascia_navy":     dict(name="Fascia_NavyEIC80",   color=[0.14, 0.24, 0.36, 1],   albedo="",                           normal="",                           metallic=0.14, roughness=0.48, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "fascia_ochre":    dict(name="Fascia_OchreEIC80",  color=[0.74, 0.46, 0.20, 1],   albedo="",                           normal="",                           metallic=0.0,  roughness=0.56, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "steel_dark":      dict(name="Steel_DarkEIC80",    color=[0.22, 0.24, 0.26, 1],   albedo="",                           normal="",                           metallic=0.58, roughness=0.46, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "glass":           dict(name="Glass_TintedEIC80",  color=[0.08, 0.16, 0.19, 1],   albedo="",                           normal="",                           metallic=0.22, roughness=0.05, normalScale=1.0,  isGlass=True,  emissive=[0, 0, 0]),
    "lantern_glow":    dict(name="Soffit_FluorEIC80",  color=[1.0, 0.94, 0.80, 1],    albedo="",                           normal="",                           metallic=0.0,  roughness=0.20, normalScale=1.0,  isGlass=False, emissive=[1.15, 1.05, 0.82]),
}

UV_SCALES = {
    "concrete": 0.34,
    "concrete_dark": 0.38,
    "brick_princesa": 0.70,
    "tile_slate": 0.85,
    "stucco_grey": 0.38,
    "terrazzo": 0.62,
    "zinc_roof": 0.60,
}


def gen_textures():
    k80.tex_exposed_concrete(TEX_OUT, "concrete_board", (0.205, 0.200, 0.188), (0.315, 0.308, 0.292),
                             panels_x=2, panels_y=2, streak_strength=0.30, seed=5201)
    k80.tex_exposed_concrete(TEX_OUT, "concrete_slab", (0.115, 0.114, 0.110), (0.192, 0.190, 0.182),
                             panels_x=3, panels_y=1, streak_strength=0.34, seed=5205)
    k80.tex_ladrillo_princesa(TEX_OUT, "brick_princesa", (0.235, 0.085, 0.048), (0.385, 0.150, 0.086),
                              mortar_c=(0.30, 0.285, 0.258), rows=14, cols=5, seed=5211)
    k80.tex_ceramic_tile(TEX_OUT, "tile_slate80", (0.055, 0.115, 0.130), (0.108, 0.195, 0.215),
                         mortar_c=(0.20, 0.20, 0.18), rows=12, cols=6, seed=5221)
    k80.tex_stucco_weathered(TEX_OUT, "stucco_grey80", (0.33, 0.322, 0.305), (0.46, 0.450, 0.425),
                             streak_strength=0.25, seed=5231)
    k80.tex_terrazzo_plinth(TEX_OUT, "terrazzo_plinth", (0.068, 0.072, 0.070), (0.135, 0.138, 0.134),
                            rows=4, cols=2, seed=5241)
    k80.tex_zinc_weathered(TEX_OUT, "zinc_roof_80", (0.15, 0.162, 0.175), (0.265, 0.278, 0.290),
                           rust_col=(0.24, 0.095, 0.040), rust_thresh=0.63, waves=10.0, vertical=True, seed=5251)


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


def add_strip_window(b, origin, axis_u, axis_n, u0, u1, z0, z1, mullions=3):
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    bo = Vector(origin)
    b.bf("concrete_dark", u0 - 0.05, u1 + 0.05, z0 - 0.10, z0 + 0.015, -0.24, 0.14, origin, axis_u, axis_n, skip_back=True)
    fw = 0.05
    b.bf("alum_bronze", u0, u1, z0, z0 + fw, -0.21, -0.07, origin, axis_u, axis_n, skip_back=True)
    b.bf("alum_bronze", u0, u1, z1 - fw, z1, -0.21, -0.07, origin, axis_u, axis_n, skip_back=True)
    b.bf("alum_bronze", u0, u0 + fw, z0, z1, -0.21, -0.07, origin, axis_u, axis_n, skip_back=True)
    b.bf("alum_bronze", u1 - fw, u1, z0, z1, -0.21, -0.07, origin, axis_u, axis_n, skip_back=True)
    b.quad("glass",
           bo + au * (u0 + fw) + az * (z0 + fw) + an * -0.155,
           bo + au * (u1 - fw) + az * (z0 + fw) + an * -0.155,
           bo + au * (u1 - fw) + az * (z1 - fw) + an * -0.155,
           bo + au * (u0 + fw) + az * (z1 - fw) + an * -0.155,
           uvs=[(0, 0), (max(1.0, (u1 - u0) / 1.5), 0), (max(1.0, (u1 - u0) / 1.5), 1), (0, 1)])
    zt = z0 + (z1 - z0) * 0.72
    b.bf("alum_bronze", u0 + fw, u1 - fw, zt - 0.025, zt + 0.025, -0.18, -0.095, origin, axis_u, axis_n, skip_back=True)
    for i in range(1, mullions):
        mu = u0 + i * ((u1 - u0) / mullions)
        b.bf("alum_bronze", mu - 0.025, mu + 0.025, z0 + fw, z1 - fw, -0.18, -0.088, origin, axis_u, axis_n, skip_back=True)


def add_ac_unit(b, origin, axis_u, axis_n, u, z, d_wall=0.0):
    b.bf("steel_dark", u - 0.30, u - 0.24, z - 0.20, z + 0.02, d_wall, d_wall + 0.36, origin, axis_u, axis_n, skip_back=True)
    b.bf("steel_dark", u + 0.24, u + 0.30, z - 0.20, z + 0.02, d_wall, d_wall + 0.36, origin, axis_u, axis_n, skip_back=True)
    b.bf("alum_silver", u - 0.36, u + 0.36, z + 0.02, z + 0.48, d_wall + 0.04, d_wall + 0.38, origin, axis_u, axis_n, skip_back=True)
    b.bf("steel_dark", u - 0.24, u + 0.08, z + 0.10, z + 0.40, d_wall + 0.37, d_wall + 0.40, origin, axis_u, axis_n, skip_back=True)


def build_wing_wall(b, origin, axis_u, axis_n, u_lo, u_hi, bay_us,
                    use_fins_upper=False, f2_tile=False, door_bay=None, is_front=False, add_ac=False):
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    bo = Vector(origin)
    holes_f1, holes_f2, holes_f3 = [], [], []
    for i, bu in enumerate(bay_us):
        bw = 2.65 if (u_hi - u_lo) > 5.0 else 1.55
        if door_bay is not None and i == door_bay:
            holes_f1.append(dict(u0=bu - 1.40, u1=bu + 1.40, z0=0.05, z1=3.55))
        else:
            holes_f1.append(dict(u0=bu - bw * 0.5, u1=bu + bw * 0.5, z0=1.22, z1=3.48))
        holes_f2.append(dict(u0=bu - bw * 0.5, u1=bu + bw * 0.5, z0=5.32, z1=7.46))
        holes_f3.append(dict(u0=bu - bw * 0.5, u1=bu + bw * 0.5, z0=9.16, z1=11.18))

    # Terrazzo plinth + exposed concrete structural walls + brick / tile spandrel panels
    wall_band(b, origin, axis_u, axis_n, u_lo, u_hi, "terrazzo", Z_GROUND, Z_PLINTH, -WALL_T, 0.05, holes_f1)
    wall_band(b, origin, axis_u, axis_n, u_lo, u_hi, "brick_princesa" if f2_tile else "stucco_grey", Z_PLINTH, Z_F1_TOP - 0.34, -WALL_T, 0.0, holes_f1)
    wall_band(b, origin, axis_u, axis_n, u_lo, u_hi, "tile_slate" if f2_tile else "brick_princesa", Z_F1_TOP, 5.32, -WALL_T, -0.02, holes_f2)
    wall_band(b, origin, axis_u, axis_n, u_lo, u_hi, "concrete", 5.32, Z_F2_TOP - 0.36, -WALL_T, 0.0, holes_f2)
    wall_band(b, origin, axis_u, axis_n, u_lo, u_hi, "tile_slate" if f2_tile else "stucco_grey", Z_F2_TOP, 9.16, -WALL_T, -0.02, holes_f3)
    wall_band(b, origin, axis_u, axis_n, u_lo, u_hi, "concrete", 9.16, Z_F3_TOP, -WALL_T, 0.0, holes_f3)

    # Strong expressed horizontal concrete floor slabs (rationalist horizontal reading!)
    for zb in (Z_F1_TOP, Z_F2_TOP):
        b.bf("concrete", u_lo - 0.14, u_hi + 0.14, zb - 0.36, zb + 0.06, -0.10, 0.24, origin, axis_u, axis_n)
        b.bf("concrete_dark", u_lo - 0.14, u_hi + 0.14, zb - 0.42, zb - 0.36, -0.08, 0.22, origin, axis_u, axis_n)

    # Solid parapet wall rising cleanly to Z_PARAPET (skip_back=False so roof side looks solid!)
    par_t = 0.34
    b.bf("concrete", u_lo - 0.08, u_hi + 0.08, Z_F3_TOP, Z_PARAPET, -par_t, 0.14, origin, axis_u, axis_n, skip_back=False)
    b.bf("flashing", u_lo - 0.14, u_hi + 0.14, Z_PARAPET, Z_PARAPET + 0.08, -par_t - 0.06, 0.20, origin, axis_u, axis_n, skip_back=False)

    # Institutional navy/ochre fascia accent stripe on front facades (clear of corner piers, zero Z-fighting or text!)
    if is_front:
        b.bf("fascia_navy", u_lo + 0.52, u_hi - 0.52, Z_F3_TOP + 0.10, Z_PARAPET - 0.10, 0.14, 0.22, origin, axis_u, axis_n, skip_back=True)
        b.bf("fascia_ochre", u_lo + 0.72, u_hi - 0.72, Z_F3_TOP + 0.22, Z_F3_TOP + 0.34, 0.21, 0.26, origin, axis_u, axis_n, skip_back=True)

    # Expressed vertical concrete structural piers at corners & between bays
    b.bf("concrete", u_lo - 0.06, u_lo + 0.48, Z_GROUND, Z_PARAPET, -0.06, 0.20, origin, axis_u, axis_n, skip_back=True)
    b.bf("concrete", u_hi - 0.48, u_hi + 0.06, Z_GROUND, Z_PARAPET, -0.06, 0.20, origin, axis_u, axis_n, skip_back=True)
    if len(bay_us) > 1:
        for i in range(len(bay_us) - 1):
            pu = (bay_us[i] + bay_us[i + 1]) * 0.5
            b.bf("concrete", pu - 0.20, pu + 0.20, Z_PLINTH, Z_F3_TOP, -0.04, 0.18, origin, axis_u, axis_n, skip_back=True)

    # Ribbon windows, doors, and vertical brutalist concrete quiebravistas
    for i, bu in enumerate(bay_us):
        h1 = holes_f1[i]
        if door_bay is not None and i == door_bay:
            # Double anodized aluminum glass university entrance
            u0, u1, z0, z1 = h1["u0"], h1["u1"], h1["z0"], h1["z1"]
            zt = z1 - 0.78
            b.bf("terrazzo", u0 - 0.75, u1 + 0.75, Z_GROUND, 0.18, -0.10, 2.25, origin, axis_u, axis_n, skip_back=True)
            b.bf("terrazzo", u0 - 0.55, u1 + 0.55, 0.18, 0.34, -0.10, 1.55, origin, axis_u, axis_n, skip_back=True)
            b.bf("alum_silver", u0, u1, zt - 0.04, zt + 0.04, -0.26, -0.14, origin, axis_u, axis_n)
            for dx in (u0 + 0.04, bu - 0.85, bu, bu + 0.85, u1 - 0.04):
                b.bf("alum_silver", dx - 0.032, dx + 0.032, z0, z1, -0.25, -0.15, origin, axis_u, axis_n)
            b.bf("alum_bronze", bu - 0.85, bu + 0.85, z0 + 0.02, z0 + 0.38, -0.24, -0.16, origin, axis_u, axis_n)
            b.bf("alum_silver", bu - 0.75, bu - 0.10, z0 + 0.98, z0 + 1.04, -0.16, -0.10, origin, axis_u, axis_n)
            b.bf("alum_silver", bu + 0.10, bu + 0.75, z0 + 0.98, z0 + 1.04, -0.16, -0.10, origin, axis_u, axis_n)
            b.quad("glass",
                   bo + au * (u0 + 0.04) + az * (z0 + 0.38) + an * -0.21,
                   bo + au * (u1 - 0.04) + az * (z0 + 0.38) + an * -0.21,
                   bo + au * (u1 - 0.04) + az * (z1 - 0.04) + an * -0.21,
                   bo + au * (u0 + 0.04) + az * (z1 - 0.04) + an * -0.21,
                   uvs=[(0, 0), (2.2, 0), (2.2, 1.8), (0, 1.8)])
        else:
            add_strip_window(b, origin, axis_u, axis_n, h1["u0"], h1["u1"], h1["z0"], h1["z1"], mullions=3 if (u_hi - u_lo) > 5 else 2)

        h2, h3 = holes_f2[i], holes_f3[i]
        add_strip_window(b, origin, axis_u, axis_n, h2["u0"], h2["u1"], h2["z0"], h2["z1"], mullions=3 if (u_hi - u_lo) > 5 else 2)
        add_strip_window(b, origin, axis_u, axis_n, h3["u0"], h3["u1"], h3["z0"], h3["z1"], mullions=3 if (u_hi - u_lo) > 5 else 2)

        # Brutalist projecting vertical concrete sun fins (quiebravistas) on sunny/key bays
        if use_fins_upper and i in (0, 1, len(bay_us) - 2, len(bay_us) - 1):
            for fi in range(3):
                fu = h2["u0"] + (h2["u1"] - h2["u0"]) * (fi + 0.5) / 3.0
                b.bf("concrete", fu - 0.06, fu + 0.06, Z_F1_TOP + 0.06, Z_F2_TOP - 0.42, 0.0, 0.48, origin, axis_u, axis_n)
                b.bf("concrete", fu - 0.06, fu + 0.06, Z_F2_TOP + 0.06, Z_F3_TOP, 0.0, 0.48, origin, axis_u, axis_n)
        if add_ac and i in (1, len(bay_us) - 2):
            add_ac_unit(b, origin, axis_u, axis_n, bu + 0.95, 4.55, d_wall=0.0)


def add_stair_tower_and_penthouse(b):
    """Signature 1980 perforated concrete breeze-block stair core anchoring the Ala 1/2 junction."""
    tx0, tx1 = X1_1 - 4.40, X1_1 + 0.15
    ty0, ty1 = Y1_0 - 0.25, Y1_0 + 4.35
    tcx, tcy = (tx0 + tx1) * 0.5, (ty0 + ty1) * 0.5
    tw, td = tx1 - tx0, ty1 - ty0
    tz_top = Z_PARAPET + 2.95
    # Concrete elevator/stair shaft core
    b.box("concrete", (tcx, tcy, (Z_F3_TOP + tz_top) * 0.5), (tw, td, tz_top - Z_F3_TOP))
    b.box("concrete_dark", (tcx, tcy, tz_top + 0.14), (tw + 0.48, td + 0.48, 0.28))
    b.box("flashing", (tcx, tcy, tz_top + 0.30), (tw + 0.54, td + 0.54, 0.06))
    # Iconic 3D perforated breeze-block lattice (celosia) spanning full stair shaft from terrazzo plinth to roof!
    cx_min, cx_max = tx0 + 0.60, tx1 - 0.60
    gy = Y1_0 - 0.22
    cz_bot, cz_top = Z_PLINTH, 14.85
    cz_mid, cz_h = (cz_bot + cz_top) * 0.5, cz_top - cz_bot
    b.box("concrete_dark", ((cx_min + cx_max) * 0.5, gy + 0.18, cz_mid), (cx_max - cx_min + 0.2, 0.12, cz_h))
    # Outer deep frame grounded onto terrazzo plinth
    b.box("concrete", (cx_min - 0.12, gy, cz_mid), (0.24, 0.48, cz_h + 0.20))
    b.box("concrete", (cx_max + 0.12, gy, cz_mid), (0.24, 0.48, cz_h + 0.20))
    b.box("concrete", ((cx_min + cx_max) * 0.5, gy, cz_bot + 0.08), (cx_max - cx_min + 0.48, 0.48, 0.18))
    b.box("concrete", ((cx_min + cx_max) * 0.5, gy, cz_top + 0.04), (cx_max - cx_min + 0.48, 0.48, 0.22))
    for i in range(4):
        gx = cx_min + (cx_max - cx_min) * (i + 0.5) / 4.0
        b.box("concrete", (gx, gy - 0.02, cz_mid), (0.11, 0.34, cz_h))
    for j in range(13):
        gz = cz_bot + 0.96 + j * 1.08
        if gz < cz_top - 0.25:
            b.box("concrete", ((cx_min + cx_max) * 0.5, gy - 0.02, gz), (cx_max - cx_min, 0.34, 0.10))

    # Rooftop mechanical penthouse on Ala 2 + twin galvanized water tanks + antenna mast
    px, py = CX2 + 5.2, CY2 + 1.8
    pw, pd, ph = 6.8, 5.2, 2.75
    b.box("stucco_grey", (px, py, Z_F3_TOP + ph * 0.5), (pw, pd, ph))
    b.box("concrete_dark", (px, py, Z_F3_TOP + ph + 0.12), (pw + 0.46, pd + 0.46, 0.24))
    b.box("flashing", (px, py, Z_F3_TOP + ph + 0.26), (pw + 0.52, pd + 0.52, 0.06))
    for li in range(5):
        lz = Z_F3_TOP + 1.1 + li * 0.18
        b.box("steel_dark", (px - 1.1, py - pd * 0.5 - 0.04, lz), (2.2, 0.09, 0.07))
        b.box("steel_dark", (px + 0.8, py + pd * 0.5 + 0.04, lz), (2.2, 0.09, 0.07))
    b.box("steel_dark", (px + 1.85, py - pd * 0.5 - 0.04, Z_F3_TOP + 1.10), (0.95, 0.08, 2.15))

    # Twin elevated galvanized water tanks on Ala 2 left-rear
    for tx in (CX2 - 7.8, CX2 - 5.2):
        ty = CY2 + 2.6
        for sx in (-0.68, 0.68):
            for sy in (-0.68, 0.68):
                b.cyl("steel_dark", (tx + sx, ty + sy, Z_F3_TOP + 0.05), (tx + sx, ty + sy, Z_F3_TOP + 1.25), 0.06, segs=4)
        b.box("steel_dark", (tx, ty, Z_F3_TOP + 1.25), (1.58, 1.58, 0.10))
        b.cyl("flashing", (tx, ty, Z_F3_TOP + 1.30), (tx, ty, Z_F3_TOP + 2.95), 0.90, 0.90, segs=12, cap=True)
        for hz in (Z_F3_TOP + 1.65, Z_F3_TOP + 2.15, Z_F3_TOP + 2.65):
            b.cyl("steel_dark", (tx, ty, hz), (tx, ty, hz + 0.05), 0.925, 0.925, segs=12)
        b.cyl("zinc_roof", (tx, ty, Z_F3_TOP + 2.95), (tx, ty, Z_F3_TOP + 3.24), 0.96, 0.10, segs=12, cap=True)

    # Slim TV/radio communications antenna atop stair tower
    ax, ay = tcx - 1.1, tcy + 1.1
    b.cyl("steel_dark", (ax, ay, tz_top + 0.30), (ax, ay, tz_top + 3.15), 0.04, 0.024, segs=6)
    for cz, cl in ((tz_top + 2.25, 1.30), (tz_top + 2.65, 0.95), (tz_top + 3.00, 0.65)):
        b.box("alum_silver", (ax, ay, cz), (cl, 0.03, 0.03))


def add_cantilever_portico(b):
    """Bold 1980s cantilevered concrete entrance canopy slab + paired piloti columns on Ala 2 front."""
    pc0, pc1 = CX2 - 4.40, CX2 + 4.40
    py0, py1 = Y2_0 - 2.65, Y2_0 + 0.04
    b.box("concrete", ((pc0 + pc1) * 0.5, (py0 + py1) * 0.5, 4.18), (pc1 - pc0, py1 - py0, 0.44))
    b.box("fascia_navy", ((pc0 + pc1) * 0.5, py0 - 0.04, 4.22), (pc1 - pc0 + 0.06, 0.10, 0.36))
    b.box("fascia_ochre", ((pc0 + pc1) * 0.5, py0 - 0.07, 4.08), (pc1 - pc0 - 0.40, 0.06, 0.10))
    # Paired cylindrical concrete piloti columns on terrazzo pads
    for px in (pc0 + 0.65, pc1 - 0.65):
        b.box("terrazzo", (px, py0 + 0.55, 0.25), (0.64, 0.64, 0.50))
        b.cyl("concrete", (px, py0 + 0.55, 0.48), (px, py0 + 0.55, 3.98), 0.24, segs=10)
    # Recessed fluorescent soffit strip under canopy
    b.box("lantern_glow", (CX2, (py0 + py1) * 0.5, 3.95), (3.8, 0.32, 0.05))


def build_eic_1980():
    gen_textures()
    mats = k2000.make_preview_mats(MAT_SPECS, TEX_OUT)
    b = k80.OptBuilder(mats, uv_scales=UV_SCALES)

    # ---- Ala 1 (West / -X) ----
    build_wing_wall(b, (CX1, Y1_0, 0), (1, 0, 0), (0, -1, 0), -W1 * 0.5, W1 * 0.5, BAY1_X,
                    use_fins_upper=True, f2_tile=False, is_front=True)
    build_wing_wall(b, (CX1, Y1_1, 0), (-1, 0, 0), (0, 1, 0), -W1 * 0.5, W1 * 0.5, BAY1_X,
                    use_fins_upper=False, f2_tile=False, add_ac=True)
    build_wing_wall(b, (X1_0, CY1, 0), (0, -1, 0), (-1, 0, 0), -D1 * 0.5, D1 * 0.5, BAY1_Y,
                    use_fins_upper=True, f2_tile=False, add_ac=True)
    build_wing_wall(b, (X1_1, (Y1_0 + Y2_0) * 0.5, 0), (0, 1, 0), (1, 0, 0), -(Y2_0 - Y1_0) * 0.5, (Y2_0 - Y1_0) * 0.5, [0.0],
                    use_fins_upper=False, f2_tile=True)

    # ---- Ala 2 (East / +X) ----
    build_wing_wall(b, (CX2, Y2_0, 0), (1, 0, 0), (0, -1, 0), -W2 * 0.5, W2 * 0.5, BAY2_X,
                    use_fins_upper=True, f2_tile=True, door_bay=3, is_front=True)
    build_wing_wall(b, (CX2, Y2_1, 0), (-1, 0, 0), (0, 1, 0), -W2 * 0.5, W2 * 0.5, BAY2_X,
                    use_fins_upper=False, f2_tile=True, door_bay=3, add_ac=True)
    build_wing_wall(b, (X2_1, CY2, 0), (0, 1, 0), (1, 0, 0), -D2 * 0.5, D2 * 0.5, BAY2_Y,
                    use_fins_upper=True, f2_tile=True, add_ac=True)

    # Inner rear mini-step closure
    b.box("concrete", (X1_1 + 0.02, (Y2_1 + Y1_1) * 0.5, Z_PARAPET * 0.5), (0.30, Y1_1 - Y2_1, Z_PARAPET))

    # Flat zinc roof decks seated behind parapets (facing +Z upward)
    b.quad("zinc_roof", (X1_0 + 0.25, Y1_0 + 0.25, Z_F3_TOP + 0.04), (X1_1 - 0.15, Y1_0 + 0.25, Z_F3_TOP + 0.04),
           (X1_1 - 0.15, Y1_1 - 0.25, Z_F3_TOP + 0.04), (X1_0 + 0.25, Y1_1 - 0.25, Z_F3_TOP + 0.04), uvs=[(0, 0), (6, 0), (6, 10), (0, 10)])
    b.quad("zinc_roof", (X2_0 - 0.15, Y2_0 + 0.25, Z_F3_TOP + 0.04), (X2_1 - 0.25, Y2_0 + 0.25, Z_F3_TOP + 0.04),
           (X2_1 - 0.25, Y2_1 - 0.25, Z_F3_TOP + 0.04), (X2_0 - 0.15, Y2_1 - 0.25, Z_F3_TOP + 0.04), uvs=[(0, 0), (14, 0), (14, 9), (0, 9)])

    add_cantilever_portico(b)
    add_stair_tower_and_penthouse(b)

    for (dx, dy) in ((X1_0 - 0.08, Y1_0 - 0.08), (X1_0 - 0.08, Y1_1 + 0.08),
                     (X1_1 + 0.08, Y1_0 - 0.08), (X2_1 + 0.08, Y2_0 - 0.08), (X2_1 + 0.08, Y2_1 + 0.08)):
        b.cyl("flashing", (dx, dy, 0.06), (dx, dy, Z_F3_TOP + 0.05), 0.058, segs=6)

    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    mesh = k80.finalize_and_export(
        b, MAT_SPECS, BUILDING_ID, EPOCH_KEY, W, H, D,
        "eic_1980_instituto.blend",
        open_mat_keys=("glass", "zinc_roof")
    )
    obj = bpy.data.objects.new("EIC_1980_Preview", mesh)
    bpy.context.scene.collection.objects.link(obj)

    cam = k80.setup_coquimbo_render((-41.0, -46.0, 10.5), (0.0, 0.0, 7.2), lens=35, samples=28)
    bpy.context.scene.render.resolution_x = 1280
    bpy.context.scene.render.resolution_y = 720
    bpy.context.scene.render.filepath = os.path.join(PREVIEW_DIR, "eic_1980_hero.png")
    bpy.ops.render.render(write_still=True)

    cam.location = Vector((36.0, 38.0, 10.5))
    cam.rotation_euler = (Vector((0.0, 0.0, 6.2)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.render.resolution_x = 960
    bpy.context.scene.render.resolution_y = 600
    bpy.context.scene.render.filepath = os.path.join(PREVIEW_DIR, "eic_1980_trasera.png")
    bpy.ops.render.render(write_still=True)

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(PREVIEW_DIR, "eic_1980_instituto.blend"))
    print("EIC_1980_DONE")


if __name__ == "__main__":
    build_eic_1980()
