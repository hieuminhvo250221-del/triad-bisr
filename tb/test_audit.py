"""cocotb unit test of rtl/ecc_audit.v against rtl/ecc_audit_p.v (tb/audit_pair_tb.v, real size AW=8, CW=30, NE=31).

test eq_random: random event streams from all three sources, events in consecutive cycles, addresses
from a small pool (duplicates, back-to-back duplicates, overflow beyond 31), random clear and cfg_k;
the four outputs of the ecc_audit and ecc_audit_p instances must be equal in every cycle.

test ref_unsteered: audit events un-steered (a_s0 = a_s1 = 0), 0/1/>=2 bits of a_diff set, random a_hit;
count and multi match a Python reference of the store.  Reference timing, derived from the RTL: the
inputs of a cycle are registered at its end (stage 1), the insertion decision of the following cycle is
clocked at its end, so an event presented in cycle T is visible in count during cycle T+2 - two cycles
after it is presented.  multi is a stage-1 register, visible during T+1.
"""
import os
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer

PERIOD_NS = 40
NE = 31
CW = 30
PW = CW + 2


class Ref:
    """Cycle-exact reference of the ecc_audit store for un-steered events (bit count classifies)."""

    def __init__(self):
        self.mem = []      # distinct addresses in insertion order, at most NE
        self.cnt = 0       # NE + 1 once a further distinct address arrives (sticky)
        self.ins_v = 0
        self.ins_a = 0
        self.multi = 0

    def outputs(self):
        return self.cnt, self.multi

    def step(self, x):
        # one clock edge: inputs x are those the DUT samples at this edge (presented two cycles before
        # their effect on count becomes visible, see the module docstring)
        single = x["nbits"] == 1
        multi = x["nbits"] >= 2
        if x["clear"]:
            new_cnt, new_mem = 0, []
        elif self.ins_v and self.ins_a not in self.mem:
            if self.cnt < NE:
                new_cnt, new_mem = self.cnt + 1, self.mem + [self.ins_a]
            else:
                new_cnt, new_mem = NE + 1, self.mem
        else:
            new_cnt, new_mem = self.cnt, self.mem
        if x["clear"]:
            self.ins_v = 0
            self.multi = 0
        else:
            self.ins_v = 1 if (x["seed_we"] or x["l_valid"] or (x["a_valid"] and not x["a_hit"] and single)) else 0
            self.ins_a = x["seed_addr"] if x["seed_we"] else (x["l_addr"] if x["l_valid"] else x["a_addr"])
            if x["a_valid"] and not x["a_hit"] and multi:
                self.multi = 1
        self.cnt, self.mem = new_cnt, new_mem


def drive(dut, x):
    dut.clear.value = x["clear"]
    dut.cfg_k.value = x["cfg_k"]
    dut.seed_we.value = x["seed_we"]
    dut.seed_addr.value = x["seed_addr"]
    dut.a_valid.value = x["a_valid"]
    dut.a_addr.value = x["a_addr"]
    dut.a_diff.value = x["a_diff"]
    dut.a_s0.value = x["a_s0"]
    dut.a_s1.value = x["a_s1"]
    dut.a_hit.value = x["a_hit"]
    dut.l_valid.value = x["l_valid"]
    dut.l_addr.value = x["l_addr"]


async def reset(dut):
    cocotb.start_soon(Clock(dut.clk, PERIOD_NS, units="ns").start())
    for x in ("clear", "cfg_k", "seed_we", "seed_addr", "a_valid", "a_addr", "a_diff", "a_s0", "a_s1",
              "a_hit", "l_valid", "l_addr"):
        getattr(dut, x).value = 0
    dut.rst_n.value = 0
    for _ in range(3):
        await RisingEdge(dut.clk)
    dut.rst_n.value = 1
    await RisingEdge(dut.clk)
    await Timer(1, units="ns")


