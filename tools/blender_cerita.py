"""Render latar realistis (Blender Cycles) untuk setiap bab cerita motif tenun Tidore.

Jalankan:  python3 tools/blender_cerita.py <public/cerita> <slug>/<bab> [samples] [skala]
           python3 tools/blender_cerita.py <public/cerita> all [samples] [skala]
Hasil:     <public/cerita>/<slug>/plates/<bab>.jpg  (864 x 1536, potret)
"""
import bpy, bmesh, math, os, sys, random
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'jodati', 'blender'))
import build_scenes as B  # helper dasar: sky, sun, point, area, camera, mat, noisy_mat, wood, box, cyl, heightfield, palm

ROOT = os.path.abspath(sys.argv[1])
W, H = 864, 1536
TAU = math.tau
R = random.Random(3)
T = 0.  # waktu animasi adegan, 0..1 (diatur per frame)
rnd = lambda a, b: R.uniform(a, b)
ez = lambda x: x * x * (3 - 2 * x)            # ease in-out
st_ = lambda a, b: min(1, max(0, (T - a) / (b - a)))  # tahap aksi T dari a ke b
lerp = lambda a, b, k: a + (b - a) * k
def mark(): return set(bpy.data.objects)
def jfont(): return bpy.data.fonts.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts', 'NotoSansJavanese-Regular.ttf'), check_existing=True)
def aksi(before, mode='xf', **kw):
    """tandai objek baru sejak mark() sebagai lapisan aksi yang digerakkan langsung di halaman"""
    objs = [o for o in set(bpy.data.objects) - before if o.type in ('MESH', 'CURVE', 'FONT', 'EMPTY')]
    AKS.append(dict(objs=objs, mode=mode, **kw))
def pivot(before, loc, rot=(0, 0, 0), scale=1, origin=False):
    """satukan objek baru sejak mark() di bawah satu empty, lalu gerakkan sebagai satu kesatuan"""
    e = bpy.data.objects.new('poros', None); bpy.context.collection.objects.link(e); e.location = loc
    bpy.context.view_layer.update()
    for o in set(bpy.data.objects) - before - {e}:
        if o.parent is None:
            o.parent = e
            if not origin: o.matrix_parent_inverse = e.matrix_world.inverted()
    e.rotation_euler = rot; e.scale = (scale, scale, scale); return e


# ---------------------------------------------------------------- dasar
AKS = []; CAMF = [10.]; HDCAM = True
def reset(samples, scale):
    R.seed(3); AKS.clear()
    sc = B.reset(samples, scale)
    sc.cycles.max_bounces = 5
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.image_settings.quality = 86
    return sc


def ob(name, me, m=None):
    return B.obj(name, me, m)


def mesh_from_bm(name, bm, m=None, smooth=True):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    if smooth:
        for p in me.polygons: p.use_smooth = True
    return ob(name, me, m)


def sphere(name, loc, r, m, scale=(1, 1, 1), seg=24):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=r)
    for v in bm.verts: v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
    o = mesh_from_bm(name, bm, m); o.location = loc; return o


def cone(name, loc, r1, r2, h, m, seg=24, rot=(0, 0, 0)):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r1, radius2=r2, depth=h)
    o = mesh_from_bm(name, bm, m); o.location = loc; o.rotation_euler = rot; return o


def torus(name, loc, R_, r, m, rot=(0, 0, 0), seg=(32, 12), arc=TAU):
    bm = bmesh.new(); vs = []
    for i in range(seg[0] + (0 if arc >= TAU else 1)):
        a = arc * i / seg[0]; ring = []
        for j in range(seg[1]):
            b = TAU * j / seg[1]
            ring.append(bm.verts.new(((R_ + r * math.cos(b)) * math.cos(a), (R_ + r * math.cos(b)) * math.sin(a), r * math.sin(b))))
        vs.append(ring)
    n = len(vs)
    for i in range(n if arc >= TAU else n - 1):
        a, b = vs[i], vs[(i + 1) % n]
        for j in range(seg[1]): bm.faces.new((a[j], a[(j + 1) % seg[1]], b[(j + 1) % seg[1]], b[j]))
    o = mesh_from_bm(name, bm, m); o.location = loc; o.rotation_euler = rot; return o


def tube(name, pts, r, m, seg=10, r_end=None):
    """tabung mengikuti titik-titik (batang, dahan, akar)"""
    pts = [Vector(p) for p in pts]; bm = bmesh.new(); rings = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        u = d.orthogonal().normalized(); v = d.cross(u)
        rr = r if r_end is None else r + (r_end - r) * i / (len(pts) - 1)
        rings.append([bm.verts.new(p + (u * math.cos(a) + v * math.sin(a)) * rr) for a in [TAU * k / seg for k in range(seg)]])
    for a, b in zip(rings, rings[1:]):
        for k in range(seg): bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
    return mesh_from_bm(name, bm, m)


def plane(name, loc, size, m, rot=(0, 0, 0), sub=0):
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=max(1, sub), y_segments=max(1, sub), size=.5)
    for v in bm.verts: v.co.x *= size[0]; v.co.y *= size[1]
    bm.loops.layers.uv.verify(); uv = bm.loops.layers.uv.active
    for f in bm.faces:
        for l in f.loops: l[uv].uv = (l.vert.co.x / size[0] + .5, l.vert.co.y / size[1] + .5)
    o = mesh_from_bm(name, bm, m, smooth=False); o.location = loc; o.rotation_euler = rot; return o


def img_mat(name, path, rough=.6, sheen=.5, repeat=(1, 1)):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(path)
    mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (repeat[0], repeat[1], 1)
    tc = nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(tc.outputs['UV'], mp.inputs[0]); nt.links.new(mp.outputs[0], t.inputs[0])
    nt.links.new(t.outputs[0], b.inputs['Base Color']); b.inputs['Roughness'].default_value = rough
    if 'Sheen Weight' in b.inputs: b.inputs['Sheen Weight'].default_value = sheen
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .15
    nt.links.new(t.outputs[0], bp.inputs['Height']); nt.links.new(bp.outputs[0], b.inputs['Normal'])
    return m


def kain(slug, repeat=(1, 1)):
    return img_mat('kain', os.path.join(ROOT, slug, 'kain.jpg'), repeat=repeat)


def glass(name='kaca', color=(.9, .95, 1), rough=0.):
    m = B.mat(name, color, rough)
    b = m.node_tree.nodes['Principled BSDF']
    for k in ('Transmission Weight', 'Transmission'):
        if k in b.inputs: b.inputs[k].default_value = 1
    b.inputs['IOR'].default_value = 1.45; return m


def water_mat(c=(.01, .05, .07), rough=.04):
    m = B.mat('air', c, rough)
    b = m.node_tree.nodes['Principled BSDF']; b.inputs['IOR'].default_value = 1.33
    nt = m.node_tree; n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 40; n.inputs['Detail'].default_value = 6
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .12
    nt.links.new(n.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs[0], b.inputs['Normal'])
    return m


def emit_mat(name, color, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    e = nt.nodes.new('ShaderNodeEmission'); e.inputs[0].default_value = (*color, 1); e.inputs[1].default_value = strength
    o = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(e.outputs[0], o.inputs[0]); return m


def fog(density, color=(1, 1, 1), size=80, loc=(0, 0, 0), aniso=.3):
    """kabut volumetrik di dalam kotak (cahaya tampak sebagai berkas)"""
    m = bpy.data.materials.new('kabut'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    v = nt.nodes.new('ShaderNodeVolumePrincipled'); v.inputs['Density'].default_value = density
    v.inputs['Color'].default_value = (*color, 1); v.inputs['Anisotropy'].default_value = aniso
    o = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(v.outputs[0], o.inputs['Volume'])
    return B.box('kabut', loc, (size, size, size), m)


def sea(size=300, res=260, amp=.35, c=(.01, .05, .07), loc=(0, 0, 0), storm=0.):
    def h(x, y):
        z = 0
        for k, (fx, fy, a) in enumerate([(.05, .03, 1), (.11, -.07, .5), (-.2, .17, .22), (.43, .31, .1), (-.7, .55, .05)]):
            z += math.sin(x * fx * (1 + storm) + y * fy + k * 1.7) * a
        return z * amp * (1 + storm * 2.5)
    return B.heightfield('laut', size, res, h, water_mat(c), loc)


def terrain(size, res, fn, c1, c2, loc=(0, 0, 0), scale=6., bump=.5):
    return B.heightfield('tanah', size, res, fn, B.noisy_mat('tanah', c1, c2, scale, .9, bump), loc)


def blob_island(loc, rx, ry, h, m, seed=0):
    def f(x, y):
        d = (x / rx) ** 2 + (y / ry) ** 2
        n = (math.sin(x * .9 + seed) * math.cos(y * .7 + seed * 2) * .22 + math.sin(x * 2.3 - y * 1.9) * .07
             + math.sin(x * 5.1 + y * 4.3 + seed) * .025)
        v = h * (1 - d) * (1 + n)
        return max(-.4, v if v < h * .6 else h * .6 + (v - h * .6) * .7)
    o = B.heightfield('pulau', max(rx, ry) * 2.4, 140, f, m, loc)
    for p_ in o.data.polygons: p_.use_smooth = True
    return o


def leafy_tree(loc, height, crown, trunk_m, leaf_m, n=7):
    x, y, z = loc; lean = (rnd(-.3, .3), rnd(-.3, .3))
    tube('batang', [(x, y, z), (x + lean[0] * .3, y + lean[1] * .3, z + height * .45), (x + lean[0], y + lean[1], z + height)], height * .035, trunk_m, 10, height * .02)
    for i in range(n):
        a = rnd(0, TAU); rr = rnd(.2, .65) * crown
        clump('daun', (x + lean[0] + math.cos(a) * rr, y + lean[1] + math.sin(a) * rr, z + height + rnd(-crown * .35, crown * .35)), crown * rnd(.45, .7), leaf_m, rnd(.6, .85))


def subsurf(o, lv=1):
    md = o.modifiers.new('halus', 'SUBSURF'); md.levels = lv; md.render_levels = lv; return o


def lathe(name, prof, m, seg=24, sy=1.):
    """benda putar dari profil (z, r)"""
    bm = bmesh.new(); rings = []
    for z, r in prof: rings.append([bm.verts.new((r * math.cos(k / seg * TAU), r * sy * math.sin(k / seg * TAU), z)) for k in range(seg)])
    for a, b in zip(rings, rings[1:]):
        for k in range(seg): bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
    bm.faces.new(rings[-1][::-1]); bm.faces.new(rings[0])
    return mesh_from_bm(name, bm, m)


def clump(name, loc, r, m, sq=.8, rough=.35):
    """gumpalan daun organik: ikosfer tergeser noise"""
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3, radius=r)
    o = mesh_from_bm(name, bm, m); o.location = loc; o.scale = (1, 1, sq)
    displace(o, r * rough, r * .55); return o


def displace(o, strength=.2, scale=1.5):
    t = bpy.data.textures.new('n', 'CLOUDS'); t.noise_scale = scale
    md = o.modifiers.new('d', 'DISPLACE'); md.texture = t; md.strength = strength
    return o


def person(loc, rot=0, h=1.7, m=None, pose='stand', skin=None):
    """sosok manusia berkain: badan dan sarung dari profil putar yang dihaluskan, lengan bersendi, ikat kepala"""
    m = m or B.noisy_mat('kain_sosok', (.1, .06, .045), (.2, .12, .08), 30, .85, .2)
    sk = skin or B.mat('kulit', (.3, .17, .1), .55)
    s_ = h / 1.7; x, y, z = loc; c, n = math.cos(rot), math.sin(rot)
    P = lambda dx, dy, dz: (x + (dx * c - dy * n) * s_, y + (dx * n + dy * c) * s_, z + dz * s_)
    body = lathe('badan', [(.0, .2), (.25, .2), (.6, .18), (.9, .155), (1.0, .16), (1.18, .19), (1.34, .205), (1.43, .16), (1.47, .07), (1.52, .05)], m, 20, .72)
    body.location = P(0, 0, 0); body.rotation_euler = (0, 0, rot); body.scale = (s_, s_, s_); subsurf(body)
    torus('ikat_pinggang', P(0, 0, .95), .165 * s_, .022 * s_, B.mat('selendang', (.45, .08, .05), .7), (0, 0, rot)).scale = (1, .74, 1)
    sphere('kepala', P(0, 0, 1.62), .105 * s_, sk, (.92, 1, 1.12), 24)
    hashv = int(abs(x * 7.3 + y * 3.1) * 10) % 3
    if hashv: torus('destar', P(0, 0, 1.69), .1 * s_, .03 * s_, B.mat('destar', (.6, .45, .2) if hashv == 1 else (.08, .06, .05), .8), (0, 0, rot))
    sw = math.sin(T * 12 + x)
    for sd in (-1, 1):
        sh = (sd * .2, 0, 1.38)
        if pose == 'raise': el, ha = (sd * .3, 0, 1.66), (sd * .3, .02, 1.95)
        elif pose == 'walk': el, ha = (sd * .23, .12 * sw * sd, 1.1), (sd * .22, .24 * sw * sd, .87)
        elif pose == 'speak' and sd > 0: el, ha = (.34, -.15, 1.18), (.42, -.36, 1.32 + .1 * math.sin(T * 9))
        else: el, ha = (sd * .24, .02, 1.1), (sd * .22, .06, .85)
        tube('lengan', [P(*sh), P(*el), P(*ha)], .048 * s_, m if pose != 'raise' else sk, 8, .036 * s_)
        sphere('tangan', P(*ha), .04 * s_, sk, seg=10)
        sphere('kaki', P(sd * .08, -.05, .03), .055 * s_, sk, (1, 1.6, .5), 10)


def flag(loc, w, h, top, bot, wave=.18, pole=None):
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=40, y_segments=24, size=.5)
    uvl = bm.loops.layers.uv.verify()
    for f in bm.faces:
        for l in f.loops: l[uvl].uv = (l.vert.co.x + .5, l.vert.co.y + .5)
    for v in bm.verts:
        u = v.co.x + .5; vv = v.co.y
        v.co = Vector((u * w, math.sin(u * 7 + vv * 1.5 - T * 14) * wave * u + math.sin(u * 15) * .03 * u, vv * h - u * u * .1))
    m = bpy.data.materials.new('bendera'); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord'); sp = nt.nodes.new('ShaderNodeSeparateXYZ'); mx = nt.nodes.new('ShaderNodeMix')
    mx.data_type = 'RGBA'; mx.inputs[6].default_value = (*bot, 1); mx.inputs[7].default_value = (*top, 1)
    gt = nt.nodes.new('ShaderNodeMath'); gt.operation = 'GREATER_THAN'; gt.inputs[1].default_value = .5
    nt.links.new(tc.outputs['UV'], sp.inputs[0]); nt.links.new(sp.outputs[1], gt.inputs[0]); nt.links.new(gt.outputs[0], mx.inputs[0])
    nt.links.new(mx.outputs[2], b.inputs['Base Color']); b.inputs['Roughness'].default_value = .8
    if 'Sheen Weight' in b.inputs: b.inputs['Sheen Weight'].default_value = .7
    o = mesh_from_bm('bendera', bm, m); o.location = loc
    sol = o.modifiers.new('s', 'SOLIDIFY'); sol.thickness = .01
    return o


