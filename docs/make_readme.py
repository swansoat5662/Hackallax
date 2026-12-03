"""Write README.md at the top of the repository from the same numbers as the documents.

    python docs/make_readme.py

The README quotes the predicted scores, speeds, sizes and checks. They change whenever the
study or the notebook is rebuilt, so they are filled in here from the files make_docs.py
reads, not typed by hand.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_docs as md      # noqa: E402

V, P, D, LN, DRIVE, LOAD, WHATIF, FE, CLAMP, RIG, HW, MAT = md.V, md.P, md.D, md.LN, md.DRIVE, md.LOAD, md.WHATIF, md.FE, md.CLAMP, md.RIG, md.HW, md.MAT
SD, STUDY = md.SD, md.STUDY
F = md.facts()
fmt = md.ch.fmt


def what(name):
    return next(w for n, w in WHATIF.items() if name in n)


rated, two_one, two_each, three_one = what("rating"), what("two tanks on one hose"), what("a hose each"), what("three tanks")
reg125, reg90 = what("125 psig"), what("90 psig")
fe = FE["cases"]["belt off"]
windage = sorted(md.DOC["free_run_by_windage"], key=lambda r: r["vent_coef"])
k = dict(
    psig=RIG["charge_psig"], rating=RIG["tank_rating_psig"], d1=md.PULLEYS[0], d2=md.PULLEYS[1], ratio=DRIVE["ratio"],
    avg=P["average_W"], peak=P["peak_W"], a5=F["a5"], a50=F["a50"], a95=F["a95"], p5=F["p5"], p50=F["p50"], p95=F["p95"], tpk=P["peak_at_s"],
    kj=P["energy_load_J"] / 1000, ftlbf=fmt(round(P["energy_load_J"] / 1.35582, -2)), hp=P["peak_power_hp"], shaftw=fmt(round(P["peak_power_W"], -1)),
    tq=P["brake_torque_in_lbf"], rpm=fmt(round(P["speed_rpm"], -2)), rpm_end=fmt(round(P["speed_end_rpm"], -2)),
    grpm=fmt(round(P["generator_rpm_peak"], -1)), volts=P["volts_peak"], amps=P["amps_peak"], ohm=fmt(round(LOAD["ohm"], 2)), wiring=LOAD["wiring"],
    nres=LOAD["resistors"], hot=LOAD["worst_resistor_W"], p_end=P["tank_end_psig"], air=100 * P["air_used_fraction"], scfm=P["flow_scfm"],
    recovery=100 * P["pressure_recovery"], lost=100 * (1 - P["pressure_recovery"]),
    housing=2 * md.Ro, rotor=2 * md.tip, buckets=V["Bucket Count"], centre=V["Centre Distance"], belt=fmt(DRIVE["belt_inside_in"]), bw=md.frac(DRIVE["width_in"]), fitted=DRIVE["fitted_tension_lbf"], mu=DRIVE["friction"], slip=DRIVE["slip_pull_lbf"],
    bpull=DRIVE["belt_pull_lbf"], deflect=md.DEFLECT_LBF, crown=V["Pulley Crown Height"],
    in3=MAT["total_in3"], kg=MAT["total_g"] / 1000, bx=md.body_print[0] * 25.4, bz=md.body_print[1] * 25.4, by=md.body_print[2] * 25.4,
    free=fmt(round(P["free_run_rpm"], -2)), fsr=100 * P["free_run_stress_ratio"], burst=F["burst_all"], over=F["over_limit"],
    vent=F["vent"], vent_strength=F["vent_at_strength"], ke=fmt(round(P["rotor_energy_free_run_ft_lbf"], -1)),
    ogen=fmt(round(P["open_load_generator_rpm"], -1)), ovolt=P["open_load_volts"],
    free_avg=md.FREE["average_W"], free_peak=md.FREE["peak_W"], cost=100 * (1 - P["average_W"] / md.FREE["average_W"]),
    r_avg=rated["average_W"], r_peak=rated["peak_W"], r_over=100 * (rated["g_runaway"] - 1), r_amps=rated["amps_peak"],
    t2a=two_one["average_W"], t2p=two_one["peak_W"], t2ea=two_each["average_W"], t2ep=two_each["peak_W"], t2e_over=100 * (two_each["g_runaway"] - 1),
    t3a=three_one["average_W"], t3p=three_one["peak_W"], g125a=reg125["average_W"], g125p=reg125["peak_W"], g90a=reg90["average_W"], g90p=reg90["peak_W"],
    fr20=fmt(round(F["fr20"], -2)), fr20low=fmt(round(F["fr20_low"], -2)), safelow=F["safe_low"], burstlow=F["burst_low"],
    up=F["uplift"], pull=DRIVE["shaft_load_lbf"], first=F["first"],
    shoulder=md.frac(V["Shoulder Length"]), bar=md.frac(V["Nozzle Bar Size"]), throat=V["Throat Diameter"], drill=md.THROAT_DRILL, exit=V["Exit Diameter"],
    bolt=md.frac(V["Bolt Length"]), cap=CLAMP["friction_capacity_in_lbf"], face=100 * CLAMP["face_stress_over_strength"],
    across=md.ACROSS_FLAT, flatlen=md.FLAT_LEN, flatdepth=V["Shaft Flat Depth"], land_yield=SD["rotor"]["starts_to_yield_in_lbf"], land_shear=SD["rotor"]["shears_off_in_lbf"],
    stall=SD["stall_torque_in_lbf"], slip_tq=SD["belt_slip_torque_in_lbf"], land_share=100 * FE["land"]["hoop_psi"] / FE["land"]["bore_peak_psi"],
    skid=md.frac(V["Skid Thickness"]), leg=md.frac(V["Skid Web Thickness"]), leg_gap=V["Nozzle Shoulder X"] - V["Nozzle Boss Wall"] - V["Skid Offset"] - V["Skid Web Far Side"],
    pad=V["Clamp Pad Length"], spokes=V["Stiffening Rib Count"], land=V["Splitter Thickness"],
    gen_body=V["Generator Body Diameter"], gen_fan=V["Generator Fan Cover Diameter"], gen_len=V["Generator Frame Length"], gen_feet=V["Generator Foot Spacing"],
    gen_slot=V["Generator Foot Slot Width"], gen_gap=md.GEN_GAP,
    s_dia=2 * STUDY["tip_radius"] if STUDY else 0.0, s_belt=fmt(STUDY["belt_inside_in"]) if STUDY else "", s_avg=STUDY["average_W"] if STUDY else 0.0,
    s_peak=STUDY["peak_W"] if STUDY else 0.0,
    tuned=LN["exo_resonance_hz"] / 1000, f0=P["bucket_pass_hz"] / 1000, f1=P["bucket_pass_end_hz"] / 1000, db=LN["attenuation_db_at_target_loud"],
    bpcost=100 * LN["back_pressure_cost"], holes=F["holes"], checks=F["checks"], pairs=F["pairs"], press=F["press"],
    tips=abs(fe["tip_shift_in"]), side=FE["side_clearance"], fe_stress=100 * fe["stress_over_strength"], web=V["Web Thickness"], rw=V["Rotor Width"],
    standoff=P["standoff_exit_diameters"], brush=RIG["brush_drop_V"], n=RIG["blowdown_exponent"], samples=F["samples"],
    lowvent=windage[0]["vent_coef"], lowvent_rpm=fmt(round(windage[0]["free_run_rpm"], -2)), lowvent_stress=100 * windage[0]["stress_ratio"],
    access=V["Liner Access Hole Diameter"], sections=len(md.NB.get("sections", [])) or 11,
)

TEXT = """# Hackallax air motor