def diff_with_bits(rng, nbits):
    """PW-bit fault vector with nbits set in the low CW bits (un-steered classification)."""
    v = 0
    for b in rng.sample(range(CW), min(nbits, CW)):
        v |= 1 << b
    return v


def random_input(rng, pool, steered):
    nbits = rng.choice([0, 1, 1, 2, 2, 3, 5])
    if steered:
        # random steering entries: valid bit MSB, column below
        s0 = rng.getrandbits(6)
        s1 = rng.getrandbits(6)
        a_diff = rng.getrandbits(PW) if rng.random() < 0.5 else diff_with_bits(rng, nbits)
    else:
        s0 = s1 = 0
        a_diff = diff_with_bits(rng, nbits)
    return {
        "clear": 1 if rng.random() < 0.004 else 0,
        "cfg_k": rng.getrandbits(5) if rng.random() < 0.01 else None,
        "seed_we": 1 if rng.random() < 0.25 else 0,
        "seed_addr": rng.choice(pool),
        "a_valid": 1 if rng.random() < 0.45 else 0,
        "a_addr": rng.choice(pool),
        "a_diff": a_diff,
        "nbits": nbits,
        "a_s0": s0,
        "a_s1": s1,
        "a_hit": 1 if rng.random() < 0.3 else 0,
        "l_valid": 1 if rng.random() < 0.25 else 0,
        "l_addr": rng.choice(pool),
    }


async def run_stream(dut, stream, ref=None, label=""):
    """Drive one input per cycle; after each edge compare the outputs of the two instances
    (and the reference, if given)."""
    last_cfg = 0
    for n, x in enumerate(stream):
        if x["cfg_k"] is None:
            x["cfg_k"] = last_cfg
        last_cfg = x["cfg_k"]
        drive(dut, x)
        await RisingEdge(dut.clk)
        await Timer(1, units="ns")
        if ref is not None:
            ref.step(x)
        pair = []
        for inst in ("0", "1"):
            pair.append((int(getattr(dut, "busy" + inst).value), int(getattr(dut, "count" + inst).value),
                         int(getattr(dut, "over" + inst).value), int(getattr(dut, "multi" + inst).value)))
        assert pair[0] == pair[1], (
            f"{label} cycle {n}: ecc_audit {pair[0]} != ecc_audit_p {pair[1]}")
        if ref is not None:
            cnt, multi = ref.outputs()
            assert pair[0][1] == cnt, f"{label} cycle {n}: count {pair[0][1]} != reference {cnt}"
            assert pair[0][3] == multi, f"{label} cycle {n}: multi {pair[0][3]} != reference {multi}"


@cocotb.test()
async def eq_random(dut):
    """ecc_audit against ecc_audit_p on random streams, events in consecutive cycles, steering entries random."""
    rng = random.Random(20261209)
    await reset(dut)
    pool = rng.sample(range(256), 36)   # small pool: duplicates, back-to-back duplicates, overflow beyond 31
    total = int(os.environ.get("TB_AUDIT_CYCLES", "150000"))
    stream = [random_input(rng, pool, steered=True) for _ in range(total)]
    await run_stream(dut, stream, label="eq_random")
    dut._log.info(f"eq_random: {total} cycles, outputs equal in every cycle")


@cocotb.test()
async def ref_unsteered(dut):
    """Un-steered audit events against the Python reference (ordered set, sticky NE+1)."""
    rng = random.Random(20261210)
    await reset(dut)
    pool = rng.sample(range(256), 36)
    ref = Ref()
    total = int(os.environ.get("TB_AUDIT_REF_CYCLES", "60000"))
    stream = [random_input(rng, pool, steered=False) for _ in range(total)]
    await run_stream(dut, stream, ref=ref, label="ref_unsteered")
    dut._log.info(f"ref_unsteered: {total} cycles, count/multi match the reference "
                  f"(final count {ref.outputs()[0]}, multi {ref.outputs()[1]})")
