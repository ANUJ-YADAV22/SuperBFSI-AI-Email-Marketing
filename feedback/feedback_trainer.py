"""
feedback/feedback_trainer.py
==============================
Retrains the behaviour predictor using accumulated customer feedback.

The Feedback Loop (how it works end-to-end):
─────────────────────────────────────────────
  1. Campaign sent → tracking pixel + CTA links embedded in every email
  2. Customer opens  → open event recorded  → feedback signal: "opened"
  3. Customer clicks → click event recorded → feedback signal: "clicked"
  4. Customer converts → conversion recorded → feedback signal: "converted"
  5. Customer ignores → 48h no open         → feedback signal: "ignored"

  6. FeedbackTrainer.build_training_rows():
       Every feedback event → new training row
       Signal → adjusted conversion_score:
         converted  → score boosted toward 0.95
         clicked    → score boosted toward 0.75
         opened     → score boosted toward 0.60
         ignored    → score pushed toward 0.10
         not_useful → score pushed toward 0.15

  7. New rows APPENDED to training_data.csv
  8. Model RETRAINED on the bigger combined dataset
  9. New model saved → predictions improve for future campaigns

  The more campaigns you run → the more feedback → the smarter the model gets.
  This is the feedback loop.
"""

import os
import json
import pandas as pd
import numpy as np
from datetime import datetime

DATA_DIR       = os.path.join(os.path.dirname(__file__), "..", "data")
TRAIN_PATH     = os.path.join(DATA_DIR, "training_data.csv")
FEEDBACK_FILE  = os.path.join(DATA_DIR, "feedback_log.json")
RETRAIN_LOG    = os.path.join(DATA_DIR, "retrain_history.json")

LOCATION_TIER_MAP = {"metro": 3, "tier2": 2, "tier3": 1}
ENGAGEMENT_MAP    = {"low": 1, "medium": 2, "high": 3}

# Score adjustment targets per signal
SCORE_TARGETS = {
    "converted":   0.92,
    "clicked":     0.72,
    "opened":      0.58,
    "helpful":     0.65,
    "ignored":     0.12,
    "not_useful":  0.18,
    "unsubscribe": 0.05,
}


