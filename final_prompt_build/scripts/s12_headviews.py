"""Rest-pose head views (front, 3/4, side) at head height for shaping the head.
usage: blender -b paint.blend -P s12_headviews.py -- out.jpg"""
import sys, os, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
OUT = sys.argv[sys.argv.index("--") + 1]
sc = bpy.context.scene
cam = bpy.data.objects.get("CAM-head") or add_camera("CAM-head"); sc.camera = cam
setup_render(400, 16, True)
bd = bpy.data.objects.get("GEO-backdrop")
tgt = Vector((0, -0.14, 1.385))
outs = []
for nm, az in (("front", 0), ("q34", 30), ("side", 90)):
    a = math.radians(az)
    v = Vector((-math.sin(a), -math.cos(a), 0.0))
    cam.location = tgt + v * 0.95
    cam.rotation_euler = (tgt - cam.location).to_track_quat('-Z', 'Y').to_euler()
    if bd: bd.rotation_euler.z = -a
    o = os.path.join(os.path.dirname(OUT), "_hv_%s.png" % nm); render_to(o); outs.append(o)
args = [FFMPEG, "-y", "-loglevel", "error"]
for o in outs: args += ["-i", o]
subprocess.run(args + ["-filter_complex", "hstack=3", OUT], check=True)
log("head views", OUT)
