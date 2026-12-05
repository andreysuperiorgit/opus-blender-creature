"""Stage 1: numbers first. Measures from the reference (pixel values read off
B_front.png, 1760x2352) converted to cm for a 150 cm creature, and writes
parts.json with every body part (cm, symmetric A-pose, facing -Y, Z up,
creature's LEFT = +X).  Run with plain python3 or inside Blender.
"""
import json, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "parts.json")

# ---------------------------------------------------------------- measurements
# pixel readings (original resolution 1760x2352)
PX = {
    "head_top_y": 160, "spine_tip_top_y": 133, "front_toe_y": 2100, "back_heel_y": 2045,
    "floor_mid_y": 2110, "chin_y": 425, "shoulder_y": 510, "rib_bottom_y": 850,
    "navel_y": 925, "crotch_y": 1127, "hip_joint_y": 1063, "knee_y": 1478, "ankle_y": 2005,
    "ear_span_x": [723, 1180], "ear_len_px": 165, "ear_w_px": 125,
    "cranium_w_px": 265, "mouth_w_px": 101, "mouth_open_px": 42,
    "shoulder_span_x": [680, 1085], "chest_w_px": 320, "waist_w_px": 150, "pelvis_w_px": 212,
    "thigh_w_px": 75, "knee_w_px": 80, "shin_w_px": 53, "ankle_w_px": 42,
    "upper_arm_px": 430, "forearm_px": 335, "hand_px": 372, "upper_arm_w_px": 53,
    "forearm_w_px": 48, "wrist_w_px": 36, "foot_len_px_est": 300,
}
# scale: head top (160) to floor (2110, between front toe 2100 and back heel 2045 /
# mid-depth plane) = 1950 px = 150 cm  ->  13.0 px/cm on the mid-depth plane.
PX_PER_CM = 1950.0 / 150.0
# 3/4 view: body is turned ~30 deg; frontal widths = visible width / cos(30)=0.87
# for limbs (round) no correction. Near-camera parts (front foot) read ~3% bigger,
# far parts ~3% smaller: ignored (80 mm-ish lens, small perspective).
def cm(px): return round(px / PX_PER_CM, 1)

meas = {
    "scale_px_per_cm": round(PX_PER_CM, 2),
    "head_height": cm(PX["chin_y"] - PX["head_top_y"]),          # ~20.4
    "shoulder_height": round(150 - cm(PX["shoulder_y"] - PX["head_top_y"]), 1),
    "rib_bottom_height": round(150 - cm(PX["rib_bottom_y"] - PX["head_top_y"]), 1),
    "navel_height": round(150 - cm(PX["navel_y"] - PX["head_top_y"]), 1),
    "crotch_height": round(150 - cm(PX["crotch_y"] - PX["head_top_y"]), 1),
    "hip_joint_height": round(150 - cm(PX["hip_joint_y"] - PX["head_top_y"]), 1),
    "knee_height": round(150 - cm(PX["knee_y"] - PX["head_top_y"]), 1),
    "ankle_height": round(150 - cm(PX["ankle_y"] - PX["head_top_y"]), 1),
    "ear_span": round(cm(PX["ear_span_x"][1] - PX["ear_span_x"][0]) / 0.87, 1),
    "ear_length": cm(PX["ear_len_px"]), "ear_width": cm(PX["ear_w_px"]),
    "cranium_visible_w": cm(PX["cranium_w_px"]),
    "mouth_width": round(cm(PX["mouth_w_px"]) / 0.87, 1), "mouth_open": cm(PX["mouth_open_px"]),
    "shoulder_width": round(cm(PX["shoulder_span_x"][1] - PX["shoulder_span_x"][0]) / 0.87, 1),
    "chest_width": round(cm(PX["chest_w_px"]) / 0.87 * 0.85, 1),
    "waist_width": round(cm(PX["waist_w_px"]) / 0.87, 1),
    "pelvis_width": round(cm(PX["pelvis_w_px"]) / 0.87, 1),
    "thigh_diam": cm(PX["thigh_w_px"]), "knee_diam": cm(PX["knee_w_px"]),
    "shin_diam": cm(PX["shin_w_px"]), "ankle_diam": cm(PX["ankle_w_px"]),
    "upper_arm_len": cm(PX["upper_arm_px"]), "forearm_len": cm(PX["forearm_px"]),
    "hand_len": cm(PX["hand_px"]), "upper_arm_diam": cm(PX["upper_arm_w_px"]),
    "forearm_diam": cm(PX["forearm_w_px"]), "wrist_diam": cm(PX["wrist_w_px"]),
}

