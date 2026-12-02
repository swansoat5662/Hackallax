"""Probe the open notebook's bodies at the places that decide whether it goes together.

    python tools/ntc.py -f ntop/build/verify.py -t 600

Adds a temporary section of Evaluate Field probes, reads them, deletes the section again
and writes ntop/build/verify.json. A body's field is negative inside it and positive
outside, in inches, so a positive value is the clearance to that body at that point.
Nothing is saved: the notebook file keeps no probes.

Checks:
  jet path     points along and around the jet, from 0.12 in outside the nozzle exit to
               the wheel centre line, must be outside every stationary part (body, cover,
               liner, nozzle)
  tip          points on the bucket tip circle must be Tip Clearance from the housing body
  side A/B     points on the two rotor faces, out at the rim, must be Side Clearance from
               body and cover
  exhaust      points in the exhaust window and up the gap behind the housing must be
               outside body and liner
  liner holes  the middle of an endo hole and of an exo hole, and the channel just behind
               each, must be air (the hole opens into a cell)
  facesheet    a point between holes must be solid
  thread hand  one point on each thread (shaft, housing bolt, air inlet and the generator
               pulley's set screw) that is metal only if the helix is right-handed, and one
               that is metal only if it is left-handed
  access hole  points on the shaft's axis through the liner's facesheet, core and back
               must be air: the hex key's hole is open all the way
  belt         points all the way round the outside of the belt, on both of its edges, must
               be 0.10 in or more from everything that stands still (housing, bolts, air
               fitting, the generator's body): a flat belt's slack side flutters
"""
import json
import math
import time

ROOT = "C:/Users/andrewswanson/Desktop/Hackallax"
exec(compile(open(ROOT + "/ntop/build/units.py", encoding="utf-8").read(), "units.py", "exec"))   # read(), app_scale()
V = json.load(open(ROOT + "/ntop/build/notebook_values.json"))["values"]
rp, tip, hw = V["Pitch Radius"], V["Tip Radius"], V["Half Rotor Width"]
jet_r = 0.5 * V["Exit Diameter"] * 1.05
x_exit = V["Nozzle Exit X"]
back, gap, cell = V["Back Face Offset"], V["Duct Gap"], V["Unit Cell Size"]
rc, rl = V["Chamber Radius"], V["Liner Radius"]

probes = []          # (check, field or body, point)
for i in range(9):   # along the jet, exit to the wheel centre line, on the axis and around it
    x = x_exit - 0.12 - i * (x_exit - 0.12) / 8.0     # starts 0.12 in clear of the exit face
    for dy, dz in ((0, 0), (jet_r, 0), (-jet_r, 0), (0, jet_r), (0, -jet_r)):
        probes.append(("jet path", "Verify Stationary", (x, dy, -rp + dz)))
for k in range(8):   # bucket tip circle against the housing body
    a = 2 * math.pi * k / 8 + 0.2
    probes.append(("tip", "Housing Body", (tip * math.cos(a), 0.0, tip * math.sin(a))))
for k in range(4):   # rotor faces at the rim against body and cover (clear of the window at the bottom)
    a = 2 * math.pi * k / 4 + 0.7
    r = 0.93 * tip
    probes.append(("side A", "Housing Body", (r * math.cos(a), -hw, r * math.sin(a))))
    probes.append(("side B", "Housing Cover", (r * math.cos(a), hw, r * math.sin(a))))
y_gap = -(back + 0.5 * gap)
y_win = -0.5 * (back + V["Chamber Half Width"])
z_win = -(rc - 0.5 * V["Exhaust Window Height"])
probes.append(("exhaust", "Verify Stationary", (0.0, y_win, z_win)))                    # in the window
probes.append(("exhaust", "Verify Stationary", (0.0, y_gap, z_win)))                    # behind the window
for x, z in ((1.5, 0.0), (-1.5, 1.2), (0.0, 2.0), (1.0, rl - 0.25), (0.0, rl + 0.04)):  # up the gap and through the outlet, where the rim would be
    probes.append(("exhaust", "Verify Stationary", (x, y_gap, z)))
