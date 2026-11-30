# View helpers for the open air motor notebook. Run inside nTop after the build.
import os, time
ROOT = "C:/Users/andrewswanson/Desktop/Hackallax"
GROUPS = ["Housing Body", "Cover", "Rotor", "Exhaust Liner", "Nozzle", "Shaft and Bearings", "Fasteners"]


def show_set(prefix, only=None, hide=()):
    """Show one set of the visualization bodies ('View', 'Section' or 'Exploded') and
    hide the other two. `only` limits it to some groups, `hide` leaves some out."""
    for p in ("View", "Section", "Exploded"):
        for g in GROUPS:
            on = (prefix is not None and p == prefix) and (only is None or g in only) and g not in hide
            if notebook.get_block_visibility("%s %s" % (p, g)) != on:
                notebook.set_block_visibility("%s %s" % (p, g), on)


def shot(name, direction, target, width, size=(1600, 1200), up=(0, 0, 1), mode=None):
    """Orthographic picture looking along -direction at target; returns seconds taken."""
    t = time.time()
    eye = [target[i] + 40.0 * direction[i] for i in range(3)]
    view.set_camera(eye=eye, target=list(target), up=list(up), view_width=width, projection="orthographic")
    path = os.path.join(ROOT, "docs", "img", name + ".png")
    view.screenshot(path, width=size[0], height=size[1], transparent_background=True, render_mode=mode)
    return round(time.time() - t, 1)
