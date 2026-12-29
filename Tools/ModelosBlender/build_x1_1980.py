"""
AncoRA - X1 1980: Bodega Comercial / Ferreteria Portuaria (Ex-Estacion Ferroviaria)
Replaces Rv_Building_3.obj with an original 1980 adaptive-reuse Chilean warehouse/storefront
on the exact same grid & footprint as X1 1950 (frente = -Y Blender -> +Z Unity):
  W = 28.0 m, D = 10.2 m, H = 5.1 m (X1 27.2x4.7x9.4 + 0.4 m margin each side).
Architecture (post-railway Coquimbo commercial conversion):
  - Same 9-bay rhythm as the 1950 freight station (bays 1, 4, 7 as main cargo/shop bays)
  - Old stone/brick plinth foundation surviving partially under painted concrete-block (bloque de hormigon)
    and weathered pale-grey/blue industrial plaster with salt streaks & dark painted dampness plinth band
  - Stepped commercial false parapet front wall (*parapeto escalonado*) hiding the low corrugated zinc roof
    with oxide stains & galvanized coping flashing
  - Front bays: Bay 1 CLOSED rolling steel shutter, Bay 4 commercial *ferreteria* storefront (anodized aluminum
    glass vitrina + double glass door + ceramic tile bulkhead under deep boxy metal awning with blank 80s stripe),
    Bay 7 HALF-OPEN rolling steel shutter showing dark interior loading dock & raised concrete apron!
  - Remaining bays: high industrial louvered steel windows & smaller commercial vitrinas with thin security grilles
  - Rear: warehouse loading dock concrete apron, two closed steel rolling cargo shutters, plastered blocks
  - Roof: low-pitched corrugated zinc roof slope behind the stepped parapet, slim translucent clerestory band,
    and two cylindrical galvanized turbine ventilators.
"""

import bpy
import math
import os
import sys
from mathutils import Vector

PREVIEW_DIR = os.path.dirname(os.path.abspath(__file__))
if PREVIEW_DIR not in sys.path:
    sys.path.insert(0, PREVIEW_DIR)
import ancora_1980_kit as kit

BUILDING_ID = "X1"
EPOCH_KEY = "1980"
TEX_OUT = os.path.join(kit.REPO, f"Assets/AncoRA/Paseo/_Materiales/Edificios/{BUILDING_ID}/{EPOCH_KEY}/Texturas")
os.makedirs(TEX_OUT, exist_ok=True)

W, D, H = 28.0, 10.2, 5.1
HW, HD = W * 0.5, D * 0.5
WALL_T = 0.30
Z_GROUND = 0.0
Z_PLINTH = 0.85
Z_EAVES = 4.65
Z_PARAPET = 5.10  # exact target H = 5.1 m

# Same 9-bay long grid & 3-bay short grid as X1 1950
BAY_N_LONG = 9
BAY_W_LONG = (W - 1.90) / BAY_N_LONG   # 2.90 m
BAY_XS = [(i - 4.0) * BAY_W_LONG for i in range(BAY_N_LONG)]

BAY_N_SHORT = 3
BAY_W_SHORT = (D - 1.70) / BAY_N_SHORT # 2.833 m
BAY_YS = [(i - 1.0) * BAY_W_SHORT for i in range(BAY_N_SHORT)]

