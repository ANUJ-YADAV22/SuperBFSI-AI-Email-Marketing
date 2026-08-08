"""
data/load_bank_marketing.py
============================
Transforms the UCI Bank Marketing Dataset into the training format
used by our behaviour_predictor.py Random Forest model.

UCI Dataset → Our Project Column Mapping:
──────────────────────────────────────────────────────────────────
UCI Column          Our Column              How
──────────────────────────────────────────────────────────────────
age                 age                     Direct
job                 income                  Job → income lookup table
education           engagement              Education level → low/medium/high
pdays               last_interaction_days   999 (never) → 45 days
housing + loan      purchase_history        loan=yes → personal_loan in history
poutcome            purchase_history        success → add to history
age + job           best_product            Rule-based product mapping
day_of_week         best_tone               Thu/Tue→Friendly, Fri/Mon→Urgent
month               best_time_to_send       Mar/Dec→Morning, May/Jul→Evening
y + poutcome + age  conversion_score        Real outcome + adjustments
──────────────────────────────────────────────────────────────────

Why this matters for your project:
  Before: Model trained on 500 SYNTHETIC samples (we made them up)
  After : Model trained on 41,188 REAL banking campaign samples
          with real conversion outcomes from actual customers
"""

import os
import numpy as np
import pandas as pd

# ─── Paths ────────────────────────────────────────────────────────────────────
_DIR      = os.path.dirname(os.path.abspath(__file__))
UCI_PATH  = os.path.join(_DIR, "bank-additional-full.csv")
OUT_PATH  = os.path.join(_DIR, "training_data.csv")


# ─── Mapping Tables ───────────────────────────────────────────────────────────

# Job type → estimated monthly income (₹ equivalent for BFSI context)
JOB_INCOME = {
    "management":     95000,
    "entrepreneur":   85000,
    "self-employed":  75000,
    "technician":     60000,
    "admin.":         55000,
    "services":       40000,
    "blue-collar":    38000,
    "retired":        35000,
    "housemaid":      28000,
    "unemployed":     15000,
    "student":        10000,
    "unknown":        45000,
}

# Education level → engagement score (low/medium/high)
EDU_ENGAGEMENT = {
    "university.degree":    "high",
    "professional.course":  "high",
    "high.school":          "medium",
    "basic.9y":             "medium",
    "basic.6y":             "low",
    "basic.4y":             "low",
    "illiterate":           "low",
    "unknown":              "medium",
}

# Last contact month → best send time
MONTH_TO_TIME = {
    "mar": "Morning",   "dec": "Morning",
    "sep": "Morning",   "oct": "Morning",
    "apr": "Afternoon", "jun": "Afternoon",
    "aug": "Afternoon", "nov": "Afternoon",
    "may": "Evening",   "jul": "Evening",
}

# Day of week → email tone
DAY_TO_TONE = {
    "thu": "Friendly",
    "tue": "Friendly",
    "wed": "Professional",
    "fri": "Urgent",
    "mon": "Urgent",
}


# ─── Row-level Transformations ────────────────────────────────────────────────

def _purchase_history(row) -> list:
    """Build purchase history list from UCI loan/housing/poutcome fields."""
    ph = []
    if row["loan"]    == "yes": ph.append("personal_loan")
    if row["housing"] == "yes": ph.append("fd")
    if row["poutcome"] == "success": ph.append("mutual_fund")
    return ph


def _last_interaction_days(pdays: int) -> int:
    """
    UCI uses 999 to mean 'never contacted before'.
    Map 999 → 45 days (cold customer).
    Cap at 60 days max.
    """
    if pdays == 999:
        return 45
    return min(int(pdays), 60)


