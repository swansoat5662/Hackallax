"""Write the testing guide.

    python model/test_plan.py            what each step should read (ntop/build/test_plan.json)
    python docs/make_testing_guide.py    docs/testing_guide.html

The guide takes the motor from the printed parts to the scored run in stages, each with a
gate. Its numbers come from the same files as the report and the instructions (through
make_docs.py) and from the test plan, which runs the model on the supplies the stages use.
Every number in it is a prediction: nothing has been built or tested.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_docs as md      # noqa: E402
from drills import NUMBER_DRILLS, drill_name   # noqa: E402

ch = md.ch
V, P, DRIVE, LOAD, RIG, HW, CLAMP, GEN, DOC, MAT = md.V, md.P, md.DRIVE, md.LOAD, md.RIG, md.HW, md.CLAMP, md.GEN, md.DOC, md.MAT
T = json.load(open(os.path.join(md.ROOT, "ntop", "build", "test_plan.json")))
F = md.facts()
fmt = ch.fmt
B = T["bench"]
FULL, STEPS = T["full"], T["regulated"]
CASES = T["cases"]
HARD = set(md.HARD_LIMITS)
NAME = "Hackallax air motor · testing guide"
R_LOAD, R_WIND, V_BRUSH, KE = LOAD["ohm"], GEN["winding_ohm"], RIG["brush_drop_V"], GEN["kv_V_per_rpm"]
# wheel speed from the volts across the load, when the belt does not slip: rpm = SLOPE x volts + OFFSET
SLOPE = B["ratio"] * (R_LOAD + R_WIND) / (R_LOAD * KE)
OFFSET = B["ratio"] * V_BRUSH / KE
DRILL_RPM = 1500.0                                   # a cordless drill in its high gear
STRENGTH_LIMIT = 1.0 / HW["free_run_safety"]         # belt-off stress the design allows, as a share of print strength
HOT_C = 50                                           # PETG softens near 80 C: wait when a printed part by the shaft is hotter than this

CSS = """
.stagehead{display:grid;grid-template-columns:.5in 1fr;gap:.06in;align-items:baseline;margin:.12in 0 .02in;border-top:1px solid var(--g1);padding-top:.07in}
.stagehead .num{font-size:20pt;color:var(--blue9);font-weight:600;line-height:1}
.stagehead h3{margin:0;font-size:11.5pt}
.stagehead .sub{font-size:8.6pt;color:var(--g3)}
.gate{border-left:3px solid var(--blue5);background:var(--white);padding:.05in .1in;border-radius:0 3px 3px 0;margin:.05in 0 .02in}
.gate b:first-child{font:7.5pt 'IBM Plex Mono',ui-monospace,Consolas,monospace;letter-spacing:.06em;text-transform:uppercase;margin-right:6px}
table.data td.blank{min-width:.62in}
table.sheet td{height:.3in;border-right:1px solid var(--g1)} table.sheet th{border-right:1px solid var(--g1)}
table.sheet td:last-child,table.sheet th:last-child{border-right:0}
.box{display:inline-block;width:8px;height:8px;border:1px solid var(--g3);margin-right:6px;border-radius:1px}
ul.tick{list-style:none;padding-left:0} ul.tick li{padding-left:.17in;text-indent:-.17in}
.cols23{display:grid;grid-template-columns:2fr 3fr;gap:.22in}
"""


def table(head, rows, cls="data small", widths=None):
    cols = "<colgroup>%s</colgroup>" % "".join("<col style='width:%s'>" % w if w else "<col>" for w in widths) if widths else ""
    body = "".join("<tr>%s</tr>" % "".join("<td%s>%s</td>" % ((" class='n'" if i == 0 else ""), c) for i, c in enumerate(r)) for r in rows)
    return "<table class='%s'>%s<thead><tr>%s</tr></thead><tbody>%s</tbody></table>" % (cls, cols, "".join("<th>%s</th>" % h for h in head), body)


def stage(n, title, sub):
    return "<div class='stagehead'><div class='num'>%s</div><div><h3>%s</h3><div class='sub'>%s</div></div></div>" % (n, title, sub)


def gate(text):
    return "<div class='gate'><b>Gate</b>%s</div>" % text


def ticks(items):
    return "<ul class='tick'>%s</ul>" % "".join("<li><span class='box'></span>%s</li>" % i for i in items)


def three(row, key, digits=0):
    """Modelled, middle of the sample and 1 in 20 low, for one step of the ladder."""
    lo, mid, _ = row["band"][key]
    f = "%%.%df" % digits
    return ("<b>" + f + "</b> · " + f + " · " + f) % (row[key], mid, lo)


def next_drill_up(size):
    return min(d for d in NUMBER_DRILLS if d > size + 1e-6)


# ---------------------------------------------------------------------------- charts
def chart_volts():
    """Volts across the load through a full-tank run: the motor as modelled, a middling one and a weak one."""
    top = max(v for c in CASES.values() for _, _, v, _ in c["trace"]) * 1.18
    p = ch.Plot(360, 170, (0, RIG["test_seconds"]), (0, top), "Time from opening the air, s", "Volts across the load", right=64)
    p.axes()
    marks = (("as modelled", ch.BLUE, None), ("middle of the sample", ch.BLUE_DARK, "5 3"), ("weak (1 in 20)", ch.GREY, "2 3"))
    for name, colour, dash in marks:
        tr = CASES[name]["trace"]
        p.line([(t, v) for t, _, v, _ in tr], colour, 2, dash=dash)
        p.label(RIG["test_seconds"], tr[-1][2], "%.0f V" % tr[-1][2], dx=5, dy=3, size=9.5, weight="400")
    best = CASES["as modelled"]
    p.marker(best["peak_at_s"], best["volts_peak"], "%.0f V at %.0f s" % (best["volts_peak"], best["peak_at_s"]), dx=9, dy=-5)
    return p.svg()


def chart_speed():
    """Wheel speed through the same three runs."""
    top = max(r for c in CASES.values() for _, r, _, _ in c["trace"]) * 1.18
    p = ch.Plot(360, 170, (0, RIG["test_seconds"]), (0, top), "Time from opening the air, s", "Wheel speed, rpm", right=64, left=54)
    p.axes()
    for name, colour, dash in (("as modelled", ch.BLUE, None), ("middle of the sample", ch.BLUE_DARK, "5 3"), ("weak (1 in 20)", ch.GREY, "2 3")):
        tr = CASES[name]["trace"]
        p.line([(t, r) for t, r, _, _ in tr], colour, 2, dash=dash)
        p.label(RIG["test_seconds"], tr[-1][1], fmt(round(tr[-1][1], -2)), dx=5, dy=3, size=9.5, weight="400")
    best = CASES["as modelled"]
    p.marker(best["peak_at_s"], best["speed_rpm"], "%s rpm" % fmt(round(best["speed_rpm"], -2)), dx=9, dy=-5)
    return p.svg()


def legend():
    """One legend for the two charts, as a line of text with the three strokes drawn."""
    marks = (("as modelled", ch.BLUE, ""), ("the middle of the uncertainty sample", ch.BLUE_DARK, "5 3"), ("the weak motor, 1 in 20", ch.GREY, "2 3"))
    return "<p class='cap' style='margin-bottom:.04in'>" + " &nbsp; ".join(
        "<svg width='26' height='8' style='vertical-align:middle'><line x1='1' y1='4' x2='25' y2='4' stroke='%s' stroke-width='2'%s/></svg> %s"
        % (colour, " stroke-dasharray='%s'" % dash if dash else "", name) for name, colour, dash in marks) + "</p>"


def ohms(value):
    return ("%.2f" % value).rstrip("0").rstrip(".")


# ---------------------------------------------------------------------------- pages
def page_overview():
    rows = [
        ("0", "Parts on the bench", "Measure the prints, the nozzle and the belt", "none", "Every size as listed; the rotor solid and balanced"),
        ("1", "Assembled, no air", "Spin, gaps, belt, wiring, and the generator turned with a cordless drill", "none",
         "Spins free, the belt tracks, the meter reads the load, volts per rpm as predicted"),
        ("2", "First air, belt off", "Free-run speed with a tachometer", "regulator at %.0f psig" % md.FIRST,
         "A speed is read: it says what a lost belt would do on a full tank"),
        ("3", "Belt on, low pressure", "Two short runs into the load", "regulator at %.0f, then %.0f psig" % (STEPS[0]["supply"]["regulator_psig"], STEPS[1]["supply"]["regulator_psig"]),
         "Volts in the range given, no slip, nothing has moved"),
        ("4", "Stepping up", "Two 30 s runs", "regulator at %.0f, then %.0f psig" % (STEPS[2]["supply"]["regulator_psig"], STEPS[3]["supply"]["regulator_psig"]),
         "As stage 3, and the generator inside its ratings"),
        ("5", "Full-tank rehearsal", "The scored run, timed and filmed", "full tank, regulator open", "Both scores written down; the inspection after it is clean"),
        ("6", "Scored run", "The organisers' test", "theirs", "The same checks as the rehearsal, in the same order"),
    ]
    bring = ["laser tachometer and reflective tape (one piece on the front face of the drive pulley)", "multimeter: DC volts to 200 V, and ohms",
             "spring or luggage scale that reads 0.1 lbf", "kitchen scale that reads 1 g", "infrared thermometer",
             "cordless drill and a 3/16 in hex bit 2 in long or more", "the feeler gauges, calipers, steel rule and torque wrench of the assembly instructions",
             "a phone on a stand, to film the oscilloscope and the pressure gauge in one shot", "soapy water in a brush bottle, a paint marker, this guide's last page printed"]
    return """
