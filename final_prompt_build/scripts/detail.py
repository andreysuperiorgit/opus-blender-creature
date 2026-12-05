"""Close-up inspection sheet (head, torso, hand, foot) of the current scene.
usage: blender -b X.blend -P detail.py -- out.jpg [samples] [frame]"""
import sys, os, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[0]
SAMPLES = int(argv[1]) if len(argv) > 1 else 16
FRAME = int(argv[2]) if len(argv) > 2 else None
parts = load_parts()
J = parts["joints"]
sc = bpy.context.scene
if FRAME: sc.frame_set(FRAME)
cam = bpy.data.objects.get("CAM-detail") or add_camera("CAM-detail")
sc.camera = cam
setup_render(480, SAMPLES, True)
bd = bpy.data.objects.get("GEO-backdrop")
def jm(n, mir=True):
    p = Vector(J[n]) * CM
    if mir: p.x = -p.x
    return p
shots = [
    ("head", Vector((0, -0.14, 1.38)), 0.17, 30, 4),
    ("headfront", Vector((0, -0.14, 1.38)), 0.17, 5, 2),
    ("torso", Vector((0, -0.03, 1.08)), 0.28, 30, 4),
    ("hand", (jm("wrist") + jm("finger_tip_middle")) / 2, 0.16, 60, 0),
    ("foot", (jm("heel") + jm("toe_tip_mid")) / 2 + Vector((0, 0, 0.05)), 0.16, 40, 15),
    ("back", Vector((0, -0.02, 1.25)), 0.3, 150, 8),
]
tmpd = os.path.join(os.path.dirname(OUT), "_detail")
os.makedirs(tmpd, exist_ok=True)
outs = []
for name, tgt, half, az, el in shots:
    if bd: bd.rotation_euler.z = math.radians(-az)
    a, e = math.radians(az), math.radians(el)
    v = Vector((-math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    dist = half / math.tan(math.atan(18 / cam.data.lens))
    cam.location = tgt + v * dist
    cam.rotation_euler = (tgt - cam.location).to_track_quat('-Z', 'Y').to_euler()
    o = os.path.join(tmpd, name + ".png")
    render_to(o); outs.append(o)
args = [FFMPEG, "-y", "-loglevel", "error"]
for o in outs: args += ["-i", o]
args += ["-filter_complex", "[0][1][2]hstack=3[a];[3][4][5]hstack=3[b];[a][b]vstack", OUT]
subprocess.run(args, check=True)
log("detail sheet", OUT)
