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
    "charge_psig": 200.0,       # ASSUMED "full pressure" is the C202H's cut-out: 200 psi max, cut-in 160 (the owner's manual
                                # the specs link to). The specs' own figure is the tank's rating, below.
    "tank_rating_psig": 225.0,  # "rated 225 psi max": nothing on the engine may be rated lower, and the limits are reported there too
    "tank_gal": 20.0,           # each tank (2.67 ft3)
    "tank_count": 1,            # "one (possibly two or three)": designed for one
    "hose_count": 1,            # ASSUMED one outlet, pair of couplers and hose feeds the manifold, however many tanks
    "regulator_psig": 0.0,      # ASSUMED 0 = regulator wide open, hose at tank pressure; else its set pressure
    "blowdown_exponent": 1.25,  # ASSUMED p ~ density^n in the tank over 30 s: 1.0 warm walls, 1.4 no heat at all. Natural
                                # convection inside a 20 gal tank at 10 to 15 bar gives 1.2 to 1.3 for a 30 s discharge.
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
    "tube_entry_loss": 0.5,     # ASSUMED share of the tube's dynamic head lost where the air enters it from the manifold
    "tube_exit_loss": 0.5,      # share of the tube's dynamic head lost in the fitting and the nozzle's feed bore
    "friction_factor": 0.020,   # Darcy, smooth hose and tube at these Reynolds numbers
    "test_seconds": 30.0,       # the timed run, started from rest
    "peak_window_s": 1.0,       # the second score is the best 1 s average
    # Between the engine and the generator
    "coupling_inertia_lb_in2": 0.03,   # the small pulley and the belt, which the engine also has to spin up
    "noload_factor": 1.0,       # the generator's no-load torque against the "approx." figure in the specs
    "brush_drop_V": 1.0,        # ASSUMED volts lost at the brushes, on top of the specs' winding resistance: Baldor's performance
                                # table for the CDP3450 shows about 1 V more than current x resistance at 10 A
}

