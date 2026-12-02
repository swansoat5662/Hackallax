"""Finish the video: average the run's sub-frames into motion blur, draw the captions and the
predicted-performance read-out over the rendered frames, and encode the MP4.

    .venv-usd/Scripts/python video/overlay.py                    # video/hackallax_air_motor.mp4
    .venv-usd/Scripts/python video/overlay.py --still 1500 out.png
    .venv-usd/Scripts/python video/overlay.py --range 690 900 piece.mp4

The numbers on screen come from ntop/build/design.json: the 30 s run the sizing model predicts
for the final design on the organisers' rig (one 20 gal tank blowing down from 200 psig into
the 1 hp generator and a load resistor). They are labelled as predicted: nothing has been measured.
"""
import json
import os
import subprocess
import sys
import textwrap

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
import timeline as tl     # noqa: E402

FRAMES = os.environ.get("HACKALLAX_FRAMES", os.path.join(HERE, "frames"))       # where render_frames.py wrote
OUT = os.path.join(HERE, "hackallax_air_motor.mp4")
W, H = tl.WIDTH, tl.HEIGHT
DOC = json.load(open(os.path.join(ROOT, "ntop", "build", "design.json")))
P, LN = DOC["performance"], DOC["liner"]           # the sizing model's run, and its liner estimates
HOLES = json.load(open(os.path.join(ROOT, "ntop", "build", "liner_check.json")))
QUIET = json.load(open(os.path.join(HERE, "scene", "scene_info.json")))["quiet"]      # the liner shot's cameras and key dimensions
TRACE = np.array(P["trace"])                       # time s, wheel speed rpm, shaft power hp, power in the load W, tank psig
T, RPM, HP, WATTS, PSIG = (TRACE[:, k] for k in range(5))
ENERGY = np.concatenate([[0.0], np.cumsum(0.5 * (WATTS[1:] + WATTS[:-1]) * np.diff(T))])        # J in the load resistor
TORQUE = np.where(RPM > 1.0, 63025.0 * HP / np.maximum(RPM, 1.0), 0.0)                           # in lbf at the motor's shaft
RATIO = DOC["drive"]["ratio"]                      # wheel speed over generator speed
SECOND = int(round(1.0 / (T[1] - T[0])))           # samples in one second of the trace
BEST = np.array([WATTS[max(0, i - SECOND):i + 1].mean() if i >= SECOND else 0.0 for i in range(len(T))])      # average of the second just ended
BEST = np.maximum.accumulate(BEST)                 # the best second so far


def _sample(column):
    """One column of the uncertainty sample (dakota/robust.dat), sorted."""
    with open(os.path.join(ROOT, "dakota", "robust.dat")) as fh:
        head = fh.readline().replace("%", "").split()
        return sorted(float(line.split()[head.index(column)]) for line in fh if line.strip())


SAMPLE = _sample("average_W")                      # the 30 s average over what is not known about the rig and the losses

# nTop palette. On a dark ground: white headings, light grey text, one blue.
WHITE, LIGHT, MIDLIGHT, MEDIUM = (255, 255, 255), (200, 196, 191), (154, 154, 154), (109, 108, 106)
BLUE = (29, 112, 255)
GROUND = (44, 44, 44)                              # the floor as it renders (darkest grey, lit)
_BAR = json.load(open(os.path.join(ROOT, "ntop", "build", "notebook_values.json")))["values"]["Nozzle Bar Size"]
BAR = {0.75: "3/4", 0.875: "7/8", 1.0: "1"}.get(round(_BAR, 3), "%.3f" % _BAR)
GAP = {0.25: "1/4", 0.3125: "5/16", 0.375: "3/8"}.get(round(LN["duct_gap"], 4), "%.2f" % LN["duct_gap"])
FONTS = "C:/Windows/Fonts/"
_cache = {}


def font(kind, size):
    key = (kind, size)
    if key not in _cache:
        name = {"bold": "seguisb.ttf", "text": "segoeui.ttf", "mono": "consola.ttf"}[kind]
        _cache[key] = ImageFont.truetype(FONTS + name, size)
    return _cache[key]


def fmt(x):
    return "{:,.0f}".format(x)


