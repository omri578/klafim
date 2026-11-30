import bpy, bmesh, math, json, os, sys
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

OUT = r"c:\Users\USER\Desktop\football-math-game\assets"
ONLY = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def want(k): return not ONLY or k in ONLY

scene = bpy.context.scene
for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try:
        scene.render.engine = eng; break
    except Exception: pass
try: scene.eevee.taa_render_samples = 64
except Exception: pass
try: scene.view_settings.view_transform = "Standard"
except Exception: pass
scene.view_settings.look = "None"

def reset():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    for c in (bpy.data.meshes, bpy.data.lights, bpy.data.cameras, bpy.data.curves):
        for d in list(c):
            if d.users == 0: c.remove(d)

def mat(name, color, rough=0.5, metal=0.0, emit=None, es=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    try: m.use_nodes = True
    except Exception: pass
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = es
    if coat:
        b.inputs["Coat Weight"].default_value = coat
    return m

def setmat(o, m):
    o.data.materials.clear(); o.data.materials.append(m)

def smooth(o):
    for p in o.data.polygons: p.use_smooth = True

def subsurf(o, lvl=2):
    md = o.modifiers.new("ss", "SUBSURF"); md.levels = lvl; md.render_levels = lvl

def look_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()

def camera(loc, target, lens=50):
    bpy.ops.object.camera_add(location=loc)
    c = bpy.context.object; c.data.lens = lens; look_at(c, target); scene.camera = c
    return c

def area(loc, target, energy, size=3, color=(1, 1, 1)):
    bpy.ops.object.light_add(type="AREA", location=loc)
    l = bpy.context.object; l.data.energy = energy; l.data.size = size; l.data.color = color
    look_at(l, target); return l

def world(color, strength=1.0):
    w = bpy.data.worlds.get("W") or bpy.data.worlds.new("W")
    scene.world = w
    try: w.use_nodes = True
    except Exception: pass
    bg = w.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (*color, 1); bg.inputs[1].default_value = strength

def studio():
    world((0.35, 0.38, 0.45), 0.8)
    area((-3, -4, 5), (0, 0, 1), 900, 4)
    area((4, -3, 3), (0, 0, 1), 350, 4, (0.8, 0.9, 1))
    area((0, 5, 4), (0, 0, 1), 700, 3, (1, 0.95, 0.85))

def render(path, w, h, transparent=True):
    scene.render.resolution_x = w; scene.render.resolution_y = h
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = transparent
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    scene.render.filepath = os.path.join(OUT, path)
    bpy.ops.render.render(write_still=True)

# ---------------------------------------------------------------- BALL
def build_ball():
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=1)
    ball = bpy.context.object; ball.name = "Ball"
    white = mat("BallWhite", (0.95, 0.95, 0.95), 0.35, coat=0.6)
    black = mat("BallBlack", (0.02, 0.03, 0.06), 0.35, coat=0.6)
    ball.data.materials.append(white); ball.data.materials.append(black)
    bpy.ops.object.shade_smooth()
    phi = (1 + 5 ** 0.5) / 2
    dirs = []
    for a in (-1, 1):
        for b in (-1, 1):
            dirs += [Vector((0, a, b * phi)), Vector((a, b * phi, 0)), Vector((b * phi, 0, a))]
    dirs = [d.normalized() for d in dirs]
    m = bpy.data.materials.new("BallPat")
    try: m.use_nodes = True
    except Exception: pass
    N = m.node_tree.nodes; L = m.node_tree.links; bs = N["Principled BSDF"]
    bs.inputs["Roughness"].default_value = 0.35; bs.inputs["Coat Weight"].default_value = 0.6
    tc = N.new("ShaderNodeTexCoord"); nrm = N.new("ShaderNodeVectorMath"); nrm.operation = "NORMALIZE"
    L.new(tc.outputs["Object"], nrm.inputs[0]); prev = None
    for d in dirs:
        dt = N.new("ShaderNodeVectorMath"); dt.operation = "DOT_PRODUCT"; dt.inputs[1].default_value = d
        L.new(nrm.outputs[0], dt.inputs[0])
        if prev is None: prev = dt.outputs["Value"]
        else:
            mx = N.new("ShaderNodeMath"); mx.operation = "MAXIMUM"
            L.new(prev, mx.inputs[0]); L.new(dt.outputs["Value"], mx.inputs[1]); prev = mx.outputs[0]
    gt = N.new("ShaderNodeMapRange"); gt.inputs[1].default_value = 0.911; gt.inputs[2].default_value = 0.916
    L.new(prev, gt.inputs[0])
    seam = N.new("ShaderNodeMapRange"); seam.inputs[1].default_value = 0.80; seam.inputs[2].default_value = 0.81
    L.new(prev, seam.inputs[0])
    mix = N.new("ShaderNodeMix"); mix.data_type = "RGBA"
    mix.inputs[6].default_value = (0.96, 0.96, 0.96, 1); mix.inputs[7].default_value = (0.02, 0.025, 0.05, 1)
    L.new(gt.outputs[0], mix.inputs[0]); L.new(mix.outputs[2], bs.inputs["Base Color"])
    ball.data.materials.clear(); ball.data.materials.append(m)
    ball.rotation_euler = (0.4, 0.2, 0.3)
    return ball

