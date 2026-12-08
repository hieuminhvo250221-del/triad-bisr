"""cocotb tests of TRIAD-L (tb/life_tb.v): in-field scrubbing, hard/soft classification, promotion
and the race rules between the user port and the scrubber.  Environment: TB_DW (24 or 32), TB_PBITS, TB_R."""
import os
import random

import cocotb
from cocotb.triggers import FallingEdge, RisingEdge, with_timeout

from triad.defects import MIXES, Geometry, sample
from triad.hwmodel import HwConfig, allocate, check, from_signature
from triad.scrub import HARD_ECC, PROMOTED, SOFT, UE, ScrubCfg, ScrubState, scrub_pass

AW = 8
DW = int(os.environ.get("TB_DW", "24"))
PBITS = int(os.environ.get("TB_PBITS", "4"))
R = int(os.environ.get("TB_R", "2"))
WORDS = 1 << AW
CW = DW + (6 if DW == 24 else 7)
PW = CW + 2
CMASK = (1 << CW) - 1
DMASK = (1 << DW) - 1
CFG = HwConfig(words=WORDS, code_bits=CW, pbits=PBITS, rows=R)
SC = ScrubCfg(words=WORDS, dw=DW, pbits=PBITS, rows=R)
GEOM = Geometry(WORDS, PW, 2)
SIG_LEN = 2 * CFG.selw * CFG.parts + (CFG.aw + 1) * R
KINDS = ("SOFT", "PROMOTED", "HARD_ECC", "UE")

SA0 = [0] * WORDS   # mirror of the injected stuck-at masks (the memory model only offers write access)
SA1 = [0] * WORDS


def core(dut):
    mem = dut.dut.u_mem
    for scope in ("g_real", "g_real512", "g_generic"):
        try:
            return getattr(mem, scope).u_sram.u_core
        except AttributeError:
            continue
    raise AttributeError("no SRAM scope in u_mem")


def sval(sig):
    try:
        return int(sig.value)
    except ValueError:
        return 0


class Mon:
    """Cycle counter and event log; one cycle = one falling-edge sample."""

    def __init__(self, dut):
        self.dut, self.cycle, self.events, self.dones = dut, 0, [], []
        self.task = cocotb.start_soon(self.run())

    async def run(self):
        d = self.dut
        while True:
            await FallingEdge(d.clk)
            self.cycle += 1
            if sval(d.ev_valid):
                self.events.append((sval(d.ev_addr), sval(d.ev_kind), self.cycle))
            if sval(d.scrub_done):
                self.dones.append(self.cycle)

    def kill(self):
        self.task.kill()


def pairs(mon, n0=0):
    return [(a, k) for a, k, _ in mon.events[n0:]]


def set_fault(dut, a, sa0, sa1):
    SA0[a], SA1[a] = sa0, sa1
    c = core(dut)
    c.sa0[a].value = sa0
    c.sa1[a].value = sa1


def clear_faults(dut):
    for a in range(WORDS):
        if SA0[a] or SA1[a]:
            set_fault(dut, a, 0, 0)


def flip(dut, a, bit):
    cell = core(dut).mem[a]
    cell.value = int(cell.value) ^ (1 << bit)


def hard(dut, a, bit):
    """Stuck-at fault on `bit` of the stored word of a, opposite to the stored value (active)."""
    v = int(core(dut).mem[a].value) >> bit & 1
    set_fault(dut, a, SA0[a] | (1 << bit if v else 0), SA1[a] | (0 if v else 1 << bit))


def idle_inputs(dut):
    for name in ("bist_start", "req_en", "req_we", "req_addr", "req_wdata", "sig_shift", "sig_in",
                 "scrub_start", "cfg_promote"):
        getattr(dut, name).value = 0


async def reset(dut):
    idle_inputs(dut)
    dut.rst_n.value = 0
    for _ in range(3):
        await FallingEdge(dut.clk)
    dut.rst_n.value = 1
    await FallingEdge(dut.clk)


