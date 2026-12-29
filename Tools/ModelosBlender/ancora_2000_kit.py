"""
Shared modular kit for AncoRA 2000 Coquimbo (rescate patrimonial / Zona de Conservacion Historica
e intervencion contemporanea de inicios de los 2000) Blender -> Unity exports.
Reuses ancora_1950_kit.py directly (periodic seamless fBm, OptBuilder, BVH AO, exact Unity exporter).
Adds 2000-era Coquimbo PBR texture generators (standing-seam Zincalum, ACM Alucobond panels,
clean restored coastal stucco, restored ashlar stone, cleaned terracotta brick, freshly painted
clapboard tinglado, varnished Oregon pine/coigue timber, architectural canvas awning, dark basalt granite).
"""

import math
import os
import sys
import numpy as np
import bpy
from mathutils import Vector

KIT_DIR = os.path.dirname(os.path.abspath(__file__))
if KIT_DIR not in sys.path:
    sys.path.insert(0, KIT_DIR)

import ancora_1950_kit as k50

REPO = k50.REPO
OptBuilder = k50.OptBuilder
finalize_and_export = k50.finalize_and_export
setup_coquimbo_render = k50.setup_coquimbo_render
fbm_periodic = k50.fbm_periodic
height_to_normal = k50.height_to_normal
save_png = k50.save_png
lerp3 = k50.lerp3


def srgb_to_lin_rgba(c):
    out = []
    for v in c[:3]:
        v = max(0.0, min(1.0, float(v)))
        out.append(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
    return (out[0], out[1], out[2], float(c[3]) if len(c) > 3 else 1.0)


def make_preview_mats(mat_specs, tex_dir):
    """Cycles preview builder that converts solid sRGB colors to linear so Cycles matches Unity URP."""
    out = {}
    for k, sp in mat_specs.items():
        mat = bpy.data.materials.new("Exp_" + sp["name"])
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        om = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs[0], om.inputs[0])
        bsdf.inputs["Base Color"].default_value = srgb_to_lin_rgba(sp["color"])
        bsdf.inputs["Metallic"].default_value = sp["metallic"]
        bsdf.inputs["Roughness"].default_value = sp["roughness"]
        if sp.get("isGlass"):
            bsdf.inputs["Roughness"].default_value = 0.06
            bsdf.inputs["Metallic"].default_value = 0.12
            if "Coat Weight" in bsdf.inputs:
                bsdf.inputs["Coat Weight"].default_value = 0.55
                bsdf.inputs["Coat Roughness"].default_value = 0.03
            if "Specular IOR Level" in bsdf.inputs:
                bsdf.inputs["Specular IOR Level"].default_value = 0.55
        if sp["albedo"]:
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.image = bpy.data.images.load(os.path.join(tex_dir, sp["albedo"]), check_existing=True)
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if sp["normal"]:
            ntex = nt.nodes.new("ShaderNodeTexImage")
            img = bpy.data.images.load(os.path.join(tex_dir, sp["normal"]), check_existing=True)
            img.colorspace_settings.name = 'Non-Color'
            ntex.image = img
            nmap = nt.nodes.new("ShaderNodeNormalMap")
            nmap.inputs["Strength"].default_value = sp["normalScale"]
            nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
            nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
        em = sp.get("emissive", (0, 0, 0))
        if any(e > 0 for e in em):
            mx = max(em)
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = (em[0] / mx, em[1] / mx, em[2] / mx, 1.0)
                bsdf.inputs["Emission Strength"].default_value = max(1.8, mx * 2.2)
        out[k] = mat
    return out


