"""Finite element check of the printed rotor under spin.

    python model/rotor_fe.py                 # the design in ntop/build/design.json; writes ntop/build/rotor_fe.json
    python model/rotor_fe.py 0.30 0.40       # the same rotor with other web thicknesses (in), printed only

The sizing model (turbine.py) treats the rotor as a flat disc with a rim load. The real one is
not symmetric: the web lies on the print-bed face and the rim is the full width, so the pull of
the rim and the buckets acts off the web's mid-plane and rolls the rim over as the wheel spins.
The bucket tips then move along the shaft toward the back wall, the dish-side edge of the rim
grows more than the bed-side edge, and the web bends. This script measures all three with an
axisymmetric model (four-node elements; the buckets as a radial load on the rim, spread over its
width), at the top speed of the run and at the two fault speeds, and tests them against the
clearances the motor is built with. Linear elastic, with the stiffening that the spin stress
gives the web (and the softening of the spin itself) added by iteration.

It is a check on the final design, not part of the optimisation: turbine.py keeps the web thick
enough with a simple rule (web_min_ratio) that came from this script.

Needs numpy and scipy. PETG: E 300,000 psi, Poisson 0.38.
"""
import json
import math
import os
import sys

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import params            # noqa: E402

E_PETG = 300.0e3          # psi
G_C = 386.09              # in/s2: lb to lbf s2/in


def lines(a, b, h):
    n = max(1, int(round((b - a) / h)))
    return list(np.linspace(a, b, n + 1))


def uniq(xs):
    out = [xs[0]]
    for x in xs[1:]:
        if x - out[-1] > 1e-9:
            out.append(x)
    return np.array(out)


