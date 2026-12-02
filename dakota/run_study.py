"""Size the air motor with Dakota: Latin hypercube sampling, then multi-objective
optimisation of the two scores (electrical power in the load resistor, averaged over the
30 s run and over its best second), then a robustness sample.

    python dakota/run_study.py            # all of them
    python dakota/run_study.py lhs moga   # some of them

1. lhs    Latin hypercube over the nine design variables: maps the design space,
          shows which variables matter and how much of the space is feasible.
2. moga   Multi-objective genetic algorithm (JEGA MOGA), started from the best of the
          Latin hypercube samples, maximising the 30 s average and the best 1 s of
          the power in the load resistor, subject to the stress, bearing-speed,
          bucket-spacing, nozzle-expansion, printability and generator limits. The compromise
          point of the Pareto front is written to chosen_design.json.
3. free   The same optimisation with the free-run burst limit taken away, to show what
          that limit costs. Its result is not used for the design.
4. robust Latin hypercube over the rig assumptions and model coefficients with the
          chosen design held fixed: how far the prediction moves with what is not known.

The Dakota input files are written from model/params.py, so the bounds live in one place.
"""
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "model"))
import params      # noqa: E402
import turbine     # noqa: E402
from driver import RESPONSES, EXTRA   # noqa: E402

DAKOTA = r"C:\Program Files\dakota-6.23.0-public-windows.Windows.x64-gui_cli\bin\dakota.exe"
PYTHON = sys.executable.replace("\\", "/")
SEED = 20261205
CONSTRAINTS = [r for r in RESPONSES if r.startswith("g_")]

INTERFACE = """
interface
  analysis_drivers = '%s -B driver.py'
    fork
      parameters_file = 'work/params.in'
      results_file = 'work/results.out'
      file_tag
  asynchronous
    evaluation_concurrency = 10
""" % PYTHON


def quoted(names):
    return " ".join("'%s'" % n for n in names)


def numbers(values):
    return " ".join("%g" % v for v in values)


def write_lhs(samples=1000):
    names = list(params.DESIGN)
    text = """# Latin hypercube over the design variables. Written by run_study.py.
environment
  tabular_data
    tabular_data_file = 'lhs.dat'

method
  sampling
    sample_type lhs
    samples = %d
    seed = %d

variables
  uniform_uncertain = %d
    descriptors  %s
    lower_bounds %s
    upper_bounds %s
%s
responses
  response_functions = %d
    descriptors %s
  no_gradients
  no_hessians
""" % (samples, SEED, len(names), quoted(names),
       numbers(params.DESIGN[n][1] for n in names), numbers(params.DESIGN[n][2] for n in names),
       INTERFACE, len(RESPONSES), quoted(RESPONSES))
    with open(os.path.join(HERE, "lhs.in"), "w") as f:
        f.write(text)


def write_moga(evaluations=6000, population=300, name="moga", relax=()):
    cont = [n for n in params.DESIGN if n != "bucket_count"]
    b = params.DESIGN["bucket_count"]
    text = """# Multi-objective optimisation of the two scores: 30 s average and best 1 s of the load power. Written by run_study.py.
environment
  tabular_data
    tabular_data_file = '%s.dat'

method
  moga
    seed = %d
    population_size = %d
    max_function_evaluations = %d
    initialization_type flat_file = 'moga_init.dat'
    crossover_type shuffle_random
      num_offspring = 2
      num_parents = 2
      crossover_rate = 0.8
    mutation_type offset_normal
      mutation_scale = 0.05
      mutation_rate = 0.25
    fitness_type domination_count
    replacement_type below_limit = 6
      shrinkage_fraction = 0.9
    convergence_type metric_tracker
      percent_change = 0.001
      num_generations = 40

variables
  continuous_design = %d
    descriptors    %s
    lower_bounds   %s
    upper_bounds   %s
    initial_point  %s
  discrete_design_range = 1
    descriptors    'bucket_count'
    lower_bounds   %d
    upper_bounds   %d
    initial_point  %d
%s
responses
  objective_functions = 2
    sense = 'maximize' 'maximize'
  nonlinear_inequality_constraints = %d
    upper_bounds = %s
  descriptors %s
  no_gradients
  no_hessians
""" % (name, SEED, population, evaluations, len(cont), quoted(cont),
       numbers(params.DESIGN[n][1] for n in cont), numbers(params.DESIGN[n][2] for n in cont),
       numbers(params.DESIGN[n][0] for n in cont), b[1], b[2], b[0], INTERFACE,
       len(CONSTRAINTS), numbers([1e9 if c in relax else 1.0 for c in CONSTRAINTS]), quoted(RESPONSES))
    with open(os.path.join(HERE, name + ".in"), "w") as f:
        f.write(text)