# ---------------------------------------------------------------------------
# 2000-era seamless periodic PBR textures (inputs in linear space, saved sRGB)
# ---------------------------------------------------------------------------
def tex_standing_seam_zinc(out_dir, prefix="zinc_standing",
                           c0=(0.075, 0.088, 0.102), c1=(0.125, 0.142, 0.158),
                           seams=8, res=512, seed=2001):
    """Clean renewed architectural standing-seam Zincalum roofing with crisp raised ribs."""
    yy, xx = np.mgrid[0:res, 0:res] / float(res)
    vv = 1.0 - yy
    xp = (xx * seams) % 1.0
    si = np.floor(xx * seams).astype(np.int32) % seams
    svar = np.random.default_rng(seed).random(seams, dtype=np.float32)[si]
    noise = fbm_periodic(res, 3, 4, seed=seed + 1)
    streak = fbm_periodic(res, 6, 4, seed=seed + 2, stretch=(2.5, 0.5))

    # Crisp raised folded seam rib + subtle flat pan micro-oil-canning
    rib_dist = np.minimum(xp, 1.0 - xp)
    rib = np.clip(1.0 - rib_dist / 0.048, 0.0, 1.0)
    rib_flat = (rib_dist < 0.024).astype(np.float32)
    ao = np.where((rib_dist >= 0.024) & (rib_dist < 0.068), 0.72 + 0.28 * ((rib_dist - 0.024) / 0.044), 1.0)
    pan_oil = np.sin(xx * seams * 2.0 * math.pi) * 0.04 + (noise - 0.5) * 0.06

    col = lerp3(c0, c1, svar * 0.35 + noise * 0.45 + streak * 0.20)
    col *= ao[..., None] * (0.94 + 0.10 * streak[..., None])
    col = np.where(rib_flat[..., None] > 0.5, col * 1.14, col)

    # Very light transverse lap seam
    lap = (vv > 0.0) & (vv < 0.012)
    col = np.where(lap[..., None], col * 0.78, col)

    h = 0.28 + 0.65 * np.maximum(rib_flat, rib * 0.85) + pan_oil
    h = np.where(lap, h * 0.65, h)
    save_png(col, os.path.join(out_dir, f"{prefix}_albedo.png"), srgb=True)
    save_png(height_to_normal(h, 9.5), os.path.join(out_dir, f"{prefix}_normal.png"), srgb=False)


def tex_acm_panel(out_dir, prefix="acm_silver",
                  c0=(0.30, 0.32, 0.34), c1=(0.40, 0.42, 0.44),
                  cols=2, rows=4, joint_dark=0.35, res=512, seed=2011):
    """Early-2000s Alucobond / ACM composite aluminum cladding panels with crisp recessed shadow reveals."""
    yy, xx = np.mgrid[0:res, 0:res] / float(res)
    vv = 1.0 - yy
    ci = np.floor(xx * cols).astype(np.int32) % cols
    ri = np.floor(vv * rows).astype(np.int32) % rows
    ul = (xx * cols) % 1.0
    vl = (vv * rows) % 1.0
    pvar = np.random.default_rng(seed).random((rows, cols), dtype=np.float32)[ri, ci]
    brush = fbm_periodic(res, 14, 3, seed=seed + 1, stretch=(0.5, 4.0))
    soft = fbm_periodic(res, 3, 3, seed=seed + 2)

    jw_u, jw_v = 0.014, 0.022
    joint = (np.minimum(ul, 1.0 - ul) < jw_u) | (np.minimum(vl, 1.0 - vl) < jw_v)
    bev = np.clip(np.minimum(np.minimum(ul, 1.0 - ul) / (jw_u * 2.2),
                             np.minimum(vl, 1.0 - vl) / (jw_v * 2.2)), 0.0, 1.0)

    col = lerp3(c0, c1, pvar * 0.55 + soft * 0.25 + brush * 0.20) * (0.97 + 0.06 * brush[..., None])
    col = np.where(joint[..., None], col * joint_dark, col * (0.94 + 0.08 * bev[..., None]))
    h = np.where(joint, 0.12, 0.62 + 0.22 * bev + 0.04 * brush)
    save_png(col, os.path.join(out_dir, f"{prefix}_albedo.png"), srgb=True)
    save_png(height_to_normal(h, 6.0), os.path.join(out_dir, f"{prefix}_normal.png"), srgb=False)


def tex_stucco_clean(out_dir, prefix="stucco_clean",
                     c0=(0.52, 0.48, 0.42), c1=(0.64, 0.60, 0.53),
                     res=512, seed=2021):
    """Restored 2000 coastal architectural stucco: clean fine trowel texture, subtle tonal life."""
    macro = fbm_periodic(res, 2, 4, seed=seed)
    trowel = fbm_periodic(res, 8, 4, seed=seed + 1)
    grit = fbm_periodic(res, 28, 3, seed=seed + 2)
    mist = fbm_periodic(res, 4, 3, seed=seed + 3, stretch=(2.0, 0.5))

    col = lerp3(c0, c1, macro * 0.62 + trowel * 0.38)
    col *= (0.95 + 0.09 * mist[..., None]) * (0.96 + 0.08 * grit[..., None])
    save_png(col, os.path.join(out_dir, f"{prefix}_albedo.png"), srgb=True)
    save_png(height_to_normal(grit * 0.52 + trowel * 0.30 + macro * 0.18, 2.2),
             os.path.join(out_dir, f"{prefix}_normal.png"), srgb=False)


