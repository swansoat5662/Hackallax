"""Write the bill of materials, the assembly instructions and the report.

    python docs/make_docs.py

Reads ntop/build/design.json (design and predicted performance), ntop/build/
notebook_values.json (dimensions read back from nTop), ntop/build/material.json (printed
volume of each part, measured in nTop) and the Dakota tables in dakota/.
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
import params                # noqa: E402
from run_study import read_table, feasible   # noqa: E402

DOC = json.load(open(os.path.join(ROOT, "ntop", "build", "design.json")))
NB = json.load(open(os.path.join(ROOT, "ntop", "build", "notebook_values.json")))
V, P, D, LN = NB["values"], DOC["performance"], DOC["design"], DOC["liner"]
CHOSEN = json.load(open(os.path.join(ROOT, "dakota", "chosen_design.json")))
FREE = json.load(open(os.path.join(ROOT, "dakota", "no_runaway_limit.json")))
VERIFY = json.load(open(os.path.join(ROOT, "ntop", "build", "verify.json")))
LHS = read_table(os.path.join(ROOT, "dakota", "lhs.dat"))
MOGA = read_table(os.path.join(ROOT, "dakota", "moga.dat"))
ROBUST = read_table(os.path.join(ROOT, "dakota", "robust.dat"))
RIG, HW = params.RIG, params.HW

MAT = json.load(open(os.path.join(ROOT, "ntop", "build", "material.json")))
# The first layout (square housing on a silencer stand, commit f6f9aef), for comparison.
FIRST = json.load(open(os.path.join(ROOT, "ntop", "build", "material_baseline.json")))
FIRST_SIZE, FIRST_PRINT = (7.25, 4.0, 10.9), (7.25, 4.0, 5.75)

Ro, back, hc, ground = V["Housing Outer Radius"], V["Back Face Offset"], V["Chamber Half Width"], V["Ground Z"]
tip, width = V["Tip Radius"], V["Rotor Width"]
boss = V["Hub Boss Height"]
nozzle_len = V["Nozzle Inlet X"] - V["Nozzle Exit X"]
liner_depth = V["Liner Back Y"] - back
front = V["Bearing B Outer Y"] + V["Shaft Washer Thickness"] + V["Coupling Nut Length"]      # end of the coupling nut
# nozzle inlet to the far side, bolt ends to coupling nut, ground to the top
overall = (Ro + V["Nozzle Inlet X"], front - V["Bolt End Y"], Ro - ground)
body_print = (2 * Ro, Ro - ground, back + V["Skid Front Y"])       # the largest print: on the bed, and its height
KG = 0.453592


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


# ---------------------------------------------------------------------------- bill of materials
BOM = [
    # item, description, size, quantity, how it is made / bought
    (1, "Housing body with skids", "%.2f in diameter x %.2f in deep; skids %.2f in long" % (2 * Ro, back + hc, body_print[2]), 1, "FDM print, PETG, no support, back face on the bed"),
    (2, "Housing cover", "%.2f in diameter x %.2f in, %.2f in bearing boss" % (2 * Ro, V["End Wall Thickness"], V["Cover Boss Y"] - V["Cover Front Y"]), 1, "FDM print, PETG, no support, inner face on the bed"),
    (3, "Rotor, %d buckets" % V["Bucket Count"], "%.2f in diameter x %.2f in" % (2 * tip, width + boss), 1, "FDM print, PETG, 100% infill, 0.1 mm layers, flat face on the bed"),
    (4, "Exhaust liner, Schwarz P core", "%.2f in diameter x %.2f in" % (2 * Ro, liner_depth), 1, "FDM print, PETG, no support, back face on the bed"),
    (5, "Nozzle", "%s in square x %.2f in, 1/4-18 NPT inlet, %.4f in throat" % (frac(V["Nozzle Bar Size"]), nozzle_len, V["Throat Diameter"]), 1, "Machined, 6061-T6 bar, 3 axis mill, see nozzle_drawing.pdf"),
    (6, "Shoulder screw (the shaft), alloy steel", "%s in shoulder x %s in long, 5/16-18 thread" % (frac(V["Shaft Diameter"]), frac(V["Shoulder Length"])), 1, "Purchased"),
    (7, "Ball bearing R6-2Z, shielded", "3/8 x 7/8 x 9/32 in", 2, "Purchased"),
    (8, "Flat washer, 5/16 SAE", "0.344 ID x 0.688 OD x 0.065 in", 1, "Purchased"),
    (9, "Coupling nut, 5/16-18", "1/2 in hex x 7/8 in long", 1, "Purchased"),
    (10, "Hex head cap screw, 1/4-20, grade 5", "%s in long" % frac(V["Bolt Length"]), 4, "Purchased"),
    (11, "Flat washer, 1/4 SAE", "0.281 ID x 0.625 OD x 0.065 in", 8, "Purchased"),
    (12, "Hex nut, 1/4-20", "7/16 in hex x 7/32 in", 4, "Purchased"),
]
TOOLS = ["two 7/16 in wrenches (the four bolts)", "3/16 in hex key and 1/2 in wrench or socket (shaft)",
         "3/4 in wrench (to hold the nozzle while the air fitting goes in)", "3/8 in reamer or drill (rotor bore)"]


def write_bom():
    with open(os.path.join(HERE, "BOM.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Item", "Description", "Size", "Quantity", "Source"])
        w.writerows(BOM)
    lines = ["# Bill of materials", "",
             "Hackallax air motor. %d parts in %d line items: 4 printed, 1 machined, %d purchased."
             % (sum(r[3] for r in BOM), len(BOM), sum(r[3] for r in BOM[5:])), "",
             "| Item | Description | Size | Qty | Source |", "| --- | --- | --- | --- | --- |"]
    lines += ["| %d | %s | %s | %d | %s |" % r for r in BOM]
    lines += ["", "Printed plastic: %.1f in3 in all, %.2f lb (%.0f g) of PETG if every part is printed solid. Largest print: the housing body, "
              "%.1f x %.1f in on the bed and %.1f in tall (%.0f x %.0f x %.0f mm)."
              % (MAT["total_in3"], MAT["total_g"] / 453.592, MAT["total_g"], body_print[0], body_print[1], body_print[2],
                 body_print[0] * 25.4, body_print[1] * 25.4, body_print[2] * 25.4), "",
              "Not part of the motor: a 1/4 NPT male air fitting to suit the supply hose, thread sealant for it, and two 1/4 in screws or clamps to hold the skids down.", "",
              "Tools: " + "; ".join(TOOLS) + "."]
    with open(os.path.join(HERE, "BOM.md"), "w") as f:
        f.write("\n".join(lines) + "\n")


def bom_table(cols=("Item", "Description", "Size", "Qty", "Source")):
    rows = "".join("<tr><td class='n'>%d</td><td>%s</td><td>%s</td><td class='n'>%d</td><td>%s</td></tr>" % r for r in BOM)
    return "<table class='data'><thead><tr>%s</tr></thead><tbody>%s</tbody></table>" % ("".join("<th>%s</th>" % c for c in cols), rows)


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
img.tall{max-height:4.1in}img.p1{max-height:2.1in}img.mid{max-height:3.6in}img.short{max-height:1.7in}img.stepimg{max-height:2.55in}
table.data{border-collapse:collapse;width:100%;font-size:8.2pt}
table.data th{font:7.5pt 'IBM Plex Mono',ui-monospace,Consolas,monospace;letter-spacing:.05em;text-transform:uppercase;color:var(--ink);text-align:left;border-bottom:1px solid var(--g2);padding:3px 6px 3px 0}
table.data td{border-bottom:1px solid var(--g1);padding:3px 6px 3px 0;vertical-align:top}
table.data td.n{color:var(--ink);font-weight:600;white-space:nowrap}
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
    pmax = max(r["peak_power_hp"] for r in LHS) * 1.05
    emax = max(r["energy_ft_lbf"] for r in LHS) * 1.05 / 1000
    p = ch.Plot(360, 156, (0, pmax), (0, emax), "Peak brake power, hp", "Energy in 30 s, 1,000 ft lbf")
    p.axes()
    p.dots([(r["peak_power_hp"], r["energy_ft_lbf"] / 1000) for r in no], 1.8, ch.GREY, hollow=True)
    p.dots([(r["peak_power_hp"], r["energy_ft_lbf"] / 1000) for r in ok], 2.0, ch.BLUE,
           tip=lambda i: "%.2f hp, %s ft lbf" % (ok[i]["peak_power_hp"], ch.fmt(ok[i]["energy_ft_lbf"])))
    p.marker(P["peak_power_hp"], P["energy_ft_lbf"] / 1000, "Chosen design", dx=-9, dy=16, anchor="end")
    p.legend([("meets every limit (%d)" % len(ok), "dot", ch.BLUE), ("breaks a limit (%d)" % len(no), "ring", ch.GREY)])
    return p.svg()


def chart_sensitivity():
    ok = [r for r in LHS if feasible(r)]
    names = {"throat_dia": "Throat diameter", "area_ratio": "Nozzle area ratio", "pitch_radius": "Pitch radius",
             "bucket_count": "Bucket count", "width_ratio": "Bucket width", "exit_angle": "Bucket exit angle",
             "web_thickness": "Web thickness", "speed_ratio": "Speed held by brake"}
    rows = [(names[k], ch.spearman([r[k] for r in ok], [r["peak_power_hp"] for r in ok])) for k in names]
    rows.sort(key=lambda r: -abs(r[1]))
    return ch.hbars(rows, 360, 17, 122, vmax=1.0)


def chart_spinup():
    tr = P["trace"]
    p = ch.Plot(360, 146, (0, RIG["test_seconds"]), (0, max(t[2] for t in tr) * 1.18), "Time from opening the air, s", "Brake power, hp")
    p.axes()
    p.line([(t[0], t[2]) for t in tr], wash=True)
    t95 = P["time_to_95pct_s"]
    p95 = min(tr, key=lambda t: abs(t[0] - t95))[2]
    p.marker(t95, p95, "95%% speed at %.1f s" % t95, dx=9, dy=14)
    p.label(RIG["test_seconds"], tr[-1][2], "%.2f hp" % tr[-1][2], dx=-4, dy=-7, anchor="end")
    return p.svg()


def chart_robust():
    vals = sorted(r["peak_power_hp"] for r in ROBUST)
    lo, hi = math.floor(vals[0] * 10) / 10, math.ceil(vals[-1] * 10) / 10
    nb = 16
    step = (hi - lo) / nb
    counts = [0] * nb
    for v in vals:
        counts[min(int((v - lo) / step), nb - 1)] += 1
    p = ch.Plot(360, 190, (lo, hi), (0, max(counts) * 1.25), "Peak brake power, hp", "Samples of %d" % len(vals))
    p.axes()
    for i, c in enumerate(counts):
        x0, x1 = p.x(lo + i * step) + 1, p.x(lo + (i + 1) * step) - 1
        y0, y1 = p.y(0), p.y(c)
        r = min(3, (y0 - y1) / 2)
        p.parts.append('<path d="M%.1f,%.1f V%.1f a%.1f,%.1f 0 0 1 %.1f,-%.1f H%.1f a%.1f,%.1f 0 0 1 %.1f,%.1f V%.1f Z" fill="%s"><title>%.2f to %.2f hp: %d samples</title></path>'
                       % (x0, y0, y1 + r, r, r, r, r, x1 - r, r, r, r, r, y0, ch.BLUE, lo + i * step, lo + (i + 1) * step, c))
    n = len(vals)
    for q, lab in ((n // 20, "5%"), (n // 2, "median"), (n - n // 20 - 1, "95%")):
        p.vline(vals[q], "%s %.2f" % (lab, vals[q]))
    return p.svg()


def chart_liner():
    sp = LN["spectrum"]
    ymax = max(max(s[2], s[4]) for s in sp) * 1.2
    p = ch.Plot(360, 150, (1, 16), (0, ymax), "Frequency, kHz", "Attenuation, dB")
    p.axes()
    p.line([(s[0] / 1000, s[2]) for s in sp], ch.GREY, 2, dash="4 3")
    p.line([(s[0] / 1000, s[4]) for s in sp], ch.BLUE, 2)
    p.vline(LN["target_hz"] / 1000, "bucket tone %.1f kHz" % (LN["target_hz"] / 1000))
    p.legend([("at %d dB in the gap" % LN["duct_sound_level_db"], "line", ch.BLUE), ("small signal", "dash", ch.GREY)], x=p.w - 150, y=p.y(4.8))
    return p.svg()


def chart_torque():
    cv = [c for c in P["curve"] if c[2] >= 0]
    p = ch.Plot(360, 146, (0, max(c[0] for c in cv) / 1000 * 1.02), (0, max(c[2] for c in cv) * 1.2), "Speed, 1,000 rpm", "Shaft power, hp")
    p.axes()
    p.line([(c[0] / 1000, c[2]) for c in cv], wash=True)
    p.marker(P["speed_rpm"] / 1000, P["peak_power_hp"], "Brake holds %s rpm" % ch.fmt(round(P["speed_rpm"], -2)), dx=0, dy=-11, anchor="middle")
    p.vline(P["free_run_rpm"] / 1000, None)
    p.label(P["free_run_rpm"] / 1000, 0, "free run", dx=-4, dy=-6, anchor="end", weight="400", color=ch.MUTED, size=9.5)
    return p.svg()


# ---------------------------------------------------------------------------- report
def report():
    kw, kj = P["peak_power_W"], P["energy_J"] / 1000
    title = "Hackallax air motor: design report"
    rb = sorted(r["peak_power_hp"] for r in ROBUST)
    ok = [r for r in LHS if feasible(r)]
    drivers = sorted(((k, ch.spearman([r[k] for r in ROBUST], [r["peak_power_hp"] for r in ROBUST])) for k in params.UNCERTAIN), key=lambda t: -abs(t[1]))
    nice = {"supply_psig": "supply pressure", "line_drop_psi": "air line loss", "rig_inertia_lb_in2": "rig inertia", "nozzle_cv": "nozzle velocity coefficient",
            "bucket_k": "bucket friction", "vent_coef": "bucket windage", "bearing_drag_in_lbf": "bearing drag"}
    p1 = """