def write_robust(samples=600):
    names = list(params.UNCERTAIN)
    responses = RESPONSES + EXTRA
    text = """# Latin hypercube over rig assumptions, model coefficients and print strength, with the built
# design, its bucket width, belt ratio and load resistor held fixed. Written by run_study.py.
environment
  tabular_data
    tabular_data_file = 'robust.dat'

method
  sampling
    sample_type lhs
    samples = %d
    seed = %d

variables
  uniform_uncertain = %d
    descriptors  %s
    lower_bounds %s
    upper_bounds %s
%s
responses
  response_functions = %d
    descriptors %s
  no_gradients
  no_hessians
""" % (samples, SEED, len(names), quoted(names),
       numbers(params.UNCERTAIN[n][0] for n in names), numbers(params.UNCERTAIN[n][1] for n in names),
       INTERFACE, len(responses), quoted(responses))
    with open(os.path.join(HERE, "robust.in"), "w") as f:
        f.write(text)


def write_seed(rows, count=300):
    """Start the genetic algorithm from the Latin hypercube: the feasible samples with the
    most energy, topped up with the least infeasible ones. Columns: the continuous design
    variables in Dakota's order, then the bucket count."""
    cont = [n for n in params.DESIGN if n != "bucket_count"]
    ok = sorted([r for r in rows if feasible(r)], key=lambda r: -r["average_W"])
    rest = sorted([r for r in rows if not feasible(r)], key=lambda r: max(r[c] for c in CONSTRAINTS))
    with open(os.path.join(HERE, "moga_init.dat"), "w", newline="\n") as f:
        for r in (ok + rest)[:count]:
            f.write(" ".join("%.8g" % r[n] for n in cont) + " %d\n" % int(round(r["bucket_count"])))
    return len(ok)


def run(name):
    work = os.path.join(HERE, "work")
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    t = time.time()
    with open(os.path.join(HERE, name + ".log"), "w") as log:
        code = subprocess.call([DAKOTA, "-i", name + ".in", "-o", name + ".out", "-write_restart",
                                name + ".rst"], cwd=HERE, stdout=log, stderr=subprocess.STDOUT)
    shutil.rmtree(work, ignore_errors=True)
    for leftover in ("finaldata1.dat", "discards.dat"):          # JEGA's own dumps; the tabular file has it all
        if os.path.exists(os.path.join(HERE, leftover)):
            os.remove(os.path.join(HERE, leftover))
    print("%s: dakota exit %d in %.0f s" % (name, code, time.time() - t))
    if code:
        raise SystemExit("Dakota failed; see dakota/%s.log" % name)


def read_table(path):
    """Rows of a Dakota tabular file as dicts of floats."""
    with open(path) as f:
        head = f.readline().replace("%", "").split()
        return [dict(zip(head, [float(v) if k not in ("interface",) else v
                                for k, v in zip(head, line.split())])) for line in f if line.strip()]


def feasible(row):
    return all(row[c] <= 1.0 + 1e-9 for c in CONSTRAINTS)


def pareto(rows):
    """Non-dominated rows for (maximise best second, maximise 30 s average)."""
    front = []
    for r in sorted(rows, key=lambda r: (-r["peak_W"], -r["average_W"])):
        if not front or r["average_W"] > front[-1]["average_W"] + 1e-9:
            front.append(r)
    return front


