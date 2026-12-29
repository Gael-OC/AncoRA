"""
AncoRA - EIC 2000: Facultad de Ingenieria Modernizada / Campus Costero (Coquimbo anos 2000)
100% original 3-storey stepped twin-wing early-2000s heritage renovation & contemporary expansion
sharing the exact calibrated footprint & bay rhythm of EIC 1950 and 1980:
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

import ancora_2000_kit as kit

BUILDING_ID = "EIC"
EPOCH_KEY = "2000"
TEX_OUT = os.path.join(kit.REPO, f"Assets/AncoRA/Paseo/_Materiales/Edificios/{BUILDING_ID}/{EPOCH_KEY}/Texturas")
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
    "granite_dark":   dict(name="Granite_DarkEIC00",  color=[1, 1, 1, 1],            albedo="granite_dark_albedo.png",    normal="granite_dark_normal.png",    metallic=0.0,  roughness=0.56, normalScale=0.95, isGlass=False, emissive=[0, 0, 0]),
    "brick_restored": dict(name="Brick_RestoredEIC00",color=[1, 1, 1, 1],            albedo="brick_restored_albedo.png",  normal="brick_restored_normal.png",  metallic=0.0,  roughness=0.80, normalScale=1.10, isGlass=False, emissive=[0, 0, 0]),
    "concrete_clean": dict(name="Concrete_CleanEIC00",color=[1, 1, 1, 1],            albedo="concrete_clean_albedo.png",  normal="concrete_clean_normal.png",  metallic=0.0,  roughness=0.76, normalScale=0.90, isGlass=False, emissive=[0, 0, 0]),
    "acm_silver":     dict(name="ACM_SilverEIC00",    color=[1, 1, 1, 1],            albedo="acm_silver_albedo.png",      normal="acm_silver_normal.png",      metallic=0.62, roughness=0.32, normalScale=1.05, isGlass=False, emissive=[0, 0, 0]),
    "acm_cobalt":     dict(name="ACM_CobaltEIC00",    color=[1, 1, 1, 1],            albedo="acm_cobalt_albedo.png",      normal="acm_cobalt_normal.png",      metallic=0.50, roughness=0.34, normalScale=1.05, isGlass=False, emissive=[0, 0, 0]),
    "wood_varnish":   dict(name="Wood_VarnishEIC00",  color=[1, 1, 1, 1],            albedo="wood_varnish_albedo.png",    normal="wood_varnish_normal.png",    metallic=0.0,  roughness=0.38, normalScale=0.88, isGlass=False, emissive=[0, 0, 0]),
    "zinc_roof":      dict(name="Zinc_StandingEIC00", color=[1, 1, 1, 1],            albedo="zinc_standing_albedo.png",   normal="zinc_standing_normal.png",   metallic=0.74, roughness=0.36, normalScale=1.15, isGlass=False, emissive=[0, 0, 0]),
    "steel_charcoal": dict(name="Steel_CharcoalEIC00",color=[0.16, 0.18, 0.21, 1],   albedo="",                           normal="",                           metallic=0.46, roughness=0.40, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "alum_anodized":  dict(name="Alum_AnodizedEIC00", color=[0.70, 0.72, 0.74, 1],   albedo="",                           normal="",                           metallic=0.68, roughness=0.30, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "brass_trim":     dict(name="Brass_AccentEIC00",  color=[0.74, 0.58, 0.30, 1],   albedo="",                           normal="",                           metallic=0.84, roughness=0.28, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "sign_navy":      dict(name="Panel_NavyEIC00",    color=[0.13, 0.21, 0.33, 1],   albedo="",                           normal="",                           metallic=0.24, roughness=0.32, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "flashing":       dict(name="Zinc_FlashingEIC00", color=[0.44, 0.46, 0.48, 1],   albedo="",                           normal="",                           metallic=0.62, roughness=0.40, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "glass":          dict(name="Glass_CurtainEIC00", color=[0.05, 0.11, 0.16, 1],   albedo="",                           normal="",                           metallic=0.22, roughness=0.05, normalScale=1.0,  isGlass=True,  emissive=[0, 0, 0]),
    "lantern_glow":   dict(name="Sconce_WarmEIC00",   color=[1.0, 0.90, 0.70, 1],    albedo="",                           normal="",                           metallic=0.0,  roughness=0.18, normalScale=1.0,  isGlass=False, emissive=[1.25, 0.96, 0.58]),
}

UV_SCALES = {
    "granite_dark": 0.55,
    "brick_restored": 0.68,
    "concrete_clean": 0.35,
    "acm_silver": 0.36,
    "acm_cobalt": 0.38,
    "wood_varnish": 0.80,
    "zinc_roof": 0.58,
}


def gen_textures():
    kit.tex_dark_granite(TEX_OUT, "granite_dark", (0.055, 0.060, 0.066), (0.098, 0.105, 0.114), rows=4, cols=2, seed=5301)
    kit.tex_brick_restored(TEX_OUT, "brick_restored", (0.20, 0.068, 0.038), (0.35, 0.128, 0.070),
                           mortar_c=(0.35, 0.33, 0.29), rows=12, cols=4, seed=5311)
    kit.tex_concrete_clean(TEX_OUT, "concrete_clean", (0.32, 0.322, 0.315), (0.43, 0.430, 0.418), panels_x=2, panels_y=2, seed=5321)
    kit.tex_acm_panel(TEX_OUT, "acm_silver", (0.31, 0.33, 0.35), (0.42, 0.44, 0.46), cols=2, rows=4, joint_dark=0.34, seed=5331)
    kit.tex_acm_panel(TEX_OUT, "acm_cobalt", (0.075, 0.145, 0.245), (0.118, 0.205, 0.330), cols=2, rows=2, joint_dark=0.40, seed=5341)
    kit.tex_wood_varnished(TEX_OUT, "wood_varnish", (0.14, 0.062, 0.024), (0.26, 0.125, 0.050), planks=6, horizontal=False, seed=5351)
    kit.tex_standing_seam_zinc(TEX_OUT, "zinc_standing", (0.068, 0.082, 0.098), (0.122, 0.142, 0.162), seams=8, seed=5361)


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


def add_modern_window(b, origin, axis_u, axis_n, u0, u1, z0, z1, mullions=3, brise_soleil=False):
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    bo = Vector(origin)
    b.bf("steel_charcoal", u0 - 0.05, u1 + 0.05, z0 - 0.09, z0 + 0.015, -0.24, 0.14, origin, axis_u, axis_n, skip_back=True)
    fw = 0.05
    b.bf("steel_charcoal", u0, u1, z0, z0 + fw, -0.22, -0.07, origin, axis_u, axis_n, skip_back=True)
    b.bf("steel_charcoal", u0, u1, z1 - fw, z1, -0.22, -0.07, origin, axis_u, axis_n, skip_back=True)
    b.bf("steel_charcoal", u0, u0 + fw, z0, z1, -0.22, -0.07, origin, axis_u, axis_n, skip_back=True)
    b.bf("steel_charcoal", u1 - fw, u1, z0, z1, -0.22, -0.07, origin, axis_u, axis_n, skip_back=True)
    b.quad("glass",
           bo + au * (u0 + fw) + az * (z0 + fw) + an * -0.155,
           bo + au * (u1 - fw) + az * (z0 + fw) + an * -0.155,
           bo + au * (u1 - fw) + az * (z1 - fw) + an * -0.155,
           bo + au * (u0 + fw) + az * (z1 - fw) + an * -0.155,
           uvs=[(0, 0), (max(1.0, (u1 - u0) / 1.5), 0), (max(1.0, (u1 - u0) / 1.5), 1), (0, 1)])
    zt = z0 + (z1 - z0) * 0.70
    b.bf("alum_anodized", u0 + fw, u1 - fw, zt - 0.024, zt + 0.024, -0.18, -0.09, origin, axis_u, axis_n, skip_back=True)
    for i in range(1, mullions):
        mu = u0 + i * ((u1 - u0) / mullions)
        b.bf("steel_charcoal", mu - 0.024, mu + 0.024, z0 + fw, z1 - fw, -0.18, -0.088, origin, axis_u, axis_n, skip_back=True)
    if brise_soleil:
        # Sleek horizontal anodized aluminum sunshade blades across window head
        for dz in (-0.02, 0.14):
            b.bf("alum_anodized", u0 - 0.06, u1 + 0.06, z1 + dz, z1 + dz + 0.045, 0.02, 0.56, origin, axis_u, axis_n)
        for us in (u0, u1):
            b.bf("steel_charcoal", us - 0.025, us + 0.025, z1 - 0.04, z1 + 0.20, 0.0, 0.56, origin, axis_u, axis_n)


def add_timber_louvers(b, origin, axis_u, axis_n, u0, u1, z0, z1, n_slats=5):
    b.bf("steel_charcoal", u0 - 0.03, u1 + 0.03, z0, z0 + 0.05, 0.08, 0.34, origin, axis_u, axis_n)
    b.bf("steel_charcoal", u0 - 0.03, u1 + 0.03, z1 - 0.05, z1, 0.08, 0.34, origin, axis_u, axis_n)
    for i in range(n_slats):
        us = u0 + (u1 - u0) * (i + 0.5) / n_slats
        b.bf("wood_varnish", us - 0.032, us + 0.032, z0 + 0.05, z1 - 0.05, 0.11, 0.31, origin, axis_u, axis_n)


def build_wing_wall(b, origin, axis_u, axis_n, u_lo, u_hi, bay_us,
                    door_bay=None, is_front=False, timber_accent_bays=(), sunshades=False, skip_curtain_bay=None):
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    bo = Vector(origin)
    holes_f1, holes_f2, holes_f3 = [], [], []
    for i, bu in enumerate(bay_us):
        bw = 2.75 if (u_hi - u_lo) > 5.0 else 1.55
        if door_bay is not None and i == door_bay:
            holes_f1.append(dict(u0=bu - 1.50, u1=bu + 1.50, z0=0.05, z1=3.62))
        elif skip_curtain_bay == i:
            holes_f1.append(dict(u0=bu - 1.45, u1=bu + 1.45, z0=0.10, z1=Z_F1_TOP - 0.18))
            holes_f2.append(dict(u0=bu - 1.45, u1=bu + 1.45, z0=Z_F1_TOP + 0.18, z1=Z_F2_TOP - 0.18))
            holes_f3.append(dict(u0=bu - 1.45, u1=bu + 1.45, z0=Z_F2_TOP + 0.18, z1=Z_F3_TOP - 0.18))
            continue
        else:
            holes_f1.append(dict(u0=bu - bw * 0.5, u1=bu + bw * 0.5, z0=1.18, z1=3.50))
        holes_f2.append(dict(u0=bu - bw * 0.5, u1=bu + bw * 0.5, z0=5.18, z1=7.48))
        holes_f3.append(dict(u0=bu - bw * 0.5, u1=bu + bw * 0.5, z0=9.06, z1=11.18))

    # Honed dark basalt granite plinth + restored brick F1 + crisp concrete F2 + silver/cobalt ACM F3
    wall_band(b, origin, axis_u, axis_n, u_lo, u_hi, "granite_dark", Z_GROUND, Z_PLINTH, -WALL_T, 0.05, holes_f1)
    wall_band(b, origin, axis_u, axis_n, u_lo, u_hi, "brick_restored", Z_PLINTH, Z_F1_TOP - 0.28, -WALL_T, 0.0, holes_f1)
    wall_band(b, origin, axis_u, axis_n, u_lo, u_hi, "acm_cobalt", Z_F1_TOP, 5.18, -WALL_T, -0.02, holes_f2)
    wall_band(b, origin, axis_u, axis_n, u_lo, u_hi, "concrete_clean", 5.18, Z_F2_TOP - 0.28, -WALL_T, 0.0, holes_f2)
    wall_band(b, origin, axis_u, axis_n, u_lo, u_hi, "acm_cobalt", Z_F2_TOP, 9.06, -WALL_T, -0.02, holes_f3)
    wall_band(b, origin, axis_u, axis_n, u_lo, u_hi, "acm_silver", 9.06, Z_F3_TOP, -WALL_T, 0.0, holes_f3)

    # Crisp contemporary precast slab bands + dark aluminum drip edge
    for zb in (Z_F1_TOP, Z_F2_TOP):
        b.bf("concrete_clean", u_lo - 0.14, u_hi + 0.14, zb - 0.28, zb + 0.06, -0.08, 0.22, origin, axis_u, axis_n)
        b.bf("steel_charcoal", u_lo - 0.15, u_hi + 0.15, zb + 0.06, zb + 0.10, -0.06, 0.24, origin, axis_u, axis_n)

    # Solid parapet wall rising cleanly to Z_PARAPET (skip_back=False!)
    par_t = 0.34
    b.bf("acm_silver", u_lo - 0.08, u_hi + 0.08, Z_F3_TOP, Z_PARAPET, -par_t, 0.14, origin, axis_u, axis_n, skip_back=False)
    b.bf("flashing", u_lo - 0.14, u_hi + 0.14, Z_PARAPET, Z_PARAPET + 0.08, -par_t - 0.06, 0.20, origin, axis_u, axis_n, skip_back=False)

    # Subtle cobalt ACM frieze band across upper front parapet (zero text!)
    if is_front:
        b.bf("acm_cobalt", u_lo + 0.30, u_hi - 0.30, Z_F3_TOP + 0.12, Z_PARAPET - 0.10, 0.12, 0.20, origin, axis_u, axis_n, skip_back=True)

    # Clean silver ACM corner pilasters & slim precast dividers
    b.bf("acm_silver", u_lo - 0.06, u_lo + 0.44, Z_PLINTH, Z_PARAPET, -0.06, 0.18, origin, axis_u, axis_n, skip_back=True)
    b.bf("acm_silver", u_hi - 0.44, u_hi + 0.06, Z_PLINTH, Z_PARAPET, -0.06, 0.18, origin, axis_u, axis_n, skip_back=True)
    if len(bay_us) > 1:
        for i in range(len(bay_us) - 1):
            pu = (bay_us[i] + bay_us[i + 1]) * 0.5
            b.bf("concrete_clean", pu - 0.18, pu + 0.18, Z_PLINTH, Z_F3_TOP, -0.04, 0.16, origin, axis_u, axis_n, skip_back=True)
            if is_front and i % 2 == 0:
                kit.add_wall_sconce(b, origin, axis_u, axis_n, pu, 2.38, d_wall=0.16, mat_body="steel_charcoal")

    for i, bu in enumerate(bay_us):
        h1, h2, h3 = holes_f1[i], holes_f2[i], holes_f3[i]
        if skip_curtain_bay == i:
            # Triple-height curtain wall atrium glazing (rendered with projecting mullions)
            for hh in (h1, h2, h3):
                b.quad("glass",
                       bo + au * hh["u0"] + az * hh["z0"] + an * -0.08,
                       bo + au * hh["u1"] + az * hh["z0"] + an * -0.08,
                       bo + au * hh["u1"] + az * hh["z1"] + an * -0.08,
                       bo + au * hh["u0"] + az * hh["z1"] + an * -0.08,
                       uvs=[(0, 0), (2, 0), (2, 2), (0, 2)])
                for mi in range(3):
                    mu = hh["u0"] + (hh["u1"] - hh["u0"]) * mi / 2.0
                    b.bf("steel_charcoal", mu - 0.035, mu + 0.035, hh["z0"], hh["z1"], -0.14, 0.06, origin, axis_u, axis_n)
                # Horizontal anodized transoms for architectural curtain-wall rhythm
                for frac in (0.36, 0.72):
                    tz = hh["z0"] + (hh["z1"] - hh["z0"]) * frac
                    b.bf("alum_anodized", hh["u0"], hh["u1"], tz - 0.028, tz + 0.028, -0.13, 0.04, origin, axis_u, axis_n)
            continue

        if door_bay is not None and i == door_bay:
            # Contemporary glazed steel university entry vestibule + granite steps + blank navy/brass sign
            u0, u1, z0, z1 = h1["u0"], h1["u1"], h1["z0"], h1["z1"]
            zt = z1 - 0.78
            b.bf("granite_dark", u0 - 0.85, u1 + 0.85, Z_GROUND, 0.16, -0.10, 2.50, origin, axis_u, axis_n, skip_back=True)
            b.bf("granite_dark", u0 - 0.60, u1 + 0.60, 0.16, 0.30, -0.10, 1.75, origin, axis_u, axis_n, skip_back=True)
            b.bf("steel_charcoal", u0 - 0.08, u0 + 0.06, z0, z1 + 0.12, -0.26, 0.22, origin, axis_u, axis_n, skip_back=True)
            b.bf("steel_charcoal", u1 - 0.06, u1 + 0.08, z0, z1 + 0.12, -0.26, 0.22, origin, axis_u, axis_n, skip_back=True)
            b.bf("steel_charcoal", u0 - 0.08, u1 + 0.08, z1 - 0.04, z1 + 0.12, -0.26, 0.22, origin, axis_u, axis_n, skip_back=True)
            b.bf("steel_charcoal", u0, u1, zt - 0.04, zt + 0.04, -0.24, -0.10, origin, axis_u, axis_n)
            for dx in (bu - 0.88, bu, bu + 0.88):
                b.bf("alum_anodized", dx - 0.032, dx + 0.032, z0, zt, -0.24, -0.14, origin, axis_u, axis_n)
            b.bf("wood_varnish", bu - 0.84, bu + 0.84, z0 + 0.02, z0 + 0.34, -0.22, -0.16, origin, axis_u, axis_n)
            b.bf("brass_trim", bu - 0.16, bu - 0.10, 1.05, 1.48, -0.14, -0.07, origin, axis_u, axis_n)
            b.bf("brass_trim", bu + 0.10, bu + 0.16, 1.05, 1.48, -0.14, -0.07, origin, axis_u, axis_n)
            b.quad("glass",
                   bo + au * (u0 + 0.06) + az * (z0 + 0.34) + an * -0.20,
                   bo + au * (u1 - 0.06) + az * (z0 + 0.34) + an * -0.20,
                   bo + au * (u1 - 0.06) + az * (z1 - 0.04) + an * -0.20,
                   bo + au * (u0 + 0.06) + az * (z1 - 0.04) + an * -0.20,
                   uvs=[(0, 0), (2.2, 0), (2.2, 1.8), (0, 1.8)])
            # Blank architectural navy/brass signboard above vestibule
            b.bf("brass_trim", u0 - 0.18, u1 + 0.18, Z_F1_TOP - 0.72, Z_F1_TOP - 0.16, 0.02, 0.12, origin, axis_u, axis_n)
            b.bf("sign_navy", u0 - 0.10, u1 + 0.10, Z_F1_TOP - 0.65, Z_F1_TOP - 0.23, 0.10, 0.15, origin, axis_u, axis_n, skip_back=True)
        else:
            add_modern_window(b, origin, axis_u, axis_n, h1["u0"], h1["u1"], h1["z0"], h1["z1"],
                              mullions=3 if (u_hi - u_lo) > 5 else 2, brise_soleil=False)

        add_modern_window(b, origin, axis_u, axis_n, h2["u0"], h2["u1"], h2["z0"], h2["z1"],
                          mullions=3 if (u_hi - u_lo) > 5 else 2, brise_soleil=sunshades)
        add_modern_window(b, origin, axis_u, axis_n, h3["u0"], h3["u1"], h3["z0"], h3["z1"],
                          mullions=3 if (u_hi - u_lo) > 5 else 2, brise_soleil=sunshades)

        if i in timber_accent_bays:
            # Warm vertical varnished coigue timber louver screens flanking bay sides (echoes Barrio Ingles wood)
            add_timber_louvers(b, origin, axis_u, axis_n, h2["u0"] - 0.42, h2["u0"] + 0.34, h2["z0"], h2["z1"], n_slats=4)
            add_timber_louvers(b, origin, axis_u, axis_n, h3["u1"] - 0.34, h3["u1"] + 0.42, h3["z0"], h3["z1"], n_slats=4)


def add_tension_canopy(b):
    """Signature early-2000s steel-and-glass tension-rod entrance canopy on Ala 2 front."""
    pc0, pc1 = CX2 - 4.70, CX2 + 4.70
    py0, py1 = Y2_0 - 2.95, Y2_0 + 0.04
    zc = 4.18
    # Perimeter charcoal steel fascia frame + glazed roof panel
    b.box("steel_charcoal", ((pc0 + pc1) * 0.5, py0 + 0.06, zc), (pc1 - pc0, 0.14, 0.18))
    b.box("steel_charcoal", ((pc0 + pc1) * 0.5, py1 - 0.04, zc), (pc1 - pc0, 0.12, 0.18))
    for px in (pc0 + 0.08, CX2 - 1.55, CX2 + 1.55, pc1 - 0.08):
        b.box("steel_charcoal", (px, (py0 + py1) * 0.5, zc), (0.10, py1 - py0, 0.15))
    b.quad("glass", (pc0 + 0.12, py0 + 0.12, zc + 0.06), (pc1 - 0.12, py0 + 0.12, zc + 0.06),
           (pc1 - 0.12, py1 - 0.08, zc + 0.06), (pc0 + 0.12, py1 - 0.08, zc + 0.06), uvs=[(0, 0), (4, 0), (4, 1.5), (0, 1.5)])
    # Diagonal stainless tension tie-rods anchored up into F2 precast slab edge
    for tx in (pc0 + 0.25, CX2 - 1.55, CX2 + 1.55, pc1 - 0.25):
        b.cyl("alum_anodized", (tx, py0 + 0.38, zc + 0.08), (tx, Y2_0 + 0.02, Z_F1_TOP + 2.45), 0.028, segs=6)
    # Warm slim soffit strip lighting along entrance underside
    b.box("lantern_glow", (CX2, Y2_0 - 1.25, zc - 0.09), (3.4, 0.22, 0.04))


def add_atrium_lantern_and_skylights(b):
    """Contemporary glazed atrium lantern echoing 1950 watchtower + 1980 stair core, plus Zincalum skylights."""
    tx0, tx1 = X1_1 - 4.45, X1_1 + 0.15
    ty0, ty1 = Y1_0 + 0.35, Y1_0 + 5.15
    tcx, tcy = (tx0 + tx1) * 0.5, (ty0 + ty1) * 0.5
    tw, td = tx1 - tx0, ty1 - ty0
    tz0 = Z_F3_TOP + 0.20
    tz1 = Z_PARAPET + 3.15
    # Solid lower ACM collar recessed behind parapet + reflective curtain-wall lantern cube
    b.box("acm_cobalt", (tcx, tcy, tz0 + 0.45), (tw, td, 0.90))
    gz0 = tz0 + 0.90
    b.quad("glass", (tx0, ty0, gz0), (tx1, ty0, gz0), (tx1, ty0, tz1), (tx0, ty0, tz1), uvs=[(0, 0), (2.5, 0), (2.5, 1.4), (0, 1.4)])
    b.quad("glass", (tx1, ty1, gz0), (tx0, ty1, gz0), (tx0, ty1, tz1), (tx1, ty1, tz1), uvs=[(0, 0), (2.5, 0), (2.5, 1.4), (0, 1.4)])
    b.quad("glass", (tx1, ty0, gz0), (tx1, ty1, gz0), (tx1, ty1, tz1), (tx1, ty0, tz1), uvs=[(0, 0), (2.5, 0), (2.5, 1.4), (0, 1.4)])
    b.quad("glass", (tx0, ty1, gz0), (tx0, ty0, gz0), (tx0, ty0, tz1), (tx0, ty1, tz1), uvs=[(0, 0), (2.5, 0), (2.5, 1.4), (0, 1.4)])
    # Crisp charcoal steel corner columns & vertical mullions
    for sx in (tx0, tx1):
        for sy in (ty0, ty1):
            b.box("steel_charcoal", (sx, sy, (gz0 + tz1) * 0.5), (0.18, 0.18, tz1 - gz0))
    for i in (1, 2):
        mx = tx0 + tw * i / 3.0
        my = ty0 + td * i / 3.0
        b.box("steel_charcoal", (mx, ty0, (gz0 + tz1) * 0.5), (0.07, 0.10, tz1 - gz0))
        b.box("steel_charcoal", (mx, ty1, (gz0 + tz1) * 0.5), (0.07, 0.10, tz1 - gz0))
        b.box("steel_charcoal", (tx0, my, (gz0 + tz1) * 0.5), (0.10, 0.07, tz1 - gz0))
        b.box("steel_charcoal", (tx1, my, (gz0 + tz1) * 0.5), (0.10, 0.07, tz1 - gz0))
    # Overhanging standing-seam Zincalum wing roof sloping upward toward patio norte (-Y)!
    ov = 0.72
    b.box("steel_charcoal", (tcx, tcy, tz1 + 0.08), (tw + ov * 2, td + ov * 2, 0.16))
    b.sloped_quad("zinc_roof",
                  (tx0 - ov, ty0 - ov, tz1 + 0.42),
                  (tx1 + ov, ty0 - ov, tz1 + 0.42),
                  (tx1 + ov, ty1 + ov, tz1 + 0.16),
                  (tx0 - ov, ty1 + ov, tz1 + 0.16),
                  u_dir=(1, 0, 0))
    # Fill triangular wedge cheeks under tilted atrium cap
    b.face("steel_charcoal", (Vector((tx0 - ov, ty0 - ov, tz1 + 0.16)), Vector((tx0 - ov, ty0 - ov, tz1 + 0.42)), Vector((tx0 - ov, ty1 + ov, tz1 + 0.16))))
    b.face("steel_charcoal", (Vector((tx1 + ov, ty1 + ov, tz1 + 0.16)), Vector((tx1 + ov, ty0 - ov, tz1 + 0.42)), Vector((tx1 + ov, ty0 - ov, tz1 + 0.16))))
    b.box("steel_charcoal", (tcx, ty0 - ov + 0.02, tz1 + 0.29), (tw + ov * 2, 0.08, 0.28))

    # Three modern sloped daylight clerestory skylights along Ala 2 roof (echoes CB 2000 family language)
    for sx in (CX2 - 8.6, CX2, CX2 + 8.6):
        sw, sd = 5.6, 3.6
        sy = CY2 - 0.6
        y0, y1 = sy - sd * 0.5, sy + sd * 0.5
        z_lo, z_hi = Z_F3_TOP + 0.06, Z_F3_TOP + 2.05
        z_back = z_lo + 0.90
        # Low rear ACM wall stopping cleanly under the sloped roof lid (no box sticking up!)
        b.box("acm_silver", (sx, y1 - 0.09, (z_lo + z_back) * 0.5), (sw, 0.20, z_back - z_lo))
        # Tapered solid trapezoidal side cheeks (closed via thin 0.16 m panels matching exact lid slope)
        for side_x, out_sign in ((sx - sw * 0.5, -1), (sx + sw * 0.5, 1)):
            xa, xb = (side_x - 0.08, side_x + 0.08)
            for xx, flip in ((xa, True), (xb, False)):
                pts = [Vector((xx, y0, z_lo)), Vector((xx, y1, z_lo)), Vector((xx, y1, z_back)), Vector((xx, y0, z_hi))]
                if flip:
                    pts.reverse()
                b.face("steel_charcoal", pts)
            # Front/top slim rim cap along cheek thickness (outward winding)
            b.quad("steel_charcoal", (xa, y0, z_hi), (xb, y0, z_hi), (xb, y1, z_back), (xa, y1, z_back))
            b.quad("steel_charcoal", (xa, y0, z_lo), (xb, y0, z_lo), (xb, y0, z_hi), (xa, y0, z_hi))
        # North-facing vertical clerestory window + mullion + angled Zincalum roof lid
        b.quad("glass", (sx - sw * 0.5 + 0.08, y0, z_lo + 0.08), (sx + sw * 0.5 - 0.08, y0, z_lo + 0.08),
               (sx + sw * 0.5 - 0.08, y0, z_hi - 0.08), (sx - sw * 0.5 + 0.08, y0, z_hi - 0.08),
               uvs=[(0, 0), (2.5, 0), (2.5, 1), (0, 1)])
        b.box("steel_charcoal", (sx, y0 - 0.02, (z_lo + z_hi) * 0.5), (0.07, 0.08, z_hi - z_lo - 0.12))
        b.box("steel_charcoal", (sx, y0 - 0.04, z_hi - 0.05), (sw + 0.36, 0.14, 0.12))
        b.sloped_quad("zinc_roof",
                      (sx - sw * 0.5 - 0.22, y0 - 0.28, z_hi + 0.02),
                      (sx + sw * 0.5 + 0.22, y0 - 0.28, z_hi + 0.02),
                      (sx + sw * 0.5 + 0.22, y1 + 0.22, z_back),
                      (sx - sw * 0.5 - 0.22, y1 + 0.22, z_back),
                      u_dir=(1, 0, 0))

    # Discreet louvered mechanical screen box on Ala 2 rear roof
    mx, my = CX2 + 9.2, CY2 + 4.8
    b.box("flashing", (mx, my, Z_F3_TOP + 1.05), (4.6, 2.8, 2.1))
    b.box("steel_charcoal", (mx, my, Z_F3_TOP + 2.14), (4.76, 2.96, 0.10))
    for lz in (Z_F3_TOP + 0.9, Z_F3_TOP + 1.25, Z_F3_TOP + 1.6):
        b.box("steel_charcoal", (mx, my + 1.44, lz), (3.8, 0.06, 0.08))


def build_eic_2000():
    gen_textures()
    mats = kit.make_preview_mats(MAT_SPECS, TEX_OUT)
    b = kit.OptBuilder(mats, uv_scales=UV_SCALES)

    # ---- Ala 1 (West / -X) ----
    build_wing_wall(b, (CX1, Y1_0, 0), (1, 0, 0), (0, -1, 0), -W1 * 0.5, W1 * 0.5, BAY1_X,
                    is_front=True, timber_accent_bays=(0,), sunshades=True, skip_curtain_bay=2)
    build_wing_wall(b, (CX1, Y1_1, 0), (-1, 0, 0), (0, 1, 0), -W1 * 0.5, W1 * 0.5, BAY1_X,
                    sunshades=False)
    build_wing_wall(b, (X1_0, CY1, 0), (0, -1, 0), (-1, 0, 0), -D1 * 0.5, D1 * 0.5, BAY1_Y,
                    timber_accent_bays=(1, 3), sunshades=True)
    build_wing_wall(b, (X1_1, (Y1_0 + Y2_0) * 0.5, 0), (0, 1, 0), (1, 0, 0), -(Y2_0 - Y1_0) * 0.5, (Y2_0 - Y1_0) * 0.5, [0.0],
                    skip_curtain_bay=0)

    # ---- Ala 2 (East / +X) ----
    build_wing_wall(b, (CX2, Y2_0, 0), (1, 0, 0), (0, -1, 0), -W2 * 0.5, W2 * 0.5, BAY2_X,
                    door_bay=3, is_front=True, timber_accent_bays=(0, 6), sunshades=True)
    build_wing_wall(b, (CX2, Y2_1, 0), (-1, 0, 0), (0, 1, 0), -W2 * 0.5, W2 * 0.5, BAY2_X,
                    door_bay=3, sunshades=False)
    build_wing_wall(b, (X2_1, CY2, 0), (0, 1, 0), (1, 0, 0), -D2 * 0.5, D2 * 0.5, BAY2_Y,
                    timber_accent_bays=(1, 2), sunshades=True)

    # Inner rear mini-step closure
    b.box("acm_silver", (X1_1 + 0.02, (Y2_1 + Y1_1) * 0.5, Z_PARAPET * 0.5), (0.30, Y1_1 - Y2_1, Z_PARAPET))

    # Standing-seam Zincalum flat roof decks behind parapets (+Z normal)
    b.quad("zinc_roof", (X1_0 + 0.25, Y1_0 + 0.25, Z_F3_TOP + 0.04), (X1_1 - 0.15, Y1_0 + 0.25, Z_F3_TOP + 0.04),
           (X1_1 - 0.15, Y1_1 - 0.25, Z_F3_TOP + 0.04), (X1_0 + 0.25, Y1_1 - 0.25, Z_F3_TOP + 0.04), uvs=[(0, 0), (6, 0), (6, 10), (0, 10)])
    b.quad("zinc_roof", (X2_0 - 0.15, Y2_0 + 0.25, Z_F3_TOP + 0.04), (X2_1 - 0.25, Y2_0 + 0.25, Z_F3_TOP + 0.04),
           (X2_1 - 0.25, Y2_1 - 0.25, Z_F3_TOP + 0.04), (X2_0 - 0.15, Y2_1 - 0.25, Z_F3_TOP + 0.04), uvs=[(0, 0), (14, 0), (14, 9), (0, 9)])

    add_tension_canopy(b)
    add_atrium_lantern_and_skylights(b)

    for (dx, dy) in ((X1_0 - 0.08, Y1_0 - 0.08), (X1_0 - 0.08, Y1_1 + 0.08),
                     (X1_1 + 0.08, Y1_0 - 0.08), (X2_1 + 0.08, Y2_0 - 0.08), (X2_1 + 0.08, Y2_1 + 0.08)):
        b.cyl("steel_charcoal", (dx, dy, 0.06), (dx, dy, Z_F3_TOP + 0.05), 0.054, segs=6)

    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    mesh = kit.finalize_and_export(
        b, MAT_SPECS, BUILDING_ID, EPOCH_KEY, W, H, D,
        "eic_2000_campus.blend",
        open_mat_keys=("glass", "zinc_roof")
    )
    obj = bpy.data.objects.new("EIC_2000_Preview", mesh)
    bpy.context.scene.collection.objects.link(obj)

    cam = kit.setup_coquimbo_render((-41.0, -46.0, 10.5), (0.0, 0.0, 7.2), lens=35, samples=28)
    bpy.context.scene.render.resolution_x = 1280
    bpy.context.scene.render.resolution_y = 720
    bpy.context.scene.render.filepath = os.path.join(PREVIEW_DIR, "eic_2000_hero.png")
    bpy.ops.render.render(write_still=True)

    cam.location = Vector((36.0, 38.0, 10.5))
    cam.rotation_euler = (Vector((0.0, 0.0, 6.2)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.render.resolution_x = 960
    bpy.context.scene.render.resolution_y = 600
    bpy.context.scene.render.filepath = os.path.join(PREVIEW_DIR, "eic_2000_trasera.png")
    bpy.ops.render.render(write_still=True)

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(PREVIEW_DIR, "eic_2000_campus.blend"))
    print("EIC_2000_DONE")


if __name__ == "__main__":
    build_eic_2000()
