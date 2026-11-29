"""Small static SVG charts for the report, in the nTop palette.

One blue for the data, greys for context, ink for every label. Thin marks, hairline
grid, a legend whenever there are two series, and a <title> on each mark so hovering
shows its value. Identity never rests on colour alone: context marks are hollow and
every series is labelled.
"""
BLUE, BLUE_DARK, GREY, GRID = "#1D70FF", "#16489D", "#6D6C6A", "#DDD8D3"
INK, MUTED, SURFACE = "#0D0C0B", "#6D6C6A", "#FFFFFF"
FONT = "font-family:'Inter','Helvetica Neue',Arial,sans-serif"


def nice_ticks(lo, hi, n=5):
    span = hi - lo
    raw = span / max(n, 1)
    mag = 10 ** __import__("math").floor(__import__("math").log10(raw))
    step = min((s for s in (1, 2, 2.5, 5, 10) if s * mag >= raw), default=10) * mag
    first = __import__("math").ceil(lo / step - 1e-9) * step
    out, v = [], first
    while v <= hi + 1e-9:
        out.append(round(v, 10))
        v += step
    return out


def fmt(v):
    if abs(v) >= 1000:
        return "{:,.0f}".format(v)
    if abs(v) >= 10 or float(v).is_integer():
        return "%g" % round(v, 1)
    return "%g" % round(v, 2)


class Plot:
    def __init__(self, w=360, h=230, xr=(0, 1), yr=(0, 1), xlabel="", ylabel="", left=46, bottom=34, top=14, right=14):
        self.w, self.h, self.xr, self.yr = w, h, xr, yr
        self.l, self.b, self.t, self.r = left, bottom, top, right
        self.parts = []
        self.xlabel, self.ylabel = xlabel, ylabel

    def x(self, v):
        return self.l + (v - self.xr[0]) / (self.xr[1] - self.xr[0]) * (self.w - self.l - self.r)

    def y(self, v):
        return self.h - self.b - (v - self.yr[0]) / (self.yr[1] - self.yr[0]) * (self.h - self.b - self.t)

    def axes(self, xticks=None, yticks=None, xfmt=fmt, yfmt=fmt):
        p = self.parts
        for v in (yticks if yticks is not None else nice_ticks(*self.yr)):
            p.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1"/>' % (self.l, self.y(v), self.w - self.r, self.y(v), GRID))
            p.append('<text x="%.1f" y="%.1f" text-anchor="end" font-size="9.5" fill="%s">%s</text>' % (self.l - 6, self.y(v) + 3.2, MUTED, yfmt(v)))
        for v in (xticks if xticks is not None else nice_ticks(*self.xr)):
            p.append('<text x="%.1f" y="%.1f" text-anchor="middle" font-size="9.5" fill="%s">%s</text>' % (self.x(v), self.h - self.b + 13, MUTED, xfmt(v)))
        p.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1"/>' % (self.l, self.h - self.b, self.w - self.r, self.h - self.b, MUTED))
        if self.xlabel:
            p.append('<text x="%.1f" y="%.1f" text-anchor="middle" font-size="10" fill="%s">%s</text>' % ((self.l + self.w - self.r) / 2, self.h - 5, INK, self.xlabel))
        if self.ylabel:
            p.append('<text x="11" y="%.1f" text-anchor="middle" font-size="10" fill="%s" transform="rotate(-90 11 %.1f)">%s</text>' % ((self.t + self.h - self.b) / 2, INK, (self.t + self.h - self.b) / 2, self.ylabel))

    def dots(self, pts, r=2.2, color=BLUE, hollow=False, tip=None):
        for i, (px, py) in enumerate(pts):
            title = "<title>%s</title>" % tip(i) if tip else ""
            if hollow:
                self.parts.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="none" stroke="%s" stroke-width="0.8" opacity="0.7">%s</circle>' % (self.x(px), self.y(py), r, color, title))
            else:
                self.parts.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s" opacity="0.85">%s</circle>' % (self.x(px), self.y(py), r, color, title))

    def line(self, pts, color=BLUE, width=2, dash=None, wash=False):
        path = " ".join("%s%.1f,%.1f" % ("M" if i == 0 else "L", self.x(px), self.y(py)) for i, (px, py) in enumerate(pts))
        if wash:
            area = path + " L%.1f,%.1f L%.1f,%.1f Z" % (self.x(pts[-1][0]), self.y(self.yr[0]), self.x(pts[0][0]), self.y(self.yr[0]))
            self.parts.append('<path d="%s" fill="%s" opacity="0.10"/>' % (area, color))
        self.parts.append('<path d="%s" fill="none" stroke="%s" stroke-width="%s" stroke-linejoin="round" stroke-linecap="round"%s/>'
                          % (path, color, width, ' stroke-dasharray="%s"' % dash if dash else ""))

    def marker(self, px, py, label, dx=8, dy=-8, anchor="start", color=BLUE_DARK):
        self.parts.append('<circle cx="%.1f" cy="%.1f" r="5" fill="%s" stroke="%s" stroke-width="2"><title>%s</title></circle>' % (self.x(px), self.y(py), color, SURFACE, label))
        self.label(px, py, label, dx, dy, anchor)

    def label(self, px, py, text, dx=0, dy=0, anchor="start", size=10, color=INK, weight="600"):
        self.parts.append('<text x="%.1f" y="%.1f" text-anchor="%s" font-size="%s" font-weight="%s" fill="%s">%s</text>' % (self.x(px) + dx, self.y(py) + dy, anchor, size, weight, color, text))

    def vline(self, px, label=None, color=GREY):
        self.parts.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1"/>' % (self.x(px), self.t, self.x(px), self.h - self.b, color))
        if label:
            self.parts.append('<text x="%.1f" y="%.1f" text-anchor="middle" font-size="9.5" fill="%s">%s</text>' % (self.x(px), self.t - 3, INK, label))

    def legend(self, items, x=None, y=None):
        """items: (label, kind, colour) with kind 'dot', 'ring' or 'line' or 'dash'."""
        cx, cy = (x if x is not None else self.l + 8), (y if y is not None else self.t + 8)
        for label, kind, color in items:
            if kind == "dot":
                self.parts.append('<circle cx="%.1f" cy="%.1f" r="3.5" fill="%s"/>' % (cx + 4, cy, color))
            elif kind == "ring":
                self.parts.append('<circle cx="%.1f" cy="%.1f" r="3.2" fill="none" stroke="%s" stroke-width="1"/>' % (cx + 4, cy, color))
            else:
                self.parts.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="2"%s/>' % (cx - 2, cy, cx + 10, cy, color, ' stroke-dasharray="4 3"' if kind == "dash" else ""))
            self.parts.append('<text x="%.1f" y="%.1f" font-size="9.5" fill="%s">%s</text>' % (cx + 15, cy + 3.3, INK, label))
            cy += 14

    def svg(self):
        return ('<svg viewBox="0 0 %d %d" width="100%%" role="img" style="%s">' % (self.w, self.h, FONT)) + "".join(self.parts) + "</svg>"


