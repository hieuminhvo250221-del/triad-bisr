"""cocotb gate-level test of the routed triad_multi_top netlist (tb/gls_multi.sh <tag>): the repair
must agree with `multimem.allocate_multi`.  The internals are flattened, so the repair state is
checked through the signature port (hwmodel.signature of the virtual memory, spare words in the
order the hardware allocates them), followed by a write/read sweep of every word through its port.
Helpers come from tb/test_multi.py."""
import random

import cocotb
from cocotb.triggers import FallingEdge, RisingEdge, Timer, with_timeout

import test_multi as tm
from triad.hwmodel import allocate, signature
from triad.multimem import allocate_multi, check_multi, to_virtual

CMASK = tm.CMASK


async def bist(dut, raws, budget, rng):
    for m, raw in enumerate(raws):
        for a in range(tm.WORDS[m]):
            mask = raw.get(a, 0)
            pol = rng.getrandbits(tm.PW)
            dut.inj_mem.value = m
            dut.inj_addr.value = a
            dut.inj_sa0.value = mask & pol
            dut.inj_sa1.value = mask & ~pol
            dut.inj_en.value = 1
            await Timer(1, "ns")
            dut.inj_en.value = 0
            await Timer(1, "ns")
    for name in ("bist_start", "sig_shift", "sig_in"):
        getattr(dut, name).value = 0
    tm.ports(dut)
    dut.cfg_k.value = budget
    dut.rst_n.value = 0
    for _ in range(3):
        await FallingEdge(dut.clk)
    dut.rst_n.value = 1
    await FallingEdge(dut.clk)
    dut.bist_start.value = 1
    await FallingEdge(dut.clk)
    dut.bist_start.value = 0
    await with_timeout(RisingEdge(dut.bist_done), 200, "ms")
    cycles = 0
    await FallingEdge(dut.clk)
    return dict(passed=int(dut.bist_pass.value), code=int(dut.stat_fail_code.value),
                ecc=int(dut.stat_ecc_words.value), spares=int(dut.stat_spare_words.value))


async def compare(dut, raws, budget, rng, sweep=True):
    ref = allocate_multi(raws, tm.MC, budget)
    assert check_multi(raws, tm.MC, budget, ref)
    got = await bist(dut, raws, budget, rng)
    tag = f"faulty words={[len(r) for r in raws]} K={budget} model={ref.repairable}/{ref.ecc_words} gls={got}"
    if not any(raws):
        assert got["passed"] == 1 and got["code"] == 0, tag
    elif ref.repairable:
        assert got["passed"] == 1 and got["code"] == 0, tag
        assert got["ecc"] == ref.ecc_words and got["spares"] == sum(len(s) for s in ref.spare_words), tag
        hw = allocate(to_virtual(raws, tm.MC), tm.VCFG, budget)
        bits = await tm.export_signature(dut)
        assert bits == signature(hw, tm.VCFG), tag
    else:
        assert got["passed"] == 0 and got["code"] == 1, tag
    if got["passed"] and sweep:
        assert await tm.user_check(dut, rng, tm.ecc_sets(raws, ref)) == 0, tag
    return ref


@cocotb.test()
async def clean_chip(dut):
    await compare(dut, tm.empty(), 0, random.Random(1))


@cocotb.test()
async def both_pooled_spares_go_to_memory_1(dut):
    raws = [{}, {3: 0b1111, 40: 0b1111000}, {}]
    ref = await compare(dut, raws, 0, random.Random(3))
    assert ref.spare_words == (frozenset(), frozenset({3, 40}), frozenset())


@cocotb.test()
async def one_fault_class_per_memory(dut):
    rng = random.Random(2)
    col = {a: 1 << 12 for a in range(0, 256, 2)}
    await compare(dut, tm.with_faults(m0={37: 1 << 5}, m1={40: 1 << 3 | 1 << 9}, m2=col), 0, rng)


@cocotb.test()
async def same_local_address_in_two_memories(dut):
    rng = random.Random(5)
    raws = [{}, {40: CMASK}, {40: CMASK}]
    ref = await compare(dut, raws, 0, rng, sweep=False)
    assert ref.spare_words == (frozenset(), frozenset({40}), frozenset({40}))
    vals = [rng.getrandbits(tm.DW) for _ in range(3)]
    for m in range(tm.NM):
        await tm.write_word(dut, m, 40, vals[m])
    for m in range(tm.NM):
        assert await tm.read_word(dut, m, 40) == (vals[m], 0, 0), m


async def cp_clear(dut):
    dut.inj_cp_clear.value = 1
    await Timer(1, "ns")
    dut.inj_cp_clear.value = 0
    await Timer(1, "ns")


async def cp_inject(dut, mem, slot, c):
    """Write one coupling-fault slot of one macro model through the gls_multi_tb injection channel."""
    dut.inj_cp_mem.value = mem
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
    """One inter-partition inversion coupling fault of the virtual address space, exercising the
    audit pass of the p10_m5c netlist: aggressor word 500 (window 31) and victim word 3 (window 0),
    both physically inside memory 0 (virtual base 0, so physical and virtual addresses coincide) -
    a coupling cannot cross a macro boundary in the fault model, so different memories are not
    expressible; the two windows are different partitions of the virtual space.  Every expected
    value comes from faultsim run_bist on the virtual memory at the netlist's NBG=6: K=0 rejects
    with fail code 3, K=8 repairs with exactly one ECC word and no spare words."""
    from triad.faultsim import Coupling, Faults, Memory, run_bist
    rng = random.Random(11)
    try:
        for k in (0, 8):
            await cp_clear(dut)
            c = Coupling("in", 500, 5, 1, 3, 7, 0)
            f = Faults()
            f.coupling.append(c)
            ref, _ = run_bist(Memory(1024, 32, f), tm.MC.virtual, 24, k, 6)
            await cp_inject(dut, 0, 0, c)
            got = await bist(dut, tm.empty(), k, rng)
            tag = f"K={k}: faultsim pass={ref.passed} code={ref.code} ecc={ref.ecc_words} rtl={got}"
            assert got["passed"] == int(ref.passed) and got["code"] == ref.code, tag
            assert got["ecc"] == ref.ecc_words and got["spares"] == len(ref.spare_order), tag
            assert (k == 0 and got["passed"] == 0 and got["code"] == 3) or \
                   (k == 8 and got["passed"] == 1 and got["ecc"] == 1), tag
            if ref.passed:
                # user traffic through the memory-0 port: victim word 3 reads corrected, no ue
                dv = rng.getrandbits(tm.DW)
                da = rng.getrandbits(tm.DW) | (1 << 5)
                await tm.write_word(dut, 0, 3, dv)
                await tm.write_word(dut, 0, 500, da)
                d, ce, ue = await tm.read_word(dut, 0, 3)
                assert d == dv and ue == 0, (tag, hex(d), hex(dv), ce, ue)
            dut._log.info("gls_multi coupling K=%d: pass=%d code=%d ecc=%d (faultsim %s)",
                          k, got["passed"], got["code"], got["ecc"], ref.passed)
    finally:
        await cp_clear(dut)
