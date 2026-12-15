"""Lockstep check of CLK_GATE (phase 12): two triad_bisr_top instances, a on the free clock and
b on the gated clock, same inputs and identical injected faults.  lock_tb.v compares every top
output, the macro pins and the controller state at every falling clock edge; this test drives
random fault maps, a BIST per map, user traffic between the BISTs and, for every second map, a
second BIST without reset.  The gated clock of b must stay silent during the user traffic."""
import os
import random

import cocotb
from cocotb.triggers import FallingEdge, RisingEdge, with_timeout

from triad.defects import MIXES, Geometry, sample

AW = 8
DW = 24
WORDS = 1 << AW
PW = DW + 6 + 2     # codeword + two spare columns


def sram(inst):
    """The fault-injectable memory core of one DUT instance (g_real at 256x24, generic else)."""
    mem = inst.u_mem
    for scope in ("g_real", "g_generic"):
        try:
            return getattr(mem, scope).u_sram.u_core
        except AttributeError:
            continue
    raise AttributeError("no SRAM scope in u_mem")


async def inject(dut, raw, rng):
    """The same stuck-at faults in both memories."""
    for a in range(WORDS):
        m = raw.get(a, 0)
        pol = rng.getrandbits(PW)
        for inst in (dut.u_a, dut.u_b):
            sram(inst).sa0[a].value = m & pol
            sram(inst).sa1[a].value = m & ~pol


async def bist(dut, budget, reset=True):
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


async def user_traffic(dut, rng):
    """256 writes + 256 reads through the shared user port."""
    for a in range(WORDS):
        dut.req_en.value, dut.req_we.value, dut.req_addr.value = 1, 1, a
        dut.req_wdata.value = rng.getrandbits(DW)
        await FallingEdge(dut.clk)
    dut.req_we.value = 0
    for a in range(WORDS):
        dut.req_en.value, dut.req_addr.value = 1, a
        await FallingEdge(dut.clk)
        dut.req_en.value = 0
        await FallingEdge(dut.clk)
        await FallingEdge(dut.clk)


@cocotb.test()
async def lockstep(dut):
    rng = random.Random(int(os.environ.get("TB_SEED", "42")))
    n = int(os.environ.get("TB_MAPS", "40"))
    geom = Geometry(WORDS, PW, 2)
    for i in range(n):
        raw = sample(rng, geom, rng.randint(1, 24), MIXES[rng.choice(("cells", "mixed", "oehler_d2"))])
        await inject(dut, raw, rng)
        await bist(dut, rng.choice((0, 2, 8)))
        assert dut.mismatch.value == 0, f"map {i}: lockstep diverged during BIST"

        gated = [0]

        async def count_clkb():
            while True:
                await RisingEdge(dut.u_b.clk_b)
                gated[0] += 1

        c = cocotb.start_soon(count_clkb())
        await user_traffic(dut, rng)
        assert dut.mismatch.value == 0, f"map {i}: lockstep diverged during user traffic"
        assert gated[0] <= 1, f"map {i}: gated clock toggled {gated[0]} times during user traffic"
        if i % 2 == 1:
            await bist(dut, rng.choice((0, 2, 8)), reset=False)
            assert dut.mismatch.value == 0, f"map {i}: lockstep diverged in the second BIST"
        c.kill()
    assert dut.mismatch.value == 0