A single-jet Pelton air turbine for the Hackallax 30 second timed run, sized for the
organisers' rig as they published it on 1 December 2026: one 20 gallon tank charged full
and left to blow down, 1/4 in tubing, and a DC motor used as a generator into a resistor.
The score is the electrical power in the resistor, as a 30 second average and as the best
one second.

A round housing on two skids with the exhaust liner bolted to its back, and a
flat belt to the organisers' 1 hp Baldor generator (%(ratio).2f to 1): six printed parts, one
machined nozzle, standard inch hardware (with one flat cut on the shaft screw) and one
belt. Inch-pound-second units throughout.

**Nothing here has been built or tested.** Every performance number is a model
prediction. What the organisers' sheet leaves open (below) is a stated assumption in
`model/params.py`.

| | |
| --- | --- |
| Score: 30 s average in the load | %(avg).0f W predicted in the nominal case; %(a5).0f to %(a95).0f W over the uncertainty sample (5%% to 95%%), median %(a50).0f W |
| Score: best one second | %(peak).0f W predicted, %(tpk).1f s into the run; %(p5).0f to %(p95).0f W over the sample (5%% to 95%%), median %(p50).0f W |
| Energy in the load in 30 s | %(kj).1f kJ (%(ftlbf)s ft lbf) |
| At the shaft | %(hp).2f hp (%(shaftw)s W) peak, %(tq).1f in lbf |
| Wheel speed | %(rpm)s rpm at the peak, %(rpm_end)s rpm at 30 s as the tank empties |
| Generator | Baldor CDP3450 at %(grpm)s rpm, %(volts).0f V and %(amps).1f A into %(ohm)s ohm: inside its 2,500 rpm and 9.7 A ratings |
| Load | %(ohm)s ohm from %(nres)d of the organisers' resistors: %(wiring)s |
| Air | one tank from %(psig).0f to %(p_end).0f psig: %(air).0f%% of its air; %(scfm).0f SCFM at the start |
| Inlet | 1/4 in push-to-connect tube fitting in the nozzle's 1/4-18 NPT thread |
| Size | housing %(housing).2f in diameter, rotor %(rotor).2f in diameter with %(buckets)d buckets; %(centre).2f in from the wheel's shaft to the generator's |
| Printed plastic | %(in3).1f in3, %(kg).2f kg of PETG if printed solid |
| Largest print | housing body, %(bx).0f x %(bz).0f mm on the bed, %(by).0f mm tall |

