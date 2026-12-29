"""
AncoRA - Teologia 1980: Edificio Comercial y Oficinas Portuarias (Coquimbo anos 80)
Replaces Rv_Building_3.obj with an original, coastal Chilean 1980 commercial/office building
on the exact same grid & footprint as Teologia 1950 (frente = -Y Blender -> +Z Unity):
  W = 23.1 m, D = 11.5 m, H = 8.7 m (Teologia 22.3x8.3x10.7 + 0.4 m margin each side).
Architecture:
  - Exposed board-formed concrete structural piers & cantilevered slabs with rain/salt streaks
  - Ground-floor commercial arcade: terrazzo plinth, anodized aluminum vitrinas, rolling steel
    shutters (closed + half-open with external drum boxes), deep cantilevered marquesina awning
  - Second floor: ochre-cream weathered stucco + glazed teal-grey 80s ceramic tile spandrels,
    continuous strip windows (antepecho corrido), straight concrete balcony with steel rail,
    and rhythmic vertical concrete sun fins (quiebravistas) framing the flanking bays
  - Stepped flat parapet with zinc coping & mild rust, setback rooftop stair/elevator penthouse
    with louvered vents, galvanized rooftop water tank on steel frame, slim antenna mast,
    AC condenser units on rear/sides, and exterior rainwater downspouts.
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

BUILDING_ID = "Teologia"
EPOCH_KEY = "1980"
TEX_OUT = os.path.join(kit.REPO, f"Assets/AncoRA/Paseo/_Materiales/Edificios/{BUILDING_ID}/{EPOCH_KEY}/Texturas")
os.makedirs(TEX_OUT, exist_ok=True)

W, D, H = 23.1, 11.5, 8.7
HW, HD = W * 0.5, D * 0.5
WALL_T = 0.28
Z_GROUND = 0.0
Z_PLINTH = 0.62
Z_F1_TOP = 4.35
Z_F2_TOP = 8.15
Z_PARAPET = 8.70  # exact target H = 8.7 m (parapet coping sits at 8.70..8.82)

# Same 7-bay long grid & 3-bay short grid as Teologia 1950 for visual continuity across time!
BAY_N_LONG = 7
BAY_W_LONG = (W - 1.50) / BAY_N_LONG   # 3.0857 m
BAY_XS = [(i - 3.0) * BAY_W_LONG for i in range(BAY_N_LONG)]

BAY_N_SHORT = 3
BAY_W_SHORT = (D - 1.50) / BAY_N_SHORT # 3.3333 m
BAY_YS = [(i - 1.0) * BAY_W_SHORT for i in range(BAY_N_SHORT)]

MAT_SPECS = {
    "concrete":        dict(name="Concrete_Hormigon",  color=[1, 1, 1, 1],            albedo="concrete_board_albedo.png",  normal="concrete_board_normal.png",  metallic=0.0,  roughness=0.86, normalScale=1.15, isGlass=False, emissive=[0, 0, 0]),
    "concrete_dark":   dict(name="Concrete_DarkSlab",  color=[1, 1, 1, 1],            albedo="concrete_slab_albedo.png",   normal="concrete_slab_normal.png",   metallic=0.0,  roughness=0.88, normalScale=1.10, isGlass=False, emissive=[0, 0, 0]),
    "stucco":          dict(name="Stucco_Ochre80",     color=[1, 1, 1, 1],            albedo="stucco_ochre80_albedo.png",  normal="stucco_ochre80_normal.png",  metallic=0.0,  roughness=0.85, normalScale=0.90, isGlass=False, emissive=[0, 0, 0]),
    "tile_teal":       dict(name="Tile_Teal80",        color=[1, 1, 1, 1],            albedo="tile_teal80_albedo.png",     normal="tile_teal80_normal.png",     metallic=0.08, roughness=0.34, normalScale=1.20, isGlass=False, emissive=[0, 0, 0]),
    "terrazzo":        dict(name="Terrazzo_Plinth",    color=[1, 1, 1, 1],            albedo="terrazzo_plinth_albedo.png", normal="terrazzo_plinth_normal.png", metallic=0.0,  roughness=0.66, normalScale=1.05, isGlass=False, emissive=[0, 0, 0]),
    "rolling_shutter": dict(name="Shutter_SteelRoll",  color=[1, 1, 1, 1],            albedo="rolling_shutter_albedo.png", normal="rolling_shutter_normal.png", metallic=0.72, roughness=0.46, normalScale=1.45, isGlass=False, emissive=[0, 0, 0]),
    "zinc_roof":       dict(name="Zinc_Roof_80",       color=[1, 1, 1, 1],            albedo="zinc_roof_80_albedo.png",    normal="zinc_roof_80_normal.png",    metallic=0.68, roughness=0.48, normalScale=1.25, isGlass=False, emissive=[0, 0, 0]),
    "alum_bronze":     dict(name="Alum_DarkBronze",    color=[0.30, 0.24, 0.20, 1],   albedo="",                           normal="",                           metallic=0.55, roughness=0.38, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "alum_silver":     dict(name="Alum_Anodized",      color=[0.66, 0.67, 0.65, 1],   albedo="",                           normal="",                           metallic=0.60, roughness=0.36, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "flashing":        dict(name="Zinc_Coping",        color=[0.54, 0.52, 0.49, 1],   albedo="",                           normal="",                           metallic=0.45, roughness=0.50, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "fascia_navy":     dict(name="Fascia_80Navy",      color=[0.16, 0.27, 0.39, 1],   albedo="",                           normal="",                           metallic=0.14, roughness=0.50, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "fascia_stripe":   dict(name="Fascia_80Ochre",     color=[0.78, 0.45, 0.19, 1],   albedo="",                           normal="",                           metallic=0.0,  roughness=0.54, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "steel_dark":      dict(name="Steel_Utility",      color=[0.24, 0.26, 0.28, 1],   albedo="",                           normal="",                           metallic=0.55, roughness=0.46, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "glass":           dict(name="Glass_80Tinted",     color=[0.09, 0.17, 0.20, 1],   albedo="",                           normal="",                           metallic=0.20, roughness=0.05, normalScale=1.0,  isGlass=True,  emissive=[0, 0, 0]),
    "lantern_glow":    dict(name="Soffit_Fluorescent", color=[1.0, 0.94, 0.80, 1],    albedo="",                           normal="",                           metallic=0.0,  roughness=0.20, normalScale=1.0,  isGlass=False, emissive=[1.15, 1.05, 0.82]),
}

UV_SCALES = {
    "concrete": 0.38,
    "concrete_dark": 0.42,
    "stucco": 0.45,
    "tile_teal": 0.90,
    "terrazzo": 0.65,
    "rolling_shutter": 0.65,
    "zinc_roof": 0.75,
}


def gen_textures():
    kit.tex_exposed_concrete(TEX_OUT, "concrete_board", (0.205, 0.198, 0.184), (0.315, 0.304, 0.284),
                             panels_x=2, panels_y=2, streak_strength=0.28, seed=1801)
    kit.tex_exposed_concrete(TEX_OUT, "concrete_slab", (0.115, 0.112, 0.106), (0.190, 0.186, 0.176),
                             panels_x=3, panels_y=1, streak_strength=0.34, seed=1805)
    kit.tex_stucco_weathered(TEX_OUT, "stucco_ochre80", (0.34, 0.285, 0.210), (0.50, 0.432, 0.328),
                             streak_strength=0.26, seed=1811)
    kit.tex_ceramic_tile(TEX_OUT, "tile_teal80", (0.042, 0.112, 0.132), (0.095, 0.205, 0.228),
                         mortar_c=(0.20, 0.20, 0.18), rows=12, cols=6, seed=1831)
    kit.tex_terrazzo_plinth(TEX_OUT, "terrazzo_plinth", (0.068, 0.072, 0.070), (0.135, 0.138, 0.134),
                            rows=4, cols=2, seed=1851)
    kit.tex_rolling_shutter(TEX_OUT, "rolling_shutter", (0.105, 0.118, 0.132), (0.205, 0.220, 0.236),
                            rust_col=(0.22, 0.088, 0.036), slats=24.0, rust_thresh=0.62, seed=1821)
    kit.tex_zinc_weathered(TEX_OUT, "zinc_roof_80", (0.15, 0.162, 0.174), (0.265, 0.278, 0.288),
                           rust_col=(0.24, 0.092, 0.038), rust_thresh=0.61, waves=14.0, vertical=True, seed=1871)


def add_ac_unit(b, origin, axis_u, axis_n, u, z, d_wall=0.0):
    """Exterior 1980s window/split AC condenser box on steel L-brackets."""
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    b.bf("steel_dark", u - 0.32, u - 0.26, z - 0.22, z + 0.02, d_wall, d_wall + 0.38, origin, axis_u, axis_n, skip_back=True)
    b.bf("steel_dark", u + 0.26, u + 0.32, z - 0.22, z + 0.02, d_wall, d_wall + 0.38, origin, axis_u, axis_n, skip_back=True)
    b.bf("alum_silver", u - 0.36, u + 0.36, z + 0.02, z + 0.50, d_wall + 0.04, d_wall + 0.40, origin, axis_u, axis_n, skip_back=True)
    # Dark grille circle / louver face
    b.bf("steel_dark", u - 0.26, u + 0.06, z + 0.10, z + 0.42, d_wall + 0.39, d_wall + 0.42, origin, axis_u, axis_n, skip_back=True)
    for gi in range(4):
        gz = z + 0.13 + gi * 0.08
        b.bf("alum_silver", u - 0.25, u + 0.05, gz, gz + 0.018, d_wall + 0.41, d_wall + 0.43, origin, axis_u, axis_n, skip_back=True)
    b.bf("steel_dark", u + 0.12, u + 0.30, z + 0.12, z + 0.40, d_wall + 0.39, d_wall + 0.415, origin, axis_u, axis_n, skip_back=True)


def add_strip_window(b, origin, axis_u, axis_n, u0, u1, z0, z1, mullions=4):
    """Continuous 1980s anodized bronze aluminum ribbon window with recessed glass & spandrel sill."""
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    bo = Vector(origin)
    # Concrete drip sill
    b.bf("concrete_dark", u0 - 0.06, u1 + 0.06, z0 - 0.10, z0 + 0.015, -0.22, 0.13, origin, axis_u, axis_n, skip_back=True)
    # Anodized outer frame
    fw = 0.05
    b.bf("alum_bronze", u0, u1, z0, z0 + fw, -0.20, -0.07, origin, axis_u, axis_n, skip_back=True)
    b.bf("alum_bronze", u0, u1, z1 - fw, z1, -0.20, -0.07, origin, axis_u, axis_n, skip_back=True)
    b.bf("alum_bronze", u0, u0 + fw, z0, z1, -0.20, -0.07, origin, axis_u, axis_n, skip_back=True)
    b.bf("alum_bronze", u1 - fw, u1, z0, z1, -0.20, -0.07, origin, axis_u, axis_n, skip_back=True)
    # Glass ribbon (single open quad)
    gd = -0.145
    b.quad("glass",
           bo + au * (u0 + fw) + az * (z0 + fw) + an * gd,
           bo + au * (u1 - fw) + az * (z0 + fw) + an * gd,
           bo + au * (u1 - fw) + az * (z1 - fw) + an * gd,
           bo + au * (u0 + fw) + az * (z1 - fw) + an * gd,
           uvs=[(0, 0), (max(1.0, (u1 - u0) / 1.4), 0), (max(1.0, (u1 - u0) / 1.4), 1), (0, 1)])
    # Vertical aluminum mullions + horizontal transom bar at 72% height
    zt = z0 + (z1 - z0) * 0.72
    b.bf("alum_bronze", u0 + fw, u1 - fw, zt - 0.025, zt + 0.025, -0.17, -0.095, origin, axis_u, axis_n, skip_back=True)
    for i in range(1, mullions):
        mu = u0 + i * ((u1 - u0) / mullions)
        b.bf("alum_bronze", mu - 0.025, mu + 0.025, z0 + fw, z1 - fw, -0.175, -0.088, origin, axis_u, axis_n, skip_back=True)
    # Occasional slim sliding-window inner vertical bar
    for i in range(mullions):
        if i % 2 == 0:
            su = u0 + (i + 0.5) * ((u1 - u0) / mullions)
            b.bf("alum_silver", su - 0.015, su + 0.015, z0 + fw, zt - 0.02, -0.155, -0.115, origin, axis_u, axis_n, skip_back=True)


def add_storefront_bay(b, origin, axis_u, axis_n, u, w, z_floor, z_top, mode="vitrina"):
    """
    1980 commercial ground-floor bay:
      mode='vitrina': wide anodized display window over dark terrazzo bulkhead + glazed transom
      mode='shutter_half': half-down rolling steel shutter over display window + external drum box
      mode='shutter_closed': fully closed rolling steel shutter + side U-channels + drum box
      mode='main_door': recessed double anodized aluminum glass office/commercial entrance
    """
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    bo = Vector(origin)
    u0, u1 = u - w * 0.5, u + w * 0.5

    def glass_quad(gu0, gu1, gz0, gz1, gd):
        b.quad("glass",
               bo + au * gu0 + az * gz0 + an * gd,
               bo + au * gu1 + az * gz0 + an * gd,
               bo + au * gu1 + az * gz1 + an * gd,
               bo + au * gu0 + az * gz1 + an * gd,
               uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])

    # Dark reveal jambs inside concrete opening
    b.bf("concrete_dark", u0 - 0.04, u0 + 0.04, z_floor, z_top, -0.34, 0.02, origin, axis_u, axis_n, skip_back=True)
    b.bf("concrete_dark", u1 - 0.04, u1 + 0.04, z_floor, z_top, -0.34, 0.02, origin, axis_u, axis_n, skip_back=True)
    b.bf("concrete_dark", u0, u1, z_top - 0.05, z_top + 0.04, -0.34, 0.02, origin, axis_u, axis_n, skip_back=True)

    if mode == "main_door":
        # Deeper commercial foyer recess + terrazzo steps
        b.bf("terrazzo", u0 - 0.16, u1 + 0.16, Z_GROUND, 0.14, -0.38, 0.68, origin, axis_u, axis_n, skip_back=True)
        b.bf("terrazzo", u0 - 0.28, u1 + 0.28, Z_GROUND, 0.07, 0.66, 1.02, origin, axis_u, axis_n, skip_back=True)
        zt = z_top - 0.72
        b.bf("alum_silver", u0 + 0.04, u1 - 0.04, zt - 0.045, zt + 0.045, -0.30, -0.18, origin, axis_u, axis_n, skip_back=True)
        b.bf("alum_silver", u0 + 0.04, u0 + 0.10, z_floor, z_top - 0.04, -0.30, -0.18, origin, axis_u, axis_n, skip_back=True)
        b.bf("alum_silver", u1 - 0.10, u1 - 0.04, z_floor, z_top - 0.04, -0.30, -0.18, origin, axis_u, axis_n, skip_back=True)
        # Double aluminum-framed glass doors + sidelights
        d0, d1 = u - 0.88, u + 0.88
        for dx in (d0, d1, u):
            b.bf("alum_silver", dx - 0.032, dx + 0.032, z_floor, zt, -0.29, -0.19, origin, axis_u, axis_n, skip_back=True)
        # Wide lower aluminum kickplates & horizontal push-bars
        b.bf("alum_bronze", d0 + 0.03, d1 - 0.03, z_floor + 0.02, z_floor + 0.36, -0.27, -0.21, origin, axis_u, axis_n, skip_back=True)
        b.bf("alum_silver", d0 + 0.08, u - 0.08, z_floor + 0.98, z_floor + 1.04, -0.20, -0.14, origin, axis_u, axis_n, skip_back=True)
        b.bf("alum_silver", u + 0.08, d1 - 0.08, z_floor + 0.98, z_floor + 1.04, -0.20, -0.14, origin, axis_u, axis_n, skip_back=True)
        glass_quad(u0 + 0.10, u1 - 0.10, zt + 0.04, z_top - 0.05, -0.24)
        glass_quad(u0 + 0.10, d0 - 0.03, z_floor + 0.36, zt - 0.04, -0.24)
        glass_quad(d1 + 0.03, u1 - 0.10, z_floor + 0.36, zt - 0.04, -0.24)
        glass_quad(d0 + 0.03, u - 0.03, z_floor + 0.36, zt - 0.04, -0.24)
        glass_quad(u + 0.03, d1 - 0.03, z_floor + 0.36, zt - 0.04, -0.24)
        # Building address plaque accent (blank bronze plate)
        b.bf("alum_bronze", u1 + 0.16, u1 + 0.34, 1.55, 1.85, 0.0, 0.03, origin, axis_u, axis_n, skip_back=True)
        return

    # External steel drum box (cajon cortina enrollable) above shuttered bays
    if mode in ("shutter_closed", "shutter_half"):
        b.bf("steel_dark", u0 + 0.02, u1 - 0.02, z_top - 0.42, z_top, -0.16, 0.18, origin, axis_u, axis_n, skip_back=True)
        # Side guide U-channels
        b.bf("steel_dark", u0 + 0.02, u0 + 0.08, z_floor, z_top - 0.38, -0.12, 0.04, origin, axis_u, axis_n, skip_back=True)
        b.bf("steel_dark", u1 - 0.08, u1 - 0.02, z_floor, z_top - 0.38, -0.12, 0.04, origin, axis_u, axis_n, skip_back=True)

    if mode == "shutter_closed":
        sh_top = z_top - 0.42
        b.quad("rolling_shutter",
               bo + au * (u0 + 0.07) + az * (z_floor + 0.02) + an * -0.055,
               bo + au * (u1 - 0.07) + az * (z_floor + 0.02) + an * -0.055,
               bo + au * (u1 - 0.07) + az * sh_top + an * -0.055,
               bo + au * (u0 + 0.07) + az * sh_top + an * -0.055,
               uvs=[(0, 0), (1.0, 0), (1.0, (sh_top - z_floor) / 2.2), (0, (sh_top - z_floor) / 2.2)])
        # Bottom heavy angle bar + padlock tabs
        b.bf("steel_dark", u0 + 0.06, u1 - 0.06, z_floor, z_floor + 0.11, -0.09, -0.01, origin, axis_u, axis_n, skip_back=True)
        for sgn in (-1, 1):
            lu = u + sgn * (w * 0.32)
            b.bf("alum_silver", lu - 0.04, lu + 0.04, z_floor + 0.02, z_floor + 0.14, -0.01, 0.03, origin, axis_u, axis_n, skip_back=True)
        return

    # Commercial vitrina bulkhead + display glass (open or partially shuttered)
    bh = z_floor + 0.64
    b.bf("terrazzo", u0 + 0.04, u1 - 0.04, z_floor, bh, -0.26, -0.08, origin, axis_u, axis_n, skip_back=True)
    b.bf("alum_silver", u0 + 0.04, u1 - 0.04, bh, bh + 0.05, -0.25, -0.06, origin, axis_u, axis_n, skip_back=True)
    g_top = z_top - 0.42 if mode == "shutter_half" else z_top - 0.05
    b.bf("alum_bronze", u0 + 0.04, u0 + 0.09, bh + 0.04, g_top, -0.24, -0.14, origin, axis_u, axis_n, skip_back=True)
    b.bf("alum_bronze", u1 - 0.09, u1 - 0.04, bh + 0.04, g_top, -0.24, -0.14, origin, axis_u, axis_n, skip_back=True)
    b.bf("alum_bronze", u - 0.025, u + 0.025, bh + 0.04, g_top, -0.23, -0.14, origin, axis_u, axis_n, skip_back=True)
    b.bf("alum_bronze", u0 + 0.04, u1 - 0.04, g_top - 0.05, g_top, -0.24, -0.14, origin, axis_u, axis_n, skip_back=True)
    if mode == "vitrina":
        # Transom bar aligned with main entrance door transom
        b.bf("alum_bronze", u0 + 0.04, u1 - 0.04, 3.17, 3.22, -0.23, -0.13, origin, axis_u, axis_n, skip_back=True)
    glass_quad(u0 + 0.09, u1 - 0.09, bh + 0.05, g_top - 0.05, -0.19)

    if mode == "shutter_half":
        drop_z = z_floor + (z_top - z_floor) * 0.48
        b.quad("rolling_shutter",
               bo + au * (u0 + 0.07) + az * drop_z + an * -0.05,
               bo + au * (u1 - 0.07) + az * drop_z + an * -0.05,
               bo + au * (u1 - 0.07) + az * (z_top - 0.42) + an * -0.05,
               bo + au * (u0 + 0.07) + az * (z_top - 0.42) + an * -0.05,
               uvs=[(0, 0), (1.0, 0), (1.0, (z_top - 0.42 - drop_z) / 2.2), (0, (z_top - 0.42 - drop_z) / 2.2)])
        b.bf("steel_dark", u0 + 0.06, u1 - 0.06, drop_z - 0.06, drop_z + 0.03, -0.08, 0.01, origin, axis_u, axis_n, skip_back=True)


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


def build_teologia_1980():
    gen_textures()
    mats = kit.make_preview_mats(MAT_SPECS, TEX_OUT)
    b = kit.OptBuilder(mats, uv_scales=UV_SCALES)

    # Solid inner dark shell & floor slabs (prevents seeing empty sky behind recessed openings)
    b.box("terrazzo", (0, 0, 0.08), (W - 0.08, D - 0.08, 0.16))
    b.box("concrete_dark", (0, 0, Z_F1_TOP * 0.5), (W - 0.72, D - 0.72, Z_F1_TOP - 0.04))
    b.box("concrete_dark", (0, 0, Z_F1_TOP - 0.14), (W - 0.04, D - 0.04, 0.28))
    b.box("concrete_dark", (0, 0, (Z_F1_TOP + Z_F2_TOP) * 0.5), (W - 0.72, D - 0.72, Z_F2_TOP - Z_F1_TOP - 0.04))
    b.box("concrete_dark", (0, 0, Z_F2_TOP - 0.12), (W - 0.04, D - 0.04, 0.24))

    # --- FRONT (-Y -> Unity +Z): 7 bays commercial arcade + upper balcony & quiebravistas ---
    fo = (0, -HD, 0)
    fau, fan = (1, 0, 0), (0, -1, 0)
    pier_edges = [-HW] + [(BAY_XS[i] + BAY_XS[i + 1]) * 0.5 for i in range(BAY_N_LONG - 1)] + [HW]
    front_modes = ["shutter_closed", "shutter_half", "vitrina", "main_door", "vitrina", "shutter_half", "shutter_closed"]
    front_up_holes = []
    for i, cx in enumerate(BAY_XS):
        bw = BAY_W_LONG - 0.50
        front_up_holes.append(dict(u0=cx - bw * 0.5, u1=cx + bw * 0.5, z0=Z_F1_TOP + 1.06, z1=Z_F2_TOP - 0.74))
    wall_band(b, fo, fau, fan, HW, "stucco", Z_F1_TOP, Z_F2_TOP, -WALL_T, 0.0, front_up_holes)

    # Ground floor solid piers separating the 7 bays
    for i, px in enumerate(pier_edges):
        pw = 0.62 if i in (0, len(pier_edges) - 1) else 0.48
        x0 = max(-HW, px - pw * 0.5)
        x1 = min(HW, px + pw * 0.5)
        b.bf("terrazzo", x0 - 0.03, x1 + 0.03, Z_GROUND, Z_PLINTH, -WALL_T, 0.12, fo, fau, fan, skip_back=True)
        b.bf("concrete", x0, x1, Z_PLINTH, Z_F1_TOP - 0.20, -WALL_T, 0.08, fo, fau, fan, skip_back=True)
        if i in (0, 1, 6, 7):
            b.bf("concrete", x0, x1, Z_F1_TOP, Z_F2_TOP, -0.02, 0.22, fo, fau, fan, skip_back=True)

    for i, cx in enumerate(BAY_XS):
        bw = BAY_W_LONG - 0.50
        z_f = 0.14 if front_modes[i] == "main_door" else 0.04
        add_storefront_bay(b, fo, fau, fan, cx, bw, z_f, Z_F1_TOP - 0.42, mode=front_modes[i])
        b.bf("concrete_dark", cx - bw * 0.5 - 0.04, cx + bw * 0.5 + 0.04, Z_F1_TOP - 0.42, Z_F1_TOP - 0.18, -0.20, 0.08, fo, fau, fan, skip_back=True)

    # Cantilevered deep commercial *marquesina* awning + vintage blank 80s fascia sign band!
    marq_proj = 1.48
    b.bf("concrete_dark", -HW - 0.08, HW + 0.08, Z_F1_TOP - 0.34, Z_F1_TOP + 0.02, 0.0, marq_proj, fo, fau, fan, skip_back=True)
    b.bf("fascia_navy", -HW - 0.10, HW + 0.10, Z_F1_TOP - 0.34, Z_F1_TOP + 0.12, marq_proj - 0.02, marq_proj + 0.06, fo, fau, fan, skip_back=True)
    b.bf("fascia_stripe", -HW - 0.11, HW + 0.11, Z_F1_TOP - 0.22, Z_F1_TOP - 0.12, marq_proj + 0.05, marq_proj + 0.085, fo, fau, fan, skip_back=True)
    b.bf("flashing", -HW - 0.12, HW + 0.12, Z_F1_TOP + 0.12, Z_F1_TOP + 0.165, marq_proj - 0.04, marq_proj + 0.09, fo, fau, fan, skip_back=True)
    for cx in BAY_XS:
        b.bf("lantern_glow", cx - 0.65, cx + 0.65, Z_F1_TOP - 0.365, Z_F1_TOP - 0.335, marq_proj * 0.48 - 0.10, marq_proj * 0.48 + 0.10, fo, fau, fan)

    # Second floor front: glazed teal-grey 80s ceramic tile spandrel apron + continuous strip window + straight balcony!
    bal_x0 = pier_edges[1]
    bal_x1 = pier_edges[6]
    b.bf("tile_teal", -HW + 0.25, HW - 0.25, Z_F1_TOP + 0.02, Z_F1_TOP + 1.04, -0.02, 0.05, fo, fau, fan, skip_back=True)
    b.bf("concrete_dark", -HW + 0.20, HW - 0.20, Z_F2_TOP - 0.72, Z_F2_TOP, -0.02, 0.08, fo, fau, fan, skip_back=True)
    for i, cx in enumerate(BAY_XS):
        bw = BAY_W_LONG - 0.50
        add_strip_window(b, fo, fau, fan, cx - bw * 0.5, cx + bw * 0.5, Z_F1_TOP + 1.06, Z_F2_TOP - 0.74, mullions=3)
    # Straight cantilevered concrete balcony slab + solid low parapet + tubular steel rail!
    b.bf("concrete", bal_x0 - 0.10, bal_x1 + 0.10, Z_F1_TOP + 0.02, Z_F1_TOP + 0.20, 0.0, 1.24, fo, fau, fan, skip_back=True)
    b.bf("concrete_dark", bal_x0 - 0.10, bal_x1 + 0.10, Z_F1_TOP + 0.20, Z_F1_TOP + 0.88, 1.08, 1.24, fo, fau, fan, skip_back=True)
    b.bf("flashing", bal_x0 - 0.12, bal_x1 + 0.12, Z_F1_TOP + 0.88, Z_F1_TOP + 0.92, 1.05, 1.27, fo, fau, fan, skip_back=True)
    for sx in (bal_x0 - 0.10, bal_x1 - 0.06):
        b.bf("concrete_dark", sx, sx + 0.16, Z_F1_TOP + 0.20, Z_F1_TOP + 0.88, 0.0, 1.22, fo, fau, fan, skip_back=True)
    b.bf("steel_dark", bal_x0 - 0.06, bal_x1 + 0.06, Z_F1_TOP + 1.12, Z_F1_TOP + 1.16, 1.13, 1.19, fo, fau, fan)
    for i in range(11):
        px = bal_x0 + i * ((bal_x1 - bal_x0) / 10.0)
        b.bf("steel_dark", px - 0.022, px + 0.022, Z_F1_TOP + 0.90, Z_F1_TOP + 1.14, 1.14, 1.18, fo, fau, fan, skip_back=True)

    # Vertical precast concrete *quiebravistas* (sun fins) on the flanking bays (0 and 6)
    for bi in (0, 6):
        cx = BAY_XS[bi]
        for fi in (-0.92, -0.30, 0.30, 0.92):
            fu = cx + fi
            b.bf("concrete", fu - 0.045, fu + 0.045, Z_F1_TOP + 0.18, Z_F2_TOP - 0.12, 0.02, 0.56, fo, fau, fan, skip_back=True)

    # --- REAR (+Y -> Unity -Z): Office / utility facade with strip windows, loading door & AC units ---
    ro = (0, HD, 0)
    rau, ran = (-1, 0, 0), (0, 1, 0)
    rear_holes = []
    for i, cx in enumerate(BAY_XS):
        ru = -cx
        bw = BAY_W_LONG - 0.65
        if i == 1:
            rear_holes.append(dict(u0=ru - bw * 0.5, u1=ru + bw * 0.5, z0=0.08, z1=3.45))
        elif i != 3:
            rear_holes.append(dict(u0=ru - bw * 0.5, u1=ru + bw * 0.5, z0=1.48, z1=3.28))
        rear_holes.append(dict(u0=ru - bw * 0.5, u1=ru + bw * 0.5, z0=Z_F1_TOP + 1.06, z1=Z_F2_TOP - 0.72))
    wall_band(b, ro, rau, ran, HW, "terrazzo", Z_GROUND, Z_PLINTH, -WALL_T, 0.08, rear_holes)
    wall_band(b, ro, rau, ran, HW, "stucco", Z_PLINTH, Z_F1_TOP - 0.12, -WALL_T, 0.0, rear_holes)
    b.bf("concrete_dark", -HW - 0.04, HW + 0.04, Z_F1_TOP - 0.16, Z_F1_TOP + 0.16, -0.04, 0.14, ro, rau, ran, skip_back=True)
    wall_band(b, ro, rau, ran, HW, "stucco", Z_F1_TOP + 0.16, Z_F2_TOP - 0.50, -WALL_T, 0.0, rear_holes)
    b.bf("concrete_dark", -HW, HW, Z_F2_TOP - 0.50, Z_F2_TOP, -WALL_T, 0.08, ro, rau, ran, skip_back=True)
    for i, px in enumerate(pier_edges):
        pw = 0.56 if i in (0, len(pier_edges) - 1) else 0.38
        b.bf("concrete", max(-HW, px - pw * 0.5), min(HW, px + pw * 0.5), Z_PLINTH, Z_F2_TOP, -0.02, 0.12, ro, rau, ran, skip_back=True)
    for i, cx in enumerate(BAY_XS):
        ru = -cx
        bw = BAY_W_LONG - 0.65
        if i == 3:
            b.bf("terrazzo", ru - 1.15, ru + 1.15, Z_GROUND, 0.14, 0.0, 0.72, ro, rau, ran, skip_back=True)
            b.bf("steel_dark", ru - 0.86, ru + 0.86, 0.14, 2.75, -0.18, 0.02, ro, rau, ran, skip_back=True)
            b.bf("alum_silver", ru - 0.02, ru + 0.02, 0.16, 2.70, -0.01, 0.04, ro, rau, ran, skip_back=True)
            b.bf("steel_dark", ru - 1.25, ru + 1.25, 2.95, 3.05, 0.0, 1.05, ro, rau, ran, skip_back=True)
            b.sloped_quad("zinc_roof",
                          Vector(ro) + Vector(rau) * (ru - 1.25) + Vector((0, 0, 3.04)) + Vector(ran) * 1.06,
                          Vector(ro) + Vector(rau) * (ru + 1.25) + Vector((0, 0, 3.04)) + Vector(ran) * 1.06,
                          Vector(ro) + Vector(rau) * (ru + 1.25) + Vector((0, 0, 3.22)),
                          Vector(ro) + Vector(rau) * (ru - 1.25) + Vector((0, 0, 3.22)),
                          u_dir=rau)
        elif i == 1:
            add_storefront_bay(b, ro, rau, ran, ru, bw, 0.08, 3.45, mode="shutter_closed")
        else:
            add_strip_window(b, ro, rau, ran, ru - bw * 0.5, ru + bw * 0.5, 1.48, 3.28, mullions=2)
        b.bf("tile_teal", ru - bw * 0.5, ru + bw * 0.5, Z_F1_TOP + 0.18, Z_F1_TOP + 1.04, -0.02, 0.04, ro, rau, ran, skip_back=True)
        add_strip_window(b, ro, rau, ran, ru - bw * 0.5, ru + bw * 0.5, Z_F1_TOP + 1.06, Z_F2_TOP - 0.72, mullions=3)
        if i in (0, 5):
            add_ac_unit(b, ro, rau, ran, ru, Z_F1_TOP + 0.25, d_wall=0.04)

    # --- SIDES (-X and +X): 3 bays with concrete framing, teal spandrels, strip windows & AC unit ---
    for (sgn, orig, au, an) in [(-1, (-HW, 0, 0), (0, -1, 0), (-1, 0, 0)), (1, (HW, 0, 0), (0, 1, 0), (1, 0, 0))]:
        side_holes = []
        for j, y in enumerate(BAY_YS):
            su = -y if sgn < 0 else y
            bw = BAY_W_SHORT - 0.72
            if j == 1:
                side_holes.append(dict(u0=su - bw * 0.5, u1=su + bw * 0.5, z0=0.04, z1=3.65))
            else:
                side_holes.append(dict(u0=su - bw * 0.5, u1=su + bw * 0.5, z0=1.38, z1=3.35))
            side_holes.append(dict(u0=su - bw * 0.5, u1=su + bw * 0.5, z0=Z_F1_TOP + 1.06, z1=Z_F2_TOP - 0.72))
        wall_band(b, orig, au, an, HD, "terrazzo", Z_GROUND, Z_PLINTH, -WALL_T, 0.08, side_holes)
        wall_band(b, orig, au, an, HD, "stucco", Z_PLINTH, Z_F1_TOP - 0.12, -WALL_T, 0.0, side_holes)
        b.bf("concrete_dark", -HD - 0.04, HD + 0.04, Z_F1_TOP - 0.16, Z_F1_TOP + 0.16, -0.04, 0.14, orig, au, an, skip_back=True)
        wall_band(b, orig, au, an, HD, "stucco", Z_F1_TOP + 0.16, Z_F2_TOP - 0.50, -WALL_T, 0.0, side_holes)
        b.bf("concrete_dark", -HD, HD, Z_F2_TOP - 0.50, Z_F2_TOP, -WALL_T, 0.08, orig, au, an, skip_back=True)
        for py in (-HD + 0.28, -BAY_W_SHORT * 0.5, BAY_W_SHORT * 0.5, HD - 0.28):
            b.bf("concrete", py - 0.22, py + 0.22, Z_PLINTH, Z_F2_TOP, -0.02, 0.12, orig, au, an, skip_back=True)
        for j, y in enumerate(BAY_YS):
            su = -y if sgn < 0 else y
            bw = BAY_W_SHORT - 0.72
            if j == 1:
                add_storefront_bay(b, orig, au, an, su, bw, 0.04, 3.65, mode="shutter_half")
            else:
                add_strip_window(b, orig, au, an, su - bw * 0.5, su + bw * 0.5, 1.38, 3.35, mullions=2)
            b.bf("tile_teal", su - bw * 0.5, su + bw * 0.5, Z_F1_TOP + 0.18, Z_F1_TOP + 1.04, -0.02, 0.04, orig, au, an, skip_back=True)
            add_strip_window(b, orig, au, an, su - bw * 0.5, su + bw * 0.5, Z_F1_TOP + 1.06, Z_F2_TOP - 0.72, mullions=3)
        add_ac_unit(b, orig, au, an, BAY_YS[0] * (-1 if sgn < 0 else 1), Z_F1_TOP + 0.25, d_wall=0.04)

    # --- STEPPED FLAT PARAPET ROOF WITH ZINC COPING + PENTHOUSE + WATER TANK + ANTENNA ---
    # Flat tar/concrete roof deck recessed inside parapet
    b.box("concrete_dark", (0, 0, Z_F2_TOP - 0.05), (W - 0.20, D - 0.20, 0.22))
    par_t = 0.34
    # Perimeter parapet walls (top = Z_PARAPET = 8.70 m)
    b.box("concrete", (0, -HD + par_t * 0.5, (Z_F2_TOP + Z_PARAPET) * 0.5), (W + 0.08, par_t, Z_PARAPET - Z_F2_TOP))
    b.box("concrete", (0, HD - par_t * 0.5, (Z_F2_TOP + Z_PARAPET) * 0.5), (W + 0.08, par_t, Z_PARAPET - Z_F2_TOP))
    b.box("concrete", (-HW + par_t * 0.5, 0, (Z_F2_TOP + Z_PARAPET) * 0.5), (par_t, D + 0.08, Z_PARAPET - Z_F2_TOP))
    b.box("concrete", (HW - par_t * 0.5, 0, (Z_F2_TOP + Z_PARAPET) * 0.5), (par_t, D + 0.08, Z_PARAPET - Z_F2_TOP))
    # Subtle stepped central parapet accent crowning the front facade!
    b.box("concrete", (0, -HD + par_t * 0.5, Z_PARAPET + 0.20), (11.2, par_t + 0.08, 0.40))
    b.box("fascia_navy", (0, -HD - 0.04, Z_PARAPET - 0.14), (11.2, 0.08, 0.52))
    b.box("fascia_stripe", (0, -HD - 0.07, Z_PARAPET - 0.02), (10.8, 0.06, 0.10))
    # Zinc coping flashing cap with mild rust around entire parapet
    for (c, s) in [
        ((0, -HD + par_t * 0.5, Z_PARAPET + 0.04), (W + 0.22, par_t + 0.12, 0.08)),
        ((0, HD - par_t * 0.5, Z_PARAPET + 0.04), (W + 0.22, par_t + 0.12, 0.08)),
        ((-HW + par_t * 0.5, 0, Z_PARAPET + 0.04), (par_t + 0.12, D + 0.22, 0.08)),
        ((HW - par_t * 0.5, 0, Z_PARAPET + 0.04), (par_t + 0.12, D + 0.22, 0.08)),
        ((0, -HD + par_t * 0.5, Z_PARAPET + 0.44), (11.36, par_t + 0.20, 0.08)),
    ]:
        b.box("flashing", c, s)

    # Setback rooftop elevator/stair penthouse (*sala de maquinas*, asymmetric right-rear)
    ph_x, ph_y = 4.6, 1.35
    ph_w, ph_d, ph_h = 5.4, 4.2, 2.35
    b.box("stucco", (ph_x, ph_y, Z_F2_TOP + ph_h * 0.5), (ph_w, ph_d, ph_h))
    b.box("concrete_dark", (ph_x, ph_y, Z_F2_TOP + ph_h + 0.10), (ph_w + 0.42, ph_d + 0.42, 0.20))
    b.box("flashing", (ph_x, ph_y, Z_F2_TOP + ph_h + 0.22), (ph_w + 0.48, ph_d + 0.48, 0.05))
    # Louvered machine-room steel vent grilles on front & rear
    for li in range(5):
        lz = Z_F2_TOP + 1.0 + li * 0.14
        b.box("steel_dark", (ph_x - 0.85, ph_y - ph_d * 0.5 - 0.04, lz), (1.85, 0.09, 0.06))
        b.box("steel_dark", (ph_x + 0.45, ph_y + ph_d * 0.5 + 0.04, lz), (2.10, 0.09, 0.06))
    # Rooftop access steel door
    b.box("steel_dark", (ph_x + 1.45, ph_y - ph_d * 0.5 - 0.03, Z_F2_TOP + 1.05), (0.92, 0.07, 2.05))

    # Rooftop galvanized water tank (*estanque elevado*) on angle-steel cradle (left-rear)
    tx, ty = -6.4, 1.8
    for sx in (-0.72, 0.72):
        for sy in (-0.72, 0.72):
            b.cyl("steel_dark", (tx + sx, ty + sy, Z_F2_TOP + 0.05), (tx + sx, ty + sy, Z_F2_TOP + 1.28), 0.055, segs=4)
    b.box("steel_dark", (tx, ty, Z_F2_TOP + 1.28), (1.65, 1.65, 0.10))
    b.cyl("flashing", (tx, ty, Z_F2_TOP + 1.33), (tx, ty, Z_F2_TOP + 2.85), 0.92, 0.92, segs=12, cap=True)
    for hz in (Z_F2_TOP + 1.62, Z_F2_TOP + 2.08, Z_F2_TOP + 2.54):
        b.cyl("steel_dark", (tx, ty, hz), (tx, ty, hz + 0.05), 0.945, 0.945, segs=12)
    b.cyl("zinc_roof", (tx, ty, Z_F2_TOP + 2.85), (tx, ty, Z_F2_TOP + 3.12), 0.98, 0.12, segs=12, cap=True)

    # Slim 80s TV/radio antenna mast anchored beside penthouse
    ax, ay = ph_x + ph_w * 0.5 - 0.45, ph_y + ph_d * 0.5 - 0.45
    b.cyl("steel_dark", (ax, ay, Z_F2_TOP + ph_h + 0.20), (ax, ay, Z_F2_TOP + ph_h + 2.95), 0.035, 0.022, segs=6)
    for cz in (Z_F2_TOP + ph_h + 2.15, Z_F2_TOP + ph_h + 2.55, Z_F2_TOP + ph_h + 2.88):
        cl = 1.15 - (cz - (Z_F2_TOP + ph_h + 2.15)) * 0.55
        b.box("alum_silver", (ax, ay, cz), (cl, 0.025, 0.025))

    # Corner galvanized rainwater downspouts
    for sx in (-1, 1):
        for sy in (-1, 1):
            dx, dy = sx * (HW + 0.07), sy * (HD + 0.07)
            b.cyl("flashing", (dx, dy, Z_GROUND + 0.06), (dx, dy, Z_F2_TOP + 0.10), 0.055, segs=6)
            for sz in (1.6, 4.4, 7.2):
                b.box("steel_dark", (dx, dy, sz), (0.14, 0.14, 0.05))

    # Clean scene without factory reset (preserves MCP addon!)
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    mesh = kit.finalize_and_export(
        b, MAT_SPECS, BUILDING_ID, EPOCH_KEY, W, H, D,
        "teologia_1980_comercial.blend",
        open_mat_keys=("glass", "rolling_shutter", "zinc_roof")
    )
    obj = bpy.data.objects.new("Teologia_1980_Preview", mesh)
    bpy.context.scene.collection.objects.link(obj)

    cam = kit.setup_coquimbo_render((-17.5, -26.5, 4.8), (0.0, 0.0, 4.6), lens=35, samples=32)
    bpy.context.scene.render.resolution_x = 1280
    bpy.context.scene.render.resolution_y = 720
    bpy.context.scene.render.filepath = os.path.join(PREVIEW_DIR, "teologia_1980_hero.png")
    bpy.ops.render.render(write_still=True)

    cam.location = Vector((19.0, 24.5, 5.8))
    cam.rotation_euler = (Vector((0.0, 0.0, 4.5)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.render.resolution_x = 960
    bpy.context.scene.render.resolution_y = 600
    bpy.context.scene.render.filepath = os.path.join(PREVIEW_DIR, "teologia_1980_trasera.png")
    bpy.ops.render.render(write_still=True)

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(PREVIEW_DIR, "teologia_1980_comercial.blend"))
    print("TEOLOGIA_1980_DONE")


if __name__ == "__main__":
    build_teologia_1980()
