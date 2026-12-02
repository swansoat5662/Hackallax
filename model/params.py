"""Single source of truth for the air motor: the organisers' rig, fixed hardware and the
design variables that Dakota samples and optimises. Inch-pound-second units unless a name
says otherwise (the generator data is in the SI units the organisers gave it in).

The rig is the one in "Hackallax Challenge Specs" (received 1 Dec 2026). Where the specs
leave a number out, the value here is an assumption and its comment says ASSUMED; those are
the questions for the organisers. Nothing here has been measured.
"""

# --- The rig (from the specs; ASSUMED marks what the specs do not say) -----------------
RIG = {
    # Air: a Husky C202H tank, charged, then the compressor is switched off and the engine
    # blows the tank down for the 30 s run.
    "charge_psig": 200.0,       # "full pressure": the C202H cuts out at 200 psi (owner's manual; cut-in 160)
    "tank_gal": 20.0,           # each tank (2.67 ft3)
    "tank_count": 1,            # "one (possibly two or three)": designed for one
    "regulator_psig": 0.0,      # ASSUMED 0 = regulator wide open, hose at tank pressure; else its set pressure
    "blowdown_exponent": 1.2,   # ASSUMED p ~ density^n in the tank over 30 s: 1.0 warm walls, 1.4 no heat at all
    "supply_temp_F": 68.0,      # the charged tank has cooled to the room
    "ambient_psia": 14.696,
    # The path to the nozzle: "1/4 in shop hose with 1/4 in industrial quick-disconnects feeds
    # a manifold with 1/4 NPT outlets. Your engine connects with 1/4 in OD push-to-connect tubing."
    "outlet_dia": 0.20,         # ASSUMED effective orifice of the compressor's regulator and outlet
    "coupler_dia": 0.20,        # ASSUMED effective orifice of one 1/4 in industrial quick-disconnect pair
    "coupler_count": 2,         # ASSUMED one at each end of the hose
    "hose_id": 0.25,            # "1/4 in shop hose"
    "hose_length_ft": 25.0,     # ASSUMED
    "tube_id": 0.17,            # 1/4 in OD push-to-connect tubing: 0.170 in bore (nylon, polyethylene; polyurethane is 0.160)
    "tube_length_in": 18.0,     # ASSUMED manifold to engine; ours to keep short
    "tube_exit_loss": 0.5,      # share of the tube's dynamic head lost in the fitting and the nozzle's feed bore
    "friction_factor": 0.020,   # Darcy, smooth hose and tube at these Reynolds numbers
    "test_seconds": 30.0,       # the timed run, started from rest
    "peak_window_s": 1.0,       # the second score is the best 1 s average
    # Between the engine and the generator
    "coupling_inertia_lb_in2": 0.03,   # the small pulley and the belt, which the engine also has to spin up
    "noload_factor": 1.0,       # the generator's no-load torque against the "approx." figure in the specs
}

# --- The four generators offered (brushed permanent-magnet DC motors) -------------------
# kv, kt, winding resistance, no-load torque and continuous current are the organisers'
# table. Inertia and the Pittmans' viscous drag are from the makers' data sheets. The specs
# give no speed or overload limit: "overspeed" and "overcurrent" are ASSUMED multiples of
# the rated speed and of the continuous current that a 30 s run may reach.
GENERATORS = {
    "pittman_12v": {"name": "Pittman 14203S010 (12 V)", "rated_W": 46.0, "rated_rpm": 3000.0, "kv_V_per_rpm": 0.00342,
                    "kt_Nm_per_A": 0.0327, "winding_ohm": 0.37, "noload_Nm": 0.011, "drag_Nm_s": 1.2e-5, "cont_A": 4.5,
                    "inertia_kg_m2": 2.1e-5, "shaft_dia": 0.2495, "shaft_length": 1.000, "key": 0.0, "key_length": 0.0, "centre_height": 0.0,
                    "overspeed": 2.0, "overcurrent": 2.0},
    "pittman_24v": {"name": "Pittman 14203S009 (24 V)", "rated_W": 46.0, "rated_rpm": 2950.0, "kv_V_per_rpm": 0.00685,
                    "kt_Nm_per_A": 0.0654, "winding_ohm": 1.38, "noload_Nm": 0.011, "drag_Nm_s": 1.2e-5, "cont_A": 2.8,
                    "inertia_kg_m2": 2.1e-5, "shaft_dia": 0.2495, "shaft_length": 1.000, "key": 0.0, "key_length": 0.0, "centre_height": 0.0,
                    "overspeed": 2.0, "overcurrent": 2.0},
    "baldor_1hp": {"name": "Baldor CDP3450 (1 hp, 90 V)", "rated_W": 746.0, "rated_rpm": 2500.0, "kv_V_per_rpm": 0.0333,
                   "kt_Nm_per_A": 0.318, "winding_ohm": 0.425, "noload_Nm": 0.22, "drag_Nm_s": 0.0, "cont_A": 9.7,
                   "inertia_kg_m2": 3.20e-3,          # 10.9 lb in2 (a distributor's copy of the Baldor data)
                   "shaft_dia": 0.625, "shaft_length": 2.06, "key": 0.1875, "key_length": 1.38, "centre_height": 3.47,
                   "overspeed": 1.5, "overcurrent": 2.0},
    "baldor_2hp": {"name": "Baldor CDP3590 (2 hp, 180 V)", "rated_W": 1492.0, "rated_rpm": 2500.0, "kv_V_per_rpm": 0.0715,
                   "kt_Nm_per_A": 0.682, "winding_ohm": 0.494, "noload_Nm": 0.48, "drag_Nm_s": 0.0, "cont_A": 10.0,
                   "inertia_kg_m2": 8.88e-3,          # 30.3 lb in2 (same source)
                   "shaft_dia": 0.875, "shaft_length": 2.13, "key": 0.1875, "key_length": 1.38, "centre_height": 3.47,
                   "overspeed": 1.5, "overcurrent": 2.0},
}
# The load bank: resistors the organisers can wire in series and parallel (1,000 W each).
LOAD_BANK = {"ohms": [1.0] * 6 + [10.0] * 4 + [33.0] * 2, "watts_each": 1000.0}