<div class='eyebrow'>%(name)s · %(date)s</div>
<h1>Test it in stages,<br>each one a gate.</h1>
<p class='lede'>Seven stages take the motor from the printed parts to the scored run. They answer three questions in this order: is it safe to put a full tank
on it, which of the model's unknowns are real, and what belt tension and load to take into the scored run.
<b>Nothing has been built or tested: every number here is a model prediction.</b> The model's own case sits at the hopeful end of its range, so each
prediction is given three ways: as modelled, the middle of the uncertainty sample, and the 1 in 20 low case.</p>
<div class='warn'><b>Rules for every test with air.</b> No air without the organisers' say-so: their guide forbids operating compressed-air systems without
authorization. Guards on. Everyone out of the plane of the wheel and of the belt, with eye and ear protection. One person keeps a hand on the air valve and does
nothing else. <b>Never open the air with the belt off (stage 2 excepted), the load disconnected or a guard off.</b> The generator's terminals are live: about
%(volts).0f V in a full run and %(ovolt).0f V if the load comes open. Vent the line before pulling a tube out.</div>
<h2>The stages</h2>
%(stages)s
<div class='cols' style='margin-top:.1in'>
<div><h3>To bring for testing</h3><ul>%(bring)s</ul></div>
<div><h3>What the stages settle</h3>
<ul><li><b>Stage 2, bucket windage.</b> The one number that decides whether a lost belt on a full tank is survivable. The model assumes a coefficient of %(vent).3f;
published figures run from %(vlo).2f to %(vhi).2f.</li>
<li><b>Stages 3 and 4, the air path and the wheel.</b> How much of the tank's pressure reaches the nozzle (%(rec).0f%% modelled) and how well the buckets turn the jet.
These move the score most: over the sample the 30 s average runs from %(a5).0f to %(a95).0f W.</li>
<li><b>Stages 3 to 5, the belt.</b> Its friction on a printed face is assumed (%(mu).1f). Slip shows as a wheel that turns faster than the volts say.</li>
<li><b>Stage 5, the scores.</b> %(avg).0f W average and %(peak).0f W best second as modelled; %(a50).0f and %(p50).0f W in the middle of the sample.</li></ul></div></div>
""" % dict(name=NAME, date=md.DATE, volts=P["volts_peak"], ovolt=P["open_load_volts"],
           stages=table(("Stage", "", "What is done", "Air", "Gate: go on only when"), rows, widths=("5%", "17%", "30%", "20%", None)),
           bring="".join("<li>%s</li>" % b for b in bring), vent=F["vent"], vlo=md.params.UNCERTAIN["vent_coef"][0], vhi=md.params.UNCERTAIN["vent_coef"][1],
           rec=100 * P["pressure_recovery"], a5=F["a5"], a95=F["a95"], a50=F["a50"], p50=F["p50"], mu=DRIVE["friction"], avg=P["average_W"], peak=P["peak_W"])


def page_bench():
    throat, exit_dia = V["Throat Diameter"], V["Exit Diameter"]
    no_go = next_drill_up(throat)
    solid = md.grams("Rotor")
    ratio_text = "(D + %.4f) / (d + %.4f)" % (DRIVE["thickness_in"], DRIVE["thickness_in"])
    parts = [
        ("Rotor, weight", "%.0f g if it printed solid" % solid, "under %.0f g it has voids: reprint" % (0.94 * solid)),
        ("Rotor, over the bucket tips", "%.3f in, within 0.010" % (2 * V["Tip Radius"]), "%.2f in to the casing, %.2f in to the nozzle's nose" % (V["Tip Clearance"], V["Snout Clearance"])),
        ("Rotor, width at the rim", "%.3f in, within 0.010" % V["Rotor Width"], "%.2f in to the casing on each side" % V["Side Clearance"]),
        ("Shaft screw, across its flat", "%.3f in (%.3f at the least), the flat %.2f in long" % (md.ACROSS_FLAT, md.ACROSS_FLAT - 0.008, md.FLAT_LEN),
         "shallower, and rotor and pulley will not go on"),
        ("Rotor and drive pulley bores", "slide along the flatted screw by hand, no shake", "do not ream or drill: the flat in each bore drives"),
        ("Rotor, balance", "stops anywhere on two level rules", "scrape the backs of the low buckets"),
        ("Nozzle throat", "the shank of a %s drill (%.4f in) passes; a %s (%.4f in) does not" % (drill_name(throat), throat, drill_name(no_go), no_go),
         "the throat sets the air flow: 2% on its diameter is 4% on the air it passes"),
        ("Nozzle exit", "the shank of a %s drill (%.4f in) just enters" % (drill_name(exit_dia), exit_dia), ""),
        ("Nozzle bar", "%s in within 0.003, both ways" % md.frac(V["Nozzle Bar Size"]), "it is pressed into its slot and clamped by the cover"),
        ("Drive pulley, face d", "%.3f in, within 0.005" % md.PULLEYS[0], "between its flanges"),
        ("Generator pulley, face D", "%.3f in at the middle, within 0.015; %.3f in at the edges" % (md.PULLEYS[1], md.PULLEYS[1] - 2 * V["Pulley Crown Height"]),
         "the crown: %.3f in higher at the middle" % V["Pulley Crown Height"]),
        ("Ratio as made", "%s = %.2f as designed" % (ratio_text, DRIVE["ratio"]), "write the real one down: stage 1 uses it"),
        ("Both pulleys, between the flanges", "%.2f in: the belt drops in with %.2f in each side" % (V["Pulley Face Width"], V["Pulley Face Margin"]),
         "flanges %.2f in high, clean of strings" % V["Pulley Flange Height"]),
        ("Belt", "%s x %s in, %s in inside; cord or fabric inside" % (md.frac(DRIVE["width_in"]), md.frac(DRIVE["thickness_in"]), fmt(DRIVE["belt_inside_in"])),
         "it must not stretch when pulled by hand: a plain stretch belt cannot carry the power"),
        ("Generator pulley on its shaft", "slides on by hand with the key in; both screws bite", "5/8 in drill and the square file"),
        ("Liner", "a 1/16 in drill passes every hole, the hex key the middle one", "%d holes" % F["holes"]),
        ("Bought parts", "each passes its sheet of purchased_parts_drawings.pdf", "shielded bearings, SAE washers, lock nuts of full height"),
    ]
    coast = [B["rotor_inertia_lb_in2"] * 0.45359 * 6.4516e-4 * (200 * 0.10472) / (d * 0.112985) for d in B["bearing_drag_in_lbf"]]
    open_v = B["open_volts_per_wheel_rpm"] * DRILL_RPM
    load_v = max(open_v - V_BRUSH, 0.0) * R_LOAD / (R_LOAD + R_WIND)
    bench = [
        ("Nose gap", "feeler between the nozzle's nose and the bucket tips, at four buckets", "%.3f in passes at all four" % md.FEELER),
        ("Free spin, belt off", "flick the wheel to about 200 rpm and time it", "%.0f to %.0f s to stop, evenly, with no tick, and it stops anywhere" % (coast[2], coast[0])),
        ("End play", "push and pull the drive pulley along the shaft", "under %.2f in, and the wheel still turns free at both ends" % (V["Bearing End Float"] + 0.01)),
        ("Shaft nut", "hex nut to %.0f in lbf, again after 15 minutes; paint line" % CLAMP["nut_torque_in_lbf"], "the line is whole after every later test"),
        ("Rotor on the shaft", "hold the drive pulley, push a bucket round through the exhaust window", "it gives a degree or two and stops dead"),
        ("Housing bolts", "%.0f in lbf over the lock nuts' own drag, crosswise" % CLAMP["bolt_torque_in_lbf"], "the wheel still spins as it did"),
        ("Pulleys in line", "steel rule across the two front faces, above and below the shafts", "a 0.015 in feeler enters nowhere"),
        ("Belt tension", "pull the middle of one side with the scale until it moves 1/8 in", "%.1f lbf (%.0f lbf in each side)" % (md.DEFLECT_LBF, DRIVE["fitted_tension_lbf"])),
        ("Belt tracking", "turn the generator pulley 20 turns by hand, each way", "the belt stays on the crown and touches none of the four flanges"),
        ("Hold-down", "pull the top of the housing toward the generator, by hand", "neither skid lifts or slides (the belt pulls %.0f lbf at shaft height)" % DRIVE["shaft_load_lbf"]),
        ("Load", "ohms at the generator's leads, load connected, generator still", "%.2f ohm within 5%%, plus the armature's %.1f" % (R_LOAD, R_WIND)),
        ("Drill check, load off", "drill in forward on the shaft screw, through the liner; tachometer on the drive pulley's tape; meter on the leads",
         "%.4f V for each rpm of the wheel: %.1f V at %s rpm" % (B["open_volts_per_wheel_rpm"], open_v, fmt(DRILL_RPM))),
        ("Drill check, load on", "the same with the load connected", "about %.1f V at %s rpm, and the drill works harder" % (load_v, fmt(DRILL_RPM))),
    ]
    return """
