"""Take the report and assembly pictures from the open, coloured notebook.

    python tools/ntc.py -f ntop/build/views.py -l "ONLY=None" -f ntop/build/render.py -t 3000

Orthographic only, transparent background. Each picture is logged with the time it took
and the graphics memory in use, and written to docs/img. Visibility and the section
plane are put back as they were at the end. Set ONLY to a list of picture names to redo
just those.
"""
import json
import os
import subprocess
import time

ONLY = globals().get("ONLY")
NOTEBOOK = "C:/Users/andrewswanson/Desktop/Hackallax/ntop/Hackallax_Air_Motor.ntop"
LOG = ROOT + "/ntop/build/render.log"       # noqa: F821  (ROOT comes from views.py)
PARTS = ["Housing Body", "Housing Cover", "Rotor", "Liner Stand", "Nozzle", "Bearing A", "Bearing B",
         "Shaft Screw", "Shaft Washer", "Coupling Nut", "Lower Bolts", "Upper Bolts"]


def gpu_mb():
    try:
        return int(subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                                           creationflags=0x08000000).split()[0])
    except Exception:
        return -1


def note(msg):
    with open(LOG, "a") as f:
        f.write("%s  %s\n" % (time.strftime("%H:%M:%S"), msg))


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
S, top = V["Housing Half Size"], V["Housing Half Size"]
ground, mid = V["Ground Z"], 0.5 * (V["Housing Half Size"] + V["Ground Z"])
height, liner_mid = top - ground, 0.5 * (V["Liner Top Z"] + V["Liner Bottom Z"])
core_y = V["Core Inner Y"] + 0.5 * V["Unit Cell Size"]
ALL = PARTS

# name: (what to show, direction to look from, target, view width, pixel size)
SHOTS = [
    ("hero", lambda: show_set("View"), (0.9, 1.25, 0.55), (0, 0, mid), 1.55 * height, (1500, 1600)),
    ("section_jet", lambda: (section_plane((0, 1, 0)), show_set("Section")), (0, 1, 0), (0, 0, mid), 1.06 * height * 1500 / 2100, (1500, 2100)),
    ("section_shaft", lambda: (section_plane((1, 0, 0)), show_set("Section")), (1, 0, 0), (0, 0, mid), 1.06 * height * 1100 / 2100, (1100, 2100)),
    ("exploded", lambda: (section_plane((0, 1, 0)), show_set("Exploded")), (1.0, -1.3, 0.6), (0.4, -1.2, mid - 0.9), 2.0 * height, (1800, 1500)),
    ("rotor", lambda: show_parts(["Rotor"]), (0.55, 1.0, 0.45), (0, 0, 0), 2.6 * S, (1400, 1300)),
    ("nozzle", lambda: show_parts(["Nozzle"]), (0.9, -1.0, 0.6), (V["Nozzle Shoulder X"] + 0.4, 0, -V["Pitch Radius"]), 2.6, (1400, 1100)),
    ("liner_cut", lambda: (section_plane((0, 1, 0), (0, core_y, 0)), show_set("Section", only=["Liner Stand"])),
     (0.0, 1, 0.0), (0, 0, liner_mid), 3.3, (1500, 1700)),
    ("liner_depth", lambda: (section_plane((1, 0, 0), (0.5 * V["Unit Cell Size"], 0, 0)), show_set("Section", only=["Liner Stand"])),
     (1, 0, 0), (0, 0, liner_mid + 0.9), 2.3, (1500, 1300)),
    ("step1", lambda: (section_plane((0, 1, 0)), show_parts(["Housing Body", "Bearing A"])),
     (0.6, 1.2, 0.6), (0.2, 0, 0), 3.0 * S, (1500, 1300)),
    ("step2", lambda: show_parts(["Housing Body", "Bearing A", "Nozzle", "Rotor"]), (0.6, 1.2, 0.6), (0.2, 0, 0), 3.0 * S, (1500, 1300)),
    ("step3", lambda: show_parts(["Housing Body", "Bearing A", "Nozzle", "Rotor", "Housing Cover", "Bearing B", "Upper Bolts"]),
     (0.6, 1.2, 0.6), (0.2, 0, 0), 3.0 * S, (1500, 1300)),
    ("step4", lambda: show_parts(["Housing Body", "Bearing A", "Nozzle", "Rotor", "Housing Cover", "Bearing B", "Upper Bolts",
                                  "Shaft Screw", "Shaft Washer", "Coupling Nut"]), (0.6, 1.2, 0.5), (0.2, 0, 0), 3.0 * S, (1500, 1300)),
    ("step5", lambda: show_parts(ALL), (0.9, 1.25, 0.55), (0, 0, mid), 1.55 * height, (1500, 1600)),
    ("step6", lambda: show_parts(ALL), (1.0, -0.7, 0.35), (0.6, 0, mid), 1.45 * height, (1500, 1500)),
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
