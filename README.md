# Hackallax air motor

A single-jet Pelton air turbine for the Hackallax 30 second timed run, sized for the
organisers' rig as they published it on 1 December 2026: one 20 gallon tank charged full
and left to blow down, 1/4 in tubing, and a DC motor used as a generator into a resistor.
The score is the electrical power in the resistor, as a 30 second average and as the best
one second.

A round housing on two skids with the exhaust liner bolted to its back, and a
flat belt to the organisers' 1 hp Baldor generator (5.94 to 1): six printed parts, one
machined nozzle, standard inch hardware (with one flat cut on the shaft screw) and one
belt. Inch-pound-second units throughout.

**Nothing here has been built or tested.** Every performance number is a model
prediction. What the organisers' sheet leaves open (below) is a stated assumption in
`model/params.py`.

| | |
| --- | --- |
| Score: 30 s average in the load | 343 W predicted in the nominal case; 113 to 320 W over the uncertainty sample (5% to 95%), median 192 W |
| Score: best one second | 497 W predicted, 5.2 s into the run; 166 to 462 W over the sample (5% to 95%), median 278 W |
| Energy in the load in 30 s | 10.3 kJ (7,600 ft lbf) |
| At the shaft | 0.81 hp (600 W) peak, 4.3 in lbf |
| Wheel speed | 11,800 rpm at the peak, 7,700 rpm at 30 s as the tank empties |
| Generator | Baldor CDP3450 at 1,990 rpm, 62 V and 8.1 A into 7.67 ohm: inside its 2,500 rpm and 9.7 A ratings |
| Load | 7.67 ohm from 2 of the organisers' resistors: 10 ohm in parallel with 33 ohm |
| Air | one tank from 200 to 108 psig: 36% of its air; 36 SCFM at the start |
| Inlet | 1/4 in push-to-connect tube fitting in the nozzle's 1/4-18 NPT thread |
| Size | housing 7.17 in diameter, rotor 6.65 in diameter with 17 buckets; 7.33 in from the wheel's shaft to the generator's |
| Printed plastic | 52.8 in3, 1.10 kg of PETG if printed solid |
| Largest print | housing body, 182 x 195 mm on the bed, 78 mm tall |

## Read this first

- **The nominal case is the top of the range.** The sheet does not say how long the
  hose is, how many quick-disconnects are in it, or whether the hose is fed at tank
  pressure. The model's nominal answers (25 ft, two couplers, full tank pressure, middling
  losses) give 343 W; across the plausible range of those and of the loss coefficients
  the median is 192 W. About 57% of the tank's pressure is lost before the nozzle
  in the nominal case.
- **A regulator changes everything.** If the hose is fed through the compressor's
  regulator at 125 psig the same motor makes about 242 W, and at 90 psig about
  123 W. The compressor's manual shows only a regulated outlet. Ask.
- **"Full pressure" is taken as 200 psig**, the compressor's cut-out. The sheet's only
  pressure figure is the tank's rating, 225 psi. At 225 psig the same motor would make
  417 and 594 W, and it would be 10% past its lost-belt limit.
- **A lost belt is a burst case.** The rotor is sized so that, with the belt off and a
  full tank, it reaches about 22,900 rpm at 80% of the print's strength. That holds
  at the assumed windage coefficient (0.045) only. The wheel runs in a close casing,
  which is the low-windage case: at 0.03 it is at its strength, at 0.01 it
  would reach 32,300 rpm and 159% of it. In 19% of the uncertainty sample it
  passes the strength, and the printed housing would not hold the 1,870 ft lbf it then
  carries. Run it behind a guard (3/4 in plywood or 1/4 in polycarbonate), out of the plane
  of the wheel, with a cover over the belt and a hand on the air valve.
- **An open load overspeeds the generator.** With the belt on and the resistor
  disconnected the generator is driven to about 3,740 rpm and 125 V. Fix the load
  leads with ring terminals, and see volts on the oscilloscope before opening the valve
  fully.
- **The lost-belt limit costs about 19%.** Without it the optimum is a small, fast
  wheel making 421 W average and 606 W best second that cannot lose its load at
  all. Keeping the limit was a judgment call; it is one constraint in `model/turbine.py`
  (`g_runaway`). A rotor in a stronger filament would move it.
