# nTop beta feedback

Notes written by an AI agent while using the nTop Notebook API and its skills.
Entries are meant to contain no customer data. Review and edit this file before
sharing any of it; sharing is optional.

## 2026-11-29 · Surprising · vector<real,real,real>
- **Version:** 6.4.3
- **Where:** `vector<real,real,real>` feeding `translate<spatial3d,vector>`
- **Expected:** A vector built from a bare `0.0` and two lengths either works or raises, the way a `point<real,real,real>` with a bare `0.0` works.
- **Happened:** No error at any call. The translate block and everything downstream stayed `e_DIRTY` with no `error` key, and `evaluate_field` on it read `None`. With `0.0` given as `0.0 in` the same graph built `e_OK`. Guess: a vector has no fixed dimension, so one unitless component among lengths makes it unresolvable.
- **Repro:** `vector<real,real,real>` with X set to `0.0` (no units), Y wired to a length variable, Z set to `2 in`; wire it into `translate<spatial3d,vector>` of a unit sphere; read `block_state()`.
- **Workaround:** give every component of a length vector length units, zeros included.
- **Impact:** slowed
- **Confidence:** medium

## 2026-11-29 · Worked · plane_from_normal scalar field as a coordinate field
- **Version:** 6.4.3
- **Where:** `ntop-modeling` › references/field-modeling.md › "Start from a position field"
- **Expected:** The skill says the console cannot create the `x`, `y`, `z` coordinate fields and that a recipe import is needed for them.
- **Happened:** The `scalar field` property of `plane_from_normal<point,vector>[1.1.0]` at the origin with normal (1,0,0) is the coordinate x in length units (`evaluate_field` at x = 0.25 in read 0.25), and likewise for y and z. Wrapped in `core.var<real_field>` variables they fed `sqrt`, `cos`, `mod` and `atan2` field blocks with no recipe import.
- **Repro:** add `plane_from_normal<point,vector>[1.1.0]`, origin (0,0,0), normal (1,0,0); connect its `scalar field` property into a `core.var<real_field>`; evaluate at a point.
- **Workaround:** n/a
- **Impact:** positive
- **Confidence:** high

## 2026-11-29 · Missing · core.validate
- **Version:** 6.4.3
- **Where:** `core.validate<bool,text,message_type_enum>`, `Message Type` input
- **Expected:** A validate block with Condition and Message set builds with a default message type, or the console can set the enum.
- **Happened:** With `Message Type` left unset the block stays `e_DIRTY` with no `error` key. `set_block_input` cannot write an enum, so the block cannot be completed through live calls alone.
- **Repro:** add `core.validate<bool,text,message_type_enum>`, wire a bool into `Condition`, set `Message` to a text; read `block_state()`.
- **Workaround:** recipe JSON, because there is no setter for enum inputs: a one-variable recipe holding a `message_type_enum` is imported and wired into `Message Type`.
- **Impact:** slowed
- **Confidence:** medium

## 2026-11-29 · Surprising · connect_block_property
- **Version:** 6.4.3
- **Where:** `connect_block_property` into `subtract<real_field,real_field>` (any two-operand field block)
- **Expected:** A `real` variable connects into either operand of a field block by scalar-to-field promotion, in any order.
- **Happened:** Wiring a real variable into `Operand A` while `Operand B` was still empty raised `Block "<id>" only fits parameter "Operand A" of block "<id>" if that block is switched to the "subtract<real,real>" overload, which this call does not do.` Wiring the field operand first and the real second was accepted, and the block built `e_OK`.
- **Repro:** add `subtract<real_field,real_field>`; connect a length `core.var<real>` into `Operand A`; it raises. Connect a field into `Operand B` first, then the real into `Operand A`; it succeeds.
- **Workaround:** connect the field-typed operands of a field block before the real-typed ones.
- **Impact:** slowed
- **Confidence:** medium

