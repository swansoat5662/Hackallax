"""Audit the open notebook exhaustively: nothing here is sampled.

    python tools/ntc.py -f ntop/build/audit.py -t 1500        # progress in ntop/build/audit.log

A. Notebook rules. Walks every block, nested ones included: every top-level block is a
   named variable with a comment; every parameter in 00 Params gives Default, Range and
   Units and sits inside its range; every block is built; only the View bodies are shown;
   no block meshes, voxelises, samples a field or imports CAD.
B. Interference. Intersects every pair of the motor's parts, and every pair of the belt
   drive's, and measures the volume of the overlap. The belt, the generator pulley and the
   generator are each also intersected with the whole motor at once. Only the press fits
   may overlap (crush ribs on the bearings and the nozzle). The rotor and the drive pulley
   must not touch the shaft screw anywhere: their bores clear it and their lands clear its
   flat. That the six crush ribs of a bearing seat are found shows how small an overlap the
   method resolves.
C. Clearance. The rotor must lie wholly inside its envelope (an exact cylinder plus the
   hub boss). The envelope, grown by the running gap, is then intersected with every
   stationary part: an empty result proves the gap all the way round. The same for the
   jet's path from the nozzle to the wheel.
   Everything else that turns is treated the same way: the shaft screw's head, the drive
   pulley's neck where it passes through the cover, the drive pulley with its washers and
   nut, and the generator pulley with the belt on it and its two set screws are each swept round
   their axis, grown by a running gap and intersected with everything that stands still.
E. Printing. Each printed part must have plastic on the plane it prints on and none beyond
   it: it sits flat on the bed.
D. Access. Puts a socket-sized cylinder on every bolt head and nut, on the shaft's hex nut,
   on each of the generator pulley's two set screws and on the hex key's path through the
   liner, a washer and a wrench's path on each hold-down slot, a C-clamp's pad and its way in
   on the end of each skid, a straightedge's path across the front faces of the two pulleys,
   and a hand's room round the air tube at the fitting; nothing may be in the way. Nothing
   may reach below the ground and the skids must touch it.

The method is tested as it runs: every press fit must be found (a pair that should overlap
and does not means the measurement missed it), two checks must come out not empty, and a
measurement that is left unbuilt must be waiting, not failed.

Everything is added in a temporary section, measured with Mass Properties (no meshing)
and deleted again. Writes ntop/build/audit.json. nTop never builds the volume of an
empty body, so a measurement that stays unbuilt after every other one has finished is
an empty overlap; the script waits for the queue to go quiet and never for a fixed time
per measurement.
"""
import itertools
import json
import re
import time

ROOT = "C:/Users/andrewswanson/Desktop/Hackallax"
exec(compile(open(ROOT + "/ntop/build/units.py", encoding="utf-8").read(), "units.py", "exec"))   # read(), app_scale()
V = json.load(open(ROOT + "/ntop/build/notebook_values.json"))["values"]
LOG = ROOT + "/ntop/build/audit.log"
PRINTED = ["Rotor", "Housing Body", "Housing Cover", "Exhaust Liner"]
SHAFT = ["Bearing A", "Bearing B", "Shaft Screw", "Shaft Washer", "Shaft Lock Washer", "Shaft Nut"]
# the motor itself: every pair of these is intersected
PARTS = PRINTED + ["Nozzle"] + SHAFT + ["Fasteners", "Drive Pulley", "Air Fitting", "Air Tube"]
# the belt drive and the organisers' generator: every pair of these too (the drive pulley is in both lists)
DRIVE = ["Drive Pulley", "Generator Pulley", "Belt", "Set Screw", "Set Screw Nut", "Second Set Screw", "Second Set Screw Nut",
         "Generator Shaft", "Generator Frame"]
EVERYTHING = PARTS + DRIVE[1:]
STILL = ["Housing Body", "Housing Cover", "Exhaust Liner"]
GROUPS_SHOWN = 9          # the motor's own View bodies; the belt and the generator's side are there to switch on
# pairs that are meant to overlap, and why
PRESS = {("Housing Body", "Bearing A"): "crush ribs in the bearing A seat",
         ("Housing Cover", "Bearing B"): "crush ribs in the bearing B seat",
         ("Housing Body", "Nozzle"): "crush ribs in the nozzle slot"}