# --- The four generators offered (brushed permanent-magnet DC motors) -------------------
# kv, kt, winding resistance, no-load torque and continuous current are the organisers'
# table. Inertia and the Pittmans' viscous drag are from the makers' data sheets. The specs
# give no speed or overload limit: "overspeed" and "overcurrent" are ASSUMED multiples of
# the rated speed and of the continuous current that a 30 s run may reach. Baldor's own
# performance table for the CDP3450 runs to 29 A (three times its rated current) and gives
# no top speed. "overspeed" is also the most the generator may reach if the load comes
# open while the belt is on (g_gen_open in turbine.py).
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
                   "inertia_kg_m2": 3.20e-3,          # 10.9 lb in2. Baldor's catalogue page gives "Armature Inertia 10.926 lb-ft2",
                                                      # which for an armature of this size can only be lb in2.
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
    "generator": "baldor_1hp",  # chosen 1 Dec 2026: the 1 hp Baldor, turned through a belt
    # A flat belt, chosen 2 Dec 2026 in place of the toothed one: no teeth to print, no tooth whine, and under
    # an overload it slips instead of breaking. It works by friction, so it has to be fitted tight.
    "belt_efficiency": 0.96,    # flat belt on a small pulley, creep included; a direct coupling (ratio 1) loses nothing
    "belt_width_in": 0.75,      # 3/4 in
    "belt_thickness_in": 0.0625,   # 1/16 in
    "belt_density_lb_in3": 0.043,  # rubber or urethane on a fabric or cord core (1.2 g/cm3)
    "belt_friction": 0.40,      # ASSUMED rubber or urethane on a printed PETG face. With the wrap on the small pulley it
                                # decides how tight the belt must be fitted; 0.3 to 0.6 is the range to expect.
    "belt_service_factor": 1.3, # the belt carries this many times the pull of the best second before it slips
    "belt_working_lbf_per_in": 40.0,   # tension a cord or fabric cored flat belt of this thickness takes, per inch of width;
                                       # a plain elastic urethane belt takes about a quarter of it and would slip
    "small_pulley_dia": 1.00,   # on the engine's shaft: the smallest that leaves wall round the bore and suits a 1/16 in belt
    "big_pulley_kg_m2": 6.0e-4, # printed pulley on the generator's shaft (220 g with its flanges), which the engine also spins up
    # Both pulleys have a flange each side of the belt (the generator's were added 2 Dec 2026, so the belt cannot run
    # off it). The drive pulley on the engine's shaft, along the shaft: neck, back flange, 45 degree cone, face, and a
    # front flange as thick as a flange and its cone, which is what the generator pulley has in front of its face.
    "flange_thickness": 0.05, "flange_height": 0.10, "face_margin": 0.04, "running_gap": 0.04,
    "crown_height": 0.020,      # the generator pulley's face is this much larger in radius at its middle: the belt climbs to it and stays on
    # The generator, from Baldor's drawing 34LY5990 (type 3428P, NEMA 56C, checked against the drawing 2 Dec 2026): its body
    # is 5.81 in across and its fan cover, at the far end, 6.19 in; 14.58 in over all, so 12.52 in behind the mounting
    # face; the 4.500 in pilot stands 0.13 in proud of that face; four 3/8-16 holes on a 5.88 in circle. The base is
    # 6.75 x 5.50 x 0.25 in and starts 2.00 in behind the face, with six 0.34 in slots: 4.88 in apart across the shaft,
    # at 2.75, 5.75 and 6.75 in behind the face. The shaft is 3.50 +0.00 -0.06 in above the feet.
    "generator_body_radius": 3.1,   # the largest radius of the body (the fan cover); the engine's housing stands beside it
    "generator_frame_length": 12.52,
    "generator_frame_dia": 5.81, "generator_fan_cover_dia": 6.19,
    "generator_fan_cover_length": 2.3,   # scaled from the drawing, which does not dimension it
    "generator_pilot_dia": 4.5, "generator_pilot_height": 0.13, "generator_face_bolt_circle": 5.88,
    "generator_base_width": 6.75, "generator_base_length": 5.50, "generator_base_setback": 2.00, "generator_base_thickness": 0.25,
    "generator_foot_slot": 0.34, "generator_foot_spacing": 4.88, "generator_foot_setback": 2.75, "generator_foot_pitches": [3.00, 4.00],
    "generator_box_top": 4.01, "generator_box_setback": 3.36,   # the lead box on top: its top above the shaft, its middle from the far end
    "side_gap": 0.5,            # least gap between the engine's housing and the generator's body
    "belt_lengths_in": [x / 2 for x in range(40, 81)],   # inside lengths a flat belt is made to: 20 to 40 in by halves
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
    "clamp_gap": 0.05,          # the shoulder stops this far short of the front face of the drive pulley: the screw's
                                # +0.005 in on length, two bearings, two printed parts and their squeeze add up to 0.03 in
    "min_hub_boss": 0.02,       # least hub boss that still clears the bearing outer ring
    "hub_boss": 0.03,           # boss on the cover side of the rotor hub, against the inner race of bearing B
    "hub_boss_radius": 0.25,    # of that boss and of the drive pulley's neck: inside the bearing's inner ring (0.52 in across)
    # The hex nut clamps bearing, rotor, bearing and drive pulley, which fixes them along the shaft. Since 2 Dec 2026
    # the torque does not rely on that clamp: a flat on the shaft screw's shoulder meets a matching land printed in
    # the rotor's bore and in the drive pulley's, so neither can turn on the shaft (make_design.py works out what the
    # lands carry). The clamp's friction is still there, on top.
    "shaft_flat_depth": 0.047,  # 3/64 in below the shoulder's surface: the screw measures 0.325 in across the flat
    "shaft_flat_length": 2.10,  # from the thread end of the shoulder: under the drive pulley, bearing B and the front of the rotor's hub
    "rotor_land_length": 0.25,  # the land in the rotor's bore is in the front of the hub only, where the spin stress at the bore
                                # is under half its peak (rotor_fe.py checks it); the peak is at the print-bed face
    "land_corner_factor": 2.0,  # ASSUMED stress concentration at the two corners of the land, on the bore's hoop stress there
    "flat_clearance": 0.004,    # between the shaft's flat and the printed land
    "bore_clearance": 0.006,    # the two bores are modelled this much over 3/8 in, on diameter: printed holes come out small, and
                                # the shoulder measures 0.371 to 0.373 in. They are not reamed: a reamer would cut the land away.
    "land_setback": 0.20,       # the drive pulley's land stops this far short of its front face, clear of where a filed flat runs out
    "nut_torque_in_lbf": 20.0,  # on the shaft's hex nut: more would crush the printed hub
    "nut_factor": 0.20,         # torque = factor x thread diameter x clamp force (dry steel)
    "clamp_friction": (0.20, 0.15),   # steel on PETG (rotor to bearing B to pulley), steel on steel (through the screw's head and the nut)
    "bolt_torque_in_lbf": 20.0, # on the housing bolts and the pulley's screw, above what it takes to turn the lock nut
    "bearing_end_float": 0.02,  # axial gap in front of bearing B in its seat
    "seat_min_fraction": 0.60,  # least share of bearing A's width inside its printed seat: the rest stands into the chamber
                                # by the gap beside the rotor, which grows with the nozzle bar
    # the four housing bolts: the shortest standard length that passes the nut by two threads
    "bolt_lengths": [2.0, 2.25, 2.5, 2.75, 3.0, 3.5], "bolt_washer": 0.065, "bolt_nut": 0.3125,
    "bearing_limit_rpm": 30000.0,   # 75% of the 40,000 rpm grease limit of an R6-2Z
    "density_lb_in3": 0.0459,   # PETG, printed solid (1.27 g/cm3)
    "strength_psi": 6500.0,     # PETG tensile strength in the layer plane (45 MPa)
    "bore_stress_factor": 1.05, # the bore's peak hoop stress over the flat-disc formula, from the finite element check (rotor_fe.py)
    "web_min_ratio": 0.58,      # least web thickness / rotor width. The web lies on one face, so the rim's pull rolls the
                                # rim over as it spins; below this the bucket tips reach the back wall at the free-run
                                # speed and the rim's far edge carries as much stress as the bore (rotor_fe.py).
    "poisson": 0.38,
    "burst_safety": 2.0,        # on stress at the running speed (1.41 on speed)
    "free_run_safety": 1.25,    # on stress if the belt comes off and the rotor runs away
    "bucket_margin": 1.4,       # buckets over the fewest that catch the whole jet
    "feed_ratio": 1.6,          # nozzle feed bore / throat diameter
    "snout_wall": 0.07,         # least wall round the feed bore in the nozzle's square nose (the nose is the next 1/16 in up)
    "snout_clearance": 0.05,    # nose to the bucket tip circle: the rim grows 0.03 in at the free-run speed (rotor_fe.py).
                                # With the nose's width it sets how far the jet travels.
    "lip_thickness": 0.035,     # bucket lip
    "splitter_edge": 0.040,     # the land between the two cups at the bucket's face (1 mm), where they come closest. It was a knife
                                # edge that printed one 0.42 mm line wide, or not at all; widened 2 Dec 2026 so it prints. The cups
                                # are narrower by half of it each, and the strip of jet that meets it is turned less well.
    "bucket_back": 0.060,       # wall behind the cup
    "cup_depth_ratio": 1.25,    # cup semi-axis along the jet / semi-axis across it
    "cup_length_ratio": 1.60,   # cup semi-axis along the radius / semi-axis across it
    "rim_thickness": 0.20,      # full-width ring under the buckets, at the least; keeps the cups out of the dish
    "rim_min_wall": 0.04,       # wall left between the deepest reach of a cup and the dish: wide cups reach further in, and the rim grows to suit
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

