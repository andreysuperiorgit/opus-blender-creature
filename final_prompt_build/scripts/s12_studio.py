"""SHARED STUDIO for a fair comparison of builds. Replaces only lights, world, floor and camera;
model, materials and animation are untouched.
usage: blender -b <scene.blend> -P s12_studio.py -- <still|turn|walk|walk_side|head> <outdir> [threads]
- head: head+shoulders close-up from the turntable frame-1 angle, PW_STUDIO_RES (default 1920), name PW_HEAD_NAME
- still: output name PW_STILL_NAME (default steps_final.png)
- world: mid-grey 0.20 linear seen by the camera, 0.05 for lighting (no grey bounce wash-out)
- floor sweep: diffuse 0.20, receives shadows, does not bounce onto the subject
- lights: area key:fill:rim = 4:1:1 by irradiance, parented to the camera rig
- camera 80 mm, 3/4 front az 30 el 4 (walk_side: az 90 el 2), subject fills ~82% of frame height
- AgX, exposure STUDIO_EXPOSURE for every build, Cycles CPU 32 samples + OIDN, 960x960
- walk: a follow rig moves at the subject's fitted average speed; turn: camera rig orbits 360 deg / 72
Resumable: existing frames are skipped."""
import bpy, sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (log, setup_render, render_to, add_camera, frame_camera, setup_lights,
                    make_backdrop, Vector, Matrix)
import numpy as np

STUDIO_EXPOSURE = 0.0
BG = 0.20
argv = sys.argv[sys.argv.index("--") + 1:]
MODE, OUT = argv[0], argv[1]
THREADS = int(argv[2]) if len(argv) > 2 else 0
sc = bpy.context.scene

# ---------------------------------------------------------------- subject
meshes = [o for o in bpy.data.objects if o.type == 'MESH' and not o.hide_render]
for o in list(bpy.data.objects):
    if o.type == 'LIGHT' or o.name in ("FLOOR", "GEO-backdrop") or o.name.startswith("STUDIO-"):
        bpy.data.objects.remove(o)
meshes = [o for o in bpy.data.objects if o.type == 'MESH' and not o.hide_render]
body = max(meshes, key=lambda o: len(o.data.vertices))
rig = body.parent if body.parent and body.parent.type == 'ARMATURE' else None
log("studio subject", body.name, "rig", rig.name if rig else None, "mode", MODE)

# pose: own build -> relaxed stand pose for still/turn; other builds -> their frame 1
STATIC = MODE in ("still", "turn", "head")
if STATIC and rig is not None and rig.name == "RIG-pale":
    import rigwalk
    from common import load_parts
    rig.animation_data.action = None
    wk = rigwalk.Walker(rig, body, load_parts()); wk.lift = 0.05; wk.plant_bias = 0.0
    basis, _, _ = wk.pose(0.0, stand=True)
    rigwalk.apply_static(rig, basis)
    for o in bpy.data.objects:
        if o.name == "EMPTY-follow" and o.animation_data:
            o.animation_data.action = None; o.location = (0, 0, 0)
sc.frame_set(1)
bpy.context.view_layer.update()


def body_pts(frame=None, step=40):
    if frame is not None:
        sc.frame_set(frame)
    dg = bpy.context.evaluated_depsgraph_get()
    oe = body.evaluated_get(dg)
    me = oe.to_mesh()
    M = np.array(body.matrix_world)
    co = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)[::step]
    oe.to_mesh_clear()
    return co @ M[:3, :3].T + M[:3, 3]


# ---------------------------------------------------------------- world, render
w = bpy.data.worlds.new("STUDIO-world"); sc.world = w; w.use_nodes = True
nt = w.node_tree; nt.nodes.clear()
outn = nt.nodes.new("ShaderNodeOutputWorld")
lp = nt.nodes.new("ShaderNodeLightPath")
b_cam = nt.nodes.new("ShaderNodeBackground"); b_cam.inputs[0].default_value = (BG, BG, BG * 1.02, 1); b_cam.inputs[1].default_value = 1.0
b_amb = nt.nodes.new("ShaderNodeBackground"); b_amb.inputs[0].default_value = (1, 1, 1, 1); b_amb.inputs[1].default_value = 0.05
mix = nt.nodes.new("ShaderNodeMixShader")
nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
nt.links.new(b_amb.outputs[0], mix.inputs[1]); nt.links.new(b_cam.outputs[0], mix.inputs[2])
nt.links.new(mix.outputs[0], outn.inputs[0])
setup_render(960, 32, True)
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'None'
sc.view_settings.exposure = STUDIO_EXPOSURE
sc.cycles.adaptive_threshold = 0.02
if THREADS:
    sc.render.threads_mode = 'FIXED'; sc.render.threads = THREADS
