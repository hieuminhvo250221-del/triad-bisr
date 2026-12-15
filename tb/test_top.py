"""cocotb system tests: the RTL self-repair must agree with the hardware-faithful golden model."""
import os
import random

import cocotb
from cocotb.triggers import FallingEdge, RisingEdge, with_timeout

from triad.defects import MIXES, Geometry, sample
from triad.hwmodel import HwConfig, allocate, check, effective, from_signature, signature

AW = int(os.environ.get("TB_AW", "8"))
DW = int(os.environ.get("TB_DW", "24"))
PBITS = int(os.environ.get("TB_PBITS", "4"))
R = int(os.environ.get("TB_R", "2"))
WORDS = 1 << AW
CW = DW + (6 if DW == 24 else 7)    # codeword width
PW = CW + 2                         # + the two spare columns
CMASK = (1 << CW) - 1               # faults covering the whole codeword
DMASK = (1 << DW) - 1
CFG = HwConfig(words=WORDS, code_bits=CW, pbits=PBITS, rows=R)
GEOM = Geometry(WORDS, PW, 2)  # all physical bits, so the spare columns can be faulty too


def sram(dut):
    """The fault-injectable memory core (the real macro path for 256x32, the generic model else)."""
    mem = dut.dut.u_mem
    for scope in ("g_real", "g_generic"):
        try:
            return getattr(mem, scope).u_sram.u_core
        except AttributeError:
            continue
    raise AttributeError("no SRAM scope in u_mem")


async def bist(dut, raw, budget, rng, reset=True, sa0=None):
    """Inject `raw` as stuck-at faults, run self-repair, return the status.

    Polarity is random unless `sa0` gives, per address, the mask of faulty bits that are stuck at 0
    (the other faulty bits of that address are then stuck at 1).
    With reset=False the previous state is left in place: the controller is expected to clear
    the repair configuration itself (cfg_clear) when the new run starts."""
    for a in range(WORDS):
        m = raw.get(a, 0)
        pol = rng.getrandbits(PW)
        if sa0 is not None and a in sa0:
            pol = sa0[a]
        sram(dut).sa0[a].value = m & pol
        sram(dut).sa1[a].value = m & ~pol
    for name in ("bist_start", "req_en", "req_we", "req_addr", "req_wdata", "sig_shift", "sig_in"):
        getattr(dut, name).value = 0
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
    await with_timeout(RisingEdge(dut.bist_done), 40, "ms")
    await FallingEdge(dut.clk)
    return dict(passed=int(dut.bist_pass.value), code=int(dut.stat_fail_code.value),
                ecc=int(dut.stat_ecc_words.value), spares=int(dut.stat_spare_words.value))


def repair_state(dut):
    s0, s1 = int(dut.dut.u_dpath.sel0_flat.value), int(dut.dut.u_dpath.sel1_flat.value)
    sw = CFG.selw
    dec = lambda v: (v & (1 << (sw - 1)) - 1) if v & 1 << (sw - 1) else None
    steer = tuple((dec(s0 >> sw * p & (1 << sw) - 1), dec(s1 >> sw * p & (1 << sw) - 1))
                  for p in range(CFG.parts))
    valid, addr = int(dut.dut.u_dpath.sw_valid.value), int(dut.dut.u_dpath.sw_addr.value)
    words = frozenset(addr >> CFG.aw * i & (1 << CFG.aw) - 1 for i in range(R) if valid >> i & 1)
    return steer, words


async def user_check(dut, rng, ecc_words):
    """Every word must store random data, no uncorrectable error, and ECC is used only on `ecc_words`."""
    data = [rng.getrandbits(DW) for _ in range(WORDS)]
    for a in range(WORDS):
        dut.req_en.value, dut.req_we.value, dut.req_addr.value, dut.req_wdata.value = 1, 1, a, data[a]
        await FallingEdge(dut.clk)
    dut.req_we.value = 0
    bad = 0
    for a in range(WORDS):
        dut.req_en.value, dut.req_addr.value = 1, a
        await FallingEdge(dut.clk)
        dut.req_en.value = 0
        await FallingEdge(dut.clk)
        await FallingEdge(dut.clk)  # read data three clock edges after the request
        assert dut.rvalid.value == 1
        bad += int(dut.rdata.value) != data[a] or int(dut.rd_ue.value)
        bad += int(dut.rd_ce.value) and a not in ecc_words
    return bad


