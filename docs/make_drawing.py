"""Draw the toleranced drawing of the machined nozzle: docs/nozzle_drawing.pdf, .svg, .png,
and a second, small sheet for the one flat cut on the shaft screw: docs/shaft_flat_drawing.*.

    python docs/make_drawing.py

Every size is read from ntop/build/notebook_values.json, which the notebook build writes
from the values nTop holds, so the drawing cannot drift from the model. The tolerances
are set here. Inch units, ASME Y14.5 style. Datum A is the face that sits on the slot
floor and datum C the shoulder that stops against the housing: those two seat. Datum B
is a side face: in the housing the bar is gripped between crush ribs on both side walls,
so B is the face the machinist measures from, not a seat. The throat is positioned from
A and B with basic dimensions. The views are scaled to the bar, so a 3/4, 7/8 or 1 in
bar fills the same sheet.
"""
import json
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Arc, Polygon, Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from drills import drill_name, NUMBER_DRILLS   # noqa: E402
with open(os.path.join(HERE, "..", "ntop", "build", "notebook_values.json")) as f:
    V = json.load(f)["values"]

INK, DIM, HATCH, BLUE, PAPER = "#0D0C0B", "#323232", "#9A9A9A", "#16489D", "#FFFFFF"
PM, DEG, DIA = "±", "°", "Ø"
bar, block_len, nose, nose_len = V["Nozzle Bar Size"], V["Nozzle Block Length"], V["Snout Size"], V["Snout Length"]
d_t, d_e, d_f, d_tap = V["Throat Diameter"], V["Exit Diameter"], V["Feed Bore Diameter"], V["Tap Drill Diameter"]
x0 = V["Nozzle Exit X"]
u_thr0, u_thr1, u_feed = V["Throat Start X"] - x0, V["Throat End X"] - x0, V["Feed Start X"] - x0
u_plen, total, u_notch = V["Plenum Start X"] - x0, V["Nozzle Inlet X"] - x0, V["Bolt X"] - x0
r_notch = V["Bolt Hole Diameter"] / 2
thread_len, plenum_depth, land = V["Inlet Thread Length"], V["Plenum Depth"], V["Throat Land"]
div_half, point_half = V["Divergence Half Angle"], V["Drill Point Half Angle"]
u_plen_cone = u_plen - (d_tap - d_f) / (2 * math.tan(math.radians(point_half)))
drill_depth = total - u_feed                 # feed drill, inlet face to where it reaches full diameter


def fmt(v, places=3):
    s = ("%." + str(places) + "f") % v
    return s[1:] if s.startswith("0.") else s


fig = plt.figure(figsize=(17, 11))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 17), ax.set_ylim(0, 11), ax.axis("off")
ax.add_patch(Rectangle((0, 0), 17, 11, fc=PAPER, ec="none"))
ax.add_patch(Rectangle((0.35, 0.35), 16.3, 10.3, fc="none", ec=INK, lw=1.2))


def line(pts, lw=1.1, color=INK, ls="-", z=3):
    xs, ys = zip(*pts)
    ax.plot(xs, ys, color=color, lw=lw, ls=ls, solid_capstyle="round", zorder=z)


def text(x, y, s, size=8.5, ha="center", va="center", color=DIM, weight="normal", rot=0):
    ax.text(x, y, s, fontsize=size, ha=ha, va=va, color=color, weight=weight, rotation=rot,
            family="DejaVu Sans", zorder=6)


def arrow(p, q, color=DIM):
    ax.annotate("", xy=q, xytext=p, arrowprops=dict(arrowstyle="-|>", color=color, lw=0.6,
                                                    shrinkA=0, shrinkB=0, mutation_scale=7), zorder=5)


def basic(x, y, s, size=8.5, rot=0):
    """A basic dimension: the value in a box."""
    ax.text(x, y, s, fontsize=size, ha="center", va="center", color=DIM, rotation=rot, family="DejaVu Sans", zorder=6,
            bbox=dict(boxstyle="square,pad=0.3", fc=PAPER, ec=DIM, lw=0.7))


def dim_h(xa, xb, y, label, ext_from, above=True, size=8.5, box=False):
    """Horizontal dimension between xa and xb at height y; extension lines from ext_from."""
    up = y > ext_from
    for x in (xa, xb):
        line([(x, ext_from + (0.05 if up else -0.05)), (x, y + (0.07 if up else -0.07))], 0.5, DIM)
    arrow(((xa + xb) / 2, y), (xa, y)), arrow(((xa + xb) / 2, y), (xb, y))
    (basic if box else text)((xa + xb) / 2, y + ((0.11 if above else -0.12) * (1.6 if box else 1)), label, size)