## 2026-11-29 · Missing · body colour
- **Version:** 6.4.3
- **Where:** `notebook` object: no call to read or set a body's colour (`set_block_visibility` exists, a colour call does not)
- **Expected:** A way to colour bodies from the console, since `view.screenshot` renders them.
- **Happened:** `dir(notebook)` has nothing for colour or transparency. `create_color<real,real,real,real>` makes a colour value but no block applies it to a body.
- **Repro:** `[m for m in dir(notebook) if 'col' in m.lower()]` returns an empty list.
- **Workaround:** save the notebook, switch nTop to a new notebook, rewrite the `color` attribute of the body's entry in the saved file's `view` JSON chunk, reopen. Entries match bodies by the integer `id` shared with the `fn` chunk's `code` list.
- **Impact:** slowed
- **Confidence:** high

## 2026-11-29 · Worked · ntop-view-state colour edit
- **Version:** 6.4.3
- **Where:** `ntop-view-state` › references/edits.md › "Visibility / colour / transparency"
- **Expected:** The skill marks its write recipes as an unverified hypothesis.
- **Happened:** Changing only the `color` attribute values in the `view` chunk, fixing that chunk's size field and shifting the later table offsets by the length change, gave a file nTop reopened with every block `e_OK` and the new colours shown, for 45 bodies in a notebook of about 1,000 blocks. Round trip repeated three times.
- **Repro:** n/a
- **Workaround:** n/a
- **Impact:** positive
- **Confidence:** medium

## 2026-11-29 · Missing · graphics memory while rendering
- **Version:** 6.4.3
- **Where:** `ntop-view-api` › Screenshots; `set_block_visibility`
- **Expected:** Hiding bodies again after a screenshot returns the graphics memory they used.
- **Happened:** Graphics memory only rose while one notebook stayed open: a batch of 15 screenshots that showed different sets of implicit bodies went from 3.7 GB to over 14 GB on a 24 GB card, about 3 GB for each new section view of seven detailed bodies. `open_notebook` on the same file brought it back to 3.7 GB in about a second, and `new_notebook` to 0.5 GB.
- **Repro:** show a set of implicit bodies, screenshot, hide them, show another set, screenshot; watch `nvidia-smi --query-gpu=memory.used`.
- **Workaround:** between screenshots, when memory passes a threshold, call `open_notebook` on the saved file again; Python names in the console survive it.
- **Impact:** slowed
- **Confidence:** medium

## 2026-11-29 · Surprising · add_block in a large notebook
- **Version:** 6.4.3
- **Where:** `add_block`, `connect_block_property` inside `paused_updates()`
- **Expected:** With updates paused, the cost of adding a block stays roughly constant.
- **Happened:** Building one notebook live inside a single `paused_updates()`: the first 100 blocks took about 4 s, blocks 600 to 830 took about 150 s, and the whole 1,035 blocks (263 top-level variables) took 500 s. Every block built `e_OK`; only the time grew. Later the same day, adding about 400 scratch blocks (78 intersections, each with a Mass Properties block and a multiply) to the finished 1,291 block notebook took 700 s in one run and 1,249 s in the next run of the same script on the same reopened file, so the cost per call also varies by a factor of nearly two between runs.
- **Repro:** add several hundred nested arithmetic blocks in one `paused_updates()` and time each hundred.
- **Workaround:** none found; kept the top level to named variables and nested everything else.
- **Impact:** slowed
- **Confidence:** medium

## 2026-11-29 · Surprising · density input of Mass Properties
- **Version:** 6.4.3
- **Where:** `mass_properties<implicit,real_field,real>[1.1.0]`; `add_real_variable`; `get_block_input_meta`
- **Expected:** The unit that `get_block_input_meta` reports for the Density input (`lbm/in3`) can be used to make a variable to wire into it.
- **Happened:** `add_real_variable("Density", 1.0, "lbm/in3")` raised `"lbm/in3" is not a unit this notebook knows`, as did `lb/in^3`, `g/cm^3` and `kg/m^3`. A unitless real wired through its `scalar field` property was accepted but left the block `e_DIRTY` for good, with no error.
- **Repro:** add the block, wire a body, wire a unitless real's `scalar field` to Density, poll `block_state`.
- **Workaround:** build the density from parts: a `lbm` variable divided three times by an `in` variable, then wire that result's `scalar field`. The block then builds at once.
- **Impact:** slowed
- **Confidence:** high