class Rotor:
    """The rotor's half section in (r, y): y along the shaft, 0 at mid-width, the bed face at -half width."""

    def __init__(self, bore_r, hub_r, web_r, disc_r, half_width, web_t, bucket_lb, bucket_cg, tip_r, modulus=E_PETG, mesh=1.0, land=0.25):
        self.geom = dict(bore_r=bore_r, hub_r=hub_r, web_r=web_r, disc_r=disc_r, half_width=half_width, web_t=web_t, tip_r=tip_r)
        self.land = land                                                   # length of bore, from the dish-side face, that carries the drive land
        self.nu, self.rho = params.HW["poisson"], params.HW["density_lb_in3"] / G_C
        self.buckets, self.bucket_cg = bucket_lb / G_C, bucket_cg
        hw, self.y_top = half_width, -half_width + web_t
        ring = min(bore_r + 0.07, hub_r)                                   # the bearing's inner ring bears on this much of the hub
        rs = uniq(lines(bore_r, ring, 0.012 * mesh) + lines(ring, hub_r, 0.02 * mesh) + lines(hub_r, hub_r + 0.12, 0.01 * mesh)
                  + lines(hub_r + 0.12, web_r - 0.12, 0.03 * mesh) + lines(web_r - 0.12, web_r, 0.01 * mesh) + lines(web_r, disc_r, 0.02 * mesh))
        ys = lines(-hw, min(self.y_top, hw), 0.02 * mesh)
        if self.y_top < hw - 1e-9:
            ys += lines(self.y_top, min(self.y_top + 0.12, hw), 0.01 * mesh)
            if self.y_top + 0.12 < hw:
                ys += lines(self.y_top + 0.12, hw, 0.02 * mesh)
        ys = uniq(ys)
        self.rs, self.ys, self.nr, self.ny, self.ring = rs, ys, len(rs), len(ys), ring
        self.nodes = np.array([(r, y) for r in rs for y in ys])
        el = []
        for i in range(self.nr - 1):
            for j in range(self.ny - 1):
                rc, yc = 0.5 * (rs[i] + rs[i + 1]), 0.5 * (ys[j] + ys[j + 1])
                if rc < hub_r or rc > web_r or yc < self.y_top:               # hub and rim are full width; the web is on the bed face
                    el.append((self.nid(i, j), self.nid(i + 1, j), self.nid(i + 1, j + 1), self.nid(i, j + 1)))
        self.elems = np.array(el)
        self.cent = self.nodes[self.elems].mean(axis=1)
        self.used = np.unique(self.elems)
        c = modulus / ((1 + self.nu) * (1 - 2 * self.nu))
        n = self.nu
        self.D = c * np.array([[1 - n, n, n, 0], [n, 1 - n, n, 0], [n, n, 1 - n, 0], [0, 0, 0, (1 - 2 * n) / 2]])
        q = 1 / math.sqrt(3)
        self.gp = [(-q, -q), (q, -q), (q, q), (-q, q)]

    def nid(self, i, j):
        return i * self.ny + j

    def bmat(self, xy, xi, eta):
        N = 0.25 * np.array([(1 - xi) * (1 - eta), (1 + xi) * (1 - eta), (1 + xi) * (1 + eta), (1 - xi) * (1 + eta)])
        dN = 0.25 * np.array([[-(1 - eta), (1 - eta), (1 + eta), -(1 + eta)], [-(1 - xi), -(1 + xi), (1 + xi), (1 - xi)]])
        J = dN @ xy
        dNx = np.linalg.solve(J, dN)
        r = N @ xy[:, 0]
        B = np.zeros((4, 8))
        B[0, 0::2] = dNx[0]
        B[1, 1::2] = dNx[1]
        B[2, 0::2] = N / r
        B[3, 0::2] = dNx[1]
        B[3, 1::2] = dNx[0]
        return N, dNx, r, np.linalg.det(J), B

    def assemble(self, omega, sig=None):
        ndof = 2 * len(self.nodes)
        rows, cols, vals = [], [], []
        f = np.zeros(ndof)
        for e, conn in enumerate(self.elems):
            xy = self.nodes[conn]
            ke, fe = np.zeros((8, 8)), np.zeros(8)
            for g, (xi, eta) in enumerate(self.gp):
                N, dNx, r, det, B = self.bmat(xy, xi, eta)
                w = 2 * math.pi * r * det
                ke += B.T @ self.D @ B * w
                fe[0::2] += N * self.rho * omega ** 2 * r * w
                if sig is not None:                                         # stiffening by the stress already there, softening by the spin
                    s = sig[e, g]
                    kg = dNx.T @ np.array([[s[0], s[3]], [s[3], s[1]]]) @ dNx * w
                    ke[0::2, 0::2] += kg + np.outer(N, N) * (s[2] / r ** 2 - self.rho * omega ** 2) * w
                    ke[1::2, 1::2] += kg
            dofs = np.array([[2 * n, 2 * n + 1] for n in conn]).ravel()
            rows += np.repeat(dofs, 8).tolist()
            cols += np.tile(dofs, 8).tolist()
            vals += ke.ravel().tolist()
            f[dofs] += fe
        pull = self.buckets * omega ** 2 * self.bucket_cg                   # the buckets, as a radial load on the rim's outer face
        i = self.nr - 1
        for j in range(self.ny - 1):
            seg = (self.ys[j + 1] - self.ys[j]) / (2 * self.geom["half_width"]) * pull
            f[2 * self.nid(i, j)] += 0.5 * seg
            f[2 * self.nid(i, j + 1)] += 0.5 * seg
        return sp.csr_matrix((vals, (rows, cols)), shape=(ndof, ndof)), f

    def solve(self, K, f):
        ndof = 2 * len(self.nodes)
        fixed = [2 * self.nid(i, 0) + 1 for i in range(self.nr) if self.rs[i] <= self.ring + 1e-9]     # held along the shaft where bearing A's ring bears
        fixed += [d for n in range(len(self.nodes)) if n not in set(self.used.tolist()) for d in (2 * n, 2 * n + 1)]
        free = np.setdiff1d(np.arange(ndof), np.array(fixed))
        u = np.zeros(ndof)
        u[free] = spla.spsolve(K[free][:, free].tocsc(), f[free])
        return u

    def stresses(self, u):
        sig = np.zeros((len(self.elems), 4, 4))
        for e, conn in enumerate(self.elems):
            xy = self.nodes[conn]
            dofs = np.array([[2 * n, 2 * n + 1] for n in conn]).ravel()
            for g, (xi, eta) in enumerate(self.gp):
                sig[e, g] = self.D @ self.bmat(xy, xi, eta)[4] @ u[dofs]
        return sig

    def column(self, sig, r0, comp):
        """(y, element-mean stress) up the column of elements nearest the radius r0. comp: 0 radial, 1 axial, 2 hoop."""
        rr = np.unique(np.round(self.cent[:, 0], 6))
        rsel = rr[np.argmin(abs(rr - r0))]
        return sorted((self.cent[e, 1], sig[e, :, comp].mean()) for e in range(len(self.elems)) if abs(self.cent[e, 0] - rsel) < 1e-6)

    def run(self, rpm, stiffened=True):
        om = rpm * math.pi / 30
        K, f = self.assemble(om)
        u = self.solve(K, f)
        sig = self.stresses(u)
        if stiffened:
            for _ in range(4):
                K, f = self.assemble(om, sig)
                u = self.solve(K, f)
                sig = self.stresses(u)
        g = self.geom
        i, j_mid = self.nr - 1, int(np.argmin(abs(self.ys)))
        w_mid = u[2 * self.nid(i, j_mid) + 1]
        grow_bed, grow_dish = u[2 * self.nid(i, 0)], u[2 * self.nid(i, self.ny - 1)]
        roll = (grow_dish - grow_bed) / (2 * g["half_width"])               # rad: + opens the dish side outward
        lever = g["tip_r"] - g["disc_r"]
        em = sig.mean(axis=1)
        bore = self.column(sig, g["bore_r"] + 0.006, 2)
        hub = self.column(sig, g["hub_r"] + 0.10, 0)
        rim = self.column(sig, g["web_r"] - 0.10, 0)
        rim_hoop = self.column(sig, 0.5 * (g["web_r"] + g["disc_r"]), 2)
        return {
            "rpm": rpm,
            "tip_shift_in": float(w_mid - roll * lever),                    # along the shaft, at the bucket tips: - is toward the back wall
            "rim_shift_in": float(w_mid), "rim_roll_deg": float(math.degrees(roll)),
            "growth_bed_edge_in": float(grow_bed), "growth_dish_edge_in": float(grow_dish),     # radial, at the rim's outer face
            "bore_hoop_psi": float(max(v for _, v in bore)), "bore_hoop_mean_psi": float(np.mean([v for _, v in bore])),
            # where the land that meets the shaft's flat is: the front of the hub, on the dish side
            "bore_hoop_at_land_psi": float(max([v for y, v in bore if y >= g["half_width"] - self.land] or [0.0])),
            "web_at_hub_psi": float(max(abs(hub[0][1]), abs(hub[-1][1]))), "web_at_rim_psi": float(max(abs(rim[0][1]), abs(rim[-1][1]))),
            "rim_hoop_psi": float(max(v for _, v in rim_hoop)),
            "peak_hoop_psi": float(em[:, 2].max()),
        }