if want("ball"):
    reset(); studio()
    build_ball()
    camera((0, -6, 1.2), (0, 0, 0), 82)
    render("ball.png", 512, 512)

# ---------------------------------------------------------------- TROPHY
def lathe(name, prof, m, steps=72):
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    vs = [bm.verts.new((r, 0, z)) for r, z in prof]
    es = [bm.edges.new((vs[i], vs[i + 1])) for i in range(len(vs) - 1)]
    bmesh.ops.spin(bm, geom=vs + es, cent=(0, 0, 0), axis=(0, 0, 1), angle=2 * math.pi, steps=steps, use_merge=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); scene.collection.objects.link(o)
    setmat(o, m); smooth(o); return o

if want("trophy"):
    reset(); studio()
    gold = mat("Gold", (1.0, 0.72, 0.2), 0.18, 1.0)
    marble = mat("Marble", (0.03, 0.03, 0.05), 0.25, coat=1)
    lathe("Base", [(0, 0), (0.95, 0), (0.95, 0.55), (0.75, 0.6), (0, 0.6)], marble)
    lathe("Band", [(0, 0.25), (0.97, 0.25), (0.97, 0.38), (0, 0.38)], gold)
    cup = lathe("Cup", [(0, 0.6), (0.6, 0.6), (0.55, 0.75), (0.28, 0.85), (0.16, 1.1), (0.14, 1.5),
                        (0.3, 1.62), (0.2, 1.75), (0.35, 1.85), (0.75, 2.05), (0.98, 2.55), (1.05, 3.1),
                        (1.12, 3.2), (1.0, 3.22), (0.92, 3.1), (0, 2.6)], gold)
    for s in (-1, 1):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.42, minor_radius=0.075, location=(s * 1.0, 0, 2.6),
                                         rotation=(math.pi / 2, 0, 0))
        t = bpy.context.object; setmat(t, gold); smooth(t)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.16, location=(0, 0, 3.3))
    # star-like gem on front
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.22, location=(0, -0.95, 2.55))
    gem = bpy.context.object; gem.scale = (1, 0.4, 1)
    setmat(gem, mat("Gem", (0.1, 0.5, 1.0), 0.05, emit=(0.1, 0.5, 1), es=2))
    camera((0, -9, 2.6), (0, 0, 1.65), 50)
    area((0, -5, 1.5), (0, 0, 1.8), 300, 6, (1, 0.9, 0.7))
    render("trophy.png", 512, 640)

