"""
AncoRA - Teologia 1950: Casona del Barrio Ingles (Coquimbo)
High-detail original architectural model for Blender 5.3+.

Exact target footprint (Teologia/edificio.json + 0.4 m margin each side):
  Width  (X): 23.1 m (-11.55 .. +11.55)
  Depth  (Y): 11.5 m (-5.75  .. +5.75)  [Front = -Y in Blender -> +Z in Unity]
  Ground (Z): 0.0 m
  Cornice/Eaves: ~8.70 m (box height + 0.4 m margin)
  Hipped roof ridge: 11.25 m
  Mirador cupola peak: ~14.35 m
"""

import bpy
import bmesh
import math
import os
import random
from mathutils import Vector, Matrix

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
os.makedirs(OUT_DIR, exist_ok=True)

# ---------------------------------------------------------------------------
# Constants (metres)
# ---------------------------------------------------------------------------
W = 23.1          # X total
D = 11.5          # Y total
HW = W * 0.5      # 11.55
HD = D * 0.5      # 5.75
WALL_T = 0.28     # masonry / framed wall thickness

Z_GROUND = 0.0
Z_PLINTH = 0.85
Z_F1_TOP = 4.42
Z_DECK_BOT = 4.30
Z_DECK_TOP = 4.48
Z_F2_TOP = 8.40
Z_EAVES = 8.70
OVERHANG = 0.62
Z_RIDGE = 11.25

# Front bays (7 across 23.1 m)
BAY_N_LONG = 7
CORNER_PIER = 0.95
BAY_W_LONG = (W - 2 * CORNER_PIER) / BAY_N_LONG   # 3.02857 m
BAY_XS = [(i - (BAY_N_LONG - 1) * 0.5) * BAY_W_LONG for i in range(BAY_N_LONG)]

# Short side bays (3 across 11.5 m)
BAY_N_SHORT = 3
BAY_W_SHORT = (D - 2 * CORNER_PIER) / BAY_N_SHORT # 3.20 m
BAY_YS = [(i - (BAY_N_SHORT - 1) * 0.5) * BAY_W_SHORT for i in range(BAY_N_SHORT)]

VER_PROJ = 1.05   # verandah projection from front wall (safe vs 1950 train corridor)
SIDE_VER_PROJ = 0.92
SIDE_VER_START = -HD          # -5.75
SIDE_VER_END = -HD + 4.02     # -1.73 (wraps cleanly past front corner bay)

# ---------------------------------------------------------------------------
# Scene reset & helpers
# ---------------------------------------------------------------------------
def reset_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    for mesh in list(bpy.data.meshes):
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        if mat.users == 0:
            bpy.data.materials.remove(mat)

