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
