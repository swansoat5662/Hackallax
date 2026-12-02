"""Size the Schwarz P exhaust liner and estimate what it does.

The liner is a round panel on the back of the housing. The exhaust comes through a
window low in the housing's back wall, runs up the gap between that wall and the
liner's facesheet, and leaves through an opening at the top: a duct lined on one side.

The liner follows the thesis "A Method to Design and Develop Additively Manufactured
Aircraft Acoustic Liners" (Swanson, Penn State, 2023): a perforated facesheet over a
walled Schwarz P core with a solid backplate. The sheet lattice splits the air into two
separate channel networks: "endo" (necks open at the cell centres) and "exo" (open at
the cell corners). The thesis template drilled one generic hole pattern, so some holes
landed on walls; here each network gets its own hole, placed on its own opening.

Each network is treated as a resonator: the mass of the air in its hole against the
stiffness of the air column behind it,

    (w L_eff) / (s c) = cot(w D / c)

with L_eff the facesheet thickness plus the Ingard end correction 0.85 d (1 - 0.7 sqrt(s)),
s the hole area over the network cross-section and D the core depth. The exo hole is
sized so the exo network resonates at the bucket passing frequency (the buckets chop the
jet, so that tone dominates); the endo hole is the largest that fits its neck.

Absorption uses alpha = 4 r / ((1 + r)^2 + x^2) with viscous and grazing-flow hole
resistance, and duct attenuation uses Sabine's lined-duct estimate. These are sizing
estimates: nothing here is measured.
"""
import math

try:
    from . import params
except ImportError:
    import params

IN = 0.0254
NU = 1.33e-5          # kinematic viscosity of cold air, m2/s
P_AREA = 2.3451       # Schwarz P surface area per cell, in units of cell size squared


def geometry(ln):
    cell, t, level = ln["unit_cell"], ln["tpms_wall"], ln["levelset"]
    solid = P_AREA * t / cell                              # wall volume fraction
    # centre of an endo neck to the lattice mid-surface, along the cell diagonal
    diag = math.acos((1 - level) / 2) / (2 * math.pi) * cell * math.sqrt(2)
    endo_clear = diag - t / 2
    exo_clear = cell * math.sqrt(2) / 2 - diag - t / 2
    return {
        "solid_fraction": solid,
        "endo_fraction": (1 - solid) * (0.5 - 0.18 * level),   # share of the cell that is endo air
        "exo_fraction": (1 - solid) * (0.5 + 0.18 * level),
        "endo_clear_radius": endo_clear, "exo_clear_radius": exo_clear,
        "endo_hole_max": 2 * (endo_clear - ln["hole_clearance"]),
        "centre_spacing": cell * math.sqrt(2) / 2,            # endo hole to exo hole
    }


def end_corrected_length(t, d, s):
    return t + 0.85 * d * (1 - 0.7 * math.sqrt(min(s, 1.0)))


def resonance(d_hole, frac, ln, c):
    """First resonance (Hz) of one network with one hole of diameter d_hole per cell."""
    cell = depth = ln["unit_cell"] * IN
    s = (math.pi / 4 * (d_hole * IN) ** 2) / (cell * cell * frac)
    length = end_corrected_length(ln["facesheet"] * IN, d_hole * IN, s)
    lo, hi = 1.0, 0.5 * math.pi / depth - 1e-6               # k below the quarter wave
    for _ in range(60):
        k = 0.5 * (lo + hi)
        lo, hi = (k, hi) if k * length / s < 1 / math.tan(k * depth) else (lo, k)
    return 0.5 * (lo + hi) * c / (2 * math.pi)


def absorption(f, holes, ln, c, mach, spl_db=None):
    """Normal-incidence absorption of the two networks in parallel at frequency f.
    With spl_db (sound level at the facesheet) the hole resistance also includes the
    jetting loss that appears at high sound levels; without it the result is the
    small-signal (linear) value."""
    w = 2 * math.pi * f
    cell = depth = ln["unit_cell"] * IN
    t = ln["facesheet"] * IN
    rho_c = 1.31 * c
    p_inc = 2e-5 * 10 ** (spl_db / 20) * math.sqrt(2) if spl_db else 0.0
    v_face, z = 0.0, 1 + 0j
    for _ in range(8 if spl_db else 1):
        y = 0j
        for d_hole, frac in holes:
            d = d_hole * IN
            s_net = (math.pi / 4 * d * d) / (cell * cell * frac)      # against the network section
            s_face = (math.pi / 4 * d * d) / (cell * cell)            # against the facesheet
            r = (math.sqrt(8 * NU * w) * (1 + t / d) / c + 0.3 * mach) / s_face
            r += (1 - s_face ** 2) / (2 * 0.76 ** 2 * c * s_face ** 2) * v_face * 0.5
            # mass of the air in the hole against the stiffness of the channel behind it, at
            # the channel's own section; divided by frac it is referred to the facesheet,
            # like the resistance above
            x = (w * end_corrected_length(t, d, s_net) / (s_net * c)
                 - 1 / math.tan(w * depth / c)) / frac
            y += 1 / complex(r, x)
        z = 1 / y
        v_face = 2 * p_inc / (rho_c * abs(1 + z))                     # velocity through the face
    return 4 * z.real / ((1 + z.real) ** 2 + z.imag ** 2)


def sound_speed(design_doc):
    """Speed of sound in the exhaust, m/s, at the temperature the turbine model's energy balance gives."""
    return math.sqrt(1.4 * 287.05 * ((design_doc["performance"]["exhaust_temp_F"] - 32) / 1.8 + 273.15))


