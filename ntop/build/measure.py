"""Measure the printed parts of the open notebook: the volume of each.

    python tools/ntc.py -f ntop/build/measure.py -t 900

Adds a temporary section with one Mass Properties block per printed part, reads the
volumes, deletes the section and writes ntop/build/<OUT_NAME>. Nothing is meshed and
nothing is saved: the notebook file keeps no measurement blocks. Volume times the
filament density is the weight of a part printed solid; a slicer's infill setting only
lowers it.
"""
import json
import time

ROOT = "C:/Users/andrewswanson/Desktop/Hackallax"
exec(compile(open(ROOT + "/ntop/build/units.py", encoding="utf-8").read(), "units.py", "exec"))   # read(), app_scale()
# MEASURE_OUT and MEASURE_PARTS can be set first to measure other bodies into another file.
# They are popped: the console keeps names between runs, and a leftover must not steer the next one.
OUT_NAME = globals().pop("MEASURE_OUT", "material.json")
PRINTED = globals().pop("MEASURE_PARTS", ["Rotor", "Housing Body", "Housing Cover", "Exhaust Liner", "Drive Pulley", "Generator Pulley"])
DENSITY = 0.0459          # PETG, lb/in3 (1.27 g/cm3)

for s in notebook.list_sections():                                               # noqa: F821
    if s["name"].startswith("99 "):
        notebook.delete_section(s["id"])                                         # noqa: F821
t0 = time.time()
sec = notebook.add_section("99 Measure (temporary)")["id"]                       # noqa: F821


def binary(func, a, a_prop, b, name):
    """A two-input math block fed by two variables, kept as a named variable."""
    blk = notebook.add_block(func, sec)["id"]                                    # noqa: F821
    ins = [x["name"] for x in notebook.list_block_inputs(blk) if not x["isReturnValue"]]   # noqa: F821
    notebook.connect_block_property(a, a_prop, blk, ins[0])                      # noqa: F821
    notebook.connect_block_property(b, "", blk, ins[1])                          # noqa: F821
    notebook.add_variable(name, blk)                                             # noqa: F821
    return name


with notebook.paused_updates():                                                  # noqa: F821
    # nTop takes no compound unit by name, so the density is built as mass over length cubed
    notebook.add_real_variable("Measure Mass", 1.0, "lbm", sec)                  # noqa: F821
    notebook.add_real_variable("Measure Inch", 1.0, "in", sec)                   # noqa: F821
    notebook.add_real_variable("Measure One", 1.0, "", sec)                      # noqa: F821
    density = "Measure Mass"
    for i in range(3):
        density = binary("divide<real,real>", density, "", "Measure Inch", "Measure Density %d" % i)
    for part in PRINTED:
        b = notebook.add_block("mass_properties<implicit,real_field,real>[1.1.0]", sec)["id"]   # noqa: F821
        notebook.set_block_visibility(b, False)                                   # noqa: F821
        notebook.connect_block_property(part, "", b, "Body")                      # noqa: F821
        notebook.connect_block_property(density, "scalar field", b, "Density")    # noqa: F821
        notebook.set_block_input(b, "Relative Error", 0.005)                      # noqa: F821
        notebook.add_variable("Measure " + part, b)                               # noqa: F821
        binary("multiply<real,real>", "Measure " + part, "volume", "Measure One", "Volume " + part)
volumes = {}
for part in PRINTED:
    for _ in range(600):
        if notebook.block_state("Volume " + part)["buildState"] == "e_OK":       # noqa: F821
            break
        time.sleep(1)
    volumes[part] = read("Volume " + part)                                       # noqa: F821  (in3)
notebook.delete_section(sec)                                                     # noqa: F821

out = {"density_lb_in3": DENSITY, "seconds": round(time.time() - t0, 1), "parts": {}}
for p, v in volumes.items():
    out["parts"][p] = {"volume_in3": round(v, 3), "weight_lb": round(v * DENSITY, 4), "weight_g": round(v * DENSITY * 453.592, 1)}
    print("%-16s %7.3f in3  %6.1f g" % (p, v, v * DENSITY * 453.592))
out["total_in3"] = round(sum(volumes.values()), 3)
out["total_g"] = round(sum(volumes.values()) * DENSITY * 453.592, 1)
with open(ROOT + "/ntop/build/" + OUT_NAME, "w") as f:
    json.dump(out, f, indent=1)
print("total %.2f in3, %.0f g of PETG in %.1f s; sections left: %d" % (out["total_in3"], out["total_g"], out["seconds"], len(notebook.list_sections())))   # noqa: F821
