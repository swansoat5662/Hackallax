"""Give the bodies in a saved .ntop file their colours from the nTop palette.

    python tools/recolor.py ntop/Hackallax_Air_Motor.ntop

The Notebook API can show and hide a body but cannot colour it, so the colour is written
into the saved file's view state (see ntopfile.py). Run it with the notebook closed in
nTop (open a new notebook first), then reopen the file. A copy of the file as it was is
kept next to it as <name>.before_recolor.ntop until the recoloured file has been checked.

Palette: Field Blue 900 and 500, white, off-white and three greys. No black parts (the belt
is medium grey), and parts that touch never share a colour. Every other body in the file,
the hidden construction bodies, is given light grey, so nothing keeps a colour from outside
the palette even if it is switched on.
"""
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ntopfile as nf   # noqa: E402

PALETTE = {
    "field_blue_900": "#16489D", "field_blue_500": "#1D70FF", "white": "#FFFFFF",
    "off_white": "#F6F2EF", "light_gray": "#C8C4BF", "med_light_gray": "#9A9A9A",
    "medium_gray": "#6D6C6A",
}
# colour group -> palette colour, and the bodies that belong to it
GROUPS = {
    "Housing Body": ("light_gray", ["Housing Body"]),
    "Cover": ("off_white", ["Housing Cover"]),
    "Rotor": ("field_blue_500", ["Rotor"]),
    "Exhaust Liner": ("med_light_gray", ["Exhaust Liner", "Liner Solid", "Liner Core"]),
    "Nozzle": ("field_blue_900", ["Nozzle"]),
    "Shaft and Bearings": ("medium_gray", ["Bearing A", "Bearing B", "Bearings", "Shaft Screw", "Shaft Washer", "Shaft Lock Washer",
                                           "Shaft Nut", "Bearing Races", "Bearing Balls", "Bearing Shields",
                                           "Exploded Shaft Screw", "Exploded Bearing A", "Exploded Bearing B", "Exploded Shaft Front"]),
    "Fasteners": ("white", ["Fasteners", "Bolt Set", "Bolt", "Bolt Washers", "Bolt Nut"]),
    "Drive Pulley": ("field_blue_500", ["Drive Pulley"]),
    "Generator Pulley": ("field_blue_500", ["Generator Pulley"]),
    "Pulley Screw": ("white", ["Set Screw", "Set Screw Nut", "Second Set Screw", "Second Set Screw Nut"]),
    "Belt": ("medium_gray", ["Belt"]),
    "Air Fitting": ("white", ["Air Fitting", "Air Tube"]),
    "Generator": ("med_light_gray", ["Generator", "Generator Frame", "Generator Shaft"]),
}


def colour_map():
    out = {}
    for group, (colour, bodies) in GROUPS.items():
        for name in bodies + ["View " + group, "Section " + group]:
            out[name] = PALETTE[colour]
        if group != "Shaft and Bearings":             # its exploded bodies are listed above
            out["Exploded " + group] = PALETTE[colour]
    return out


def rgba(hex_colour):
    h = hex_colour.lstrip("#")
    return [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)] + [1.0]


def recolor(path):
    data = nf.read(path)
    (view_chunk, view), = nf.json_chunks(data, "view")
    names = {}
    for _, fn in nf.json_chunks(data, "fn"):
        for c in fn.get("code", []):
            names.setdefault(c["id"], c["name"])
    wanted, done, others = colour_map(), [], 0
    for entry in view:
        name = names.get(entry["id"])
        for a in entry["attributes"]:
            if a["name"] == "color":
                if name in wanted:
                    a["value"] = rgba(wanted[name])
                    done.append(name)
                else:                                   # a construction body: hidden, but still in the palette
                    a["value"] = rgba(PALETTE["light_gray"])
                    others += 1
    backup = path[:-5] + ".before_recolor.ntop"
    shutil.copyfile(path, backup)
    with open(path, "wb") as f:
        f.write(nf.replace_payload(data, view_chunk, view))
    # read it back: the container must still parse and hold the same chunks
    check = nf.read(path)
    assert [c["name"] for c in nf.scan(check)] == [c["name"] for c in nf.scan(data)]
    (_, view2), = nf.json_chunks(check, "view")
    assert len(view2) == len(view)
    missing = sorted(set(wanted) - set(done))
    print("recoloured %d bodies in %s, and %d construction bodies light grey" % (len(done), os.path.basename(path), others))
    if missing:
        print("not found in the file:", ", ".join(missing))
    shown = [m for m in missing if m.split()[0] in ("View", "Section", "Exploded")]
    if shown:
        raise SystemExit("bodies that are shown were not coloured: %s" % ", ".join(shown))
    return done


if __name__ == "__main__":
    recolor(sys.argv[1])
