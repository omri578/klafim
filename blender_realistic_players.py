# Blender 5.x: realistic players (Blender "Human Base Meshes" male body) in yellow/blue kits.
# Run: blender -b --factory-startup -P blender_realistic_players.py -- players back keeper [test]
import bpy, bmesh, math, os, sys
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "assets")
SRC = os.path.join(HERE, "blender_src", "human_base_meshes_bundle.blend")
ONLY = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
scene = bpy.context.scene
for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try: scene.render.engine = eng; break
    except Exception: pass
try: scene.eevee.taa_render_samples = 96
except Exception: pass
scene.view_settings.view_transform = "Standard"

def nodes_of(m):
    try: m.use_nodes = True
    except Exception: pass
    return m.node_tree.nodes, m.node_tree.links
def mat(name, color, rough=0.5):
    m = bpy.data.materials.new(name); N, L = nodes_of(m); b = N["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Roughness"].default_value = rough; return m
def setcol(m, c): m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*c, 1)
def look_at(obj, t): obj.rotation_euler = (Vector(t) - obj.location).to_track_quat("-Z", "Y").to_euler()
def camera(loc, target, lens=50, ortho=None):
    bpy.ops.object.camera_add(location=loc); c = bpy.context.object; look_at(c, target); scene.camera = c
    if ortho: c.data.type = "ORTHO"; c.data.ortho_scale = ortho
    else: c.data.lens = lens
    return c
def area(loc, target, energy, size=3, color=(1, 1, 1)):
    bpy.ops.object.light_add(type="AREA", location=loc); l = bpy.context.object
    l.data.energy = energy; l.data.size = size; l.data.color = color; look_at(l, target); return l
def render(path, w, h):
    r = scene.render; r.resolution_x = w; r.resolution_y = h; r.resolution_percentage = 100
    r.film_transparent = True; r.image_settings.file_format = "PNG"; r.image_settings.color_mode = "RGBA"
    r.filepath = os.path.join(OUT, path); bpy.ops.render.render(write_still=True)

