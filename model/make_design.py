"""Write ntop/build/design.json: the numbers the nTop notebook is built from.

    python model/make_design.py                # default design
    python model/make_design.py dakota/chosen_design.json

Takes the design variables (defaults, or the point chosen from the Dakota Pareto front),
rounds them to sizes that can be made, polishes the result on that grid of makeable
sizes, and stores the geometry and the predicted performance, so the notebook, the
drawing and the report all read the same file.

The polish matters because the genetic algorithm stops a little short of the optimum
(it recombines the samples it started from), and because rounding moves a design off
the optimum and can break a limit that was exactly met. Starting from the rounded Dakota
point it steps one variable at a time on the grid (0.01 in, one bucket, one drill size)
and keeps any step that raises peak power and 30 s energy together without breaking a
limit, until no step helps.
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
          0.1875, 0.1890, 0.1910, 0.1935, 0.1960, 0.1990, 0.2010, 0.2031, 0.2040, 0.2055,
          0.2090, 0.2130, 0.2188, 0.2210, 0.2280, 0.2340, 0.2344, 0.2380, 0.2420, 0.2460, 0.2500]
# Grid the other variables are made on: (step, decimals)
GRID = {"pitch_radius": (0.01, 2), "bucket_count": (1, 0), "bucket_width_in": (0.01, 2),
        "exit_angle": (0.5, 1), "web_thickness": (0.01, 2), "speed_ratio": (0.002, 3)}


def nearest(value, sizes):
    return min(sizes, key=lambda s: abs(s - value))


def worst(perf, relax=()):
    return max(v for k, v in perf.items() if k.startswith("g_") and k not in relax)


def polish(d, relax=()):
    """Climb on the grid of makeable sizes. Returns the design and a record of the climb."""
    lo = {k: v[1] for k, v in params.DESIGN.items()}
    hi = {k: v[2] for k, v in params.DESIGN.items()}
    count = [0]

    def run(t):
        count[0] += 1
        return turbine.evaluate(t)

    def neighbours(t):
        jet = turbine.evaluate(t, detail=True)["jet_dia_in"]
        for key, (step, places) in GRID.items():
            for mult in (1, -1, 4, -4):
                n = dict(t)
                n[key] = round(t[key] + mult * step, places) if places else int(t[key] + mult * step)
                if key == "bucket_width_in":
                    if not lo["width_ratio"] * jet - 1e-9 <= n[key] <= hi["width_ratio"] * jet + 1e-9:
                        continue
                elif not lo[key] - 1e-9 <= n[key] <= hi[key] + 1e-9:
                    continue
                yield n
        i_t, i_e = DRILLS.index(t["throat_dia"]), DRILLS.index(t["exit_dia"])
        for dt, de in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, -1)):
            if not (0 <= i_t + dt < len(DRILLS) and 0 <= i_e + de < len(DRILLS)):
                continue
            n = dict(t, throat_dia=DRILLS[i_t + dt], exit_dia=DRILLS[i_e + de])
            n["area_ratio"] = (n["exit_dia"] / n["throat_dia"]) ** 2
            if (lo["throat_dia"] - 1e-9 <= n["throat_dia"] <= hi["throat_dia"] + 1e-9
                    and lo["area_ratio"] - 1e-9 <= n["area_ratio"] <= hi["area_ratio"] + 1e-9):
                yield n

    perf = run(d)
    start = {"peak_power_hp": perf["peak_power_hp"], "energy_ft_lbf": perf["energy_ft_lbf"], "worst_limit": worst(perf, relax)}
    moves = 0
    for _ in range(400):                      # first make it meet every limit ...
        if worst(perf, relax) <= 1.0:
            break
        d, perf = min(((n, run(n)) for n in neighbours(d)), key=lambda c: worst(c[1], relax))
        moves += 1
    else:
        raise SystemExit("no design near the optimum meets every limit after rounding")
    p0, e0 = perf["peak_power_hp"], perf["energy_ft_lbf"]
    score = lambda r: r["peak_power_hp"] / p0 + r["energy_ft_lbf"] / e0     # noqa: E731
    for _ in range(400):                      # ... then climb while a step raises the two objectives together
        best, best_perf = None, perf
        for n in neighbours(d):
            r = run(n)
            if worst(r, relax) <= 1.0 and score(r) > score(best_perf) + 1e-7:
                best, best_perf = n, r
        if best is None:
            break
        d, perf, moves = best, best_perf, moves + 1
    return d, {"start": start, "moves": moves, "evaluations": count[0]}


def build(design, relax=()):
    base = dict(params.defaults(), **design)
    base["bucket_count"] = int(round(base["bucket_count"]))
    for key in ("pitch_radius", "web_thickness", "exit_angle", "speed_ratio"):
        step, places = GRID[key]
        base[key] = round(round(base[key] / step) * step, places)
    # Round to what can be made and bought: drill sizes for the nozzle, the grid elsewhere.
    # The optimum usually falls between two drill sizes, so both are polished and the
    # better one kept.
    top = params.DESIGN["throat_dia"][2]
    drills = [s for s in DRILLS if s <= top + 1e-9]
    wanted = min(base["throat_dia"], top)
    starts = sorted({max([s for s in drills if s <= wanted + 1e-9] or drills[:1]), min([s for s in drills if s >= wanted - 1e-9] or drills[-1:])})
    results = []
    for throat in starts:
        d = dict(base, throat_dia=throat)
        d["exit_dia"] = nearest(throat * math.sqrt(base["area_ratio"]), [s for s in DRILLS if s >= throat])
        d["area_ratio"] = (d["exit_dia"] / throat) ** 2
        jet = turbine.evaluate(d, detail=True)["jet_dia_in"]
        d["bucket_width_in"] = round(base["width_ratio"] * jet, 2)    # from here on the width is a fixed size
        d, record = polish(d, relax)
        perf = turbine.evaluate(d, detail=True)
        d["width_ratio"] = d["bucket_width_in"] / perf["jet_dia_in"]
        results.append((d, perf, record))
    p0, e0 = results[0][1]["peak_power_hp"], results[0][1]["energy_ft_lbf"]
    d, perf, record = max(results, key=lambda r: r[1]["peak_power_hp"] / p0 + r[1]["energy_ft_lbf"] / e0)
    record = dict(record, starts=starts, evaluations=sum(r[2]["evaluations"] for r in results))
    return d, perf, record


def main(source):
    d, perf, record = build(source.get("design", source))
    hw = params.HW
    # Feed bore: the next drill at or above feed_ratio throats. Nose: the next 1/16 in
    # that leaves 0.07 in of wall around it.
    feed = min(s for s in DRILLS + [0.2656, 0.2812] if s >= hw["feed_ratio"] * d["throat_dia"] - 1e-6)
    snout = math.ceil((feed + 0.14) * 16 - 1e-9) / 16
    out = {
        "design": d,
        # the same design with its brake left as set: what the robustness study holds fixed
        "design_frozen": dict(d, brake_constant_in_lbf_per_krpm=perf["brake_constant_in_lbf_per_krpm"]),
        "polish": record,
        "performance": perf,
        "rig": params.RIG, "coef": params.COEF, "hardware": hw,
        "notebook": {
            "pitch_radius": d["pitch_radius"], "bucket_count": d["bucket_count"],
            "bucket_width": d["bucket_width_in"], "exit_angle": d["exit_angle"],
            "web_thickness": d["web_thickness"],
            "throat_dia": d["throat_dia"], "exit_dia": d["exit_dia"],
            "feed_bore": feed, "snout_size": snout,
            "nozzle_bar": perf["nozzle_bar"], "nozzle_clamp_gap": hw["nozzle_clamp_gap"],
            "cup_depth_ratio": hw["cup_depth_ratio"], "cup_length_ratio": hw["cup_length_ratio"],
            "lip_thickness": hw["lip_thickness"], "bucket_back": hw["bucket_back"],
            "rim_thickness": hw["rim_thickness"], "hub_radius": hw["hub_radius"],
            "tip_clearance": hw["tip_clearance"], "wall": hw["wall"], "end_wall": hw["end_wall"],
        },
    }
    out["liner"] = liner.size(out)
    # What the free-run limit costs: the same rounding and polish without it.
    free_path = os.path.join(HERE, "..", "dakota", "no_runaway_limit.json")
    if "pareto" in source and os.path.exists(free_path):
        with open(free_path) as f:
            fd, fp, _ = build(json.load(f)["design"], relax=("g_runaway",))
        out["no_runaway_limit"] = {k: fp[k] for k in ("peak_power_hp", "energy_ft_lbf", "speed_rpm", "free_run_rpm", "burst_rpm",
                                                      "tip_radius", "free_run_stress_ratio")}
    return out


if __name__ == "__main__":
    src = {}
    if len(sys.argv) > 1:
        with open(sys.argv[1]) as f:
            src = json.load(f)
    result = main(src)
    path = os.path.join(HERE, "..", "ntop", "build", "design.json")
    with open(path, "w") as f:
        json.dump(result, f, indent=1)
    p, r = result["performance"], result["polish"]
    print("polish: %d moves, %d evaluations, from %.4f hp / %.0f ft lbf (worst limit %.3f)"
          % (r["moves"], r["evaluations"], r["start"]["peak_power_hp"], r["start"]["energy_ft_lbf"], r["start"]["worst_limit"]))
    print("design.json written: %.3f hp peak, %.0f ft lbf in %g s, %.0f rpm, %.1f SCFM, %s in bar"
          % (p["peak_power_hp"], p["energy_ft_lbf"], params.RIG["test_seconds"],
             p["speed_rpm"], p["flow_scfm"], p["nozzle_bar"]))
