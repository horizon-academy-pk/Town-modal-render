"""stick-blender engine: toon stick figures in real 3D Blender (Cycles CPU + Freestyle ink).
Everything is procedural: no downloads needed for characters. Import inside bpy."""
import bpy, bmesh, math
from mathutils import Vector, Matrix, Euler
sin, cos, pi = math.sin, math.cos, math.pi

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def ease(a, b, t):
    u = clamp((t - a) / (b - a)) if b != a else (1.0 if t >= b else 0.0)
    return u * u * (3 - 2 * u)
def mix(a, b, t): return a + (b - a) * t
def hexc(h):
    h = h.lstrip('#'); c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1]

# ---------------------------------------------------------------- scene / look
def reset(res=(1080, 1920), fps=30, samples=16, line=3.4):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'
    sc.cycles.samples = samples; sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 0; sc.cycles.use_adaptive_sampling = True
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.fps = fps
    sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'
    sc.render.use_freestyle = True; sc.render.line_thickness_mode = 'ABSOLUTE'
    sc.render.line_thickness = line * res[0] / 1080
    vl = sc.view_layers[0]; fs = vl.freestyle_settings
    ls = fs.linesets[0] if fs.linesets else fs.linesets.new('ink')
    ls.select_by_visibility = True; ls.select_by_edge_types = True
    ls.select_silhouette = ls.select_border = ls.select_crease = True
    ls.select_by_collection = True; ls.collection_negation = 'EXCLUSIVE'
    noline = bpy.data.collections.new('NoLine'); sc.collection.children.link(noline)
    ls.collection = noline
    if ls.linestyle is None: ls.linestyle = bpy.data.linestyles.new('ink')
    ls.linestyle.color = (0.04, 0.03, 0.06); ls.linestyle.thickness = line * res[0] / 1080
    fs.crease_angle = math.radians(120)
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = hexc('#1b2350')
    sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 92
    return sc

_mats = {}
LIGHT = Vector((-0.45, -0.7, 0.75)).normalized()
def toon(hexcol, shade=0.72, flat=False, emit=1.0):
    """Cel shader for Cycles: emission colour * 2-tone ramp from normal . key light."""
    key = (hexcol, shade, flat, emit)
    if key in _mats: return _mats[key]
    m = bpy.data.materials.new('t' + hexcol); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links; N.clear()
    out = N.new('ShaderNodeOutputMaterial'); em = N.new('ShaderNodeEmission')
    em.inputs[1].default_value = emit
    L.new(em.outputs[0], out.inputs[0])
    if flat:
        em.inputs[0].default_value = hexc(hexcol)
    else:
        geo = N.new('ShaderNodeNewGeometry'); dot = N.new('ShaderNodeVectorMath'); dot.operation = 'DOT_PRODUCT'
        dot.inputs[1].default_value = LIGHT
        ramp = N.new('ShaderNodeValToRGB'); ramp.color_ramp.interpolation = 'CONSTANT'
        e = ramp.color_ramp.elements; e[0].position = 0; e[0].color = (shade,) * 3 + (1,)
        e[1].position = 0.18; e[1].color = (1, 1, 1, 1)
        rim = ramp.color_ramp.elements.new(0.82); rim.color = (1.08, 1.08, 1.08, 1)
        mul = N.new('ShaderNodeMix'); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'
        mul.inputs[0].default_value = 1; mul.inputs[6].default_value = hexc(hexcol)
        L.new(geo.outputs['Normal'], dot.inputs[0]); L.new(dot.outputs['Value'], ramp.inputs[0])
        L.new(ramp.outputs[0], mul.inputs[7]); L.new(mul.outputs[2], em.inputs[0])
    _mats[key] = m; return m

def _link(o, coll=None):
    (coll or bpy.context.scene.collection).objects.link(o); return o
def noline(o):
    for c in list(o.users_collection): c.objects.unlink(o)
    bpy.data.collections['NoLine'].objects.link(o); return o

def mesh_obj(name, bm, mat, loc=(0, 0, 0), smooth=True, parent=None):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    if smooth:
        for p in me.polygons: p.use_smooth = True
    me.materials.append(mat); o = bpy.data.objects.new(name, me); o.location = loc
    _link(o)
    if parent: o.parent = parent
    return o
def sphere(name, r, mat, loc=(0, 0, 0), scale=(1, 1, 1), parent=None, seg=40):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=r)
    o = mesh_obj(name, bm, mat, loc, parent=parent); o.scale = scale; return o
def box(name, size, mat, loc=(0, 0, 0), parent=None, bevel=0.0):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel: bmesh.ops.bevel(bm, geom=bm.edges[:] + bm.verts[:], offset=bevel, segments=3, affect='EDGES')
    return mesh_obj(name, bm, mat, loc, smooth=bool(bevel), parent=parent)
