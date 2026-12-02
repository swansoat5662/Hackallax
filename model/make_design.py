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
point it steps one variable at a time on the grid (0.01 in, one bucket, one drill size,
one pulley tooth, one load-bank value) and keeps any step that raises the two scores
together without breaking a limit, until no step helps.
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
import load              # noqa: E402

# Standard drill sizes (in) the machined throat and exit are rounded to.
DRILLS = [0.0781, 0.0810, 0.0820, 0.0860, 0.0890, 0.0935, 0.0960, 0.0980, 0.0995, 0.1015,
          0.1040, 0.1065, 0.1094, 0.1100, 0.1110, 0.1130, 0.1160, 0.1200, 0.1250, 0.1285,
          0.1360, 0.1405, 0.1406, 0.1440, 0.1470, 0.1495, 0.1520, 0.1540, 0.1562, 0.1570,
          0.1590, 0.1610, 0.1660, 0.1695, 0.1719, 0.1730, 0.1770, 0.1800, 0.1820, 0.1850,
          0.1875, 0.1890, 0.1910, 0.1935, 0.1960, 0.1990, 0.2010, 0.2031, 0.2040, 0.2055,
          0.2090, 0.2130, 0.2188, 0.2210, 0.2280, 0.2340, 0.2344, 0.2380, 0.2420, 0.2460, 0.2500,
          0.2570, 0.2610, 0.2656, 0.2660, 0.2720, 0.2770, 0.2812, 0.2900, 0.2950, 0.2969, 0.3020, 0.3125]
# Grid the other variables are made on: (step, decimals)
GRID = {"pitch_radius": (0.01, 2), "bucket_count": (1, 0), "bucket_width_in": (0.01, 2),
        "exit_angle": (0.5, 1), "web_thickness": (0.01, 2), "big_pulley_teeth": (1, 0)}
SMALL = params.DRIVE["small_pulley_teeth"]
# Load-bank values that take six resistors or fewer: easy to ask for, quick to wire
LOADS = [ohms for ohms, (text, used, combo) in load.arrangements().items() if used <= 6]
SCORES = ("average_W", "peak_W")


def nearest(value, sizes):
    return min(sizes, key=lambda s: abs(s - value))


def worst(perf, relax=()):
    return max(v for k, v in perf.items() if k.startswith("g_") and k not in relax)


def with_ratio(d):
    return dict(d, gear_ratio=d["big_pulley_teeth"] / SMALL)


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
                elif key == "big_pulley_teeth":
                    n = with_ratio(n)
                    if not lo["gear_ratio"] - 1e-9 <= n["gear_ratio"] <= hi["gear_ratio"] + 1e-9:
                        continue
                elif not lo[key] - 1e-9 <= n[key] <= hi[key] + 1e-9:
                    continue
                yield n
        i_l = LOADS.index(t["load_ohm"])
        for step in (1, -1, 3, -3):
            if 0 <= i_l + step < len(LOADS) and lo["load_ohm"] <= LOADS[i_l + step] <= hi["load_ohm"]:
                yield dict(t, load_ohm=LOADS[i_l + step])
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
    start = {"average_W": perf["average_W"], "peak_W": perf["peak_W"], "worst_limit": worst(perf, relax)}
    moves = 0
    for _ in range(400):                      # first make it meet every limit ...
        if worst(perf, relax) <= 1.0:
            break
        d, perf = min(((n, run(n)) for n in neighbours(d)), key=lambda c: worst(c[1], relax))
        moves += 1
    else:
        raise SystemExit("no design near the optimum meets every limit after rounding")
    a0, p0 = perf["average_W"], perf["peak_W"]
    score = lambda r: r["average_W"] / a0 + r["peak_W"] / p0     # noqa: E731
    for _ in range(400):                      # ... then climb while a step raises the two scores together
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
    for key in ("pitch_radius", "web_thickness", "exit_angle"):
        step, places = GRID[key]
        base[key] = round(round(base[key] / step) * step, places)
    base["big_pulley_teeth"] = int(round(base["gear_ratio"] * SMALL))
    base = with_ratio(base)
    base["load_ohm"] = nearest(base["load_ohm"], LOADS)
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
    a0, p0 = results[0][1]["average_W"], results[0][1]["peak_W"]
    d, perf, record = max(results, key=lambda r: r[1]["average_W"] / a0 + r[1]["peak_W"] / p0)
    record = dict(record, starts=starts, evaluations=sum(r[2]["evaluations"] for r in results))
    return d, perf, record


