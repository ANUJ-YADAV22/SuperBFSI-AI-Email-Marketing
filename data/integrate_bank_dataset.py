"""
data/integrate_bank_dataset.py
================================
Integrates the UCI Bank Marketing Dataset into the SuperBFSI project.

What this script does:
  1. Reads the raw bank-full.csv (45,211 real banking customers)
  2. Maps every UCI column to the features our ML model understands
  3. Derives labels: best_product, best_tone, best_time, conversion_score
  4. Saves the final training_data.csv (replaces the synthetic 500-row file)
  5. Retrains the behaviour predictor model on the real data

Column Mapping:
  UCI Column          →  Our Feature
  ─────────────────────────────────────────────────────
  age                 →  age                  (direct)
  balance             →  income               (yearly balance as income proxy)
  pdays               →  last_interaction_days (days since last contacted)
  previous            →  purchase_count        (previous contacts = engagement history)
  housing + loan      →  purchase_history_encoded
  poutcome            →  engagement           (success=high, other=medium, unknown/failure=low)
  job                 →  location_tier        (management/admin=metro, technician=tier2, else=tier3)
  y (yes/no)          →  conversion_score     (yes=0.8+, no=0.2-)

Label Derivation:
  best_product   → from age + balance + loan/housing history
  best_tone      → from poutcome (engagement) + pdays (recency)
  best_time      → from job type (work schedule proxy)
  conversion_score → from y + duration + balance (weighted scoring)

Run:
    python data/integrate_bank_dataset.py --input path/to/bank-full.csv
"""

import argparse
import os
import sys
import numpy as np
import pandas as pd

# ── Paths ──────────────────────────────────────────────────────────────────────
DATA_DIR    = os.path.dirname(os.path.abspath(__file__))
OUTPUT_PATH = os.path.join(DATA_DIR, "training_data.csv")


# ══════════════════════════════════════════════════════════════════════════════
# MAPPING FUNCTIONS
# ══════════════════════════════════════════════════════════════════════════════

def map_income(balance: float) -> float:
    """
    UCI has 'balance' (yearly bank balance in euros).
    We convert it to a monthly income proxy in INR.
    Balance range: -8019 to 102127 euros
    Mapped to: ₹10,000 to ₹2,00,000/month
    """
    balance = max(balance, 0)  # floor at 0
    # Normalize to 0-1
    normalized = min(balance / 10000, 1.0)
    # Map to Indian income range
    return round(10000 + normalized * 190000, 0)


def map_engagement(poutcome: str) -> str:
    """
    UCI 'poutcome' = outcome of PREVIOUS marketing campaign.
    success → high engagement (they responded before)
    other   → medium engagement
    failure / unknown → low engagement
    """
    mapping = {
        "success": "high",
        "other":   "medium",
        "failure": "low",
        "unknown": "low",
    }
    return mapping.get(poutcome, "medium")


def map_last_interaction(pdays: int) -> int:
    """
    UCI 'pdays' = days since last contacted (-1 = never contacted).
    -1 → 90 days (treat as cold/never)
    """
    return 90 if pdays == -1 else max(0, int(pdays))


def map_purchase_count(previous: int) -> int:
    """
    UCI 'previous' = number of contacts before this campaign.
    Direct proxy for purchase/interaction count.
    """
    return min(int(previous), 6)


def map_purchase_history_encoded(housing: str, loan: str) -> float:
    """
    Encode existing products as a ratio.
    housing=yes + loan=yes → 2 products → 2/5 = 0.4
    """
    count = (1 if housing == "yes" else 0) + (1 if loan == "yes" else 0)
    return round(count / 5.0, 4)


def map_location_tier(job: str) -> str:
    """
    Use job type as a location tier proxy:
    management / admin / entrepreneur → metro (professional jobs)
    technician / services / self-employed → tier2
    blue-collar / housemaid / unemployed / student → tier3
    """
    metro = {"management", "admin.", "entrepreneur"}
    tier2 = {"technician", "services", "self-employed", "retired"}
    if job in metro:
        return "metro"
    if job in tier2:
        return "tier2"
    return "tier3"


