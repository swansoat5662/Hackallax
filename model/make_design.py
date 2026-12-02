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
0.05 in of pulley diameter, one load-bank value) and keeps any step that raises the two scores
together without breaking a limit, until no step helps. The load is then swapped for the
arrangement with the fewest resistors that costs less than half a percent of either score.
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
import rotor_fe          # noqa: E402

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
        "exit_angle": (0.5, 1), "web_thickness": (0.01, 2), "big_pulley_dia": (0.05, 2)}
SMALL, BELT_T = params.DRIVE["small_pulley_dia"], params.DRIVE["belt_thickness_in"]
# Load-bank values that take four resistors or fewer: easy to ask for, quick to wire
LOADS = sorted(load.arrangements())
LOAD_TOLERANCE = 0.005      # a simpler load is taken if it costs less than this share of either score
SCORES = ("average_W", "peak_W")


def nearest(value, sizes):
    return min(sizes, key=lambda s: abs(s - value))


def worst(perf, relax=()):
    return max(v for k, v in perf.items() if k.startswith("g_") and k not in relax)


def with_ratio(d):
    """The speed ratio of a flat belt is that of the two pitch diameters, which are at the middle of the belt."""
    return dict(d, gear_ratio=(d["big_pulley_dia"] + BELT_T) / (SMALL + BELT_T))


def simplest_load(d, perf, relax=()):
    """Of the loads that keep both scores within LOAD_TOLERANCE of this design's, the one with the fewest
    resistors (then the better score). Every limit must still be met, and no resistor may carry more
    than 80% of its rating at the top of the run."""
    a0, p0 = perf["average_W"], perf["peak_W"]
    best = None
    for value, (text, used, net) in load.arrangements().items():
        if not 0.6 * d["load_ohm"] <= value <= 1.6 * d["load_ohm"]:
            continue
        t = dict(d, load_ohm=value)
        r = turbine.evaluate(t, detail=True)
        if worst(r, relax) > 1.0 or r["average_W"] < (1 - LOAD_TOLERANCE) * a0 or r["peak_W"] < (1 - LOAD_TOLERANCE) * p0:
            continue
        if load.worst_resistor_watts(value, r["amps_peak"]) > 0.8 * params.LOAD_BANK["watts_each"]:
            continue
        rank = (used, -(r["average_W"] / a0 + r["peak_W"] / p0))
        if best is None or rank < best[0]:
            best = (rank, t, r)
    return (best[1], best[2]) if best else (d, perf)


def polish(d, relax=(), hold_load=False):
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
                elif key == "big_pulley_dia":
                    n = with_ratio(n)
                    if not lo["gear_ratio"] - 1e-9 <= n["gear_ratio"] <= hi["gear_ratio"] + 1e-9:
                        continue
                elif not lo[key] - 1e-9 <= n[key] <= hi[key] + 1e-9:
                    continue
                yield n
        i_l = LOADS.index(t["load_ohm"])
        for step in () if hold_load else (1, -1, 4, -4, 16, -16):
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
    base["big_pulley_dia"] = round(round((base["gear_ratio"] * (SMALL + BELT_T) - BELT_T) / 0.05) * 0.05, 2)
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
        d, perf = simplest_load(d, turbine.evaluate(d, detail=True), relax)
        d, again = polish(d, relax, hold_load=True)            # the other sizes, once more, round the load now chosen
        record = dict(record, moves=record["moves"] + again["moves"], evaluations=record["evaluations"] + again["evaluations"])
        perf = turbine.evaluate(d, detail=True)
        d["width_ratio"] = d["bucket_width_in"] / perf["jet_dia_in"]
        results.append((d, perf, record))
    a0, p0 = results[0][1]["average_W"], results[0][1]["peak_W"]
    d, perf, record = max(results, key=lambda r: r[1]["average_W"] / a0 + r[1]["peak_W"] / p0)
    record = dict(record, starts=starts, evaluations=sum(r[2]["evaluations"] for r in results))
    return d, perf, record