def sky_(elev, rot, strength=1., dust=1.):
    B.sky(elev, rot, strength * .35, dust)
    bpy.context.scene.view_settings.exposure = -1.4 if elev > 0 else 2.


# ---------------------------------------------------------------- model
def hut(loc, rot, w=2.4, d=2, h=1.5, stilt=1.1, sc=1.):
    wm = B.wood('dinding', (.2, .12, .06), (.38, .24, .12), 6.); rm = B.noisy_mat('atap', (.22, .15, .07), (.45, .33, .16), 30, .95, .8)
    g = []; x0, y0, z0 = loc; c, n = math.cos(rot), math.sin(rot)
    P = lambda dx, dy, dz: Vector((x0 + (dx * c - dy * n) * sc, y0 + (dx * n + dy * c) * sc, z0 + dz * sc))
    for dx in (-w / 2 * .9, 0, w / 2 * .9):
        for dy in (-d / 2 * .9, d / 2 * .9): B.cyl('tiang', P(dx, dy, 0), P(dx, dy, stilt), .07 * sc, wm, 8)
    B.box('lantai', P(0, 0, stilt), ((w + .3) * sc, (d + .3) * sc, .1 * sc), wm, (0, 0, rot))
    B.box('dinding', P(0, 0, stilt + h / 2), (w * sc, d * sc, h * sc), wm, (0, 0, rot))
    bm = bmesh.new(); L = d / 2 + .5
    v = [bm.verts.new(p) for p in [(-w / 2 - .5, -L, 0), (w / 2 + .5, -L, 0), (0, -L, h * 1.1), (-w / 2 - .5, L, 0), (w / 2 + .5, L, 0), (0, L, h * 1.1)]]
    bm.faces.new((v[0], v[2], v[5], v[3])); bm.faces.new((v[1], v[4], v[5], v[2])); bm.faces.new((v[0], v[1], v[2])); bm.faces.new((v[3], v[5], v[4]))
    o = mesh_from_bm('atap', bm, rm, False); o.location = P(0, 0, stilt + h); o.rotation_euler = (0, 0, rot); o.scale = (sc, sc, sc)
    sol = o.modifiers.new('s', 'SOLIDIFY'); sol.thickness = .12
    B.box('pintu', P(0, -d / 2 - .01, stilt + .5), (.55 * sc, .03, 1. * sc), B.mat('gelap', (.03, .02, .01), .9), (0, 0, rot))
    return P


def galleon(loc, rot, s=1., bare=False):
    """kapal layar Eropa abad ke-16: lambung lengkung halus, kastil buritan, tiga tiang dengan layar menggembung dan tali-temali"""
    hw = B.wood('lambung', (.09, .05, .025), (.2, .11, .05), 4.); dk = B.wood('dek', (.3, .2, .1), (.45, .32, .18))
    sm = B.noisy_mat('layar', (.72, .65, .52), (.88, .82, .7), 3, .95, .2); rope = B.mat('tali', (.08, .06, .04), .9)
    x0, y0, z0 = loc; c, n = math.cos(rot), math.sin(rot)
    P = lambda dx, dy, dz: Vector((x0 + (dx * c - dy * n) * s, y0 + (dx * n + dy * c) * s, z0 + dz * s))
    bm = bmesh.new(); rings = []; NS_, NA = 22, 12
    for i in range(NS_ + 1):
        t = i / NS_; px = -2.6 + 5.8 * t
        w = .95 * math.sin(math.pi * min(1, .12 + t * .9)) ** .55 + .04
        d = .75 * math.sin(math.pi * min(1, .05 + t * .95)) ** .5
        sheer = .9 + .55 * (1 - t) ** 3 + .45 * t ** 4
        ring = []
        for k in range(NA + 1):
            th = math.pi * k / NA
            ring.append(bm.verts.new((px, w * math.cos(th) * (1 - .12 * math.sin(th)), sheer - (sheer + d) * math.sin(th) ** .8)))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for k in range(NA): bm.faces.new((a[k], b[k], b[k + 1], a[k + 1]))
    bm.faces.new(rings[0])
    o = mesh_from_bm('lambung', bm, hw); o.location = P(0, 0, 0); o.rotation_euler = (0, 0, rot); o.scale = (s, s, s)
    o.modifiers.new('s', 'SOLIDIFY').thickness = .05; subsurf(o)
    B.box('dek', P(.3, 0, .92), (4.6 * s, 1.55 * s, .06 * s), dk, (0, 0, rot))
    B.box('kastil_buritan', P(-2.05, 0, 1.55), (1.25 * s, 1.5 * s, .9 * s), hw, (0, 0, rot))
    B.box('kastil_atas', P(-2.25, 0, 2.15), (.85 * s, 1.2 * s, .4 * s), hw, (0, 0, rot))
    B.box('kastil_haluan', P(2.15, 0, 1.25), (.9 * s, 1.05 * s, .5 * s), hw, (0, 0, rot))
    win = emit_mat('jendela_kapal', (1, .7, .35), 4)
    for k in range(4): B.box('jendela', P(-2.69, -.45 + k * .3, 1.6), (.03 * s, .14 * s, .2 * s), win, (0, 0, rot))
    pm = B.mat('lubang_meriam', (.02, .015, .01), .8)
    for sd in (-1, 1):
        for k in range(6): B.box('meriam', P(-1.2 + k * .55, sd * .93, .55), (.16 * s, .04 * s, .14 * s), pm, (0, 0, rot))
    tops = []
    for mx, mh in (((-1.3, 3.4), (.35, 4.6), (1.8, 3.6)) if not bare else ((.35, 2.),)):
        top = P(mx, 0, .9 + mh); tops.append(top); B.cyl('tiang', P(mx, 0, .9), top, .065 * s, hw, 10)
        for f, wd, hh in ((.3, 2.1, .34), (.66, 1.55, .26)) if not bare else ():
            zc = .9 + mh * (f + hh / 2)
            B.cyl('palang', P(mx, -wd / 2 - .1, zc + mh * hh / 2), P(mx, wd / 2 + .1, zc + mh * hh / 2), .03 * s, hw, 6)
            g = bmesh.new(); bmesh.ops.create_grid(g, x_segments=12, y_segments=12, size=.5)
            for v in g.verts:
                u, vv = v.co.x, v.co.y
                v.co = Vector((.32 * (1 - (2 * u) ** 2) * (1 - (2 * vv) ** 2 * .5), u * wd * (1 - .12 * (vv + .5)), vv * mh * hh))
            so = mesh_from_bm('layar', g, sm); so.location = P(mx + .07, 0, zc); so.rotation_euler = (0, 0, rot); so.scale = (s, s, s)
            so.modifiers.new('s', 'SOLIDIFY').thickness = .01
        for sd in (-1, 1):
            for k in (-.3, .3): B.cyl('tali', top, P(mx + k, sd * .95, 1.), .006 * s, rope, 4)
    if bare: return
    B.cyl('cucur', P(2.6, 0, 1.3), P(4.1, 0, 2.0), .05 * s, hw, 8)
    B.cyl('tali', P(4.1, 0, 2.0), tops[2], .006 * s, rope, 4); B.cyl('tali', tops[2], tops[1], .006 * s, rope, 4); B.cyl('tali', tops[1], tops[0], .006 * s, rope, 4)
    for t_ in tops[1:2]: flag(t_ + Vector((0, 0, .05)), .7 * s, .4 * s, (.7, .1, .1), (.85, .75, .2), .05)


def kora(loc, rot, s=1., sail=(.75, .68, .52)):
    hw = B.wood('kora', (.14, .07, .03), (.3, .17, .08), 5.)
    x0, y0, z0 = loc; c, n = math.cos(rot), math.sin(rot)
    P = lambda dx, dy, dz: Vector((x0 + (dx * c - dy * n) * s, y0 + (dx * n + dy * c) * s, z0 + dz * s))
    bm = bmesh.new(); rings = []
    for i in range(13):
        t = i / 12; px = -3.2 + 6.4 * t; wdt = .55 * math.sin(math.pi * t) + .04; dep = .45 * math.sin(math.pi * t) + .05
        up = .25 + 1.3 * max(0, abs(t - .5) * 2 - .75) * 4
        rings.append([bm.verts.new((px, -wdt, up)), bm.verts.new((px, 0, -dep)), bm.verts.new((px, wdt, up))])
    for a, b in zip(rings, rings[1:]):
        bm.faces.new((a[0], b[0], b[1], a[1])); bm.faces.new((a[1], b[1], b[2], a[2]))
    o = mesh_from_bm('perahu', bm, hw); o.location = P(0, 0, 0); o.rotation_euler = (0, 0, rot); o.scale = (s, s, s)
    o.modifiers.new('s', 'SOLIDIFY').thickness = .06
    for sd in (-1, 1):
        B.cyl('cadik', P(-2.6, sd * 1.7, -.05), P(2.6, sd * 1.7, -.05), .08 * s, hw, 8)
        for bx in (-1.6, 0, 1.6): B.cyl('bambu', P(bx, 0, .2), P(bx, sd * 1.7, 0), .04 * s, hw, 6)
    for i in range(10):
        for sd in (-1, 1):
            a = math.sin(i * .9) * .3
            B.cyl('dayung', P(-2.3 + i * .5, sd * .45, .3), P(-2.3 + i * .5 + a, sd * 1.5, -.55), .02 * s, hw, 5)
    B.cyl('tiang', P(.3, 0, .1), P(.3, 0, 3.6), .06 * s, hw, 8)
    sm = B.noisy_mat('layar', tuple(v * .85 for v in sail), sail, 4, .95, .25)
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=8, y_segments=8, size=.5)
    for v in bm.verts:
        u, vv = v.co.x + .5, v.co.y + .5
        v.co = Vector((u * 2.4 - .2, .3 * math.sin(math.pi * u) * math.sin(math.pi * vv), vv * 2.8 * (1 - u * .35)))
    so = mesh_from_bm('layar', bm, sm); so.location = P(.3, 0, .8); so.rotation_euler = (0, 0, rot - .35); so.scale = (s, s, s)
    rm = B.noisy_mat('atap', (.22, .15, .07), (.45, .33, .16), 30, .95, .8)
    cone('atap', P(-1.6, 0, .8), .8 * s, .05, .6 * s, rm, 4, (0, 0, rot + .78))


def warplane(loc, rot, s=1., col=(.22, .26, .2)):
    m = B.mat('pesawat', col, .45, .35); x0, y0, z0 = loc; made = mark()
    body = lathe('badan', [(-2.3, .02), (-2.0, .12), (-1.0, .25), (.2, .34), (1.4, .36), (1.95, .33), (2.05, .2)], m, 20)
    body.rotation_euler = (0, math.pi / 2, 0); subsurf(body)
    sphere('moncong', (2.08, 0, 0), .2, B.mat('mesin', (.12, .12, .12), .3, .8), (.6, 1, 1), 16)
    def wing(name, x, span, root, tip, th, z=0., vert=False):
        g = bmesh.new(); vs = []
        for sy in (-1, 1) if not vert else (1,):
            pass
        pts = [(x + root / 2, 0), (x - root / 2, 0), (x - tip / 2 - .1, span), (x + tip / 2 - .1, span)]
        top = [g.verts.new((px, py, th / 2)) for px, py in pts]; bot = [g.verts.new((px, py, -th / 2)) for px, py in pts]
        g.faces.new(top); g.faces.new(bot[::-1])
        for k in range(4): g.faces.new((top[k], top[(k + 1) % 4], bot[(k + 1) % 4], bot[k]))
        o = mesh_from_bm(name, g, m, False); o.location = (0, 0, z)
        if vert: o.rotation_euler = (-math.pi / 2, 0, 0)
        return o
    for sd in (-1, 1):
        w = wing('sayap', .45, 2.9, 1.3, .6, .1, -.12); w.scale = (1, sd, 1)
        t = wing('ekor', -1.85, 1., .55, .3, .06, .05); t.scale = (1, sd, 1)
        B.cyl('tanda', (.35, sd * 2, -.06), (.35, sd * 2, -.055), .28, B.mat('bulatan', (.7, .05, .05), .5), 24)
    wing('sirip', -1.9, .75, .6, .3, .06, .1, True)
    sphere('kokpit', (.35, 0, .3), .2, glass('kaca', (.5, .6, .7), .05), (1.6, .85, .75), 16)
    for i in range(3):
        B.box('baling', (2.18, 0, 0), (.03, .1, 1.5), B.mat('baling', (.05, .05, .05), .4), (i * TAU / 3, 0, 0))
    e = bpy.data.objects.new('pesawat_root', None); bpy.context.collection.objects.link(e)
    for p_ in set(bpy.data.objects) - made - {e}:
        if p_.parent is None: p_.parent = e
    e.location = loc; e.rotation_euler = rot; e.scale = (s, s, s)
    return e


