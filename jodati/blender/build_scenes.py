"""Membangun dan me-render latar realistis untuk cerita Motif Jodati.

Jalankan:  python3 blender/build_scenes.py <nama_adegan> [samples] [skala]
Adegan: island, village, haro, loom
Hasil:   jodati/plates/<nama>.png (+ lapisan tambahan) dan anchors-<nama>.json
         (posisi titik penting di layar, dipakai Three.js untuk menaruh animasi).
"""
import bpy, bmesh, math, json, os, sys, random
from mathutils import Vector, noise
from bpy_extras.object_utils import world_to_camera_view

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'plates')
TEX = os.path.join(HERE, '..', 'img', 'jodati.jpg')
os.makedirs(OUT, exist_ok=True)
W, H = 864, 1536
random.seed(7)


# ---------------------------------------------------------------- dasar
def reset(samples, scale):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.render.resolution_x, sc.render.resolution_y = W, H
    sc.render.resolution_percentage = int(scale * 100)
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    sc.view_settings.view_transform = 'AgX'
    try: sc.view_settings.look = 'AgX - Punchy'
    except Exception: pass
    return sc


def sky(elev_deg, rot_deg, strength=1.0, dust=1.0):
    w = bpy.data.worlds.new('w'); bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree; nt.nodes.clear()
    s = nt.nodes.new('ShaderNodeTexSky')
    s.sky_type = 'MULTIPLE_SCATTERING'
    for k, v in dict(sun_elevation=math.radians(elev_deg), sun_rotation=math.radians(rot_deg),
                     altitude=10.0, air_density=1.0, aerosol_density=dust, dust_density=dust,
                     ozone_density=1.0, sun_intensity=1.0, sun_size=math.radians(1.2)).items():
        if hasattr(s, k):
            try: setattr(s, k, v)
            except Exception: pass
    bg = nt.nodes.new('ShaderNodeBackground'); bg.inputs[1].default_value = strength
    o = nt.nodes.new('ShaderNodeOutputWorld')
    nt.links.new(s.outputs[0], bg.inputs[0]); nt.links.new(bg.outputs[0], o.inputs[0])
    return w


def flat_world(rgb, strength):
    w = bpy.data.worlds.new('w'); bpy.context.scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes['Background']
    bg.inputs[0].default_value = (*rgb, 1); bg.inputs[1].default_value = strength


def sun(elev_deg, rot_deg, energy, color=(1, .78, .55), angle=1.5):
    d = bpy.data.lights.new('sun', 'SUN'); d.energy = energy; d.color = color; d.angle = math.radians(angle)
    o = bpy.data.objects.new('sun', d); bpy.context.collection.objects.link(o)
    o.rotation_euler = (math.radians(90 - elev_deg), 0, math.radians(rot_deg + 90))
    return o


def point(loc, energy, color, radius=.1):
    d = bpy.data.lights.new('pt', 'POINT'); d.energy = energy; d.color = color; d.shadow_soft_size = radius
    o = bpy.data.objects.new('pt', d); bpy.context.collection.objects.link(o); o.location = loc
    return o


def area(loc, rot, energy, color, size):
    d = bpy.data.lights.new('ar', 'AREA'); d.energy = energy; d.color = color; d.size = size
    o = bpy.data.objects.new('ar', d); bpy.context.collection.objects.link(o)
    o.location = loc; o.rotation_euler = rot
    return o


def camera(loc, look, lens=35):
    c = bpy.data.cameras.new('cam'); c.lens = lens; c.sensor_fit = 'VERTICAL'; c.sensor_height = 24
    o = bpy.data.objects.new('cam', c); bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = o
    return o


def mat(name, color, rough=.6, metal=0., emit=None, emit_str=0.):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1)
        b.inputs['Emission Strength'].default_value = emit_str
    return m