# liner: cell centres are at whole multiples of the cell size, corners half a cell away
y_face, y_core = -(V["Duct Back Y"] + 0.5 * V["Facesheet Thickness"]), -(V["Core Front Y"] + 0.05)
cx, cz = 2 * cell, 3 * cell
for y in (y_face, y_core):
    probes.append(("liner holes", "Exhaust Liner", (cx, y, cz)))                                # endo hole and its cell
    probes.append(("liner holes", "Exhaust Liner", (cx + 0.5 * cell, y, cz + 0.5 * cell)))      # exo hole and its channel
probes.append(("facesheet", "Exhaust Liner", (cx + 0.5 * cell, y_face, cz)))                   # between holes
# threads: a point a quarter pitch along and a quarter turn round from a crest, both ways
p_s, p_b, p_n = V["Shaft Thread Pitch"], V["Bolt Thread Pitch"], 1.0 / V["Inlet Threads per Inch"]
r_s, r_b = 0.5 * V["Shaft Thread Diameter"] - 0.3 * p_s, 0.5 * V["Bolt Diameter"] - 0.3 * p_b
depth = 2.25 * p_n
r_n = 0.5 * V["Inlet Pitch Diameter"] - depth * V["Inlet Taper"] + 0.2 * p_n
for hand, s in (("thread right", 1.0), ("thread left", -1.0)):
    probes.append((hand, "Shaft Thread Field", (0.0, 18 * p_s - 0.25 * p_s, s * r_s)))
    probes.append((hand, "Bolt Thread Field", (-V["Bolt X"], -0.25 * p_b, -V["Bolt Z"] + s * r_b)))
    probes.append((hand, "Inlet Thread Field", (V["Nozzle Inlet X"] - depth, 0.0, -rp - s * r_n)))
    # the set screw's thread runs along Z, about the axis (Generator X, Set Screw Y)
    z_ss = math.floor((V["Generator Z"] + V["Key Top Radius"] + 0.35) / p_b) * p_b - 0.25 * p_b
    probes.append((hand, "Set Screw Thread Field", (V["Generator X"], V["Set Screw Y"] + s * r_b, z_ss)))
for y in (y_face, y_core, -(V["Core Back Y"] + 0.5 * V["Backplate Thickness"])):
    probes.append(("access hole", "Exhaust Liner", (0.0, y, 0.0)))
# the belt's outside, all the way round: both pulleys and both spans
g_x, g_z, t_b = V["Generator X"], V["Generator Z"], V["Belt Thickness"]
r_1, r_2 = V["Drive Pulley Outer Radius"], V["Generator Pulley Outer Radius"]
dist = math.hypot(g_x, g_z)
e_x, e_z = g_x / dist, g_z / dist                       # along the line of centres
n_x, n_z = e_z, -e_x                                     # square to it
if n_z < 0:
    n_x, n_z = -n_x, -n_z                                # upward
lean = math.asin((r_2 - r_1) / dist)
ring = []
for k in range(8):
    a = 2 * math.pi * k / 8
    ring.append(((r_1 + t_b) * math.cos(a), (r_1 + t_b) * math.sin(a)))
for k in range(12):
    a = 2 * math.pi * k / 12
    ring.append((g_x + (r_2 + t_b) * math.cos(a), g_z + (r_2 + t_b) * math.sin(a)))
for side in (1.0, -1.0):                                 # upper span, lower span
    m_x, m_z = -math.sin(lean) * e_x + side * math.cos(lean) * n_x, -math.sin(lean) * e_z + side * math.cos(lean) * n_z
    t_x, t_z = math.cos(lean) * e_x + side * math.sin(lean) * n_x, math.cos(lean) * e_z + side * math.sin(lean) * n_z
    for k in range(7):
        s_ = dist * math.cos(lean) * k / 6.0
        ring.append(((r_1 + t_b) * m_x + s_ * t_x, (r_1 + t_b) * m_z + s_ * t_z))
for y in (V["Belt Back Y"], V["Belt Front Y"]):
    for x, z in ring:
        probes.append(("belt", "Verify Belt Neighbours", (x, y, z)))
