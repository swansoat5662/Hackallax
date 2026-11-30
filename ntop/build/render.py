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
         "Shaft Screw", "Shaft Washer", "Shaft Lock Washer", "Coupling Nut", "Fasteners"]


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
ALL = PARTS
FRONT, BACK = (0.9, 1.25, 0.55), (0.9, -1.25, 0.5)
# the order of assembly: bearing A; nozzle; shaft, rotor, bearing B and nut; cover; liner and bolts
STEP1, STEP2 = ["Housing Body", "Bearing A"], ["Housing Body", "Bearing A", "Nozzle"]
STEP3 = STEP2 + ["Shaft Screw", "Rotor", "Bearing B", "Shaft Washer", "Shaft Lock Washer", "Coupling Nut"]
STEP4 = STEP3 + ["Housing Cover"]

# name: (what to show, direction to look from, target, view width, pixel size)
SHOTS = [
    ("hero", lambda: show_views("View"), FRONT, (0.1, 0, mid), 1.62 * height, (1600, 1500)),
    ("back", lambda: show_views("View"), BACK, (0.1, 0, mid), 1.62 * height, (1600, 1500)),
    ("section_jet", lambda: (section_plane((0, 1, 0)), show_views("Section")), (0, 1, 0), (0.05, 0, mid), 1.1 * height, (1700, 1750)),
    ("section_shaft", lambda: (section_plane((1, 0, 0)), show_views("Section")), (1, 0, 0), (0, 0, mid), 1.06 * height * 1100 / 2000, (1100, 2000)),
    ("exploded", lambda: (section_plane((0, 1, 0)), show_views("Exploded")), (1.0, 0.5, 0.4), (0.4, 1.7, mid), 2.9 * height, (2300, 1300)),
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
    ("step5", lambda: show_parts(ALL), BACK, (0.1, 0, mid), 1.62 * height, (1500, 1400)),
    ("step6", lambda: show_parts(ALL), (1.0, 0.7, 0.35), (0.5, 0, mid), 1.55 * height, (1500, 1400)),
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
show_set("View")                                                # noqa: F821
for p in PARTS:
    if notebook.get_block_visibility(p):                        # noqa: F821
        notebook.set_block_visibility(p, False)                 # noqa: F821
print(results)
