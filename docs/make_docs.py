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
# The first layout (square housing on a silencer stand, commit f6f9aef), for comparison.
FIRST = json.load(open(os.path.join(ROOT, "ntop", "build", "material_baseline.json")))
FIRST_SIZE, FIRST_PRINT = (7.25, 4.0, 10.9), (7.25, 4.0, 5.75)

Ro, back, hc, ground = V["Housing Outer Radius"], V["Back Face Offset"], V["Chamber Half Width"], V["Ground Z"]
tip, width = V["Tip Radius"], V["Rotor Width"]
boss = V["Hub Boss Height"]
nozzle_len = V["Nozzle Inlet X"] - V["Nozzle Exit X"]
liner_depth = V["Liner Back Y"] - back
front = V["Coupling Nut Start Y"] + V["Coupling Nut Length"]      # end of the coupling nut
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


THROAT_DRILL = drill_name(V["Throat Diameter"])

# ---------------------------------------------------------------------------- bill of materials
BOM = [
    # item, description, size, quantity, how it is made / bought
    (1, "Housing body with skids", "%.2f in diameter x %.2f in deep; skids %.2f in long" % (2 * Ro, back + hc, body_print[2]), 1, "FDM print, PETG, no support, back face on the bed"),
    (2, "Housing cover", "%.2f in diameter x %.2f in, %.2f in bearing boss" % (2 * Ro, V["End Wall Thickness"], V["Cover Boss Y"] - V["Cover Front Y"]), 1, "FDM print, PETG, no support, inner face on the bed"),
    (3, "Rotor, %d buckets" % V["Bucket Count"], "%.2f in diameter x %.2f in" % (2 * tip, width + boss), 1, "FDM print, PETG, solid, 0.1 mm layers, flat face on the bed"),
    (4, "Exhaust liner, Schwarz P core", "%.2f in diameter x %.2f in" % (2 * Ro, liner_depth), 1, "FDM print, PETG, no support, back face on the bed"),
    (5, "Nozzle", "%s in square x %.2f in, 1/4-18 NPT inlet, %.4f in throat" % (frac(V["Nozzle Bar Size"]), nozzle_len, V["Throat Diameter"]), 1, "Machined, 6061-T6 cold finished bar, 3 axis mill, see nozzle_drawing.pdf"),
    (6, "Shoulder screw (the shaft), alloy steel", "%s in shoulder x %s in long, 5/16-18 thread" % (frac(V["Shaft Diameter"]), frac(V["Shoulder Length"])), 1, "Purchased"),
    (7, "Ball bearing R6-2Z, shielded", "3/8 x 7/8 x 9/32 in", 2, "Purchased"),
    (8, "Flat washer, 5/16, narrow (AN960-516)", "0.328 ID x %.3f OD x %.3f in" % (V["Shaft Washer Diameter"], V["Shaft Washer Thickness"]), 1, "Purchased. Not SAE: 11/16 in OD is too near the bearing outer ring"),
    (9, "Split lock washer, 5/16", "0.322 ID x %.3f OD x %.3f in" % (V["Shaft Lock Washer Diameter"], V["Shaft Lock Washer Thickness"]), 1, "Purchased"),
    (10, "Coupling nut, 5/16-18", "%s in hex x %s in long" % (frac(V["Coupling Nut Width"]), frac(V["Coupling Nut Length"])), 1, "Purchased. Check the hex: 7/16 in ones are sold too"),
    (11, "Hex head cap screw, 1/4-20, grade 5", "%s in long" % frac(V["Bolt Length"]), 4, "Purchased"),
    (12, "Flat washer, 1/4 SAE", "0.281 ID x %.3f OD x %.3f in" % (V["Washer Outer Diameter"], V["Washer Thickness"]), 8, "Purchased"),
    (13, "Lock nut, nylon insert, 1/4-20", "7/16 in hex x %s in" % frac(V["Nut Height"]), 4, "Purchased"),
]
TOOLS = ["two 7/16 in wrenches", "3/16 in hex key", "1/2 in wrench", "%s in wrench" % frac(V["Nozzle Bar Size"]), "vice", "3/8 in reamer",
         "torque driver (10 to 20 in lbf)", "0.030 in feeler gauge", "%s drill (its shank is the pin gauge for the throat)" % THROAT_DRILL]