async def bist(dut, raw, budget, rng):
    for a in range(WORDS):
        m = raw.get(a, 0)
        pol = rng.getrandbits(PW)
        set_fault(dut, a, m & pol, m & ~pol & CMASK_PW)
    idle_inputs(dut)
    dut.cfg_k.value = budget
    await reset(dut)
    dut.bist_start.value = 1
    await FallingEdge(dut.clk)
    dut.bist_start.value = 0
    await with_timeout(RisingEdge(dut.bist_done), 60, "ms")
    await FallingEdge(dut.clk)
    return dict(passed=int(dut.bist_pass.value), code=int(dut.stat_fail_code.value),
                ecc=int(dut.stat_ecc_words.value), spares=int(dut.stat_spare_words.value))


CMASK_PW = (1 << PW) - 1


async def fresh(dut, rng, k=31):
    """Clean chip (no manufacturing faults): reset instead of a BIST, then fill every word."""
    clear_faults(dut)
    dut.cfg_k.value = k
    await reset(dut)
    return await fill(dut, rng)


async def fill(dut, rng):
    data = [rng.getrandbits(DW) for _ in range(WORDS)]
    for a in range(WORDS):
        dut.req_en.value, dut.req_we.value, dut.req_addr.value, dut.req_wdata.value = 1, 1, a, data[a]
        await FallingEdge(dut.clk)
    dut.req_en.value, dut.req_we.value = 0, 0
    for _ in range(3):
        await FallingEdge(dut.clk)
    return data


async def write_word(dut, a, d):
    dut.req_en.value, dut.req_we.value, dut.req_addr.value, dut.req_wdata.value = 1, 1, a, d
    await FallingEdge(dut.clk)
    dut.req_en.value, dut.req_we.value = 0, 0
    await FallingEdge(dut.clk)


async def read_word(dut, a):
    dut.req_en.value, dut.req_we.value, dut.req_addr.value = 1, 0, a
    await FallingEdge(dut.clk)
    dut.req_en.value = 0
    await FallingEdge(dut.clk)
    await FallingEdge(dut.clk)
    assert int(dut.rvalid.value) == 1
    return int(dut.rdata.value), int(dut.rd_ce.value), int(dut.rd_ue.value)


def repair_state(dut):
    s0, s1 = int(dut.dut.u_dpath.sel0_flat.value), int(dut.dut.u_dpath.sel1_flat.value)
    sw = CFG.selw
    dec = lambda v: (v & (1 << (sw - 1)) - 1) if v & 1 << (sw - 1) else None
    steer = tuple((dec(s0 >> sw * p & (1 << sw) - 1), dec(s1 >> sw * p & (1 << sw) - 1)) for p in range(CFG.parts))
    valid, addr = int(dut.dut.u_dpath.sw_valid.value), int(dut.dut.u_dpath.sw_addr.value)
    order = [addr >> CFG.aw * i & (1 << CFG.aw) - 1 for i in range(R) if valid >> i & 1]
    return steer, order


def snapshot(dut) -> ScrubState:
    """The array, steering table and spare words of the RTL as a scrub-model state."""
    c = core(dut)
    steer, order = repair_state(dut)
    sw_data = int(dut.dut.u_dpath.sw_data.value)
    spares = [(a, sw_data >> CW * i & CMASK) for i, a in enumerate(order)]
    return ScrubState(SC, [int(c.mem[a].value) for a in range(WORDS)], list(SA0), list(SA1), steer, spares)


async def run_pass(dut, mon, promote, timeout=12000):
    n0 = len(mon.events)
    d0 = len(mon.dones)
    dut.cfg_promote.value = promote
    dut.scrub_start.value = 1
    for _ in range(50):
        await FallingEdge(dut.clk)
        if int(dut.scrub_busy.value):
            break
    else:
        raise AssertionError("scrub did not start")
    dut.scrub_start.value = 0
    t0 = mon.cycle
    while len(mon.dones) == d0:
        await FallingEdge(dut.clk)
        assert mon.cycle - t0 < timeout, "scrub pass does not finish"
    await FallingEdge(dut.clk)
    run_pass.cycles = mon.dones[d0] - t0
    return pairs(mon, n0)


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