def crown(loc, s=1., m=None):
    gm = m or B.mat('emas', (1., .72, .3), .2, 1.)
    torus('cincin', (loc[0], loc[1], loc[2] + .1 * s), .6 * s, .08 * s, gm)
    torus('cincin', (loc[0], loc[1], loc[2] + .45 * s), .6 * s, .05 * s, gm)
    cone('pita', (loc[0], loc[1], loc[2] + .28 * s), .6 * s, .6 * s, .36 * s, gm, 48)
    for i in range(8):
        a = i / 8 * TAU; px, py = loc[0] + math.cos(a) * .6 * s, loc[1] + math.sin(a) * .6 * s
        cone('duri', (px, py, loc[2] + .7 * s), .09 * s, .01, .5 * s, gm, 8)
        sphere('mutiara', (px, py, loc[2] + .98 * s), .06 * s, B.mat('mutiara', (.95, .93, .88), .15), seg=12)
        sphere('permata', (math.cos(a) * .66 * s + loc[0], math.sin(a) * .66 * s + loc[1], loc[2] + .28 * s), .07 * s,
               B.mat('rubi' if i % 2 else 'zamrud', (.6, .02, .05) if i % 2 else (.02, .4, .15), .05, .1), seg=12)
    for a in (0, math.pi / 2):
        tube('lengkung', [(loc[0] + math.cos(a) * .6 * s * t, loc[1] + math.sin(a) * .6 * s * t, loc[2] + (.45 + .55 * math.cos(t * math.pi / 2)) * s) for t in [k / 10 * 2 - 1 for k in range(11)]], .035 * s, gm)
    sphere('bola', (loc[0], loc[1], loc[2] + 1.08 * s), .12 * s, gm, seg=16)


def sword(loc, rot, s=1., blade=None):
    bm_ = blade or B.mat('baja', (.75, .76, .78), .15, 1.); gm = B.mat('emas', (1., .72, .3), .25, 1.)
    gp = B.mat('gagang', (.15, .06, .03), .5)
    e = bpy.data.objects.new('pedang', None); bpy.context.collection.objects.link(e)
    bm = bmesh.new(); prof = [(0, .07), (2.6, .06), (3.1, 0)]
    vs = []
    for x, wd in prof: vs.append([bm.verts.new((x, -wd, 0)), bm.verts.new((x, 0, .015)), bm.verts.new((x, wd, 0)), bm.verts.new((x, 0, -.015))])
    for a, b in zip(vs, vs[1:]):
        for k in range(4): bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]))
    bl = mesh_from_bm('bilah', bm, bm_, False); bl.parent = e
    for o in (B.box('pelindung', (0, 0, 0), (.08, .6, .08), gm), B.cyl('gagang', (0, 0, 0), (-.7, 0, 0), .05, gp, 10)):
        o.parent = e
    sphere('pommel', (-.75, 0, 0), .09, gm, seg=12).parent = e
    e.location = loc; e.rotation_euler = rot; e.scale = (s, s, s); return e


def chain(pts, r=.25, t=.06, m=None):
    m = m or B.mat('besi', (.22, .21, .2), .45, .9)
    for i in range(len(pts) - 1):
        a, b = Vector(pts[i]), Vector(pts[i + 1]); d = b - a; n = max(1, int(d.length / (r * 1.6)))
        for k in range(n):
            p = a + d * (k + .5) / n; q = d.to_track_quat('X', 'Z').to_euler()
            o = torus('mata', p, r, t, m, seg=(20, 8)); o.scale = (1.5, 1, 1)
            o.rotation_euler = (q.x + (k % 2) * math.pi / 2, q.y, q.z)


def table(loc, size=(4, 2.6), h=.9, m=None):
    m = m or B.wood('meja', (.12, .06, .03), (.26, .14, .07), 2.)
    B.box('daun_meja', (loc[0], loc[1], loc[2] + h), (size[0], size[1], .08), m)
    for sx in (-1, 1):
        for sy in (-1, 1): B.box('kaki', (loc[0] + sx * (size[0] / 2 - .15), loc[1] + sy * (size[1] / 2 - .15), loc[2] + h / 2), (.1, .1, h), m)
    return loc[2] + h + .04


def room(c1=(.25, .18, .12), c2=(.35, .26, .17), w=10, h=5):
    wm = B.noisy_mat('dinding', c1, c2, 3, .9, .2); fm = B.wood('lantai', (.1, .05, .02), (.22, .12, .06), 1.5)
    B.box('lantai', (0, 0, -.05), (w, w, .1), fm); B.box('dinding_bl', (0, w / 2, h / 2), (w, .2, h), wm)
    B.box('dinding_kr', (-w / 2, 0, h / 2), (.2, w, h), wm); B.box('dinding_kn', (w / 2, 0, h / 2), (.2, w, h), wm)
    B.box('plafon', (0, 0, h), (w, w, .1), wm)


def candle(loc, h=.35):
    B.cyl('lilin', loc, (loc[0], loc[1], loc[2] + h), .05, B.mat('lilin', (.95, .9, .8), .4), 16)
    sphere('api', (loc[0], loc[1], loc[2] + h + .06), .03, emit_mat('api', (1, .6, .2), 60), (1, 1, 2.2), 12)
    B.point((loc[0], loc[1], loc[2] + h + .12), 25, (1, .6, .3), .05)


def fire(loc, s=1.):
    em2 = emit_mat('api2', (1, .8, .4), 80)
    fm = bpy.data.materials.new('api_volume'); fm.use_nodes = True; nt = fm.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); pv = nt.nodes.new('ShaderNodeVolumePrincipled')
    tc = nt.nodes.new('ShaderNodeTexCoord'); sx = nt.nodes.new('ShaderNodeSeparateXYZ'); nz = nt.nodes.new('ShaderNodeTexNoise')
    g2 = nt.nodes.new('ShaderNodeVectorMath'); g2.operation = 'MULTIPLY_ADD'; g2.inputs[1].default_value = (2, 2, 2); g2.inputs[2].default_value = (-1, -1, -1); nt.links.new(tc.outputs['Generated'], g2.inputs[0])
    nz.noise_dimensions = '4D'; nz.inputs['W'].default_value = T * 6 + loc[0]; nz.inputs['Scale'].default_value = 3.; nz.inputs['Detail'].default_value = 8
    nt.links.new(g2.outputs[0], nz.inputs['Vector']); nt.links.new(g2.outputs[0], sx.inputs[0])
    # bentuk: lebar mengecil ke atas, pudar di puncak
    rad = nt.nodes.new('ShaderNodeVectorMath'); rad.operation = 'LENGTH'; mul = nt.nodes.new('ShaderNodeVectorMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = (1, 1, 0)
    nt.links.new(g2.outputs[0], mul.inputs[0]); nt.links.new(mul.outputs[0], rad.inputs[0])
    h01 = nt.nodes.new('ShaderNodeMapRange'); h01.inputs[1].default_value = -1; h01.inputs[2].default_value = 1; nt.links.new(sx.outputs[2], h01.inputs[0])
    wid = nt.nodes.new('ShaderNodeMath'); wid.operation = 'MULTIPLY_ADD'; wid.inputs[1].default_value = -.85; wid.inputs[2].default_value = 1.; nt.links.new(h01.outputs[0], wid.inputs[0])
    shp = nt.nodes.new('ShaderNodeMath'); shp.operation = 'SUBTRACT'; nt.links.new(wid.outputs[0], shp.inputs[0]); nt.links.new(rad.outputs[1], shp.inputs[1])
    nn = nt.nodes.new('ShaderNodeMath'); nn.operation = 'MULTIPLY_ADD'; nn.inputs[1].default_value = 1.1; nn.inputs[2].default_value = -.75
    nt.links.new(nz.outputs['Fac'], nn.inputs[0])
    sm_ = nt.nodes.new('ShaderNodeMath'); sm_.operation = 'ADD'; nt.links.new(shp.outputs[0], sm_.inputs[0]); nt.links.new(nn.outputs[0], sm_.inputs[1])
    den = nt.nodes.new('ShaderNodeMath'); den.operation = 'MULTIPLY'; den.use_clamp = True; den.inputs[1].default_value = 4.; nt.links.new(sm_.outputs[0], den.inputs[0])
    tmp = nt.nodes.new('ShaderNodeMapRange'); tmp.inputs[3].default_value = 900; tmp.inputs[4].default_value = 1900; nt.links.new(den.outputs[0], tmp.inputs[0])
    pv.inputs['Density'].default_value = 0; bi = nt.nodes.new('ShaderNodeMath'); bi.operation = 'MULTIPLY'; bi.inputs[1].default_value = 6.; nt.links.new(den.outputs[0], bi.inputs[0]); nt.links.new(bi.outputs[0], pv.inputs['Blackbody Intensity'])
    nt.links.new(tmp.outputs[0], pv.inputs['Temperature'])
    nt.links.new(pv.outputs[0], out.inputs['Volume'])
    fl = B.box('api', (loc[0], loc[1], loc[2] + .95 * s), (1.1 * s, 1.1 * s, 1.9 * s), fm)
    wm = B.wood('kayu_bakar', (.05, .03, .02), (.15, .08, .04))
    for i in range(6):
        a = i / 6 * TAU; B.cyl('kayu', (loc[0] + math.cos(a) * .7 * s, loc[1] + math.sin(a) * .7 * s, loc[2]), (loc[0], loc[1], loc[2] + .5 * s), .07 * s, wm, 8)
    B.point((loc[0], loc[1], loc[2] + 1 * s), 900 * s, (1, .5, .2), .4)
    for i in range(30):
        sphere('bara', (loc[0] + rnd(-1, 1) * s, loc[1] + rnd(-1, 1) * s, loc[2] + (rnd(1, 4) + T * 3) % 4.5 * s), .015 * s, em2, seg=6)


def relief_map(lon0, lon1, lat0, lat1, width, hi=None, sea_c=(.02, .08, .14)):
    """peta timbul dari garis pantai ISL/ELL (sama dengan peta titik di halaman)"""
    import re
    js = open(os.path.join(ROOT, 'shared', 'story.js')).read()
    isl = {k: eval(v) for k, v in re.findall(r"(\w+): (\[\[.*?\]\]),?\n", js[js.index('const ISL'):js.index('const ELL')])}
    ell = {k: eval(v) for k, v in re.findall(r"(\w+): (\[[-\d., ]+\])", js[js.index('const ELL'):js.index('const inPoly')])}
    def inpoly(x, y, P):
        c = False; j = len(P) - 1
        for i in range(len(P)):
            if (P[i][1] > y) != (P[j][1] > y) and x < (P[j][0] - P[i][0]) * (y - P[i][1]) / (P[j][1] - P[i][1]) + P[i][0]: c = not c
            j = i
        return c
    def land(lo, la):
        for k, P in isl.items():
            if inpoly(lo, la, P): return k
        for k, (cx, cy, rx, ry) in ell.items():
            if ((lo - cx) / rx) ** 2 + ((la - cy) / ry) ** 2 < 1: return k
        return None
    sc = width / (lon1 - lon0); res_x = 200; res_y = int(res_x * (lat1 - lat0) / (lon1 - lon0))
    bm = bmesh.new(); grid = []
    for j in range(res_y + 1):
        row = []
        for i in range(res_x + 1):
            lo = lon0 + (lon1 - lon0) * i / res_x; la = lat0 + (lat1 - lat0) * j / res_y
            k = 0; cnt = 0
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if land(lo + dx * .12, la + dy * .12): cnt += 1
            z = cnt / 9 * (.25 + .35 * abs(math.sin(lo * 3.1) * math.cos(la * 2.7)) + .08 * math.sin(lo * 9 + la * 7)) * sc * .25 if cnt else -.05
            row.append(z)
        grid.append(row)
    for _ in range(2):
        grid = [[sum(grid[min(res_y, max(0, j + dj))][min(res_x, max(0, i + di))] for dj in (-1, 0, 1) for di in (-1, 0, 1)) / 9 for i in range(res_x + 1)] for j in range(res_y + 1)]
    grid = [[bm.verts.new(((lon0 + (lon1 - lon0) * i / res_x - lon0) * sc - width / 2, (lat0 + (lat1 - lat0) * j / res_y - lat0) * sc - (lat1 - lat0) * sc / 2, grid[j][i])) for i in range(res_x + 1)] for j in range(res_y + 1)]
    for j in range(res_y):
        for i in range(res_x): bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
    lm = B.mat('daratan', (1, 1, 1), .85)
    nt = lm.node_tree; b = nt.nodes['Principled BSDF']; g = nt.nodes.new('ShaderNodeNewGeometry'); sp = nt.nodes.new('ShaderNodeSeparateXYZ')
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs[1].default_value = 0; mr.inputs[2].default_value = .25 * sc * .25
    cr = nt.nodes.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].color = (.025, .07, .02, 1); cr.color_ramp.elements[1].color = (.09, .12, .04, 1)
    nt.links.new(g.outputs['Position'], sp.inputs[0]); nt.links.new(sp.outputs[2], mr.inputs[0]); nt.links.new(mr.outputs[0], cr.inputs[0]); nt.links.new(cr.outputs[0], b.inputs['Base Color'])
    mesh_from_bm('peta', bm, lm)
    plane('laut_peta', (0, 0, .0), (width * 12, width * 12), water_mat(sea_c, .15))
    B.flat_world((.35, .5, .7), .8); bpy.context.scene.view_settings.exposure = -.6
    P = lambda lo, la, z=0: Vector(((lo - lon0) * sc - width / 2, (la - lat0) * sc - (lat1 - lat0) * sc / 2, z))
    return P, sc


# ---------------------------------------------------------------- adegan
def cam(loc, look, lens=35, dof=None, dolly=.14, orbit=.16):
    L, K = Vector(loc), Vector(look); k = ez(T)
    if HDCAM: dolly = 0; k = .5  # mode HD: kamera diam, gerak 3D dibuat di halaman
    L = L + (K - L) * dolly * k
    a = (k - .5) * orbit; d = L - K; L = K + Vector((d.x * math.cos(a) - d.y * math.sin(a), d.x * math.sin(a) + d.y * math.cos(a), d.z))
    c = B.camera(tuple(L), look, lens); CAMF[0] = (K - L).length
    if dof: c.data.dof.use_dof = True; c.data.dof.focus_distance = dof[0]; c.data.dof.aperture_fstop = dof[1]
    return c


S = {}
def scene(key):
    def deco(f): S[key] = f; return f
    return deco


def sunset_sea(elev=4, rot=-20, strength=1., dust=1.5, amp=.35, c=(.01, .05, .07), sun_e=4, sun_c=(1, .6, .35), storm=0.):
    sky_(elev, rot, strength, dust); B.sun(elev, rot, sun_e, sun_c, 1.)
    return sea(amp=amp, c=c, storm=storm)


def palms(n, cx, cy, spread, z=0):
    tm = B.wood('batang_kelapa', (.18, .13, .08), (.33, .25, .16), 8.); lm = B.noisy_mat('daun_kelapa', (.05, .12, .03), (.16, .28, .06), 5, .7, .3)
    for i in range(n): B.palm((cx + rnd(-spread, spread), cy + rnd(-spread, spread), z), rnd(5, 8), rnd(.6, 2), rnd(0, TAU), tm, lm)


