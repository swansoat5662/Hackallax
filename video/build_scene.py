"""Build the USD scene of the video from the meshes nTop exported.

    .venv-usd/Scripts/python video/build_scene.py [--force] [--name other_file_stem]

Writes video/scene/hackallax_air_motor_video.usda (lights, camera, materials and all the
animation, readable as text) and video/scene/geo/*.usdc (the geometry, one file per part,
referenced by the scene). Every mesh is an nTop "Mesh from Implicit by AT" export from
video/meshes; the layers a part prints in are those same triangles cut by parallel planes.

Scene units are centimetres, Z up. A part's geometry is stored where it sits in the
assembled motor (nTop's axes: shaft along Y, jet along -X, wheel centre at the origin), so a
part with no offset is assembled. The edit (shots and timing) is in timeline.py.
"""
import glob
import json
import math
import os
import sys
import time

import numpy as np
from pxr import Gf, Sdf, Usd, UsdGeom, UsdLux, UsdShade, Vt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
import geometry as g      # noqa: E402
import timeline as tl     # noqa: E402

MESH, SCENE = os.path.join(HERE, "meshes"), os.path.join(HERE, "scene")
GEO = os.path.join(SCENE, "geo")
FORCE = "--force" in sys.argv
NAME = sys.argv[sys.argv.index("--name") + 1] if "--name" in sys.argv else "hackallax_air_motor_video"
V = json.load(open(os.path.join(ROOT, "ntop", "build", "notebook_values.json")))["values"]     # inches
IN = 2.54
GROUND = -V["Ground Z"] * IN                 # wheel centre above the floor
HOME = np.array([0.0, 0.0, GROUND])
RP = V["Pitch Radius"] * IN
BOLT = np.array([V["Bolt X"] * IN, 0.0, V["Bolt Z"] * IN])
FARM = np.array([-500.0, 0.0, 0.0])          # where the printers stand
MILL = np.array([500.0, 0.0, 0.0])           # where the mill stands
BED_TOP, BED = 0.5, 25.6                     # a 256 mm print bed
# six printers in two rows of three (x, y); the camera stands on the +Y side, so +X is on the left of the picture
BED_AT = {"rotor": (32.0, 16.0), "exhaust_liner": (0.0, 16.0), "drive_pulley": (-32.0, 16.0),
          "housing_cover": (32.0, -16.0), "housing_body": (0.0, -16.0), "generator_pulley": (-32.0, -16.0)}
GEN = np.array([V["Generator X"] * IN, 0.0, V["Generator Z"] * IN])      # the generator's shaft, from the wheel's centre
RATIO = V["Generator Pulley Pitch Radius"] / V["Drive Pulley Pitch Radius"]      # the belt's speed reduction

# nTop palette (tools/recolor.py uses the same assignment)
PALETTE = {"field_blue_900": "#16489D", "field_blue_500": "#1D70FF", "white": "#FFFFFF", "off_white": "#F6F2EF",
           "light_gray": "#C8C4BF", "med_light_gray": "#9A9A9A", "medium_gray": "#6D6C6A", "darkest_gray": "#323232"}
PRINTED = {
    # part: (STL files, layer thickness cm, material, printed with its front face on the bed, stored about the generator's shaft)
    "rotor": (["rotor"], 0.05, "Rotor", False, False),
    "housing_body": (["housing_body"], 0.07, "Body", False, False),
    "housing_cover": (["housing_cover"], 0.05, "Cover", False, False),
    "exhaust_liner": (["liner_shell", "liner_core"], 0.05, "Liner", False, False),
    "drive_pulley": (["drive_pulley"], 0.04, "Pulley", True, False),
    "generator_pulley": (["generator_pulley"], 0.05, "Pulley", False, True),
}
SINGLE = {
    "bearing_a": "Steel", "shaft_screw": "Steel", "shaft_washer": "Steel", "shaft_lock_washer": "Steel",
    "shaft_nut": "Steel", "nozzle": "Nozzle", "air_fitting": "Fastener", "air_tube": "Tube",
}
ON_GENERATOR = {"set_screw": "Fastener", "set_screw_nut": "Fastener", "second_set_screw": "Fastener", "second_set_screw_nut": "Fastener",
                "generator_shaft": "Steel", "generator_frame": "Generator"}
GHOST_GAP = 0.03          # cm the see-through cover of the run shot stands off the housing body: see the note where it is placed
BELT_PHASES = 4 if "Belt Pitch" in V else 1   # a toothed belt is stored four times, each a part of a tooth pitch further round; a flat belt looks the same wherever it is, so once


# ---------------------------------------------------------------------------------------------
# geometry files
def srgb(code):
    c = np.array([int(code[i:i + 2], 16) for i in (1, 3, 5)]) / 255.0
    return tuple(float(x) for x in np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4))


def put_mesh(stage, path, m):
    prim = UsdGeom.Mesh.Define(stage, path)
    prim.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(np.ascontiguousarray(m.v, np.float32)))
    prim.CreateFaceVertexCountsAttr(Vt.IntArray.FromNumpy(np.full(len(m.fv), 3, np.int32)))
    prim.CreateFaceVertexIndicesAttr(Vt.IntArray.FromNumpy(np.ascontiguousarray(m.fv, np.int32).ravel()))
    prim.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none)
    pv = UsdGeom.PrimvarsAPI(prim).CreatePrimvar("normals", Sdf.ValueTypeNames.Normal3fArray, UsdGeom.Tokens.faceVarying)
    pv.Set(Vt.Vec3fArray.FromNumpy(np.ascontiguousarray(m.n, np.float32)))
    pv.SetIndices(Vt.IntArray.FromNumpy(np.ascontiguousarray(m.fn, np.int32).ravel()))
    lo, hi = m.bounds if len(m) else (np.zeros(3), np.zeros(3))
    prim.CreateExtentAttr(Vt.Vec3fArray([Gf.Vec3f(*map(float, lo)), Gf.Vec3f(*map(float, hi))]))
    return prim


# Triangles: a part with more than the first number is written as pieces of about the second
# (about 40 MB each), so no file in the repository passes the size at which git hosts object.
SPLIT_OVER, PIECE = 2_000_000, 1_500_000


def write_geo(path, meshes):
    """One geometry file: /Geo with the given meshes under it. Returns its size in bytes."""
    if os.path.exists(path):
        os.remove(path)
    stage = Usd.Stage.CreateNew(path)
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 0.01)
    root = UsdGeom.Xform.Define(stage, "/Geo")
    stage.SetDefaultPrim(root.GetPrim())
    for path_in in sorted(meshes):
        parts = path_in.split("/")
        for k in range(1, len(parts)):
            UsdGeom.Scope.Define(stage, "/Geo/" + "/".join(parts[:k]))
        put_mesh(stage, "/Geo/" + path_in, meshes[path_in])
    stage.GetRootLayer().Save()
    return os.path.getsize(path)


def geo_file(name, sources, make):
    """Write scene/geo/<name>.usdc unless it is newer than its STL sources. make() returns
    ({prim path under /Geo: Mesh}, info dict). Returns the info dict (cached beside the file).
    A large part becomes <name>_part0.usdc, _part1 ... and <name>.usdc only stacks them."""
    out, side = os.path.join(GEO, name + ".usdc"), os.path.join(GEO, name + ".json")
    src = [os.path.join(MESH, s + ".stl") for s in sources] + [os.path.join(HERE, "geometry.py")]
    if not FORCE and os.path.exists(out) and os.path.exists(side) and os.path.getmtime(out) > max(os.path.getmtime(s) for s in src):
        return json.load(open(side))
    t = time.time()
    meshes, info = make()
    for old in glob.glob(os.path.join(GEO, name + "_part*.usdc")):
        os.remove(old)
    total = int(sum(len(m) for m in meshes.values()))
    if total <= SPLIT_OVER:
        size, pieces = write_geo(out, meshes), 1
    else:
        groups, count = [{}], 0
        for path_in in sorted(meshes):
            if count and count + len(meshes[path_in]) > PIECE:
                groups.append({})
                count = 0
            groups[-1][path_in] = meshes[path_in]
            count += len(meshes[path_in])
        size = sum(write_geo(os.path.join(GEO, "%s_part%d.usdc" % (name, k)), group) for k, group in enumerate(groups))
        if os.path.exists(out):
            os.remove(out)
        stack = Usd.Stage.CreateNew(out)                      # the file the scene references: the pieces, stacked
        stack.GetRootLayer().subLayerPaths = ["./%s_part%d.usdc" % (name, k) for k in range(len(groups))]
        UsdGeom.SetStageUpAxis(stack, UsdGeom.Tokens.z)
        UsdGeom.SetStageMetersPerUnit(stack, 0.01)
        stack.SetDefaultPrim(stack.GetPrimAtPath("/Geo"))
        stack.GetRootLayer().Save()
        size, pieces = size + os.path.getsize(out), len(groups)
    info["triangles"], info["megabytes"], info["files"] = total, round(size / 1e6, 1), pieces
    json.dump(info, open(side, "w"), indent=1)
    print("  %-18s %8d triangles %6.1f MB in %d file%s  %5.1f s" % (name, total, info["megabytes"], pieces, "" if pieces == 1 else "s", time.time() - t))
    return info


def load(stem):
    return g.load_stl(os.path.join(MESH, stem + ".stl"))


