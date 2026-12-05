"""Rig (26 deform bones) + procedural walk cycle with exact foot planting.
All bone poses are computed in armature space by our own FK/IK and keyed as
quaternion bases, so feet never slide (stance feet are fixed in world space)."""
import bpy, math
import numpy as np
from mathutils import Vector, Matrix, Quaternion
from mathutils.kdtree import KDTree

CM = 0.01
FPS = 30
CYCLE = 30
STRIDE = 0.95          # m per cycle (two steps)
HIP_DROP = 0.055       # crouch of the pelvis while walking (m)
STANCE_END = 0.62
STRIKE_PITCH = 14.0    # deg toes up at heel strike
TOEOFF_PITCH = 38.0    # deg heel up at toe-off

BONES = ["root", "hips", "spine_01", "spine_02", "neck", "head", "ear.L", "ear.R",
         "clavicle.L", "upperarm.L", "forearm.L", "hand.L", "fingers.L",
         "clavicle.R", "upperarm.R", "forearm.R", "hand.R", "fingers.R",
         "thigh.L", "shin.L", "foot.L", "toe.L", "thigh.R", "shin.R", "foot.R", "toe.R"]


def jv(J, name, mirror=False):
    p = list(J[name])
    if mirror: p[0] = -p[0]
    return Vector(p) * CM


def build_rig(parts, name="RIG-pale"):
    J = parts["joints"]
    arm = bpy.data.armatures.new(name)
    rig = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.edit_bones

    def bone(n, h, t, parent=None, connect=False, roll_z=None):
        b = eb.new(n); b.head = h; b.tail = t
        if parent: b.parent = eb[parent]; b.use_connect = connect
        if roll_z is not None: b.align_roll(Vector(roll_z))
        return b
    bone("root", Vector((0, 0, 0)), Vector((0, 0, 0.2)), roll_z=(0, -1, 0))
    bone("hips", jv(J, "pelvis_c"), jv(J, "spine1"), "root", roll_z=(0, -1, 0))
    bone("spine_01", jv(J, "spine1"), jv(J, "spine2"), "hips", True, roll_z=(0, -1, 0))
    bone("spine_02", jv(J, "spine2"), jv(J, "neck_base"), "spine_01", True, roll_z=(0, -1, 0))
    bone("neck", jv(J, "neck_base"), jv(J, "neck_top"), "spine_02", True, roll_z=(0, -1, 0))
    bone("head", jv(J, "neck_top"), jv(J, "head_top"), "neck", True, roll_z=(0, -1, 0))
    for s, m in (("L", False), ("R", True)):
        bone("ear." + s, jv(J, "ear_root", m), jv(J, "ear_tip", m), "head", roll_z=(0, -1, 0))
        bone("clavicle." + s, jv(J, "sternal_notch", m), jv(J, "shoulder", m), "spine_02", roll_z=(0, 0, 1))
        bone("upperarm." + s, jv(J, "shoulder", m), jv(J, "elbow", m), "clavicle." + s, True, roll_z=(0, -1, 0))
        bone("forearm." + s, jv(J, "elbow", m), jv(J, "wrist", m), "upperarm." + s, True, roll_z=(0, -1, 0))
        bone("hand." + s, jv(J, "wrist", m), jv(J, "knuckle_mid", m), "forearm." + s, True, roll_z=(0, -1, 0))
        bone("fingers." + s, jv(J, "knuckle_mid", m), jv(J, "finger_tip_mid", m), "hand." + s, True, roll_z=(0, -1, 0))
        bone("thigh." + s, jv(J, "hip_joint", m), jv(J, "knee", m), "hips", roll_z=(0, -1, 0))
        bone("shin." + s, jv(J, "knee", m), jv(J, "ankle", m), "thigh." + s, True, roll_z=(0, -1, 0))
        bone("foot." + s, jv(J, "ankle", m), jv(J, "ball", m), "shin." + s, True, roll_z=(0, 0, 1))
        bone("toe." + s, jv(J, "ball", m), jv(J, "toe_tip_mid", m), "foot." + s, True, roll_z=(0, 0, 1))
    bpy.ops.object.mode_set(mode='OBJECT')
    arm.bones["root"].use_deform = False
    for pb in rig.pose.bones:
        pb.rotation_mode = 'QUATERNION'
    arm.display_type = 'STICK'
    return rig


