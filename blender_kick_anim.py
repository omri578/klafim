# Blender 5.x: rig the realistic player, animate run-up + kick and keeper dives,
# render them from the exact stadium camera (Cycles + shadow catcher) as transparent frames.
# Run: blender -b --factory-startup -P blender_kick_anim.py -- [test] [kick] [keeper] [only=0,5]
import bpy, math, os, sys, json
from mathutils import Vector, Quaternion, Matrix
from mathutils.kdtree import KDTree

HERE = os.path.dirname(os.path.abspath(__file__))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FR = os.path.join(HERE, "anim_frames")
os.makedirs(FR, exist_ok=True)
# reuse the player builder (kits, shells, hair...) without running its renders
sys.argv = [sys.argv[0], "--", "none"]
exec(compile(open(os.path.join(HERE, "blender_realistic_players.py"), encoding="utf8").read(), "players", "exec"))
scene = bpy.context.scene

# ------------------------------------------------------------------ rig
def centroid(body, pred):
    pts = [v.co for v in body.data.vertices if pred(v.co)]
    return sum(pts, Vector()) / len(pts)

def build_rig(body):
    J = {}
    for s, side in ((1, "L"), (-1, "R")):
        leg = lambda zc, w=0.02: (lambda c: c.x * s > 0.02 and abs(c.z - zc) < w and abs(c.x) < 0.2)
        J["hip" + side] = centroid(body, leg(0.86)); J["hip" + side].z = 0.9
        J["knee" + side] = centroid(body, leg(0.48))
        J["ankle" + side] = centroid(body, leg(0.1)); J["ankle" + side].z = 0.085
        J["toe" + side] = J["ankle" + side] + Vector((s * 0.01, -0.15, -0.06))
        arm = lambda zc: (lambda c: c.x * s > 0.215 and abs(c.z - zc) < 0.02)
        J["sh" + side] = Vector((s * 0.17, 0.0, 1.37))
        J["elb" + side] = centroid(body, arm(1.08))
        J["wr" + side] = centroid(body, arm(0.84))
        J["hand" + side] = centroid(body, arm(0.74))
    ad = bpy.data.armatures.new("Rig"); arm_o = bpy.data.objects.new("Rig", ad); scene.collection.objects.link(arm_o)
    bpy.context.view_layer.objects.active = arm_o
    for o in bpy.context.selected_objects: o.select_set(False)
    arm_o.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = ad.edit_bones
    def bone(n, h, t, parent=None, connect=False):
        b = eb.new(n); b.head = h; b.tail = t; b.roll = 0
        if parent: b.parent = eb[parent]; b.use_connect = connect
        return b
    bone("root", (0, 0, 0.95), (0, 0, 1.06))
    bone("spine", (0, 0, 1.06), (0, 0, 1.38), "root", True)
    bone("head", (0, 0, 1.42), (0, 0, 1.74), "spine")
    for side in "LR":
        bone("thigh." + side, J["hip" + side], J["knee" + side], "root")
        bone("shin." + side, J["knee" + side], J["ankle" + side], "thigh." + side, True)
        bone("foot." + side, J["ankle" + side], J["toe" + side], "shin." + side, True)
        bone("upper." + side, J["sh" + side], J["elb" + side], "spine")
        bone("fore." + side, J["elb" + side], J["wr" + side], "upper." + side, True)
        bone("hand." + side, J["wr" + side], J["hand" + side], "fore." + side, True)
    bpy.ops.object.mode_set(mode="OBJECT")
    # skin the body with automatic (heat) weights
    for o in bpy.context.selected_objects: o.select_set(False)
    body.select_set(True); arm_o.select_set(True); bpy.context.view_layer.objects.active = arm_o
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    md = [m for m in body.modifiers if m.type == "ARMATURE"][0]
    body.modifiers.move(body.modifiers.find(md.name), 0)
    # copy weights to cloth/hair shells from the nearest body vertex
    kd = KDTree(len(body.data.vertices))
    for v in body.data.vertices: kd.insert(v.co, v.index)
    kd.balance()
    gnames = [g.name for g in body.vertex_groups]
    bw = [{body.vertex_groups[g.group].name: g.weight for g in v.groups} for v in body.data.vertices]
    for o in list(bpy.data.objects):
        if o.type != "MESH" or o == body: continue
        if o.name.startswith(("ShirtS", "ShortsS", "Hair")):
            for n in gnames: o.vertex_groups.new(name=n)
            for v in o.data.vertices:
                _, idx, _ = kd.find(v.co)
                for n, w in bw[idx].items(): o.vertex_groups[n].add([v.index], w, "REPLACE")
            o.parent = arm_o
            m = o.modifiers.new("arm", "ARMATURE"); m.object = arm_o; o.modifiers.move(len(o.modifiers) - 1, 0)
        elif ".eye." in o.name or o.name.startswith("Shoe"):
            bn = "head" if ".eye." in o.name else ("foot.L" if o.matrix_world.translation.x > 0 else "foot.R")
            mw = o.matrix_world.copy(); o.parent = arm_o; o.parent_type = "BONE"; o.parent_bone = bn
            o.matrix_world = mw
    return arm_o