## 2026-11-29 · Missing · reading a property value
- **Version:** 6.4.3
- **Where:** `get_block_input`; `core.var<real>` wired to a block property
- **Expected:** A real variable wired to a property (the `volume` of a Mass Properties result) can be read with `get_block_input(name, "Input")`, like a variable that holds a math block.
- **Happened:** `RuntimeError: Parameter "Input" of block "Volume Rotor" is not a real value`, although the variable was `e_OK`. `get_block_input_meta` returned `{'type': 'block', 'value': None, 'units': 'in3'}`.
- **Repro:** wire `volume` of a built Mass Properties block into a `core.var<real>`, then read it.
- **Workaround:** pass the property through a math block (multiply by a unitless 1), name that block as the variable, and read it.
- **Impact:** slowed
- **Confidence:** high

## 2026-11-29 · Surprising · unit setting after a restart
- **Version:** 6.4.3
- **Where:** `get_block_input`, `get_block_input_units`, `view.set_camera`; `scripts/restart_ntop.ps1`
- **Expected:** A notebook authored with every value sent in inches reads back in inches after nTop is restarted on the saved file.
- **Happened:** Before the restart the session was in inches. After `restart_ntop.ps1` killed and relaunched nTop on the same file, `get_block_input("Pitch Radius", "Input")` returned 66.802 with units `mm`, derived values and Mass Properties volumes came back in mm and mm3, and `view.get_camera()` reported the saved camera in millimetres. The geometry was unchanged. Nothing in the console API sets the session's unit system.
- **Repro:** set the session to inches, build and save, kill and relaunch nTop on the file, read any length.
- **Workaround:** read every value through `get_block_input_meta` and convert by its `units`; scale camera positions by the session's length unit (`ntop/build/units.py`). The user still has to switch the display back to inches by hand.
- **Impact:** slowed
- **Confidence:** high

## 2026-11-29 · Surprising · Mass Properties of an empty body
- **Version:** 6.4.3
- **Where:** `mass_properties<implicit,real_field,real>[1.1.0]` on a `boolean_intersect` of two bodies that do not meet
- **Expected:** A volume of 0, or an error state.
- **Happened:** The block stays `e_DIRTY` indefinitely with no error, and so does a variable wired to its `volume`. Two bodies that only touch build normally and give 0.0. A script that waited for `e_OK` on each of 55 such measurements with a 15 minute limit apiece held the console for 40 minutes before the client timed out, and nTop then sat at 0% CPU with the console unreachable until it was restarted.
- **Repro:** intersect two bodies with disjoint bounding boxes, wire the result into Mass Properties, poll `block_state`.
- **Workaround:** poll all measurements together and stop when none has finished for a while; treat the ones still dirty as empty. Log progress to a file so a stall is visible from outside.
- **Impact:** blocked
- **Confidence:** high

## 2026-11-29 · Positive · restart script
- **Version:** 6.4.3
- **Where:** `skills/ntop-notebook-api/scripts/restart_ntop.ps1`
- **Expected:** A way out of a console call that cannot be interrupted.
- **Happened:** It killed nTop, relaunched it on the saved notebook, opened the Python Console and had the SSH console answering in 22 s, first try.
- **Impact:** positive
- **Confidence:** high

