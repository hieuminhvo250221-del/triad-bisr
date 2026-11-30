#!/usr/bin/env python3
"""tools/site_cases.py - worked examples of the allocation problem for the website (8 words x 8 bits).

Each case is solved by a small traced solver written here (must-repair rules, fault-store bound, enumeration of
column sets, buy-back, dynamic programme over two partitions) and then CHECKED against the project's solvers
(`triad.solver.solve`, `triad.partitioned.solve_partitioned`) and against exhaustive search
(`triad.core.brute_force`, `triad.partitioned.brute_force_part`).  A disagreement aborts the build.

    PYTHONPATH=model python tools/site_cases.py          # writes site/src/data/generated/cases.json
"""
from __future__ import annotations

import json
import sys
from itertools import combinations
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "model"))
sys.path.insert(0, str(ROOT / "tools"))

from triad import hwmodel  # noqa: E402
from triad.baselines import ecc_first, greedy_joint  # noqa: E402
from triad.core import Policy, Resources, brute_force  # noqa: E402
from triad.partitioned import brute_force_part, solve_partitioned  # noqa: E402
from triad.solver import solve  # noqa: E402
from site_cases_text import CASES  # noqa: E402

OUT = ROOT / "site" / "src" / "data" / "generated" / "cases.json"
WORDS, BITS = 8, 8
BIG = 1 << 20


def mask(bits) -> int:
    return sum(1 << b for b in bits)


def bits_of(m: int) -> list[int]:
    return [b for b in range(m.bit_length()) if m >> b & 1]


def enumerate_sets(live: dict[int, int], rows: int, cols: int) -> list[dict]:
    """Theorem 7: every column set of at most `cols` faulty columns; conflict words must take spare words."""
    union = 0
    for m in live.values():
        union |= m
    out = []
    for n in range(cols + 1):
        for ys in combinations(bits_of(union), n):
            keep = ~mask(ys)
            conflict = sorted(w for w, m in live.items() if (m & keep) & ((m & keep) - 1))
            single = sorted(w for w, m in live.items() if (m & keep) and not (m & keep) & ((m & keep) - 1))
            row = dict(cols=list(ys), conflict=conflict, single=single, feasible=len(conflict) <= rows)
            if row["feasible"]:
                free = rows - len(conflict)
                row["bought"] = single[:free]          # buy-back: one spare word per single-fault word
                row["ecc"] = max(0, len(single) - free)
            out.append(row)
    return out


def best_of(sets: list[dict]) -> dict | None:
    ok = [s for s in sets if s["feasible"]]
    if not ok:
        return None
    return min(ok, key=lambda s: (s["ecc"], len(s["conflict"]) + len(s["bought"]) + len(s["cols"])))


def trace_plain(faults: dict[int, int], R: int, S: int, K: int) -> tuple[list[dict], dict]:
    steps: list[dict] = []
    live = {w: m for w, m in faults.items() if m}
    X: list[int] = []
    Y: list[int] = []
    eps = 1 if K > 0 else 0
    changed = True
    while changed:
        changed = False
        s_left = S - len(Y)
        for w in sorted(live):
            if bin(live[w]).count("1") > s_left + eps:
                steps.append(dict(kind="must_word", word=w, deg=bin(live[w]).count("1"), limit=s_left + eps))
                X.append(w)
                del live[w]
                changed = True
        r_left = R - len(X)
        if r_left < 0:
            steps.append(dict(kind="reject", why="words", need=len(X), have=R))
            return steps, dict(repairable=False)
        count: dict[int, int] = {}
        for m in live.values():
            for b in bits_of(m):
                count[b] = count.get(b, 0) + 1
        forced = sorted(b for b, n in count.items() if n > r_left + K)
        for b in forced:
            steps.append(dict(kind="must_col", col=b, count=count[b], limit=r_left + K))
            Y.append(b)
        if forced:
            live = {w: m & ~mask(forced) for w, m in live.items() if m & ~mask(forced)}
            changed = True
        if len(Y) > S:
            steps.append(dict(kind="reject", why="cols", need=len(Y), have=S))
            return steps, dict(repairable=False)
    r_left, s_left = R - len(X), S - len(Y)
    bound = r_left + s_left * (r_left + K) + K
    steps.append(dict(kind="kernel", words=sorted(live), r_left=r_left, s_left=s_left, bound=bound))
    if len(live) > bound:
        steps.append(dict(kind="reject", why="bound", need=len(live), have=bound))
        return steps, dict(repairable=False)
    sets = enumerate_sets(live, r_left, s_left)
    best = best_of(sets)
    steps.append(dict(kind="enum", sets=sets, best=sets.index(best) if best else None))
    if best is None:
        steps.append(dict(kind="reject", why="conflict", need=min(len(s["conflict"]) for s in sets), have=r_left))
        return steps, dict(repairable=False)
    ok = best["ecc"] <= K
    steps.append(dict(kind="budget", ecc=best["ecc"], K=K, ok=ok))
    res = dict(repairable=ok, ecc=best["ecc"], words=sorted(X + best["conflict"] + best["bought"]),
               cols=sorted(Y + best["cols"]), ecc_words=best["single"][len(best["bought"]):])
    return steps, res


