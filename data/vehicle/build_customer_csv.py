"""Enrich the raw customer sheet with dummy identity columns and clean the naming.

The raw ``data_synthetic.csv`` has demographics but no name / phone / email, so it cannot be
joined to anything. This adds deterministic dummy identity columns and rewrites every header
to ``snake_case`` so the same table can be reused as the join key between vehicle and medical
datasets (``customer_id``, ``full_name``, ``phone``, ``email``).

Output: ``data/vehicle/clean/data_synthetic_with_contacts.csv``

Deterministic: names come from Faker locales that match the row's state, seeded off a stable
hash of ``customer_id``, so re-running produces byte-identical output.
"""

from __future__ import annotations

import csv
import hashlib
import random
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "vehicle" / "raw" / "data_synthetic.csv"
OUT = ROOT / "data" / "vehicle" / "clean" / "data_synthetic_with_contacts.csv"

# Header mapping: raw (title-cased, spaced) -> clean snake_case. Dropped columns are noted.
COLUMN_MAP = {
    "Customer ID": "customer_id",
    "Age": "age",
    "Gender": "gender",
    "Marital Status": "marital_status",
    "Occupation": "occupation",
    "Income Level": "income_level",
    "Education Level": "education_level",
    "Geographic Information": "state",
    "Location": "location_pin",
    "Behavioral Data": "behavioral_data",
    "Purchase History": "purchase_history",
    "Policy Start Date": "policy_start_date",
    "Policy Renewal Date": "policy_renewal_date",
    "Claim History": "claim_history",
    "Interactions with Customer Service": "customer_service_interactions",
    "Insurance Products Owned": "insurance_products_owned",
    "Coverage Amount": "coverage_amount",
    "Premium Amount": "premium_amount",
    "Deductible": "deductible",
    "Policy Type": "policy_type",
    "Customer Preferences": "customer_preferences",
    "Preferred Communication Channel": "preferred_communication_channel",
    "Preferred Contact Time": "preferred_contact_time",
    "Preferred Language": "preferred_language",
    "Risk Profile": "risk_profile",
    "Previous Claims History": "previous_claims_history",
    "Credit Score": "credit_score",
    "Driving Record": "driving_record",
    "Life Events": "life_events",
    "Segmentation Group": "segmentation_group",
}

# New identity columns, inserted right after customer_id.
IDENTITY_COLUMNS = ["full_name", "first_name", "last_name", "phone", "email", "address_line", "is_synthetic"]

# Every state uses the Indian-English locale so names stay Latin-script. A Devanagari or
# Tamil name cannot be rendered by ReportLab's built-in Type-1 fonts, so those documents
# would emit blank glyphs and break OCR — and this corpus is an English-language claim test.
STATE_LOCALES: dict[str, str] = {}

LOCALITIES = [
    "Green Park", "Rose Villa", "Sunrise Residency", "Palm Grove", "Lake View Apartments",
    "MG Road Enclave", "Sector 21", "Model Town", "Gulmohar Colony", "Silver Oak Residency",
    "Krishna Enclave", "Shanti Nagar", "Tulsi Vihar", "Maple Heights", "Orchid Towers",
    "Vasanti Apartments", "Ganesh Colony", "Rajaji Nagar", "Lakeside Homes", "Park Avenue",
]


def stable_seed(customer_id: str) -> int:
    return int(hashlib.sha256(customer_id.encode("utf-8")).hexdigest()[:16], 16)


def _latin(name: str) -> str:
    """Fold a name to Latin-ASCII, dropping anything a PDF/OCR pipeline cannot represent."""
    folded = unicodedata.normalize("NFKD", name)
    folded = "".join(ch for ch in folded if not unicodedata.combining(ch))
    out = "".join(ch if ord(ch) < 128 else "" for ch in folded)
    out = re.sub(r"\s+", " ", out).strip()
    return out or "Anonymous"


def build(limit: int | None = None) -> tuple[int, Path]:
    from faker import Faker

    with open(RAW, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    if limit:
        rows = rows[:limit]

    out_cols = list(COLUMN_MAP.values())[:1] + IDENTITY_COLUMNS + list(COLUMN_MAP.values())[1:]
    out_cols.append("data_is_synthetic")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=out_cols, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            mapped = {COLUMN_MAP[k]: (v or "").strip() for k, v in row.items() if k in COLUMN_MAP}
            cid = mapped["customer_id"]
            rng = random.Random(stable_seed(cid))

            fake = Faker("en_IN")
            fake.seed_instance(stable_seed(cid))

            male = mapped["gender"].strip().lower() == "male"
            first = fake.first_name_male() if male else fake.first_name_female()
            last = fake.last_name()
            # Guard: never let a non-Latin glyph reach the PDF renderer or the email slug.
            first = _latin(first)
            last = _latin(last)
            # Keep the email local-part ASCII-safe regardless of the Faker output.
            slug = lambda s: "".join(ch for ch in s.lower() if ch.isalnum()) or "user"  # noqa: E731

            mapped["full_name"] = f"{first} {last}"
            mapped["first_name"] = first
            mapped["last_name"] = last
            mapped["phone"] = f"+91 {rng.randint(70, 99)}{rng.randint(100, 999)}{rng.randint(10000, 99999)}"
            mapped["email"] = f"{slug(first)}.{slug(last)}{int(cid) % 1000:03d}@example.in"
            mapped["address_line"] = f"{rng.randint(1, 240)}, {rng.choice(LOCALITIES)}"
            mapped["is_synthetic"] = "TRUE"
            mapped["data_is_synthetic"] = "TRUE"
            writer.writerow(mapped)

    return len(rows), OUT


def main() -> int:
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else None
    n, path = build(limit)
    print(f"[enrich] wrote {n} rows -> {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
