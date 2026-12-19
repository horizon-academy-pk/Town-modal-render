"""Glass of Water - stick-blender sample.  python3 episode.py [part] [parts]
env: RES=1080|540, SAMPLES, OUT=frames dir"""
import sys, os, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
from stickrig import *

N = 405
RES = int(os.environ.get('RES', '1080'))
sc = reset((RES, RES * 16 // 9), samples=int(os.environ.get('SAMPLES', '16')))
sc.frame_start, sc.frame_end = 1, N
F = lambda c: toon(c, flat=True)
random.seed(4)

# ------------------------------------------------ interior (origin)
box('floor', (14, 8, .1), toon('#8c5636', .85), (0, 1, -.05))
for i in range(-7, 8):
    box('board', (.02, 8, .002), F('#6e4128'), (i * .55, 1, .001))
box('wall', (14, .2, 5), toon('#5b60b4', .9), (0, 2.6, 2.5))
box('skirt', (14, .25, .14), F('#3c3f86'), (0, 2.45, .07))
box('ceilband', (14, .3, .25), F('#4a4e9e'), (0, 2.42, 3.4))
# window with night view
box('winframe', (1.5, .14, 1.4), toon('#f3e2c4'), (-1.6, 2.5, 1.9), bevel=.02)
box('winglass', (1.3, .05, 1.2), F('#172156'), (-1.6, 2.44, 1.9))
box('winbar', (.05, .06, 1.2), toon('#f3e2c4'), (-1.6, 2.4, 1.9)); box('winbar2', (1.3, .06, .05), toon('#f3e2c4'), (-1.6, 2.4, 1.9))
m = sphere('wmoon', .16, F('#fff3c0'), (-1.25, 2.42, 2.2), (1, .2, 1)); noline(m)
m2 = sphere('wmoon2', .15, F('#172156'), (-1.18, 2.41, 2.24), (1, .2, 1)); noline(m2)
for i in range(14):
    st = sphere('wstar', .012, F('#fffbe0'), (-2.2 + random.random() * 1.2, 2.415, 1.35 + random.random() * 1.1), seg=8); noline(st)
for sx in (-1, 1):
    box('curtain', (.32, .08, 1.6), toon('#e8d6a8', .8), (-1.6 + sx * .82, 2.38, 1.85), bevel=.03)
box('frame', (.6, .05, .45), toon('#c9893f'), (1.9, 2.48, 2.0)); box('art', (.5, .03, .35), F('#e9a85b'), (1.9, 2.45, 2.0))
sphere('artsun', .07, F('#fff0b0'), (1.8, 2.42, 2.05), (1, .2, 1))
box('door', (.95, .1, 2.15), toon('#7a4b33'), (-3.6, 2.5, 1.07), bevel=.02)
sphere('knob', .04, toon('#f5c542'), (-3.25, 2.42, 1.05))
# table + lamp
TX, TY, TZ = 1.05, .55, .82
wood = toon('#b8733f')
box('ttop', (1.3, .75, .06), wood, (TX, TY, TZ), bevel=.015)
for lx in (-.58, .58):
    for ly in (-.3, .3): box('tleg', (.06, .06, TZ), toon('#8d5530'), (TX + lx, TY + ly, TZ / 2))
cyl('lampbase', .1, .06, .05, toon('#2c2c40'), (TX + .4, TY + .15, TZ + .055))
cyl('lamppole', .015, .015, .45, toon('#2c2c40'), (TX + .4, TY + .15, TZ + .3))
cyl('lampshade', .2, .1, .22, toon('#ffcf6e', .95, emit=1.25), (TX + .4, TY + .15, TZ + .58))
g = sphere('lampglow', .9, F('#ffcf6e'), (TX + .4, TY + .2, TZ + .55), seg=24); noline(g)
gm = bpy.data.materials.new('glow'); gm.use_nodes = True; nt = gm.node_tree; nt.nodes.clear()
o_ = nt.nodes.new('ShaderNodeOutputMaterial'); em = nt.nodes.new('ShaderNodeEmission'); tr = nt.nodes.new('ShaderNodeBsdfTransparent')
mx = nt.nodes.new('ShaderNodeMixShader'); mx.inputs[0].default_value = .9
lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.inputs[0].default_value = .5
em.inputs[0].default_value = hexc('#ffcf6e'); nt.links.new(lw.outputs['Facing'], mx.inputs[0])
nt.links.new(em.outputs[0], mx.inputs[1]); nt.links.new(tr.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], o_.inputs[0])
bpy.data.objects.remove(g)
box('book', (.3, .22, .05), toon('#d04a4a'), (TX - .35, TY + .15, TZ + .055)).rotation_euler.z = .2

# glass (cup with water) - origin at its bottom
glass = bpy.data.objects.new('glass', None); bpy.context.scene.collection.objects.link(glass)
cup = cyl('cup', .055, .07, .2, toon('#cfeeff', .82), (0, 0, .1)); cup.parent = glass
wat = cyl('water', .058, .066, .13, toon('#3aa0e8', .8), (0, 0, .085)); wat.parent = glass; wat.scale = (1.03, 1.03, 1)
noline(wat)
shards = []
for i in range(9):
    sh = sphere('shard', .03, toon('#d9f3ff', .8), (0, 0, -5), (1, .3, .6), seg=8); shards.append((sh, random.uniform(-1, 1), random.uniform(-.6, .4), random.uniform(.3, 1)))
drops = []
for i in range(10):
    d = sphere('drop', .03, toon('#3aa0e8', .8), (0, 0, -5), seg=12); drops.append((d, random.uniform(-1, 1), random.uniform(-.7, .3), random.uniform(.5, 1.3)))
puddle = cyl('puddle', .01, .01, .004, F('#3a8fd8'), (0, 0, -5), seg=40)

hero = Stick(0, 'Zaid')
shadow = cyl('shadow', .28, .28, .003, F('#5e3a25'), (0, 0, .003), seg=32); noline(shadow); shadow.scale = (1, .55, 1)

# ------------------------------------------------ exterior (x=100)
EX = 100
box('ground', (40, 30, .1), F('#1f3b33'), (EX, 4, -.05))
box('house', (6, 3, 3.2), toon('#2b3d8f', .85), (EX, 4, 1.6))
for i in range(13): box('plank', (6.02, 3.02, .015), F('#22327a'), (EX, 4, .25 * i + .1))
roof = bpy.data.meshes.new('roof'); import bmesh
bm = bmesh.new(); vs = [bm.verts.new(v) for v in [(-3.4, -1.8, 0), (3.4, -1.8, 0), (3.4, 1.8, 0), (-3.4, 1.8, 0), (-3.4, 0, 1.5), (3.4, 0, 1.5)]]
for fa in [(0, 1, 5, 4), (3, 2, 5, 4), (0, 4, 3), (1, 5, 2), (0, 1, 2, 3)]: bm.faces.new([vs[i] for i in fa])
bm.normal_update(); r = mesh_obj('roof', bm, toon('#6b4636', .8), (EX, 4, 3.2), smooth=False)
for i, wx in enumerate((-1.4, 1.5)):
    box('ewframe', (1.25, .2, 1.15), toon('#f0dcb8'), (EX + wx, 2.45, 1.7), bevel=.02)
win1 = box('ewin1', (1.05, .1, .95), toon('#ffd36e', 1, emit=1.15), (EX - 1.4, 2.38, 1.7));
win2off = box('ewin2off', (1.05, .1, .95), F('#141a3d'), (EX + 1.5, 2.38, 1.7))
win2on = box('ewin2on', (1.05, .1, .95), toon('#ffd36e', 1, emit=1.15), (EX + 1.5, 2.37, 1.7))
for wx in (-1.4, 1.5):
    box('ewbar', (.05, .14, .95), toon('#f0dcb8'), (EX + wx, 2.33, 1.7))
    for sx in (-1, 1): box('ecurt', (.22, .06, .95), toon('#f4e3b5', .85), (EX + wx + sx * .4, 2.33, 1.72))
for i in range(26):
    bx = EX - 3.6 + i * .3 + random.uniform(-.1, .1)
    sphere('bush', random.uniform(.38, .55), toon('#2c6a4a', .7), (bx, 2.0 + random.uniform(-.2, .2), random.uniform(.1, .45)), seg=18)
for i in range(18):   # foreground hedge fills the bottom of the vertical frame
    sphere('fhedge', random.uniform(.55, .75), toon('#24583f', .7), (EX - 4.2 + i * .5, -1.6 + random.uniform(-.2, .2), random.uniform(-.05, .3)), seg=18)
box('path', (1.0, 3.2, .02), F('#6a6f8f'), (EX - 1.4, .6, .01))
for i in range(16):
    box('fence', (.16, .06, 1.1), toon('#8a5a3a'), (EX + 3.6 + i * .25, 5.5, .55))
box('fencebar', (4.2, .05, .09), toon('#8a5a3a'), (EX + 5.5, 5.47, .75))
for i in range(3):
    h = sphere('hill', 6, F('#3b3f7e'), (EX + -6 + i * 7, 22, -3.6), (1.4, .5, 1), seg=24); noline(h)
sky = box('sky', (80, .1, 50), F('#17225e'), (EX, 30, 10)); noline(sky)
for i in range(70):
    st = sphere('star', random.uniform(.03, .08), F('#fff8d8'), (EX + random.uniform(-14, 14), 29.5, random.uniform(5, 26)), seg=8); noline(st)
moon = sphere('moon', 1.5, F('#fff4c8'), (EX + 5, 29, 15), (1, .1, 1)); noline(moon)
moonc = sphere('moonc', 1.45, F('#17225e'), (EX + 5.9, 28.6, 15.6), (1, .1, 1)); noline(moonc)
glowo = sphere('moonglow', 3.2, F('#fff4c8'), (EX + 5, 29.2, 15), (1, .05, 1), seg=24); noline(glowo); bpy.data.objects.remove(glowo)

# ------------------------------------------------ animation
cam, tgt = camera(lens=30)
def ln(a, b, f): return clamp((f - a) / (b - a))

# walk path: x from -3.3 -> .45 (frames 70..190), y .1, yaw faces +x but 3/4 to camera
W0, W1 = 70, 190
def path(u):
    x = mix(-3.3, .38, u); return (x, .12, 1.0, (x + 3.3))
for f in range(1, N + 1):
    blink = 1 - ease(0, 3, abs(f - 0))  # no-op default
    bl = max(1 - ease(0, 3, abs(f - k)) for k in (120, 178, 238, 318, 370))
    # ---------- hero
    if f <= W0:
        g = glide(path, 0); st = dict(gaze=(.6, 0), lid=.3, mouth='flat', hands={}, yaw=g['yaw'])
    elif f <= W1:
        u = ease(W0, W1, f) * .15 + ln(W0, W1, f) * .85
        g = glide(path, u, stride=.42, lift=.03)
        dart = math.sin(f * .09) * .8
        st = dict(gaze=(dart, -.15), lid=.32 - .15 * abs(dart) * (f > 140), mouth='flat' if f < 160 else 'o', hands=arm_swing(hero, g, .06, ('la',)), yaw=g['yaw'])
    else:
        g = glide(path, 1)
        st = dict(gaze=(.8, -.6), lid=.35, mouth='flat', hands={}, yaw=g['yaw'])
    yaw = st['yaw']; base = Vector((g['x'], g['y'], 0))
    # right hand holds glass in front (until placed at 228)
    carry = hero.world(yaw, base, Vector((.2, -.3, .98 + g['bob'] + .01 * math.sin(f * .25))))
    place = Vector((TX - .45, TY - .28, TZ + .03))
    turn = ease(252, 272, f)   # proud turn toward camera then away
    gpos = None
    if f < 200:
        rh = carry; gpos = carry + Vector((0, 0, -.04))
    elif f < 228:
        u = ease(200, 226, f); rh = carry.lerp(place + Vector((0, 0, .06)), u); gpos = rh + Vector((0, 0, -.04)) if u < .99 else place
    else:
        gpos = place
        back = ease(228, 242, f)
        rest = hero.world(yaw, base, Vector((.27, .02, .4)))
        rh = (place + Vector((0, 0, .06))).lerp(rest, back)
    lh = st['hands'].get('la')
    mouth = st['mouth']; lid = st['lid']; brow = 0; gaze = st['gaze']; head_yaw = 0; nod = 0; tilt = 0
    if 200 <= f < 228: gaze = (.9, -.9); lid = .42; mouth = 'o'; nod = .12; brow = .3
    if 228 <= f < 252:
        p = ease(230, 240, f); mouth = 'grin' if f > 234 else 'smirk'; lid = .38 - .1 * p; gaze = (-.3 * p, .2); brow = -.25 * p
        nod = -.05 * p; tilt = .08 * math.sin(f * .2) * p
        # dust hands
        dust = math.sin(f * .9) * .04 * ease(240, 244, f)
        lh = hero.world(yaw, base, Vector((-.05, -.25, .62 + dust)))
        rh = rh.lerp(hero.world(yaw, base, Vector((.05, -.25, .62 - dust))), ease(240, 246, f))
    if f >= 252:
        yaw = yaw - 2.3 * turn     # turns away to leave: right arm sweeps through the glass
        base = Vector((g['x'] - .05 * turn, g['y'], 0))
        sweep = ease(252, 270, f) - ease(270, 285, f)
        rh = hero.world(yaw, base, Vector((.3, -.1, .5)))
        hitp = ease(258, 268, f) - ease(270, 282, f)
        rh = rh.lerp(place + Vector((-.05, .02, .14)), hitp)
        lh = hero.world(yaw, base, Vector((-.27, .02, .4)))
        mouth = 'smirk'; lid = .3; gaze = (.3, .1); brow = -.2
    freeze = ease(293, 296, f)
    if f >= 293:
        mouth = 'gasp'; lid = .02; brow = .9; gaze = (-.9 * (1 - ease(306, 316, f)) + .0, -.6 * (1 - ease(306, 316, f)))
        head_yaw = 1.0 * ease(296, 314, f)  # head snaps back toward camera
        tilt = .05 * math.sin(f * 1.7) * (f < 330)
        rh = hero.world(yaw, base, Vector((.3, -.05, .95)))
        lh = hero.world(yaw, base, Vector((-.3, -.05, .95)))
    hero.pose(f, base.x, base.y, yaw, g['bob'] + .06 * freeze * (f < 300), lean=.04 + .06 * (200 <= f < 228), head_yaw=head_yaw,
              head_tilt=tilt, head_nod=nod, hands={'ra': rh, **({'la': lh} if lh else {})}, feet=g['feet'] if f < 252 else None,
              gaze=gaze, lid=lid, blink=bl, brow=brow, mouth=mouth, squash=1 - .06 * ease(293, 296, f) + .06 * ease(296, 302, f))
    shadow.location = (base.x, base.y, .004); key(shadow, f, 'location')
    # ---------- glass physics: clipped at 268, tips and falls off the front edge
    if f < 268:
        glass.location = gpos; glass.rotation_euler = (0, 0, 0)
    else:
        t = (f - 268) / 30
        fall = clamp((t - .35) / .5)
        x = place.x + .25 * t; y = place.y - .55 * t
        z = place.z - (place.z - 0.0) * fall ** 2 if f < 293 else -5
        glass.location = (x, y, z); glass.rotation_euler = (-min(1.6, 3.2 * t), .4 * t, 0)
    key(glass, f, 'location', 'rotation_euler')
    hit = Vector((place.x + .25 * 25 / 30, place.y - .55 * 25 / 30, 0))
    for lst, up in ((shards, .9), (drops, 1.4)):
        for o, vx, vy, vz in lst:
            if f < 293: o.location = (0, 0, -5)
            else:
                t = (f - 293) / 30; v0 = vz * up * 2.2; T = v0 / 4.9; tt = min(t, T)
                z = max(.02, v0 * tt - 4.9 * tt * tt)
                o.location = hit + Vector((vx * .9 * tt, vy * .9 * tt, z))
            key(o, f, 'location')
    ps = ease(293, 310, f) * .45 + .001
    puddle.location = (hit.x, hit.y, .003) if f >= 293 else (0, 0, -5); puddle.scale = (ps / .01, ps * .6 / .01, 1); key(puddle, f, 'location', 'scale')
    # ---------- exterior window light
    on = 1 if f >= 352 else 0
    win2on.scale = (1, 1, 1) if on else (.001, .001, .001); key(win2on, f, 'scale')
    # ---------- camera
    shake = 0
    if 293 <= f < 312: shake = math.exp(-(f - 293) * .22) * math.sin(f * 2.4) * .05
    if f <= 70:   # exterior push to lit window
        u = ease(1, 70, f)
        shot_cam(cam, tgt, f, (EX - 1.0 - .3 * u, -6.6 + 2.2 * u, 1.6), (EX - 1.3, 3, 2.75 - .35 * u), 24)
    elif f <= 196:  # interior wide, smooth follow
        u = ease(70, 196, f); hx = base.x
        shot_cam(cam, tgt, f, (mix(-2.2, .45, u), -4.3 + .5 * u, 1.5), (hx * .85 + .25, .9, 1.25), 30)
    elif f <= 292:  # medium on table, slow push
        u = ease(196, 292, f)
        shot_cam(cam, tgt, f, (.5 - .1 * u, -3.5 + .4 * u, 1.6), (.55, .5, 1.3), 32)
    elif f <= 335:  # impact + reaction, punch-in
        u = ease(293, 335, f)
        shot_cam(cam, tgt, f, (.45 + shake, -3.0 + .5 * u, 1.65 + shake), (.4, .2, 1.45 - .05 * (1 - u)), 32 + 10 * u)
    else:           # exterior: other window lights up
        u = ease(336, N, f)
        shot_cam(cam, tgt, f, (EX + .4, -6.4 + .8 * u, 1.6), (EX + .2, 3, 2.7 - .2 * u), 24)

if __name__ == '__main__':
    part = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    parts = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    only = os.environ.get('FRAMES')
    out = os.environ.get('OUT', 'frames'); os.makedirs(out, exist_ok=True)
    frames = [int(x) for x in only.split(',')] if only else [f for f in range(1, N + 1) if (f - 1) % parts == part]
    for f in frames:
        sc.frame_set(f); sc.render.filepath = os.path.join(out, '%04d.jpg' % f)
        bpy.ops.render.render(write_still=True); print('RENDERED', f, flush=True)
