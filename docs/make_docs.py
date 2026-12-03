"""Write the bill of materials, the assembly instructions and the report.

    python docs/make_docs.py

Reads ntop/build/design.json (design and predicted performance), ntop/build/
notebook_values.json (dimensions read back from nTop), ntop/build/material.json (printed
volume of each part, measured in nTop), ntop/build/audit.json and liner_check.json (the
interference, clearance and liner-hole checks) and the Dakota tables in dakota/. The rotor's
finite element check and what the flat on the shaft carries are in design.json (model/make_design.py).
Pictures come from docs/img (ntop/build/render.py). Outputs, all in docs/:
BOM.csv, BOM.md, assembly_instructions.html, report.html.
"""
import base64
import csv
import io
import json
import math
import os
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "dakota"))
sys.path.insert(0, os.path.join(ROOT, "model"))
import charts as ch          # noqa: E402
from drills import drill_name   # noqa: E402
import params                # noqa: E402
import turbine               # noqa: E402
from run_study import read_table, feasible   # noqa: E402

DOC = json.load(open(os.path.join(ROOT, "ntop", "build", "design.json")))
NB = json.load(open(os.path.join(ROOT, "ntop", "build", "notebook_values.json")))
V, P, D, LN = NB["values"], DOC["performance"], DOC["design"], DOC["liner"]
DRIVE, LOAD, GEN, WHATIF = DOC["drive"], DOC["load"], DOC["generator"], DOC["what_if"]
CHOSEN = json.load(open(os.path.join(ROOT, "dakota", "chosen_design.json")))
FREE = DOC["no_runaway_limit"]            # the same rounding and polish, without the lost-belt limit
FE, CLAMP, SD = DOC["rotor_fe"], DOC["clamp"], DOC["shaft_drive"]
STUDY = DOC.get("study_optimum")           # the Dakota study's own point, when the design is held from an earlier revision
VERIFY = json.load(open(os.path.join(ROOT, "ntop", "build", "verify.json")))
AUDIT = json.load(open(os.path.join(ROOT, "ntop", "build", "audit.json")))
LINER_CHECK = json.load(open(os.path.join(ROOT, "ntop", "build", "liner_check.json")))
LHS = read_table(os.path.join(ROOT, "dakota", "lhs.dat"))
MOGA = read_table(os.path.join(ROOT, "dakota", "moga.dat"))
ROBUST = read_table(os.path.join(ROOT, "dakota", "robust.dat"))
RIG, HW = params.RIG, params.HW
MAT = json.load(open(os.path.join(ROOT, "ntop", "build", "material.json")))
DATE = "2 December 2026"
SPECS_DATE = "1 December 2026"

Ro, back, hc, ground = V["Housing Outer Radius"], V["Back Face Offset"], V["Chamber Half Width"], V["Ground Z"]
tip, width = V["Tip Radius"], V["Rotor Width"]
boss = V["Hub Boss Height"]
nozzle_len = V["Nozzle Inlet X"] - V["Nozzle Exit X"]
liner_depth = V["Liner Back Y"] - back
front = V["Shaft Nut Start Y"] + V["Shaft Nut Height"]            # front face of the shaft's hex nut
# the motor alone: air fitting to the far side, bolt ends to the shaft's nut, ground to the top
overall = (Ro + V["Fitting End X"], front - V["Bolt End Y"], Ro - ground)
body_print = (2 * Ro, Ro - ground, back + V["Skid Front Y"])       # the largest print: on the bed, and its height
big_dia = 2 * V["Generator Pulley Outer Radius"]
big_len = V["Generator Pulley Hub End Y"] - V["Generator Pulley Back Y"]
shaft_height = -ground                                              # the motor's shaft above the surface it stands on
# The belt pulls the motor toward the generator at shaft height and tries to tip it over the generator-side skid:
# what the hold-down screw of the far skid has to carry, running and at the belt makers' fitting tension.
far_slot = V["Skid Offset"] - V["Foot Slot Offset"]
near_edge = V["Skid Offset"] + V["Skid Width"] - V["Skid Nozzle Side Reach"]
MOTOR_LBF = MAT["total_g"] / 453.592 + 0.6 - MAT["parts"]["Generator Pulley"]["weight_g"] / 453.592      # prints, less the big pulley, plus hardware


def uplift(pull_lbf):
    return max((pull_lbf * shaft_height - MOTOR_LBF * near_edge) / (far_slot + near_edge), 0.0)
KG = 0.453592
PULLEYS = (V["Drive Pulley Diameter"], V["Generator Pulley Diameter"])        # face diameters of the two flat belt pulleys
SPAN = DRIVE["centre_distance"] * math.cos(math.radians(DRIVE["lean_deg"]))    # free length of each side of the belt
DEFLECT_LBF = 4 * DRIVE["fitted_tension_lbf"] * 0.125 / SPAN                 # push at mid-span that moves a side 1/8 in at the fitted tension
PRINTED = ("Housing Body", "Housing Cover", "Rotor", "Exhaust Liner", "Drive Pulley", "Generator Pulley")
ACROSS_FLAT = SD["across_flat_in"]                                  # the shaft screw measured across its flat
FLAT_LEN = V["Shaft Flat Length"]
FLAT_ROUND = V["Shoulder Length"] - V["Bearing Width"] - 0.02       # the flat may not be longer than this: bearing A runs on the rest
GEN_GAP = V["Centre Distance"] - Ro - 0.5 * V["Generator Fan Cover Diameter"]   # housing to the generator's largest part


def grams(part):
    return MAT["parts"][part]["weight_g"]


def frac(x):
    """Inch size as a fraction when it is one (to 1/64), else decimals."""
    for den in (1, 2, 4, 8, 16, 32, 64):
        num = x * den
        if abs(num - round(num)) < 1e-6:
            num = int(round(num))
            whole, rem = divmod(num, den)
            if rem == 0:
                return "%d" % whole
            return ("%d-%d/%d" % (whole, rem, den)) if whole else "%d/%d" % (rem, den)
    return "%.3f" % x


THROAT_DRILL = drill_name(V["Throat Diameter"])

# ---------------------------------------------------------------------------- bill of materials
BOM = [
    # item, description, size, quantity, how it is made / bought
    (1, "Housing body with skids", "%.2f in diameter x %.2f in deep; skids %s in thick x %.2f in long on legs %s in thick, each with a %.0f in clamp pad"
     % (2 * Ro, back + hc, frac(V["Skid Thickness"]), body_print[2], frac(V["Skid Web Thickness"]), V["Clamp Pad Length"]), 1, "FDM print, PETG, no support, back face on the bed"),
    (2, "Housing cover, dome ribbing", "%.2f in diameter x %.2f in, %.2f in bearing boss, %d spokes and two rings" % (2 * Ro, V["End Wall Thickness"], V["Cover Boss Y"] - V["Cover Front Y"], V["Stiffening Rib Count"]), 1,
     "FDM print, PETG, no support, inner face on the bed"),
    (3, "Rotor, %d buckets" % V["Bucket Count"], "%.2f in diameter x %.2f in, 3/8 in bore with a flat" % (2 * tip, width + boss), 1,
     "FDM print, PETG, solid, 0.1 mm layers, flat face on the bed. Do not ream the bore"),
    (4, "Exhaust liner, Schwarz P core", "%.2f in diameter x %.2f in" % (2 * Ro, liner_depth), 1, "FDM print, PETG, no support, back face on the bed"),
    (5, "Drive pulley for the flat belt, flanged", "%.2f in face, %.2f in over the flanges x %.2f in long, 3/8 in bore with a flat" % (PULLEYS[0], 2 * V["Drive Pulley Flange Radius"], V["Drive Pulley Length"]), 1,
     "FDM print, PETG, solid, 0.1 mm layers, no support, front face on the bed. Do not ream the bore"),
    (6, "Generator pulley for the flat belt, crowned and flanged", "%.2f in face, %.2f in over the flanges x %.2f in long, %s in bore with %s in keyway"
     % (big_dia, 2 * V["Generator Pulley Flange Radius"], big_len, frac(V["Generator Shaft Diameter"]), frac(V["Generator Key Size"])), 1,
     "FDM print, PETG, 4 walls, 40% infill, no support, back face on the bed"),
    (7, "Nozzle", "%s in square x %.2f in, 1/4-18 NPT inlet, %.4f in throat" % (frac(V["Nozzle Bar Size"]), nozzle_len, V["Throat Diameter"]), 1, "Machined, 6061-T6 cold finished bar, 3 axis mill"),
    (8, "Shoulder screw (the shaft), alloy steel", "%s in shoulder x %s in long, 5/16-18 thread" % (frac(V["Shaft Diameter"]), frac(V["Shoulder Length"])), 1,
     "Purchased, then one flat cut on its shoulder: %.3f in across, %.2f in long from the thread end. 18-8 stainless is strong enough too, and files easily"
     % (ACROSS_FLAT, FLAT_LEN)),
    (9, "Ball bearing R6-2Z, shielded", "3/8 x 7/8 x 9/32 in", 2, "Purchased"),
    (10, "Flat washer, 5/16 SAE", "0.344 ID x %.3f OD x %.3f in" % (V["Shaft Washer Diameter"], V["Shaft Washer Thickness"]), 1, "Purchased. On the front face of the drive pulley"),
    (11, "Split lock washer, 5/16", "0.322 ID x %.3f OD x %.3f in" % (V["Shaft Lock Washer Diameter"], V["Shaft Lock Washer Thickness"]), 1, "Purchased"),
    (12, "Hex nut, 5/16-18, grade 5", "%s in hex x %s in high" % (frac(V["Shaft Nut Width"]), frac(round(V["Shaft Nut Height"] * 64) / 64)), 1, "Purchased. A standard finished hex nut"),
    (13, "Hex head cap screw, 1/4-20, grade 5", "%s in long" % frac(V["Bolt Length"]), 4, "Purchased. Housing bolts"),
    (14, "Hex head cap screw, 1/4-20, grade 5, full thread", "%s in long" % frac(V["Set Screw Length"]), 2, "Purchased. The two set screws of the generator pulley"),
    (15, "Flat washer, 1/4 SAE", "0.281 ID x %.3f OD x %.3f in" % (V["Washer Outer Diameter"], V["Washer Thickness"]), 8, "Purchased"),
    (16, "Lock nut, nylon insert, 1/4-20", "7/16 in hex x %s in" % frac(V["Nut Height"]), 6, "Purchased. Four on the housing bolts, two captive in the generator pulley"),
    (17, "Flat belt, endless, rubber or urethane faced on a cord or fabric core", "%s in wide x %s in thick, %s in inside length" % (frac(DRIVE["width_in"]), frac(DRIVE["thickness_in"]), ch.fmt(DRIVE["belt_inside_in"])), 1,
     "Purchased. Rated for %.0f lbf of working tension or more. Not a plain stretch belt of urethane alone: at this size it cannot be fitted tight enough to carry the power" % math.ceil(DRIVE["tight_side_lbf"])),
    (18, "Push-to-connect fitting, straight, nickel-plated brass", "1/4 in tube x 1/4 NPT male", 1,
     "Purchased. Rated for 250 psi or more: the tank is rated %.0f psi. Plastic-bodied ones are often rated 150 psi" % RIG["tank_rating_psig"]),
]
N_PRINTED = 6
# The drawing of every part that is not printed: the nozzle's toleranced drawing (make_drawing.py), the flat cut on the shaft
# screw (the same script) and a check sheet for each purchased part as it is bought (make_part_drawings.py).
DRAWINGS = {7: "AM-005", 8: "AM-P08, AM-008", **{item: "AM-P%02d" % item for item in range(9, 19)}}
DRAWING_FILES = ("Drawings (numbers are HACKALLAX-AM-...): 005 is nozzle_drawing.pdf, 008 is shaft_flat_drawing.pdf (the flat cut on the bought screw), "
                 "and P08 to P18 are the sheets of purchased_parts_drawings.pdf, one for each purchased part as it is bought")