NOISE = 1e-5          # in3: below this an overlap is numerical noise on touching faces
QUIET = 75            # s with no measurement finishing before the rest are taken as empty
FORBIDDEN = ("mesh", "voxel", "evaluate_field", "point_map", "sample", "cad_", "import", "export", "remesh")
t0 = time.time()
nbk = notebook                                                              # noqa: F821
open(LOG, "w").close()


def note(msg):
    with open(LOG, "a") as f:
        f.write("%6.0f s  %s\n" % (time.time() - t0, msg))


# ------------------------------------------------------------------------------------ A
for s in nbk.list_sections():
    if s["name"].startswith("99 "):
        nbk.delete_section(s["id"])
problems, census, seen, shown = [], {}, set(), []
sections = nbk.list_sections()
names = [s["name"] for s in sections]
if not all(re.match(r"^\d\d [A-Z]", n) for n in names) or names != sorted(names):
    problems.append("section names are not padded and in order: %s" % names)
if not names[-1].endswith("Visualization"):
    problems.append("the last section is not the visualization section")


def walk(bid):
    """Count the function of a block and of every block wired into it."""
    if bid in seen:
        return
    seen.add(bid)
    func = nbk.get_block_func_id(bid)
    census[func] = census.get(func, 0) + 1
    for i in nbk.list_block_inputs(bid):
        if i["isReturnValue"]:
            continue
        try:
            meta = nbk.get_block_input_meta(bid, i["name"])
        except Exception:
            continue
        if isinstance(meta, dict) and meta.get("type") == "block" and meta.get("blockId"):
            walk(meta["blockId"])


top, n_params = 0, 0
for s in sections:
    blocks = nbk.list_blocks(s["id"])
    if not any(b["funcId"] == "floating_comment" for b in blocks):
        problems.append("section %s has no header comment" % s["name"])
    for b in blocks:
        if b["funcId"] == "floating_comment":
            continue
        top += 1
        name = b["id"]
        if not b["funcId"].startswith("core.var<"):
            problems.append("%s (%s) in %s: top-level block is not a named variable" % (name, b["funcId"], s["name"]))
            walk(name)
            continue
        st = nbk.block_state(name)["buildState"]
        if st != "e_OK":
            problems.append("%s: build state %s" % (name, st))
        comment = nbk.get_block_comment(name) or ""
        if len(comment.strip()) < 12:
            problems.append("%s: no comment" % name)
        if nbk.get_block_visibility(name):
            shown.append(name)
        if s["name"].startswith("00"):
            n_params += 1
            m = re.search(r"Default: (.+?) \| Range: (.+?) \| Units: (.+)$", comment, re.S)
            if not m:
                problems.append("%s: comment lacks Default | Range | Units" % name)
            else:
                rng = re.match(r"^(-?[\d.]+) to (-?[\d.]+)$", m.group(2).strip())
                if rng and b["funcId"] in ("core.var<real>", "core.var<integer>"):
                    val = read(name)                                        # noqa: F821  (inch units)
                    if not (float(rng.group(1)) - 1e-6 <= val <= float(rng.group(2)) + 1e-6):
                        problems.append("%s = %s is outside its stated range %s" % (name, val, m.group(2)))
        inner = nbk.get_block_inside_variable(name)
        if isinstance(inner, dict) and inner.get("id"):
            walk(inner["id"])
        census[b["funcId"]] = census.get(b["funcId"], 0) + 1
bad_funcs = sorted(f for f in census if any(k in f.lower() for k in FORBIDDEN))
if bad_funcs:
    problems.append("blocks that mesh, sample or import: %s" % bad_funcs)
if sorted(shown) != sorted(n for n in shown if n.startswith("View ")) or len(shown) != GROUPS_SHOWN:
    problems.append("visible blocks are not exactly the %d View bodies: %s" % (GROUPS_SHOWN, shown))
if not nbk.get_block_input("All Design Checks Pass", "Input"):
    problems.append("All Design Checks Pass is false")
hygiene = {"sections": names, "top_level_variables": top, "parameters": n_params, "nested_blocks_walked": len(seen),
           "functions_used": len(census), "visible": sorted(shown), "problems": problems}
