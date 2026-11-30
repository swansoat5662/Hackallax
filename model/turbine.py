"""Analytical model of the single-jet Pelton air motor.

evaluate(design, rig=None, coef=None, hw=None) returns every response used for sizing:
peak brake power and brake energy over the scored run (from a spin-up from rest that
includes rotor and rig inertia), plus the stress, bearing-speed, bucket-spacing and
nozzle-expansion margins. Inputs are inch-pound-second (see params.py); the physics is
done in SI and converted back.

Model, in order:
  supply   regulated pressure less a line loss that grows with flow squared
  nozzle   choked converging-diverging nozzle, isentropic to the exit, velocity
           coefficient; jet speed is the momentum-equivalent speed after the jet
           settles to casing pressure
  bucket   Pelton momentum change (V - U)(1 + k cos beta2) with capture losses for
           bucket width, bucket count, wheel curvature, lip cutting and stand-off
  losses   bucket windage, disc friction and bearing drag, in casing air whose
           temperature follows from the energy balance (colder when the brake takes
           power out, at supply temperature when it does not)
  load     brake torque proportional to speed, set so the motor settles at the chosen
           bucket-speed / jet-speed ratio
  spin-up  (I_rotor + I_rig) dw/dt = T_jet - T_loss - T_brake, integrated for the run

Pure standard library so Dakota can start it quickly.
"""
import math

try:
    from . import params
except ImportError:          # run as a script or from the Dakota driver
    import params

GAMMA, R_AIR, CP = 1.4, 287.05, 1004.7
IN, PSI, LBM = 0.0254, 6894.757, 0.45359237
HP, FT_LBF, IN_LBF = 745.69987, 1.3558179, 0.11298483
RHO_STD = 1.2041                  # kg/m3 at 68 F, 14.696 psia
CFM = 4.719474e-4                 # m3/s
CHOKE = math.sqrt(GAMMA) * (2 / (GAMMA + 1)) ** ((GAMMA + 1) / (2 * (GAMMA - 1)))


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
    b = w / (4 * math.cos(chi))                       # cup semi-axis across the jet (axial)
    c = hw["cup_depth_ratio"] * b                     # along the jet
    a = hw["cup_length_ratio"] * b                    # along the radius
    half_len = a * math.cos(chi)                      # cup opening, half length along the radius
    g = {
        "bucket_width": w, "cup_b": b, "cup_c": c, "cup_a": a, "chi_deg": math.degrees(chi),
        "cup_offset": c * math.sin(chi),              # cup centre ahead of the bucket face
        "cup_spacing": b * math.cos(chi),             # cup centre off the mid-plane
        "cup_depth": c * (1 - math.sin(chi)),
        "rotor_width": w + 2 * hw["lip_thickness"],
        "tip_radius": d["pitch_radius"] + half_len + hw["lip_thickness"],
        "disc_radius": d["pitch_radius"] - 0.5 * half_len,
        "bucket_thickness": c * (1 - math.sin(chi)) + hw["bucket_back"],
        "bucket_half_length": half_len + hw["lip_thickness"],
    }
    g["web_radius"] = g["disc_radius"] - hw["rim_thickness"]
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