def belt(d, perf, hw):
    """The flat belt drive: pulleys, belt length, the distance between the shafts, and how tight the belt has to
    be fitted. The generator stands beside the engine, both shafts pointing the same way, so the shafts must be
    at least a housing and half a generator apart. A flat belt carries its pull by friction: the tight side can
    be at most e^(friction x wrap) times the slack side, on the small pulley, where the wrap is least."""
    drive = params.DRIVE
    t = drive["belt_thickness_in"]
    d1, d2 = SMALL, d["big_pulley_dia"]
    p1, p2 = d1 + t, d2 + t                                                   # pitch diameters
    housing_r = perf["chamber_radius"] + hw["wall"]
    least = housing_r + drive["generator_body_radius"] + drive["side_gap"]

    def centre(length):
        """Centre distance for a pitch length (inches), from the exact belt-length relation."""
        lo, hi = (p2 - p1) / 2 + 1e-6, length
        for _ in range(60):
            c = 0.5 * (lo + hi)
            a = math.asin((p2 - p1) / (2 * c))
            got = 2 * c * math.cos(a) + math.pi * (p1 + p2) / 2 + a * (p2 - p1)
            lo, hi = (c, hi) if got < length else (lo, c)
        return 0.5 * (lo + hi)

    inside = next(x for x in drive["belt_lengths_in"] if centre(x + math.pi * t) >= least)
    c = centre(inside + math.pi * t)
    lean = math.asin((p2 - p1) / (2 * c))
    wrap = math.pi - 2 * lean                                                 # belt wrap on the small pulley
    speed = perf["speed_rpm"] * math.pi / 30 * p1 / 2 * 0.0254                # m/s
    pull = perf["brake_torque_in_lbf"] * turbine.IN_LBF / (p1 / 2 * 0.0254)   # tight side less slack side at the best second, N
    stall = perf["stall_torque_in_lbf"] * turbine.IN_LBF / (p1 / 2 * 0.0254)
    kg_m = drive["belt_density_lb_in3"] * turbine.LBM / turbine.IN ** 3 * drive["belt_width_in"] * t * turbine.IN ** 2
    fling = kg_m * speed ** 2                                                 # tension that only holds the belt on its circle, N
    k = math.exp(drive["belt_friction"] * wrap)
    grip = 2 * (k - 1) / (k + 1)                                              # most pull per unit of fitted tension
    fitted = fling + drive["belt_service_factor"] * pull / grip               # per side, standing still, N
    lbf = 4.4482216
    return {
        "small_dia": d1, "big_dia": d2, "ratio": p2 / p1, "width_in": drive["belt_width_in"], "thickness_in": t,
        "small_pitch_dia": p1, "big_pitch_dia": p2, "belt_inside_in": inside, "belt_length_in": inside + math.pi * t,
        "centre_distance": c, "least_centre_distance": least, "wrap_deg": math.degrees(wrap), "lean_deg": math.degrees(lean),
        "belt_speed_m_s": speed, "belt_pull_lbf": pull / lbf, "friction": drive["belt_friction"], "tension_ratio_at_slip": k,
        "fitted_tension_lbf": fitted / lbf, "tight_side_lbf": (fitted + pull / 2) / lbf, "slack_side_lbf": (fitted - pull / 2) / lbf,
        "fling_lbf": fling / lbf, "slip_pull_lbf": (fitted - fling) * grip / lbf, "stall_pull_lbf": stall / lbf,
        "slips_at_stall": stall > (fitted - fling) * grip,
        "belt_rating_lbf": drive["belt_working_lbf_per_in"] * drive["belt_width_in"],
        "shaft_load_lbf": 2 * fitted * math.cos(lean) / lbf,                  # the two sides add up to twice the fitted tension, running or not
        "fitted_tension_by_friction": [{"friction": mu, "fitted_tension_lbf": (fling + drive["belt_service_factor"] * pull
                                                                               * (math.exp(mu * wrap) + 1) / (2 * (math.exp(mu * wrap) - 1))) / lbf}
                                       for mu in (0.3, 0.4, 0.5, 0.6)],
    }


