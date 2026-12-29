"""
Shared modular kit for AncoRA 1950 Coquimbo / Barrio Ingles Blender -> Unity exports.
Provides:
  - Mathematically seamless periodic NumPy PBR texture generators (Albedo + OpenGL Normal).
  - Lean mobile-ready bmesh builder (OptBuilder) with clean metric UVs.
  - BVH raytraced hemisphere AO + coastal dampness vertex baker.
  - Exact AncoRA Unity coordinate exporter with outward winding check.
    Contract: Blender (x, y, z) -> Unity (x/W, z/H - 0.5, -y/D)
    Front = -Y in Blender -> +Z in Unity.
"""

import bpy
import bmesh
import hashlib
import json
import math
import os
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def fbm_periodic(res, base_freq, octaves=5, seed=42, stretch=(1.0, 1.0)):
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:res, 0:res] / float(res)
    acc = np.zeros((res, res), dtype=np.float32)
    amp = 0.5
    norm = 0.0
    for oc in range(octaves):
        fx = max(1, int(round(base_freq * (2 ** oc) * stretch[0])))
        fy = max(1, int(round(base_freq * (2 ** oc) * stretch[1])))
        grid = rng.random((fy, fx), dtype=np.float32)
        ux, uy = xx * fx, yy * fy
        x0 = np.floor(ux).astype(np.int32) % fx
        y0 = np.floor(uy).astype(np.int32) % fy
        x1 = (x0 + 1) % fx
        y1 = (y0 + 1) % fy
        tx, ty = ux - np.floor(ux), uy - np.floor(uy)
        sx = tx * tx * (3.0 - 2.0 * tx)
        sy = ty * ty * (3.0 - 2.0 * ty)
        nx0 = grid[y0, x0] + (grid[y0, x1] - grid[y0, x0]) * sx
        nx1 = grid[y1, x0] + (grid[y1, x1] - grid[y1, x0]) * sx
        acc += (nx0 + (nx1 - nx0) * sy) * amp
        norm += amp
        amp *= 0.5
    return acc / norm

def height_to_normal(h, strength=2.5):
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nx, ny, nz = -dx, dy, np.ones_like(h)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    return np.clip(np.stack([nx * inv_len * 0.5 + 0.5, ny * inv_len * 0.5 + 0.5, nz * inv_len * 0.5 + 0.5], axis=-1), 0.0, 1.0)

def lin_to_srgb(x):
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1.0 / 2.4) - 0.055)

def save_png(arr_01, path, srgb=False):
    h, w, _ = arr_01.shape
    data = lin_to_srgb(arr_01) if srgb else np.clip(arr_01, 0.0, 1.0)
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.flipud(data)
    img = bpy.data.images.new(os.path.basename(path), width=w, height=h, alpha=False, float_buffer=False)
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)

def lerp3(c0, c1, t):
    t = np.clip(t, 0.0, 1.0)[..., None]
    return np.array(c0, dtype=np.float32) * (1.0 - t) + np.array(c1, dtype=np.float32) * t

# Reusable parametric seamless texture builders
def tex_stone_plinth(out_dir, res=512, seed=101):
    yy, xx = np.mgrid[0:res, 0:res] / float(res)
    vv = 1.0 - yy
    rows, cols = 6, 3
    ri = np.floor(vv * rows).astype(np.int32)
    uo = (xx * cols + (ri % 2) * 0.5) % cols
    vl, ul = (vv * rows) % 1.0, uo % 1.0
    ci = np.floor(uo).astype(np.int32)
    bval = np.random.default_rng(seed).random((rows, cols), dtype=np.float32)[ri % rows, ci % cols]
    grit = fbm_periodic(res, 12, 4, seed=seed + 1)
    macro = fbm_periodic(res, 3, 3, seed=seed + 2)
    mm = (np.minimum(vl, 1.0 - vl) < 0.038) | (np.minimum(ul, 1.0 - ul) < 0.022)
    bev = np.clip(np.minimum(np.minimum(vl, 1.0 - vl) / 0.075, np.minimum(ul, 1.0 - ul) / 0.045), 0.0, 1.0)
    sc = lerp3((0.125, 0.120, 0.106), (0.255, 0.238, 0.205), bval * 0.7 + macro * 0.3) * (0.85 + 0.30 * grit)[..., None]
    mc = np.array((0.068, 0.064, 0.058), dtype=np.float32)[None, None, :] * (0.9 + 0.2 * grit[..., None])
    save_png(np.where(mm[..., None], mc, sc), os.path.join(out_dir, "stone_plinth_albedo.png"), srgb=True)
    save_png(height_to_normal(np.where(mm, 0.08 + 0.05 * grit, 0.45 + 0.35 * bev + 0.22 * grit), 6.5), os.path.join(out_dir, "stone_plinth_normal.png"), srgb=False)