<div class='eyebrow'>Stages 0 and 1 · no air</div>
%(s0)s
%(parts)s
%(g0)s
%(s1)s
%(bench)s
<p class='cap'><b>The drill check</b> proves the belt ratio, the wiring and the meter without any air. The hex key's hole in the middle of the liner takes a 3/16 in hex bit
into the head of the shaft screw. Run the drill forward (clockwise seen from behind it): that is the way the jet turns the wheel, the bottom of the wheel moving away from the
nozzle. Ease off the trigger so the drill's brake does not jerk the screw. Low volts for the speed mean the belt slips or the ratio is not as measured; no volts, an open lead.</p>
%(g1)s
""" % dict(
        s0=stage(0, "Parts on the bench", "Before assembly. Write each reading on the record sheet; a part outside its size is cheaper to reprint now than after stage 3."),
        parts=table(("Check", "Should be", "Why, or what to do"), parts, widths=("25%", "39%", None)),
        g0=gate("every row is met, or the difference is understood and written down."),
        s1=stage(1, "Assembled, no air", "After step 7 of the assembly instructions, with the belt on unless the row says off."),
        bench=table(("Check", "How", "Pass"), bench, widths=("17%", "43%", None)),
        g1=gate("the wheel spins free, the belt tracks clear of the flanges, the meter reads the load and the volts follow the speed."))


def page_first_air():
    windage = []
    for r in DOC["free_run_by_windage"]:
        first = md.free_run(md.FIRST, r["vent_coef"])[0]
        ratio = r["stress_ratio"]
        verdict = ("past its strength: the guard is what protects you" if ratio > 1.0 else
                   "past the design's limit, inside its strength" if ratio > STRENGTH_LIMIT + 1e-9 else "inside the design's limit")
        windage.append((fmt(round(first, -2)), "%.3f%s" % (r["vent_coef"], " (assumed)" if abs(r["vent_coef"] - F["vent"]) < 1e-9 else ""),
                        fmt(round(r["free_run_rpm"], -2)), "%.0f%%" % (100 * ratio), verdict, "%.0f and %.0f W" % (r["average_W"], r["peak_W"])))
    wrong = []
    for row in STEPS + [FULL]:
        lw = row["free_run_low_windage"]
        wrong.append((supply_name(row), "%s rpm, %.0f%%" % (fmt(round(row["free_run_rpm"], -2)), 100 * row["free_run_stress_ratio"]),
                      ("%s rpm, <b>%.0f%%</b>" if lw["stress_ratio"] > 1 else "%s rpm, %.0f%%") % (fmt(round(lw["rpm"], -2)), 100 * lw["stress_ratio"]),
                      "%s rpm, %.0f V" % (fmt(round(row["open_load_generator_rpm"], -1)), row["open_load_volts"])))
    safe_step = max((r["supply"]["regulator_psig"] for r in STEPS if r["free_run_low_windage"]["stress_ratio"] <= STRENGTH_LIMIT), default=0.0)
    rig = ["Who opens the air valve, and can one of you hold it through a run?",
           "Is there a regulator on the hose, may it be turned down, and where is its gauge? Stages 2 to 4 use it.",
           "Is there a gauge at the manifold? Film it in a run: the model has %.0f psig at the nozzle with %.0f psig in the tank, and the manifold reads between the two."
           % (P["nozzle_inlet_psig"], RIG["charge_psig"]),
           "How long is the hose and what couplers are on it? The model assumes %.0f ft and %d couplers." % (RIG["hose_length_ft"], RIG["coupler_count"]),
           "How long does the tank take to fill again? It decides how many runs there are.",
           "What may the generator turn at, at the most? %s rpm is assumed." % fmt(B["overspeed_rpm"]),
           "Who wires the load? Measure it yourselves from the generator's leads every time it changes.",
           "What are the motor and the generator fixed to: a bench that may be drilled, a plate, clamps?",
           "Where does the guard stand, and where do people stand?"]
    half = (len(rig) + 1) // 2
    return """
