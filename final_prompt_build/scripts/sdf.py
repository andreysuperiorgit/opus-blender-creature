"""Smooth-union SDF of all clay blobs (ellipsoids + tapered capsules) on a voxel grid,
meshed with naive surface nets (numpy). Units: cm in, metres out."""
import numpy as np, math, time


def _basis(dirv, side):
    z = np.array(dirv if dirv else (0, 0, 1), float); z /= np.linalg.norm(z)
    s = np.array(side if side else (1, 0, 0), float)
    if abs(s.dot(z)) > 0.99:
        s = np.array((0, 1, 0), float)
    x = s - z * s.dot(z); x /= np.linalg.norm(x)
    y = np.cross(z, x)
    return np.stack([x, y, z], 1)   # columns


def sd_ellipsoid(P, c, r, R):
    q = (P - c) @ R          # local coords
    r = np.asarray(r, float)
    k0 = np.linalg.norm(q / r, axis=-1)
    k1 = np.linalg.norm(q / (r * r), axis=-1)
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)


def sd_roundcone(P, a, b, r1, r2):
    ba = b - a; l2 = ba.dot(ba); rr = r1 - r2; a2 = l2 - rr * rr; il2 = 1.0 / l2
    pa = P - a
    y = pa @ ba
    z = y - l2
    x2v = pa * l2 - y[..., None] * ba
    x2 = np.einsum('...i,...i->...', x2v, x2v)
    y2 = y * y * l2
    z2 = z * z * l2
    k = np.sign(rr) * rr * rr * x2
    d3 = (np.sqrt(np.maximum(x2 * a2 * il2, 0)) + y * rr) * il2 - r1
    d1 = np.sqrt(x2 + z2) * il2 - r2
    d2 = np.sqrt(x2 + y2) * il2 - r1
    out = np.where(np.sign(z) * a2 * z2 > k, d1, np.where(np.sign(y) * a2 * y2 < k, d2, d3))
    return out


def prims_from_parts(parts):
    prims = []
    for b in parts["blobs"]:
        sides = [False] + ([True] if b["mirror"] else [])
        for mir in sides:
            k = b.get("k", 1.0); op = b.get("op", "add")
            if b["type"] == "ellipsoid":
                c = list(b["c"]); dv = b.get("dir"); sd = b.get("side")
                if mir:
                    c[0] = -c[0]
                    dv = [-dv[0], dv[1], dv[2]] if dv else None
                    sd = [-sd[0], sd[1], sd[2]] if sd else None
                R = _basis(dv, sd)
                r = b["r"]
                ext = np.abs(R) @ np.array(r)          # loose bbox half extents
                prims.append(dict(kind="e", c=np.array(c, float), r=r, R=R, k=k, op=op,
                                  lo=np.array(c) - ext, hi=np.array(c) + ext, name=b["name"], group=b["group"]))
            else:
                pts = [list(p) for p in b["pts"]]
                if mir:
                    for p in pts: p[0] = -p[0]
                segs = []
                for i in range(len(pts) - 1):
                    a = np.array(pts[i][:3], float); c2 = np.array(pts[i + 1][:3], float)
                    r1, r2 = pts[i][3], pts[i + 1][3]
                    segs.append((a, c2, r1, r2))
                lo = np.min([np.minimum(a - r1, c2 - r2) for a, c2, r1, r2 in segs], 0)
                hi = np.max([np.maximum(a + r1, c2 + r2) for a, c2, r1, r2 in segs], 0)
                # one unit per chain: exact union of its round cones (no bulge at the joins),
                # blended into the body once; k fades from k0 (root) to k along the first segment
                prims.append(dict(kind="chain", segs=segs, k=max(k, b.get("k0", k)), k_seg=k,
                                  k0=b.get("k0", k), op=op, lo=lo, hi=hi, name=b["name"], group=b["group"]))
    return prims


def build_field(prims, h=0.35, pad=1.5):
    lo = np.min([p["lo"] for p in prims], 0) - pad
    hi = np.max([p["hi"] for p in prims], 0) + pad
    n = np.ceil((hi - lo) / h).astype(int) + 1
    F = np.full(n, 50.0, np.float32)
    owner = np.full(n, -1, np.int16)
    t = time.time()
    for pi, p in enumerate(prims):
        k = max(p["k"], 1e-3)
        mlo = p["lo"] - k - 0.5; mhi = p["hi"] + k + 0.5
        i0 = np.maximum(np.floor((mlo - lo) / h).astype(int), 0)
        i1 = np.minimum(np.ceil((mhi - lo) / h).astype(int) + 1, n)
        xs = lo[0] + h * np.arange(i0[0], i1[0])
        ys = lo[1] + h * np.arange(i0[1], i1[1])
        zs = lo[2] + h * np.arange(i0[2], i1[2])
        P = np.stack(np.meshgrid(xs, ys, zs, indexing='ij'), -1)
        kfield = None
        if p["kind"] == "e":
            d = sd_ellipsoid(P, p["c"], p["r"], p["R"])
        elif p["kind"] == "chain":
            d = None
            for si, (sa, sb, r1, r2) in enumerate(p["segs"]):
                ds = sd_roundcone(P, sa, sb, r1, r2)
                if si == 0 and p["k0"] != p["k_seg"]:
                    ab = sb - sa
                    tt = np.clip(((P - sa) @ ab) / max(ab @ ab, 1e-9), 0, 1)
                    kseg = p["k0"] + (p["k_seg"] - p["k0"]) * tt
                else:
                    kseg = np.full(ds.shape, p["k_seg"])
                if d is None:
                    d = ds; kfield = kseg
                else:
                    m = ds < d
                    d = np.where(m, ds, d); kfield = np.where(m, kseg, kfield)
        else:
            d = sd_roundcone(P, p["a"], p["b"], p["r1"], p["r2"])
        if kfield is not None:
            k = np.maximum(kfield, 1e-3)
        sl = (slice(i0[0], i1[0]), slice(i0[1], i1[1]), slice(i0[2], i1[2]))
        a = F[sl].astype(np.float64)
        if p["op"] == "sub":
            # smooth subtraction: max(a, -d) smoothed
            hh = np.clip(0.5 - 0.5 * (a + d) / k, 0, 1)
            res = a * (1 - hh) + (-d) * hh + k * hh * (1 - hh)
        else:
            hh = np.clip(0.5 + 0.5 * (d - a) / k, 0, 1)
            res = d * (1 - hh) + a * hh - k * hh * (1 - hh)
            own = owner[sl]
            own[d < a] = pi
            owner[sl] = own
        F[sl] = res.astype(np.float32)
    print("[sdf] field", n, "prims", len(prims), "%.1fs" % (time.time() - t), flush=True)
    return F, lo, h, owner