def dim_v(ya, yb, x, label, ext_from, left=True, size=8.5, box=False):
    out = x > ext_from
    for y in (ya, yb):
        line([(ext_from + (0.05 if out else -0.05), y), (x + (0.07 if out else -0.07), y)], 0.5, DIM)
    arrow((x, (ya + yb) / 2), (x, ya)), arrow((x, (ya + yb) / 2), (x, yb))
    (basic if box else text)(x + (-0.1 if left else 0.1) * (1.7 if box else 1), (ya + yb) / 2, label, size, rot=90)


def leader(tip, elbow, label, ha="left", size=8.5):
    arrow(elbow, tip)
    end = (elbow[0] + (0.25 if ha == "left" else -0.25), elbow[1])
    line([elbow, end], 0.6, DIM)
    text(end[0] + (0.05 if ha == "left" else -0.05), end[1], label, size, ha=ha)


def glyph(kind, x, y, s=0.085):
    """Geometric characteristic symbol drawn as line work, centred on (x, y)."""
    c = BLUE
    if kind == "position":
        ax.add_patch(plt.Circle((x, y), s * 0.75, fc="none", ec=c, lw=0.9, zorder=6))
        line([(x - s * 1.2, y), (x + s * 1.2, y)], 0.9, c, z=6), line([(x, y - s * 1.2), (x, y + s * 1.2)], 0.9, c, z=6)
    elif kind == "flatness":
        ax.add_patch(Polygon([(x - s * 1.2, y - s * 0.6), (x + s * 0.6, y - s * 0.6), (x + s * 1.2, y + s * 0.6), (x - s * 0.6, y + s * 0.6)],
                             closed=True, fc="none", ec=c, lw=0.9, zorder=6))
    elif kind == "perpendicular":
        line([(x - s, y - s * 0.8), (x + s, y - s * 0.8)], 0.9, c, z=6), line([(x, y - s * 0.8), (x, y + s)], 0.9, c, z=6)
    elif kind == "runout":
        ax.annotate("", xy=(x + s, y + s), xytext=(x - s, y - s),
                    arrowprops=dict(arrowstyle="-|>", color=c, lw=0.9, mutation_scale=7), zorder=6)


def fcf(x, y, kind, tol, datums=()):
    """Feature control frame with its lower-left corner at (x, y). Returns its width."""
    h, cells = 0.26, [0.30, 0.16 + 0.075 * len(tol)] + [0.24] * len(datums)
    cx = x
    for i, w in enumerate(cells):
        ax.add_patch(Rectangle((cx, y), w, h, fc=PAPER, ec=BLUE, lw=0.9, zorder=5))
        if i == 0:
            glyph(kind, cx + w / 2, y + h / 2)
        else:
            text(cx + w / 2, y + h / 2, tol if i == 1 else datums[i - 2], 8.5, color=INK)
        cx += w
    return cx - x


def boxed(x, y, letter):
    ax.add_patch(Rectangle((x, y), 0.26, 0.26, fc=PAPER, ec=BLUE, lw=0.9, zorder=6))
    text(x + 0.13, y + 0.13, letter, 9, color=INK, weight="bold")


def datum(x, y, letter, direction="down"):
    """Datum feature symbol: a filled triangle on the surface at (x, y) and a boxed letter."""
    dx, dy = {"down": (0, -1), "up": (0, 1), "left": (-1, 0), "right": (1, 0)}[direction]
    t = 0.09
    tri = [(x - t, y), (x + t, y), (x, y + dy * t * 1.6)] if dx == 0 else [(x, y - t), (x, y + t), (x + dx * t * 1.6, y)]
    ax.add_patch(Polygon(tri, closed=True, fc=BLUE, ec=BLUE, zorder=6))
    stem = (x + dx * 0.38, y + dy * 0.38)
    line([(x + dx * t * 1.6, y + dy * t * 1.6), stem], 0.9, BLUE, z=6)
    boxed(stem[0] - 0.13 + dx * 0.13, stem[1] - 0.13 + dy * 0.13, letter)


def centre(pts):
    line(pts, 0.5, BLUE, ls=(0, (12, 3, 2, 3)), z=2)


def hatched(pts):
    ax.add_patch(Polygon(pts, closed=True, fc="none", ec=INK, lw=1.2, hatch="////", zorder=3))
    ax.patches[-1]._hatch_color = matplotlib.colors.to_rgba(HATCH)


# Upper half of the air passage, exit to inlet: (distance from the exit face, radius)
prof = [(0, d_e / 2), (u_thr0, d_t / 2), (u_thr1, d_t / 2), (u_feed, d_f / 2),
        (u_plen_cone, d_f / 2), (u_plen, d_tap / 2), (total, d_tap / 2)]