def derive_best_product(row: pd.Series) -> str:
    """
    Derive best product recommendation from customer profile.
    Rules based on age, balance, and existing products.
    """
    age     = row["age"]
    balance = row["balance"]
    housing = row["housing"]
    loan    = row["loan"]
    job     = row["job"]

    # Student / young with no products → Credit Card (build credit history)
    if age < 25 or job == "student":
        return "Credit Card"

    # Already has personal loan + young → Credit Card upgrade
    if loan == "yes" and age < 30:
        return "Credit Card"

    # Retired / older / high balance → Insurance (wealth protection)
    if age >= 50 or job == "retired":
        return "Insurance Plan"

    # Has housing loan + middle income → Personal Loan (consolidation)
    if housing == "yes" and balance < 2000:
        return "Personal Loan"

    # High balance + working age → Investment Plan
    if balance >= 2000 and 30 <= age < 50:
        return "Investment Plan"

    # Default for young working age
    if age < 35:
        return "Personal Loan"

    return "Investment Plan"


def derive_best_tone(poutcome: str, pdays: int, campaign: int) -> str:
    """
    Derive email tone from engagement history and recency.
    """
    if poutcome == "success":
        return "Friendly"      # Already responded positively before
    if pdays == -1 or pdays > 60 or campaign > 3:
        return "Urgent"        # Cold or over-contacted → create urgency
    return "Professional"      # Warm, currently in campaign


def derive_best_time(job: str, age: int) -> str:
    """
    Derive best send time from job type (work schedule proxy).
    """
    morning_jobs  = {"management", "admin.", "entrepreneur", "self-employed"}
    evening_jobs  = {"student", "unemployed", "housemaid"}
    if job in morning_jobs:
        return "Morning"
    if job in evening_jobs or age < 25:
        return "Evening"
    return "Afternoon"


def derive_conversion_score(row: pd.Series) -> float:
    """
    Derive a continuous conversion score (0–1) from:
      - y (actual subscription outcome) → biggest weight
      - duration (call duration → interest level)
      - balance (financial capacity)
      - poutcome (previous campaign success)
      - campaign (number of contacts needed)
    """
    score = 0.0

    # Actual outcome (40% weight)
    if row["y"] == "yes":
        score += 0.40
    else:
        score += 0.05

    # Call duration proxy for interest (25% weight)
    # duration > 300s = very interested, < 60s = not interested
    duration = float(row.get("duration", 0))
    score += 0.25 * min(duration / 600, 1.0)

    # Previous campaign success (20% weight)
    poutcome_map = {"success": 0.20, "other": 0.10, "failure": 0.05, "unknown": 0.02}
    score += poutcome_map.get(row.get("poutcome", "unknown"), 0.02)

    # Balance (financial capacity, 10% weight)
    balance = max(float(row.get("balance", 0)), 0)
    score += 0.10 * min(balance / 5000, 1.0)

    # Penalise over-contacted customers (5% weight)
    campaign = int(row.get("campaign", 1))
    score -= 0.05 * min(campaign / 10, 1.0)

    # Add small noise
    np.random.seed(int(row["age"]) + int(abs(row.get("balance", 0))) % 1000)
    score += np.random.uniform(-0.02, 0.02)

    return round(float(np.clip(score, 0.05, 0.95)), 4)


# ══════════════════════════════════════════════════════════════════════════════
# MAIN INTEGRATION
# ══════════════════════════════════════════════════════════════════════════════