def cyl(name, r1, r2, h, mat, loc=(0, 0, 0), parent=None, seg=32):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r1, radius2=r2, depth=h)
    o = mesh_obj(name, bm, mat, loc, parent=parent)
    for p in o.data.polygons: p.use_smooth = abs(p.normal.z) < 0.9
    return o
def tube(name, pts, r, mat, order=3):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r
    cu.bevel_resolution = 4; cu.use_fill_caps = True; cu.resolution_u = 12
    sp = cu.splines.new('NURBS'); sp.points.add(len(pts) - 1)
    for b, p in zip(sp.points, pts): b.co = (*p, 1)
    sp.order_u = min(order, len(pts)); sp.use_endpoint_u = True
    o = bpy.data.objects.new(name, cu); o.data.materials.append(mat); _link(o); return o

def key(o, f, *paths):
    for p in paths: o.keyframe_insert(p, frame=f)

# ---------------------------------------------------------------- characters
INK = '#15121c'
CAST = {  # id: skin, shirt, extra
    0: dict(skin='#e0803c', shirt='#7b3fc4', name='Zaid'),     # orange head, purple shirt
    1: dict(skin='#b8743f', shirt='#1fb5a8', name='Bilal', goatee=True),
    2: dict(skin='#c98a55', shirt='#e8553a', name='Ali', glasses=True),
    3: dict(skin='#d18b57', shirt='#ffc61a', name='Sana', hair='pony', female=True),
    4: dict(skin='#a86a3c', shirt='#2f7fe0', name='Hina', hair='bob', female=True),
}
HEAD_R, HEAD_Z = 0.37, 1.74