# ---- Section A-A (front view): to the right is toward the inlet, Z up -------------------
S, ox, oy = round(2.0 / bar, 1), 2.6, 5.0     # view scale (the bar is drawn 2 in across), and where the exit centre sits on the sheet
P = lambda u, z: (ox + S * u, oy + S * z)     # noqa: E731
bottom, topf = oy - S * bar / 2, oy + S * bar / 2
notch = [(u_notch + r_notch * math.cos(math.pi * i / 24), bar / 2 - r_notch * math.sin(math.pi * i / 24)) for i in range(25)]
top_edge = [(total, bar / 2)] + notch + [(nose_len, bar / 2), (nose_len, nose / 2), (0, nose / 2)]
low_edge = [(0, -nose / 2), (nose_len, -nose / 2), (nose_len, -bar / 2), (total, -bar / 2)]
hatched([P(u, z) for u, z in top_edge] + [P(u, r) for u, r in prof])
hatched([P(u, z) for u, z in low_edge] + [P(u, -r) for u, r in reversed(prof)])
for u, r in prof[:-1]:                         # bore steps seen beyond the cut
    line([P(u, r), P(u, -r)], 0.7)
for i in range(1, 8):                          # the pipe thread, shown as fine lines
    u = total - thread_len * i / 8
    line([P(u, d_tap / 2), P(u, d_tap / 2 + 0.035)], 0.5, DIM), line([P(u, -d_tap / 2), P(u, -d_tap / 2 - 0.035)], 0.5, DIM)
centre([P(-0.25, 0), P(total + 0.25, 0)])
text(ox + S * total / 2, bottom - 1.28, "SECTION S-S", 10, color=INK, weight="bold")
dim_h(P(0, 0)[0], P(nose_len, 0)[0], bottom - 0.42, "%s %s.003" % (fmt(nose_len), PM), oy - S * nose / 2, above=False)
dim_h(P(nose_len, 0)[0], P(total, 0)[0], bottom - 0.42, "%s %s.010" % (fmt(block_len), PM), bottom, above=False)
dim_h(P(0, 0)[0], P(total, 0)[0], bottom - 0.86, "(%s)" % fmt(total), bottom, above=False)
dim_h(P(nose_len, 0)[0], P(u_notch, 0)[0], topf + 0.45, "%s %s.005" % (fmt(u_notch - nose_len), PM), topf)
dim_h(P(total - plenum_depth, 0)[0], P(total, 0)[0], topf + 0.45, fmt(plenum_depth, 2), topf)
dim_v(P(0, -nose / 2)[1], P(0, nose / 2)[1], ox - 0.5, "%s %s.003" % (fmt(nose), PM), ox)
leader(P(u_notch - r_notch * 0.7, bar / 2 - r_notch * 0.7), (P(u_notch, 0)[0] - 1.15, topf + 1.0),
       "R%s NOTCH, FULL WIDTH," % fmt(r_notch), ha="right")
text(P(u_notch, 0)[0] - 1.45, topf + 0.83, "CENTRE ON THIS FACE %s.005" % PM, 8.5, ha="right")
bxx = P((nose_len + total) / 2 + 0.3, 0)[0]
datum(bxx, bottom, "B", "down")
fcf(bxx + 0.3, bottom - 0.64, "perpendicular", ".003", ("A",))
datum(P(nose_len, 0)[0], oy - S * (bar / 2 + nose / 2) / 2, "C", "left")
ax.add_patch(plt.Circle(P(u_feed / 2 + 0.02, 0), S * 0.2, fc="none", ec=BLUE, lw=0.8, ls=(0, (6, 3)), zorder=4))
text(P(u_feed / 2 + 0.02, 0)[0] - S * 0.2 - 0.12, oy - S * 0.2 - 0.12, "F", 10, color=INK, weight="bold")

# ---- Top view, above the section ---------------------------------------------------------
ty = topf + 2.15 + S * bar / 2
T = lambda u, y: (ox + S * u, ty + S * y)     # noqa: E731
line([T(0, -nose / 2), T(nose_len, -nose / 2), T(nose_len, -bar / 2), T(total, -bar / 2), T(total, bar / 2),
      T(nose_len, bar / 2), T(nose_len, nose / 2), T(0, nose / 2), T(0, -nose / 2)], 1.2)
for du in (-r_notch, r_notch):
    line([T(u_notch + du, -bar / 2), T(u_notch + du, bar / 2)], 0.9)
for sgn in (1, -1):                            # hidden outline of the air passage
    line([T(u, sgn * r) for u, r in prof], 0.6, DIM, ls=(0, (5, 3)))
centre([T(-0.25, 0), T(total + 0.25, 0)])
centre([T(u_notch, -bar / 2 - 0.12), T(u_notch, bar / 2 + 0.12)])
for u in (-0.42, total + 0.42):                # cutting plane S-S (not A: A is a datum)
    line([T(u, 0), T(u, -0.02)], 1.6, BLUE)
    arrow(T(u, 0), T(u, 0.22), BLUE)
    text(T(u, 0)[0], T(0, 0.33)[1], "S", 10, color=INK, weight="bold")
