"""
AncoRA - Ciencias Basicas 1980: Instituto / Liceo Tecnico Costero (Racionalismo Chileno)
Replaces Rv_Building_3.obj with an original 1980 concrete-and-ladrillo-princesa institutional building
on the exact same grid & footprint as Ciencias Basicas 1950 (frente = -Y Blender -> +Z Unity):
  W = 20.7 m, D = 11.5 m, H = 7.8 m (CienciasBasicas 19.9x7.4x10.7 + 0.4 m margin each side).
Architecture:
  - Distinct modernist concrete structural grid (deep columns + floor beams) with coastal rain streaks
  - Chilean 1980 *ladrillo princesa* terracotta brick infill panels under continuous classroom strip windows
  - Prominent full-width vertical concrete *quiebravistas* (sun-breaker fins) on upper level
  - Bold asymmetrical cantilevered concrete entry portico on twin inclined/tapered concrete piers
  - Dedicated concrete *celosia* breeze-block stair tower projecting slightly on the front-left corner
  - Flat roof with zinc-capped concrete parapet, central clerestory skylight monitor (different from Teologia!)
    and galvanized roof vent/exhaust chimney.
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

BUILDING_ID = "CienciasBasicas"
EPOCH_KEY = "1980"
TEX_OUT = os.path.join(kit.REPO, f"Assets/AncoRA/Paseo/_Materiales/Edificios/{BUILDING_ID}/{EPOCH_KEY}/Texturas")
os.makedirs(TEX_OUT, exist_ok=True)

W, D, H = 20.7, 11.5, 7.8
HW, HD = W * 0.5, D * 0.5
WALL_T = 0.28
Z_GROUND = 0.0
Z_PLINTH = 0.55
Z_F1_TOP = 3.92
Z_F2_TOP = 7.28
Z_PARAPET = 7.80

# Same 6-bay long grid & 3-bay short grid as Ciencias Basicas 1950
BAY_N_LONG = 6
BAY_W_LONG = (W - 1.70) / BAY_N_LONG   # 3.1667 m
BAY_XS = [(i - 2.5) * BAY_W_LONG for i in range(BAY_N_LONG)]

BAY_N_SHORT = 3
BAY_W_SHORT = (D - 1.70) / BAY_N_SHORT # 3.2667 m
BAY_YS = [(i - 1.0) * BAY_W_SHORT for i in range(BAY_N_SHORT)]

MAT_SPECS = {
    "concrete":       dict(name="Concrete_Inst80",   color=[1, 1, 1, 1],           albedo="concrete_inst_albedo.png",  normal="concrete_inst_normal.png",  metallic=0.0,  roughness=0.88, normalScale=1.20, isGlass=False, emissive=[0, 0, 0]),
    "concrete_light": dict(name="Concrete_Fins80",   color=[1, 1, 1, 1],           albedo="concrete_fins_albedo.png",  normal="concrete_fins_normal.png",  metallic=0.0,  roughness=0.84, normalScale=0.95, isGlass=False, emissive=[0, 0, 0]),
    "brick_princesa": dict(name="Brick_Princesa80",  color=[1, 1, 1, 1],           albedo="brick_princesa_albedo.png", normal="brick_princesa_normal.png", metallic=0.0,  roughness=0.86, normalScale=1.25, isGlass=False, emissive=[0, 0, 0]),
    "terrazzo":       dict(name="Terrazzo_Plinth",   color=[1, 1, 1, 1],           albedo="terrazzo_cb_albedo.png",    normal="terrazzo_cb_normal.png",    metallic=0.0,  roughness=0.68, normalScale=1.05, isGlass=False, emissive=[0, 0, 0]),
    "zinc_roof":      dict(name="Zinc_Roof_CB80",    color=[1, 1, 1, 1],           albedo="zinc_cb80_albedo.png",      normal="zinc_cb80_normal.png",      metallic=0.66, roughness=0.48, normalScale=1.25, isGlass=False, emissive=[0, 0, 0]),
    "alum_dark":      dict(name="Steel_AnodDark",    color=[0.22, 0.23, 0.25, 1],  albedo="",                          normal="",                          metallic=0.55, roughness=0.44, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "alum_bronze":    dict(name="Alum_Bronze80",     color=[0.34, 0.28, 0.22, 1],  albedo="",                          normal="",                          metallic=0.55, roughness=0.38, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "flashing":       dict(name="Zinc_OxideFlash",   color=[0.54, 0.48, 0.44, 1],  albedo="",                          normal="",                          metallic=0.42, roughness=0.52, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "wood_door":      dict(name="Door_Teak80",       color=[1, 1, 1, 1],           albedo="wood_teak80_albedo.png",    normal="wood_teak80_normal.png",    metallic=0.0,  roughness=0.45, normalScale=0.85, isGlass=False, emissive=[0, 0, 0]),
    "glass":          dict(name="Glass_Inst80",      color=[0.08, 0.16, 0.19, 1],  albedo="",                          normal="",                          metallic=0.20, roughness=0.05, normalScale=1.0,  isGlass=True,  emissive=[0, 0, 0]),
    "celosia_back":   dict(name="Celosia_Shadow",    color=[0.18, 0.19, 0.20, 1],  albedo="",                          normal="",                          metallic=0.0,  roughness=0.95, normalScale=1.0,  isGlass=False, emissive=[0, 0, 0]),
    "lantern_glow":   dict(name="Entry_Light",       color=[1.0, 0.92, 0.76, 1],   albedo="",                          normal="",                          metallic=0.0,  roughness=0.20, normalScale=1.0,  isGlass=False, emissive=[1.2, 1.0, 0.74]),
}

UV_SCALES = {"concrete": 0.40, "concrete_light": 0.42, "brick_princesa": 0.95, "terrazzo": 0.65, "zinc_roof": 0.80, "wood_door": 0.85}


def gen_textures():
    kit.tex_exposed_concrete(TEX_OUT, "concrete_inst", (0.165, 0.162, 0.152), (0.265, 0.258, 0.244),
                             panels_x=2, panels_y=2, streak_strength=0.32, seed=1901)
    kit.tex_exposed_concrete(TEX_OUT, "concrete_fins", (0.275, 0.265, 0.246), (0.395, 0.382, 0.355),
                             panels_x=2, panels_y=1, streak_strength=0.22, seed=1905)
    kit.tex_ladrillo_princesa(TEX_OUT, "brick_princesa", (0.185, 0.056, 0.028), (0.315, 0.105, 0.052),
                              mortar_c=(0.24, 0.228, 0.205), rows=14, cols=5, seed=1911)
    kit.tex_terrazzo_plinth(TEX_OUT, "terrazzo_cb", (0.072, 0.076, 0.074), (0.145, 0.148, 0.142),
                            rows=4, cols=2, seed=1921)
    kit.tex_zinc_weathered(TEX_OUT, "zinc_cb80", (0.145, 0.155, 0.165), (0.255, 0.268, 0.278),
                           rust_col=(0.22, 0.088, 0.036), rust_thresh=0.60, waves=14.0, vertical=True, seed=1931)
    kit.k50.tex_wood(TEX_OUT, "wood_teak80", (0.062, 0.028, 0.012), (0.155, 0.076, 0.032), horizontal=False, seed=1941)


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


def add_classroom_window(b, origin, axis_u, axis_n, u0, u1, z0, z1, mullions=4):
    """High-sill institutional anodized steel ribbon window with transom hopper bars."""
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    bo = Vector(origin)
    b.bf("concrete_light", u0 - 0.06, u1 + 0.06, z0 - 0.10, z0 + 0.02, -0.22, 0.14, origin, axis_u, axis_n, skip_back=True)
    fw = 0.045
    b.bf("alum_dark", u0, u1, z0, z0 + fw, -0.20, -0.07, origin, axis_u, axis_n, skip_back=True)
    b.bf("alum_dark", u0, u1, z1 - fw, z1, -0.20, -0.07, origin, axis_u, axis_n, skip_back=True)
    b.bf("alum_dark", u0, u0 + fw, z0, z1, -0.20, -0.07, origin, axis_u, axis_n, skip_back=True)
    b.bf("alum_dark", u1 - fw, u1, z0, z1, -0.20, -0.07, origin, axis_u, axis_n, skip_back=True)
    b.quad("glass",
           bo + au * (u0 + fw) + az * (z0 + fw) + an * -0.145,
           bo + au * (u1 - fw) + az * (z0 + fw) + an * -0.145,
           bo + au * (u1 - fw) + az * (z1 - fw) + an * -0.145,
           bo + au * (u0 + fw) + az * (z1 - fw) + an * -0.145,
           uvs=[(0, 0), (max(1.0, (u1 - u0) / 1.4), 0), (max(1.0, (u1 - u0) / 1.4), 1), (0, 1)])
    # Horizontal ventilator bar
    zt = z0 + (z1 - z0) * 0.68
    b.bf("alum_dark", u0 + fw, u1 - fw, zt - 0.022, zt + 0.022, -0.175, -0.095, origin, axis_u, axis_n, skip_back=True)
    for i in range(1, mullions):
        mu = u0 + i * ((u1 - u0) / mullions)
        b.bf("alum_dark", mu - 0.024, mu + 0.024, z0 + fw, z1 - fw, -0.175, -0.088, origin, axis_u, axis_n, skip_back=True)


def add_celosia_panel(b, origin, axis_u, axis_n, u0, u1, z0, z1, d_front=0.56, cols=5, rows=12):
    """Real 3D perforated concrete breeze-block screen (celosia) sitting proud of tower face with dark recessed backing."""
    b.bf("celosia_back", u0, u1, z0, z1, d_front - 0.02, d_front + 0.02, origin, axis_u, axis_n, skip_back=True)
    # Outer concrete screen frame (non-overlapping corners to avoid Z-fighting)
    b.bf("concrete_light", u0 - 0.09, u1 + 0.09, z0 - 0.09, z0 + 0.06, d_front - 0.02, d_front + 0.17, origin, axis_u, axis_n, skip_back=True)
    b.bf("concrete_light", u0 - 0.09, u1 + 0.09, z1 - 0.06, z1 + 0.09, d_front - 0.02, d_front + 0.17, origin, axis_u, axis_n, skip_back=True)
    b.bf("concrete_light", u0 - 0.09, u0 + 0.06, z0 + 0.06, z1 - 0.06, d_front - 0.02, d_front + 0.17, origin, axis_u, axis_n, skip_back=True)
    b.bf("concrete_light", u1 - 0.06, u1 + 0.09, z0 + 0.06, z1 - 0.06, d_front - 0.02, d_front + 0.17, origin, axis_u, axis_n, skip_back=True)
    # Vertical and horizontal 3D lattice bars
    for i in range(1, cols):
        lu = u0 + i * ((u1 - u0) / cols)
        b.bf("concrete_light", lu - 0.036, lu + 0.036, z0 + 0.06, z1 - 0.06, d_front + 0.02, d_front + 0.16, origin, axis_u, axis_n, skip_back=True)
    for j in range(1, rows):
        lz = z0 + j * ((z1 - z0) / rows)
        b.bf("concrete_light", u0 + 0.06, u1 - 0.06, lz - 0.034, lz + 0.034, d_front + 0.02, d_front + 0.145, origin, axis_u, axis_n, skip_back=True)


def build_cb_1980():
    gen_textures()
    mats = kit.make_preview_mats(MAT_SPECS, TEX_OUT)
    b = kit.OptBuilder(mats, uv_scales=UV_SCALES)

    # Solid inner dark shell & floor slabs (concrete inner shell reads cleanly during _Reveal cutaway!)
    b.box("terrazzo", (0, 0, 0.08), (W - 0.08, D - 0.08, 0.16))
    b.box("concrete", (0, 0, Z_F1_TOP * 0.5), (W - 0.72, D - 0.72, Z_F1_TOP - 0.04))
    b.box("concrete", (0, 0, Z_F1_TOP - 0.14), (W - 0.04, D - 0.04, 0.28))
    b.box("concrete", (0, 0, (Z_F1_TOP + Z_F2_TOP) * 0.5), (W - 0.72, D - 0.72, Z_F2_TOP - Z_F1_TOP - 0.04))
    b.box("concrete", (0, 0, Z_F2_TOP - 0.12), (W - 0.04, D - 0.04, 0.24))

    # --- FRONT (-Y -> Unity +Z): 6 bays; bay 0 has 3D celosia stair tower; bays 2-3 cantilevered entrance portico ---
    fo = (0, -HD, 0)
    fau, fan = (1, 0, 0), (0, -1, 0)
    pier_edges = [-HW] + [(BAY_XS[i] + BAY_XS[i + 1]) * 0.5 for i in range(BAY_N_LONG - 1)] + [HW]

    front_holes = []
    # Main entrance opening spanning center
    front_holes.append(dict(u0=-1.60, u1=1.60, z0=0.26, z1=3.22))
    for i, cx in enumerate(BAY_XS):
        bw = BAY_W_LONG - 0.52
        if i in (1, 4, 5):
            front_holes.append(dict(u0=cx - bw * 0.5, u1=cx + bw * 0.5, z0=1.35, z1=3.32))
        if i != 0:
            front_holes.append(dict(u0=cx - bw * 0.5, u1=cx + bw * 0.5, z0=Z_F1_TOP + 1.15, z1=Z_F2_TOP - 0.54))
    wall_band(b, fo, fau, fan, HW, "terrazzo", Z_GROUND, Z_PLINTH, -WALL_T, 0.08, front_holes)
    wall_band(b, fo, fau, fan, HW, "brick_princesa", Z_PLINTH, Z_F1_TOP - 0.20, -WALL_T, 0.0, front_holes)
    b.bf("concrete", -HW - 0.08, HW + 0.08, Z_F1_TOP - 0.24, Z_F1_TOP + 0.14, -0.04, 0.24, fo, fau, fan, skip_back=True)
    wall_band(b, fo, fau, fan, HW, "brick_princesa", Z_F1_TOP + 0.14, Z_F2_TOP - 0.44, -WALL_T, 0.0, front_holes)
    b.bf("concrete", -HW - 0.06, HW + 0.06, Z_F2_TOP - 0.46, Z_F2_TOP, -WALL_T, 0.24, fo, fau, fan, skip_back=True)

    # Structural exposed concrete frame columns across front (skip ground-floor center pier so entrance is open!)
    for i, px in enumerate(pier_edges):
        pw = 0.54 if i in (0, len(pier_edges) - 1) else 0.40
        x0, x1 = max(-HW, px - pw * 0.5), min(HW, px + pw * 0.5)
        z_bot = Z_F1_TOP if i == 3 else Z_GROUND
        b.bf("concrete", x0, x1, z_bot, Z_F2_TOP, -0.02, 0.22, fo, fau, fan, skip_back=True)

    # Stair tower core projecting slightly in front of bay 0 with real 3D concrete *celosia*!
    tx0, tx1 = pier_edges[0] + 0.20, pier_edges[1] - 0.05
    b.bf("concrete", tx0 - 0.16, tx1 + 0.16, Z_GROUND, Z_PARAPET + 0.65, 0.0, 0.56, fo, fau, fan, skip_back=True)
    b.bf("flashing", tx0 - 0.20, tx1 + 0.20, Z_PARAPET + 0.65, Z_PARAPET + 0.72, -0.02, 0.62, fo, fau, fan, skip_back=True)
    add_celosia_panel(b, fo, fau, fan, tx0 + 0.26, tx1 - 0.26, 1.30, Z_PARAPET + 0.18, d_front=0.56, cols=5, rows=12)

    # Front ground-floor classroom windows & central double teak/bronze institutional doors
    for i, cx in enumerate(BAY_XS):
        bw = BAY_W_LONG - 0.52
        if i in (1, 4, 5):
            add_classroom_window(b, fo, fau, fan, cx - bw * 0.5, cx + bw * 0.5, 1.35, 3.32, mullions=3)
        if i != 0:
            # Upper continuous classroom strip window + full-width vertical concrete *quiebravistas*!
            add_classroom_window(b, fo, fau, fan, cx - bw * 0.5, cx + bw * 0.5, Z_F1_TOP + 1.15, Z_F2_TOP - 0.54, mullions=3)
            for fi in (-0.98, -0.32, 0.32, 0.98):
                fu = cx + fi
                b.bf("concrete_light", fu - 0.045, fu + 0.045, Z_F1_TOP + 0.16, Z_F2_TOP - 0.08, 0.08, 0.50, fo, fau, fan, skip_back=True)

    # Entrance doors centered under portico (same central axis as 1950 portico!)
    d0, d1 = -1.60, 1.60
    b.bf("terrazzo", d0 - 1.45, d1 + 1.45, Z_GROUND, 0.26, -0.26, 1.95, fo, fau, fan, skip_back=True)
    b.bf("terrazzo", d0 - 1.70, d1 + 1.70, Z_GROUND, 0.13, 1.92, 2.38, fo, fau, fan, skip_back=True)
    zt = 2.66
    b.bf("alum_bronze", d0, d0 + 0.08, 0.26, 3.22, -0.24, -0.06, fo, fau, fan, skip_back=True)
    b.bf("alum_bronze", d1 - 0.08, d1, 0.26, 3.22, -0.24, -0.06, fo, fau, fan, skip_back=True)
    b.bf("alum_bronze", d0, d1, zt - 0.05, zt + 0.05, -0.24, -0.06, fo, fau, fan, skip_back=True)
    b.bf("alum_bronze", d0, d1, 3.16, 3.24, -0.24, -0.06, fo, fau, fan, skip_back=True)
    # Transom glass + twin teak doors with narrow vision panes
    b.quad("glass", (-1.52, -HD + 0.16, zt + 0.05), (1.52, -HD + 0.16, zt + 0.05), (1.52, -HD + 0.16, 3.16), (-1.52, -HD + 0.16, 3.16), uvs=[(0,0),(2,0),(2,1),(0,1)])
    for sgn in (-1, 1):
        la = 0.02 if sgn > 0 else -0.96
        lb = 0.96 if sgn > 0 else -0.02
        b.bf("wood_door", la, lb, 0.26, zt - 0.04, -0.20, -0.10, fo, fau, fan, skip_back=True)
        # Vision slit
        sl = (la + lb) * 0.5
        b.quad("glass", (sl - 0.12, -HD + 0.095, 1.38), (sl + 0.12, -HD + 0.095, 1.38), (sl + 0.12, -HD + 0.095, 2.38), (sl - 0.12, -HD + 0.095, 2.38), uvs=[(0,0),(1,0),(1,1),(0,1)])
        b.bf("alum_bronze", sl - 0.14, sl + 0.14, 1.36, 1.39, -0.10, -0.08, fo, fau, fan)
        b.bf("alum_bronze", sl - 0.14, sl + 0.14, 2.37, 2.40, -0.10, -0.08, fo, fau, fan)
        # Stainless pull handle
        b.bf("alum_bronze", sgn * 0.10 - 0.02, sgn * 0.10 + 0.02, 1.02, 1.48, -0.09, -0.03, fo, fau, fan)
    # Flanking sidelight glass panels
    for sa, sb in ((d0 + 0.08, -0.98), (0.98, d1 - 0.08)):
        b.bf("brick_princesa", sa, sb, 0.26, 0.95, -0.20, -0.08, fo, fau, fan, skip_back=True)
        b.quad("glass", (sa, -HD + 0.15, 0.95), (sb, -HD + 0.15, 0.95), (sb, -HD + 0.15, zt - 0.05), (sa, -HD + 0.15, zt - 0.05), uvs=[(0,0),(1,0),(1,1),(0,1)])

    # Bold 1980 cantilevered concrete entry portico slab on twin concrete blade piers!
    pw = 6.20
    b.bf("concrete_light", -pw * 0.5, pw * 0.5, 3.68, 4.18, 0.0, 2.15, fo, fau, fan, skip_back=True)
    b.bf("flashing", -pw * 0.5 - 0.06, pw * 0.5 + 0.06, 4.18, 4.24, -0.02, 2.20, fo, fau, fan, skip_back=True)
    # Soffit ceiling glow fixture
    b.bf("lantern_glow", -1.10, 1.10, 3.645, 3.68, 0.95, 1.25, fo, fau, fan)
    for sgn in (-1, 1):
        px = sgn * (pw * 0.5 - 0.36)
        b.bf("concrete", px - 0.16, px + 0.16, 0.26, 3.68, 1.48, 2.04, fo, fau, fan, skip_back=True)
        # Subtle terrazzo kick collar at base of blade pier
        b.bf("terrazzo", px - 0.19, px + 0.19, 0.26, 0.62, 1.45, 2.07, fo, fau, fan, skip_back=True)

    # --- REAR (+Y -> Unity -Z): Brick infill panels, concrete grid, strip windows & rear service door ---
    ro = (0, HD, 0)
    rau, ran = (-1, 0, 0), (0, 1, 0)
    rear_holes = [dict(u0=-1.05, u1=1.05, z0=0.14, z1=2.95)]
    for i, cx in enumerate(BAY_XS):
        ru = -cx
        bw = BAY_W_LONG - 0.58
        if i not in (2, 3):
            rear_holes.append(dict(u0=ru - bw * 0.5, u1=ru + bw * 0.5, z0=1.35, z1=3.26))
        rear_holes.append(dict(u0=ru - bw * 0.5, u1=ru + bw * 0.5, z0=Z_F1_TOP + 1.15, z1=Z_F2_TOP - 0.54))
    wall_band(b, ro, rau, ran, HW, "terrazzo", Z_GROUND, Z_PLINTH, -WALL_T, 0.08, rear_holes)
    wall_band(b, ro, rau, ran, HW, "brick_princesa", Z_PLINTH, Z_F1_TOP - 0.20, -WALL_T, 0.0, rear_holes)
    b.bf("concrete", -HW - 0.08, HW + 0.08, Z_F1_TOP - 0.24, Z_F1_TOP + 0.14, -0.04, 0.22, ro, rau, ran, skip_back=True)
    wall_band(b, ro, rau, ran, HW, "brick_princesa", Z_F1_TOP + 0.14, Z_F2_TOP - 0.44, -WALL_T, 0.0, rear_holes)
    b.bf("concrete", -HW - 0.06, HW + 0.06, Z_F2_TOP - 0.46, Z_F2_TOP, -WALL_T, 0.22, ro, rau, ran, skip_back=True)
    for i, px in enumerate(pier_edges):
        pw = 0.52 if i in (0, len(pier_edges) - 1) else 0.36
        z_bot = Z_F1_TOP if i == 3 else Z_GROUND
        b.bf("concrete", max(-HW, px - pw * 0.5), min(HW, px + pw * 0.5), z_bot, Z_F2_TOP, -0.02, 0.18, ro, rau, ran, skip_back=True)
    for i, cx in enumerate(BAY_XS):
        ru = -cx
        bw = BAY_W_LONG - 0.58
        if i not in (2, 3):
            add_classroom_window(b, ro, rau, ran, ru - bw * 0.5, ru + bw * 0.5, 1.35, 3.26, mullions=3)
        add_classroom_window(b, ro, rau, ran, ru - bw * 0.5, ru + bw * 0.5, Z_F1_TOP + 1.15, Z_F2_TOP - 0.54, mullions=3)
        for fi in (-0.95, 0.0, 0.95):
            fu = ru + fi
            b.bf("concrete_light", fu - 0.048, fu + 0.048, Z_F1_TOP + 0.18, Z_F2_TOP - 0.10, 0.06, 0.42, ro, rau, ran, skip_back=True)
    # Rear institutional steel door + small concrete canopy
    b.bf("terrazzo", -1.45, 1.45, Z_GROUND, 0.14, 0.0, 0.85, ro, rau, ran, skip_back=True)
    b.bf("alum_dark", -1.05, 1.05, 0.14, 2.95, -0.20, 0.02, ro, rau, ran, skip_back=True)
    b.bf("wood_door", -0.96, 0.96, 0.16, 2.86, -0.10, -0.02, ro, rau, ran, skip_back=True)
    b.bf("alum_dark", -0.025, 0.025, 0.16, 2.86, -0.02, 0.03, ro, rau, ran, skip_back=True)
    b.bf("concrete_light", -1.55, 1.55, 3.16, 3.38, 0.0, 1.15, ro, rau, ran, skip_back=True)
    b.bf("flashing", -1.58, 1.58, 3.38, 3.43, -0.02, 1.18, ro, rau, ran, skip_back=True)

    # --- SIDES (-X and +X): 3 bays with brick infill, classroom strip windows & concrete fins ---
    for (sgn, orig, au, an) in [(-1, (-HW, 0, 0), (0, -1, 0), (-1, 0, 0)), (1, (HW, 0, 0), (0, 1, 0), (1, 0, 0))]:
        side_holes = []
        for y in BAY_YS:
            su = -y if sgn < 0 else y
            bw = BAY_W_SHORT - 0.68
            side_holes.append(dict(u0=su - bw * 0.5, u1=su + bw * 0.5, z0=1.35, z1=3.26))
            side_holes.append(dict(u0=su - bw * 0.5, u1=su + bw * 0.5, z0=Z_F1_TOP + 1.15, z1=Z_F2_TOP - 0.54))
        wall_band(b, orig, au, an, HD, "terrazzo", Z_GROUND, Z_PLINTH, -WALL_T, 0.08, side_holes)
        wall_band(b, orig, au, an, HD, "brick_princesa", Z_PLINTH, Z_F1_TOP - 0.20, -WALL_T, 0.0, side_holes)
        b.bf("concrete", -HD - 0.06, HD + 0.06, Z_F1_TOP - 0.24, Z_F1_TOP + 0.14, -0.04, 0.22, orig, au, an, skip_back=True)
        wall_band(b, orig, au, an, HD, "brick_princesa", Z_F1_TOP + 0.14, Z_F2_TOP - 0.44, -WALL_T, 0.0, side_holes)
        b.bf("concrete", -HD - 0.06, HD + 0.06, Z_F2_TOP - 0.46, Z_F2_TOP, -WALL_T, 0.22, orig, au, an, skip_back=True)
        for py in (-HD + 0.26, -BAY_W_SHORT * 0.5, BAY_W_SHORT * 0.5, HD - 0.26):
            b.bf("concrete", py - 0.22, py + 0.22, Z_GROUND, Z_F2_TOP, -0.02, 0.18, orig, au, an, skip_back=True)
        for y in BAY_YS:
            su = -y if sgn < 0 else y
            bw = BAY_W_SHORT - 0.68
            add_classroom_window(b, orig, au, an, su - bw * 0.5, su + bw * 0.5, 1.35, 3.26, mullions=3)
            add_classroom_window(b, orig, au, an, su - bw * 0.5, su + bw * 0.5, Z_F1_TOP + 1.15, Z_F2_TOP - 0.54, mullions=3)

    # --- FLAT INSTITUTIONAL ROOF + CENTRAL SAWTOOTH CLERESTORY SKYLIGHT ---
    b.box("concrete", (0, 0, Z_F2_TOP - 0.05), (W - 0.16, D - 0.16, 0.20))
    pt = 0.34
    for (c, s) in [
        ((0, -HD + pt * 0.5, (Z_F2_TOP + Z_PARAPET) * 0.5), (W + 0.22, pt, Z_PARAPET - Z_F2_TOP)),
        ((0, HD - pt * 0.5, (Z_F2_TOP + Z_PARAPET) * 0.5), (W + 0.22, pt, Z_PARAPET - Z_F2_TOP)),
        ((-HW + pt * 0.5, 0, (Z_F2_TOP + Z_PARAPET) * 0.5), (pt, D + 0.22, Z_PARAPET - Z_F2_TOP)),
        ((HW - pt * 0.5, 0, (Z_F2_TOP + Z_PARAPET) * 0.5), (pt, D + 0.22, Z_PARAPET - Z_F2_TOP)),
    ]:
        b.box("concrete_light", c, s)
    # Oxide-stained zinc parapet coping
    for (c, s) in [
        ((0, -HD + pt * 0.5, Z_PARAPET + 0.04), (W + 0.32, pt + 0.12, 0.08)),
        ((0, HD - pt * 0.5, Z_PARAPET + 0.04), (W + 0.32, pt + 0.12, 0.08)),
        ((-HW + pt * 0.5, 0, Z_PARAPET + 0.04), (pt + 0.12, D + 0.32, 0.08)),
        ((HW - pt * 0.5, 0, Z_PARAPET + 0.04), (pt + 0.12, D + 0.32, 0.08)),
    ]:
        b.box("flashing", c, s)

    # Signature 1980 institutional roof: 3 rhythmic north-facing sawtooth skylight bays (diente de sierra)!
    for si, sx in enumerate((-4.6, 0.0, 4.6)):
        sw = 3.8
        sd = 4.6
        z_b = Z_F2_TOP + 0.05
        z_pk = Z_PARAPET + 1.15
        # Solid rear triangular concrete/brick cheeks + angled zinc slope
        b.sloped_quad("zinc_roof",
                      (sx - sw * 0.5, sd * 0.5, z_b + 0.20),
                      (sx + sw * 0.5, sd * 0.5, z_b + 0.20),
                      (sx + sw * 0.5, -sd * 0.5, z_pk),
                      (sx - sw * 0.5, -sd * 0.5, z_pk),
                      u_dir=(1, 0, 0))
        # Side cheeks
        for sgn in (-1, 1):
            px = sx + sgn * (sw * 0.5)
            p0, p1, p2 = (px, -sd * 0.5, z_b), (px, sd * 0.5, z_b + 0.20), (px, -sd * 0.5, z_pk)
            if sgn < 0:
                b.face("concrete", (p1, p0, p2))
            else:
                b.face("concrete", (p0, p1, p2))
        # Glazed vertical sawtooth face facing front (-Y -> +Z)
        b.quad("glass",
               (sx - sw * 0.5 + 0.08, -sd * 0.5, z_b + 0.35),
               (sx + sw * 0.5 - 0.08, -sd * 0.5, z_b + 0.35),
               (sx + sw * 0.5 - 0.08, -sd * 0.5, z_pk - 0.08),
               (sx - sw * 0.5 + 0.08, -sd * 0.5, z_pk - 0.08),
               uvs=[(0, 0), (2, 0), (2, 1), (0, 1)])
        b.box("alum_dark", (sx, -sd * 0.5 - 0.02, z_pk - 0.02), (sw + 0.14, 0.10, 0.12))
        for mi in (-1.2, 0.0, 1.2):
            b.box("alum_dark", (sx + mi, -sd * 0.5 - 0.02, (z_b + 0.35 + z_pk) * 0.5), (0.07, 0.08, z_pk - (z_b + 0.35)))
        b.box("flashing", (sx, -sd * 0.5 - 0.04, z_pk + 0.05), (sw + 0.20, 0.18, 0.06))

    # Corner downspouts
    for sx in (-1, 1):
        for sy in (-1, 1):
            dx, dy = sx * (HW + 0.08), sy * (HD + 0.08)
            b.cyl("flashing", (dx, dy, Z_GROUND + 0.06), (dx, dy, Z_F2_TOP + 0.10), 0.052, segs=6)
            for sz in (1.5, 4.1, 6.6):
                b.box("alum_dark", (dx, dy, sz), (0.14, 0.14, 0.05))

    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    mesh = kit.finalize_and_export(
        b, MAT_SPECS, BUILDING_ID, EPOCH_KEY, W, H, D,
        "ciencias_basicas_1980_instituto.blend",
        open_mat_keys=("glass", "zinc_roof")
    )
    obj = bpy.data.objects.new("CB_1980_Preview", mesh)
    bpy.context.scene.collection.objects.link(obj)

    cam = kit.setup_coquimbo_render((-16.0, -23.5, 4.4), (0.0, 0.0, 4.2), lens=35, samples=32)
    bpy.context.scene.render.resolution_x = 1280
    bpy.context.scene.render.resolution_y = 720
    bpy.context.scene.render.filepath = os.path.join(PREVIEW_DIR, "cb_1980_hero.png")
    bpy.ops.render.render(write_still=True)

    cam.location = Vector((17.0, 22.0, 5.2))
    cam.rotation_euler = (Vector((0.0, 0.0, 4.0)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.render.resolution_x = 960
    bpy.context.scene.render.resolution_y = 600
    bpy.context.scene.render.filepath = os.path.join(PREVIEW_DIR, "cb_1980_trasera.png")
    bpy.ops.render.render(write_still=True)

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(PREVIEW_DIR, "ciencias_basicas_1980_instituto.blend"))
    print("CB_1980_DONE")


if __name__ == "__main__":
    build_cb_1980()
