"""Entity model for the synthetic motor-claim corpus.

Everything here is derived from ``data/vehicle/raw/data_synthetic.csv`` — the corpus is a
*view* of the customer sheet, not an independent Faker population. That is what keeps the
generated documents joinable with the CSV on ``customer_id`` / ``full_name`` / ``phone`` /
``email`` so vehicle and medical datasets can be linked later.

Determinism: one seeded ``random.Random`` plus ``hashlib`` (never Python's salted ``hash``),
consumed in a fixed order. Same seed -> byte-identical CSV/JSON output.
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import random
from dataclasses import asdict, dataclass, field
from pathlib import Path

ANCHOR = dt.date(2024, 7, 1)
SEED = 42

# --------------------------------------------------------------------------- #
# Motor plan tiers.  Coverage is the whole point of this corpus: the same incident is
# payable under one tier and rejected under another, so the agent's policy-verification
# step has something real to decide.
# --------------------------------------------------------------------------- #
TIER_BASIC = "Basic"
TIER_EXTENDED = "Extended"
TIER_PREMIUM = "Premium"
TIERS = (TIER_BASIC, TIER_EXTENDED, TIER_PREMIUM)

TIER_SPEC = {
    TIER_BASIC: {
        "label": "Motor Essential (Third Party Only)",
        "tier_rank": 1,
        # Basic is liability-only: no first-party damage cover at all.
        "own_damage": False,
        "theft": False,
        "natural_calamity": False,
        "engine_protect": False,
        "zero_depreciation": False,
        "roadside_assist": False,
        "key_loss": False,
        "passenger_personal_accident": False,
        "ncb_protect": False,
        "consumables": False,
        "tp_limit_inr": 750000,
        "od_limit_inr": 0,
        "deductible_inr": 0,
        "premium_inr": (4800, 7200),
        "add_ons": [],
    },
    TIER_EXTENDED: {
        "label": "Motor Secure (Third Party + Own Damage)",
        "tier_rank": 2,
        "own_damage": True,
        "theft": True,
        "natural_calamity": True,
        "engine_protect": False,       # water ingress still excluded
        "zero_depreciation": False,    # depreciation applies
        "roadside_assist": True,
        "key_loss": False,
        "passenger_personal_accident": False,
        "ncb_protect": False,
        "consumables": False,
        "tp_limit_inr": 750000,
        "od_limit_inr": 750000,
        "deductible_inr": 2500,
        "premium_inr": (11000, 16500),
        "add_ons": ["24x7 Roadside Assistance"],
    },
    TIER_PREMIUM: {
        "label": "Motor Complete (Comprehensive + Add-ons)",
        "tier_rank": 3,
        "own_damage": True,
        "theft": True,
        "natural_calamity": True,
        "engine_protect": True,
        "zero_depreciation": True,
        "roadside_assist": True,
        "key_loss": True,
        "passenger_personal_accident": True,
        "ncb_protect": True,
        "consumables": True,
        "tp_limit_inr": 1500000,
        "od_limit_inr": 1500000,
        "deductible_inr": 1000,
        "premium_inr": (21000, 33000),
        "add_ons": [
            "Zero Depreciation",
            "Engine Protect",
            "24x7 Roadside Assistance",
            "Key Loss",
            "NCB Protect",
            "Passenger Personal Accident Cover",
            "Consumables Cover",
        ],
    },
}

# --------------------------------------------------------------------------- #
# Claim scenarios.  ``requires`` is the set of tier capabilities the incident needs; if the
# policyholder's tier lacks any of them the claim is not payable under that plan.
# --------------------------------------------------------------------------- #
SCENARIOS = [
    {
        "code": "REAR_END_OD",
        "label": "Rear-end collision — own damage",
        "cause": "Own damage (collision)",
        "requires": ["own_damage"],
        "incident": "rear_end_collision",
        "third_party": True,
        "est_range": (18000, 62000),
    },
    {
        "code": "THEFT_VEHICLE",
        "label": "Total loss — vehicle theft",
        "cause": "Theft",
        "requires": ["theft"],
        "incident": "theft",
        "third_party": False,
        "est_range": (180000, 460000),
    },
    {
        "code": "HAIL_DENT",
        "label": "Hailstorm denting — own damage",
        "cause": "Natural calamity (hailstorm)",
        "requires": ["natural_calamity"],
        "incident": "hail",
        "third_party": False,
        "est_range": (22000, 70000),
    },
    {
        "code": "WATER_INGRESS",
        "label": "Water ingress / engine flood damage",
        "cause": "Water ingress (engine)",
        "requires": ["engine_protect"],
        "incident": "water_ingress",
        "third_party": False,
        "est_range": (45000, 160000),
    },
    {
        "code": "OWN_DAMAGE_SKID",
        "label": "Single-vehicle skid — own damage",
        "cause": "Own damage (collision)",
        "requires": ["own_damage"],
        "incident": "single_vehicle",
        "third_party": False,
        "est_range": (25000, 88000),
    },
    {
        "code": "TP_BODILY_INJURY",
        "label": "Third-party bodily injury liability",
        "cause": "Third-party liability",
        "requires": [],
        "incident": "rear_end_collision",
        "third_party": True,
        "est_range": (75000, 480000),
    },
    {
        "code": "KEY_LOST_THEFT",
        "label": "Theft with keys lost (key replacement)",
        "cause": "Theft (keys lost)",
        "requires": ["theft", "key_loss"],
        "incident": "theft",
        "third_party": False,
        "est_range": (60000, 140000),
    },
    {
        "code": "PASSENGER_INJURY",
        "label": "Passenger personal accident claim",
        "cause": "Personal accident (passenger)",
        "requires": ["passenger_personal_accident"],
        "incident": "rear_end_collision",
        "third_party": True,
        "est_range": (100000, 500000),
    },
]

CLAIM_STATUS = {
    "COVERED_SETTLED": "Closed — settled",
    "COVERED_OPEN": "Open — under review",
    "COVERED_DENIED_EXCLUSION": "Closed — denied (exclusion)",
    "NOT_COVERED_REJECTED": "Closed — rejected (not covered)",
}


def coverage_verdict(tier: str, scenario: dict) -> str:
    """Ground-truth coverage decision: COVERED / NOT_COVERED / PARTIAL."""
    spec = TIER_SPEC[tier]
    needs = scenario["requires"]
    if not needs:
        return "COVERED"  # third-party liability — every tier carries it
    if all(spec.get(cap) for cap in needs):
        return "COVERED"
    if any(spec.get(cap) for cap in needs):
        return "PARTIAL"  # primary cover present, an add-on is missing
    return "NOT_COVERED"


def status_for(verdict: str, rng: random.Random) -> str:
    if verdict == "COVERED":
        return "COVERED_SETTLED" if rng.random() < 0.72 else "COVERED_OPEN"
    if verdict == "PARTIAL":
        return "COVERED_DENIED_EXCLUSION"
    return "NOT_COVERED_REJECTED"


# --------------------------------------------------------------------------- #
# Vehicle catalogue (Indian market, INR)
# --------------------------------------------------------------------------- #
VEHICLE_CATALOGUE = [
    ("Maruti", "Swift VXi", "Hatchback", 1150000),
    ("Maruti", "Baleno Zeta", "Hatchback", 980000),
    ("Hyundai", "i20 Sportz", "Hatchback", 1090000),
    ("Tata", "Nexon XZ+", "Compact SUV", 1480000),
    ("Mahindra", "XUV700 AX5", "SUV", 2450000),
    ("Toyota", "Innova Crysta GX", "MUV", 2850000),
    ("Honda", "City VX", "Sedan", 1620000),
    ("Kia", "Seltos HTK+", "Compact SUV", 1560000),
    ("Tata", "Nexon EV Prime", "Electric SUV", 1520000),
    ("MG", "Hector Sharp", "SUV", 2210000),
    ("Renault", "Kwid Zen", "Hatchback", 620000),
    ("Tata", "Altroz XM", "Hatchback", 890000),
    ("Skoda", "Slavia Classic", "Sedan", 1740000),
    ("Volkswagen", "Taigun Trendline", "Compact SUV", 1680000),
    ("Mahindra", "Thar LX", "Off-road SUV", 1980000),
    ("Hyundai", "Creta SX", "Compact SUV", 1750000),
]
FUEL = ("Petrol", "Diesel", "Petrol", "CNG", "Electric")
COLOURS = ("White", "Silver", "Black", "Grey", "Red", "Blue")

MAKE_CITY = {
    "Andhra Pradesh": ("Visakhapatnam", "Vijayawada"),
    "Assam": ("Guwahati", "Dibrugarh"),
    "Bihar": ("Patna", "Gaya"),
    "Chandigarh": ("Chandigarh", "Mohali"),
    "Delhi": ("New Delhi", "Dwarka"),
    "Goa": ("Panaji", "Margao"),
    "Gujarat": ("Ahmedabad", "Surat"),
    "Haryana": ("Gurugram", "Faridabad"),
    "Himachal Pradesh": ("Shimla", "Mandi"),
    "Jharkhand": ("Ranchi", "Jamshedpur"),
    "Karnataka": ("Bengaluru", "Mysuru"),
    "Kerala": ("Kochi", "Thiruvananthapuram"),
    "Madhya Pradesh": ("Indore", "Bhopal"),
    "Maharashtra": ("Pune", "Mumbai"),
    "Manipur": ("Imphal", "Thoubal"),
    "Meghalaya": ("Shillong", "Tura"),
    "Mizoram": ("Aizawl", "Lunglei"),
    "Nagaland": ("Kohima", "Dimapur"),
    "Odisha": ("Bhubaneswar", "Cuttack"),
    "Puducherry": ("Puducherry", "Karaikal"),
    "Rajasthan": ("Jaipur", "Jodhpur"),
    "Tamil Nadu": ("Chennai", "Coimbatore"),
    "Telangana": ("Hyderabad", "Warangal"),
    "Tripura": ("Agartala", "Udaipur"),
    "Uttar Pradesh": ("Noida", "Lucknow"),
    "Uttarakhand": ("Dehradun", "Haridwar"),
    "West Bengal": ("Kolkata", "Howrah"),
    "Dadra and Nagar Haveli": ("Silvassa",),
    "Daman and Diu": ("Daman",),
    "Andaman and Nicobar Islands": ("Port Blair",),
    "Lakshadweep": ("Kavaratti",),
}


# --------------------------------------------------------------------------- #
# Dataclasses
# --------------------------------------------------------------------------- #
@dataclass
class Customer:
    customer_id: str
    full_name: str
    first_name: str
    last_name: str
    gender: str
    age: int
    date_of_birth: str
    phone: str
    email: str
    address: str
    city: str
    state: str
    pincode: str
    occupation: str
    income_level: int
    education_level: str
    marital_status: str
    credit_score: int
    driving_record: str
    previous_claims: int
    ncb_percent: int
    plan_tier: str
    policy_number: str
    vehicle_make: str
    vehicle_model: str
    vehicle_variant: str
    vehicle_fuel: str
    vehicle_colour: str
    vehicle_year: int
    vehicle_registered_on: str
    registration_number: str
    engine_number: str
    chassis_number: str
    idv_inr: int
    sum_insured_inr: int
    premium_inr: int
    deductible_inr: int
    tp_limit_inr: int
    od_limit_inr: int
    policy_start: str
    policy_end: str
    add_ons: str
    policy_status: str = "Active"
    is_fake_data: bool = True

    @property
    def holder_id(self) -> str:
        return f"PH-{self.customer_id}"


@dataclass
class Claim:
    claim_id: str
    customer_id: str
    policy_number: str
    plan_tier: str
    scenario_code: str
    scenario_label: str
    incident: str
    cause_of_loss: str
    incident_date: str
    reported_date: str
    location: str
    coverage_verdict: str
    claim_status: str
    third_party_involved: bool
    third_party_name: str
    third_party_vehicle: str
    third_party_registration: str
    police_fir_number: str
    police_station: str
    surveyor_name: str
    surveyor_report_no: str
    garage_name: str
    garage_invoice_no: str
    estimated_repair_inr: int
    claimed_amount_inr: int
    settled_amount_inr: int
    deductible_inr: int
    documents_on_file: str
    missing_documents: str
    has_tampered_document: bool
    has_duplicate_document: bool
    notes: str
    is_fake_data: bool = True


@dataclass
class Corpus:
    meta: dict
    customers: list[Customer] = field(default_factory=list)
    claims: list[Claim] = field(default_factory=list)


# --------------------------------------------------------------------------- #
# Deterministic helpers
# --------------------------------------------------------------------------- #
def stable_rng(*parts: object) -> random.Random:
    """A per-entity RNG seeded by a stable hash — independent of iteration order."""
    key = "|".join(str(p) for p in parts)
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
    return random.Random(int(digest[:16], 16))


def _indian_phone(rng: random.Random) -> str:
    return f"+91 {rng.randint(70, 99)}{rng.randint(100, 999)}{rng.randint(10000, 99999)}"


def _indian_plate(rng: random.Random, state: str) -> str:
    """Format-shaped but deliberately unallocated registration (e.g. KA 01 AB 1234)."""
    letters = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    code = "".join(rng.choice(letters) for _ in range(2))
    return f"{code} {rng.randint(1, 49):02d} {''.join(rng.choice(letters) for _ in range(2))} {rng.randint(1000, 9999)}"


def _dummy_pan(rng: random.Random) -> str:
    """PAN-shaped (AAAAA9999A) but starting with the reserved 'TEST' block."""
    letters = "ABCDEFGHIJKLMNPQRSTUVWXYZ"
    return "TEST" + "".join(rng.choice(letters) for _ in range(1)) + str(rng.randint(100000000, 999999999))[:6] + rng.choice(letters)


def _aadhaar_shape(rng: random.Random) -> str:
    """Aadhaar-shaped (12 digits) in the reserved demo range 9999 99XX XXXX — never a real Aadhaar."""
    return f"9999 9{rng.randint(10, 99)} {rng.randint(1000, 9999)} {rng.randint(1000, 9999)}"


def _ncb(previous_claims: int, rng: random.Random) -> int:
    return max(0, min(50, 50 - previous_claims * 25 + rng.choice([0, 0, 5])))


LOCALITIES = (
    "Green Park", "Rose Villa", "Sunrise Residency", "Palm Grove", "Lake View Apartments",
    "MG Road Enclave", "Sector 21", "Model Town", "Gulmohar Colony", "Silver Oak Residency",
    "Krishna Enclave", "Shanti Nagar", "Tulsi Vihar", "Maple Heights", "Orchid Towers",
    "Vasanti Apartments", "Ganesh Colony", "Rajaji Nagar", "Lakeside Homes", "Park Avenue",
)


def _dob_for(age: int, rng: random.Random) -> str:
    """A date of birth consistent with ``age`` at the corpus anchor date."""
    return dt.date(ANCHOR.year - int(age), rng.randint(1, 12), rng.randint(1, 28)).isoformat()


def _addr(rng: random.Random) -> str:
    """Street portion only — city/pincode/state are separate fields, so documents can compose
    a full address without repeating the locality."""
    return f"{rng.randint(1, 240)}, {rng.choice(LOCALITIES)}"


# --------------------------------------------------------------------------- #
# Build
# --------------------------------------------------------------------------- #
def _tier_for_index(i: int) -> str:
    """Deterministic, balanced round-robin so each tier has an equal claim share."""
    return TIERS[i % len(TIERS)]


def build_customers(source_csv: Path, count: int = 60) -> list[Customer]:
    """Read the enriched customer sheet and project ``count`` rows into motor-policy customers."""
    with open(source_csv, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        raise ValueError(f"no rows in {source_csv}")

    customers: list[Customer] = []
    for i, row in enumerate(rows[:count]):
        rng = stable_rng("customer", row["customer_id"])

        gender = row["gender"].strip()
        first = row["first_name"].strip()
        last = row["last_name"].strip()
        full = row["full_name"].strip()

        state = row["state"].strip()
        city_pool = MAKE_CITY.get(state, ("Bengaluru",))
        city = rng.choice(city_pool)
        pincode = f"{rng.randint(11, 85)}{rng.randint(100, 999)}{rng.randint(10, 99)}"

        tier = _tier_for_index(i)
        spec = TIER_SPEC[tier]

        make, model, body, ex_showroom = rng.choice(VEHICLE_CATALOGUE)
        year = rng.randint(2015, 2023)
        # Depreciate the ex-showroom value a flat ~9%/yr to the current IDV.
        idv = int(ex_showroom * (0.91 ** (2024 - year)))
        idv = int(round(idv, -4))
        sum_insured = min(idv, spec["od_limit_inr"]) if spec["od_limit_inr"] else idv
        premium = int(round(rng.uniform(*spec["premium_inr"]), -2))
        previous_claims = int(row["previous_claims_history"])

        start = ANCHOR - dt.timedelta(days=rng.randint(30, 300))
        end = start + dt.timedelta(days=365)

        customers.append(
            Customer(
                customer_id=row["customer_id"].strip(),
                full_name=full,
                first_name=first,
                last_name=last,
                gender=gender,
                age=int(row["age"]),
                date_of_birth=_dob_for(int(row["age"]), rng),
                phone=row["phone"].strip(),
                email=row["email"].strip(),
                address=_addr(rng),
                city=city,
                state=state,
                pincode=pincode,
                occupation=row["occupation"].strip(),
                income_level=int(row["income_level"]),
                education_level=row["education_level"].strip(),
                marital_status=row["marital_status"].strip(),
                credit_score=int(row["credit_score"]),
                driving_record=row["driving_record"].strip(),
                previous_claims=previous_claims,
                ncb_percent=_ncb(previous_claims, rng),
                plan_tier=tier,
                policy_number=f"MOT-{ANCHOR.year}-{i + 1:05d}{int(row['customer_id']) % 1000:03d}",
                vehicle_make=make,
                vehicle_model=model,
                vehicle_variant=body,
                vehicle_fuel=rng.choice(FUEL),
                vehicle_colour=rng.choice(COLOURS),
                vehicle_year=year,
                vehicle_registered_on=f"{rng.randint(1, 28):02d}-{rng.randint(1, 12):02d}-{year}",
                registration_number=_indian_plate(rng, state),
                engine_number=f"{rng.choice('ABCDEFGHJKLMNPQRSTUVWXYZ')}{rng.choice('ABCDEFGHJKLMNPQRSTUVWXYZ')}{rng.randint(10, 99)} {rng.randint(10000, 99999)}",
                chassis_number=f"MA{rng.randint(3, 9)}{rng.choice('ABCDEFGHJKLMNPQRSTUVWXYZ')}{rng.randint(100000, 999999)}",
                idv_inr=idv,
                sum_insured_inr=sum_insured,
                premium_inr=premium,
                deductible_inr=spec["deductible_inr"],
                tp_limit_inr=spec["tp_limit_inr"],
                od_limit_inr=spec["od_limit_inr"],
                policy_start=start.isoformat(),
                policy_end=end.isoformat(),
                add_ons="; ".join(spec["add_ons"]) if spec["add_ons"] else "None",
            )
        )
    return customers


CLAIM_DOC_SET = {
    "COVERED_SETTLED": [
        "policy_declarations", "policy_wording", "id_card", "driving_licence", "rc_book",
        "fnol", "claim_form", "police_report", "estimate", "garage_invoice", "survey_report",
        "damage_photos", "settlement_letter",
    ],
    "COVERED_OPEN": [
        "policy_declarations", "id_card", "rc_book", "fnol", "claim_form", "estimate",
        "survey_report", "damage_photos",
    ],
    "COVERED_DENIED_EXCLUSION": [
        "policy_declarations", "id_card", "fnol", "claim_form", "police_report", "estimate",
        "garage_invoice", "denial_letter",
    ],
    "NOT_COVERED_REJECTED": [
        "policy_declarations", "id_card", "fnol", "claim_form", "estimate", "denial_letter",
    ],
}

MISSING_DOC_POOL = ["garage_invoice", "police_report", "survey_report", "driving_licence", "damage_photos"]


def build_claims(customers: list[Customer]) -> list[Claim]:
    """One claim per customer, cycling scenarios so every tier/scenario pair is exercised."""
    claims: list[Claim] = []
    for i, c in enumerate(customers):
        rng = stable_rng("claim", c.customer_id, i)
        scenario = SCENARIOS[i % len(SCENARIOS)]
        verdict = coverage_verdict(c.plan_tier, scenario)
        status = status_for(verdict, rng)

        dol = dt.date.fromisoformat(c.policy_start) + dt.timedelta(days=rng.randint(20, 320))
        reported = dol + dt.timedelta(days=rng.randint(0, 12))

        lo, hi = scenario["est_range"]
        estimate = int(round(rng.uniform(lo, hi), -3))
        deductible = c.deductible_inr

        if verdict == "COVERED" and scenario["requires"] == []:
            # third-party liability: the insured pays nothing out of pocket
            claimed = estimate
            settled = estimate if status == "COVERED_SETTLED" else 0
        elif verdict == "COVERED":
            claimed = estimate
            settled = max(0, estimate - deductible) if status == "COVERED_SETTLED" else 0
            if c.plan_tier == TIER_PREMIUM:
                settled = estimate if status == "COVERED_SETTLED" else 0
        else:
            claimed = estimate
            settled = 0

        third_party = scenario["third_party"]
        tp_name = ""
        tp_vehicle = ""
        tp_reg = ""
        if third_party:
            tp_name = f"{rng.choice(('Suresh', 'Anita', 'Rakesh', 'Fatima', 'Vikram', 'Deepa', 'Imran', 'Neha'))} {rng.choice(('Kumar', 'Sharma', 'Singh', 'Reddy', 'Patel', 'Nair', 'Rao', 'Das'))}"
            tp_vehicle = f"{rng.choice(('Maruti', 'Hyundai', 'Tata', 'Honda', 'Mahindra'))} {rng.choice(('Swift', 'i10', 'Punch', 'City', 'Kwid'))}"
            tp_reg = _indian_plate(rng, c.state)

        # Anomaly injection: a fifth of claims carry a tampered or duplicated document.
        tampered = rng.random() < 0.20
        duplicate = rng.random() < 0.15

        docs = list(CLAIM_DOC_SET[status])
        missing = ""
        if status in ("COVERED_OPEN", "NOT_COVERED_REJECTED") and rng.random() < 0.45:
            missing = rng.choice(MISSING_DOC_POOL)

        notes = []
        if verdict == "NOT_COVERED":
            missing_caps = [cap for cap in scenario["requires"] if not TIER_SPEC[c.plan_tier].get(cap)]
            notes.append(f"Not payable under {c.plan_tier} plan — missing cover: {', '.join(missing_caps)}")
        if verdict == "PARTIAL":
            notes.append(f"Primary cover applies but add-on missing under {c.plan_tier} plan")
        if tampered:
            notes.append("Tampered document injected: amount altered in a duplicate of the estimate")
        if duplicate:
            notes.append("Duplicate document injected: same garage invoice submitted twice")

        claims.append(
            Claim(
                claim_id=f"CLM-2024-{i + 1:05d}",
                customer_id=c.customer_id,
                policy_number=c.policy_number,
                plan_tier=c.plan_tier,
                scenario_code=scenario["code"],
                scenario_label=scenario["label"],
                incident=scenario["incident"],
                cause_of_loss=scenario["cause"],
                incident_date=dol.isoformat(),
                reported_date=reported.isoformat(),
                location=f"{rng.choice(('MG Road', 'Sector 18 junction', 'NH-48 bypass', 'Park Street crossing', 'Link Road', 'Ring Road junction', 'Airport approach road'))}, {c.city}",
                coverage_verdict=verdict,
                claim_status=status,
                third_party_involved=third_party,
                third_party_name=tp_name,
                third_party_vehicle=tp_vehicle,
                third_party_registration=tp_reg,
                police_fir_number=f"FIR-{dol.year}-{rng.randint(10000, 99999)}",
                police_station=f"{c.city} City Traffic Police Station",
                surveyor_name=f"{rng.choice(('Rajesh', 'Nisha', 'Ganesh', 'Kavita', 'Arun'))} {rng.choice(('Menon', 'Iyer', 'Kulkarni', 'Bose', 'Gill'))}",
                surveyor_report_no=f"SR-{ANCHOR.year}-{rng.randint(10000, 99999)}",
                garage_name=f"{rng.choice(('Sri', 'Anand', 'Bharat', 'Metro', 'Auto'))} {rng.choice(('Auto Works', 'Motors', 'Car Care', 'Garage', 'Service Centre'))}, {c.city}",
                garage_invoice_no=f"INV-{rng.randint(100000, 999999)}",
                estimated_repair_inr=estimate,
                claimed_amount_inr=claimed,
                settled_amount_inr=settled,
                deductible_inr=deductible,
                documents_on_file=";".join(docs),
                missing_documents=missing,
                has_tampered_document=tampered,
                has_duplicate_document=duplicate,
                notes=" | ".join(notes),
            )
        )
    return claims


def build_corpus(source_csv: Path, count: int = 60) -> Corpus:
    customers = build_customers(source_csv, count)
    claims = build_claims(customers)
    return Corpus(
        meta={
            "generator": "data/vehicle/motor_corpus/build.py",
            "marker": "SYNTHETIC TEST DATA — NOT A REAL INSURANCE RECORD",
            "source_csv": source_csv.name,
            "seed": SEED,
            "anchor_date": ANCHOR.isoformat(),
            "currency": "INR",
            "region": "India",
            "tiers": list(TIERS),
            "scenarios": [s["code"] for s in SCENARIOS],
            "counts": {"customers": len(customers), "claims": len(claims)},
        },
        customers=customers,
        claims=claims,
    )


CUSTOMER_COLUMNS = list(Customer.__dataclass_fields__.keys())
CLAIM_COLUMNS = list(Claim.__dataclass_fields__.keys())


def write_csvs(corpus: Corpus, out_dir: Path) -> tuple[Path, Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    cust_path = out_dir / "motor_customers.csv"
    claim_path = out_dir / "motor_claims.csv"

    with open(cust_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=CUSTOMER_COLUMNS)
        w.writeheader()
        for c in corpus.customers:
            w.writerow(asdict(c))

    with open(claim_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=CLAIM_COLUMNS)
        w.writeheader()
        for c in corpus.claims:
            w.writerow(asdict(c))

    import json
    meta_path = out_dir / "corpus_meta.json"
    meta_path.write_text(json.dumps(corpus.meta, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return cust_path, claim_path, meta_path


__all__ = [
    "ANCHOR", "SEED", "TIERS", "TIER_SPEC", "TIER_BASIC", "TIER_EXTENDED", "TIER_PREMIUM",
    "SCENARIOS", "coverage_verdict", "build_corpus", "write_csvs", "Corpus", "Customer", "Claim",
    "stable_rng", "CUSTOMER_COLUMNS", "CLAIM_COLUMNS",
]
