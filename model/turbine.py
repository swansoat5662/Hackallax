"""Analytical model of the single-jet Pelton air motor on the organisers' rig.

evaluate(design, rig=None, coef=None, hw=None) returns every response used for sizing:
the two scores (electrical power into the load resistor, averaged over the 30 s run and
over its best second), plus the stress, bearing-speed, bucket-spacing, nozzle-expansion and
generator margins. Inputs are inch-pound-second (see params.py); the physics is done in SI
and converted back.

Model, in order:
  tank     a charged tank that blows down with the compressor off: p ~ density^n
  path     compressor outlet, quick-disconnects, hose and push-to-connect tube; the nozzle
           gets a fixed fraction of the feed pressure while it is choked (supply.py)
  jet      it leaves the nozzle where the square nose meets the bucket tip circle, which is
           further from the buckets than the nozzle's centreline would allow; the loss grows
           with that distance
  nozzle   choked converging-diverging nozzle, isentropic to the exit, velocity
           coefficient; jet speed is the momentum-equivalent speed after the jet
           settles to casing pressure. Below the choking pressure it runs as a venturi.
  bucket   Pelton momentum change (V - U)(1 + k cos beta2) with capture losses for
           bucket width, bucket count, wheel curvature, lip cutting and stand-off
  losses   bucket windage, disc friction and bearing drag, in casing air whose
           temperature follows from the energy balance
  drive    a direct coupling, or a belt of the given ratio and efficiency
  load     a permanent-magnet DC generator on a resistor: voltage follows speed, current
           follows voltage less a brush drop, brake torque follows current. Only V^2/R in
           the resistor scores.
  faults   the belt off (the wheel alone, tank full) and the load circuit open with the belt
           on (the wheel turning an unloaded generator): each is a limit
  run      (I_rotor + I_drive) dw/dt = T_jet - T_loss - T_brake and dm/dt = -flow,
           integrated from rest for the run

Pure standard library so Dakota can start it quickly.
"""
import math

try:
    from . import params, supply
except ImportError:          # run as a script or from the Dakota driver
    import params
    import supply

GAMMA, R_AIR, CP = 1.4, 287.05, 1004.7
IN, PSI, LBM = 0.0254, 6894.757, 0.45359237
HP, FT_LBF, IN_LBF = 745.69987, 1.3558179, 0.11298483
RHO_STD = 1.2041                  # kg/m3 at 68 F, 14.696 psia
CFM = 4.719474e-4                 # m3/s
GAL = 3.785411784e-3              # m3
CHOKE = math.sqrt(GAMMA) * (2 / (GAMMA + 1)) ** ((GAMMA + 1) / (2 * (GAMMA - 1)))
P_CRIT = ((GAMMA + 1) / 2) ** (GAMMA / (GAMMA - 1))       # p0 / p at Mach 1
N_P, N_W = 14, 240                # pressures and speeds the turbine's torque is tabulated at


def kgs_from_scfm(q):
    return q * CFM * RHO_STD


def mach_from_area_ratio(ar):
    """Supersonic Mach number for exit area / throat area (1 gives Mach 1)."""
    if ar <= 1.0 + 1e-9:
        return 1.0
    lo, hi = 1.0, 6.0
    for _ in range(60):
        m = 0.5 * (lo + hi)
        a = (1 / m) * ((2 / (GAMMA + 1)) * (1 + 0.5 * (GAMMA - 1) * m * m)) ** (
            (GAMMA + 1) / (2 * (GAMMA - 1)))
        lo, hi = (m, hi) if a < ar else (lo, m)
    return 0.5 * (lo + hi)


