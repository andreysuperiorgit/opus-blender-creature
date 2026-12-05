"""Stage 6+7: procedural paint (07_paint.png) and final light/camera (08_final.png).
Reads tmp/shape{TAG}.blend, writes tmp/paint{TAG}.blend."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import paint

TAG = os.environ.get("PW_TAG", "")
SAMPLES = int(os.environ.get("PW_SAMPLES", "48"))
bpy.ops.wm.open_mainfile(filepath=P("tmp", "shape%s.blend" % TAG))
parts = load_parts()
body = bpy.data.objects["GEO-body"]
for o in list(bpy.data.objects):
    if o.name.startswith(("CAM-", "LGT-", "GEO-backdrop")):
        bpy.data.objects.remove(o)
paint.apply_materials(body, parts)
setup_world()
bd = make_backdrop()
cam = add_camera("CAM-main", 80)
pts = [body.matrix_world @ v.co for v in list(body.data.vertices)[::50]]
c, d = frame_camera(cam, pts, 30, 4, 0.80)
bd.rotation_euler.z = math.radians(-30)
setup_lights(Vector((0, -0.04, 0.80)))
setup_render(960, SAMPLES, True)
bpy.ops.wm.save_as_mainfile(filepath=P("tmp", "paint%s.blend" % TAG))
if not TAG:
    # 07: paint check, flat-ish front 3/4 light
    render_to(P("steps", "08_final.png"))
    # 07: paint close-up of head and upper body (veins, ear pink, mouth, joints)
    up = [p for p in pts if p.z > 0.95]
    frame_camera(cam, up + [Vector((0.25, 0, 0.95)), Vector((-0.25, 0, 0.95))], 25, 6, 0.9)
    bd.rotation_euler.z = math.radians(-25)
    render_to(P("steps", "07_paint.png"))
else:
    render_to(P("rounds", "paint%s.png" % TAG))
