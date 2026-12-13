"""Freedom Gundam head - hard-surface rebuild (v8).

Written from scratch. The previous script stacked separate plates and boxes
onto a smooth ellipsoid; this one builds a faceted, planar helmet shell with
12-sided superellipse stations (flat shading) and integrates the side armour
and vents into the widest part of that shell.

Frame: X right, -Y front, Z up. Chin ~ Z .30, eye line ~ Z .95, crown ~ Z 1.60,
sensor pod top ~ Z 1.80. Overall width including vents ~ 1.12.

Design rules taken from the high-resolution front / three-quarter references:
  * helmet is a FACETED shell (visible planar panels and hard creases), not a sphere
  * head is wide and squarish; the two vents ARE the outermost edges of the head
  * vents are thick boxes opening FORWARD, with 4 clearly visible slanted louvres
  * face plate, cheek armour and side armour form one continuous frontal surface
  * sensor pod stands clearly ABOVE the crown
"""
import bpy
import math
from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'assets' / 'freedom-head' / 'rebuild'
(OUT / 'renders' / 'v10').mkdir(parents=True, exist_ok=True)

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
bpy.context.preferences.filepaths.save_version = 0


def material(name, color, metallic=0.0, roughness=.4):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    node = mat.node_tree.nodes.get('Principled BSDF')
    node.inputs['Base Color'].default_value = (*color, 1)
    node.inputs['Metallic'].default_value = metallic
    node.inputs['Roughness'].default_value = roughness
    return mat


white = material('Armor | white', (.80, .82, .84), .10, .40)
panel = material('Armor | cool white panel', (.68, .71, .74), .10, .42)
edge = material('Armor | shaded inset', (.52, .55, .58), .12, .45)
metal = material('Frame | gunmetal', (.17, .18, .20), .65, .40)
dark = material('Frame | graphite', (.055, .065, .078), .45, .44)
black = material('Recess | black', (.012, .016, .020), .05, .65)
seam = material('Panel seam', (.19, .21, .24), .1, .60)
red = material('Armor | red', (.72, .028, .038), .15, .34)
gold = material('V-fin | gold', (.95, .62, .045), .55, .28)
eye = material('Sensor | amber eye', (1.0, .32, .008), .3, .18)
blue = material('Sensor | blue glass', (.09, .25, .38), .55, .15)

root = bpy.data.objects.new('Freedom_Head_HardSurface', None)
bpy.context.collection.objects.link(root)


def mesh(name, verts, faces, mat, smooth=False):
    print('BUILD', name, flush=True)
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.parent = root
    data.materials.append(mat)
    # Deliberately NO auto-smooth: every quad stays a flat planar facet.
    if smooth:
        for poly in data.polygons:
            poly.use_smooth = True
    return obj