def tex_concrete_clean(out_dir, prefix="concrete_clean",
                       c0=(0.30, 0.305, 0.300), c1=(0.41, 0.412, 0.402),
                       panels_x=2, panels_y=2, res=512, seed=2031):
    """Clean early-2000s architectural precast/fair-faced concrete with crisp control joints."""
    yy, xx = np.mgrid[0:res, 0:res] / float(res)
    vv = 1.0 - yy
    px_i = np.floor(xx * panels_x).astype(np.int32) % panels_x
    py_i = np.floor(vv * panels_y).astype(np.int32) % panels_y
    pvar = np.random.default_rng(seed).random((panels_y, panels_x), dtype=np.float32)[py_i, px_i]
    macro = fbm_periodic(res, 3, 4, seed=seed + 1)
    grit = fbm_periodic(res, 24, 3, seed=seed + 2)
    vl = (vv * panels_y) % 1.0
    ul = (xx * panels_x) % 1.0

    col = lerp3(c0, c1, macro * 0.48 + pvar * 0.32 + grit * 0.20) * (0.96 + 0.08 * grit[..., None])
    joint = (np.minimum(vl, 1.0 - vl) < 0.011) | (np.minimum(ul, 1.0 - ul) < 0.009)
    col = np.where(joint[..., None], col * 0.72, col)

    hole = np.zeros((res, res), dtype=np.float32)
    for hx in (0.18, 0.82):
        for hy in (0.20, 0.80):
            dist = np.sqrt(((ul - hx) / panels_x) ** 2 + ((vl - hy) / panels_y) ** 2)
            hole = np.maximum(hole, np.clip(1.0 - dist / 0.010, 0.0, 1.0))
    col *= (1.0 - 0.32 * hole[..., None])

    h = np.where(joint, 0.16, 0.60 + 0.22 * grit + 0.10 * macro) - 0.28 * hole
    save_png(col, os.path.join(out_dir, f"{prefix}_albedo.png"), srgb=True)
    save_png(height_to_normal(np.clip(h, 0.0, 1.0), 3.0),
             os.path.join(out_dir, f"{prefix}_normal.png"), srgb=False)


def tex_ashlar_clean(out_dir, prefix="stone_clean",
                     c0=(0.19, 0.182, 0.164), c1=(0.31, 0.295, 0.262),
                     mortar_c=(0.15, 0.145, 0.132), rows=6, cols=3, res=512, seed=2041):
    """Restored clean Barrio Ingles sandstone/granite ashlar plinth with crisp lime mortar."""
    yy, xx = np.mgrid[0:res, 0:res] / float(res)
    vv = 1.0 - yy
    ri = np.floor(vv * rows).astype(np.int32)
    uo = (xx * cols + (ri % 2) * 0.5) % cols
    vl, ul = (vv * rows) % 1.0, uo % 1.0
    ci = np.floor(uo).astype(np.int32)
    bval = np.random.default_rng(seed).random((rows, cols), dtype=np.float32)[ri % rows, ci % cols]
    grit = fbm_periodic(res, 14, 4, seed=seed + 1)
    macro = fbm_periodic(res, 3, 3, seed=seed + 2)
    mm = (np.minimum(vl, 1.0 - vl) < 0.032) | (np.minimum(ul, 1.0 - ul) < 0.018)
    bev = np.clip(np.minimum(np.minimum(vl, 1.0 - vl) / 0.068, np.minimum(ul, 1.0 - ul) / 0.040), 0.0, 1.0)
    sc = lerp3(c0, c1, bval * 0.68 + macro * 0.32) * (0.90 + 0.20 * grit)[..., None]
    mc = np.array(mortar_c, dtype=np.float32)[None, None, :] * (0.92 + 0.16 * grit[..., None])
    save_png(np.where(mm[..., None], mc, sc), os.path.join(out_dir, f"{prefix}_albedo.png"), srgb=True)
    save_png(height_to_normal(np.where(mm, 0.12 + 0.05 * grit, 0.48 + 0.32 * bev + 0.20 * grit), 5.8),
             os.path.join(out_dir, f"{prefix}_normal.png"), srgb=False)


