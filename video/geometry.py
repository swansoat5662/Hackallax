"""Mesh handling for the video: read the STL files nTop exported, give them shading normals,
and cut them into layers with caps so a part can be shown printing (or being machined away).

Nothing here re-meshes. Every triangle comes from nTop's Mesh from Implicit by AT block;
a layer is those same triangles cut by parallel planes, and a cap is the cross-section of
the part on a plane, triangulated so a half-built part looks solid.
"""
import struct

import numpy as np
import shapely
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

_STL = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])


class Mesh:
    """Triangles with separate indices for position and for shading normal."""

    def __init__(self, v, n, fv, fn):
        self.v, self.n, self.fv, self.fn = v, n, fv, fn

    def __len__(self):
        return len(self.fv)

    def compact(self):
        """Drop points and normals no triangle uses."""
        uv, fv = np.unique(self.fv, return_inverse=True)
        un, fn = np.unique(self.fn, return_inverse=True)
        return Mesh(self.v[uv], self.n[un], fv.reshape(-1, 3), fn.reshape(-1, 3))

    def moved(self, matrix=None, offset=None):
        v, n = self.v, self.n
        if matrix is not None:
            v, n = v @ matrix.T, n @ matrix.T
        if offset is not None:
            v = v + offset
        return Mesh(v, n, self.fv, self.fn)

    @property
    def bounds(self):
        used = self.v[np.unique(self.fv)]
        return used.min(0), used.max(0)


def load_stl(path, scale=0.1, crease_deg=38.0):
    """Binary STL in millimetres -> Mesh in centimetres with crease-aware normals."""
    raw = np.fromfile(path, dtype=np.uint8)
    count = struct.unpack_from("<I", raw, 80)[0]
    tri = np.frombuffer(raw, dtype=_STL, count=count, offset=84)["v"].reshape(-1, 3)
    v, inv = np.unique(tri, axis=0, return_inverse=True)
    f = inv.reshape(-1, 3)
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    v = v.astype(np.float64) * scale
    n, fn = crease_normals(v, f, crease_deg)
    return Mesh(v, n, f, fn)


def crease_normals(v, f, crease_deg):
    """One normal per corner, smooth across edges flatter than the crease angle and sharp
    across the rest. Faces joined by smooth edges form a group; a vertex gets one normal
    per group it touches."""
    cross = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    area2 = np.linalg.norm(cross, axis=1)
    good = area2 > 1e-14
    unit = np.zeros_like(cross)
    unit[good] = cross[good] / area2[good, None]
    m = len(f)
    # pair up the two faces on every edge
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    face = np.tile(np.arange(m), 3)
    key = np.sort(e, axis=1)
    order = np.lexsort((key[:, 1], key[:, 0]))
    key, face = key[order], face[order]
    same = (key[1:] == key[:-1]).all(axis=1)
    a, b = face[:-1][same], face[1:][same]
    smooth = good[a] & good[b] & ((unit[a] * unit[b]).sum(1) > np.cos(np.radians(crease_deg)))
    a, b = a[smooth], b[smooth]
    _, group = connected_components(coo_matrix((np.ones(len(a), bool), (a, b)), shape=(m, m)), directed=False)
    # one normal per (vertex, group), weighted by face area
    corner_key = f.astype(np.int64) * (int(group.max()) + 1) + group[:, None]
    uniq, fn = np.unique(corner_key, return_inverse=True)
    fn = fn.reshape(-1, 3)
    n = np.zeros((len(uniq), 3))
    for k in range(3):
        np.add.at(n, fn[:, k], cross)
    length = np.linalg.norm(n, axis=1)
    bad = length < 1e-14
    n[~bad] /= length[~bad, None]
    n[bad] = (0.0, 0.0, 1.0)
    return n, fn


