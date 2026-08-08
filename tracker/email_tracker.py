"""
tracker/email_tracker.py  –  Stage 3
======================================
Email tracking store — works with tracking_server.py for REAL open/click events.

Each record stores a unique `tracking_token` that links:
  • The tracking pixel URL  → open event
  • The click redirect URL  → click event
  • The conversion URL      → conversion event

All events are written to data/email_tracker.json which is shared between:
  • This tracker (writes sent records)
  • tracking_server.py (writes open/click/convert events in real-time)
  • conversion_dashboard.py (reads for live display)
"""

import json
import os
import uuid
from collections import defaultdict
from datetime import datetime


DATA_DIR     = os.path.join(os.path.dirname(__file__), "..", "data")
TRACKER_FILE = os.path.join(DATA_DIR, "email_tracker.json")


class EmailTracker:

    def __init__(self, path: str = TRACKER_FILE):
        self.path   = path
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
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w") as f:
            json.dump(self._data, f, indent=2)

    def reload(self):
        """Re-read from disk — call this to get real-time updates from tracking server."""
        self._load()

    def _find(self, email: str) -> dict | None:
        for record in self._data:
            if record["email"] == email:
                return record
        return None

    # ── Record Sent ───────────────────────────────────────────────────────────
    def record_sent(
        self,
        email: str,
        customer_name: str,
        product: str,
        tone: str,
        send_time: str,
        conversion_score: float,
        tracking_token: str | None = None,
        segment: str = "",
    ) -> str:
        """
        Record a sent email. Returns the tracking token.
        The token must match what was embedded in the email pixel/links.
        """
        token = tracking_token or uuid.uuid4().hex

        existing = self._find(email)
        record = {
            "email":            email,
            "customer_name":    customer_name,
            "product":          product,
            "tone":             tone,
            "send_time":        send_time,
            "conversion_score": conversion_score,
            "segment":          segment,
            "tracking_token":   token,
            "sent_at":          datetime.now().isoformat(),
            "opened":           False,
            "opened_at":        None,
            "clicked":          False,
            "clicked_at":       None,
            "converted":        False,
            "converted_at":     None,
            "status":           "sent",
        }

        if existing:
            idx = self._data.index(existing)
            self._data[idx] = record   # overwrite on re-send
        else:
            self._data.append(record)

        self._save()
        return token

    # ── Manual event recording (fallback if no server) ────────────────────────
    def record_opened(self, email: str):
        self.reload()
        r = self._find(email)
        if r and not r["opened"]:
            r["opened"]    = True
            r["opened_at"] = datetime.now().isoformat()
            r["status"]    = "opened"
            self._save()

    def record_clicked(self, email: str):
        self.reload()
        r = self._find(email)
        if r:
            if not r["opened"]:
                r["opened"] = True; r["opened_at"] = datetime.now().isoformat()
            r["clicked"]    = True
            r["clicked_at"] = datetime.now().isoformat()
            r["status"]     = "clicked"
            self._save()

    def record_converted(self, email: str):
        self.reload()
        r = self._find(email)
        if r:
            if not r["clicked"]:
                r["clicked"] = True; r["clicked_at"] = datetime.now().isoformat()
            r["converted"]    = True
            r["converted_at"] = datetime.now().isoformat()
            r["status"]       = "converted"
            self._save()

    # ── Analytics ─────────────────────────────────────────────────────────────
    def get_stats(self) -> dict:
        self.reload()   # always read fresh from disk
        data = self._data

        if not data:
            return {
                "total_sent": 0, "total_opened": 0, "total_clicked": 0,
                "total_converted": 0, "open_rate": 0, "click_rate": 0,
                "conversion_rate": 0, "avg_conversion_score": 0,
                "by_product": {}, "by_tone": {}, "by_send_time": {},
                "top_converters": [], "records": [],
            }

        total   = len(data)
        opened  = sum(1 for r in data if r.get("opened"))
        clicked = sum(1 for r in data if r.get("clicked"))
        conv    = sum(1 for r in data if r.get("converted"))
        avg_sc  = sum(r.get("conversion_score", 0) for r in data) / total

        by_product = defaultdict(lambda: {"sent": 0, "opened": 0, "clicked": 0, "converted": 0})
        by_tone    = defaultdict(lambda: {"sent": 0, "opened": 0, "clicked": 0, "converted": 0})
        by_time    = defaultdict(lambda: {"sent": 0, "opened": 0, "clicked": 0})

        for r in data:
            p = r.get("product",   "Unknown")
            t = r.get("tone",      "Unknown")
            s = r.get("send_time", "Unknown")

            by_product[p]["sent"]      += 1
            by_product[p]["opened"]    += int(bool(r.get("opened")))
            by_product[p]["clicked"]   += int(bool(r.get("clicked")))
            by_product[p]["converted"] += int(bool(r.get("converted")))

            by_tone[t]["sent"]      += 1
            by_tone[t]["opened"]    += int(bool(r.get("opened")))
            by_tone[t]["clicked"]   += int(bool(r.get("clicked")))
            by_tone[t]["converted"] += int(bool(r.get("converted")))

            by_time[s]["sent"]   += 1
            by_time[s]["opened"] += int(bool(r.get("opened")))
            by_time[s]["clicked"]+= int(bool(r.get("clicked")))

        converters = [r for r in data if r.get("converted")]
        top = sorted(converters, key=lambda x: x.get("conversion_score", 0), reverse=True)[:5]

        return {
            "total_sent":           total,
            "total_opened":         opened,
            "total_clicked":        clicked,
            "total_converted":      conv,
            "open_rate":            round(opened / total * 100, 1),
            "click_rate":           round(clicked / total * 100, 1),
            "conversion_rate":      round(conv / total * 100, 1),
            "avg_conversion_score": round(avg_sc, 3),
            "by_product":           dict(by_product),
            "by_tone":              dict(by_tone),
            "by_send_time":         dict(by_time),
            "top_converters":       top,
            "records":              data,
        }

    def clear(self):
        self._data = []
        self._save()

    def simulate_engagement(self, open_rate=0.45, click_rate=0.25, conv_rate=0.12):
        """Simulate engagement for demo (only used in dashboard demo mode)."""
        import random
        random.seed(42)
        self.reload()
        for r in self._data:
            sc        = r.get("conversion_score", 0.5)
            adj_open  = min(open_rate  * (0.5 + sc), 0.95)
            adj_click = min(click_rate * (0.5 + sc), 0.85)
            adj_conv  = min(conv_rate  * (0.5 + sc), 0.50)
            if random.random() < adj_open:
                r["opened"] = True; r["opened_at"] = datetime.now().isoformat(); r["status"] = "opened"
            if r["opened"] and random.random() < adj_click:
                r["clicked"] = True; r["clicked_at"] = datetime.now().isoformat(); r["status"] = "clicked"
            if r["clicked"] and random.random() < adj_conv:
                r["converted"] = True; r["converted_at"] = datetime.now().isoformat(); r["status"] = "converted"
        self._save()


# ── Singleton ──────────────────────────────────────────────────────────────────
_tracker_instance: EmailTracker | None = None

def get_tracker() -> EmailTracker:
    global _tracker_instance
    if _tracker_instance is None:
        _tracker_instance = EmailTracker()
    return _tracker_instance
