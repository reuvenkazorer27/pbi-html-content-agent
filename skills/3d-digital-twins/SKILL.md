---
name: 3d-digital-twins
description: Build a live 3D "digital twin" page in Power BI (HTML Content visual) for ANY physical thing - a building, factory, plant, data hall, hospital ward, port, station, stadium, campus, machine - where each part (room, machine, rack, bed, berth, floor, stand) is coloured by a measure and reacts to slicers and the timeline, plus a drawn isometric twin of the same page that exports to PDF/PowerPoint. Use when the user asks for 3D, a digital twin, a building/floor/plant model, "show the data on the building", הדמיה, תלת ממד, תאום דיגיטלי, or when an existing 3D page looks crude.
---

# 3D digital twins

Status: five scenes pass the 3D gate in headless Edge: `factory`, `station`, `hospital`, `airport` and `datahall`. The last was written by a test agent from this doc alone. Confirmed in Desktop with the DAX gate: factory and station (3D and drawn pages). The Service has not been tested. Treat a page as done only after the Desktop check in step 6.

## What it is

You describe the scene; you do not write three.js. Everything lives in `tools/three-scene/`:

| File | Role |
| --- | --- |
| `scene.py` | compiler: a scene spec becomes model tables, measures, the page, the drawn page and gate queries |
| `src/runtime.js` -> `dist/` | the 3D runtime inside the Regular HTML Content visual (`node build.mjs` after a change) |
| `iso.py` | the drawn isometric twin (Secure edition: no script, exportable) |
| `scene_check.mjs` | the 3D gate (headless Edge, software WebGL; no npm) |
| `scenes/*.py` | scene specs; copy the nearest one, never patch another page's generator |
| `plates/` + `CREDITS.json` | free-licensed photos for a Photo mode, with their credit |

## The scene spec (one Python file, `SCENE = {...}`)

- **parts**: the things that carry data. Each has `k` (key), `n` (name), `l` (short label), `grp` (group: line, floor, wing), `kind`, `g` (shape), optional `cap`.
- **shapes** (helpers in `scene.py`): `box`, `cyl`, `ext` (an extruded plan polygon), `lathe` (a turned solid), `sph`, `tube` (pipe, rail or conveyor along points), `vault` (a barrel roof), and `node("Name")` (a named node of a glTF model in `SCENE["model"]`). Coordinates are metres: plan x, y and height z.
- **values**: per part, one value per slot (hour, day, month). Write `None` where there is no data: it is drawn grey and never as zero.
- **static**: everything that is not data (slab, walls, frames, roof, tanks, yard). Each item takes a material `m` from the library (concrete, glass, steel, darkSteel, aluminium, paving, grass, water, brick, wood, roof, safety and others) or `{"c": "#hex"}`. `ctx: True` marks context. `mode: "facade"` shows it only in the facade view. `iso: False` keeps it out of the drawing (use it for fine detail: rails, masts, lattices, markings; each one costs paths). `iso: {"h": 0.5}` changes the shape in the drawing only; it is used for a wall cut down so that the rooms behind it show. `fit: True` makes the camera frame it. The default camera frames the data parts only.
- **movers**: decoration only, never data. Each runs a fixed path `p = [x, height, y, ...]` and stops at `stop` (metres along it):
  - a train or vehicle has `len`, `w`, `h`, `cars`, colours `c`, `c2`, `c3`, `v`, `dwell`, `cycle` and `t0`
  - `shape: "plane"` draws a generic airliner with no livery, pitched along its path, so a glide path lands it
  - `parked: True` keeps the mover still at `stop`, for example aircraft at stands

  A car shows only while it is on its path, so every path must run on track or ground that exists. Paths longer than the deck look like trains in the air.
