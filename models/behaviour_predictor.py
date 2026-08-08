"""
models/behaviour_predictor.py  –  Stage 3
==========================================
Random Forest-based customer behaviour predictor.

Predicts per customer:
  • best_product     (Personal Loan / Credit Card / Investment Plan / Insurance Plan)
  • best_tone        (Friendly / Professional / Urgent)
  • best_time        (Morning / Afternoon / Evening)
  • conversion_score (0.0 – 1.0)

Usage:
    from models.behaviour_predictor import BehaviourPredictor
    model = BehaviourPredictor()
    model.train()                          # or model.load()
    prediction = model.predict(customer)
"""

import os
import pickle
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score


# ─── Constants ────────────────────────────────────────────────────────────────
MODEL_DIR   = os.path.join(os.path.dirname(__file__), "..", "data")
MODEL_PATH  = os.path.join(MODEL_DIR, "behaviour_model.pkl")
TRAIN_PATH  = os.path.join(MODEL_DIR, "training_data.csv")

LOCATION_TIER_MAP = {"metro": 3, "tier2": 2, "tier1": 2, "tier3": 1}
ENGAGEMENT_MAP    = {"low": 1, "medium": 2, "high": 3}

TARGETS = ["best_product", "best_tone", "best_time_to_send"]


# ─── Model Class ──────────────────────────────────────────────────────────────
class BehaviourPredictor:
    """
    Wrapper around three Random Forest classifiers (one per prediction target)
    plus a conversion score estimator.
    """

    def __init__(self):
        self.models: dict[str, RandomForestClassifier] = {}
        self.encoders: dict[str, LabelEncoder] = {}
        self.scaler = StandardScaler()
        self.is_trained = False
        self.feature_names = [
            "age", "income", "engagement_score",
            "last_interaction_days", "purchase_count", "location_tier_num",
        ]

    # ── Feature Engineering ──────────────────────────────────────────────────
    def _extract_features(self, customer: dict) -> np.ndarray:
        """Convert a customer dict into a numeric feature vector."""
        age      = float(customer.get("age", 35))
        income   = float(str(customer.get("income", 50000)).replace(",", ""))
        eng_raw  = str(customer.get("engagement", "medium")).lower()
        eng_score = ENGAGEMENT_MAP.get(eng_raw, 2)
        days     = float(customer.get("last_interaction_days", 30))

        ph = customer.get("purchase_history", [])
        if isinstance(ph, str):
            purchase_count = len([p for p in ph.split(",") if p.strip()])
        elif isinstance(ph, list):
            purchase_count = len(ph)
        else:
            purchase_count = 0

        location = str(customer.get("location", "")).lower()
        loc_tier = 2  # default tier2
        for key, val in LOCATION_TIER_MAP.items():
            if key in location:
                loc_tier = val
                break

        return np.array([[age, income, eng_score, days, purchase_count, loc_tier]])

    # ── Training ─────────────────────────────────────────────────────────────
    def train(self, data_path: str = TRAIN_PATH) -> dict:
        """Train the model on the training CSV. Returns accuracy metrics."""
        df = pd.read_csv(data_path)

        # Derive engagement_score from text column (low/medium/high → 1/2/3)
        if "engagement_score" not in df.columns:
            if "engagement" in df.columns:
                df["engagement_score"] = df["engagement"].str.lower().map(ENGAGEMENT_MAP).fillna(2)
            else:
                df["engagement_score"] = 2  # default medium

        # Derive location_tier_num from text column (metro/tier2/tier3 → 3/2/1)
        if "location_tier_num" not in df.columns:
            if "location_tier" in df.columns:
                df["location_tier_num"] = df["location_tier"].map(LOCATION_TIER_MAP).fillna(2)
            else:
                df["location_tier_num"] = 2  # default tier2

        X = df[self.feature_names].values
        X = self.scaler.fit_transform(X)

        metrics = {}
        for target in TARGETS:
            le = LabelEncoder()
            y  = le.fit_transform(df[target].astype(str))

            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=0.2, random_state=42
            )
            clf = RandomForestClassifier(
                n_estimators=100,
                max_depth=6,
                random_state=42,
                class_weight="balanced",
            )
            clf.fit(X_train, y_train)

            acc = accuracy_score(y_test, clf.predict(X_test))
            metrics[target] = round(acc, 3)

            self.models[target]   = clf
            self.encoders[target] = le

        self.is_trained = True
        self._save()
        print(f"✅ Model trained. Accuracy → {metrics}")
        return metrics

    # ── Save / Load ──────────────────────────────────────────────────────────
    def _save(self):
        os.makedirs(MODEL_DIR, exist_ok=True)
        payload = {
            "models":   self.models,
            "encoders": self.encoders,
            "scaler":   self.scaler,
        }
        with open(MODEL_PATH, "wb") as f:
            pickle.dump(payload, f)
        print(f"💾 Model saved → {MODEL_PATH}")

    def load(self) -> bool:
        """Load a pre-trained model from disk. Returns True if successful."""
        if not os.path.exists(MODEL_PATH):
            return False
        with open(MODEL_PATH, "rb") as f:
            payload = pickle.load(f)
        self.models   = payload["models"]
        self.encoders = payload["encoders"]
        self.scaler   = payload["scaler"]
        self.is_trained = True
        print(f"📂 Model loaded from {MODEL_PATH}")
        return True

    def ensure_trained(self):
        """Load model from disk, or generate data + train fresh if not found."""
        if self.is_trained:
            return
        if not self.load():
            print("⚡ No saved model found — training fresh model...")
            # Auto-generate training data if the CSV is missing
            if not os.path.exists(TRAIN_PATH):
                print(f"📊 Training data not found at {TRAIN_PATH} — generating now...")
                self._generate_training_data()
            self.train()

    def _generate_training_data(self):
        """Generate synthetic training data and save to TRAIN_PATH."""
        import random
        random.seed(42)
        np.random.seed(42)

        PRODUCTS  = ["Personal Loan", "Credit Card", "Investment Plan", "Insurance Plan"]
        TONES     = ["Urgent", "Friendly", "Professional"]
        TIMES     = ["Morning", "Afternoon", "Evening"]
        LOC_TIERS = ["metro", "tier2", "tier3"]
        PURCHASES = ["credit_card", "personal_loan", "insurance", "mutual_fund", "fd"]

        rows = []
        for _ in range(1000):
            age    = random.randint(22, 65)
            income = random.randint(20000, 150000)
            eng    = random.choice(["low", "medium", "high"])
            days   = random.randint(0, 90)
            pc     = random.randint(0, 5)
            loc    = random.choice(LOC_TIERS)
            eng_score = {"low": 1, "medium": 2, "high": 3}[eng]
            loc_tier  = {"metro": 3, "tier2": 2, "tier3": 1}[loc]

            # Rule-based labels
            if age < 30 and income < 45000:
                product = "Credit Card"
            elif age < 35 and income < 60000:
                product = "Personal Loan"
            elif age >= 50 or income > 90000:
                product = "Insurance Plan"
            else:
                product = "Investment Plan"

            tone = "Urgent" if days > 30 else ("Friendly" if eng_score >= 3 else "Professional")
            time = "Evening" if age < 30 else ("Morning" if age >= 45 else "Afternoon")

            base = 0.5
            if eng_score == 3: base += 0.15
            if days < 7:       base += 0.15
            if pc >= 3:        base += 0.10
            if loc_tier == 3:  base += 0.05
            conv = min(1.0, max(0.0, base + np.random.normal(0, 0.08)))

            rows.append({
                "age": age, "income": income, "engagement": eng,
                "engagement_score": eng_score, "last_interaction_days": days,
                "purchase_count": pc, "location_tier": loc, "location_tier_num": loc_tier,
                "best_product": product, "best_tone": tone, "best_time_to_send": time,
                "conversion_score": round(conv, 4),
            })

        os.makedirs(os.path.dirname(TRAIN_PATH), exist_ok=True)
        pd.DataFrame(rows).to_csv(TRAIN_PATH, index=False)
        print(f"✅ Generated {len(rows)} training samples → {TRAIN_PATH}")

    # ── Prediction ───────────────────────────────────────────────────────────
    def predict(self, customer: dict) -> dict:
        """
        Predict behaviour for a single customer.
        Returns dict with: best_product, best_tone, best_time, conversion_score.
        """
        self.ensure_trained()

        X_raw = self._extract_features(customer)
        X_scaled = self.scaler.transform(X_raw)

        result = {}
        proba_scores = []

        for target in TARGETS:
            clf = self.models[target]
            le  = self.encoders[target]

            pred_idx = clf.predict(X_scaled)[0]
            label    = le.inverse_transform([pred_idx])[0]
            proba    = clf.predict_proba(X_scaled)[0].max()

            key = target.replace("_to_send", "")   # best_time_to_send → best_time
            result[key] = label
            proba_scores.append(proba)

        # Conversion score = geometric mean of all prediction confidences
        conversion_score = float(np.prod(proba_scores) ** (1.0 / len(proba_scores)))
        result["conversion_score"] = round(conversion_score, 3)

        return result

    def predict_batch(self, customers: list[dict]) -> list[dict]:
        """Predict behaviour for a list of customers. Returns list of prediction dicts."""
        return [self.predict(c) for c in customers]


# ─── Singleton convenience ────────────────────────────────────────────────────
_instance: BehaviourPredictor | None = None

def get_predictor() -> BehaviourPredictor:
    global _instance
    if _instance is None:
        _instance = BehaviourPredictor()
        _instance.ensure_trained()
    return _instance
