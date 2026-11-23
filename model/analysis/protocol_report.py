"""Evaluation protocol report: repair rate, normalised repair rate and yield per defect mix,
with confidence intervals.

    PYTHONPATH=model python model/analysis/protocol_report.py build/proto/protocol_*.csv --out build/export/protocol

For every mix and resource setting:
  n90   = defects per memory at which the repair rate falls to 90 % (linear interpolation);
          n90_lo, n90_hi = 95 % interval from a parametric bootstrap: every sampled point is redrawn
          from Binomial(trials, observed rate), independently (the points use independent fault maps);
  rr    = repair rate at n90 of TRIAD (rounded to an integer defect count), with its 95 % Wilson interval;
  NRR   = normalised repair rate there = repaired / repaired by the exact plain allocator
          (TRIAD is optimal for unpartitioned steering, so it is the "repairable" reference);
  Y_P   = Poisson yield at a mean of n90(TRIAD) defects;  Y_NB = negative-binomial yield, alpha = 2.
All allocators see the same fault maps, so differences between them are less noisy than the
individual intervals suggest.
"""
from __future__ import annotations

import argparse
import sys
from math import lgamma, log, sqrt
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from triad.defects import PROVENANCE  # noqa: E402

ALGO_ORDER = ["triad_p64", "triad_p16", "triad_p4", "triad_rel", "greedy_joint", "ef_exact_bb", "ef_esp", "exact_2d",
              "esp_2d"]
LABEL = {"triad_p64": "TRIAD-P, 64 partitions", "triad_p16": "TRIAD-P, 16 partitions", "triad_p4": "TRIAD-P, 4 partitions",
         "triad_rel": "TRIAD, exact", "greedy_joint": "greedy joint", "ef_exact_bb": "ECC-first exact + buy-back",
         "ef_esp": "ECC-first ESP (EBISR-like)", "exact_2d": "2-D exact, no ECC", "esp_2d": "ESP, no ECC"}
STYLE = {"triad_p64": "C9-", "triad_p16": "C3-", "triad_p4": "C1-", "triad_rel": "k-", "greedy_joint": "C5:",
         "ef_exact_bb": "C0--", "ef_esp": "C6:", "exact_2d": "C2-", "esp_2d": "C4:"}
Z95 = 1.959964
DRAWS = 2000


def wilson(k: np.ndarray | float, n: np.ndarray | float, z: float = Z95) -> tuple[np.ndarray, np.ndarray]:
    """Wilson score interval for a binomial proportion."""
    k, n = np.asarray(k, dtype=float), np.asarray(n, dtype=float)
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return np.clip(centre - half, 0.0, 1.0), np.clip(centre + half, 0.0, 1.0)


def grid(defects: np.ndarray, p: np.ndarray) -> np.ndarray:
    """Rate on the integer grid 0..max(defects); the rate at 0 defects is 1."""
    r = np.interp(np.arange(int(defects.max()) + 1), defects, p)
    r[0] = 1.0
    return r


def n90(r: np.ndarray) -> float:
    below = np.nonzero(r < 0.9)[0]
    if len(below) == 0:
        return float("inf")
    i = int(below[0])
    return i - 1 + (r[i - 1] - 0.9) / (r[i - 1] - r[i])


def n90_interval(defects: np.ndarray, repaired: np.ndarray, trials: np.ndarray, rng: np.random.Generator) -> tuple[float, float]:
    draws = rng.binomial(trials, repaired / trials, size=(DRAWS, len(defects))) / trials
    vals = np.array([n90(grid(defects, d)) for d in draws])
    lo, hi = np.percentile(vals, [2.5, 97.5], method="nearest")
    return float(lo), float(hi)


