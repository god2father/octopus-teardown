"""Isolate which object produces the giant wedge in the side view."""
import bpy
import os
from pathlib import Path
from mathutils import Vector

OUT = Path('/Users/congt/workspace/octopus-teardown/assets/freedom-head/rebuild/diag')
OUT.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene
scene.render.engine = 'BLENDER_WORKBENCH'
scene.display.shading.light = 'STUDIO'
scene.display.shading.color_type = 'MATERIAL'
scene.render.image_settings.file_format = 'PNG'
scene.render.resolution_x = scene.render.resolution_y = 700
scene.render.resolution_percentage = 100

# side camera
cam = bpy.data.objects.get('Review camera')
cam.location = (8, 0, 1.04)
cam.rotation_euler = (Vector((0, 0, 1.04)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
scene.camera = cam

root = bpy.data.objects.get('Freedom_Head_Rebuild')
meshes = [o for o in bpy.data.objects if o.type == 'MESH']

# group by object name prefix
groups = {
    'helmet': lambda n: n.startswith('01') or n.startswith('02') or n.startswith('11'),
    'face': lambda n: n.startswith('05') or n.startswith('06') or n.startswith('07') or n.startswith('04'),
    'vent': lambda n: n.startswith('09') or n.startswith('08'),
    'fins': lambda n: n.startswith('10') or n.startswith('03'),
}
# hide all first
for o in meshes:
    o.hide_render = True
for gname, pred in groups.items():
    for o in meshes:
        o.hide_render = not pred(o.name)
    scene.render.filepath = str(OUT / ('only-%s.png' % gname))
    bpy.ops.render.render(write_still=True)
    print('DIAG', gname, flush=True)
print('DIAG_DONE', flush=True)
