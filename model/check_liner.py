"""Check every facesheet hole of the liner against the lattice behind it, and measure the
lattice walls. Pure arithmetic on the same fields the notebook builds; no nTop needed.

    python model/check_liner.py

Reads ntop/build/notebook_values.json, writes ntop/build/liner_check.json.

The hole on the shaft's axis is the hex key's access hole, which runs through the whole liner:
it is counted on its own and is not one of the tuned holes.

For each hole (not a sample: all of them) the whole footprint of the hole is tested at
several depths behind the facesheet. It must be air, in the channel network the hole is
meant to feed (endo for cell-centre holes, exo for cell-corner holes), and the hole must
lie wholly inside the lined area. The wall thickness is measured along the surface
normal at many points on the lattice mid-surface, because the notebook builds the wall
from a first-order distance estimate and the true thickness varies a little.
"""
import json
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "..", "ntop", "build")
V = json.load(open(os.path.join(BUILD, "notebook_values.json")))["values"]

a, t, level, floor = V["Unit Cell Size"], V["TPMS Wall Thickness"], V["TPMS Levelset"], V["Gradient Floor"]
r_liner, r_perf = V["Liner Radius"], V["Perforated Radius"]
d_endo, d_exo, sheet = V["Endo Hole Diameter"], V["Exo Hole Diameter"], V["Facesheet Thickness"]
k = 2 * math.pi / a


def field(x, z, d):
    """cos u + cos w + cos d - levelset; a cell centre is on the shaft axis, d is the depth behind the facesheet."""
    return np.cos((x + a / 2) * k) + np.cos((z + a / 2) * k) + np.cos(d * k) - level


def grad(x, z, d):
    return np.sqrt(np.sin((x + a / 2) * k) ** 2 + np.sin((z + a / 2) * k) ** 2 + np.sin(d * k) ** 2)


def wall(x, z, d):
    """The notebook's wall field: negative inside the lattice wall, inches."""
    return np.abs(field(x, z, d)) / np.maximum(grad(x, z, d), floor) / k - t / 2


# ---- every hole ------------------------------------------------------------------------
n = int(r_liner / a) + 2
idx = np.arange(-n, n + 1)
cx, cz = np.meshgrid(idx * a, idx * a)
centres = np.column_stack([cx.ravel(), cz.ravel()])
endo = centres[np.hypot(centres[:, 0], centres[:, 1]) <= r_perf]
d_access = V.get("Liner Access Hole Diameter", 0.0)
if d_access:                                             # the middle cell's hole is the access hole
    endo = endo[np.hypot(endo[:, 0], endo[:, 1]) > 1e-6]
corners = centres + a / 2
exo = corners[np.hypot(corners[:, 0], corners[:, 1]) <= r_perf]

# sample points filling a unit disc: 12 rings x 48 spokes, plus the centre
rr, th = np.meshgrid(np.linspace(1 / 12, 1, 12), np.linspace(0, 2 * math.pi, 48, endpoint=False))
disc = np.column_stack([np.append(0, (rr * np.cos(th)).ravel()), np.append(0, (rr * np.sin(th)).ravel())])
depths = [0.0005, 0.005, 0.010, 0.020, 0.030]            # behind the back of the facesheet


def check(holes, dia, sign):
    """Returns per-hole worst clearance to the lattice wall, the count that are blocked, the
    count in the wrong network, and the least distance from a hole edge to the rim."""
    worst, blocked, wrong = [], 0, 0
    for hx, hz in holes:
        px, pz = hx + disc[:, 0] * dia / 2, hz + disc[:, 1] * dia / 2
        w = np.min([wall(px, pz, d).min() for d in depths])
        f = np.array([field(px, pz, d) for d in depths])
        worst.append(w)
        blocked += w <= 0
        wrong += bool(np.any(sign * f <= 0))
    edge = r_liner - (np.hypot(holes[:, 0], holes[:, 1]) + dia / 2).max()
    return np.array(worst), int(blocked), int(wrong), float(edge)


