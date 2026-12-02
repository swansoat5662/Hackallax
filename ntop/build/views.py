# View helpers for the open air motor notebook. Run inside nTop after the build.
import os, time
ROOT = "C:/Users/andrewswanson/Desktop/Hackallax"
exec(compile(open(ROOT + "/ntop/build/units.py", encoding="utf-8").read(), "units.py", "exec"))   # read(), app_scale()
GROUPS = ["Housing Body", "Cover", "Rotor", "Exhaust Liner", "Nozzle", "Shaft and Bearings", "Fasteners",
          "Drive Pulley", "Generator Pulley", "Pulley Screw", "Belt", "Air Fitting", "Generator"]
MOTOR = GROUPS[:8] + ["Air Fitting"]          # the motor itself: everything but the belt and the generator's side of it
# the exploded view splits the shaft parts up, in the order of assembly
EXPLODED = ["Exhaust Liner", "Shaft Screw", "Housing Body", "Nozzle", "Air Fitting", "Bearing A", "Rotor", "Bearing B", "Cover",
            "Drive Pulley", "Shaft Front", "Fasteners", "Belt", "Generator Pulley", "Pulley Screw", "Generator"]


def show_set(prefix, only=None, hide=()):
    """Show one set of the visualization bodies ('View', 'Section' or 'Exploded') and
    hide the other two. `only` limits it to some groups, `hide` leaves some out."""
    for p in ("View", "Section", "Exploded"):
        for g in (EXPLODED if p == "Exploded" else GROUPS):
            on = (prefix is not None and p == prefix) and (only is None or g in only) and g not in hide
            if notebook.get_block_visibility("%s %s" % (p, g)) != on:
                notebook.set_block_visibility("%s %s" % (p, g), on)


def shot(name, direction, target, width, size=(1600, 1200), up=(0, 0, 1), mode=None):
    """Orthographic picture looking along -direction at target (inches); returns seconds taken."""
    t = time.time()
    k = app_scale()                  # the camera takes the session's own length unit
    eye = [(target[i] + 40.0 * direction[i]) * k for i in range(3)]
    view.set_camera(eye=eye, target=[c * k for c in target], up=list(up), view_width=width * k, projection="orthographic")
    path = os.path.join(ROOT, "docs", "img", name + ".png")
    view.screenshot(path, width=size[0], height=size[1], transparent_background=True, render_mode=mode)
    return round(time.time() - t, 1)
