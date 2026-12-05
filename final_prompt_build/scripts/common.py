"""Shared helpers for the pale_walker pipeline (Blender 5.3, headless)."""
import bpy, bmesh, json, math, os, sys, time, random
from mathutils import Vector, Matrix, Euler, Quaternion

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
REF = os.path.join(os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")), "..", "media", "reference.png")
FFMPEG = "ffmpeg"
CM = 0.01
BG_LIN = 0.50          # world / backdrop grey (scene linear)


def P(*a):
    return os.path.join(ROOT, *a)


def log(*a):
    print("[pw %s]" % time.strftime("%H:%M:%S"), *a, flush=True)


def load_parts():
    with open(P("parts.json")) as f:
        return json.load(f)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    return sc


# ------------------------------------------------------------------ primitives
def _basis(dirv, side):
    z = Vector(dirv).normalized() if dirv else Vector((0, 0, 1))
    s = Vector(side) if side else Vector((1, 0, 0))
    if abs(s.dot(z)) > 0.99:
        s = Vector((0, 1, 0))
    x = (s - z * s.dot(z)).normalized()
    y = z.cross(x)
    return Matrix((x, y, z)).transposed()   # columns x y z


def mesh_ellipsoid(name, c, r, dirv=None, side=None, seg=28, rings=14):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1.0)
    R = _basis(dirv, side)
    S = Matrix.Diagonal((r[0] * CM, r[1] * CM, r[2] * CM))
    M = R @ S
    for vtx in bm.verts:
        vtx.co = M @ vtx.co + Vector(c) * CM
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def mesh_capsule(name, p1, r1, p2, r2, seg=24, rings=12):
    """tapered capsule from p1 (radius r1) to p2 (radius r2), cm in, metres out"""
    p1 = Vector(p1) * CM; p2 = Vector(p2) * CM; r1 *= CM; r2 *= CM
    d = p2 - p1; L = d.length
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1.0)
    R = _basis(d.normalized() if L > 1e-6 else (0, 0, 1), (1, 0, 0) if abs(d.normalized().x) < 0.9 else (0, 1, 0))
    for vtx in bm.verts:
        x, y, z = vtx.co
        if z >= 0:
            loc = Vector((x * r2, y * r2, z * r2 + L))
        else:
            loc = Vector((x * r1, y * r1, z * r1))
        vtx.co = R @ loc + p1
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def mirror_pt(p):
    return [-p[0], p[1], p[2]] + list(p[3:])


def build_blobs(parts, groups=None, prefix="BLOB-"):
    objs = []
    for b in parts["blobs"]:
        if groups and b["group"] not in groups:
            continue
        if b.get("op") == "sub":
            continue
        sides = [("L", False)] + ([("R", True)] if b["mirror"] else [])
        for sfx, mir in sides:
            nm = prefix + b["name"] + ("." + sfx if b["mirror"] else "")
            if b["type"] == "ellipsoid":
                c = mirror_pt(b["c"]) if mir else b["c"]
                dv = b.get("dir"); sd = b.get("side")
                if mir:
                    dv = [-dv[0], dv[1], dv[2]] if dv else None
                    sd = [-sd[0], sd[1], sd[2]] if sd else None
                ob = mesh_ellipsoid(nm, c, b["r"], dv, sd)
                ob["group"] = b["group"]
                objs.append(ob)
            else:
                pts = [mirror_pt(p) if mir else p for p in b["pts"]]
                for i in range(len(pts) - 1):
                    a, c2 = pts[i], pts[i + 1]
                    ob = mesh_capsule("%s_%d" % (nm, i), a[:3], a[3], c2[:3], c2[3])
                    ob["group"] = b["group"]
                    objs.append(ob)
    return objs


# ------------------------------------------------------------------ materials
def mat_clay(name="MAT-clay", col=(0.62, 0.6, 0.57)):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*col, 1)
    bsdf.inputs["Roughness"].default_value = 0.55
    bsdf.inputs["Metallic"].default_value = 0.0
    return m


def mat_backdrop():
    m = bpy.data.materials.get("MAT-backdrop") or bpy.data.materials.new("MAT-backdrop")
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (BG_LIN, BG_LIN, BG_LIN * 1.02, 1)
    b.inputs["Roughness"].default_value = 0.9
    b.inputs["Emission Color"].default_value = (BG_LIN, BG_LIN, BG_LIN * 1.02, 1)
    b.inputs["Emission Strength"].default_value = 0.75
    return m


# ------------------------------------------------------------------ stage
def make_backdrop(parent=None):
    """seamless sweep: floor at z=0 from y=-6..+3 m, curve r=2.5 m, wall at y=+5.5"""
    me = bpy.data.meshes.new("GEO-backdrop")
    bm = bmesh.new()
    prof = []
    for y in [-8.0, -4.0, 0.0, 2.0, 3.0]:
        prof.append((y, 0.0))
    R = 2.5
    for i in range(1, 17):
        a = i / 16 * math.pi / 2
        prof.append((3.0 + R * math.sin(a), R - R * math.cos(a)))
    prof.append((3.0 + R, 8.0))
    W = 14.0
    rows = []
    for (y, z) in prof:
        rows.append([bm.verts.new((x, y, z)) for x in (-W, -W / 2, 0, W / 2, W)])
    for i in range(len(rows) - 1):
        for j in range(4):
            bm.faces.new((rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]))
    bm.normal_update()
    bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new("GEO-backdrop", me)
    bpy.context.scene.collection.objects.link(ob)
    # backdrop seen by camera and catches shadows, but does not bounce light onto the creature
    ob.visible_diffuse = False
    ob.visible_glossy = False
    ob.visible_transmission = False
    ob.data.materials.append(mat_backdrop())
    if parent:
        ob.parent = parent
    return ob