def tex_stucco(out_dir, prefix, c0, c1, res=512, seed=201):
    m = fbm_periodic(res, 2, 5, seed=seed)
    rain = fbm_periodic(res, 4, 4, seed=seed + 1, stretch=(2.0, 0.5))
    grit = fbm_periodic(res, 24, 3, seed=seed + 2)
    col = lerp3(c0, c1, m) * (0.90 + 0.16 * rain)[..., None] * (0.94 + 0.12 * grit)[..., None]
    save_png(col, os.path.join(out_dir, f"{prefix}_albedo.png"), srgb=True)
    save_png(height_to_normal(grit * 0.45 + m * 0.35 + rain * 0.20, 2.8), os.path.join(out_dir, f"{prefix}_normal.png"), srgb=False)

def tex_clapboard(out_dir, prefix, c0, c1, boards=9.0, res=512, seed=310):
    """Horizontal painted Oregon pine clapboard siding (tinglado) — iconic Barrio Ingles texture!"""
    yy, xx = np.mgrid[0:res, 0:res] / float(res)
    vv = 1.0 - yy
    bp = (vv * boards) % 1.0
    bi = np.floor(vv * boards).astype(np.int32)
    bvar = np.random.default_rng(seed).random(int(boards) + 1, dtype=np.float32)[bi % int(boards)]
    grain = fbm_periodic(res, 6, 4, seed=seed + 1, stretch=(0.5, 4.0))
    wear = fbm_periodic(res, 3, 4, seed=seed + 2)
    # Bevel overlap shadow under each overlapping clapboard edge
    ao = np.where(bp < 0.11, 0.52 + 0.48 * (bp / 0.11), 0.88 + 0.12 * bp)
    h = np.where(bp < 0.06, 0.05, 0.25 + 0.72 * bp) + 0.05 * grain
    col = lerp3(c0, c1, bvar * 0.45 + wear * 0.40 + grain * 0.15) * ao[..., None]
    save_png(col, os.path.join(out_dir, f"{prefix}_albedo.png"), srgb=True)
    save_png(height_to_normal(h, 9.5), os.path.join(out_dir, f"{prefix}_normal.png"), srgb=False)

def tex_corrugated_zinc(out_dir, prefix, c0, c1, rust_col, rust_thresh=0.68, waves=12.0, vertical=True, res=512, seed=401):
    yy, xx = np.mgrid[0:res, 0:res] / float(res)
    vv = 1.0 - yy
    coord = xx if vertical else vv
    wh = 0.5 + 0.5 * np.sin(coord * waves * 2.0 * math.pi)
    noise = fbm_periodic(res, 3, 6, seed=seed)
    streak = fbm_periodic(res, 5, 4, seed=seed + 1, stretch=(2.0, 0.5) if vertical else (0.5, 2.0))
    col = lerp3(c0, c1, noise * 0.75 + streak * 0.25)
    rust = np.clip((noise * 0.68 + streak * 0.32 - rust_thresh) * 3.8, 0.0, 0.75)[..., None]
    col = col * (1.0 - rust) + np.array(rust_col, dtype=np.float32) * rust
    col *= (0.74 + 0.34 * wh)[..., None]
    if vertical:
        lap = np.where((vv > 0.0) & (vv < 0.022), 0.74, 1.0)
        col *= lap[..., None]
    h = wh * 0.88 + streak * 0.10
    save_png(col, os.path.join(out_dir, f"{prefix}_albedo.png"), srgb=True)
    save_png(height_to_normal(h, 11.0), os.path.join(out_dir, f"{prefix}_normal.png"), srgb=False)

