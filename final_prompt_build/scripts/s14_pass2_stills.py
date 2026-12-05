"""Pass-2/3 stills (PW_HEAD_OUT / PW_BODY_OUT override the file names): steps/10_pass2_head.png (level 3/4 head), 11_pass2_body.png (A-pose body,
same camera as 08). usage: blender -b tmp/paint_final2.blend -P s14_pass2_stills.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
sc = bpy.context.scene
setup_render(960, 64, True)
cam = bpy.data.objects["CAM-main"]; sc.camera = cam
bd = bpy.data.objects["GEO-backdrop"]
body = bpy.data.objects["GEO-body"]
pts = [body.matrix_world @ v.co for v in list(body.data.vertices)[::50]]
frame_camera(cam, pts, 30, 4, 0.80); bd.rotation_euler.z = math.radians(-30)
if os.environ.get("PW_BODY_OUT", "11_pass2_body.png") != "skip":
    render_to(P("steps", os.environ.get("PW_BODY_OUT", "11_pass2_body.png")))
tgt = Vector((0, -0.14, 1.39))
a = math.radians(30)
cam.location = tgt + Vector((-math.sin(a), -math.cos(a), 0.03)) * 0.85
cam.rotation_euler = (tgt - cam.location).to_track_quat('-Z', 'Y').to_euler()
render_to(P("steps", os.environ.get("PW_HEAD_OUT", "10_pass2_head.png")))