## Read this first

- **The nominal case is the top of the range.** The sheet does not say how long the
  hose is, how many quick-disconnects are in it, or whether the hose is fed at tank
  pressure. The model's nominal answers (25 ft, two couplers, full tank pressure, middling
  losses) give %(avg).0f W; across the plausible range of those and of the loss coefficients
  the median is %(a50).0f W. About %(lost).0f%% of the tank's pressure is lost before the nozzle
  in the nominal case.
- **A regulator changes everything.** If the hose is fed through the compressor's
  regulator at 125 psig the same motor makes about %(g125a).0f W, and at 90 psig about
  %(g90a).0f W. The compressor's manual shows only a regulated outlet. Ask.
- **"Full pressure" is taken as 200 psig**, the compressor's cut-out. The sheet's only
  pressure figure is the tank's rating, %(rating).0f psi. At %(rating).0f psig the same motor would make
  %(r_avg).0f and %(r_peak).0f W, and it would be %(r_over).0f%% past its lost-belt limit.
- **A lost belt is a burst case.** The rotor is sized so that, with the belt off and a
  full tank, it reaches about %(free)s rpm at %(fsr).0f%% of the print's strength. That holds
  at the assumed windage coefficient (%(vent).3f) only. The wheel runs in a close casing,
  which is the low-windage case: at %(vent_strength).2f it is at its strength, at %(lowvent).2f it
  would reach %(lowvent_rpm)s rpm and %(lowvent_stress).0f%% of it. In %(burst).0f%% of the uncertainty sample it
  passes the strength, and the printed housing would not hold the %(ke)s ft lbf it then
  carries. Run it behind a guard (3/4 in plywood or 1/4 in polycarbonate), out of the plane
  of the wheel, with a cover over the belt and a hand on the air valve.
- **An open load overspeeds the generator.** With the belt on and the resistor
  disconnected the generator is driven to about %(ogen)s rpm and %(ovolt).0f V. Fix the load
  leads with ring terminals, and see volts on the oscilloscope before opening the valve
  fully.
- **The lost-belt limit costs about %(cost).0f%%.** Without it the optimum is a small, fast
  wheel making %(free_avg).0f W average and %(free_peak).0f W best second that cannot lose its load at
  all. Keeping the limit was a judgment call; it is one constraint in `model/turbine.py`
  (`g_runaway`). A rotor in a stronger filament would move it.
- **Hold the motor down.** The belt pulls %(pull).0f lbf at shaft height, running or not,
  and tries to tip the motor toward the generator: the screw of the far skid holds
  %(up).0f lbf. The skids are %(skid)s in thick, with slots for 1/4 in hex head screws (bolts
  through the bench are better than wood screws) and a flat pad %(pad).0f in long at the front
  end of each for a C-clamp where the bench cannot be drilled.
- **A flat belt drives by friction.** It has to be fitted at about %(fitted).0f lbf a side
  (%(deflect).1f lbf at the middle of one side moves it 1/8 in) to carry the %(bpull).0f lbf of pull
  with a friction of %(mu).1f on printed PETG, which is assumed. It slips above %(slip).0f lbf,
  and a belt that slips is a lost load. It must be a cord or fabric cored belt: a plain
  stretch belt of urethane cannot be fitted that tight at this size. Keep oil off it.