# How the engine drives the generator (gear_ratio in DESIGN: engine speed / generator speed).
DRIVE = {
    "generator": "baldor_1hp",  # chosen 1 Dec 2026: the 1 hp Baldor, turned through a timing belt
    "belt_efficiency": 0.95,    # timing belt; a direct coupling (ratio 1) loses nothing
    "belt_pitch_mm": 5.0,       # HTD 5M, 15 mm wide: common, strong enough, and its teeth print well
    "belt_width_mm": 15.0,
    "small_pulley_teeth": 16,   # on the engine's shaft: the fewest teeth that leave wall round a 3/8 in bore
    "big_pulley_kg_m2": 4.0e-4, # printed pulley on the generator's shaft, which the engine also spins up
    # the drive pulley on the engine's shaft, along the shaft: neck, back flange, 45 degree cone, toothed face, front flange
    "flange_thickness": 0.05, "flange_height": 0.08, "face_margin": 0.04, "running_gap": 0.04,
    "generator_body_radius": 3.4,   # the 56C frame is about 6.6 in across; the engine stands beside it
    "side_gap": 0.6,            # least gap between the engine's housing and the generator's frame
    "belt_lengths_mm": [350, 375, 400, 425, 450, 475, 500, 525, 535, 550, 565, 575, 600, 615, 635, 650, 670,
                        700, 710, 740, 750, 800, 835, 850, 890, 900, 925, 950, 1000, 1050, 1125, 1200],   # stock HTD 5M lengths
}

# --- Model coefficients (engineering estimates, sampled in the LHS study) -----------
COEF = {
    "nozzle_cd": 0.97,          # discharge coefficient of the machined throat
    "nozzle_cv": 0.96,          # velocity coefficient of the nozzle
    "bucket_k": 0.75,           # relative velocity kept through the bucket (friction)
    "vent_coef": 0.045,         # bucket windage coefficient: a central estimate. Published figures for a
                                # shielded and for an open wheel bracket it at roughly 0.01 and 0.11, and
                                # it decides the free-run speed, so it is the first thing to measure.
    "disc_cm": 0.0060,          # disc friction moment coefficient, both faces
    "bearing_drag_in_lbf": 0.040,  # running torque of two shielded, greased R6 bearings at speed
    "splitter_loss": 0.25,      # share of its momentum the strip of jet that meets the splitter edge loses
    "exhaust_k": 3.0,           # exhaust loss in velocity heads: window, turn, liner duct, outlet
}