def tex_brick(out_dir, prefix, c0, c1, mortar_c=(0.23, 0.21, 0.17), rows=12, cols=4, res=512, seed=701):
    yy, xx = np.mgrid[0:res, 0:res] / float(res)
    vv = 1.0 - yy
    ri = np.floor(vv * rows).astype(np.int32)
    uo = (xx * cols + (ri % 2) * 0.5) % cols
    vl, ul = (vv * rows) % 1.0, uo % 1.0
    ci = np.floor(uo).astype(np.int32)
    bv = np.random.default_rng(seed).random((rows, cols), dtype=np.float32)[ri % rows, ci % cols]
    bg = fbm_periodic(res, 16, 4, seed=seed + 1)
    wear = fbm_periodic(res, 3, 4, seed=seed + 2)
    mm = (np.minimum(vl, 1.0 - vl) < 0.075) | (np.minimum(ul, 1.0 - ul) < 0.032)
    bc = lerp3(c0, c1, bv * 0.6 + wear * 0.25 + bg * 0.15) * (0.88 + 0.22 * bg)[..., None]
    mc = np.array(mortar_c, dtype=np.float32)[None, None, :] * (0.85 + 0.25 * bg[..., None])
    save_png(np.where(mm[..., None], mc, bc), os.path.join(out_dir, f"{prefix}_albedo.png"), srgb=True)
    save_png(height_to_normal(np.where(mm, 0.1, 0.62 + 0.34 * bg), 6.5), os.path.join(out_dir, f"{prefix}_normal.png"), srgb=False)

def tex_wood(out_dir, prefix, c0, c1, horizontal=False, res=512, seed=501):
    stretch = (0.5, 4.0) if horizontal else (4.0, 0.5)
    wg = fbm_periodic(res, 6, 5, seed=seed, stretch=stretch)
    wf = fbm_periodic(res, 18, 3, seed=seed + 1, stretch=stretch)
    wt = wg * 0.62 + wf * 0.38
    save_png(lerp3(c0, c1, wt), os.path.join(out_dir, f"{prefix}_albedo.png"), srgb=True)
    save_png(height_to_normal(wt, 2.2), os.path.join(out_dir, f"{prefix}_normal.png"), srgb=False)

def tex_shutter(out_dir, prefix, c0, c1, slats=22.0, res=512, seed=601):
    yy, xx = np.mgrid[0:res, 0:res] / float(res)
    vv = 1.0 - yy
    sp = (vv * slats) % 1.0
    sh = np.where(sp < 0.78, sp / 0.78, (1.0 - sp) / 0.22 * 0.18)
    sao = np.where(sp < 0.16, 0.42 + 0.58 * (sp / 0.16), np.where(sp > 0.78, 0.28, 0.72 + 0.32 * sp))
    sw = fbm_periodic(res, 4, 4, seed=seed)
    save_png(lerp3(c0, c1, sw) * sao[..., None], os.path.join(out_dir, f"{prefix}_albedo.png"), srgb=True)
    save_png(height_to_normal(sh, 14.0), os.path.join(out_dir, f"{prefix}_normal.png"), srgb=False)

def tex_deck_wood(out_dir, prefix="deck_wood", c0=(0.095, 0.058, 0.034), c1=(0.175, 0.112, 0.068), planks=8, res=512, seed=801):
    yy, xx = np.mgrid[0:res, 0:res] / float(res)
    vv = 1.0 - yy
    pv = (vv * planks) % 1.0
    pi = np.floor(vv * planks).astype(np.int32)
    pv_r = np.random.default_rng(seed).random(planks, dtype=np.float32)[pi % planks]
    pg = fbm_periodic(res, 6, 4, seed=seed + 1, stretch=(0.5, 4.0))
    gap = np.minimum(pv, 1.0 - pv) < 0.035
    col = np.where(gap[..., None], np.array((0.025, 0.018, 0.012), dtype=np.float32), lerp3(c0, c1, pv_r * 0.65 + pg * 0.35))
    save_png(col, os.path.join(out_dir, f"{prefix}_albedo.png"), srgb=True)
    save_png(height_to_normal(np.where(gap, 0.0, 0.6 + 0.35 * pg), 4.5), os.path.join(out_dir, f"{prefix}_normal.png"), srgb=False)

