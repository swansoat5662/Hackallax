"""Single source of truth for the air motor: rig assumptions, fixed hardware and the
design variables that Dakota samples and optimises. Inch-pound-second units.

Nothing here has been measured. The event has published no rig details, so the
supply and the load are stated assumptions; change them here and rerun
dakota/run_study.py when the real values are known.
"""

# --- Rig assumptions (not design choices) --------------------------------------------
RIG = {
    "supply_psig": 90.0,        # regulated shop air at the inlet fitting with no flow
    "supply_temp_F": 68.0,      # air temperature in the supply line
    "ambient_psia": 14.696,
    "line_drop_psi": 10.0,      # pressure lost in hose and quick coupler ...
    "line_drop_scfm": 30.0,     # ... at this flow; the loss grows with flow squared
    "test_seconds": 30.0,       # length of the scored run, started from rest
    "rig_inertia_lb_in2": 0.50, # coupling and brake rotor the motor has to spin up too
}

# --- Model coefficients (engineering estimates, sampled in the LHS study) -----------
COEF = {
    "nozzle_cd": 0.97,          # discharge coefficient of the machined throat
    "nozzle_cv": 0.96,          # velocity coefficient of the nozzle
    "bucket_k": 0.75,           # relative velocity kept through the bucket (friction)
    "vent_coef": 0.045,         # bucket ventilation loss coefficient (Traupel form)
    "disc_cm": 0.0060,          # disc friction moment coefficient, both faces
    "bearing_drag_in_lbf": 0.020,  # running torque of two shielded R6 bearings
    "exhaust_k": 3.0,           # exhaust loss in velocity heads: window, turn, liner duct, outlet
}

# --- Fixed hardware and material ----------------------------------------------------
HW = {
    "shaft_dia": 0.375,         # shoulder screw, 3/8 in shoulder, 5/16-18 thread
    "bearing_od": 0.875,        # R6-2Z: 3/8 x 7/8 x 9/32 in
    "bearing_width": 0.28125,
    "shoulder_length": 1.25,    # standard shoulder screw length the stack is built on
    "clamp_gap": 0.03,          # shoulder stops this far short of the outer face of bearing B
    "min_hub_boss": 0.02,       # least hub boss that still clears the bearing outer ring
    "bearing_limit_rpm": 30000.0,   # 75% of the 40,000 rpm grease limit of an R6-2Z
    "density_lb_in3": 0.0459,   # PETG, printed solid (1.27 g/cm3)
    "strength_psi": 6500.0,     # PETG tensile strength in the layer plane (45 MPa)
    "modulus_psi": 300000.0,    # PETG tensile modulus (2.1 GPa)
    "poisson": 0.38,
    "burst_safety": 2.0,        # on stress at the running speed (1.41 on speed)
    "free_run_safety": 1.25,    # on stress if the brake lets go and the rotor runs away
    "bucket_margin": 1.4,       # buckets over the fewest that catch the whole jet
    "feed_ratio": 1.6,          # nozzle feed bore / throat diameter
    "min_wall": 0.032,          # two 0.4 mm extrusion widths
    "lip_thickness": 0.035,     # bucket lip and splitter edge
    "bucket_back": 0.060,       # wall behind the cup
    "cup_depth_ratio": 1.25,    # cup semi-axis along the jet / semi-axis across it
    "cup_length_ratio": 1.60,   # cup semi-axis along the radius / semi-axis across it
    "rim_thickness": 0.20,      # full-width ring under the buckets; keeps the cups out of the dish
    "hub_radius": 0.45,
    "tip_clearance": 0.10,      # rotor to chamber wall, radial
    "side_clearance": 0.08,     # rotor to chamber wall, each side
    "wall": 0.16,               # printed ring around the chamber: stops a shed bucket, not a burst hub
    "end_wall": 0.08,           # flat end walls of the body and the cover (2 mm)
}

# --- Exhaust liner on the back of the housing (Schwarz P core behind a perforated
# facesheet). The exhaust leaves through a window low in the back wall, runs up the gap
# between that wall and the facesheet, and leaves at the top.
LINER = {
    # Cubic Schwarz P cell; the core is one cell deep. liner.py picks the smallest of
    # these sizes whose corner-hole network can be tuned to the bucket passing frequency.
    "cell_sizes": [0.25, 0.28125, 0.3125, 0.34375, 0.375, 0.4375, 0.5],
    "tpms_wall": 0.032,         # two 0.4 mm extrusion widths
    "levelset": 0.0,            # equal air volume in the two channel networks
    "facesheet": 0.040,
    "duct_gap": 0.25,           # between the back wall of the housing and the facesheet
    "outlet_width": 3.5,        # opening at the top of the liner; its area (width x gap) is the
                                # smallest in the exhaust path and sets the back pressure
    "window_height": 0.56,      # height of the exhaust window at the bottom of the back wall
    "backplate": 0.065,         # solid back of the liner (two walls thick, airtight)
    "rim": 0.08,                # wall round the edge of the liner
    "duct_sound_level_db": 150.0,   # assumed sound level in the duct, for hole jetting loss
    "min_hole": 0.060,          # smallest hole FDM prints round (the thesis used 1/16 in)
    "hole_clearance": 0.005,    # hole edge to lattice wall
    "exhaust_temp_F": 26.0,     # mixed exhaust temperature, sets the sound speed
}

# --- Design variables: name -> (default, low, high, units, meaning) ------------------
DESIGN = {
    # Upper bound on the throat: 5/32 in is the largest that still leaves a feed bore of
    # 1.6 throats inside the nozzle nose and keeps the 1/4 NPT fitting from choking first.
    "throat_dia":    (0.125, 0.090, 0.156, "in",  "nozzle throat diameter"),
    "area_ratio":    (1.45,  1.00,  1.90,  "-",   "nozzle exit area / throat area"),
    "pitch_radius":  (1.90,  1.25,  2.75,  "in",  "rotor radius at the jet centreline"),
    "bucket_count":  (20,    12,    30,    "-",   "number of buckets"),
    "width_ratio":   (3.3,   2.6,   4.0,   "-",   "bucket width / jet diameter"),
    "exit_angle":    (20.0,  20.0,  35.0,  "deg", "bucket exit angle, also the print overhang"),
    "web_thickness": (0.22,  0.15,  0.45,  "in",  "rotor web thickness"),
    "speed_ratio":   (0.27,  0.12,  0.50,  "-",   "bucket speed / jet speed held by the brake"),
}

# Rig and coefficient ranges sampled (with the design held fixed) to show which
# unknowns move the result most: name -> (low, high)
UNCERTAIN = {
    "supply_psig":         (70.0, 120.0),
    "line_drop_psi":       (4.0, 20.0),
    "rig_inertia_lb_in2":  (0.1, 3.0),
    "nozzle_cv":           (0.92, 0.98),
    "bucket_k":            (0.60, 0.85),
    "vent_coef":           (0.02, 0.08),
    "bearing_drag_in_lbf": (0.01, 0.05),
}


def defaults():
    """Design variables at their default values."""
    return {k: v[0] for k, v in DESIGN.items()}
