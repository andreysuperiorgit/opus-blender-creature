import sys, os, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

parts = load_parts()
STEPS = [
    ("01_blockin_a.png", {"torso", "neck", "head"}),
    ("02_blockin_b.png", {"torso", "neck", "head", "leg", "arm", "ear"}),
    ("03_blockin_full.png", None),
]
random.seed(3)
for fn, groups in STEPS:
    out = P("steps", fn)
    if os.path.exists(out) and "--force" not in sys.argv:
        log("skip", fn); continue
    reset_scene()
    objs = build_blobs(parts, groups)
    for o in objs:
        t = random.uniform(-0.04, 0.04)
        m = mat_clay("MAT-clay_%d" % (len(bpy.data.materials) % 6), (0.62 + t, 0.58 + t, 0.54 + t))
        o.data.materials.append(m)
        for p in o.data.polygons:
            p.use_smooth = True
    log(fn, "primitives:", len(objs))
    setup_world(); make_backdrop()
    allp = build_blobs(parts) if groups else objs
    pts = bbox_pts(allp)
    if groups:
        for o in allp:
            bpy.data.objects.remove(o)
    cam = add_camera()
    c, d = frame_camera(cam, pts, 30, 4, 0.80)
    setup_lights(c)
    setup_render(960, 24, True)
    render_to(out)
bpy.ops.wm.save_as_mainfile(filepath=P("tmp", "blockin.blend"))
