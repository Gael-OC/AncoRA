"""
AncoRA - X1 1950: Antigua Bodega / Estacion Ferroviaria de Coquimbo
Pairs directly with the 1950 steam train running between X1 and Teologia (Docs/ARQUITECTURA.md).
Target box (X1/edificio.json 27.2x4.7x9.4 + 0.4 m margin):
  W = 28.0 m, D = 10.2 m, H = 5.1 m (eaves). Front = -Y in Blender -> +Z in Unity.
"""

import bpy
import math
import os
import sys
from mathutils import Vector

PREVIEW_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PREVIEW_DIR)
import ancora_1950_kit as kit

BUILDING_ID = "X1"
EPOCH_KEY = "1950"
TEX_OUT = os.path.join(kit.REPO, f"Assets/AncoRA/Paseo/_Materiales/Edificios/{BUILDING_ID}/{EPOCH_KEY}/Texturas")
os.makedirs(TEX_OUT, exist_ok=True)

W, D, H = 28.0, 10.2, 5.1
HW, HD = W * 0.5, D * 0.5
WALL_T = 0.32
Z_GROUND = 0.0
Z_PLINTH = 0.90
Z_EAVES = 5.10
OVERHANG = 0.62
Z_RIDGE = 7.75

BAY_N_LONG = 9
BAY_W_LONG = (W - 1.90) / BAY_N_LONG  # 2.90 m
BAY_XS = [(i - 4.0) * BAY_W_LONG for i in range(BAY_N_LONG)]

BAY_N_SHORT = 3
BAY_W_SHORT = (D - 1.70) / BAY_N_SHORT # 2.833 m
BAY_YS = [(i - 1.0) * BAY_W_SHORT for i in range(BAY_N_SHORT)]

MAT_SPECS = {
    "stone":        dict(name="Stone_Plinth",      color=[1, 1, 1, 1],           albedo="stone_plinth_albedo.png",    normal="stone_plinth_normal.png",    metallic=0.0,  roughness=0.88, normalScale=1.15, isGlass=False, emissive=[0,0,0]),
    "brick_wall":   dict(name="Brick_Depot",       color=[1, 1, 1, 1],           albedo="brick_depot_albedo.png",     normal="brick_depot_normal.png",     metallic=0.0,  roughness=0.88, normalScale=1.25, isGlass=False, emissive=[0,0,0]),
    "zinc_sand":    dict(name="Zinc_Sand_Gable",   color=[1, 1, 1, 1],           albedo="zinc_sand_albedo.png",       normal="zinc_sand_normal.png",       metallic=0.28, roughness=0.58, normalScale=1.25, isGlass=False, emissive=[0,0,0]),
    "zinc_roof":    dict(name="Zinc_Roof_Silver",  color=[1, 1, 1, 1],           albedo="zinc_roof_silver_albedo.png",normal="zinc_roof_silver_normal.png",metallic=0.72, roughness=0.44, normalScale=1.40, isGlass=False, emissive=[0,0,0]),
    "freight_door": dict(name="Freight_Door_Green",color=[1, 1, 1, 1],           albedo="freight_door_albedo.png",    normal="freight_door_normal.png",    metallic=0.0,  roughness=0.62, normalScale=1.20, isGlass=False, emissive=[0,0,0]),
    "trim_green":   dict(name="Trim_RailwayGreen", color=[0.11, 0.24, 0.18, 1],  albedo="",                           normal="",                           metallic=0.0,  roughness=0.58, normalScale=1.0,  isGlass=False, emissive=[0,0,0]),
    "trim_cream":   dict(name="Trim_Cream",        color=[0.80, 0.74, 0.62, 1],  albedo="",                           normal="",                           metallic=0.0,  roughness=0.64, normalScale=1.0,  isGlass=False, emissive=[0,0,0]),
    "flashing":     dict(name="Zinc_Flashing",     color=[0.48, 0.50, 0.52, 1],  albedo="",                           normal="",                           metallic=0.80, roughness=0.42, normalScale=1.0,  isGlass=False, emissive=[0,0,0]),
    "iron":         dict(name="Iron_Wrought",      color=[0.16, 0.17, 0.19, 1],  albedo="",                           normal="",                           metallic=0.88, roughness=0.44, normalScale=1.0,  isGlass=False, emissive=[0,0,0]),
    "brass":        dict(name="Brass_Aged",        color=[0.78, 0.65, 0.40, 1],  albedo="",                           normal="",                           metallic=0.92, roughness=0.28, normalScale=1.0,  isGlass=False, emissive=[0,0,0]),
    "glass":        dict(name="Glass_Historic",    color=[0.10, 0.18, 0.22, 1],  albedo="",                           normal="",                           metallic=0.20, roughness=0.05, normalScale=1.0,  isGlass=True,  emissive=[0,0,0]),
    "lantern_glow": dict(name="Lantern_Glow",      color=[1.0, 0.85, 0.55, 1],   albedo="",                           normal="",                           metallic=0.0,  roughness=0.20, normalScale=1.0,  isGlass=False, emissive=[1.3, 0.90, 0.40]),
    "granite":      dict(name="Granite_Platform",  color=[0.52, 0.50, 0.47, 1],  albedo="",                           normal="",                           metallic=0.0,  roughness=0.84, normalScale=1.0,  isGlass=False, emissive=[0,0,0]),
}