# ---------- pembuka (island) ----------
@scene('barakati/island')
def _():
    room((.12, .08, .05), (.2, .14, .09)); z = table((0, 0, 0))
    m = kain('barakati'); plane('kain', (0, -.25, z + .005), (1.4, 2.2), m, (0, 0, 0))
    yr = lerp(-1.3, .92, ez(st_(0, .8)))  # gulungan bergulir menjauh, kain terbentang
    A = mark(); B.cyl('gulungan', (-.72, yr, z + .13), (.72, yr, z + .13), .13, m, 32); aksi(A, 'xf')
    if yr < .9: plane('penutup', (0, (yr + .9) / 2, z + .007), (1.44, .9 - yr), B.wood('meja', (.12, .06, .03), (.26, .14, .07), 2.))
    B.area((2.5, -2, 4.2), (math.radians(40), 0, math.radians(50)), 380, (1, .78, .55), 1.2)
    B.point((-2, 1, 2.6), 40, (1, .7, .45), .5); fog(.03, (1, .9, .8), 10, (0, 0, 2.5))
    B.flat_world((.02, .015, .01), .3)
    cam((0, -3.3, z + 2.3), (0, -.1, z), 45, (3.6, 2.8))

@scene('borero/island')
def _():
    room((.08, .06, .05), (.14, .1, .08)); z = table((0, 0, 0))
    pm = img_mat('lontar', os.path.join(ROOT, 'borero', 'kain.jpg'), .9, 0)
    paper = B.noisy_mat('kertas', (.55, .42, .25), (.78, .64, .4), 4, .9, .1)
    plane('naskah', (0, 0, z + .005), (1.2, 1.9), paper)
    A = mark()
    font = bpy.data.curves.new('aksara', 'FONT'); txt = 'ꦲ ꦤ ꦕ ꦫ\nꦏ ꦢ ꦠ ꦱ\nꦮ ꦭ ꦥ ꦝ'; font.body = txt[:max(1, int(len(txt) * min(1, T * 1.15)))]; font.size = .22; font.align_x = 'CENTER'; font.font = jfont()
    t = ob('aksara', font, B.mat('tinta', (.03, .02, .01), .7)); t.location = (0, .2, z + .01)
    aksi(A, 'wipe', d='tb')
    for y in (-.95, .95): B.cyl('gulung', (-.68, y, z + .06), (.68, y, z + .06), .06, B.wood('rol', (.1, .05, .02), (.2, .1, .05)), 24)
    candle((1.1, .6, z)); B.cyl('pena', (.7, -.6, z + .02), (1.2, -.2, z + .25), .012, B.mat('bulu', (.9, .88, .8), .6), 6)
    B.cyl('tinta', (.95, -.75, z), (.95, -.75, z + .12), .08, glass('botol', (.1, .1, .15)), 16)
    B.flat_world((.01, .01, .02), .2); B.point((-2, -2, 3), 8, (.5, .6, .9), 1.)
    cam((-.3, -2.4, z + 1.9), (0, .05, z), 42, (2.9, 2.2))

@scene('bunga-nenek-jaenab/island')
def _():
    room((.16, .11, .07), (.24, .17, .11)); wm = B.wood('peti', (.12, .06, .03), (.3, .16, .07), 3.); br = B.mat('kuningan', (.85, .6, .25), .3, 1.)
    for (x, y, z, a, b, c) in [(0, .55, .4, 1.6, .06, .8), (0, -.55, .4, 1.6, .06, .8), (.78, 0, .4, .06, 1.1, .8), (-.78, 0, .4, .06, 1.1, .8), (0, 0, .03, 1.6, 1.1, .06)]:
        B.box('peti', (x, y, z), (a, b, c), wm)
    for x in (-.5, .5): B.box('pita', (x, 0, .4), (.06, 1.14, .82), br)
    b0 = mark(); B.box('tutup', (0, 0, .84), (1.62, 1.14, .08), wm); B.box('pita_t', (-.5, 0, .885), (.06, 1.16, .02), br); B.box('pita_t', (.5, 0, .885), (.06, 1.16, .02), br)
    pivot(b0, (0, .56, .8), (math.radians(-110) * ez(st_(.05, .75)), 0, 0))
    m = kain('bunga-nenek-jaenab')
    for i in range(3): B.box('lipatan', (0, -.02 + i * .04, .25 + i * .12), (1.4 - i * .1, .95 - i * .08, .1), m)
    plane('kain_atas', (0, .06, .551), (1.2, .79), m)
    B.point((0, 0, 1.3), 60, (1, .75, .45), .3); B.area((-2, -2, 3.5), (math.radians(45), 0, math.radians(-45)), 200, (1, .85, .7), 1.5)
    B.flat_world((.02, .015, .01), .3); fog(.02, (1, .9, .8), 10, (0, 0, 2.5))
    cam((2.4, -3.4, 2.8), (0, .1, .4), 40, (4.4, 2.8))

@scene('burung-bidadari/island')
def _():
    sky_(35, 30, .7, 2); B.sun(35, 30, 5, (1, .92, .75), 2)
    terrain(80, 80, lambda x, y: math.sin(x * .2) * math.cos(y * .15) * .8, (.08, .1, .03), (.18, .16, .06))
    tm = B.noisy_mat('kulit_kayu', (.1, .08, .05), (.25, .2, .14), 10, .9, .5); lm = B.noisy_mat('daun', (.03, .09, .02), (.1, .22, .05), 6, .6, .3)
    for i in range(70):
        x, y = rnd(-18, 18), rnd(-4, 40)
        if abs(x) < 1.5 and y < 8: continue
        leafy_tree((x, y, 0), rnd(9, 16), rnd(2, 4), tm, lm, 6)
    for i in range(40): sphere('semak', (rnd(-10, 10), rnd(0, 14), 0), rnd(.4, 1.1), lm, (1, 1, .6), 10)
    fog(.035, (.9, 1, .9), 100, (0, 10, 10), .5)
    cam((0, -6, 1.7), (0, 10, 4), 30, dolly=.55, orbit=.1)

@scene('gamode-mabunga/island')
def _():
    sky_(3, -60, 1., 3); B.sun(3, -60, 4, (1, .55, .3), 1.5)
    bm_ = B.wood('dahan', (.12, .07, .04), (.25, .15, .08), 8.); lm = B.mat('daun', (.06, .2, .04), .35); bud = B.mat('cengkeh', (.45, .1, .05), .5); hd = B.mat('kepala', (.75, .45, .1), .45)
    pts = [(-3, 0, -.6), (-1.5, 0, .2), (0, 0, .5), (1.5, 0, .9), (3, 0, 1.6)]; tube('dahan', pts, .08, bm_, 10, .05)
    for i, (x, y, z) in enumerate([(-1.2, 0, .3), (.2, 0, .55), (1.4, 0, .85)]):
        for j in range(12):
            a = j / 12 * TAU; d = Vector((math.cos(a) * .35, math.sin(a) * .35, .9)).normalized()
            p0 = Vector((x, y, z)); p1 = p0 + d * .35 * (.35 + .65 * ez(st_(i * .15, .6 + i * .15)))
            B.cyl('kuncup', p0, p1, .022, bud, 8); sphere('kepala', p1 + d * .03, .04, hd, seg=10)
        for k in range(3):
            a = rnd(0, TAU); sphere('daun', (x + math.cos(a) * .5, y + math.sin(a) * .5, z - .1), .5, lm, (1, .35, .06), 16).rotation_euler = (rnd(-.5, .5), rnd(-.5, .5), a)
    B.area((.5, -3, 1.6), (math.radians(70), 0, 0), 120, (1, .8, .6), 2.)
    cam((.2, -3., 1.), (.2, 0, .6), 55, (3., 1.8))

@scene('jou-kota/island')
def _():
    sky_(8, 210, 1., 1.6); B.sun(8, 210, 4.5, (1, .7, .45), 1.)
    terrain(200, 120, lambda x, y: max(0, 6 - (x * x + (y - 20) ** 2) ** .5 * .25) + math.sin(x * .3) * .2, (.12, .16, .05), (.3, .3, .12))
    st = B.noisy_mat('batu', (.5, .46, .4), (.75, .7, .62), 8, .8, .3); wh = B.mat('putih', (.85, .82, .74), .6); rf = B.mat('genteng', (.25, .06, .04), .55)
    for i in range(14): B.box('anak_tangga', (0, 4 + i * .55, .1 + i * .32), (3.5, .6, .3), st)
    B.box('alas', (0, 16, 4.4), (14, 9, 1.2), st); B.box('istana', (0, 16, 6.3), (10, 6, 2.8), wh)
    for i in range(9): B.cyl('pilar', (-4.4 + i * 1.1, 12.8, 5), (-4.4 + i * 1.1, 12.8, 7.7), .18, wh, 12)
    for (r, hh, z) in ((8, 2.2, 7.7), (5.6, 1.8, 9.9), (3.4, 1.6, 11.7)):
        o = cone('atap', (0, 16, z + hh / 2), r, .3, hh, rf, 4, (0, 0, math.radians(45))); o.scale = (1, .8, 1)
    B.cyl('tiang', (0, 16, 13), (0, 16, 15.5), .05, B.mat('emas', (1, .72, .3), .25, 1.), 8)
    A = mark(); flag(Vector((0, 16, lerp(13.3, 14.8, ez(st_(.1, .8))))), 1.3, .8, (.85, .65, .1), (.85, .65, .1), .1); aksi(A, 'xf')
    palms(10, 0, 14, 12, 4)
    cam((6, -8, 3), (0, 14, 8), 32)

@scene('mahkota/island')
def _():
    sunset_sea(3, -10, 1., 2.5, .3)
    A = mark(); galleon((-6 + 9 * T, 30 - 6 * T, .2), math.radians(70), 1.2); aksi(A, 'xf')
    A = mark(); galleon((6 + 7 * T, 48 - 4 * T, .1), math.radians(75), 1.); aksi(A, 'xf')
    blob_island((40, 160, -.5), 30, 12, 6, B.noisy_mat('pulau', (.05, .08, .03), (.12, .14, .06), 3))
    palms(14, 40, 158, 18, 3)
    cam((0, -6, 2.2), (0, 40, 3), 38)

@scene('marasante/island')
def _():
    sunset_sea(2, 160, .9, 3., .45, (.015, .03, .05), 3.5, (1, .45, .25))
    for i, (x, y, s) in enumerate([(-3, 12, 1.1), (5, 22, 1.), (-8, 30, .9), (2, 42, .9), (12, 50, .8)]):
        A = mark(); kora((x, y - 9 * T, .25 + .1 * math.sin(T * 12 + i)), math.radians(rnd(60, 110)), s, (.6, .12, .08) if i == 0 else (.75, .66, .5)); aksi(A, 'xf')
    cam((-2, -4, 2.4), (0, 25, 2), 34)

@scene('marimoi/island')
def _():
    sky_(-6, 120, .3, 1); B.sun(25, -60, 2.5, (.6, .7, 1), 1.)
    sea(amp=.2, c=(.005, .015, .03))
    lm = B.noisy_mat('pulau', (.03, .05, .03), (.08, .1, .06), 3)
    for i, (x, y) in enumerate([(-30, 60), (25, 70), (-15, 120), (35, 130)]):
        blob_island((x, y, -.5), 14, 9, 5 + i % 2 * 2, lm, i)
        for k in range(12):
            q = (x + rnd(-9, 9), y - rnd(2, 7), rnd(.6, 1.6))
            if T > (i * 12 + k) / 52: sphere('lampu', q, .12, emit_mat('lampu', (1, .7, .35), 40), seg=8)
    for k in range(500): sphere('bintang', (rnd(-300, 300), rnd(300, 400), rnd(20, 200)), rnd(.2, .6), emit_mat('bintang', (1, 1, 1), 30), seg=6)
    A = mark(); sphere('bulan', (-120, 380, 40 + 50 * ez(T)), 9, emit_mat('bulan', (.9, .92, 1), 8), seg=24); aksi(A, 'xf')
    cam((0, -15, 14), (0, 90, 0), 32)

@scene('pala/island')
def _():
    sky_(40, 40, .8, 2); B.sun(40, 40, 3.5, (1, .95, .85), 2)
    bm_ = B.wood('dahan', (.12, .09, .06), (.25, .2, .14), 8.); lm = B.mat('daun', (.05, .16, .04), .3)
    tube('dahan', [(-3, 0, 2.6), (-1.5, 0, 2.1), (0, 0, 1.95), (1.5, 0, 2.3), (3, 0, 2.9)], .08, bm_)
    for i in range(16):
        sphere('daun', (rnd(-2.5, 2.5), rnd(-.5, .5), rnd(1.6, 2.8)), .7, lm, (1, .32, .04), 16).rotation_euler = (rnd(-1, 1), rnd(-1, 1), rnd(0, TAU))
    B.cyl('tangkai', (0, 0, 1.95), (0, 0, 1.6), .02, bm_, 6)
    skin = B.noisy_mat('kulit_pala', (.65, .6, .25), (.85, .78, .4), 12, .55, .2); flesh = B.mat('daging', (.92, .88, .7), .7)
    for sd in (-1, 1):
        A = mark()
        o = sphere('belahan', (sd * .2, 0, 1.15), .5, skin, (1, 1, 1.15), 48); bpy.context.view_layer.objects.active = o
        bm = bmesh.new(); bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.x * sd < 0], context='VERTS'); bm.to_mesh(o.data); bm.free()
        k = ez(st_(.1, .75)); o.modifiers.new('s', 'SOLIDIFY').thickness = .08; o.location.x = sd * .2 * k; o.rotation_euler = (0, 0, sd * .6 * k)
        aksi(A, 'xf')
    sphere('biji', (0, 0, 1.15), .28, B.noisy_mat('biji', (.08, .035, .015), (.2, .09, .04), 25, .25, .3), (1, 1, 1.12), 32)
    mace = B.mat('fuli', (.65, .02, .02), .35)
    for i in range(10):
        a = i / 10 * TAU; tube('fuli', [(math.cos(a) * .05, math.sin(a) * .05, .87), (math.cos(a) * .29, math.sin(a) * .29, 1.05), (math.cos(a + .5) * .3, math.sin(a + .5) * .3, 1.25), (0, 0, 1.44)], .025, mace, 6)
    terrain(40, 40, lambda x, y: -.2, (.08, .05, .03), (.18, .12, .07))
    cam((0, -5, 1.8), (0, 0, 1.5), 50, (5, 2.4))

