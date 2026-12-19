# "I Walked" - Walter Carr (Pelham, Alabama, July 2018). Bloxy Director Mode V3, Sidewalk camera method.
# usage: python3 episode.py <part 0..19 | -1> [frames...]     env PREVIEW=1 -> 360x640 low samples, FINAL -> 720x1280
import os, sys, math, json
from math import pi, sin, cos
from pathlib import Path
HERE = Path(__file__).resolve().parent
root = Path(os.environ.get('BT_ASSETS', '/home/claude/town-assets'))
sys.path.insert(0, str(root/'code')); os.environ['BT_ASSETS'] = str(root)
import bpy as b, bmesh, numpy as np
from mathutils import Vector as V, Matrix as M
import bt_avatar, bt_perform, bt_face

FPS = 30; END = 97.4; NF = int(END*FPS)
PREVIEW = os.environ.get('PREVIEW', '1') == '1'
OUT = Path(os.environ.get('OUT', str(HERE/'out')))
OUT.mkdir(parents=True, exist_ok=True)
VEH = HERE/'veh'; SCR = HERE/'screens'

# ---------------------------------------------------------------- shot table (global seconds, cut on the voice)
CUTS = [0, .86, 1.80, 3.40, 7.07, 8.83, 11.70, 14.65, 17.31, 18.73, 20.26, 22.70, 24.06, 25.23, 28.51,
        30.69, 31.89, 33.41, 36.79, 39.60, 40.90, 43.35, 46.88, 49.63, 51.20, 53.98, 55.50, 58.62, 61.19,
        64.49, 65.91, 68.36, 70.76, 74.48, 77.10, 79.77, 82.60, 85.91, 88.03, 89.08, 92.70, END]
KIND = ['street']*4 + ['home']*10 + ['street']*12 + ['diner'] + ['drive'] + ['lamey']*5 + ['lamey', 'office', 'drive2'] + ['day']*5
assert len(KIND) == len(CUTS)-1, (len(KIND), len(CUTS))

def ease(x): x = min(1, max(0, x)); return x*x*(3-2*x)
def shot_index(t): return int(np.searchsorted(CUTS, t, side='right'))-1

# ---------------------------------------------------------------- helpers (Sidewalk episode style)
def obj(n, d=None):
    o = b.data.objects.new(n, d); S.collection.objects.link(o); return o
def material(c, metal=0, glow=0, rough=.45):
    k = (c, metal, glow, rough)
    if k in mats: return mats[k]
    m = b.data.materials.new(c); m.use_nodes = True; bs = m.node_tree.nodes['Principled BSDF']
    col = tuple((v/255)**2.2 for v in bytes.fromhex(c))+(1,)
    bs.inputs['Base Color'].default_value = col; bs.inputs['Roughness'].default_value = rough; bs.inputs['Metallic'].default_value = metal
    bs.inputs['Emission Color'].default_value = col; bs.inputs['Emission Strength'].default_value = glow
    mats[k] = m; return m
def imgmat(path, glow=1.4):
    m = b.data.materials.new(Path(path).stem); m.use_nodes = True; nt = m.node_tree; bs = nt.nodes['Principled BSDF']
    tx = nt.nodes.new('ShaderNodeTexImage'); tx.image = b.data.images.load(str(path))
    nt.links.new(tx.outputs[0], bs.inputs['Base Color']); nt.links.new(tx.outputs[0], bs.inputs['Emission Color'])
    bs.inputs['Emission Strength'].default_value = glow; bs.inputs['Roughness'].default_value = .25; return m
def finish(o, mat, pos, par, bevel):
    o.data.materials.append(mat); o.parent = par; o.location = pos
    if bevel:
        m = o.modifiers.new('bevel', 'BEVEL'); m.width = bevel; m.segments = 2; m.harden_normals = True
    return o
def box(c, pos, d, par=None, bev=.03, **kw):
    b.ops.mesh.primitive_cube_add(size=1); o = b.context.object; o.data.transform(M.Diagonal((*d, 1)))
    return finish(o, c if isinstance(c, b.types.Material) else material(c, **kw), pos, par, bev)
def cyl(c, pos, r, h, par=None, seg=24, **kw):
    b.ops.mesh.primitive_cylinder_add(vertices=seg, radius=r, depth=h)
    return finish(b.context.object, material(c, **kw), pos, par, min(.02, h*.1))
def sphere(c, pos, r, par=None, **kw):
    b.ops.mesh.primitive_uv_sphere_add(radius=r, segments=16, ring_count=8); o = b.context.object
    b.ops.object.shade_smooth(); return finish(o, material(c, **kw), pos, par, 0)
def text(t, c, pos, w, par=None, h=.75, glow=0):
    d = b.data.curves.new('t', 'FONT'); d.body = t; d.align_x = 'CENTER'; d.align_y = 'CENTER'; d.extrude = .01
    fp = root/'fonts'
    fonts = sorted(fp.glob('*.ttf')) if fp.exists() else []
    if fonts: d.font = b.data.fonts.load(str(fonts[0]))
    o = obj('type', d); finish(o, material(c, glow=glow), pos, par, 0); o.rotation_euler.x = pi/2; b.context.view_layer.update()
    k = min(h/max(o.dimensions.y, 1e-3), w/max(o.dimensions.x, 1e-3)); o.scale = (k,)*3; return o
def light(p, tar, w, size, col, kind='AREA'):
    d = b.data.lights.new('l', kind); o = obj('light', d); o.location = p
    o.rotation_euler = (V(tar)-V(p)).to_track_quat('-Z', 'Y').to_euler(); d.energy = w
    if kind == 'AREA': d.shape = 'DISK'; d.size = size
    else: d.shadow_soft_size = size
    d.color = col; return o
