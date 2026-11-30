# The video

`hackallax_air_motor.mp4`: 57 seconds, 1920 x 1080, 30 frames a second. It shows the four
printed parts printing, the nozzle being machined, the motor going together in the six
steps of `docs/assembly_instructions`, and the motor running on its air jet with the
predicted performance of the final design on screen.

Rendered in NVIDIA Omniverse (Kit 110.4.1, RTX path tracer) from meshes of the nTop model.

## What is real and what is drawn

- **The parts are the model.** Every part on screen is a mesh of the body in
  `ntop/Hackallax_Air_Motor.ntop`, in the nTop palette colours the documents use.
- **The numbers are predictions.** Power, speed, torque and energy are the 30 second run
  the sizing model predicts for the final design (`ntop/build/design.json`), shown in
  12 seconds and labelled as predicted. Nothing has been measured.
- **The rotor is drawn slowed down.** At its running speed it turns 252 times a second,
  which a 30 frame video cannot show; it is drawn at up to 5 turns a second, in proportion
  to the predicted speed, with motion blur. The read-out says so.
- **The air is drawn as beads** so the jet and the exhaust path can be seen.
- **Stand-ins:** the print heads and beds, the vise and the cutters are plain blocks,
  cones and cylinders. The cover is shown see-through in the run so the rotor can be seen.
- **Not shown:** tapping the inlet thread, reaming the rotor bore, the air fitting, and the
  hold-downs, guard and brake of step 6. The captions say what is left out.

## How it is made

| Step | Script | What it does |
| --- | --- | --- |
| meshes | `export_meshes.py` (in nTop) | Meshes each part and exports an STL to `video/meshes`. |
| scene | `build_scene.py`, `geometry.py`, `timeline.py` | Builds the USD scene: geometry, materials, lights, camera and all the animation. |
| frames | `render_frames.py`, `render.kit`, `kit.sh` | Renders every frame with Omniverse Kit, headless. |
| video | `overlay.py` | Averages the run's sub-frames into motion blur, draws the captions and the read-out, encodes the MP4. |

```
bash video/make_video.sh            # all four, about an hour and a half
bash video/make_video.sh scene      # one stage
```

`timeline.py` holds the edit (shots, timing, the order and wording of the assembly steps).
`scene/hackallax_air_motor_video.usda` is the scene as text: open it in any USD viewer.

## Meshing

Every mesh is made by one nTop block, **Mesh from Implicit by AT** (adaptive tessellation,
default overload) with **Sharpen on and Remesh off**. No other meshing block is used. The
meshes are built in a scratch section of the open notebook and the notebook is not saved,
so the deliverable notebook still holds no mesh.

| File | Body | Tolerance, mm | Triangles |
| --- | --- | --- | --- |
| `bolt_nut` | Bolt Nut | 0.15 | 139,586 |
| `bolt_washers` | Bolt Washers | 0.15 | 112,104 |
| `bolt` | Bolt | 0.15 | 260,766 |
| `shaft_washer` | Shaft Washer | 0.15 | 52,730 |
| `shaft_lock_washer` | Shaft Lock Washer | 0.15 | 71,724 |
| `coupling_nut` | Coupling Nut | 0.15 | 340,680 |
| `shaft_screw` | Shaft Screw | 0.15 | 252,818 |
| `bearing_a` | Bearing A | 0.20 | 452,946 |
| `nozzle` | Nozzle | 0.15 | 925,381 |
| `nozzle_waste` | bar stock less the nozzle | 0.20 | 1,218,062 |
| `rotor` | Rotor | 0.30 | 727,374 |
| `housing_cover` | Housing Cover | 0.30 | 1,100,542 |
| `housing_body` | Housing Body | 0.30 | 1,486,229 |
| `liner_shell` | liner without its core | 0.30 | 3,273,302 |
| `liner_core` | Liner Core | 0.40 | 5,297,044 |

15.7 million triangles in all, meshed in about three minutes.

- **Tolerance does not buy a lighter mesh.** With Sharpen on, the count barely falls with a
  coarser tolerance and for the liner it rises (shell: 3.1 M triangles at 0.4 mm, 5.8 M at
  0.8 mm, 7.7 M at 1.5 mm). So each tolerance is simply fine enough to resolve the part.
- **The liner is meshed as two bodies**, its shell and its lattice core, which together are
  exactly the Exhaust Liner body. As one body it passed 46 GB of memory without finishing.
- **Bearing B, three bolts, nuts and washers are copies** of one mesh, as they are copies of
  one body in the notebook.
- **The stock the nozzle is cut from** is the nozzle plus a mesh of what the mill removes
  (a 3/4 in bar less the nozzle), so the machining scene needs no geometry from elsewhere.
- **Layers are not a second mesh.** To show a part printing, its triangles are cut by
  parallel planes into layers, and the cross-section on each plane is filled so a
  half-printed part looks solid (`geometry.py`). The same is done to the stock for the mill.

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
out of git, as are the meshes (750 MB of STL) and the rendered frames, which
`make_video.sh` rebuilds.

The scene's geometry in `scene/geo` (466 MB) is in git, with no file over 50 MB: a part of
more than two million triangles is written in pieces, so the liner is ten files
(`exhaust_liner_part0.usdc` to `_part9`) that `exhaust_liner.usdc` stacks.

## Settings worth knowing

- Path tracing, 40 samples a pixel with the OptiX denoiser, linear tone map; the two light
  intensities in `build_scene.py` were measured so a lit surface shows its palette colour.
- The run is rendered as 4 sub-frames a frame (20 samples each) and averaged in linear light.
- A frame takes about 2 s on the RTX PRO 5000 laptop card. Kit is given three updates to
  settle on each new time before the capture (with one, the capture still shows the frame
  before) and it traces the picture afresh on each, so the cost is samples times updates.
- Render one pass at a time: two Kit processes sharing the card took 1.7 times as long as
  the same work done one after the other.
- One key light on the camera's side and a white dome; a second key comes up only while the
  camera is behind the motor for the liner step.
