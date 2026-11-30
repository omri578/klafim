# Blender 5.x script: realistic-ish players in team kits + 3D crowd stadium.
# Run: blender -b --factory-startup -P blender_players_crowd.py -- players keeper stadium
import bpy, math, json, os, sys, random
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
ONLY = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def want(k): return not ONLY or k in ONLY
scene = bpy.context.scene
for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try: scene.render.engine = eng; break
    except Exception: pass
try: scene.eevee.taa_render_samples = 64
except Exception: pass
scene.view_settings.view_transform = "Standard"

def reset():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)

def nodes_of(m):
    try: m.use_nodes = True
    except Exception: pass
    return m.node_tree.nodes, m.node_tree.links

def mat(name, color, rough=0.5, metal=0.0, emit=None, es=0.0, coat=0.0):
    m = bpy.data.materials.new(name); N, L = nodes_of(m); b = N["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit: b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = es
    if coat: b.inputs["Coat Weight"].default_value = coat
    return m

def setmat(o, m): o.data.materials.clear(); o.data.materials.append(m)
def smooth(o):
    for p in o.data.polygons: p.use_smooth = True
def look_at(obj, t): obj.rotation_euler = (Vector(t) - obj.location).to_track_quat("-Z", "Y").to_euler()
def camera(loc, target, lens=50, ortho=None):
    bpy.ops.object.camera_add(location=loc); c = bpy.context.object; look_at(c, target); scene.camera = c
    if ortho: c.data.type = "ORTHO"; c.data.ortho_scale = ortho
    else: c.data.lens = lens
    return c
def area(loc, target, energy, size=3, color=(1, 1, 1)):
    bpy.ops.object.light_add(type="AREA", location=loc); l = bpy.context.object
    l.data.energy = energy; l.data.size = size; l.data.color = color; look_at(l, target); return l
def world(color, strength=1.0):
    w = bpy.data.worlds.get("W") or bpy.data.worlds.new("W"); scene.world = w; N, L = nodes_of(w)
    N["Background"].inputs[0].default_value = (*color, 1); N["Background"].inputs[1].default_value = strength
def render(path, w, h, transparent=True):
    r = scene.render; r.resolution_x = w; r.resolution_y = h; r.resolution_percentage = 100
    r.film_transparent = transparent; r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGBA" if transparent else "RGB"
    r.filepath = os.path.join(OUT, path); bpy.ops.render.render(write_still=True)

# ===================================================================== KIT MATERIAL
class Kit:
    """Procedural kit material: regions are chosen by object-space height / arm distance."""
    def __init__(self):
        m = bpy.data.materials.new("KitBody"); N, L = nodes_of(m); self.m = m
        b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.55
        try:
            b.inputs["Subsurface Weight"].default_value = 0.08
        except Exception: pass
        tc = N.new("ShaderNodeTexCoord"); sep = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sep.inputs[0])
        X, Z = sep.outputs[0], sep.outputs[2]
        def op(o, a, bb=None):
            n = N.new("ShaderNodeMath"); n.operation = o
            for i, v in enumerate((a, bb)):
                if v is None: continue
                if isinstance(v, (int, float)): n.inputs[i].default_value = v
                else: L.new(v, n.inputs[i])
            return n.outputs[0]
        def val(name, v):
            n = N.new("ShaderNodeValue"); n.name = name; n.outputs[0].default_value = v; return n.outputs[0]
        def rgb(name):
            n = N.new("ShaderNodeRGB"); n.name = name; return n.outputs[0]
        def band(a, lo, hi): return op("MULTIPLY", op("GREATER_THAN", a, lo), op("LESS_THAN", a, hi))
        ax = op("ABSOLUTE", X)
        arm = op("GREATER_THAN", ax, 0.215)
        notarm = op("SUBTRACT", 1.0, arm)
        boot = op("LESS_THAN", Z, 0.12)
        sock = band(Z, 0.12, 0.46)
        shorts = op("MULTIPLY", band(Z, 0.70, 1.0), notarm)
        shirt = op("MAXIMUM", op("MULTIPLY", band(Z, 0.995, 1.5), notarm), op("MULTIPLY", band(Z, 1.13, 1.5), arm))
        self.sleeveLo = shirt  # placeholder
        glove = op("MULTIPLY", op("GREATER_THAN", ax, 0.6), val("fGlove", 0.0))
        # shirt pattern
        w = val("stripeW", 0.09)
        stripe = op("FLOORED_MODULO", op("FLOOR", op("DIVIDE", op("ADD", X, op("MULTIPLY", w, 0.5)), w)), 2.0)
        center = op("LESS_THAN", ax, 0.05)
        f = op("MAXIMUM", op("MULTIPLY", stripe, val("fStripe", 0.0)), op("MULTIPLY", center, val("fCenter", 0.0)))
        f = op("MAXIMUM", f, op("MULTIPLY", arm, val("fSleeve", 0.0)))
        f = op("MINIMUM", f, 1.0)
        def mix(fac, a, bcol):
            n = N.new("ShaderNodeMix"); n.data_type = "RGBA"; L.new(fac, n.inputs[0])
            L.new(a, n.inputs[6]); L.new(bcol, n.inputs[7]); return n.outputs[2]
        shirtcol = mix(f, rgb("shirt1"), rgb("shirt2"))
        c = rgb("skin")
        c = mix(shirt, c, shirtcol)
        c = mix(shorts, c, rgb("shorts"))
        c = mix(sock, c, rgb("socks"))
        c = mix(boot, c, rgb("boots"))
        c = mix(glove, c, rgb("glove"))
        L.new(c, b.inputs["Base Color"])
        self.N = N
    def set(self, **kw):
        for k, v in kw.items():
            n = self.N[k]
            if n.type == "RGB": n.outputs[0].default_value = (*v, 1)
            else: n.outputs[0].default_value = v

