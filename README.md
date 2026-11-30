# Hackallax air motor

A single-jet Pelton air turbine for the Hackallax 30 second test (peak power, most
energy, best engineering). A round housing on two skids with the exhaust liner bolted to
its back: four printed parts, one machined nozzle and standard inch hardware.
Inch-pound-second units throughout.

**Nothing here has been built or tested.** The event has published no rig details, so
the supply pressure, the air line and the brake are stated assumptions in
`model/params.py`. Every performance number is a model prediction.

| | |
| --- | --- |
| Peak brake power | 0.78 hp (585 W) nominal; 0.45 to 1.09 hp over the uncertainty sample |
| Energy in 30 s, from rest | 12,300 ft lbf (16.6 kJ) |
| Running speed | 15,100 rpm; 95% of it in 3.1 s |
| Air | 25 SCFM at 90 psig supply, 1/4 NPT inlet |
| Size | 6.4 in long, 3.7 in deep, 6.3 in high; rotor 5.6 in diameter, 17 buckets |
| Printed plastic | 24.6 in3, 0.51 kg of PETG if printed solid |
| Largest print | housing body, 156 x 161 mm on the bed, 50 mm tall |

## Read this first

- **A lost brake is a burst case.** The rotor is sized so that, unloaded at 90 psig, it
  reaches about 28,800 rpm at 80% of the print's strength. That holds at the nominal
  windage coefficient only: in 28% of the uncertainty sample it passes the strength, and
  the printed housing would not contain the roughly 1,000 ft lbf it then carries. Run it
  behind a guard, out of the plane of the wheel, with the brake coupling retained and a
  hand on the air valve.
- **That limit costs power.** Without it the optimum is a small, fast wheel making about
  1.10 hp that cannot lose its brake at all. Keeping it was a judgment call; it is one
  constraint in `model/turbine.py` (`g_runaway`).
- **First run:** unloaded at 20 psig with a tachometer, to measure the windage the model
  had to assume. The instructions say what speed to expect and what to do if it is higher.
- **Hold the skids down.** The reaction torque is more than the motor's weight resists.
- **nTop units.** The notebook is authored in inches, but nTop shows values in the
  session's own unit setting. Set nTop to inches to see them as written; the scripts
  work either way.

## Deliverables

| File | What it is |
| --- | --- |
| `ntop/Hackallax_Air_Motor.ntop` | The notebook: implicit, parametric, 10 sections from `00 Params` to `09 Visualization`. |
| `docs/BOM.md`, `docs/BOM.csv` | Bill of materials: description, size and quantity of each part. |
| `docs/assembly_instructions.html` (and `.pdf`) | Six steps with a picture each, print settings and running notes. |
| `docs/nozzle_drawing.pdf` (and `.svg`, `.png`) | Toleranced drawing of the machined nozzle. |
| `docs/report.html` (and `.pdf`) | Three page design report. |
| `video/hackallax_air_motor.mp4` | 66 second video: the parts being printed and machined, the six assembly steps, the exhaust liner cut open with its predicted acoustics, and the motor running with its predicted performance on screen. |

## How it is put together

- **Shaft:** a 3/8 in shoulder screw. Its coupling nut clamps bearing, rotor and bearing
  against the screw head over a flat washer and a split lock washer. The nut's 1/2 in
  hex is the output.
- **Housing:** a round body and a flat cover. A 0.16 in ring surrounds the rotor; the end
  walls are 0.08 in, close to the rim and buckets, stepped away over the web and
  stiffened by eight ribs from each bearing boss.
- **Nozzle:** machined from square bar, 1/4-18 NPT inlet. The chamber is made as wide as
  the bar, so the cover holds the bar down on its seat; four crush ribs centre it and one
  bolt through a notch keys it.
- **Exhaust liner:** a round Schwarz P acoustic liner on the back. The exhaust leaves
  through a window low in the back wall, runs up the gap between that wall and the
  liner and out at the top. The facesheet holes are built from the same cell
  coordinates as the lattice, so every hole opens into a channel.
- **Stand:** two skids printed with the body, each with a hold-down hole in front of the
  cover, and a foot under the liner that stops the motor tipping back.
- **Fasteners:** four identical 1/4-20 x 2-1/2 bolts with lock nuts clamp cover, body and
  liner. Heads at the front, nuts on the flat back of the liner.

## Layout

| Path | What it is |
| --- | --- |
| `model/params.py` | Rig assumptions, fixed hardware and the design variables. The single source of truth. |
| `model/turbine.py` | Analytical model: nozzle, bucket forces, windage, casing temperature, rotor inertia and the 30 s spin-up. |
| `model/liner.py` | Sizing of the exhaust liner. |
| `model/make_design.py` | Rounds the optimum to sizes that can be made, polishes it on that grid and writes `ntop/build/design.json`. |
| `model/check_liner.py` | Checks every facesheet hole against the lattice and measures the lattice wall. |
| `dakota/run_study.py` | Latin hypercube sampling, multi-objective optimisation and a robustness sample. |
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
bash run_all.sh            # study, notebook, pictures, audit, docs (about 50 minutes)
bash run_all.sh docs       # one stage
```

The video has its own script, `bash video/make_video.sh` (about two hours; it
needs Omniverse Kit, see `video/README.md`).

The `notebook`, `pictures` and `audit` stages need nTop running with a notebook open and
its Python Console panel open, and they replace whatever notebook is open. Dakota is
expected at `C:\Program Files\dakota-6.23.0-public-windows.Windows.x64-gui_cli`.

When the real rig is known, change `RIG` in `model/params.py` and run the script again
before the nozzle is machined and the parts are printed: the throat, the rotor and with
them the housing all come from the optimisation.

## What is checked and what is not

- Checked in the model: every block in the notebook builds; the nineteen design checks in
  section 08 pass; all 66 pairs of parts were intersected in nTop and only the press fits
  overlap; the rotor's whole envelope clears the casing; a socket reaches every bolt head
  and nut; all 657 liner holes open into the right channel; every thread is right-handed;
  the printed parts sit flat on the bed.
- Not checked: nothing is printed, machined or run. No CFD or FEA was run. The loss
  coefficients and the stress formula are textbook estimates; the bucket windage
  coefficient in particular decides the free-run speed and is known only to a factor of
  about three either way. The liner's attenuation is an estimate from a formula used
  outside its tested range: expect of the order of 10 dB at the bucket tone.
- Print risks to try first: the roof of each upper bucket cup is a steep overhang, the
  liner facesheet bridges between the tops of the lattice, and the bearing seats rely on
  crush ribs. Print one bucket and a small piece of liner before the full parts.

`ntop-api-beta-feedback-log.md` holds notes on the nTop Notebook API written while
building this. It stays local unless you choose to share it.