- **camera**: `fitScale` (smaller zooms in), `elev` (0 = level, 1.2 = plan view), `az` (turn, in radians), `targetY` (raise it to push the model down, below the controls), `envIntensity`, `fogNear`, `fogFar`. About 90 px at the top of the stage belong to the mode toggle and the timeline, so the model must sit below them.
- **metric**: `kind` ratio or mean, `fmt`, `good` (high/low), `flag` (an exception rule). **slots**: labels, period (shift/week), `every` (tick spacing). **theme**: frost, paper, mint (light) or ink, ember (dark). Vary it between pages: not every page is dark. **layout**: `center` (wide subject) or `left` (tall subject).

`check()` refuses a spec that would draw something wrong: unknown shapes, a value list of the wrong length, keys with quotes or `<`, more than 14 groups or 40 slots.

## Build

1. Copy the closest `scenes/*.py`. Shape the subject from its real proportions (plans, photos), not from a generic block. Whatever the eye reads first (a roof, a hull, a frame) must exist as a real shape, not as lines.
2. Preview without Desktop: `python -I scene.py scenes/x.py --preview out.html [group]`, then `node scene_check.mjs out.html`. The gate fails if:
   - the canvas is blank
   - a row could not be built
   - the model covers less than 60% of the stage
   - parts fall off screen
   - pins overlap, leave the stage or cover a control
   - the script throws errors

   Fix the camera (`fitScale`, `elev`, `az`) or the scene, never the gate.
3. Look at the screenshot it writes. The 3D sits right beside the panels:
   - no empty bands
   - no filler buildings
   - the weakest part is visible at first sight
4. Drawn view: `python -I scene.py scenes/x.py --iso-preview iso.html`. This is the same picture as flat dimetric drawing:
   - three tones per material
   - painter's order
   - one cast shadow per object

   Parts from a glTF model cannot be drawn; the compiler says which. Long boxes and vaults are cut into 30 m pieces before sorting, so a block no longer paints over a viaduct; flat ground is never cut. Keep the drawing under about 250 KB. Gate it with `page_check.py iso.html --size 960x430`, and look at its screenshot: no wall may hide a data part.
5. Write: `python -I scene.py scenes/x.py <pbip folder>`. This writes:
   - the tables `<T>Part`, `<T>Fact` and `<T>Draw`
   - the measures `<T> Row`, `<T> Shell` and `<T> Iso`
   - the page `<id>` and the drawn page `<id>iso`

   Then run `--query <dir>` for the gate queries.
6. Desktop:
   - `bridge.py status` (check for unsaved changes first; never reload over the user's work without asking)
   - `bridge.py reload --pid N`
   - `bridge.py shot <page>` for both pages
   - run the DAX gate on the shell and the drawn view: `runq.ps1` with each `q_*.dax`, then `page_check.py`

## Realism (what made the first station look like a toy)

- Use a thin ground slab, not a podium. Put the identifying buildings and features in: the office blocks, the river, the tunnel portals. Something that is only implied reads as a model.
- A floor plan reads best from above (`elev` 0.8 to 0.9). A building with a strong section, such as a hall roof or a viaduct, reads best low (about 0.4).
- Give each part its own level (location, staff, kit) on top of the shared daily curve. Otherwise every part in a group gets the same colour and the pins show the same value.
- Colours use quintile breaks, so a strong outlier lands in the top colour with everything above 80%. Say so in the report when the flag matters more than the colour.

## Rules

- One Desktop reload per round, and only when a Desktop check is needed. Batch the fixes first. A reload discards the user's camera and filters.

- Colours use fixed breaks (quintiles of all cells), so a colour means the same value under any filter. Filtered-out parts become a faint ghost, not hidden.
- Every KPI has an icon. Credit any photo with its licence on the page. No club crests or company logos: use placeholder badges.
- Never fill a missing value, and never imply cause from shape (height or size does not cause consumption).
- State on the page and in your report:
  - the data is a demo when it is invented
  - shapes are approximate
  - the 3D page (Regular edition) does not export; the drawn page does