- **Hold the motor down.** The belt pulls 26 lbf at shaft height, running or not,
  and tries to tip the motor toward the generator: the screw of the far skid holds
  24 lbf. The skids are 3/8 in thick, with slots for 1/4 in hex head screws (bolts
  through the bench are better than wood screws) and a flat pad 1 in long at the front
  end of each for a C-clamp where the bench cannot be drilled.
- **A flat belt drives by friction.** It has to be fitted at about 14 lbf a side
  (1.0 lbf at the middle of one side moves it 1/8 in) to carry the 8 lbf of pull
  with a friction of 0.4 on printed PETG, which is assumed. It slips above 11 lbf,
  and a belt that slips is a lost load. It must be a cord or fabric cored belt: a plain
  stretch belt of urethane cannot be fitted that tight at this size. Keep oil off it.
- **The torque does not rely on friction on the shaft.** One flat is cut on the shoulder of
  the shaft screw (0.325 in across, 2.10 in long; `docs/shaft_flat_drawing.pdf`). The rotor
  and the drive pulley each have a matching flat printed in their bore, so neither can turn
  on the shaft: the rotor's starts to yield at 9 in lbf and would shear at 40, against
  4.3 running, 8.2 at a standstill and 5.6 where the belt slips. The hex nut still clamps
  the stack at 20 in lbf, which would carry 24 in lbf by friction on its own, but only to
  hold it together: the printed faces are at 57% of the print's strength and creep, so
  tighten twice and check the paint line after every run. Do not ream or drill the two
  bores. The flat is the one change to a bought part. On the generator the key carries the
  torque and two set screws hold the pulley. The belt itself drives by friction, by choice.
- **The coupling to the generator may change.** The organisers' sheet now says "To be
  updated: a common shaft coupling geometry that Parallax will provide", in place of the
  line that asked builders to prepare their own. The generator pulley here goes straight
  on the generator's keyed shaft, as the sheet of 1 December asked. Its hub is the part
  that will have to change when the coupling is published.
- **First run:** no belt, 25 psig, behind the guard, with a tachometer, to measure the
  windage the model had to assume: about 5,200 rpm is as assumed, near 8,400 rpm it is
  low, and then a belt lost above 106 psig would burst the rotor.
- **nTop units.** The notebook is authored in inches, but nTop shows values in the
  session's own unit setting. Set nTop to inches to see them as written; the scripts
  work either way.

## Questions for the organisers