dim_v(T(0, -bar / 2)[1], T(0, bar / 2)[1], T(total, 0)[0] + 1.05, "%s %s.003" % (fmt(bar), PM), T(total, 0)[0], left=False)
dim_v(T(0, -nose / 2)[1], T(0, nose / 2)[1], ox - 0.5, "%s %s.003" % (fmt(nose), PM), ox)
ax_x = T((nose_len + total) / 2 + 0.3, 0)[0]
datum(ax_x, ty - S * bar / 2, "A", "down")
fcf(ax_x + 0.3, ty - S * bar / 2 - 0.64, "flatness", ".003")
fx, fy = 0.75, ty - S * bar / 2 - 0.02          # shoulder squareness, called out on the top view
w = fcf(fx, fy, "perpendicular", ".003", ("A", "B"))
arrow((fx + w, fy + 0.13), T(nose_len, -nose / 2 - 0.1))
text(fx, fy - 0.14, "SHOULDER (DATUM C)", 7.5, ha="left")
text(ox + S * total / 2 + 0.9, ty + S * bar / 2 + 0.3, "TOP VIEW", 10, color=INK, weight="bold")

# ---- Inlet end view, lower right ---------------------------------------------------------
ex, ey = 9.9, 3.62
E = lambda y, z: (ex + S * y, ey + S * z)     # noqa: E731
ax.add_patch(Rectangle(E(-bar / 2, -bar / 2), S * bar, S * bar, fc="none", ec=INK, lw=1.2, zorder=3))
ax.add_patch(plt.Circle((ex, ey), S * d_tap / 2, fc="none", ec=INK, lw=1.1, zorder=3))
ax.add_patch(Arc((ex, ey), S * 0.54, S * 0.54, theta1=20, theta2=290, ec=INK, lw=0.6, zorder=3))
ax.add_patch(plt.Circle((ex, ey), S * d_f / 2, fc="none", ec=INK, lw=0.9, zorder=3))
ax.add_patch(plt.Circle((ex, ey), S * d_t / 2, fc="none", ec=INK, lw=0.9, zorder=3))
ax.add_patch(Rectangle(E(-nose / 2, -nose / 2), S * nose, S * nose, fc="none", ec=DIM, lw=0.6, ls=(0, (5, 3)), zorder=3))
line([E(-bar / 2, bar / 2 - r_notch), E(bar / 2, bar / 2 - r_notch)], 0.6, DIM, ls=(0, (5, 3)))
centre([E(-bar / 2 - 0.15, 0), E(bar / 2 + 0.15, 0)]), centre([E(0, -bar / 2 - 0.15), E(0, bar / 2 + 0.15)])
dim_h(E(-bar / 2, 0)[0], E(0, 0)[0], ey - S * bar / 2 - 0.42, fmt(bar / 2, 4), ey - S * bar / 2, above=False, box=True)
dim_v(E(0, -bar / 2)[1], E(0, 0)[1], ex + S * bar / 2 + 0.42, fmt(bar / 2, 4), ex + S * bar / 2, left=False, box=True)
datum(ex - S * bar / 2, ey + S * bar * 0.28, "A", "left")
datum(ex + S * bar * 0.3, ey - S * bar / 2, "B", "down")
text(ex, ey - S * bar / 2 - 0.95, "INLET END VIEW", 10, color=INK, weight="bold")
leader(E(0.19, 0.19), (ex + 1.05, ey + S * bar / 2 + 0.45), "1/4-18 NPT, %s EFFECTIVE THREAD" % fmt(thread_len, 2))
text(ex + 1.35, ey + S * bar / 2 + 0.28, "7/16 (%s) TAP DRILL, %s DEEP" % (fmt(d_tap), fmt(plenum_depth, 2)), 8.5, ha="left")
fcf(ex + 1.35, ey + S * bar / 2 + 0.62, "position", DIA + ".015", ("A", "B"))
leader(E(-d_f / 2 * 0.7, -d_f / 2 * 0.7), (ex - 1.0, ey - S * bar / 2 - 0.18),
       "%s%s DRILL, %s %s.005 DEEP" % (DIA, fmt(d_f), fmt(drill_depth), PM), ha="right")
text(ex - 1.3, ey - S * bar / 2 - 0.36, "FROM THE INLET FACE TO FULL DIAMETER", 7.5, ha="right")
fcf(ex - 2.55, ey - S * bar / 2 - 0.80, "position", DIA + ".010", ("A", "B"))