def glb(path, scale=1.0, loc=(0, 0, 0), rz=0.0):
    b.ops.object.select_all(action='DESELECT'); b.ops.import_scene.gltf(filepath=str(path))
    ls = list(b.context.selected_objects); par = obj(Path(path).stem)
    for o in ls:
        if not o.parent: o.parent = par
    par.scale = (scale,)*3; par.location = loc; par.rotation_euler.z = rz; return par
def kenney(kit, name, scale, loc, rz=0.0): return glb(root/'kenney'/kit/(name+'.glb'), scale, loc, rz)
def screen(name, par, pos, w, h, rot=(pi/2, 0, 0), glow=1.6):
    b.ops.mesh.primitive_plane_add(size=1); o = b.context.object; o.scale = (w, h, 1); o.rotation_euler = rot
    return finish(o, imgmat(SCR/(name+'.png'), glow), pos, par, 0)

def phone_prop(scr):
    """a phone the size of a Town hand: dark body + glowing screen image (faces the holder's eyes)"""
    p = obj('Phone'); box('15171c', (0, 0, 0), (.62, .07, 1.18), p, .03)
    screen(scr, p, (0, -.04, 0), .56, 1.1, (pi/2, 0, 0)); return p

def worldcol(top, horizon, strength):
    w = b.data.worlds.new('w'); S.world = w; w.use_nodes = True; nt = w.node_tree; bg = nt.nodes['Background']
    sky = nt.nodes.new('ShaderNodeTexGradient'); mp = nt.nodes.new('ShaderNodeMapping'); tc = nt.nodes.new('ShaderNodeTexCoord')
    ramp = nt.nodes.new('ShaderNodeValToRGB'); sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs[0]); nt.links.new(sep.outputs['Z'], ramp.inputs[0])
    ramp.color_ramp.elements[0].position = .5; ramp.color_ramp.elements[0].color = (*horizon, 1)
    ramp.color_ramp.elements[1].position = .75; ramp.color_ramp.elements[1].color = (*top, 1)
    nt.links.new(ramp.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = strength

# ---------------------------------------------------------------- cast (real Town avatars, rig + faces + performer)
def cast(key, asset, acts, look='cam', iris='#3a2412', **kw):
    av = bt_avatar.load(asset, tag=key)
    bt_face.FACESTYLES[key] = dict(iris=iris, lashes=kw.pop('lashes', False))
    fc = bt_avatar.add_face(av, cache.folder, key)
    e = dict(id=key, cast=key, act=acts, face=acts[0][2], talk=False, look=look, idleAnim='stylish_idle', relaxArms=.9, **kw)
    perf = bt_perform.Performer(dict(av=av, face=fc), e, dict(line='', chars=[e], calm=True), 1, [], END+1, [key],
                                ([0]*int((END+1)*50), 50), cache, key, seed=hash(key) % 97)
    assert av['arm'].type == 'ARMATURE' and fc
    return dict(arm=av['arm'], p=perf, av=av)

def place(a, pos, yaw, t, pose='idle', dist=0.0, sit=None, look=None):
    """yaw: direction the actor FACES (radians, 0 = +Y). Town avatars face -Y at rz=0."""
    arm = a['arm']; arm.location = pos; arm.rotation_euler = (0, 0, yaw+pi); b.context.view_layer.update()
    st = dict(pose='idle', ts=1)
    if pose in ('walk', 'holdwalk', 'run'): st = dict(pose=pose, ts=1, wt=dist/5.0, mv=1.0)
    a['p'].e['sit'] = bool(sit)
    if look is not None: a['p'].pl['looks'] = [(0.0, list(look))]
    a['p'].frame(t, st, list(CAM.location), {})
def set_screen(a, name):
    ob = a['p'].held
    if not ob: return
    img = b.data.images.load(str(SCR/(name+'.png')), check_existing=True)
    for c in ob.children_recursive:
        for sl in getattr(c, 'material_slots', []):
            if sl.material and sl.material.node_tree:
                for n in sl.material.node_tree.nodes:
                    if n.type == 'TEX_IMAGE': n.image = img
def yaw_to(p, q): return math.atan2(-(q[0]-p[0]), q[1]-p[1])
def phone_pos(a):
    b.context.view_layer.update(); return a['p'].held.matrix_world.translation.copy()
def hide(a, h=True):
    for o in [a['arm']]+list(a['arm'].children_recursive):
        o.hide_render = h
def hand(a, side='RightHand'):
    b.context.view_layer.update(); arm = a['arm']; h = arm.pose.bones[side]
    return arm.matrix_world @ ((h.head+h.tail)*.5)
def head(a):
    b.context.view_layer.update(); arm = a['arm']; h = arm.pose.bones['Head']
    return arm.matrix_world @ h.head

# ---------------------------------------------------------------- camera (scripts/sidewalk_camera.py motion law)
def cam_move(t, i, eye0, eye1, aim0, aim1, lens=22, roll=0.0):
    u = (t-CUTS[i])/max(1e-3, CUTS[i+1]-CUTS[i]); u = min(1, max(0, u)); u = .46*u+.54*ease(u)
    eye = V(eye0).lerp(V(eye1), u); aim = V(aim0).lerp(V(aim1), u)
    CAM.location = eye; CAM.rotation_euler = (aim-eye).to_track_quat('-Z', 'Y').to_euler()
    CAM.rotation_euler.rotate_axis('Z', roll*(1-2*u)); CAM.data.lens = lens
    CAM.data.dof.focus_distance = (aim-eye).length
    if FILL:
        FILL.location = eye+V((.6, 0, 1.2)); FILL.rotation_euler = (aim-FILL.location).to_track_quat('-Z', 'Y').to_euler()
        FILL.data.energy = min(900, (eye-aim).length**2*7)*FILLK

# ---------------------------------------------------------------- sets
def base_scene(blend=None):
    global S, mats, cache, CAM, FILL, FILLK
    if blend: b.ops.wm.open_mainfile(filepath=str(blend), load_ui=False)
    else: b.ops.wm.read_factory_settings(use_empty=True)
    S = b.context.scene; S.render.engine = 'CYCLES'; S.cycles.device = 'CPU'
    S.cycles.samples = 6 if PREVIEW else int(os.getenv('SAMPLES', '48')); S.cycles.use_denoising = True
    S.cycles.max_bounces = 3 if PREVIEW else 7; S.cycles.diffuse_bounces = 2; S.cycles.glossy_bounces = 2; S.cycles.transparent_max_bounces = 6
    S.cycles.sample_clamp_indirect = 3; S.cycles.use_adaptive_sampling = not PREVIEW
    S.render.resolution_x, S.render.resolution_y = (360, 640) if PREVIEW else (720, 1280); S.render.resolution_percentage = 100
    S.render.image_settings.file_format = 'JPEG'; S.render.image_settings.quality = 95; S.render.fps = FPS
    S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Medium High Contrast'; S.view_settings.exposure = 0
    mats = {}; cache = bt_face.FaceCache(str(HERE/'faces_temp'))
    CAM = obj('Camera', b.data.cameras.new('Portrait')); S.camera = CAM; CAM.data.sensor_width = 32; CAM.data.sensor_fit = 'AUTO'
    CAM.data.clip_start = .04; CAM.data.clip_end = 900; CAM.data.dof.use_dof = True; CAM.data.dof.aperture_fstop = 2.2
    FILL = None; FILLK = 1.0

A = {}   # actors of the current setup
def setup(kind):
    global A, FILL, FILLK, POLICE, POLICE2, CAR, TRUCK, SUV, PHONE, LIGHTS, BOXES, KEYS, SMOKE, STOOL_Y
    A = {}; LIGHTS = []
    if kind in ('street', 'drive'):
        base_scene(root/'sets'/'hollowmere.blend')
        night = kind == 'street'
        worldcol((.006, .012, .035) if night else (.10, .17, .32), (.03, .05, .11) if night else (.62, .48, .40), 1.0)
        for o in list(S.objects):
            if o.type == 'LIGHT':
                o.data.energy = 2300 if night else 300; o.data.color = (1, .70, .42); o.data.shadow_soft_size = .5
            if o.type == 'MESH' and o.name.startswith('car') and o.name[3:4].isdigit() and int(o.name[3]) in (0, 1, 2): o.hide_render = True   # keep the walking lane clear
        moon = obj('moon', b.data.lights.new('moon', 'SUN')); moon.data.energy = .35 if night else 3.2
        moon.data.color = (.55, .68, 1) if night else (1, .78, .55); moon.rotation_euler = (.95, .25, 2.3) if night else (1.25, .1, 1.2); moon.data.angle = .1
        S.view_settings.exposure = .25 if night else 0
        FILL = light((0, 0, 3), (0, 1, 3), 300, 3, (.85, .9, 1)); FILLK = .7
        POLICE = glb(VEH/'police.glb', 3.4, (-2.6, -200, 0), 0); POLICE2 = glb(VEH/'police.glb', 3.4, (-2.6, -200, 0), 0)
        for car in (POLICE, POLICE2):
            r = light((0, 0, 0), (0, 0, -1), 0, .6, (1, .03, .02), 'POINT'); bl = light((0, 0, 0), (0, 0, -1), 0, .6, (.05, .2, 1), 'POINT')
            r.parent = car; bl.parent = car; r.location = (-.35, .05, 1.42); bl.location = (.35, .05, 1.42); LIGHTS.append((r, bl))
        A['w'] = cast('w', 'pov_sam', [(0, 'idle', 'determined'), (36.8, 'idle', 'tired'), (39.6, 'sigh', 'sad'), (43.6, 'idle', 'surprised'),
                                       (47.5, 'idle', 'nervous'), (49.7, 'talk', 'determined'), (51.3, 'nod', 'determined'), (54.2, 'idle', 'surprised'),
                                       (56.0, 'laugh', 'happy')])
        A['o1'] = cast('o1', 'police', [(0, 'idle', 'curious'), (49.7, 'hips', 'curious'), (52.0, 'nod', 'proud'), (54.0, 'idle', 'happy')])
        A['o2'] = cast('o2', 'coach', [(0, 'idle', 'curious'), (55.0, 'wave', 'happy')])
        A['o3'] = cast('o3', 'pov_dad', [(0, 'idle', 'calm')])
        PHONE = None
    elif kind in ('home',):
        base_scene(); suburb(night=True)
        A['w'] = cast('w', 'pov_sam', [(0, 'idle', 'happy'), (8.9, 'hold', 'happy'), (11.8, 'read', 'excited'), (14.9, 'idle', 'surprised'),
                                       (15.6, 'gasp', 'shocked'), (17.3, 'call', 'worried'), (18.9, 'idle', 'sad'), (20.3, 'read', 'worried'),
                                       (22.75, 'idle', 'determined'), (24.1, 'read', 'determined'), (25.3, 'idle', 'determined')], prop='phone', screen=str(SCR/'job.png'))
    elif kind == 'diner':
        base_scene(root/'sets'/'bar.blend'); diner()
        A['w'] = cast('w', 'pov_sam', [(0, 'laugh', 'laugh'), (57.0, 'idle', 'happy')], sit=True)
        A['o1'] = cast('o1', 'police', [(0, 'talk', 'happy'), (56.8, 'laugh', 'laugh')], sit=True)
        A['o2'] = cast('o2', 'coach', [(0, 'clap', 'laugh')], sit=True)
        A['o3'] = cast('o3', 'pov_dad', [(0, 'idle', 'happy')], sit=True)
    elif kind in ('lamey', 'day'):
        base_scene(); suburb(night=False, warm=kind == 'day')
        A['w'] = cast('w', 'pov_sam', [(0, 'idle', 'calm'), (64.6, 'idle', 'calm'), (66.0, 'shake', 'happy'), (66.9, 'hold', 'determined'),
                                       (68.4, 'hold', 'calm'), (70.8, 'idle', 'proud'), (82.7, 'idle', 'happy'), (83.0, 'reach', 'happy'),
                                       (84.4, 'idle', 'happy'), (86.0, 'idle', 'surprised'), (86.8, 'gasp', 'starstruck'), (88.0, 'cheer', 'joy'),
                                       (89.1, 'idle', 'proud'), (92.8, 'wave', 'joy')])
        A['j'] = cast('j', 'pov_mom', [(0, 'idle', 'happy'), (64.5, 'beckon', 'happy'), (66.2, 'idle', 'surprised'), (68.4, 'talk', 'curious'),
                                       (71.6, 'gasp', 'shocked'), (74.5, 'read', 'excited'), (76.0, 'idle', 'proud'), (88.2, 'clap', 'joy')],
                      iris='#3d6f8f', lashes=True, prop='phone', screen=str(SCR/'post.png'))
        A['c'] = cast('c', 'pov_dad', [(0, 'hold', 'calm'), (71.6, 'hold', 'surprised'), (88.2, 'clap', 'happy')])
        A['l'] = cast('l', 'top_man', [(0, 'idle', 'happy'), (83.0, 'reach', 'happy'), (84.4, 'idle', 'happy'), (85.95, 'present', 'proud'),
                                     (88.2, 'clap', 'joy')])
    elif kind == 'office':
        base_scene(root/'sets'/'office.blend')
        S.view_settings.exposure = .7
        A['l'] = cast('l', 'top_man', [(0, 'type', 'calm'), (77.9, 'idle', 'surprised'), (78.6, 'gasp', 'starstruck'), (79.2, 'idle', 'determined')])
        laptop = obj('Laptop'); box('2a2d35', (0, 0, 0), (2.4, 1.6, .08), laptop); lid = box('2a2d35', (0, .78, .78), (2.4, .08, 1.6), laptop)
        screen('post_wide', laptop, (0, .72, .78), 2.2, 1.45, (pi/2, 0, pi))
        PHONE = laptop
        FILL = light((0, 0, 3), (0, 1, 3), 300, 3, (1, .88, .74)); FILLK = .8
    elif kind == 'drive2':
        base_scene(root/'sets'/'hollowmere.blend')
        worldcol((.18, .34, .66), (.86, .74, .58), 1.0)
        for o in list(S.objects):
            if o.type == 'LIGHT': o.hide_render = True
        sun = obj('sun', b.data.lights.new('sun', 'SUN')); sun.data.energy = 4.2; sun.data.color = (1, .86, .68); sun.rotation_euler = (.75, .15, .9); S.view_settings.exposure = .5; sun.data.angle = .1
        SUV = glb(VEH/'suv.glb', 3.5, (2.6, -60, 0), pi)
        FILL = None

def suburb(night, warm=False):
    """Homewood / Pelham suburb from the Kenney suburban kit at Town scale: houses, driveways, fences, trees, street"""
    global CAR, TRUCK, SUV, PHONE, BOXES, KEYS, SMOKE
    K = 15.0
    # street + verge
    box('3a3d42', (0, -30, -.05), (400, 18, .1), bev=0, rough=.8)
    for x in range(-200, 201, 14): box('e8c44a' if not night else 'b89a3c', (x, -30, .01), (6, .35, .02), bev=0)
    box('5f7d3b' if not night else '24331c', (0, 20, -.06), (400, 82, .1), bev=0, rough=.95)
    box('a7a49c' if not night else '4a4a4c', (0, -19.5, .05), (400, 3.4, .2), bev=0, rough=.85)   # sidewalk
    houses = [('building-type-a', 0), ('building-type-k', -34), ('building-type-c', 34), ('building-type-f', -68), ('building-type-h', 68),
              ('building-type-d', 102), ('building-type-e', -102)]
    for nm, x in houses: kenney('suburban', nm, K, (x, 0, 0), 0)
    for x in (-50, -18, 18, 50, 86, -86): kenney('suburban', 'tree-large', K*.95, (x, -8+((x*7) % 5), 0))
    for x in (-34, 34, -68, 68): kenney('suburban', 'fence-low', K, (x+9, -13, 0))
    kenney('suburban', 'driveway-long', K*2.2, (13, -14, 0), 0)
    CAR = glb(VEH/'sedan.glb', 3.6, (13, -11, 0), pi)
    TRUCK = glb(VEH/'delivery.glb', 3.6, (-16, -24.5, 0), -pi/2)
    sign = obj('Bellhops'); sign.parent = TRUCK
    box('f2f2f2', (.77, .2, 1.05), (.02, 1.9, .55), sign, 0); text('BELLHOPS', 'f26b1d', (.79, .2, 1.05), 1.7, sign, .3)
    sign.children[1].rotation_euler = (pi/2, 0, pi/2)
    SUV = glb(VEH/'suv.glb', 3.6, (-34, -24.5, 0), pi/2)
    BOXES = []
    for i, (x, y, z) in enumerate([(-6, -15, 0), (-4.2, -15.4, 0), (-5.1, -15.1, 1.7), (-27, -21, 0), (-25.3, -21.2, 0)]):
        bx = box('b9875a', (x, y, z+.85), (1.7, 1.5, 1.7), bev=.04, rough=.9); box('d8c49a', (0, 0, .86), (1.72, .35, .02), bx, 0); BOXES.append(bx)
    KEYS = obj('Keys'); cyl('c8ccd2', (0, 0, 0), .16, .04, KEYS, metal=.9, rough=.2).rotation_euler.x = pi/2
    box('202226', (0, 0, -.38), (.22, .05, .42), KEYS, .02); box('c8ccd2', (.0, 0, -.72), (.08, .02, .38), KEYS, 0, metal=.9, rough=.2)
    KEYS.scale = (2.2,)*3; KEYS.location = (0, 0, -50)
    SMOKE = []
    if night:
        for i in range(9):
            sm = sphere('8a8d92', (0, 0, -50), .9); sm.data.materials[0] = smoke_mat(); SMOKE.append(sm)
        worldcol((.008, .014, .04), (.05, .06, .11), 1.0)
        S.view_settings.exposure = .35
        moon = obj('moon', b.data.lights.new('moon', 'SUN')); moon.data.energy = .45; moon.data.color = (.55, .68, 1); moon.rotation_euler = (.9, .3, 2.6)
        light((1.5, -9.5, 9.5), (3, -14, 0), 700, 1.2, (1, .72, .45))       # porch light
        light((13, -40, 14), (13, -14, 0), 900, 3, (1, .74, .46), 'SPOT').data.spot_size = 1.2   # street lamp
        for x in (-34, 34, 68): light((x+1, -9.5, 9.5), (x, -14, 0), 450, 1.2, (1, .72, .45))
        for x in (0, -34, 34): box('ffcf8a', (x+4.5, -7.7, 6), (2.4, .05, 2.2), glow=2.2, bev=0)   # lit windows
    else:
        worldcol((.22, .42, .78), (.92, .80, .66) if not warm else (1.0, .74, .52), 1.1)
        sun = obj('sun', b.data.lights.new('sun', 'SUN')); sun.data.energy = 3.4 if not warm else 3.0
        sun.data.color = (1, .9, .76) if not warm else (1, .74, .5); sun.rotation_euler = (.95, .2, .6) if not warm else (1.22, .1, .4); sun.data.angle = .08
        S.view_settings.exposure = 0
    globals()['FILL'] = light((0, 0, 3), (0, 1, 3), 300, 3, (1, .88, .74)); globals()['FILLK'] = .6
    PHONE = None
def smoke_mat():
    m = b.data.materials.new('smoke'); m.use_nodes = True; nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != 'OUTPUT_MATERIAL': nt.nodes.remove(n)
    v = nt.nodes.new('ShaderNodeVolumePrincipled'); v.inputs['Density'].default_value = .9; v.inputs['Color'].default_value = (.7, .72, .75, 1)
    nt.links.new(v.outputs[0], nt.nodes['Material Output'].inputs['Volume']); return m
def diner():
    """the all-night diner: the bar set re-dressed with plates, mugs and pancakes, warm morning practicals"""
    global FILL, FILLK, STOOL_Y
    S.view_settings.exposure = .15
    for o in S.objects:
        if o.type == 'LIGHT' and 'neon' in o.name: o.data.color = (1, .85, .6)
    FILL = light((0, 0, 3), (0, 1, 3), 300, 3, (1, .86, .7)); FILLK = .8
    for i, x in enumerate((-4.5, -1.5, 1.5, 4.5)):
        cyl('f4f1ea', (x, 3.2, 3.55), .75, .06, rough=.3); cyl('c98a3e', (x, 3.2, 3.62), .5, .1, rough=.6)
        cyl('eae6de', (x+.9, 3.0, 3.75), .22, .45, rough=.3)
    STOOL_Y = 1.0

# ---------------------------------------------------------------- per-frame direction
def walter_street(t):
    """Walter's route: the opening walk (t<7) and the long night walk (28.5-43)"""
    if t < 7.07: d = 4.6*t; return V((-6.3, -60+d, .3)), d
    if t < 36.79: d = 4.4*(t-28.51); return V((-6.3, -10+d, .3)), d
    d = 4.4*(36.79-28.51)+2.6*min(t-36.79, 4.1); return V((-6.3, -10+d, .3)), d

def frame(f):
    t = f/FPS; i = shot_index(t); k = KIND[i]; w = A.get('w')
    for a in A.values(): hide(a, False)
    if k == 'street':
        P, d = walter_street(t); x, y = P.x, P.y
        o1, o2, o3 = A['o1'], A['o2'], A['o3']
        for a in (o2, o3): hide(a)
        hide(o1, t < 46.88)
        POLICE.location = (-2.4, -200, 0); POLICE2.location = (-2.4, -200, 0)
        for r, bl in LIGHTS: r.data.energy = bl.data.energy = 0
        sit = 40.9 <= t < 49.9
        stand_y = walter_street(43.0)[0].y
        if i == 0: cam_move(t, i, (x+1.3, y-1.6, .65), (x+2.1, y-3.4, 1.2), (x, y+.8, .45), (x, y+1.4, 1.3), 22, .047)
        elif i == 1: cam_move(t, i, (x+3.6, y-.8, 1.1), (x+3.4, y+.6, 1.6), (x, y+.9, 3.0), (x, y+1.2, 3.4), 19, .057)
        elif i == 2: cam_move(t, i, (x+5, y-5, 3), (x+8.5, y-15, 17), (x, y+1, 3.2), (-2, y+60, 9), 18, -.06)
        elif i == 3: cam_move(t, i, (x+1.6, y-8.5, 4.4), (x+1.9, y-7.2, 5.6), (x, y+6, 4.2), (x+1, y+40, 10), 20)
        elif i == 14: cam_move(t, i, (x+9.5, y-2.4, 1.4), (x+9.5, y+.6, 2.1), (x, y+.6, 3.1), (x, y+1.0, 3.5), 20, .04)
        elif i == 15: cam_move(t, i, (6, y+26, 30), (5, y+20, 26), (x, y, 1), (x, y+4, 1), 17)
        elif i == 16: cam_move(t, i, (1.5, y+16, .7), (.5, y+14, 1.2), (x+.8, y+2, 3.2), (x+.4, y+3, 3.5), 20, -.04)
        elif i == 17:
            if t < 35.0: cam_move(t, i, (x+3.0, y+6.5, 1.0), (x+3.2, y+5.6, 1.1), (x, y+.6, .6), (x, y+.8, .9), 28)
            else: cam_move(t, i, (x+2.6, y+3.6, 2.4), (x+2.2, y+4.4, 4.2), (x, y+.4, 2.6), (x, y+.6, 4.5), 23)
        elif i == 18: cam_move(t, i, (x+4.4, y+3.2, 3.6), (x+3.9, y+1.6, 3.8), (x, y, 3.8), (x, y+.6, 4.0), 24, .035)
        elif i == 19: cam_move(t, i, (-1, stand_y+30, 10), (-1.2, stand_y+33, 16), (0, 158, 52), (0, 158, 55), 30)
        elif i == 20: cam_move(t, i, (x+9, y+8, 4), (x+8, y+6.5, 3.2), (x, y, 2.2), (x, y-.5, 2.4), 20)
        elif i == 21: cam_move(t, i, (x+1.6, y+7.5, 3.4), (x+2.2, y+6.0, 2.8), (x+3, y-10, 2.4), (x+2.4, y-6, 2.2), 20, .05)
        elif i == 22: cam_move(t, i, (x-1.4, y+2.8, 5.2), (x-1.2, y+2.4, 5.2), (x+2.6, y-5.4, 4.4), (x+2.4, y-3.2, 4.6), 22)
        elif i == 23: cam_move(t, i, (x+5.4, y+5.0, 3.6), (x+6.2, y+3.4, 3.8), (x+1.1, y-.4, 3.8), (x+1.1, y-.4, 4.0), 20)
        elif i == 24: cam_move(t, i, (x+3.6, y+2.6, 4.4), (x+3.0, y+2.0, 4.5), (x, y, 4.6), (x, y, 4.7), 24, -.035)
        elif i == 25: cam_move(t, i, (x+12, y+14, 10), (x+11, y+11, 7), (x+2, y-3, 2), (x+2, y-2, 2.6), 18)
        # actors
        if t >= 49.9: P = V((x, stand_y, .3)); x, y = P.x, P.y
        if sit:
            hip = w['av']['J']['LowerTorso'].z*w['arm'].scale.z if 'J' in w['av'] else 2.0
            place(w, (x, stand_y, .3-.8), -pi/2+.3, t, sit=True)
        elif t >= 49.9: place(w, (x, stand_y, .3), -pi/2+.25, t)
        else: place(w, P, 0.0, t, 'walk' if t < 36.79 else 'walk', d)
        if t >= 43.35:
            u = ease((t-43.35)/2.3); POLICE.location = (-2.2, stand_y-35+26*u, 0); POLICE.rotation_euler.z = 0
            r, bl = LIGHTS[0]; on = sin(t*17) > 0; r.data.energy = 900*on; bl.data.energy = 900*(not on)
        if t >= 46.88:
            u = ease((t-46.88)/2.2); oy = stand_y-7.5+4.6*u
            walking = t < 49.0
            place(o1, (-4.4, oy, .3), pi*.15 if not walking else 0.0, t, 'walk' if walking else 'idle', 4.6*u, look=head(w) if not walking else None)
        if t >= 53.98:
            u = ease((t-53.98)/1.4); POLICE2.location = (1.8, stand_y-40+22*u, 0)
            r, bl = LIGHTS[1]; on = sin(t*17+1) > 0; r.data.energy = 700*on; bl.data.energy = 700*(not on)
            hide(o2, False); hide(o3, False)
            place(o2, (-1.2, stand_y-12+3*u, .3), 0.0, t, 'walk', 3*u)
            place(o3, (.6, stand_y-13+3*u, .3), -.1, t, 'walk', 3*u)
    elif k == 'home':
        hx, hy = 7.0, -14.5    # Walter on the driveway, beside his car
        sm_on = 15.1 <= t < 20.3
        for j, sm in enumerate(SMOKE):
            ph = ((t*0.8+j/len(SMOKE)) % 1.0)
            sm.location = (13+.6*sin(j*2.1), -16.2-.4*cos(j), 3.6+ph*6) if sm_on else (0, 0, -50)
            sm.scale = (.7+ph*1.6,)*3
        if i == 4: cam_move(t, i, (hx+3.2, hy-7.5, 4.6), (hx+2.2, hy-5.0, 4.7), (hx, hy, 4.7), (hx, hy, 4.9), 24)
        elif i == 5: cam_move(t, i, (hx-10, hy-30, 20), (hx-6, hy-22, 7), (2, -2, 4), (hx, hy, 3.6), 18, .04)
        elif i == 6: cam_move(t, i, (hx-2.6, hy-4.6, 3.6), (hx-1.6, hy-5.4, 4.2), (hx, hy, 4.2), (hx, hy, 4.6), 22, .03)
        elif i == 7: cam_move(t, i, (21, -24, 3.0), (20, -22, 3.8), (13, -16, 3.2), (10, -14.8, 4.0), 20, .05)
        elif i == 8: cam_move(t, i, (hx-3.6, hy-5.6, 4.3), (hx-2.6, hy-5.0, 4.5), (hx, hy, 4.6), (hx, hy, 4.7), 23)
        elif i == 9: cam_move(t, i, (hx+.9, hy-3.6, 4.8), (hx+.8, hy-3.2, 4.8), (hx, hy, 4.85), (hx, hy, 4.8), 26)
        elif i == 10: cam_move(t, i, (hx+4.2, hy-4.0, 5.6), (hx+3.6, hy-3.4, 5.5), (hx, hy, 4.3), (hx, hy, 4.4), 24)
        elif i == 11: cam_move(t, i, (hx+.2, hy-3.4, 4.9), (hx+.2, hy-3.4, 4.9), (hx, hy, 4.85), (hx, hy, 4.85), 26)
        elif i == 12: cam_move(t, i, (hx-3.4, hy-3.6, 3.2), (hx-3.0, hy-3.0, 3.3), (hx, hy, 4.4), (hx, hy, 4.6), 22, -.03)
        elif i == 13:
            d = max(0, t-25.6)*4.4; cam_move(t, i, (hx+4, hy+6, 7), (hx+8, hy+12, 13), (hx, hy-2, 3), (hx-6, -32, 2), 18)
        if i == 13 and t > 25.6:
            d = (t-25.6)*4.4; route = [V((hx, hy, 0)), V((hx, -30, 0)), V((-60, -30, 0))]
            seg1 = (route[1]-route[0]).length
            if d < seg1: P = route[0].lerp(route[1], d/seg1); yaw = pi
            else: P = route[1]+(route[2]-route[1]).normalized()*(d-seg1); yaw = pi/2
            place(w, P, yaw, t, 'walk', d)
        else:
            yaw = {7: -.2, 8: .3, 9: .1}.get(i, 0.15)+pi
            place(w, (hx, hy, 0), yaw, t)
        if w['p'].held:
            set_screen(w, 'sorry' if i in (10, 11) else 'map' if i in (12, 13) else 'job')
    elif k == 'diner':
        cam_move(t, i, (-7, -3.5, 5.0), (3, -4.5, 4.6), (-2.5, 2.4, 4.4), (1.5, 2.4, 4.4), 22, .03)
        for key, x in (('o3', -4.5), ('w', -1.5), ('o1', 1.5), ('o2', 4.5)):
            place(A[key], (x, 1.0, -.9), pi, t, sit=True)
    elif k == 'lamey':
        w_, j, c, l = A['w'], A['j'], A['c'], A['l']; hide(l)
        door = V((0, -8.4, 0))
        CAR.location = (300, 0, 0)
        if i == 28:   # dropped off: police car at the kerb, Walter walks up the path
            cam_move(t, i, (-22, -44, 16), (-12, -38, 6), (-4, -16, 3), (-3, -20, 4), 18, .04)
            d = max(0, t-62.0)*4.0; P = V((-4, -26, 0)).lerp(V((-4.5, -17.5, 0)), min(1, d/8.5))
            place(w_, P, 0.0, t, 'walk' if d < 8.5 else 'idle', d)
            place(j, (-1.5, -9.0, 0), pi, t); place(c, (-7.5, -16.5, 0), pi-.6, t)
        else:
            wp = V((-4.5, -17.5, 0)) if i < 30 else V((-4.5, -17.5, 0))
            if i == 30 and t > 66.8:   # carries a box towards the house
                d = (t-66.8)*3.6; wp = V((-4.5, -17.5, 0)).lerp(V((-3.0, -11.5, 0)), min(1, d/6.2))
                place(w_, wp, .25 if d < 6.2 else pi*.9, t, 'holdwalk' if d < 6.2 else 'idle', d)
            elif i >= 31: wp = V((-3.0, -11.5, 0)); place(w_, wp, pi*.85+.3, t)
            else: place(w_, wp, .15, t)
            place(j, (-1.2, -9.0, 0), pi+.55, t, look=head(w_)); place(c, (-8.2, -15.2, 0), -.9, t)
            if i == 29: cam_move(t, i, (-2.5, -18.5, 4.7), (-2.8, -17.0, 4.8), (-1.2, -9, 4.8), (-1.2, -9, 4.9), 22)
            elif i == 30: cam_move(t, i, (2.5, -20, 3.2), (1.0, -16.5, 4.0), (-4.5, -17, 3.6), (-3.2, -12, 4.2), 19, .04)
            elif i == 31: cam_move(t, i, (3.2, -16.5, 4.5), (2.8, -15.8, 4.6), (-2.1, -10.2, 4.7), (-2.1, -10.2, 4.8), 21)
            elif i == 32: cam_move(t, i, (-.4, -16.5, 4.8), (-1.0, -15.0, 4.9), head(w_)+V((0, 0, -.2)), head(w_)+V((0, 0, -.15)), 24, -.03)
            if i >= 32:
                BOXES[2].location = (-1.6, -12.2, .85)
                cb = BOXES[1]; hc = (hand(c)+hand(c, 'LeftHand'))*.5; cb.location = hc+V((0, 0, .2))
            elif i >= 30 and t > 66.9:
                bx = BOXES[2]; hp = (hand(w_)+hand(w_, 'LeftHand'))*.5; bx.location = hp+V((0, 0, .2))
                cb = BOXES[1]; hc = (hand(c)+hand(c, 'LeftHand'))*.5; cb.location = hc+V((0, 0, .2))
        POLICE_LEFT = t > 64.0
    if k == 'lamey' and i == 33:   # Jenny posts it
        j = A['j']; hide(A['w']); hide(A['c']); hide(A['l'])
        place(j, (-1.2, -9.0, 0), pi+.2, t)
        hp = hand(j)
        cam_move(t, i, (-.2, -14.0, 5.0), (-.6, -13.0, 5.1), (-1.2, -9.0, 4.4), (-1.2, -9.0, 4.6), 24)
    if k == 'office':
        l = A['l']; place(l, (0, 4.0, 0), pi, t, sit=False)
        PHONE.location = (0, 1.4, 3.3); PHONE.rotation_euler.z = 0
        cam_move(t, i, (-3.2, -2.5, 4.6), (-2.4, -1.4, 4.8), (0, 2.6, 4.2), (0, 3.6, 4.9), 22, .03)
    if k == 'drive2':
        u = (t-CUTS[i]); SUV.location = (2.2, -40+u*14, 0); SUV.rotation_euler.z = 0
        cam_move(t, i, (-3.6, -50+u*14, 1.4), (-3.4, -44+u*14+2, 2.2), (2.2, -40+u*14, 2.2), (2.2, -40+u*14+1, 2.4), 20, .04)
    if k == 'day':
        w_, j, c, l = A['w'], A['j'], A['c'], A['l']
        CAR.location = (300, 0, 0); TRUCK.location = (300, 0, 0)
        SUV.location = (6, -24.5, 0); SUV.rotation_euler.z = pi/2
        wp = V((-2.2, -18.5, 0)); lp = V((1.6, -18.5, 0))
        wy = yaw_to(wp, lp)+.25 if i < 39 else yaw_to(wp, (-4.8, -23.5))
        place(w_, wp, wy, t, look=(lp.x, lp.y, 4.6) if i < 39 else (-4.8, -23.5, 4.4)); place(l, lp, yaw_to(lp, wp)-.25, t, look=(wp.x, wp.y, 4.6))
        place(j, (-6.5, -14.5, 0), yaw_to((-6.5, -14.5), (0, -18.5)), t); place(c, (-8.8, -13.8, 0), yaw_to((-8.8, -13.8), (0, -18.5)), t)
        if 85.95 <= t < 89.0:
            KEYS.location = hand(l)+V((-.15, 0, -.15)); KEYS.rotation_euler.z = sin(t*6)*.25
        elif t >= 89.0: KEYS.location = hand(w_)+V((.1, 0, -.15))
        else: KEYS.location = (0, 0, -50)
        if i == 36: cam_move(t, i, (-.3, -27, 3.6), (-.3, -25, 4.4), (-.3, -18.5, 4.2), (-.3, -18.5, 4.6), 20, .03)
        elif i == 37:
            kp = KEYS.location.copy() if KEYS.location.z > -10 else hand(l)
            cam_move(t, i, (wp.x+2.6, wp.y-4.2, 3.8), (wp.x+1.6, wp.y-3.8, 4.6), kp, head(w_)+V((0, 0, -.25)), 22, .035)
        elif i == 38: cam_move(t, i, (-6, -30, 2.0), (-4.5, -31.5, 5.0), (-.5, -19, 3.4), (2, -21, 3.6), 18, -.04)
        elif i == 39: cam_move(t, i, (-4.8, -23.5, 4.4), (-4.3, -23.0, 4.5), (-1.5, -18.5, 4.4), (-1.6, -18.5, 4.5), 24)
        elif i == 40: cam_move(t, i, (-3, -25, 3.4), (-14, -48, 22), (-.6, -18.5, 3.6), (0, -14, 3), 18, .04)
    if k == 'drive':
        u = (t-CUTS[i]); POLICE.location = (2.4, -60+u*16, 0); POLICE.rotation_euler.z = 0
        for a in A.values(): hide(a)
        r, bl = LIGHTS[0]; r.data.energy = bl.data.energy = 0
        cam_move(t, i, (-4.2, -70+u*16, 1.6), (-3.8, -62+u*16+3, 2.6), (2.4, -61+u*16, 2.0), (2.4, -60+u*16+1, 2.5), 18, .04)
    b.context.view_layer.update()
    S.render.filepath = str(OUT/('%04d.jpg' % f)); b.ops.render.render(write_still=True)
    print('RENDERED', f, i, k, flush=True)

if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:]
    part = int(args[0]); parts = int(os.environ.get('PARTS', '20'))
    frames = list(map(int, args[1:])) if part < 0 else list(range(NF*part//parts, NF*(part+1)//parts))
    kind = None
    for f in sorted(frames):
        k = KIND[shot_index(f/FPS)]
        if k != kind: setup(k); kind = k
        frame(f)