<div class='eyebrow'>Hackallax air motor · design report · %(date)s</div>
<h1>A single-jet Pelton air turbine,<br>sized for a 30 second run.</h1>
<p class='lede'>Four printed parts, one machined nozzle and standard inch hardware. One compressed air jet drives a %(n)d bucket printed rotor
on two ball bearings inside a round housing %(dia).1f in across; the exhaust leaves through a Schwarz P acoustic liner bolted to its back.
Nothing has been built or tested yet: every number here is a prediction from the model, and the rig figures are assumptions.</p>
<div class='tiles'>
 <div class='tile'><div class='k'>Peak brake power</div><div class='v'>%(hp).2f hp</div><div class='u'>%(w).0f W, at the end of the run</div></div>
 <div class='tile'><div class='k'>Energy in 30 s</div><div class='v'>%(e)s</div><div class='u'>ft lbf (%(kj).1f kJ), from rest</div></div>
 <div class='tile'><div class='k'>Running speed</div><div class='v'>%(rpm)s</div><div class='u'>rpm, reached in %(t95).1f s</div></div>
 <div class='tile'><div class='k'>Air used</div><div class='v'>%(scfm).0f SCFM</div><div class='u'>at %(psig).0f psig supply, 1/4 NPT</div></div>
</div>
<div class='cols3'>
 <div>
  %(hero)s
  <p class='cap'>From the output side: cover (off-white) on the housing body (light grey), nozzle (dark blue).</p>
 </div>
 <div>
  %(back)s
  <p class='cap'>From the back: the liner (grey) with its outlet slot at the top, the four nuts and the rear foot.</p>
 </div>
 <div>
  %(section)s
  <p class='cap'>Section through the jet: air enters lower left at Mach %(mach).1f, drives the buckets, leaves by the window behind them.</p>
 </div>
