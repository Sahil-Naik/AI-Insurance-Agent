"""Born-digital DOCX rendering for the motor corpus (python-docx).

Reproducible like the upstream generator: core-property timestamps are pinned and the zip is
re-packed with normalised members, so the same input yields byte-identical output.
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor

from entities import TIER_SPEC
from render_pdf import d, inr

MARKER = "SYNTHETIC TEST DATA — NOT A REAL INSURANCE RECORD"
COMPANY = "Satyam Motor Insurance Co. Ltd. (Fictional)"
FIXED_DT = None


def _fixed_dt():
    global FIXED_DT
    if FIXED_DT is None:
        import datetime as dt
        FIXED_DT = dt.datetime(2024, 7, 1, 0, 0, 0)
    return FIXED_DT


def _normalise_zip(raw: bytes) -> bytes:
    """Re-pack a .docx with sorted members and a fixed timestamp."""
    src = zipfile.ZipFile(io.BytesIO(raw))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for name in sorted(src.namelist()):
            info = zipfile.ZipInfo(name, date_time=(2024, 7, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            dst.writestr(info, src.read(name))
    src.close()
    return out.getvalue()


def _new_doc(title: str) -> Document:
    doc = Document()
    banner = doc.add_paragraph()
    banner.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = banner.add_run(MARKER)
    run.bold = True
    run.font.size = Pt(7)
    run.font.color.rgb = RGBColor(0xA3, 0x27, 0x1F)

    doc.add_heading(COMPANY, level=0)
    doc.add_heading(title, level=1)
    return doc


def _finish(doc: Document, out: Path, title: str) -> Path:
    cp = doc.core_properties
    cp.author = COMPANY
    cp.created = _fixed_dt()
    cp.modified = _fixed_dt()
    cp.title = title
    cp.subject = MARKER

    out.parent.mkdir(parents=True, exist_ok=True)
    bio = io.BytesIO()
    doc.save(bio)
    out.write_bytes(_normalise_zip(bio.getvalue()))
    return out


def render_policy_contract(cust, out: Path) -> Path:
    """The full motor policy wording as an editable Word document."""
    spec = TIER_SPEC[cust.plan_tier]
    doc = _new_doc(f"Motor Policy — Contract (Plan {cust.plan_tier})")

    doc.add_paragraph(
        f"This policy is a contract between {cust.full_name} (the \"named insured\", Customer ID "
        f"{cust.customer_id}) and {COMPANY} (\"we\", \"us\"). In return for payment of the premium of "
        f"{inr(cust.premium_inr)} and subject to all the terms of this policy, we agree to provide the "
        f"insurance described herein for the motor vehicle bearing registration "
        f"{cust.registration_number}, for the period {d(cust.policy_start)} to {d(cust.policy_end)}."
    )

    doc.add_heading("1. Insuring Agreement", level=2)
    doc.add_paragraph(
        f"We will pay damages for third-party bodily injury and property damage for which any insured "
        f"becomes legally responsible because of a motor vehicle accident, subject to the limit of "
        f"{inr(spec['tp_limit_inr'])} shown on the Declarations."
    )
    if spec["own_damage"]:
        doc.add_paragraph(
            f"We will also pay for loss of or damage to the insured vehicle caused by an accident, "
            f"theft, fire or a natural calamity, subject to a limit of {inr(cust.od_limit_inr)} and "
            f"less the deductible of {inr(cust.deductible_inr)} per claim."
        )
    else:
        doc.add_paragraph(
            "No first-party damage cover is provided under this plan. Loss of or damage to the "
            "insured vehicle itself is not covered; this plan grants third-party liability cover only."
        )

    doc.add_heading("2. Definitions", level=2)
    doc.add_paragraph(
        "\"Insured\" means the named insured stated above and, where applicable, a resident spouse, "
        "resident children, or a person in the employment of the named insured."
    )
    doc.add_paragraph(
        "\"Covered cause of loss\" means an accident, theft, fire or natural calamity that is insured "
        "under the plan selected and is not otherwise excluded by this policy."
    )
    doc.add_paragraph(
        "\"Deductible\" means the amount the named insured must bear on each own-damage claim."
    )

    doc.add_heading("3. Premium and payment", level=2)
    doc.add_paragraph(
        f"The premium of {inr(cust.premium_inr)} is payable for the policy period stated above. "
        f"Payment of premium is a condition of this insurance; non-payment may result in "
        f"cancellation in accordance with the policy terms."
    )

    doc.add_heading("4. Duties after a loss", level=2)
    doc.add_paragraph(
        "The insured must give prompt notice of any loss, protect the vehicle from further damage, "
        "cooperate with the insurer's surveyor and adjuster, and submit a signed proof of loss."
    )
    doc.add_paragraph(
        "The claim must be reported within thirty days of the incident and the vehicle must be "
        "presented for inspection on request."
    )

    doc.add_heading("5. Exclusions", level=2)
    for line in [
        "Wear, tear, depreciation, and mechanical or electrical breakdown of the insured vehicle.",
        "Loss arising while the vehicle is driven without a valid and effective driving licence.",
        "Loss arising under the influence of alcohol or drugs, or while driving carelessly or wilfully.",
        "Loss caused by war, nuclear risk, flood, or intentional damage by an insured.",
        "Loss arising from use of the vehicle for racing, speed contests, or hire-and-drive without "
        "the applicable endorsement.",
    ]:
        doc.add_paragraph(line, style="List Bullet")
    if not spec["engine_protect"]:
        doc.add_paragraph(
            "Water ingress into the engine, unless Engine Protect is recorded as an add-on on the "
            "Declarations."
        )

    doc.add_heading("6. Add-on endorsements", level=2)
    if cust.add_ons != "None":
        for a in cust.add_ons.split("; "):
            doc.add_paragraph(f"{a}.", style="List Bullet")
    else:
        doc.add_paragraph("None. No add-on endorsements are attached to this policy.")

    doc.add_heading("7. No-claim bonus", level=2)
    doc.add_paragraph(
        f"The named insured holds a no-claim bonus of {cust.ncb_percent}% on this vehicle at the "
        f"inception of this policy, based on the claim history recorded on the Declarations."
    )

    doc.add_paragraph()
    closing = doc.add_paragraph(
        "In witness whereof, the Company has caused this policy to be executed. This document is "
        "synthetic and generated for document-AI testing; no real person, vehicle, policy or claim "
        "is described."
    )
    closing.runs[0].italic = True

    return _finish(doc, out, f"Motor Policy Contract — {cust.policy_number}")


def render_claim_register(corpus, out: Path) -> Path:
    """A single consolidated claim register workbook-style doc for smoke testing."""
    doc = _new_doc("Motor Claim Register")
    doc.add_paragraph(
        f"Consolidated register of {len(corpus.claims)} synthetic motor claims across "
        f"{len(corpus.customers)} policyholders. Generated for document-AI testing."
    )
    table = doc.add_table(rows=1, cols=7)
    table.style = "Table Grid"
    for i, h in enumerate(["Claim ID", "Customer ID", "Insured", "Plan", "Verdict", "Claimed", "Status"]):
        table.rows[0].cells[i].text = h
    for claim, cust in zip(corpus.claims, corpus.customers):
        row = table.add_row().cells
        row[0].text = claim.claim_id
        row[1].text = cust.customer_id
        row[2].text = cust.full_name
        row[3].text = claim.plan_tier
        row[4].text = claim.coverage_verdict
        row[5].text = inr(claim.claimed_amount_inr)
        row[6].text = claim.claim_status
    return _finish(doc, out, "Motor Claim Register")
