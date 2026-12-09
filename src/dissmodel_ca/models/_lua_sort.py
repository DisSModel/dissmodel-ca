"""
``table.sort`` of Lua 5.3, to reproduce the order TerraME gives to equal
elements.

TerraME 2.0.1 runs Lua 5.3. Its ``table.sort`` (``ltablib.c``: ``auxsort`` and
``partition``) is not stable, so equal elements end in an order that depends
on the algorithm. It starts without randomized pivots and only randomizes
after a badly imbalanced partition; :func:`lua53_sort` follows the same
steps and raises if that ever happens, since the random pivot cannot be
reproduced. Lua is distributed under the MIT license.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TypeVar

T = TypeVar("T")

_RANLIMIT = 100


def lua53_sort(items: Sequence[T], lt: Callable[[T, T], bool]) -> list[T]:
    """The order ``table.sort(items, lt)`` of Lua 5.3 produces."""
    a: list = [None, *items]  # 1-indexed, as in Lua

    def partition(lo: int, up: int) -> int:
        pivot = a[up - 1]
        i, j = lo, up - 1
        while True:
            i += 1
            while lt(a[i], pivot):
                if i == up - 1:
                    raise ValueError("invalid order function for sorting")
                i += 1
            j -= 1
            while lt(pivot, a[j]):
                if j < i:
                    raise ValueError("invalid order function for sorting")
                j -= 1
            if j < i:
                a[up - 1], a[i] = a[i], a[up - 1]
                return i
            a[i], a[j] = a[j], a[i]

    def auxsort(lo: int, up: int) -> None:
        while lo < up:
            if lt(a[up], a[lo]):
                a[lo], a[up] = a[up], a[lo]
            if up - lo == 1:
                break
            p = (lo + up) // 2  # rnd == 0: Lua takes the middle element
            if lt(a[p], a[lo]):
                a[p], a[lo] = a[lo], a[p]
            elif lt(a[up], a[p]):
                a[p], a[up] = a[up], a[p]
            if up - lo == 2:
                break
            a[p], a[up - 1] = a[up - 1], a[p]
            p = partition(lo, up)
            if p - lo < up - p:
                auxsort(lo, p - 1)
                n = p - lo
                lo = p + 1
            else:
                auxsort(p + 1, up)
                n = up - p
                up = p - 1
            if (up - lo) // 128 > n and up - lo >= _RANLIMIT:
                raise RuntimeError(
                    "Lua would randomize the pivot here; the order cannot be reproduced"
                )

    auxsort(1, len(a) - 1)
    return a[1:]
