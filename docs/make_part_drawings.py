"""Draw a check sheet for every purchased part: docs/purchased_parts_drawings.pdf (a drawing
list, then one part a page) and docs/drawings/<number>_<name>.png.

    python docs/make_part_drawings.py

Each sheet shows the part as it is bought, to scale, with the sizes to check it against on
build day, its size or thread callout, its material and how many are needed. The sizes the
notebook models come from ntop/build/notebook_values.json, and the description, size and
quantity from the bill of materials in make_docs.py, so a sheet cannot disagree with either.
The acceptance bands are set here. Where a fit depends on the size (the shaft's shoulder,
the bearings) they are the limits of the part's own standard; elsewhere they are what this
motor needs, which is wider than what the makers hold. The machined nozzle keeps its own
toleranced drawing, and the flat cut on the shaft screw its own sheet (make_drawing.py).
"""
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Arc, Circle, Polygon, Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_docs as md   # noqa: E402

V, DRIVE, BOM = md.V, md.DRIVE, {r[0]: r for r in md.BOM}
INK, DIM, HATCH, BLUE, PAPER, LIGHT = "#0D0C0B", "#323232", "#9A9A9A", "#16489D", "#FFFFFF", "#C8C4BF"
DIA = "Ø"
W, H = 11.0, 8.5
OUT = os.path.join(HERE, "drawings")
REV = "A"


def fmt(v, places=3):
    s = ("%." + str(places) + "f") % v
    return s[1:] if s.startswith("0.") else s


def band(lo, hi, places=3):
    return "%s TO %s" % (fmt(lo, places), fmt(hi, places))


class Sheet:
    """One 11 x 8.5 in sheet: frame, header, check table and title block; the views are drawn by the part's own function."""

    def __init__(self, number, title, callout, use):
        self.number = number
        self.fig = plt.figure(figsize=(W, H))
        self.ax = ax = self.fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, W), ax.set_ylim(0, H), ax.axis("off")
        ax.add_patch(Rectangle((0, 0), W, H, fc=PAPER, ec="none"))
        ax.add_patch(Rectangle((0.3, 0.3), W - 0.6, H - 0.6, fc="none", ec=INK, lw=1.2))
        self.text(0.55, 7.88, title, 15, ha="left", color=INK, weight="bold")
        self.text(0.55, 7.55, callout, 10, ha="left", color=BLUE, weight="bold")
        self.text(0.55, 7.27, use, 8.2, ha="left")

    # ---- line work ----------------------------------------------------------------------------
    def line(self, pts, lw=1.1, color=INK, ls="-", z=3):
        xs, ys = zip(*pts)
        self.ax.plot(xs, ys, color=color, lw=lw, ls=ls, solid_capstyle="round", zorder=z)

    def loop(self, pts, **kw):
        self.line(list(pts) + [pts[0]], **kw)

    def text(self, x, y, s, size=8.5, ha="center", va="center", color=DIM, weight="normal", rot=0):
        self.ax.text(x, y, s, fontsize=size, ha=ha, va=va, color=color, weight=weight, rotation=rot, family="DejaVu Sans", zorder=6)

    def arrow(self, p, q, color=DIM):
        self.ax.annotate("", xy=q, xytext=p, arrowprops=dict(arrowstyle="-|>", color=color, lw=0.6, shrinkA=0, shrinkB=0, mutation_scale=7), zorder=5)

    def circle(self, c, r, lw=1.1, color=INK, ls="-", fc="none", z=3):
        self.ax.add_patch(Circle(c, r, fc=fc, ec=color, lw=lw, ls=ls, zorder=z))

    def arc(self, c, r, a0, a1, lw=0.5, color=DIM, ls="-"):
        self.ax.add_patch(Arc(c, 2 * r, 2 * r, theta1=a0, theta2=a1, ec=color, lw=lw, ls=ls, zorder=3))

    def fill(self, pts, hatch=True, fc=PAPER, lw=1.1):
        self.ax.add_patch(Polygon(pts, closed=True, fc=fc, ec=HATCH if hatch else INK, lw=0.0 if hatch else lw, hatch="////" if hatch else None, zorder=2))
        if hatch:
            self.loop(pts, lw=lw)

    def centre(self, pts):
        self.line(pts, 0.5, BLUE, ls=(0, (9, 3, 2, 3)), z=4)

    def cross(self, c, r):
        self.centre([(c[0] - r, c[1]), (c[0] + r, c[1])]), self.centre([(c[0], c[1] - r), (c[0], c[1] + r)])

    # ---- dimensions (sheet coordinates) -------------------------------------------------------
    def dim_h(self, xa, xb, y, label, ext_from, above=True, size=8.5):
        up = y > ext_from
        for x in (xa, xb):
            self.line([(x, ext_from + (0.05 if up else -0.05)), (x, y + (0.07 if up else -0.07))], 0.5, DIM)
        if abs(xb - xa) < 0.5:                                  # too narrow for arrows inside: they come in from outside
            self.arrow((min(xa, xb) - 0.3, y), (min(xa, xb), y)), self.arrow((max(xa, xb) + 0.3, y), (max(xa, xb), y))
        else:
            self.arrow(((xa + xb) / 2, y), (xa, y)), self.arrow(((xa + xb) / 2, y), (xb, y))
        self.text((xa + xb) / 2, y + (0.12 if above else -0.13), label, size)

    def dim_v(self, ya, yb, x, label, ext_from, left=True, size=8.5):
        out = x > ext_from
        for y in (ya, yb):
            self.line([(ext_from + (0.05 if out else -0.05), y), (x + (0.07 if out else -0.07), y)], 0.5, DIM)
        if abs(yb - ya) < 0.5:
            self.arrow((x, min(ya, yb) - 0.3), (x, min(ya, yb))), self.arrow((x, max(ya, yb) + 0.3), (x, max(ya, yb)))
        else:
            self.arrow((x, (ya + yb) / 2), (x, ya)), self.arrow((x, (ya + yb) / 2), (x, yb))
        self.text(x + (-0.12 if left else 0.12), (ya + yb) / 2, label, size, rot=90)

    def leader(self, tip, elbow, label, ha="left", size=8.5):
        self.arrow(elbow, tip)
        end = (elbow[0] + (0.25 if ha == "left" else -0.25), elbow[1])
        self.line([elbow, end], 0.6, DIM)
        self.text(end[0] + (0.05 if ha == "left" else -0.05), end[1], label, size, ha=ha)

    def view_title(self, x, y, s):
        self.text(x, y, s, 8.5, color=INK, weight="bold")

    # ---- the notes, the table of checks and the title block -------------------------------------
    def finish(self, item, name, material, standard, scale, checks, notes, sheet_no, sheets):
        _, _, size, qty, _ = BOM[item]
        for i, n in enumerate(notes):
            self.text(0.55, 7.03 - 0.18 * i, n, 6.9, ha="left")
        x0, cols, top = 0.5, (0.0, 2.1, 3.55, 5.45), 2.72
        self.text(x0, top, "CHECK ON BUILD DAY", 8.5, ha="left", color=INK, weight="bold")
        for c, head in zip(cols, ("SIZE", "DRAWN", "ACCEPT", "WITH")):
            self.text(x0 + c, top - 0.22, head, 7.2, ha="left", color=BLUE, weight="bold")
        self.line([(x0, top - 0.33), (W - 0.5, top - 0.33)], 0.6, INK)
        for i, row in enumerate(checks):
            y = top - 0.49 - 0.215 * i
            for c, cell in zip(cols, row):
                self.text(x0 + c, y, cell, 7.4, ha="left", color=INK)
        rh, by = 0.42, 0.3
        rows = [[("PART", name, 0.3, 4.4), ("DRAWING", "HACKALLAX-AM-%s  REV %s" % (self.number, REV), 4.4, 7.0), ("ITEM", "%d" % item, 7.0, 7.7),
                 ("QUANTITY", "%d" % qty, 7.7, 8.6), ("SCALE", scale, 8.6, 9.7), ("SHEET", "%d OF %d" % (sheet_no, sheets), 9.7, W - 0.3)],
                [("MATERIAL", material, 0.3, 4.4), ("STANDARD", standard, 4.4, 7.0), ("SIZE", size.upper(), 7.0, W - 0.3)]]
        self.line([(0.3, by + 2 * rh), (W - 0.3, by + 2 * rh)], 1.0, INK, z=5)
        self.line([(0.3, by + rh), (W - 0.3, by + rh)], 0.6, INK, z=5)
        for r, cells in enumerate(rows):
            y = by + rh * (1 - r)
            for k, v, xa, xb in cells:
                if xa > 0.3:
                    self.line([(xa, y), (xa, y + rh)], 0.6, INK, z=5)
                self.text(xa + 0.07, y + rh - 0.1, k, 5.6, ha="left")
                self.text(xa + 0.07, y + 0.14, v, 7.6 if k in ("ITEM", "QUANTITY") else 7.0, ha="left", color=INK, weight="bold" if k in ("PART", "QUANTITY") else "normal")


class View:
    """Part inches to sheet inches: origin (x0, y0), scale k."""

    def __init__(self, sh, x0, y0, k):
        self.sh, self.x0, self.y0, self.k = sh, x0, y0, k

    def X(self, u):
        return self.x0 + self.k * u

    def Y(self, v):
        return self.y0 + self.k * v

    def p(self, u, v):
        return (self.X(u), self.Y(v))

    def line(self, pts, **kw):
        self.sh.line([self.p(*q) for q in pts], **kw)

    def loop(self, pts, **kw):
        self.sh.loop([self.p(*q) for q in pts], **kw)

    def fill(self, pts, **kw):
        self.sh.fill([self.p(*q) for q in pts], **kw)

    def circle(self, u, v, r, **kw):
        self.sh.circle(self.p(u, v), self.k * r, **kw)


def hexagon(af, flats_up=True):
    """Corners of a hexagon of width af across flats, about the origin: two flats level, or two corners level."""
    r = af / math.sqrt(3.0)
    return [(r * math.cos(math.radians(a + (0 if flats_up else 30))), r * math.sin(math.radians(a + (0 if flats_up else 30)))) for a in range(0, 360, 60)]


def thread_side(vw, u0, u1, d, pitch, chamfer=True):
    """An external thread seen from the side, from u0 to its end at u1: outline at the major diameter, root lines thin."""
    r, root, c = d / 2, d / 2 - 0.61 * pitch, 0.6 * pitch if chamfer else 0.0
    vw.line([(u0, r), (u1 - c, r), (u1, r - c), (u1, -r + c), (u1 - c, -r), (u0, -r)], lw=1.1)
    for s in (1, -1):
        vw.line([(u0, s * root), (u1, s * root)], lw=0.5, color=DIM)


def hex_head_side(vw, u0, u1, af, toward=-1):
    """A hexagon (head or nut) seen from the side between u0 and u1, a corner toward the viewer: its width is the width
    across flats, with one edge down the middle. The far face (at u0 for toward=-1) is chamfered."""
    r, c = af / 2, 0.035
    ua, ub = (u0, u1) if toward < 0 else (u1, u0)
    s = 1 if ub > ua else -1
    vw.loop([(ua + s * c, r), (ub, r), (ub, -r), (ua + s * c, -r), (ua, -r + c), (ua, r - c)], lw=1.1)
    vw.line([(u0, 0), (u1, 0)], lw=0.7)


# =============================================================================================
# the parts
# =============================================================================================
def shoulder_screw(sh):
    k = 1.7
    hd, hh, d, ls = V["Screw Head Diameter"], V["Screw Head Height"], 0.372, V["Shoulder Length"]
    td, tl, hexs, hexd = V["Shaft Thread Diameter"], V["Shaft Thread Length"], V["Hex Socket Size"], V["Hex Socket Depth"]
    vw = View(sh, 1.35, 4.80, k)
    vw.loop([(0, -hd / 2 + 0.02), (0.02, -hd / 2), (hh, -hd / 2), (hh, hd / 2), (0.02, hd / 2), (0, hd / 2 - 0.02)])
    vw.line([(hh, d / 2), (hh + ls, d / 2)]), vw.line([(hh, -d / 2), (hh + ls, -d / 2)])
    vw.line([(hh + ls, d / 2), (hh + ls, -d / 2)])
    thread_side(vw, hh + ls, hh + ls + tl, td, V["Shaft Thread Pitch"])
    for s in (1, -1):
        vw.line([(0, s * hexs / 2), (hexd, s * hexs / 2)], lw=0.6, color=DIM, ls=(0, (5, 3)))
    vw.line([(hexd, -hexs / 2), (hexd, hexs / 2)], lw=0.6, color=DIM, ls=(0, (5, 3)))
    sh.centre([vw.p(-0.12, 0), vw.p(hh + ls + tl + 0.12, 0)])
    top = vw.Y(hd / 2) + 0.5
    sh.dim_h(vw.X(0), vw.X(hh), top, fmt(hh), vw.Y(hd / 2))
    sh.dim_h(vw.X(hh), vw.X(hh + ls), top, "%s SHOULDER" % fmt(ls), vw.Y(d / 2))
    sh.dim_h(vw.X(hh + ls), vw.X(hh + ls + tl), top, fmt(tl, 2), vw.Y(td / 2))
    sh.dim_v(vw.Y(-hd / 2), vw.Y(hd / 2), vw.X(0) - 0.45, "%s%s" % (DIA, fmt(hd)), vw.X(0))
    sh.leader(vw.p(hh + 0.45 * ls, -d / 2), (vw.X(hh + 0.45 * ls) + 0.3, vw.Y(-d / 2) - 0.55), "%s.372 SHOULDER (.371 TO .373), GROUND" % DIA)
    sh.leader(vw.p(hh + ls + 0.5 * tl, -td / 2), (vw.X(hh + ls + 0.5 * tl) - 0.15, vw.Y(-d / 2) - 0.95), "5/16-18 UNC-3A", ha="left")
    sh.view_title(vw.X(0.5 * (hh + ls + tl)), 3.0, "SIDE VIEW   SCALE %g : 1" % k)
    c = (9.55, 4.80)
    sh.circle(c, k * hd / 2), sh.loop([(c[0] + k * x, c[1] + k * y) for x, y in hexagon(hexs)])
    sh.cross(c, k * hd / 2 + 0.15)
    sh.leader((c[0] + k * hexs / 2 * 0.9, c[1] + 0.05), (c[0] - 0.05, c[1] + 0.95), "3/16 HEX SOCKET", ha="right")
    sh.view_title(c[0], 3.0, "HEAD")
    return dict(scale="%g : 1" % k, checks=[
        ("SHOULDER DIAMETER", fmt(0.372), band(0.371, 0.373), "MICROMETER, OR A BEARING: IT SLIDES ON BY HAND, NO SHAKE"),
        ("SHOULDER LENGTH", fmt(ls), band(ls - 0.01, ls + 0.01, 2), "CALIPERS, HEAD TO THE END OF THE SHOULDER"),
        ("THREAD", "5/16-18", "THE NUT RUNS ON", "THE HEX NUT (ITEM 12), BY HAND"),
        ("THREAD LENGTH", fmt(tl, 2), band(tl - 0.02, tl + 0.06, 2), "CALIPERS"),
        ("HEAD", "%s x %s" % (fmt(hd), fmt(hh)), "%s, %s" % (band(0.543, 0.562), band(0.24, 0.25, 2)), "CALIPERS; A 3/16 HEX KEY FITS THE SOCKET"),
    ], notes=["AS BOUGHT. ONE FLAT IS THEN CUT ON THE SHOULDER: DRAWING HACKALLAX-AM-008 (shaft_flat_drawing.pdf).",
              "ALLOY STEEL, BLACK OXIDE; OR 18-8 STAINLESS, WHICH FILES EASILY AND IS STRONG ENOUGH HERE."])


def bearing(sh):
    k = 3.0
    od, w, bore = V["Bearing Outer Diameter"], V["Bearing Width"], 0.375
    ring_i, ring_o, ball, pitch_r = V["Bearing Inner Ring Diameter"], V["Bearing Outer Ring Bore"], V["Bearing Ball Diameter"], V["Bearing Pitch Radius"]
    c = (3.0, 4.80)
    for r, lw in ((od / 2, 1.1), (ring_o / 2, 0.8), (ring_i / 2, 0.8), (bore / 2, 1.1)):
        sh.circle(c, k * r, lw=lw)
    sh.cross(c, k * od / 2 + 0.18)
    sh.text(c[0], c[1] + k * 0.5 * (ring_o + ring_i) / 2, "SHIELD", 7, color=DIM)
    sh.view_title(c[0], 3.0, "FRONT   SCALE %g : 1" % k)
    vw = View(sh, 7.2, 4.80, k)
    for s in (1, -1):
        vw.fill([(0, s * ring_o / 2), (w, s * ring_o / 2), (w, s * od / 2), (0, s * od / 2)])
        vw.fill([(0, s * bore / 2), (w, s * bore / 2), (w, s * ring_i / 2), (0, s * ring_i / 2)])
        vw.circle(w / 2, s * pitch_r, ball / 2, lw=0.8)
        for u in (0.02, w - 0.02):
            vw.line([(u, s * ring_i / 2), (u, s * ring_o / 2)], lw=1.4, color=DIM)
    sh.centre([vw.p(-0.12, 0), vw.p(w + 0.12, 0)])
    sh.dim_h(vw.X(0), vw.X(w), vw.Y(od / 2) + 0.5, fmt(w, 4), vw.Y(od / 2))
    sh.dim_v(vw.Y(-od / 2), vw.Y(od / 2), vw.X(w) + 0.55, "%s%s" % (DIA, fmt(od, 4)), vw.X(w), left=False)
    sh.dim_v(vw.Y(-bore / 2), vw.Y(bore / 2), vw.X(0) - 0.5, "%s%s" % (DIA, fmt(bore, 4)), vw.X(0))
    sh.leader(vw.p(0.02, 0.5 * (ring_i + ring_o) / 2), (vw.X(0) - 0.35, vw.Y(od / 2) + 0.15), "METAL SHIELD, BOTH SIDES", ha="right", size=7.5)
    sh.view_title(vw.X(w / 2), 3.0, "SECTION")
    return dict(scale="%g : 1" % k, checks=[
        ("BORE", fmt(bore, 4), band(0.3747, 0.3750, 4), "THE SHAFT SCREW (ITEM 8): SLIDES ON BY HAND, NO SHAKE"),
        ("OUTSIDE DIAMETER", fmt(od, 4), band(0.8746, 0.8750, 4), "MICROMETER OR CALIPERS"),
        ("WIDTH", fmt(w, 4), band(0.276, 0.2815), "CALIPERS. NOT 7/32 (.219): THAT IS THE OPEN R6"),
        ("SHIELDS", "2, METAL", "BOTH THERE", "LOOK: MARKED R6ZZ OR R6-2Z. NOT RUBBER SEALS (2RS)"),
        ("TURNS", "", "FREELY, NO GRIT", "BY HAND, INNER RING HELD"),
    ], notes=["RUBBER-SEALED R6-2RS BEARINGS DRAG: THE MOTOR SPINS UP TO 22,900 RPM WITH THE BELT OFF. USE SHIELDED ONES.",
              "LIMITS: ABEC 1 (BORE +0/-.0003, OUTSIDE +0/-.00035, WIDTH +0/-.005). SOME LOW-COST R6ZZ ARE ONLY 7/32 WIDE: MEASURE."])


def washer(sh, item, inner, outer, thick, lim_i, lim_o, where, pattern):
    k = round(2.5 / outer * 2) / 2
    c = (3.0, 4.80)
    sh.circle(c, k * outer / 2), sh.circle(c, k * inner / 2)
    sh.cross(c, k * outer / 2 + 0.18)
    sh.view_title(c[0], 3.0, "FRONT   SCALE %g : 1" % k)
    vw = View(sh, 7.3, 4.80, k)
    for s in (1, -1):
        vw.fill([(0, s * inner / 2), (thick, s * inner / 2), (thick, s * outer / 2), (0, s * outer / 2)])
    sh.centre([vw.p(-0.1, 0), vw.p(thick + 0.1, 0)])
    sh.dim_h(vw.X(0), vw.X(thick), vw.Y(outer / 2) + 0.5, fmt(thick), vw.Y(outer / 2))
    sh.dim_v(vw.Y(-outer / 2), vw.Y(outer / 2), vw.X(thick) + 0.6, "%s%s" % (DIA, fmt(outer)), vw.X(thick), left=False)
    sh.dim_v(vw.Y(-inner / 2), vw.Y(inner / 2), vw.X(0) - 0.55, "%s%s" % (DIA, fmt(inner)), vw.X(0))
    sh.view_title(vw.X(thick / 2), 3.0, "SECTION")
    return dict(scale="%g : 1" % k, checks=[
        ("INSIDE DIAMETER", fmt(inner), band(*lim_i), "CALIPERS"),
        ("OUTSIDE DIAMETER", fmt(outer), band(*lim_o), "CALIPERS"),
        ("THICKNESS", fmt(thick), band(0.051, 0.080), "CALIPERS"),
        ("FLAT", "", "NO BURR, NOT DISHED", "LOOK, AND LAY IT ON A FLAT FACE"),
    ], notes=[where, pattern])


def lock_washer(sh):
    k = 4.5
    inner, outer, thick = 0.322, V["Shaft Lock Washer Diameter"], V["Shaft Lock Washer Thickness"]
    c = (3.0, 4.80)
    gap = 7.0
    sh.arc(c, k * outer / 2, gap, 360 - gap, lw=1.1, color=INK), sh.arc(c, k * inner / 2, gap, 360 - gap, lw=1.1, color=INK)
    for a in (gap, -gap):
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        sh.line([(c[0] + k * inner / 2 * ca, c[1] + k * inner / 2 * sa), (c[0] + k * outer / 2 * ca, c[1] + k * outer / 2 * sa)])
    sh.cross(c, k * outer / 2 + 0.18)
    sh.leader((c[0] + k * (inner + outer) / 4, c[1]), (c[0] + k * outer / 2 + 0.45, c[1] + 0.6), "SPLIT", size=7.5)
    sh.view_title(c[0], 3.0, "FRONT   SCALE %g : 1" % k)
    vw = View(sh, 7.3, 4.80, k)
    lift = 0.6 * thick                                           # one end stands up from the other until it is flattened
    vw.loop([(0, -outer / 2), (thick, -outer / 2), (thick + lift, outer / 2), (lift, outer / 2)])
    sh.dim_h(vw.X(lift), vw.X(thick + lift), vw.Y(outer / 2) + 0.45, fmt(thick), vw.Y(outer / 2))
    sh.dim_v(vw.Y(-outer / 2), vw.Y(outer / 2), vw.X(thick + lift) + 0.6, "%s%s" % (DIA, fmt(outer)), vw.X(thick + lift), left=False)
    sh.view_title(vw.X(thick / 2), 3.0, "EDGE (FREE: THE ENDS STAND APART)")
    return dict(scale="%g : 1" % k, checks=[
        ("INSIDE DIAMETER", fmt(inner), band(0.314, 0.330), "CALIPERS; IT SLIPS OVER THE 5/16 THREAD"),
        ("OUTSIDE DIAMETER", fmt(outer), band(0.56, 0.59, 2), "CALIPERS"),
        ("THICKNESS", fmt(thick), band(0.074, 0.090), "CALIPERS, ON THE WIRE, NOT ACROSS THE SPLIT"),
        ("SPRING", "", "ENDS STAND APART", "LOOK: A FLATTENED ONE HAS BEEN USED"),
    ], notes=["IT GOES ON AFTER THE FLAT WASHER (ITEM 10) AND BEFORE THE HEX NUT (ITEM 12), AND KEEPS THE NUT FROM BACKING OFF.",
              "THE REGULAR PATTERN, NOT THE HEAVY OR THE HIGH-COLLAR ONE: THOSE ARE THICKER AND NARROWER."])


def nut_views(sh, k, af, height, thread_d, pitch, collar=None):
    """Plan and side view of a hex nut; collar: (diameter, height) of a round nylon-insert collar on top."""
    c = (3.0, 4.80)
    sh.loop([(c[0] + k * x, c[1] + k * y) for x, y in hexagon(af)])
    sh.circle(c, k * (thread_d / 2 - 0.61 * pitch))
    sh.arc(c, k * thread_d / 2, 20, 290, lw=0.5)
    if collar:
        sh.circle(c, k * collar[0] / 2, lw=0.8)
    sh.cross(c, k * af / math.sqrt(3) + 0.18)
    sh.dim_v(c[1] - k * af / 2, c[1] + k * af / 2, c[0] - k * af / math.sqrt(3) - 0.5, "%s ACROSS FLATS" % fmt(af), c[0] - k * af / 4)
    sh.view_title(c[0], 3.0, "FRONT   SCALE %g : 1" % k)
    vw = View(sh, 7.2, 4.80, k)
    hex_h = height - (collar[1] if collar else 0.0)
    hex_head_side(vw, 0, hex_h, af, toward=1)
    if collar:
        vw.loop([(hex_h, -collar[0] / 2), (height - 0.02, -collar[0] / 2), (height, -collar[0] / 2 + 0.02), (height, collar[0] / 2 - 0.02), (height - 0.02, collar[0] / 2), (hex_h, collar[0] / 2)])
    sh.centre([vw.p(-0.1, 0), vw.p(height + 0.1, 0)])
    sh.dim_h(vw.X(0), vw.X(height), vw.Y(af / 2) + 0.5, fmt(height), vw.Y(af / 2))
    sh.view_title(vw.X(height / 2), 3.0, "SIDE")
    return vw


def hex_nut(sh):
    k, af, hgt = 4.5, V["Shaft Nut Width"], V["Shaft Nut Height"]
    vw = nut_views(sh, k, af, hgt, V["Shaft Thread Diameter"], V["Shaft Thread Pitch"])
    sh.leader(vw.p(hgt / 2, -af / 2), (vw.X(hgt / 2) + 0.4, vw.Y(-af / 2) - 0.5), "5/16-18 UNC-2B")
    return dict(scale="%g : 1" % k, checks=[
        ("ACROSS FLATS", "%s (1/2)" % fmt(af), band(0.489, 0.500), "CALIPERS, OR A 1/2 IN WRENCH FITS"),
        ("HEIGHT", "%s (17/64)" % fmt(hgt), band(0.258, 0.273), "CALIPERS"),
        ("THREAD", "5/16-18", "RUNS ON BY HAND", "THE SHAFT SCREW (ITEM 8)"),
        ("KIND", "PLAIN HEX", "NO NYLON RING", "LOOK: THE LOCK WASHER (ITEM 11) LOCKS IT"),
    ], notes=["ON THE END OF THE SHAFT, OVER THE FLAT WASHER AND THE LOCK WASHER. TIGHTENED TO 20 IN LBF.",
              "A STANDARD FINISHED HEX NUT. GRADE 5 OR GRADE 8; GRADE 2 WOULD ALSO CARRY THIS LOAD."])


def lock_nut(sh):
    k, af, hgt = 4.5, 0.4375, V["Nut Height"]
    vw = nut_views(sh, k, af, hgt, V["Bolt Diameter"], V["Bolt Thread Pitch"], collar=(0.385, 0.10))
    sh.leader(vw.p(hgt - 0.05, 0.385 / 2), (vw.X(hgt) + 0.35, vw.Y(af / 2) + 0.15), "NYLON RING INSIDE", size=7.5)
    sh.leader(vw.p(hgt * 0.35, -af / 2), (vw.X(hgt / 2) + 0.4, vw.Y(-af / 2) - 0.5), "1/4-20 UNC-2B")
    return dict(scale="%g : 1" % k, checks=[
        ("ACROSS FLATS", "%s (7/16)" % fmt(af), band(0.428, 0.439), "CALIPERS, OR A 7/16 IN WRENCH FITS"),
        ("HEIGHT", "%s (5/16)" % fmt(hgt), band(0.29, 0.33, 2), "CALIPERS: IT MUST DROP INTO THE PULLEY'S POCKET"),
        ("THREAD", "1/4-20", "RUNS ON TO THE RING", "A 1/4-20 SCREW (ITEM 13 OR 14), BY HAND"),
        ("NYLON RING", "", "THERE, NOT CUT", "LOOK: A SCREW STOPS AT IT BY HAND AND NEEDS A WRENCH"),
    ], notes=["FOUR ON THE HOUSING BOLTS, BEHIND THE LINER. TWO DROPPED INTO THE POCKETS OF THE GENERATOR PULLEY'S HUB,",
              "WHERE THEY HOLD ITS TWO SET SCREWS. A THIN-PROFILE ONE (13/64 HIGH) HAS HALF THE THREAD AND IS LOOSE IN THE POCKETS."])


def cap_screw(sh, item, length, thread_len, k, where, checks):
    af, hh, d, pitch = V["Bolt Head Width"], V["Bolt Head Height"], V["Bolt Diameter"], V["Bolt Thread Pitch"]
    full = thread_len >= length - 2.5 * pitch
    x_side = 1.3 if length > 1.5 else 2.6
    vw = View(sh, x_side, 4.80, k)
    hex_head_side(vw, 0, hh, af)
    u_t = hh + (length - thread_len if not full else 2 * pitch)
    vw.line([(hh, d / 2), (u_t, d / 2)]), vw.line([(hh, -d / 2), (u_t, -d / 2)])
    thread_side(vw, u_t, hh + length, d, pitch)
    if not full:
        vw.line([(u_t, d / 2), (u_t, -d / 2)], lw=0.5, color=DIM)
    sh.centre([vw.p(-0.1, 0), vw.p(hh + length + 0.1, 0)])
    top = vw.Y(af / 2) + 0.5
    sh.dim_h(vw.X(0), vw.X(hh), top, fmt(hh), vw.Y(af / 2))
    sh.dim_h(vw.X(hh), vw.X(hh + length), top, "%s UNDER THE HEAD" % fmt(length, 2), vw.Y(d / 2))
    if not full:
        sh.dim_h(vw.X(u_t), vw.X(hh + length), vw.Y(-d / 2) - 0.5, "%s THREAD" % fmt(thread_len, 2), vw.Y(-d / 2), above=False)
    sh.leader(vw.p(hh + length - 0.5 * min(thread_len, 0.4), d / 2), (vw.X(hh + length) - 0.9, vw.Y(af / 2) + 1.0), "1/4-20 UNC-2A" + (", THREADED TO THE HEAD" if full else ""))
    sh.view_title(vw.X(0.5 * (hh + length)), 3.0, "SIDE VIEW   SCALE %g : 1" % k)
    c = (9.0, 4.80)
    sh.loop([(c[0] + k * x, c[1] + k * y) for x, y in hexagon(af)])
    sh.circle(c, k * af / 2 * 0.96, lw=0.5, color=DIM)
    for a in (90, 210, 330):                                     # the three radial lines of grade 5
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        sh.line([(c[0] + k * 0.07 * ca, c[1] + k * 0.07 * sa), (c[0] + k * 0.17 * ca, c[1] + k * 0.17 * sa)], lw=1.6)
    sh.dim_v(c[1] - k * af / 2, c[1] + k * af / 2, c[0] - k * af / math.sqrt(3) - 0.45, "%s ACROSS FLATS" % fmt(af), c[0] - k * af / 4)
    sh.leader((c[0] + k * 0.12 * math.cos(math.radians(210)), c[1] + k * 0.12 * math.sin(math.radians(210))), (c[0] - k * af / 2 + 0.2, c[1] - k * af / 2 - 0.45),
              "3 LINES: GRADE 5", ha="right", size=7.5)
    sh.view_title(c[0], 3.0, "HEAD")
    return dict(scale="%g : 1" % k, checks=checks + [
        ("HEAD ACROSS FLATS", "%s (7/16)" % fmt(af), band(0.428, 0.438), "CALIPERS, OR A 7/16 IN WRENCH FITS"),
        ("GRADE", "5", "3 RADIAL LINES", "LOOK AT THE HEAD"),
    ], notes=where)