# ===================================================================== BODY
def build_body(kit, pose="stand"):
    s_ = [-1, 1]
    V, E, R = [], [], []
    def add(p, r): V.append(p); R.append(r); return len(V) - 1
    if pose == "keeper":
        pel = add((0, 0, 0.92), (0.15, 0.10))
    else:
        pel = add((0, 0, 0.98), (0.15, 0.10))
    wai = add((0, 0, V[pel][2] + 0.14), (0.135, 0.092))
    che = add((0, 0, V[pel][2] + 0.32), (0.165, 0.105))
    nb = add((0, 0, V[pel][2] + 0.49), (0.058, 0.058))
    nt = add((0, 0, V[pel][2] + 0.58), (0.052, 0.052))
    E += [(pel, wai), (wai, che), (che, nb), (nb, nt)]
    for s in s_:
        if pose == "keeper":
            legs = [(s*0.1, 0, 0.87, .085), (s*0.17, -0.12, 0.5, .06), (s*0.21, 0.0, 0.1, .043), (s*0.22, -0.13, 0.04, .038)]
            arms = [(s*0.2, 0, 1.36, .058), (s*0.44, -0.04, 1.42, .045), (s*0.64, -0.06, 1.5, .036), (s*0.71, -0.06, 1.54, .045)]
        elif pose == "back":
            legs = [(s*0.095, 0, 0.93, .085), (s*0.115, 0.0, 0.52, .06), (s*0.13, 0.02, 0.1, .043), (s*0.135, -0.12, 0.04, .038)]
            arms = [(s*0.2, 0, 1.42, .058), (s*0.29, 0.03, 1.15, .045), (s*0.33, 0.0, 0.91, .034), (s*0.335, -0.01, 0.83, .038)]
        else:
            legs = [(s*0.095, 0, 0.93, .085), (s*0.105, -0.01, 0.52, .06), (s*0.11, 0.02, 0.1, .043), (s*0.115, -0.12, 0.04, .038)]
            arms = [(s*0.2, 0, 1.42, .058), (s*0.27, 0.02, 1.14, .045), (s*0.3, -0.02, 0.9, .034), (s*0.305, -0.03, 0.82, .038)]
        prev = pel
        for j, (x, y, z, r) in enumerate(legs):
            r *= (1.0, 0.8, 0.72, 0.85)[j]
            i = add((x, y, z), (r, r * 1.05)); E.append((prev, i)); prev = i
        prev = che
        for (x, y, z, r) in arms:
            i = add((x, y, z), (r, r * 0.9)); E.append((prev, i)); prev = i
    me = bpy.data.meshes.new("Body"); me.from_pydata(V, E, []); me.update()
    o = bpy.data.objects.new("Body", me); scene.collection.objects.link(o)
    sk = o.modifiers.new("skin", "SKIN"); sk.use_smooth_shade = True; sk.branch_smoothing = 0.6
    for i, r in enumerate(R):
        o.data.skin_vertices[0].data[i].radius = (r[0] * 1.38, r[1] * 1.38)
    o.data.skin_vertices[0].data[pel].use_root = True
    ss = o.modifiers.new("ss", "SUBSURF"); ss.levels = 2; ss.render_levels = 2
    o.data.materials.append(kit.m)
    return o, V[nt][2]

