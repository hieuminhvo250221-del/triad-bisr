#!/usr/bin/env python3
"""Check the claim register docs/claims.yaml.

    python tools/check_claims.py            # structural check, table of claims
    python tools/check_claims.py --strict   # final gate: additionally no claim may be 'planned'

Errors: unknown level/status, missing fields, evidence paths that do not exist, bibliography keys
that are not in paper/refs.bib, and non-planned claims without evidence.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
STATUSES = ("lean", "proof", "measured", "partial", "planned")
FIELDS = ("id", "level", "statement", "nearest_prior", "evidence", "reproduce", "status", "caveats")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args()
    claims = yaml.safe_load((ROOT / "docs/claims.yaml").read_text(encoding="utf-8"))["claims"]
    bib = set(re.findall(r"^@\w+\{([^,]+),", (ROOT / "paper/refs.bib").read_text(encoding="utf-8"), re.M))
    errors: list[str] = []
    seen: set[str] = set()
    for c in claims:
        cid = c.get("id", "?")
        missing = [f for f in FIELDS if f not in c]
        if missing:
            errors.append(f"{cid}: missing fields {missing}")
            continue
        if cid in seen:
            errors.append(f"{cid}: duplicate id")
        seen.add(cid)
        if c["level"] not in (1, 2, 3):
            errors.append(f"{cid}: level must be 1, 2 or 3")
        if c["status"] not in STATUSES:
            errors.append(f"{cid}: unknown status {c['status']!r}")
        if not c["nearest_prior"]:
            errors.append(f"{cid}: no nearest prior work named")
        errors += [f"{cid}: bibliography key {k!r} not in paper/refs.bib" for k in c["nearest_prior"] if k not in bib]
        errors += [f"{cid}: evidence {p!r} does not exist" for p in c["evidence"] if not (ROOT / p).exists()]
        if c["status"] != "planned" and not c["evidence"]:
            errors.append(f"{cid}: status {c['status']} needs evidence")
        if c["status"] in ("partial", "planned") and not c["caveats"]:
            errors.append(f"{cid}: status {c['status']} needs a caveat naming the gap")
        if c["level"] == 1 and c["status"] not in ("lean", "proof"):
            errors.append(f"{cid}: a level-1 claim must be backed by a proof")
        if args.strict and c["status"] == "planned":
            errors.append(f"{cid}: still planned")
    for c in claims:
        print(f"{c.get('id', '?'):18} L{c.get('level', '?')}  {c.get('status', '?'):9} {len(c.get('evidence', []))} evidence file(s)")
    counts = {s: sum(c.get("status") == s for c in claims) for s in STATUSES}
    print("status:", ", ".join(f"{k} {v}" for k, v in counts.items()))
    for e in errors:
        print("ERROR", e, file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
