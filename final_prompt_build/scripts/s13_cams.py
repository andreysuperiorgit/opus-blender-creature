"""Keep the SAME cameras between scene versions.
dump: blender -b scene_v03.blend -P s13_cams.py -- dump cams.json
apply: blender -b scene_v04.blend -P s13_cams.py -- apply cams.json   (saves the file)"""
import bpy, sys, json
argv = sys.argv[sys.argv.index("--") + 1:]
mode, path = argv[0], argv[1]
names = ("CAM-front34", "CAM-side")
if mode == "dump":
    d = {}
    for n in names:
        c = bpy.data.objects[n]
        d[n] = dict(loc=list(c.location), rot=list(c.rotation_euler), lens=c.data.lens,
                    parent=c.parent.name if c.parent else None)
    json.dump(d, open(path, "w"), indent=1)
    print("[pw] cameras dumped", d)
else:
    d = json.load(open(path))
    for n in names:
        c = bpy.data.objects[n]
        c.location = d[n]["loc"]; c.rotation_euler = d[n]["rot"]; c.data.lens = d[n]["lens"]
    bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)
    print("[pw] cameras applied from", path)
