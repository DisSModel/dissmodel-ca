"""
TerraME's Life patterns (``ca`` 0.5.9, ``lua/LifePatterns.lua`` and
``data/*.life``) and their placement in ``Life``.

The glider and the rPentomino have golden trajectories in terrame-goldens
v0.1.0, whose step 0 is the centered pattern: the test compares
:func:`life_grid` with it, and runs both from the pattern, not from the
golden.
"""
from __future__ import annotations

import csv
import gzip
from pathlib import Path

import numpy as np
import pytest
from dissmodel.core import Environment
from dissmodel.geo import parse_idx, vector_grid
from dissmodel.geo.raster.backend import RasterBackend

from dissmodel_ca.models import (
    TERRAME_LIFE_PATTERNS,
    GameOfLife,
    GameOfLifeRaster,
    life_grid,
    life_pattern,
)

GOLDENS = Path(__file__).resolve().parent / "goldens" / "grids"

#: Live cells of each ``data/<name>.life`` of ``ca`` 0.5.9.
ALIVE = {
    "25P3H1": 25,
    "blocker": 15,
    "boatTie": 10,
    "bookend": 7,
    "dinnerTable": 34,
    "figureEight": 12,
    "glider": 5,
    "heavySpaceship": 13,
    "octagon": 16,
    "pentaDecathlon": 12,
    "pulsar": 48,
    "rPentomino": 5,
    "rabbits": 9,
}


def golden_step0(case: str) -> np.ndarray:
    with gzip.open(GOLDENS / f"{case}.csv.gz", "rt", newline="") as f:
        rows = [r for r in csv.reader(f)][1:]
    grid = [r[2:] for r in rows if r[0] == "0"]
    return (np.array(grid) == "alive").astype(np.int8)


def test_the_thirteen_patterns_of_ca_0_5_9():
    assert set(TERRAME_LIFE_PATTERNS) == set(ALIVE)
    for name, alive in ALIVE.items():
        assert life_pattern(name).sum() == alive, name


def test_every_pattern_fits_the_default_dim_of_life():
    for name in TERRAME_LIFE_PATTERNS:
        grid = life_grid(30, name)
        assert grid.shape == (30, 30)
        assert grid.sum() == ALIVE[name]


def test_pattern_too_large_raises_as_in_terrame():
    with pytest.raises(ValueError, match="dim at least 17"):
        life_grid(10, "25P3H1")


def test_invalid_character_raises():
    with pytest.raises(ValueError, match="Invalid character"):
        life_pattern(["X.X"])


@pytest.mark.parametrize("case, name", [("life_glider", "glider"), ("life_rpentomino", "rPentomino")])
def test_centered_as_in_terrame(case, name):
    golden = golden_step0(case)
    assert np.array_equal(life_grid(30, name), golden)

    gdf = vector_grid(dimension=(30, 30), resolution=1, attrs={"state": 0})
    env = Environment(start_time=1, end_time=1)
    vec = GameOfLife(gdf=gdf)
    vec.initialize_terrame_pattern(name)
    pos = [parse_idx(i) for i in vec.gdf.index]
    grid = np.zeros((30, 30), dtype=np.int8)
    grid[[p.row for p in pos], [p.col for p in pos]] = vec.gdf["state"].to_numpy()
    assert np.array_equal(grid, golden)

    backend = RasterBackend(shape=(30, 30))
    backend.set("state", np.zeros((30, 30), dtype=np.int8))
    ras = GameOfLifeRaster(backend=backend)
    ras.initialize_terrame_pattern(name)
    assert np.array_equal(backend.arrays["state"], golden)
    del env
