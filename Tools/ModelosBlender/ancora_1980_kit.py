"""
Shared modular kit for AncoRA 1980 Coquimbo (transicion comercial/hormigon) Blender -> Unity exports.
Reuses ancora_1950_kit.py directly (seamless periodic fBm, OptBuilder, BVH AO, exact Unity exporter).
Adds 1980 Coquimbo PBR texture generators (hormigon visto, chorreones de salitre, cortinas metalicas,
ladrillo princesa, bloques de hormigon, azulejo/gres ochentero, terrazo y zinc con oxido leve).
"""

import math
import os
import sys
import numpy as np
import bpy

KIT_DIR = os.path.dirname(os.path.abspath(__file__))
if KIT_DIR not in sys.path:
    sys.path.insert(0, KIT_DIR)

import ancora_1950_kit as k50

REPO = k50.REPO
OptBuilder = k50.OptBuilder
make_preview_mats = k50.make_preview_mats
finalize_and_export = k50.finalize_and_export
setup_coquimbo_render = k50.setup_coquimbo_render
fbm_periodic = k50.fbm_periodic
height_to_normal = k50.height_to_normal
save_png = k50.save_png
lerp3 = k50.lerp3


def tex_exposed_concrete(out_dir, prefix="concrete_board",
                         c0=(0.245, 0.240, 0.228), c1=(0.365, 0.356, 0.336),
                         panels_x=2, panels_y=2, streak_strength=0.22, res=512, seed=1801):
    """Board-formed exposed concrete (hormigon visto) with panel joints, tie-rod holes & salt-air rain streaks."""
    yy, xx = np.mgrid[0:res, 0:res] / float(res)
    vv = 1.0 - yy

    macro = fbm_periodic(res, 2, 5, seed=seed)
    grain = fbm_periodic(res, 20, 4, seed=seed + 1)
    streaks = fbm_periodic(res, 6, 5, seed=seed + 2, stretch=(3.0, 0.5))
    fine_s = fbm_periodic(res, 14, 3, seed=seed + 3, stretch=(4.0, 0.5))

    # Subtle panel-to-panel pour tone variation
    px_i = np.floor(xx * panels_x).astype(np.int32) % panels_x
    py_i = np.floor(vv * panels_y).astype(np.int32) % panels_y
    p_var = np.random.default_rng(seed + 4).random((panels_y, panels_x), dtype=np.float32)[py_i, px_i]

    col = lerp3(c0, c1, macro * 0.52 + p_var * 0.30 + grain * 0.18)

    # Vertical coastal rain/salitre streaks (chorreones) stronger near horizontal joints & top
    vl = (vv * panels_y) % 1.0
    ul = (xx * panels_x) % 1.0
    top_drip = np.power(np.clip(vl, 0.0, 1.0), 2.2)
    bot_damp = np.power(np.clip(1.0 - vl, 0.0, 1.0), 3.0)
    streak_mask = np.clip((streaks * 0.65 + fine_s * 0.35 - 0.38) * 2.1, 0.0, 1.0)
    darken = 1.0 - streak_strength * streak_mask * (0.45 + 0.55 * top_drip) - 0.08 * bot_damp
    # Slight salty white efflorescence speckles on bright patches
    salt = np.clip((macro * 0.55 + streaks * 0.45 - 0.72) * 3.5, 0.0, 0.18)[..., None]
    col = col * darken[..., None] * (0.92 + 0.16 * grain[..., None])
    col = col * (1.0 - salt) + np.array((0.58, 0.57, 0.53), dtype=np.float32) * salt

    # Subtle horizontal formwork board lines
    boards = (vv * (panels_y * 6)) % 1.0
    board_seam = np.minimum(boards, 1.0 - boards) < 0.025
    col = np.where(board_seam[..., None], col * 0.91, col)

    # Panel expansion joints (vertical + horizontal)
    joint_h = np.minimum(vl, 1.0 - vl) < 0.014
    joint_v = np.minimum(ul, 1.0 - ul) < 0.011
    joint = joint_h | joint_v
    col = np.where(joint[..., None], col * 0.62, col)

    # Tie-rod cone holes (2x2 per formwork panel)
    hole = np.zeros((res, res), dtype=np.float32)
    for hx in (0.20, 0.80):
        for hy in (0.22, 0.78):
            dist = np.sqrt(((ul - hx) * (1.0 / panels_x)) ** 2 + ((vl - hy) * (1.0 / panels_y)) ** 2)
            hole = np.maximum(hole, np.clip(1.0 - dist / 0.013, 0.0, 1.0))
    col = col * (1.0 - 0.55 * hole[..., None])

    h = 0.56 + 0.24 * grain + 0.14 * macro - 0.04 * board_seam.astype(np.float32)
    h = np.where(joint, 0.12 + 0.05 * grain, h)
    h = np.clip(h - 0.42 * hole, 0.0, 1.0)
    save_png(col, os.path.join(out_dir, f"{prefix}_albedo.png"), srgb=True)
    save_png(height_to_normal(h, 4.2), os.path.join(out_dir, f"{prefix}_normal.png"), srgb=False)