def main(source):
    optimum = None
    if params.HELD_DESIGN and "pareto" in source:
        # the study's own compromise point, rounded and polished, for comparison only
        od, op, _ = build(source["design"])
        optimum = {"design": od, **{k: op[k] for k in ("average_W", "peak_W", "speed_rpm", "tip_radius")},
                   "belt_inside_in": belt(od, op, params.HW)["belt_inside_in"]}
        d, perf, record = build(dict(params.HELD_DESIGN))
    else:
        d, perf, record = build(source.get("design", source))
    hw = params.HW
    gen = params.GENERATORS[params.DRIVE["generator"]]
    # Feed bore: the next drill at or above feed_ratio throats. Nose: the next 1/16 in
    # that leaves 0.07 in of wall around it.
    feed = min(s for s in DRILLS if s >= hw["feed_ratio"] * d["throat_dia"] - 1e-6)
    snout = math.ceil((feed + 2 * hw["snout_wall"]) * 16 - 1e-9) / 16
    # The model works the nose out from the throat; from here on the design carries the built size, so the
    # jet's stand-off in the model is the one in the notebook.
    d["snout_size_in"] = snout
    perf = turbine.evaluate(d, detail=True)
    if worst(perf) > 1.0 + 1e-9:
        raise SystemExit("the built nose (%.4f in) breaks a limit the polished design met: %.4f" % (snout, worst(perf)))
    # Nose length: the shortest, in steps of 0.05 in, that puts the nozzle's shoulder on housing wall
    # and the four bolts (whose spacing follows from the nozzle) clear of the chamber and of the liner's
    # core. The same three rules are checks in section 09 of the notebook; the sizes are section 00's.
    chamber_r, bolt_z = perf["chamber_radius"], d["pitch_radius"] - perf["nozzle_bar"] / 2
    liner_r = chamber_r + hw["wall"] - params.LINER["rim"]
    exit_x = turbine.nose_standoff(d, hw, perf["tip_radius"])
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
    face = drive["width_in"] + 2 * dp["face_margin"]
    # back flange, its cone, the face, and a front flange as long as the generator pulley's (a flange and its cone),
    # so that the front faces of the two pulleys are level
    pulley_body = 2 * dp["flange_thickness"] + 2 * dp["flange_height"] + face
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
        # what the Dakota study, run on this model, would have chosen, when the design is held from an earlier revision
        "study_optimum": optimum,
        "polish": record,
        "performance": perf,
        "rig": params.RIG, "coef": params.COEF, "hardware": hw,
        "generator": dict(gen, id=params.DRIVE["generator"]),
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
            "rim_thickness": perf["rim_thickness"], "hub_radius": hw["hub_radius"],
            "tip_clearance": hw["tip_clearance"], "wall": hw["wall"], "end_wall": hw["end_wall"],
            "drive_pulley_dia": drive["small_dia"], "generator_pulley_dia": drive["big_dia"],
            "belt_width": drive["width_in"], "belt_thickness": drive["thickness_in"],
            "belt_length": drive["belt_length_in"], "belt_inside_length": drive["belt_inside_in"],
            "centre_distance": drive["centre_distance"], "pulley_flange_height": dp["flange_height"], "crown_height": dp["crown_height"],
            "shoulder_length": shoulder, "hub_boss_height": hw["hub_boss"], "hub_boss_radius": hw["hub_boss_radius"], "clamp_gap": hw["clamp_gap"],
            "snout_clearance": hw["snout_clearance"], "web_min_ratio": hw["web_min_ratio"],
            "splitter_land": hw["splitter_edge"],
            "shaft_flat_depth": hw["shaft_flat_depth"], "shaft_flat_length": hw["shaft_flat_length"],
            "rotor_land_length": hw["rotor_land_length"], "flat_clearance": hw["flat_clearance"],
            "bore_clearance": hw["bore_clearance"], "land_setback": hw["land_setback"],
            "generator_shaft_dia": gen["shaft_dia"], "generator_shaft_length": gen["shaft_length"], "generator_key": gen["key"],
            "generator_key_length": gen["key_length"], "generator_shaft_height": gen["centre_height"],
            "generator_body_radius": dp["generator_body_radius"],
            "generator_frame_length": dp["generator_frame_length"],
            "generator_base_width": dp["generator_base_width"], "generator_base_length": dp["generator_base_length"],
            "generator_base_setback": dp["generator_base_setback"],
            **{k: dp[k] for k in ("generator_frame_dia", "generator_fan_cover_dia", "generator_fan_cover_length", "generator_pilot_dia",
                                  "generator_pilot_height", "generator_face_bolt_circle", "generator_base_thickness", "generator_foot_slot",
                                  "generator_foot_spacing", "generator_foot_setback", "generator_foot_pitches", "generator_box_top",
                                  "generator_box_setback")},
        },
    }
    out["liner"] = liner.size(out)
    # What the liner's back pressure costs: the same run with nothing in the exhaust's way.
    out["liner"]["back_pressure_cost"] = 1.0 - perf["average_W"] / turbine.evaluate(d, coef={"exhaust_k": 0.0})["average_W"]
    # The housing bolts clamp cover, body and liner: the shortest standard length that reaches through them,
    # two washers and the lock nut with two threads to spare.
    lin = params.LINER
    back = perf["rotor_width"] / 2 + hw["bearing_width"] + hw["end_wall"]
    grip = (perf["nozzle_bar"] / 2 + hw["nozzle_clamp_gap"] + hw["end_wall"] + back + lin["duct_gap"] + lin["facesheet"]
            + out["liner"]["unit_cell"] + lin["backplate"] + 2 * hw["bolt_washer"])
    out["notebook"]["bolt_length"] = min(length for length in hw["bolt_lengths"] if length >= grip + hw["bolt_nut"] + 0.10 - 1e-9)
    out["notebook"]["bolt_grip"] = grip
    # The clamp: force from the nut's torque, the stress it puts on the printed faces inside the bearings' inner
    # rings, and the torque friction could carry by its two ways round the stack. It no longer has to: see below.
    force = hw["nut_torque_in_lbf"] / (hw["nut_factor"] * 0.3125)
    face = math.pi * (hw["hub_boss_radius"] ** 2 - (hw["shaft_dia"] / 2) ** 2)
    arm = 0.5 * (hw["hub_boss_radius"] + hw["shaft_dia"] / 2)
    carried = sum(hw["clamp_friction"]) * force * arm
    out["clamp"] = {"nut_torque_in_lbf": hw["nut_torque_in_lbf"], "force_lbf": force, "face_area_in2": face, "face_stress_psi": force / face,
                    "face_stress_over_strength": force / face / hw["strength_psi"], "friction_capacity_in_lbf": carried,
                    "running_torque_in_lbf": perf["brake_torque_in_lbf"], "stall_torque_in_lbf": perf["stall_torque_in_lbf"],
                    "margin_running": carried / perf["brake_torque_in_lbf"],
                    "force_to_hold_running_lbf": perf["brake_torque_in_lbf"] / (sum(hw["clamp_friction"]) * arm),
                    "bolt_torque_in_lbf": hw["bolt_torque_in_lbf"]}
    # What cannot slip: the flat on the shaft screw against the land printed in the rotor's bore and in the drive
    # pulley's. A land turns on the flat about its middle, so it bears on half its width with a pressure that
    # rises to the edge: it starts to give when that reaches the plastic's strength, and it lets go only if the
    # whole land shears off. The most the joints can see is the wheel's torque at a standstill on a full tank;
    # the belt slips before that.
    shaft_r = 0.5 * 0.372                                          # the shoulder as it measures
    to_flat = shaft_r - hw["shaft_flat_depth"]
    half_w = math.sqrt(shaft_r ** 2 - to_flat ** 2)

    def land(length):
        return {"length_in": length,
                "starts_to_yield_in_lbf": hw["strength_psi"] * half_w ** 2 * length / 3,
                "shears_off_in_lbf": 0.55 * hw["strength_psi"] * 2 * half_w * length * 0.5 * (shaft_r + to_flat)}

    slip_torque = drive["slip_pull_lbf"] * drive["small_pitch_dia"] / 2
    rotor_land = land(hw["rotor_land_length"] + hw["hub_boss"])
    pulley_land = land(drive["pulley_length"] - hw["land_setback"])
    out["shaft_drive"] = {"flat_depth_in": hw["shaft_flat_depth"], "across_flat_in": 2 * shaft_r - hw["shaft_flat_depth"],
                          "flat_width_in": 2 * half_w, "flat_length_in": hw["shaft_flat_length"],
                          "rotor": rotor_land, "pulley": pulley_land,
                          "running_torque_in_lbf": perf["brake_torque_in_lbf"], "stall_torque_in_lbf": perf["stall_torque_in_lbf"],
                          "belt_slip_torque_in_lbf": slip_torque,
                          "margin_yield_on_stall": rotor_land["starts_to_yield_in_lbf"] / perf["stall_torque_in_lbf"],
                          "margin_shear_on_stall": rotor_land["shears_off_in_lbf"] / perf["stall_torque_in_lbf"],
                          "clamp_friction_in_lbf": carried}
    # The rotor under spin, by finite elements: what the flat-disc formulas of the sizing model cannot see.
    out["rotor_fe"] = rotor_fe.check(out)
    # What the free-run limit costs: the same rounding and polish without it.
    free_path = os.path.join(HERE, "..", "dakota", "no_runaway_limit.json")
    if "pareto" in source and os.path.exists(free_path):
        with open(free_path) as f:
            fd, fp, _ = build(json.load(f)["design"], relax=("g_runaway",))
        out["no_runaway_limit"] = {k: fp[k] for k in ("average_W", "peak_W", "peak_power_hp", "speed_rpm", "free_run_rpm", "burst_rpm",
                                                      "tip_radius", "free_run_stress_ratio")}
    # The same motor on what the organisers have left open: the tank at its rating, two and three tanks (on one
    # hose, or a hose each), and behind a regulator. Each row carries the limits, so a case that breaks one shows.
    rating = params.RIG["tank_rating_psig"]
    cases = {"one tank at %.0f psig" % params.RIG["charge_psig"]: {},
             "one tank at %.0f psig, its rating" % rating: {"charge_psig": rating},
             "two tanks on one hose": {"tank_count": 2}, "two tanks, a hose each": {"tank_count": 2, "hose_count": 2},
             "three tanks on one hose": {"tank_count": 3},
             "regulated to 125 psig": {"regulator_psig": 125.0}, "regulated to 90 psig": {"regulator_psig": 90.0}}
    out["what_if"] = {}
    for name, rig in cases.items():
        r = turbine.evaluate(d, rig=rig, detail=True)
        row = {k: r[k] for k in ("average_W", "peak_W", "speed_rpm", "speed_end_rpm", "tank_end_psig", "free_run_rpm", "g_runaway",
                                 "free_run_stress_ratio", "generator_rpm_peak", "volts_peak", "amps_peak", "open_load_generator_rpm",
                                 "open_load_volts", "g_gen_open")}
        row["worst_resistor_W"] = load.worst_resistor_watts(d["load_ohm"], r["amps_peak"])
        row["limits_broken"] = sorted(k for k, v in r.items() if k.startswith("g_") and v > 1.0 + 1e-9)
        out["what_if"][name] = row
    # The lost-belt case against the one coefficient that decides it: bucket windage, from a shielded wheel to an open one.
    out["free_run_by_windage"] = []
    for vent in (params.UNCERTAIN["vent_coef"][0], 0.02, 0.03, params.COEF["vent_coef"], 0.07, params.UNCERTAIN["vent_coef"][1]):
        r = turbine.evaluate(d, coef={"vent_coef": vent})
        out["free_run_by_windage"].append({"vent_coef": vent, "free_run_rpm": r["free_run_rpm"], "stress_ratio": r["free_run_stress_ratio"],
                                           "average_W": r["average_W"], "peak_W": r["peak_W"]})
    return out


