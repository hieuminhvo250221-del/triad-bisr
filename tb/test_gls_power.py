"""Activity windows for vector-based power on a routed netlist (flow/power/vcd_power.sh).

PWR_WINDOW selects what the value change dump covers; the die is the 11-fault demonstration die of
docs/defense/04_demo.md with K = 1 (faults in partitions 0, 3 and 7):
  bist    the first 3,369 clock cycles of the self-test: pass 1 of partition 0 (March C- with six
          backgrounds on 16 words, then the enumeration and the update of the dynamic programme)
  active  after a passing BIST: 256 writes, then 256 reads (one request every third cycle), 1,024 cycles
  idle    after a passing BIST: 512 cycles without a request
The dump starts and ends on a falling clock edge, so a window holds whole clock periods.
"""
import os
import random

import cocotb
from cocotb.triggers import FallingEdge, Timer

import test_gls as G

WINDOW = os.environ.get("PWR_WINDOW", "idle")
DIE = {10: 0b11110, 120: 0b111100000, 50: 1 << 1, 51: 1 << 2, 52: 1 << 3}
K = 1
BIST_CYCLES = 3369
SETTLE = 4  # cycles between the end of the BIST and the dump


async def dump_start(dut):
    dut.dump_on.value = 1
    await Timer(1, "ps")


@cocotb.test()
async def power_window(dut):
    rng = random.Random(7)
    ref = G.allocate(DIE, G.CFG, K)
    assert ref.repairable and len(ref.spare_words) == 2 and ref.ecc_words == 1
    dut.dump_on.value = 0
    if WINDOW == "bist":
        for a in range(256):
            m = DIE.get(a, 0)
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
        dut.cfg_k.value = K
        dut.rst_n.value = 0
        for _ in range(3):
            await FallingEdge(dut.clk)
        dut.rst_n.value = 1
        await FallingEdge(dut.clk)
        dut.bist_start.value = 1
        await FallingEdge(dut.clk)
        dut.bist_start.value = 0
        await dump_start(dut)
        for _ in range(BIST_CYCLES):
            await FallingEdge(dut.clk)
        assert int(dut.bist_busy.value) == 1
        return
    got = await G.bist(dut, DIE, K, rng)
    assert got == dict(passed=1, code=0, ecc=1, spares=2), got
    for _ in range(SETTLE):
        await FallingEdge(dut.clk)
    await dump_start(dut)
    if WINDOW == "idle":
        for _ in range(512):
            await FallingEdge(dut.clk)
        return
    assert WINDOW == "active", WINDOW
    data = [rng.getrandbits(24) for _ in range(256)]
    for a in range(256):
        dut.req_en.value, dut.req_we.value, dut.req_addr.value, dut.req_wdata.value = 1, 1, a, data[a]
        await FallingEdge(dut.clk)
    dut.req_we.value = 0
    for a in range(256):
        dut.req_en.value, dut.req_addr.value = 1, a
        await FallingEdge(dut.clk)
        dut.req_en.value = 0
        await FallingEdge(dut.clk)
        await FallingEdge(dut.clk)
        assert int(dut.rvalid.value) == 1 and int(dut.rdata.value) == data[a] and int(dut.rd_ue.value) == 0