def attach_number(arm_o, t, body):
    """Bake the number onto the shirt at rest, then skin it with the body's weights so it bends with the shirt."""
    bpy.context.view_layer.update()
    sw = t.modifiers.get("sw")
    if sw: sw.offset = 0.005
    for o in bpy.context.selected_objects: o.select_set(False)
    t.select_set(True); bpy.context.view_layer.objects.active = t
    for m in list(t.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    kd = KDTree(len(body.data.vertices))
    for v in body.data.vertices: kd.insert(v.co, v.index)
    kd.balance()
    for g in body.vertex_groups: t.vertex_groups.new(name=g.name)
    for v in t.data.vertices:
        acc = {}
        for co, idx, dist in kd.find_n(v.co, 4):
            w = 1.0 / max(dist, 1e-4)
            for g in body.data.vertices[idx].groups:
                n = body.vertex_groups[g.group].name; acc[n] = acc.get(n, 0) + g.weight * w
        tot = sum(acc.values()) or 1
        for n, wv in acc.items(): t.vertex_groups[n].add([v.index], wv / tot, "REPLACE")
    t.parent = arm_o
    m = t.modifiers.new("arm", "ARMATURE"); m.object = arm_o

# ------------------------------------------------------------------ posing helpers (character rest space: faces -Y, +X = his left)
def q(pb, axis, deg):
    local = (pb.bone.matrix_local.to_3x3().inverted() @ Vector(axis)).normalized()
    return Quaternion(local, math.radians(deg))
AX = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}
def set_pose(arm_o, frame, pose):
    for pb in arm_o.pose.bones:
        pb.rotation_mode = "QUATERNION"
        r = Quaternion()
        for a, d in pose.get(pb.name, []): r = r @ q(pb, AX[a], d)
        pb.rotation_quaternion = r
        pb.keyframe_insert("rotation_quaternion", frame=frame)
def key_obj(o, frame, loc, rot):
    o.location = loc; o.rotation_euler = rot
    o.keyframe_insert("location", frame=frame); o.keyframe_insert("rotation_euler", frame=frame)

# swing about X: + = backwards, - = forwards.  knee bend = + on shin.
def run_pose(ph, lean=12):
    s = math.sin(ph); c = math.cos(ph)
    def leg(sg):
        a = sg * s
        return {"thigh": [("X", -38 * a)], "shin": [("X", 25 + 55 * max(0.0, -a) + 25 * max(0.0, sg * c))], "foot": [("X", 10 * a)]}
    L, R = leg(1), leg(-1)
    return {"spine": [("X", lean), ("Z", 6 * s)], "head": [("X", -lean * 0.6)],
            "thigh.L": L["thigh"], "shin.L": L["shin"], "foot.L": L["foot"],
            "thigh.R": R["thigh"], "shin.R": R["shin"], "foot.R": R["foot"],
            "upper.L": [("Y", 28), ("X", 40 * s)], "fore.L": [("X", -75)],
            "upper.R": [("Y", -28), ("X", -40 * s)], "fore.R": [("X", -75)]}