def choose():
    rows = [r for r in read_table(os.path.join(HERE, "moga.dat")) if feasible(r)]
    front = pareto(rows)
    p = [r["peak_W"] for r in front]
    e = [r["average_W"] for r in front]
    span_p, span_e = (max(p) - min(p)) or 1.0, (max(e) - min(e)) or 1.0
    # compromise: closest to the point that has the best of both
    best = min(front, key=lambda r: ((max(p) - r["peak_W"]) / span_p) ** 2
               + ((max(e) - r["average_W"]) / span_e) ** 2)
    design = {k: best[k] for k in params.DESIGN}
    design["bucket_count"] = int(round(design["bucket_count"]))
    out = {"design": design, "pareto": [{k: r[k] for k in list(params.DESIGN) + RESPONSES} for r in front],
           "evaluations": len(read_table(os.path.join(HERE, "moga.dat"))), "feasible_evaluations": len(rows)}
    with open(os.path.join(HERE, "chosen_design.json"), "w") as f:
        json.dump(out, f, indent=1)
    print("Pareto front: %d points, best second %.0f to %.0f W, 30 s average %.0f to %.0f W"
          % (len(front), min(p), max(p), min(e), max(e)))
    print("chosen:", {k: round(v, 4) for k, v in design.items()})
    print("        %.0f W average, %.0f W best second" % (best["average_W"], best["peak_W"]))


if __name__ == "__main__":
    # "robust" runs on the built design, so it comes after model/make_design.py (see run_all.sh)
    steps = sys.argv[1:] or ["lhs", "moga", "free"]
    if "lhs" in steps:
        write_lhs()
        run("lhs")
        rows = read_table(os.path.join(HERE, "lhs.dat"))
        ok = [r for r in rows if feasible(r)]
        print("LHS: %d samples, %d feasible (%.0f%%); best feasible %.0f W average, %.0f W best second"
              % (len(rows), len(ok), 100.0 * len(ok) / len(rows),
                 max(r["average_W"] for r in ok) if ok else 0.0, max(r["peak_W"] for r in ok) if ok else 0.0))
    if "moga" in steps:
        write_seed(read_table(os.path.join(HERE, "lhs.dat")))
        write_moga()
        run("moga")
        choose()
    if "free" in steps:
        # The same optimisation without the free-run burst limit: what that limit costs.
        write_seed(read_table(os.path.join(HERE, "lhs.dat")))
        write_moga(name="moga_free", relax=("g_runaway",))
        run("moga_free")
        limits = [c for c in CONSTRAINTS if c != "g_runaway"]
        rows = [r for r in read_table(os.path.join(HERE, "moga_free.dat")) if all(r[c] <= 1.0 + 1e-9 for c in limits)]
        best = max(rows, key=lambda r: r["average_W"])
        design = {k: best[k] for k in params.DESIGN}
        extra = turbine.evaluate(design, detail=True)
        with open(os.path.join(HERE, "no_runaway_limit.json"), "w") as f:
            json.dump({"design": design, "average_W": best["average_W"], "peak_W": best["peak_W"],
                       "speed_rpm": extra["speed_rpm"], "free_run_rpm": extra["free_run_rpm"], "burst_rpm": extra["burst_rpm"],
                       "tip_radius": extra["tip_radius"]}, f, indent=1)
        print("without the free-run limit: %.0f W average, %.0f W best second, free run %.0f rpm, burst %.0f rpm"
              % (best["average_W"], best["peak_W"], extra["free_run_rpm"], extra["burst_rpm"]))
    if "robust" in steps:
        write_robust()
        run("robust")
        rows = read_table(os.path.join(HERE, "robust.dat"))
        p = sorted(r["peak_W"] for r in rows)
        e = sorted(r["average_W"] for r in rows)
        n = len(rows)
        print("robust: best second 5%% %.0f, median %.0f, 95%% %.0f W; 30 s average 5%% %.0f, median %.0f, 95%% %.0f W"
              % (p[n // 20], p[n // 2], p[-n // 20], e[n // 20], e[n // 2], e[-n // 20]))
        over = sum(r["free_run_stress_ratio"] > 1.0 for r in rows)
        print("robust: with the brake off, free-run stress passes the print strength in %d of %d samples (%.0f%%)"
              % (over, n, 100.0 * over / n))