@scene('pedang-tidore/island')
def _():
    B.flat_world((.08, .3, .42), 2.); B.sun(70, 20, 5, (.7, .95, 1), 3)
    terrain(80, 80, lambda x, y: -6 + math.sin(x * .6) * .25 + math.cos(y * .5) * .2, (.4, .36, .26), (.6, .55, .4))
    am = B.mat('karat', (.15, .12, .1), .55, .8); b0 = mark()
    B.cyl('batang', (0, 8, -3.5), (0, 8, .5), .14, am, 16); torus('cincin', (0, 8, .9), .4, .09, am, (math.pi / 2, 0, 0))
    B.cyl('palang', (-1, 8, -.1), (1, 8, -.1), .1, am, 12)
    torus('lengan', (0, 8, -2.4), 1.3, .14, am, (math.pi / 2, 0, math.pi), arc=math.pi)
    for sd in (-1, 1): cone('kait', (sd * 1.3, 8, -2.3), .3, .0, .6, am, 4, (0, sd * -.4, 0))
    chain([(0, 8, 1.3), (.3, 8, 4), (0, 8, 9)], .16, .05, am)
    pivot(b0, (0, 8, 0), (0, .12 * math.sin(T * 6) * (1 - T), 0)).location.z = 7 * (1 - ez(T)); aksi(b0, 'xf')
    rk = B.noisy_mat('karang', (.25, .2, .2), (.5, .3, .3), 6, .9, 1.)
    for i in range(30): displace(sphere('karang', (rnd(-12, 12), rnd(4, 30), -6), rnd(.4, 1.4), rk, (1, 1, .6), 12), .3, .5)
    fog(.03, (.3, .65, .8), 80, (0, 10, 0), .6)
    cam((3, -3, -2), (0, 8, -.5), 30)

@scene('peta-indonesia/island')
def _():
    sky_(35, 160, 1., .8); B.sun(35, 160, 4.5, (1, .95, .88), 1.5)
    terrain(200, 80, lambda x, y: math.sin(x * .1) * .3, (.1, .2, .05), (.2, .3, .08))
    B.cyl('tiang', (0, 0, 0), (0, 0, 11), .08, B.mat('besi', (.85, .85, .85), .3, .8), 16)
    sphere('puncak', (0, 0, 11.15), .18, B.mat('emas', (1, .72, .3), .2, 1.), seg=16)
    A = mark(); flag(Vector((.04, 0, lerp(2.2, 10.0, ez(st_(.05, .9))))), 3.6, 2.4, (.75, .03, .03), (.92, .9, .86), .3); aksi(A, 'xf')
    B.cyl('alas', (0, 0, 0), (0, 0, .5), 1.6, B.mat('beton', (.7, .68, .64), .8), 32)
    cam((5, -9, 1.2), (1.2, 0, 8.4), 28)

@scene('sakura/island')
def _():
    sky_(20, 60, .5, 4); B.sun(20, 60, 2.5, (.85, .88, .95), 4)
    sea(amp=.45, c=(.02, .04, .05))
    for i, (x, y, z, s) in enumerate([(-2, 18, 7, 1.), (4, 26, 9, .9), (-6, 34, 10, .8)]):
        A = mark(); warplane((x + 14 - 22 * T, y, z - T), (math.radians(5), math.radians(-6), math.radians(-95)), s); aksi(A, 'xf')
    fog(.006, (.8, .82, .86), 300, (0, 100, 0), .2)
    cam((4, -4, 4), (0, 22, 8), 34)

@scene('toadore/island')
def _():
    sky_(-8, 40, .3, 1); B.sun(30, -40, 1.5, (.6, .7, 1), 1)
    sea(amp=.3, c=(.004, .012, .025))
    for i, (x, y, s) in enumerate([(-3, 16, .8), (5, 24, .7), (-7, 32, .65), (1, 42, .6)]):
        A = mark()
        y -= 10 * T; kora((x, y, .2), math.radians(rnd(80, 100)), s)
        sphere('obor', (x + 2 * s, y, 2 * s), .08, emit_mat('obor', (1, .6, .25), 80), seg=8); B.point((x + 2 * s, y, 2.2 * s), 80, (1, .6, .3), .2)
        aksi(A, 'xf')
    for k in range(800): sphere('bintang', (rnd(-400, 400), rnd(200, 400), rnd(10, 260)), rnd(.2, .7), emit_mat('bintang', (1, 1, 1), 25), seg=6)
    cam((0, -4, 2.2), (0, 30, 5), 30)

@scene('tobaru/island')
def _():
    sky_(-4, 120, .25, 1); B.sun(35, -50, .6, (.6, .7, 1), 1)
    terrain(80, 60, lambda x, y: math.sin(x * .3) * .2, (.05, .07, .03), (.12, .12, .06))
    tm = B.noisy_mat('kulit_kayu', (.06, .05, .04), (.15, .12, .09), 10, .9, .5); lm = B.noisy_mat('daun', (.02, .05, .02), (.06, .12, .04), 6, .6, .3)
    for i in range(50):
        x, y = rnd(-25, 25), rnd(6, 40)
        if abs(x) < 6 and y < 14: continue
        leafy_tree((x, y, 0), rnd(8, 14), rnd(2, 3.5), tm, lm, 6)
    hut((0, 8, 0), 0, 4, 3, 2.2, 2.2)
    plane('jendela', (1.2, 6.49, 3.4), (.6, .5), emit_mat('jendela', (1, .6, .25), 12), (math.pi / 2, 0, 0))
    B.point((0, 8, 3.2), 120, (1, .6, .3), .5)
    fire((-3, 5, 0), .25 + .5 * ez(T))
    fog(.02, (.7, .75, .9), 80, (0, 10, 0), .4)
    cam((-5, -6, 1.8), (0, 8, 3), 32)


# ---------- bab cerita ----------
@scene('barakati/s1')
def _():
    room((.05, .03, .02), (.09, .06, .04)); z = table((0, 0, 0), (3, 2), .9, B.mat('meja_kilap', (.03, .015, .01), .05))
    B.cyl('bantal', (0, 0, z), (0, 0, z + .12), .75, B.noisy_mat('beludru', (.25, .02, .04), (.4, .04, .07), 20, .9, .1), 48)
    b0 = mark(); crown((0, 0, 0), .7); pivot(b0, (0, 0, z + .12 + .25 * ez(st_(.1, .7))), (0, 0, T * 1.4), origin=True); aksi(b0, 'xf')
    B.area((0, -1.5, 3.5), (math.radians(25), 0, 0), 260, (1, .85, .65), .8); B.point((1.5, 1.5, 2), 30, (.6, .7, 1), .5)
    B.flat_world((.005, .004, .003), .2); fog(.03, (1, .9, .8), 10, (0, 0, 2.5))
    cam((0, -3.6, z + .9), (0, 0, z + .55), 42, (3.6, 2.2))

@scene('barakati/s2')
def _():
    sky_(20, 200, .9, 1.5); B.sun(20, 200, 4, (1, .8, .6), 1.5)
    P, sc = relief_map(124, 136, -8, 4, 12)
    gm = emit_mat('rute', (1, .75, .3), 12)
    A = mark()
    for j, (lo, la) in enumerate(((127.9, 1.2), (133, -2), (129.5, -3.2), (132.7, -5.7), (130.6, -.6))):
        a = P(127.4, .68, .3); b = P(lo, la, .3); mid = (a + b) / 2 + Vector((0, 0, .8)); g = st_(j * .13, j * .13 + .4)
        if g > .05: tube('rute', [a + (mid - a) * t * 2 if t < .5 else mid + (b - mid) * (t * 2 - 1) for t in [k / 20 * g for k in range(21)]], .025, gm, 6)
        if g >= 1: sphere('tiba', b, .09, emit_mat('tiba', (1, .85, .4), 30), seg=10)
    aksi(A, 'wipe', d='lr')
    sphere('tidore', P(127.4, .68, .3), .12, emit_mat('titik', (1, .85, .4), 30), seg=12)
    cam((-1, -12, 4.5), (1, 1, 0), 30)

@scene('borero/s1')
def _():
    sky_(-3, 100, .35, 1); B.sun(20, -80, .3, (.6, .7, 1), 1)
    terrain(80, 40, lambda x, y: 0, (.08, .06, .04), (.15, .11, .07))
    fire((0, 0, 0), .8)
    for i in range(7):
        a = math.radians(200 + i * 20); r = 2.4
        person((math.cos(a) * r, math.sin(a) * r, 0), a + math.pi / 2, 1.2 if i % 3 else 1.7, pose='speak' if i == 3 else 'stand')
    hut((-4, 6, 0), .3, 3, 2.4, 1.8, 1.4); hut((5, 8, 0), -.4, 3, 2.4, 1.8, 1.4)
    cam((0, -5.5, 1.6), (0, 0, 1.1), 32)

@scene('borero/s2')
def _():
    room((.12, .09, .06), (.2, .15, .1)); z = table((0, 0, 0))
    paper = B.noisy_mat('kertas', (.6, .47, .3), (.82, .68, .45), 4, .9, .1); plane('kertas', (0, 0, z + .005), (1.3, 1.8), paper, (0, 0, .1))
    A = mark()
    font = bpy.data.curves.new('huruf', 'FONT'); txt = 'ꦲꦤꦕꦫꦏ\nꦢꦠꦱꦮꦭ\nꦥꦝꦗꦪꦚ'; nn = max(1, int(len(txt) * min(1, T * 1.1))); font.body = txt[:nn]; font.size = .14; font.align_x = 'CENTER'; font.font = jfont()
    t = ob('huruf', font, B.mat('tinta', (.02, .015, .01), .6)); t.location = (0, .25, z + .01); t.rotation_euler = (0, 0, .1)
    aksi(A, 'wipe', d='tb')
    line = txt[:nn].count('\n'); col = len(txt[:nn].split('\n')[-1]); px = -.35 + col * .14; py = .32 - line * .2
    A = mark(); B.cyl('pena', (px, py, z + .02), (px + .6, py + .6, z + .4), .012, B.mat('bulu', (.9, .88, .8), .6), 6); aksi(A, 'xf')
    B.cyl('botol', (.9, -.5, z), (.9, -.5, z + .14), .09, glass('botol', (.05, .05, .1)), 16)
    B.area((-2.5, -1.5, 3), (math.radians(40), 0, math.radians(-55)), 220, (1, .9, .75), 1.5); B.flat_world((.02, .02, .025), .3)
    cam((0, -1.9, z + 1.4), (0, .05, z), 42, (2.3, 2.))

@scene('bunga-nenek-jaenab/s1')
def _():
    room((.18, .12, .08), (.28, .2, .13), 10, 5)
    m = kain('bunga-nenek-jaenab')
    B.cyl('galah', (-1.6, 2, 2.4), (1.6, 2, 2.4), .04, B.wood('bambu', (.4, .32, .15), (.6, .5, .25)), 10)
    A = mark(); o = plane('kain_tua', (0, 2, 1.45), (2.4, 1.9), m, (math.pi / 2 + .12 * math.sin(T * 8), 0, .05 * math.sin(T * 5)), 30); displace(o, .06, .6); aksi(A, 'xf', rot=True)
    B.box('jendela', (-4.9, 1, 2.6), (.3, 1.4, 1.6), emit_mat('cahaya', (1, .85, .6), 3))
    B.area((-4.6, 1, 2.6), (0, math.radians(-90), 0), 600, (1, .82, .6), 1.4)
    B.flat_world((.02, .015, .01), .3); fog(.05, (1, .92, .8), 10, (0, 0, 2.5))
    cam((2.4, -4.6, 1.7), (0, 2, 1.5), 32)

@scene('bunga-nenek-jaenab/s2')
def _():
    sky_(12, 30, .9, 2); B.sun(12, 30, 4, (1, .8, .6), 1.5)
    terrain(120, 80, lambda x, y: 2 * math.exp(-(x * x + (y - 6) ** 2) / 40) + math.sin(x * .2) * .3, (.08, .12, .04), (.2, .22, .08))
    tm = B.wood('batang', (.12, .08, .05), (.25, .18, .1), 6.)
    tube('batang', [(0, 6, 1.6), (.1, 6, 3), (-.2, 6, 4.5)], .35, tm, 12, .2)
    for i in range(10):
        a = i / 10 * TAU; tube('cabang', [(-.2, 6, 4.2), (math.cos(a) * 1.5, 6 + math.sin(a) * 1.5, 5.2), (math.cos(a) * 2.8, 6 + math.sin(a) * 2.8, 5.6)], .12, tm, 8, .03)
        tube('akar', [(0, 6, 1.9), (math.cos(a) * 1.2, 6 + math.sin(a) * 1.2, 1.5), (math.cos(a) * 2.6, 6 + math.sin(a) * 2.6, .9)], .14, tm, 8, .03)
    fl = B.mat('bunga', (.95, .55, .65), .5); lf = B.mat('daun', (.05, .18, .04), .5)
    A = mark()
    for i in range(600):
        a = rnd(0, TAU); r = 3.2 * rnd(0, 1) ** .5
        q = (math.cos(a) * r, 6 + math.sin(a) * r, 5.4 + rnd(0, 1.4) * (1 - r / 4)); rr = rnd(.05, .12); g = 1 if i % 3 == 0 else ez(st_(i / 600 * .6, i / 600 * .6 + .35))
        if i % 40 == 0: clump('daun', q, .8, lf, .7, .45)
        if g > .02: sphere('bunga' if i % 3 else 'daun', q, rr * g, fl if i % 3 else lf, (1, 1, .8), 6)
    aksi(A, 'xf')
    cam((5, -6, 2), (0, 6, 3.6), 30)

@scene('burung-bidadari/s1')
def _():
    sky_(30, 220, .9, 1.4); B.sun(30, 220, 4, (1, .92, .8), 1.5)
    P, sc = relief_map(125.5, 129.5, -1.5, 3, 10, sea_c=(.02, .1, .14))
    A = mark()
    for lo, la in ((128.2, 1), (127.6, -.6)): sphere('penanda', P(lo, la, .5), .1 * (1 + .6 * abs(math.sin(T * 9))), emit_mat('titik', (.4, 1, .7), 25), seg=12)
    aksi(A, 'xf')
    cam((0, -14, 9), (.3, .5, 0), 30)

