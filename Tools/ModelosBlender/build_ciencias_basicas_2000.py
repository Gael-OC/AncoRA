"""
AncoRA - Ciencias Basicas 2000: Pabellon Universitario Modernizado (Coquimbo inicios de los 2000)
Replaces the procedural boxes of PaseoBuildingModelBuilder.CreateMesh with an original early-2000s
Chilean coastal university renovation (clean architectural concrete, ACM Alucobond silver & slate-cobalt
panels, reflective curtain-wall stair tower, horizontal brise-soleil, varnished timber louver accents,
steel-and-glass tensioned entry canopy, and modern angled zincalum skylight monitors).
Exact same 6-bay long / 3-bay short grid & footprint as Ciencias Basicas 1950 and 1980:
  W = 20.7 m, D = 11.5 m, H = 7.8 m (CienciasBasicas 19.9x7.4x10.7 + 0.4 m margin each side).
  Front = -Y Blender -> +Z Unity, Ground = z 0.0 -> Unity y -0.5000.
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

BUILDING_ID = "CienciasBasicas"
EPOCH_KEY = "2000"
TEX_OUT = os.path.join(kit.REPO, f"Assets/AncoRA/Paseo/_Materiales/Edificios/{BUILDING_ID}/{EPOCH_KEY}/Texturas")
os.makedirs(TEX_OUT, exist_ok=True)

W, D, H = 20.7, 11.5, 7.8
HW, HD = W * 0.5, D * 0.5
WALL_T = 0.28
Z_GROUND = 0.0
Z_PLINTH = 0.58
Z_F1_TOP = 3.95
Z_F2_TOP = 7.32
Z_PARAPET = 7.80

BAY_N_LONG = 6
BAY_W_LONG = (W - 1.70) / BAY_N_LONG   # 3.1667 m
BAY_XS = [(i - 2.5) * BAY_W_LONG for i in range(BAY_N_LONG)]

BAY_N_SHORT = 3
BAY_W_SHORT = (D - 1.70) / BAY_N_SHORT # 3.2667 m
BAY_YS = [(i - 1.0) * BAY_W_SHORT for i in range(BAY_N_SHORT)]

MAT_SPECS = {
    "granite_dark":   dict(name="Granite_Base00",     color=[1, 1, 1, 1],            albedo="granite_dark_albedo.png",     normal="granite_dark_normal.png",     metallic=0.04, roughness=0.44, normalScale=0.95, isGlass=False, emissive=[0, 0, 0]),
    "concrete_clean": dict(name="Concrete_Clean00",   color=[1, 1, 1, 1],            albedo="concrete_clean_albedo.png",   normal="concrete_clean_normal.png",   metallic=0.0,  roughness=0.78, normalScale=0.90, isGlass=False, emissive=[0, 0, 0]),
    "acm_silver":     dict(name="ACM_Silver00",       color=[1, 1, 1, 1],            albedo="acm_silver_albedo.png",       normal="acm_silver_normal.png",       metallic=0.72, roughness=0.30, normalScale=1.05, isGlass=False, emissive=[0, 0, 0]),
    "acm_cobalt":     dict(name="ACM_Cobalt00",       color=[1, 1, 1, 1],            albedo="acm_cobalt_albedo.png",       normal="acm_cobalt_normal.png",       metallic=0.58, roughness=0.32, normalScale=1.00, isGlass=False, emissive=[0, 0, 0]),
    "brick_restored": dict(name="Brick_Restored00",   color=[1, 1, 1, 1],            albedo="brick_cb00_albedo.png",       normal="brick_cb00_normal.png",       metallic=0.0,  roughness=0.84, normalScale=1.15, isGlass=False, emissive=[0, 0, 0]),
    "wood_varnish":   dict(name="Wood_Louver00",      color=[1, 1, 1, 1],            albedo="wood_cb00_albedo.png",        normal="wood_cb00_normal.png",        metallic=0.0,  roughness=0.38, normalScale=0.85, isGlass=False, emissive=[0, 0, 0]),
    "zinc_roof":      dict(name="Zinc_Roof_CB00",     color=[1, 1, 1, 1],            albedo="zinc_cb00_albedo.png",        normal="zinc_cb00_normal.png",        metallic=0.70, roughness=0.40, normalScale=1.10, isGlass=False, emissive=[0, 0, 0]),
    "alum_silver":    dict(name="Alum_Anodized00",    color=[0.74, 0.76, 0.78, 1],   albedo="",                            normal="",                            metallic=0.76, roughness=0.28, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "steel_charcoal": dict(name="Steel_Slate00",      color=[0.18, 0.21, 0.25, 1],   albedo="",                            normal="",                            metallic=0.45, roughness=0.40, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "flashing":       dict(name="Alum_Coping00",      color=[0.64, 0.66, 0.68, 1],   albedo="",                            normal="",                            metallic=0.68, roughness=0.36, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "glass":          dict(name="Glass_Curtain00",    color=[0.06, 0.14, 0.21, 1],   albedo="",                            normal="",                            metallic=0.24, roughness=0.04, normalScale=1.0,  isGlass=True,  emissive=[0, 0, 0]),
    "lantern_glow":   dict(name="Entry_LED00",        color=[0.96, 0.95, 0.90, 1],   albedo="",                            normal="",                            metallic=0.0,  roughness=0.18, normalScale=1.0,  isGlass=False, emissive=[1.20, 1.16, 1.05]),
}

UV_SCALES = {
    "granite_dark": 0.62,
    "concrete_clean": 0.40,
    "acm_silver": 0.45,
    "acm_cobalt": 0.48,
    "brick_restored": 0.92,
    "wood_varnish": 0.85,
    "zinc_roof": 0.72,
}


def gen_textures():
    kit.tex_dark_granite(TEX_OUT, "granite_dark", (0.058, 0.064, 0.072), (0.105, 0.114, 0.126), rows=4, cols=2, seed=2201)
    kit.tex_concrete_clean(TEX_OUT, "concrete_clean", (0.34, 0.348, 0.346), (0.455, 0.462, 0.456), panels_x=2, panels_y=2, seed=2211)
    kit.tex_acm_panel(TEX_OUT, "acm_silver", (0.33, 0.355, 0.382), (0.44, 0.465, 0.492), cols=2, rows=4, joint_dark=0.32, seed=2221)
    kit.tex_acm_panel(TEX_OUT, "acm_cobalt", (0.036, 0.095, 0.215), (0.060, 0.138, 0.285), cols=2, rows=2, joint_dark=0.28, seed=2231)
    kit.tex_brick_restored(TEX_OUT, "brick_cb00", (0.150, 0.048, 0.026), (0.265, 0.095, 0.050), mortar_c=(0.30, 0.28, 0.245), rows=14, cols=5, seed=2241)
    kit.tex_wood_varnished(TEX_OUT, "wood_cb00", (0.145, 0.068, 0.028), (0.275, 0.138, 0.056), planks=6, horizontal=False, seed=2251)
    kit.tex_standing_seam_zinc(TEX_OUT, "zinc_cb00", (0.115, 0.132, 0.148), (0.185, 0.206, 0.224), seams=8, seed=2261)


def add_curtain_window(b, origin, axis_u, axis_n, u0, u1, z0, z1, mullions=3, brise_soleil=False):
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    bo = Vector(origin)
    # Brushed aluminum drip sill
    b.bf("alum_silver", u0 - 0.05, u1 + 0.05, z0 - 0.07, z0 + 0.02, -0.22, 0.14, origin, axis_u, axis_n, skip_back=True)
    fw = 0.05
    b.bf("steel_charcoal", u0, u1, z0, z0 + fw, -0.20, -0.06, origin, axis_u, axis_n, skip_back=True)
    b.bf("steel_charcoal", u0, u1, z1 - fw, z1, -0.20, -0.06, origin, axis_u, axis_n, skip_back=True)
    b.bf("steel_charcoal", u0, u0 + fw, z0, z1, -0.20, -0.06, origin, axis_u, axis_n, skip_back=True)
    b.bf("steel_charcoal", u1 - fw, u1, z0, z1, -0.20, -0.06, origin, axis_u, axis_n, skip_back=True)
    b.quad("glass",
           bo + au * (u0 + fw) + az * (z0 + fw) + an * -0.14,
           bo + au * (u1 - fw) + az * (z0 + fw) + an * -0.14,
           bo + au * (u1 - fw) + az * (z1 - fw) + an * -0.14,
           bo + au * (u0 + fw) + az * (z1 - fw) + an * -0.14,
           uvs=[(0, 0), (max(1.0, (u1 - u0) / 1.3), 0), (max(1.0, (u1 - u0) / 1.3), 1.0), (0, 1.0)])
    # Crisp silver anodized horizontal transom + vertical mullions
    zt = z0 + (z1 - z0) * 0.72
    b.bf("alum_silver", u0 + fw, u1 - fw, zt - 0.024, zt + 0.024, -0.16, -0.05, origin, axis_u, axis_n)
    for mi in range(1, mullions):
        um = u0 + (u1 - u0) * mi / mullions
        b.bf("alum_silver", um - 0.024, um + 0.024, z0 + fw, z1 - fw, -0.16, -0.05, origin, axis_u, axis_n)

    if brise_soleil:
        # Signature early-2000s horizontal cantilevered aluminum sunshade visor (parasol horizontal)
        proj = 0.68
        for us in (u0 + 0.06, u1 - 0.06):
            b.bf("steel_charcoal", us - 0.028, us + 0.028, z1 - 0.04, z1 + 0.08, 0.0, proj, origin, axis_u, axis_n)
        for bi in range(4):
            bd = 0.14 + bi * 0.16
            bz = z1 + 0.04 - bi * 0.015
            b.bf("alum_silver", u0 - 0.04, u1 + 0.04, bz - 0.02, bz + 0.02, bd - 0.045, bd + 0.045, origin, axis_u, axis_n)


def add_vertical_wood_fin_bay(b, origin, axis_u, axis_n, u0, u1, z0, z1, n=6):
    b.bf("steel_charcoal", u0, u1, z0, z0 + 0.04, 0.04, 0.28, origin, axis_u, axis_n)
    b.bf("steel_charcoal", u0, u1, z1 - 0.04, z1, 0.04, 0.28, origin, axis_u, axis_n)
    for i in range(n):
        us = u0 + (u1 - u0) * (i + 0.5) / n
        b.bf("wood_varnish", us - 0.032, us + 0.032, z0 + 0.04, z1 - 0.04, 0.07, 0.24, origin, axis_u, axis_n)


def build_facade(b, origin, axis_u, axis_n, length, bay_cs, is_front=False, is_back=False):
    hw = length * 0.5
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    bo = Vector(origin)
    holes_f1, holes_f2 = [], []

    if is_front:
        for i, bx in enumerate(bay_cs):
            if i == 5:
                # Covered by the front-right glass curtain-wall stair tower!
                continue
            elif i == 2:
                holes_f1.append(dict(u0=bx - 1.24, u1=bx + 1.24, z0=0.08, z1=3.48))
            else:
                holes_f1.append(dict(u0=bx - 1.24, u1=bx + 1.24, z0=1.22, z1=3.26))
            holes_f2.append(dict(u0=bx - 1.24, u1=bx + 1.24, z0=4.78, z1=6.78))
    elif is_back:
        for i, bx in enumerate(bay_cs):
            if i == 2:
                holes_f1.append(dict(u0=bx - 1.15, u1=bx + 1.15, z0=0.08, z1=3.25))
            else:
                holes_f1.append(dict(u0=bx - 1.20, u1=bx + 1.20, z0=1.22, z1=3.26))
            holes_f2.append(dict(u0=bx - 1.20, u1=bx + 1.20, z0=4.80, z1=6.78))
    else:
        for by in bay_cs:
            holes_f1.append(dict(u0=by - 1.18, u1=by + 1.18, z0=1.22, z1=3.26))
            holes_f2.append(dict(u0=by - 1.18, u1=by + 1.18, z0=4.80, z1=6.78))

    # Dark basalt granite plinth
    kit.wall_band(b, origin, axis_u, axis_n, hw, "granite_dark", Z_GROUND, Z_PLINTH, -WALL_T, 0.045, holes_f1)
    # Restored warm brick infill panels on ground floor (subtle architectural continuity with 1980!)
    kit.wall_band(b, origin, axis_u, axis_n, hw, "brick_restored", Z_PLINTH, Z_F1_TOP - 0.14, -WALL_T, 0.0, holes_f1)
    # Clean precast concrete spandrel/beam between floors + subtle cobalt ACM accent band
    b.bf("concrete_clean", -hw - 0.08, hw + 0.08, Z_F1_TOP - 0.14, Z_F1_TOP + 0.24, -0.06, 0.14, origin, axis_u, axis_n, skip_back=True)
    b.bf("acm_cobalt", -hw - 0.09, hw + 0.09, Z_F1_TOP + 0.24, Z_F1_TOP + 0.62, -0.04, 0.08, origin, axis_u, axis_n, skip_back=True)
    # Upper floor clean architectural concrete cladding
    kit.wall_band(b, origin, axis_u, axis_n, hw, "concrete_clean", Z_F1_TOP + 0.62, Z_F2_TOP, -WALL_T, 0.0, holes_f2)
    # Crisp ACM silver fascia parapet crown (solid inner wall so roof deck stays enclosed from above!)
    b.bf("acm_silver", -hw - 0.10, hw + 0.10, Z_F2_TOP, Z_PARAPET, -0.10, 0.16, origin, axis_u, axis_n, skip_back=False)
    b.bf("acm_cobalt", -hw - 0.12, hw + 0.12, Z_PARAPET - 0.18, Z_PARAPET - 0.05, 0.14, 0.20, origin, axis_u, axis_n)

    # Clean structural columns dividing bays
    if is_front or is_back:
        n_bays = BAY_N_LONG
        bw = BAY_W_LONG
        for i in range(n_bays + 1):
            px = -n_bays * 0.5 * bw + i * bw
            b.bf("concrete_clean", px - 0.22, px + 0.22, Z_PLINTH, Z_F2_TOP, -0.02, 0.16, origin, axis_u, axis_n, skip_back=True)
    else:
        n_bays = BAY_N_SHORT
        bw = BAY_W_SHORT
        for i in range(n_bays + 1):
            py = -n_bays * 0.5 * bw + i * bw
            # Slightly proud of the 0.14 spandrel beam to avoid coplanar z-fighting
            b.bf("concrete_clean", py - 0.20, py + 0.20, Z_PLINTH, Z_F2_TOP, -0.02, 0.165, origin, axis_u, axis_n, skip_back=True)

    # Corner sleek aluminum vertical trims
    for su in (-hw, hw):
        b.bf("acm_silver", su - 0.22, su + 0.22, Z_PLINTH, Z_PARAPET, -0.04, 0.18, origin, axis_u, axis_n, skip_back=True)

    # Windows & Entrance
    if is_front:
        for i, h in enumerate(holes_f1):
            if abs((h["u0"] + h["u1"]) * 0.5 - bay_cs[2]) < 0.2:
                u0, u1, z0, z1 = h["u0"], h["u1"], h["z0"], h["z1"]
                # Granite entry platform + wide steps
                b.bf("granite_dark", u0 - 1.35, u1 + 1.35, Z_GROUND, 0.14, -0.10, 2.25, origin, axis_u, axis_n, skip_back=True)
                b.bf("granite_dark", u0 - 1.05, u1 + 1.05, 0.14, 0.28, -0.10, 1.80, origin, axis_u, axis_n, skip_back=True)
                # Double-height contemporary glass entrance framed in hollow steel frame & warm wood soffit
                b.bf("steel_charcoal", u0 - 0.10, u0 + 0.06, 0.28, z1 + 0.08, -0.22, 0.14, origin, axis_u, axis_n, skip_back=True)
                b.bf("steel_charcoal", u1 - 0.06, u1 + 0.10, 0.28, z1 + 0.08, -0.22, 0.14, origin, axis_u, axis_n, skip_back=True)
                b.bf("steel_charcoal", u0 - 0.10, u1 + 0.10, z1 - 0.04, z1 + 0.08, -0.22, 0.14, origin, axis_u, axis_n, skip_back=True)
                b.quad("glass",
                       bo + au * (u0 + 0.06) + az * 0.30 + an * -0.14,
                       bo + au * (u1 - 0.06) + az * 0.30 + an * -0.14,
                       bo + au * (u1 - 0.06) + az * (z1 - 0.04) + an * -0.14,
                       bo + au * (u0 + 0.06) + az * (z1 - 0.04) + an * -0.14,
                       uvs=[(0, 0), (2.2, 0), (2.2, 1.8), (0, 1.8)])
                b.bf("alum_silver", (u0 + u1) * 0.5 - 0.03, (u0 + u1) * 0.5 + 0.03, 0.30, z1 - 0.04, -0.18, -0.05, origin, axis_u, axis_n)
                b.bf("alum_silver", u0 + 0.06, u1 - 0.06, 2.48, 2.55, -0.18, -0.05, origin, axis_u, axis_n)
                # Stainless push bars
                for dx in (-0.18, 0.18):
                    cx = (u0 + u1) * 0.5 + dx
                    b.cyl("alum_silver", bo + au * cx + az * 1.10 + an * -0.03,
                          bo + au * cx + az * 1.58 + an * -0.03, 0.018, segs=6)
                # Cantilevered early-2000s high-tech steel & glass portico canopy with tension rods!
                pu0, pu1 = u0 - 1.15, u1 + 1.15
                pc_z = 3.82
                b.bf("steel_charcoal", pu0, pu1, pc_z, pc_z + 0.14, 0.0, 2.38, origin, axis_u, axis_n)
                b.bf("acm_silver", pu0 - 0.04, pu1 + 0.04, pc_z + 0.04, pc_z + 0.20, 2.26, 2.44, origin, axis_u, axis_n)
                b.bf("acm_cobalt", pu0, pu1, pc_z + 0.10, pc_z + 0.18, 2.40, 2.46, origin, axis_u, axis_n)
                # Warm timber soffit inset + LED downlight strips under canopy
                b.bf("wood_varnish", pu0 + 0.18, pu1 - 0.18, pc_z - 0.03, pc_z + 0.01, 0.12, 2.18, origin, axis_u, axis_n)
                for lx in (pu0 + 0.9, (pu0 + pu1) * 0.5, pu1 - 0.9):
                    b.bf("lantern_glow", lx - 0.30, lx + 0.30, pc_z - 0.05, pc_z - 0.02, 1.05, 1.32, origin, axis_u, axis_n)
                # Twin slender brushed-steel round columns + diagonal tension rods
                for cx in (pu0 + 0.36, pu1 - 0.36):
                    b.cyl("alum_silver", bo + au * cx + az * 0.14 + an * 2.12,
                          bo + au * cx + az * pc_z + an * 2.12, 0.105, segs=10)
                    b.cyl("steel_charcoal", bo + au * cx + az * 0.14 + an * 2.12,
                          bo + au * cx + az * 0.32 + an * 2.12, 0.15, segs=10, cap=True)
                    # Signature 2000s diagonal tension rod to upper spandrel
                    b.cyl("alum_silver", bo + au * cx + az * (pc_z + 0.18) + an * 2.12,
                          bo + au * cx + az * (pc_z + 1.15) + an * 0.12, 0.018, segs=5)
                # Subtle blank brushed-aluminum architectural signboard fascia (no text)
                b.bf("acm_silver", pu0 + 0.30, pu1 - 0.30, pc_z + 0.22, pc_z + 0.62, 0.10, 0.18, origin, axis_u, axis_n)
                # Warm timber vertical louver accents framing bay 2 on upper level (clear of brise-soleil)
                add_vertical_wood_fin_bay(b, origin, axis_u, axis_n, u0 - 0.50, u0 - 0.06, Z_F1_TOP + 0.68, 6.72, n=4)
                add_vertical_wood_fin_bay(b, origin, axis_u, axis_n, u1 + 0.06, u1 + 0.50, Z_F1_TOP + 0.68, 6.72, n=4)
            else:
                add_curtain_window(b, origin, axis_u, axis_n, h["u0"], h["u1"], h["z0"], h["z1"], mullions=3, brise_soleil=False)

        for i, h in enumerate(holes_f2):
            add_curtain_window(b, origin, axis_u, axis_n, h["u0"], h["u1"], h["z0"], h["z1"], mullions=3, brise_soleil=(i != 5))
    elif is_back:
        for i, h in enumerate(holes_f1):
            if i == 2:
                u0, u1, z0, z1 = h["u0"], h["u1"], h["z0"], h["z1"]
                b.bf("granite_dark", u0 - 0.35, u1 + 0.35, Z_GROUND, 0.14, -0.10, 0.90, origin, axis_u, axis_n, skip_back=True)
                # Hollow steel frame (left, right, top)
                b.bf("steel_charcoal", u0 - 0.08, u0 + 0.06, 0.14, z1 + 0.06, -0.22, 0.12, origin, axis_u, axis_n, skip_back=True)
                b.bf("steel_charcoal", u1 - 0.06, u1 + 0.08, 0.14, z1 + 0.06, -0.22, 0.12, origin, axis_u, axis_n, skip_back=True)
                b.bf("steel_charcoal", u0 - 0.08, u1 + 0.08, z1 - 0.04, z1 + 0.06, -0.22, 0.12, origin, axis_u, axis_n, skip_back=True)
                b.quad("glass",
                       bo + au * (u0 + 0.06) + az * 0.18 + an * -0.14,
                       bo + au * (u1 - 0.06) + az * 0.18 + an * -0.14,
                       bo + au * (u1 - 0.06) + az * (z1 - 0.04) + an * -0.14,
                       bo + au * (u0 + 0.06) + az * (z1 - 0.04) + an * -0.14,
                       uvs=[(0, 0), (1.8, 0), (1.8, 1.8), (0, 1.8)])
                b.bf("acm_silver", u0 - 0.45, u1 + 0.45, z1 + 0.16, z1 + 0.28, 0.0, 0.95, origin, axis_u, axis_n)
            else:
                add_curtain_window(b, origin, axis_u, axis_n, h["u0"], h["u1"], h["z0"], h["z1"], mullions=3)
        for h in holes_f2:
            add_curtain_window(b, origin, axis_u, axis_n, h["u0"], h["u1"], h["z0"], h["z1"], mullions=3, brise_soleil=True)
    else:
        for h in holes_f1:
            add_curtain_window(b, origin, axis_u, axis_n, h["u0"], h["u1"], h["z0"], h["z1"], mullions=3)
        for h in holes_f2:
            add_curtain_window(b, origin, axis_u, axis_n, h["u0"], h["u1"], h["z0"], h["z1"], mullions=3, brise_soleil=True)

    # Contemporary cylinder wall sconces mounted flush on structural columns
    if is_front or is_back:
        for sx in (-6.33, 0.0, 6.33):
            kit.add_wall_sconce(b, origin, axis_u, axis_n, sx, 2.50, d_wall=0.16)


def build_cb_2000():
    gen_textures()
    mats = kit.make_preview_mats(MAT_SPECS, TEX_OUT)
    b = kit.OptBuilder(mats, uv_scales=UV_SCALES)

    build_facade(b, (0, -HD, 0), (1, 0, 0), (0, -1, 0), W, BAY_XS, is_front=True)
    build_facade(b, (0, HD, 0), (-1, 0, 0), (0, 1, 0), W, [-x for x in reversed(BAY_XS)], is_back=True)
    build_facade(b, (HW, 0, 0), (0, 1, 0), (1, 0, 0), D, BAY_YS)
    build_facade(b, (-HW, 0, 0), (0, -1, 0), (-1, 0, 0), D, [-y for y in reversed(BAY_YS)])

    # Signature remodeled 2000 curtain-wall stair/atrium tower on front-right corner (+X, -Y)
    # Replaces 1980's raw concrete celosía tower!
    tx0, tx1 = BAY_XS[5] - BAY_W_LONG * 0.5 + 0.05, HW + 0.30
    ty0, ty1 = -HD - 1.05, -HD + 1.20
    tz_top = Z_PARAPET + 1.15  # 8.95 m (> target H 7.8 m!)
    tcx, tcy = (tx0 + tx1) * 0.5, (ty0 + ty1) * 0.5
    tw, td = tx1 - tx0, ty1 - ty0
    # Granite base + solid core framed in ACM silver & cobalt cladding
    b.box("granite_dark", (tcx, tcy, Z_PLINTH * 0.5), (tw + 0.06, td + 0.06, Z_PLINTH))
    b.box("acm_silver", (tcx, tcy, (Z_PLINTH + tz_top - 0.52) * 0.5), (tw - 0.08, td - 0.08, tz_top - 0.52 - Z_PLINTH))
    # Prominent cobalt crown cap & cantilevered thin visor overhang
    b.box("acm_cobalt", (tcx, tcy, tz_top - 0.26), (tw + 0.24, td + 0.24, 0.52))
    b.box("flashing", (tcx, tcy, tz_top + 0.04), (tw + 0.32, td + 0.32, 0.08))
    # Front (-Y) and right (+X) sleek dark-blue reflective curtain-wall glass faces!
    gw0, gw1 = tx0 + 0.26, tx1 - 0.26
    gz0, gz1 = Z_PLINTH + 0.20, tz_top - 0.72
    b.quad("glass", (gw0, ty0 - 0.04, gz0), (gw1, ty0 - 0.04, gz0), (gw1, ty0 - 0.04, gz1), (gw0, ty0 - 0.04, gz1),
           uvs=[(0, 0), (2.4, 0), (2.4, 4.0), (0, 4.0)])
    # Right side curtain wall strip on projecting nose
    b.quad("glass", (tx1 + 0.04, ty0 + 0.26, gz0), (tx1 + 0.04, -HD - 0.02, gz0), (tx1 + 0.04, -HD - 0.02, gz1), (tx1 + 0.04, ty0 + 0.26, gz1),
           uvs=[(0, 0), (0.8, 0), (0.8, 4.0), (0, 4.0)])
    # Curtain-wall silver anodized mullion grid on front (-Y); verticals proud 5mm to prevent cross-joint z-fighting
    for mi in range(5):
        mx = gw0 + (gw1 - gw0) * mi / 4.0
        b.box("alum_silver", (mx, ty0 - 0.078, (gz0 + gz1) * 0.5), (0.07, 0.095, gz1 - gz0))
    for ti in range(6):
        mz = gz0 + (gz1 - gz0) * ti / 5.0
        b.box("alum_silver", ((gw0 + gw1) * 0.5, ty0 - 0.068, mz), (gw1 - gw0 + 0.08, 0.085, 0.07))
    # Side nose transom bars
    for ti in range(6):
        mz = gz0 + (gz1 - gz0) * ti / 5.0
        b.box("alum_silver", (tx1 + 0.068, (ty0 + 0.26 - HD - 0.02) * 0.5, mz), (0.085, (-HD - 0.02) - (ty0 + 0.26) + 0.08, 0.07))
    b.box("alum_silver", (tx1 + 0.078, ty0 + 0.26, (gz0 + gz1) * 0.5), (0.095, 0.07, gz1 - gz0))
    b.box("alum_silver", (tx1 + 0.078, -HD - 0.02, (gz0 + gz1) * 0.5), (0.095, 0.07, gz1 - gz0))

    # Flat zincalum membrane roof deck + parapet wall inner sides & coping
    b.box("zinc_roof", (0, 0, Z_F2_TOP - 0.06), (W - 0.10, D - 0.10, 0.12))
    pt = 0.28
    for (c, s) in [
        ((0, -HD + pt * 0.5, Z_PARAPET + 0.03), (W + 0.28, pt + 0.14, 0.07)),
        ((0, HD - pt * 0.5, Z_PARAPET + 0.03), (W + 0.28, pt + 0.14, 0.07)),
        ((-HW + pt * 0.5, 0, Z_PARAPET + 0.03), (pt + 0.14, D + 0.28, 0.07)),
        ((HW - pt * 0.5, 0, Z_PARAPET + 0.03), (pt + 0.14, D + 0.28, 0.07)),
    ]:
        b.box("flashing", c, s)

    # Signature 2000 university roof: 3 sleek modern zincalum + glass skylight monitors (evolved sawtooths!)
    for sx in (-5.0, -0.4, 4.2):
        sw, sd = 3.6, 4.2
        z_b = Z_F2_TOP
        z_pk = Z_PARAPET + 1.05  # 8.85 m
        # Clean standing-seam zincalum angled rear roof
        b.sloped_quad("zinc_roof",
                      (sx - sw * 0.5, sd * 0.5, z_b + 0.18),
                      (sx + sw * 0.5, sd * 0.5, z_b + 0.18),
                      (sx + sw * 0.5, -sd * 0.5, z_pk),
                      (sx - sw * 0.5, -sd * 0.5, z_pk),
                      u_dir=(1, 0, 0))
        # ACM silver side cheeks
        for sgn in (-1, 1):
            px = sx + sgn * (sw * 0.5)
            p0, p1, p2 = (px, -sd * 0.5, z_b), (px, sd * 0.5, z_b + 0.18), (px, -sd * 0.5, z_pk)
            if sgn < 0:
                b.face("acm_silver", (p1, p0, p2))
            else:
                b.face("acm_silver", (p0, p1, p2))
        # Front glazed monitor face (-Y)
        b.quad("glass",
               (sx - sw * 0.5 + 0.08, -sd * 0.5, z_b + 0.26),
               (sx + sw * 0.5 - 0.08, -sd * 0.5, z_b + 0.26),
               (sx + sw * 0.5 - 0.08, -sd * 0.5, z_pk - 0.06),
               (sx - sw * 0.5 + 0.08, -sd * 0.5, z_pk - 0.06),
               uvs=[(0, 0), (2.2, 0), (2.2, 1.0), (0, 1.0)])
        b.box("steel_charcoal", (sx, -sd * 0.5 - 0.02, z_pk - 0.02), (sw + 0.16, 0.12, 0.10))
        for mi in (-1.1, 0.0, 1.1):
            b.box("alum_silver", (sx + mi, -sd * 0.5 - 0.03, (z_b + 0.26 + z_pk) * 0.5), (0.06, 0.08, z_pk - (z_b + 0.26)))
        b.box("flashing", (sx, -sd * 0.5 - 0.05, z_pk + 0.05), (sw + 0.24, 0.22, 0.05))

    # Corner sleek aluminum rainwater downspouts (strictly z >= 0.0!)
    for sx in (-1, 1):
        for sy in (-1, 1):
            if sx == 1 and sy == -1:
                continue  # occupied by curtain-wall tower
            dx, dy = sx * (HW + 0.10), sy * (HD + 0.10)
            b.cyl("alum_silver", (dx, dy, 0.05), (dx, dy, Z_F2_TOP + 0.08), 0.052, segs=6)
            for sz in (1.5, 4.1, 6.6):
                b.box("steel_charcoal", (dx, dy, sz), (0.14, 0.14, 0.045))

    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    mesh = kit.finalize_and_export(
        b, MAT_SPECS, BUILDING_ID, EPOCH_KEY, W, H, D,
        "ciencias_basicas_2000_facultad.blend",
        open_mat_keys=("glass", "zinc_roof", "acm_silver")
    )
    obj = bpy.data.objects.new("CB_2000_Preview", mesh)
    bpy.context.scene.collection.objects.link(obj)

    cam = kit.setup_coquimbo_render((16.5, -23.5, 4.6), (0.0, 0.0, 4.2), lens=35, samples=32)
    bpy.context.scene.render.resolution_x = 1280
    bpy.context.scene.render.resolution_y = 720
    bpy.context.scene.render.filepath = os.path.join(PREVIEW_DIR, "cb_2000_hero.png")
    bpy.ops.render.render(write_still=True)

    cam.location = Vector((-17.5, 22.0, 5.2))
    cam.rotation_euler = (Vector((0.0, 0.0, 4.0)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.render.resolution_x = 960
    bpy.context.scene.render.resolution_y = 600
    bpy.context.scene.render.filepath = os.path.join(PREVIEW_DIR, "cb_2000_trasera.png")
    bpy.ops.render.render(write_still=True)

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(PREVIEW_DIR, "ciencias_basicas_2000_facultad.blend"))
    print("CB_2000_DONE")


if __name__ == "__main__":
    build_cb_2000()