def trace_parts(faults: dict[int, int], R: int, S: int, K: int, P: int) -> tuple[list[dict], dict]:
    size = WORDS // P
    steps: list[dict] = []
    tables = []
    for p in range(P):
        live = {w: m for w, m in faults.items() if m and w // size == p}
        e, pick = [], []
        for q in range(R + 1):
            b = best_of(enumerate_sets(live, q, S))
            e.append(BIG if b is None else b["ecc"])
            pick.append(b)
        tables.append((live, e, pick))
        steps.append(dict(kind="part", part=p, words=[p * size, p * size + size - 1],
                          e=[None if v >= BIG else v for v in e]))
    best = [0] * (R + 1)
    choice = []
    for _, e, _ in tables:   # dynamic programme: best[r] = min over q of best[r - q] + e_p(q)
        new, arg = [], []
        for r in range(R + 1):
            v, a = min((min(BIG, best[r - q] + e[q]), q) for q in range(r + 1))
            new.append(v)
            arg.append(a)
        best = new
        choice.append(arg)
        steps.append(dict(kind="dp", after=len(choice) - 1, best=[None if v >= BIG else v for v in best]))
    total = best[R]
    ok = total <= K
    steps.append(dict(kind="budget", ecc=None if total >= BIG else total, K=K, ok=ok))
    if not ok:
        return steps, dict(repairable=False)
    r, words, cols, eccw = R, [], [None] * P, []
    for p in range(P - 1, -1, -1):
        q = choice[p][r]
        r -= q
        b = tables[p][2][q]
        words += b["conflict"] + b["bought"]
        cols[p] = b["cols"]
        eccw += b["single"][len(b["bought"]):]
        steps.append(dict(kind="alloc", part=p, q=q, cols=b["cols"], words=b["conflict"] + b["bought"]))
    return steps, dict(repairable=True, ecc=total, words=sorted(words), cols=cols, ecc_words=sorted(eccw))



def n_candidates(faults: dict[int, int], R: int, S: int, P: int) -> int:
    size = WORDS // P
    words = [w for w, m in faults.items() if m]
    total_cols = 1
    for p in range(P):
        union = 0
        for w in words:
            if w // size == p:
                union |= faults[w]
        k = bin(union).count("1")
        total_cols *= sum(comb(k, i) for i in range(min(S, k) + 1))
    return sum(comb(len(words), i) for i in range(min(R, len(words)) + 1)) * total_cols


def build(case: tuple) -> dict:
    cid, group, R, S, K, P, fl, ten, tvi, pen, pvi = case
    faults = {w: mask(bs) for w, bs in fl.items()}
    res = Resources(R, S, K)
    if P == 1:
        steps, out = trace_plain(faults, R, S, K)
        ref, bf = solve(faults, res), brute_force(faults, res, Policy.RELIABILITY_FIRST)
    else:
        steps, out = trace_parts(faults, R, S, K, P)
        ref = solve_partitioned(faults, res, WORDS, P)
        bf = brute_force_part(faults, res, WORDS, P, Policy.RELIABILITY_FIRST)
    assert (ref is not None) == (bf is not None) == out["repairable"], (cid, ref, bf, out)
    if out["repairable"]:
        assert ref.ecc_words == bf.ecc_words == out["ecc"], (cid, ref, bf, out)
    base = {}
    if P == 1:
        for name, sol in (("greedy", greedy_joint(faults, res)), ("ecc_first", ecc_first(faults, res, "exact", False))):
            base[name] = None if sol is None else sol.ecc_words
    return dict(id=cid, group=group, R=R, S=S, K=K, P=P, words=WORDS, bits=BITS,
                faults=sorted([w, b] for w, bs in fl.items() for b in bs),
                title={"en": ten, "vi": tvi}, point={"en": pen, "vi": pvi}, steps=steps, result=out,
                baselines=base, exhaustive=n_candidates(faults, R, S, P))


def bad_spare() -> dict:
    """A faulty cell in a spare column, on the hardware model (8 code bits + 2 spare columns, one partition)."""
    cfg = hwmodel.HwConfig(words=WORDS, code_bits=BITS, pbits=0, rows=1)
    raw = {2: 1 << 3 | 1 << BITS, 5: 1 << 3}   # column 3 fails in words 2 and 5; spare column 0 fails in word 2
    res = hwmodel.allocate(raw, cfg, 0)
    assert res.repairable and hwmodel.check(raw, cfg, 0, res), res
    return dict(raw=sorted([w, b] for w, m in raw.items() for b in range(BITS + 2) if m >> b & 1),
                steer=list(res.steer[0]), spare_words=sorted(res.spare_words), ecc=res.ecc_words, K=0, R=1)


def main() -> None:
    cases = [build(c) for c in CASES]
    assert len({c["id"] for c in cases}) == len(cases)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"cases": cases, "bad_spare": bad_spare()}, indent=1, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    for c in cases:
        r = c["result"]
        print(f"{c['id']:16s} R{c['R']} S{c['S']} K{c['K']} P{c['P']}  "
              f"{'repairable E=' + str(r['ecc']) if r['repairable'] else 'rejected':16s} {[s['kind'] for s in c['steps']]} "
              f"base={c['baselines']} bf={c['exhaustive']}")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