@scene('burung-bidadari/s2')
def _():
    sky_(25, 40, .7, 2); B.sun(25, 40, 4, (1, .95, .8), 2)
    bm_ = B.wood('dahan', (.1, .07, .04), (.22, .15, .09), 8.); tube('dahan', [(-3, 0, 1.5), (0, 0, 1.8), (3, 0, 2.1)], .07, bm_)
    br = B.noisy_mat('bulu_cokelat', (.16, .1, .05), (.3, .2, .1), 80, .7, .4); wt = B.mat('bulu_putih', (.95, .95, .93), .55)
    gr = B.mat('perisai', (.0, .55, .32), .15, .7); pu = B.mat('mahkota_ungu', (.32, .14, .5), .2, .6)
    body = lathe('badan', [(-.32, .0), (-.25, .1), (-.08, .19), (.1, .21), (.24, .17), (.33, .1), (.37, .0)], br, 24, .85)
    body.location = (0, 0, 2.15); body.rotation_euler = (math.radians(-12), 0, 0); subsurf(body, 2)
    sphere('kepala', (0, -.07, 2.58), .12, br, (.95, 1.05, 1), 24)
    sphere('topi', (0, -.08, 2.64), .1, pu, (1, 1.1, .55), 24)
    sh = lathe('perisai_dada', [(-.2, .0), (-.12, .14), (.05, .2), (.2, .13), (.28, .0)], gr, 24, .45); sh.location = (0, -.16, 2.28); sh.rotation_euler = (math.radians(-80), 0, 0); subsurf(sh, 2)
    for sd in (-1, 1): sh_ = cone('perisai_sisi', (sd * .14, -.2, 2.2), .12, .0, .35, gr, 16, (math.radians(-20), sd * math.radians(25), 0)); subsurf(sh_)
    cone('paruh', (0, -.2, 2.56), .028, 0, .13, B.mat('paruh', (.85, .78, .55), .35), 12, (math.radians(100), 0, 0))
    for sd in (-1, 1): sphere('mata', (sd * .06, -.16, 2.61), .016, B.mat('mata', (.01, .01, .01), .1), seg=10)
    for sd in (-1, 1):
        w = lathe('sayap', [(-.28, .0), (-.15, .09), (.1, .11), (.25, .05), (.3, .0)], br, 16, .3)
        w.location = (sd * .2, .06, 2.15); w.rotation_euler = (math.radians(-20), sd * math.radians(8) + sd * .7 * abs(math.sin(T * 10)) * st_(.5, .7), 0); subsurf(w)
        g = ez(st_(.1, .6))
        for k in range(2):
            pts = [(sd * .2, -.02, 2.32), (sd * lerp(.24, .38 + k * .12, g), -.06, lerp(2.42, 2.82 + k * .12, g)), (sd * lerp(.28, .62 + k * .16, g), -.1, lerp(2.3, 3.15 + k * .12, g)), (sd * lerp(.3, .78 + k * .18, g), -.12, lerp(2.2, 3.25 + k * .1, g))]
            pl = tube('bulu', pts, .018, wt, 8, .03); pl.scale = (1, 1, 1)
    tube('ekor', [(0, .25, 1.98), (0, .38, 1.7), (0, .42, 1.35)], .07, br, 10, .03)
    for sd in (-1, 1): tube('kaki', [(sd * .06, 0, 1.95), (sd * .06, -.02, 1.84)], .015, B.mat('kaki', (.4, .3, .2), .6), 6)
    lm = B.noisy_mat('daun', (.03, .09, .02), (.1, .22, .05), 6, .6, .3)
    for i in range(40): sphere('latar', (rnd(-12, 12), rnd(6, 20), rnd(-2, 8)), rnd(1, 2.5), lm, seg=10)
    cam((1., -5.6, 2.6), (0, 0, 2.45), 42, (5.7, 2.))

@scene('gamode-mabunga/s1')
def _():
    sky_(45, 120, 1., 1.2); B.sun(45, 120, 5, (1, .95, .85), 1.5)
    terrain(60, 40, lambda x, y: 0, (.16, .13, .09), (.25, .2, .14))
    mat_ = B.noisy_mat('tikar', (.32, .24, .12), (.45, .35, .18), 60, .9, .5)
    cl = B.noisy_mat('cengkeh_kering', (.18, .06, .03), (.35, .14, .06), 40, .7, 1.)
    for i, (x, y) in enumerate([(-1.6, 1), (1.4, 1.4), (0, 4), (-2.5, 5)]):
        B.box('tikar', (x, y, .02), (2.4, 1.8, .03), mat_, (0, 0, rnd(-.2, .2)))
        bm = bmesh.new()
        for k in range(700):
            t = bmesh.ops.create_cone(bm, cap_ends=True, segments=5, radius1=.012, radius2=.006, depth=.09)
            from mathutils import Matrix, Euler
            if k > 700 * min(1, T * 1.3 + .1) - i * 60: rnd(0, 1); rnd(0, 1); rnd(0, 1); rnd(0, 1); rnd(0, 1); bmesh.ops.delete(bm, geom=t['verts'], context='VERTS'); continue
            M = Matrix.Translation((x + rnd(-1.05, 1.05), y + rnd(-.75, .75), .05 + rnd(0, .02))) @ Euler((math.pi / 2 + rnd(-.3, .3), 0, rnd(0, TAU))).to_matrix().to_4x4()
            bmesh.ops.transform(bm, matrix=M, verts=t['verts'])
        mesh_from_bm('cengkeh', bm, cl)
    hut((4, 9, 0), -.3, 3, 2.4, 1.8, 1.2); palms(5, 0, 12, 8)
    cam((0, -3, 2.2), (0, 2.5, 0), 34)

@scene('gamode-mabunga/s2')
def _():
    room((.2, .15, .1), (.3, .23, .15)); wm = B.wood('alat', (.15, .08, .04), (.3, .18, .09), 3.)
    m = kain('gamode-mabunga')
    for x in (-1, 1): B.box('tiang', (x, 0, .8), (.1, .1, 1.6), wm)
    B.cyl('balok_atas', (-1.1, 0, 1.55), (1.1, 0, 1.55), .05, wm, 12); B.cyl('balok_bawah', (-1.1, -1.2, .7), (1.1, -1.2, .7), .06, m, 24)
    plane('kain', (0, -.6, 1.12), (1.9, 1.45), m, (math.radians(-55), 0, 0))
    th = B.mat('benang', (.9, .85, .75), .7); sx = -.95 + 1.9 * ez(T)
    A = mark(); B.cyl('teropong', (sx - .18, -.45, 1.22), (sx + .18, -.45, 1.22), .035, B.wood('teropong', (.25, .12, .05), (.4, .22, .1)), 12); aksi(A, 'xf')
    B.cyl('sisir', (-1, -.35 - .08 * abs(math.sin(T * 30)), 1.3), (1, -.35 - .08 * abs(math.sin(T * 30)), 1.3), .03, wm, 10)
    for i in range(60): B.cyl('benang', (-.95 + i * .032, 0, 1.55), (-.95 + i * .032, -.1, 1.45), .003, th, 4)
    for i, c in enumerate([(.6, .1, .1), (.9, .7, .2), (.1, .2, .5), (.95, .95, .9)]):
        B.cyl('gulungan', (1.6 + i * .25, -.6, .0), (1.6 + i * .25, -.6, .3), .09, B.mat('g', c, .7), 16)
    B.box('jendela', (-4.9, 0, 2.4), (.3, 1.6, 1.6), emit_mat('cahaya', (1, .9, .7), 3))
    B.area((-4.5, 0, 2.4), (0, math.radians(-90), 0), 900, (1, .9, .75), 2.); B.area((1.5, -3, 3), (math.radians(40), 0, math.radians(25)), 250, (1, .9, .8), 2.); B.flat_world((.03, .025, .02), .6)
    cam((2.6, -4.6, 2.1), (0, -.3, 1.), 32, (5.1, 2.6))

@scene('jou-kota/s1')
def _():
    room((.08, .07, .07), (.12, .1, .1), 12, 6)
    B.box('alas', (0, 0, .4), (1.4, 1.4, .8), B.mat('alas', (.1, .08, .07), .4))
    for (x, y) in ((-.7, -.7), (.7, -.7), (-.7, .7), (.7, .7)): B.cyl('kaca_tepi', (x, y, .8), (x, y, 3.3), .015, B.mat('besi', (.6, .6, .6), .3, 1.), 6)
    B.box('kaca', (0, 0, 2.05), (1.42, 1.42, 2.5), glass('vitrin', (.95, .97, 1)))
    m = kain('jou-kota')
    rb = lathe('jubah', [(.8, .58), (.95, .56), (1.4, .46), (1.9, .36), (2.3, .32), (2.55, .37), (2.72, .36), (2.82, .22), (2.9, .07)], m, 32, .75); subsurf(rb)
    for sd in (-1, 1): tube('lengan_jubah', [(sd * .36, 0, 2.62), (sd * .44, -.05, 2.2), (sd * .3, -.22, 1.85)], .11, m, 12, .09)
    sphere('kepala_patung', (0, 0, 3.02), .13, B.mat('kayu_patung', (.2, .12, .07), .5), (.92, 1, 1.12), 24)
    crown((0, 0, 3.08), .18)
    B.area((0, -1, 5.5), (math.radians(15), 0, 0), 30 + 400 * ez(st_(0, .6)), (1, .9, .75), .6); B.point((-3, -3, 3), 20, (.6, .7, 1), 1)
    B.flat_world((.003, .003, .004), .1)
    cam((1.6, -5.4, 2.3), (0, 0, 2.2), 34)

@scene('jou-kota/s2')
def _():
    room((.25, .18, .12), (.35, .26, .17), 12, 5); z = table((0, 0, 0), (2, 5), .85, B.wood('meja', (.1, .05, .02), (.22, .11, .05)))
    plane('taplak', (0, 0, z + .002), (1.6, 4.6), kain('jou-kota'))
    gm = B.mat('emas', (1, .72, .3), .2, 1.)
    for y in (-1.6, -.5, .6, 1.7):
        for sd in (-1, 1):
            B.cyl('piala', (sd * .55, y, z), (sd * .55, y, z + .22), .04, gm, 12); cone('mangkok', (sd * .55, y, z + .27), .03, .07, .1, gm, 16)
            B.box('kursi', (sd * 1.3, y, .9), (.55, .55, 1.8), B.wood('kursi', (.08, .04, .02), (.18, .09, .04)))
    for y in (-1, 1.1): candle((0, y, z))
    plane('peta', (0, .2, z + .004), (.7, .5), B.noisy_mat('peta', (.6, .48, .3), (.8, .66, .42), 4), (0, 0, .2))
    B.flat_world((.01, .008, .006), .2); B.box('jendela', (5.9, 0, 2.4), (.3, 2, 2), emit_mat('senja', (1, .6, .3), 4))
    cam((0, -4.6, 2.3), (0, .4, z), 32, dolly=.45, orbit=.25)

@scene('mahkota/s1')
def _():
    room((.1, .07, .05), (.17, .12, .08)); z = table((0, 0, 0), (2.4, 2))
    gm = B.mat('kuningan', (.85, .6, .25), .25, 1.)
    globe_m = bpy.data.materials.new('globe'); globe_m.use_nodes = True; nt = globe_m.node_tree; b = nt.nodes['Principled BSDF']
    n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 2.2; n.inputs['Detail'].default_value = 6
    cr = nt.nodes.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].position = .5; cr.color_ramp.elements[0].color = (.25, .35, .4, 1)
    cr.color_ramp.elements[1].position = .52; cr.color_ramp.elements[1].color = (.65, .52, .3, 1)
    nt.links.new(n.outputs['Fac'], cr.inputs[0]); nt.links.new(cr.outputs[0], b.inputs['Base Color']); b.inputs['Roughness'].default_value = .4
    sphere('bola_dunia', (0, 0, z + .75), .55, globe_m, seg=48).rotation_euler = (0, math.radians(23), T * 3.2)
    torus('meridian', (0, 0, z + .75), .62, .02, gm, (math.radians(90), math.radians(23), 0), (48, 8))
    B.cyl('kaki', (0, 0, z), (0, 0, z + .15), .25, gm, 24)
    A = mark(); galleon((-.75 + .5 * T, -.25 - .1 * T, z + .1), .5 + .3 * T, .12); aksi(A, 'xf')
    candle((.8, .4, z)); B.area((-2, -2, 3), (math.radians(45), 0, math.radians(-45)), 160, (1, .85, .65), 1.4)
    B.flat_world((.01, .008, .006), .2)
    cam((.4, -3.6, z + 1.2), (0, 0, z + .6), 40, (3.7, 2.4))

@scene('mahkota/s2')
def _():
    room((.05, .04, .03), (.1, .07, .05)); z = table((0, 0, 0), (3, 2.2), .9, B.mat('beludru', (.18, .02, .03), .9))
    b0 = mark(); crown((0, 0, 0), .55); pivot(b0, (0, 0, z + 1.4 * (1 - ez(st_(0, .7)))), (0, 0, -.8 * (1 - ez(T))), origin=True); aksi(b0, 'xf')
    cl = B.mat('cengkeh', (.25, .09, .04), .6); nm = B.mat('pala', (.35, .2, .1), .45); mace = B.mat('fuli', (.6, .05, .03), .4)
    for i in range(160):
        a = rnd(0, TAU); r = rnd(.65, 1.2); p = (math.cos(a) * r, math.sin(a) * r * .8, z + rnd(0, .05))
        if i % 4 == 0: sphere('pala', p, .07, nm, (1, 1, .85), 10)
        elif i % 9 == 0: sphere('fuli', p, .05, mace, (1.4, .6, .4), 8)
        else:
            d = Vector((rnd(-1, 1), rnd(-1, 1), 0)).normalized() * .1; B.cyl('cengkeh', p, Vector(p) + d, .012, cl, 5)
    B.area((0, -1.6, 3.4), (math.radians(25), 0, 0), 240, (1, .85, .6), .8); B.flat_world((.004, .003, .002), .2)
    cam((0, -3.2, z + 1.5), (0, 0, z + .45), 42, (3.5, 2.4))

