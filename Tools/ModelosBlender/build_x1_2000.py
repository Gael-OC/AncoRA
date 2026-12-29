"""
AncoRA - X1 2000: Centro Cultural / Galeria y Cafe Costero en Ex-Bodega Ferroviaria (Coquimbo 2000)
Replaces the procedural boxes of PaseoBuildingModelBuilder.CreateMesh with an original adaptive-reuse
heritage warehouse restoration (restored terracotta brick & clean ashlar stone plinth, soft cream
stucco frieze & gables, matte-black steel & dark reflective glass loft bays, varnished timber deck &
louvers, terracotta coastal canvas awnings without text, renewed standing-seam zincalum gable roof
with contemporary glazed ridge clerestory monitor, and gable steel oculus windows replacing the 1950
clock & 1980 louver vent).
Exact same 9-bay long / 3-bay short grid & footprint as X1 1950 and 1980:
  W = 28.0 m, D = 10.2 m, H = 5.1 m (X1 27.2x4.7x9.4 + 0.4 m margin each side).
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

BUILDING_ID = "X1"
EPOCH_KEY = "2000"
TEX_OUT = os.path.join(kit.REPO, f"Assets/AncoRA/Paseo/_Materiales/Edificios/{BUILDING_ID}/{EPOCH_KEY}/Texturas")
os.makedirs(TEX_OUT, exist_ok=True)

W, D, H = 28.0, 10.2, 5.1
HW, HD = W * 0.5, D * 0.5
WALL_T = 0.28
Z_GROUND = 0.0
Z_PLINTH = 0.78
Z_FRIEZE = 3.92
Z_EAVES = 4.72
Z_GABLE_PK = 6.58  # rises above H = 5.1 m so bounds.max.y > 0.5

BAY_N_LONG = 9
BAY_W_LONG = (W - 1.90) / BAY_N_LONG   # 2.90 m
BAY_XS = [(i - 4.0) * BAY_W_LONG for i in range(BAY_N_LONG)]

BAY_N_SHORT = 3
BAY_W_SHORT = (D - 1.70) / BAY_N_SHORT # 2.833 m
BAY_YS = [(i - 1.0) * BAY_W_SHORT for i in range(BAY_N_SHORT)]

MAT_SPECS = {
    "stone_clean":    dict(name="Stone_Plinth_X100",  color=[1, 1, 1, 1],            albedo="stone_x100_albedo.png",       normal="stone_x100_normal.png",       metallic=0.0,  roughness=0.82, normalScale=1.10, isGlass=False, emissive=[0, 0, 0]),
    "brick_restored": dict(name="Brick_Restored_X100",color=[1, 1, 1, 1],            albedo="brick_x100_albedo.png",       normal="brick_x100_normal.png",       metallic=0.0,  roughness=0.85, normalScale=1.20, isGlass=False, emissive=[0, 0, 0]),
    "stucco_cream":   dict(name="Stucco_Cream_X100",  color=[1, 1, 1, 1],            albedo="stucco_x100_albedo.png",      normal="stucco_x100_normal.png",      metallic=0.0,  roughness=0.82, normalScale=0.80, isGlass=False, emissive=[0, 0, 0]),
    "wood_varnish":   dict(name="Wood_Deck_X100",     color=[1, 1, 1, 1],            albedo="wood_x100_albedo.png",        normal="wood_x100_normal.png",        metallic=0.0,  roughness=0.40, normalScale=0.90, isGlass=False, emissive=[0, 0, 0]),
    "zinc_roof":      dict(name="Zinc_Standing_X100", color=[1, 1, 1, 1],            albedo="zinc_x100_albedo.png",        normal="zinc_x100_normal.png",        metallic=0.72, roughness=0.38, normalScale=1.18, isGlass=False, emissive=[0, 0, 0]),
    "awning_terra":   dict(name="Awning_Terra_X100",  color=[1, 1, 1, 1],            albedo="awning_terra_albedo.png",     normal="awning_terra_normal.png",     metallic=0.0,  roughness=0.88, normalScale=0.72, isGlass=False, emissive=[0, 0, 0]),
    "steel_charcoal": dict(name="Steel_Loft_X100",    color=[0.16, 0.18, 0.21, 1],   albedo="",                            normal="",                            metallic=0.42, roughness=0.42, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "alum_silver":    dict(name="Steel_Brush_X100",   color=[0.70, 0.72, 0.73, 1],   albedo="",                            normal="",                            metallic=0.76, roughness=0.28, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "brass_trim":     dict(name="Brass_Trim_X100",    color=[0.74, 0.58, 0.30, 1],   albedo="",                            normal="",                            metallic=0.82, roughness=0.28, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "trim_cream":     dict(name="Trim_Stone_X100",    color=[0.87, 0.83, 0.76, 1],   albedo="",                            normal="",                            metallic=0.0,  roughness=0.70, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "flashing":       dict(name="Zinc_Gutter_X100",   color=[0.42, 0.44, 0.46, 1],   albedo="",                            normal="",                            metallic=0.64, roughness=0.38, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "glass":          dict(name="Glass_Loft_X100",    color=[0.07, 0.13, 0.17, 1],   albedo="",                            normal="",                            metallic=0.22, roughness=0.04, normalScale=1.0,  isGlass=True,  emissive=[0, 0, 0]),
    "lantern_glow":   dict(name="Sconce_Gallery00",   color=[1.0, 0.88, 0.66, 1],    albedo="",                            normal="",                            metallic=0.0,  roughness=0.18, normalScale=1.0,  isGlass=False, emissive=[1.25, 0.96, 0.56]),
}

UV_SCALES = {
    "stone_clean": 0.58,
    "brick_restored": 0.86,
    "stucco_cream": 0.42,
    "wood_varnish": 0.80,
    "zinc_roof": 0.72,
    "awning_terra": 0.75,
}


def gen_textures():
    kit.tex_ashlar_clean(TEX_OUT, "stone_x100", (0.185, 0.175, 0.156), (0.30, 0.285, 0.252),
                         mortar_c=(0.145, 0.140, 0.128), rows=6, cols=3, seed=2301)
    kit.tex_brick_restored(TEX_OUT, "brick_x100", (0.155, 0.048, 0.025), (0.285, 0.095, 0.048),
                           mortar_c=(0.30, 0.28, 0.245), rows=12, cols=4, seed=2311)
    kit.tex_stucco_clean(TEX_OUT, "stucco_x100", (0.58, 0.54, 0.46), (0.70, 0.655, 0.568), seed=2321)
    kit.tex_wood_varnished(TEX_OUT, "wood_x100", (0.13, 0.060, 0.024), (0.255, 0.125, 0.052),
                           planks=8, horizontal=True, seed=2331)
    kit.tex_standing_seam_zinc(TEX_OUT, "zinc_x100", (0.088, 0.102, 0.118), (0.148, 0.168, 0.188),
                               seams=8, seed=2341)
    kit.tex_canvas_awning(TEX_OUT, "awning_terra", (0.235, 0.065, 0.042), (0.305, 0.092, 0.058),
                          stripe_c=(0.56, 0.47, 0.36), stripes=7, seed=2351)


def add_loft_window(b, origin, axis_u, axis_n, u0, u1, z0, z1, mullions=2, transoms=2):
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    bo = Vector(origin)
    b.bf("trim_cream", u0 - 0.10, u1 + 0.10, z0 - 0.10, z0 + 0.015, -0.22, 0.12, origin, axis_u, axis_n, skip_back=True)
    fw = 0.05
    b.bf("steel_charcoal", u0, u1, z0, z0 + fw, -0.20, -0.05, origin, axis_u, axis_n, skip_back=True)
    b.bf("steel_charcoal", u0, u1, z1 - fw, z1, -0.20, -0.05, origin, axis_u, axis_n, skip_back=True)
    b.bf("steel_charcoal", u0, u0 + fw, z0, z1, -0.20, -0.05, origin, axis_u, axis_n, skip_back=True)
    b.bf("steel_charcoal", u1 - fw, u1, z0, z1, -0.20, -0.05, origin, axis_u, axis_n, skip_back=True)
    b.quad("glass",
           bo + au * (u0 + fw) + az * (z0 + fw) + an * -0.14,
           bo + au * (u1 - fw) + az * (z0 + fw) + an * -0.14,
           bo + au * (u1 - fw) + az * (z1 - fw) + an * -0.14,
           bo + au * (u0 + fw) + az * (z1 - fw) + an * -0.14,
           uvs=[(0, 0), (1.5, 0), (1.5, 1.5), (0, 1.5)])
    for mi in range(1, mullions):
        um = u0 + (u1 - u0) * mi / mullions
        b.bf("steel_charcoal", um - 0.022, um + 0.022, z0 + fw, z1 - fw, -0.17, -0.05, origin, axis_u, axis_n)
    for ti in range(1, transoms):
        zt = z0 + (z1 - z0) * ti / transoms
        b.bf("steel_charcoal", u0 + fw, u1 - fw, zt - 0.022, zt + 0.022, -0.17, -0.05, origin, axis_u, axis_n)


def add_gallery_door_bay(b, origin, axis_u, axis_n, u0, u1, z1, with_awning=True, is_center_pavilion=False):
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    bo = Vector(origin)
    if is_center_pavilion:
        # Warm varnished timber deck apron + projecting charcoal steel vestibule portal
        b.bf("wood_varnish", u0 - 0.78, u1 + 0.78, Z_GROUND, 0.16, -0.10, 1.95, origin, axis_u, axis_n, skip_back=True)
        b.bf("steel_charcoal", u0 - 0.78, u1 + 0.78, Z_GROUND, 0.13, 1.92, 1.98, origin, axis_u, axis_n)
        # Double-height contemporary hollow steel frame enclosing the bay (left, right, top)
        b.bf("steel_charcoal", u0 - 0.14, u0 + 0.06, 0.16, z1 + 0.14, -0.22, 0.24, origin, axis_u, axis_n, skip_back=True)
        b.bf("steel_charcoal", u1 - 0.06, u1 + 0.14, 0.16, z1 + 0.14, -0.22, 0.24, origin, axis_u, axis_n, skip_back=True)
        b.bf("steel_charcoal", u0 - 0.14, u1 + 0.14, z1 - 0.04, z1 + 0.14, -0.22, 0.24, origin, axis_u, axis_n, skip_back=True)
        # Reflective full-height glazed double doors + transom
        b.quad("glass",
               bo + au * (u0 + 0.06) + az * 0.20 + an * -0.12,
               bo + au * (u1 - 0.06) + az * 0.20 + an * -0.12,
               bo + au * (u1 - 0.06) + az * (z1 - 0.04) + an * -0.12,
               bo + au * (u0 + 0.06) + az * (z1 - 0.04) + an * -0.12,
               uvs=[(0, 0), (2.2, 0), (2.2, 2.0), (0, 2.0)])
        b.bf("steel_charcoal", (u0 + u1) * 0.5 - 0.03, (u0 + u1) * 0.5 + 0.03, 0.20, z1 - 0.04, -0.16, -0.02, origin, axis_u, axis_n)
        b.bf("steel_charcoal", u0 + 0.06, u1 - 0.06, 2.60, 2.68, -0.16, -0.02, origin, axis_u, axis_n)
        for dx in (-0.18, 0.18):
            cx = (u0 + u1) * 0.5 + dx
            b.cyl("alum_silver", bo + au * cx + az * 1.08 + an * 0.02,
                  bo + au * cx + az * 1.62 + an * 0.02, 0.018, segs=6)
        # Sleek cantilevered steel-and-glass entrance canopy with twin diagonal tie-rods
        cu0, cu1 = u0 - 0.85, u1 + 0.85
        cz = 3.68
        b.bf("steel_charcoal", cu0, cu1, cz, cz + 0.12, 0.0, 1.85, origin, axis_u, axis_n)
        b.bf("wood_varnish", cu0 + 0.14, cu1 - 0.14, cz - 0.03, cz + 0.01, 0.08, 1.68, origin, axis_u, axis_n)
        for sx in (cu0 + 0.08, cu1 - 0.08):
            b.cyl("alum_silver", bo + au * sx + az * (cz + 0.10) + an * 1.72,
                  bo + au * sx + az * (cz + 0.88) + an * 0.04, 0.018, segs=5)
        # Framed blank architectural signboard fascia with brushed brass trim (NO fake text)
        b.bf("brass_trim", cu0 + 0.16, cu1 - 0.16, 3.94, 4.46, 0.02, 0.10, origin, axis_u, axis_n, skip_back=True)
        b.bf("steel_charcoal", cu0 + 0.22, cu1 - 0.22, 4.00, 4.40, 0.08, 0.14, origin, axis_u, axis_n, skip_back=True)
    else:
        b.bf("trim_cream", u0 - 0.18, u1 + 0.18, Z_GROUND, 0.15, -0.10, 0.72, origin, axis_u, axis_n, skip_back=True)
        # Hollow steel frame (left, right, top)
        b.bf("steel_charcoal", u0 - 0.08, u0 + 0.05, 0.15, z1 + 0.08, -0.22, 0.10, origin, axis_u, axis_n, skip_back=True)
        b.bf("steel_charcoal", u1 - 0.05, u1 + 0.08, 0.15, z1 + 0.08, -0.22, 0.10, origin, axis_u, axis_n, skip_back=True)
        b.bf("steel_charcoal", u0 - 0.08, u1 + 0.08, z1 - 0.04, z1 + 0.08, -0.22, 0.10, origin, axis_u, axis_n, skip_back=True)
        b.quad("glass",
               bo + au * (u0 + 0.05) + az * 0.20 + an * -0.13,
               bo + au * (u1 - 0.05) + az * 0.20 + an * -0.13,
               bo + au * (u1 - 0.05) + az * (z1 - 0.04) + an * -0.13,
               bo + au * (u0 + 0.05) + az * (z1 - 0.04) + an * -0.13,
               uvs=[(0, 0), (1.8, 0), (1.8, 1.9), (0, 1.9)])
        b.bf("steel_charcoal", (u0 + u1) * 0.5 - 0.026, (u0 + u1) * 0.5 + 0.026, 0.20, z1 - 0.04, -0.17, -0.04, origin, axis_u, axis_n)
        b.bf("steel_charcoal", u0 + 0.05, u1 - 0.05, 2.55, 2.62, -0.17, -0.04, origin, axis_u, axis_n)
        # Varnished wood low bulkhead kickplate
        b.bf("wood_varnish", u0 + 0.05, u1 - 0.05, 0.15, 0.52, -0.15, -0.03, origin, axis_u, axis_n)
        if with_awning:
            kit.add_canvas_awning(b, origin, axis_u, axis_n, u0 - 0.22, u1 + 0.22,
                                  z_top=3.86, proj=1.02, drop=0.58, mat_awning="awning_terra")
        else:
            b.bf("steel_charcoal", u0 - 0.28, u1 + 0.28, z1 + 0.16, z1 + 0.24, 0.0, 0.85, origin, axis_u, axis_n)


def add_gable_oculus(b, origin, axis_u, axis_n, zc, radius=0.68):
    """Circular matte-black steel oculus window on the gable — 2000 restoration echoing the 1950 station clock!"""
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    bo = Vector(origin) + az * zc
    segs = 14
    # Outer cream stone trim ring segments + inner steel frame + reflective glass disc
    pts_g = []
    for i in range(segs):
        ang = 2.0 * math.pi * i / segs
        ang2 = 2.0 * math.pi * (i + 1) / segs
        p_mid = bo + au * (math.cos((ang + ang2) * 0.5) * radius) + az * (math.sin((ang + ang2) * 0.5) * radius) + an * 0.05
        # Trim ring bar
        p0 = bo + au * (math.cos(ang) * radius) + az * (math.sin(ang) * radius) + an * 0.04
        p1 = bo + au * (math.cos(ang2) * radius) + az * (math.sin(ang2) * radius) + an * 0.04
        b.cyl("steel_charcoal", p0, p1, 0.075, segs=6)
        p0_o = bo + au * (math.cos(ang) * (radius + 0.11)) + az * (math.sin(ang) * (radius + 0.11)) + an * 0.02
        p1_o = bo + au * (math.cos(ang2) * (radius + 0.11)) + az * (math.sin(ang2) * (radius + 0.11)) + an * 0.02
        b.cyl("trim_cream", p0_o, p1_o, 0.065, segs=5)
        pts_g.append(bo + au * (math.cos(ang) * (radius - 0.03)) + az * (math.sin(ang) * (radius - 0.03)) + an * 0.02)
    uvs = [(0.5 + 0.5 * math.cos(2.0 * math.pi * i / segs), 0.5 + 0.5 * math.sin(2.0 * math.pi * i / segs)) for i in range(segs)]
    b.face("glass", pts_g, uv_coords=uvs)
    # Cross steel mullions
    b.bf("steel_charcoal", -radius + 0.04, radius - 0.04, zc - 0.03, zc + 0.03, 0.02, 0.08, origin, axis_u, axis_n)
    b.bf("steel_charcoal", -0.03, 0.03, zc - radius + 0.04, zc + radius - 0.04, 0.02, 0.08, origin, axis_u, axis_n)


def build_long_wall(b, origin, axis_u, axis_n, is_front=True):
    hw = HW
    bay_cs = BAY_XS if is_front else [-x for x in reversed(BAY_XS)]
    holes = []
    for i, bx in enumerate(bay_cs):
        if i in (1, 4, 7):
            holes.append(dict(u0=bx - 1.12, u1=bx + 1.12, z0=0.04, z1=3.48))
        else:
            holes.append(dict(u0=bx - 0.88, u1=bx + 0.88, z0=1.22, z1=3.44))

    kit.wall_band(b, origin, axis_u, axis_n, hw, "stone_clean", Z_GROUND, Z_PLINTH, -WALL_T, 0.045, holes)
    kit.wall_band(b, origin, axis_u, axis_n, hw, "trim_cream", Z_PLINTH, Z_PLINTH + 0.08, -0.04, 0.085, holes)
    kit.wall_band(b, origin, axis_u, axis_n, hw, "brick_restored", Z_PLINTH + 0.08, Z_FRIEZE, -WALL_T, 0.0, holes)
    # Clean coastal cream architectural frieze band under eaves
    b.bf("trim_cream", -hw - 0.06, hw + 0.06, Z_FRIEZE, Z_FRIEZE + 0.12, -0.04, 0.10, origin, axis_u, axis_n, skip_back=True)
    b.bf("stucco_cream", -hw, hw, Z_FRIEZE + 0.12, Z_EAVES, -WALL_T, 0.0, origin, axis_u, axis_n, skip_back=True)
    b.bf("steel_charcoal", -hw - 0.14, hw + 0.14, Z_EAVES - 0.12, Z_EAVES + 0.04, -0.06, 0.14, origin, axis_u, axis_n)

    # Restored corner stone quoins/pilasters (run all way to eaves to cap corners cleanly!)
    for su in (-hw + 0.22, hw - 0.22):
        b.bf("trim_cream", su - 0.24, su + 0.24, Z_PLINTH, Z_EAVES - 0.10, -0.04, 0.115, origin, axis_u, axis_n, skip_back=True)
    # Subtle brick-restored dividing pilasters between major zones
    for su in (-BAY_W_LONG * 1.5, BAY_W_LONG * 1.5):
        b.bf("trim_cream", su - 0.12, su + 0.12, Z_PLINTH, Z_FRIEZE, -0.02, 0.05, origin, axis_u, axis_n, skip_back=True)

    for i, h in enumerate(holes):
        if i in (1, 4, 7):
            add_gallery_door_bay(b, origin, axis_u, axis_n, h["u0"], h["u1"], h["z1"],
                                 with_awning=is_front and i != 4,
                                 is_center_pavilion=(is_front and i == 4))
        else:
            add_loft_window(b, origin, axis_u, axis_n, h["u0"], h["u1"], h["z0"], h["z1"], mullions=2, transoms=2)

    # Up/down architectural cylinder sconces between bays
    for sx in (-10.15, -7.25, -1.45, 1.45, 7.25, 10.15):
        kit.add_wall_sconce(b, origin, axis_u, axis_n, sx, 2.58, d_wall=0.0)


def build_x1_2000():
    gen_textures()
    mats = kit.make_preview_mats(MAT_SPECS, TEX_OUT)
    b = kit.OptBuilder(mats, uv_scales=UV_SCALES)

    build_long_wall(b, (0, -HD, 0), (1, 0, 0), (0, -1, 0), is_front=True)
    build_long_wall(b, (0, HD, 0), (-1, 0, 0), (0, 1, 0), is_front=False)

    # Short gable walls (+X and -X) with circular steel oculus windows replacing 1950 clock / 1980 louver!
    for sgn in (-1, 1):
        gx = sgn * HW
        orig = (gx, 0, 0)
        au = (0, 1, 0) if sgn > 0 else (0, -1, 0)
        an = (sgn, 0, 0)
        bay_cs = BAY_YS if sgn > 0 else [-y for y in reversed(BAY_YS)]
        holes = []
        for j, by in enumerate(bay_cs):
            if j == 1:
                holes.append(dict(u0=by - 0.85, u1=by + 0.85, z0=0.04, z1=2.95))
            else:
                holes.append(dict(u0=by - 0.82, u1=by + 0.82, z0=1.22, z1=3.40))
        kit.wall_band(b, orig, au, an, HD, "stone_clean", Z_GROUND, Z_PLINTH, -WALL_T, 0.045, holes)
        kit.wall_band(b, orig, au, an, HD, "trim_cream", Z_PLINTH, Z_PLINTH + 0.08, -0.04, 0.085, holes)
        kit.wall_band(b, orig, au, an, HD, "brick_restored", Z_PLINTH + 0.08, Z_FRIEZE, -WALL_T, 0.0, holes)
        b.bf("trim_cream", -HD + 0.05, HD - 0.05, Z_FRIEZE, Z_FRIEZE + 0.12, -0.04, 0.10, orig, au, an, skip_back=True)
        b.bf("stucco_cream", -HD + 0.05, HD - 0.05, Z_FRIEZE + 0.12, Z_EAVES, -WALL_T, 0.0, orig, au, an, skip_back=True)
        # Solid gable triangle (stucco cream)
        ol = (gx, -HD, Z_EAVES)
        or_ = (gx, HD, Z_EAVES)
        ot = (gx, 0.0, Z_GABLE_PK)
        il = (gx - sgn * WALL_T, -HD, Z_EAVES)
        ir_ = (gx - sgn * WALL_T, HD, Z_EAVES)
        it = (gx - sgn * WALL_T, 0.0, Z_GABLE_PK)
        if sgn > 0:
            b.face("stucco_cream", (ol, or_, ot))
            b.face("stucco_cream", (ir_, il, it))
            b.quad("stucco_cream", or_, ir_, it, ot)
            b.quad("stucco_cream", ol, ot, it, il)
            b.quad("stucco_cream", or_, ol, il, ir_)
        else:
            b.face("stucco_cream", (or_, ol, ot))
            b.face("stucco_cream", (il, ir_, it))
            b.quad("stucco_cream", ol, il, it, ot)
            b.quad("stucco_cream", or_, ot, it, ir_)
            b.quad("stucco_cream", ol, or_, ir_, il)
        # Circular black-steel oculus window!
        add_gable_oculus(b, orig, au, an, 5.45, radius=0.64)
        # Side patio glazed door + loft windows
        for j, h in enumerate(holes):
            if j == 1:
                u0, u1, z1 = h["u0"], h["u1"], h["z1"]
                b.bf("wood_varnish", u0 - 0.35, u1 + 0.35, Z_GROUND, 0.14, -0.08, 0.90, orig, au, an, skip_back=True)
                # Hollow steel frame (left, right, top)
                b.bf("steel_charcoal", u0 - 0.07, u0 + 0.05, 0.14, z1 + 0.06, -0.22, 0.10, orig, au, an, skip_back=True)
                b.bf("steel_charcoal", u1 - 0.05, u1 + 0.07, 0.14, z1 + 0.06, -0.22, 0.10, orig, au, an, skip_back=True)
                b.bf("steel_charcoal", u0 - 0.07, u1 + 0.07, z1 - 0.04, z1 + 0.06, -0.22, 0.10, orig, au, an, skip_back=True)
                au_v, an_v, az_v = Vector(au), Vector(an), Vector((0, 0, 1))
                bo = Vector(orig)
                b.quad("glass",
                       bo + au_v * (u0 + 0.05) + az_v * 0.18 + an_v * -0.13,
                       bo + au_v * (u1 - 0.05) + az_v * 0.18 + an_v * -0.13,
                       bo + au_v * (u1 - 0.05) + az_v * (z1 - 0.04) + an_v * -0.13,
                       bo + au_v * (u0 + 0.05) + az_v * (z1 - 0.04) + an_v * -0.13,
                       uvs=[(0, 0), (1.4, 0), (1.4, 1.8), (0, 1.8)])
                b.bf("steel_charcoal", u0 - 0.25, u1 + 0.25, z1 + 0.14, z1 + 0.22, 0.0, 0.88, orig, au, an)
            else:
                add_loft_window(b, orig, au, an, h["u0"], h["u1"], h["z0"], h["z1"], mullions=2, transoms=2)
        # Gable edge rake fascia trim
        b.cyl("steel_charcoal", (gx + sgn * 0.06, -HD - 0.45, Z_EAVES - 0.06), (gx + sgn * 0.06, 0.0, Z_GABLE_PK + 0.04), 0.095, segs=4)
        b.cyl("steel_charcoal", (gx + sgn * 0.06, HD + 0.45, Z_EAVES - 0.06), (gx + sgn * 0.06, 0.0, Z_GABLE_PK + 0.04), 0.095, segs=4)

    # Renewed standing-seam charcoal Zincalum gable roof with generous coastal eaves
    ew, ed = HW + 0.42, HD + 0.48
    rl, rr = (-ew, 0.0, Z_GABLE_PK), (ew, 0.0, Z_GABLE_PK)
    b.sloped_quad("zinc_roof", (-ew, -ed, Z_EAVES - 0.16), (ew, -ed, Z_EAVES - 0.16), rr, rl, u_dir=(1, 0, 0))
    b.sloped_quad("zinc_roof", (ew, ed, Z_EAVES - 0.16), (-ew, ed, Z_EAVES - 0.16), rl, rr, u_dir=(1, 0, 0))
    b.cyl("steel_charcoal", rl, rr, 0.08, segs=5)
    # Gutters & corner matte-charcoal downspouts (strictly z >= 0.0!)
    for (p0, p1) in [
        ((-ew, -ed - 0.06, Z_EAVES - 0.22), (ew, -ed - 0.06, Z_EAVES - 0.22)),
        ((ew, ed + 0.06, Z_EAVES - 0.22), (-ew, ed + 0.06, Z_EAVES - 0.22)),
    ]:
        b.cyl("flashing", p0, p1, 0.065, segs=6)
    for sx in (-1, 1):
        for sy in (-1, 1):
            dx, dy = sx * (HW + 0.09), sy * (HD + 0.09)
            b.cyl("steel_charcoal", (dx, dy, 0.05), (dx, dy, Z_EAVES - 0.10), 0.048, segs=6)
            for sz in (1.4, 3.0, 4.3):
                b.box("steel_charcoal", (dx, dy, sz), (0.14, 0.14, 0.045))

    # Restored contemporary glazed ridge clerestory monitor (echoes 1950 depot skylight!)
    cw, cd = 8.4, 1.35
    cz0 = Z_GABLE_PK - 0.48  # deeply seated into roof slopes
    cz1 = Z_GABLE_PK + 0.56
    cpk = cz1 + 0.42
    # Glazed ribbon sides + end cheeks
    b.quad("glass", (-cw, -cd, cz0 + 0.18), (cw, -cd, cz0 + 0.18), (cw, -cd, cz1), (-cw, -cd, cz1), uvs=[(0, 0), (8, 0), (8, 0.8), (0, 0.8)])
    b.quad("glass", (cw, cd, cz0 + 0.18), (-cw, cd, cz0 + 0.18), (-cw, cd, cz1), (cw, cd, cz1), uvs=[(0, 0), (8, 0), (8, 0.8), (0, 0.8)])
    for sgn in (-1, 1):
        ex = sgn * cw
        b.box("steel_charcoal", (ex, 0.0, (cz0 + cz1) * 0.5), (0.16, cd * 2 + 0.08, cz1 - cz0))
        if sgn > 0:
            b.face("steel_charcoal", ((ex, -cd, cz1), (ex, cd, cz1), (ex, 0.0, cpk)))
        else:
            b.face("steel_charcoal", ((ex, cd, cz1), (ex, -cd, cz1), (ex, 0.0, cpk)))
    for mx in (-6.0, -3.6, -1.2, 1.2, 3.6, 6.0):
        b.box("steel_charcoal", (mx, -cd - 0.02, (cz0 + 0.18 + cz1) * 0.5), (0.06, 0.08, cz1 - (cz0 + 0.18)))
        b.box("steel_charcoal", (mx, cd + 0.02, (cz0 + 0.18 + cz1) * 0.5), (0.06, 0.08, cz1 - (cz0 + 0.18)))
    # Monitor standing-seam zincalum mini-gable cap
    cew, ced = cw + 0.25, cd + 0.28
    b.sloped_quad("zinc_roof", (-cew, -ced, cz1), (cew, -ced, cz1), (cew, 0.0, cpk + 0.04), (-cew, 0.0, cpk + 0.04), u_dir=(1, 0, 0))
    b.sloped_quad("zinc_roof", (cew, ced, cz1), (-cew, ced, cz1), (-cew, 0.0, cpk + 0.04), (cew, 0.0, cpk + 0.04), u_dir=(1, 0, 0))
    b.cyl("steel_charcoal", (-cew, 0.0, cpk + 0.05), (cew, 0.0, cpk + 0.05), 0.055, segs=5)

    # Two sleek low-profile modern stainless ridge vents flanking the clerestory
    for vx in (-11.0, 11.0):
        b.cyl("steel_charcoal", (vx, 0.0, Z_GABLE_PK - 0.15), (vx, 0.0, Z_GABLE_PK + 0.42), 0.18, 0.18, segs=8)
        b.cyl("alum_silver", (vx, 0.0, Z_GABLE_PK + 0.42), (vx, 0.0, Z_GABLE_PK + 0.56), 0.34, 0.08, segs=10, cap=True)

    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    mesh = kit.finalize_and_export(
        b, MAT_SPECS, BUILDING_ID, EPOCH_KEY, W, H, D,
        "x1_2000_centro_cultural.blend",
        open_mat_keys=("glass", "zinc_roof", "awning_terra", "steel_charcoal", "stucco_cream")
    )
    obj = bpy.data.objects.new("X1_2000_Preview", mesh)
    bpy.context.scene.collection.objects.link(obj)

    cam = kit.setup_coquimbo_render((-20.0, -25.0, 4.0), (0.0, 0.0, 3.2), lens=35, samples=32)
    bpy.context.scene.render.resolution_x = 1280
    bpy.context.scene.render.resolution_y = 720
    bpy.context.scene.render.filepath = os.path.join(PREVIEW_DIR, "x1_2000_hero.png")
    bpy.ops.render.render(write_still=True)

    cam.location = Vector((20.5, 21.0, 4.6))
    cam.rotation_euler = (Vector((0.0, 0.0, 2.9)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.render.resolution_x = 960
    bpy.context.scene.render.resolution_y = 600
    bpy.context.scene.render.filepath = os.path.join(PREVIEW_DIR, "x1_2000_trasera.png")
    bpy.ops.render.render(write_still=True)

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(PREVIEW_DIR, "x1_2000_centro_cultural.blend"))
    print("X1_2000_DONE")


if __name__ == "__main__":
    build_x1_2000()