class Stick:
    """Ball-head stick figure. Pose is computed in python each frame and keyframed.
    Coordinates: root at floor between feet, faces local -Y; yaw rotates about Z."""
    def __init__(s, cid=0, name=None):
        c = CAST[cid]; s.c = c; n = name or c['name']; s.n = n
        ink = toon(INK, .9); skin = toon(c['skin']); shirt = toon(c['shirt'])
        white = toon('#fbf8f0', .86)
        s.root = bpy.data.objects.new(n, None); _link(s.root)
        s.torso = bpy.data.objects.new(n + '_torso', None); _link(s.torso); s.torso.parent = s.root
        s.torso.location = (0, 0, 0.88)
        # shirt: tapered body, sleeves stubs
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=36, radius1=0.2 if not c.get('female') else 0.24,
                              radius2=0.15, depth=0.52)
        bmesh.ops.translate(bm, vec=(0, 0, 0.26), verts=bm.verts)
        bmesh.ops.scale(bm, vec=(1, 0.62, 1), verts=bm.verts)
        s.shirt = mesh_obj(n + '_shirt', bm, shirt, parent=s.torso)
        for sx in (-1, 1):
            sl = sphere(n + '_sleeve', 0.075, shirt, (sx * 0.15, 0, 0.47), (1, .9, 1.2), parent=s.torso, seg=20)
        cyl(n + '_neck', .028, .028, .14, ink, (0, 0, .58), parent=s.torso, seg=12)
        s.head = sphere(n + '_head', HEAD_R, skin, (0, 0, HEAD_Z - .88), parent=s.torso)
        H = s.head
        def on(az, el, out=0.0):  # point on head surface in head-local coords (front = -Y)
            r = HEAD_R + out
            return Vector((r * sin(az) * cos(el), -r * cos(az) * cos(el), r * sin(el)))
        s.eyes = []
        for sx in (-1, 1):
            p = on(sx * 0.33, 0.12, -0.02)
            e = sphere(n + '_eye', .1, white, p, (1, .55, 1.18), parent=H, seg=28)
            e.rotation_euler = (0, 0, sx * 0.33)
            pu = sphere(n + '_pupil', .03, ink, (0, -.085, 0), (1, 1, 1.15), parent=e, seg=14)
            # eyelid = skin half-shell rotating down over the eye
            bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=14, radius=.112)
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -0.001], context='VERTS')
            lid = mesh_obj(n + '_lid', bm, skin, parent=e); lid.scale = (1.02, 1.1, 1.02)
            br = tube(n + '_brow', [(-.09, 0, 0), (0, 0, .025), (.09, 0, 0)], .014, ink)
            br.parent = H; br.location = on(sx * 0.33, 0.47, .012); br.rotation_euler = (-.47, 0, sx * .33)
            s.eyes.append(dict(e=e, pu=pu, lid=lid, br=br, sx=sx, bz=br.location.z))
        # ears
        for sx in (-1, 1):
            sphere(n + '_ear', .06, skin, on(sx * 1.45, 0.02, -.01), (.6, 1, 1), parent=H, seg=16)
        # mouth: a bezier tube with 3 keyed points (head-local)
        s.mouth = tube(n + '_mouth', [(-.07, 0, 0), (0, 0, -.02), (.07, 0, 0)], .011, ink)
        s.mouth.parent = H; s.mouth.location = on(0, -0.5, .008); s.mouth.rotation_euler = (.5, 0, 0)
        s.mouth_o = sphere(n + '_mo', .045, ink, on(0, -0.5, -.01), (1, .5, 1.2), parent=H, seg=16)
        s.mouth_o.rotation_euler = (.5, 0, 0)
        if c.get('goatee'):
            sphere(n + '_goatee', .04, ink, on(0, -.72, -.005), (1, .6, 1.4), parent=H, seg=12)
        if c.get('glasses'):
            for e in s.eyes:
                g = bpy.data.objects.new(n + '_gl', None)
                rim = tube(n + '_rim', [(0, -.07, .12 * k) for k in (1,)] * 0 + [(.12 * cos(a), -.07, .13 * sin(a)) for a in [i * pi / 6 for i in range(13)]], .012, ink)
                rim.parent = e['e']
        if c.get('hair') == 'pony':
            hair = toon('#2b1a14')
            sphere(n + '_hairc', HEAD_R * 1.03, hair, (0, .03, .05), (1, 1, .9), parent=H).scale = (1.0, 1.0, .82)
            sphere(n + '_pony', .11, hair, (0, .36, .02), (1, 1.3, 1.5), parent=H, seg=20)
        if c.get('hair') == 'bob':
            hair = toon('#2b1a14')
            sphere(n + '_hairb', HEAD_R * 1.06, hair, (0, .05, .03), (1.02, 1, .95), parent=H)
        # limbs (world-space curves, keyed per frame) + hands + shoes
        s.limbs = {k: tube(n + '_' + k, [(0, 0, 0)] * 3, .021, ink) for k in ('la', 'ra', 'll', 'rl')}
        s.hands = {k: sphere(n + '_hand', .05, ink, scale=(1, .8, 1.25), seg=16) for k in ('la', 'ra')}
        s.shoes = {}
        for k in ('ll', 'rl'):
            bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=1)
            bmesh.ops.scale(bm, vec=(.07, .13, .055), verts=bm.verts)
            bmesh.ops.translate(bm, vec=(0, -.045, .045), verts=bm.verts)
            s.shoes[k] = mesh_obj(n + '_shoe', bm, ink)
        s.shadow = None

    # ------------------------------------------------------------ pose helpers
    def world(s, yaw, base, v):
        c, sn = cos(yaw), sin(yaw)
        return Vector((base.x + v.x * c - v.y * sn, base.y + v.x * sn + v.y * c, base.z + v.z))

    def pose(s, f, x, y, yaw=0.0, bob=0.0, lean=0.0, head_yaw=0.0, head_tilt=0.0, head_nod=0.0,
             hands=None, feet=None, gaze=(0, 0), lid=0.25, blink=0.0, brow=0.0, mouth='smirk', squash=1.0):
        """hands/feet: dict side->(world Vector) targets. Missing => rest pose."""
        base = Vector((x, y, 0))
        s.root.location = (x, y, bob); s.root.rotation_euler = (0, 0, yaw); key(s.root, f, 'location', 'rotation_euler')
        s.torso.rotation_euler = (lean, 0, 0); s.torso.scale = (1 / math.sqrt(squash), 1 / math.sqrt(squash), squash)
        key(s.torso, f, 'rotation_euler', 'scale')
        s.head.rotation_euler = (head_nod, head_tilt, head_yaw); key(s.head, f, 'rotation_euler')
        # torso local -> world for shoulders / hips (lean about X at torso origin)
        def tw(v):
            v = Vector(v); ry = v.y * cos(lean) - v.z * sin(lean); rz = v.y * sin(lean) + v.z * cos(lean)
            return s.world(yaw, base, Vector((v.x, ry, rz * squash + .88 + bob)))
        hands = hands or {}; feet = feet or {}
        for side, sx in (('la', -1), ('ra', 1)):
            sh = tw((sx * .16, 0, .45))
            h = hands.get(side) or s.world(yaw, base, Vector((sx * .27, .02, .4 + bob)))
            el = (sh + h) / 2 + s.world(yaw, Vector((0, 0, 0)), Vector((sx * .07, .05, -.04)))
            s._limb(f, side, sh, el, h)
            s.hands[side].location = h; key(s.hands[side], f, 'location')
        for side, sx in (('ll', -1), ('rl', 1)):
            hp = tw((sx * .08, 0, .02))
            ft, lift = feet.get(side, (s.world(yaw, base, Vector((sx * .11, 0, 0))), 0.0))
            kn = (hp + ft) / 2 + s.world(yaw, Vector((0, 0, 0)), Vector((sx * .015, -.06 - .12 * lift, 0)))
            s._limb(f, side, hp, kn, ft + Vector((0, 0, .05)))
            sh = s.shoes[side]; sh.location = ft; sh.rotation_euler = (-.5 * lift, 0, yaw)
            key(sh, f, 'location', 'rotation_euler')
        # face
        gx, gy = gaze
        for e in s.eyes:
            e['pu'].location = (gx * .05, -.085 + abs(gx) * .01, gy * .055); key(e['pu'], f, 'location')
            close = clamp(max(lid, blink))
            e['lid'].rotation_euler = (math.radians(mix(-95, 90, close)) , 0, 0); key(e['lid'], f, 'rotation_euler')
            e['br'].location.z = e['bz'] + brow * .045
            e['br'].rotation_euler.y = -e['sx'] * brow * .25; key(e['br'], f, 'location', 'rotation_euler')
        shapes = {'smirk': ((-.07, 0, .01), (.0, 0, -.018), (.075, 0, .028)), 'grin': ((-.08, 0, .02), (0, 0, -.04), (.08, 0, .02)),
                  'flat': ((-.06, 0, 0), (0, 0, 0), (.06, 0, 0)), 'sad': ((-.07, 0, -.02), (0, 0, .02), (.07, 0, -.02))}
        o = mouth in ('o', 'gasp')
        pts = shapes.get(mouth, shapes['flat'])
        for b, p in zip(s.mouth.data.splines[0].points, pts):
            b.co = (*(p if not o else (0, 0, 0)), 1); b.keyframe_insert('co', frame=f)
        sc = (1, .5, 1.2) if mouth == 'o' else (1.6, .5, 2.0) if mouth == 'gasp' else (0.001, .001, .001)
        s.mouth_o.scale = sc; key(s.mouth_o, f, 'scale')

    def _limb(s, f, k, a, b, c):
        pts = s.limbs[k].data.splines[0].points
        b2 = b * 2 - (a + c) / 2  # NURBS passes near the middle: push control so the bend reads
        for bp, p in zip(pts, (a, b * .5 + b2 * .5, c)):
            bp.co = (*p, 1); bp.keyframe_insert('co', frame=f)