## 2026-11-30 · Surprising · Tolerance input of Mesh from Implicit by AT
- **Version:** 6.4.3
- **Where:** `set_block_input` on `mesh_by_adaptive_tets<implicit,real_field,bool,bool>[6.2.0]`, input `Tolerance ` (the name ends in a space)
- **Expected:** `set_block_input(mesh, "Tolerance ", 0.3, "mm")` sets a 0.3 mm tolerance, as it does for a length input.
- **Happened:** `RuntimeError: Parameter "Tolerance " of block "Mesh_0" has type "real_field", which carries no unit, so its value cannot be given in mm.` A bare number would have been read in whatever unit the session happens to be in.
- **Repro:** add the block, call `set_block_input(block, "Tolerance ", 0.3, "mm")`.
- **Workaround:** `add_real_variable("Tol", 0.3, "mm", section)` and `connect_block_property("Tol", "scalar field", block, "Tolerance ")`.
- **Impact:** slowed
- **Confidence:** high

## 2026-11-30 · Surprising · triangle count against tolerance with Sharpen on
- **Version:** 6.4.3
- **Where:** `mesh_by_adaptive_tets<implicit,real_field,bool,bool>[6.2.0]`, Sharpen true, Remesh false
- **Expected:** A coarser tolerance gives fewer triangles and a faster, lighter build.
- **Happened:** The count hardly falls and can rise. Rotor (142 mm across): 727 k triangles at 0.3 mm, 519 k at 0.5, 386 k at 0.8, 433 k at 1.5. Liner shell (156 mm disc with 657 holes): 4.06 M at 0.2 mm, 3.27 M at 0.3, 3.06 M at 0.4, 5.84 M at 0.8, 7.67 M at 1.5, and the 1.5 mm build took four times as long as the 0.4 mm one. A 7/16 in nut: 394 k triangles at 0.05 mm, 140 k at 0.15, 76 k at 0.3. Every build finished `e_OK` and the meshes are closed.
- **Repro:** mesh one body at several tolerances with Sharpen on and read the exported triangle counts.
- **Workaround:** pick the tolerance for the feature size and accept the count; probe two or three values first on anything large.
- **Impact:** slowed
- **Confidence:** medium (counts are from exported STL sizes; the cause is not known)

## 2026-11-30 · Bug · memory on a lattice body in Mesh from Implicit by AT
- **Version:** 6.4.3
- **Where:** `mesh_by_adaptive_tets<implicit,real_field,bool,bool>[6.2.0]` on a 156 mm disc holding a one-cell Schwarz P core (7.1 mm cells, 0.9 mm walls) under a facesheet with 657 holes, tolerance 0.5 mm, Sharpen true
- **Expected:** A mesh, or an error on the block.
- **Happened:** nTop's memory climbed past 46 GB over 20 minutes with the block still building and no way to stop it from the console. With Remesh true at 0.2 mm the same body reached 24 GB and was also still building when stopped. Meshed as two bodies (the shell with the holes, and the lattice core), the same geometry built in 26 s and 58 s at about 5 GB.
- **Repro:** build the liner of `ntop/Hackallax_Air_Motor.ntop` and wire `Exhaust Liner` into the block at 0.5 mm with Sharpen on.
- **Workaround:** split the body into simpler pieces and mesh each; watch the process memory from outside and kill nTop past a limit (`video/export_meshes.py`, `video/make_video.sh`).
- **Impact:** blocked until split
- **Confidence:** high for the behaviour, low for the cause

## 2026-11-30 · Worked · Export Mesh from the console
- **Version:** 6.4.3
- **Where:** `export_mesh<file_path,mesh,unit_length_enum>`
- **Happened:** As the skills describe: the path comes in through a connected `core.var<text>` and the unit through a one-variable recipe (`{"type": "unit_length_enum", "value": {"id": "mm"}}`). Fifteen meshes, 15.7 M triangles and 786 MB of binary STL exported in three minutes; deleting the export and mesh variables after each file kept memory flat.
- **Impact:** positive
- **Confidence:** high

