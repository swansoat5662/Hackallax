"""Mesh every part for the video and export it as an STL. Run inside nTop's Python console:

    python tools/ntc.py -l "notebook.open_notebook(r'<repo>/ntop/Hackallax_Air_Motor.ntop')" -f video/export_meshes.py -t 7200

Every mesh comes from one block, Mesh from Implicit by AT (adaptive tessellation,
mesh_by_adaptive_tets, default overload) with Sharpen on. No other meshing block is used.
The meshes are scratch work for the video only: they are built in a temporary section of
the open notebook, exported to video/meshes/<name>.stl in millimetres, and removed again.
The notebook is never saved, so the deliverable stays free of meshes.

Settings (console globals, popped so they do not leak into later runs):
    MESH_JOBS   list of (file stem, body variable, tolerance in mm, remesh) to run instead of JOBS
    MESH_OUT    folder to write to instead of video/meshes
Progress goes to <out>/export.log; sizes and times to <out>/meshes.json.
"""
import json
import os
import time

nbk = notebook  # noqa: F821  (provided by the nTop console)
ROOT = "C:/Users/andrewswanson/Desktop/Hackallax"
OUT = globals().pop("MESH_OUT", ROOT + "/video/meshes")
AT = "mesh_by_adaptive_tets<implicit,real_field,bool,bool>[6.2.0]"     # Mesh from Implicit by AT
EXPORT = "export_mesh<file_path,mesh,unit_length_enum>"
UNIT = "Video Length Unit"
SECTION = "97 Video Meshes (temporary)"

# file stem, body variable in the notebook, tolerance (mm), remesh.
# Sharpen is always on and Remesh always off. With Sharpen on the triangle count does not
# fall with a coarser tolerance (the liner shell: 3.3 M triangles at 0.3 mm, 5.8 M at 0.8 mm),
# so each tolerance is simply fine enough to resolve the part's smallest feature: thread
# flanks on the hardware and nozzle, 0.035 in lips and walls on the prints.
JOBS = [
    ("bolt_nut", "Bolt Nut", 0.15, False),
    ("bolt_washers", "Bolt Washers", 0.15, False),
    ("bolt", "Bolt", 0.15, False),
    ("shaft_washer", "Shaft Washer", 0.15, False),
    ("shaft_lock_washer", "Shaft Lock Washer", 0.15, False),
    ("shaft_nut", "Shaft Nut", 0.15, False),
    ("shaft_screw", "Shaft Screw", 0.15, False),
    ("bearing_a", "Bearing A", 0.2, False),            # bearing B is the same body moved along the shaft
    ("set_screw", "Set Screw", 0.15, False),
    ("set_screw_nut", "Set Screw Nut", 0.15, False),
    ("second_set_screw", "Second Set Screw", 0.15, False),
    ("second_set_screw_nut", "Second Set Screw Nut", 0.15, False),
    ("air_fitting", "Air Fitting", 0.15, False),
    ("air_tube", "Air Tube", 0.15, False),
    ("generator_shaft", "Generator Shaft", 0.2, False),   # the organisers' generator: reference bodies, plain shapes
    ("generator_frame", "Generator Frame", 0.5, False),
    ("belt", "Belt", 0.3, False),                         # the flat belt: a smooth band
    ("drive_pulley", "Drive Pulley", 0.15, False),
    ("generator_pulley", "Generator Pulley", 0.3, False),
    ("nozzle", "Nozzle", 0.15, False),
    ("nozzle_waste", "Video Nozzle Waste", 0.2, False),
    ("rotor", "Rotor", 0.3, False),
    ("housing_cover", "Housing Cover", 0.3, False),
    ("housing_body", "Housing Body", 0.3, False),
    ("liner_shell", "Video Liner Shell", 0.3, False),
    ("liner_core", "Video Liner Core", 0.4, False),
]
JOBS = globals().pop("MESH_JOBS", JOBS)
os.makedirs(OUT, exist_ok=True)
LOG = OUT + "/export.log"
t0 = time.time()
V = json.load(open(ROOT + "/ntop/build/notebook_values.json"))["values"]     # inches


def note(msg):
    with open(LOG, "a") as f:
        f.write("%6.0f s  %s\n" % (time.time() - t0, msg))


def exists(name):
    try:
        nbk.block_state(name)
        return True
    except Exception:  # noqa: BLE001
        return False


open(LOG, "w").close()
for s in nbk.list_sections():                       # a section left by an interrupted run
    if s["name"] == SECTION:
        nbk.delete_section(s["id"])
sec = nbk.add_section(SECTION)["id"]


def add(func):
    b = nbk.add_block(func, sec)["id"]
    nbk.set_block_visibility(b, False)
    return b


# The console cannot set a length-unit enum or a file path. A one-variable recipe seeds the
# unit (millimetres) and a text variable holds each path.
if not exists(UNIT):
    recipe = {"body": [{"contents": {"type": "unit_length_enum", "value": {"id": "mm"}}, "id": "inst1",
                        "name": UNIT, "type": "unit_length_enum", "variable": True}],
              "description": "", "displayname": "", "inputs": [], "namespaces": [],
              "name": "video_length_unit", "version": [1, 0, 0]}
    rp = OUT + "/unit_seed.json"
    with open(rp, "w") as f:
        json.dump(recipe, f)
    nbk.import_recipe(rp)

