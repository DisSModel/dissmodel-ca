# Changelog

## [0.3.0] — 2026-12-09

- License: GPL-3.0-or-later (until 0.2.0: MIT). The models are ports of
  TerraME's `ca` package, which is distributed under GPL-3.0.
- Published on PyPI: `.github/workflows/publish.yml` builds the package
  and uploads it with PyPI Trusted Publishing (no token) when a GitHub
  release is published, as in `disslucc`.
- `life_patterns`: the 13 Game of Life patterns of TerraME `ca` 0.5.9
  (`data/*.life`, transcribed with their bounding boxes) as
  `TERRAME_LIFE_PATTERNS`, with `life_pattern`, `insert_pattern` and
  `life_grid` (ports of `getLife` and `insertPattern` of
  `lua/LifePatterns.lua`, and of the centering in `Life.lua`).
- `GameOfLife.initialize_terrame_pattern(name)` (vector and raster). For the
  glider and the rPentomino, which have golden trajectories in
  terrame-goldens v0.1.0, the centered pattern equals TerraME's step 0, and
  the run from it matches all 100 steps. The other eleven patterns match
  terrame-goldens v0.2.0 in every cell at every step (vector and raster).
- `BandedVegetation`, `DaisyWorld` and `Influenza`: the last three models of
  TerraME `ca` 0.5.9, written from the Lua code. With them, every model of
  `ca` has a port (15 of 15). Details that decide how they can be compared
  are in their docstrings: `DaisyWorld` calls `Random{seed = 1}`, which
  in TerraME resets the generator of the whole simulation, so all its runs
  are the same; `Influenza` keeps two oddities of the Lua code
  (`infected_time` never reset, a comparison with an attribute that does
  not exist).
- `BandedVegetation` visits the cells of each row in the order TerraME gets
  from Lua 5.3's `table.sort` (`_lua_sort.lua53_sort`), which is not stable
  but is deterministic here; `cell_order="rows"` keeps the left-to-right
  order of the first version. The first comparison with terrame-goldens
  v0.2.0 (terrame-extensions-benchmark, `exploratory/`) found the
  left-to-right order wrong from step 1; with TerraME's order, the port
  matches the golden in every cell at every step, now a test
  (`tests/goldens/v0.2.0/banded_vegetation.csv.gz`).

## [0.2.0] — 2026-10-22

Six models now follow the TerraME `ca` package (https://github.com/terrame/ca),
where they used to differ, so their results change. The deterministic
models match TerraME cell by cell at every step (checked against
`terrame-goldens` v0.1.0).

- `Parity`: the Von Neumann neighborhood wraps around the grid edges, as in
  TerraME (`wrap = true`); `setup(wrap=False)` keeps the bounded grid.
- `Excitable`: the seeds are at TerraME's (x=20, y=25) and (x=30, y=25),
  index `"25-20"` and `"25-30"`; they were at row 15. The smallest valid grid
  is now 31 columns × 26 rows.
- `Growth`: Von Neumann (Rook) neighborhood, as in TerraME; it was Queen.
- `FireModel` (vector and raster): new state `EMPTY = 3` (no vegetation, never
  burns) and new parameter `empty` (default 0.1). By default a single cell,
  drawn among all cells, starts burning, as in TerraME;
  `initial_fire_density` now defaults to 0.0 and, above zero, starts a random
  fraction of the cells burning instead (with `empty=0` and a density of
  0.05 the old setup is recovered, though not the same random draw).
- `GameOfLife` (vector and raster): the Moore neighborhood wraps around the
  grid edges, as in TerraME's `Life` (`wrap = true`); `wrap=False` keeps the
  bounded grid. A glider now crosses the edge instead of dying on it.
- `FireModel` (raster): the fire spreads to the four Von Neumann neighbors,
  as in TerraME and in the vector version. The rule passed no neighborhood
  to `focal_sum_mask`, which counts all eight (Moore), so the fire also
  spread diagonally.
- `SolidDiffusion`: the step follows TerraME. Each vacancy draws one of all
  its neighbors (a vacancy may draw another vacancy and stay put) and moves
  at most once per step, reading the state at the start of the step. The
  port drew only among atoms and could move a vacancy several times in one
  step, so the atoms mixed faster than in TerraME (after 400 steps, 35.9
  atoms of one kind past the middle column against 26.5 in TerraME; now
  27).
- `tests/test_goldens.py` (marker `golden`): the models against TerraME 2.0.1
  runs from `terrame-goldens` v0.1.0. Deterministic models start from
  TerraME's state and must match it cell by cell; stochastic ones are
  compared with 50 TerraME runs by a Kolmogorov-Smirnov test and a test on
  the means. About a minute by default; `DISSMODEL_GOLDEN_FULL=1` compares
  every step and adds the slow ensembles. `tests/goldens/` holds the
  extract, its SHA-256 provenance and the script that makes it.
- New `dissmodel_ca.models._neighborhood.grid_neighbors`: Von Neumann or Moore
  neighborhoods built from the `"row-col"` index, with optional wrap.
- `tests/test_terrame_rules.py`: Parity and Excitable are compared step by step
  with a NumPy transcription of the Lua rules; Growth and Fire are checked for
  neighborhood and initial state. The tests fail on the previous code.
- Fire notebook, Streamlit example and `docs/reference.md` updated (four
  states, fixed colour scale); Growth and Parity notes updated.

## [0.1.0] — 2026-10-08

First citable release.

- Models compatible with dissmodel 0.5.0 or later (tested with 0.5.0, 0.6.0 and 0.6.6).
- `tests/test_models_smoke.py` runs every exported model for a few steps, headless,
  and checks that the grid is not corrupted; a GitHub Actions workflow runs it.
- `Excitable`, `Parity` and `Wolfram` raise a `ValueError` on a grid too small
  for their fixed seeds (Excitable, Parity: 50×50; Wolfram: `xdim` columns ×
  `final_time + 1` rows). Before, the seed assignment silently appended rows
  without geometry and the simulation ran on a corrupted grid.
- `streamlit` is no longer a required dependency: no module of the package uses
  it, only the Streamlit examples (`pip install "dissmodel-ca[examples]"`).
- `demo/`: self-contained Streamlit app (Dockerfile, pinned requirements,
  Hugging Face Space header) that can be deployed on its own.
- MIT license and `CITATION.cff`.