# ---------------------------------------------------------------- helpers
def v(*a): return [round(x, 3) for x in a]
def add(a, b): return [a[i] + b[i] for i in range(3)]
def sub(a, b): return [a[i] - b[i] for i in range(3)]
def mul(a, s): return [a[i] * s for i in range(3)]
def dot(a, b): return sum(a[i] * b[i] for i in range(3))
def norm(a):
    l = math.sqrt(sum(x * x for x in a)); return [x / l for x in a]
def cross(a, b): return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]
def lerp(a, b, t): return [a[i] + (b[i] - a[i]) * t for i in range(3)]
def rotz(p, ang, piv):
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    x, y = p[0] - piv[0], p[1] - piv[1]
    return [piv[0] + x * c - y * s, piv[1] + x * s + y * c, p[2]]

blobs = []
# k = smooth-union blend radius (cm) used by the SDF merge; op "sub" = smooth subtraction
def ell(name, group, c, r, dir=None, side=None, mirror=True, k=1.0, op="add"):
    b = {"name": name, "group": group, "type": "ellipsoid", "c": v(*c), "r": v(*r), "mirror": mirror, "k": k, "op": op}
    if dir: b["dir"] = v(*dir)
    if side: b["side"] = v(*side)
    blobs.append(b)
def chain(name, group, pts, mirror=True, k=1.0, k0=None, op="add"):
    b = {"name": name, "group": group, "type": "chain", "pts": [v(*p) for p in pts], "mirror": mirror, "k": k, "op": op}
    if k0 is not None: b["k0"] = k0
    blobs.append(b)

J = {}
# ---------------------------------------------------------------- legs (left, +X)
J["hip_joint"] = [7.5, 1.0, 80.0]
J["knee"] = [8.0, -3.0, 48.5]
J["ankle"] = [8.5, 1.5, 7.5]
FOOT_YAW = 7.0     # toe-out, degrees
piv = J["ankle"]
J["heel"] = rotz([8.5, 5.6, 0.0], FOOT_YAW, piv)
J["ball"] = rotz([9.3, -12.0, 1.6], FOOT_YAW, piv)
toe_x = [6.6, 9.4, 12.2]
toe_len = [6.6, 7.6, 6.2]
J["toe_tip_mid"] = rotz([9.4, -12.0 - 6.2, 0.85], FOOT_YAW, piv)

# ---------------------------------------------------------------- arms (left)
J["sternal_notch"] = [1.6, -8.2, 124.4]
J["shoulder"] = [15.0, -3.2, 121.5]
UA, FA, PALM = 33.0, 27.0, 11.5
d_ua = norm([0.5, -0.07, -0.866])          # 30 deg abduction, slightly forward
J["elbow"] = add(J["shoulder"], mul(d_ua, UA))
d_fa = norm([0.44, -0.17, -0.885])          # slight elbow flex forward
J["wrist"] = add(J["elbow"], mul(d_fa, FA))
d_h = norm([0.40, -0.12, -0.91])
J["knuckle_mid"] = add(J["wrist"], mul(d_h, PALM))
w0 = [0.0, -1.0, 0.0]
w = norm(sub(w0, mul(d_h, dot(w0, d_h))))
n = norm(cross(w, d_h))
if n[0] > 0: n = mul(n, -1)                 # palm normal points to the body (-X for left hand)

