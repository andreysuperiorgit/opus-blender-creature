"""Build GEO-body from parts.json: smooth-union SDF -> surface nets -> voxel remesh ->
smooth -> soles flat -> region attributes (group_id, prim_id)."""
import bpy, numpy as np
import sdf
from common import log, mat_clay


def make_body(parts, voxel=0.0035, smooth_iter=2, name="GEO-body"):
    prims = sdf.prims_from_parts(parts)
    F, lo, h, owner = sdf.build_field(prims, h=voxel * 100 * 0.9)
    # vertebra bumps: find the dorsal midline surface in the field, add small bumps on it
    ix = int(round((0.0 - lo[0]) / h))
    added = 0
    for z in np.arange(91.0, 126.0, 2.3):
        iz = int(round((z - lo[2]) / h))
        col = np.nonzero(F[ix, :, iz] < 0)[0]
        if len(col) == 0: continue
        yb = lo[1] + col.max() * h
        c = np.array([0.0, yb - 0.25, z])
        r = [0.85, 0.55, 0.7]
        prims.append(dict(kind="e", c=c, r=r, R=np.eye(3), k=0.55, op="add", lo=c - 0.9, hi=c + 0.9,
                          name="vertebra", group="torso"))
        added += 1
    log("vertebra bumps", added)
    F, lo, h, owner = sdf.build_field(prims, h=voxel * 100 * 0.9)
    verts, quads = sdf.surface_nets(F, lo, h)
    body = sdf.make_mesh_object(name, verts, quads)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = body
    body.select_set(True)
    m = body.modifiers.new("remesh", 'REMESH')
    m.mode = 'VOXEL'; m.voxel_size = voxel; m.adaptivity = 0.0; m.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=m.name)
    if smooth_iter:
        s = body.modifiers.new("smooth", 'SMOOTH')
        s.factor = 0.5; s.iterations = smooth_iter
        bpy.ops.object.modifier_apply(modifier=s.name)
    me = body.data
    co = np.zeros(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    co[:, 2] -= co[:, 2].min()
    sole = (co[:, 2] < 0.006) & (np.abs(co[:, 0]) > 0.03)
    co[sole, 2] *= 0.35
    co[:, 2] -= co[:, 2].min()
    me.vertices.foreach_set("co", co.ravel())
    me.update()
    set_regions(body, prims, owner, lo, h)
    # pass 3: extra smoothing of arm/leg shafts (not hands/feet) to remove sausage bulges
    import bmesh
    groups = list(body["groups"])
    gid = np.zeros(len(me.vertices), np.int32); me.attributes["group_id"].data.foreach_get("value", gid)
    co2 = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get("co", co2); co2 = co2.reshape(-1, 3)
    lim = ((gid == groups.index("arm")) | (gid == groups.index("leg"))) & (co2[:, 2] > 0.12)
    bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
    sel = [bm.verts[i] for i in np.nonzero(lim)[0]]
    for _ in range(4):
        bmesh.ops.smooth_vert(bm, verts=sel, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.to_mesh(me); bm.free()
    log("limb shaft smoothing on", int(lim.sum()), "verts")
    for p in me.polygons:
        p.use_smooth = True
    log("GEO-body verts", len(me.vertices), "faces", len(me.polygons))
    return body, prims


def set_regions(body, prims, owner, lo, h):
    me = body.data
    co = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    groups = sorted(set(p["group"] for p in prims))
    gidx = np.array([groups.index(p["group"]) for p in prims])
    ijk = np.clip(np.round((co * 100.0 - lo) / h).astype(int), 0, np.array(owner.shape) - 1)
    best = np.full(len(co), -1)
    for dx in (0, -1, 1, -2, 2):
        for dy in (0, -1, 1, -2, 2):
            for dz in (0, -1, 1, -2, 2):
                need = best < 0
                if not need.any(): break
                q = np.clip(ijk[need] + np.array([dx, dy, dz]), 0, np.array(owner.shape) - 1)
                best[need] = owner[q[:, 0], q[:, 1], q[:, 2]]
    best[best < 0] = 0
    for nm in ("prim_id", "group_id"):
        if nm in me.attributes: me.attributes.remove(me.attributes[nm])
    a = me.attributes.new("prim_id", 'INT', 'POINT'); a.data.foreach_set("value", best.astype(np.int32))
    a = me.attributes.new("group_id", 'INT', 'POINT'); a.data.foreach_set("value", gidx[best].astype(np.int32))
    body["groups"] = groups
    body["prim_names"] = [p["name"] for p in prims]
