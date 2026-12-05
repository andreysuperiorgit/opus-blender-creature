"""Stage 3: merge the clay balls into ONE mesh: smooth-union SDF of all blobs (per-blob
blend radius k from parts.json) -> surface nets -> voxel remesh 3.5 mm -> light smooth ->
flatten soles -> ground at z=0.  Saves tmp/merge.blend + scene_v01.blend, renders steps/04."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import numpy as np
import sdf

VOXEL = float(os.environ.get("PW_VOXEL", "0.0035"))
parts = load_parts()
reset_scene()
prims = sdf.prims_from_parts(parts)
F, lo, h, owner = sdf.build_field(prims, h=VOXEL * 100 * 0.9)
verts, quads = sdf.surface_nets(F, lo, h)
body = sdf.make_mesh_object("GEO-body", verts, quads)
bpy.context.view_layer.objects.active = body
body.select_set(True)
m = body.modifiers.new("remesh", 'REMESH')
m.mode = 'VOXEL'; m.voxel_size = VOXEL; m.adaptivity = 0.0; m.use_smooth_shade = True
bpy.ops.object.modifier_apply(modifier=m.name)
log("after remesh", len(body.data.vertices))
s = body.modifiers.new("smooth", 'SMOOTH')
s.factor = 0.5; s.iterations = 2
bpy.ops.object.modifier_apply(modifier=s.name)

me = body.data
co = np.zeros(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
co[:, 2] -= co[:, 2].min()
sole = (co[:, 2] < 0.006) & (np.abs(co[:, 0]) > 0.03)
co[sole, 2] *= 0.35
co[:, 2] -= co[:, 2].min()
me.vertices.foreach_set("co", co.ravel())
me.update()
# region attribute: owning primitive (nearest cell owner) -> group id
groups = sorted(set(p["group"] for p in prims))
gidx = np.array([groups.index(p["group"]) for p in prims])
cm = co * 100.0
cm[:, 2] += 0.0
ijk = np.clip(np.round((cm - lo) / h).astype(int), 0, np.array(owner.shape) - 1)
best = np.full(len(co), -1)
for dx in (0, -1, 1, -2, 2):
    for dy in (0, -1, 1, -2, 2):
        for dz in (0, -1, 1, -2, 2):
            need = best < 0
            if not need.any(): break
            q = np.clip(ijk[need] + np.array([dx, dy, dz]), 0, np.array(owner.shape) - 1)
            best[need] = owner[q[:, 0], q[:, 1], q[:, 2]]
best[best < 0] = 0
a = me.attributes.new("prim_id", 'INT', 'POINT'); a.data.foreach_set("value", best.astype(np.int32))
a = me.attributes.new("group_id", 'INT', 'POINT'); a.data.foreach_set("value", gidx[best].astype(np.int32))
body["groups"] = groups
body["prim_names"] = [p["name"] for p in prims]
for p in me.polygons:
    p.use_smooth = True
log("GEO-body verts", len(me.vertices), "faces", len(me.polygons), "zmax", co[:, 2].max(), "groups", groups)
body.data.materials.append(mat_clay("MAT-clay", (0.66, 0.64, 0.61)))

setup_world(); make_backdrop()
cam = add_camera()
pts = bbox_pts([body])
c, d = frame_camera(cam, pts, 30, 4, 0.80)
setup_lights(c)
setup_render(960, 24, True)
bpy.ops.wm.save_as_mainfile(filepath=P("tmp", "merge.blend"))
bpy.ops.wm.save_as_mainfile(filepath=P("scene_v01.blend"))
render_to(P("steps", "04_merge.png"))
bd = bpy.data.objects["GEO-backdrop"]
bd.rotation_euler.z = math.radians(-90)
frame_camera(cam, pts, 90, 3, 0.80)
render_to(P("tmp", "04_side.png"))
