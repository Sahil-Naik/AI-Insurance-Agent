# Vehicle / Motor Claim Test Data

Synthetic data only. Nothing here describes a real person, vehicle, policy or claim.

## Layout

```
data/vehicle/
  raw/
    data_synthetic.csv              source sheet (title-cased headers, no identity columns)
    insurance_dataset.csv           unrelated legacy sheet, not used
  clean/
    data_synthetic_with_contacts.csv  link table — all 53,503 rows + dummy identity
    motor_customers.csv                60 rows: customer + vehicle + policy facts
    motor_claims.csv                   60 rows: claims + coverage ground truth
    documents.csv                      one row per generated file (1,327)
    corpus_meta.json                   counts, tier/verdict breakdown
    corpus/                            generated documents (gitignored)
      policy/<customer_id>/            declarations, coverage schedule, wording,
                                       endorsements, contract (.docx)
      identity/<customer_id>/          id_card, pan_card, driving_licence, rc_book,
                                       portrait.png, id_card_scanned.jpg
      claim/<claim_id>/                fnol, claim_form, fir, police_report, estimate,
                                       garage_invoice, survey_report, damage photos,
                                       odometer photo, settlement/denial, *scanned.jpg
      motor_claim_register.docx        whole-corpus register
```

## Rebuild

```bash
python data/vehicle/build_customer_csv.py          # raw -> link table (all rows)
python data/vehicle/build_motor_corpus.py --customers 60 --clean
python data/vehicle/motor_corpus/verify_corpus.py  # assert docs match the CSV
python data/vehicle/motor_corpus/show_matrix.py    # tier x scenario coverage table
```

Requires `reportlab`, `pypdfium2`, `python-docx`, `pillow`, `faker`. Deliberately **not**
WeasyPrint — it needs a GTK/Pango native stack that is not reliably available on Windows.
ReportLab renders the PDFs and pypdfium2 rasterises the "scanned" variants.

## Joining to the CSV

Every rendered document carries the same `customer_id`, `full_name`, `phone` and `email` as the
row in `motor_customers.csv`, so an OCR'd page reconciles against the sheet. `verify_corpus.py`
extracts the text of every policy and identity PDF and asserts exactly that.

The link table exposes the join keys a medical dataset can reuse:
`customer_id`, `full_name`, `first_name`, `last_name`, `phone`, `email`.

## Plan tiers and why a claim gets rejected

`plan_tier` is one of **Basic**, **Extended**, **Premium**, assigned round-robin so each tier
gets an equal share of claims.

| | Basic | Extended | Premium |
|---|---|---|---|
| Label | Motor Essential (Third Party Only) | Motor Secure (TP + Own Damage) | Motor Complete (Comprehensive + Add-ons) |
| Third-party liability | 7.5 L | 7.5 L | 15 L |
| Own damage | — | 7.5 L | 15 L |
| Theft / natural calamity | — | yes | yes |
| Engine protect (water ingress) | — | — | yes |
| Zero depreciation | — | — | yes |
| Key loss / passenger accident / NCB protect / consumables | — | — | yes |
| Deductible | Nil | 2,500 | 1,000 |

Because the same incident resolves differently per tier, the corpus contains claims a user
genuinely cannot get paid for — the "policy does not cover this" case:

| Scenario | Basic | Extended | Premium |
|---|---|---|---|
| `REAR_END_OD` rear-end own damage | NOT_COVERED | COVERED | COVERED |
| `OWN_DAMAGE_SKID` skid, own damage | NOT_COVERED | COVERED | COVERED |
| `THEFT_VEHICLE` total loss theft | NOT_COVERED | COVERED | COVERED |
| `HAIL_DENT` hailstorm denting | NOT_COVERED | COVERED | COVERED |
| `KEY_LOST_THEFT` theft with keys lost | NOT_COVERED | PARTIAL | COVERED |
| `WATER_INGRESS` engine flood | NOT_COVERED | NOT_COVERED | COVERED |
| `PASSENGER_INJURY` passenger PA | NOT_COVERED | NOT_COVERED | COVERED |
| `TP_BODILY_INJURY` third-party injury | COVERED | COVERED | COVERED |

`coverage_verdict` in `motor_claims.csv` is the ground truth to score against:
`COVERED`, `PARTIAL`, `NOT_COVERED`. `claim_status` adds the outcome
(`COVERED_SETTLED`, `COVERED_OPEN`, `COVERED_DENIED_EXCLUSION`, `NOT_COVERED_REJECTED`).

## Test cases deliberately seeded

* **Incomplete submissions** — `missing_documents` names an absent document
  (garage invoice, police report, survey report, driving licence, damage photos).
* **Tampering** — 11 claims carry a `garage_invoice_resubmitted.pdf` with the amount raised
  ~55% under the *same* invoice number, plus a scanned copy of it.
* **Duplicates** — 9 claims carry a byte-identical `garage_invoice_copy2.pdf`.
* **Cross-document fields to reconcile** — registration number, engine number, chassis number,
  invoice number, survey report number, FIR number, claim amount and date of loss appear on
  more than one document, so consistency checks have something real to compare.

`documents.csv` flags each anomaly (`variant`, `is_duplicate`, `is_tampered`, `note`) so a
detector can be scored without re-deriving the labels.

## Synthetic-data guarantees

* Names are Faker-generated, seeded from a stable hash of `customer_id`, and forced to
  Latin script (ReportLab's built-in fonts cannot encode Devanagari, and OCR of this corpus is
  English-language).
* Email domains use the reserved `example.in`; phone numbers are `+91` format-shapes.
* PAN numbers use the reserved `TEST` prefix; Aadhaar numbers sit in the reserved `9999 9xxx`
  block; registration plates are format-shaped but unallocated; driving licence numbers are
  fabricated.
* Every page carries a `SYNTHETIC TEST DATA — NOT A REAL INSURANCE RECORD` banner, and the
  insurer is fictional ("Satyam Motor Insurance Co. Ltd. (Fictional)").
* Portraits and damage photos are drawn illustrations, not photographs of anyone.

## Note on `documents_generator/`

`../documents_generator` is a vendored third-party corpus generator (fictional European P&C
insurer, lines `personal_auto` / `homeowners` / `bop`). **It is not used by this pipeline.**
Its model is an independent Faker population, so its names never matched
`data_synthetic_with_contacts.csv`, and it renders PDFs through WeasyPrint, which needs a
native GTK stack unavailable on this machine. `motor_corpus/` replaces it and is driven by the
CSV. It is kept only as a reference; it can be removed if you do not want the vendored copy.