def evaluate(design, rig=None, coef=None, hw=None, detail=False):
    d = dict(params.defaults(), **design)
    rig = dict(params.RIG, **(rig or {}))
    cf = dict(params.COEF, **(coef or {}))
    hw = dict(params.HW, **(hw or {}))
    d["bucket_count"] = int(round(d["bucket_count"]))
    out = {}

    # ---- supply and nozzle -----------------------------------------------------------
    p_amb = rig["ambient_psia"] * PSI
    p_sup = (rig["supply_psig"] + rig["ambient_psia"]) * PSI
    t0 = (rig["supply_temp_F"] - 32) / 1.8 + 273.15
    a_t = math.pi / 4 * (d["throat_dia"] * IN) ** 2
    flow_per_pa = cf["nozzle_cd"] * a_t * CHOKE / math.sqrt(R_AIR * t0)      # mdot = this * p0
    k_line = rig["line_drop_psi"] * PSI / kgs_from_scfm(rig["line_drop_scfm"]) ** 2
    q = k_line * flow_per_pa ** 2
    p0 = (-1 + math.sqrt(1 + 4 * q * p_sup)) / (2 * q) if q > 0 else p_sup
    mdot = flow_per_pa * p0
    mach = mach_from_area_ratio(d["area_ratio"])
    tr = 1 + 0.5 * (GAMMA - 1) * mach * mach
    p_e, t_e = p0 * tr ** (-GAMMA / (GAMMA - 1)), t0 / tr
    v_e = cf["nozzle_cv"] * mach * math.sqrt(GAMMA * R_AIR * t_e)
    a_e = d["area_ratio"] * a_t
    exit_dia = d["throat_dia"] * math.sqrt(d["area_ratio"])

    def jet(p_c):
        v = v_e + (p_e - p_c) * a_e / mdot                   # momentum-equivalent speed
        t_j = max(t0 - v * v / (2 * CP), 90.0)
        rho_j = p_c / (R_AIR * t_j)
        d_fe = math.sqrt(4 * mdot / (math.pi * rho_j * v))   # fully expanded jet diameter
        return v, t_j, d_fe

    # The casing is full of mixed exhaust. Its temperature follows from the energy
    # balance: the air arrives with the supply's total temperature and leaves having
    # given up the shaft work, so T = T0 - P_shaft / (mdot cp). Windage and disc friction
    # heat the same air again, so they are not work removed. With the brake off no work
    # leaves, the casing sits at supply temperature, the air is thinner and the rotor
    # runs faster: the free-run check sees that.
    ln = params.LINER
    duct_area = ln["duct_gap"] * ln["outlet_width"] * IN * IN
    n = d["bucket_count"]
    beta = math.radians(d["exit_angle"])
    t_bearing = cf["bearing_drag_in_lbf"] * IN_LBF
    t_exh = t0 - 45.0                                         # first guess of the exhaust temperature, K
    for _ in range(3):
        # Exhaust back pressure: one velocity head at the smallest section of the exhaust
        # path (the liner outlet), times exhaust_k.
        rho_x = p_amb / (R_AIR * t_exh)
        v_duct = mdot / (rho_x * duct_area)
        dp_exh = cf["exhaust_k"] * 0.5 * rho_x * v_duct ** 2
        p_c = p_amb + dp_exh
        v_j, t_j, d_fe = jet(p_c)
        g = bucket_geometry(d, hw, d_fe / IN)
        expansion = p_e / p_c                                 # 1 = perfectly expanded
        plume = 1 + 0.15 * abs(math.log(expansion))           # jet spreads when mismatched
        d_eff = d_fe * plume
        a_j = math.sqrt(GAMMA * R_AIR * t_j)

        # ---- rotor -------------------------------------------------------------------
        mass, inertia, m_b, m_rim = rotor_mass(d, hw, g)
        r_p, r_t, r_d, r_w = (d["pitch_radius"] * IN, g["tip_radius"] * IN,
                              g["disc_radius"] * IN, g["web_radius"] * IN)
        i_tot = (inertia + rig["rig_inertia_lb_in2"] + 0.004) * LBM * IN * IN   # + shaft assembly
        width_ratio_eff = g["bucket_width"] * IN / d_eff
        eta_w = (1 - 0.08 * ((3.3 - width_ratio_eff) / 0.7) ** 2 if width_ratio_eff < 3.3
                 else 1 - 0.01 * (width_ratio_eff - 3.3))
        eta_cut = 1 - 0.5 * n * hw["lip_thickness"] * IN / (2 * math.pi * r_p)
        eta_m = 1 - d_eff / (2 * r_p)
        standoff = math.sqrt(max(r_t * r_t - r_p * r_p, 0.0))
        eta_s = 1 - 0.012 * standoff / (exit_dia * IN)
        eta_x = 1 - 0.03 * abs(math.log(expansion))
        # A printed splitter cannot be sharper than one extrusion width. The strip of jet
        # that meets it (4/pi x edge / jet diameter of the jet area) is turned less well.
        eta_split = 1 - cf["splitter_loss"] * min(4 / math.pi * hw["splitter_edge"] * IN / d_eff, 1.0)
        eta_fixed = max(eta_w, 0.3) * eta_cut * eta_m * eta_s * eta_x * eta_split
        cos_phi = min((r_p + d_eff / 2) / r_t, 0.9999)
        phi = math.acos(cos_phi)
        blade_len = math.sqrt(2 * g["bucket_half_length"] * g["rotor_width"]) * IN

        def torque(w):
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

        # ---- brake -------------------------------------------------------------------
        w_ss = d["speed_ratio"] * v_j / r_p
        t_ss, f_ss, t_exh = torque(w_ss)[:3]
    c_load = max(t_ss, 0.0) / w_ss                            # brake constant, N m s
    steps, w_max = 400, 1.6 * v_j / r_p
    table = [torque(i * w_max / steps)[0] for i in range(steps + 1)]

    def t_net(w):
        x = min(max(w, 0.0), w_max) * steps / w_max
        i = min(int(x), steps - 1)
        return table[i] + (table[i + 1] - table[i]) * (x - i)

    if d.get("brake_constant_in_lbf_per_krpm"):
        # A brake that is already set: keep its constant and find where the motor settles.
        c_load = d["brake_constant_in_lbf_per_krpm"] * IN_LBF / (1000 * math.pi / 30)
        lo, hi = 0.0, w_max
        for _ in range(50):
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if t_net(mid) > c_load * mid else (lo, mid)
        w_ss = max(0.5 * (lo + hi), 1.0)
        f_ss = torque(w_ss)[1]

    def accel(w):
        return (t_net(w) - c_load * w) / i_tot

    dt, t_end = 0.002, rig["test_seconds"]
    w = energy = peak = t95 = 0.0
    p_prev, reached = 0.0, False
    trace = [(0.0, 0.0, 0.0)]                       # time s, speed rpm, brake power hp
    for i in range(int(round(t_end / dt))):
        k1 = accel(w); k2 = accel(w + 0.5 * dt * k1); k3 = accel(w + 0.5 * dt * k2); k4 = accel(w + dt * k3)
        w = max(w + dt * (k1 + 2 * k2 + 2 * k3 + k4) / 6, 0.0)
        p = c_load * w * w
        energy += 0.5 * (p + p_prev) * dt
        p_prev = p
        peak = max(peak, p)
        if not reached and w >= 0.95 * w_ss:
            t95, reached = (i + 1) * dt, True
        if detail and i % 50 == 49:
            trace.append(((i + 1) * dt, w * 30 / math.pi, p / HP))
    w_end = w

    # Free-running speed with no brake (bisection on net torque).
    lo, hi = 0.0, w_max
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if t_net(mid) > 0 else (lo, mid)
    w_free = 0.5 * (lo + hi)

    # ---- stress in the printed rotor ---------------------------------------------------
    rho_m = hw["density_lb_in3"] * LBM / IN ** 3
    nu = hw["poisson"]
    t_web, w_r = d["web_thickness"] * IN, g["rotor_width"] * IN
    r_hub, r_bore = hw["hub_radius"] * IN, hw["shaft_dia"] / 2 * IN

    def stress(w):
        rim_load = (n * m_b * LBM * r_p + m_rim * LBM * 0.5 * (r_d + r_w)) * w * w / (
            2 * math.pi * r_w * t_web) * 1.25               # 1.25: web sits off the mid-plane
        body = rho_m * w * w * r_w * r_w
        web = 1.2 * ((3 + nu) / 8 * body + rim_load)        # web at the hub fillet
        bore = ((3 + nu) / 4 * body * (1 + (1 - nu) / (3 + nu) * (r_bore / r_w) ** 2)
                + 2 * rim_load) * min(1.5 * t_web / w_r, 1.0)
        return max(web, bore)

    allow = hw["strength_psi"] * PSI / hw["burst_safety"]
    w_burst = w_end * math.sqrt(hw["strength_psi"] * PSI / max(stress(w_end), 1.0)) if w_end > 0 else 0.0
    rpm = lambda x: x * 30 / math.pi
    pitch_at_root = 2 * math.pi * (d["pitch_radius"] - g["bucket_half_length"]) / n
    isen = mdot * CP * t0 * (1 - (p_amb / p_sup) ** ((GAMMA - 1) / GAMMA))   # ideal power from supply

    out.update({
        # objectives
        "peak_power_hp": peak / HP, "energy_ft_lbf": energy / FT_LBF,
        "peak_power_W": peak, "energy_J": energy,
        # constraints, each must be <= 1
        "g_stress": stress(w_end) / allow,
        "g_bearing": rpm(w_end) / hw["bearing_limit_rpm"],
        "g_spacing": (g["bucket_thickness"] + 0.08) / pitch_at_root,
        "g_expansion": 0.45 / expansion,
        "g_cup_span": (g["bucket_width"] / 2) / 0.40,
        "g_web": d["web_thickness"] / (g["rotor_width"] - 0.02),
        # bearing, rotor and bearing must fit on the standard shoulder with a little boss
        "g_stack": (g["rotor_width"] + hw["min_hub_boss"]) / (
            hw["shoulder_length"] + hw["clamp_gap"] - 2 * hw["bearing_width"]),
        "g_runaway": stress(w_free) * hw["free_run_safety"] / (hw["strength_psi"] * PSI),
        "g_count": hw["bucket_margin"] * (2 * math.pi / max(
            2 * phi - 2 * (w_end * r_t / v_j) * math.sin(phi), 1e-6)) / n,
        # not limits: figures the robustness study and the report use
        "free_run_rpm": rpm(w_free), "free_run_stress_ratio": stress(w_free) / (hw["strength_psi"] * PSI),
    })
    if detail:
        f_end, temp_end, tv_end, td_end = torque(w_end)[1:]
        out.update({
            "speed_rpm": rpm(w_end), "settle_rpm": rpm(w_ss), "time_to_95pct_s": t95,
            "burst_rpm": rpm(w_burst),
            # where the jet's power goes at the running speed, W
            "bucket_power_W": f_end * r_p * w_end, "windage_W": tv_end * w_end, "disc_W": td_end * w_end,
            "bearing_W": t_bearing * w_end,
            "exhaust_temp_F": (temp_end - 273.15) * 1.8 + 32,
            # what the spinning rotor carries: its own kinetic energy, and one bucket's at the tip speed
            "rotor_energy_ft_lbf": 0.5 * inertia * LBM * IN * IN * w_end ** 2 / FT_LBF,
            "rotor_energy_free_run_ft_lbf": 0.5 * inertia * LBM * IN * IN * w_free ** 2 / FT_LBF,
            "bucket_energy_ft_lbf": 0.5 * m_b * LBM * (w_end * r_t) ** 2 / FT_LBF,
            "brake_torque_in_lbf": c_load * w_end / IN_LBF,
            "brake_constant_in_lbf_per_krpm": c_load * (1000 * math.pi / 30) / IN_LBF,
            "stall_torque_in_lbf": table[0] / IN_LBF,
            "flow_scfm": mdot / (CFM * RHO_STD), "flow_lb_s": mdot / LBM,
            "nozzle_inlet_psig": p0 / PSI - rig["ambient_psia"],
            "exit_mach": mach, "exit_pressure_psia": p_e / PSI, "expansion_ratio": expansion,
            "jet_speed_ft_s": v_j / 0.3048, "jet_dia_in": d_fe / IN, "exit_dia_in": exit_dia,
            "jet_temp_F": (t_j - 273.15) * 1.8 + 32,
            "bucket_speed_ft_s": w_end * r_p / 0.3048, "tip_speed_ft_s": w_end * r_t / 0.3048,
            "jet_power_hp": 0.5 * mdot * v_j ** 2 / HP, "ideal_power_hp": isen / HP,
            "efficiency": peak / isen, "wheel_efficiency": peak / (0.5 * mdot * v_j ** 2),
            "capture_efficiency": eta_fixed,
            "back_pressure_psi": dp_exh / PSI, "duct_speed_ft_s": v_duct / 0.3048,
            "rotor_mass_lb": mass, "rotor_inertia_lb_in2": inertia, "bucket_mass_lb": m_b,
            "stress_psi": stress(w_end) / PSI, "allowable_psi": allow / PSI,
            "stress_free_run_psi": stress(w_free) / PSI,
            "kinetic_energy_ft_lbf": 0.5 * i_tot * w_end ** 2 / FT_LBF,
            "bucket_pass_hz": n * w_end / (2 * math.pi),
            "bucket_force_lbf": f_ss / 4.4482216, "min_bucket_count":
                2 * math.pi / max(2 * phi - 2 * (w_end * r_t / v_j) * math.sin(phi), 1e-6),
        })
        out.update({k: v for k, v in g.items()})
        out["trace"] = trace
        # the turbine's own curve: speed rpm, shaft torque in lbf, shaft power hp (no brake)
        out["curve"] = [(i * w_max / 80 * 30 / math.pi, t_net(i * w_max / 80) / IN_LBF,
                         t_net(i * w_max / 80) * i * w_max / 80 / HP) for i in range(81)]
    return out


if __name__ == "__main__":
    r = evaluate({}, detail=True)
    for k, v in r.items():
        if k not in ("trace", "curve"):
            print("%-34s %s" % (k, ("%.4g" % v) if isinstance(v, float) else v))