<div class='eyebrow'>Stage 2 · the first air</div>
<h2 style='border:0;margin-top:.12in'>At the rig, before any air: ask, and write the answers down</h2>
<div class='cols'>%(rig1)s%(rig2)s</div>
%(s2)s
<p>Belt off, load disconnected, guard on, regulator at %(first).0f psig (or the tank charged to %(first).0f psig if the hose has no regulator). Open the valve, read the
tachometer when the speed has settled, shut the valve and time the wheel to rest. Brush soapy water on the fitting and the tube's two ends while the air is on.</p>
%(windage)s
<p class='cap'>Read down the first column to the speed the tachometer showed. The rest of the row is what that says about a belt lost on a full tank, and what the scores
would then be (30 s average and best second, predicted). A low reading with a short run-down is drag, not windage: go back to the free spin of stage 1.</p>
%(g2)s
<h2>What a mistake would do at each later step (predicted)</h2>
%(wrong)s
<p class='cap'>Stress is over the print's strength; the design allows %(limit).0f%% with the belt off. Up to %(safe).0f psig a lost belt stays inside that even at the lowest windage,
so stage 3 does not wait on stage 2's answer; stage 4 and the full tank do. The assumed top speed of the generator is %(over)s rpm (1.5 times its rating).</p>
""" % dict(
        rig1=ticks(rig[:half]), rig2=ticks(rig[half:]),
        s2=stage(2, "First air, belt off", "The only run with nothing on the shaft. It measures the bucket windage, which no other test can."),
        first=md.FIRST,
        windage=table(("Unloaded at %.0f psig, rpm" % md.FIRST, "Windage coefficient", "Belt off, full tank, rpm", "Stress over strength", "Which means", "Scores, full tank"),
                      windage, widths=("15%", "15%", "13%", "11%", "28%", None)),
        g2=gate("a speed is written down and the row it falls in is read out to everyone at the bench. Whatever it says, the guard stays on."),
        wrong=table(("Air", "Belt off, windage as assumed", "Belt off, lowest windage", "Load open, belt on: the generator"), wrong, widths=("22%", "26%", "26%", None)),
        limit=100 * STRENGTH_LIMIT, safe=safe_step, over=fmt(B["overspeed_rpm"]))


def supply_name(row):
    return "regulator at %.0f psig" % row["supply"]["regulator_psig"] if row["supply"] else "full tank, %.0f psig" % RIG["charge_psig"]


def page_ladder():
    reads = [(supply_name(row), three(row, "volts_peak"), three(row, "peak_W"), three(row, "average_W"), fmt(round(row["speed_rpm"], -2)),
              "%.0f" % row["peak_at_s"], "%.0f" % row["tank_end_psig"]) for row in STEPS + [FULL]]
    part = "; ".join("%.0f psig gives %.0f V and %.0f W in the best second" % (r["supply"]["charge_psig"], r["volts_peak"], r["peak_W"]) for r in T["part_filled"])
    return """
