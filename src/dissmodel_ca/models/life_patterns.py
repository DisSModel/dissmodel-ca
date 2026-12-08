"""
The Game of Life patterns of TerraME's ``ca`` package.

Port of ``getLife`` and ``insertPattern`` (``lua/LifePatterns.lua`` of
``ca`` 0.5.9) and of the way ``Life`` uses them: the pattern is centered in a
``dim`` x ``dim`` grid of dead cells, at ``x0 = floor(dim/2 - width/2)``,
``y0 = floor(dim/2 - height/2)``, and the neighborhood wraps around the
edges.

:data:`TERRAME_LIFE_PATTERNS` holds the shapes of the 13 files
``data/*.life`` of ``ca`` 0.5.9, transcribed with their bounding boxes
(``X`` alive, space dead): the box decides where a pattern is centered, so
the blank rows and columns are part of the pattern. Not to be confused with
:data:`dissmodel_ca.models.game_of_life.PATTERNS`, this package's own set,
placed at random positions.
"""
from __future__ import annotations

import math

import numpy as np

#: Shapes of ``ca`` 0.5.9 ``data/<name>.life``, one string per row.
TERRAME_LIFE_PATTERNS: dict[str, list[str]] = {
    "25P3H1": [
        "        XX X     ",
        "     XX X XX XXX ",
        "  XXXX  XX      X",
        " X    X   X   XX ",
        "  XX             ",
    ],
    "blocker": [
        "       X X ",
        "      X    ",
        " XX  X    X",
        " XX X  X XX",
        "     XX    ",
    ],
    "boatTie": [
        "  X    ",
        " X X   ",
        "  XX   ",
        "    XX ",
        "    X X",
        "     X ",
    ],
    "bookend": [
        "  XX",
        "X  X",
        "XXX ",
    ],
    "dinnerTable": [
        "  X           ",
        "  XXX       XX",
        "     X      X ",
        "    XX    X X ",
        "          XX  ",
        "              ",
        "      XXX     ",
        "      XXX     ",
        "   XX         ",
        "  X X    XX   ",
        "  X      X    ",
        " XX       XXX ",
        "            X ",
    ],
    "figureEight": [
        " XX    ",
        " XX X  ",
        "     X ",
        "  X    ",
        "   X XX",
        "     XX",
    ],
    "glider": [
        "  X",
        "X X",
        " XX",
    ],
    "heavySpaceship": [
        "  XXX",
        " X  X",
        "    X",
        "X   X",
        "X   X",
        "    X",
        " X X ",
    ],
    "octagon": [
        "   XX   ",
        "  X  X  ",
        " X    X ",
        "X      X",
        "X      X",
        " X    X ",
        "  X  X  ",
        "   XX   ",
    ],
    "pentaDecathlon": [
        "  X    X  ",
        "XX XXXX XX",
        "  X    X  ",
    ],
    "pulsar": [
        "  XXX   XXX  ",
        "             ",
        "X    X X    X",
        "X    X X    X",
        "X    X X    X",
        "  XXX   XXX  ",
        "             ",
        "  XXX   XXX  ",
        "X    X X    X",
        "X    X X    X",
        "X    X X    X",
        "             ",
        "  XXX   XXX  ",
    ],
    "rabbits": [
        "X   XXX",
        "XXX  X ",
        " X     ",
    ],
    "rPentomino": [
        " XX",
        "XX ",
        " X ",
    ],
}


def life_pattern(name: str | list[str]) -> np.ndarray:
    """
    ``(height, width)`` array of a pattern, 1 alive and 0 dead (TerraME ``getLife``).

    ``name`` is a key of :data:`TERRAME_LIFE_PATTERNS` or the rows themselves.
    """
    lines = TERRAME_LIFE_PATTERNS[name] if isinstance(name, str) else name
    width = len(lines[0])
    for y, line in enumerate(lines, start=1):
        if len(line) != width:
            raise ValueError(
                f"Line {y} does not have the same length ({len(line)}) "
                f"of the first line ({width})."
            )
        bad = set(line) - {"X", " "}
        if bad:
            raise ValueError(f"Invalid character {min(bad)!r} in line {y}.")
    return np.array([[ch == "X" for ch in line] for line in lines], dtype=np.int8)


def insert_pattern(grid: np.ndarray, pattern: np.ndarray, x0: int, y0: int) -> np.ndarray:
    """Copy ``pattern`` into ``grid`` with its corner at column ``x0``, row ``y0`` (TerraME ``insertPattern``)."""
    h, w = pattern.shape
    grid[y0:y0 + h, x0:x0 + w] = pattern
    return grid


def life_grid(dim: int, name: str | list[str]) -> np.ndarray:
    """
    Initial state of TerraME's ``Life{dim = dim, pattern = name}``.

    A ``dim`` x ``dim`` grid of dead cells (0) with the pattern centered as
    in ``Life.lua``. Raises ``ValueError`` when the pattern does not fit, as
    the original does.
    """
    pattern = life_pattern(name)
    h, w = pattern.shape
    if dim < w:
        raise ValueError(f"CellularSpace should have dim at least {w}.")
    if dim < h:
        raise ValueError(f"CellularSpace should have dim at least {h}.")
    x0 = math.floor(dim / 2 - w / 2)
    y0 = math.floor(dim / 2 - h / 2)
    return insert_pattern(np.zeros((dim, dim), dtype=np.int8), pattern, x0, y0)


__all__ = ["TERRAME_LIFE_PATTERNS", "insert_pattern", "life_grid", "life_pattern"]
