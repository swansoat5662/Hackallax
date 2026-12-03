"""Check which way everything turns in the video's scene, shot by shot.

    .venv-usd/Scripts/python video/check_motion.py [scene.usda]

Reads the animation back from the USD scene that Omniverse renders, not from the code that
wrote it, and checks every shot:

  jet        the beads of the air jet travel from the nozzle toward the wheel
  wheel      where the jet meets the rim, the rim moves the way the jet does
  shaft      everything on the motor's shaft turns with the wheel, by the same angle a frame
  generator  everything on the generator's shaft turns the same way as the wheel (the belt
             is open, not crossed) and slower by the belt's ratio
  reads      a part with n like features round it (17 buckets, the 6 flats of a nut, the 6
             holes of the big pulley) looks the same after 1/n of a turn. If it turns more
             than half of that between two frames the eye can take it as turning backwards,
             as wagon wheels do on film. Every turning part must move less than MOST of that
             spacing a frame
  threads    a nut that turns as it goes on turns right-handed: clockwise seen from behind
  cutter     the end mill goes round the nozzle's nose clockwise seen from above (climb
             milling with a right-hand cutter)
  exhaust    the beads of the exhaust travel up and out, in the cutaway and in the run

Writes video/scene/motion_check.json and prints a table. Exit code 1 if a check fails.
"""
import json
import math
import os
import sys

import numpy as np
from pxr import Usd, UsdGeom

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
import timeline as tl     # noqa: E402

V = json.load(open(os.path.join(ROOT, "ntop", "build", "notebook_values.json")))["values"]
IN = 2.54
RATIO = V["Generator Pulley Pitch Radius"] / V["Drive Pulley Pitch Radius"]
MOST = 0.40               # of the spacing between like features, per frame
SHOTS = {"intro": tl.INTRO, "printing": tl.PRINT, "machining": tl.CNC, "assembly": tl.ASSEMBLY,
         "liner cutaway": (tl.QUIET[0], tl.QUIET_CUT), "liner alone": (tl.QUIET_CUT, tl.QUIET[1]), "run": tl.RUN}
# how many like features each turning part shows round its axis (1: none repeat, so any step reads true)
FEATURES = {"rotor": int(round(V["Bucket Count"])), "shaft_nut": 6, "shaft_screw": 6, "drive_pulley": 1, "shaft_washer": 1,
            "shaft_lock_washer": 1, "generator_pulley": int(round(V["Lightening Hole Count"])), "generator_shaft": 1,
            "set_screw": 1, "set_screw_nut": 1, "second_set_screw": 1, "second_set_screw_nut": 1,
            "nut_0": 6, "nut_1": 6, "nut_2": 6, "nut_3": 6}