<div class='eyebrow'>Stages 3 and 4 · belt on</div>
%(s34)s
<p>Belt on, load connected and checked from the generator's leads, guards on. Each run is the scored run in small: valve open quickly and fully, 30 s, valve shut. Film
the oscilloscope. The three figures in each cell are <b>as modelled</b> · the middle of the sample · the 1 in 20 low case.</p>
%(reads)s
<p class='cap'>Behind the regulator the hose is fed at the set pressure until the tank falls to it, so the power builds slowly and holds. No regulator on the hose? Charge the tank
part way instead: %(part)s (as modelled). At %(p0).0f psig a weak motor may not turn the generator at all: that alone is not a fault.</p>
<h3>After each run, before the next step</h3>
<div class='cols'>%(after1)s%(after2)s</div>
%(g4)s
<h2>What the oscilloscope and the tachometer should show on a full tank (predicted)</h2>
%(legend)s
<div class='cols'>
<div>%(volts)s<p class='cap'>Volts across the %(ohm)s ohm load. The score is this curve squared, over the resistance: the best second is at its top, the average is over all 30 s.</p></div>
<div>%(speed)s<p class='cap'>Wheel speed. With no slip it follows the volts: rpm = %(slope).0f x volts + %(offset).0f at this load.</p></div>
</div>
""" % dict(
        s34=stage("3·4", "Belt on, stepping up", "Stage 3 is the first two rows, stage 4 the next two. The last row is the full tank of stage 5."),
        reads=table(("Air", "Volts at the peak", "Best second, W", "30 s average, W", "Wheel rpm at the peak", "Peak at, s", "Tank at 30 s, psig"), reads,
                    widths=("19%", "16%", "17%", "17%", "12%", "8%", None)),
        part=part, p0=STEPS[0]["supply"]["regulator_psig"],
        after1=ticks(["Best second = (volts at the peak)&sup2; / %s. Is it between the low case and the modelled one?" % ohms(R_LOAD),
                      "Wheel rpm against %.0f x volts + %.0f. More than 3%% over: the belt slips (page 5)." % (round(SLOPE), round(OFFSET, -1)),
                      "Volts above <b>%.0f V</b>: the generator is past its rated %s rpm. Do not go up a step; go to page 5." % (B["volts_at_rated_speed"], fmt(B["rated_rpm"]))]),
        after2=ticks(["Paint line on the shaft's hex nut whole; hold-downs and both set screws tight.",
                      "Belt: %.1f lbf still moves it 1/8 in; it sits on the crown; no dust or glaze on its edges." % md.DEFLECT_LBF,
                      "Drive pulley, cover boss and belt under %d C on the thermometer. Hotter: wait, and find out why." % HOT_C]),
        g4=gate("at each step the volts are in range, the wheel's speed matches the volts, nothing has moved or run hot. Two steps in a row below the low case: stop and use page 5."),
        legend=legend(), volts=chart_volts(), speed=chart_speed(), ohm=ohms(R_LOAD), slope=round(SLOPE), offset=round(OFFSET, -1))


def page_reading():
    names = ("as modelled", "middle of the sample", "weak (1 in 20)")
    best = {n: (max(l["average_W"] for l in CASES[n]["loads"]), max(l["peak_W"] for l in CASES[n]["loads"])) for n in names}
    loads = []
    for i, l in enumerate(CASES[names[0]]["loads"]):
        cells = ["%s%s" % (ohms(l["ohm"]), " (the design's)" if abs(l["ohm"] - R_LOAD) < 1e-6 else ""), l["wiring"]]
        for n in names:
            q = CASES[n]["loads"][i]
            a = ("<b>%.0f</b>" if q["average_W"] >= best[n][0] - 0.5 else "%.0f") % q["average_W"]
            b = ("<b>%.0f</b>" if q["peak_W"] >= best[n][1] - 0.5 else "%.0f") % q["peak_W"]
            # a limit the load decides (the generator's speed or current) is flagged in its row; the lost-belt limit does
            # not depend on the load, so a motor past it is named once, under the table
            cells.append("%s · %s%s" % (a, b, " (past a limit)" if (HARD - {"g_runaway"}) & set(q["limits_broken"]) else ""))
        cells.append("%s rpm, %.0f V" % (fmt(round(l["generator_rpm_peak"], -1)), l["volts_peak"]))
        loads.append(cells)
    spread = [l for l in CASES[names[0]]["loads"] if l["average_W"] >= 0.98 * best[names[0]][0]]
    lost_belt = [n for n in names if any("g_runaway" in q["limits_broken"] for q in CASES[n]["loads"])]
    lost_belt_note = (" The '%s' motor has low windage: with its belt off it would pass the lost-belt limit, whatever the load."
                      % lost_belt[0].split(" (")[0].replace("middle of the sample", "middle")) if lost_belt else ""
    mu = {round(r["friction"], 1): r["fitted_tension_lbf"] for r in DRIVE["fitted_tension_by_friction"]}
    tight = 4 * mu[0.3] * 0.125 / md.SPAN
    says = [
        ("Stage 2 reads high", "The casing drags less than assumed. More power, and a lost belt is worse.", "Nothing to change. Read the row out; keep people out of the wheel's plane."),
        ("Stage 2 reads low, long run-down", "More windage than assumed. Less power, and a lost belt is milder.", "Nothing to change."),
        ("Stage 2 reads low, short run-down", "Drag: a rub, a tight bearing seat, the cover squeezing the bearings.", "Free spin of stage 1 again; loosen and re-seat the cover; look for a bright ring on the rotor."),
        ("Volts low at every step, speed matches the volts", "Less jet power reaches the buckets: the air path, the nozzle, or the buckets.",
         "Shorten the tube; check its bore is 0.17 in; pin-gauge the throat. Then accept it: the middle column is the likelier motor."),
        ("Volts low, wheel faster than the volts say", "The belt slips.", "Wipe belt and faces with alcohol. Tighten: up to %.1f lbf for the 1/8 in (%.0f lbf a side, friction 0.3)." % (tight, mu[0.3])),
        ("Volts start as predicted, then sag early", "The belt warms and slips, or the tank cools more than assumed.", "Tachometer through the run: slip shows as speed holding while volts fall."),
        ("No volts, wheel turning", "Load open, a lead off, or the belt off.", "Shut the air at once. This is the case the warnings are about."),
        ("Volts above %.0f V" % B["volts_at_rated_speed"], "The generator is past %s rpm; the motor is stronger than modelled." % fmt(B["rated_rpm"]),
         "Hold at this step. A lower resistance slows the generator (table below); ask the organisers for its top speed."),
        ("The peak comes later than predicted", "Slow valve, or more to spin up. The best second hardly changes; the average loses.", "Open the valve in one movement."),
    ]
    trouble = [
        ("The wheel will not start, or stalls", "Nozzle blocked, tube kinked, or the belt far too tight (the rotor cannot go on backwards: its flat stops it)"),
        ("A regular tick or scrape", "Bucket tips on the nozzle's nose (%.2f in gap) or on the back wall; a string in the casing" % V["Snout Clearance"]),
        ("Vibration that grows with speed", "Rotor out of balance, a bore printed loose, a bearing loose in its seat"),
        ("A squeal, or belt dust", "The belt slips: clean, tighten. Glazed edges: it rides a flange, so line the pulleys up again"),
        ("The belt walks to one side", "Shafts not parallel, or the pulleys' front faces not in one plane: steel rule above and below the shafts"),
        ("The paint line has moved", "The nut has backed off: the flat still drives, but the stack is loose. Tighten to %.0f in lbf; if it moves again, reprint the pulley"
         % CLAMP["nut_torque_in_lbf"]),
        ("A skid lifts or the motor creeps", "Hold-down screws or clamps: the belt pulls %.0f lbf at shaft height and lifts the far skid with %.0f lbf" % (DRIVE["shaft_load_lbf"], F["uplift"])),
        ("Air hisses at the fitting", "Tube not pushed home, or cut at an angle. Vent first, cut it square, push it in until it stops"),
        ("Drive pulley or cover boss over %d C" % HOT_C, "Bearing drag or belt slip. Let it cool; PETG softens near 80 C and the stack loosens"),
    ]
    return """
