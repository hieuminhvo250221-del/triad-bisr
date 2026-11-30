"""Absolute yield at low defect densities, from the stored Monte Carlo repair rates (no new simulation).

    python model/analysis/yield_density.py results build/export/explore

Y(lam) = sum_n P(n; lam) * repair_rate(n), with n = defects per memory, P Poisson or negative binomial
(clustering parameter alpha = 2), lam = mean number of defects per memory.  Without repair a memory is good
only with zero defects: Y0 = P(0; lam).  A chip with M such memories is good when all are: Y**M.
lam is a swept parameter: no defect density of a real process is assumed.  Repair rates beyond the largest
simulated defect count are taken as zero, and the probability mass there is reported (`tail`).
Sources: results/protocol/raw/protocol_<mix>.csv (256 x 30, 1..30 defects) and
results/protocol_large/protocol_large_<mix>.csv (4096 x 39, 2..32 defects, even counts; odd counts interpolated).
"""
from __future__ import annotations

import csv
import sys
from math import exp, lgamma, log
from pathlib import Path

LAMS = (0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1.0, 2.0, 3.0)
MEMS = (16, 64, 256)
MIXES = ("oehler_d2", "date06_logic", "mixed")
ALGOS = ("exact_2d", "triad_rel", "triad_p4", "triad_p16", "triad_p64")
ALPHA = 2.0


def pmf(n: int, lam: float, alpha: float | None) -> float:
    if alpha is None:
        return exp(-lam + n * log(lam) - lgamma(n + 1))
    p = alpha / (alpha + lam)
    return exp(lgamma(n + alpha) - lgamma(alpha) - lgamma(n + 1) + alpha * log(p) + n * log(1 - p))


def rates(rows: list[dict]) -> list[float]:
    """Repair rate for n = 0 .. max simulated defects; missing counts are interpolated linearly."""
    pts = {0: 1.0}
    for r in rows:
        pts[int(r["defects"])] = int(r["repaired"]) / int(r["trials"])
    top = max(pts)
    out = []
    for n in range(top + 1):
        if n in pts:
            out.append(pts[n])
        else:
            lo = max(k for k in pts if k < n)
            hi = min(k for k in pts if k > n)
            out.append(pts[lo] + (pts[hi] - pts[lo]) * (n - lo) / (hi - lo))
    return out


def main(res: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    files = [res / "protocol" / "raw" / f"protocol_{m}.csv" for m in MIXES]
    files += [res / "protocol_large" / f"protocol_large_{m}.csv" for m in MIXES]
    groups: dict[tuple, list[dict]] = {}
    for path in files:
        for r in csv.DictReader(open(path)):
            if r["algo"] in ALGOS:
                key = (int(r["words"]), int(r["bits"]), r["mix"], int(r["R"]), int(r["S"]), int(r["K"]), r["algo"])
                groups.setdefault(key, []).append(r)
    fields = ["words", "bits", "mix", "R", "S", "K", "algo", "trials", "dist", "lam", "yield", "yield_no_repair", "tail"]
    fields += [f"yield_m{m}" for m in MEMS] + [f"no_repair_m{m}" for m in MEMS]
    rows = []
    for key in sorted(groups):
        rr = rates(groups[key])
        trials = int(groups[key][0]["trials"])
        for dist, alpha in (("poisson", None), ("nb2", ALPHA)):
            for lam in LAMS:
                w = [pmf(n, lam, alpha) for n in range(len(rr))]
                y = sum(a * b for a, b in zip(w, rr))
                y0 = w[0]
                row = dict(zip(fields, [*key, trials, dist, lam, round(y, 6), round(y0, 6), f"{max(0.0, 1 - sum(w)):.2e}"]))
                for m in MEMS:
                    row[f"yield_m{m}"] = round(y ** m, 6)
                    row[f"no_repair_m{m}"] = round(y0 ** m, 6)
                rows.append(row)
    with open(out / "yield_density.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fields)
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} rows")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