- **The torque does not rely on friction on the shaft.** One flat is cut on the shoulder of
  the shaft screw (%(across).3f in across, %(flatlen).2f in long; `docs/shaft_flat_drawing.pdf`). The rotor
  and the drive pulley each have a matching flat printed in their bore, so neither can turn
  on the shaft: the rotor's starts to yield at %(land_yield).0f in lbf and would shear at %(land_shear).0f, against
  %(tq).1f running, %(stall).1f at a standstill and %(slip_tq).1f where the belt slips. The hex nut still clamps
  the stack at 20 in lbf, which would carry %(cap).0f in lbf by friction on its own, but only to
  hold it together: the printed faces are at %(face).0f%% of the print's strength and creep, so
  tighten twice and check the paint line after every run. Do not ream or drill the two
  bores. The flat is the one change to a bought part. On the generator the key carries the
  torque and two set screws hold the pulley. The belt itself drives by friction, by choice.
- **The coupling to the generator may change.** The organisers' sheet now says "To be
  updated: a common shaft coupling geometry that Parallax will provide", in place of the
  line that asked builders to prepare their own. The generator pulley here goes straight
  on the generator's keyed shaft, as the sheet of 1 December asked. Its hub is the part
  that will have to change when the coupling is published.
- **First run:** no belt, %(first).0f psig, behind the guard, with a tachometer, to measure the
  windage the model had to assume: about %(fr20)s rpm is as assumed, near %(fr20low)s rpm it is
  low, and then a belt lost above %(burstlow).0f psig would burst the rotor.
- **nTop units.** The notebook is authored in inches, but nTop shows values in the
  session's own unit setting. Set nTop to inches to see them as written; the scripts
  work either way.

## Questions for the organisers