<div class='eyebrow'>Reading the results</div>
<h2 style='border:0;margin-top:.12in'>What a reading says, and what to do</h2>
%(says)s
<h2>The load resistor: not the thing to tune</h2>
%(loads)s
<p class='cap'>30 s average · best second, W, on a full tank, for three motors: as modelled, the middle of the uncertainty sample and the 1 in 20 low one. Bold is the best in its
column. From %(lo)s to %(hi)s ohm the average changes by less than 2%%, and the best value does not move when the motor is weaker, because the wheel's best speed follows the
jet and not the power. So keep %(ohm)s ohm. A lower resistance slows the generator and raises its current; a higher one does the opposite. The last column is the generator
at the peak, as modelled (rated %(rated)s rpm and %(cont).1f A).%(lostbelt)s</p>
<h2>When something is wrong</h2>
%(trouble)s
""" % dict(lostbelt=lost_belt_note, ohm=ohms(R_LOAD),
           says=table(("What you see", "What it says", "What to do"), says, widths=("24%", "36%", None)),
           loads=table(("Ohm", "Wiring", "As modelled", "Middle", "Weak", "Generator"), loads, widths=("13%", "35%", "13%", "12%", "12%", None)),
           lo=ohms(min(l["ohm"] for l in spread)), hi=ohms(max(l["ohm"] for l in spread)),
           rated=fmt(B["rated_rpm"]), cont=B["cont_A"],
           trouble=table(("What you see or hear", "Likely cause, and what to do"), trouble, widths=("27%", None)))


def page_run():
    before = ["Load: %s ohm (%s), measured from the generator's leads." % (ohms(R_LOAD), LOAD["wiring"]),
              "Belt: %.1f lbf moves the middle of one side 1/8 in; it sits on the crown, clear of the flanges." % md.DEFLECT_LBF,
              "Paint line on the shaft's hex nut whole. Four lock nuts, both set screws and both hold-downs tight.",
              "Tube pushed home at both ends and pulled; tied down near the motor.",
              "Guards on: round the plane of the wheel, and over the belt.",
              "Tank at full pressure, compressor off. Write the gauge down.",
              "Everyone out of the wheel's plane and the belt's. Eye and ear protection on.",
              "Phone filming the oscilloscope. Tachometer on the drive pulley's tape."]
    during = ["<b>Valve:</b> a crack first. Volts on the oscilloscope? Then fully open in one movement, and call the time.",
              "<b>Oscilloscope:</b> call the volts at the peak (about %.0f s in) and at 30 s." % P["peak_at_s"],
              "<b>Tachometer:</b> call the speed at the peak.",
              "<b>Anyone:</b> shout stop for no volts, a rising note with falling volts, a knock, or a smell. The valve shuts on any shout."]
    after = ["Valve shut. Wait for the wheel to stop. Vent the line.",
             "Tank gauge at the end (%.0f psig predicted)." % P["tank_end_psig"],
             "Thermometer on the drive pulley, the cover's boss, the belt and the resistors.",
             "Paint line, belt position, hold-down screws.",
             "Through the exhaust window: buckets and rim for cracks, rub marks or a bright ring.",
             "Work out both scores and fill in the sheet before touching anything else."]
    return """