def setup_world():
    sc = bpy.context.scene
    w = bpy.data.worlds.new("WORLD-grey")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (BG_LIN * 0.9, BG_LIN * 0.9, BG_LIN * 0.92, 1)
    bg.inputs[1].default_value = 0.22
    return w


def add_area(name, loc, target, energy, size, parent=None):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = energy
    ld.shape = 'DISK'
    ld.size = size
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = Vector(loc)
    d = Vector(target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    if parent:
        ob.parent = parent
    return ob


def setup_lights(center, face_dir=Vector((0, -1, 0)), parent=None, scale=1.0):
    """key:fill:rim = 4:1:1 by irradiance at the centre (equal distance 3.2 m)"""
    c = Vector(center)
    D = 3.2
    def at(az, el):
        # az measured from the creature's facing direction, positive toward its right (-X)
        fd = Vector(face_dir).normalized()
        right = fd.cross(Vector((0, 0, 1))).normalized()  # creature right for facing -Y is -X
        v = (fd * math.cos(math.radians(az)) + right * math.sin(math.radians(az))) * math.cos(math.radians(el))
        v.z = math.sin(math.radians(el))
        return c + v * D
    E = 330.0 * scale
    key = add_area("LGT-key", at(55, 40), c, E, 2.4, parent)
    fill = add_area("LGT-fill", at(-60, 15), c, E / 4, 2.8, parent)
    rim = add_area("LGT-rim", at(170, 35), c, E / 4, 1.8, parent)
    return key, fill, rim


def add_camera(name="CAM-main", lens=80):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_width = 36
    cd.sensor_fit = 'AUTO'
    cd.clip_start = 0.05; cd.clip_end = 100
    cam = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    return cam


def frame_camera(cam, pts, az_deg, el_deg, fill=0.80, target=None, face_dir=Vector((0, -1, 0))):
    """az measured from creature facing (-Y) toward its right (-X). pts: world points."""
    pts = [Vector(p) for p in pts]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    c = (mn + mx) / 2 if target is None else Vector(target)
    fd = Vector(face_dir).normalized()
    right = fd.cross(Vector((0, 0, 1))).normalized()
    a, e = math.radians(az_deg), math.radians(el_deg)
    v = (fd * math.cos(a) + right * math.sin(a)) * math.cos(e)
    v.z = math.sin(e)
    half = math.atan(18.0 / cam.data.lens)
    dist = 4.0
    for _ in range(30):
        cam.location = c + v * dist
        cam.rotation_euler = (c - cam.location).to_track_quat('-Z', 'Y').to_euler()
        M = cam.matrix_world.inverted() if False else None
        rot = cam.rotation_euler.to_matrix()
        inv = rot.transposed()
        m = 0
        for p in pts:
            q = inv @ (p - cam.location)
            if -q.z < 1e-4:
                continue
            m = max(m, abs(q.x / -q.z), abs(q.y / -q.z))
        want = math.tan(half) * fill
        dist *= (m / want) ** 0.8
    return c, dist


def setup_render(res=960, samples=32, denoise=True, sss=True):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    cy = sc.cycles
    cy.device = 'CPU'
    cy.samples = samples
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.02
    cy.use_denoising = denoise
    try:
        cy.denoiser = 'OPENIMAGEDENOISE'
    except Exception:
        pass
    cy.max_bounces = 8
    cy.transmission_bounces = 8
    cy.transparent_max_bounces = 8
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.blur_glossy = 1.0
    sc.render.resolution_x = res
    sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.film_transparent = False
    try:
        sc.view_settings.view_transform = 'AgX'
        sc.view_settings.look = 'None'
    except Exception as ex:
        log("view transform", ex)
    sc.view_settings.exposure = -0.45
    sc.render.threads_mode = 'AUTO'
    log("RENDER DEVICE:", cy.device, "engine", sc.render.engine, "samples", samples, "res", res,
        "threads", os.cpu_count())


def render_to(path):
    sc = bpy.context.scene
    sc.render.filepath = path
    t = time.time()
    bpy.ops.render.render(write_still=True)
    log("rendered", os.path.basename(path), "%.1fs" % (time.time() - t), "device", sc.cycles.device)


def bbox_pts(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in objs:
        oe = o.evaluated_get(dg)
        for c in oe.bound_box:
            pts.append(oe.matrix_world @ Vector(c))
    return pts


def mesh_stats(obj):
    dg = bpy.context.evaluated_depsgraph_get()
    oe = obj.evaluated_get(dg)
    me = oe.to_mesh()
    n = (len(me.vertices), len(me.polygons))
    oe.to_mesh_clear()
    return n
