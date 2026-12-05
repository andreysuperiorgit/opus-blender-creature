"""Relaxed pose via the rig (09_posed.png) + side-by-side with the reference.
usage: blender -b rigged.blend -P s07_posed.py -- out.png cmp.jpg [samples]"""
import sys, os, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import rigwalk
argv = sys.argv[sys.argv.index("--") + 1:]
OUT, CMP = argv[0], argv[1]
SAMPLES = int(argv[2]) if len(argv) > 2 else 48
parts = load_parts()
rig = bpy.data.objects["RIG-pale"]; body = bpy.data.objects["GEO-body"]
sc = bpy.context.scene
wk = rigwalk.Walker(rig, body, parts)
wk.lift = 0.06; wk.plant_bias = 0.0
if rig.animation_data: rig.animation_data.action = None
fol = bpy.data.objects.get("EMPTY-follow")
if fol and fol.animation_data: fol.animation_data.action = None
if fol: fol.location = (0, 0, 0)
basis, posem, info = wk.pose(0.0, stand=True)
rigwalk.apply_static(rig, basis)
bpy.context.view_layer.update()
cam = bpy.data.objects["CAM-front34"]
sc.camera = cam
bd = bpy.data.objects["GEO-backdrop"]; bd.rotation_euler.z = math.radians(-30)
pts = bbox_pts([body])
frame_camera(cam, pts, 30, 5, 0.86)
cam.parent = None
setup_render(960, SAMPLES, True)
render_to(OUT)
subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", REF, "-i", OUT, "-filter_complex",
                "[0]scale=-1:960,pad=960:960:(960-iw)/2:0:color=0xb4b7b9[a];[a][1]hstack", CMP], check=True)
bpy.ops.wm.save_as_mainfile(filepath=OUT.replace(".png", ".blend"))
log("posed + compare", CMP)