## 2026-12-01 · Bug · large polar patterns inside a boolean
- **Version:** 6.5.3
- **Where:** a polar pattern of 86 cylinders (and one of 16) subtracted from, and intersected with, other bodies: the tooth grooves of two belt pulleys and the belt teeth in them, in a 1,900 block notebook built in one `paused_updates()`
- **Expected:** The blocks build, or one of them reports an error.
- **Happened:** Every block was created and `paused_updates()` returned, then nTop sat idle at 18 GB with the notebook never finishing. The console call that was waiting for the build never came back (the client timed out at 3,000 s) and nothing was reported.
- **Repro:** not reduced to a small case. In `ntop/build/build.py` the grooves were first made as one cylinder patterned 16 and 86 times about each pulley's axis.
- **Workaround:** no pattern. One field per pulley gives the distance to the nearest groove centre: the angle about the axis is folded into one tooth pitch with `mod`, and the law of cosines on the folded angle gives the distance. A groove is that field less a radius. The field is the same size for 16 teeth or 86, and the whole notebook (2,004 blocks) then built in the usual time.
- **Impact:** blocked until rewritten
- **Confidence:** high that the pattern version hung, low for the cause

## 2026-12-01 · Worked · field arithmetic used for the belt drive
- **Version:** 6.5.3
- **Where:** `mod` with field operands, `atan2`, `asin<real>`, `abs<real>`, the `floor` property of a real feeding an integer input, `plane_from_normal` with a vector block for a tilted plane, and its `body` and `scalar field` properties
- **Happened:** All as the skills describe. A folded-angle seat field checked on five probe points returned 0, 0, 0.09002, 0 and 0 in against the same values by hand. A whole number of belt teeth along a span came from `floor` of a real with no extra block.
- **Impact:** positive
- **Confidence:** high

## 2026-12-01 · Surprising · a skin of no thickness from Mesh from Implicit by AT
- **Version:** 6.5.3
- **Where:** `mesh_by_adaptive_tets<implicit,real_field,bool,bool>[6.2.0]`, Sharpen true, on a box with another body subtracted where one face of the tool lies exactly on a face of the box (bar stock less the nozzle, both ending on the same plane)
- **Expected:** No surface where the two faces coincide: nothing is left there.
- **Happened:** The mesh carried about 267,000 triangles on that plane, a closed skin of no thickness over the tool's end face, which joined two pieces of the result that do not touch. One build earlier, with the same construction and a nose 0.1 in shorter, the skin was not there.
- **Repro:** subtract a body from a box that ends on the same plane and mesh the result with Sharpen on.
- **Workaround:** drop the triangles that lie on that plane within the tool's outline after export (`video/build_scene.py`, `make_waste`), or end the box a little past the face.
- **Impact:** slowed
- **Confidence:** medium (seen on one body; whether it appears depends on rounding in where the two faces fall)

## 2026-12-01 · Surprising · triangle count against tolerance, second set
- **Version:** 6.5.3
- **Where:** `mesh_by_adaptive_tets<implicit,real_field,bool,bool>[6.2.0]`, Sharpen true, Remesh false
- **Happened:** On the toothed belt the count does fall with a coarser tolerance: 2.08 M triangles at 0.30 mm, 1.51 M at 0.45, 1.24 M at 0.60. On the 86 tooth pulley: 1.67 M at 0.3 mm, 1.37 M at 0.4. On the liner's lattice core (now a 190 mm disc): 10.3 M at 0.3 mm, 9.5 M at 0.4, 7.9 M at 0.5. So the earlier note (the count can rise) holds for the perforated shell and not for these bodies.
- **Impact:** slowed
- **Confidence:** medium (counts are from exported STL sizes)

## 2026-12-01 · Surprising · block creation time in a 2,004 block notebook
- **Version:** 6.5.3
- **Where:** `add_block`, `connect_block_property`, `append_to_list` from one console script on a notebook of 2,004 blocks and 484 variables
- **Happened:** The audit script adds about 600 blocks in a temporary section (145 intersections with their Mass Properties). In a session that had already built the notebook, rendered pictures and exported meshes, creating them took 2,544 s and the measurements then finished in under 5 minutes. The same script in a freshly restarted nTop took 713 s in all. Building the whole notebook from nothing took 21 minutes in a freshly started nTop and 41 minutes in a session that had just run the audit and reopened the file, with the same script and the same block count (2,006). So the time goes into creating and wiring blocks, and a long-lived session is two to four times slower at it than a fresh one.
- **Workaround:** restart nTop before a long script; run it in the background with a progress file, and give the client a timeout well past the expected time: a client that times out does not stop the script, and a second login would.
- **Impact:** slowed
- **Confidence:** high

