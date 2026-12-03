"""Build the Hackallax air motor notebook from ntop/build/design.json.

Runs inside nTop's Python console, after nb.py:

    python tools/ntc.py -f ntop/build/nb.py -f ntop/build/build.py -t 3000
    python tools/ntc.py -f ntop/build/nb.py -l "BUILD_DETAIL=False; BUILD_OUT=r'C:/temp/simple.ntop'" -f ntop/build/build.py -t 900

BUILD_DETAIL=False builds the simple working assembly (plain rods and rings for hardware,
a solid liner). The default adds threads, bearing balls and races, crush ribs, the hex
socket and the Schwarz P liner with its aligned perforations. BUILD_OUT is where the
notebook is saved. Both are read once and forgotten, so a later run starts from the
defaults again.

Coordinates: the shaft is the Y axis, Z is up. The jet runs in -X along the bottom of
the rotor (z = -Pitch Radius), so the nozzle enters from the +X side and the rotor turns
about +Y. The housing is round. Its body is on the -Y side (the back) and carries the
skids; the cover and the output are on the +Y side (the front). The exhaust liner is a
round panel bolted to the back of the body by the same four bolts. The output is a small
flanged pulley on the front of the shaft; a flat belt runs from it to a larger, crowned
pulley on the generator, which stands beside the motor on the -X side, away from the air inlet.
The shaft screw has one flat on its shoulder (it is on the +Z side as the model stands); a land
in the bore of the rotor and of the drive pulley sits on it, so neither can turn on the shaft.
"""
import json
import math
import os

ROOT = "C:/Users/andrewswanson/Desktop/Hackallax"
OUT = globals().pop("BUILD_OUT", ROOT + "/ntop/Hackallax_Air_Motor.ntop")
DETAIL = globals().pop("BUILD_DETAIL", True)
with open(ROOT + "/ntop/build/design.json") as _f:
    DOC = json.load(_f)
exec(compile(open(ROOT + "/ntop/build/units.py", encoding="utf-8").read(), "units.py", "exec"))   # read(), app_scale()
N, LN, PERF = DOC["notebook"], DOC["liner"], DOC["performance"]

CYL, BOXC, SPH = "cylinder<point,point,real>", "box_from_corners<point,point>", "sphere<point,real>"
CONE, TORUS = "cone<point,point,real,real>", "torus<point,vector,real,real>"
UNI = "boolean_union<blend_enum,real_field,list<implicit>>[5.44.0]"
SUB = "boolean_subtract<blend_enum,real_field,implicit,list<implicit>>[5.44.0]"
INT = "boolean_intersect<blend_enum,real_field,list<implicit>>[5.44.0]"
POLAR, ARRAY = "polar_array_implicit<implicit,real,integer,axis>", "array_implicit<implicit,vector,vector>[1.1.0]"
PLANE, AXIS, MOVE = "plane_from_normal<point,vector>[1.1.0]", "axis<point,vector>", "translate<spatial3d,vector>"
CLAMP = "clamp<real_field,real_field,real_field>"
VALID = "core.validate<bool,text,message_type_enum>"
GE, LE, AND = "greater_than_or_equal_to<real,real>", "less_than_or_equal_to<real,real>", "and<bool,bool>"


def L(v):
    return Q(float(v), "in")


def ycyl(x, z, y1, y2, r):
    """Cylinder along Y through (x, z), from y1 to y2."""
    return F(CYL, pt(x, y1, z), pt(x, y2, z), r)


def xcyl(x1, x2, r, z):
    """Cylinder along X in the rotor mid-plane (y = 0) at height z."""
    return F(CYL, pt(x1, Z0, z), pt(x2, Z0, z), r)


def box(x1, y1, z1, x2, y2, z2):
    return F(BOXC, pt(x1, y1, z1), pt(x2, y2, z2))


def uni(*bodies, blend=None):
    return F(UNI, None, blend, LIST(*bodies))


def subt(primary, *tools, blend=None):
    return F(SUB, None, blend, primary, LIST(*tools))


def inter(*bodies):
    return F(INT, None, None, LIST(*bodies))


def ge(a, b): return F(GE, a, b)
def le(a, b): return F(LE, a, b)


def all_of(conditions):
    e = conditions[0]
    for c in conditions[1:]:
        e = F(AND, e, c)
    return e


BIG = L(20.0)          # longer than the whole motor: for through cuts
NBIG = L(-20.0)
EPS = L(0.01)          # overlap so cut tools never end flush with a face

# =========================================================================================
first_section = start(ROOT + "/ntop/build/progress.log")

# The Validate blocks need a message type, and the console cannot set an enum, so one
# enum variable comes in through a one-line recipe. The recipe also names the notebook.
_recipe = {
    "body": [{"contents": {"type": "message_type_enum", "value": {"enum": 1}}, "id": "inst1",
              "metadata": {"description": "Severity shown by the Check blocks: Error."},
              "name": "Check Message Type", "type": "message_type_enum", "variable": True}],
    "description": "Single-jet Pelton air motor for the Hackallax 30 second test: a round printed housing "
                   "on two skids, cover, rotor and exhaust liner, one machined nozzle, a flat belt to the "
                   "organisers' generator on two printed pulleys, and off the shelf hardware. "
                   "Implicit model in inches; every design value is in section 00 Params and section "
                   "09 checks that the parts still fit together.",
    "displayname": "Hackallax Air Motor", "inputs": [], "namespaces": [],
    "name": "hackallax_air_motor", "version": [1, 0, 0],
}
_rp = ROOT + "/ntop/build/enum_seed.json"
with open(_rp, "w") as _f:
    json.dump(_recipe, _f)
nb.import_recipe(_rp)
TYPES["Check Message Type"] = "message_type_enum"

with nb.paused_updates():
    # ------------------------------------------------------------------------------------
    section("00 Params",
            "00 PARAMS. Every design value lives here. The numbers left downstream are thread-form "
            "constants, small overlaps that keep cuts clean, shape details of purchased parts that nothing "
            "else depends on (bearing shields, washer bores), and the limits section 09 tests against, "
            "each stated in its check message. Units are inches and degrees. Each comment gives the default and the valid "
            "range. Rotor and nozzle sizes come from the Dakota optimisation (dakota/), purchased parts are "
            "standard inch hardware, and section 09 checks any new combination still goes together.")
    P = [
        # --- rotor (printed, PETG) ---
        ("Pitch Radius", N["pitch_radius"], "in", "Rotor radius at the jet centreline. Larger turns slower for the same bucket speed but adds windage and inertia. From the optimisation.", "1.25 to 3.60"),
        ("Bucket Count", int(N["bucket_count"]), "", "Number of buckets. Too few and jet slips between buckets, too many and the lips cut the jet more often. From the optimisation.", "12 to 36"),
        ("Bucket Width", N["bucket_width"], "in", "Width across both cups, lip to lip (%.1f jet diameters with a full tank). Each cup is half of this and has to bridge when printed." % (N["bucket_width"] / PERF["jet_dia_in"]), "0.30 to 0.80"),
        ("Bucket Exit Angle", N["exit_angle"], "deg", "Angle the air leaves the cup at, from straight back. Smaller turns the jet further; it is also the overhang the upper cup lip prints at, so keep 20 or more and print at 0.1 mm layers or finer.", "20 to 35"),
        ("Cup Depth Ratio", N["cup_depth_ratio"], "", "Cup semi-axis along the jet over the semi-axis across it. Deeper cups turn the air more gently.", "1.0 to 1.5"),
        ("Cup Length Ratio", N["cup_length_ratio"], "", "Cup semi-axis along the radius over the semi-axis across it. Longer cups keep the jet in the cup as the bucket swings through.", "1.0 to 2.0"),
        ("Splitter Thickness", N["splitter_land"], "in", "Flat left between the two cups of a bucket at its face, where they come closest (1 mm). With none the ridge between the cups is a knife edge there, which prints as one thin line or not at all. Wider is sturdier, but the strip of jet that meets it is turned less well: 0.04 in costs about 4% of the power.", "0.02 to 0.06"),
        ("Bucket Lip Thickness", N["lip_thickness"], "in", "Wall at the cup lips and at the top and bottom faces of the rotor.", "0.030 to 0.060"),
        ("Bucket Back Wall", N["bucket_back"], "in", "Wall behind the deepest point of the cup.", "0.040 to 0.120"),
        ("Rim Thickness", N["rim_thickness"], "in", "Full-width ring under the buckets that carries their pull into the web. It must be thick enough that the cups do not break through into the dish (section 09 checks this).", "0.15 to 0.30"),
        ("Web Thickness", N["web_thickness"], "in", "Thickness of the web between hub and rim. It sits on the flat (print bed) face, so the pull of the rim and the buckets acts off its middle and rolls the rim over as the wheel spins: the bucket tips move toward the back wall. Section 09 keeps it at %.2f of the rotor width or more, which holds that to half the side clearance at the free-run speed (model/rotor_fe.py). Thinner is lighter and spins up faster." % N["web_min_ratio"], "0.15 to 0.60"),
        ("Hub Radius", N["hub_radius"], "in", "Radius of the full-width hub around the shaft.", "0.35 to 0.60"),
        ("Hub Boss Radius", N["hub_boss_radius"], "in", "Radius of the boss that bears on the inner race of bearing B, and of the neck of the drive pulley that bears on its other side. Must stay inside the inner ring (0.52 in diameter).", "0.22 to 0.26"),
        ("Hub Boss Height", N["hub_boss_height"], "in", "Height of the boss on the cover side of the rotor hub. It sets how far bearing B stands off the rotor.", "0.02 to 0.10"),
        ("Root Fillet Radius", 0.04, "in", "Blend where the buckets and the dish meet the disc.", "0 to 0.08"),
        ("Relief Depth", 0.04, "in", "Depth of the ring cut in the flat face so the rotor touches only the inner race of bearing A. It is on the print bed face and prints as a short bridge, so it is deep enough to stay clear if that sags.", "0.03 to 0.06"),
        ("Relief Inner Radius", 0.27, "in", "Inner radius of that relief ring (just outside the bearing inner ring).", "0.26 to 0.30"),
        ("Relief Outer Radius", 0.47, "in", "Outer radius of that relief ring (outside the bearing outer ring).", "0.45 to 0.55"),
        # --- shaft: a shoulder screw with one flat, two washers and a hex nut (purchased) ---
        ("Shaft Diameter", 0.375, "in", "Nominal shoulder diameter of the shoulder screw that is the shaft (3/8 in; the ground shoulder measures 0.371 to 0.373).", "0.375"),
        ("Shoulder Length", N["shoulder_length"], "in", "Shoulder length of the screw: the shortest standard length (they step by 1/4 in) that carries both bearings, the rotor and the drive pulley. The neck of the pulley makes up the difference.", "1.25 to 3.00"),
        ("Screw Head Diameter", 0.5625, "in", "Head diameter of a 3/8 shoulder screw.", "0.5625"),
        ("Screw Head Height", 0.25, "in", "Head height of a 3/8 shoulder screw.", "0.25"),
        ("Hex Socket Size", 0.1875, "in", "Hex key size of the screw head (3/16 in).", "0.1875"),
        ("Hex Socket Depth", 0.14, "in", "Depth of the hex socket.", "0.12 to 0.16"),
        ("Shaft Thread Diameter", 0.3125, "in", "Thread on the end of the shoulder screw (5/16-18 UNC).", "0.3125"),
        ("Shaft Threads per Inch", 18.0, "", "Threads per inch of the shaft thread.", "18"),
        ("Shaft Thread Length", 0.50, "in", "Thread length of a 3/8 shoulder screw.", "0.50"),
        ("Shaft Washer Diameter", 0.6875, "in", "Outside diameter of the 5/16 SAE flat washer on the front face of the drive pulley (11/16 in). It spreads the clamp over the printed face.", "0.56 to 0.75"),
        ("Shaft Washer Thickness", 0.065, "in", "Thickness of that washer.", "0.05 to 0.08"),
        ("Shaft Lock Washer Diameter", 0.583, "in", "Outside diameter of the 5/16 split lock washer between the flat washer and the hex nut. Its spring takes up a little of what the printed hub gives as it relaxes; the nut still has to be checked and tightened again.", "0.55 to 0.60"),
        ("Shaft Lock Washer Thickness", 0.078, "in", "Thickness of the split lock washer.", "0.07 to 0.09"),
        ("Shaft Nut Width", 0.5, "in", "Width across flats of the standard 5/16-18 hex nut that clamps the stack: bearing, rotor, bearing and drive pulley. A 1/2 in wrench fits it.", "0.5"),
        ("Shaft Nut Height", 0.2656, "in", "Height of that hex nut (17/64 in).", "0.2656"),
        ("Shaft Flat Depth", N["shaft_flat_depth"], "in", "Depth of the one flat filed or milled on the shoulder of the shaft screw (3/64 in): the screw then measures 0.325 in across it. The rotor and the drive pulley each have a land in their bore that sits on this flat, so neither can turn on the shaft whatever the nut's clamp does.", "0.031 to 0.062"),
        ("Shaft Flat Length", N["shaft_flat_length"], "in", "Length of that flat, measured from the thread end of the shoulder. It runs under the drive pulley and bearing B to the front of the rotor's hub, and stops short of bearing A (section 09 checks both).", "2.05 to 2.40"),
        ("Rotor Land Length", N["rotor_land_length"], "in", "Length of the land in the rotor's bore, from the dish-side face of the hub. It is kept to the front of the hub because the spin stress at the bore is under half its peak there; the peak is at the print-bed face (model/rotor_fe.py checks it).", "0.15 to 0.30"),
        ("Pulley Land Setback", N["land_setback"], "in", "The land in the drive pulley's bore stops this far short of the pulley's front face, clear of the end of the shoulder, where a filed flat runs out.", "0.15 to 0.30"),
        ("Flat Clearance", N["flat_clearance"], "in", "Gap between the shaft's flat and the two lands that sit on it.", "0.002 to 0.008"),
        # --- bearings (purchased, R6-2Z) ---
        ("Bearing Outer Diameter", 0.875, "in", "Outside diameter of the R6-2Z bearing.", "0.875"),
        ("Bearing Width", 0.28125, "in", "Width of the R6-2Z bearing (9/32 in).", "0.28125"),
        ("Bearing Inner Ring Diameter", 0.52, "in", "Outside diameter of the inner ring.", "0.50 to 0.53"),
        ("Bearing Outer Ring Bore", 0.737, "in", "Inside diameter of the outer ring.", "0.72 to 0.75"),
        ("Bearing Ball Diameter", 0.15625, "in", "Ball diameter (5/32 in).", "0.15625"),
        ("Bearing Ball Count", 7, "", "Number of balls.", "7"),
        # --- fits between parts ---
        ("Shaft Bore Clearance", N["bore_clearance"], "in", "The bores of the rotor and the drive pulley are modelled this much over 3/8 in, on diameter. Printed holes come out a few thousandths small and the shoulder measures 0.371 to 0.373 in, so they slide on. They are not reamed or drilled: that would cut the lands away.", "0.004 to 0.010"),
        ("Bearing Seat Clearance", 0.012, "in", "Printed bearing seat over the bearing, on diameter. Large enough that a seat printed 0.004 in small still clears the bearing between ribs.", "0.010 to 0.016"),
        ("Crush Rib Interference", 0.010, "in", "How far the crush ribs stand inside the bearing diameter, on diameter. Large enough that a seat printed 0.004 in large still grips. The ribs yield as the bearing is pressed in. The nozzle slot has the same ribs.", "0.008 to 0.014"),
        ("Crush Rib Radius", 0.03, "in", "Radius of each crush rib.", "0.02 to 0.04"),
        ("Crush Rib Count", 6, "", "Crush ribs in each bearing seat.", "3 to 8"),
        ("Slot Rib Inset", 0.11, "in", "How far the crush ribs of the nozzle slot stand in from each end of the slot's straight walls.", "0.08 to 0.20"),
        ("Print Clearance", 0.008, "in", "Gap left on each side between mating printed faces (0.2 mm).", "0.006 to 0.012"),
        ("Bearing End Float", 0.020, "in", "Axial gap between bearing B and the lip in front of it, so the two printed halves cannot squeeze the bearings together even if the lip, a short overhang, droops.", "0.015 to 0.030"),
        ("Clamp Gap", N["clamp_gap"], "in", "How far the shoulder stops short of the front face of the drive pulley, so the hex nut clamps the stack and not the shoulder. The screw's length tolerance, two bearings, two printed parts and their squeeze under the nut can take 0.03 in of it.", "0.04 to 0.08"),
        # --- housing (printed) ---
        ("Tip Clearance", N["tip_clearance"], "in", "Radial gap between bucket tips and the chamber wall. Small keeps windage down.", "0.06 to 0.15"),
        ("Nozzle Clamp Gap", N["nozzle_clamp_gap"], "in", "How far the front face of the nozzle bar sits below the front face of the body. The cover closes on the body, then holds the bar down on the slot floor. The chamber is as wide as the bar plus twice this, which also sets the gap beside the rotor (Side Clearance in section 02).", "0.004 to 0.012"),
        ("Wall Thickness", N["wall"], "in", "Printed ring around the chamber. It is sized for a bucket that breaks off at running speed, not for a burst rotor: see the report. Thicker moves the liner core toward the bolt holes (section 09 checks this).", "0.12 to 0.22"),
        ("End Wall Thickness", N["end_wall"], "in", "Flat end walls of the body and the cover (2 mm). Each is also the lip behind a bearing outer ring.", "0.064 to 0.15"),
        ("Bearing Boss Wall", 0.12, "in", "Printed wall around each bearing seat.", "0.10 to 0.20"),
        ("Stiffening Rib Thickness", 0.08, "in", "Thickness of the ribs that stiffen the two end walls: the radial ribs inside the body, and the spokes and rings on the front of the cover. Without them a 10 lbf push on the shaft would bend the 2 mm end walls far enough for the rotor to rub.", "0.064 to 0.12"),
        ("Stiffening Rib Count", 8, "", "Radial ribs on each end wall. On the cover they are the spokes of the dome pattern: a hub, spokes, a middle ring and an outer ring, like a segmented skylight.", "6 to 12"),
        ("Cover Middle Ring Ratio", 0.55, "", "Radius of the middle ring of the cover's ribbing, as a share of the outer ring's radius.", "0.40 to 0.70"),
        ("Cover Rim Rib Height", 0.10, "in", "Height of the cover's ribbing at its outer ring. The ribbing is as tall as the bearing boss at the middle and falls away on a sphere to this height at the outer ring.", "0.06 to 0.20"),
        ("Shaft Opening Diameter", 0.76, "in", "Hole through each lip, for the screw head at the back and the neck of the drive pulley at the front. Smaller than the bearing.", "0.72 to 0.80"),
        ("Nozzle Boss Wall", 0.14, "in", "Printed wall around the nozzle slot. The bar presses in against ribs on the upper and lower walls, which bend across the print's layers, so they are thicker than the other walls.", "0.10 to 0.18"),
        ("Ground Clearance", 0.50, "in", "Gap between the round housing and the ground. It lifts the air fitting clear of the floor and leaves room for the thick skid under the nozzle boss.", "0.47 to 0.70"),
        ("Skid Offset", 1.90, "in", "Distance from the shaft, along X, of the line each skid is set out from: its leg stands on this line, and its slot and its edges are measured from it. Wider is harder to tip; too wide and the leg runs into a bolt lobe.", "1.2 to 2.6"),
        ("Skid Width", 1.30, "in", "Width of each skid. Wide enough for a hold-down slot beside the web.", "0.9 to 1.5"),
        ("Skid Nozzle Side Reach", 0.35, "in", "How far each skid reaches from the middle of its web toward the air inlet's side (+X). The rest of its width is on the generator's side. On the skid under the nozzle this edge stops short of the nozzle boss.", "0.25 to 0.45"),
        ("Skid Thickness", 0.375, "in", "Thickness of each skid, and of the rear foot under the liner (3/8 in). The belt's pull tries to tip the motor toward the generator, and the far skid's hold-down screw lifts on this plate with 15 to 25 lbf; it is this thick so that a C-clamp can be closed hard on the end of a skid.", "0.25 to 0.45"),
        ("Skid Web Thickness", 0.375, "in", "Thickness of the leg that joins each skid to the housing (3/8 in, the same as the skid; it was 0.16 in). In front of the cover it runs on as a gusset to the skid's front end, beside the hold-down slot. All of the extra thickness is on the side away from the slot, so the slot and the washer of its screw are where they were.", "0.25 to 0.43"),
        ("Skid Web Slot Side", 0.08, "in", "Distance from the line each skid is set out from (Skid Offset) to the face of its leg on the slot's side. The washer of the hold-down screw comes right up to this face, so it does not move when the leg is made thicker: the rest of Skid Web Thickness is on the other side, toward the air inlet.", "0.06 to 0.10"),
        ("Skid Front Extension", 0.50, "in", "How far each skid's gusset reaches forward of the cover. The hold-down slot is beside it, in the middle of this length: the belt pulls the motor toward the generator, so it has to be held down.", "0.4 to 1.0"),
        ("Clamp Pad Length", 1.00, "in", "Flat end of each skid in front of the gusset and the slot: a pad 1 in long and as wide as the skid for a C-clamp, for a bench that cannot be drilled.", "0.75 to 1.50"),
        ("Foot Hole Diameter", 0.281, "in", "Width of the slot in the front of each skid, for a 1/4 in hex head hold-down screw.", "0.20 to 0.344"),
        ("Foot Slot Travel", 0.25, "in", "The hold-down slots are this much longer than they are wide, along X: with the screws started, the motor slides this far to take up the belt before they are tightened.", "0.10 to 0.40"),
        ("Foot Slot Offset", 0.52, "in", "Distance of the middle of each slot from the middle of its web, toward the generator's side. It leaves room for a washer beside the gusset.", "0.45 to 0.65"),
        ("Printer Bed Size", 10.0, "in", "Shortest side of the printer bed every printed part must fit: 256 mm (10.08 in) on a Bambu Lab X1, P1 or A1.", "7.0 to 14.0"),
        # --- housing bolts (purchased, 1/4-20) ---
        ("Bolt Diameter", 0.25, "in", "Housing bolts: 1/4-20 UNC hex head cap screws. The same 7/16 in wrench fits their heads, their nuts and the generator pulley's screw.", "0.25"),
        ("Bolt Threads per Inch", 20.0, "", "Threads per inch of the housing bolts.", "20"),
        ("Bolt Length", N["bolt_length"], "in", "Length under the head: the shortest standard length that reaches through cover, body, liner and nut (section 09 checks it).", "2.00 to 3.50"),
        ("Bolt Thread Length", 0.75, "in", "Threaded length of the bolt.", "0.75 to 1.00"),
        ("Bolt Head Width", 0.4375, "in", "Width across flats of bolt head and nut (7/16 in).", "0.4375"),
        ("Bolt Head Height", 0.163, "in", "Height of the bolt head.", "0.163"),
        ("Nut Height", 0.3125, "in", "Height of the 1/4-20 nylon-insert lock nut (5/16 in). Lock nuts, because printed joints relax and the motor vibrates.", "0.219 to 0.328"),
        ("Washer Outer Diameter", 0.625, "in", "Outside diameter of the 1/4 SAE flat washer. Must not be larger than the bolt lobes.", "0.625"),
        ("Washer Thickness", 0.065, "in", "Thickness of the flat washer.", "0.05 to 0.08"),
        ("Bolt Hole Diameter", 0.281, "in", "Clearance hole for the housing bolts (9/32 in). The slack lets the bearings line the cover up before the bolts are tightened.", "0.266 to 0.297"),
        ("Bolt Boss Radius", 0.32, "in", "Radius of the round lobes the bolts pass through on the body, the cover and the liner. Just over the washer radius.", "0.32 to 0.45"),
        # --- nozzle (machined, 6061 from square bar) ---
        ("Throat Diameter", N["throat_dia"], "in", "Nozzle throat: sets the air flow. A standard drill size. From the optimisation.", "0.080 to 0.200"),
        ("Exit Diameter", N["exit_dia"], "in", "Nozzle exit: sets how far the jet expands inside the nozzle. A standard drill size. From the optimisation.", "throat to 1.75 x throat"),
        ("Divergence Half Angle", 7.0, "deg", "Half angle of the diverging cone (a 7 degree per side tapered end mill).", "5 to 10"),
        ("Throat Land", 0.03, "in", "Straight length at the throat.", "0.02 to 0.06"),
        ("Feed Bore Diameter", N["feed_bore"], "in", "Bore from the inlet plenum to the throat: the next drill size at or above 1.6 throats, so the air is still slow when it reaches the throat.", "1.5 to 2.0 x throat"),
        ("Drill Point Half Angle", 59.0, "deg", "Half angle of the converging cones, left by a 118 degree drill point.", "59"),
        ("Nozzle Bar Size", N["nozzle_bar"], "in", "Square bar the nozzle is cut from: the smallest standard size that leaves 0.06 in or more beside the rotor, because the chamber is made as wide as the bar so the cover can hold it down. A wrench of this size holds the bar while the air fitting is tightened.", "0.75 to 1.00"),
        ("Nozzle Block Length", 1.30, "in", "Length of the full-size block: the inlet thread, then 0.6 in of solid bar for the key notch.", "1.25 to 1.60"),
        ("Snout Size", N["snout_size"], "in", "Width and height of the reduced nose that reaches in to the bucket tips. Leaves 0.07 in or more of wall around the feed bore.", "0.375 to 0.5625"),
        ("Snout Length", N["snout_length"], "in", "Length of the nose. Long enough that the shoulder behind it seats on housing wall outside the chamber, and that the four bolts, which follow the nozzle, clear the chamber and the liner's core (section 09 checks both).", "0.35 to 0.70"),
        ("Snout Clearance", N["snout_clearance"], "in", "Gap between the nose and the bucket tip circle. The rim grows about 0.03 in if the wheel runs away with the belt off (model/rotor_fe.py), so this is more than that.", "0.04 to 0.08"),
        ("Tap Drill Diameter", 0.4375, "in", "Tap drill for the 1/4-18 NPT inlet (7/16 in).", "0.4375"),
        ("Plenum Depth", 0.70, "in", "Depth of the tap drill hole from the inlet face. Deep enough for a standard 1/4-18 pipe tap to reach gauge depth.", "0.68 to 0.80"),
        ("Inlet Pitch Diameter", 0.49163, "in", "Pitch diameter of the 1/4-18 NPT thread at the inlet face (E1).", "0.49163"),
        ("Inlet Threads per Inch", 18.0, "", "Threads per inch of 1/4 NPT.", "18"),
        ("Inlet Thread Length", 0.40, "in", "Effective thread length of 1/4 NPT.", "0.40"),
        ("Inlet Taper", 0.03125, "", "NPT taper on radius: 1 in 32 (3/4 in per foot on diameter).", "0.03125"),
        # --- air inlet: a push-to-connect fitting for the organisers' 1/4 in tubing (purchased) ---
        ("Tube Outside Diameter", 0.25, "in", "Outside diameter of the air tubing the organisers' manifold feeds the engine through.", "0.25"),
        ("Tube Bore Diameter", 0.17, "in", "Bore of that tubing (0.170 in for nylon and polyethylene). It is the narrowest part of the air's path after the nozzle throat, so keep the tube short.", "0.16 to 0.18"),
        ("Fitting Hex Width", 0.5625, "in", "Width across flats of the push-to-connect fitting's hex (9/16 in).", "0.5 to 0.625"),
        ("Fitting Hex Length", 0.22, "in", "Length of that hex.", "0.18 to 0.30"),
        ("Fitting Body Diameter", 0.47, "in", "Diameter of the fitting's body, which holds the collet that grips the tube.", "0.42 to 0.52"),
        ("Fitting Body Length", 0.50, "in", "Length of the fitting's body beyond the hex.", "0.40 to 0.60"),
        ("Fitting Collar Diameter", 0.38, "in", "Diameter of the release collar at the mouth of the fitting.", "0.34 to 0.42"),
        ("Fitting Collar Length", 0.09, "in", "How far the release collar stands out of the body.", "0.06 to 0.12"),
        ("Tube Stub Length", 2.0, "in", "Length of tubing shown beyond the fitting. The real tube runs on to the organisers' manifold.", "1.0 to 4.0"),
        # --- drive: a flat belt from the motor's shaft to the generator's (belt purchased, pulleys printed) ---
        ("Belt Width", N["belt_width"], "in", "Width of the flat belt: 3/4 in.", "0.5 to 1.0"),
        ("Belt Thickness", N["belt_thickness"], "in", "Thickness of the flat belt (1/16 in). Its middle is the pitch line: a pulley's pitch diameter is its face diameter plus this.", "0.03 to 0.125"),
        ("Belt Length", N["belt_length"], "in", "Pitch length of the belt as it runs, at the middle of its thickness: its inside length, %.1f in, plus pi times its thickness. With the two pulleys it fixes Centre Distance." % N["belt_inside_length"], "20 to 45"),
        ("Drive Pulley Diameter", N["drive_pulley_dia"], "in", "Face diameter of the pulley on the motor's shaft. Smaller leaves too little plastic round the 3/8 in bore and bends the belt too sharply.", "0.9 to 1.5"),
        ("Generator Pulley Diameter", N["generator_pulley_dia"], "in", "Face diameter of the pulley on the generator's shaft, at the middle of its crowned face, where the belt rides. With the drive pulley it sets the speed reduction. From the optimisation.", "3.0 to 9.0"),
        ("Pulley Crown Height", N["crown_height"], "in", "How much larger in radius the generator pulley's face is at its middle than at its edges. A flat belt climbs to the largest diameter, so the crown keeps it in the middle of the face.", "0.010 to 0.040"),
        ("Pulley Face Margin", 0.04, "in", "The face of each pulley is wider than the belt by this on each side, between its flanges.", "0.02 to 0.08"),
        ("Pulley Flange Thickness", 0.05, "in", "Thickness of the flanges at their rims. Each pulley has two, which keep the belt from running off its face.", "0.04 to 0.08"),
        ("Pulley Flange Height", N["pulley_flange_height"], "in", "How far the flanges stand above the face beside them: more than the belt's thickness. On each pulley the flange that is uppermost as it prints is coned at 45 degrees over this height, so neither pulley needs support: the back flange of the drive pulley, the front flange of the generator pulley.", "0.09 to 0.14"),
        ("Pulley Running Gap", 0.04, "in", "Least gap between the back flange of the drive pulley and the front of the cover's bearing boss.", "0.03 to 0.08"),
        ("Centre Distance", N["centre_distance"], "in", "Distance between the motor's shaft and the generator's, fixed by the belt length and the two pulleys. The motor is slid on its skids' slots until the belt is as tight as it has to be, at this distance, then held down.", "4.0 to 20.0"),
        ("Generator Shaft Height", N["generator_shaft_height"], "in", "Height of the generator's shaft above the surface its feet stand on (3.44 to 3.50 in for the Baldor CDP3450, from the organisers).", "3.44 to 3.50"),
        ("Generator Shaft Diameter", N["generator_shaft_dia"], "in", "Diameter of the generator's shaft (0.6245 to 0.6250 in, from the organisers).", "0.6245 to 0.6250"),
        ("Generator Shaft Length", N["generator_shaft_length"], "in", "Length of the generator's shaft from the face of its frame.", "2.06"),
        ("Generator Key Size", N["generator_key"], "in", "Width and height of the square key in the generator's shaft (3/16 in).", "0.1875"),
        ("Generator Key Length", N["generator_key_length"], "in", "Length of that key.", "1.38"),
        ("Generator Frame Radius", N["generator_body_radius"], "in", "Radius the generator's body is taken to have when the distance between the shafts is chosen: just over its fan cover, the largest part. Reference only.", "3.1 to 3.6"),
        ("Generator Frame Length", N["generator_frame_length"], "in", "Length of the generator's body behind its mounting face: 14.58 in over all less the 2.06 in of shaft (Baldor drawing 34LY5990, type 3428P). Reference only.", "12.52"),
        ("Generator Body Diameter", N["generator_frame_dia"], "in", "Diameter of the generator's body. Reference only.", "5.81"),
        ("Generator Fan Cover Diameter", N["generator_fan_cover_dia"], "in", "Diameter of the fan cover at the far end of the generator, its largest part. Reference only.", "6.19"),
        ("Generator Fan Cover Length", N["generator_fan_cover_length"], "in", "Length of the fan cover. Scaled from the drawing, which gives no figure. Reference only.", "2.0 to 2.6"),
        ("Generator Pilot Diameter", N["generator_pilot_dia"], "in", "Diameter of the raised pilot on the generator's mounting face (4.500 to 4.497 in). Reference only.", "4.5"),
        ("Generator Pilot Height", N["generator_pilot_height"], "in", "How far that pilot stands in front of the mounting face. The generator pulley must clear it. Reference only.", "0.13"),
        ("Generator Face Bolt Circle", N["generator_face_bolt_circle"], "in", "Circle of the four 3/8-16 tapped holes in the generator's mounting face, at 45 degrees. Not used by this motor. Reference only.", "5.88"),
        ("Generator Face Ear Radius", 0.40, "in", "Radius of the ear round each of those four holes. Scaled from the drawing. Reference only.", "0.35 to 0.45"),
        ("Generator Face Hole Depth", 0.56, "in", "Depth of those four holes, and the thickness the ears are drawn with. Reference only.", "0.56"),
        ("Generator Base Width", N["generator_base_width"], "in", "Width of the generator's base across its feet. Reference only.", "6.75"),
        ("Generator Base Length", N["generator_base_length"], "in", "Length of the generator's base along its shaft. Reference only.", "5.50"),
        ("Generator Base Setback", N["generator_base_setback"], "in", "How far the front of the base is behind the mounting face. Reference only.", "2.00"),
        ("Generator Base Thickness", N["generator_base_thickness"], "in", "Thickness of the base plate. Reference only.", "0.25"),
        ("Generator Foot Slot Width", N["generator_foot_slot"], "in", "Width of the six mounting slots in the base, drawn as round holes. They take 5/16 in screws. Reference only.", "0.34"),
        ("Generator Foot Spacing", N["generator_foot_spacing"], "in", "Distance between the two rows of mounting slots, across the shaft. Reference only.", "4.88"),
        ("Generator Foot Setback", N["generator_foot_setback"], "in", "Distance of the first slot of each row behind the mounting face. Reference only.", "2.75"),
        ("Generator Foot Pitch", N["generator_foot_pitches"][0], "in", "Distance from the first slot of each row to the second. Reference only.", "3.00"),
        ("Generator Foot Second Pitch", N["generator_foot_pitches"][1], "in", "Distance from the first slot of each row to the third. Reference only.", "4.00"),
        ("Generator Pedestal Width", 3.60, "in", "Width of the block drawn between the base plate and the body, in place of the generator's two formed feet. Scaled from the drawing. Reference only.", "3.0 to 4.0"),
        ("Generator Box Top", N["generator_box_top"], "in", "Height of the top of the lead box above the generator's shaft. Reference only.", "4.01"),
        ("Generator Box Setback", N["generator_box_setback"], "in", "Distance of the middle of the lead box from the far end of the generator. Reference only.", "3.36"),
        ("Generator Box Size", 2.30, "in", "Width and length of the lead box. Scaled from the drawing. Reference only.", "2.0 to 2.6"),
        ("Generator Key Setback", 0.10, "in", "How far the end of the key is drawn from the end of the shaft. Reference only.", "0.0 to 0.3"),
        ("Pulley Bore Clearance", 0.004, "in", "The generator pulley's bore and keyway are modelled this much over the shaft and the key. Printed holes come out small: the bore is opened with a 5/8 in drill and the keyway with a file until the pulley slides on.", "0.002 to 0.008"),
        ("Pulley Hub Radius", 1.05, "in", "Radius of the generator pulley's hub. It has to hold the key, the two captive nuts and the wall outside them.", "0.95 to 1.30"),
        ("Pulley Hub Extension", 0.72, "in", "How far the hub stands beyond the front flange, for the two set screws and their captive nuts. The screws are at the middle of it, so 0.72 in puts them far enough from the flange for a 7/16 in socket (0.68 in outside).", "0.72 to 0.90"),
        ("Pulley Web Thickness", 0.14, "in", "Thickness of the web between the generator pulley's hub and its rim. It sits on the print bed face.", "0.10 to 0.25"),
        ("Pulley Rim Thickness", 0.16, "in", "Thickness of the generator pulley's rim under the edge of its face.", "0.12 to 0.25"),
        ("Lightening Hole Count", 6, "", "Round holes through the web of the generator pulley, to save plastic.", "4 to 8"),
        ("Lightening Hole Margin", 0.12, "in", "Plastic left between each lightening hole and the hub, and between it and the rim.", "0.08 to 0.25"),
        ("Nut Pocket Floor", 0.10, "in", "Plastic left under the captive nut of each set screw: above the key for the first, above the shaft for the second.", "0.08 to 0.15"),
        ("Nut Pocket Clearance", 0.030, "in", "Each captive nut's pocket is this much taller than the nut: lock nuts vary by 0.03 in in height.", "0.02 to 0.05"),
        ("Nut Pocket Back Reach", 0.27, "in", "How far each nut's pocket runs behind its set screw's axis: half the nut across its corners and a little more.", "0.26 to 0.32"),
        ("Set Screw Length", 0.75, "in", "Length of the two 1/4-20 hex head cap screws that hold the generator pulley on its shaft, a quarter turn apart. Each turns in a captive lock nut. The first bears on the key; the second bears on the shaft and takes up the play in the bore.", "0.75"),
        ("Set Screw Flat Depth", 0.10, "in", "Depth of the flat on the hub under the head of the second set screw. The shaft is lower than the top of the key, so without the flat that screw's head would meet the hub before its tip met the shaft.", "0.08 to 0.14"),
        # --- exhaust liner: a round Schwarz P acoustic liner on the back of the housing (printed) ---
        ("Unit Cell Size", LN["unit_cell"], "in", "Schwarz P unit cell, cubic. The core is one cell deep. Smaller cells raise the tuned frequency; below 0.25 in the channels get too small to print clean.", "0.25 to 0.50"),
        ("TPMS Wall Thickness", LN["tpms_wall"], "in", "Nominal wall of the Schwarz P sheet. The built wall is up to 5% thinner than this in places (model/check_liner.py measures it), so the default still prints as two lines everywhere.", "0.034 to 0.050"),
        ("TPMS Levelset", float(LN["levelset"]), "", "Iso-value of cos u + cos w + cos d. Zero splits the air equally between the endo and exo channel networks; positive enlarges the endo necks.", "-0.15 to 0.30"),
        ("Facesheet Thickness", LN["facesheet"], "in", "Perforated sheet between the exhaust gap and the core.", "0.032 to 0.060"),
        ("Backplate Thickness", LN["backplate"], "in", "Solid back of the liner. Two walls thick so it is airtight.", "0.064 to 0.10"),
        ("Liner Rim Thickness", LN["rim"], "in", "Wall round the edge of the liner. It closes the cut cells and spaces the facesheet off the housing.", "0.064 to 0.12"),
        ("Duct Gap", LN["duct_gap"], "in", "Gap between the back wall of the housing and the facesheet, which the exhaust runs up. Narrower attenuates more per inch but raises back pressure (%.2f psi at the default)." % PERF["back_pressure_psi"], "0.22 to 0.50"),
        ("Outlet Width", LN["outlet_width"], "in", "Width of the opening at the top of the liner where the exhaust leaves. Outlet Width x Duct Gap is the smallest area in the exhaust path.", "2.5 to 3.8"),
        ("Exhaust Window Height", LN["window_height"], "in", "Height of the exhaust window at the bottom of the housing back wall, measured up from the chamber wall.", "0.40 to 0.80"),
        ("Endo Hole Diameter", LN["endo_hole"], "in", "Hole over each cell centre, into the endo network. The largest that fits its neck, so it grows with the cell.", "0.060 to 0.190"),
        ("Exo Hole Diameter", LN["exo_hole"], "in", "Hole over each cell corner, into the exo network. Sized so that network resonates at the bucket passing frequency.", "0.060 to 0.190"),
        ("Hole Edge Clearance", LN["hole_clearance"], "in", "Smallest gap allowed between a hole edge and the lattice wall behind it: more than the printer's error, so a hole never lands partly on a wall.", "0.008 to 0.015"),
        ("Gradient Floor", 0.3, "", "Lower limit on the lattice field gradient, which keeps the wall thickness finite at the saddle points.", "0.2 to 0.5"),
        ("Rear Foot Width", 0.80, "in", "Width of the tab under the liner that stops the motor tipping backward.", "0.5 to 1.5"),
        ("Rear Foot Gap", 0.02, "in", "How far the rear foot stops short of the ground, so the motor stands on its skids and the foot only touches if it tips.", "0.01 to 0.05"),
        ("Liner Access Hole Diameter", 0.26, "in", "Hole through the liner on the shaft's axis, for the 3/16 in hex key that holds the shaft screw while the hex nut is tightened, so the nut can be checked without taking the liner off. It replaces the facesheet hole of the middle cell. Open, it passes about a twentieth of the outlet's area.", "0.24 to 0.30"),
        ("Minimum Printable Wall", 0.032, "in", "Thinnest wall the printer makes: two lines from a 0.4 mm nozzle.", "0.032 to 0.048"),
        ("Minimum Printable Hole", 0.060, "in", "Smallest hole that prints round (the thesis used 1/16 in).", "0.050 to 0.070"),
        # --- views ---
        ("Section Offset", 0.0, "in", "Position of the section plane along Y. Zero cuts through the jet and the middle of the rotor.", "-1.3 to 1.0"),
        ("Explode Distance", 1.25, "in", "Spacing between parts in the exploded view.", "0.5 to 3.0"),
    ]
    for _name, _val, _units, _text, _rng in P:
        param(_name, _val, _units, _text, _rng)
    log("params")

    # ------------------------------------------------------------------------------------
    section("01 Create Fields",
            "01 CREATE FIELDS. The coordinate fields every field-built shape uses, and the constants field "
            "math needs. X runs along the jet, Y along the shaft, Z up. Fields for one part (threads, cups, "
            "the lattice) are made in that part's section.")
    for ax, n in (("X", (1, 0, 0)), ("Y", (0, 1, 0)), ("Z", (0, 0, 1))):
        var("Plane " + ax, F(PLANE, Q((0, 0, 0), "in"), Q(n)), "Plane through the origin normal to %s. Its distance field is the %s coordinate." % (ax, ax))
        var(ax, R("Plane " + ax, "scalar field"), "The %s coordinate as a field, in inches." % ax)
    var("Full Turn", Q(360.0, "deg"), "One revolution.")
    var("Quarter Turn", Q(90.0, "deg"), "A quarter revolution.")
    var("Half", Q(0.5), "The constant 0.5, for field math.")
    var("Hex Factor", Q(0.8660254), "cos 30 degrees: turns two coordinates into a hexagon.")
    var("Shaft Axis", F(AXIS, Q((0, 0, 0), "in"), Q((0, 1, 0))), "The rotor axis: the Y axis.")
    var("Shaft Hex Radius", fmax(fabs("X"), add(mul(fabs("X"), "Half"), mul(fabs("Z"), "Hex Factor"))),
        "Distance from the shaft axis measured to the flats of a hexagon. Less than half the width across flats is inside a hex prism on the shaft.")
    log("fields")

    # ------------------------------------------------------------------------------------
    section("02 Derived Dimensions",
            "02 DERIVED DIMENSIONS. Everything computed from section 00, so the model stays consistent when "
            "a parameter changes. Do not edit these.")
    hw, hc, BW = "Half Rotor Width", "Chamber Half Width", "Bearing Width"
    back, Ro, Rc, Rl = "Back Face Offset", "Housing Outer Radius", "Chamber Radius", "Liner Radius"
    var("Lip Parameter", atan(mul("Cup Depth Ratio", tan("Bucket Exit Angle"))), "Position on the cup ellipse where the lip is cut, so the air leaves at Bucket Exit Angle.")
    var("Cup Semi Axis Across", div(sub("Bucket Width", "Splitter Thickness"), mul(cos("Lip Parameter"), 4.0)), "Cup ellipsoid semi-axis along the shaft: the two cups share the bucket's width less the land between them.")
    var("Cup Semi Axis Deep", mul("Cup Depth Ratio", "Cup Semi Axis Across"), "Cup ellipsoid semi-axis along the jet.")
    var("Cup Semi Axis Long", mul("Cup Length Ratio", "Cup Semi Axis Across"), "Cup ellipsoid semi-axis along the radius.")
    var("Cup Centre Offset", mul("Cup Semi Axis Deep", sin("Lip Parameter")), "Cup centre ahead of the bucket face. This is what makes the lips and the splitter lean at the exit angle.")
    var("Cup Centre Spacing", add(mul("Cup Semi Axis Across", cos("Lip Parameter")), half("Splitter Thickness")), "Cup centre off the rotor mid-plane. At the bucket's face the two cups stop half the splitter thickness short of the mid-plane, each side.")
    var("Cup Half Length", mul("Cup Semi Axis Long", cos("Lip Parameter")), "Half the length of the cup opening along the radius.")
    var("Rotor Width", add("Bucket Width", twice("Bucket Lip Thickness")), "Width of the rotor along the shaft.")
    var(hw, half("Rotor Width"), "Half the rotor width.")
    var("Bucket Half Length", add("Cup Half Length", "Bucket Lip Thickness"), "Bucket half length along the radius, cup plus lip.")
    var("Tip Radius", add("Pitch Radius", "Bucket Half Length"), "Radius of the bucket tips.")
    var("Disc Radius", sub("Pitch Radius", half("Cup Half Length")), "Radius of the solid disc the buckets grow from.")
    var("Web Radius", sub("Disc Radius", "Rim Thickness"), "Outer radius of the lightening dish.")
    var("Bucket Thickness", add(sub("Cup Semi Axis Deep", "Cup Centre Offset"), "Bucket Back Wall"), "Bucket thickness along the jet: cup depth plus back wall.")
    var("Bucket Pitch Angle", div("Full Turn", R("Bucket Count", "scalar")), "Angle between buckets.")
    var("Chamber Radius", add("Tip Radius", "Tip Clearance"), "Radius of the rotor chamber.")
    var(hc, add(half("Nozzle Bar Size"), "Nozzle Clamp Gap"), "Half the chamber width: half the nozzle bar plus the clamp gap. The split between housing body and cover is at +this, so the flat cover backs the bar up.")
    var("Side Clearance", sub(hc, hw), "Gap between each rotor face and the casing beside the rim and the buckets. It follows from the bar size; section 09 checks it stays between 0.06 and 0.13 in, small enough to keep windage down.")
    var("Pulley Face Width", add("Belt Width", twice("Pulley Face Margin")), "Width of the face of each pulley, between its flanges.")
    var("Drive Pulley Front Flange Thickness", add("Pulley Flange Thickness", "Pulley Flange Height"),
        "Thickness of the drive pulley's front flange: as long as the generator pulley's front flange with the cone under it, so the front faces of the two pulleys are level when the belt runs true.")
    var("Drive Pulley Body Length", add(add(add("Pulley Flange Thickness", "Pulley Flange Height"), "Pulley Face Width"), "Drive Pulley Front Flange Thickness"),
        "Length of the drive pulley without its neck: back flange, the cone under it, the face and the front flange.")
    var("Drive Pulley Neck Length", sub(sub(sub(sub(add("Shoulder Length", "Clamp Gap"), twice(BW)), "Rotor Width"), "Hub Boss Height"), "Drive Pulley Body Length"),
        "Length of the neck of the drive pulley, which reaches through the cover to the inner race of bearing B. It makes the clamped stack (bearing, rotor, bearing, pulley) suit the standard shoulder length.")
    var("Drive Pulley Length", add("Drive Pulley Neck Length", "Drive Pulley Body Length"), "Whole length of the drive pulley along the shaft.")
    var("Bearing A Offset", add(hw, BW), "Bearing A runs from -this to the flat face of the rotor.")
    var("Bearing B Inner Y", add(hw, "Hub Boss Height"), "Inner face of bearing B.")
    var("Bearing B Outer Y", add("Bearing B Inner Y", BW), "Outer face of bearing B.")
    var("Bearing B Floor Y", add("Bearing B Outer Y", "Bearing End Float"), "Floor of the bearing B seat.")
    var(back, add("Bearing A Offset", "End Wall Thickness"), "The back face of the housing body is at -this: bearing A plus the end wall, which is its lip. The body prints on this face.")
    var("Cover Front Y", add(hc, "End Wall Thickness"), "Front face of the cover plate, where the bolt heads sit.")
    var("Cover Boss Y", add("Bearing B Floor Y", "End Wall Thickness"), "Front of the bearing boss on the cover: the foremost printed face.")
    var(Ro, add("Chamber Radius", "Wall Thickness"), "Outside radius of the round housing, the cover and the liner.")
    var("Seat Radius", half(add("Bearing Outer Diameter", "Bearing Seat Clearance")), "Radius of the printed bearing seats.")
    var("Shaft Bore Radius", half(add("Shaft Diameter", "Shaft Bore Clearance")), "Radius of the bore of the rotor and of the drive pulley.")
    var("Shaft Flat Offset", sub(half("Shaft Diameter"), "Shaft Flat Depth"), "Distance from the shaft's axis to its flat.")
    var("Land Offset", add("Shaft Flat Offset", "Flat Clearance"), "Distance from the shaft's axis to the face of the two lands that sit on the flat.")
    var("Bearing Boss Radius", add("Seat Radius", "Bearing Boss Wall"), "Outside radius of the boss around each bearing seat.")
    var("Bearing Pitch Radius", mul(add("Shaft Diameter", "Bearing Outer Diameter"), 0.25), "Radius of the ball centres.")
    var("Shoulder End Y", sub("Shoulder Length", "Bearing A Offset"), "Where the shoulder of the shaft screw ends.")
    var("Shaft Flat Start Y", sub("Shoulder End Y", "Shaft Flat Length"), "Back end of the flat on the shaft screw.")
    var("Rotor Land Start Y", sub(hw, "Rotor Land Length"), "Back end of the land in the rotor's bore.")
    var("Drive Pulley Flange Y", add("Bearing B Outer Y", "Drive Pulley Neck Length"), "Back of the drive pulley's back flange, where its neck ends.")
    var("Drive Pulley Face Y", add(add("Drive Pulley Flange Y", "Pulley Flange Thickness"), "Pulley Flange Height"), "Back edge of the drive pulley's face.")
    var("Drive Pulley Face End Y", add("Drive Pulley Face Y", "Pulley Face Width"), "Front edge of the drive pulley's face.")
    var("Drive Pulley End Y", add("Bearing B Outer Y", "Drive Pulley Length"), "Front face of the drive pulley, where the shaft washer sits.")
    var("Pulley Land End Y", sub("Drive Pulley End Y", "Pulley Land Setback"), "Front end of the land in the drive pulley's bore.")
    var("Belt Plane Y", add("Drive Pulley Face Y", half("Pulley Face Width")), "Y of the middle of the belt.")
    var("Belt Back Y", sub("Belt Plane Y", half("Belt Width")), "Back edge of the belt.")
    var("Belt Front Y", add("Belt Plane Y", half("Belt Width")), "Front edge of the belt.")
    var("Drive Pulley Outer Radius", half("Drive Pulley Diameter"), "Radius of the drive pulley's face, where the belt rides.")
    var("Drive Pulley Pitch Radius", add("Drive Pulley Outer Radius", half("Belt Thickness")), "Pitch radius of the drive pulley: to the middle of the belt.")
    var("Drive Pulley Flange Radius", add("Drive Pulley Outer Radius", "Pulley Flange Height"), "Radius of the drive pulley's flanges.")
    var("Generator Pulley Outer Radius", half("Generator Pulley Diameter"), "Radius of the generator pulley's face at the middle of its crown, where the belt rides.")
    var("Generator Pulley Pitch Radius", add("Generator Pulley Outer Radius", half("Belt Thickness")), "Pitch radius of the generator pulley.")
    var("Generator Pulley Rim Inner Radius", sub(sub("Generator Pulley Outer Radius", "Pulley Crown Height"), "Pulley Rim Thickness"), "Inside radius of the generator pulley's rim.")
    var("Generator Pulley Edge Radius", sub("Generator Pulley Outer Radius", "Pulley Crown Height"), "Radius of the generator pulley's face at its two edges, where the flanges start.")
    var("Generator Pulley Flange Radius", add("Generator Pulley Edge Radius", "Pulley Flange Height"), "Radius of the generator pulley's two flanges: the flange height above the edges of its face.")
    var("Bolt Z", sub("Pitch Radius", half("Nozzle Bar Size")), "Half the bolt spacing along Z. It puts the lower bolts on the top face of the nozzle bar, and all four close to 45 degrees round the housing.")
    var("Nozzle Exit X", sqrt(sub(sq(add("Tip Radius", "Snout Clearance")), sq(sub("Pitch Radius", half("Snout Size"))))), "X of the nozzle exit: as close as the nose can get to the bucket tips.")
    var("Nozzle Shoulder X", add("Nozzle Exit X", "Snout Length"), "X of the step from nose to block. This face seats on the housing and sets the nozzle position.")
    var("Nozzle Inlet X", add("Nozzle Shoulder X", "Nozzle Block Length"), "X of the inlet face.")
    var("Throat Start X", add("Nozzle Exit X", div(sub("Exit Diameter", "Throat Diameter"), mul(tan("Divergence Half Angle"), 2.0))), "X where the diverging cone meets the throat.")
    var("Throat End X", add("Throat Start X", "Throat Land"), "X of the upstream end of the throat.")
    var("Feed Start X", add("Throat End X", div(sub("Feed Bore Diameter", "Throat Diameter"), mul(tan("Drill Point Half Angle"), 2.0))), "X where the converging cone meets the feed bore.")
    var("Plenum Start X", sub("Nozzle Inlet X", "Plenum Depth"), "X of the bottom of the tap drill hole.")
    var("Bolt X", add("Nozzle Shoulder X", half(sub("Nozzle Block Length", "Plenum Depth"))), "Half the bolt spacing along X. It centres the lower +X bolt on the feed bore section of the nozzle, where the bolt passes through a notch in the bar and keys the nozzle in place.")
    var("Bar Slot Half Size", add(half("Nozzle Bar Size"), "Print Clearance"), "Half the width of the slot the nozzle bar sits in.")
    var("Nose Slot Half Size", add(half("Snout Size"), "Print Clearance"), "Half the width of the tunnel the nozzle nose sits in.")
    var("Nozzle Boss Start X", sub(sqrt(sub(sq("Chamber Radius"), sq(add("Pitch Radius", "Nose Slot Half Size")))), "Nozzle Boss Wall"),
        "Where the boss around the nozzle nose starts: just before the nose tunnel is wholly inside the chamber.")
    var("Bolt Circle Radius", sqrt(add(sq("Bolt X"), sq("Bolt Z"))), "Distance of each bolt from the shaft.")
    var("Cover Rib Outer Radius", sub("Bolt Circle Radius", mul("Bolt Head Width", 0.9)), "Outside radius of the cover's ribbing, its outer ring: short of the bolts, so a socket fits over each head.")
    var("Cover Middle Ring Radius", mul("Cover Rib Outer Radius", "Cover Middle Ring Ratio"), "Radius of the middle of the cover's middle ring.")
    var("Cover Dome Drop", sub(sub("Cover Boss Y", "Cover Front Y"), "Cover Rim Rib Height"), "How much lower the cover's ribbing is at its outer ring than at the bearing boss.")
    var("Cover Dome Reach", half(add(div(sub(sq("Cover Rib Outer Radius"), sq("Bearing Boss Radius")), "Cover Dome Drop"), "Cover Dome Drop")),
        "Distance along the shaft from the centre of the dome's sphere to the top of the bearing boss. It follows from making the sphere pass through the rim of the boss and through the top of the outer ring.")
    var("Cover Dome Radius", sqrt(add(sq("Cover Dome Reach"), sq("Bearing Boss Radius"))), "Radius of the sphere the tops of the cover's ribs lie on.")
    var("Cover Dome Centre Y", sub("Cover Boss Y", "Cover Dome Reach"), "Y of that sphere's centre, far behind the motor.")
    var("Nozzle Boss End X", add("Bolt X", "Bolt Boss Radius"), "Outer end of the nozzle boss. The bar sticks out past it so a wrench or a vice can hold it.")
    var("Ground Z", mul(add(Ro, "Ground Clearance"), -1.0), "Z of the ground the skids stand on.")
    var("Skid Web Far Side", sub("Skid Web Thickness", "Skid Web Slot Side"), "Distance from the line each skid is set out from to the face of its leg away from the slot, toward the air inlet.")
    var("Skid Web Reach", fmax("Skid Web Slot Side", "Skid Web Far Side"), "The farther of a leg's two faces from the line its skid is set out from. The two legs are copies, so one has this face toward the shaft and the other away from it.")
    var("Skid Web Top Z", mul(sub(sqrt(sub(sq(Ro), sq(add("Skid Offset", "Skid Web Reach")))), half("Wall Thickness")), -1.0),
        "Top of each leg: half way into the housing wall above the leg's face farthest from the shaft, so its whole thickness runs into the wall. What then stands inside the chamber is cut away with the chamber.")
    var("Skid Gusset End Y", add("Cover Boss Y", "Skid Front Extension"), "Where each skid's gusset ends and its clamp pad starts.")
    var("Skid Front Y", add("Skid Gusset End Y", "Clamp Pad Length"), "Front end of the skids.")
    var("Duct Back Y", add(back, "Duct Gap"), "The front face of the liner facesheet is at -this.")
    var("Core Front Y", add("Duct Back Y", "Facesheet Thickness"), "The back of the facesheet, where the core starts, is at -this.")
    var("Core Back Y", add("Core Front Y", "Unit Cell Size"), "The back of the core is at -this: one cell deep.")
    var("Liner Back Y", add("Core Back Y", "Backplate Thickness"), "The back face of the liner is at -this. The liner prints on this face.")
    var(Rl, sub(Ro, "Liner Rim Thickness"), "Radius of the lined area, inside the rim.")
    var("Perforated Radius", sub(Rl, half("Unit Cell Size")), "Holes are kept on cells and corners whose centre is inside this radius, so every hole is whole.")
    var("Exhaust Window Z", sub("Chamber Radius", "Exhaust Window Height"), "The exhaust window is the part of the chamber circle below -this.")
    var("Bolt Head Seat Y", add("Cover Front Y", "Washer Thickness"), "Under-head face of the housing bolts, on the front of the cover.")
    var("Bolt Nut Seat Y", add("Liner Back Y", "Washer Thickness"), "The nut face is at -this, behind the liner.")
    var("Bolt Grip", add("Bolt Head Seat Y", "Bolt Nut Seat Y"), "Clamped length between bolt head and nut: cover, body, liner and two washers.")
    var("Largest Print Size", fmax(add(twice(Ro), "Ground Clearance"), add(Ro, "Nozzle Boss End X")),
        "Longest side of the largest printed part, the housing body, as it lies on the bed.")
    # the generator stands beside the motor, on the side away from the air inlet, on the same surface
    var("Generator Drop", sub(add(Ro, "Ground Clearance"), "Generator Shaft Height"), "How far the generator's shaft is below the motor's when both stand on the same surface.")
    var("Generator X", mul(sqrt(sub(sq("Centre Distance"), sq("Generator Drop"))), -1.0), "X of the generator's shaft.")
    var("Generator Z", mul("Generator Drop", -1.0), "Z of the generator's shaft.")
    var("Belt Axis X", div("Generator X", "Centre Distance"), "X part of the unit vector from the motor's shaft to the generator's.")
    var("Belt Axis Z", div("Generator Z", "Centre Distance"), "Z part of that unit vector.")
    var("Belt Lean", asin(div(sub("Generator Pulley Pitch Radius", "Drive Pulley Pitch Radius"), "Centre Distance")), "Angle between a free span of the belt and the line of centres: the big pulley spreads the spans apart.")
    var("Upper Span Normal X", add(mul(cos("Belt Lean"), "Belt Axis Z"), mul(mul(sin("Belt Lean"), "Belt Axis X"), -1.0)), "X part of the outward normal of the belt's upper span. The span touches each pulley where this normal leaves its centre.")
    var("Upper Span Normal Z", mul(add(mul(cos("Belt Lean"), "Belt Axis X"), mul(sin("Belt Lean"), "Belt Axis Z")), -1.0), "Z part of that normal.")
    var("Lower Span Normal X", mul(add(mul(cos("Belt Lean"), "Belt Axis Z"), mul(sin("Belt Lean"), "Belt Axis X")), -1.0), "X part of the outward normal of the belt's lower span.")
    var("Lower Span Normal Z", sub(mul(cos("Belt Lean"), "Belt Axis X"), mul(sin("Belt Lean"), "Belt Axis Z")), "Z part of that normal.")
    var("Zero Length", Q(0.0, "in"), "Zero, with length units, for field math.")
    var("Generator Pulley Face Y", sub("Belt Back Y", "Pulley Face Margin"), "Back edge of the generator pulley's face, where its back flange stands.")
    var("Generator Pulley Face End Y", add("Belt Front Y", "Pulley Face Margin"), "Front edge of the generator pulley's face, where the cone of its front flange starts.")
    var("Generator Pulley Back Y", sub("Generator Pulley Face Y", "Pulley Flange Thickness"), "Back face of the generator pulley: the back of its back flange. It prints on this face.")
    var("Generator Pulley Front Y", mul("Drive Pulley End Y", 1.0), "Front face of the generator pulley's front flange: level with the front face of the drive pulley, so a straightedge across the two lines them up.")
    var("Skid Top Z", add("Ground Z", "Skid Thickness"), "Z of the top face of the skids.")
    var("Skid Gusset Top Z", fmin(mul(add(sqrt(sub(sq(Ro), sq(sub("Skid Offset", "Skid Web Reach")))), twice("Print Clearance")), -1.0),
                                  mul(add(add(add("Pitch Radius", "Nose Slot Half Size"), "Nozzle Boss Wall"), twice("Print Clearance")), -1.0)),
        "Top of the gusset where it starts, at the front face of the body: just under the edge of the cover and under the cover's ear round the nozzle's nose, which both overhang it there. Both skids are the same, so both gussets stop under the lower of the two.")
    var("Skid Gusset Slope", div(sub("Skid Gusset Top Z", "Skid Top Z"), sub("Skid Gusset End Y", hc)), "Fall of the gusset in front of the body, from under the cover's edge to the top of the skid where the clamp pad starts, per inch.")
    var("Nozzle Boss Bottom Z", mul(add(add("Pitch Radius", "Bar Slot Half Size"), "Nozzle Boss Wall"), -1.0), "Z of the underside of the nozzle boss and of the cover's ear over it.")
    var("Generator Pulley Hub End Y", add("Generator Pulley Front Y", "Pulley Hub Extension"), "Front end of the generator pulley's hub, flush with the end of the generator's shaft.")
    var("Generator Face Y", sub("Generator Pulley Hub End Y", "Generator Shaft Length"), "Y of the face of the generator's frame, where its shaft comes out.")
    var("Set Screw Y", add("Generator Pulley Front Y", half("Pulley Hub Extension")), "Y of the set screw in the generator pulley's hub.")
    var("Key Top Radius", add(half("Generator Shaft Diameter"), half("Generator Key Size")), "Distance from the generator shaft's axis to the top of its key.")
    var("Nut Pocket Radius", add("Key Top Radius", "Nut Pocket Floor"), "Distance from the generator shaft's axis to the bottom of the first captive nut's pocket, over the key.")
    var("Second Nut Pocket Radius", add(half("Generator Shaft Diameter"), "Nut Pocket Floor"), "Distance from the generator shaft's axis to the bottom of the second captive nut's pocket, over the bare shaft.")
    var("Hub Flat Radius", sub("Pulley Hub Radius", "Set Screw Flat Depth"), "Distance from the generator shaft's axis to the flat on the hub under the second set screw's head.")
    var("Second Screw Seat Radius", add(half("Generator Shaft Diameter"), "Set Screw Length"), "Distance from the generator shaft's axis to the underside of the second set screw's head when its tip is tight on the shaft.")
    var("Generator Back Y", sub("Generator Face Y", "Generator Frame Length"), "Y of the far end of the generator.")
    var("Generator Fan Cover Y", add("Generator Back Y", "Generator Fan Cover Length"), "Y where the generator's fan cover meets its body.")
    var("Generator Base Top Z", add("Ground Z", "Generator Base Thickness"), "Z of the top of the generator's base plate.")
    var("Generator Face Hole Offset", mul("Generator Face Bolt Circle", 0.35355339), "Distance of each mounting-face hole from the generator's axis along X and along Z: half the bolt circle times cos 45 degrees.")
    var("Fitting End X", add(add(add("Nozzle Inlet X", "Fitting Hex Length"), "Fitting Body Length"), "Fitting Collar Length"), "X of the mouth of the air fitting, where the tube goes in.")
    log("derived")

    # ------------------------------------------------------------------------------------
    section("03 Rotor",
            "03 ROTOR. One printed piece: a disc with Pelton buckets, flat on one face for the print bed. Each "
            "bucket is an ellipsoid shell cut flat on the face the jet hits, with two ellipsoidal cups split by "
            "a ridge that keeps a printable land at its crest. One bucket is built at the bottom of the wheel, "
            "where the jet meets it, then patterned. A land in the front of the bore sits on the flat of the "
            "shaft screw, so the rotor cannot turn on the shaft.")
    zj = R("Pitch Radius", "negative")                       # height of the jet axis
    dz = add("Z", "Pitch Radius")                            # height above the jet axis, as a field
    var("Bucket Field", fmax(sub(mul(sqrt(add(sq(div("X", "Bucket Thickness")), sq(div(dz, "Bucket Half Length")))), "Bucket Thickness"), "Bucket Thickness"), "X"),
        "Field of one bucket before the cups are cut: half an ellipse about the jet point (thickness along the jet, half length along the radius), kept behind the bucket face (the plane X = 0) and the same right across the rotor, so the wall round each cup is the full lip thickness. Negative inside.")
    var("Bucket Solid", R("Bucket Field", "body"), "One bucket before the cups are cut.")
    var("Cup Pair Field", sub(mul(sqrt(add(add(sq(div(sub("X", "Cup Centre Offset"), "Cup Semi Axis Deep")), sq(div(dz, "Cup Semi Axis Long"))),
                                           sq(div(sub(fabs("Y"), "Cup Centre Spacing"), "Cup Semi Axis Across")))), "Cup Semi Axis Across"), "Cup Semi Axis Across"),
        "Field of the two cups of one bucket: one ellipsoid mirrored about the rotor mid-plane by using |Y|. Negative inside the cups.")
    var("Cup Pair", R("Cup Pair Field", "body"), "The two cups of one bucket. At the bucket's face they are Splitter Thickness apart where they come closest.")
    var("Bucket Solids", F(POLAR, "Bucket Solid", "Bucket Pitch Angle", "Bucket Count", "Shaft Axis"), "The bucket patterned round the shaft: all the buckets.")
    var("Cup Cuts", F(POLAR, "Cup Pair", "Bucket Pitch Angle", "Bucket Count", "Shaft Axis"), "The cup pair patterned round the shaft: all the cups.")
    var("Rotor Blank", uni(ycyl(Z0, Z0, neg(hw), hw, "Disc Radius"), "Bucket Solids",
                           ycyl(Z0, Z0, Z0, "Bearing B Inner Y", "Hub Boss Radius"), blend="Root Fillet Radius"),
        "Disc, buckets and hub boss joined, with a fillet at the bucket roots.")
    var("Lightening Dish", subt(ycyl(Z0, Z0, sub("Web Thickness", hw), BIG, "Web Radius"), ycyl(Z0, Z0, NBIG, BIG, "Hub Radius")),
        "Pocket on the cover side between hub and rim. It leaves the web on the flat face.")
    var("Rotor Dished", subt("Rotor Blank", "Lightening Dish", blend="Root Fillet Radius"), "Blank with the dish cut and filleted.")
    var("Above Shaft Flat", box(NBIG, NBIG, "Land Offset", BIG, BIG, BIG),
        "Everything on the flat's side of the plane the two lands end at: the flat of the shaft screw, less the clearance. The flat is on the +Z side as the model stands.")
    var("Rotor Land Lead Plane", F(PLANE, pt(Z0, "Rotor Land Start Y", "Shaft Bore Radius"), vec(0.0, -1.0, -1.0)),
        "Plane at 45 degrees through the bore's wall where the rotor's land starts.")
    var("Rotor Land Lead", R("Rotor Land Lead Plane", "body"), "Everything in front of that plane. It turns the back end of the land into a 45 degree ramp, which prints without support.")
    var("Rotor Land", inter("Above Shaft Flat", ycyl(Z0, Z0, "Rotor Land Start Y", "Bearing B Inner Y", add("Shaft Bore Radius", EPS)), "Rotor Land Lead"),
        "The land in the rotor's bore: the part of the bore above the shaft's flat, over the front of the hub and its boss. It sits on the flat, so the rotor cannot turn on the shaft.")
    var("Rotor", uni(inter(subt("Rotor Dished", "Cup Cuts",
                                ycyl(Z0, Z0, NBIG, BIG, "Shaft Bore Radius"),
                                subt(ycyl(Z0, Z0, NBIG, sub("Relief Depth", hw), "Relief Outer Radius"), ycyl(Z0, Z0, NBIG, BIG, "Relief Inner Radius"))),
                           uni(ycyl(Z0, Z0, neg(hw), hw, "Tip Radius"), ycyl(Z0, Z0, Z0, "Bearing B Inner Y", "Hub Boss Radius"))),
                     "Rotor Land"),
        "PRINTED PART 3 (bill of materials item 3). The rotor as printed: cups, bore and bearing relief cut, trimmed to the tip radius and the two faces, and the land that sits on the shaft's flat left in the front of the bore. Only the hub boss stands beyond the faces. The bore is printed to slide on the shaft and is not reamed.")
    log("rotor")

    # ------------------------------------------------------------------------------------
    section("04 Housing",
            "04 HOUSING. Two printed parts. The body is a round ring with a flat back wall: it holds bearing A, "
            "the nozzle slot, the exhaust window and the two skids the motor stands on, and it prints on its "
            "back face with no support. The cover is a flat disc that holds bearing B, stiffened by ribbing "
            "laid out like a skylight dome, and prints on its inner "
            "face. The body's back wall sits close to the rim and the buckets and steps away over the web, "
            "where a thin wall is enough; the cover is flat. Bearing, rotor and nozzle drop into the body from "
            "the front; the cover closes it.")
    span = vec(twice("Bolt X"), Z0, twice("Bolt Z"))
    var("Bolt Holes", F(ARRAY, ycyl(neg("Bolt X"), neg("Bolt Z"), NBIG, BIG, half("Bolt Hole Diameter")), Q((2, 1, 2)), span),
        "The four bolt holes, through cover, body and liner. The lower +X one also cuts the key notch in the nozzle.")
    var("Bolt Lobes", F(ARRAY, ycyl(neg("Bolt X"), neg("Bolt Z"), NBIG, BIG, "Bolt Boss Radius"), Q((2, 1, 2)), vec(twice("Bolt X"), Z0, twice("Bolt Z"))),
        "Round lobes about the four bolt axes, unbounded along the shaft. The body, the cover and the liner each keep the slice they need.")
    nb_half, sn_half = "Bar Slot Half Size", "Nose Slot Half Size"

    def slab(y1, y2):
        """Everything between two Y planes."""
        return box(NBIG, y1, NBIG, BIG, y2, BIG)

    def nozzle_boss(y1, y2):
        """Outline of the nozzle boss between two Y planes: a block round the bar and a smaller one round the nose."""
        bar_out, nose_out = add(nb_half, "Nozzle Boss Wall"), add(sn_half, "Nozzle Boss Wall")
        return uni(box(sub("Nozzle Shoulder X", "Nozzle Boss Wall"), y1, sub(zj, bar_out), "Nozzle Boss End X", y2, add(zj, bar_out)),
                   box("Nozzle Boss Start X", y1, sub(zj, nose_out), "Nozzle Shoulder X", y2, add(zj, nose_out)))

    var("Nozzle Slot", uni(box("Nozzle Shoulder X", mul(half("Nozzle Bar Size"), -1.0), sub(zj, nb_half), BIG, BIG, add(zj, nb_half)),
                           # the nose tunnel runs on to the wheel centre line, so the jet always has an open
                           # path into the chamber however far back the nose sits in the wall
                           box(Z0, neg(sn_half), sub(zj, sn_half), add("Nozzle Shoulder X", EPS), BIG, add(zj, sn_half))),
        "Slot the nozzle presses into from the front: the bar, and a tunnel for the nose into the chamber. The slot floor is the seat that centres the jet on the buckets, so it has no clearance; the cover closes the slot and holds the bar on the floor.")
    sx = "Skid Offset"
    hole_y = add("Cover Boss Y", half("Skid Front Extension"))
    skid_x2 = sub("Skid Nozzle Side Reach", sx)                       # the generator-side skid is built, then copied across
    skid_x1 = sub(skid_x2, "Skid Width")
    slot_x = mul(add(sx, "Foot Slot Offset"), -1.0)
    slot_z1, slot_z2 = sub("Ground Z", EPS), add("Skid Top Z", EPS)
    var("Skid Gusset Plane", F(PLANE, pt(neg(sx), "Skid Gusset End Y", "Skid Top Z"), vec(0.0, "Skid Gusset Slope", 1.0)),
        "Sloping plane from just under the cover's edge, at the front face of the body, down to the top of the skid where its clamp pad starts.")
    var("Under Skid Gusset", R("Skid Gusset Plane", "body"), "Everything under that plane.")
    var("Foot Slot", uni(F(CYL, pt(sub(slot_x, half("Foot Slot Travel")), hole_y, slot_z1), pt(sub(slot_x, half("Foot Slot Travel")), hole_y, slot_z2), half("Foot Hole Diameter")),
                         F(CYL, pt(add(slot_x, half("Foot Slot Travel")), hole_y, slot_z1), pt(add(slot_x, half("Foot Slot Travel")), hole_y, slot_z2), half("Foot Hole Diameter")),
                         box(sub(slot_x, half("Foot Slot Travel")), sub(hole_y, half("Foot Hole Diameter")), slot_z1,
                             add(slot_x, half("Foot Slot Travel")), add(hole_y, half("Foot Hole Diameter")), slot_z2)),
        "The hold-down slot of one skid: a round-ended slot along X, beside the gusset.")
    web_x1, web_x2 = mul(add(sx, "Skid Web Slot Side"), -1.0), mul(sub(sx, "Skid Web Far Side"), -1.0)     # slot-side face, then the face toward the air inlet
    var("Skids", F(ARRAY, subt(uni(box(skid_x1, neg(back), "Ground Z", skid_x2, "Skid Front Y", "Skid Top Z"),
                                   box(web_x1, neg(back), "Ground Z", web_x2, hc, "Skid Web Top Z"),
                                   inter(box(web_x1, sub(hc, EPS), "Ground Z", web_x2, "Skid Gusset End Y", "Skid Gusset Top Z"),
                                         "Under Skid Gusset")),
                               "Foot Slot"),
                   Q((2, 1, 1)), vec(twice(sx), Z0, Z0)),
        "The stand: two thick skids on the ground, each joined to the housing by one leg as thick as the skid. In front of the body the leg runs on, under the cover's edge, as a gusset, and a slot beside it takes a hold-down screw: the belt pulls the motor toward the generator and tries to tip it, so the far skid's screw is in tension. Beyond the gusset and the slot each skid runs on as a flat pad for a C-clamp. The leg's face on the slot's side is where the washer of that screw needs it; the leg is thick toward the air inlet.")
    var("Exhaust Window", inter(ycyl(Z0, Z0, NBIG, mul(sub(hc, EPS), -1.0), Rc), box(NBIG, NBIG, NBIG, BIG, BIG, neg("Exhaust Window Z"))),
        "The exhaust window: the bottom segment of the chamber circle, cut through the back wall beside the buckets the jet has just filled.")
    seat_a = ycyl(Z0, Z0, neg("Bearing A Offset"), Z0, "Seat Radius")
    seat_b = ycyl(Z0, Z0, Z0, "Bearing B Floor Y", "Seat Radius")
    opening = ycyl(Z0, Z0, NBIG, BIG, half("Shaft Opening Diameter"))
    body = subt(uni(ycyl(Z0, Z0, neg(back), hc, Ro), inter("Bolt Lobes", slab(neg(back), hc)), nozzle_boss(neg(back), hc), "Skids"),
                ycyl(Z0, Z0, neg(hc), BIG, Rc),
                # the back wall steps away from the web, leaving a boss round bearing A
                subt(ycyl(Z0, Z0, neg("Bearing A Offset"), BIG, "Web Radius"), ycyl(Z0, Z0, NBIG, neg(hc), "Bearing Boss Radius")),
                "Exhaust Window", "Nozzle Slot", "Bolt Holes", seat_a, opening)
    cover = subt(uni(ycyl(Z0, Z0, hc, "Cover Front Y", Ro), ycyl(Z0, Z0, hc, "Cover Boss Y", "Bearing Boss Radius"),
                     inter("Bolt Lobes", slab(hc, "Cover Front Y")), nozzle_boss(hc, "Cover Front Y")),
                 "Bolt Holes", seat_b, opening)
    if DETAIL:
        rib_r = sub(add("Seat Radius", "Crush Rib Radius"), half(add("Bearing Seat Clearance", "Crush Rib Interference")))
        rib_angle = div("Full Turn", R("Crush Rib Count", "scalar"))
        var("Seat Ribs A", F(POLAR, ycyl(rib_r, Z0, neg("Bearing A Offset"), neg(hc), "Crush Rib Radius"), rib_angle, "Crush Rib Count", "Shaft Axis"),
            "Crush ribs in the bearing A seat. They stand inside the bearing diameter and yield when it is pressed in.")
        var("Seat Ribs B", F(POLAR, ycyl(rib_r, Z0, hc, "Bearing B Floor Y", "Crush Rib Radius"), rib_angle, "Crush Rib Count", "Shaft Axis"),
            "Crush ribs in the bearing B seat.")
        var("Slot Rib Offset", sub(add(nb_half, "Crush Rib Radius"), add("Print Clearance", half("Crush Rib Interference"))),
            "Distance of the nozzle slot rib centres from the jet axis: each rib stands half the interference inside the bar.")
        var("Slot Ribs", uni(*[ycyl(x, z, neg(nb_half), hc, "Crush Rib Radius")
                               for x in (add("Nozzle Shoulder X", "Slot Rib Inset"), sub("Nozzle Boss End X", "Slot Rib Inset"))
                               for z in (add(zj, "Slot Rib Offset"), sub(zj, "Slot Rib Offset"))]),
            "Four crush ribs on the upper and lower walls of the nozzle slot. The bar presses in against them and seats on the slot floor, which centres the jet on the buckets.")
        body, cover = uni(body, "Seat Ribs A", "Slot Ribs"), uni(cover, "Seat Ribs B")
    rib_step, rib_half = div("Full Turn", R("Stiffening Rib Count", "scalar")), half("Stiffening Rib Thickness")
    var("Body Ribs", F(POLAR, box(sub("Bearing Boss Radius", EPS), mul(add("Bearing A Offset", EPS), -1.0), mul(rib_half, -1.0),
                                  add("Web Radius", EPS), neg(hc), rib_half), rib_step, "Stiffening Rib Count", "Shaft Axis"),
        "Radial ribs inside the body, from the bearing A boss to the thick rim of the back wall. They make the thin back wall stiff along the shaft.")
    rib_y1, ring_cut = sub("Cover Front Y", EPS), lambda r: ycyl(Z0, Z0, NBIG, BIG, r)
    var("Cover Spokes", F(POLAR, box(sub("Bearing Boss Radius", EPS), rib_y1, mul(rib_half, -1.0),
                                     sub("Cover Rib Outer Radius", EPS), "Cover Boss Y", rib_half), rib_step, "Stiffening Rib Count", "Shaft Axis"),
        "The spokes of the cover's ribbing: radial ribs from the bearing B boss to the outer ring, before they are trimmed to the dome.")
    var("Cover Rings", uni(subt(ycyl(Z0, Z0, rib_y1, "Cover Boss Y", "Cover Rib Outer Radius"), ring_cut(sub("Cover Rib Outer Radius", "Stiffening Rib Thickness"))),
                           subt(ycyl(Z0, Z0, rib_y1, "Cover Boss Y", add("Cover Middle Ring Radius", rib_half)), ring_cut(sub("Cover Middle Ring Radius", rib_half)))),
        "The two rings of the cover's ribbing, before they are trimmed to the dome: the outer one stops short of the bolts, the middle one ties the spokes together half way out.")
    var("Cover Dome", F(SPH, pt(Z0, "Cover Dome Centre Y", Z0), "Cover Dome Radius"),
        "The sphere the tops of the cover's ribs lie on: level with the top of the bearing boss at its rim, Cover Rim Rib Height above the plate at the outer ring.")
    var("Cover Ribs", inter(uni("Cover Spokes", "Cover Rings"), "Cover Dome"),
        "The ribbing on the front of the cover, laid out like a segmented skylight dome: the bearing boss is the hub, with spokes, a middle ring and an outer ring, all trimmed to a shallow dome. It stays inside the bolts, so a socket fits over every bolt head, and it prints upward from the cover plate with no support.")
    body, cover = uni(body, "Body Ribs"), uni(cover, "Cover Ribs")
    var("Housing Body", body, "PRINTED PART 1 (bill of materials item 1). Housing body: round ring and back wall, bearing A boss and its ribs, exhaust window, nozzle slot, four bolt lobes and the two skids. Prints on its back face.")
    var("Housing Cover", cover, "PRINTED PART 2 (bill of materials item 2). Cover: a flat disc with the bearing B boss, the dome ribbing round it (spokes and two rings), four bolt lobes and an ear that closes the nozzle slot and holds the nozzle down. Prints on its inner face.")
    log("housing")

    # ------------------------------------------------------------------------------------
    section("05 Nozzle",
            "05 NOZZLE. The one machined part: 6061 from square bar, three setups on a 3 axis mill. A "
            "1/4-18 NPT inlet, a feed bore, and a converging-diverging throat in a reduced nose. A half "
            "round notch across the top takes one housing bolt, which keys the nozzle in place.")
    half_bar, half_snout = half("Nozzle Bar Size"), half("Snout Size")
    var("Nozzle Blank", uni(box("Nozzle Shoulder X", neg(half_bar), sub(zj, half_bar), "Nozzle Inlet X", half_bar, add(zj, half_bar)),
                            box("Nozzle Exit X", neg(half_snout), sub(zj, half_snout), add("Nozzle Shoulder X", EPS), half_snout, add(zj, half_snout))),
        "Bar and nose before any holes.")
    plenum_cone = div(sub("Tap Drill Diameter", "Feed Bore Diameter"), mul(tan("Drill Point Half Angle"), 2.0))
    bores = [
        xcyl(sub("Nozzle Exit X", L(0.05)), add("Nozzle Exit X", L(0.002)), half("Exit Diameter"), zj),
        F(CONE, pt("Nozzle Exit X", Z0, zj), pt("Throat Start X", Z0, zj), half("Exit Diameter"), half("Throat Diameter")),
        xcyl(sub("Throat Start X", L(0.002)), add("Throat End X", L(0.002)), half("Throat Diameter"), zj),
        F(CONE, pt("Throat End X", Z0, zj), pt("Feed Start X", Z0, zj), half("Throat Diameter"), half("Feed Bore Diameter")),
        xcyl(sub("Feed Start X", L(0.002)), "Plenum Start X", half("Feed Bore Diameter"), zj),
        F(CONE, pt(sub("Plenum Start X", plenum_cone), Z0, zj), pt("Plenum Start X", Z0, zj), half("Feed Bore Diameter"), half("Tap Drill Diameter")),
        xcyl(sub("Plenum Start X", L(0.002)), add("Nozzle Inlet X", L(0.25)), half("Tap Drill Diameter"), zj),
    ]
    var("Nozzle Bore", uni(*bores), "The air passage from inlet to exit: tap drill hole, feed bore, converging cone, throat, diverging cone.")
    tools = ["Nozzle Bore", "Bolt Holes"]
    if DETAIL:
        var("Inlet Pitch", div(L(1.0), "Inlet Threads per Inch"), "Pitch of the NPT inlet thread.")
        depth = sub("Nozzle Inlet X", "X")                      # distance in from the inlet face
        r_n = sqrt(add(sq("Y"), sq(dz)))
        phase = add(mul(depth, div("Full Turn", "Inlet Pitch")), atan2(dz, "Y"))    # + makes it right-handed
        r_pitch = sub(half("Inlet Pitch Diameter"), mul(depth, "Inlet Taper"))
        surf = F(CLAMP, add(r_pitch, mul(asin(cos(phase)), div(mul("Inlet Pitch", 0.4330127), "Quarter Turn"))),
                 sub(sub(half("Inlet Pitch Diameter"), mul(depth, "Inlet Taper")), mul("Inlet Pitch", 0.4)),
                 add(sub(half("Inlet Pitch Diameter"), mul(depth, "Inlet Taper")), mul("Inlet Pitch", 0.4)))
        var("Inlet Thread Field", mul(sub(r_n, surf), "Half"),
            "1/4-18 NPT internal thread as a field: a right-hand 60 degree helix on a 1 in 32 taper, crests and roots cut flat.")
        var("Inlet Thread", R("Inlet Thread Field", "body"), "The thread space, as an unbounded body.")
        var("Inlet Thread Cut", inter("Inlet Thread", xcyl(sub("Nozzle Inlet X", "Inlet Thread Length"), add("Nozzle Inlet X", L(0.25)), L(0.34), zj)),
            "The thread space over the threaded length only.")
        tools.append("Inlet Thread Cut")
    var("Nozzle", subt("Nozzle Blank", *tools), "MACHINED PART. The nozzle. See docs/nozzle_drawing for the toleranced drawing.")
    log("nozzle")

    # ------------------------------------------------------------------------------------
    section("06 Exhaust Liner",
            "06 EXHAUST LINER. One printed part: a round acoustic liner bolted to the back of the housing. The "
            "exhaust comes through the window low in the housing back wall, runs up the gap between that wall "
            "and the liner, and leaves at the top. The liner is a perforated facesheet over a one-cell-deep "
            "Schwarz P core with a solid back, trimmed round and closed by a rim. Prints on its back face with "
            "no support.")
    var("Liner Solid", subt(uni(ycyl(Z0, Z0, neg("Liner Back Y"), neg(back), Ro),
                                inter("Bolt Lobes", slab(neg("Liner Back Y"), neg(back))),
                                box(mul(half("Rear Foot Width"), -1.0), neg("Liner Back Y"), add("Ground Z", "Rear Foot Gap"),
                                    half("Rear Foot Width"), sub("Skid Thickness", "Liner Back Y"), neg(Rl))),
                            ycyl(Z0, Z0, neg("Duct Back Y"), BIG, Rl),
                            box(mul(half("Outlet Width"), -1.0), neg("Duct Back Y"), Z0, half("Outlet Width"), BIG, BIG),
                            "Bolt Holes"),
        "Liner before the lattice is cut in: a round slab with four bolt lobes and the rear foot, the exhaust gap sunk into its front and the outlet cut through the rim at the top.")
    var("Liner Access Hole", ycyl(Z0, Z0, NBIG, BIG, half("Liner Access Hole Diameter")),
        "Hole on the shaft's axis through the whole liner, for the hex key that holds the shaft screw. The axis is the middle of a cell, so the hole runs down an open channel and takes the place of that cell's facesheet hole.")
    if DETAIL:
        var("Liner Core Region", ycyl(Z0, Z0, neg("Core Back Y"), neg("Core Front Y"), Rl), "The disc behind the facesheet that the lattice fills.")
        var("Cell Phase Rate", div("Full Turn", "Unit Cell Size"), "Lattice phase per inch.")
        var("Cell Origin Offset", mul("Unit Cell Size", 16.5), "Shift that puts a cell centre on the shaft axis and keeps the cell coordinate positive across the liner.")
        var("Corner Origin Offset", mul("Unit Cell Size", 16.0), "The same shift for the cell corners, half a cell away.")
        var("Phase U", mul(add("X", half("Unit Cell Size")), "Cell Phase Rate"), "Lattice phase along X. Half a turn at the shaft axis, which is a cell centre.")
        var("Phase W", mul(add("Z", half("Unit Cell Size")), "Cell Phase Rate"), "Lattice phase along Z.")
        var("Phase D", mul(sub(neg("Y"), "Core Front Y"), "Cell Phase Rate"), "Lattice phase through the depth, measured back from the facesheet.")
        var("Schwarz P Field", sub(add(add(cos("Phase U"), cos("Phase W")), cos("Phase D")), "TPMS Levelset"),
            "cos u + cos w + cos d - levelset. Negative in the endo network (cell centres), positive in the exo network (cell corners).")
        var("Schwarz P Wall Field", sub(mul(fabs(div("Schwarz P Field", fmax(sqrt(add(add(sq(sin("Phase U")), sq(sin("Phase W"))), sq(sin("Phase D")))), "Gradient Floor"))),
                                            div("Unit Cell Size", 6.2831853)), half("TPMS Wall Thickness")),
            "Distance to the lattice sheet: the field over its gradient, less half the wall. Negative inside the wall.")
        var("Schwarz P Lattice", R("Schwarz P Wall Field", "body"), "The unbounded lattice sheet.")
        var("Liner Core", inter("Schwarz P Lattice", "Liner Core Region"), "The lattice trimmed to the round core. The rim closes the cells it cuts.")
        var("Cell Local U", sub(mod(add("X", "Cell Origin Offset"), "Unit Cell Size"), half("Unit Cell Size")), "X distance from the centre of the cell a point is in.")
        var("Cell Local W", sub(mod(add("Z", "Cell Origin Offset"), "Unit Cell Size"), half("Unit Cell Size")), "Z distance from the centre of the cell a point is in.")
        var("Corner Local U", sub(mod(add("X", "Corner Origin Offset"), "Unit Cell Size"), half("Unit Cell Size")), "X distance from the nearest cell corner.")
        var("Corner Local W", sub(mod(add("Z", "Corner Origin Offset"), "Unit Cell Size"), half("Unit Cell Size")), "Z distance from the nearest cell corner.")
        var("Endo Hole Field", fmax(sub(sqrt(add(sq("Cell Local U"), sq("Cell Local W"))), half("Endo Hole Diameter")),
                                    sub(sqrt(add(sq(sub("X", "Cell Local U")), sq(sub("Z", "Cell Local W")))), "Perforated Radius")),
            "An endo hole on every cell centre that lies inside Perforated Radius. X minus the local coordinate is the cell centre, so a cell keeps or loses its whole hole.")
        var("Exo Hole Field", fmax(sub(sqrt(add(sq("Corner Local U"), sq("Corner Local W"))), half("Exo Hole Diameter")),
                                   sub(sqrt(add(sq(sub("X", "Corner Local U")), sq(sub("Z", "Corner Local W")))), "Perforated Radius")),
            "An exo hole on every cell corner that lies inside Perforated Radius.")
        var("Perforation Field", fmin("Endo Hole Field", "Exo Hole Field"),
            "Distance to the nearest hole edge. Built from the same cell coordinates as the lattice, so every hole opens into its own channel and none lands on a wall.")
        var("Perforation Pattern", R("Perforation Field", "body"), "The unbounded hole pattern.")
        var("Perforations", inter("Perforation Pattern", ycyl(Z0, Z0, mul(add("Core Front Y", EPS), -1.0), mul(sub("Duct Back Y", EPS), -1.0), Rl)),
            "The holes, cut only through the facesheet.")
        var("Exhaust Liner", subt(uni(subt("Liner Solid", "Liner Core Region"), "Liner Core"), "Perforations", "Liner Access Hole"),
            "PRINTED PART 4 (bill of materials item 4). Exhaust liner with the Schwarz P core, the perforated facesheet and the access hole for the hex key on the shaft's axis.")
    else:
        var("Exhaust Liner", subt("Liner Solid", "Liner Access Hole"), "PRINTED PART 4 (bill of materials item 4). Exhaust liner (lattice not cut in at this detail level).")
    log("liner")

    # ------------------------------------------------------------------------------------
    section("07 Hardware",
            "07 HARDWARE. Purchased parts, modelled so fits and wrench access can be checked: two R6-2Z ball "
            "bearings, the 3/8 shoulder screw that is the shaft, with the flat on its shoulder, its washers and hex nut, four "
            "1/4-20 bolts with washers and nuts that clamp cover, body and liner together (one bolt is "
            "modelled and patterned), and the push-to-connect fitting the air tube plugs into.")
    bax = "Bearing A Offset"
    bore_cut = ycyl(Z0, Z0, NBIG, BIG, half("Shaft Diameter"))
    if DETAIL:
        yc = mul(add(hw, half(BW)), -1.0)
        var("Bearing Races", subt(uni(subt(ycyl(Z0, Z0, neg(bax), neg(hw), half("Bearing Outer Diameter")), ycyl(Z0, Z0, NBIG, BIG, half("Bearing Outer Ring Bore"))),
                                      subt(ycyl(Z0, Z0, neg(bax), neg(hw), half("Bearing Inner Ring Diameter")), bore_cut)),
                                  F(TORUS, pt(Z0, yc, Z0), Q((0, 1, 0)), "Bearing Pitch Radius", mul("Bearing Ball Diameter", 0.52))),
            "Inner and outer rings of bearing A with the ball groove cut in both.")
        var("Bearing Balls", F(POLAR, F(SPH, pt("Bearing Pitch Radius", yc, Z0), half("Bearing Ball Diameter")),
                               div("Full Turn", R("Bearing Ball Count", "scalar")), "Bearing Ball Count", "Shaft Axis"), "The balls of bearing A.")
        shield = lambda y1, y2: subt(ycyl(Z0, Z0, y1, y2, add(half("Bearing Outer Ring Bore"), L(0.012))), ycyl(Z0, Z0, NBIG, BIG, add(half("Bearing Inner Ring Diameter"), L(0.006))))
        var("Bearing Shields", uni(shield(add(neg(bax), L(0.010)), add(neg(bax), L(0.022))), shield(sub(L(-0.022), hw), sub(L(-0.010), hw))),
            "The two metal shields of bearing A.")
        var("Bearing A", uni("Bearing Races", "Bearing Balls", "Bearing Shields"), "PURCHASED. Bearing A, R6-2Z, in the housing body.")
    else:
        var("Bearing A", subt(ycyl(Z0, Z0, neg(bax), neg(hw), half("Bearing Outer Diameter")), bore_cut), "PURCHASED. Bearing A, R6-2Z, as a plain ring.")
    var("Bearing B", F(MOVE, "Bearing A", vec(Z0, add("Bearing B Inner Y", bax), Z0)),
        "PURCHASED. Bearing B, in the cover: bearing A moved along the shaft.")
    TYPES["Bearing B"] = "implicit"
    var("Bearings", uni("Bearing A", "Bearing B"), "Both bearings.")

    def un_thread(u, v, axial, tpi, dia, name, what):
        """External unified thread about an axis parallel to Y, as a named field."""
        var(name + " Pitch", div(L(1.0), tpi), "Pitch of the %s." % what)
        p = name + " Pitch"
        phase = add(mul(axial, div("Full Turn", p)), atan2(v, u))      # + makes it right-handed
        surf = F(CLAMP, add(sub(half(dia), mul(p, 0.3247595)), mul(asin(cos(phase)), div(mul(p, 0.4330127), "Quarter Turn"))),
                 sub(half(dia), mul(p, 0.6134)), half(dia))
        var(name + " Field", mul(sub(sqrt(add(sq(u), sq(v))), surf), "Half"),
            "The %s as a field: a right-hand 60 degree helix with the crest and root cut flat (unified thread form). Negative inside the screw." % what)
        var(name + " Space", R(name + " Field", "body"), "That thread as an unbounded body: the screw is cut from it and the nut is cut by it.")
        return name + " Space"

    head_y = add(bax, "Screw Head Height")
    thread_end = add("Shoulder End Y", "Shaft Thread Length")
    shaft_thread = ycyl(Z0, Z0, sub("Shoulder End Y", EPS), thread_end, half("Shaft Thread Diameter"))
    head = ycyl(Z0, Z0, neg(head_y), neg(bax), half("Screw Head Diameter"))
    lock_y1 = add("Drive Pulley End Y", "Shaft Washer Thickness")
    var("Shaft Nut Start Y", add(lock_y1, "Shaft Lock Washer Thickness"), "Inner face of the shaft's hex nut, in front of the two washers.")
    nut_y1 = "Shaft Nut Start Y"
    var("Shaft Nut Hex Field", sub("Shaft Hex Radius", half("Shaft Nut Width")), "Field of a 1/2 in hexagon about the shaft axis. Negative inside.")
    var("Shaft Nut Hex", R("Shaft Nut Hex Field", "body"), "Unbounded 1/2 in hex prism on the shaft axis.")
    nut_blank = inter("Shaft Nut Hex", ycyl(Z0, Z0, nut_y1, add(nut_y1, "Shaft Nut Height"), "Shaft Nut Width"))
    if DETAIL:
        st = un_thread("X", "Z", "Y", "Shaft Threads per Inch", "Shaft Thread Diameter", "Shaft Thread", "5/16-18 shaft thread")
        shaft_thread = inter(st, shaft_thread)
        var("Hex Socket Field", sub("Shaft Hex Radius", half("Hex Socket Size")), "Field of a 3/16 in hexagon about the shaft axis. Negative inside.")
        var("Hex Socket Prism", R("Hex Socket Field", "body"), "Unbounded 3/16 in hex prism on the shaft axis.")
        var("Hex Socket", inter("Hex Socket Prism",
                                ycyl(Z0, Z0, sub(neg(head_y), EPS), add(neg(head_y), "Hex Socket Depth"), "Hex Socket Size")),
            "The 3/16 hex socket in the screw head.")
        head = subt(head, "Hex Socket")
        nut_cut = st
    else:
        nut_cut = ycyl(Z0, Z0, NBIG, BIG, half("Shaft Thread Diameter"))
    var("Shaft Flat", box(NBIG, "Shaft Flat Start Y", "Shaft Flat Offset", BIG, "Shoulder End Y", BIG),
        "The flat on the shoulder of the shaft screw, as the block of metal filed or milled away: from the thread end of the shoulder back to the front of the rotor's hub.")
    var("Shaft Screw", subt(uni(head, ycyl(Z0, Z0, sub(neg(bax), EPS), "Shoulder End Y", half("Shaft Diameter")), shaft_thread), "Shaft Flat"),
        "PURCHASED, then one flat cut on it. The shaft: a 3/8 in shoulder screw, 5/16-18 thread. Head against bearing A, shoulder through both bearings, the rotor and the drive pulley. The flat is what turns the drive pulley: the rotor's land pushes on it and it pushes on the pulley's.")
    washer_bore = ycyl(Z0, Z0, NBIG, BIG, add(half("Shaft Thread Diameter"), L(0.008)))
    var("Shaft Washer", subt(ycyl(Z0, Z0, "Drive Pulley End Y", lock_y1, half("Shaft Washer Diameter")), ycyl(Z0, Z0, NBIG, BIG, add(half("Shaft Thread Diameter"), L(0.016)))),
        "PURCHASED. 5/16 SAE flat washer (11/16 in outside) on the front face of the drive pulley.")
    var("Shaft Lock Washer", subt(ycyl(Z0, Z0, lock_y1, nut_y1, half("Shaft Lock Washer Diameter")), washer_bore,
                                  box(Z0, lock_y1, L(-0.02), BIG, nut_y1, L(0.02))),
        "PURCHASED. 5/16 split lock washer under the hex nut, shown flattened. It keeps the clamp on the rotor and the pulley as the printed plastic relaxes.")
    var("Shaft Nut", subt(nut_blank, nut_cut),
        "PURCHASED. Standard 5/16-18 hex nut. It clamps bearing, rotor, bearing and drive pulley against the screw head, which fixes them along the shaft. It does not have to carry the torque: the flat on the shaft does.")

    bx, bz = neg("Bolt X"), neg("Bolt Z")
    head_seat, nut_seat = "Bolt Head Seat Y", "Bolt Nut Seat Y"
    u_b, v_b = add("X", "Bolt X"), add("Z", "Bolt Z")
    var("Bolt Hex Radius", fmax(fabs(u_b), add(mul(fabs(u_b), "Half"), mul(fabs(v_b), "Hex Factor"))),
        "Hexagon distance about the axis of the first bolt (lower, -X).")
    var("Bolt Hex Field", sub("Bolt Hex Radius", half("Bolt Head Width")), "Field of a 7/16 in hexagon about the first bolt axis. Negative inside.")
    var("Bolt Hex Prism", R("Bolt Hex Field", "body"), "Unbounded 7/16 in hex prism on the first bolt axis: the bolt head and the nut are cut from it.")
    var("Bolt End Y", sub(head_seat, "Bolt Length"), "Y of the threaded end of the bolts, behind the nut.")
    thread_start = add("Bolt End Y", "Bolt Thread Length")
    shank = ycyl(bx, bz, thread_start if DETAIL else "Bolt End Y", add(head_seat, EPS), half("Bolt Diameter"))
    bolt_parts = [inter("Bolt Hex Prism", ycyl(bx, bz, head_seat, add(head_seat, "Bolt Head Height"), "Bolt Head Width")), shank]
    if DETAIL:
        bt = un_thread(u_b, v_b, "Y", "Bolt Threads per Inch", "Bolt Diameter", "Bolt Thread", "1/4-20 bolt thread")
        bolt_parts.append(inter(bt, ycyl(bx, bz, "Bolt End Y", add(thread_start, EPS), half("Bolt Diameter"))))
        hole = bt
    else:
        hole = ycyl(bx, bz, NBIG, BIG, half("Bolt Diameter"))
    washer = lambda y1, y2: subt(ycyl(bx, bz, y1, y2, half("Washer Outer Diameter")), ycyl(bx, bz, NBIG, BIG, add(half("Bolt Diameter"), L(0.016))))
    var("Bolt", uni(*bolt_parts), "PURCHASED. One 1/4-20 hex head cap screw: head on the front of the cover, thread behind the liner.")
    var("Bolt Washers", uni(washer("Cover Front Y", head_seat), washer(neg(nut_seat), neg("Liner Back Y"))),
        "PURCHASED. The two 1/4 SAE flat washers of one bolt: under the head and under the nut.")
    var("Bolt Nut", subt(inter("Bolt Hex Prism", ycyl(bx, bz, mul(add(nut_seat, "Nut Height"), -1.0), neg(nut_seat), "Bolt Head Width")), hole),
        "PURCHASED. One 1/4-20 nylon-insert lock nut (modelled as its hex), on the flat back of the liner where a wrench or socket reaches it.")
    var("Bolt Set", uni("Bolt", "Bolt Washers", "Bolt Nut"), "One bolt with its washers and nut, at the lower -X position.")
    var("Fasteners", F(ARRAY, "Bolt Set", Q((2, 1, 2)), vec(twice("Bolt X"), Z0, twice("Bolt Z"))),
        "All four bolts with their washers and nuts. The lower +X one passes through the notch in the nozzle and keys it.")
    # the air fitting: a push-to-connect straight connector, 1/4 in tube to 1/4 NPT male
    var("Fitting Hex Field", sub(fmax(fabs("Y"), add(mul(fabs("Y"), "Half"), mul(fabs(dz), "Hex Factor"))), half("Fitting Hex Width")),
        "Field of a hexagon about the jet axis. Negative inside.")
    var("Fitting Hex Prism", R("Fitting Hex Field", "body"), "Unbounded hex prism on the jet axis.")
    var("Fitting Thread Radius", sub(sub(half("Inlet Pitch Diameter"), div(L(0.4), "Inlet Threads per Inch")), L(0.004)),
        "Radius of the fitting's thread at the inlet face, drawn as a plain taper just inside the nozzle's thread.")
    fit_hex_x = add("Nozzle Inlet X", "Fitting Hex Length")
    fit_body_x = add(fit_hex_x, "Fitting Body Length")
    var("Air Fitting", subt(uni(F(CONE, pt(sub("Nozzle Inlet X", L(0.36)), Z0, zj), pt(add("Nozzle Inlet X", EPS), Z0, zj),
                                  sub("Fitting Thread Radius", mul(L(0.36), "Inlet Taper")), "Fitting Thread Radius"),
                                inter("Fitting Hex Prism", box("Nozzle Inlet X", NBIG, NBIG, fit_hex_x, BIG, BIG)),
                                xcyl(sub(fit_hex_x, EPS), fit_body_x, half("Fitting Body Diameter"), zj),
                                xcyl(sub(fit_body_x, EPS), "Fitting End X", half("Fitting Collar Diameter"), zj)),
                            xcyl(sub("Nozzle Inlet X", L(0.40)), BIG, half("Tube Bore Diameter"), zj),
                            xcyl(add("Nozzle Inlet X", L(0.10)), BIG, half("Tube Outside Diameter"), zj)),
        "PURCHASED. Push-to-connect fitting, 1/4 in tube to 1/4 NPT male, screwed into the nozzle. The organisers' tube pushes into it.")
    var("Air Tube", subt(xcyl(add("Nozzle Inlet X", L(0.10)), add("Fitting End X", "Tube Stub Length"), half("Tube Outside Diameter"), zj),
                         xcyl(NBIG, BIG, half("Tube Bore Diameter"), zj)),
        "REFERENCE. The first inches of the 1/4 in air tube from the organisers' manifold, pushed home in the fitting.")
    log("hardware")

    # ------------------------------------------------------------------------------------
    section("08 Belt Drive",
            "08 BELT DRIVE. The motor turns the organisers' generator (a Baldor CDP3450) through a flat "
            "belt, because the turbine is at its best several times faster than the generator may run. Two "
            "printed pulleys and one purchased belt: a small pulley in front of the cover, turned by the "
            "flat on the shaft screw, and a large crowned one keyed to the generator's 5/8 in shaft and held "
            "by two set screws. Both have a flange each side of the belt, so it cannot run off either. The "
            "belt drives by friction, so it is fitted tight; under an overload it slips. The generator, its "
            "shaft and its key are reference bodies, drawn to Baldor's drawing 34LY5990: they are the "
            "organisers' and are here to check the fit.")
    gx, gz = "Generator X", "Generator Z"
    r1o, r2o = "Drive Pulley Outer Radius", "Generator Pulley Outer Radius"

    def gcyl(y1, y2, r):
        """Cylinder along Y on the generator's axis."""
        return F(CYL, pt(gx, y1, gz), pt(gx, y2, gz), r)

    var("Generator Axis", F(AXIS, pt(gx, Z0, gz), Q((0, 1, 0))), "The axis of the generator's shaft, parallel to the motor's.")
    # where the two free spans of the belt leave the pulleys
    up, lo_ = ("Upper Span Normal X", "Upper Span Normal Z"), ("Lower Span Normal X", "Lower Span Normal Z")
    var("Upper Span Plane", F(PLANE, pt(mul(r1o, up[0]), Z0, mul(r1o, up[1])), vec(up[0], 0.0, up[1])),
        "Plane of the inside face of the belt's upper span: it touches the faces of both pulleys.")
    var("Lower Span Plane", F(PLANE, pt(mul(r1o, lo_[0]), Z0, mul(r1o, lo_[1])), vec(lo_[0], 0.0, lo_[1])),
        "Plane of the inside face of the belt's lower span.")
    var("Span Start Plane", F(PLANE, pt(mul(r1o, up[0]), Z0, mul(r1o, up[1])), vec("Belt Axis X", 0.0, "Belt Axis Z")),
        "Plane across the belt where both spans leave the drive pulley. The belt is wrapped on the pulley behind it and runs free in front of it.")
    var("Span End Plane", F(PLANE, pt(add(gx, mul(r2o, up[0])), Z0, add(gz, mul(r2o, up[1]))), vec("Belt Axis X", 0.0, "Belt Axis Z")),
        "Plane across the belt where both spans reach the generator pulley.")
    var("Under Upper Span", R("Upper Span Plane", "body"), "Everything on the pulleys' side of the upper span.")
    var("Over Lower Span", R("Lower Span Plane", "body"), "Everything on the pulleys' side of the lower span.")
    var("Before Span End", R("Span End Plane", "body"), "Everything short of where the spans reach the generator pulley.")
    var("Span Start Plane Reversed", F(PLANE, pt(mul(r1o, up[0]), Z0, mul(r1o, up[1])), vec(mul("Belt Axis X", -1.0), 0.0, mul("Belt Axis Z", -1.0))),
        "The span start plane facing the other way.")
    var("After Span Start", R("Span Start Plane Reversed", "body"), "Everything beyond where the spans leave the drive pulley.")
    var("Belt Land Outline", uni(ycyl(Z0, Z0, NBIG, BIG, r1o), gcyl(NBIG, BIG, r2o), inter("Under Upper Span", "Over Lower Span", "After Span Start", "Before Span End")),
        "The shape the inside of the belt follows: the faces of the two pulleys, joined by the two spans. Unbounded along the shafts.")
    var("Belt Land Distance", R("Belt Land Outline", "scalar field"), "Distance outside that outline, as a field.")
    var("Belt Band Field", fmax(neg("Belt Land Distance"), sub("Belt Land Distance", "Belt Thickness")),
        "Field of the belt: the layer one belt thickness deep on the outline. Negative inside.")
    var("Belt Band Unbounded", R("Belt Band Field", "body"), "The belt, unbounded along the shafts.")
    belt_slab = slab("Belt Back Y", "Belt Front Y")
    bore_1 = ycyl(Z0, Z0, NBIG, BIG, "Shaft Bore Radius")
    var("Pulley Land Lead Plane", F(PLANE, pt(Z0, "Pulley Land End Y", "Shaft Bore Radius"), vec(0.0, 1.0, -1.0)),
        "Plane at 45 degrees through the bore's wall where the drive pulley's land ends, near its front face.")
    var("Pulley Land Lead", R("Pulley Land Lead Plane", "body"), "Everything behind that plane. It turns the front end of the land into a 45 degree ramp: the pulley prints on its front face, so this is the end the land starts at as it prints.")
    var("Drive Pulley Land", inter("Above Shaft Flat", ycyl(Z0, Z0, "Bearing B Outer Y", "Pulley Land End Y", add("Shaft Bore Radius", EPS)), "Pulley Land Lead"),
        "The land in the drive pulley's bore: the part of the bore above the shaft's flat, from the end of the neck to just short of the front face. It sits on the flat, so the pulley cannot turn on the shaft.")
    drive_parts = [ycyl(Z0, Z0, "Bearing B Outer Y", add("Drive Pulley Flange Y", EPS), "Hub Boss Radius"),
                   ycyl(Z0, Z0, "Drive Pulley Flange Y", add("Drive Pulley Flange Y", "Pulley Flange Thickness"), "Drive Pulley Flange Radius"),
                   F(CONE, pt(Z0, add("Drive Pulley Flange Y", "Pulley Flange Thickness"), Z0), pt(Z0, "Drive Pulley Face Y", Z0), "Drive Pulley Flange Radius", r1o),
                   ycyl(Z0, Z0, sub("Drive Pulley Face Y", EPS), add("Drive Pulley Face End Y", EPS), r1o),
                   ycyl(Z0, Z0, "Drive Pulley Face End Y", "Drive Pulley End Y", "Drive Pulley Flange Radius")]
    # The generator pulley's face is crowned: largest at the middle of the belt, smaller by the crown height at the two
    # edges of the face, where the flanges stand. The drop grows as the square of the distance from the belt's middle.
    var("Generator Axis Distance", sqrt(add(sq(sub("X", gx)), sq(sub("Z", gz)))), "Distance from the generator's axis, as a field.")
    var("Crown Half Width", half("Pulley Face Width"), "Distance from the middle of the belt to each edge of the generator pulley's face.")
    var("Generator Pulley Crown Field", add(sub("Generator Axis Distance", r2o), mul(sq(div(sub("Y", "Belt Plane Y"), "Crown Half Width")), "Pulley Crown Height")),
        "Field of the crowned face of the generator pulley, unbounded along its shaft. Negative inside.")
    var("Generator Pulley Crown", R("Generator Pulley Crown Field", "body"), "Everything inside the crowned face.")
    cone_end = add("Generator Pulley Face End Y", "Pulley Flange Height")
    var("Generator Pulley Flanges", uni(gcyl("Generator Pulley Back Y", add("Generator Pulley Face Y", EPS), "Generator Pulley Flange Radius"),
                                        F(CONE, pt(gx, "Generator Pulley Face End Y", gz), pt(gx, cone_end, gz), "Generator Pulley Edge Radius", "Generator Pulley Flange Radius"),
                                        gcyl(sub(cone_end, EPS), "Generator Pulley Front Y", "Generator Pulley Flange Radius")),
        "The two flanges of the generator pulley, as solid discs: a plain one at the back, which lies on the printer's bed, and one at the front with a 45 degree cone under it, which prints without support.")
    rim = subt(uni(inter("Generator Pulley Crown", slab("Generator Pulley Back Y", "Generator Pulley Front Y")), "Generator Pulley Flanges"),
               gcyl(NBIG, BIG, "Generator Pulley Rim Inner Radius"))
    key_half = half(add("Generator Key Size", "Pulley Bore Clearance"))
    hole_r = sub(mul(sub("Generator Pulley Rim Inner Radius", "Pulley Hub Radius"), 0.5), "Lightening Hole Margin")
    hole_at = mul(add("Generator Pulley Rim Inner Radius", "Pulley Hub Radius"), 0.5)
    var("Lightening Holes", F(POLAR, F(CYL, pt(add(gx, hole_at), NBIG, gz), pt(add(gx, hole_at), BIG, gz), hole_r),
                              div("Full Turn", R("Lightening Hole Count", "scalar")), "Lightening Hole Count", "Generator Axis"),
        "Round holes through the web of the generator pulley, patterned about its axis.")
    pocket_half = add(half("Bolt Head Width"), "Print Clearance")
    big_cuts = ["Lightening Holes",
                gcyl(NBIG, BIG, half(add("Generator Shaft Diameter", "Pulley Bore Clearance"))),
                # keyway: over the key, on the upper side of the shaft
                box(sub(gx, key_half), NBIG, gz, add(gx, key_half), BIG, add(gz, add("Key Top Radius", "Pulley Bore Clearance"))),
                # the first set screw's hole, straight up from the key through the hub
                F(CYL, pt(gx, "Set Screw Y", gz), pt(gx, "Set Screw Y", add(gz, add("Pulley Hub Radius", EPS))), half("Bolt Hole Diameter")),
                # pocket for its captive nut: it slides in from the front end of the hub
                box(sub(gx, pocket_half), sub("Set Screw Y", "Nut Pocket Back Reach"), add(gz, "Nut Pocket Radius"),
                    add(gx, pocket_half), BIG, add(gz, add("Nut Pocket Radius", add("Nut Height", "Nut Pocket Clearance")))),
                # the second set screw, a quarter turn round on the -X side: its hole from the shaft out through the hub,
                F(CYL, pt(gx, "Set Screw Y", gz), pt(sub(gx, add("Pulley Hub Radius", EPS)), "Set Screw Y", gz), half("Bolt Hole Diameter")),
                # the pocket for its nut, nearer the shaft because there is no key under it,
                box(sub(gx, add("Second Nut Pocket Radius", add("Nut Height", "Nut Pocket Clearance"))), sub("Set Screw Y", "Nut Pocket Back Reach"), sub(gz, pocket_half),
                    sub(gx, "Second Nut Pocket Radius"), BIG, add(gz, pocket_half)),
                # and the flat on the hub that its head comes down toward
                box(NBIG, "Generator Pulley Front Y", NBIG, sub(gx, "Hub Flat Radius"), BIG, BIG)]
    big_parts = [rim, gcyl("Generator Pulley Back Y", add("Generator Pulley Back Y", "Pulley Web Thickness"), add("Generator Pulley Rim Inner Radius", EPS)),
                 gcyl("Generator Pulley Back Y", "Generator Pulley Hub End Y", "Pulley Hub Radius")]
    drive_cuts = [bore_1]
    var("Drive Pulley", uni(subt(uni(*drive_parts), *drive_cuts), "Drive Pulley Land"),
        "PRINTED PART 5 (bill of materials item 5). The drive pulley: a plain face between two flanges for the flat belt. Its neck reaches through the cover to the inner race of bearing B. The land in its bore sits on the flat of the shaft screw, which is what turns it; the nut's clamp only holds it in place along the shaft. The bore is printed to slide on and is not reamed. Prints on its front face: the back flange is coned so it needs no support.")
    var("Generator Pulley", subt(uni(*big_parts), *big_cuts),
        "PRINTED PART 6 (bill of materials item 6). The generator pulley: crowned rim between two flanges, web with lightening holes and a hub bored and keyed for the generator's 5/8 in shaft. The key carries the torque. Two 1/4-20 screws in captive lock nuts, a quarter turn apart, hold it on: one bears on the key, the other on the shaft. Prints on its back face: the front flange is coned so it needs no support.")
    var("Belt", inter("Belt Band Unbounded", belt_slab), "PURCHASED. The flat belt: 3/4 in wide and 1/16 in thick, an endless loop. It is drawn where it runs when it is tight: on the face of the drive pulley and on the crown of the generator pulley, between the flanges of both.")
    # the set screw and its nut, on the generator pulley's hub
    u_s, v_s = sub("X", gx), sub("Y", "Set Screw Y")
    var("Set Screw Hex Radius", fmax(fabs(u_s), add(mul(fabs(u_s), "Half"), mul(fabs(v_s), "Hex Factor"))), "Hexagon distance about the set screw's axis, which runs up from the generator's shaft.")
    var("Set Screw Hex Field", sub("Set Screw Hex Radius", half("Bolt Head Width")), "Field of a 7/16 in hexagon about the set screw's axis. Negative inside.")
    var("Set Screw Hex Prism", R("Set Screw Hex Field", "body"), "Unbounded 7/16 in hex prism on the set screw's axis.")
    var("Set Screw Seat Z", add(gz, add("Key Top Radius", "Set Screw Length")), "Z under the head of the set screw when its tip is tight on the key.")
    seat_z = "Set Screw Seat Z"
    screw_shank = F(CYL, pt(gx, "Set Screw Y", add(gz, "Key Top Radius")), pt(gx, "Set Screw Y", add(seat_z, EPS)), half("Bolt Diameter"))
    nut_hole = F(CYL, pt(gx, "Set Screw Y", NBIG), pt(gx, "Set Screw Y", BIG), half("Bolt Diameter"))
    if DETAIL:
        ss = un_thread(u_s, v_s, "Z", "Bolt Threads per Inch", "Bolt Diameter", "Set Screw Thread", "1/4-20 set screw thread")
        screw_shank = inter(ss, screw_shank)
        nut_hole = ss
    var("Set Screw", uni(inter("Set Screw Hex Prism", box(NBIG, NBIG, seat_z, BIG, BIG, add(seat_z, "Bolt Head Height"))), screw_shank),
        "PURCHASED. 1/4-20 x 3/4 hex head cap screw, the first of the generator pulley's two set screws. Its tip bears on the key; its head stands a little off the hub.")
    var("Set Screw Nut", subt(inter("Set Screw Hex Prism", box(NBIG, NBIG, add(gz, add("Nut Pocket Radius", half("Nut Pocket Clearance"))), BIG, BIG, add(gz, add("Nut Pocket Radius", add("Nut Height", half("Nut Pocket Clearance")))))), nut_hole),
        "PURCHASED. 1/4-20 nylon-insert lock nut, the same as the housing's, held in its pocket in the generator pulley's hub. The first set screw turns in it.")
    # the second set screw and its nut: the same parts a quarter turn round, along -X from the shaft
    u_2, v_2 = sub("Y", "Set Screw Y"), sub("Z", gz)
    var("Second Screw Hex Radius", fmax(fabs(v_2), add(mul(fabs(v_2), "Half"), mul(fabs(u_2), "Hex Factor"))),
        "Hexagon distance about the second set screw's axis, which runs along X from the generator's shaft. Its flats face up and down, against the two walls of the nut's pocket, and its corners point along the shaft, as the nut lies when it is slid in from the hub's end.")
    var("Second Screw Hex Field", sub("Second Screw Hex Radius", half("Bolt Head Width")), "Field of a 7/16 in hexagon about the second set screw's axis. Negative inside.")
    var("Second Screw Hex Prism", R("Second Screw Hex Field", "body"), "Unbounded 7/16 in hex prism on the second set screw's axis.")
    seat_x = sub(gx, "Second Screw Seat Radius")
    shank_2 = F(CYL, pt(sub(gx, half("Generator Shaft Diameter")), "Set Screw Y", gz), pt(sub(seat_x, EPS), "Set Screw Y", gz), half("Bolt Diameter"))
    nut_hole_2 = F(CYL, pt(NBIG, "Set Screw Y", gz), pt(BIG, "Set Screw Y", gz), half("Bolt Diameter"))
    if DETAIL:
        s2 = un_thread(u_2, v_2, "X", "Bolt Threads per Inch", "Bolt Diameter", "Second Screw Thread", "1/4-20 thread of the second set screw")
        shank_2 = inter(s2, shank_2)
        nut_hole_2 = s2
    var("Second Set Screw", uni(inter("Second Screw Hex Prism", box(sub(seat_x, "Bolt Head Height"), NBIG, NBIG, seat_x, BIG, BIG)), shank_2),
        "PURCHASED. 1/4-20 x 3/4 hex head cap screw, the second of the generator pulley's two set screws, a quarter turn from the first. Its tip bears on the shaft and takes up the play in the bore; its head stands a little off the flat on the hub.")
    nut2_x = sub(gx, add("Second Nut Pocket Radius", half("Nut Pocket Clearance")))
    var("Second Set Screw Nut", subt(inter("Second Screw Hex Prism", box(sub(nut2_x, "Nut Height"), NBIG, NBIG, nut2_x, BIG, BIG)), nut_hole_2),
        "PURCHASED. 1/4-20 nylon-insert lock nut, held in the second pocket in the generator pulley's hub. The second set screw turns in it.")
    # the organisers' generator, for reference
    var("Generator Shaft", uni(gcyl("Generator Face Y", "Generator Pulley Hub End Y", half("Generator Shaft Diameter")),
                               box(sub(gx, half("Generator Key Size")), sub(sub("Generator Pulley Hub End Y", "Generator Key Setback"), "Generator Key Length"), gz,
                                   add(gx, half("Generator Key Size")), sub("Generator Pulley Hub End Y", "Generator Key Setback"), add(gz, "Key Top Radius"))),
        "REFERENCE. The generator's shaft and key, as the organisers give them: 5/8 in diameter, 2.06 in long, 3/16 in square key.")
    base_y2 = sub("Generator Face Y", "Generator Base Setback")
    base_y1 = sub(base_y2, "Generator Base Length")
    fo, face_y = "Generator Face Hole Offset", "Generator Face Y"
    ear_y1 = sub(face_y, "Generator Face Hole Depth")
    face_span = vec(twice(fo), Z0, twice(fo))
    var("Generator Face Ears", F(ARRAY, F(CYL, pt(sub(gx, fo), ear_y1, sub(gz, fo)), pt(sub(gx, fo), face_y, sub(gz, fo)), "Generator Face Ear Radius"), Q((2, 1, 2)), face_span),
        "REFERENCE. The four ears of the generator's mounting face, one round each tapped hole.")
    var("Generator Face Holes", F(ARRAY, F(CYL, pt(sub(gx, fo), sub(ear_y1, EPS), sub(gz, fo)), pt(sub(gx, fo), add(face_y, EPS), sub(gz, fo)), L(0.15625)), Q((2, 1, 2)), face_span),
        "REFERENCE. The four 3/8-16 tapped holes of the mounting face, drawn at their 5/16 in tap drill size on the 5.88 in circle.")
    slot_x = sub(gx, half("Generator Foot Spacing"))
    slot_z1, slot_z2 = sub("Ground Z", EPS), add("Generator Base Top Z", EPS)
    foot_row = lambda setback: F(ARRAY, F(CYL, pt(slot_x, sub(face_y, setback), slot_z1), pt(slot_x, sub(face_y, setback), slot_z2), half("Generator Foot Slot Width")),
                                 Q((2, 1, 1)), vec("Generator Foot Spacing", Z0, Z0))
    var("Generator Foot Slots", uni(foot_row("Generator Foot Setback"), foot_row(add("Generator Foot Setback", "Generator Foot Pitch")),
                                    foot_row(add("Generator Foot Setback", "Generator Foot Second Pitch"))),
        "REFERENCE. The generator's mounting pattern: six slots in its base, in two rows 4.88 in apart, at 2.75, 5.75 and 6.75 in behind the mounting face. Whatever the generator is bolted to has to match these.")
    box_y = add("Generator Back Y", "Generator Box Setback")
    var("Generator Frame", subt(uni(gcyl("Generator Fan Cover Y", face_y, half("Generator Body Diameter")),
                                    gcyl("Generator Back Y", add("Generator Fan Cover Y", EPS), half("Generator Fan Cover Diameter")),
                                    gcyl(sub(face_y, EPS), add(face_y, "Generator Pilot Height"), half("Generator Pilot Diameter")),
                                    "Generator Face Ears",
                                    box(sub(gx, half("Generator Base Width")), base_y1, "Ground Z", add(gx, half("Generator Base Width")), base_y2, "Generator Base Top Z"),
                                    box(sub(gx, half("Generator Pedestal Width")), base_y1, "Ground Z", add(gx, half("Generator Pedestal Width")), base_y2, gz),
                                    box(sub(gx, half("Generator Box Size")), sub(box_y, half("Generator Box Size")), gz,
                                        add(gx, half("Generator Box Size")), add(box_y, half("Generator Box Size")), add(gz, "Generator Box Top"))),
                                "Generator Face Holes", "Generator Foot Slots",
                                # the hole in the mounting face the shaft comes out of
                                gcyl(ear_y1, add(add(face_y, "Generator Pilot Height"), EPS), add(half("Generator Shaft Diameter"), L(0.02)))),
        "REFERENCE. The generator's body to Baldor's drawing 34LY5990: body and fan cover at their two diameters and full length, the pilot and the four tapped ears of the mounting face, the base plate with its six mounting slots, and the lead box on top. The feet between the plate and the body are drawn as one block and the lead box as a plain one; neither is the real casting. It shows where the generator stands and that the housing, the skids and the pulley clear it.")
    var("Generator", uni("Generator Frame", "Generator Shaft"), "REFERENCE. The organisers' generator: frame, shaft and key.")
    log("belt drive")

    # ------------------------------------------------------------------------------------
    section("09 Design Checks",
            "09 DESIGN CHECKS. Rules that decide whether a set of parameters still goes together and still "
            "prints. Each Check block fails with a message that says what to change. All Design Checks Pass is "
            "the single answer.")
    var("Endo Neck Clear Radius", sub(mul(mul(div(acos(mul(sub(1.0, "TPMS Levelset"), 0.5)), "Full Turn"), "Unit Cell Size"), 1.4142136), half("TPMS Wall Thickness")),
        "Clear radius of the endo neck at the back of the facesheet, measured on the cell diagonal where it is tightest.")
    checks = [
        ("Stack", lambda: ge("Drive Pulley Neck Length", add(add("Bearing End Float", "End Wall Thickness"), L(0.03))),
         "The shoulder screw is too short: the neck of the drive pulley cannot reach through the cover to bearing B and leave the pulley clear of the bearing boss. Raise Shoulder Length to the next standard length."),
        ("Shaft Nut", lambda: ge(sub(add("Shoulder End Y", "Shaft Thread Length"), "Shaft Nut Start Y"), "Shaft Nut Height"),
         "The thread of the shaft screw does not reach right through the hex nut. Use thinner washers under it, or a shorter Clamp Gap."),
        ("Shaft Flat", lambda: all_of([le("Shaft Flat Start Y", sub("Rotor Land Start Y", L(0.05))),
                                       ge("Shaft Flat Start Y", neg(hw)),
                                       ge("Shaft Flat Offset", L(0.12)),
                                       ge("Shaft Flat Depth", L(0.03)),
                                       ge("Rotor Land Length", L(0.15)),
                                       le("Rotor Land Length", sub(sub("Rotor Width", "Web Thickness"), L(0.05))),
                                       ge(sub("Pulley Land End Y", "Bearing B Outer Y"), L(0.50)),
                                       le("Pulley Land End Y", sub("Shoulder End Y", L(0.05))),
                                       ge(sub("Shaft Bore Radius", half("Shaft Diameter")), L(0.002))]),
         "The flat on the shaft screw and the two lands that sit on it do not work out: the flat must reach 0.05 in behind the rotor's land (raise Shaft Flat Length) and stop before bearing A (lower it), be 0.03 in deep or more and leave 0.12 in to the axis; the rotor's land must be 0.15 in long or more and stay in the part of the hub that stands in the dish, 0.05 in clear of the web (lower Rotor Land Length); the pulley's land must be 0.5 in long or more; and the bores must be over 3/8 in."),
        ("Shaft Clearances", lambda: all_of([le("Shaft Washer Diameter", twice("Drive Pulley Flange Radius")),
                                             le("Shaft Lock Washer Diameter", "Shaft Washer Diameter"),
                                             ge(sub("Shaft Opening Diameter", twice("Hub Boss Radius")), L(0.15)),
                                             le("Hub Boss Radius", half("Bearing Inner Ring Diameter")),
                                             le("Relief Inner Radius", half("Bearing Outer Ring Bore")),
                                             ge("Relief Outer Radius", add(half("Bearing Outer Diameter"), L(0.02)))]),
         "Something on the shaft does not fit. Keep the flat washer inside the drive pulley's front face and the lock washer inside the flat washer, the shaft opening 0.15 in over the neck of the drive pulley, the hub boss inside the bearing inner ring, and the relief ring from inside the outer ring bore to 0.02 in past the bearing."),
        ("Side Clearance", lambda: F(AND, ge("Side Clearance", L(0.06)), le("Side Clearance", L(0.13))),
         "The gap beside the rotor, which follows from the nozzle bar size, is outside 0.06 to 0.13 in. Use the next standard Nozzle Bar Size or change Bucket Width."),
        ("Bearing Seats", lambda: ge(sub("Bearing A Offset", hc), mul(BW, 0.6)),
         "Less than 60% of bearing A sits inside its seat, because the chamber is wide. Use a smaller Nozzle Bar Size or the next Shoulder Length."),
        ("Bolt Clearance", lambda: all_of([ge("Bolt Circle Radius", add(add("Chamber Radius", half("Bolt Hole Diameter")), L(0.10))),
                                           ge(sub("Bolt Circle Radius", half("Bolt Hole Diameter")), add(Rl, L(0.05))),
                                           ge("Bolt Boss Radius", half("Washer Outer Diameter"))]),
         "A bolt hole is closer than 0.10 in to the chamber or 0.05 in to the liner core, or the bolt lobes are smaller than the washers. Raise Snout Length or Nozzle Block Length (they move the bolts outward), lower Wall Thickness, or raise Bolt Boss Radius."),
        ("Nozzle Key", lambda: ge(sub("Nozzle Block Length", "Plenum Depth"), L(0.55)),
         "The nozzle has less than 0.55 in of solid bar between its shoulder and the inlet plenum for the key notch. Raise Nozzle Block Length."),
        ("Bolt Length", lambda: F(AND, ge("Bolt Length", add(add("Bolt Grip", "Nut Height"), L(0.10))), le(sub("Bolt Length", "Bolt Thread Length"), "Bolt Grip")),
         "Bolt Length does not suit the clamped thickness of cover, body and liner: the bolt must pass the nut by two threads and its thread must start before the nut."),
        ("Nozzle Seat", lambda: ge("Nozzle Shoulder X", add(sqrt(sub(sq("Chamber Radius"), sq("Bolt Z"))), L(0.08))),
         "The nozzle shoulder has less than 0.08 in of housing wall to seat on. Raise Snout Length."),
        ("Exhaust Window", lambda: le(sqrt(sub(sq(Rc), sq("Exhaust Window Z"))), sub(sub("Bolt X", "Bolt Boss Radius"), L(0.10))),
         "The exhaust window reaches the lower bolt lobes. Lower Exhaust Window Height."),
        ("Exhaust Area", lambda: F(AND, ge(mul("Outlet Width", "Duct Gap"), mul(sq("Exit Diameter"), 15.708)),
                                   ge(mul(sqrt(sub(sq(Rl), sq("Exhaust Window Z"))), 2.0), "Outlet Width")),
         "The liner outlet is smaller than 20 nozzle exit areas, or the gap just above the exhaust window is narrower than the outlet. Either raises the pressure in the casing and costs power. Raise Duct Gap, Outlet Width or Exhaust Window Height."),
        ("Liner Outlet", lambda: le(half("Outlet Width"), sub(sub("Bolt X", "Bolt Boss Radius"), L(0.20))),
         "The liner outlet runs into the upper bolt lobes. Lower Outlet Width."),
        ("Head Clearance", lambda: ge(sub("Duct Gap", sub("Screw Head Height", "End Wall Thickness")), L(0.05)),
         "The shaft screw head is closer than 0.05 in to the liner facesheet. Raise Duct Gap."),
        ("Stand", lambda: all_of([ge(sub("Nozzle Boss Bottom Z", "Skid Top Z"), L(0.03)),
                                  ge("Clamp Pad Length", L(0.75)),
                                  ge("Skid Width", L(1.0)),
                                  ge("Skid Thickness", L(0.25)),
                                  ge(sub("Skid Gusset Top Z", "Skid Top Z"), L(0.20)),
                                  le(add("Skid Offset", sub("Skid Width", "Skid Nozzle Side Reach")), Ro),
                                  ge(sub(sub("Foot Slot Offset", "Skid Web Slot Side"), add(half("Foot Slot Travel"), half("Washer Outer Diameter"))), L(-0.005)),
                                  ge("Skid Web Thickness", L(0.25)),
                                  le("Skid Web Far Side", "Skid Nozzle Side Reach"),
                                  ge(sub(sub("Nozzle Shoulder X", "Nozzle Boss Wall"), add("Skid Offset", "Skid Web Far Side")), L(0.10)),
                                  ge(sub(sub(sub("Skid Width", "Skid Nozzle Side Reach"), "Foot Slot Offset"), add(half("Foot Slot Travel"), half("Foot Hole Diameter"))), L(0.10))]),
         "The stand does not work out: the nozzle boss or the cover's ear comes within 0.03 in of the top of the skid under it, or leaves less than 0.20 in for the gusset in front of the body (raise Ground Clearance, or lower Skid Thickness), the pad for a C-clamp is shorter than 0.75 in or narrower than 1 in, or the skid thinner than 0.25 in, a skid sticks out past the housing (lower Skid Width or Skid Offset), a washer on the hold-down screw would ride up the gusset (raise Foot Slot Offset or lower Skid Web Slot Side), a leg is thinner than 0.25 in, wider than the skid under it, or closer than 0.10 in to the block round the nozzle bar (lower Skid Web Thickness), or the slot is closer than 0.10 in to the skid's edge (raise Skid Width)."),
        ("Cover Ribbing", lambda: all_of([ge(sub(sub("Cover Middle Ring Radius", rib_half), "Bearing Boss Radius"), L(0.40)),
                                          ge(sub(sub("Cover Rib Outer Radius", "Stiffening Rib Thickness"), add("Cover Middle Ring Radius", rib_half)), L(0.40)),
                                          ge("Cover Rim Rib Height", L(0.04)),
                                          ge("Cover Dome Drop", L(0.02)),
                                          ge(sub(sub("Bolt Circle Radius", "Cover Rib Outer Radius"), half("Washer Outer Diameter")), L(0.05)),
                                          le("Cover Rib Outer Radius", sub(Ro, L(0.05)))]),
         "The cover's ribbing does not work out: its rings are closer than 0.40 in to each other or to the bearing boss (change Cover Middle Ring Ratio), it is lower than 0.04 in at the outer ring or no lower there than at the boss (change Cover Rim Rib Height), or its outer ring comes within 0.05 in of a bolt's washer or of the cover's edge."),
        ("Rotor Web", lambda: ge("Web Thickness", mul("Rotor Width", N["web_min_ratio"])),
         "The web is thinner than %.2f of the rotor's width. It lies on one face, so a thin web lets the rim roll over as the wheel spins and the bucket tips reach the back wall at the free-run speed. Raise Web Thickness." % N["web_min_ratio"]),
        ("Liner Access", lambda: all_of([ge("Liner Access Hole Diameter", add(mul("Hex Socket Size", 1.1547), L(0.03))),
                                         le("Liner Access Hole Diameter", sub("Unit Cell Size", twice("TPMS Wall Thickness")))]),
         "The hex key's hole through the liner is smaller than the key across its corners plus 0.03 in, or wider than one cell of the lattice."),
        ("Printer Fit", lambda: le("Largest Print Size", "Printer Bed Size"),
         "The housing body is larger than the printer bed. Lower Pitch Radius or raise Printer Bed Size for a larger printer."),
        ("Rim", lambda: ge(sub(sub("Pitch Radius", "Cup Semi Axis Long"), "Web Radius"), "Minimum Printable Wall"),
         "The cups cut through the rim into the lightening dish. Raise Rim Thickness."),
        ("Bucket Spacing", lambda: le(add("Bucket Thickness", L(0.08)), mul(sub("Pitch Radius", "Bucket Half Length"), div(6.2831853, R("Bucket Count", "scalar")))),
         "Buckets are closer than 0.08 in at the root. Lower Bucket Count or raise Pitch Radius."),
        ("Printable Walls", lambda: all_of([ge("Bucket Lip Thickness", "Minimum Printable Wall"), ge(mul("TPMS Wall Thickness", 0.95), "Minimum Printable Wall"),
                                            ge("Facesheet Thickness", "Minimum Printable Wall"), ge("Backplate Thickness", twice("Minimum Printable Wall")),
                                            ge("End Wall Thickness", twice("Minimum Printable Wall")), ge("Liner Rim Thickness", twice("Minimum Printable Wall")),
                                            ge("Splitter Thickness", L(0.02)),
                                            le("Web Thickness", "Rotor Width")]),
         "A wall is thinner than the printer makes it (bucket lip, lattice wall, facesheet, liner back or rim, housing end wall), the land between the two cups of a bucket is under 0.02 in, or the web is thicker than the rotor."),
        ("Liner Holes", lambda: all_of([ge("Endo Hole Diameter", "Minimum Printable Hole"), ge("Exo Hole Diameter", "Minimum Printable Hole"),
                                        ge("Endo Neck Clear Radius", add(half("Endo Hole Diameter"), "Hole Edge Clearance")),
                                        ge(sub(sub(mul("Unit Cell Size", 0.7071068), half("Endo Hole Diameter")), half("Exo Hole Diameter")), "Minimum Printable Wall")]),
         "A facesheet hole is too small to print, does not fit inside its channel opening, or leaves too little facesheet between holes. Lower the hole diameter or raise Unit Cell Size."),
        ("Drive Pulley", lambda: F(AND, ge(sub("Drive Pulley Outer Radius", half("Shaft Diameter")), L(0.25)),
                                   ge(sub("Pulley Flange Height", "Belt Thickness"), L(0.03))),
         "There is less than 0.25 in of plastic between the face of the drive pulley and its bore (raise Drive Pulley Diameter), or its flanges stand less than 0.03 in above the belt (raise Pulley Flange Height)."),
        ("Belt Length", lambda: le(fabs(sub(add(add(mul(twice("Centre Distance"), cos("Belt Lean")),
                                                    mul(add("Drive Pulley Pitch Radius", "Generator Pulley Pitch Radius"), 3.14159265)),
                                                mul(mul(sub("Generator Pulley Pitch Radius", "Drive Pulley Pitch Radius"), div("Belt Lean", "Full Turn")), 12.5663706)),
                                            "Belt Length")), L(0.02)),
         "Centre Distance does not suit Belt Length and the two pulleys: the belt would be slack or far too tight. Work the distance out again (model/make_design.py does)."),
        ("Belt Clearance", lambda: all_of([ge(sub("Belt Back Y", "Pulley Face Margin"), add(add("Bolt Head Seat Y", "Bolt Head Height"), L(0.05))),
                                           ge("Centre Distance", add(add(Ro, "Generator Frame Radius"), L(0.30))),
                                           ge("Centre Distance", add(add(Ro, "Generator Pulley Flange Radius"), L(0.30))),
                                           ge(sub(mul("Generator X", -1.0), half("Generator Base Width")), add(add("Skid Offset", sub("Skid Width", "Skid Nozzle Side Reach")), L(0.30))),
                                           ge(sub(mul("Generator X", -1.0), "Generator Pulley Flange Radius"), add(add("Skid Offset", sub("Skid Width", "Skid Nozzle Side Reach")), L(0.50))),
                                           ge(sub("Generator Pulley Back Y", add("Generator Face Y", "Generator Pilot Height")), L(0.10))]),
         "The belt would rub on the heads of the cover bolts, the generator's body or its pulley's flanges are closer than 0.30 in to the housing, its base is closer than 0.30 in to the skid beside it, its pulley hangs over that skid's clamp pad, or the pulley's back face is closer than 0.10 in to the pilot on the generator's mounting face. Raise Pulley Running Gap, or use the next Belt Length up."),
        ("Generator Pulley", lambda: all_of([ge(sub("Pulley Hub Radius", add("Nut Pocket Radius", "Nut Height")), L(0.18)),
                                             ge(sub("Hub Flat Radius", add(add("Second Nut Pocket Radius", "Nut Height"), "Nut Pocket Clearance")), L(0.15)),
                                             ge(sub("Second Screw Seat Radius", "Hub Flat Radius"), L(0.05)),
                                             ge(sub(add("Key Top Radius", "Set Screw Length"), "Pulley Hub Radius"), L(0.05)),
                                             ge(sub("Generator Pulley Rim Inner Radius", "Pulley Hub Radius"), L(0.50)),
                                             le(sub("Generator Pulley Hub End Y", "Generator Pulley Back Y"), sub("Generator Shaft Length", L(0.30))),
                                             ge(half("Pulley Hub Extension"), L(0.36)),
                                             ge(sub("Pulley Flange Height", add("Belt Thickness", mul("Pulley Crown Height", sub(1.0, sq(div("Belt Width", "Pulley Face Width")))))), L(0.03)),
                                             ge(sub("Generator Shaft Height", "Generator Pulley Flange Radius"), L(0.15)),
                                             le(twice("Generator Pulley Flange Radius"), "Printer Bed Size")]),
         "The generator pulley does not work out: too little hub outside a captive nut (raise Pulley Hub Radius, or lower Set Screw Flat Depth), a set screw whose head would meet the hub before its tip is tight (raise Set Screw Flat Depth, or use a longer Set Screw Length), no room for lightening holes, a hub longer than the generator's shaft, set screws too close to the front flange for a socket (raise Pulley Hub Extension to 0.72 in or more), flanges that stand less than 0.03 in above the edges of the belt (raise Pulley Flange Height) or come within 0.15 in of the surface the generator stands on, or a pulley larger than the printer bed (lower Generator Pulley Diameter)."),
    ]
    for name, cond, msg in checks:
        var("Check " + name, F(VALID, cond(), Q(msg), "Check Message Type"), "Fails with a message when this rule is broken.")
    var("All Design Checks Pass", all_of([c() for _, c, _ in checks]), "True when every rule above holds.")
    nb.move_block("Check Message Type", "Endo Neck Clear Radius", True)
    log("checks")

    # ------------------------------------------------------------------------------------
    section("10 Visualization",
            "10 VISUALIZATION. The only bodies meant to be shown. Thirteen coloured groups make the assembly. "
            "The nine that are the motor itself are shown; the belt, the generator's pulley, its two screws and "
            "the generator are here to switch on when the whole drive is wanted. The same groups are cut "
            "by a section plane, and the parts are spread along the shaft in the order of assembly for the "
            "exploded view. Show one set at a time. Construction bodies in the other sections stay hidden "
            "so the file stays light.")
    SHOWN = ("Housing Body", "Cover", "Rotor", "Exhaust Liner", "Nozzle", "Shaft and Bearings", "Fasteners", "Drive Pulley", "Air Fitting")
    groups = [
        ("Housing Body", R("Housing Body")),
        ("Cover", R("Housing Cover")),
        ("Rotor", R("Rotor")),
        ("Exhaust Liner", R("Exhaust Liner")),
        ("Nozzle", R("Nozzle")),
        ("Shaft and Bearings", uni("Bearings", "Shaft Screw", "Shaft Washer", "Shaft Lock Washer", "Shaft Nut")),
        ("Fasteners", R("Fasteners")),
        ("Drive Pulley", R("Drive Pulley")),
        ("Generator Pulley", R("Generator Pulley")),
        ("Pulley Screw", uni("Set Screw", "Set Screw Nut", "Second Set Screw", "Second Set Screw Nut")),
        ("Belt", R("Belt")),
        ("Air Fitting", uni("Air Fitting", "Air Tube")),
        ("Generator", R("Generator")),
    ]
    for g, expr in groups:
        var("View " + g, expr, "Assembly view: %s." % g.lower(), show=g in SHOWN)
    var("Section Plane", F(PLANE, pt(Z0, "Section Offset", Z0), Q((0.0, 1.0, 0.0))),
        "The cutting plane. Its normal is +Y by default (a cut through the jet); set it to (1, 0, 0) to cut through the shaft instead.")
    var("Section Keep", R("Section Plane", "body"), "The half of space that is kept: behind the plane.")
    for g, _ in groups:
        var("Section " + g, inter("View " + g, "Section Keep"), "Section view: %s." % g.lower())
    # The exploded view is laid out along the shaft in the order of assembly, so the shaft
    # parts are split up: the screw comes in from the back, bearing A sits in the body,
    # bearing B goes on in front of the rotor, then the cover, the drive pulley, and the
    # washers and the hex nut that clamp the stack. The belt, the generator pulley and
    # the generator move out with the drive pulley so the belt stays on it.
    exploded = [
        ("Exhaust Liner", R("View Exhaust Liner"), (0.0, -1.3, 0.0)),
        ("Shaft Screw", R("Shaft Screw"), (0.0, -4.2, 0.0)),
        ("Housing Body", R("View Housing Body"), (0.0, 0.0, 0.0)),
        ("Nozzle", R("View Nozzle"), (1.2, 0.0, 0.0)),
        ("Air Fitting", R("View Air Fitting"), (2.4, 0.0, 0.0)),
        ("Bearing A", R("Bearing A"), (0.0, 0.9, 0.0)),
        ("Rotor", R("View Rotor"), (0.0, 1.9, 0.0)),
        ("Bearing B", R("Bearing B"), (0.0, 2.9, 0.0)),
        ("Cover", R("View Cover"), (0.0, 4.2, 0.0)),
        ("Drive Pulley", R("View Drive Pulley"), (0.0, 5.6, 0.0)),
        ("Shaft Front", uni("Shaft Washer", "Shaft Lock Washer", "Shaft Nut"), (0.0, 6.8, 0.0)),
        ("Fasteners", R("View Fasteners"), (0.0, 8.6, 0.0)),
        ("Belt", R("View Belt"), (0.0, 5.6, 0.0)),
        ("Generator Pulley", R("View Generator Pulley"), (0.0, 5.6, 0.0)),
        ("Pulley Screw", R("View Pulley Screw"), (0.0, 5.6, 0.0)),
        ("Generator", R("View Generator"), (0.0, 5.6, 0.0)),
    ]
    for g, expr, k in exploded:
        var("Exploded " + g, F(MOVE, expr, vec(mul("Explode Distance", k[0]), mul("Explode Distance", k[1]), mul("Explode Distance", k[2]))),
            "Exploded view: %s." % g.lower())
    finish(first_section)
    log("visualization")