# ---- Detail F: the throat, enlarged -------------------------------------------------------
K, bx, by = 8.0, 10.5, 7.72
B = lambda u, z: (bx + K * u, by + K * z)     # noqa: E731
span, hh = u_feed + 0.06, 0.19
for sgn in (1, -1):
    hatched([B(u, sgn * r) for u, r in prof if u <= u_feed] + [B(span, sgn * d_f / 2), B(span, sgn * hh), B(0, sgn * hh)])
centre([B(-0.05, 0), B(span + 0.03, 0)])
right, mid_thr = bx + K * span, (u_thr0 + u_thr1) / 2
dim_v(B(0, -d_e / 2)[1], B(0, d_e / 2)[1], bx - 0.45, "%s%s +.0020/-.0000" % (DIA, fmt(d_e, 4)), bx)
arrow(B(mid_thr, 0), B(mid_thr, d_t / 2)), arrow(B(mid_thr, 0), B(mid_thr, -d_t / 2))
leader(B(mid_thr, d_t / 2), (right + 0.35, by + 1.05), "%s%s +.0020/-.0000 THROAT" % (DIA, fmt(d_t, 4)))
fcf(right + 0.65, by + 0.62, "position", DIA + ".004", ("A", "B"))
w = fcf(right + 0.65, by - 0.25, "perpendicular", ".002", ("A", "B"))
text(right + 0.65 + w + 0.1, by - 0.12, "EXIT FACE", 8, ha="left")
xa, xb, yd = B(u_thr0, 0)[0], B(u_thr1, 0)[0], by - K * hh - 0.3
line([(xb, by - K * hh - 0.05), (xb, yd - 0.07)], 0.5, DIM)
line([(xa, yd), (xb, yd)], 0.6, DIM)
arrow((xb + 0.3, yd), (xb, yd))
text(xb + 0.35, yd, "(%s) LAND" % fmt(land), 8.5, ha="left")
dim_h(B(0, 0)[0], B(u_thr0, 0)[0], by - K * hh - 0.3, "(%s)" % fmt(u_thr0), by - K * hh, above=False)
leader(B(u_thr0 / 2, (d_e + d_t) / 4), (bx - 0.75, by + K * hh + 0.3), "%d%s INCLUDED CONE" % (2 * div_half, DEG), ha="right")
leader(B((u_thr1 + u_feed) / 2, -(d_t + d_f) / 4), (right + 0.35, by - 0.95), "%d%s DRILL POINT" % (2 * point_half, DEG))
text(bx + K * span / 2, by + K * hh + 0.75, "DETAIL F   SCALE %g : 1" % K, 10, color=INK, weight="bold")

# ---- Notes and title block ---------------------------------------------------------------
_sizes = sorted(set(NUMBER_DRILLS) | {k / 64 for k in range(4, 21)})
d_nogo = min(x for x in _sizes if x >= d_t + 0.0020 - 1e-9)        # the next drill up that is past the throat's tolerance
go, nogo = (drill_name(x).upper().replace(" IN", "") for x in (d_t, d_nogo))
notes = [
    "NOTES",
    "1. MATERIAL: 6061-T6 ALUMINUM, %s IN SQUARE COLD FINISHED BAR. THE FOUR LONG FACES MAY" % fmt(bar),
    "   STAY AS STOCK IF THE BAR MEASURES %s %s.003 BOTH WAYS; OTHERWISE MILL TO SIZE, SQUARE WITHIN .003." % (fmt(bar), PM),
    "2. DIMENSIONS IN INCHES. INTERPRET PER ASME Y14.5-2018. THIRD ANGLE PROJECTION. BOXED DIMENSIONS ARE BASIC.",
    "3. IN THE PRINTED HOUSING DATUM A SEATS ON THE SLOT FLOOR AND DATUM C AGAINST A STEP. THE TWO SIDE FACES",
    "   (DATUM B AND THE ONE OPPOSITE) ARE GRIPPED BETWEEN CRUSH RIBS. THE THROAT IS LOCATED FROM A AND B.",
    "4. NOSE: %s SQUARE, SYMMETRICAL ABOUT THE THROAT WITHIN .005." % fmt(nose),
    "5. THROAT, CONES AND EXIT BORE: 63 MICROINCH Ra OR BETTER. ALL OTHER MACHINED SURFACES 125.",
    "6. EXIT EDGE SHARP AND BURR FREE: NO CHAMFER. BREAK ALL OTHER EDGES .010 MAX.",
    "7. DIVERGING CONE: %g DEGREE PER SIDE TAPERED END MILL FROM THE EXIT FACE, OR HELICAL INTERPOLATION." % div_half,
    "   CUT THROAT AND CONE IN ONE SETUP: CONE CONCENTRIC WITH THE THROAT WITHIN .002 TIR.",
    "8. THREE SETUPS ON A 3 AXIS MILL. (1) EXIT END UP: MILL THE NOSE, SPOT AND PECK DRILL THE THROAT %s (%s)" % (go, fmt(d_t, 4)),
    "   %s DEEP, CUT THE CONE. (2) INLET END UP: FEED DRILL TO DEPTH (IT MEETS THE THROAT), 7/16 TAP DRILL," % fmt(u_feed + 0.10, 2),
    "   CHAMFER THE MOUTH .03 x 45%s, TAP 1/4-18 NPT TO L1 GAUGE. (3) FLAT ON DATUM A: PLUNGE A 9/32 END MILL THROUGH" % DEG,
    "   AT THE EDGE FOR THE NOTCH, WHICH CLEARS A 1/4-20 BOLT (OR DRILL 9/32 ON THE JOINT WITH A SCRAP BLOCK CLAMPED ON).",
    "9. BLOW OUT THE BORE. THE SHANK OF A %s DRILL (%s) MUST PASS THE THROAT; A %s (%s) MUST NOT." % (go, fmt(d_t, 4), nogo, fmt(d_nogo, 4)),
]
y_notes = bottom - 1.28 - 0.30
pitch = min(0.158, (y_notes - 0.52) / (len(notes) - 1))
for i, n in enumerate(notes):
    text(0.6, y_notes - pitch * i, n, 6.9 if pitch > 0.14 else 6.4, ha="left", color=INK, weight="bold" if i == 0 else "normal")