def belt(d, perf, hw):
    """The timing belt drive: pulleys, belt length and the distance between the shafts.
    The generator stands beside the engine, both shafts pointing the same way, so the
    shafts must be at least a housing and half a generator apart."""
    drive = params.DRIVE
    pitch = drive["belt_pitch_mm"] / 25.4
    n1, n2 = SMALL, d["big_pulley_teeth"]
    d1, d2 = n1 * pitch / math.pi, n2 * pitch / math.pi
    housing_r = perf["chamber_radius"] + hw["wall"]
    least = housing_r + drive["generator_body_radius"] + drive["side_gap"]
    lengths_mm = drive["belt_lengths_mm"]

    def centre(length):
        """Centre distance for a belt length (inches), from the exact belt-length relation."""
        lo, hi = (d2 - d1) / 2 + 1e-6, length
        for _ in range(60):
            c = 0.5 * (lo + hi)
            a = math.asin((d2 - d1) / (2 * c))
            got = 2 * c * math.cos(a) + math.pi * (d1 + d2) / 2 + a * (d2 - d1)
            lo, hi = (c, hi) if got < length else (lo, c)
        return 0.5 * (lo + hi)

    length_mm = next(mm for mm in lengths_mm if centre(mm / 25.4) >= least)
    c = centre(length_mm / 25.4)
    wrap = math.pi - 2 * math.asin((d2 - d1) / (2 * c))                       # belt wrap on the small pulley
    speed = perf["speed_rpm"] * math.pi / 30 * d1 / 2 * 0.0254                # m/s
    torque = perf["brake_torque_in_lbf"] * turbine.IN_LBF                    # N m at the engine's shaft, best second
    pull = torque / (d1 / 2 * 0.0254)                                         # working tension, N
    return {
        "small_teeth": n1, "big_teeth": n2, "ratio": n2 / n1, "pitch_mm": drive["belt_pitch_mm"], "width_mm": drive["belt_width_mm"],
        "small_pitch_dia": d1, "big_pitch_dia": d2, "belt_length_mm": length_mm, "belt_teeth": int(round(length_mm / drive["belt_pitch_mm"])),
        "centre_distance": c, "least_centre_distance": least, "wrap_deg": math.degrees(wrap),
        "teeth_in_mesh": n1 * wrap / (2 * math.pi), "belt_speed_m_s": speed, "belt_pull_lbf": pull / 4.4482216,
        "shaft_load_lbf": 1.5 * pull / 4.4482216,                             # working pull plus the slack side's share
    }