def ramp(frame, start, end, fade=8):
    """1 inside [start, end), easing in and out over `fade` frames."""
    a = min(1.0, max(0.0, (frame - start + 1) / fade), max(0.0, (end - frame) / fade))
    return a * a * (3 - 2 * a)


class Layer:
    """Text and shapes with per-item opacity, composited over a frame."""

    def __init__(self):
        self.img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def text(self, xy, s, kind, size, colour, alpha=1.0, anchor="la", spacing=0):
        if alpha <= 0.003:
            return 0
        f = font(kind, size)
        if spacing:                                     # letter-spaced capitals, as on the nTop palette sheet
            x, wide = xy[0], sum(f.getlength(c) + spacing for c in s) - spacing
            x -= wide if anchor[0] == "r" else wide / 2 if anchor[0] == "m" else 0
            for c in s:
                self.d.text((x, xy[1]), c, font=f, fill=colour + (int(255 * alpha),), anchor="l" + anchor[1])
                x += f.getlength(c) + spacing
            return x - xy[0]
        self.d.text(xy, s, font=f, fill=colour + (int(255 * alpha),), anchor=anchor)
        return f.getlength(s)

    def rect(self, box, colour, alpha=1.0):
        if alpha > 0.003:
            self.d.rectangle(box, fill=colour + (int(255 * alpha),))

    def line(self, pts, colour, width, alpha=1.0):
        if alpha > 0.003 and len(pts) > 1:
            self.d.line(pts, fill=colour + (int(255 * alpha),), width=width, joint="curve")

    def dot(self, xy, r, colour, alpha=1.0, ring=None):
        if alpha > 0.003:
            if ring:
                self.d.ellipse([xy[0] - r - 3, xy[1] - r - 3, xy[0] + r + 3, xy[1] + r + 3], fill=ring + (int(255 * alpha),))
            self.d.ellipse([xy[0] - r, xy[1] - r, xy[0] + r, xy[1] + r], fill=colour + (int(255 * alpha),))


def caption(layer, frame, start, end, number, kicker, title, sub="", x=96, y=72, right=False, plate=False):
    """Section label, title and a supporting line or two, wrapped to stay in the left of the frame."""
    a = ramp(frame, start, end)
    if a <= 0:
        return
    anchor = "ra" if right else "la"
    heads = textwrap.wrap(title, 32, break_on_hyphens=False)
    lines = [piece for line in sub.splitlines() for piece in textwrap.wrap(line, 46)]
    wide = max([font("bold", 52).getlength(h) for h in heads] + [font("mono", 24).getlength(kicker) * 1.6 + 120] + [font("text", 30).getlength(line) for line in lines])
    below = y + 40 + 62 * len(heads) + 14                  # where the supporting lines start
    # where the words cross a part a plate in the ground colour keeps them readable
    if plate:
        layer.rect([x - 28, y - 20, x + wide + 28, below + 42 * len(lines) + 14], GROUND, 0.72 * a)
    if right:
        layer.text((x, y), "%s — %s" % (number, kicker), "mono", 24, LIGHT, a, anchor="ra", spacing=2)
    else:
        layer.rect([x, y + 4, x + 14, y + 18], BLUE, a)
        layer.text((x + 28, y), "%s — %s" % (number, kicker), "mono", 24, LIGHT, a, spacing=2)
    for i, head in enumerate(heads):
        layer.text((x, y + 40 + 62 * i), head, "bold", 52, WHITE, a, anchor=anchor)
    for i, line in enumerate(lines):
        layer.text((x, below + 42 * i), line, "text", 30, LIGHT, a, anchor=anchor)


