import bpy, math, json, sys, os
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import OUT, setup_render, render_to

CAMS = os.path.join(os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")), "cams_v03.json")
STEPS = os.path.join(OUT, "steps")
sc = bpy.context.scene

# ---------------- scene reset ----------------
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
setup_render(sc)
bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'

# world
w = bpy.data.worlds.new("W") if not sc.world else sc.world
sc.world = w
try:
    w.use_nodes = True
except Exception:
    pass
bg = w.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (0.55, 0.555, 0.565, 1)
bg.inputs[1].default_value = 0.45

def link(o):
    sc.collection.objects.link(o)
    return o

def add_light(name, kind, loc, target, power, size=1.0):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = power
    if kind == 'AREA':
        ld.size = size
    o = link(bpy.data.objects.new(name, ld))
    o.location = loc
    d = Vector(target) - Vector(loc)
    o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return o

add_light("KEY", 'AREA', (-2.2, -2.6, 3.0), (0, 0, 0.8), 260, 2.0)
add_light("FILL", 'AREA', (2.5, -1.8, 1.5), (0, 0, 0.8), 70, 2.5)
add_light("RIM", 'AREA', (0.5, 3.0, 2.5), (0, 0, 1.0), 250, 1.5)

bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
floor = bpy.context.active_object
floor.name = "FLOOR"
floor.is_shadow_catcher = True

# cameras (transforms from cams_v03.json, parented to EMPTY-follow)
follow = link(bpy.data.objects.new("EMPTY-follow", None))
cams = json.load(open(CAMS))
for name, d in cams.items():
    cd = bpy.data.cameras.new(name)
    cd.lens = d["lens"]
    co = link(bpy.data.objects.new(name, cd))
    co.parent = follow
    co.location = d["loc"]
    co.rotation_euler = d["rot"]
sc.camera = bpy.data.objects["CAM-front34"]

# ---------------- materials ----------------
def new_mat(name):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    if b is None:
        b = nt.nodes.new("ShaderNodeBsdfPrincipled")
        outn = nt.nodes.get("Material Output") or nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(b.outputs[0], outn.inputs[0])
    return m, b

def principled(name, color, rough=0.5, sss=0.0, trans=0.0, spec=0.5):
    m, b = new_mat(name)
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Subsurface Weight"].default_value = sss
    b.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.25)
    b.inputs["Subsurface Scale"].default_value = 0.015
    b.inputs["Transmission Weight"].default_value = trans
    return m, b

CLAY, _ = principled("clay", (0.5, 0.5, 0.5), 0.6)
MOUTH_CLAY, _ = principled("mouth_clay", (0.08, 0.08, 0.08), 0.6)

SKIN, sb = principled("skin", (0.85, 0.81, 0.79), 0.45, sss=0.35)
nt = SKIN.node_tree
vor = nt.nodes.new("ShaderNodeTexVoronoi")
vor.feature = 'DISTANCE_TO_EDGE'
vor.inputs["Scale"].default_value = 14.0
ramp = nt.nodes.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].position = 0.0
ramp.color_ramp.elements[0].color = (0.66, 0.66, 0.80, 1)
ramp.color_ramp.elements[1].position = 0.03
ramp.color_ramp.elements[1].color = (0.86, 0.82, 0.80, 1)
nt.links.new(vor.outputs["Distance"], ramp.inputs[0])
nt.links.new(ramp.outputs[0], sb.inputs["Base Color"])
EAR, _ = principled("ear_skin", (0.90, 0.76, 0.74), 0.45, sss=0.5)
NOSE, _ = principled("nose", (0.85, 0.62, 0.62), 0.45, sss=0.3)
MOUTH, _ = principled("mouth", (0.18, 0.03, 0.04), 0.35)
TEETH, _ = principled("teeth", (0.92, 0.90, 0.84), 0.25)
SPINE, _ = principled("spines", (0.95, 0.95, 0.97), 0.15, trans=0.7)

# ---------------- 01 primitives ----------------
prims = []

def sph(loc, scale, rot=(0, 0, 0), seg=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, location=loc, rotation=rot, scale=scale)
    o = bpy.context.active_object
    prims.append(o)
    return o

def seg(p1, p2, r1, r2, v=16, caps=True):
    p1, p2 = Vector(p1), Vector(p2)
    d = p2 - p1
    bpy.ops.mesh.primitive_cone_add(vertices=v, radius1=r1, radius2=r2, depth=d.length,
                                    location=(p1 + p2) / 2, rotation=d.to_track_quat('Z', 'Y').to_euler())
    prims.append(bpy.context.active_object)
    if caps:
        sph(p1, (r1,) * 3, seg=16)
        sph(p2, (r2,) * 3, seg=16)

