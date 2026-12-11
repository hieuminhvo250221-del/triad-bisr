#!/usr/bin/env python3
"""Cycle-level timing views of the demo die, drawn from the real dump (every transition at its simulated time).

python tools/demo/timing_views.py <dump.vcd|.fst> <outdir>
The dump comes from  tools/demo/die.sh "10:1,10:2,10:3,10:4,120:5,120:6,120:7,120:8,50:1,51:2,52:3" 1 --waves .
The windows are located by events in the dump (first fault report, first spare-word write, ...), not by fixed times;
the script stops if an expected event is missing.  Rising clock edge n is at 20 ns + n * 40 ns (tb/top_tb.v)."""
import bisect
import math
import re
import subprocess
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Rectangle

ROOT = Path(__file__).resolve().parents[2]
PERIOD, EDGE0 = 40000, 20000  # ps
SCOPES = {"top_tb": "", "top_tb.dut": "dut.", "top_tb.dut.u_ctrl": "ctrl.", "top_tb.dut.u_march": "march.",
          "top_tb.dut.u_audit": "audit.", "top_tb.dut.u_mem": "mem."}
_m = re.search(r"localparam \[4:0\]\s*(IDLE\s*=.*?);", (ROOT / "rtl" / "bisr_ctrl.v").read_text(encoding="utf-8"), re.S)
STATES = {int(v): n for n, v in re.findall(r"(\w+)\s*=\s*5'd(\d+)", _m.group(1))} if _m else {}
if len(STATES) != 20:
    sys.exit(f"rtl/bisr_ctrl.v: expected 20 states, parsed {len(STATES)}")


def edge(n):
    return EDGE0 + n * PERIOD


def cyc(t):
    return (t - EDGE0) // PERIOD


class Dump:
    def __init__(self, path):
        if str(path).endswith(".fst"):
            vcd = str(path)[:-4] + ".vcd"
            if not Path(vcd).exists() or Path(vcd).stat().st_mtime < Path(path).stat().st_mtime:
                subprocess.run(["fst2vcd", str(path), "-o", vcd], check=True)
            path = vcd
        ids, scope, self.s, self.w = {}, [], {}, {}
        t = 0
        with open(path) as fh:
            for ln in fh:
                c = ln[0]
                if c == "#":
                    t = int(ln[1:])
                elif c in "01xz":
                    for name in ids.get(ln[1:].strip(), ()):
                        self.s[name].append((t, c))
                elif c == "b":
                    v, k = ln[1:].split()
                    for name in ids.get(k, ()):
                        self.s[name].append((t, v))
                elif c == "$":
                    p = ln.split()
                    if p[0] == "$scope":
                        scope.append(p[2])
                    elif p[0] == "$upscope":
                        scope.pop()
                    elif p[0] == "$var" and ".".join(scope) in SCOPES:
                        name = SCOPES[".".join(scope)] + p[4]
                        ids.setdefault(p[3], []).append(name)
                        self.s[name] = []
                        self.w[name] = int(p[2])
        self.t = {k: [x[0] for x in v] for k, v in self.s.items()}

    def at(self, name, t):
        i = bisect.bisect_right(self.t[name], t) - 1
        return self.s[name][i][1] if i >= 0 else "x"

    def num(self, name, t):
        v = self.at(name, t)
        return int(v, 2) if set(v) <= {"0", "1"} else None

    def rises(self, name):
        return [t for t, v in self.s[name] if v == "1"]

    def segs(self, name, t0, t1):
        out, cur, ta = [], self.at(name, t0), t0
        i, j = bisect.bisect_right(self.t[name], t0), bisect.bisect_left(self.t[name], t1)
        for t, v in self.s[name][i:j]:
            if v != cur:
                out.append((ta, t, cur))
                ta, cur = t, v
        out.append((ta, t1, cur))
        return out

    def state_edges(self, name, part=None):
        """clock cycles in which bisr_ctrl enters state `name` (optionally only for one partition)"""
        code = next(k for k, v in STATES.items() if v == name)
        out = []
        for t, v in self.s["ctrl.state"]:
            if set(v) <= {"0", "1"} and int(v, 2) == code and (part is None or self.num("ctrl.part", t + 1) == part):
                out.append(cyc(t))
        return out