def main(source):
    d, perf, record = build(source.get("design", source))
    hw = params.HW
    gen = params.GENERATORS[params.DRIVE["generator"]]
    # Feed bore: the next drill at or above feed_ratio throats. Nose: the next 1/16 in
    # that leaves 0.07 in of wall around it.
    feed = min(s for s in DRILLS if s >= hw["feed_ratio"] * d["throat_dia"] - 1e-6)
    snout = math.ceil((feed + 0.14) * 16 - 1e-9) / 16
    # Nose length: the shortest, in steps of 0.05 in, that puts the nozzle's shoulder on housing wall
    # and the four bolts (whose spacing follows from the nozzle) clear of the chamber and of the liner's
    # core. The same three rules are checks in section 09 of the notebook; the sizes are section 00's.
    chamber_r, bolt_z = perf["chamber_radius"], d["pitch_radius"] - perf["nozzle_bar"] / 2
    liner_r = chamber_r + hw["wall"] - params.LINER["rim"]
    exit_x = math.sqrt((perf["tip_radius"] + 0.04) ** 2 - (d["pitch_radius"] - snout / 2) ** 2)
    nose = 0.45
    while True:
        shoulder_x = exit_x + nose
        circle = math.hypot(shoulder_x + (1.30 - 0.70) / 2, bolt_z)
        if (shoulder_x >= math.sqrt(chamber_r ** 2 - bolt_z ** 2) + 0.09 and circle >= chamber_r + 0.1405 + 0.115
                and circle - 0.1405 >= liner_r + 0.065) or nose > 0.70:
            break
        nose = round(nose + 0.05, 2)
    drive = belt(d, perf, hw)
    # The shaft: the shortest standard shoulder screw that carries bearing, rotor, bearing and the
    # drive pulley, whose neck must reach through the cover with a running gap to spare.
    dp = params.DRIVE
    face = drive["width_mm"] / 25.4 + 2 * dp["face_margin"]
    pulley_body = 2 * dp["flange_thickness"] + dp["flange_height"] + face
    neck_least = hw["bearing_end_float"] + hw["end_wall"] + dp["running_gap"]
    stack = 2 * hw["bearing_width"] + perf["rotor_width"] + hw["hub_boss"] + pulley_body - hw["clamp_gap"]
    shoulder = min(length for length in hw["shoulder_lengths"] if length >= stack + neck_least - 1e-9)
    drive.update({"shoulder_length": shoulder, "pulley_neck": shoulder - stack, "pulley_length": shoulder - stack + pulley_body,
                  "pulley_face": face, "overhang": shoulder - stack + dp["flange_thickness"] + dp["flange_height"] + face / 2})
    text, used, combo = load.arrangements()[round(d["load_ohm"], 4)]
    out = {
        "design": d,
        # the same design, held as built: what the robustness study keeps fixed
        "design_frozen": dict(d),
        "polish": record,
        "performance": perf,
        "rig": params.RIG, "coef": params.COEF, "hardware": hw,
        "generator": dict(gen, key=params.DRIVE["generator"]),
        "drive": drive,
        "load": {"ohm": d["load_ohm"], "wiring": text, "resistors": used,
                 "worst_resistor_W": load.worst_resistor_watts(d["load_ohm"], perf["amps_peak"]),
                 "rating_W": params.LOAD_BANK["watts_each"]},
        "notebook": {
            "pitch_radius": d["pitch_radius"], "bucket_count": d["bucket_count"],
            "bucket_width": d["bucket_width_in"], "exit_angle": d["exit_angle"],
            "web_thickness": d["web_thickness"],
            "throat_dia": d["throat_dia"], "exit_dia": d["exit_dia"],
            "feed_bore": feed, "snout_size": snout, "snout_length": nose,
            "nozzle_bar": perf["nozzle_bar"], "nozzle_clamp_gap": hw["nozzle_clamp_gap"],
            "cup_depth_ratio": hw["cup_depth_ratio"], "cup_length_ratio": hw["cup_length_ratio"],
            "lip_thickness": hw["lip_thickness"], "bucket_back": hw["bucket_back"],
            "rim_thickness": hw["rim_thickness"], "hub_radius": hw["hub_radius"],
            "tip_clearance": hw["tip_clearance"], "wall": hw["wall"], "end_wall": hw["end_wall"],
            "small_pulley_teeth": drive["small_teeth"], "big_pulley_teeth": drive["big_teeth"],
            "belt_pitch": drive["pitch_mm"] / 25.4, "belt_width": drive["width_mm"] / 25.4,
            "belt_length": drive["belt_length_mm"] / 25.4, "belt_teeth": drive["belt_teeth"],
            "centre_distance": drive["centre_distance"], "pulley_flange_height": dp["flange_height"],
            "shoulder_length": shoulder, "hub_boss_height": hw["hub_boss"],
            "generator_shaft_dia": gen["shaft_dia"], "generator_shaft_length": gen["shaft_length"], "generator_key": gen["key"],
            "generator_key_length": gen["key_length"], "generator_shaft_height": gen["centre_height"],
            "generator_body_radius": dp["generator_body_radius"],
        },
    }
    out["liner"] = liner.size(out)
    # What the free-run limit costs: the same rounding and polish without it.
    free_path = os.path.join(HERE, "..", "dakota", "no_runaway_limit.json")
    if "pareto" in source and os.path.exists(free_path):
        with open(free_path) as f:
            fd, fp, _ = build(json.load(f)["design"], relax=("g_runaway",))
        out["no_runaway_limit"] = {k: fp[k] for k in ("average_W", "peak_W", "peak_power_hp", "speed_rpm", "free_run_rpm", "burst_rpm",
                                                      "tip_radius", "free_run_stress_ratio")}
    # The same motor on two and three tanks, and behind a regulator: what the organisers' open choices do to it.
    cases = {"one tank": {}, "two tanks": {"tank_count": 2}, "three tanks": {"tank_count": 3},
             "regulated to 125 psig": {"regulator_psig": 125.0}, "regulated to 90 psig": {"regulator_psig": 90.0}}
    out["what_if"] = {}
    for name, rig in cases.items():
        r = turbine.evaluate(d, rig=rig, detail=True)
        out["what_if"][name] = {k: r[k] for k in ("average_W", "peak_W", "speed_rpm", "speed_end_rpm", "tank_end_psig", "free_run_rpm", "g_runaway")}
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
    p, r, b = result["performance"], result["polish"], result["drive"]
    print("polish: %d moves, %d evaluations, from %.0f W average / %.0f W best second (worst limit %.3f)"
          % (r["moves"], r["evaluations"], r["start"]["average_W"], r["start"]["peak_W"], r["start"]["worst_limit"]))
    print("design.json written: %.0f W average, %.0f W best second into %.3g ohm; engine %.0f rpm, generator %.0f rpm, %.1f A; %d:%d teeth, %d mm belt, shafts %.2f in apart; %s in bar"
          % (p["average_W"], p["peak_W"], result["load"]["ohm"], p["speed_rpm"], p["generator_rpm_peak"], p["amps_peak"],
             b["big_teeth"], b["small_teeth"], b["belt_length_mm"], b["centre_distance"], p["nozzle_bar"]))