FEELER = V["Snout Clearance"] - 0.010
TOOLS = ["two 7/16 in wrenches", "torque wrench (10 to 30 in lbf) with 7/16 and 1/2 in sockets", "3/16 in hex key", "1/2 in wrench", "9/16 in wrench", "vice",
         "the mill, a bench grinder or a 10 in mill file (the flat on the shaft screw)", "5/8 in drill (the generator pulley's bore)", "9/32 and 1/16 in drills (bolt holes and liner holes that print small)",
         "3/16 in square needle file (the keyway)", "calipers", "a 13/16 in socket or a short piece of 3/4 in tube (to press on a bearing's outer ring)",
         "%.3f in feeler gauge" % FEELER, "12 in steel rule (the straightedge)", "paint marker", "knife",
         "%s drill (its shank is the pin gauge for the throat)" % THROAT_DRILL]
# things to bring that are not parts of the motor
BRING = ("a second push-to-connect fitting like item 18 for the manifold's 1/4 NPT outlet, and 2 ft of 1/4 in OD nylon tube with a 0.17 in bore or more, "
         "rated 250 psi (the specs do not say who brings the tube; a 1/8 in bore tube would choke the motor); "
         "a spare 3/16 in square key, 1-3/8 in long; thread sealant; two 1/4 in hex head screws with washers for the hold-down slots "
         "(bolts and nuts through the bench if it can be drilled; the skids are %s in thick), or two C-clamps for the pads on the ends of the skids; "
         "ring terminals for the load leads; " % frac(V["Skid Thickness"]) +
         "a guard: 3/4 in plywood or 1/4 in polycarbonate round the plane of the wheel, 2 in wider than the housing on each side and open only "
         "away from people, and a cover over the belt; a tachometer for the first run; eye and ear protection")
ORGANISERS = "the generator (Baldor CDP3450) with its key, the load resistors, the manifold and the oscilloscope"
NOT_SUPPLIED = BRING + ". The organisers': " + ORGANISERS


def write_bom():
    with open(os.path.join(HERE, "BOM.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Item", "Description", "Size", "Quantity", "Source", "Drawing"])
        w.writerows(r + (" and ".join("HACKALLAX-" + d for d in DRAWINGS[r[0]].split(", ")) if r[0] in DRAWINGS else "printed from the notebook",) for r in BOM)
    lines = ["# Bill of materials", "",
             "Hackallax air motor with its belt drive. %d parts in %d line items: %d printed, 1 machined, %d purchased."
             % (sum(r[3] for r in BOM), len(BOM), N_PRINTED, sum(r[3] for r in BOM[N_PRINTED + 1:])), "",
             "| Item | Description | Size | Qty | Source | Drawing |", "| --- | --- | --- | --- | --- | --- |"]
    lines += ["| %d | %s | %s | %d | %s | %s |" % (r + (DRAWINGS.get(r[0], ""),)) for r in BOM]
    lines += ["", DRAWING_FILES + ". The six printed parts are made from the nTop notebook.",
              "", "Printed plastic: %.1f in3 in all, %.2f lb (%.0f g) of PETG if every part is printed solid. Largest print: the housing body, "
              "%.1f x %.1f in on the bed and %.1f in tall (%.0f x %.0f x %.0f mm)."
              % (MAT["total_in3"], MAT["total_g"] / 453.592, MAT["total_g"], body_print[0], body_print[1], body_print[2],
                 body_print[0] * 25.4, body_print[1] * 25.4, body_print[2] * 25.4), "",
              "Load resistor to ask the organisers for: %s ohm (%s)." % (ch.fmt(LOAD["ohm"]), LOAD["wiring"]), "",
              "To bring as well, not parts of the motor: " + BRING + ".", "",
              "The organisers': " + ORGANISERS + ".", "",
              "Tools: " + "; ".join(TOOLS) + "."]
    with open(os.path.join(HERE, "BOM.md"), "w") as f:
        f.write("\n".join(lines) + "\n")


def bom_table(cols=("Item", "Description", "Size", "Qty", "Source", "Drawing")):
    rows = "".join("<tr><td class='n'>%d</td><td>%s</td><td>%s</td><td class='n'>%d</td><td>%s</td><td style='white-space:nowrap'>%s</td></tr>"
                   % (r + (DRAWINGS.get(r[0], "").replace(", ", "<br>"),)) for r in BOM)
    return "<table class='data small'><thead><tr>%s</tr></thead><tbody>%s</tbody></table>" % ("".join("<th>%s</th>" % c for c in cols), rows)


# ---------------------------------------------------------------------------- pictures
def picture(name, max_px=1100, ground="#FFFFFF", crop=True, quality=86):
    """A picture from docs/img as a data URI: trimmed, flattened onto the ground colour."""
    path = os.path.join(HERE, "img", name + ".png")
    if not os.path.exists(path):
        return ""
    im = Image.open(path).convert("RGBA")
    if crop:
        box = im.split()[3].getbbox()
        if box:
            pad = 24
            im = im.crop((max(box[0] - pad, 0), max(box[1] - pad, 0), min(box[2] + pad, im.width), min(box[3] + pad, im.height)))
    bg = Image.new("RGBA", im.size, ground)
    bg.alpha_composite(im)
    im = bg.convert("RGB")
    if max(im.size) > max_px:
        k = max_px / max(im.size)
        im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=quality)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def img(name, alt, cls="", **kw):
    src = picture(name, **kw)
    return "<img class='%s' src='%s' alt='%s'>" % (cls, src, alt) if src else "<div class='missing'>picture %s not rendered</div>" % name


def sheet(name, alt, max_px=1500):
    """A drawing sheet from docs/ as an embedded picture."""
    im = Image.open(os.path.join(HERE, name + ".png")).convert("RGB")
    if max(im.size) > max_px:
        k = max_px / max(im.size)
        im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return "<img src='data:image/png;base64,%s' alt='%s' style='margin-top:.1in;border:1px solid #C8C4BF'>" % (base64.b64encode(buf.getvalue()).decode(), alt)