def bucket_geometry(d, hw, jet_dia_in):
    """Cup and rotor dimensions (inches) from the design and the jet diameter."""
    # across both cups, lip to lip: a fixed size once the design is rounded, else a ratio of the jet
    w = d.get("bucket_width_in") or d["width_ratio"] * jet_dia_in
    beta = math.radians(d["exit_angle"])
    chi = math.atan(hw["cup_depth_ratio"] * math.tan(beta))   # ellipse parameter at the lip
    land = hw.get("splitter_edge", 0.0)               # flat between the two cups at the bucket's face
    b = (w - land) / (4 * math.cos(chi))              # cup semi-axis across the jet (axial)
    c = hw["cup_depth_ratio"] * b                     # along the jet
    a = hw["cup_length_ratio"] * b                    # along the radius
    half_len = a * math.cos(chi)                      # cup opening, half length along the radius
    g = {
        "bucket_width": w, "cup_b": b, "cup_c": c, "cup_a": a, "chi_deg": math.degrees(chi),
        "cup_offset": c * math.sin(chi),              # cup centre ahead of the bucket face
        "cup_spacing": b * math.cos(chi) + land / 2,  # cup centre off the mid-plane
        "splitter_land": land,
        "cup_depth": c * (1 - math.sin(chi)),
        "rotor_width": w + 2 * hw["lip_thickness"],
        "tip_radius": d["pitch_radius"] + half_len + hw["lip_thickness"],
        "disc_radius": d["pitch_radius"] - 0.5 * half_len,
        "bucket_thickness": c * (1 - math.sin(chi)) + hw["bucket_back"],
        "bucket_half_length": half_len + hw["lip_thickness"],
    }
    # the rim: the least thickness, or what leaves a wall between the inner end of the cups and the dish, to 0.01 in
    g["rim_thickness"] = max(hw["rim_thickness"], math.ceil((a - 0.5 * half_len + hw["rim_min_wall"]) * 100 - 1e-9) / 100)
    g["web_radius"] = g["disc_radius"] - g["rim_thickness"]
    g["chamber_radius"] = g["tip_radius"] + hw["tip_clearance"]
    # The chamber is made as wide as the nozzle bar so the flat cover can hold the bar
    # down: the smallest standard bar that still leaves the least gap beside the rotor.
    gap = hw["nozzle_clamp_gap"]
    bars = [b for b in hw["nozzle_bars"] if b / 2 + gap - g["rotor_width"] / 2 >= hw["min_side_clearance"] - 1e-9]
    g["nozzle_bar"] = min(bars) if bars else max(hw["nozzle_bars"])
    g["side_clearance"] = g["nozzle_bar"] / 2 + gap - g["rotor_width"] / 2
    g["chamber_width"] = g["nozzle_bar"] + 2 * gap
    return g


def rotor_mass(d, hw, g):
    """Mass (lb) and polar inertia (lb in2) of the printed rotor, and bucket mass (lb)."""
    rho, wr = hw["density_lb_in3"], g["rotor_width"]
    s = math.sin(math.radians(g["chi_deg"]))
    # One bucket is half an ellipse (thickness along the jet, half length along the radius)
    # carried straight across the rotor width, less its two cups. The share of it beyond
    # the disc radius is the bucket; the rest is counted with the disc.
    env = 0.5 * math.pi * g["bucket_thickness"] * g["bucket_half_length"] * wr
    cup = math.pi * g["cup_a"] * g["cup_b"] * g["cup_c"] * (2 / 3 - s + s ** 3 / 3)
    h = min((d["pitch_radius"] - g["disc_radius"]) / g["bucket_half_length"], 1.0)
    beyond = 0.5 + (h * math.sqrt(1 - h * h) + math.asin(h)) / math.pi
    m_b = rho * max(beyond * env - 2 * cup, 0.25 * env)        # one bucket, outside the rim
    n = d["bucket_count"]
    r_i, r_h, r_w, r_d = hw["shaft_dia"] / 2, hw["hub_radius"], g["web_radius"], g["disc_radius"]
    rings = [(r_i, r_h, wr), (r_h, r_w, d["web_thickness"]), (r_w, r_d, wr)]
    mass = n * m_b
    inertia = n * m_b * (d["pitch_radius"] ** 2 + 0.2 * g["bucket_half_length"] ** 2)
    for ri, ro, t in rings:
        m = rho * math.pi * (ro * ro - ri * ri) * t
        mass += m
        inertia += 0.5 * m * (ro * ro + ri * ri)
    m_rim = rho * math.pi * (r_d * r_d - r_w * r_w) * wr
    return mass, inertia, m_b, m_rim


def nose_size(d, hw):
    """Width of the nozzle's square nose (in): the built size if the design carries one, else the next
    1/16 in that leaves the least wall round the feed bore."""
    if d.get("snout_size_in"):
        return d["snout_size_in"]
    return math.ceil((hw["feed_ratio"] * d["throat_dia"] + 2 * hw["snout_wall"]) * 16 - 1e-9) / 16


def nose_standoff(d, hw, tip_radius):
    """Distance (in) from the nozzle's exit to the point where the jet's centreline touches the pitch
    circle. The nose is square and runs tangent to the pitch circle, so it has to stop where its inner
    edge reaches the tip circle, less a clearance."""
    edge = d["pitch_radius"] - nose_size(d, hw) / 2
    return math.sqrt(max((tip_radius + hw["snout_clearance"]) ** 2 - edge * edge, 0.0))