# torso
sph((0, -0.02, 1.03), (0.12, 0.085, 0.15), rot=(0.15, 0, 0))
sph((0, 0.0, 0.90), (0.075, 0.06, 0.09))
sph((0, 0.005, 0.79), (0.10, 0.07, 0.075))
seg((0, -0.03, 1.12), (0, -0.11, 1.25), 0.042, 0.03)
# head
sph((0, -0.10, 1.345), (0.08, 0.095, 0.095), rot=(-0.3, 0, 0))
sph((0, -0.175, 1.29), (0.055, 0.062, 0.045))
for s in (1, -1):
    # clavicle / shoulder
    seg((s * 0.04, -0.03, 1.12), (s * 0.17, 0.0, 1.12), 0.035, 0.036)
    # arm
    seg((s * 0.17, 0.0, 1.12), (s * 0.21, 0.03, 0.88), 0.031, 0.022)
    seg((s * 0.21, 0.03, 0.88), (s * 0.24, -0.02, 0.62), 0.023, 0.015)
    # hand
    sph((s * 0.245, -0.03, 0.565), (0.013, 0.034, 0.05))
    for fy in (-0.058, -0.038, -0.018, 0.002):
        k = (s * 0.248, fy, 0.52)
        m = (s * 0.252, fy - 0.004, 0.465)
        t = (s * 0.250, fy - 0.018, 0.425)
        seg(k, m, 0.0078, 0.0065, v=10)
        seg(m, t, 0.0065, 0.0045, v=10)
    seg((s * 0.238, -0.055, 0.56), (s * 0.228, -0.085, 0.505), 0.0085, 0.006, v=10)
    # leg
    seg((s * 0.08, 0.0, 0.77), (s * 0.085, -0.03, 0.47), 0.05, 0.032)
    sph((s * 0.085, -0.03, 0.47), (0.036,) * 3)
    seg((s * 0.085, -0.03, 0.47), (s * 0.09, 0.0, 0.07), 0.033, 0.021)
    # foot
    sph((s * 0.09, -0.06, 0.03), (0.035, 0.085, 0.028))
    sph((s * 0.09, 0.0, 0.035), (0.03,) * 3)
    for dx in (-0.028, -0.009, 0.009, 0.026):
        x = s * 0.09 + s * dx
        seg((x, -0.125, 0.022), (x + s * dx * 0.3, -0.20, 0.010), 0.0105, 0.0065, v=10)

for o in prims:
    o.data.materials.append(CLAY)
render_to(os.path.join(STEPS, "01_primitives.png"))

# ---------------- 02 join + voxel remesh ----------------
bpy.ops.object.select_all(action='DESELECT')
for o in prims:
    o.select_set(True)
bpy.context.view_layer.objects.active = prims[0]
bpy.ops.object.join()
body = bpy.context.active_object
body.name = "BODY"
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
body.data.remesh_voxel_size = 0.0045
bpy.ops.object.voxel_remesh()
sm = body.modifiers.new("smooth", 'SMOOTH')
sm.factor = 0.5
sm.iterations = 3
bpy.ops.object.modifier_apply(modifier="smooth")
bpy.ops.object.shade_smooth()
body.data.materials.clear()
body.data.materials.append(CLAY)
print("BODY VERTS", len(body.data.vertices))
render_to(os.path.join(STEPS, "02_joined.png"))

# ---------------- 03 head details ----------------
details = []  # (obj, bone, final_material)

def det(o, bone, mat):
    o.data.materials.append(CLAY if mat not in (MOUTH,) else MOUTH_CLAY)
    bpy.ops.object.shade_smooth()
    details.append((o, bone, mat))

for s in (1, -1):
    base = Vector((s * 0.072, -0.085, 1.335))
    d = Vector((s * 0.85, 0.30, 0.45)).normalized()
    bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=0.042, radius2=0.0, depth=0.12,
                                    location=base + d * 0.05, rotation=d.to_track_quat('Z', 'Y').to_euler(),
                                    scale=(0.14, 1.0, 1.0))
    det(bpy.context.active_object, "head", EAR)

bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, location=(0, -0.229, 1.278), scale=(0.040, 0.02, 0.022))
det(bpy.context.active_object, "head", MOUTH)
bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=6, location=(0, -0.222, 1.318), scale=(0.010, 0.008, 0.007))
det(bpy.context.active_object, "head", NOSE)
for row, (zb, sgn) in enumerate(((1.294, -1), (1.262, 1))):
    n = 8 if row == 0 else 7
    for i in range(n):
        u = -1 + 2 * i / (n - 1)
        x = 0.031 * u
        y = -0.246 + 0.012 * u * u
        L = 0.019 if abs(u) < 0.8 else 0.013
        rot = (0, 0, 0) if sgn > 0 else (math.pi, 0, 0)
        bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.0042, radius2=0.0, depth=L,
                                        location=(x, y, zb + sgn * L / 2), rotation=rot)
        det(bpy.context.active_object, "head", TEETH)

