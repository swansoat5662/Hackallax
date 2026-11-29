"""Dakota analysis driver: params file in, results file out.

    python driver.py <params file> <results file>

Reads Dakota's standard parameters file, runs the analytical model once and writes
one response per line. Variables are routed by name: design variables to the design,
rig assumptions and model coefficients to their own sets. When a study varies only rig
or coefficient values, the design comes from chosen_design.json.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "model"))
import params      # noqa: E402
import turbine     # noqa: E402

RESPONSES = ["peak_power_hp", "energy_ft_lbf", "g_stress", "g_bearing", "g_spacing",
             "g_expansion", "g_cup_span", "g_web", "g_count", "g_runaway", "g_stack"]


def read_params(path):
    values = {}
    with open(path) as f:
        count = int(f.readline().split()[0])
        for _ in range(count):
            value, name = f.readline().split()[:2]
            values[name] = float(value)
    return values


def main(params_path, results_path):
    x = read_params(params_path)
    design, rig, coef = {}, {}, {}
    for name, value in x.items():
        if name in params.DESIGN:
            design[name] = value
        elif name in params.RIG:
            rig[name] = value
        elif name in params.COEF:
            coef[name] = value
        else:
            raise KeyError("unknown variable %s" % name)
    if not design:
        with open(os.path.join(HERE, "chosen_design.json")) as f:
            design = json.load(f)["design"]
    try:
        r = turbine.evaluate(design, rig, coef)
    except Exception:                      # a sample the model cannot evaluate scores zero
        r = {k: (0.0 if not k.startswith("g_") else 10.0) for k in RESPONSES}
    with open(results_path, "w") as f:
        for k in RESPONSES:
            f.write("%.10e %s\n" % (r[k], k))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
