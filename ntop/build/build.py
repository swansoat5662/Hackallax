"""Build the Hackallax air motor notebook from ntop/build/design.json.

Runs inside nTop's Python console, after nb.py:

    python tools/ntc.py -f ntop/build/nb.py -l "DETAIL=False" -f ntop/build/build.py -t 900

DETAIL=False builds the simple working assembly (plain rods and rings for hardware, a
solid liner). DETAIL=True (default) adds threads, bearing balls and races, crush ribs,
the hex socket and the Schwarz P liner with its aligned perforations.

Coordinates: the shaft is the Y axis, Z is up. The jet runs in -X along the bottom of
the rotor (z = -Pitch Radius), so the nozzle enters from the +X side and the rotor turns
about +Y. The housing body is on the -Y side, the cover and the output on the +Y side.
"""
import json
import math
import os

ROOT = "C:/Users/andrewswanson/Desktop/Hackallax"
OUT = globals().get("OUT", ROOT + "/ntop/Hackallax_Air_Motor.ntop")
DETAIL = globals().get("DETAIL", True)
with open(ROOT + "/ntop/build/design.json") as _f:
    DOC = json.load(_f)
N, LN, PERF = DOC["notebook"], DOC["liner"], DOC["performance"]
# base plate: the housing width (tip radius + clearance + wall, both sides) plus 0.5 in
BASE_LENGTH = math.ceil((2 * (PERF["tip_radius"] + N["tip_clearance"] + N["wall"]) + 0.5) * 4) / 4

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
    "description": "Single-jet Pelton air motor for the Hackallax 30 second test: printed housing, "
                   "cover, rotor and silencer stand, one machined nozzle and off the shelf hardware. "
                   "Implicit model in inches; every design value is in section 00 Params and section "
                   "08 checks that the parts still fit together.",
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
            "00 PARAMS. Every value a designer edits lives here; nothing downstream holds a number that "
            "should be changed. Units are inches and degrees. Each comment gives the default and the valid "
            "range. Rotor and nozzle sizes come from the Dakota optimisation (dakota/), purchased parts are "
            "standard inch hardware, and section 08 checks any new combination still goes together.")
    P = [
        # --- rotor (printed, PETG) ---
        ("Pitch Radius", N["pitch_radius"], "in", "Rotor radius at the jet centreline. Larger turns slower for the same bucket speed but adds windage and inertia. From the optimisation.", "1.25 to 2.75"),
        ("Bucket Count", int(N["bucket_count"]), "", "Number of buckets. Too few and jet slips between buckets, too many and the lips cut the jet more often. From the optimisation.", "12 to 30"),
        ("Bucket Width", N["bucket_width"], "in", "Width across both cups, lip to lip (about 3.3 jet diameters). Each cup is half of this and has to bridge when printed.", "0.30 to 0.80"),
        ("Bucket Exit Angle", N["exit_angle"], "deg", "Angle the air leaves the cup at, from straight back. Smaller turns the jet further; it is also the overhang the upper cup lip prints at, so keep 20 or more and print at 0.1 mm layers or finer.", "20 to 35"),
        ("Cup Depth Ratio", N["cup_depth_ratio"], "", "Cup semi-axis along the jet over the semi-axis across it. Deeper cups turn the air more gently.", "1.0 to 1.5"),
        ("Cup Length Ratio", N["cup_length_ratio"], "", "Cup semi-axis along the radius over the semi-axis across it. Longer cups keep the jet in the cup as the bucket swings through.", "1.0 to 2.0"),
        ("Bucket Lip Thickness", N["lip_thickness"], "in", "Wall at the cup lips and at the top and bottom faces of the rotor.", "0.030 to 0.060"),
        ("Bucket Back Wall", N["bucket_back"], "in", "Wall behind the deepest point of the cup.", "0.040 to 0.120"),
        ("Rim Thickness", N["rim_thickness"], "in", "Full-width ring under the buckets that carries their pull into the web. It must be thick enough that the cups do not break through into the dish (section 08 checks this).", "0.15 to 0.30"),
        ("Web Thickness", N["web_thickness"], "in", "Thickness of the web between hub and rim. It sits on the flat (print bed) face. Thinner is lighter and spins up faster; thicker lowers stress.", "0.15 to 0.45"),
        ("Hub Radius", N["hub_radius"], "in", "Radius of the full-width hub around the shaft.", "0.35 to 0.60"),
        ("Hub Boss Radius", 0.25, "in", "Radius of the boss that bears on the inner race of bearing B. Must stay inside the inner ring (0.52 in diameter).", "0.22 to 0.26"),
        ("Root Fillet Radius", 0.04, "in", "Blend where the buckets and the dish meet the disc.", "0 to 0.08"),
        ("Relief Depth", 0.02, "in", "Depth of the ring cut in the flat face so the rotor touches only the inner race of bearing A.", "0.015 to 0.040"),
        ("Relief Inner Radius", 0.27, "in", "Inner radius of that relief ring (just outside the bearing inner ring).", "0.26 to 0.30"),
        ("Relief Outer Radius", 0.47, "in", "Outer radius of that relief ring (outside the bearing outer ring).", "0.45 to 0.55"),
        # --- shaft: a shoulder screw, washer and coupling nut (purchased) ---
        ("Shaft Diameter", 0.375, "in", "Shoulder diameter of the shoulder screw that is the shaft (3/8 in, ground, -0.001 to -0.003).", "0.375"),
        ("Shoulder Length", 1.25, "in", "Shoulder length of the screw. Standard lengths step by 1/4 in; the hub boss makes up the difference.", "1.00 to 1.75"),
        ("Screw Head Diameter", 0.5625, "in", "Head diameter of a 3/8 shoulder screw.", "0.5625"),
        ("Screw Head Height", 0.25, "in", "Head height of a 3/8 shoulder screw.", "0.25"),
        ("Hex Socket Size", 0.1875, "in", "Hex key size of the screw head (3/16 in).", "0.1875"),
        ("Hex Socket Depth", 0.14, "in", "Depth of the hex socket.", "0.12 to 0.16"),
        ("Shaft Thread Diameter", 0.3125, "in", "Thread on the end of the shoulder screw (5/16-18 UNC).", "0.3125"),
        ("Shaft Threads per Inch", 18.0, "", "Threads per inch of the shaft thread.", "18"),
        ("Shaft Thread Length", 0.50, "in", "Thread length of a 3/8 shoulder screw.", "0.50"),
        ("Shaft Washer Diameter", 0.688, "in", "Outside diameter of the 5/16 SAE washer under the coupling nut. Must stay inside the bearing outer ring bore.", "0.56 to 0.70"),
        ("Shaft Washer Thickness", 0.065, "in", "Thickness of that washer.", "0.05 to 0.08"),
        ("Coupling Nut Width", 0.5, "in", "Width across flats of the 5/16-18 coupling nut. It clamps the stack and is the output: a 1/2 in socket drives the brake.", "0.5"),
        ("Coupling Nut Length", 0.875, "in", "Length of the coupling nut.", "0.875"),
        # --- bearings (purchased, R6-2Z) ---
        ("Bearing Outer Diameter", 0.875, "in", "Outside diameter of the R6-2Z bearing.", "0.875"),
        ("Bearing Width", 0.28125, "in", "Width of the R6-2Z bearing (9/32 in).", "0.28125"),
        ("Bearing Inner Ring Diameter", 0.52, "in", "Outside diameter of the inner ring.", "0.50 to 0.53"),
        ("Bearing Outer Ring Bore", 0.737, "in", "Inside diameter of the outer ring.", "0.72 to 0.75"),
        ("Bearing Ball Diameter", 0.15625, "in", "Ball diameter (5/32 in).", "0.15625"),
        ("Bearing Ball Count", 7, "", "Number of balls.", "7"),
        # --- fits between parts ---
        ("Shaft Bore Clearance", 0.002, "in", "Rotor bore over the shoulder, on diameter. Print the bore undersize and ream it with a standard 3/8 in reamer for a sliding fit on the 0.372 to 0.374 in shoulder.", "0.001 to 0.004"),
        ("Bearing Seat Clearance", 0.006, "in", "Printed bearing seat over the bearing, on diameter. The crush ribs take this up.", "0.004 to 0.010"),
        ("Crush Rib Interference", 0.006, "in", "How far the crush ribs stand inside the bearing diameter, on diameter. They yield as the bearing is pressed in, so the fit is snug whatever the printer does.", "0.004 to 0.010"),
        ("Crush Rib Radius", 0.03, "in", "Radius of each crush rib.", "0.02 to 0.04"),
        ("Crush Rib Count", 6, "", "Crush ribs in each bearing seat.", "3 to 8"),
        ("Print Clearance", 0.008, "in", "Gap left on each side between mating printed faces (0.2 mm).", "0.006 to 0.012"),
        ("Bearing End Float", 0.012, "in", "Axial gap behind bearing B so the two printed halves cannot preload the bearings.", "0.008 to 0.020"),
        ("Clamp Gap", 0.03, "in", "How far the shoulder stops short of the outer face of bearing B, so the coupling nut clamps the stack and not the shoulder.", "0.02 to 0.05"),
        # --- housing (printed) ---
        ("Tip Clearance", N["tip_clearance"], "in", "Radial gap between bucket tips and the chamber wall. Small keeps windage down.", "0.06 to 0.15"),
        ("Side Clearance", N["side_clearance"], "in", "Gap between each rotor face and the chamber wall.", "0.06 to 0.12"),
        ("Wall Thickness", N["wall"], "in", "Printed wall around the chamber. It is also the rotor containment.", "0.25 to 0.40"),
        ("Bearing Lip Thickness", 0.10, "in", "Printed lip behind each bearing outer ring.", "0.08 to 0.15"),
        ("Shaft Opening Diameter", 0.76, "in", "Hole through each lip for the screw head and the coupling nut. Larger than the washer, smaller than the bearing.", "0.72 to 0.80"),
        # --- housing bolts (purchased, 1/4-20) ---
        ("Bolt Diameter", 0.25, "in", "Housing bolts: 1/4-20 UNC hex head cap screws. One size and one 7/16 in wrench for the whole housing.", "0.25"),
        ("Bolt Threads per Inch", 20.0, "", "Threads per inch of the housing bolts.", "20"),
        ("Bolt Length", 2.5, "in", "Length under the head. Section 08 checks it reaches through the nut.", "2.25 to 3.00"),
        ("Bolt Thread Length", 0.75, "in", "Threaded length of the bolt.", "0.75 to 1.00"),
        ("Bolt Head Width", 0.4375, "in", "Width across flats of bolt head and nut (7/16 in).", "0.4375"),
        ("Bolt Head Height", 0.163, "in", "Height of the bolt head.", "0.163"),
        ("Nut Height", 0.219, "in", "Height of the 1/4-20 hex nut.", "0.219"),
        ("Washer Outer Diameter", 0.625, "in", "Outside diameter of the 1/4 SAE flat washer.", "0.625 to 0.75"),
        ("Washer Thickness", 0.065, "in", "Thickness of the flat washer.", "0.05 to 0.08"),
        ("Bolt Hole Diameter", 0.281, "in", "Clearance hole for the housing bolts (9/32 in). The slack lets the bearings line the cover up before the bolts are tightened.", "0.266 to 0.297"),
        ("Bolt Boss Radius", 0.36, "in", "Radius of the bosses on the cover under the upper bolts.", "0.32 to 0.45"),
        # --- nozzle (machined, 6061 from 3/4 in square bar) ---
        ("Throat Diameter", N["throat_dia"], "in", "Nozzle throat: sets the air flow. A standard drill size. From the optimisation.", "0.090 to 0.190"),
        ("Exit Diameter", N["exit_dia"], "in", "Nozzle exit: sets how far the jet expands inside the nozzle. A standard drill size. From the optimisation.", "throat to 1.4 x throat"),
        ("Divergence Half Angle", 7.0, "deg", "Half angle of the diverging cone (a 7 degree per side tapered end mill).", "5 to 10"),
        ("Throat Land", 0.03, "in", "Straight length at the throat.", "0.02 to 0.06"),
        ("Feed Bore Diameter", N["feed_bore"], "in", "Bore from the inlet plenum to the throat: the next drill size at or above 1.6 throats, so the air is still slow when it reaches the throat.", "1.5 to 2.0 x throat"),
        ("Drill Point Half Angle", 59.0, "deg", "Half angle of the converging cones, left by a 118 degree drill point.", "59"),
        ("Nozzle Bar Size", 0.75, "in", "Square bar the nozzle is cut from. A 3/4 in wrench holds it while the air fitting is tightened.", "0.75 to 1.00"),
        ("Nozzle Block Length", 1.20, "in", "Length of the full-size block.", "1.00 to 1.60"),
        ("Snout Size", N["snout_size"], "in", "Width and height of the reduced nose that reaches in to the bucket tips. Leaves 0.07 in or more of wall around the feed bore.", "0.375 to 0.50"),
        ("Snout Length", 0.40, "in", "Length of the nose.", "0.35 to 0.70"),
        ("Snout Clearance", 0.04, "in", "Gap between the nose and the bucket tip circle.", "0.03 to 0.08"),
        ("Tap Drill Diameter", 0.4375, "in", "Tap drill for the 1/4-18 NPT inlet (7/16 in).", "0.4375"),
        ("Plenum Depth", 0.60, "in", "Depth of the tap drill hole from the inlet face.", "0.55 to 0.75"),
        ("Inlet Pitch Diameter", 0.49163, "in", "Pitch diameter of the 1/4-18 NPT thread at the inlet face (E1).", "0.49163"),
        ("Inlet Threads per Inch", 18.0, "", "Threads per inch of 1/4 NPT.", "18"),
        ("Inlet Thread Length", 0.40, "in", "Effective thread length of 1/4 NPT.", "0.40"),
        ("Inlet Taper", 0.03125, "", "NPT taper on radius: 1 in 32 (3/4 in per foot on diameter).", "0.03125"),
        # --- silencer stand: exhaust duct lined with a Schwarz P acoustic liner (printed) ---
        ("Unit Cell Size", LN["unit_cell"], "in", "Schwarz P unit cell, cubic. The core is one cell deep. Smaller cells raise the tuned frequency; below 0.25 in the channels get too small to print clean.", "0.25 to 0.50"),
        ("Cells Across Duct", int(LN["cells_across"]), "", "Whole cells across the duct. Duct width is this times the cell size, so holes and cells always line up.", "6 to 12"),
        ("Cells Along Duct", int(LN["cells_along"]), "", "Whole cells along the flow. Lined length is this times the cell size.", "8 to 16"),
        ("TPMS Wall Thickness", LN["tpms_wall"], "in", "Wall of the Schwarz P sheet: two 0.4 mm extrusion widths.", "0.032 to 0.050"),
        ("TPMS Levelset", float(LN["levelset"]), "", "Iso-value of cos u + cos w + cos d. Zero splits the air equally between the endo and exo channel networks; positive enlarges the endo necks.", "-0.15 to 0.30"),
        ("Facesheet Thickness", LN["facesheet"], "in", "Perforated sheet between the duct and the core.", "0.032 to 0.060"),
        ("Duct Gap", LN["duct_gap"], "in", "Gap between the two facesheets. Narrower attenuates more per inch but raises back pressure (0.08 psi at the default).", "0.25 to 0.75"),
        ("Endo Hole Diameter", LN["endo_hole"], "in", "Hole over each cell centre, into the endo network. The largest that fits its neck.", "0.060 to 0.075"),
        ("Exo Hole Diameter", LN["exo_hole"], "in", "Hole over each cell corner, into the exo network. Sized so that network resonates at the bucket passing frequency.", "0.060 to 0.190"),
        ("Hole Edge Clearance", LN["hole_clearance"], "in", "Smallest gap allowed between a hole edge and the lattice wall behind it.", "0.003 to 0.010"),
        ("Gradient Floor", 0.3, "", "Lower limit on the lattice field gradient, which keeps the wall thickness finite at the saddle points.", "0.2 to 0.5"),
        ("Liner Top Margin", 0.15, "in", "Solid cap between the top of the liner and the top of the stand.", "0.10 to 0.30"),
        ("Outlet Height", 0.80, "in", "Height of the two exhaust outlets at the bottom of the duct.", "0.60 to 1.20"),
        ("Base Length", BASE_LENGTH, "in", "Length of the base plate along X: the housing width plus about 0.5 in, rounded up to 1/4 in.", "housing width to 10"),
        ("Base Width", 4.0, "in", "Width of the base plate along Y. Sets how hard the motor is to tip.", "3.0 to 5.0"),
        ("Base Thickness", 0.25, "in", "Thickness of the base plate.", "0.20 to 0.40"),
        ("Cheek Thickness", 0.20, "in", "Thickness of the two cheeks that clamp the housing.", "0.16 to 0.30"),
        ("Cheek Bolt Margin", 0.40, "in", "Cheek height above the lower bolts.", "0.35 to 0.60"),
        ("Foot Hole Diameter", 0.281, "in", "Four holes in the base for bolting or clamping the stand down.", "0.266 to 0.344"),
        ("Foot Hole Inset", 0.40, "in", "Distance of the foot holes from the base edges.", "0.35 to 0.60"),
        ("Minimum Printable Wall", 0.032, "in", "Thinnest wall the printer makes: two 0.4 mm extrusion widths.", "0.032 to 0.048"),
        ("Minimum Printable Hole", 0.060, "in", "Smallest hole that prints round (the thesis used 1/16 in).", "0.050 to 0.070"),
        # --- views ---
        ("Section Offset", 0.0, "in", "Position of the section plane along Y. Zero cuts through the jet and the middle of the rotor.", "-1.0 to 1.0"),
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
    hw, hc, Yo, Ys, S = "Half Rotor Width", "Chamber Half Width", "Housing Half Thickness", "Stand Half Thickness", "Housing Half Size"
    BW = "Bearing Width"
    var("Lip Parameter", atan(mul("Cup Depth Ratio", tan("Bucket Exit Angle"))), "Position on the cup ellipse where the lip is cut, so the air leaves at Bucket Exit Angle.")
    var("Cup Semi Axis Across", div("Bucket Width", mul(cos("Lip Parameter"), 4.0)), "Cup ellipsoid semi-axis along the shaft.")
    var("Cup Semi Axis Deep", mul("Cup Depth Ratio", "Cup Semi Axis Across"), "Cup ellipsoid semi-axis along the jet.")
    var("Cup Semi Axis Long", mul("Cup Length Ratio", "Cup Semi Axis Across"), "Cup ellipsoid semi-axis along the radius.")
    var("Cup Centre Offset", mul("Cup Semi Axis Deep", sin("Lip Parameter")), "Cup centre ahead of the bucket face. This is what makes the lips and the splitter lean at the exit angle.")
    var("Cup Centre Spacing", mul("Cup Semi Axis Across", cos("Lip Parameter")), "Cup centre off the rotor mid-plane. The two cups meet at the splitter, which lands on the bucket face.")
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
    var(hc, add(hw, "Side Clearance"), "Half the chamber width. The split between housing body and cover is at +this.")
    var("Hub Boss Height", sub(sub(add("Shoulder Length", "Clamp Gap"), twice(BW)), "Rotor Width"), "Height of the hub boss on the cover side. It makes the clamped stack (bearing, rotor, bearing) suit the standard shoulder length.")
    var("Bearing A Offset", add(hw, BW), "Bearing A runs from -this to the flat face of the rotor.")
    var("Bearing B Inner Y", add(hw, "Hub Boss Height"), "Inner face of bearing B.")
    var("Bearing B Outer Y", add("Bearing B Inner Y", BW), "Outer face of bearing B.")
    var("Bearing B Floor Y", add("Bearing B Outer Y", "Bearing End Float"), "Floor of the bearing B seat.")
    var(Yo, add("Bearing B Floor Y", "Bearing Lip Thickness"), "Half the housing thickness: both outer faces are this far from the rotor mid-plane.")
    var(Ys, add(add(Yo, "Print Clearance"), "Cheek Thickness"), "Half the stand thickness, to the outside of the cheeks.")
    var(S, add("Chamber Radius", "Wall Thickness"), "Half the square housing outline.")
    var("Seat Radius", half(add("Bearing Outer Diameter", "Bearing Seat Clearance")), "Radius of the printed bearing seats.")
    var("Bearing Pitch Radius", mul(add("Shaft Diameter", "Bearing Outer Diameter"), 0.25), "Radius of the ball centres.")
    var("Shoulder End Y", sub("Shoulder Length", "Bearing A Offset"), "Where the shoulder of the shaft screw ends.")
    var("Bolt Z", sub("Pitch Radius", half("Nozzle Bar Size")), "Half the bolt spacing along Z. It puts the lower bolts on the top face of the nozzle bar.")
    var("Nozzle Exit X", sqrt(sub(sq(add("Tip Radius", "Snout Clearance")), sq(sub("Pitch Radius", half("Snout Size"))))), "X of the nozzle exit: as close as the nose can get to the bucket tips.")
    var("Nozzle Shoulder X", add("Nozzle Exit X", "Snout Length"), "X of the step from nose to block. This face seats on the housing and sets the nozzle position.")
    var("Nozzle Inlet X", add("Nozzle Shoulder X", "Nozzle Block Length"), "X of the inlet face.")
    var("Throat Start X", add("Nozzle Exit X", div(sub("Exit Diameter", "Throat Diameter"), mul(tan("Divergence Half Angle"), 2.0))), "X where the diverging cone meets the throat.")
    var("Throat End X", add("Throat Start X", "Throat Land"), "X of the upstream end of the throat.")
    var("Feed Start X", add("Throat End X", div(sub("Feed Bore Diameter", "Throat Diameter"), mul(tan("Drill Point Half Angle"), 2.0))), "X where the converging cone meets the feed bore.")
    var("Plenum Start X", sub("Nozzle Inlet X", "Plenum Depth"), "X of the bottom of the tap drill hole.")
    var("Bolt X", add("Nozzle Shoulder X", half(sub("Nozzle Block Length", "Plenum Depth"))), "Half the bolt spacing along X. It centres the lower +X bolt on the feed bore section of the nozzle, where the bolt passes through a notch in the bar and keys the nozzle in place.")
    var("Duct Width", mul("Unit Cell Size", R("Cells Across Duct", "scalar")), "Width of the exhaust duct along X: a whole number of cells.")
    var("Liner Length", mul("Unit Cell Size", R("Cells Along Duct", "scalar")), "Lined length along the flow: a whole number of cells.")
    var("Core Inner Y", add(half("Duct Gap"), "Facesheet Thickness"), "Back of the facesheet, where the core starts.")
    var("Core Outer Y", add("Core Inner Y", "Unit Cell Size"), "Back of the core: one cell deep.")
    var("Stand Top Z", neg(S), "Top of the stand, where the housing sits.")
    var("Liner Top Z", sub("Stand Top Z", "Liner Top Margin"), "Top of the liner.")
    var("Liner Bottom Z", sub("Liner Top Z", "Liner Length"), "Bottom of the liner.")
    var("Duct Floor Z", sub("Liner Bottom Z", "Outlet Height"), "Floor of the duct and top of the base plate.")
    var("Ground Z", sub("Duct Floor Z", "Base Thickness"), "The ground.")
    var("Cheek Top Z", sub("Cheek Bolt Margin", "Bolt Z"), "Top of the cheeks.")
    var("Bolt Head Seat Y", add(Ys, "Washer Thickness"), "Under-head face of the lower bolts, and the nut face on the other side.")
    var("Upper Bolt Shift", add("Print Clearance", "Cheek Thickness"), "The upper bolts sit this much further toward +Y: they bear on the housing body and on cover bosses, not on the cheeks.")
    log("derived")

    # ------------------------------------------------------------------------------------
    section("03 Rotor",
            "03 ROTOR. One printed piece: a disc with Pelton buckets, flat on one face for the print bed. Each "
            "bucket is an ellipsoid shell cut flat on the face the jet hits, with two ellipsoidal cups split by "
            "a ridge. One bucket is built at the bottom of the wheel, where the jet meets it, then patterned.")
    zj = R("Pitch Radius", "negative")                       # height of the jet axis
    dz = add("Z", "Pitch Radius")                            # height above the jet axis, as a field
    var("Bucket Solid", B(fmax(sub(mul(sqrt(add(add(sq(div("X", "Bucket Thickness")), sq(div(dz, "Bucket Half Length"))),
                                                    sq(div("Y", mul(hw, 1.25))))), "Bucket Thickness"), "Bucket Thickness"), "X")),
        "One bucket before the cups are cut: an ellipsoid about the jet point, kept behind the bucket face (the plane X = 0).")
    var("Cup Pair", B(sub(mul(sqrt(add(add(sq(div(sub("X", "Cup Centre Offset"), "Cup Semi Axis Deep")), sq(div(dz, "Cup Semi Axis Long"))),
                                       sq(div(sub(fabs("Y"), "Cup Centre Spacing"), "Cup Semi Axis Across")))), "Cup Semi Axis Across"), "Cup Semi Axis Across")),
        "The two cups of one bucket: one ellipsoid mirrored about the rotor mid-plane. They overlap at the splitter.")
    var("Bucket Solids", F(POLAR, "Bucket Solid", "Bucket Pitch Angle", "Bucket Count", "Shaft Axis"), "All buckets.")
    var("Cup Cuts", F(POLAR, "Cup Pair", "Bucket Pitch Angle", "Bucket Count", "Shaft Axis"), "All cups.")
    var("Rotor Blank", uni(ycyl(Z0, Z0, neg(hw), hw, "Disc Radius"), "Bucket Solids",
                           ycyl(Z0, Z0, Z0, "Bearing B Inner Y", "Hub Boss Radius"), blend="Root Fillet Radius"),
        "Disc, buckets and hub boss joined, with a fillet at the bucket roots.")
    var("Lightening Dish", subt(ycyl(Z0, Z0, sub("Web Thickness", hw), BIG, "Web Radius"), ycyl(Z0, Z0, NBIG, BIG, "Hub Radius")),
        "Pocket on the cover side between hub and rim. It leaves the web on the flat face.")
    var("Rotor Dished", subt("Rotor Blank", "Lightening Dish", blend="Root Fillet Radius"), "Blank with the dish cut and filleted.")
    var("Rotor", inter(subt("Rotor Dished", "Cup Cuts",
                            ycyl(Z0, Z0, NBIG, BIG, half(add("Shaft Diameter", "Shaft Bore Clearance"))),
                            subt(ycyl(Z0, Z0, NBIG, sub("Relief Depth", hw), "Relief Outer Radius"), ycyl(Z0, Z0, NBIG, BIG, "Relief Inner Radius"))),
                       ycyl(Z0, Z0, neg(hw), "Bearing B Inner Y", "Tip Radius")),
        "PRINTED PART 1. The rotor: cups, bore and bearing relief cut, then trimmed to the tip radius and the two faces.")
    log("rotor")

    # ------------------------------------------------------------------------------------
    section("04 Housing",
            "04 HOUSING. Two printed parts: a body that holds the chamber and bearing A, and a flat cover that "
            "holds bearing B. Both print flat with no support. Everything drops into the body from the cover "
            "side: bearing, rotor, nozzle; the cover closes it and four bolts clamp it.")
    var("Bolt Holes", F(ARRAY, ycyl(neg("Bolt X"), neg("Bolt Z"), NBIG, BIG, half("Bolt Hole Diameter")),
                        Q((2, 1, 2)), vec(twice("Bolt X"), Z0, twice("Bolt Z"))),
        "The four bolt holes, through body, cover and stand cheeks. The lower +X one also cuts the key notch in the nozzle.")
    nb_half = add(half("Nozzle Bar Size"), "Print Clearance")
    sn_half = add(half("Snout Size"), "Print Clearance")

    def nozzle_tool(y_top):
        return uni(box("Nozzle Shoulder X", neg(nb_half), sub(zj, nb_half), BIG, y_top, add(zj, nb_half)),
                   # the nose tunnel runs on to the wheel centre line, so the jet always has an open
                   # path into the chamber however far back the nose sits in the wall
                   box(Z0, neg(sn_half), sub(zj, sn_half), add("Nozzle Shoulder X", EPS), y_top if y_top is BIG else sn_half, add(zj, sn_half)))
    var("Nozzle Slot", nozzle_tool(BIG), "Slot the nozzle drops into from the cover side: the bar, and a tunnel for the nose into the chamber.")
    var("Nozzle Recess", nozzle_tool(nb_half), "The same shape, only as deep as the nozzle: relieves the cover if the bar is wider than the chamber.")
    seat_a = ycyl(Z0, Z0, neg("Bearing A Offset"), Z0, "Seat Radius")
    seat_b = ycyl(Z0, Z0, Z0, "Bearing B Floor Y", "Seat Radius")
    opening = ycyl(Z0, Z0, NBIG, BIG, half("Shaft Opening Diameter"))
    body = subt(box(neg(S), neg(Yo), neg(S), S, hc, S),
                ycyl(Z0, Z0, neg(hc), BIG, "Chamber Radius"),
                box(neg(half("Duct Width")), neg(hc), NBIG, half("Duct Width"), BIG, mul("Pitch Radius", -0.9)),
                "Nozzle Slot", "Bolt Holes", seat_a, opening)
    cover = subt(uni(box(neg(S), hc, neg(S), S, Yo, S),
                     F(ARRAY, ycyl(neg("Bolt X"), "Bolt Z", hc, add(Yo, twice("Upper Bolt Shift")), "Bolt Boss Radius"),
                       Q((2, 1, 1)), vec(twice("Bolt X"), Z0, Z0))),
                 "Nozzle Recess", "Bolt Holes", seat_b, opening)
    if DETAIL:
        rib_r = sub(add("Seat Radius", "Crush Rib Radius"), half(add("Bearing Seat Clearance", "Crush Rib Interference")))
        rib_angle = div("Full Turn", R("Crush Rib Count", "scalar"))
        var("Seat Ribs A", F(POLAR, ycyl(rib_r, Z0, neg("Bearing A Offset"), neg(hc), "Crush Rib Radius"), rib_angle, "Crush Rib Count", "Shaft Axis"),
            "Crush ribs in the bearing A seat. They stand inside the bearing diameter and yield when it is pressed in.")
        var("Seat Ribs B", F(POLAR, ycyl(rib_r, Z0, hc, "Bearing B Floor Y", "Crush Rib Radius"), rib_angle, "Crush Rib Count", "Shaft Axis"),
            "Crush ribs in the bearing B seat.")
        body, cover = uni(body, "Seat Ribs A"), uni(cover, "Seat Ribs B")
    var("Housing Body", body, "PRINTED PART 2. Housing body: square block, chamber, exhaust port in the floor, nozzle slot, bearing A seat. Prints on its outer face.")
    var("Housing Cover", cover, "PRINTED PART 3. Cover: plate with the bearing B seat and two bosses that make all four bolts the same length. Prints on its inner face.")
    log("housing")

    # ------------------------------------------------------------------------------------
    section("05 Nozzle",
            "05 NOZZLE. The one machined part: 6061 from 3/4 in square bar, three setups on a 3 axis mill. A "
            "1/4-18 NPT inlet, a 3/16 feed bore, and a converging-diverging throat in a reduced nose. A half "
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
        phase = sub(mul(depth, div("Full Turn", "Inlet Pitch")), atan2(dz, "Y"))
        r_pitch = sub(half("Inlet Pitch Diameter"), mul(depth, "Inlet Taper"))
        surf = F(CLAMP, add(r_pitch, mul(asin(cos(phase)), div(mul("Inlet Pitch", 0.4330127), "Quarter Turn"))),
                 sub(sub(half("Inlet Pitch Diameter"), mul(depth, "Inlet Taper")), mul("Inlet Pitch", 0.4)),
                 add(sub(half("Inlet Pitch Diameter"), mul(depth, "Inlet Taper")), mul("Inlet Pitch", 0.4)))
        var("Inlet Thread Field", mul(sub(r_n, surf), "Half"),
            "1/4-18 NPT internal thread as a field: a 60 degree helix on a 1 in 32 taper, crests and roots cut flat.")
        var("Inlet Thread", R("Inlet Thread Field", "body"), "The thread space, as an unbounded body.")
        var("Inlet Thread Cut", inter("Inlet Thread", xcyl(sub("Nozzle Inlet X", "Inlet Thread Length"), add("Nozzle Inlet X", L(0.25)), L(0.34), zj)),
            "The thread space over the threaded length only.")
        tools.append("Inlet Thread Cut")
    var("Nozzle", subt("Nozzle Blank", *tools), "MACHINED PART. The nozzle. See docs/nozzle_drawing for the toleranced drawing.")
    log("nozzle")

    # ------------------------------------------------------------------------------------
    section("06 Liner Stand",
            "06 LINER STAND. One printed part that is both the stand and the exhaust silencer. The exhaust "
            "drops out of the housing floor into a duct whose two long walls are acoustic liners: a perforated "
            "facesheet over a one-cell-deep Schwarz P core with a solid back. Two cheeks clamp the housing with "
            "the lower bolts. Prints upright on its base with no support.")
    var("Stand Solid", subt(uni(box(neg(S), neg(Ys), "Duct Floor Z", S, Ys, "Cheek Top Z"),
                                box(neg(half("Base Length")), neg(half("Base Width")), "Ground Z", half("Base Length"), half("Base Width"), add("Duct Floor Z", EPS))),
                            box(NBIG, neg(add(Yo, "Print Clearance")), "Stand Top Z", BIG, add(Yo, "Print Clearance"), BIG),
                            box(neg(half("Duct Width")), neg(half("Duct Gap")), "Duct Floor Z", half("Duct Width"), half("Duct Gap"), BIG),
                            box(NBIG, neg(half("Duct Gap")), "Duct Floor Z", BIG, half("Duct Gap"), add("Duct Floor Z", "Outlet Height")),
                            "Bolt Holes",
                            F(ARRAY, F(CYL, pt(sub("Foot Hole Inset", half("Base Length")), sub("Foot Hole Inset", half("Base Width")), NBIG),
                                       pt(sub("Foot Hole Inset", half("Base Length")), sub("Foot Hole Inset", half("Base Width")), BIG), half("Foot Hole Diameter")),
                              Q((2, 2, 1)), vec(sub("Base Length", twice("Foot Hole Inset")), sub("Base Width", twice("Foot Hole Inset")), Z0))),
        "Stand before the liner is cut in: column and base, the slot the housing sits in, the duct, the two side outlets, bolt holes and foot holes.")
    if DETAIL:
        var("Liner Core Region", subt(box(neg(half("Duct Width")), neg("Core Outer Y"), "Liner Bottom Z", half("Duct Width"), "Core Outer Y", "Liner Top Z"),
                                      box(NBIG, neg("Core Inner Y"), NBIG, BIG, "Core Inner Y", BIG)),
            "The two slabs behind the facesheets that the lattice fills.")
        var("Cell Phase Rate", div("Full Turn", "Unit Cell Size"), "Lattice phase per inch.")
        var("Phase U", mul(add("X", half("Duct Width")), "Cell Phase Rate"), "Lattice phase across the duct. Zero on a cell boundary at the duct edge.")
        var("Phase W", mul(sub("Z", "Liner Bottom Z"), "Cell Phase Rate"), "Lattice phase along the flow. Zero at the bottom of the liner.")
        var("Phase D", mul(sub(fabs("Y"), "Core Inner Y"), "Cell Phase Rate"), "Lattice phase through the depth, measured from the back of each facesheet. Using |Y| makes both liners at once.")
        var("Schwarz P Field", sub(add(add(cos("Phase U"), cos("Phase W")), cos("Phase D")), "TPMS Levelset"),
            "cos u + cos w + cos d - levelset. Negative in the endo network (cell centres), positive in the exo network (cell corners).")
        var("Schwarz P Wall Field", sub(mul(fabs(div("Schwarz P Field", fmax(sqrt(add(add(sq(sin("Phase U")), sq(sin("Phase W"))), sq(sin("Phase D")))), "Gradient Floor"))),
                                            div("Unit Cell Size", 6.2831853)), half("TPMS Wall Thickness")),
            "Distance to the lattice sheet: the field over its gradient, less half the wall. Negative inside the wall.")
        var("Schwarz P Lattice", R("Schwarz P Wall Field", "body"), "The unbounded lattice sheet.")
        var("Liner Core", inter("Schwarz P Lattice", "Liner Core Region"), "The lattice trimmed to the two core slabs.")
        var("Cell Local U", sub(mod(add("X", half("Duct Width")), "Unit Cell Size"), half("Unit Cell Size")), "Across-duct distance from the centre of the cell a point is in.")
        var("Cell Local W", sub(mod(sub("Z", "Liner Bottom Z"), "Unit Cell Size"), half("Unit Cell Size")), "Along-flow distance from the centre of the cell a point is in.")
        var("Perforation Field", fmin(sub(sqrt(add(sq("Cell Local U"), sq("Cell Local W"))), half("Endo Hole Diameter")),
                                      sub(sqrt(add(sq(sub(half("Unit Cell Size"), fabs("Cell Local U"))), sq(sub(half("Unit Cell Size"), fabs("Cell Local W"))))), half("Exo Hole Diameter"))),
            "Distance to the nearest hole edge: an endo hole on every cell centre and an exo hole on every cell corner. Built from the same cell coordinates as the lattice, so every hole opens into its own channel.")
        var("Perforation Pattern", R("Perforation Field", "body"), "The unbounded hole pattern.")
        q = mul("Unit Cell Size", 0.25)
        var("Perforations", inter("Perforation Pattern",
                                  subt(box(add(neg(half("Duct Width")), q), neg(add("Core Inner Y", EPS)), add("Liner Bottom Z", q),
                                           sub(half("Duct Width"), q), add("Core Inner Y", EPS), sub("Liner Top Z", q)),
                                       box(NBIG, neg(sub(half("Duct Gap"), EPS)), NBIG, BIG, sub(half("Duct Gap"), EPS), BIG))),
            "The holes, cut only through the two facesheets and kept a quarter cell inside the lined area.")
        var("Liner Stand", subt(uni(subt("Stand Solid", "Liner Core Region"), "Liner Core"), "Perforations"),
            "PRINTED PART 4. Silencer stand with the Schwarz P cores and the perforated facesheets.")
    else:
        var("Liner Stand", R("Stand Solid"), "PRINTED PART 4. Silencer stand (liner not cut in at this detail level).")
    log("stand")

    # ------------------------------------------------------------------------------------
    section("07 Hardware",
            "07 HARDWARE. Purchased parts, modelled so fits and wrench access can be checked: two R6-2Z ball "
            "bearings, the 3/8 shoulder screw that is the shaft with its washer and coupling nut, and four "
            "1/4-20 bolts with washers and nuts. One bolt is modelled and patterned.")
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
        phase = sub(mul(axial, div("Full Turn", p)), atan2(v, u))
        surf = F(CLAMP, add(sub(half(dia), mul(p, 0.3247595)), mul(asin(cos(phase)), div(mul(p, 0.4330127), "Quarter Turn"))),
                 sub(half(dia), mul(p, 0.6134)), half(dia))
        var(name + " Field", mul(sub(sqrt(add(sq(u), sq(v))), surf), "Half"),
            "The %s as a field: a 60 degree helix with the crest and root cut flat (unified thread form). Negative inside the screw." % what)
        var(name + " Space", R(name + " Field", "body"), "That thread as an unbounded body: the screw is cut from it and the nut is cut by it.")
        return name + " Space"

    head_y = add(bax, "Screw Head Height")
    thread_end = add("Shoulder End Y", "Shaft Thread Length")
    shaft_thread = ycyl(Z0, Z0, sub("Shoulder End Y", EPS), thread_end, half("Shaft Thread Diameter"))
    head = ycyl(Z0, Z0, neg(head_y), neg(bax), half("Screw Head Diameter"))
    nut_y1 = add("Bearing B Outer Y", "Shaft Washer Thickness")
    var("Coupling Nut Hex", B(sub("Shaft Hex Radius", half("Coupling Nut Width"))), "Unbounded 1/2 in hex prism on the shaft axis.")
    nut_blank = inter("Coupling Nut Hex", ycyl(Z0, Z0, nut_y1, add(nut_y1, "Coupling Nut Length"), "Coupling Nut Width"))
    if DETAIL:
        st = un_thread("X", "Z", "Y", "Shaft Threads per Inch", "Shaft Thread Diameter", "Shaft Thread", "5/16-18 shaft thread")
        shaft_thread = inter(st, shaft_thread)
        var("Hex Socket Prism", B(sub("Shaft Hex Radius", half("Hex Socket Size"))), "Unbounded 3/16 in hex prism on the shaft axis.")
        var("Hex Socket", inter("Hex Socket Prism",
                                ycyl(Z0, Z0, sub(neg(head_y), EPS), add(neg(head_y), "Hex Socket Depth"), "Hex Socket Size")),
            "The 3/16 hex socket in the screw head.")
        head = subt(head, "Hex Socket")
        nut_cut = st
    else:
        nut_cut = ycyl(Z0, Z0, NBIG, BIG, half("Shaft Thread Diameter"))
    var("Shaft Screw", uni(head, ycyl(Z0, Z0, sub(neg(bax), EPS), "Shoulder End Y", half("Shaft Diameter")), shaft_thread),
        "PURCHASED. The shaft: a 3/8 x 1-1/4 shoulder screw, 5/16-18 thread. Head against bearing A, shoulder through both bearings and the rotor.")
    var("Shaft Washer", subt(ycyl(Z0, Z0, "Bearing B Outer Y", nut_y1, half("Shaft Washer Diameter")), ycyl(Z0, Z0, NBIG, BIG, add(half("Shaft Thread Diameter"), L(0.016)))),
        "PURCHASED. 5/16 SAE flat washer on the inner race of bearing B.")
    var("Coupling Nut", subt(nut_blank, nut_cut),
        "PURCHASED. 5/16-18 coupling nut. It clamps bearing, rotor and bearing against the screw head, and its 1/2 in hex is the output.")

    bx, bz = neg("Bolt X"), neg("Bolt Z")
    seat = "Bolt Head Seat Y"
    u_b, v_b = add("X", "Bolt X"), add("Z", "Bolt Z")
    var("Bolt Hex Radius", fmax(fabs(u_b), add(mul(fabs(u_b), "Half"), mul(fabs(v_b), "Hex Factor"))),
        "Hexagon distance about the axis of the first bolt (lower, -X).")
    var("Bolt Hex Prism", B(sub("Bolt Hex Radius", half("Bolt Head Width"))), "Unbounded 7/16 in hex prism on the first bolt axis: the bolt head and the nut are cut from it.")
    bolt_end = sub("Bolt Length", seat)
    shank = ycyl(bx, bz, sub(neg(seat), EPS), sub(bolt_end, "Bolt Thread Length") if DETAIL else bolt_end, half("Bolt Diameter"))
    bolt_parts = [inter("Bolt Hex Prism", ycyl(bx, bz, neg(add(seat, "Bolt Head Height")), neg(seat), "Bolt Head Width")), shank]
    if DETAIL:
        bt = un_thread(u_b, v_b, "Y", "Bolt Threads per Inch", "Bolt Diameter", "Bolt Thread", "1/4-20 bolt thread")
        bolt_parts.append(inter(bt, ycyl(bx, bz, sub(sub(bolt_end, "Bolt Thread Length"), EPS), bolt_end, half("Bolt Diameter"))))
        hole = bt
    else:
        hole = ycyl(bx, bz, NBIG, BIG, half("Bolt Diameter"))
    washer = lambda y1, y2: subt(ycyl(bx, bz, y1, y2, half("Washer Outer Diameter")), ycyl(bx, bz, NBIG, BIG, add(half("Bolt Diameter"), L(0.016))))
    var("Bolt", uni(*bolt_parts), "PURCHASED. One 1/4-20 x 2-1/2 hex head cap screw: head on the -Y side, thread on the +Y side.")
    var("Bolt Washers", uni(washer(neg(seat), neg(Ys)), washer(Ys, seat)), "PURCHASED. The two 1/4 SAE flat washers of one bolt: under the head and under the nut.")
    var("Bolt Nut", subt(inter("Bolt Hex Prism", ycyl(bx, bz, seat, add(seat, "Nut Height"), "Bolt Head Width")), hole),
        "PURCHASED. One 1/4-20 hex nut.")
    var("Bolt Set", uni("Bolt", "Bolt Washers", "Bolt Nut"), "One bolt with its washers and nut, at the lower -X position.")
    var("Upper Bolt Set", F(MOVE, "Bolt Set", vec(Z0, "Upper Bolt Shift", twice("Bolt Z"))), "The same set moved to the upper -X position.")
    TYPES["Upper Bolt Set"] = "implicit"
    var("Lower Bolts", F(ARRAY, "Bolt Set", Q((2, 1, 1)), vec(twice("Bolt X"), Z0, Z0)),
        "The two lower bolts, through the stand cheeks. The +X one keys the nozzle.")
    var("Upper Bolts", F(ARRAY, "Upper Bolt Set", Q((2, 1, 1)), vec(twice("Bolt X"), Z0, Z0)),
        "The two upper bolts, through the housing body and the cover bosses.")
    var("Fasteners", uni("Lower Bolts", "Upper Bolts"), "All four bolts with their washers and nuts.")
    log("hardware")

    # ------------------------------------------------------------------------------------
    section("08 Design Checks",
            "08 DESIGN CHECKS. Rules that decide whether a set of parameters still goes together and still "
            "prints. Each Check block fails with a message that says what to change. All Design Checks Pass is "
            "the single answer.")
    var("Endo Neck Clear Radius", sub(mul(mul(div(acos(mul(sub(1.0, "TPMS Levelset"), 0.5)), "Full Turn"), "Unit Cell Size"), 1.4142136), half("TPMS Wall Thickness")),
        "Clear radius of the endo neck at the back of the facesheet, measured on the cell diagonal where it is tightest.")
    checks = [
        ("Stack", lambda: ge("Hub Boss Height", L(0.02)),
         "The shoulder screw is too short for the rotor width. Raise Shoulder Length to the next standard length or lower Bucket Width."),
        ("Bearing Seats", lambda: ge(sub(Yo, hc), add(sub(BW, "Side Clearance"), "Bearing Lip Thickness")),
         "The housing wall is too thin to hold bearing A and its lip. Raise Bearing Lip Thickness or Shoulder Length."),
        ("Bolt Clearance", lambda: ge(sqrt(add(sq("Bolt X"), sq("Bolt Z"))), add(add("Chamber Radius", half("Bolt Hole Diameter")), L(0.10))),
         "A bolt hole is closer than 0.10 in to the chamber. Raise Snout Length or Nozzle Block Length, which move the bolts outward."),
        ("Nozzle Key", lambda: ge(sub("Nozzle Block Length", "Plenum Depth"), L(0.55)),
         "The nozzle has less than 0.55 in of solid bar between its shoulder and the inlet plenum for the key notch. Raise Nozzle Block Length."),
        ("Bolt Length", lambda: F(AND, ge("Bolt Length", add(add(twice(seat), "Nut Height"), L(0.08))), le(sub("Bolt Length", "Bolt Thread Length"), add(seat, Ys))),
         "Bolt Length does not suit the clamped thickness: the bolt must pass the nut by two threads and its thread must start before the nut."),
        ("Nozzle Seat", lambda: ge("Nozzle Shoulder X", add(sqrt(sub(sq("Chamber Radius"), sq("Bolt Z"))), L(0.08))),
         "The nozzle shoulder has less than 0.08 in of housing wall to seat on. Raise Snout Length."),
        ("Exhaust Port", lambda: le(half("Duct Width"), sub("Nozzle Exit X", L(0.08))),
         "The exhaust duct runs into the nozzle nose. Lower Cells Across Duct or Unit Cell Size."),
        ("Rim", lambda: ge(sub(sub("Pitch Radius", "Cup Semi Axis Long"), "Web Radius"), "Minimum Printable Wall"),
         "The cups cut through the rim into the lightening dish. Raise Rim Thickness."),
        ("Bucket Spacing", lambda: le(add("Bucket Thickness", L(0.08)), mul(sub("Pitch Radius", "Bucket Half Length"), div(6.2831853, R("Bucket Count", "scalar")))),
         "Buckets are closer than 0.08 in at the root. Lower Bucket Count or raise Pitch Radius."),
        ("Printable Walls", lambda: all_of([ge("Bucket Lip Thickness", "Minimum Printable Wall"), ge("TPMS Wall Thickness", "Minimum Printable Wall"),
                                            ge("Facesheet Thickness", "Minimum Printable Wall"), ge(sub(Ys, "Core Outer Y"), twice("Minimum Printable Wall")),
                                            le("Web Thickness", "Rotor Width")]),
         "A wall is thinner than Minimum Printable Wall (bucket lip, lattice wall, facesheet or liner back), or the web is thicker than the rotor."),
        ("Liner Holes", lambda: all_of([ge("Endo Hole Diameter", "Minimum Printable Hole"), ge("Exo Hole Diameter", "Minimum Printable Hole"),
                                        ge("Endo Neck Clear Radius", add(half("Endo Hole Diameter"), "Hole Edge Clearance")),
                                        ge(sub(sub(mul("Unit Cell Size", 0.7071068), half("Endo Hole Diameter")), half("Exo Hole Diameter")), "Minimum Printable Wall")]),
         "A facesheet hole is too small to print, does not fit inside its channel opening, or leaves too little facesheet between holes. Lower the hole diameter or raise Unit Cell Size."),
    ]
    for name, cond, msg in checks:
        var("Check " + name, F(VALID, cond(), Q(msg), "Check Message Type"), "Fails with a message when this rule is broken.")
    var("All Design Checks Pass", all_of([c() for _, c, _ in checks]), "True when every rule above holds.")
    nb.move_block("Check Message Type", "Endo Neck Clear Radius", True)
    log("checks")

    # ------------------------------------------------------------------------------------
    section("09 Visualization",
            "09 VISUALIZATION. The only bodies meant to be shown. Seven coloured groups make the assembly; "
            "the same groups are cut by a section plane and spread into an exploded view. Show one set at a "
            "time. Construction bodies in the other sections stay hidden so the file stays light.")
    groups = [
        ("Housing Body", R("Housing Body"), (0.0, -1.0, 0.0)),
        ("Cover", R("Housing Cover"), (0.0, 2.0, 0.0)),
        ("Rotor", R("Rotor"), (0.0, 1.0, 0.0)),
        ("Liner Stand", R("Liner Stand"), (0.0, 0.0, -1.6)),
        ("Nozzle", R("Nozzle"), (1.2, 0.0, 0.0)),
        ("Shaft and Bearings", uni("Bearings", "Shaft Screw", "Shaft Washer", "Coupling Nut"), (0.0, -2.2, 0.0)),
        ("Fasteners", R("Fasteners"), (0.0, -3.4, 0.0)),
    ]
    for g, expr, _ in groups:
        var("View " + g, expr, "Assembly view: %s." % g.lower(), show=True)
    var("Section Plane", F(PLANE, pt(Z0, "Section Offset", Z0), Q((0.0, 1.0, 0.0))),
        "The cutting plane. Its normal is +Y by default (a cut through the jet); set it to (1, 0, 0) to cut through the shaft instead.")
    var("Section Keep", R("Section Plane", "body"), "The half of space that is kept: behind the plane.")
    for g, _, _ in groups:
        var("Section " + g, inter("View " + g, "Section Keep"), "Section view: %s." % g.lower())
    for g, _, k in groups:
        var("Exploded " + g, F(MOVE, "View " + g, vec(mul("Explode Distance", k[0]), mul("Explode Distance", k[1]), mul("Explode Distance", k[2]))),
            "Exploded view: %s." % g.lower())
    finish(first_section)
    log("visualization")

log("resumed")
_bad = check()
print("NOT OK:", _bad if _bad else "none")
print("blocks", STATE["count"], "variables", STATE["vars"], "sections", [s["name"] for s in nb.list_sections()])
for _n in ("Hub Boss Height", "Housing Half Thickness", "Stand Half Thickness", "Housing Half Size", "Bolt Z", "Nozzle Exit X",
           "Nozzle Shoulder X", "Nozzle Inlet X", "Tip Radius", "Rotor Width", "Ground Z", "Cheek Top Z", "All Design Checks Pass"):
    print("  %-26s %s" % (_n, value(_n)))
# Every scalar the notebook holds, read back from nTop, for the drawing, BOM and report.
_vals = {}
for _s in nb.list_sections()[:3] + nb.list_sections()[7:8]:
    for _b in nb.list_blocks(_s["id"]):
        if TYPES.get(_b["id"]) in ("real", "integer", "bool"):
            try:
                _vals[_b["id"]] = nb.get_block_input(_b["id"], "Input")
            except Exception:
                pass
with open(ROOT + "/ntop/build/notebook_values.json", "w") as _f:
    json.dump({"detail": DETAIL, "blocks": STATE["count"], "variables": STATE["vars"], "not_ok": _bad, "values": _vals}, _f, indent=1)
if not _bad:
    nb.save_notebook_as(OUT)
    print("saved", OUT)