1. Is the hose fed at tank pressure, or through the compressor's regulator? At what setting?
2. Is "full pressure" 200 psig (the compressor's cut-out) or the tank's %(rating).0f psi?
3. One tank, two or three, and on one hose or a hose each? (Two on one hose give about
   %(t2a).0f W average, three about %(t3a).0f W. Two with a hose each give about %(t2ea).0f W, and
   then the motor is %(t2e_over).0f%% past its lost-belt limit: it would have to be re-sized.)
4. How long is the shop hose, and how many quick-disconnects are in it?
5. Who brings the 1/4 in tube and the fitting into the manifold? What bore and length is
   the tube, and may one engine use two manifold outlets? (A 1/8 in bore tube would choke
   this motor.)
6. Is a belt drive accepted where the sheet says "gearbox"?
7. Does the 30 s clock start with the wheel at rest?
8. What is the generator's top safe speed, and is there a current limit beyond the nameplate?
9. What does the generator stand on, and how may the motor be fixed beside it? (The
   motor's skids take 1/4 in screws or C-clamps; the generator's base has six %(gen_slot).2f in
   slots, %(gen_feet).2f in apart.)
10. Is there a valve at the manifold, and a regulator for a first run at %(first).0f psig?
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
- **Compressed air may not be used without authorization.** Arrange the %(first).0f psig first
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

- **Shaft:** a 3/8 x %(shoulder)s in shoulder screw with one flat on its shoulder. A standard
  5/16-18 hex nut clamps bearing, rotor, bearing and the drive pulley against the screw
  head over a flat washer and a split lock washer. The torque goes from the rotor into the
  flat and from the flat into the pulley; the nut only holds the stack together.
- **Rotor:** %(buckets)d buckets, %(rotor).2f in across, printed solid on its flat face. Its web is
  %(web).2f in thick under a %(rw).2f in wide rim: a thinner web, lying on one face, lets the
  rim roll over as the wheel spins (`model/rotor_fe.py`). The two cups of each bucket
  are %(land).2f in apart where they come closest, so the ridge between them prints as solid
  layers instead of a knife edge. The land that sits on the shaft's flat is in the front of
  the hub only, where the spin stress at the bore is %(land_share).0f%% of its peak.
- **Drive:** a flat belt, %(bw)s in wide and %(belt)s in round on the inside, from a %(d1).2f in
  pulley on the shaft to a %(d2).2f in crowned pulley keyed to the generator and held by two
  set screws a quarter turn apart (one on the key, one on the shaft). The crown,
  %(crown).3f in, keeps the belt in the middle, and both pulleys have a flange each side of it,
  so it cannot run off either: %(ratio).2f to 1, so the
  wheel can turn near its best speed while the generator stays under 2,500 rpm, also
  when the load comes open. The front faces of the two pulleys are level, so a
  straightedge lines them up.
- **Load:** %(ohm)s ohm from the organisers' bank (%(wiring)s). The hottest resistor
  carries %(hot).0f W of its 1,000 W.
- **Housing:** a round body and a flat cover. A ring surrounds the rotor; the end walls
  are 0.08 in. The body's back wall sits close to the rim and the buckets and steps away
  over the web; ribs from each bearing boss stiffen both walls. On the cover they are laid
  out like a segmented skylight dome: the boss as the hub, %(spokes)d spokes, a middle ring
  and an outer ring that stops short of the bolts, all trimmed to a shallow dome.
- **Nozzle:** machined from %(bar)s in square bar: 1/4-18 NPT inlet, %(drill)s (%(throat).4f in)
  throat, %(exit).3f in exit. The chamber is made as wide as the bar, so the cover holds
  the bar down on its seat; four crush ribs centre it and one bolt through a notch keys it.
- **Exhaust liner:** a round Schwarz P acoustic liner on the back. The exhaust leaves
  through a window low in the back wall, runs up the gap between that wall and the
  liner and out at the top. The facesheet holes are built from the same cell
  coordinates as the lattice, so every hole opens into a channel. The corner-hole
  network is tuned to %(tuned).2f kHz, the bucket tone in the middle of the run (the tone
  falls from %(f0).1f to %(f1).1f kHz as the tank empties). Its back pressure costs %(bpcost).1f%% of
  the power. A %(access).2f in hole on the shaft's axis lets a hex key reach the shaft screw.
- **Stand:** two skids %(skid)s in thick printed with the body, each on a leg %(leg)s in thick
  (it was 0.16 in). The legs were thickened away from the hold-down slots, toward the air
  inlet, so the slots, their washers and the footprint are where they were; the leg under
  the nozzle stops %(leg_gap).2f in short of the block round the nozzle bar. Each leg runs on in
  front of the cover as a gusset beside its slot, with a flat pad for a C-clamp beyond, and
  a foot under the liner stops the motor tipping back.
- **Generator:** the organisers' Baldor CDP3450, modelled to Baldor's drawing 34LY5990:
  %(gen_body).2f in body, %(gen_fan).2f in fan cover, %(gen_len).2f in long behind its mounting face, 5/8 in
  shaft 2.06 in long with a 3/16 in key, and six %(gen_slot).2f in slots in its base, %(gen_feet).2f in
  apart across the shaft. The housing clears it by %(gen_gap).2f in.
- **Fasteners:** four identical 1/4-20 x %(bolt)s bolts with lock nuts clamp cover, body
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
expected at `C:\\Program Files\\dakota-6.23.0-public-windows.Windows.x64-gui_cli`.

When the organisers answer the questions above, change `RIG` in `model/params.py` and
run the script again before the nozzle is machined and the parts are printed: the throat,
the rotor, the belt ratio and the load resistance all come from the optimisation.

The wheel, the nozzle and the belt are held at the sizes of the study of 2 December
(`HELD_DESIGN` in `model/params.py`). The study is still run on the current model, and
its own optimum is recorded beside the design: a %(s_dia).2f in wheel on a %(s_belt)s in belt
scoring %(s_avg).0f and %(s_peak).0f W, which is not worth new sizes for bought and machined parts
this close to the build. Set `HELD_DESIGN = None` to take the study's point instead.

## What is checked and what is not

- Checked in the model: every block in the notebook builds; the %(checks)d design checks in
  section 09 pass; all %(pairs)d pairs of parts were intersected in nTop and only the %(press)d press
  fits overlap; the rotor's whole envelope clears the casing; a socket reaches every bolt
  head and nut, the shaft's hex nut and both of the pulley's set screws, a wrench reaches
  both hold-down screws, a C-clamp fits on the pad of each skid and the hex key reaches the
  shaft screw through the liner; neither the rotor nor the drive pulley touches the shaft
  screw except where its flat meets theirs; no rib of the cover is under a bolt's washer; all %(holes)d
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
  off the bucket tips move %(tips).3f in along the shaft, with %(side).3f in beside them, and the
  peak stress is %(fe_stress).0f%% of the print's strength at the assumed windage.
- Not checked: nothing is printed, machined or run. No CFD was run. The loss
  coefficients are textbook estimates; the bucket windage coefficient in particular
  decides the free-run speed and is known only to a factor of about three either way. The
  jet travels %(standoff).0f exit diameters to the buckets, and what a Mach 1.9 jet keeps over
  that distance is an estimate. The tank's blow-down exponent (%(n).2f), the brush drop (%(brush).0f V)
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
"""

with open(os.path.join(HERE, "..", "README.md"), "w", encoding="utf-8", newline="\n") as f:
    f.write(TEXT % k)
print("README.md written")