KICK = [  # frame, pose   (right foot kicks; his right = -X rest side)
    (21, {"spine": [("X", 6), ("Z", -12)], "head": [("X", -4)], "thigh.L": [("X", -18)], "shin.L": [("X", 22)], "foot.L": [("X", 8)],
          "thigh.R": [("X", 48)], "shin.R": [("X", 105)], "foot.R": [("X", 30)],
          "upper.L": [("Y", -45), ("X", -15)], "fore.L": [("X", -30)], "upper.R": [("Y", -12), ("X", 25)], "fore.R": [("X", -60)]}),
    (23, {"spine": [("X", 2), ("Z", -6)], "thigh.L": [("X", -12)], "shin.L": [("X", 25)],
          "thigh.R": [("X", 5)], "shin.R": [("X", 80)], "foot.R": [("X", 35)],
          "upper.L": [("Y", -50), ("X", -10)], "fore.L": [("X", -25)], "upper.R": [("Y", -12), ("X", 10)], "fore.R": [("X", -55)]}),
    (24, {"spine": [("X", -4), ("Z", 0)], "thigh.L": [("X", -8)], "shin.L": [("X", 22)],
          "thigh.R": [("X", -38)], "shin.R": [("X", 22)], "foot.R": [("X", 40)],
          "upper.L": [("Y", -50), ("X", 0)], "fore.L": [("X", -20)], "upper.R": [("Y", -12), ("X", -10)], "fore.R": [("X", -50)]}),
    (27, {"spine": [("X", -10), ("Z", 8)], "thigh.L": [("X", -4)], "shin.L": [("X", 15)],
          "thigh.R": [("X", -85)], "shin.R": [("X", 8)], "foot.R": [("X", 30)],
          "upper.L": [("Y", -40), ("X", 20)], "fore.L": [("X", -30)], "upper.R": [("Y", -12), ("X", -35)], "fore.R": [("X", -60)]}),
    (32, {"spine": [("X", 6), ("Z", 4)], "thigh.L": [("X", -10)], "shin.L": [("X", 30)],
          "thigh.R": [("X", -25)], "shin.R": [("X", 45)], "foot.R": [("X", 10)],
          "upper.L": [("Y", -10), ("X", 10)], "fore.L": [("X", -50)], "upper.R": [("Y", -12), ("X", -10)], "fore.R": [("X", -60)]}),
]
BALL = Vector((0, -11.0))
START = Vector((-1.25, -14.9)); PLANT = Vector((-0.2, -11.42))

def animate_kick(arm_o):
    d = (PLANT - START).normalized(); yaw_run = math.atan2(d.x, -d.y); yaw_kick = math.radians(180 - 8)
    # frame 0: standing ready, waiting for the answer
    key_obj(arm_o, 0, (START.x - 0.1, START.y - 0.25, 0.0), (0, 0, yaw_run))
    set_pose(arm_o, 0, {"spine": [("X", 4)], "upper.L": [("Y", 32), ("X", -5)], "upper.R": [("Y", -32), ("X", -5)],
                        "fore.L": [("X", -15)], "fore.R": [("X", -15)], "thigh.L": [("X", -4)], "thigh.R": [("X", 6)], "shin.R": [("X", 8)]})
    for f in range(1, 22):
        t = (f - 1) / 20.0
        tt = t * (1.15 - 0.15 * t)  # slight deceleration
        p = START.lerp(PLANT, min(1.0, tt / 0.985))
        ph = (f - 1) / 7.0 * 2 * math.pi
        z = -0.02 + 0.035 * abs(math.sin(ph)) if f < 21 else -0.05
        yaw = yaw_run + (yaw_kick - yaw_run) * max(0.0, (f - 14) / 7.0)
        key_obj(arm_o, f, (p.x, p.y, z), (0, 0, yaw))
        if f < 21: set_pose(arm_o, f, run_pose(ph))
    for f, pose in KICK: set_pose(arm_o, f, pose)
    fwd = Vector((math.sin(yaw_kick), -math.cos(yaw_kick)))
    for f, adv, z in ((24, 0.08, -0.04), (27, 0.28, 0.0), (32, 0.6, -0.03)):
        p = PLANT + fwd * adv; key_obj(arm_o, f, (p.x, p.y, z), (0, 0, yaw_kick))