def _best_product(row) -> str:
    """
    Rule: Predict the most relevant BFSI product based on
    age, job, education and existing loans.
    """
    age = row["age"]
    job = row["job"]
    edu = row["education"]

    if age < 25 or job == "student":
        return "Credit Card"
    if age >= 50 or job == "retired":
        return "Insurance Plan"
    if edu in ("university.degree", "professional.course") or job in ("management", "entrepreneur"):
        return "Investment Plan"
    return "Personal Loan"


def _conversion_score(row) -> float:
    """
    Build a realistic continuous conversion score (0-1) from:
      - y (actual outcome: yes=0.7 base, no=0.3 base)
      - poutcome (previous campaign result)
      - age (young and senior convert better in banking)
      - campaign count (too many contacts = fatigue)
    """
    base = 0.70 if row["y"] == "yes" else 0.30

    if row["poutcome"] == "success":   base += 0.15
    elif row["poutcome"] == "failure": base -= 0.05

    age = row["age"]
    if age < 25 or age > 55:
        base += 0.05

    if row["campaign"] <= 2:   base += 0.05
    elif row["campaign"] > 5:  base -= 0.10

    noise = np.random.uniform(-0.05, 0.05)
    return round(float(np.clip(base + noise, 0.05, 0.95)), 4)


# ─── Main Transform ───────────────────────────────────────────────────────────

def transform(uci_path: str = UCI_PATH, out_path: str = OUT_PATH, seed: int = 42) -> pd.DataFrame:
    """
    Load UCI Bank Marketing CSV → transform → save as training_data.csv.

    Returns the transformed DataFrame.
    """
    np.random.seed(seed)

    print(f"📂 Loading UCI dataset from: {uci_path}")
    df = pd.read_csv(uci_path, sep=";")
    print(f"   {len(df):,} rows, {len(df.columns)} columns")

    rows = []
    for _, row in df.iterrows():
        ph     = _purchase_history(row)
        rows.append({
            # ── Features (model INPUT) ──────────────────────────────────────
            "age":                     int(row["age"]),
            "income":                  JOB_INCOME.get(row["job"], 45000),
            "engagement":              EDU_ENGAGEMENT.get(row["education"], "medium"),
            "last_interaction_days":   _last_interaction_days(int(row["pdays"])),
            "purchase_count":          len(ph),
            "location_tier":           (
                "metro"
                if row["job"] in ("management", "technician", "admin.") and row["age"] < 40
                else "tier2"
            ),
            "purchase_history_encoded": round(min(len(ph) / 5.0, 1.0), 4),

            # ── Labels (model OUTPUT) ───────────────────────────────────────
            "best_product":      _best_product(row),
            "best_tone":         DAY_TO_TONE.get(row["day_of_week"], "Professional"),
            "best_time_to_send": MONTH_TO_TIME.get(row["month"], "Afternoon"),
            "conversion_score":  _conversion_score(row),
        })

    out = pd.DataFrame(rows)
    out.to_csv(out_path, index=False)

    print(f"\n✅ Transformed dataset saved → {out_path}")
    print(f"   Total samples     : {len(out):,}")
    print(f"\n   Product split:")
    for prod, cnt in out["best_product"].value_counts().items():
        print(f"     {prod:<20} {cnt:>6,}  ({cnt/len(out)*100:.1f}%)")
    print(f"\n   Tone split:")
    for tone, cnt in out["best_tone"].value_counts().items():
        print(f"     {tone:<20} {cnt:>6,}  ({cnt/len(out)*100:.1f}%)")
    print(f"\n   Avg conversion score : {out['conversion_score'].mean():.3f}")
    print(f"   High priority (≥0.65): {(out['conversion_score'] >= 0.65).sum():,} customers")

    return out


if __name__ == "__main__":
    # Check if UCI file exists
    if not os.path.exists(UCI_PATH):
        print(f"❌ UCI file not found at: {UCI_PATH}")
        print("   Please copy bank-additional-full.csv into the data/ folder")
        print("   Download from: https://archive.ics.uci.edu/dataset/222/bank+marketing")
    else:
        transform()