NOT_SUPPLIED = ("a 1/4 NPT male air fitting to suit the supply hose and thread sealant; two 1/4 in screws or clamps to hold the skids down; "
                "a 1/2 in socket or coupling for the brake, with a way to keep it on the nut; a tachometer for the first run; "
                "a guard round the plane of the wheel; eye and ear protection")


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
img.tall{max-height:4.1in}img.p1{max-height:2.1in}img.mid{max-height:3.6in}img.short{max-height:1.7in}img.stepimg{max-height:2.4in}img.small{max-height:2.5in}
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
    pmax = max(r["peak_power_hp"] for r in LHS) * 1.05
    emax = max(r["energy_ft_lbf"] for r in LHS) * 1.05 / 1000
    p = ch.Plot(360, 146, (0, pmax), (0, emax), "Peak brake power, hp", "Energy in 30 s, 1,000 ft lbf")
    p.axes()
    p.dots([(r["peak_power_hp"], r["energy_ft_lbf"] / 1000) for r in no], 1.8, ch.GREY, hollow=True)
    p.dots([(r["peak_power_hp"], r["energy_ft_lbf"] / 1000) for r in ok], 2.0, ch.BLUE,
           tip=lambda i: "%.2f hp, %s ft lbf" % (ok[i]["peak_power_hp"], ch.fmt(ok[i]["energy_ft_lbf"])))
    p.marker(P["peak_power_hp"], P["energy_ft_lbf"] / 1000, "Chosen design", dx=-9, dy=-7, anchor="end")
    p.legend([("meets every limit (%d)" % len(ok), "dot", ch.BLUE), ("breaks a limit (%d)" % len(no), "ring", ch.GREY)])
    return p.svg()


def chart_sensitivity():
    names = {"throat_dia": "Throat diameter", "area_ratio": "Nozzle area ratio", "pitch_radius": "Pitch radius",
             "bucket_count": "Bucket count", "width_ratio": "Bucket width", "exit_angle": "Bucket exit angle",
             "web_thickness": "Web thickness", "speed_ratio": "Speed held by brake"}
    rows = [(names[k], ch.spearman([r[k] for r in LHS], [r["peak_power_hp"] for r in LHS])) for k in names]
    rows.sort(key=lambda r: -abs(r[1]))
    return ch.hbars(rows, 360, 17, 122, vmax=1.0)


def chart_spinup():
    tr = P["trace"]
    p = ch.Plot(360, 134, (0, RIG["test_seconds"]), (0, max(t[2] for t in tr) * 1.18), "Time from opening the air, s", "Brake power, hp")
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
    p = ch.Plot(360, 132, (1, 16), (0, ymax), "Frequency, kHz", "Attenuation, dB")
    p.axes()
    p.line([(s[0] / 1000, s[2]) for s in sp], ch.GREY, 2, dash="4 3")
    p.line([(s[0] / 1000, s[4]) for s in sp], ch.BLUE, 2)
    p.vline(LN["target_hz"] / 1000, "bucket tone %.1f kHz" % (LN["target_hz"] / 1000))
    p.legend([("at %d dB in the gap" % LN["duct_sound_level_db"], "line", ch.BLUE), ("small signal", "dash", ch.GREY)], x=p.w - 150)
    return p.svg()


def chart_torque():
    cv = [c for c in P["curve"] if c[2] >= 0]
    p = ch.Plot(360, 134, (0, max(c[0] for c in cv) / 1000 * 1.02), (0, max(c[2] for c in cv) * 1.2), "Speed, 1,000 rpm", "Shaft power, hp")
    p.axes()
    p.line([(c[0] / 1000, c[2]) for c in cv], wash=True)
    p.marker(P["speed_rpm"] / 1000, P["peak_power_hp"], "Brake holds %s rpm" % ch.fmt(round(P["speed_rpm"], -2)), dx=0, dy=-11, anchor="middle")
    p.vline(P["free_run_rpm"] / 1000, None)
    p.label(P["free_run_rpm"] / 1000, 0.6 * P["peak_power_hp"], "free run", dx=-5, dy=0, anchor="end", weight="400", color=ch.MUTED, size=9.5)
    return p.svg()


# ---------------------------------------------------------------------------- report
def free_run(psig, vent=None):
    """Free-run speed (rpm) and stress over print strength of the built motor, brake off, at a supply pressure."""
    r = turbine.evaluate(DOC["design_frozen"], rig={"supply_psig": psig}, coef={"vent_coef": vent} if vent else None)
    return r["free_run_rpm"], r["free_run_stress_ratio"]


def safe_unloaded_psig(vent, limit=0.8):
    """Highest supply pressure at which the unloaded rotor stays at or below `limit` of the print strength."""
    lo, hi = 5.0, 150.0
    for _ in range(30):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if free_run(mid, vent)[1] <= limit else (lo, mid)
    return lo