# The design held from one revision to the next. The motor was sized by the Dakota study of 2 Dec 2026. Later
# changes to the parts (the land between the cups, the flat on the shaft) move the study's optimum a little, and a
# genetic algorithm does not land on the same point twice: run again, it offers a wheel 0.2 in larger and a
# shorter belt for under 1% more power. Three days before the build that is not worth new sizes for bought parts
# (the belt) and for the one machined part (the nozzle). So make_design.py starts from this design, changes only
# what a limit or the scores ask for on the grid of makeable sizes, and records the study's own optimum beside
# it. Set HELD_DESIGN to None to take the study's point instead.
HELD_DESIGN = {"throat_dia": 0.166, "area_ratio": 1.2020612570764986, "pitch_radius": 3.01, "bucket_count": 16,
               "width_ratio": 3.519977892283271, "exit_angle": 21.0, "web_thickness": 0.47, "load_ohm": 7.6744,
               "gear_ratio": 5.9411764705882355}

# Rig and coefficient ranges sampled (with the design held fixed) to show which
# unknowns move the result most: name -> (low, high)
UNCERTAIN = {
    "charge_psig":         (160.0, 200.0),     # cut-in to cut-out: how full the tank really is at the start
    "blowdown_exponent":   (1.1, 1.4),
    "friction_factor":     (0.014, 0.030),
    "tube_entry_loss":     (0.2, 0.8),
    "brush_drop_V":        (0.0, 2.0),
    "outlet_dia":          (0.14, 0.30),
    "coupler_dia":         (0.16, 0.25),
    "hose_length_ft":      (10.0, 50.0),
    "tube_length_in":      (8.0, 48.0),
    "tube_id":             (0.160, 0.180),
    "noload_factor":       (0.7, 1.5),
    "belt_efficiency":     (0.90, 0.98),
    "nozzle_cd":           (0.94, 0.99),
    "nozzle_cv":           (0.92, 0.98),
    "bucket_k":            (0.50, 0.85),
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
