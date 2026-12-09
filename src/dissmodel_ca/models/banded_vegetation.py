"""
Banded vegetation on a slope: rain, runoff and plant survival.

Port of ``BandedVegetation`` from TerraME's ``ca`` package (version 0.5.9,
``lua/BandedVegetation.lua``).

Space and neighborhood
----------------------
A 50 x 50 grid whose elevation falls one unit per row: ``elevation = 50 - y``
(row 0 is the top of the slope). Von Neumann neighborhood without wrap,
visited in TerraME's order: the cell above, left, right, below.

One step, as in the original
----------------------------
1. ``rain``: every cell gets ``rainfall`` units of water.
2. ``waterPartition``, cell by cell from the highest row to the lowest (a
   ``Trajectory`` sorted by elevation), changing the water of the cells in
   place:

   - an empty cell gives all its water above 10 to each lower neighbor and
     keeps 10;
   - a cell with plants gives 10 % of the water it had when its turn began
     (``tenPercent``) to each lower neighbor, then, if
     ``distribute_laterally``, the same amount to each neighbor at the same
     elevation, and, if ``distribute_to_second_neighbors``, 5 % more to each
     neighbor of that neighbor at the same elevation other than itself.
3. ``plantSurvival``: plants die if their water is below
   ``dry_coeff * rainfall_plant_survival``; an empty cell gets plants if its
   water is at least ``wet_coeff * rainfall_plant_survival``.
4. ``evapotranspiration``: cells with plants keep 10 units of water, empty
   cells none.

From step 11 on, if ``rain_decrease``, the rainfall drops by 2 a step
(never below 0). In TerraME the Event that lowers it was scheduled for
step 11 before the step's Event was rescheduled to 11, so it runs first:
the rain of step ``t >= 11`` is ``100 - 2 * (t - 10)``.

Order of the cells in a row
---------------------------
All the cells of a row have the same elevation, and ``waterPartition`` moves
water between them, so the result depends on the order in which they are
visited: an empty cell ends its turn with 10 units, below the germination
threshold, and only becomes a plant if a plant of its row gives it water
after its turn. TerraME takes the order from ``table.sort`` over the cells
in the order ``CellularSpace`` creates them (``x`` outer, ``y`` inner). Lua's
sort is not stable, but in Lua 5.3 it is deterministic here, and
``cell_order="terrame"`` (the default) reproduces it
(:func:`~dissmodel_ca.models._lua_sort.lua53_sort`): with it, the port
matches terrame-goldens v0.2.0 in every cell at every step.
``cell_order="rows"`` visits each row from left to right instead.

Defaults (the minimum of each ``Choice``, as in TerraME): ``plant_cover =
0.01``, ``dry_coeff = 1.2``, ``wet_coeff = 0.6``; ``rainfall = 100``,
``rainfall_plant_survival = 100``, ``finalTime = 20``.
"""
from __future__ import annotations

from enum import IntEnum

import numpy as np
from dissmodel.core import Model
from dissmodel.geo.raster.backend import RasterBackend

from ._lua_sort import lua53_sort


class VegetationState(IntEnum):
    """States of a cell (TerraME's ``"empty"`` and ``"plants"``)."""

    EMPTY = 0
    PLANTS = 1


EMPTY, PLANTS = VegetationState.EMPTY, VegetationState.PLANTS

#: Von Neumann offsets ``(dy, dx)`` in TerraME's order: above, left, right, below.
_VON_NEUMANN = ((-1, 0), (0, -1), (0, 1), (1, 0))


