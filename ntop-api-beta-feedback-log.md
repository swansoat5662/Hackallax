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
