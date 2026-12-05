import bpy, os
import numpy as np

OUT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
BG = np.array([0.80, 0.805, 0.815], dtype=np.float32)  # light grey studio (display values)


def setup_render(scene):
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 32
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    except Exception:
        pass
    scene.cycles.max_bounces = 6
    scene.view_settings.view_transform = 'AgX'
    scene.render.resolution_x = 960
    scene.render.resolution_y = 960
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.use_persistent_data = True
    scene.render.fps = 30


def render_to(path):
    """Render with transparent film + shadow catcher, then composite over flat grey."""
    scene = bpy.context.scene
    tmp = path + ".tmp.png"
    scene.render.filepath = tmp
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(tmp)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    a = px[:, 3:4]
    rgb = px[:, :3] * a + BG * (1 - a)
    out = np.concatenate([rgb, np.ones_like(a)], 1)
    new = bpy.data.images.new("comp_out", w, h, alpha=False)
    new.pixels.foreach_set(out.ravel())
    new.filepath_raw = path
    new.file_format = 'PNG'
    new.save()
    bpy.data.images.remove(img)
    bpy.data.images.remove(new)
    os.remove(tmp)