def stored_ok(dut, a, expect):
    data, ce, ue = snapshot(dut).read(a)
    return data == expect and not ue


@cocotb.test()
async def t01_clean_pass(dut):
    rng = random.Random(101)
    mon = Mon(dut)
    await fresh(dut, rng)
    before = [int(core(dut).mem[a].value) for a in range(WORDS)]
    ev = await run_pass(dut, mon, 1)
    after = [int(core(dut).mem[a].value) for a in range(WORDS)]
    dut._log.info("clean pass: %d cycles for %d words", run_pass.cycles, WORDS)
    assert ev == [] and len(mon.dones) == 1 and before == after
    assert int(dut.stat_soft.value) == 0 and int(dut.budget_alarm.value) == 0 and int(dut.scrub_ue.value) == 0
    mon.kill()


@cocotb.test()
async def t02_soft_flip(dut):
    rng = random.Random(102)
    mon = Mon(dut)
    data = await fresh(dut, rng)
    before = int(core(dut).mem[77].value)
    flip(dut, 77, 9)
    ev = await run_pass(dut, mon, 1)
    assert ev == [(77, SOFT)], ev
    assert int(core(dut).mem[77].value) == before and int(dut.stat_soft.value) == 1
    assert await read_word(dut, 77) == (data[77], 0, 0)
    assert await run_pass(dut, mon, 1) == [] and int(dut.stat_soft.value) == 1
    mon.kill()


@cocotb.test()
async def t03_hard_fault_promoted(dut):
    rng = random.Random(103)
    mon = Mon(dut)
    data = await fresh(dut, rng)
    hard(dut, 130, 5)
    ev = await run_pass(dut, mon, 1)
    assert ev == [(130, PROMOTED)], ev
    assert int(dut.stat_promoted.value) == 1 and int(dut.stat_spare_words.value) == 1
    assert await read_word(dut, 130) == (data[130], 0, 0)          # served from the spare word: no correction
    bits = await export_signature(dut)
    assert 130 in from_signature(bits, CFG)[1]
    assert await run_pass(dut, mon, 1) == []
    mon.kill()


@cocotb.test()
async def t04_hard_fault_left_to_ecc_and_alarm(dut):
    rng = random.Random(104)
    mon = Mon(dut)
    data = await fresh(dut, rng, k=0)
    hard(dut, 130, 5)
    assert await run_pass(dut, mon, 0) == [(130, HARD_ECC)]
    assert int(dut.stat_ecc_field.value) == 1 and int(dut.budget_alarm.value) == 1     # K = 0
    assert int(dut.stat_spare_words.value) == 0
    dut.cfg_k.value = 1
    assert await run_pass(dut, mon, 0) == [(130, HARD_ECC)]
    assert int(dut.stat_ecc_field.value) == 1 and int(dut.budget_alarm.value) == 0     # K = 1
    assert await read_word(dut, 130) == (data[130], 1, 0)
    mon.kill()


@cocotb.test()
async def t05_masked_hard_fault(dut):
    rng = random.Random(105)
    mon = Mon(dut)
    data = await fresh(dut, rng)
    v = int(core(dut).mem[90].value) >> 6 & 1
    set_fault(dut, 90, (1 << 6) if v == 0 else 0, (1 << 6) if v else 0)      # stuck at the stored value
    assert await run_pass(dut, mon, 1) == []
    await write_word(dut, 90, data[90] ^ (1 << 6))                             # the complement exposes it
    assert await run_pass(dut, mon, 0) == [(90, HARD_ECC)]
    mon.kill()


@cocotb.test()
async def t06_hard_plus_soft_is_uncorrectable(dut):
    rng = random.Random(106)
    mon = Mon(dut)
    await fresh(dut, rng)
    hard(dut, 60, 3)
    flip(dut, 60, 11)
    ev = await run_pass(dut, mon, 1)
    assert ev == [(60, UE)], ev
    assert int(dut.scrub_ue.value) == 1 and int(dut.scrub_ue_addr.value) == 60
    mon.kill()


