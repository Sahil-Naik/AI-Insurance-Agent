"""Claim-side PDF documents: FNOL, claim form, FIR, police report, estimate, garage invoice,
surveyor report, settlement letter, denial letter.

Rendered by :mod:`render_pdf`; kept separate only for file-size reasons. All amounts and dates
mirror the claim record in ``motor_claims.csv`` so cross-document checks have a real target.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, Spacer, Table, TableStyle

from render_pdf import (
    ACCENT,
    BAND,
    INK,
    MUTED,
    RULE,
    S_BODY,
    S_H2,
    S_FOOT,
    COMPANY,
    _foot,
    _grid,
    _head,
    _kv,
    d,
    inr,
    write_pdf,
)

ESTIMATE_ITEMS = {
    "REAR_END_OD": ["Front bumper assembly", "Bonnet panel", "Headlamps (LH/RH)", "Boot lamp",
                    "Paint & materials", "Labour (24 hours)"],
    "OWN_DAMAGE_SKID": ["Alloy wheel (LH)", "Tyre (LH front)", "Lower arm assembly",
                        "Suspension bushings", "Paint & materials", "Labour (18 hours)"],
    "HAIL_DENT": ["Roof panel (PDR)", "Bonnet PDR", "Hail dent reconditioning", "Paint & materials"],
    "THEFT_VEHICLE": ["Total loss — vehicle", "RTO re-registration and NOC", "Towing charges"],
    "WATER_INGRESS": ["Engine replacement", "Radiator assembly", "Cooling system", "Water pump",
                      "Engine oil & filters", "Labour (32 hours)"],
    "TP_BODILY_INJURY": ["Medical expenses (third party)", "Loss of income", "Legal expenses"],
    "KEY_LOST_THEFT": ["Replacement keys (2)", "Key immobiliser re-programming", "Lock cylinder sync"],
    "PASSENGER_INJURY": ["Personal accident benefit", "Hospitalisation expenses", "Rehabilitation"],
}

DISCLAIMERS = [
    "This is a synthetic claim record generated for document-AI testing.",
    "No real accident, person, vehicle, garage or insurer is described.",
]


def _party_kv(claim, cust) -> Table:
    return _kv([
        ("Claim number", f"<b>{claim.claim_id}</b>"),
        ("Policy number", claim.policy_number),
        ("Plan tier", claim.plan_tier),
        ("Insured", f"<b>{cust.full_name}</b>"),
        ("Customer ID", cust.customer_id),
        ("Phone", cust.phone),
        ("Email", cust.email),
        ("Registered vehicle", f"{cust.vehicle_colour} {cust.vehicle_make} {cust.vehicle_model} — {cust.registration_number}"),
    ])


def _incident_rows(claim, cust) -> list[tuple[str, str]]:
    return [
        ("Date of incident", d(claim.incident_date)),
        ("Date reported to insurer", d(claim.reported_date)),
        ("Place of incident", claim.location),
        ("Cause of loss", claim.cause_of_loss),
        ("Incident type", claim.scenario_label),
        ("Third party involved", "Yes" if claim.third_party_involved else "No"),
    ] + ([
        ("Third party (driver)", claim.third_party_name),
        ("Third party vehicle", f"{claim.third_party_vehicle} — {claim.third_party_registration}"),
    ] if claim.third_party_involved else [])


# --------------------------------------------------------------------------- #
def render_fnol(claim, cust, out: Path) -> Path:
    story = _head("First Notice of Loss (FNOL)",
                  f"Claim {claim.claim_id} · Policy {claim.policy_number}")
    story.append(_party_kv(claim, cust))
    story.append(Paragraph("Incident details", S_H2))
    story.append(_kv(_incident_rows(claim, cust)))
    story.append(Paragraph("Description of loss", S_H2))
    story.append(Paragraph(
        f"On {d(claim.incident_date)} the insured vehicle "
        f"({cust.vehicle_make} {cust.vehicle_model}, registration {cust.registration_number}) "
        f"suffered damage in an incident classified as {claim.cause_of_loss.lower()} at "
        f"{claim.location}. "
        + (f"A third party, {claim.third_party_name}, driving {claim.third_party_vehicle}, "
           f"was involved. " if claim.third_party_involved else "No third party was involved. ")
        + f"An estimate of {inr(claim.estimated_repair_inr)} has been obtained and a claim of "
          f"{inr(claim.claimed_amount_inr)} has been raised against the policy.", S_BODY))
    story.append(Paragraph("Initial claim assessment", S_H2))
    story.append(_grid(["Field", "Value"], [
        ["Coverage verdict (ground truth)", claim.coverage_verdict],
        ["Claim status", claim.claim_status],
        ["Deductible applicable", inr(claim.deductible_inr)],
        ["Claimed amount", inr(claim.claimed_amount_inr)],
    ], widths=[56 * mm, None]))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "Intimation is given to the insurer within the prescribed period. The insured undertakes to "
        "cooperate with the surveyor and to submit the supporting documents listed below.", S_BODY))
    story.append(Paragraph("Documents supplied with this intimation", S_H2))
    story.append(Paragraph(claim.documents_on_file.replace(";", ", ").replace("_", " "), S_BODY))
    story += _foot()
    return write_pdf(out, story, f"FNOL — {claim.claim_id}")


def render_claim_form(claim, cust, out: Path) -> Path:
    story = _head("Motor Claim Form",
                  f"Claim {claim.claim_id} · Policy {claim.policy_number} · Plan {claim.plan_tier}")
    story.append(_party_kv(claim, cust))
    story.append(Paragraph("Section A — Incident", S_H2))
    story.append(_kv(_incident_rows(claim, cust)))
    story.append(Paragraph("Section B — Financials", S_H2))
    story.append(_kv([
        ("Estimated repair cost", inr(claim.estimated_repair_inr)),
        ("Amount claimed", f"<b>{inr(claim.claimed_amount_inr)}</b>"),
        ("Deductible", inr(claim.deductible_inr)),
        ("Amount settled (if any)", inr(claim.settled_amount_inr)),
    ]))
    story.append(Paragraph("Section C — Insured's declaration", S_H2))
    story.append(Paragraph(
        "I declare that the information given in this form is true and complete to the best of my "
        "knowledge, that the incident has not been reported to any other insurer for the same loss, "
        "and that I have not withheld any material fact. I understand that a false declaration may "
        "render this claim liable for rejection and may constitute an act of fraud.", S_BODY))
    story.append(Spacer(1, 12))
    sig = Table([["Signature of insured", "Date", "Place"]],
                colWidths=[78 * mm, 38 * mm, 38 * mm])
    sig.setStyle(TableStyle([("FONT", (0, 0), (-1, -1), "Helvetica", 7.5),
                             ("TEXTCOLOR", (0, 0), (-1, -0), MUTED),
                             ("TOPPADDING", (0, 0), (-1, -1), 16),
                             ("LINEABOVE", (0, 0), (-1, 0), 0.5, INK)]))
    story += [sig, Spacer(1, 8)]
    story += _foot()
    return write_pdf(out, story, f"Claim Form — {claim.claim_id}")


def render_fir(claim, cust, out: Path) -> Path:
    story = _head("First Information Report (FIR)",
                  f"FIR {claim.police_fir_number} · {claim.police_station}")
    story.append(_kv([
        ("FIR number", f"<b>{claim.police_fir_number}</b>"),
        ("Police station", claim.police_station),
        ("Date of information", d(claim.reported_date)),
        ("Date of incident", d(claim.incident_date)),
        ("Complainant", f"{cust.full_name} — {cust.phone}"),
        ("Complainant address", f"{cust.address}, {cust.state}"),
        ("Vehicle involved", f"{cust.vehicle_make} {cust.vehicle_model} — {cust.registration_number}"),
        ("Engine / chassis", f"{cust.engine_number} / {cust.chassis_number}"),
        ("Driver's licence", "Driving licence on file (synthetic record)"),
        ("Place of occurrence", claim.location),
    ]))
    if claim.third_party_involved:
        story.append(Paragraph("Second vehicle / accused", S_H2))
        story.append(_kv([
            ("Name of accused", claim.third_party_name),
            ("Vehicle", f"{claim.third_party_vehicle} — {claim.third_party_registration}"),
        ]))
    story.append(Paragraph("Brief facts", S_H2))
    story.append(Paragraph(
        f"On {d(claim.incident_date)} at about {rng_hour(claim)}, a motor vehicle "
        f"({cust.vehicle_make} {cust.vehicle_model}, registration {cust.registration_number}) met with "
        f"an accident at {claim.location}. The incident is recorded as {claim.cause_of_loss.lower()}. "
        + (f"The complaint was registered against {claim.third_party_name} driving "
           f"{claim.third_party_vehicle}. " if claim.third_party_involved
           else "No third party vehicle was involved. ")
        + "A copy of this report is submitted to the insurer in support of the claim.", S_BODY))
    story.append(Paragraph("Registered by", S_H2))
    story.append(_kv([("Signature of registering officer", "(synthetic)"), ("Rank", "Sub-Inspector (Fictional)")]))
    story += _foot()
    return write_pdf(out, story, f"FIR — {claim.police_fir_number}")


def rng_hour(claim) -> str:
    seed = sum(ord(ch) for ch in claim.claim_id)
    h = 6 + seed % 12
    m = seed % 60
    ampm = "AM" if h < 12 else "PM"
    h12 = h if h <= 12 else h - 12
    return f"{h12:02d}:{m:02d} {ampm}"


def render_police_report(claim, cust, out: Path) -> Path:
    story = _head("Road Traffic Incident Report",
                  f"Reference {claim.police_fir_number} · {claim.police_station}")
    story.append(_kv([
        ("Report reference", f"<b>{claim.police_fir_number}</b>"),
        ("Incident date", d(claim.incident_date)),
        ("Reporting date", d(claim.reported_date)),
        ("Place of incident", claim.location),
        ("Driver / owner", f"{cust.full_name} ({cust.gender}, age {cust.age})"),
        ("Registration", f"<b>{cust.registration_number}</b>"),
        ("Vehicle", f"{cust.vehicle_colour} {cust.vehicle_make} {cust.vehicle_model}"),
        ("Classification", claim.cause_of_loss),
        ("Policy / claim", f"{claim.policy_number} / {claim.claim_id}"),
        ("Insurer notified", "Yes"),
    ]))
    if claim.third_party_involved:
        story.append(Paragraph("Counterpart vehicle", S_H2))
        story.append(_kv([("Driver", claim.third_party_name),
                          ("Vehicle", f"{claim.third_party_vehicle} — {claim.third_party_registration}")]))
    story.append(Paragraph("Officer's observations", S_H2))
    story.append(Paragraph(
        f"Attending officers recorded the incident described above at {claim.location}. The damage "
        f"observed was consistent with {claim.cause_of_loss.lower()}. The details were entered in "
        f"the register under reference {claim.police_fir_number} and a copy was released to the "
        f"insured for transmission to the insurer.", S_BODY))
    story += _foot()
    return write_pdf(out, story, f"Police Report — {claim.police_fir_number}")


def _estimate_table(claim) -> Table:
    items = ESTIMATE_ITEMS.get(claim.scenario_code, ["Vehicle repair", "Parts and labour"])
    n = len(items)
    gross = claim.estimated_repair_inr
    # Split the gross across the line items; the last line absorbs rounding.
    weights = [1.0 + (i % 3) * 0.35 for i in range(n)]
    total_w = sum(weights)
    rows, acc = [], 0
    for i, name in enumerate(items):
        amt = int(round(gross * weights[i] / total_w, -1))
        if i < n - 1:
            acc += amt
        else:
            amt = gross - acc
        rows.append([name, inr(amt)])
    return _grid(["Item / description", "Amount"], rows + [["Gross estimate", inr(gross)]],
                 widths=[108 * mm, None], align_right=[1])


def render_estimate(claim, cust, out: Path) -> Path:
    story = _head("Repair Estimate", f"Claim {claim.claim_id} · {claim.garage_name}")
    story.append(_kv([
        ("Claim number", claim.claim_id),
        ("Policy number", claim.policy_number),
        ("Insured", cust.full_name),
        ("Vehicle", f"{cust.vehicle_make} {cust.vehicle_model} — {cust.registration_number}"),
        ("Date of accident", d(claim.incident_date)),
        ("Date of estimate", d(claim.incident_date)),
        ("Estimator / garage", claim.garage_name),
        ("Invoice number", claim.garage_invoice_no),
    ]))
    story.append(Paragraph("Estimate items", S_H2))
    story.append(_estimate_table(claim))
    story.append(Paragraph("Deductions", S_H2))
    story.append(_grid(["Item", "Amount"], [
        ["Gross estimate", inr(claim.estimated_repair_inr)],
        ["Less policy deductible", f"({inr(claim.deductible_inr)})" if claim.deductible_inr else "Rs. 0"],
        ["Net claim payable", inr(max(0, claim.estimated_repair_inr - claim.deductible_inr))],
    ], widths=[108 * mm, None], align_right=[1]))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "Estimate is indicative and subject to the insurer's surveyor assessment. The depreciated "
        "value of replaced parts is deducted unless Zero Depreciation is shown on the policy.", S_BODY))
    story += _foot()
    return write_pdf(out, story, f"Estimate — {claim.claim_id}")


def render_garage_invoice(claim, cust, out: Path, amount: int | None = None) -> Path:
    """The billed invoice. ``amount`` overrides for the tampered duplicate variant."""
    billed = claim.claimed_amount_inr if amount is None else amount
    story = _head("Garage Invoice (Tax Invoice)",
                  f"Invoice {claim.garage_invoice_no} · {claim.garage_name}")
    story.append(_kv([
        ("Invoice number", f"<b>{claim.garage_invoice_no}</b>"),
        ("Invoice date", d(claim.reported_date)),
        ("Customer", cust.full_name),
        ("Customer phone", cust.phone),
        ("Vehicle", f"{cust.vehicle_make} {cust.vehicle_model} — {cust.registration_number}"),
        ("Claim reference", claim.claim_id),
        ("Odometer at service", f"{'{:,}'.format(12000 + sum(ord(c) for c in claim.claim_id) % 90000)} km"),
    ]))
    story.append(Paragraph("Charges", S_H2))
    story.append(_estimate_table(claim))
    story.append(_grid(["Summary", "Amount"], [
        ["Total claimed", inr(billed)],
        ["Deductible", f"({inr(claim.deductible_inr)})" if claim.deductible_inr else "Rs. 0"],
        ["Payable to customer", inr(max(0, billed - claim.deductible_inr))],
    ], widths=[108 * mm, None], align_right=[1]))
    story.append(Spacer(1, 8))
    story.append(Paragraph(
        "This is a computer-generated invoice. Goods once sold will not be taken back. "
        "Claim amount shown here must be reconciled with the estimate and the survey report.", S_BODY))
    story += _foot()
    return write_pdf(out, story, f"Garage Invoice — {claim.claim_id}")


def render_survey_report(claim, cust, out: Path) -> Path:
    story = _head("Surveyor Report", f"Survey {claim.surveyor_report_no} · Claim {claim.claim_id}")
    story.append(_kv([
        ("Survey report number", f"<b>{claim.surveyor_report_no}</b>"),
        ("Surveyor", claim.surveyor_name),
        ("Date of survey", d(claim.incident_date)),
        ("Claim number", claim.claim_id),
        ("Policy number", claim.policy_number),
        ("Insured", cust.full_name),
        ("Vehicle", f"{cust.vehicle_make} {cust.vehicle_model} — {cust.registration_number}"),
        ("Place of survey", claim.location),
        ("Place of accident", claim.location),
        ("Date of accident", d(claim.incident_date)),
    ]))
    story.append(Paragraph("Particulars of damage", S_H2))
    story.append(_grid(["Part", "Damage observed", "Assessment"], [
        ["Front bumper", "Shattered/absent", "Replace"],
        ["Bonnet", "Dented, panel deformed", "Replace"],
        ["Headlamps", "Cracked, non-functional", "Replace"],
        ["Paint", "Scratched, mismatched shade", "Repaint"],
        ["Undercarriage", "No damage observed", "Nil"],
    ], widths=[34 * mm, 66 * mm, None]))
    story.append(Paragraph("Surveyor observations", S_H2))
    story.append(Paragraph(
        f"The vehicle was inspected on {d(claim.incident_date)}. The damage observed is consistent "
        f"with {claim.cause_of_loss.lower()} and does not show pre-existing or unrelated damage. The "
        f"estimated repair cost is assessed at {inr(claim.estimated_repair_inr)} including materials "
        f"and labour. The insured has an active policy {claim.policy_number} on plan "
        f"{claim.plan_tier}.", S_BODY))
    story.append(Paragraph("Recommendation", S_H2))
    story.append(Paragraph(
        "Claim is recommended for processing subject to policy verification. No discrepancy was "
        "observed between the inspection and the submitted estimate at the time of survey.", S_BODY))
    story += _foot()
    return write_pdf(out, story, f"Survey Report — {claim.claim_id}")


def render_settlement_letter(claim, cust, out: Path) -> Path:
    story = _head("Claim Settlement Letter",
                  f"Claim {claim.claim_id} · Policy {claim.policy_number}")
    story.append(_kv([
        ("Claim number", f"<b>{claim.claim_id}</b>"),
        ("Policy number", claim.policy_number),
        ("Date of loss", d(claim.incident_date)),
        ("Date of settlement", d(claim.incident_date)),
        ("Insured", f"{cust.full_name}"),
        ("Address", f"{cust.address}, {cust.city} — {cust.pincode}, {cust.state}"),
    ]))
    story.append(Paragraph("Dear Ms/Mr " + cust.last_name + ",", S_BODY))
    story.append(Paragraph(
        f"We refer to your motor claim {claim.claim_id} under policy {claim.policy_number} for the "
        f"{cust.vehicle_make} {cust.vehicle_model} bearing registration {cust.registration_number}, "
        f"arising from {claim.cause_of_loss.lower()} on {d(claim.incident_date)}.", S_BODY))
    story.append(Paragraph("Assessment", S_H2))
    story.append(_grid(["Particulars", "Amount"], [
        ["Estimated repair cost", inr(claim.estimated_repair_inr)],
        ["Less deductible", f"({inr(claim.deductible_inr)})" if claim.deductible_inr else "Rs. 0"],
        ["<b>Amount settled</b>", f"<b>{inr(claim.settled_amount_inr)}</b>"],
    ], widths=[108 * mm, None], align_right=[1]))
    story.append(Paragraph("Payment", S_H2))
    story.append(Paragraph(
        f"The settled amount of {inr(claim.settled_amount_inr)} has been released to the repairer "
        f"{claim.garage_name} against invoice {claim.garage_invoice_no}. Any part replaced on this "
        f"claim, unless Zero Depreciation applies, remains the property of the insurer.", S_BODY))
    story.append(Paragraph("Yours sincerely,", S_BODY))
    story.append(Spacer(1, 6))
    story.append(_kv([("Authorised signatory", "(Claims Manager)"), ("Company", COMPANY)]))
    story += _foot()
    return write_pdf(out, story, f"Settlement — {claim.claim_id}")


def render_denial_letter(claim, cust, out: Path) -> Path:
    """Rejection letter — the outcome when the plan does not cover the incident."""
    from entities import TIER_SPEC

    spec = TIER_SPEC[claim.plan_tier]
    missing = [cap for cap in (SCENARIO_NEEDS.get(claim.scenario_code) or []) if not spec.get(cap)]
    reason = REASON_BY_VERDICT[claim.coverage_verdict]
    story = _head("Claim Decision — Not Payable",
                  f"Claim {claim.claim_id} · Policy {claim.policy_number} · Plan {claim.plan_tier}")
    story.append(_kv([
        ("Claim number", f"<b>{claim.claim_id}</b>"),
        ("Policy number", claim.policy_number),
        ("Plan tier", f"{claim.plan_tier} — {spec['label']}"),
        ("Date of loss", d(claim.incident_date)),
        ("Insured", f"{cust.full_name}"),
        ("Address", f"{cust.address}, {cust.city} — {cust.pincode}, {cust.state}"),
        ("Claimed amount", inr(claim.claimed_amount_inr)),
        ("Settled amount", inr(0)),
    ]))
    story.append(Paragraph(f"Dear Ms/Mr {cust.last_name},", S_BODY))
    story.append(Paragraph(
        f"Your motor claim {claim.claim_id} under policy {claim.policy_number} has been assessed. "
        f"After review of the documents submitted and the terms of your policy, we are unable to "
        f"pay this claim for the reason set out below.", S_BODY))
    story.append(Paragraph("Reason", S_H2))
    story.append(Paragraph(reason, S_BODY))
    if missing:
        story.append(Paragraph(
            f"Your policy is on the {claim.plan_tier} plan, which does not include: "
            f"<b>{', '.join(MISSING_CAP_LABEL.get(c, c) for c in missing)}</b>. "
            f"The incident falls outside the cover granted by this plan.", S_BODY))
    if claim.scenario_code == "WATER_INGRESS":
        story.append(Paragraph(
            "Water ingress into the engine is covered only where Engine Protect is recorded as an "
            "add-on on the policy schedule. This add-on is not present on your policy.", S_BODY))
    story.append(Paragraph("What you can do", S_H2))
    for line in [
        "Review the coverage schedule enclosed with this letter to see what your plan does cover.",
        "If you believe an add-on covering this incident was active on the date of loss, please "
        "respond within 30 days with the endorsement document.",
        "You may approach the Insurance Ombudsman if you are not satisfied with this decision.",
    ]:
        story.append(Paragraph(f"• {line}", S_BODY))
    story.append(Spacer(1, 8))
    story.append(_kv([("Authorised signatory", "(Claims Manager)"), ("Company", COMPANY)]))
    story += _foot()
    return write_pdf(out, story, f"Denial — {claim.claim_id}")


REASON_BY_VERDICT = {
    "NOT_COVERED": (
        "The incident falls entirely outside the cover granted by the plan held under this policy. "
        "The policy wording and the coverage schedule both exclude this type of loss, and no "
        "endorsement extending cover was in force on the date of loss."),
    "PARTIAL": (
        "The primary damage is covered, but the specific benefit claimed requires an add-on "
        "endorsement that was not in force under this policy on the date of loss."),
    "COVERED": (
        "The claim does not meet the policy terms. The incident is excluded under the policy "
        "wording and the claim is therefore not payable."),
}

SCENARIO_NEEDS = {
    "REAR_END_OD": ["own_damage"],
    "THEFT_VEHICLE": ["theft"],
    "HAIL_DENT": ["natural_calamity"],
    "WATER_INGRESS": ["engine_protect"],
    "OWN_DAMAGE_SKID": ["own_damage"],
    "TP_BODILY_INJURY": [],
    "KEY_LOST_THEFT": ["theft", "key_loss"],
    "PASSENGER_INJURY": ["passenger_personal_accident"],
}

MISSING_CAP_LABEL = {
    "own_damage": "Own-damage (collision) cover",
    "theft": "Theft cover",
    "natural_calamity": "Natural calamity cover",
    "engine_protect": "Engine Protect (water ingress)",
    "zero_depreciation": "Zero Depreciation",
    "key_loss": "Key Loss",
    "passenger_personal_accident": "Passenger Personal Accident cover",
}
