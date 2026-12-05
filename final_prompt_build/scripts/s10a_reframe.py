"""Reframe the follow cameras on the actual walking poses (union over the cycle) so the
creature fills ~82% of the frame height."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
sc = bpy.context.scene
body = bpy.data.objects["GEO-body"]; fol = bpy.data.objects["EMPTY-follow"]
pts = []
for f in range(1, 31, 3):
    sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    oe = body.evaluated_get(dg); me = oe.to_mesh()
    off = fol.matrix_world.translation.copy()
    pts += [body.matrix_world @ Vector(v.co) - off for v in list(me.vertices)[::60]]
    oe.to_mesh_clear()
sc.frame_set(1)
for cn, az, el in (("CAM-front34", 30, 4), ("CAM-side", 90, 2)):
    cam = bpy.data.objects[cn]
    c, d = frame_camera(cam, pts, az, el, 0.84)
    log(cn, "framed on walk bbox, dist %.2f m" % d)
bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)
