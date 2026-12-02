"""Take the report and assembly pictures from the open, coloured notebook.

    python tools/ntc.py -f ntop/build/views.py -f ntop/build/render.py -t 3000
    python tools/ntc.py -f ntop/build/views.py -l "RENDER_ONLY=['hero', 'back']" -f ntop/build/render.py -t 600

Orthographic only, transparent background. Each picture is logged with the time it took
and the graphics memory in use, and written to docs/img. Visibility and the section
plane are put back as they were at the end. Set RENDER_ONLY to a list of picture names
to redo just those; it is read once and forgotten.
"""
import json
import os
import subprocess
import time

ONLY = globals().pop("RENDER_ONLY", None)
NOTEBOOK = "C:/Users/andrewswanson/Desktop/Hackallax/ntop/Hackallax_Air_Motor.ntop"
LOG = ROOT + "/ntop/build/render.log"       # noqa: F821  (ROOT comes from views.py)
PARTS = ["Housing Body", "Housing Cover", "Rotor", "Exhaust Liner", "Nozzle", "Bearing A", "Bearing B",
         "Shaft Screw", "Shaft Washer", "Shaft Lock Washer", "Shaft Nut", "Fasteners", "Drive Pulley", "Air Fitting", "Air Tube",
         "Generator Pulley", "Set Screw", "Set Screw Nut", "Second Set Screw", "Second Set Screw Nut", "Belt", "Generator"]


def gpu_mb():
    try:
        return int(subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                                           creationflags=0x08000000).split()[0])
    except Exception:
        return -1


def note(msg):
    with open(LOG, "a") as f:
        f.write("%s  %s\n" % (time.strftime("%H:%M:%S"), msg))


def show_views(prefix, **kw):
    """Show one of the three view sets, with every individually shown part hidden first."""
    for p in PARTS:
        if notebook.get_block_visibility(p):             # noqa: F821
            notebook.set_block_visibility(p, False)      # noqa: F821
    show_set(prefix, **kw)                               # noqa: F821


def show_parts(names):
    """Show individual parts (for the assembly steps); hides all three view sets."""
    show_set(None)                                       # noqa: F821
    for p in PARTS:
        on = p in names
        if notebook.get_block_visibility(p) != on:       # noqa: F821
            notebook.set_block_visibility(p, on)         # noqa: F821


def section_plane(normal, origin=(0.0, 0.0, 0.0)):
    """Point the section plane: its normal, and the point it passes through (inches)."""
    notebook.set_block_input("Section Plane", "Normal", list(normal))           # noqa: F821
    pid = notebook.get_block_input_meta("Section Plane", "Origin")["blockId"]   # noqa: F821
    for axis, value in zip("XYZ", origin):
        if axis != "Y":
            notebook.set_block_input(pid, axis, float(value), "in")             # noqa: F821
    notebook.set_block_input("Section Offset", "Input", float(origin[1]), "in")  # noqa: F821


V = json.load(open(ROOT + "/ntop/build/notebook_values.json"))["values"]         # noqa: F821
R, ground = V["Housing Outer Radius"], V["Ground Z"]
mid, height = 0.5 * (R + ground), R - ground
core_y = -(V["Core Front Y"] + 0.5 * V["Unit Cell Size"])          # middle of the liner core
liner_y = -0.5 * (V["Back Face Offset"] + V["Liner Back Y"])        # middle of the liner
FRONT, BACK = (0.9, 1.25, 0.55), (0.9, -1.25, 0.5)
# the order of assembly: bearing A; fitting and nozzle; shaft, rotor and bearing B; cover; drive pulley and
# nut; liner and bolts; then the generator's pulley, the belt and the hold-downs
STEP1, STEP2 = ["Housing Body", "Bearing A"], ["Housing Body", "Bearing A", "Nozzle", "Air Fitting"]      # the tube goes in last, in step 7
STEP3 = STEP2 + ["Shaft Screw", "Rotor", "Bearing B"]
STEP4 = STEP3 + ["Housing Cover"]
STEP5 = STEP4 + ["Drive Pulley", "Shaft Washer", "Shaft Lock Washer", "Shaft Nut"]
STEP6 = STEP5 + ["Exhaust Liner", "Fasteners"]
ALL = PARTS
gen_x = V["Generator X"]                                            # the generator stands this far to the side
wide = R - gen_x + V["Generator Frame Radius"]                      # from the far side of the generator to the housing's edge
drive_x = 0.5 * (gen_x - V["Generator Frame Radius"] + V["Fitting End X"])     # middle of the whole drive, generator to air fitting