# the rims of the generator pulley's two flanges, which turn: nothing that stands still may be near them
r_f = V["Generator Pulley Flange Radius"]
for y in (V["Generator Pulley Back Y"], V["Generator Pulley Front Y"]):
    for k in range(12):
        a = 2 * math.pi * k / 12
        probes.append(("flanges", "Verify Belt Neighbours", (g_x + r_f * math.cos(a), y, g_z + r_f * math.sin(a))))

for s in notebook.list_sections():                            # noqa: F821
    if s["name"].startswith("99 "):
        notebook.delete_section(s["id"])                      # noqa: F821
t0 = time.time()
sec = notebook.add_section("99 Verify (temporary)")["id"]     # noqa: F821
names = []
with notebook.paused_updates():                               # noqa: F821
    # one body that is the union of every stationary part: its field is the distance to the nearest of them
    u = notebook.add_block("boolean_union<blend_enum,real_field,list<implicit>>[5.44.0]", sec)["id"]   # noqa: F821
    for body in ("Housing Body", "Housing Cover", "Exhaust Liner", "Nozzle"):
        notebook.append_to_list(body, u, "Bodies")            # noqa: F821
    notebook.add_variable("Verify Stationary", u)             # noqa: F821
    notebook.set_block_visibility("Verify Stationary", False)  # noqa: F821
    u = notebook.add_block("boolean_union<blend_enum,real_field,list<implicit>>[5.44.0]", sec)["id"]   # noqa: F821
    for body in ("Housing Body", "Housing Cover", "Exhaust Liner", "Nozzle", "Fasteners", "Air Fitting", "Generator Frame"):
        notebook.append_to_list(body, u, "Bodies")            # noqa: F821
    notebook.add_variable("Verify Belt Neighbours", u)        # noqa: F821
    notebook.set_block_visibility("Verify Belt Neighbours", False)  # noqa: F821
    for i, (check, body, point) in enumerate(probes):
        b = notebook.add_block("evaluate_field<real_field,point>", sec)["id"]   # noqa: F821
        notebook.connect_block_property(body, "", b, "Scalar field")            # noqa: F821
        notebook.set_block_input(b, "Point", [float(c) for c in point], "in")   # noqa: F821
        name = "Verify Probe %d" % i
        notebook.add_variable(name, b)                                          # noqa: F821
        notebook.set_block_visibility(name, False)                              # noqa: F821
        names.append(name)
values = [read(n) for n in names]                                              # noqa: F821  (inches)
notebook.delete_section(sec)                                                    # noqa: F821

summary = {}
for (check, body, point), v in zip(probes, values):
    s = summary.setdefault(check, {"points": 0, "min": None, "max": None})
    s["points"] += 1
    s["min"] = v if s["min"] is None else min(s["min"], v)
    s["max"] = v if s["max"] is None else max(s["max"], v)
# least clearance each check must show; "inside" checks must be negative everywhere instead
need = {"jet path": 0.05, "tip": V["Tip Clearance"] - 0.005, "side A": V["Side Clearance"] - 0.005,
        "side B": V["Side Clearance"] - 0.005, "exhaust": 0.08, "liner holes": 0.005, "thread left": 0.0,
        "access hole": 0.5 * V["Liner Access Hole Diameter"] - 0.03, "belt": 0.10, "flanges": 0.10}
inside = ("facesheet", "thread right")
ok = (all(summary[k]["min"] is not None and summary[k]["min"] >= need[k] for k in need)
      and all(summary[k]["max"] is not None and summary[k]["max"] < 0 for k in inside))
with open(ROOT + "/ntop/build/verify.json", "w") as f:
    json.dump({"all_clear": ok, "probes": len(probes), "seconds": round(time.time() - t0, 1), "required": need,
               "inside": list(inside), "checks": summary}, f, indent=1)
for k, s in summary.items():
    rule = "must be inside" if k in inside else "needs %.3f" % need[k]
    print("%-12s %3d points  field %.3f to %.3f in  (%s)" % (k, s["points"], s["min"], s["max"], rule))
print("ALL CLEAR" if ok else "PROBLEM FOUND", "in", round(time.time() - t0, 1), "s; sections left:", len(notebook.list_sections()))  # noqa: F821