# ---------------------------------------------------------------- weights
ALLOWED = {
    "head": ["head", "neck"],
    "ear": ["ear.S", "head"],
    "neck": ["neck", "head", "spine_02", "clavicle.S"],
    "torso": ["hips", "spine_01", "spine_02", "neck", "clavicle.S", "upperarm.S", "thigh.S"],
    "arm": ["clavicle.S", "upperarm.S", "forearm.S", "hand.S", "spine_02"],
    "hand": ["forearm.S", "hand.S", "fingers.S"],
    "leg": ["hips", "thigh.S", "shin.S", "foot.S"],
    "foot": ["shin.S", "foot.S", "toe.S"],
}


def seg_dist(P, a, b):
    ab = b - a
    t = np.clip(((P - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1)


def bind(body, rig, auto=True):
    """automatic weights on the clean pre-boolean proxy (if present), region masking,
    then transfer to the final body (nearest face interpolated)"""
    proxy = bpy.data.objects.get("GEO-proxy")
    if proxy is None:
        return bind_one(body, rig, auto)
    proxy.hide_viewport = False
    W, defb = bind_one(proxy, rig, auto)
    for m in list(body.modifiers):
        if m.type in ('ARMATURE', 'DATA_TRANSFER'): body.modifiers.remove(m)
    body.vertex_groups.clear()
    for bn in defb:
        body.vertex_groups.new(name=bn)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = body; body.select_set(True)
    dt = body.modifiers.new("wt", 'DATA_TRANSFER')
    dt.object = proxy
    dt.use_vert_data = True
    dt.data_types_verts = {'VGROUP_WEIGHTS'}
    dt.vert_mapping = 'POLYINTERP_NEAREST'
    dt.layers_vgroup_select_src = 'ALL'
    dt.layers_vgroup_select_dst = 'NAME'
    body.parent = None
    bpy.ops.object.modifier_apply(modifier=dt.name)
    # normalise
    me = body.data
    idx = {g.index: g.name for g in body.vertex_groups}
    bad = 0
    for v in me.vertices:
        tot = sum(g.weight for g in v.groups)
        if tot < 1e-5:
            bad += 1; continue
        for g in v.groups:
            g.weight = g.weight / tot
    rigid_soles(body)
    body.parent = rig
    body.matrix_parent_inverse.identity()
    md = body.modifiers.new("Armature", 'ARMATURE'); md.object = rig
    # pass 3: corrective smooth on the limbs (not feet/hands, not below 12 cm) against sausage bulges
    gid = np.zeros(len(me.vertices), np.int32); me.attributes["group_id"].data.foreach_get("value", gid)
    groups = list(body["groups"])
    co = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    lim = ((gid == groups.index("arm")) | (gid == groups.index("leg"))) & (co[:, 2] > 0.12)
    vgc = body.vertex_groups.get("cs_limbs") or body.vertex_groups.new(name="cs_limbs")
    vgc.add(np.nonzero(lim)[0].tolist(), 1.0, 'REPLACE')
    cs = body.modifiers.new("CorrectiveSmooth", 'CORRECTIVE_SMOOTH')
    cs.vertex_group = "cs_limbs"; cs.iterations = 6; cs.factor = 0.5
    cs.rest_source = 'ORCO'; cs.smooth_type = 'LENGTH_WEIGHTED'; cs.use_only_smooth = False
    print("[rig] corrective smooth on", int(lim.sum()), "limb verts", flush=True)
    proxy.parent = None
    for m in list(proxy.modifiers): proxy.modifiers.remove(m)
    proxy.hide_viewport = True
    print("[rig] weights transferred from proxy, unweighted verts", bad, flush=True)
    return W, defb


def bind_one(body, rig, auto=True):
    """automatic weights, then mask weights by anatomical region (group_id attribute)"""
    for m in list(body.modifiers):
        if m.type == 'ARMATURE': body.modifiers.remove(m)
    body.vertex_groups.clear()
    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True); rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    ok = True
    if auto:
        try:
            bpy.ops.object.parent_set(type='ARMATURE_AUTO')
        except Exception as ex:
            print("[rig] auto weights failed:", ex); ok = False
    if not auto or not ok:
        body.parent = rig
        md = body.modifiers.new("Armature", 'ARMATURE'); md.object = rig
    me = body.data
    nv = len(me.vertices)
    co = np.zeros(nv * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    groups = list(body["groups"])
    gid = np.zeros(nv, np.int32); me.attributes["group_id"].data.foreach_get("value", gid)
    defb = [b.name for b in rig.data.bones if b.use_deform]
    W = np.zeros((nv, len(defb)))
    # read weights fast through vertex groups
    vg_index = {body.vertex_groups[n].index: i for i, n in enumerate(defb) if n in body.vertex_groups}
    for v in me.vertices:
        for g in v.groups:
            j = vg_index.get(g.group)
            if j is not None: W[v.index, j] = g.weight
    raw_auto_empty = int((W.sum(1) < 1e-6).sum())
    # mask
    mask = np.zeros_like(W, bool)
    side = np.where(co[:, 0] >= 0, "L", "R")
    for gi, gname in enumerate(groups):
        for s in ("L", "R"):
            sel = (gid == gi) & (side == s)
            for bn in ALLOWED[gname]:
                n = bn.replace(".S", "." + s)
                if n in defb: mask[sel, defb.index(n)] = True
    W *= mask
    # fallback for vertices without weight: nearest allowed bone segment
    empty = W.sum(1) < 1e-4
    heads = {b.name: np.array(b.head_local) for b in rig.data.bones}
    tails = {b.name: np.array(b.tail_local) for b in rig.data.bones}
    if empty.any():
        idx = np.nonzero(empty)[0]
        D = np.full((len(idx), len(defb)), 1e9)
        for j, bn in enumerate(defb):
            m = mask[idx, j]
            if m.any():
                D[m, j] = seg_dist(co[idx[m]], heads[bn], tails[bn])
        Wd = 1.0 / (D ** 4 + 1e-12)
        Wd[D > 1e8] = 0
        keep = np.argsort(-Wd, 1)[:, :2]
        Wk = np.zeros_like(Wd)
        rows = np.arange(len(idx))[:, None]
        Wk[rows, keep] = Wd[rows, keep]
        W[idx] = Wk / Wk.sum(1, keepdims=True)
    W /= W.sum(1, keepdims=True)
    if "head" in groups and "head" in defb:
        hi = defb.index("head")
        ish = gid == groups.index("head")
        fz = np.clip((co[:, 2] - 1.315) / 0.025, 0, 1); fy = np.clip((-co[:, 1] - 0.148) / 0.025, 0, 1)
        f = np.maximum(fz, fy); f = f * f * (3 - 2 * f); f[~ish] = 0
        one = np.zeros_like(W); one[:, hi] = 1.0
        W = W * (1 - f[:, None]) + one * f[:, None]   # soft transition: rigid face, blended under the jaw
    # rigid regions: toes beyond the nail line, finger tips
    body.vertex_groups.clear()
    vgs = [body.vertex_groups.new(name=bn) for bn in defb]
    for j, vg in enumerate(vgs):
        nz = np.nonzero(W[:, j] > 1e-3)[0]
        # group by rounded weight for speed
        wv = W[nz, j]
        for val in np.unique(np.round(wv, 3)):
            ids = nz[np.round(wv, 3) == val].tolist()
            vg.add(ids, float(val), 'REPLACE')
    print("[rig] bind: auto_ok", ok, "verts without auto weight", raw_auto_empty, "fallback", int(empty.sum()), flush=True)
    return W, defb


# ---------------------------------------------------------------- walk math
def smooth(x):
    x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)


def smoother(x):
    x = min(max(x, 0.0), 1.0); return x * x * x * (x * (x * 6 - 15) + 10)


def rot_about(pivot, axis, ang_deg):
    R = Matrix.Rotation(math.radians(ang_deg), 4, Vector(axis).normalized())
    return Matrix.Translation(pivot) @ R @ Matrix.Translation(-pivot)


MIRROR = Matrix.Diagonal((-1, 1, 1, 1))


def Qw(axis, deg):
    return Matrix.Rotation(math.radians(deg), 4, axis if isinstance(axis, str) else Vector(axis))


def mirror_rot(R):
    return MIRROR @ R @ MIRROR


class Walker:
    def __init__(self, rig, body, parts):
        self.rig = rig; self.body = body; self.parts = parts
        self.rest = {b.name: b.matrix_local.copy() for b in rig.data.bones}
        self.parent = {b.name: (b.parent.name if b.parent else None) for b in rig.data.bones}
        self.len = {b.name: b.length for b in rig.data.bones}
        J = parts["joints"]
        self.foot = {}
        me = body.data
        nv = len(me.vertices)
        co = np.zeros(nv * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
        groups = list(body["groups"])
        gid = np.zeros(nv, np.int32); me.attributes["group_id"].data.foreach_get("value", gid)
        self.gid = gid; self.groups = groups; self.co = co
        for s, m in (("L", 1), ("R", -1)):
            heel = jv(J, "heel", m < 0); ball = jv(J, "ball", m < 0); ankle = jv(J, "ankle", m < 0)
            fwd = Vector((ball.x - heel.x, ball.y - heel.y, 0)).normalized()
            lat = fwd.cross(Vector((0, 0, 1)))
            selside = (co[:, 0] * m > 0)
            sole = selside & ((gid == groups.index("foot")) | ((gid == groups.index("leg")) & (co[:, 2] < 0.12)))
            pts = co[sole]
            heel_pt = Vector(pts[np.argmax(pts @ np.array(-fwd))])   # rear-most sole point
            heel_pt.z = 0
            ball_pt = Vector((ball.x, ball.y, 0.0))
            sidx = np.nonzero(sole)[0]
            gi_f = body.vertex_groups["foot." + s].index; gi_t = body.vertex_groups["toe." + s].index
            wt = np.zeros(len(sidx))
            for ii, vi in enumerate(sidx):
                wf_ = 0.0; wt_ = 0.0
                for g in me.vertices[int(vi)].groups:
                    if g.group == gi_f: wf_ = g.weight
                    elif g.group == gi_t: wt_ = g.weight
                wt[ii] = wt_ / (wf_ + wt_) if (wf_ + wt_) > 1e-6 else 0.0
            self.foot[s] = dict(heel=heel, ball=ball, ankle=ankle, fwd=fwd, lat=lat, sole=pts, wtoe=wt,
                                heel_pt=heel_pt, ball_pt=ball_pt,
                                toe_mask=((pts - np.array(ball)) @ np.array(fwd)) > 0.0)
        self.L1 = {s: self.len["thigh." + s] for s in "LR"}
        self.L2 = {s: self.len["shin." + s] for s in "LR"}
        self.log = []

    # rigid foot transform for phase p (0 = heel strike) and plant offset
    def foot_T(self, s, t):
        f = self.foot[s]
        off = 0.0 if s == "L" else 0.5
        tc = t - off
        c = math.floor(tc)
        p = tc - c
        def plant(ci):
            return Vector((0, -STRIDE * (ci + off) - 0.30 * STRIDE + self.plant_bias, 0))
        def stance_T(ci, pp):
            D = Matrix.Translation(plant(ci))
            if pp < 0.08:
                th = STRIKE_PITCH * (1 - smooth(pp / 0.08))
                T = D @ rot_about(f["heel_pt"], f["lat"], th); toe = 0.0
            elif pp < 0.40:
                T = D; th = 0.0; toe = 0.0
            else:
                u = (pp - 0.40) / (STANCE_END - 0.40)
                th = -TOEOFF_PITCH * smooth(u)
                T = D @ rot_about(f["ball_pt"], f["lat"], th); toe = -th
            return T, th, toe
        if p < STANCE_END:
            T, th, toe = stance_T(c, p)
            T = self.ground(s, T, toe, contact=True)
            return T, th, toe, "stance", p
        u = (p - STANCE_END) / (1 - STANCE_END)
        T0, th0, toe0 = stance_T(c, STANCE_END - 1e-6)
        T0 = self.ground(s, T0, toe0, True)
        T1, th1, toe1 = stance_T(c + 1, 0.0)
        T1 = self.ground(s, T1, 0.0, True)
        A0 = T0 @ f["ankle"]; A1 = T1 @ f["ankle"]
        k = smoother(u)
        A = A0.lerp(A1, k)
        A.z = A0.z + (A1.z - A0.z) * u + self.lift * math.sin(math.pi * min(1, u ** 0.62)) ** 1.0
        # foot pitch: from toe-off to dorsiflexed strike, flat around mid swing
        th = th0 + (th1 - th0) * smooth(u ** 0.9)
        toe = toe0 * (1 - smooth(u / 0.35)) - 10.0 * math.sin(math.pi * smooth((u - 0.2) / 0.7)) * (u > 0.2)
        T = Matrix.Translation(A) @ Matrix.Rotation(math.radians(th), 4, f["lat"]) @ Matrix.Translation(-f["ankle"])
        return T, th, toe, "swing", u

    def sole_world(self, s, T, toe):
        f = self.foot[s]
        P = f["sole"].copy()
        if abs(toe) > 1e-6:
            Rt = np.array(rot_about(f["ball"], f["lat"], toe))
            Pt = P @ Rt[:3, :3].T + Rt[:3, 3]
            w = f["wtoe"][:, None]
            P = P * (1 - w) + Pt * w
        M = np.array(T)
        return P @ M[:3, :3].T + M[:3, 3]

    def ground(self, s, T, toe, contact):
        z = self.sole_world(s, T, toe)[:, 2].min()
        return Matrix.Translation((0, 0, -z)) @ T

    # ---------------------------------------------------------------- full pose
    def pose(self, t, stand=False):
        """returns dict bone -> basis Matrix (4x4) and pose matrices"""
        rest, par = self.rest, self.parent
        p = t % 1.0
        tw = 2 * math.pi
        basis = {}
        posem = {}

        def fk(b, Rw=None, side_mirror=False):
            R0 = rest[b].to_3x3().to_4x4()
            if Rw is None: Rw = Matrix.Identity(4)
            if side_mirror: Rw = mirror_rot(Rw)
            B = R0.inverted() @ Rw @ R0
            basis[b] = B
            pp = par[b]
            posem[b] = (posem[pp] @ rest[pp].inverted() @ rest[b] @ B) if pp else (rest[b] @ B)

        def set_pose(b, M):
            pp = par[b]
            base = (posem[pp] @ rest[pp].inverted() @ rest[b]) if pp else rest[b]
            basis[b] = base.inverted() @ M
            posem[b] = M

        # root moves at constant speed
        A = 0.0 if stand else 1.0
        set_pose("root", Matrix.Translation((0, -STRIDE * t * A, 0)) @ rest["root"])
        # hips
        bob = -0.017 * math.cos(2 * tw * (p - 0.30)) * A
        sway = 0.022 * math.cos(tw * (p - 0.30)) * A
        yaw = -7.0 * math.cos(tw * p) * A
        roll = -4.0 * math.cos(tw * (p - 0.30)) * A
        lean = 9.0
        Rh = Qw('Z', yaw) @ Qw('Y', roll) @ Qw('X', lean)
        h0 = rest["hips"].translation
        hp = Vector((sway, (-STRIDE * t - 0.012 * math.sin(2 * tw * (p - 0.1))) * A, h0.z - (HIP_DROP if A else 0.03) + bob)) + Vector((h0.x, h0.y, 0))
        set_pose("hips", Matrix.Translation(hp) @ Rh @ rest["hips"].to_3x3().to_4x4())
        # spine counter-rotation, hunch
        cyaw = 6.0 * math.cos(tw * p) * A
        fk("spine_01", Qw('Z', -yaw * 0.5 + cyaw * 0.4) @ Qw('Y', -roll * 0.6) @ Qw('X', 3.0))
        fk("spine_02", Qw('Z', -yaw * 0.5 + cyaw * 0.6) @ Qw('Y', -roll * 0.3) @ Qw('X', 5.0 + 1.5 * math.cos(2 * tw * (p - 0.4))))
        # neck pushes forward, head counter-pitches and tilts as if listening
        fk("neck", Qw('Z', -cyaw * 0.5) @ Qw('X', 2.0 + (1 - A) * 4.0 + 2.0 * A * math.cos(2 * tw * (p - 0.38))))
        tilt = 9.0 + 3.0 * A * math.sin(tw * (p - 0.15)) + (1 - A) * 3.0
        scan = 7.0 * A * math.sin(tw * (p + 0.1)) - (1 - A) * 26.0
        # head orientation is set in world space (stabilised like a listening animal)
        fk("head", Matrix.Identity(4))
        hpos = posem["head"].translation.copy()
        pitch_h = (-21.0 + 2.5 * math.cos(2 * tw * (p - 0.45))) * A + (1 - A) * (-26.0)
        Wh = Qw('Z', scan) @ Qw('Y', -tilt) @ Qw('X', pitch_h)
        set_pose("head", Matrix.Translation(hpos) @ Wh @ rest["head"].to_3x3().to_4x4())
        # ears: delayed flap following the bob, slight asymmetry from the tilt
        ax = self.parts["ear_axes"]
        for s, m in (("L", False), ("R", True)):
            b_ax = Vector(ax["b"]); t_ax = Vector(ax["t"])
            flap = 9.0 * math.sin(2 * tw * (p - 0.30 - 0.12)) + (4.0 if s == "L" else -2.0)
            twist = 4.0 * math.sin(tw * (p - 0.25)) * (1 if s == "L" else -1)
            fk("ear." + s, Matrix.Rotation(math.radians(flap), 4, b_ax) @ Matrix.Rotation(math.radians(twist), 4, t_ax), m)
        # arms: loose dangling swing with lag down the chain
        for s, m, ph in (("L", False, 0.5), ("R", True, 0.0)):
            sw = math.cos(tw * (p - ph - 0.06)) * A
            sw2 = math.cos(tw * (p - ph - 0.14)) * A + (1 - A) * 0.3
            sw3 = math.cos(tw * (p - ph - 0.22)) * A
            fk("clavicle." + s, Qw('X', 2.5 * sw) @ Qw('Y', 3.0) @ Qw('Z', 2.0 * sw), m)
            fk("upperarm." + s, Qw('X', -17.0 * sw + 10.0) @ Qw('Z', 3.0 * sw) @ Qw('Y', 16.0 - (1 - A) * 3.0), m)
            fk("forearm." + s, Qw('X', -(14.0 + 10.0 * (0.5 + 0.5 * sw2))), m)
            fk("hand." + s, Qw('X', -6.0 * sw3 + 4.0) @ Qw('Y', -4.0), m)
            hf = self.parts["hand_frame"]
            curl_ax = Vector(hf["along"]).cross(Vector(hf["palm_normal"]))
            fk("fingers." + s, Matrix.Rotation(math.radians(12.0 + (1 - A) * 10.0 + 7.0 * A * math.cos(tw * (p - ph - 0.3))), 4, curl_ax), m)
        # legs
        info = {}
        for s in "LR":
            if stand:
                T, th, toe, phase, u = Matrix.Identity(4), 0.0, 0.0, 'stand', 0.0
            else:
                T, th, toe, phase, u = self.foot_T(s, t)
            f = self.foot[s]
            A = T @ f["ankle"]
            hipj = posem["hips"] @ rest["hips"].inverted() @ rest["thigh." + s].translation
            H = Vector(hipj)
            d = (A - H).length
            L1, L2 = self.L1[s], self.L2[s]
            ext = d / (L1 + L2)
            dd = min(d, (L1 + L2) * 0.9995)
            u_ = (A - H).normalized()
            fwdk = (T.to_3x3() @ f["fwd"]).normalized() + Vector((0.12 if s == "L" else -0.12, 0, 0))
            v_ = (fwdk - u_ * fwdk.dot(u_)).normalized()
            ca = (L1 * L1 + dd * dd - L2 * L2) / (2 * L1 * dd)
            sa = math.sqrt(max(0, 1 - ca * ca))
            K = H + (u_ * ca + v_ * sa) * L1
            A2 = H + u_ * dd
            for b, h_, t_ in (("thigh." + s, H, K), ("shin." + s, K, A2)):
                y = (t_ - h_).normalized()
                z = (v_ - y * v_.dot(y)).normalized()
                x = y.cross(z)
                M = Matrix((x, y, z)).transposed().to_4x4()
                M.translation = h_
                set_pose(b, M)
            set_pose("foot." + s, T @ rest["foot." + s])
            set_pose("toe." + s, T @ rot_about(f["ball"], f["lat"], toe) @ rest["toe." + s])
            info[s] = dict(ext=ext, phase=phase, u=u, th=th, toe=toe,
                           solemin=float(self.sole_world(s, T, toe)[:, 2].min()))
        return basis, posem, info

    def calibrate(self):
        """choose plant bias (fore/aft placement) and swing lift"""
        self.lift = 0.05
        best = None
        for bias in np.linspace(-0.08, 0.10, 37):
            self.plant_bias = float(bias)
            exts = [max(self.pose(f / CYCLE)[2][s]["ext"] for s in "LR") for f in range(CYCLE)]
            mx = max(exts)
            if best is None or mx < best[0]:
                best = (mx, bias)
        self.plant_bias = float(best[1])
        # lift: make mid-swing sole clearance >= 25 mm by the sole sample
        for lift in np.linspace(0.02, 0.10, 17):
            self.lift = float(lift)
            mins = []
            for f in range(CYCLE * 4):
                t = f / (CYCLE * 4)
                for s in "LR":
                    i = self.pose(t)[2][s]
                    if i["phase"] == "swing" and 0.15 < i["u"] < 0.85:
                        mins.append(i["solemin"])
            if min(mins) > 0.025:
                break
        print("[walk] plant_bias %.3f  max leg extension %.3f  lift %.3f  min swing clearance(sample) %.1f mm" %
              (self.plant_bias, best[0], self.lift, min(mins) * 1000), flush=True)

    def bake(self, frames=range(1, 62)):
        rig = self.rig
        prevq = {}
        for f in frames:
            t = (f - 1) / CYCLE
            basis, posem, info = self.pose(t)
            for b, B in basis.items():
                pb = rig.pose.bones[b]
                loc, q, sc = B.decompose()
                if b in prevq and q.dot(prevq[b]) < 0: q = -q
                prevq[b] = q
                pb.rotation_quaternion = q
                pb.keyframe_insert("rotation_quaternion", frame=f)
                if not rig.data.bones[b].use_connect:
                    pb.location = loc
                    pb.keyframe_insert("location", frame=f)
            self.log.append((f, info))
        act = rig.animation_data.action
        try:
            fcs = act.fcurves
        except Exception:
            fcs = []
            for layer in act.layers:
                for strip in layer.strips:
                    for cb in strip.channelbags:
                        fcs.extend(cb.fcurves)
        for fc in fcs:
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
        sc = bpy.context.scene
        sc.frame_start = 1; sc.frame_end = 60; sc.render.fps = FPS


def check_frames(body, rig, frames, groups):
    """per frame: min z of each foot's vertices, hand-thigh distance"""
    sc = bpy.context.scene
    me0 = body.data
    nv = len(me0.vertices)
    gid = np.zeros(nv, np.int32); me0.attributes["group_id"].data.foreach_get("value", gid)
    co0 = np.zeros(nv * 3); me0.vertices.foreach_get("co", co0); co0 = co0.reshape(-1, 3)
    sideL = co0[:, 0] > 0
    foot = gid == groups.index("foot")
    hand = gid == groups.index("hand")
    leg = (gid == groups.index("leg")) | ((gid == groups.index("torso")) & (co0[:, 2] < 0.85))
    res = []
    for f in frames:
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        oe = body.evaluated_get(dg)
        me = oe.to_mesh()
        co = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
        oe.to_mesh_clear()
        co = co @ np.array(body.matrix_world.to_3x3()).T + np.array(body.matrix_world.translation)
        r = {"f": f}
        for s, sel in (("L", sideL), ("R", ~sideL)):
            r["footmin_" + s] = float(co[foot & sel, 2].min())
        kd = KDTree(int(leg.sum()))
        for i, p in enumerate(co[leg]):
            kd.insert(p, i)
        kd.balance()
        hd = 1e9
        for p in co[hand][::3]:
            hd = min(hd, kd.find(p)[2])
        r["hand_leg_min"] = hd
        # stance slide: centroid of the lowest foot vertices (sole patch) in XY
        for s, sel in (("L", sideL), ("R", ~sideL)):
            m = foot & sel
            z = co[m, 2]
            low = co[m][z < z.min() + 0.004]
            r["sole_xy_" + s] = low[:, :2].mean(0).tolist() if len(low) else None
            r["sole_n_" + s] = int(len(low))
        res.append(r)
        print("[check] f%02d footmin L %+6.1f mm R %+6.1f mm  hand-leg min %.1f mm" %
              (f, r["footmin_L"] * 1000, r["footmin_R"] * 1000, hd * 1000), flush=True)
    return res


def apply_static(rig, basis):
    for b, B in basis.items():
        pb = rig.pose.bones[b]
        loc, q, sc = B.decompose()
        pb.rotation_quaternion = q
        if not rig.data.bones[b].use_connect:
            pb.location = loc


def rigid_soles(body):
    """no shin influence on the sole/heel (z < 2.5 cm), fading in up to 4.5 cm, so planted
    feet do not drift when the shin rotates"""
    me = body.data
    n = 0
    for s in "LR":
        gs = body.vertex_groups.get("shin." + s)
        gf = body.vertex_groups.get("foot." + s)
        if gs is None or gf is None: continue
        for v in me.vertices:
            z = v.co.z
            if z > 0.045 or (v.co.x > 0) != (s == "L"): continue
            f = min(max((z - 0.025) / 0.02, 0.0), 1.0)
            f = f * f * (3 - 2 * f)
            ws = None
            for g in v.groups:
                if g.group == gs.index: ws = g
            if ws is None or ws.weight < 1e-6: continue
            removed = ws.weight * (1 - f)
            ws.weight = ws.weight * f
            have = False
            for g in v.groups:
                if g.group == gf.index:
                    g.weight += removed; have = True
            if not have:
                gf.add([v.index], removed, 'ADD')
            n += 1
    print("[rig] rigid soles: adjusted", n, "verts", flush=True)
