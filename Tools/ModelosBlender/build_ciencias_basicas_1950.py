"""
AncoRA - Ciencias Basicas 1950: Casona Inglesa / Club Britanico (Coquimbo Barrio Ingles)
Target box (CienciasBasicas/edificio.json 19.9x7.4x10.7 + 0.4 m margin):
  W = 20.7 m, D = 11.5 m, H = 7.8 m (eaves). Front = -Y in Blender -> +Z in Unity.
"""

import bpy
import math
import os
import sys
from mathutils import Vector, Matrix

PREVIEW_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PREVIEW_DIR)
import ancora_1950_kit as kit

BUILDING_ID = "CienciasBasicas"
EPOCH_KEY = "1950"
TEX_OUT = os.path.join(kit.REPO, f"Assets/AncoRA/Paseo/_Materiales/Edificios/{BUILDING_ID}/{EPOCH_KEY}/Texturas")
os.makedirs(TEX_OUT, exist_ok=True)

W, D, H = 20.7, 11.5, 7.8
HW, HD = W * 0.5, D * 0.5
WALL_T = 0.28
Z_GROUND = 0.0
Z_PLINTH = 0.80
Z_F1_TOP = 4.05
Z_F2_TOP = 7.52
Z_EAVES = 7.80
OVERHANG = 0.58
Z_RIDGE = 10.65

BAY_N_LONG = 6
BAY_W_LONG = (W - 1.70) / BAY_N_LONG   # 3.1667 m
BAY_XS = [(i - 2.5) * BAY_W_LONG for i in range(BAY_N_LONG)]

BAY_N_SHORT = 3
BAY_W_SHORT = (D - 1.70) / BAY_N_SHORT # 3.2667 m
BAY_YS = [(i - 1.0) * BAY_W_SHORT for i in range(BAY_N_SHORT)]

MAT_SPECS = {
    "stone":          dict(name="Stone_Plinth",     color=[1, 1, 1, 1],          albedo="stone_plinth_albedo.png",      normal="stone_plinth_normal.png",      metallic=0.0,  roughness=0.88, normalScale=1.1, isGlass=False, emissive=[0,0,0]),
    "stucco_blue":    dict(name="Stucco_SlateBlue", color=[1, 1, 1, 1],          albedo="stucco_slateblue_albedo.png",  normal="stucco_slateblue_normal.png",  metallic=0.0,  roughness=0.86, normalScale=0.85, isGlass=False, emissive=[0,0,0]),
    "clapboard":      dict(name="Clapboard_Cream",  color=[1, 1, 1, 1],          albedo="clapboard_cream_albedo.png",   normal="clapboard_cream_normal.png",   metallic=0.0,  roughness=0.68, normalScale=1.35, isGlass=False, emissive=[0,0,0]),
    "zinc_roof":      dict(name="Zinc_Roof_Oxide",  color=[1, 1, 1, 1],          albedo="zinc_roof_oxide_albedo.png",   normal="zinc_roof_oxide_normal.png",   metallic=0.45, roughness=0.52, normalScale=1.35, isGlass=False, emissive=[0,0,0]),
    "flashing":       dict(name="Zinc_Flashing",    color=[0.46, 0.48, 0.50, 1], albedo="",                             normal="",                             metallic=0.78, roughness=0.44, normalScale=1.0, isGlass=False, emissive=[0,0,0]),
    "trim":           dict(name="Trim_Ivory",       color=[0.84, 0.80, 0.72, 1], albedo="",                             normal="",                             metallic=0.0,  roughness=0.62, normalScale=1.0, isGlass=False, emissive=[0,0,0]),
    "wood":           dict(name="Wood_Oregon",      color=[1, 1, 1, 1],          albedo="wood_oregon_albedo.png",       normal="wood_oregon_normal.png",       metallic=0.0,  roughness=0.38, normalScale=0.75, isGlass=False, emissive=[0,0,0]),
    "shutter":        dict(name="Shutter_Oxblood",  color=[0.27, 0.09, 0.085, 1], albedo="",                             normal="",                             metallic=0.0,  roughness=0.56, normalScale=1.0, isGlass=False, emissive=[0,0,0]),
    "shutter_louver": dict(name="Shutter_Louver",   color=[1, 1, 1, 1],          albedo="shutter_oxblood_albedo.png",   normal="shutter_oxblood_normal.png",   metallic=0.0,  roughness=0.58, normalScale=1.55, isGlass=False, emissive=[0,0,0]),
    "iron":           dict(name="Iron_Wrought",     color=[0.18, 0.20, 0.22, 1], albedo="",                             normal="",                             metallic=0.86, roughness=0.44, normalScale=1.0, isGlass=False, emissive=[0,0,0]),
    "brass":          dict(name="Brass_Aged",       color=[0.78, 0.65, 0.40, 1], albedo="",                             normal="",                             metallic=0.92, roughness=0.28, normalScale=1.0, isGlass=False, emissive=[0,0,0]),
    "glass":          dict(name="Glass_Historic",   color=[0.10, 0.18, 0.22, 1], albedo="",                             normal="",                             metallic=0.20, roughness=0.05, normalScale=1.0, isGlass=True,  emissive=[0,0,0]),
    "lantern_glow":   dict(name="Lantern_Glow",     color=[1.0, 0.85, 0.55, 1],  albedo="",                             normal="",                             metallic=0.0,  roughness=0.20, normalScale=1.0, isGlass=False, emissive=[1.2, 0.85, 0.38]),
    "brick":          dict(name="Brick_Chimney",    color=[1, 1, 1, 1],          albedo="brick_chimney_albedo.png",     normal="brick_chimney_normal.png",     metallic=0.0,  roughness=0.88, normalScale=1.15, isGlass=False, emissive=[0,0,0]),
    "granite":        dict(name="Granite_Step",     color=[0.56, 0.54, 0.50, 1], albedo="",                             normal="",                             metallic=0.0,  roughness=0.82, normalScale=1.0, isGlass=False, emissive=[0,0,0]),
    "deck":           dict(name="Deck_Wood",        color=[1, 1, 1, 1],          albedo="deck_wood_albedo.png",         normal="deck_wood_normal.png",         metallic=0.0,  roughness=0.72, normalScale=1.0, isGlass=False, emissive=[0,0,0]),
}

