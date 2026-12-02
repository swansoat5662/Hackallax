"""The air's way from the compressor tank to the nozzle, and what it costs.

The organisers' rig (Hackallax Challenge Specs): a charged tank, the compressor's outlet,
a 1/4 in shop hose with 1/4 in industrial quick-disconnects, a manifold, and 1/4 in OD
push-to-connect tubing to the engine. Every piece of that is narrow next to a nozzle of
useful size, so part of the tank's pressure never reaches the nozzle.

recovery(nozzle_area, rig) returns the stagnation pressure at the nozzle as a fraction of
the pressure feeding the hose. While the nozzle is choked this fraction does not depend on
the pressure or the temperature, only on the areas and the friction lengths, so one number
serves the whole blow-down.

Model: quick-disconnects and the compressor outlet are orifices that lose all the dynamic
head of the flow through them; the hose and the tube are adiabatic pipes with friction
(Fanno flow); the nozzle is choked. If a piece of the path chokes before the nozzle does,
that piece sets the flow and the nozzle sees what is left. Sizes are estimates until the
organisers give the real hose and fittings (see params.RIG).
"""
import math

GAMMA = 1.4
IN = 0.0254
CHOKE = math.sqrt(GAMMA) * (2 / (GAMMA + 1)) ** ((GAMMA + 1) / (2 * (GAMMA - 1)))


def flux(m):
    """Mass flow x sqrt(R T0) / (area x p0) at Mach m."""
    return math.sqrt(GAMMA) * m * (1 + 0.5 * (GAMMA - 1) * m * m) ** (-(GAMMA + 1) / (2 * (GAMMA - 1)))


def mach_from_flux(f):
    """Subsonic Mach number that carries the flux f; None if f is more than choked flow."""
    if f >= CHOKE:
        return None
    lo, hi = 0.0, 1.0
    for _ in range(50):
        m = 0.5 * (lo + hi)
        lo, hi = (m, hi) if flux(m) < f else (lo, m)
    return 0.5 * (lo + hi)


def fanno(m):
    """f L / D from Mach m to the point where friction chokes the pipe (Darcy f)."""
    return (1 - m * m) / (GAMMA * m * m) + (GAMMA + 1) / (2 * GAMMA) * math.log(
        (GAMMA + 1) * m * m / (2 + (GAMMA - 1) * m * m))


def static_over_total(m):
    return (1 + 0.5 * (GAMMA - 1) * m * m) ** (-GAMMA / (GAMMA - 1))


def path(rig):
    """The pieces between the tank and the nozzle: (kind, flow area m2, f L / D, exit loss, entry loss).
    hose_count lines (outlet, couplers and hose) feed the manifold side by side; one tube leaves it."""
    lines = max(int(rig.get("hose_count", 1)), 1)
    area = lambda dia, n=1: n * math.pi / 4 * (dia * IN) ** 2
    f = rig["friction_factor"]
    pieces = [("orifice", area(rig["outlet_dia"], lines), 0.0, 1.0, 0.0)]           # regulator and outlet valve of the compressor
    pieces += [("orifice", area(rig["coupler_dia"], lines), 0.0, 1.0, 0.0)] * int(rig["coupler_count"])
    pieces.append(("pipe", area(rig["hose_id"], lines), f * rig["hose_length_ft"] * 12 / rig["hose_id"], 1.0, 0.0))
    # The tube: the air enters it from the manifold through a fitting (a sharp-edged inlet loses part of the
    # head it has just gained), and it ends in the push-to-connect fitting and the nozzle's feed bore, which
    # are little wider, so part of its head is kept.
    pieces.append(("pipe", area(rig["tube_id"]), f * rig["tube_length_in"] / rig["tube_id"], rig["tube_exit_loss"],
                   rig.get("tube_entry_loss", 0.0)))
    return pieces


def through(phi, pieces):
    """Stagnation pressure left after the path, as a fraction of the feed pressure, for the
    flow phi = mdot sqrt(R T0) / p_feed (m2). None if the path cannot pass that much."""
    r = 1.0
    for kind, area, fld, exit_loss, entry_loss in pieces:
        m1 = mach_from_flux(phi / (area * r))
        if m1 is None:
            return None
        if entry_loss:                                        # head lost where the flow enters the piece
            r *= 1 - entry_loss * (1 - static_over_total(m1))
            m1 = mach_from_flux(phi / (area * r))
            if m1 is None:
                return None
        m2 = m1
        if kind == "pipe":
            left = fanno(m1) - fld
            if left < 0:
                return None                                   # friction chokes the pipe
            lo, hi = m1, 1.0
            for _ in range(50):
                m2 = 0.5 * (lo + hi)
                lo, hi = (m2, hi) if fanno(m2) > left else (lo, m2)
            r *= (m1 / m2) * ((1 + 0.2 * m2 * m2) / (1 + 0.2 * m1 * m1)) ** 3
        r *= 1 - exit_loss * (1 - static_over_total(m2))       # head lost where the flow leaves the piece
    return r


def recovery(nozzle_area, rig):
    """(nozzle stagnation pressure / feed pressure, True if the path and not the nozzle sets the flow)
    for a choked nozzle of the given effective throat area (m2)."""
    pieces = path(rig)
    demand = nozzle_area * CHOKE                              # the nozzle takes this times its own p0
    lo, hi = 0.0, min(p[1] for p in pieces) * CHOKE
    for _ in range(60):                                       # the most the path can pass
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if through(mid, pieces) is not None else (lo, mid)
    most = lo
    if demand * through(most, pieces) >= most:                # the nozzle would take more than the path can give
        return most / demand, True
    lo, hi = 0.0, most
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if demand * through(mid, pieces) > mid else (lo, mid)
    return through(lo, pieces), False


if __name__ == "__main__":
    try:
        from . import params
    except ImportError:
        import params
    print("throat in   p0 at nozzle / feed   flow at 200 psig feed, lb/s   path-limited")
    for dia in (0.08, 0.10, 0.12, 0.136, 0.15, 0.17, 0.19, 0.22):
        a = 0.97 * math.pi / 4 * (dia * IN) ** 2
        k, limited = recovery(a, params.RIG)
        p0 = k * 214.7 * 6894.757
        mdot = a * CHOKE * p0 / math.sqrt(287.05 * 293.15)
        print("  %.3f        %.3f               %.4f                        %s" % (dia, k, mdot / 0.45359237, limited))