def tex_dark_granite(out_dir, prefix="granite_dark",
                     c0=(0.055, 0.060, 0.066), c1=(0.098, 0.105, 0.114),
                     rows=4, cols=2, res=512, seed=2051):
    """Honed dark coastal basalt/granite architectural plinth slabs."""
    yy, xx = np.mgrid[0:res, 0:res] / float(res)
    vv = 1.0 - yy
    ri = np.floor(vv * rows).astype(np.int32) % rows
    ci = np.floor(xx * cols).astype(np.int32) % cols
    vl = (vv * rows) % 1.0
    ul = (xx * cols) % 1.0
    pvar = np.random.default_rng(seed).random((rows, cols), dtype=np.float32)[ri, ci]
    macro = fbm_periodic(res, 3, 4, seed=seed + 1)
    speck = np.random.default_rng(seed + 2).random((res, res), dtype=np.float32)
    light_sp = (speck > 0.90).astype(np.float32) * 0.22
    mm = (np.minimum(vl, 1.0 - vl) < 0.015) | (np.minimum(ul, 1.0 - ul) < 0.010)
    col = lerp3(c0, c1, pvar * 0.55 + macro * 0.45) + light_sp[..., None] * np.array((0.20, 0.21, 0.22), dtype=np.float32)
    col = np.where(mm[..., None], col * 0.45, col)
    save_png(col, os.path.join(out_dir, f"{prefix}_albedo.png"), srgb=True)
    save_png(height_to_normal(np.where(mm, 0.12, 0.65 + 0.08 * macro + 0.04 * speck), 3.4),
             os.path.join(out_dir, f"{prefix}_normal.png"), srgb=False)


def tex_clapboard_restored(out_dir, prefix="clapboard_clean",
                           c0=(0.14, 0.27, 0.30), c1=(0.21, 0.36, 0.39),
                           boards=9.0, res=512, seed=2061):
    """Freshly painted Barrio Ingles horizontal Oregon pine clapboard (tinglado restaurado)."""
    yy, xx = np.mgrid[0:res, 0:res] / float(res)
    vv = 1.0 - yy
    bp = (vv * boards) % 1.0
    bi = np.floor(vv * boards).astype(np.int32)
    bvar = np.random.default_rng(seed).random(int(boards) + 1, dtype=np.float32)[bi % int(boards)]
    grain = fbm_periodic(res, 6, 4, seed=seed + 1, stretch=(0.5, 4.0))
    ao = np.where(bp < 0.10, 0.58 + 0.42 * (bp / 0.10), 0.90 + 0.10 * bp)
    h = np.where(bp < 0.055, 0.08, 0.28 + 0.70 * bp) + 0.03 * grain
    col = lerp3(c0, c1, bvar * 0.48 + grain * 0.28 + 0.12) * ao[..., None]
    save_png(col, os.path.join(out_dir, f"{prefix}_albedo.png"), srgb=True)
    save_png(height_to_normal(h, 8.8), os.path.join(out_dir, f"{prefix}_normal.png"), srgb=False)


def tex_wood_varnished(out_dir, prefix="wood_varnish",
                       c0=(0.12, 0.055, 0.022), c1=(0.24, 0.118, 0.048),
                       planks=6, horizontal=False, res=512, seed=2071):
    """Rich varnished coastal timber (rauli/coigue/Oregon pine) planks for doors, soffits & deck."""
    yy, xx = np.mgrid[0:res, 0:res] / float(res)
    vv = 1.0 - yy
    coord = vv if horizontal else xx
    pp = (coord * planks) % 1.0
    pi = np.floor(coord * planks).astype(np.int32) % planks
    pvar = np.random.default_rng(seed).random(planks, dtype=np.float32)[pi]
    stretch = (0.5, 4.0) if horizontal else (4.0, 0.5)
    wg = fbm_periodic(res, 6, 5, seed=seed + 1, stretch=stretch)
    wf = fbm_periodic(res, 18, 3, seed=seed + 2, stretch=stretch)
    gap = np.minimum(pp, 1.0 - pp) < 0.028
    col = lerp3(c0, c1, pvar * 0.35 + wg * 0.42 + wf * 0.23)
    col = np.where(gap[..., None], col * 0.35, col)
    h = np.where(gap, 0.10, 0.58 + 0.28 * wg + 0.10 * wf)
    save_png(col, os.path.join(out_dir, f"{prefix}_albedo.png"), srgb=True)
    save_png(height_to_normal(h, 4.0), os.path.join(out_dir, f"{prefix}_normal.png"), srgb=False)


def tex_brick_restored(out_dir, prefix="brick_restored",
                       c0=(0.20, 0.065, 0.036), c1=(0.35, 0.125, 0.068),
                       mortar_c=(0.36, 0.335, 0.295), rows=12, cols=4, res=512, seed=2081):
    """Cleaned and repointed heritage terracotta masonry brick with fresh lime mortar."""
    k50.tex_brick(out_dir, prefix, c0, c1, mortar_c=mortar_c, rows=rows, cols=cols, res=res, seed=seed)


