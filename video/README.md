# The video

`hackallax_air_motor.mp4`: 66 seconds, 1920 x 1080, 30 frames a second. It shows the six
printed parts printing, the nozzle being machined, the motor going together in the seven
steps of `docs/assembly_instructions`, the exhaust liner cut open with what the sizing
model expects of it, and the motor driving the organisers' generator through its belt
with the predicted power, speed, torque and energy of the final design on screen.

| Seconds | Section | What it shows |
| --- | --- | --- |
| 0 to 3 | Title | The assembled motor, its belt and the generator. |
| 3 to 14 | 01 Printed | The six FDM parts printing, with a close view of the liner's lattice. |
| 14 to 23 | 02 Machined | The nozzle in three setups on a 3-axis mill. |
| 23 to 43 | 03 Assembled | The seven steps of the assembly instructions, in order, ending with the generator's pulley going on with the belt round it. |
| 43 to 52 | 04 Quieted | The motor cut open to show the exhaust's way out, then the liner alone: its holes, cells and predicted acoustics. |
| 52 to 66 | 05 Running | The predicted 30 second run on one tank: power in the load, wheel and generator speed, shaft torque, energy, and the two scores (best second, 30 s average). |

Rendered in NVIDIA Omniverse (Kit 110.4.1, RTX path tracer) from meshes of the nTop model.

## What is real and what is drawn

- **The parts are the model.** Every part on screen is a mesh of the body in
  `ntop/Hackallax_Air_Motor.ntop`, in the nTop palette colours the documents use.
- **The numbers are predictions.** Power, speed, torque and energy are the 30 second run
  the sizing model predicts for the final design on the organisers' rig as published on
  1 December 2026 (`ntop/build/design.json`): one 20 gallon tank blowing down from
  200 psig, the 1 hp Baldor generator and a 7.67 ohm load. The run is shown in 12 seconds
  and labelled as predicted. Nothing has been measured. The power shown is the scored one,
  the electrical power in the load resistor; the torque is at the motor's shaft. It is the
  model's nominal case: the read-out says so and gives the range of the uncertainty sample.
- **The rotor is drawn slowed down.** At its fastest it turns 197 times a second, which a
  30 frame video cannot show. It is drawn at up to 0.59 turns a second, in proportion to the
  predicted speed, with motion blur: a third of the spacing of its 17 buckets a frame. A
  wheel of like buckets looks the same after one spacing, so one that moves more than half
  a spacing between two frames is seen turning backwards, as wagon wheels are on film. Up
  to 2 December it was drawn at 5 turns a second, 2.8 spacings a frame, and seemed to creep
  backwards. The read-out says it is slowed. The generator's pulley turns the same way,
  5.94 times slower, as an open belt makes it. The belt is flat: it looks the same as it runs.
- **The generator is a stand-in.** The organisers' Baldor CDP3450 is drawn as the reference
  body the notebook carries, to Baldor's drawing 34LY5990: its body and fan cover at their
  two diameters and full length, the mounting face with its pilot and four tapped ears,
  the base plate with its six slots, the lead box, and the shaft with its key at their
  real sizes and height. The feet and the lead box are plain blocks. It is not a model of
  the real machine.
- **The air is drawn as beads** so the jet and the exhaust path can be seen.
- **The cutaway is the same meshes, cut.** For the liner section the housing body, the cover
  and the liner are cut by a plane and the cross-section is filled. The plane is one liner
  cell off the shaft axis: it passes through a row of facesheet holes and misses the
  housing's ribs, which a cut on the axis would draw as thick walls. The wheel and the
  shaft's parts are left whole; the nozzle and the two bolts in front of the cut are taken away.
- **The acoustic numbers are estimates** from `model/liner.py`, labelled as predicted: the
  tone the buckets make in the middle of the run (17 buckets passing the jet 170 times a
  second; it falls from 3.3 to 2.2 kHz as the tank empties), the frequency the liner's
  corner-hole channels resonate at, and Sabine's lined-duct estimate of the attenuation
  along the gap at 150 dB. "About 10 dB" is the report's reading of that
  estimate, which is far outside its tested range. Nothing acoustic has been measured.
- **The beads in the liner's holes are drawn.** Each stands for the air in one hole, which
  moves in and out when the tone passes. They move 2.2 times a second, about 1,300 times
  slower than the 2.9 kHz tone, in a wave with the tone's own wavelength in the cold
  exhaust (4.4 in) travelling up the liner. How far they move is not to scale.
- **Stand-ins:** the print heads and beds, the vise and the cutters are plain blocks,
  cones and cylinders. The cover is shown see-through in the run so the rotor can be seen; it stands 0.3 mm off
  the housing body there (see Settings worth knowing).
- **Not shown:** tapping the inlet thread, cutting the flat on the shaft screw (step 1's
  caption names it), the generator's key, and the hold-down screws, clamps and guards of
  step 7, as that step's caption says.

## How it is made

