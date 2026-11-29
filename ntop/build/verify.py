"""Probe the open notebook's bodies at the places that decide whether it goes together.

    python tools/ntc.py -f ntop/build/verify.py -t 600

Adds a temporary section of Evaluate Field probes, reads them, deletes the section again
and writes ntop/build/verify.json. A body's field is negative inside it and positive
outside, in inches, so a positive value is the clearance to that body at that point.
Nothing is saved: the notebook file keeps no probes.

Checks:
  jet path   points along and around the jet, from 0.12 in outside the nozzle exit to the
             wheel centre line, must be outside every stationary part (body, cover,
             stand, nozzle)
  tip        points on the bucket tip circle must be Tip Clearance from the housing body
  side A/B   points on the two rotor faces must be Side Clearance from body and cover
  exhaust    points in the middle of the duct and of the outlet must be outside the stand
"""
import json
import math
import time

ROOT = "C:/Users/andrewswanson/Desktop/Hackallax"
V = json.load(open(ROOT + "/ntop/build/notebook_values.json"))["values"]
rp, tip, hw = V["Pitch Radius"], V["Tip Radius"], V["Half Rotor Width"]
jet_r = 0.5 * V["Exit Diameter"] * 1.05
x_exit = V["Nozzle Exit X"]

probes = []          # (check, body, point)
for i in range(9):   # along the jet, exit to the wheel centre line, on the axis and around it
    x = x_exit - 0.12 - i * (x_exit - 0.12) / 8.0     # starts 0.12 in clear of the exit face
    for dy, dz in ((0, 0), (jet_r, 0), (-jet_r, 0), (0, jet_r), (0, -jet_r)):
        probes.append(("jet path", "Verify Stationary", (x, dy, -rp + dz)))
for k in range(8):   # bucket tip circle against the housing body
    a = 2 * math.pi * k / 8 + 0.2
    probes.append(("tip", "Housing Body", (tip * math.cos(a), 0.0, tip * math.sin(a))))
for k in range(4):   # rotor faces against body and cover
    a = 2 * math.pi * k / 4 + 0.7
    r = 0.6 * tip
    probes.append(("side A", "Housing Body", (r * math.cos(a), -hw, r * math.sin(a))))
    probes.append(("side B", "Housing Cover", (r * math.cos(a), hw, r * math.sin(a))))
probes.append(("exhaust", "Liner Stand", (0.0, 0.0, 0.5 * (V["Liner Top Z"] + V["Liner Bottom Z"]))))
probes.append(("exhaust", "Liner Stand", (0.0, 0.0, V["Duct Floor Z"] + 0.5 * V["Outlet Height"])))

t0 = time.time()
sec = notebook.add_section("99 Verify (temporary)")["id"]     # noqa: F821
names = []
with notebook.paused_updates():                               # noqa: F821
    # one body that is the union of every stationary part: its field is the distance to the nearest of them
    u = notebook.add_block("boolean_union<blend_enum,real_field,list<implicit>>[5.44.0]", sec)["id"]   # noqa: F821
    for body in ("Housing Body", "Housing Cover", "Liner Stand", "Nozzle"):
        notebook.append_to_list(body, u, "Bodies")            # noqa: F821
    notebook.add_variable("Verify Stationary", u)             # noqa: F821
    notebook.set_block_visibility("Verify Stationary", False)  # noqa: F821
    for i, (check, body, point) in enumerate(probes):
        b = notebook.add_block("evaluate_field<real_field,point>", sec)["id"]   # noqa: F821
        notebook.connect_block_property(body, "", b, "Scalar field")            # noqa: F821
        notebook.set_block_input(b, "Point", [float(c) for c in point], "in")   # noqa: F821
        name = "Verify Probe %d" % i
        notebook.add_variable(name, b)                                          # noqa: F821
        notebook.set_block_visibility(name, False)                              # noqa: F821
        names.append(name)
values = [notebook.get_block_input(n, "Input") for n in names]                 # noqa: F821
notebook.delete_section(sec)                                                    # noqa: F821

summary = {}
for (check, body, point), v in zip(probes, values):
    s = summary.setdefault(check, {"points": 0, "min": None, "max": None})
    s["points"] += 1
    s["min"] = v if s["min"] is None else min(s["min"], v)
    s["max"] = v if s["max"] is None else max(s["max"], v)
need = {"jet path": 0.05, "tip": V["Tip Clearance"] - 0.005, "side A": V["Side Clearance"] - 0.005,
        "side B": V["Side Clearance"] - 0.005, "exhaust": 0.1}
ok = all(summary[k]["min"] is not None and summary[k]["min"] >= need[k] for k in need)
with open(ROOT + "/ntop/build/verify.json", "w") as f:
    json.dump({"all_clear": ok, "probes": len(probes), "seconds": round(time.time() - t0, 1), "required": need, "checks": summary}, f, indent=1)
for k, s in summary.items():
    print("%-9s %3d points  clearance %.3f to %.3f in  (needs %.3f)" % (k, s["points"], s["min"], s["max"], need[k]))
print("ALL CLEAR" if ok else "INTERFERENCE FOUND", "in", round(time.time() - t0, 1), "s; sections left:", len(notebook.list_sections()))  # noqa: F821