def tex_freight_door(out_dir, prefix="freight_door", c0=(0.028, 0.072, 0.052), c1=(0.062, 0.135, 0.098), planks=10, res=512, seed=901):
    """Vertical tongue-and-groove timber cargo door planks with weathered coastal green paint."""
    yy, xx = np.mgrid[0:res, 0:res] / float(res)
    pu = (xx * planks) % 1.0
    pi = np.floor(xx * planks).astype(np.int32)
    pv_r = np.random.default_rng(seed).random(planks, dtype=np.float32)[pi % planks]
    pg = fbm_periodic(res, 6, 4, seed=seed + 1, stretch=(4.0, 0.5))
    gap = np.minimum(pu, 1.0 - pu) < 0.042
    col = np.where(gap[..., None], np.array((0.015, 0.028, 0.020), dtype=np.float32), lerp3(c0, c1, pv_r * 0.55 + pg * 0.45))
    save_png(col, os.path.join(out_dir, f"{prefix}_albedo.png"), srgb=True)
    save_png(height_to_normal(np.where(gap, 0.05, 0.65 + 0.3 * pg), 6.5), os.path.join(out_dir, f"{prefix}_normal.png"), srgb=False)

# ---------------------------------------------------------------------------
# Blender preview material builder
# ---------------------------------------------------------------------------
def make_preview_mats(mat_specs, tex_dir):
    out = {}
    for k, sp in mat_specs.items():
        mat = bpy.data.materials.new("Exp_" + sp["name"])
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        om = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs[0], om.inputs[0])
        bsdf.inputs["Base Color"].default_value = tuple(sp["color"])
        bsdf.inputs["Metallic"].default_value = sp["metallic"]
        bsdf.inputs["Roughness"].default_value = sp["roughness"]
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
        if any(e > 0 for e in sp.get("emissive", (0, 0, 0))):
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = (1.0, 0.72, 0.34, 1.0)
                bsdf.inputs["Emission Strength"].default_value = 2.0
        out[k] = mat
    return out