def make_printed(stems, thickness, flip=False, recentre=None, split=False):
    """A printed part cut into the layers it prints in. flip: it prints with its front (+Y)
    face on the bed, so the layers are counted from that end. split: each layer is stored in
    two pieces, behind and in front of the cutaway's plane, with the cross-section on that
    plane filled, so the cutaway can show the part cut open without a second copy of it."""
    def make():
        parts = [load(s) for s in stems]
        if recentre is not None:
            parts = [p.moved(offset=-recentre) for p in parts]
        lo = min(p.bounds[0][1] for p in parts)
        hi = max(p.bounds[1][1] for p in parts)
        a, b = (-hi, -lo) if flip else (lo, hi)
        cuts = np.arange(a + thickness, b - 0.3 * thickness, thickness)
        out = {}
        for tag, p in zip("AB", parts):
            slabs, tops = g.layers(p, 1, cuts, sign=-1 if flip else 1)
            for i, s in enumerate(slabs):
                if not len(s):
                    continue
                if split:
                    (behind, front), _ = g.layers(s, 0, [CUT_X], caps=False)
                    if len(behind):
                        out["Layers/%s_%03d" % (tag, i)] = behind
                    if len(front):
                        out["LayersFront/%s_%03d" % (tag, i)] = front
                else:
                    out["Layers/%s_%03d" % (tag, i)] = s
            for i, c in enumerate(tops):
                if len(c):
                    out["Caps/%s_%03d" % (tag, i)] = c
            if split:
                _, (cap,) = g.layers(p, 0, [CUT_X])
                if len(cap):
                    out["CutCap/%s" % tag] = cap
        blo = np.min([p.bounds[0] for p in parts], axis=0)
        bhi = np.max([p.bounds[1] for p in parts], axis=0)
        return out, {"layers": len(cuts) + 1, "lo": blo.tolist(), "hi": bhi.tolist(), "thickness": thickness, "tags": "AB"[:len(parts)], "flip": bool(flip)}
    return make


def belt_path():
    """The belt's path, from the notebook's numbers (cm): a function that turns distance along the
    pitch line and height above the land into a place, its inverse, and the belt's pitch length."""
    r1, r2 = V["Drive Pulley Outer Radius"] * IN, V["Generator Pulley Outer Radius"] * IN       # where the lands ride
    p1, p2 = V["Drive Pulley Pitch Radius"] * IN, V["Generator Pulley Pitch Radius"] * IN       # where the cords run
    c2 = np.array([GEN[0], GEN[2]])
    dist = float(np.linalg.norm(c2))
    e = c2 / dist
    n = np.array([e[1], -e[0]])                                   # square to the line of centres, upward
    lean = math.asin((p2 - p1) / dist)
    ma, mb = -math.sin(lean) * e + math.cos(lean) * n, -math.sin(lean) * e - math.cos(lean) * n   # outward normals of the two spans
    ta, tb = math.cos(lean) * e + math.sin(lean) * n, math.cos(lean) * e - math.sin(lean) * n     # along the spans, drive to generator
    span = dist * math.cos(lean)
    w2, w1 = (math.pi + 2 * lean) * p2, (math.pi - 2 * lean) * p1
    total = 2 * span + w1 + w2
    ang_a, ang_b = math.pi / 2 + lean, -(math.pi / 2 + lean)      # directions of ma and mb, from e toward n

    def place(sd, h):
        """Points for distance sd along the path (from where the upper span leaves the drive pulley,
        the way the belt travels) and height h above the land."""
        sd = np.mod(sd, total)
        out = np.zeros((len(sd), 2))
        k = sd < span                                                           # upper span
        out[k] = r1 * ma + sd[k, None] * ta + h[k, None] * ma
        k = (sd >= span) & (sd < span + w2)                                     # round the generator pulley
        a = ang_a - (sd[k] - span) / p2
        out[k] = c2 + (r2 + h[k, None]) * (np.cos(a)[:, None] * e + np.sin(a)[:, None] * n)
        k = (sd >= span + w2) & (sd < 2 * span + w2)                            # lower span, back toward the drive pulley
        out[k] = c2 + r2 * mb - (sd[k, None] - span - w2) * tb + h[k, None] * mb
        k = sd >= 2 * span + w2                                                 # round the drive pulley
        a = ang_b - (sd[k] - 2 * span - w2) / p1
        out[k] = (r1 + h[k, None]) * (np.cos(a)[:, None] * e + np.sin(a)[:, None] * n)
        return out

    def locate(xz):
        """The inverse: distance along the path and height above the land for points of the belt."""
        sd, h = np.zeros(len(xz)), np.zeros(len(xz))
        along_a, along_b = (xz - r1 * ma) @ ta, (xz - r1 * mb) @ tb
        on_a, on_b = xz @ ma - r1, xz @ mb - r1
        upper = (along_a >= 0) & (along_a <= span) & (on_a > on_b)
        lower = (along_b >= 0) & (along_b <= span) & (on_b >= on_a)
        sd[upper], h[upper] = along_a[upper], on_a[upper]
        sd[lower], h[lower] = span + w2 + (span - along_b[lower]), on_b[lower]
        rest = ~(upper | lower)
        v2 = xz - c2
        far = rest & ((xz - r1 * ma) @ ta > 0.5 * span)               # nearer the generator pulley
        a = np.arctan2(v2 @ n, v2 @ e)
        sd[far] = span + np.mod(ang_a - a[far], 2 * math.pi) * p2
        h[far] = np.linalg.norm(v2[far], axis=1) - r2
        near = rest & ~far
        a = np.arctan2(xz @ n, xz @ e)
        sd[near] = 2 * span + w2 + np.mod(ang_b - a[near], 2 * math.pi) * p1
        h[near] = np.linalg.norm(xz[near], axis=1) - r1
        return sd, h

    return place, locate, total


def make_belt():
    """The belt. A toothed belt is stored several times, each moved on round its own path by a part of a tooth
    pitch, and the run shows one of them in each sub-frame so its teeth blur. A flat belt is stored once: it
    looks the same wherever it is on its path."""
    m = load("belt")
    place, locate, total = belt_path()
    pitch = V.get("Belt Pitch", 0.0) * IN
    xz = m.v[:, [0, 2]]
    sd, h = locate(xz)
    back = place(sd, h)
    worst = float(np.abs(back - xz).max())                        # the path must give every point back where it was
    out = {}
    for k in range(BELT_PHASES):
        moved = place(sd + k * pitch / BELT_PHASES, h)
        v = m.v.copy()
        v[:, 0], v[:, 2] = moved[:, 0], moved[:, 1]
        nrm, fn = g.crease_normals(v, m.fv, 38.0)
        out["Phase%d/Mesh" % k] = g.Mesh(v, nrm, m.fv, fn)
    lo, hi = m.bounds
    return out, {"lo": lo.tolist(), "hi": hi.tolist(), "phases": BELT_PHASES, "pitch_length": total, "round_trip_error_cm": worst}


# The cutaway's plane: one liner cell off the shaft axis, on the side away from the nozzle. It
# passes through a row of facesheet holes and cell centres, and between the housing's ribs (on
# the axis it would run along a rib and draw the thin walls as thick ones). The hair's breadth
# more keeps it off the mesh points nTop puts exactly on round coordinates.
CUT_X = -V["Unit Cell Size"] * 2.54 - 3e-4


def make_section(stems, band=1_100_000):
    """A part cut open on the plane X = CUT_X for the cutaway: the part behind the plane and
    the cross-section on the plane, filled. A big piece is stored in bands along Z so no
    single mesh is too large for one file."""
    def make():
        out, los, his = {}, [], []
        for tag, stem in zip("AB", stems):
            (half, _), (cap,) = g.layers(load(stem), 0, [CUT_X])
            los.append(half.bounds[0]), his.append(half.bounds[1])
            count = int(math.ceil(len(half) / band))
            if count > 1:
                z = half.v[half.fv].mean(1)[:, 2]
                cuts = np.quantile(z, np.arange(1, count) / count)
                pieces, _ = g.layers(half, 2, cuts, caps=False, min_span=1e9)      # whole triangles: nothing is cut
            else:
                pieces = [half]
            for i, p in enumerate(pieces):
                if len(p):
                    out["Half/%s_%d" % (tag, i)] = p
            if len(cap):
                out["Cap/%s" % tag] = cap
        return out, {"lo": np.min(los, axis=0).tolist(), "hi": np.max(his, axis=0).tolist(),
                     "cap_triangles": int(sum(len(m) for k, m in out.items() if k.startswith("Cap/")))}
    return make


def make_single(stem, recentre=None):
    def make():
        m = load(stem)
        if recentre is not None:
            m = m.moved(offset=-recentre)
        lo, hi = m.bounds
        return {"Mesh": m}, {"lo": lo.tolist(), "hi": hi.tolist()}
    return make


def make_washers():
    """The two washers of one bolt come from nTop as one body: split them, front and back."""
    m = load("bolt_washers").moved(offset=BOLT_AXIS * -1.0)
    pieces = [p for p in g.components(m) if len(p) > 200]
    pieces.sort(key=lambda p: -p.bounds[0][1])          # front (+Y) first
    return {"Front/Mesh": pieces[0], "Back/Mesh": pieces[-1]}, {"front_y": pieces[0].bounds[0][1], "back_y": pieces[-1].bounds[1][1]}