tb = [("UNLESS NOTED", ".XX %s.01    .XXX %s.005    ANGLES %s1%s" % (PM, PM, PM, DEG)),
      ("SCALE", "%.1f : 1  (DETAIL F %g : 1) ON A 17 x 11 SHEET" % (S, K)),
      ("PART", "NOZZLE, AIR MOTOR"), ("DRAWING", "HACKALLAX-AM-005  REV C"), ("QUANTITY", "1")]
ax.add_patch(Rectangle((11.1, 0.35), 5.55, 1.75, fc=PAPER, ec=INK, lw=1.0, zorder=4))
for i, (k, v) in enumerate(tb):
    y = 0.35 + 1.75 - 0.35 * (i + 1)
    if i < len(tb) - 1:
        line([(11.1, y), (16.65, y)], 0.6, INK, z=5)
    text(11.2, y + 0.175, k, 7, ha="left")
    text(12.45, y + 0.175, v, 8.5, ha="left", color=INK, weight="bold" if k == "PART" else "normal")
line([(12.35, 0.35), (12.35, 2.1)], 0.6, INK, z=5)

for ext in ("pdf", "svg", "png"):
    fig.savefig(os.path.join(HERE, "nozzle_drawing." + ext), dpi=150, facecolor=PAPER)
print("nozzle drawing written: length %s, nose %s x %s, throat %s, exit %s" % (fmt(total), fmt(nose), fmt(nose_len), fmt(d_t, 4), fmt(d_e, 4)))


# =============================================================================================
# Second sheet: the flat on the shaft screw. The screw is a purchased part; the flat is the one
# thing cut on it. docs/shaft_flat_drawing.pdf, .svg, .png
# =============================================================================================
sh_d, sh_len = V["Shaft Diameter"], V["Shoulder Length"]
head_d, head_h = V["Screw Head Diameter"], V["Screw Head Height"]
thr_d, thr_len = V["Shaft Thread Diameter"], V["Shaft Thread Length"]
flat_depth, flat_len = V["Shaft Flat Depth"], V["Shaft Flat Length"]
AS_BOUGHT = 0.372                                   # the shoulder as it measures: 0.371 to 0.373 in
across = AS_BOUGHT - flat_depth
flat_max = math.floor((sh_len - V["Bearing Width"] - 0.02) * 20) / 20          # bearing A runs on the rest of the shoulder
flat_min = math.ceil((V["Shoulder End Y"] - V["Rotor Land Start Y"] + 0.05) * 20) / 20   # it must reach behind the rotor's land

fig2 = plt.figure(figsize=(11, 6.4))
ax = fig2.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 11), ax.set_ylim(0, 6.4), ax.axis("off")
ax.add_patch(Rectangle((0, 0), 11, 6.4, fc=PAPER, ec="none"))
ax.add_patch(Rectangle((0.3, 0.3), 10.4, 5.8, fc="none", ec=INK, lw=1.2))