def tex_stucco_weathered(out_dir, prefix="stucco_80",
                         c0=(0.45, 0.405, 0.335), c1=(0.60, 0.545, 0.455),
                         streak_strength=0.20, res=512, seed=1811):
    """Coastal 1980 stucco with subtle sand texture, patched repairs & vertical rain/salitre streaks."""
    macro = fbm_periodic(res, 2, 5, seed=seed)
    patch = fbm_periodic(res, 4, 3, seed=seed + 1)
    rain = fbm_periodic(res, 7, 4, seed=seed + 2, stretch=(3.0, 0.5))
    grit = fbm_periodic(res, 26, 3, seed=seed + 3)

    col = lerp3(c0, c1, macro * 0.65 + patch * 0.35)
    rmask = np.clip((rain - 0.42) * 2.2, 0.0, 1.0)
    # Slight warm-grey damp streak + subtle chalky salt bloom
    col = col * (1.0 - streak_strength * rmask[..., None]) * (0.93 + 0.14 * grit[..., None])
    eff = np.clip((macro * 0.5 + grit * 0.5 - 0.74) * 3.0, 0.0, 0.14)[..., None]
    col = col * (1.0 - eff) + np.array((0.68, 0.66, 0.62), dtype=np.float32) * eff

    save_png(col, os.path.join(out_dir, f"{prefix}_albedo.png"), srgb=True)
    save_png(height_to_normal(grit * 0.55 + macro * 0.25 + patch * 0.20, 3.2),
             os.path.join(out_dir, f"{prefix}_normal.png"), srgb=False)


def tex_rolling_shutter(out_dir, prefix="rolling_shutter",
                        c0=(0.155, 0.175, 0.195), c1=(0.255, 0.275, 0.295),
                        rust_col=(0.21, 0.095, 0.048), slats=24.0, rust_thresh=0.66, res=512, seed=1821):
    """Interlocking horizontal corrugated steel rolling shutter (cortina metalica enrollable)."""
    yy, xx = np.mgrid[0:res, 0:res] / float(res)
    vv = 1.0 - yy

    sp = (vv * slats) % 1.0
    # Rounded rib profile + crisp interlocking overlap groove
    rib = np.sin(np.clip(sp / 0.86, 0.0, 1.0) * math.pi)
    groove = sp > 0.86
    h = np.where(groove, 0.08, 0.28 + 0.70 * rib)

    noise = fbm_periodic(res, 3, 5, seed=seed)
    streak = fbm_periodic(res, 6, 4, seed=seed + 1, stretch=(2.5, 0.5))
    grime = np.clip((streak * 0.6 + noise * 0.4 - 0.35) * 1.4, 0.0, 0.40)

    col = lerp3(c0, c1, noise * 0.55 + rib * 0.45)
    # Darken seam lines and vertical roller guide streaks
    ao = np.where(groove, 0.42, 0.76 + 0.28 * rib)
    col *= ao[..., None] * (1.0 - 0.35 * grime[..., None])

    rust = np.clip((noise * 0.65 + streak * 0.35 - rust_thresh) * 3.8, 0.0, 0.68)[..., None]
    col = col * (1.0 - rust) + np.array(rust_col, dtype=np.float32) * rust

    # Subtle vertical lock seam marks at left/right edges
    h = h + 0.04 * noise
    save_png(col, os.path.join(out_dir, f"{prefix}_albedo.png"), srgb=True)
    save_png(height_to_normal(h, 13.5), os.path.join(out_dir, f"{prefix}_normal.png"), srgb=False)