if __name__ == "__main__":
    src = {}
    if len(sys.argv) > 1:
        with open(sys.argv[1]) as f:
            src = json.load(f)
    result = main(src)
    fe = result["rotor_fe"]
    worst_case = fe["cases"]["belt off"]
    print("rotor, finite elements, belt off at %.0f rpm: tips move %.3f in along the shaft (%.3f in beside them), rim grows %.3f in, "
          "peak stress %.2f of strength (model %.2f): %s"
          % (worst_case["rpm"], abs(worst_case["tip_shift_in"]), fe["side_clearance"], worst_case["growth_dish_edge_in"],
             worst_case["stress_over_strength"], worst_case["model_stress_over_strength"], "ok" if fe["ok"] else "FAILS %s" % fe["checks"]))
    path = os.path.join(HERE, "..", "ntop", "build", "design.json")
    with open(path, "w") as f:
        json.dump(result, f, indent=1)
    p, r, b = result["performance"], result["polish"], result["drive"]
    print("polish: %d moves, %d evaluations, from %.0f W average / %.0f W best second (worst limit %.3f)"
          % (r["moves"], r["evaluations"], r["start"]["average_W"], r["start"]["peak_W"], r["start"]["worst_limit"]))
    print("design.json written: %.0f W average, %.0f W best second into %.3g ohm; engine %.0f rpm, generator %.0f rpm, %.1f A; pulleys %.2f and %.2f in, "
          "flat belt %.1f in inside, fitted at %.0f lbf a side (shaft load %.0f lbf), shafts %.2f in apart; %s in bar"
          % (p["average_W"], p["peak_W"], result["load"]["ohm"], p["speed_rpm"], p["generator_rpm_peak"], p["amps_peak"],
             b["small_dia"], b["big_dia"], b["belt_inside_in"], b["fitted_tension_lbf"], b["shaft_load_lbf"], b["centre_distance"], p["nozzle_bar"]))