# ---------------------------------------------------------------- PLAYER
def build_player(arms_out=0.15, keeper=False):
    M = {k: mat(k, c, r) for k, c, r in [
        ("Kit", (0.8, 0.05, 0.05), 0.45), ("Shorts", (1, 1, 1), 0.5), ("Socks", (0.8, 0.05, 0.05), 0.6),
        ("Skin", (0.85, 0.6, 0.45), 0.55), ("Hair", (0.08, 0.05, 0.03), 0.7), ("Boot", (0.05, 0.05, 0.05), 0.3),
        ("Eye", (0.01, 0.01, 0.01), 0.2), ("Num", (1, 1, 1), 0.4), ("Glove", (0.95, 0.95, 0.2), 0.5)]}
    def prim(kind, m, loc, scale=(1, 1, 1), rot=(0, 0, 0), ss=0, **kw):
        getattr(bpy.ops.mesh, "primitive_" + kind + "_add")(location=loc, rotation=rot, **kw)
        o = bpy.context.object; o.scale = scale; setmat(o, M[m]); smooth(o)
        if ss: subsurf(o, ss)
        return o
    for s in (-1, 1):
        prim("cylinder", "Skin", (s * 0.14, 0, 0.5), radius=0.1, depth=0.55, vertices=24)
        prim("cylinder", "Socks", (s * 0.14, 0, 0.27), radius=0.112, depth=0.38, vertices=24)
        prim("uv_sphere", "Boot", (s * 0.14, -0.06, 0.07), (0.13, 0.24, 0.085), radius=1)
        # arms
        ax = s * (0.4 + 0.2 * math.sin(arms_out))
        prim("cylinder", "Skin", (ax, 0, 1.15 + 0.15 * math.sin(arms_out)), rot=(0, s * arms_out, 0), radius=0.075, depth=0.5, vertices=20)
        prim("uv_sphere", "Kit", (s * 0.36, 0, 1.42), (0.13, 0.13, 0.13), radius=1)
        hx = s * (0.4 + 0.45 * math.sin(arms_out)); hz = 0.88 + 0.45 * (1 - math.cos(arms_out))
        prim("uv_sphere", "Glove" if keeper else "Skin", (hx, 0, hz), (1, 1, 1), radius=0.13 if keeper else 0.085)
    prim("cylinder", "Shorts", (0, 0, 0.83), (1, 0.72, 1), radius=0.29, depth=0.26, vertices=32)
    tor = prim("cube", "Kit", (0, 0, 1.24), (0.31, 0.19, 0.31), size=2)
    bv = tor.modifiers.new("b", "BEVEL"); bv.width = 0.12; bv.segments = 6
    prim("cylinder", "Skin", (0, 0, 1.6), radius=0.08, depth=0.15)
    prim("uv_sphere", "Skin", (0, 0, 1.92), radius=0.32, segments=48, ring_count=24)
    prim("uv_sphere", "Hair", (0, 0.06, 1.99), (1.0, 0.98, 0.86), radius=0.33, segments=48, ring_count=24)
    for s in (-1, 1):
        prim("uv_sphere", "Eye", (s * 0.11, -0.295, 1.9), (0.045, 0.03, 0.06), radius=1)
        prim("uv_sphere", "Skin", (s * 0.32, 0, 1.9), (0.06, 0.06, 0.08), radius=1)
    cu = bpy.data.curves.new("NumTxt", "FONT"); cu.body = "10"; cu.align_x = "CENTER"; cu.size = 0.3; cu.extrude = 0.01
    t = bpy.data.objects.new("Num", cu); scene.collection.objects.link(t)
    t.location = (0, -0.33, 1.13); t.rotation_euler = (math.pi / 2, 0, 0); cu.materials.append(M["Num"])
    return M, cu