def generator(d, rig):
    """The chosen generator's data, with the drive ratio and efficiency that go with the design."""
    gen = dict(params.GENERATORS[d.get("generator") or params.DRIVE["generator"]])
    ratio = max(float(d["gear_ratio"]), 1.0)
    gen["ratio"] = ratio
    gen["efficiency"] = 1.0 if ratio <= 1.0 + 1e-9 else rig.get("belt_efficiency", params.DRIVE["belt_efficiency"])
    gen["ke"] = gen["kv_V_per_rpm"] * 30 / math.pi             # V s/rad, equal to kt for a PM machine
    gen["friction"] = gen["noload_Nm"] * rig["noload_factor"]
    return gen


def evaluate(design, rig=None, coef=None, hw=None, detail=False):
    d = dict(params.defaults(), **design)
    rig = dict(params.RIG, **(rig or {}))
    cf = dict(params.COEF, **(coef or {}))
    hw = dict(params.HW, **(hw or {}))
    d["bucket_count"] = int(round(d["bucket_count"]))
    gen = generator(d, rig)
    out = {}

    # ---- tank and the path to the nozzle -----------------------------------------------
    p_amb = rig["ambient_psia"] * PSI
    p_full = (rig["charge_psig"] + rig["ambient_psia"]) * PSI
    t_full = (rig["supply_temp_F"] - 32) / 1.8 + 273.15
    volume = rig["tank_gal"] * rig["tank_count"] * GAL
    m_full = p_full * volume / (R_AIR * t_full)
    n_poly = rig["blowdown_exponent"]
    p_reg = (rig["regulator_psig"] + rig["ambient_psia"]) * PSI if rig["regulator_psig"] > 0 else None
    a_t = math.pi / 4 * (d["throat_dia"] * IN) ** 2
    kappa, path_limited = supply.recovery(cf["nozzle_cd"] * a_t, rig)
    mach = mach_from_area_ratio(d["area_ratio"])
    tr = 1 + 0.5 * (GAMMA - 1) * mach * mach
    a_e = d["area_ratio"] * a_t
    exit_dia = d["throat_dia"] * math.sqrt(d["area_ratio"])
    ln = params.LINER
    duct_area = ln["duct_gap"] * ln["outlet_width"] * IN * IN
    n = d["bucket_count"]
    beta = math.radians(d["exit_angle"])
    t_bearing = cf["bearing_drag_in_lbf"] * IN_LBF

    def nozzle(p0, t0, p_c):
        """Flow (kg/s), jet speed (m/s), jet temperature (K), fully expanded jet diameter (m) and
        exit pressure / casing pressure, for the stagnation state at the nozzle."""
        if p0 > P_CRIT * p_c * 1.02:                          # choked: supersonic to the exit
            mdot = cf["nozzle_cd"] * a_t * CHOKE * p0 / math.sqrt(R_AIR * t0)
            p_e, t_e = p0 * tr ** (-GAMMA / (GAMMA - 1)), t0 / tr
            v = cf["nozzle_cv"] * mach * math.sqrt(GAMMA * R_AIR * t_e) + (p_e - p_c) * a_e / mdot
            v = max(v, 1.0)
            expansion = p_e / p_c
        else:                                                 # a venturi: subsonic, leaves at casing pressure
            ratio = max(p0 / p_c, 1.0 + 1e-6)
            m_e = math.sqrt(2 / (GAMMA - 1) * (ratio ** ((GAMMA - 1) / GAMMA) - 1))
            m_t = min(1.0, m_e * d["area_ratio"])             # the throat runs faster than the exit, up to Mach 1
            mdot = cf["nozzle_cd"] * a_t * supply.flux(m_t) * p0 / math.sqrt(R_AIR * t0)
            v = cf["nozzle_cv"] * m_e * math.sqrt(GAMMA * R_AIR * t0 / (1 + 0.5 * (GAMMA - 1) * m_e * m_e))
            v = max(v, 1.0)
            expansion = 1.0
        t_j = max(t0 - v * v / (2 * CP), 90.0)
        d_fe = math.sqrt(4 * mdot / (math.pi * (p_c / (R_AIR * t_j)) * v))
        return mdot, v, t_j, d_fe, expansion

    def stage(p0, t0, g):
        """Everything about the turbine at one supply state. g is the bucket geometry, or None
        to size the buckets for the jet of this state. The casing is full of mixed exhaust:
        its temperature follows from the energy balance (the air arrives with the supply's
        total temperature and leaves having given up the shaft work), and its pressure is
        one velocity head at the smallest section of the exhaust path times exhaust_k."""
        t_exh, st = t0 - 45.0, {}
        for _ in range(3):
            rho_x = p_amb / (R_AIR * max(t_exh, 150.0))
            mdot, v_j, t_j, d_fe, expansion = nozzle(p0, t0, p_amb)      # first with no back pressure
            dp_exh = cf["exhaust_k"] * 0.5 * rho_x * (mdot / (rho_x * duct_area)) ** 2
            p_c = p_amb + dp_exh
            mdot, v_j, t_j, d_fe, expansion = nozzle(p0, t0, p_c)
            gg = g or bucket_geometry(d, hw, d_fe / IN)
            plume = 1 + 0.15 * abs(math.log(expansion))                  # jet spreads when mismatched
            d_eff = d_fe * plume
            a_j = math.sqrt(GAMMA * R_AIR * t_j)
            r_p, r_t, r_d = d["pitch_radius"] * IN, gg["tip_radius"] * IN, gg["disc_radius"] * IN
            width_ratio_eff = gg["bucket_width"] * IN / d_eff
            eta_w = (1 - 0.08 * ((3.3 - width_ratio_eff) / 0.7) ** 2 if width_ratio_eff < 3.3
                     else 1 - 0.01 * (width_ratio_eff - 3.3))
            eta_cut = 1 - 0.5 * n * hw["lip_thickness"] * IN / (2 * math.pi * r_p)
            eta_m = 1 - d_eff / (2 * r_p)
            standoff = nose_standoff(d, hw, gg["tip_radius"]) * IN
            eta_s = 1 - 0.012 * standoff / (exit_dia * IN)
            eta_x = 1 - 0.03 * abs(math.log(expansion))
            # The splitter has a flat land between the two cups, wide enough to print. The strip of
            # jet that meets it (4/pi x land / jet diameter of the jet area) is turned less well.
            eta_split = 1 - cf["splitter_loss"] * min(4 / math.pi * hw["splitter_edge"] * IN / d_eff, 1.0)
            eta_fixed = max(eta_w, 0.3) * eta_cut * eta_m * eta_s * eta_x * eta_split
            cos_phi = min((r_p + d_eff / 2) / r_t, 0.9999)
            phi = math.acos(cos_phi)
            blade_len = math.sqrt(2 * gg["bucket_half_length"] * gg["rotor_width"]) * IN

            def torque(w, mdot=mdot, v_j=v_j, a_j=a_j, eta_fixed=eta_fixed, phi=phi, p_c=p_c,
                       r_p=r_p, r_t=r_t, r_d=r_d, blade_len=blade_len):
                """At speed w: net shaft torque before the brake (N m), the bucket force (N), the
                casing temperature that goes with it (K) and the windage and disc torques (N m)."""
                u = w * r_p
                rel = v_j - u
                if rel <= 0:
                    force = 0.0
                else:
                    psi = 2 * phi - 2 * (u * r_t / (r_p * v_j)) * math.sin(phi)
                    n_min = 2 * math.pi / psi if psi > 1e-6 else 1e9
                    k = cf["bucket_k"] * (1 - 0.10 * max(rel / a_j - 1, 0.0))
                    force = mdot * eta_fixed * min(n / n_min, 1.0) * rel * (1 + k * math.cos(beta))
                drive = force * r_p - (t_bearing if w > 0 else 0.0)
                temp = t0
                for _ in range(4):
                    rho = p_c / (R_AIR * temp)
                    t_vent = cf["vent_coef"] * rho * (w * r_t) ** 2 * r_t * 2 * r_p * blade_len
                    t_disc = 0.5 * cf["disc_cm"] * rho * w * w * r_d ** 5
                    net = drive - t_vent - t_disc
                    temp = max(t0 - max(net, 0.0) * w / (mdot * CP), 150.0)
                return net, force, temp, t_vent, t_disc

            # the exhaust temperature that goes with a brake holding the wheel near its best speed
            t_exh = torque(0.25 * v_j / r_p)[2]
            st = {"mdot": mdot, "v_j": v_j, "t_j": t_j, "d_fe": d_fe, "expansion": expansion, "p_c": p_c,
                  "dp_exh": dp_exh, "v_duct": mdot / (rho_x * duct_area), "eta_fixed": eta_fixed, "phi": phi,
                  "torque": torque, "g": gg, "p0": p0, "t0": t0}
        return st

    # ---- the turbine along the blow-down: tank pressures from full down to nearly empty ------
    def feed(p_tank):
        return min(p_tank, p_reg) if p_reg else p_tank

    def tank_temp(p_tank):
        return t_full * (p_tank / p_full) ** ((n_poly - 1) / n_poly)

    first = stage(kappa * feed(p_full), t_full, None)        # the buckets are sized for the jet of a full tank
    g = first["g"]
    d_sized = dict(d, bucket_width_in=g["bucket_width"])
    mass, inertia, m_b, m_rim = rotor_mass(d_sized, hw, g)
    r_p, r_t, r_d, r_w = (d["pitch_radius"] * IN, g["tip_radius"] * IN, g["disc_radius"] * IN, g["web_radius"] * IN)
    p_low = 1.25 * p_amb
    log_step = math.log(p_full / p_low) / (N_P - 1)
    grid = [p_full * math.exp(-i * log_step) for i in range(N_P)]
    stages = [first] + [stage(kappa * feed(p), tank_temp(p), g) for p in grid[1:]]
    w_max = 1.6 * first["v_j"] / r_p
    table = [[st["torque"](j * w_max / N_W)[0] for j in range(N_W + 1)] for st in stages]
    flows = [st["mdot"] for st in stages]

    def at(p_tank, w):
        """Net turbine torque (N m) and flow (kg/s) at a tank pressure and a speed."""
        x = min(max(math.log(p_full / max(p_tank, p_low)) / log_step, 0.0), N_P - 1 - 1e-9)
        i = int(x)
        fx = x - i
        y = min(max(w, 0.0), w_max) * N_W / w_max
        j = min(int(y), N_W - 1)
        fy = y - j
        a, b = table[i], table[i + 1]
        tq = (a[j] + (a[j + 1] - a[j]) * fy) * (1 - fx) + (b[j] + (b[j + 1] - b[j]) * fy) * fx
        return tq, flows[i] * (1 - fx) + flows[i + 1] * fx

    # ---- drive, generator and load ---------------------------------------------------------
    ratio, eff = gen["ratio"], gen["efficiency"]
    r_load = max(d["load_ohm"], 0.05)
    r_loop = r_load + gen["winding_ohm"]
    v_brush = rig.get("brush_drop_V", 0.0)
    t_fric = gen["friction"] / (ratio * eff)
    i_gen = gen["inertia_kg_m2"] + (params.DRIVE["big_pulley_kg_m2"] if ratio > 1.0 + 1e-9 else 0.0)
    i_tot = ((inertia + rig["coupling_inertia_lb_in2"] + 0.004) * LBM * IN * IN      # rotor, drive and shaft assembly
             + i_gen / (ratio * ratio))

    def amps(w):
        """Current in the load (A) at the engine speed w: the generator's EMF less the brush drop, round the loop."""
        return max(gen["ke"] * w / ratio - v_brush, 0.0) / r_loop

    def brake(w, loaded=True):
        """Torque the drive takes from the engine's shaft (N m) at the speed w, the generator's own friction
        included. loaded=False is the load circuit open: no current, so friction and drag only."""
        t_gen = (gen["ke"] * amps(w) if loaded else 0.0) + gen["drag_Nm_s"] * w / ratio
        return t_gen / (ratio * eff) + t_fric

    def rates(w, m):
        p_tank = p_full * (m / m_full) ** n_poly
        tq, mdot = at(p_tank, w)
        if p_tank <= p_low:
            mdot = 0.0
        net = tq - (brake(w) if w > 0 else min(t_fric, max(tq, 0.0)))
        return net / i_tot, -mdot

    dt, t_end = 0.005, rig["test_seconds"]
    steps = int(round(t_end / dt))
    w, m = 0.0, m_full
    power = [0.0] * (steps + 1)                                # scored electrical power at each step
    speeds, masses = [0.0] * (steps + 1), [m_full] * (steps + 1)
    w_peak = shaft_peak = shaft_energy = ratio_peak = 0.0
    trace = [(0.0, 0.0, 0.0, 0.0, rig["charge_psig"])]         # time s, engine rpm, shaft hp, load W, tank psig
    w_half = p_half = 0.0
    for i in range(steps):
        k1 = rates(w, m)
        k2 = rates(w + 0.5 * dt * k1[0], m + 0.5 * dt * k1[1])
        k3 = rates(w + 0.5 * dt * k2[0], m + 0.5 * dt * k2[1])
        k4 = rates(w + dt * k3[0], m + dt * k3[1])
        w = max(w + dt * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0]) / 6, 0.0)
        m = max(m + dt * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1]) / 6, 1e-6)
        power[i + 1] = amps(w) ** 2 * r_load
        speeds[i + 1], masses[i + 1] = w, m
        shaft = brake(w) * w                                   # what the engine's shaft gives the drive
        shaft_energy += shaft * dt
        shaft_peak = max(shaft_peak, shaft)
        w_peak = max(w_peak, w)
        if i + 1 == steps // 2:
            w_half, p_half = w, p_full * (m / m_full) ** n_poly
        if detail and i % 20 == 19:
            trace.append(((i + 1) * dt, w * 30 / math.pi, shaft / HP, power[i + 1], p_full * (m / m_full) ** n_poly / PSI - rig["ambient_psia"]))
    w_end, m_end = w, m
    p_end = p_full * (m_end / m_full) ** n_poly
    total, sums = 0.0, [0.0]
    for i in range(steps):
        total += 0.5 * (power[i] + power[i + 1]) * dt
        sums.append(total)
    window = max(1, int(round(rig["peak_window_s"] / dt)))
    best, best_at = 0.0, 0
    for i in range(window, steps + 1):
        if sums[i] - sums[i - window] > best:
            best, best_at = sums[i] - sums[i - window], i
    average_w, peak_w = total / t_end, best / (window * dt)
    k_peak = max(range(steps + 1), key=lambda i: power[i])
    w_at_peak = speeds[k_peak]

    def settle(row, drag=lambda w: 0.0):
        """Speed at which the turbine's torque (a row of the table) has fallen to a drag torque."""
        lo, hi = 0.0, w_max
        for _ in range(50):
            mid = 0.5 * (lo + hi)
            y = mid * N_W / w_max
            j = min(int(y), N_W - 1)
            lo, hi = (mid, hi) if row[j] + (row[j + 1] - row[j]) * (y - j) - drag(mid) > 0 else (lo, mid)
        return 0.5 * (lo + hi)

    w_free = settle(table[0])                                 # the belt off, nothing on the shaft, tank full: the worst case
    w_open = settle(table[0], lambda w: brake(w, loaded=False))   # the belt on, the load circuit open, tank full

    # ---- stress in the printed rotor ---------------------------------------------------
    rho_m = hw["density_lb_in3"] * LBM / IN ** 3
    nu = hw["poisson"]
    t_web, w_r = d["web_thickness"] * IN, g["rotor_width"] * IN
    r_bore = hw["shaft_dia"] / 2 * IN

    def stress(w):
        """Highest stress in the rotor at the speed w: the web where it meets the hub, or the bore. The
        bore's is a peak on the web's side of the hub. It is that of a flat disc out to the rim with the
        buckets' pull on its edge, whatever the dish takes away: a thinner web lowers the average across
        the hub, not the peak (rotor_fe.py). The factor on it comes from the same finite element check."""
        rim_load = (n * m_b * LBM * r_p + m_rim * LBM * 0.5 * (r_d + r_w)) * w * w / (
            2 * math.pi * r_w * t_web) * 1.25               # 1.25: web sits off the mid-plane
        body = rho_m * w * w * r_w * r_w
        web = 1.2 * ((3 + nu) / 8 * body + rim_load)        # web at the hub fillet
        disc = rho_m * w * w * r_d * r_d
        bucket_pull = n * m_b * LBM * r_p * w * w / (2 * math.pi * r_d * w_r)
        bore = hw["bore_stress_factor"] * ((3 + nu) / 4 * disc * (1 + (1 - nu) / (3 + nu) * (r_bore / r_d) ** 2) + 2 * bucket_pull)
        return max(web, bore)

    allow = hw["strength_psi"] * PSI / hw["burst_safety"]
    rpm = lambda x: x * 30 / math.pi
    pitch_at_root = 2 * math.pi * (d["pitch_radius"] - g["bucket_half_length"]) / n
    # the fewest buckets that catch the whole jet rises with bucket speed / jet speed: take the run's worst
    phi = first["phi"]
    stage_half = stage(kappa * feed(p_half), tank_temp(p_half), g) if p_half > p_low else stages[-1]
    for st, ww in ((first, w_peak), (stage_half, w_half), (stages[-1] if p_end <= grid[-1] else stage(kappa * feed(p_end), tank_temp(p_end), g), w_end)):
        ratio_peak = max(ratio_peak, 2 * math.pi / max(2 * st["phi"] - 2 * (ww * r_t / st["v_j"]) * math.sin(st["phi"]), 1e-6))
    amps_peak = amps(w_peak)
    isen = lambda p0, t0: CP * t0 * (1 - (p_amb / p0) ** ((GAMMA - 1) / GAMMA))      # J/kg, ideal expansion to the room

    out.update({
        # objectives: the two scores, electrical watts into the load resistor
        "average_W": average_w, "peak_W": peak_w,
        # constraints, each must be <= 1
        "g_stress": stress(w_peak) / allow,
        "g_bearing": rpm(w_peak) / hw["bearing_limit_rpm"],
        "g_spacing": (g["bucket_thickness"] + 0.08) / pitch_at_root,
        "g_expansion": 0.45 / max(stage_half["expansion"], 1e-6),
        "g_cup_span": ((g["bucket_width"] - g["splitter_land"]) / 2) / 0.40,
        "g_web": d["web_thickness"] / (g["rotor_width"] - 0.02),
        "g_roll": hw["web_min_ratio"] * g["rotor_width"] / d["web_thickness"],
        "g_seat": hw["seat_min_fraction"] * hw["bearing_width"] / max(hw["bearing_width"] - g["side_clearance"], 1e-6),
        "g_runaway": stress(w_free) * hw["free_run_safety"] / (hw["strength_psi"] * PSI),
        "g_count": hw["bucket_margin"] * ratio_peak / n,
        "g_gen_speed": rpm(w_peak / ratio) / (gen["rated_rpm"] * gen["overspeed"]),
        "g_gen_current": amps_peak / (gen["cont_A"] * gen["overcurrent"]),
        "g_gen_open": rpm(w_open / ratio) / (gen["rated_rpm"] * gen["overspeed"]),
        # not limits: figures the robustness study and the report use
        "free_run_rpm": rpm(w_free), "free_run_stress_ratio": stress(w_free) / (hw["strength_psi"] * PSI),
        "open_load_rpm": rpm(w_open), "open_load_generator_rpm": rpm(w_open / ratio), "open_load_volts": gen["ke"] * w_open / ratio,
        "open_load_stress_ratio": stress(w_open) / (hw["strength_psi"] * PSI),
        "peak_power_hp": shaft_peak / HP, "energy_ft_lbf": shaft_energy / FT_LBF,
        "peak_power_W": shaft_peak, "energy_J": shaft_energy,
    })
    if detail:
        st0 = first
        # the turbine at the moment of the highest power: the tank as it is then, not full
        p_pk = p_full * (masses[k_peak] / m_full) ** n_poly
        st_pk = stage(kappa * feed(p_pk), tank_temp(p_pk), g)
        f0, temp0, tv0, td0 = st_pk["torque"](w_at_peak)[1:]
        used = m_full - m_end
        out.update({
            # the run
            "energy_load_J": total, "energy_load_ft_lbf": total / FT_LBF,
            "peak_at_s": (best_at - window / 2) * dt, "speed_rpm": rpm(w_peak), "speed_end_rpm": rpm(w_end),
            "speed_half_rpm": rpm(w_half), "generator_rpm_peak": rpm(w_peak / ratio), "generator_rpm_end": rpm(w_end / ratio),
            "volts_peak": amps_peak * r_load, "amps_peak": amps_peak, "amps_end": amps(w_end),
            "winding_loss_W_peak": amps_peak ** 2 * gen["winding_ohm"], "brush_loss_W_peak": amps_peak * v_brush,
            "generator_friction_W_peak": gen["friction"] * w_peak / ratio,
            "belt_loss_W_peak": (1 - eff) * shaft_peak,
            "brake_torque_in_lbf": brake(w_peak) / IN_LBF,
            "generator_torque_Nm_peak": gen["ke"] * amps_peak + gen["drag_Nm_s"] * w_peak / ratio + gen["friction"],
            "load_ohm": r_load, "gear_ratio": ratio, "drive_efficiency": eff, "generator": gen["name"],
            "electrical_share": average_w * t_end / max(shaft_energy, 1e-9),
            # the supply
            "tank_end_psig": p_end / PSI - rig["ambient_psia"], "tank_half_psig": p_half / PSI - rig["ambient_psia"],
            "air_used_lb": used / LBM, "air_used_fraction": used / m_full, "tank_air_lb": m_full / LBM,
            "tank_end_temp_F": (tank_temp(p_end) - 273.15) * 1.8 + 32,
            "pressure_recovery": kappa, "path_limited": bool(path_limited),
            "nozzle_inlet_psig": kappa * feed(p_full) / PSI - rig["ambient_psia"],
            "nozzle_inlet_end_psig": kappa * feed(p_end) / PSI - rig["ambient_psia"],
            "flow_scfm": st0["mdot"] / (CFM * RHO_STD), "flow_lb_s": st0["mdot"] / LBM,
            "flow_end_lb_s": at(p_end, w_end)[1] / LBM,
            "snout_size_in": nose_size(d, hw), "standoff_in": nose_standoff(d, hw, g["tip_radius"]),
            "standoff_exit_diameters": nose_standoff(d, hw, g["tip_radius"]) / exit_dia,
            # the turbine: the jet with a full tank, the power split at the moment of the highest power
            "burst_rpm": rpm(w_peak * math.sqrt(hw["strength_psi"] * PSI / max(stress(w_peak), 1.0))) if w_peak > 0 else 0.0,
            "bucket_power_W": f0 * r_p * w_at_peak, "windage_W": tv0 * w_at_peak, "disc_W": td0 * w_at_peak,
            "bearing_W": t_bearing * w_at_peak,
            "exhaust_temp_F": (temp0 - 273.15) * 1.8 + 32,
            "rotor_energy_ft_lbf": 0.5 * inertia * LBM * IN * IN * w_peak ** 2 / FT_LBF,
            "rotor_energy_free_run_ft_lbf": 0.5 * inertia * LBM * IN * IN * w_free ** 2 / FT_LBF,
            "bucket_energy_ft_lbf": 0.5 * m_b * LBM * (w_peak * r_t) ** 2 / FT_LBF,
            "stall_torque_in_lbf": table[0][0] / IN_LBF,
            "exit_mach": mach, "exit_pressure_psia": st0["expansion"] * st0["p_c"] / PSI,
            "expansion_ratio": st0["expansion"], "expansion_ratio_half": stage_half["expansion"],
            "jet_speed_ft_s": st0["v_j"] / 0.3048, "jet_speed_half_ft_s": stage_half["v_j"] / 0.3048,
            "jet_dia_in": st0["d_fe"] / IN, "exit_dia_in": exit_dia,
            "jet_temp_F": (st0["t_j"] - 273.15) * 1.8 + 32,
            "bucket_speed_ft_s": w_peak * r_p / 0.3048, "tip_speed_ft_s": w_peak * r_t / 0.3048,
            "speed_ratio": w_at_peak * r_p / st0["v_j"],
            "jet_power_hp": 0.5 * st0["mdot"] * st0["v_j"] ** 2 / HP,
            "ideal_power_hp": st0["mdot"] * isen(p_full, t_full) / HP,
            "jet_power_peak_W": 0.5 * st_pk["mdot"] * st_pk["v_j"] ** 2, "tank_at_peak_psig": p_pk / PSI - rig["ambient_psia"],
            "wheel_efficiency": shaft_peak / (0.5 * st_pk["mdot"] * st_pk["v_j"] ** 2),
            "capture_efficiency": st0["eta_fixed"],
            "back_pressure_psi": st0["dp_exh"] / PSI, "duct_speed_ft_s": st0["v_duct"] / 0.3048,
            "rotor_mass_lb": mass, "rotor_inertia_lb_in2": inertia, "bucket_mass_lb": m_b,
            "stress_psi": stress(w_peak) / PSI, "allowable_psi": allow / PSI,
            "stress_free_run_psi": stress(w_free) / PSI,
            "kinetic_energy_ft_lbf": 0.5 * i_tot * w_peak ** 2 / FT_LBF,
            "bucket_pass_hz": n * w_peak / (2 * math.pi), "bucket_pass_end_hz": n * w_end / (2 * math.pi),
            "bucket_pass_tuned_hz": n * w_half / (2 * math.pi),     # the tone half way through the run: what the liner is tuned to
            "bucket_force_lbf": f0 / 4.4482216, "min_bucket_count": ratio_peak,
            "total_inertia_lb_in2": i_tot / (LBM * IN * IN),
        })
        out.update({k: v for k, v in g.items()})
        out["trace"] = trace
        # the turbine's own curve with a full tank: speed rpm, shaft torque in lbf, shaft power hp (no brake)
        out["curve"] = [(j * w_max / 80 * 30 / math.pi, st0["torque"](j * w_max / 80)[0] / IN_LBF,
                         st0["torque"](j * w_max / 80)[0] * j * w_max / 80 / HP) for j in range(81)]
    return out


if __name__ == "__main__":
    r = evaluate({}, detail=True)
    for k, v in r.items():
        if k not in ("trace", "curve"):
            print("%-34s %s" % (k, ("%.4g" % v) if isinstance(v, float) else v))