@scene('marasante/s1')
def _():
    sky_(1, 0, .15, 4); B.sun(15, 60, .8, (.7, .75, .9), 6)
    sea(amp=.9, c=(.01, .02, .03), storm=.8)
    b0 = mark(); kora((0, 0, 0), math.radians(70), 1.1); pivot(b0, (0, 14 - 4 * T, 1.5 + .7 * math.sin(T * 9)), (.25 * math.sin(T * 7), .2 * math.sin(T * 9 + 1), 0), origin=True); aksi(b0, 'xf')
    fog(.012, (.4, .45, .55), 300, (0, 100, 0), .2)
    B.point((-30, 120, 60), 2e6, (.7, .8, 1), 3)
    cam((-3, -3, 2.6), (0, 18, 3), 30)

@scene('marasante/s2')
def _():
    sky_(-6, 30, .15, 1); B.sun(20, -40, .2, (.6, .7, 1), 1)
    terrain(80, 40, lambda x, y: math.sin(x * .2) * .1, (.25, .2, .15), (.4, .32, .22))
    sea(amp=.25, c=(.01, .015, .03), loc=(0, 40, -.3))
    fire((0, 4, 0), .6 + ez(T))
    for x in (-4, 4, -7, 7):
        B.cyl('obor', (x, 6, 0), (x, 6, 2.2), .05, B.wood('obor', (.1, .05, .02), (.2, .1, .05)), 8)
        sphere('api_obor', (x, 6, 2.4), .12, emit_mat('api', (1, .5, .15), 60), (1, 1, 1.8), 10); B.point((x, 6, 2.6), 150, (1, .55, .2), .2)
    for i in range(6): person((rnd(-6, 6), rnd(6, 9), 0), rnd(-.3, .3), 1.7, pose='raise' if T > .2 + i * .12 else 'stand')
    cam((0, -4, 1.7), (0, 5, 2), 32)

@scene('marimoi/s1')
def _():
    sky_(4, 80, .9, 2); B.sun(4, 80, 4, (1, .7, .45), 1)
    terrain(100, 40, lambda x, y: 0, (.12, .14, .05), (.26, .26, .1))
    st = B.noisy_mat('batu', (.3, .28, .25), (.5, .47, .42), 5, .85, .6)
    o = B.box('prasasti', (0, 4, 1.5), (4, .8, 3), st); displace(o, .03, .3)
    A = mark()
    font = bpy.data.curves.new('semboyan', 'FONT'); font.body = '\n'.join('MARIMOI NGONE FUTURU'.split()[:1 + int(min(2, T * 3))]); font.size = .62; font.align_x = 'CENTER'; font.extrude = .03
    t = ob('semboyan', font, B.mat('emas_pudar', (.8, .6, .25), .35, .8)); t.location = (0, 3.58, 2.2); t.rotation_euler = (math.pi / 2, 0, 0)
    aksi(A, 'wipe', d='tb')
    palms(6, 0, 12, 10)
    cam((1.5, -3.5, 1.6), (0, 4, 1.7), 34)

@scene('marimoi/s2')
def _():
    room((.2, .14, .09), (.3, .22, .14)); fm = B.wood('lantai', (.15, .08, .04), (.3, .18, .09), 2.)
    lidi = B.mat('lidi', (.55, .45, .25), .6); rope = B.noisy_mat('tali', (.4, .3, .15), (.55, .42, .22), 40, .9, .5)
    A = mark()
    for i in range(90):
        a = rnd(0, TAU); r = rnd(0, .14); sx, sy, sa = rnd(-1.8, 1.8), rnd(-1.2, 1.2), rnd(0, TAU); k = ez(st_(i / 90 * .5, i / 90 * .5 + .35))
        Av = Vector((math.cos(a) * r - .2, -1.1, .22 + math.sin(a) * r)); Bv = Vector((math.cos(a) * r * 1.6 + .1, 1.2, .26 + math.sin(a) * r * 1.6))
        c0 = Vector((sx, sy, .02)); d0 = Vector((math.cos(sa), math.sin(sa), 0)) * 1.15
        B.cyl('lidi', c0 - d0 + (Av - c0 + d0) * k, c0 + d0 + (Bv - c0 - d0) * k, .006, lidi, 4)
    pass  # lidi: tampil terikat di latar
    if T > .88: torus('ikat', (-.15, -.6, .22), .16, .03, rope, (0, math.pi / 2, math.pi / 2))
    B.cyl('lidi_patah', (1.0, -.8, .02), (1.2, .1, .02), .006, lidi, 4); B.cyl('lidi_patah', (1.25, .15, .02), (1.1, .9, .02), .006, lidi, 4)
    B.area((-2, -2, 3), (math.radians(45), 0, math.radians(-45)), 220, (1, .88, .7), 1.5); B.flat_world((.02, .015, .01), .3)
    cam((.4, -3.4, 2.4), (.1, 0, .1), 38, (4., 2.4))

@scene('pala/s1')
def _():
    sunset_sea(10, 200, 1., 1.6, .25, (.01, .05, .07), 4.5, (1, .75, .5))
    dm = B.wood('dermaga', (.15, .09, .05), (.3, .2, .12), 3.)
    B.box('dermaga', (0, 3, .7), (5, 12, .15), dm)
    for y in range(-2, 9, 2):
        for x in (-2.4, 2.4): B.cyl('tiang', (x, y, -1), (x, y, 1.1), .1, dm, 8)
    sack = B.noisy_mat('karung', (.45, .35, .2), (.6, .48, .3), 60, .95, .6); nm = B.mat('pala', (.35, .2, .1), .45)
    for i, (x, y) in enumerate([(-1.2, 0), (-.4, .4), (-1.5, 1.1), (1.2, 2.2), (1.6, 3)]):
        displace(sphere('karung', (x, y, 1.15), .45, sack, (.9, .9, 1.1), 16), .05, .2)
    for i in range(60): sphere('pala', (rnd(-.6, .4), rnd(-.8, -.2), .8), .06, nm, (1, 1, .85), 8)
    gm = B.mat('kuningan', (.85, .6, .25), .25, 1.)
    B.cyl('timbangan', (.9, -.3, .78), (.9, -.3, 1.9), .04, gm, 8); tl = .18 * math.sin(T * 5) * (1 - T)
    B.cyl('lengan', (.4, -.3, 1.85 + tl), (1.4, -.3, 1.85 - tl), .025, gm, 8)
    for x, dz in ((.45, tl), (1.35, -tl)): B.cyl('piring', (x, -.3, 1.4 + dz), (x, -.3, 1.43 + dz), .2, gm, 24)
    A = mark(); galleon((14 - 6 * T, 46 - 10 * T, .2), math.radians(30), 1.2); aksi(A, 'xf')
    cam((-.8, -7, 2.6), (0, 6, 1.3), 30)

@scene('pala/s2')
def _():
    sky_(50, 80, .8, 2); B.sun(50, 80, 4, (1, .95, .85), 2)
    terrain(80, 60, lambda x, y: math.sin(x * .25) * .3, (.08, .1, .04), (.18, .18, .08))
    tm = B.wood('batang', (.15, .12, .09), (.3, .25, .18), 6.); lm = B.noisy_mat('daun', (.03, .1, .02), (.08, .2, .04), 6, .4, .3)
    B.cyl('batang', (0, 6, 0), (0, 6, 6), .3, tm, 14)
    for i in range(18): clump('tajuk', (rnd(-2.5, 2.5), 6 + rnd(-2.5, 2.5), rnd(3.5, 8)), rnd(1, 1.8), lm, .8)
    skin = B.noisy_mat('kulit_pala', (.65, .6, .25), (.85, .78, .4), 12, .55, .2); mace = B.mat('fuli', (.65, .02, .02), .35)
    for i in range(12):
        p = (rnd(-2, 2), 6 + rnd(-2.6, -1.4), rnd(3.4, 5.5))
        subsurf(sphere('buah', p, .28, skin, (1, 1, 1.18), 24)); B.cyl('tangkai_buah', (p[0], p[1], p[2] + .3), (p[0], p[1], p[2] + .5), .015, tm, 6)
        if T > .25 + (i % 6) * .1: sphere('fuli', (p[0], p[1] - .2, p[2]), .14, mace, (1, .6, 1.2), 12)
    cam((7, -10, 4.2), (0, 5, 4.6), 30, (15.6, 3.))

@scene('pedang-tidore/s1')
def _():
    room((.12, .08, .05), (.2, .14, .09))
    B.cyl('perisai', (0, 4.85, 2.4), (0, 4.75, 2.4), 1.2, B.wood('perisai', (.1, .05, .02), (.24, .12, .06), 4.), 48)
    A = mark(); k = ez(st_(.05, .7)); sword((-1.1, 4.55, 1.75), (math.radians(90), math.radians(lerp(-95, -50, k)), 0), .95); aksi(A, 'xf', rot=True)
    A = mark(); sword((1.1, 4.5, 1.75), (math.radians(90), math.radians(lerp(-85, -130, k)), 0), .95); aksi(A, 'xf', rot=True)
    B.area((0, 1.5, 5), (math.radians(-30), 0, 0), 1600, (1, .85, .65), 1.); B.area((2, 1, 2.5), (0, math.radians(70), math.radians(60)), 200, (.8, .85, 1), 1.); B.flat_world((.02, .015, .01), .3)
    fog(.008, (1, .9, .8), 10, (0, 0, 2.5))
    cam((0, -1.5, 2.2), (0, 4.8, 2.4), 32)

@scene('pedang-tidore/s2')
def _():
    sky_(6, 230, 1., 1.6); B.sun(6, 230, 4.5, (1, .7, .45), 1)
    st = B.noisy_mat('batu', (.55, .5, .44), (.75, .7, .62), 4, .8, .3); dk = B.mat('batu_gelap', (.12, .1, .09), .6); gd = B.mat('emas', (1, .72, .3), .3, 1.)
    B.cyl('lantai', (0, 0, -.1), (0, 0, 0), 9, st, 64)
    for i in range(4):
        a = i * math.pi / 2
        for sd in (-1, 1):
            bm = bmesh.new(); v = [bm.verts.new(p) for p in [(0, 0, .005), (math.cos(a) * 6, math.sin(a) * 6, .005), (math.cos(a + sd * .3) * 1.3, math.sin(a + sd * .3) * 1.3, .005)]]
            bm.faces.new(v if sd > 0 else v[::-1]); mesh_from_bm('mata_angin', bm, dk if sd > 0 else gd, False)
    torus('lingkar', (0, 0, .01), 6.6, .05, gd, seg=(96, 6))
    for i, t in enumerate('UTSB'):
        f = bpy.data.curves.new('h', 'FONT'); f.body = t; f.size = .9; f.align_x = 'CENTER'; f.align_y = 'CENTER'
        o = ob('huruf', f, gd); a = math.pi / 2 - i * math.pi / 2; o.location = (math.cos(a) * 7.5, math.sin(a) * 7.5, .02)
    w = (1 - ez(T)) * 2.4
    A = mark(); sword((-.1, 0, .1), (0, 0, math.radians(45) + w), 1.3); aksi(A, 'xf', rot=True)
    A = mark(); sword((.1, 0, .14), (0, 0, math.radians(135) - w), 1.3); aksi(A, 'xf', rot=True)
    terrain(120, 20, lambda x, y: -.12, (.3, .28, .22), (.4, .36, .28))
    cam((0, -11, 9), (0, 0, 0), 34)

@scene('peta-indonesia/s1')
def _():
    sky_(30, 180, .9, 1.2); B.sun(40, 180, 4, (1, .95, .88), 1.5)
    relief_map(94, 142, -11, 7, 30); o = bpy.data.objects['peta']; o.scale.z = .05 + .95 * ez(st_(0, .55)); o.location.z = -.3 * (1 - ez(st_(0, .55)))
    cam((6, -20, 18), (5, 0, 0), 30)

@scene('peta-indonesia/s2')
def _():
    sky_(20, 200, .9, 1.5); B.sun(20, 200, 4, (1, .85, .65), 1.5)
    P, sc = relief_map(124, 140, -9, 4, 16)
    gm = emit_mat('wilayah', (1, .75, .3), 6)
    for lo, la, r in ((128.2, 1, 1.4), (134, -2.5, 3), (129.5, -3.3, 1.2), (132.7, -5.7, .7), (130.6, -.6, .9)):
        A = mark()
        g = ez(st_(.1 + r * .1, .5 + r * .12))
        if g > .03: torus('wilayah', P(lo, la, .35), r * sc * .7 * g, .015, gm, seg=(64, 6))
        aksi(A, 'xf')
    cam((-1, -15, 6), (1, 1, 0), 30)

@scene('peta-indonesia/s3')
def _():
    sky_(6, 80, 1., 1.6); B.sun(6, 80, 4, (1, .7, .45), 1)
    terrain(160, 40, lambda x, y: 0, (.12, .14, .06), (.26, .24, .12))
    for i in range(46):
        x, y = rnd(-9, 9), rnd(2, 16); up = i % 3 == 0 and T > .1 + (i / 46) * .6; person((x, y, 0), rnd(-.4, .4), rnd(1.5, 1.8), pose='raise' if up else 'stand')
        if up:
            B.cyl('tongkat', (x + .3, y, 1.9), (x + .3, y, 2.8), .012, B.mat('kayu', (.4, .3, .2), .6), 4)
            flag(Vector((x + .3, y, 2.55)), .45, .3, (.75, .03, .03), (.92, .9, .86), .05)
    cam((0, -6, 1.6), (0, 8, 2.2), 30)

@scene('sakura/s1')
def _():
    B.flat_world((.08, .3, .42), 2.); B.sun(70, 0, 5, (.7, .95, 1), 3)
    terrain(80, 60, lambda x, y: -6 + math.sin(x * .5) * .3 + math.cos(y * .4) * .3, (.35, .33, .26), (.5, .48, .38))
    rm = B.noisy_mat('karat', (.12, .08, .05), (.3, .2, .12), 8, .8, 1.)
    b0 = mark(); galleon((0, 0, 0), 0, 1., bare=True)
    for o in set(bpy.data.objects) - b0:
        if o.type == 'MESH': o.data.materials.clear(); o.data.materials.append(rm)
    pivot(b0, (0, 0, 0), (math.radians(8), math.radians(-24), math.radians(95)), 2.6).location = (0, 15, -5.4)
    B.cyl('cerobong', (1, 12, -3), (1.6, 12.5, .4), .6, rm, 16); B.cyl('meriam', (-1, 6, -3), (-1.4, 3, -2.6), .2, rm, 12)
    cr = B.noisy_mat('koral', (.6, .25, .3), (.9, .55, .4), 8, .8, .8)
    for i in range(40): displace(sphere('koral', (rnd(-8, 8), rnd(4, 24), -5.6), rnd(.3, .9), cr, (1, 1, .7), 10), .2, .3)
    fm = B.mat('ikan', (.8, .75, .4), .3, .5)
    A = mark()
    for i in range(40): sphere('ikan', (rnd(-5, 5) + 3 * T, rnd(6, 16), rnd(-3, 1) + .3 * math.sin(T * 8 + i)), .1, fm, (2.4, .5, 1), 10)
    aksi(A, 'xf')
    fog(.03, (.3, .65, .8), 80, (0, 10, 0), .6)
    plane('permukaan', (0, 10, 6), (120, 120), water_mat((.1, .3, .4), .1), (math.pi, 0, 0))
    cam((4, -4, -2.5), (0, 14, -3.5), 30)

