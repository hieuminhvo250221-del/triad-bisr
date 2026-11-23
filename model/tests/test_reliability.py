import random
from math import comb

import pytest

from triad import ecc
from triad.reliability import fit, fit_unprotected, lam_per_bit_hour, triple_error_outcomes


def test_triple_outcomes_match_random_codewords():
    frac = triple_error_outcomes()
    assert abs(sum(frac.values()) - 1) < 1e-12
    rng = random.Random(3)
    seen = {"sdc": 0, "due": 0, "benign": 0}
    for _ in range(20000):
        data = rng.getrandbits(24)
        code = ecc.encode(data)
        for b in rng.sample(range(30), 3):
            code ^= 1 << b
        got, _, ue = ecc.decode(code)
        seen["due" if ue else "sdc" if got != data else "benign"] += 1
    for k in frac:
        assert abs(seen[k] / 20000 - frac[k]) < 0.015


def test_fit_limits():
    lam = lam_per_bit_hour(1000)
    assert lam == pytest.approx(1e-12)
    clean = fit(0, 256, 1000, 1000)
    assert clean["sdc"] == 0
    assert clean["due"] == pytest.approx(256 * comb(30, 2) * lam ** 2 * 1000 * 1e9)
    one = fit(1, 256, 1000, 0, activation=1.0)       # no accumulation: only the single-upset term
    assert one["due"] == pytest.approx(29 * lam * 1e9) and one["sdc"] == 0
    assert fit(8, 256, 1000, 1000)["due"] == pytest.approx(8 * 0.5 * 29e-3, rel=1e-3)
    assert fit_unprotected(256, 24, 1000) == pytest.approx(6.144)


def test_fit_is_monotone_in_consumed_words():
    vals = [fit(e, 256, 1000, 8760)["due"] for e in range(0, 17)]
    assert vals == sorted(vals) and vals[0] < vals[1]


def test_wilson_interval_and_n90_bootstrap():
    import importlib.util
    from pathlib import Path

    import numpy as np

    spec = importlib.util.spec_from_file_location(
        "protocol_report", Path(__file__).resolve().parents[1] / "analysis" / "protocol_report.py")
    rep = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rep)
    lo, hi = rep.wilson(9000, 10000)
    assert abs(lo - 0.893966) < 2e-6 and abs(hi - 0.905727) < 2e-6  # worked out by hand from the formula
    lo, hi = rep.wilson(np.array([0, 10]), np.array([10, 10]))
    assert lo[0] < 1e-9 and abs(hi[0] - 0.2775) < 1e-3 and abs(lo[1] - 0.7225) < 1e-3 and hi[1] > 1 - 1e-9
    defects = np.arange(1, 11)
    trials = np.full(10, 10000)
    repaired = np.array([10000, 9900, 9600, 9200, 8800, 8000, 7000, 6000, 5000, 4000])
    point = rep.n90(rep.grid(defects, repaired / trials))
    assert abs(point - 4.5) < 1e-9
    lo, hi = rep.n90_interval(defects, repaired, trials, np.random.default_rng(1))
    assert lo < point < hi and 0.1 < hi - lo < 0.5
    never = rep.n90_interval(defects, np.full(10, 9990), trials, np.random.default_rng(1))
    assert never == (float("inf"), float("inf"))


def test_multi_bit_upsets_add_a_linear_term():
    base = fit(3, 256, 1000, 8760)
    assert fit(3, 256, 1000, 8760, mbu=0.0) == base  # the nominal case is unchanged
    lam, n, m = lam_per_bit_hour(1000), 30, 0.01
    clean0, clean1 = fit(0, 256, 1000, 8760), fit(0, 256, 1000, 8760, mbu=m)
    assert clean1["due"] - clean0["due"] == pytest.approx(256 * n * lam * m * 1e9)  # 0.0768 FIT
    assert clean1["sdc"] == 0
    one0, one1 = fit(1, 256, 1000, 8760), fit(1, 256, 1000, 8760, mbu=m)
    p_sdc = triple_error_outcomes()["sdc"]
    assert one1["sdc"] - one0["sdc"] == pytest.approx(0.5 * (n - 1) * lam * m * p_sdc * 1e9)
    # doubling the raw rate doubles the multi-bit terms (they are linear in lam)
    assert fit(0, 256, 2000, 1, mbu=m)["due"] == pytest.approx(2 * fit(0, 256, 1000, 1, mbu=m)["due"], rel=1e-3)
