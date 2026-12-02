# Hackallax air motor

A single-jet Pelton air turbine for the Hackallax 30 second timed run, sized for the
organisers' rig as they published it on 1 December 2026: one 20 gallon tank charged to
200 psig and left to blow down, 1/4 in tubing, and a DC motor used as a generator into a
resistor. The score is the electrical power in the resistor, as a 30 second average and
as the best one second.

A round housing on two skids with the exhaust liner bolted to its back, and a 16:86
timing belt to the organisers' 1 hp Baldor generator: six printed parts, one machined
nozzle, standard inch hardware and one belt. Inch-pound-second units throughout.

**Nothing here has been built or tested.** Every performance number is a model
prediction. What the organisers' sheet leaves open (below) is a stated assumption in
`model/params.py`.

| | |
| --- | --- |
| Score: 30 s average in the load | 435 W predicted; 179 to 438 W over the uncertainty sample (median 271 W) |
| Score: best one second | 626 W predicted, 4.2 s into the run; 261 to 636 W over the sample (median 398 W) |
| Energy in the load in 30 s | 13.1 kJ (9,630 ft lbf) |
| At the shaft | 1.01 hp (750 W) peak, 5.4 in lbf |
| Wheel speed | 11,700 rpm at the peak, 7,600 rpm at 30 s as the tank empties |
| Generator | Baldor CDP3450 at 2,180 rpm, 69 V and 9.1 A into 7.5 ohm: inside its 2,500 rpm and 9.7 A ratings |
| Air | one tank from 200 to 112 psig: 36% of its air; 35 SCFM at the start |
| Inlet | 1/4 in push-to-connect tube fitting in the nozzle's 1/4-18 NPT thread |
| Size | housing 7.65 in diameter, rotor 7.13 in diameter with 18 buckets; 7.86 in from the wheel's shaft to the generator's |
| Printed plastic | 43.6 in3, 0.91 kg of PETG if printed solid |
| Largest print | housing body, 194 x 199 mm on the bed, 50 mm tall |

## Read this first

- **The nominal case is near the top of the range.** The sheet does not say how long the
  hose is, how many quick-disconnects are in it, or whether the hose is fed at tank
  pressure. The model's nominal answers (25 ft, two couplers, full tank pressure) give
  435 W; across the plausible range of those and of the loss coefficients the median is
  271 W. About half of the tank's pressure is lost before the nozzle in the nominal case.
- **A regulator changes everything.** If the hose is fed through the compressor's
  regulator at 125 psig the same motor makes about 300 W, and at 90 psig about 150 W. Ask.
- **A lost belt is a burst case.** The rotor is sized so that, with nothing on its shaft
  and a full tank, it reaches about 22,800 rpm at 80% of the print's strength. That holds
  at the nominal windage coefficient only: in 20% of the uncertainty sample it passes the
  strength, and the printed housing would not contain the energy it then carries. Run it
  behind a guard, out of the plane of the wheel, with a guard over the belt and a hand on
  the air valve.
- **That limit costs about 15%.** Without it the optimum is a small, fast wheel making
  513 W average and 750 W best second that cannot lose its load at all. Keeping the limit
  was a judgment call; it is one constraint in `model/turbine.py` (`g_runaway`).
- **Printed pulleys.** The tooth form is a round approximation of HTD 5M. Test the belt
  on a printed pulley before the event. A purchased pair of the same tooth counts drops
  in if the bores are made to suit.
- **First run:** no belt, 20 psig, with a tachometer, to measure the windage the model had
  to assume. The instructions say what speed to expect and what to do if it is higher.
- **Hold the skids down**, and the generator: the belt pulls them together with about
  16 lbf and the centre distance sets the belt's tension.
- **nTop units.** The notebook is authored in inches, but nTop shows values in the
  session's own unit setting. Set nTop to inches to see them as written; the scripts
  work either way.

## Questions for the organisers