def tex_canvas_awning(out_dir, prefix="awning_navy",
                      c0=(0.038, 0.072, 0.135), c1=(0.056, 0.098, 0.175),
                      stripe_c=None, stripes=8, res=512, seed=2091):
    """Subtle woven architectural canvas awning fabric (solid or tasteful tonal two-stripe, zero text)."""
    yy, xx = np.mgrid[0:res, 0:res] / float(res)
    weave_x = np.sin(xx * 96.0 * math.pi) * 0.5 + 0.5
    weave_y = np.sin(yy * 96.0 * math.pi) * 0.5 + 0.5
    weave = weave_x * 0.5 + weave_y * 0.5
    soft = fbm_periodic(res, 4, 3, seed=seed)
    col = lerp3(c0, c1, soft * 0.7 + weave * 0.3)
    if stripe_c is not None:
        sp = (xx * stripes) % 1.0
        sm = sp > 0.76
        col = np.where(sm[..., None], np.array(stripe_c, dtype=np.float32)[None, None, :] * (0.94 + 0.08 * weave[..., None]), col)
    save_png(col, os.path.join(out_dir, f"{prefix}_albedo.png"), srgb=True)
    save_png(height_to_normal(weave * 0.7 + soft * 0.3, 2.2),
             os.path.join(out_dir, f"{prefix}_normal.png"), srgb=False)


# ---------------------------------------------------------------------------
# Reusable contemporary 2000s architectural detail helpers
# ---------------------------------------------------------------------------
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


def add_wall_sconce(b, origin, axis_u, axis_n, u, z, d_wall=0.0, mat_body="steel_charcoal"):
    """Sleek early-2000s cylindrical architectural up/down wall sconce."""
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    o = Vector(origin) + au * u + az * z + an * (d_wall + 0.10)
    b.bf(mat_body, u - 0.045, u + 0.045, z - 0.09, z + 0.09, d_wall - 0.01, d_wall + 0.06, origin, axis_u, axis_n, skip_back=True)
    b.cyl(mat_body, o - az * 0.13, o + az * 0.13, 0.052, segs=6, cap=False)
    b.cyl("lantern_glow", o - az * 0.15, o - az * 0.125, 0.045, segs=6, cap=True)
    b.cyl("lantern_glow", o + az * 0.125, o + az * 0.15, 0.045, segs=6, cap=True)


def add_canvas_awning(b, origin, axis_u, axis_n, u0, u1, z_top, proj, drop, mat_awning, mat_frame="steel_charcoal"):
    """Sloped architectural canvas awning with thin powder-coated steel side brackets & front valance."""
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    bo = Vector(origin)
    z_front = z_top - drop
    # Top sloped canvas quad (outward & upward)
    p0 = bo + au * u0 + az * z_front + an * proj
    p1 = bo + au * u1 + az * z_front + an * proj
    p2 = bo + au * u1 + az * z_top + an * 0.02
    p3 = bo + au * u0 + az * z_top + an * 0.02
    w_len = abs(u1 - u0)
    b.quad(mat_awning, p0, p1, p2, p3, uvs=[(0, 0), (max(1.0, w_len / 1.4), 0), (max(1.0, w_len / 1.4), 1), (0, 1)])
    # Front valance skirt
    val_h = 0.22
    b.quad(mat_awning,
           p0 - az * val_h, p1 - az * val_h, p1, p0,
           uvs=[(0, 0), (max(1.0, w_len / 1.4), 0), (max(1.0, w_len / 1.4), 0.25), (0, 0.25)])
    # Crisp triangular side flaps (left and right)
    pl_w = bo + au * u0 + az * z_front + an * 0.02
    pr_w = bo + au * u1 + az * z_front + an * 0.02
    b.face(mat_awning, (pl_w, p0, p3), uv_coords=[(0, 0), (0.8, 0), (0, 0.6)])
    b.face(mat_awning, (p1, pr_w, p2), uv_coords=[(0.8, 0), (0, 0), (0, 0.6)])
    # Underside frame bars & mounting rail
    b.bf(mat_frame, u0 - 0.03, u1 + 0.03, z_top - 0.03, z_top + 0.04, 0.0, 0.06, origin, axis_u, axis_n)
    b.bf(mat_frame, u0, u1, z_front - 0.02, z_front + 0.02, proj - 0.04, proj + 0.01, origin, axis_u, axis_n)
    for us in (u0 + 0.03, u1 - 0.03):
        b.cyl(mat_frame, bo + au * us + az * (z_front + 0.01) + an * 0.02,
              bo + au * us + az * (z_front + 0.01) + an * proj, 0.018, segs=4)