# The stock the nozzle is cut from, less the nozzle: what the mill removes. It is meshed like
# every other part so the machining scene needs no geometry from anywhere else.
if any(j[1] == "Video Nozzle Waste" for j in JOBS):
    half, rp_ = V["Nozzle Bar Size"] / 2, V["Pitch Radius"]
    box = add("box_from_corners<point,point>")
    nbk.set_block_input(box, "Point 1", [float(V["Nozzle Exit X"]), -half, -rp_ - half], "in")
    nbk.set_block_input(box, "Point 2", [float(V["Nozzle Inlet X"]), half, -rp_ + half], "in")
    cut = add("boolean_subtract<blend_enum,real_field,implicit,list<implicit>>[5.44.0]")
    ins = [i for i in nbk.list_block_inputs(cut) if not i["isReturnValue"]]
    nbk.connect_block_property(box, "", cut, [i["name"] for i in ins if i["type"] == "implicit"][0])
    nbk.append_to_list("Nozzle", cut, [i["name"] for i in ins if i["type"] == "list<implicit>"][0])
    nbk.add_variable("Video Nozzle Waste", cut)
    nbk.set_block_visibility("Video Nozzle Waste", False)

# The liner is meshed as two simpler bodies, because as one body it ran past 46 GB of memory:
# its shell (rim, back plate, foot and the perforated facesheet) and its lattice core, each with
# the access hole on the shaft's axis. Together they are exactly the Exhaust Liner body.
SUBTRACT = "boolean_subtract<blend_enum,real_field,implicit,list<implicit>>[5.44.0]"
if any(j[1] == "Video Liner Shell" for j in JOBS):
    cut = add(SUBTRACT)
    ins = [i for i in nbk.list_block_inputs(cut) if not i["isReturnValue"]]
    nbk.connect_block_property("Liner Solid", "", cut, [i["name"] for i in ins if i["type"] == "implicit"][0])
    for tool in ("Liner Core Region", "Perforations", "Liner Access Hole"):
        nbk.append_to_list(tool, cut, [i["name"] for i in ins if i["type"] == "list<implicit>"][0])
    nbk.add_variable("Video Liner Shell", cut)
    nbk.set_block_visibility("Video Liner Shell", False)
if any(j[1] == "Video Liner Core" for j in JOBS):          # the lattice with the hex key's access hole through it, as in the Exhaust Liner body
    cut = add(SUBTRACT)
    ins = [i for i in nbk.list_block_inputs(cut) if not i["isReturnValue"]]
    nbk.connect_block_property("Liner Core", "", cut, [i["name"] for i in ins if i["type"] == "implicit"][0])
    nbk.append_to_list("Liner Access Hole", cut, [i["name"] for i in ins if i["type"] == "list<implicit>"][0])
    nbk.add_variable("Video Liner Core", cut)
    nbk.set_block_visibility("Video Liner Core", False)

done = {}
for stem, body, tol, remesh in JOBS:
    t1 = time.time()
    path = "%s/%s.stl" % (OUT, stem)
    if os.path.exists(path):
        os.remove(path)
    mesh_name, export_name, tol_name = "Video Mesh " + stem, "Video Export " + stem, "Video Tolerance " + stem
    with nbk.paused_updates():
        m = add(AT)
        nbk.connect_block_property(body, "", m, "Body")
        # Tolerance is a field input and takes no unit: a real variable in mm feeds it. The input's name ends in a space.
        nbk.add_real_variable(tol_name, float(tol), "mm", sec)
        nbk.connect_block_property(tol_name, "scalar field", m, "Tolerance ")
        nbk.set_block_input(m, "Sharpen", True)
        nbk.set_block_input(m, "Remesh", bool(remesh))
        nbk.add_variable(mesh_name, m)
        nbk.set_block_visibility(mesh_name, False)
        p = add("core.var<text>")
        nbk.set_block_input(p, "Input", path)
        x = add(EXPORT)
        nbk.connect_block_property(p, "", x, "Path")
        nbk.connect_block_property(mesh_name, "", x, "Mesh")
        nbk.connect_block_property(UNIT, "", x, "Units")
        nbk.add_variable(export_name, x)
    state = "?"
    while time.time() - t1 < 3600:
        state = nbk.block_state(export_name)["buildState"]
        mesh_state = nbk.block_state(mesh_name)
        if state == "e_OK" or "ERR" in state.upper() or "FAIL" in state.upper() or "ERR" in mesh_state["buildState"].upper():
            break
        time.sleep(2)
    size = os.path.getsize(path) if os.path.exists(path) else 0
    done[stem] = {"body": body, "tolerance_mm": tol, "sharpen": True, "remesh": bool(remesh), "state": state,
                  "mesh_state": nbk.block_state(mesh_name)["buildState"], "bytes": size,
                  "triangles": max(0, (size - 84) // 50), "seconds": round(time.time() - t1, 1)}
    note("%-18s %-20s tol %.3f mm  %-7s %9d triangles  %6.1f s" % (stem, body, tol, state, done[stem]["triangles"], time.time() - t1))
    nbk.delete_variable(export_name)                # an export block stays live: remove it as soon as the file is written
    nbk.delete_variable(mesh_name)

nbk.delete_section(sec)
with open(OUT + "/meshes.json", "w") as f:
    json.dump({"block": AT, "units": "mm", "seconds": round(time.time() - t0, 1), "meshes": done}, f, indent=1)
print(json.dumps(done, indent=1))
note("finished")
