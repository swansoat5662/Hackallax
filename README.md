# Hackallax air motor

A single-jet Pelton air turbine for the Hackallax 30 second test (peak power, most
energy, best engineering). Four printed parts, one machined nozzle and standard inch
hardware. Inch-pound-second units throughout.

Nothing here has been built or tested, and the event has published no rig details, so
the supply pressure, the air line and the brake are stated assumptions in
`model/params.py`.

## Layout

| Path | What it is |
| --- | --- |
| `model/params.py` | Rig assumptions, fixed hardware and the design variables. The single source of truth. |
| `model/turbine.py` | Analytical model: nozzle, bucket forces, windage, rotor inertia and the 30 s spin-up. |
| `model/liner.py` | Sizing of the Schwarz P exhaust liner. |
| `model/make_design.py` | Writes `ntop/build/design.json`, which the notebook is built from. |
| `dakota/` | Latin hypercube study and multi-objective optimisation. |
| `ntop/build/` | Scripts that build the notebook through the nTop Notebook API. |
| `ntop/Hackallax_Air_Motor.ntop` | The notebook. |
| `tools/` | Console client for nTop and the `.ntop` file reader used for colours. |
| `docs/` | Bill of materials, assembly instructions, nozzle drawing and report. |

## Rebuilding the notebook

nTop must be running with a notebook open and the Python Console panel open.

```
python model/make_design.py
python tools/ntc.py -f ntop/build/nb.py -f ntop/build/build.py -t 1800
```