def hbars(rows, w=360, row_h=19, label_w=118, vmax=None, value_fmt=lambda v: "%+.2f" % v):
    """Signed horizontal bars about a zero line. rows: (label, value)."""
    vmax = vmax or max(abs(v) for _, v in rows) * 1.25
    h = row_h * len(rows) + 22
    zero = label_w + (w - label_w - 40) / 2
    half = (w - label_w - 40) / 2
    out = ['<svg viewBox="0 0 %d %d" width="100%%" role="img" style="%s">' % (w, h, FONT)]
    out.append('<line x1="%.1f" y1="4" x2="%.1f" y2="%d" stroke="%s" stroke-width="1"/>' % (zero, zero, h - 16, MUTED))
    for i, (label, v) in enumerate(rows):
        y = 6 + i * row_h
        length = abs(v) / vmax * half
        x = zero if v >= 0 else zero - length
        r = min(4, length / 2)
        # rounded at the data end, square at the zero line
        if v >= 0:
            d = "M%.1f,%.1f h%.1f a%.1f,%.1f 0 0 1 %.1f,%.1f v%.1f a%.1f,%.1f 0 0 1 -%.1f,%.1f h-%.1f Z" % (x, y, length - r, r, r, r, r, 12 - 2 * r, r, r, r, r, length - r)
        else:
            d = "M%.1f,%.1f h-%.1f a%.1f,%.1f 0 0 0 -%.1f,%.1f v%.1f a%.1f,%.1f 0 0 0 %.1f,%.1f h%.1f Z" % (zero, y, length - r, r, r, r, r, 12 - 2 * r, r, r, r, r, length - r)
        out.append('<path d="%s" fill="%s"><title>%s: %s</title></path>' % (d, BLUE, label, value_fmt(v)))
        out.append('<text x="%.1f" y="%.1f" text-anchor="end" font-size="10" fill="%s">%s</text>' % (label_w - 8, y + 9.5, INK, label))
        tx = zero + length + 5 if v >= 0 else zero - length - 5
        out.append('<text x="%.1f" y="%.1f" text-anchor="%s" font-size="9.5" fill="%s">%s</text>' % (tx, y + 9.5, "start" if v >= 0 else "end", MUTED, value_fmt(v)))
    out.append('<text x="%.1f" y="%d" text-anchor="middle" font-size="9.5" fill="%s">lowers it  |  raises it</text>' % (zero, h - 3, MUTED))
    out.append("</svg>")
    return "".join(out)


def spearman(xs, ys):
    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        for rank, i in enumerate(order):
            r[i] = rank
        return r
    rx, ry = ranks(xs), ranks(ys)
    n = len(xs)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else 0.0