EDGES = [((0, 0, 0), (1, 0, 0)), ((0, 1, 0), (1, 1, 0)), ((0, 0, 1), (1, 0, 1)), ((0, 1, 1), (1, 1, 1)),
         ((0, 0, 0), (0, 1, 0)), ((1, 0, 0), (1, 1, 0)), ((0, 0, 1), (0, 1, 1)), ((1, 0, 1), (1, 1, 1)),
         ((0, 0, 0), (0, 0, 1)), ((1, 0, 0), (1, 0, 1)), ((0, 1, 0), (0, 1, 1)), ((1, 1, 0), (1, 1, 1))]


def surface_nets(F, lo, h):
    t = time.time()
    ins = F < 0
    nx, ny, nz = F.shape
    c = [ins[i:nx - 1 + i, j:ny - 1 + j, k:nz - 1 + k] for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    anyc = np.zeros(c[0].shape, bool); allc = np.ones(c[0].shape, bool)
    for a in c:
        anyc |= a; allc &= a
    act = anyc & ~allc
    ci = np.nonzero(act)
    Nc = len(ci[0])
    vid = np.full(act.shape, -1, np.int64)
    vid[ci] = np.arange(Nc)
    acc = np.zeros((Nc, 3)); cnt = np.zeros(Nc)
    I, Jj, K = ci
    for o0, o1 in EDGES:
        f0 = F[I + o0[0], Jj + o0[1], K + o0[2]].astype(np.float64)
        f1 = F[I + o1[0], Jj + o1[1], K + o1[2]].astype(np.float64)
        m = (f0 < 0) != (f1 < 0)
        tt = np.where(m, f0 / np.where(m, f0 - f1, 1.0), 0.0)
        p = np.array(o0, float)[None, :] + tt[:, None] * (np.array(o1, float) - np.array(o0, float))[None, :]
        acc += p * m[:, None]; cnt += m
    verts = (np.stack(ci, 1) + acc / np.maximum(cnt, 1)[:, None]) * h + lo
    quads = []
    # x edges
    s = ins[:-1, 1:-1, 1:-1] != ins[1:, 1:-1, 1:-1]
    i, j, k = np.nonzero(s); j += 1; k += 1
    flip = ins[i, j, k]
    q = np.stack([vid[i, j - 1, k - 1], vid[i, j, k - 1], vid[i, j, k], vid[i, j - 1, k]], 1)
    q[flip] = q[flip][:, ::-1]; quads.append(q)
    # y edges
    s = ins[1:-1, :-1, 1:-1] != ins[1:-1, 1:, 1:-1]
    i, j, k = np.nonzero(s); i += 1; k += 1
    flip = ins[i, j, k]
    q = np.stack([vid[i - 1, j, k - 1], vid[i - 1, j, k], vid[i, j, k], vid[i, j, k - 1]], 1)
    q[flip] = q[flip][:, ::-1]; quads.append(q)
    # z edges
    s = ins[1:-1, 1:-1, :-1] != ins[1:-1, 1:-1, 1:]
    i, j, k = np.nonzero(s); i += 1; j += 1
    flip = ins[i, j, k]
    q = np.stack([vid[i - 1, j - 1, k], vid[i, j - 1, k], vid[i, j, k], vid[i - 1, j, k]], 1)
    q[flip] = q[flip][:, ::-1]; quads.append(q)
    quads = np.concatenate(quads, 0)
    quads = quads[(quads >= 0).all(1)]
    print("[sdf] surface nets verts", len(verts), "quads", len(quads), "%.1fs" % (time.time() - t), flush=True)
    return verts, quads


def make_mesh_object(name, verts_cm, quads):
    import bpy
    me = bpy.data.meshes.new(name)
    v = (verts_cm * 0.01).astype(np.float32)
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.ravel())
    nl = len(quads) * 4
    me.loops.add(nl)
    me.loops.foreach_set("vertex_index", quads.astype(np.int32).ravel())
    me.polygons.add(len(quads))
    me.polygons.foreach_set("loop_start", np.arange(0, nl, 4, dtype=np.int32))
    me.update(calc_edges=True)
    me.validate()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob
