"""
feedback/feedback_store.py
===========================
Stores and manages customer feedback events.

Every feedback event comes from ONE of three real sources:

  1. IMPLICIT feedback (automatic — no customer action needed):
       • opened  = customer opened the email      → mild positive signal
       • clicked = customer clicked the CTA        → strong positive signal
       • ignored = email sent but never opened     → negative signal

  2. EXPLICIT feedback (customer clicks a rating link in the email):
       • 👍 Helpful    → positive
       • 👎 Not useful → negative
       • 🚫 Unsubscribe→ strong negative

  3. CONVERSION feedback (customer fills the product form):
       • converted = True → strongest positive signal

Every event is stored in  data/feedback_log.json  and later
converted into new training rows by  feedback_trainer.py
"""

import json
import os
import uuid
from datetime import datetime


DATA_DIR      = os.path.join(os.path.dirname(__file__), "..", "data")
FEEDBACK_FILE = os.path.join(DATA_DIR, "feedback_log.json")


# ── Signal weights used when converting feedback to training scores ───────────
SIGNAL_WEIGHTS = {
    "converted":   +1.00,   # strongest positive
    "clicked":     +0.60,   # strong positive
    "opened":      +0.25,   # mild positive
    "helpful":     +0.50,   # explicit thumbs up
    "not_useful":  -0.40,   # explicit thumbs down
    "unsubscribe": -0.80,   # strong negative
    "ignored":     -0.20,   # no open after 48h
}


class FeedbackStore:

    def __init__(self, path: str = FEEDBACK_FILE):
        self.path  = path
        self._data: list[dict] = []
        self._load()

    # ── Persistence ───────────────────────────────────────────────────────────
    def _load(self):
        if os.path.exists(self.path):
            with open(self.path, "r") as f:
                self._data = json.load(f)
        else:
            self._data = []

    def _save(self):
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(self.path, "w") as f:
            json.dump(self._data, f, indent=2)

    def reload(self):
        self._load()

    # ── Record events ─────────────────────────────────────────────────────────
    def record(
        self,
        email:            str,
        customer_name:    str,
        signal:           str,          # one of SIGNAL_WEIGHTS keys
        # customer features (for retraining)
        age:              int   = 35,
        income:           float = 50000,
        engagement:       str   = "medium",
        last_interaction_days: int = 30,
        purchase_count:   int   = 0,
        location_tier:    str   = "tier2",
        # what the model predicted
        predicted_product: str  = "",
        predicted_tone:    str  = "",
        predicted_time:    str  = "",
        conversion_score:  float = 0.5,
        # source
        source:           str   = "implicit",   # implicit | explicit | conversion
    ):
        """Record one feedback event."""
        self._load()

        event = {
            "id":               uuid.uuid4().hex[:8],
            "email":            email,
            "customer_name":    customer_name,
            "signal":           signal,
            "signal_weight":    SIGNAL_WEIGHTS.get(signal, 0.0),
            "source":           source,
            # customer features
            "age":              age,
            "income":           income,
            "engagement":       engagement,
            "last_interaction_days": last_interaction_days,
            "purchase_count":   purchase_count,
            "location_tier":    location_tier,
            # model predictions that led to this outcome
            "predicted_product": predicted_product,
            "predicted_tone":    predicted_tone,
            "predicted_time":    predicted_time,
            "conversion_score":  conversion_score,
            # timestamp
            "recorded_at":      datetime.now().isoformat(),
            # used in retraining
            "used_in_training": False,
        }

        self._data.append(event)
        self._save()
        print(f"📝 Feedback recorded: {customer_name} → {signal} ({source})")
        return event

    # ── Batch record from tracker ─────────────────────────────────────────────
    def sync_from_tracker(self, tracker_records: list[dict]):
        """
        Convert tracker open/click/convert events into feedback signals.
        Called automatically — you don't need to call this manually.
        """
        self._load()
        existing_ids = {e["email"] + e["signal"] for e in self._data}

        new_count = 0
        for r in tracker_records:
            email = r.get("email", "")
            name  = r.get("customer_name", "")

            # derive features from tracker record
            base = {
                "email":              email,
                "customer_name":      name,
                "predicted_product":  r.get("product", ""),
                "predicted_tone":     r.get("tone", ""),
                "predicted_time":     r.get("send_time", ""),
                "conversion_score":   r.get("conversion_score", 0.5),
            }

            # converted
            if r.get("converted") and (email + "converted") not in existing_ids:
                self.record(**base, signal="converted", source="conversion")
                existing_ids.add(email + "converted")
                new_count += 1

            # clicked but not converted
            elif r.get("clicked") and (email + "clicked") not in existing_ids:
                self.record(**base, signal="clicked")
                existing_ids.add(email + "clicked")
                new_count += 1

            # opened but not clicked
            elif r.get("opened") and (email + "opened") not in existing_ids:
                self.record(**base, signal="opened")
                existing_ids.add(email + "opened")
                new_count += 1

            # sent but never opened → ignored
            elif (not r.get("opened") and r.get("status") == "sent"
                  and (email + "ignored") not in existing_ids):
                self.record(**base, signal="ignored")
                existing_ids.add(email + "ignored")
                new_count += 1

        if new_count:
            print(f"🔄 Synced {new_count} new feedback events from tracker")
        return new_count

    # ── Stats ─────────────────────────────────────────────────────────────────
    def get_stats(self) -> dict:
        self.reload()
        total   = len(self._data)
        if total == 0:
            return {"total": 0, "by_signal": {}, "unused": 0, "records": []}

        by_signal = {}
        for e in self._data:
            s = e["signal"]
            by_signal[s] = by_signal.get(s, 0) + 1

        unused = sum(1 for e in self._data if not e["used_in_training"])
        pos    = sum(1 for e in self._data if e["signal_weight"] > 0)
        neg    = sum(1 for e in self._data if e["signal_weight"] < 0)

        return {
            "total":       total,
            "positive":    pos,
            "negative":    neg,
            "unused":      unused,
            "by_signal":   by_signal,
            "records":     self._data,
        }

    def mark_used(self, event_ids: list[str]):
        """Mark events as used in retraining so we don't double-count."""
        self._load()
        for e in self._data:
            if e["id"] in event_ids:
                e["used_in_training"] = True
        self._save()

    def get_unused(self) -> list[dict]:
        self.reload()
        return [e for e in self._data if not e["used_in_training"]]

    def clear(self):
        self._data = []
        self._save()


# ── Singleton ─────────────────────────────────────────────────────────────────
_store: FeedbackStore | None = None

def get_feedback_store() -> FeedbackStore:
    global _store
    if _store is None:
        _store = FeedbackStore()
    return _store