# ---------------------------------------------------------------- spine/head
J["pelvis_c"] = [0, 1.8, 84.0]
J["spine1"] = [0, 1.6, 95.0]
J["spine2"] = [0, 0.6, 110.0]
J["neck_base"] = [0, -1.5, 123.5]
J["neck_top"] = [0, -8.6, 133.2]
J["head_c"] = [0, -12.0, 140.5]
J["head_top"] = [0, -12.0, 148.9]
J["mouth_c"] = [0, -19.6, 132.6]
J["nose_tip"] = [0, -20.4, 136.6]
J["ear_root"] = [6.2, -10.0, 141.2]

# ================================================================ BLOBS
# --- torso core first (big k), details later (small k)
ell("pelvis", "torso", [0, 1.8, 84.0], [9.0, 6.3, 7.0], mirror=False, k=0)
ell("waist", "torso", [0, 0.6, 94.0], [7.9, 5.5, 8.0], mirror=False, k=4.5)
ell("lower_back", "torso", [0, 3.4, 96.0], [5.3, 3.1, 6.0], mirror=False, k=2.5)
ell("belly", "torso", [0, -2.3, 89.0], [4.9, 2.4, 4.4], mirror=False, k=2.5)
RC = [0, -1.7, 111.0]; RR = [11.8, 8.0, 13.5]; RT = norm([0, -0.24, 1.0])
ell("ribcage", "torso", RC, RR, dir=RT, side=[1, 0, 0], mirror=False, k=3.0)
ell("ribcage_low", "torso", [0, -1.0, 104.5], [10.5, 7.0, 6.5], mirror=False, k=3.5)
ell("upper_chest", "torso", [0, -3.4, 118.8], [11.4, 6.6, 6.4], dir=RT, side=[1, 0, 0], mirror=False, k=3.8)
ell("upper_back", "torso", [0, 3.6, 116.5], [8.3, 4.6, 9.0], dir=norm([0, -0.35, 1]), side=[1, 0, 0], mirror=False, k=2.5)
ell("hunch", "torso", [0, 4.6, 120.0], [6.0, 3.4, 5.5], mirror=False, k=2.5)
ell("scapula", "torso", [7.2, 4.4, 117.0], [4.2, 0.8, 5.6], dir=norm([0.15, 0.1, 1.0]), side=norm([1, -0.4, 0]), k=2.6)
ell("iliac_crest", "torso", [6.0, -0.8, 89.0], [1.6, 2.4, 1.3], k=2.0)
ell("glute", "torso", [4.6, 5.4, 80.5], [4.1, 3.0, 5.2], k=2.0)
ell("groin", "torso", [0, 0.4, 77.6], [3.6, 3.2, 3.0], mirror=False, k=1.6)
ell("pec", "torso", [5.4, -8.1, 118.2], [4.6, 1.1, 3.6], dir=norm([0, -0.2, 1]), side=norm([1, 0.15, -0.2]), k=3.8)
# --- neck
chain("neck", "neck", [[0, -0.6, 122.0, 3.9], [0, -4.6, 128.5, 3.4], [0, -8.9, 133.6, 3.2]], mirror=False, k=2.4)
ell("trapezius", "neck", [0, 0.6, 124.4], [8.2, 4.6, 3.2], dir=norm([0, -0.3, 1]), side=[1, 0, 0], mirror=False, k=4.0)
chain("sternomastoid", "neck", [[3.6, -9.2, 135.0, 0.8], [2.8, -9.0, 130.0, 0.75], [1.6, -8.2, 125.0, 0.7]], k=1.4)
# --- head (pass 2): ~12 cm dome, forward-sloping face, brow over shallow sockets, muzzle with lips
ell("cranium", "head", [0, -11.6, 142.6], [7.2, 7.3, 7.0], k=2.2, mirror=False)  # pass 5: rounder, wider dome
ell("occiput", "head", [0, -7.0, 140.6], [5.3, 4.4, 5.2], k=2.5, mirror=False)
ell("forehead", "head", [0, -15.0, 140.2], [5.6, 3.4, 3.6], dir=norm([0, -0.22, 1]), side=[1, 0, 0], k=2.8, mirror=False)
ell("temple", "head", [5.9, -12.6, 139.8], [1.9, 3.4, 2.8], k=2.6)
chain("brow", "head", [[-4.3, -15.2, 139.3, 0.75], [-2.4, -17.0, 139.9, 0.95], [0, -17.5, 140.1, 0.9],
                       [2.4, -17.0, 139.9, 0.95], [4.3, -15.2, 139.3, 0.75]], mirror=False, k=1.3)