| Step | Script | What it does |
| --- | --- | --- |
| meshes | `export_meshes.py` (in nTop) | Meshes each part and exports an STL to `video/meshes`. |
| scene | `build_scene.py`, `geometry.py`, `timeline.py` | Builds the USD scene: geometry, materials, lights, camera and all the animation. |
| scene | `check_motion.py` | Reads the animation back from the scene and checks, shot by shot, which way every part turns. A failed check stops the build. |
| frames | `render_frames.py`, `render.kit`, `kit.sh` | Renders every frame with Omniverse Kit, headless. |
| video | `overlay.py` | Averages sub-frames into motion blur, draws the captions, labels and read-outs, encodes the MP4. |
| check | `compare_frames.py` | Compares freshly rendered frames with the ones the video was made from, to show a change left a shot alone. |

```
bash video/make_video.sh            # all four, about two hours
bash video/make_video.sh scene      # one stage
```

`timeline.py` holds the edit (shots, timing, the order and wording of the assembly steps).
`scene/hackallax_air_motor_video.usda` is the scene as text: open it in any USD viewer.

## Which way everything turns

`check_motion.py` reads the animation back from the scene file that Omniverse renders and
checks every shot. It runs with the scene stage; its table is `scene/motion_check.json`.

- **The wheel turns the way the jet pushes it.** The jet's beads travel from the nozzle
  along -X and meet the wheel 7.66 cm under its centre (the pitch radius). The rim there
  moves the same way, in the cutaway and in the run. Seen from the front, with the air
  inlet on the left, the wheel turns anticlockwise.
- **One shaft, one angle.** The shaft screw, the drive pulley, the two washers and the hex
  nut turn with the wheel by the same angle every frame (7.06 degrees at the most).
- **The generator's side follows the belt.** Its pulley, its shaft with the key and the two
  set screws turn the same way as the wheel, as an open belt makes them, and 5.94 times
  slower (1.19 degrees a frame at the most): the belt's speed is the same on both pulleys.
  The belt itself is a plain band, drawn still; nothing on a flat belt shows which way it runs.
- **Nothing is fast enough to be seen going backwards.** No part with like features round
  it moves more than 0.4 of their spacing in a frame: the wheel 0.33 of the spacing of its
  17 buckets, a nut going on 0.33 of the 60 degrees between its flats.
- **Nuts go on right-handed**, clockwise seen from behind them: the shaft's nut from the
  front and the four housing nuts from the back. Up to 2 December the four housing nuts
  turned the wrong way, and all five spun too fast for their turning to be read.
- **The end mill goes round the nozzle's nose clockwise** seen from above, which with a
  right-hand cutter is climb milling. It went the other way before.
- **The exhaust's beads travel up and out**, in the cutaway and in the run.

Nothing turns in the title, the printing, the machining (the cutters are plain cylinders)
or the shot of the liner alone.

## Meshing

Every mesh is made by one nTop block, **Mesh from Implicit by AT** (adaptive tessellation,
default overload) with **Sharpen on and Remesh off**. No other meshing block is used. The
meshes are built in a scratch section of the open notebook and the notebook is not saved,
so the deliverable notebook still holds no mesh.

| File | Body | Tolerance, mm | Triangles |
| --- | --- | --- | --- |
| `bolt_nut` | Bolt Nut | 0.15 | 137,976 |
| `bolt_washers` | Bolt Washers | 0.15 | 107,812 |
| `bolt` | Bolt | 0.15 | 261,110 |
| `shaft_washer` | Shaft Washer | 0.15 | 56,926 |
| `shaft_lock_washer` | Shaft Lock Washer | 0.15 | 71,066 |
| `shaft_nut` | Shaft Nut | 0.15 | 142,336 |
| `shaft_screw` | Shaft Screw | 0.15 | 283,648 |
| `bearing_a` | Bearing A | 0.20 | 452,602 |
| `set_screw` | Set Screw | 0.15 | 253,164 |
| `set_screw_nut` | Set Screw Nut | 0.15 | 140,348 |
| `second_set_screw` | Second Set Screw | 0.15 | 236,628 |
| `second_set_screw_nut` | Second Set Screw Nut | 0.15 | 125,214 |
| `air_fitting` | Air Fitting | 0.15 | 164,468 |
| `air_tube` | Air Tube | 0.15 | 72,232 |
| `generator_shaft` | Generator Shaft | 0.20 | 72,446 |
| `generator_frame` | Generator Frame | 0.50 | 831,070 |
| `belt` | Belt | 0.30 | 628,750 |
| `drive_pulley` | Drive Pulley | 0.15 | 767,012 |
| `generator_pulley` | Generator Pulley | 0.30 | 1,722,913 |
| `nozzle` | Nozzle | 0.15 | 821,198 |
| `nozzle_waste` | bar stock less the nozzle | 0.20 | 1,237,683 |
| `rotor` | Rotor | 0.30 | 865,898 |
| `housing_cover` | Housing Cover | 0.30 | 1,852,494 |
| `housing_body` | Housing Body | 0.30 | 1,929,418 |
| `liner_shell` | liner without its core | 0.30 | 3,347,574 |
| `liner_core` | liner core, with the access hole | 0.40 | 8,308,894 |