def noisy_mat(name, c1, c2, scale=8., rough=.8, bump=.3):
    """Material dengan variasi warna dan tonjolan dari noise (kayu, rumput, batu)."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = 8
    r = nt.nodes.new('ShaderNodeValToRGB')
    r.color_ramp.elements[0].color = (*c1, 1); r.color_ramp.elements[1].color = (*c2, 1)
    nt.links.new(n.outputs['Fac'], r.inputs[0]); nt.links.new(r.outputs[0], b.inputs['Base Color'])
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump
    nt.links.new(n.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs[0], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = rough
    return m


def wood(name='wood', c1=(.16, .08, .04), c2=(.33, .18, .08), scale=3.):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    w = nt.nodes.new('ShaderNodeTexWave'); w.inputs['Scale'].default_value = scale
    w.inputs['Distortion'].default_value = 6; w.inputs['Detail'].default_value = 6
    r = nt.nodes.new('ShaderNodeValToRGB')
    r.color_ramp.elements[0].color = (*c1, 1); r.color_ramp.elements[1].color = (*c2, 1)
    nt.links.new(w.outputs['Fac'], r.inputs[0]); nt.links.new(r.outputs[0], b.inputs['Base Color'])
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .15
    nt.links.new(w.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs[0], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = .55
    return m


def fabric_mat(repeat=(2, 2)):
    m = bpy.data.materials.new('jodati'); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(TEX)
    mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (repeat[0], repeat[1], 1)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nt.links.new(tc.outputs['UV'], mp.inputs[0]); nt.links.new(mp.outputs[0], t.inputs[0])
    nt.links.new(t.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = .5
    if 'Sheen Weight' in b.inputs: b.inputs['Sheen Weight'].default_value = .6
    return m


def obj(name, mesh, material=None):
    o = bpy.data.objects.new(name, mesh); bpy.context.collection.objects.link(o)
    if material: o.data.materials.append(material)
    return o


def box(name, loc, size, material, rot=(0, 0, 0)):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts: v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = obj(name, me, material); o.location = loc; o.rotation_euler = rot
    return o


def cyl(name, p1, p2, r, material, seg=10):
    p1, p2 = Vector(p1), Vector(p2); d = p2 - p1
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=d.length)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = obj(name, me, material); o.location = (p1 + p2) / 2
    o.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
    return o


def heightfield(name, size, res, fn, material, loc=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=res, y_segments=res, size=size / 2)
    for v in bm.verts: v.co.z = fn(v.co.x, v.co.y)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    o = obj(name, me, material); o.location = loc
    return o


def palm(base, height, lean, rot, trunk_m, leaf_m):
    """Pohon kelapa: batang melengkung dan pelepah daun yang menjuntai."""
    pts = []
    for i in range(9):
        t = i / 8
        pts.append(Vector(base) + Vector((math.cos(rot) * lean * t * t, math.sin(rot) * lean * t * t, height * t)))
    for i in range(8):
        cyl('trunk', pts[i], pts[i + 1], .16 - .06 * i / 8, trunk_m, 8)
    top = pts[-1]
    for k in range(11):
        a = k / 11 * math.tau + random.uniform(-.2, .2)
        L = random.uniform(2.2, 3.2)
        bm = bmesh.new(); prev = None
        for j in range(9):
            t = j / 8
            c = top + Vector((math.cos(a) * L * t, math.sin(a) * L * t, .5 * t - 1.9 * t * t))
            wdt = .42 * math.sin(math.pi * min(1, t * 1.15 + .05))
            side = Vector((-math.sin(a), math.cos(a), 0)) * wdt
            v1 = bm.verts.new(c + side + Vector((0, 0, -.15 * wdt))); v2 = bm.verts.new(c - side + Vector((0, 0, -.15 * wdt)))
            vm = bm.verts.new(c)
            if prev:
                bm.faces.new((prev[0], prev[2], vm, v1)); bm.faces.new((prev[2], prev[1], v2, vm))
            prev = (v1, v2, vm)
        me = bpy.data.meshes.new('leaf'); bm.to_mesh(me); bm.free()
        obj('leaf', me, leaf_m)


def anchors(name, cam, points):
    sc = bpy.context.scene; out = {}
    bpy.context.view_layer.update()
    for k, p in points.items():
        v = world_to_camera_view(sc, cam, Vector(p))
        out[k] = [round(v.x, 4), round(1 - v.y, 4)]
    with open(os.path.join(OUT, f'anchors-{name}.json'), 'w') as f: json.dump(out, f, indent=1)


def render(name):
    if os.environ.get('NORENDER'): print('skip', name); return
    bpy.context.scene.render.filepath = os.path.join(OUT, name + '.png')
    bpy.ops.render.render(write_still=True)
    print('rendered', name, flush=True)


def only(objs_visible, all_objs):
    for o in all_objs:
        o.hide_render = o not in objs_visible


# ---------------------------------------------------------------- adegan
def scene_island(samples, scale):
    reset(samples, scale)
    sky(1.2, 196, strength=.35, dust=4)
    sun(1.2, 196, 1.6, (1, .5, .25))
    bpy.context.scene.view_settings.exposure = -.3
    # Laut
    bpy.ops.mesh.primitive_plane_add(size=1)
    sea = bpy.context.active_object
    oc = sea.modifiers.new('ocean', 'OCEAN')
    oc.geometry_mode = 'GENERATE'; oc.size = 6; oc.repeat_x = 6; oc.repeat_y = 6
    oc.spatial_size = 40; oc.resolution = 14; oc.wave_scale = 1.2; oc.choppiness = 1.4; oc.wind_velocity = 9
    sea.location = (0, 30, 0); oc.repeat_x = 10; oc.repeat_y = 10
    m = bpy.data.materials.new('sea'); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (.01, .05, .07, 1)
    b.inputs['Roughness'].default_value = .06
    if 'Transmission Weight' in b.inputs: b.inputs['Transmission Weight'].default_value = .0
    sea.data.materials.append(m)
    # Gunung Kie Matubu
    def kie(x, y):
        r = math.hypot(x, y - 0)
        base = max(0, 1 - r / 30) ** 1.9 * 24 + max(0, 1 - math.hypot(x + 14, y - 4) / 16) ** 1.6 * 5
        n = noise.fractal(Vector((x * .12, y * .12, 0)), 1.0, 2.0, 7) * 2.2
        ridge = abs(noise.noise(Vector((math.atan2(y, x) * 5, r * .12, 1)))) * 3.5 * max(0, 1 - r / 30)
        return base + n * max(0, 1 - r / 30) - ridge - .8
    green = noisy_mat('veg', (.02, .05, .02), (.07, .1, .04), 5, .9, .6)
    heightfield('kie', 80, 260, kie, green, loc=(4, 95, 0))
    # Pulau-pulau jauh (Maitara, Halmahera)
    far = noisy_mat('far', (.05, .07, .09), (.08, .1, .12), 2, .9, .1)
    heightfield('maitara', 40, 90, lambda x, y: max(0, 1 - math.hypot(x, y) / 14) ** 1.5 * 7 - .4, far, loc=(-30, 120, 0))
    heightfield('halma', 160, 120, lambda x, y: max(0, (noise.fractal(Vector((x * .03, 3, 0)), 1, 2, 4) + .6)) * 5 * max(0, 1 - abs(y) / 30) - .5, far, loc=(0, 220, 0))
    # Perahu kecil di depan (siluet kayu)
    w = wood()
    box('hull', (-3.2, 16, .25), (2.6, .55, .35), w, (0, 0, math.radians(8)))
    cam = camera((0, -6, 2.1), (2, 60, 7.5), 30)
    anchors('island', cam, {'peak': (4, 95, 16), 'horizon': (-40, 300, 0), 'sun': (-60, 300, 8), 'boat': (-3.2, 16, .6)})
    render('island')


def rumah(x, y, rot, with_roof=True):
    """Rumah panggung kayu khas pesisir Maluku dengan atap rumbia."""
    w = wood('wall', (.22, .12, .06), (.38, .22, .1), 5)
    post = wood('post', (.12, .07, .03), (.25, .14, .07), 4)
    thatch = noisy_mat('thatch', (.17, .11, .05), (.36, .25, .12), 40, .95, 1.0)
    glow = mat('window', (.9, .6, .3), 1, emit=(1, .5, .2), emit_str=5)
    parts = []
    c, s = math.cos(rot), math.sin(rot)
    P = lambda dx, dy, dz: (x + dx * c - dy * s, y + dx * s + dy * c, dz)
    for dx in (-2.6, 2.6):
        for dy in (-1.8, 1.8):
            parts.append(cyl('tiang', P(dx, dy, 0), P(dx, dy, 1.1), .12, post))
    parts.append(box('lantai', P(0, 0, 1.15), (5.6, 4, .14), post, (0, 0, rot)))
    parts.append(box('dinding', P(0, 0, 2.35), (5.2, 3.6, 2.3), w, (0, 0, rot)))
    door = box('pintu', P(.6, -1.82, 2.05), (1.0, .06, 1.75), glow, (0, 0, rot))
    win1 = box('jendela', P(-1.6, -1.82, 2.5), (.8, .06, .7), glow, (0, 0, rot))
    win2 = box('jendela2', P(2.0, -1.82, 2.5), (.6, .06, .6), glow, (0, 0, rot))
    parts += [win1, win2]
    for i in range(4):
        parts.append(box('tangga', P(.6, -2.3 - i * .25, .95 - i * .27), (1.1, .3, .07), post, (0, 0, rot)))
    roof = []
    for side in (-1, 1):
        bm = bmesh.new()
        vs = [bm.verts.new(P(-3.4, side * 2.6, 3.3)), bm.verts.new(P(3.4, side * 2.6, 3.3)),
              bm.verts.new(P(3.0, 0, 5.6)), bm.verts.new(P(-3.0, 0, 5.6))]
        bm.faces.new(vs)
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=6, use_grid_fill=True)
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=.25)
        me = bpy.data.meshes.new('roof'); bm.to_mesh(me); bm.free()
        roof.append(obj('atap', me, thatch))
    for side in (-1, 1):
        bm = bmesh.new()
        vs = [bm.verts.new(P(side * 3.4, -2.6, 3.3)), bm.verts.new(P(side * 3.4, 2.6, 3.3)), bm.verts.new(P(side * 3.0, 0, 5.6))]
        bm.faces.new(vs)
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=.25)
        me = bpy.data.meshes.new('roof'); bm.to_mesh(me); bm.free()
        roof.append(obj('atap', me, thatch))
    roof.append(box('bubungan', P(0, 0, 5.62), (6.2, .25, .2), post, (0, 0, rot)))
    if not with_roof:
        for r in roof: r.hide_render = True
    return dict(parts=parts, roof=roof, door=door, door_pt=P(.6, -2.8, 0), roof_pt=P(0, 0, 4.3),
                left=P(-3.4, -2.6, 3.3), right=P(3.4, -2.6, 3.3), top=P(0, 0, 5.6), base_l=P(-4, -3.5, 0), base_r=P(4, -3.5, 0))


def village_ground():
    grass = noisy_mat('ground', (.05, .05, .02), (.14, .11, .05), 3, .95, .4)
    heightfield('tanah', 160, 120, lambda x, y: noise.fractal(Vector((x * .05, y * .05, 0)), 1, 2, 4) * .35 + max(0, y - 40) * .02, grass)
    trunk = wood('trunk', (.12, .09, .06), (.22, .17, .12), 9)
    leaf = noisy_mat('leaf', (.03, .06, .02), (.09, .14, .04), 6, .7, .2)
    for (px, py, h, l, r) in [(-9, 14, 9, 2.0, .3), (10, 18, 10, 2.6, 2.6), (-14, 26, 11, 1.5, .1), (16, 30, 8, 1.2, 3),
                              (-4, 40, 12, 1, 1.4), (7, 46, 10, 1.6, 2), (-22, 40, 9, 1, .5), (24, 42, 11, 2, 2.8)]:
        palm((px, py, 0), h, l, r, trunk, leaf)
    # bukit Kie Matubu di kejauhan
    far = noisy_mat('far', (.06, .07, .08), (.09, .1, .11), 2, .9, .1)
    heightfield('kie', 200, 140, lambda x, y: max(0, 1 - math.hypot(x, y) / 70) ** 1.4 * 40 - 1, far, loc=(0, 150, 0))


def scene_village(samples, scale):
    """Desa saat senja: dipakai untuk adegan Keharmonisan dan Mona."""
    reset(samples, scale)
    sky(2, 150, strength=.4, dust=4)
    sun(2, 150, 1.4, (1, .5, .25))
    bpy.context.scene.view_settings.exposure = -.4
    village_ground()
    h = rumah(2, 14, math.radians(-6))
    point((2.6, 13.5, 2.3), 60, (1, .5, .2), .5)  # cahaya hangat dari dalam
    cam = camera((-1.5, -9, 1.7), (1.5, 14, 3.2), 30)
    anchors('village', cam, {'door': h['door_pt'], 'ground_l': (-3, 4, 0), 'ground_r': (5, 4, 0),
                             'ground_mid': (0.5, 6, 0), 'step': (2.4, 11.2, 0),
                             'door_head': tuple(h['door_pt'][:2]) + (1.7,), 'mid_head': (0.5, 6, 1.7),
                             'far_l': (-6, 2, 0), 'far_l_head': (-6, 2, 1.7)})
    render('village')


def scene_haro(samples, scale):
    """Rumah tanpa atap (latar) + atap terpisah (lapisan) untuk adegan gotong royong."""
    reset(samples, scale)
    sky(3, 200, strength=.4, dust=4)
    sun(3, 200, 1.5, (1, .55, .3))
    bpy.context.scene.view_settings.exposure = -.4
    village_ground()
    h = rumah(0, 12, math.radians(0))
    cam = camera((0, -7, 2.0), (0, 12, 3.6), 30)
    anchors('haro', cam, {'roof_c': h['roof_pt'], 'roof_l': h['left'], 'roof_r': h['right'], 'roof_top': h['top'],
                          'base_l': h['base_l'], 'base_r': h['base_r'], 'ground': (0, 8.5, 0), 'ground_head': (0, 8.5, 1.7)})
    alls = list(bpy.context.scene.objects)
    for r in h['roof']: r.hide_render = True
    render('haro')
    # lapisan atap sendiri dengan latar transparan
    for o in alls:
        if o.type == 'MESH': o.hide_render = o not in h['roof']
        if o.type == 'MESH' and o in h['roof']: o.hide_render = False
    for o in alls:
        if o.type == 'MESH' and o not in h['roof']:
            o.hide_render = False; o.is_holdout = True
    bpy.context.scene.render.film_transparent = True
    for o in alls:
        if o.type == 'MESH' and o not in h['roof'] and o.name.startswith(('tanah', 'kie', 'trunk', 'leaf')):
            o.hide_render = True
    render('haro-roof')


def scene_loom(samples, scale):
    """Ruang menenun yang remang dengan cahaya jendela dan alat tenun kayu."""
    reset(samples, scale)
    flat_world((.02, .015, .01), .2)
    sc = bpy.context.scene
    w = wood('dark', (.08, .045, .02), (.2, .11, .05), 2.5)
    floor = wood('floor', (.1, .06, .03), (.22, .13, .06), 1.2)
    box('lantai', (0, 0, -.05), (12, 12, .1), floor)
    box('dinding', (0, 3.2, 2), (12, .2, 4.2), noisy_mat('plaster', (.18, .13, .09), (.28, .21, .14), 6, .9, .3))
    pl2 = noisy_mat('plaster2', (.15, .11, .08), (.25, .19, .13), 6, .9, .3)
    box('dk1', (-3.2, -3.25, 2), (.2, 7.5, 4.2), pl2); box('dk2', (-3.2, 3.0, 2), (.2, 3.6, 4.2), pl2)
    box('dk3', (-3.2, 1.2, .75), (.2, 1.4, 1.5), pl2); box('dk4', (-3.2, 1.2, 3.55), (.2, 1.4, 1.3), pl2)
    # jendela dengan cahaya matahari dari kiri belakang
    box('kusen', (-3.05, 1.2, 1.55), (.3, 1.5, .1), w)
    sunobj = sun(28, 70, 9, (1, .75, .45), .6)
    sunobj.rotation_euler = (math.radians(58), 0, math.radians(-100))
    # kabut tipis supaya berkas cahaya terlihat
    vol = bpy.data.materials.new('haze'); vol.use_nodes = True
    nt = vol.node_tree; nt.nodes.remove(nt.nodes['Principled BSDF'])
    sv = nt.nodes.new('ShaderNodeVolumePrincipled') if hasattr(bpy.types, 'ShaderNodeVolumePrincipled') else None
    if sv:
        sv.inputs['Density'].default_value = .035
        sv.inputs['Color'].default_value = (1, .9, .8, 1)
        nt.links.new(sv.outputs[0], nt.nodes['Material Output'].inputs['Volume'])
    hz = box('kabut', (0, 0, 2), (6.2, 6.2, 4), vol)
    # Alat tenun gedogan / ATBM sederhana
    X0, X1 = -1.1, 1.1
    for x in (X0 - .15, X1 + .15):
        cyl('kaki', (x, .6, 0), (x, .6, 1.9), .06, w)
        cyl('kaki2', (x, -.9, 0), (x, -.9, 1.0), .06, w)
        cyl('samping', (x, -.9, 1.0), (x, .6, 1.0), .05, w)
    cyl('balok_atas', (X0 - .3, .6, 1.85), (X1 + .3, .6, 1.85), .06, w)
    cyl('dada', (X0 - .3, -.85, .98), (X1 + .3, -.85, .98), .07, w)
    cyl('sisir', (X0 - .2, -.25, 1.15), (X1 + .2, -.25, 1.15), .03, w)
    cyl('sisir2', (X0 - .2, -.25, .85), (X1 + .2, -.25, .85), .03, w)
    thread = mat('benang', (.78, .62, .28), .45)
    blk = mat('benang_hitam', (.03, .03, .03), .5)
    n = 70
    for i in range(n):
        x = X0 + (X1 - X0) * i / (n - 1)
        cyl('lungsi', (x, .6, 1.85), (x, -.25, 1.0 + (.06 if i % 2 else -.06)), .006, blk if i % 3 else thread, 4)
    # kain yang sudah ditenun (dari dada ke sisir)
    bm = bmesh.new()
    vs = [bm.verts.new((X0, -.85, 1.0)), bm.verts.new((X1, -.85, 1.0)), bm.verts.new((X1, -.3, 1.0)), bm.verts.new((X0, -.3, 1.0))]
    f = bm.faces.new(vs)
    uv = bm.loops.layers.uv.new()
    for l, c in zip(f.loops, [(0, 0), (1, 0), (1, .25), (0, .25)]): l[uv].uv = c
    me = bpy.data.meshes.new('kain'); bm.to_mesh(me); bm.free()
    obj('kain', me, fabric_mat((1.5, 1.5)))
    # gulungan benang dan keranjang di lantai
    for i, (x, y, c) in enumerate([(1.7, -.6, (.75, .58, .2)), (1.95, -.35, (.04, .04, .04)), (1.85, -.85, (.75, .58, .2))]):
        cyl('gulungan', (x, y, 0), (x, y, .22), .12, mat(f'g{i}', c, .7), 16)
    # bangku penenun
    box('bangku', (0, -1.55, .42), (1.4, .45, .08), w)
    for dx in (-.6, .6):
        cyl('kaki_b', (dx, -1.55, 0), (dx, -1.55, .4), .04, w)
    point((1.5, -2.5, 2.2), 60, (1, .7, .4), .8)
    area((0, -2.5, 3.2), (math.radians(30), 0, 0), 40, (1, .85, .7), 2)
    bpy.context.scene.view_settings.exposure = .7
    cam = camera((.9, -3.2, 2.1), (0, -.1, .9), 30)
    anchors('loom', cam, {'cloth_l': (X0, -.3, 1.0), 'cloth_r': (X1, -.3, 1.0), 'cloth_bl': (X0, -.85, 1.0),
                          'cloth_br': (X1, -.85, 1.0), 'reed_l': (X0, -.25, 1.15), 'reed_r': (X1, -.25, 1.15),
                          'seat': (0, -1.55, .46), 'seat_head': (0, -1.55, 1.25), 'window': (-3.05, 1.2, 2.3)})
    render('loom')


if __name__ == '__main__':
    name = sys.argv[1]
    samples = int(sys.argv[2]) if len(sys.argv) > 2 else 48
    scale = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
    {'island': scene_island, 'village': scene_village, 'haro': scene_haro, 'loom': scene_loom}[name](samples, scale)
