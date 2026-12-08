#!/usr/bin/env python3
"""Render six annotated waveforms from the demo die dump (phase-10 RTL, 20 states).

State names are parsed from rtl/bisr_ctrl.v itself (the same regex as tools/site_data.py), so the
axis cannot go stale against the RTL. Usage: python tools/demo/waves.py <dump.vcd|.fst> <outdir>;
the dump comes from tools/demo/die.sh "<faults>" <K> --waves on the documented demo die."""
import re
import subprocess, sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path.home() / "work/triad_bisr"
_rtl = (ROOT / "rtl" / "bisr_ctrl.v").read_text(encoding="utf-8")
_m = re.search(r"localparam \[4:0\]\s*(IDLE\s*=.*?);", _rtl, re.S)
if not _m:
    sys.exit("rtl/bisr_ctrl.v: state localparams not found")
STATES = {int(v): n for n, v in re.findall(r"(\w+)\s*=\s*5'd(\d+)", _m.group(1))}
if len(STATES) != 20:
    sys.exit(f"rtl/bisr_ctrl.v: expected 20 states, parsed {len(STATES)}")
WANT = {
 "top_tb.dut.u_ctrl.state": "state",
 "top_tb.dut.u_march.f_valid": "f_valid",
 "top_tb.dut.u_march.f_addr": "f_addr",
 "top_tb.dut.u_ctrl.steer_we": "steer_we",
 "top_tb.dut.u_ctrl.spare_we": "spare_we",
 "top_tb.dut.u_ctrl.spare_addr": "spare_addr",
 "top_tb.dut.u_ctrl.seed_we": "seed_we",
 "top_tb.dut.u_march.ce_valid": "ce_valid",
 "top_tb.dut.aud_count": "aud_count",
 "top_tb.bist_done": "done",
 "top_tb.req_en": "req_en",
 "top_tb.req_we": "req_we",
 "top_tb.req_addr": "req_addr",
 "top_tb.rvalid": "rvalid",
 "top_tb.rd_ce": "rd_ce",
}

def load(path):
    if str(path).endswith(".fst"):
        vcd = str(path)[:-4] + ".vcd"
        if not Path(vcd).exists():
            subprocess.run(["fst2vcd", str(path), "-o", vcd], check=True)
        path = vcd
    ids, scope, series = {}, [], {}
    t = 0
    with open(path) as fh:
        for ln in fh:
            if ln.startswith("$scope"): scope.append(ln.split()[2])
            elif ln.startswith("$upscope"): scope.pop()
            elif ln.startswith("$var"):
                p = ln.split()
                full = ".".join(scope + [p[4]])
                if full in WANT:
                    ids[p[3]] = WANT[full]; series[WANT[full]] = []
            elif ln.startswith("#"): t = int(ln[1:])
            elif ln and ln[0] in "01xz" and ln[1:].strip() in ids:
                series[ids[ln[1:].strip()]].append((t, 1 if ln[0] == "1" else 0))
            elif ln.startswith("b"):
                v, i = ln[1:].split()
                if i in ids and "x" not in v and "z" not in v:
                    series[ids[i]].append((t, int(v, 2)))
    return series

s = load(sys.argv[1])
NS = 1e-3
def us(t): return t * NS / 1000.0
tend = max(t for v in s.values() for t, _ in v)

def window(key, t0, t1):
    """samples in [t0,t1] plus the last sample before t0 (carries state into the window)"""
    d = s.get(key, [])
    out, prior = [], None
    for t, v in d:
        tt = us(t)
        if tt < t0: prior = (t0, v)
        elif tt <= t1: out.append((tt, v))
        else: break
    if prior: out.insert(0, prior)
    return out

