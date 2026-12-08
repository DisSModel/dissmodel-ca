"""
Daisyworld as a cellular automaton: black and white daisies heat or cool
the soil, and grow where the soil is warm enough.

Port of ``DaisyWorld`` from TerraME's ``ca`` package (version 0.5.9,
``lua/DaisyWorld.lua``). Not to be confused with the system dynamics
Daisyworld of ``sysdyn``.

Space and neighborhood
----------------------
A 50 x 50 grid, Von Neumann neighborhood with wrap. Each step every cell
reads only the state of the previous step (TerraME's ``past``).

Each cell, each step, as in the original
----------------------------------------
1. If it had a daisy, its age (``lifeSpan``) grows by one.
2. If its age in the previous step was ``life_span`` (5) or more, the daisy
   dies: the cell becomes empty with age 0.
3. Soil heat: the cell's own heat changes with its daisy (white:
   ``h - h * 0.2``, black: ``h + h * 0.7``, empty: ``h``); the new heat is
   the mean of that and the mean heat of the four neighbors, kept in
   [0, 100].
4. If the cell was empty and its heat was strictly between 40 and 70, a
   daisy is born with probability ``(100 - |50 - heat|) / 100``: the colour
   that is most common among the four neighbors, a coin toss on a tie, or
   none if no neighbor has a daisy. The new daisy has age 0.

Initial state: soil heat 50; each cell empty with probability 0.7, white
with 0.18 and black with the rest (0.12); age an integer drawn from 0 to 4.

Note on TerraME's random numbers
--------------------------------
The original creates ``Random{seed = 1}`` in its ``init``. In TerraME 2.0.1
that call replaces the generator shared by the whole simulation (``Random``
is one generator, ``lua/Random.lua``), so every run of ``DaisyWorld`` uses
seed 1, whatever seed was set before: all runs are the same. This port uses
its own ``seed``; compare it with TerraME by distribution, knowing that the
TerraME side is a single run.

Defaults: ``dim = 50``, ``life_span = 5``, ``finalTime = 200``.
"""
from __future__ import annotations

from enum import IntEnum

import numpy as np
from dissmodel.core import Model
from dissmodel.geo.raster.backend import RasterBackend


class Daisy(IntEnum):
    """Contents of a cell (TerraME's ``"empty"``, ``"white"``, ``"black"``)."""

    EMPTY = 0
    WHITE = 1
    BLACK = 2


EMPTY, WHITE, BLACK = Daisy.EMPTY, Daisy.WHITE, Daisy.BLACK


class DaisyWorld(Model):
    """
    Parameters (``setup``)
    ----------------------
    backend : RasterBackend, optional
        Where the bands ``daisy``, ``life_span`` and ``soil_heat`` live.
        Created (``dim`` x ``dim``) and filled at random when omitted.
    dim : int
        Width and height when ``backend`` is omitted. Default 50.
    life_span : int
        Age at which a daisy dies. Default 5.
    temperature : (float, float)
        Range of the soil heat. Default (0, 100).
    albedo_white, albedo_black : float
        Defaults 0.2 and 0.7.
    reproduce_min, reproduce_max, reproduce_perfect : float
        Defaults 40, 70 and 50.
    proportion_empty, proportion_white : float
        Initial proportions. Defaults 0.7 and 0.18 (black is the rest).
    seed : int
        Seed of the initial state and of the births. Default 42.
    """

    def setup(
        self,
        backend: RasterBackend | None = None,
        dim: int = 50,
        life_span: int = 5,
        temperature: tuple[float, float] = (0.0, 100.0),
        albedo_white: float = 0.2,
        albedo_black: float = 0.7,
        reproduce_min: float = 40.0,
        reproduce_max: float = 70.0,
        reproduce_perfect: float = 50.0,
        proportion_empty: float = 0.7,
        proportion_white: float = 0.6 * 0.3,
        seed: int = 42,
    ) -> None:
        self.life_span = life_span
        self.temperature = temperature
        self.albedo_white = albedo_white
        self.albedo_black = albedo_black
        self.reproduce_min = reproduce_min
        self.reproduce_max = reproduce_max
        self.reproduce_perfect = reproduce_perfect
        self.proportion_empty = proportion_empty
        self.proportion_white = proportion_white
        self.rng = np.random.default_rng(seed)
        if backend is None:
            backend = RasterBackend(shape=(dim, dim))
        self.backend = backend
        self.shape = backend.shape
        if "daisy" not in backend.arrays:
            self.initialize()

    def initialize(self) -> None:
        """Draw the initial daisies and ages; soil heat 50 everywhere."""
        u = self.rng.random(self.shape)
        e, w = self.proportion_empty, self.proportion_white
        daisy = np.where(u < e, EMPTY, np.where(u < e + w, WHITE, BLACK)).astype(np.int8)
        self.backend.set("daisy", daisy)
        self.backend.set("life_span", self.rng.integers(0, 4, self.shape, endpoint=True).astype(np.int64))
        self.backend.set("soil_heat", np.full(self.shape, 50.0))

    def execute(self) -> None:
        arrays = self.backend.arrays
        p_daisy = arrays["daisy"].copy()
        p_span = arrays["life_span"].copy()
        p_heat = arrays["soil_heat"].copy()

        # Ages and deaths (vectorized: each cell reads only its own past).
        span = p_span + (p_daisy != EMPTY)
        dies = p_span >= self.life_span
        daisy = np.where(dies, EMPTY, p_daisy).astype(np.int8)
        span = np.where(dies, 0, span)

        # Soil heat: own heat changed by the daisy, averaged with the neighbors'.
        own = np.where(p_daisy == WHITE, p_heat - p_heat * self.albedo_white,
                       np.where(p_daisy == BLACK, p_heat + p_heat * self.albedo_black, p_heat))
        neigh = (np.roll(p_heat, 1, 0) + np.roll(p_heat, 1, 1)
                 + np.roll(p_heat, -1, 1) + np.roll(p_heat, -1, 0))
        heat = np.clip((own + neigh / 4) / 2, *self.temperature)

        # Births, cell by cell in row order (they draw random numbers).
        black_n = sum(np.roll(p_daisy == BLACK, s, a) for s, a in ((1, 0), (1, 1), (-1, 1), (-1, 0)))
        white_n = sum(np.roll(p_daisy == WHITE, s, a) for s, a in ((1, 0), (1, 1), (-1, 1), (-1, 0)))
        candidates = (p_daisy == EMPTY) & (p_heat > self.reproduce_min) & (p_heat < self.reproduce_max)
        for y, x in zip(*np.nonzero(candidates), strict=True):
            prob = 100 - abs(self.reproduce_perfect - p_heat[y, x])
            if self.rng.random() * 100 < prob:
                span[y, x] = 0
                w, b = white_n[y, x], black_n[y, x]
                if w > b:
                    daisy[y, x] = WHITE
                elif w < b:
                    daisy[y, x] = BLACK
                elif w > 0:
                    daisy[y, x] = WHITE if self.rng.random() < 0.5 else BLACK

        arrays["daisy"] = daisy
        arrays["life_span"] = span
        arrays["soil_heat"] = heat

    def count(self, daisy: Daisy) -> int:
        """Number of cells with that content."""
        return int((self.backend.arrays["daisy"] == daisy).sum())


__all__ = ["BLACK", "EMPTY", "WHITE", "Daisy", "DaisyWorld"]