</div>
<h2>How it goes together</h2>
<div class='cols'>
 <div>
  <ul>
   <li><b>Shaft:</b> a 3/8 in shoulder screw. Its coupling nut clamps bearing, rotor and bearing against the screw head, so nothing relies on a press fit in plastic. The nut's 1/2 in hex is the output, and the rotor turns the way that tightens it.</li>
   <li><b>Housing:</b> a round body and a flat cover. The walls sit close to the buckets, where a gap would cost power, and step away over the web, where %(endwall).2f in is enough. Bearing, rotor and nozzle drop into the body from the front.</li>
   <li><b>Nozzle:</b> the one machined part, cut from 3/4 in square bar. It presses into a slot, and one housing bolt passes through a notch in it, which keys it in place.</li>
  </ul>
 </div>
 <div>
  <ul>
   <li><b>Stand:</b> two skids printed with the body hold the housing %(gc).2f in off the ground. Each has a hold-down hole in front of the cover, and a foot under the liner stops the motor tipping back.</li>
   <li><b>Fasteners:</b> four identical 1/4-20 bolts clamp cover, body and liner. Heads at the front, nuts on the flat back of the liner: a 7/16 in wrench reaches them all.</li>
   <li><b>Printing:</b> every printed part sits flat on the bed and needs no support. The largest is %(bx).0f x %(bz).0f mm on the bed, inside a 256 mm Bambu Lab bed.</li>
  </ul>
 </div>