<div class='eyebrow'>Stages 5 and 6 · the full tank</div>
%(s5)s
<div class='cols3'>
<div><h3>Before</h3>%(before)s</div>
<div><h3>During: one job each</h3>%(during)s
<p class='cap'>Three people at the least: valve, oscilloscope, tachometer. The run starts from rest and the 30 s count from the valve opening.</p></div>
<div><h3>After</h3>%(after)s</div>
</div>
<p><b>Predicted, as modelled:</b> the wheel reaches %(rpm)s rpm in %(tpk).0f s and falls to %(rpm1)s by 30 s; the oscilloscope shows %(volts).0f V at the peak and %(v30).0f V at 30 s;
the tank ends near %(pend).0f psig. That is <b>%(avg).0f W average and %(peak).0f W best second</b>; the middle of the sample is %(a50).0f and %(p50).0f W. The exhaust blows up
out of the top of the liner, and frost at the nozzle is normal (the jet is at %(jet).0f F).</p>
%(g5)s
<h3>Between runs</h3>
<p>The rotor and the drive pulley are printed and creep when warm. The flat on the shaft keeps them from slipping, but the nut's clamp relaxes: give them time. Let every printed part by the shaft fall below %(hot)d C. Check the belt's
tension each time: a belt that has run is looser. The scored run should not be the first full-tank run of a rotor, nor its tenth: one rehearsal, one inspection, then the run. Carry
the spare drive pulley and the spare key.</p>
%(s6)s
<p>The same three lists, in the same order, with the same people on the same jobs. Change nothing between the rehearsal and the scored run that the rehearsal did not ask for.
Tell the organisers the load you want (%(ohm)s ohm: %(wiring)s) and measure it from the generator's leads before the air goes on.</p>
<div class='cols23' style='margin-top:.14in'><div>%(picture)s</div>
<div><h3>Where to stand</h3><p>The picture looks at the front, nearly along the shafts. A rotor that bursts throws its pieces in the plane of the wheel: up, down and to both sides
of the housing, not along the shaft. A belt that breaks or comes off leaves in its own plane, the same one moved %(belty).1f in forward. So the valve, the oscilloscope and
the tachometer are worked from in front of the pulleys or from behind the liner, and the guard closes the sides and the top.</p>
<p class='cap'>The motor with its two pulleys (blue), the belt and the organisers' generator (dark grey) as they stand on the bench.</p></div></div>
""" % dict(ohm=ohms(R_LOAD), wiring=LOAD["wiring"], belty=V["Belt Plane Y"],
           picture=md.img("drive", "Motor, belt and generator", "mid", max_px=1000, ground="#F6F2EF"),
        s5=stage(5, "Full-tank rehearsal", "The scored run, done once for yourselves. It is the first time the generator is near its ratings and the rotor near its top speed."),
        before=ticks(before), during=ticks(during), after=ticks(after),
        rpm=fmt(round(P["speed_rpm"], -2)), tpk=P["peak_at_s"], rpm1=fmt(round(P["speed_end_rpm"], -2)), volts=P["volts_peak"],
        v30=CASES["as modelled"]["trace"][-1][2], pend=P["tank_end_psig"], avg=P["average_W"], peak=P["peak_W"], a50=F["a50"], p50=F["p50"], jet=P["jet_temp_F"],
        g5=gate("both scores are on the sheet, the wheel's speed matched the volts, and the inspection found nothing."), hot=HOT_C,
        s6=stage(6, "The scored run", "The organisers' test: 30 s from rest, power in the load from the oscilloscope, average and best second."))


def page_sheet():
    sizes = ["Rotor weight, g", "Rotor over the tips, in", "Rotor width, in", "Throat: go / no-go", "Drive pulley face d, in", "Generator pulley face D, in",
             "Ratio as made", "Belt inside length, in", "Load at the leads, ohm", "Free spin from 200 rpm, s", "Drill check: rpm and V", "Stage 2: rpm at %.0f psig" % md.FIRST]
    cells = "".join("<tr><td class='n' style='width:62%%'>%s</td><td></td></tr>" % s for s in sizes)
    half = (len(sizes) + 1) // 2
    left = "".join("<tr><td class='n' style='width:62%%'>%s</td><td></td></tr>" % s for s in sizes[:half])
    right = "".join("<tr><td class='n' style='width:62%%'>%s</td><td></td></tr>" % s for s in sizes[half:])
    del cells
    head = ("Run", "Air: regulator, tank psig start to end", "Load, ohm", "Belt, lbf for 1/8 in", "Volts at peak", "Peak at, s", "Volts at 30 s",
            "Best second, W", "30 s average, W", "Wheel rpm at peak", "%.0f x V + %.0f" % (round(SLOPE), round(OFFSET, -1)), "Hottest part, C", "Notes")
    runs = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % ("<b>%d</b>" % (i + 1) if j == 0 else "") for j in range(len(head))) for i in range(11))
    return """