class BandedVegetation(Model):
    """
    Parameters (``setup``)
    ----------------------
    backend : RasterBackend, optional
        Where the bands ``state``, ``water`` and ``elevation`` live. Created
        (50 x 50) when omitted. When given without a ``state`` band, call
        :meth:`initialize` to draw one.
    plant_cover : float
        Probability that a cell starts with plants. Default 0.01.
    dry_coeff, wet_coeff : float
        Survival and germination thresholds, as fractions of
        ``rainfall_plant_survival``. Defaults 1.2 and 0.6.
    rainfall_plant_survival, rainfall : float
        Default 100 each.
    distribute_laterally, distribute_to_second_neighbors, rain_decrease : bool
        Default ``True`` each.
    seed : int
        Seed of :meth:`initialize`. Default 42.
    cell_order : {"terrame", "rows"}
        Order of the cells in :meth:`execute`'s water partition: TerraME's
        (default) or each row from left to right.
    """

    def setup(
        self,
        backend: RasterBackend | None = None,
        plant_cover: float = 0.01,
        dry_coeff: float = 1.2,
        wet_coeff: float = 0.6,
        rainfall_plant_survival: float = 100.0,
        rainfall: float = 100.0,
        distribute_laterally: bool = True,
        distribute_to_second_neighbors: bool = True,
        rain_decrease: bool = True,
        seed: int = 42,
        cell_order: str = "terrame",
    ) -> None:
        if backend is None:
            backend = RasterBackend(shape=(50, 50))
        self.backend = backend
        self.plant_cover = plant_cover
        self.dry_coeff = dry_coeff
        self.wet_coeff = wet_coeff
        self.rainfall_plant_survival = rainfall_plant_survival
        self.rainfall = rainfall
        self.distribute_laterally = distribute_laterally
        self.distribute_to_second_neighbors = distribute_to_second_neighbors
        self.rain_decrease = rain_decrease
        self.seed = seed

        ny, nx = backend.shape
        self.shape = (ny, nx)
        self.order = self._order(cell_order)
        rows = np.arange(ny).reshape(-1, 1)
        backend.set("elevation", np.broadcast_to(50 - rows, (ny, nx)).astype(np.int64))
        backend.set("water", np.zeros((ny, nx), dtype=np.float64))
        if "state" not in backend.arrays:
            self.initialize()

    def _order(self, cell_order: str) -> list[tuple[int, int]]:
        """Cells ``(y, x)`` in the order of the water partition."""
        ny, nx = self.shape
        if cell_order == "rows":
            return [(y, x) for y in range(ny) for x in range(nx)]
        if cell_order != "terrame":
            raise ValueError(f"cell_order must be 'terrame' or 'rows', not {cell_order!r}")
        cells = [(y, x) for x in range(nx) for y in range(ny)]  # CellularSpace's order
        return lua53_sort(cells, lambda c1, c2: (50 - c1[0]) > (50 - c2[0]))

    def initialize(self) -> None:
        """Each cell has plants with probability :attr:`plant_cover`."""
        rng = np.random.default_rng(self.seed)
        state = np.where(rng.random(self.shape) < self.plant_cover, PLANTS, EMPTY)
        self.backend.set("state", state.astype(np.int8))

    # -- one step -------------------------------------------------------------------

    def _partition(self, water: np.ndarray, state: np.ndarray, elev: np.ndarray,
                   y: int, x: int) -> None:
        ny, nx = self.shape

        def neighbors(cy: int, cx: int):
            for dy, dx in _VON_NEUMANN:
                ny_, nx_ = cy + dy, cx + dx
                if 0 <= ny_ < ny and 0 <= nx_ < nx:
                    yield ny_, nx_

        e = elev[y, x]
        if state[y, x] == EMPTY:
            for ry, rx in neighbors(y, x):
                if elev[ry, rx] < e:
                    water[ry, rx] += water[y, x] - 10
            water[y, x] = 10
            return

        ten = water[y, x] * 0.1
        for ry, rx in neighbors(y, x):
            if elev[ry, rx] < e:
                water[ry, rx] += ten
                water[y, x] -= ten

        if not self.distribute_laterally:
            return
        for ry, rx in neighbors(y, x):
            if elev[ry, rx] != e:
                continue
            water[ry, rx] += ten
            water[y, x] -= ten
            if not self.distribute_to_second_neighbors:
                continue
            for sy, sx in neighbors(ry, rx):
                if elev[sy, sx] == elev[ry, rx] and (sy, sx) != (y, x):
                    water[sy, sx] += ten / 2
                    water[y, x] -= ten / 2

    def execute(self) -> None:
        arrays = self.backend.arrays
        state, water, elev = arrays["state"], arrays["water"], arrays["elevation"]

        if self.rain_decrease and self.env.now() >= 11:
            self.rainfall = max(self.rainfall - 2, 0)

        water += self.rainfall

        # Trajectory sorted by elevation, highest first (see the module docstring).
        for y, x in self.order:
            self._partition(water, state, elev, y, x)

        threshold = self.rainfall_plant_survival
        dies = (water < self.dry_coeff * threshold) & (state == PLANTS)
        grows = (water >= self.wet_coeff * threshold) & (state == EMPTY)
        state[dies] = EMPTY
        state[grows] = PLANTS

        water[:] = np.where(state == PLANTS, 10.0, 0.0)

    @property
    def plants(self) -> int:
        """Number of cells with plants."""
        return int((self.backend.arrays["state"] == PLANTS).sum())


__all__ = ["EMPTY", "PLANTS", "BandedVegetation", "VegetationState"]
