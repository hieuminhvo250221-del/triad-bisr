"""cocotb system tests of TRIAD-M: the RTL (shared core, pooled spare words, per-memory datapaths)
must agree with the golden model `multimem.allocate_multi` and every memory must work through its
own user port afterwards.

Environment: TB_PRESET (0: 512+256+256, 1: 256+256, 2: 256), TB_R, TB_SEED, TB_MAPS.  The directed
cases are written for the default chip (preset 0, R = 2) and skip otherwise; the random chips run
in every configuration.
"""
import os
import random

import cocotb
from cocotb.triggers import FallingEdge, RisingEdge, with_timeout

from triad.defects import MIXES, Geometry, sample
from triad.hwmodel import allocate, effective, signature
from triad.multimem import MultiConfig, allocate_multi, check_multi, to_virtual

PRESET = int(os.environ.get("TB_PRESET", "0"))
R = int(os.environ.get("TB_R", "2"))
WORDS = {0: (512, 256, 256), 1: (256, 256), 2: (256,)}[PRESET]
NM = len(WORDS)
DW, CW, PW = 24, 30, 32
CMASK = (1 << CW) - 1
DMASK = (1 << DW) - 1
AWMAX = max(WORDS).bit_length() - 1
MC = MultiConfig(WORDS, code_bits=CW, win=16, rows=R)
VCFG = MC.virtual
VAW = VCFG.aw
WPR = {512: 4, 256: 2}
DEFAULT = PRESET == 0 and R == 2
SW = VCFG.selw


def core(dut, m):
    mem = dut.dut.g_mem[m].u_mem
    for scope in ("g_real", "g_real512", "g_generic"):
        try:
            return getattr(mem, scope).u_sram.u_core
        except AttributeError:
            continue
    raise AttributeError("no SRAM scope in memory %d" % m)


def pack(vals, width):
    return sum(v << width * m for m, v in enumerate(vals))


def ports(dut, en=None, we=None, addr=None, data=None):
    en = en or [0] * NM
    we = we or [0] * NM
    addr = addr or [0] * NM
    data = data or [0] * NM
    dut.req_en.value = pack(en, 1)
    dut.req_we.value = pack(we, 1)
    dut.req_addr.value = pack(addr, AWMAX)
    dut.req_wdata.value = pack(data, DW)


def chip(rng, n_defects, mix):
    """n_defects over the memories in proportion to their size, drawn on all 32 physical bits."""
    counts = [0] * NM
    for m in rng.choices(range(NM), WORDS, k=n_defects):
        counts[m] += 1
    return [sample(rng, Geometry(n, PW, WPR[n]), k, MIXES[mix]) for n, k in zip(WORDS, counts)]


async def bist(dut, raws, budget, rng, reset=True, sa0=None):
    for m, raw in enumerate(raws):
        c = core(dut, m)
        for a in range(WORDS[m]):
            mask = raw.get(a, 0)
            pol = rng.getrandbits(PW)
            if sa0 is not None and a in sa0[m]:
                pol = sa0[m][a]
            c.sa0[a].value = mask & pol
            c.sa1[a].value = mask & ~pol
    for name in ("bist_start", "sig_shift", "sig_in"):
        getattr(dut, name).value = 0
    ports(dut)
    dut.cfg_k.value = budget
    if reset:
        dut.rst_n.value = 0
        for _ in range(3):
            await FallingEdge(dut.clk)
        dut.rst_n.value = 1
        await FallingEdge(dut.clk)
    dut.bist_start.value = 1
    await FallingEdge(dut.clk)
    dut.bist_start.value = 0
    await with_timeout(RisingEdge(dut.bist_done), 60, "ms")
    await FallingEdge(dut.clk)
    return dict(passed=int(dut.bist_pass.value), code=int(dut.stat_fail_code.value),
                ecc=int(dut.stat_ecc_words.value), spares=int(dut.stat_spare_words.value))


def dec(v):
    return (v & (1 << (SW - 1)) - 1) if v & 1 << (SW - 1) else None