<div class='eyebrow'>Record sheet · print this page</div>
<h2 style='border:0;margin-top:.12in'>Stages 0 to 2</h2>
<div class='cols'><table class='data sheet'><tbody>%(left)s</tbody></table><table class='data sheet'><tbody>%(right)s</tbody></table></div>
<h2>Runs with the belt on</h2>
<table class='data small sheet'><colgroup><col style='width:4%%'><col style='width:15%%'><col style='width:6%%'><col style='width:7%%'><col style='width:6%%'><col style='width:6%%'>
<col style='width:6%%'><col style='width:7%%'><col style='width:7%%'><col style='width:7%%'><col style='width:8%%'><col style='width:7%%'><col></colgroup>
<thead><tr>%(head)s</tr></thead><tbody>%(runs)s</tbody></table>
<p class='cap'>Best second = (volts at the peak)&sup2; / ohm, if the top of the curve is flat for a second; the organisers work both scores out from the whole trace.
For the average, read the volts every 5 s from the film, square each, take the mean and divide by the ohms. Slip is how far the wheel's speed is over the
%(formula)s column, as a share of it.</p>
<h2>Decisions taken</h2>
<table class='data sheet'><tbody>%(notes)s</tbody></table>
""" % dict(left=left, right=right, head="".join("<th>%s</th>" % h for h in head), runs=runs, formula=head[10],
           notes="".join("<tr><td class='n' style='width:28%%'>%s</td><td></td></tr>" % s for s in
                         ("Windage row read at stage 2", "Belt tension settled on, lbf", "Load taken to the scored run, ohm", "Anything reprinted or changed")))


def write():
    pages = [page_overview(), page_bench(), page_first_air(), page_ladder(), page_reading(), page_run(), page_sheet()]
    out = md.html("Hackallax air motor: testing guide", [md.page(body, i + 1, len(pages), NAME) for i, body in enumerate(pages)])
    out = out.replace("</style>", CSS + "</style>", 1)
    with open(os.path.join(HERE, "testing_guide.html"), "w", encoding="utf-8") as f:
        f.write(out)
    print("docs written: testing_guide.html, %d pages" % len(pages))


if __name__ == "__main__":
    write()