PLAYERS = [  # kit, shorts, socks, skin, hair, number
    ((0.85, 0.05, 0.08), (1, 1, 1), (0.85, 0.05, 0.08), (0.95, 0.72, 0.58), (0.35, 0.2, 0.08), "9"),
    ((0.05, 0.25, 0.9), (1, 1, 1), (0.05, 0.25, 0.9), (0.55, 0.36, 0.24), (0.03, 0.02, 0.02), "10"),
    ((1.0, 0.82, 0.05), (0.05, 0.25, 0.7), (1.0, 0.82, 0.05), (0.85, 0.6, 0.45), (0.05, 0.03, 0.02), "7"),
    ((0.05, 0.65, 0.25), (1, 1, 1), (0.05, 0.65, 0.25), (0.3, 0.18, 0.12), (0.02, 0.02, 0.02), "11"),
    ((0.95, 0.95, 0.95), (0.05, 0.05, 0.1), (0.95, 0.95, 0.95), (0.95, 0.75, 0.62), (0.9, 0.7, 0.25), "8"),
    ((0.03, 0.03, 0.05), (0.03, 0.03, 0.05), (1.0, 0.5, 0.0), (0.72, 0.5, 0.35), (0.03, 0.02, 0.02), "5"),
    ((1.0, 0.45, 0.02), (0.05, 0.05, 0.1), (1.0, 0.45, 0.02), (0.9, 0.66, 0.5), (0.5, 0.15, 0.05), "6"),
    ((0.45, 0.1, 0.75), (1, 1, 1), (0.45, 0.1, 0.75), (0.45, 0.28, 0.18), (0.03, 0.02, 0.02), "4"),
    ((0.35, 0.75, 1.0), (1, 1, 1), (0.35, 0.75, 1.0), (0.95, 0.75, 0.6), (0.2, 0.12, 0.06), "3"),
    ((0.9, 0.1, 0.5), (0.05, 0.05, 0.1), (0.9, 0.1, 0.5), (0.6, 0.4, 0.28), (0.03, 0.02, 0.02), "2"),
    ((0.05, 0.1, 0.35), (1, 1, 1), (1, 1, 1), (0.85, 0.62, 0.48), (0.6, 0.35, 0.12), "14"),
    ((0.0, 0.6, 0.6), (0.05, 0.05, 0.1), (0.0, 0.6, 0.6), (0.4, 0.25, 0.16), (0.02, 0.02, 0.02), "17"),
    ((1.0, 1.0, 1.0), (0.85, 0.05, 0.08), (0.85, 0.05, 0.08), (0.55, 0.36, 0.24), (0.03, 0.02, 0.02), "21"),
    ((0.95, 0.85, 0.1), (0.05, 0.05, 0.08), (0.05, 0.05, 0.08), (0.95, 0.75, 0.62), (0.85, 0.55, 0.2), "19"),
    ((0.1, 0.1, 0.12), (0.1, 0.1, 0.12), (0.2, 1.0, 0.4), (0.85, 0.6, 0.45), (0.15, 0.08, 0.04), "23"),
    ((0.75, 0.0, 0.15), (0.75, 0.0, 0.15), (1, 1, 1), (0.3, 0.18, 0.12), (0.02, 0.02, 0.02), "15"),
    ((0.0, 0.35, 0.2), (0.95, 0.95, 0.95), (0.0, 0.35, 0.2), (0.9, 0.66, 0.5), (0.03, 0.02, 0.02), "16"),
    ((1.0, 0.35, 0.55), (1, 1, 1), (1.0, 0.35, 0.55), (0.95, 0.72, 0.58), (0.9, 0.75, 0.35), "13"),
    ((0.2, 0.2, 0.75), (0.2, 0.2, 0.75), (1.0, 0.82, 0.05), (0.72, 0.5, 0.35), (0.03, 0.02, 0.02), "18"),
    ((0.55, 0.85, 0.1), (0.05, 0.05, 0.1), (0.55, 0.85, 0.1), (0.6, 0.4, 0.28), (0.05, 0.03, 0.02), "20"),
    ((0.95, 0.55, 0.1), (1, 1, 1), (1, 1, 1), (0.95, 0.75, 0.6), (0.45, 0.12, 0.05), "22"),
    ((0.6, 0.05, 0.6), (0.05, 0.05, 0.1), (0.05, 0.05, 0.1), (0.85, 0.62, 0.48), (0.03, 0.02, 0.02), "24"),
    ((0.15, 0.55, 0.95), (0.05, 0.1, 0.35), (0.05, 0.1, 0.35), (0.4, 0.25, 0.16), (0.02, 0.02, 0.02), "99"),
    ((1.0, 0.75, 0.2), (1.0, 0.75, 0.2), (1.0, 0.75, 0.2), (0.85, 0.6, 0.45), (0.1, 0.06, 0.03), "77"),
]

