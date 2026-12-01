#!/usr/bin/env python3
"""tools/site_playground_vectors.py - random instances with answers from the Python solvers, for the cross-check of the
TypeScript solver of the website playground (site/scripts/check_solver.mjs).

    PYTHONPATH=model python tools/site_playground_vectors.py [instances] [seed]

8 x 8 memory, 0..10 faulty cells (sometimes a whole word line or a column), R 0..3, S 0..2, K in {0, 1, 2, 4, 8},
P in {1, 2}.  For every instance: repairable and minimum E from `solve` / `solve_partitioned`, the same from
`brute_force` / `brute_force_part` (the script aborts if they differ), the number of candidate repairs, and for P = 1 the
ECC-word counts of `greedy_joint` and `ecc_first` (null = fails).  Writes site/src/data/generated/playground_vectors.json.
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "model"))
sys.path.insert(0, str(ROOT / "tools"))

from triad.baselines import ecc_first, greedy_joint  # noqa: E402
from triad.core import Policy, Resources, brute_force  # noqa: E402
from triad.partitioned import brute_force_part, solve_partitioned  # noqa: E402
from triad.solver import solve  # noqa: E402
from site_cases import n_candidates  # noqa: E402

OUT = ROOT / "site" / "src" / "data" / "generated" / "playground_vectors.json"
WORDS, BITS = 8, 8


def instance(rng: random.Random) -> tuple[dict[int, int], int, int, int, int]:
    faults: dict[int, int] = {}
    for _ in range(rng.randint(0, 10)):
        w, b = rng.randrange(WORDS), rng.randrange(BITS)
        faults[w] = faults.get(w, 0) | 1 << b
    line = rng.random()
    if line < 0.12:
        faults[rng.randrange(WORDS)] = 0xFF
    elif line < 0.24:
        c = rng.randrange(BITS)
        for w in rng.sample(range(WORDS), rng.randint(3, 6)):
            faults[w] = faults.get(w, 0) | 1 << c
    return faults, rng.randint(0, 3), rng.randint(0, 2), rng.choice((0, 1, 2, 4, 8)), rng.choice((1, 2))


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 20261210
    rng = random.Random(seed)
    vecs = []
    for i in range(n):
        faults, R, S, K, P = instance(rng)
        res = Resources(R, S, K)
        if P == 1:
            sol, bf = solve(faults, res), brute_force(faults, res, Policy.RELIABILITY_FIRST)
            g, e = greedy_joint(faults, res), ecc_first(faults, res, "exact", False)
            base = {"greedy": None if g is None else g.ecc_words, "ecc_first": None if e is None else e.ecc_words}
        else:
            sol = solve_partitioned(faults, res, WORDS, P)
            bf = brute_force_part(faults, res, WORDS, P, Policy.RELIABILITY_FIRST)
            base = None
        assert (sol is None) == (bf is None) and (sol is None or sol.ecc_words == bf.ecc_words), (faults, R, S, K, P)
        vecs.append(dict(faults=[faults.get(w, 0) for w in range(WORDS)], R=R, S=S, K=K, P=P,
                         repairable=sol is not None, ecc=None if sol is None else sol.ecc_words,
                         bf_repairable=bf is not None, bf_ecc=None if bf is None else bf.ecc_words,
                         candidates=n_candidates(faults, R, S, P), baselines=base))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"seed": seed, "count": n, "vectors": vecs}, separators=(",", ":")) + "\n", encoding="utf-8")
    rep = sum(v["repairable"] for v in vecs)
    print(f"wrote {OUT.relative_to(ROOT)}: {n} instances ({rep} repairable), seed {seed}")


if __name__ == "__main__":
    main()
