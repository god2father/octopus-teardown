"""Freedom head rebuild from the generated three-quarter reference.

Fresh primary-form reconstruction. Does NOT reuse the V19 mesh or overwrite
canonical outputs. Everything is written under assets/freedom-head/rebuild/.

Coordinate frame: X right, -Y front, Z up. Units: reference pixels / 200.
X right, -Y front, Z up. Eye line ~ Z 0.88, crown ~ Z 1.62, chin ~ Z 0.30.

Design decisions from the reference (three-quarter is the primary standard):
  * helmet is a truncated, forward-rounded / rear-flattened ovoid, not a sphere
  * cheek vents are separate thick boxes standing off the helmet, opening
    forward-outward, with real vane depth and a forward guard plate
  * sensor pod is a small rear-raked segmented housing, not a square tower
  * face plate is a thin wedge tapering to the chin, not a wide bulbous mask
"""
import bpy
import math
import os
from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'assets' / 'freedom-head' / 'rebuild'
(OUT / 'renders').mkdir(parents=True, exist_ok=True)

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
bpy.context.preferences.filepaths.save_version = 0


def material(name, color, metallic=0.0, roughness=.36):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    node = mat.node_tree.nodes.get('Principled BSDF')
    node.inputs['Base Color'].default_value = (*color, 1)
    node.inputs['Metallic'].default_value = metallic
    node.inputs['Roughness'].default_value = roughness
    node.inputs['Clearcoat'].default_value = .18
    node.inputs['Clearcoat Roughness'].default_value = .3
    return mat


white = material('Armor | satin white', (.66, .68, .70), .12, .38)
edge = material('Armor | cool inset white', (.47, .50, .54), .15, .42)
metal = material('Frame | machined gunmetal', (.10, .115, .135), .72, .38)
dark = material('Frame | graphite', (.030, .038, .046), .48, .42)
black = material('Recess | light absorbing', (.008, .011, .015), .05, .62)
seam = material('Panel seam | grey', (.10, .115, .13), .1, .55)
red = material('Armor | lacquer red', (.56, .024, .032), .15, .34)
gold = material('V-fin | yellow gold lacquer', (.86, .44, .035), .55, .28)
eye = material('Sensor | amber', (1, .49, .025), .3, .18)
en = eye.node_tree.nodes.get('Principled BSDF')
en.inputs['Emission'].default_value = (1, .32, .005, 1)
en.inputs['Emission Strength'].default_value = .22
blue = material('Sensor | blue optical glass', (.075, .16, .23), .55, .14)

# Set NO_BEVEL=1 to diagnose modifier-related crashes quickly.
NO_BEVEL = bool(os.environ.get('NO_BEVEL'))

root = bpy.data.objects.new('Freedom_Head_Rebuild', None)
bpy.context.collection.objects.link(root)


def mesh(name, verts, faces, mat, bevel=.004, smooth=False):
    print('BUILD', name, flush=True)
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.parent = root
    data.materials.append(mat)
    data.use_auto_smooth = True
    data.auto_smooth_angle = math.radians(45)
    if smooth:
        for poly in data.polygons:
            poly.use_smooth = True
    if bevel and not NO_BEVEL:
        mod = obj.modifiers.new('Manufactured edge radius', 'BEVEL')
        mod.width, mod.segments = bevel, 3
        mod.limit_method = 'ANGLE'
        mod.angle_limit = math.radians(25)
        mod.harden_normals = True
        obj.modifiers.new('Weighted corner normals', 'WEIGHTED_NORMAL')
    return obj