ell("socket", "head", [2.6, -19.0, 138.4], [1.8, 1.3, 1.25], k=1.1, op="sub")  # pass 5: sunken eye hollows (cut the surface)
ell("midface", "head", [0, -16.2, 136.6], [5.0, 3.4, 3.2], dir=norm([0, -0.28, 1]), side=[1, 0, 0], k=2.4, mirror=False)
ell("cheekbone", "head", [4.9, -15.4, 137.0], [1.4, 1.8, 1.1], k=1.8)
ell("cheek_hollow", "head", [4.4, -15.8, 134.4], [1.4, 1.9, 1.7], k=1.4, op="sub")  # pass 5: gaunt cheeks
ell("muzzle", "head", [0, -16.8, 133.5], [5.4, 1.9, 2.6], k=3.6, mirror=False)  # pass 5: short flat face
ell("nose", "head", [0, -19.6, 136.6], [0.9, 0.8, 0.9], k=1.6, mirror=False)
chain("upper_lip", "head", [[-4.93, -16.30, 133.50, 0.34], [-3.70, -18.40, 134.30, 0.44], [-1.72, -19.90, 134.80, 0.48],
                            [0.00, -20.20, 134.90, 0.48], [1.72, -19.90, 134.80, 0.48], [3.70, -18.40, 134.30, 0.44],
                            [4.93, -16.30, 133.50, 0.34]], mirror=False, k=0.6)
chain("lower_lip", "head", [[-4.44, -16.40, 130.80, 0.27], [-3.20, -18.10, 130.20, 0.34], [-1.48, -19.30, 129.80, 0.37],
                            [0.00, -19.50, 129.70, 0.37], [1.48, -19.30, 129.80, 0.37], [3.20, -18.10, 130.20, 0.34],
                            [4.44, -16.40, 130.80, 0.27]], mirror=False, k=0.6)
ell("chin", "head", [0, -15.9, 130.0], [2.0, 1.6, 1.3], k=2.6, mirror=False)
ell("jaw", "head", [4.2, -14.4, 131.4], [1.4, 3.0, 2.0], k=2.4)
ell("throat", "head", [0, -12.6, 129.9], [2.0, 2.8, 1.5], k=3.2, mirror=False)
# --- ears (pass 2): thinner leaf, cupped hollow facing forward, rim, inner ridges
ea = norm([0.62, 0.70, 0.36])  # pass 5: swept back ~48 deg and slightly up
et0 = [0.35, -1.0, 0.05]
et = norm(sub(et0, mul(ea, dot(et0, ea))))
eb = cross(ea, et)
ER = J["ear_root"]
def ep(s, bb=0.0, tt=0.0):
    up = s * s * 0.010  # tip curls slightly up
    return add(add(add(add(ER, mul(ea, s)), mul(eb, bb)), mul(et, tt)), [0, 0.0, up])
EAR = [(1.8, 2.0, 2.4), (4.2, 2.6, 4.0), (6.8, 2.6, 4.1), (9.2, 2.2, 2.9), (11.3, 1.5, 1.4), (12.7, 0.8, 0.5)]
EAR = [(s_ * 0.92, ra_ * 0.92, rb_ * 0.72) for s_, ra_, rb_ in EAR]  # pass 5: smaller, narrower = pointed
for i, (s, ra, rb) in enumerate(EAR):
    ell("ear%d" % i, "ear", ep(s, 0.4), [rb, 0.52 - i * 0.04, ra], dir=ea, side=eb, k=1.2 if i < 3 else 0.9)
for i, (s, ra, rb) in enumerate(EAR[1:5]):
    ell("ear_hollow%d" % i, "ear", ep(s, 0.4, 0.47), [rb * 0.76, 0.43, ra * 0.82], dir=ea, side=eb, k=0.45, op="sub")