def facts():
    """Numbers both documents quote, worked out once."""
    rb = sorted(r["peak_power_hp"] for r in ROBUST)
    re_ = sorted(r["energy_ft_lbf"] for r in ROBUST)
    n = len(rb)
    at_reg = [r for r in ROBUST if r["supply_psig"] <= RIG["supply_psig"]]
    low = params.UNCERTAIN["vent_coef"][0]
    rel = (P["jet_speed_ft_s"] - P["bucket_speed_ft_s"]) * 0.3048
    t_rel = (P["jet_temp_F"] - 32) / 1.8 + 273.15 + rel * rel / (2 * 1004.7)
    gap = min(V["Side Clearance"], V["Tip Clearance"])
    return dict(
        p5=rb[n // 20], p50=rb[n // 2], p95=rb[-n // 20], e50=re_[n // 2], samples=n,
        burst_all=100.0 * sum(r["free_run_stress_ratio"] > 1 for r in ROBUST) / n,
        burst_reg=100.0 * sum(r["free_run_stress_ratio"] > 1 for r in at_reg) / max(len(at_reg), 1),
        fr20=free_run(20.0)[0], fr20_low=free_run(20.0, low)[0], fr_low=free_run(RIG["supply_psig"], low)[0],
        safe=safe_unloaded_psig(None), safe_low=safe_unloaded_psig(low),
        bucket_F=(t_rel - 273.15) * 1.8 + 32,
        pairs=AUDIT["pairs"], press=len(AUDIT["press_fits_found"]), audit_ok=AUDIT["ok"], envelope=gap - 0.005,
        holes=LINER_CHECK["endo_holes"] + LINER_CHECK["exo_holes"], holes_ok=LINER_CHECK["all_holes_open"],
        wall_min=LINER_CHECK["wall_thickness_min_in"], open_area=LINER_CHECK["open_area_pct_of_lined_area"],
        checks=NB["design_checks"],
    )


def report():
    kw, kj = P["peak_power_W"], P["energy_J"] / 1000
    title = "Hackallax air motor: design report"
    F = facts()
    ok = [r for r in LHS if feasible(r)]
    drivers = sorted(((k, ch.spearman([r[k] for r in ROBUST], [r["peak_power_hp"] for r in ROBUST])) for k in params.UNCERTAIN), key=lambda t: -abs(t[1]))
    nice = {"supply_psig": "supply pressure", "line_drop_psi": "air line loss", "rig_inertia_lb_in2": "rig inertia", "nozzle_cv": "nozzle velocity coefficient",
            "nozzle_cd": "nozzle discharge coefficient", "bucket_k": "bucket friction", "vent_coef": "bucket windage", "bearing_drag_in_lbf": "bearing drag",
            "splitter_loss": "splitter loss", "disc_cm": "disc friction", "exhaust_k": "exhaust loss", "strength_psi": "print strength"}
    geometries = len({(round(r["pitch_radius"], 2), int(round(r["bucket_count"])), round(r["throat_dia"], 3)) for r in CHOSEN["pareto"]})
    bar = frac(V["Nozzle Bar Size"])
    p1 = """
<div class='eyebrow'>Hackallax air motor · design report · %(date)s</div>
<h1>A single-jet Pelton air turbine,<br>sized for a 30 second run.</h1>
<p class='lede'>Four printed parts, one machined nozzle and standard inch hardware. One compressed air jet drives a %(n)d bucket printed rotor
on two ball bearings inside a round housing %(dia).1f in across; the exhaust leaves through a Schwarz P acoustic liner bolted to its back.
Nothing has been built or tested yet: every number here is a prediction from the model, and the rig figures are assumptions.</p>
<div class='tiles'>
 <div class='tile'><div class='k'>Peak brake power</div><div class='v'>%(hp).2f hp</div><div class='u'>%(w).0f W; %(p50).2f hp at the sample median</div></div>
 <div class='tile'><div class='k'>Energy in 30 s</div><div class='v'>%(e)s</div><div class='u'>ft lbf (%(kj).1f kJ), from rest</div></div>
 <div class='tile'><div class='k'>Running speed</div><div class='v'>%(rpm)s</div><div class='u'>rpm; 95%% of it in %(t95).1f s</div></div>
 <div class='tile'><div class='k'>Air used</div><div class='v'>%(scfm).0f SCFM</div><div class='u'>at %(psig).0f psig supply, 1/4 NPT</div></div>
</div>
<div class='cols3'>
 <div>
  %(hero)s
  <p class='cap'>From the output side: cover (off-white) on the housing body (light grey), nozzle (dark blue).</p>
 </div>
 <div>
  %(back)s
  <p class='cap'>From the back: the liner (grey) with its outlet slot at the top, the four lock nuts and the rear foot.</p>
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
   <li><b>Shaft:</b> a 3/8 in shoulder screw. Its coupling nut clamps bearing, rotor and bearing against the screw head over a lock washer. The nut's 1/2 in hex is the output, and the rotor turns the way that tightens it.</li>
   <li><b>Housing:</b> a round body and a flat cover, %(endwall).2f in end walls stiffened by ribs from each bearing boss. The walls sit close to the buckets, where a gap costs power, and step away over the web.</li>
   <li><b>Nozzle:</b> the one machined part, from %(bar)s in square bar. The chamber is as wide as the bar, so the cover holds it on its seat; ribs centre it and one bolt through a notch keys it.</li>
  </ul>
 </div>
 <div>
  <ul>
   <li><b>Stand:</b> two skids printed with the body hold the housing %(gc).2f in off the ground. Each has a hold-down hole in front of the cover, and a foot under the liner stops the motor tipping back.</li>
   <li><b>Fasteners:</b> four identical 1/4-20 bolts with lock nuts clamp cover, body and liner: heads at the front, nuts on the flat back, all reached with a 7/16 in wrench.</li>
   <li><b>Printing:</b> every part sits flat on the bed; the largest is %(bx).0f x %(bz).0f mm, inside a 256 mm Bambu Lab bed. The upper bucket cups are a steep overhang: print one bucket first.</li>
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
<p class='cap'>Volumes are measured on the nTop bodies; infill only lowers the weights.</p>
""" % dict(date="29 November 2026", n=V["Bucket Count"], dia=2 * Ro, endwall=V["End Wall Thickness"], gc=V["Ground Clearance"], bar=bar,
           bx=body_print[0] * 25.4, bz=body_print[1] * 25.4,
           h0=FIRST_SIZE[2], h1=overall[2], l0=FIRST_SIZE[0], d0=FIRST_SIZE[1], l1=overall[0], d1=overall[1],
           v0=FIRST["total_in3"], k0=FIRST["total_g"] / 1000, v1=MAT["total_in3"], k1=MAT["total_g"] / 1000,
           w0=", ".join(ch.fmt(round(FIRST["parts"][k]["weight_g"])) for k in ("Housing Body", "Housing Cover", "Rotor", "Liner Stand")),
           w1=", ".join(ch.fmt(round(grams(k))) for k in ("Housing Body", "Housing Cover", "Rotor", "Exhaust Liner")),
           p0=" x ".join("%g" % v for v in FIRST_PRINT) + " in (stand)", p1=" x ".join("%.1f" % v for v in body_print) + " in (body)",
           hp=P["peak_power_hp"], w=kw, p50=F["p50"], e=ch.fmt(round(P["energy_ft_lbf"], -2)), kj=kj,
           rpm=ch.fmt(round(P["speed_rpm"], -2)), t95=P["time_to_95pct_s"], scfm=P["flow_scfm"], psig=RIG["supply_psig"],
           hero=img("hero", "Assembly from the front", "p1", max_px=800, ground="#F6F2EF"), back=img("back", "Assembly from the back", "p1", max_px=800, ground="#F6F2EF"),
           section=img("section_jet", "Section through the jet", "p1", max_px=900, ground="#F6F2EF"),
           mach=P["exit_mach"])

    margins = [
        ("Where the jet's power goes", "%s W in the jet" % ch.fmt(round(P["jet_power_hp"] * 745.7, -1)),
         "buckets take %s W; windage %s, disc %s, bearings %s; brake %s W"
         % (ch.fmt(round(P["bucket_power_W"])), ch.fmt(round(P["windage_W"])), ch.fmt(round(P["disc_W"])), ch.fmt(round(P["bearing_W"])), ch.fmt(round(P["peak_power_W"])))),
        ("Rotor stress at running speed", "%s psi" % ch.fmt(P["stress_psi"]), "%s psi allowed (PETG, safety factor %.1f)" % (ch.fmt(P["allowable_psi"]), HW["burst_safety"])),
        ("Rotor if the brake lets go", "%s rpm free run" % ch.fmt(round(P["free_run_rpm"], -2)),
         "%.0f%% of print strength at nominal windage; past it in %.0f%% of samples"
         % (100 * P["free_run_stress_ratio"], F["burst_all"])),
        ("Bearing speed", "%s rpm" % ch.fmt(round(P["speed_rpm"], -2)), "%s rpm limit used for an R6-2Z" % ch.fmt(HW["bearing_limit_rpm"])),
        ("Buckets", "%d" % V["Bucket Count"], "%.1f needed to catch the whole jet, times %.1f margin" % (P["min_bucket_count"], HW["bucket_margin"])),
        ("Exhaust back pressure", "%.2f psi" % P["back_pressure_psi"], "costs under 1%% of power; %.0f ft/s at the liner outlet, the smallest section" % P["duct_speed_ft_s"]),
        ("Housing ring as a shield", "%.2f in of PETG" % V["Wall Thickness"],
         "a shed bucket carries %.1f ft lbf, the rotor %s: untested, use a guard" % (P["bucket_energy_ft_lbf"], ch.fmt(round(P["rotor_energy_ft_lbf"], -1)))),
        ("Fits and clearances in nTop", "clean" if F["audit_ok"] and VERIFY["all_clear"] else "NOT CLEAN",
         "%d part pairs intersected: only the %d press fits overlap; %d checks pass"
         % (F["pairs"], F["press"], F["checks"])),
    ]
    p2 = """
<div class='eyebrow'>Sizing</div>
<h2 style='border:0;margin-top:.12in'>The model</h2>
<p>An analytical model predicts the run from rest (<b>model/turbine.py</b>). The supply is %(psig).0f psig less a line loss that grows with flow squared.
The nozzle is choked and isentropic with a velocity coefficient; the jet reaches %(vj)s ft/s. Bucket force is the Pelton momentum change
(V - U)(1 + k cos &beta;) with losses for bucket width and count, wheel curvature, lip cutting and the printed splitter edge. Windage, disc
friction and bearing drag come off the shaft, in casing air whose temperature follows from the energy balance. The brake torque rises with
speed. Rotor and rig inertia are integrated over the 30 s, so <b>energy counts the spin-up</b>.</p>
<h2>Dakota: sample, then optimise</h2>
<div class='cols'>
 <div class='card'><h3>1,000 Latin hypercube samples, eight variables</h3>%(c1)s
  <p class='cap'>%(nok)d of 1,000 samples meet every limit. Power and energy rise together: little to trade between them.</p></div>
 <div class='card'><h3>What moves peak power (rank correlation)</h3>%(c2)s
  <p class='cap'>Over all 1,000 samples: hold the wrong speed and power falls away; a larger throat passes more air. The lost-brake limit, not the 5/32 in cap, stops the throat growing.</p></div>
</div>
<p>A multi-objective genetic algorithm (Dakota MOGA, %(evals)s evaluations, started from the best samples) maximised peak power and 30 s energy
together under %(nlim)d limits. Its front is %(front)s. That design was rounded to drill sizes and 0.01 in and polished on that grid.
<b>One limit sets the size:</b> with the brake off, the rotor at its free-run speed must stay a factor %(frs).2f below the print's strength.
Without it the optimum is a %(freedia).1f in wheel making %(freehp).2f hp that would reach %(freerpm)s rpm unloaded against a burst estimate of
%(freeburst)s rpm. With it the motor makes %(hp).2f hp: %(cost).0f%% of the power is the price of surviving a lost brake at the nominal
coefficients. Page 3 says how firm that is.</p>
<div class='cols'>
 <div class='card'><h3>The run: brake power from rest</h3>%(c3)s
  <p class='cap'>Rotor inertia %(inertia).2f lb in&sup2; plus %(rig).1f assumed for the rig: the spin-up costs %(loss).0f%% of the energy.</p></div>
 <div class='card'><h3>Shaft power against speed</h3>%(c4)s
  <p class='cap'>Within 3%% of peak from %(lo)s to %(hi)s rpm. With no brake it runs away to %(free)s rpm.</p></div>
</div>
<h2>Margins at the chosen design</h2>
<table class='data'><colgroup><col style='width:29%%'><col style='width:19%%'><col></colgroup><thead><tr><th>Check</th><th>Value</th><th>Limit or note</th></tr></thead><tbody>%(margins)s</tbody></table>
""" % dict(psig=RIG["supply_psig"], vj=ch.fmt(round(P["jet_speed_ft_s"], -1)), c1=chart_design_space(), c2=chart_sensitivity(),
           nok=len(ok), evals=ch.fmt(CHOSEN["evaluations"]), nlim=len([k for k in P if k.startswith("g_")]),
           front=("one design: power and energy rise together" if geometries == 1 else "%d designs within 1%% of each other" % geometries),
           frs=HW["free_run_safety"], hp=P["peak_power_hp"],
           cost=100 * (1 - P["peak_power_hp"] / FREE["peak_power_hp"]), freehp=FREE["peak_power_hp"], freedia=2 * FREE["tip_radius"],
           freerpm=ch.fmt(round(FREE["free_run_rpm"], -2)), freeburst=ch.fmt(round(FREE["burst_rpm"], -2)),
           c3=chart_spinup(), c4=chart_torque(),
           inertia=P["rotor_inertia_lb_in2"], rig=RIG["rig_inertia_lb_in2"],
           loss=100 * (1 - P["energy_ft_lbf"] / (P["peak_power_hp"] * 550 * RIG["test_seconds"])),
           lo=ch.fmt(round(min(c[0] for c in P["curve"] if c[2] >= 0.97 * max(x[2] for x in P["curve"])), -2)),
           hi=ch.fmt(round(max(c[0] for c in P["curve"] if c[2] >= 0.97 * max(x[2] for x in P["curve"])), -2)),
           free=ch.fmt(round(P["free_run_rpm"], -2)),
           margins="".join("<tr><td>%s</td><td class='n'>%s</td><td>%s</td></tr>" % m for m in margins))

    fits = [
        ("Bearing in printed seat", "0.875 in bearing, %.3f in seat, %d crush ribs %.3f in proud of the bearing a side" % (2 * V["Seat Radius"], V["Crush Rib Count"], V["Crush Rib Interference"] / 2),
         "Grips if the seat prints 0.004 in large, clears between the ribs if it prints 0.004 in small."),
        ("Bearings and rotor on shaft", "0.3750 in bores on a 0.371 to 0.373 in shoulder; rotor bore printed %.3f in under, then reamed" % V["Bore Ream Allowance"],
         "Slip fits, clamped endwise by the nut over a lock washer; a %.2f in relief clears the outer ring." % V["Relief Depth"]),
        ("Bearing stack", "%.3f in hub boss; shoulder stops %.2f in short; %.3f in end float at bearing B" % (boss, V["Clamp Gap"], V["Bearing End Float"]),
         "The nut clamps the stack, not the shoulder. The cover goes over bearing B last, so the prints cannot squeeze the bearings."),
        ("Rotor in casing", "%.2f in at the tips, %.3f in beside rim and buckets" % (V["Tip Clearance"], V["Side Clearance"]), "Several print tolerances, small enough to limit windage. The side gap follows from the bar size."),
        ("Cover, body and liner", "0.281 in holes for 1/4 in bolts; screw head %.2f in from the liner" % (V["Duct Gap"] - V["Screw Head Height"] + V["End Wall Thickness"]),
         "Bearing B centres the cover before the bolts are tightened."),
        ("Nozzle in slot", "%s in bar on the slot floor, %.3f in under the cover, four ribs at %.3f in a side" % (bar, V["Nozzle Clamp Gap"], V["Crush Rib Interference"] / 2),
         "Floor, lower wall and shoulder are datums A, B, C. The cover's ear and one bolt hold the bar down."),
    ]
    p3 = """
<div class='eyebrow'>Exhaust liner, fits and limits</div>
<h2 style='border:0;margin-top:.12in'>Schwarz P acoustic liner</h2>
<div class='cols'>
 <div>
  <p>The exhaust leaves through a window low in the back wall, runs %(len).1f in up a %(gap).2f in gap and out at the top. The far wall
  of the gap is the liner, laid out as in the thesis this follows (Swanson, 2023): a %(fs).3f in facesheet over a one-cell-deep Schwarz P
  core (%(cell).3f in cells, %(wall).3f in walls), a solid back and a rim. The thesis drilled one generic hole pattern, so some holes met a
  wall. Here holes and lattice share <b>the same cell coordinates</b>: a %(endo).3f in hole on every cell centre and a %(exo).3f in hole on
  every corner, one for each of the lattice's two channel networks. All %(holes)d were checked: %(holesok)s.</p>
 </div>
 <div>
  <p>The buckets chop the jet %(bpf)s times a second; cell size and corner holes put a resonance there. The liner is narrow-band: by
  Sabine's lined-duct estimate it keeps half its peak from %(blo).1f to %(bhi).1f kHz (the tone from %(rlo)s to %(rhi)s rpm). That estimate
  reads %(db1).0f dB at the tone, but it is far outside its tested range, the thin walls pass sound the liner never sees and the jet's
  broadband noise is untreated: <b>expect of the order of 10 dB off the tone; not measured.</b> The outlet is %(ratio).0f nozzle exit
  areas: %(bp).2f psi of back pressure, under 1%% of power.</p>
 </div>
</div>
<div class='cols'>
 <div class='card'><h3>Sabine estimate for the lined gap</h3>%(c5)s</div>
 <div>
  <div class='cols' style='gap:.1in'><div>%(liner)s</div><div>%(liner2)s</div></div>
  <p class='cap'>Left: cut through back wall, gap and liner. Right: the core at half depth; its wall measures %(wmin).3f in at the thinnest.</p>
 </div>
</div>
<h2>Fits and tolerances</h2>
<table class='data'><thead><tr><th>Joint</th><th>Sizes</th><th>Why</th></tr></thead><tbody>%(fits)s</tbody></table>
<h2>Assumed, not verified, and what to do first</h2>
<div class='cols'>
 <div>
  <ul>
   <li><b>Rig:</b> %(psig).0f psig supply, a 1/4 NPT line losing %(drop).0f psi at %(dflow).0f SCFM, a brake whose torque rises with speed, %(rig).1f lb in&sup2; of rig inertia. All in model/params.py.</li>
   <li><b>Spread:</b> over %(ns)d samples of rig, loss coefficients and print strength, peak power runs %(p5).2f to %(p95).2f hp (5%% to 95%%), median %(p50).2f; %(d1)s and %(d2)s drive it.</li>
   <li><b>Not modelled, no CFD:</b> air leaving the cover side of the buckets must cross the wheel to reach the window; the buckets run near %(tb).0f &deg;F.</li>
  </ul>
 </div>
 <div>
  <div class='warn'><b>A lost brake is a burst case.</b> Unloaded at %(psig).0f psig the rotor reaches about %(free)s rpm: %(fsr).0f%% of the print's
  strength at the assumed windage, past it in %(burst).0f%% of the uncertainty sample, and the housing would not hold its %(ke)s ft lbf. Guard it,
  stay out of the wheel's plane, retain the brake coupling, keep a hand on the valve, wear eye and ear protection.</div>
  <ul>
   <li><b>First run:</b> unloaded at 20 psig with a tachometer. About %(fr20)s rpm means windage is as assumed; near %(fr20low)s rpm it is low: then never unloaded above %(safelow).0f psig.</li>
   <li><b>Hold the skids down:</b> the reaction torque, up to %(stall).0f in lbf at stall, is more than the weight resists.</li>
  </ul>
 </div>
</div>
""" % dict(fs=V["Facesheet Thickness"], cell=V["Unit Cell Size"], wall=V["TPMS Wall Thickness"], endo=V["Endo Hole Diameter"], exo=V["Exo Hole Diameter"],
           holes=F["holes"], holesok=("each opens into its own channel" if F["holes_ok"] else "SOME ARE BLOCKED"),
           bpf=ch.fmt(round(LN["target_hz"], -1)), fexo=ch.fmt(round(LN["exo_resonance_hz"], -1)), fendo=ch.fmt(round(LN["endo_resonance_hz"], -1)),
           blo=LN["band_low_hz"] / 1000, bhi=LN["band_high_hz"] / 1000,
           rlo=ch.fmt(round(LN["band_low_hz"] * 60 / V["Bucket Count"], -2)), rhi=ch.fmt(round(LN["band_high_hz"] * 60 / V["Bucket Count"], -2)),
           len=LN["liner_length"], gap=LN["duct_gap"], wo=LN["outlet_width"], ratio=LN["outlet_area"] / (math.pi / 4 * V["Exit Diameter"] ** 2),
           db1=LN["attenuation_db_at_target_loud"], c5=chart_liner(), wmin=F["wall_min"],
           liner=img("liner_depth", "Section through the liner", "short", max_px=700, ground="#F6F2EF"),
           liner2=img("liner_cut", "The liner core cut at half depth", "short", max_px=700, ground="#F6F2EF"),
           bp=P["back_pressure_psi"],
           fits="".join("<tr><td class='n' style='white-space:normal'>%s</td><td>%s</td><td>%s</td></tr>" % f for f in fits),
           psig=RIG["supply_psig"], drop=RIG["line_drop_psi"], dflow=RIG["line_drop_scfm"], rig=RIG["rig_inertia_lb_in2"],
           ns=F["samples"], p5=F["p5"], p95=F["p95"], p50=F["p50"], d1=nice[drivers[0][0]], d2=nice[drivers[1][0]], tb=F["bucket_F"],
           free=ch.fmt(round(P["free_run_rpm"], -2)), fsr=100 * P["free_run_stress_ratio"], burst=F["burst_all"],
           ke=ch.fmt(round(P["rotor_energy_free_run_ft_lbf"], -1)),
           fr20=ch.fmt(round(F["fr20"], -2)), fr20low=ch.fmt(round(F["fr20_low"], -2)), safelow=F["safe_low"],
           stall=P["stall_torque_in_lbf"])
    pages = [page(b, i + 1, 3, "Hackallax air motor · design report") for i, b in enumerate((p1, p2, p3))]
    with open(os.path.join(HERE, "report.html"), "w", encoding="utf-8") as f:
        f.write(html(title, pages))


# ---------------------------------------------------------------------------- assembly instructions
def assembly():
    F = facts()
    bar = frac(V["Nozzle Bar Size"])
    steps = [
        ("step1", "Bearing A, and the rotor bore",
         "Press one bearing into the boss inside the housing body until it sits on the back wall. A vice with a flat block does it: the six ribs in the "
         "seat give as the bearing goes in. Do not press the other bearing into the cover; it goes on the shaft in step 3. Ream the rotor bore with a "
         "3/8 in reamer so the rotor slides on the shoulder screw.",
         ["Housing body (1), one bearing (7), rotor (3)"],
         "The bearing is square in its seat, turns freely and stands %.3f in proud of its boss. Balance: with the rotor on the shoulder screw held level, "
         "it should not always stop with the same bucket down." % V["Side Clearance"]),
        ("step2", "Air fitting and nozzle",
         "Hold the nozzle bar in the vice and thread the 1/4 NPT air fitting into it with sealant. Lay the body on its back. Press the nozzle into its "
         "slot, nose toward the chamber and notch toward the shaft, hard against the step and down onto the slot floor: four small ribs grip it.",
         ["Nozzle (5), air fitting (not supplied)"],
         "The bar's front face is flush with the body's front face to the touch (%.3f in under), the same at both ends, and never proud. The notch lines "
         "up with the bolt hole." % V["Nozzle Clamp Gap"]),
        ("step3", "Shaft, rotor and bearing B",
         "Stand the body on its skids. From the back, push the shoulder screw through bearing A. From the front, slide on the rotor, flat face first, "
         "then the second bearing, the narrow flat washer, the lock washer and the coupling nut. Hold the screw with the 3/16 in hex key and tighten "
         "the nut to 12 in lbf: the lock washer just flat. Put a paint line across nut and washer.",
         ["Shoulder screw (6), bearing (7), flat washer (8), lock washer (9), coupling nut (10)"],
         "The cups at the bottom face the nozzle. The rotor spins freely and coasts. A %.3f in feeler passes between the nozzle nose and the bucket tips."
         % (V["Snout Clearance"] - 0.010)),
        ("step4", "Cover",
         "Push the cover over the coupling nut and onto bearing B, with its ear over the nozzle. Press at the boss, not the rim, until the cover sits "
         "flat on the body: the ribs in its seat grip the bearing and centre the cover.",
         ["Cover (2)"],
         "The cover sits flat all round, its four holes line up with the body's, and the rotor still spins freely."),
        ("step5", "Liner and the four bolts",
         "Hold the liner against the back of the body, outlet slot up and foot down. Put the four bolts through from the front: cover, body, liner. "
         "The bolt beside the nozzle passes through the notch in the nozzle and locks it in. Washer under each head, washer and lock nut behind the liner. "
         "Tighten a little at a time, crosswise, to 20 in lbf.",
         ["Exhaust liner (4), four bolts (11), eight washers (12), four lock nuts (13)"],
         "The nozzle cannot be pulled out. The rotor still spins freely; if it drags, loosen the bolts, spin it, and tighten them again."),
        ("step6", "Hold it down, guard it, couple the brake",
         "Stand the motor on its skids. Screw the front of each skid down through its hole and clamp each skid beside its web as well. Couple the brake "
         "to the coupling nut with a 1/2 in socket and fix the socket so it cannot slide off. Put the guard round the plane of the wheel. Seen from the "
         "output side the rotor turns counter-clockwise, which keeps the coupling nut tight under load.",
         ["Hold-down screws or clamps, brake coupling, guard (not supplied)"],
         "Skids held down, brake coupled and retained, guard in place before any air goes on."),
    ]
    head = """
<div class='eyebrow'>Hackallax air motor · assembly instructions</div>
<h1>Six steps, four bolts.</h1>
<p class='lede'>The shaft and rotor go together in the open body, where you can see them; then the cover, then the liner.</p>
<div class='cols'><div>%s<p class='cap'>Exploded view, in the order of assembly. Colours match the pictures in each step.</p>
<p><b>Tools:</b> %s.</p></div>
<div><h3>Print settings</h3>
<ul><li>PETG, 0.4 mm nozzle, Arachne walls (the default). Allow about a day of printer time.</li>
<li><b>Rotor:</b> flat face on the bed, solid, 0.1 mm layers. Each upper cup roof is a steep overhang (%.0f degrees from level): print one bucket first, and use supports in the cups if the roofs come out rough.</li>
<li><b>Body:</b> back face down, skids up. <b>Cover:</b> inner face down. <b>Liner:</b> back face down. 0.2 mm layers, 4 walls, 30%% infill, no support. The largest is %.0f x %.0f mm on the bed.</li>
<li><b>Liner:</b> its core is geometry, not infill. Check the %.3f in sheets printed solid and the facesheet holes are open.</li></ul>
<h3>Before you start</h3>
<ul><li>Measure the nozzle bar: %s in within 0.003 in, both ways. The shank of a %s drill (%.4f in) should just pass the throat. Blow the bore out.</li>
<li>Check each bearing seat and the nozzle slot for strings. Do not sand the ribs.</li></ul></div></div>
<h2>Parts</h2>%s
<p class='cap'>Not supplied: %s.</p>
""" % (img("exploded", "Exploded view", "small", max_px=1000, ground="#F6F2EF"), "; ".join(TOOLS), V["Bucket Exit Angle"],
       body_print[0] * 25.4, body_print[1] * 25.4, V["TPMS Wall Thickness"], bar, THROAT_DRILL, V["Throat Diameter"], bom_table(), NOT_SUPPLIED)
    body = []
    for i, (pic, name, text, parts, check) in enumerate(steps):
        body.append("<div class='step'><div>%s</div><div><div class='num'>%d</div><h3>%s</h3><p>%s</p><p><b>Parts:</b> %s</p><p><b>Check:</b> %s</p></div></div>"
                    % (img(pic, name, "stepimg", max_px=900, ground="#F6F2EF"), i + 1, name, text, "; ".join(parts), check))
    tail = """
<h2>Running it</h2>
<div class='warn'><b>Never open the air with the brake uncoupled or the guard off.</b> Unloaded at %(psig).0f psig the rotor reaches about %(free)s rpm within
seconds, which may be past what the print can stand. Stand out of the plane of the wheel, wear eye and ear protection, keep a hand on the air valve
and the regulator at or below %(psig).0f psig.</div>
<ul><li><b>First run:</b> unloaded, at 20 psig only, with a tachometer. About %(fr20)s rpm is as predicted; near %(fr20low)s rpm the casing drags less than assumed: then never run unloaded above %(safelow).0f psig.</li>
<li>Expected at %(psig).0f psig: about %(rpm)s rpm and %(tq).1f in lbf at the brake, %(scfm).0f SCFM. The exhaust blows up out of the top of the liner; frost at the nozzle is normal.</li>
<li>After a run, check the paint line on the coupling nut and the four lock nuts. To tighten the coupling nut, take the liner off: the hex key goes in from the back.</li></ul>
""" % dict(psig=RIG["supply_psig"], free=ch.fmt(round(P["free_run_rpm"], -2)), fr20=ch.fmt(round(F["fr20"], -2)), fr20low=ch.fmt(round(F["fr20_low"], -2)),
           safelow=F["safe_low"], rpm=ch.fmt(round(P["speed_rpm"], -2)), tq=P["brake_torque_in_lbf"], scfm=P["flow_scfm"])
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