w_endo, blocked_endo, wrong_endo, edge_endo = check(endo, d_endo, -1.0)
w_exo, blocked_exo, wrong_exo, edge_exo = check(exo, d_exo, +1.0)
# least facesheet left between two neighbouring holes
ligament = a * math.sqrt(2) / 2 - d_endo / 2 - d_exo / 2
open_area = (len(endo) * d_endo ** 2 + len(exo) * d_exo ** 2) / (4 * r_liner ** 2)

# ---- the lattice wall, measured along its normal -----------------------------------------
rng = np.random.default_rng(1)
p = rng.uniform(0, a, size=(40000, 3))
for _ in range(30):                                      # Newton on to the mid-surface F = 0
    f = field(p[:, 0], p[:, 1], p[:, 2])
    g = -k * np.column_stack([np.sin((p[:, 0] + a / 2) * k), np.sin((p[:, 1] + a / 2) * k), np.sin(p[:, 2] * k)])
    g2 = np.maximum((g ** 2).sum(1), 1e-9)
    p -= g * (f / g2)[:, None]
f = field(p[:, 0], p[:, 1], p[:, 2])
g = -k * np.column_stack([np.sin((p[:, 0] + a / 2) * k), np.sin((p[:, 1] + a / 2) * k), np.sin(p[:, 2] * k)])
gn = np.linalg.norm(g, axis=1)
keep = (np.abs(f) < 1e-9) & (gn > 1e-6)
p, nrm = p[keep], g[keep] / gn[keep][:, None]


def reach(direction):
    """Distance along the normal from the mid-surface to where the wall field turns positive."""
    lo, hi = np.zeros(len(p)), np.full(len(p), 2 * t)
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        q = p + direction * nrm * mid[:, None]
        inside = wall(q[:, 0], q[:, 1], q[:, 2]) < 0
        lo, hi = np.where(inside, mid, lo), np.where(inside, hi, mid)
    return 0.5 * (lo + hi)


thick = reach(1.0) + reach(-1.0)
# solid fraction of one cell on a grid
m = 96
gx, gz, gd = np.meshgrid(*(np.linspace(0, a, m, endpoint=False) + a / (2 * m),) * 3, indexing="ij")
solid = float((wall(gx, gz, gd) < 0).mean())

out = {
    "endo_holes": len(endo), "exo_holes": len(exo), "access_holes": 1 if d_access else 0, "access_hole_diameter_in": d_access,
    "access_hole_share_of_outlet_area": (math.pi / 4 * d_access ** 2) / (V["Outlet Width"] * V["Duct Gap"]),
    "access_hole_to_nearest_exo_hole_in": a * math.sqrt(2) / 2 - d_access / 2 - d_exo / 2,
    "endo_blocked": blocked_endo, "exo_blocked": blocked_exo, "endo_wrong_network": wrong_endo, "exo_wrong_network": wrong_exo,
    "endo_least_wall_clearance_in": float(w_endo.min()), "exo_least_wall_clearance_in": float(w_exo.min()),
    "least_hole_edge_to_rim_in": min(edge_endo, edge_exo), "least_ligament_between_holes_in": ligament,
    "open_area_pct_of_lined_area": 100 * open_area, "open_area_pct_per_cell": 100 * math.pi / 4 * (d_endo ** 2 + d_exo ** 2) / a ** 2,
    "wall_thickness_nominal_in": t, "wall_thickness_min_in": float(thick.min()), "wall_thickness_median_in": float(np.median(thick)),
    "wall_thickness_max_in": float(thick.max()), "wall_points_measured": int(len(thick)), "solid_fraction": solid,
    "depths_tested_in": depths, "points_per_hole": int(len(disc) * len(depths)),
}
out["all_holes_open"] = ((blocked_endo + blocked_exo + wrong_endo + wrong_exo == 0) and out["least_hole_edge_to_rim_in"] > 0
                         and out["access_hole_to_nearest_exo_hole_in"] >= V["Minimum Printable Wall"])
out["walls_printable"] = out["wall_thickness_min_in"] >= V["Minimum Printable Wall"] - 0.002
with open(os.path.join(BUILD, "liner_check.json"), "w") as fh:
    json.dump(out, fh, indent=1)
for key, val in out.items():
    print("%-36s %s" % (key, ("%.4f" % val) if isinstance(val, float) else val))