def belt(sh):
    wide, thick, inside = DRIVE["width_in"], DRIVE["thickness_in"], DRIVE["belt_inside_in"]
    shortest = math.ceil((inside - 2 * math.cos(math.radians(DRIVE["lean_deg"])) * (DRIVE["centre_distance"] - DRIVE["least_centre_distance"])) * 4) / 4
    k = 0.40
    vw = View(sh, 2.0, 5.55, k)
    half, gap = inside / 2, 0.55                                  # laid flat: two runs, drawn a little apart
    n = 24
    for s in (0, thick * 6):                                      # inside and outside faces, the thickness drawn six times over
        r = gap / 2 + s
        right = [(half - gap / 2 + r * math.cos(math.radians(a)), r * math.sin(math.radians(a))) for a in [-90 + 180 * i / n for i in range(n + 1)]]
        left = [(gap / 2 - r * math.cos(math.radians(a)), -r * math.sin(math.radians(a))) for a in [-90 + 180 * i / n for i in range(n + 1)]]
        vw.loop(right + left, lw=1.1 if s else 0.8)
    sh.dim_h(vw.X(0), vw.X(half), vw.Y(gap / 2 + thick * 6) + 0.45, "%s BETWEEN THE FOLDS, LAID FLAT AND PULLED STRAIGHT  =  %s INSIDE LENGTH" % (fmt(half, 2), fmt(inside, 1)), vw.Y(0))
    sh.view_title(vw.X(half / 2), vw.Y(-gap / 2 - thick * 6) - 0.3, "THE LOOP, LAID FLAT   SCALE %g : 1 (THICKNESS NOT TO SCALE)" % k)
    ks = 4.0
    sv = View(sh, 3.9, 3.72, ks)
    sv.loop([(0, 0), (wide, 0), (wide, thick), (0, thick)])
    for i in range(9):
        sv.circle(wide * (i + 0.5) / 9, thick / 2, thick * 0.17, lw=0.6, color=DIM)
    sh.dim_h(sv.X(0), sv.X(wide), sv.Y(thick) + 0.4, fmt(wide), sv.Y(thick))
    sh.dim_v(sv.Y(0), sv.Y(thick), sv.X(wide) + 0.5, fmt(thick, 4), sv.X(wide), left=False)
    sh.leader(sv.p(wide * 2.5 / 9, thick / 2), (sv.X(0) - 0.3, sv.Y(0) - 0.35), "CORDS OR FABRIC INSIDE", ha="right", size=7.5)
    sh.view_title(sv.X(wide / 2), 3.0, "SECTION   SCALE %g : 1" % ks)
    return dict(scale="%g : 1 AND %g : 1" % (k, ks), checks=[
        ("INSIDE LENGTH", fmt(inside, 1), "%s OR MORE" % fmt(shortest, 2), "A TAPE ROUND THE INSIDE, OR TWICE THE FLAT LENGTH"),
        ("WIDTH", fmt(wide), band(0.70, 0.78, 2), "CALIPERS: THE PULLEY FACES ARE %s WIDE" % fmt(DRIVE["pulley_face"], 2)),
        ("THICKNESS", fmt(thick, 4), band(0.05, 0.08, 2), "CALIPERS, NOT SQUEEZED"),
        ("ENDLESS", "", "NO CLIP OR LACING", "LOOK: A WELDED OR MOULDED JOINT ONLY"),
        ("DOES NOT STRETCH", "", "UNDER 1/8 IN", "PULL THE FLAT LOOP BY HAND AGAINST A RULE"),
    ], notes=["RATED FOR %.0f LBF OF WORKING TENSION OR MORE. A PLAIN STRETCH BELT OF URETHANE ALONE WILL NOT DO." % math.ceil(DRIVE["tight_side_lbf"]),
              "THE GENERATOR IS STOOD WHERE THE BELT PUTS IT: AT %s INSIDE THE SHAFTS ARE %s APART, AND %s FARTHER FOR EACH INCH LONGER."
              % (fmt(inside, 1), fmt(DRIVE["centre_distance"], 2), fmt(0.5 / math.cos(math.radians(DRIVE["lean_deg"])), 2))])


def fitting(sh):
    k = 3.2
    hexw, hexl, body_d, body_l, col_d, col_l = (V[n] for n in ("Fitting Hex Width", "Fitting Hex Length", "Fitting Body Diameter", "Fitting Body Length", "Fitting Collar Diameter", "Fitting Collar Length"))
    thread_l, major, tube = 0.44, 0.540, V["Tube Outside Diameter"]
    vw = View(sh, 2.3, 4.80, k)
    r1, r0 = major / 2, major / 2 - thread_l / 32.0               # 1 in 16 on the diameter
    root = 0.61 / V["Inlet Threads per Inch"]
    vw.line([(thread_l, r1), (0.03, r0), (0, r0 - 0.03), (0, -r0 + 0.03), (0.03, -r0), (thread_l, -r1)])
    for s in (1, -1):
        vw.line([(thread_l, s * (r1 - root)), (0, s * (r0 - root))], lw=0.5, color=DIM)
    u = thread_l
    hex_head_side(vw, u, u + hexl, hexw, toward=1)
    u += hexl
    vw.loop([(u, -body_d / 2), (u + body_l, -body_d / 2), (u + body_l, body_d / 2), (u, body_d / 2)])
    u += body_l
    vw.loop([(u, -col_d / 2), (u + col_l, -col_d / 2), (u + col_l, col_d / 2), (u, col_d / 2)])
    end = u + col_l
    for s in (1, -1):
        vw.line([(thread_l + hexl + 0.1, s * tube / 2), (end, s * tube / 2)], lw=0.6, color=DIM, ls=(0, (5, 3)))
    sh.centre([vw.p(-0.12, 0), vw.p(end + 0.12, 0)])
    top = vw.Y(hexw / 2) + 0.5
    sh.dim_h(vw.X(0), vw.X(thread_l), top, "(%s)" % fmt(thread_l, 2), vw.Y(r1))
    sh.dim_h(vw.X(thread_l), vw.X(end), top, "(%s)" % fmt(end - thread_l, 2), vw.Y(hexw / 2))
    sh.leader(vw.p(thread_l * 0.5, -(r0 + r1) / 2), (vw.X(0) - 0.1, vw.Y(-hexw / 2) - 0.3), "1/4-18 NPT, TAPERED", ha="right")
    sh.leader(vw.p(thread_l + hexl / 2, -hexw / 2), (vw.X(thread_l + hexl / 2) + 0.25, vw.Y(-hexw / 2) - 0.45), "(%s) HEX: A 9/16 IN WRENCH" % fmt(hexw))
    sh.leader(vw.p(end, col_d / 2), (vw.X(end) + 0.35, vw.Y(hexw / 2) + 0.1), "RELEASE COLLAR", size=7.5)
    sh.view_title(vw.X(end / 2), 3.0, "SIDE VIEW   SCALE %g : 1" % k)
    c = (8.6, 4.80)
    sh.loop([(c[0] + k * x, c[1] + k * y) for x, y in hexagon(hexw)])
    sh.circle(c, k * body_d / 2, lw=0.8), sh.circle(c, k * col_d / 2, lw=0.8), sh.circle(c, k * tube / 2)
    sh.cross(c, k * hexw / math.sqrt(3) + 0.15)
    sh.leader((c[0] + k * tube / 2 * 0.7, c[1] + k * tube / 2 * 0.7), (c[0] + k * hexw / 2 + 0.05, c[1] + k * hexw / 2 + 0.35), "%s%s TUBE" % (DIA, fmt(tube)), size=7.5)
    sh.view_title(c[0], 3.0, "TUBE END")
    return dict(scale="%g : 1" % k, checks=[
        ("THREAD", "1/4-18 NPT", "%s OVER THE THREAD" % band(0.52, 0.55, 2), "CALIPERS AT THE HEX END; 18 THREADS TO THE INCH"),
        ("TUBE", "%s OUTSIDE" % fmt(tube), "PUSHES IN, HOLDS", "THE 1/4 IN TUBE: PULL ON IT AFTER PUSHING IT HOME"),
        ("RATING", "250 PSI", "250 PSI OR MORE", "THE MAKER'S SHEET OR THE PACKET: THE TANK IS RATED %.0f" % md.RIG["tank_rating_psig"]),
        ("BODY", "BRASS", "METAL, NOT PLASTIC", "LOOK: NICKEL-PLATED BRASS"),
    ], notes=["SCREWED INTO THE NOZZLE'S INLET WITH THREAD SEALANT, BEFORE THE NOZZLE GOES INTO THE HOUSING. PRESS THE COLLAR IN TO FREE THE TUBE.",
              "A SECOND ONE, FOR THE MANIFOLD'S 1/4 NPT OUTLET, IS ON THE LIST OF THINGS TO BRING. SIZES IN BRACKETS VARY FROM MAKER TO MAKER."])


