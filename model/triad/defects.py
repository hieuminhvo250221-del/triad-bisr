"""Physical defect model -> logical fault map.

The array has `words // wpr` physical rows and `bits * wpr` physical columns (column mux of `wpr`
words per row, bit-interleaved as OpenRAM does: physical column = bit * wpr + mux index).  Because
of the interleaving, horizontally adjacent cells belong to different words, a word-line defect
kills `wpr` complete words and a bit-line defect puts one faulty bit in `words // wpr` words.

Mixes taken from the literature were written for a plain rows x columns matrix.  Two readings are
supported: the *physical* one (the mix is applied to the physical array above) and the *logical* one
(one word per row, no column multiplexing; mixes listed in `LOGICAL`).
"""
from __future__ import annotations

import random
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Geometry:
    words: int
    bits: int
    wpr: int = 1  # words per physical row (column-mux ratio)

    @property
    def phys_rows(self) -> int:
        return self.words // self.wpr

    @property
    def phys_cols(self) -> int:
        return self.bits * self.wpr

    def cell(self, prow: int, pcol: int) -> tuple[int, int]:
        """(word address, bit) of a physical cell."""
        return prow * self.wpr + pcol % self.wpr, pcol // self.wpr


# Line faults and clusters of the Oehler mixes: the paper says "several adjacent faulty cells in a
# row or column" and "a cluster fault affecting up to 3x3 cells" without giving a distribution.
# The sizes below are our assumption: line length uniform in [LINE_MIN, LINE_MAX], direction 50/50;
# cluster height and width uniform in 1..3, excluding the single cell.
LINE_MIN, LINE_MAX = 2, 8

# Relative frequency of defect kinds.  Results are reported per mix so the sensitivity is visible.
MIXES: dict[str, dict[str, float]] = {
    "cells": {"cell": 1.0},
    "mixed": {"cell": 0.70, "pair_h": 0.07, "pair_v": 0.07, "cluster": 0.06, "row": 0.05, "col": 0.05},
    "lines": {"cell": 0.50, "row": 0.25, "col": 0.25},
    "kang_dl": {"cell": 0.804, "row": 0.097, "col": 0.097},
    "kang_dh": {"cell": 0.448, "row": 0.278, "col": 0.274},
    "date06": {"cell": 0.40, "pair_h": 0.20, "pair_v": 0.20, "cluster": 0.20},
    "date06_logic": {"cell": 0.40, "pair_h": 0.20, "pair_v": 0.20, "cluster": 0.20},
    "oehler_d1": {"row": 0.10, "col": 0.10, "line": 0.10, "cluster3": 0.05, "cell": 0.65},
    "oehler_d2": {"row": 0.10, "col": 0.10, "line": 0.20, "cluster3": 0.10, "cell": 0.50},
    "oehler_d3": {"row": 0.10, "col": 0.10, "line": 0.40, "cluster3": 0.20, "cell": 0.20},
}

# Mixes applied to the logical word x bit matrix (wpr forced to 1).
LOGICAL = frozenset({"date06_logic"})

# Where each mix comes from and how far it has been checked.  status:
#   own        - chosen by us, no literature source claimed
#   verified   - percentages read from the original paper; anything the paper leaves open is listed
#   unverified - reported by a secondary literature search, original not found: not for headline results
PROVENANCE: dict[str, dict[str, str]] = {
    "cells": {"status": "own", "source": "this work"},
    "mixed": {"status": "own", "source": "this work"},
    "lines": {"status": "own", "source": "this work"},
    "kang_dl": {"status": "unverified", "source": "attributed to the Yonsei BIRA papers by a secondary search; original not located"},
    "kang_dh": {"status": "unverified", "source": "attributed to the Yonsei BIRA papers by a secondary search; original not located"},
    "date06": {"status": "verified",
               "source": "Tseng, Li, Chang, DATE 2006, Case 2 (40/20/20/20), read from the paper; "
                         "applied here to the physical array, so a horizontal pair lands in two words"},
    "date06_logic": {"status": "verified",
                     "source": "Tseng, Li, Chang, DATE 2006, Case 2 (40/20/20/20), read from the paper; "
                               "applied to the word x bit matrix as in the paper (row twin-bit = two adjacent bits of one word)"},
    "oehler_d1": {"status": "verified",
                  "source": "Oehler, Hellebrand, Wunderlich, ETS 2007, Table 1, d1; line length and cluster shape are our assumption"},
    "oehler_d2": {"status": "verified",
                  "source": "Oehler, Hellebrand, Wunderlich, ETS 2007, Table 1, d2; line length and cluster shape are our assumption"},
    "oehler_d3": {"status": "verified",
                  "source": "Oehler, Hellebrand, Wunderlich, ETS 2007, Table 1, d3; line length and cluster shape are our assumption"},
}
assert set(PROVENANCE) == set(MIXES)


def sample(rng: random.Random, geom: Geometry, n_defects: int, mix: dict[str, float]) -> dict[int, int]:
    faults: dict[int, int] = {}
    rows, cols = geom.phys_rows, geom.phys_cols

    def hit(pr: int, pc: int) -> None:
        if 0 <= pr < rows and 0 <= pc < cols:
            word, bit = geom.cell(pr, pc)
            faults[word] = faults.get(word, 0) | 1 << bit

    kinds = list(mix)
    for kind in rng.choices(kinds, [mix[k] for k in kinds], k=n_defects):
        pr, pc = rng.randrange(rows), rng.randrange(cols)
        if kind == "cell":
            hit(pr, pc)
        elif kind == "pair_h":
            hit(pr, pc), hit(pr, pc + 1)
        elif kind == "pair_v":
            hit(pr, pc), hit(pr + 1, pc)
        elif kind == "cluster":
            for dr in (0, 1):
                for dc in (0, 1):
                    hit(pr + dr, pc + dc)
        elif kind == "row":
            for c in range(cols):
                hit(pr, c)
        elif kind == "col":
            for r in range(rows):
                hit(r, pc)
        elif kind == "line":
            length = rng.randint(LINE_MIN, LINE_MAX)
            horizontal = rng.random() < 0.5
            for i in range(length):
                hit(pr, pc + i) if horizontal else hit(pr + i, pc)
        elif kind == "cluster3":
            h, w = 1, 1
            while h == 1 and w == 1:
                h, w = rng.randint(1, 3), rng.randint(1, 3)
            for dr in range(h):
                for dc in range(w):
                    hit(pr + dr, pc + dc)
        else:
            raise ValueError(f"unknown defect kind {kind!r}")
    return faults


def sample_mix(rng: random.Random, geom: Geometry, n_defects: int, mix_name: str) -> dict[int, int]:
    """`sample` for a named mix, switching to the logical matrix for the mixes in `LOGICAL`."""
    if mix_name in LOGICAL:
        geom = replace(geom, wpr=1)
    return sample(rng, geom, n_defects, MIXES[mix_name])
