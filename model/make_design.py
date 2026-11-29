"""Write ntop/build/design.json: the numbers the nTop notebook is built from.

    python model/make_design.py                # default design
    python model/make_design.py dakota/chosen_design.json

Takes the design variables (defaults, or the point chosen from the Dakota Pareto front),
runs the analytical model once and stores the geometry it implies (bucket width, nozzle
exit diameter) together with the predicted performance, so the notebook, the drawing and
the report all read the same file.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import params            # noqa: E402
import turbine           # noqa: E402
import liner             # noqa: E402

# Standard drill sizes (in) the machined throat and exit are rounded to.
DRILLS = [0.0781, 0.0810, 0.0820, 0.0860, 0.0890, 0.0935, 0.0960, 0.0980, 0.0995, 0.1015,
          0.1040, 0.1065, 0.1094, 0.1100, 0.1110, 0.1130, 0.1160, 0.1200, 0.1250, 0.1285,
          0.1360, 0.1405, 0.1406, 0.1440, 0.1470, 0.1495, 0.1520, 0.1540, 0.1562, 0.1570,
          0.1590, 0.1610, 0.1660, 0.1695, 0.1719, 0.1730, 0.1770, 0.1800, 0.1820, 0.1850,
          0.1875, 0.1890, 0.1910, 0.1935, 0.1960, 0.1990, 0.2010, 0.2031, 0.2040, 0.2055]


def nearest(value, sizes):
    return min(sizes, key=lambda s: abs(s - value))


def build(design):
    d = dict(params.defaults(), **design)
    d["bucket_count"] = int(round(d["bucket_count"]))
    # Round to what can be made and bought: drill sizes for the nozzle, 0.01 in elsewhere.
    d["throat_dia"] = nearest(d["throat_dia"], DRILLS)
    exit_dia = nearest(d["throat_dia"] * math.sqrt(d["area_ratio"]), DRILLS)
    d["area_ratio"] = (exit_dia / d["throat_dia"]) ** 2
    d["pitch_radius"] = round(d["pitch_radius"], 2)
    d["web_thickness"] = round(d["web_thickness"], 2)
    d["exit_angle"] = round(d["exit_angle"], 1)
    d["speed_ratio"] = round(d["speed_ratio"], 3)
    first = turbine.evaluate(d, detail=True)
    width = round(d["width_ratio"] * first["jet_dia_in"], 2)        # bucket width, 0.01 in
    d["width_ratio"] = width / first["jet_dia_in"]
    perf = turbine.evaluate(d, detail=True)
    hw = params.HW
    out = {
        "design": d,
        "performance": perf,
        "rig": params.RIG, "coef": params.COEF, "hardware": hw,
        "notebook": {
            "pitch_radius": d["pitch_radius"], "bucket_count": d["bucket_count"],
            "bucket_width": width, "exit_angle": d["exit_angle"],
            "web_thickness": d["web_thickness"],
            "throat_dia": d["throat_dia"], "exit_dia": exit_dia,
            "cup_depth_ratio": hw["cup_depth_ratio"], "cup_length_ratio": hw["cup_length_ratio"],
            "lip_thickness": hw["lip_thickness"], "bucket_back": hw["bucket_back"],
            "rim_thickness": hw["rim_thickness"], "hub_radius": hw["hub_radius"],
            "tip_clearance": hw["tip_clearance"], "side_clearance": hw["side_clearance"],
            "wall": hw["wall"],
        },
    }
    out["liner"] = liner.size(out)
    return out


if __name__ == "__main__":
    src = {}
    if len(sys.argv) > 1:
        with open(sys.argv[1]) as f:
            src = json.load(f)
    result = build(src.get("design", src))
    path = os.path.join(HERE, "..", "ntop", "build", "design.json")
    with open(path, "w") as f:
        json.dump(result, f, indent=1)
    p = result["performance"]
    print("design.json written: %.3f hp peak, %.0f ft lbf in %g s, %.0f rpm, %.1f SCFM"
          % (p["peak_power_hp"], p["energy_ft_lbf"], params.RIG["test_seconds"],
             p["speed_rpm"], p["flow_scfm"]))