def setcol(m, c): m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*c, 1)

if want("players"):
    reset(); studio()
    M, cu = build_player()
    camera((1.6, -5.2, 1.6), (0, 0, 1.05), 50)
    for i, (kit, sh, so, sk, ha, n) in enumerate(PLAYERS):
        setcol(M["Kit"], kit); setcol(M["Shorts"], sh); setcol(M["Socks"], so)
        setcol(M["Skin"], sk); setcol(M["Hair"], ha); cu.body = n
        setcol(M["Num"], (0.05, 0.05, 0.1) if sum(kit) > 2.2 or kit[0] > 0.9 and kit[1] > 0.7 else (1, 1, 1))
        render("player_%02d.png" % i, 480, 640)

if want("keeper"):
    reset(); studio()
    M, cu = build_player(arms_out=1.2, keeper=True)
    setcol(M["Kit"], (0.1, 0.1, 0.12)); setcol(M["Shorts"], (0.1, 0.1, 0.12)); setcol(M["Socks"], (0.1, 0.1, 0.12))
    setcol(M["Skin"], (0.85, 0.62, 0.48)); setcol(M["Hair"], (0.05, 0.03, 0.02)); setcol(M["Glove"], (0.75, 1.0, 0.1))
    setcol(M["Num"], (0.75, 1.0, 0.1)); cu.body = "1"
    camera((0, -6, 1.1), (0, 0, 1.05), 45)
    render("keeper.png", 600, 560)

# ---------------------------------------------------------------- STADIUM
def quadmesh(name, corners, m, nu=1, nv=1):
    c00, c10, c01, c11 = [Vector(c) for c in corners]
    vs = []
    for j in range(nv + 1):
        for i in range(nu + 1):
            u, v = i / nu, j / nv
            vs.append(c00.lerp(c10, u).lerp(c01.lerp(c11, u), v))
    fs = [(j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i)
          for j in range(nv) for i in range(nu)]
    me = bpy.data.meshes.new(name); me.from_pydata(vs, [], fs); me.update()
    o = bpy.data.objects.new(name, me); scene.collection.objects.link(o); setmat(o, m); return o

def box(name, loc, size, m):
    bpy.ops.mesh.primitive_cube_add(location=loc, size=1)
    o = bpy.context.object; o.name = name; o.scale = size; setmat(o, m); return o

def pitch_mat():
    m = bpy.data.materials.new("Pitch")
    try: m.use_nodes = True
    except Exception: pass
    nt = m.node_tree; N = nt.nodes; L = nt.links
    b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.85
    geo = N.new("ShaderNodeNewGeometry"); sep = N.new("ShaderNodeSeparateXYZ")
    d = N.new("ShaderNodeMath"); d.operation = "DIVIDE"; d.inputs[1].default_value = 5.5
    f = N.new("ShaderNodeMath"); f.operation = "FLOOR"
    mo = N.new("ShaderNodeMath"); mo.operation = "FLOORED_MODULO"; mo.inputs[1].default_value = 2
    mix = N.new("ShaderNodeMix"); mix.data_type = "RGBA"
    mix.inputs[6].default_value = (0.06, 0.32, 0.06, 1); mix.inputs[7].default_value = (0.1, 0.45, 0.09, 1)
    noi = N.new("ShaderNodeTexNoise"); noi.inputs["Scale"].default_value = 60
    mix2 = N.new("ShaderNodeMix"); mix2.data_type = "RGBA"; mix2.blend_type = "MULTIPLY"; mix2.inputs[0].default_value = 0.25
    L.new(geo.outputs["Position"], sep.inputs[0]); L.new(sep.outputs[1], d.inputs[0])
    L.new(d.outputs[0], f.inputs[0]); L.new(f.outputs[0], mo.inputs[0]); L.new(mo.outputs[0], mix.inputs[0])
    L.new(mix.outputs[2], mix2.inputs[6]); L.new(noi.outputs["Color"], mix2.inputs[7])
    L.new(mix2.outputs[2], b.inputs["Base Color"])
    return m