def build_head(neck_z, M, hair_style=0):
    hz = neck_z + 0.11
    def sph(m, loc, sc, seg=32):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=1, location=loc)
        o = bpy.context.object; o.scale = sc; setmat(o, m); smooth(o); return o
    sph(M["skin"], (0, -0.005, hz), (0.096, 0.11, 0.124), 48)
    sph(M["skin"], (0, -0.06, hz - 0.075), (0.07, 0.06, 0.05))  # jaw/chin
    if hair_style == 0:   sph(M["hair"], (0, 0.014, hz + 0.035), (0.103, 0.118, 0.11), 48)
    elif hair_style == 1: sph(M["hair"], (0, 0.02, hz + 0.05), (0.1, 0.115, 0.1), 48)   # short buzz
    else:                 sph(M["hair"], (0, 0.008, hz + 0.045), (0.108, 0.124, 0.12), 48)  # fuller/curly
    for s in (-1, 1):
        sph(M["skin"], (s * 0.095, 0.0, hz - 0.005), (0.018, 0.028, 0.038))
        sph(M["white"], (s * 0.035, -0.098, hz + 0.008), (0.016, 0.01, 0.011))
        sph(M["iris"], (s * 0.035, -0.106, hz + 0.008), (0.008, 0.005, 0.008))
        bpy.ops.mesh.primitive_cube_add(size=1, location=(s * 0.036, -0.103, hz + 0.035))
        o = bpy.context.object; o.scale = (0.032, 0.008, 0.007); o.rotation_euler = (0, s * -0.12, 0); setmat(o, M["hair"])
    sph(M["skin"], (0, -0.118, hz - 0.012), (0.014, 0.022, 0.026))
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -0.104, hz - 0.052))
    o = bpy.context.object; o.scale = (0.034, 0.006, 0.006); setmat(o, M["lip"])

def build_player(kit, pose="stand", hair_style=0):
    M = {"skin": kit.skinmat, "hair": kit.hairmat, "white": mat("W", (0.95, 0.95, 0.95), 0.3),
         "iris": mat("I", (0.08, 0.05, 0.03), 0.2), "lip": mat("Lip", (0.55, 0.25, 0.22), 0.5)}
    body, nz = build_body(kit, pose)
    build_head(nz, M, hair_style)
    # numbers front/back + chest badge
    def txt(body_, loc, rot, size):
        cu = bpy.data.curves.new("T", "FONT"); cu.body = body_; cu.align_x = "CENTER"; cu.align_y = "CENTER"
        cu.size = size; cu.extrude = 0.004
        try: cu.font = bpy.data.fonts.load(r"C:\Windows\Fonts\arialbd.ttf", check_existing=True)
        except Exception: pass
        t = bpy.data.objects.new("T", cu); scene.collection.objects.link(t); t.location = loc; t.rotation_euler = rot
        cu.materials.append(kit.nummat); return cu
    z0 = 0.98 if pose != "keeper" else 0.92
    back = txt("10", (0, 0.108, z0 + 0.25), (math.pi / 2, 0, math.pi), 0.2)
    front = txt("10", (0.07, -0.104, z0 + 0.36), (math.pi / 2, 0, 0), 0.07)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.03, depth=0.01, location=(-0.07, -0.103, z0 + 0.37), rotation=(math.pi / 2, 0, 0))
    badge = bpy.context.object; setmat(badge, kit.badgemat)
    return back, front