def get_col(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col

def set_sock(node, name, val):
    sock = node.inputs.get(name)
    if sock is not None:
        sock.default_value = val

def link_obj(obj, col_name):
    col = get_col(col_name)
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj

# ---------------------------------------------------------------------------
# Procedural PBR Material Library (Coquimbo / Barrio Ingles)
# ---------------------------------------------------------------------------
def new_pbr_mat(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (900, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (550, 0)
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-950, 0)
    return mat, nt, bsdf, tex_coord

def add_ao_darken(nt, color_socket, factor=0.45, dist=0.55):
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = dist
    ao.location = (0, 260)
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = 'RGBA'
    mix.blend_type = 'MULTIPLY'
    mix.inputs["Factor"].default_value = factor
    mix.location = (300, 120)
    nt.links.new(color_socket, mix.inputs[6])   # A
    nt.links.new(ao.outputs["Color"], mix.inputs[7]) # B
    return mix.outputs[2]

def add_ground_damp(nt, tex_coord, color_socket, z_max=1.15, darken=(0.56, 0.54, 0.50, 1.0), strength=0.65):
    """Darkens lower plinth/walls slightly for realistic coastal dampness & saltpeter."""
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-600, -320)
    nt.links.new(tex_coord.outputs["Object"], sep.inputs[0])
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 2.6
    noise.inputs["Detail"].default_value = 6.0
    noise.location = (-600, -520)
    nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
    add_n = nt.nodes.new("ShaderNodeMath")
    add_n.operation = 'ADD'
    add_n.location = (-380, -360)
    mul_n = nt.nodes.new("ShaderNodeMath")
    mul_n.operation = 'MULTIPLY'
    mul_n.inputs[1].default_value = 0.55
    mul_n.location = (-440, -490)
    nt.links.new(noise.outputs["Fac"], mul_n.inputs[0])
    nt.links.new(sep.outputs["Z"], add_n.inputs[0])
    nt.links.new(mul_n.outputs[0], add_n.inputs[1])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.0
    mr.inputs["From Max"].default_value = z_max
    mr.inputs["To Min"].default_value = strength
    mr.inputs["To Max"].default_value = 0.0
    mr.clamp = True
    mr.location = (-180, -360)
    nt.links.new(add_n.outputs[0], mr.inputs["Value"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = 'RGBA'
    mix.blend_type = 'MULTIPLY'
    mix.inputs[7].default_value = darken
    mix.location = (180, -60)
    nt.links.new(mr.outputs["Result"], mix.inputs["Factor"])
    nt.links.new(color_socket, mix.inputs[6])
    return mix.outputs[2]

def build_materials():
    M = {}

    # 1. Coastal ashlar stone plinth
    mat, nt, bsdf, tc = new_pbr_mat("Mat_Stone_Plinth")
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.5
    brick.inputs["Scale"].default_value = 2.0
    brick.inputs["Mortar Size"].default_value = 0.025
    brick.inputs["Mortar Smooth"].default_value = 0.35
    brick.inputs["Brick Width"].default_value = 0.68
    brick.inputs["Row Height"].default_value = 0.28
    brick.inputs["Color1"].default_value = (0.21, 0.195, 0.165, 1.0)
    brick.inputs["Color2"].default_value = (0.105, 0.098, 0.088, 1.0)
    brick.inputs["Mortar"].default_value = (0.065, 0.06, 0.055, 1.0)
    brick.location = (-450, 150)
    nt.links.new(tc.outputs["UV"], brick.inputs["Vector"])

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 18.0
    noise.inputs["Detail"].default_value = 10.0
    noise.inputs["Roughness"].default_value = 0.65
    noise.location = (-450, -160)
    nt.links.new(tc.outputs["UV"], noise.inputs["Vector"])

    mix_g = nt.nodes.new("ShaderNodeMix")
    mix_g.data_type = 'RGBA'
    mix_g.blend_type = 'OVERLAY'
    mix_g.inputs["Factor"].default_value = 0.32
    mix_g.location = (-160, 120)
    nt.links.new(brick.outputs["Color"], mix_g.inputs[6])
    nt.links.new(noise.outputs["Color"], mix_g.inputs[7])

    col = add_ground_damp(nt, tc, mix_g.outputs[2], z_max=0.65, darken=(0.48, 0.49, 0.44, 1.0), strength=0.7)
    col = add_ao_darken(nt, col, factor=0.5, dist=0.5)
    nt.links.new(col, bsdf.inputs["Base Color"])

    bump1 = nt.nodes.new("ShaderNodeBump")
    bump1.inputs["Strength"].default_value = 0.55
    bump1.inputs["Distance"].default_value = 0.03
    bump1.location = (120, -260)
    nt.links.new(brick.outputs["Fac"], bump1.inputs["Height"])
    bump2 = nt.nodes.new("ShaderNodeBump")
    bump2.inputs["Strength"].default_value = 0.25
    bump2.inputs["Distance"].default_value = 0.012
    bump2.location = (320, -260)
    nt.links.new(noise.outputs["Fac"], bump2.inputs["Height"])
    nt.links.new(bump1.outputs["Normal"], bump2.inputs["Normal"])
    nt.links.new(bump2.outputs["Normal"], bsdf.inputs["Normal"])
    set_sock(bsdf, "Roughness", 0.88)
    M["stone"] = mat

    # 2. First-floor warm weathered ochre-terracotta stucco (Barrio Ingles limewash)
    mat, nt, bsdf, tc = new_pbr_mat("Mat_Stucco_Ochre")
    n_macro = nt.nodes.new("ShaderNodeTexNoise")
    n_macro.inputs["Scale"].default_value = 0.55
    n_macro.inputs["Detail"].default_value = 8.0
    n_macro.inputs["Roughness"].default_value = 0.62
    n_macro.location = (-550, 220)
    nt.links.new(tc.outputs["UV"], n_macro.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[0].color = (0.28, 0.135, 0.072, 1.0)  # rich weathered coastal ochre-terracotta
    ramp.color_ramp.elements[1].position = 0.74
    ramp.color_ramp.elements[1].color = (0.48, 0.28, 0.155, 1.0)   # warm sun-baked limewash
    ramp.location = (-280, 220)
    nt.links.new(n_macro.outputs["Fac"], ramp.inputs["Fac"])

    n_rain = nt.nodes.new("ShaderNodeTexNoise")
    n_rain.inputs["Scale"].default_value = 1.6
    n_rain.inputs["Detail"].default_value = 5.0
    n_rain.location = (-550, -30)
    map_r = nt.nodes.new("ShaderNodeMapping")
    map_r.inputs["Scale"].default_value = (2.6, 0.35, 1.0)
    map_r.location = (-740, -30)
    nt.links.new(tc.outputs["UV"], map_r.inputs["Vector"])
    nt.links.new(map_r.outputs["Vector"], n_rain.inputs["Vector"])

    rain_mix = nt.nodes.new("ShaderNodeMix")
    rain_mix.data_type = 'RGBA'
    rain_mix.blend_type = 'MULTIPLY'
    rain_mix.inputs["Factor"].default_value = 0.18
    rain_mix.location = (-40, 140)
    nt.links.new(ramp.outputs["Color"], rain_mix.inputs[6])
    nt.links.new(n_rain.outputs["Fac"], rain_mix.inputs[7])

    col = add_ground_damp(nt, tc, rain_mix.outputs[2], z_max=1.6, darken=(0.66, 0.62, 0.56, 1.0), strength=0.45)
    col = add_ao_darken(nt, col, factor=0.52, dist=0.75)
    nt.links.new(col, bsdf.inputs["Base Color"])

    n_grit = nt.nodes.new("ShaderNodeTexNoise")
    n_grit.inputs["Scale"].default_value = 32.0
    n_grit.inputs["Detail"].default_value = 10.0
    n_grit.inputs["Roughness"].default_value = 0.7
    n_grit.location = (-380, -280)
    nt.links.new(tc.outputs["UV"], n_grit.inputs["Vector"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.18
    bump.inputs["Distance"].default_value = 0.008
    bump.location = (220, -250)
    nt.links.new(n_grit.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    mr_r = nt.nodes.new("ShaderNodeMapRange")
    mr_r.inputs["From Min"].default_value = 0.25
    mr_r.inputs["From Max"].default_value = 0.75
    mr_r.inputs["To Min"].default_value = 0.78
    mr_r.inputs["To Max"].default_value = 0.94
    mr_r.location = (200, -90)
    nt.links.new(n_macro.outputs["Fac"], mr_r.inputs["Value"])
    nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])
    M["stucco"] = mat

    # 3. Second-floor heritage painted corrugated zinc (calamina azul pizarra / petroleo)
    mat, nt, bsdf, tc = new_pbr_mat("Mat_Zinc_Teal")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = 'BANDS'
    wave.bands_direction = 'X'
    wave.wave_profile = 'SIN'
    wave.inputs["Scale"].default_value = 2.65     # crisp ~0.075 m vertical corrugations in UV metres!
    wave.inputs["Distortion"].default_value = 0.0
    wave.location = (-560, -240)
    nt.links.new(tc.outputs["UV"], wave.inputs["Vector"])

    # Weathering + subtle coastal rust speckles
    n_wear = nt.nodes.new("ShaderNodeTexNoise")
    n_wear.inputs["Scale"].default_value = 0.9
    n_wear.inputs["Detail"].default_value = 8.0
    n_wear.inputs["Roughness"].default_value = 0.65
    n_wear.location = (-560, 220)
    nt.links.new(tc.outputs["UV"], n_wear.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.22
    ramp.color_ramp.elements[0].color = (0.025, 0.088, 0.115, 1.0)  # deep heritage petrol slate
    e_mid = ramp.color_ramp.elements.new(0.60)
    e_mid.color = (0.055, 0.162, 0.195, 1.0)                        # painted Barrio Ingles teal-blue
    ramp.color_ramp.elements[2].position = 0.84
    ramp.color_ramp.elements[2].color = (0.16, 0.095, 0.062, 1.0)   # subtle coastal rust patina
    ramp.location = (-250, 220)
    nt.links.new(n_wear.outputs["Fac"], ramp.inputs["Fac"])

    # Subtle groove shading baked lightly into color so ribs read strongly even from afar
    rib_mix = nt.nodes.new("ShaderNodeMix")
    rib_mix.data_type = 'RGBA'
    rib_mix.blend_type = 'MULTIPLY'
    rib_mix.inputs["Factor"].default_value = 0.42
    rib_mix.location = (20, 180)
    nt.links.new(ramp.outputs["Color"], rib_mix.inputs[6])
    nt.links.new(wave.outputs["Color"], rib_mix.inputs[7])

    col = add_ao_darken(nt, rib_mix.outputs[2], factor=0.55, dist=0.6)
    nt.links.new(col, bsdf.inputs["Base Color"])

    # Horizontal sheet lap seams (subtle every ~1.8 m)
    lap = nt.nodes.new("ShaderNodeTexWave")
    lap.wave_type = 'BANDS'
    lap.bands_direction = 'Y'
    lap.wave_profile = 'SAW'
    lap.inputs["Scale"].default_value = 0.16
    lap.location = (-560, -470)
    nt.links.new(tc.outputs["UV"], lap.inputs["Vector"])

    bump1 = nt.nodes.new("ShaderNodeBump")
    bump1.inputs["Strength"].default_value = 0.72
    bump1.inputs["Distance"].default_value = 0.022
    bump1.location = (160, -260)
    nt.links.new(wave.outputs["Fac"], bump1.inputs["Height"])
    bump2 = nt.nodes.new("ShaderNodeBump")
    bump2.inputs["Strength"].default_value = 0.22
    bump2.inputs["Distance"].default_value = 0.012
    bump2.location = (340, -260)
    nt.links.new(lap.outputs["Fac"], bump2.inputs["Height"])
    nt.links.new(bump1.outputs["Normal"], bump2.inputs["Normal"])
    nt.links.new(bump2.outputs["Normal"], bsdf.inputs["Normal"])

    set_sock(bsdf, "Metallic", 0.35)
    mr_r = nt.nodes.new("ShaderNodeMapRange")
    mr_r.inputs["To Min"].default_value = 0.42
    mr_r.inputs["To Max"].default_value = 0.72
    mr_r.location = (220, -60)
    nt.links.new(n_wear.outputs["Fac"], mr_r.inputs["Value"])
    nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])
    M["zinc_wall"] = mat

    # 4. Corrugated galvanized iron roof (weathered dark slate + warm coastal rust)
    mat, nt, bsdf, tc = new_pbr_mat("Mat_Zinc_Roof")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = 'BANDS'
    wave.bands_direction = 'X'
    wave.wave_profile = 'SIN'
    wave.inputs["Scale"].default_value = 2.8
    wave.location = (-560, -220)
    nt.links.new(tc.outputs["UV"], wave.inputs["Vector"])

    n_rust = nt.nodes.new("ShaderNodeTexNoise")
    n_rust.inputs["Scale"].default_value = 0.7
    n_rust.inputs["Detail"].default_value = 10.0
    n_rust.inputs["Roughness"].default_value = 0.68
    n_rust.location = (-560, 220)
    nt.links.new(tc.outputs["UV"], n_rust.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.30
    ramp.color_ramp.elements[0].color = (0.068, 0.078, 0.092, 1.0)  # dark aged graphite zinc
    e_m = ramp.color_ramp.elements.new(0.60)
    e_m.color = (0.125, 0.132, 0.142, 1.0)                          # weathered coastal slate
    ramp.color_ramp.elements[2].position = 0.76
    ramp.color_ramp.elements[2].color = (0.20, 0.078, 0.036, 1.0)   # authentic iron oxide rust
    ramp.location = (-260, 220)
    nt.links.new(n_rust.outputs["Fac"], ramp.inputs["Fac"])

    rib_mix = nt.nodes.new("ShaderNodeMix")
    rib_mix.data_type = 'RGBA'
    rib_mix.blend_type = 'MULTIPLY'
    rib_mix.inputs["Factor"].default_value = 0.32
    rib_mix.location = (30, 160)
    nt.links.new(ramp.outputs["Color"], rib_mix.inputs[6])
    nt.links.new(wave.outputs["Color"], rib_mix.inputs[7])
    nt.links.new(add_ao_darken(nt, rib_mix.outputs[2], factor=0.5, dist=0.8), bsdf.inputs["Base Color"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.85
    bump.inputs["Distance"].default_value = 0.028
    bump.location = (240, -220)
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    mr_m = nt.nodes.new("ShaderNodeMapRange")
    mr_m.inputs["From Min"].default_value = 0.60
    mr_m.inputs["From Max"].default_value = 0.78
    mr_m.inputs["To Min"].default_value = 0.76
    mr_m.inputs["To Max"].default_value = 0.22
    mr_m.clamp = True
    mr_m.location = (200, 10)
    nt.links.new(n_rust.outputs["Fac"], mr_m.inputs["Value"])
    nt.links.new(mr_m.outputs["Result"], bsdf.inputs["Metallic"])

    mr_r = nt.nodes.new("ShaderNodeMapRange")
    mr_r.inputs["From Min"].default_value = 0.35
    mr_r.inputs["From Max"].default_value = 0.78
    mr_r.inputs["To Min"].default_value = 0.40
    mr_r.inputs["To Max"].default_value = 0.82
    mr_r.clamp = True
    mr_r.location = (200, -140)
    nt.links.new(n_rust.outputs["Fac"], mr_r.inputs["Value"])
    nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])
    M["zinc_roof"] = mat

    # 5. Aged galvanized flashing / gutters / downspouts
    mat, nt, bsdf, tc = new_pbr_mat("Mat_Zinc_Flashing")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 4.0
    n.inputs["Detail"].default_value = 6.0
    n.location = (-350, 120)
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.14, 0.15, 0.16, 1.0)
    ramp.color_ramp.elements[1].color = (0.28, 0.29, 0.30, 1.0)
    ramp.location = (-100, 120)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(add_ao_darken(nt, ramp.outputs["Color"], 0.45, 0.4), bsdf.inputs["Base Color"])
    set_sock(bsdf, "Metallic", 0.78)
    set_sock(bsdf, "Roughness", 0.46)
    M["flashing"] = mat

    # 6. Victorian painted cream wood trim (pilasters, cornices, balustrades, frames)
    mat, nt, bsdf, tc = new_pbr_mat("Mat_Trim_Cream")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 2.5
    n.inputs["Detail"].default_value = 6.0
    n.location = (-380, 140)
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.44, 0.37, 0.27, 1.0)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (0.64, 0.56, 0.43, 1.0)
    ramp.location = (-120, 140)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    col = add_ao_darken(nt, ramp.outputs["Color"], 0.48, 0.45)
    nt.links.new(col, bsdf.inputs["Base Color"])
    set_sock(bsdf, "Roughness", 0.56)
    M["trim"] = mat

    # 7. Varnished dark Oregon pine (doors, sashes, balcony deck boards)
    mat, nt, bsdf, tc = new_pbr_mat("Mat_Wood_Oregon")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (24.0, 24.0, 1.6)
    mp.location = (-680, 100)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 2.6
    n.inputs["Detail"].default_value = 8.0
    n.inputs["Roughness"].default_value = 0.65
    n.location = (-440, 100)
    nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.042, 0.017, 0.008, 1.0)
    ramp.color_ramp.elements[1].color = (0.145, 0.062, 0.024, 1.0)
    ramp.location = (-180, 100)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(add_ao_darken(nt, ramp.outputs["Color"], 0.45, 0.35), bsdf.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.16
    bump.inputs["Distance"].default_value = 0.005
    bump.location = (220, -180)
    nt.links.new(n.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    set_sock(bsdf, "Roughness", 0.34)
    set_sock(bsdf, "Coat Weight", 0.45)
    M["wood"] = mat

    # 8. Heritage coastal green louvered shutters
    mat, nt, bsdf, tc = new_pbr_mat("Mat_Shutter_Sage")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 4.5
    n.inputs["Detail"].default_value = 6.0
    n.location = (-360, 140)
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.018, 0.062, 0.048, 1.0)
    ramp.color_ramp.elements[1].color = (0.048, 0.125, 0.098, 1.0)
    ramp.location = (-100, 140)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(add_ao_darken(nt, ramp.outputs["Color"], 0.5, 0.35), bsdf.inputs["Base Color"])
    set_sock(bsdf, "Roughness", 0.52)
    M["shutter"] = mat

    # 9. Wrought iron (brackets, lanterns, air vents, finial, railing accents)
    mat, nt, bsdf, tc = new_pbr_mat("Mat_Iron_Wrought")
    set_sock(bsdf, "Base Color", (0.045, 0.05, 0.055, 1.0))
    set_sock(bsdf, "Metallic", 0.88)
    set_sock(bsdf, "Roughness", 0.44)
    M["iron"] = mat

    # 10. Aged brass hardware
    mat, nt, bsdf, tc = new_pbr_mat("Mat_Brass_Aged")
    set_sock(bsdf, "Base Color", (0.58, 0.40, 0.15, 1.0))
    set_sock(bsdf, "Metallic", 0.92)
    set_sock(bsdf, "Roughness", 0.30)
    M["brass"] = mat

    # 11. Historic reflective window glass (dark blue-green tint, crisp sky reflection)
    mat, nt, bsdf, tc = new_pbr_mat("Mat_Glass_Historic")
    set_sock(bsdf, "Base Color", (0.012, 0.028, 0.036, 1.0))
    set_sock(bsdf, "Metallic", 0.22)
    set_sock(bsdf, "Roughness", 0.035)
    set_sock(bsdf, "Specular IOR Level", 1.0)
    set_sock(bsdf, "Coat Weight", 0.85)
    set_sock(bsdf, "Coat Roughness", 0.02)
    set_sock(bsdf, "Alpha", 0.44)
    M["glass"] = mat

    # 12. Dark interior backing behind windows (with subtle dusty curtain feel)
    mat, nt, bsdf, tc = new_pbr_mat("Mat_Interior_Curtain")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = 'BANDS'
    wave.bands_direction = 'X'
    wave.inputs["Scale"].default_value = 3.8
    wave.location = (-360, 120)
    nt.links.new(tc.outputs["UV"], wave.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.012, 0.010, 0.009, 1.0)
    ramp.color_ramp.elements[1].color = (0.075, 0.068, 0.056, 1.0)
    ramp.location = (-100, 120)
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    set_sock(bsdf, "Roughness", 0.95)
    M["interior"] = mat

    # 13. Warm lantern glow
    mat, nt, bsdf, tc = new_pbr_mat("Mat_Lantern_Glow")
    set_sock(bsdf, "Base Color", (1.0, 0.78, 0.42, 1.0))
    set_sock(bsdf, "Emission Color", (1.0, 0.72, 0.34, 1.0))
    set_sock(bsdf, "Emission Strength", 2.5)
    set_sock(bsdf, "Roughness", 0.25)
    M["lantern_glow"] = mat

    # 14. Weathered chimney brick
    mat, nt, bsdf, tc = new_pbr_mat("Mat_Brick_Chimney")
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.inputs["Scale"].default_value = 4.2
    brick.inputs["Mortar Size"].default_value = 0.03
    brick.inputs["Color1"].default_value = (0.20, 0.055, 0.032, 1.0)
    brick.inputs["Color2"].default_value = (0.10, 0.03, 0.018, 1.0)
    brick.inputs["Mortar"].default_value = (0.24, 0.22, 0.18, 1.0)
    brick.location = (-340, 140)
    nt.links.new(tc.outputs["UV"], brick.inputs["Vector"])
    nt.links.new(add_ao_darken(nt, brick.outputs["Color"], 0.45, 0.5), bsdf.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.45
    bump.inputs["Distance"].default_value = 0.015
    bump.location = (180, -180)
    nt.links.new(brick.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    set_sock(bsdf, "Roughness", 0.88)
    M["brick"] = mat

    # 15. Porch stone steps (coastal granite)
    mat, nt, bsdf, tc = new_pbr_mat("Mat_Granite_Step")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 28.0
    n.inputs["Detail"].default_value = 10.0
    n.location = (-380, 120)
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.24, 0.23, 0.21, 1.0)
    ramp.color_ramp.elements[1].color = (0.38, 0.36, 0.33, 1.0)
    ramp.location = (-120, 120)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(add_ao_darken(nt, ramp.outputs["Color"], 0.48, 0.35), bsdf.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.2
    bump.inputs["Distance"].default_value = 0.008
    bump.location = (180, -180)
    nt.links.new(n.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    set_sock(bsdf, "Roughness", 0.82)
    M["granite"] = mat

    # 16. Verandah deck weathered planked timber
    mat, nt, bsdf, tc = new_pbr_mat("Mat_Deck_Wood")
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    brick.inputs["Scale"].default_value = 5.0
    brick.inputs["Mortar Size"].default_value = 0.025
    brick.inputs["Brick Width"].default_value = 2.8
    brick.inputs["Row Height"].default_value = 0.16
    brick.inputs["Color1"].default_value = (0.16, 0.10, 0.06, 1.0)
    brick.inputs["Color2"].default_value = (0.11, 0.07, 0.042, 1.0)
    brick.inputs["Mortar"].default_value = (0.03, 0.02, 0.015, 1.0)
    brick.location = (-340, 140)
    nt.links.new(tc.outputs["UV"], brick.inputs["Vector"])
    nt.links.new(add_ao_darken(nt, brick.outputs["Color"], 0.5, 0.4), bsdf.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.01
    bump.location = (180, -180)
    nt.links.new(brick.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    set_sock(bsdf, "Roughness", 0.72)
    M["deck"] = mat

    return M

# ---------------------------------------------------------------------------
# Multi-material mesh builder with clean metric box UVs
# ---------------------------------------------------------------------------
class MeshBuilder:
    def __init__(self, name, mats_dict, col_name):
        self.name = name
        self.mats_dict = mats_dict
        self.col_name = col_name
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")
        self.mat_list = []
        self.mat_index = {}

    def mi(self, key):
        if key not in self.mat_index:
            self.mat_index[key] = len(self.mat_list)
            self.mat_list.append(self.mats_dict[key])
        return self.mat_index[key]

    def _assign_box_uv(self, face, uv_scale=1.0, uv_mode="box"):
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if uv_mode == "box":
                if az >= ax and az >= ay:
                    u, v = co.x, co.y
                elif ax >= ay:
                    u, v = co.y, co.z
                else:
                    u, v = co.x, co.z
                loop[self.uv_layer].uv = (u * uv_scale, v * uv_scale)
            elif uv_mode == "custom":
                pass

    def face(self, mat_key, pts, uv_coords=None, uv_scale=1.0):
        idx = self.mi(mat_key)
        vs = [self.bm.verts.new(Vector(p)) for p in pts]
        try:
            f = self.bm.faces.new(vs)
        except ValueError:
            return None
        f.material_index = idx
        f.normal_update()
        if uv_coords is not None:
            for loop, uv in zip(f.loops, uv_coords):
                loop[self.uv_layer].uv = uv
        else:
            self._assign_box_uv(f, uv_scale=uv_scale)
        return f

    def box(self, mat_key, center, size, rot=None, uv_scale=1.0):
        cx, cy, cz = center
        sx, sy, sz = size
        m = Matrix.Translation((cx, cy, cz))
        if rot is not None:
            m = m @ rot.to_matrix().to_4x4()
        m = m @ Matrix.Diagonal((sx, sy, sz, 1.0))
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        verts = res["verts"]
        idx = self.mi(mat_key)
        faces = set()
        for v in verts:
            for f in v.link_faces:
                faces.add(f)
        for f in faces:
            f.material_index = idx
            f.normal_update()
            self._assign_box_uv(f, uv_scale=uv_scale)

    def box_frame(self, mat_key, u0, u1, z0, z1, d0, d1, origin, axis_u, axis_n, uv_scale=1.0):
        """Axis-aligned box expressed in local facade coordinates (u along facade, z up, d outward)."""
        uc = (u0 + u1) * 0.5
        zc = (z0 + z1) * 0.5
        dc = (d0 + d1) * 0.5
        su = abs(u1 - u0)
        sz = abs(z1 - z0)
        sd = abs(d1 - d0)
        if su < 1e-5 or sz < 1e-5 or sd < 1e-5:
            return
        au = Vector(axis_u).normalized()
        an = Vector(axis_n).normalized()
        az = Vector((0, 0, 1))
        center = Vector(origin) + au * uc + az * zc + an * dc
        # Build rotation matrix whose local X=au, Y=an, Z=az
        # Ensure right-handedness via cross
        mat3 = Matrix((
            (au.x, an.x, az.x),
            (au.y, an.y, az.y),
            (au.z, an.z, az.z),
        ))
        if mat3.determinant() < 0:
            mat3 = Matrix((
                (au.x, -an.x, az.x),
                (au.y, -an.y, az.y),
                (au.z, -an.z, az.z),
            ))
            # swap handled cleanly by box symmetric extents
        m = Matrix.Translation(center) @ mat3.to_4x4() @ Matrix.Diagonal((su, sd, sz, 1.0))
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        idx = self.mi(mat_key)
        faces = {f for v in res["verts"] for f in v.link_faces}
        for f in faces:
            f.material_index = idx
            f.normal_update()
            self._assign_box_uv(f, uv_scale=uv_scale)

    def cyl(self, mat_key, p0, p1, r0, r1=None, segs=10, uv_scale=1.0):
        if r1 is None:
            r1 = r0
        p0 = Vector(p0)
        p1 = Vector(p1)
        vec = p1 - p0
        L = vec.length
        if L < 1e-5:
            return
        z_ax = vec.normalized()
        ref = Vector((0, 1, 0)) if abs(z_ax.z) > 0.92 else Vector((0, 0, 1))
        x_ax = ref.cross(z_ax).normalized()
        y_ax = z_ax.cross(x_ax).normalized()
        mid = (p0 + p1) * 0.5
        rot = Matrix((
            (x_ax.x, y_ax.x, z_ax.x),
            (x_ax.y, y_ax.y, z_ax.y),
            (x_ax.z, y_ax.z, z_ax.z),
        )).to_4x4()
        res = bmesh.ops.create_cone(
            self.bm, cap_ends=True, cap_tris=False, segments=segs,
            radius1=r0, radius2=r1, depth=L, matrix=Matrix.Translation(mid) @ rot
        )
        idx = self.mi(mat_key)
        faces = {f for v in res["verts"] for f in v.link_faces}
        for f in faces:
            f.material_index = idx
            f.normal_update()
            self._assign_box_uv(f, uv_scale=uv_scale)

    def sloped_quad(self, mat_key, p0, p1, p2, p3, u_dir=None, uv_scale=1.0):
        """Creates a quad with UVs aligned so U runs perpendicular to slope (corrugations down slope!)."""
        p0, p1, p2, p3 = Vector(p0), Vector(p1), Vector(p2), Vector(p3)
        if u_dir is not None:
            ud = Vector(u_dir).normalized()
            n = (p1 - p0).cross(p3 - p0).normalized()
            vd = n.cross(ud).normalized()
            uvs = [(p.dot(ud) * uv_scale, p.dot(vd) * uv_scale) for p in (p0, p1, p2, p3)]
        else:
            uvs = None
        return self.face(mat_key, (p0, p1, p2, p3), uv_coords=uvs, uv_scale=uv_scale)

    def finalize(self):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for mat in self.mat_list:
            mesh.materials.append(mat)
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        link_obj(obj, self.col_name)
        return obj

# ---------------------------------------------------------------------------
# Architectural Components
# ---------------------------------------------------------------------------
def build_wall_elevation(mb_wall, mb_trim, mb_open, mb_det, origin, axis_u, axis_n, width, openings,
                         has_front_verandah=False, is_front=False, is_back=False, is_side=False,
                         side_ver_range=None):
    """
    Constructs a full two-storey facade with REAL recessed window & door openings.
    origin: midpoint of the outer wall plane at z = 0.
    axis_u: left-to-right unit vector as viewed from outside.
    axis_n: outward unit normal.
    openings: list of dicts with keys:
      u, w, z0, z1, kind ('window', 'main_door', 'back_door', 'french_door'), shutters (bool)
    """
    hw = width * 0.5
    rng = random.Random(int((origin[0] * 13 + origin[1] * 7 + width * 3) * 100))

    def bf(mb, key, u0, u1, z0, z1, d0, d1, uv_scale=1.0):
        mb.box_frame(key, u0, u1, z0, z1, d0, d1, origin, axis_u, axis_n, uv_scale=uv_scale)

    # Helper: builds a horizontal band wall between [z_lo, z_hi] subtracting openings intersecting it
    def wall_with_holes(mat_key, z_lo, z_hi, d_in, d_out, holes):
        # Collect sorted unique u break points across width
        us = {-hw, hw}
        relevant = [h for h in holes if h["z1"] > z_lo + 1e-4 and h["z0"] < z_hi - 1e-4]
        for h in relevant:
            us.add(max(-hw, h["u"] - h["w"] * 0.5))
            us.add(min(hw, h["u"] + h["w"] * 0.5))
        us = sorted(us)
        for a, b in zip(us[:-1], us[1:]):
            if b - a < 1e-4:
                continue
            mid_u = (a + b) * 0.5
            cuts = sorted(
                [(max(z_lo, h["z0"]), min(z_hi, h["z1"]))
                 for h in relevant if h["u"] - h["w"] * 0.5 <= mid_u <= h["u"] + h["w"] * 0.5]
            )
            cur = z_lo
            for c0, c1 in cuts:
                if c0 > cur + 1e-4:
                    bf(mb_wall, mat_key, a, b, cur, c0, d_in, d_out)
                cur = max(cur, c1)
            if cur < z_hi - 1e-4:
                bf(mb_wall, mat_key, a, b, cur, z_hi, d_in, d_out)

    # 1. Stone plinth (with door notch if any door dips below Z_PLINTH)
    wall_with_holes("stone", Z_GROUND, Z_PLINTH, -WALL_T, 0.08, openings)
    # Beveled plinth water-table cap ledge (skip door widths)
    door_cuts = sorted([(h["u"] - h["w"] * 0.5 - 0.14, h["u"] + h["w"] * 0.5 + 0.14)
                        for h in openings if h["z0"] < Z_PLINTH])
    cur = -hw - 0.09
    end_u = hw + 0.09
    for d0, d1 in door_cuts:
        if d0 > cur + 0.02:
            bf(mb_wall, "granite", cur, d0, Z_PLINTH - 0.02, Z_PLINTH + 0.075, 0.0, 0.125)
        cur = max(cur, d1)
    if cur < end_u - 0.02:
        bf(mb_wall, "granite", cur, end_u, Z_PLINTH - 0.02, Z_PLINTH + 0.075, 0.0, 0.125)

    # 2. First floor stucco wall (Z_PLINTH -> Z_F1_TOP)
    wall_with_holes("stucco", Z_PLINTH, Z_F1_TOP, -WALL_T, 0.0, openings)

    # 3. Second floor painted corrugated zinc wall (Z_F1_TOP -> Z_F2_TOP)
    wall_with_holes("zinc_wall", Z_F1_TOP, Z_F2_TOP, -WALL_T, 0.0, openings)

    # 4. Corner pilasters (Oregon pine painted cream — authentic Barrio Ingles corner boards!)
    for s in (-1, 1):
        px0 = s * (hw - 0.24) if s > 0 else -hw - 0.04
        px1 = hw + 0.04 if s > 0 else -hw + 0.24
        bf(mb_trim, "trim", px0, px1, Z_PLINTH + 0.07, Z_F1_TOP - 0.12, -0.02, 0.075)
        bf(mb_trim, "trim", px0, px1, Z_DECK_TOP, Z_F2_TOP, -0.02, 0.075)
        # Pilaster base & necking caps
        bf(mb_trim, "trim", px0 - 0.02, px1 + 0.02, Z_PLINTH + 0.07, Z_PLINTH + 0.26, -0.02, 0.105)
        bf(mb_trim, "trim", px0 - 0.02, px1 + 0.02, Z_F2_TOP - 0.22, Z_F2_TOP - 0.06, -0.02, 0.105)

    # 5. Belt course / inter-storey fascia molding
    bf(mb_trim, "trim", -hw - 0.08, hw + 0.08, Z_F1_TOP - 0.16, Z_F1_TOP - 0.04, -0.02, 0.11)
    bf(mb_trim, "trim", -hw - 0.10, hw + 0.10, Z_F1_TOP - 0.04, Z_F1_TOP + 0.12, -0.02, 0.16)
    bf(mb_trim, "flashing", -hw - 0.10, hw + 0.10, Z_F1_TOP + 0.12, Z_F1_TOP + 0.16, 0.0, 0.185)

    # 6. Upper frieze board & overhanging cornice band
    bf(mb_trim, "trim", -hw - 0.06, hw + 0.06, Z_F2_TOP - 0.36, Z_F2_TOP, -0.02, 0.065)
    bf(mb_trim, "trim", -hw - 0.09, hw + 0.09, Z_F2_TOP, Z_F2_TOP + 0.14, -0.04, 0.14)
    # Rafter-tail / Victorian modillion brackets under overhanging eaves
    n_mod = max(6, int(width / 0.68))
    for i in range(n_mod + 1):
        mu = -hw + i * (width / n_mod)
        bf(mb_trim, "trim", mu - 0.045, mu + 0.045, Z_F2_TOP - 0.28, Z_F2_TOP + 0.06, 0.04, 0.44)
        bf(mb_trim, "trim", mu - 0.055, mu + 0.055, Z_F2_TOP - 0.06, Z_F2_TOP + 0.06, 0.04, 0.56)

    # 7. Real recessed openings (windows, french doors, main/back doors, shutters)
    for h in openings:
        u, ow, z0, z1, kind = h["u"], h["w"], h["z0"], h["z1"], h["kind"]
        oh = z1 - z0
        u0, u1 = u - ow * 0.5, u + ow * 0.5
        is_door = kind in ("main_door", "back_door", "french_door")
        is_upper = z0 >= Z_F1_TOP

        # Interior dark backing plane deep inside the recess
        bf(mb_open, "interior", u0 - 0.02, u1 + 0.02, z0, z1, -0.27, -0.23)

        # Outer molded architrave casing (proud of wall!)
        cw = 0.135 if kind == "main_door" else 0.11
        cd = 0.085 if kind == "main_door" else 0.068
        bf(mb_trim, "trim", u0 - cw, u0 + 0.02, z0, z1 + 0.05, -0.03, cd)
        bf(mb_trim, "trim", u1 - 0.02, u1 + cw, z0, z1 + 0.05, -0.03, cd)
        # Window/door cornice hood (pediment-like projecting lintel)
        bf(mb_trim, "trim", u0 - cw - 0.04, u1 + cw + 0.04, z1, z1 + 0.13, -0.03, cd + 0.04)
        bf(mb_trim, "trim", u0 - cw - 0.09, u1 + cw + 0.09, z1 + 0.13, z1 + 0.22, -0.02, cd + 0.14)
        # Tiny flashing drip cap on top of hood (stops rain in Coquimbo!)
        bf(mb_det, "flashing", u0 - cw - 0.09, u1 + cw + 0.09, z1 + 0.22, z1 + 0.245, 0.0, cd + 0.155)
        # Decorative keystone / dentil under hood
        if kind == "main_door":
            for di in range(-4, 5):
                du = u + di * (ow + 0.26) / 9.0
                bf(mb_trim, "trim", du - 0.035, du + 0.035, z1 + 0.075, z1 + 0.13, cd + 0.03, cd + 0.085)
        else:
            bf(mb_trim, "trim", u - 0.065, u + 0.065, z1 + 0.02, z1 + 0.14, cd + 0.02, cd + 0.065)

        # Sill & apron (windows only)
        if not is_door:
            bf(mb_trim, "granite" if not is_upper else "trim", u0 - 0.14, u1 + 0.14, z0 - 0.095, z0 + 0.015, -0.22, 0.14)
            bf(mb_trim, "trim", u0 - 0.08, u1 + 0.08, z0 - 0.165, z0 - 0.095, -0.01, 0.065)
        else:
            # Granite threshold sill
            bf(mb_wall, "granite", u0 - 0.08, u1 + 0.08, z0 - 0.05, z0 + 0.03, -0.26, 0.09)

        if kind == "window":
            # Recessed Oregon pine outer box frame
            fw = 0.055
            bf(mb_open, "wood", u0, u0 + fw, z0, z1, -0.21, -0.09)
            bf(mb_open, "wood", u1 - fw, u1, z0, z1, -0.21, -0.09)
            bf(mb_open, "wood", u0, u1, z0, z0 + fw, -0.21, -0.09)
            bf(mb_open, "wood", u0, u1, z1 - fw, z1, -0.21, -0.09)
            # Double-hung sash: upper sash slightly forward (-0.13), lower slightly back (-0.18)
            zmid = (z0 + z1) * 0.5
            for (sa, sb, sd) in [(zmid - 0.02, z1 - fw, -0.135), (z0 + fw, zmid + 0.02, -0.185)]:
                bf(mb_open, "wood", u0 + fw, u1 - fw, sa, sa + 0.04, sd - 0.018, sd + 0.018)
                bf(mb_open, "wood", u0 + fw, u1 - fw, sb - 0.04, sb, sd - 0.018, sd + 0.018)
                bf(mb_open, "wood", u0 + fw, u0 + fw + 0.04, sa, sb, sd - 0.018, sd + 0.018)
                bf(mb_open, "wood", u1 - fw - 0.04, u1 - fw, sa, sb, sd - 0.018, sd + 0.018)
                # Muntin cross-bars (classic 2x2 per sash!)
                bf(mb_open, "wood", u - 0.016, u + 0.016, sa + 0.04, sb - 0.04, sd - 0.014, sd + 0.014)
                sm = (sa + sb) * 0.5
                bf(mb_open, "wood", u0 + fw + 0.04, u1 - fw - 0.04, sm - 0.015, sm + 0.015, sd - 0.014, sd + 0.014)
                # Glass pane
                bf(mb_open, "glass", u0 + fw + 0.035, u1 - fw - 0.035, sa + 0.035, sb - 0.035, sd - 0.006, sd + 0.006)

            # Louvered coastal green shutters (*postigos*) swung open flanking the window!
            if h.get("shutters", False):
                sw = ow * 0.42
                sd_open = 0.062
                skip_side = h.get("skip_shutter", 0)
                for sgn in (-1, 1):
                    if sgn == skip_side:
                        continue
                    # Hinge sits cleanly outside architrave casing
                    hu0 = u0 - 0.115 - sw if sgn < 0 else u1 + 0.115
                    hu1 = u0 - 0.115 if sgn < 0 else u1 + 0.115 + sw
                    # Frame stiles & rails
                    bf(mb_det, "shutter", hu0, hu1, z0 + 0.02, z0 + 0.095, 0.022, sd_open + 0.022)
                    bf(mb_det, "shutter", hu0, hu1, z1 - 0.095, z1 - 0.02, 0.022, sd_open + 0.022)
                    bf(mb_det, "shutter", hu0, hu0 + 0.07, z0 + 0.02, z1 - 0.02, 0.022, sd_open + 0.022)
                    bf(mb_det, "shutter", hu1 - 0.07, hu1, z0 + 0.02, z1 - 0.02, 0.022, sd_open + 0.022)
                    # Center rail
                    bf(mb_det, "shutter", hu0 + 0.06, hu1 - 0.06, zmid - 0.045, zmid + 0.045, 0.022, sd_open + 0.022)
                    # Louvered dark-recess backing + dense crisp horizontal slats
                    bf(mb_det, "shutter", hu0 + 0.068, hu1 - 0.068, z0 + 0.09, z1 - 0.09, 0.018, sd_open - 0.010)
                    n_slats = 20
                    for sl in range(n_slats):
                        sz = z0 + 0.135 + sl * ((oh - 0.27) / max(1, n_slats - 1))
                        if abs(sz - zmid) < 0.065:
                            continue
                        bf(mb_det, "shutter", hu0 + 0.072, hu1 - 0.072, sz - 0.011, sz + 0.011, 0.038, sd_open + 0.016)
                    # Subtle iron hinges on window edge + latch pin on outer bottom corner
                    hinge_u = hu1 - 0.025 if sgn < 0 else hu0 + 0.025
                    for hz in (z0 + 0.34, z1 - 0.34):
                        bf(mb_det, "iron", hinge_u - 0.04, hinge_u + 0.04, hz - 0.018, hz + 0.018, sd_open + 0.018, sd_open + 0.032)
                    du_latch = hu0 + 0.038 if sgn < 0 else hu1 - 0.038
                    bf(mb_det, "iron", du_latch - 0.014, du_latch + 0.014, z0 + 0.07, z0 + 0.17, sd_open + 0.022, sd_open + 0.040)

        elif kind == "french_door":
            # Tall glazed double-leaf balcony doors with transom above!
            zt = z1 - 0.56
            # Frame + transom bar
            bf(mb_open, "wood", u0, u0 + 0.055, z0, z1, -0.22, -0.09)
            bf(mb_open, "wood", u1 - 0.055, u1, z0, z1, -0.22, -0.09)
            bf(mb_open, "wood", u0, u1, z1 - 0.055, z1, -0.22, -0.09)
            bf(mb_open, "wood", u0, u1, zt - 0.045, zt + 0.045, -0.22, -0.075)
            # Transom glass + muntins
            bf(mb_open, "glass", u0 + 0.05, u1 - 0.05, zt + 0.04, z1 - 0.05, -0.14, -0.125)
            for ti in (-0.33, 0.0, 0.33):
                tu = u + ti * ow * 0.85
                bf(mb_open, "wood", tu - 0.014, tu + 0.014, zt + 0.04, z1 - 0.05, -0.145, -0.115)
            # Two door leaves
            for sgn in (-1, 1):
                la = u + 0.012 if sgn > 0 else u0 + 0.055
                lb = u1 - 0.055 if sgn > 0 else u - 0.012
                lm = (la + lb) * 0.5
                # Solid kick panel bottom 0.68 m
                bf(mb_open, "wood", la, lb, z0 + 0.03, z0 + 0.68, -0.175, -0.115)
                bf(mb_open, "wood", la + 0.08, lb - 0.08, z0 + 0.14, z0 + 0.58, -0.115, -0.095)
                # Stiles & top rail
                bf(mb_open, "wood", la, la + 0.075, z0 + 0.68, zt - 0.04, -0.17, -0.115)
                bf(mb_open, "wood", lb - 0.075, lb, z0 + 0.68, zt - 0.04, -0.17, -0.115)
                bf(mb_open, "wood", la, lb, zt - 0.12, zt - 0.04, -0.17, -0.115)
                # Glazing divided into 3 tall rows
                bf(mb_open, "glass", la + 0.07, lb - 0.07, z0 + 0.68, zt - 0.11, -0.15, -0.135)
                for r in (1, 2):
                    rz = z0 + 0.68 + r * (zt - 0.11 - (z0 + 0.68)) / 3.0
                    bf(mb_open, "wood", la + 0.07, lb - 0.07, rz - 0.016, rz + 0.016, -0.155, -0.125)
                bf(mb_open, "wood", lm - 0.014, lm + 0.014, z0 + 0.68, zt - 0.11, -0.155, -0.125)
                # Brass lever handle
                hu = u + sgn * 0.065
                bf(mb_det, "brass", hu - 0.018, hu + 0.018, z0 + 1.02, z0 + 1.18, -0.115, -0.08)

        elif kind in ("main_door", "back_door"):
            zt = z1 - (0.68 if kind == "main_door" else 0.52)
            # Deep jamb frame
            bf(mb_open, "wood", u0, u0 + 0.07, z0, z1, -0.25, -0.04)
            bf(mb_open, "wood", u1 - 0.07, u1, z0, z1, -0.25, -0.04)
            bf(mb_open, "wood", u0, u1, z1 - 0.07, z1, -0.25, -0.04)
            bf(mb_open, "wood", u0, u1, zt - 0.055, zt + 0.055, -0.24, -0.025)
            # Glazed fanlight transom
            bf(mb_open, "glass", u0 + 0.07, u1 - 0.07, zt + 0.05, z1 - 0.07, -0.15, -0.13)
            for ti in (-0.30, 0.0, 0.30):
                tu = u + ti * ow * 0.85
                bf(mb_open, "wood", tu - 0.018, tu + 0.018, zt + 0.05, z1 - 0.07, -0.155, -0.12)
            # Heavy paneled Oregon pine double doors
            for sgn in (-1, 1):
                la = u + 0.015 if sgn > 0 else u0 + 0.07
                lb = u1 - 0.07 if sgn > 0 else u - 0.015
                bf(mb_open, "wood", la, lb, z0 + 0.02, zt - 0.05, -0.21, -0.13)
                # Raised chamfered panels (bottom & upper)
                pw_pad = 0.11
                bf(mb_open, "wood", la + pw_pad, lb - pw_pad, z0 + 0.22, z0 + 0.96, -0.13, -0.095)
                bf(mb_open, "wood", la + pw_pad, lb - pw_pad, z0 + 1.18, zt - 0.24, -0.13, -0.095)
                # Brass kickplate at bottom
                bf(mb_det, "brass", la + 0.04, lb - 0.04, z0 + 0.04, z0 + 0.20, -0.132, -0.118)
                # Brass vertical pull bar + escutcheon
                hu = u + sgn * 0.085
                bf(mb_det, "brass", hu - 0.022, hu + 0.022, z0 + 1.00, z0 + 1.32, -0.125, -0.09)
                bf(mb_det, "brass", hu - 0.014, hu + 0.014, z0 + 1.06, z0 + 1.26, -0.09, -0.055)
            # Granite entrance steps + coach lanterns
            if kind == "main_door":
                bf(mb_wall, "granite", u0 - 0.52, u1 + 0.52, Z_GROUND, 0.14, 0.0, 1.02)
                bf(mb_wall, "granite", u0 - 0.38, u1 + 0.38, 0.14, 0.28, 0.0, 0.62)
                for sgn in (-1, 1):
                    lu = u + sgn * (ow * 0.5 + 0.35)
                    build_coach_lantern(mb_det, origin, axis_u, axis_n, lu, 2.68, 0.01)
                # Subtle heritage brass plaque (no fabricated text)
                bf(mb_det, "brass", u + ow * 0.5 + 0.22, u + ow * 0.5 + 0.48, 1.58, 1.80, 0.005, 0.032)
            else:
                bf(mb_wall, "granite", u0 - 0.30, u1 + 0.30, Z_GROUND, 0.16, 0.0, 0.68)
                build_coach_lantern(mb_det, origin, axis_u, axis_n, u + ow * 0.5 + 0.34, 2.45, 0.02)
                # Sloped zinc rain hood over rear service door
                au = Vector(axis_u).normalized()
                an = Vector(axis_n).normalized()
                az = Vector((0, 0, 1))
                base_o = Vector(origin)
                hw_h = ow * 0.5 + 0.38
                p0 = base_o + au * (u - hw_h) + az * (z1 + 0.38) + an * 0.0
                p1 = base_o + au * (u + hw_h) + az * (z1 + 0.38) + an * 0.0
                p2 = base_o + au * (u + hw_h) + az * (z1 + 0.04) + an * 0.98
                p3 = base_o + au * (u - hw_h) + az * (z1 + 0.04) + an * 0.98
                mb_det.sloped_quad("zinc_roof", p0, p1, p2, p3, u_dir=au, uv_scale=1.0)
                mb_det.sloped_quad("wood", p3 - az * 0.04, p2 - az * 0.04, p1 - az * 0.04, p0 - az * 0.04, u_dir=au, uv_scale=1.0)
                for sgn in (-1, 1):
                    su = u + sgn * (hw_h - 0.12)
                    pa = base_o + au * su + az * (z1 - 0.45) + an * 0.02
                    pb = base_o + au * su + az * (z1 + 0.05) + an * 0.85
                    mb_det.cyl("iron", pa, pb, 0.022, segs=6)

    # 8. Cast-iron foundation air vents along the stone plinth (ground-floor windows ONLY!)
    for h in openings:
        if h["kind"] == "window" and h["z0"] < Z_F1_TOP:
            u = h["u"]
            # Granite surround frame + recessed dark backing + lighter galvanized louver slats
            bf(mb_trim, "granite", u - 0.29, u + 0.29, 0.24, 0.56, 0.05, 0.11)
            bf(mb_open, "interior", u - 0.22, u + 0.22, 0.29, 0.51, 0.07, 0.115)
            for vi in range(-2, 3):
                bf(mb_det, "flashing", u - 0.21, u + 0.21, 0.40 + vi * 0.038 - 0.009, 0.40 + vi * 0.038 + 0.009, 0.095, 0.126)
            bf(mb_det, "flashing", u - 0.23, u - 0.20, 0.28, 0.52, 0.095, 0.126)
            bf(mb_det, "flashing", u + 0.20, u + 0.23, 0.28, 0.52, 0.095, 0.126)

def build_coach_lantern(mb_det, origin, axis_u, axis_n, u, z, d_wall):
    au = Vector(axis_u).normalized()
    an = Vector(axis_n).normalized()
    az = Vector((0, 0, 1))
    o = Vector(origin) + au * u + az * z
    # Wall plate & arm
    mb_det.box_frame("iron", u - 0.06, u + 0.06, z - 0.12, z + 0.12, d_wall - 0.01, d_wall + 0.03, origin, axis_u, axis_n)
    p_base = o + an * (d_wall + 0.02)
    p_tip = o + an * (d_wall + 0.28)
    mb_det.cyl("iron", p_base, p_tip, 0.018, segs=6)
    mb_det.cyl("iron", p_base - az * 0.11, p_tip - az * 0.02, 0.013, segs=6)
    # Lantern body (glow core + iron cage + pyramid cap)
    lc = p_tip + az * 0.12
    mb_det.cyl("iron", lc - az * 0.14, lc - az * 0.09, 0.075, 0.095, segs=6)
    mb_det.cyl("lantern_glow", lc - az * 0.09, lc + az * 0.10, 0.068, 0.088, segs=6)
    mb_det.cyl("iron", lc + az * 0.10, lc + az * 0.20, 0.125, 0.02, segs=6)
    mb_det.cyl("iron", lc + az * 0.20, lc + az * 0.26, 0.02, 0.008, segs=6)

def build_verandah_and_portico(mb_trim, mb_det, mb_roof):
    """
    Signature Barrio Ingles running balcony (Casa Vincens style) across the full front (-Y)
    plus corner wraps along the front bay of West (-X) and East (+X),
    and a 3-bay central covered portico with slender turned columns, fretwork & sloped zinc canopy.
    """
    x0, x1 = -HW - SIDE_VER_PROJ, HW + SIDE_VER_PROJ
    yf_in = -HD
    yf_out = -HD - VER_PROJ
    ys_back = SIDE_VER_END

    # Front full-width balcony slab (deck planks + cream fascia molding)
    mb_det.box("deck", (0.0, (yf_in + yf_out) * 0.5, Z_DECK_TOP - 0.04), (x1 - x0, VER_PROJ, 0.08), uv_scale=1.0)
    mb_trim.box("trim", (0.0, (yf_in + yf_out) * 0.5, Z_DECK_BOT + 0.04), (x1 - x0, VER_PROJ - 0.04, 0.08))
    # Molded fascia skirt along front & short wrap ends
    mb_trim.box("trim", (0.0, yf_out - 0.02, (Z_DECK_BOT + Z_DECK_TOP) * 0.5), (x1 - x0 + 0.08, 0.055, 0.22))
    mb_trim.box("trim", (0.0, yf_out - 0.045, Z_DECK_TOP - 0.015), (x1 - x0 + 0.12, 0.06, 0.06))

    # Side corner wraps (-X and +X, extending from front wall corner to ys_back)
    side_len = ys_back - yf_in
    for sgn in (-1, 1):
        cx = sgn * (HW + SIDE_VER_PROJ * 0.5)
        ox = sgn * (HW + SIDE_VER_PROJ)
        mb_det.box("deck", (cx, (yf_in + ys_back) * 0.5, Z_DECK_TOP - 0.04), (SIDE_VER_PROJ, side_len, 0.08))
        mb_trim.box("trim", (cx, (yf_in + ys_back) * 0.5, Z_DECK_BOT + 0.04), (SIDE_VER_PROJ - 0.04, side_len, 0.08))
        mb_trim.box("trim", (ox + sgn * 0.02, (yf_out + ys_back) * 0.5, (Z_DECK_BOT + Z_DECK_TOP) * 0.5),
                    (0.055, ys_back - yf_out + 0.04, 0.22))
        mb_trim.box("trim", (cx, ys_back + 0.02, (Z_DECK_BOT + Z_DECK_TOP) * 0.5), (SIDE_VER_PROJ + 0.08, 0.055, 0.22))

    # Pier positions along front facade (between the 7 bays, avoiding windows!)
    pier_xs = [-HW - SIDE_VER_PROJ + 0.09, -HW + 0.20]
    for i in range(BAY_N_LONG - 1):
        pier_xs.append((BAY_XS[i] + BAY_XS[i + 1]) * 0.5)
    pier_xs.extend([HW - 0.20, HW + SIDE_VER_PROJ - 0.09])

    # Curved/stepped corbel brackets underneath front balcony
    for px in pier_xs:
        if abs(px) > HW:
            continue
        # Sculpted stepped timber corbel + compact iron scroll brace staying clear of shutters!
        mb_trim.box("trim", (px, yf_in - 0.48, Z_DECK_BOT - 0.10), (0.12, 0.94, 0.14))
        mb_trim.box("trim", (px, yf_in - 0.32, Z_DECK_BOT - 0.23), (0.11, 0.62, 0.13))
        mb_trim.box("trim", (px, yf_in - 0.14, Z_DECK_BOT - 0.36), (0.10, 0.28, 0.14))
        mb_det.cyl("iron", (px, yf_in - 0.02, Z_DECK_BOT - 0.52), (px, yf_out + 0.18, Z_DECK_BOT - 0.10), 0.020, segs=6)
    # Side wrap brackets (compact corbels aligned cleanly on wall piers)
    for sgn in (-1, 1):
        for py in (yf_in + 0.25, (yf_in + ys_back) * 0.5, ys_back - 0.12):
            bx = sgn * HW
            mb_trim.box("trim", (bx + sgn * 0.44, py, Z_DECK_BOT - 0.10), (0.86, 0.12, 0.14))
            mb_trim.box("trim", (bx + sgn * 0.28, py, Z_DECK_BOT - 0.23), (0.54, 0.11, 0.13))
            mb_det.cyl("iron", (bx + sgn * 0.02, py, Z_DECK_BOT - 0.48), (bx + sgn * (SIDE_VER_PROJ - 0.14), py, Z_DECK_BOT - 0.10), 0.019, segs=6)

    # Two grand ground-floor porch columns flanking the front entrance steps!
    portico_xs = [pier_xs[3], pier_xs[4], pier_xs[5], pier_xs[6]] #Wait: let's compute exact indices safely!
    # pier_xs has: 0=outerL, 1=wallCornerL, 2=b01, 3=b12, 4=b23, 5=b34, 6=b45, 7=b56, 8=wallCornerR, 9=outerR
    door_col_xs = [pier_xs[4], pier_xs[5]] # flanking bay 3 (main door)!
    for cx in door_col_xs:
        cy = yf_out + 0.12
        # Stone plinth pedestal
        mb_trim.box("granite", (cx, cy, 0.26), (0.34, 0.34, 0.52))
        mb_trim.box("trim", (cx, cy, 0.55), (0.38, 0.38, 0.06))
        # Tapered timber column
        mb_trim.cyl("trim", (cx, cy, 0.58), (cx, cy, Z_DECK_BOT - 0.14), 0.11, 0.092, segs=12)
        mb_trim.box("trim", (cx, cy, Z_DECK_BOT - 0.08), (0.30, 0.30, 0.12))

    # Upper balustrade along full front + both wraps
    Z_RAIL_BOT = Z_DECK_TOP + 0.12
    Z_RAIL_TOP = Z_DECK_TOP + 1.02

    def rail_run(p0, p1, add_end_posts=True):
        p0, p1 = Vector(p0), Vector(p1)
        vec = p1 - p0
        L = vec.length
        if L < 0.2:
            return
        mid = (p0 + p1) * 0.5
        ang = math.atan2(vec.y, vec.x)
        rot = Matrix.Rotation(ang, 3, 'Z')
        mb_trim.box("trim", (mid.x, mid.y, Z_RAIL_BOT), (L, 0.075, 0.065), rot=rot.to_euler())
        mb_trim.box("trim", (mid.x, mid.y, Z_RAIL_TOP), (L, 0.115, 0.075), rot=rot.to_euler())
        # Crisp wrought-iron / timber vertical balusters every 0.16 m
        n_b = max(2, int(L / 0.16))
        for i in range(1, n_b):
            t = i / n_b
            bp = p0.lerp(p1, t)
            # Mix slender dark iron balusters with subtle brass collar feel -> super crisp silhouette!
            mb_det.box("iron", (bp.x, bp.y, (Z_RAIL_BOT + Z_RAIL_TOP) * 0.5), (0.026, 0.026, Z_RAIL_TOP - Z_RAIL_BOT - 0.04))
            if i % 3 == 0:
                mb_det.box("iron", (bp.x, bp.y, Z_RAIL_BOT + 0.45), (0.052, 0.052, 0.052))

    # Front rail runs split by main posts
    fy = yf_out + 0.09
    for a, b in zip(pier_xs[:-1], pier_xs[1:]):
        rail_run((a, fy, 0), (b, fy, 0))
    for px in pier_xs:
        mb_trim.box("trim", (px, fy, Z_DECK_TOP + 0.56), (0.135, 0.135, 1.12))
        mb_trim.box("trim", (px, fy, Z_DECK_TOP + 1.15), (0.17, 0.17, 0.06))
        # Subtle brass ball finial on corner & portico posts
        if px in (pier_xs[0], pier_xs[3], pier_xs[6], pier_xs[9]):
            mb_det.cyl("brass", (px, fy, Z_DECK_TOP + 1.18), (px, fy, Z_DECK_TOP + 1.29), 0.032, 0.012, segs=8)

    # Side wrap rail runs
    for sgn in (-1, 1):
        sx = sgn * (HW + SIDE_VER_PROJ - 0.09)
        rail_run((sx, fy, 0), (sx, ys_back - 0.09, 0))
        rail_run((sx, ys_back - 0.09, 0), (sgn * (HW + 0.04), ys_back - 0.09, 0))
        mb_trim.box("trim", (sx, ys_back - 0.09, Z_DECK_TOP + 0.56), (0.135, 0.135, 1.12))
        mb_trim.box("trim", (sx, ys_back - 0.09, Z_DECK_TOP + 1.15), (0.17, 0.17, 0.06))

    # Central 3-bay verandah canopy portico (breaks box silhouette dramatically!)
    port_x0 = pier_xs[3] - 0.22
    port_x1 = pier_xs[6] + 0.22
    port_cols = [pier_xs[3], pier_xs[4], pier_xs[5], pier_xs[6]]
    Z_COL_TOP = 7.50
    for cx in port_cols:
        # Slender turned Victorian column resting on deck pier
        mb_trim.box("trim", (cx, fy, Z_DECK_TOP + 0.12), (0.19, 0.19, 0.24))
        mb_trim.cyl("trim", (cx, fy, Z_DECK_TOP + 1.14), (cx, fy, Z_COL_TOP - 0.18), 0.072, 0.06, segs=10)
        mb_trim.box("trim", (cx, fy, Z_COL_TOP - 0.10), (0.20, 0.20, 0.10))
        mb_trim.box("trim", (cx, fy, Z_COL_TOP - 0.02), (0.24, 0.24, 0.08))
    # Portico eaves beam + scalloped Victorian fretwork corner brackets
    mb_trim.box("trim", (0.0, fy, Z_COL_TOP + 0.09), (port_x1 - port_x0, 0.16, 0.18))
    for a, b in zip(port_cols[:-1], port_cols[1:]):
        for (px, sgn) in ((a, 1), (b, -1)):
            # Diagonal fretwork brace
            mb_det.cyl("trim", (px + sgn * 0.05, fy, Z_COL_TOP - 0.42), (px + sgn * 0.46, fy, Z_COL_TOP + 0.02), 0.028, segs=6)
    # Side return fascia beams of portico back to wall
    for cx in (port_cols[0], port_cols[-1]):
        mb_trim.box("trim", (cx, (fy + yf_in) * 0.5, Z_COL_TOP + 0.09), (0.14, abs(yf_in - fy), 0.16))
    # Sloped corrugated zinc canopy roof over the 3-bay central portico
    z_top_wall = 7.98
    z_bot_front = 7.56
    p0 = (port_x0 - 0.12, yf_in + 0.02, z_top_wall)
    p1 = (port_x1 + 0.12, yf_in + 0.02, z_top_wall)
    p2 = (port_x1 + 0.12, yf_out - 0.14, z_bot_front)
    p3 = (port_x0 - 0.12, yf_out - 0.14, z_bot_front)
    mb_roof.sloped_quad("zinc_roof", p3, p2, p1, p0, u_dir=(1, 0, 0), uv_scale=1.0)
    # Soffit underside + front drip trim + flashing against wall
    mb_trim.sloped_quad("trim",
        (p0[0], p0[1], p0[2] - 0.045), (p1[0], p1[1], p1[2] - 0.045),
        (p2[0], p2[1], p2[2] - 0.045), (p3[0], p3[1], p3[2] - 0.045), u_dir=(1, 0, 0))
    mb_det.box("flashing", (0.0, yf_out - 0.14, z_bot_front - 0.02), (port_x1 - port_x0 + 0.28, 0.05, 0.09))
    mb_det.box("flashing", (0.0, yf_in - 0.02, z_top_wall + 0.04), (port_x1 - port_x0 + 0.26, 0.05, 0.10))

def build_roof_and_mirador(mb_roof, mb_trim, mb_det, mb_open):
    """
    Hipped corrugated-zinc roof with overhanging soffits, gutters, corner downspouts,
    two weathered brick chimneys, and an iconic Barrio Ingles glazed lookout mirador!
    """
    ew = HW + OVERHANG   # 12.17 m
    ed = HD + OVERHANG   # 6.37 m
    rx = ew - ed         # 5.80 m ridge half-length

    # Flat boxed soffit closing overhang underside cleanly
    mb_trim.box("trim", (0, 0, Z_F2_TOP + 0.10), (ew * 2, ed * 2, 0.12))
    # Fascia board around eaves perimeter
    mb_trim.box("trim", (0, -ed, Z_EAVES - 0.08), (ew * 2 + 0.06, 0.08, 0.28))
    mb_trim.box("trim", (0, ed, Z_EAVES - 0.08), (ew * 2 + 0.06, 0.08, 0.28))
    mb_trim.box("trim", (-ew, 0, Z_EAVES - 0.08), (0.08, ed * 2 + 0.06, 0.28))
    mb_trim.box("trim", (ew, 0, Z_EAVES - 0.08), (0.08, ed * 2 + 0.06, 0.28))

    # Hipped roof 4 slopes (corrugations run cleanly down every slope!)
    sw = (-ew, -ed, Z_EAVES)
    se = (ew, -ed, Z_EAVES)
    ne = (ew, ed, Z_EAVES)
    nw = (-ew, ed, Z_EAVES)
    rl = (-rx, 0.0, Z_RIDGE)
    rr = (rx, 0.0, Z_RIDGE)

    mb_roof.sloped_quad("zinc_roof", sw, se, rr, rl, u_dir=(1, 0, 0), uv_scale=1.0)  # front slope
    mb_roof.sloped_quad("zinc_roof", ne, nw, rl, rr, u_dir=(1, 0, 0), uv_scale=1.0)  # back slope
    mb_roof.face("zinc_roof", (nw, sw, rl),
                 uv_coords=[(nw[1], 0.0), (sw[1], 0.0), (0.0, math.hypot(ed, Z_RIDGE - Z_EAVES))])
    mb_roof.face("zinc_roof", (se, ne, rr),
                 uv_coords=[(se[1], 0.0), (ne[1], 0.0), (0.0, math.hypot(ed, Z_RIDGE - Z_EAVES))])

    # Solid inner roof cap seal so zero sky peeks from below
    mb_roof.face("flashing", (sw, nw, ne, se))

    # Raised galvanized ridge cap & 4 hip flashing caps
    mb_det.cyl("flashing", rl, rr, 0.095, segs=6)
    for corner, rpt in ((sw, rl), (nw, rl), (se, rr), (ne, rr)):
        mb_det.cyl("flashing", corner, rpt, 0.075, segs=6)

    # Half-round eaves gutters + 4 corner downspouts down into stone plinth
    g_off = 0.095
    gz = Z_EAVES - 0.14
    mb_det.cyl("flashing", (-ew - g_off, -ed - g_off, gz), (ew + g_off, -ed - g_off, gz), 0.075, segs=8)
    mb_det.cyl("flashing", (-ew - g_off, ed + g_off, gz), (ew + g_off, ed + g_off, gz), 0.075, segs=8)
    mb_det.cyl("flashing", (-ew - g_off, -ed - g_off, gz), (-ew - g_off, ed + g_off, gz), 0.075, segs=8)
    mb_det.cyl("flashing", (ew + g_off, -ed - g_off, gz), (ew + g_off, ed + g_off, gz), 0.075, segs=8)

    for sx in (-1, 1):
        # Front downspouts sit cleanly right behind the side corner wrap (zero balcony collision!)
        # Rear downspouts sit neatly at the back corners.
        for (dx, dy, gx, gy) in [
            (sx * (HW + 0.09), -1.58, sx * (ew + 0.04), -1.58),
            (sx * (HW - 0.08), HD + 0.12, sx * (ew - 0.12), ed + 0.05),
        ]:
            mb_det.cyl("flashing", (gx, gy, gz), (dx, dy, Z_F2_TOP - 0.10), 0.050, segs=8)
            mb_det.cyl("flashing", (dx, dy, Z_GROUND + 0.06), (dx, dy, Z_F2_TOP - 0.10), 0.050, segs=8)
            for sz in (1.4, 3.0, 4.7, 6.4, 7.9):
                mb_det.box("iron", (dx, dy, sz), (0.13, 0.13, 0.045))

    # Two weathered brick chimneys on the rear roof slope
    for cx in (-6.8, 6.8):
        cy = 2.0
        mb_det.box("brick", (cx, cy, 11.20), (0.95, 0.95, 2.35), uv_scale=1.0)
        # Stepped corbel cap
        mb_det.box("brick", (cx, cy, 12.42), (1.12, 1.12, 0.18))
        mb_trim.box("granite", (cx, cy, 12.56), (1.18, 1.18, 0.10))
        # Twin terracotta flue pots + iron cap
        for px_off in (-0.22, 0.22):
            mb_det.cyl("brick", (cx + px_off, cy, 12.60), (cx + px_off, cy, 12.98), 0.145, 0.12, segs=10)
            mb_det.cyl("brick", (cx + px_off, cy, 12.94), (cx + px_off, cy, 13.02), 0.155, 0.145, segs=10)

    # ---- HERO SILHOUETTE: Barrio Ingles Mirador / Lookout Cupola ----
    # Sits centered on the ridge so captains & merchants could watch ships enter Coquimbo bay!
    mw = 1.65  # half-width -> 3.30 x 3.30 m cupola
    z_m_base = 10.25  # sinks cleanly inside hipped roof slope
    z_m_sill = 11.22
    z_m_head = 12.48
    z_m_eaves = 12.78
    z_m_peak = 13.95

    # Cupola skirt (painted corrugated zinc matching 2nd floor!)
    mb_trim.box("zinc_wall", (0, 0, (z_m_base + z_m_sill) * 0.5), (mw * 2, mw * 2, z_m_sill - z_m_base))
    mb_det.box("flashing", (0, 0, z_m_sill - 0.55), (mw * 2 + 0.16, mw * 2 + 0.16, 0.08))
    # Molded sill skirt
    mb_trim.box("trim", (0, 0, z_m_sill), (mw * 2 + 0.20, mw * 2 + 0.20, 0.12))
    # Corner timber pilasters
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb_trim.box("trim", (sx * mw, sy * mw, (z_m_sill + z_m_head) * 0.5), (0.28, 0.28, z_m_head - z_m_sill))
    # Dark interior box inside cupola
    mb_open.box("interior", (0, 0, (z_m_sill + z_m_head) * 0.5), (mw * 1.65, mw * 1.65, z_m_head - z_m_sill - 0.08))
    # 3-pane glazed coastal lookout windows on ALL 4 sides
    for side in range(4):
        ang = side * math.pi * 0.5
        au = (math.cos(ang), math.sin(ang), 0.0)
        an = (math.sin(ang), -math.cos(ang), 0.0)
        o_m = (an[0] * (mw - 0.02), an[1] * (mw - 0.02), 0.0)
        # Glass band
        mb_open.box_frame("glass", -mw + 0.14, mw - 0.14, z_m_sill + 0.08, z_m_head - 0.04, -0.05, -0.02, o_m, au, an)
        # Mullions (3 bays wide + horizontal transom)
        for mu in (-0.50, 0.50):
            mb_open.box_frame("wood", mu - 0.04, mu + 0.04, z_m_sill + 0.06, z_m_head, -0.07, 0.02, o_m, au, an)
        mb_open.box_frame("wood", -mw + 0.12, mw - 0.12, z_m_head - 0.34, z_m_head - 0.27, -0.065, 0.02, o_m, au, an)
        # Small cornice brackets
        for mu in (-1.35, -0.50, 0.50, 1.35):
            mb_trim.box_frame("trim", mu - 0.045, mu + 0.045, z_m_head - 0.02, z_m_eaves - 0.08, 0.02, 0.36, o_m, au, an)

    # Mirador overhanging eaves cornice
    m_oh = mw + 0.42
    mb_trim.box("trim", (0, 0, (z_m_head + z_m_eaves) * 0.5), (m_oh * 2, m_oh * 2, z_m_eaves - z_m_head))
    # Steep pyramidal zinc roof
    msw = (-m_oh, -m_oh, z_m_eaves)
    mse = (m_oh, -m_oh, z_m_eaves)
    mne = (m_oh, m_oh, z_m_eaves)
    mnw = (-m_oh, m_oh, z_m_eaves)
    pk = (0.0, 0.0, z_m_peak)
    for a, b, u_d in ((msw, mse, (1, 0, 0)), (mse, mne, (0, 1, 0)), (mne, mnw, (-1, 0, 0)), (mnw, msw, (0, -1, 0))):
        mb_roof.face("zinc_roof", (a, b, pk), uv_coords=[(0.0, 0.0), (m_oh * 2, 0.0), (m_oh, math.hypot(m_oh, z_m_peak - z_m_eaves))])
        mb_det.cyl("flashing", a, pk, 0.048, segs=6)
    # Turned iron & aged-brass finial spire
    mb_det.cyl("flashing", (0, 0, z_m_peak - 0.05), (0, 0, z_m_peak + 0.16), 0.16, 0.05, segs=8)
    mb_det.cyl("brass", (0, 0, z_m_peak + 0.16), (0, 0, z_m_peak + 0.32), 0.095, 0.095, segs=10)
    mb_det.cyl("iron", (0, 0, z_m_peak + 0.32), (0, 0, z_m_peak + 0.88), 0.028, 0.008, segs=8)
    # Tiny iron weathervane crossbar
    mb_det.cyl("iron", (-0.34, 0, z_m_peak + 0.60), (0.34, 0, z_m_peak + 0.60), 0.012, segs=6)
    mb_det.cyl("iron", (0, -0.34, z_m_peak + 0.60), (0, 0.34, z_m_peak + 0.60), 0.012, segs=6)

def build_teologia_1950():
    reset_scene()
    M = build_materials()

    mb_wall = MeshBuilder("Teologia1950_Walls", M, "Shell")
    mb_trim = MeshBuilder("Teologia1950_Trim", M, "Trim")
    mb_open = MeshBuilder("Teologia1950_Openings", M, "Openings")
    mb_det = MeshBuilder("Teologia1950_Details", M, "Details")
    mb_roof = MeshBuilder("Teologia1950_Roof", M, "Roof")

    # Closed inner ground slab & ceiling floor slab so zero gaps exist from any low angle
    mb_wall.box("stone", (0, 0, 0.08), (W - 0.08, D - 0.08, 0.16))
    mb_wall.box("wood", (0, 0, Z_F1_TOP - 0.05), (W - 0.25, D - 0.25, 0.12))

    # --- 1. Front facade (-Y in Blender -> +Z in Unity, 7 symmetrical bays) ---
    front_ops = []
    for i, u in enumerate(BAY_XS):
        if i == 3:
            front_ops.append(dict(u=u, w=2.12, z0=0.28, z1=3.86, kind="main_door", shutters=False))
        else:
            skip = 1 if i == 2 else (-1 if i == 4 else 0)
            front_ops.append(dict(u=u, w=1.48, z0=1.18, z1=3.58, kind="window", shutters=True, skip_shutter=skip))
        # Upper floor: tall French balcony doors onto the Barrio Ingles verandah!
        front_ops.append(dict(u=u, w=1.54, z0=Z_DECK_TOP + 0.02, z1=7.48, kind="french_door", shutters=False))
    build_wall_elevation(mb_wall, mb_trim, mb_open, mb_det,
                         origin=(0.0, -HD, 0.0), axis_u=(1, 0, 0), axis_n=(0, -1, 0),
                         width=W, openings=front_ops, is_front=True)

    # --- 2. Back facade (+Y in Blender -> -Z in Unity, 7 symmetrical bays) ---
    back_ops = []
    for i, u in enumerate(BAY_XS):
        if i == 3:
            back_ops.append(dict(u=-u, w=1.68, z0=0.16, z1=3.48, kind="back_door", shutters=False))
        else:
            back_ops.append(dict(u=-u, w=1.44, z0=1.18, z1=3.50, kind="window", shutters=True))
        back_ops.append(dict(u=-u, w=1.40, z0=5.28, z1=7.45, kind="window", shutters=True))
    build_wall_elevation(mb_wall, mb_trim, mb_open, mb_det,
                         origin=(0.0, HD, 0.0), axis_u=(-1, 0, 0), axis_n=(0, 1, 0),
                         width=W, openings=back_ops, is_back=True)

    # --- 3. West side facade (-X, 3 symmetrical bays; front-most bay gets French door to corner wrap!) ---
    west_ops = []
    for i, y in enumerate(BAY_YS):
        # Viewing -X from outside: left-to-right is +Y -> -Y
        u = -y
        west_ops.append(dict(u=u, w=1.44, z0=1.18, z1=3.52, kind="window", shutters=True))
        if y < -1.8:
            west_ops.append(dict(u=u, w=1.48, z0=Z_DECK_TOP + 0.02, z1=7.48, kind="french_door", shutters=False))
        else:
            west_ops.append(dict(u=u, w=1.40, z0=5.28, z1=7.45, kind="window", shutters=True))
    build_wall_elevation(mb_wall, mb_trim, mb_open, mb_det,
                         origin=(-HW, 0.0, 0.0), axis_u=(0, -1, 0), axis_n=(-1, 0, 0),
                         width=D, openings=west_ops, is_side=True)

    # --- 4. East side facade (+X, 3 symmetrical bays; front-most bay gets French door to corner wrap!) ---
    east_ops = []
    for i, y in enumerate(BAY_YS):
        # Viewing +X from outside: left-to-right is -Y -> +Y
        u = y
        east_ops.append(dict(u=u, w=1.44, z0=1.18, z1=3.52, kind="window", shutters=True))
        if y < -1.8:
            east_ops.append(dict(u=u, w=1.48, z0=Z_DECK_TOP + 0.02, z1=7.48, kind="french_door", shutters=False))
        else:
            east_ops.append(dict(u=u, w=1.40, z0=5.28, z1=7.45, kind="window", shutters=True))
    build_wall_elevation(mb_wall, mb_trim, mb_open, mb_det,
                         origin=(HW, 0.0, 0.0), axis_u=(0, 1, 0), axis_n=(1, 0, 0),
                         width=D, openings=east_ops, is_side=True)

    # --- 5. Running Verandah & Central 3-Bay Portico ---
    build_verandah_and_portico(mb_trim, mb_det, mb_roof)

    # --- 6. Hipped Corrugated Zinc Roof, Gutters, Downspouts, Chimneys & Mirador ---
    build_roof_and_mirador(mb_roof, mb_trim, mb_det, mb_open)

    objs = [mb.finalize() for mb in (mb_wall, mb_trim, mb_open, mb_det, mb_roof)]

    # Ground plane for lighting context (marked in separate Preview collection)
    bpy.ops.mesh.primitive_plane_add(size=120, location=(0, 0, -0.005))
    g = bpy.context.active_object
    g.name = "Preview_Ground"
    link_obj(g, "Preview")
    g_mat, g_nt, g_bsdf, g_tc = new_pbr_mat("Mat_Preview_Cobble")
    vor = g_nt.nodes.new("ShaderNodeTexBrick")
    vor.inputs["Scale"].default_value = 3.2
    vor.inputs["Mortar Size"].default_value = 0.04
    vor.inputs["Brick Width"].default_value = 0.32
    vor.inputs["Row Height"].default_value = 0.18
    vor.inputs["Color1"].default_value = (0.12, 0.118, 0.115, 1.0)
    vor.inputs["Color2"].default_value = (0.085, 0.082, 0.079, 1.0)
    vor.inputs["Mortar"].default_value = (0.09, 0.088, 0.085, 1.0)
    g_nt.links.new(g_tc.outputs["Object"], vor.inputs["Vector"])
    g_nt.links.new(vor.outputs["Color"], g_bsdf.inputs["Base Color"])
    gb = g_nt.nodes.new("ShaderNodeBump")
    gb.inputs["Strength"].default_value = 0.35
    g_nt.links.new(vor.outputs["Fac"], gb.inputs["Height"])
    g_nt.links.new(gb.outputs["Normal"], g_bsdf.inputs["Normal"])
    set_sock(g_bsdf, "Roughness", 0.88)
    g.data.materials.append(g_mat)

    # Lighting: bright coastal Coquimbo late-afternoon sun + sky gradient (Nishita sky!)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 48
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
    if hasattr(sky, "sun_elevation"):
        sky.sun_elevation = math.radians(23)
    if hasattr(sky, "sun_rotation"):
        sky.sun_rotation = math.radians(142)  # warm angled raking coastal sun across front (-Y) & side!
    if hasattr(sky, "air_density"):
        sky.air_density = 1.15
    if hasattr(sky, "dust_density"):
        sky.dust_density = 1.3
    bg = wt.nodes.new("ShaderNodeBackground")
    bg.inputs[1].default_value = 0.42
    wout = wt.nodes.new("ShaderNodeOutputWorld")
    wt.links.new(sky.outputs[0], bg.inputs[0])
    wt.links.new(bg.outputs[0], wout.inputs[0])

    # Hero camera (3/4 street angle from 28 m, natural pedestrian eye height!)
    cam_data = bpy.data.cameras.new("HeroCam")
    cam_data.lens = 35.0
    cam = bpy.data.objects.new("HeroCam", cam_data)
    link_obj(cam, "Preview")
    cam.location = Vector((-16.5, -24.0, 4.2))
    target = Vector((0.0, 0.0, 5.6))
    cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
    scene.camera = cam

    # Stats
    deps = bpy.context.evaluated_depsgraph_get()
    total_verts = 0
    total_tris = 0
    for o in objs:
        m = o.evaluated_get(deps).to_mesh()
        m.calc_loop_triangles()
        total_verts += len(m.vertices)
        total_tris += len(m.loop_triangles)
        o.evaluated_get(deps).to_mesh_clear()

    blend_path = os.path.join(OUT_DIR, "teologia_1950_barrio_ingles.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"BUILT_OK | objects={len(objs)} | verts={total_verts} | tris={total_tris} | saved={blend_path}")

if __name__ == "__main__":
    build_teologia_1950()