class FeedbackTrainer:

    def __init__(self):
        self.retrain_history = self._load_history()

    def _load_history(self) -> list[dict]:
        if os.path.exists(RETRAIN_LOG):
            with open(RETRAIN_LOG, "r") as f:
                return json.load(f)
        return []

    def _save_history(self, entry: dict):
        self.retrain_history.append(entry)
        with open(RETRAIN_LOG, "w") as f:
            json.dump(self.retrain_history, f, indent=2)

    # ── Build new training rows from feedback ─────────────────────────────────
    def build_training_rows(self, feedback_events: list[dict]) -> pd.DataFrame:
        """
        Convert feedback events into training rows the model can learn from.

        Key idea:
          If customer X opened the email predicting "Credit Card / Friendly / Evening"
          → that prediction was CORRECT → add a row confirming those labels
          → but adjust the conversion_score toward the signal target

          If customer Y ignored it
          → the prediction may have been WRONG → still add the row
          → but set conversion_score very low (0.12) to penalise
        """
        rows = []

        for event in feedback_events:
            signal   = event.get("signal", "opened")
            target   = SCORE_TARGETS.get(signal, 0.5)

            # Current score
            curr_score = float(event.get("conversion_score", 0.5))

            # Blend: 70% target, 30% current score (smooth adjustment, not hard jump)
            new_score = round(0.70 * target + 0.30 * curr_score, 4)

            # Location tier encoding
            loc_raw  = str(event.get("location_tier", "tier2")).lower()
            loc_enc  = LOCATION_TIER_MAP.get(loc_raw, 2)

            # Engagement encoding
            eng_raw  = str(event.get("engagement", "medium")).lower()
            eng_enc  = ENGAGEMENT_MAP.get(eng_raw, 2)

            row = {
                # Features
                "age":                      event.get("age", 35),
                "income":                   event.get("income", 50000),
                "engagement_score":         eng_enc,
                "last_interaction_days":    event.get("last_interaction_days", 30),
                "purchase_count":           event.get("purchase_count", 0),
                "location_tier_num":        loc_enc,
                "purchase_history_encoded": round(min(event.get("purchase_count", 0) / 5.0, 1.0), 4),

                # Labels — use what the model predicted (that's what led to this outcome)
                "best_product":             event.get("predicted_product", "Personal Loan"),
                "best_tone":                event.get("predicted_tone",    "Professional"),
                "best_time_to_send":        event.get("predicted_time",    "Morning"),

                # Adjusted score — this is the key learning signal
                "conversion_score":         new_score,

                # Metadata (not used in training, for audit)
                "_source":  "feedback",
                "_signal":  signal,
                "_email":   event.get("email", ""),
                "_date":    datetime.now().strftime("%Y-%m-%d"),
            }
            rows.append(row)

        return pd.DataFrame(rows)

    # ── Append to training data ───────────────────────────────────────────────
    def append_to_training_data(self, new_rows: pd.DataFrame) -> int:
        """Append feedback-derived rows to training_data.csv."""
        # Drop metadata columns before saving
        save_cols = [c for c in new_rows.columns if not c.startswith("_")]
        clean_df  = new_rows[save_cols]

        if os.path.exists(TRAIN_PATH):
            existing = pd.read_csv(TRAIN_PATH)
            combined = pd.concat([existing, clean_df], ignore_index=True)
        else:
            combined = clean_df

        combined.to_csv(TRAIN_PATH, index=False)
        print(f"📊 Training data: {len(combined):,} rows ({len(clean_df)} new from feedback)")
        return len(combined)

    # ── Retrain model ─────────────────────────────────────────────────────────
    def retrain(self, feedback_events: list[dict]) -> dict:
        """
        Full pipeline:
          1. Convert feedback events to training rows
          2. Append to training_data.csv
          3. Retrain the model
          4. Log the retrain event

        Returns dict with metrics and summary.
        """
        if not feedback_events:
            return {"status": "skipped", "reason": "No feedback events to learn from"}

        print(f"\n{'='*55}")
        print(f"  🔄 FEEDBACK LOOP — Retraining Model")
        print(f"{'='*55}")
        print(f"  Feedback events : {len(feedback_events)}")

        # Signal breakdown
        from collections import Counter
        signals = Counter(e["signal"] for e in feedback_events)
        for sig, count in signals.items():
            print(f"    {sig:<15} : {count}")

        # 1. Build new training rows
        new_rows = self.build_training_rows(feedback_events)
        print(f"\n  New training rows built: {len(new_rows)}")

        # 2. Append to training data
        total_rows = self.append_to_training_data(new_rows)

        # 3. Retrain model
        print(f"\n  Training on {total_rows:,} total rows...")
        from models.behaviour_predictor import BehaviourPredictor
        predictor = BehaviourPredictor()
        metrics   = predictor.train(TRAIN_PATH)

        # 4. Log retrain event
        log_entry = {
            "retrained_at":      datetime.now().isoformat(),
            "feedback_events":   len(feedback_events),
            "signals":           dict(signals),
            "total_training_rows": total_rows,
            "accuracy":          metrics,
        }
        self._save_history(log_entry)

        print(f"\n  ✅ Retrain complete!")
        print(f"  Accuracy → {metrics}")
        print(f"{'='*55}\n")

        return {
            "status":              "success",
            "feedback_used":       len(feedback_events),
            "total_training_rows": total_rows,
            "new_rows_added":      len(new_rows),
            "accuracy":            metrics,
            "signals":             dict(signals),
            "retrained_at":        log_entry["retrained_at"],
        }

    # ── Retrain history ───────────────────────────────────────────────────────
    def get_history(self) -> list[dict]:
        return self._load_history()

    def should_retrain(self, min_new_events: int = 5) -> bool:
        """
        Returns True if there are enough new feedback events to justify retraining.
        Default threshold: 5 new events.
        """
        if not os.path.exists(FEEDBACK_FILE):
            return False
        with open(FEEDBACK_FILE, "r") as f:
            events = json.load(f)
        unused = [e for e in events if not e.get("used_in_training", False)]
        return len(unused) >= min_new_events


# ── Convenience function ──────────────────────────────────────────────────────
def run_feedback_loop(min_events: int = 3) -> dict:
    """
    Full feedback loop in one call.
    Called from the dashboard or automatically after each campaign.

    1. Sync tracking data → feedback store
    2. Check if enough new events to retrain
    3. Retrain if yes
    4. Mark events as used
    5. Return results
    """
    from feedback.feedback_store import get_feedback_store
    from tracker.email_tracker   import get_tracker

    store   = get_feedback_store()
    tracker = get_tracker()

    # Sync tracker events → feedback store
    tracker.reload()
    synced = store.sync_from_tracker(tracker._data)
    print(f"📥 Synced {synced} new events from tracker → feedback store")

    # Get unused feedback events
    unused_events = store.get_unused()
    print(f"📊 Unused feedback events: {len(unused_events)}")

    if len(unused_events) < min_events:
        return {
            "status":  "skipped",
            "reason":  f"Only {len(unused_events)} unused events (need {min_events} minimum)",
            "synced":  synced,
            "unused":  len(unused_events),
        }

    # Retrain
    trainer = FeedbackTrainer()
    result  = trainer.retrain(unused_events)

    # Mark all used events
    used_ids = [e["id"] for e in unused_events]
    store.mark_used(used_ids)

    result["synced_events"] = synced
    return result