# ------------------------------------------------------------------ kit shader
class Kit:
    def __init__(self):
        m = bpy.data.materials.new("KitBody"); N, L = nodes_of(m); self.m = m; self.N = N
        b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.5
        rp = N.new("ShaderNodeAttribute"); rp.attribute_name = "rest_position"   # undeformed coords -> kit stays put when animated
        sep = N.new("ShaderNodeSeparateXYZ"); L.new(rp.outputs["Vector"], sep.inputs[0])
        X, Y, Z = sep.outputs[0], sep.outputs[1], sep.outputs[2]
        def op(o, a, bb=None):
            n = N.new("ShaderNodeMath"); n.operation = o
            for i, v in enumerate((a, bb)):
                if v is None: continue
                if isinstance(v, (int, float)): n.inputs[i].default_value = v
                else: L.new(v, n.inputs[i])
            return n.outputs[0]
        def val(name, v): n = N.new("ShaderNodeValue"); n.name = name; n.outputs[0].default_value = v; return n.outputs[0]
        def rgb(name): n = N.new("ShaderNodeRGB"); n.name = name; return n.outputs[0]
        def band(a, lo, hi): return op("MULTIPLY", op("GREATER_THAN", a, lo), op("LESS_THAN", a, hi))
        AND = lambda a, bb: op("MULTIPLY", a, bb)
        OR = lambda a, bb: op("MAXIMUM", a, bb)
        NOT = lambda a: op("SUBTRACT", 1.0, a)
        ax = op("ABSOLUTE", X)
        arm = AND(op("GREATER_THAN", ax, 0.205), op("GREATER_THAN", Z, 0.66))
        sleeve_lim = val("sleeveX", 0.275)
        sleeve = AND(arm, op("LESS_THAN", ax, sleeve_lim))
        torso_shirt = AND(NOT(arm), band(Z, 0.94, 1.435))
        shirt = OR(torso_shirt, sleeve)
        shorts = AND(NOT(arm), band(Z, 0.6, 0.94))
        sock = band(Z, 0.095, 0.43)
        boot = op("LESS_THAN", Z, 0.095)
        glove = AND(AND(op("GREATER_THAN", ax, 0.375), op("LESS_THAN", Z, 0.86)), val("fGlove", 0.0))
        # face details painted on skin
        brow = AND(AND(band(Z, 1.592, 1.603), band(ax, 0.012, 0.055)), op("LESS_THAN", Y, -0.105))
        lip = AND(AND(band(Z, 1.502, 1.512), op("LESS_THAN", ax, 0.02)), op("LESS_THAN", Y, -0.125))
        # shirt pattern
        w = val("stripeW", 0.08)
        stripe = op("FLOORED_MODULO", op("FLOOR", op("DIVIDE", op("ADD", X, op("MULTIPLY", w, 0.5)), w)), 2.0)
        f = op("MULTIPLY", stripe, val("fStripe", 0.0))
        f = OR(f, AND(op("LESS_THAN", ax, 0.05), val("fCenter", 0.0)))
        f = OR(f, AND(arm, val("fSleeve", 0.0)))
        f = OR(f, AND(band(Z, 1.12, 1.26), val("fBand", 0.0)))
        f = op("MINIMUM", f, 1.0)
        # collar trim
        collar = AND(band(Z, 1.41, 1.435), NOT(arm))
        def mix(fac, a, bcol):
            n = N.new("ShaderNodeMix"); n.data_type = "RGBA"; L.new(fac, n.inputs[0])
            L.new(a, n.inputs[6]); L.new(bcol, n.inputs[7]); return n.outputs[2]
        shirtcol = mix(f, rgb("shirt1"), rgb("shirt2"))
        shirtcol = mix(collar, shirtcol, rgb("trim"))
        c = rgb("skin")
        c = mix(op("MULTIPLY", brow, 0.85), c, rgb("hair"))
        c = mix(op("MULTIPLY", lip, 0.5), c, rgb("lipc"))
        c = mix(shirt, c, shirtcol)
        c = mix(shorts, c, rgb("shorts"))
        c = mix(sock, c, rgb("socks"))
        c = mix(boot, c, rgb("boots"))
        c = mix(glove, c, rgb("glove"))
        L.new(c, b.inputs["Base Color"])
        # cloth vs skin: roughness + subsurface + fabric bump
        cloth = op("MINIMUM", op("ADD", op("ADD", shirt, shorts), op("ADD", sock, glove)), 1.0)
        rough = op("ADD", 0.42, op("MULTIPLY", cloth, 0.25)); L.new(rough, b.inputs["Roughness"])
        try:
            ssw = op("MULTIPLY", NOT(op("MINIMUM", op("ADD", cloth, boot), 1.0)), 0.12); L.new(ssw, b.inputs["Subsurface Weight"])
            b.inputs["Subsurface Radius"].default_value = (0.01, 0.004, 0.002)
        except Exception: pass
        noi = N.new("ShaderNodeTexNoise"); noi.inputs["Scale"].default_value = 900
        bump = N.new("ShaderNodeBump"); bump.inputs["Distance"].default_value = 0.0004
        L.new(noi.outputs["Fac"], bump.inputs["Height"]); L.new(cloth, bump.inputs["Strength"]); L.new(bump.outputs["Normal"], b.inputs["Normal"])
    def set(self, **kw):
        for k, v in kw.items():
            n = self.N[k]
            if n.type == "RGB": n.outputs[0].default_value = (*v, 1)
            else: n.outputs[0].default_value = v