def plot(rows, fname, t0, t1, title):
    fig, ax = plt.subplots(len(rows), 1, figsize=(13, 1.6 * len(rows) + 1.2), sharex=True)
    if len(rows) == 1: ax = [ax]
    for a, spec in zip(ax, rows):
        key, label, kind = spec[0], spec[1], spec[2]
        d = window(key, t0, t1)
        if len(d) < 2 and kind != "addr-at-pulse":
            a.text(0.5, 0.5, f"{key}: constant or no data", transform=a.transAxes, fontsize=8)
        ts = [t for t, _ in d]; vs = [v for _, v in d]
        a.step(ts, vs, where="post", color="#0f5c5a", lw=1.3)
        a.set_ylabel(label, rotation=0, ha="right", va="center", fontsize=8)
        if kind == "state":
            yy = sorted(STATES); a.set_yticks(yy); a.set_yticklabels([STATES[k] for k in yy], fontsize=6)
            a.set_ylim(-0.7, max(yy) + 1.4)
        elif kind == "bit":
            a.set_yticks([0, 1]); a.set_ylim(-0.25, 1.55)
        elif kind == "count":
            a.set_ylim(-0.3, max(vs + [1]) + 0.6)
        elif kind == "hex":
            a.set_yticks([]); a.set_ylim(-0.3, 1.3)
            last = None
            mask = None
            if len(spec) > 3:
                mask = window(spec[3], t0 - 1, t1)
            mi = 0
            for tt, vv in d:
                show = True
                if mask:
                    while mi + 1 < len(mask) and mask[mi + 1][0] <= tt: mi += 1
                    show = bool(mask[mi][1])
                if show and t0 + 0.02 < tt and vv != last:
                    a.annotate(str(vv), (tt, 0.55), fontsize=8, rotation=90, color="#9a5b00")
                last = vv
        if kind == "addr-at-pulse":
            # annotate the value of a second signal whenever this one rises
            other = window(spec[3], t0 - 1, t1)
            oi = 0
            seen = set()
            for (tt, vv), nxt in zip(d, d[1:] + [(t1, 0)]):
                if vv and (tt, ) not in seen:
                    while oi + 1 < len(other) and other[oi + 1][0] <= tt: oi += 1
                    if other and tt > t0 + 0.02:
                        a.annotate(str(other[oi][1]), (tt, 1.02), fontsize=6, rotation=90, color="#9a5b00")
    ax[-1].set_xlabel("time (us)")
    ax[0].set_xlim(t0, t1)
    fig.suptitle(title, fontsize=10)
    fig.tight_layout()
    fig.savefig(fname, dpi=110)
    print("wrote", fname)

out = sys.argv[2]

# Fig 1: whole BIST
plot([("state", "state", "state"), ("f_valid", "fault\nreport", "bit"), ("steer_we", "steer_we", "bit"),
      ("spare_we", "spare_we", "bit"), ("seed_we", "seed_we", "bit"), ("ce_valid", "ce_valid", "bit"), ("done", "bist_done", "bit")],
     out + "/w1_overview.png", 0, 6160,
     "BIST of one die (11 faulty cells in 5 words, K=1), clock 40 ns — total 153640 cycles = 6145.6 us")

# Fig 2: pass 1 of partition 3 (words 48-63; faults in 50/51/52)
plot([("state", "state", "state"), ("f_valid", "fault\nreport", "bit", "f_addr")],
     out + "/w2_pass1_part.png", 400, 500,
     "Zoom: pass 1 of partition 3 — raw March run; numbers are the failing words 50 / 51 / 52")

# Fig 3: pass 2 of partition 7 — word 120 gets a spare word
plot([("state", "state", "state"), ("steer_we", "steer_we", "bit"), ("spare_we", "spare_we", "bit"),
      ("spare_addr", "spare_addr", "hex", "spare_we")],
     out + "/w3_pass2.png", 3300, 3425,
     "Zoom: pass 2 of partition 7 — steering written at P2_STEER, spare word for word 120 at P2_SCAN_M (idx 8)")

# Fig 4: the ECC budget story: seeding in pass 2, audit, pass-3 corrected reads
plot([("state", "state", "state"), ("seed_we", "seed_we", "bit"), ("aud_count", "ECC store\ncount", "count"),
      ("f_valid", "raw fault\n(audit)", "bit"), ("ce_valid", "ce_valid", "bit")],
     out + "/w4_audit_p3.png", 3900, 6160,
     "The K-budget mechanism: word 52 seeded at 3940.6 us (count 0->1), audit finds nothing new, pass 3 corrects it 15x (dedup: count stays 1 = K)")

# Fig 5: user accesses after BIST — write burst then reads, 3-edge read latency
plot([("req_en", "req_en", "bit"), ("req_we", "req_we", "bit"), ("req_addr", "req_addr", "hex"),
      ("rvalid", "rvalid", "bit"), ("rd_ce", "rd_ce", "bit")],
     out + "/w5_user.png", 6155.8, 6157.4,
     "Zoom: user accesses after BIST — numbers are addresses; rvalid rises three clock edges after the read request")

# Fig 5b: the read of word 52 is corrected by the ECC
ev = [(us(t), v) for t, v in s.get("rd_ce", []) if us(t) > 6145 and v]
if ev:
    tc = ev[0][0]
    plot([("req_en", "req_en", "bit"), ("req_addr", "req_addr", "hex"),
          ("rvalid", "rvalid", "bit"), ("rd_ce", "rd_ce", "bit")],
         out + "/w5b_user_ecc.png", tc - 0.75, tc + 0.45,
         "Zoom: user read of word 52 after BIST — the ECC corrects the hard fault on the fly (rd_ce), data returned is correct")
print("done")
