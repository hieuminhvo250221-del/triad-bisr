"""cocotb gate-level test of the routed triad_life_top netlist (tb/gls_life.sh <tag>), functional, no SDF.
Only top-level ports and the macro backdoor (mem / sa0 / sa1) are used.  Results go to the log; the
summary lines "GLSLIFE case ... PASS" are collected by the script."""
import random

import cocotb
from cocotb.triggers import FallingEdge, RisingEdge, Timer, with_timeout

from triad.faultsim import Coupling, Faults, Memory, run_bist
from triad.hwmodel import HwConfig, allocate, from_signature

CFG = HwConfig(pbits=4, rows=2)
WORDS, DW, CW, PW = 256, 24, 30, 32
CMASK = (1 << CW) - 1
SIG_LEN = 2 * CFG.selw * CFG.parts + (CFG.aw + 1) * CFG.rows
SOFT, PROMOTED, HARD_ECC, UE = 0, 1, 2, 3
SA0, SA1 = {}, {}


def sval(sig):
    try:
        return int(sig.value)
    except ValueError:
        return 0


async def inject(dut, a, sa0, sa1):
    SA0[a], SA1[a] = sa0, sa1
    dut.inj_addr.value, dut.inj_sa0.value, dut.inj_sa1.value = a, sa0, sa1
    dut.inj_en.value = 1
    await Timer(1, "ns")
    dut.inj_en.value = 0
    await Timer(1, "ns")


async def clear_faults(dut):
    for a in [a for a in SA0 if SA0[a] or SA1[a]]:
        await inject(dut, a, 0, 0)


async def flip(dut, a, mask):
    dut.flip_addr.value, dut.flip_mask.value = a, mask
    dut.flip_en.value = 1
    await Timer(1, "ns")
    dut.flip_en.value = 0
    await Timer(1, "ns")


async def stored(dut, a):
    dut.rd_addr.value = a
    await Timer(1, "ns")
    return int(dut.mem_q.value)


async def hard(dut, a, bit):
    """Active stuck-at fault on `bit` of address a (opposite to the stored value)."""
    v = (await stored(dut, a)) >> bit & 1
    await inject(dut, a, SA0.get(a, 0) | (1 << bit if v else 0), SA1.get(a, 0) | (0 if v else 1 << bit))


def idle(dut):
    for n in ("bist_start", "req_en", "req_we", "req_addr", "req_wdata", "sig_shift", "sig_in", "scrub_start",
              "cfg_promote"):
        getattr(dut, n).value = 0


async def reset(dut):
    idle(dut)
    dut.rst_n.value = 0
    for _ in range(3):
        await FallingEdge(dut.clk)
    dut.rst_n.value = 1
    await FallingEdge(dut.clk)


async def bist(dut, raw, k, rng):
    await clear_faults(dut)
    for a, m in raw.items():
        pol = rng.getrandbits(PW)
        await inject(dut, a, m & pol, m & ~pol)
    idle(dut)
    dut.cfg_k.value = k
    await reset(dut)
    dut.bist_start.value = 1
    await FallingEdge(dut.clk)
    dut.bist_start.value = 0
    await with_timeout(RisingEdge(dut.bist_done), 400, "ms")
    await FallingEdge(dut.clk)
    return int(dut.bist_pass.value), int(dut.stat_fail_code.value)


class Mon:
    def __init__(self, dut):
        self.dut, self.cycle, self.events, self.dones = dut, 0, [], []
        self.task = cocotb.start_soon(self.run())

    async def run(self):
        d = self.dut
        while True:
            await FallingEdge(d.clk)
            self.cycle += 1
            if sval(d.ev_valid):
                self.events.append((sval(d.ev_addr), sval(d.ev_kind)))
            if sval(d.scrub_done):
                self.dones.append(self.cycle)

    def kill(self):
        self.task.kill()


async def sweep(dut, rng, tag):
    """Write every word, read it back: data intact, no uncorrectable flag."""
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
        await FallingEdge(dut.clk)
        assert int(dut.rvalid.value) == 1
        bad += int(dut.rdata.value) != data[a] or int(dut.rd_ue.value)
    assert bad == 0, tag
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