ON_SHAFT = ("rotor", "drive_pulley", "shaft_screw", "shaft_washer", "shaft_lock_washer", "shaft_nut")
ON_GENERATOR = ("generator_pulley", "generator_shaft", "set_screw", "set_screw_nut", "second_set_screw", "second_set_screw_nut")
THREADED = ("shaft_nut", "nut_0", "nut_1", "nut_2", "nut_3")


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "scene", "hackallax_air_motor_video.usda")
    stage = Usd.Stage.Open(path)
    problems, report = [], {"scene": os.path.basename(path), "shots": {}}

    def op(prim, kind):
        for o in UsdGeom.Xformable(prim).GetOrderedXformOps():
            if o.GetOpName().endswith(kind):
                return o
        return None

    def angle(name, frame):
        o = op(stage.GetPrimAtPath("/World/Motor/" + name), "rotateY")
        return float(o.Get(frame) or 0.0)

    def place(name, frame):
        o = op(stage.GetPrimAtPath("/World/Motor/" + name), "translate")
        return np.array(o.Get(frame))

    def shown(name, frame):
        return UsdGeom.Imageable(stage.GetPrimAtPath("/World/Motor/" + name)).ComputeVisibility(frame) != "invisible"

    def world(name, point, frame):
        m = UsdGeom.Xformable(stage.GetPrimAtPath("/World/Motor/" + name)).ComputeLocalToWorldTransform(frame)
        return np.array(m.Transform(tuple(float(c) for c in point)))

    def beads(prim_path, frame):
        pts = UsdGeom.Points(stage.GetPrimAtPath(prim_path))
        return np.array(pts.GetPointsAttr().Get(frame)), np.array(pts.GetWidthsAttr().Get(frame))

    def drift(prim_path, frame, dt=0.25):
        """Median movement of the beads that are drawn and do not start again, per frame."""
        (a, wa), (b, wb) = beads(prim_path, frame), beads(prim_path, frame + dt)
        d = (b - a) / dt
        keep = (wa > 1e-4) & (wb > 1e-4) & (np.linalg.norm(b - a, axis=1) < 5.0)
        return np.median(d[keep], axis=0) if keep.sum() > 5 else None

    # ---- the jet, and where it meets the wheel ------------------------------------------------
    f_run = tl.RUN_START + 60
    jet = drift("/World/Air/Jet", f_run)
    jet_pts, _ = beads("/World/Air/Jet", f_run)
    hub = world("rotor", (0, 0, 0), f_run)
    meets = np.array([0.0, 0.0, np.median(jet_pts[:, 2]) - hub[2]])            # from the wheel's centre to the jet's line, cm
    report["jet"] = {"travels_cm_per_frame": [round(float(c), 3) for c in jet], "line_below_centre_cm": round(float(-meets[2]), 3),
                     "pitch_radius_cm": round(V["Pitch Radius"] * IN, 3)}
    if not (jet[0] < 0 and abs(jet[0]) > 5 * max(abs(jet[1]), abs(jet[2]))):
        problems.append("the jet's beads do not travel along -X from the nozzle")
    if abs(-meets[2] - V["Pitch Radius"] * IN) > 0.05:
        problems.append("the jet's line is not at the pitch radius under the wheel's centre")
    jet_dir = np.sign(jet[0])

    # ---- shot by shot ---------------------------------------------------------------------------
    turning_parts = [n for n in FEATURES if stage.GetPrimAtPath("/World/Motor/" + n)]
    missing = [n for n in FEATURES if n not in turning_parts]
    if missing:
        problems.append("not in the scene: " + ", ".join(missing))
    for shot, (first, last) in SHOTS.items():
        rows = {}
        for name in turning_parts:
            a = np.array([angle(name, f) for f in range(first, last)])
            vis = np.array([shown(name, f) for f in range(first, last)])
            step = np.diff(a)
            on = (np.abs(step) > 1e-6) & vis[:-1] & vis[1:]
            if not on.any():
                continue
            s = step[on]
            n = FEATURES[name]
            rows[name] = {"frames": int(on.sum()), "first": int(first + np.argmax(on)), "least_deg": round(float(s.min()), 3),
                          "most_deg": round(float(s.max()), 3), "features": n,
                          "most_of_spacing": round(float(np.abs(s).max()) / (360.0 / n), 3) if n > 1 else 0.0}
            if n > 1 and np.abs(s).max() > MOST * 360.0 / n:
                problems.append("%s, %s: turns %.1f deg a frame, %.2f of the %.1f deg between its %d like features: it can read as turning backwards"
                                % (shot, name, np.abs(s).max(), np.abs(s).max() / (360.0 / n), 360.0 / n, n))
            flying = np.abs(np.diff(np.array([place(name, f)[1] for f in range(first, last)]))) > 1e-6
            if name in THREADED and (on & flying).any():
                # a nut travelling along +Y goes on right-handed if it turns the positive way about +Y
                dy = np.diff(np.array([place(name, f)[1] for f in range(first, last)]))[on & flying]
                hand = np.sign(dy) * np.sign(step[on & flying])
                rows[name]["thread"] = "right-handed" if (hand > 0).all() else "left-handed"
                if not (hand > 0).all():
                    problems.append("%s, %s: turns the wrong way as it goes on (left-handed)" % (shot, name))
                on = on & ~flying
                if not on.any():
                    continue
            if name in ON_SHAFT or name in ON_GENERATOR:
                f = first + int(np.argmax(on))
                centre = world(name, (0, 0, 0), f)
                rim = (world(name, meets, f + 1) - centre) - (world(name, meets, f) - centre)       # movement of the point under its axis
                rows[name]["under_axis_moves"] = "-X, with the jet" if np.sign(rim[0]) == jet_dir else "+X, against the jet"
                if np.sign(rim[0]) != jet_dir:
                    problems.append("%s, %s: turns against the jet" % (shot, name))
        # everything on one shaft together, and the two shafts in the belt's ratio
        if "rotor" in rows and "under_axis_moves" in rows["rotor"]:
            ref = np.diff(np.array([angle("rotor", f) for f in range(first, last)]))
            for name in turning_parts:
                if name not in rows or "under_axis_moves" not in rows[name] or name == "rotor":
                    continue
                step = np.diff(np.array([angle(name, f) for f in range(first, last)]))
                flying = np.abs(np.diff(np.array([place(name, f)[1] for f in range(first, last)]))) > 1e-6
                want = ref / RATIO if name in ON_GENERATOR else ref
                err = float(np.abs(step - want)[~flying].max())
                rows[name]["off_the_wheel_deg"] = round(err, 4)
                if err > 1e-3:
                    problems.append("%s, %s: does not turn with the wheel (off by %.3f deg in a frame)" % (shot, name, err))
        report["shots"][shot] = rows

    # ---- the mill's cutter round the nose --------------------------------------------------------
    mill = stage.GetPrimAtPath("/World/Mill/EndMill")
    o = op(mill, "translate")
    span = range(tl.CNC_NOSE[0] + 24, tl.CNC_NOSE[1] - 28)
    p = np.array([o.Get(f) for f in span])[:, :2]
    c = 0.5 * (p.min(0) + p.max(0))
    a, b = p[:-1] - c, p[1:] - c
    turn = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
    report["cutter"] = "clockwise seen from above" if (turn < 0).all() else "anticlockwise seen from above" if (turn > 0).all() else "mixed"
    if not (turn < 0).all():
        problems.append("the end mill goes round the nose %s: conventional milling, not climb" % report["cutter"])

    # ---- the exhaust ------------------------------------------------------------------------------
    for prim_path, frame, label in (("/World/Air/Way", tl.QUIET[0] + 60, "exhaust in the cutaway"), ("/World/Air/Exhaust", f_run, "exhaust in the run")):
        d = drift(prim_path, frame)
        report[label] = [round(float(x), 3) for x in d]
        if not d[2] > 0:
            problems.append("%s: its beads do not travel upward and out" % label)

    report["belt"] = "one plain band, drawn still: nothing on a flat belt shows which way it runs. Both pulleys turn the same way, as an open belt makes them."
    report["ratio"] = round(RATIO, 4)
    report["most_of_spacing_allowed"] = MOST
    report["ok"], report["problems"] = not problems, problems
    with open(os.path.join(os.path.dirname(path), "motion_check.json"), "w") as f:
        json.dump(report, f, indent=1)

    print("jet: %.2f cm a frame along X, %.2f cm under the wheel's centre (pitch radius %.2f cm)" % (jet[0], -meets[2], V["Pitch Radius"] * IN))
    for shot, rows in report["shots"].items():
        if not rows:
            print("%-14s nothing turns" % shot)
        for name, r in rows.items():
            print("%-14s %-22s %4d frames  %7.2f to %7.2f deg a frame  %s%s%s" % (
                shot, name, r["frames"], r["least_deg"], r["most_deg"],
                ("%.2f of the spacing of its %d features  " % (r["most_of_spacing"], r["features"])) if r["features"] > 1 else "",
                r.get("under_axis_moves", ""), ("  goes on " + r["thread"]) if "thread" in r else ""))
    print("cutter:", report["cutter"])
    print("exhaust:", report["exhaust in the cutaway"], report["exhaust in the run"])
    print("ALL TURN THE RIGHT WAY" if not problems else "PROBLEMS:\n  " + "\n  ".join(problems))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