def tone(design_doc):
    """The tone the liner is tuned to (Hz). The wheel slows as the tank empties, so the bucket
    passing frequency falls through the run: the liner takes the tone half way through."""
    perf = design_doc["performance"]
    return perf.get("bucket_pass_tuned_hz") or perf["bucket_pass_hz"]


def size(design_doc):
    """Pick the cell size and the two hole sizes for the design's bucket passing frequency."""
    target = tone(design_doc)
    c = sound_speed(design_doc)
    chosen = None
    for cell in params.LINER["cell_sizes"]:
        ln = dict(params.LINER, unit_cell=cell)
        g = geometry(ln)
        chosen = cell
        # the smallest hole gives the lowest note this cell can be tuned to
        if resonance(ln["min_hole"], g["exo_fraction"], ln, c) <= target:
            break
    return size_for_cell(design_doc, chosen)


def size_for_cell(design_doc, cell):
    ln = dict(params.LINER, unit_cell=cell)
    perf, nbk = design_doc["performance"], design_doc["notebook"]
    # Layout of the round liner, from the same dimensions the notebook derives.
    chamber_r = perf["tip_radius"] + nbk["tip_clearance"]
    liner_r = chamber_r + nbk["wall"] - ln["rim"]                 # radius of the lined area
    window_z = chamber_r - ln["window_height"]                   # the window is below -this
    window_area = chamber_r ** 2 * math.acos(window_z / chamber_r) - window_z * math.sqrt(chamber_r ** 2 - window_z ** 2)
    outlet_z = math.sqrt(liner_r ** 2 - (ln["outlet_width"] / 2) ** 2)
    length = window_z + outlet_z                                 # lined run from window to outlet
    c = sound_speed(design_doc)
    g = geometry(ln)
    target = tone(design_doc)
    d_endo = math.floor(g["endo_hole_max"] * 200) / 200          # down to 0.005 in
    # Largest exo hole that leaves a printable ligament to the endo hole and to the wall.
    d_max = min(2 * (g["exo_clear_radius"] - ln["hole_clearance"]),
                2 * (g["centre_spacing"] - d_endo / 2 - ln["tpms_wall"]))
    lo, hi = ln["min_hole"], d_max
    if resonance(hi, g["exo_fraction"], ln, c) < target:
        d_exo = hi
    elif resonance(lo, g["exo_fraction"], ln, c) > target:
        d_exo = lo
    else:
        for _ in range(50):
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if resonance(mid, g["exo_fraction"], ln, c) < target else (lo, mid)
        d_exo = 0.5 * (lo + hi)
    d_exo = math.floor(d_exo * 200) / 200
    holes = [(d_endo, g["endo_fraction"]), (d_exo, g["exo_fraction"])]
    mach = perf["duct_speed_ft_s"] * 0.3048 / c

    def duct_db(f, spl=None):
        # Sabine: 12.6 a^1.4 P/S dB per foot (P in, S in2). One wall lined, so P/S = 1/gap.
        a = absorption(f, holes, ln, c, mach, spl)
        return 1.05 * a ** 1.4 * length / ln["duct_gap"], a

    db, alpha = duct_db(target)
    db_loud, alpha_loud = duct_db(target, ln["duct_sound_level_db"])
    spectrum = [[f, duct_db(f)[1], duct_db(f)[0], duct_db(f, ln["duct_sound_level_db"])[1],
                 duct_db(f, ln["duct_sound_level_db"])[0]] for f in range(1000, 16001, 125)]
    peak = max(spectrum, key=lambda row: row[4])
    band = [row[0] for row in spectrum if row[4] >= 0.5 * peak[4]]      # where it keeps half its peak, in dB
    out = {k: v for k, v in ln.items() if k != "cell_sizes"}
    out.update(g)
    out.update({
        "liner_radius": liner_r, "liner_length": length, "core_depth": ln["unit_cell"],
        "lined_area": math.pi * liner_r ** 2, "cell_count": int(math.pi * liner_r ** 2 / cell ** 2),
        "window_area": window_area, "outlet_area": ln["outlet_width"] * ln["duct_gap"],
        "depth": ln["duct_gap"] + ln["facesheet"] + ln["unit_cell"] + ln["backplate"],
        "endo_hole": d_endo, "exo_hole": d_exo, "exo_hole_max": d_max,
        "endo_resonance_hz": resonance(d_endo, g["endo_fraction"], ln, c),
        "exo_resonance_hz": resonance(d_exo, g["exo_fraction"], ln, c),
        "target_hz": target, "sound_speed_ft_s": c / 0.3048, "duct_mach": mach,
        "open_area_pct": 100 * math.pi / 4 * (d_endo ** 2 + d_exo ** 2) / ln["unit_cell"] ** 2,
        "absorption_at_target": alpha, "attenuation_db_at_target": db,
        "absorption_at_target_loud": alpha_loud, "attenuation_db_at_target_loud": db_loud,
        "peak_hz": peak[0], "peak_db_loud": peak[4], "band_low_hz": min(band), "band_high_hz": max(band),
        "exhaust_temp_F": perf["exhaust_temp_F"],
        "spectrum": spectrum,
    })
    return out


if __name__ == "__main__":
    import json
    import turbine
    r = size({"performance": turbine.evaluate({}, detail=True),
              "notebook": {"tip_clearance": params.HW["tip_clearance"], "wall": params.HW["wall"]}})
    print(json.dumps({k: v for k, v in r.items() if k != "spectrum"}, indent=1))