def crowd_mat():
    m = bpy.data.materials.new("Crowd")
    try: m.use_nodes = True
    except Exception: pass
    nt = m.node_tree; N = nt.nodes; L = nt.links
    b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.9
    tc = N.new("ShaderNodeTexCoord")
    v = N.new("ShaderNodeTexVoronoi"); v.inputs["Scale"].default_value = 1.8
    L.new(tc.outputs["Object"], v.inputs["Vector"])
    hsv = N.new("ShaderNodeHueSaturation"); hsv.inputs["Value"].default_value = 0.22; hsv.inputs["Saturation"].default_value = 1.0
    L.new(v.outputs["Color"], hsv.inputs["Color"]); L.new(hsv.outputs[0], b.inputs["Base Color"])
    return m

def ads_mat():
    m = bpy.data.materials.new("Ads")
    try: m.use_nodes = True
    except Exception: pass
    nt = m.node_tree; N = nt.nodes; L = nt.links
    b = N["Principled BSDF"]
    geo = N.new("ShaderNodeNewGeometry"); sep = N.new("ShaderNodeSeparateXYZ")
    mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = 0.05
    fr = N.new("ShaderNodeMath"); fr.operation = "FRACT"
    ramp = N.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.0, 0.55, 1.0, 1); ramp.color_ramp.elements[1].color = (0.6, 0.1, 1.0, 1)
    e = ramp.color_ramp.elements.new(0.5); e.color = (0.0, 1.0, 0.7, 1)
    L.new(geo.outputs["Position"], sep.inputs[0]); L.new(sep.outputs[0], mul.inputs[0])
    L.new(mul.outputs[0], fr.inputs[0]); L.new(fr.outputs[0], ramp.inputs[0])
    L.new(ramp.outputs[0], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 1.1
    b.inputs["Base Color"].default_value = (0, 0, 0, 1)
    return m

if want("stadium"):
    reset()
    world((0.015, 0.03, 0.09), 1.0)
    quadmesh("Pitch", [(-90, -60, 0), (90, -60, 0), (-90, 8, 0), (90, 8, 0)], pitch_mat())
    track = mat("Track", (0.08, 0.2, 0.08), 0.9)
    quadmesh("Apron", [(-90, 8, 0), (90, 8, 0), (-90, 12, 0), (90, 12, 0)], track)
    white = mat("Line", (0.95, 0.95, 0.95), 0.6)
    W = 0.12; z = 0.005
    def line(x0, y0, x1, y1):
        if x0 == x1: box("L", (x0, (y0 + y1) / 2, z), (W, abs(y1 - y0) + W, 0.01), white)
        else: box("L", ((x0 + x1) / 2, y0, z), (abs(x1 - x0) + W, W, 0.01), white)
    line(-45, 0, 45, 0)
    for hw, dp in ((20.16, 16.5), (9.16, 5.5)):
        line(-hw, 0, -hw, -dp); line(hw, 0, hw, -dp); line(-hw, -dp, hw, -dp)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.15, depth=0.01, location=(0, -11, z)); setmat(bpy.context.object, white)
    # penalty arc
    for k in range(40):
        a = math.radians(-53 + 106 * k / 39); x = 9.15 * math.sin(a); y = -11 - 9.15 * math.cos(a)
        if y < -16.5:
            bpy.ops.mesh.primitive_cylinder_add(radius=W / 1.6, depth=0.01, location=(x, y, z)); setmat(bpy.context.object, white)
    # goal
    post = mat("Post", (1, 1, 1), 0.25, coat=0.5)
    for s in (-1, 1):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.065, depth=2.44 + 0.065, location=(s * 3.66, 0, 1.22)); setmat(bpy.context.object, post)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.03, depth=2.0, location=(s * 3.66, 2.0, 1.0)); setmat(bpy.context.object, post)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.065, depth=7.32 + 0.13, location=(0, 0, 2.44), rotation=(0, math.pi / 2, 0)); setmat(bpy.context.object, post)
    net = mat("Net", (0.9, 0.9, 0.92), 0.7)
    nets = [
        quadmesh("NetBack", [(-3.66, 2, 0), (3.66, 2, 0), (-3.66, 2, 2.0), (3.66, 2, 2.0)], net, 60, 17),
        quadmesh("NetTop", [(-3.66, 0, 2.44), (3.66, 0, 2.44), (-3.66, 2, 2.0), (3.66, 2, 2.0)], net, 60, 17),
        quadmesh("NetL", [(-3.66, 0, 0), (-3.66, 2, 0), (-3.66, 0, 2.44), (-3.66, 2, 2.0)], net, 17, 20),
        quadmesh("NetR", [(3.66, 0, 0), (3.66, 2, 0), (3.66, 0, 2.44), (3.66, 2, 2.0)], net, 17, 20),
    ]
    for n in nets:
        md = n.modifiers.new("w", "WIREFRAME"); md.thickness = 0.014
    # ad boards
    box("Ads", (0, 6, 0.5), (70, 0.2, 1.0), ads_mat())
    for s in (-1, 1):
        o = box("AdsS", (s * 30, -20, 0.5), (0.2, 50, 1.0), ads_mat())
    # stands
    cr = crowd_mat(); dark = mat("Dark", (0.03, 0.035, 0.06), 0.6)
    quadmesh("StandBack", [(-90, 12, 1.2), (90, 12, 1.2), (-90, 38, 16), (90, 38, 16)], cr)
    box("StandWall", (0, 12, 0.6), (180, 0.4, 1.2), dark)
    for s in (-1, 1):
        quadmesh("StandSide", [(s * 34, -70, 1.2), (s * 34, 12, 1.2), (s * 56, -70, 14), (s * 56, 12, 14)], cr)
    roof = mat("Roof", (0.05, 0.06, 0.1), 0.5)
    quadmesh("Roof", [(-90, 30, 19), (90, 30, 19), (-90, 44, 21), (90, 44, 21)], roof)
    lamp = mat("Lamp", (1, 1, 1), 0.5, emit=(1, 0.97, 0.9), es=12)
    for x in range(-60, 61, 6):
        box("Lamp", (x, 30.5, 18.6), (3.5, 0.3, 0.6), lamp)
    # lights
    bpy.ops.object.light_add(type="SUN", location=(0, 0, 30)); sun = bpy.context.object
    sun.data.energy = 2.2; sun.rotation_euler = (math.radians(35), 0, math.radians(200)); sun.data.angle = math.radians(8)
    area((0, -10, 25), (0, -5, 0), 9000, 40, (1, 0.97, 0.92))
    area((0, 10, 20), (0, -2, 0), 2500, 20, (0.95, 0.95, 1))
    cam = camera((0, -19.5, 2.1), (0, 0, 1.6), 30)
    render("stadium.png", 1920, 1080, transparent=False)
    bpy.context.view_layer.update()
    def px(p):
        v = world_to_camera_view(scene, cam, Vector(p)); return [round(v.x, 4), round(1 - v.y, 4)]
    layout = {"goalTL": px((-3.66, 0, 2.44)), "goalTR": px((3.66, 0, 2.44)), "goalBL": px((-3.66, 0, 0)),
              "goalBR": px((3.66, 0, 0)), "spot": px((0, -11, 0)), "spotTop": px((0, -11, 0.22)),
              "keeperTop": px((0, 0.3, 1.9))}
    json.dump(layout, open(os.path.join(OUT, "layout.json"), "w"), indent=1)
    print("LAYOUT", layout)