MAT_SPECS = {
    "cinder_block":    dict(name="Block_Hormigon80",    color=[1, 1, 1, 1],            albedo="cinder_block_albedo.png",    normal="cinder_block_normal.png",    metallic=0.0,  roughness=0.90, normalScale=1.25, isGlass=False, emissive=[0, 0, 0]),
    "plaster_grey":    dict(name="Plaster_IndGrey80",   color=[1, 1, 1, 1],            albedo="plaster_indgrey_albedo.png", normal="plaster_indgrey_normal.png", metallic=0.0,  roughness=0.86, normalScale=0.92, isGlass=False, emissive=[0, 0, 0]),
    "plinth_paint":    dict(name="Zocalo_VerdeGris",    color=[1, 1, 1, 1],            albedo="zocalo_paint_albedo.png",    normal="zocalo_paint_normal.png",    metallic=0.0,  roughness=0.78, normalScale=1.00, isGlass=False, emissive=[0, 0, 0]),
    "tile_ochre":      dict(name="Tile_Storefront80",   color=[1, 1, 1, 1],            albedo="tile_store_albedo.png",      normal="tile_store_normal.png",      metallic=0.06, roughness=0.38, normalScale=1.18, isGlass=False, emissive=[0, 0, 0]),
    "rolling_shutter": dict(name="Shutter_Cargo80",     color=[1, 1, 1, 1],            albedo="shutter_cargo_albedo.png",   normal="shutter_cargo_normal.png",   metallic=0.72, roughness=0.48, normalScale=1.45, isGlass=False, emissive=[0, 0, 0]),
    "zinc_roof":       dict(name="Zinc_Roof_X180",      color=[1, 1, 1, 1],            albedo="zinc_x180_albedo.png",       normal="zinc_x180_normal.png",       metallic=0.66, roughness=0.50, normalScale=1.35, isGlass=False, emissive=[0, 0, 0]),
    "concrete_dark":   dict(name="Concrete_Dock80",     color=[0.54, 0.53, 0.50, 1],   albedo="",                           normal="",                           metallic=0.0,  roughness=0.88, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "flashing":        dict(name="Zinc_Coping_Rust",    color=[0.54, 0.49, 0.45, 1],   albedo="",                           normal="",                           metallic=0.42, roughness=0.52, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "alum_silver":     dict(name="Alum_Shopfront",      color=[0.68, 0.69, 0.67, 1],   albedo="",                           normal="",                           metallic=0.60, roughness=0.36, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "steel_dark":      dict(name="Steel_Grille",        color=[0.24, 0.26, 0.28, 1],   albedo="",                           normal="",                           metallic=0.55, roughness=0.46, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "fascia_red":      dict(name="Fascia_Ferreteria",   color=[0.54, 0.19, 0.14, 1],   albedo="",                           normal="",                           metallic=0.08, roughness=0.52, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "fascia_cream":    dict(name="Fascia_StripeCream",  color=[0.82, 0.75, 0.60, 1],   albedo="",                           normal="",                           metallic=0.0,  roughness=0.58, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "interior_dark":   dict(name="Warehouse_Shadow",    color=[0.18, 0.18, 0.19, 1],   albedo="",                           normal="",                           metallic=0.0,  roughness=0.95, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "glass":           dict(name="Glass_Shop80",        color=[0.09, 0.16, 0.19, 1],   albedo="",                           normal="",                           metallic=0.20, roughness=0.05, normalScale=1.0,  isGlass=True,  emissive=[0, 0, 0]),
    "lantern_glow":    dict(name="Sodium_Lamp",         color=[1.0, 0.80, 0.44, 1],    albedo="",                           normal="",                           metallic=0.0,  roughness=0.20, normalScale=1.0,  isGlass=False, emissive=[1.35, 0.88, 0.36]),
}

UV_SCALES = {"cinder_block": 0.62, "plaster_grey": 0.42, "plinth_paint": 0.48, "tile_ochre": 0.90, "rolling_shutter": 0.65, "zinc_roof": 0.85}


def gen_textures():
    kit.tex_concrete_block(TEX_OUT, "cinder_block", (0.165, 0.170, 0.162), (0.275, 0.280, 0.268),
                           mortar_c=(0.115, 0.112, 0.106), rows=8, cols=4, seed=2001)
    kit.tex_stucco_weathered(TEX_OUT, "plaster_indgrey", (0.31, 0.325, 0.318), (0.45, 0.465, 0.452),
                             streak_strength=0.30, seed=2011)
    kit.tex_stucco_weathered(TEX_OUT, "zocalo_paint", (0.068, 0.115, 0.108), (0.135, 0.195, 0.182),
                             streak_strength=0.28, seed=2021)
    kit.tex_ceramic_tile(TEX_OUT, "tile_store", (0.20, 0.085, 0.042), (0.32, 0.145, 0.075),
                         mortar_c=(0.21, 0.195, 0.17), rows=10, cols=5, seed=2031)
    kit.tex_rolling_shutter(TEX_OUT, "shutter_cargo", (0.095, 0.112, 0.132), (0.185, 0.206, 0.228),
                            rust_col=(0.24, 0.092, 0.036), slats=24.0, rust_thresh=0.59, seed=2041)
    kit.tex_zinc_weathered(TEX_OUT, "zinc_x180", (0.135, 0.148, 0.158), (0.245, 0.258, 0.268),
                           rust_col=(0.24, 0.092, 0.036), rust_thresh=0.57, waves=14.0, vertical=True, seed=2051)


def wall_band(b, origin, axis_u, axis_n, hw, mat_key, z_lo, z_hi, d_in, d_out, holes):
    us = {-hw, hw}
    rel = [h for h in holes if h["z1"] > z_lo + 1e-4 and h["z0"] < z_hi - 1e-4]
    for h in rel:
        us.add(max(-hw, h["u0"]))
        us.add(min(hw, h["u1"]))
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


def add_sodium_floodlight(b, origin, axis_u, axis_n, u, z, d_wall=0.0):
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    bo = Vector(origin) + au * u + az * z
    p0 = bo + an * d_wall
    p1 = bo + an * (d_wall + 0.42) + az * 0.08
    b.cyl("steel_dark", p0, p1, 0.022, segs=4)
    b.bf("steel_dark", u - 0.16, u + 0.16, z + 0.04, z + 0.16, d_wall + 0.34, d_wall + 0.58, origin, axis_u, axis_n)
    b.bf("lantern_glow", u - 0.13, u + 0.13, z + 0.02, z + 0.05, d_wall + 0.37, d_wall + 0.55, origin, axis_u, axis_n)


def add_cargo_shutter(b, origin, axis_u, axis_n, u, w, z0, z1, half_open=False):
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    bo = Vector(origin)
    u0, u1 = u - w * 0.5, u + w * 0.5
    # Raised concrete loading dock apron
    b.bf("concrete_dark", u0 - 0.25, u1 + 0.25, Z_GROUND, z0, -0.04, 0.88, origin, axis_u, axis_n, skip_back=True)
    # Steel bumper bollard posts
    for sgn in (-1, 1):
        bu = u + sgn * (w * 0.5 + 0.16)
        b.cyl("steel_dark", bo + au * bu + an * 0.72 + az * z0, bo + au * bu + an * 0.72 + az * (z0 + 0.78), 0.065, segs=6, cap=True)
    # Drum box + side guide rails
    b.bf("steel_dark", u0 - 0.04, u1 + 0.04, z1 - 0.44, z1 + 0.04, -0.14, 0.22, origin, axis_u, axis_n, skip_back=True)
    b.bf("steel_dark", u0 - 0.02, u0 + 0.07, z0, z1 - 0.40, -0.10, 0.06, origin, axis_u, axis_n, skip_back=True)
    b.bf("steel_dark", u1 - 0.07, u1 + 0.02, z0, z1 - 0.40, -0.10, 0.06, origin, axis_u, axis_n, skip_back=True)
    bot_z = z0 + (z1 - 0.44 - z0) * 0.56 if half_open else z0 + 0.02
    b.quad("rolling_shutter",
           bo + au * (u0 + 0.05) + az * bot_z + an * -0.04,
           bo + au * (u1 - 0.05) + az * bot_z + an * -0.04,
           bo + au * (u1 - 0.05) + az * (z1 - 0.44) + an * -0.04,
           bo + au * (u0 + 0.05) + az * (z1 - 0.44) + an * -0.04,
           uvs=[(0, 0), (1.0, 0), (1.0, (z1 - 0.44 - bot_z) / 2.0), (0, (z1 - 0.44 - bot_z) / 2.0)])
    b.bf("steel_dark", u0 + 0.04, u1 - 0.04, bot_z - 0.04, bot_z + 0.08, -0.07, 0.02, origin, axis_u, axis_n, skip_back=True)
    if half_open:
        # Recessed dark warehouse doorway behind open lower shutter
        b.bf("interior_dark", u0 + 0.06, u1 - 0.06, z0, bot_z, -0.34, -0.22, origin, axis_u, axis_n, skip_back=True)


def add_industrial_window(b, origin, axis_u, axis_n, u0, u1, z0, z1, grille=False):
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    bo = Vector(origin)
    b.bf("concrete_dark", u0 - 0.08, u1 + 0.08, z0 - 0.10, z0 + 0.02, -0.24, 0.12, origin, axis_u, axis_n, skip_back=True)
    b.bf("steel_dark", u0, u1, z0, z0 + 0.045, -0.20, -0.07, origin, axis_u, axis_n, skip_back=True)
    b.bf("steel_dark", u0, u1, z1 - 0.045, z1, -0.20, -0.07, origin, axis_u, axis_n, skip_back=True)
    b.bf("steel_dark", u0, u0 + 0.045, z0, z1, -0.20, -0.07, origin, axis_u, axis_n, skip_back=True)
    b.bf("steel_dark", u1 - 0.045, u1, z0, z1, -0.20, -0.07, origin, axis_u, axis_n, skip_back=True)
    b.quad("glass",
           bo + au * (u0 + 0.045) + az * (z0 + 0.045) + an * -0.145,
           bo + au * (u1 - 0.045) + az * (z0 + 0.045) + an * -0.145,
           bo + au * (u1 - 0.045) + az * (z1 - 0.045) + an * -0.145,
           bo + au * (u0 + 0.045) + az * (z1 - 0.045) + an * -0.145,
           uvs=[(0, 0), (1.0, 0), (1.0, 1.0), (0, 1.0)])
    # Industrial steel muntin cross
    for f in (0.33, 0.67):
        mu = u0 + f * (u1 - u0)
        b.bf("steel_dark", mu - 0.018, mu + 0.018, z0 + 0.04, z1 - 0.04, -0.165, -0.11, origin, axis_u, axis_n, skip_back=True)
    mz = (z0 + z1) * 0.5
    b.bf("steel_dark", u0 + 0.04, u1 - 0.04, mz - 0.018, mz + 0.018, -0.165, -0.11, origin, axis_u, axis_n, skip_back=True)
    if grille:
        # Thin outer security bars (*reja de fierro*)
        for i in range(5):
            gu = u0 + 0.14 + i * ((u1 - u0 - 0.28) / 4.0)
            b.bf("steel_dark", gu - 0.012, gu + 0.012, z0 + 0.02, z1 - 0.02, -0.01, 0.025, origin, axis_u, axis_n)
        for f in (0.28, 0.72):
            gz = z0 + f * (z1 - z0)
            b.bf("steel_dark", u0 + 0.02, u1 - 0.02, gz - 0.012, gz + 0.012, -0.01, 0.025, origin, axis_u, axis_n)


def build_x1_1980():
    gen_textures()
    mats = kit.make_preview_mats(MAT_SPECS, TEX_OUT)
    b = kit.OptBuilder(mats, uv_scales=UV_SCALES)

    # Solid inner shell & floor slab (concrete_dark reads cleanly during _Reveal cutaway!)
    b.box("concrete_dark", (0, 0, 0.08), (W - 0.08, D - 0.08, 0.16))
    b.box("concrete_dark", (0, 0, Z_EAVES * 0.5), (W - 0.72, D - 0.72, Z_EAVES - 0.08))

    # --- FRONT (-Y -> Unity +Z): 9 bays adaptive-reuse commercial ferreteria & cargo shutters ---
    fo = (0, -HD, 0)
    fau, fan = (1, 0, 0), (0, -1, 0)
    front_holes = []
    for i, cx in enumerate(BAY_XS):
        if i in (1, 7):
            front_holes.append(dict(u0=cx - 1.18, u1=cx + 1.18, z0=0.30, z1=3.70))
        elif i == 4:
            # Main commercial shopfront (double width!)
            front_holes.append(dict(u0=cx - 2.30, u1=cx + 2.30, z0=0.06, z1=3.45))
        elif i in (3, 5):
            continue  # widened central shopfront occupies inner edges of 3 & 5
        elif i in (2, 6):
            front_holes.append(dict(u0=cx - 0.85, u1=cx + 0.85, z0=1.22, z1=3.20))
        else:
            front_holes.append(dict(u0=cx - 0.82, u1=cx + 0.82, z0=2.05, z1=3.35))

    wall_band(b, fo, fau, fan, HW, "plinth_paint", Z_GROUND, Z_PLINTH, -WALL_T, 0.05, front_holes)
    wall_band(b, fo, fau, fan, HW, "cinder_block", Z_PLINTH, 3.85, -WALL_T, 0.0, front_holes)
    wall_band(b, fo, fau, fan, HW, "plaster_grey", 3.85, Z_PARAPET, -WALL_T, 0.0, front_holes)

    # Structural pilasters marking original 1950 warehouse rhythm
    for i in range(BAY_N_LONG - 1):
        if i in (3, 4):
            continue  # cleared for wide ferreteria shopfront!
        pu = (BAY_XS[i] + BAY_XS[i + 1]) * 0.5
        b.bf("cinder_block", pu - 0.22, pu + 0.22, Z_PLINTH, 3.90, -0.02, 0.11, fo, fau, fan, skip_back=True)
    for s in (-1, 1):
        px0 = s * (HW - 0.36) if s > 0 else -HW - 0.04
        px1 = HW + 0.04 if s > 0 else -HW + 0.36
        b.bf("concrete_dark", px0, px1, Z_GROUND, Z_PARAPET, -0.02, 0.12, fo, fau, fan, skip_back=True)

    # Stepped commercial false parapet crown (*fronton comercial escalonado*) + blank painted fascia band!
    b.bf("plaster_grey", -5.8, 5.8, Z_PARAPET - 0.10, Z_PARAPET + 0.82, -WALL_T, 0.08, fo, fau, fan, skip_back=True)
    b.bf("fascia_red", -5.6, 5.6, Z_PARAPET + 0.04, Z_PARAPET + 0.66, 0.06, 0.14, fo, fau, fan, skip_back=True)
    b.bf("fascia_cream", -5.4, 5.4, Z_PARAPET + 0.18, Z_PARAPET + 0.30, 0.13, 0.165, fo, fau, fan, skip_back=True)
    # Side wings coping + stepped crown coping in rusty zinc flashing
    b.bf("flashing", -HW - 0.08, -5.8, Z_PARAPET - 0.02, Z_PARAPET + 0.08, -WALL_T - 0.04, 0.14, fo, fau, fan)
    b.bf("flashing", 5.8, HW + 0.08, Z_PARAPET - 0.02, Z_PARAPET + 0.08, -WALL_T - 0.04, 0.14, fo, fau, fan)
    b.bf("flashing", -5.92, 5.92, Z_PARAPET + 0.82, Z_PARAPET + 0.92, -WALL_T - 0.04, 0.18, fo, fau, fan)

    # Front doors / shutters / windows
    for i, cx in enumerate(BAY_XS):
        if i == 1:
            add_cargo_shutter(b, fo, fau, fan, cx, 2.36, 0.30, 3.70, half_open=False)
        elif i == 7:
            add_cargo_shutter(b, fo, fau, fan, cx, 2.36, 0.30, 3.70, half_open=True)
        elif i == 4:
            # Wide commercial ferreteria storefront (vitrina + double anodized aluminum door)
            u0, u1 = cx - 2.30, cx + 2.30
            b.bf("concrete_dark", u0 - 0.16, u1 + 0.16, Z_GROUND, 0.06, -0.26, 0.95, fo, fau, fan, skip_back=True)
            b.bf("tile_ochre", u0, cx - 0.96, 0.06, 0.72, -0.20, -0.02, fo, fau, fan, skip_back=True)
            b.bf("tile_ochre", cx + 0.96, u1, 0.06, 0.72, -0.20, -0.02, fo, fau, fan, skip_back=True)
            # Aluminum frames
            b.bf("alum_silver", u0, u1, 3.38, 3.45, -0.22, -0.06, fo, fau, fan, skip_back=True)
            b.bf("alum_silver", u0, u1, 2.66, 2.74, -0.22, -0.06, fo, fau, fan, skip_back=True)
            for fx in (u0 + 0.04, cx - 0.96, cx, cx + 0.96, u1 - 0.04):
                b.bf("alum_silver", fx - 0.035, fx + 0.035, 0.06, 3.40, -0.22, -0.06, fo, fau, fan, skip_back=True)
            # Double door kickplates & handles
            b.bf("alum_silver", cx - 0.94, cx + 0.94, 0.08, 0.44, -0.19, -0.12, fo, fau, fan, skip_back=True)
            b.bf("steel_dark", cx - 0.12, cx - 0.08, 1.02, 1.38, -0.10, -0.04, fo, fau, fan)
            b.bf("steel_dark", cx + 0.08, cx + 0.12, 1.02, 1.38, -0.10, -0.04, fo, fau, fan)
            # Storefront display glass quads
            for (ga, gb, gz0, gz1) in [
                (u0 + 0.07, cx - 0.99, 0.72, 2.66),
                (cx + 0.99, u1 - 0.07, 0.72, 2.66),
                (cx - 0.92, cx - 0.03, 0.44, 2.66),
                (cx + 0.03, cx + 0.92, 0.44, 2.66),
                (u0 + 0.07, u1 - 0.07, 2.74, 3.38),
            ]:
                b.quad("glass",
                       Vector(fo) + Vector(fau) * ga + Vector((0, 0, gz0)) + Vector(fan) * -0.14,
                       Vector(fo) + Vector(fau) * gb + Vector((0, 0, gz0)) + Vector(fan) * -0.14,
                       Vector(fo) + Vector(fau) * gb + Vector((0, 0, gz1)) + Vector(fan) * -0.14,
                       Vector(fo) + Vector(fau) * ga + Vector((0, 0, gz1)) + Vector(fan) * -0.14,
                       uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
            # Deep boxy cantilevered commercial awning (*alero metalico comercial*)
            b.bf("steel_dark", u0 - 0.65, u1 + 0.65, 3.55, 3.86, 0.0, 1.52, fo, fau, fan, skip_back=True)
            b.bf("fascia_red", u0 - 0.68, u1 + 0.68, 3.55, 3.98, 1.48, 1.58, fo, fau, fan, skip_back=True)
            b.bf("fascia_cream", u0 - 0.66, u1 + 0.66, 3.66, 3.76, 1.56, 1.60, fo, fau, fan, skip_back=True)
            b.bf("flashing", u0 - 0.70, u1 + 0.70, 3.98, 4.04, 1.44, 1.62, fo, fau, fan)
            # Soffit fluorescent light
            b.bf("lantern_glow", cx - 1.25, cx + 1.25, 3.52, 3.55, 0.68, 0.90, fo, fau, fan)
        elif i in (2, 6):
            # Smaller shop windows with steel security grille bars!
            b.bf("tile_ochre", cx - 0.88, cx + 0.88, 0.04, 1.18, -0.02, 0.04, fo, fau, fan, skip_back=True)
            add_industrial_window(b, fo, fau, fan, cx - 0.85, cx + 0.85, 1.22, 3.20, grille=True)
        elif i in (0, 8):
            add_industrial_window(b, fo, fau, fan, cx - 0.82, cx + 0.82, 2.05, 3.35, grille=True)
        # Vintage exterior sodium floodlights over cargo shutters
        if i in (1, 7):
            add_sodium_floodlight(b, fo, fau, fan, cx, 4.18, d_wall=0.0)

    # --- REAR (+Y -> Unity -Z): Industrial loading back wall with 2 closed cargo shutters & clerestory windows ---
    ro = (0, HD, 0)
    rau, ran = (-1, 0, 0), (0, 1, 0)
    rear_holes = []
    for i, cx in enumerate(BAY_XS):
        ru = -cx
        if i in (2, 6):
            rear_holes.append(dict(u0=ru - 1.22, u1=ru + 1.22, z0=0.34, z1=3.68))
        else:
            rear_holes.append(dict(u0=ru - 0.88, u1=ru + 0.88, z0=2.35, z1=3.55))
    wall_band(b, ro, rau, ran, HW, "plinth_paint", Z_GROUND, Z_PLINTH, -WALL_T, 0.05, rear_holes)
    wall_band(b, ro, rau, ran, HW, "cinder_block", Z_PLINTH, 3.85, -WALL_T, 0.0, rear_holes)
    wall_band(b, ro, rau, ran, HW, "plaster_grey", 3.85, Z_EAVES, -WALL_T, 0.0, rear_holes)
    for i in range(BAY_N_LONG - 1):
        pu = (BAY_XS[i] + BAY_XS[i + 1]) * 0.5
        b.bf("cinder_block", -pu - 0.20, -pu + 0.20, Z_PLINTH, Z_EAVES, -0.02, 0.10, ro, rau, ran, skip_back=True)
    for s in (-1, 1):
        px0 = s * (HW - 0.36) if s > 0 else -HW - 0.04
        px1 = HW + 0.04 if s > 0 else -HW + 0.36
        b.bf("concrete_dark", px0, px1, Z_GROUND, Z_EAVES, -0.02, 0.12, ro, rau, ran, skip_back=True)
    for i, cx in enumerate(BAY_XS):
        ru = -cx
        if i in (2, 6):
            add_cargo_shutter(b, ro, rau, ran, ru, 2.44, 0.34, 3.68, half_open=False)
            add_sodium_floodlight(b, ro, rau, ran, ru, 4.08, d_wall=0.0)
        else:
            add_industrial_window(b, ro, rau, ran, ru - 0.88, ru + 0.88, 2.35, 3.55, grille=False)

    # --- SIDES (-X and +X): Stepped concrete-capped parapet gables (NO railway clock anymore!) ---
    Z_GABLE_PK = 6.55
    for (sgn, orig, au, an) in [(-1, (-HW, 0, 0), (0, -1, 0), (-1, 0, 0)), (1, (HW, 0, 0), (0, 1, 0), (1, 0, 0))]:
        side_holes = []
        for j, y in enumerate(BAY_YS):
            su = -y if sgn < 0 else y
            if j == 1:
                side_holes.append(dict(u0=su - 0.56, u1=su + 0.56, z0=0.14, z1=2.38))
            else:
                side_holes.append(dict(u0=su - 0.78, u1=su + 0.78, z0=2.15, z1=3.45))
        wall_band(b, orig, au, an, HD, "plinth_paint", Z_GROUND, Z_PLINTH, -WALL_T, 0.05, side_holes)
        wall_band(b, orig, au, an, HD, "cinder_block", Z_PLINTH, 3.85, -WALL_T, 0.0, side_holes)
        wall_band(b, orig, au, an, HD, "plaster_grey", 3.85, Z_EAVES, -WALL_T, 0.0, side_holes)
        # Closed solid triangular parapet gable prism (0.24 m thick so recalc_face_normals can NEVER flip it!)
        gx = sgn * HW
        gx_out = gx
        gx_in = sgn * (HW - 0.24)
        ol, or_, ot = (gx_out, -HD, Z_EAVES), (gx_out, HD, Z_EAVES), (gx_out, 0.0, Z_GABLE_PK)
        il, ir_, it = (gx_in, -HD, Z_EAVES), (gx_in, HD, Z_EAVES), (gx_in, 0.0, Z_GABLE_PK)
        if sgn < 0:
            b.face("plaster_grey", (or_, ol, ot))
            b.face("plaster_grey", (il, ir_, it))
            b.quad("plaster_grey", ol, il, it, ot)
            b.quad("plaster_grey", or_, ot, it, ir_)
            b.quad("plaster_grey", ol, or_, ir_, il)
        else:
            b.face("plaster_grey", (ol, or_, ot))
            b.face("plaster_grey", (ir_, il, it))
            b.quad("plaster_grey", or_, ir_, it, ot)
            b.quad("plaster_grey", ol, ot, it, il)
            b.quad("plaster_grey", or_, ol, il, ir_)
        # Subtle blank square vent louver where the old 1950 station clock used to be!
        b.bf("steel_dark", -0.60, 0.60, 4.95, 5.75, -0.02, 0.08, orig, au, an, skip_back=True)
        for li in range(4):
            b.bf("flashing", -0.54, 0.54, 5.05 + li * 0.16, 5.10 + li * 0.16, 0.06, 0.11, orig, au, an)
        # Side service door + small zinc hood + high louvered windows
        for j, y in enumerate(BAY_YS):
            su = -y if sgn < 0 else y
            if j == 1:
                b.bf("concrete_dark", su - 0.78, su + 0.78, Z_GROUND, 0.14, 0.0, 0.65, orig, au, an, skip_back=True)
                b.bf("steel_dark", su - 0.56, su + 0.56, 0.14, 2.38, -0.18, 0.02, orig, au, an, skip_back=True)
                b.bf("flashing", su - 0.72, su + 0.72, 2.52, 2.60, 0.0, 0.72, orig, au, an)
            else:
                add_industrial_window(b, orig, au, an, su - 0.78, su + 0.78, 2.15, 3.45, grille=True)
        # Side parapet corner caps
        b.cyl("flashing", (gx, -HD, Z_EAVES + 0.04), (gx, 0.0, Z_GABLE_PK + 0.06), 0.12, segs=4)
        b.cyl("flashing", (gx, HD, Z_EAVES + 0.04), (gx, 0.0, Z_GABLE_PK + 0.06), 0.12, segs=4)

    # --- LOW-PITCHED CORRUGATED ZINC ROOF BEHIND FRONT PARAPET + TURBINE VENTS ---
    ew, ed = HW + 0.16, HD + 0.42
    z_front_roof = Z_EAVES + 0.18
    z_back_tip = Z_EAVES - 0.16
    rl, rr = (-ew, 0.0, Z_GABLE_PK), (ew, 0.0, Z_GABLE_PK)
    b.sloped_quad("zinc_roof", (-ew, -HD + 0.20, z_front_roof), (ew, -HD + 0.20, z_front_roof), rr, rl, u_dir=(1, 0, 0))
    b.sloped_quad("zinc_roof", (ew, ed, z_back_tip), (-ew, ed, z_back_tip), rl, rr, u_dir=(1, 0, 0))
    b.cyl("flashing", rl, rr, 0.09, segs=5)
    # Rear gutter & corner downspouts
    b.cyl("flashing", (-ew, ed + 0.08, z_back_tip - 0.08), (ew, ed + 0.08, z_back_tip - 0.08), 0.072, segs=6)
    for sx in (-1, 1):
        for sy in (-1, 1):
            dx, dy = sx * (HW + 0.07), sy * (HD + 0.07)
            b.cyl("flashing", (dx, dy, Z_GROUND + 0.06), (dx, dy, Z_EAVES + 0.05), 0.050, segs=6)
            for sz in (1.4, 3.0, 4.3):
                b.box("steel_dark", (dx, dy, sz), (0.14, 0.14, 0.05))

    # Low ridge exhaust turbine ventilators (3 galvanized 80s industrial extractors)
    for vx in (-8.5, 0.0, 8.5):
        b.cyl("flashing", (vx, 0.0, Z_GABLE_PK - 0.15), (vx, 0.0, Z_GABLE_PK + 0.48), 0.22, 0.22, segs=8)
        b.cyl("alum_silver", (vx, 0.0, Z_GABLE_PK + 0.48), (vx, 0.0, Z_GABLE_PK + 0.88), 0.34, 0.26, segs=10, cap=True)
        b.cyl("flashing", (vx, 0.0, Z_GABLE_PK + 0.88), (vx, 0.0, Z_GABLE_PK + 1.00), 0.38, 0.06, segs=10, cap=True)

    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    mesh = kit.finalize_and_export(
        b, MAT_SPECS, BUILDING_ID, EPOCH_KEY, W, H, D,
        "x1_1980_bodega_comercial.blend",
        open_mat_keys=("glass", "rolling_shutter", "zinc_roof")
    )
    obj = bpy.data.objects.new("X1_1980_Preview", mesh)
    bpy.context.scene.collection.objects.link(obj)

    cam = kit.setup_coquimbo_render((-20.0, -25.0, 4.0), (0.0, 0.0, 3.1), lens=35, samples=32)
    bpy.context.scene.render.resolution_x = 1280
    bpy.context.scene.render.resolution_y = 720
    bpy.context.scene.render.filepath = os.path.join(PREVIEW_DIR, "x1_1980_hero.png")
    bpy.ops.render.render(write_still=True)

    cam.location = Vector((20.5, 21.0, 4.6))
    cam.rotation_euler = (Vector((0.0, 0.0, 2.8)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.render.resolution_x = 960
    bpy.context.scene.render.resolution_y = 600
    bpy.context.scene.render.filepath = os.path.join(PREVIEW_DIR, "x1_1980_trasera.png")
    bpy.ops.render.render(write_still=True)

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(PREVIEW_DIR, "x1_1980_bodega_comercial.blend"))
    print("X1_1980_DONE")


if __name__ == "__main__":
    build_x1_1980()