1. Is the hose fed at tank pressure, or through the compressor's regulator? At what setting?
2. One tank, two or three? (Two give about 540 W average, three about 580 W.)
3. How long is the shop hose, and how many quick-disconnects are in it?
4. How long is the 1/4 in tube, and may one engine use two manifold outlets?
5. Does the 30 s clock start with the wheel at rest?
6. How are the two scores weighed against each other?
7. Is there a speed or current limit on the generators beyond their nameplates?
8. What does the generator stand on, and how may the motor be fixed beside it?
9. Is the tubing they supply rated for 200 psi?

## Deliverables

| File | What it is |
| --- | --- |
| `ntop/Hackallax_Air_Motor.ntop` | The notebook: implicit, parametric, 11 sections from `00 Params` to `10 Visualization`. |
| `docs/BOM.md`, `docs/BOM.csv` | Bill of materials: description, size and quantity of each part. |
| `docs/assembly_instructions.html` (and `.pdf`) | Seven steps with a picture each, print settings and running notes. |
| `docs/nozzle_drawing.pdf` (and `.svg`, `.png`) | Toleranced drawing of the machined nozzle. |
| `docs/report.html` (and `.pdf`) | Three page design report, with the organisers' requirements one by one. |
| `video/hackallax_air_motor.mp4` | 66 second video: the parts being printed and machined, the seven assembly steps, the exhaust liner cut open with its predicted acoustics, and the motor driving the generator with its predicted power, speed, torque and energy on screen. |

## How it is put together

- **Shaft:** a 3/8 in shoulder screw. Its coupling nut clamps bearing, rotor, bearing and
  the drive pulley against the screw head over a flat washer and a split lock washer. The
  torque passes through that clamped stack by friction.
- **Drive:** an HTD 5M belt, 15 mm wide and 670 mm long, from a 16 tooth printed pulley
  on the shaft to an 86 tooth printed pulley keyed to the generator: 5.375 to 1, so the
  wheel can turn near its best speed while the generator stays under 2,500 rpm.
- **Load:** 7.5 ohm from the organisers' bank (two 1 ohm in parallel, two 1 ohm in
  series and two 10 ohm in parallel, all in series). The hottest resistor carries 209 W
  of its 1,000 W.
- **Housing:** a round body and a flat cover. A ring surrounds the rotor; the end walls
  are 0.08 in, close to the rim and buckets, stepped away over the web and stiffened by
  ribs from each bearing boss.
- **Nozzle:** machined from 7/8 in square bar: 1/4-18 NPT inlet, #25 (0.1495 in) throat,
  3/16 in exit. The chamber is made as wide as the bar, so the cover holds the bar down
  on its seat; four crush ribs centre it and one bolt through a notch keys it.
- **Exhaust liner:** a round Schwarz P acoustic liner on the back. The exhaust leaves
  through a window low in the back wall, runs up the gap between that wall and the
  liner and out at the top. The facesheet holes are built from the same cell
  coordinates as the lattice, so every hole opens into a channel. It is tuned to the
  bucket tone in the middle of the run (3.0 kHz; the tone falls from 3.5 to 2.3 kHz as
  the tank empties).
- **Stand:** two skids printed with the body, each with a hold-down hole in front of the
  cover, and a foot under the liner that stops the motor tipping back.
- **Fasteners:** four identical 1/4-20 x 2-1/2 bolts with lock nuts clamp cover, body and
  liner. Heads at the front, nuts on the flat back of the liner.

## Layout