# spines via ray cast onto the back
def bone_for_z(z):
    if z > 1.24: return "head"
    if z > 1.12: return "neck"
    if z > 1.0: return "chest"
    if z > 0.88: return "spine"
    return "hips"

hits = []
for i in range(16):
    z = 1.30 - i * (1.30 - 0.86) / 15
    ok, loc, nrm, _ = body.ray_cast(Vector((0, 1.0, z)), Vector((0, -1, 0)))
    if ok:
        L = 0.03 + 0.05 * math.sin(math.pi * min(1, (1.30 - z) / 0.35)) if z > 0.95 else 0.03
        hits.append((loc, nrm, L))
for y in (-0.15, -0.115, -0.08, -0.045):
    ok, loc, nrm, _ = body.ray_cast(Vector((0, y, 2.0)), Vector((0, 0, -1)))
    if ok:
        hits.append((loc, nrm, 0.028))
for loc, nrm, L in hits:
    d = (nrm + Vector((0, 0.3, 0.55))).normalized()
    bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.0055, radius2=0.0, depth=L,
                                    location=loc - nrm * 0.004 + d * L / 2, rotation=d.to_track_quat('Z', 'Y').to_euler())
    det(bpy.context.active_object, bone_for_z(loc.z), SPINE)

render_to(os.path.join(STEPS, "03_head_details.png"))

# ---------------- 04 paint ----------------
body.data.materials.clear()
body.data.materials.append(SKIN)
for o, b, m in details:
    o.data.materials.clear()
    o.data.materials.append(m)
render_to(os.path.join(STEPS, "04_paint.png"))

# ---------------- 05 rig ----------------
ad = bpy.data.armatures.new("rig")
arm = link(bpy.data.objects.new("RIG", ad))
bpy.ops.object.select_all(action='DESELECT')
bpy.context.view_layer.objects.active = arm
arm.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
eb = ad.edit_bones

def B(name, h, t, parent=None, connect=False, deform=True):
    b = eb.new(name)
    b.head, b.tail, b.roll = h, t, 0
    if parent:
        b.parent = eb[parent]
        b.use_connect = connect
    b.use_deform = deform
    return b

B("root", (0, 0, 0), (0, -0.2, 0), deform=False)
B("hips", (0, 0, 0.76), (0, 0, 0.88), "root")
B("spine", (0, 0, 0.88), (0, -0.02, 1.0), "hips", True)
B("chest", (0, -0.02, 1.0), (0, -0.04, 1.13), "spine", True)
B("neck", (0, -0.04, 1.13), (0, -0.10, 1.24), "chest", True)
B("head", (0, -0.10, 1.24), (0, -0.12, 1.43), "neck", True)
for s, sfx in ((1, ".L"), (-1, ".R")):
    B("shoulder" + sfx, (s * 0.03, -0.03, 1.11), (s * 0.17, 0, 1.12), "chest")
    B("upperarm" + sfx, (s * 0.17, 0, 1.12), (s * 0.21, 0.03, 0.88), "shoulder" + sfx, True)
    B("forearm" + sfx, (s * 0.21, 0.03, 0.88), (s * 0.24, -0.02, 0.62), "upperarm" + sfx, True)
    B("hand" + sfx, (s * 0.24, -0.02, 0.62), (s * 0.248, -0.04, 0.43), "forearm" + sfx, True)
    B("thigh" + sfx, (s * 0.08, 0, 0.76), (s * 0.085, -0.03, 0.47), "hips")
    B("shin" + sfx, (s * 0.085, -0.03, 0.47), (s * 0.09, 0, 0.07), "thigh" + sfx, True)
    f = B("foot" + sfx, (s * 0.09, 0, 0.07), (s * 0.09, -0.17, 0.02), "shin" + sfx, True)
    f.use_inherit_rotation = False
bpy.ops.object.mode_set(mode='OBJECT')
print("BONES", len(ad.bones))

bpy.ops.object.select_all(action='DESELECT')
body.select_set(True)
arm.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.parent_set(type='ARMATURE_AUTO')
print("VGROUPS", len(body.vertex_groups))

bpy.context.view_layer.update()
for o, b, m in details:
    mw = o.matrix_world.copy()
    o.parent = arm
    o.parent_type = 'BONE'
    o.parent_bone = b
    bpy.context.view_layer.update()
    o.matrix_world = mw

