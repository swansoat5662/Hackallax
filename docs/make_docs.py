"""Write the bill of materials, the assembly instructions and the report.

    python docs/make_docs.py

Reads ntop/build/design.json (design and predicted performance), ntop/build/
notebook_values.json (dimensions read back from nTop), ntop/build/material.json (printed
volume of each part, measured in nTop), ntop/build/audit.json and liner_check.json (the
interference, clearance and liner-hole checks) and the Dakota tables in dakota/.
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
FREE = DOC["no_runaway_limit"]            # the same rounding and polish, without the lost-brake limit
VERIFY = json.load(open(os.path.join(ROOT, "ntop", "build", "verify.json")))
AUDIT = json.load(open(os.path.join(ROOT, "ntop", "build", "audit.json")))
LINER_CHECK = json.load(open(os.path.join(ROOT, "ntop", "build", "liner_check.json")))
LHS = read_table(os.path.join(ROOT, "dakota", "lhs.dat"))
MOGA = read_table(os.path.join(ROOT, "dakota", "moga.dat"))
ROBUST = read_table(os.path.join(ROOT, "dakota", "robust.dat"))
RIG, HW = params.RIG, params.HW
MAT = json.load(open(os.path.join(ROOT, "ntop", "build", "material.json")))
DATE = "1 December 2026"

Ro, back, hc, ground = V["Housing Outer Radius"], V["Back Face Offset"], V["Chamber Half Width"], V["Ground Z"]
tip, width = V["Tip Radius"], V["Rotor Width"]
boss = V["Hub Boss Height"]
nozzle_len = V["Nozzle Inlet X"] - V["Nozzle Exit X"]
liner_depth = V["Liner Back Y"] - back
front = V["Coupling Nut Start Y"] + V["Coupling Nut Length"]      # end of the coupling nut
# the motor alone: air fitting to the far side, bolt ends to coupling nut, ground to the top
overall = (Ro + V["Fitting End X"], front - V["Bolt End Y"], Ro - ground)
body_print = (2 * Ro, Ro - ground, back + V["Skid Front Y"])       # the largest print: on the bed, and its height
big_dia = 2 * V["Generator Pulley Outer Radius"]
KG = 0.453592
TEETH = (int(V["Drive Pulley Teeth"]), int(V["Generator Pulley Teeth"]))
PRINTED = ("Housing Body", "Housing Cover", "Rotor", "Exhaust Liner", "Drive Pulley", "Generator Pulley")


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
    (1, "Housing body with skids", "%.2f in diameter x %.2f in deep; skids %.2f in long" % (2 * Ro, back + hc, body_print[2]), 1, "FDM print, PETG, no support, back face on the bed"),
    (2, "Housing cover", "%.2f in diameter x %.2f in, %.2f in bearing boss" % (2 * Ro, V["End Wall Thickness"], V["Cover Boss Y"] - V["Cover Front Y"]), 1, "FDM print, PETG, no support, inner face on the bed"),
    (3, "Rotor, %d buckets" % V["Bucket Count"], "%.2f in diameter x %.2f in" % (2 * tip, width + boss), 1, "FDM print, PETG, solid, 0.1 mm layers, flat face on the bed"),
    (4, "Exhaust liner, Schwarz P core", "%.2f in diameter x %.2f in" % (2 * Ro, liner_depth), 1, "FDM print, PETG, no support, back face on the bed"),
    (5, "Drive pulley, %d teeth, HTD 5M" % TEETH[0], "%.2f in over the flanges x %.2f in long, 3/8 in bore" % (2 * V["Drive Pulley Flange Radius"], V["Drive Pulley Length"]), 1,
     "FDM print, PETG, solid, 0.1 mm layers, no support, front face on the bed"),
    (6, "Generator pulley, %d teeth, HTD 5M" % TEETH[1], "%.2f in diameter x %.2f in long, %s in bore with %s in keyway" % (big_dia, V["Pulley Face Width"] + V["Pulley Hub Extension"], frac(V["Generator Shaft Diameter"]), frac(V["Generator Key Size"])), 1,
     "FDM print, PETG, 4 walls, 40% infill, no support, back face on the bed"),
    (7, "Nozzle", "%s in square x %.2f in, 1/4-18 NPT inlet, %.4f in throat" % (frac(V["Nozzle Bar Size"]), nozzle_len, V["Throat Diameter"]), 1, "Machined, 6061-T6 cold finished bar, 3 axis mill, see nozzle_drawing.pdf"),
    (8, "Shoulder screw (the shaft), alloy steel", "%s in shoulder x %s in long, 5/16-18 thread" % (frac(V["Shaft Diameter"]), frac(V["Shoulder Length"])), 1, "Purchased"),
    (9, "Ball bearing R6-2Z, shielded", "3/8 x 7/8 x 9/32 in", 2, "Purchased"),
    (10, "Flat washer, 5/16, narrow (AN960-516)", "0.328 ID x %.3f OD x %.3f in" % (V["Shaft Washer Diameter"], V["Shaft Washer Thickness"]), 1, "Purchased"),
    (11, "Split lock washer, 5/16", "0.322 ID x %.3f OD x %.3f in" % (V["Shaft Lock Washer Diameter"], V["Shaft Lock Washer Thickness"]), 1, "Purchased"),
    (12, "Coupling nut, 5/16-18", "%s in hex x %s in long" % (frac(V["Coupling Nut Width"]), frac(V["Coupling Nut Length"])), 1, "Purchased. Check the hex: 7/16 in ones are sold too"),
    (13, "Hex head cap screw, 1/4-20, grade 5", "%s in long" % frac(V["Bolt Length"]), 4, "Purchased. Housing bolts"),
    (14, "Hex head cap screw, 1/4-20, grade 5, full thread", "%s in long" % frac(V["Set Screw Length"]), 1, "Purchased. Set screw of the generator pulley"),
    (15, "Flat washer, 1/4 SAE", "0.281 ID x %.3f OD x %.3f in" % (V["Washer Outer Diameter"], V["Washer Thickness"]), 8, "Purchased"),
    (16, "Lock nut, nylon insert, 1/4-20", "7/16 in hex x %s in" % frac(V["Nut Height"]), 5, "Purchased. Four on the housing bolts, one captive in the generator pulley"),
    (17, "Timing belt, HTD 5M, closed loop", "%d mm long (%d teeth) x %d mm wide" % (DRIVE["belt_length_mm"], DRIVE["belt_teeth"], DRIVE["width_mm"]), 1, "Purchased. Neoprene with glass cords, or polyurethane with steel cords"),
    (18, "Push-to-connect fitting, straight", "1/4 in tube x 1/4 NPT male", 1, "Purchased. Rated for 200 psi or more"),
]
N_PRINTED = 6
TOOLS = ["two 7/16 in wrenches", "3/16 in hex key", "1/2 in wrench", "9/16 in wrench", "%s in wrench" % frac(V["Nozzle Bar Size"]), "vice", "3/8 in reamer",
         "torque driver (10 to 20 in lbf)", "0.030 in feeler gauge", "12 in straightedge", "%s drill (its shank is the pin gauge for the throat)" % THROAT_DRILL]
NOT_SUPPLIED = ("the organisers' generator (Baldor CDP3450) with its 3/16 in key, the load resistors and the 1/4 in air tube from their manifold; "
                "thread sealant; two 1/4 in screws or clamps to hold the skids down; a guard round the plane of the wheel and over the belt; "
                "a tachometer for the first run; eye and ear protection")


def write_bom():
    with open(os.path.join(HERE, "BOM.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Item", "Description", "Size", "Quantity", "Source"])
        w.writerows(BOM)
    lines = ["# Bill of materials", "",
             "Hackallax air motor with its belt drive. %d parts in %d line items: %d printed, 1 machined, %d purchased."
             % (sum(r[3] for r in BOM), len(BOM), N_PRINTED, sum(r[3] for r in BOM[N_PRINTED + 1:])), "",
             "| Item | Description | Size | Qty | Source |", "| --- | --- | --- | --- | --- |"]
    lines += ["| %d | %s | %s | %d | %s |" % r for r in BOM]
    lines += ["", "Printed plastic: %.1f in3 in all, %.2f lb (%.0f g) of PETG if every part is printed solid. Largest print: the housing body, "
              "%.1f x %.1f in on the bed and %.1f in tall (%.0f x %.0f x %.0f mm)."
              % (MAT["total_in3"], MAT["total_g"] / 453.592, MAT["total_g"], body_print[0], body_print[1], body_print[2],
                 body_print[0] * 25.4, body_print[1] * 25.4, body_print[2] * 25.4), "",
              "Load resistor to ask the organisers for: %s ohm (%s)." % (ch.fmt(LOAD["ohm"]), LOAD["wiring"]), "",
              "Not part of the motor: " + NOT_SUPPLIED + ".", "",
              "Tools: " + "; ".join(TOOLS) + "."]
    with open(os.path.join(HERE, "BOM.md"), "w") as f:
        f.write("\n".join(lines) + "\n")


def bom_table(cols=("Item", "Description", "Size", "Qty", "Source")):
    rows = "".join("<tr><td class='n'>%d</td><td>%s</td><td>%s</td><td class='n'>%d</td><td>%s</td></tr>" % r for r in BOM)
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


LIMIT_NAMES = {"g_runaway": "Free run past the print's strength", "g_count": "Too few buckets for the jet", "g_spacing": "Buckets too close at the root",
               "g_stress": "Stress at running speed", "g_bearing": "Bearing speed", "g_expansion": "Nozzle over-expanded", "g_cup_span": "Cup too wide to print",
               "g_web": "Web thicker than the rotor", "g_gen_speed": "Generator over speed", "g_gen_current": "Generator over current"}


def chart_limits():
    """Share of the Latin hypercube samples that break each limit: bars from a common baseline."""
    rows = sorted(((LIMIT_NAMES[k], 100.0 * sum(r[k] > 1.0 for r in LHS) / len(LHS)) for k in LIMIT_NAMES if k in LHS[0]), key=lambda r: -r[1])
    rows = [r for r in rows if r[1] >= 0.5][:8]
    w, row_h, label_w = 360, 17, 178
    h = row_h * len(rows) + 8
    full = w - label_w - 44
    out = ['<svg viewBox="0 0 %d %d" width="100%%" role="img" style="%s">' % (w, h, ch.FONT)]
    out.append('<line x1="%.1f" y1="2" x2="%.1f" y2="%d" stroke="%s" stroke-width="1"/>' % (label_w, label_w, h - 4, ch.MUTED))
    for i, (label, v) in enumerate(rows):
        y = 4 + i * row_h
        length = max(v / 100.0 * full, 1.0)
        r = min(4, length / 2)
        d = "M%.1f,%.1f h%.1f a%.1f,%.1f 0 0 1 %.1f,%.1f v%.1f a%.1f,%.1f 0 0 1 -%.1f,%.1f h-%.1f Z" % (label_w, y, length - r, r, r, r, r, 11 - 2 * r, r, r, r, r, length - r)
        out.append('<path d="%s" fill="%s"><title>%s: %.0f%% of samples</title></path>' % (d, ch.BLUE, label, v))
        out.append('<text x="%.1f" y="%.1f" text-anchor="end" font-size="10" fill="%s">%s</text>' % (label_w - 8, y + 9, ch.INK, label))
        out.append('<text x="%.1f" y="%.1f" font-size="9.5" fill="%s">%.0f%%</text>' % (label_w + length + 5, y + 9, ch.MUTED, v))
    out.append("</svg>")
    return "".join(out)


def chart_run():
    tr = P["trace"]                                  # time s, engine rpm, shaft hp, load W, tank psig
    p = ch.Plot(360, 134, (0, RIG["test_seconds"]), (0, max(t[3] for t in tr) * 1.2), "Time from opening the air, s", "Power in the load, W")
    p.axes()
    p.line([(t[0], t[3]) for t in tr], wash=True)
    t_pk = P["peak_at_s"]
    p.marker(t_pk, max(t[3] for t in tr), "best second: %.0f W" % P["peak_W"], dx=10, dy=-4)
    p.label(RIG["test_seconds"], tr[-1][3], "%.0f W" % tr[-1][3], dx=-4, dy=-8, anchor="end")
    return p.svg()


def chart_pressure():
    tr = P["trace"]
    k = P["pressure_recovery"]
    amb = RIG["ambient_psia"]
    top = RIG["charge_psig"] * 1.12
    p = ch.Plot(360, 134, (0, RIG["test_seconds"]), (0, top), "Time from opening the air, s", "Pressure, psig")
    p.axes()
    p.line([(t[0], t[4]) for t in tr], ch.GREY, 2, dash="4 3")
    p.line([(t[0], k * (t[4] + amb) - amb) for t in tr], ch.BLUE, 2)
    p.label(RIG["test_seconds"], tr[-1][4], "%.0f" % tr[-1][4], dx=-4, dy=-7, anchor="end")
    p.label(RIG["test_seconds"], k * (tr[-1][4] + amb) - amb, "%.0f" % (k * (tr[-1][4] + amb) - amb), dx=-4, dy=-7, anchor="end")
    p.legend([("in the tank", "dash", ch.GREY), ("at the nozzle", "line", ch.BLUE)], x=p.x(10), y=p.y(150))
    return p.svg()


def chart_robust():
    vals = sorted(r["average_W"] for r in ROBUST)
    lo, hi = math.floor(vals[0] / 50) * 50, math.ceil(vals[-1] / 50) * 50
    nb = 16
    step = (hi - lo) / nb
    counts = [0] * nb
    for v in vals:
        counts[min(int((v - lo) / step), nb - 1)] += 1
    p = ch.Plot(360, 150, (lo, hi), (0, max(counts) * 1.25), "30 s average in the load, W", "Samples of %d" % len(vals))
    p.axes()
    for i, c in enumerate(counts):
        x0, x1 = p.x(lo + i * step) + 1, p.x(lo + (i + 1) * step) - 1
        y0, y1 = p.y(0), p.y(c)
        r = max(min(3, (y0 - y1) / 2), 0.0)
        if c:
            p.parts.append('<path d="M%.1f,%.1f V%.1f a%.1f,%.1f 0 0 1 %.1f,-%.1f H%.1f a%.1f,%.1f 0 0 1 %.1f,%.1f V%.1f Z" fill="%s"><title>%.0f to %.0f W: %d samples</title></path>'
                           % (x0, y0, y1 + r, r, r, r, r, x1 - r, r, r, r, r, y0, ch.BLUE, lo + i * step, lo + (i + 1) * step, c))
    n = len(vals)
    for q, lab in ((n // 20, "5%"), (n // 2, "median"), (n - n // 20 - 1, "95%")):
        p.vline(vals[q], "%s %.0f" % (lab, vals[q]))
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


def facts():
    """Numbers both documents quote, worked out once."""
    ra = sorted(r["average_W"] for r in ROBUST)
    rp = sorted(r["peak_W"] for r in ROBUST)
    n = len(ra)
    low = params.UNCERTAIN["vent_coef"][0]
    rel = (P["jet_speed_ft_s"] - P["bucket_speed_ft_s"]) * 0.3048
    t_rel = (P["jet_temp_F"] - 32) / 1.8 + 273.15 + rel * rel / (2 * 1004.7)
    gap = min(V["Side Clearance"], V["Tip Clearance"])
    return dict(
        a5=ra[n // 20], a50=ra[n // 2], a95=ra[-n // 20], p5=rp[n // 20], p50=rp[n // 2], p95=rp[-n // 20], samples=n,
        burst_all=100.0 * sum(r["free_run_stress_ratio"] > 1 for r in ROBUST) / n,
        fr20=free_run(20.0)[0], fr20_low=free_run(20.0, low)[0],
        safe=safe_unloaded_psig(None), safe_low=safe_unloaded_psig(low),
        bucket_F=(t_rel - 273.15) * 1.8 + 32,
        pairs=AUDIT["pairs"], press=len(AUDIT["press_fits_found"]), audit_ok=AUDIT["ok"], envelope=gap - 0.005,
        holes=LINER_CHECK["endo_holes"] + LINER_CHECK["exo_holes"], holes_ok=LINER_CHECK["all_holes_open"],
        wall_min=LINER_CHECK["wall_thickness_min_in"], open_area=LINER_CHECK["open_area_pct_of_lined_area"],
        checks=NB["design_checks"],
    )


def report():
    title = "Hackallax air motor: design report"
    F = facts()
    ok = [r for r in LHS if feasible(r)]
    drivers = sorted(((k, ch.spearman([r[k] for r in ROBUST], [r["average_W"] for r in ROBUST])) for k in params.UNCERTAIN), key=lambda t: -abs(t[1]))
    nice = {"charge_psig": "how full the tank is", "blowdown_exponent": "how much the tank cools as it empties", "outlet_dia": "the compressor's outlet",
            "coupler_dia": "the quick-disconnects", "hose_length_ft": "hose length", "tube_length_in": "tube length", "tube_id": "tube bore",
            "noload_factor": "the generator's own drag", "belt_efficiency": "belt loss", "nozzle_cv": "nozzle velocity coefficient",
            "nozzle_cd": "nozzle discharge coefficient", "bucket_k": "bucket friction", "vent_coef": "bucket windage", "bearing_drag_in_lbf": "bearing drag",
            "splitter_loss": "splitter loss", "disc_cm": "disc friction", "exhaust_k": "exhaust loss", "strength_psi": "print strength"}
    bar = frac(V["Nozzle Bar Size"])
    spec_rows = [
        ("Runs on pressurized air for a 30 s timed run", "A single-jet Pelton air turbine; the model runs the 30 s from rest."),
        ("One Husky C202H tank (possibly two or three), charged to full pressure, compressor off",
         "Sized for one 20 gal tank from %.0f psig, the compressor's cut-out. The run takes %.0f%% of its air and leaves it at %.0f psig."
         % (RIG["charge_psig"], 100 * P["air_used_fraction"], P["tank_end_psig"])),
        ("1/4 in shop hose, quick-disconnects, a manifold, then 1/4 in OD push-to-connect tubing",
         "A push-to-connect fitting in the nozzle's 1/4-18 NPT inlet. The path is modelled: %.0f%% of the tank's pressure reaches the nozzle." % (100 * P["pressure_recovery"])),
        ("Drives one of four DC motors as a generator; a gearbox is allowed",
         "The 1 hp Baldor CDP3450 through a %d:%d timing belt. It turns at up to %s rpm and %.1f A, inside its 2,500 rpm and 9.7 A ratings."
         % (TEETH[1], TEETH[0], ch.fmt(round(P["generator_rpm_peak"], -1)), P["amps_peak"])),
        ("Score: power in the load resistor (V&sup2;/R), 30 s average and best 1 s",
         "Optimised on both together: <b>%.0f W average, %.0f W best second.</b>" % (P["average_W"], P["peak_W"])),
        ("Load bank: 6 x 1, 4 x 10 and 2 x 33 ohm, 1,000 W each", "%s ohm: %s. At most %.0f W in any one resistor." % (ch.fmt(LOAD["ohm"]), LOAD["wiring"], LOAD["worst_resistor_W"])),
        ("Coupling made for the generator's shaft: 0.6245 to 0.6250 in, 2.06 in long, 3/16 in key",
         "A printed pulley bored %.3f in with a keyway; a set screw in a captive lock nut bears on the key." % (V["Generator Shaft Diameter"] + V["Pulley Bore Clearance"])),
        ("Shaft centre 3.44 to 3.50 in above the generator's feet",
         "With a belt the two shafts need not be level: the motor's is %.2f in higher, and the shafts are %.2f in apart." % (V["Generator Drop"], V["Centre Distance"])),
    ]
    p1 = """