def make_waste():
    """What the mill removes, in three pieces, each cut into slices along the way the tool goes."""
    m = load("nozzle_waste")
    x_exit, x_inlet = V["Nozzle Exit X"] * IN, V["Nozzle Inlet X"] * IN
    bar = V["Nozzle Bar Size"] * IN
    # The stock ends on the same plane as the nozzle's nose, so the mesher can leave a skin of no
    # thickness over the nose's end face, which joins the ring round the nose to the bore. It is
    # not material: the triangles on that plane that lie over the nose's own wall are dropped.
    tri = m.v[m.fv]
    c = tri.mean(axis=1)
    dz = c[:, 2] + V["Pitch Radius"] * IN
    skin = ((np.abs(tri[:, :, 0] - x_exit) < 0.003).all(axis=1) & (np.hypot(c[:, 1], dz) > V["Exit Diameter"] * IN / 2)
            & (np.maximum(np.abs(c[:, 1]), np.abs(dz)) < V["Snout Size"] * IN / 2))
    if skin.any():
        m = g.Mesh(m.v, m.n, m.fv[~skin], m.fn[~skin]).compact()
    pieces = [p for p in g.components(m) if len(p) > 500]
    nose = bore = notch = None
    for p in pieces:
        lo, hi = p.bounds
        size = hi - lo
        if size[0] > 0.8 * (x_inlet - x_exit):
            bore = p                                     # runs the length of the bar
        elif size[1] > 0.9 * bar and size[2] > 0.9 * bar:
            nose = p                                     # the square ring round the nose
        elif size[1] > 0.9 * bar:
            notch = p                                    # the groove for the bolt, across the full width
    out, info = {}, {}
    for name, piece, axis, sign, step in (("Nose", nose, 0, -1, 0.06), ("Bore", bore, 0, 1, 0.1), ("Notch", notch, 1, 1, 0.1)):
        if piece is None:
            raise RuntimeError("nozzle waste: could not find the %s piece among %d" % (name, len(pieces)))
        lo, hi = piece.bounds
        a, b = (lo[axis], hi[axis]) if sign > 0 else (-hi[axis], -lo[axis])
        cuts = np.arange(a + step, b - 0.3 * step, step)
        slabs, tops = g.layers(piece, axis, cuts, sign=sign)
        for i, s in enumerate(slabs):
            if len(s):
                out["%s/Layers/A_%03d" % (name, i)] = s
        for i, c in enumerate(tops):
            if len(c):
                out["%s/Caps/A_%03d" % (name, i)] = c
        info[name] = {"layers": len(cuts) + 1, "lo": lo.tolist(), "hi": hi.tolist(), "from": float(a), "step": step}
    return out, info