async def run_pass(dut, mon, promote):
    n0, d0 = len(mon.events), len(mon.dones)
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
        assert mon.cycle - t0 < 20000
    await FallingEdge(dut.clk)
    run_pass.cycles = mon.dones[d0] - t0
    return mon.events[n0:]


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


def report(name, extra=""):
    cocotb.log.info("GLSLIFE case %s PASS %s", name, extra)


async def chip(dut, rng, k=8):
    raw = {37: 1 << 5, 100: CMASK}                       # a steered column and a spare word
    ref = allocate(raw, CFG, k)
    assert ref.repairable and ref.spare_words and any(s != (None, None) for s in ref.steer)
    ok, code = await bist(dut, raw, k, rng)
    assert ok == 1 and code == 0, (ok, code)
    assert int(dut.stat_spare_words.value) == len(ref.spare_words)
    return raw, ref


@cocotb.test()
async def c1_bist_and_user_sweep(dut):
    rng = random.Random(1)
    await chip(dut, rng)
    await sweep(dut, rng, "c1")
    report("c1_bist_steered_column_and_spare_word_then_user_sweep")


@cocotb.test()
async def c2_clean_pass(dut):
    rng = random.Random(2)
    mon = Mon(dut)
    await chip(dut, rng)
    await sweep(dut, rng, "c2")
    ev = await run_pass(dut, mon, 1)
    assert ev == [] and int(dut.stat_soft.value) == 0
    report("c2_clean_scrub_pass_no_event", f"({run_pass.cycles} cycles)")
    mon.kill()


@cocotb.test()
async def c3_soft_flip(dut):
    rng = random.Random(3)
    mon = Mon(dut)
    await chip(dut, rng)
    data = await sweep(dut, rng, "c3")
    before = await stored(dut, 150)
    await flip(dut, 150, 1 << 9)
    assert await stored(dut, 150) != before
    ev = await run_pass(dut, mon, 1)
    assert ev == [(150, SOFT)], ev
    assert await stored(dut, 150) == before and int(dut.stat_soft.value) == 1
    assert await read_word(dut, 150) == (data[150], 0, 0)
    assert await run_pass(dut, mon, 1) == []
    report("c3_soft_flip_event_restore_second_pass_silent")
    mon.kill()


@cocotb.test()
async def c4_hard_fault_promoted(dut):
    rng = random.Random(4)
    mon = Mon(dut)
    await chip(dut, rng)
    data = await sweep(dut, rng, "c4")
    await hard(dut, 180, 5)
    ev = await run_pass(dut, mon, 1)
    assert ev == [(180, PROMOTED)], ev
    assert await read_word(dut, 180) == (data[180], 0, 0)
    bits = await export_signature(dut)
    assert 180 in from_signature(bits, CFG)[1]
    assert int(dut.stat_promoted.value) == 1
    report("c4_hard_fault_promoted_signature_contains_address")
    mon.kill()


@cocotb.test()
async def c5_hard_fault_left_to_ecc(dut):
    rng = random.Random(5)
    mon = Mon(dut)
    await chip(dut, rng, k=0)
    data = await sweep(dut, rng, "c5")
    await hard(dut, 180, 5)
    assert await run_pass(dut, mon, 0) == [(180, HARD_ECC)]
    assert int(dut.stat_ecc_field.value) == 1 and int(dut.budget_alarm.value) == 1
    dut.cfg_k.value = 1
    assert await run_pass(dut, mon, 0) == [(180, HARD_ECC)]
    assert int(dut.stat_ecc_field.value) == 1 and int(dut.budget_alarm.value) == 0
    assert await read_word(dut, 180) == (data[180], 1, 0)
    report("c5_hard_fault_to_ecc_alarm_iff_k_is_0")
    mon.kill()


@cocotb.test()
async def c6_hard_plus_soft(dut):
    rng = random.Random(6)
    mon = Mon(dut)
    await chip(dut, rng)
    await sweep(dut, rng, "c6")
    await hard(dut, 60, 3)
    await flip(dut, 60, 1 << 11)
    ev = await run_pass(dut, mon, 1)
    assert ev == [(60, UE)], ev
    assert int(dut.scrub_ue.value) == 1 and int(dut.scrub_ue_addr.value) == 60
    report("c6_hard_plus_soft_ue_flag_and_address")
    mon.kill()