chain("antihelix", "ear", [ep(3.0, -0.7, 0.12) + [0.3], ep(5.8, -1.0, 0.16) + [0.34], ep(8.8, -0.5, 0.12) + [0.26]], k=0.35)
chain("crus", "ear", [ep(3.2, 1.3, 0.12) + [0.26], ep(5.4, 1.9, 0.14) + [0.28]], k=0.35)
J["ear_tip"] = [round(x, 2) for x in ep(12.7 * 0.92, 0.4)]
J["ear_axes"] = {"a": v(*ea), "b": v(*eb), "t": v(*et)}
# --- shoulders, clavicles, sternum, ribs
ell("deltoid", "torso", [14.8, -3.0, 122.6], [3.8, 4.0, 4.4], dir=norm([0.45, 0, 1]), side=[1, 0, 0], k=3.2)
chain("clavicle", "torso", [[1.8, -8.4, 124.4, 0.72], [8.0, -8.7, 125.0, 0.64], [14.0, -4.5, 124.7, 0.78]], k=1.8)
ell("sternal_groove", "torso", [0, -10.0, 112.5], [1.7, 1.0, 8.5], k=2.4, op="sub", mirror=False)  # pass 3: soft wide depression, no ridge
ell("epigastric", "torso", [0, -7.6, 99.0], [5.0, 1.6, 3.0], k=1.5, op="sub", mirror=False)
chain("scapula_edge", "torso", [[4.6, 7.4, 121.5, 0.55], [4.0, 6.9, 116.5, 0.55], [4.6, 6.2, 111.5, 0.45]], k=0.7)
for i in range(6):
    zb = 120.5 - i * 3.3
    pts = []
    for kk in range(8):
        t = kk / 7.0
        ang = math.radians(-58 + t * 128)
        z = zb - (1 - t) * (3.5 + i * 0.6)
        lz = (z - RC[2]) / RR[2]
        s_ = math.sqrt(max(0.05, 1 - lz * lz))
        x = RR[0] * s_ * math.cos(ang)
        y = RC[1] + RR[1] * s_ * math.sin(ang) - 0.24 * (z - RC[2])
        if z < 108:                      # lower ribs follow the wider low ellipsoid
            x *= 1.03
        pts.append([x, y, z, 0.62 if 0 < kk < 7 else 0.24])
    chain("rib%d" % (i + 1), "torso", pts, k=0.6)
ell("shoulder_fill", "torso", [8.0, -4.4, 122.4], [5.4, 3.0, 2.8], k=4.5)
# --- legs
hj, kn, an = J["hip_joint"], J["knee"], J["ankle"]
chain("thigh", "leg", [[hj[0] - 0.4, hj[1] + 0.4, hj[2] + 1.0, 5.9], lerp(hj, kn, 0.35) + [4.6],
                       lerp(hj, kn, 0.72) + [3.7], add(kn, [0, 0.3, 2.0]) + [3.0]], k=1.8, k0=3.2)
ell("vastus", "leg", add(lerp(hj, kn, 0.78), [0.6, -1.1, 0]), [2.0, 1.7, 4.4], dir=norm(sub(hj, kn)), side=[1, 0, 0], k=2.2)
ell("patella", "leg", add(kn, [0, -2.2, 0.4]), [1.7, 1.0, 2.1], k=1.4)
ell("condyle_out", "leg", add(kn, [1.4, -0.3, 0]), [1.4, 2.2, 2.3], k=1.6)
ell("condyle_in", "leg", add(kn, [-1.4, -0.3, 0]), [1.4, 2.2, 2.3], k=1.6)
ell("tibia_head", "leg", add(kn, [0, -1.0, -3.4]), [2.4, 2.1, 2.4], k=1.8)
chain("shin", "leg", [add(kn, [0, -0.4, -2.0]) + [2.95], lerp(kn, an, 0.35) + [2.6],
                      lerp(kn, an, 0.75) + [2.0], add(an, [0, 0.3, 0.0]) + [1.8]], k=1.6)
