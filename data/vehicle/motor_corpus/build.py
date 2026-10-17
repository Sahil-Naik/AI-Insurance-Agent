"""Build the synthetic motor-claim corpus.

    python data/vehicle/build_motor_corpus.py [--customers 60] [--clean]

Writes into ``data/vehicle/clean/``::

    data_synthetic_with_contacts.csv   the link table (customer_id / full_name / phone / email)
    motor_customers.csv                customers + policy + vehicle facts
    motor_claims.csv                   claims + coverage ground truth + document manifest
    corpus/
      policy/<customer_id>/            declarations, coverage schedule, wording, endorsements, contract.docx
      identity/<customer_id>/          id card, PAN, driving licence, RC, portrait.png
      claim/<claim_id>/                fnol, claim_form, fir, police_report, estimate, garage_invoice,
                                       survey_report, settlement/denial, damage photos (+ scans)
    documents.csv                      one row per generated file
    corpus_meta.json

Every rendered page carries the same name, phone, email and policy number as the customer row,
so an OCR'd document reconciles against ``motor_customers.csv`` by ``customer_id``.
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import sys
from dataclasses import asdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import entities  # noqa: E402
import render_claims as rc  # noqa: E402
import render_docx as rdx  # noqa: E402
import render_images as rimg  # noqa: E402
import render_pdf as rpdf  # noqa: E402

ROOT = HERE.parents[2]  # repo root (HERE = <repo>/data/vehicle/motor_corpus)
RAW = ROOT / "data" / "vehicle" / "raw" / "data_synthetic.csv"
CLEAN = ROOT / "data" / "vehicle" / "clean"
CORPUS = CLEAN / "corpus"

# Documents rendered per claim, keyed to the doc names used in ``documents_on_file``.
POLICY_DOCS = ["policy_declarations", "policy_schedule", "policy_wording", "endorsements"]
IDENTITY_DOCS = ["id_card", "pan_card", "driving_licence", "rc_book"]

# PDFs that also get a "scanned" JPEG so OCR has non-born-digital input.
SCAN_PDFS = {
    "policy_declarations": "policy_declarations_scanned",
    "id_card": "id_card_scanned",
    "fnol": "fnol_scanned",
    "garage_invoice": "garage_invoice_scanned",
    "police_report": "police_report_scanned",
}


class Manifest:
    def __init__(self) -> None:
        self.rows: list[dict] = []

    def add(self, path: Path, doc_type: str, customer_id: str, claim_id: str,
            format_: str, category: str, variant: str = "original",
            declared_amount: int | None = None, note: str = "") -> None:
        self.rows.append({
            "document_id": f"{customer_id}-{claim_id or 'POLICY'}-{doc_type}" + (f"-{variant}" if variant != "original" else ""),
            "customer_id": customer_id,
            "claim_id": claim_id,
            "customer_name": "",
            "doc_type": doc_type,
            "category": category,
            "format": format_,
            "variant": variant,
            "relative_path": str(path.relative_to(CLEAN)).replace("\\", "/"),
            "declared_amount_inr": "" if declared_amount is None else declared_amount,
            "is_duplicate": variant == "duplicate",
            "is_tampered": variant in ("tampered", "duplicate_tampered"),
            "note": note,
        })


def main() -> int:
    ap = argparse.ArgumentParser(description="Build the synthetic motor-claim document corpus.")
    ap.add_argument("--customers", type=int, default=60, help="how many CSV rows to turn into policies")
    ap.add_argument("--clean", action="store_true", help="delete the corpus/ tree first")
    args = ap.parse_args()

    if args.clean and CORPUS.exists():
        shutil.rmtree(CORPUS)

    # 1. Ensure the link table exists (regenerate from raw when absent).
    customers_csv = CLEAN / "data_synthetic_with_contacts.csv"
    if not customers_csv.exists():
        sys.path.insert(0, str(HERE.parent))
        import build_customer_csv
        n, _ = build_customer_csv.build()
        print(f"[links]  built {customers_csv.name} ({n} rows)")

    corpus = entities.build_corpus(customers_csv, args.customers)
    CLEAN.mkdir(parents=True, exist_ok=True)
    cust_path, claim_path, meta_path = entities.write_csvs(corpus, CLEAN)
    print(f"[model]  {len(corpus.customers)} customers, {len(corpus.claims)} claims")

    name_by_id = {c.customer_id: c.full_name for c in corpus.customers}
    man = Manifest()

    # 2. Policy + identity documents per customer.
    for cust in corpus.customers:
        pol_dir = CORPUS / "policy" / cust.customer_id
        id_dir = CORPUS / "identity" / cust.customer_id

        man.add(rpdf.render_policy_declarations(cust, pol_dir / "policy_declarations.pdf"),
                "policy_declarations", cust.customer_id, "", "pdf", "policy")
        man.add(rimg.degrade_to_scan(pol_dir / "policy_declarations.pdf",
                                     pol_dir / "policy_declarations_scanned.jpg",
                                     seed=f"{cust.customer_id}:policy_declarations"),
                "policy_declarations_scanned", cust.customer_id, "", "jpg", "policy", variant="scan",
                note="scan of the born-digital declarations page")
        man.add(rpdf.render_policy_schedule(cust, pol_dir / "coverage_schedule.pdf"),
                "coverage_schedule", cust.customer_id, "", "pdf", "policy")
        man.add(rpdf.render_policy_wording(cust, pol_dir / "policy_wording.pdf"),
                "policy_wording", cust.customer_id, "", "pdf", "policy")
        man.add(rpdf.render_endorsements(cust, pol_dir / "endorsements.pdf"),
                "endorsements", cust.customer_id, "", "pdf", "policy")
        man.add(rdx.render_policy_contract(cust, pol_dir / "policy_contract.docx"),
                "policy_contract", cust.customer_id, "", "docx", "policy")

        portrait = rimg.render_portrait(cust.customer_id, id_dir / "portrait.png")
        man.add(portrait, "portrait", cust.customer_id, "", "png", "identity",
                note="synthetic ID portrait")
        idc = rpdf.render_id_card(cust, id_dir / "id_card.pdf", portrait)
        man.add(idc, "id_card", cust.customer_id, "", "pdf", "identity")
        man.add(rimg.degrade_to_scan(idc, id_dir / "id_card_scanned.jpg",
                                     seed=f"{cust.customer_id}:id_card"),
                "id_card_scanned", cust.customer_id, "", "jpg", "identity", variant="scan",
                note="scan of the born-digital ID card")
        man.add(rpdf.render_pan_card(cust, id_dir / "pan_card.pdf"),
                "pan_card", cust.customer_id, "", "pdf", "identity")
        man.add(rpdf.render_driving_licence(cust, id_dir / "driving_licence.pdf"),
                "driving_licence", cust.customer_id, "", "pdf", "identity")
        man.add(rpdf.render_rc_book(cust, id_dir / "rc_book.pdf"),
                "rc_book", cust.customer_id, "", "pdf", "identity")

    # 3. Claim documents per claim.
    cust_by_id = {c.customer_id: c for c in corpus.customers}
    for claim in corpus.claims:
        cust = cust_by_id[claim.customer_id]
        cdir = CORPUS / "claim" / claim.claim_id
        wanted = set(claim.documents_on_file.split(";"))

        def emit(doc_type: str, renderer, fmt: str = "pdf", **kw) -> Path:
            p = renderer(cdir / f"{doc_type}.{fmt}")
            man.add(p, doc_type, claim.customer_id, claim.claim_id, fmt, "claim",
                    declared_amount=claim.claimed_amount_inr if doc_type in
                    ("garage_invoice", "estimate", "settlement_letter") else None)
            # Scanned variant for the docs a real claim arrives as.
            if doc_type in SCAN_PDFS and fmt == "pdf":
                sp = rimg.degrade_to_scan(p, cdir / f"{SCAN_PDFS[doc_type]}.jpg",
                                          seed=f"{claim.claim_id}:{doc_type}")
                man.add(sp, SCAN_PDFS[doc_type], claim.customer_id, claim.claim_id, "jpg", "claim",
                        variant="scan",
                        declared_amount=claim.claimed_amount_inr if doc_type == "garage_invoice" else None,
                        note="scan of the born-digital original")
            return p

        if "fnol" in wanted:
            emit("fnol", lambda p: rc.render_fnol(claim, cust, p))
        if "claim_form" in wanted:
            emit("claim_form", lambda p: rc.render_claim_form(claim, cust, p))
        if "police_report" in wanted:
            emit("police_report", lambda p: rc.render_police_report(claim, cust, p))
        if "estimate" in wanted:
            emit("estimate", lambda p: rc.render_estimate(claim, cust, p))
        if "survey_report" in wanted:
            emit("survey_report", lambda p: rc.render_survey_report(claim, cust, p))
        if "garage_invoice" in wanted:
            inv = emit("garage_invoice", lambda p: rc.render_garage_invoice(claim, cust, p))

            # Anomaly variants: same invoice number, different amount / resubmitted file.
            if claim.has_tampered_document:
                bumped = int(claim.claimed_amount_inr * 1.55)
                man.add(rc.render_garage_invoice(claim, cust, cdir / "garage_invoice_resubmitted.pdf", amount=bumped),
                        "garage_invoice", claim.customer_id, claim.claim_id, "pdf", "claim",
                        variant="tampered", declared_amount=bumped,
                        note=f"amount altered {claim.claimed_amount_inr} -> {bumped}; invoice no unchanged")
                man.add(rimg.degrade_to_scan(cdir / "garage_invoice_resubmitted.pdf",
                                             cdir / "garage_invoice_resubmitted_scanned.jpg",
                                             seed=f"{claim.claim_id}:tampered"),
                        "garage_invoice", claim.customer_id, claim.claim_id, "jpg", "claim",
                        variant="tampered", declared_amount=bumped,
                        note="scanned copy of the altered invoice")
            if claim.has_duplicate_document:
                man.add(shutil.copyfile(inv, cdir / "garage_invoice_copy2.pdf"),
                        "garage_invoice", claim.customer_id, claim.claim_id, "pdf", "claim",
                        variant="duplicate", declared_amount=claim.claimed_amount_inr,
                        note="byte-identical resubmission of the same invoice")

        if "damage_photos" in wanted:
            for i in (1, 2, 3):
                man.add(rimg.render_damage_photo(claim, cust, cdir / f"damage_photo_{i}.jpg", i, 3),
                        f"damage_photo_{i}", claim.customer_id, claim.claim_id, "jpg", "evidence",
                        note="synthetic damage photograph")
            man.add(rimg.render_odometer_photo(claim, cust, cdir / "odometer_photo.jpg"),
                    "odometer_photo", claim.customer_id, claim.claim_id, "jpg", "evidence")

        if "settlement_letter" in wanted:
            emit("settlement_letter", lambda p: rc.render_settlement_letter(claim, cust, p))
        if "denial_letter" in wanted:
            emit("denial_letter", lambda p: rc.render_denial_letter(claim, cust, p))

    # 4. Consolidated register (a whole-corpus document, useful for retrieval tests).
    man.add(rdx.render_claim_register(corpus, CORPUS / "motor_claim_register.docx"),
            "claim_register", "ALL", "", "docx", "register")

    # 5. Manifest, with the customer name resolved so it is greppable.
    for row in man.rows:
        row["customer_name"] = name_by_id.get(row["customer_id"], "")
    docs_csv = CLEAN / "documents.csv"
    cols = ["document_id", "customer_id", "customer_name", "claim_id", "doc_type", "category",
            "format", "variant", "relative_path", "declared_amount_inr", "is_duplicate",
            "is_tampered", "note"]
    with open(docs_csv, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(man.rows)

    meta = dict(corpus.meta)
    meta["documents"] = len(man.rows)
    meta["coverage_breakdown"] = {
        v: sum(1 for c in corpus.claims if c.coverage_verdict == v)
        for v in ("COVERED", "PARTIAL", "NOT_COVERED")
    }
    meta["tier_breakdown"] = {
        t: sum(1 for c in corpus.customers if c.plan_tier == t) for t in entities.TIERS
    }
    meta_path.write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print(f"[docs]   {len(man.rows)} documents")
    print(f"[tiers]  {meta['tier_breakdown']}")
    print(f"[cover]  {meta['coverage_breakdown']}")
    print(f"[out]    {CLEAN}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