def keeper_ready():
    return {"spine": [("X", 18)], "head": [("X", -14)], "thigh.L": [("X", -30), ("Y", -8)], "shin.L": [("X", 45)], "foot.L": [("X", -15)],
            "thigh.R": [("X", -30), ("Y", 8)], "shin.R": [("X", 45)], "foot.R": [("X", -15)],
            "upper.L": [("Y", -10), ("X", -35)], "fore.L": [("X", -60)], "upper.R": [("Y", 10), ("X", -35)], "fore.R": [("X", -60)]}
def keeper_stretch(side):  # side: +1 dives to world +X (screen right)
    up = {"upper.L": [("Y", -150)], "fore.L": [("X", -10)], "upper.R": [("Y", 150)], "fore.R": [("X", -10)]}
    legs = {"thigh.L": [("Y", -15 * side), ("X", -10)], "shin.L": [("X", 20)], "thigh.R": [("Y", -15 * side), ("X", 5)], "shin.R": [("X", 30)]}
    d = {"spine": [("Y", -10 * side)], "head": [("Y", -8 * side)]}; d.update(up); d.update(legs); return d
def animate_keeper(arm_o, kind):
    base = Vector((0, 0.35, 0))
    set_pose(arm_o, 1, keeper_ready()); key_obj(arm_o, 1, (base.x, base.y, -0.12), (0, 0, 0))
    if kind == "up":
        set_pose(arm_o, 4, keeper_ready()); key_obj(arm_o, 4, (0, base.y, -0.2), (0, 0, 0))
        up = {"upper.L": [("Y", -165)], "upper.R": [("Y", 165)], "fore.L": [("X", -5)], "fore.R": [("X", -5)],
              "thigh.L": [("X", -10)], "shin.L": [("X", 35)], "thigh.R": [("X", 10)], "shin.R": [("X", 15)], "spine": [("X", -4)]}
        set_pose(arm_o, 10, up); key_obj(arm_o, 10, (0, base.y, 0.55), (0, 0, 0))
        set_pose(arm_o, 16, up); key_obj(arm_o, 16, (0, base.y, 0.25), (0, 0, 0))
        return
    s = 1 if kind == "right" else -1
    load = keeper_ready(); load["thigh.L"] = [("X", -40)]; load["shin.L"] = [("X", 60)]; load["thigh.R"] = [("X", -40)]; load["shin.R"] = [("X", 60)]
    set_pose(arm_o, 4, load); key_obj(arm_o, 4, (s * 0.15, base.y, -0.22), (0, math.radians(s * 12), 0))
    set_pose(arm_o, 9, keeper_stretch(s)); key_obj(arm_o, 9, (s * 1.25, base.y, 0.55), (0, math.radians(s * 62), 0))
    set_pose(arm_o, 13, keeper_stretch(s)); key_obj(arm_o, 13, (s * 1.75, base.y, 0.45), (0, math.radians(s * 78), 0))
    set_pose(arm_o, 16, keeper_stretch(s)); key_obj(arm_o, 16, (s * 1.95, base.y, 0.2), (0, math.radians(s * 88), 0))