ell("calf", "leg", add(lerp(kn, an, 0.27), [0, 1.6, 0]), [2.5, 2.5, 7.2], dir=norm(sub(kn, an)), side=[1, 0, 0], k=2.4)
chain("tibia_ridge", "leg", [add(lerp(kn, an, 0.12), [0, -2.1, 0]) + [1.15], add(lerp(kn, an, 0.7), [0, -1.4, 0]) + [0.9]], k=0.9)
ell("malleolus_out", "leg", add(an, [1.55, 0.3, -0.3]), [0.8, 1.0, 1.1], k=1.0)
ell("ankle", "leg", add(an, [0, 0.4, -1.8]), [1.7, 2.1, 2.3], k=1.5)
ell("malleolus_in", "leg", add(an, [-1.45, -0.2, 0.2]), [0.8, 1.0, 1.1], k=1.0)
chain("achilles", "leg", [add(an, [0, 1.3, 10.0]) + [1.15], add(an, [0, 1.9, 1.0]) + [1.05]], k=1.6)
# --- feet (built straight then yawed by FOOT_YAW about the ankle)
def fp(p): return rotz(p, FOOT_YAW, piv)
def fp_dir(d): return norm(rotz(d, FOOT_YAW, [0, 0, 0]))
ell("heel", "foot", fp([8.5, 2.6, 2.6]), [2.0, 2.4, 2.5], k=2.0)
ell("instep", "foot", fp([8.9, -2.5, 3.0]), [2.35, 1.9, 6.0], dir=fp_dir([0, -1, -0.30]), side=[1, 0, 0], k=2.0)
ell("ball", "foot", fp([9.3, -10.5, 1.45]), [3.1, 2.5, 1.45], k=1.2)
ell("arch_out", "foot", fp([10.5, -4.0, 1.4]), [1.6, 6.0, 1.4], k=1.2)
for kk, (tx, tl) in enumerate(zip(toe_x, toe_len)):
    base = [tx * 0.55 + 9.3 * 0.45, -2.0, 3.6]
    mtp = [tx, -11.8, 1.6]
    mid = [tx, -11.8 - tl * 0.55, 1.3]
    tip = [tx + (tx - 9.4) * 0.28, -11.8 - tl, 0.8]
    mid = [tx + (tx - 9.4) * 0.14, -11.8 - tl * 0.55, 1.3]
    chain("metatarsal%d" % kk, "foot", [fp(base) + [0.95], fp(mtp) + [1.1]], k=0.8)
    chain("toe%d" % kk, "foot", [fp(mtp) + [1.1], fp(mid) + [0.9], fp(tip) + [0.72]], k=0.45)
    ell("toe_knuckle%d" % kk, "foot", fp([tx + (tx - 9.4) * 0.12, -11.8 - tl * 0.5, 1.5]), [0.95, 1.05, 0.9], k=0.4)
# --- arms
sh, el, wr, kn_h = J["shoulder"], J["elbow"], J["wrist"], J["knuckle_mid"]
chain("upperarm", "arm", [add(sh, [0, 0, -1.0]) + [3.5], lerp(sh, el, 0.35) + [3.0],
                          lerp(sh, el, 0.75) + [2.55], el + [2.1]], k=1.5, k0=2.4)
ell("biceps", "arm", lerp(sh, el, 0.5), [1.8, 1.9, 7.0], dir=d_ua, side=[0, -1, 0], k=2.2)
ell("olecranon", "arm", add(el, [0.3, 1.6, 0.2]), [1.15, 1.15, 1.45], k=0.8)
ell("epicondyle", "arm", add(el, [-1.4, 0.2, 0.0]), [0.95, 0.95, 0.95], k=0.6)
chain("forearm", "arm", [el + [2.3], lerp(el, wr, 0.3) + [2.5], lerp(el, wr, 0.7) + [1.95], wr + [1.5]], k=1.0)
ell("brachioradialis", "arm", add(lerp(el, wr, 0.25), [0.2, -1.2, 0.2]), [1.4, 1.4, 5.5], dir=d_fa, side=[1, 0, 0], k=2.2)
ell("wrist", "hand", wr, [1.7, 1.15, 1.05], dir=d_h, side=w, k=0.8)
for oi, ow in enumerate((0.55, -0.45)):
    chain("forearm_tendon%d" % oi, "arm", [add(add(lerp(el, wr, 0.5), mul(n, -1.45)), mul(w, ow)) + [0.36],
                                          add(add(wr, mul(n, -1.0)), mul(w, ow * 0.8)) + [0.3]], k=0.45)