# ---------------------------------------------------------------- glide walk
def glide(path_fn, u, stride=.55, lift=.035):
    """Cartoon 'slide' walk: feet barely lift, body glides far. path_fn(u)->(x,y,yaw, dist).
    Returns dict for pose(): x,y,yaw,bob,feet,arm swing."""
    x, y, yaw, dist = path_fn(u)
    ph = dist / stride * pi
    feet = {}; swing = {}
    fwd = Vector((-sin(yaw) * -1, cos(yaw) * -1, 0))  # local -Y rotated = facing
    fwd = Vector((sin(yaw) * 1, -cos(yaw), 0))
    for side, sx, off in (('ll', -1, 0), ('rl', 1, pi)):
        p = ph + off
        slide = .17 * sin(p)  # feet glide fore/aft, smoothly, never planted hard
        up = lift * max(0, cos(p)) ** 2
        base = Vector((x, y, 0)) + Vector((cos(yaw), sin(yaw), 0)) * sx * .1
        feet[side] = (base + fwd * slide + Vector((0, 0, up)), up / lift if lift else 0)
        swing[side] = sin(p)
    bob = .018 * abs(sin(ph))
    return dict(x=x, y=y, yaw=yaw, bob=bob, feet=feet, swing=swing, fwd=fwd)

def arm_swing(ch, g, amt=.12, sides=('la', 'ra')):
    yaw = g['yaw']; base = Vector((g['x'], g['y'], 0)); out = {}
    for side, sx, leg in (('la', -1, 'rl'), ('ra', 1, 'll')):
        if side in sides:
            out[side] = ch.world(yaw, base, Vector((sx * .27, -amt * g['swing'][leg], .42 + g['bob'])))
    return out

# ---------------------------------------------------------------- camera
def camera(name='cam', lens=35):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.clip_end = 400
    c = bpy.data.objects.new(name, cd); _link(c); bpy.context.scene.camera = c
    t = bpy.data.objects.new(name + '_t', None); _link(t)
    tr = c.constraints.new('TRACK_TO'); tr.target = t; tr.track_axis = 'TRACK_NEGATIVE_Z'; tr.up_axis = 'UP_Y'
    return c, t

def shot_cam(c, t, f, pos, look, lens=None):
    c.location = pos; t.location = look; key(c, f, 'location'); key(t, f, 'location')
    if lens: c.data.lens = lens; c.data.keyframe_insert('lens', frame=f)

def smooth_all():
    """Bezier ease on every camera key (organic moves); constant on cut keys is set by caller."""
    for a in bpy.data.actions:
        for fc in getattr(a, 'fcurves', []):
            for k in fc.keyframe_points: k.interpolation = 'BEZIER'