# IK targets
tg = {}
for s, sfx in ((1, ".L"), (-1, ".R")):
    e = link(bpy.data.objects.new("IK_foot" + sfx, None))
    e.empty_display_size = 0.05
    e.location = (s * 0.09, 0, 0.07)
    tg[sfx] = e
    c = arm.pose.bones["shin" + sfx].constraints.new('IK')
    c.target = e
    c.chain_count = 2

# walk cycle: 30 frames, stride 0.6 m per cycle
CYC, STRIDE = 30, 0.6

def foot_pos(u):
    k = math.floor(u / CYC)
    r = u - k * CYC
    if r < CYC / 2:
        return -STRIDE * k - 0.15, 0.0
    s = (r - CYC / 2) / (CYC / 2)
    ss = s * s * (3 - 2 * s)
    return -STRIDE * k - 0.15 - STRIDE * ss, 0.06 * math.sin(math.pi * s)

def set_rot(pb, axis, ang, f):
    M = pb.bone.matrix_local.to_3x3()
    R = Matrix.Rotation(ang, 3, axis)
    pb.rotation_quaternion = (M.inverted() @ R @ M).to_quaternion()
    pb.keyframe_insert("rotation_quaternion", frame=f)

P = arm.pose.bones
for f in range(1, 62):
    t = f - 1
    p = (t % CYC) / CYC
    by = -STRIDE * t / CYC
    arm.location = (0, by, -0.05 - 0.012 * math.cos(4 * math.pi * p))
    arm.keyframe_insert("location", frame=f)
    follow.location = (0, by, 0)
    follow.keyframe_insert("location", frame=f)
    yl, ll = foot_pos(t)
    yr, lr = foot_pos(t - CYC / 2)
    tg[".L"].location = (0.09, yl, 0.07 + ll)
    tg[".R"].location = (-0.09, yr - STRIDE / 2, 0.07 + lr)
    tg[".L"].keyframe_insert("location", frame=f)
    tg[".R"].keyframe_insert("location", frame=f)
    c = math.cos(2 * math.pi * p)
    set_rot(P["hips"], 'Z', -0.08 * c, f)
    set_rot(P["chest"], 'Z', 0.10 * c, f)
    set_rot(P["head"], 'X', 0.03 * math.cos(4 * math.pi * p), f)
    set_rot(P["upperarm.L"], 'X', 0.35 * c, f)
    set_rot(P["upperarm.R"], 'X', -0.35 * c, f)
    set_rot(P["forearm.L"], 'X', -0.15 - 0.15 * (1 - c) / 2, f)
    set_rot(P["forearm.R"], 'X', -0.15 - 0.15 * (1 + c) / 2, f)

sc.frame_start, sc.frame_end = 1, 60

# step 05: posed frame, x-ray body with bone sticks
sc.frame_set(8)
bpy.context.view_layer.update()
XR, xb = principled("xray", (0.85, 0.81, 0.79), 0.5)
xn = XR.node_tree
mix = xn.nodes.new("ShaderNodeMixShader")
tr = xn.nodes.new("ShaderNodeBsdfTransparent")
outn = xn.nodes.get("Material Output")
mix.inputs[0].default_value = 0.55
xn.links.new(xb.outputs[0], mix.inputs[1])
xn.links.new(tr.outputs[0], mix.inputs[2])
xn.links.new(mix.outputs[0], outn.inputs[0])
BONEMAT, bb = principled("bonestick", (1.0, 0.45, 0.05), 0.4)
bb.inputs["Emission Color"].default_value = (1.0, 0.4, 0.05, 1)
bb.inputs["Emission Strength"].default_value = 6.0
body.data.materials[0] = XR
sticks = []
for pb in P:
    if not pb.bone.use_deform:
        continue
    h = arm.matrix_world @ pb.head
    t_ = arm.matrix_world @ pb.tail
    d = t_ - h
    bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=0.012, radius2=0.003, depth=d.length,
                                    location=(h + t_) / 2, rotation=d.to_track_quat('Z', 'Y').to_euler())
    st = bpy.context.active_object
    st.data.materials.append(BONEMAT)
    sticks.append(st)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=6, location=h, radius=0.016)
    st = bpy.context.active_object
    st.data.materials.append(BONEMAT)
    sticks.append(st)
render_to(os.path.join(STEPS, "05_rigged.png"))
for st in sticks:
    bpy.data.objects.remove(st, do_unlink=True)
body.data.materials[0] = SKIN
sc.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "scene.blend"))
print("BUILD DONE")