# ---- side view: head on the left, thread on the right, the flat uppermost -------------------
S2, sx0, sy0 = 1.9, 0.95, 4.25
X = lambda u: sx0 + S2 * u                    # noqa: E731  (u from the back of the head)
Y = lambda z: sy0 + S2 * z                    # noqa: E731
r_sh, u_sh0, u_sh1 = sh_d / 2, head_h, head_h + sh_len
u_f0 = u_sh1 - flat_len
line([(X(0), Y(-head_d / 2)), (X(0), Y(head_d / 2)), (X(head_h), Y(head_d / 2)), (X(head_h), Y(-head_d / 2)), (X(0), Y(-head_d / 2))], 1.2)
line([(X(u_sh0), Y(r_sh)), (X(u_f0), Y(r_sh)), (X(u_f0), Y(r_sh - flat_depth)), (X(u_sh1), Y(r_sh - flat_depth))], 1.2)
line([(X(u_sh0), Y(-r_sh)), (X(u_sh1), Y(-r_sh)), (X(u_sh1), Y(r_sh - flat_depth))], 1.2)
line([(X(u_f0), Y(r_sh)), (X(u_sh1), Y(r_sh))], 0.5, DIM, ls=(0, (2, 3)))                      # the round that was there
t0, t1 = u_sh1, u_sh1 + thr_len
line([(X(t0), Y(thr_d / 2)), (X(t1 - 0.03), Y(thr_d / 2)), (X(t1), Y(thr_d / 2 - 0.03)), (X(t1), Y(-thr_d / 2 + 0.03)),
      (X(t1 - 0.03), Y(-thr_d / 2)), (X(t0), Y(-thr_d / 2))], 1.2)
for sgn in (1, -1):                                                                             # thread root, thin
    line([(X(t0), Y(sgn * (thr_d / 2 - 0.034))), (X(t1), Y(sgn * (thr_d / 2 - 0.034)))], 0.5, DIM)
for sgn in (1, -1):                                                                             # the hex socket, hidden
    line([(X(0), Y(sgn * V["Hex Socket Size"] / 2)), (X(V["Hex Socket Depth"]), Y(sgn * V["Hex Socket Size"] / 2))], 0.6, DIM, ls=(0, (5, 3)))
line([(X(V["Hex Socket Depth"]), Y(-V["Hex Socket Size"] / 2)), (X(V["Hex Socket Depth"]), Y(V["Hex Socket Size"] / 2))], 0.6, DIM, ls=(0, (5, 3)))
centre([(X(-0.12), Y(0)), (X(t1 + 0.12), Y(0))])
top = Y(head_d / 2)
dim_h(X(u_f0), X(u_sh1), top + 0.55, "%s +%s/-%s FLAT" % (fmt(flat_len, 2), fmt(flat_max - flat_len, 2), fmt(flat_len - flat_min, 2)), Y(r_sh))
dim_h(X(u_sh0), X(u_sh1), Y(-head_d / 2) - 0.42, "(%s) SHOULDER, %s%s AS BOUGHT" % (fmt(sh_len), DIA, fmt(AS_BOUGHT)), Y(-r_sh), above=False)
dim_h(X(u_sh1), X(t1), Y(-head_d / 2) - 0.42, "(%s)" % fmt(thr_len, 2), Y(-thr_d / 2), above=False)
leader((X(u_sh0 + V["Bearing Width"] / 2), Y(r_sh)), (X(u_sh0 + 0.1), top + 0.95), "KEEP ROUND: BEARING A RUNS ON THE FIRST %s" % fmt(sh_len - flat_max, 2), ha="left")
fcf(X(u_f0) + 0.3, top + 0.1, "flatness", ".003")
leader((X(t0 + thr_len / 2), Y(thr_d / 2)), (X(t0 + 0.05), top + 0.28), "5/16-18 UNC", ha="left", size=7.5)
u_cut = u_f0 + 0.55 * flat_len                                                                 # cutting plane B-B
for z in (head_d / 2 + 0.16, -head_d / 2 - 0.02):
    line([(X(u_cut), Y(z)), (X(u_cut), Y(z - 0.14))], 1.6, BLUE)
arrow((X(u_cut), Y(head_d / 2 + 0.09)), (X(u_cut) + 0.25, Y(head_d / 2 + 0.09)), BLUE)
arrow((X(u_cut), Y(-head_d / 2 - 0.09)), (X(u_cut) + 0.25, Y(-head_d / 2 - 0.09)), BLUE)
text(X(u_cut) - 0.12, Y(head_d / 2 + 0.09), "B", 10, color=INK, weight="bold")
text(X(u_cut) - 0.12, Y(-head_d / 2 - 0.09), "B", 10, color=INK, weight="bold")
text(X((u_sh0 + u_sh1) / 2), Y(-head_d / 2) - 0.95, "SIDE VIEW   SCALE %g : 1" % S2, 10, color=INK, weight="bold")

