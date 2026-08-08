"""
generate_training_data.py
Generates synthetic labelled training data for the behaviour predictor.
Run once: python data/generate_training_data.py
"""

import pandas as pd
import numpy as np
import random
import os

random.seed(42)
np.random.seed(42)

PRODUCTS   = ["Personal Loan", "Credit Card", "Investment Plan", "Insurance Plan"]
TONES      = ["Urgent", "Friendly", "Professional"]
TIMES      = ["Morning", "Afternoon", "Evening"]
LOCATIONS  = ["metro", "tier2", "tier3"]
PURCHASES  = ["credit_card", "personal_loan", "insurance", "mutual_fund", "fd"]


def location_tier(city):
    metro = ["Mumbai", "Delhi", "Bangalore", "Hyderabad", "Chennai", "Kolkata"]
    tier2 = ["Pune", "Ahmedabad", "Jaipur", "Surat", "Lucknow", "Nagpur"]
    if city in metro:
        return "metro"
    if city in tier2:
        return "tier2"
    return "tier3"


def rule_based_label(row):
    """Deterministic rules to create realistic labels from features."""
    age      = row["age"]
    income   = row["income"]
    eng      = row["engagement_score"]
    days     = row["last_interaction_days"]
    pc       = row["purchase_count"]

    # ── Best Product ────────────────────────────────────────────────
    if age < 30 and income < 45000:
        product = "Credit Card"
    elif age < 35 and income < 60000:
        product = "Personal Loan"
    elif age >= 50 or income > 90000:
        product = "Insurance Plan"
    else:
        product = "Investment Plan"

    # ── Best Tone ───────────────────────────────────────────────────
    if days > 30:                    # cold / dormant
        tone = "Urgent"
    elif eng >= 3:
        tone = "Friendly"
    else:
        tone = "Professional"

    # ── Best Send Time ──────────────────────────────────────────────
    if age < 30:
        time = "Evening"
    elif income > 80000:
        time = "Morning"
    else:
        time = "Afternoon"

    # ── Conversion Score (0-1) ──────────────────────────────────────
    score = 0.3
    score += 0.2  * (eng / 3)
    score += 0.15 * (1 - min(days, 60) / 60)
    score += 0.10 * min(pc, 5) / 5
    score += 0.10 * (min(income, 150000) / 150000)
    score += np.random.uniform(-0.05, 0.05)   # noise
    score = float(np.clip(score, 0.05, 0.95))

    return product, tone, time, round(score, 4)


def generate(n=500):
    rows = []
    engagement_map = {"low": 1, "medium": 2, "high": 3}

    cities = (["Mumbai", "Delhi", "Bangalore"] * 4 +
              ["Pune", "Ahmedabad", "Jaipur"] * 3 +
              ["Bhopal", "Patna", "Ranchi"] * 2)

    for _ in range(n):
        age     = int(np.random.normal(38, 14))
        age     = max(18, min(70, age))
        income  = int(np.random.lognormal(10.8, 0.6))
        income  = max(15000, min(200000, income))
        eng_str = random.choices(["low", "medium", "high"], weights=[3, 4, 3])[0]
        eng     = engagement_map[eng_str]
        days    = int(np.random.exponential(20))
        days    = max(0, min(90, days))
        pc      = random.randint(0, 6)
        city    = random.choice(cities)
        loc     = location_tier(city)

        # purchase_history encoding: how many of the 5 types does customer have
        ph_encoded = pc / 5.0

        product, tone, time, score = rule_based_label({
            "age": age, "income": income, "engagement_score": eng,
            "last_interaction_days": days, "purchase_count": pc
        })

        rows.append({
            "age": age,
            "income": income,
            "engagement_score": eng,
            "last_interaction_days": days,
            "purchase_count": pc,
            "location_tier": loc,
            "purchase_history_encoded": round(ph_encoded, 4),
            "best_product": product,
            "best_tone": tone,
            "best_time_to_send": time,
            "conversion_score": score,
        })

    df = pd.DataFrame(rows)
    out = os.path.join(os.path.dirname(__file__), "training_data.csv")
    df.to_csv(out, index=False)
    print(f"✅  Generated {n} training samples → {out}")
    print(df.head())
    return df


if __name__ == "__main__":
    generate()