def from_design(doc, web=None, mesh=1.0):
    p, d, hw = doc["performance"], doc["design"], doc.get("hardware", params.HW)
    return Rotor(bore_r=hw["shaft_dia"] / 2, hub_r=hw["hub_radius"], web_r=p["web_radius"], disc_r=p["disc_radius"],
                 half_width=p["rotor_width"] / 2, web_t=web or d["web_thickness"], bucket_lb=d["bucket_count"] * p["bucket_mass_lb"],
                 bucket_cg=d["pitch_radius"] + 0.2 * p["bucket_half_length"], tip_r=p["tip_radius"], mesh=mesh,
                 land=hw.get("rotor_land_length", 0.25))


def check(doc, web=None, mesh=1.0):
    """The rotor of a design at the top speed of the run, with the load open, and with the belt off."""
    p, hw = doc["performance"], doc.get("hardware", params.HW)
    rotor = from_design(doc, web, mesh)
    strength = hw["strength_psi"]
    cases = {"running": p["speed_rpm"], "load open": p["open_load_rpm"], "belt off": p["free_run_rpm"]}
    out = {"modulus_psi": E_PETG, "elements": int(len(rotor.elems)), "web_thickness": web or doc["design"]["web_thickness"],
           "side_clearance": p["side_clearance"], "tip_clearance": hw["tip_clearance"], "snout_clearance": hw["snout_clearance"], "cases": {}}
    for name, rpm in cases.items():
        r = rotor.run(rpm)
        r["stress_over_strength"] = max(r["bore_hoop_psi"], r["web_at_hub_psi"], r["web_at_rim_psi"], r["rim_hoop_psi"]) / strength
        r["model_stress_over_strength"] = {"running": p["stress_psi"] / strength, "belt off": p["free_run_stress_ratio"],
                                           "load open": p.get("open_load_stress_ratio", 0.0)}[name]
        out["cases"][name] = r
    worst = out["cases"]["belt off"]
    out["checks"] = {
        "tips_clear_back_wall": abs(worst["tip_shift_in"]) <= 0.6 * p["side_clearance"],
        "rim_clears_nozzle_nose": worst["growth_dish_edge_in"] <= hw["snout_clearance"] - 0.01,
        "rim_clears_chamber": worst["growth_dish_edge_in"] <= hw["tip_clearance"] - 0.02,
        "model_stress_not_low": worst["stress_over_strength"] <= worst["model_stress_over_strength"] * 1.05,
        # the corners of the land raise the stress where it is: even so it must stay under the bore's own peak
        "land_out_of_the_peak": hw.get("land_corner_factor", 2.0) * worst["bore_hoop_at_land_psi"] <= worst["bore_hoop_psi"],
    }
    out["land"] = {"length_in": rotor.land, "corner_factor": hw.get("land_corner_factor", 2.0),
                   "hoop_psi": worst["bore_hoop_at_land_psi"], "bore_peak_psi": worst["bore_hoop_psi"]}
    out["ok"] = all(out["checks"].values())
    return out