CSS = """
:root{--blue9:#16489D;--blue5:#1D70FF;--white:#FFFFFF;--off:#F6F2EF;--g1:#C8C4BF;--g2:#9A9A9A;--g3:#6D6C6A;--g4:#323232;--ink:#0D0C0B}
*{box-sizing:border-box}
body{margin:0;background:var(--g1);color:var(--g3);font:9.3pt/1.36 'Inter','Helvetica Neue',Arial,sans-serif}
.page{width:8.5in;height:11in;overflow:hidden;margin:.25in auto;padding:.42in .55in .4in;background:var(--off);position:relative;page-break-after:always}
.eyebrow{font:8.5pt 'IBM Plex Mono',ui-monospace,Consolas,monospace;letter-spacing:.08em;text-transform:uppercase;color:var(--ink)}
.eyebrow:before{content:'';display:inline-block;width:8px;height:8px;background:var(--blue9);margin-right:8px}
h1{font-size:23pt;line-height:1.08;letter-spacing:-.02em;color:var(--ink);margin:.1in 0 .08in;font-weight:600}
h2{font:8.5pt 'IBM Plex Mono',ui-monospace,Consolas,monospace;letter-spacing:.08em;text-transform:uppercase;color:var(--ink);margin:.13in 0 .05in;border-top:1px solid var(--g1);padding-top:.07in}
h3{font-size:10.5pt;color:var(--ink);margin:.1in 0 .03in;font-weight:600}
p{margin:.04in 0 .07in}
b,strong{color:var(--ink);font-weight:600}
.lede{font-size:10.6pt;color:var(--g3);max-width:7in}
.tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:.12in;margin:.14in 0}
.tile{background:var(--white);padding:.1in .12in;border-radius:3px}
.tile .v{font-size:19pt;color:var(--blue9);font-weight:600;letter-spacing:-.02em;line-height:1.1}
.tile .u{font-size:9pt;color:var(--g3)}
.tile .k{font:7.5pt 'IBM Plex Mono',ui-monospace,Consolas,monospace;letter-spacing:.06em;text-transform:uppercase;color:var(--ink);margin-bottom:.03in}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:.22in}
.cols3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:.16in}
.cols32{display:grid;grid-template-columns:3fr 2fr;gap:.22in}
.card{background:var(--white);border-radius:3px;padding:.09in .1in}
.card h3{margin-top:0}
.cap{font-size:8.6pt;color:var(--g3);margin:.03in 0 0}
img{max-width:100%;display:block;margin:0 auto;border-radius:3px}
img.tall{max-height:4.1in}img.p1{max-height:2.1in}img.p1s{max-height:1.7in}img.mid{max-height:3.6in}img.short{max-height:1.7in}img.stepimg{max-height:2.4in}img.small{max-height:2.5in}
table.data{border-collapse:collapse;width:100%;font-size:8.2pt}
table.data th{font:7.5pt 'IBM Plex Mono',ui-monospace,Consolas,monospace;letter-spacing:.05em;text-transform:uppercase;color:var(--ink);text-align:left;border-bottom:1px solid var(--g2);padding:3px 6px 3px 0}
table.data td{border-bottom:1px solid var(--g1);padding:3px 6px 3px 0;vertical-align:top}
table.data td.n{color:var(--ink);font-weight:600;white-space:nowrap}
table.data.small{font-size:7.7pt} table.data.small td{padding:2px 6px 2px 0}
ul{margin:.03in 0 .06in;padding-left:.2in} li{margin:.015in 0}
.foot{position:absolute;bottom:.2in;left:.58in;right:.58in;font:7.5pt 'IBM Plex Mono',ui-monospace,Consolas,monospace;color:var(--g2);display:flex;justify-content:space-between}
.warn{border-left:3px solid var(--blue9);background:var(--white);padding:.07in .12in;border-radius:0 3px 3px 0}
.step{display:grid;grid-template-columns:3.1in 1fr;gap:.2in;margin:.1in 0;align-items:start;page-break-inside:avoid}
.step .num{font-size:22pt;color:var(--blue9);font-weight:600;line-height:1}
.missing{background:var(--white);padding:.4in;text-align:center;color:var(--g2)}
@media print{body{background:none}.page{margin:0}}
@page{size:letter;margin:0}
"""


def page(body, n, total, title):
    return "<section class='page'>%s<div class='foot'><span>%s</span><span>%d / %d</span></div></section>" % (body, title, n, total)


def html(title, pages):
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<title>%s</title><style>%s</style></head><body>%s</body></html>" % (title, CSS, "".join(pages)))


# ---------------------------------------------------------------------------- charts
def chart_design_space():
    ok = [r for r in LHS if feasible(r)]
    no = [r for r in LHS if not feasible(r)]
    pmax = max(max(r["peak_W"] for r in LHS), P["peak_W"]) * 1.08
    emax = max(max(r["average_W"] for r in LHS), P["average_W"]) * 1.12
    p = ch.Plot(360, 146, (0, pmax), (0, emax), "Best second, W in the load", "30 s average, W")
    p.axes()
    p.dots([(r["peak_W"], r["average_W"]) for r in no], 1.8, ch.GREY, hollow=True)
    p.dots([(r["peak_W"], r["average_W"]) for r in ok], 2.0, ch.BLUE,
           tip=lambda i: "%.0f W best second, %.0f W average" % (ok[i]["peak_W"], ok[i]["average_W"]))
    p.marker(P["peak_W"], P["average_W"], "Chosen design", dx=-9, dy=4, anchor="end")
    p.legend([("meets every limit (%d)" % len(ok), "dot", ch.BLUE), ("breaks a limit (%d)" % len(no), "ring", ch.GREY)])
    return p.svg()


LIMIT_NAMES = {"g_runaway": "Belt off: stress over the limit", "g_count": "Too few buckets for the jet", "g_spacing": "Buckets too close at the root",
               "g_stress": "Stress at running speed", "g_bearing": "Bearing speed", "g_expansion": "Nozzle over-expanded", "g_cup_span": "Cup too wide to print",
               "g_web": "Web thicker than the rotor", "g_roll": "Web too thin: the rim rolls", "g_seat": "Bearing A out of its seat", "g_gen_speed": "Generator over speed",
               "g_gen_current": "Generator over current", "g_gen_open": "Load open: generator over speed"}


def limits_in_words(most=3):
    """The limits the Latin hypercube samples break most often, as a phrase."""
    rows = sorted(((LIMIT_NAMES[k], 100.0 * sum(r[k] > 1.0 for r in LHS) / len(LHS)) for k in LIMIT_NAMES if k in LHS[0]), key=lambda r: -r[1])
    return "; ".join("%.0f%% break '%s'" % (share, name.lower()) for name, share in rows[:most])


def chart_run():
    tr = P["trace"]                                  # time s, engine rpm, shaft hp, load W, tank psig
    p = ch.Plot(360, 134, (0, RIG["test_seconds"]), (0, max(t[3] for t in tr) * 1.2), "Time from opening the air, s", "Power in the load, W")
    p.axes()
    p.line([(t[0], t[3]) for t in tr], wash=True)
    t_pk = P["peak_at_s"]
    p.marker(t_pk, max(t[3] for t in tr), "best second: %.0f W" % P["peak_W"], dx=10, dy=-4)
    p.label(RIG["test_seconds"], tr[-1][3], "%.0f W" % tr[-1][3], dx=-4, dy=-8, anchor="end")
    return p.svg()


def chart_liner():
    sp = LN["spectrum"]
    ymax = max(max(s[2], s[4]) for s in sp) * 1.25
    p = ch.Plot(360, 138, (1, 12), (0, ymax), "Frequency, kHz", "Attenuation, dB", top=20)
    p.axes()
    p.line([(s[0] / 1000, s[2]) for s in sp if s[0] <= 12000], ch.GREY, 2, dash="4 3")
    p.line([(s[0] / 1000, s[4]) for s in sp if s[0] <= 12000], ch.BLUE, 2)
    p.vline(P["bucket_pass_end_hz"] / 1000, None)
    p.vline(P["bucket_pass_hz"] / 1000, None)
    p.label(P["bucket_pass_end_hz"] / 1000, ymax, "tone at 30 s", dx=-4, dy=-1, anchor="end", weight="400", size=9.5)
    p.label(P["bucket_pass_hz"] / 1000, ymax, "at the best second", dx=4, dy=-1, weight="400", size=9.5)
    p.legend([("at %d dB in the gap" % LN["duct_sound_level_db"], "line", ch.BLUE), ("small signal", "dash", ch.GREY)], x=p.w - 150, y=p.t + 22)
    return p.svg()


def an(n):
    """'an' before a number that starts with a vowel sound, else 'a'."""
    return "an" if str(int(n))[0] == "8" or int(n) in (11, 18) else "a"


# ---------------------------------------------------------------------------- report
def free_run(psig, vent=None):
    """Free-run speed (rpm) and stress over print strength of the built motor with nothing on its shaft, the
    hose fed at a regulated pressure."""
    r = turbine.evaluate(DOC["design_frozen"], rig={"regulator_psig": psig}, coef={"vent_coef": vent} if vent else None)
    return r["free_run_rpm"], r["free_run_stress_ratio"]


def safe_unloaded_psig(vent, limit=0.8):
    """Highest regulated pressure at which the unloaded rotor stays at or below `limit` of the print strength."""
    lo, hi = 5.0, RIG["charge_psig"]
    for _ in range(30):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if free_run(mid, vent)[1] <= limit else (lo, mid)
    return lo


def first_run_psig():
    """Pressure for the first, unloaded run: the lowest, in steps of 5 psig, at which the wheel is predicted to reach
    5,000 rpm with the belt off. Lower than that the hose and tube leave the nozzle too little to turn it usefully."""
    for psig in range(15, 105, 5):
        if free_run(float(psig))[0] >= 5000.0:
            return float(psig)
    return 100.0


FIRST = first_run_psig()