# ------------------------------------------------------------------ stadium camera + lighting (matches stadium.png)
BORDER = (0.0, 0.68, 0.0, 0.78)
def stage_setup():
    sc = scene
    sc.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dev_type in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dev_type; prefs.get_devices()
                for d in prefs.devices: d.use = True
                sc.cycles.device = "GPU"; break
            except Exception: continue
    except Exception: pass
    sc.cycles.samples = 20; sc.cycles.use_denoising = True
    sc.render.film_transparent = True
    sc.render.use_persistent_data = True
    sc.render.use_border = True; sc.render.use_crop_to_border = False
    sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = BORDER
    for o in bpy.data.objects:
        for m in o.modifiers:
            if m.type == "SUBSURF": m.render_levels = 1
    print("CYCLES DEVICE", sc.cycles.device)
    sc.render.resolution_x = 1920; sc.render.resolution_y = 1080; sc.render.resolution_percentage = 60
    sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    for o in [o for o in bpy.data.objects if o.type in ("LIGHT", "CAMERA")]: bpy.data.objects.remove(o, do_unlink=True)
    w = bpy.data.worlds.new("SW"); sc.world = w; N, L = nodes_of(w)
    N["Background"].inputs[0].default_value = (0.04, 0.06, 0.13, 1); N["Background"].inputs[1].default_value = 1.0
    bpy.ops.object.light_add(type="SUN", location=(0, 0, 30)); sun = bpy.context.object
    sun.data.energy = 2.4; sun.rotation_euler = (math.radians(40), 0, math.radians(195)); sun.data.angle = math.radians(10)
    area((0, -10, 25), (0, -5, 0), 9000, 40, (1, 0.97, 0.92))
    area((0, -30, 12), (0, -8, 1), 6000, 30, (1, 0.97, 0.92))   # floodlights behind camera light the player's back
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, -8, 0)); g = bpy.context.object; g.name = "ShadowCatcher"
    g.is_shadow_catcher = True
    cam = camera((0, -19.5, 2.1), (0, 0, 1.6), 30)
    return cam

def render_seq(prefix, f0, f1):
    for f in range(f0, f1 + 1):
        scene.frame_set(f); scene.render.filepath = os.path.join(FR, "%s_%02d.png" % (prefix, f))
        bpy.ops.render.render(write_still=True)

TEST = "test" in ARGS
only = None
for a in ARGS:
    if a.startswith("only="): only = [int(x) for x in a[5:].split(",")]

if TEST or "kick" in ARGS or "idle" in ARGS:
    meta = {"fps": 30, "frames": 32, "contact": 24}
    for style in range(3):
        idx = [i for i, p in enumerate(PLAYERS) if p[4] == style and (only is None or i in only)]
        if not idx: continue
        body, k, hm, nm = setup(style)
        arm_o = build_rig(body)
        stage_setup()
        for i in idx:
            kn, num, sk, hr, st = PLAYERS[i]
            for o in [o for o in bpy.data.objects if o.name.startswith("N") and o.type == "MESH"]: bpy.data.objects.remove(o, do_unlink=True)
            apply(k, hm, nm, (kn,) + KIT[kn], i, skin_i=sk, hair_i=hr)
            key_obj(arm_o, 0, (0, 0, 0), (0, 0, 0)); scene.frame_set(0)
            arm_o.animation_data_clear()
            for pb in arm_o.pose.bones: pb.rotation_quaternion = Quaternion()
            arm_o.location = (0, 0, 0); arm_o.rotation_euler = (0, 0, 0); bpy.context.view_layer.update()
            t = number_mesh(body, num, "back", nm, 1.2, 0.24); attach_number(arm_o, t, body)
            animate_kick(arm_o)
            if "idle" in ARGS: render_seq("kick%02d" % i, 0, 0); continue
            if TEST: render_seq("kick%02d" % i, 1, 32) if "full" in ARGS else [render_seq("kick%02d" % i, f, f) for f in (1, 8, 15, 21, 24, 27, 32)]
            else: render_seq("kick%02d" % i, 1, 32)
    json.dump(meta, open(os.path.join(FR, "kick_meta.json"), "w"))

if "keeper" in ARGS:
    body, k, hm, nm = setup(1, keeper=True)
    apply(k, hm, nm, ("keeper", "sleeves", "navy", "sky", "navy", "navy", "yellow"), 1, keeper=True)
    arm_o = build_rig(body)
    BORDER = (0.3, 0.7, 0.3, 0.75)
    stage_setup()
    for kind in ("left", "right", "up"):
        arm_o.animation_data_clear()
        for pb in arm_o.pose.bones: pb.rotation_quaternion = Quaternion()
        arm_o.location = (0, 0, 0); arm_o.rotation_euler = (0, 0, 0)
        animate_keeper(arm_o, kind)
        render_seq("keeper_" + kind, 1, 16)