def text_of(d, name, v, kind):
    if not set(v) <= {"0", "1"}:
        return "x"
    n = int(v, 2)
    if kind == "state":
        return STATES.get(n, "?")
    if kind == "dec":
        return str(n)
    return "%0*X" % (max(1, math.ceil(d.w[name] / 4)), n)


TEAL, GREY = "#0f5c5a", "#b9b9b9"


def draw(d, fname, title, windows, rows, notes=(), spans=()):
    n = len(rows)
    widths = [c1 - c0 + 1.25 for c0, c1 in windows]
    fig_w = 13.0
    fig, axes = plt.subplots(1, len(windows), figsize=(fig_w, 0.40 * n + 1.7), squeeze=False,
                             gridspec_kw={"width_ratios": widths, "wspace": 0.05})
    for wi, (ax, (c0, c1)) in enumerate(zip(axes[0], windows)):
        t0, t1 = edge(c0) - PERIOD // 4, edge(c1 + 1)
        ps_per_pt = (t1 - t0) / (fig_w * 0.80 * widths[wi] / sum(widths) * 72)
        for c in range(c0, c1 + 2):
            ax.axvline(edge(c), color="#cfcfcf", lw=0.6, ls=":", zorder=0)
        for ca, cb, colour in spans:
            if ca <= c1 and cb >= c0:
                ax.axvspan(edge(max(ca, c0)), edge(min(cb, c1) + 1), color=colour, alpha=0.16, zorder=0)
        for ri, (sig, label, kind) in enumerate(rows):
            y = -ri
            lo, hi, mid = y + 0.12, y + 0.78, y + 0.45
            sg = d.segs(sig, t0, t1)
            if kind == "bit":
                xs, ys = [], []
                for ta, tb, v in sg:
                    if v in "01":
                        yy = hi if v == "1" else lo
                        xs += [ta, tb]
                        ys += [yy, yy]
                    else:
                        ax.add_patch(Rectangle((ta, lo), tb - ta, hi - lo, facecolor="#e6e6e6", edgecolor=GREY, lw=0.5, hatch="///"))
                        xs += [ta, tb]
                        ys += [mid, mid]
                ax.plot(xs, ys, color=TEAL, lw=1.25, solid_joinstyle="miter")
            else:
                for ta, tb, v in sg:
                    known = set(v) <= {"0", "1"}
                    sl = min(2200, (tb - ta) / 2)
                    a = ta + (sl if ta > t0 else 0)
                    b = tb - (sl if tb < t1 else 0)
                    pts = [(a, lo), (b, lo), (tb, mid) if tb < t1 else (tb, lo), (b, hi), (a, hi), (ta, mid) if ta > t0 else (ta, hi)]
                    if tb >= t1:
                        pts = [(a, lo), (tb, lo), (tb, hi), (a, hi), (ta, mid) if ta > t0 else (ta, hi)]
                    ax.add_patch(Polygon(pts, closed=True, facecolor="#eef6f5" if known else "#e6e6e6", edgecolor=TEAL if known else GREY,
                                         lw=0.9, hatch=None if known else "///"))
                    txt = text_of(d, sig, v, kind)
                    if known and (tb - ta) > (len(txt) * 4.6 + 4) * ps_per_pt:
                        ax.text((ta + tb) / 2, mid, txt, ha="center", va="center", fontsize=7, family="monospace", color="#222222", clip_on=True)
        for c, txt in notes:
            if c0 <= c <= c1:
                ax.text(edge(c) + PERIOD / 2, 1.08, txt, ha="center", va="bottom", fontsize=7, color="#9a5b00")
        ax.set_xlim(t0, t1)
        ax.set_ylim(-(n - 1) - 0.1, 1.75)
        ax.set_xticks([edge(c) for c in range(c0, c1 + 1)])
        ax.set_xticklabels([str(c) for c in range(c0, c1 + 1)], fontsize=6.5)
        ax.tick_params(axis="x", length=2)
        ax.set_yticks([-ri + 0.45 for ri in range(n)])
        ax.set_yticklabels([r[1] for r in rows] if wi == 0 else [], fontsize=7.5, family="monospace")
        ax.tick_params(axis="y", length=0)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.set_xlabel("edge %d = %.2f us" % (c0, edge(c0) / 1e6), fontsize=7.5)
    fig.suptitle(title + "   (x axis: number of the rising clock edge; 40 ns per cycle)", fontsize=9.5, x=0.5, y=0.985)
    fig.subplots_adjust(left=0.115, right=0.99, top=0.90, bottom=0.11 + 0.25 / (0.40 * n + 1.7))
    fig.savefig(fname, dpi=130)
    plt.close(fig)
    print("wrote", fname)