UV_SCALES = {"stone": 1/1.6, "brick_wall": 0.9, "zinc_sand": 1.0, "zinc_roof": 1.0, "freight_door": 0.85}

def gen_textures():
    kit.tex_stone_plinth(TEX_OUT, seed=121)
    kit.tex_brick(TEX_OUT, "brick_depot", (0.19, 0.058, 0.032), (0.34, 0.115, 0.062), mortar_c=(0.28, 0.25, 0.20), rows=12, cols=4, seed=721)
    kit.tex_corrugated_zinc(TEX_OUT, "zinc_sand", (0.32, 0.275, 0.20), (0.48, 0.425, 0.315), (0.20, 0.11, 0.055), rust_thresh=0.72, waves=12.0, seed=421)
    kit.tex_corrugated_zinc(TEX_OUT, "zinc_roof_silver", (0.125, 0.135, 0.145), (0.245, 0.252, 0.258), (0.25, 0.10, 0.042), rust_thresh=0.64, waves=12.0, seed=422)
    kit.tex_freight_door(TEX_OUT, "freight_door", (0.022, 0.068, 0.046), (0.052, 0.128, 0.088), planks=10, seed=921)

def add_gooseneck_lamp(b, origin, axis_u, axis_n, u, z, d_wall=0.0):
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    bo = Vector(origin) + au * u + az * z
    p0 = bo + an * d_wall
    p1 = bo + an * (d_wall + 0.38) + az * 0.12
    p2 = bo + an * (d_wall + 0.56) - az * 0.04
    b.cyl("iron", p0, p1, 0.020, segs=4)
    b.cyl("iron", p1, p2, 0.020, segs=4)
    b.cyl("trim_green", p2 + az * 0.02, p2 - az * 0.10, 0.05, 0.21, segs=8, cap=True)
    b.cyl("lantern_glow", p2 - az * 0.10, p2 - az * 0.18, 0.065, 0.045, segs=6, cap=True)

