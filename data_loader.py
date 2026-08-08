"""
data_loader.py  –  Stage 2: Bulk customer loading from JSON or CSV.

Supported formats:
  • .json  – array of customer objects
  • .csv   – one row per customer (header row required)

Required fields (at minimum):  email
Optional but recommended:      name, age, location, income,
                                engagement, purchase_history,
                                product_interest, last_interaction_days
"""

import json
import csv
import os
import pandas as pd


REQUIRED_FIELDS = ["email"]

OPTIONAL_DEFAULTS = {
    "name": "Valued Customer",
    "age": 35,
    "location": "India",
    "income": 50000,
    "engagement": "medium",
    "purchase_history": [],
    "product_interest": "General",
    "last_interaction_days": 30,
}


# ─────────────────────────────────────────
# VALIDATION
# ─────────────────────────────────────────
def _validate_and_fill(customer: dict, index: int) -> dict:
    """Validates a single customer record and fills missing optional fields."""
    for field in REQUIRED_FIELDS:
        if field not in customer or not customer[field]:
            raise ValueError(f"Row {index}: Missing required field '{field}'")

    # Fill missing optional fields with defaults
    for field, default in OPTIONAL_DEFAULTS.items():
        if field not in customer or customer[field] in (None, "", []):
            customer[field] = default

    # Normalise types
    customer["age"] = int(customer["age"])
    customer["income"] = float(str(customer["income"]).replace(",", ""))
    customer["last_interaction_days"] = int(customer["last_interaction_days"])
    customer["engagement"] = str(customer["engagement"]).lower()

    # Normalise purchase_history to a list
    ph = customer.get("purchase_history", [])
    if isinstance(ph, str):
        customer["purchase_history"] = [p.strip() for p in ph.split(",") if p.strip()]
    else:
        customer["purchase_history"] = list(ph)

    return customer


# ─────────────────────────────────────────
# JSON LOADER
# ─────────────────────────────────────────
def load_from_json(filepath: str) -> list[dict]:
    """Load customers from a JSON file (array of objects)."""
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"JSON file not found: {filepath}")

    with open(filepath, "r", encoding="utf-8") as f:
        raw = json.load(f)

    if not isinstance(raw, list):
        raise ValueError("JSON file must contain an array of customer objects at the top level.")

    customers = []
    errors = []

    for i, record in enumerate(raw):
        try:
            customers.append(_validate_and_fill(record, i + 1))
        except ValueError as e:
            errors.append(str(e))

    if errors:
        print(f"⚠️  Skipped {len(errors)} invalid records:")
        for err in errors:
            print(f"   • {err}")

    print(f"✅ Loaded {len(customers)} customers from JSON")
    return customers


# ─────────────────────────────────────────
# CSV LOADER
# ─────────────────────────────────────────
def load_from_csv(filepath: str) -> list[dict]:
    """Load customers from a CSV file."""
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"CSV file not found: {filepath}")

    df = pd.read_csv(filepath, dtype=str)
    df.columns = [c.strip().lower() for c in df.columns]      # normalise headers

    raw_records = df.where(pd.notnull(df), None).to_dict(orient="records")

    customers = []
    errors = []

    for i, record in enumerate(raw_records):
        # Remove NaN / None keys with empty strings
        clean = {k: ("" if v is None else v) for k, v in record.items()}
        try:
            customers.append(_validate_and_fill(clean, i + 1))
        except ValueError as e:
            errors.append(str(e))

    if errors:
        print(f"⚠️  Skipped {len(errors)} invalid records:")
        for err in errors:
            print(f"   • {err}")

    print(f"✅ Loaded {len(customers)} customers from CSV")
    return customers


# ─────────────────────────────────────────
# AUTO-DETECT LOADER (main entry point)
# ─────────────────────────────────────────
def load_customers(filepath: str) -> list[dict]:
    """
    Auto-detect file format from extension and load customers.
    Supports .json and .csv
    """
    ext = os.path.splitext(filepath)[1].lower()

    if ext == ".json":
        return load_from_json(filepath)
    elif ext == ".csv":
        return load_from_csv(filepath)
    else:
        raise ValueError(f"Unsupported file format: '{ext}'. Use .json or .csv")


# ─────────────────────────────────────────
# SUMMARY HELPER
# ─────────────────────────────────────────
def summarise_customers(customers: list[dict]) -> dict:
    """Returns a quick summary dict of the loaded dataset."""
    if not customers:
        return {}

    ages = [c["age"] for c in customers]
    incomes = [c["income"] for c in customers]
    engagements = [c["engagement"] for c in customers]
    products = [c["product_interest"] for c in customers]

    from collections import Counter

    return {
        "total": len(customers),
        "avg_age": round(sum(ages) / len(ages), 1),
        "avg_income": round(sum(incomes) / len(incomes), 0),
        "engagement_distribution": dict(Counter(engagements)),
        "top_product_interests": dict(Counter(products).most_common(5)),
        "locations": list({c["location"] for c in customers}),
    }
