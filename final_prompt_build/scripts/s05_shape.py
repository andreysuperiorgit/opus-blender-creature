"""Stage 5: shape. Rebuild the body from parts.json, boolean cuts (mouth, nostril slits,
ear conchae, navel) with remove-doubles + consistent normals after each, local smoothing
of the cut rims, then separate teeth / spines / nails sunk into the body with a 'bone'
tag for rig parenting. Renders steps/05_shape.png and 06_subdiv.png, saves tmp/shape.blend."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import numpy as np
import body as bodymod
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

TAG = os.environ.get("PW_TAG", "")
parts = load_parts()
J = parts["joints"]
reset_scene()
body, prims = bodymod.make_body(parts, voxel=float(os.environ.get('PW_VOXEL', '0.003')))
me = body.data
dg = bpy.context.evaluated_depsgraph_get()


def bvh():
    return BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())


def cast(tree, o_cm, d):
    hit = tree.ray_cast(Vector(o_cm) * CM, Vector(d).normalized(), 1.0)
    return hit  # (loc, normal, index, dist)


T = bvh()
T0 = T


def front_y_at(x, z):
    h = T0.ray_cast(Vector((x, -40.0, z)) * CM, Vector((0, 1, 0)), 1.0)
    return h[0].y / CM if h[0] else None
# ---------------------------------------------------------------- measurements before cutting
mc = Vector(J["mouth_c"])
RX, RZ, RY = 5.6, 1.7, 4.0
mouth_front = {}
for xs in np.linspace(-RX, RX, 41):
    h = cast(T, (xs, -40.0, mc.z), (0, 1, 0))
    mouth_front[round(float(xs), 3)] = h[0].y / CM if h[0] else None
yf0 = mouth_front[0.0]
log("mouth front y at centre %.2f cm" % yf0)


def front_y(x):
    ks = sorted(mouth_front.keys(), key=lambda k: abs(k - x))
    for k in ks:
        if mouth_front[k] is not None: return mouth_front[k]
    return yf0


def frown(x):            # wide grin: corners pulled back (dy) and very slightly up
    u = (x / RX) ** 2
    return -0.15 * u, 1.7 * u


# ---------------------------------------------------------------- cutters
def make_cutter(name, c, r, dirv=None, side=None, warp=None):
    ob = mesh_ellipsoid(name, c, r, dirv, side, seg=48, rings=24)
    if warp:
        for v in ob.data.vertices:
            v.co = warp(v.co)
    return ob


def apply_boolean(cut, label):
    md = body.modifiers.new("bool_" + label, 'BOOLEAN')
    md.operation = 'DIFFERENCE'; md.object = cut
    used = None
    for solver in ('MANIFOLD', 'EXACT'):
        try:
            md.solver = solver; used = solver; break
        except Exception:
            continue
    bpy.context.view_layer.objects.active = body
    nv0 = len(body.data.vertices)
    bpy.ops.object.modifier_apply(modifier=md.name)
    bm = bmesh.new(); bm.from_mesh(body.data)
    rd = bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)   # normals_make_consistent
    bm.to_mesh(body.data); bm.free()
    body.data.update()
    log("boolean %-10s solver %s verts %d -> %d" % (label, used, nv0, len(body.data.vertices)))


cuts = []
mz = mc.z


def mouth_warp(co):
    x = co.x / CM
    dz, dy = frown(x)
    return Vector((co.x, co.y + dy * CM, co.z - dz * CM))


cm_center = (0.0, yf0 + RY - 1.05, mz)
cutM = make_cutter("CUT-mouth", cm_center, (RX, RY, RZ), warp=mouth_warp)
cuts.append(("mouth", cutM))
# nostril slits on the nose tip
for sx in (1, -1):
    h = cast(T, (0.55 * sx, -40.0, mc.z + 4.8), (0, 1, 0))
    p = h[0] / CM + Vector((0, 0.18, 0))
    cutN = make_cutter("CUT-nostril", p, (0.13, 0.45, 0.34), dirv=(0.35 * sx, 0, 1), side=(1, 0, 0))
    cuts.append(("nostril", cutN))
# ear conchae near the root (front face)
ax = parts["ear_axes"]; ea, eb, et = Vector(ax["a"]), Vector(ax["b"]), Vector(ax["t"])
for sx in (1, -1):
    root = Vector(J["ear_root"])
    a_, b_, t_ = ea.copy(), eb.copy(), et.copy()
    if sx < 0:
        root.x = -root.x
        for v_ in (a_, b_, t_): v_.x = -v_.x
    c = root + a_ * 2.2 + b_ * 0.3 + t_ * 0.8
    cutE = make_cutter("CUT-concha", c, (1.0, 0.65, 1.4), dirv=a_, side=b_)
    cuts.append(("concha", cutE))
# navel
h = cast(T, (0, 0.0, J.get("navel_z", [91.0])[0] if isinstance(J.get("navel_z"), list) else 91.0), (0, -1, 0))
nav = h[0] / CM + Vector((0, 0.12, 0.0))
cutV = make_cutter("CUT-navel", nav, (0.42, 0.5, 0.55))
cuts.append(("navel", cutV))

proxy = body.copy(); proxy.data = body.data.copy(); proxy.name = "GEO-proxy"; proxy.data.name = "GEO-proxy"
bpy.context.scene.collection.objects.link(proxy)
proxy.hide_render = True; proxy.hide_viewport = True
pre_co = np.array([v.co[:] for v in body.data.vertices])
pre_gid = np.zeros(len(pre_co), np.int32); body.data.attributes["group_id"].data.foreach_get("value", pre_gid)
pre_pid = np.zeros(len(pre_co), np.int32); body.data.attributes["prim_id"].data.foreach_get("value", pre_pid)
for label, cut in cuts:
    apply_boolean(cut, label)

# ---------------------------------------------------------------- restore region attributes
kd = KDTree(len(pre_co))
for i, p in enumerate(pre_co): kd.insert(p, i)
kd.balance()
me = body.data
co = np.array([v.co[:] for v in me.vertices])
idx = np.array([kd.find(p)[1] for p in co])
for nm, src in (("group_id", pre_gid), ("prim_id", pre_pid)):
    if nm in me.attributes: me.attributes.remove(me.attributes[nm])
    a = me.attributes.new(nm, 'INT', 'POINT'); a.data.foreach_set("value", src[idx].astype(np.int32))


# ---------------------------------------------------------------- local smoothing of cut rims, mouth mask
def inside_ellipsoid(P, c, r, R=None, warp_inv=None):
    q = (P - np.array(c) * CM) / (np.array(r) * CM)
    return (q ** 2).sum(1)


Pm = co.copy()
xcm = Pm[:, 0] / CM
dz, dy = frown(xcm)
Pm_unwarp = Pm.copy(); Pm_unwarp[:, 1] -= dy * CM; Pm_unwarp[:, 2] += dz * CM
dM = inside_ellipsoid(Pm_unwarp, cm_center, (RX, RY, RZ))
mouth_v = dM < 1.06
rim_v = (dM > 0.75) & (dM < 1.6)
bm = bmesh.new(); bm.from_mesh(me)
bm.verts.ensure_lookup_table()
sel = [bm.verts[i] for i in np.nonzero(rim_v)[0]]
for _ in range(4):
    bmesh.ops.smooth_vert(bm, verts=sel, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
dV = inside_ellipsoid(co, nav, (0.42, 0.5, 0.55))
sel = [bm.verts[i] for i in np.nonzero((dV > 0.6) & (dV < 2.5))[0]]
for _ in range(2):
    bmesh.ops.smooth_vert(bm, verts=sel, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
bm.to_mesh(me); bm.free()
a = me.attributes.new("mouth", 'FLOAT', 'POINT'); a.data.foreach_set("value", mouth_v.astype(np.float32))
zc_ = Pm_unwarp[:, 2] / CM - mz
gum_v = mouth_v & (np.abs(zc_) > RZ * 0.5) & (Pm_unwarp[:, 1] / CM < cm_center[1] - RY * 0.35)
a = me.attributes.new("gum", 'FLOAT', 'POINT'); a.data.foreach_set("value", gum_v.astype(np.float32))
for o in [c for _, c in cuts]:
    bpy.data.objects.remove(o)
for p in me.polygons: p.use_smooth = True
log("body after shape: verts", len(me.vertices), "faces", len(me.polygons))


# ---------------------------------------------------------------- accessory geometry
def cone(bm, base, d, L, r, curve=None, flat=1.0, side=None, segs=8, rings=4, taper=0.85):
    d = Vector(d).normalized()
    s = Vector(side) if side is not None else (Vector((1, 0, 0)) if abs(d.x) < 0.9 else Vector((0, 1, 0)))
    x = (s - d * s.dot(d)).normalized(); y = d.cross(x)
    cv = Vector(curve) if curve is not None else Vector((0, 0, 0))
    ringv = []
    for k in range(rings):
        t = k / rings
        rr = r * (1 - t) ** taper
        cen = base + d * (L * t) + cv * (L * t * t)
        ringv.append([bm.verts.new(cen + (x * math.cos(a) * flat + y * math.sin(a)) * rr)
                      for a in [2 * math.pi * i / segs for i in range(segs)]])
    tip = bm.verts.new(base + d * L + cv * L)
    bot = bm.verts.new(base - d * r * 0.3)
    for k in range(rings - 1):
        for i in range(segs):
            bm.faces.new((ringv[k][i], ringv[k][(i + 1) % segs], ringv[k + 1][(i + 1) % segs], ringv[k + 1][i]))
    for i in range(segs):
        bm.faces.new((ringv[-1][i], ringv[-1][(i + 1) % segs], tip))
        bm.faces.new((ringv[0][(i + 1) % segs], ringv[0][i], bot))


def finish(bm, name, bone):
    m = bpy.data.meshes.new(name)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(m); bm.free()
    for p in m.polygons: p.use_smooth = True
    ob = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(ob)
    ob["bone"] = bone
    return ob


acc = []
# teeth: needles rooted in the actual cut mouth: for each tooth a ray goes from inside the
# opening up (upper row) or down (lower row) to the gum wall; base sunk 5 mm into it
rng = random.Random(7)
bm = bmesh.new()
nt = 0
TC = bvh()
miss = 0
for row, n, sign in (("upper", 19, -1), ("lower", 17, 1)):  # pass 5: many thin teeth
    span = 4.7 if row == "upper" else 4.3
    for i in range(n):
        x = -span + 2 * span * (i + 0.5) / n + rng.uniform(-0.08, 0.08)
        dz_, dy_ = frown(x)
        # analytic gum wall of the (warped) mouth cutter just behind the lip line
        yq = front_y(x) + 0.45
        yl = yq - (cm_center[1] + dy_)
        sq = 1 - (x / RX) ** 2 - (yl / RY) ** 2
        if sq < 0.04:
            miss += 1; continue
        zr = RZ * math.sqrt(sq)
        wall = Vector((x, yq, mz - dz_ - sign * zr))
        vis = (1.6 if abs(x) < 1.8 else 1.25 if abs(x) < 3.0 else 0.9) * rng.uniform(0.6, 1.4) * (1.0 if sign < 0 else 0.85)
        sunk = 0.5
        L = vis + sunk
        base = (wall + Vector((0, 0.05, -sign * sunk))) * CM
        d = Vector((rng.uniform(-0.16, 0.16), -0.18 + rng.uniform(-0.1, 0.1), float(sign)))
        r = (0.12 if vis > 1.2 else 0.10) * CM
        cone(bm, base, d, L * CM, r * (0.8 + 0.25 * vis / 2.0), curve=Vector((0, 0.16 + 0.06 * rng.random(), 0)) * CM, segs=8, taper=1.15)
        nt += 1
log("teeth rays missed", miss)
acc.append(finish(bm, "GEO-teeth", "head"))
log("teeth", nt)

# spines: ray-cast onto the dorsal midline (head crest, neck, back)
T = bvh()
spine_specs = []
hc = Vector((0, -13.0, 143.8))
for i in range(12):
    phi = math.radians(80 + i * 9.0)  # pass 5: small spines along the BACK of the head
    d = Vector((0, -math.cos(phi), math.sin(phi)))
    tang = Vector((0, math.sin(phi), math.cos(phi)))
    spine_specs.append(("head", hc, d, tang, 1.2 + 1.8 * i / 11, 0.15 + 0.06 * i / 11))
path = [Vector(J["neck_top"]) + Vector((0, 1.0, 1.5)), Vector(J["neck_base"]), Vector(J["spine2"]), Vector(J["spine1"]),
        Vector((0, 1.8, 89.0))]
lens = [(6, "neck", 5.6, 8.0, 0.30, 0.36), (8, "spine_02", 7.6, 4.0, 0.32, 0.24), (7, "spine_01", 3.4, 1.8, 0.22, 0.16)]
seg_pts = []
for si, (n, bone, l0, l1, r0, r1) in enumerate(lens):
    a, b = path[si] if si == 0 else path[si], path[si + 1]
    if si == 2:
        a, b = path[3], path[4]
    if si == 1:
        a, b = path[1], path[3]
    for k in range(n):
        t = (k + 0.5) / n
        o = a.lerp(b, t)
        ax_ = (b - a).normalized()
        back = Vector((0, 1, 0)); back = (back - ax_ * back.dot(ax_)).normalized()
        spine_specs.append((bone, o, back, ax_, l0 + (l1 - l0) * t, r0 + (r1 - r0) * t))
extra = []
for bone, o, d, tang, L, r in spine_specs:
    if bone in ("neck", "spine_02"):
        for sx in (1, -1):
            dd = (d + Vector((0.5 * sx, 0, 0))).normalized()
            extra.append((bone, o + Vector((1.3 * sx, 0, 0)), dd, tang, L * 0.8, r * 0.85))
spine_specs += extra[::2]
groups_sp = {}
for bone, o, d, tang, L, r in spine_specs:
    h = cast(T, o, d)
    if h[0] is None: continue
    nrm = h[1]
    p = h[0] - nrm * 0.008                      # sunk 8 mm
    if bone == "head":
        sweep = (nrm + tang * 0.55).normalized()
        bname = "head"
    else:
        # sweep toward the head-end (up) then back: spines lean upward/backward
        sweep = (nrm * 1.0 - tang * 0.15).normalized()
        bname = bone
    groups_sp.setdefault(bname, []).append((p, sweep, (L * 1.35 + 0.8) * CM, r * 2.4 * CM, tang))
nsp = 0
for bname, lst in groups_sp.items():
    bm = bmesh.new()
    for p, sweep, L, r, tang in lst:
        curve = (-tang if bname != "head" else tang) * 0.18
        cone(bm, p, sweep, L, r, curve=curve, segs=12, rings=6, taper=1.35); nsp += 1
    acc.append(finish(bm, "GEO-spines_" + bname, bname))
log("spines", nsp, {k: len(v) for k, v in groups_sp.items()})

# nails: pointed claws on fingers/thumb, rounded nails on toes
hf = parts["hand_frame"]; n_palm = Vector(hf["palm_normal"]); w_ac = Vector(hf["across"])
blob = {b["name"]: b for b in parts["blobs"]}
BCO = np.array([v.co[:] for v in body.data.vertices]) / CM


def mesh_tip(tip, prev, rad=1.1):
    """actual end of the digit in the mesh: furthest vertex along the digit axis near it"""
    d = (tip - prev).normalized()
    a = np.array(prev); dv = np.array(d)
    rel = BCO - a
    along = rel @ dv
    perp = np.linalg.norm(rel - along[:, None] * dv, axis=1)
    m = (perp < rad) & (along > -0.5) & (along < (tip - prev).length + 3.0)
    if not m.any():
        return tip
    return prev + d * float(along[m].max())
for sx, s in ((1, "L"), (-1, "R")):
    def M(v):
        return Vector((v[0] * sx, v[1], v[2]))
    bmF = bmesh.new(); bmT = bmesh.new(); bmTo = bmesh.new()
    for fname in ("finger_index", "finger_middle", "finger_ring", "thumb"):
        pts = blob[fname]["pts"]
        tip = M(pts[-1][:3]); prev = M(pts[-2][:3]); rr = pts[-1][3]
        tip = mesh_tip(tip, prev) - (tip - prev).normalized() * rr
        d = (tip - prev).normalized()
        dors = -M(n_palm)
        dors = (dors - d * dors.dot(d)).normalized()
        base = (tip - d * 0.9 + dors * (rr * 0.7)) * CM
        tgt = bmT if fname == "thumb" else bmF
        cone(tgt, base, (d - dors * 0.10), 2.2 * CM, 0.36 * CM, curve=-dors * 0.25 * CM, flat=0.45, side=dors.cross(d), segs=10)
    for k in range(3):
        pts = blob["toe%d" % k]["pts"]
        tip = M(pts[-1][:3]); prev = M(pts[-2][:3]); rr = pts[-1][3]
        tip = mesh_tip(tip, prev, 1.0) - (tip - prev).normalized() * rr
        d = (tip - prev).normalized()
        up = Vector((0, 0, 1)); up = (up - d * up.dot(d)).normalized()
        base = (tip - d * 0.9 + up * (rr * 0.85)) * CM
        cone(bmTo, base, d - up * 0.3, 1.9 * CM, 0.6 * CM, curve=-up * 0.2 * CM, flat=0.4, side=up.cross(d), segs=10)
    acc.append(finish(bmF, "GEO-nails_fingers." + s, "fingers." + s))
    acc.append(finish(bmT, "GEO-nail_thumb." + s, "hand." + s))
    acc.append(finish(bmTo, "GEO-nails_toes." + s, "toe." + s))
nverts = sum(len(o.data.vertices) for o in acc)
log("accessories", len(acc), "verts", nverts)

# ---------------------------------------------------------------- render
clay = mat_clay("MAT-clay", (0.66, 0.64, 0.61))
body.data.materials.append(clay)
for o in acc:
    o.data.materials.append(mat_clay("MAT-clay_acc", (0.75, 0.74, 0.72)))
setup_world(); make_backdrop()
cam = add_camera()
pts = bbox_pts([body])
c, d = frame_camera(cam, pts, 30, 4, 0.80)
setup_lights(c)
setup_render(960, 24, True)
bpy.ops.wm.save_as_mainfile(filepath=P("tmp", "shape%s.blend" % TAG))
if not TAG:
    render_to(P("steps", "05_shape.png"))
    sd = body.modifiers.new("subdiv", 'SUBSURF'); sd.levels = 1; sd.render_levels = 1
    log("subdiv render verts", mesh_stats(body))
    render_to(P("steps", "06_subdiv.png"))
    body.modifiers.remove(sd)
