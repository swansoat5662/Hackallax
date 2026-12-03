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
  shaft flat   just above the flat of the shaft screw there must be no steel, under the
               rotor's land, under bearing B and under the drive pulley; under bearing A the
               shoulder must still be round
  lands        just above each land's face there must be plastic (the rotor's, the drive
               pulley's); just below it there must be air: the lands clear the flat
  splitter     at a bucket's face, on the wheel's mid-plane, there must be plastic (the land
               between the two cups); just to each side of it, air (the cups)
  bolt heads   points round each cover bolt's washer, just above the cover's plate, must be
               clear of the cover: no rib of the dome pattern is under or beside a washer
  legs         just inside both faces of each leg, between the skid and the housing, there
               must be plastic, and so must the corner where each leg's outer face meets the
               round housing: the leg runs into the wall across its whole thickness
  leg gap      between the leg under the nozzle and the block round the nozzle bar there must
               be air, in the body and in front of it beside the cover's ear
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
    # the second set screw's thread runs along X, about the axis (Set Screw Y, Generator Z)
    x_ss = math.floor((V["Generator X"] - 0.65) / p_b) * p_b - 0.25 * p_b
    probes.append((hand, "Second Screw Thread Field", (x_ss, V["Set Screw Y"], V["Generator Z"] + s * r_b)))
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

# the flat on the shaft screw and the two lands that sit on it
z_flat, z_land = V["Shaft Flat Offset"], V["Land Offset"]
y_rotor_land = 0.5 * (V["Rotor Land Start Y"] + 0.06 + hw)
y_pulley_land = 0.5 * (V["Bearing B Outer Y"] + V["Pulley Land End Y"])
for y in (y_rotor_land, 0.5 * (V["Bearing B Inner Y"] + V["Bearing B Outer Y"]), y_pulley_land, V["Shoulder End Y"] - 0.02):
    probes.append(("shaft flat", "Shaft Screw", (0.0, y, z_flat + 0.0015)))
probes.append(("shaft round", "Shaft Screw", (0.0, -(hw + 0.5 * V["Bearing Width"]), 0.5 * V["Shaft Diameter"] - 0.003)))
probes.append(("shaft round", "Shaft Screw", (0.0, V["Shaft Flat Start Y"] - 0.03, 0.5 * V["Shaft Diameter"] - 0.003)))
for body, y in (("Rotor", y_rotor_land), ("Rotor", hw + 0.5 * V["Hub Boss Height"]), ("Drive Pulley", y_pulley_land), ("Drive Pulley", V["Bearing B Outer Y"] + 0.05)):
    probes.append(("lands", body, (0.0, y, z_land + 0.004)))
    probes.append(("land gap", body, (0.0, y, z_land - 0.0025)))
probes.append(("land gap", "Rotor", (0.0, V["Rotor Land Start Y"] - 0.04, 0.5 * V["Shaft Diameter"] - 0.002)))       # behind the land the bore is round and open
probes.append(("land gap", "Drive Pulley", (0.0, V["Drive Pulley End Y"] - 0.05, 0.5 * V["Shaft Diameter"] - 0.002)))  # so is the pulley's, in front of its land
# the land between the two cups of the bucket at the bottom of the wheel, just behind its face
half_land = 0.5 * V["Splitter Thickness"]
probes.append(("splitter", "Rotor", (-0.004, 0.0, -rp)))
for side in (-1.0, 1.0):
    probes.append(("cups", "Rotor", (-0.004, side * (half_land + 0.012), -rp)))
# round each cover bolt's washer, just above the cover's plate
r_w = 0.5 * V["Washer Outer Diameter"] + 0.03
for sx_ in (-1, 1):
    for sz_ in (-1, 1):
        for k in range(8):
            a = 2 * math.pi * k / 8
            probes.append(("bolt heads", "Housing Cover", (sx_ * V["Bolt X"] + r_w * math.cos(a), V["Cover Front Y"] + 0.045, sz_ * V["Bolt Z"] + r_w * math.sin(a))))

# the two legs: the generator's side, then its copy under the nozzle
ro, sx_leg = V["Housing Outer Radius"], V["Skid Offset"]
slot_side, far_side = V["Skid Web Slot Side"], V["Skid Web Far Side"]
y_wall = -0.5 * (back + V["Chamber Half Width"])               # in the back wall: behind the nose's tunnel
z_leg = V["Skid Top Z"] + 0.15
for x_a, x_b in ((-(sx_leg + slot_side), -(sx_leg - far_side)), (sx_leg - slot_side, sx_leg + far_side)):
    probes.append(("legs", "Housing Body", (x_a + 0.03, y_wall, z_leg)))
    probes.append(("legs", "Housing Body", (x_b - 0.03, y_wall, z_leg)))
    x_out = x_a + 0.02 if abs(x_a) > abs(x_b) else x_b - 0.02  # just inside the face farthest from the shaft
    probes.append(("legs", "Housing Body", (x_out, y_wall, -math.sqrt(ro * ro - x_out * x_out) - 0.02)))
x_gap = 0.5 * (sx_leg + far_side + V["Nozzle Shoulder X"] - V["Nozzle Boss Wall"])
z_gap = 0.5 * (V["Skid Top Z"] - (rp + V["Nose Slot Half Size"] + V["Nozzle Boss Wall"]))
probes.append(("leg gap", "Verify Stationary", (x_gap, y_wall, z_gap)))
probes.append(("leg gap", "Verify Stationary", (x_gap, 0.5 * (V["Chamber Half Width"] + V["Cover Front Y"]), V["Skid Gusset Top Z"] - 0.06)))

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
        "access hole": 0.5 * V["Liner Access Hole Diameter"] - 0.03, "belt": 0.10, "flanges": 0.10,
        "shaft flat": 0.001, "land gap": 0.0015, "cups": 0.005, "bolt heads": 0.04, "leg gap": 0.04}
inside = ("facesheet", "thread right", "shaft round", "lands", "splitter", "legs")
ok = (all(summary[k]["min"] is not None and summary[k]["min"] >= need[k] for k in need)
      and all(summary[k]["max"] is not None and summary[k]["max"] < 0 for k in inside))
with open(ROOT + "/ntop/build/verify.json", "w") as f:
    json.dump({"all_clear": ok, "probes": len(probes), "seconds": round(time.time() - t0, 1), "required": need,
               "inside": list(inside), "checks": summary}, f, indent=1)
for k, s in summary.items():
    rule = "must be inside" if k in inside else "needs %.3f" % need[k]
    print("%-12s %3d points  field %.3f to %.3f in  (%s)" % (k, s["points"], s["min"], s["max"], rule))
print("ALL CLEAR" if ok else "PROBLEM FOUND", "in", round(time.time() - t0, 1), "s; sections left:", len(notebook.list_sections()))  # noqa: F821