</div>
<h2>Size and plastic, against the first layout</h2>
<table class='data'><colgroup><col style='width:30%%'><col style='width:35%%'><col></colgroup>
<thead><tr><th></th><th>Square housing on a silencer stand</th><th>Round housing, liner on the back</th></tr></thead><tbody>
<tr><td>Height standing on the ground</td><td>%(h0).1f in</td><td class='n'>%(h1).1f in</td></tr>
<tr><td>Length x depth</td><td>%(l0)g x %(d0)g in</td><td class='n'>%(l1).1f x %(d1).1f in</td></tr>
<tr><td>Printed plastic, as solid volume</td><td>%(v0).0f in&sup3;, %(k0).2f kg of PETG</td><td class='n'>%(v1).0f in&sup3;, %(k1).2f kg of PETG</td></tr>
<tr><td>Body, cover, rotor, liner</td><td>%(w0)s g</td><td class='n'>%(w1)s g</td></tr>
<tr><td>Largest print</td><td>%(p0)s</td><td class='n'>%(p1)s</td></tr>
</tbody></table>
<p class='cap'>Volumes are measured on the nTop bodies; infill only lowers the weights. Rotor, nozzle, shaft and predicted performance are unchanged.</p>
""" % dict(date="29 November 2026", n=V["Bucket Count"], dia=2 * Ro, endwall=V["End Wall Thickness"], gc=V["Ground Clearance"],
           bx=body_print[0] * 25.4, bz=body_print[1] * 25.4,
           h0=FIRST_SIZE[2], h1=overall[2], l0=FIRST_SIZE[0], d0=FIRST_SIZE[1], l1=overall[0], d1=overall[1],
           v0=FIRST["total_in3"], k0=FIRST["total_g"] / 1000, v1=MAT["total_in3"], k1=MAT["total_g"] / 1000,
           w0=", ".join(ch.fmt(round(FIRST["parts"][k]["weight_g"])) for k in ("Housing Body", "Housing Cover", "Rotor", "Liner Stand")),
           w1=", ".join(ch.fmt(round(grams(k))) for k in ("Housing Body", "Housing Cover", "Rotor", "Exhaust Liner")),
           p0=" x ".join("%g" % v for v in FIRST_PRINT) + " in (stand)", p1=" x ".join("%.1f" % v for v in body_print) + " in (body)",
           hp=P["peak_power_hp"], w=kw, e=ch.fmt(round(P["energy_ft_lbf"], -2)), kj=kj,
           rpm=ch.fmt(round(P["speed_rpm"], -2)), t95=P["time_to_95pct_s"], scfm=P["flow_scfm"], psig=RIG["supply_psig"],
           hero=img("hero", "Assembly from the front", "p1", max_px=800, ground="#F6F2EF"), back=img("back", "Assembly from the back", "p1", max_px=800, ground="#F6F2EF"), section=img("section_jet", "Section through the jet", "p1", max_px=900, ground="#F6F2EF"),
           mach=P["exit_mach"])

    # energy of one shed bucket at the bucket tip speed, ft lbf
    SHED = 0.5 * P["bucket_mass_lb"] / 32.174 * P["tip_speed_ft_s"] ** 2
    margins = [
        ("Rotor stress at running speed", "%s psi" % ch.fmt(P["stress_psi"]), "%s psi allowed (PETG, safety factor %.1f)" % (ch.fmt(P["allowable_psi"]), HW["burst_safety"])),
        ("Rotor if the brake lets go", "%s rpm free run" % ch.fmt(round(P["free_run_rpm"], -2)), "burst estimate %s rpm; stress then %s of %s psi strength" % (ch.fmt(round(P["burst_rpm"], -2)), ch.fmt(P["stress_free_run_psi"]), ch.fmt(HW["strength_psi"]))),
        ("Bearing speed", "%s rpm" % ch.fmt(round(P["speed_rpm"], -2)), "%s rpm limit used for an R6-2Z" % ch.fmt(HW["bearing_limit_rpm"])),
        ("Buckets", "%d" % V["Bucket Count"], "%.1f needed to catch the whole jet, times %.1f margin" % (P["min_bucket_count"], HW["bucket_margin"])),
        ("Nozzle expansion", "%.2f x casing pressure" % P["expansion_ratio"], "exit pressure; 1.0 is a perfectly expanded jet"),
        ("Exhaust back pressure", "%.2f psi" % P["back_pressure_psi"], "costs under 1%% of power; %.0f ft/s at the liner outlet, the smallest section" % P["duct_speed_ft_s"]),
        ("Housing ring as a shield", "%.2f in of PETG" % V["Wall Thickness"], "sized for a shed bucket (%.1f ft lbf at running speed), not a burst hub" % SHED),
        ("Clear paths and running gaps", "%s" % ("all clear" if VERIFY["all_clear"] else "NOT CLEAR"),
         "%d model probes: jet %.2f in clear, tips %.2f, faces %.2f, exhaust %.2f"
         % (VERIFY["probes"], VERIFY["checks"]["jet path"]["min"], VERIFY["checks"]["tip"]["min"], VERIFY["checks"]["side A"]["min"], VERIFY["checks"]["exhaust"]["min"])),
    ]
    p2 = """
