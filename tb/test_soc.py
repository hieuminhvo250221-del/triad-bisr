"""TRIAD-SoC scenarios (tb/soc_tb.v): an unmodified PicoRV32 runs the firmware of fw/ -- self-test and repair of the
TRIAD memory, payload load, execution from the repaired memory, in-field scrubbing -- and reports over a UART.
The UART log is decoded from the uart_tx pin.  Every expectation comes from the Python models
(hwmodel.allocate / from_signature, scrub.scrub_pass); the faults are injected through the hierarchy into the
memory model.  Environment: SOC_EXPORT (output directory), SOC_PAYLOAD (payload.bin), SOC_DIES (random dies)."""
import csv
import os
import random
import re
from pathlib import Path

import cocotb
from cocotb.triggers import Event, FallingEdge, RisingEdge, Timer, with_timeout

from triad.defects import Geometry, sample_mix
from triad.ecc import CODE32, encode
from triad.hwmodel import HwConfig, allocate, effective, from_signature
from triad.scrub import HARD_ECC, KIND_NAMES, PROMOTED, SOFT, UE, ScrubCfg, ScrubState, scrub_pass

AW, DW, CW, PW = 8, 32, 39, 41
WORDS = 256
CFG = HwConfig(words=WORDS, code_bits=CW, pbits=4, rows=2)
SCFG = ScrubCfg(words=WORDS, dw=DW, pbits=4, rows=2)
COLS = CODE32[1]
CMASK = (1 << CW) - 1
BIT_NS = 8 * 40
EXPORT = Path(os.environ.get("SOC_EXPORT", "../build/export/soc"))
PAYLOAD = Path(os.environ.get("SOC_PAYLOAD", "../build/soc/fw/payload.bin"))
SUMMARY_COLS = ["scenario", "K", "faulty_words", "cycles", "bist_pass", "ecc", "spare", "load", "run_match",
                "cpu_corrected", "cpu_uncorrectable", "events", "loop_mismatches", "result"]
SA0 = [0] * WORDS
SA1 = [0] * WORDS


def image_words():
    b = PAYLOAD.read_bytes()
    b += bytes(-len(b) % 4)
    return [int.from_bytes(b[i:i + 4], "little") for i in range(0, len(b), 4)]


IMAGE = image_words()


def core(dut):
    mem = dut.dut.u_triad.u_mem
    for scope in ("g_real", "g_generic"):
        try:
            return getattr(mem, scope).u_sram.u_core
        except AttributeError:
            continue
    raise AttributeError("no SRAM scope")


def set_fault(dut, a, sa0, sa1):
    SA0[a], SA1[a] = sa0, sa1
    c = core(dut)
    c.sa0[a].value = sa0
    c.sa1[a].value = sa1


def clear_faults(dut):
    for a in range(WORDS):
        if SA0[a] or SA1[a]:
            set_fault(dut, a, 0, 0)


def flip_bits(dut, a, mask):
    cell = core(dut).mem[a]
    cell.value = int(cell.value) ^ mask


def stuck_active(dut, a, bit):
    v = int(core(dut).mem[a].value) >> bit & 1
    set_fault(dut, a, SA0[a] | (1 << bit if v else 0), SA1[a] | (0 if v else 1 << bit))