# ---------------------------------------------------------------------------------------------
# animation helpers
def ease(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def ease_out(u):
    u = min(1.0, max(0.0, u))
    return 1 - (1 - u) ** 3


def lerp(a, b, u):
    return a + (b - a) * u


def keyed(keys, x):
    """Piecewise-linear through (x, y) pairs."""
    if x <= keys[0][0]:
        return keys[0][1]
    for (x0, y0), (x1, y1) in zip(keys, keys[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return keys[-1][1]


def rot(rz=0.0, rx=0.0, ry=0.0):
    """Rz * Rx * Ry in degrees: the order of a part's rotate operations."""
    cz, sz = math.cos(math.radians(rz)), math.sin(math.radians(rz))
    cx, sx = math.cos(math.radians(rx)), math.sin(math.radians(rx))
    cy, sy = math.cos(math.radians(ry)), math.sin(math.radians(ry))
    z = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    x = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    y = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    return z @ x @ y


class Track:
    """Time samples of one attribute, written without the ones that repeat their neighbours."""

    def __init__(self):
        self.keys = {}

    def set(self, frame, value):
        self.keys[frame] = value

    def write(self, attr, convert=lambda v: v):
        frames = sorted(self.keys)
        vals = [self.keys[f] for f in frames]

        def same(a, b):
            return a == b if isinstance(a, str) else np.allclose(a, b, atol=1e-9)
        if all(same(v, vals[0]) for v in vals):
            attr.Set(convert(vals[0]))
            return
        for i, f in enumerate(frames):
            if 0 < i < len(frames) - 1 and same(vals[i], vals[i - 1]) and same(vals[i], vals[i + 1]):
                continue
            attr.Set(convert(vals[i]), float(f))


class Mover:
    """An Xform with translate, rotateZ, rotateX and rotateY operations and a visibility."""

    def __init__(self, stage, path):
        self.prim = UsdGeom.Xform.Define(stage, path)
        self.ops = (self.prim.AddTranslateOp(), self.prim.AddRotateZOp(), self.prim.AddRotateXOp(), self.prim.AddRotateYOp())
        self.t, self.rz, self.rx, self.ry, self.vis = Track(), Track(), Track(), Track(), Track()

    def key(self, frame, t, rz=0.0, rx=0.0, ry=0.0, visible=True):
        self.t.set(frame, np.asarray(t, float))
        self.rz.set(frame, float(rz)), self.rx.set(frame, float(rx)), self.ry.set(frame, float(ry))
        self.vis.set(frame, "inherited" if visible else "invisible")

    def write(self):
        self.t.write(self.ops[0], lambda v: Gf.Vec3d(*map(float, v)))
        for track, op in zip((self.rz, self.rx, self.ry), self.ops[1:]):
            track.write(op, float)
        self.vis.write(self.prim.CreateVisibilityAttr())


def visible_between(prim, spans, total):
    """Show a prim only inside the given frame spans [(first, last + 1), ...]."""
    attr = UsdGeom.Imageable(prim).CreateVisibilityAttr()
    spans = sorted((int(a), int(b)) for a, b in spans if b > a)
    if not spans:
        attr.Set("invisible")
        return
    if spans == [(0, total)]:
        return
    if spans[0][0] > 0:
        attr.Set("invisible", 0.0)
    for a, b in spans:
        attr.Set("inherited", float(a))
        if b < total:
            attr.Set("invisible", float(b))


# ---------------------------------------------------------------------------------------------
def main():
    os.makedirs(GEO, exist_ok=True)
    t_all = time.time()
    print("geometry")
    info = {}
    for name, (stems, thickness, _, flip, on_gen) in PRINTED.items():
        info[name] = geo_file(name, stems, make_printed(stems, thickness, flip, GEN if on_gen else None, split=name in SPLIT_AT_CUT))
    for name in SINGLE:
        info[name] = geo_file(name, [name], make_single(name))
    for name in ON_GENERATOR:
        info[name] = geo_file(name, [name], make_single(name, recentre=GEN))
    info["belt"] = geo_file("belt", ["belt"], make_belt)
    if info["belt"]["round_trip_error_cm"] > 0.002:
        raise RuntimeError("the belt's path does not fit its mesh: %.4f cm off" % info["belt"]["round_trip_error_cm"])
    for name in ("bolt", "bolt_nut"):
        info[name] = geo_file(name, [name], make_single(name, recentre=BOLT_AXIS))
    info["bolt_washers"] = geo_file("bolt_washers", ["bolt_washers"], make_washers)
    info["nozzle_waste"] = geo_file("nozzle_waste", ["nozzle_waste"], make_waste)
    for name in CUT_OPEN:
        info[name + "_section"] = geo_file(name + "_section", PRINTED[name][0], make_section(PRINTED[name][0]))

    total = tl.END
    q0, qc, q1 = tl.QUIET[0], tl.QUIET_CUT, tl.QUIET[1]          # the liner shot: cutaway, then the liner alone
    path = os.path.join(SCENE, NAME + ".usda")
    if os.path.exists(path):
        os.remove(path)
    stage = Usd.Stage.CreateNew(path)
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 0.01)
    stage.SetTimeCodesPerSecond(tl.FPS)
    stage.SetFramesPerSecond(tl.FPS)
    stage.SetStartTimeCode(0)
    stage.SetEndTimeCode(total - 1)
    world = UsdGeom.Xform.Define(stage, "/World")
    stage.SetDefaultPrim(world.GetPrim())
    stage.GetRootLayer().comment = "Hackallax air motor: manufacturing, assembly and run. Generated by video/build_scene.py."

    # ---- materials -------------------------------------------------------------------------
    def material(name, code, rough=0.5, metal=0.0, opacity=1.0, emissive=None):
        mat = UsdShade.Material.Define(stage, "/World/Looks/" + name)
        sh = UsdShade.Shader.Define(stage, "/World/Looks/%s/Surface" % name)
        sh.CreateIdAttr("UsdPreviewSurface")
        sh.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*srgb(code)))
        sh.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(rough)
        sh.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(metal)
        if opacity < 1.0:
            sh.CreateInput("opacity", Sdf.ValueTypeNames.Float).Set(opacity)
        if emissive:
            sh.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*(emissive[1] * c for c in srgb(emissive[0]))))
        mat.CreateSurfaceOutput().ConnectToSource(sh.ConnectableAPI(), "surface")
        return mat

    looks = {
        "Body": material("Body", PALETTE["light_gray"], 0.55),
        "Cover": material("Cover", PALETTE["off_white"], 0.55),
        "CoverGhost": material("CoverGhost", PALETTE["off_white"], 0.4, opacity=0.07),
        "Rotor": material("Rotor", PALETTE["field_blue_500"], 0.45),
        "Pulley": material("Pulley", PALETTE["field_blue_500"], 0.45),
        "Belt": material("Belt", PALETTE["medium_gray"], 0.7),
        "Generator": material("Generator", PALETTE["med_light_gray"], 0.6),
        "Tube": material("Tube", PALETTE["off_white"], 0.4),
        "Liner": material("Liner", PALETTE["med_light_gray"], 0.6),
        "Nozzle": material("Nozzle", PALETTE["field_blue_900"], 0.35, metal=0.3),
        "Steel": material("Steel", PALETTE["medium_gray"], 0.35, metal=0.3),
        "Fastener": material("Fastener", PALETTE["white"], 0.35, metal=0.2),
        "Floor": material("Floor", PALETTE["darkest_gray"], 0.75),
        "Bed": material("Bed", PALETTE["medium_gray"], 0.6),
        "Prop": material("Prop", PALETTE["light_gray"], 0.5, metal=0.1),
        "Tool": material("Tool", PALETTE["off_white"], 0.3, metal=0.35),
        "Flow": material("Flow", PALETTE["field_blue_500"], 0.5, emissive=(PALETTE["field_blue_500"], 6.0)),
    }

    def bind(prim, look):
        UsdShade.MaterialBindingAPI.Apply(prim.GetPrim()).Bind(looks[look])

    def ref(path, name, sub="", look=None):
        """A prim that references a geometry file (or a prim inside it)."""
        prim = stage.DefinePrim(path, "Xform")
        prim.GetReferences().AddReference("./geo/%s.usdc" % name, "/Geo" + ("/" + sub if sub else ""))
        if look:
            bind(prim, look)
        return prim

    def box(path, centre, size, look):
        cube = UsdGeom.Cube.Define(stage, path)
        cube.CreateSizeAttr(1.0)
        cube.AddTranslateOp().Set(Gf.Vec3d(*map(float, centre)))
        cube.AddScaleOp().Set(Gf.Vec3f(*map(float, size)))
        cube.CreateExtentAttr(Vt.Vec3fArray([Gf.Vec3f(-0.5), Gf.Vec3f(0.5)]))
        bind(cube, look)
        return cube

    # ---- environment -----------------------------------------------------------------------
    box("/World/Env/Floor", (0, 0, -0.5), (8000, 8000, 1), "Floor")
    dome = UsdLux.DomeLight.Define(stage, "/World/Env/Dome")
    dome.CreateIntensityAttr(LIGHT["dome"])
    dome.CreateColorAttr(Gf.Vec3f(1, 1, 1))
    key = UsdLux.DistantLight.Define(stage, "/World/Env/Key")
    key.CreateIntensityAttr(LIGHT["key"])
    key.CreateAngleAttr(11.0)
    back = np.array(LIGHT["from"]) / np.linalg.norm(LIGHT["from"])           # a distant light shines along its -Z
    side = np.cross([0, 0, 1.0], back)
    side /= np.linalg.norm(side)
    UsdGeom.Xformable(key).AddTransformOp().Set(Gf.Matrix4d(*side, 0, *np.cross(back, side), 0, *back, 0, 0, 0, 0, 1))

    rear = UsdLux.DistantLight.Define(stage, "/World/Env/RearKey")
    rear.CreateAngleAttr(11.0)
    back = np.array([0.45, -0.75, 0.55]) / np.linalg.norm([0.45, -0.75, 0.55])
    side = np.cross([0, 0, 1.0], back)
    side /= np.linalg.norm(side)
    UsdGeom.Xformable(rear).AddTransformOp().Set(Gf.Matrix4d(*side, 0, *np.cross(back, side), 0, *back, 0, 0, 0, 0, 1))
    rear_on = rear.CreateIntensityAttr()
    for f in range(tl.END):
        sec = (f - tl.ASSEMBLY[0]) / tl.FPS
        rear_on.Set(float(0.85 * LIGHT["key"] * ease((sec - tl.LINER_VIEW[0] - 0.2) / 1.2) * (1 - ease((sec - tl.LINER_VIEW[1]) / 1.3))), float(f))

    # the liner shot looks at cut faces the key does not reach: one light for each of its two views
    for name, source, level, (first, last) in (("SectionKey", (0.70, -0.55, 0.50), LIGHT["section"], (q0, qc)),
                                               ("SideKey", (0.85, 0.25, 0.45), LIGHT["side"], (qc, q1))):
        light = UsdLux.DistantLight.Define(stage, "/World/Env/" + name)
        light.CreateAngleAttr(11.0)
        back = np.array(source) / np.linalg.norm(source)
        side = np.cross([0, 0, 1.0], back)
        side /= np.linalg.norm(side)
        UsdGeom.Xformable(light).AddTransformOp().Set(Gf.Matrix4d(*side, 0, *np.cross(back, side), 0, *back, 0, 0, 0, 0, 1))
        on = light.CreateIntensityAttr()
        for f, value in ((0, 0.0), (first - 1, 0.0), (first, level), (last - 1, level), (last, 0.0), (total - 1, 0.0)):
            on.Set(float(value), float(f))

    # ---- frame-by-frame state ---------------------------------------------------------------
    a0 = tl.ASSEMBLY[0]

    def move_frames(name):
        side, s0, s1 = tl.MOVES[name]
        return side, a0 + s0 * tl.FPS, a0 + s1 * tl.FPS

    FROM = {"front": (0.0, 46.0, 0.0), "back": (0.0, -62.0, 0.0), "side": (-70.0, 0.0, 0.0), "top": (0.0, 0.0, 26.0), "inlet": (34.0, 0.0, 0.0)}

    def fly(name, frame, lag=0.0, turns=False):
        """Offset and spin angle of a part on its way in; (None, 0) before it starts. Parts come
        along the shaft from the front or the back; the generator slides in from the side, its
        set screw comes down from above and the air tube comes in along the nozzle.
        turns: a nut, which turns as it comes. It turns right-handed, clockwise seen from behind
        it, whichever end of the motor it goes on from: about +Y that is the negative way for a
        nut travelling toward -Y (from the front) and the positive way for one travelling toward
        +Y (from the back). It turns tl.NUT_STEP degrees a frame, steadily, so that the six flats
        of the hexagon are seen to go round the right way."""
        side, f0, f1 = move_frames(name)
        f0, f1 = f0 + lag * tl.FPS, f1 + lag * tl.FPS
        if frame < f0:
            return None, 0.0
        u = min(1.0, (frame - f0) / (f1 - f0))
        hand = 1.0 if FROM[side][1] > 0 else -1.0
        return np.array(FROM[side]) * (1 - ease_out(u)), (hand * tl.NUT_STEP * (f1 - f0) * (1 - u)) if turns else 0.0

    def print_fraction(frame):
        return keyed(tl.PRINT_KEYS, frame)

    SPIN_REV_S = tl.spin_max_rev_s(V["Bucket Count"])       # turns a second the wheel is drawn at, at its top speed

    def spin_angle(frame):
        """Degrees the shaft has turned by a frame of the run shot (drawn far slower than real)."""
        return SPIN[min(len(SPIN) - 1, max(0, int(round((frame - tl.RUN[0]) * tl.RUN_BLUR_SUBFRAMES))))]

    def turned(frame):
        """Degrees the shaft has turned by any frame: steady at the drawn running speed in the
        cutaway, following the predicted speed in the run, still everywhere else."""
        if q0 <= frame < qc:
            return 360.0 * SPIN_REV_S * (frame - q0) / tl.FPS
        return float(spin_angle(frame)) if frame >= tl.RUN[0] else 0.0

    def spin_keys(track, scale=1.0):
        """Sub-frame steps wherever the shaft turns, so averaged sub-frames blur it. scale: the
        generator's side turns slower, by the belt's ratio."""
        for i in range(steps):
            track.set(tl.RUN[0] + i / tl.RUN_BLUR_SUBFRAMES, float(SPIN[i]) * scale)
        for i in range((qc - 1 - q0) * tl.RUN_BLUR_SUBFRAMES + 1):
            track.set(q0 + i / tl.RUN_BLUR_SUBFRAMES, turned(q0 + i / tl.RUN_BLUR_SUBFRAMES) * scale)

    def shown(name, frame):
        """What the liner shot leaves in view: the cut-open parts stand in for the whole ones,
        the nozzle and the two bolts in front of the cut are taken away, and then the liner is alone."""
        if not q0 <= frame < q1 or name in SPLIT_AT_CUT:       # the liner stays: it shows its own cut-open half
            return True
        return frame < qc and name in CUT_KEEPS

    # rotor angle through the run, integrated at sub-frame steps from the predicted speed
    trace = np.array(json.load(open(os.path.join(ROOT, "ntop", "build", "design.json")))["performance"]["trace"])
    rpm_max = trace[:, 1].max()
    steps = (tl.RUN[1] - tl.RUN[0]) * tl.RUN_BLUR_SUBFRAMES + 1
    SPIN = np.zeros(steps)
    for i in range(1, steps):
        f = tl.RUN[0] + (i - 0.5) / tl.RUN_BLUR_SUBFRAMES
        rpm = np.interp(tl.test_time(f), trace[:, 0], trace[:, 1]) if f >= tl.RUN_START else 0.0
        SPIN[i] = SPIN[i - 1] + 360.0 * SPIN_REV_S * rpm / rpm_max / (tl.FPS * tl.RUN_BLUR_SUBFRAMES)

    # ---- printed parts ---------------------------------------------------------------------
    parts = UsdGeom.Xform.Define(stage, "/World/Motor")
    movers = {}
    for name, (stems, thickness, look, flip, on_gen) in PRINTED.items():
        mv = movers[name] = Mover(stage, "/World/Motor/" + name)
        geo = ref("/World/Motor/%s/Geo" % name, name, look=look)
        n, lo, hi = info[name]["layers"], np.array(info[name]["lo"]), np.array(info[name]["hi"])
        height = hi[1] - lo[1]
        home = HOME + (GEN if on_gen else 0.0)                 # where the part's own origin sits in the assembled motor
        turns_with = {"rotor": 1.0, "drive_pulley": 1.0, "generator_pulley": 1.0 / RATIO}.get(name, 0.0)
        # print pose: the face it prints on down on the bed (the back face, or the front one for a part printed flipped), centred
        bed = FARM + np.array([BED_AT[name][0], BED_AT[name][1], BED_TOP])
        tilt = -90.0 if flip else 90.0
        r_print = rot(rx=tilt)
        t_print = bed - r_print @ np.array([(lo[0] + hi[0]) / 2, hi[1] if flip else lo[1], (lo[2] + hi[2]) / 2])
        for f in range(total):
            if f < tl.PRINT[0]:
                mv.key(f, home)
                continue
            off, _ = (np.zeros(3), 0.0) if name == "housing_body" and f >= a0 else fly(name, f) if f >= a0 else (None, 0.0)
            if off is None:
                mv.key(f, t_print, rx=tilt)
            else:
                mv.key(f, home + off, ry=turned(f) * turns_with, visible=shown(name, f))
        if turns_with:                                        # it spins at sub-frame steps so averaged sub-frames blur it
            spin_keys(mv.ry, turns_with)
        # layers appear as the print reaches them; a cap closes the top layer while it is the top
        when = []
        for i in range(n):
            need = (i + 1) / n
            when.append(next((f for f in range(tl.PRINT[0], tl.PRINT[1]) if print_fraction(f) >= need - 1e-9), tl.PRINT[1] - 1))
        for tag in info[name]["tags"]:
            for i in range(n):
                prim = stage.GetPrimAtPath("/World/Motor/%s/Geo/Layers/%s_%03d" % (name, tag, i))
                if prim:
                    visible_between(stage.OverridePrim(prim.GetPath()), [(0, tl.PRINT[0]), (when[i], total)], total)
                prim = stage.GetPrimAtPath("/World/Motor/%s/Geo/LayersFront/%s_%03d" % (name, tag, i))
                if prim:                                  # the half in front of the cutaway's plane: gone for the liner shot
                    visible_between(stage.OverridePrim(prim.GetPath()), [(0, tl.PRINT[0]), (when[i], q0), (q1, total)], total)
                prim = stage.GetPrimAtPath("/World/Motor/%s/Geo/Caps/%s_%03d" % (name, tag, i))
                if prim:
                    visible_between(stage.OverridePrim(prim.GetPath()), [(when[i], when[i + 1])] if i + 1 < n else [], total)
        if name in SPLIT_AT_CUT:                              # the filled cross-section shows only while the part is cut open
            visible_between(stage.OverridePrim("/World/Motor/%s/Geo/CutCap" % name), [(q0, q1)], total)
        info[name]["print_frames"] = when
        info[name]["bed"] = bed.tolist()
        info[name]["height"] = float(height)

    # the housing and the liner again, cut open, for the liner shot
    cutaway = UsdGeom.Xform.Define(stage, "/World/Cutaway")
    cutaway.AddTranslateOp().Set(Gf.Vec3d(*HOME))
    for name in CUT_OPEN:
        prim = ref("/World/Cutaway/" + name, name + "_section", look=PRINTED[name][2])
        visible_between(prim, [(q0, qc)], total)

    # the cover again, see-through, for the run: the same geometry without the print caps
    ghost = ref("/World/Motor/cover_ghost", "housing_cover", look="CoverGhost")
    stage.OverridePrim("/World/Motor/cover_ghost/Caps").SetActive(False)
    for child in stage.GetPrimAtPath("/World/Motor/cover_ghost/Layers").GetChildren():      # it must not shade the rotor behind it
        over = stage.OverridePrim(child.GetPath())
        UsdGeom.PrimvarsAPI(over).CreatePrimvar("doNotCastShadows", Sdf.ValueTypeNames.Bool).Set(True)
    # It stands 0.3 mm in front of where the cover sits. Seated, its back face lies exactly in the body's front
    # face, and the path tracer then meets two surfaces at one depth: which it took first changed whenever the
    # turning parts changed how the scene was sorted for ray tracing (twice a turn of the generator pulley), and
    # the body's rim flickered between lit and dark through the whole run. A gap leaves it nothing to choose.
    UsdGeom.Xformable(ghost).AddTranslateOp().Set(Gf.Vec3d(*(HOME + np.array([0.0, GHOST_GAP, 0.0]))))
    visible_between(ghost, [(tl.RUN[0], total)], total)
    cover_vis = movers["housing_cover"].vis
    for f in range(tl.RUN[0], total):
        cover_vis.set(f, "invisible")

    # ---- purchased parts and the nozzle ------------------------------------------------------
    def simple(name, geo_name, look, move, lag=0.0, turns=False, offset=(0, 0, 0), spins=0.0, sub="", path=None):
        """A part that is one mesh. spins: how fast it turns with the shaft (1 on the motor's shaft,
        1 / the belt ratio on the generator's, 0 if it stands still)."""
        mv = movers[path or name] = Mover(stage, "/World/Motor/" + (path or name))
        ref("/World/Motor/%s/Geo" % (path or name), geo_name, sub=sub, look=look)
        offset = np.asarray(offset, float)
        for f in range(total):
            if f < tl.PRINT[0]:
                mv.key(f, HOME + offset)
                continue
            off, angle = fly(move, f, lag, turns) if f >= a0 else (None, 0.0)
            if off is None:
                mv.key(f, HOME + offset, visible=False)
            else:
                mv.key(f, HOME + offset + off, ry=angle + turned(f) * spins, visible=shown(path or name, f))
        if spins:
            spin_keys(mv.ry, spins)
        return mv

    simple("bearing_a", "bearing_a", "Steel", "bearing_a")
    simple("bearing_b", "bearing_a", "Steel", "bearing_b", offset=(0, (V["Bearing B Inner Y"] + V["Bearing A Offset"]) * IN, 0))
    simple("shaft_screw", "shaft_screw", "Steel", "shaft_screw", spins=1.0)
    simple("shaft_washer", "shaft_washer", "Steel", "shaft_washer", spins=1.0)
    simple("shaft_lock_washer", "shaft_lock_washer", "Steel", "shaft_lock_washer", spins=1.0)
    simple("shaft_nut", "shaft_nut", "Steel", "shaft_nut", turns=True, spins=1.0)
    # the air fitting goes in with the nozzle; the tube is pushed in last
    simple("air_fitting", "air_fitting", SINGLE["air_fitting"], "nozzle")
    simple("air_tube", "air_tube", SINGLE["air_tube"], "air_tube")
    # the organisers' generator and what sits on its shaft: stored about that shaft, so they turn about it
    simple("generator_frame", "generator_frame", ON_GENERATOR["generator_frame"], "generator", offset=GEN)
    simple("generator_shaft", "generator_shaft", ON_GENERATOR["generator_shaft"], "generator", offset=GEN, spins=1.0 / RATIO)
    simple("set_screw", "set_screw", ON_GENERATOR["set_screw"], "set_screw", offset=GEN, spins=1.0 / RATIO)
    simple("set_screw_nut", "set_screw_nut", ON_GENERATOR["set_screw_nut"], "set_screw", offset=GEN, spins=1.0 / RATIO)
    simple("second_set_screw", "second_set_screw", ON_GENERATOR["second_set_screw"], "second_set_screw", offset=GEN, spins=1.0 / RATIO)
    simple("second_set_screw_nut", "second_set_screw_nut", ON_GENERATOR["second_set_screw_nut"], "second_set_screw", offset=GEN, spins=1.0 / RATIO)
    # The belt: one of its stored copies at a time (a flat belt has only one). Still, it is the first; while a
    # toothed belt runs, each sub-frame shows the next, a quarter of a tooth pitch on, so the averaged frame blurs its teeth.
    belt = movers["belt"] = Mover(stage, "/World/Motor/belt")
    ref("/World/Motor/belt/Geo", "belt", look="Belt")
    for f in range(total):
        off, _ = fly("belt", f) if f >= a0 else (None, 0.0)
        belt.key(f, HOME + (off if off is not None else 0.0), visible=(f < tl.PRINT[0] or off is not None) and shown("belt", f))
    for k in range(BELT_PHASES):
        vis = UsdGeom.Imageable(stage.OverridePrim("/World/Motor/belt/Geo/Phase%d" % k)).CreateVisibilityAttr()
        vis.Set("inherited" if k == 0 else "invisible", 0.0)
        last = None
        for i in range(steps):
            moving = i > 0 and SPIN[i] - SPIN[i - 1] > 1e-6
            state = "inherited" if k == (i % BELT_PHASES if moving else 0) else "invisible"
            if state != last:
                vis.Set(state, tl.RUN[0] + i / tl.RUN_BLUR_SUBFRAMES)
                last = state
    for i, (sx, sz) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
        at = (sx * BOLT[0], 0.0, sz * BOLT[2])
        simple("bolt", "bolt", "Fastener", "bolts", lag=0.13 * i, offset=at, path="bolt_%d" % i)
        simple("washer_front", "bolt_washers", "Fastener", "bolts", lag=0.13 * i, offset=at, sub="Front", path="washer_front_%d" % i)
        simple("washer_back", "bolt_washers", "Fastener", "back_washers", lag=0.1 * i, offset=at, sub="Back", path="washer_back_%d" % i)
        simple("bolt_nut", "bolt_nut", "Fastener", "nuts", lag=0.12 * i, turns=True, offset=at, path="nut_%d" % i)

    # ---- the nozzle: machined at the mill, then assembled -------------------------------------
    nz = movers["nozzle"] = Mover(stage, "/World/Motor/nozzle")
    ref("/World/Motor/nozzle/Geo", "nozzle", look="Nozzle")
    ref("/World/Motor/nozzle/Waste", "nozzle_waste", look="Nozzle")
    x_exit, x_inlet, bar = V["Nozzle Exit X"] * IN, V["Nozzle Inlet X"] * IN, V["Nozzle Bar Size"] * IN
    centre = np.array([(x_exit + x_inlet) / 2, 0.0, -RP])
    length = x_inlet - x_exit
    vise_top = 3.0                                    # top of the vise bed the bar stands on
    setups = {
        "nose": (dict(ry=90.0), MILL + np.array([0, 0, vise_top + length / 2])),      # exit end up
        "bore": (dict(ry=-90.0), MILL + np.array([0, 0, vise_top + length / 2])),     # inlet end up
        "notch": (dict(rz=180.0, rx=90.0), MILL + np.array([1.6, 0, vise_top + bar / 2])),   # on its side, notch face to the camera
    }

    def setup_pose(which):
        angles, where = setups[which]
        return where - rot(**angles) @ centre, angles

    for f in range(total):
        if f < tl.PRINT[0]:
            nz.key(f, HOME)
            continue
        off, _ = fly("nozzle", f) if f >= a0 else (None, 0.0)
        if off is not None:
            nz.key(f, HOME + off, visible=shown("nozzle", f))
            continue
        which = "nose" if f < tl.CNC_BORE[0] else "bore" if f < tl.CNC_NOTCH[0] else "notch"
        t, angles = setup_pose(which)
        nz.key(f, t, **angles)

    # tools: where the tip is at each frame, and so which slices of the waste are gone
    w = info["nozzle_waste"]

    def tool_depth(span, lead, tail, frame):
        """0 above the work, 1 at full depth, back to 0: plunge between lead and tail of the span."""
        f0, f1 = span[0] + lead, span[1] - tail
        if frame < f0:
            return 0.0, "in"
        if frame <= f1:
            return (frame - f0) / (f1 - f0), "cut"
        return 1.0, "out"

    cuts_at = {}
    for piece, span, lead, tail in (("Nose", tl.CNC_NOSE, 18, 22), ("Bore", tl.CNC_BORE, 12, 20), ("Notch", tl.CNC_NOTCH, 10, 22)):
        n = w[piece]["layers"]
        gone = []                                       # slice i (0 = deepest) goes when the tool has passed it
        for i in range(n):
            need = (n - i) / n
            gone.append(next((f for f in range(span[0], span[1]) if tool_depth(span, lead, tail, f)[0] >= need - 1e-9), span[1] - tail))
        cuts_at[piece] = gone
        for i in range(n):
            prim = stage.GetPrimAtPath("/World/Motor/nozzle/Waste/%s/Layers/A_%03d" % (piece, i))
            if prim:
                visible_between(stage.OverridePrim(prim.GetPath()), [(tl.PRINT[0], gone[i])], total)
            prim = stage.GetPrimAtPath("/World/Motor/nozzle/Waste/%s/Caps/A_%03d" % (piece, i))
            if prim and i + 1 < n:
                visible_between(stage.OverridePrim(prim.GetPath()), [(gone[i + 1], gone[i])], total)
            elif prim:
                stage.OverridePrim(prim.GetPath()).SetActive(False)

    # ---- props: print beds and heads, the vise and the cutters -----------------------------------
    for name, (bx, by) in BED_AT.items():
        box("/World/Farm/Bed_" + name, FARM + np.array([bx, by, BED_TOP / 2]), (BED, BED, BED_TOP), "Bed")
        head = Mover(stage, "/World/Farm/Head_" + name)
        box("/World/Farm/Head_%s/Block" % name, (0, 0, 1.5), (1.8, 1.8, 1.4), "Prop")
        tip = UsdGeom.Cone.Define(stage, "/World/Farm/Head_%s/Tip" % name)
        tip.CreateRadiusAttr(0.45), tip.CreateHeightAttr(0.8), tip.CreateAxisAttr("Z")
        tip.AddTranslateOp().Set(Gf.Vec3d(0, 0, 0.4))
        tip.AddRotateXOp().Set(180.0)
        bind(tip, "Tool")
        lo, hi = np.array(info[name]["lo"]), np.array(info[name]["hi"])
        reach = 0.42 * max(hi[0] - lo[0], hi[2] - lo[2])
        bed = np.array(info[name]["bed"])
        for f in range(total):
            frac = print_fraction(f)
            printing = tl.PRINT[0] <= f and frac < 1.0
            u = (f - tl.PRINT[0]) / tl.FPS
            lift = info[name]["height"] * frac + (0.0 if printing else 7.0 * ease((f - (tl.PRINT[1] - 18)) / 12.0))
            p = bed + np.array([reach * math.sin(2.9 * u + bx + by), reach * math.sin(4.3 * u + 1.0 + 0.5 * by), lift + 0.02])
            head.key(f, p, visible=tl.PRINT[0] <= f < tl.PRINT[1])
        head.write()

    box("/World/Mill/Table", MILL + np.array([0, 0, 0.5]), (22, 16, 1.0), "Bed")
    box("/World/Mill/ViseBed", MILL + np.array([0, 0, 2.0]), (11, 7.5, 2.0), "Prop")
    jaw_gap = bar / 2 + 1.25
    box("/World/Mill/JawBack", MILL + np.array([-0.9, -jaw_gap, vise_top + 1.1]), (4.2, 2.5, 2.2), "Prop")
    box("/World/Mill/JawFront", MILL + np.array([-0.9, jaw_gap, vise_top + 1.1]), (4.2, 2.5, 2.2), "Prop")

    def cutter(name, radius, flute, tip=False):
        mv = Mover(stage, "/World/Mill/" + name)
        cyl = UsdGeom.Cylinder.Define(stage, "/World/Mill/%s/Flutes" % name)
        cyl.CreateRadiusAttr(radius), cyl.CreateHeightAttr(flute), cyl.CreateAxisAttr("Z")
        cyl.AddTranslateOp().Set(Gf.Vec3d(0, 0, flute / 2 + (radius * 0.6 if tip else 0)))
        bind(cyl, "Tool")
        if tip:
            cone = UsdGeom.Cone.Define(stage, "/World/Mill/%s/Point" % name)
            cone.CreateRadiusAttr(radius), cone.CreateHeightAttr(radius * 0.6), cone.CreateAxisAttr("Z")
            cone.AddTranslateOp().Set(Gf.Vec3d(0, 0, radius * 0.3))
            cone.AddRotateXOp().Set(180.0)
            bind(cone, "Tool")
        holder = UsdGeom.Cylinder.Define(stage, "/World/Mill/%s/Holder" % name)
        holder.CreateRadiusAttr(0.8), holder.CreateHeightAttr(4.0), holder.CreateAxisAttr("Z")
        holder.AddTranslateOp().Set(Gf.Vec3d(0, 0, flute + 2.0 + (radius * 0.6 if tip else 0)))
        bind(holder, "Prop")
        return mv

    end_mill, drill, notch_mill = cutter("EndMill", 0.3175, 3.2), cutter("Drill", 0.5, 5.2, tip=True), cutter("NotchMill", 0.357, 3.2)
    nose_len, top = V["Snout Length"] * IN, MILL[2] + vise_top + length
    orbit = V["Snout Size"] * IN / 2 + 0.3175
    notch_lo, notch_hi = np.array(w["Notch"]["lo"]), np.array(w["Notch"]["hi"])
    t_notch, notch_angles = setup_pose("notch")
    notch_at = t_notch + rot(**notch_angles) @ np.array([(notch_lo[0] + notch_hi[0]) / 2, 0.0, notch_hi[2]])     # centre of the groove on its face
    for f in range(total):
        # end mill: round the nose, stepping down. Clockwise seen from above: with a right-hand cutter that is
        # climb milling on an outside profile, as a CNC mill cuts it.
        d, phase = tool_depth(tl.CNC_NOSE, 18, 22, f)
        ang = -2 * math.pi * 1.6 * (f - tl.CNC_NOSE[0]) / tl.FPS
        sq = max(abs(math.cos(ang)), abs(math.sin(ang)))
        clear = 6.0 * (1 - ease((f - tl.CNC_NOSE[0]) / 16.0)) if phase == "in" else 6.0 * ease((f - (tl.CNC_NOSE[1] - 22)) / 14.0) if phase == "out" else 0.0
        end_mill.key(f, MILL + np.array([orbit * math.cos(ang) / sq, orbit * math.sin(ang) / sq, vise_top + length - d * nose_len + clear]),
                     visible=tl.CNC_NOSE[0] <= f < tl.CNC_NOSE[1])
        # drill: down the axis from the inlet end
        d, phase = tool_depth(tl.CNC_BORE, 12, 20, f)
        clear = 7.0 * (1 - ease((f - tl.CNC_BORE[0]) / 11.0)) if phase == "in" else 0.0
        if phase == "out":
            d = 1 - ease((f - (tl.CNC_BORE[1] - 20)) / 12.0) * 1.25
        drill.key(f, MILL + np.array([0, 0, vise_top + length - d * (length - 0.4) + clear]), visible=tl.CNC_BORE[0] <= f < tl.CNC_BORE[1])
        # notch: plunge beside the front face
        d, phase = tool_depth(tl.CNC_NOTCH, 10, 22, f)
        clear = 6.0 * (1 - ease((f - tl.CNC_NOTCH[0]) / 9.0)) if phase == "in" else 0.0
        if phase == "out":
            d = 1 - ease((f - (tl.CNC_NOTCH[1] - 22)) / 12.0) * 1.6
        notch_mill.key(f, np.array([notch_at[0], notch_at[1], MILL[2] + vise_top + bar - d * (bar + 0.15) + clear]),
                       visible=tl.CNC_NOTCH[0] <= f < tl.CNC_NOTCH[1])
    for mv in (end_mill, drill, notch_mill):
        mv.write()
    for mv in movers.values():
        mv.write()

    # ---- air: the jet and the exhaust, drawn as moving beads -----------------------------------
    sub = tl.RUN_BLUR_SUBFRAMES
    rng = np.random.default_rng(7)
    jet = UsdGeom.Points.Define(stage, "/World/Air/Jet")
    n_jet = 160
    phase, r0, th = rng.random(n_jet), rng.random(n_jet) ** 0.5, rng.random(n_jet) * 2 * math.pi
    jet_r, x_end = V["Exit Diameter"] * IN / 2, -1.2
    jet.SetWidthsInterpolation(UsdGeom.Tokens.vertex)
    pts, jet_w = jet.CreatePointsAttr(), jet.CreateWidthsAttr()
    reach = {}                                        # the box each cloud of beads stays inside, over the whole video

    def within(prim, points, margin):
        lo, hi = points.min(0) - margin, points.max(0) + margin
        old = reach.get(prim.GetPath())
        reach[prim.GetPath()] = (lo, hi) if old is None else (np.minimum(old[0], lo), np.maximum(old[1], hi))
    exhaust = UsdGeom.Points.Define(stage, "/World/Air/Exhaust")
    n_ex = 60
    ph2, ex_x, ex_d = rng.random(n_ex), rng.uniform(-1, 1, n_ex), rng.uniform(-1, 1, n_ex)
    y_gap = -(V["Duct Back Y"] - 0.125) * IN            # middle of the gap between the back wall and the liner
    z_out = V["Housing Outer Radius"] * IN
    half_out = 0.5 * 3.5 * IN
    ex_pts, ex_w = exhaust.CreatePointsAttr(), exhaust.CreateWidthsAttr()
    exhaust.SetWidthsInterpolation(UsdGeom.Tokens.vertex)
    for i in range((tl.RUN[1] - tl.RUN[0]) * sub + 1):
        f = tl.RUN[0] + i / sub
        on = ease((f - tl.RUN_START) / 6.0)
        s = (phase + 2.6 * (f - tl.RUN[0]) / tl.FPS) % 1.0
        spread = jet_r * (1.0 + 0.9 * s)
        p = np.stack([x_exit + (x_end - x_exit) * s, r0 * spread * np.cos(th), -RP + r0 * spread * np.sin(th)], 1) + HOME
        # Until the air is on the beads have no size. (They used to wait at one point inside the
        # nozzle, and the renderer went on drawing only what fell inside the box they had when
        # they first appeared, which was that point: the jet was never seen.)
        pts.Set(Vt.Vec3fArray.FromNumpy(p.astype(np.float32)), f)
        jet_w.Set(Vt.FloatArray([float(0.16 * on)] * n_jet), f)
        within(jet, p, 0.2)
        s2 = (ph2 + 0.55 * (f - tl.RUN[0]) / tl.FPS) % 1.0
        q = np.stack([ex_x * half_out * (0.75 + 0.5 * s2), y_gap + ex_d * 0.25 - 1.5 * s2 ** 2, z_out - 0.6 + 5.5 * s2], 1) + HOME
        ex_pts.Set(Vt.Vec3fArray.FromNumpy(q.astype(np.float32)), f)
        within(exhaust, q, 0.2)
        ex_w.Set(Vt.FloatArray.FromNumpy((0.21 * on * np.sin(math.pi * np.clip(s2 * 1.05, 0, 1)) ** 0.7).astype(np.float32)), f)
    for prim in (jet, exhaust):
        bind(prim, "Flow")
        visible_between(prim.GetPrim(), [(tl.RUN_START, total)], total)

    # ---- the liner shot's air -----------------------------------------------------------------
    # 1. The exhaust's way out, seen in the cutaway: from the wheel through the window low in the
    #    back wall, up the gap between that wall and the liner, and out of the slot at the top.
    rng2 = np.random.default_rng(11)                  # its own stream: the run's beads stay as they were
    y_wall, y_sheet = -V["Back Face Offset"] * IN, -V["Duct Back Y"] * IN
    y_mid = 0.5 * (y_wall + y_sheet)
    z_window = -0.5 * (V["Exhaust Window Z"] + V["Chamber Radius"]) * IN
    way = np.array([[-0.95, z_window - 0.15], [-1.35, z_window - 0.1], [y_wall, z_window + 0.05], [y_mid + 0.06, z_window + 0.45],
                    [y_mid, z_window + 1.2], [y_mid, z_out - 0.2], [y_mid - 0.15, z_out + 1.6], [y_mid - 0.5, z_out + 3.6]])
    run = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(way, axis=0), axis=1))])
    n_way = 120
    ph3, across, deep = rng2.random(n_way), rng2.uniform(-1, 1, n_way), rng2.random(n_way)
    way_prim = UsdGeom.Points.Define(stage, "/World/Air/Way")
    way_prim.SetWidthsInterpolation(UsdGeom.Tokens.vertex)
    way_pts, way_w = way_prim.CreatePointsAttr(), way_prim.CreateWidthsAttr()
    for i in range((qc - 1 - q0) * sub + 1):
        f = q0 + i / sub
        s3 = (ph3 + 0.42 * (f - q0) / tl.FPS) % 1.0
        at = s3 * run[-1]
        yy, zz = np.interp(at, run, way[:, 0]), np.interp(at, run, way[:, 1])
        free = np.clip((at - run[5]) / (run[-1] - run[5]), 0, 1)                 # 0 inside, growing once it is out of the slot
        early = np.clip(1 - at / run[2], 0, 1)                                   # 1 at the wheel, 0 from the window on
        xx = CUT_X - 0.08 - deep * (0.62 + 1.4 * free)
        yy = yy + across * (0.19 + 0.55 * free - 0.05 * early)
        way_pts.Set(Vt.Vec3fArray.FromNumpy((np.stack([xx, yy, zz], 1) + HOME).astype(np.float32)), f)
        within(way_prim, np.stack([xx, yy, zz], 1) + HOME, 0.2)
        way_w.Set(Vt.FloatArray.FromNumpy((0.19 * np.sin(math.pi * np.clip(s3 * 1.02, 0, 1)) ** 0.5).astype(np.float32)), f)
    bind(way_prim, "Flow")
    visible_between(way_prim.GetPrim(), [(q0, qc)], total)

    # 2. The liner alone: a bead in every facesheet hole behind the cut, moving in and out as the
    #    air in a hole does when the tone passes. Drawn with the tone's own wavelength in the cold
    #    exhaust, travelling up the liner as the sound does, and slowed about two thousand times.
    doc = json.load(open(os.path.join(ROOT, "ntop", "build", "design.json")))
    wavelength = doc["liner"]["sound_speed_ft_s"] * 30.48 / doc["liner"]["target_hz"]          # cm
    cell, r_perf = V["Unit Cell Size"] * IN, V["Perforated Radius"] * IN
    count = int(V["Liner Radius"] / V["Unit Cell Size"]) + 2
    ix, iz = np.meshgrid(np.arange(-count, count + 1), np.arange(-count, count + 1))
    centres = np.stack([ix.ravel() * cell, iz.ravel() * cell], 1)
    corners = centres + cell / 2
    centre_holes = centres[(np.hypot(centres[:, 0], centres[:, 1]) <= r_perf) & (centres[:, 0] < CUT_X + 0.01)]
    corner_holes = corners[(np.hypot(corners[:, 0], corners[:, 1]) <= r_perf) & (corners[:, 0] < CUT_X)]
    holes = np.concatenate([centre_holes, corner_holes])
    wide = np.concatenate([np.full(len(centre_holes), 0.78 * V["Endo Hole Diameter"] * IN), np.full(len(corner_holes), 0.78 * V["Exo Hole Diameter"] * IN)])
    y_plug = y_sheet - 0.5 * V["Facesheet Thickness"] * IN
    plugs = UsdGeom.Points.Define(stage, "/World/Air/Plugs")
    plugs.SetWidthsInterpolation(UsdGeom.Tokens.vertex)
    plugs.CreateWidthsAttr(Vt.FloatArray.FromNumpy(wide.astype(np.float32)))
    plug_pts = plugs.CreatePointsAttr()
    for f in range(qc, q1):
        swing = 0.085 * np.sin(2 * math.pi * (tl.WAVE_HZ * (f - qc) / tl.FPS - holes[:, 1] / wavelength))
        p = np.stack([holes[:, 0], y_plug + swing, holes[:, 1]], 1) + HOME
        plug_pts.Set(Vt.Vec3fArray.FromNumpy(p.astype(np.float32)), float(f))
        within(plugs, p, 0.2)
    bind(plugs, "Flow")
    visible_between(plugs.GetPrim(), [(qc, q1)], total)
    for prim in (jet, exhaust, way_prim, plugs):          # say where each cloud can be, so nothing is culled as it moves
        lo, hi = reach[prim.GetPath()]
        prim.CreateExtentAttr(Vt.Vec3fArray([Gf.Vec3f(*map(float, lo)), Gf.Vec3f(*map(float, hi))]))
    info["quiet"] = {"cut_x": CUT_X, "y_wall": y_wall, "y_sheet": y_sheet, "y_core": -V["Core Front Y"] * IN, "y_core_back": -V["Core Back Y"] * IN,
                     "y_back": -V["Liner Back Y"] * IN, "z_window": z_window, "z_out": z_out, "cell": cell, "wavelength": wavelength,
                     "home": HOME.tolist(), "plugs": int(len(holes)), "centre_holes": int(len(centre_holes)), "corner_holes": int(len(corner_holes))}

    # ---- camera ------------------------------------------------------------------------------
    cam = UsdGeom.Camera.Define(stage, "/World/Cameras/Main")
    cam.CreateFocalLengthAttr(60.0)
    cam.CreateHorizontalApertureAttr(36.0)
    cam.CreateVerticalApertureAttr(36.0 * tl.HEIGHT / tl.WIDTH)
    cam.CreateClippingRangeAttr(Gf.Vec2f(2.0, 100000.0))
    cam_op = cam.AddTransformOp()
    views = []
    for f in range(total):
        eye, target = camera(f, info)
        views.append({"eye": eye.tolist(), "target": target.tolist()})
        fwd = (target - eye) / np.linalg.norm(target - eye)
        right = np.cross(fwd, [0, 0, 1.0])
        right /= np.linalg.norm(right)
        up = np.cross(right, fwd)
        cam_op.Set(Gf.Matrix4d(*right, 0, *up, 0, *(-fwd), 0, *eye, 1), float(f))

    stage.GetRootLayer().Save()

    info["quiet"]["first"] = q0                                 # where the camera is in the liner shot: overlay.py pins labels to parts
    info["quiet"]["views"] = views[q0:q1]
    info["frames"] = total
    info["scene"] = os.path.relpath(path, ROOT).replace("\\", "/")
    json.dump(info, open(os.path.join(SCENE, "scene_info.json" if NAME == "hackallax_air_motor_video" else NAME + ".json"), "w"), indent=1)
    tris = sum(v.get("triangles", 0) for v in info.values() if isinstance(v, dict))
    size = sum(os.path.getsize(os.path.join(GEO, n)) for n in os.listdir(GEO) if n.endswith(".usdc")) + os.path.getsize(path)
    print("scene written: %d frames, %.1f million triangles, %.0f MB, %.0f s" % (total, tris / 1e6, size / 1e6, time.time() - t_all))


