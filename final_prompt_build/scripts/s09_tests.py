"""Weight tests (85 deg knee / elbow / shoulder) and key walk frames (contact, down,
passing, up) from front 3/4 and side. usage: blender -b scene_v03.blend -P s09_tests.py"""
import sys, os, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import rigwalk
sc = bpy.context.scene
rig = bpy.data.objects["RIG-pale"]; body = bpy.data.objects["GEO-body"]
parts = load_parts()
J = parts["joints"]
setup_render(480, 16, True)
bd = bpy.data.objects["GEO-backdrop"]
cam = add_camera("CAM-test")
sc.camera = cam
outd = P("rounds", "_tests"); os.makedirs(outd, exist_ok=True)


def shoot(name, tgt, half, az, el):
    a, e = math.radians(az), math.radians(el)
    v = Vector((-math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    cam.location = tgt + v * (half / math.tan(math.atan(18 / cam.data.lens)))
    cam.rotation_euler = (tgt - cam.location).to_track_quat('-Z', 'Y').to_euler()
    bd.rotation_euler.z = math.radians(-az)
    o = os.path.join(outd, name + ".png")
    render_to(o)
    return o


def stack(files, out, cols):
    args = [FFMPEG, "-y", "-loglevel", "error"]
    for f in files: args += ["-i", f]
    n = len(files)
    rows = []
    fc = ""
    for r in range(0, n, cols):
        ins = "".join("[%d]" % i for i in range(r, min(n, r + cols)))
        fc += "%shstack=%d[r%d];" % (ins, min(cols, n - r), r // cols)
        rows.append("[r%d]" % (r // cols))
    if len(rows) > 1:
        fc += "".join(rows) + "vstack=%d" % len(rows)
    else:
        fc = "".join("[%d]" % i for i in range(n)) + "hstack=%d" % n
    subprocess.run(args + ["-filter_complex", fc, out], check=True)


# ---- key walk frames (follow cams are animated)
files = []
for f, lab in ((1, "contact"), (4, "down"), (9, "passing"), (12, "up")):
    sc.frame_set(f)
    for cn, az in (("CAM-front34", 30), ("CAM-side", 90)):
        sc.camera = bpy.data.objects[cn]
        bd.rotation_euler.z = math.radians(-az)
        o = os.path.join(outd, "walk_%02d_%s_%s.png" % (f, lab, cn[4:]))
        render_to(o); files.append(o)
sc.camera = cam
stack([files[i] for i in (0, 2, 4, 6)] + [files[i] for i in (1, 3, 5, 7)], P("rounds", "walk_keyframes.jpg"), 4)

# ---- weight tests: static poses, animation off
fol = bpy.data.objects.get("EMPTY-follow")
act = rig.animation_data.action
rig.animation_data.action = None
if fol and fol.animation_data: fol.animation_data.action = None
if fol: fol.location = (0, 0, 0)
sc.frame_set(1)
for pb in rig.pose.bones:
    pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
rest = {b.name: b.matrix_local.copy() for b in rig.data.bones}


def setrot(b, M):
    R0 = rest[b].to_3x3().to_4x4()
    rig.pose.bones[b].rotation_quaternion = (R0.inverted() @ M @ R0).to_quaternion()


setrot("shin.L", rigwalk.Qw('X', 85))
setrot("thigh.L", rigwalk.Qw('X', -10))
setrot("forearm.L", rigwalk.Qw('X', -85))
setrot("upperarm.R", rigwalk.Qw('Y', 55))   # right shoulder raised to ~85 deg abduction
setrot("upperarm.L", rigwalk.Qw('X', -10))
bpy.context.view_layer.update()
jL = lambda n: Vector(J[n]) * CM
jR = lambda n: Vector((-J[n][0], J[n][1], J[n][2])) * CM
wt = [shoot("w_knee", jL("knee"), 0.22, -90, 5),
      shoot("w_elbow", jL("elbow") + Vector((0, -0.05, 0)), 0.2, -70, 5),
      shoot("w_shoulder", jR("shoulder") + Vector((-0.1, 0, 0)), 0.24, 10, 5)]
stack(wt, P("rounds", "weight_test_85deg.jpg"), 3)
rig.animation_data.action = act
log("tests done")