@cocotb.test()
async def t07_three_hard_words_two_spares(dut):
    rng = random.Random(107)
    mon = Mon(dut)
    await fresh(dut, rng)
    for a in (40, 120, 200):
        hard(dut, a, 4)
    ev = await run_pass(dut, mon, 1)
    exp = [(40, PROMOTED), (120, PROMOTED), (200, HARD_ECC)] if R == 2 else None
    if exp:
        assert ev == exp, ev
    assert int(dut.stat_promoted.value) == min(R, 3) and int(dut.stat_ecc_field.value) == max(0, 3 - R)
    mon.kill()


async def collision(dut, mon, rng, a, offset, new, kind, promote=1):
    """Drive one user access to `a` `offset` cycles from the scrubber's read of a.  Returns the read result."""
    dut.cfg_promote.value = promote
    dut.scrub_start.value = 1
    result = {}
    for _ in range(3000):                                     # RD of the predecessor
        await FallingEdge(dut.clk)
        if int(dut.dut.u_scrub.s_en.value) and int(dut.dut.u_scrub.s_addr.value) == a - 1:
            break
    else:
        raise AssertionError("scrub pointer never reached a-1")
    dut.scrub_start.value = 0
    for _ in range(5 + offset):
        await FallingEdge(dut.clk)
    dut.req_en.value, dut.req_addr.value = 1, a
    dut.req_we.value = 1 if kind == "write" else 0
    dut.req_wdata.value = new
    await FallingEdge(dut.clk)
    dut.req_en.value, dut.req_we.value = 0, 0
    if kind == "read":
        await FallingEdge(dut.clk)
        await FallingEdge(dut.clk)
        assert int(dut.rvalid.value) == 1
        result = (int(dut.rdata.value), int(dut.rd_ue.value))
    d0 = len(mon.dones)
    while len(mon.dones) == d0 or int(dut.scrub_busy.value):
        await FallingEdge(dut.clk)
    await FallingEdge(dut.clk)
    return result


async def race_sweep(dut, variant, kind, seed):
    rng = random.Random(seed)
    mon = Mon(dut)
    a = 100
    for offset in range(-3, 15):
        data = await fresh(dut, rng)
        if variant == "soft":
            flip(dut, a, 7)
        else:
            hard(dut, a, 7)
        new = rng.getrandbits(DW)
        if kind == "read":
            new = data[a]
        n0 = len(mon.events)
        res = await collision(dut, mon, rng, a, offset, new, kind)
        tag = f"{variant}/{kind} offset {offset}: events {pairs(mon, n0)}"
        if kind == "write":
            d, ce, ue = await read_word(dut, a)
            assert d == new and ue == 0, tag
            assert stored_ok(dut, a, new), tag
        else:
            assert res[0] == data[a] and res[1] == 0, tag + f" read {res}"
            d, ce, ue = await read_word(dut, a)
            assert d == data[a] and ue == 0, tag
        assert int(dut.scrub_ue.value) == 0, tag
        _, order = repair_state(dut)
        assert all(ad in order for ad, k in pairs(mon, n0) if k == PROMOTED), tag + " (PROMOTED event without a spare word)"
        assert int(dut.stat_promoted.value) <= len(order), tag
    mon.kill()


@cocotb.test()
async def t08a_race_write_soft(dut):
    await race_sweep(dut, "soft", "write", 108)


@cocotb.test()
async def t08b_race_write_hard(dut):
    await race_sweep(dut, "hard", "write", 208)


@cocotb.test()
async def t08c_race_read_soft(dut):
    await race_sweep(dut, "soft", "read", 308)


@cocotb.test()
async def t08d_race_read_hard(dut):
    await race_sweep(dut, "hard", "read", 408)