# ------------------------------------------------------------------ build player
def load_body():
    with bpy.data.libraries.load(SRC) as (src, dst):
        dst.objects = [n for n in src.objects if n.startswith("GEO-body_male_realistic")]
    body = None
    for o in dst.objects:
        scene.collection.objects.link(o)
        if o.name == "GEO-body_male_realistic": body = o
    body.location = (0, 0, 0)
    for md in body.modifiers:
        if md.type == "MULTIRES": md.render_levels = min(md.render_levels, 2); md.levels = min(md.levels, 2)
    for p in body.data.polygons: p.use_smooth = True
    return body

def hair_shell(body, hm, style):
    me = body.data.copy(); o = bpy.data.objects.new("Hair", me); scene.collection.objects.link(o)
    bm = bmesh.new(); bm.from_mesh(me)
    def is_hair(v):
        x, y, z = v.co
        top = 1.655 if style != 1 else 1.675
        return z > top or (z > 1.6 and y > -0.07) or (z > 1.535 and y > -0.01) and abs(x) < 0.085
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not is_hair(v)], context="VERTS")
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    sol = o.modifiers.new("sol", "SOLIDIFY"); sol.thickness = 0.024 if style == 2 else 0.015; sol.offset = 1.0
    ss = o.modifiers.new("ss", "SUBSURF"); ss.levels = 2; ss.render_levels = 2
    o.data.materials.clear(); o.data.materials.append(hm)
    return o

def shell(body, name, pred, push, smooth_rep, thick, m, post=None):
    me = body.data.copy(); o = bpy.data.objects.new(name, me); scene.collection.objects.link(o)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not pred(v.co)], context="VERTS")
    if post: post(bm)
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    sm = o.modifiers.new("sm", "SMOOTH"); sm.factor = 0.9; sm.iterations = smooth_rep
    d = o.modifiers.new("d", "DISPLACE"); d.direction = "NORMAL"; d.strength = push; d.mid_level = 0.0
    so = o.modifiers.new("so", "SOLIDIFY"); so.thickness = thick; so.offset = -1.0
    ss = o.modifiers.new("ss", "SUBSURF"); ss.levels = 1; ss.render_levels = 2
    o.data.materials.clear(); o.data.materials.append(m)
    return o