def hp(a, ww, nn): return add(add(add(wr, mul(d_h, a)), mul(w, ww)), mul(n, nn))
ell("palm", "hand", hp(5.7, 0.3, 0.0), [3.55, 1.4, 5.5], dir=d_h, side=w, k=0.9)
ell("thenar", "hand", hp(3.1, 2.2, 0.5), [1.55, 1.3, 2.5], dir=d_h, side=w, k=0.8)
fingers = [("index", 2.6, 13.4), ("middle", 0.3, 14.3), ("ring", -2.1, 12.9)]  # pass 5: -15%
for name, off, L in fingers:
    k0p = hp(PALM - (0.4 if name != "middle" else 0.0), off, 0.0)
    chain("metacarpal_" + name, "hand", [hp(1.2, off * 0.45, -0.75) + [0.36], add(k0p, mul(n, -0.5)) + [0.5]], k=0.4)
    pts = [k0p + [0.88]]
    segs = [L * 0.4, L * 0.33, L * 0.27]
    p = k0p
    curl = [8, 20, 16]
    rad = [0.86, 0.72, 0.56]
    ang = 0.0
    for si, sl in enumerate(segs):
        ang += math.radians(curl[si])
        dd = norm(add(mul(d_h, math.cos(ang)), mul(n, math.sin(ang))))
        dd = norm(add(dd, mul(w, off * 0.015)))
        p = add(p, mul(dd, sl))
        pts.append(p + [rad[si]])
        if si < 2:
            ell("fknuckle_%s%d" % (name, si), "hand", add(p, mul(n, -0.12)), [0.7 - si * 0.1, 0.62 - si * 0.08, 0.75], dir=dd, side=w, k=0.3)
    chain("finger_" + name, "hand", pts, k=0.3)
    ell("knuckle_" + name, "hand", add(k0p, mul(n, -0.3)), [0.9, 0.85, 0.85], k=0.4)
    J["finger_tip_" + name] = [round(x, 2) for x in p]
tb = hp(2.0, 2.6, 0.45)
t1 = add(tb, mul(norm(add(add(mul(d_h, 0.7), mul(w, 0.55)), mul(n, 0.3))), 3.8))
t2 = add(t1, mul(norm(add(add(mul(d_h, 0.85), mul(w, 0.25)), mul(n, 0.45))), 3.2))
t3 = add(t2, mul(norm(add(add(mul(d_h, 0.8), mul(w, 0.1)), mul(n, 0.6))), 2.6))
chain("thumb", "hand", [tb + [0.95], t1 + [0.72], t2 + [0.58], t3 + [0.43]], k=0.45)
J["thumb_tip"] = [round(x, 2) for x in t3]
J["finger_tip_mid"] = J["finger_tip_middle"]
J["toe_tips"] = [[round(x, 2) for x in fp([tx + (tx - 9.4) * 0.28, -11.8 - tl, 0.8])] for tx, tl in zip(toe_x, toe_len)]
J["toe_tip_mid"] = J["toe_tips"][1]

# ---- pass 3: longer visible neck, head carried forward and up
HEAD_SHIFT = [0.0, -1.6, 1.4]
for b_ in blobs:
    if b_["group"] in ("head", "ear"):
        if b_["type"] == "ellipsoid":
            b_["c"] = v(*add(b_["c"], HEAD_SHIFT))
        else:
            b_["pts"] = [v(*(add(pp[:3], HEAD_SHIFT) + [pp[3]])) for pp in b_["pts"]]
    if b_["name"] == "neck":
        b_["pts"][-1] = v(*(add(b_["pts"][-1][:3], HEAD_SHIFT) + [b_["pts"][-1][3]]))
        b_["pts"][-2] = v(*(add(b_["pts"][-2][:3], mul(HEAD_SHIFT, 0.5)) + [b_["pts"][-2][3]]))
    if b_["name"] == "sternomastoid":
        b_["pts"][0] = v(*(add(b_["pts"][0][:3], HEAD_SHIFT) + [b_["pts"][0][3]]))
