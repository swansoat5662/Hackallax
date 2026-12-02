"""What each step of the test plan should read.

    python model/test_plan.py          writes ntop/build/test_plan.json

The built motor (ntop/build/design.json) is run on the supplies the testing guide steps
through: behind the compressor's regulator at a few settings, from a part-filled tank, and
on the full tank. Each step is run three ways: with the load on (what the oscilloscope and
the tachometer should show), with the load open, and with the belt off (what a mistake at
that step would do). The steps with the load on are also run over the uncertainty sample
(dakota/robust.dat), so the guide can give a range and not one number. Last, the two scores
against the load resistor, for the motor as modelled and for a middling and a weak one from
that sample: which resistor to ask for if the first runs read low.

Everything here is a prediction of the analytical model. Nothing has been measured.
"""
import json
import math
import os

import load
import params
import turbine

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "..", "ntop", "build")
REGULATED = (40.0, 60.0, 90.0, 125.0)            # regulator settings to step through, psig, on a full tank
PART_FILLED = (60.0, 100.0, 150.0)               # the same idea without a regulator: the tank charged to this, psig
LOADS = (5.0, 6.0, 6.67, 8.67, 10.0, 11.0, 12.45, 15.0)    # ohm: values the bank makes from three resistors or fewer; the design's own is added
KEEP = ("average_W", "peak_W", "peak_at_s", "speed_rpm", "speed_end_rpm", "generator_rpm_peak", "volts_peak", "amps_peak",
        "tank_end_psig", "nozzle_inlet_psig", "flow_scfm", "free_run_rpm", "free_run_stress_ratio", "open_load_rpm",
        "open_load_generator_rpm", "open_load_volts", "open_load_stress_ratio", "brake_torque_in_lbf")


def read_table(path):
    """A Dakota tabular file as a list of {column: value}."""
    with open(path) as f:
        names = f.readline().split()
        return [{k: float(v) for k, v in zip(names[2:], line.split()[2:])} for line in f if line.strip()]


def sets(row):
    """The sampled unknowns of one row of the robustness table, routed as dakota/driver.py routes them."""
    rig, coef, hw = {}, {}, {}
    for name in params.UNCERTAIN:
        if name in params.RIG or name == "belt_efficiency":
            rig[name] = row[name]
        elif name in params.COEF:
            coef[name] = row[name]
        else:
            hw[name] = row[name]
    return rig, coef, hw


def centile(values, share):
    values = sorted(values)
    return values[min(int(share * len(values)), len(values) - 1)]


def band(design, supply, sample):
    """5%, median and 95% of the scores, the top speed and the volts over the uncertainty sample, on this supply."""
    rows = []
    for row in sample:
        rig, coef, hw = sets(row)
        rig.update(supply)
        if "charge_psig" in supply:                 # a part-filled tank is filled to what the step says, not to the sampled pressure
            rig["charge_psig"] = supply["charge_psig"]
        rows.append(turbine.evaluate(design, rig, coef, hw, detail=True))
    return {key: [centile([r[key] for r in rows], s) for s in (0.05, 0.50, 0.95)] for key in ("average_W", "peak_W", "speed_rpm", "volts_peak")}


def step(design, name, supply, sample=None):
    low = params.UNCERTAIN["vent_coef"][0]
    r = turbine.evaluate(design, rig=supply, detail=True)
    row = {"name": name, "supply": supply}
    row.update({k: r[k] for k in KEEP})
    row["limits_broken"] = sorted(k for k, v in r.items() if k.startswith("g_") and v > 1.0 + 1e-9)
    r_low = turbine.evaluate(design, rig=supply, coef={"vent_coef": low})
    row["free_run_low_windage"] = {"vent_coef": low, "rpm": r_low["free_run_rpm"], "stress_ratio": r_low["free_run_stress_ratio"]}
    if sample:
        row["band"] = band(design, supply, sample)
    return row


def trace(design, rig=None, coef=None, hw=None, every=5):
    """Time, wheel rpm, volts across the load and tank pressure through the run, thinned."""
    tr = turbine.evaluate(design, rig, coef, hw, detail=True)["trace"]
    return [[round(t, 3), round(rpm, 1), round(math.sqrt(max(watts, 0.0) * design["load_ohm"]), 3), round(psig, 2)]
            for t, rpm, _, watts, psig in tr[::every]]