# Teams: name, pattern(solid/stripes/center/sleeves), shirt1, shirt2, shorts, socks, number color
C = dict(red=(0.78, 0.03, 0.05), dred=(0.55, 0.02, 0.04), white=(0.95, 0.95, 0.95), yellow=(1.0, 0.82, 0.02),
         blue=(0.02, 0.12, 0.6), royal=(0.03, 0.2, 0.75), navy=(0.02, 0.04, 0.18), sky=(0.42, 0.72, 0.95),
         green=(0.02, 0.45, 0.15), black=(0.02, 0.02, 0.025), grana=(0.55, 0.02, 0.12), gold=(0.9, 0.7, 0.2))
TEAMS = [
    ("beersheva", "solid", "red", "red", "white", "red", "white"),
    ("beitar", "solid", "yellow", "yellow", "black", "black", "black"),
    ("petah", "solid", "royal", "royal", "white", "royal", "white"),
    ("hapoelj", "stripes", "red", "black", "black", "red", "white"),
    ("ksh", "solid", "sky", "sky", "white", "white", "navy"),
    ("sakhnin", "sleeves", "red", "white", "white", "red", "white"),
    ("netanya", "solid", "yellow", "yellow", "black", "yellow", "black"),
    ("hapoelh", "solid", "dred", "dred", "dred", "white", "white"),
    ("mta", "solid", "yellow", "yellow", "blue", "yellow", "blue"),
    ("hta", "solid", "red", "red", "red", "red", "white"),
    ("mhaifa", "solid", "green", "green", "green", "white", "white"),
    ("israel", "solid", "white", "white", "royal", "white", "royal"),
    ("brazil", "solid", "yellow", "yellow", "royal", "white", "green"),
    ("argentina", "stripes", "sky", "white", "black", "white", "black"),
    ("chelsea", "solid", "royal", "royal", "royal", "white", "white"),
    ("arsenal", "sleeves", "red", "white", "white", "white", "white"),
    ("liverpool", "solid", "red", "red", "red", "red", "white"),
    ("city", "solid", "sky", "sky", "white", "sky", "navy"),
    ("juve", "stripes", "white", "black", "black", "white", "black"),
    ("milan", "stripes", "red", "black", "white", "black", "white"),
    ("inter", "stripes", "blue", "black", "black", "black", "white"),
    ("psg", "center", "navy", "red", "navy", "navy", "white"),
    ("barca", "stripes", "grana", "blue", "blue", "blue", "gold"),
    ("real", "solid", "white", "white", "white", "white", "gold"),
]
SKINS = [(0.92, 0.7, 0.56), (0.8, 0.58, 0.42), (0.55, 0.36, 0.24), (0.35, 0.21, 0.13), (0.88, 0.64, 0.5), (0.68, 0.46, 0.32)]
HAIRS = [(0.04, 0.025, 0.015), (0.2, 0.11, 0.05), (0.45, 0.25, 0.1), (0.02, 0.02, 0.02), (0.6, 0.42, 0.2)]

def setup_kit():
    k = Kit()
    k.skinmat = mat("Skin", (0.9, 0.65, 0.5), 0.5)
    try: k.skinmat.node_tree.nodes["Principled BSDF"].inputs["Subsurface Weight"].default_value = 0.15
    except Exception: pass
    k.hairmat = mat("Hair", (0.05, 0.03, 0.02), 0.75)
    k.nummat = mat("Num", (1, 1, 1), 0.4)
    k.badgemat = mat("Badge", (1, 0.8, 0.2), 0.3, 0.6)
    return k

