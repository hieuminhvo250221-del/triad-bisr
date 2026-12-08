"""cocotb gate-level test: the routed netlist (tb/gls.sh <tag>) must self-repair like the golden
model.  Internals are flattened, so the repair state is checked through the signature port:
export the chain, decode with from_signature, compare with the model."""
import os
import random

import cocotb
from cocotb.triggers import FallingEdge, RisingEdge, Timer, with_timeout

from triad.defects import MIXES, Geometry, sample
from triad.hwmodel import HwConfig, allocate, check, effective, from_signature
from triad.faultsim import Coupling, Faults, Memory, run_bist

CFG = HwConfig(pbits=4, rows=2)  # PBITS=4, R=2 are fixed in the routed netlist
GEOM = Geometry(256, 32, 2)
CMASK = (1 << 30) - 1
SIG_LEN = 2 * CFG.selw * CFG.parts + (CFG.aw + 1) * CFG.rows


async def bist(dut, raw, budget, rng):
    """Inject `raw` as stuck-at faults (random polarity), run self-repair, return the status."""
    for a in range(256):
        m = raw.get(a, 0)
        pol = rng.getrandbits(32)
        dut.inj_addr.value = a
        dut.inj_sa0.value = m & pol
        dut.inj_sa1.value = m & ~pol
        dut.inj_en.value = 1
        await Timer(1, "ns")
        dut.inj_en.value = 0
        await Timer(1, "ns")
    for name in ("bist_start", "req_en", "req_we", "req_addr", "req_wdata", "sig_shift", "sig_in"):
        getattr(dut, name).value = 0
    dut.cfg_k.value = budget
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


async def user_check(dut, rng, ecc_words):
    """Every word must store random data, no uncorrectable error, and ECC is used only on `ecc_words`."""
    data = [rng.getrandbits(24) for _ in range(256)]
    for a in range(256):
        dut.req_en.value, dut.req_we.value, dut.req_addr.value, dut.req_wdata.value = 1, 1, a, data[a]
        await FallingEdge(dut.clk)
    dut.req_we.value = 0
    bad = 0
    for a in range(256):
        dut.req_en.value, dut.req_addr.value = 1, a
        await FallingEdge(dut.clk)
        dut.req_en.value = 0
        await FallingEdge(dut.clk)
        await FallingEdge(dut.clk)  # read data three clock edges after the request
        assert dut.rvalid.value == 1
        bad += int(dut.rdata.value) != data[a] or int(dut.rd_ue.value)
        bad += int(dut.rd_ce.value) and a not in ecc_words
    return bad


async def export_signature(dut):
    """Rotate the chain L times feeding sig_out back into sig_in; return the L-bit signature."""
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


async def check_map(dut, raw, budget, rng, name):
    ref = allocate(raw, CFG, budget)
    assert check(raw, CFG, budget, ref)
    got = await bist(dut, raw, budget, rng)
    tag = f"{name}: model={ref.repairable}/{ref.ecc_words} rtl={got}"
    if ref.repairable:
        assert got["passed"] == 1 and got["code"] == 0, tag
        assert got["ecc"] == ref.ecc_words and got["spares"] == len(ref.spare_words), tag
        bits = await export_signature(dut)
        assert from_signature(bits, CFG) == (ref.steer, ref.spare_words), tag
        ecc_words = {w for w, m in raw.items() if w not in ref.spare_words
                     and effective(m, ref.steer[w // CFG.win], CFG.code_bits)}
        assert await user_check(dut, rng, ecc_words) == 0, tag
    else:
        assert got["passed"] == 0 and got["code"] == 1, tag
    dut._log.info("%s: pass=%d code=%d ecc=%d spares=%d (model %s)",
                  name, got["passed"], got["code"], got["ecc"], got["spares"], ref.repairable)
    return ref.repairable


@cocotb.test()
async def gls_cases(dut):
    rng = random.Random(7)
    R = CFG.rows
    assert await check_map(dut, {}, 0, rng, "fault_free")
    assert await check_map(dut, {37: 1 << 5}, 0, rng, "one_cell")
    assert await check_map(dut, {100: CMASK, 101: CMASK}, 0, rng, "dead_word_x2")
    assert await check_map(dut, {a: 1 << 12 for a in range(0, 256, 2)}, 0, rng,
                           "dead_bitline_all_partitions")
    assert not await check_map(dut, {a: CMASK for a in range(8, 8 + R + 1)}, 0, rng,
                               "unrepairable")
    if os.environ.get("GLS_RANDOM", "1") != "0":
        for i in range(3):
            raw = sample(rng, GEOM, rng.randint(1, 24),
                         MIXES[rng.choice(("cells", "mixed", "kang_dl"))])
            await check_map(dut, raw, rng.choice((0, 2, 8)), rng, f"random_{i}")


async def cp_clear(dut):
    dut.inj_cp_clear.value = 1
    await Timer(1, "ns")
    dut.inj_cp_clear.value = 0
    await Timer(1, "ns")


async def cp_inject(dut, slot, c):
    """Write one coupling-fault slot of the macro model through the gls_tb injection channel."""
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
async def gls_coupling(dut):
    """One inter-partition inversion coupling fault (aggressor word 248 in the last partition,
    victim word 3 in the first — no single-partition march sees both).  hwmodel.allocate covers
    stuck-at only, so every expected value comes from faultsim run_bist at the netlist's NBG=6:
    K=0 rejects with fail code 3, K=8 repairs with exactly one ECC word and no spare words."""
    rng = random.Random(11)
    try:
        for k in (0, 8):
            await cp_clear(dut)
            c = Coupling("in", 248, 5, 1, 3, 7, 0)
            f = Faults()
            f.coupling.append(c)
            ref, _ = run_bist(Memory(256, 32, f), CFG, 24, k, 6)
            await cp_inject(dut, 0, c)
            got = await bist(dut, {}, k, rng)
            tag = f"K={k}: faultsim pass={ref.passed} code={ref.code} ecc={ref.ecc_words} rtl={got}"
            assert got["passed"] == int(ref.passed) and got["code"] == ref.code, tag
            assert got["ecc"] == ref.ecc_words and got["spares"] == len(ref.spare_order), tag
            assert (k == 0 and got["passed"] == 0 and got["code"] == 3) or                    (k == 8 and got["passed"] == 1 and got["ecc"] == 1), tag
            if ref.passed:
                bad = await user_check(dut, rng, {3})
                assert bad == 0, tag
            dut._log.info("gls_coupling K=%d: pass=%d code=%d ecc=%d (faultsim %s)",
                          k, got["passed"], got["code"], got["ecc"], ref.passed)
    finally:
        await cp_clear(dut)