@scene('sakura/s2')
def _():
    sunset_sea(15, 120, 1., 1.4, .2, (.02, .08, .1), 4, (1, .85, .75))
    terrain(60, 40, lambda x, y: .3 + math.sin(x * .3) * .1 if y < 6 else -1, (.6, .55, .42), (.75, .68, .52))
    tm = B.wood('batang', (.12, .07, .05), (.24, .15, .1), 6.); pk = B.noisy_mat('sakura', (.9, .5, .62), (1, .78, .86), 14, .6, .3)
    tube('batang', [(-1.5, 2, .3), (-1.3, 2, 2), (-1, 2, 3)], .25, tm, 12, .12)
    for i in range(8):
        a = i / 8 * TAU; tube('cabang', [(-1, 2, 2.8), (-1 + math.cos(a) * 1.4, 2 + math.sin(a) * 1.4, 3.6), (-1 + math.cos(a) * 2.6, 2 + math.sin(a) * 2.6, 3.8)], .09, tm, 8, .02)
    for i in range(42):
        a = rnd(0, TAU); r = 2.7 * rnd(0, 1) ** .5
        clump('bunga', (-1 + math.cos(a) * r, 2 + math.sin(a) * r, 3.6 + rnd(0, 1.1) * (1 - r / 3.4)), rnd(.32, .55), pk, .75, .5)
    for i in range(500):
        a = rnd(0, TAU); r = 3.1 * rnd(0, 1) ** .5
        sphere('bunga', (-1 + math.cos(a) * r, 2 + math.sin(a) * r, 3.3 + rnd(0, 1.5) * (1 - r / 3.6)), rnd(.04, .09), pk, seg=6)
    for i in range(220):
        q = (rnd(-4, 3), rnd(-1, 4), rnd(0, 1)); zz = 4.2 - ((q[2] + T * 1.5) % 1.2) / 1.2 * 3.9
        sphere('kelopak', (q[0] + .4 * math.sin(T * 6 + i), q[1], zz), .04, pk, (1, .7, .2), 6)
    palms(3, 5, 4, 2, .3)
    cam((2.5, -4.5, 1.6), (-.6, 2, 2.8), 30)

@scene('toadore/s1')
def _():
    sky_(2, -90, 1., 2.5); B.sun(2, -90, 3.5, (1, .6, .35), 1.)
    sea(amp=.3)
    A = mark(); kora((1.6, 3.6 + 6 * T, .1 + .08 * math.sin(T * 10)), math.radians(80), .9); aksi(A, 'xf')
    blob_island((0, 220, -.5), 70, 15, 9, B.noisy_mat('pulau', (.03, .05, .02), (.08, .1, .05), 3))
    cam((-.6, 1, 3.2), (0, 60, 2.4), 30, dolly=0, orbit=.1)

@scene('toadore/s2')
def _():
    sky_(10, -60, 1., 1.6); B.sun(10, -60, 4, (1, .75, .5), 1.)
    terrain(100, 120, lambda x, y: .02 * y + math.sin(x * .7 + y) * .04, (.62, .54, .4), (.78, .7, .54))
    sea(amp=.12, c=(.02, .08, .1), loc=(0, -38, .05))
    kora((-3.5, -.5, .35), math.radians(15), .7)
    fm = B.mat('jejak', (.45, .38, .28), 1.)
    A = mark()
    for i in range(16):
        t = i / 15; x = -1 + 3 * t + (.18 if i % 2 else -.18); y = -2 + 9 * t
        if T * 1.15 > t: sphere('jejak', (x, y, .02 * y + .01), .1, fm, (1, 1.8, .1), 8)
    aksi(A, 'wipe', d='bt')
    hut((3, 12, .2), -.3); palms(8, 2, 13, 7, .2)
    cam((-1.5, -6, 2.2), (1, 6, 1), 32)

@scene('tobaru/s1')
def _():
    sky_(10, 60, .7, 3); B.sun(10, 60, 3, (1, .8, .6), 2)
    terrain(80, 80, lambda x, y: math.sin(x * .3) * .2 + (abs(x) * .15 if abs(x) > 3 else 0), (.08, .08, .04), (.18, .16, .08))
    sea(size=80, amp=.03, c=(.03, .07, .06), loc=(0, 0, .05)).scale = (.06, 1, 1)
    tm = B.noisy_mat('kulit_kayu', (.08, .06, .04), (.2, .16, .11), 10, .9, .5); lm = B.noisy_mat('daun', (.03, .08, .02), (.1, .2, .05), 6, .6, .3)
    for i in range(60):
        x, y = rnd(-20, 20), rnd(-2, 40)
        if abs(x) < 3.5: continue
        leafy_tree((x, y, 0), rnd(8, 14), rnd(2, 3.5), tm, lm, 6)
    A = mark()
    for i in range(6): person((-2.8 + (i % 2) * .3, 2 + i * 1.4 + 4 * T, .1), math.pi / 2 + .1, rnd(1.4, 1.8), pose='walk')
    aksi(A, 'xf')
    fog(.03, (.9, .9, .85), 90, (0, 10, 0), .5)
    cam((-3.5, -5, 1.8), (-1, 10, 2), 30)

@scene('tobaru/s2')
def _():
    sky_(25, 140, .9, 1.4); B.sun(25, 140, 4.5, (1, .88, .7), 1.5)
    terrain(60, 60, lambda x, y: math.sin(x * .4) * .1, (.25, .22, .15), (.4, .35, .25))
    tm = B.wood('tiang', (.15, .08, .04), (.3, .18, .09), 4.)
    posts = [(-2.6, 2), (-.9, 3), (.9, 3), (2.6, 2)]
    for x, y in posts: B.cyl('tonggak', (x, y, 0), (x, y, 1.6), .2, tm, 14); displace(sphere('batu', (x, y - .4, 0), .4, B.noisy_mat('batu', (.3, .28, .25), (.5, .46, .4), 5), (1, 1, .5), 12), .1, .3)
    sg = lerp(.15, 1.15, ez(st_(.1, .8)))
    chain([(posts[0][0], posts[0][1], 1.3), (-1.75, 2.2, sg), (posts[1][0], posts[1][1], 1.3), (0, 2.8, sg), (posts[2][0], posts[2][1], 1.3), (1.75, 2.2, sg), (posts[3][0], posts[3][1], 1.3)], .14, .04)
    cam((0, -3.8, 1.5), (0, 2.6, .9), 34, (5.5, 4))


# ---------------------------------------------------------------- utama
from bpy_extras.object_utils import world_to_camera_view
import json
NS = 9  # jumlah sampel lintasan aksi


def measure(a):
    """posisi layar (u, v dari kiri-atas), sudut dan ukuran satu lapisan aksi"""
    sc = bpy.context.scene; cam = sc.camera; bpy.context.view_layer.update()
    pts = []; ws = []
    for o in a['objs']:
        if o.type == 'EMPTY': continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c); q = world_to_camera_view(sc, cam, w)
            if q.z > 0: pts.append((q.x, 1 - q.y)); ws.append(w)
    if not pts: return None
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts); y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    roots = [o for o in a['objs'] if o.parent not in a['objs'] and o.type == 'EMPTY'] or ([a['objs'][0]] if len(a['objs']) == 1 else [])
    ang = 0.
    if roots and a.get('rot'):
        M = roots[0].matrix_world; p0 = world_to_camera_view(sc, cam, M @ Vector((0, 0, 0))); p1 = world_to_camera_view(sc, cam, M @ Vector((1, 0, 0)))
        ang = math.atan2(-(p1.y - p0.y) * H, (p1.x - p0.x) * W)
    cw = sum(ws, Vector()) / len(ws); z = (cw - cam.matrix_world.translation).length
    return [sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts), ang, math.hypot((x1 - x0) * W, (y1 - y0) * H), z, [x0, y0, x1, y1]]


def depth_pass(path):
    sc = bpy.context.scene; vs = sc.view_settings; vs.view_transform = 'Standard'; vs.exposure = 0; vs.look = 'None'
    sc.render.resolution_percentage = 50; sc.cycles.samples = 2; sc.cycles.use_denoising = False; sc.render.film_transparent = True
    sc.cycles.max_bounces = 0
    m = bpy.data.materials.new('kedalaman'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    cd = nt.nodes.new('ShaderNodeCameraData'); dv = nt.nodes.new('ShaderNodeMath'); dv.operation = 'DIVIDE'; dv.inputs[0].default_value = CAMF[0]
    mu = nt.nodes.new('ShaderNodeMath'); mu.operation = 'MULTIPLY'; mu.inputs[1].default_value = 1 / 3; mu.use_clamp = True
    em = nt.nodes.new('ShaderNodeEmission'); out = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(cd.outputs['View Z Depth'], dv.inputs[1]); nt.links.new(dv.outputs[0], mu.inputs[0]); nt.links.new(mu.outputs[0], em.inputs['Color']); nt.links.new(em.outputs[0], out.inputs['Surface'])
    bpy.context.view_layer.material_override = m
    for o in bpy.data.objects:
        if o.name.startswith('kabut'): o.hide_render = True
    sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'; sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    bpy.context.view_layer.material_override = None
    from PIL import Image
    im = Image.open(path).convert('RGBA'); bg = Image.new('RGBA', im.size, (0, 0, 0, 255)); bg.alpha_composite(im)
    bg.convert('L').save(path, optimize=True)


def run(key, samples, scale):
    global T
    slug, ch = key.split('/')
    out = os.path.join(ROOT, slug, 'plates'); os.makedirs(out, exist_ok=True)
    tracks = []
    for k in range(NS):
        T = k / (NS - 1); reset(1, .1); S[key]()
        for i, a in enumerate(AKS):
            if len(tracks) <= i: tracks.append([])
            tracks[i].append(measure(a))
    if os.environ.get('NORENDER'): print('ok', key, len(AKS), flush=True); return
    if os.environ.get('TRACKS'):  # hanya perbarui lintasan aksi di manifest yang sudah ada
        jp = os.path.join(out, ch + '.json'); man = json.load(open(jp))
        for e in man['aksi']:
            i = int(e['f'].rsplit('_a', 1)[1].split('.')[0]); ref = tracks[i][-1]
            e['tr'] = [[0, 0, 0, 0, 0] if m is None else [round(m[0] - ref[0], 4), round(m[1] - ref[1], 4), round(m[2] - ref[2], 4), round(m[3] / max(1e-6, ref[3]), 4), 1] for m in tracks[i]]
        json.dump(man, open(jp, 'w')); print('tracks', key, flush=True); return
    from PIL import Image
    T = 1.; sc = reset(samples, scale); S[key]()
    for a in AKS:
        for o in a['objs']: o.hide_render = True
    sc.render.filepath = os.path.join(out, ch + '.jpg'); bpy.ops.render.render(write_still=True)
    man = {'aksi': []}
    for i in range(len(tracks)):
        ref = tracks[i][-1]
        if ref is None: continue
        x0, y0, x1, y1 = ref[5]; mg = .02
        x0, y0, x1, y1 = max(0, x0 - mg), max(0, y0 - mg), min(1, x1 + mg), min(1, y1 + mg)
        if x1 - x0 < .01 or y1 - y0 < .01: continue
        sc = reset(samples, scale); S[key](); b = AKS[i]; keep = set(b['objs']); others = set(o for c in AKS for o in c['objs']) - keep
        for o in bpy.data.objects:
            if o.name.startswith('kabut') or o in others: o.hide_render = True
            elif o not in keep and o.type in ('MESH', 'CURVE', 'FONT'): o.is_holdout = True
        r = sc.render; r.film_transparent = True; r.use_border = True; r.use_crop_to_border = True
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x0, x1, 1 - y1, 1 - y0
        r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGBA'
        fp = os.path.join(out, f'{ch}_a{i}.png'); r.filepath = fp; bpy.ops.render.render(write_still=True)
        im = Image.open(fp); bb = im.getchannel('A').point(lambda v: 255 if v > 8 else 0).getbbox(); os.remove(fp)
        if not bb: continue
        im = im.crop(bb); fw, fh = im.size if False else (r.resolution_x * r.resolution_percentage / 100, r.resolution_y * r.resolution_percentage / 100)
        bx = [x0 + bb[0] / fw, y0 + bb[1] / fh, x0 + bb[2] / fw, y0 + bb[3] / fh]
        im.save(os.path.join(out, f'{ch}_a{i}.webp'), quality=88, method=5)
        tr = [[0, 0, 0, 0, 0] if m is None else [round(m[0] - ref[0], 4), round(m[1] - ref[1], 4), round(m[2] - ref[2], 4), round(m[3] / max(1e-6, ref[3]), 4), 1] for m in tracks[i]]
        man['aksi'].append({'f': f'{ch}_a{i}.webp', 'box': [round(v, 4) for v in bx], 'c': [round(ref[0], 4), round(ref[1], 4)],
                            'mode': b['mode'], 'd': b.get('d', ''), 'z': round(min(1, CAMF[0] / ref[4] / 3), 3), 'tr': tr})
    reset(samples, scale); S[key]()
    for a in AKS:
        for o in a['objs']: o.hide_render = True
    depth_pass(os.path.join(out, ch + '_d.png'))
    json.dump(man, open(os.path.join(out, ch + '.json'), 'w'))
    print('rendered', key, len(man['aksi']), flush=True)


if __name__ == '__main__':
    target = sys.argv[2]; samples = int(sys.argv[3]) if len(sys.argv) > 3 else 32; scale = float(sys.argv[4]) if len(sys.argv) > 4 else 1.
    keys = list(S) if target == 'all' else [k for k in S if k == target or k.startswith(target + '/')]
    for k in keys:
        try: run(k, samples, scale)
        except Exception as e:
            import traceback; traceback.print_exc(); print('GAGAL', k, e, flush=True)