<div class='eyebrow'>Hackallax air motor · design report · %(date)s</div>
<h1>A single-jet Pelton air turbine,<br>belted to the 1 hp generator.</h1>
<p class='lede'>Six printed parts, one machined nozzle, one timing belt and standard inch hardware. A compressed air jet drives %(an1)s %(n)d bucket printed
rotor inside a round housing %(dia).1f in across; %(an2)s %(t2)d:%(t1)d belt turns the organisers' generator. Sized for their rig as given on %(date)s.
Nothing has been built or tested yet: every number is a prediction, and what the specs leave open is assumed and listed on page 3.</p>
<div class='tiles'>
 <div class='tile'><div class='k'>30 s average</div><div class='v'>%(avg).0f W</div><div class='u'>in the load resistor; %(a50).0f W at the sample median</div></div>
 <div class='tile'><div class='k'>Best second</div><div class='v'>%(peak).0f W</div><div class='u'>%(volts).0f V and %(amps).1f A into %(ohm)s ohm, %(tpk).0f s in</div></div>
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
  <p class='cap'>Belted to the generator (grey, the organisers'), which stands beside it. The belt is HTD 5M, %(blen)d mm.</p>
 </div>
 <div>
  %(section)s
  <p class='cap'>Section through the jet: air enters at Mach %(mach).1f, drives the buckets, leaves by the window behind them.</p>
 </div>
</div>
<h2>The organisers' specs, and what the design does with each</h2>
<table class='data small'><colgroup><col style='width:40%%'><col></colgroup>
<thead><tr><th>Spec (1 Dec 2026)</th><th>This design</th></tr></thead><tbody>%(specs)s</tbody></table>
<h2>How it goes together</h2>
<div class='cols'>
 <div><p><b>Shaft:</b> a 3/8 x %(sh)s in shoulder screw. Its coupling nut clamps bearing, rotor, bearing and drive pulley against the screw head; friction
 in that stack carries the torque, and the rotor turns the way that tightens the nut. Housing, nozzle and liner are laid out as before.</p></div>
 <div><p><b>Drive:</b> a %(t1)d tooth printed pulley on the shaft and %(an2)s %(t2)d tooth one keyed to the generator. The belt pulls %(pull).0f lbf, so the
 skids must be held down. <b>Printing:</b> all flat on the bed, no support, largest %(bx).0f x %(bz).0f mm; %(plastic).0f g of PETG if solid.</p></div>
</div>
""" % dict(date=DATE, n=V["Bucket Count"], dia=2 * Ro, t1=TEETH[0], t2=TEETH[1], bar=bar, an1=an(V["Bucket Count"]), an2=an(TEETH[1]),
           avg=P["average_W"], peak=P["peak_W"], a50=F["a50"], volts=P["volts_peak"], amps=P["amps_peak"], ohm=ch.fmt(LOAD["ohm"]), tpk=P["peak_at_s"],
           rpm=ch.fmt(round(P["speed_rpm"], -2)), grpm=ch.fmt(round(P["generator_rpm_peak"], -1)), p0=RIG["charge_psig"], p1=P["tank_end_psig"],
           hero=img("hero", "The motor from the front", "p1s", max_px=800, ground="#F6F2EF"), drive=img("drive", "Motor, belt and generator", "p1s", max_px=1000, ground="#F6F2EF"),
           section=img("section_jet", "Section through the jet", "p1s", max_px=900, ground="#F6F2EF"), mach=P["exit_mach"], blen=DRIVE["belt_length_mm"],
           specs="".join("<tr><td>%s</td><td>%s</td></tr>" % r for r in spec_rows),
           sh=frac(V["Shoulder Length"]), pull=DRIVE["shaft_load_lbf"], bx=body_print[0] * 25.4, bz=body_print[1] * 25.4, plastic=MAT["total_g"])

    shaft_w = P["peak_power_W"]
    margins = [
        ("Where the power goes, best second", "%s W at the shaft" % ch.fmt(round(shaft_w, -1)),
         "belt %s W, the generator's own drag %s W, its winding %s W, load %s W"
         % (ch.fmt(round(P["belt_loss_W_peak"])), ch.fmt(round(P["generator_friction_W_peak"])), ch.fmt(round(P["winding_loss_W_peak"])), ch.fmt(round(P["peak_W"])))),
        ("Rotor stress at the top speed of the run", "%s psi" % ch.fmt(P["stress_psi"]), "%s psi allowed (PETG, safety factor %.1f)" % (ch.fmt(P["allowable_psi"]), HW["burst_safety"])),
        ("Rotor if the belt or the load is lost", "%s rpm free run" % ch.fmt(round(P["free_run_rpm"], -2)),
         "tank full: %.0f%% of print strength at nominal windage; past it in %.0f%% of samples"
         % (100 * P["free_run_stress_ratio"], F["burst_all"])),
        ("Generator", "%s rpm, %.1f A" % (ch.fmt(round(P["generator_rpm_peak"], -1)), P["amps_peak"]), "rated %s rpm and %.1f A continuous" % (ch.fmt(GEN["rated_rpm"]), GEN["cont_A"])),
        ("Belt", "%.0f m/s, %.0f lbf" % (DRIVE["belt_speed_m_s"], DRIVE["belt_pull_lbf"]), "%.1f teeth in mesh on the small pulley; shaft load %.0f lbf, %.2f in out from bearing B"
         % (DRIVE["teeth_in_mesh"], DRIVE["shaft_load_lbf"], DRIVE["overhang"])),
        ("Exhaust back pressure", "%.2f psi" % P["back_pressure_psi"], "tank full; %.0f ft/s at the liner outlet, the smallest section" % P["duct_speed_ft_s"]),
        ("Fits and clearances in nTop", "clean" if F["audit_ok"] and VERIFY["all_clear"] else "NOT CLEAN",
         "%d part pairs intersected: only the %d press fits overlap; %d checks pass"
         % (F["pairs"], F["press"], F["checks"])),
    ]
    p2 = """
<div class='eyebrow'>Sizing</div>
<h2 style='border:0;margin-top:.12in'>The model</h2>
<p>An analytical model runs the 30 s from rest (<b>model/turbine.py</b>, <b>supply.py</b>). A %(gal).0f gal tank at %(psig).0f psig blows down with the compressor
off, cooling as it empties. The outlet, two quick-disconnects, %(hose).0f ft of 1/4 in hose and %(tube).0f in of 0.17 in bore tube are an orifice-and-friction path:
with this nozzle <b>%(k).0f%% of the tank's pressure reaches the throat</b>. The nozzle is choked and isentropic with a velocity coefficient. Bucket force is the Pelton
momentum change with losses for bucket width and count, lip cutting and the printed splitter; windage, disc and bearing drag come off the shaft. The belt
loses %(belt).0f%%. The generator's voltage follows its speed, its current follows the voltage, its torque the current; only V&sup2;/R in the resistor is scored.</p>
<h2>Dakota: sample, then optimise</h2>
<div class='cols'>
 <div class='card'><h3>1,000 Latin hypercube samples, nine variables</h3>%(c1)s
  <p class='cap'>Only %(nok)d of 1,000 samples meet every limit. The two scores rise together: there is little to trade between them.</p></div>
 <div class='card'><h3>Which limit a sample breaks (share of the 1,000)</h3>%(c2)s
  <p class='cap'>A sample can break several. On a 200 psig tank almost any wheel that makes power would overspeed if its load were lost.</p></div>
</div>
<p>A multi-objective genetic algorithm (Dakota MOGA, %(evals)s evaluations, started from the best samples) maximised the two scores together under %(nlim)d
limits. Its front is narrow: %(front)s. Its middle point was rounded to drill sizes, whole pulley teeth and a load the resistor bank can make, then polished on that grid.
<b>One limit sets the size:</b> if the belt or the load is lost on a full tank, the rotor at its free-run speed must stay a factor %(frs).2f below the print's
strength. Without it the optimum is a %(freedia).1f in wheel scoring %(freeavg).0f W and %(freepk).0f W that would reach %(freerpm)s rpm unloaded against a burst
estimate of %(freeburst)s rpm. With it: %(avg).0f W and %(peak).0f W, so %(cost).0f%% of the score is the price of surviving a lost load.</p>
<div class='cols'>
 <div class='card'><h3>The run: power in the load resistor</h3>%(c3)s
  <p class='cap'>The wheel is at speed in about %(tpk).0f s; then the power falls with the tank. %(ek).1f kJ reaches the resistor in 30 s.</p></div>
 <div class='card'><h3>Pressure through the run</h3>%(c4)s
  <p class='cap'>The hose and tube cost almost half the pressure at this flow (%(flow).0f SCFM at the start). A shorter hose or a second tube would raise both scores.</p></div>
</div>
<h2>Margins at the chosen design</h2>
<table class='data'><colgroup><col style='width:29%%'><col style='width:19%%'><col></colgroup><thead><tr><th>Check</th><th>Value</th><th>Limit or note</th></tr></thead><tbody>%(margins)s</tbody></table>
""" % dict(gal=RIG["tank_gal"], psig=RIG["charge_psig"], hose=RIG["hose_length_ft"], tube=RIG["tube_length_in"], k=100 * P["pressure_recovery"],
           belt=100 * (1 - P["drive_efficiency"]), c1=chart_design_space(), c2=chart_limits(),
           nok=len(ok), evals=ch.fmt(CHOSEN["evaluations"]), nlim=len([k for k in P if k.startswith("g_")]),
           front="%d points from %.0f to %.0f W average and %.0f to %.0f W best second" % (
               len(CHOSEN["pareto"]), min(r["average_W"] for r in CHOSEN["pareto"]), max(r["average_W"] for r in CHOSEN["pareto"]),
               min(r["peak_W"] for r in CHOSEN["pareto"]), max(r["peak_W"] for r in CHOSEN["pareto"])),
           frs=HW["free_run_safety"], avg=P["average_W"], peak=P["peak_W"],
           cost=100 * (1 - P["average_W"] / FREE["average_W"]), freeavg=FREE["average_W"], freepk=FREE["peak_W"], freedia=2 * FREE["tip_radius"],
           freerpm=ch.fmt(round(FREE["free_run_rpm"], -2)), freeburst=ch.fmt(round(FREE["burst_rpm"], -2)),
           c3=chart_run(), c4=chart_pressure(), tpk=P["peak_at_s"], ek=P["energy_load_J"] / 1000, flow=P["flow_scfm"],
           margins="".join("<tr><td>%s</td><td class='n'>%s</td><td>%s</td></tr>" % m for m in margins))

    fits = [
        ("Bearing in printed seat", "0.875 in bearing, %.3f in seat, %d crush ribs %.3f in proud of the bearing a side" % (2 * V["Seat Radius"], V["Crush Rib Count"], V["Crush Rib Interference"] / 2),
         "Grips if the seat prints 0.004 in large, clears between the ribs if it prints 0.004 in small."),
        ("Bearings, rotor and drive pulley on the shaft", "0.3750 in bores on a 0.371 to 0.373 in shoulder; rotor and pulley bores printed %.3f in under, then reamed" % V["Bore Ream Allowance"],
         "Slip fits, clamped endwise by the nut over a lock washer; the shoulder stops %.2f in short of the pulley's face." % V["Clamp Gap"]),
        ("Drive pulley through the cover", "%.3f in neck in a %.2f in opening; %.3f in from the bearing boss" % (2 * V["Hub Boss Radius"], V["Shaft Opening Diameter"], V["Drive Pulley Neck Length"] - V["Bearing End Float"] - V["End Wall Thickness"]),
         "The neck bears on the inner race of bearing B only."),
        ("Belt on its pulleys", "grooves %.3f in larger than the belt teeth all round; faces %.2f in wider than the belt each side" % (V["Groove Clearance"], V["Pulley Face Margin"]),
         "The tooth form is drawn round: try the belt on a printed pulley before the day."),
        ("Generator pulley on its shaft", "bore %.3f in on a 0.6245 to 0.6250 in shaft; keyway %.3f in for the 3/16 in key" % (V["Generator Shaft Diameter"] + V["Pulley Bore Clearance"], V["Generator Key Size"] + V["Pulley Bore Clearance"]),
         "A sliding fit. The set screw bears on the key, in a captive lock nut."),
        ("Rotor in casing", "%.2f in at the tips, %.3f in beside rim and buckets" % (V["Tip Clearance"], V["Side Clearance"]), "Several print tolerances, small enough to limit windage."),
        ("Nozzle in slot", "%s in bar on the slot floor, %.3f in under the cover, four ribs at %.3f in a side" % (bar, V["Nozzle Clamp Gap"], V["Crush Rib Interference"] / 2),
         "Floor, lower wall and shoulder are datums A, B, C. The cover's ear and one bolt hold the bar down."),
    ]
    whatif = "".join("<tr><td>%s</td><td class='n'>%.0f W</td><td class='n'>%.0f W</td><td>%s rpm, tank ends at %.0f psig</td></tr>"
                     % (name.capitalize(), w["average_W"], w["peak_W"], ch.fmt(round(w["speed_rpm"], -2)), w["tank_end_psig"]) for name, w in WHATIF.items())
    p3 = """
<div class='eyebrow'>Exhaust liner, fits, and what is still open</div>
<h2 style='border:0;margin-top:.12in'>Schwarz P acoustic liner</h2>
<div class='cols'>
 <div>
  <p>The exhaust leaves through a window low in the back wall, runs %(len).1f in up a %(gap).2f in gap and out at the top. The far wall of the gap is the liner,
  laid out as in the thesis this follows (Swanson, 2023): a %(fs).3f in facesheet over a one-cell-deep Schwarz P core (%(cell).3f in cells, %(wall).3f in walls).
  Holes and lattice share <b>the same cell coordinates</b>: a %(endo).3f in hole on every cell centre and a %(exo).3f in hole on every corner. All %(holes)d
  were checked: %(holesok)s. The wheel slows as the tank empties, so the bucket tone falls from %(f0).1f to %(f1).1f kHz through the run; the liner is tuned
  to the middle, %(ft).1f kHz, and keeps half its peak from %(blo).1f to %(bhi).1f kHz. The lined-duct estimate reads %(db1).0f dB at that tone, far outside
  its tested range: <b>expect of the order of 10 dB off the tone; not measured.</b></p>
 </div>
 <div class='card'><h3>Sabine estimate for the lined gap</h3>%(c5)s</div>
</div>
<h2>Fits and tolerances</h2>
<table class='data small'><thead><tr><th>Joint</th><th>Sizes</th><th>Why</th></tr></thead><tbody>%(fits)s</tbody></table>
<h2>What the specs leave open: assumed here, to ask the organisers</h2>
<div class='cols'>
 <div>
  <table class='data small'><colgroup><col style='width:33%%'><col style='width:14%%'><col style='width:14%%'><col></colgroup>
  <thead><tr><th>If instead</th><th>30 s</th><th>Best 1 s</th><th></th></tr></thead><tbody>%(whatif)s</tbody></table>
  <p class='cap'>The same motor, belt and resistor in each row. Over %(ns)d samples of the unknowns the average runs %(a5).0f to %(a95).0f W (5%% to 95%%), median %(a50).0f:
  the nominal case is near the top because it assumes a full tank and a 25 ft hose. %(d1)s and %(d2)s move it most.</p>
 </div>
 <div>
  <ul>
   <li><b>Is the hose fed at tank pressure?</b> Assumed yes. Through a regulator the scores fall as the table shows.</li>
   <li><b>One tank, two or three?</b> Sized for one. <b>Hose length and fittings?</b> Assumed %(hose).0f ft, two quick-disconnects, %(tube).0f in of tube.</li>
   <li><b>May an engine use two manifold outlets?</b> The 1/4 in tube is the narrowest part of the path.</li>
   <li><b>Does the clock start with the engine at rest?</b> Assumed yes. <b>How are the two scores weighed?</b> Assumed equally.</li>
   <li><b>What does the generator stand on, and how may the motor be fixed?</b> The belt pulls them together with %(pull).0f lbf.</li>
  </ul>
 </div>
</div>
<div class='warn'><b>A lost belt or an open load on a full tank is a burst case.</b> Unloaded at %(psig).0f psig the rotor reaches about %(free)s rpm: %(fsr).0f%% of the
print's strength at the assumed windage, past it in %(burst).0f%% of the uncertainty sample, and the housing would not hold its %(ke)s ft lbf. Guard the wheel's plane and
the belt, stay out of that plane, check the load is connected before the air goes on, keep a hand on the valve. First run: regulator at 20 psig, belt off, with a
tachometer: about %(fr20)s rpm means windage is as assumed; near %(fr20low)s rpm it is low, and then never unloaded above %(safelow).0f psig. Hold the skids down.</div>
""" % dict(fs=V["Facesheet Thickness"], cell=V["Unit Cell Size"], wall=V["TPMS Wall Thickness"], endo=V["Endo Hole Diameter"], exo=V["Exo Hole Diameter"],
           holes=F["holes"], holesok=("each opens into its own channel" if F["holes_ok"] else "SOME ARE BLOCKED"),
           f0=P["bucket_pass_hz"] / 1000, f1=P["bucket_pass_end_hz"] / 1000, ft=LN["target_hz"] / 1000,
           blo=LN["band_low_hz"] / 1000, bhi=LN["band_high_hz"] / 1000,
           len=LN["liner_length"], gap=LN["duct_gap"], db1=LN["attenuation_db_at_target_loud"], c5=chart_liner(),
           fits="".join("<tr><td class='n' style='white-space:normal'>%s</td><td>%s</td><td>%s</td></tr>" % f for f in fits),
           whatif=whatif, ns=F["samples"], a5=F["a5"], a95=F["a95"], a50=F["a50"], d1=nice[drivers[0][0]].capitalize(), d2=nice[drivers[1][0]],
           hose=RIG["hose_length_ft"], tube=RIG["tube_length_in"], pull=DRIVE["shaft_load_lbf"], psig=RIG["charge_psig"],
           free=ch.fmt(round(P["free_run_rpm"], -2)), fsr=100 * P["free_run_stress_ratio"], burst=F["burst_all"],
           ke=ch.fmt(round(P["rotor_energy_free_run_ft_lbf"], -1)),
           fr20=ch.fmt(round(F["fr20"], -2)), fr20low=ch.fmt(round(F["fr20_low"], -2)), safelow=F["safe_low"])
    pages = [page(b, i + 1, 3, "Hackallax air motor · design report") for i, b in enumerate((p1, p2, p3))]
    with open(os.path.join(HERE, "report.html"), "w", encoding="utf-8") as f:
        f.write(html(title, pages))


# ---------------------------------------------------------------------------- assembly instructions
STEP_TITLES = ["Bearing A, and the two bores", "Air fitting and nozzle", "Shaft, rotor and bearing B", "Cover", "Drive pulley and nut",
               "Liner and the four bolts", "Generator pulley, belt and hold-downs"]


def assembly():
    F = facts()
    bar = frac(V["Nozzle Bar Size"])
    steps = [
        ("step1", STEP_TITLES[0],
         "Press one bearing into the boss inside the housing body until it sits on the back wall. A vice with a flat block does it: the six ribs in the "
         "seat give as the bearing goes in. Do not press the other bearing into the cover; it goes on the shaft in step 3. Ream the rotor bore and the "
         "drive pulley bore with a 3/8 in reamer so both slide on the shoulder screw.",
         ["Housing body (1), one bearing (9), rotor (3), drive pulley (5)"],
         "The bearing is square in its seat, turns freely and stands %.3f in proud of its boss. Balance: with the rotor on the shoulder screw held level, "
         "it should not always stop with the same bucket down." % V["Side Clearance"]),
        ("step2", STEP_TITLES[1],
         "Hold the nozzle bar in the vice and thread the push-to-connect fitting into it with sealant, two turns past hand tight (9/16 in wrench). Lay the "
         "body on its back. Press the nozzle into its slot, nose toward the chamber and notch toward the shaft, hard against the step and down onto the "
         "slot floor: four small ribs grip it.",
         ["Nozzle (7), push-to-connect fitting (18)"],
         "The bar's front face is flush with the body's front face to the touch (%.3f in under), the same at both ends, and never proud. The notch lines "
         "up with the bolt hole." % V["Nozzle Clamp Gap"]),
        ("step3", STEP_TITLES[2],
         "Stand the body on its skids. From the back, push the shoulder screw through bearing A. From the front, slide on the rotor, flat face first, "
         "then the second bearing, up against the boss on the rotor's hub.",
         ["Shoulder screw (8), rotor (3), bearing (9)"],
         "The cups at the bottom face the nozzle. A %.3f in feeler passes between the nozzle nose and the bucket tips." % (V["Snout Clearance"] - 0.010)),
        ("step4", STEP_TITLES[3],
         "Push the cover over the shaft and onto bearing B, with its ear over the nozzle. Press at the boss, not the rim, until the cover sits "
         "flat on the body: the ribs in its seat grip the bearing and centre the cover.",
         ["Cover (2)"],
         "The cover sits flat all round and its four holes line up with the body's."),
        ("step5", STEP_TITLES[4],
         "Slide the drive pulley onto the shaft, neck first, through the cover until the neck meets bearing B. Then the narrow flat washer, the lock "
         "washer and the coupling nut. Hold the screw from the back with the 3/16 in hex key and tighten the nut to 20 in lbf. Put a paint line across "
         "nut, washer and pulley.",
         ["Drive pulley (5), flat washer (10), lock washer (11), coupling nut (12)"],
         "The rotor and pulley turn together, freely, and coast. The pulley's back flange clears the cover's boss by about %.2f in."
         % (V["Drive Pulley Neck Length"] - V["Bearing End Float"] - V["End Wall Thickness"])),
        ("step6", STEP_TITLES[5],
         "Hold the liner against the back of the body, outlet slot up and foot down. Put the four bolts through from the front: cover, body, liner. "
         "The bolt beside the nozzle passes through the notch in the nozzle and locks it in. Washer under each head, washer and lock nut behind the liner. "
         "Tighten a little at a time, crosswise, to 20 in lbf.",
         ["Exhaust liner (4), four bolts (13), eight washers (15), four lock nuts (16)"],
         "The nozzle cannot be pulled out. The rotor still spins freely; if it drags, loosen the bolts, spin it, and tighten them again."),
        ("step7", STEP_TITLES[6],
         "Drop the fifth lock nut into the pocket in the generator pulley's hub and start the short screw into it. With the key in the generator's shaft, "
         "slide the pulley on, hub outward, and tighten the screw onto the key. Stand the motor beside the generator, on the side away from the air inlet, "
         "shafts parallel. Loop the belt over both pulleys and slide the motor away until the belt is taut: the shafts are then %.2f in apart. Lay the "
         "straightedge across the faces of both pulleys to line them up. Screw the front of each skid down and clamp each skid beside its web. Fit the "
         "guards. Push the air tube into the fitting until it stops."
         % V["Centre Distance"],
         ["Generator pulley (6), short screw (14), lock nut (16), belt (17); hold-downs and guards (not supplied)"],
         "A firm push with one finger moves the middle of a belt span about 1/4 in. The belt runs in the middle of both pulleys when turned by hand. "
         "Skids held down, guards on, load resistor connected, before any air goes on."),
    ]
    head = """
<div class='eyebrow'>Hackallax air motor · assembly instructions</div>
<h1>Seven steps, four bolts, one belt.</h1>
<p class='lede'>The shaft and rotor go together in the open body, where you can see them; then the cover, the drive pulley and the liner; then the belt to the generator.</p>
<div class='cols'><div>%s<p class='cap'>Exploded view of the motor, in the order of assembly. Colours match the pictures in each step.</p>
<p><b>Tools:</b> %s.</p></div>
<div><h3>Print settings</h3>
<ul><li>PETG, 0.4 mm nozzle, Arachne walls (the default). Allow about a day and a half of printer time.</li>
<li><b>Rotor and drive pulley:</b> solid, 0.1 mm layers. Rotor flat face on the bed; pulley front face on the bed. Each upper cup roof of the rotor is a steep overhang (%.0f degrees from level): print one bucket first.</li>
<li><b>Body:</b> back face down, skids up. <b>Cover:</b> inner face down. <b>Liner:</b> back face down. <b>Generator pulley:</b> back face down. 0.2 mm layers, 4 walls, 30 to 40%% infill, no support. The largest is %.0f x %.0f mm on the bed.</li>
<li><b>Liner:</b> its core is geometry, not infill. Check the %.3f in sheets printed solid and the facesheet holes are open.</li></ul>
<h3>Before you start</h3>
<ul><li>Measure the nozzle bar: %s in within 0.003 in, both ways. The shank of a %s drill (%.4f in) should just pass the throat. Blow the bore out.</li>
<li>Try the belt in the grooves of both pulleys: it should seat by hand. Check each bearing seat and the nozzle slot for strings. Do not sand the ribs.</li></ul></div></div>
""" % (img("exploded", "Exploded view", "small", max_px=1100, ground="#F6F2EF"), "; ".join(TOOLS), V["Bucket Exit Angle"],
       body_print[0] * 25.4, body_print[1] * 25.4, V["TPMS Wall Thickness"], bar, THROAT_DRILL, V["Throat Diameter"])
    parts = "<div class='eyebrow'>Parts</div><h2 style='border:0;margin-top:.12in'>%d parts in %d line items</h2>%s<p class='cap'>Not supplied: %s.</p>" % (
        sum(r[3] for r in BOM), len(BOM), bom_table(), NOT_SUPPLIED)
    body = []
    for i, (pic, name, text, parts, check) in enumerate(steps):
        body.append("<div class='step'><div>%s</div><div><div class='num'>%d</div><h3>%s</h3><p>%s</p><p><b>Parts:</b> %s</p><p><b>Check:</b> %s</p></div></div>"
                    % (img(pic, name, "stepimg", max_px=900, ground="#F6F2EF"), i + 1, name, text, "; ".join(parts), check))
    tail = """
<h2>Running it</h2>
<div class='warn'><b>Never open the air with the belt off, the load disconnected or a guard off</b>, except for the first run below. Unloaded on a full tank the
rotor reaches about %(free)s rpm within seconds, which may be past what the print can stand. Stand out of the plane of the wheel and of the belt, wear eye and
ear protection, keep a hand on the air valve.</div>
<ul><li><b>Load:</b> ask for %(ohm)s ohm: %(wiring)s.</li>
<li><b>First run:</b> belt off, the compressor's regulator at 20 psig only, with a tachometer. About %(fr20)s rpm is as predicted; near %(fr20low)s rpm the casing drags less than assumed: then never run unloaded above %(safelow).0f psig.</li>
<li><b>Expected on a full tank at %(psig).0f psig:</b> the wheel reaches about %(rpm)s rpm in %(tpk).0f s and falls to %(rpm1)s by 30 s; the generator peaks near %(grpm)s rpm, %(volts).0f V and %(amps).1f A. The exhaust blows up out of the top of the liner; frost at the nozzle is normal.</li>
<li>After a run, check the paint line on the coupling nut, the four lock nuts, the set screw and the belt. To tighten the coupling nut, take the liner off: the hex key goes in from the back.</li></ul>
""" % dict(psig=RIG["charge_psig"], free=ch.fmt(round(P["free_run_rpm"], -2)), fr20=ch.fmt(round(F["fr20"], -2)), fr20low=ch.fmt(round(F["fr20_low"], -2)),
           safelow=F["safe_low"], rpm=ch.fmt(round(P["speed_rpm"], -2)), rpm1=ch.fmt(round(P["speed_end_rpm"], -2)), tpk=P["peak_at_s"],
           grpm=ch.fmt(round(P["generator_rpm_peak"], -1)), volts=P["volts_peak"], amps=P["amps_peak"], ohm=ch.fmt(LOAD["ohm"]), wiring=LOAD["wiring"])
    name = "Hackallax air motor · assembly instructions"
    pages = [page(head, 1, 5, name), page(parts, 2, 5, name),
             page("<div class='eyebrow'>Steps 1 to 3</div>" + "".join(body[:3]), 3, 5, name),
             page("<div class='eyebrow'>Steps 4 to 6</div>" + "".join(body[3:6]), 4, 5, name),
             page("<div class='eyebrow'>Step 7 and running it</div>" + "".join(body[6:]) + tail, 5, 5, name)]
    with open(os.path.join(HERE, "assembly_instructions.html"), "w", encoding="utf-8") as f:
        f.write(html("Hackallax air motor: assembly instructions", pages))


if __name__ == "__main__":
    write_bom()
    report()
    assembly()
    print("docs written: BOM.csv, BOM.md, report.html, assembly_instructions.html")
    print("overall size of the motor %.1f x %.1f x %.1f in" % overall)