UV_SCALES = {"stone": 1/1.6, "stucco_blue": 0.5, "clapboard": 0.72, "zinc_roof": 1.0, "brick": 1.0, "deck": 0.85}

def gen_textures():
    kit.tex_stone_plinth(TEX_OUT, seed=111)
    kit.tex_stucco(TEX_OUT, "stucco_slateblue", (0.145, 0.215, 0.265), (0.285, 0.375, 0.435), seed=211)
    kit.tex_clapboard(TEX_OUT, "clapboard_cream", (0.43, 0.375, 0.285), (0.64, 0.575, 0.445), boards=9.0, seed=311)
    kit.tex_corrugated_zinc(TEX_OUT, "zinc_roof_oxide", (0.155, 0.055, 0.042), (0.285, 0.105, 0.072), (0.11, 0.068, 0.052), rust_thresh=0.62, waves=12.0, seed=411)
    kit.tex_wood(TEX_OUT, "wood_oregon", (0.048, 0.020, 0.009), (0.175, 0.080, 0.032), seed=511)
    kit.tex_shutter(TEX_OUT, "shutter_oxblood", (0.048, 0.010, 0.010), (0.125, 0.025, 0.022), slats=20.0, seed=611)
    kit.tex_brick(TEX_OUT, "brick_chimney", (0.125, 0.036, 0.022), (0.245, 0.074, 0.042), seed=711)
    kit.tex_deck_wood(TEX_OUT, seed=811)

def add_juliet_balcony(b, origin, axis_u, axis_n, u, w, z_floor, proj=0.68):
    """Cantilevered wrought-iron & stone Victorian balcony for individual upper windows."""
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    bo = Vector(origin)
    bw = w + 0.44
    u0, u1 = u - bw * 0.5, u + bw * 0.5
    # Molded stone slab + fascia
    b.bf("granite", u0, u1, z_floor - 0.14, z_floor, 0.0, proj, origin, axis_u, axis_n, skip_back=True)
    b.bf("trim", u0 - 0.03, u1 + 0.03, z_floor - 0.18, z_floor - 0.04, proj - 0.04, proj + 0.04, origin, axis_u, axis_n, skip_back=True)
    # Pair of sculpted corbel brackets underneath
    for sgn in (-1, 1):
        cu = u + sgn * (bw * 0.5 - 0.16)
        b.bf("trim", cu - 0.06, cu + 0.06, z_floor - 0.34, z_floor - 0.14, 0.0, proj - 0.12, origin, axis_u, axis_n, skip_back=True)
        b.cyl("iron", bo + au * cu + az * (z_floor - 0.52) + an * 0.02, bo + au * cu + az * (z_floor - 0.14) + an * (proj - 0.08), 0.018, segs=4)
    # Slender wrought-iron railing box
    zt = z_floor + 0.96
    zb = z_floor + 0.10
    d_r = proj - 0.06
    b.bf("iron", u0 + 0.04, u1 - 0.04, zt - 0.035, zt + 0.035, d_r - 0.025, d_r + 0.025, origin, axis_u, axis_n)
    b.bf("iron", u0 + 0.04, u1 - 0.04, zb - 0.02, zb + 0.02, d_r - 0.02, d_r + 0.02, origin, axis_u, axis_n)
    for sgn in (-1, 1):
        su = u0 + 0.06 if sgn < 0 else u1 - 0.06
        b.bf("iron", su - 0.025, su + 0.025, zt - 0.03, zt + 0.03, 0.0, d_r, origin, axis_u, axis_n)
        b.bf("iron", su - 0.02, su + 0.02, zb - 0.02, zb + 0.02, 0.0, d_r, origin, axis_u, axis_n)
        b.bf("iron", su - 0.03, su + 0.03, z_floor, zt + 0.06, d_r - 0.03, d_r + 0.03, origin, axis_u, axis_n)
        b.cyl("brass", bo + au * su + an * d_r + az * (zt + 0.06), bo + au * su + an * d_r + az * (zt + 0.14), 0.025, 0.009, segs=5, cap=True)
    n_b = max(6, int((bw - 0.16) / 0.16))
    for i in range(1, n_b):
        bu = u0 + 0.06 + i * ((bw - 0.12) / n_b)
        b.bf("iron", bu - 0.012, bu + 0.012, zb, zt - 0.02, d_r - 0.012, d_r + 0.012, origin, axis_u, axis_n)
    for i in (1, 2):
        bu = d_r * (i / 3.0)
        for sgn in (-1, 1):
            su = u0 + 0.06 if sgn < 0 else u1 - 0.06
            b.bf("iron", su - 0.012, su + 0.012, zb, zt - 0.02, bu - 0.012, bu + 0.012, origin, axis_u, axis_n)