for kj in ("neck_top", "head_c", "head_top", "mouth_c", "nose_tip", "ear_root", "ear_tip"):
    J[kj] = [round(x, 2) for x in add(J[kj], HEAD_SHIFT)]

dims = {
    "total_height": 150, "head": {"height": 20.0, "cranium_w": 14.8, "cranium_d": 16.8},
    "jaw": {"width": 8.0, "depth": 6.4}, "mouth": {"width": 9.0, "open": 2.6, "depth": 4.0},
    "teeth": {"upper": 14, "lower": 12, "length": [0.7, 1.5], "base_diam": 0.28, "sunk": 0.5},
    "ears": {"length": 12.0, "width": 8.0, "thickness": 1.8, "hollow_depth": 0.6},
    "spines": {"count": 30, "head_len": [1.5, 3.0], "neck_len": [4.5, 7.5], "back_len": [2.0, 4.0],
               "base_diam": [0.35, 0.7], "sunk": 0.8},
    "neck": {"length": 12.0, "diam": [7.4, 6.2]}, "ribcage": {"w": 20.6, "d": 14.8, "h": 28.0},
    "belly_waist": {"w": 13.0, "d": 9.8}, "pelvis": {"w": 16.8, "d": 12.0},
    "upper_arm": {"len": UA, "diam": [6.0, 3.7]}, "forearm": {"len": FA, "diam": [4.0, 2.7]},
    "hand": {"palm_len": PALM, "palm_w": 6.0, "fingers": {f[0]: f[2] for f in fingers}, "thumb": 9.6, "count": "3 fingers + thumb"},
    "thigh": {"len": 32.2, "diam": [10.0, 5.8]}, "knee": {"w": 6.6}, "shin": {"len": 40.7, "diam": [5.4, 3.3]},
    "ankle": {"w": 4.4, "height": 7.5}, "foot": {"len": 24.5, "w": 7.0, "yaw_out_deg": FOOT_YAW},
    "toes": {"count": 3, "len": toe_len, "diam": [2.3, 1.5]},
}

data = {
    "meta": {
        "units": "cm", "up": "+Z", "facing": "-Y", "left": "+X", "pose": "symmetric A-pose, arms 30 deg abducted",
        "reference": "B_front.png 1760x2352, 3/4 front view (creature turned ~30 deg to its left, camera at its front-right)",
        "assumptions": [
            "150 cm = head top to floor in the reference's hunched stance (spine tips excluded)",
            "scale measured on the mid-depth plane: 13.0 px/cm; near/far perspective error ~3% ignored",
            "widths of the torso divided by cos(30)=0.87 to undo the 3/4 turn; limbs treated as round",
            "depths (Y) not visible in the reference are estimated from anatomy (ratio ~0.7 of width for torso)",
            "hands: 3 long fingers + thumb (4 digits) as in the reference close-up; feet: 3 toes",
            "slight hunch built in: neck goes forward 7 cm, head centre 10 cm in front of the spine",
        ],
        "measurements_cm": meas, "pixels": PX,
    },
    "joints": {k: [round(x, 2) for x in val] for k, val in J.items() if isinstance(val, list) and not isinstance(val[0], list)},
    "ear_axes": J["ear_axes"],
    "toe_tips": J["toe_tips"],
    "hand_frame": {"along": v(*d_h), "across": v(*w), "palm_normal": v(*n)},
    "dims": dims,
    "blobs": blobs,
}
with open(OUT, "w") as f:
    json.dump(data, f, indent=1)
nb = sum(2 if b["mirror"] else 1 for b in blobs)
nprim = sum((2 if b["mirror"] else 1) * (1 if b["type"] == "ellipsoid" else len(b["pts"]) - 1) for b in blobs)
print("wrote", OUT, "blob defs", len(blobs), "mirrored objs", nb, "primitives", nprim)
print(json.dumps(meas, indent=0))