log("resumed")
_bad = check()
print("NOT OK:", _bad if _bad else "none")
print("blocks", STATE["count"], "variables", STATE["vars"], "sections", [s["name"] for s in nb.list_sections()])
for _n in ("Drive Pulley Neck Length", "Belt Plane Y", "Generator X", "Generator Z", "Belt Lean", "Back Face Offset", "Cover Boss Y", "Housing Outer Radius", "Liner Back Y", "Bolt Grip", "Bolt Z", "Nozzle Exit X",
           "Nozzle Shoulder X", "Nozzle Inlet X", "Tip Radius", "Rotor Width", "Ground Z", "Largest Print Size", "All Design Checks Pass"):
    print("  %-26s %s" % (_n, read(_n)))
# Every scalar the notebook holds, read back from nTop in inch units, for the drawing, BOM and report.
_vals = {}
for _s in nb.list_sections()[:3] + nb.list_sections()[7:8]:
    for _b in nb.list_blocks(_s["id"]):
        if TYPES.get(_b["id"]) in ("real", "integer", "bool"):
            try:
                _vals[_b["id"]] = read(_b["id"])
            except Exception:
                pass
# A trial build saved somewhere else writes its values beside its own notebook, so it
# cannot replace the ones the documents are made from.
_values_path = (ROOT + "/ntop/build/notebook_values.json" if OUT == ROOT + "/ntop/Hackallax_Air_Motor.ntop"
                else os.path.splitext(OUT)[0] + "_values.json")
if not _bad:
    with open(_values_path, "w") as _f:
        json.dump({"detail": DETAIL, "blocks": STATE["count"], "variables": STATE["vars"], "not_ok": _bad,
                   "design_checks": len(checks), "values": _vals}, _f, indent=1)
    nb.save_notebook_as(OUT)
    print("saved", OUT)
else:
    raise RuntimeError("the notebook has blocks that did not build; nothing was saved: %s" % _bad)
