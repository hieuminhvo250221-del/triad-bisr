"""The cycle model of the sequencer against the times measured on the RTL.

The literals are rows of results/verification/bist_time.csv (tb/bist_time.sh, seed 20261127, RTL of
phase 10): clean_cycles, rep_min_cycles and unrep_min_cycles of the six configurations.
"""
import pytest

from triad.bisttime import bist_cycles, enum_cycles, march_cycles, skip_saving
from triad.hwmodel import HwConfig

# (words, code bits, PBITS, R, NBG) -> (clean, faulty repairable, unrepairable)
MEASURED = {
    (4096, 39, 8, 8, 1): (718856, 1249288, 514050),
    (256, 30, 2, 2, 6): (87084, 130384, 42278),
    (256, 30, 3, 2, 6): (90960, 138136, 46154),
    (256, 30, 4, 2, 1): (34712, 57640, 21906),
    (256, 30, 4, 2, 6): (98712, 153640, 53906),
    (256, 39, 4, 2, 6): (108936, 174088, 64130),
}


@pytest.mark.parametrize("key", sorted(MEASURED))
def test_matches_measured_rtl(key):
    words, code_bits, pbits, rows, nbg = key
    cfg = HwConfig(words=words, code_bits=code_bits, pbits=pbits, rows=rows)
    clean, rep, unrep = MEASURED[key]
    assert bist_cycles(cfg, nbg, (), True) == clean
    # without SKIP_CLEAN the time does not depend on where the faults are
    for faulty in ({0}, {cfg.parts - 1}, set(range(cfg.parts))):
        assert bist_cycles(cfg, nbg, faulty, True) == rep
        assert bist_cycles(cfg, nbg, faulty, False) == unrep


def test_state_times_of_the_layout_configuration():
    cfg = HwConfig()
    assert march_cycles(cfg.win, 6) == 2401 and enum_cycles(cfg) == 965


def test_skip_clean():
    cfg = HwConfig()
    # fault-free memory: 16 enumerations and 16 updates of the dynamic programme are saved
    assert skip_saving(cfg, 6, (), True) == 16 * 966
    assert bist_cycles(cfg, 6, (), True, skip_clean=True) == 83256
    # the demonstration die: faults in partitions 0, 3 and 7
    assert bist_cycles(cfg, 6, {0, 3, 7}, True, skip_clean=True) == 153640 - 13 * (966 + 3432) == 96466
    # nothing is saved when every partition has a fault, whatever the verdict
    every = set(range(cfg.parts))
    assert skip_saving(cfg, 6, every, True) == 0 and skip_saving(cfg, 6, every, False) == 0
    # a rejected map saves the enumerations of pass 1 only
    assert skip_saving(cfg, 6, {5}, False) == 15 * 966


def test_saving_is_monotone_in_the_number_of_clean_partitions():
    cfg = HwConfig(pbits=3, rows=2)
    times = [bist_cycles(cfg, 6, set(range(n)), True, skip_clean=True) for n in range(1, cfg.parts + 1)]
    assert times == sorted(times) and times[-1] == bist_cycles(cfg, 6, set(range(cfg.parts)), True)