def prism(name, outline, vector, mat):
    """Solid extruded polygon. outline is a closed, non self-intersecting loop."""
    n = len(outline)
    verts = list(outline) + [tuple(Vector(p) + Vector(vector)) for p in outline]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    faces += [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    return mesh(name, verts, faces, mat)


def box(name, location, dimensions, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name, obj.parent = name, root
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    return obj


def cylinder(name, center, radius, depth, mat, vertices=12, normal=(0, 0, 1)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius,
                                        depth=depth, location=center)
    obj = bpy.context.object
    obj.name, obj.parent = name, root
    obj.rotation_euler = Vector(normal).to_track_quat('Z', 'Y').to_euler()
    obj.data.materials.append(mat)
    return obj


def line(name, points, radius=.0018, mat=seam):
    curve = bpy.data.curves.new(name, 'CURVE')
    curve.dimensions, curve.resolution_u = '3D', 1
    curve.bevel_depth, curve.bevel_resolution = radius, 2
    spline = curve.splines.new('POLY')
    spline.points.add(len(points) - 1)
    for p, xyz in zip(spline.points, points):
        p.co = (*xyz, 1)
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    obj.parent = root
    curve.materials.append(mat)
    return obj


def ring(name, outer, inner, extrusion, mat):
    """Hollow thick frame: outer/inner loops, extruded to give real side walls."""
    n = len(outer)
    ext = Vector(extrusion)
    verts = list(outer) + list(inner)
    verts += [tuple(Vector(p) + ext) for p in verts]
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces += [(i, j, n + j, n + i),
                  (i + 2 * n, n + i + 2 * n, n + j + 2 * n, j + 2 * n),
                  (i, i + 2 * n, j + 2 * n, j),
                  (n + i, n + j, n + j + 2 * n, n + i + 2 * n)]
    return mesh(name, verts, faces, mat)


def loft(name, rings, mat):
    n, m = len(rings[0]), len(rings)
    verts = [p for r in rings for p in r]
    faces = []
    for i in range(m - 1):
        for j in range(n):
            j2 = (j + 1) % n
            faces.append((i * n + j, i * n + j2, (i + 1) * n + j2, (i + 1) * n + j))
    faces.append(tuple(reversed(range(n))))
    faces.append(tuple((m - 1) * n + j for j in range(n)))
    return mesh(name, verts, faces, mat)


def fin(name, root_pt, tip_pt, width, thick, mat):
    """Flat blade lying in the XZ plane (width visible from the front)."""
    d = (Vector(tip_pt) - Vector(root_pt)).normalized()
    w = d.cross(Vector((0, 1, 0))).normalized() * width / 2
    t = d.cross(w.normalized()).normalized() * thick / 2
    vb = [Vector(root_pt) - w - t, Vector(root_pt) + w - t,
          Vector(root_pt) + w + t, Vector(root_pt) - w + t]
    vt = [Vector(tip_pt) - w * .10 - t * .3, Vector(tip_pt) + w * .10 - t * .3,
          Vector(tip_pt) + w * .10 + t * .3, Vector(tip_pt) - w * .10 + t * .3]
    verts = [tuple(p) for p in vb + vt]
    faces = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4),
             (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return mesh(name, verts, faces, mat)


def mirror(pts, s):
    """Mirror a loop in X, preserving winding order."""
    p = [(s * x, y, z) for x, y, z in pts]
    return p if s > 0 else list(reversed(p))


# ---------------------------------------------------------------------------
# 1. FACETED HELMET SHELL
#    12-sided superellipse stations, flat shaded -> visible planar panels.
#    Rear exponent .55 restores the curved, raked back of the reference.
# ---------------------------------------------------------------------------
STATIONS = [
    # z, half width, front depth, rear depth
    # Full rounded faceted dome with a raked rear (NOT a vertical flat slab).
    # wx tapers gently at the top so the crown stays broad instead of a spike.
    (0.30, 0.11, 0.34, 0.10),
    (0.42, 0.20, 0.47, 0.18),
    (0.58, 0.30, 0.56, 0.25),
    (0.76, 0.38, 0.60, 0.31),
    (0.94, 0.42, 0.61, 0.34),
    (1.12, 0.42, 0.57, 0.35),
    (1.30, 0.39, 0.50, 0.34),
    (1.46, 0.34, 0.40, 0.30),
    (1.56, 0.26, 0.28, 0.24),
    (1.60, 0.16, 0.18, 0.17),
]


def station(z, wx, front, back, n=12, px=.62, pf=.75, pb=.55):
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        x = wx * math.copysign(abs(s) ** px, s)
        if c >= 0:
            y = -front * (abs(c) ** pf)
        else:
            y = back * (abs(c) ** pb)
        pts.append((x, y, z))
    return pts


loft('01 Helmet | faceted shell', [station(*st) for st in STATIONS], white)

# Hard crease lines on the crown: two transverse panel breaks, front to back.
for z, wx, fr, bk in [(1.30, .395, .505, .345), (1.46, .345, .405, .305)]:
    arc = []
    for i in range(9):
        a = -0.42 * math.pi + 0.84 * math.pi * i / 8
        c, s = math.cos(a), math.sin(a)
        x = wx * math.copysign(abs(s) ** .62, s)
        y = -fr * (abs(c) ** .75) if c >= 0 else bk * (abs(c) ** .55)
        arc.append((x, y, z + .006))
    line('01 Helmet | crown seam %.2f' % z, arc, .0022, seam)

# ---------------------------------------------------------------------------
# 2. SENSOR POD - stands clearly above the crown
# ---------------------------------------------------------------------------
# Tapered housing seated INTO the crown, not standing in front of the face.
pod = [(-0.125, -0.405, 1.730), (0.125, -0.405, 1.730),
       (0.165, -0.405, 1.380), (-0.165, -0.405, 1.380)]
prism('02 Sensor | white housing', pod, (0, 0.34, 0), white)
box('02 Sensor | graphite bezel', (0, -0.413, 1.570), (0.195, 0.028, 0.245), dark)
box('02 Sensor | blue lens', (0, -0.433, 1.575), (0.120, 0.018, 0.140), blue)
box('02 Sensor | crown cap', (0, -0.235, 1.730), (0.27, 0.34, 0.050), panel)
box('02 Sensor | lower bridge', (0, -0.400, 1.375), (0.235, 0.09, 0.06), edge)

# ---------------------------------------------------------------------------
# 3. FOREHEAD: red shield, gold inverted-V, amber eyes
# ---------------------------------------------------------------------------
crest = [(-0.155, -0.655, 1.300), (0.155, -0.655, 1.300),
         (0.155, -0.670, 1.070), (0.0, -0.690, 0.990),
         (-0.155, -0.670, 1.070)]
prism('03 Crest | red shield', crest, (0, 0.10, 0), red)
prism('03 Crest | central arris',
      [(-0.026, -0.695, 1.295), (0.026, -0.695, 1.295),
       (0.018, -0.700, 1.030), (0.0, -0.705, 0.992), (-0.018, -0.700, 1.030)],
      (0, -0.012, 0), red)
for rx, rz in [(-0.105, 1.225), (0.105, 1.225), (-0.100, 1.095), (0.100, 1.095)]:
    cylinder('03 Crest | rivet', (rx, -0.662, rz), .011, .012, metal,
             vertices=10, normal=(0, -1, 0))

for s in (-1, 1):
    tag = 'R' if s > 0 else 'L'
    gold_v = [(0.150, -0.655, 1.300), (0.355, -0.590, 1.155),
              (0.300, -0.610, 1.055), (0.155, -0.665, 1.075)]
    prism('03 Gold V | %s' % tag, mirror(gold_v, s), (0, 0.045, 0), gold)

    # dark socket first so the amber lens reads against it instead of
    # blending into the gold V above
    socket = [(0.095, -0.680, 1.020), (0.325, -0.615, 1.060),
              (0.325, -0.615, 0.945), (0.095, -0.680, 0.905)]
    prism('04 Eye | dark socket %s' % tag, mirror(socket, s), (0, 0.016, 0), dark)
    lens = [(0.105, -0.700, 1.000), (0.310, -0.640, 1.035),
            (0.310, -0.640, 0.960), (0.105, -0.700, 0.925)]
    prism('04 Eye | amber %s' % tag, mirror(lens, s), (0, 0.014, 0), eye)
    brow = [(0.092, -0.705, 1.025), (0.205, -0.665, 1.068), (0.320, -0.630, 1.065)]
    line('04 Eye | dark brow %s' % tag, mirror(brow, s), .006, dark)

# ---------------------------------------------------------------------------
# 5. FACE PLATE - one continuous wide slab, front surface close to the shell
# ---------------------------------------------------------------------------
right = [(0.280, -0.620, 1.010), (0.290, -0.630, 0.900),
         (0.280, -0.625, 0.760), (0.255, -0.610, 0.620),
         (0.215, -0.580, 0.490), (0.155, -0.550, 0.395)]
face_outline = right + [(-x, y, z) for x, y, z in reversed(right)]
prism('05 Face | continuous plate', face_outline, (0, 0.10, 0), white)

# raised central ridge down the mask
prism('05 Face | central ridge',
      [(-0.030, -0.632, 0.995), (0.030, -0.632, 0.995),
       (0.026, -0.620, 0.600), (0.0, -0.570, 0.370), (-0.026, -0.620, 0.600)],
      (0, -0.014, 0), panel)

# mouth grille: short curved slots
for i, z in enumerate([0.720, 0.672, 0.624]):
    line('05 Face | mouth slot %d' % i,
         [(-0.070, -0.628, z), (0.0, -0.640, z + .008), (0.070, -0.628, z)],
         .0045, dark)

# cheek armour: slanted plane bridging mask edge and vent inner edge
for s in (-1, 1):
    tag = 'R' if s > 0 else 'L'
    cheek = [(0.275, -0.620, 1.005), (0.380, -0.590, 0.970),
             (0.385, -0.580, 0.560), (0.245, -0.600, 0.430),
             (0.265, -0.620, 0.640)]
    prism('05 Cheek | %s' % tag, mirror(cheek, s), (0, 0.060, 0), white)

# ---------------------------------------------------------------------------
# 6. CHIN - small red trapezoid
# ---------------------------------------------------------------------------
chin = [(-0.088, -0.625, 0.455), (0.088, -0.625, 0.455),
        (0.060, -0.638, 0.320), (0.0, -0.645, 0.280), (-0.060, -0.638, 0.320)]
prism('06 Chin | red keel', chin, (0, 0.10, 0), red)

# ---------------------------------------------------------------------------
# 7. VENTS - the OUTERMOST part of the head. Thick boxes opening FORWARD,
#    with four large slanted louvres visible from the front.
# ---------------------------------------------------------------------------
for s in (-1, 1):
    tag = 'R' if s > 0 else 'L'
    # Opening cut INTO the side armour: front plane flush with the upper
    # armour, so the vent reads as a recess rather than a hanging cube.
    fy = -0.565
    outer = [(0.280, fy, 0.455), (0.560, fy, 0.455),
             (0.550, fy, 0.985), (0.290, fy, 0.995)]
    inner = [(0.315, fy, 0.510), (0.525, fy, 0.510),
             (0.515, fy, 0.930), (0.305, fy, 0.940)]
    ring('07 Vent %s | thick frame' % tag,
         mirror(outer, s), mirror(inner, s), (0, 0.235, 0), white)

    # dark rear wall of the duct, just behind the frame
    floor = [(0.315, -0.345, 0.510), (0.525, -0.345, 0.510),
             (0.515, -0.345, 0.930), (0.305, -0.345, 0.940)]
    prism('07 Vent %s | black duct floor' % tag, mirror(floor, s),
          (0, -0.012, 0), black)

    # four slanted louvres fully inside the opening
    for i, z in enumerate([0.565, 0.665, 0.765, 0.865]):
        blade = [(0.310, -0.550, z + 0.050), (0.522, -0.550, z - 0.012),
                 (0.522, -0.355, z - 0.012), (0.310, -0.355, z + 0.050)]
        prism('07 Vent %s | louvre %d' % (tag, i), mirror(blade, s),
              (0, 0, 0.022), white)

    # thin rear flank tying the vent back into the helmet side
    flank = [(0.520, -0.350, 1.000), (0.500, -0.150, 0.960),
             (0.480, 0.050, 0.560), (0.400, -0.100, 0.460),
             (0.340, -0.330, 0.470), (0.300, -0.350, 0.980)]
    prism('07 Vent %s | rear flank' % tag, mirror(flank, s),
          (s * 0.010, 0, 0), panel)

    # round temple sensor above the vent, on the shell shoulder
    cylinder('07 Vent %s | temple ring' % tag,
             (s * 0.415, -0.400, 1.155), .050, .026, edge,
             vertices=16, normal=(s * .45, -1, 0))
    cylinder('07 Vent %s | temple lens' % tag,
             (s * 0.418, -0.415, 1.155), .027, .028, dark,
             vertices=16, normal=(s * .45, -1, 0))

# Upper side armour: fills the width between crown and vent box, so the head
# reads as one wide squarish helmet rather than a narrow dome plus two boxes.
for s in (-1, 1):
    tag = 'R' if s > 0 else 'L'
    upper = [(0.290, -0.560, 1.445), (0.475, -0.430, 1.395),
             (0.545, -0.410, 1.020), (0.355, -0.565, 0.995),
             (0.280, -0.565, 1.180)]
    prism('07 Side | upper armor %s' % tag, mirror(upper, s),
          (0, 0.075, 0), white)

# ---------------------------------------------------------------------------
# 8. V-FIN - two long outward horns + two near-vertical inner horns
# ---------------------------------------------------------------------------
for s in (-1, 1):
    tag = 'R' if s > 0 else 'L'
    fin('08 V-fin | outer %s' % tag,
        (s * 0.155, -0.625, 1.290), (s * 0.980, -0.320, 2.045), .145, .014, gold)
    fin('08 V-fin | inner %s' % tag,
        (s * 0.075, -0.640, 1.310), (s * 0.300, -0.430, 2.015), .095, .012, gold)

# ---------------------------------------------------------------------------
# 9. NECK / display base
# ---------------------------------------------------------------------------
cylinder('09 Neck | collar', (0, 0.015, 0.225), .235, .230, dark, vertices=12)
cylinder('09 Neck | machined ring', (0, 0.015, 0.105), .275, .060, metal, vertices=12)

# ---------------------------------------------------------------------------
# Cameras and lights (used by render_rebuild.py, kept for GUI inspection)
# ---------------------------------------------------------------------------
def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()


for name, loc in [('Review | three-quarter', (3.0, -8.0, 2.5)),
                  ('Review | front', (0, -9.0, 1.05)),
                  ('Review | side', (9.0, 0, 1.05))]:
    cam_data = bpy.data.cameras.new(name)
    cam = bpy.data.objects.new(name, cam_data)
    bpy.context.collection.objects.link(cam)
    cam.location = loc
    aim(cam, (0, 0, 1.00))
    cam_data.type = 'ORTHO'
    cam_data.ortho_scale = 2.9

light_data = bpy.data.lights.new('Review | key', 'AREA')
light = bpy.data.objects.new('Review | key', light_data)
bpy.context.collection.objects.link(light)
light.location = (3, -5, 6)
light_data.energy = 900
light_data.size = 5
aim(light, (0, 0, 1))

bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'v10.blend'))
print('V10_BUILD_OK', flush=True)