def apply_team(k, t, i):
    name, pat, s1, s2, sh, so, num = t
    skin = SKINS[i % len(SKINS)]; hair = HAIRS[(i * 3) % len(HAIRS)]
    k.set(shirt1=C[s1], shirt2=C[s2], shorts=C[sh], socks=C[so], boots=[(0.05, 0.05, 0.05), (0.95, 0.95, 0.95), (0.9, 0.2, 0.1), (0.1, 0.4, 0.9)][i % 4],
          skin=skin, glove=(0.7, 1.0, 0.1),
          fStripe=1.0 if pat == "stripes" else 0.0, fCenter=1.0 if pat == "center" else 0.0, fSleeve=1.0 if pat == "sleeves" else 0.0,
          stripeW=0.075 if name in ("juve", "milan", "inter", "barca") else 0.085)
    k.skinmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*skin, 1)
    k.hairmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*hair, 1)
    k.nummat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*C[num], 1)
    k.badgemat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*C[s2 if s2 != s1 else num], 1)

def studio():
    world((0.3, 0.33, 0.4), 0.9)
    area((-2.5, -4, 4), (0, 0, 1), 700, 3)
    area((3.5, -3, 2.5), (0, 0, 1), 260, 3, (0.85, 0.92, 1))
    area((0, 4, 3.5), (0, 0, 1.3), 600, 2.5, (1, 0.95, 0.85))

NUMS = ["9", "10", "7", "11", "8", "5", "6", "4", "3", "2", "14", "17", "21", "19", "23", "15", "16", "13", "18", "20", "22", "24", "99", "77"]

if want("players"):
    for pose, prefix in (("stand", "player"), ("back", "back")):
        for hs in range(3):
            reset(); studio(); k = setup_kit()
            back, front = build_player(k, pose, hs)
            if pose == "stand": camera((1.25, -4.6, 1.2), (0, 0, 0.9), 78)
            else: camera((0, 6, 1.0), (0, 0, 1.0), ortho=2.4)
            for i, t in enumerate(TEAMS):
                if i % 3 != hs: continue
                apply_team(k, t, i); back.body = NUMS[i]; front.body = NUMS[i]
                render("%s_%02d.png" % (prefix, i), 480, 640)

if want("keeper"):
    reset(); studio(); k = setup_kit()
    back, front = build_player(k, "keeper", 2)
    k.set(shirt1=(0.1, 0.75, 0.3), shirt2=(0.05, 0.4, 0.15), shorts=(0.05, 0.05, 0.06), socks=(0.1, 0.75, 0.3),
          boots=(0.05, 0.05, 0.05), glove=(0.85, 1.0, 0.1), fGlove=1.0, fCenter=1.0, fStripe=0.0, fSleeve=0.0, skin=(0.85, 0.62, 0.48))
    k.skinmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.85, 0.62, 0.48, 1)
    k.nummat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (1, 1, 1, 1)
    front.body = "1"
    camera((0, -6, 1.0), (0, 0, 1.0), ortho=2.4)
    render("keeper.png", 600, 600)

# ===================================================================== STADIUM + CROWD
def quadmesh(name, corners, m, nu=1, nv=1):
    c00, c10, c01, c11 = [Vector(c) for c in corners]; vs = []
    for j in range(nv + 1):
        for i in range(nu + 1):
            u, v = i / nu, j / nv; vs.append(c00.lerp(c10, u).lerp(c01.lerp(c11, u), v))
    fs = [(j*(nu+1)+i, j*(nu+1)+i+1, (j+1)*(nu+1)+i+1, (j+1)*(nu+1)+i) for j in range(nv) for i in range(nu)]
    me = bpy.data.meshes.new(name); me.from_pydata(vs, [], fs); me.update()
    o = bpy.data.objects.new(name, me); scene.collection.objects.link(o); setmat(o, m); return o
def box(name, loc, size, m):
    bpy.ops.mesh.primitive_cube_add(location=loc, size=1); o = bpy.context.object; o.name = name; o.scale = size; setmat(o, m); return o

