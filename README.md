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
| Peak brake power | 1.08 hp (806 W) |
| Energy in 30 s, from rest | 17,000 ft lbf (23.1 kJ) |
| Running speed | 16,000 rpm, reached in 2.7 s |
| Air | 32 SCFM at 90 psig supply, 1/4 NPT inlet |
| Size | 6.5 in long, 3.5 in deep, 6.5 in high; rotor 5.8 in diameter, 17 buckets |
| Printed plastic | 25.4 in3, 0.53 kg of PETG if printed solid |
| Largest print | housing body, 161 x 166 mm on the bed, 50 mm tall |

## Deliverables

| File | What it is |
| --- | --- |
| `ntop/Hackallax_Air_Motor.ntop` | The notebook: implicit, parametric, 10 sections from `00 Params` to `09 Visualization`. |
| `docs/BOM.md`, `docs/BOM.csv` | Bill of materials: description, size and quantity of each part. |
| `docs/assembly_instructions.html` (and `.pdf`) | Six steps with a picture each, print settings and running notes. |
| `docs/nozzle_drawing.pdf` (and `.svg`, `.png`) | Toleranced drawing of the machined nozzle. |
| `docs/report.html` (and `.pdf`) | Three page design report. |

## How it is put together

- **Shaft:** a 3/8 in shoulder screw. Its coupling nut clamps bearing, rotor and bearing
  against the screw head. The nut's 1/2 in hex is the output.
- **Housing:** a round body and a flat cover. A 0.16 in ring surrounds the rotor; the end
  walls are 0.08 in, close to the rim and buckets and stepped away over the web.
  Bearing, rotor and nozzle drop into the body from the front.
- **Nozzle:** machined from 3/4 in square bar, 1/4-18 NPT inlet. It presses into a slot
  against four crush ribs, and one bolt passes through a notch in it and keys it.
- **Exhaust liner:** a round Schwarz P acoustic liner on the back. The exhaust leaves
  through a window low in the back wall, runs up the gap between that wall and the
  liner and out at the top. The facesheet holes are built from the same cell
  coordinates as the lattice, so every hole opens into a channel.
- **Stand:** two skids printed with the body, each with a hold-down hole in front of the
  cover, and a foot under the liner that stops the motor tipping back.
- **Fasteners:** four identical 1/4-20 x 2-1/2 bolts clamp cover, body and liner. Heads
  at the front, nuts on the flat back of the liner.

The first layout (commit `f6f9aef`) was a square housing on a silencer stand: 10.9 in
high and 104 in3 of plastic. This one is 6.5 in high and uses 25 in3, with the same
rotor, nozzle, shaft and predicted performance.

## Layout

| Path | What it is |
| --- | --- |
| `model/params.py` | Rig assumptions, fixed hardware and the design variables. The single source of truth. |
| `model/turbine.py` | Analytical model: nozzle, bucket forces, windage, rotor inertia and the 30 s spin-up. |
| `model/liner.py` | Sizing of the exhaust liner. |
| `model/make_design.py` | Rounds the optimum to sizes that can be made and writes `ntop/build/design.json`. |
| `dakota/run_study.py` | Latin hypercube sampling, multi-objective optimisation and a robustness sample. |
| `ntop/build/nb.py` | Small expression builder on top of the nTop Notebook API. |
| `ntop/build/build.py` | Builds the notebook from `design.json`. |
| `ntop/build/verify.py` | Probes the built model: clear jet and exhaust paths, running clearances, liner holes, thread hand. |
| `ntop/build/measure.py` | Measures the volume of each printed part in nTop (`material.json`). |
| `ntop/build/render.py` | Renders the pictures (orthographic). |
| `tools/ntc.py` | Console client for nTop. |
| `tools/recolor.py`, `tools/ntopfile.py` | Write the nTop palette colours into the saved notebook. |
| `docs/make_drawing.py`, `docs/make_docs.py` | Generate the drawing, the bill of materials, the instructions and the report. |

## Rebuilding

Everything is generated, so a change to an assumption flows through to the notebook and
the documents:

```
bash run_all.sh            # study, notebook, pictures, docs (about 25 minutes)
bash run_all.sh docs       # one stage
```

The `notebook` and `pictures` stages need nTop running with a notebook open and its
Python Console panel open, and they replace whatever notebook is open. Dakota is
expected at `C:\Program Files\dakota-6.23.0-public-windows.Windows.x64-gui_cli`.

When the real rig is known, change `RIG` in `model/params.py` and run the script again
before the nozzle is machined: the throat and exit diameters come from the optimisation.

## What is checked and what is not

- Checked: every block in the notebook builds; the fifteen design checks in section 08
  pass (fits, bolt length, exhaust area, printer bed); 79 field probes confirm a clear
  jet path, a clear exhaust path, the running clearances, that the probed liner holes
  open into lattice channels, and that every thread is right-handed; the printed parts
  need no support by construction.
- Not checked: nothing is printed, machined or run. No CFD or FEA was run: the loss
  coefficients and the stress formula are textbook estimates, and the robustness sample
  (peak power 0.65 to 1.46 hp, 5% to 95%) is the honest size of that uncertainty.
- **Do not run the motor without the brake coupled.** Unloaded it reaches about
  28,600 rpm. The rotor was sized to survive that with a 1.25 margin on stress, but it
  is a printed part, and the 0.16 in housing ring is sized to stop a shed bucket, not a
  burst hub.
- **Hold the skids down.** The reaction torque (up to 7 in lbf at stall) is more than
  the motor's weight resists.

`ntop-api-beta-feedback-log.md` holds notes on the nTop Notebook API written while
building this. It stays local unless you choose to share it.