def facts():
    """Numbers both documents quote, worked out once."""
    ra = sorted(r["average_W"] for r in ROBUST)
    rp = sorted(r["peak_W"] for r in ROBUST)
    n = len(ra)
    low = params.UNCERTAIN["vent_coef"][0]
    gap = min(V["Side Clearance"], V["Tip Clearance"])
    at_strength = next((r["vent_coef"] for r in sorted(DOC["free_run_by_windage"], key=lambda r: -r["vent_coef"]) if r["stress_ratio"] >= 1.0), low)
    return dict(
        a5=ra[n // 20], a50=ra[n // 2], a95=ra[-n // 20], p5=rp[n // 20], p50=rp[n // 2], p95=rp[-n // 20], samples=n,
        burst_all=100.0 * sum(r["free_run_stress_ratio"] > 1 for r in ROBUST) / n,
        over_limit=100.0 * sum(r["g_runaway"] > 1 for r in ROBUST) / n,
        vent=params.COEF["vent_coef"], vent_at_strength=at_strength,
        fr20=free_run(FIRST)[0], fr20_low=free_run(FIRST, low)[0], first=FIRST,
        safe=safe_unloaded_psig(None), safe_low=safe_unloaded_psig(low),       # to the 80% the design allows with the belt off
        burst_low=safe_unloaded_psig(low, 1.0),                                # to the print's strength, at the lowest windage
        pairs=AUDIT["pairs"], press=len(AUDIT["press_fits_found"]), audit_ok=AUDIT["ok"], envelope=gap - 0.005,
        holes=LINER_CHECK["endo_holes"] + LINER_CHECK["exo_holes"], holes_ok=LINER_CHECK["all_holes_open"],
        wall_min=LINER_CHECK["wall_thickness_min_in"], open_area=LINER_CHECK["open_area_pct_of_lined_area"],
        checks=NB["design_checks"],
        uplift=uplift(DRIVE["shaft_load_lbf"]),
        fe=FE["cases"]["belt off"], fe_run=FE["cases"]["running"],
    )


HARD_LIMITS = {"g_runaway": "lost-belt limit", "g_gen_open": "open-load speed limit", "g_gen_speed": "speed limit",
               "g_gen_current": "current limit", "g_stress": "stress limit", "g_bearing": "bearing speed"}


def report():
    title = "Hackallax air motor: design report"
    F = facts()
    ok = [r for r in LHS if feasible(r)]
    drivers = sorted(((k, ch.spearman([r[k] for r in ROBUST], [r["average_W"] for r in ROBUST])) for k in params.UNCERTAIN), key=lambda t: -abs(t[1]))
    nice = {"charge_psig": "how full the tank is", "blowdown_exponent": "how much the tank cools as it empties", "outlet_dia": "the compressor's outlet",
            "coupler_dia": "the quick-disconnects", "hose_length_ft": "hose length", "tube_length_in": "tube length", "tube_id": "tube bore",
            "friction_factor": "hose friction", "tube_entry_loss": "the tube's inlet", "brush_drop_V": "the generator's brushes",
            "noload_factor": "the generator's own drag", "belt_efficiency": "belt loss", "nozzle_cv": "nozzle velocity coefficient",
            "nozzle_cd": "nozzle discharge coefficient", "bucket_k": "bucket friction", "vent_coef": "bucket windage", "bearing_drag_in_lbf": "bearing drag",
            "splitter_loss": "splitter loss", "disc_cm": "disc friction", "exhaust_k": "exhaust loss", "strength_psi": "print strength"}
    bar = frac(V["Nozzle Bar Size"])
    rated = [w for name, w in WHATIF.items() if "rating" in name][0]
    spec_rows = [
        ("Runs on pressurized air for a 30 s timed run", "A single-jet Pelton air turbine; the model runs the 30 s from rest."),
        ("One Husky C202H tank (possibly two or three), 20 gal, rated 225 psi max, charged to full pressure, compressor off",
         "Sized for one 20 gal tank from %.0f psig: full pressure is taken as the compressor's cut-out (its manual: 200 psi max). The run takes %.0f%% of "
         "the air and leaves %.0f psig. At the tank's %.0f psi the same motor makes %.0f and %.0f W and is %.0f%% past its lost-belt limit (page 3)."
         % (RIG["charge_psig"], 100 * P["air_used_fraction"], P["tank_end_psig"], RIG["tank_rating_psig"], rated["average_W"], rated["peak_W"],
            100 * (rated["g_runaway"] - 1))),
        ("1/4 in shop hose, quick-disconnects, a manifold with 1/4 NPT outlets, then 1/4 in OD push-to-connect tubing",
         "A push-to-connect fitting rated 250 psi in the nozzle's 1/4-18 NPT inlet; a second for the manifold's outlet and nylon tube are on the list to "
         "bring. The path is modelled: %.0f%% of the tank's pressure reaches the nozzle." % (100 * P["pressure_recovery"])),
        ("Pick one of four DC motors as the generator, the one best suited to the engine's torque and speed; a gearbox is allowed",
         "The 1 hp Baldor CDP3450: the two Pittmans (46 W) are too small at any ratio, and the 2 hp Baldor needs about twice the reduction for the same "
         "score. A flat belt on %.2f and %.2f in pulleys is the gearbox (to confirm). The generator turns at up to %s rpm and %.1f A, inside its 2,500 rpm and 9.7 A ratings."
         % (PULLEYS[0], PULLEYS[1], ch.fmt(round(P["generator_rpm_peak"], -1)), P["amps_peak"])),
        ("Score: power in the load resistor, V&sup2;/R from an oscilloscope across it for the whole run; 30 s average and best 1 s; winding losses not scored",
         "Optimised on both together: <b>%.0f W average, %.0f W best second</b>, counted in the resistor only. The oscilloscope sees up to %.0f V."
         % (P["average_W"], P["peak_W"], P["volts_peak"])),
        ("Load bank: 6 x 1, 4 x 10 and 2 x 33 ohm, 1,000 W each, in series and parallel",
         "%s ohm from %d resistors: %s. At most %.0f W in any one." % (ch.fmt(round(LOAD["ohm"], 2)), LOAD["resistors"], LOAD["wiring"], LOAD["worst_resistor_W"])),
        ("Coupling prepared by the builder for the generator's shaft: 0.6245 to 0.6250 in, 2.06 in long, 3/16 in square key 1.38 in long",
         "A printed pulley %.2f in long with a %.3f in bore and a %.3f in keyway, opened to a sliding fit with a 5/8 in drill and a file. The key drives it; two "
         "screws in captive lock nuts, a quarter turn apart, hold it: one on the key, one on the shaft."
         % (big_len, V["Generator Shaft Diameter"] + V["Pulley Bore Clearance"], V["Generator Key Size"] + V["Pulley Bore Clearance"])),
        ("Shaft centre 3.44 to 3.50 in above the generator's feet",
         "With a belt the shafts need not be level: on the same surface the motor's is %.2f in higher, and the shafts are %.2f in apart. The generator is modelled to "
         "Baldor's drawing 34LY5990 (%.2f in body, %.2f in fan cover, %.2f in long behind its face, six foot slots %.2f in apart): the housing clears it by %.2f in."
         % (V["Generator Drop"], V["Centre Distance"], V["Generator Body Diameter"], V["Generator Fan Cover Diameter"], V["Generator Frame Length"],
            V["Generator Foot Spacing"], GEN_GAP)),
    ]
    p1 = """
<div class='eyebrow'>Hackallax air motor · design report · %(date)s</div>
<h1>A single-jet Pelton air turbine,<br>belted to the 1 hp generator.</h1>
<p class='lede'>Six printed parts, one machined nozzle, one flat belt and standard inch hardware (one flat is cut on the shaft screw). A compressed air jet drives %(an1)s %(n)d bucket printed
rotor inside a round housing %(dia).2f in across; a %(d2).2f in pulley on the organisers' generator is belted to a %(d1).2f in one on the shaft. Sized for
their rig as given on %(specs)s. All of it prints flat on the bed without support (largest %(bx).0f x %(bz).0f mm; %(plastic).0f g of PETG if solid).
<b>Nothing has been built or tested: every performance number here is a model prediction</b>, and what the specs leave open is assumed and listed on page 3.</p>
<div class='tiles'>
 <div class='tile'><div class='k'>30 s average, predicted</div><div class='v'>%(avg).0f W</div><div class='u'>in the load resistor; %(a5).0f to %(a95).0f W over the unknowns, median %(a50).0f</div></div>
 <div class='tile'><div class='k'>Best second, predicted</div><div class='v'>%(peak).0f W</div><div class='u'>%(volts).0f V and %(amps).1f A into %(ohm)s ohm, %(tpk).0f s in; median %(p50).0f</div></div>
 <div class='tile'><div class='k'>Speed</div><div class='v'>%(rpm)s</div><div class='u'>rpm at the wheel, %(grpm)s at the generator</div></div>
 <div class='tile'><div class='k'>Air</div><div class='v'>%(p0).0f to %(p1).0f</div><div class='u'>psig in one 20 gal tank over the run</div></div>
</div>
<div class='cols3'>
 <div>
  %(hero)s
  <p class='cap'>The motor from the output side: drive pulley on the shaft, push-to-connect air fitting on the nozzle (dark blue).</p>
 </div>
 <div>
  %(drive)s
  <p class='cap'>Belted to the generator (grey, the organisers'), which stands beside it. The belt is flat, %(bw)s in wide.</p>
 </div>
 <div>
  %(section)s
  <p class='cap'>Section through the jet: air enters at Mach %(mach).1f, drives the buckets, leaves by the window behind them.</p>
 </div>
</div>
<h2>The organisers' specs, line by line, and what the design does with each</h2>
<table class='data small'><colgroup><col style='width:38%%'><col></colgroup>
<thead><tr><th>Spec (%(specs)s)</th><th>This design</th></tr></thead><tbody>%(rows)s</tbody></table>
""" % dict(date=DATE, specs=SPECS_DATE, n=V["Bucket Count"], dia=2 * Ro, d1=PULLEYS[0], d2=PULLEYS[1], an1=an(V["Bucket Count"]),
           avg=P["average_W"], peak=P["peak_W"], a5=F["a5"], a50=F["a50"], a95=F["a95"], p50=F["p50"], volts=P["volts_peak"], amps=P["amps_peak"],
           ohm=ch.fmt(round(LOAD["ohm"], 2)), tpk=P["peak_at_s"],
           rpm=ch.fmt(round(P["speed_rpm"], -2)), grpm=ch.fmt(round(P["generator_rpm_peak"], -1)), p0=RIG["charge_psig"], p1=P["tank_end_psig"],
           hero=img("hero", "The motor from the front", "p1s", max_px=800, ground="#F6F2EF"), drive=img("drive", "Motor, belt and generator", "p1s", max_px=1000, ground="#F6F2EF"),
           section=img("section_jet", "Section through the jet", "p1s", max_px=900, ground="#F6F2EF"), mach=P["exit_mach"], bw=frac(DRIVE["width_in"]),
           rows="".join("<tr><td>%s</td><td>%s</td></tr>" % r for r in spec_rows),
           bx=body_print[0] * 25.4, bz=body_print[1] * 25.4, plastic=MAT["total_g"])

    shaft_w = P["peak_power_W"]
    fe = F["fe"]
    margins = [
        ("Where the power goes, best second", "%s W at the shaft" % ch.fmt(round(shaft_w, -1)),
         "belt %s W, the generator's own drag %s W, its winding %s W, its brushes %s W, load %s W"
         % (ch.fmt(round(P["belt_loss_W_peak"])), ch.fmt(round(P["generator_friction_W_peak"])), ch.fmt(round(P["winding_loss_W_peak"])),
            ch.fmt(round(P["brush_loss_W_peak"])), ch.fmt(round(P["peak_W"])))),
        ("Rotor stress at the top speed of the run", "%s psi" % ch.fmt(round(P["stress_psi"], -1)), "%s psi allowed (PETG, safety factor %.1f)" % (ch.fmt(P["allowable_psi"]), HW["burst_safety"])),
        ("Rotor if the belt comes off, tank full", "%s rpm" % ch.fmt(round(P["free_run_rpm"], -2)),
         "%.0f%% of print strength at the assumed windage (coefficient %.3f); at its strength if that is %.2f; past the %.0f%% limit in %.0f%% of samples"
         % (100 * P["free_run_stress_ratio"], F["vent"], F["vent_at_strength"], 100 / HW["free_run_safety"], F["over_limit"])),
        ("The same by finite elements", "%.0f%% of strength" % (100 * fe["stress_over_strength"]),
         "tips move %.3f in toward the back wall (%.3f in beside them), rim grows %.3f in (%.2f in to the nozzle's nose)"
         % (abs(fe["tip_shift_in"]), FE["side_clearance"], fe["growth_dish_edge_in"], FE["snout_clearance"])),
        ("Load open, belt on, tank full", "%s rpm, %.0f V" % (ch.fmt(round(P["open_load_generator_rpm"], -1)), P["open_load_volts"]),
         "at the generator: 1.5 times its rated speed is the limit assumed; its real top speed is a question for the organisers"),
        ("Generator in the run", "%s rpm, %.1f A" % (ch.fmt(round(P["generator_rpm_peak"], -1)), P["amps_peak"]), "rated %s rpm and %.1f A continuous" % (ch.fmt(GEN["rated_rpm"]), GEN["cont_A"])),
        ("Flat belt", "%.0f m/s, %.0f lbf pull" % (DRIVE["belt_speed_m_s"], DRIVE["belt_pull_lbf"]),
         "fitted at %.0f lbf a side for a friction of %.1f on %.0f degrees of wrap (tight side %.0f lbf). It slips above %.0f lbf of pull. Shaft load %.0f lbf, %.2f in out from bearing B"
         % (DRIVE["fitted_tension_lbf"], DRIVE["friction"], DRIVE["wrap_deg"], DRIVE["tight_side_lbf"], DRIVE["slip_pull_lbf"], DRIVE["shaft_load_lbf"], DRIVE["overhang"])),
        ("Rotor and pulley on the shaft", "a flat, not friction",
         "the shaft screw's flat sits under a land in each bore. The rotor's land starts to yield at %.0f in lbf and would shear at %.0f; the wheel gives %.1f running and "
         "%.1f at a standstill, and the belt slips at %.1f. The nut (%.0f in lbf) only holds the stack endwise"
         % (SD["rotor"]["starts_to_yield_in_lbf"], SD["rotor"]["shears_off_in_lbf"], SD["running_torque_in_lbf"], SD["stall_torque_in_lbf"],
            SD["belt_slip_torque_in_lbf"], CLAMP["nut_torque_in_lbf"])),
        ("Hold-down screw of the far skid", "%.0f lbf" % F["uplift"],
         "running or not: the belt's %.0f lbf at shaft height tips the motor toward the generator" % DRIVE["shaft_load_lbf"]),
        ("Exhaust back pressure", "%.2f psi" % P["back_pressure_psi"], "tank full; %.0f ft/s at the liner outlet; it costs %.1f%% of the power" % (P["duct_speed_ft_s"], 100 * LN["back_pressure_cost"])),
        ("Fits and clearances in nTop", "clean" if F["audit_ok"] and VERIFY["all_clear"] else "NOT CLEAN",
         "%d part pairs intersected: only the %d press fits overlap; %d checks pass"
         % (F["pairs"], F["press"], F["checks"])),
        ("Drawings of what is not printed", "%d sheets" % (len(DRAWINGS) + 1),
         "the nozzle's toleranced drawing, the screw's flat, a check sheet for each bought part"),
    ]
    p2 = """
<div class='eyebrow'>Sizing</div>
<h2 style='border:0;margin-top:.12in'>The model</h2>
<p>An analytical model runs the 30 s from rest (<b>model/turbine.py</b>, <b>supply.py</b>). A %(gal).0f gal tank at %(psig).0f psig blows down with the compressor
off, cooling as it empties. The outlet, two quick-disconnects, %(hose).0f ft of 1/4 in hose and %(tube).0f in of 0.17 in bore tube are an orifice-and-friction path:
with this nozzle <b>%(k).0f%% of the tank's pressure reaches the throat</b>. The nozzle is choked and isentropic with a velocity coefficient; its square nose has
to stop at the bucket tip circle, so the jet travels %(so).1f exit diameters to the buckets. Bucket force is the Pelton momentum change with losses for that
distance, bucket width and count, lip cutting and the printed splitter; windage, disc and bearing drag come off the shaft. The belt loses %(belt).0f%% and the
brushes %(brush).0f V; only V&sup2;/R in the resistor is scored. Rotor stress is a disc formula checked by finite elements (<b>model/rotor_fe.py</b>).</p>
<h2>Dakota: sample, then optimise</h2>
<div class='cols'>
 <div class='card'><h3>1,000 Latin hypercube samples, nine variables</h3>%(c1)s
  <p class='cap'>Only %(nok)d of 1,000 samples meet every limit: %(lim)s. The two scores rise together: there is little to trade between them.</p></div>
 <div class='card'><h3>The run: power in the load resistor</h3>%(c3)s
  <p class='cap'>The wheel is at speed in about %(tpk).0f s; then the power falls with the tank, from %(psig).0f to %(pend).0f psig (%(n0).0f to %(n1).0f psig at the nozzle). %(ek).1f kJ reaches the resistor in 30 s.</p></div>
</div>
<p>A multi-objective genetic algorithm (Dakota MOGA, %(evals)s evaluations, started from the best samples) maximised the two scores together under %(nlim)d
limits. Its front is narrow: %(front)s. %(held)s The hose and tube cost about half the pressure at this flow (%(flow).0f SCFM at the start); a shorter hose or a second tube would raise both
scores. <b>One limit sets the size:</b> if the belt comes off on a full tank, the rotor at its free-run speed must stay a factor %(frs).2f below the
print's strength. Without it the optimum is a %(freedia).1f in wheel scoring %(freeavg).0f W and %(freepk).0f W that would reach %(freerpm)s rpm unloaded against
a burst estimate of %(freeburst)s rpm. With it: %(avg).0f W and %(peak).0f W, so %(cost).0f%% of the score is the price of that limit.</p>
<h2>Margins at the chosen design</h2>
<table class='data small'><colgroup><col style='width:27%%'><col style='width:17%%'><col></colgroup><thead><tr><th>Check</th><th>Value</th><th>Limit or note</th></tr></thead><tbody>%(margins)s</tbody></table>
""" % dict(gal=RIG["tank_gal"], psig=RIG["charge_psig"], hose=RIG["hose_length_ft"], tube=RIG["tube_length_in"], k=100 * P["pressure_recovery"],
           so=P["standoff_exit_diameters"], brush=RIG["brush_drop_V"],
           belt=100 * (1 - P["drive_efficiency"]), c1=chart_design_space(), lim=limits_in_words(), pend=P["tank_end_psig"],
           n0=P["nozzle_inlet_psig"], n1=P["nozzle_inlet_end_psig"],
           nok=len(ok), evals=ch.fmt(CHOSEN["evaluations"]), nlim=len([k for k in P if k.startswith("g_")]),
           front="%d points from %.0f to %.0f W average and %.0f to %.0f W best second" % (
               len(CHOSEN["pareto"]), min(r["average_W"] for r in CHOSEN["pareto"]), max(r["average_W"] for r in CHOSEN["pareto"]),
               min(r["peak_W"] for r in CHOSEN["pareto"]), max(r["peak_W"] for r in CHOSEN["pareto"])),
           held=("The wheel, nozzle and belt are held at the sizes of the study of 2 December and polished on the grid of makeable sizes (bucket count, angle, drills, "
                 "resistors); the study's own middle point on this model, a %.2f in wheel on a %s in belt, scores %.0f and %.0f W: %.1f%% more."
                 % (2 * STUDY["tip_radius"], ch.fmt(STUDY["belt_inside_in"]), STUDY["average_W"], STUDY["peak_W"], 100 * (STUDY["average_W"] / P["average_W"] - 1)))
           if STUDY else "Its middle point was rounded to drill sizes, a pulley in steps of 0.05 in and a load the resistor bank makes from few resistors, then polished on that grid.",
           frs=HW["free_run_safety"], avg=P["average_W"], peak=P["peak_W"],
           cost=100 * (1 - P["average_W"] / FREE["average_W"]), freeavg=FREE["average_W"], freepk=FREE["peak_W"], freedia=2 * FREE["tip_radius"],
           freerpm=ch.fmt(round(FREE["free_run_rpm"], -2)), freeburst=ch.fmt(round(FREE["burst_rpm"], -2)),
           c3=chart_run(), tpk=P["peak_at_s"], ek=P["energy_load_J"] / 1000, flow=P["flow_scfm"],
           margins="".join("<tr><td>%s</td><td class='n'>%s</td><td>%s</td></tr>" % m for m in margins))

    fits = [
        ("Bearing in printed seat", "0.875 in bearing, %.3f in seat, %d crush ribs %.3f in proud of the bearing a side" % (2 * V["Seat Radius"], V["Crush Rib Count"], V["Crush Rib Interference"] / 2),
         "Grips if the seat prints 0.004 in large, clears between the ribs if it prints 0.004 in small."),
        ("Bearings, rotor and drive pulley on the shaft", "0.3750 in bearings on a 0.371 to 0.373 in shoulder; rotor and pulley bores printed %.3f in, not reamed, each with a land %.3f in off the screw's flat (%.3f in across)"
         % (2 * V["Shaft Bore Radius"], V["Flat Clearance"], ACROSS_FLAT),
         "Slip fits. The flat turns the pulley; the nut clamps the stack endwise and the shoulder stops %.2f in short of the pulley's face. The rotor's land is in the front of its hub, "
         "where the spin stress at the bore is %.0f%% of its peak." % (V["Clamp Gap"], 100 * FE["land"]["hoop_psi"] / FE["land"]["bore_peak_psi"])),
        ("Flat belt on its pulleys", "both pulleys: a face %.2f in wider than the belt between two flanges %.2f in high; the large one has %.3f in of crown as well"
         % (2 * V["Pulley Face Margin"], V["Pulley Flange Height"], V["Pulley Crown Height"]),
         "The belt climbs to the crown and stays there; the flanges only catch it if it wanders, and it cannot run off either pulley. Nothing fine to print."),
        ("Generator pulley on its shaft", "bore %.3f in on a 0.6245 to 0.6250 in shaft; keyway %.3f in for the 3/16 in key" % (V["Generator Shaft Diameter"] + V["Pulley Bore Clearance"], V["Generator Key Size"] + V["Pulley Bore Clearance"]),
         "Holes print small: opened with a 5/8 in drill and a file until it slides. The key drives; two set screws in captive lock nuts hold it, one on the key and one on the shaft."),
        ("Rotor in casing", "%.2f in at the tips, %.3f in beside rim and buckets, %.2f in to the nozzle's nose" % (V["Tip Clearance"], V["Side Clearance"], V["Snout Clearance"]),
         "The rim rolls and grows as it spins (page 2): these still clear with the belt off."),
        ("Nozzle in slot", "%s in bar on the slot floor, %.3f in under the cover, four ribs at %.3f in a side" % (bar, V["Nozzle Clamp Gap"], V["Crush Rib Interference"] / 2),
         "The floor (datum A) and the step (C) seat it; ribs on both side walls centre it. The cover's ear and one bolt hold it."),
    ]
    rows = []
    for name, w in WHATIF.items():
        broken = [HARD_LIMITS[k] for k in w["limits_broken"] if k in HARD_LIMITS]
        note = "%s rpm, %.1f A at the generator" % (ch.fmt(round(w["generator_rpm_peak"], -1)), w["amps_peak"])
        if broken:
            note += ". <b>Past its %s</b>" % " and ".join(broken)
        rows.append("<tr><td>%s</td><td class='n'>%.0f W</td><td class='n'>%.0f W</td><td>%s</td></tr>" % (name.capitalize(), w["average_W"], w["peak_W"], note))
    p3 = """
<div class='eyebrow'>Exhaust liner, fits, and what is still open</div>
<h2 style='border:0;margin-top:.12in'>Schwarz P acoustic liner</h2>
<div class='cols32'>
 <div>
  <p>The exhaust leaves through a window low in the back wall, runs %(len).1f in up a %(gap).2f in gap and out at the top. The far wall of the gap is the liner,
  laid out as in the thesis this follows (Swanson, 2023): a %(fs).3f in facesheet over a one-cell-deep Schwarz P core (%(cell).3f in cells, %(wall).3f in walls).
  Holes and lattice share <b>the same cell coordinates</b>: a %(endo).3f in hole on every cell centre and a %(exo).3f in hole on every corner. All %(holes)d
  were checked: %(holesok)s. One more, %(acc).2f in, on the shaft's axis lets a hex key reach the shaft screw. The bucket tone falls from %(f0).1f to %(f1).1f kHz
  as the tank empties; the corner-hole network is tuned to %(ft).2f kHz, the tone in mid-run. The lined-duct estimate reads %(db1).0f dB there, far
  outside its tested range: <b>expect of the order of 10 dB off the tone; not measured.</b></p>
 </div>
 <div class='card'><h3>Sabine estimate for the lined gap</h3>%(c5)s</div>
</div>
<h2>Fits and tolerances</h2>
<table class='data small'><thead><tr><th>Joint</th><th>Sizes</th><th>Why</th></tr></thead><tbody>%(fits)s</tbody></table>
<h2>What the specs leave open: assumed here, to ask the organisers</h2>
<div class='cols'>
 <div>
  <table class='data small'><colgroup><col style='width:30%%'><col style='width:11%%'><col style='width:11%%'><col></colgroup>
  <thead><tr><th>If instead</th><th>30 s</th><th>Best 1 s</th><th></th></tr></thead><tbody>%(whatif)s</tbody></table>
  <p class='cap'>The same motor in each row. Over %(ns)d samples of the unknowns the average runs %(a5).0f to %(a95).0f W (5%% to 95%%), median %(a50).0f.</p>
 </div>
 <div>
  <ul>
   <li><b>Is the hose fed at tank pressure, and is full pressure 200 psig or the tank's 225?</b> Assumed tank pressure, 200.</li>
   <li><b>One tank, two or three, on one hose or one each?</b> Sized for one. <b>Hose and fittings?</b> Assumed %(hose).0f ft, two quick-disconnects.</li>
   <li><b>Who brings the tube, and what bore?</b> Assumed ours: %(tube).0f in, 0.17 in bore. <b>May an engine use two outlets?</b></li>
   <li><b>Is a belt accepted as the gearbox? Does the clock start at rest</b> (assumed yes)? The two measured awards, peak and total, are separate.</li>
   <li><b>The generator's top safe speed? What does it stand on?</b></li>
   <li><b>The sheet now promises a common shaft coupling: what is it, and may a pulley still go on the generator's shaft?</b> The pulley's hub is what would change.</li>
   <li><b>A valve at the manifold, and a regulator for a first run at %(first).0f psig? May bought hardware be brought?</b></li>
  </ul>
 </div>
</div>
<div class='warn'><b>A lost belt or an open load on a full tank is the dangerous case.</b> Belt off, the rotor reaches about %(free)s rpm: %(fsr).0f%% of the print's strength
at the assumed windage, past it in %(burst).0f%% of the sample, and the housing would not hold its %(ke)s ft lbf. Load open, the generator is driven to %(ogen)s rpm and
%(ovolt).0f V. Guard the wheel's plane and the belt, fix the load leads with ring terminals, and see volts on the oscilloscope before opening the valve fully. First run:
%(first).0f psig, belt off, with a tachometer: about %(fr20)s rpm is as assumed; near %(fr20low)s rpm windage is low, and a belt lost above %(burstlow).0f psig would burst the rotor.</div>
""" % dict(fs=V["Facesheet Thickness"], cell=V["Unit Cell Size"], wall=V["TPMS Wall Thickness"], endo=V["Endo Hole Diameter"], exo=V["Exo Hole Diameter"],
           holes=F["holes"], holesok=("each opens into its own channel" if F["holes_ok"] else "SOME ARE BLOCKED"), acc=V["Liner Access Hole Diameter"],
           f0=P["bucket_pass_hz"] / 1000, f1=P["bucket_pass_end_hz"] / 1000, ft=LN["exo_resonance_hz"] / 1000,
           len=LN["liner_length"], gap=LN["duct_gap"], db1=LN["attenuation_db_at_target_loud"], c5=chart_liner(),
           fits="".join("<tr><td class='n' style='white-space:normal'>%s</td><td>%s</td><td>%s</td></tr>" % f for f in fits),
           whatif="".join(rows), ns=F["samples"], a5=F["a5"], a95=F["a95"], a50=F["a50"], d1=nice[drivers[0][0]].capitalize(), d2=nice[drivers[1][0]],
           hose=RIG["hose_length_ft"], tube=RIG["tube_length_in"], psig=RIG["charge_psig"],
           free=ch.fmt(round(P["free_run_rpm"], -2)), fsr=100 * P["free_run_stress_ratio"], burst=F["burst_all"],
           ke=ch.fmt(round(P["rotor_energy_free_run_ft_lbf"], -1)), ogen=ch.fmt(round(P["open_load_generator_rpm"], -1)), ovolt=P["open_load_volts"],
           fr20=ch.fmt(round(F["fr20"], -2)), fr20low=ch.fmt(round(F["fr20_low"], -2)), burstlow=F["burst_low"], first=F["first"])
    pages = [page(b, i + 1, 3, "Hackallax air motor · design report") for i, b in enumerate((p1, p2, p3))]
    with open(os.path.join(HERE, "report.html"), "w", encoding="utf-8") as f:
        f.write(html(title, pages))


# ---------------------------------------------------------------------------- assembly instructions
STEP_TITLES = ["Bearing A, and the shaft's flat", "Air fitting and nozzle", "Shaft, rotor and bearing B", "Cover", "Drive pulley and nut",
               "Liner and the four bolts", "Generator pulley, belt and hold-downs"]


def assembly():
    F = facts()
    bar = frac(V["Nozzle Bar Size"])
    over = CLAMP["bolt_torque_in_lbf"]
    steps = [
        ("step1", STEP_TITLES[0],
         "Press one bearing into the boss inside the housing body until it sits on the back wall. Push on its outer ring only, with the 13/16 in socket "
         "or the piece of tube, by hand or in the vice over a flat block behind the wall: the six ribs in the seat give as it goes in. Do not press the "
         "other bearing into the cover; it goes on the shaft in step 3. Cut the flat on the shoulder screw (page 1, and shaft_flat_drawing.pdf) and try the "
         "rotor and the drive pulley on it: each has a flat in its bore and slides on only when that meets the screw's. Do not ream or drill either bore: "
         "the flat in it is what drives.",
         ["Housing body (1), one bearing (9), shoulder screw (8), rotor (3), drive pulley (5)"],
         "The bearing is square in its seat, turns freely and stands %.3f in proud of its boss. The screw measures %.3f in across its flat, and the rotor and "
         "the pulley slide right along it by hand and turn on it by a degree or two, no more. Balance: put the rotor on the shoulder screw between the "
         "two bearings, rest the bearings on two level rules and let it roll. It should stop anywhere; if it always stops the same way up, scrape the "
         "backs of the low buckets until it does not." % (V["Side Clearance"], ACROSS_FLAT)),
        ("step2", STEP_TITLES[1],
         "Hold the nozzle bar in the vice and thread the push-to-connect fitting into it with sealant, two turns past hand tight (9/16 in wrench). "
         "Stand the body on its skids. Press the nozzle into its slot from the front, nose toward the chamber and notch toward the shaft, hard "
         "against the step and down onto the slot floor: four small ribs grip its sides.",
         ["Nozzle (7), push-to-connect fitting (18)"],
         "The bar's front face is flush with the body's front face to the touch (%.3f in under), the same at both ends, and never proud. The notch lines "
         "up with the bolt hole." % V["Nozzle Clamp Gap"]),
        ("step3", STEP_TITLES[2],
         "From the back, push the shoulder screw through bearing A and turn its flat uppermost. From the front, slide on the rotor with its flat face "
         "(the one without the dish) toward bearing A, turning it until the flat in its bore meets the screw's and it goes right home; then the second "
         "bearing, up against the boss on the rotor's hub. The rotor goes on only this way round: the other way its flat stops it short.",
         ["Shoulder screw (8), rotor (3), bearing (9)"],
         "The open side of the cups at the bottom faces the nozzle. A %.3f in feeler passes between the nozzle's nose and the bucket tips." % FEELER),
        ("step4", STEP_TITLES[3],
         "Push the cover over the shaft and onto bearing B, with its ear over the nozzle. Press at the boss, not the rim, by hand only (the force goes "
         "through the balls of both bearings) until the cover sits flat on the body: the ribs in its seat grip the bearing and centre the cover.",
         ["Cover (2)"],
         "The cover sits flat all round and its four holes line up with the body's. If it will not go flat, the printed lip in front of its bearing "
         "seat has sagged: trim it with the knife."),
        ("step5", STEP_TITLES[4],
         "Slide the drive pulley onto the shaft, neck first, turning it until the flat in its bore meets the screw's, through the cover until the neck "
         "meets bearing B. Look at the end of the screw's shoulder inside the pulley: it must be below the pulley's front face (%.2f in; 0.02 in at the "
         "least), or the nut would clamp the shoulder and not the stack. Then the flat washer, the lock washer and the hex nut. Hold the screw from the "
         "back with the 3/16 in hex key and tighten the nut to %.0f in lbf. Wait a quarter of an hour, tighten it to %.0f in lbf again, and put a paint "
         "line across nut, washer and pulley. The flat is what turns the pulley; the nut only keeps the stack together."
         % (V["Clamp Gap"], CLAMP["nut_torque_in_lbf"], CLAMP["nut_torque_in_lbf"]),
         ["Drive pulley (5), flat washer (10), lock washer (11), hex nut (12)"],
         "The rotor and pulley turn together, freely, and coast. Hold the pulley and push a bucket round through the exhaust window in the back wall: "
         "the rotor gives a degree or two and stops dead. The pulley's back flange clears the cover's boss by about %.2f in."
         % (V["Drive Pulley Neck Length"] - V["Bearing End Float"] - V["End Wall Thickness"])),
        ("step6", STEP_TITLES[5],
         "Hold the liner against the back of the body, perforated face toward the body, outlet slot up and foot down. Put the four bolts through from "
         "the front: cover, body, liner. The bolt beside the nozzle passes through the notch in the nozzle and locks it in. Washer under each head, "
         "washer and lock nut behind the liner. Tighten a little at a time, crosswise, to %.0f in lbf more than it takes to turn the lock nut on its "
         "thread (about %.0f in lbf on the wrench)." % (over, over + 8),
         ["Exhaust liner (4), four bolts (13), eight washers (15), four lock nuts (16)"],
         "The nozzle cannot be pulled out. The rotor still spins freely; if it drags, loosen the bolts, spin it, and tighten them again. The hex key "
         "still reaches the shaft screw through the hole in the middle of the liner."),
        (("step7", "pulleys", "stand"), STEP_TITLES[6],
         "Try the generator pulley on the generator's shaft without the key: it must slide on by hand. If not, turn the 5/8 in drill through its bore "
         "by hand and file the keyway. Drop a lock nut into each of the two pockets in the hub, nylon ring toward the shaft, and start a short screw "
         "into each. Lay the belt round the pulley, between its flanges. With the key in the shaft, uppermost, slide the pulley on with the belt hanging "
         "from it, hub outward, until the hub's end is level with the shaft's end. Tighten the screw over the key first, then the one a quarter turn "
         "round, which bears on the shaft from the flat on the hub: each to %.0f in lbf more than its lock nut's own drag. The key carries the torque; "
         "the two screws stop the pulley walking along the shaft and take up its play.</p><p>Stand the motor beside the generator on the same surface, shafts parallel, the generator on the side away from the air "
         "inlet, about 3/8 in closer than it will run. Lift the free end of the belt over the drive pulley's front flange and onto its face: both "
         "pulleys have flanges and the belt does not stretch, so it only goes on while the motor is close. Move the motor out to %.2f in between shaft "
         "centres (the motor's shaft stands %.2f in higher) and start a 1/4 in hex head screw with a washer in the middle of each skid's slot, "
         "holding the slack belt aside for the one on the generator's side."
         "</p><p>Lay the steel rule across the front faces of the two pulleys, below "
         "the nut and the hub: both faces touch it when the pulleys are in line. Slide the motor away from the generator until the belt is taut and "
         "tighten both screws from the front with the 7/16 in wrench: a flat belt needs to be much tighter than a toothed one. On a bench that cannot be "
         "drilled, close a C-clamp on the flat pad at the front end of each skid instead (%.0f in long, %s in thick); on the generator's side put the "
         "clamp's screw under the bench, because the belt passes over that pad. The generator has to be fixed down as well: its base has six %.2f in "
         "slots, %.2f in apart across the shaft. Fit the guards. Push the air tube into the fitting until it stops, and pull on it."
         % (over, V["Centre Distance"], V["Generator Drop"], V["Clamp Pad Length"], frac(V["Skid Thickness"]), V["Generator Foot Slot Width"], V["Generator Foot Spacing"]),
         ["Generator pulley (6), two short screws (14), two lock nuts (16), belt (17); hold-down screws or clamps, tube and guards (to bring)"],
         "The belt is tight enough when about %.1f lbf at the middle of one side moves it 1/8 in: that is %.0f lbf in each side, which it needs to "
         "carry the power without slipping. Turned by hand it settles on the generator pulley's crown and touches none of the four flanges. The screw or clamp of the skid on "
         "the air inlet's side holds the motor down against %.0f lbf: it must bite."
         % (DEFLECT_LBF, DRIVE["fitted_tension_lbf"], F["uplift"])),
    ]
    od_big = 2 * V["Generator Pulley Outer Radius"]
    first_bullets = (
        "<li><b>The flat on the shaft screw</b> (shaft_flat_drawing.pdf): one flat on the shoulder, from its thread end, %.2f in long (up to %.2f; bearing A runs on "
        "the rest) and deep enough that the screw measures %.3f in across it (%.3f at the least). Mill it in the vice the nozzle was cut in, or grind or file it "
        "with the hex nut run up against the shoulder: the nut guards the thread and stops the file. Break its edges.</li>"
        "<li><b>Test prints first:</b> the drive pulley (its bore is the gauge for the rotor's: it must slide along the flatted screw by hand), the front 1 in of the "
        "generator pulley's hub (bore, keyway, both nut pockets and screw holes, tried on the real shaft, key and nuts), one bearing seat, one bucket.</li>"
        % (FLAT_LEN, math.floor(FLAT_ROUND * 20) / 20, ACROSS_FLAT, ACROSS_FLAT - 0.008))
    head = """
<div class='eyebrow'>Hackallax air motor · assembly instructions · %s</div>
<h1>Seven steps, four bolts, one belt.</h1>
<p class='lede'>The shaft and rotor go together in the open body, where you can see them; then the cover, the drive pulley and the liner; then the belt to the generator.
Nothing here has been built or tested yet: speeds, forces and print times are predictions and estimates.</p>
<div class='cols'><div>%s<p class='cap'>Exploded view of the motor, laid out along the shaft. Colours match the pictures in each step.</p>
<p><b>Tools:</b> %s.</p>%s<p class='cap'>The one change to a bought part: a flat on the shoulder of the shaft screw (shaft_flat_drawing.pdf). The rotor and the drive pulley each have a matching flat in their bore, so neither can slip on the shaft.</p></div>
<div><h3>Print settings</h3>
<ul><li>PETG, 0.4 mm nozzle, Arachne walls (the default), seams set to random. Allow about a day and a half of printer time (an estimate).</li>
<li><b>Rotor and drive pulley:</b> solid, 0.1 mm layers. Rotor flat face on the bed; pulley front face on the bed, with a minimum layer time for its neck. Each upper cup roof of the rotor is a steep overhang (%.0f degrees from level): print one bucket first.</li>
<li><b>Body:</b> back face down, skids up. <b>Cover:</b> inner face down. <b>Liner:</b> back face down. <b>Generator pulley:</b> back face down. 0.2 mm layers, 4 walls, 40%% infill, no support. The largest is %.0f x %.0f mm on the bed.</li>
<li><b>Liner:</b> its core is geometry, not infill. Check the %.3f in sheets printed solid and the facesheet holes are open (clear them with the 1/16 in drill).</li></ul>
<h3>Before you start</h3>
<ul>%s
<li>The belt drives by friction. Wipe the belt and both pulley faces with alcohol, and keep oil and dust off them. The generator pulley's face (%.2f in across) should feel smooth along the belt's way: take sharp layer lines off with fine paper, the crown stays. Its front flange is coned underneath so it prints without support; trim any strings from the flanges.</li>
<li>Measure the nozzle bar: %s in within 0.003 in, both ways. The shank of a %s drill (%.4f in) should just pass the throat. Blow the bore out.</li>
<li>Check each bearing seat and the nozzle slot for strings. Do not sand the ribs. Run the 9/32 in drill through the bolt holes if a bolt will not pass.</li>
<li>Every part has to be made during the event: start the test prints first, then the rotor, the body and the liner, which are the long prints.</li></ul></div></div>
""" % (DATE, img("exploded", "Exploded view", "small", max_px=1100, ground="#F6F2EF"), "; ".join(TOOLS), sheet("shaft_flat_drawing", "The flat on the shaft screw"), V["Bucket Exit Angle"],
       body_print[0] * 25.4, body_print[1] * 25.4, V["TPMS Wall Thickness"], first_bullets, od_big, bar, THROAT_DRILL, V["Throat Diameter"])
    parts_page = ("<div class='eyebrow'>Parts</div><h2 style='border:0;margin-top:.12in'>%d parts in %d line items</h2>%s"
                  "<p class='cap'><b>%s.</b> Each sheet gives the sizes to check, the thread, the material and how many are needed. "
                  "<b>Check every bought part against its sheet before the build:</b> a washer of the wide pattern, a bearing with rubber seals or a "
                  "thin lock nut is easier to catch now than half way through.</p>"
                  "<p class='cap'><b>To bring as well, not parts of the motor:</b> %s.</p><p class='cap'><b>The organisers':</b> %s.</p>"
                  % (sum(r[3] for r in BOM), len(BOM), bom_table(), DRAWING_FILES, BRING, ORGANISERS))
    body = []
    for i, (pic, name, text, used, check) in enumerate(steps):
        captions = {"pulleys": "Above: the two pulleys and the belt alone. Their front faces are in one plane; the rule lies across them under the nut and the hub.",
                    "stand": "Above: the skids. A slot for a hold-down screw beside each gusset, and a flat pad for a C-clamp beyond it."}
        pics = "".join(img(one, name, "stepimg", max_px=900, ground="#F6F2EF") + ("<p class='cap'>%s</p>" % captions[one] if one in captions else "")
                       for one in ((pic,) if isinstance(pic, str) else pic))
        body.append("<div class='step'><div>%s</div><div><div class='num'>%d</div><h3>%s</h3><p>%s</p><p><b>Parts:</b> %s</p><p><b>Check:</b> %s</p></div></div>"
                    % (pics, i + 1, name, text, "; ".join(used), check))
    tail = """
<div class='eyebrow'>Running it</div>
<div class='warn' style='margin-top:.12in'><b>Never open the air with the belt off, the load disconnected or a guard off</b>, except for the first run below. With the belt off on a
full tank the rotor is predicted to reach about %(free)s rpm within seconds, which may be past what the print can stand, and the housing will not hold a burst.
With the load disconnected and the belt on, the generator is driven to about %(ogen)s rpm and %(ovolt).0f V, well past its ratings. Stand out of the plane of
the wheel and of the belt, wear eye and ear protection, keep a hand on the air valve.</div>
<h3>Before every run</h3>
<ul><li><b>Load:</b> ask for %(ohm)s ohm: %(wiring)s. Fix the leads with ring terminals and check from the generator's terminals that the meter reads the load, not an open circuit. Treat the terminals as live: about %(volts).0f V in the run.</li>
<li><b>Air:</b> the tube is pushed home in both fittings and holds when pulled; tie it down near the motor. Vent the line before pulling a tube out.</li>
<li><b>Belt and screws:</b> %(deflect).1f lbf at the middle of one side of the belt moves it 1/8 in, no more; the paint line on the shaft's hex nut has not moved; the four lock nuts, the two set screws and the two hold-downs (screws or clamps) are tight. The plastic creeps: check each time. The hex nut can be tightened with the liner on: the hex key goes in through the hole in its middle.</li>
<li><b>Guard:</b> 3/4 in plywood or 1/4 in polycarbonate round the plane of the wheel, 2 in wider than the housing each side, and a cover over the belt.</li>
<li><b>Start:</b> open the valve a crack and see volts on the oscilloscope before opening it fully. No volts with the wheel turning means the load is open or the belt is off: shut the air. A belt that slips is a lost load too: if the wheel's note rises while the volts fall, shut the air and tighten the belt.</li></ul>
<h3>First run</h3>
<ul><li>Belt off, %(first).0f psig only (the compressor's regulator at %(first).0f psig, or the tank charged to %(first).0f psig if the hose has no regulator), behind the guard, with a tachometer. Below about 25 psig the hose and tube leave the nozzle too little to turn the wheel.</li>
<li>About %(fr20)s rpm is as predicted. Near %(fr20low)s rpm the casing drags less than assumed: then a belt lost above %(safelow).0f psig takes the rotor past the %(limit).0f%% of its strength the design allows, and above %(burstlow).0f psig past its strength. Reprint the rotor in a stronger filament, or accept that the guard is what protects you.</li>
<li>Then belted runs at rising pressure before a full tank: <b>testing_guide.pdf</b> gives the steps, what each should read and when to stop.</li></ul>
<table class='data small' style='width:70%%'><thead><tr><th>Unloaded at %(first).0f psig, rpm</th><th>Windage coefficient</th><th>Belt off, full tank, rpm</th><th>Stress over print strength</th></tr></thead><tbody>%(windage)s</tbody></table>
<p class='cap'>What the tachometer reading of the first run says about a lost belt on a full tank (predicted). The model assumes %(vent).3f.</p>
<h3>What to expect on a full tank at %(psig).0f psig (predicted)</h3>
<ul><li>The wheel reaches about %(rpm)s rpm in %(tpk).0f s and falls to %(rpm1)s by 30 s; the generator peaks near %(grpm)s rpm, %(volts).0f V and %(amps).1f A. The exhaust blows up out of the top of the liner; frost at the nozzle is normal.</li>
<li>After each run look at the buckets and the rim through the exhaust window for cracks or rub marks, and let the drive pulley cool: print a spare.</li></ul>
""" % dict(psig=RIG["charge_psig"], free=ch.fmt(round(P["free_run_rpm"], -2)), fr20=ch.fmt(round(F["fr20"], -2)), fr20low=ch.fmt(round(F["fr20_low"], -2)),
           safelow=F["safe_low"], burstlow=F["burst_low"], limit=100 / HW["free_run_safety"], rpm=ch.fmt(round(P["speed_rpm"], -2)), rpm1=ch.fmt(round(P["speed_end_rpm"], -2)), tpk=P["peak_at_s"],
           grpm=ch.fmt(round(P["generator_rpm_peak"], -1)), volts=P["volts_peak"], amps=P["amps_peak"], ohm=ch.fmt(round(LOAD["ohm"], 2)), wiring=LOAD["wiring"],
           ogen=ch.fmt(round(P["open_load_generator_rpm"], -1)), ovolt=P["open_load_volts"], vent=F["vent"], deflect=DEFLECT_LBF, first=F["first"],
           windage="".join("<tr><td class='n'>%s</td><td>%.3f%s</td><td>%s</td><td>%.0f%%</td></tr>"
                           % (ch.fmt(round(free_run(FIRST, r["vent_coef"])[0], -2)), r["vent_coef"], " (assumed)" if abs(r["vent_coef"] - F["vent"]) < 1e-9 else "",
                              ch.fmt(round(r["free_run_rpm"], -2)), 100 * r["stress_ratio"]) for r in DOC["free_run_by_windage"]))
    name = "Hackallax air motor · assembly instructions"
    pages = [page(head, 1, 6, name), page(parts_page, 2, 6, name),
             page("<div class='eyebrow'>Steps 1 to 3</div>" + "".join(body[:3]), 3, 6, name),
             page("<div class='eyebrow'>Steps 4 to 6</div>" + "".join(body[3:6]), 4, 6, name),
             page("<div class='eyebrow'>Step 7</div>" + "".join(body[6:]), 5, 6, name),
             page(tail, 6, 6, name)]
    with open(os.path.join(HERE, "assembly_instructions.html"), "w", encoding="utf-8") as f:
        f.write(html("Hackallax air motor: assembly instructions", pages))


if __name__ == "__main__":
    write_bom()
    report()
    assembly()
    print("docs written: BOM.csv, BOM.md, report.html, assembly_instructions.html")
    print("overall size of the motor %.1f x %.1f x %.1f in" % overall)