def build_elevation(b, origin, axis_u, axis_n, width, openings, has_canopy=False):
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

    # Heavy granite base plinth
    wall_band("stone", Z_GROUND, Z_PLINTH, -WALL_T, 0.10, openings)
    d_cuts = sorted([(h["u"] - h["w"] * 0.5 - 0.12, h["u"] + h["w"] * 0.5 + 0.12) for h in openings if h["z0"] < Z_PLINTH])
    cur = -hw - 0.10
    for d0, d1 in d_cuts:
        if d0 > cur + 0.02:
            bf("granite", cur, d0, Z_PLINTH - 0.02, Z_PLINTH + 0.08, 0.0, 0.15, skip_back=True)
        cur = max(cur, d1)
    if cur < hw + 0.08:
        bf("granite", cur, hw + 0.10, Z_PLINTH - 0.02, Z_PLINTH + 0.08, 0.0, 0.15, skip_back=True)

    # Main brick warehouse wall (0.90 -> 4.45) + sand-cream corrugated frieze band (4.45 -> 5.10)
    wall_band("brick_wall", Z_PLINTH, 4.45, -WALL_T, 0.0, openings)
    wall_band("zinc_sand", 4.45, Z_EAVES, -WALL_T, 0.0, openings)
    bf("trim_cream", -hw - 0.08, hw + 0.08, 4.38, 4.50, -0.02, 0.10, skip_back=True)
    bf("trim_green", -hw - 0.08, hw + 0.08, Z_EAVES - 0.24, Z_EAVES - 0.02, -0.14, 0.07, skip_back=True)

    # Structural brick pilasters dividing the long bays
    for s in (-1, 1):
        px0 = s * (hw - 0.34) if s > 0 else -hw - 0.06
        px1 = hw + 0.06 if s > 0 else -hw + 0.34
        bf("brick_wall", px0, px1, Z_PLINTH + 0.08, 4.40, -0.02, 0.11, skip_back=True)
        for qz in (1.20, 2.00, 2.80, 3.60):
            bf("granite", px0 - 0.02, px1 + 0.02, qz, qz + 0.28, 0.0, 0.135, skip_back=True)

    if has_canopy:
        # Brick pier pilasters between bays anchoring the heavy diagonal station canopy knee-braces!
        for i in range(BAY_N_LONG - 1):
            pu = (BAY_XS[i] + BAY_XS[i + 1]) * 0.5
            bf("brick_wall", pu - 0.22, pu + 0.22, Z_PLINTH + 0.08, 4.40, -0.02, 0.10, skip_back=True)
            bf("granite", pu - 0.25, pu + 0.25, 2.75, 2.95, 0.0, 0.13, skip_back=True)

    # Openings
    for h in openings:
        u, ow, z0, z1, kind = h["u"], h["w"], h["z0"], h["z1"], h["kind"]
        u0, u1 = u - ow * 0.5, u + ow * 0.5
        if kind == "freight_door":
            # Raised granite loading apron
            bf("granite", u0 - 0.24, u1 + 0.24, Z_GROUND, 0.34, 0.0, 0.72, skip_back=True)
            # Cream brick-header architrave & lintel
            bf("trim_cream", u0 - 0.14, u0 + 0.02, z0, z1 + 0.12, -0.04, 0.08, skip_back=True)
            bf("trim_cream", u1 - 0.02, u1 + 0.14, z0, z1 + 0.12, -0.04, 0.08, skip_back=True)
            bf("trim_cream", u0 - 0.22, u1 + 0.22, z1, z1 + 0.22, -0.04, 0.11, skip_back=True)
            # Sliding heavy timber freight doors (two leaves slightly proud on overhead iron rail!)
            bf("freight_door", u0, u - 0.015, z0 + 0.02, z1 - 0.02, -0.14, -0.02, skip_back=True)
            bf("freight_door", u + 0.015, u1, z0 + 0.02, z1 - 0.02, -0.14, -0.02, skip_back=True)
            # Cross-bracing timber rails in dark railway green
            for bz in (z0 + 0.24, (z0 + z1) * 0.5, z1 - 0.24):
                bf("trim_green", u0 + 0.02, u1 - 0.02, bz - 0.09, bz + 0.09, -0.02, 0.035, skip_back=True)
            # Overhead wrought-iron sliding track bar & hangers
            bf("iron", u0 - 0.45, u1 + 0.45, z1 + 0.05, z1 + 0.12, 0.08, 0.14, skip_back=True)
            for sgn in (-1, 1):
                hu = u + sgn * 0.55
                bf("iron", hu - 0.04, hu + 0.04, z1 - 0.16, z1 + 0.14, 0.03, 0.15, skip_back=True)
                # Iron pull handles
                bf("iron", u + sgn * 0.14 - 0.02, u + sgn * 0.14 + 0.02, z0 + 1.05, z0 + 1.45, -0.02, 0.06, skip_back=True)
        else:
            # Tall industrial multi-pane warehouse window (3x3 panes)
            bf("trim_cream", u0 - 0.11, u0 + 0.02, z0, z1 + 0.05, -0.03, 0.065, skip_back=True)
            bf("trim_cream", u1 - 0.02, u1 + 0.11, z0, z1 + 0.05, -0.03, 0.065, skip_back=True)
            bf("trim_cream", u0 - 0.18, u1 + 0.18, z1, z1 + 0.18, -0.02, 0.11, skip_back=True)
            bf("granite", u0 - 0.14, u1 + 0.14, z0 - 0.10, z0 + 0.02, -0.22, 0.14, skip_back=True)
            fw = 0.055
            bf("trim_green", u0, u0 + fw, z0, z1, -0.22, -0.10, skip_back=True)
            bf("trim_green", u1 - fw, u1, z0, z1, -0.22, -0.10, skip_back=True)
            bf("trim_green", u0, u1, z0, z0 + fw, -0.22, -0.10, skip_back=True)
            bf("trim_green", u0, u1, z1 - fw, z1, -0.22, -0.10, skip_back=True)
            # 3x3 muntin grid
            for frac in (1/3, 2/3):
                mu = u0 + fw + frac * (ow - 2 * fw)
                mz = z0 + fw + frac * (z1 - z0 - 2 * fw)
                bf("trim_green", mu - 0.018, mu + 0.018, z0 + fw, z1 - fw, -0.17, -0.13, skip_back=True)
                bf("trim_green", u0 + fw, u1 - fw, mz - 0.018, mz + 0.018, -0.17, -0.13, skip_back=True)
            b.quad("glass",
                   bo + au * (u0 + fw) + az * (z0 + fw) + an * -0.155,
                   bo + au * (u1 - fw) + az * (z0 + fw) + an * -0.155,
                   bo + au * (u1 - fw) + az * (z1 - fw) + an * -0.155,
                   bo + au * (u0 + fw) + az * (z1 - fw) + an * -0.155,
                   uvs=[(0,0),(1,0),(1,1),(0,1)])

    # Station platform canopy (*marquesina de anden*) running along long facades!
    if has_canopy:
        proj = 1.12
        z_wall = 4.62
        z_front = 4.18
        p0 = bo + au * (-hw - 0.16) + az * z_wall
        p1 = bo + au * (hw + 0.16) + az * z_wall
        p2 = bo + au * (hw + 0.16) + az * z_front + an * proj
        p3 = bo + au * (-hw - 0.16) + az * z_front + an * proj
        b.sloped_quad("zinc_roof", p3, p2, p1, p0, u_dir=au)
        b.sloped_quad("trim_green", p0 - az * 0.05, p1 - az * 0.05, p2 - az * 0.05, p3 - az * 0.05, u_dir=au)
        bf("trim_green", -hw - 0.18, hw + 0.18, z_front - 0.12, z_front + 0.02, proj - 0.03, proj + 0.05)
        bf("flashing", -hw - 0.18, hw + 0.18, z_wall - 0.02, z_wall + 0.08, 0.0, 0.08)
        # Heavy railway diagonal knee-braces anchored cleanly on brick pilasters
        for i in range(BAY_N_LONG - 1):
            pu = (BAY_XS[i] + BAY_XS[i + 1]) * 0.5
            pa = bo + au * pu + az * 3.05 + an * 0.08
            pb = bo + au * pu + az * (z_front + 0.04) + an * (proj - 0.10)
            b.cyl("trim_green", pa, pb, 0.058, segs=4)
            # Horizontal tie beam under canopy
            bf("trim_green", pu - 0.05, pu + 0.05, z_front + 0.04, z_front + 0.16, 0.02, proj - 0.05, skip_back=True)
        # Vintage gooseneck station lamps above every cargo door!
        for i in (1, 4, 7):
            add_gooseneck_lamp(b, origin, axis_u, axis_n, BAY_XS[i], 4.22, d_wall=proj - 0.02)