def build_elevation(b, origin, axis_u, axis_n, width, openings):
    hw = width * 0.5
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    bo = Vector(origin)

    def bf(key, u0, u1, z0, z1, d0, d1, skip_back=False):
        b.bf(key, u0, u1, z0, z1, d0, d1, origin, axis_u, axis_n, skip_back=skip_back)

    def wall_band(mat_key, z_lo, z_hi, d_in, d_out, holes):
        us = {-hw, hw}
        rel = [h for h in holes if h["z1"] > z_lo + 1e-4 and h["z0"] < z_hi - 1e-4]
        for h in rel:
            us.add(max(-hw, h["u"] - h["w"] * 0.5))
            us.add(min(hw, h["u"] + h["w"] * 0.5))
        us = sorted(us)
        for ua, ub in zip(us[:-1], us[1:]):
            if ub - ua < 1e-4: continue
            mid = (ua + ub) * 0.5
            cuts = sorted([(max(z_lo, h["z0"]), min(z_hi, h["z1"]))
                           for h in rel if h["u"] - h["w"] * 0.5 <= mid <= h["u"] + h["w"] * 0.5])
            cur = z_lo
            for c0, c1 in cuts:
                if c0 > cur + 1e-4:
                    bf(mat_key, ua, ub, cur, c0, d_in, d_out, skip_back=True)
                cur = max(cur, c1)
            if cur < z_hi - 1e-4:
                bf(mat_key, ua, ub, cur, z_hi, d_in, d_out, skip_back=True)

    wall_band("stone", Z_GROUND, Z_PLINTH, -WALL_T, 0.08, openings)
    d_cuts = sorted([(h["u"] - h["w"] * 0.5 - 0.14, h["u"] + h["w"] * 0.5 + 0.14) for h in openings if h["z0"] < Z_PLINTH])
    cur = -hw - 0.09
    for d0, d1 in d_cuts:
        if d0 > cur + 0.02:
            bf("granite", cur, d0, Z_PLINTH - 0.02, Z_PLINTH + 0.075, 0.0, 0.125, skip_back=True)
        cur = max(cur, d1)
    if cur < hw + 0.07:
        bf("granite", cur, hw + 0.09, Z_PLINTH - 0.02, Z_PLINTH + 0.075, 0.0, 0.125, skip_back=True)

    wall_band("stucco_blue", Z_PLINTH, Z_F1_TOP, -WALL_T, 0.0, openings)
    wall_band("clapboard", Z_F1_TOP, Z_F2_TOP, -WALL_T, 0.0, openings)

    # Corner quoined pilasters
    for s in (-1, 1):
        px0 = s * (hw - 0.25) if s > 0 else -hw - 0.04
        px1 = hw + 0.04 if s > 0 else -hw + 0.25
        bf("trim", px0, px1, Z_PLINTH + 0.07, Z_F1_TOP - 0.12, -0.02, 0.08, skip_back=True)
        bf("trim", px0, px1, Z_F1_TOP + 0.12, Z_F2_TOP, -0.02, 0.08, skip_back=True)
        # Subtle stone quoin accents on lower corner
        for qz in (1.15, 1.85, 2.55, 3.25):
            bf("granite", px0 - 0.02, px1 + 0.02, qz, qz + 0.30, 0.0, 0.105, skip_back=True)

    # Inter-storey belt + eaves frieze + modillions
    bf("trim", -hw - 0.08, hw + 0.08, Z_F1_TOP - 0.15, Z_F1_TOP + 0.12, -0.02, 0.145, skip_back=True)
    bf("flashing", -hw - 0.10, hw + 0.10, Z_F1_TOP + 0.12, Z_F1_TOP + 0.155, 0.0, 0.18, skip_back=True)
    bf("trim", -hw - 0.06, hw + 0.06, Z_F2_TOP - 0.32, Z_F2_TOP + 0.14, -0.02, 0.09, skip_back=True)
    n_mod = max(6, int(width / 0.85))
    for i in range(n_mod + 1):
        mu = -hw + i * (width / n_mod)
        bf("trim", mu - 0.046, mu + 0.046, Z_F2_TOP - 0.20, Z_F2_TOP + 0.06, 0.04, 0.46, skip_back=True)

    def glass_quad(gu0, gu1, gz0, gz1, gd):
        b.quad("glass",
               bo + au * gu0 + az * gz0 + an * gd,
               bo + au * gu1 + az * gz0 + an * gd,
               bo + au * gu1 + az * gz1 + an * gd,
               bo + au * gu0 + az * gz1 + an * gd,
               uvs=[(0,0),(1,0),(1,1),(0,1)])

    for h in openings:
        u, ow, z0, z1, kind = h["u"], h["w"], h["z0"], h["z1"], h["kind"]
        u0, u1 = u - ow * 0.5, u + ow * 0.5
        is_door = kind in ("main_door", "back_door", "french_door")
        is_upper = z0 >= Z_F1_TOP
        cw = 0.13 if kind == "main_door" else 0.11
        cd = 0.085 if kind == "main_door" else 0.068

        bf("trim", u0 - cw, u0 + 0.02, z0, z1 + 0.05, -0.03, cd, skip_back=True)
        bf("trim", u1 - 0.02, u1 + cw, z0, z1 + 0.05, -0.03, cd, skip_back=True)
        bf("trim", u0 - cw - 0.08, u1 + cw + 0.08, z1, z1 + 0.21, -0.02, cd + 0.12, skip_back=True)
        bf("flashing", u0 - cw - 0.08, u1 + cw + 0.08, z1 + 0.21, z1 + 0.235, 0.0, cd + 0.14, skip_back=True)
        bf("trim", u - 0.06, u + 0.06, z1 + 0.02, z1 + 0.14, cd + 0.02, cd + 0.145, skip_back=True)

        if not is_door:
            bf("granite" if not is_upper else "trim", u0 - 0.14, u1 + 0.14, z0 - 0.095, z0 + 0.015, -0.22, 0.14, skip_back=True)
            bf("trim", u0 - 0.08, u1 + 0.08, z0 - 0.155, z0 - 0.095, -0.01, 0.06, skip_back=True)
        else:
            bf("granite", u0 - 0.08, u1 + 0.08, z0 - 0.05, z0 + 0.03, -0.26, 0.09, skip_back=True)

        if kind == "window":
            fw = 0.055
            zmid = (z0 + z1) * 0.5
            bf("wood", u0, u0 + fw, z0, z1, -0.20, -0.09, skip_back=True)
            bf("wood", u1 - fw, u1, z0, z1, -0.20, -0.09, skip_back=True)
            bf("wood", u0, u1, z0, z0 + fw, -0.20, -0.09, skip_back=True)
            bf("wood", u0, u1, z1 - fw, z1, -0.20, -0.09, skip_back=True)
            bf("wood", u0 + fw, u1 - fw, zmid - 0.03, zmid + 0.03, -0.17, -0.115, skip_back=True)
            bf("wood", u - 0.016, u + 0.016, z0 + fw, z1 - fw, -0.155, -0.125, skip_back=True)
            for qz in ((z0 + fw + zmid) * 0.5, (zmid + z1 - fw) * 0.5):
                bf("wood", u0 + fw, u1 - fw, qz - 0.015, qz + 0.015, -0.155, -0.125, skip_back=True)
            glass_quad(u0 + fw, u1 - fw, z0 + fw, z1 - fw, -0.142)

            if h.get("shutters", False):
                sw = ow * 0.41
                sd = 0.062
                skip_s = h.get("skip_shutter", 0)
                for sgn in (-1, 1):
                    if sgn == skip_s: continue
                    hu0 = u0 - 0.115 - sw if sgn < 0 else u1 + 0.115
                    hu1 = u0 - 0.115 if sgn < 0 else u1 + 0.115 + sw
                    bf("shutter", hu0, hu1, z0 + 0.02, z0 + 0.09, 0.02, sd + 0.02, skip_back=True)
                    bf("shutter", hu0, hu1, z1 - 0.09, z1 - 0.02, 0.02, sd + 0.02, skip_back=True)
                    bf("shutter", hu0, hu0 + 0.066, z0 + 0.088, z1 - 0.088, 0.02, sd + 0.02, skip_back=True)
                    bf("shutter", hu1 - 0.066, hu1, z0 + 0.088, z1 - 0.088, 0.02, sd + 0.02, skip_back=True)
                    bf("shutter", hu0 + 0.062, hu1 - 0.062, zmid - 0.04, zmid + 0.04, 0.022, sd + 0.022, skip_back=True)
                    lu0, lu1 = hu0 + 0.064, hu1 - 0.064
                    for (lz0, lz1) in ((z0 + 0.088, zmid - 0.038), (zmid + 0.038, z1 - 0.088)):
                        b.quad("shutter_louver",
                               bo + au * lu0 + az * lz0 + an * (sd + 0.008),
                               bo + au * lu1 + az * lz0 + an * (sd + 0.008),
                               bo + au * lu1 + az * lz1 + an * (sd + 0.008),
                               bo + au * lu0 + az * lz1 + an * (sd + 0.008),
                               uvs=[(0,0),(1,0),(1,0.5),(0,0.5)])

        elif kind == "french_door":
            zt = z1 - 0.50
            bf("wood", u0, u0 + 0.055, z0, z1, -0.21, -0.09, skip_back=True)
            bf("wood", u1 - 0.055, u1, z0, z1, -0.21, -0.09, skip_back=True)
            bf("wood", u0, u1, z1 - 0.055, z1, -0.21, -0.09, skip_back=True)
            bf("wood", u0, u1, zt - 0.04, zt + 0.04, -0.21, -0.08, skip_back=True)
            glass_quad(u0 + 0.05, u1 - 0.05, zt + 0.038, z1 - 0.05, -0.14)
            bf("wood", u0 + 0.055, u1 - 0.055, z0 + 0.03, z0 + 0.62, -0.175, -0.115, skip_back=True)
            bf("wood", u - 0.045, u + 0.045, z0 + 0.62, zt - 0.038, -0.175, -0.11, skip_back=True)
            glass_quad(u0 + 0.075, u - 0.042, z0 + 0.62, zt - 0.042, -0.145)
            glass_quad(u + 0.042, u1 - 0.075, z0 + 0.62, zt - 0.042, -0.145)
            for r in (1, 2):
                rz = z0 + 0.62 + r * (zt - 0.05 - (z0 + 0.62)) / 3.0
                bf("wood", u0 + 0.06, u1 - 0.06, rz - 0.015, rz + 0.015, -0.155, -0.125, skip_back=True)
            if h.get("juliet", False):
                add_juliet_balcony(b, origin, axis_u, axis_n, u, ow, z0 + 0.02, proj=0.68)

        elif kind in ("main_door", "back_door"):
            zt = z1 - 0.58
            bf("wood", u0, u0 + 0.07, z0, z1, -0.24, -0.04, skip_back=True)
            bf("wood", u1 - 0.07, u1, z0, z1, -0.24, -0.04, skip_back=True)
            bf("wood", u0, u1, z1 - 0.07, z1, -0.24, -0.04, skip_back=True)
            bf("wood", u0, u1, zt - 0.05, zt + 0.05, -0.24, -0.03, skip_back=True)
            glass_quad(u0 + 0.07, u1 - 0.07, zt + 0.045, z1 - 0.07, -0.14)
            for ti in (-0.30, 0.0, 0.30):
                tu = u + ti * ow * 0.85
                bf("wood", tu - 0.016, tu + 0.016, zt + 0.045, z1 - 0.07, -0.155, -0.12, skip_back=True)
            for sgn in (-1, 1):
                la = u + 0.015 if sgn > 0 else u0 + 0.07
                lb = u1 - 0.07 if sgn > 0 else u - 0.015
                bf("wood", la, lb, z0 + 0.02, zt - 0.045, -0.21, -0.13, skip_back=True)
                bf("wood", la + 0.10, lb - 0.10, z0 + 0.22, z0 + 0.90, -0.13, -0.095, skip_back=True)
                bf("wood", la + 0.10, lb - 0.10, z0 + 1.12, zt - 0.22, -0.13, -0.095, skip_back=True)
                bf("brass", la + 0.04, lb - 0.04, z0 + 0.04, z0 + 0.18, -0.132, -0.118, skip_back=True)
                hu = u + sgn * 0.08
                bf("brass", hu - 0.02, hu + 0.02, z0 + 0.98, z0 + 1.28, -0.12, -0.072, skip_back=True)
            if kind == "back_door":
                bf("granite", u0 - 0.30, u1 + 0.30, Z_GROUND, 0.16, 0.0, 0.68, skip_back=True)
                kit.add_lantern(b, origin, axis_u, axis_n, u - ow * 0.5 - 0.34, 2.35, 0.01)
                kit.add_lantern(b, origin, axis_u, axis_n, u + ow * 0.5 + 0.34, 2.35, 0.01)
                hw_h = ow * 0.5 + 0.38
                p0 = bo + au * (u - hw_h) + az * (z1 + 0.38)
                p1 = bo + au * (u + hw_h) + az * (z1 + 0.38)
                p2 = bo + au * (u + hw_h) + az * (z1 + 0.04) + an * 0.98
                p3 = bo + au * (u - hw_h) + az * (z1 + 0.04) + an * 0.98
                b.sloped_quad("zinc_roof", p3, p2, p1, p0, u_dir=au)
                b.sloped_quad("wood", p0 - az * 0.04, p1 - az * 0.04, p2 - az * 0.04, p3 - az * 0.04, u_dir=au)
                for sgn in (-1, 1):
                    su = u + sgn * (hw_h - 0.12)
                    b.cyl("iron", bo + au * su + az * (z1 - 0.45) + an * 0.02, bo + au * su + az * (z1 + 0.05) + an * 0.85, 0.022, segs=4)

    for h in openings:
        if h["kind"] == "window" and h["z0"] < Z_F1_TOP:
            u = h["u"]
            bf("granite", u - 0.28, u + 0.28, 0.22, 0.52, 0.05, 0.11, skip_back=True)
            bf("iron", u - 0.21, u + 0.21, 0.27, 0.47, 0.07, 0.114, skip_back=True)
            for vi in (-1, 0, 1):
                bf("flashing", u - 0.20, u + 0.20, 0.37 + vi * 0.048 - 0.01, 0.37 + vi * 0.048 + 0.01, 0.105, 0.125, skip_back=True)

