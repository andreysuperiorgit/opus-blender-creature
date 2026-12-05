"""Head close-up from the main 3/4 camera direction (posed), side by side with the
reference head crop at the same size. usage: blender -b posed.blend -P s11_headcmp.py -- out.png cmp.jpg [samples]"""
import sys, os, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
argv = sys.argv[sys.argv.index("--") + 1:]
OUT, CMP = argv[0], argv[1]
S = int(argv[2]) if len(argv) > 2 else 24
r = bpy.data.objects["RIG-pale"]; sc = bpy.context.scene
hb = r.pose.bones["head"]
hp = r.matrix_world @ hb.head
up = (r.matrix_world @ hb.tail - hp).normalized()
cam = bpy.data.objects["CAM-front34"]; sc.camera = cam
setup_render(520, S, True)
tgt = hp + up * 0.055 + Vector((0, -0.045, 0))
d = (cam.location - tgt).normalized()
cam.location = tgt + d * 0.95
cam.rotation_euler = (tgt - cam.location).to_track_quat('-Z', 'Y').to_euler()
render_to(OUT)
subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", REF, "-i", OUT, "-filter_complex",
                "[0]crop=560:560:610:60,scale=520:520[a];[a][1]hstack", CMP], check=True)
log("head compare", CMP)
