"""PDF rendering for the motor-claim corpus (ReportLab — pure Python, no GTK/WeasyPrint).

Every renderer takes the entity objects from :mod:`entities` and writes a single PDF whose
visible facts (name, phone, email, policy number, vehicle, amount) come straight from the
customer CSV row, so an OCR'd page can be reconciled against the CSV.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    HRFlowable,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

MARKER = "SYNTHETIC TEST DATA — NOT A REAL INSURANCE RECORD"
COMPANY = "Satyam Motor Insurance Co. Ltd. (Fictional)"

INK = colors.HexColor("#16233a")
MUTED = colors.HexColor("#5a6b82")
ACCENT = colors.HexColor("#0f4c81")
WARN = colors.HexColor("#a3271f")
RULE = colors.HexColor("#b9c4d4")
BAND = colors.HexColor("#eef3f9")

SS = getSampleStyleSheet()
S_TITLE = ParagraphStyle("t", parent=SS["Title"], fontSize=15, leading=19, textColor=INK, spaceAfter=2)
S_SUB = ParagraphStyle("s", parent=SS["Normal"], fontSize=9, leading=12, textColor=MUTED, spaceAfter=8)
S_H2 = ParagraphStyle("h2", parent=SS["Heading2"], fontSize=10.5, leading=14, textColor=ACCENT,
                      spaceBefore=10, spaceAfter=5)
S_BODY = ParagraphStyle("b", parent=SS["Normal"], fontSize=8.6, leading=12.2, textColor=INK,
                        alignment=TA_JUSTIFY)
S_FOOT = ParagraphStyle("f", parent=SS["Normal"], fontSize=7, leading=9, textColor=MUTED)

KV_STYLE = TableStyle([
    ("FONT", (0, 0), (-1, -1), "Helvetica", 8.4),
    ("TEXTCOLOR", (0, 0), (0, -1), MUTED),
    ("TEXTCOLOR", (1, 0), (1, -1), INK),
    ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ("LINEBELOW", (0, 0), (-1, -2), 0.25, RULE),
    ("TOPPADDING", (0, 0), (-1, -1), 3),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ("LEFTPADDING", (0, 0), (-1, -1), 4),
])

GRID_STYLE = TableStyle([
    ("FONT", (0, 0), (-1, -1), "Helvetica", 8.4),
    ("TEXTCOLOR", (0, 0), (-1, -1), INK),
    ("BACKGROUND", (0, 0), (-1, 0), BAND),
    ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8.4),
    ("LINEBELOW", (0, 0), (-1, -1), 0.3, RULE),
    ("BOX", (0, 0), (-1, -1), 0.4, RULE),
    ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ("TOPPADDING", (0, 0), (-1, -1), 3.5),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
    ("LEFTPADDING", (0, 0), (-1, -1), 5),
])


def inr(n: int | float) -> str:
    """Indian digit grouping, e.g. 1234567 -> Rs. 12,34,567."""
    neg = n < 0
    s = str(int(abs(n)))
    if len(s) <= 3:
        out = s
    else:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        out = ",".join(parts) + "," + tail
    return f"{'-' if neg else ''}Rs. {out}"


def d(iso: str) -> str:
    """ISO date -> DD/MM/YYYY (Indian convention)."""
    if not iso:
        return ""
    try:
        dt_ = dt.date.fromisoformat(iso)
    except ValueError:
        return iso
    return f"{dt_.day:02d}/{dt_.month:02d}/{dt_.year}"


class _Doc(BaseDocTemplate):
    """Adds the synthetic banner + running footer to every page."""

    def __init__(self, path: Path, title: str, pagesize=A4):
        super().__init__(
            str(path), pagesize=pagesize,
            leftMargin=18 * mm, rightMargin=18 * mm,
            topMargin=15 * mm, bottomMargin=16 * mm,
            title=title, author=COMPANY, subject=MARKER,
        )
        frame = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id="body")
        self.addPageTemplates([PageTemplate(id="main", frames=[frame], onPage=self._chrome)])
        self._doc_title = title

    def _chrome(self, canv, doc):
        canv.saveState()
        canv.setFont("Helvetica-Bold", 7)
        canv.setFillColor(WARN)
        canv.drawString(doc.leftMargin, A4[1] - 11 * mm, MARKER)
        canv.setFont("Helvetica", 7)
        canv.setFillColor(MUTED)
        canv.drawRightString(A4[0] - doc.rightMargin, A4[1] - 11 * mm, self._doc_title)
        canv.setStrokeColor(RULE)
        canv.setLineWidth(0.4)
        canv.line(doc.leftMargin, 13.5 * mm, A4[0] - doc.rightMargin, 13.5 * mm)
        canv.setFont("Helvetica", 6.6)
        canv.drawString(doc.leftMargin, 10 * mm,
                        "Generated test artefact. No real person, vehicle, policy or claim is described.")
        canv.drawRightString(A4[0] - doc.rightMargin, 10 * mm, f"Page {doc.page}")
        canv.restoreState()


def _head(title: str, subtitle: str) -> list:
    return [
        Paragraph(COMPANY, S_SUB),
        Paragraph(title, S_TITLE),
        Paragraph(subtitle, S_SUB),
        HRFlowable(width="100%", thickness=0.8, color=ACCENT, spaceAfter=6),
    ]


def esc(v: str) -> str:
    """Escape a value for ReportLab, then re-allow only our own <b> bold tags."""
    from xml.sax.saxutils import escape

    return escape(str(v)).replace("&lt;b&gt;", "<b>").replace("&lt;/b&gt;", "</b>")


def _kv(rows: list[tuple[str, str]]) -> Table:
    data = [[Paragraph(f"<b>{k}</b>", S_BODY), Paragraph(esc(v), S_BODY)] for k, v in rows]
    t = Table(data, colWidths=[52 * mm, None])
    t.setStyle(KV_STYLE)
    return t


def _grid(header: list[str], rows: list[list], widths: list[float] | None = None,
          align_right: list[int] | None = None) -> Table:
    data = [[Paragraph(esc(h), S_BODY) for h in header]]
    data += [[Paragraph(esc(c), S_BODY) for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1)
    style = TableStyle(GRID_STYLE.getCommands())
    for col in (align_right or []):
        style.add("ALIGN", (col, 1), (col, -1), "RIGHT")
    t.setStyle(style)
    return t


def _foot(extra: str = "") -> list:
    txt = ("This is synthetic test data generated for document-AI testing. "
           "Figures, names and identifiers are fabricated.")
    if extra:
        txt = extra + " " + txt
    return [Spacer(1, 10), Paragraph(txt, S_FOOT)]


def write_pdf(path: Path, story: list, title: str, pagesize=A4) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = _Doc(path, title, pagesize)
    doc.build(story)
    return path


# --------------------------------------------------------------------------- #
# Policy documents
# --------------------------------------------------------------------------- #
def render_policy_declarations(cust, out: Path) -> Path:
    from entities import TIER_SPEC

    spec = TIER_SPEC[cust.plan_tier]
    story = _head(
        "Motor Policy — Declarations",
        f"Policy {cust.policy_number} · Plan {cust.plan_tier} · {spec['label']}",
    )
    story.append(_kv([
        ("Policy number", cust.policy_number),
        ("Plan tier", f"{cust.plan_tier} — {spec['label']}"),
        ("Policy period", f"{d(cust.policy_start)} to {d(cust.policy_end)}"),
        ("Policy status", cust.policy_status),
        ("Insured (named insured)", f"<b>{cust.full_name}</b>"),
        ("Customer ID", cust.customer_id),
        ("Phone", cust.phone),
        ("Email", cust.email),
        ("Address", f"{cust.address}, {cust.state}"),
        ("Date of birth / Age", f"{d(cust.date_of_birth)} / {cust.age}"),
        ("Insured vehicle", f"{cust.vehicle_colour} {cust.vehicle_make} {cust.vehicle_model} "
                            f"({cust.vehicle_variant}, {cust.vehicle_fuel}, {cust.vehicle_year})"),
        ("Registration number", f"<b>{cust.registration_number}</b>"),
        ("Engine number", cust.engine_number),
        ("Chassis number", cust.chassis_number),
        ("Insured declared value (IDV)", inr(cust.idv_inr)),
    ]))

    story.append(Paragraph("Limits of Liability", S_H2))
    story.append(_grid(["Coverage", "Limit / Basis"], [
        ["Third-party liability ( bodily injury )", f"Up to {inr(cust.tp_limit_inr)}"],
        ["Third-party property damage", "Up to Rs. 7,50,000"],
        ["Own-damage (comprehensive / collision)",
         f"Up to {inr(cust.od_limit_inr)}" if cust.od_limit_inr else "NOT COVERED under this plan"],
        ["Deductible", inr(cust.deductible_inr) if cust.deductible_inr else "Nil (third-party only)"],
        ["No-claim bonus", f"{cust.ncb_percent}% at inception"],
    ], widths=[92 * mm, None]))

    story.append(Paragraph("Add-ons", S_H2))
    story.append(Paragraph(cust.add_ons, S_BODY))

    story.append(Paragraph("Premium", S_H2))
    story.append(_kv([
        ("Total premium payable", f"<b>{inr(cust.premium_inr)}</b>"),
        ("Payment mode", "Annual"),
        ("Cover is subject to the policy wording, exclusions and the conditions below.",
         ""),
    ]))

    story.append(Paragraph("Exclusions applicable to all plans", S_H2))
    for txt in [
        "Wear, tear, mechanical or electrical breakdown, and any loss arising purely from depreciation.",
        "Loss due to driving without a valid driving licence, or under the influence of alcohol or drugs.",
        "Loss arising from use for racing, speed contests, or hire-and-drive without the applicable endorsement.",
        "Water ingress into the engine unless Engine Protect is shown as an add-on in the schedule.",
        "Any loss occurring outside the policy period stated above.",
    ]:
        story.append(Paragraph(f"• {txt}", S_BODY))

    story.append(Paragraph("Declaration", S_H2))
    story.append(Paragraph(
        "I declare that the particulars given above are true to the best of my knowledge, that the "
        "vehicle described is not used for hire or reward, and that I have not withheld any material "
        "fact. I understand that a misstatement may render this policy voidable by the insurer.", S_BODY))
    story.append(Spacer(1, 14))
    sig = Table([
        ["Signature of insured", "Date", "Place"],
        ["", "", ""],
    ], colWidths=[78 * mm, 38 * mm, 38 * mm], rowHeights=[6 * mm, 14 * mm])
    sig.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, 0), "Helvetica", 7.5),
        ("TEXTCOLOR", (0, 0), (-1, 0), MUTED),
        ("LINEBELOW", (0, 1), (0, 1), 0.5, INK),
        ("LINEBELOW", (1, 1), (1, 1), 0.5, INK),
        ("LINEBELOW", (2, 1), (2, 1), 0.5, INK),
        ("VALIGN", (0, 1), (-1, 1), "BOTTOM"),
        ("TOPPADDING", (0, 1), (-1, 1), 2),
    ]))
    story += [sig]
    story += _foot()
    return write_pdf(out, story, f"Policy Declarations — {cust.policy_number}")


def render_policy_schedule(cust, out: Path) -> Path:
    from entities import TIER_SPEC

    spec = TIER_SPEC[cust.plan_tier]
    rows = [
        ["Third-party bodily injury", f"{inr(spec['tp_limit_inr'])}", "Per accident"],
        ["Third-party property damage", "Rs. 7,50,000", "Per accident"],
    ]
    if cust.od_limit_inr:
        rows.append(["Own damage", f"{inr(cust.od_limit_inr)}", "Per claim, subject to deductible"])
    else:
        rows.append(["Own damage", "Nil", "Not included in this plan"])
    caps = [
        ("Theft of vehicle", spec["theft"]),
        ("Natural calamity (hail, flood, storm, earthquake)", spec["natural_calamity"]),
        ("Fire and explosion", spec["own_damage"]),
        ("Engine protect (water ingress)", spec["engine_protect"]),
        ("Zero depreciation", spec["zero_depreciation"]),
        ("Roadside assistance", spec["roadside_assist"]),
        ("Key loss", spec["key_loss"]),
        ("Passenger personal accident", spec["passenger_personal_accident"]),
        ("NCB protect", spec["ncb_protect"]),
        ("Consumables cover", spec["consumables"]),
    ]
    story = _head("Motor Policy — Coverage Schedule",
                  f"Policy {cust.policy_number} · Plan {cust.plan_tier}")
    story.append(_kv([
        ("Insured", f"<b>{cust.full_name}</b>"),
        ("Customer ID", cust.customer_id),
        ("Registered vehicle", f"{cust.vehicle_make} {cust.vehicle_model} — {cust.registration_number}"),
    ]))
    story.append(Paragraph("Monetary limits", S_H2))
    story.append(_grid(["Coverage", "Limit", "Basis"], rows,
                       widths=[80 * mm, 40 * mm, None], align_right=[1]))
    story.append(Paragraph("Cover applicability", S_H2))
    story.append(_grid(["Protection", "Available on this plan"],
                       [[name, "Yes" if ok else "Not available"] for name, ok in caps],
                       widths=[104 * mm, None]))
    story.append(Paragraph("Reading this schedule", S_H2))
    story.append(Paragraph(
        "A protection marked “Not available” is not covered under this policy regardless of the "
        "incident described in any claim. A reviewer should verify the requested cover against this "
        "schedule before recommending a settlement.", S_BODY))
    story += _foot()
    return write_pdf(out, story, f"Coverage Schedule — {cust.policy_number}")


def render_policy_wording(cust, out: Path) -> Path:
    from entities import TIER_SPEC

    spec = TIER_SPEC[cust.plan_tier]
    story = _head("Motor Policy — Wording",
                  f"Policy {cust.policy_number} · Plan {cust.plan_tier} · {spec['label']}")
    story.append(Paragraph(
        f"This policy is issued to <b>{cust.full_name}</b> (Customer ID {cust.customer_id}) for the "
        f"vehicle registered <b>{cust.registration_number}</b>. The premium of {inr(cust.premium_inr)} "
        f"is payable for the period {d(cust.policy_start)} to {d(cust.policy_end)}.", S_BODY))

    sections = [
        ("1. Insuring agreement", [
            f"We will pay damages for third-party bodily injury and property damage for which any "
            f"insured becomes legally responsible because of a motor vehicle accident, up to "
            f"{inr(spec['tp_limit_inr'])}.",
        ] + ([
            f"We will also pay for loss of or damage to the insured vehicle caused by an accident, "
            f"theft, fire or a natural calamity, up to {inr(cust.od_limit_inr)} less the deductible "
            f"of {inr(cust.deductible_inr)}.",
        ] if spec["own_damage"] else [
            "No first-party damage cover is included in this plan. Loss of or damage to the insured "
            "vehicle itself is not payable under this policy; only third-party liability is covered.",
        ])),
        ("2. Definitions", [
            "“Insured” means the named insured stated on the Declarations and, where applicable, a "
            "resident spouse, resident children or a person in the employment of the named insured.",
            "“Covered cause of loss” means an accident, theft, fire or a natural calamity that is "
            "insured under the plan selected and is not otherwise excluded.",
            "“Deductible” is the amount the insured must bear on each own-damage claim.",
        ]),
        ("3. Conditions", [
            "The insured must give prompt notice of any loss, protect the vehicle from further "
            "damage, cooperate with the insurer's surveyor, and submit a signed proof of loss.",
            "The claim must be reported within thirty days of the incident and the vehicle must be "
            "presented for inspection.",
            "This policy is void if any insured has intentionally concealed or misrepresented a "
            "material fact concerning this insurance or a claim under it.",
        ]),
        ("4. Exclusions", [
            "Wear, tear, depreciation, and mechanical or electrical breakdown.",
            "Loss arising while driving without a valid and effective driving licence.",
            "Loss arising under the influence of alcohol, drugs, or while the insured is driving "
            "carelessly and wilfully.",
            "Loss caused by war, nuclear risk, or intentional damage by the insured.",
            "Loss during the period when the premium is outstanding beyond the grace period.",
        ] + ([
            "Water ingress into the engine, unless Engine Protect is recorded as an add-on on the "
            "Declarations.",
        ] if not spec["engine_protect"] else [])),
    ]
    for heading, paras in sections:
        story.append(Paragraph(heading, S_H2))
        for p in paras:
            story.append(Paragraph(p, S_BODY))

    if cust.add_ons != "None":
        story.append(Paragraph("5. Add-on terms", S_H2))
        for a in cust.add_ons.split("; "):
            story.append(Paragraph(f"• {a}. Cover is subject to its own limits, conditions and "
                                   "exclusions as set out in the endorsement.", S_BODY))
    story += _foot()
    return write_pdf(out, story, f"Policy Wording — {cust.policy_number}")


def render_endorsements(cust, out: Path) -> Path:
    from entities import TIER_SPEC

    spec = TIER_SPEC[cust.plan_tier]
    story = _head("Motor Policy — Endorsement Schedule",
                  f"Policy {cust.policy_number} · Plan {cust.plan_tier}")
    if spec["add_ons"]:
        story.append(_grid(["Endorsement code", "Description"], [
            ["E01", "24x7 Roadside Assistance — towing, jump-start and fuel delivery within "
                    "serviceable limits of the city of claim."],
            ["E02", "Zero Depreciation — depreciation on replaced parts is not deducted when "
                    "claiming under own damage."],
            ["E03", "Engine Protect — covers damage to engine and its components due to water "
                    "ingress, subject to a cooling-boil test."],
            ["E04", "Key Loss — cost of replacement of lost or stolen vehicle keys, up to the "
                    "endorsed limit."],
            ["E05", "NCB Protect — protects the No Claim Bonus earned on the expiring policy."],
            ["E06", "Passenger Personal Accident Cover — covers accidental death or disability of "
                    "the owner-driver and passengers."],
            ["E07", "Consumables Cover — covers engine oil, coolant, brake fluid and similar "
                    "consumables consumed during repair."],
        ][: len(spec["add_ons"])], widths=[28 * mm, None]))
    else:
        story.append(Paragraph("None. No add-on endorsements are attached to this policy.", S_BODY))
    story.append(Paragraph("Declarations", S_H2))
    story.append(_kv([
        ("Policy number", cust.policy_number),
        ("Insured", f"<b>{cust.full_name}</b>"),
        ("Customer ID", cust.customer_id),
        ("Vehicle", f"{cust.vehicle_make} {cust.vehicle_model} · {cust.registration_number}"),
        ("Plan tier", f"{cust.plan_tier} — {spec['label']}"),
        ("Endorsement count", str(len(spec["add_ons"]))),
    ]))
    story += _foot()
    return write_pdf(out, story, f"Endorsements — {cust.policy_number}")


# --------------------------------------------------------------------------- #
# Identity / KYC documents
# --------------------------------------------------------------------------- #
def render_id_card(cust, out: Path, portrait_png: Path | None) -> Path:
    """Aadhaar-style identity card. Deliberately uses the reserved 9999 demo block."""
    import entities
    from entities import ANCHOR

    rng = entities.stable_rng("aadhaar", cust.customer_id)
    aadhaar = f"9999 9{rng.randint(10, 99)} {rng.randint(1000, 9999)} {rng.randint(1000, 9999)}"
    dob = d(cust.date_of_birth)
    expiry_iso = f"{ANCHOR.year + 8 + rng.randint(0, 8):04d}-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}"
    card_no = f"XXXX XXXX {rng.randint(1000, 9999)}"

    CARD_W = 86 * mm
    PAD = 5 * mm
    # The outer card table's colWidth already excludes its own padding, and each cell then
    # subtracts padding again — so nested content must be CARD_W - 4*PAD wide.
    outer_w = CARD_W - 2 * PAD
    inner_w = CARD_W - 4 * PAD

    from reportlab.platypus import Image as RLImage

    story = _head("Customer Identity Document (KYC copy)",
                  f"Retained on file for policy {cust.policy_number}")

    # --- header row: card title (left) + masked number (right)
    lbl = ParagraphStyle("cl", parent=S_BODY, fontSize=8, textColor=ACCENT)
    num = ParagraphStyle("cn", parent=S_BODY, fontSize=8, alignment=2, textColor=INK)
    head = Table([[Paragraph("<b>IDENTITY CARD — SPECIMEN</b>", lbl), Paragraph(card_no, num)]],
                 colWidths=[inner_w * 0.6, inner_w * 0.4])
    head.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0),
                              ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                              ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                              ("TOPPADDING", (0, 0), (-1, -1), 0),
                              ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))

    # --- portrait + field grid. Widths must sum to exactly inner_w.
    photo_w = 20 * mm
    fields_w = inner_w - photo_w - 3 * mm
    if portrait_png and portrait_png.exists():
        photo = RLImage(str(portrait_png), width=photo_w, height=photo_w * 1.27)
    else:
        photo = Paragraph("[ SYNTHETIC<br/>PORTRAIT ]",
                          ParagraphStyle("ph", parent=S_BODY, fontSize=6, textColor=MUTED, alignment=TA_CENTER))

    def frow(k: str, v: str) -> list:
        return [Paragraph(k, S_FOOT), Paragraph(esc(v), S_BODY)]

    ftab = Table([
        frow("Name", cust.full_name),
        frow("Date of birth", dob),
        frow("Gender", cust.gender),
        frow("Age", str(cust.age)),
    ], colWidths=[15 * mm, fields_w - 15 * mm])
    ftab.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                              ("LEFTPADDING", (0, 0), (-1, -1), 0),
                              ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                              ("TOPPADDING", (0, 0), (-1, -1), 0.8),
                              ("BOTTOMPADDING", (0, 0), (-1, -1), 0.8)]))

    body = Table([[photo, ftab]], colWidths=[photo_w + 3 * mm, fields_w])
    body.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                              ("LEFTPADDING", (0, 0), (-1, -1), 0),
                              ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                              ("TOPPADDING", (0, 0), (-1, -1), 0),
                              ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))

    addr = Table([[Paragraph(f"<b>Address</b>  {esc(cust.address)}, {esc(cust.city)} — "
                             f"{esc(cust.pincode)}, {esc(cust.state)}", S_BODY)]],
                 colWidths=[inner_w])
    addr.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0),
                              ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                              ("TOPPADDING", (0, 0), (-1, -1), 4)]))

    mrz_text = (
        f"P&lt;IND{_pad(cust.last_name.upper(), 16)}&lt;&lt;{_pad(cust.first_name.upper(), 16)}<br/>"
        f"{aadhaar.replace(' ', '')}&lt;{_pad(cust.gender[0].upper(), 1)}"
        f"{_pad(dob.replace('/', ''), 7)}&lt;{expiry_iso.replace('-', '')}<br/>"
        f"{_pad(aadhaar.replace(' ', ''), 30)}{'0' * 14}"
    )
    mrz = Table([[Paragraph(
        f"<font face='Courier' size='6.4'>{mrz_text}</font>", S_FOOT)]], colWidths=[inner_w])
    mrz.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f6f9fc")),
                             ("BOX", (0, 0), (-1, -1), 0.3, RULE),
                             ("LEFTPADDING", (0, 0), (-1, -1), 4),
                             ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                             ("TOPPADDING", (0, 0), (-1, -1), 3),
                             ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))

    card = Table([[head], [body], [addr], [mrz]], colWidths=[outer_w])
    card.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#eaf0f8")),
        ("BOX", (0, 0), (-1, -1), 1.0, ACCENT),
        ("LEFTPADDING", (0, 0), (-1, -1), PAD),
        ("RIGHTPADDING", (0, 0), (-1, -1), PAD),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(card)
    story.append(Spacer(1, 10))
    story.append(_kv([
        ("Aadhaar (specimen)", aadhaar),
        ("Date of issue", d(cust.policy_start)),
        ("Date of expiry", expiry_iso),
        ("Customer ID", cust.customer_id),
        ("Phone", cust.phone),
        ("Email", cust.email),
    ]))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "<b>SPECIMEN — NOT A VALID IDENTITY DOCUMENT.</b> The number above sits in the reserved demo "
        "block and belongs to no real person. Retained as an on-file KYC copy for testing the "
        "document intake and OCR pipeline.", S_FOOT))
    story += _foot()
    return write_pdf(out, story, f"Identity Card — {cust.customer_id}", pagesize=A4)


def _pad(s: str, n: int) -> str:
    return (s + "<" * n)[:n]


def render_pan_card(cust, out: Path) -> Path:
    import entities

    rng = entities.stable_rng("pan", cust.customer_id)
    letters = "ABCDEFGHIJKLMNPQRSTUVWXYZ"
    pan = "TEST" + rng.choice(letters) + f"{rng.randint(100000000, 999999999)}"[:6] + rng.choice(letters)
    story = _head("PAN Card — SPECIMEN", f"Customer ID {cust.customer_id} · Policy {cust.policy_number}")
    story.append(_grid(["Field", "Value"], [
        ["Name", cust.full_name],
        ["Parent / Guardian name", "Not recorded — synthetic record"],
        ["Date of birth", d(cust.date_of_birth)],
        ["PAN", f"<b>{pan}</b>"],
        ["Type", "Individual"],
        ["Status", "ACTIVE (specimen)"],
        ["Aadhaar number", "Not linked (synthetic record)"],
        ["Address", f"{cust.address}, {cust.city} — {cust.pincode}, {cust.state}"],
    ], widths=[56 * mm, None]))
    story.append(Spacer(1, 8))
    story.append(Paragraph(
        "The PAN above begins with the reserved <b>TEST</b> block and is deliberately invalid under "
        "the Income Tax numbering rules. It does not identify a real person.", S_FOOT))
    story += _foot()
    return write_pdf(out, story, f"PAN Card — {cust.customer_id}")


def render_driving_licence(cust, out: Path) -> Path:
    import entities
    from entities import ANCHOR

    rng = entities.stable_rng("dl", cust.customer_id)
    dl_no = f"{rng.choice(('DL', 'DL7'))}{rng.randint(10, 99)}-{rng.randint(2016, 2023):04d}{rng.randint(1000000, 9999999)}"
    dob = d(cust.date_of_birth)
    issue = f"{rng.randint(1, 28):02d}/{rng.randint(1, 12):02d}/{ANCHOR.year - max(2, int(cust.age) - 18)}"
    expiry = f"{rng.randint(1, 28):02d}/{rng.randint(1, 12):02d}/{ANCHOR.year - int(cust.age) + 60}"

    story = _head("Driving Licence — SPECIMEN", f"Customer ID {cust.customer_id} · Policy {cust.policy_number}")
    story.append(_grid(["Field", "Value"], [
        ["Licence number", f"<b>{dl_no}</b>"],
        ["Name", cust.full_name],
        ["Father / Guardian name", "Not recorded — synthetic record"],
        ["Date of birth", dob],
        ["Date of issue", issue],
        ["Date of expiry", expiry],
        ["Class of vehicle", "LMV (TR), MCWG (motorcycle with gear)"],
        ["Address", f"{cust.address}, {cust.city} — {cust.pincode}, {cust.state}"],
        ["Signature", f"{cust.full_name} (synthetic)"],
    ], widths=[52 * mm, None]))
    story.append(Spacer(1, 8))
    story.append(Paragraph(
        "This licence number is fabricated and is not registered with any licensing authority. "
        "An expired or absent driving licence is a material exclusion under the policy wording.", S_FOOT))
    story += _foot()
    return write_pdf(out, story, f"Driving Licence — {cust.customer_id}")


def render_rc_book(cust, out: Path) -> Path:
    """Registration Certificate (RC) — a document a garage/insurer always asks for."""
    import entities
    from entities import ANCHOR

    rng = entities.stable_rng("rc", cust.customer_id)
    story = _head("Registration Certificate (RC)",
                  f"Registration {cust.registration_number} · Vehicle {cust.vehicle_make} {cust.vehicle_model}")
    story.append(_kv([
        ("Registration number", f"<b>{cust.registration_number}</b>"),
        ("Owner / purchaser", f"<b>{cust.full_name}</b>"),
        ("Customer ID", cust.customer_id),
        ("Phone / Email", f"{cust.phone} · {cust.email}"),
        ("Address", f"{cust.address}, {cust.state}"),
        ("Make / model", f"{cust.vehicle_make} {cust.vehicle_model}"),
        ("Body type", cust.vehicle_variant),
        ("Fuel type", cust.vehicle_fuel),
        ("Colour", cust.vehicle_colour),
        ("Year of manufacture", str(cust.vehicle_year)),
        ("Date of registration", d(cust.vehicle_registered_on)),
        ("Engine number", cust.engine_number),
        ("Chassis number", cust.chassis_number),
        ("Cubic capacity (cc)", str(rng.choice((1197, 1198, 1498, 999, 1497, 2171, 1462, 1199, 895, 1061, 1493, 999)))),
        ("Tax paid upto", f"{ANCHOR.year + rng.randint(0, 3):04d}-{rng.randint(1, 12):02d}"),
        ("Hypothecation", "Not hypothecated (synthetic record)"),
        ("Registered at", f"RTO {cust.city}, {cust.state}"),
    ]))
    story.append(Spacer(1, 8))
    story.append(Paragraph(
        "The registration number is format-shaped but deliberately unallocated. Verify the RC number "
        "and the chassis number against the estimate and the policy record before approving a claim.", S_FOOT))
    story += _foot()
    return write_pdf(out, story, f"RC — {cust.registration_number}")