def eye_mat():
    m = bpy.data.materials.new("Eye"); N, L = nodes_of(m); b = N["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.05
    geo = N.new("ShaderNodeNewGeometry"); oi = N.new("ShaderNodeObjectInfo")
    sub = N.new("ShaderNodeVectorMath"); sub.operation = "SUBTRACT"; L.new(geo.outputs["Position"], sub.inputs[0]); L.new(oi.outputs["Location"], sub.inputs[1])
    nrm = N.new("ShaderNodeVectorMath"); nrm.operation = "NORMALIZE"; L.new(sub.outputs[0], nrm.inputs[0])
    sep2 = N.new("ShaderNodeSeparateXYZ"); L.new(nrm.outputs[0], sep2.inputs[0])
    ramp = N.new("ShaderNodeValToRGB"); L.new(sep2.outputs[1], ramp.inputs[0])  # -1 = front (-Y)
    cr = ramp.color_ramp; cr.interpolation = "CONSTANT"
    cr.elements[0].position = 0.0; cr.elements[0].color = (0.01, 0.01, 0.01, 1)
    cr.elements[1].position = 0.12; cr.elements[1].color = (0.9, 0.88, 0.85, 1)
    e = cr.elements.new(0.035); e.color = (0.22, 0.12, 0.05, 1)
    mr = N.new("ShaderNodeMapRange"); mr.inputs[1].default_value = -1; mr.inputs[2].default_value = 1
    L.new(sep2.outputs[1], mr.inputs[0]); L.new(mr.outputs[0], ramp.inputs[0])
    L.new(ramp.outputs[0], b.inputs["Base Color"]); return m

def number_mesh(body, txt, side, color_mat, z, size):
    cu = bpy.data.curves.new("N", "FONT"); cu.body = txt; cu.align_x = "CENTER"; cu.align_y = "CENTER"; cu.size = size
    try: cu.font = bpy.data.fonts.load(r"C:\Windows\Fonts\arialbd.ttf", check_existing=True)
    except Exception: pass
    cu.resolution_u = 6
    t = bpy.data.objects.new("N", cu); scene.collection.objects.link(t)
    if side == "back": t.location = (0, 0.25, z); t.rotation_euler = (math.pi / 2, 0, math.pi)
    else: t.location = (side, -0.25, z); t.rotation_euler = (math.pi / 2, 0, 0)
    bpy.context.view_layer.objects.active = t; t.select_set(True)
    for o in bpy.context.selected_objects:
        if o != t: o.select_set(False)
    bpy.ops.object.convert(target="MESH")
    t = bpy.context.object
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.subdivide(number_cuts=3); bpy.ops.object.mode_set(mode="OBJECT")
    sw = t.modifiers.new("sw", "SHRINKWRAP"); sw.target = bpy.data.objects[body["shirt"]]; sw.wrap_method = "PROJECT"
    sw.use_negative_direction = True; sw.use_positive_direction = True; sw.use_project_y = True; sw.offset = 0.002
    t.data.materials.clear(); t.data.materials.append(color_mat)
    return t

C = dict(yellow=(1.0, 0.78, 0.02), gold=(0.95, 0.6, 0.0), royal=(0.02, 0.16, 0.72), blue=(0.01, 0.08, 0.5),
         navy=(0.008, 0.02, 0.13), sky=(0.1, 0.38, 0.85))
# name, pattern, shirt1, shirt2, shorts, socks, number/trim colour
KIT = {  # pattern, shirt1, shirt2, shorts, socks, number/trim  (yellow/blue home or away versions)
    "mta": ("solid", "yellow", "yellow", "royal", "yellow", "royal"),
    "isr": ("solid", "royal", "royal", "navy", "royal", "yellow"),
    "bra": ("solid", "yellow", "yellow", "royal", "yellow", "royal"),
    "city": ("solid", "sky", "sky", "navy", "sky", "navy"),
    "che": ("solid", "royal", "royal", "royal", "royal", "yellow"),
    "fcb": ("stripes", "royal", "navy", "royal", "royal", "yellow"),
    "int": ("stripes", "royal", "navy", "navy", "navy", "yellow"),
    "nap": ("solid", "sky", "sky", "sky", "sky", "navy"),
    "rm": ("solid", "navy", "navy", "navy", "navy", "gold"),
    "arg": ("stripes", "sky", "navy", "navy", "navy", "yellow"),
    "nsr": ("solid", "yellow", "yellow", "blue", "blue", "blue"),
}
# kit, number, skin idx, hair idx, hair style  -- one per card, same order as the game's CARDS
PLAYERS = [
    ("mta", "7", 5, 0, 1), ("mta", "8", 1, 1, 0), ("mta", "6", 3, 0, 1), ("isr", "14", 1, 0, 0),
    ("isr", "10", 0, 2, 0), ("isr", "15", 1, 1, 1), ("isr", "2", 1, 0, 1), ("isr", "8", 1, 0, 0),
    ("bra", "11", 5, 0, 2), ("city", "47", 0, 2, 1), ("che", "8", 0, 1, 0), ("fcb", "8", 1, 0, 2),
    ("int", "23", 0, 1, 0), ("nap", "77", 0, 1, 2), ("int", "10", 5, 0, 0), ("fcb", "9", 0, 1, 1),
    ("city", "9", 4, 4, 2), ("fcb", "19", 2, 0, 2), ("bra", "7", 3, 0, 2), ("rm", "5", 2, 0, 1),
    ("che", "20", 0, 2, 0), ("rm", "9", 3, 0, 1), ("arg", "10", 1, 2, 0), ("nsr", "7", 1, 0, 0),
    ("mta", "99", 0, 1, 0),
]
SKINS = [(0.6, 0.37, 0.26), (0.48, 0.29, 0.19), (0.3, 0.17, 0.1), (0.14, 0.075, 0.045), (0.66, 0.43, 0.31), (0.4, 0.24, 0.15)]
HAIRS = [(0.03, 0.02, 0.012), (0.15, 0.08, 0.035), (0.38, 0.22, 0.09), (0.02, 0.015, 0.012), (0.55, 0.38, 0.17)]
BOOTS = [(0.03, 0.03, 0.03), (0.95, 0.95, 0.95), (1.0, 0.75, 0.0), (0.05, 0.35, 0.95), (0.4, 1.0, 0.2)]

def studio(back=False):
    w = bpy.data.worlds.new("W"); scene.world = w; N, L = nodes_of(w)
    N["Background"].inputs[0].default_value = (0.32, 0.35, 0.42, 1); N["Background"].inputs[1].default_value = 0.8
    area((-2.2, -3.5, 3.2), (0, 0, 1.1), 480, 2.5, (1, 0.96, 0.9))
    area((3.0, -2.5, 1.8), (0, 0, 1.1), 220, 3, (0.8, 0.9, 1))
    area((0.5, 3.5, 3.2), (0, 0, 1.2), 380 if back else 450, 2, (1, 0.95, 0.85))
    if back: area((-1, 4, 1.5), (0, 0, 1.0), 160, 3)

BOOTMAT = None
def setup(style, keeper=False):
    global BOOTMAT
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    body = load_body(); k = Kit(); BOOTMAT = mat("BootM", (0.03, 0.03, 0.03), 0.3)
    body.data.materials.clear(); body.data.materials.append(k.m)
    hm = mat("HairM", (0.05, 0.03, 0.02), 0.55); hair_shell(body, hm, style)
    def isarm(c): return abs(c.x) > 0.205 and c.z > 0.66
    def shirt_p(c, keeper=keeper): return (not isarm(c) and 0.93 < c.z < 1.44) or (isarm(c) and abs(c.x) < (0.375 if keeper else 0.28))
    def shorts_p(c): return not isarm(c) and 0.6 < c.z < 0.96
    shirt = shell(body, "ShirtS", shirt_p, 0.012, 6, 0.004, k.m)
    def flat_front(bm):
        for v in bm.verts:
            c = v.co
            if abs(c.x) < 0.1 and c.z < 0.86 and c.y < -0.095: c.y = -0.095 + (c.y + 0.095) * 0.15
            if c.z < 0.75 and abs(c.x) < 0.04: c.x *= 0.5   # close the gap between the legs at the front
    shell(body, "ShortsS", shorts_p, 0.02, 8, 0.004, k.m, flat_front)
    body["shirt"] = shirt.name
    # smooth the body itself where cloth sits (crotch, feet) so no anatomy/toes show
    bm = bmesh.new(); bm.from_mesh(body.data)
    crotch = [v for v in bm.verts if abs(v.co.x) < 0.11 and 0.6 < v.co.z < 0.9 and v.co.y < -0.02]
    feet = [v for v in bm.verts if v.co.z < 0.1]
    for _ in range(40): bmesh.ops.smooth_vert(bm, verts=crotch, factor=0.9, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    for v in crotch:
        if v.co.y < -0.085: v.co.y = -0.085 + (v.co.y + 0.085) * 0.2
    boxes = []
    for sgn in (-1, 1):
        fv = [v.co.copy() for v in feet if v.co.x * sgn > 0]
        lo = Vector((min(c.x for c in fv), min(c.y for c in fv), 0.0)); hi = Vector((max(c.x for c in fv), max(c.y for c in fv), max(c.z for c in fv)))
        boxes.append((lo, hi))
    bm.to_mesh(body.data); bm.free()
    for lo, hi in boxes:
        ctr = (lo + hi) / 2; size = hi - lo
        bpy.ops.mesh.primitive_cube_add(size=1, location=(ctr.x, ctr.y - 0.004, 0.04))
        sh = bpy.context.object; sh.name = "Shoe"; sh.scale = (size.x * 0.8 + 0.01, size.y * 1.04 + 0.012, 0.075)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        bv = sh.modifiers.new("bv", "BEVEL"); bv.width = 0.032; bv.segments = 6; bv.limit_method = "NONE"
        bpy.ops.object.shade_smooth()
        sh.data.materials.append(BOOTMAT)
    for md in list(body.modifiers):
        if md.type == "MULTIRES": body.modifiers.remove(md)
    ss = body.modifiers.new("ss", "SUBSURF"); ss.levels = 1; ss.render_levels = 2
    em = eye_mat()
    for o in bpy.data.objects:
        if ".eye." in o.name: o.data.materials.clear(); o.data.materials.append(em)
    nm = mat("NumM", (1, 1, 1), 0.45)
    for o in bpy.data.objects:
        if o.type == "MESH": o.add_rest_position_attribute = True
    return body, k, hm, nm

def apply(k, hm, nm, t, i, keeper=False, skin_i=None, hair_i=None):
    name, pat, s1, s2, sh, so, nc = t
    skin = SKINS[skin_i if skin_i is not None else i % len(SKINS)]; hair = HAIRS[hair_i if hair_i is not None else (i * 3 + 1) % len(HAIRS)]
    k.set(shirt1=C[s1], shirt2=C[s2], shorts=C[sh], socks=C[so], trim=C[nc], boots=BOOTS[i % len(BOOTS)],
          skin=skin, hair=hair, lipc=(skin[0] * 0.8, skin[1] * 0.5, skin[2] * 0.5), glove=(0.8, 1.0, 0.1),
          fStripe=1.0 if pat == "stripes" else 0.0, fCenter=1.0 if pat == "center" else 0.0,
          fSleeve=1.0 if pat == "sleeves" else 0.0, fBand=1.0 if pat == "band" else 0.0,
          stripeW=0.11 if name in ("fcb", "arg") else 0.075, fGlove=1.0 if keeper else 0.0, sleeveX=0.375 if keeper else 0.275)
    setcol(hm, hair); setcol(nm, C[nc]); setcol(BOOTMAT, BOOTS[i % len(BOOTS)])

TEST = "test" in ONLY
for pose in ("players", "back"):
    if ONLY and pose not in ONLY: continue
    for style in range(3):
        body, k, hm, nm = setup(style)
        if pose == "players":
            studio(); camera((1.15, -4.5, 1.15), (0, 0, 0.88), 80)
        else:
            studio(True); camera((0, 6, 1.0), (0, 0, 1.0), ortho=2.4)
        for i, (kn, num, sk, hr, st) in enumerate(PLAYERS):
            if st != style: continue
            t = (kn,) + KIT[kn]
            if TEST and i not in (16, 18, 22): continue
            for o in [o for o in bpy.data.objects if o.name.startswith("N")]: bpy.data.objects.remove(o, do_unlink=True)
            apply(k, hm, nm, t, i, skin_i=sk, hair_i=hr)
            if pose == "back": number_mesh(body, num, "back", nm, 1.2, 0.24)
            else: number_mesh(body, num, 0.085, nm, 1.29, 0.07)
            render("%s_%02d.png" % ("player" if pose == "players" else "back", i), 480, 640)

if not ONLY or "keeper" in ONLY:
    body, k, hm, nm = setup(1, keeper=True)
    apply(k, hm, nm, ("keeper", "sleeves", "navy", "sky", "navy", "navy", "yellow"), 1, keeper=True)
    number_mesh(body, "1", 0.085, nm, 1.29, 0.07)
    studio(); camera((0, -6, 1.0), (0, 0, 1.0), ortho=2.4)
    render("keeper.png", 600, 600)