def weights(lam: float, n_max: int, alpha: float | None) -> np.ndarray:
    n = np.arange(n_max + 1)
    if alpha is None:
        logw = -lam + n * log(lam) - np.array([lgamma(k + 1) for k in n])
    else:  # negative binomial with mean lam and clustering parameter alpha
        p = alpha / (alpha + lam)
        logw = np.array([lgamma(k + alpha) - lgamma(alpha) - lgamma(k + 1) for k in n]) + alpha * log(p) + n * log(1 - p)
    return np.exp(logw)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("csv", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--seed", type=int, default=20261123)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    df = pd.concat([pd.read_csv(p) for p in args.csv], ignore_index=True)
    rng = np.random.default_rng(args.seed)
    algos = [a for a in ALGO_ORDER if a in set(df["algo"])]
    rows = []
    for (mix, R, S, K), grp in df.groupby(["mix", "R", "S", "K"]):
        pts = {}
        for a, g in grp.groupby("algo"):
            g = g.sort_values("defects")
            pts[a] = (g["defects"].to_numpy(), g["repaired"].to_numpy(), g["trials"].to_numpy())
        curves = {a: grid(d, k / t) for a, (d, k, t) in pts.items()}
        ref = curves["triad_rel"]
        lam = min(n90(ref), len(ref) / 2.0)
        i = min(int(round(lam)), len(ref) - 1)
        for a in algos:
            d, k, t = pts[a]
            r = curves[a]
            lo, hi = n90_interval(d, k, t, rng)
            trials = int(t[0])
            rr_lo, rr_hi = wilson(r[i] * trials, trials)
            rows.append(dict(mix=mix, provenance=PROVENANCE.get(mix, {}).get("status", "?"), R=R, S=S, K=K, algo=a,
                             trials=trials, n90=n90(r), n90_lo=lo, n90_hi=hi, rr_at=i, rr=r[i], rr_lo=float(rr_lo),
                             rr_hi=float(rr_hi), nrr=r[i] / ref[i] if ref[i] else np.nan,
                             y_poisson=float(weights(lam, len(r) - 1, None) @ r),
                             y_nb2=float(weights(lam, len(r) - 1, 2.0) @ r)))
        if K in (0, 8) and R == df["R"].min():
            fig, ax = plt.subplots(figsize=(6.2, 3.8))
            for a in algos:
                d, k, t = pts[a]
                lo, hi = wilson(k, t)
                ax.fill_between(d, 100 * lo, 100 * hi, color=STYLE[a].rstrip("-:"), alpha=0.18, linewidth=0)
                ax.plot(np.arange(len(curves[a])), 100 * curves[a], STYLE[a], label=LABEL[a])
            ax.set(xlabel="defects per memory", ylabel="repair rate (%)",
                   title=f"mix '{mix}', R={R}, S={S}, K={K}; bands: 95 % Wilson, {int(t[0])} maps per point")
            ax.title.set_fontsize(8)
            ax.grid(alpha=0.3)
            ax.legend(fontsize=7)
            fig.tight_layout()
            fig.savefig(args.out / f"protocol_{mix}_R{R}_S{S}_K{K}.png", dpi=130)
            plt.close(fig)
    out = pd.DataFrame(rows)
    out.to_csv(args.out / "protocol_summary.csv", index=False, float_format="%.4f")
    pd.set_option("display.width", 240, "display.max_rows", 300)
    main_rows = out[out["provenance"] != "unverified"]
    print(f"defects per memory tolerated at a 90 % repair rate ({int(out['trials'].min())} maps per point; unverified mixes omitted)")
    print(main_rows.pivot_table(index=["mix", "R", "S", "K"], columns="algo", values="n90")[algos].round(1).to_string())
    finite = out[np.isfinite(out["n90_lo"]) & np.isfinite(out["n90_hi"])]
    half = ((finite["n90_hi"] - finite["n90_lo"]) / 2)
    print(f"\n95 % bootstrap interval of n90: median half-width {half.median():.2f}, largest {half.max():.2f} defects")
    print("\nnormalised repair rate at n90 of TRIAD (1.0 = repairs everything the plain exact allocator can)")
    print(main_rows.pivot_table(index=["mix", "R", "S", "K"], columns="algo", values="nrr")[algos].round(3).to_string())


if __name__ == "__main__":
    main()
