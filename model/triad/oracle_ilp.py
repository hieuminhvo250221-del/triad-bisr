"""Independent reference for the tri-resource repair problem: an integer linear programme.

This module shares no algorithmic code with the search solver (`solver`), the column enumeration
(`colenum`), the partition dynamic programme (`partitioned`) or the brute-force references; it only
uses the problem data types.  It is solved with HiGHS through `scipy.optimize.milp`.

Variables (all binary), for a fault map with faulty words w and partitions p:
    x[w]    word w is replaced by a spare word
    y[p,c]  column c is replaced by a spare column in partition p (only columns faulty in p)
    e[w]    word w relies on ECC for one remaining hard fault
Constraints:
    sum_w x[w] <= R;   sum_c y[p,c] <= S for every p;   sum_w e[w] <= K
    for every faulty word w with fault columns F:  |F| - sum_{c in F} y[p(w),c] <= 1 + (|F| - 1) x[w]
        (a word that is not replaced keeps at most one fault)
    for every fault (w, c):  x[w] + y[p(w),c] + e[w] >= 1
        (a fault that stays in a word that is not replaced makes the word ECC-reliant)
Objective: lexicographic (ECC words, spares) or (spares, ECC words), encoded with a big weight.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from .core import FaultMap, Policy, Resources


@dataclass(frozen=True)
class IlpSolution:
    rows: frozenset[int]
    cols: tuple[frozenset[int], ...]  # one column set per partition
    ecc_words: int

    @property
    def spares(self) -> int:
        return len(self.rows) + sum(len(c) for c in self.cols)

    def objective(self, policy: Policy) -> tuple[int, int]:
        if policy is Policy.RELIABILITY_FIRST:
            return (self.ecc_words, self.spares)
        return (self.spares, self.ecc_words)


def solve_ilp(faults: FaultMap, res: Resources, policy: Policy = Policy.RELIABILITY_FIRST,
              n_words: Optional[int] = None, parts: int = 1) -> Optional[IlpSolution]:
    """Optimal repair, or None if none exists.  `parts` > 1 needs `n_words` (partition size = n_words / parts)."""
    words = sorted(w for w, m in faults.items() if m)
    empty = IlpSolution(frozenset(), tuple(frozenset() for _ in range(parts)), 0)
    if not words:
        return empty
    size = (n_words // parts) if parts > 1 else None
    part_of = {w: (w // size if size else 0) for w in words}
    bits = {w: [c for c in range(faults[w].bit_length()) if faults[w] >> c & 1] for w in words}
    ykeys = sorted({(part_of[w], c) for w in words for c in bits[w]})
    nx, ny = len(words), len(ykeys)
    xi = {w: i for i, w in enumerate(words)}
    yi = {k: nx + i for i, k in enumerate(ykeys)}
    ei = {w: nx + ny + i for i, w in enumerate(words)}
    n = 2 * nx + ny

    rows, lo, hi = [], [], []

    def add(coeffs: dict[int, float], lb: float, ub: float) -> None:
        r = np.zeros(n)
        for j, v in coeffs.items():
            r[j] = v
        rows.append(r)
        lo.append(lb)
        hi.append(ub)

    add({xi[w]: 1 for w in words}, 0, res.rows)
    for p in range(parts):
        cols = {yi[k]: 1 for k in ykeys if k[0] == p}
        if cols:
            add(cols, 0, res.cols)
    add({ei[w]: 1 for w in words}, 0, min(res.ecc_budget, nx))
    for w in words:
        d = len(bits[w])
        coeffs = {yi[(part_of[w], c)]: -1.0 for c in bits[w]}
        coeffs[xi[w]] = -(d - 1.0)
        add(coeffs, -np.inf, 1.0 - d)
        for c in bits[w]:
            add({xi[w]: 1, yi[(part_of[w], c)]: 1, ei[w]: 1}, 1, np.inf)

    cost = np.zeros(n)
    spare_idx = list(xi.values()) + list(yi.values())
    if policy is Policy.RELIABILITY_FIRST:
        cost[spare_idx] = 1.0
        cost[list(ei.values())] = len(spare_idx) + 1.0
    else:
        cost[spare_idx] = nx + 1.0
        cost[list(ei.values())] = 1.0
    out = milp(cost, constraints=LinearConstraint(np.array(rows), np.array(lo), np.array(hi)),
               integrality=np.ones(n), bounds=Bounds(0, 1))
    if out.status == 2:  # infeasible
        return None
    if out.status != 0:
        raise RuntimeError(f"milp failed: {out.message}")
    x = np.rint(out.x).astype(int)
    rows_sel = frozenset(w for w in words if x[xi[w]])
    cols_sel = tuple(frozenset(c for (p, c) in ykeys if p == q and x[yi[(p, c)]]) for q in range(parts))
    ecc = int(sum(x[ei[w]] for w in words))
    return IlpSolution(rows_sel, cols_sel, ecc)