# ---------------------------------------------------------------------------------------------
def orbit(target, az, el, dist, front=1.0):
    """Eye position round a target: azimuth from the front (+Y for the motor) toward +X, elevation up."""
    a, e = math.radians(az), math.radians(el)
    return np.asarray(target, float) + dist * np.array([math.cos(e) * math.sin(a), front * math.cos(e) * math.cos(a), math.sin(e)])


def camera(f, info):
    """Eye and target at a frame."""
    centre = HOME + np.array([0.0, -0.6, -0.5])
    # The whole drive: motor, belt and generator. The generator stands on the -X side, which is
    # the right of the picture from the front, so the wide views put the words on the left.
    drive = HOME + np.array([0.42 * GEN[0], 0.0, -1.0])

    def wide(az, el, dist, shift):
        """Look at the whole drive from the front, pushed right by `shift` cm so words fit on the left."""
        a = math.radians(az)
        target = drive - shift * np.array([-math.cos(a), math.sin(a), 0.0])
        return orbit(target, az, el, dist), target

    if f < tl.INTRO[1]:
        u = ease(f / (tl.INTRO[1] - 1))
        return wide(lerp(34, 20, u), lerp(20, 15, u), lerp(128, 116, u), 15.0)
    if f < tl.PRINT[1]:
        c1, c2 = tl.PRINT_CUTS
        if f < c1:                                        # along the two rows of printers
            u = ease((f - tl.PRINT[0]) / (c1 - tl.PRINT[0]))
            target = FARM + np.array([lerp(-5, 0, u), -2.0, 2.5])
            return orbit(target, lerp(-24, -10, u), lerp(33, 36, u), lerp(205, 182, u), front=1), target
        if f < c2:                                        # close on the liner: lattice, then the facesheet closing over it
            u = ease((f - c1) / (c2 - c1))
            target = FARM + np.array([BED_AT["exhaust_liner"][0], BED_AT["exhaust_liner"][1], 1.2])
            return orbit(target, lerp(26, 4, u), lerp(47, 40, u), lerp(58, 50, u), front=1), target
        u = ease((f - c2) / (tl.PRINT[1] - c2))           # pull back as all six finish
        target = FARM + np.array([lerp(-14, 0, u), lerp(8, -1, u), lerp(3.0, 2.0, u)])
        return orbit(target, lerp(-20, 0, u), lerp(26, 38, u), lerp(84, 184, u), front=1), target
    if f < tl.CNC[1]:
        target = MILL + np.array([0, 0, 6.2])
        if f < tl.CNC_BORE[0]:
            u = ease((f - tl.CNC_NOSE[0]) / (tl.CNC_NOSE[1] - tl.CNC_NOSE[0]))
            return orbit(target, lerp(-34, -12, u), lerp(27, 31, u), lerp(29, 25, u), front=1), target
        if f < tl.CNC_NOTCH[0]:
            u = ease((f - tl.CNC_BORE[0]) / (tl.CNC_BORE[1] - tl.CNC_BORE[0]))
            return orbit(target, lerp(16, 34, u), lerp(38, 33, u), lerp(28, 24, u), front=1), target
        u = ease((f - tl.CNC_NOTCH[0]) / (tl.CNC_NOTCH[1] - tl.CNC_NOTCH[0]))
        target = MILL + np.array([1.2, 0, 4.4])
        return orbit(target, lerp(-22, -4, u), lerp(36, 30, u), lerp(24, 27, u), front=1), target
    if f < tl.ASSEMBLY[1]:
        sec = (f - tl.ASSEMBLY[0]) / tl.FPS
        t0, t1 = tl.LINER_VIEW                            # the camera goes behind the motor for the liner and its nuts
        az = keyed([(0, 44), (t0, 36)], sec)
        az = lerp(az, 148, ease((sec - t0) / 1.4)) if sec < t1 else lerp(148, 22, ease((sec - t1) / 1.5))
        el = keyed([(0, 19), (t0, 17), (t0 + 1.5, 20), (t1, 20), (t1 + 1.5, 16), (20.0, 15)], sec)
        dist = keyed([(0, 98), (t0, 92), (t0 + 1.5, 96), (t1, 96), (t1 + 1.6, 122), (20.0, 116)], sec)
        out = ease((sec - t1) / 1.6)                      # then out and across to take the generator in
        a = math.radians(az)
        target = centre * (1 - out) + (drive - 15.0 * np.array([-math.cos(a), math.sin(a), 0.0])) * out
        return orbit(target, az, el, dist), target
    if f < tl.QUIET_CUT:                                  # the motor cut open, from behind and to one side: the exhaust's way out
        u = ease((f - tl.QUIET[0]) / (tl.QUIET_CUT - 1 - tl.QUIET[0]))
        az, el, dist = lerp(*QUIET_VIEW["cut_az"], u), lerp(*QUIET_VIEW["cut_el"], u), lerp(*QUIET_VIEW["cut_dist"], u)
        a = math.radians(az)
        target = HOME + np.array([CUT_X, -1.2, lerp(*QUIET_VIEW["cut_z"], u)]) + QUIET_VIEW["cut_right"] * np.array([-math.cos(a), math.sin(a), 0.0])
        return orbit(target, az, el, dist), target
    if f < tl.QUIET[1]:                                   # the liner alone: in on the cut edge, where the holes meet the cells
        s = (f - tl.QUIET_CUT) / (tl.QUIET[1] - 1 - tl.QUIET_CUT)
        u = 0.94 * ease(s / 0.66) + 0.06 * s              # most of the way in two thirds of the shot, then a slow drift
        az, el, dist = lerp(*QUIET_VIEW["liner_az"], u), lerp(*QUIET_VIEW["liner_el"], u), lerp(*QUIET_VIEW["liner_dist"], u)
        a = math.radians(az)
        right = lerp(*QUIET_VIEW["liner_right"], u)
        target = HOME + np.array([CUT_X, -V["Core Front Y"] * IN, lerp(*QUIET_VIEW["liner_z"], u)]) + right * np.array([-math.cos(a), math.sin(a), 0.0])
        return orbit(target, az, el, dist), target
    u = ease((f - tl.RUN[0]) / (tl.RUN[1] - tl.RUN[0]))   # the run: the read-out is on the left, the drive on the right
    return wide(lerp(24, 17, u), lerp(15, 12, u), lerp(128, 122, u), 17.0)