<div class='eyebrow'>Sizing</div>
<h2 style='border:0;margin-top:.12in'>The model</h2>
<p>An analytical model predicts the run from rest (<b>model/turbine.py</b>). The supply is %(psig).0f psig less a line loss that grows with flow squared.
The nozzle is choked and isentropic with a velocity coefficient; the jet reaches %(vj)s ft/s. Bucket force is the Pelton momentum change
(V - U)(1 + k cos &beta;) with losses for bucket width, bucket count, wheel curvature and lip cutting. Bucket windage, disc friction and
bearing drag come off the shaft. The brake is taken as a torque proportional to speed. Rotor and rig inertia are then integrated over the 30 s,
so <b>energy counts the spin-up</b> and peak power is what the brake sees at the end.</p>
<h2>Dakota: sample, then optimise</h2>
<div class='cols'>
 <div class='card'><h3>1,000 Latin hypercube samples of eight design variables</h3>%(c1)s
  <p class='cap'>%(nok)d of 1,000 samples meet every limit. Power and energy rise together: little to trade between them.</p></div>
 <div class='card'><h3>What moves peak power (rank correlation, feasible samples)</h3>%(c2)s
  <p class='cap'>Throat size sets the air flow and dominates. It was capped at 5/32 in, the most a 1/4 NPT line and the nozzle nose can feed.</p></div>
</div>
<p>A multi-objective genetic algorithm (Dakota MOGA, %(evals)s evaluations, started from the best samples) then maximised peak power and 30 s energy
together, subject to %(nlim)d limits.
The Pareto front it found is %(front)s: the same design wins both. One limit was added after the first run. Without it the best design made
%(freehp).2f hp, but with the brake off its rotor would reach %(freerpm)s rpm against a burst estimate of %(freeburst)s rpm. Capping the free-run stress
cost %(cost).0f%% of power and moved the optimum to a larger, slower wheel that survives a lost brake.</p>
<div class='cols'>
 <div class='card'><h3>The run: brake power from rest</h3>%(c3)s
  <p class='cap'>Rotor inertia %(inertia).2f lb in&sup2; plus an assumed %(rig).1f lb in&sup2; of rig. The spin-up costs %(loss).0f%% of the energy a 30 s run at full power would give.</p></div>
 <div class='card'><h3>Shaft power against speed</h3>%(c4)s
  <p class='cap'>The brake setting found by the optimiser holds the rotor at its power peak. With no brake it runs away to %(free)s rpm.</p></div>