def tex_ceramic_tile(out_dir, prefix="tile_80",
                     c0=(0.11, 0.20, 0.22), c1=(0.19, 0.31, 0.33),
                     mortar_c=(0.24, 0.24, 0.22), rows=12, cols=6, res=512, seed=1831):
    """1980s Chilean glazed facade tile / gres ceramico with clean mortar grid and subtle specular variation."""
    yy, xx = np.mgrid[0:res, 0:res] / float(res)
    vv = 1.0 - yy
    ri = np.floor(vv * rows).astype(np.int32) % rows
    ci = np.floor(xx * cols).astype(np.int32) % cols
    vl = (vv * rows) % 1.0
    ul = (xx * cols) % 1.0

    tvar = np.random.default_rng(seed).random((rows, cols), dtype=np.float32)[ri, ci]
    micro = fbm_periodic(res, 10, 3, seed=seed + 1)
    wear = fbm_periodic(res, 3, 4, seed=seed + 2)

    mm = (np.minimum(vl, 1.0 - vl) < 0.055) | (np.minimum(ul, 1.0 - ul) < 0.032)
    bev = np.clip(np.minimum(np.minimum(vl, 1.0 - vl) / 0.11, np.minimum(ul, 1.0 - ul) / 0.07), 0.0, 1.0)
    tc = lerp3(c0, c1, tvar * 0.65 + wear * 0.20 + micro * 0.15) * (0.92 + 0.12 * bev)[..., None]
    mc = np.array(mortar_c, dtype=np.float32)[None, None, :] * (0.88 + 0.20 * micro[..., None])

    save_png(np.where(mm[..., None], mc, tc), os.path.join(out_dir, f"{prefix}_albedo.png"), srgb=True)
    save_png(height_to_normal(np.where(mm, 0.10, 0.60 + 0.32 * bev + 0.05 * micro), 7.5),
             os.path.join(out_dir, f"{prefix}_normal.png"), srgb=False)


def tex_concrete_block(out_dir, prefix="cinder_block",
                       c0=(0.24, 0.245, 0.238), c1=(0.355, 0.358, 0.345),
                       mortar_c=(0.175, 0.172, 0.165), rows=8, cols=4, res=512, seed=1841):
    """Painted/raw concrete masonry unit (bloque de hormigon) for 1980 adaptive-reuse warehouse walls."""
    yy, xx = np.mgrid[0:res, 0:res] / float(res)
    vv = 1.0 - yy
    ri = np.floor(vv * rows).astype(np.int32)
    uo = (xx * cols + (ri % 2) * 0.5) % cols
    ci = np.floor(uo).astype(np.int32)
    vl = (vv * rows) % 1.0
    ul = uo % 1.0

    bv = np.random.default_rng(seed).random((rows, cols), dtype=np.float32)[ri % rows, ci % cols]
    grit = fbm_periodic(res, 18, 4, seed=seed + 1)
    streak = fbm_periodic(res, 5, 4, seed=seed + 2, stretch=(2.5, 0.5))

    mm = (np.minimum(vl, 1.0 - vl) < 0.048) | (np.minimum(ul, 1.0 - ul) < 0.024)
    bc = lerp3(c0, c1, bv * 0.48 + grit * 0.32 + streak * 0.20) * (0.86 + 0.24 * streak)[..., None]
    mc = np.array(mortar_c, dtype=np.float32)[None, None, :] * (0.88 + 0.20 * grit[..., None])

    save_png(np.where(mm[..., None], mc, bc), os.path.join(out_dir, f"{prefix}_albedo.png"), srgb=True)
    save_png(height_to_normal(np.where(mm, 0.08, 0.62 + 0.34 * grit), 6.2),
             os.path.join(out_dir, f"{prefix}_normal.png"), srgb=False)