@cocotb.test()
async def c7_user_write_race_sweep(dut):
    """Offsets are relative to the scrubber's read of address 40, which is 5 * 40 cycles after the cycle in which
    scrub_busy first reads 1; the alignment was confirmed in RTL simulation (tb/test_life.py, t15)."""
    rng = random.Random(7)
    mon = Mon(dut)
    a = 40
    for offset in range(-3, 15):
        await clear_faults(dut)
        dut.cfg_k.value = 31
        await reset(dut)
        data = await sweep(dut, rng, "c7")
        await flip(dut, a, 1 << 7)
        new = rng.getrandbits(DW)
        n0 = len(mon.events)
        d0 = len(mon.dones)
        dut.cfg_promote.value = 1
        dut.scrub_start.value = 1
        for _ in range(50):
            await FallingEdge(dut.clk)
            if int(dut.scrub_busy.value):
                break
        dut.scrub_start.value = 0                    # this cycle is the scrubber's read of address 0; 5 cycles per word
        for _ in range(5 * a + offset):
            await FallingEdge(dut.clk)
        dut.req_en.value, dut.req_we.value, dut.req_addr.value, dut.req_wdata.value = 1, 1, a, new
        await FallingEdge(dut.clk)
        dut.req_en.value, dut.req_we.value = 0, 0
        while len(mon.dones) == d0:
            await FallingEdge(dut.clk)
        await FallingEdge(dut.clk)
        d, ce, ue = await read_word(dut, a)
        assert d == new and ue == 0, (offset, mon.events[n0:])
        assert int(dut.scrub_ue.value) == 0
    report("c7_user_write_offsets_minus3_to_plus14_new_data_survives")
    mon.kill()


async def cp_clear(dut):
    dut.inj_cp_clear.value = 1
    await Timer(1, "ns")
    dut.inj_cp_clear.value = 0
    await Timer(1, "ns")


async def cp_inject(dut, slot, c):
    """Write one coupling-fault slot of the macro model through the gls_life_tb injection channel."""
    dut.inj_cp_slot.value = slot
    dut.inj_cp_kind.value = {"in": 0, "id": 1, "st": 2}[c.kind]
    dut.inj_cp_aw.value = c.aw
    dut.inj_cp_ab.value = c.ab
    dut.inj_cp_dir.value = c.dir
    dut.inj_cp_vw.value = c.vw
    dut.inj_cp_vb.value = c.vb
    dut.inj_cp_val.value = c.val
    dut.inj_cp_en.value = 1
    await Timer(1, "ns")
    dut.inj_cp_en.value = 0
    await Timer(1, "ns")


@cocotb.test()
async def c8_coupling(dut):
    """One inter-partition inversion coupling fault (aggressor word 248 in the last partition,
    victim word 3 in the first - no single-partition march sees both), exercising the audit pass
    of the p10_l10 netlist.  Every expected value comes from faultsim run_bist at the netlist's
    NBG=6: K=0 rejects with fail code 3, K=8 repairs with exactly one ECC word and no spare words."""
    rng = random.Random(11)
    try:
        for k in (0, 8):
            await cp_clear(dut)
            c = Coupling("in", 248, 5, 1, 3, 7, 0)
            f = Faults()
            f.coupling.append(c)
            ref, _ = run_bist(Memory(256, 32, f), CFG, 24, k, 6)
            await cp_inject(dut, 0, c)
            got_pass, got_code = await bist(dut, {}, k, rng)
            got_ecc = int(dut.stat_ecc_words.value)
            tag = f"K={k}: faultsim pass={ref.passed} code={ref.code} ecc={ref.ecc_words} rtl=({got_pass},{got_code},{got_ecc})"
            assert got_pass == int(ref.passed) and got_code == ref.code, tag
            assert got_ecc == ref.ecc_words, tag
            assert (k == 0 and got_pass == 0 and got_code == 3) or \
                   (k == 8 and got_pass == 1 and got_ecc == 1), tag
            if ref.passed:
                await sweep(dut, rng, f"c8_k{k}")
            cocotb.log.info("gls_life coupling K=%d: pass=%d code=%d ecc=%d (faultsim %s)",
                            k, got_pass, got_code, got_ecc, ref.passed)
        report("c8_coupling_inter_partition_k0_rejects_code3_k8_one_ecc_word")
    finally:
        await cp_clear(dut)
