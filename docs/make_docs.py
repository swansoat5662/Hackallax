"""Write the bill of materials, the assembly instructions and the report.

    python docs/make_docs.py

Reads ntop/build/design.json (design and predicted performance), ntop/build/
notebook_values.json (dimensions read back from nTop) and the Dakota tables in dakota/.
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

S, Yo, hc = V["Housing Half Size"], V["Housing Half Thickness"], V["Chamber Half Width"]
tip, width = V["Tip Radius"], V["Rotor Width"]
boss = V["Hub Boss Height"]
nozzle_len = V["Nozzle Inlet X"] - V["Nozzle Exit X"]
stand_h = V["Cheek Top Z"] - V["Ground Z"]
overall = (max(V["Base Length"], 2 * S + (V["Nozzle Inlet X"] - S)), V["Base Width"], S - V["Ground Z"])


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
    (1, "Housing body", "%.2f x %.2f x %.2f in" % (2 * S, 2 * S, Yo + hc), 1, "FDM print, PETG, no support, outer face on the bed"),
    (2, "Housing cover", "%.2f x %.2f x %.2f in, two %.2f in bosses" % (2 * S, 2 * S, Yo - hc, 2 * V["Upper Bolt Shift"]), 1, "FDM print, PETG, no support, inner face on the bed"),
    (3, "Rotor, %d buckets" % V["Bucket Count"], "%.2f in diameter x %.2f in" % (2 * tip, width + boss), 1, "FDM print, PETG, 100% infill, 0.1 mm layers, flat face on the bed"),
    (4, "Silencer stand with Schwarz P liner", "%.2f x %.2f x %.2f in" % (V["Base Length"], V["Base Width"], stand_h), 1, "FDM print, PETG, no support, base on the bed"),
    (5, "Nozzle", "%s in square x %.2f in, 1/4-18 NPT inlet, %.4f in throat" % (frac(V["Nozzle Bar Size"]), nozzle_len, V["Throat Diameter"]), 1, "Machined, 6061-T6 bar, 3 axis mill, see nozzle_drawing.pdf"),
    (6, "Shoulder screw (the shaft), alloy steel", "%s in shoulder x %s in long, 5/16-18 thread" % (frac(V["Shaft Diameter"]), frac(V["Shoulder Length"])), 1, "Purchased"),
    (7, "Ball bearing R6-2Z, shielded", "3/8 x 7/8 x 9/32 in", 2, "Purchased"),
    (8, "Flat washer, 5/16 SAE", "0.344 ID x 0.688 OD x 0.065 in", 1, "Purchased"),
    (9, "Coupling nut, 5/16-18", "1/2 in hex x 7/8 in long", 1, "Purchased"),
    (10, "Hex head cap screw, 1/4-20, grade 5", "%s in long" % frac(V["Bolt Length"]), 4, "Purchased"),
    (11, "Flat washer, 1/4 SAE", "0.281 ID x 0.625 OD x 0.065 in", 8, "Purchased"),
    (12, "Hex nut, 1/4-20", "7/16 in hex x 7/32 in", 4, "Purchased"),
]
TOOLS = ["two 7/16 in wrenches (housing bolts)", "3/16 in hex key and 1/2 in wrench or socket (shaft)",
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
    lines += ["", "Not part of the motor: a 1/4 NPT male air fitting to suit the supply hose, and thread sealant for it.", "",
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
img.tall{max-height:4.1in}img.mid{max-height:3.6in}img.short{max-height:1.95in}img.stepimg{max-height:2.55in}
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
    p = ch.Plot(360, 170, (0, pmax), (0, emax), "Peak brake power, hp", "Energy in 30 s, 1,000 ft lbf")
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
    p = ch.Plot(360, 158, (0, RIG["test_seconds"]), (0, max(t[2] for t in tr) * 1.18), "Time from opening the air, s", "Brake power, hp")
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
    p = ch.Plot(360, 180, (1, 16), (0, ymax), "Frequency, kHz", "Duct attenuation, dB")
    p.axes()
    p.line([(s[0] / 1000, s[2]) for s in sp], ch.GREY, 2, dash="4 3")
    p.line([(s[0] / 1000, s[4]) for s in sp], ch.BLUE, 2)
    p.vline(LN["target_hz"] / 1000, "bucket tone %.1f kHz" % (LN["target_hz"] / 1000))
    p.legend([("at %d dB in the duct" % LN["duct_sound_level_db"], "line", ch.BLUE), ("small signal", "dash", ch.GREY)], x=p.w - 150)
    return p.svg()


def chart_torque():
    cv = [c for c in P["curve"] if c[2] >= 0]
    p = ch.Plot(360, 158, (0, max(c[0] for c in cv) / 1000 * 1.02), (0, max(c[2] for c in cv) * 1.2), "Speed, 1,000 rpm", "Shaft power, hp")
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
on two ball bearings; the exhaust leaves through a stand whose walls are a Schwarz P acoustic liner. Nothing has been built or tested yet:
every number here is a prediction from the model, and the rig figures are assumptions.</p>
<div class='tiles'>
 <div class='tile'><div class='k'>Peak brake power</div><div class='v'>%(hp).2f hp</div><div class='u'>%(w).0f W, at the end of the run</div></div>
 <div class='tile'><div class='k'>Energy in 30 s</div><div class='v'>%(e)s</div><div class='u'>ft lbf (%(kj).1f kJ), from rest</div></div>
 <div class='tile'><div class='k'>Running speed</div><div class='v'>%(rpm)s</div><div class='u'>rpm, reached in %(t95).1f s</div></div>
 <div class='tile'><div class='k'>Air used</div><div class='v'>%(scfm).0f SCFM</div><div class='u'>at %(psig).0f psig supply, 1/4 NPT</div></div>
</div>
<div class='cols'>
 <div>
  %(hero)s
  <p class='cap'>The assembly from the output side. Housing body and cover (off-white, light grey), rotor (blue), nozzle (dark blue), silencer stand (grey).</p>
 </div>
 <div>
  %(section)s
  <p class='cap'>Section through the jet. Air enters at the lower left, expands to Mach %(mach).1f in the nozzle, drives the buckets and drops into the lined duct.</p>
 </div>
</div>
<h2>How it goes together</h2>
<div class='cols'>
 <div>
  <ul>
   <li><b>Shaft:</b> a 3/8 in shoulder screw. Its coupling nut clamps bearing, rotor and bearing against the screw head, so nothing relies on a press fit in plastic. The nut's 1/2 in hex is the output, and the rotor turns the way that tightens it.</li>
   <li><b>Housing:</b> a body and a flat cover. Bearing, rotor and nozzle drop into the body from one side; the cover closes it.</li>
   <li><b>Nozzle:</b> the one machined part, cut from 3/4 in square bar. It sits in a slot and one housing bolt passes through a notch in it, which keys it in place.</li>
  </ul>
 </div>
 <div>
  <ul>
   <li><b>Stand:</b> two cheeks clamp the housing with the lower two bolts. The exhaust duct inside it is the silencer.</li>
   <li><b>Fasteners:</b> four identical 1/4-20 bolts hold everything. Every head and nut is reachable from outside with a 7/16 in wrench.</li>
   <li><b>Printing:</b> all four printed parts sit flat on the bed and need no support. The rotor has one flat face and prints solid.</li>
  </ul>
 </div>
</div>
""" % dict(date="29 November 2026", n=V["Bucket Count"], hp=P["peak_power_hp"], w=kw, e=ch.fmt(round(P["energy_ft_lbf"], -2)), kj=kj,
           rpm=ch.fmt(round(P["speed_rpm"], -2)), t95=P["time_to_95pct_s"], scfm=P["flow_scfm"], psig=RIG["supply_psig"],
           hero=img("hero", "Assembly", "tall", max_px=900, ground="#F6F2EF"), section=img("section_jet", "Section through the jet", "tall", max_px=900, ground="#F6F2EF"),
           mach=P["exit_mach"])

    margins = [
        ("Rotor stress at running speed", "%s psi" % ch.fmt(P["stress_psi"]), "%s psi allowed (PETG, safety factor %.1f)" % (ch.fmt(P["allowable_psi"]), HW["burst_safety"])),
        ("Rotor if the brake lets go", "%s rpm free run" % ch.fmt(round(P["free_run_rpm"], -2)), "burst estimate %s rpm; stress then %s of %s psi strength" % (ch.fmt(round(P["burst_rpm"], -2)), ch.fmt(P["stress_free_run_psi"]), ch.fmt(HW["strength_psi"]))),
        ("Bearing speed", "%s rpm" % ch.fmt(round(P["speed_rpm"], -2)), "%s rpm limit used for an R6-2Z" % ch.fmt(HW["bearing_limit_rpm"])),
        ("Buckets", "%d" % V["Bucket Count"], "%.1f needed to catch the whole jet, times %.1f margin" % (P["min_bucket_count"], HW["bucket_margin"])),
        ("Nozzle expansion", "%.2f x casing pressure" % P["expansion_ratio"], "exit pressure; 1.0 is a perfectly expanded jet"),
        ("Exhaust back pressure", "%.2f psi" % P["back_pressure_psi"], "costs under 1%% of power; duct speed %.0f ft/s" % P["duct_speed_ft_s"]),
        ("Clear jet path and running gaps", "%s" % ("all clear" if VERIFY["all_clear"] else "NOT CLEAR"),
         "%d field probes in the nTop model: jet path %.2f in clear, bucket tips %.2f in, rotor faces %.2f in"
         % (VERIFY["probes"], VERIFY["checks"]["jet path"]["min"], VERIFY["checks"]["tip"]["min"], VERIFY["checks"]["side A"]["min"])),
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
        ("Bearing in printed seat", "0.875 in bearing in a %.3f in seat with %d crush ribs standing %.3f in inside the bearing diameter" % (2 * V["Seat Radius"], V["Crush Rib Count"], V["Crush Rib Interference"] / 2),
         "The ribs yield as the bearing is pressed in, so the fit is snug whether the printer runs 0.004 in large or small."),
        ("Bearing on shaft", "0.3750 in bore on a 0.372 to 0.374 in ground shoulder", "Slip fit, then clamped endwise by the coupling nut, so the inner races cannot creep."),
        ("Rotor on shaft", "bore reamed 3/8 in, %.3f in over the shoulder" % V["Shaft Bore Clearance"], "Located by the shoulder, driven by the clamp. A relief ring keeps the rotor off the bearing outer ring."),
        ("Bearing stack", "%.3f in hub boss; shoulder stops %.2f in short" % (boss, V["Clamp Gap"]), "The nut clamps the stack, not the shoulder. Bearing B has %.3f in of end float so the two prints cannot preload the bearings." % V["Bearing End Float"]),
        ("Rotor in chamber", "%.2f in at the tips, %.2f in each side" % (V["Tip Clearance"], V["Side Clearance"]), "Several times the print tolerance, small enough to limit windage."),
        ("Cover to body", "0.281 in holes for 1/4 in bolts", "The cover floats until shaft and bearings line it up; then the bolts are tightened."),
        ("Nozzle in slot, housing in stand", "%.3f in clearance per side" % V["Print Clearance"], "Datums A, B, C on the nozzle are the three faces that seat in the slot; the throat is held to them within 0.004 in."),
    ]
    p3 = """
<div class='eyebrow'>Exhaust liner, fits and limits</div>
<h2 style='border:0;margin-top:.12in'>Schwarz P acoustic liner</h2>
<div class='cols'>
 <div>
  <p>The duct in the stand is lined on both long walls, laid out as in the attached thesis: a %(fs).3f in facesheet over a one-cell-deep
  walled Schwarz P core (%(cell).3f in cells, %(wall).3f in walls) and a solid back. The sheet lattice splits the air behind the facesheet
  into two separate channel networks. The thesis used one generic hole pattern, so some holes met a wall. Here holes and lattice are built
  from <b>the same cell coordinates</b>: a %(endo).3f in hole on every cell centre feeds one network, a %(exo).3f in hole on every cell
  corner feeds the other, and a design check fails if a hole would not fit inside its opening.</p>
 </div>
 <div>
  <p>The buckets chop the jet %(bpf)s times a second, so that tone is the target. The cell size and the corner holes are chosen to put a
  resonance there (%(fexo)s Hz, with the centre network at %(fendo)s Hz). Estimated loss at the tone in the %(len).1f in duct:
  <b>%(db1).0f to %(db2).0f dB</b> (Sabine's lined-duct estimate; the higher figure assumes %(spl).0f dB in the duct, where hole losses
  rise). Not measured. The duct adds %(bp).2f psi of back pressure, under 1%% of power.</p>
 </div>
</div>
<div class='cols'>
 <div class='card'><h3>Estimated attenuation of the lined duct</h3>%(c5)s</div>
 <div>
  %(liner)s
  <p class='cap'>Cut through both liners, looking along the duct, which runs down the middle. Each facesheet hole opens into a lattice channel, not onto a wall.</p>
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
   <li><b>No CFD was run.</b> The loss coefficients are textbook estimates, and the spread above is wider than a CFD check would resolve. A first air test will say more.</li>
  </ul>
 </div>
 <div>
  <div class='warn'><b>Never run it without the brake coupled.</b> Unloaded, the rotor reaches about %(free)s rpm in a few seconds. The model
  says it survives that with a %(fsr).2f margin on stress, but a printed rotor is not a certified one: stand out of the plane of the wheel and bring the pressure up in steps.</div>
  <ul>
   <li>Measure the real supply pressure and brake, change them in params.py, and run <b>bash run_all.sh</b> again (about 25 minutes) before cutting the nozzle.</li>
   <li>The exhaust is about %(tj).0f &deg;F at the jet: expect frost at the nozzle.</li>
  </ul>
 </div>
</div>
""" % dict(fs=V["Facesheet Thickness"], cell=V["Unit Cell Size"], wall=V["TPMS Wall Thickness"], endo=V["Endo Hole Diameter"], exo=V["Exo Hole Diameter"],
           bpf=ch.fmt(round(LN["target_hz"], -1)), fexo=ch.fmt(round(LN["exo_resonance_hz"], -1)), fendo=ch.fmt(round(LN["endo_resonance_hz"], -1)),
           len=LN["liner_length"], db1=LN["attenuation_db_at_target"], db2=LN["attenuation_db_at_target_loud"], spl=LN["duct_sound_level_db"],
           c5=chart_liner(), liner=img("liner_depth", "Section through the liner", "short", max_px=900, ground="#F6F2EF"),
           bp=P["back_pressure_psi"],
           fits="".join("<tr><td class='n' style='white-space:normal'>%s</td><td>%s</td><td>%s</td></tr>" % f for f in fits),
           psig=RIG["supply_psig"], drop=RIG["line_drop_psi"], dflow=RIG["line_drop_scfm"], rig=RIG["rig_inertia_lb_in2"],
           p5=rb[len(rb) // 20], p95=rb[-len(rb) // 20], d1=nice[drivers[0][0]], d2=nice[drivers[1][0]],
           free=ch.fmt(round(P["free_run_rpm"], -2)), fsr=HW["strength_psi"] / P["stress_free_run_psi"], tj=P["jet_temp_F"])
    pages = [page(b, i + 1, 3, "Hackallax air motor · design report") for i, b in enumerate((p1, p2, p3))]
    with open(os.path.join(HERE, "report.html"), "w", encoding="utf-8") as f:
        f.write(html(title, pages))


# ---------------------------------------------------------------------------- assembly instructions
def assembly():
    steps = [
        ("step1", "Press in the bearings",
         "Press one bearing into the seat inside the housing body and the other into the seat in the cover, until each sits on its lip. "
         "Thumb pressure or a vice with a flat block is enough: the six ribs in each seat give as the bearing goes in.",
         ["Housing body (1), cover (2), two bearings (7)"],
         "Each bearing is square in its seat and turns freely. Bearing A stands %.2f in proud of the chamber wall; that is intended." % V["Side Clearance"]),
        ("step2", "Rotor and nozzle into the body",
         "Ream the rotor bore with a 3/8 in reamer so it slides on the shoulder screw. Lay the body down with the chamber up. "
         "Lower the rotor in, flat face down, onto the inner race of bearing A, with the bucket cups facing the nozzle slot. "
         "Drop the nozzle into its slot, nose toward the rotor, notch up.",
         ["Rotor (3), nozzle (5)"],
         "The rotor turns by hand without touching the wall. The nozzle nose clears the bucket tips by about %.2f in." % V["Snout Clearance"]),
        ("step3", "Cover and the two upper bolts",
         "Fit the cover over the rotor so bearing B slides onto the hub boss. Put the two upper bolts through from the body side, each with a "
         "washer under the head and a washer and nut on the cover boss. Leave them finger tight.",
         ["Two bolts (10), four washers (11), two nuts (12)"],
         "The cover sits flat on the body all round. The bolts are still loose."),
        ("step4", "Shaft screw, washer and coupling nut",
         "Push the shoulder screw through from the body side: through bearing A, the rotor and bearing B. Add the 5/16 washer and the coupling nut. "
         "Hold the screw with the 3/16 in hex key and tighten the nut to about 20 in lbf: snug, then an eighth of a turn. Spin the rotor, then tighten "
         "the two upper bolts to about 25 in lbf.",
         ["Shoulder screw (6), washer (8), coupling nut (9)"],
         "The rotor spins freely and coasts. If it drags, loosen the bolts, spin it, and tighten them again: the bearings line the cover up."),
        ("step5", "Onto the stand, two lower bolts",
         "Lower the housing between the cheeks of the stand until it sits on the stand top. Put the two lower bolts through cheek, housing and cheek. "
         "The bolt on the nozzle side passes through the notch in the nozzle and locks it in. Washer under each head, washer and nut on the other side; "
         "tighten to about 25 in lbf.",
         ["Silencer stand (4), two bolts (10), four washers (11), two nuts (12)"],
         "The nozzle cannot be pulled out. All four bolts are tight. The rotor still spins freely."),
        ("step6", "Air fitting and brake",
         "Hold the nozzle bar with a 3/4 in wrench and thread in the 1/4 NPT air fitting with sealant. Couple the brake to the coupling nut with a "
         "1/2 in socket. Seen from the output side the rotor turns counter-clockwise, which keeps the coupling nut tight under load.",
         ["1/4 NPT air fitting (not supplied)"],
         "Brake coupled before any air goes on. Bring the pressure up in steps."),
    ]
    head = """
<div class='eyebrow'>Hackallax air motor · assembly instructions</div>
<h1>Six steps, four bolts.</h1>
<p class='lede'>Everything drops into the housing body from one side. Tools: %s.</p>
<div class='cols'><div>%s<p class='cap'>Exploded view. Colours match the pictures in each step.</p></div>
<div><h3>Print settings</h3>
<ul><li>PETG, 0.4 mm nozzle. No part needs support.</li>
<li><b>Rotor:</b> flat face on the bed, 100%% infill, 0.1 mm layers so the upper cup lips (a %.0f degree overhang) print clean.</li>
<li><b>Body:</b> outer face on the bed. <b>Cover:</b> inner face on the bed. <b>Stand:</b> base on the bed. 0.2 mm layers, 4 walls, 30%% infill.</li>
<li>The liner in the stand is geometry, not infill: keep at least 2 walls so its %.3f in sheets print solid, and check the facesheet holes are open.</li></ul>
<h3>Before you start</h3>
<ul><li>Check each bearing seat and the nozzle slot for strings. Do not sand the ribs in the bearing seats.</li>
<li>Check the nozzle throat with a pin gauge and blow the bore out.</li></ul></div></div>
<h2>Parts</h2>%s
""" % ("; ".join(TOOLS), img("exploded", "Exploded view", "mid", max_px=1000, ground="#F6F2EF"), V["Bucket Exit Angle"], V["TPMS Wall Thickness"], bom_table())
    body = []
    for i, (pic, name, text, parts, check) in enumerate(steps):
        body.append("<div class='step'><div>%s</div><div><div class='num'>%d</div><h3>%s</h3><p>%s</p><p><b>Parts:</b> %s</p><p><b>Check:</b> %s</p></div></div>"
                    % (img(pic, name, "stepimg", max_px=900, ground="#F6F2EF"), i + 1, name, text, "; ".join(parts), check))
    tail = """
<h2>Running it</h2>
<div class='warn'><b>Never open the air with the brake uncoupled.</b> Unloaded, the rotor reaches about %s rpm within seconds. Stand out of the plane
of the wheel, wear eye protection, and keep the regulator at or below %.0f psig.</div>
<ul><li>Expected at %.0f psig: about %s rpm and %.1f in lbf at the brake, %.0f SCFM of air.</li>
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
