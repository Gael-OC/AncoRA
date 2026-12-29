"""
AncoRA - Teologia 2000: Casona Restaurada / Centro Cultural (Zona de Conservacion Historica Coquimbo)
Replaces the procedural boxes of PaseoBuildingModelBuilder.CreateMesh with an original 2000-era
Coquimbo heritage restoration blended with restrained early-2000s steel-and-glass intervention.
Exact same 7-bay long / 3-bay short grid & footprint as Teologia 1950 and 1980:
  W = 23.1 m, D = 11.5 m, H = 8.7 m (Teologia 22.3x8.3x10.7 + 0.4 m margin each side).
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

BUILDING_ID = "Teologia"
EPOCH_KEY = "2000"
TEX_OUT = os.path.join(kit.REPO, f"Assets/AncoRA/Paseo/_Materiales/Edificios/{BUILDING_ID}/{EPOCH_KEY}/Texturas")
os.makedirs(TEX_OUT, exist_ok=True)

W, D, H = 23.1, 11.5, 8.7
HW, HD = W * 0.5, D * 0.5
WALL_T = 0.28
Z_GROUND = 0.0
Z_PLINTH = 0.72
Z_F1_TOP = 4.42
Z_F2_TOP = 8.42
Z_EAVES = 8.70  # exact target H = 8.7 m; hipped roof & contemporary glazed mirador rise above H

BAY_N_LONG = 7
BAY_W_LONG = (W - 1.50) / BAY_N_LONG   # 3.0857 m
BAY_XS = [(i - 3.0) * BAY_W_LONG for i in range(BAY_N_LONG)]

BAY_N_SHORT = 3
BAY_W_SHORT = (D - 1.50) / BAY_N_SHORT # 3.3333 m
BAY_YS = [(i - 1.0) * BAY_W_SHORT for i in range(BAY_N_SHORT)]

MAT_SPECS = {
    "stone_clean":    dict(name="Stone_Plinth00",     color=[1, 1, 1, 1],            albedo="stone_clean_albedo.png",      normal="stone_clean_normal.png",      metallic=0.0,  roughness=0.82, normalScale=1.10, isGlass=False, emissive=[0, 0, 0]),
    "stucco_sand":    dict(name="Stucco_Sand00",      color=[1, 1, 1, 1],            albedo="stucco_sand_albedo.png",      normal="stucco_sand_normal.png",      metallic=0.0,  roughness=0.80, normalScale=0.78, isGlass=False, emissive=[0, 0, 0]),
    "clapboard_teal": dict(name="Clapboard_Coastal00",color=[1, 1, 1, 1],            albedo="clapboard_teal_albedo.png",   normal="clapboard_teal_normal.png",   metallic=0.0,  roughness=0.62, normalScale=1.15, isGlass=False, emissive=[0, 0, 0]),
    "zinc_roof":      dict(name="Zinc_Standing00",    color=[1, 1, 1, 1],            albedo="zinc_standing_albedo.png",    normal="zinc_standing_normal.png",    metallic=0.72, roughness=0.38, normalScale=1.15, isGlass=False, emissive=[0, 0, 0]),
    "wood_varnish":   dict(name="Wood_Varnish00",     color=[1, 1, 1, 1],            albedo="wood_varnish_albedo.png",     normal="wood_varnish_normal.png",     metallic=0.0,  roughness=0.36, normalScale=0.85, isGlass=False, emissive=[0, 0, 0]),
    "awning_navy":    dict(name="Awning_Coastal00",   color=[1, 1, 1, 1],            albedo="awning_coastal_albedo.png",   normal="awning_coastal_normal.png",   metallic=0.0,  roughness=0.88, normalScale=0.70, isGlass=False, emissive=[0, 0, 0]),
    "trim_ivory":     dict(name="Trim_Ivory00",       color=[0.90, 0.87, 0.81, 1],   albedo="",                            normal="",                            metallic=0.0,  roughness=0.66, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "steel_charcoal": dict(name="Steel_Charcoal00",   color=[0.16, 0.18, 0.21, 1],   albedo="",                            normal="",                            metallic=0.42, roughness=0.42, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "brass_trim":     dict(name="Brass_Sign00",       color=[0.74, 0.58, 0.30, 1],   albedo="",                            normal="",                            metallic=0.82, roughness=0.28, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "sign_panel":     dict(name="Panel_NavySign00",   color=[0.14, 0.21, 0.31, 1],   albedo="",                            normal="",                            metallic=0.25, roughness=0.32, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "flashing":       dict(name="Zinc_Gutter00",      color=[0.42, 0.44, 0.46, 1],   albedo="",                            normal="",                            metallic=0.62, roughness=0.40, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "granite_step":   dict(name="Granite_Step00",     color=[0.48, 0.48, 0.46, 1],   albedo="",                            normal="",                            metallic=0.0,  roughness=0.72, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "glass":          dict(name="Glass_Reflective00", color=[0.07, 0.14, 0.18, 1],   albedo="",                            normal="",                            metallic=0.20, roughness=0.04, normalScale=1.0,  isGlass=True,  emissive=[0, 0, 0]),
    "lantern_glow":   dict(name="Sconce_Warm00",      color=[1.0, 0.89, 0.68, 1],    albedo="",                            normal="",                            metallic=0.0,  roughness=0.18, normalScale=1.0,  isGlass=False, emissive=[1.25, 0.96, 0.58]),
}

UV_SCALES = {
    "stone_clean": 0.58,
    "stucco_sand": 0.42,
    "clapboard_teal": 0.62,
    "zinc_roof": 0.72,
    "wood_varnish": 0.80,
    "awning_navy": 0.75,
}


def gen_textures():
    kit.tex_ashlar_clean(TEX_OUT, "stone_clean", (0.195, 0.185, 0.165), (0.315, 0.298, 0.265),
                         mortar_c=(0.155, 0.148, 0.135), rows=6, cols=3, seed=2101)
    kit.tex_stucco_clean(TEX_OUT, "stucco_sand", (0.46, 0.365, 0.275), (0.58, 0.475, 0.368), seed=2111)
    kit.tex_clapboard_restored(TEX_OUT, "clapboard_teal", (0.095, 0.215, 0.245), (0.152, 0.298, 0.330),
                               boards=9.0, seed=2121)
    kit.tex_standing_seam_zinc(TEX_OUT, "zinc_standing", (0.068, 0.082, 0.098), (0.122, 0.142, 0.162),
                               seams=8, seed=2131)
    kit.tex_wood_varnished(TEX_OUT, "wood_varnish", (0.135, 0.058, 0.022), (0.265, 0.125, 0.048),
                           planks=6, horizontal=False, seed=2141)
    kit.tex_canvas_awning(TEX_OUT, "awning_coastal", (0.032, 0.062, 0.118), (0.048, 0.085, 0.152),
                          stripe_c=(0.56, 0.51, 0.43), stripes=7, seed=2151)


def add_heritage_window(b, origin, axis_u, axis_n, u0, u1, z0, z1, mullions=1, transoms=1,
                        frame_mat="wood_varnish", trim_mat="trim_ivory", tall_balcony=False):
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    bo = Vector(origin)
    # Restored crisp ivory surround & projecting drip sill
    b.bf(trim_mat, u0 - 0.12, u1 + 0.12, z1, z1 + 0.14, -0.02, 0.09, origin, axis_u, axis_n, skip_back=True)
    b.bf(trim_mat, u0 - 0.15, u1 + 0.15, z1 + 0.14, z1 + 0.20, -0.02, 0.14, origin, axis_u, axis_n)
    b.bf(trim_mat, u0 - 0.11, u0, z0, z1, -0.02, 0.07, origin, axis_u, axis_n, skip_back=True)
    b.bf(trim_mat, u1, u1 + 0.11, z0, z1, -0.02, 0.07, origin, axis_u, axis_n, skip_back=True)
    if not tall_balcony:
        b.bf(trim_mat, u0 - 0.14, u1 + 0.14, z0 - 0.11, z0 + 0.01, -0.22, 0.15, origin, axis_u, axis_n, skip_back=True)
    # Outer varnished wood / steel frame
    fw = 0.055
    b.bf(frame_mat, u0, u1, z0, z0 + fw, -0.22, -0.08, origin, axis_u, axis_n, skip_back=True)
    b.bf(frame_mat, u0, u1, z1 - fw, z1, -0.22, -0.08, origin, axis_u, axis_n, skip_back=True)
    b.bf(frame_mat, u0, u0 + fw, z0, z1, -0.22, -0.08, origin, axis_u, axis_n, skip_back=True)
    b.bf(frame_mat, u1 - fw, u1, z0, z1, -0.22, -0.08, origin, axis_u, axis_n, skip_back=True)
    # Recessed dark reflective glass
    b.quad("glass",
           bo + au * (u0 + fw) + az * (z0 + fw) + an * -0.155,
           bo + au * (u1 - fw) + az * (z0 + fw) + an * -0.155,
           bo + au * (u1 - fw) + az * (z1 - fw) + an * -0.155,
           bo + au * (u0 + fw) + az * (z1 - fw) + an * -0.155,
           uvs=[(0, 0), (1.3, 0), (1.3, 1.8), (0, 1.8)])
    for mi in range(1, mullions + 1):
        um = u0 + (u1 - u0) * mi / (mullions + 1)
        b.bf(frame_mat, um - 0.025, um + 0.025, z0 + fw, z1 - fw, -0.19, -0.08, origin, axis_u, axis_n, skip_back=True)
    for ti in range(1, transoms + 1):
        zt = z0 + (z1 - z0) * (0.68 if transoms == 1 else ti / (transoms + 1))
        b.bf(frame_mat, u0 + fw, u1 - fw, zt - 0.022, zt + 0.022, -0.19, -0.08, origin, axis_u, axis_n, skip_back=True)


def add_timber_louvers(b, origin, axis_u, axis_n, u0, u1, z0, z1, n_slats=5, d_base=0.06):
    """Vertical varnished Oregon pine brise-soleil fins in a matte charcoal steel frame."""
    b.bf("steel_charcoal", u0 - 0.03, u1 + 0.03, z0, z0 + 0.045, d_base, d_base + 0.24, origin, axis_u, axis_n)
    b.bf("steel_charcoal", u0 - 0.03, u1 + 0.03, z1 - 0.045, z1, d_base, d_base + 0.24, origin, axis_u, axis_n)
    for i in range(n_slats):
        us = u0 + (u1 - u0) * (i + 0.5) / n_slats
        b.bf("wood_varnish", us - 0.028, us + 0.028, z0 + 0.045, z1 - 0.045, d_base + 0.03, d_base + 0.21, origin, axis_u, axis_n)


def build_facade(b, origin, axis_u, axis_n, length, bay_cs, is_front=False, is_back=False):
    hw = length * 0.5
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    bo = Vector(origin)
    is_long = is_front or is_back
    holes_f1, holes_f2 = [], []

    if is_front:
        for i, bx in enumerate(bay_cs):
            if i == 3:
                # Grand restored entrance with dark steel & glass early-2000s vestibule framing
                holes_f1.append(dict(u0=bx - 1.15, u1=bx + 1.15, z0=0.05, z1=3.55))
            else:
                holes_f1.append(dict(u0=bx - 0.80, u1=bx + 0.80, z0=1.18, z1=3.36))
            if i in (2, 3, 4):
                # Upper contemporary glazed gallery bays opening to the restored balcony
                holes_f2.append(dict(u0=bx - 0.96, u1=bx + 0.96, z0=4.68, z1=7.50))
            else:
                holes_f2.append(dict(u0=bx - 0.72, u1=bx + 0.72, z0=4.74, z1=7.42))
    elif is_back:
        for i, bx in enumerate(bay_cs):
            if i == 3:
                holes_f1.append(dict(u0=bx - 0.95, u1=bx + 0.95, z0=0.05, z1=3.30))
            else:
                holes_f1.append(dict(u0=bx - 0.76, u1=bx + 0.76, z0=1.22, z1=3.26))
            holes_f2.append(dict(u0=bx - 0.76, u1=bx + 0.76, z0=5.12, z1=7.30))
    else:
        for j, by in enumerate(bay_cs):
            holes_f1.append(dict(u0=by - 0.76, u1=by + 0.76, z0=1.22, z1=3.26))
            holes_f2.append(dict(u0=by - 0.74, u1=by + 0.74, z0=5.06, z1=7.32))

    # Ground-level clean ashlar stone plinth + crisp ivory cap
    kit.wall_band(b, origin, axis_u, axis_n, hw, "stone_clean", Z_GROUND, Z_PLINTH, -WALL_T, 0.045, holes_f1)
    kit.wall_band(b, origin, axis_u, axis_n, hw, "trim_ivory", Z_PLINTH, Z_PLINTH + 0.08, -0.05, 0.085, holes_f1)
    # Restored warm pastel sand stucco ground floor
    kit.wall_band(b, origin, axis_u, axis_n, hw, "stucco_sand", Z_PLINTH + 0.08, Z_F1_TOP, -WALL_T, 0.0, holes_f1)
    # Restored coastal slate-teal horizontal clapboard upper floor
    kit.wall_band(b, origin, axis_u, axis_n, hw, "clapboard_teal", Z_F1_TOP, Z_F2_TOP, -WALL_T, 0.0, holes_f2)
    # Crisp ivory cornice & frieze
    b.bf("trim_ivory", -hw - 0.08, hw + 0.08, Z_F2_TOP - 0.08, Z_EAVES - 0.14, -0.10, 0.12, origin, axis_u, axis_n, skip_back=True)
    b.bf("trim_ivory", -hw - 0.16, hw + 0.16, Z_EAVES - 0.14, Z_EAVES + 0.02, -0.10, 0.24, origin, axis_u, axis_n)

    # Inter-story crisp ivory stringcourse
    b.bf("trim_ivory", -hw - 0.07, hw + 0.07, Z_F1_TOP - 0.12, Z_F1_TOP + 0.09, -0.06, 0.12, origin, axis_u, axis_n, skip_back=True)
    b.bf("steel_charcoal", -hw - 0.08, hw + 0.08, Z_F1_TOP + 0.09, Z_F1_TOP + 0.13, 0.0, 0.14, origin, axis_u, axis_n)

    # Corner restored pilasters (clean ivory) + subtle bay pilasters
    for su in (-hw + 0.16, hw - 0.16):
        b.bf("trim_ivory", su - 0.20, su + 0.20, Z_PLINTH, Z_F2_TOP, -0.04, 0.065, origin, axis_u, axis_n, skip_back=True)
    if is_long:
        # Subtle divider pilasters flanking the contemporary central 3-bay section
        for su in (bay_cs[1] + BAY_W_LONG * 0.5, bay_cs[4] + BAY_W_LONG * 0.5):
            b.bf("trim_ivory", su - 0.11, su + 0.11, Z_PLINTH, Z_F1_TOP - 0.12, -0.02, 0.055, origin, axis_u, axis_n, skip_back=True)
            b.bf("steel_charcoal", su - 0.06, su + 0.06, Z_F1_TOP + 0.13, Z_F2_TOP - 0.08, -0.02, 0.08, origin, axis_u, axis_n, skip_back=True)

    # Windows & Doors
    if is_front:
        for i, h in enumerate(holes_f1):
            if i == 3:
                # Grand restored varnished double door + dark steel glazed portal + blank architectural signboard
                u0, u1, z0, z1 = h["u0"], h["u1"], h["z0"], h["z1"]
                b.bf("granite_step", u0 - 0.55, u1 + 0.55, Z_GROUND, 0.16, -0.10, 1.38, origin, axis_u, axis_n, skip_back=True)
                b.bf("granite_step", u0 - 0.35, u1 + 0.35, 0.16, 0.30, -0.10, 0.96, origin, axis_u, axis_n, skip_back=True)
                # Dark charcoal steel contemporary portal surround (hollow frame: left, right, lintel!)
                b.bf("steel_charcoal", u0 - 0.10, u0 + 0.06, z0, z1 + 0.12, -0.24, 0.18, origin, axis_u, axis_n, skip_back=True)
                b.bf("steel_charcoal", u1 - 0.06, u1 + 0.10, z0, z1 + 0.12, -0.24, 0.18, origin, axis_u, axis_n, skip_back=True)
                b.bf("steel_charcoal", u0 - 0.10, u1 + 0.10, z1 - 0.04, z1 + 0.12, -0.24, 0.18, origin, axis_u, axis_n, skip_back=True)
                # Recessed transom reflective glass + varnished wood double door leaves
                b.quad("glass",
                       bo + au * (u0 + 0.05) + az * 2.68 + an * -0.16,
                       bo + au * (u1 - 0.05) + az * 2.68 + an * -0.16,
                       bo + au * (u1 - 0.05) + az * (z1 - 0.04) + an * -0.16,
                       bo + au * (u0 + 0.05) + az * (z1 - 0.04) + an * -0.16,
                       uvs=[(0, 0), (1.8, 0), (1.8, 0.8), (0, 0.8)])
                b.bf("steel_charcoal", u0, u1, 2.62, 2.70, -0.22, -0.06, origin, axis_u, axis_n)
                # Glazed sidelights flanking varnished doors
                b.quad("glass",
                       bo + au * (u0 + 0.06) + az * 0.30 + an * -0.16,
                       bo + au * (u0 + 0.42) + az * 0.30 + an * -0.16,
                       bo + au * (u0 + 0.42) + az * 2.62 + an * -0.16,
                       bo + au * (u0 + 0.06) + az * 2.62 + an * -0.16,
                       uvs=[(0, 0), (0.4, 0), (0.4, 1.5), (0, 1.5)])
                b.quad("glass",
                       bo + au * (u1 - 0.42) + az * 0.30 + an * -0.16,
                       bo + au * (u1 - 0.06) + az * 0.30 + an * -0.16,
                       bo + au * (u1 - 0.06) + az * 2.62 + an * -0.16,
                       bo + au * (u1 - 0.42) + az * 2.62 + an * -0.16,
                       uvs=[(0, 0), (0.4, 0), (0.4, 1.5), (0, 1.5)])
                b.bf("wood_varnish", u0 + 0.42, -0.03, 0.30, 2.62, -0.22, -0.10, origin, axis_u, axis_n, skip_back=True)
                b.bf("wood_varnish", 0.03, u1 - 0.42, 0.30, 2.62, -0.22, -0.10, origin, axis_u, axis_n, skip_back=True)
                b.bf("steel_charcoal", -0.03, 0.03, 0.30, 2.62, -0.22, -0.09, origin, axis_u, axis_n)
                # Twin brass vertical door pulls
                for px in (-0.11, 0.11):
                    b.cyl("brass_trim", bo + au * px + az * 1.12 + an * -0.06,
                          bo + au * px + az * 1.68 + an * -0.06, 0.018, segs=6)
                # Architectural navy & brass framed signboard band above entrance (NO fake text)
                b.bf("brass_trim", u0 - 0.65, u1 + 0.65, 3.68, 4.18, 0.02, 0.11, origin, axis_u, axis_n, skip_back=True)
                b.bf("sign_panel", u0 - 0.59, u1 + 0.59, 3.74, 4.12, 0.09, 0.135, origin, axis_u, axis_n, skip_back=True)
            else:
                add_heritage_window(b, origin, axis_u, axis_n, h["u0"], h["u1"], h["z0"], h["z1"], mullions=1, transoms=1)
                # Tasteful striped coastal navy canvas awnings on alternating café/gallery ground bays
                if i in (0, 2, 4, 6):
                    kit.add_canvas_awning(b, origin, axis_u, axis_n, h["u0"] - 0.18, h["u1"] + 0.18,
                                          z_top=3.78, proj=0.92, drop=0.52, mat_awning="awning_navy")
                else:
                    # Sleek flat steel-and-glass micro-canopy over bays 1 & 5
                    b.bf("steel_charcoal", h["u0"] - 0.16, h["u1"] + 0.16, 3.62, 3.68, 0.0, 0.62, origin, axis_u, axis_n)

        # Upper floor: flanking restored windows with timber louvers + central dark-steel reflective glazed gallery
        for i, h in enumerate(holes_f2):
            if i in (2, 3, 4):
                add_heritage_window(b, origin, axis_u, axis_n, h["u0"], h["u1"], h["z0"], h["z1"],
                                    mullions=1, transoms=1, frame_mat="steel_charcoal", trim_mat="steel_charcoal", tall_balcony=True)
            else:
                add_heritage_window(b, origin, axis_u, axis_n, h["u0"], h["u1"], h["z0"], h["z1"],
                                    mullions=1, transoms=1, frame_mat="wood_varnish", trim_mat="trim_ivory", tall_balcony=True)
                if i in (0, 6):
                    # Subtle early-2000s vertical timber louver accents on outer wings
                    side_u0 = h["u0"] - 0.56 if i == 0 else h["u1"] + 0.14
                    side_u1 = h["u0"] - 0.14 if i == 0 else h["u1"] + 0.56
                    add_timber_louvers(b, origin, axis_u, axis_n, side_u0, side_u1, 4.78, 7.42, n_slats=4, d_base=0.05)

        # Full-length restored contemporary balcony (echoing Teologia 1950!) in charcoal steel & varnished handrail
        bal_w = W * 0.5 - 0.35
        bal_d = 1.05
        b.bf("trim_ivory", -bal_w, bal_w, Z_F1_TOP - 0.06, Z_F1_TOP + 0.14, 0.0, bal_d, origin, axis_u, axis_n)
        b.bf("steel_charcoal", -bal_w - 0.02, bal_w + 0.02, Z_F1_TOP + 0.14, Z_F1_TOP + 0.18, bal_d - 0.06, bal_d + 0.02, origin, axis_u, axis_n)
        # Support brackets / slender steel posts aligned with bay dividers
        for i in range(BAY_N_LONG + 1):
            px = -BAY_N_LONG * 0.5 * BAY_W_LONG + i * BAY_W_LONG
            if i in (2, 5):
                # Twin full-height slender steel entry-porch columns supporting the central canopy
                b.cyl("steel_charcoal", bo + au * px + az * Z_GROUND + an * (bal_d - 0.08),
                      bo + au * px + az * (Z_F1_TOP - 0.04) + an * (bal_d - 0.08), 0.095, segs=8)
                b.bf("granite_step", px - 0.16, px + 0.16, Z_GROUND, 0.24, bal_d - 0.24, bal_d + 0.08, origin, axis_u, axis_n)
            else:
                # Skip diagonal brackets on bays 3 & 4 so they never clip the entrance signboard
                if i not in (3, 4):
                    b.cyl("steel_charcoal", bo + au * px + az * (Z_F1_TOP - 0.72) + an * 0.02,
                          bo + au * px + az * (Z_F1_TOP - 0.04) + an * (bal_d - 0.12), 0.04, segs=5)
        # Balcony steel railing + glass balustrade accent in center 3 bays + varnished wood handrail
        rz_top = Z_F1_TOP + 1.18
        b.bf("wood_varnish", -bal_w - 0.02, bal_w + 0.02, rz_top - 0.03, rz_top + 0.035, bal_d - 0.07, bal_d + 0.01, origin, axis_u, axis_n)
        b.bf("steel_charcoal", -bal_w, bal_w, Z_F1_TOP + 0.26, Z_F1_TOP + 0.30, bal_d - 0.04, bal_d - 0.01, origin, axis_u, axis_n)
        # Corner/post uprights
        for i in range(BAY_N_LONG + 1):
            px = max(-bal_w, min(bal_w, -BAY_N_LONG * 0.5 * BAY_W_LONG + i * BAY_W_LONG))
            b.bf("steel_charcoal", px - 0.03, px + 0.03, Z_F1_TOP + 0.14, rz_top - 0.02, bal_d - 0.06, bal_d, origin, axis_u, axis_n)
        # Side return handrails
        for sgn in (-1, 1):
            ex = sgn * bal_w
            b.bf("wood_varnish", ex - 0.03, ex + 0.03, rz_top - 0.03, rz_top + 0.035, 0.0, bal_d, origin, axis_u, axis_n)
            b.bf("steel_charcoal", ex - 0.02, ex + 0.02, Z_F1_TOP + 0.26, Z_F1_TOP + 0.30, 0.0, bal_d, origin, axis_u, axis_n)
        # Balusters on wings (keeps tri count low & crisp!)
        for bx in [u for u in (-9.6, -8.8, -8.0, -7.2, -6.4, -5.6, 5.6, 6.4, 7.2, 8.0, 8.8, 9.6)]:
            b.bf("steel_charcoal", bx - 0.016, bx + 0.016, Z_F1_TOP + 0.28, rz_top - 0.02, bal_d - 0.04, bal_d - 0.01, origin, axis_u, axis_n)
        # Sleek early-2000s laminated glass balustrade across central 3 bays with slim steel shoe & dividers
        cw = BAY_W_LONG * 1.5
        b.bf("steel_charcoal", -cw, cw, Z_F1_TOP + 0.18, Z_F1_TOP + 0.28, bal_d - 0.045, bal_d - 0.005, origin, axis_u, axis_n)
        for dx in (-cw * 0.66, -cw * 0.33, 0.0, cw * 0.33, cw * 0.66):
            b.bf("steel_charcoal", dx - 0.018, dx + 0.018, Z_F1_TOP + 0.28, rz_top - 0.03, bal_d - 0.04, bal_d - 0.01, origin, axis_u, axis_n)
        b.quad("glass",
               bo + au * (-cw + 0.06) + az * (Z_F1_TOP + 0.28) + an * (bal_d - 0.02),
               bo + au * (cw - 0.06) + az * (Z_F1_TOP + 0.28) + an * (bal_d - 0.02),
               bo + au * (cw - 0.06) + az * (rz_top - 0.05) + an * (bal_d - 0.02),
               bo + au * (-cw + 0.06) + az * (rz_top - 0.05) + an * (bal_d - 0.02),
               uvs=[(0, 0), (3.0, 0), (3.0, 0.8), (0, 0.8)])
        # Contemporary steel & standing-seam zinc portico awning over central 3 balcony bays
        p0 = bo + au * (-cw - 0.15) + az * (Z_EAVES - 0.68) + an * (bal_d + 0.35)
        p1 = bo + au * (cw + 0.15) + az * (Z_EAVES - 0.68) + an * (bal_d + 0.35)
        p2 = bo + au * (cw + 0.15) + az * (Z_EAVES - 0.18) + an * 0.0
        p3 = bo + au * (-cw - 0.15) + az * (Z_EAVES - 0.18) + an * 0.0
        b.quad("zinc_roof", p0, p1, p2, p3, uvs=[(0, 0), (4.0, 0), (4.0, 1.0), (0, 1.0)])
        b.bf("steel_charcoal", -cw - 0.18, cw + 0.18, Z_EAVES - 0.74, Z_EAVES - 0.64, bal_d + 0.28, bal_d + 0.40, origin, axis_u, axis_n)
        for px in (-cw, 0.0, cw):
            b.cyl("steel_charcoal", bo + au * px + az * rz_top + an * (bal_d - 0.03),
                  bo + au * px + az * (Z_EAVES - 0.68) + an * (bal_d - 0.03), 0.055, segs=6)

        # Architectural warm sconces flanking entry & outer bays
        for sx in (-1.52, 1.52, -7.70, 7.70):
            kit.add_wall_sconce(b, origin, axis_u, axis_n, sx, 2.75, d_wall=0.0)
    elif is_back:
        for i, h in enumerate(holes_f1):
            if i == 3:
                u0, u1, z0, z1 = h["u0"], h["u1"], h["z0"], h["z1"]
                b.bf("granite_step", u0 - 0.25, u1 + 0.25, Z_GROUND, 0.16, -0.10, 0.85, origin, axis_u, axis_n, skip_back=True)
                # Hollow steel door frame (left, right, top)
                b.bf("steel_charcoal", u0 - 0.08, u0 + 0.06, z0, z1 + 0.08, -0.22, 0.12, origin, axis_u, axis_n, skip_back=True)
                b.bf("steel_charcoal", u1 - 0.06, u1 + 0.08, z0, z1 + 0.08, -0.22, 0.12, origin, axis_u, axis_n, skip_back=True)
                b.bf("steel_charcoal", u0 - 0.08, u1 + 0.08, z1 - 0.05, z1 + 0.08, -0.22, 0.12, origin, axis_u, axis_n, skip_back=True)
                b.quad("glass",
                       bo + au * (u0 + 0.05) + az * 0.20 + an * -0.15,
                       bo + au * (u1 - 0.05) + az * 0.20 + an * -0.15,
                       bo + au * (u1 - 0.05) + az * (z1 - 0.05) + an * -0.15,
                       bo + au * (u0 + 0.05) + az * (z1 - 0.05) + an * -0.15,
                       uvs=[(0, 0), (1.4, 0), (1.4, 1.8), (0, 1.8)])
                b.bf("steel_charcoal", -0.025, 0.025, 0.20, z1 - 0.05, -0.18, -0.08, origin, axis_u, axis_n)
                b.bf("steel_charcoal", u0 - 0.30, u1 + 0.30, z1 + 0.18, z1 + 0.26, 0.0, 0.92, origin, axis_u, axis_n)
            else:
                add_heritage_window(b, origin, axis_u, axis_n, h["u0"], h["u1"], h["z0"], h["z1"], mullions=1, transoms=1)
        for h in holes_f2:
            add_heritage_window(b, origin, axis_u, axis_n, h["u0"], h["u1"], h["z0"], h["z1"], mullions=1, transoms=1)
        for sx in (-7.71, -1.54, 1.54, 7.71):
            kit.add_wall_sconce(b, origin, axis_u, axis_n, sx, 2.75, d_wall=0.0)
    else:
        for h in holes_f1:
            add_heritage_window(b, origin, axis_u, axis_n, h["u0"], h["u1"], h["z0"], h["z1"], mullions=1, transoms=1)
        for j, h in enumerate(holes_f2):
            add_heritage_window(b, origin, axis_u, axis_n, h["u0"], h["u1"], h["z0"], h["z1"], mullions=1, transoms=1)
            if j == 1:
                # Sleek timber louver pair accent on central side bay
                add_timber_louvers(b, origin, axis_u, axis_n, h["u0"] - 0.54, h["u0"] - 0.14, 5.10, 7.30, n_slats=4, d_base=0.05)
                add_timber_louvers(b, origin, axis_u, axis_n, h["u1"] + 0.14, h["u1"] + 0.54, 5.10, 7.30, n_slats=4, d_base=0.05)
        kit.add_wall_sconce(b, origin, axis_u, axis_n, -1.75, 2.75, d_wall=0.0)
        kit.add_wall_sconce(b, origin, axis_u, axis_n, 1.75, 2.75, d_wall=0.0)


def build_teologia_2000():
    gen_textures()
    mats = kit.make_preview_mats(MAT_SPECS, TEX_OUT)
    b = kit.OptBuilder(mats, uv_scales=UV_SCALES)

    # Four perimeter walls (front = -Y, back = +Y, right = +X, left = -X)
    build_facade(b, (0, -HD, 0), (1, 0, 0), (0, -1, 0), W, BAY_XS, is_front=True)
    build_facade(b, (0, HD, 0), (-1, 0, 0), (0, 1, 0), W, [-x for x in reversed(BAY_XS)], is_back=True)
    build_facade(b, (HW, 0, 0), (0, 1, 0), (1, 0, 0), D, BAY_YS)
    build_facade(b, (-HW, 0, 0), (0, -1, 0), (-1, 0, 0), D, [-y for y in reversed(BAY_YS)])

    # Closed soffit deck sealing under the eaves
    ew, ed = HW + 0.52, HD + 0.52
    b.box("trim_ivory", (0, 0, Z_EAVES - 0.04), (ew * 2, ed * 2, 0.08))

    # Restored standing-seam charcoal Zincalum hipped roof (echoes Teologia 1950!)
    z_eave = Z_EAVES
    z_ridge = Z_EAVES + 2.15  # 10.85 m -> max.y ~0.75..0.90 (rises nicely above 8.7 m)
    rx = ew - ed * 0.92
    b.sloped_quad("zinc_roof", (-ew, -ed, z_eave), (ew, -ed, z_eave), (rx, 0, z_ridge), (-rx, 0, z_ridge), u_dir=(1, 0, 0))
    b.sloped_quad("zinc_roof", (ew, ed, z_eave), (-ew, ed, z_eave), (-rx, 0, z_ridge), (rx, 0, z_ridge), u_dir=(1, 0, 0))
    b.face("zinc_roof", (Vector((ew, -ed, z_eave)), Vector((ew, ed, z_eave)), Vector((rx, 0, z_ridge))))
    b.face("zinc_roof", (Vector((-ew, ed, z_eave)), Vector((-ew, -ed, z_eave)), Vector((-rx, 0, z_ridge))))

    # Ridge & hip crisp charcoal flashing caps
    b.cyl("steel_charcoal", (-rx, 0, z_ridge + 0.04), (rx, 0, z_ridge + 0.04), 0.075, segs=5)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.cyl("steel_charcoal", (sx * ew, sy * ed, z_eave + 0.03), (sx * rx, 0, z_ridge + 0.03), 0.065, segs=4)

    # Perimeter gutters & matte-charcoal corner rainwater downspouts (strictly z >= 0.0!)
    for (p0, p1) in [
        ((-ew, -ed - 0.06, z_eave - 0.06), (ew, -ed - 0.06, z_eave - 0.06)),
        ((ew, ed + 0.06, z_eave - 0.06), (-ew, ed + 0.06, z_eave - 0.06)),
        ((ew + 0.06, -ed, z_eave - 0.06), (ew + 0.06, ed, z_eave - 0.06)),
        ((-ew - 0.06, ed, z_eave - 0.06), (-ew - 0.06, -ed, z_eave - 0.06)),
    ]:
        b.cyl("flashing", p0, p1, 0.068, segs=6)
    for sx in (-1, 1):
        for sy in (-1, 1):
            dx, dy = sx * (HW + 0.09), sy * (HD + 0.09)
            b.cyl("steel_charcoal", (dx, dy, 0.05), (dx, dy, Z_EAVES - 0.08), 0.048, segs=6)
            for sz in (1.5, 4.3, 7.1):
                b.box("steel_charcoal", (dx, dy, sz), (0.14, 0.14, 0.045))

    # Signature contemporary 2000 glazed skylight mirador cupola (reimagined 1950 shipowner's mirador!)
    mw, md = 2.65, 1.85
    mz0 = z_ridge - 0.72
    mz1 = z_ridge + 0.98
    mz_pk = mz1 + 0.85
    gz0 = z_ridge - 0.02
    # Lower clapboard-clad base curb seated deeply into the hipped roof slope + crisp drip sill
    b.box("clapboard_teal", (0, 0, (mz0 + gz0) * 0.5), (mw * 2 + 0.08, md * 2 + 0.08, gz0 - mz0))
    b.box("steel_charcoal", (0, 0, gz0), (mw * 2 + 0.20, md * 2 + 0.20, 0.08))
    # 4 reflective glass ribbon faces
    b.quad("glass", (-mw, -md, gz0), (mw, -md, gz0), (mw, -md, mz1), (-mw, -md, mz1), uvs=[(0, 0), (3, 0), (3, 0.9), (0, 0.9)])
    b.quad("glass", (mw, md, gz0), (-mw, md, gz0), (-mw, md, mz1), (mw, md, mz1), uvs=[(0, 0), (3, 0), (3, 0.9), (0, 0.9)])
    b.quad("glass", (mw, -md, gz0), (mw, md, gz0), (mw, md, mz1), (mw, -md, mz1), uvs=[(0, 0), (2, 0), (2, 0.9), (0, 0.9)])
    b.quad("glass", (-mw, md, gz0), (-mw, -md, gz0), (-mw, -md, mz1), (-mw, md, mz1), uvs=[(0, 0), (2, 0), (2, 0.9), (0, 0.9)])
    # Mirador corner & intermediate mullions
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box("steel_charcoal", (sx * mw, sy * md, (gz0 + mz1) * 0.5), (0.11, 0.11, mz1 - gz0))
    for mx in (-1.3, 0.0, 1.3):
        b.box("steel_charcoal", (mx, -md, (gz0 + mz1) * 0.5), (0.06, 0.08, mz1 - gz0))
        b.box("steel_charcoal", (mx, md, (gz0 + mz1) * 0.5), (0.06, 0.08, mz1 - gz0))
    # Crisp overhanging hipped zincalum cap
    b.box("steel_charcoal", (0, 0, mz1 + 0.04), (mw * 2 + 0.56, md * 2 + 0.56, 0.09))
    mew, med = mw + 0.34, md + 0.34
    mrx = 0.85
    b.sloped_quad("zinc_roof", (-mew, -med, mz1 + 0.08), (mew, -med, mz1 + 0.08), (mrx, 0, mz_pk), (-mrx, 0, mz_pk), u_dir=(1, 0, 0))
    b.sloped_quad("zinc_roof", (mew, med, mz1 + 0.08), (-mew, med, mz1 + 0.08), (-mrx, 0, mz_pk), (mrx, 0, mz_pk), u_dir=(1, 0, 0))
    b.face("zinc_roof", (Vector((mew, -med, mz1 + 0.08)), Vector((mew, med, mz1 + 0.08)), Vector((mrx, 0, mz_pk))))
    b.face("zinc_roof", (Vector((-mew, med, mz1 + 0.08)), Vector((-mew, -med, mz1 + 0.08)), Vector((-mrx, 0, mz_pk))))
    b.cyl("steel_charcoal", (-mrx, 0, mz_pk + 0.02), (mrx, 0, mz_pk + 0.02), 0.05, segs=5)
    # Subtle brass finial rod honoring coastal navigation heritage
    b.cyl("brass_trim", (0, 0, mz_pk), (0, 0, mz_pk + 0.62), 0.022, 0.014, segs=6)

    # Discreet rear louvered HVAC screen boxes seated cleanly onto rear slope (clean 2000s retrofit)
    for hx in (-5.0, 5.0):
        b.box("flashing", (hx, 2.35, z_eave + 1.48), (1.45, 0.78, 1.20))
        b.box("steel_charcoal", (hx, 2.35, z_eave + 2.11), (1.54, 0.86, 0.06))
        for lz in (z_eave + 1.62, z_eave + 1.78, z_eave + 1.94):
            b.box("steel_charcoal", (hx, 2.75, lz), (1.18, 0.05, 0.05))

    # Clean scene without factory reset (preserves MCP addon!)
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    mesh = kit.finalize_and_export(
        b, MAT_SPECS, BUILDING_ID, EPOCH_KEY, W, H, D,
        "teologia_2000_restaurada.blend",
        open_mat_keys=("glass", "zinc_roof", "awning_navy")
    )
    obj = bpy.data.objects.new("Teologia_2000_Preview", mesh)
    bpy.context.scene.collection.objects.link(obj)

    cam = kit.setup_coquimbo_render((-17.5, -26.5, 4.8), (0.0, 0.0, 4.7), lens=35, samples=32)
    bpy.context.scene.render.resolution_x = 1280
    bpy.context.scene.render.resolution_y = 720
    bpy.context.scene.render.filepath = os.path.join(PREVIEW_DIR, "teologia_2000_hero.png")
    bpy.ops.render.render(write_still=True)

    cam.location = Vector((19.5, 24.5, 5.8))
    cam.rotation_euler = (Vector((0.0, 0.0, 4.6)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.render.resolution_x = 960
    bpy.context.scene.render.resolution_y = 600
    bpy.context.scene.render.filepath = os.path.join(PREVIEW_DIR, "teologia_2000_trasera.png")
    bpy.ops.render.render(write_still=True)

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(PREVIEW_DIR, "teologia_2000_restaurada.blend"))
    print("TEOLOGIA_2000_DONE")


if __name__ == "__main__":
    build_teologia_2000()