def prism(name, outline, vector, mat, bevel=.004):
    n = len(outline)
    verts = list(outline) + [tuple(Vector(p) + Vector(vector)) for p in outline]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    faces += [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    return mesh(name, verts, faces, mat, bevel)


def box(name, location, dimensions, mat, bevel=.004):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name, obj.parent = name, root
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    obj.data.use_auto_smooth = True
    if bevel and not NO_BEVEL:
        mod = obj.modifiers.new('Edge bevel', 'BEVEL')
        mod.width, mod.segments = bevel, 3
        mod.harden_normals = True
        obj.modifiers.new('Weighted normals', 'WEIGHTED_NORMAL')
    return obj


def cylinder(name, center, radius, depth, mat, normal=(0, 0, 1), vertices=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=center)
    obj = bpy.context.object
    obj.name, obj.parent = name, root
    obj.rotation_euler = Vector(normal).to_track_quat('Z', 'Y').to_euler()
    obj.data.materials.append(mat)
    obj.data.use_auto_smooth = True
    if not NO_BEVEL:
        mod = obj.modifiers.new('Machined rim', 'BEVEL')
        mod.width, mod.segments = .0025, 2
        obj.modifiers.new('Weighted normals', 'WEIGHTED_NORMAL')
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


def ring(name, outer, inner, extrusion, mat, bevel=.003):
    n = len(outer)
    ext = Vector(extrusion)
    verts = list(outer) + list(inner)
    verts += [tuple(Vector(p) + ext) for p in verts]
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces += [(i, j, n + j, n + i), (i + 2 * n, n + i + 2 * n, n + j + 2 * n, j + 2 * n),
                  (i, i + 2 * n, j + 2 * n, j), (n + i, n + j, n + j + 2 * n, n + i + 2 * n)]
    return mesh(name, verts, faces, mat, bevel)


def loft(name, rings, mat, smooth=True, bevel=.004):
    n = len(rings[0])
    m = len(rings)
    verts = [p for r in rings for p in r]
    faces = []
    for i in range(m - 1):
        for j in range(n):
            j2 = (j + 1) % n
            faces.append((i * n + j, i * n + j2, (i + 1) * n + j2, (i + 1) * n + j))
    faces.append(tuple(reversed(range(n))))
    faces.append(tuple((m - 1) * n + j for j in range(n)))
    return mesh(name, verts, faces, mat, bevel, smooth)


def fin(name, root_pt, tip_pt, width_dir, width, thick, mat, flat=False):
    d = (Vector(tip_pt) - Vector(root_pt)).normalized()
    if flat:
        # Blade lies in the XZ plane: width across that plane, thickness in Y.
        w = d.cross(Vector((0, 1, 0))).normalized()
    else:
        w = Vector(width_dir).normalized()
    t = d.cross(w).normalized() * thick / 2
    w = w * width / 2
    vb = [Vector(root_pt) - w - t, Vector(root_pt) + w - t,
          Vector(root_pt) + w + t, Vector(root_pt) - w + t]
    vt = [Vector(tip_pt) - w * .12 - t * .25, Vector(tip_pt) + w * .12 - t * .25,
          Vector(tip_pt) + w * .12 + t * .25, Vector(tip_pt) - w * .12 + t * .25]
    verts = [tuple(p) for p in vb + vt]
    faces = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4),
             (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return mesh(name, verts, faces, mat, .002)


# ---------------------------------------------------------------------------
# Helmet core: truncated forward-rounded / rear-flattened ovoid.
# Each station: (z, half width, front depth, rear depth)
# ---------------------------------------------------------------------------
SHELL = [
    # z, half width, front depth, rear depth  -- top wide, tapered to chin,
    # deep round front, flat-cut rear.
    (0.28, 0.12, 0.40, 0.05),
    (0.38, 0.19, 0.50, 0.10),
    (0.52, 0.27, 0.58, 0.15),
    (0.70, 0.36, 0.62, 0.20),
    (0.88, 0.44, 0.64, 0.23),
    (1.06, 0.49, 0.60, 0.24),
    (1.22, 0.455, 0.56, 0.24),
    (1.38, 0.42, 0.50, 0.23),
    (1.50, 0.36, 0.41, 0.20),
    (1.58, 0.24, 0.28, 0.15),
    (1.62, 0.11, 0.13, 0.10),
]


def section(wx, front, back, z, n=40):
    """D-shaped station: full round front, near-vertical cut rear."""
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        x = wx * s
        if c >= 0:
            y = -front * (c ** .58)      # full but not overly round front
        else:
            y = back * ((-c) ** .18)     # flat-cut rear
        pts.append((x, y, z))
    return pts


shell_rings = [section(wx, fr, bk, z) for z, wx, fr, bk in SHELL]
loft('01 Helmet core | truncated ovoid', shell_rings, white, smooth=True)

# Layered crown armour: two stacked, over-scale bands swept from the sensor
# back over the crown. Each sits visibly proud of the core to form a real step.
def crown_band(name, stations, lift, mat):
    """Open arc over the crown and rear (not a closed ring). stations are
    (z, halfwidth, front, back); lift adds outward offset. The band spans from
    the front-top around the back, so it reads as a stacked shell plate whose
    rear edge stands proud of the core."""
    rings = []
    n = 28
    for z, wx, fr, bk in stations:
        pts = []
        # a from -0.22*pi (front-top) around the back to 1.22*pi.
        for i in range(n + 1):
            a = -0.22 * math.pi + 1.44 * math.pi * i / n
            c, s = math.cos(a), math.sin(a)
            # lift only toward the REAR (c<0); front hugs the core, so the band
            # sweeps back over the crown instead of forming a horizontal brim.
            rear = max(0.0, -c) ** 0.7
            lo = lift * rear
            x = (wx + lo) * s
            if c >= 0:
                y = -(fr + lo * 0.3) * (c ** .58)
            else:
                y = (bk + lo * 1.3) * ((-c) ** .22)
            pts.append((x, y, z + lo * 0.4))
        rings.append(pts)
    # stitch adjacent arcs into a strip (skip the first/last duplicate col)
    nv = len(rings[0])
    verts = [p for r in rings for p in r]
    faces = []
    for k in range(len(rings) - 1):
        for j in range(nv - 1):
            a = k * nv + j
            faces.append((a, a + 1, a + nv + 1, a + nv))
    return mesh(name, verts, faces, mat, .004, True)


# Two stacked crown/rear plates, each clearly lifted off the core so a real
# step and layered silhouette appears in side and three-quarter views.
CAP_INNER = [
    (1.26, 0.470, 0.585, 0.26),
    (1.38, 0.450, 0.545, 0.27),
    (1.49, 0.390, 0.470, 0.25),
]
CAP_OUTER = [
    (1.33, 0.470, 0.575, 0.29),
    (1.45, 0.435, 0.520, 0.30),
    (1.56, 0.330, 0.390, 0.25),
]
crown_band('02 Crown | inner armor band', CAP_INNER, 0.035, white)
crown_band('02 Crown | outer armor band', CAP_OUTER, 0.085, edge)
for z, wx, fr, bk in CAP_OUTER[1:2]:
    pts = []
    for i in range(29):
        a = -0.22 * math.pi + 1.44 * math.pi * i / 28
        c, s = math.cos(a), math.sin(a)
        rear = max(0.0, -c) ** 0.7
        lo = 0.085 * rear
        x = (wx + lo) * s
        y = -(fr + lo * 0.3) * (c ** .58) if c >= 0 else (bk + lo * 1.3) * ((-c) ** .22)
        pts.append((x, y, z + lo * 0.4 + 0.004))
    line('02 Crown | panel seam z%.2f' % z, pts, .0026, seam)

# ---------------------------------------------------------------------------
# Sensor pod: small rear-raked segmented housing on the forehead/crown.
# ---------------------------------------------------------------------------
# Sensor pod is recessed into the forehead: a white armoured surround frames
# a dark housing, which carries the blue objective lens. Reads as one with the
# crown rather than a free-floating cube.
box('03 Sensor | white armored surround', (0, -0.575, 1.345), (0.275, 0.14, 0.30), white)
box('03 Sensor | graphite recess', (0, -0.655, 1.345), (0.175, 0.06, 0.215), dark)
box('03 Sensor | blue objective lens', (0, -0.692, 1.35), (0.105, 0.020, 0.135), blue)
# thin white brow bridging the sensor down to the red crest
box('03 Sensor | lower brow bridge', (0, -0.600, 1.205), (0.20, 0.10, 0.055), edge)
# white arched cap over the sensor housing, tying it into the crown
cap_arc = [(-0.16, -0.50, 1.505), (-0.11, -0.545, 1.545), (0.0, -0.560, 1.555),
           (0.11, -0.545, 1.545), (0.16, -0.50, 1.505),
           (0.16, -0.44, 1.505), (0.0, -0.50, 1.555), (-0.16, -0.44, 1.505)]
prism('03 Sensor | white arched cap', cap_arc, (0, 0.07, 0), white, .004)

# ---------------------------------------------------------------------------
# Red forehead crest (V ornament): tapering shield with a central ridge.
# ---------------------------------------------------------------------------
# Solid red shield: a single closed silhouette extruded to real thickness.
# NOTE: a ring() here would be hollow (only a frame) and reads as a thin line.
crest_face = [
    (-0.175, -0.752, 1.190), (-0.105, -0.786, 1.182), (0.0, -0.806, 1.172),
    (0.105, -0.786, 1.182), (0.175, -0.752, 1.190),
    (0.160, -0.756, 1.010), (0.110, -0.781, 0.930), (0.0, -0.802, 0.835),
    (-0.110, -0.781, 0.930), (-0.160, -0.756, 1.010),
]
prism('04 Forehead crest | solid red shield', crest_face, (0, 0.13, 0), red, .004)
# central raised arris (broad, not a needle)
prism('04 Forehead crest | central ridge',
      [(-0.045, -0.812, 1.175), (0.045, -0.812, 1.175),
       (0.030, -0.808, 0.860), (0.0, -0.808, 0.835), (-0.030, -0.808, 0.860)],
      (0, -0.014, 0), red)
# four rivets on the crest face (as in the high-res front reference)
for rx, rz in [(-0.112, 1.105), (0.112, 1.105), (-0.090, 0.965), (0.090, 0.965)]:
    cylinder('04 Forehead crest | rivet', (rx, -0.800, rz), 0.014, 0.014, metal,
             normal=(0, -1, 0), vertices=12)

# Gold inverted-V cheek armour: sits BEHIND / beside the red shield, sweeping
# outward and down over the eyes; its inner edge starts at x=0.185 so it never
# covers the red shield's corners.
for s in (-1, 1):
    x = lambda v: s * v
    gold_outline = [
        (x(0.185), -0.700, 1.190), (x(0.255), -0.665, 1.200),
        (x(0.370), -0.610, 0.995), (x(0.245), -0.662, 0.935),
        (x(0.190), -0.698, 1.020),
    ]
    prism('04 Gold V | cheek armor %s' % ('R' if s > 0 else 'L'),
          gold_outline, (0, 0.035, 0), gold, .004)

# ---------------------------------------------------------------------------
# Face plate: thin tapered wedge with a central ridge, set ahead of the core.
# ---------------------------------------------------------------------------
FACE_ROWS = [
    # z, half width, side y, ridge y  (pushed forward to merge with shell face)
    (1.05, 0.215, -0.640, -0.668),
    (0.92, 0.255, -0.660, -0.698),
    (0.80, 0.270, -0.665, -0.703),
    (0.66, 0.250, -0.655, -0.693),
    (0.52, 0.215, -0.630, -0.663),
    (0.42, 0.180, -0.598, -0.628),
    (0.32, 0.150, -0.568, -0.595),
]
cols = [-1.0, -0.55, 0.0, 0.55, 1.0]
front_grid = []
for z, hw, sy, ry in FACE_ROWS:
    for c in cols:
        y = ry if c == 0 else sy + (ry - sy) * (1 - abs(c)) * 0.55
        front_grid.append((c * hw, y, z))
rows, ncol = len(FACE_ROWS), len(cols)
NOFF = len(front_grid)
back_grid = [(x, y + 0.095, z) for x, y, z in front_grid]
verts = front_grid + back_grid
faces = []
# front surface (outward normal toward -Y)
for i in range(rows - 1):
    for j in range(ncol - 1):
        a = i * ncol + j
        faces.append((a, a + ncol, a + ncol + 1, a + 1))
# back surface
for i in range(rows - 1):
    for j in range(ncol - 1):
        a = NOFF + i * ncol + j
        faces.append((a, a + 1, a + ncol + 1, a + ncol))
# four side walls: only along the actual perimeter, short local quads.
def wall(fi, fj, bi, bj):
    faces.append((fi, fj, bj, bi))
for i in range(rows - 1):
    wall(i * ncol, (i + 1) * ncol, NOFF + i * ncol, NOFF + (i + 1) * ncol)              # left
    wall(i * ncol + ncol - 1, (i + 1) * ncol + ncol - 1,
         NOFF + i * ncol + ncol - 1, NOFF + (i + 1) * ncol + ncol - 1)                   # right
for j in range(ncol - 1):
    wall(j, j + 1, NOFF + j, NOFF + j + 1)                                              # top
    wall((rows - 1) * ncol + j, (rows - 1) * ncol + j + 1,
         NOFF + (rows - 1) * ncol + j, NOFF + (rows - 1) * ncol + j + 1)                 # bottom
mesh('05 Face plate | thin tapered wedge', verts, faces, white, .004, False)

# mouth slots (arced vents on the face plate)
for i, z in enumerate([0.720, 0.672, 0.624]):
    line('05 Mouth slot %d' % i,
         [(-0.070, -0.708, z), (0.0, -0.723, z + .008), (0.070, -0.708, z)],
         .0055, black)

# chin armor: a large solid red trapezoid continuing down from the face plate
# Small pointed V keel, matching the reference's compact chin (not a big bar).
chin_front = [(-0.095, -0.658, 0.475), (0.095, -0.658, 0.475),
              (0.065, -0.663, 0.345), (0.0, -0.668, 0.265),
              (-0.065, -0.663, 0.345)]
prism('06 Chin | red keel', chin_front, (0, 0.13, 0), red)

# ---------------------------------------------------------------------------
# Eyes: sharp amber lenses seated under the gold V armour, with a dark socket.
# ---------------------------------------------------------------------------
for s in (-1, 1):
    x = lambda v: s * v
    # dark eye socket first
    prism('07 Eye %s | socket' % ('R' if s > 0 else 'L'),
          [(x(0.105), -0.700, 0.945), (x(0.290), -0.645, 0.985),
           (x(0.285), -0.648, 0.900), (x(0.110), -0.702, 0.880)],
          (0, 0.020, 0), black)
    prism('07 Eye %s | amber lens' % ('R' if s > 0 else 'L'),
          [(x(0.120), -0.706, 0.935), (x(0.275), -0.653, 0.968),
           (x(0.268), -0.656, 0.912), (x(0.125), -0.708, 0.895)],
          (0, 0.022, 0), eye)
    line('07 Brow %s' % ('R' if s > 0 else 'L'),
         [(x(0.105), -0.710, 0.958), (x(0.195), -0.678, 0.992),
          (x(0.295), -0.640, 1.000)], .009, dark)

# ---------------------------------------------------------------------------
# Cheek guards: slanted white armor plates flanking the face plate.
# ---------------------------------------------------------------------------
for s in (-1, 1):
    x = lambda v: s * v
    # Narrow cheek strip hugging the face, ending well above the chin so it
    # never becomes the big forward-down wedge of the previous versions.
    outline = [(x(0.260), -0.648, 1.00), (x(0.410), -0.560, 0.94),
               (x(0.425), -0.545, 0.72), (x(0.335), -0.600, 0.60),
               (x(0.255), -0.630, 0.66)]
    prism('08 Cheek guard %s' % ('R' if s > 0 else 'L'),
          outline, (x(0.012), -0.006, 0), white)

# ---------------------------------------------------------------------------
# Cheek vent modules: separate thick boxes standing off the helmet, opening
# forward-outward, with real vane depth and a forward guard plate.
# ---------------------------------------------------------------------------
for s in (-1, 1):
    tag = 'R' if s > 0 else 'L'
    # Opening faces FORWARD and slightly outward, so the louvres read in both
    # the front and the three-quarter views (as in the reference). Local axes:
    # eu = horizontal across the opening (~X), ev = up (Z), d = depth along n.
    O = Vector((s * 0.395, -0.375, 0.790))
    n = Vector((s * 0.66, -0.75, 0.0)).normalized()   # forward-outward ~45deg
    eu = Vector((0, 0, 1)).cross(n).normalized()
    ev = Vector((0, 0, 1))
    def P(u, v, d):
        return tuple(O + eu * u + ev * v + n * d)

    # Side armour panel flush to the cheek, opening cut into it (not a box).
    case_pts = [
        (s * 0.32, -0.50, 1.02), (s * 0.475, -0.42, 0.99),
        (s * 0.49, -0.36, 0.56), (s * 0.38, -0.44, 0.44),
        (s * 0.30, -0.50, 0.50), (s * 0.30, -0.50, 0.92),
    ]
    prism('09 Vent %s | side armor' % tag, case_pts, (s * 0.010, 0, 0), white)

    # Deep dark cavity so the recessed louvres throw real shadow.
    inner_uv = [(-0.160, -0.255), (0.160, -0.255), (0.160, 0.240), (-0.160, 0.240)]
    cav_floor = [P(u, v, -0.12) for u, v in inner_uv]
    prism('09 Vent %s | cavity floor' % tag, cav_floor, n * 0.012, dark)
    # side walls of the recess (mid-grey so blades stay readable)
    for k in range(4):
        u0, v0 = inner_uv[k]; u1, v1 = inner_uv[(k + 1) % 4]
        prism('09 Vent %s | cavity wall' % tag,
              [P(u0, v0, -0.12), P(u1, v1, -0.12), P(u1, v1, 0.0), P(u0, v0, 0.0)],
              n * 0.010, edge, .001)

    # Armour frame hugging the opening (shallow rim, not a standing hoop).
    outer_uv = [(-0.200, -0.295), (0.200, -0.295), (0.200, 0.280), (-0.200, 0.280)]
    outer = [P(u, v, 0.006) for u, v in outer_uv]
    inner_f = [P(u, v, 0.006) for u, v in inner_uv]
    ring('09 Vent %s | armor frame' % tag, outer, inner_f, n * 0.010, white)

    # Four bold louvres: broad blades spanning u, stacked in v, tilted rear-up
    # to front-down. Depth span large so each blade's top face catches light.
    for i, v in enumerate([-0.190, -0.060, 0.070, 0.200]):
        a = P(-0.150, v + 0.040, -0.100)   # rear edge, higher
        b = P(0.150, v + 0.040, -0.100)
        c = P(0.150, v - 0.040, 0.012)     # front edge, lower, slightly proud
        d = P(-0.150, v - 0.040, 0.012)
        prism('09 Vent %s | louvre %d' % (tag, i), [a, b, c, d], (0, 0, 0.020), white, .002)

    # circular temple sensor on the cheek above the vent
    center = (s * 0.415, -0.40, 1.015)
    cylinder('09 Vent %s | sensor ring' % tag, center, 0.055, 0.020, edge,
             normal=(s * 0.45, -0.89, 0))
    cylinder('09 Vent %s | sensor lens' % tag,
             (center[0] + s * 0.008, center[1] - 0.016, center[2]),
             0.030, 0.022, dark, normal=(s * 0.45, -0.89, 0))

# ---------------------------------------------------------------------------
# V-fin antennae: two pairs, flat tapering blades.
# ---------------------------------------------------------------------------
# Outer long horns: wide flat blades, swept back (~50 deg) and out, roots tied
# into the gold V armour at the forehead (root y matches the crest/gold plane).
fin('10 V-fin | outer R', (0.155, -0.665, 1.185), (0.90, -0.28, 2.02),
    (0, 1, 0), 0.105, 0.014, gold, flat=True)
fin('10 V-fin | outer L', (-0.155, -0.665, 1.185), (-0.90, -0.28, 2.02),
    (0, 1, 0), 0.105, 0.014, gold, flat=True)
# Inner shorter horns: slimmer, more upright, set just inboard.
fin('10 V-fin | inner R', (0.075, -0.690, 1.230), (0.27, -0.40, 1.82),
    (0, 1, 0), 0.075, 0.013, gold, flat=True)
fin('10 V-fin | inner L', (-0.075, -0.690, 1.230), (-0.27, -0.40, 1.82),
    (0, 1, 0), 0.075, 0.013, gold, flat=True)

# ---------------------------------------------------------------------------
# Neck: short shrouded collar.
# ---------------------------------------------------------------------------
cylinder('11 Neck | collar', (0, -0.02, 0.135), 0.255, 0.24, metal)
cylinder('11 Neck | base', (0, -0.005, 0.045), 0.27, 0.10, dark)

# ---------------------------------------------------------------------------
# Scene / render setup (matches the canonical review camera).
# ---------------------------------------------------------------------------
scene = bpy.context.scene
scene.render.engine = 'BLENDER_EEVEE'
scene.eevee.use_gtao = True
scene.eevee.gtao_distance = .35
scene.eevee.gtao_factor = 1.25
scene.eevee.use_soft_shadows = True
scene.eevee.taa_render_samples = 48
scene.view_settings.view_transform = 'Filmic'
scene.view_settings.look = 'Medium High Contrast'
scene.render.resolution_x = 1000
scene.render.resolution_y = 1000
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'
scene.world.use_nodes = True
scene.world.node_tree.nodes.get('Background').inputs[0].default_value = (.20, .20, .20, 1)
scene.world.node_tree.nodes.get('Background').inputs[1].default_value = .5


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()


for name, loc, power, size in [('Key', (-3, -4, 6), 380, 4),
                               ('Fill', (4, -2, 3), 180, 3),
                               ('Rim', (1, 4, 5), 300, 3)]:
    data = bpy.data.lights.new(name, 'AREA')
    data.energy, data.size = power, size
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = loc
    aim(obj, (0, 0, 1))

data = bpy.data.cameras.new('Review camera')
camera = bpy.data.objects.new('Review camera', data)
scene.collection.objects.link(camera)
scene.camera = camera
camera.data.type = 'ORTHO'
camera.data.ortho_scale = 2.5
views = {'three-quarter': (3, -8, 2.2), 'front': (0, -8, 1.04), 'side': (8, 0, 1.04)}

camera.location = views['three-quarter']
aim(camera, (0, 0, 1.04))
bpy.ops.object.select_all(action='DESELECT')
for obj in root.children:
    obj.select_set(True)
root.select_set(True)
bpy.context.view_layer.objects.active = root
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'rebuild-v7.blend'))

if os.environ.get('DRY'):
    print('REBUILD_V1_BUILD_ONLY_OK objects=%d' % len(root.children))
    raise SystemExit(0)

clay = material('Review | neutral clay', (.40, .40, .40), 0, .65)
scene.view_layers[0].material_override = clay
for name, loc in views.items():
    camera.location = loc
    aim(camera, (0, 0, 1.04))
    scene.render.filepath = str(OUT / 'renders' / ('clay-' + name + '.png'))
    bpy.ops.render.render(write_still=True)

scene.view_layers[0].material_override = None
for name, loc in views.items():
    camera.location = loc
    aim(camera, (0, 0, 1.04))
    scene.render.filepath = str(OUT / 'renders' / ('color-' + name + '.png'))
    bpy.ops.render.render(write_still=True)

print('REBUILD_V1_OK objects=%d' % len(root.children))