</div>
<h2>Margins at the chosen design</h2>
<table class='data'><colgroup><col style='width:29%%'><col style='width:21%%'><col></colgroup><thead><tr><th>Check</th><th>Value</th><th>Limit or note</th></tr></thead><tbody>%(margins)s</tbody></table>
""" % dict(psig=RIG["supply_psig"], vj=ch.fmt(round(P["jet_speed_ft_s"], -1)), c1=chart_design_space(), c2=chart_sensitivity(),
           nok=len(ok), evals=ch.fmt(CHOSEN["evaluations"]), nlim=len([k for k in P if k.startswith("g_")]),
           front=("a single point" if len(CHOSEN["pareto"]) < 3 else "%d points within 1%%" % len(CHOSEN["pareto"])),
           cost=100 * (1 - P["peak_power_hp"] / FREE["peak_power_hp"]), freehp=FREE["peak_power_hp"],
           freerpm=ch.fmt(round(FREE["free_run_rpm"], -2)), freeburst=ch.fmt(round(FREE["burst_rpm"], -2)),
           c3=chart_spinup(), c4=chart_torque(),
           inertia=P["rotor_inertia_lb_in2"], rig=RIG["rig_inertia_lb_in2"],
           loss=100 * (1 - P["energy_ft_lbf"] / (P["peak_power_hp"] * 550 * RIG["test_seconds"])),
           free=ch.fmt(round(P["free_run_rpm"], -2)),
           margins="".join("<tr><td>%s</td><td class='n'>%s</td><td>%s</td></tr>" % m for m in margins))

    fits = [
        ("Bearing in printed seat", "0.875 in bearing in a %.3f in seat with %d crush ribs, %.3f in interference a side" % (2 * V["Seat Radius"], V["Crush Rib Count"], V["Crush Rib Interference"] / 2),
         "The ribs yield as the bearing is pressed in, so the fit is snug whether the printer runs 0.004 in large or small."),
        ("Bearings and rotor on shaft", "0.3750 in bores on a 0.372 to 0.374 in ground shoulder; rotor bore reamed 3/8 in", "Slip fits, clamped endwise by the coupling nut so nothing creeps. A relief ring keeps the rotor off the bearing outer ring."),
        ("Bearing stack", "%.3f in hub boss; shoulder stops %.2f in short" % (boss, V["Clamp Gap"]), "The nut clamps the stack, not the shoulder. Bearing B has %.3f in of end float so the two prints cannot preload the bearings." % V["Bearing End Float"]),
        ("Rotor in casing", "%.2f in at the tips, %.2f in beside rim and buckets" % (V["Tip Clearance"], V["Side Clearance"]), "Several times the print tolerance, small enough to limit windage."),
        ("Cover, body and liner", "0.281 in holes for 1/4 in bolts", "The cover floats until shaft and bearings line it up; then the four bolts are tightened. The screw head clears the liner by %.2f in." % (V["Duct Gap"] - V["Screw Head Height"] + V["End Wall Thickness"])),
        ("Nozzle in slot", "3/4 in bar between four crush ribs, %.3f in interference a side" % (V["Crush Rib Interference"] / 2), "The bar seats on the slot floor, which puts the throat on the bucket splitter. Datums A, B, C on the drawing are the faces that seat in the slot."),
    ]
    p3 = """