# Intensities measured against the linear tone map: with these a floor or a face turned to the key
# shows about its own colour, and a shadow keeps about a third of the light.
LIGHT = {"dome": 205.0, "key": 640.0, "from": (0.35, 0.75, 0.60), "section": 610.0, "side": 330.0}
BOLT_AXIS = np.array([-BOLT[0], 0.0, -BOLT[2]])       # nTop's first bolt: the others are copies of it

# ---- the liner shot --------------------------------------------------------------------------
CUT_OPEN = ("housing_body", "housing_cover")          # drawn cut open from a second, cut copy; the wheel and the shaft's parts stay whole
SPLIT_AT_CUT = ("exhaust_liner",)                     # cut open too, but from its own layers, stored either side of the plane
CUT_KEEPS = {"rotor", "bearing_a", "bearing_b", "shaft_screw", "shaft_washer", "shaft_lock_washer", "shaft_nut", "drive_pulley",
             "bolt_0", "bolt_2", "washer_front_0", "washer_front_2", "washer_back_0", "washer_back_2", "nut_0", "nut_2"}   # behind the cut
# camera, (start, end) of each move: azimuth and elevation in degrees, distance, height of the
# point looked at, and how far that point is pushed to the right so the subject sits left of the read-out
QUIET_VIEW = {
    "cut_az": (116.0, 128.0), "cut_el": (12.0, 15.0), "cut_dist": (82.0, 74.0), "cut_z": (1.5, 1.8), "cut_right": 6.2,
    "liner_az": (50.0, 67.0), "liner_el": (12.0, 12.0), "liner_dist": (75.0, 15.5), "liner_z": (0.0, 2.0 * V["Unit Cell Size"] * IN),
    "liner_right": (8.0, 1.4),
}

if __name__ == "__main__":
    main()