def pitch_mat():
    m = bpy.data.materials.new("Pitch"); N, L = nodes_of(m); b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.85
    geo = N.new("ShaderNodeNewGeometry"); sep = N.new("ShaderNodeSeparateXYZ")
    d = N.new("ShaderNodeMath"); d.operation = "DIVIDE"; d.inputs[1].default_value = 5.5
    f = N.new("ShaderNodeMath"); f.operation = "FLOOR"
    mo = N.new("ShaderNodeMath"); mo.operation = "FLOORED_MODULO"; mo.inputs[1].default_value = 2
    mix = N.new("ShaderNodeMix"); mix.data_type = "RGBA"
    mix.inputs[6].default_value = (0.05, 0.27, 0.05, 1); mix.inputs[7].default_value = (0.08, 0.37, 0.07, 1)
    noi = N.new("ShaderNodeTexNoise"); noi.inputs["Scale"].default_value = 80
    mix2 = N.new("ShaderNodeMix"); mix2.data_type = "RGBA"; mix2.blend_type = "MULTIPLY"; mix2.inputs[0].default_value = 0.3
    L.new(geo.outputs["Position"], sep.inputs[0]); L.new(sep.outputs[1], d.inputs[0]); L.new(d.outputs[0], f.inputs[0])
    L.new(f.outputs[0], mo.inputs[0]); L.new(mo.outputs[0], mix.inputs[0]); L.new(mix.outputs[2], mix2.inputs[6])
    L.new(noi.outputs["Color"], mix2.inputs[7]); L.new(mix2.outputs[2], b.inputs["Base Color"]); return m

def ads_mat():
    m = bpy.data.materials.new("Ads"); N, L = nodes_of(m); b = N["Principled BSDF"]
    geo = N.new("ShaderNodeNewGeometry"); sep = N.new("ShaderNodeSeparateXYZ")
    mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = 0.05
    fr = N.new("ShaderNodeMath"); fr.operation = "FRACT"; ramp = N.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.0, 0.45, 1.0, 1); ramp.color_ramp.elements[1].color = (0.5, 0.1, 1.0, 1)
    e = ramp.color_ramp.elements.new(0.5); e.color = (0.0, 0.9, 0.6, 1)
    L.new(geo.outputs["Position"], sep.inputs[0]); L.new(sep.outputs[0], mul.inputs[0]); L.new(mul.outputs[0], fr.inputs[0])
    L.new(fr.outputs[0], ramp.inputs[0]); L.new(ramp.outputs[0], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 0.9; b.inputs["Base Color"].default_value = (0, 0, 0, 1); return m

def crowd_mesh(seats, rng):
    """seats: list of (x, y, z, facing) -> one mesh with simple seated/standing fans, per-vertex colors."""
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1); tmp = bpy.context.object
    hv = [v.co.copy() for v in tmp.data.vertices]; hf = [tuple(p.vertices) for p in tmp.data.polygons]
    bpy.data.objects.remove(tmp, do_unlink=True)
    cube_v = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]
    cube_f = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    shirts = [(1.0, 0.82, 0.05), (0.03, 0.15, 0.7), (0.8, 0.05, 0.05), (0.95, 0.95, 0.95), (0.05, 0.05, 0.06),
              (0.1, 0.5, 0.2), (0.45, 0.7, 0.95), (1.0, 0.82, 0.05), (0.03, 0.15, 0.7), (0.6, 0.6, 0.62), (0.9, 0.4, 0.05)]
    skins = SKINS
    V, F, COL = [], [], []
    def add_box(cx, cy, cz, sx, sy, sz, col):
        b0 = len(V)
        for (x, y, z) in cube_v: V.append((cx + x * sx, cy + y * sy, cz + z * sz)); COL.append(col)
        for f in cube_f: F.append(tuple(b0 + i for i in f))
    for (x, y, z, face) in seats:
        if rng.random() < 0.07: continue
        sh = shirts[rng.randrange(len(shirts))]; sh = tuple(min(1, max(0, c * rng.uniform(0.75, 1.1))) for c in sh)
        sk = skins[rng.randrange(len(skins))]
        stand = rng.random() < 0.35
        h = 0.62 if stand else 0.42
        x += rng.uniform(-0.08, 0.08)
        tw = rng.uniform(0.16, 0.21)
        add_box(x, y, z + h / 2 + 0.05, tw, 0.11, h / 2, sh)
        # head
        b0 = len(V); hr = rng.uniform(0.1, 0.12); hz = z + h + 0.17
        hair = rng.random() < 0.6
        for co in hv:
            V.append((x + co.x * hr, y + co.y * hr, hz + co.z * hr * 1.1))
            COL.append((0.05, 0.035, 0.02) if (hair and co.z > 0.3) else sk)
        for f in hf: F.append(tuple(b0 + i for i in f))
        r = rng.random()
        if r < 0.18:   # both arms up (cheering)
            for s in (-1, 1): add_box(x + s * (tw + 0.04), y, z + h + 0.32, 0.045, 0.045, 0.24, sh)
        elif r < 0.25:  # scarf/flag held up
            add_box(x, y - 0.05, z + h + 0.52, 0.42, 0.01, 0.07, shirts[rng.randrange(3)])
            for s in (-1, 1): add_box(x + s * 0.3, y, z + h + 0.3, 0.04, 0.04, 0.22, sk)
        else:
            for s in (-1, 1): add_box(x + s * (tw + 0.04), y, z + h / 2 + 0.05, 0.045, 0.06, h / 2 - 0.02, sh)
    me = bpy.data.meshes.new("Crowd"); me.from_pydata(V, [], F); me.update()
    ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    flat = []
    for c in COL: flat += [c[0], c[1], c[2], 1.0]
    ca.data.foreach_set("color", flat)
    o = bpy.data.objects.new("Crowd", me); scene.collection.objects.link(o)
    m = bpy.data.materials.new("CrowdMat"); N, L = nodes_of(m); b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.8
    at = N.new("ShaderNodeAttribute"); at.attribute_name = "Col"; L.new(at.outputs["Color"], b.inputs["Base Color"])
    setmat(o, m)
    return o, len(seats)