24.9 million triangles in all, meshed in about eight minutes.

- **Tolerance does not buy a lighter mesh.** With Sharpen on, the count barely falls with a
  coarser tolerance and for the liner it rises (shell: 3.1 M triangles at 0.4 mm, 5.8 M at
  0.8 mm, 7.7 M at 1.5 mm). So each tolerance is simply fine enough to resolve the part.
- **The liner is meshed as two bodies**, its shell and its lattice core, which together are
  exactly the Exhaust Liner body. As one body it passed 46 GB of memory without finishing.
- **Bearing B, three bolts, nuts and washers are copies** of one mesh, as they are copies of
  one body in the notebook.
- **The stock the nozzle is cut from** is the nozzle plus a mesh of what the mill removes
  (a 1 in bar less the nozzle), so the machining scene needs no geometry from elsewhere.
  The stock ends on the plane of the nozzle's nose, and the mesher can leave a skin of no
  thickness over the nose's end face; `build_scene.py` drops it.
- **The belt is one mesh.** It is a flat band, so it looks the same wherever it is on its
  path and nothing has to move for it to look right.
- **Layers are not a second mesh.** To show a part printing, its triangles are cut by
  parallel planes into layers, and the cross-section on each plane is filled so a
  half-printed part looks solid (`geometry.py`). The same is done to the stock for the mill,
  and once more, with a single plane, to the housing for the cutaway. The liner's layers
  are stored in two halves, either side of that plane, so its cutaway is its own triangles
  with the front half hidden.

## Omniverse on this machine

Set up on 30 November 2026, at the owner's go-ahead (including NVIDIA's Omniverse licence):

```
py install 3.12
py -3.12 -m venv .venv-ov
.venv-ov/Scripts/python -m pip install "omniverse-kit==110.4.1.*" --extra-index-url https://pypi.nvidia.com
py -3.14 -m venv --system-site-packages .venv-usd        # numpy, shapely and Pillow come from the system Python
.venv-usd/Scripts/python -m pip install usd-core
```

Kit downloads its RTX and USD extensions (2.6 GB) the first time `render.kit` runs. On
this machine it then failed to load them through the directory junctions its downloader
makes ("Failed to parse a config"). The fix, already applied, is a plain copy:

```
cp -rL "$LOCALAPPDATA/ov/data/kit/render/1.0/exts/3/." .venv-ov/kit-exts/
```

`kit.sh` runs Kit from that copy with the online registry off. Both environments are kept
out of git, as are the meshes (1.3 GB of STL) and the rendered frames, which
`make_video.sh` rebuilds.

The scene's geometry in `scene/geo` (799 MB) is in git, with no file over 50 MB: a part of
more than two million triangles is written in pieces, so the liner is twelve files
(`exhaust_liner_part0.usdc` to `_part11`) that `exhaust_liner.usdc` stacks.

## Settings worth knowing

- Path tracing, 40 samples a pixel with the OptiX denoiser, linear tone map; the two light
  intensities in `build_scene.py` were measured so a lit surface shows its palette colour.
- Wherever the wheel turns (the cutaway and the run) a frame is rendered as 4 sub-frames
  (20 samples each) and averaged in linear light. At the speed the wheel is now drawn the
  sub-frames are 1.8 degrees apart, so they blur into one another.
- **The see-through cover of the run stands 0.3 mm off the housing body** (`GHOST_GAP` in
  `build_scene.py`). Seated exactly, its back face and the body's front face are at one
  depth, and which of the two the path tracer met first changed whenever the turning parts
  changed how the scene was sorted for ray tracing: the body's rim jumped between lit and
  dark, about twice a turn of the generator pulley, through the whole run shot. That was the
  pulsing in the last seconds of the video up to 2 December. Measured on 26 frames of the
  run, the mean brightness of the motor's part of the picture stepped by 1.5 of 255 before
  and holds within 0.2 with the gap. Two see-through or coincident faces at one depth are
  the thing to look for if a rendered shot flickers.
- A frame takes about 2 s on the RTX PRO 5000 laptop card. Kit is given three updates to
  settle on each new time before the capture (with one, the capture still shows the frame
  before) and it traces the picture afresh on each, so the cost is samples times updates.
- Clouds of beads (`UsdGeomPoints`) need care. The renderer goes on drawing only what falls
  inside the box a cloud had when it first appeared, so beads must never wait at one point
  and each cloud is given its `extent` for the whole video. The first cut of this video
  parked the jet's beads inside the nozzle until the air came on, and the jet was never
  drawn; `compare_frames.py` is what found it. A cloud that has just become visible also
  takes a few updates to show, so the frame right at a cut can be without it.
- Render one pass at a time: two Kit processes sharing the card took 1.7 times as long as
  the same work done one after the other.
- One key light on the camera's side and a white dome; a second key comes up only while the
  camera is behind the motor for the liner step, and the liner section has one more for each
  of its two views, turned to the cut faces.
- In the liner section the labels on the picture follow the parts: `build_scene.py` stores
  the camera of each frame in `scene/scene_info.json` and `overlay.py` works out where each
  named point falls in the picture.
