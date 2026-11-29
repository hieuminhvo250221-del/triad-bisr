import random

from triad.scrub import HARD_ECC, PROMOTED, SOFT, UE, ScrubCfg, ScrubState, scrub_pass

CFG = ScrubCfg(words=64, dw=24, pbits=2, rows=2)


def filled(cfg=CFG, seed=1):
    rng = random.Random(seed)
    st = ScrubState.empty(cfg)
    data = [rng.getrandbits(cfg.dw) for _ in range(cfg.words)]
    for a, d in enumerate(data):
        st.write(a, d)
    return st, data


def stick(st, a, bit):
    """Stuck-at fault on `bit` of address a, opposite to the stored value (an active fault)."""
    if st.mem[a] >> bit & 1:
        st.sa0[a] |= 1 << bit
    else:
        st.sa1[a] |= 1 << bit


def logical(st, a):
    return st.read(a)[0]


def test_clean_pass_is_silent():
    st, data = filled()
    before = st.copy()
    res = scrub_pass(st, True, 0)
    assert res.events == [] and res.pass_ecc == 0 and not res.budget_alarm
    assert st.mem == before.mem and st.spares == []


def test_soft_flip_is_corrected_and_second_pass_is_silent():
    st, data = filled()
    st.mem[10] ^= 1 << 5
    res = scrub_pass(st, True, 0)
    assert res.events == [(10, SOFT)] and res.soft == 1
    st2, _ = filled()
    assert st.mem[10] == st2.mem[10]  # the physical word is restored
    assert scrub_pass(st, True, 0).events == []


def test_active_hard_fault_is_promoted_in_address_order():
    st, data = filled()
    stick(st, 7, 3)
    res = scrub_pass(st, True, 0)
    assert res.events == [(7, PROMOTED)] and res.promoted == 1
    assert st.spares and st.spares[0][0] == 7 and logical(st, 7) == data[7]
    assert st.read(7)[1] is False  # served from the spare word, no correction needed
    assert scrub_pass(st, True, 0).events == []


def test_hard_fault_without_promotion_stays_on_ecc_and_is_counted():
    st, data = filled()
    stick(st, 7, 3)
    res = scrub_pass(st, False, 0)
    assert res.events == [(7, HARD_ECC)] and res.pass_ecc == 1 and res.budget_alarm


def test_budget_alarm_boundary():
    for k, alarm in ((1, False), (0, True)):
        st, _ = filled()
        stick(st, 7, 3)
        assert scrub_pass(st, False, k).budget_alarm is alarm
    st, _ = filled()
    for a in (7, 9):
        stick(st, a, 3)
    res = scrub_pass(st, False, 2)
    assert res.pass_ecc == 2 and not res.budget_alarm
    st, _ = filled()
    for a in (7, 9, 11):
        stick(st, a, 3)
    res = scrub_pass(st, False, 2)
    assert res.pass_ecc == 3 and res.budget_alarm


def test_masked_hard_fault_is_invisible_until_data_changes():
    st, data = filled()
    st.write(7, data[7] & ~(1 << 3))
    st.sa0[7] = 1 << 3  # stuck-at-0 under a stored 0
    assert scrub_pass(st, True, 0).events == []
    st.write(7, data[7] | 1 << 3)  # now a 1 is written: the fault shows
    res = scrub_pass(st, True, 0)
    assert res.events == [(7, PROMOTED)] and logical(st, 7) == data[7] | 1 << 3


def test_hard_plus_soft_in_one_word_is_uncorrectable():
    st, _ = filled()
    stick(st, 5, 2)
    st.mem[5] ^= 1 << 9
    res = scrub_pass(st, True, 0)
    assert res.events == [(5, UE)] and res.ue_first == 5


def test_spares_exhausted_third_hard_word_goes_to_ecc():
    st, _ = filled()
    for a in (3, 20, 41):
        stick(st, a, 4)
    res = scrub_pass(st, True, 8)
    assert res.events == [(3, PROMOTED), (20, PROMOTED), (41, HARD_ECC)]
    assert [a for a, _ in st.spares] == [3, 20]


def test_spare_mapped_word_with_a_flipped_spare_bit_is_rewritten():
    st, data = filled()
    stick(st, 7, 3)
    scrub_pass(st, True, 0)
    addr, code = st.spares[0]
    st.spares[0] = (addr, code ^ 1 << 11)
    res = scrub_pass(st, True, 0)
    assert res.events == [(7, SOFT)] and logical(st, 7) == data[7]


def test_second_pass_is_idempotent_and_hard_count_matches_the_field():
    st, _ = filled()
    for a in (3, 20, 41, 50):
        stick(st, a, 4)
    st.mem[12] ^= 1 << 1
    first = scrub_pass(st, True, 8)
    second = scrub_pass(st, True, 8)
    assert [k for _, k in second.events if k in (SOFT, PROMOTED)] == []
    assert sum(k == HARD_ECC for _, k in second.events) == second.pass_ecc == first.pass_ecc


def test_dw32_code_is_supported():
    cfg = ScrubCfg(words=64, dw=32, pbits=2, rows=2)
    st, data = filled(cfg)
    st.mem[9] ^= 1 << 33
    res = scrub_pass(st, True, 0)
    assert res.events == [(9, SOFT)] and logical(st, 9) == data[9]
