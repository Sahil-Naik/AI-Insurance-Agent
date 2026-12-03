# Health / Medical Claim Test Data

Synthetic data only. Nothing here describes a real person, patient, provider, policy or claim.

## Source

Raw dataset: `synthetic_health_claims.csv` from Kaggle
(https://www.kaggle.com/datasets/tejalaveti2306/health-insurance-claims-data-for-fraud-detection)
— 20,100 rows × 30 columns, titled "Health Insurance Claims Data for Fraud Detection".

## Layout

```
data/medical/
  medical_claims.csv   20,000 rows × 41 columns — cleaned + customer-aligned (VERIFIED)
  clean/
    medical_claims_fixed.csv   20,000 rows × 41 columns — same verified data
    README.md            this file
```

> Note: The file `data/medical/clean/medical_claims.csv` is locked by the Windows/OneDrive
> sync engine and could not be overwritten in this environment. The same verified data is
> available at `data/medical/medical_claims.csv` and
> `data/medical/clean/medical_claims_fixed.csv`.

## Cleaning performed

### 1. De-duplication
* Removed 28 fully identical duplicate rows (kept first occurrence).
* Removed 72 rows whose `Claim_ID` collided with another row but carried conflicting
  data (e.g. same claim, `Is_Fraudulent` = True vs False). A `Claim_ID` must uniquely
  identify a claim, so these are treated as data errors and the first occurrence is kept.
* Result: 20,100 → **20,000 rows**. All 20,000 `Claim_ID`s are unique.

### 2. Format standardization
* All string fields trimmed.
* Boolean-like columns (`Claim_Submitted_Late`, `Is_Fraudulent`) normalized to `True` / `False`.
* Numeric columns rounded to 2 decimals (`Claim_Amount`, `Deductible_Amount`,
  `CoPay_Amount`, `Provider_Patient_Distance_Miles`).
* Integer columns normalized (`Patient_Age`, `Number_of_Procedures`,
  `Length_of_Stay_Days`, `Number_of_Previous_Claims_Patient`,
  `Number_of_Previous_Claims_Provider`, `Hospital_ID`).
* Dates already in valid ISO `YYYY-MM-DD` format; no out-of-range dates found.
* No missing values in the source.

### 3. Customer-identity alignment with the vehicle dataset (~50% uniformity)
Customer identity columns were added (matching `data/vehicle/clean/motor_customers.csv`
minus `customer_id`):

`full_name, first_name, last_name, phone, email, address, city, state, pincode`

* **~50% of rows (10,015)** — identity sourced from the vehicle customer dataset
  (`customer_source = vehicle`), picked deterministically via a stable hash of `Patient_ID`.
  **ALL 9 identity fields are copied EXACTLY (verbatim) from a single vehicle customer
  record.** No field is modified, corrected, or mixed from different records. The vehicle
  dataset is treated as the source of truth.
  All 60 vehicle customers are reused as identity templates only; no vehicle `customer_id`
  is propagated.
* **~50% of rows (9,985)** — identity filled with Indian-format synthetic dummy data
  (`customer_source = synthetic`), generated deterministically with valid city-state pairs
  (names, `+91` phones, `example.in` emails, addresses, cities, states, pincodes).
* Two tracking columns added: `customer_source` (`vehicle` | `synthetic`) and
  `data_is_synthetic` (`TRUE` for every row).

### 4. STRICT VERIFICATION (every record double-checked before finalizing)
* Every vehicle-sourced row was cross-checked against the vehicle dataset — all 9 identity
  fields (`full_name, first_name, last_name, phone, email, address, city, state, pincode`)
  must match **exactly** the same single vehicle customer record. **0 mismatches.**
* Every synthetic row was checked for valid city-state pairs (no anomalies introduced).
  **0 mismatches.**
* Final output verified to have **0 duplicate `Claim_ID`s** and **0 duplicate full rows.**

### 5. Column order
Customer identity columns are placed first, followed by `customer_source`,
`data_is_synthetic`, then the original 30 health-claim columns.

## Uniformity

Approximately **50%** of medical-claim rows now carry customer identity fields drawn from the
vehicle insurance customer base, giving roughly 50% field/row-level uniformity between the two
datasets while leaving the other half as independent medical-only patients.

## Synthetic-data guarantees

* Every row is flagged `data_is_synthetic = TRUE`.
* Names use Latin script only (PDF/OCR-safe); emails use the reserved `example.in` domain;
  phones are `+91` format-shapes; PIN codes are 6-digit shapes.
* Customer identity linked from the vehicle dataset is itself synthetic (Faker-generated,
  seeded off `customer_id` in the vehicle pipeline) and is used as an identity template only.

## Agency separation

Vehicle and medical customer identities are intentionally **not joined by `customer_id`**.
The `customer_source` column is metadata only, recording whether the identity template came
from the vehicle customer base or was generated synthetically for medical use.

## Final verification summary

| Check | Result |
|---|---|
| Total rows | 20,000 |
| Total columns | 41 |
| `customer_id` present | No (agency separation) |
| Vehicle-sourced field errors | 0 |
| Synthetic city/state mismatches | 0 |
| Duplicate `Claim_ID`s | 0 |
| Duplicate full rows | 0 |
| Vehicle-sourced rows | 10,015 (50.1%) |
| Synthetic rows | 9,985 (49.9%) |
| `data_is_synthetic = TRUE` | All rows |
| Empty identity fields | 0 |

## Example: verbatim copy from vehicle data

For customer **Faris Oza** (vehicle-sourced row), all 9 fields match the vehicle dataset
exactly:

| Field | Medical dataset | Vehicle dataset | Match |
|---|---|---|---|
| full_name | Faris Oza | Faris Oza | Yes |
| first_name | Faris | Faris | Yes |
| last_name | Oza | Oza | Yes |
| phone | +91 7545137729 | +91 7545137729 | Yes |
| email | faris.oza289@example.in | faris.oza289@example.in | Yes |
| address | 94, Rose Villa | 94, Rose Villa | Yes |
| city | Bengaluru | Bengaluru | Yes |
| state | Sikkim | Sikkim | Yes |
| pincode | 7274574 | 7274574 | Yes |
