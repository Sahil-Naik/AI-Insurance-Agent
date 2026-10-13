"""Print the shape of the generated CSVs — a quick sanity read of the corpus."""

import csv
from pathlib import Path

CLEAN = Path(__file__).resolve().parents[1] / "clean"

cust = list(csv.DictReader(open(CLEAN / "motor_customers.csv", encoding="utf-8")))
claims = list(csv.DictReader(open(CLEAN / "motor_claims.csv", encoding="utf-8")))

GROUPS = {
    "identity": ("customer_id", "full_name", "first_name", "last_name", "gender", "age",
                 "date_of_birth", "phone", "email", "address", "city", "state", "pincode"),
    "policy": ("plan_tier", "policy_number", "policy_start", "policy_end", "policy_status",
               "premium_inr", "deductible_inr", "tp_limit_inr", "od_limit_inr", "ncb_percent",
               "add_ons"),
    "vehicle": ("vehicle_make", "vehicle_model", "vehicle_year", "vehicle_fuel",
                "vehicle_colour", "registration_number", "engine_number", "chassis_number",
                "idv_inr", "sum_insured_inr"),
    "demographics": ("occupation", "income_level", "education_level", "marital_status",
                     "credit_score", "driving_record", "previous_claims"),
}

print(f"motor_customers.csv — {len(cust)} rows x {len(cust[0])} columns")
for label, keys in GROUPS.items():
    present = [k for k in keys if k in cust[0]]
    print(f"  {label:13s}: {', '.join(present)}")

print()
print("motor_claims.csv — %d rows x %d columns" % (len(claims), len(claims[0])))
print("  key columns:", ", ".join(
    k for k in ("claim_id", "customer_id", "policy_number", "plan_tier", "scenario_code",
                "incident_date", "coverage_verdict", "claim_status", "claimed_amount_inr",
                "settled_amount_inr", "documents_on_file", "missing_documents",
                "has_tampered_document", "has_duplicate_document")
    if k in claims[0]))

print()
print("sample customers:")
for r in cust[:4]:
    print(f"  {r['customer_id']:>6}  {r['full_name']:20s} {r['plan_tier']:9s} "
          f"{r['vehicle_make']} {r['vehicle_model']:17s} {r['registration_number']:16s} {r['policy_number']}")

print()
print("sample claims (one per tier, showing the cover decision):")
seen = set()
for r in claims:
    key = (r["plan_tier"], r["coverage_verdict"])
    if key in seen:
        continue
    seen.add(key)
    print(f"  {r['claim_id']}  {r['plan_tier']:9s} {r['scenario_code']:18s} "
          f"{r['coverage_verdict']:12s} claimed={r['claimed_amount_inr']:>9s} "
          f"settled={r['settled_amount_inr']:>9s}")
    print(f"       {r['notes'] or '(no anomalies)'}")