print("A. notebook rules: %d sections, %d variables (%d parameters), %d nested blocks, %d functions; %d problems"
      % (len(names), top, n_params, len(seen), len(census), len(problems)))
for p in problems:
    print("   !", p)
note("A done: %d problems" % len(problems))

# ------------------------------------------------------------------------------ helpers
sec = nbk.add_section("99 Audit (temporary)")["id"]
jobs = []                      # (group, label, variable holding the volume, note)


def add(func):
    b = nbk.add_block(func, sec)["id"]
    nbk.set_block_visibility(b, False)
    return b


def cyl(p1, p2, r):
    b = add("cylinder<point,point,real>")
    nbk.set_block_input(b, "Point 1", [float(c) for c in p1], "in")
    nbk.set_block_input(b, "Point 2", [float(c) for c in p2], "in")
    nbk.set_block_input(b, "Radius", float(r), "in")
    return b


def box(p1, p2):
    b = add("box_from_corners<point,point>")
    nbk.set_block_input(b, "Point 1", [float(c) for c in p1], "in")
    nbk.set_block_input(b, "Point 2", [float(c) for c in p2], "in")
    return b


def boolean(kind, items):
    b = add("boolean_%s<blend_enum,real_field,list<implicit>>[5.44.0]" % kind)
    for it in items:
        nbk.append_to_list(it, b, "Bodies")
    return b


def minus(body, tools):
    """body with the tools cut away."""
    b = add("boolean_subtract<blend_enum,real_field,implicit,list<implicit>>[5.44.0]")
    ins = [i for i in nbk.list_block_inputs(b) if not i["isReturnValue"]]
    nbk.connect_block_property(body, "", b, [i["name"] for i in ins if i["type"] == "implicit"][0])
    for it in tools:
        nbk.append_to_list(it, b, [i["name"] for i in ins if i["type"] == "list<implicit>"][0])
    return b


def binary(func, a, a_prop, b, name):
    blk = add(func)
    ins = [x["name"] for x in nbk.list_block_inputs(blk) if not x["isReturnValue"]]
    nbk.connect_block_property(a, a_prop, blk, ins[0])
    nbk.connect_block_property(b, "", blk, ins[1])
    nbk.add_variable(name, blk)
    return name


def measure(group, label, body, note_=""):
    """Queue the volume of a body (a block id or a variable name)."""
    n = len(jobs)
    m = add("mass_properties<implicit,real_field,real>[1.1.0]")
    nbk.connect_block_property(body, "", m, "Body")
    nbk.connect_block_property(density, "scalar field", m, "Density")
    nbk.set_block_input(m, "Relative Error", 0.01)
    nbk.add_variable("Audit Mass %d" % n, m)
    jobs.append((group, label, binary("multiply<real,real>", "Audit Mass %d" % n, "volume", "Audit One", "Audit Volume %d" % n), note_))


