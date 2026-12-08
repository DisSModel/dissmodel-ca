"""
Influenza in a tissue of epithelial cells, with immune agents.

Port of ``Influenza`` from TerraME's ``ca`` package (version 0.5.9,
``lua/Influenza.lua``): cells that are infected, express the virus, become
infectious, die and are replaced by the division of healthy cells, while
immune agents walk over the tissue and kill infected cells.

Time
----
The model runs ``final_time * flow_rate`` steps (300 x 6 = 1800). The
cells act every ``flow_rate`` steps (6, 12, ...), before the agents; the
agents act every step. Every ``flow_rate`` steps, after the cells, a new
immune agent enters a random cell if there are fewer than
``ceil(0.00015 * xdim * ydim)`` agents. These are the times and the order of
TerraME's Events (a ``CellularSpace`` Event has priority -5 and starts at
its period).

Space
-----
A ``xdim`` x ``xdim`` grid (TerraME's ``CellularSpace{xdim = model.xdim}``
ignores ``ydim``, which only enters the number of immune agents), Moore
neighborhood with wrap. Cells change in place, in row order: a cell sees the
new state of the cells visited before it in the same step.

Cells, as in the original
-------------------------
- dead: divides with probability ``healthy / dead / division_time`` (the
  counts of the whole tissue at that moment; above 1 means it always
  divides), becoming healthy with age 0, and then tries to get infected;
- healthy: dies if older than ``cell_lifespan``, otherwise tries to get
  infected (one Bernoulli draw with ``p = infect_rate / 8`` per infectious
  neighbor, until one succeeds) and ages by one;
- infected, expressing or infectious: dies if older than
  ``infect_lifespan``; otherwise becomes expressing when its
  ``infected_time`` is above ``express_delay``, infectious when it is above
  ``infect_delay``, and ages by one, as does its ``infected_time``.

Two details of the Lua code are kept as they are. The test
``cell.state ~= cell.infectious`` compares the state with an attribute
that does not exist, so it is always true. And ``infected_time`` is never
reset: a cell infected again after dying and dividing continues counting
from its old value, and a cell that starts infectious passes through
expressing when its ``infected_time`` goes above ``express_delay``.

Immune agents, as in the original
---------------------------------
Each starts virgin, with a random age in [0, ``imm_lifespan``] and delay 0.
Every step, an agent with delay counts it down (by one when the time is a
multiple of ``delay * flow_rate``). Otherwise it dies if older than
``imm_lifespan``; else, on an expressing or infectious cell, a virgin agent
becomes mature, and a mature one kills the cell and, with probability
``recruitment``, recruits a mature agent with delay ``recruit_delay`` to a
random cell. Then it walks to a random neighbor and, every ``flow_rate``
steps, ages by one.

Defaults: ``xdim = ydim = 40``, ``flow_rate = 6``, ``final_time = 300``,
``imm_lifespan = 168``, ``cell_lifespan = 380``, ``infect_lifespan = 24``,
``infect_init = 0.01``, ``infect_rate = 2``, ``infect_delay = 6``,
``express_delay = 4``, ``division_time = 12``, ``recruit_delay = 7``,
``recruitment = 0.25``.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from enum import IntEnum

import numpy as np
from dissmodel.core import Model
from dissmodel.geo.raster.backend import RasterBackend


class CellState(IntEnum):
    """States of an epithelial cell."""

    DEAD = 0
    HEALTHY = 1
    INFECTED = 2
    EXPRESSING = 3
    INFECTIOUS = 4


DEAD, HEALTHY, INFECTED, EXPRESSING, INFECTIOUS = (
    CellState.DEAD, CellState.HEALTHY, CellState.INFECTED, CellState.EXPRESSING, CellState.INFECTIOUS,
)

#: Moore offsets ``(dy, dx)`` in TerraME's order (row by row, without the cell).
_MOORE = tuple((dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if (dy, dx) != (0, 0))


@dataclass
class ImmuneAgent:
    age: float
    y: int
    x: int
    mature: bool = False
    delay: int = 0
    alive: bool = True


class Influenza(Model):
    """
    Parameters (``setup``)
    ----------------------
    See the module docstring for the meaning and defaults; ``seed`` (default
    42) seeds the initial state and every draw of the run.

    Bands: ``state`` (:class:`CellState`), ``age`` and ``infected_time``.
    Agents: :attr:`agents`, a list of :class:`ImmuneAgent`.
    """

    def setup(
        self,
        xdim: int = 40,
        ydim: int = 40,
        flow_rate: int = 6,
        final_time: int = 300,
        imm_lifespan: float = 168,
        cell_lifespan: float = 380,
        infect_lifespan: float = 24,
        infect_init: float = 0.01,
        infect_rate: float = 2,
        infect_delay: int = 6,
        express_delay: int = 4,
        division_time: float = 12,
        recruit_delay: int = 7,
        recruitment: float = 0.25,
        seed: int = 42,
    ) -> None:
        self.xdim = xdim
        self.flow_rate = flow_rate
        self.final_time = final_time * flow_rate
        self.imm_lifespan = imm_lifespan
        self.cell_lifespan = cell_lifespan
        self.infect_lifespan = infect_lifespan
        self.infect_init = infect_init
        self.infect_rate = infect_rate
        self.infect_delay = infect_delay
        self.express_delay = express_delay
        self.division_time = division_time
        self.recruit_delay = recruit_delay
        self.recruitment = recruitment
        self.base_imm_cell = math.ceil(ydim * xdim * 0.00015)
        self.rng = np.random.default_rng(seed)

        n = xdim
        self.backend = RasterBackend(shape=(n, n))
        infectious = self.rng.random((n, n)) < infect_init
        state = np.where(infectious, INFECTIOUS, HEALTHY).astype(np.int8)
        age = np.empty((n, n))
        for y in range(n):
            for x in range(n):
                top = infect_lifespan if infectious[y, x] else cell_lifespan
                age[y, x] = self.rng.uniform(0, top)
        self.backend.set("state", state)
        self.backend.set("age", age)
        self.backend.set("infected_time", np.zeros((n, n), dtype=np.int64))
        self.healthy_count = int((state == HEALTHY).sum())
        self.dead_count = 0

        self.agents: list[ImmuneAgent] = []
        for _ in range(self.base_imm_cell):
            self._add_agent()
        # TerraME's createPlacement: agents shuffled into distinct random cells.
        cells = self.rng.permutation(n * n)
        for k, ag in enumerate(self.agents):
            ag.y, ag.x = divmod(int(cells[k]), n)

    # -- helpers -------------------------------------------------------------------

    def _add_agent(self) -> ImmuneAgent:
        ag = ImmuneAgent(age=float(self.rng.uniform(0, self.imm_lifespan)), y=0, x=0)
        self.agents.append(ag)
        return ag

    def _random_cell(self) -> tuple[int, int]:
        return divmod(int(self.rng.integers(self.xdim * self.xdim)), self.xdim)

    def _die(self, y: int, x: int) -> None:
        state = self.backend.arrays["state"]
        if state[y, x] == HEALTHY:
            self.healthy_count -= 1
        state[y, x] = DEAD
        self.dead_count += 1

    def _infect(self, y: int, x: int) -> None:
        state = self.backend.arrays["state"]
        if state[y, x] != HEALTHY:
            return
        n = self.xdim
        for dy, dx in _MOORE:
            # one draw per infectious neighbor, only while the cell is healthy
            if (
                state[(y + dy) % n, (x + dx) % n] == INFECTIOUS
                and state[y, x] == HEALTHY
                and self.rng.random() < self.infect_rate / 8
            ):
                state[y, x] = INFECTED
                self.healthy_count -= 1

    def _divide(self, y: int, x: int) -> None:
        arrays = self.backend.arrays
        prob = (1 / self.division_time) * (self.healthy_count / self.dead_count)
        if self.rng.random() < prob:
            arrays["state"][y, x] = HEALTHY
            arrays["age"][y, x] = 0
            self.healthy_count += 1
            self.dead_count -= 1
        self._infect(y, x)

    # -- the three Events of the original -------------------------------------------

    def _cells(self) -> None:
        arrays = self.backend.arrays
        state, age, itime = arrays["state"], arrays["age"], arrays["infected_time"]
        n = self.xdim
        for y in range(n):
            for x in range(n):
                s = state[y, x]
                if s == DEAD:
                    self._divide(y, x)
                elif s == HEALTHY:
                    if age[y, x] > self.cell_lifespan:
                        self._die(y, x)
                    else:
                        self._infect(y, x)
                        age[y, x] += 1
                elif age[y, x] > self.infect_lifespan:
                    self._die(y, x)
                else:
                    if itime[y, x] > self.express_delay:
                        state[y, x] = EXPRESSING
                    if itime[y, x] > self.infect_delay:
                        state[y, x] = INFECTIOUS
                    itime[y, x] += 1
                    age[y, x] += 1

    def _maintenance(self) -> None:
        if len(self.agents) < self.base_imm_cell:
            ag = self._add_agent()
            ag.y, ag.x = self._random_cell()

    def _society(self, t: int) -> None:
        state = self.backend.arrays["state"]
        n = self.xdim
        for ag in list(self.agents):  # agents added in this step act from the next one
            if not ag.alive:
                continue
            if ag.delay > 0:
                if t % (ag.delay * self.flow_rate) == 0:
                    ag.delay -= 1
                continue
            if ag.age > self.imm_lifespan:
                ag.alive = False
                self.agents.remove(ag)
                continue
            if state[ag.y, ag.x] in (EXPRESSING, INFECTIOUS):
                if not ag.mature:
                    ag.mature = True
                else:
                    self._die(ag.y, ag.x)
                    if self.rng.random() < self.recruitment:
                        new = self._add_agent()
                        new.mature = True
                        new.delay = self.recruit_delay
                        new.y, new.x = self._random_cell()
            dy, dx = _MOORE[int(self.rng.integers(len(_MOORE)))]
            ag.y, ag.x = (ag.y + dy) % n, (ag.x + dx) % n
            if t % self.flow_rate == 0:
                ag.age += 1

    def execute(self) -> None:
        t = int(self.env.now())
        if t % self.flow_rate == 0:
            self._cells()
            self._maintenance()
        self._society(t)

    def count(self, state: CellState) -> int:
        """Number of cells in that state."""
        return int((self.backend.arrays["state"] == state).sum())


__all__ = [
    "DEAD",
    "EXPRESSING",
    "HEALTHY",
    "INFECTED",
    "INFECTIOUS",
    "CellState",
    "ImmuneAgent",
    "Influenza",
]