# ---- section B-B, enlarged --------------------------------------------------------------------
K2, cx2, cy2 = 5.0, 9.05, 4.2
rr = AS_BOUGHT / 2
a0 = math.asin((rr - flat_depth) / rr)
arc = [(cx2 + K2 * rr * math.cos(a), cy2 + K2 * rr * math.sin(a)) for a in [math.pi - a0 + (math.pi + 2 * a0) * i / 60 for i in range(61)]]
hatched(arc)
ax.add_patch(Arc((cx2, cy2), 2 * K2 * rr, 2 * K2 * rr, theta1=math.degrees(a0), theta2=180 - math.degrees(a0), ec=DIM, lw=0.5, ls=(0, (2, 3)), zorder=3))
centre([(cx2 - K2 * rr - 0.15, cy2), (cx2 + K2 * rr + 0.15, cy2)]), centre([(cx2, cy2 - K2 * rr - 0.15), (cx2, cy2 + K2 * rr + 0.15)])
y_flat, y_bot, half_chord = cy2 + K2 * (rr - flat_depth), cy2 - K2 * rr, K2 * rr * math.cos(a0)
dim_v(y_bot, y_flat, cx2 + K2 * rr + 0.45, "%s +.000/-.008" % fmt(across), cx2 + half_chord, left=False)
dim_h(cx2 - half_chord, cx2 + half_chord, y_flat + 0.5, "(%s)" % fmt(2 * half_chord / K2, 2), y_flat)
text(cx2, cy2 - K2 * rr - 0.45, "SECTION B-B   SCALE %g : 1" % K2, 10, color=INK, weight="bold")

# ---- notes and title block ----------------------------------------------------------------------
notes2 = [
    "NOTES",
    "1. PURCHASED PART, MODIFIED: SHOULDER SCREW, %s SHOULDER x %s LONG, 5/16-18 THREAD" % (fmt(sh_d), fmt(sh_len)),
    "   (BILL OF MATERIALS ITEM 8). ALLOY STEEL, OR 18-8 STAINLESS, WHICH IS STRONG ENOUGH AND FILES EASILY.",
    "2. CUT ONE FLAT ON THE SHOULDER, FROM ITS THREAD END, UNTIL THE SCREW MEASURES %s ACROSS IT." % fmt(across),
    "   NEVER SHALLOWER: THE ROTOR AND THE DRIVE PULLEY HAVE A MATCHING FLAT IN THEIR BORE AND MUST",
    "   SLIDE ON BY HAND.",
    "3. MILL IT (CARBIDE END MILL, THE SCREW HELD BY ITS SHOULDER IN THE NOZZLE'S VICE), OR GRIND OR FILE IT.",
    "   TO GRIND OR FILE, RUN THE HEX NUT (ITEM 12) UP AGAINST THE SHOULDER FIRST: IT GUARDS THE THREAD",
    "   AND STOPS THE FILE. KEEP IT COOL. THE LAST %s NEXT TO THE THREAD MAY RUN OUT SHALLOW." % fmt(V["Pulley Land Setback"] - V["Clamp Gap"], 2),
    "4. THE FLAT MUST END BEFORE THE FIRST %s OF THE SHOULDER NEXT TO THE HEAD: BEARING A RUNS THERE." % fmt(sh_len - flat_max, 2),
    "5. BREAK THE FLAT'S EDGES .005. DIMENSIONS IN INCHES; THOSE IN BRACKETS ARE FOR REFERENCE.",
]
for i, n in enumerate(notes2):
    text(0.5, 2.25 - 0.165 * i, n, 6.9, ha="left", color=INK, weight="bold" if i == 0 else "normal")
tb2 = [("UNLESS NOTED", ".XX %s.01    .XXX %s.005" % (PM, PM)), ("SCALE", "%g : 1  (SECTION B-B %g : 1) ON AN 11 x 6.4 SHEET" % (S2, K2)),
       ("PART", "SHAFT SCREW: THE FLAT"), ("DRAWING", "HACKALLAX-AM-008  REV A"), ("QUANTITY", "1")]
ax.add_patch(Rectangle((6.6, 0.3), 4.1, 1.5, fc=PAPER, ec=INK, lw=1.0, zorder=4))
for i, (k, v) in enumerate(tb2):
    y = 0.3 + 1.5 - 0.30 * (i + 1)
    if i < len(tb2) - 1:
        line([(6.6, y), (10.7, y)], 0.6, INK, z=5)
    text(6.7, y + 0.15, k, 6.5, ha="left")
    text(7.75, y + 0.15, v, 7.5, ha="left", color=INK, weight="bold" if k == "PART" else "normal")
line([(7.65, 0.3), (7.65, 1.8)], 0.6, INK, z=5)
for ext in ("pdf", "svg", "png"):
    fig2.savefig(os.path.join(HERE, "shaft_flat_drawing." + ext), dpi=160, facecolor=PAPER)
print("shaft flat drawing written: %s across the flat, %s long (%s to %s)" % (fmt(across), fmt(flat_len, 2), fmt(flat_min, 2), fmt(flat_max, 2)))