def readout(layer, frame):
    """The predicted 30 s test, drawn as it runs. It sits on the left: the generator stands to the right of the motor."""
    a = ramp(frame, tl.RUN[0] + 4, tl.END + 99, fade=12)
    if a <= 0:
        return
    t = tl.test_time(frame)
    done = t >= tl.TEST_SECONDS - 1e-6
    x0, x1, y = 96, 740, 60
    layer.rect([x0, y + 4, x0 + 14, y + 18], BLUE, a)
    layer.text((x0 + 28, y), "05 — RUNNING ON THE AIR JET", "mono", 24, LIGHT, a, spacing=2)
    layer.text((x0, y + 40), "30 second test", "bold", 52, WHITE, a)
    # the label that says what these numbers are
    layer.rect([x0, y + 122, x0 + 150, y + 158], BLUE, a)
    layer.text((x0 + 75, y + 140), "PREDICTED", "mono", 22, WHITE, a, anchor="mm", spacing=1)
    layer.text((x0 + 168, y + 140), "one 20 gal tank from %.0f psig. Not yet measured." % DOC["rig"]["charge_psig"], "text", 24, LIGHT, a, anchor="lm")
    # test clock, and the tank
    cy = y + 196
    layer.text((x0, cy), "TEST TIME", "mono", 20, MIDLIGHT, a, spacing=2)
    layer.text((x1, cy - 6), "%04.1f s of 30 s  ·  tank %.0f psig" % (t, float(np.interp(t, T, PSIG))), "bold", 28, WHITE, a, anchor="ra")
    layer.rect([x0, cy + 38, x1, cy + 41], MEDIUM, a)
    layer.rect([x0, cy + 37, x0 + (x1 - x0) * t / tl.TEST_SECONDS, cy + 42], BLUE, a)
    # six numbers: what the motor is doing now, and the two scores as they stand
    watts, rpm = float(np.interp(t, T, WATTS)), float(np.interp(t, T, RPM))
    tq, en = float(np.interp(t, T, TORQUE)), float(np.interp(t, T, ENERGY))
    best = float(np.interp(t, T, BEST))
    tiles = [
        ("POWER IN THE LOAD", fmt(watts), "W", "%.2f hp at the motor's shaft" % float(np.interp(t, T, HP))),
        ("SPEED OF THE WHEEL", fmt(round(rpm, -2)), "rpm", "generator %s rpm" % fmt(round(rpm / RATIO, -1))),
        ("TORQUE AT THE SHAFT", "%.1f" % tq, "in lbf", "%.1f N m at the generator" % (tq * 0.112985 * RATIO * DOC["performance"]["drive_efficiency"])),
        ("ENERGY IN THE LOAD", "%.1f" % (en / 1000.0), "kJ", "%s ft lbf" % fmt(round(en / 1.35582, -2))),
        ("SCORE: BEST SECOND", fmt(best), "W", "the best 1 s average" + ("" if done else " so far")),
        ("SCORE: 30 S AVERAGE", fmt(en / tl.TEST_SECONDS), "W", "the energy" + ("" if done else " so far") + ", over 30 s"),
    ]
    ty = cy + 72
    for i, (label, value, unit, sub) in enumerate(tiles):
        tx = x0 + (i % 2) * 336
        yy = ty + (i // 2) * 158
        score = i >= 4
        layer.text((tx, yy), label, "mono", 20, LIGHT if score else MIDLIGHT, a, spacing=2)
        wv = layer.text((tx, yy + 26), value, "bold", 64, WHITE, a)
        layer.text((tx + wv + 12, yy + 84), unit, "text", 28, LIGHT, a, anchor="ls")
        layer.text((tx, yy + 106), sub, "text", 22, MIDLIGHT, a)
    # power in the load against time: one series, so no legend; the title names it
    gy0, gy1 = ty + 3 * 158 + 30, ty + 3 * 158 + 30 + 112
    layer.text((x0, gy0 - 32), "POWER IN THE LOAD THROUGH THE TEST, W", "mono", 20, MIDLIGHT, a, spacing=2)
    top = WATTS.max() * 1.15

    def pt(tt, v):
        return (x0 + (x1 - x0) * tt / tl.TEST_SECONDS, gy1 - (gy1 - gy0) * v / top)

    layer.rect([x0, gy1, x1, gy1 + 1], MEDIUM, a)
    layer.line([pt(tt, v) for tt, v in zip(T, WATTS)], MEDIUM, 2, a)                       # the whole predicted curve, faint
    k = int(np.searchsorted(T, t))
    live = [pt(tt, v) for tt, v in zip(T[:k], WATTS[:k])] + [pt(t, watts)]
    layer.line(live, BLUE, 4, a)
    layer.dot(pt(t, watts), 7, BLUE, a, ring=GROUND)
    layer.text((x0, gy1 + 8), "0", "mono", 20, MIDLIGHT, a)
    layer.text((x1, gy1 + 8), "30 s", "mono", 20, MIDLIGHT, a, anchor="ra")
    layer.text((x0, gy1 + 40), "The wheel is drawn slowed down: at its fastest it turns %.0f times a second." % (RPM.max() / 60.0), "text", 22, MIDLIGHT, a)
    n = len(SAMPLE)
    layer.text((x0, gy1 + 70), "This is the nominal case. Over the unknowns the average runs %.0f to %.0f W, median %.0f."
               % (SAMPLE[n // 20], SAMPLE[-n // 20], SAMPLE[n // 2]), "text", 22, MIDLIGHT, a)


def on_screen(frame, point):
    """Where a point of the motor (cm from the wheel's centre, nTop's axes) is in the picture in
    the liner shot, from the camera build_scene.py stored for that frame."""
    views = QUIET["views"]
    k = min(len(views) - 1, max(0, int(frame) - QUIET["first"]))
    eye, target = np.array(views[k]["eye"]), np.array(views[k]["target"])
    fwd = (target - eye) / np.linalg.norm(target - eye)
    right = np.cross(fwd, [0.0, 0.0, 1.0])
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    d = np.asarray(point, float) + QUIET["home"] - eye
    scale = tl.FOCAL / tl.APERTURE * W / float(d @ fwd)
    return W / 2 + scale * float(d @ right), H / 2 - scale * float(d @ up)


def callout(layer, a, at, part, title, sub=""):
    """A label at a fixed place with a line to the part it names."""
    if a <= 0.003:
        return
    wide = layer.text(at, title, "bold", 28, WHITE, a)
    if sub:
        layer.text((at[0], at[1] + 38), sub, "text", 22, LIGHT, a)
    layer.line([(at[0] + wide + 14, at[1] + 20), part], LIGHT, 2, a)
    layer.dot(part, 5, WHITE, a, ring=GROUND)


def liner(layer, frame):
    """The exhaust liner: what it is tuned to and what the sizing model expects of it."""
    q0, qc, q1 = tl.QUIET[0], tl.QUIET_CUT, tl.QUIET[1]
    a = ramp(frame, q0 + 3, q1, fade=10)
    if a <= 0:
        return
    sec = (frame - q0) / tl.FPS
    x0, x1, y = 1180, 1824, 84
    under = a * ramp(frame, qc, q1)                       # in the close view the liner runs on under the read-out:
    layer.rect([x0 - 48, 0, W, H], GROUND, under)         # the read-out gets the ground colour behind it,
    for i in range(12):                                   # with a soft edge so the floor shows no seam
        layer.rect([x0 - 84 + 3 * i, 0, x0 - 82 + 3 * i, H], GROUND, under * (i + 1) / 13.0)
    layer.rect([x0, y + 4, x0 + 14, y + 18], BLUE, a)
    layer.text((x0 + 28, y), "04 — QUIETED", "mono", 24, LIGHT, a, spacing=2)
    layer.text((x0, y + 40), "The exhaust liner", "bold", 52, WHITE, a)
    layer.rect([x0, y + 122, x0 + 150, y + 158], BLUE, a)
    layer.text((x0 + 75, y + 140), "PREDICTED", "mono", 22, WHITE, a, anchor="mm", spacing=1)
    layer.text((x0 + 168, y + 140), "by the sizing model. Not yet measured.", "text", 24, LIGHT, a, anchor="lm")
    # what the picture is showing, for each of the two views
    for lines, start, end in ((("The exhaust leaves low in the back wall, runs up a", "%s in gap along the liner and out at the top." % GAP), q0 + 3, qc),
                              (("Every facesheet hole opens into a cell of the Schwarz P", "core. The air in the hole bounces on the air in the cell."), qc, q1)):
        b = a * ramp(frame, start, end)
        for i, line in enumerate(lines):
            layer.text((x0, y + 184 + 34 * i), line, "text", 25, LIGHT, b)
    # four numbers
    tone, tuned = LN["target_hz"], LN["exo_resonance_hz"]
    turns = P["speed_half_rpm"] / 60.0
    tiles = [
        ("BUCKET TONE, MID-RUN", fmt(round(tone, -1)), "Hz", "%d buckets, %.0f turns a second" % (DOC["design"]["bucket_count"], turns)),
        ("LINER TUNED TO", fmt(round(tuned, -1)), "Hz", "by cell size and hole size"),
        # the report's reading of the estimate below: of the order of 10 dB, because the estimate is outside its tested range
        ("EXPECTED OFF THE TONE", "~10", "dB", "the duct estimate reads %.0f dB" % LN["attenuation_db_at_target_loud"]),
        ("BACK PRESSURE", "%.2f" % P["back_pressure_psi"], "psi", "costs %.1f%% of the power" % (100 * LN["back_pressure_cost"])),
    ]
    ty = y + 276
    for i, (label, value, unit, sub) in enumerate(tiles):
        b = a * ramp(frame, q0 + 9 + 9 * i, q1)
        tx, yy = x0 + (i % 2) * 336, ty + (i // 2) * 176
        layer.text((tx, yy), label, "mono", 20, MIDLIGHT, b, spacing=2)
        wv = layer.text((tx, yy + 28), value, "bold", 72, WHITE, b)
        layer.text((tx + wv + 12, yy + 92), unit, "text", 30, LIGHT, b, anchor="ls")
        layer.text((tx, yy + 118), sub, "text", 22, MIDLIGHT, b)
    # the estimate against frequency: one series, named by the title; the tone marked on it
    b = a * ramp(frame, q0 + 48, q1)
    gy0, gy1 = ty + 388, ty + 388 + 128
    spec = np.array(LN["spectrum"])                                      # Hz, absorption and dB small-signal, absorption and dB at the duct's sound level
    khz, db = spec[:, 0] / 1000.0, spec[:, 4]
    lo, hi, top = 1.0, 10.0, 1.18 * db.max()

    def pt(k, v):
        return (x0 + (x1 - x0) * (k - lo) / (hi - lo), gy1 - (gy1 - gy0) * v / top)

    layer.text((x0, gy0 - 34), "ESTIMATED ATTENUATION IN THE LINED GAP, DB", "mono", 20, MIDLIGHT, b, spacing=2)
    layer.rect([x0, gy1, x1, gy1 + 1], MEDIUM, b)
    drawn = lo + (hi - lo) * min(1.0, max(0.0, (frame - (q0 + 52)) / 34.0))      # the curve draws itself from the left
    keep = (khz >= lo) & (khz <= drawn)
    curve = [pt(k, v) for k, v in zip(khz[keep], db[keep])]
    if drawn < hi and len(curve):
        curve.append(pt(drawn, float(np.interp(drawn, khz, db))))
    layer.line(curve, BLUE, 4, b)
    at_tone = float(np.interp(tone / 1000.0, khz, db))
    c = b * ramp(frame, q0 + 52 + 34.0 * (tone / 1000.0 - lo) / (hi - lo), q1)
    layer.line([pt(tone / 1000.0, 0), pt(tone / 1000.0, at_tone)], LIGHT, 2, c)
    layer.dot(pt(tone / 1000.0, at_tone), 7, BLUE, c, ring=GROUND)
    layer.text((x1, gy0 + 20), "%.0f dB at the mid-run tone" % at_tone, "bold", 24, WHITE, c, anchor="rs")
    for k in (1, 2, 4, 6, 8, 10):
        layer.text((pt(k, 0)[0], gy1 + 10), "%d kHz" % k if k == hi else "%d" % k, "mono", 20, MIDLIGHT, b, anchor="ra" if k == hi else "la" if k == lo else "ma")
    layer.text((x0, gy1 + 44), "The tone falls from %.1f to %.1f kHz as the tank empties. Sabine's" % (P["bucket_pass_hz"] / 1000.0, P["bucket_pass_end_hz"] / 1000.0), "text", 22, MIDLIGHT, b)
    layer.text((x0, gy1 + 73), "estimate is far outside its tested range: expect about 10 dB.", "text", 22, MIDLIGHT, b)

    # labels on the picture, pinned to the parts they name
    cx, mid = QUIET["cut_x"], 0.5 * (QUIET["y_wall"] + QUIET["y_sheet"])
    core = 0.5 * (QUIET["y_core"] + QUIET["y_core_back"])
    notes = [
        # view, appears (s into the view), label at, part (cm from the wheel centre), title, second line
        (0, 0.6, (96, 850), (cx, QUIET["y_wall"] + 0.1, QUIET["z_window"]), "Exhaust window", "low in the back wall"),
        (0, 1.0, (96, 610), (cx, mid, -1.2), "%s in gap" % GAP, "%.1f in of it runs along the liner" % LN["liner_length"]),
        (0, 1.4, (96, 380), (cx, core, 3.4), "Schwarz P liner", "one cell deep"),
        (0, 1.8, (96, 150), (cx, mid, QUIET["z_out"] - 0.1), "Outlet slot", "%.1f in wide, at the top" % LN["outlet_width"]),
        (1, 2.1, (96, 200), (cx, QUIET["y_sheet"] - 0.05, 3.2), "Facesheet", "%.3f in thick, %d holes" % (LN["facesheet"], HOLES["endo_holes"] + HOLES["exo_holes"])),
        (1, 2.3, (96, 400), (cx, QUIET["y_sheet"] - 0.05, 3 * QUIET["cell"]), "Centre hole, %.3f in" % LN["endo_hole"], "corner holes are %.3f in" % LN["exo_hole"]),
        (1, 2.5, (96, 620), (cx, core, 1.5 * QUIET["cell"]), "Schwarz P core", "%.3f in cells, %.3f in walls" % (LN["unit_cell"], LN["tpms_wall"])),
        (1, 2.7, (96, 840), (cx, QUIET["y_back"] + 0.08, 0.1), "Solid back", "%.3f in, airtight" % LN["backplate"]),
    ]
    for view, appears, at, part, title, sub in notes:
        first, last = (q0, qc) if view == 0 else (qc, q1)
        callout(layer, ramp(frame, first + appears * tl.FPS, last, fade=7), at, on_screen(frame, part), title, sub)
    for i, line in enumerate(("Drawn: the air in each hole moving", "with the tone, slowed %s times." % fmt(round(tone / tl.WAVE_HZ, -2)))):
        layer.text((96, 968 + 30 * i), line, "text", 22, MIDLIGHT, ramp(frame, qc + 20, q1))


def overlay(frame):
    layer = Layer()
    f = frame
    caption(layer, f, tl.INTRO[0], tl.INTRO[1], "HACKALLAX", "AIR MOTOR", "A single-jet Pelton air turbine",
            "Six printed parts, one machined nozzle and|a flat belt to the organisers' generator.".replace("|", chr(10)), y=380)
    c1, c2 = tl.PRINT_CUTS
    caption(layer, f, tl.PRINT[0], c1, "01", "PRINTED", "Six parts, FDM printed", "Housing body and cover, rotor, liner and the two belt pulleys, in PETG.", plate=True)
    caption(layer, f, c1, c2, "01", "PRINTED", "The exhaust liner", "A Schwarz P lattice under a facesheet whose holes each open into a cell.", plate=True)
    caption(layer, f, c2, tl.PRINT[1], "01", "PRINTED", "Six parts, FDM printed", "Every part sits flat on a 256 mm bed and needs no support.", plate=True)
    caption(layer, f, tl.CNC_NOSE[0], tl.CNC_NOSE[1], "02", "MACHINED", "One nozzle, on a 3-axis mill", "Setup 1: mill the nose on %s in square bar." % BAR, plate=True)
    caption(layer, f, tl.CNC_BORE[0], tl.CNC_BORE[1], "02", "MACHINED", "One nozzle, on a 3-axis mill", "Setup 2: drill the bore from the inlet end, then tap 1/4-18 NPT.", plate=True)
    caption(layer, f, tl.CNC_NOTCH[0], tl.CNC_NOTCH[1], "02", "MACHINED", "One nozzle, on a 3-axis mill", "Setup 3: cut the notch that one housing bolt passes through.", plate=True)
    a0 = tl.ASSEMBLY[0]
    notes = {1: "Bearing A presses into the housing body.|One flat is cut on the shaft screw.".replace("|", chr(10)),
             2: "The nozzle presses into its slot with the air fitting in it.",
             3: "Shoulder screw from the back; rotor and|bearing B from the front, over its flat.".replace("|", chr(10)),
             4: "The cover seats on bearing B.",
             5: "The pulley slides on over the same flat:|it cannot slip. A hex nut holds the stack.".replace("|", chr(10)),
             6: "The liner goes on the back; four bolts clamp cover, body and liner.",
             7: "Big pulley on with the belt round it: a key|and two set screws. Guards are not shown.".replace("|", chr(10))}
    for number, title, s0, s1 in tl.STEPS:
        caption(layer, f, a0 + s0 * tl.FPS, a0 + s1 * tl.FPS, "03", "ASSEMBLED · STEP %d OF %d" % (number, len(tl.STEPS)), title, notes[number], plate=True)
    liner(layer, f)
    readout(layer, f)
    return layer.img


# ---------------------------------------------------------------------------------------------
_TO_LINEAR = np.where(np.arange(256) / 255.0 <= 0.04045, np.arange(256) / 255.0 / 12.92, ((np.arange(256) / 255.0 + 0.055) / 1.055) ** 2.4)


def rendered(frame):
    """A rendered frame as RGB; a frame rendered as sub-frames is their average in linear light."""
    single = os.path.join(FRAMES, "frame_%05d.png" % frame)
    if os.path.exists(single):
        return Image.open(single).convert("RGB")
    subs = [os.path.join(FRAMES, "frame_%05d_s%d.png" % (frame, k)) for k in range(64)]
    subs = [s for s in subs if os.path.exists(s)]
    if not subs:
        raise FileNotFoundError("frame %d has not been rendered" % frame)
    acc = np.zeros((H, W, 3))
    for s in subs:
        acc += _TO_LINEAR[np.asarray(Image.open(s).convert("RGB"))]
    lin = acc / len(subs)
    srgb = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.maximum(lin, 1e-9) ** (1 / 2.4) - 0.055)
    return Image.fromarray(np.clip(srgb * 255.0 + 0.5, 0, 255).astype(np.uint8))


CUTS = [(tl.PRINT[0], 6), (tl.PRINT_CUTS[0], 3), (tl.PRINT_CUTS[1], 3), (tl.CNC[0], 6), (tl.CNC_BORE[0], 3), (tl.CNC_NOTCH[0], 3),
        (tl.ASSEMBLY[0], 6), (tl.QUIET[0], 5), (tl.QUIET_CUT, 3), (tl.RUN[0], 5)]


def dip(frame):
    """How much of the picture shows: it dips to the ground colour across a cut and at both ends."""
    a = min(1.0, (frame + 1) / 10.0, (tl.END - frame) / 14.0)
    for cut, n in CUTS:
        if cut - n <= frame < cut:
            a = min(a, (cut - frame - 0.5) / n)
        elif cut <= frame < cut + n:
            a = min(a, (frame - cut + 0.5) / n)
    return max(0.0, a)


def finished(frame):
    img = rendered(frame)
    a = dip(frame)
    if a < 1.0:
        img = Image.blend(Image.new("RGB", (W, H), GROUND), img, a)
    out = Image.alpha_composite(img.convert("RGBA"), overlay(frame))
    if frame >= tl.END - 14:                               # the last frames fade out whole, captions too
        out = Image.blend(Image.new("RGBA", (W, H), GROUND + (255,)), out, min(1.0, (tl.END - frame) / 14.0))
    return out.convert("RGB")


def main():
    if "--still" in sys.argv:
        i = sys.argv.index("--still")
        finished(int(sys.argv[i + 1])).save(sys.argv[i + 2])
        return
    first, last, out = 0, tl.END, OUT
    if "--range" in sys.argv:                            # a piece of the video, for a quick look
        i = sys.argv.index("--range")
        first, last, out = int(sys.argv[i + 1]), int(sys.argv[i + 2]), sys.argv[i + 3]
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", str(tl.FPS), "-i", "-",
           "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
           "-metadata", "title=Hackallax air motor: made, assembled, running", out]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for frame in range(first, last):
        enc.stdin.write(finished(frame).tobytes())
        if frame % 150 == 0:
            print("frame", frame, flush=True)
    enc.stdin.close()
    if enc.wait() != 0:
        raise SystemExit("ffmpeg failed")
    print("wrote", out, "%.1f MB, %.1f s at %d fps" % (os.path.getsize(out) / 1e6, (last - first) / tl.FPS, tl.FPS))


if __name__ == "__main__":
    main()
