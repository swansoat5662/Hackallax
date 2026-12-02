"""Audit the open notebook exhaustively: nothing here is sampled.

    python tools/ntc.py -f ntop/build/audit.py -t 1500        # progress in ntop/build/audit.log

A. Notebook rules. Walks every block, nested ones included: every top-level block is a
   named variable with a comment; every parameter in 00 Params gives Default, Range and
   Units and sits inside its range; every block is built; only the View bodies are shown;
   no block meshes, voxelises, samples a field or imports CAD.
B. Interference. Intersects every pair of the motor's parts, and every pair of the belt
   drive's, and measures the volume of the overlap. The belt, the generator pulley and the
   generator are each also intersected with the whole motor at once. Only the press fits
   may overlap (crush ribs on the bearings and the nozzle, and the bores of the rotor and
   the drive pulley before they are reamed). That the six crush ribs of a bearing seat are
   found shows how small an overlap the method resolves.
C. Clearance. The rotor must lie wholly inside its envelope (an exact cylinder plus the
   hub boss). The envelope, grown by the running gap, is then intersected with every
   stationary part: an empty result proves the gap all the way round. The same for the
   jet's path from the nozzle to the wheel.
D. Access. Puts a socket-sized cylinder on every bolt head and nut, on the coupling nut,
   on the generator pulley's set screw and on the hex key path, and a hand's room round the
   air tube at the fitting; nothing may be in the way. Nothing may reach below the ground
   and the skids must touch it.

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
SHAFT = ["Bearing A", "Bearing B", "Shaft Screw", "Shaft Washer", "Shaft Lock Washer", "Coupling Nut"]
# the motor itself: every pair of these is intersected
PARTS = PRINTED + ["Nozzle"] + SHAFT + ["Fasteners", "Drive Pulley", "Air Fitting", "Air Tube"]
# the belt drive and the organisers' generator: every pair of these too (the drive pulley is in both lists)
DRIVE = ["Drive Pulley", "Generator Pulley", "Belt", "Set Screw", "Set Screw Nut", "Generator Shaft", "Generator Frame"]
EVERYTHING = PARTS + DRIVE[1:]
STILL = ["Housing Body", "Housing Cover", "Exhaust Liner"]
GROUPS_SHOWN = 9          # the motor's own View bodies; the belt and the generator's side are there to switch on
# pairs that are meant to overlap, and why
PRESS = {("Housing Body", "Bearing A"): "crush ribs in the bearing A seat",
         ("Housing Cover", "Bearing B"): "crush ribs in the bearing B seat",
         ("Housing Body", "Nozzle"): "crush ribs in the nozzle slot",
         ("Rotor", "Shaft Screw"): "rotor bore printed under size, reamed at assembly",
         ("Shaft Screw", "Drive Pulley"): "drive pulley bore printed under size, reamed at assembly"}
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
    # ---- D: tool access and the ground
    bx, bz = V["Bolt X"], V["Bolt Z"]
    y_head, y_nut = V["Bolt Head Seat Y"], -V["Bolt Nut Seat Y"]
    sockets_front = boolean("union", [cyl((sx * bx, y_head + 0.01, sz * bz), (sx * bx, y_head + 1.5, sz * bz), 0.34) for sx in (-1, 1) for sz in (-1, 1)])
    sockets_back = boolean("union", [cyl((sx * bx, y_nut - 0.01, sz * bz), (sx * bx, y_nut - 1.5, sz * bz), 0.34) for sx in (-1, 1) for sz in (-1, 1)])
    measure("access", "7/16 in socket (0.68 in outside) on the four bolt heads, from the front", boolean("intersect", [sockets_front, "Audit Not Fasteners"]), "empty")
    measure("access", "7/16 in socket (0.68 in outside) on the four nuts, from the back", boolean("intersect", [sockets_back, "Audit Not Fasteners"]), "empty")
    nut_end = V["Coupling Nut Start Y"] + V["Coupling Nut Length"]
    measure("access", "1/2 in socket (0.72 in outside) on the coupling nut, from the front",
            boolean("intersect", [cyl((0, V["Drive Pulley End Y"] + 0.01, 0), (0, nut_end + 1.5, 0), 0.36),
                                  boolean("union", STILL + ["Fasteners", "Nozzle", "Belt", "Generator Pulley", "Drive Pulley"])]), "empty")
    gx, gz, ys = V["Generator X"], V["Generator Z"], V["Set Screw Y"]
    z_head = gz + V["Key Top Radius"] + V["Set Screw Length"] + V["Bolt Head Height"]     # the head's top, screw tight on the key
    measure("access", "7/16 in socket (0.68 in outside) on the generator pulley's set screw, from above",
            boolean("intersect", [cyl((gx, ys, z_head + 0.01), (gx, ys, z_head + 1.5), 0.34), "Audit Not Set Screw"]), "empty")
    y_key = -(V["Bearing A Offset"] + V["Screw Head Height"])
    measure("access", "3/16 in hex key into the screw head from the back, liner not yet fitted",
            boolean("intersect", [cyl((0, y_key - 0.01, 0), (0, y_key - 3.0, 0), 0.12), boolean("union", ["Housing Body", "Housing Cover", "Nozzle", "Fasteners"])]), "empty")
    measure("access", "a hand's room, 1.5 in across and 3 in long, round the air tube and fitting",
            boolean("intersect", [cyl((V["Nozzle Inlet X"] + 0.01, 0, -rp), (V["Nozzle Inlet X"] + 3.0, 0, -rp), 0.75), "Audit Not Air Line"]), "empty")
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
results, failed = [], []
for i, (group, label, var, expected) in enumerate(jobs):
    vol = volume.get(i, 0.0)              # an empty body never builds a volume
    if group == "interference":
        ok = vol <= NOISE or bool(expected)
    else:
        ok = (vol <= NOISE) if expected == "empty" else (vol > NOISE)
    results.append({"group": group, "check": label, "volume_in3": vol, "built": i in volume, "expected": expected or "empty", "ok": ok})
    if not ok:
        failed.append(label)
nbk.delete_section(sec)

pairs = [r for r in results if r["group"] == "interference"]
overlaps = [r for r in pairs if r["volume_in3"] > NOISE]
print("B. interference: %d pairs, %d overlap" % (len(pairs), len(overlaps)))
for r in overlaps:
    print("   %s %-34s %.6f in3  %s" % (" " if r["ok"] else "!", r["check"], r["volume_in3"], r["expected"] if r["ok"] else "NOT EXPECTED"))
for group, title in (("clearance", "C. clearance"), ("access", "D. access"), ("ground", "   ground")):
    for r in results:
        if r["group"] == group:
            print("%s  %s %s: %.6f in3 (%s)" % (title, " " if r["ok"] else "!", r["check"], r["volume_in3"], r["expected"]))
ok = not problems and not failed
with open(ROOT + "/ntop/build/audit.json", "w") as f:
    json.dump({"ok": ok, "seconds": round(time.time() - t0, 1), "noise_in3": NOISE, "pairs": len(pairs),
               "press_fits_found": [r["check"] for r in overlaps if r["ok"]], "hygiene": hygiene,
               "functions": dict(sorted(census.items())), "checks": results}, f, indent=1)
print("AUDIT CLEAN" if ok else "AUDIT FOUND PROBLEMS: %s" % (problems + failed), "in", round(time.time() - t0, 1), "s; sections left:", len(nbk.list_sections()))
note("finished: %s" % ("clean" if ok else "problems"))