def apply_map(dut, raw, res, rng):
    """Assign stuck values: image-opposite for ECC-reliant words, random otherwise.  Returns the ECC-reliant words."""
    ecc = sorted(w for w, m in raw.items() if w not in res.spare_words and effective(m, res.steer[w // CFG.win], CW))
    for w, m in raw.items():
        pol = rng.getrandbits(PW)
        if w in ecc and w < len(IMAGE):
            code = encode(IMAGE[w], COLS)
            sa0 = sa1 = 0
            for b in range(PW):
                if m >> b & 1:
                    stored = code >> b & 1 if b < CW else 0
                    if stored:
                        sa0 |= 1 << b       # stored 1, stuck at 0: wrong
                    else:
                        sa1 |= 1 << b
            set_fault(dut, w, sa0, sa1)
        else:
            set_fault(dut, w, m & pol, m & ~pol & ((1 << PW) - 1))
    return ecc


async def uart_rx(dut, buf):
    while True:
        await FallingEdge(dut.uart_tx)
        await Timer(BIT_NS * 3 // 2, "ns")
        v = 0
        for i in range(8):
            v |= int(dut.uart_tx.value) << i
            await Timer(BIT_NS, "ns")
        buf.append(v)


class Run:
    def __init__(self):
        self.bytes = []
        self.gpio = []            # (value, time_ns)
        self.done = Event()
        self.t0 = 0
        self.t_end = 0

    @property
    def text(self):
        return bytes(self.bytes).decode("latin-1")

    @property
    def lines(self):
        return [ln for ln in self.text.split("\n") if ln]

    @property
    def cycles(self):
        return int(self.t_end - self.t0) // 40


async def gpio_watch(dut, run, hooks):
    while True:
        await RisingEdge(dut.gpio_stb)
        v = int(dut.gpio_out.value)
        now = cocotb.utils.get_sim_time("ns")
        run.gpio.append((v, now))
        if v in hooks:
            hooks[v]()
        if v in (0xEE, 0xFF):
            run.t_end = now
            run.done.set()


async def boot(dut, gpio_in, hooks=None, max_cycles=1_000_000):
    """Reset the SoC (faults already applied), run the firmware to DONE / HALT, return the Run.  The scenario fails
    with "timeout" after max_cycles clock cycles (about three times the fault-free cycle count)."""
    run = Run()
    dut.rst_n.value = 0
    dut.gpio_in.value = gpio_in
    for _ in range(6):
        await FallingEdge(dut.clk)
    rx = cocotb.start_soon(uart_rx(dut, run.bytes))
    gp = cocotb.start_soon(gpio_watch(dut, run, hooks or {}))
    dut.rst_n.value = 1
    run.t0 = cocotb.utils.get_sim_time("ns")
    try:
        await with_timeout(run.done.wait(), max_cycles * 40, "ns")
    except cocotb.result.SimTimeoutError:
        rx.kill()
        gp.kill()
        raise AssertionError(f"timeout after {max_cycles} cycles; UART so far: {run.text!r}")
    await Timer(80, "us")
    rx.kill()
    gp.kill()
    return run


def field(lines, prefix, key):
    for ln in lines:
        if ln.startswith(prefix):
            m = re.search(key + r"=(\w+)", ln)
            if m:
                return m.group(1)
    return None


def sig_values(lines):
    return [int(ln.split()[1], 16) for ln in lines if ln.startswith("SIG ")]


def events(lines):
    return [(ln.split()[1], int(ln.split("=")[1], 16)) for ln in lines if ln.startswith("EV ")]


def summary_row(name, k, raw, run, ok):
    lines = run.lines
    row = dict(scenario=name, K=k, faulty_words=len(raw), cycles=run.cycles,
               bist_pass=field(lines, "BIST pass", "pass") or "", ecc=field(lines, "BIST pass", "ecc") or "",
               spare=field(lines, "BIST pass", "spare") or "",
               load=("ok" if any(ln.startswith("LOAD ok") for ln in lines) else
                     ("fail" if any(ln.startswith("LOAD FAIL") for ln in lines) else "")),
               run_match=("MATCH" if any(ln.endswith("MATCH") and ln.startswith("RUN") and not ln.endswith("MISMATCH")
                                         for ln in lines) else ("MISMATCH" if any(ln.endswith("MISMATCH") for ln in lines) else "")),
               cpu_corrected=(field(lines, "CPU corrected", "corrected") or ""),
               cpu_uncorrectable=(field(lines, "CPU corrected", "uncorrectable") or ""),
               events=len(events(lines)), loop_mismatches=field(lines, "LOOP", "mismatches") or "",
               result="PASS" if ok else "FAIL")
    return row


def record(name, run, row, path="soc_summary.csv"):
    EXPORT.mkdir(parents=True, exist_ok=True)
    (EXPORT / f"{name}.log").write_text(run.text, newline="\n")
    f = EXPORT / path
    new = not f.exists()
    with f.open("a", newline="") as fh:
        w = csv.DictWriter(fh, SUMMARY_COLS if path == "soc_summary.csv" else RANDOM_COLS)
        if new:
            w.writeheader()
        w.writerow(row)


RANDOM_COLS = ["die", "mix", "defects", "K", "model_pass", "rtl_pass", "ecc", "spare", "sig_ok", "load", "byte", "match",
               "cycles", "result"]


def snapshot(dut):
    """Array, steering table and spare words of the RTL as a scrub-model state."""
    c = core(dut)
    d = dut.dut.u_triad.u_dpath
    s0, s1 = int(d.sel0_flat.value), int(d.sel1_flat.value)
    sw = CFG.selw
    dec = lambda v: (v & (1 << (sw - 1)) - 1) if v & 1 << (sw - 1) else None
    steer = tuple((dec(s0 >> sw * p & (1 << sw) - 1), dec(s1 >> sw * p & (1 << sw) - 1)) for p in range(CFG.parts))
    valid, addr, data = int(d.sw_valid.value), int(d.sw_addr.value), int(d.sw_data.value)
    spares = [(addr >> AW * i & (1 << AW) - 1, data >> CW * i & CMASK) for i in range(CFG.rows) if valid >> i & 1]
    return ScrubState(SCFG, [int(c.mem[a].value) for a in range(WORDS)], list(SA0), list(SA1), steer, spares)


def expect(cond, msg, errs):
    if not cond:
        errs.append(msg)


def common_pass_checks(run, res, errs, k):
    lines = run.lines
    expect(lines[:1] == ["TRIAD-SoC boot"], "boot banner", errs)
    expect(field(lines, "BIST pass", "pass") == "1", "BIST pass", errs)
    expect(field(lines, "BIST pass", "ecc") == str(res.ecc_words), f"ecc {field(lines, 'BIST pass', 'ecc')} != {res.ecc_words}", errs)
    expect(field(lines, "BIST pass", "spare") == str(len(res.spare_words)), "spare count", errs)
    expect(field(lines, "BIST pass", "K") == str(k), "K echo", errs)
    sigs = sig_values(lines)
    expect(len(sigs) >= 1, "no SIG line", errs)
    if sigs:
        steer, spares = from_signature(sigs[0], CFG)
        expect(steer == res.steer, "signature steering table differs from the model", errs)
        expect(spares == res.spare_words, f"signature spare words {sorted(spares)} != {sorted(res.spare_words)}", errs)
    expect(any(ln.startswith("LOAD ok words=") for ln in lines), "LOAD ok", errs)
    expect("BYTE ok" in lines, "BYTE ok", errs)
    expect(any(ln.startswith("RUN triad=") and ln.endswith(" MATCH") for ln in lines), "RUN MATCH", errs)


def finish(name, k, raw, run, errs):
    row = summary_row(name, k, raw, run, not errs)
    record(name, run, row)
    assert not errs, f"{name}: " + "; ".join(errs) + "\n" + run.text


S2_RAW = {16 + i: 1 << (i + 1) for i in range(5)}
S4_RAW = {16: 1 << 2, 17: 1 << 4, 18: CMASK}


def check_map(raw, k, *, steer_used, spares=None, ecc=None, ecc_min=None, repairable=True):
    res = allocate(raw, CFG, k)
    assert res.repairable == repairable, (raw, k, res)
    if repairable:
        if steer_used:
            assert any(s != (None, None) for s in res.steer), "no steering entry in use"
        if spares is not None:
            assert len(res.spare_words) == spares, res
        if ecc is not None:
            assert res.ecc_words == ecc, res
        if ecc_min is not None:
            assert res.ecc_words >= ecc_min, res
    return res


@cocotb.test()
async def s1_clean(dut):
    rng = random.Random(1)
    clear_faults(dut)
    res = check_map({}, 8, steer_used=False, spares=0, ecc=0)
    run = await boot(dut, 8)
    errs = []
    common_pass_checks(run, res, errs, 8)
    expect(field(run.lines, "CPU corrected", "corrected") == "0", "corrected must be 0", errs)
    expect(field(run.lines, "CPU corrected", "uncorrectable") == "0", "uncorrectable must be 0", errs)
    expect(run.lines[-1] == "DONE" and run.gpio[-1][0] == 0xFF, "DONE", errs)
    finish("s1_clean", 8, {}, run, errs)


@cocotb.test()
async def s2_repaired(dut):
    rng = random.Random(2)
    clear_faults(dut)
    res = check_map(S2_RAW, 8, steer_used=True, spares=2, ecc_min=1)
    assert all(w < len(IMAGE) for w in S2_RAW), "map must lie inside the payload image"
    ecc = apply_map(dut, S2_RAW, res, rng)
    assert ecc
    run = await boot(dut, 8)
    errs = []
    common_pass_checks(run, res, errs, 8)
    expect(int(field(run.lines, "CPU corrected", "corrected") or 0) > 0, "corrected must be > 0", errs)
    expect(field(run.lines, "CPU corrected", "uncorrectable") == "0", "uncorrectable must be 0", errs)
    expect(run.lines[-1] == "DONE", "DONE", errs)
    finish("s2_repaired", 8, S2_RAW, run, errs)


@cocotb.test()
async def s3_rejected(dut):
    rng = random.Random(3)
    clear_faults(dut)
    res = check_map(S2_RAW, 0, steer_used=False, repairable=False)
    apply_map(dut, S2_RAW, allocate(S2_RAW, CFG, 8), rng)
    run = await boot(dut, 0)
    errs = []
    lines = run.lines
    expect(field(lines, "BIST pass", "pass") == "0", "BIST pass=0", errs)
    expect(field(lines, "BIST pass", "code") == "1", "fail code 1 reported over the CSR/UART", errs)
    expect(any(ln.startswith("BIST FAIL") for ln in lines), "BIST FAIL line", errs)
    expect(lines[-1] == "HALT", "HALT", errs)
    expect(not any(ln.startswith(("LOAD", "RUN")) for ln in lines), "no LOAD/RUN line", errs)
    expect(run.gpio and run.gpio[-1][0] == 0xEE, "GPIO 0xEE", errs)
    finish("s3_rejected", 0, S2_RAW, run, errs)


A1, A2, A3, A4 = 40, 45, 50, 60


@cocotb.test()
async def s4_infield(dut):
    rng = random.Random(4)
    clear_faults(dut)
    res = check_map(S4_RAW, 8, steer_used=True, spares=1, ecc=0)
    assert all(w < len(IMAGE) for w in S4_RAW)
    assert all(a not in S4_RAW and a < len(IMAGE) for a in (A1, A2, A3, A4)), "a1..a4 must be clean code words"
    apply_map(dut, S4_RAW, res, rng)
    snap = {}

    def h1():
        flip_bits(dut, A1, 1 << 7)
        stuck_active(dut, A2, 9)

    def h2():
        stuck_active(dut, A3, 11)

    def h3():
        flip_bits(dut, A4, 1 << 13)

    def h4():
        snap["state"] = snapshot(dut)

    run = await boot(dut, 8 | 32 | 64, {0xA1: h1, 0xA2: h2, 0xA3: h3, 0xA4: h4}, max_cycles=4_500_000)
    errs = []
    common_pass_checks(run, res, errs, 8)
    lines = run.lines
    ip = lines.index("PASS") if "PASS" in lines else len(lines)
    before = sorted(e for e in events(lines[:ip]))
    expect(before == sorted([("SOFT", A1), ("PROMOTED", A2), ("SOFT", A4)]), f"events before PASS: {before}", errs)
    exp = scrub_pass(snap["state"], True, 8)
    after = events(lines[ip:])
    expect(after == [(KIND_NAMES[k], a) for a, k in exp.events], f"events after PASS {after} != model {exp.events}", errs)
    expect(("HARD_ECC", A3) in after, "HARD_ECC a3 after PASS", errs)
    sc = next((ln for ln in lines if ln.startswith("SCRUB ")), "")
    expect(f"promoted=1" in sc and "ue=0" in sc and "overflow=0" in sc, f"SCRUB line {sc}", errs)
    expect(f"ecc_field={exp.pass_ecc}" in sc and f"alarm={int(exp.budget_alarm)}" in sc, f"SCRUB vs model {sc}", errs)
    expect(f"soft={2 + exp.soft}" in sc, f"soft count {sc}", errs)
    expect("LOOP runs=24 mismatches=0" in lines, "LOOP mismatches", errs)
    expect(field(lines, "CPU corrected", "uncorrectable") == "0", "uncorrectable 0", errs)
    sigs = sig_values(lines)
    expect(len(sigs) == 2, "two SIG lines", errs)
    if len(sigs) == 2:
        steer2, sp2 = from_signature(sigs[1], CFG)
        expect(A2 in sp2 and steer2 == res.steer and res.spare_words <= sp2, f"second SIG spare set {sorted(sp2)}", errs)
    expect(lines[-1] == "DONE", "DONE", errs)
    finish("s4_infield", 8, S4_RAW, run, errs)


@cocotb.test()
async def s5_uncorrectable(dut):
    clear_faults(dut)
    assert 255 >= len(IMAGE) + 36, "word 255 must be outside the payload image and its data"

    def h1():
        flip_bits(dut, 255, (1 << 3) | (1 << 11))

    run = await boot(dut, 8 | 32, {0xA1: h1})
    errs = []
    lines = run.lines
    expect("UNCORRECTABLE scrub=1 addr=ff cpu=0" in lines, "UNCORRECTABLE line", errs)
    expect("CPU read addr=ff uncorrectable=1" in lines, "CPU read line", errs)
    expect("BYTE store to addr=ff: uncorrectable=1" in lines, "byte store must not launder the word", errs)
    expect("WORD store to addr=ff: uncorrectable=0" in lines, "word store must recover the word", errs)
    expect(run.gpio and run.gpio[-1][0] == 0xEE, "GPIO 0xEE", errs)
    expect("DONE" not in lines and lines[-1] == "HALT", "no DONE, HALT", errs)
    finish("s5_uncorrectable", 8, {}, run, errs)


@cocotb.test()
async def s6_coupling(dut):
    """An inversion coupling fault between two partitions (aggressor word 248, victim word 3) at K = 8: no single-partition pass
    sees it, the ECC-budget audit counts the victim, so the BIST line must report ecc=1 (expectation: triad.faultsim.run_bist)."""
    from types import SimpleNamespace

    from triad.faultsim import Coupling, Faults, Memory, run_bist

    clear_faults(dut)
    c = core(dut)
    for a in range(WORDS):
        c.mem[a].value = 0
        c.tf_up[a].value = 0
        c.tf_down[a].value = 0
    for k in range(8):
        c.cp_valid[k].value = 0
    f = Faults()
    f.coupling.append(Coupling("in", 248, 5, 1, 3, 7, 0))
    c.cp_valid[0].value, c.cp_kind[0].value = 1, 0
    c.cp_aw[0].value, c.cp_ab[0].value, c.cp_dir[0].value = 248, 5, 1
    c.cp_vw[0].value, c.cp_vb[0].value, c.cp_val[0].value = 3, 7, 0
    c.fm_enable.value = 1
    ref, _ = run_bist(Memory(WORDS, PW, f), CFG, DW, 8, 6)
    assert ref.passed and ref.ecc_words == 1 and ref.planned == 0, ref
    res = SimpleNamespace(ecc_words=ref.ecc_words, spare_words=frozenset(ref.spare_order), steer=tuple(tuple(p) for p in ref.steer))
    try:
        run = await boot(dut, 8)
        errs = []
        common_pass_checks(run, res, errs, 8)
        expect(run.lines[-1] == "DONE", "DONE", errs)
        finish("s6_coupling", 8, {}, run, errs)
    finally:
        c.fm_enable.value = 0
        for k in range(8):
            c.cp_valid[k].value = 0
        await FallingEdge(dut.clk)


@cocotb.test()
async def s7_late_ecc(dut):
    """A stuck-at cell injected as pass 3 starts: neither the pass-2 plan nor the audit saw it, so only the corrected
    reads of pass 3 (l_valid) count it; the BIST line must report ecc=1 on an otherwise clean die at K = 8."""
    from types import SimpleNamespace

    clear_faults(dut)
    armed = []

    async def watch():
        while True:
            await RisingEdge(dut.clk)
            if int(dut.dut.u_triad.u_ctrl.state.value) in (14, 15) and not armed:   # P3_GO / P3_MARCH
                armed.append(1)
                stuck_active(dut, 200, 5)
                return

    w = cocotb.start_soon(watch())
    try:
        run = await boot(dut, 8)
    finally:
        w.kill()
        clear_faults(dut)
    errs = []
    expect(bool(armed), "fault was never injected", errs)
    plan = allocate({}, CFG, 8)
    res = SimpleNamespace(ecc_words=1, spare_words=plan.spare_words, steer=plan.steer)
    common_pass_checks(run, res, errs, 8)
    expect(run.lines[-1] == "DONE", "DONE", errs)
    finish("s7_late_ecc", 8, {200: 1 << 5}, run, errs)


@cocotb.test()
async def zz_random(dut):
    n = int(os.environ.get("SOC_DIES", "20"))
    if n == 0:
        return
    rng = random.Random(20261201)
    geom = Geometry(WORDS, PW, 2)
    passed = failed = 0
    bad = []
    for die in range(n):
        clear_faults(dut)
        mix = rng.choice(["mixed", "date06_logic", "oehler_d2"])
        nd = rng.randint(0, 10)
        k = rng.choice([0, 2, 8])
        raw = sample_mix(rng, geom, nd, mix)
        res = allocate(raw, CFG, k)
        for w, m in raw.items():
            pol = rng.getrandbits(PW)
            set_fault(dut, w, m & pol, m & ~pol & ((1 << PW) - 1))
        run = await boot(dut, k)
        lines = run.lines
        errs = []
        rtl_pass = field(lines, "BIST pass", "pass")
        expect(rtl_pass == str(int(res.repairable)), f"pass {rtl_pass} vs model {res.repairable}", errs)
        sig_ok = ""
        if res.repairable:
            common_pass_checks(run, res, errs, k)
            sig_ok = int("SIG " in run.text)
            expect(lines[-1] == "DONE", "DONE", errs)
            passed += 1
        else:
            expect(lines[-1] == "HALT" and any(ln.startswith("BIST FAIL") for ln in lines), "reject path", errs)
            expect(not any(ln.startswith(("LOAD", "RUN")) for ln in lines), "no LOAD/RUN", errs)
            failed += 1
        ok = not errs
        record(f"random_{die:02d}", run, dict(
            die=die, mix=mix, defects=nd, K=k, model_pass=int(res.repairable), rtl_pass=rtl_pass, ecc=field(lines, "BIST pass", "ecc"),
            spare=field(lines, "BIST pass", "spare"), sig_ok=sig_ok,
            load="ok" if any(ln.startswith("LOAD ok") for ln in lines) else "",
            byte="ok" if "BYTE ok" in lines else "", match="MATCH" if any(ln.startswith("RUN") and ln.endswith(" MATCH") for ln in lines) else "",
            cycles=run.cycles, result="PASS" if ok else "FAIL"), path="soc_random.csv")
        if errs:
            bad.append((die, errs, run.text))
    dut._log.info("random dies: %d repairable, %d rejected", passed, failed)
    assert not bad, str(bad[0])
