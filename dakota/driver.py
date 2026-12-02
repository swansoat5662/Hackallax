"""Dakota analysis driver: params file in, results file out.

    python driver.py <params file> <results file>

Reads Dakota's standard parameters file, runs the analytical model once and writes
one response per line: the two scores, the limits, then the extra figures a
sampling study asks for (Dakota says how many it wants). Variables are routed by name:
design variables to the design, rig assumptions, model coefficients and material values
to their own sets. When a study varies none of the design variables, the design is the
built one from ntop/build/design.json, with its bucket width, its belt ratio and its load
resistor held as they are, so the study answers "what does this motor do if the rig or the
physics differ".
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "model"))
import params      # noqa: E402
import turbine     # noqa: E402

RESPONSES = ["average_W", "peak_W", "g_stress", "g_bearing", "g_spacing", "g_expansion", "g_cup_span",
             "g_web", "g_roll", "g_seat", "g_count", "g_runaway", "g_gen_speed", "g_gen_current", "g_gen_open"]
EXTRA = ["free_run_rpm", "free_run_stress_ratio", "open_load_generator_rpm"]          # sampling studies only


def read_params(path):
    values = {}
    with open(path) as f:
        count = int(f.readline().split()[0])
        for _ in range(count):
            value, name = f.readline().split()[:2]
            values[name] = float(value)
        wanted = int(f.readline().split()[0])          # "<n> functions"
    return values, wanted


def main(params_path, results_path):
    x, wanted = read_params(params_path)
    names = (RESPONSES + EXTRA)[:wanted]
    design, rig, coef, hw = {}, {}, {}, {}
    for name, value in x.items():
        if name in params.DESIGN:
            design[name] = value
        elif name in params.RIG or name == "belt_efficiency":
            rig[name] = value
        elif name in params.COEF:
            coef[name] = value
        elif name in params.HW:
            hw[name] = value
        else:
            raise KeyError("unknown variable %s" % name)
    if not design:
        with open(os.path.join(HERE, "..", "ntop", "build", "design.json")) as f:
            design = json.load(f)["design_frozen"]
    try:
        r = turbine.evaluate(design, rig, coef, hw)
    except Exception:                      # a sample the model cannot evaluate scores zero
        r = {k: (0.0 if not k.startswith("g_") else 10.0) for k in RESPONSES + EXTRA}
    with open(results_path, "w") as f:
        for k in names:
            f.write("%.10e %s\n" % (r[k], k))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