async def compare(dut, raw, budget, rng, sa0=None):
    ref = allocate(raw, CFG, budget)
    assert check(raw, CFG, budget, ref)
    got = await bist(dut, raw, budget, rng, sa0=sa0)
    tag = f"faulty words={len(raw)} K={budget} model={ref.repairable}/{ref.ecc_words} rtl={got}"
    if not raw:
        assert got["passed"] == 1 and got["code"] == 0, tag
    elif ref.repairable:
        assert got["passed"] == 1 and got["code"] == 0, tag
        assert got["ecc"] == ref.ecc_words and got["spares"] == len(ref.spare_words), tag
        assert repair_state(dut) == (ref.steer, ref.spare_words), tag
    else:
        assert got["passed"] == 0 and got["code"] == 1, tag
    if got["passed"]:
        ecc_words = {w for w, m in raw.items() if w not in ref.spare_words
                     and effective(m, ref.steer[w // CFG.win], CFG.code_bits)}
        assert await user_check(dut, rng, ecc_words) == 0, tag
    return ref.repairable


SIG_LEN = 2 * CFG.selw * CFG.parts + (CFG.aw + 1) * R  # repair-signature chain length (docs/05_architecture.md)


async def export_signature(dut):
    """Rotate the chain L times feeding sig_out back into sig_in; return the L-bit signature."""
    val = 0
    dut.sig_shift.value = 1
    for _ in range(SIG_LEN):
        bit = int(dut.sig_out.value)    # settled mid-cycle: the MSB about to be dropped
        dut.sig_in.value = bit          # non-destructive: full rotation restores the state
        val = (val << 1) | bit          # the chain leaves MSB first
        await FallingEdge(dut.clk)      # one posedge passes = one shift, then settle
    dut.sig_shift.value = 0
    dut.sig_in.value = 0
    await FallingEdge(dut.clk)
    return val


async def import_signature(dut, val):
    """Reload the chain, feeding the saved bits MSB first."""
    dut.sig_shift.value = 1
    for i in reversed(range(SIG_LEN)):
        dut.sig_in.value = (val >> i) & 1
        await FallingEdge(dut.clk)      # sig_in is stable before the posedge samples it
    dut.sig_shift.value = 0
    dut.sig_in.value = 0
    await FallingEdge(dut.clk)


@cocotb.test()
async def signature_roundtrip(dut):
    rng = random.Random(4)
    raw = {37: 1 << 5, 100: CMASK}   # steering in one partition + one spare word
    ref = allocate(raw, CFG, 0)
    assert ref.repairable and ref.spare_words and any(s != (None, None) for s in ref.steer)
    got = await bist(dut, raw, 0, rng)
    assert got["passed"] == 1, (got, ref)

    bits = await export_signature(dut)
    # export is non-destructive and decodes to the same repair state as the model
    assert repair_state(dut) == (ref.steer, ref.spare_words)
    assert from_signature(bits, CFG) == repair_state(dut)
    assert from_signature(bits, CFG) == (ref.steer, ref.spare_words)

    dut.rst_n.value = 0                          # reset empties the repair state
    for _ in range(3):
        await FallingEdge(dut.clk)
    dut.rst_n.value = 1
    await FallingEdge(dut.clk)
    empty = (tuple((None, None) for _ in range(CFG.parts)), frozenset())
    assert repair_state(dut) == empty

    await import_signature(dut, bits)            # re-import without re-running BIST
    assert repair_state(dut) == (ref.steer, ref.spare_words)
    ecc_words = {w for w, m in raw.items() if w not in ref.spare_words
                 and effective(m, ref.steer[w // CFG.win], CFG.code_bits)}
    assert await user_check(dut, rng, ecc_words) == 0


@cocotb.test()
async def signature_order(dut):
    """Several spare words: the exported signature must equal hwmodel.signature bit for bit, i.e. the
    spare words sit in allocation order (partitions last to first; inside a window conflict words
    ascending, then single-fault words ascending)."""
    if R < 3:
        return
    rng = random.Random(15)
    raw = {5: CMASK, 2: 1 << 7, 3: 1 << 9, 4: 1 << 11, 200: CMASK}
    ref = allocate(raw, CFG, 0)
    assert ref.repairable and len(ref.spare_words) >= 3, ref
    win = {w for w in ref.spare_words if w // CFG.win == 0}
    assert 5 in win and win & {2, 3, 4}, ref.spare_words      # a conflict word and a single-fault word of one window
    got = await bist(dut, raw, 0, rng)
    assert got["passed"] == 1, (got, ref)
    assert repair_state(dut) == (ref.steer, ref.spare_words)
    bits = await export_signature(dut)
    assert bits == signature(ref, CFG), (hex(bits), hex(signature(ref, CFG)))
    ecc_words = {w for w, m in raw.items() if w not in ref.spare_words
                 and effective(m, ref.steer[w // CFG.win], CFG.code_bits)}
    assert await user_check(dut, rng, ecc_words) == 0


@cocotb.test()
async def verify_failure(dut):
    """A fault that appears only during the verification pass must fail with code 2."""
    rng = random.Random(5)

    async def poison():
        while int(dut.dut.u_ctrl.state.value) != 14:   # P3_GO: verification march starts
            await FallingEdge(dut.clk)
        sram(dut).sa0[200].value = 0b11              # 2-bit stuck-at-0 inside the codeword

    cocotb.start_soon(poison())
    got = await bist(dut, {}, 0, rng)                  # clean map
    assert got["passed"] == 0 and got["code"] == 2, got


@cocotb.test()
async def map_changes_between_passes(dut):
    """New faults between the analysis and repair passes must never produce pass=1."""
    rng = random.Random(6)
    raw = {37: 1 << 5}

    async def mutate():
        while int(dut.dut.u_ctrl.state.value) != 6:    # DECIDE
            await FallingEdge(dut.clk)
        for a in range(50, 50 + R + 1):
            sram(dut).sa0[a].value = CMASK           # dead word lines, R+1 more than spares

    cocotb.start_soon(mutate())
    got = await bist(dut, raw, 0, rng)
    assert got["passed"] == 0 and got["code"] in (1, 2), got


@cocotb.test()
async def restart_without_reset(dut):
    """A second bist_start without reset must re-analyse from scratch (cfg_clear)."""
    rng = random.Random(9)
    raw_a = {100: CMASK}
    ref_a = allocate(raw_a, CFG, 0)
    assert ref_a.repairable and ref_a.spare_words
    got_a = await bist(dut, raw_a, 0, rng)
    assert got_a["passed"] == 1
    assert repair_state(dut) == (ref_a.steer, ref_a.spare_words)

    raw_b = {20: 1 << 3}                             # steering only: no spare words at all
    ref_b = allocate(raw_b, CFG, 0)
    assert ref_b.repairable and not ref_b.spare_words
    got_b = await bist(dut, raw_b, 0, rng, reset=False)
    tag = f"model={ref_b.repairable} rtl={got_b}"
    assert got_b["passed"] == 1, tag
    assert repair_state(dut) == (ref_b.steer, ref_b.spare_words), tag
    ecc_words = {w for w, m in raw_b.items()
                 if effective(m, ref_b.steer[w // CFG.win], CFG.code_bits)}
    assert await user_check(dut, rng, ecc_words) == 0, tag


@cocotb.test()
async def user_port_ignored_while_busy(dut):
    """User accesses during BIST are dropped: no read data, and the run is unaffected."""
    rng = random.Random(11)
    raw = {37: 1 << 5}
    ref = allocate(raw, CFG, 0)

    async def noise():
        while True:
            dut.req_en.value = rng.getrandbits(1)
            dut.req_we.value = rng.getrandbits(1)
            dut.req_addr.value = rng.getrandbits(AW)
            dut.req_wdata.value = rng.getrandbits(DW)
            await FallingEdge(dut.clk)
            if int(dut.bist_busy.value):
                assert int(dut.rvalid.value) == 0

    task = cocotb.start_soon(noise())
    got = await bist(dut, raw, 0, rng)
    task.kill()
    assert got["passed"] == 1, (got, ref)
    assert repair_state(dut) == (ref.steer, ref.spare_words)


async def write_word(dut, addr, data):
    dut.req_en.value, dut.req_we.value, dut.req_addr.value, dut.req_wdata.value = 1, 1, addr, data
    await FallingEdge(dut.clk)
    dut.req_en.value, dut.req_we.value = 0, 0
    await FallingEdge(dut.clk)          # the macro model has stored the word by now


async def read_word(dut, addr):
    dut.req_en.value, dut.req_we.value, dut.req_addr.value = 1, 0, addr
    await FallingEdge(dut.clk)
    dut.req_en.value = 0
    await FallingEdge(dut.clk)
    await FallingEdge(dut.clk)      # read data three clock edges after the request
    assert dut.rvalid.value == 1
    return int(dut.rdata.value), int(dut.rd_ce.value), int(dut.rd_ue.value)


def flip(dut, addr, mask):
    """Soft error: flip stored bits of the memory model behind the wrapper's back."""
    cell = sram(dut).mem[addr]
    cell.value = int(cell.value) ^ mask


@cocotb.test()
async def opposite_polarity_in_one_word(dut):
    """Stuck-at-0 and stuck-at-1 cells in one word: every read exposes only one of them (the test escape
    described in US 11,430,537).  The analyser must accumulate both, or it would leave the word to ECC."""
    rng = random.Random(12)
    cases = [
        ({40: 1 << 3 | 1 << 9}, {40: 1 << 3}),
        ({40: 1 << 3 | 1 << 9 | 1 << 20}, {40: 1 << 3 | 1 << 20}),
        ({40: 1 << 3 | 1 << 9, 41: 1 << 9 | 1 << 14, 42: 1 << 3 | 1 << 14}, {40: 1 << 3, 41: 1 << 14, 42: 1 << 3}),
        ({40: 1 << 3 | 1 << CW}, {40: 1 << CW}),     # the second cell is in spare column 0
    ]
    repairable = 0
    for raw, sa0 in cases:
        for budget in (0, 1):
            repairable += await compare(dut, raw, budget, rng, sa0=sa0)
    assert repairable >= 4


@cocotb.test()
async def budget_boundary(dut):
    """E ECC-reliant words are accepted with K = E and refused with K = E - 1."""
    rng = random.Random(13)
    raw = {16 + i: 1 << (i + 1) for i in range(R + 5)}   # one partition, a different column in every word
    ref = allocate(raw, CFG, 31)
    assert ref.repairable and ref.ecc_words == 3          # 2 columns steered, R spare words, 3 words left
    assert not await compare(dut, raw, 2, rng)
    assert await compare(dut, raw, 3, rng)


@cocotb.test()
async def soft_errors_after_repair(dut):
    """Bit flips in stored data: corrected in a clean word, detected when two accumulate, and only
    detected (not corrected) when one hits a word whose correction is spent on an active hard fault."""
    rng = random.Random(14)
    raw = {16 + i: 1 << (i + 1) for i in range(R + 3)}    # leaves exactly one word on ECC
    ref = allocate(raw, CFG, 1)
    assert ref.repairable and ref.ecc_words == 1
    got = await bist(dut, raw, 1, rng, sa0=dict(raw))      # every faulty cell is stuck at 0
    assert got["passed"] == 1 and got["ecc"] == 1, got
    (victim,) = [w for w, m in raw.items() if w not in ref.spare_words
                 and effective(m, ref.steer[w // CFG.win], CFG.code_bits)]
    col = raw[victim].bit_length() - 1                     # its remaining stuck-at-0 column: a data bit
    ones = DMASK

    await write_word(dut, victim, ones)                    # stored 1 on a stuck-at-0 cell: fault active
    assert await read_word(dut, victim) == (ones, 1, 0)
    flip(dut, victim, 1 << (DW - 1))                       # one soft error on top
    _, _, ue = await read_word(dut, victim)
    assert ue == 1                                         # detected, not correctable: the cost of repair by ECC

    masked = ones & ~(1 << col)
    await write_word(dut, victim, masked)                  # stored 0 on a stuck-at-0 cell: fault masked
    assert await read_word(dut, victim) == (masked, 0, 0)
    flip(dut, victim, 1 << (DW - 1))
    assert await read_word(dut, victim) == (masked, 1, 0)  # the same soft error is now corrected

    clean, data = 200, rng.getrandbits(DW)                 # a word without hard faults
    await write_word(dut, clean, data)
    assert await read_word(dut, clean) == (data, 0, 0)
    flip(dut, clean, 1 << 5)
    assert await read_word(dut, clean) == (data, 1, 0)
    flip(dut, clean, 1 << (CW - 2))                        # second flip, in a check bit
    _, _, ue = await read_word(dut, clean)
    assert ue == 1


@cocotb.test()
async def directed_cases(dut):
    rng = random.Random(1)
    assert await compare(dut, {}, 0, rng)
    assert await compare(dut, {37: 1 << 5}, 0, rng)                       # one cell: steered away, no ECC needed
    assert await compare(dut, {37: 1 << (CW + 1), 38: 1 << CW}, 0, rng)    # faults only in the spare columns
    assert await compare(dut, {100: CMASK, 101: CMASK}, 0, rng) == (R >= 2)  # dead word line: two spare words
    assert await compare(dut, {a: 1 << 12 for a in range(0, WORDS, 2)}, 0, rng)  # dead bit line in every partition
    assert await compare(dut, {37: 1 << (CW + 1) | 1 << 5}, 0, rng)        # spare column 1 is bad where it is needed
    both = {37: 1 << CW | 1 << 5, 38: 1 << (CW + 1) | 1 << 5}              # each spare column bad on one of the words
    assert await compare(dut, both, 0, rng) == (R >= 1)
    assert await compare(dut, both, 1, rng)
    three = {5: 1 << 1, 6: 1 << 2, 7: 1 << 3}                              # three columns in one partition
    assert await compare(dut, three, 1 if R == 0 else 0, rng) == (R >= 1)
    over = {16 + i: 1 << (i + 1) for i in range(R + 3)}                    # one single fault more than the spares can hide
    assert not await compare(dut, over, 0, rng)                            # ... exceeds a budget of 0
    assert await compare(dut, over, 1, rng)                                # ... fits a budget of 1
    dead = {a: CMASK for a in range(8, 8 + R + 1)}                         # one dead word too many
    assert not await compare(dut, dead, 31, rng)
    full = {a: CMASK for a in range(8, 8 + R)}                             # dead words take every spare word
    full[20] = 1 << 2 | 1 << 3 | 1 << 20 | 1 << 21                         # one more conflict word cannot fit
    assert not await compare(dut, full, 8, rng)
    assert await compare(dut, {100: CMASK, 103: CMASK}, 0, rng) == (R >= 2)  # non-adjacent dead words: spare allocation order must be right


@cocotb.test()
async def random_defect_maps(dut):
    rng = random.Random(int(os.environ.get("TB_SEED", "7")))
    n = int(os.environ.get("TB_MAPS", "24"))
    repaired = 0
    for _ in range(n):
        raw = sample(rng, GEOM, rng.randint(1, 24), MIXES[rng.choice(("cells", "mixed", "oehler_d2"))])
        repaired += await compare(dut, raw, rng.choice((0, 2, 8)), rng)
    dut._log.info("random maps: %d repairable, %d not", repaired, n - repaired)
    assert 0 < repaired < n


# ---------------------------------------------------------------------------------------------------------------
# ECC-budget audit (docs/05_architecture.md section 8): faults beyond stuck-at, expectations from triad.faultsim
# ---------------------------------------------------------------------------------------------------------------
from triad.faultsim import Coupling, Faults, Memory, run_bist  # noqa: E402

NBG_TB = int(os.environ.get("TB_NBG", "1"))
KIND_CODE = {"in": 0, "id": 1, "st": 2}


def fm_setup(dut, f):
    core = sram(dut)
    for a in range(WORDS):
        core.mem[a].value = 0
        core.tf_up[a].value = 0
        core.tf_down[a].value = 0
    for k in range(8):
        core.cp_valid[k].value = 0
    for k, c in enumerate(f.coupling):
        core.cp_valid[k].value = 1
        core.cp_kind[k].value = KIND_CODE[c.kind]
        core.cp_aw[k].value, core.cp_ab[k].value, core.cp_dir[k].value = c.aw, c.ab, c.dir
        core.cp_vw[k].value, core.cp_vb[k].value, core.cp_val[k].value = c.vw, c.vb, c.val
    core.fm_enable.value = 1


async def fm_off(dut):
    core = sram(dut)
    core.fm_enable.value = 0
    for k in range(8):
        core.cp_valid[k].value = 0
    await FallingEdge(dut.clk)      # let the writes take effect before the test ends


async def sweep(dut, rng):
    """Write every word (ascending), read it back; then the same with the complemented data."""
    first = [rng.getrandbits(DW) for _ in range(WORDS)]
    wrong = ue = 0
    ce = set()
    for data in (first, [d ^ DMASK for d in first]):
        for a in range(WORDS):
            dut.req_en.value, dut.req_we.value, dut.req_addr.value, dut.req_wdata.value = 1, 1, a, data[a]
            await FallingEdge(dut.clk)
        dut.req_we.value = 0
        for a in range(WORDS):
            dut.req_en.value, dut.req_addr.value = 1, a
            await FallingEdge(dut.clk)
            dut.req_en.value = 0
            await FallingEdge(dut.clk)
            await FallingEdge(dut.clk)
            wrong += int(dut.rdata.value) != data[a]
            ue += int(dut.rd_ue.value)
            if int(dut.rd_ce.value):
                ce.add(a)
    return wrong, ue, ce


async def fm_case(dut, f, k, rng):
    """Run the BIST on the faults `f` (stuck-at, coupling) and compare every observable with faultsim."""
    fm_setup(dut, f)
    raw = {a: f.sa0.get(a, 0) | f.sa1.get(a, 0) for a in set(f.sa0) | set(f.sa1)}
    sa0 = {a: f.sa0.get(a, 0) for a in raw}
    ref, _ = run_bist(Memory(WORDS, PW, f), CFG, DW, k, NBG_TB)
    got = await bist(dut, raw, k, rng, sa0=sa0)
    tag = f"K={k} faultsim pass={ref.passed} code={ref.code} ecc={ref.ecc_words} rtl={got}"
    assert got["passed"] == int(ref.passed) and got["code"] == ref.code, tag
    if ref.code != 1:
        assert got["ecc"] == ref.ecc_words and got["spares"] == len(ref.spare_order), tag
        steer, words = repair_state(dut)
        assert tuple(tuple(p) for p in steer) == tuple(tuple(p) for p in ref.steer) and words == frozenset(ref.spare_order), tag
    return got, ref


def cross_coupling(kind="in", dir_=1, val=0, vbit=7):
    """An aggressor in the last partition and a victim word in the first: no single-partition pass sees both."""
    return Coupling(kind, WORDS - 8, 5, dir_, 3, vbit, val)


@cocotb.test()
async def audit_cross_partition_coupling(dut):
    """One inversion coupling fault across two partitions: K = 0 fails with code 3; K = 8 passes with one ECC word."""
    rng = random.Random(21)
    try:
        f = Faults(); f.coupling.append(cross_coupling())
        got, ref = await fm_case(dut, f, 0, rng)
        assert got["code"] == 3 and got["passed"] == 0, got
        f = Faults(); f.coupling.append(cross_coupling())
        got, ref = await fm_case(dut, f, 8, rng)
        assert got["passed"] == 1 and got["ecc"] == 1, got
        wrong, ue, ce = await sweep(dut, rng)
        assert wrong == 0 and ue == 0 and ce == {3}, (wrong, ue, ce)
    finally:
        await fm_off(dut)


@cocotb.test()
async def audit_rejects_at_aud_end(dut):
    """A cross-partition coupling at K = 0 must be rejected when the audit ends, before pass 3 starts: the audit pass
    marches the whole memory, finds the unplanned ECC word and the budget already overflows there.  Asserting that
    P3_GO (state 14) is never entered distinguishes this from a rejection that pass 3 would produce on its own.
    At K = 8 the memory passes and pass 3 does run (positive control of the state watch)."""
    rng = random.Random(29)
    seen = set()

    async def watch():
        while True:
            await FallingEdge(dut.clk)
            if dut.dut.u_ctrl.state.value.is_resolvable:
                seen.add(int(dut.dut.u_ctrl.state.value))

    try:
        wt = cocotb.start_soon(watch())
        f = Faults(); f.coupling.append(cross_coupling())
        got, ref = await fm_case(dut, f, 0, rng)
        assert got["passed"] == 0 and got["code"] == 3, got
        assert 14 not in seen, "pass 3 started: the rejection did not happen at the end of the audit"
        f = Faults(); f.coupling.append(cross_coupling())
        got, ref = await fm_case(dut, f, 8, rng)
        wt.kill()
        assert got["passed"] == 1 and got["ecc"] == 1, got
        assert 14 in seen, "pass 3 never ran at K = 8: the state watch is broken"
    finally:
        await fm_off(dut)


@cocotb.test()
async def audit_victim_has_spare_word(dut):
    """The victim word also has a multi-bit stuck-at fault, so it takes a spare word: nothing is counted at K = 0."""
    rng = random.Random(22)
    try:
        f = Faults(); f.sa0[3] = 0b11110
        f.coupling.append(cross_coupling())
        got, ref = await fm_case(dut, f, 0, rng)
        assert got["passed"] == 1 and got["ecc"] == 0 and got["spares"] >= 1, got
    finally:
        await fm_off(dut)


@cocotb.test()
async def audit_two_victims_in_one_word(dut):
    """Two victims in one word from one aggressor: the audit sees two effective faulty bits, code 2."""
    rng = random.Random(23)
    try:
        f = Faults()
        f.coupling += [cross_coupling(vbit=7), Coupling("in", WORDS - 8, 5, 1, 3, 9, 0)]
        got, ref = await fm_case(dut, f, 8, rng)
        assert got["passed"] == 0 and got["code"] == 2, got
    finally:
        await fm_off(dut)


def planned_singles(n):
    """n single-fault words with distinct columns in the second partition: R spare words and the two spare columns hide
    R + 2 of them, the others are planned ECC words."""
    f = Faults()
    for i in range(n):
        f.sa0[CFG.win + i] = 1 << (1 + i % 28)
    return f


@cocotb.test()
async def audit_planned_plus_unplanned(dut):
    """Planned ECC words plus one unplanned: passes at K = planned + 1 (count planned + 1), code 3 at K = planned."""
    rng = random.Random(24)
    try:
        def mk():
            f = planned_singles(R + 3)
            f.coupling.append(cross_coupling())
            return f
        ref8, _ = run_bist(Memory(WORDS, PW, mk()), CFG, DW, 8, NBG_TB)
        planned = ref8.planned
        assert planned >= 1 and ref8.counted == planned + 1, (planned, ref8.counted)
        got, _ = await fm_case(dut, mk(), planned + 1, rng)
        assert got["passed"] == 1 and got["ecc"] == planned + 1, got
        got, _ = await fm_case(dut, mk(), planned, rng)
        assert got["passed"] == 0 and got["code"] == 3, got
    finally:
        await fm_off(dut)


@cocotb.test()
async def audit_overflow(dut):
    """31 planned ECC words at K = 31 plus one unplanned victim: the 32nd distinct word overflows the store, code 3."""
    rng = random.Random(25)
    try:
        n, planned = R + 3, 0
        while True:
            f = planned_singles(n)
            planned = run_bist(Memory(WORDS, PW, f), CFG, DW, 31, NBG_TB)[0].planned
            if planned >= 31 or n >= CFG.win:
                break
            n += 1
        # spread over further partitions when one partition is not enough
        extra = 0
        while planned < 31 and extra < 4 * CFG.win:
            f = planned_singles(min(n, CFG.win))
            for j in range(extra):
                f.sa0[2 * CFG.win + j] = 1 << (1 + j % 28)
            planned = run_bist(Memory(WORDS, PW, f), CFG, DW, 31, NBG_TB)[0].planned
            extra += 1
        assert planned == 31, planned
        f.coupling.append(cross_coupling())
        got, ref = await fm_case(dut, f, 31, rng)
        assert got["passed"] == 0 and got["code"] == 3, got
    finally:
        await fm_off(dut)


@cocotb.test()
async def audit_fault_free(dut):
    """A fault-free memory passes with stat_ecc_words = 0, and the audit pass runs even though pass 1 saw nothing."""
    rng = random.Random(26)
    seen = []

    async def watch():
        while True:
            await FallingEdge(dut.clk)
            if not dut.dut.u_ctrl.state.value.is_resolvable:
                continue
            seen.append(int(dut.dut.u_ctrl.state.value))

    w = cocotb.start_soon(watch())
    got = await bist(dut, {}, 0, rng)
    w.kill()
    assert got["passed"] == 1 and got["code"] == 0 and got["ecc"] == 0, got
    assert 16 in seen and 17 in seen and 18 in seen and 19 in seen, "audit states not visited"


@cocotb.test()
async def audit_seed_needed(dut):
    """A planned ECC word that only some data backgrounds reveal (an id coupling fault inside one word): the solid-background
    audit cannot find it, so the seeding of the store from pass 2 counts it.  With one unplanned victim in addition the budget
    K = planned fails in the audit (code 3, pass 3 never starts); K = planned + 1 passes with planned + 1 words.
    Needs several backgrounds (TB_NBG >= 2, run by tb/regress.sh with NBG = 6)."""
    if NBG_TB < 2:
        dut._log.info("audit_seed_needed skipped: needs TB_NBG >= 2")
        return
    rng = random.Random(27)
    base = CFG.win
    found = None
    for n in range(R + 3, R + 7):
        f = Faults()
        for i in range(n - 1):
            f.sa0[base + i] = 1 << (1 + i)
        w = base + n - 1
        f.coupling.append(Coupling("id", w, 12, 1, w, 13, 1))
        f.coupling.append(cross_coupling())
        ref, _ = run_bist(Memory(WORDS, PW, f), CFG, DW, 8, NBG_TB)
        if ref.passed and ref.planned >= 1 and w in ref.store[:ref.planned] and ref.counted == ref.planned + 1:
            found = (f, w, ref.planned)
            break
    assert found, "no map with the id-coupling word planned for the ECC"
    f, w, planned = found

    def mk():
        g = Faults()
        g.sa0, g.coupling = dict(f.sa0), list(f.coupling)
        return g

    seen = set()

    async def watch():
        while True:
            await FallingEdge(dut.clk)
            if dut.dut.u_ctrl.state.value.is_resolvable:
                seen.add(int(dut.dut.u_ctrl.state.value))

    try:
        wt = cocotb.start_soon(watch())
        got, _ = await fm_case(dut, mk(), planned, rng)
        wt.kill()
        assert got["passed"] == 0 and got["code"] == 3, got
        assert 14 not in seen, "pass 3 started: the planned word was not counted when the audit ended"
        got, _ = await fm_case(dut, mk(), planned + 1, rng)
        assert got["passed"] == 1 and got["ecc"] == planned + 1, got
    finally:
        await fm_off(dut)


@cocotb.test()
async def audit_pass3_records(dut):
    """A single stuck-at cell that appears when pass 3 starts (as in verify_failure) can only be counted from the corrected reads of
    pass 3: K = 0 fails with code 3 and one ECC word, K = 1 passes with stat_ecc_words = 1, and in both cases P3_MARCH is
    reached (the verdict is made in P3_END).  faultsim has no late-activation hook, so the expected values are the literals
    of the RTL behaviour verified in handoff A/B, not model predictions."""
    rng = random.Random(28)
    vic = 3 * WORDS // 4 + 4
    seen = set()

    async def poison():
        while True:
            await FallingEdge(dut.clk)
            if dut.dut.u_ctrl.state.value.is_resolvable and int(dut.dut.u_ctrl.state.value) == 14:   # P3_GO
                sram(dut).sa0[vic].value = 1 << 5
                return

    async def watch():
        while True:
            await FallingEdge(dut.clk)
            if dut.dut.u_ctrl.state.value.is_resolvable:
                seen.add(int(dut.dut.u_ctrl.state.value))

    for k, ok in ((0, False), (1, True)):
        seen.clear()
        wt = cocotb.start_soon(watch())
        p = cocotb.start_soon(poison())
        got = await bist(dut, {}, k, rng)
        p.kill()
        wt.kill()
        assert 15 in seen, "pass 3 never marched: the rejection did not happen in P3_END"
        if ok:
            assert got["passed"] == 1 and got["code"] == 0 and got["ecc"] == 1, got
        else:
            assert got["passed"] == 0 and got["code"] == 3 and got["ecc"] == 1, got


# ---------------------------------------------------------------------------------------------------------------
# phase-12 options: SKIP_CLEAN / CLK_GATE cycle time against the sequencer model
# ---------------------------------------------------------------------------------------------------------------
from triad.bisttime import TAIL_MAX, bist_cycles, faulty_partitions  # noqa: E402


async def bist_timed(dut, raw, budget, rng, reset=True):
    """bist() plus the cycle count of tb/bist_time.sh: clock periods from the one in which
    bist_start is sampled until the one in which bist_done is high."""
    for a in range(WORDS):
        m = raw.get(a, 0)
        pol = rng.getrandbits(PW)
        sram(dut).sa0[a].value = m & pol
        sram(dut).sa1[a].value = m & ~pol
    for name in ("bist_start", "req_en", "req_we", "req_addr", "req_wdata", "sig_shift", "sig_in"):
        getattr(dut, name).value = 0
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
    cyc = 1
    for _ in range(4_000_000):
        if dut.bist_done.value == 1:
            break
        cyc += 1
        await FallingEdge(dut.clk)
    assert dut.bist_done.value == 1, "bist_done never rose"
    await FallingEdge(dut.clk)
    return cyc, dict(passed=int(dut.bist_pass.value), code=int(dut.stat_fail_code.value),
                     ecc=int(dut.stat_ecc_words.value), spares=int(dut.stat_spare_words.value))


@cocotb.test()
async def skip_clean_time(dut):
    """BIST cycle counts against triad.bisttime for a clean memory and a two-partition map.

    (i) clean memory after reset and (iii) a restart on a clean memory without reset must match
    the model exactly; (ii) the two-fault map has ECC words, so the store may hold the sequencer
    up to TAIL_MAX cycles past the model."""
    try:
        skip = int(dut.dut.SKIP_CLEAN.value)
    except (AttributeError, ValueError):
        skip = int(os.environ.get("TB_SKIP", "0"))
    nbg = NBG_TB
    rng = random.Random(51)

    clean = bist_cycles(CFG, nbg, frozenset(), True, skip_clean=bool(skip))
    got, st = await bist_timed(dut, {}, 0, rng)
    assert st["passed"] == 1 and st["code"] == 0, st
    assert got == clean, f"clean memory: rtl={got} model={clean} (SKIP_CLEAN={skip})"

    raw = {37: 1 << 5, 200: 1 << 2}
    model = bist_cycles(CFG, nbg, faulty_partitions(raw, CFG), True, skip_clean=bool(skip))
    got, st = await bist_timed(dut, raw, 2, rng)
    assert st["passed"] == 1 and st["code"] == 0, st
    assert 0 <= got - model <= TAIL_MAX, f"two-fault map: rtl={got} model={model} (SKIP_CLEAN={skip})"

    got, st = await bist_timed(dut, {}, 0, rng, reset=False)
    assert st["passed"] == 1 and st["code"] == 0, st
    assert got == clean, f"restart on clean memory: rtl={got} model={clean} (SKIP_CLEAN={skip})"