# --- Fixed hardware and material ----------------------------------------------------
HW = {
    "shaft_dia": 0.375,         # shoulder screw, 3/8 in shoulder, 5/16-18 thread
    "bearing_width": 0.28125,   # R6-2Z: 3/8 x 7/8 x 9/32 in
    "shoulder_lengths": [1.25, 1.5, 1.75, 2.0, 2.25, 2.5, 2.75, 3.0],   # standard 3/8 in shoulder screws
    "clamp_gap": 0.03,          # shoulder stops this far short of the outer face of bearing B
    "min_hub_boss": 0.02,       # least hub boss that still clears the bearing outer ring
    "hub_boss": 0.03,           # boss on the cover side of the rotor hub, against the inner race of bearing B
    "bearing_end_float": 0.02,  # axial gap in front of bearing B in its seat
    "bearing_limit_rpm": 30000.0,   # 75% of the 40,000 rpm grease limit of an R6-2Z
    "density_lb_in3": 0.0459,   # PETG, printed solid (1.27 g/cm3)
    "strength_psi": 6500.0,     # PETG tensile strength in the layer plane (45 MPa)
    "poisson": 0.38,
    "burst_safety": 2.0,        # on stress at the running speed (1.41 on speed)
    "free_run_safety": 1.25,    # on stress if the brake lets go and the rotor runs away
    "bucket_margin": 1.4,       # buckets over the fewest that catch the whole jet
    "feed_ratio": 1.6,          # nozzle feed bore / throat diameter
    "lip_thickness": 0.035,     # bucket lip
    "splitter_edge": 0.0165,    # the splitter is modelled sharp; it prints one 0.42 mm extrusion wide
    "bucket_back": 0.060,       # wall behind the cup
    "cup_depth_ratio": 1.25,    # cup semi-axis along the jet / semi-axis across it
    "cup_length_ratio": 1.60,   # cup semi-axis along the radius / semi-axis across it
    "rim_thickness": 0.20,      # full-width ring under the buckets; keeps the cups out of the dish
    "hub_radius": 0.45,
    "tip_clearance": 0.10,      # rotor to chamber wall, radial
    "nozzle_bars": [0.75, 0.875, 1.0],   # square bar sizes the nozzle can be cut from
    "nozzle_clamp_gap": 0.006,  # the chamber is this much wider than the nozzle bar, each side
    "min_side_clearance": 0.06, # least gap beside the rotor; with the two above it picks the bar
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
    "tpms_wall": 0.035,         # nominal; the built wall is up to 5% thinner, still two 0.42 mm widths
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
    "hole_clearance": 0.010,    # hole edge to lattice wall: more than the printer's error
}

# --- Design variables: name -> (default, low, high, units, meaning) ------------------
DESIGN = {
    "throat_dia":    (0.125, 0.080, 0.200, "in",  "nozzle throat diameter"),
    "area_ratio":    (1.80,  1.00,  3.00,  "-",   "nozzle exit area / throat area"),
    "pitch_radius":  (1.90,  1.25,  3.60,  "in",  "rotor radius at the jet centreline"),
    "bucket_count":  (20,    12,    36,    "-",   "number of buckets"),
    "width_ratio":   (3.3,   2.6,   4.0,   "-",   "bucket width / jet diameter at full tank pressure"),
    "exit_angle":    (20.0,  20.0,  35.0,  "deg", "bucket exit angle, also the print overhang"),
    "web_thickness": (0.22,  0.15,  0.60,  "in",  "rotor web thickness"),
    "load_ohm":      (8.0,   0.5,   80.0,  "ohm", "load resistor across the generator"),
    "gear_ratio":    (5.0,   2.0,   9.0,   "-",   "engine speed / generator speed: belt pulley teeth, large / small"),
}

# Rig and coefficient ranges sampled (with the design held fixed) to show which
# unknowns move the result most: name -> (low, high)
UNCERTAIN = {
    "charge_psig":         (160.0, 200.0),     # cut-in to cut-out: how full the tank really is at the start
    "blowdown_exponent":   (1.0, 1.4),
    "outlet_dia":          (0.14, 0.30),
    "coupler_dia":         (0.16, 0.25),
    "hose_length_ft":      (10.0, 50.0),
    "tube_length_in":      (8.0, 48.0),
    "tube_id":             (0.160, 0.180),
    "noload_factor":       (0.7, 1.5),
    "belt_efficiency":     (0.90, 0.98),
    "nozzle_cd":           (0.94, 0.99),
    "nozzle_cv":           (0.92, 0.98),
    "bucket_k":            (0.60, 0.85),
    "splitter_loss":       (0.10, 0.50),
    "vent_coef":           (0.01, 0.11),
    "disc_cm":             (0.004, 0.009),
    "bearing_drag_in_lbf": (0.02, 0.10),
    "exhaust_k":           (1.5, 8.0),
    "strength_psi":        (4500.0, 6500.0),   # printed PETG against the bulk figure
}


def defaults():
    """Design variables at their default values."""
    return {k: v[0] for k, v in DESIGN.items()}