def tex_terrazzo_plinth(out_dir, prefix="terrazzo_plinth",
                        c0=(0.115, 0.118, 0.114), c1=(0.195, 0.198, 0.190),
                        rows=4, cols=2, res=512, seed=1851):
    """Dark coastal speckled terrazzo/granite-chip slab plinth common on 1980 Chilean storefronts."""
    yy, xx = np.mgrid[0:res, 0:res] / float(res)
    vv = 1.0 - yy
    ri = np.floor(vv * rows).astype(np.int32) % rows
    ci = np.floor(xx * cols).astype(np.int32) % cols
    vl = (vv * rows) % 1.0
    ul = (xx * cols) % 1.0

    macro = fbm_periodic(res, 3, 4, seed=seed)
    chips = fbm_periodic(res, 40, 2, seed=seed + 1)
    fine = np.random.default_rng(seed + 2).random((res, res), dtype=np.float32)
    speck = (chips > 0.66).astype(np.float32) * 0.55 + (fine > 0.93).astype(np.float32) * 0.45
    dark_speck = (fine < 0.08).astype(np.float32)

    pvar = np.random.default_rng(seed + 3).random((rows, cols), dtype=np.float32)[ri, ci]
    col = lerp3(c0, c1, macro * 0.55 + pvar * 0.45)
    col = col * (1.0 - 0.35 * dark_speck[..., None]) + np.array((0.36, 0.34, 0.30), dtype=np.float32) * (0.35 * speck[..., None])

    mm = (np.minimum(vl, 1.0 - vl) < 0.018) | (np.minimum(ul, 1.0 - ul) < 0.012)
    col = np.where(mm[..., None], col * 0.48, col)

    h = np.where(mm, 0.10, 0.62 + 0.12 * chips + 0.08 * macro)
    save_png(col, os.path.join(out_dir, f"{prefix}_albedo.png"), srgb=True)
    save_png(height_to_normal(h, 4.0), os.path.join(out_dir, f"{prefix}_normal.png"), srgb=False)


def tex_ladrillo_princesa(out_dir, prefix="brick_princesa",
                          c0=(0.245, 0.088, 0.052), c1=(0.395, 0.155, 0.090),
                          mortar_c=(0.31, 0.295, 0.265), rows=14, cols=5, res=512, seed=1861):
    """Chilean 1980 smooth-extruded terracotta brick (ladrillo princesa) with subtle efflorescence."""
    k50.tex_brick(out_dir, prefix, c0, c1, mortar_c=mortar_c, rows=rows, cols=cols, res=res, seed=seed)


def tex_zinc_weathered(out_dir, prefix="zinc_80",
                       c0=(0.23, 0.25, 0.265), c1=(0.365, 0.382, 0.395),
                       rust_col=(0.24, 0.105, 0.048), rust_thresh=0.67, waves=14.0, vertical=True, res=512, seed=1871):
    """Galvanized corrugated zincalum/zinc with coastal salt dulling and mild rust streaks."""
    k50.tex_corrugated_zinc(out_dir, prefix, c0, c1, rust_col,
                            rust_thresh=rust_thresh, waves=waves, vertical=vertical, res=res, seed=seed)
