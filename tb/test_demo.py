"""Live demo: one die chosen by the examiner (tools/demo/die.sh).

Environment: DEMO_FAULTS = "word:bit[:0|1],..." (physical bit 0..31; 30 and 31 are the spare columns), DEMO_K, DEMO_SEED.
Prints (lines start with '@@ '): the fault map, the golden model's decision, the RTL result with a MATCH/DIFF table,
a write/read sweep of all words, and the cycle count.  The test fails on any DIFF.
"""
import os
import random

import cocotb
from cocotb.triggers import FallingEdge, RisingEdge

from triad.hwmodel import allocate, check

import test_top as T


def say(msg=""):
    print("@@ " + msg, flush=True)


def parse(spec):
    raw, sa0 = {}, {}
    rng = random.Random(int(os.environ.get("DEMO_SEED", "1")))
    cells = []
    for item in filter(lambda x: x and x != "none", (x.strip() for x in spec.split(","))):
        p = item.split(":")
        w, b = int(p[0]), int(p[1])
        if not (0 <= w < T.WORDS and 0 <= b < T.PW):
            raise SystemExit(f"fault {item}: word 0..{T.WORDS - 1}, bit 0..{T.PW - 1}")
        v = int(p[2]) if len(p) > 2 else rng.randrange(2)
        cells.append((w, b, v))
        raw[w] = raw.get(w, 0) | 1 << b
        sa0.setdefault(w, 0)
        if v == 0:
            sa0[w] |= 1 << b
    return raw, sa0, cells


@cocotb.test()
async def demo_die(dut):
    spec = os.environ["DEMO_FAULTS"]
    K = int(os.environ.get("DEMO_K", "0"))
    raw, sa0, cells = parse(spec)
    say(f"(a) fault map: {len(cells)} faulty cell(s) in {len(raw)} word(s), budget K = {K}")
    for w, b, v in cells:
        kind = "spare column" if b >= T.CW else "code bit"
        say(f"      word {w:3d} bit {b:2d} stuck-at-{v}  ({kind})")
    ref = allocate(raw, T.CFG, K)
    assert check(raw, T.CFG, K, ref)
    steer_set = [(p, sp, c) for p, pair in enumerate(ref.steer) for sp, c in enumerate(pair) if c is not None]
    say("(b) golden model (triad.hwmodel.allocate):")
    say(f"      repairable: {ref.repairable}")
    if ref.repairable:
        say(f"      ECC words {ref.ecc_words}; spare words {sorted(ref.spare_words)}; steering entries set: "
            + (", ".join(f"partition {p} spare col {sp} -> bit {c}" for p, sp, c in steer_set) or "none"))
    rng = random.Random(7)
    clk_edges = []
    t_start = None
    # run the BIST (same protocol as test_top.bist) and count clock cycles from start to done
    for a in range(T.WORDS):
        m = raw.get(a, 0)
        pol = sa0.get(a, 0) if a in sa0 else rng.getrandbits(T.PW)
        T.sram(dut).sa0[a].value = m & pol
        T.sram(dut).sa1[a].value = m & ~pol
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
    cycles = 0
    while not int(dut.bist_done.value):
        await RisingEdge(dut.clk)
        cycles += 1
        assert cycles < 40_000_000, "BIST did not finish"
    await FallingEdge(dut.clk)
    got = dict(passed=int(dut.bist_pass.value), code=int(dut.stat_fail_code.value),
               ecc=int(dut.stat_ecc_words.value), spares=int(dut.stat_spare_words.value))
    steer, words = T.repair_state(dut)
    rtl_steer = [(p, sp, c) for p, pair in enumerate(steer) for sp, c in enumerate(pair) if c is not None]
    say("(c) RTL result and comparison:")
    rows = []
    if not raw:
        rows.append(("bist_pass", 1, got["passed"]))
        rows.append(("fail code", 0, got["code"]))
    elif ref.repairable:
        rows += [("bist_pass", 1, got["passed"]), ("fail code", 0, got["code"]),
                 ("stat_ecc_words", ref.ecc_words, got["ecc"]), ("stat_spare_words", len(ref.spare_words), got["spares"]),
                 ("steering table", steer_set, rtl_steer), ("spare word addresses", sorted(ref.spare_words), sorted(words))]
    else:
        rows += [("bist_pass", 0, got["passed"]), ("fail code", 1, got["code"])]
    diffs = 0
    say(f"      {'item':22s} {'model':28s} {'RTL':28s} result")
    for name, exp, act in rows:
        ok = exp == act
        diffs += not ok
        say(f"      {name:22s} {str(exp):28s} {str(act):28s} {'MATCH' if ok else 'DIFF'}")
    if got["passed"]:
        first = [rng.getrandbits(T.DW) for _ in range(T.WORDS)]
        ce_set, wrong, ue = set(), 0, 0
        for data in (first, [d ^ T.DMASK for d in first]):      # data and its complement: a stuck bit is exposed once
            for a in range(T.WORDS):
                dut.req_en.value, dut.req_we.value, dut.req_addr.value, dut.req_wdata.value = 1, 1, a, data[a]
                await FallingEdge(dut.clk)
            dut.req_we.value = 0
            for a in range(T.WORDS):
                dut.req_en.value, dut.req_addr.value = 1, a
                await FallingEdge(dut.clk)
                dut.req_en.value = 0
                await FallingEdge(dut.clk)
                await FallingEdge(dut.clk)
                wrong += int(dut.rdata.value) != data[a]
                ue += int(dut.rd_ue.value)
                if int(dut.rd_ce.value):
                    ce_set.add(a)
        ce_words = len(ce_set)
        say(f"(d) write/read sweep of all {T.WORDS} words, data and complement: {wrong} wrong value(s), {ue} uncorrectable, "
            f"{ce_words} word(s) corrected by the ECC {sorted(ce_set)}")
        diffs += bool(wrong or ue)
    else:
        say("(d) write/read sweep skipped: the memory was rejected")
    say(f"(e) BIST took {cycles} clock cycles")
    say("RESULT: " + ("MATCH" if not diffs else f"{diffs} DIFF"))
    assert not diffs, f"{diffs} difference(s) between model and RTL"


@cocotb.test()
async def soc_demo(dut):
    """TRIAD-SoC scenario (tools/demo/soc.sh): the UART text is printed while the firmware runs, then the scenario's own
    model checks (tb/test_soc.py) decide pass or fail."""
    import sys

    import test_soc as S
    from cocotb.triggers import FallingEdge as FE, Timer

    name = os.environ["DEMO_SCENARIO"]
    fn = getattr(S, name)
    body = getattr(fn, "_func", None) or getattr(fn, "func", None)
    if body is None:
        raise RuntimeError(f"cannot reach the body of {name}")

    async def live(d):
        line = ""
        while True:
            await FE(d.uart_tx)
            await Timer(S.BIT_NS * 3 // 2, "ns")
            v = 0
            for i in range(8):
                v |= int(d.uart_tx.value) << i
                await Timer(S.BIT_NS, "ns")
            if v == 10:
                say("UART> " + line)
                line = ""
            else:
                line += chr(v)

    cocotb.start_soon(live(dut))
    await body(dut)
    sys.stdout.flush()
    say(f"RESULT: scenario {name}: UART text, BIST status and repair state agree with the models")
