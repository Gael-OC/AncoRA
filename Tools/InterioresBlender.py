"""Render four back walls into a single atlas (Blender 4.3 / bpy, CPU Cycles)."""
from functools import lru_cache
from pathlib import Path
from random import Random

import bpy
from mathutils import Vector


@lru_cache(None)
def paint(color):
    mat = bpy.data.materials.new(color)
    mat.diffuse_color = [v ** 2.2 for v in (int(color[i:i+2], 16) / 255 for i in (0, 2, 4))] + [1]
    mat.roughness = 0.71
    return mat


def block(x, z, w, h, d, color, front=0):
    mesh = bpy.data.meshes.new("Panel")
    mesh.from_pydata([(i*w/2, j*d/2, k*h/2) for k in (-1, 1) for j in (-1, 1) for i in (-1, 1)],
                     [], [(4, 5, 7, 6), (0, 2, 3, 1), (0, 1, 5, 4),
                          (1, 3, 7, 5), (3, 2, 6, 7), (2, 0, 4, 6)])
    panel = bpy.data.objects.new("Panel", mesh)
    scene.collection.objects.link(panel)
    panel.location = (cx + x, -front - d/2, cz + z)
    mesh.materials.append(paint(color))
    bevel = panel.modifiers.new("Canto", "BEVEL")
    bevel.width = min(.009, d/4, h/4, w/4)
    bevel.segments = 2
    return panel


def cabinet(x, width, rows):
    block(x, .52, width, .94, .45, wood)
    block(x, 1, width + .04, .065, .49, honey)
    for i in range(4):
        left = x - width/2 + (i+.5)*width/4
        block(left, .53, width/4-.022, .82, .034, honey, .45)
        block(left+.09, .8, .041, .041, .046, "D3A360", .49)
    for i in range(rows):
        z = 1.02 + .36*i
        block(x, z+.18, width, .36, .03, "39291E")
        for side in (-1, 1):
            block(x+side*(width/2-.03), z+.18, .06, .36, .34, honey)
        block(x, z+.36, width, .045, .35, honey)
        left = x-width/2+.075
        while left < x+width/2-.16:
            w, h = rng.uniform(.032, .085), rng.uniform(.19, .32)
            if rng.random() < .91:
                block(left+w/2, z+.017+h/2, w, h, rng.uniform(.18, .25),
                      rng.choice(("842F20", "BBA273", "9B6C4D", "4E6265", "3E4539", "DED3B7")), .041)
            left += w+.005


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("Cielo")
    scene.world.color = (.40, .48, .58)
    rng = Random(1950)
    wood, honey = "583528", "946442"
    for i in range(4):
        cx, cz = (i % 2)*4-2, (i//2)*4-4
        block(0, 2, 4, 4, .10, ("D9C3A0", "D9D7C8", "DED3B9", "B5C6CC")[i], -.10)
        block(0, .58, 4, 1.16, .038, ("976343", "8F998D", "A66A47", "A9B6B5")[i])
        block(0, 1.17, 4, .051, .074, honey)
        block(0, 3.85, 4, .15, .14, "EFE3C8")
        block(0, .04, 4, .08, .88, "5D5142")
        for sign in (-1, 1):
            block(sign*1.982, 2, .036, 4, 1.1, "C5B696")
        if i % 2 == 0:
            cabinet(-.77, 1.76, 6)
            if i == 2:
                cabinet(1.03, 1.67, 5)
            else:
                cabinet(1.02, 1.65, 0)
                block(1.05, 2.19, 1.09, 1.38, .079, wood)
                block(1.05, 2.19, .963, 1.256, .016, "E8DDBF", .079)
                for j, tone in enumerate(("ADBFC4", "B08964", "695640")):
                    block(1.05, 2.28-j*.217, .77, .77-j*.3, .012, tone, .096+j*.015)
        else:
            block(0, 2.23, 3.38, 1.62, .09, wood)
            block(0, 2.23, 3.22, 1.48, .02, "29413B" if i == 1 else "CFDBDC", .09)
            block(0, 1.43, 3.42, .07, .263, honey)
            cabinet(.57, 2.2, 0)
            for j in range(5):
                block(.13, 1.055+j*.046, .46*rng.uniform(.8, 1.3), .044, .31, "CFBDA0", .06)
        # A window outside the camera frustum casts broken shafts of sunlight.
        for j in range(4):
            obj = block(j-1.45, 2, .104, 4, .16, wood, 1.5)
            obj.visible_camera = False
        block(0, 2.4, 4, .15, .17, wood, 1.5).visible_camera = False

    sun = bpy.data.lights.new("Sol", "SUN")
    sun.energy, sun.angle, sun.color = 3.1, .092, (1, .87, .7)
    lamp = bpy.data.objects.new("Sol", sun)
    scene.collection.objects.link(lamp)
    lamp.rotation_euler = Vector((.73, 1, -.64)).to_track_quat('-Z', 'Y').to_euler()
    camera = bpy.data.cameras.new("Atlas")
    camera.type, camera.ortho_scale = "ORTHO", 8
    scene.camera = bpy.data.objects.new("Atlas", camera)
    scene.collection.objects.link(scene.camera)
    scene.camera.location = (0, -6, 0)
    scene.camera.rotation_euler = Vector((0, 1, 0)).to_track_quat('-Z', 'Y').to_euler()
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    scene.render.resolution_x = scene.render.resolution_y = 1024
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 95
    dest = Path(__file__).resolve().parents[1] / "Assets/AncoRA/Paseo/_Materiales/Fachadas"
    scene.render.filepath = str(dest / "Interiores.jpg")
    bpy.ops.render.render(write_still=True)
