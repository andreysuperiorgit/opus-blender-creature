"""Quick low-sample walk preview (front 3/4 + side), resumable. -> early/walk_preview.mp4"""
import sys, os, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
SRC = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else P("scene_v02.blend")
bpy.ops.wm.open_mainfile(filepath=SRC)
setup_render(480, 8, True)
sc = bpy.context.scene
sc.cycles.use_adaptive_sampling = False
bd = bpy.data.objects["GEO-backdrop"]
for cam, az, sub in (("CAM-front34", 30, "pv_front"), ("CAM-side", 90, "pv_side")):
    os.makedirs(P("early", sub), exist_ok=True)
    sc.camera = bpy.data.objects[cam]
    bd.rotation_euler.z = math.radians(-az)
    for f in range(1, 31):
        out = P("early", sub, "%04d.png" % f)
        if os.path.exists(out): continue
        sc.frame_set(f)
        render_to(out)
F = FFMPEG
tmpl = lambda s: P("early", s, "%04d.png")
cmd = [F, "-y", "-loglevel", "error", "-stream_loop", "1", "-framerate", "30", "-i", tmpl("pv_front"),
       "-stream_loop", "1", "-framerate", "30", "-i", tmpl("pv_side"),
       "-filter_complex", "[0][1]hstack", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
       P("early", "walk_preview.mp4")]
subprocess.run(cmd, check=True)
log("preview written")
