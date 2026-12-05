import bpy, math, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import OUT, setup_render, render_to

mode = sys.argv[sys.argv.index("--") + 1]  # turntable | walk | walk_side
sc = bpy.context.scene
setup_render(sc)
arm = bpy.data.objects["RIG"]
follow = bpy.data.objects["EMPTY-follow"]
outdir = os.path.join(OUT, mode)
os.makedirs(outdir, exist_ok=True)

if mode == "turntable":
    arm.animation_data_clear()
    follow.animation_data_clear()
    follow.location = (0, 0, 0)
    arm.location = (0, 0, 0)
    for pb in arm.pose.bones:
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
        for c in pb.constraints:
            c.enabled = False
    sc.camera = bpy.data.objects["CAM-front34"]
    for i in range(1, 73):
        p = os.path.join(outdir, "%04d.png" % i)
        if os.path.exists(p):
            continue
        arm.rotation_euler = (0, 0, 2 * math.pi * (i - 1) / 72)
        render_to(p)
else:
    sc.camera = bpy.data.objects["CAM-front34" if mode == "walk" else "CAM-side"]
    for i in range(1, 61):
        p = os.path.join(outdir, "%04d.png" % i)
        if os.path.exists(p):
            continue
        sc.frame_set(i)
        render_to(p)
print("RENDER DONE", mode)