# name: (what to show, direction to look from, target, view width, pixel size)
SHOTS = [
    ("hero", lambda: show_views("View", only=MOTOR), FRONT, (0.3, 0.3, mid), 1.72 * height, (1600, 1500)),                    # noqa: F821
    ("back", lambda: show_views("View", only=MOTOR), BACK, (0.3, 0, mid), 1.72 * height, (1600, 1500)),                       # noqa: F821
    # the whole drive from the front: motor, belt and the organisers' generator beside it
    ("drive", lambda: show_views("View"), (0.25, 1.0, 0.3), (drive_x, 0.5, mid + 0.5), 1.32 * wide, (2200, 1350)),
    ("section_jet", lambda: (section_plane((0, 1, 0)), show_views("Section", only=MOTOR)), (0, 1, 0), (0.4, 0, mid), 1.2 * height, (1700, 1750)),   # noqa: F821
    ("section_shaft", lambda: (section_plane((1, 0, 0)), show_views("Section", only=MOTOR)), (1, 0, 0), (0, 0.45, mid), 1.06 * height * 1300 / 2000, (1300, 2000)),   # noqa: F821
    ("exploded", lambda: (section_plane((0, 1, 0)), show_views("Exploded", hide=["Belt", "Generator Pulley", "Pulley Screw", "Generator"])),
     (1.0, 0.5, 0.4), (0.6, 2.6, mid), 3.5 * height, (2500, 1300)),
    ("rotor", lambda: show_parts(["Rotor"]), (0.55, 1.0, 0.45), (0, 0, 0), 2.3 * R, (1400, 1300)),
    ("nozzle", lambda: show_parts(["Nozzle"]), (0.9, -1.0, 0.6), (V["Nozzle Shoulder X"] + 0.4, 0, -V["Pitch Radius"]), 2.8, (1400, 1100)),
    ("liner_cut", lambda: (section_plane((0, 1, 0), (0, core_y, 0)), show_views("Section", only=["Exhaust Liner"])),
     (0.0, 1, 0.0), (0, 0, -0.1), 2.3 * R, (1600, 1600)),
    # across the back wall, the gap and the liner, at the top edge of the exhaust window
    ("liner_depth", lambda: (section_plane((1, 0, 0)), show_views("Section", only=["Exhaust Liner", "Housing Body"])),
     (1, 0, 0), (0, -0.5 * (V["Liner Back Y"] + V["Half Rotor Width"]), -V["Exhaust Window Z"] + 0.3), 1.2, (1500, 1300)),
    ("step1", lambda: (section_plane((0, 1, 0)), show_parts(STEP1)), (0.6, 1.2, 0.6), (0.1, 0, mid), 1.5 * height, (1500, 1300)),
    ("step2", lambda: show_parts(STEP2), (0.6, 1.2, 0.6), (0.1, 0, mid), 1.5 * height, (1500, 1300)),
    ("step3", lambda: show_parts(STEP3), (0.6, 1.2, 0.6), (0.1, 0, mid), 1.5 * height, (1500, 1300)),
    ("step4", lambda: show_parts(STEP4), (0.6, 1.2, 0.5), (0.1, 0, mid), 1.5 * height, (1500, 1300)),
    ("step5", lambda: show_parts(STEP5), (0.6, 1.2, 0.5), (0.1, 0.4, mid), 1.6 * height, (1500, 1300)),
    ("step6", lambda: show_parts(STEP6), BACK, (0.3, 0, mid), 1.72 * height, (1500, 1400)),
    ("step7", lambda: show_parts(ALL), (0.25, 1.0, 0.3), (drive_x, 0.5, mid + 0.5), 1.32 * wide, (2200, 1350)),
    ("pulleys", lambda: show_parts(["Drive Pulley", "Generator Pulley", "Set Screw", "Set Screw Nut", "Second Set Screw", "Second Set Screw Nut", "Belt",
                                    "Shaft Washer", "Shaft Lock Washer", "Shaft Nut"]),
     (0.35, 1.0, 0.35), (0.5 * gen_x, V["Belt Plane Y"], 0.5 * V["Generator Z"]), 1.25 * (V["Generator Pulley Outer Radius"] - gen_x + 0.8), (2000, 1150)),
    # the stand from low at the front: skids, gussets, slots and clamp pads
    ("stand", lambda: show_views("View", only=MOTOR), (-0.7, 1.0, 0.45), (0, 1.0, ground + 1.1), 9.0, (1700, 1000)),                      # noqa: F821
]

open(LOG, "a").close()
results = {}
for name, prepare, direction, target, width, size in SHOTS:
    if ONLY and name not in ONLY:
        continue
    t = time.time()
    prepare()
    up = (0, 0, 1) if abs(direction[2]) < 0.99 else (0, 1, 0)
    sec = shot(name, direction, target, width, size, up)        # noqa: F821
    results[name] = (round(time.time() - t, 1), gpu_mb())
    note("%-14s %6.1f s  %6d MB" % (name, results[name][0], results[name][1]))
    if results[name][1] > 13000:
        # nTop does not hand graphics memory back while a notebook stays open: reopen it
        notebook.open_notebook(NOTEBOOK)                         # noqa: F821
        note("reopened the notebook: %d MB" % gpu_mb())
section_plane((0, 1, 0))
show_set("View", only=MOTOR)                                    # noqa: F821  (as the notebook is saved: the motor's own bodies)
for p in PARTS:
    if notebook.get_block_visibility(p):                        # noqa: F821
        notebook.set_block_visibility(p, False)                 # noqa: F821
print(results)