@cocotb.test()
async def t09_same_cycle_collision_no_false_event(dut):
    rng = random.Random(109)
    mon = Mon(dut)
    data = await fresh(dut, rng)
    a = 100
    n0 = len(mon.events)
    await collision(dut, mon, rng, a, 0, rng.getrandbits(DW), "write")
    assert pairs(mon, n0) == [], pairs(mon, n0)
    assert int(dut.scrub_ue.value) == 0
    mon.kill()


@cocotb.test()
async def t10_bist_aborts_pass_and_reallocates(dut):
    rng = random.Random(110)
    mon = Mon(dut)
    raw0 = {37: 1 << 5, 150: CMASK}
    got = await bist(dut, raw0, 8, rng)
    assert got["passed"] == 1, got
    data = await fill(dut, rng)
    hard(dut, 20, 4)
    assert await run_pass(dut, mon, 1) == [(20, PROMOTED)]
    flip(dut, 33, 2)
    dut.cfg_promote.value = 1
    dut.scrub_start.value = 1
    for _ in range(300):
        await FallingEdge(dut.clk)
    assert int(dut.scrub_busy.value) == 1
    d0 = len(mon.dones)
    dut.bist_start.value = 1
    await FallingEdge(dut.clk)
    dut.bist_start.value = 0
    dut.scrub_start.value = 0
    await FallingEdge(dut.clk)
    assert int(dut.scrub_busy.value) == 0 and len(mon.dones) == d0
    await with_timeout(RisingEdge(dut.bist_done), 60, "ms")
    await FallingEdge(dut.clk)
    assert int(dut.bist_pass.value) == 1
    assert int(dut.stat_soft.value) == 0 and int(dut.stat_promoted.value) == 0 and int(dut.scrub_ue.value) == 0
    total = dict(raw0)
    total[20] = total.get(20, 0) | (1 << 4)
    ref = allocate(total, CFG, 8)
    assert ref.repairable
    assert repair_state(dut) == (ref.steer, list(ref.spare_order) if ref.spare_order else sorted(ref.spare_words))
    mon.kill()


@cocotb.test()
async def t11_spare_flip_flop_upset_is_rewritten(dut):
    rng = random.Random(111)
    mon = Mon(dut)
    data = await fresh(dut, rng)
    hard(dut, 70, 3)
    assert await run_pass(dut, mon, 1) == [(70, PROMOTED)]
    sw = dut.dut.u_dpath.sw_data
    sw.value = int(sw.value) ^ (1 << 2)
    ev = await run_pass(dut, mon, 1)
    assert ev == [(70, SOFT)], ev
    assert await read_word(dut, 70) == (data[70], 0, 0)
    mon.kill()


@cocotb.test()
async def t12_manufacturing_repairs_then_one_pass_matches_model(dut):
    rng = random.Random(112)
    mon = Mon(dut)
    raw = {16 + i: 1 << (i + 1) for i in range(R + 3)}
    ref = allocate(raw, CFG, 1)
    assert ref.repairable and ref.ecc_words >= 1
    got = await bist(dut, raw, 1, rng)
    assert got["passed"] == 1 and got["ecc"] == ref.ecc_words, (got, ref)
    data = await fill(dut, rng)
    flip(dut, 200, 4)
    flip(dut, 5, 8)
    hard(dut, 99, 6)
    dut.cfg_k.value = 1
    await FallingEdge(dut.clk)      # let the backdoor writes take effect
    model = snapshot(dut)
    exp = scrub_pass(model, True, 1)
    ev = await run_pass(dut, mon, 1)
    assert ev == exp.events, (ev, exp.events)
    assert int(dut.stat_ecc_field.value) == exp.pass_ecc and int(dut.budget_alarm.value) == int(exp.budget_alarm)
    assert int(dut.stat_soft.value) == exp.soft and int(dut.stat_promoted.value) == exp.promoted
    after = snapshot(dut)
    assert after.spares == model.spares and after.steer == model.steer
    mon.kill()


