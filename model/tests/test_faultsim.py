import random

from triad import hwmodel
from triad.defects import MIXES, Geometry, sample
from triad.faultsim import Coupling, Faults, Memory, bgpat, march, run_bist, traffic
from triad.hwmodel import HwConfig

CFG = HwConfig(words=64, code_bits=30, pbits=2, rows=2)   # four windows of 16 words: fast, same code as the layout
PW = 32


def test_backgrounds_match_the_rtl_comment():
    assert [bgpat(k, 32) for k in range(1, 6)] == [0x55555555, 0x33333333, 0x0F0F0F0F, 0x00FF00FF, 0x0000FFFF]


def test_stuck_at_only_reproduces_the_golden_model():
    rng = random.Random(3)
    geom = Geometry(CFG.words, PW, 2)
    seen = [0, 0]
    for _ in range(150):
        raw = sample(rng, geom, rng.randrange(0, 9), MIXES[rng.choice(["mixed", "oehler_d2"])])
        f = Faults()
        for w, m in raw.items():
            pol = rng.getrandbits(PW)
            f.sa0[w], f.sa1[w] = m & pol, m & ~pol
        k = rng.choice([0, 2, 8])
        ref = hwmodel.allocate(raw, CFG, k)
        res, dp = run_bist(Memory(CFG.words, PW, f), CFG, 24, k, nbg=2)
        assert res.observed1 == {w: m for w, m in raw.items() if m}
        assert res.passed == ref.repairable and res.ecc_words == ref.ecc_words
        if ref.repairable:
            assert res.steer == ref.steer and res.spare_order == ref.spare_order
            t = traffic(dp, rng, 400)
            assert t["wrong"] == 0 and t["uncorrectable"] == 0
        else:
            assert res.code == 1
        seen[ref.repairable] += 1
    assert min(seen) > 10


def test_transition_fault_is_seen_as_that_cell_and_repaired():
    res, dp = run_bist(Memory(CFG.words, PW, Faults(tf_up={5: 1 << 7})), CFG, 24, 0, nbg=1)
    assert res.observed1 == {5: 1 << 7} and res.passed
    assert res.steer[0] != (None, None) or res.spare_order == (5,)


def test_march_reports_or_of_all_failing_reads():
    m = Memory(8, 8, Faults(sa1={3: 0b101}, sa0={3: 0b1000}))
    assert march(0, 8, 1, 8, m.write, m.read) == {3: 0b1101}


def test_coupling_semantics():
    m = Memory(4, 8, Faults(coupling=[Coupling("in", 0, 1, 1, 2, 5), Coupling("id", 0, 2, 0, 3, 0, 1)]))
    m.write(0, 0b010)            # bit 1 rises: victim (2,5) inverted
    assert m.read(2) == 1 << 5
    m.write(0, 0b110)            # bit 2 rises: the "id" fault waits for a fall
    assert m.read(3) == 0
    m.write(0, 0b010)            # bit 2 falls: victim (3,0) forced to 1
    assert m.read(3) == 1
    s = Memory(4, 8, Faults(coupling=[Coupling("st", 1, 0, 1, 2, 3, 1)]))
    assert s.read(2) == 0
    s.write(1, 1)
    assert s.read(2) == 1 << 3 and s.mem[2] == 0


def test_alias_reaches_the_other_row():
    m = Memory(4, 8, Faults(alias={1: 2}))
    m.write(1, 0xAA)
    assert m.read(2) == 0xAA and m.mem[1] == 0


# ---- audit pass and pass-3 counting (phase 10)

def test_stuck_at_only_counts_exactly_the_planned_ecc_words():
    rng = random.Random(11)
    geom = Geometry(CFG.words, PW, 2)
    for _ in range(120):
        raw = sample(rng, geom, rng.randrange(1, 9), MIXES["mixed"])
        f = Faults()
        for w, m in raw.items():
            pol = rng.getrandbits(PW)
            f.sa0[w], f.sa1[w] = m & pol, m & ~pol
        k = rng.choice([0, 2, 8])
        ref = hwmodel.allocate(raw, CFG, k)
        res, _ = run_bist(Memory(CFG.words, PW, f), CFG, 24, k, nbg=2)
        assert res.passed == ref.repairable and res.code == (0 if ref.repairable else 1)
        assert res.ecc_words == ref.ecc_words and res.planned == ref.ecc_words
        if ref.repairable:
            assert res.counted == ref.ecc_words and not res.audit_multi
            planned = {w for w, m in raw.items() if w not in ref.spare_words
                       and hwmodel.effective(m, ref.steer[w // CFG.win], CFG.code_bits)}
            assert set(res.store) == planned


INTER = Coupling("in", 3, 5, 1, 40, 9)     # aggressor in window 0, victim in window 2: unseen by passes 1 and 2


def test_inter_partition_coupling_is_rejected_at_k0_and_counted_at_k8():
    res, dp = run_bist(Memory(CFG.words, PW, Faults(coupling=[INTER])), CFG, 24, 0, nbg=2)
    assert res.observed1 == {} and not res.passed and res.code == 3 and res.counted == 1 and res.store == (40,)
    res, dp = run_bist(Memory(CFG.words, PW, Faults(coupling=[INTER])), CFG, 24, 8, nbg=2)
    assert res.passed and res.code == 0 and res.planned == 0 and res.ecc_words == 1 and res.store == (40,)
    t = traffic(dp, random.Random(1), 3000)
    assert t["wrong"] == 0 and t["uncorrectable"] == 0 and set(t["corrected"]) <= set(res.store)


def test_victim_in_a_word_that_has_a_spare_word_is_not_counted():
    f = Faults(sa1={40: 0b111 << 3}, coupling=[INTER])     # word 40 is a conflict word: it takes a spare word
    res, _ = run_bist(Memory(CFG.words, PW, f), CFG, 24, 0, nbg=2)
    assert res.passed and res.spare_order == (40,) and res.counted == 0


def test_two_new_faulty_bits_in_one_read_fail_the_audit():
    f = Faults(coupling=[Coupling("in", 3, 5, 1, 40, 9), Coupling("in", 3, 5, 1, 40, 20)])
    res, _ = run_bist(Memory(CFG.words, PW, f), CFG, 24, 8, nbg=2)
    assert not res.passed and res.code == 2 and res.audit_multi


def test_unplanned_words_add_to_the_planned_ones():
    f = Faults(sa0={7: 1 << 2, 20: 1 << 4, 33: 1 << 6}, coupling=[INTER])
    res, _ = run_bist(Memory(CFG.words, PW, f), CFG, 24, 8, nbg=2)
    assert res.passed and res.ecc_words == res.planned + 1 == res.counted and 40 in res.store
    res0, _ = run_bist(Memory(CFG.words, PW, f), CFG, 24, res.planned, nbg=2)
    assert not res0.passed and res0.code == 3