def _split(mesh, h, c, axis_vec, min_span):
    """Cut a mesh at height c, where h is the height of each point.

    Triangles taller than min_span are cut on the plane; smaller ones that straddle it go
    whole to the side their centre is on, which keeps a dense mesh from tripling in size
    (the edge of a layer is then ragged by less than min_span). Returns (below, above,
    h_above, segments): the oriented section edges as pairs of indices into above.v, taken
    from every straddling triangle so the section is exact either way."""
    v, n, fv, fn = mesh.v, mesh.n, mesh.fv, mesh.fn
    hf = h[fv]
    under = hf < c
    count = under.sum(1)
    cut = (count == 1) | (count == 2)
    if not cut.any():
        lo = count == 3
        return Mesh(v, n, fv[lo], fn[lo]), Mesh(v, n, fv[~lo], fn[~lo]), h, np.zeros((0, 2), int)
    cv, cn, cu, cc, ch = fv[cut], fn[cut], under[cut], count[cut], hf[cut]
    tall = (ch.max(1) - ch.min(1)) >= min_span
    mid_under = ch.mean(1) < c
    whole_v, whole_n = cv, cn                              # as they came, for the ones left uncut
    # rotate each straddling triangle so the vertex alone on its side comes first
    lone = np.where(cc == 1, cu.argmax(1), (~cu).argmax(1))
    idx = (lone[:, None] + np.arange(3)) % 3
    cv, cn = np.take_along_axis(cv, idx, 1), np.take_along_axis(cn, idx, 1)
    apex_under = cc == 1

    def crossing(i0, i1, n0, n1):
        t = (c - h[i0]) / (h[i1] - h[i0])
        fwd = i0 < i1
        return np.minimum(i0, i1), np.maximum(i0, i1), np.where(fwd, t, 1 - t), np.where(fwd, n0, n1), np.where(fwd, n1, n0)

    lo1, hi1, t1, nl1, nh1 = crossing(cv[:, 0], cv[:, 1], cn[:, 0], cn[:, 1])
    lo2, hi2, t2, nl2, nh2 = crossing(cv[:, 0], cv[:, 2], cn[:, 0], cn[:, 2])
    lo, hi, tt = np.concatenate([lo1, lo2]), np.concatenate([hi1, hi2]), np.concatenate([t1, t2])
    nlo, nhi = np.concatenate([nl1, nl2]), np.concatenate([nh1, nh2])
    k = len(cv)
    _, first, inv = np.unique(lo.astype(np.int64) * len(v) + hi, return_index=True, return_inverse=True)
    new_v = v[lo[first]] + tt[first, None] * (v[hi[first]] - v[lo[first]])
    _, nfirst, ninv = np.unique(nlo.astype(np.int64) * len(n) + nhi, return_index=True, return_inverse=True)
    new_n = n[nlo[nfirst]] + tt[nfirst, None] * (n[nhi[nfirst]] - n[nlo[nfirst]])
    new_n /= np.maximum(np.linalg.norm(new_n, axis=1), 1e-14)[:, None]
    p1, p2 = len(v) + inv[:k], len(v) + inv[k:]
    q1, q2 = len(n) + ninv[:k], len(n) + ninv[k:]
    v2, n2 = np.concatenate([v, new_v]), np.concatenate([n, new_n])
    h2 = np.concatenate([h, np.full(len(new_v), c)])
    a, b, d = cv[:, 0], cv[:, 1], cv[:, 2]
    na, nb, nd = cn[:, 0], cn[:, 1], cn[:, 2]
    tip_v, tip_n = np.stack([a, p1, p2], 1), np.stack([na, q1, q2], 1)                    # the lone vertex's side
    quad_v = np.concatenate([np.stack([p1, b, d], 1), np.stack([p1, d, p2], 1)])          # the other side
    quad_n = np.concatenate([np.stack([q1, nb, nd], 1), np.stack([q1, nd, q2], 1)])
    tu, to = tall & apex_under, tall & ~apex_under
    tu2, to2 = np.concatenate([tu, tu]), np.concatenate([to, to])
    whole_lo, whole_hi = count == 3, count == 0
    below = Mesh(v2, n2, np.concatenate([fv[whole_lo], tip_v[tu], quad_v[to2], whole_v[~tall & mid_under]]),
                 np.concatenate([fn[whole_lo], tip_n[tu], quad_n[to2], whole_n[~tall & mid_under]]))
    above = Mesh(v2, n2, np.concatenate([fv[whole_hi], tip_v[to], quad_v[tu2], whole_v[~tall & ~mid_under]]),
                 np.concatenate([fn[whole_hi], tip_n[to], quad_n[tu2], whole_n[~tall & ~mid_under]]))
    # section edge of each straddling triangle, turned so the solid lies on its left seen against the axis
    normal = np.cross(v[b] - v[a], v[d] - v[a])
    along = np.einsum("ij,ij->i", v2[p2] - v2[p1], np.cross(axis_vec, normal))
    seg = np.where((along > 0)[:, None], np.stack([p1, p2], 1), np.stack([p2, p1], 1))
    return below, above, h2, seg[p1 != p2]


def _rings(seg):
    """Chain oriented section edges into closed loops of point indices."""
    if not len(seg):
        return []
    ids, inv = np.unique(seg, return_inverse=True)
    inv = inv.reshape(-1, 2)
    nxt = np.full(len(ids), -1)
    nxt[inv[:, 0]] = inv[:, 1]
    seen = np.zeros(len(ids), bool)
    rings = []
    for start in range(len(ids)):
        if seen[start] or nxt[start] < 0:
            continue
        loop, i = [], start
        while i >= 0 and not seen[i]:
            seen[i] = True
            loop.append(i)
            i = nxt[i]
        if i == start and len(loop) >= 3:
            rings.append(ids[np.array(loop)])
    return rings


