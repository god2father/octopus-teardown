"""Render the saved rebuild blend from a clean process. Blender 3.1.2."""
import bpy
import os
import sys
import math
from pathlib import Path
from mathutils import Vector

OUT = Path('/Users/congt/workspace/octopus-teardown/assets/freedom-head/rebuild')
BLEND = os.environ.get('BLEND', 'rebuild-v4.blend')
TAG = os.environ.get('TAG', '')  # optional prefix for iteration renders, e.g. v4
RD = OUT / 'renders'
if TAG:
    RD = RD / TAG
    RD.mkdir(parents=True, exist_ok=True)
ENGINE = os.environ.get('ENGINE', 'workbench')
scene = bpy.context.scene
if ENGINE == 'workbench':
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.studio_light = 'paint.sl'
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = 'BOTH'
    scene.display.shading.curvature_ridge_factor = 1.0
    scene.display.shading.curvature_valley_factor = 1.0
else:
    scene.render.engine = 'BLENDER_EEVEE'
    scene.eevee.use_gtao = True
    scene.eevee.gtao_distance = .35
    scene.eevee.gtao_factor = 1.25
    scene.eevee.use_soft_shadows = True
    scene.eevee.taa_render_samples = 48
    scene.view_settings.view_transform = 'Filmic'
    scene.view_settings.look = 'Medium High Contrast'
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'
scene.render.resolution_percentage = 100

res = int(os.environ.get('RES', '1000'))
scene.render.resolution_x = res
scene.render.resolution_y = res


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()


views = {'three-quarter': (3, -8, 2.2), 'front': (0, -8, 1.04), 'side': (8, 0, 1.04)}
camera = bpy.data.objects.get('Review camera')
if camera is None:
    data = bpy.data.cameras.new('Review camera')
    camera = bpy.data.objects.new('Review camera', data)
    scene.collection.objects.link(camera)
    camera.data.type = 'ORTHO'
    camera.data.ortho_scale = 2.5
    scene.camera = camera

mode = os.environ.get('MODE', 'clay')
only = os.environ.get('VIEW', '')

clay = bpy.data.materials.get('Review | neutral clay')
if clay is None:
    clay = bpy.data.materials.new('Review | neutral clay')
    clay.diffuse_color = (.40, .40, .40, 1)

targets = [only] if only else list(views)
for name in targets:
    if name not in views:
        continue
    camera.location = views[name]
    aim(camera, (0, 0, 1.04))
    if ENGINE == 'workbench':
        if mode == 'clay':
            scene.display.shading.color_type = 'SINGLE'
            scene.display.shading.single_color = (0.72, 0.72, 0.72)
        else:
            scene.display.shading.color_type = 'MATERIAL'
        suffix = mode
    else:
        if mode == 'clay':
            scene.view_layers[0].material_override = clay
        else:
            scene.view_layers[0].material_override = None
        suffix = mode
    out = RD / ('%s-%s-%d.png' % (suffix, name, res))
    print('RENDERING', out, flush=True)
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    print('RENDER_DONE', out, flush=True)

print('RENDER_SCRIPT_OK', flush=True)