@cocotb.test()
async def t13_continuous_mode_with_traffic(dut):
    rng = random.Random(113)
    mon = Mon(dut)
    data = await fresh(dut, rng)
    flip(dut, 10, 3)
    dut.cfg_promote.value = 1
    dut.scrub_start.value = 1
    pend = []
    bad = 0
    for cyc in range(8000):
        a = rng.randrange(WORDS)
        write = rng.random() < 0.3
        dut.req_en.value, dut.req_we.value, dut.req_addr.value = 1, int(write), a
        if write:
            data[a] = rng.getrandbits(DW)
            dut.req_wdata.value = data[a]
        else:
            pend.append((cyc + 3, a, data[a]))
        await FallingEdge(dut.clk)
        if int(dut.rvalid.value):
            exp = pend.pop(0)
            bad += int(dut.rdata.value) != exp[2] or int(dut.rd_ue.value)
    dut.req_en.value = 0
    assert bad == 0
    assert len(mon.dones) >= 3, mon.dones
    dut.scrub_start.value = 0
    mon.kill()


@cocotb.test()
async def t14_spare_word_upset_again_between_write_back_and_second_read(dut):
    """A spare-mapped word whose spare flip-flops are upset again after the write-back shows a correctable
    error on the second read: HARD_ECC, no second spare word for the same address."""
    if R < 2:
        return
    rng = random.Random(114)
    mon = Mon(dut)
    data = await fresh(dut, rng)
    a = 70
    hard(dut, a, 3)
    assert await run_pass(dut, mon, 1) == [(a, PROMOTED)]
    spares_before = int(dut.stat_spare_words.value)
    sw = dut.dut.u_dpath.sw_data
    sw.value = int(sw.value) ^ (1 << 2)                       # first upset of the spare word
    n0 = len(mon.events)
    d0 = len(mon.dones)
    dut.cfg_promote.value = 1
    dut.scrub_start.value = 1
    for _ in range(50):
        await FallingEdge(dut.clk)
        if sval(dut.scrub_busy):
            break
    dut.scrub_start.value = 0
    for _ in range(3000):                                     # the write-back of a
        await FallingEdge(dut.clk)
        if sval(dut.dut.u_scrub.wb_en) and sval(dut.dut.u_scrub.wb_addr) == a:
            break
    else:
        raise AssertionError("no write-back of the spare-mapped word")
    await FallingEdge(dut.clk)                                # the write-back has landed in the spare word
    sw.value = int(sw.value) ^ (1 << 5)                       # second upset before the second read is captured
    while len(mon.dones) == d0:
        await FallingEdge(dut.clk)
    await FallingEdge(dut.clk)
    assert pairs(mon, n0) == [(a, HARD_ECC)], pairs(mon, n0)
    assert int(dut.stat_spare_words.value) == spares_before
    _, order = repair_state(dut)
    assert order.count(a) == 1 and len(order) == spares_before, order
    d, ce, ue = await read_word(dut, a)
    assert d == data[a] and ue == 0
    mon.kill()


@cocotb.test()
async def t15_scrub_read_cycle_of_an_address(dut):
    """Timing used by tb/test_gls_life.py (the routed netlist hides its state): on a clean memory the scrubber reads
    address a in the cycle `5 * a` after the cycle in which scrub_busy first reads 1 (the read of address 0)."""
    rng = random.Random(115)
    mon = Mon(dut)
    await fresh(dut, rng)
    dut.cfg_promote.value = 1
    dut.scrub_start.value = 1
    for _ in range(50):
        await FallingEdge(dut.clk)
        if sval(dut.scrub_busy):
            break
    dut.scrub_start.value = 0
    b = mon.cycle
    assert sval(dut.dut.u_scrub.s_en) == 1 and sval(dut.dut.u_scrub.s_addr) == 0
    for a in (1, 40, 200):
        while not (sval(dut.dut.u_scrub.s_en) and sval(dut.dut.u_scrub.s_addr) == a):
            await FallingEdge(dut.clk)
            assert mon.cycle - b < 5 * a + 3
        assert mon.cycle - b == 5 * a, (a, mon.cycle - b)
    mon.kill()