| Path | What it is |
| --- | --- |
| `model/params.py` | The organisers' rig, their generators and load bank, fixed hardware and the design variables. The single source of truth. |
| `model/supply.py` | The air path from the tank to the nozzle: orifices and pipe friction, as a pressure recovery. |
| `model/turbine.py` | Analytical model: tank blow-down, nozzle, bucket forces, windage, belt, generator and resistor, and the 30 s run. |
| `model/load.py` | Every resistance the organisers' load bank can make, and the power in its hottest resistor. |
| `model/liner.py` | Sizing of the exhaust liner. |
| `model/make_design.py` | Rounds the optimum to sizes that can be made and bought (drills, belts, pulleys, resistors), polishes it on that grid and writes `ntop/build/design.json`. |
| `model/check_liner.py` | Checks every facesheet hole against the lattice and measures the lattice wall. |
| `dakota/run_study.py` | Latin hypercube sampling, multi-objective optimisation on the two scores and a robustness sample. |
| `ntop/build/nb.py` | Small expression builder on top of the nTop Notebook API. |
| `ntop/build/build.py` | Builds the notebook from `design.json`. |
| `ntop/build/units.py` | Converts what nTop's console returns to inches, whatever the session's unit setting. |
| `ntop/build/verify.py` | Probes the built model: jet and exhaust paths, running clearances, liner holes, thread hand. |
| `ntop/build/measure.py` | Measures the volume of each printed part in nTop (`material.json`). |
| `ntop/build/audit.py` | Intersects every pair of parts, proves the running clearances and tool access, checks the notebook rules. |
| `ntop/build/render.py` | Renders the pictures (orthographic). |
| `tools/ntc.py` | Console client for nTop. |
| `tools/recolor.py`, `tools/ntopfile.py` | Write the nTop palette colours into the saved notebook. |
| `docs/make_drawing.py`, `docs/make_docs.py` | Generate the drawing, the bill of materials, the instructions and the report. |
| `video/` | The video and everything that makes it: meshes out of nTop, a USD scene, rendering in NVIDIA Omniverse. See `video/README.md`. |

## Rebuilding

Everything is generated, so a change to an assumption flows through to the notebook and
the documents:

```
bash run_all.sh            # study, notebook, pictures, audit, docs (about two hours)
bash run_all.sh docs       # one stage
```

The video has its own script, `bash video/make_video.sh` (about three hours; it
needs Omniverse Kit, see `video/README.md`).

The `notebook`, `pictures` and `audit` stages need nTop running with a notebook open and
its Python Console panel open, and they replace whatever notebook is open. Dakota is
expected at `C:\Program Files\dakota-6.23.0-public-windows.Windows.x64-gui_cli`.

When the organisers answer the questions above, change `RIG` in `model/params.py` and
run the script again before the nozzle is machined and the parts are printed: the throat,
the rotor, the belt ratio and the load resistance all come from the optimisation.

## What is checked and what is not

- Checked in the model: every block in the notebook builds; the 23 design checks in
  section 09 pass; all 132 pairs of parts were intersected in nTop and only the five press fits overlap; the rotor's whole envelope clears the casing; a socket
  reaches every bolt head and nut, the coupling nut and the pulley's set screw; all 673
  liner holes open into the right channel; every thread is right-handed; the printed
  parts sit flat on the bed; the belt's length closes on a whole number of teeth at the
  stated centre distance.
- Not checked: nothing is printed, machined or run. No CFD or FEA was run. The loss
  coefficients and the stress formula are textbook estimates; the bucket windage
  coefficient in particular decides the free-run speed and is known only to a factor of
  about three either way. The tank's blow-down exponent (1.2) and the losses of the hose
  and couplers are assumptions. The generator's inertia comes from a distributor's
  listing, not from Baldor. The liner's attenuation is an estimate from a formula used
  outside its tested range: expect of the order of 10 dB at the bucket tone.
- Print risks to try first: the roof of each upper bucket cup is a steep overhang, the
  liner facesheet bridges between the tops of the lattice, the bearing seats rely on
  crush ribs and the pulleys' teeth are small. Print one bucket, a small piece of liner
  and the drive pulley before the full parts.

`ntop-api-beta-feedback-log.md` holds notes on the nTop Notebook API written while
building this. It stays local unless you choose to share it.
