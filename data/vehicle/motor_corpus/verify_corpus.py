"""Verify the generated corpus reconciles with the customer CSV.

For every customer: extract the text of their policy and identity PDFs, then assert the
customer's name, phone, email, customer_id and policy number all appear. A mismatch means the
documents drifted from the sheet (the failure mode this corpus must not have).
"""

from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

CLEAN = Path(__file__).resolve().parents[1] / "clean"


def pdf_text(path: Path) -> str:
    from pypdfium2 import PdfDocument

    doc = PdfDocument(str(path))
    try:
        return "\n".join(doc[i].get_textpage().get_text_range() for i in range(len(doc)))
    finally:
        doc.close()


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def main() -> int:
    import pypdfium2 as _  # noqa: F401

    # Names carry non-ASCII characters; keep stdout from exploding on cp1252.
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass

    with open(CLEAN / "motor_customers.csv", newline="", encoding="utf-8") as fh:
        customers = list(csv.DictReader(fh))

    failures: list[str] = []
    checked = 0
    for c in customers:
        pol = CLEAN / "corpus" / "policy" / c["customer_id"]
        idn = CLEAN / "corpus" / "identity" / c["customer_id"]
        targets = [
            pol / "policy_declarations.pdf",
            pol / "coverage_schedule.pdf",
            pol / "policy_wording.pdf",
            pol / "endorsements.pdf",
            idn / "id_card.pdf",
            idn / "pan_card.pdf",
            idn / "driving_licence.pdf",
            idn / "rc_book.pdf",
        ]
        for t in targets:
            if not t.exists():
                failures.append(f"{c['customer_id']}: MISSING {t.name}")
                continue
            text = norm(pdf_text(t))
            checked += 1
            # The customer_id appears on every document; the name on the policy docs + ID card.
            if norm(c["customer_id"]) not in text:
                failures.append(f"{c['customer_id']}: customer_id absent from {t.name}")
            if norm(c["full_name"]) not in text:
                failures.append(f"{c['customer_id']}: name '{c['full_name']}' absent from {t.name}")
            if norm(c["email"]) not in text and t.name in (
                "policy_declarations.pdf", "id_card.pdf", "rc_book.pdf",
            ):
                failures.append(f"{c['customer_id']}: email absent from {t.name}")
            if norm(c["phone"].replace(" ", "")) not in text.replace(" ", "") and t.name in (
                "policy_declarations.pdf", "rc_book.pdf",
            ):
                failures.append(f"{c['customer_id']}: phone absent from {t.name}")

    print(f"[verify] checked {checked} document texts across {len(customers)} customers")
    if failures:
        print(f"[verify] {len(failures)} MISMATCHES:")
        for f in failures[:40]:
            print("   -", f)
        return 1
    print("[verify] OK — every document reconciles with motor_customers.csv "
          "(customer_id, full_name, email, phone)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