def build_x1_1950():
    gen_textures()
    mats = kit.make_preview_mats(MAT_SPECS, TEX_OUT)
    b = kit.OptBuilder(mats, uv_scales=UV_SCALES)

    b.box("stone", (0, 0, 0.08), (W - 0.08, D - 0.08, 0.16))

    # Long front (-Y -> +Z) & rear (+Y -> -Z): 9 bays each; bays 1, 4, 7 are heavy freight sliding doors!
    for (orig, au, an) in [((0, -HD, 0), (1, 0, 0), (0, -1, 0)), ((0, HD, 0), (-1, 0, 0), (0, 1, 0))]:
        ops = []
        for i, u in enumerate(BAY_XS):
            if i in (1, 4, 7):
                ops.append(dict(u=u, w=2.16, z0=0.34, z1=3.86, kind="freight_door"))
            else:
                ops.append(dict(u=u, w=1.54, z0=1.36, z1=3.86, kind="window"))
        build_elevation(b, orig, au, an, W, ops, has_canopy=True)

    # Short gabled ends (-X and +X): 3 bays + tall corrugated sand-cream gable + heritage station clock!
    for (sgn, orig, au, an) in [(-1, (-HW, 0, 0), (0, -1, 0), (-1, 0, 0)), (1, (HW, 0, 0), (0, 1, 0), (1, 0, 0))]:
        ops = [dict(u=(-y if sgn < 0 else y), w=1.52, z0=1.36, z1=3.86, kind="window") for y in BAY_YS]
        build_elevation(b, orig, au, an, D, ops, has_canopy=False)
        # Triangular corrugated sand-cream gable tympanum
        gx = sgn * HW
        pl = (gx, -HD, Z_EAVES)
        pr = (gx, HD, Z_EAVES)
        pt = (gx, 0.0, Z_RIDGE)
        if sgn < 0:
            b.face("zinc_sand", (pr, pl, pt))
        else:
            b.face("zinc_sand", (pl, pr, pt))
        # Historic round railway station clock medallion centered on gable!
        cx = gx + sgn * 0.06
        cz = 6.20
        b.cyl("trim_green", (gx, 0, cz), (cx + sgn * 0.08, 0, cz), 0.72, 0.72, segs=16, cap=True)
        b.cyl("trim_cream", (cx + sgn * 0.06, 0, cz), (cx + sgn * 0.11, 0, cz), 0.58, 0.58, segs=16, cap=True)
        # Minimal brass clock hands (10:10 heritage look, zero text)
        b.box("iron", (cx + sgn * 0.125, -0.10, cz + 0.11), (0.025, 0.045, 0.30))
        b.box("iron", (cx + sgn * 0.125, 0.14, cz + 0.06), (0.025, 0.36, 0.045))
        b.cyl("brass", (cx + sgn * 0.11, 0, cz), (cx + sgn * 0.15, 0, cz), 0.055, 0.055, segs=8, cap=True)

    # --- Long Gabled Corrugated-Zinc Roof + Clerestory Monitor Skylight! ---
    ew, ed = HW + OVERHANG, HD + OVERHANG
    p_sw, p_se, p_ne, p_nw = (-ew, -ed, Z_EAVES), (ew, -ed, Z_EAVES), (ew, ed, Z_EAVES), (-ew, ed, Z_EAVES)
    # Eaves slope slightly below Z_EAVES at overhang tip
    slope_drop = OVERHANG * ((Z_RIDGE - Z_EAVES) / HD)
    z_tip = Z_EAVES - slope_drop
    tw, td, tne, tnw = (-ew, -ed, z_tip), (ew, -ed, z_tip), (ew, ed, z_tip), (-ew, ed, z_tip)
    rl, rr = (-ew, 0.0, Z_RIDGE), (ew, 0.0, Z_RIDGE)
    b.sloped_quad("zinc_roof", tw, td, rr, rl, u_dir=(1, 0, 0))
    b.sloped_quad("zinc_roof", tne, tnw, rl, rr, u_dir=(1, 0, 0))
    b.quad("flashing", tw, tnw, tne, td)
    # Bargeboards (rake trim) along both gabled ends
    for sgn in (-1, 1):
        gx = sgn * ew
        b.cyl("trim_green", (gx, -ed, z_tip - 0.04), (gx, 0.0, Z_RIDGE), 0.11, segs=4)
        b.cyl("trim_green", (gx, ed, z_tip - 0.04), (gx, 0.0, Z_RIDGE), 0.11, segs=4)
        # Exposed gable purlin ends under eaves
        for frac in (0.33, 0.66):
            py = ed * frac
            pz = Z_RIDGE - (Z_RIDGE - z_tip) * frac - 0.14
            b.box("trim_green", (sgn * (HW + 0.32), -py, pz), (0.64, 0.12, 0.14))
            b.box("trim_green", (sgn * (HW + 0.32), py, pz), (0.64, 0.12, 0.14))

    # Gutters & corner downspouts
    go, gz = 0.095, z_tip - 0.10
    for pa, pb in [((-ew, -ed - go, gz), (ew, -ed - go, gz)), ((-ew, ed + go, gz), (ew, ed + go, gz))]:
        b.cyl("flashing", pa, pb, 0.072, segs=6)
    for sx in (-1, 1):
        for sy in (-1, 1):
            dx, dy = sx * (HW + 0.08), sy * (HD + 0.08)
            b.cyl("flashing", (sx * (ew - 0.12), sy * (ed + 0.04), gz), (dx, dy, Z_EAVES - 0.15), 0.050, segs=6)
            b.cyl("flashing", (dx, dy, Z_GROUND + 0.06), (dx, dy, Z_EAVES - 0.15), 0.050, segs=6)
            for sz in (1.5, 3.2, 4.6):
                b.box("iron", (dx, dy, sz), (0.13, 0.13, 0.045))

    # --- SIGNATURE HERO: Raised Railway Clerestory Monitor Skylight (linterna ferroviaria) ---
    ml, mw = 8.4, 1.55  # 16.8 x 3.1 m monitor centered along the ridge!
    z_mb, z_me, z_mp = 6.95, 8.22, 9.02
    # Solid lower curb + glazed side walls with vertical mullions!
    b.box("zinc_sand", (0, 0, (z_mb + 7.42) * 0.5), (ml * 2, mw * 2, 7.42 - z_mb))
    for sgn in (-1, 1):
        my = sgn * mw
        # Glazed ribbon
        if sgn < 0:
            b.quad("glass", (-ml + 0.16, my, 7.45), (ml - 0.16, my, 7.45), (ml - 0.16, my, z_me - 0.08), (-ml + 0.16, my, z_me - 0.08), uvs=[(0,0),(4,0),(4,1),(0,1)])
        else:
            b.quad("glass", (ml - 0.16, my, 7.45), (-ml + 0.16, my, 7.45), (-ml + 0.16, my, z_me - 0.08), (ml - 0.16, my, z_me - 0.08), uvs=[(0,0),(4,0),(4,1),(0,1)])
        b.box("trim_green", (0, my, 7.44), (ml * 2 + 0.08, 0.10, 0.08))
        b.box("trim_green", (0, my, z_me - 0.06), (ml * 2 + 0.12, 0.10, 0.10))
        for i in range(13):
            mx = -ml + 0.08 + i * ((ml * 2 - 0.16) / 12.0)
            b.box("trim_green", (mx, my + sgn * 0.02, (7.45 + z_me) * 0.5), (0.09, 0.10, z_me - 7.42))
    # Monitor end gables
    for sgn in (-1, 1):
        mx = sgn * ml
        b.box("zinc_sand", (mx, 0, (7.42 + z_me) * 0.5), (0.14, mw * 2, z_me - 7.42))
        if sgn < 0:
            b.face("zinc_sand", ((mx, mw, z_me), (mx, -mw, z_me), (mx, 0, z_mp)))
        else:
            b.face("zinc_sand", ((mx, -mw, z_me), (mx, mw, z_me), (mx, 0, z_mp)))
    # Monitor pitched zinc roof
    moh = 0.28
    b.sloped_quad("zinc_roof", (-ml - moh, -mw - moh, z_me), (ml + moh, -mw - moh, z_me), (ml + moh, 0, z_mp + 0.06), (-ml - moh, 0, z_mp + 0.06), u_dir=(1, 0, 0))
    b.sloped_quad("zinc_roof", (ml + moh, mw + moh, z_me), (-ml - moh, mw + moh, z_me), (-ml - moh, 0, z_mp + 0.06), (ml + moh, 0, z_mp + 0.06), u_dir=(1, 0, 0))
    b.cyl("flashing", (-ml - moh, 0, z_mp + 0.06), (ml + moh, 0, z_mp + 0.06), 0.075, segs=5)
    # Two vintage rotating iron roof ventilators at outer ridge ends
    for vx in (-11.2, 11.2):
        b.cyl("flashing", (vx, 0, Z_RIDGE - 0.15), (vx, 0, Z_RIDGE + 0.72), 0.18, 0.18, segs=8)
        b.cyl("iron", (vx, 0, Z_RIDGE + 0.72), (vx, 0, Z_RIDGE + 0.96), 0.28, 0.22, segs=8, cap=True)
        b.cyl("flashing", (vx, 0, Z_RIDGE + 0.96), (vx, 0, Z_RIDGE + 1.12), 0.34, 0.02, segs=8)

    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    mesh = kit.finalize_and_export(b, MAT_SPECS, BUILDING_ID, EPOCH_KEY, W, Z_EAVES, D, "x1_1950_estacion_ferroviaria.blend")
    obj = bpy.data.objects.new("X1_1950_Preview", mesh)
    bpy.context.scene.collection.objects.link(obj)
    cam = kit.setup_coquimbo_render((-19.5, -24.5, 4.2), (0.0, 0.0, 3.8), lens=35, samples=32)
    bpy.context.scene.render.resolution_x = 1280
    bpy.context.scene.render.resolution_y = 720
    bpy.context.scene.render.filepath = os.path.join(PREVIEW_DIR, "x1_1950_hero.png")
    bpy.ops.render.render(write_still=True)

    cam.location = Vector((20.0, 19.5, 4.8))
    cam.rotation_euler = (Vector((0.0, 0.0, 3.8)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.render.resolution_x = 960
    bpy.context.scene.render.resolution_y = 600
    bpy.context.scene.render.filepath = os.path.join(PREVIEW_DIR, "x1_1950_trasera.png")
    bpy.ops.render.render(write_still=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(PREVIEW_DIR, "x1_1950_estacion_ferroviaria.blend"))
    print("X1_DONE")

if __name__ == "__main__":
    build_x1_1950()