1. Is the hose fed at tank pressure, or through the compressor's regulator? At what setting?
2. Is "full pressure" 200 psig (the compressor's cut-out) or the tank's 225 psi?
3. One tank, two or three, and on one hose or a hose each? (Two on one hose give about
   433 W average, three about 468 W. Two with a hose each give about 606 W, and
   then the motor is 23% past its lost-belt limit: it would have to be re-sized.)
4. How long is the shop hose, and how many quick-disconnects are in it?
5. Who brings the 1/4 in tube and the fitting into the manifold? What bore and length is
   the tube, and may one engine use two manifold outlets? (A 1/8 in bore tube would choke
   this motor.)
6. Is a belt drive accepted where the sheet says "gearbox"?
7. Does the 30 s clock start with the wheel at rest?
8. What is the generator's top safe speed, and is there a current limit beyond the nameplate?
9. What does the generator stand on, and how may the motor be fixed beside it? (The
   motor's skids take 1/4 in screws or C-clamps; the generator's base has six 0.34 in
   slots, 4.88 in apart.)
10. Is there a valve at the manifold, and a regulator for a first run at 25 psig?
11. The sheet now promises "a common shaft coupling geometry": what is it, when is it
    published, and may a pulley still go straight on the generator's keyed shaft?
12. May purchased hardware be brought (bearings, shoulder screw, flat belt, tube fitting),
    or must everything come from the workstation stock? What is in the stock?

## What the participant guide adds

Read on 2 December 2026 (the event's details page):

- **Three separate awards** for the air motor: peak power, total work over the 30 s, and
  best engineering, which is judged on elegance, best use of manufacturing methods,
  originality, simplicity of design and robustness. The two measured ones are the
  best second and the 30 s average of this model.
- **Parts must be manufactured during the hackathon** (10:30 Saturday to 2:00 PM Sunday,
  with overnight access). The design may be prepared before: the guide says to. Nothing
  can be printed ahead, so the test prints in the instructions are Saturday morning's
  first job, and the rotor, the body and the liner, the long prints, start straight after.
- **Repositories must be public**, teams are three to five people, and the submission
  asks for a one-minute demo video (the one here runs 66 s) and for what was made with
  Parallax's and Anthropic's resources. Say plainly what was designed before the event.
- **On site:** Bambu Lab H2S printers, two Formlabs SLS printers, a laser welder, 3 and
  5 axis CNC machines and a stocked workstation. An SLS nylon rotor has no layers and no
  overhang limit and is stronger for its weight: it would let the lost-belt limit move
  and is the obvious upgrade if a machine is free. It is flagged here, not designed.
- **Compressed air may not be used without authorization.** Arrange the 25 psig first
  run with Parallax's staff.

## Deliverables

| File | What it is |
| --- | --- |
| `ntop/Hackallax_Air_Motor.ntop` | The notebook: implicit, parametric, 11 sections from `00 Params` to `10 Visualization`. |
| `docs/BOM.md`, `docs/BOM.csv` | Bill of materials: description, size and quantity of each part, and what to bring besides. |
| `docs/assembly_instructions.html` (and `.pdf`) | Seven steps with a picture each, print settings, and a page on running it safely. |
| `docs/nozzle_drawing.pdf` (and `.svg`, `.png`) | Toleranced (GD&T) drawing of the machined nozzle, HACKALLAX-AM-005. |
| `docs/shaft_flat_drawing.pdf` (and `.svg`, `.png`) | The one flat cut on the bought shaft screw: where it goes and how deep (HACKALLAX-AM-008). |
| `docs/purchased_parts_drawings.pdf` (and `docs/drawings/*.png`) | A drawing list, then a check sheet for each of the eleven kinds of purchased part as it is bought (HACKALLAX-AM-P08 to P18): the part to scale, its size or thread callout, its material, how many are needed, and the sizes to measure on build day with the band to accept. |
| `docs/report.html` (and `.pdf`) | Three page design report, with the organisers' sheet line by line. |
| `docs/testing_guide.html` (and `.pdf`) | Seven stages from the printed parts to the scored run: what to measure, what each run should read (as modelled, middling and weak), when to stop, and a record sheet. |
| `video/hackallax_air_motor.mp4` | 66 second video: the parts being printed and machined, the seven assembly steps, the exhaust liner cut open with its predicted acoustics, and the motor driving the generator with its predicted power, speed, torque and energy on screen. |

## How it is put together

- **Shaft:** a 3/8 x 2-3/4 in shoulder screw with one flat on its shoulder. A standard
  5/16-18 hex nut clamps bearing, rotor, bearing and the drive pulley against the screw
  head over a flat washer and a split lock washer. The torque goes from the rotor into the
  flat and from the flat into the pulley; the nut only holds the stack together.
- **Rotor:** 17 buckets, 6.65 in across, printed solid on its flat face. Its web is
  0.47 in thick under a 0.81 in wide rim: a thinner web, lying on one face, lets the
  rim roll over as the wheel spins (`model/rotor_fe.py`). The two cups of each bucket
  are 0.04 in apart where they come closest, so the ridge between them prints as solid
  layers instead of a knife edge. The land that sits on the shaft's flat is in the front of
  the hub only, where the spin stress at the bore is 44% of its peak.
- **Drive:** a flat belt, 3/4 in wide and 27 in round on the inside, from a 1.00 in
  pulley on the shaft to a 6.25 in crowned pulley keyed to the generator and held by two
  set screws a quarter turn apart (one on the key, one on the shaft). The crown,
  0.020 in, keeps the belt in the middle, and both pulleys have a flange each side of it,
  so it cannot run off either: 5.94 to 1, so the
  wheel can turn near its best speed while the generator stays under 2,500 rpm, also
  when the load comes open. The front faces of the two pulleys are level, so a
  straightedge lines them up.
- **Load:** 7.67 ohm from the organisers' bank (10 ohm in parallel with 33 ohm). The hottest resistor
  carries 382 W of its 1,000 W.
- **Housing:** a round body and a flat cover. A ring surrounds the rotor; the end walls
  are 0.08 in. The body's back wall sits close to the rim and the buckets and steps away
  over the web; ribs from each bearing boss stiffen both walls. On the cover they are laid
  out like a segmented skylight dome: the boss as the hub, 8 spokes, a middle ring
  and an outer ring that stops short of the bolts, all trimmed to a shallow dome.
- **Nozzle:** machined from 1 in square bar: 1/4-18 NPT inlet, #19 (0.1660 in)
  throat, 0.182 in exit. The chamber is made as wide as the bar, so the cover holds
  the bar down on its seat; four crush ribs centre it and one bolt through a notch keys it.
- **Exhaust liner:** a round Schwarz P acoustic liner on the back. The exhaust leaves
  through a window low in the back wall, runs up the gap between that wall and the
  liner and out at the top. The facesheet holes are built from the same cell
  coordinates as the lattice, so every hole opens into a channel. The corner-hole
  network is tuned to 2.87 kHz, the bucket tone in the middle of the run (the tone
  falls from 3.3 to 2.2 kHz as the tank empties). Its back pressure costs 0.6% of
  the power. A 0.26 in hole on the shaft's axis lets a hex key reach the shaft screw.
- **Stand:** two skids 3/8 in thick printed with the body, each on a leg 3/8 in thick
  (it was 0.16 in). The legs were thickened away from the hold-down slots, toward the air
  inlet, so the slots, their washers and the footprint are where they were; the leg under
  the nozzle stops 0.11 in short of the block round the nozzle bar. Each leg runs on in
  front of the cover as a gusset beside its slot, with a flat pad for a C-clamp beyond, and
  a foot under the liner stops the motor tipping back.
- **Generator:** the organisers' Baldor CDP3450, modelled to Baldor's drawing 34LY5990:
  5.81 in body, 6.19 in fan cover, 12.52 in long behind its mounting face, 5/8 in
  shaft 2.06 in long with a 3/16 in key, and six 0.34 in slots in its base, 4.88 in
  apart across the shaft. The housing clears it by 0.65 in.
- **Fasteners:** four identical 1/4-20 x 2-3/4 bolts with lock nuts clamp cover, body
  and liner. Heads at the front, nuts on the flat back of the liner.

## Layout

| Path | What it is |
| --- | --- |
| `model/params.py` | The organisers' rig, their generators and load bank, fixed hardware and the design variables. The single source of truth. |
| `model/supply.py` | The air path from the tank to the nozzle: orifices and pipe friction, as a pressure recovery. |
| `model/turbine.py` | Analytical model: tank blow-down, nozzle, bucket forces, windage, belt, generator and resistor, the 30 s run, and the two fault cases (belt off, load open). |
| `model/rotor_fe.py` | Finite element check of the rotor under spin: rim roll, growth and stress at the running and fault speeds. |
| `model/load.py` | Every resistance the organisers' load bank makes from four resistors or fewer, and the power in its hottest resistor. |
| `model/liner.py` | Sizing of the exhaust liner. |
| `model/make_design.py` | Rounds the optimum to sizes that can be made and bought (drills, belts, pulleys, resistors, screws), polishes it on that grid and writes `ntop/build/design.json`. |
| `model/check_liner.py` | Checks every facesheet hole against the lattice and measures the lattice wall. |
| `dakota/run_study.py` | Latin hypercube sampling, multi-objective optimisation on the two scores and a robustness sample. |
| `ntop/build/nb.py` | Small expression builder on top of the nTop Notebook API. |
| `ntop/build/build.py` | Builds the notebook from `design.json`. |
| `ntop/build/units.py` | Converts what nTop's console returns to inches, whatever the session's unit setting. |
| `ntop/build/verify.py` | Probes the built model: jet and exhaust paths, running clearances, liner holes, thread hand. |
| `ntop/build/measure.py` | Measures the volume of each printed part in nTop (`material.json`). |
| `ntop/build/audit.py` | Intersects every pair of parts, proves the running clearances, tool access and bed faces, checks the notebook rules. |
| `ntop/build/render.py` | Renders the pictures (orthographic). |
| `tools/ntc.py` | Console client for nTop. |
| `tools/open_ntop_console.ps1` | Opens nTop's Python Console when no key can be sent to its window (a locked desktop). |
| `tools/recolor.py`, `tools/ntopfile.py` | Write the nTop palette colours into the saved notebook. |
| `docs/make_drawing.py`, `docs/make_part_drawings.py` | Draw the nozzle's toleranced drawing and the flat on the shaft screw; draw the check sheets of the purchased parts. |
| `docs/make_docs.py`, `docs/make_readme.py` | Generate the bill of materials, the instructions, the report and this file. |
| `model/test_plan.py`, `docs/make_testing_guide.py` | Run the model on the supplies the tests step through (`ntop/build/test_plan.json`) and write the testing guide. |
| `video/` | The video and everything that makes it: meshes out of nTop, a USD scene, rendering in NVIDIA Omniverse. See `video/README.md`. |

## Rebuilding

Everything is generated, so a change to an assumption flows through to the notebook and
the documents:

```
bash run_all.sh            # study, notebook, pictures, audit, docs (about an hour and a half)
bash run_all.sh docs       # one stage
```

The video has its own script, `bash video/make_video.sh` (about two hours; it
needs Omniverse Kit, see `video/README.md`).

The `notebook`, `pictures` and `audit` stages need nTop running with a notebook open and
its Python Console panel open, and they replace whatever notebook is open. Dakota is
expected at `C:\Program Files\dakota-6.23.0-public-windows.Windows.x64-gui_cli`.

When the organisers answer the questions above, change `RIG` in `model/params.py` and
run the script again before the nozzle is machined and the parts are printed: the throat,
the rotor, the belt ratio and the load resistance all come from the optimisation.

The wheel, the nozzle and the belt are held at the sizes of the study of 2 December
(`HELD_DESIGN` in `model/params.py`). The study is still run on the current model, and
its own optimum is recorded beside the design: a 6.87 in wheel on a 26.5 in belt
scoring 345 and 500 W, which is not worth new sizes for bought and machined parts
this close to the build. Set `HELD_DESIGN = None` to take the study's point instead.

## What is checked and what is not

- Checked in the model: every block in the notebook builds; the 27 design checks in
  section 09 pass; all 149 pairs of parts were intersected in nTop and only the 3 press
  fits overlap; the rotor's whole envelope clears the casing; a socket reaches every bolt
  head and nut, the shaft's hex nut and both of the pulley's set screws, a wrench reaches
  both hold-down screws, a C-clamp fits on the pad of each skid and the hex key reaches the
  shaft screw through the liner; neither the rotor nor the drive pulley touches the shaft
  screw except where its flat meets theirs; no rib of the cover is under a bolt's washer; all 592
  liner holes open into the right channel; the four threads are right-handed; each
  printed part has plastic on its bed face and none beyond it; everything that turns
  (rotor, screw head, drive pulley and nut, generator pulley and set screws) was swept
  round its axis, grown by a running gap and found clear of everything that stands
  still, and the belt is 0.10 in or more from the housing, the bolts and the generator
  all the way round; each leg is solid plastic right into the housing wall.
- Checked in the video's scene (`video/check_motion.py`): in every shot the wheel turns
  the way the jet pushes it, everything on its shaft turns with it, the generator's side
  turns the same way and slower by the belt's ratio, nothing turns fast enough to be seen
  going backwards, and every nut goes on right-handed.
- Checked by finite elements (`model/rotor_fe.py`, PETG at 300,000 psi): with the belt
  off the bucket tips move 0.041 in along the shaft, with 0.101 in beside them, and the
  peak stress is 75% of the print's strength at the assumed windage.
- Not checked: nothing is printed, machined or run. No CFD was run. The loss
  coefficients are textbook estimates; the bucket windage coefficient in particular
  decides the free-run speed and is known only to a factor of about three either way. The
  jet travels 10 exit diameters to the buckets, and what a Mach 1.9 jet keeps over
  that distance is an estimate. The tank's blow-down exponent (1.25), the brush drop (1 V)
  and the losses of the hose and couplers are assumptions. The liner's attenuation is an
  estimate from a formula used outside its tested range: expect of the order of 10 dB at
  the bucket tone. The belt's friction on printed PETG is assumed, not measured.
  The nTop checks are on nominal geometry: no shrink, warp or hardware tolerance.
- Print risks to try first: the roof of each cup is a steep overhang, the liner
  facesheet bridges between the tops of the lattice, the bearing seats rely on crush
  ribs, and the two bores that slide on the flatted shaft are not reamed. Print the drive
  pulley first (its bore is the gauge for the rotor's), then one bucket, a bearing seat and
  the front 1 in of the generator pulley's hub before the full parts.

`ntop-api-beta-feedback-log.md` holds notes on the nTop Notebook API written while
building this. It is tracked in this repository and was pushed to GitHub with it at the
owner's choice; it has not been sent anywhere else.