def main():
    with open(os.path.join(BUILD, "design.json")) as f:
        doc = json.load(f)
    design = doc["design_frozen"]
    sample = read_table(os.path.join(HERE, "..", "dakota", "robust.dat"))
    gen, rig0 = doc["generator"], params.RIG
    out = {"design_load_ohm": design["load_ohm"], "samples": len(sample), "charge_psig": rig0["charge_psig"]}

    # --- the ladder: behind the regulator, then the full tank
    out["regulated"] = [step(design, "regulator at %.0f psig" % p, {"regulator_psig": p}, sample) for p in REGULATED]
    out["full"] = step(design, "full tank, %.0f psig" % rig0["charge_psig"], {}, sample)
    out["part_filled"] = [step(design, "tank charged to %.0f psig" % p, {"charge_psig": p}) for p in PART_FILLED]

    # --- three motors: as modelled, and the middling and the weak one of the uncertainty sample
    ranked = sorted(sample, key=lambda r: r["average_W"])
    cases = {"as modelled": ({}, {}, {}), "middle of the sample": sets(ranked[len(ranked) // 2]), "weak (1 in 20)": sets(ranked[len(ranked) // 20])}
    out["cases"] = {}
    for name, (rig, coef, hw) in cases.items():
        r = turbine.evaluate(design, rig, coef, hw, detail=True)
        loads = []
        for ohm in sorted(LOADS + (design["load_ohm"],)):
            exact = min(load.arrangements(), key=lambda v: abs(v - ohm))
            q = turbine.evaluate(dict(design, load_ohm=exact), rig, coef, hw, detail=True)
            loads.append({"ohm": exact, "wiring": load.arrangements()[exact][0], "resistors": load.arrangements()[exact][1],
                          "average_W": q["average_W"], "peak_W": q["peak_W"], "volts_peak": q["volts_peak"], "amps_peak": q["amps_peak"],
                          "generator_rpm_peak": q["generator_rpm_peak"], "speed_rpm": q["speed_rpm"],
                          "open_load_generator_rpm": q["open_load_generator_rpm"],
                          "worst_resistor_W": load.worst_resistor_watts(exact, q["amps_peak"]),
                          "limits_broken": sorted(k for k, v in q.items() if k.startswith("g_") and v > 1.0 + 1e-9)})
        out["cases"][name] = {"average_W": r["average_W"], "peak_W": r["peak_W"], "speed_rpm": r["speed_rpm"], "volts_peak": r["volts_peak"],
                              "peak_at_s": r["peak_at_s"], "tank_end_psig": r["tank_end_psig"], "trace": trace(design, rig, coef, hw), "loads": loads,
                              "unknowns": {k: v for part in (rig, coef, hw) for k, v in part.items()}}

    # --- figures the bench checks use
    ratio = design["gear_ratio"]
    r_load, r_wind, v_brush = design["load_ohm"], gen["winding_ohm"], rig0["brush_drop_V"]
    full = out["full"]

    def load_volts(gen_rpm):
        """Volts across the design's load with the generator at this speed."""
        return max(gen["kv_V_per_rpm"] * gen_rpm - v_brush, 0.0) * r_load / (r_load + r_wind)

    out["bench"] = {
        "ratio": ratio, "open_volts_per_wheel_rpm": gen["kv_V_per_rpm"] / ratio, "open_volts_per_generator_rpm": gen["kv_V_per_rpm"],
        "volts_at_rated_speed": load_volts(gen["rated_rpm"]), "amps_at_rated_speed": load_volts(gen["rated_rpm"]) / r_load,
        "volts_at_rated_current": gen["cont_A"] * r_load, "rated_rpm": gen["rated_rpm"], "cont_A": gen["cont_A"],
        "overspeed_rpm": gen["overspeed"] * gen["rated_rpm"],
        "rotor_inertia_lb_in2": turbine.evaluate(design, detail=True)["rotor_inertia_lb_in2"],
        "bearing_drag_in_lbf": [params.UNCERTAIN["bearing_drag_in_lbf"][0], params.COEF["bearing_drag_in_lbf"], params.UNCERTAIN["bearing_drag_in_lbf"][1]],
        "wheel_rpm_per_volt_loaded": full["speed_rpm"] / full["volts_peak"],
    }
    with open(os.path.join(BUILD, "test_plan.json"), "w") as f:
        json.dump(out, f, indent=1)
    print("test_plan.json written: %d steps behind the regulator, the full tank, %d part-filled tanks, %d loads for %d motors"
          % (len(out["regulated"]), len(out["part_filled"]), len(LOADS) + 1, len(out["cases"])))
    for row in out["regulated"] + [full]:
        b = row["band"]
        print("  %-24s %4.0f W average, %4.0f W best second (%3.0f to %3.0f over the sample), %5.0f rpm, %4.1f V; belt off %5.0f rpm, %3.0f%% of strength"
              % (row["name"], row["average_W"], row["peak_W"], b["peak_W"][0], b["peak_W"][2], row["speed_rpm"], row["volts_peak"],
                 row["free_run_rpm"], 100 * row["free_run_stress_ratio"]))


if __name__ == "__main__":
    main()