<div class='eyebrow'>Exhaust liner, fits and limits</div>
<h2 style='border:0;margin-top:.12in'>Schwarz P acoustic liner</h2>
<div class='cols'>
 <div>
  <p>The exhaust leaves through a window low in the back wall, runs %(len).1f in up a %(gap).2f in gap behind that wall and out at the top.
  The far side of the gap is the liner, laid out as in the attached thesis: a %(fs).3f in facesheet over a one-cell-deep Schwarz P core
  (%(cell).3f in cells, %(wall).3f in walls) with a solid back, trimmed round and closed by a rim. The lattice splits the air behind the
  facesheet into two channel networks. The thesis drilled one generic hole pattern, so some holes met a wall. Here holes and lattice share
  <b>the same cell coordinates</b>: a %(endo).3f in hole on every cell centre feeds one network, a %(exo).3f in hole on every corner
  feeds the other, and a cell cut by the rim gets none.</p>
 </div>
 <div>
  <p>The buckets chop the jet %(bpf)s times a second, so that tone is the target: cell size and corner holes put a resonance there
  (%(fexo)s Hz; the centre network sits at %(fendo)s Hz). Estimated loss at the tone over the lined run: <b>%(db1).0f to %(db2).0f dB</b>
  (Sabine's estimate for one lined wall; the higher figure assumes %(spl).0f dB in the gap, where hole losses rise). Not measured.
  The outlet, %(wo).1f x %(gap).2f in, is the smallest section and %(ratio).0f times the nozzle exit: %(bp).2f psi of back pressure,
  under 1%% of power.</p>
 </div>
</div>
<div class='cols'>
 <div class='card'><h3>Estimated attenuation of the lined gap</h3>%(c5)s</div>
 <div>
  <div class='cols' style='gap:.1in'><div>%(liner)s</div><div>%(liner2)s</div></div>
  <p class='cap'>Left: cut through the back wall, the gap and the liner. Each facesheet hole opens into a lattice channel, not onto a wall
  (probed in the model). Right: the core, cut at half depth.</p>
 </div>
</div>
<h2>Fits and tolerances</h2>
<table class='data'><thead><tr><th>Joint</th><th>Sizes</th><th>Why</th></tr></thead><tbody>%(fits)s</tbody></table>
<h2>Assumed, not verified, and what to do at the event</h2>
<div class='cols'>
 <div>
  <ul>
   <li><b>Rig:</b> %(psig).0f psig supply, a 1/4 NPT line losing %(drop).0f psi at %(dflow).0f SCFM, a brake whose torque rises with speed, %(rig).1f lb in&sup2; of rig inertia. All in model/params.py.</li>
   <li><b>Spread:</b> over 600 samples of the rig and model unknowns, peak power runs %(p5).2f to %(p95).2f hp (5%% to 95%%). The largest drivers are %(d1)s and %(d2)s.</li>
   <li><b>No CFD was run.</b> The loss coefficients are textbook estimates; the spread above is wider than a CFD check would resolve.</li>
  </ul>
 </div>
 <div>
  <div class='warn'><b>Never run it without the brake coupled.</b> Unloaded, the rotor reaches about %(free)s rpm in a few seconds. The model
  says it survives that with a %(fsr).2f margin on stress, but a printed rotor is not a certified one: stand out of the plane of the wheel and bring the pressure up in steps.</div>
  <ul>
   <li>Measure the real supply pressure and brake, change them in params.py, and run <b>bash run_all.sh</b> again before cutting the nozzle.</li>
   <li><b>Hold the skids down</b> with two screws or clamps: the reaction torque, up to %(stall).0f in lbf at stall, is more than the motor's weight resists.</li>
  </ul>
 </div>
</div>
""" % dict(fs=V["Facesheet Thickness"], cell=V["Unit Cell Size"], wall=V["TPMS Wall Thickness"], endo=V["Endo Hole Diameter"], exo=V["Exo Hole Diameter"],
           bpf=ch.fmt(round(LN["target_hz"], -1)), fexo=ch.fmt(round(LN["exo_resonance_hz"], -1)), fendo=ch.fmt(round(LN["endo_resonance_hz"], -1)),
           len=LN["liner_length"], gap=LN["duct_gap"], wo=LN["outlet_width"], ratio=LN["outlet_area"] / (math.pi / 4 * V["Exit Diameter"] ** 2),
           db1=LN["attenuation_db_at_target"], db2=LN["attenuation_db_at_target_loud"], spl=LN["duct_sound_level_db"],
           c5=chart_liner(), liner=img("liner_depth", "Section through the liner", "short", max_px=700, ground="#F6F2EF"),
           liner2=img("liner_cut", "The liner core cut at half depth", "short", max_px=700, ground="#F6F2EF"),
           bp=P["back_pressure_psi"],
           fits="".join("<tr><td class='n' style='white-space:normal'>%s</td><td>%s</td><td>%s</td></tr>" % f for f in fits),
           psig=RIG["supply_psig"], drop=RIG["line_drop_psi"], dflow=RIG["line_drop_scfm"], rig=RIG["rig_inertia_lb_in2"],
           p5=rb[len(rb) // 20], p95=rb[-len(rb) // 20], d1=nice[drivers[0][0]], d2=nice[drivers[1][0]],
           free=ch.fmt(round(P["free_run_rpm"], -2)), fsr=HW["strength_psi"] / P["stress_free_run_psi"], stall=P["stall_torque_in_lbf"])
    pages = [page(b, i + 1, 3, "Hackallax air motor · design report") for i, b in enumerate((p1, p2, p3))]
    with open(os.path.join(HERE, "report.html"), "w", encoding="utf-8") as f:
        f.write(html(title, pages))


# ---------------------------------------------------------------------------- assembly instructions
def assembly():
    steps = [
        ("step1", "Press in the bearings",
         "Press one bearing into the boss inside the housing body and the other into the boss on the cover, until each sits on its lip. "
         "Thumb pressure or a vice with a flat block is enough: the six ribs in each seat give as the bearing goes in.",
         ["Housing body (1), cover (2), two bearings (7)"],
         "Each bearing is square in its seat and turns freely. Bearing A stands %.2f in proud of its boss; that is intended." % V["Side Clearance"]),
        ("step2", "Rotor and nozzle into the body",
         "Ream the rotor bore with a 3/8 in reamer so it slides on the shoulder screw. Lay the body on its back with the chamber up. "
         "Lower the rotor in, flat face down, onto the inner race of bearing A, with the bucket cups facing the nozzle slot. "
         "Press the nozzle into its slot, nose toward the rotor and notch toward the shaft, until it sits on the slot floor: four small ribs grip it.",
         ["Rotor (3), nozzle (5)"],
         "The rotor turns by hand without touching the wall. The nozzle nose clears the bucket tips by about %.2f in." % V["Snout Clearance"]),
        ("step3", "Cover",
         "Fit the cover over the rotor so bearing B slides onto the hub boss, with the cover's ear over the nozzle slot. No bolts yet: "
         "the shaft lines the cover up first.",
         ["Cover with its bearing"],
         "The cover sits flat on the body all round and its four holes line up with the body's."),
        ("step4", "Shaft screw, washer and coupling nut",
         "Push the shoulder screw through from the back: through bearing A, the rotor and bearing B. Add the 5/16 washer and the coupling nut at the front. "
         "Hold the screw with the 3/16 in hex key and tighten the nut to about 20 in lbf: snug, then an eighth of a turn.",
         ["Shoulder screw (6), washer (8), coupling nut (9)"],
         "The rotor spins freely and coasts. The screw head stands %.2f in out of the back wall." % (V["Screw Head Height"] - V["End Wall Thickness"])),
        ("step5", "Liner and the four bolts",
         "Hold the liner against the back of the body, outlet slot up and foot down. Put the four bolts through from the front: cover, body, liner. "
         "The bolt beside the nozzle passes through the notch in the nozzle and locks it in. Washer under each head, washer and nut behind the liner. "
         "Spin the rotor, then tighten the bolts a little at a time, crosswise, to about 20 in lbf.",
         ["Exhaust liner (4), four bolts (10), eight washers (11), four nuts (12)"],
         "The nozzle cannot be pulled out. The rotor still spins freely; if it drags, loosen the bolts, spin it, and tighten them again."),
        ("step6", "Hold it down, air fitting and brake",
         "Stand the motor on its skids and hold the front of each skid down with a 1/4 in screw or a clamp. Hold the nozzle bar with a 3/4 in wrench and "
         "thread in the 1/4 NPT air fitting with sealant. Couple the brake to the coupling nut with a 1/2 in socket. Seen from the output side the rotor "
         "turns counter-clockwise, which keeps the coupling nut tight under load.",
         ["1/4 NPT air fitting and two hold-down screws (not supplied)"],
         "Skids held down and brake coupled before any air goes on. Bring the pressure up in steps."),
    ]
    head = """
<div class='eyebrow'>Hackallax air motor · assembly instructions</div>
<h1>Six steps, four bolts.</h1>
<p class='lede'>Everything drops into the housing body from the front; the liner goes on the back last. Tools: %s.</p>
<div class='cols'><div>%s<p class='cap'>Exploded view. Colours match the pictures in each step.</p></div>
<div><h3>Print settings</h3>
<ul><li>PETG, 0.4 mm nozzle. No part needs support.</li>
<li><b>Rotor:</b> flat face on the bed, 100%% infill, 0.1 mm layers so the upper cup lips (a %.0f degree overhang) print clean.</li>
<li><b>Body:</b> back face on the bed, skids pointing up. <b>Cover:</b> inner face on the bed. <b>Liner:</b> back face on the bed. 0.2 mm layers, 4 walls, 30%% infill.</li>
<li>The largest part is %.0f x %.0f mm on the bed: any 256 mm Bambu Lab printer takes it.</li>
<li>The liner core is geometry, not infill: keep at least 2 walls so its %.3f in sheets print solid, and check the facesheet holes are open.</li></ul>
<h3>Before you start</h3>
<ul><li>Check each bearing seat and the nozzle slot for strings. Do not sand the ribs in the bearing seats.</li>
<li>Check the nozzle throat with a pin gauge and blow the bore out.</li></ul></div></div>
<h2>Parts</h2>%s
""" % ("; ".join(TOOLS), img("exploded", "Exploded view", "mid", max_px=1000, ground="#F6F2EF"), V["Bucket Exit Angle"], body_print[0] * 25.4, body_print[1] * 25.4, V["TPMS Wall Thickness"], bom_table())
    body = []
    for i, (pic, name, text, parts, check) in enumerate(steps):
        body.append("<div class='step'><div>%s</div><div><div class='num'>%d</div><h3>%s</h3><p>%s</p><p><b>Parts:</b> %s</p><p><b>Check:</b> %s</p></div></div>"
                    % (img(pic, name, "stepimg", max_px=900, ground="#F6F2EF"), i + 1, name, text, "; ".join(parts), check))
    tail = """
<h2>Running it</h2>
<div class='warn'><b>Never open the air with the brake uncoupled.</b> Unloaded, the rotor reaches about %s rpm within seconds. Stand out of the plane
of the wheel, wear eye protection, and keep the regulator at or below %.0f psig.</div>
<ul><li>Expected at %.0f psig: about %s rpm and %.1f in lbf at the brake, %.0f SCFM of air. The exhaust blows up out of the top of the liner.</li>
<li>The jet is far below freezing. Frost at the nozzle is normal; water in the air line will ice the throat.</li>
<li>After a run, check the coupling nut and the four bolts. Printed joints relax a little the first time they are clamped.</li></ul>
""" % (ch.fmt(round(P["free_run_rpm"], -2)), RIG["supply_psig"], RIG["supply_psig"], ch.fmt(round(P["speed_rpm"], -2)), P["brake_torque_in_lbf"], P["flow_scfm"])
    pages = [page(head, 1, 3, "Hackallax air motor · assembly instructions"),
             page("<div class='eyebrow'>Steps 1 to 3</div>" + "".join(body[:3]), 2, 3, "Hackallax air motor · assembly instructions"),
             page("<div class='eyebrow'>Steps 4 to 6</div>" + "".join(body[3:]) + tail, 3, 3, "Hackallax air motor · assembly instructions")]
    with open(os.path.join(HERE, "assembly_instructions.html"), "w", encoding="utf-8") as f:
        f.write(html("Hackallax air motor: assembly instructions", pages))


if __name__ == "__main__":
    write_bom()
    report()
    assembly()
    print("docs written: BOM.csv, BOM.md, report.html, assembly_instructions.html")
    print("overall size %.1f x %.1f x %.1f in" % overall)
