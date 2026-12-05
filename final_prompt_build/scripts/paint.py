"""Procedural materials and paint attributes for the pale walker."""
import bpy, math
import numpy as np
from mathutils import Vector

CM = 0.01


def compute_attributes(body, parts):
    me = body.data
    nv = len(me.vertices)
    co = np.zeros(nv * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    nr = np.zeros(nv * 3); me.vertices.foreach_get("normal", nr); nr = nr.reshape(-1, 3)
    groups = list(body["groups"])
    gid = np.zeros(nv, np.int32); me.attributes["group_id"].data.foreach_get("value", gid)
    g = {n: (gid == i) for i, n in enumerate(groups)}
    J = parts["joints"]
    # pass 3: veins only where the ref shows them: temples, inner arms, sides of the chest (+ faint neck)
    vm = np.full(nv, 0.25)
    vm[g['arm'] | g['hand']] = 0.75; vm[g['leg']] = 0.55; vm[g['head']] = 0.7
    vm[g['torso'] & (co[:, 2] > 1.0)] = 0.65
    hcz = J["head_c"][2] * CM
    temples = g["head"] & (np.abs(co[:, 0]) > 0.038) & (co[:, 2] > hcz - 0.04)
    vm[temples] = 1.0
    crown = g["head"] & (co[:, 2] > hcz + 0.02)
    vm[crown] = np.maximum(vm[crown], 0.6)
    inner_arm = (g["arm"] | g["hand"]) & (np.sign(co[:, 0]) * nr[:, 0] < -0.15)
    vm[inner_arm] = 1.0
    chest_side = g["torso"] & (co[:, 2] > 1.00) & (co[:, 2] < 1.22) & (np.abs(co[:, 0]) > 0.055)
    vm[chest_side] = 0.9
    vm[g["neck"] & (np.abs(co[:, 0]) > 0.02)] = 0.5
    # darker joints and fingertips
    jd = np.zeros(nv)
    def add(p, r, s=1.0):
        for sx in (1, -1):
            q = np.array([p[0] * sx, p[1], p[2]]) * CM
            d = np.linalg.norm(co - q, axis=1)
            np.maximum(jd, s * np.exp(-(d / (r * CM)) ** 2), out=jd)
    for n, r, s in (("knee", 3.2, 0.9), ("elbow", 2.6, 0.9), ("ankle", 2.6, 0.6), ("wrist", 1.8, 0.5),
                    ("knuckle_mid", 2.0, 0.5), ("finger_tip_index", 1.4, 1.0), ("finger_tip_middle", 1.4, 1.0),
                    ("finger_tip_ring", 1.4, 1.0), ("thumb_tip", 1.4, 1.0)):
        add(J[n], r, s)
    for t in parts["toe_tips"]:
        add(t, 1.6, 0.9)
    add(J["nose_tip"], 1.3, 1.0)
    add(J["mouth_c"], 1.6, 0.2)
    jd[g["hand"]] = np.maximum(jd[g["hand"]], 0.35)
    jd[g["foot"]] = np.maximum(jd[g["foot"]], 0.35)
    for b in parts["blobs"]:
        if b["name"].startswith(("fknuckle_", "knuckle_", "toe_knuckle")):
            add(b["c"], 1.0, 0.55)
    # ear inner (front face of the ear leaf) and concha
    ax = parts["ear_axes"]; t = np.array(ax["t"])
    ei = np.zeros(nv)
    for sx in (1, -1):
        tt = t.copy(); tt[0] *= sx
        sel = g["ear"] & (co[:, 0] * sx > 0)
        dp = (nr[sel] @ tt)
        ei[sel] = np.clip((dp - 0.05) / 0.5, 0, 1)
    # head near ear root slightly pink too
    pk = np.zeros(nv)
    def addp(p, r, s_=1.0, mirror=False):
        for sx in ((1, -1) if mirror else (1,)):
            q = np.array([p[0] * sx, p[1], p[2]]) * CM
            np.maximum(pk, s_ * np.exp(-(np.linalg.norm(co - q, axis=1) / (r * CM)) ** 2), out=pk)
    addp(J["nose_tip"], 1.6, 1.0)
    addp(J["mouth_c"], 1.8, 0.25)
    for n_ in ("finger_tip_index", "finger_tip_middle", "finger_tip_ring", "thumb_tip"):
        addp(J[n_], 1.3, 0.55, True)
    for t_ in parts["toe_tips"]:
        addp(t_, 1.4, 0.5, True)
    if "pink" in me.attributes: me.attributes.remove(me.attributes["pink"])
    a_ = me.attributes.new("pink", 'FLOAT', 'POINT'); a_.data.foreach_set("value", pk.astype(np.float32))
    em = g["ear"].astype(float)
    for nm, val in (("vein_mask", vm), ("joint_dark", np.clip(jd, 0, 1)), ("ear_inner", ei), ("ear_mask", em)):
        if nm in me.attributes: me.attributes.remove(me.attributes[nm])
        a = me.attributes.new(nm, 'FLOAT', 'POINT'); a.data.foreach_set("value", val.astype(np.float32))
    if "rest_co" in me.attributes: me.attributes.remove(me.attributes["rest_co"])
    a = me.attributes.new("rest_co", 'FLOAT_VECTOR', 'POINT'); a.data.foreach_set("vector", co.astype(np.float32).ravel())
    for nm in ("mouth", "gum"):
        if nm not in me.attributes:
            me.attributes.new(nm, 'FLOAT', 'POINT')


def _n(nt, typ, loc, **kw):
    n = nt.nodes.new(typ); n.location = loc
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def mat_skin(params=None):
    P = dict(base1=(0.80, 0.765, 0.735), base2=(0.76, 0.735, 0.715), vein=(0.50, 0.56, 0.72), vein_amt=0.9,
             joint=(0.80, 0.60, 0.57), ear=(0.84, 0.70, 0.66), mouth=(0.04, 0.015, 0.015), sss=0.55,
             sss_scale=0.012, rough=0.33, coat=0.35, bump=0.15)
    if params: P.update(params)
    m = bpy.data.materials.get("MAT-skin") or bpy.data.materials.new("MAT-skin")
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = _n(nt, "ShaderNodeOutputMaterial", (1400, 0))
    bs = _n(nt, "ShaderNodeBsdfPrincipled", (1100, 0))
    nt.links.new(bs.outputs[0], out.inputs[0])
    L = nt.links.new
    def attr(name, x, y, kind='FAC'):
        a = _n(nt, "ShaderNodeAttribute", (x, y)); a.attribute_name = name; a.attribute_type = 'GEOMETRY'
        return a
    rc = attr("rest_co", -1400, 0)
    # base colour variation
    nz = _n(nt, "ShaderNodeTexNoise", (-1100, 300)); nz.inputs["Scale"].default_value = 9.0; nz.inputs["Detail"].default_value = 4
    L(rc.outputs["Vector"], nz.inputs["Vector"])
    mixb = _n(nt, "ShaderNodeMix", (-800, 300)); mixb.data_type = 'RGBA'
    mixb.inputs[6].default_value = (*P["base1"], 1); mixb.inputs[7].default_value = (*P["base2"], 1)
    rmp = _n(nt, "ShaderNodeMapRange", (-950, 450)); rmp.inputs[1].default_value = 0.35; rmp.inputs[2].default_value = 0.7
    L(nz.outputs["Fac"], rmp.inputs[0]); L(rmp.outputs[0], mixb.inputs[0])
    # veins: distorted voronoi edges, two scales
    def veins(scale, width, y):
        dn = _n(nt, "ShaderNodeTexNoise", (-1250, y + 120)); dn.inputs["Scale"].default_value = scale * 0.35
        dn.inputs["Detail"].default_value = 3
        L(rc.outputs["Vector"], dn.inputs["Vector"])
        sub = _n(nt, "ShaderNodeVectorMath", (-1100, y + 120)); sub.operation = 'SUBTRACT'
        L(dn.outputs["Color"], sub.inputs[0]); sub.inputs[1].default_value = (0.5, 0.5, 0.5)
        sc = _n(nt, "ShaderNodeVectorMath", (-1000, y + 120)); sc.operation = 'SCALE'
        L(sub.outputs[0], sc.inputs[0]); sc.inputs["Scale"].default_value = 0.6 / scale
        ad = _n(nt, "ShaderNodeVectorMath", (-900, y + 120)); ad.operation = 'ADD'
        L(rc.outputs["Vector"], ad.inputs[0]); L(sc.outputs[0], ad.inputs[1])
        # meandering branching lines: |noise - 0.5| close to zero (ridged noise)
        vo = _n(nt, "ShaderNodeTexNoise", (-750, y)); vo.inputs["Scale"].default_value = scale * 0.45
        vo.inputs["Detail"].default_value = 0.0; vo.inputs["Roughness"].default_value = 0.5
        L(ad.outputs[0], vo.inputs["Vector"])
        dv = _n(nt, "ShaderNodeMath", (-650, y)); dv.operation = 'SUBTRACT'; dv.inputs[1].default_value = 0.5
        L(vo.outputs["Fac"], dv.inputs[0])
        ab = _n(nt, "ShaderNodeMath", (-600, y)); ab.operation = 'ABSOLUTE'
        L(dv.outputs[0], ab.inputs[0])
        mr = _n(nt, "ShaderNodeMapRange", (-550, y)); mr.inputs[1].default_value = 0.0; mr.inputs[2].default_value = width
        mr.inputs[3].default_value = 1.0; mr.inputs[4].default_value = 0.0
        L(ab.outputs[0], mr.inputs[0])
        return mr
    v1 = veins(22.0, 0.04, -100)
    v2 = veins(48.0, 0.022, -400)
    # break up continuity with a mask noise
    mn = _n(nt, "ShaderNodeTexNoise", (-750, -650)); mn.inputs["Scale"].default_value = 5.0
    L(rc.outputs["Vector"], mn.inputs["Vector"])
    mnr = _n(nt, "ShaderNodeMapRange", (-550, -650)); mnr.inputs[1].default_value = 0.30; mnr.inputs[2].default_value = 0.50
    L(mn.outputs["Fac"], mnr.inputs[0])
    v2w = _n(nt, "ShaderNodeMath", (-400, -400)); v2w.operation = 'MULTIPLY'; v2w.inputs[1].default_value = 0.5
    L(v2.outputs[0], v2w.inputs[0])
    vmax = _n(nt, "ShaderNodeMath", (-300, -200)); vmax.operation = 'MAXIMUM'
    L(v1.outputs[0], vmax.inputs[0]); L(v2w.outputs[0], vmax.inputs[1])
    vmask = attr("vein_mask", -550, -850)
    vm1 = _n(nt, "ShaderNodeMath", (-200, -300)); vm1.operation = 'MULTIPLY'
    L(vmax.outputs[0], vm1.inputs[0]); L(mnr.outputs[0], vm1.inputs[1])
    vm2 = _n(nt, "ShaderNodeMath", (-100, -300)); vm2.operation = 'MULTIPLY'
    L(vm1.outputs[0], vm2.inputs[0]); L(vmask.outputs["Fac"], vm2.inputs[1])
    vm3 = _n(nt, "ShaderNodeMath", (0, -300)); vm3.operation = 'MULTIPLY'; vm3.inputs[1].default_value = P["vein_amt"]
    L(vm2.outputs[0], vm3.inputs[0])
    mixv = _n(nt, "ShaderNodeMix", (100, 200)); mixv.data_type = 'RGBA'
    L(vm3.outputs[0], mixv.inputs[0]); L(mixb.outputs[2], mixv.inputs[6]); mixv.inputs[7].default_value = (*P["vein"], 1)
    # joints
    jd = attr("joint_dark", 0, 500)
    jm = _n(nt, "ShaderNodeMath", (150, 500)); jm.operation = 'MULTIPLY'; jm.inputs[1].default_value = 0.45
    L(jd.outputs["Fac"], jm.inputs[0])
    mixj = _n(nt, "ShaderNodeMix", (300, 250)); mixj.data_type = 'RGBA'
    L(jm.outputs[0], mixj.inputs[0]); L(mixv.outputs[2], mixj.inputs[6]); mixj.inputs[7].default_value = (*P["joint"], 1)
    ei = attr("ear_inner", 300, 600)
    eim = _n(nt, "ShaderNodeMath", (450, 600)); eim.operation = 'MULTIPLY'; eim.inputs[1].default_value = 0.45
    L(ei.outputs["Fac"], eim.inputs[0])
    emk = attr("ear_mask", 300, 750)
    emb = _n(nt, "ShaderNodeMath", (400, 750)); emb.operation = 'MULTIPLY'; emb.inputs[1].default_value = 0.0
    L(emk.outputs["Fac"], emb.inputs[0])
    emx = _n(nt, "ShaderNodeMath", (480, 700)); emx.operation = 'MAXIMUM'
    L(eim.outputs[0], emx.inputs[0]); L(emb.outputs[0], emx.inputs[1])
    eim = emx
    mixe = _n(nt, "ShaderNodeMix", (500, 250)); mixe.data_type = 'RGBA'
    L(eim.outputs[0], mixe.inputs[0]); L(mixj.outputs[2], mixe.inputs[6]); mixe.inputs[7].default_value = (*P["ear"], 1)
    mo = attr("mouth", 500, 600)
    mixm = _n(nt, "ShaderNodeMix", (700, 250)); mixm.data_type = 'RGBA'
    L(mo.outputs["Fac"], mixm.inputs[0]); L(mixe.outputs[2], mixm.inputs[6]); mixm.inputs[7].default_value = (*P["mouth"], 1)
    pka = attr("pink", 600, 800)
    mixp = _n(nt, "ShaderNodeMix", (790, 250)); mixp.data_type = 'RGBA'
    pkm = _n(nt, "ShaderNodeMath", (700, 850)); pkm.operation = 'MULTIPLY'; pkm.inputs[1].default_value = 0.75
    L(pka.outputs["Fac"], pkm.inputs[0]); L(pkm.outputs[0], mixp.inputs[0])
    L(mixm.outputs[2], mixp.inputs[6]); mixp.inputs[7].default_value = (0.86, 0.52, 0.52, 1)
    gu = attr("gum", 700, 700)
    mixg = _n(nt, "ShaderNodeMix", (880, 250)); mixg.data_type = 'RGBA'
    L(gu.outputs["Fac"], mixg.inputs[0]); L(mixp.outputs[2], mixg.inputs[6]); mixg.inputs[7].default_value = (0.32, 0.05, 0.06, 1)
    L(mixg.outputs[2], bs.inputs["Base Color"])
    # subsurface
    bs.inputs["Subsurface Weight"].default_value = P["sss"]
    bs.inputs["Subsurface Radius"].default_value = (0.9, 0.6, 0.45)  # pass 5: less red scatter (no pink neck/chest)
    bs.inputs["Subsurface Scale"].default_value = P["sss_scale"]
    bs.inputs["Metallic"].default_value = 0.0
    # roughness variation (damp skin)
    rn = _n(nt, "ShaderNodeTexNoise", (500, -300)); rn.inputs["Scale"].default_value = 22.0
    L(rc.outputs["Vector"], rn.inputs["Vector"])
    rr = _n(nt, "ShaderNodeMapRange", (700, -300))
    rr.inputs[3].default_value = P["rough"] - 0.14; rr.inputs[4].default_value = P["rough"] + 0.14
    L(rn.outputs["Fac"], rr.inputs[0])
    rm = _n(nt, "ShaderNodeMix", (880, -300)); rm.data_type = 'FLOAT'
    L(mo.outputs["Fac"], rm.inputs[0]); L(rr.outputs[0], rm.inputs[2]); rm.inputs[3].default_value = 0.22
    L(rm.outputs[0], bs.inputs["Roughness"])
    bs.inputs["Coat Weight"].default_value = P["coat"]
    bs.inputs["Coat Roughness"].default_value = 0.2
    # bump: pores + raised veins
    pn = _n(nt, "ShaderNodeTexNoise", (500, -600)); pn.inputs["Scale"].default_value = 340.0; pn.inputs["Detail"].default_value = 6
    L(rc.outputs["Vector"], pn.inputs["Vector"])
    hsum = _n(nt, "ShaderNodeMath", (700, -600)); hsum.operation = 'MULTIPLY_ADD'
    L(vm2.outputs[0], hsum.inputs[0]); hsum.inputs[1].default_value = 0.6; L(pn.outputs["Fac"], hsum.inputs[2])
    wn = _n(nt, "ShaderNodeTexNoise", (500, -800)); wn.inputs["Scale"].default_value = 120.0; wn.inputs["Detail"].default_value = 3
    L(rc.outputs["Vector"], wn.inputs["Vector"])
    wd = _n(nt, "ShaderNodeMath", (650, -800)); wd.operation = 'SUBTRACT'; wd.inputs[1].default_value = 0.5
    L(wn.outputs["Fac"], wd.inputs[0])
    wa = _n(nt, "ShaderNodeMath", (700, -800)); wa.operation = 'ABSOLUTE'; L(wd.outputs[0], wa.inputs[0])
    wr_ = _n(nt, "ShaderNodeMapRange", (750, -800)); wr_.inputs[2].default_value = 0.05
    wr_.inputs[3].default_value = 0.0; wr_.inputs[4].default_value = 0.4
    L(wa.outputs[0], wr_.inputs[0])
    hs2 = _n(nt, "ShaderNodeMath", (820, -700)); hs2.operation = 'ADD'
    L(hsum.outputs[0], hs2.inputs[0]); L(wr_.outputs[0], hs2.inputs[1])
    bump = _n(nt, "ShaderNodeBump", (900, -600)); bump.inputs["Strength"].default_value = P["bump"]
    bump.inputs["Distance"].default_value = 0.0006
    L(hs2.outputs[0], bump.inputs["Height"]); L(bump.outputs[0], bs.inputs["Normal"])
    # translucent ear membrane: separate principled with strong, wide subsurface, mixed by ear_mask
    be = _n(nt, "ShaderNodeBsdfPrincipled", (1100, -500))
    L(mixg.outputs[2], be.inputs["Base Color"])
    be.inputs["Subsurface Weight"].default_value = 0.6
    be.inputs["Subsurface Radius"].default_value = (0.9, 0.55, 0.4)
    be.inputs["Subsurface Scale"].default_value = 0.012
    be.inputs["Roughness"].default_value = 0.33
    be.inputs["Coat Weight"].default_value = 0.2
    L(bump.outputs[0], be.inputs["Normal"])
    em = attr("ear_mask", 1100, 400)
    ms = _n(nt, "ShaderNodeMixShader", (1300, 0))
    L(em.outputs["Fac"], ms.inputs[0]); L(bs.outputs[0], ms.inputs[1]); L(be.outputs[0], ms.inputs[2])
    L(ms.outputs[0], out.inputs[0])
    return m


def simple_mat(name, base, rough, sss=0.0, coat=0.0, trans=0.0, ior=1.45):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*base, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = 0.0
    b.inputs["Subsurface Weight"].default_value = sss
    b.inputs["Subsurface Radius"].default_value = (1.0, 0.6, 0.4)
    b.inputs["Subsurface Scale"].default_value = 0.002
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Transmission Weight"].default_value = trans
    b.inputs["IOR"].default_value = ior
    return m


def apply_materials(body, parts, skin_params=None):
    compute_attributes(body, parts)
    skin = mat_skin(skin_params)
    body.data.materials.clear(); body.data.materials.append(skin)
    teeth = simple_mat("MAT-teeth", (0.86, 0.84, 0.78), 0.25, sss=0.25, coat=0.35)
    spine = simple_mat("MAT-spine", (0.95, 0.95, 0.97), 0.06, sss=0.0, coat=0.0, trans=0.95, ior=1.45)
    nail = simple_mat("MAT-nail", (0.80, 0.77, 0.72), 0.3, sss=0.2, coat=0.4)
    for o in bpy.data.objects:
        if o.type != 'MESH' or o == body: continue
        if o.name.startswith("GEO-teeth"): mt = teeth
        elif o.name.startswith("GEO-spines"): mt = spine
        elif o.name.startswith("GEO-nail"): mt = nail
        else: continue
        o.data.materials.clear(); o.data.materials.append(mt)
