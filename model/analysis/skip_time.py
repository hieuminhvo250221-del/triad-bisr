"""BIST time of the RTL variants against the cycle model (model/triad/bisttime.py).

    python model/analysis/skip_time.py <out.csv> <label>=<bist_time tree> ...

Each tree is the output of one `tb/bist_time.sh` run (BIST_DIR), with the directories
<tree>/<rtl>/<config>/{meta.json,vec.txt,trace.txt}; the first tree is the reference.  A label ends
in "+skip" when that RTL was built with SKIP_CLEAN = 1.  Checked for every fault map of every
configuration that all trees share:

  * all trees ran the same vectors;
  * the time of each tree lies in [model, model + TAIL_MAX];
  * the time a tree saves against the reference is exactly the saving of the model (0 for a tree
    without "+skip"), so trees that differ only in clock gating take the same number of cycles.

Writes one row per (configuration, tree) and exits non-zero on any violation.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from triad.bisttime import TAIL_MAX, bist_cycles  # noqa: E402
from triad.hwmodel import HwConfig  # noqa: E402


def load(tree: Path) -> dict[str, dict]:
    out = {}
    for meta_file in sorted(tree.glob("*/*/meta.json")):
        d = meta_file.parent
        meta = json.loads(meta_file.read_text())
        vec = [ln.split() for ln in (d / "vec.txt").read_text().splitlines() if ln.strip()]
        trace = [tuple(int(x) for x in ln.split()) for ln in (d / "trace.txt").read_text().splitlines() if ln.strip()]
        if len(vec) != len(trace):
            sys.exit(f"skip_time: {d}: {len(vec)} vectors, {len(trace)} trace lines")
        out[meta["config"]] = dict(meta=meta, vec=vec, trace=trace)
    return out


def faulty_parts(fields: list[str], cfg: HwConfig) -> tuple[frozenset[int], bool]:
    """Partitions with a stuck-at bit and the verdict of the golden model, from one vector line."""
    nf = int(fields[2])
    parts = set()
    for i in range(nf):
        a, s0, s1 = (int(x) for x in fields[3 + 3 * i: 6 + 3 * i])
        if s0 | s1:
            parts.add(a // cfg.win)
    return frozenset(parts), bool(int(fields[3 + 3 * nf]))


def main() -> None:
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    out = Path(sys.argv[1])
    trees = []
    for arg in sys.argv[2:]:
        label, _, path = arg.partition("=")
        trees.append((label, load(Path(path))))
    ref_label, ref = trees[0]
    shared = [c for c in ref if all(c in t for _, t in trees)]
    if not shared:
        sys.exit("skip_time: the trees share no configuration")
    rows, bad = [], 0
    for config in shared:
        meta = ref[config]["meta"]
        cb = meta["dw"] + (6 if meta["dw"] == 24 else 7)
        cfg = HwConfig(words=1 << meta["aw"], code_bits=cb, pbits=meta["pbits"], rows=meta["R"])
        maps = [faulty_parts(f, cfg) for f in ref[config]["vec"]]
        for label, tree in trees:
            run = tree[config]
            skip = label.endswith("+skip")
            if run["vec"] != ref[config]["vec"]:
                sys.exit(f"skip_time: {config}: {label} and {ref_label} ran different vectors")
            st = dict(config=config, rtl=label, maps=len(maps), outside_model=0, saving_mismatch=0,
                      clean_cycles=run["trace"][0][2], faulty_maps=0, faulty_mean=0.0, faulty_min=0, faulty_max=0,
                      saved_mean_pct=0.0, saved_max_pct=0.0, tail_max=0)
            times, saved = [], []
            for (parts, rep), (nf, rep_sim, cyc), (_, _, cyc_ref) in zip(maps, run["trace"], ref[config]["trace"]):
                if rep != bool(rep_sim) or (nf == 0) != (not parts):
                    sys.exit(f"skip_time: {config}: vector and trace disagree on a map")
                model = bist_cycles(cfg, meta["nbg"], parts, rep, skip_clean=skip)
                tail = cyc - model
                if not 0 <= tail <= TAIL_MAX:
                    st["outside_model"] += 1
                st["tail_max"] = max(st["tail_max"], tail)
                want = bist_cycles(cfg, meta["nbg"], parts, rep) - model
                if cyc_ref - cyc != want:
                    st["saving_mismatch"] += 1
                if parts:
                    times.append(cyc)
                    saved.append(100.0 * (cyc_ref - cyc) / cyc_ref)
            if times:
                st.update(faulty_maps=len(times), faulty_mean=round(sum(times) / len(times), 1),
                          faulty_min=min(times), faulty_max=max(times),
                          saved_mean_pct=round(sum(saved) / len(saved), 2), saved_max_pct=round(max(saved), 2))
            bad += st["outside_model"] + st["saving_mismatch"]
            rows.append(st)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)
    if bad:
        sys.exit(f"skip_time: {bad} maps violate the cycle model")


if __name__ == "__main__":
    main()