hw, tip, rp = V["Half Rotor Width"], V["Tip Radius"], V["Pitch Radius"]
gap = min(V["Side Clearance"], V["Tip Clearance"])
with nbk.paused_updates():
    nbk.add_real_variable("Audit Mass", 1.0, "lbm", sec)
    nbk.add_real_variable("Audit Inch", 1.0, "in", sec)
    nbk.add_real_variable("Audit One", 1.0, "", sec)
    density = "Audit Mass"
    for i in range(3):
        density = binary("divide<real,real>", density, "", "Audit Inch", "Audit Density %d" % i)
    # ---- B: every pair of the motor's parts, every pair of the drive's, and the drive against the whole motor
    done = set()
    for a, b in list(itertools.combinations(PARTS, 2)) + list(itertools.combinations(DRIVE, 2)):
        if (a, b) in done:
            continue
        done.add((a, b))
        measure("interference", "%s | %s" % (a, b), boolean("intersect", [a, b]), PRESS.get((a, b), PRESS.get((b, a), "")))
    nbk.add_variable("Audit Motor", boolean("union", [p for p in PARTS if p != "Drive Pulley"]))
    for part in DRIVE[1:]:
        measure("interference", "%s | the whole motor but its drive pulley" % part, boolean("intersect", [part, "Audit Motor"]), "")
    # ---- C: running clearance, proved on the whole envelope
    nbk.add_variable("Audit Still", boolean("union", STILL))
    nbk.add_variable("Audit Still And Nozzle", boolean("union", STILL + ["Nozzle"]))
    nbk.add_variable("Audit Everything", boolean("union", EVERYTHING))
    nbk.add_variable("Audit Not Fasteners", boolean("union", [p for p in EVERYTHING if p != "Fasteners"]))
    nbk.add_variable("Audit Not Air Line", boolean("union", [p for p in EVERYTHING if p not in ("Air Fitting", "Air Tube")]))
    nbk.add_variable("Audit Not Set Screw", boolean("union", [p for p in EVERYTHING if p not in ("Set Screw", "Set Screw Nut")]))
    nbk.add_variable("Audit Not Second Screw", boolean("union", [p for p in EVERYTHING if p not in ("Second Set Screw", "Second Set Screw Nut")]))

    def envelope(c):
        return cyl((0, -(hw + c), 0), (0, hw + c, 0), tip + c)
    measure("clearance", "rotor outside its envelope (tip radius, rotor width, hub boss)",
            minus("Rotor", [envelope(0.0005), cyl((0, 0, 0), (0, V["Bearing B Inner Y"] + 0.0005, 0), V["Hub Boss Radius"] + 0.0005)]), "empty")
    c_nose = V["Snout Clearance"] - 0.005
    measure("clearance", "rotor envelope grown %.3f in against body, cover, liner and nozzle" % c_nose,
            boolean("intersect", [envelope(c_nose), "Audit Still And Nozzle"]), "empty")
    measure("clearance", "rotor envelope grown %.3f in against body, cover and liner" % (gap - 0.005),
            boolean("intersect", [envelope(gap - 0.005), "Audit Still"]), "empty")
    measure("clearance", "rotor envelope grown %.3f in against body, cover and liner (must touch: proves the test bites)" % (gap + 0.010),
            boolean("intersect", [envelope(gap + 0.010), "Audit Still"]), "not empty")
    jet_r = 0.65 * V["Exit Diameter"]
    measure("clearance", "jet tube, %.3f in radius, nozzle exit to wheel centre line, against body, cover and liner" % jet_r,
            boolean("intersect", [cyl((V["Nozzle Exit X"] - 0.005, 0, -rp), (0, 0, -rp), jet_r), "Audit Still"]), "empty")
    # ---- C, continued: everything else that turns, swept round its axis and grown by a running gap
    nbk.add_variable("Audit Standing", boolean("union", STILL + ["Nozzle", "Fasteners", "Air Fitting", "Air Tube", "Generator Frame"]))
    run = 0.03
    y_screw = -(V["Bearing A Offset"] + V["Screw Head Height"])
    measure("moving", "shaft screw's head, grown %.2f in, against everything that stands still" % run,
            boolean("intersect", [cyl((0, y_screw - run, 0), (0, -V["Bearing A Offset"] - 0.002, 0), 0.5 * V["Screw Head Diameter"] + run), "Audit Standing"]), "empty")
    measure("moving", "drive pulley's neck, grown %.2f in, through the cover" % run,
            boolean("intersect", [cyl((0, V["Bearing B Outer Y"] + 0.002, 0), (0, V["Drive Pulley Flange Y"], 0), V["Hub Boss Radius"] + run), "Audit Standing"]), "empty")
    y_nut = V["Shaft Nut Start Y"] + V["Shaft Nut Height"]
    r_drive = max(V["Drive Pulley Flange Radius"], 0.5 * V["Shaft Washer Diameter"], 0.5 * V["Shaft Nut Width"] / 0.866)
    measure("moving", "drive pulley, washers and hex nut, swept and grown %.2f in" % run,
            boolean("intersect", [cyl((0, V["Drive Pulley Flange Y"] - run, 0), (0, y_nut + run, 0), r_drive + run), "Audit Standing"]), "empty")
    g_x, g_z = V["Generator X"], V["Generator Z"]
    r_screw = max(V["Key Top Radius"], 0.5 * V["Generator Shaft Diameter"]) + V["Set Screw Length"] + V["Bolt Head Height"]   # the set screws' heads, at their furthest from the shaft
    hub_sweep = cyl((g_x, V["Generator Pulley Front Y"] + 0.002, g_z), (g_x, V["Generator Pulley Hub End Y"] + 0.05, g_z), r_screw + 0.05)
    rim_sweep = cyl((g_x, V["Generator Pulley Back Y"] - 0.05, g_z), (g_x, V["Generator Pulley Front Y"], g_z), max(V["Generator Pulley Flange Radius"], V["Generator Pulley Outer Radius"] + V["Belt Thickness"]) + 0.05)
    measure("moving", "generator pulley with the belt on it and its two set screws, swept and grown 0.05 in, against everything that stands still",
            boolean("intersect", [boolean("union", [hub_sweep, rim_sweep]), "Audit Standing"]), "empty")
    measure("moving", "the set screws' swept ring against the belt", boolean("intersect", [hub_sweep, "Belt"]), "empty")
    # ---- D: tool access and the ground
    bx, bz = V["Bolt X"], V["Bolt Z"]
    y_head, y_nut = V["Bolt Head Seat Y"], -V["Bolt Nut Seat Y"]
    sockets_front = boolean("union", [cyl((sx * bx, y_head + 0.01, sz * bz), (sx * bx, y_head + 1.5, sz * bz), 0.34) for sx in (-1, 1) for sz in (-1, 1)])
    sockets_back = boolean("union", [cyl((sx * bx, y_nut - 0.01, sz * bz), (sx * bx, y_nut - 1.5, sz * bz), 0.34) for sx in (-1, 1) for sz in (-1, 1)])
    measure("access", "7/16 in socket (0.68 in outside) on the four bolt heads, from the front", boolean("intersect", [sockets_front, "Audit Not Fasteners"]), "empty")
    measure("access", "7/16 in socket (0.68 in outside) on the four nuts, from the back", boolean("intersect", [sockets_back, "Audit Not Fasteners"]), "empty")
    nut_end = V["Shaft Nut Start Y"] + V["Shaft Nut Height"]
    measure("access", "1/2 in socket (0.72 in outside) on the shaft's hex nut, from the front",
            boolean("intersect", [cyl((0, V["Drive Pulley End Y"] + 0.01, 0), (0, nut_end + 1.5, 0), 0.36),
                                  boolean("union", STILL + ["Fasteners", "Nozzle", "Belt", "Generator Pulley", "Drive Pulley"])]), "empty")
    gx, gz, ys = V["Generator X"], V["Generator Z"], V["Set Screw Y"]
    z_seat = gz + V["Key Top Radius"] + V["Set Screw Length"]                              # under the head, screw tight on the key
    measure("access", "7/16 in socket (0.68 in outside) over the generator pulley's first set screw, from above",
            boolean("intersect", [cyl((gx, ys, z_seat + 0.01), (gx, ys, z_seat + 1.6), 0.34), "Audit Not Set Screw"]), "empty")
    x_seat = gx - V["Second Screw Seat Radius"]                                            # under the head, screw tight on the shaft
    measure("access", "7/16 in socket (0.68 in outside) over the generator pulley's second set screw, from its side",
            boolean("intersect", [cyl((x_seat - 0.01, ys, gz), (x_seat - 1.6, ys, gz), 0.34), "Audit Not Second Screw"]), "empty")
    y_key = -(V["Bearing A Offset"] + V["Screw Head Height"])
    measure("access", "3/16 in hex key (0.24 in round) into the screw head from the back, through the liner's access hole",
            boolean("intersect", [cyl((0, y_key - 0.01, 0), (0, y_key - 3.0, 0), 0.12), boolean("union", ["Housing Body", "Housing Cover", "Nozzle", "Fasteners", "Exhaust Liner"])]), "empty")
    # the hold-down screws: a washer at each end of each slot, and a wrench's way in from the front
    z_top, y_slot = V["Skid Top Z"], V["Cover Boss Y"] + 0.5 * V["Skid Front Extension"]
    washers, wrenches = [], []
    for side in (-1, 1):                                       # the generator's side, then the copy on the air inlet's side
        x_mid = -(V["Skid Offset"] + V["Foot Slot Offset"]) + (side + 1) * V["Skid Offset"]
        for end in (-0.5, 0.5):
            x = x_mid + end * V["Foot Slot Travel"]
            washers.append(cyl((x, y_slot, z_top + 0.003), (x, y_slot, z_top + 0.003 + V["Washer Thickness"]), 0.5 * V["Washer Outer Diameter"]))
        wrenches.append(box((x_mid - 0.5, y_slot + 0.25, z_top + 0.08), (x_mid + 0.5, y_slot + 3.0, z_top + 0.40)))
    measure("access", "a 1/4 in flat washer at each end of each hold-down slot", boolean("intersect", [boolean("union", washers), "Audit Everything"]), "empty")
    measure("access", "a 7/16 in open-end wrench's way in from the front to each hold-down screw (1 in wide, 0.3 in high, 2.75 in long)",
            boolean("intersect", [boolean("union", wrenches), "Audit Everything"]), "empty")
    # a C-clamp on the end of each skid: its pad (1 in across) with 1 in of room above, and its bar's way in from the front
    y_pad = V["Skid Gusset End Y"] + 0.5 * V["Clamp Pad Length"]
    clamps = []
    for side in (-1, 1):
        x_pad = -(V["Skid Offset"] + 0.5 * V["Skid Width"] - V["Skid Nozzle Side Reach"]) + (side + 1) * V["Skid Offset"]
        clamps.append(cyl((x_pad, y_pad, z_top + 0.003), (x_pad, y_pad, z_top + 1.0), 0.5))
        clamps.append(box((x_pad - 0.3, y_pad, z_top + 0.25), (x_pad + 0.3, V["Skid Front Y"] + 3.0, z_top + 1.0)))
    measure("access", "a C-clamp on the pad at the end of each skid: a 1 in pad with 1 in of room over it, and its bar in from the front",
            boolean("intersect", [boolean("union", clamps), "Audit Everything"]), "empty")
    pads = [box((-(V["Skid Offset"] + V["Skid Width"] - V["Skid Nozzle Side Reach"]) + (side + 1) * V["Skid Offset"] + 0.05, V["Skid Gusset End Y"] + 0.05, z_top - 0.02),
                (-(V["Skid Offset"] - V["Skid Nozzle Side Reach"]) + (side + 1) * V["Skid Offset"] - 0.05, V["Skid Front Y"] - 0.05, z_top - 0.005)) for side in (-1, 1)]
    measure("access", "the two clamp pads are solid plastic right under their top faces", boolean("intersect", [boolean("union", pads), "Housing Body"]), "not empty")
    # a straightedge laid across the front faces of the two pulleys, under the hex nut and under the generator pulley's hub
    y_face = V["Drive Pulley End Y"] + 0.035
    fall = (gz - 1.6 + 0.46) / gx                              # the line passes 0.46 in under the motor's shaft and 1.6 in under the generator's
    measure("access", "a straightedge's edge across the front faces of both pulleys (0.06 in round, 0.005 in off the faces)",
            boolean("intersect", [cyl((0.6, y_face, -0.46 + 0.6 * fall), (gx - 1.2, y_face, -0.46 + (gx - 1.2) * fall), 0.03), "Audit Everything"]), "empty")
    measure("access", "a hand's room, 1.5 in across and 3 in long, round the air tube and fitting",
            boolean("intersect", [cyl((V["Nozzle Inlet X"] + 0.01, 0, -rp), (V["Nozzle Inlet X"] + 3.0, 0, -rp), 0.75), "Audit Not Air Line"]), "empty")
    # ---- E: each printed part on its bed face (y of the face, and which way is down)
    beds = [("Rotor", -hw, -1), ("Housing Body", -V["Back Face Offset"], -1), ("Housing Cover", V["Chamber Half Width"], -1),
            ("Exhaust Liner", -V["Liner Back Y"], -1), ("Drive Pulley", V["Drive Pulley End Y"], 1), ("Generator Pulley", V["Generator Pulley Back Y"], -1)]
    for part, y_bed, down in beds:
        on_bed = box((-20, min(y_bed, y_bed - down * 0.004), -20), (20, max(y_bed, y_bed - down * 0.004), 20))
        beyond = box((-20, min(y_bed + down * 0.002, y_bed + down * 20), -20), (20, max(y_bed + down * 0.002, y_bed + down * 20), 20))
        measure("printing", "%s: plastic on its bed face" % part, boolean("intersect", [on_bed, part]), "not empty")
        measure("printing", "%s: nothing beyond its bed face" % part, boolean("intersect", [beyond, part]), "empty")
    g = V["Ground Z"]
    measure("ground", "anything below the ground", boolean("intersect", [box((-20, -20, -20), (20, 20, g - 0.002)), "Audit Everything"]), "empty")
    measure("ground", "skids on the ground", boolean("intersect", [box((-20, -20, g - 0.002), (20, 20, g + 0.004)), "Housing Body"]), "not empty")
