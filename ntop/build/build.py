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
round panel bolted to the back of the body by the same four bolts. The output is a toothed
pulley on the front of the shaft; a timing belt runs from it to a larger pulley on the
generator, which stands beside the motor on the -X side, away from the air inlet.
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
                   "on two skids, cover, rotor and exhaust liner, one machined nozzle, a timing belt to the "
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
            "constants, small overlaps that keep cuts clean, and the limits section 09 tests against, "
            "each stated in its check message. Units are inches and degrees. Each comment gives the default and the valid "
            "range. Rotor and nozzle sizes come from the Dakota optimisation (dakota/), purchased parts are "
            "standard inch hardware, and section 09 checks any new combination still goes together.")
    P = [
        # --- rotor (printed, PETG) ---
        ("Pitch Radius", N["pitch_radius"], "in", "Rotor radius at the jet centreline. Larger turns slower for the same bucket speed but adds windage and inertia. From the optimisation.", "1.25 to 3.60"),
        ("Bucket Count", int(N["bucket_count"]), "", "Number of buckets. Too few and jet slips between buckets, too many and the lips cut the jet more often. From the optimisation.", "12 to 36"),
        ("Bucket Width", N["bucket_width"], "in", "Width across both cups, lip to lip (about 3.3 jet diameters). Each cup is half of this and has to bridge when printed.", "0.30 to 0.80"),
        ("Bucket Exit Angle", N["exit_angle"], "deg", "Angle the air leaves the cup at, from straight back. Smaller turns the jet further; it is also the overhang the upper cup lip prints at, so keep 20 or more and print at 0.1 mm layers or finer.", "20 to 35"),
        ("Cup Depth Ratio", N["cup_depth_ratio"], "", "Cup semi-axis along the jet over the semi-axis across it. Deeper cups turn the air more gently.", "1.0 to 1.5"),
        ("Cup Length Ratio", N["cup_length_ratio"], "", "Cup semi-axis along the radius over the semi-axis across it. Longer cups keep the jet in the cup as the bucket swings through.", "1.0 to 2.0"),
        ("Bucket Lip Thickness", N["lip_thickness"], "in", "Wall at the cup lips and at the top and bottom faces of the rotor.", "0.030 to 0.060"),
        ("Bucket Back Wall", N["bucket_back"], "in", "Wall behind the deepest point of the cup.", "0.040 to 0.120"),
        ("Rim Thickness", N["rim_thickness"], "in", "Full-width ring under the buckets that carries their pull into the web. It must be thick enough that the cups do not break through into the dish (section 09 checks this).", "0.15 to 0.30"),
        ("Web Thickness", N["web_thickness"], "in", "Thickness of the web between hub and rim. It sits on the flat (print bed) face. Thinner is lighter and spins up faster; thicker lowers stress.", "0.15 to 0.60"),
        ("Hub Radius", N["hub_radius"], "in", "Radius of the full-width hub around the shaft.", "0.35 to 0.60"),
        ("Hub Boss Radius", 0.25, "in", "Radius of the boss that bears on the inner race of bearing B, and of the neck of the drive pulley that bears on its other side. Must stay inside the inner ring (0.52 in diameter).", "0.22 to 0.26"),
        ("Hub Boss Height", N["hub_boss_height"], "in", "Height of the boss on the cover side of the rotor hub. It sets how far bearing B stands off the rotor.", "0.02 to 0.10"),
        ("Root Fillet Radius", 0.04, "in", "Blend where the buckets and the dish meet the disc.", "0 to 0.08"),
        ("Relief Depth", 0.04, "in", "Depth of the ring cut in the flat face so the rotor touches only the inner race of bearing A. It is on the print bed face and prints as a short bridge, so it is deep enough to stay clear if that sags.", "0.03 to 0.06"),
        ("Relief Inner Radius", 0.27, "in", "Inner radius of that relief ring (just outside the bearing inner ring).", "0.26 to 0.30"),
        ("Relief Outer Radius", 0.47, "in", "Outer radius of that relief ring (outside the bearing outer ring).", "0.45 to 0.55"),
        # --- shaft: a shoulder screw, washer and coupling nut (purchased) ---
        ("Shaft Diameter", 0.375, "in", "Nominal shoulder diameter of the shoulder screw that is the shaft (3/8 in; the ground shoulder measures 0.371 to 0.373).", "0.375"),
        ("Shoulder Length", N["shoulder_length"], "in", "Shoulder length of the screw: the shortest standard length (they step by 1/4 in) that carries both bearings, the rotor and the drive pulley. The neck of the pulley makes up the difference.", "1.25 to 3.00"),
        ("Screw Head Diameter", 0.5625, "in", "Head diameter of a 3/8 shoulder screw.", "0.5625"),
        ("Screw Head Height", 0.25, "in", "Head height of a 3/8 shoulder screw.", "0.25"),
        ("Hex Socket Size", 0.1875, "in", "Hex key size of the screw head (3/16 in).", "0.1875"),
        ("Hex Socket Depth", 0.14, "in", "Depth of the hex socket.", "0.12 to 0.16"),
        ("Shaft Thread Diameter", 0.3125, "in", "Thread on the end of the shoulder screw (5/16-18 UNC).", "0.3125"),
        ("Shaft Threads per Inch", 18.0, "", "Threads per inch of the shaft thread.", "18"),
        ("Shaft Thread Length", 0.50, "in", "Thread length of a 3/8 shoulder screw.", "0.50"),
        ("Shaft Washer Diameter", 0.5625, "in", "Outside diameter of the narrow 5/16 flat washer on the inner race of bearing B (AN960-516 pattern, 9/16 in). A common SAE washer (11/16 in) comes within 0.025 in of the bearing outer ring, which does not turn, so it is not used.", "0.50 to 0.60"),
        ("Shaft Washer Thickness", 0.063, "in", "Thickness of that washer.", "0.05 to 0.08"),
        ("Shaft Lock Washer Diameter", 0.583, "in", "Outside diameter of the 5/16 split lock washer between the flat washer and the coupling nut. Its spring keeps the clamp on the rotor when the printed hub relaxes.", "0.55 to 0.60"),
        ("Shaft Lock Washer Thickness", 0.078, "in", "Thickness of the split lock washer.", "0.07 to 0.09"),
        ("Coupling Nut Width", 0.5, "in", "Width across flats of the 5/16-18 coupling nut that clamps the stack: bearing, rotor, bearing and drive pulley. A 1/2 in wrench fits it.", "0.5"),
        ("Coupling Nut Length", 0.875, "in", "Length of the coupling nut.", "0.875"),
        # --- bearings (purchased, R6-2Z) ---
        ("Bearing Outer Diameter", 0.875, "in", "Outside diameter of the R6-2Z bearing.", "0.875"),
        ("Bearing Width", 0.28125, "in", "Width of the R6-2Z bearing (9/32 in).", "0.28125"),
        ("Bearing Inner Ring Diameter", 0.52, "in", "Outside diameter of the inner ring.", "0.50 to 0.53"),
        ("Bearing Outer Ring Bore", 0.737, "in", "Inside diameter of the outer ring.", "0.72 to 0.75"),
        ("Bearing Ball Diameter", 0.15625, "in", "Ball diameter (5/32 in).", "0.15625"),
        ("Bearing Ball Count", 7, "", "Number of balls.", "7"),
        # --- fits between parts ---
        ("Bore Ream Allowance", 0.006, "in", "The rotor bore is modelled and printed this much under 3/8 in, on diameter, so a standard 3/8 in reamer always cuts and leaves a round bore that slides on the 0.372 to 0.374 in shoulder.", "0.004 to 0.010"),
        ("Bearing Seat Clearance", 0.012, "in", "Printed bearing seat over the bearing, on diameter. Large enough that a seat printed 0.004 in small still clears the bearing between ribs.", "0.010 to 0.016"),
        ("Crush Rib Interference", 0.010, "in", "How far the crush ribs stand inside the bearing diameter, on diameter. Large enough that a seat printed 0.004 in large still grips. The ribs yield as the bearing is pressed in. The nozzle slot has the same ribs.", "0.008 to 0.014"),
        ("Crush Rib Radius", 0.03, "in", "Radius of each crush rib.", "0.02 to 0.04"),
        ("Crush Rib Count", 6, "", "Crush ribs in each bearing seat.", "3 to 8"),
        ("Print Clearance", 0.008, "in", "Gap left on each side between mating printed faces (0.2 mm).", "0.006 to 0.012"),
        ("Bearing End Float", 0.020, "in", "Axial gap between bearing B and the lip in front of it, so the two printed halves cannot squeeze the bearings together even if the lip, a short overhang, droops.", "0.015 to 0.030"),
        ("Clamp Gap", 0.03, "in", "How far the shoulder stops short of the front face of the drive pulley, so the coupling nut clamps the stack and not the shoulder.", "0.02 to 0.05"),
        # --- housing (printed) ---
        ("Tip Clearance", N["tip_clearance"], "in", "Radial gap between bucket tips and the chamber wall. Small keeps windage down.", "0.06 to 0.15"),
        ("Nozzle Clamp Gap", N["nozzle_clamp_gap"], "in", "How far the front face of the nozzle bar sits below the front face of the body. The cover closes on the body, then holds the bar down on the slot floor. The chamber is as wide as the bar plus twice this, which also sets the gap beside the rotor (Side Clearance in section 02).", "0.004 to 0.012"),
        ("Wall Thickness", N["wall"], "in", "Printed ring around the chamber. It is sized for a bucket that breaks off at running speed, not for a burst rotor: see the report. Thicker moves the liner core toward the bolt holes (section 09 checks this).", "0.12 to 0.22"),
        ("End Wall Thickness", N["end_wall"], "in", "Flat end walls of the body and the cover (2 mm). Each is also the lip behind a bearing outer ring.", "0.064 to 0.15"),
        ("Bearing Boss Wall", 0.12, "in", "Printed wall around each bearing seat.", "0.10 to 0.20"),
        ("Stiffening Rib Thickness", 0.08, "in", "Thickness of the radial ribs that tie each bearing boss to the rim of its end wall. Without them a 10 lbf push on the shaft would bend the 2 mm end walls far enough for the rotor to rub.", "0.064 to 0.12"),
        ("Stiffening Rib Count", 8, "", "Ribs on each end wall. On the cover they run toward the bolts and stop short of the heads so a socket still fits.", "6 to 12"),
        ("Shaft Opening Diameter", 0.76, "in", "Hole through each lip, for the screw head at the back and the neck of the drive pulley at the front. Smaller than the bearing.", "0.72 to 0.80"),
        ("Nozzle Boss Wall", 0.10, "in", "Printed wall around the nozzle slot.", "0.08 to 0.15"),
        ("Ground Clearance", 0.20, "in", "Gap between the round housing and the ground. It lifts the air fitting clear of the floor.", "0.15 to 0.50"),
        ("Skid Offset", 1.90, "in", "Distance of each skid from the shaft, along X. Wider is harder to tip; too wide and the web runs into a bolt lobe.", "1.2 to 2.6"),
        ("Skid Width", 0.70, "in", "Width of each skid.", "0.5 to 1.0"),
        ("Skid Thickness", 0.13, "in", "Thickness of each skid, and of the rear foot under the liner.", "0.10 to 0.20"),
        ("Skid Web Thickness", 0.16, "in", "Thickness of the web that joins each skid to the housing.", "0.10 to 0.25"),
        ("Skid Front Extension", 0.50, "in", "How far the skids reach forward of the cover. Each has a hold-down hole there: the belt pulls the motor toward the generator, so it has to be held down.", "0.4 to 1.0"),
        ("Foot Hole Diameter", 0.281, "in", "Hole in the front of each skid for a 1/4 in hold-down screw.", "0.20 to 0.344"),
        ("Printer Bed Size", 10.0, "in", "Shortest side of the printer bed every printed part must fit: 256 mm (10.08 in) on a Bambu Lab X1, P1 or A1.", "7.0 to 14.0"),
        # --- housing bolts (purchased, 1/4-20) ---
        ("Bolt Diameter", 0.25, "in", "Housing bolts: 1/4-20 UNC hex head cap screws. One size and one 7/16 in wrench for the whole motor.", "0.25"),
        ("Bolt Threads per Inch", 20.0, "", "Threads per inch of the housing bolts.", "20"),
        ("Bolt Length", 2.5, "in", "Length under the head. Section 09 checks it reaches through cover, body, liner and nut.", "2.25 to 3.00"),
        ("Bolt Thread Length", 0.75, "in", "Threaded length of the bolt.", "0.75 to 1.00"),
        ("Bolt Head Width", 0.4375, "in", "Width across flats of bolt head and nut (7/16 in).", "0.4375"),
        ("Bolt Head Height", 0.163, "in", "Height of the bolt head.", "0.163"),
        ("Nut Height", 0.3125, "in", "Height of the 1/4-20 nylon-insert lock nut (5/16 in). Lock nuts, because printed joints relax and the motor vibrates.", "0.219 to 0.328"),
        ("Washer Outer Diameter", 0.625, "in", "Outside diameter of the 1/4 SAE flat washer. Must not be larger than the bolt lobes.", "0.625"),
        ("Washer Thickness", 0.065, "in", "Thickness of the flat washer.", "0.05 to 0.08"),
        ("Bolt Hole Diameter", 0.281, "in", "Clearance hole for the housing bolts (9/32 in). The slack lets the bearings line the cover up before the bolts are tightened.", "0.266 to 0.297"),
        ("Bolt Boss Radius", 0.32, "in", "Radius of the round lobes the bolts pass through on the body, the cover and the liner. Just over the washer radius.", "0.32 to 0.45"),
        # --- nozzle (machined, 6061 from 3/4 in square bar) ---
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
        ("Snout Clearance", 0.04, "in", "Gap between the nose and the bucket tip circle.", "0.03 to 0.08"),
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
        # --- drive: a timing belt from the motor's shaft to the generator's (belt purchased, pulleys printed) ---
        ("Belt Pitch", N["belt_pitch"], "in", "Pitch of the timing belt: HTD 5M, 5 mm.", "0.19685"),
        ("Belt Width", N["belt_width"], "in", "Width of the belt: 15 mm.", "0.354 to 0.984"),
        ("Belt Length", N["belt_length"], "in", "Pitch length of the belt, a stock length (%d teeth). With the two pulleys it fixes Centre Distance." % N["belt_teeth"], "13.78 to 47.24"),
        ("Belt Tooth Height", 0.0811, "in", "Height of a belt tooth above the land between teeth (2.06 mm for HTD 5M).", "0.0811"),
        ("Belt Tooth Radius", 0.0614, "in", "Radius of the round belt tooth (1.56 mm).", "0.0614"),
        ("Belt Back Thickness", 0.0685, "in", "Thickness of the belt behind its teeth (1.74 mm).", "0.0685"),
        ("Belt Pitch Line Offset", 0.0224, "in", "How far the belt's cords run above the tops of the pulley teeth (0.57 mm). A pulley's outside diameter is its pitch diameter less twice this.", "0.0224"),
        ("Drive Pulley Teeth", int(N["small_pulley_teeth"]), "", "Teeth on the pulley on the motor's shaft. Fewer than 16 leaves too little plastic round the 3/8 in bore.", "16 to 22"),
        ("Generator Pulley Teeth", int(N["big_pulley_teeth"]), "", "Teeth on the pulley on the generator's shaft. Generator Pulley Teeth over Drive Pulley Teeth is the speed reduction. From the optimisation.", "32 to 144"),
        ("Groove Clearance", 0.010, "in", "The pulley grooves are printed this much larger all round than the belt teeth, so the belt seats without forcing and a tooth coming off the straight span clears the edge of its groove as it rolls in. Below about 0.008 in the first tooth off the small pulley clips that edge.", "0.008 to 0.014"),
        ("Pulley Face Margin", 0.04, "in", "Each pulley's toothed face is wider than the belt by this on each side.", "0.02 to 0.08"),
        ("Pulley Flange Thickness", 0.05, "in", "Thickness of the two flanges of the drive pulley, which keep the belt on.", "0.04 to 0.08"),
        ("Pulley Flange Height", N["pulley_flange_height"], "in", "How far the flanges stand above the pulley teeth. The back flange is coned at 45 degrees over this height, so the pulley prints on its front face without support.", "0.06 to 0.12"),
        ("Pulley Running Gap", 0.04, "in", "Least gap between the back flange of the drive pulley and the front of the cover's bearing boss.", "0.03 to 0.08"),
        ("Centre Distance", N["centre_distance"], "in", "Distance between the motor's shaft and the generator's, fixed by the belt length and the two pulleys. The motor is slid on its skids until the belt is taut at this distance, then held down.", "4.0 to 20.0"),
        ("Generator Shaft Height", N["generator_shaft_height"], "in", "Height of the generator's shaft above the surface its feet stand on (3.44 to 3.50 in for the Baldor CDP3450, from the organisers).", "3.44 to 3.50"),
        ("Generator Shaft Diameter", N["generator_shaft_dia"], "in", "Diameter of the generator's shaft (0.6245 to 0.6250 in, from the organisers).", "0.6245 to 0.6250"),
        ("Generator Shaft Length", N["generator_shaft_length"], "in", "Length of the generator's shaft from the face of its frame.", "2.06"),
        ("Generator Key Size", N["generator_key"], "in", "Width and height of the square key in the generator's shaft (3/16 in).", "0.1875"),
        ("Generator Key Length", N["generator_key_length"], "in", "Length of that key.", "1.38"),
        ("Generator Frame Radius", N["generator_body_radius"], "in", "Radius allowed for the generator's frame. Reference only: it decides how far apart the two shafts must be.", "3.0 to 3.6"),
        ("Generator Frame Length", 9.0, "in", "Length of the generator's frame shown. Reference only.", "6.0 to 13.0"),
        ("Pulley Bore Clearance", 0.004, "in", "The generator pulley's bore and keyway are printed this much over the shaft and the key, for a sliding fit.", "0.002 to 0.008"),
        ("Pulley Hub Radius", 1.05, "in", "Radius of the generator pulley's hub. It has to hold the key, a captive nut and the wall outside the nut.", "0.95 to 1.30"),
        ("Pulley Hub Extension", 0.72, "in", "How far the hub stands beyond the toothed face, for the set screw and its captive nut. The screw is at the middle of it, so 0.72 in puts the screw far enough from the face for a 7/16 in socket (0.68 in outside).", "0.72 to 0.90"),
        ("Pulley Web Thickness", 0.14, "in", "Thickness of the web between the generator pulley's hub and its rim. It sits on the print bed face.", "0.10 to 0.25"),
        ("Pulley Rim Thickness", 0.16, "in", "Plastic left under the bottoms of the generator pulley's grooves.", "0.12 to 0.25"),
        ("Lightening Hole Count", 6, "", "Round holes through the web of the generator pulley, to save plastic.", "4 to 8"),
        ("Set Screw Length", 0.75, "in", "Length of the 1/4-20 hex head cap screw that holds the generator pulley on its shaft. It turns in a captive lock nut and bears on the key.", "0.75"),
        # --- exhaust liner: a round Schwarz P acoustic liner on the back of the housing (printed) ---
        ("Unit Cell Size", LN["unit_cell"], "in", "Schwarz P unit cell, cubic. The core is one cell deep. Smaller cells raise the tuned frequency; below 0.25 in the channels get too small to print clean.", "0.25 to 0.50"),
        ("TPMS Wall Thickness", LN["tpms_wall"], "in", "Nominal wall of the Schwarz P sheet. The built wall is up to 5% thinner than this in places (model/check_liner.py measures it), so the default still leaves two 0.42 mm extrusion widths everywhere.", "0.034 to 0.050"),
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
        ("Minimum Printable Wall", 0.032, "in", "Thinnest wall the printer makes: two 0.4 mm extrusion widths.", "0.032 to 0.048"),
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
    var(hc, add(half("Nozzle Bar Size"), "Nozzle Clamp Gap"), "Half the chamber width: half the nozzle bar plus the clamp gap. The split between housing body and cover is at +this, so the flat cover backs the bar up.")
    var("Side Clearance", sub(hc, hw), "Gap between each rotor face and the casing beside the rim and the buckets. It follows from the bar size; section 09 checks it stays between 0.06 and 0.13 in, small enough to keep windage down.")
    var("Pulley Face Width", add("Belt Width", twice("Pulley Face Margin")), "Width of the toothed face of each pulley.")
    var("Drive Pulley Body Length", add(add(twice("Pulley Flange Thickness"), "Pulley Flange Height"), "Pulley Face Width"),
        "Length of the drive pulley without its neck: back flange, the cone under it, the toothed face and the front flange.")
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
    var("Bearing Boss Radius", add("Seat Radius", "Bearing Boss Wall"), "Outside radius of the boss around each bearing seat.")
    var("Bearing Pitch Radius", mul(add("Shaft Diameter", "Bearing Outer Diameter"), 0.25), "Radius of the ball centres.")
    var("Shoulder End Y", sub("Shoulder Length", "Bearing A Offset"), "Where the shoulder of the shaft screw ends.")
    var("Drive Pulley Flange Y", add("Bearing B Outer Y", "Drive Pulley Neck Length"), "Back of the drive pulley's back flange, where its neck ends.")
    var("Drive Pulley Face Y", add(add("Drive Pulley Flange Y", "Pulley Flange Thickness"), "Pulley Flange Height"), "Back edge of the drive pulley's toothed face.")
    var("Drive Pulley Face End Y", add("Drive Pulley Face Y", "Pulley Face Width"), "Front edge of the drive pulley's toothed face.")
    var("Drive Pulley End Y", add("Bearing B Outer Y", "Drive Pulley Length"), "Front face of the drive pulley, where the shaft washer sits.")
    var("Belt Plane Y", add("Drive Pulley Face Y", half("Pulley Face Width")), "Y of the middle of the belt.")
    var("Belt Back Y", sub("Belt Plane Y", half("Belt Width")), "Back edge of the belt.")
    var("Belt Front Y", add("Belt Plane Y", half("Belt Width")), "Front edge of the belt.")
    var("Drive Pulley Pitch Radius", div(mul(R("Drive Pulley Teeth", "scalar"), "Belt Pitch"), 6.2831853), "Pitch radius of the drive pulley: teeth times pitch over 2 pi.")
    var("Drive Pulley Outer Radius", sub("Drive Pulley Pitch Radius", "Belt Pitch Line Offset"), "Radius over the tops of the drive pulley's teeth, where the belt's lands ride.")
    var("Drive Pulley Flange Radius", add("Drive Pulley Outer Radius", "Pulley Flange Height"), "Radius of the drive pulley's flanges.")
    var("Generator Pulley Pitch Radius", div(mul(R("Generator Pulley Teeth", "scalar"), "Belt Pitch"), 6.2831853), "Pitch radius of the generator pulley.")
    var("Generator Pulley Outer Radius", sub("Generator Pulley Pitch Radius", "Belt Pitch Line Offset"), "Radius over the tops of the generator pulley's teeth.")
    var("Generator Pulley Rim Inner Radius", sub(sub("Generator Pulley Outer Radius", "Belt Tooth Height"), "Pulley Rim Thickness"), "Inside radius of the generator pulley's rim.")
    var("Belt Tooth Depth", sub("Belt Tooth Height", "Belt Tooth Radius"), "How far inside the land the centre of each round belt tooth lies.")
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
    var("Cover Rib Outer Radius", sub("Bolt Circle Radius", mul("Bolt Head Width", 0.9)), "Where the cover ribs stop: short of the bolts, so a socket fits over each head.")
    var("Nozzle Boss End X", add("Bolt X", "Bolt Boss Radius"), "Outer end of the nozzle boss. The bar sticks out past it so a 3/4 in wrench can hold it.")
    var("Ground Z", mul(add(Ro, "Ground Clearance"), -1.0), "Z of the ground the skids stand on.")
    var("Skid Web Top Z", mul(sub(sqrt(sub(sq(Ro), sq("Skid Offset"))), half("Wall Thickness")), -1.0), "Top of each skid web: half way into the housing wall above it.")
    var("Skid Front Y", add("Cover Boss Y", "Skid Front Extension"), "Front end of the skids.")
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
    var("Upper Span Direction X", add(mul(cos("Belt Lean"), "Belt Axis X"), mul(sin("Belt Lean"), "Belt Axis Z")), "X part of the unit vector along the upper span, from the drive pulley to the generator pulley.")
    var("Upper Span Direction Z", sub(mul(cos("Belt Lean"), "Belt Axis Z"), mul(sin("Belt Lean"), "Belt Axis X")), "Z part of that vector.")
    var("Lower Span Direction X", sub(mul(cos("Belt Lean"), "Belt Axis X"), mul(sin("Belt Lean"), "Belt Axis Z")), "X part of the unit vector along the lower span, from the drive pulley to the generator pulley.")
    var("Lower Span Direction Z", add(mul(cos("Belt Lean"), "Belt Axis Z"), mul(sin("Belt Lean"), "Belt Axis X")), "Z part of that vector.")
    var("Span Length", mul("Centre Distance", cos("Belt Lean")), "Length of each free span of the belt, between the points where it leaves the pulleys.")
    var("Span Pitches", div("Span Length", "Belt Pitch"), "The span length in belt pitches.")
    var("Span Whole Pitches", R("Span Pitches", "floor"), "Whole belt pitches in a span.")
    var("Span Remainder", sub("Span Length", mul(R("Span Whole Pitches", "scalar"), "Belt Pitch")), "What is left of the span after its whole pitches: how far the last tooth on the upper span is from the generator pulley.")
    var("Generator Pulley Phase", sub(add("Quarter Turn", "Belt Lean"), mul(div(sub("Belt Pitch", "Span Remainder"), mul(R("Generator Pulley Teeth", "scalar"), "Belt Pitch")), "Full Turn")),
        "Angle, from the line of centres, of the first groove of the generator pulley. It turns the pulley so its grooves meet the belt teeth that arrive along the upper span.")
    var("Drive Wrap Pitches", mul(R("Drive Pulley Teeth", "scalar"), sub(0.5, div(twice("Belt Lean"), "Full Turn"))), "Belt pitches wrapped round the drive pulley.")
    var("Drive Wrap Whole Pitches", R("Drive Wrap Pitches", "floor"), "Whole pitches in that wrap: the teeth of the drive pulley that are in mesh.")
    var("Lower Span Tooth Offset", sub("Belt Pitch", mul(sub("Drive Wrap Pitches", R("Drive Wrap Whole Pitches", "scalar")), "Belt Pitch")),
        "Distance along the lower span from the drive pulley to its first belt tooth, so the teeth run on in step from the pulley.")
    var("Tooth Phase Shift", mul("Belt Pitch", 200.5), "Half a pitch plus many whole pitches: keeps the repeating tooth coordinate positive along the spans.")
    var("Zero Length", Q(0.0, "in"), "Zero, with length units, for field math.")
    var("Generator Pulley Back Y", sub("Belt Plane Y", half("Pulley Face Width")), "Back face of the generator pulley. It prints on this face.")
    var("Generator Pulley Front Y", add("Belt Plane Y", half("Pulley Face Width")), "Front edge of the generator pulley's toothed face.")
    var("Generator Pulley Hub End Y", add("Generator Pulley Front Y", "Pulley Hub Extension"), "Front end of the generator pulley's hub, flush with the end of the generator's shaft.")
    var("Generator Face Y", sub("Generator Pulley Hub End Y", "Generator Shaft Length"), "Y of the face of the generator's frame, where its shaft comes out.")
    var("Set Screw Y", add("Generator Pulley Front Y", half("Pulley Hub Extension")), "Y of the set screw in the generator pulley's hub.")
    var("Key Top Radius", add(half("Generator Shaft Diameter"), half("Generator Key Size")), "Distance from the generator shaft's axis to the top of its key.")
    var("Nut Pocket Radius", add("Key Top Radius", L(0.10)), "Distance from the generator shaft's axis to the bottom of the captive nut's pocket.")
    var("Fitting End X", add(add(add("Nozzle Inlet X", "Fitting Hex Length"), "Fitting Body Length"), "Fitting Collar Length"), "X of the mouth of the air fitting, where the tube goes in.")
    log("derived")

    # ------------------------------------------------------------------------------------
    section("03 Rotor",
            "03 ROTOR. One printed piece: a disc with Pelton buckets, flat on one face for the print bed. Each "
            "bucket is an ellipsoid shell cut flat on the face the jet hits, with two ellipsoidal cups split by "
            "a ridge. One bucket is built at the bottom of the wheel, where the jet meets it, then patterned.")
    zj = R("Pitch Radius", "negative")                       # height of the jet axis
    dz = add("Z", "Pitch Radius")                            # height above the jet axis, as a field
    var("Bucket Field", fmax(sub(mul(sqrt(add(sq(div("X", "Bucket Thickness")), sq(div(dz, "Bucket Half Length")))), "Bucket Thickness"), "Bucket Thickness"), "X"),
        "Field of one bucket before the cups are cut: half an ellipse about the jet point (thickness along the jet, half length along the radius), kept behind the bucket face (the plane X = 0) and the same right across the rotor, so the wall round each cup is the full lip thickness. Negative inside.")
    var("Bucket Solid", R("Bucket Field", "body"), "One bucket before the cups are cut.")
    var("Cup Pair Field", sub(mul(sqrt(add(add(sq(div(sub("X", "Cup Centre Offset"), "Cup Semi Axis Deep")), sq(div(dz, "Cup Semi Axis Long"))),
                                           sq(div(sub(fabs("Y"), "Cup Centre Spacing"), "Cup Semi Axis Across")))), "Cup Semi Axis Across"), "Cup Semi Axis Across"),
        "Field of the two cups of one bucket: one ellipsoid mirrored about the rotor mid-plane by using |Y|. Negative inside the cups.")
    var("Cup Pair", R("Cup Pair Field", "body"), "The two cups of one bucket. They overlap at the splitter.")
    var("Bucket Solids", F(POLAR, "Bucket Solid", "Bucket Pitch Angle", "Bucket Count", "Shaft Axis"), "The bucket patterned round the shaft: all the buckets.")
    var("Cup Cuts", F(POLAR, "Cup Pair", "Bucket Pitch Angle", "Bucket Count", "Shaft Axis"), "The cup pair patterned round the shaft: all the cups.")
    var("Rotor Blank", uni(ycyl(Z0, Z0, neg(hw), hw, "Disc Radius"), "Bucket Solids",
                           ycyl(Z0, Z0, Z0, "Bearing B Inner Y", "Hub Boss Radius"), blend="Root Fillet Radius"),
        "Disc, buckets and hub boss joined, with a fillet at the bucket roots.")
    var("Lightening Dish", subt(ycyl(Z0, Z0, sub("Web Thickness", hw), BIG, "Web Radius"), ycyl(Z0, Z0, NBIG, BIG, "Hub Radius")),
        "Pocket on the cover side between hub and rim. It leaves the web on the flat face.")
    var("Rotor Dished", subt("Rotor Blank", "Lightening Dish", blend="Root Fillet Radius"), "Blank with the dish cut and filleted.")
    var("Rotor", inter(subt("Rotor Dished", "Cup Cuts",
                            ycyl(Z0, Z0, NBIG, BIG, half(sub("Shaft Diameter", "Bore Ream Allowance"))),
                            subt(ycyl(Z0, Z0, NBIG, sub("Relief Depth", hw), "Relief Outer Radius"), ycyl(Z0, Z0, NBIG, BIG, "Relief Inner Radius"))),
                       uni(ycyl(Z0, Z0, neg(hw), hw, "Tip Radius"), ycyl(Z0, Z0, Z0, "Bearing B Inner Y", "Hub Boss Radius"))),
        "PRINTED PART 1. The rotor as printed: cups, bore (under size, reamed at assembly) and bearing relief cut, then trimmed to the tip radius and the two faces. Only the hub boss stands beyond the faces.")
    log("rotor")

    # ------------------------------------------------------------------------------------
    section("04 Housing",
            "04 HOUSING. Two printed parts. The body is a round ring with a flat back wall: it holds bearing A, "
            "the nozzle slot, the exhaust window and the two skids the motor stands on, and it prints on its "
            "back face with no support. The cover is a flat disc that holds bearing B and prints on its inner "
            "face. Both walls sit close to the rim and the buckets and step away over the web, where a thin "
            "wall is enough. Bearing, rotor and nozzle drop into the body from the front; the cover closes it.")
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
    var("Skids", F(ARRAY, subt(uni(box(mul(add(sx, half("Skid Width")), -1.0), neg(back), "Ground Z",
                                       mul(sub(sx, half("Skid Width")), -1.0), "Skid Front Y", add("Ground Z", "Skid Thickness")),
                                   box(mul(add(sx, half("Skid Web Thickness")), -1.0), neg(back), "Ground Z",
                                       mul(sub(sx, half("Skid Web Thickness")), -1.0), hc, "Skid Web Top Z")),
                               F(CYL, pt(neg(sx), hole_y, sub("Ground Z", EPS)), pt(neg(sx), hole_y, add("Ground Z", add("Skid Thickness", EPS))), half("Foot Hole Diameter"))),
                   Q((2, 1, 1)), vec(twice(sx), Z0, Z0)),
        "The stand: two flat skids on the ground, each joined to the housing by one web and reaching forward of the cover, with a hold-down hole in the front.")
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
                               for x in (add("Nozzle Shoulder X", L(0.12)), sub("Nozzle Boss End X", L(0.10)))
                               for z in (add(zj, "Slot Rib Offset"), sub(zj, "Slot Rib Offset"))]),
            "Four crush ribs on the upper and lower walls of the nozzle slot. The bar presses in against them and seats on the slot floor, which centres the jet on the buckets.")
        body, cover = uni(body, "Seat Ribs A", "Slot Ribs"), uni(cover, "Seat Ribs B")
    rib_step, rib_half = div("Full Turn", R("Stiffening Rib Count", "scalar")), half("Stiffening Rib Thickness")
    var("Body Ribs", F(POLAR, box(sub("Bearing Boss Radius", EPS), mul(add("Bearing A Offset", EPS), -1.0), mul(rib_half, -1.0),
                                  add("Web Radius", EPS), neg(hc), rib_half), rib_step, "Stiffening Rib Count", "Shaft Axis"),
        "Radial ribs inside the body, from the bearing A boss to the thick rim of the back wall. They make the thin back wall stiff along the shaft.")
    var("Cover Ribs", F(POLAR, box(sub("Bearing Boss Radius", EPS), sub("Cover Front Y", EPS), mul(rib_half, -1.0),
                                   "Cover Rib Outer Radius", "Cover Boss Y", rib_half), rib_step, "Stiffening Rib Count", "Shaft Axis"),
        "Radial ribs on the front of the cover, from the bearing B boss toward the bolts, as tall as the boss. They print upward from the cover plate.")
    body, cover = uni(body, "Body Ribs"), uni(cover, "Cover Ribs")
    var("Housing Body", body, "PRINTED PART 2. Housing body: round ring and back wall, bearing A boss and its ribs, exhaust window, nozzle slot, four bolt lobes and the two skids. Prints on its back face.")
    var("Housing Cover", cover, "PRINTED PART 3. Cover: a flat disc with the bearing B boss and its ribs, four bolt lobes and an ear that closes the nozzle slot and holds the nozzle down. Prints on its inner face.")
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
        var("Exhaust Liner", subt(uni(subt("Liner Solid", "Liner Core Region"), "Liner Core"), "Perforations"),
            "PRINTED PART 4. Exhaust liner with the Schwarz P core and the perforated facesheet.")
    else:
        var("Exhaust Liner", R("Liner Solid"), "PRINTED PART 4. Exhaust liner (lattice not cut in at this detail level).")
    log("liner")

    # ------------------------------------------------------------------------------------
    section("07 Hardware",
            "07 HARDWARE. Purchased parts, modelled so fits and wrench access can be checked: two R6-2Z ball "
            "bearings, the 3/8 shoulder screw that is the shaft with its washers and coupling nut, four "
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
    var("Coupling Nut Start Y", add(lock_y1, "Shaft Lock Washer Thickness"), "Inner face of the coupling nut, in front of the two washers.")
    nut_y1 = "Coupling Nut Start Y"
    var("Coupling Nut Hex Field", sub("Shaft Hex Radius", half("Coupling Nut Width")), "Field of a 1/2 in hexagon about the shaft axis. Negative inside.")
    var("Coupling Nut Hex", R("Coupling Nut Hex Field", "body"), "Unbounded 1/2 in hex prism on the shaft axis.")
    nut_blank = inter("Coupling Nut Hex", ycyl(Z0, Z0, nut_y1, add(nut_y1, "Coupling Nut Length"), "Coupling Nut Width"))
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
    var("Shaft Screw", uni(head, ycyl(Z0, Z0, sub(neg(bax), EPS), "Shoulder End Y", half("Shaft Diameter")), shaft_thread),
        "PURCHASED. The shaft: a 3/8 in shoulder screw, 5/16-18 thread. Head against bearing A, shoulder through both bearings, the rotor and the drive pulley.")
    washer_bore = ycyl(Z0, Z0, NBIG, BIG, add(half("Shaft Thread Diameter"), L(0.008)))
    var("Shaft Washer", subt(ycyl(Z0, Z0, "Drive Pulley End Y", lock_y1, half("Shaft Washer Diameter")), washer_bore),
        "PURCHASED. Narrow 5/16 flat washer (9/16 in outside) on the front face of the drive pulley.")
    var("Shaft Lock Washer", subt(ycyl(Z0, Z0, lock_y1, nut_y1, half("Shaft Lock Washer Diameter")), washer_bore,
                                  box(Z0, lock_y1, L(-0.02), BIG, nut_y1, L(0.02))),
        "PURCHASED. 5/16 split lock washer under the coupling nut, shown flattened. It keeps the clamp on the rotor and the pulley as the printed plastic relaxes.")
    var("Coupling Nut", subt(nut_blank, nut_cut),
        "PURCHASED. 5/16-18 coupling nut. It clamps bearing, rotor, bearing and drive pulley against the screw head; friction in that stack carries the torque to the pulley.")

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
    var("Bolt", uni(*bolt_parts), "PURCHASED. One 1/4-20 x 2-1/2 hex head cap screw: head on the front of the cover, thread behind the liner.")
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
            "08 BELT DRIVE. The motor turns the organisers' generator (a Baldor CDP3450) through a timing "
            "belt, because the turbine is at its best several times faster than the generator may run. Two "
            "printed pulleys and one purchased belt: a small pulley clamped in the shaft stack in front of "
            "the cover, and a large one keyed to the generator's 5/8 in shaft. The generator, its shaft and "
            "its key are reference bodies: they are the organisers' and are here to check the fit.")
    gx, gz = "Generator X", "Generator Z"
    r1o, r2o = "Drive Pulley Outer Radius", "Generator Pulley Outer Radius"
    r1t, r2t = sub(r1o, "Belt Tooth Depth"), sub(r2o, "Belt Tooth Depth")          # radius of the tooth centres on each pulley

    def gcyl(y1, y2, r):
        """Cylinder along Y on the generator's axis."""
        return F(CYL, pt(gx, y1, gz), pt(gx, y2, gz), r)

    var("Generator Axis", F(AXIS, pt(gx, Z0, gz), Q((0, 1, 0))), "The axis of the generator's shaft, parallel to the motor's.")
    # where the two free spans of the belt leave the pulleys
    up, lo_ = ("Upper Span Normal X", "Upper Span Normal Z"), ("Lower Span Normal X", "Lower Span Normal Z")
    var("Upper Span Plane", F(PLANE, pt(mul(r1o, up[0]), Z0, mul(r1o, up[1])), vec(up[0], 0.0, up[1])),
        "Plane of the land of the belt's upper span: it touches the tops of the teeth of both pulleys.")
    var("Lower Span Plane", F(PLANE, pt(mul(r1o, lo_[0]), Z0, mul(r1o, lo_[1])), vec(lo_[0], 0.0, lo_[1])),
        "Plane of the land of the belt's lower span.")
    var("Span Start Plane", F(PLANE, pt(mul(r1o, up[0]), Z0, mul(r1o, up[1])), vec("Belt Axis X", 0.0, "Belt Axis Z")),
        "Plane across the belt where both spans leave the drive pulley. The belt is wrapped on the pulley behind it and runs free in front of it.")
    var("Span End Plane", F(PLANE, pt(add(gx, mul(r2o, up[0])), Z0, add(gz, mul(r2o, up[1]))), vec("Belt Axis X", 0.0, "Belt Axis Z")),
        "Plane across the belt where both spans reach the generator pulley.")
    var("Upper Span Along Plane", F(PLANE, pt(mul(r1o, up[0]), Z0, mul(r1o, up[1])), vec("Upper Span Direction X", 0.0, "Upper Span Direction Z")),
        "Plane square to the upper span where it leaves the drive pulley. Its distance field measures along the span.")
    var("Lower Span Along Plane", F(PLANE, pt(mul(r1o, lo_[0]), Z0, mul(r1o, lo_[1])), vec("Lower Span Direction X", 0.0, "Lower Span Direction Z")),
        "Plane square to the lower span where it leaves the drive pulley.")
    var("Under Upper Span", R("Upper Span Plane", "body"), "Everything on the pulleys' side of the upper span.")
    var("Over Lower Span", R("Lower Span Plane", "body"), "Everything on the pulleys' side of the lower span.")
    var("Drive Wrap Side", R("Span Start Plane", "body"), "The side of the drive pulley the belt is wrapped on.")
    var("Before Span End", R("Span End Plane", "body"), "Everything short of where the spans reach the generator pulley.")
    var("Span Start Plane Reversed", F(PLANE, pt(mul(r1o, up[0]), Z0, mul(r1o, up[1])), vec(mul("Belt Axis X", -1.0), 0.0, mul("Belt Axis Z", -1.0))),
        "The span start plane facing the other way.")
    var("Span End Plane Reversed", F(PLANE, pt(add(gx, mul(r2o, up[0])), Z0, add(gz, mul(r2o, up[1]))), vec(mul("Belt Axis X", -1.0), 0.0, mul("Belt Axis Z", -1.0))),
        "The span end plane facing the other way.")
    var("After Span Start", R("Span Start Plane Reversed", "body"), "Everything beyond where the spans leave the drive pulley.")
    var("Generator Wrap Side", R("Span End Plane Reversed", "body"), "The side of the generator pulley the belt is wrapped on.")
    var("Belt Land Outline", uni(ycyl(Z0, Z0, NBIG, BIG, r1o), gcyl(NBIG, BIG, r2o), inter("Under Upper Span", "Over Lower Span", "After Span Start", "Before Span End")),
        "The shape the lands of the belt follow: the two pulleys over the tops of their teeth, joined by the two spans. Unbounded along the shafts.")
    var("Belt Land Distance", R("Belt Land Outline", "scalar field"), "Distance outside that outline, as a field.")
    var("Belt Band Field", fmax(neg("Belt Land Distance"), sub("Belt Land Distance", "Belt Back Thickness")),
        "Field of the back of the belt: the layer one back-thickness deep on the outline. Negative inside.")
    var("Belt Band Unbounded", R("Belt Band Field", "body"), "The back of the belt, unbounded along the shafts.")
    belt_slab = slab("Belt Back Y", "Belt Front Y")
    face_slab_1 = slab("Drive Pulley Face Y", "Drive Pulley Face End Y")
    bore_1 = ycyl(Z0, Z0, NBIG, BIG, half(sub("Shaft Diameter", "Bore Ream Allowance")))
    drive_parts = [ycyl(Z0, Z0, "Bearing B Outer Y", add("Drive Pulley Flange Y", EPS), "Hub Boss Radius"),
                   ycyl(Z0, Z0, "Drive Pulley Flange Y", add("Drive Pulley Flange Y", "Pulley Flange Thickness"), "Drive Pulley Flange Radius"),
                   F(CONE, pt(Z0, add("Drive Pulley Flange Y", "Pulley Flange Thickness"), Z0), pt(Z0, "Drive Pulley Face Y", Z0), "Drive Pulley Flange Radius", r1o),
                   ycyl(Z0, Z0, sub("Drive Pulley Face Y", EPS), add("Drive Pulley Face End Y", EPS), r1o),
                   ycyl(Z0, Z0, "Drive Pulley Face End Y", "Drive Pulley End Y", "Drive Pulley Flange Radius")]
    rim = subt(gcyl("Generator Pulley Back Y", "Generator Pulley Front Y", r2o), gcyl(NBIG, BIG, "Generator Pulley Rim Inner Radius"))
    key_half = half(add("Generator Key Size", "Pulley Bore Clearance"))
    hole_r = sub(mul(sub("Generator Pulley Rim Inner Radius", "Pulley Hub Radius"), 0.5), L(0.12))
    hole_at = mul(add("Generator Pulley Rim Inner Radius", "Pulley Hub Radius"), 0.5)
    var("Lightening Holes", F(POLAR, F(CYL, pt(add(gx, hole_at), NBIG, gz), pt(add(gx, hole_at), BIG, gz), hole_r),
                              div("Full Turn", R("Lightening Hole Count", "scalar")), "Lightening Hole Count", "Generator Axis"),
        "Round holes through the web of the generator pulley, patterned about its axis.")
    pocket_half = add(half("Bolt Head Width"), L(0.008))
    big_cuts = ["Lightening Holes",
                gcyl(NBIG, BIG, half(add("Generator Shaft Diameter", "Pulley Bore Clearance"))),
                # keyway: over the key, on the upper side of the shaft
                box(sub(gx, key_half), NBIG, gz, add(gx, key_half), BIG, add(gz, add("Key Top Radius", "Pulley Bore Clearance"))),
                # the set screw's hole, straight up from the key through the hub
                F(CYL, pt(gx, "Set Screw Y", gz), pt(gx, "Set Screw Y", add(gz, add("Pulley Hub Radius", EPS))), half("Bolt Hole Diameter")),
                # pocket for the captive nut: it slides in from the front end of the hub
                box(sub(gx, pocket_half), sub("Set Screw Y", L(0.27)), add(gz, "Nut Pocket Radius"),
                    add(gx, pocket_half), BIG, add(gz, add("Nut Pocket Radius", add("Nut Height", L(0.012)))))]
    big_parts = [rim, gcyl("Generator Pulley Back Y", add("Generator Pulley Back Y", "Pulley Web Thickness"), add("Generator Pulley Rim Inner Radius", EPS)),
                 gcyl("Generator Pulley Back Y", "Generator Pulley Hub End Y", "Pulley Hub Radius")]
    belt_parts = [inter("Belt Band Unbounded", belt_slab)]
    if DETAIL:
        # Tooth seats. The round belt teeth and the grooves they sit in share their centres, one tooth
        # pitch apart round each pulley. Each pulley gets one field, the distance to the nearest seat
        # centre, made by folding the angle about its axis into a single tooth pitch, so the field
        # is the same size whether the pulley has 16 teeth or 86. A groove is that distance less the
        # groove radius; a belt tooth is the same distance less the tooth radius.
        var("Drive Pulley Phase", add("Quarter Turn", "Belt Lean"),
            "Angle, from the line of centres, of the first groove of the drive pulley: where the upper span leaves it.")

        def seats(name, du, dw, r_seat, teeth, first, whose):
            var(name + " Along", add(mul(du, "Belt Axis X"), mul(dw, "Belt Axis Z")), "Distance from the axis of the %s along the line of centres, as a field." % whose)
            var(name + " Across", sub(mul(du, "Belt Axis Z"), mul(dw, "Belt Axis X")), "Distance from the axis of the %s square to the line of centres, as a field." % whose)
            var(name + " Radius", sqrt(add(sq(name + " Along"), sq(name + " Across"))), "Distance from the axis of the %s, as a field." % whose)
            step = div("Full Turn", R(teeth, "scalar"))
            var(name + " Angle", sub(mod(add(add(sub(atan2(name + " Across", name + " Along"), first), mul("Full Turn", 2.0)), half(step)), step), half(step)),
                "Angle about the axis of the %s, measured from the nearest tooth seat: it repeats every tooth pitch." % whose)
            var(name + " Distance", sqrt(fabs(sub(add(sq(name + " Radius"), sq(r_seat)), mul(mul(name + " Radius", twice(r_seat)), cos(name + " Angle"))))),
                "Distance to the centre of the nearest tooth seat of the %s (the law of cosines on the folded angle)." % whose)
            return name + " Distance"

        d1 = seats("Drive Seat", "X", "Z", r1t, "Drive Pulley Teeth", "Drive Pulley Phase", "drive pulley")
        d2 = seats("Generator Seat", sub("X", gx), sub("Z", gz), r2t, "Generator Pulley Teeth", "Generator Pulley Phase", "generator pulley")
        groove_r = add("Belt Tooth Radius", "Groove Clearance")
        var("Drive Pulley Groove Field", sub(d1, groove_r), "Field of the grooves of the drive pulley: round, a little larger than the belt teeth. Negative inside a groove.")
        var("Drive Pulley Grooves", R("Drive Pulley Groove Field", "body"), "The grooves of the drive pulley, unbounded along the shaft.")
        var("Generator Pulley Groove Field", sub(d2, groove_r), "Field of the grooves of the generator pulley, turned to meet the belt teeth arriving along the upper span.")
        var("Generator Pulley Grooves", R("Generator Pulley Groove Field", "body"), "The grooves of the generator pulley, unbounded along its shaft.")
        var("Drive Tooth Field", sub(d1, "Belt Tooth Radius"), "Field of a belt tooth in every groove of the drive pulley.")
        var("Belt Teeth on Drive Pulley", R("Drive Tooth Field", "body"), "Belt teeth at every groove of the drive pulley; only those on the wrapped side are kept.")
        var("Generator Tooth Field", sub(d2, "Belt Tooth Radius"), "Field of a belt tooth in every groove of the generator pulley.")
        var("Belt Teeth on Generator Pulley", R("Generator Tooth Field", "body"), "Belt teeth at every groove of the generator pulley; only those on the wrapped side are kept.")
        along_u = R("Upper Span Along Plane", "scalar field")
        along_l = R("Lower Span Along Plane", "scalar field")
        var("Upper Span Teeth Field", sub(sqrt(add(sq(sub(mod(add(along_u, "Tooth Phase Shift"), "Belt Pitch"), half("Belt Pitch"))),
                                                   sq(add(R("Upper Span Plane", "scalar field"), "Belt Tooth Depth")))), "Belt Tooth Radius"),
            "Round belt teeth one pitch apart along the upper span, the first where the span leaves the drive pulley. Negative inside a tooth.")
        var("Lower Span Teeth Field", sub(sqrt(add(sq(sub(mod(add(sub(along_l, "Lower Span Tooth Offset"), "Tooth Phase Shift"), "Belt Pitch"), half("Belt Pitch"))),
                                                   sq(add(R("Lower Span Plane", "scalar field"), "Belt Tooth Depth")))), "Belt Tooth Radius"),
            "Round belt teeth along the lower span, in step with the teeth that leave the drive pulley.")
        var("Upper Span Teeth", R("Upper Span Teeth Field", "body"), "The teeth of the upper span, unbounded.")
        var("Lower Span Teeth", R("Lower Span Teeth Field", "body"), "The teeth of the lower span, unbounded.")
        drive_cuts = [inter("Drive Pulley Grooves", face_slab_1), bore_1]
        big_cuts.append("Generator Pulley Grooves")
        belt_parts += [inter("Belt Teeth on Drive Pulley", "Drive Wrap Side", belt_slab), inter("Belt Teeth on Generator Pulley", "Generator Wrap Side", belt_slab),
                       inter("Upper Span Teeth", "After Span Start", "Before Span End", belt_slab), inter("Lower Span Teeth", "After Span Start", "Before Span End", belt_slab)]
    else:
        drive_cuts = [bore_1]
    var("Drive Pulley", subt(uni(*drive_parts), *drive_cuts),
        "PRINTED PART 5. The drive pulley, 16 teeth, HTD 5M. Its neck reaches through the cover to the inner race of bearing B and it is clamped in the shaft stack; its bore is printed under size and reamed with the rotor's. Prints on its front face: the back flange is coned so it needs no support.")
    var("Generator Pulley", subt(uni(*big_parts), *big_cuts),
        "PRINTED PART 6. The generator pulley: toothed rim, web with lightening holes and a hub bored and keyed for the generator's 5/8 in shaft. A 1/4-20 screw in a captive lock nut bears on the key and holds it on. Prints on its back face.")
    var("Belt", uni(*belt_parts), "PURCHASED. The timing belt: HTD 5M, 15 mm wide, a closed loop of the stock length. Its teeth are drawn round, in mesh with both pulleys and in step along both spans.")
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
        "PURCHASED. 1/4-20 x 3/4 hex head cap screw, used as the generator pulley's set screw. Its tip bears on the key; its head stands a little off the hub.")
    var("Set Screw Nut", subt(inter("Set Screw Hex Prism", box(NBIG, NBIG, add(gz, add("Nut Pocket Radius", L(0.006))), BIG, BIG, add(gz, add("Nut Pocket Radius", add("Nut Height", L(0.006)))))), nut_hole),
        "PURCHASED. 1/4-20 nylon-insert lock nut, the same as the housing's, held in the pocket in the generator pulley's hub. The set screw turns in it.")
    # the organisers' generator, for reference
    var("Generator Shaft", uni(gcyl("Generator Face Y", "Generator Pulley Hub End Y", half("Generator Shaft Diameter")),
                               box(sub(gx, half("Generator Key Size")), sub(sub("Generator Pulley Hub End Y", L(0.10)), "Generator Key Length"), gz,
                                   add(gx, half("Generator Key Size")), sub("Generator Pulley Hub End Y", L(0.10)), add(gz, "Key Top Radius"))),
        "REFERENCE. The generator's shaft and key, as the organisers give them: 5/8 in diameter, 2.06 in long, 3/16 in square key.")
    var("Generator Frame", uni(gcyl(sub("Generator Face Y", "Generator Frame Length"), "Generator Face Y", "Generator Frame Radius"),
                               box(sub(gx, L(2.6)), sub("Generator Face Y", mul("Generator Frame Length", 0.85)), "Ground Z",
                                   add(gx, L(2.6)), sub("Generator Face Y", mul("Generator Frame Length", 0.15)), gz)),
        "REFERENCE. Room taken by the generator's frame and feet: a cylinder and a block, not the real casting. It shows where the generator stands and that the housing clears it.")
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
        ("Shaft Nut", lambda: ge(sub(add("Shoulder End Y", "Shaft Thread Length"), "Coupling Nut Start Y"), mul("Shaft Thread Diameter", 0.9)),
         "The coupling nut has less than 0.9 diameters of thread on the shaft screw. Use thinner washers under it."),
        ("Shaft Clearances", lambda: all_of([le("Shaft Washer Diameter", sub("Bearing Outer Ring Bore", L(0.10))),
                                             le("Shaft Lock Washer Diameter", sub("Bearing Outer Ring Bore", L(0.10))),
                                             ge(sub("Shaft Opening Diameter", twice("Hub Boss Radius")), L(0.15)),
                                             le("Hub Boss Radius", half("Bearing Inner Ring Diameter")),
                                             le("Relief Inner Radius", half("Bearing Outer Ring Bore")),
                                             ge("Relief Outer Radius", add(half("Bearing Outer Diameter"), L(0.02)))]),
         "Something that turns with the shaft would touch something that does not. Keep both shaft washers 0.10 in inside the bearing outer ring bore, the shaft opening 0.15 in over the neck of the drive pulley, the hub boss inside the bearing inner ring, and the relief ring from inside the outer ring bore to 0.02 in past the bearing."),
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
        ("Stand", lambda: F(AND, ge(add(Ro, "Ground Clearance"), add(add(add("Pitch Radius", "Bar Slot Half Size"), "Nozzle Boss Wall"), L(0.03))),
                            le(add("Skid Offset", half("Skid Width")), Ro)),
         "The nozzle boss reaches the ground, or a skid sticks out past the housing. Raise Ground Clearance or lower Skid Offset."),
        ("Printer Fit", lambda: le("Largest Print Size", "Printer Bed Size"),
         "The housing body is larger than the printer bed. Lower Pitch Radius or raise Printer Bed Size for a larger printer."),
        ("Rim", lambda: ge(sub(sub("Pitch Radius", "Cup Semi Axis Long"), "Web Radius"), "Minimum Printable Wall"),
         "The cups cut through the rim into the lightening dish. Raise Rim Thickness."),
        ("Bucket Spacing", lambda: le(add("Bucket Thickness", L(0.08)), mul(sub("Pitch Radius", "Bucket Half Length"), div(6.2831853, R("Bucket Count", "scalar")))),
         "Buckets are closer than 0.08 in at the root. Lower Bucket Count or raise Pitch Radius."),
        ("Printable Walls", lambda: all_of([ge("Bucket Lip Thickness", "Minimum Printable Wall"), ge(mul("TPMS Wall Thickness", 0.95), "Minimum Printable Wall"),
                                            ge("Facesheet Thickness", "Minimum Printable Wall"), ge("Backplate Thickness", twice("Minimum Printable Wall")),
                                            ge("End Wall Thickness", twice("Minimum Printable Wall")), ge("Liner Rim Thickness", twice("Minimum Printable Wall")),
                                            le("Web Thickness", "Rotor Width")]),
         "A wall is thinner than the printer makes it (bucket lip, lattice wall, facesheet, liner back or rim, housing end wall), or the web is thicker than the rotor."),
        ("Liner Holes", lambda: all_of([ge("Endo Hole Diameter", "Minimum Printable Hole"), ge("Exo Hole Diameter", "Minimum Printable Hole"),
                                        ge("Endo Neck Clear Radius", add(half("Endo Hole Diameter"), "Hole Edge Clearance")),
                                        ge(sub(sub(mul("Unit Cell Size", 0.7071068), half("Endo Hole Diameter")), half("Exo Hole Diameter")), "Minimum Printable Wall")]),
         "A facesheet hole is too small to print, does not fit inside its channel opening, or leaves too little facesheet between holes. Lower the hole diameter or raise Unit Cell Size."),
        ("Drive Pulley", lambda: ge(sub(sub("Drive Pulley Outer Radius", "Belt Tooth Height"), half("Shaft Diameter")), L(0.09)),
         "There is less than 0.09 in of plastic between the grooves of the drive pulley and its bore. Raise Drive Pulley Teeth."),
        ("Belt Length", lambda: le(fabs(sub(add(add(mul(twice("Centre Distance"), cos("Belt Lean")),
                                                    mul(add("Drive Pulley Pitch Radius", "Generator Pulley Pitch Radius"), 3.14159265)),
                                                mul(mul(sub("Generator Pulley Pitch Radius", "Drive Pulley Pitch Radius"), div("Belt Lean", "Full Turn")), 12.5663706)),
                                            "Belt Length")), L(0.02)),
         "Centre Distance does not suit Belt Length and the two pulleys: the belt would be slack or would not go on. Work the distance out again (model/make_design.py does)."),
        ("Belt Clearance", lambda: all_of([ge(sub("Belt Back Y", "Pulley Face Margin"), add(add("Bolt Head Seat Y", "Bolt Head Height"), L(0.05))),
                                           ge("Centre Distance", add(add(Ro, "Generator Frame Radius"), L(0.30)))]),
         "The belt would rub on the heads of the cover bolts, or the generator's frame is closer than 0.30 in to the housing. Raise Pulley Running Gap, or use the next Belt Length up."),
        ("Generator Pulley", lambda: all_of([ge(sub("Pulley Hub Radius", add("Nut Pocket Radius", "Nut Height")), L(0.18)),
                                             ge(sub("Generator Pulley Rim Inner Radius", "Pulley Hub Radius"), L(0.50)),
                                             le(add("Pulley Face Width", "Pulley Hub Extension"), sub("Generator Shaft Length", L(0.30))),
                                             ge(half("Pulley Hub Extension"), L(0.36)),
                                             le(twice("Generator Pulley Outer Radius"), "Printer Bed Size")]),
         "The generator pulley does not work out: too little hub outside the captive nut (raise Pulley Hub Radius), no room for lightening holes, a hub longer than the generator's shaft, a set screw too close to the toothed face for a socket (raise Pulley Hub Extension to 0.72 in or more), or a pulley larger than the printer bed (lower Generator Pulley Teeth)."),
    ]
    for name, cond, msg in checks:
        var("Check " + name, F(VALID, cond(), Q(msg), "Check Message Type"), "Fails with a message when this rule is broken.")
    var("All Design Checks Pass", all_of([c() for _, c, _ in checks]), "True when every rule above holds.")
    nb.move_block("Check Message Type", "Endo Neck Clear Radius", True)
    log("checks")

    # ------------------------------------------------------------------------------------
    section("10 Visualization",
            "10 VISUALIZATION. The only bodies meant to be shown. Thirteen coloured groups make the assembly. "
            "The nine that are the motor itself are shown; the belt, the generator's pulley, its screw and "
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
        ("Shaft and Bearings", uni("Bearings", "Shaft Screw", "Shaft Washer", "Shaft Lock Washer", "Coupling Nut")),
        ("Fasteners", R("Fasteners")),
        ("Drive Pulley", R("Drive Pulley")),
        ("Generator Pulley", R("Generator Pulley")),
        ("Pulley Screw", uni("Set Screw", "Set Screw Nut")),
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
    # washers and the coupling nut that clamp the stack. The belt, the generator pulley and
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
        ("Shaft Front", uni("Shaft Washer", "Shaft Lock Washer", "Coupling Nut"), (0.0, 6.8, 0.0)),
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
for _n in ("Drive Pulley Neck Length", "Belt Plane Y", "Generator X", "Generator Z", "Belt Lean", "Span Remainder", "Back Face Offset", "Cover Boss Y", "Housing Outer Radius", "Liner Back Y", "Bolt Grip", "Bolt Z", "Nozzle Exit X",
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
