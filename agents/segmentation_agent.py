import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans


# ─────────────────────────────────────────
# RULE-BASED SEGMENTATION (Fast fallback)
# ─────────────────────────────────────────
def segment_customers_rules(customers):
    segments = {}
    for c in customers:
        age = int(c.get("age", 0))
        engagement = c.get("engagement", "low").lower()
        if age < 25:
            age_group = "young"
        elif age < 50:
            age_group = "middle"
        else:
            age_group = "senior"
        key = f"{age_group}_{engagement}"
        segments.setdefault(key, []).append(c)
    return segments


# ─────────────────────────────────────────
# ML-BASED SEGMENTATION (KMeans Clustering)
# ─────────────────────────────────────────
def segment_customers_ml(customers, n_clusters=None):
    df = pd.DataFrame(customers)

    # Feature Engineering
    engagement_map = {"low": 1, "medium": 2, "high": 3}
    df["engagement_score"] = (
        df.get("engagement", pd.Series(["low"] * len(df)))
        .str.lower().map(engagement_map).fillna(1)
    )
    df["age"] = pd.to_numeric(df.get("age", 30), errors="coerce").fillna(30)
    df["income"] = pd.to_numeric(df.get("income", 50000), errors="coerce").fillna(50000)
    df["last_interaction_days"] = pd.to_numeric(
        df.get("last_interaction_days", 30), errors="coerce"
    ).fillna(30)

    def count_purchases(val):
        if isinstance(val, list):
            return len(val)
        if isinstance(val, str) and val.strip():
            return len(val.split(","))
        return 0

    df["purchase_count"] = df.get(
        "purchase_history", pd.Series([""] * len(df))
    ).apply(count_purchases)

    feature_cols = ["age", "income", "engagement_score", "last_interaction_days", "purchase_count"]
    X = df[feature_cols].values
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    # Auto-determine optimal k
    n = len(customers)
    if n_clusters is None:
        max_k = min(5, n)
        if max_k < 2:
            return segment_customers_rules(customers)
        best_k, best_inertia = 2, None
        for k in range(2, max_k + 1):
            km = KMeans(n_clusters=k, random_state=42, n_init=10)
            km.fit(X_scaled)
            if best_inertia is None or km.inertia_ < best_inertia * 0.75:
                best_inertia = km.inertia_
                best_k = k
        n_clusters = best_k

    kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
    df["cluster"] = kmeans.fit_predict(X_scaled)

    cluster_labels = _label_clusters(df)
    segments = {}
    for cluster_id, label in cluster_labels.items():
        mask = df["cluster"] == cluster_id
        segment_customers = [customers[i] for i in df[mask].index]
        segments[label] = segment_customers

    return segments


def _label_clusters(df):
    labels = {}
    for cluster_id in df["cluster"].unique():
        c = df[df["cluster"] == cluster_id]
        avg_age = c["age"].mean()
        avg_income = c["income"].mean()
        avg_eng = c["engagement_score"].mean()
        avg_days = c["last_interaction_days"].mean()

        age_label = "young" if avg_age < 28 else ("middle_aged" if avg_age < 48 else "senior")
        income_label = "budget" if avg_income < 40000 else ("mid_income" if avg_income < 80000 else "high_income")
        eng_label = "highly_engaged" if avg_eng >= 2.5 else ("moderate" if avg_eng >= 1.5 else "low_engagement")
        recency = "recent" if avg_days <= 7 else ("warm" if avg_days <= 30 else "cold")

        labels[cluster_id] = f"{age_label}_{income_label}_{eng_label}_{recency}"
    return labels


# ─────────────────────────────────────────
# UNIFIED ENTRY POINT
# ─────────────────────────────────────────
def segment_customers(customers, use_ml=True):
    if not customers:
        return {}
    if use_ml and len(customers) >= 4:
        try:
            print("🤖 Using ML-based segmentation (KMeans)...")
            result = segment_customers_ml(customers)
            print(f"✅ ML Segmentation complete → {len(result)} segments found")
            return result
        except Exception as e:
            print(f"⚠️  ML segmentation failed: {e}. Falling back to rules...")
    print("📐 Using rule-based segmentation...")
    return segment_customers_rules(customers)
