#!/usr/bin/env python3
r"""Generate the numbers and table bodies of the paper from results/ (nothing is typed by hand).

    python paper/gen_tables.py        # writes paper/gen/numbers.tex, n90_rows.tex, automb_rows.tex

In the paper a number is used as \num{key}; an unknown key is a LaTeX error.
"""
from __future__ import annotations

import csv
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
OUT = ROOT / "paper" / "gen"
MIX = {"date06_logic": "dl", "date06": "dp", "oehler_d1": "da", "oehler_d2": "db", "oehler_d3": "dc", "mixed": "mx"}
ALGO = {"triad_p16": "P16", "triad_p4": "P4", "triad_rel": "P1", "greedy_joint": "GR", "ef_exact_bb": "EF",
        "ef_exact": "EN", "exact_2d": "TD"}
MIX_LABEL = {"date06_logic": "DATE'06, matrix", "date06": "DATE'06, physical", "oehler_d1": "\\\"Ohler d1",
             "oehler_d2": "\\\"Ohler d2", "oehler_d3": "\\\"Ohler d3", "mixed": "own mix"}


def rd(x, digits: int = 1) -> str:
    return str(Decimal(str(x)).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP))


def read(path: Path) -> list[dict]:
    if not path.is_file():
        sys.exit(f"gen_tables: missing {path.relative_to(ROOT)}")
    with path.open(newline="") as fh:
        return list(csv.DictReader(fh))


def n90_interp(rate: dict[int, float]) -> float | None:
    prev_n, prev_r = 0, 1.0
    for n in sorted(rate):
        if rate[n] < 0.9:
            return prev_n + (0.9 - prev_r) / (rate[n] - prev_r) * (n - prev_n)
        prev_n, prev_r = n, rate[n]
    return None