def _cap(points2, rings, simplify):
    """Triangulate the solid area bounded by the section loops, by the even-odd rule: a point
    is solid when an odd number of loops enclose it. Returns (n,3,2) triangles in the plane."""
    none = np.zeros((0, 3, 2))
    polys = []
    for r in rings:
        poly = shapely.Polygon(points2[r])
        if not poly.is_valid:
            poly = poly.buffer(0)
        poly = poly.simplify(simplify, preserve_topology=True)
        polys += [g for g in shapely.get_parts(poly) if g.geom_type == "Polygon" and g.area > 1e-9]
    if not polys:
        return none
    polys = np.array([shapely.Polygon(g.exterior) for g in polys], dtype=object)
    area = shapely.area(polys)
    inside, outer = shapely.STRtree(polys).query(shapely.point_on_surface(polys), predicate="within")
    keep = (inside != outer) & (area[outer] > area[inside])
    inside, outer = inside[keep], outer[keep]
    depth = np.bincount(inside, minlength=len(polys))
    # the loop directly around each loop: the smallest one that encloses it
    parent = np.full(len(polys), -1)
    order = np.argsort(-area[outer])                      # so the smallest enclosing loop is written last
    parent[inside[order]] = outer[order]
    solid = []
    for i in np.flatnonzero(depth % 2 == 0):
        kids = polys[(parent == i) & (depth == depth[i] + 1)]
        solid.append(polys[i].difference(shapely.union_all(kids)) if len(kids) else polys[i])
    parts = [g for g in shapely.get_parts(shapely.union_all(solid)) if g.geom_type == "Polygon" and g.area > 1e-9]
    if not parts:
        return none
    try:
        tris = shapely.get_parts(shapely.constrained_delaunay_triangles(np.array(parts, dtype=object)))
    except Exception:  # noqa: BLE001  (a cap the triangulator cannot take is left open)
        return none
    if not len(tris):
        return none
    xy = shapely.get_coordinates(tris).reshape(-1, 4, 2)[:, :3].copy()
    area = 0.5 * ((xy[:, 1, 0] - xy[:, 0, 0]) * (xy[:, 2, 1] - xy[:, 0, 1]) - (xy[:, 1, 1] - xy[:, 0, 1]) * (xy[:, 2, 0] - xy[:, 0, 0]))
    xy[area < 0] = xy[area < 0][:, ::-1]
    return xy[np.abs(area) > 1e-12]


def layers(mesh, axis, cuts, sign=1, cap_simplify=0.002, caps=True, min_span=None):
    """Cut a mesh into slabs at the given heights along an axis (0, 1 or 2; sign -1 measures
    height against the axis).

    Returns (slabs, tops): slabs[i] is the mesh between cuts[i-1] and cuts[i] (the first
    below cuts[0], the last above cuts[-1]); tops[i] is the flat cap that closes slab i on
    its upper side, for i < len(cuts)."""
    axis_vec = sign * np.eye(3)[axis]
    iu, iv = ((axis + 1) % 3, (axis + 2) % 3) if sign > 0 else ((axis + 2) % 3, (axis + 1) % 3)
    cuts = np.asarray(cuts, float)
    if min_span is None:
        min_span = 0.5 * float(np.median(np.diff(cuts))) if len(cuts) > 1 else 0.0
    rest, h = mesh, sign * mesh.v[:, axis]
    slabs, tops = [], []
    for c in cuts:
        below, rest, h, seg = _split(rest, h, c, axis_vec, min_span)
        slabs.append(below)
        if caps:
            tri = _cap(rest.v[:, [iu, iv]], _rings(seg), cap_simplify)
            pts = np.zeros((len(tri) * 3, 3))
            pts[:, axis], pts[:, iu], pts[:, iv] = sign * c, tri[:, :, 0].ravel(), tri[:, :, 1].ravel()
            f = np.arange(len(tri) * 3).reshape(-1, 3)
            tops.append(Mesh(pts, axis_vec[None, :].copy(), f, np.zeros_like(f)))
    slabs.append(rest)
    return [s.compact() if len(s) else s for s in slabs], tops


def components(mesh):
    """Split a mesh into its connected pieces, largest first."""
    m = len(mesh.fv)
    e = np.concatenate([mesh.fv[:, [0, 1]], mesh.fv[:, [1, 2]]])
    nv = len(mesh.v)
    _, label = connected_components(coo_matrix((np.ones(len(e), bool), (e[:, 0], e[:, 1])), shape=(nv, nv)), directed=False)
    face_label = label[mesh.fv[:, 0]]
    ids, counts = np.unique(face_label, return_counts=True)
    out = [Mesh(mesh.v, mesh.n, mesh.fv[face_label == i], mesh.fn[face_label == i]).compact() for i in ids[np.argsort(-counts)]]
    return [o for o in out if len(o) == m or len(o) > 0]