# =============================================================================================
# the set
# =============================================================================================
PARTS = [
    # number, bill of materials item, short name (file), part, callout, where it is used, material, standard, drawing function
    ("P08", 8, "shoulder_screw", "SHOULDER SCREW (THE SHAFT), AS BOUGHT", "SOCKET HEAD SHOULDER SCREW, 3/8 SHOULDER x 2-3/4, 5/16-18 THREAD",
     "The shaft: bearing, rotor, bearing and drive pulley slide onto its shoulder. One flat is cut on it after this check.",
     "ALLOY STEEL, OR 18-8 STAINLESS", "ASME B18.3", shoulder_screw),
    ("P09", 9, "bearing", "BALL BEARING R6-2Z", "R6-2Z (R6ZZ): 3/8 BORE x 7/8 OUTSIDE x 9/32 WIDE, TWO METAL SHIELDS",
     "One in the housing body (bearing A) and one in the cover (bearing B). The shaft turns in them.",
     "52100 CHROME STEEL, ABEC 1 OR BETTER", "ABMA 12.2 (R SERIES)", bearing),
    ("P10", 10, "flat_washer_5_16", "FLAT WASHER, 5/16 SAE", "FLAT WASHER, 5/16 SAE (NARROW), TYPE A",
     "On the front face of the drive pulley, under the lock washer and the hex nut.",
     "STEEL, ZINC PLATED", "ASME B18.21.1, TYPE A NARROW",
     lambda sh: washer(sh, 10, 0.344, V["Shaft Washer Diameter"], V["Shaft Washer Thickness"], (0.339, 0.359), (0.681, 0.703),
                       "IT SPREADS THE NUT'S CLAMP OVER THE PRINTED FACE OF THE DRIVE PULLEY.",
                       "THE SAE PATTERN (ASME TYPE A, NARROW SERIES). THE USS PATTERN IS .375 INSIDE AND .875 OUTSIDE: LOOSE ON THE THREAD.")),
    ("P11", 11, "lock_washer_5_16", "SPLIT LOCK WASHER, 5/16", "HELICAL SPRING LOCK WASHER, 5/16, REGULAR",
     "Between the flat washer and the hex nut on the end of the shaft.", "CARBON STEEL, HARDENED, ZINC PLATED", "ASME B18.21.1", lock_washer),
    ("P12", 12, "hex_nut_5_16", "HEX NUT, 5/16-18", "HEX NUT, 5/16-18 UNC-2B, FINISHED, GRADE 5",
     "Clamps bearing, rotor, bearing and drive pulley against the shaft screw's head.", "STEEL, GRADE 5, ZINC PLATED", "ASME B18.2.2", hex_nut),
    ("P13", 13, "cap_screw_2_3_4", "HEX HEAD CAP SCREW, 1/4-20 x 2-3/4", "HEX HEAD CAP SCREW, 1/4-20 UNC-2A x 2-3/4, GRADE 5",
     "The four housing bolts: through the cover, the body and the liner, heads at the front.", "MEDIUM CARBON STEEL, GRADE 5, ZINC PLATED", "ASME B18.2.1",
     lambda sh: cap_screw(sh, 13, V["Bolt Length"], V["Bolt Thread Length"], 1.9,
                          ["HEADS ON THE COVER, EACH ON A FLAT WASHER (ITEM 15); A WASHER AND A LOCK NUT (ITEM 16) BEHIND THE LINER. THE COVER,",
                           "BODY AND LINER ARE %s THICK TOGETHER: THE THREAD HAS TO START INSIDE THAT, AND THE END HAS TO PASS THE NUT." % fmt(V["Bolt Grip"] - 2 * V["Washer Thickness"], 2)],
                          [("LENGTH UNDER THE HEAD", fmt(V["Bolt Length"], 2), band(V["Bolt Length"] - 0.05, V["Bolt Length"] + 0.03, 2), "CALIPERS OR A RULE"),
                           ("THREAD LENGTH", fmt(V["Bolt Thread Length"], 2), "%s OR MORE" % fmt(math.ceil((V["Bolt Length"] - V["Bolt Grip"] + 0.03) * 20) / 20, 2), "A RULE"),
                           ("THREAD", "1/4-20", "A NUT RUNS ON", "A LOCK NUT (ITEM 16), UP TO ITS NYLON RING")])),
    ("P14", 14, "cap_screw_3_4", "HEX HEAD CAP SCREW, 1/4-20 x 3/4, FULL THREAD", "HEX HEAD CAP SCREW, 1/4-20 UNC-2A x 3/4, FULLY THREADED, GRADE 5",
     "The two set screws of the generator pulley: one bears on the generator's key, one on its shaft.", "MEDIUM CARBON STEEL, GRADE 5, ZINC PLATED", "ASME B18.2.1",
     lambda sh: cap_screw(sh, 14, V["Set Screw Length"], V["Set Screw Length"], 3.6,
                          ["EACH SCREWS THROUGH A LOCK NUT (ITEM 16) HELD IN A POCKET OF THE PULLEY'S HUB, DOWN ONTO THE KEY OR THE SHAFT.",
                           "IT MUST BE THREADED RIGHT UP TO THE HEAD: A PLAIN SHANK WOULD STOP IN THE NUT BEFORE THE SCREW BEARS."],
                          [("LENGTH UNDER THE HEAD", fmt(V["Set Screw Length"], 2), band(V["Set Screw Length"] - 0.03, V["Set Screw Length"] + 0.03, 2), "CALIPERS"),
                           ("THREADED TO THE HEAD", "FULL", "WITHIN 2 THREADS", "LOOK: NO PLAIN SHANK"),
                           ("THREAD", "1/4-20", "A NUT RUNS ON", "A LOCK NUT (ITEM 16), UP TO ITS NYLON RING")])),
    ("P15", 15, "flat_washer_1_4", "FLAT WASHER, 1/4 SAE", "FLAT WASHER, 1/4 SAE (NARROW), TYPE A",
     "Under the head and under the nut of each of the four housing bolts.", "STEEL, ZINC PLATED", "ASME B18.21.1, TYPE A NARROW",
     lambda sh: washer(sh, 15, 0.281, V["Washer Outer Diameter"], V["Washer Thickness"], (0.276, 0.296), (0.618, 0.640),
                       "EIGHT: ONE UNDER EACH BOLT HEAD ON THE COVER, ONE UNDER EACH NUT BEHIND THE LINER. THE BOLT LOBES ARE %s ACROSS." % fmt(2 * V["Bolt Boss Radius"], 2),
                       "THE SAE PATTERN (ASME TYPE A, NARROW SERIES). THE USS PATTERN IS .734 OUTSIDE: WIDER THAN THE BOLT LOBES.")),
    ("P16", 16, "lock_nut_1_4", "LOCK NUT, NYLON INSERT, 1/4-20", "NYLON INSERT LOCK NUT, 1/4-20 UNC-2B, STANDARD HEIGHT",
     "Four on the housing bolts; two captive in the generator pulley's hub for its set screws.", "STEEL, ZINC PLATED, NYLON INSERT", "ASME B18.16.6", lock_nut),
    ("P17", 17, "flat_belt", "FLAT BELT, ENDLESS", "ENDLESS FLAT BELT, 3/4 WIDE x 1/16 THICK x 27 INSIDE LENGTH",
     "From the drive pulley on the motor's shaft to the large pulley on the generator.", "RUBBER OR URETHANE FACES ON A CORD OR FABRIC CORE", "NONE: TO THE MAKER'S LIST", belt),
    ("P18", 18, "air_fitting", "PUSH-TO-CONNECT FITTING, STRAIGHT", "PUSH-TO-CONNECT MALE CONNECTOR, 1/4 TUBE x 1/4-18 NPT, NICKEL-PLATED BRASS",
     "In the nozzle's inlet. The 1/4 in air tube from the manifold pushes into it.", "NICKEL-PLATED BRASS", "THREAD: ASME B1.20.1", fitting),
]
# every part that is not printed, and the drawing that shows it (number, file)
DRAWING_LIST = [(7, "HACKALLAX-AM-005", "nozzle_drawing.pdf", "Toleranced drawing, to make it from")] + \
               [(8, "HACKALLAX-AM-008", "shaft_flat_drawing.pdf", "The flat cut on the bought screw")] + \
               [(item, "HACKALLAX-AM-" + number, "purchased_parts_drawings.pdf", "As bought: sizes to check") for number, item, *_ in PARTS]