## 2026-12-02 · Surprising · a Boolean Union of one body never builds
- **Version:** 6.5.3
- **Where:** `boolean_union<blend_enum,real_field,list<implicit>>[5.44.0]` with a single body appended to its `Bodies` list
- **Expected:** The union of one body is that body, or the block reports an error.
- **Happened:** The block and everything downstream of it stayed `e_DIRTY` with no message. Everything else in a 1,991 block notebook built. The same script with two or more bodies in the list builds.
- **Repro:** `add_block` the union, `append_to_list` one implicit body, read `block_state`.
- **Workaround:** wire the single body straight through (here an Intersect that was the only member of the list).
- **Impact:** slowed (one 17 minute build lost)
- **Confidence:** high that it stayed dirty; not reduced to a minimal notebook

## 2026-12-02 · Surprising · a Validate block whose condition is false is dirty, not an error
- **Version:** 6.5.3
- **Where:** `core.validate<bool,text,message_type_enum>` with message type Error
- **Expected:** A build state that says the check failed.
- **Happened:** `block_state` gives `e_DIRTY` for the variable that holds the Validate block when its condition is false, the same state as a block that has not been built yet. The bool wired into it reads False through `get_block_input`, which is the way to tell the two apart.
- **Workaround:** read the condition, not the state.
- **Impact:** slowed
- **Confidence:** high

## 2026-12-02 · Worked · an audit on a notebook that was never saved
- **Version:** 6.5.3
- **Where:** a build script that stops before `save_notebook_as` because one check fails; the console session stays open
- **Happened:** The whole model was still in nTop and the console still held the script's Python names, so the values could be written out from the console and the interference audit (160 intersections with Mass Properties) run on the unsaved notebook. It found a real overlap between two printed parts a full build before it would otherwise have been seen. `min<real,real>` and a `vector<real,real,real>` fed one real variable and two plain numbers (the normal of a tilted plane) also worked as the skills describe.
- **Impact:** positive
- **Confidence:** high

## 2026-12-02 · Friction · the Python Console cannot be opened without the keyboard
- **Version:** 6.5.3
- **Where:** starting nTop from a script for an unattended rebuild (`ntop.exe <notebook>`), then the console over SSH on port 2222
- **Expected:** A way to start nTop with the Python Console already open: a command line switch, a setting that is remembered, or the panel's last state restored.
- **Happened:** The console's SSH server only listens once the panel has been opened with Ctrl+` or the View menu. With the Windows desktop locked no key can be sent to the window, and the window's menus have no names in UI Automation (2,761 elements, all unnamed), so a script that restarts nTop is left with no console. A console that was already open keeps answering through the lock.
- **Workaround:** post WM_SETFOCUS and the Ctrl+` key messages to nTop's main window from a script (after AttachThreadInput and SetKeyboardState). The port was listening two seconds later.
- **Impact:** slowed (about 20 minutes; it would have blocked an overnight run)
- **Confidence:** high

## 2026-12-02 · Surprising · the same script is four times slower in a session that has already built the notebook
- **Version:** 6.5.3
- **Where:** an audit script that adds about 400 blocks (intersections and Mass Properties) to a 2,041 block notebook inside one `paused_updates()`
- **Happened:** 12 minutes in a freshly started nTop on the saved notebook. More than 30 minutes, unfinished, in the session that had just built that notebook from a script, saved it and reopened it; nTop used about 0.6 of one core the whole time and 13 GB of memory with 59 GB free. The same was seen on 1 December (47 minutes against 12).
- **Workaround:** restart nTop before each long script.
- **Impact:** slowed
- **Confidence:** medium (two occasions; cause not found)