# ---------------------------------------------------------------------------
# Lean bmesh builder
# ---------------------------------------------------------------------------
class OptBuilder:
    def __init__(self, mats_dict, uv_scales=None):
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")
        self.mats_dict = mats_dict
        self.uv_scales = uv_scales or {}
        self.mat_keys = []
        self.mat_index = {}

    def mi(self, key):
        if key not in self.mat_index:
            self.mat_index[key] = len(self.mat_keys)
            self.mat_keys.append(key)
        return self.mat_index[key]

    def uv_sc(self, key):
        return self.uv_scales.get(key, 1.0)

    def _box_uv(self, face, uv_scale=1.0):
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x, co.y
            elif ax >= ay:
                u, v = co.y, co.z
            else:
                u, v = co.x, co.z
            loop[self.uv_layer].uv = (u * uv_scale, v * uv_scale)

    def quad(self, key, p0, p1, p2, p3, uvs=None, uv_scale=None):
        sc = self.uv_sc(key) if uv_scale is None else uv_scale
        vs = [self.bm.verts.new(Vector(p)) for p in (p0, p1, p2, p3)]
        try:
            f = self.bm.faces.new(vs)
        except ValueError:
            return None
        f.material_index = self.mi(key)
        f.normal_update()
        if uvs is not None:
            for l, uv in zip(f.loops, uvs):
                l[self.uv_layer].uv = uv
        else:
            self._box_uv(f, sc)
        return f

    def face(self, key, pts, uv_coords=None, uv_scale=None):
        sc = self.uv_sc(key) if uv_scale is None else uv_scale
        vs = [self.bm.verts.new(Vector(p)) for p in pts]
        try:
            f = self.bm.faces.new(vs)
        except ValueError:
            return None
        f.material_index = self.mi(key)
        f.normal_update()
        if uv_coords is not None:
            for l, uv in zip(f.loops, uv_coords):
                l[self.uv_layer].uv = uv
        else:
            self._box_uv(f, sc)
        return f

    def box(self, key, center, size, rot=None, uv_scale=None, skip_caps=False):
        sc = self.uv_sc(key) if uv_scale is None else uv_scale
        cx, cy, cz = center
        sx, sy, sz = size
        m = Matrix.Translation((cx, cy, cz))
        if rot is not None:
            m = m @ rot.to_matrix().to_4x4()
        m = m @ Matrix.Diagonal((sx, sy, sz, 1.0))
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        idx = self.mi(key)
        faces = list({f for v in res["verts"] for f in v.link_faces})
        to_del = []
        for f in faces:
            f.normal_update()
            if skip_caps and abs(f.normal.z) > 0.9:
                to_del.append(f)
            else:
                f.material_index = idx
                self._box_uv(f, sc)
        if to_del:
            bmesh.ops.delete(self.bm, geom=to_del, context='FACES')

    def bf(self, key, u0, u1, z0, z1, d0, d1, origin, axis_u, axis_n, uv_scale=None, skip_back=False):
        sc = self.uv_sc(key) if uv_scale is None else uv_scale
        uc, zc, dc = (u0 + u1) * 0.5, (z0 + z1) * 0.5, (d0 + d1) * 0.5
        su, sz, sd = abs(u1 - u0), abs(z1 - z0), abs(d1 - d0)
        if su < 1e-5 or sz < 1e-5 or sd < 1e-5:
            return
        au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
        center = Vector(origin) + au * uc + az * zc + an * dc
        mat3 = Matrix(((au.x, an.x, az.x), (au.y, an.y, az.y), (au.z, an.z, az.z)))
        if mat3.determinant() < 0:
            mat3 = Matrix(((au.x, -an.x, az.x), (au.y, -an.y, az.y), (au.z, -an.z, az.z)))
        m = Matrix.Translation(center) @ mat3.to_4x4() @ Matrix.Diagonal((su, sd, sz, 1.0))
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        idx = self.mi(key)
        faces = list({f for v in res["verts"] for f in v.link_faces})
        to_del = []
        for f in faces:
            f.normal_update()
            if skip_back and f.normal.dot(an) < -0.9:
                to_del.append(f)
            else:
                f.material_index = idx
                self._box_uv(f, sc)
        if to_del:
            bmesh.ops.delete(self.bm, geom=to_del, context='FACES')

    def cyl(self, key, p0, p1, r0, r1=None, segs=6, uv_scale=None, cap=False):
        sc = self.uv_sc(key) if uv_scale is None else uv_scale
        if r1 is None:
            r1 = r0
        p0, p1 = Vector(p0), Vector(p1)
        vec = p1 - p0
        L = vec.length
        if L < 1e-5:
            return
        z_ax = vec.normalized()
        ref_v = Vector((0, 1, 0)) if abs(z_ax.z) > 0.92 else Vector((0, 0, 1))
        x_ax = ref_v.cross(z_ax).normalized()
        y_ax = z_ax.cross(x_ax).normalized()
        rot = Matrix(((x_ax.x, y_ax.x, z_ax.x), (x_ax.y, y_ax.y, z_ax.y), (x_ax.z, y_ax.z, z_ax.z))).to_4x4()
        res = bmesh.ops.create_cone(
            self.bm, cap_ends=cap, cap_tris=False, segments=segs,
            radius1=r0, radius2=r1, depth=L, matrix=Matrix.Translation((p0 + p1) * 0.5) @ rot
        )
        idx = self.mi(key)
        for f in {f for v in res["verts"] for f in v.link_faces}:
            f.material_index = idx
            f.normal_update()
            self._box_uv(f, sc)

    def sloped_quad(self, key, p0, p1, p2, p3, u_dir, uv_scale=None):
        sc = self.uv_sc(key) if uv_scale is None else uv_scale
        p0, p1, p2, p3 = Vector(p0), Vector(p1), Vector(p2), Vector(p3)
        ud = Vector(u_dir).normalized()
        n = (p1 - p0).cross(p3 - p0).normalized()
        vd = n.cross(ud).normalized()
        uvs = [(p.dot(ud) * sc, p.dot(vd) * sc) for p in (p0, p1, p2, p3)]
        return self.quad(key, p0, p1, p2, p3, uvs=uvs)

def add_lantern(b, origin, axis_u, axis_n, u, z, d_wall=0.01):
    au, an, az = Vector(axis_u).normalized(), Vector(axis_n).normalized(), Vector((0, 0, 1))
    o = Vector(origin) + au * u + az * z
    b.bf("iron", u - 0.055, u + 0.055, z - 0.11, z + 0.11, d_wall - 0.01, d_wall + 0.025, origin, axis_u, axis_n, skip_back=True)
    pb = o + an * (d_wall + 0.02)
    pt = o + an * (d_wall + 0.27)
    b.cyl("iron", pb, pt, 0.018, segs=5)
    b.cyl("iron", pb - az * 0.10, pt - az * 0.02, 0.013, segs=4)
    lc = pt + az * 0.12
    b.cyl("iron", lc - az * 0.14, lc - az * 0.09, 0.075, 0.095, segs=6, cap=True)
    b.cyl("lantern_glow", lc - az * 0.09, lc + az * 0.10, 0.068, 0.088, segs=6)
    b.cyl("iron", lc + az * 0.10, lc + az * 0.21, 0.125, 0.018, segs=6, cap=True)

