"""Print the tier x scenario coverage matrix so the 'not covered' cases are easy to audit."""

import collections
import csv
from pathlib import Path

CLEAN = Path(__file__).resolve().parents[1] / "clean"

rows = list(csv.DictReader(open(CLEAN / "motor_claims.csv", encoding="utf-8")))
tiers = ["Basic", "Extended", "Premium"]
ct = collections.Counter((r["plan_tier"], r["scenario_code"], r["coverage_verdict"]) for r in rows)

print(f"{'scenario':20s}" + "".join(f"{t:>14s}" for t in tiers))
print("-" * (20 + 14 * len(tiers)))
for sc in sorted({r["scenario_code"] for r in rows}):
    line = f"{sc:20s}"
    for t in tiers:
        vs = [v for (tt, s, v) in ct if tt == t and s == sc]
        line += f"{(vs[0] if vs else '-'):>14s}"
    print(line)

print()
print("statuses:", dict(collections.Counter(r["claim_status"] for r in rows)))
print("tampered claims:", sum(1 for r in rows if r["has_tampered_document"] == "True"))
print("duplicate claims:", sum(1 for r in rows if r["has_duplicate_document"] == "True"))
print("claims with a missing doc:", sum(1 for r in rows if r["missing_documents"]))