def main() -> None:
    nums: dict[str, str] = {}
    summary = read(RES / "protocol" / "protocol_summary.csv")
    half = 0.0
    for r in summary:
        if r["mix"] in MIX and r["algo"] in ALGO and r["S"] == "2":
            nums[f"n90.{MIX[r['mix']]}.R{r['R']}.K{r['K']}.{ALGO[r['algo']]}"] = rd(r["n90"])
            half = max(half, (float(r["n90_hi"]) - float(r["n90_lo"])) / 2)
            if r["algo"] == "greedy_joint":
                nums[f"nrr.{MIX[r['mix']]}.R{r['R']}.K{r['K']}.GR"] = rd(100 * float(r["nrr"]), 0)
    nums["ci.half"] = rd(half)
    nums["nrr.min.other.GR"] = rd(100 * min(float(r["nrr"]) for r in summary if r["algo"] == "greedy_joint"
                                            and r["mix"] in MIX and r["mix"] != "date06_logic"), 0)
    nums["trials"] = r"10\,000" if {r["trials"] for r in summary} == {"10000"} else sys.exit("gen_tables: trials differ")
    rows = []
    for mix in ("date06_logic", "date06", "oehler_d1", "oehler_d2", "oehler_d3", "mixed"):
        for k in ("0", "8"):
            cells = [nums[f"n90.{MIX[mix]}.R2.K{k}.{a}"] for a in ("P16", "P4", "P1", "GR", "EF", "TD")]
            rows.append(f"{MIX_LABEL[mix]} & {k} & " + " & ".join(cells) + " \\\\")
    (OUT / "n90_rows.tex").write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")

    for r in read(RES / "reliability" / "fit_summary.csv"):
        if r["mix"] in MIX and (r["R"], r["S"], r["K"]) == ("2", "2", "8") and r["defects"] in ("2", "4", "6", "8") \
                and r["algo"] in ALGO:
            key = f"{MIX[r['mix']]}.n{r['defects']}.{ALGO[r['algo']]}"
            nums[f"ecc.{key}"] = rd(r["mean_ecc_words"], 2)
            nums[f"rr.{key}"] = rd(100 * float(r["repair_rate"]))
            if r["paired_triad_ecc"]:
                nums[f"eccpair.{key}"] = rd(r["paired_triad_ecc"], 2)
    for r in read(RES / "reliability" / "fit_sensitivity.csv"):
        if r["lifetime_h"] == "8760":
            key = f"f{r['fit_per_mbit']}.m{r['mbu'].replace('0.', '')}"
            nums[f"fitword.{key}"] = rd(r["per_word_due_fit"], 4)
            nums[f"fitclean.{key}"] = rd(r["clean_memory_due_fit"], 3)
            nums[f"fitceil.{key}"] = rd(r["k8_ceiling_due_fit"], 3)

    amb = {(r["mix"], r["defects"]): r for r in read(RES / "automb" / "automb_compare.csv")}
    trials = {r["trials"] for r in amb.values()}
    nums["amb.maps"] = f"{sum(int(r['trials']) for r in amb.values()):,}".replace(",", r"\,")
    rows = []
    for mix, counts in (("oehler_d2", ("2", "4", "6")), ("date06_logic", ("4", "6", "8"))):
        for n in counts:
            r = amb.get((mix, n)) or sys.exit(f"gen_tables: automb_compare.csv has no row for {mix}, {n} defects")
            pct = lambda c: rd(100 * int(r[c]) / int(r["trials"]))
            rows.append(f"{MIX_LABEL[mix]} & {n} & " + " & ".join(pct(c) for c in (
                "amb_greedy_word", "amb_deferred_word", "amb_exact_word", "triad_k8", "triad_p16_k8")) + " \\\\")
            nums[f"amb.{MIX[mix]}.n{n}.physexact"] = pct("amb_exact_phys")
    (OUT / "automb_rows.tex").write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    if trials != {"10000"}:
        sys.exit("gen_tables: automb trials differ")

    large: dict[tuple, dict[int, float]] = {}
    ltr: set[str] = set()
    for f in sorted((RES / "protocol_large").glob("protocol_large_*.csv")):
        for r in read(f):
            if r["mix"] in MIX and r["algo"] in ("triad_p64", "triad_p16", "triad_rel", "exact_2d"):
                large.setdefault((r["mix"], r["S"], r["K"], r["algo"]), {})[int(r["defects"])] = int(r["repaired"]) / int(r["trials"])
                ltr.add(r["mix"] + ":" + r["trials"])
    for (mix, s, k, algo), rate in large.items():
        v = n90_interp(rate)
        nums[f"large.{MIX[mix]}.S{s}.K{k}.{ {'triad_p64': 'P64', 'triad_p16': 'P16', 'triad_rel': 'P1', 'exact_2d': 'TD'}[algo] }"] = \
            rd(v) if v is not None else f"$>${max(rate)}"
    for item in sorted(ltr):
        mix, t = item.split(":")
        nums[f"large.{MIX[mix]}.trials"] = f"{int(t):,}".replace(",", r"\,")

    mass = read(RES / "verification" / "rtl_mass.csv")
    if any(int(r["mismatches"]) or r["sim_maps"] != r["maps"] for r in mass):
        sys.exit("gen_tables: rtl_mass.csv reports mismatches")
    nums["mass.maps"] = f"{sum(int(r['maps']) for r in mass):,}".replace(",", r"\,")
    lay = next(r for r in mass if r["config"] == "a8d24p4r2n6")
    for k in ("line_hit", "line_total", "toggle_hit", "toggle_total"):
        nums[f"mass.{k.replace('_', '.')}"] = f"{int(lay[k]):,}".replace(",", r"\,")

    sweep = read(RES / "verification" / "oracle_sweep.csv")
    if any(int(r["disagreements"]) for r in sweep):
        sys.exit("gen_tables: the oracle sweep recorded disagreements")
    nums["oracle.instances"] = f"{sum(int(r['instances']) for r in sweep):,}".replace(",", r"\,")
    nums["oracle.random"] = f"{sum(int(r['instances']) for r in sweep if r['part'].startswith('random')):,}".replace(",", r"\,")

    import re
    gates = (RES / "verification" / "summary.yaml").read_text(encoding="utf-8")
    m = re.search(r'id: mutation,.*?result: "(\d+) of (\d+)"', gates)
    if not m or m.group(1) != m.group(2):
        sys.exit("gen_tables: mutation gate is not 'N of N' in results/verification/summary.yaml")
    nums["ver.mutants"] = m.group(1)

    lines = ["% Generated by paper/gen_tables.py from results/ -- do not edit.",
             r"\makeatletter",
             r"\newcommand{\num}[1]{\ifcsname num@#1\endcsname\csname num@#1\endcsname\else"
             r"\PackageError{triad}{unknown number '#1'}{run paper/gen_tables.py}\fi}"]
    lines += [rf"\expandafter\def\csname num@{k}\endcsname{{{v}}}" for k, v in sorted(nums.items())]
    lines.append(r"\makeatother")
    (OUT / "numbers.tex").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {len(nums)} numbers to paper/gen/numbers.tex")


if __name__ == "__main__":
    main()
