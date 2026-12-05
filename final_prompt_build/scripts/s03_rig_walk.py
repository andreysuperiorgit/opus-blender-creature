"""Stage 4 / 9: rig the body mesh, bind (automatic weights + region masking), bake the
walk (frames 1-61), numeric checks, follow cameras. Args: <in.blend> <out.blend>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import rigwalk
import numpy as np
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SRC = argv[0] if argv else P("tmp", "merge.blend")
DST = argv[1] if len(argv) > 1 else P("scene_v02.blend")
bpy.ops.wm.open_mainfile(filepath=SRC)
parts = load_parts()
body = bpy.data.objects["GEO-body"]
for o in list(bpy.data.objects):
    if o.name.startswith(("CAM-", "LGT-", "RIG-", "GEO-backdrop", "EMPTY-")):
        bpy.data.objects.remove(o)
rig = rigwalk.build_rig(parts)
t0 = time.time()
W, defb = rigwalk.bind(body, rig, auto=True)
log("bind %.1fs" % (time.time() - t0), "deform bones", len(defb), "total bones", len(rig.data.bones))
# rigid attachments (teeth, spines, nails) keep their bone parent if they exist
for o in bpy.data.objects:
    if o.get("bone") and o.type == 'MESH':
        mw = o.matrix_world.copy()
        o.parent = rig; o.parent_type = 'BONE'; o.parent_bone = o["bone"]
        bpy.context.view_layer.update()
        o.matrix_world = mw
wk = rigwalk.Walker(rig, body, parts)
wk.calibrate()
wk.bake(range(1, 62))
for f, info in wk.log[:31]:
    log("f%02d L %s u%.2f ext %.3f sole %+.1fmm | R %s u%.2f ext %.3f sole %+.1fmm" % (
        f, info["L"]["phase"], info["L"]["u"], info["L"]["ext"], info["L"]["solemin"] * 1000,
        info["R"]["phase"], info["R"]["u"], info["R"]["ext"], info["R"]["solemin"] * 1000))
# follow rig: cameras, lights and backdrop travel with the creature at constant speed
fol = bpy.data.objects.new("EMPTY-follow", None)
bpy.context.scene.collection.objects.link(fol)
fol.location = (0, 0, 0); fol.keyframe_insert("location", frame=1)
fol.location = (0, -rigwalk.STRIDE * 2, 0); fol.keyframe_insert("location", frame=61)
ad = fol.animation_data.action
try:
    fcs = list(ad.fcurves)
except Exception:
    fcs = [fc for l in ad.layers for st in l.strips for cb in st.channelbags for fc in cb.fcurves]
for fc in fcs:
    for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
bpy.context.scene.frame_set(1)
setup_world()
bd = make_backdrop(fol)
pts = bbox_pts([body])
cf = add_camera("CAM-front34"); cf.parent = fol
c, d = frame_camera(cf, pts, 30, 4, 0.82, target=Vector((0, -0.04, 0.74)))
cs = add_camera("CAM-side"); cs.parent = fol
frame_camera(cs, pts, 90, 2, 0.82, target=Vector((0, -0.04, 0.74)))
cs.data.lens = 80
setup_lights(Vector((0, -0.04, 0.8)), parent=fol)
bpy.context.scene.camera = cf
bpy.ops.wm.save_as_mainfile(filepath=DST)
log("saved", DST)
if os.environ.get("PW_NOCHECK"):
    sys.exit(0)
res = rigwalk.check_frames(body, rig, list(range(1, 32)), list(body["groups"]))
# stance slide report: frames where a foot is flat (heel + ball down) in consecutive frames
import json
for s in "LR":
    flat = [(r["f"], r["sole_xy_" + s]) for r, (f_, info) in zip(res, wk.log[:31])
            if info[s]["phase"] == "stance" and 0.10 < info[s]["u"] < 0.38]
    if len(flat) > 1:
        xs = np.array([p for _, p in flat])
        drift = np.linalg.norm(xs - xs[0], axis=1).max()
        log("slide check %s: flat-stance frames %s, max sole-patch drift %.1f mm" % (s, [f for f, _ in flat], drift * 1000))
with open(P("tmp", "walk_checks_%s.json" % os.path.splitext(os.path.basename(DST))[0]), "w") as f:
    json.dump({"checks": res, "log": [(f_, i) for f_, i in wk.log]}, f, indent=0, default=float)