def repair_state(dut):
    steer = []
    for m in range(NM):
        d = dut.dut.g_mem[m].u_dpath
        s0, s1 = int(d.sel0_flat.value), int(d.sel1_flat.value)
        mask = (1 << SW) - 1
        steer.append(tuple((dec(s0 >> SW * p & mask), dec(s1 >> SW * p & mask)) for p in range(WORDS[m] // 16)))
    valid, addr = int(dut.dut.u_pool.sw_valid.value), int(dut.dut.u_pool.sw_addr.value)
    spare = [set() for _ in range(NM)]
    for i in range(R):
        if valid >> i & 1:
            v = addr >> VAW * i & (1 << VAW) - 1
            for m in range(NM):
                if MC.bases[m] <= v < MC.bases[m] + WORDS[m]:
                    spare[m].add(v - MC.bases[m])
    return tuple(steer), tuple(frozenset(s) for s in spare)


def ecc_sets(raws, ref):
    return [{w for w, mk in raw.items() if w not in ref.spare_words[m]
             and effective(mk, ref.steer[m][w // 16], CW)} for m, raw in enumerate(raws)]


async def user_check(dut, rng, ecc):
    """Every word of every memory stores random data through its own port (all ports at once), no
    uncorrectable error, and ECC corrections only on the words of `ecc`."""
    data = [[rng.getrandbits(DW) for _ in range(n)] for n in WORDS]
    top = max(WORDS)
    for a in range(top):
        act = [a < n for n in WORDS]
        ports(dut, en=[int(x) for x in act], we=[int(x) for x in act], addr=[a] * NM,
              data=[data[m][a] if act[m] else 0 for m in range(NM)])
        await FallingEdge(dut.clk)
    ports(dut)
    await FallingEdge(dut.clk)
    bad = 0
    for a in range(top):
        act = [a < n for n in WORDS]
        ports(dut, en=[int(x) for x in act], addr=[a] * NM)
        await FallingEdge(dut.clk)
        ports(dut)
        await FallingEdge(dut.clk)
        await FallingEdge(dut.clk)
        rv, rd = int(dut.rvalid.value), int(dut.rdata.value)
        ce, ue = int(dut.rd_ce.value), int(dut.rd_ue.value)
        for m in range(NM):
            if not act[m]:
                continue
            assert rv >> m & 1, (m, a)
            bad += (rd >> DW * m & DMASK) != data[m][a] or (ue >> m & 1)
            bad += bool(ce >> m & 1) and a not in ecc[m]
    return bad


async def compare(dut, raws, budget, rng, sa0=None, sweep=True):
    ref = allocate_multi(raws, MC, budget)
    assert check_multi(raws, MC, budget, ref)
    got = await bist(dut, raws, budget, rng, sa0=sa0)
    tag = f"faulty words={[len(r) for r in raws]} K={budget} model={ref.repairable}/{ref.ecc_words} rtl={got}"
    if not any(raws):
        assert got["passed"] == 1 and got["code"] == 0, tag
    elif ref.repairable:
        assert got["passed"] == 1 and got["code"] == 0, tag
        assert got["ecc"] == ref.ecc_words and got["spares"] == sum(len(s) for s in ref.spare_words), tag
        assert repair_state(dut) == (ref.steer, ref.spare_words), tag
    else:
        assert got["passed"] == 0 and got["code"] == 1, tag
    if got["passed"] and sweep:
        assert await user_check(dut, rng, ecc_sets(raws, ref)) == 0, tag
    return ref.repairable


def empty():
    return [{} for _ in WORDS]


def with_faults(**per_memory):
    raws = empty()
    for key, raw in per_memory.items():
        raws[int(key[1:])] = raw
    return raws


async def write_word(dut, m, addr, data):
    en, we, ad, da = [0] * NM, [0] * NM, [0] * NM, [0] * NM
    en[m], we[m], ad[m], da[m] = 1, 1, addr, data
    ports(dut, en, we, ad, da)
    await FallingEdge(dut.clk)
    ports(dut)
    await FallingEdge(dut.clk)


async def read_word(dut, m, addr):
    en, ad = [0] * NM, [0] * NM
    en[m], ad[m] = 1, addr
    ports(dut, en=en, addr=ad)
    await FallingEdge(dut.clk)
    ports(dut)
    await FallingEdge(dut.clk)
    await FallingEdge(dut.clk)
    assert int(dut.rvalid.value) >> m & 1
    return (int(dut.rdata.value) >> DW * m & DMASK, int(dut.rd_ce.value) >> m & 1, int(dut.rd_ue.value) >> m & 1)


def flip(dut, m, addr, mask):
    cell = core(dut, m).mem[addr]
    cell.value = int(cell.value) ^ mask


@cocotb.test()
async def clean_chip(dut):
    if not DEFAULT:
        return
    assert await compare(dut, empty(), 0, random.Random(1))


@cocotb.test()
async def one_fault_class_per_memory(dut):
    if not DEFAULT:
        return
    rng = random.Random(2)
    col = {a: 1 << 12 for a in range(0, 256, 2)}                         # dead bit line
    assert await compare(dut, with_faults(m0={37: 1 << 5}, m1={40: 1 << 3 | 1 << 9}, m2=col), 0, rng,
                         sa0=[{}, {40: 1 << 3}, {}])                       # single cell / opposite polarity pair / column
    assert await compare(dut, with_faults(m0={37: 1 << CW | 1 << 5}, m1={38: 1 << (CW + 1)},
                                          m2={5: 1 << CW, 6: 1 << (CW + 1) | 1 << 2}), 0, rng)  # faulty spare columns
    assert await compare(dut, with_faults(m0={a: 1 << 12 for a in range(0, 512, 4)},
                                          m1={100: CMASK}, m2={7: 1 << 4 | 1 << 20}), 0, rng)    # column / dead word / pair


@cocotb.test()
async def both_pooled_spares_go_to_memory_1(dut):
    if not DEFAULT:
        return
    raws = [{}, {3: 0b1111, 40: 0b1111000}, {}]
    ref = allocate_multi(raws, MC, 0)
    assert ref.repairable and ref.spare_words == (frozenset(), frozenset({3, 40}), frozenset())
    assert await compare(dut, raws, 0, random.Random(3))


@cocotb.test()
async def budget_boundary_across_memories(dut):
    if not DEFAULT:
        return
    rng = random.Random(4)
    raws = [{16 * w + 16 + i: 1 << (i + 1) for i in range(4)} for w in (0, 1, 2)]   # one window per memory
    ref = allocate_multi(raws, MC, 31)
    total = ref.ecc_words
    assert ref.repairable and total >= 2 and sum(len(s) for s in ref.spare_words) == R
    assert await compare(dut, raws, total, rng)
    assert not await compare(dut, raws, total - 1, rng)


@cocotb.test()
async def same_local_address_in_two_memories(dut):
    """Two dead words with the same local address: the pool tag must separate them."""
    if not DEFAULT:
        return
    rng = random.Random(5)
    raws = [{}, {40: CMASK}, {40: CMASK}]
    assert await compare(dut, raws, 0, rng, sweep=False)
    ref = allocate_multi(raws, MC, 0)
    assert ref.spare_words == (frozenset(), frozenset({40}), frozenset({40}))
    vals = [rng.getrandbits(DW) for _ in range(3)]
    for m in range(NM):                         # same local address everywhere, different data
        await write_word(dut, m, 40, vals[m])
    for m in range(NM):
        assert await read_word(dut, m, 40) == (vals[m], 0, 0), m
    for m in range(NM):
        await write_word(dut, m, 41, vals[m] ^ 1)
        await write_word(dut, m, 40, vals[m] ^ 3)
    for m in range(NM):
        assert await read_word(dut, m, 40) == (vals[m] ^ 3, 0, 0), m
        assert await read_word(dut, m, 41) == (vals[m] ^ 1, 0, 0), m


@cocotb.test()
async def concurrent_user_traffic(dut):
    """Writes and reads on all ports in the same cycles, spare-mapped addresses included, against a
    per-memory reference dictionary."""
    if not DEFAULT:
        return
    rng = random.Random(6)
    raws = [{9: CMASK}, {40: CMASK}, {41: 1 << 3 | 1 << 8}]
    assert await compare(dut, raws, 2, rng, sweep=False)
    ref = allocate_multi(raws, MC, 2)
    hot = [sorted(ref.spare_words[m] | {7, 8, 9, 40, 41, 42})[:6] for m in range(NM)]
    model = [{} for _ in range(NM)]
    for m in range(NM):                                 # known content everywhere we will touch
        for a in hot[m]:
            model[m][a] = rng.getrandbits(DW)
            await write_word(dut, m, a, model[m][a])
    pending = []                                        # (cycles left, m, expected)
    for cyc in range(900):
        en, we, ad, da = [0] * NM, [0] * NM, [0] * NM, [0] * NM
        snap = []
        for m in range(NM):
            if rng.random() < 0.8:
                en[m], ad[m] = 1, rng.choice(hot[m])
                if rng.random() < 0.5:
                    we[m], da[m] = 1, rng.getrandbits(DW)
                else:
                    snap.append((m, model[m][ad[m]]))
        ports(dut, en, we, ad, da)
        for m in range(NM):
            if we[m]:
                model[m][ad[m]] = da[m]
        await FallingEdge(dut.clk)
        # read data arrives three clock edges after the request; this iteration issued it at the edge before
        pending = [(c - 1, m, v) for c, m, v in pending]
        pending += [(2, m, v) for m, v in snap]
        for c, m, v in [p for p in pending if p[0] == 0]:
            assert int(dut.rvalid.value) >> m & 1, (cyc, m)
            assert int(dut.rdata.value) >> DW * m & DMASK == v, (cyc, m, hex(v))
            assert not int(dut.rd_ue.value) >> m & 1
        pending = [p for p in pending if p[0] > 0]
    ports(dut)


@cocotb.test()
async def user_ports_ignored_while_busy_and_restart(dut):
    if not DEFAULT:
        return
    rng = random.Random(7)
    raws_a = [{}, {100: CMASK}, {}]
    ref_a = allocate_multi(raws_a, MC, 0)

    async def noise():
        while True:
            ports(dut, [rng.getrandbits(1) for _ in range(NM)], [rng.getrandbits(1) for _ in range(NM)],
                  [rng.getrandbits(8) for _ in range(NM)], [rng.getrandbits(DW) for _ in range(NM)])
            await FallingEdge(dut.clk)
            if int(dut.bist_busy.value):
                assert int(dut.rvalid.value) == 0

    task = cocotb.start_soon(noise())
    got = await bist(dut, raws_a, 0, rng)
    task.kill()
    assert got["passed"] == 1, got
    assert repair_state(dut) == (ref_a.steer, ref_a.spare_words)
    raws_b = [{20: 1 << 3}, {}, {250: 1 << 9}]                       # steering only: no spare word
    ref_b = allocate_multi(raws_b, MC, 0)
    assert ref_b.repairable and not any(ref_b.spare_words)
    got_b = await bist(dut, raws_b, 0, rng, reset=False)               # restart without reset
    assert got_b["passed"] == 1, got_b
    assert repair_state(dut) == (ref_b.steer, ref_b.spare_words)
    assert await user_check(dut, rng, ecc_sets(raws_b, ref_b)) == 0


@cocotb.test()
async def verify_failure(dut):
    if not DEFAULT:
        return
    rng = random.Random(8)

    async def poison():
        while int(dut.dut.u_ctrl.state.value) != 14:        # P3_GO
            await FallingEdge(dut.clk)
        core(dut, 1).sa0[200].value = 0b11

    cocotb.start_soon(poison())
    got = await bist(dut, empty(), 0, rng)
    assert got["passed"] == 0 and got["code"] == 2, got


SIG_LEN = 2 * SW * VCFG.parts + (VAW + 1) * R


async def export_signature(dut):
    val = 0
    dut.sig_shift.value = 1
    for _ in range(SIG_LEN):
        bit = int(dut.sig_out.value)
        dut.sig_in.value = bit
        val = (val << 1) | bit
        await FallingEdge(dut.clk)
    dut.sig_shift.value = 0
    dut.sig_in.value = 0
    await FallingEdge(dut.clk)
    return val


async def import_signature(dut, val):
    dut.sig_shift.value = 1
    for i in reversed(range(SIG_LEN)):
        dut.sig_in.value = (val >> i) & 1
        await FallingEdge(dut.clk)
    dut.sig_shift.value = 0
    dut.sig_in.value = 0
    await FallingEdge(dut.clk)


@cocotb.test()
async def signature_roundtrip(dut):
    if not DEFAULT:
        return
    rng = random.Random(9)
    raws = [{37: 1 << 5, 100: CMASK}, {200: 1 << 7}, {40: CMASK, 70: 1 << 3}]
    ref = allocate_multi(raws, MC, 2)
    assert ref.repairable and any(ref.spare_words)
    got = await bist(dut, raws, 2, rng)
    assert got["passed"] == 1, (got, ref)
    hw = allocate(to_virtual(raws, MC), VCFG, 2)
    expect = signature(hw, VCFG)   # bit for bit, spare words in the hardware's allocation order
    bits = await export_signature(dut)
    assert bits == expect, (hex(bits), hex(expect))
    assert repair_state(dut) == (ref.steer, ref.spare_words)          # export is non-destructive
    dut.rst_n.value = 0
    for _ in range(3):
        await FallingEdge(dut.clk)
    dut.rst_n.value = 1
    await FallingEdge(dut.clk)
    assert not any(any(c is not None for opt in s for c in opt) for s in repair_state(dut)[0])
    await import_signature(dut, bits)
    assert repair_state(dut) == (ref.steer, ref.spare_words)
    assert await user_check(dut, rng, ecc_sets(raws, ref)) == 0


@cocotb.test()
async def soft_errors_after_repair(dut):
    if not DEFAULT:
        return
    rng = random.Random(10)
    raws = [{}, {16 + i: 1 << (i + 1) for i in range(R + 3)}, {}]     # leaves exactly one word on ECC
    ref = allocate_multi(raws, MC, 1)
    assert ref.repairable and ref.ecc_words == 1
    got = await bist(dut, raws, 1, rng, sa0=[{}, dict(raws[1]), {}])
    assert got["passed"] == 1 and got["ecc"] == 1, got
    (victim,) = ecc_sets(raws, ref)[1]
    col = raws[1][victim].bit_length() - 1
    ones = DMASK
    await write_word(dut, 1, victim, ones)
    assert await read_word(dut, 1, victim) == (ones, 1, 0)
    flip(dut, 1, victim, 1 << (DW - 1))
    assert (await read_word(dut, 1, victim))[2] == 1              # detected, not corrected
    masked = ones & ~(1 << col)
    await write_word(dut, 1, victim, masked)
    flip(dut, 1, victim, 1 << (DW - 1))
    assert await read_word(dut, 1, victim) == (masked, 1, 0)
    for m in range(NM):                                             # a clean word of every memory
        data = rng.getrandbits(DW)
        await write_word(dut, m, 200, data)
        assert await read_word(dut, m, 200) == (data, 0, 0)
        flip(dut, m, 200, 1 << 5)
        assert await read_word(dut, m, 200) == (data, 1, 0)
        flip(dut, m, 200, 1 << (CW - 2))
        assert (await read_word(dut, m, 200))[2] == 1


@cocotb.test()
async def random_chips(dut):
    rng = random.Random(int(os.environ.get("TB_SEED", "7")))
    n = int(os.environ.get("TB_MAPS", "24"))
    repaired = 0
    for _ in range(n):
        raws = chip(rng, rng.randint(1, 24), rng.choice(("cells", "mixed", "oehler_d2")))
        repaired += await compare(dut, raws, rng.choice((0, 2, 8)), rng)
    dut._log.info("random chips: %d repairable, %d not", repaired, n - repaired)
    assert 0 < repaired < n


@cocotb.test()
async def audit_rmeta_mem1(dut):
    """The audit read-back metadata must come from the memory being read, not from memory 0: a single
    stuck-at cell in memory 1 is repaired in passes 1/2, so memory 1's rmeta for that word is nonzero
    while memory 0's is zero everywhere.  If the read muxes in memory 0's metadata, the steered fault
    is not suppressed in the audit and the word is counted as an unplanned ECC word, failing the
    budget at K = 0.  compare() checks verdict, fail code, ecc count and repair state against
    allocate_multi, so the mutant is caught."""
    if not DEFAULT:
        return
    rng = random.Random(13)
    raws = with_faults(m1={100: 1 << 5})
    await compare(dut, raws, 0, rng)


@cocotb.test()
async def audit_coupling_between_windows(dut):
    """ECC-budget audit in TRIAD-M: an inversion coupling fault between two analysis windows of memory 1 (aggressor
    local word 130, victim local word 3; global words 642 and 515).  The victim's audit read has mem_sel = 1, so the
    read-back metadata must come from memory 1.  K = 0 fails with code 3; K = 8 passes with stat_ecc_words = 1.
    The simulation memories are separate instances, so a coupling fault cannot cross from one memory into another:
    this is the cross-window case."""
    if not DEFAULT:
        return
    rng = random.Random(12)
    c = core(dut, 1)

    async def fm(on):
        for a in range(WORDS[1]):
            c.mem[a].value = 0
            c.tf_up[a].value = 0
            c.tf_down[a].value = 0
        for k in range(8):
            c.cp_valid[k].value = 0
        if on:
            c.cp_valid[0].value, c.cp_kind[0].value = 1, 0
            c.cp_aw[0].value, c.cp_ab[0].value, c.cp_dir[0].value = 130, 5, 1
            c.cp_vw[0].value, c.cp_vb[0].value, c.cp_val[0].value = 3, 7, 0
        c.fm_enable.value = int(on)
        await FallingEdge(dut.clk)

    try:
        await fm(True)
        got = await bist(dut, empty(), 0, rng)
        assert got["passed"] == 0 and got["code"] == 3 and got["ecc"] == 1, got
        await fm(True)
        got = await bist(dut, empty(), 8, rng)
        assert got["passed"] == 1 and got["code"] == 0 and got["ecc"] == 1, got
    finally:
        await fm(False)
