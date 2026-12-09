"""
Rules of BandedVegetation, DaisyWorld and Influenza (ports of TerraME ``ca``
0.5.9). Their comparison with TerraME comes with terrame-goldens v0.2.0.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
from pathlib import Path

import numpy as np
import pytest
from dissmodel.core import Environment
from dissmodel.geo.raster.backend import RasterBackend

from dissmodel_ca.models import (
    BandedVegetation,
    CellState,
    Daisy,
    DaisyWorld,
    Influenza,
    VegetationState,
)


def run(cls, steps, **params):
    env = Environment(start_time=1, end_time=steps)
    model = cls(**params)
    env.run()
    return model


# -- BandedVegetation ------------------------------------------------------------------


def test_banded_vegetation_rainfall_schedule():
    # the Event that lowers the rain runs before the step's Event from step 11 on
    after = {t: run(BandedVegetation, t, seed=1).rainfall for t in (10, 11, 12, 20)}
    assert after == {10: 100, 11: 98, 12: 96, 20: 80}


def test_banded_vegetation_water_partition_of_one_plant():
    # 3 rows x 5 columns, a single plant in the middle of row 1, water 100 there
    b = RasterBackend(shape=(3, 5))
    state = np.zeros((3, 5), dtype=np.int8)
    state[1, 2] = VegetationState.PLANTS
    b.set("state", state)
    env = Environment(start_time=1, end_time=1)
    m = BandedVegetation(backend=b)
    water = np.zeros((3, 5))
    water[1, 2] = 100.0
    m._partition(water, b.arrays["state"], b.arrays["elevation"], 1, 2)
    ten = 10.0
    # below: +10; left and right: +10 each; their outer neighbors: +5 each
    assert water[2, 2] == ten
    assert water[1, 1] == water[1, 3] == ten
    assert water[1, 0] == water[1, 4] == ten / 2
    assert water[1, 2] == pytest.approx(100 - 3 * ten - 2 * ten / 2)
    assert water[0].sum() == 0  # nothing goes up the slope
    del env


def test_banded_vegetation_empty_cell_sends_its_excess_down():
    b = RasterBackend(shape=(3, 3))
    b.set("state", np.zeros((3, 3), dtype=np.int8))
    env = Environment(start_time=1, end_time=1)
    m = BandedVegetation(backend=b)
    water = np.full((3, 3), 100.0)
    m._partition(water, b.arrays["state"], b.arrays["elevation"], 0, 1)
    assert water[0, 1] == 10 and water[1, 1] == 190
    del env


def test_banded_vegetation_same_seed_same_run():
    a = run(BandedVegetation, 20, seed=3, plant_cover=0.4).backend.arrays["state"].copy()
    b = run(BandedVegetation, 20, seed=3, plant_cover=0.4).backend.arrays["state"].copy()
    assert np.array_equal(a, b)


# -- DaisyWorld ----------------------------------------------------------------------------


def test_daisy_world_invariants():
    env = Environment(start_time=1, end_time=1)
    m = DaisyWorld(seed=5)
    for _ in range(60):
        before = {k: v.copy() for k, v in m.backend.arrays.items()}
        m.execute()
        a = m.backend.arrays
        assert (a["soil_heat"] >= 0).all() and (a["soil_heat"] <= 100).all()
        # a daisy dies exactly when its previous age was life_span or more
        died = (before["daisy"] != Daisy.EMPTY) & (before["life_span"] >= m.life_span)
        assert (a["daisy"][died] == Daisy.EMPTY).all()
        # births only on cells that were empty with heat strictly in (40, 70)
        born = (before["daisy"] == Daisy.EMPTY) & (a["daisy"] != Daisy.EMPTY)
        assert ((before["soil_heat"][born] > 40) & (before["soil_heat"][born] < 70)).all()
        assert (a["life_span"][born] == 0).all()
    del env


def test_daisy_world_initial_proportions():
    env = Environment(start_time=1, end_time=1)
    m = DaisyWorld(seed=7, dim=200)  # not run: the initial state
    d = m.backend.arrays["daisy"]
    assert abs((d == Daisy.EMPTY).mean() - 0.7) < 0.01
    assert abs((d == Daisy.WHITE).mean() - 0.18) < 0.01
    assert set(np.unique(m.backend.arrays["life_span"])) == {0, 1, 2, 3, 4}
    del env


# -- Influenza --------------------------------------------------------------------------------


def test_influenza_counters_follow_the_tissue():
    env = Environment(start_time=1, end_time=1)
    m = Influenza(seed=2)
    for t in range(1, 240):
        m.env.now = lambda t=t: t
        m.execute()
        assert m.healthy_count == m.count(CellState.HEALTHY)
        assert m.dead_count == m.count(CellState.DEAD)
    del env


def test_influenza_cells_act_every_flow_rate_steps():
    env = Environment(start_time=1, end_time=1)
    m = Influenza(seed=4)
    for t in range(1, 6):
        before = m.backend.arrays["age"].copy()
        m.env.now = lambda t=t: t
        m.execute()
        assert np.array_equal(before, m.backend.arrays["age"])  # no cell step before t = 6
    m.env.now = lambda: 6
    m.execute()
    assert not np.array_equal(before, m.backend.arrays["age"])
    del env


def test_influenza_one_immune_agent_by_default():
    env = Environment(start_time=1, end_time=1)
    m = Influenza(seed=1)
    assert m.base_imm_cell == 1 and len(m.agents) == 1
    del env


# -- BandedVegetation against TerraME (terrame-goldens v0.2.0) ---------------------------------

GOLDEN_V020 = Path(__file__).resolve().parent / "goldens" / "v0.2.0"
BANDED_SHA256 = "bd57317f288a441d8182709067b6c504446bbe363b5685a7e1528bf97d90997a"


def test_banded_vegetation_matches_terrame_in_every_cell():
    path = GOLDEN_V020 / "banded_vegetation.csv.gz"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == BANDED_SHA256
    with gzip.open(path, "rt", newline="") as f:
        rows = list(csv.reader(f))[1:]
    by_step: dict[int, dict[int, list[str]]] = {}
    for r in rows:
        by_step.setdefault(int(r[0]), {})[int(r[1])] = r[2:]
    ref = {t: (np.array([g[y] for y in range(50)]) == "plants").astype(np.int8)
           for t, g in by_step.items()}

    backend = RasterBackend(shape=(50, 50))
    backend.set("state", ref[0].copy())
    env = Environment(start_time=1, end_time=1)
    m = BandedVegetation(backend=backend)
    for t in range(1, max(ref) + 1):
        m.env.now = lambda t=t: t
        m.execute()
        assert np.array_equal(backend.arrays["state"], ref[t]), f"step {t}"
    del env


def test_banded_vegetation_row_order_option_differs():
    m = run(BandedVegetation, 20, seed=1, cell_order="rows")
    t = run(BandedVegetation, 20, seed=1)
    assert m.order != t.order
    with pytest.raises(ValueError, match="cell_order"):
        run(BandedVegetation, 1, cell_order="spiral")