if want("stadium"):
    reset(); rng = random.Random(7)
    world((0.02, 0.035, 0.1), 1.0)
    quadmesh("Pitch", [(-90, -60, 0), (90, -60, 0), (-90, 8, 0), (90, 8, 0)], pitch_mat())
    quadmesh("Apron", [(-90, 8, 0), (90, 8, 0), (-90, 12.5, 0), (90, 12.5, 0)], mat("Track", (0.06, 0.18, 0.06), 0.9))
    white = mat("Line", (0.95, 0.95, 0.95), 0.6); W = 0.12; z = 0.005
    def line(x0, y0, x1, y1):
        if x0 == x1: box("L", (x0, (y0 + y1) / 2, z), (W, abs(y1 - y0) + W, 0.01), white)
        else: box("L", ((x0 + x1) / 2, y0, z), (abs(x1 - x0) + W, W, 0.01), white)
    line(-45, 0, 45, 0)
    for hw, dp in ((20.16, 16.5), (9.16, 5.5)):
        line(-hw, 0, -hw, -dp); line(hw, 0, hw, -dp); line(-hw, -dp, hw, -dp)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.15, depth=0.01, location=(0, -11, z)); setmat(bpy.context.object, white)
    for kk in range(40):
        a = math.radians(-53 + 106 * kk / 39); x = 9.15 * math.sin(a); y = -11 - 9.15 * math.cos(a)
        if y < -16.5:
            bpy.ops.mesh.primitive_cylinder_add(radius=W / 1.6, depth=0.01, location=(x, y, z)); setmat(bpy.context.object, white)
    post = mat("Post", (1, 1, 1), 0.25, coat=0.5)
    for s in (-1, 1):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.065, depth=2.505, location=(s * 3.66, 0, 1.22)); setmat(bpy.context.object, post)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.03, depth=2.0, location=(s * 3.66, 2.0, 1.0)); setmat(bpy.context.object, post)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.065, depth=7.45, location=(0, 0, 2.44), rotation=(0, math.pi / 2, 0)); setmat(bpy.context.object, post)
    net = mat("Net", (0.9, 0.9, 0.92), 0.7)
    for n in [quadmesh("NB", [(-3.66, 2, 0), (3.66, 2, 0), (-3.66, 2, 2.0), (3.66, 2, 2.0)], net, 60, 17),
              quadmesh("NT", [(-3.66, 0, 2.44), (3.66, 0, 2.44), (-3.66, 2, 2.0), (3.66, 2, 2.0)], net, 60, 17),
              quadmesh("NL", [(-3.66, 0, 0), (-3.66, 2, 0), (-3.66, 0, 2.44), (-3.66, 2, 2.0)], net, 17, 20),
              quadmesh("NR", [(3.66, 0, 0), (3.66, 2, 0), (3.66, 0, 2.44), (3.66, 2, 2.0)], net, 17, 20)]:
        md = n.modifiers.new("w", "WIREFRAME"); md.thickness = 0.014
    box("Ads", (0, 7, 0.5), (90, 0.2, 1.0), ads_mat())
    for s in (-1, 1): box("AdsS", (s * 31, -20, 0.5), (0.2, 50, 1.0), ads_mat())
    concrete = mat("Concrete", (0.12, 0.13, 0.16), 0.8); seatm = mat("Seat", (0.05, 0.12, 0.45), 0.5)
    seats = []
    ROWS = 30
    for r in range(ROWS):
        y = 13.2 + r * 0.85; zz = 1.1 + r * 0.42
        box("Step", (0, y, zz / 2), (110, 0.85, zz), concrete)
        box("SeatRow", (0, y - 0.1, zz + 0.12), (110, 0.4, 0.24), seatm)
        x = -52.0
        while x < 52: seats.append((x, y + 0.05, zz + 0.05, 0)); x += 0.58
    for s in (-1, 1):
        for r in range(22):
            xx = s * (34 + r * 0.85); zz = 1.1 + r * 0.42
            box("StepS", (xx, -22, zz / 2), (0.85, 70, zz), concrete)
            box("SeatS", (xx - s * 0.1, -22, zz + 0.12), (0.4, 70, 0.24), seatm)
            y = -56.0
            while y < 12.5: seats.append((xx + s * 0.05, y, zz + 0.05, s)); y += 0.6
    o, n = crowd_mesh(seats, rng)
    print("FANS", n)
    roof = mat("Roof", (0.05, 0.06, 0.1), 0.5)
    quadmesh("Roof", [(-90, 34, 17.5), (90, 34, 17.5), (-90, 46, 20), (90, 46, 20)], roof)
    box("Fascia", (0, 34, 16.9), (180, 0.4, 1.4), mat("Fascia", (0.08, 0.1, 0.2), 0.4))
    lamp = mat("Lamp", (1, 1, 1), 0.5, emit=(1, 0.97, 0.9), es=14)
    for x in range(-60, 61, 5): box("Lamp", (x, 33.7, 16.4), (3.2, 0.3, 0.5), lamp)
    bpy.ops.object.light_add(type="SUN", location=(0, 0, 30)); sun = bpy.context.object
    sun.data.energy = 2.4; sun.rotation_euler = (math.radians(40), 0, math.radians(195)); sun.data.angle = math.radians(10)
    area((0, -10, 25), (0, -5, 0), 9000, 40, (1, 0.97, 0.92))
    area((0, 8, 14), (0, 25, 8), 9000, 30, (1, 0.97, 0.92))   # lights the stand
    cam = camera((0, -19.5, 2.1), (0, 0, 1.6), 30)
    render("stadium.png", 1920, 1080, transparent=False)
    bpy.context.view_layer.update()
    def px(p): v = world_to_camera_view(scene, cam, Vector(p)); return [round(v.x, 4), round(1 - v.y, 4)]
    layout = {"goalTL": px((-3.66, 0, 2.44)), "goalTR": px((3.66, 0, 2.44)), "goalBL": px((-3.66, 0, 0)),
              "goalBR": px((3.66, 0, 0)), "spot": px((0, -11, 0)), "keeperTop": px((0, 0.3, 1.8))}
    json.dump(layout, open(os.path.join(OUT, "layout.json"), "w"), indent=1); print("LAYOUT", layout)
