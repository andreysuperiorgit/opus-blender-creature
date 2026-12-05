"""Final renders, resumable (skips existing frames).
walk/0001-0030 (CAM-front34) + walk_side/0001-0030 (CAM-side), frames 31-60 are copies of
1-30 (the camera follows the creature at constant speed, so frame 31 == frame 1 in view);
turntable/0001-0072: relaxed pose, one linear 360 degree turn.
usage: blender -b scene_v03.blend -P s10_render.py -- [walk|side|turn|all] [samples]"""
import sys, os, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import rigwalk
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
WHAT = argv[0] if argv else "all"
SAMPLES = int(argv[1]) if len(argv) > 1 else 32
sc = bpy.context.scene
setup_render(960, SAMPLES, True)
sc.cycles.adaptive_threshold = 0.015
bd = bpy.data.objects["GEO-backdrop"]
body = bpy.data.objects["GEO-body"]
log("GEO-body render verts/faces", mesh_stats(body))


def walk(cam_name, az, sub):
    os.makedirs(P(sub), exist_ok=True)
    sc.camera = bpy.data.objects[cam_name]
    bd.rotation_euler.z = math.radians(-az)
    for f in range(1, 31):
        out = P(sub, "%04d.png" % f)
        if os.path.exists(out): continue
        sc.frame_set(f)
        render_to(out)
    for f in range(31, 61):
        dst = P(sub, "%04d.png" % f)
        if not os.path.exists(dst):
            shutil.copyfile(P(sub, "%04d.png" % (f - 30)), dst)


if WHAT in ("walk", "all"):
    walk("CAM-front34", 30, "walk")
if WHAT in ("side", "all"):
    walk("CAM-side", 90, "walk_side")
if WHAT in ("turn", "all"):
    os.makedirs(P("turntable"), exist_ok=True)
    rig = bpy.data.objects["RIG-pale"]
    parts = load_parts()
    wk = rigwalk.Walker(rig, body, parts); wk.lift = 0.05; wk.plant_bias = 0.0
    rig.animation_data.action = None
    fol = bpy.data.objects["EMPTY-follow"]
    if fol.animation_data: fol.animation_data.action = None
    fol.location = (0, 0, 0)
    basis, posem, info = wk.pose(0.0, stand=True)
    rigwalk.apply_static(rig, basis)
    bpy.context.view_layer.update()
    cam = bpy.data.objects["CAM-front34"]
    cam.parent = None
    sc.camera = cam
    co = [body.matrix_world @ v.co for v in list(body.data.vertices)[::40]]
    dg = bpy.context.evaluated_depsgraph_get()
    me = body.evaluated_get(dg).to_mesh()
    pts = [Vector(v.co) for v in list(me.vertices)[::40]]
    body.evaluated_get(dg).to_mesh_clear()
    allp = []
    for k in range(8):
        R = Matrix.Rotation(2 * math.pi * k / 8, 3, 'Z')
        allp += [R @ p for p in pts]
    frame_camera(cam, allp, 15, 5, 0.86, target=Vector((0, 0, 0.72)))
    bd.rotation_euler.z = math.radians(-15)
    for i in range(1, 73):
        out = P("turntable", "%04d.png" % i)
        if os.path.exists(out): continue
        rig.rotation_euler.z = 2 * math.pi * (i - 1) / 72
        bpy.context.view_layer.update()
        render_to(out)
log("render job done", WHAT)