def integrate(input_csv: str, output_csv: str = OUTPUT_PATH):
    print(f"\n{'='*60}")
    print(f"  UCI Bank Marketing Dataset Integration")
    print(f"{'='*60}")
    print(f"  Input  : {input_csv}")
    print(f"  Output : {output_csv}")

    # ── Load raw data ──────────────────────────────────────────────────────
    sep = ";" if input_csv.endswith(".csv") and "bank" in input_csv.lower() else ","
    df = pd.read_csv(input_csv, sep=sep)
    print(f"\n✅ Loaded {len(df):,} rows × {len(df.columns)} columns")
    print(f"   Columns: {df.columns.tolist()}")

    # ── Map features ──────────────────────────────────────────────────────
    print("\n⚙️  Mapping UCI columns → project features...")

    mapped = pd.DataFrame()
    mapped["age"]                      = df["age"].astype(int)
    mapped["income"]                   = df["balance"].apply(map_income)
    mapped["engagement"]               = df["poutcome"].apply(map_engagement)
    mapped["last_interaction_days"]    = df["pdays"].apply(map_last_interaction)
    mapped["purchase_count"]           = df["previous"].apply(map_purchase_count)
    mapped["location_tier"]            = df["job"].apply(map_location_tier)
    mapped["purchase_history_encoded"] = df.apply(
        lambda r: map_purchase_history_encoded(r["housing"], r["loan"]), axis=1
    )

    # ── Derive labels ──────────────────────────────────────────────────────
    print("🎯 Deriving product / tone / time labels...")

    mapped["best_product"]      = df.apply(derive_best_product, axis=1)
    mapped["best_tone"]         = df.apply(
        lambda r: derive_best_tone(r["poutcome"], r["pdays"], r["campaign"]), axis=1
    )
    mapped["best_time_to_send"] = df.apply(
        lambda r: derive_best_time(r["job"], r["age"]), axis=1
    )
    mapped["conversion_score"]  = df.apply(derive_conversion_score, axis=1)

    # ── Save ───────────────────────────────────────────────────────────────
    os.makedirs(os.path.dirname(output_csv), exist_ok=True)
    mapped.to_csv(output_csv, index=False)
    print(f"\n💾 Saved → {output_csv}")

    # ── Summary ────────────────────────────────────────────────────────────
    print(f"\n{'='*60}")
    print(f"  INTEGRATION SUMMARY")
    print(f"{'='*60}")
    print(f"  Total records    : {len(mapped):,}")
    print(f"  Avg income       : ₹{mapped['income'].mean():,.0f}")
    print(f"  Avg conv. score  : {mapped['conversion_score'].mean():.3f}")
    print(f"\n  Product distribution:")
    for p, c in mapped["best_product"].value_counts().items():
        print(f"    {p:<20} {c:>6,} ({round(c/len(mapped)*100,1)}%)")
    print(f"\n  Tone distribution:")
    for t, c in mapped["best_tone"].value_counts().items():
        print(f"    {t:<20} {c:>6,} ({round(c/len(mapped)*100,1)}%)")
    print(f"\n  Send time distribution:")
    for s, c in mapped["best_time_to_send"].value_counts().items():
        print(f"    {s:<20} {c:>6,} ({round(c/len(mapped)*100,1)}%)")
    print(f"{'='*60}\n")

    return mapped


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Integrate UCI Bank Marketing dataset")
    parser.add_argument(
        "--input",
        default=os.path.join(DATA_DIR, "bank-full.csv"),
        help="Path to raw bank-full.csv (semicolon-separated)"
    )
    parser.add_argument(
        "--output",
        default=OUTPUT_PATH,
        help="Path to save the mapped training_data.csv"
    )
    parser.add_argument(
        "--retrain",
        action="store_true",
        help="Retrain the behaviour predictor after integration"
    )
    args = parser.parse_args()

    if not os.path.exists(args.input):
        print(f"❌ Input file not found: {args.input}")
        print("   Place bank-full.csv in the data/ folder or pass --input path")
        sys.exit(1)

    integrate(args.input, args.output)

    if args.retrain:
        print("🤖 Retraining behaviour predictor on real data...")
        sys.path.insert(0, os.path.join(DATA_DIR, ".."))
        from models.behaviour_predictor import CustomerBehaviourPredictor
        predictor = CustomerBehaviourPredictor()
        predictor.train(args.output)
        print("✅ Model retrained on real UCI data!")