log("STUDIO exposure", STUDIO_EXPOSURE, "bg", BG, "threads", THREADS or "auto", "device", sc.cycles.device)

# ---------------------------------------------------------------- rig: follow (walk) or pivot (still/turn)
rigE = bpy.data.objects.new("STUDIO-rig", None); sc.collection.objects.link(rigE)
if STATIC:
    P0 = body_pts()
    C = Vector(((P0[:, 0].min() + P0[:, 0].max()) / 2, (P0[:, 1].min() + P0[:, 1].max()) / 2, 0))
    local = [Vector(p) - C for p in P0]
    allp = []
    for k in range(8):
        R = Matrix.Rotation(2 * math.pi * k / 8, 3, 'Z')
        allp += [R @ p for p in local]
    frame_pts = allp if MODE == "turn" else local
    if MODE == "head":
        zs = [p.z for p in local]; z1 = max(zs); z0 = min(zs)
        frame_pts = [p for p in local if p.z > z1 - 0.30 * (z1 - z0)]
    track = None
else:
    fs = list(range(1, 61, 6)) + [60]
    cents = []; samples = {}
    for f in fs:
        P = body_pts(f, 60); samples[f] = P
        cents.append(((P[:, 0].min() + P[:, 0].max()) / 2, (P[:, 1].min() + P[:, 1].max()) / 2))
    cents = np.array(cents); F = np.array(fs, float)
    ax, bx = np.polyfit(F, cents[:, 0], 1); ay, by = np.polyfit(F, cents[:, 1], 1)
    track = lambda f: Vector((ax * f + bx, ay * f + by, 0.0))
    frame_pts = []
    for f, P in samples.items():
        frame_pts += [Vector(p) - track(f) for p in P]
    log("follow speed %.3f m/frame (x %.4f, y %.4f)" % (math.hypot(ax, ay), ax, ay))
zc = max(p.z for p in frame_pts) * 0.5
if MODE == "head":
    zc = (max(p.z for p in frame_pts) + min(p.z for p in frame_pts)) / 2
az, el = (90, 2) if MODE == "walk_side" else (30, 4)
cam = add_camera("STUDIO-cam", 80); cam.parent = rigE
if MODE == "head":
    xs = [p.x for p in frame_pts]; ys = [p.y for p in frame_pts]
    tgt = Vector(((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, zc))
    frame_camera(cam, frame_pts, az, el, 0.90, target=tgt)
else:
    frame_camera(cam, frame_pts, az, el, 0.82, target=Vector((0, 0, zc)))
setup_lights(Vector((0, 0, zc)), parent=rigE)
for o in bpy.data.objects:
    if o.name.startswith("LGT-"):
        o.name = "STUDIO-" + o.name
bd = make_backdrop(rigE); bd.name = "STUDIO-floor"
bd.rotation_euler.z = math.radians(-az)
m = bd.data.materials[0]
bsdf = m.node_tree.nodes.get("Principled BSDF")
bsdf.inputs["Base Color"].default_value = (BG, BG, BG * 1.02, 1)
bsdf.inputs["Emission Strength"].default_value = 0.0
sc.camera = cam

# ---------------------------------------------------------------- render
if MODE == "still":
    rigE.location = C
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, os.environ.get("PW_STILL_NAME", "steps_final.png"))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    render_to(out)
elif MODE == "head":
    rigE.location = C
    res = int(os.environ.get("PW_STUDIO_RES", "1920"))
    sc.render.resolution_x = res; sc.render.resolution_y = res
    d = os.path.join(OUT, "head"); os.makedirs(d, exist_ok=True)
    render_to(os.path.join(d, os.environ.get("PW_HEAD_NAME", "head.png")))
elif MODE == "turn":
    d = os.path.join(OUT, "turntable"); os.makedirs(d, exist_ok=True)
    rigE.location = C
    for i in range(1, 73):
        out = os.path.join(d, "%04d.png" % i)
        if os.path.exists(out): continue
        rigE.rotation_euler.z = 2 * math.pi * (i - 1) / 72
        sc.frame_set(1)
        render_to(out)
else:
    d = os.path.join(OUT, MODE); os.makedirs(d, exist_ok=True)
    ONLY30 = os.environ.get("PW_STUDIO_ONLY30") == "1"
    for f in range(1, 61):
        out = os.path.join(d, "%04d.png" % f)
        if os.path.exists(out): continue
        if ONLY30 and f > 30:
            import shutil
            shutil.copyfile(os.path.join(d, "%04d.png" % (f - 30)), out); continue
        rigE.location = track(f)
        sc.frame_set(f)
        render_to(out)
log("studio done", MODE, OUT)