if __name__ == "__main__":
    path = os.path.join(HERE, "..", "ntop", "build", "design.json")
    with open(path) as fh:
        design = json.load(fh)
    webs = [float(a) for a in sys.argv[1:]]
    for web in webs or [None]:
        res = check(design, web)
        print("web %.3f in, %d elements, E %.0f psi" % (res["web_thickness"], res["elements"], res["modulus_psi"]))
        for name, r in res["cases"].items():
            print("  %-9s %6.0f rpm: tips %+.4f in along the shaft (side clearance %.4f), rim grows %.4f in on the dish side, %.4f on the bed side; "
                  "bore hoop %.0f, web at hub %.0f, web at rim %.0f, rim hoop %.0f psi: %.2f of strength (model %.2f)"
                  % (name, r["rpm"], r["tip_shift_in"], res["side_clearance"], r["growth_dish_edge_in"], r["growth_bed_edge_in"],
                     r["bore_hoop_psi"], r["web_at_hub_psi"], r["web_at_rim_psi"], r["rim_hoop_psi"], r["stress_over_strength"], r["model_stress_over_strength"]))
        print("  checks:", res["checks"])
    if not webs:
        out_path = os.path.join(HERE, "..", "ntop", "build", "rotor_fe.json")
        with open(out_path, "w") as fh:
            json.dump(res, fh, indent=1)
        print("written:", os.path.normpath(out_path))
        if not res["ok"]:
            sys.exit("the rotor fails its finite element check: see ntop/build/rotor_fe.json")