note("%d measurements queued" % len(jobs))

# ------------------------------------------------------------------------------ read
# The limits run from here, not from the start: creating the blocks alone has taken 12 to 21 minutes.
volume, pending, last, t_read = {}, set(range(len(jobs))), time.time(), time.time()
while pending and time.time() - last < QUIET and time.time() - t_read < 1200:
    for i in sorted(pending):
        if nbk.block_state(jobs[i][2])["buildState"] == "e_OK":
            volume[i] = read(jobs[i][2])                                       # noqa: F821  (in3)
            pending.discard(i)
            last = time.time()
            note("%-13s %-60s %.6f in3" % (jobs[i][0], jobs[i][1][:60], volume[i]))
    time.sleep(1)
note("%d measurements never built: empty bodies" % len(pending))
if not volume:                                # the press fits alone must give four volumes
    problems.append("no measurement built at all: the audit did not run")
states = {}
for i in sorted(pending):                     # an empty body leaves its volume waiting; anything else is a failure of the method
    st = nbk.block_state(jobs[i][2])["buildState"]
    states[st] = states.get(st, 0) + 1
    if st != "e_DIRTY":
        problems.append("%s: its measurement is %s, not waiting on an empty body" % (jobs[i][1], st))
note("unbuilt measurements by state: %s" % states)
if abs(V["Generator Pulley Front Y"] - V["Drive Pulley End Y"]) > 1e-6:
    problems.append("the front faces of the two pulleys are not level: the straightedge instruction of step 7 would misalign them")