def main():
    d = Dump(sys.argv[1])
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    CLK = ("clk", "clk", "bit")
    ST = ("ctrl.state", "ctrl.state", "state")

    def one(lst, what):
        if not lst:
            sys.exit(f"dump: no {what}")
        return lst[0]

    # 1. reset and start
    n = cyc(one(d.rises("bist_start"), "bist_start pulse")) + 1
    draw(d, out / "t01_start.png", "1. Reset, start, first March writes", [(0, n + 6)],
         [CLK, ("rst_n", "rst_n", "bit"), ("bist_start", "bist_start", "bit"), ("bist_busy", "bist_busy", "bit"), ST, ("ctrl.part", "ctrl.part", "hex"),
          ("ctrl.m_start", "m_start", "bit"), ("dut.m_busy", "m_busy", "bit"), ("march.elem", "march.elem", "dec"),
          ("mem.csb", "mem.csb", "bit"), ("mem.web", "mem.web", "bit"), ("mem.addr", "mem.addr", "hex"), ("mem.din", "mem.din", "hex")],
         notes=[(n, "start sampled"), (n + 1, "w0 addr 0")], spans=[(n, n, "#f2c14e")])

    # 2. March read - compare - write around the first fault report
    n = cyc(one(d.rises("march.f_valid"), "fault report"))
    draw(d, out / "t02_march_fault.png", "2. March element r0,w1 on words 9..B: the first fault report (word 0A)", [(n - 9, n + 3)],
         [CLK, ST, ("march.elem", "march.elem", "dec"), ("march.cur", "march.cur", "hex"), ("mem.csb", "mem.csb", "bit"), ("mem.web", "mem.web", "bit"),
          ("mem.addr", "mem.addr", "hex"), ("mem.din", "mem.din", "hex"), ("mem.dout", "mem.dout", "hex"), ("march.rraw", "march.rraw", "hex"),
          ("march.f_valid", "f_valid", "bit"), ("march.f_addr", "f_addr", "hex"), ("march.f_diff", "f_diff", "hex")],
         notes=[(n - 4, "read 0A"), (n - 3, "dout = " + text_of(d, "mem.dout", d.at("mem.dout", edge(n - 2) - 1000), "hex")), (n - 2, "m_dout_q"),
                (n - 1, "rraw"), (n, "report + w1")], spans=[(n - 4, n - 4, "#f2c14e"), (n, n, "#e4572e")])

    # 3. pass 1, partition 3: March -> enumerator -> DP update -> next partition
    a = one(d.state_edges("P1_ENS", 3), "P1_ENS of partition 3")
    b = one(d.state_edges("P1_UPD", 3), "P1_UPD of partition 3")
    draw(d, out / "t03_pass1_handoff.png", "3. Pass 1, partition 3: March ends, the enumerator runs, the DP row is updated", [(a - 3, a + 3), (b - 3, b + 4)],
         [CLK, ST, ("ctrl.part", "ctrl.part", "hex"), ("dut.m_busy", "m_busy", "bit"), ("dut.m_done", "m_done", "bit"), ("ctrl.en_start", "en_start", "bit"),
          ("dut.en_busy", "en_busy", "bit"), ("dut.en_done", "en_done", "bit"), ("dut.dp_upd", "dp_upd", "bit"), ("ctrl.m_start", "m_start", "bit"),
          ("dut.m_base", "m_base", "hex")],
         notes=[(a - 1, "m_done"), (a + 1, "enumerate"), (b - 1, "en_done"), (b, "dp_upd"), (b + 1, "next part")])
    print("   enumerator of partition 3: %d cycles in P1_ENUM" % (b - (a + 1)))

    # 4. DECIDE
    n = one(d.state_edges("DECIDE"), "DECIDE")
    draw(d, out / "t04_decide.png", "4. End of pass 1: DECIDE, then pass 2 starts with partition F", [(n - 3, n + 5)],
         [CLK, ST, ("ctrl.part", "ctrl.part", "hex"), ("dut.dp_upd", "dp_upd", "bit"), ("dut.best_total", "best_total", "dec"), ("ctrl.fail_code", "fail_code", "dec"),
          ("ctrl.r_rem", "r_rem", "dec"), ("ctrl.en_clear", "en_clear", "bit"), ("ctrl.m_start", "m_start", "bit"), ("dut.m_base", "m_base", "hex"),
          ("dut.m_raw", "m_raw", "bit")],
         notes=[(n, "DECIDE")], spans=[(n, n, "#f2c14e")])

    # 5. pass 2, partition 7: steering write and spare-word write
    a = one(d.state_edges("P2_STEER", 7), "P2_STEER of partition 7")
    b = cyc(one(d.rises("ctrl.spare_we"), "spare_we"))
    draw(d, out / "t05_pass2_repair.png", "5. Pass 2, partition 7: steering table write, then the scan writes spare word 78 (word 120)", [(a - 2, a + 5), (b - 3, b + 3)],
         [CLK, ST, ("dut.en_done", "en_done", "bit"), ("ctrl.steer_we", "steer_we", "bit"), ("ctrl.steer_sel0", "steer_sel0", "hex"), ("ctrl.steer_sel1", "steer_sel1", "hex"),
          ("ctrl.r_rem", "r_rem", "dec"), ("ctrl.idx", "ctrl.idx", "hex"), ("ctrl.scan_ph", "scan_ph", "bit"), ("ctrl.c_multi", "c_multi", "bit"),
          ("ctrl.c_single", "c_single", "bit"), ("ctrl.spare_we", "spare_we", "bit"), ("ctrl.spare_addr", "spare_addr", "hex"), ("dut.stat_spare_words", "stat_spare", "dec")],
         notes=[(a, "steer_we"), (b, "spare_we")], spans=[(a, a, "#f2c14e"), (b, b, "#e4572e")])

    # 6. seed of the ECC-word store
    n = cyc(one(d.rises("ctrl.seed_we"), "seed_we"))
    a = one(d.state_edges("P2_STEER", 3), "P2_STEER of partition 3")
    draw(d, out / "t06_seed_count.png", "6. Pass 2, partition 3: two columns steered, then word 34 (52) is left to the ECC and seeded into the store", [(a - 2, a + 2), (n - 3, n + 4)],
         [CLK, ST, ("ctrl.steer_we", "steer_we", "bit"), ("ctrl.steer_sel0", "steer_sel0", "hex"), ("ctrl.steer_sel1", "steer_sel1", "hex"), ("ctrl.idx", "ctrl.idx", "hex"), ("ctrl.scan_ph", "scan_ph", "bit"), ("ctrl.c_single", "c_single", "bit"), ("ctrl.seed_we", "seed_we", "bit"),
          ("audit.seed_addr", "seed_addr", "hex"), ("audit.ev", "audit.ev", "bit"), ("audit.ins_v", "audit.ins_v", "bit"), ("audit.ins_a", "audit.ins_a", "hex"),
          ("audit.present", "present", "bit"), ("audit.busy", "audit.busy", "bit"), ("audit.count", "audit.count", "dec"), ("audit.over", "audit.over", "bit")],
         notes=[(a, "steer_we"), (n, "seed_we"), (n + 1, "staged"), (n + 2, "count = 1")], spans=[(a, a, "#f2c14e"), (n, n, "#f2c14e"), (n + 2, n + 2, "#3a7d44")])

    # 7. audit pass: start, the event of word 52, end
    a = one(d.state_edges("AUD_GO"), "AUD_GO")
    c = one(d.state_edges("AUD_END"), "AUD_END")
    ev = [t for t in d.rises("audit.a_valid") if edge(a) < t < edge(c) and d.num("audit.a_addr", t + 1) == 52]
    b = cyc(one(ev, "audit event of word 52"))
    draw(d, out / "t07_audit.png", "7. Audit pass: raw March over the whole memory; the event of word 34 (52) is already in the store", [(a - 2, a + 2), (b - 5, b + 2), (c - 2, c + 2)],
         [CLK, ST, ("ctrl.aud_active", "aud_active", "bit"), ("ctrl.m_start", "m_start", "bit"), ("dut.m_len", "m_len", "hex"), ("dut.m_raw", "m_raw", "bit"),
          ("mem.csb", "mem.csb", "bit"), ("mem.addr", "mem.addr", "hex"), ("mem.dout", "mem.dout", "hex"), ("audit.a_valid", "a_valid", "bit"),
          ("audit.a_addr", "a_addr", "hex"), ("audit.a_hit", "a_hit", "bit"), ("audit.ins_v", "audit.ins_v", "bit"), ("audit.present", "present", "bit"),
          ("audit.count", "audit.count", "dec"), ("dut.aud_over", "aud_over", "bit")],
         notes=[(a, "AUD_GO"), (b, "a_valid"), (b + 1, "present"), (c, "AUD_END")], spans=[(b, b, "#f2c14e")])

    # 8. pass 3: corrected read of word 52
    n = cyc(one(d.rises("march.ce_valid"), "ce_valid"))
    draw(d, out / "t08_pass3_ce.png", "8. Pass 3 (repaired view): reading word 34 (52) needs the ECC; the store already holds it", [(n - 5, n + 3)],
         [CLK, ST, ("march.cur", "march.cur", "hex"), ("mem.csb", "mem.csb", "bit"), ("mem.web", "mem.web", "bit"), ("mem.addr", "mem.addr", "hex"),
          ("mem.dout", "mem.dout", "hex"), ("march.rd_ce", "rd_ce", "bit"), ("march.rd_ue", "rd_ue", "bit"), ("march.ce_valid", "ce_valid", "bit"),
          ("march.f_valid", "f_valid", "bit"), ("audit.l_valid", "l_valid", "bit"), ("audit.l_addr", "l_addr", "hex"), ("audit.present", "present", "bit"),
          ("audit.count", "audit.count", "dec")],
         notes=[(n - 4, "read 34"), (n, "ce_valid"), (n + 1, "present")], spans=[(n, n, "#f2c14e")])

    # 9. end of BIST, first user writes
    n = one(d.state_edges("P3_END"), "P3_END")
    draw(d, out / "t09_done.png", "9. End of pass 3: verdict, bist_done pulse, first user writes", [(n - 2, n + 7)],
         [CLK, ST, ("dut.m_done", "m_done", "bit"), ("dut.aud_over", "aud_over", "bit"), ("bist_busy", "bist_busy", "bit"), ("bist_done", "bist_done", "bit"),
          ("bist_pass", "bist_pass", "bit"), ("stat_fail_code", "fail_code", "dec"), ("stat_ecc_words", "ecc_words", "dec"), ("stat_spare_words", "spare_words", "dec"),
          ("req_en", "req_en", "bit"), ("req_we", "req_we", "bit"), ("req_addr", "req_addr", "hex"), ("req_wdata", "req_wdata", "hex"),
          ("mem.csb", "mem.csb", "bit"), ("mem.web", "mem.web", "bit")],
         notes=[(n, "P3_END"), (n + 1, "bist_done")], spans=[(n + 1, n + 1, "#3a7d44")])

    # 10. user read of word 52 after BIST
    done = one(d.rises("bist_done"), "bist_done")
    n = cyc(one([t for t in d.rises("rd_ce") if t > done], "rd_ce after BIST"))
    draw(d, out / "t10_user_read.png", "10. User reads of words 33, 34, 35 after BIST: three edges from request to data; word 34 is corrected", [(n - 6, n + 4)],
         [CLK, ("req_en", "req_en", "bit"), ("req_we", "req_we", "bit"), ("req_addr", "req_addr", "hex"), ("mem.csb", "mem.csb", "bit"), ("mem.addr", "mem.addr", "hex"),
          ("mem.dout", "mem.dout", "hex"), ("dut.rraw", "rraw", "hex"), ("rvalid", "rvalid", "bit"), ("rdata", "rdata", "hex"), ("rd_ce", "rd_ce", "bit"),
          ("rd_ue", "rd_ue", "bit")],
         notes=[(n - 2, "edge 1"), (n - 1, "edge 2"), (n, "edge 3: rvalid")], spans=[(n, n, "#f2c14e")])


if __name__ == "__main__":
    main()