def add_dormer(b, cx, y_slope_base, z_base, face_dir=-1):
    """Charming gabled Barrio Ingles roof dormer (buhardilla) piercing the hipped roof slope."""
    dw = 1.65
    hdw = dw * 0.5
    z_e = z_base + 1.48
    z_pk = z_e + 0.72
    yf = y_slope_base + face_dir * 0.10
    yb = y_slope_base - face_dir * 2.60
    # Dormer cheeks + front face
    b.box("clapboard", (cx, (yf + yb) * 0.5, (z_base + z_e) * 0.5), (dw, abs(yb - yf), z_e - z_base))
    # Triangular gable front & back fill
    au = (1, 0, 0) if face_dir < 0 else (-1, 0, 0)
    an = (0, face_dir, 0)
    om = (cx, yf, 0.0)
    # Front gable triangle
    p_l, p_r, p_t = (cx - hdw, yf, z_e), (cx + hdw, yf, z_e), (cx, yf, z_pk)
    if face_dir < 0:
        b.face("clapboard", (p_l, p_r, p_t))
    else:
        b.face("clapboard", (p_r, p_l, p_t))
    # Corner trim + window + hood
    for s in (-1, 1):
        b.bf("trim", s * (hdw - 0.08), s * (hdw + 0.03) if s > 0 else -hdw - 0.03, z_base, z_e, -0.02, 0.06, om, au, an, skip_back=True)
    b.bf("trim", -0.52, 0.52, z_base + 0.12, z_e - 0.16, -0.02, 0.08, om, au, an, skip_back=True)
    b.quad("glass",
           Vector(om) + Vector(au) * -0.44 + Vector((0, 0, z_base + 0.22)) + Vector(an) * 0.09,
           Vector(om) + Vector(au) * 0.44 + Vector((0, 0, z_base + 0.22)) + Vector(an) * 0.09,
           Vector(om) + Vector(au) * 0.44 + Vector((0, 0, z_e - 0.24)) + Vector(an) * 0.09,
           Vector(om) + Vector(au) * -0.44 + Vector((0, 0, z_e - 0.24)) + Vector(an) * 0.09,
           uvs=[(0,0),(1,0),(1,1),(0,1)])
    b.bf("wood", -0.02, 0.02, z_base + 0.22, z_e - 0.24, 0.085, 0.115, om, au, an, skip_back=True)
    b.bf("wood", -0.44, 0.44, (z_base + z_e) * 0.5 - 0.02, (z_base + z_e) * 0.5 + 0.02, 0.085, 0.115, om, au, an, skip_back=True)
    # Dormer pitched zinc roof overhang
    oh = 0.20
    ro_f = yf + face_dir * oh
    # Left slope (x-) & right slope (x+)
    a_fl = (cx - hdw - oh, ro_f, z_e - 0.06)
    a_fr = (cx + hdw + oh, ro_f, z_e - 0.06)
    a_bl = (cx - hdw - oh, yb, z_e - 0.06)
    a_br = (cx + hdw + oh, yb, z_e - 0.06)
    pk_f = (cx, ro_f, z_pk + 0.06)
    pk_b = (cx, yb, z_pk + 0.06)
    if face_dir < 0:
        b.sloped_quad("zinc_roof", a_bl, a_fl, pk_f, pk_b, u_dir=(0, 1, 0))
        b.sloped_quad("zinc_roof", a_fr, a_br, pk_b, pk_f, u_dir=(0, 1, 0))
    else:
        b.sloped_quad("zinc_roof", a_fl, a_bl, pk_b, pk_f, u_dir=(0, 1, 0))
        b.sloped_quad("zinc_roof", a_br, a_fr, pk_f, pk_b, u_dir=(0, 1, 0))
    b.cyl("flashing", pk_f, pk_b, 0.055, segs=5)
    b.cyl("trim", a_fl, pk_f, 0.05, segs=4)
    b.cyl("trim", a_fr, pk_f, 0.05, segs=4)