results, failed = [], []
for i, (group, label, var, expected) in enumerate(jobs):
    vol = volume.get(i, 0.0)              # an empty body never builds a volume
    if group == "interference":
        ok = vol <= NOISE or bool(expected)
    else:
        ok = (vol <= NOISE) if expected == "empty" else (vol > NOISE)
    if group == "interference" and expected and vol <= NOISE:
        ok = False                            # a press fit that is not found: the measurement did not resolve it
    results.append({"group": group, "check": label, "volume_in3": vol, "built": i in volume, "expected": expected or "empty", "ok": ok})
    if not ok:
        failed.append(label)
nbk.delete_section(sec)

pairs = [r for r in results if r["group"] == "interference"]
overlaps = [r for r in pairs if r["volume_in3"] > NOISE]
print("B. interference: %d pairs, %d overlap" % (len(pairs), len(overlaps)))
for r in overlaps:
    print("   %s %-34s %.6f in3  %s" % (" " if r["ok"] else "!", r["check"], r["volume_in3"], r["expected"] if r["ok"] else "NOT EXPECTED"))
for group, title in (("clearance", "C. clearance"), ("moving", "C. moving"), ("access", "D. access"), ("printing", "E. printing"), ("ground", "   ground")):
    for r in results:
        if r["group"] == group:
            print("%s  %s %s: %.6f in3 (%s)" % (title, " " if r["ok"] else "!", r["check"], r["volume_in3"], r["expected"]))
ok = not problems and not failed
with open(ROOT + "/ntop/build/audit.json", "w") as f:
    json.dump({"ok": ok, "seconds": round(time.time() - t0, 1), "noise_in3": NOISE, "pairs": len(pairs), "unbuilt_states": states,
               "press_fits_found": [r["check"] for r in overlaps if r["ok"]], "hygiene": hygiene,
               "functions": dict(sorted(census.items())), "checks": results}, f, indent=1)
print("AUDIT CLEAN" if ok else "AUDIT FOUND PROBLEMS: %s" % (problems + failed), "in", round(time.time() - t0, 1), "s; sections left:", len(nbk.list_sections()))
note("finished: %s" % ("clean" if ok else "problems"))