def finalize_and_export(b, mat_specs, building_id, epoch_key, target_w, target_h, target_d, source_name,
                        open_mat_keys=("glass", "shutter_louver", "zinc_roof")):
    tex_root = f"Assets/AncoRA/Paseo/_Materiales/Edificios/{building_id}/{epoch_key}/"
    json_dir = os.path.join(REPO, f"Assets/AncoRA/Paseo/_FuentesModelos/{building_id}/{epoch_key}")
    os.makedirs(json_dir, exist_ok=True)

    open_mats = {b.mat_index[k] for k in open_mat_keys if k in b.mat_index}
    solid_faces = [f for f in b.bm.faces if f.material_index not in open_mats]
    saved_normals = {f: f.normal.copy() for f in b.bm.faces if f.material_index in open_mats}
    bmesh.ops.recalc_face_normals(b.bm, faces=solid_faces)
    for f, old_n in saved_normals.items():
        f.normal_update()
        if f.normal.dot(old_n) < 0:
            f.normal_flip()

    mesh = bpy.data.meshes.new(f"{building_id}_{epoch_key}")
    b.bm.to_mesh(mesh)
    b.bm.free()
    for k in b.mat_keys:
        mesh.materials.append(b.mats_dict[k])
    mesh.update()
    mesh.calc_loop_triangles()

    tri_count = len(mesh.loop_triangles)
    assert tri_count < 20000, f"{building_id}: {tri_count} tris exceeds 20,000 mobile budget!"

    bvh = BVHTree.FromPolygons([v.co for v in mesh.vertices], [tuple(p.vertices) for p in mesh.polygons])
    dirs_local = []
    n_rays = 14
    golden = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(n_rays):
        zr = (i + 0.5) / n_rays
        rad = math.sqrt(max(0.0, 1.0 - zr * zr))
        th = golden * i
        dirs_local.append(Vector((math.cos(th) * rad, math.sin(th) * rad, zr)))

    ao_cache = {}
    def sample_ao(pos, norm):
        key = (round(pos.x, 2), round(pos.y, 2), round(pos.z, 2), round(norm.x, 1), round(norm.y, 1), round(norm.z, 1))
        if key in ao_cache:
            return ao_cache[key]
        n = norm.normalized()
        rv = Vector((1, 0, 0)) if abs(n.z) > 0.9 else Vector((0, 0, 1))
        t1 = rv.cross(n).normalized()
        t2 = n.cross(t1).normalized()
        orig = pos + n * 0.025
        hits = 0.0
        max_d = 1.65
        for dl in dirs_local:
            rd = (t1 * dl.x + t2 * dl.y + n * dl.z).normalized()
            loc, _, _, dist = bvh.ray_cast(orig, rd, max_d)
            if loc is not None:
                hits += (1.0 - dist / max_d) ** 1.3
        ao = 1.0 - 0.58 * (hits / n_rays)
        damp = 1.0 - 0.24 * max(0.0, 1.0 - pos.z / 0.95)
        val = max(0.38, min(1.0, ao * damp))
        ao_cache[key] = round(val, 3)
        return ao_cache[key]

    materials_json, submeshes_json = [], []
    for k in b.mat_keys:
        sp = mat_specs[k]
        materials_json.append(dict(
            name=sp["name"],
            color=sp["color"],
            texture=f"Texturas/{sp['albedo']}" if sp["albedo"] else "",
            normalMap=f"Texturas/{sp['normal']}" if sp["normal"] else "",
            metallic=sp["metallic"],
            roughness=sp["roughness"],
            normalScale=sp["normalScale"],
            isGlass=sp["isGlass"],
            emissive=sp.get("emissive", [0, 0, 0]),
        ))
        submeshes_json.append(dict(triangles=[]))

    uv_layer = mesh.uv_layers.active
    vertices, normals, uvs, colors, lookup = [], [], [], [], {}
    for tri in mesh.loop_triangles:
        slot = tri.material_index
        mat_key = b.mat_keys[slot]
        fn = tri.normal
        ufn = Vector((fn.x * target_w, fn.z * target_h, -fn.y * target_d)).normalized()
        idxs = []
        for li in tri.loops:
            loop = mesh.loops[li]
            co = mesh.vertices[loop.vertex_index].co
            pu = (co.x / target_w, co.z / target_h - 0.5, -co.y / target_d)
            nu = (ufn.x, ufn.y, ufn.z)
            uv = uv_layer.data[li].uv
            ao = 1.0 if mat_key in ("glass", "lantern_glow") else sample_ao(co, fn)
            c_rgb = (ao, round(ao * (0.985 + 0.015 * ao), 3), round(ao * (0.97 + 0.03 * ao), 3))
            key = (
                round(pu[0], 5), round(pu[1], 5), round(pu[2], 5),
                round(nu[0], 4), round(nu[1], 4), round(nu[2], 4),
                round(uv[0], 4), round(uv[1], 4), c_rgb[0]
            )
            if key not in lookup:
                lookup[key] = len(vertices) // 3
                vertices.extend(key[:3])
                normals.extend(key[3:6])
                uvs.extend(key[6:8])
                colors.extend(c_rgb)
            idxs.append(lookup[key])
        # det=+1 rotation preserves winding under Unity Cross(b-a, c-a)
        submeshes_json[slot]["triangles"].extend((idxs[0], idxs[1], idxs[2]))

    bad = 0
    total_t = 0
    for s in submeshes_json:
        ts = s["triangles"]
        for i in range(0, len(ts), 3):
            a, bb, cc = ts[i], ts[i + 1], ts[i + 2]
            va = Vector((vertices[a*3], vertices[a*3+1], vertices[a*3+2]))
            vb = Vector((vertices[bb*3], vertices[bb*3+1], vertices[bb*3+2]))
            vc = Vector((vertices[cc*3], vertices[cc*3+1], vertices[cc*3+2]))
            na = Vector((normals[a*3], normals[a*3+1], normals[a*3+2]))
            face_n = (vb - va).cross(vc - va)
            if face_n.length_squared > 1e-12:
                total_t += 1
                if face_n.normalized().dot(na) < -0.01:
                    bad += 1

    ys = vertices[1::3]
    xs = vertices[0::3]
    zs = vertices[2::3]
    print(f"[{building_id}/{epoch_key}] verts={len(vertices)//3} tris={tri_count} mats={len(b.mat_keys)} bad_winding={bad}/{total_t} bounds=x[{min(xs):.3f},{max(xs):.3f}] y[{min(ys):.4f},{max(ys):.3f}] z[{min(zs):.3f},{max(zs):.3f}]")
    assert bad == 0, f"{building_id}: {bad} inverted faces!"

    out_json = os.path.join(json_dir, "modelo.json")
    data = dict(
        source=source_name,
        sha256="",
        pbr=True,
        textureRoot=tex_root,
        vertices=vertices,
        normals=normals,
        uv=uvs,
        colors=colors,
        submeshes=submeshes_json,
        materials=materials_json,
    )
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(data, f, separators=(",", ":"))
    print(f"[{building_id}/{epoch_key}] wrote {out_json} ({os.path.getsize(out_json)/1024:.1f} KB)")
    return mesh

def setup_coquimbo_render(cam_loc, target, lens=35.0, samples=28):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.exposure = -2.25
    world = bpy.data.worlds.new("Coquimbo_Sky")
    scene.world = world
    world.use_nodes = True
    wt = world.node_tree
    wt.nodes.clear()
    sky = wt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = 'MULTIPLE_SCATTERING'
    sky.sun_elevation = math.radians(23)
    sky.sun_rotation = math.radians(142)
    if hasattr(sky, "air_density"): sky.air_density = 1.15
    if hasattr(sky, "dust_density"): sky.dust_density = 1.3
    bg = wt.nodes.new("ShaderNodeBackground")
    bg.inputs[1].default_value = 0.42
    wout = wt.nodes.new("ShaderNodeOutputWorld")
    wt.links.new(sky.outputs[0], bg.inputs[0])
    wt.links.new(bg.outputs[0], wout.inputs[0])

    cd = bpy.data.cameras.new("HeroCam")
    cd.lens = lens
    cam = bpy.data.objects.new("HeroCam", cd)
    scene.collection.objects.link(cam)
    cam.location = Vector(cam_loc)
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    scene.camera = cam
    bpy.ops.mesh.primitive_plane_add(size=140, location=(0, 0, -0.005))
    return cam