def build_cb_1950():
    gen_textures()
    mats = kit.make_preview_mats(MAT_SPECS, TEX_OUT)
    b = kit.OptBuilder(mats, uv_scales=UV_SCALES)

    b.box("stone", (0, 0, 0.08), (W - 0.08, D - 0.08, 0.16))
    b.box("wood", (0, 0, Z_F1_TOP - 0.05), (W - 0.25, D - 0.25, 0.12))

    # Front (-Y -> Unity +Z): 6 bays; center 2 bays framed by grand pedimented portico!
    front_ops = []
    for i, u in enumerate(BAY_XS):
        if i in (2, 3):
            if i == 2:
                # Grand wide entrance centered at x=0 spanning cleanly inside portico
                front_ops.append(dict(u=0.0, w=2.06, z0=0.28, z1=3.55, kind="main_door", shutters=False))
            front_ops.append(dict(u=u, w=1.42, z0=Z_F1_TOP + 0.02, z1=6.78, kind="french_door", juliet=False))
        else:
            front_ops.append(dict(u=u, w=1.44, z0=1.10, z1=3.32, kind="window", shutters=True))
            front_ops.append(dict(u=u, w=1.42, z0=Z_F1_TOP + 0.02, z1=6.78, kind="french_door", juliet=True))
    build_elevation(b, (0, -HD, 0), (1, 0, 0), (0, -1, 0), W, front_ops)

    # Back (+Y -> Unity -Z): 6 bays
    back_ops = []
    for i, u in enumerate(BAY_XS):
        bu = -u
        if i == 2:
            back_ops.append(dict(u=0.0, w=1.64, z0=0.16, z1=3.26, kind="back_door", shutters=False))
        elif i != 3:
            back_ops.append(dict(u=bu, w=1.40, z0=1.10, z1=3.26, kind="window", shutters=True))
        back_ops.append(dict(u=bu, w=1.38, z0=4.88, z1=6.76, kind="window", shutters=True))
    build_elevation(b, (0, HD, 0), (-1, 0, 0), (0, 1, 0), W, back_ops)

    # Sides (-X and +X, 3 bays)
    for (sgn, orig, au, an) in [(-1, (-HW, 0, 0), (0, -1, 0), (-1, 0, 0)), (1, (HW, 0, 0), (0, 1, 0), (1, 0, 0))]:
        ops = []
        for y in BAY_YS:
            u = -y if sgn < 0 else y
            ops.append(dict(u=u, w=1.40, z0=1.10, z1=3.26, kind="window", shutters=True))
            ops.append(dict(u=u, w=1.38, z0=4.88, z1=6.76, kind="window", shutters=True))
        build_elevation(b, orig, au, an, D, ops)

    # --- SIGNATURE HERO: Grand 2-storey Pedimented Central Portico (front -Y) ---
    pw = 6.20  # covers middle 2 bays cleanly
    hpw = pw * 0.5
    p_proj = 1.48
    yf = -HD - p_proj
    # Raised granite porch deck + wide front steps
    b.box("granite", (0, -HD - p_proj * 0.5, 0.14), (pw + 0.30, p_proj + 0.12, 0.28))
    b.box("granite", (0, yf - 0.34, 0.07), (3.80, 0.68, 0.14))
    # Coach lanterns flanking main door inside portico
    for sgn in (-1, 1):
        kit.add_lantern(b, (0, -HD, 0), (1, 0, 0), (0, -1, 0), sgn * 1.45, 2.52, 0.01)
    # Upper covered balcony deck inside portico
    b.box("deck", (0, -HD - p_proj * 0.5, Z_F1_TOP + 0.02), (pw, p_proj, 0.10))
    b.box("trim", (0, -HD - p_proj * 0.5, Z_F1_TOP - 0.06), (pw + 0.10, p_proj + 0.08, 0.14))
    b.box("trim", (0, yf - 0.03, Z_F1_TOP + 0.02), (pw + 0.18, 0.08, 0.24))
    # 4 two-storey columns (stone pedestals + tapered columns)
    col_xs = [-hpw + 0.24, -1.32, 1.32, hpw - 0.24]
    for cx in col_xs:
        cy = yf + 0.20
        b.box("granite", (cx, cy, 0.56), (0.38, 0.38, 0.56))
        b.box("trim", (cx, cy, 0.87), (0.42, 0.42, 0.07))
        b.cyl("trim", (cx, cy, 0.90), (cx, cy, Z_F1_TOP - 0.16), 0.13, 0.11, segs=10)
        b.box("trim", (cx, cy, Z_F1_TOP - 0.12), (0.32, 0.32, 0.10))
        # Upper slender columns
        b.box("trim", (cx, cy, Z_F1_TOP + 0.16), (0.24, 0.24, 0.22))
        b.cyl("trim", (cx, cy, Z_F1_TOP + 0.27), (cx, cy, Z_F2_TOP - 0.16), 0.10, 0.085, segs=10)
        b.box("trim", (cx, cy, Z_F2_TOP - 0.10), (0.28, 0.28, 0.14))
    # Portico upper balcony iron balustrade
    zb, zt = Z_F1_TOP + 0.18, Z_F1_TOP + 1.02
    fy_r = yf + 0.20
    for a0, b0 in zip(col_xs[:-1], col_xs[1:]):
        b.box("trim", ((a0 + b0) * 0.5, fy_r, zb), (b0 - a0 - 0.12, 0.07, 0.06))
        b.box("trim", ((a0 + b0) * 0.5, fy_r, zt), (b0 - a0 - 0.12, 0.11, 0.07))
        nb = max(3, int((b0 - a0) / 0.19))
        for i in range(1, nb):
            bx = a0 + i * (b0 - a0) / nb
            b.box("iron", (bx, fy_r, (zb + zt) * 0.5), (0.024, 0.024, zt - zb - 0.04), skip_caps=True)
    for sgn in (-1, 1):
        sx = sgn * (hpw - 0.24)
        b.box("trim", (sx, (fy_r - HD) * 0.5, zb), (0.07, abs(-HD - fy_r), 0.06))
        b.box("trim", (sx, (fy_r - HD) * 0.5, zt), (0.11, abs(-HD - fy_r), 0.07))
        for i in range(1, 6):
            by = fy_r + i * (abs(-HD - fy_r) / 6.0)
            b.box("iron", (sx, by, (zb + zt) * 0.5), (0.024, 0.024, zt - zb - 0.04), skip_caps=True)
    # Portico entablature + grand Victorian triangular pediment gable!
    b.box("trim", (0, (yf - HD) * 0.5, Z_F2_TOP + 0.12), (pw + 0.26, p_proj + 0.18, 0.34))
    z_ped_base = Z_F2_TOP + 0.29
    z_ped_pk = z_ped_base + 2.05
    p_l, p_r, p_t = (-hpw - 0.08, yf, z_ped_base), (hpw + 0.08, yf, z_ped_base), (0.0, yf, z_ped_pk)
    b.face("clapboard", (p_l, p_r, p_t))
    # Pediment gable zinc roof tying cleanly into main hipped slope
    yb_ped = 0.0
    b.sloped_quad("zinc_roof", (-hpw - 0.26, yb_ped, z_ped_base - 0.06), (-hpw - 0.26, yf - 0.18, z_ped_base - 0.06), (0.0, yf - 0.18, z_ped_pk + 0.14), (0.0, yb_ped, z_ped_pk + 0.14), u_dir=(0, 1, 0))
    b.sloped_quad("zinc_roof", (hpw + 0.26, yf - 0.18, z_ped_base - 0.06), (hpw + 0.26, yb_ped, z_ped_base - 0.06), (0.0, yb_ped, z_ped_pk + 0.14), (0.0, yf - 0.18, z_ped_pk + 0.14), u_dir=(0, 1, 0))
    b.cyl("flashing", (0, yf - 0.20, z_ped_pk + 0.14), (0, yb_ped, z_ped_pk + 0.14), 0.075, segs=5)
    # Rake trim boards + decorative round ocular attic window in pediment!
    b.cyl("trim", (-hpw - 0.24, yf - 0.16, z_ped_base - 0.04), (0.0, yf - 0.16, z_ped_pk + 0.12), 0.09, segs=4)
    b.cyl("trim", (hpw + 0.24, yf - 0.16, z_ped_base - 0.04), (0.0, yf - 0.16, z_ped_pk + 0.12), 0.09, segs=4)
    # Ocular round window (ring + glass disc)
    oz = z_ped_base + 0.78
    b.cyl("trim", (0, yf - 0.06, oz), (0, yf + 0.02, oz), 0.48, 0.48, segs=12, cap=True)
    b.cyl("glass", (0, yf - 0.08, oz), (0, yf - 0.05, oz), 0.36, 0.36, segs=12, cap=True)
    b.box("wood", (0, yf - 0.085, oz), (0.72, 0.03, 0.035))
    b.box("wood", (0, yf - 0.085, oz), (0.035, 0.03, 0.72))

    # --- Hipped Oxide-Red Corrugated Zinc Roof + Dormers + Chimneys + Gutters ---
    ew, ed = HW + OVERHANG, HD + OVERHANG
    rx = ew - ed
    b.box("trim", (0, 0, Z_F2_TOP + 0.10), (ew * 2, ed * 2, 0.12))
    for (c, s) in [((0, -ed, Z_EAVES - 0.08), (ew * 2 + 0.06, 0.08, 0.28)),
                   ((0, ed, Z_EAVES - 0.08), (ew * 2 + 0.06, 0.08, 0.28)),
                   ((-ew, 0, Z_EAVES - 0.08), (0.08, ed * 2 + 0.06, 0.28)),
                   ((ew, 0, Z_EAVES - 0.08), (0.08, ed * 2 + 0.06, 0.28))]:
        b.box("trim", c, s)

    sw, se, ne, nw = (-ew, -ed, Z_EAVES), (ew, -ed, Z_EAVES), (ew, ed, Z_EAVES), (-ew, ed, Z_EAVES)
    rl, rr = (-rx, 0.0, Z_RIDGE), (rx, 0.0, Z_RIDGE)
    b.sloped_quad("zinc_roof", sw, se, rr, rl, u_dir=(1, 0, 0))
    b.sloped_quad("zinc_roof", ne, nw, rl, rr, u_dir=(1, 0, 0))
    b.face("zinc_roof", (nw, sw, rl), uv_coords=[(nw[1], 0), (sw[1], 0), (0, math.hypot(ed, Z_RIDGE - Z_EAVES))])
    b.face("zinc_roof", (se, ne, rr), uv_coords=[(se[1], 0), (ne[1], 0), (0, math.hypot(ed, Z_RIDGE - Z_EAVES))])
    b.quad("flashing", sw, nw, ne, se)
    b.cyl("flashing", rl, rr, 0.09, segs=5)
    for cp, rp in ((sw, rl), (nw, rl), (se, rr), (ne, rr)):
        b.cyl("flashing", cp, rp, 0.07, segs=5)

    # 2 front dormers flanking the pediment + 2 rear dormers
    for dx in (-6.75, 6.75):
        add_dormer(b, dx, -3.55, 8.75, face_dir=-1)
    for dx in (-6.2, 6.2):
        add_dormer(b, dx, 3.55, 8.75, face_dir=1)

    # Gutters & corner downspouts
    go, gz = 0.095, Z_EAVES - 0.14
    for pa, pb in [((-ew - go, -ed - go, gz), (ew + go, -ed - go, gz)),
                   ((-ew - go, ed + go, gz), (ew + go, ed + go, gz)),
                   ((-ew - go, -ed - go, gz), (-ew - go, ed + go, gz)),
                   ((ew + go, -ed - go, gz), (ew + go, ed + go, gz))]:
        b.cyl("flashing", pa, pb, 0.07, segs=6)
    for sx in (-1, 1):
        for sy in (-1, 1):
            dx, dy = sx * (HW + 0.06), sy * (HD + 0.06)
            b.cyl("flashing", (sx * (ew - 0.10), sy * (ed + 0.05), gz), (dx, dy, Z_F2_TOP - 0.10), 0.048, segs=6)
            b.cyl("flashing", (dx, dy, Z_GROUND + 0.06), (dx, dy, Z_F2_TOP - 0.10), 0.048, segs=6)
            for sz in (1.7, 4.4, 6.9):
                b.box("iron", (dx, dy, sz), (0.13, 0.13, 0.045))

    # Twin weathered brick chimneys
    for cx in (-2.4, 2.4):
        cy = 2.15
        b.box("brick", (cx, cy, 10.65), (0.95, 0.95, 2.35))
        b.box("brick", (cx, cy, 11.88), (1.12, 1.12, 0.18))
        b.box("granite", (cx, cy, 12.02), (1.18, 1.18, 0.10))
        for px_off in (-0.22, 0.22):
            b.cyl("brick", (cx + px_off, cy, 12.06), (cx + px_off, cy, 12.44), 0.145, 0.125, segs=7, cap=True)

    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    mesh = kit.finalize_and_export(b, MAT_SPECS, BUILDING_ID, EPOCH_KEY, W, Z_EAVES, D, "ciencias_basicas_1950_club_ingles.blend")
    obj = bpy.data.objects.new("CB_1950_Preview", mesh)
    bpy.context.scene.collection.objects.link(obj)
    cam = kit.setup_coquimbo_render((-15.5, -23.0, 4.4), (0.0, 0.0, 5.2), lens=35, samples=32)
    bpy.context.scene.render.resolution_x = 1280
    bpy.context.scene.render.resolution_y = 720
    bpy.context.scene.render.filepath = os.path.join(PREVIEW_DIR, "cb_1950_hero.png")
    bpy.ops.render.render(write_still=True)

    cam.location = Vector((16.5, 21.5, 5.2))
    cam.rotation_euler = (Vector((0.0, 0.0, 5.0)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.render.resolution_x = 960
    bpy.context.scene.render.resolution_y = 600
    bpy.context.scene.render.filepath = os.path.join(PREVIEW_DIR, "cb_1950_trasera.png")
    bpy.ops.render.render(write_still=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(PREVIEW_DIR, "ciencias_basicas_1950_club_ingles.blend"))
    print("CB_DONE")

if __name__ == "__main__":
    build_cb_1950()