assert all(number in md.DRAWINGS[item] for number, item, *_ in PARTS) and len(PARTS) == len(md.DRAWINGS) - 1, "the sheets do not match make_docs.DRAWINGS"


def drawing_list(sheets):
    sh = Sheet("P00", "DRAWINGS OF THE PARTS THAT ARE NOT PRINTED", "HACKALLAX AIR MOTOR: ONE MACHINED PART AND ELEVEN KINDS OF PURCHASED PART",
               "The six printed parts are made from the nTop notebook. Every other part is on a drawing: check each against its sheet before the build.")
    cols = (0.55, 1.15, 5.15, 5.75, 7.75)
    y0 = 6.75
    for x, head in zip(cols, ("ITEM", "PART", "QTY", "DRAWING", "WHAT IT IS FOR, AND WHERE")):
        sh.text(x, y0, head, 7.6, ha="left", color=BLUE, weight="bold")
    sh.line([(0.5, y0 - 0.14), (10.5, y0 - 0.14)], 0.6, INK)
    rows = sorted(DRAWING_LIST, key=lambda r: (r[0], r[1]))
    page_of = {number: i + 2 for i, (number, *_) in enumerate(PARTS)}
    for i, (item, number, file, what) in enumerate(rows):
        y = y0 - 0.42 - 0.36 * i
        _, desc, size, qty, _ = BOM[item]
        where = ("%s, SHEET %d" % (file, page_of[number.split("-")[-1]])) if number.split("-")[-1] in page_of else file
        sh.text(cols[0], y, "%d" % item, 8, ha="left", color=INK)
        sh.text(cols[1], y, desc.split(",")[0].upper() if item not in (13, 14) else desc.upper().replace(", GRADE 5", ""), 7.6, ha="left", color=INK)
        sh.text(cols[1], y - 0.15, size.upper(), 6.2, ha="left")
        sh.text(cols[2], y, "%d" % qty, 8, ha="left", color=INK)
        sh.text(cols[3], y, number, 7.6, ha="left", color=INK, weight="bold")
        sh.text(cols[4], y, what.upper(), 7.0, ha="left")
        sh.text(cols[4], y - 0.15, where, 6.2, ha="left")
    total = sum(BOM[item][3] for item in sorted({r[0] for r in rows}))
    sh.text(0.55, 0.95, "%d PARTS THAT ARE NOT PRINTED, IN %d LINES OF THE BILL OF MATERIALS. SIZES IN INCHES." % (total, len({r[0] for r in rows})), 7.4, ha="left", color=INK)
    sh.text(0.55, 0.72, "ON EACH SHEET: DRAWN = THE SIZE THE MOTOR IS DESIGNED ROUND.  ACCEPT = THE BAND TO PASS ON BUILD DAY.  A SIZE IN BRACKETS VARIES FROM MAKER TO MAKER.", 7.0, ha="left")
    sh.text(0.55, 0.52, "HACKALLAX-AM-P00  REV %s   SHEET 1 OF %d" % (REV, sheets), 7.0, ha="left")
    return sh


def main():
    os.makedirs(OUT, exist_ok=True)
    for old in os.listdir(OUT):
        if old.endswith(".png"):
            os.remove(os.path.join(OUT, old))
    sheets = len(PARTS) + 1
    with PdfPages(os.path.join(HERE, "purchased_parts_drawings.pdf")) as pdf:
        first = drawing_list(sheets)
        pdf.savefig(first.fig, facecolor=PAPER)
        first.fig.savefig(os.path.join(OUT, "P00_drawing_list.png"), dpi=110, facecolor=PAPER)
        plt.close(first.fig)
        for i, (number, item, stem, name, callout, use, material, standard, draw) in enumerate(PARTS):
            sh = Sheet(number, name, callout, use)
            got = draw(sh)
            sh.finish(item, name, material, standard, got["scale"], got["checks"], got["notes"], i + 2, sheets)
            pdf.savefig(sh.fig, facecolor=PAPER)
            sh.fig.savefig(os.path.join(OUT, "%s_%s.png" % (number, stem)), dpi=110, facecolor=PAPER)
            plt.close(sh.fig)
        info = pdf.infodict()
        info["Title"] = "Hackallax air motor: drawings of the purchased parts"
    print("purchased part drawings written: %d sheets, docs/purchased_parts_drawings.pdf and docs/drawings/*.png" % sheets)


if __name__ == "__main__":
    main()