@cocotb.test()
async def t16_soft_errors_are_classified_soft_under_read_traffic(dut):
    """The write-back waits for an idle user cycle: with user reads in half of the cycles, every soft error must still be
    reported as SOFT (a write-back that is not performed would make the second read repeat the error and report a hard
    fault), and the stored words are restored."""
    rng = random.Random(116)
    mon = Mon(dut)
    data = await fresh(dut, rng)
    flipped = sorted(rng.sample(range(WORDS), 24))
    before = {a: int(core(dut).mem[a].value) for a in flipped}
    for a in flipped:
        flip(dut, a, rng.randrange(CW))
    await FallingEdge(dut.clk)
    n0, d0 = len(mon.events), len(mon.dones)
    dut.cfg_promote.value = 1
    dut.scrub_start.value = 1
    bad = 0
    pend = []
    for cyc in range(40000):
        if cyc == 20:
            dut.scrub_start.value = 0
        if rng.random() < 0.5:
            a = rng.randrange(WORDS)
            dut.req_en.value, dut.req_we.value, dut.req_addr.value = 1, 0, a
            pend.append(data[a])
        else:
            dut.req_en.value = 0
        await FallingEdge(dut.clk)
        if int(dut.rvalid.value):
            exp = pend.pop(0)
            bad += int(dut.rdata.value) != exp or int(dut.rd_ue.value)
        if len(mon.dones) > d0:
            break
    dut.req_en.value = 0
    await FallingEdge(dut.clk)
    assert len(mon.dones) > d0 and bad == 0
    ev = pairs(mon, n0)
    assert sorted(ev) == [(a, SOFT) for a in flipped], ev
    for a in flipped:
        assert int(core(dut).mem[a].value) == before[a], a
    mon.kill()


@cocotb.test()
async def t12_audit_cross_partition_coupling(dut):
    """ECC-budget audit in TRIAD-L: one inversion coupling fault from the last partition into the first.  K = 0 fails with code 3,
    K = 8 passes with stat_ecc_words = 1.  Afterwards the aggressor is toggled so the victim holds a flipped bit, and a scrub pass
    corrects it; the write-back repairs the cell, so the second read is clean and the event is SOFT (as for any soft upset,
    t02_soft_flip)."""
    rng = random.Random(112)
    victim, agg = 3, WORDS - 8
    c = core(dut)

    async def fm(on):
        for a in range(WORDS):
            c.mem[a].value = 0
            c.tf_up[a].value = 0
            c.tf_down[a].value = 0
        for k in range(8):
            c.cp_valid[k].value = 0
        if on:
            c.cp_valid[0].value, c.cp_kind[0].value = 1, 0
            c.cp_aw[0].value, c.cp_ab[0].value, c.cp_dir[0].value = agg, 5, 1
            c.cp_vw[0].value, c.cp_vb[0].value, c.cp_val[0].value = victim, 7, 0
        c.fm_enable.value = int(on)
        await FallingEdge(dut.clk)

    mon = Mon(dut)
    try:
        await fm(True)
        got = await bist(dut, {}, 0, rng)
        assert got["passed"] == 0 and got["code"] == 3 and got["ecc"] == 1, got
        await fm(True)
        got = await bist(dut, {}, 8, rng)
        assert got["passed"] == 1 and got["code"] == 0 and got["ecc"] == 1, got
        data = await fill(dut, rng)
        await write_word(dut, victim, data[victim])              # the victim is clean again before the aggressor moves
        for k in range(DW):                                      # find a data pattern that raises codeword bit 5 of the aggressor
            await write_word(dut, agg, 0)
            before = int(c.mem[victim].value)
            await write_word(dut, agg, 1 << k)
            if int(c.mem[victim].value) != before:               # the victim bit was inverted
                break
        else:
            raise AssertionError("no pattern raised the aggressor bit")
        c.fm_enable.value = 0                                    # the flipped bit stays in the array
        await FallingEdge(dut.clk)
        ev = await run_pass(dut, mon, 0)
        assert ev == [(victim, SOFT)], ev
    finally:
        mon.kill()
        await fm(False)
